"""
O texto que o criador pôs por cima do próprio vídeo, achado no servidor pelo leitor (o tesseract, de graça, o mesmo das
aulas), sem depender só da IA.

A IA diz o que o criador pôs por cima (edicao_video, "por_cima"), mas deixa passar o texto pequeno ou rápido: na amostra do
forno (24/12/2026), a nossa legenda caiu em cima do "Forninho" dos primeiros segundos. Aqui, o vídeo é olhado 2 vezes por
segundo, e a palavra que fica parada na tela enquanto a imagem anda é texto posto por cima; a que está impressa no produto ou
na caixa anda com ela e não conta. O que a IA não viu entra na mesma lista (juntar), e os nossos textos já fogem dela.
Quem usa é o edicao_video.textos_da_tela, ao lado da pergunta à IA, sem somar tempo. Decisão do Claude pela P449 1
(24/12/2026): DECISOES.md, Shopee Vídeo.

O mesmo leitor acha o aviso de que o vídeo foi feito por IA, quando o próprio criador o escreve (avisa_que_e_de_ia), para o Rótulo de
IA (assistente_shopee_video.sinal_de_ia).
"""
import difflib
import logging
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

import registro_processos

logger = logging.getLogger(__name__)

LIGADO = True
PROCESSO = "edição do vídeo: texto do criador pelo leitor"
A_MAIS, NADA_A_MAIS, SEM_LEITOR = "achou o que a IA não viu", "nada a mais", "sem o leitor"

LARGURA = 720                           # px do quadro lido
POR_SEGUNDO = 2
SEGUNDOS_LIDOS = 61                     # a Shopee Vídeo aceita até 1 minuto
LINGUA = "por"
CONFIANCA, LETRAS = 55, 3               # a certeza mínima do leitor e o tamanho mínimo da palavra
MAIS_ALTA = 130                         # px: letra maior que isso é o próprio produto ou o cenário
CLARO = 240                             # a letra branca sobre qualquer fundo se lê só com o que é quase branco
LEITORES, ESPERA = 2, 25.0              # leituras ao mesmo tempo e s no total: o que não deu para ler fica de fora
PARADA = (14, 5)                        # px, na largura e na altura, que a palavra parada ainda pode variar
PARECIDA = 0.72
ANDOU = 4.0                             # quanto a imagem mudou (0 a 255, em média) desde que a palavra apareceu para ter andado
# O texto que fica quase o vídeo todo (a marca d'água, um título fixo) a IA vê; na câmera parada, ele também pode ser o rótulo
# do produto, e a nossa legenda sumiria à toa: o leitor só acrescenta o que passa.
PASSA_EM_S, PASSA_NA_PARTE = 8.0, 0.5


def _limpa(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in texto if not unicodedata.combining(c)))


def palavras_do_tsv(tsv):
    """[(palavra limpa, x1, y1, x2, y2)] da saída do leitor, só as que se leem com certeza."""
    achadas = []
    for linha in (tsv or "").splitlines()[1:]:
        campos = linha.split("\t")
        if len(campos) < 12:
            continue
        try:
            x, y, largura, altura, certeza = *map(int, campos[6:10]), float(campos[10])
        except ValueError:
            continue
        palavra = _limpa(campos[11])
        if certeza >= CONFIANCA and sum(c.isalpha() for c in palavra) >= LETRAS and altura <= MAIS_ALTA:
            achadas.append((palavra, x, y, x + largura, y + altura))
    return achadas


def linhas_do_tsv(tsv):
    """Cada linha escrita que o leitor viu, em letras simples ("feito por ia"), com todas as palavras, também as curtas."""
    linhas = {}
    for linha in (tsv or "").splitlines()[1:]:
        campos = linha.split("\t")
        if len(campos) >= 12 and _limpa(campos[11]):
            linhas.setdefault(tuple(campos[1:5]), []).append(_limpa(campos[11]))
    return [" ".join(palavras) for palavras in linhas.values()]


def _dois_modos(quadro):
    """O quadro (numpy, tons de cinza) como é e só com o que é quase branco."""
    import numpy
    return quadro, numpy.where(quadro >= CLARO, 0, 255).astype(numpy.uint8)


def _leitura(imagem, limite, conta):
    """O que o leitor disse de uma imagem, em TSV; None com erro dele ou sem tempo. conta soma as leituras e os erros."""
    if time.monotonic() > limite:
        conta["sem_tempo"] += 1
        return None
    altura, largura = imagem.shape
    try:
        feito = subprocess.run(["nice", "-n", "8", "tesseract", "stdin", "stdout", "-l", LINGUA, "--psm", "11", "tsv"],
                               input=b"P5 %d %d 255\n" % (largura, altura) + imagem.tobytes(), capture_output=True,
                               timeout=max(1.0, limite - time.monotonic()), env=dict(os.environ, OMP_THREAD_LIMIT="1"))
    except (OSError, subprocess.SubprocessError):
        conta["erros"] += 1
        return None
    conta["leituras"] += 1
    conta["erros"] += feito.returncode != 0
    return feito.stdout.decode("utf-8", "replace")


def _ler(quadro, limite, conta):
    """
    As palavras de um quadro, lido nos dois modos (_dois_modos). conta soma as leituras, os erros do leitor e as palavras, para o
    registro dizer se ele leu mesmo.
    """
    achadas = []
    for imagem in _dois_modos(quadro):
        tsv = _leitura(imagem, limite, conta)
        if tsv is None:
            break
        novas = palavras_do_tsv(tsv)
        conta["palavras"] += len(novas)
        achadas += novas
    return achadas


def _quadros(video, espera, pedaco=None):
    """
    Os quadros do vídeo em tons de cinza, POR_SEGUNDO por segundo, com LARGURA px (numpy); [] sem dar para abrir. pedaco: só esse
    lugar deles, sem mudar o tamanho das letras (esquerda, direita, topo e base, em % do vídeo).
    """
    import numpy

    import videos
    largura, altura = videos.medidas_na_tela(video) or (0, 0)
    if not largura or not altura:
        return []
    largura, altura = LARGURA, round(altura * LARGURA / largura / 2) * 2
    filtro = f"fps={POR_SEGUNDO},scale={largura}:{altura}"
    if pedaco:
        x1, x2 = (round(lado * largura / 100) for lado in pedaco[:2])
        y1, y2 = (round(lado * altura / 100) for lado in pedaco[2:])
        largura, altura = x2 - x1, y2 - y1
        filtro += f",format=gray,crop={largura}:{altura}:{x1}:{y1}"
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-t", str(SEGUNDOS_LIDOS), "-i", video, "-vf", filtro, "-pix_fmt", "gray",
                                "-f", "rawvideo", "-"], capture_output=True, timeout=espera)
    except (OSError, subprocess.SubprocessError):
        return []
    quantos = len(feito.stdout) // (largura * altura)
    return list(numpy.frombuffer(feito.stdout[:quantos * largura * altura], numpy.uint8).reshape(quantos, altura, largura))


def _mesma(a, b):
    """A mesma palavra, parada no mesmo lugar (a lida com uma letra trocada conta: "forninho" e "forminho")."""
    return (abs(a[2] - b[2]) <= PARADA[1] and abs((a[1] + a[3]) - (b[1] + b[3])) <= 2 * PARADA[0]
            and (a[0] == b[0] or difflib.SequenceMatcher(None, a[0], b[0]).ratio() >= PARECIDA))


def paradas(lidas, mudou):
    """
    [(x1, y1, x2, y2, primeiro quadro, último quadro, palavras)]: as palavras paradas na tela, em quadros seguidos, desde que
    apareceram, com a imagem andando nesse tempo (mudou(a, b): quanto ela mudou do quadro a ao b), já juntas as que ficam
    perto e quase o mesmo tempo.
    """
    trilhas = []
    for k, palavras in enumerate(lidas):
        for palavra in palavras:
            dona = next((t for t in trilhas if t["ultimo"] in (k - 1, k) and _mesma(palavra, t["comeco"])), None)
            if dona is None:
                trilhas.append({"comeco": palavra, "nome": palavra[0], "caixa": palavra[1:], "primeiro": k, "ultimo": k})
                continue
            caixa = dona["caixa"]
            dona.update(ultimo=k, nome=max(palavra[0], dona["nome"], key=len),
                        caixa=(min(caixa[0], palavra[1]), min(caixa[1], palavra[2]), max(caixa[2], palavra[3]), max(caixa[3], palavra[4])))
    juntas = []
    for t in trilhas:
        de, ate = t["primeiro"], t["ultimo"]
        if ate == de or max(mudou(de, k) for k in range(de + 1, ate + 1)) < ANDOU:
            continue
        x1, y1, x2, y2 = t["caixa"]
        for j in juntas:
            perto = max(y2 - y1, j[3] - j[1]) * 1.3
            if min(ate, j[5]) - max(de, j[4]) >= 0.5 * max(ate - de, j[5] - j[4]) and max(y1, j[1]) - min(y2, j[3]) <= perto \
                    and max(x1, j[0]) - min(x2, j[2]) <= 2 * perto:
                j[:6] = [min(j[0], x1), min(j[1], y1), max(j[2], x2), max(j[3], y2), min(j[4], de), max(j[5], ate)]
                j[6].append(t["nome"])
                break
        else:
            juntas.append([x1, y1, x2, y2, de, ate, [t["nome"]]])
    return [tuple(j) for j in juntas]


class Achados(list):
    """O que o leitor achou, com a conta do que ele leu (só números, para o registro)."""

    conta = ""


def achar(video):
    """
    [{"caixa": (esquerda, direita, topo, base, início, fim), "palavras", "passa"}] do texto posto por cima do vídeo: a caixa em
    % do vídeo e em segundos, como a lista da IA (edicao_video._por_cima_do_video), com a folga do contorno e do enfeite;
    passa: ele não fica o vídeo todo. None sem o leitor ou sem dar para ler. A conta diz se ele leu mesmo (Achados).
    """
    if not LIGADO or not shutil.which("tesseract"):
        return None
    comeco = time.monotonic()
    limite = comeco + ESPERA
    quadros = _quadros(video, ESPERA)
    if len(quadros) < 2:
        return None
    altura = quadros[0].shape[0]
    pequenos = [quadro[::8, ::8].astype(float) for quadro in quadros]
    conta = {"leituras": 0, "erros": 0, "sem_tempo": 0, "palavras": 0}
    with ThreadPoolExecutor(LEITORES) as leitores:
        lidas = list(leitores.map(lambda quadro: _ler(quadro, limite, conta), quadros))
    achados = Achados()
    for x1, y1, x2, y2, primeiro, ultimo, palavras in paradas(lidas, lambda a, b: float(abs(pequenos[b] - pequenos[a]).mean())):
        folga = min(40, (y2 - y1) * 0.5)
        achados.append({"caixa": (round(max(0, x1 - folga) / LARGURA * 100, 1), round(min(LARGURA, x2 + folga) / LARGURA * 100, 1),
                                  round(max(0, y1 - folga) / altura * 100, 1), round(min(altura, y2 + folga) / altura * 100, 1),
                                  round(max(0.0, primeiro / POR_SEGUNDO - 0.4), 2), round(ultimo / POR_SEGUNDO + 0.45, 2)),
                        "palavras": palavras,
                        "passa": (ultimo - primeiro) / POR_SEGUNDO <= max(PASSA_EM_S, PASSA_NA_PARTE * len(quadros) / POR_SEGUNDO)})
    achados.conta = (f"{len(quadros)} quadros, {conta['leituras']} leitura(s), {conta['erros']} com erro, {conta['sem_tempo']} "
                     f"sem tempo, {conta['palavras']} palavra(s), {time.monotonic() - comeco:.0f} s")
    logger.info(f"🔤 [Texto do criador] {achados.conta}: {len(achados)} achado(s).")
    return achados


# O que se lê em volta do lugar olhado, em % do vídeo: a palavra que começa fora dele é lida inteira.
EM_VOLTA = (32, 4)
ENTRA_NO_LUGAR = 1.0                    # % da tela que a palavra tem de entrar nele


def no_lugar(video, caixa, desde=0.0):
    """
    Por quantos segundos, de `desde` em diante, há letras neste lugar do vídeo (caixa: esquerda, direita, topo e base, em %): o
    nosso texto e também o impresso no produto. None sem o leitor ou sem dar para ler. É a conferência da miniatura que vai por
    cima do vídeo editado pelo Claude (edicao_video.letras_no_canto).
    """
    if not LIGADO or not shutil.which("tesseract"):
        return None
    limite = time.monotonic() + ESPERA
    pedaco = (max(0, caixa[0] - EM_VOLTA[0]), min(100, caixa[1] + EM_VOLTA[0]), max(0, caixa[2] - EM_VOLTA[1]),
              min(100, caixa[3] + EM_VOLTA[1]))
    quadros = _quadros(video, ESPERA, pedaco)[int(desde * POR_SEGUNDO):]
    if not quadros:
        return None
    altura, largura = quadros[0].shape
    conta = {"leituras": 0, "erros": 0, "sem_tempo": 0, "palavras": 0}
    with ThreadPoolExecutor(LEITORES) as leitores:
        lidas = list(leitores.map(lambda quadro: _ler(quadro, limite, conta), quadros))
    if conta["leituras"] <= conta["erros"]:
        return None

    def entra(palavra):
        x1, x2 = (pedaco[0] + lado / largura * (pedaco[1] - pedaco[0]) for lado in (palavra[1], palavra[3]))
        y1, y2 = (pedaco[2] + lado / altura * (pedaco[3] - pedaco[2]) for lado in (palavra[2], palavra[4]))
        return min(x2, caixa[1]) - max(x1, caixa[0]) >= ENTRA_NO_LUGAR and min(y2, caixa[3]) - max(y1, caixa[2]) >= ENTRA_NO_LUGAR

    return sum(any(entra(palavra) for palavra in palavras) for palavras in lidas) / POR_SEGUNDO


# O aviso que o próprio criador escreve no vídeo ("Feito por IA", "Imagem gerada por IA", "AI generated"): com ele, o vídeo pede o Rótulo
# de IA (P8), mesmo quando a IA que o olha o acha filmado. Nas malas de 31/12/2026, ele ficou no pé da tela o vídeo todo, e o robô não o
# viu. Lido em quadros espalhados pelo vídeo; vale o que se lê em mais de um deles. DECISOES.md, Shopee Vídeo.
AVISO_DE_IA = re.compile(r"\b(?:feit|gerad|criad|produzid)[oa]s? (?:por|com|pela|usando) (?:a )?(?:ia|inteligencia artificial)\b"
                         r"|\b(?:videos?|imagem|imagens|conteudo) (?:de|por|com) (?:ia|inteligencia artificial)\b"
                         r"|\bai generated\b|\b(?:made|created|generated) (?:with|by) ai\b")
QUADROS_DO_AVISO, VEZES_DO_AVISO, ESPERA_DO_AVISO = 12, 2, 12.0
VIDEOS_LEMBRADOS = 8
_avisos, _trava = OrderedDict(), threading.Lock()


def _ler_o_aviso(video):
    limite = time.monotonic() + ESPERA_DO_AVISO
    quadros = _quadros(video, ESPERA_DO_AVISO)
    quantos = min(len(quadros), QUADROS_DO_AVISO)
    conta = {"leituras": 0, "erros": 0, "sem_tempo": 0}

    def avisa(quadro):
        return any(AVISO_DE_IA.search(linha) for imagem in _dois_modos(quadro) for linha in linhas_do_tsv(_leitura(imagem, limite, conta)))
    with ThreadPoolExecutor(LEITORES) as leitores:
        return sum(leitores.map(avisa, (quadros[k * len(quadros) // quantos] for k in range(quantos)))) >= VEZES_DO_AVISO


def avisa_que_e_de_ia(video):
    """O criador escreveu no próprio vídeo que uma IA o fez (AVISO_DE_IA)? Sem o leitor ou sem o arquivo, não. O mesmo é lido uma vez só."""
    import videos
    marca = videos.marca_do_arquivo(video) if LIGADO and shutil.which("tesseract") else None
    if marca is None:
        return False
    with _trava:
        if marca not in _avisos:
            _avisos[marca] = _ler_o_aviso(video)
            while len(_avisos) > VIDEOS_LEMBRADOS:
                _avisos.popitem(last=False)
        return _avisos[marca]


def _ja_vista(caixa, da_ia):
    """A IA já deu esta coisa: a caixa dela cobre a maior parte desta, no lugar e no tempo."""
    for outra in da_ia or ():
        no_tempo = min(caixa[5], outra[5]) - max(caixa[4], outra[4]) if len(outra) >= 6 else caixa[5] - caixa[4]
        largura = min(caixa[1], outra[1]) - max(caixa[0], outra[0])
        altura = min(caixa[3], outra[3]) - max(caixa[2], outra[2])
        if no_tempo >= 0.6 * (caixa[5] - caixa[4]) and largura > 0 and altura > 0 \
                and largura * altura >= 0.6 * (caixa[1] - caixa[0]) * (caixa[3] - caixa[2]):
            return True
    return False


# O criador já escreveu a fala na tela: tantas palavras diferentes do texto dele, e esta parte delas, estão na fala.
PALAVRAS_DA_FALA, PARTE_DA_FALA = 5, 0.6


def e_a_fala(achados, legendas):
    """O texto do criador é a legenda da própria fala? (as palavras dele que quem fala também diz)"""
    ditas = {_limpa(palavra) for _inicio, _fim, texto, *_resto in legendas or () for palavra in texto.split()}
    escritas = {palavra for achado in achados for palavra in achado["palavras"] if len(palavra) >= 4}
    return len(escritas & ditas) >= PALAVRAS_DA_FALA and len(escritas & ditas) >= PARTE_DA_FALA * len(escritas)


# O título fixo que o criador põe no alto ("POV: ...") é o mesmo do começo ao fim: quase toda palavra dele se lê nas duas metades do
# vídeo. A legenda muda a cada frase, e quase nenhuma volta.
PARTE_DO_TITULO, PALAVRAS_DO_TITULO = 0.6, 12
# Os nossos textos embaixo desse título, no vídeo em que ninguém fala: escolha do Rafael (P478, 27/12/2026), no lugar da P52, que os
# deixava de fora. Ele quer o título fora e os nossos no lugar: vai a caixinha (caixinha_do_titulo, P480 1), e, onde ela não pode ir, os
# nossos embaixo. DECISOES.md, Shopee Vídeo.
NOSSOS_EMBAIXO_DO_TITULO = True


def e_um_titulo(achados):
    """O texto do criador é um só, parado do começo ao fim, e não uma legenda que muda?"""
    if not achados:
        return False
    comeco, fim = min(achado["caixa"][4] for achado in achados), max(achado["caixa"][5] for achado in achados)
    meio, palavras = (comeco + fim) / 2, {}
    for achado in achados:
        for palavra in achado["palavras"]:
            # O leitor lê "sei", "seio" e "selo" na mesma palavra: as parecidas são uma só.
            nome = next((outra for outra in palavras if difflib.SequenceMatcher(None, palavra, outra).ratio() >= PARECIDA), palavra)
            metades = palavras.setdefault(nome, set())
            metades.update(metade for metade, esta in ((1, achado["caixa"][4] < meio), (2, achado["caixa"][5] > meio)) if esta)
    nas_duas = sum(len(metades) == 2 for metades in palavras.values())
    return len(palavras) <= PALAVRAS_DO_TITULO and nas_duas >= PARTE_DO_TITULO * len(palavras)


def juntar(textos, achados):
    """
    Os textos da IA com o que só o leitor viu: cada caixa nova na lista "por_cima" e, quando o texto é a fala já escrita,
    "legenda_no_video". Com NOSSOS_EMBAIXO_DO_TITULO, o título fixo do vídeo em que ninguém fala não tira os nossos textos: eles vão
    embaixo dele. O registro conta quantas vezes o leitor viu o que a IA não viu e quantos vídeos vêm com esse título.
    """
    if achados is None:
        if LIGADO:
            registro_processos.registrar("shopee_video", PROCESSO, SEM_LEITOR, "", ok=None)
        return textos
    novas = [achado["caixa"] for achado in achados if achado.get("passa", True) and not _ja_vista(achado["caixa"], textos.get("por_cima"))]
    escrita = not textos.get("legenda_no_video") and e_a_fala(achados, textos.get("legendas"))
    if novas:
        textos["por_cima"] = list(textos.get("por_cima") or ()) + novas
    if escrita:
        textos["legenda_no_video"] = True
    so_o_titulo = textos.get("legendas") == [] and e_um_titulo(achados)
    if so_o_titulo and NOSSOS_EMBAIXO_DO_TITULO:
        textos.update({chave: False for chave in ("legenda_no_video", "texto_no_video") if textos.get(chave)})
    registro_processos.registrar("shopee_video", PROCESSO, A_MAIS if novas or escrita else NADA_A_MAIS,
                                 f"{len(novas)} de {len(achados)} trecho(s)" + (", a fala já escrita" if escrita else "")
                                 + (", só um título fixo, sem fala" if so_o_titulo else "")
                                 + (f"; {achados.conta}" if getattr(achados, "conta", "") else ""), ok=None)
    return textos

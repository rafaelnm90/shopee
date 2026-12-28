"""
A caixinha escura no lugar do título que o criador escreveu e deixou parado no alto do vídeo ("Pov: não sei o que te dar...").

O Rafael quis esse título fora, sem marca nenhuma, e os nossos textos no lugar dele (P478 3, 27/12/2026), e escolheu como, vendo os dois
jeitos no mesmo vídeo (P480 1): o título some atrás de uma caixinha de vidro escuro, que fica do começo ao fim com os nossos textos e a
miniatura dentro dela. Só no vídeo em que ninguém fala e o texto dele é um título só; a historinha, um texto por cena, continua sendo dele,
e o logo de uma loja e o @ de quem gravou nunca são tampados. DECISOES.md, Shopee Vídeo.

O título é achado sem a IA (titulo): na imagem do meio dos quadros (a mediana), o que anda se apaga, e a letra que ainda se lê ficou parada,
com a imagem andando atrás dela. Nenhum rosto pode ficar atrás da caixinha (rostos), e uma pergunta à IA confere que a cena não perde o
sentido (PROMPT); sem a resposta, o título dele fica, e os nossos textos vão embaixo (texto_do_criador.NOSSOS_EMBAIXO_DO_TITULO).

Quem usa é o edicao_video.editar_para_postar, depois dos textos da IA (entra); quem desenha, o desenho_dos_estilos, na Zoeira, no Dinâmico
(o plano deles leva o título e a caixinha) e na edição Normal, num passo antes dela (estilos_da_edicao.com_a_caixinha).
"""
import logging
import shutil
import subprocess
import time

import registro_processos
import rostos
import texto_do_criador
import videos

logger = logging.getLogger(__name__)

LIGADA = True                               # desligada nos testes, menos nos daqui
PROCESSO = "edição do vídeo: caixinha no lugar do título"
POSTA, FICOU, NAO_SAIU = "posta", "o título ficou", "não saiu"
UM_ROSTO, FAZ_FALTA = "taparia o rosto de alguém", "taparia o que a cena mostra"
UMA_MARCA, SEM_A_IA = "é a marca ou o @ de alguém", "sem a resposta da IA"
NAO_CABE = "o título não cabe na caixinha"

CAIXA = (44, 138, 632, 204)                 # x, y, largura e altura, em px de 720x1280: a miniatura e os textos do alto cabem nela
SOBRA = 6                                   # px em volta do título que também têm de ficar atrás dela

# --- O título, pelo leitor ---
LARGURA, ALTURA = 720, 1280
ALTO_LIDO, QUADROS_LIDOS, POUCOS_QUADROS = 34, 24, 8        # % da altura em que ele é procurado e quantos quadros
PALAVRAS, LETRAS = 2, 3                     # as que ele tem de ter, e as letras de cada uma
# 0 a 255: quanto a imagem anda atrás das letras. A letra impressa no produto parado anda pouco (4 na amostra; no título, 30).
ANDA_ATRAS = 12.0
RISCO = 25                                  # 0 a 255, de um ponto ao vizinho: a beirada de letra ou de emoji na imagem do meio
# A letra branca numa parede clara, que o leitor não lê (o vídeo do blush, 28/12/2026): lida de novo só com o que é mais claro do que está
# em volta dela, até A_VOLTA px, e esticado até o preto; o que não chega a MAIS_CLARO é o granulado da imagem. Esticada, uma cortina ou um
# reflexo também parecem letras ("tro" e "pas" num vídeo de móvel): ali o título precisa de uma palavra a mais.
A_VOLTA, MAIS_CLARO, PALAVRAS_NO_CLARO = 20, 24.0, 3
ESPERA_DO_LEITOR = 12.0                     # s

MOMENTOS = 3
PROMPT = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.\n"
    "Cada imagem é um momento do vídeo, com {quadros} quadros dele lado a lado. Quem fez o vídeo escreveu um título no alto, e ele vai ser "
    "trocado por uma caixa escura com o nosso texto: o que está dentro do retângulo vermelho fica tampado do começo ao fim.\n"
    "Diga, para cada imagem, na ordem, se quem quer comprar {nome} deixa de entender a cena sem o que está dentro do retângulo "
    "(\"falta\"). É true quando fica quase toda dentro dele a mão mexendo no produto ou o próprio assunto da cena, e em volta não sobra o "
    "bastante para entender. É false quando dentro dele só há o fundo, o próprio título, a beirada de um produto que continua bem à vista, "
    "ou uma parte que a cena só mostra de passagem.\n"
    "Diga também se o que está escrito dentro do retângulo é o nome ou o logo de uma loja, um @ de perfil ou a marca de um aplicativo "
    "(\"marca\"). O nome impresso no próprio produto não conta.\n"
    "Responda só com um JSON: {{\"falta\": [true ou false para cada imagem, na ordem], \"marca\": true ou false}}"
)


def _o_meio_do_alto(video):
    """
    (a imagem do meio dos quadros do alto do vídeo, em tons de cinza; quanto cada ponto anda, em média), ou None sem dar para ler. Na tela
    da edição, já sem a borda preta fina que o vídeo traz (videos.recorte_da_tela): ela muda o lugar do título.
    """
    import numpy
    duracao, alto = videos.duracao(video), round(ALTURA * ALTO_LIDO / 200) * 2
    if duracao <= 0:
        return None
    videos.recorte_da_tela(video)
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf",
                                f"fps={min(6.0, QUADROS_LIDOS / duracao):.4f},{videos.tela_720p(video)},crop={LARGURA}:{alto}:0:0,"
                                "format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    quantos = len(feito.stdout) // (LARGURA * alto)
    if quantos < POUCOS_QUADROS:
        return None
    quadros = numpy.frombuffer(feito.stdout[:quantos * LARGURA * alto], numpy.uint8).reshape(quantos, alto, LARGURA)
    meio = numpy.median(quadros, axis=0).astype(numpy.uint8)
    return meio, numpy.abs(quadros.astype(numpy.int16) - meio).mean(axis=0)


def _o_bloco(palavras):
    """As palavras lidas [(palavra, x1, y1, x2, y2)] do mesmo título: o grupo com mais delas, de linhas vizinhas."""
    grupos = []
    for palavra in sorted(palavras, key=lambda lida: lida[2]):
        alta = palavra[4] - palavra[2]
        dono = next((grupo for grupo in grupos if palavra[2] - max(outra[4] for outra in grupo) <= 1.2 * alta), None)
        if dono is None:
            grupos.append([palavra])
        else:
            dono.append(palavra)
    return max(grupos, key=lambda grupo: len({palavra[0] for palavra in grupo}), default=[])


def _so_o_mais_claro(meio):
    """A imagem do meio só com o que é mais claro do que está em volta, em preto no branco: a letra clara num fundo claro."""
    import numpy
    lado = 2 * A_VOLTA + 1
    com_beira = numpy.pad(meio.astype(numpy.float32), A_VOLTA, mode="edge")
    soma = numpy.zeros((com_beira.shape[0] + 1, com_beira.shape[1] + 1))
    soma[1:, 1:] = com_beira.cumsum(axis=0).cumsum(axis=1)
    em_volta = (soma[lado:, lado:] - soma[:-lado, lado:] - soma[lado:, :-lado] + soma[:-lado, :-lado]) / lado ** 2
    sobra = numpy.clip(meio - em_volta, 0, None)
    return (255 - numpy.clip(sobra * 255 / max(MAIS_CLARO, float(numpy.percentile(sobra, 99.5))), 0, 255)).astype(numpy.uint8)


def titulo(video):
    """
    O lugar do título que o criador escreveu e deixou parado no alto do começo ao fim: [x1, y1, x2, y2], em px de 720x1280, com os emojis
    dele; None sem ele.
    """
    import numpy
    if not shutil.which("tesseract"):
        return None
    do_alto = _o_meio_do_alto(video)
    if do_alto is None:
        return None
    meio, anda = do_alto
    conta, limite = {"leituras": 0, "erros": 0, "sem_tempo": 0, "palavras": 0}, time.monotonic() + ESPERA_DO_LEITOR
    for imagem, quantas in ((lambda: meio, PALAVRAS), (lambda: _so_o_mais_claro(meio), PALAVRAS_NO_CLARO)):
        bloco = _o_bloco([palavra for palavra in texto_do_criador._ler(imagem(), limite, conta) if len(palavra[0]) >= LETRAS])
        if len({palavra[0] for palavra in bloco}) >= quantas:
            break
    else:
        return None
    x1, y1 = min(palavra[1] for palavra in bloco), min(palavra[2] for palavra in bloco)
    x2, y2 = max(palavra[3] for palavra in bloco), max(palavra[4] for palavra in bloco)
    alta = max(palavra[4] - palavra[2] for palavra in bloco)
    perto = numpy.s_[max(0, y1 - alta // 2):y2 + alta // 2, max(0, x1 - alta // 2):x2 + alta // 2]
    if float(numpy.median(anda[perto])) < ANDA_ATRAS:
        return None
    # Os emojis e a palavra que o leitor não leu também são dele: a beirada firme na imagem do meio, sem um vão depois da anterior.
    firme = numpy.zeros(meio.shape, bool)
    firme[:, 1:] = numpy.abs(numpy.diff(meio.astype(numpy.int16), axis=1)) > RISCO
    # A linha que corre a altura toda é a beirada do vídeo, de uma porta ou de um móvel, e não de uma letra.
    firme[:, firme.mean(axis=0) > 0.5] = False
    de_lado = firme[:, max(0, x1 - 6 * alta):x2 + 6 * alta].sum(axis=1)
    while y2 < len(meio) and (de_lado[y2:y2 + max(2, alta // 3)] >= 3).any():
        y2 += 1
    de_pe, vao = firme[y1:y2].sum(axis=0), 2 * alta
    while x1 > 0 and (de_pe[max(0, x1 - vao):x1] >= 3).any():
        x1 -= 1
    while x2 < LARGURA and (de_pe[x2:x2 + vao] >= 3).any():
        x2 += 1
    return [int(x1), int(y1), int(x2), int(y2)]


def cabe(lugar):
    """O título inteiro, com a SOBRA, fica atrás da CAIXA?"""
    x, y, largura, altura = CAIXA
    x1, y1, x2, y2 = lugar
    return x1 - SOBRA >= x and y1 - SOBRA >= y and x2 + SOBRA <= x + largura and y2 + SOBRA <= y + altura


def _resposta(texto, quantos):
    """([falta?], é uma marca?) da resposta da IA; (None, False) fora do formato."""
    import edicao_video
    dados = edicao_video._json_do_texto(texto) or {}
    falta, marca = dados.get("falta"), dados.get("marca")
    if not isinstance(falta, list) or len(falta) != quantos or not all(isinstance(sim, bool) for sim in falta + [marca]):
        return None, False
    return falta, marca


def porque_nao(video, nome):
    """"" quando a caixinha pode ir; senão, o porquê fixo: um rosto atrás dela, a cena que perderia o sentido ou uma marca no título."""
    import edicao_video
    duracao, (x, y, largura, altura) = videos.duracao(video), CAIXA
    if any(rostos.cobertos(rostos.do_video(video), [(0.0, duracao, (x, y, x + largura, y + altura))])):
        return UM_ROSTO
    imagens = []
    for n in range(MOMENTOS):
        imagem = edicao_video._quadros_do_momento(video, duracao * n / MOMENTOS, duracao * (n + 1) / MOMENTOS,
                                                  (x, y, x + largura, y + altura))
        if imagem is None:
            return SEM_A_IA
        imagens.append((imagem, "image/jpeg"))
    falta, marca = _resposta(edicao_video._resposta_das_fotos(
        PROMPT.format(quadros=edicao_video.QUADROS_DO_ALTO, nome=nome or "o produto anunciado"), imagens), MOMENTOS)
    return SEM_A_IA if falta is None else UMA_MARCA if marca else FAZ_FALTA if any(falta) else ""


def _sem_o_titulo(textos, lugar, duracao):
    """
    Os textos da IA (editar_para_postar) como se o título dele não existisse, porque ele some atrás da caixinha: a coisa dele no alto sai da
    lista, os cantos de cima ficam livres, e os nossos textos podem ir ali do começo ao fim.
    """
    import edicao_video
    x, y, largura, altura = CAIXA
    da_caixa = (x / LARGURA * 100, (x + largura) / LARGURA * 100, y / ALTURA * 100, (y + altura) / ALTURA * 100)

    def atras(coisa):
        no_meio = ((coisa[0] + coisa[1]) / 2, (coisa[2] + coisa[3]) / 2)
        return da_caixa[0] <= no_meio[0] <= da_caixa[1] and da_caixa[2] <= no_meio[1] <= da_caixa[3]
    livres = [lugar_da_ia for lugar_da_ia in edicao_video.LUGARES_DA_IA if lugar_da_ia.startswith("alto")]
    textos.update(titulo=list(lugar), por_cima=[coisa for coisa in textos.get("por_cima") or () if not atras(coisa)],
                  canto_ocupado=False, outro_canto_ocupado=False, legenda_no_video=False, texto_no_video=False, lugares=livres,
                  lugares_nos_momentos=[[0.0, round(duracao, 2), livres]])


def nao_saiu(porque):
    """No registro: o desenho da caixinha falhou na edição Normal, e o título dele ficou."""
    registro_processos.registrar("shopee_video", PROCESSO, NAO_SAIU, porque, ok=False)


def que_enchem(textos):
    """Os nossos textos que servem em qualquer cena e enchem os vãos da caixinha: a vantagem e o nome do produto."""
    return [texto for texto in (textos.get("vantagem"), textos.get("nome")) if texto]


def textos_dela(comeco, chamada, momentos, enchem, duracao):
    """
    Os textos do momento da edição Normal dentro da caixinha, sem ela ficar vazia (estilos_da_edicao.sem_a_caixinha_vazia): a frase do
    começo, quando ela não abriu o vídeo sozinha, os que a IA escreveu para cada momento e, nos vãos deles, os de enchem.
    """
    import edicao_video
    import estilos_da_edicao
    das_partes = edicao_video.horarios_dos_textos([comeco or None, None, chamada or None], duracao)
    da_frase = [{"inicio": de, "fim": ate, "texto": texto, "forte": max(texto.split(), key=len)}
                for texto, de, ate in das_partes if texto != chamada]
    nos_vaos = edicao_video.momentos_nos_vaos(momentos, [(de, ate) for _texto, de, ate in das_partes], duracao)
    da_chamada = estilos_da_edicao.tempo_da_chamada({"chamada": chamada}, duracao)
    return [dict(texto, na_caixinha=True)
            for texto in estilos_da_edicao.sem_a_caixinha_vazia(da_frase + nos_vaos, enchem, da_chamada, duracao)]


def no_meio(largura, altura, lado):
    """(x, y) do texto da edição Normal, em px de 720x1280, no meio do lugar livre da caixinha, ao lado da miniatura (lado)."""
    import edicao_video
    x, y, largura_dela, altura_dela = CAIXA
    dela = edicao_video.LARGURA_DA_MINIATURA
    centro = edicao_video.centro_da_miniatura(dela, lado)[0]
    de, ate = (centro + dela // 2, x + largura_dela) if lado == edicao_video.MINIATURA_A_ESQUERDA else (x, centro - dela // 2)
    return round((de + ate - largura) / 2), y + (altura_dela - altura) // 2


def entra(video, textos, nome):
    """
    A caixinha vai neste vídeo? Com ela, os textos ficam prontos para ir dentro dela (textos["titulo"], o lugar do título:
    _sem_o_titulo). Só no vídeo em que ninguém fala, com o nome do produto para os vãos; o registro conta quantos têm o título e por que
    ele ficou.
    """
    if not LIGADA or textos.get("legendas") != [] or textos.get("falas") or not textos.get("nome"):
        return False
    try:
        lugar = titulo(video)
        if not lugar:
            return False
        porque = porque_nao(video, nome) if cabe(lugar) else NAO_CABE
    except Exception as e:
        # O vídeo que não deixa medir vai como antes, com os nossos textos embaixo do título dele.
        logger.warning(f"⚠️ [Edição] O título do criador no alto não foi conferido: {type(e).__name__}")
        return False
    registro_processos.registrar("shopee_video", PROCESSO, FICOU if porque else POSTA, porque, ok=None)
    if porque:
        return False
    _sem_o_titulo(textos, lugar, videos.duracao(video))
    return True

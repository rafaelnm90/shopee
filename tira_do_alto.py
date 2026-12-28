"""
A foto que o criador colou e deixou parada no alto do vídeo (quase sempre a do anúncio, como a nossa miniatura) sai da tela: a imagem
é aproximada até o que fica embaixo dela encher a tela inteira.

O erro veio do vídeo que o Rafael pediu na Fábrica (27/12/2026, 19h19): com a foto do criador no canto, a nossa miniatura ficava espremida
embaixo dela, e o vídeo saía com duas fotos do mesmo produto. A 1ª saída do Claude subia a imagem e completava o pé da tela com uma faixa
borrada, e o Rafael a recusou ("Essa parte de baixo embaçada ficou muito ruim", 20h49): nenhuma edição põe faixa borrada no pé da tela.
Aqui a imagem só fica maior, e o que sai são o alto e um pouco dos lados.

A foto é achada pelos pixels, sem a IA (parada_no_alto): ela fica igual do começo ao fim enquanto a imagem em volta anda. Nenhuma cabeça
pode ser cortada (rostos), e uma pergunta à IA confere que nada do que sai junto faz falta (PROMPT); sem a resposta, o vídeo vai como
veio. O vídeo aproximado entra na edição no lugar do original (edicao_video.editar_para_postar), antes de tudo: os textos, a miniatura e a
legenda já o veem assim. O registro conta quantos vídeos vêm com essa foto. DECISOES.md, Shopee Vídeo.

    python3 tira_do_alto.py [QUANTOS]    as amostras (fazer_as_amostras): os que têm a foto, com o antes e o depois nos casos do Claude
"""
import logging
import os
import subprocess
import sys

import registro_processos
import rostos
import videos

logger = logging.getLogger(__name__)

LIGADO = True
PROCESSO = "edição do vídeo: foto do criador parada no alto"
SAIU, FICOU = "saiu, com a imagem aproximada", "ficou"
FAZ_FALTA, SEM_A_IA, NAO_SAIU = "o que sairia junto faz falta", "sem a resposta da IA", "o ffmpeg não aproximou a imagem"
UM_ROSTO = "a cabeça de alguém seria cortada"
CABELO = 0.4                                # acima do rosto medido, a testa e o cabelo: esta parte da altura dele

# --- A foto parada, pelos pixels ---
LARGURA, ALTURA, QUADROS = 180, 320, 48     # px e quantos quadros do vídeo, espalhados do começo ao fim
POUCOS_QUADROS = 8
PARADO = 5                                  # 0 a 255: em 85% dos quadros, o ponto não foge mais que isso do valor do meio dele
CELULA, CHEIA = 4, 0.8                      # px do lado de cada casa, e a parte dela parada para a casa contar
CAMERA_PARADA = 0.25                        # mais que isso da tela parado: é a câmera no tripé, e o fundo também não anda
LARGA, ALTA = (14, 55), (6, 24)             # % da tela que a foto tem de largura e de altura
MAIS_BAIXA = 25                             # % da altura: com a foto acabando depois disso, a imagem ficaria perto demais
CHEIO = 0.65                                # a parte do retângulo dela coberta pelas casas paradas: um texto solto não chega a isso
EM_VOLTA = 8.0                              # 0 a 255: quanto a imagem anda, em média, logo em volta dela
FOLGA = 2                                   # linhas de ALTURA cortadas a mais, para não sobrar a beirada dela

MOMENTOS = 3
PROMPT = (
    "Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.\n"
    "Cada imagem é um momento do vídeo, com {quadros} quadros dele lado a lado. Quem fez o vídeo deixou uma foto colada no alto. Para "
    "tirá-la, a imagem vai ser aproximada: o que está dentro do retângulo vermelho sai da tela, e o resto fica maior.\n"
    "Quem quer comprar {nome} vai ver só o que está embaixo do retângulo. Diga, para cada imagem, na ordem, se a cena dela perde o sentido "
    "sem o que está dentro do retângulo (\"falta\"). Olhe primeiro para o que a cena está mostrando: o que a mão toca ou aponta e o que "
    "está no meio do quadro.\n"
    "É true quando a linha de baixo do retângulo corta o rosto ou a cabeça de alguém, e quando fica quase toda dentro dele a mão "
    "mexendo no produto ou o próprio assunto da cena, e embaixo não sobra o bastante para entender. É false quando dentro dele só há o "
    "fundo (céu, parede, teto, plantas), a própria foto colada, a beirada de um produto que continua bem à vista embaixo, ou uma parte "
    "dele que a cena só mostra de passagem, como um cano, uma alça ou uma tampa que também aparece nas outras cenas.\n"
    "Diga também, para cada imagem, em que ponto da largura de um quadro está o meio do produto, de 0 (a beirada esquerda) a 100 (a "
    "direita) (\"meio\").\n"
    "Responda só com um JSON: {{\"falta\": [true ou false para cada imagem, na ordem], \"meio\": [um número para cada uma]}}"
)


def _os_quadros(video):
    """Os quadros do vídeo em tons de cinza (numpy, QUADROS x ALTURA x LARGURA), espalhados do começo ao fim; None sem dar para ler."""
    import numpy
    duracao = videos.duracao(video)
    if duracao <= 0:
        return None
    try:
        feito = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf",
                                f"fps={min(6.0, QUADROS / duracao):.4f},scale={LARGURA}:{ALTURA},format=gray", "-f", "rawvideo", "-"],
                               capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    quantos = len(feito.stdout) // (LARGURA * ALTURA)
    if quantos < POUCOS_QUADROS:
        return None
    return numpy.frombuffer(feito.stdout[:quantos * LARGURA * ALTURA], numpy.uint8).reshape(quantos, ALTURA, LARGURA).astype(numpy.float32)


def _juntas(casas, ate):
    """[as casas ligadas umas às outras, cada uma (linha, coluna)], começando nas linhas antes de `ate`."""
    linhas, colunas = casas.shape
    vistas, grupos = set(), []
    for linha in range(ate):
        for coluna in range(colunas):
            if not casas[linha, coluna] or (linha, coluna) in vistas:
                continue
            vistas.add((linha, coluna))
            pilha, grupo = [(linha, coluna)], []
            while pilha:
                y, x = pilha.pop()
                grupo.append((y, x))
                for vizinha in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= vizinha[0] < linhas and 0 <= vizinha[1] < colunas and casas[vizinha] and vizinha not in vistas:
                        vistas.add(vizinha)
                        pilha.append(vizinha)
            grupos.append(grupo)
    return grupos


def parada_no_alto(video):
    """
    Até que parte da altura (de 0 a 1), contando do alto, vai a foto que o criador deixou parada ali do começo ao fim; None sem ela.
    Conta só um retângulo cheio, nem estreito nem de ponta a ponta, com a imagem andando em volta dele.
    """
    import numpy
    quadros = _os_quadros(video)
    if quadros is None:
        return None
    foge = numpy.abs(quadros - numpy.median(quadros, axis=0))
    parado, anda = numpy.percentile(foge, 85, axis=0) <= PARADO, foge.mean(axis=0)
    if parado.mean() > CAMERA_PARADA:
        return None

    def em_casas(mapa):
        return mapa.reshape(ALTURA // CELULA, CELULA, LARGURA // CELULA, CELULA).mean(axis=(1, 3))

    casas, anda = em_casas(parado) >= CHEIA, em_casas(anda)
    bases = []
    for grupo in _juntas(casas, round(ALTURA / CELULA * MAIS_BAIXA / 100)):
        linhas, colunas = [casa[0] for casa in grupo], [casa[1] for casa in grupo]
        y1, y2, x1, x2 = min(linhas), max(linhas) + 1, min(colunas), max(colunas) + 1
        larga, alta = (x2 - x1) * CELULA * 100 / LARGURA, (y2 - y1) * CELULA * 100 / ALTURA
        if not (LARGA[0] <= larga <= LARGA[1] and ALTA[0] <= alta <= ALTA[1] and len(grupo) >= CHEIO * (y2 - y1) * (x2 - x1)):
            continue
        fora = anda[max(0, y1 - 2):y2 + 2, max(0, x1 - 2):x2 + 2].sum() - anda[y1:y2, x1:x2].sum()
        quantas = anda[max(0, y1 - 2):y2 + 2, max(0, x1 - 2):x2 + 2].size - anda[y1:y2, x1:x2].size
        if not quantas or fora / quantas < EM_VOLTA:
            continue
        # A última linha dela, ponto por ponto: a casa cortada no meio pela beirada não conta como parada.
        base = y2 * CELULA
        while base < ALTURA and parado[base, x1 * CELULA:x2 * CELULA].mean() >= 0.5:
            base += 1
        bases.append(base + FOLGA)
    base = max(bases, default=0) / ALTURA
    return base if 0 < base <= MAIS_BAIXA / 100 else None


def corte_do_alto(video):
    """Até que parte da altura a foto parada no alto vai (parada_no_alto), medida uma vez por arquivo; 0 sem ela."""
    return videos.medida_uma_vez(videos.FOTO_NO_ALTO, video, lambda: parada_no_alto(video) or 0.0)


# --- O que sai junto ---

def _resposta(texto, quantos):
    """([falta?], o meio do produto na largura, de 0 a 1) da resposta da IA; (None, 0.5) fora do formato."""
    import edicao_video
    dados = edicao_video._json_do_texto(texto) or {}
    falta, meios = dados.get("falta"), dados.get("meio")
    if not isinstance(falta, list) or len(falta) != quantos or not all(isinstance(sim, bool) for sim in falta):
        return None, 0.5
    meios = [float(meio) for meio in (meios if isinstance(meios, list) else ())
             if isinstance(meio, (int, float)) and not isinstance(meio, bool) and 0 <= meio <= 100]
    return falta, (sum(meios) / len(meios) / 100 if len(meios) == quantos else 0.5)


def _perguntar(video, corte, nome):
    """([falta em cada momento?], o meio do produto na largura), pela IA; (None, 0.5) sem a resposta."""
    import edicao_video
    duracao, (largura, altura) = videos.duracao(video), edicao_video.TELA
    imagens = []
    for n in range(MOMENTOS):
        imagem = edicao_video._quadros_do_momento(video, duracao * n / MOMENTOS, duracao * (n + 1) / MOMENTOS,
                                                  (0, 0, largura - 1, round(corte * altura)))
        if imagem is None:
            return None, 0.5
        imagens.append((imagem, "image/jpeg"))
    return _resposta(edicao_video._resposta_das_fotos(
        PROMPT.format(quadros=edicao_video.QUADROS_DO_ALTO, nome=nome or "o produto anunciado"), imagens), MOMENTOS)


def o_que_sai(video, corte, nome, respostas=None):
    """
    ("", o meio do produto na largura) quando nada do que sai com a foto faz falta; (o porquê fixo de ela ficar, 0.5) nos outros.
    O rosto é medido, porque a IA não vê que ele sai pela metade (o vestido da amostra de 27/12/2026). respostas (lista) recebe a dela
    para cada momento, nas amostras.
    """
    largura, altura = rostos.TELA
    cabecas = [(segundo, x1, y1 - CABELO * (y2 - y1), x2, y2) for segundo, x1, y1, x2, y2 in rostos.do_video(video)]
    if any(rostos.cobertos(cabecas, [(0.0, videos.duracao(video), (0, 0, largura, round(corte * altura)))])):
        return UM_ROSTO, 0.5
    falta, meio = _perguntar(video, corte, nome)
    if respostas is not None:
        respostas += falta or []
    return (SEM_A_IA if falta is None else FAZ_FALTA if any(falta) else ""), meio


# --- O vídeo aproximado ---

def sem_a_foto(video, nome, destino):
    """
    (o vídeo aproximado, para a edição usar no lugar deste, [o corte do alto, o meio do produto]); ("", None) quando ele vai como veio: sem
    a foto parada, deitado ou com faixas, ou com o que faz falta no alto. nome: o do produto, para a IA. O arquivo novo fica ao lado do
    destino, e quem chama o apaga.
    """
    largura, altura = videos.medidas_na_tela(video) or (0, 0)
    if not LIGADO or not nome or not altura or abs(largura / altura * 16 / 9 - 1) > videos.PERTO_DA_TELA:
        return "", None
    try:
        corte = corte_do_alto(video)
        if not corte:
            return "", None
        porque, meio = o_que_sai(video, corte, nome)
        novo = "" if porque else de_novo(video, destino, [corte, meio])
        porque = porque or ("" if novo else NAO_SAIU)
    except Exception as e:
        # O vídeo que não deixa medir vai como veio, com a miniatura no lugar que sobrar.
        logger.warning(f"⚠️ [Edição] A foto do criador no alto não foi conferida: {type(e).__name__}")
        return "", None
    registro_processos.registrar("shopee_video", PROCESSO, FICOU if porque else SAIU,
                                 porque or f"{corte:.0%} do alto, com o produto em {meio:.0%} da largura", ok=None)
    return (novo, [round(corte, 4), round(meio, 3)]) if novo else ("", None)


def de_novo(video, destino, como):
    """O vídeo aproximado do mesmo jeito (como: o corte do alto e o meio do produto), ao lado do destino; "" quando não sai."""
    novo = f"{destino}.aproximado.mp4"
    return novo if videos.aproximado(video, novo, *como) else ""


# --- As amostras, com a resposta da IA de verdade, para o Claude ver antes de um vídeo ir a alguém ---

DO_CLAUDE = "mudanca_alto"          # o vídeo que o Claude mandou, com o link do produto gravado no arquivo (e o nome, depois de um #)
VIDEOS_OLHADOS = 60


def fazer_as_amostras(quantos=VIDEOS_OLHADOS):
    """
    No servidor: dos vídeos que o Claude mandou e dos próximos `quantos` da fonte, os que têm a foto parada no alto, com o que a IA disse e
    uma cópia leve do antes e do depois nos casos (casos_robo). Nada vai a ninguém, e o log só tem números e motivos fixos.
    """
    import casos_robo
    import encurta_video
    import narracao_shopee_video as narracao
    arquivos = [(arquivo, link) for arquivo, link in encurta_video._candidatos(DO_CLAUDE)
                if arquivo and link and os.path.exists(arquivo) and arquivo.lower().endswith(".mp4")]
    do_claude = sum(1 for arquivo, _link in arquivos if os.path.basename(arquivo).startswith(DO_CLAUDE))
    olhados = arquivos[:do_claude + quantos]
    com_foto = [(arquivo, link, corte) for arquivo, link in olhados if (corte := parada_no_alto(arquivo))]
    print(f"Vídeos olhados: {len(olhados)}; com a foto do criador parada no alto: {len(com_foto)}")
    pasta = casos_robo.guardar(None, "alto", "amostra", "a foto do criador parada no alto, para o Claude ver") if com_foto else ""
    if not pasta:
        return 0 if olhados else 1
    for numero, (arquivo, link, corte) in enumerate(com_foto, 1):
        link, _, nome = link.partition("#")
        nome, respostas = nome or (narracao._produto(link) or ("",))[0], []
        porque, meio = o_que_sai(arquivo, corte, nome, respostas)
        novo = "" if porque else de_novo(arquivo, os.path.join(pasta, str(numero)), [corte, meio])
        print(f"Amostra {numero}: {corte:.0%} do alto; {porque or (SAIU if novo else NAO_SAIU)}; falta em cada momento: "
              f"{', '.join('sim' if falta else 'não' for falta in respostas) or '—'}; o produto em {meio:.0%} da largura")
        for video, sobra in ((arquivo, "como_veio"), (novo, "aproximado")):
            if video:
                videos.copia_leve(video, os.path.join(pasta, f"{numero}_{sobra}.mp4"))
        if novo:
            os.remove(novo)
    return 0


if __name__ == "__main__":
    sys.exit(fazer_as_amostras(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else VIDEOS_OLHADOS))

"""
O vídeo comprido em que ninguém fala, encurtado pelo servidor antes da edição: os melhores pedaços dele, uma cena por assunto, com os
cortes na batida e uma música só por baixo, sem emenda, da capa ao fim.

Como: o servidor parte o vídeo em pedaços pelas trocas de cena (pedacos), a IA vê três quadros de cada um e escolhe o que abre, os do
meio, na ordem do vídeo, e o que fecha (escolher), e a duração de cada um vai para a batida da música (na_musica, no_compasso). O corte não
aparece no som: a música que acaba sozinha no comprido acaba também no curto, que leva a última parte dela; a que o criador cortou some aos
poucos; e a abertura toca o que vem logo antes do pedaço do curto (videos.lembrar_a_musica). O vídeo em que alguém fala nunca é cortado
(ninguem_fala), nem o que conta um passo a passo, que a IA diz. Sem a resposta dela, ele fica inteiro.

Desligado (LIGADO) em 27/12/2026 pela resposta do Rafael (P481 1): os compridos saem inteiros, na edição que cada um já teria. O código
fica pronto para o dia em que ele quiser. As amostras saem pelo video_ia.yml (curtos-amostras), só nos casos do Claude (casos_robo).
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import api_gemini
import avisar_rafael
import edicao_video
import estilos_da_edicao
import mudancas_rafael
import narracao_shopee_video as narracao
import registro_processos
import separacao_shopee_video as separacao
import videos

logger = logging.getLogger(__name__)

LIGADO = False

# Os exemplos em qualidade total, que vão ao privado do Rafael: só os da última amostra, apagados depois de mandados. Ao Claude, pelos
# casos, vai uma cópia leve de cada um: três vídeos compridos em 1080x1920 passariam do que o GitHub aceita num arquivo.
PASTA_DOS_EXEMPLOS = os.path.expanduser("~/shopee_video/exemplos_curtos")

COMPRIDO = 30.0                 # s: até aqui, o vídeo vai inteiro
ALVO = (17.0, 25.0)             # s do vídeo encurtado, sem a capa e a cena da frase
PEDACO = (1.6, 3.2)             # s de cada pedaço
BEIRADA = 0.12                  # s que ficam de fora em volta da troca de cena, onde os dois quadros se misturam
MAIS_PEDACOS = 28               # quantos a IA vê, um por imagem
PARTES_DO_PEDACO = (0.15, 0.5, 0.85)
SEGUIDOS_DA_CENA = 2            # pedaços em fila da mesma cena: com mais, o vídeo curto para nela, e a pessoa desiste do mesmo jeito
ABERTURA_MAIS_LONGA = 4.6       # s da foto do começo com a cena da frase: o que elas tocam vem logo antes do pedaço do curto
SUMICO_DA_MUSICA = 2.5          # s do fim em que some a música que o criador cortou; a que acaba sozinha só leva o SUMICO_DO_FIM_DELA
SUMICO_DO_FIM_DELA = 0.3

PROCESSO = "edição do vídeo: encurtado"
ENCURTADO, INTEIRO = "encurtado", "fica inteiro"
COM_FALA, SEM_OUVIR = "alguém fala", "não deu para ouvir o vídeo"
SEM_A_IA, PASSO_A_PASSO, POUCOS = "sem a resposta da IA", "a IA disse que é um passo a passo", "poucos pedaços bons"

PEDIDO = (
    "As imagens são os pedaços de um vídeo de {segundos} segundos, sem ninguém falando, que mostra este produto: {nome}. Cada imagem é um "
    "pedaço, na ordem do vídeo, com o número dele e três quadros (o começo, o meio e o fim).\n"
    "O vídeo está comprido demais, e quem assiste desiste antes do fim. Escolha os pedaços de um vídeo curto, com uns {quantos} pedaços no "
    "total, que mostre o produto melhor do que o comprido.\n"
    "- \"abre\": o pedaço que mostra o produto mais bonito e mais claro, inteiro ou quase, que faz a pessoa parar para olhar.\n"
    "- \"meio\": os pedaços do meio, na ordem do vídeo, um assunto por pedaço: o produto sendo usado, cada parte dele, cada função, cada "
    "cor. Nunca dois que mostram a mesma coisa do mesmo jeito.\n"
    "- \"fecha\": o último, com o produto inteiro ou o resultado.\n"
    "Deixe de fora o pedaço parado, tremido, escuro ou desfocado, o que não mostra o produto, o que tem a mão tampando o produto, o que "
    "mostra preço, telefone, site ou nome de loja, o que só mostra a etiqueta da loja, o código de barras ou o papel que veio junto, e o "
    "que tem um texto que começa ou acaba noutro pedaço.\n"
    "{cenas}"
    "\"passo_a_passo\": true só quando o vídeo ensina uma coisa em etapas que não fazem sentido se faltar uma (uma receita, uma "
    "montagem).\n"
    "Responda só com um JSON, como {{\"abre\": 7, \"meio\": [2, 4, 9, 12, 15, 18], \"fecha\": 21, \"passo_a_passo\": false}}."
)


def _registrar(resultado, detalhe):
    registro_processos.registrar("shopee_video", PROCESSO, resultado, detalhe, ok=None)


# --- O que dá para encurtar ---

def ninguem_fala(video):
    """
    "" quando ninguém fala no vídeo; senão, o porquê fixo. A música cantada tem palavras, que o reconhecimento de voz ouve: quem diz se é
    fala ou canto é a IA (separacao.alguem_fala).
    """
    if videos.mudo(video) or narracao.sem_fala(video):
        return ""
    fala = separacao.alguem_fala(video)
    return SEM_OUVIR if fala is None else COM_FALA if fala else ""


def trocas_de_cena(video, duracao):
    """
    [(início, fim)] de cada troca de cena do vídeo, na ordem (videos.trocas_de_cena), sem as das duas pontas: a mistura de duas cenas
    nunca pode sobrar na ponta de um pedaço.
    """
    return [(inicio, fim) for inicio, fim in videos.trocas_de_cena(video) if BEIRADA < inicio and fim < duracao - BEIRADA]


def pedacos(video, duracao):
    """
    O vídeo inteiro em pedaços [(início, fim)], na ordem: cada cena dele, a comprida em partes iguais de até PEDACO[1] s e as curtinhas
    seguidas juntas, sem a BEIRADA da troca de cena. No vídeo comprido demais para a IA ver tudo, os pedaços são maiores (MAIS_PEDACOS).
    """
    trocas = trocas_de_cena(video, duracao)
    cenas = []
    for inicio, fim in zip([0.0] + [fim for _inicio, fim in trocas], [inicio for inicio, _fim in trocas] + [duracao]):
        if cenas and cenas[-1][1] - cenas[-1][0] < PEDACO[0]:
            cenas[-1] = (cenas[-1][0], fim)
        else:
            cenas.append((inicio, fim))
    if len(cenas) > 1 and cenas[-1][1] - cenas[-1][0] < PEDACO[0]:
        ultima = cenas.pop()
        cenas[-1] = (cenas[-1][0], ultima[1])
    maior = max(PEDACO[1], duracao / (MAIS_PEDACOS * 0.8))
    partes = []
    for inicio, fim in cenas:
        inicio, fim = inicio + (BEIRADA if inicio else 0.0), fim - BEIRADA
        quantas = max(1, math.ceil((fim - inicio) / maior))
        cada = (fim - inicio) / quantas
        partes += [(round(inicio + i * cada, 3), round(inicio + (i + 1) * cada, 3)) for i in range(quantas)]
    return partes[:MAIS_PEDACOS]


# --- A escolha ---

def _inteiro_de(valor, quantos):
    return valor if type(valor) is int and 1 <= valor <= quantos else None


def _os_da_resposta(resposta, quantos):
    """(os números dos pedaços na ordem do vídeo curto, se é um passo a passo) da resposta da IA; ([], False) sem ela."""
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else {}
    except ValueError:
        dados = {}
    if not isinstance(dados, dict):
        return [], False
    abre, fecha = _inteiro_de(dados.get("abre"), quantos), _inteiro_de(dados.get("fecha"), quantos)
    do_meio = dados.get("meio") if isinstance(dados.get("meio"), list) else []
    meio = sorted({n for n in do_meio if _inteiro_de(n, quantos)} - {abre, fecha})
    return [n for n in [abre, *meio, fecha if fecha != abre else None] if n], dados.get("passo_a_passo") is True


def _emendam(partes, numero):
    """O pedaço seguinte a este (o número dele) continua a mesma cena? Entre duas cenas, fica de fora a BEIRADA da troca."""
    return numero < len(partes) and partes[numero][0] - partes[numero - 1][1] < 0.01


def _das_mesmas_cenas(partes):
    """A linha do pedido com os pedaços de cada cena comprida, de que só entram SEGUIDOS_DA_CENA em fila; "" sem nenhuma."""
    cenas, comeca = [], 1
    for numero in range(1, len(partes) + 1):
        if not _emendam(partes, numero):
            if numero - comeca >= SEGUIDOS_DA_CENA:
                cenas.append(f"{comeca} a {numero}")
            comeca = numero + 1
    return (f"Estes pedaços são da mesma cena, sem corte entre eles: {'; '.join(cenas)}. De cada uma, escolha poucos e nunca três em "
            "fila: a tela parada na mesma coisa cansa.\n") if cenas else ""


def _sem_parar_na_cena(numeros, partes):
    """
    Os pedaços escolhidos com até SEGUIDOS_DA_CENA em fila na mesma cena: da fila maior ficam o primeiro e o último, os mais
    diferentes entre si. No relógio de 27/12/2026, quase 9 dos 22 segundos eram a mesma lista rolando na tela.
    """
    saida, fila = [], []
    for numero in [*numeros, 0]:
        if fila and not (numero == fila[-1] + 1 and _emendam(partes, fila[-1])):
            saida += fila if len(fila) <= SEGUIDOS_DA_CENA else [fila[0], fila[-1]]
            fila = []
        fila.append(numero)
    return saida


def _que_cabem(numeros, partes):
    """Os pedaços escolhidos que cabem no ALVO: do meio saem antes os que emendam no vizinho, que mostram quase a mesma coisa."""
    numeros = list(numeros)

    def total():
        return sum(partes[n - 1][1] - partes[n - 1][0] for n in numeros)
    while total() > ALVO[1] and len(numeros) > 3:
        do_meio = range(1, len(numeros) - 1)
        sai = next((i for i in reversed(do_meio) if abs(numeros[i] - numeros[i - 1]) == 1 or abs(numeros[i + 1] - numeros[i]) == 1),
                   len(numeros) // 2)
        numeros.pop(sai)
    return numeros


def escolher(video, nome, duracao, partes):
    """([(início, fim)] do vídeo curto, na ordem dele, ""), ou ([], o porquê fixo) quando ele fica inteiro."""
    quantos = max(5, round(sum(ALVO) / 2 / (sum(fim - inicio for inicio, fim in partes) / len(partes))))
    resposta = estilos_da_edicao.perguntar_com_as_imagens(video, partes, duracao, PEDIDO.format(
        nome=nome, segundos=round(duracao), quantos=quantos, cenas=_das_mesmas_cenas(partes)), partes=PARTES_DO_PEDACO)
    numeros, passo_a_passo = _os_da_resposta(resposta, len(partes))
    if passo_a_passo:
        return [], PASSO_A_PASSO
    if not numeros:
        return [], SEM_A_IA
    escolhidos = [partes[n - 1] for n in _que_cabem(_sem_parar_na_cena(numeros, partes), partes)]
    if sum(fim - inicio for inicio, fim in escolhidos) < ALVO[0] * 0.8:
        return [], POUCOS
    return escolhidos, ""


# --- A batida ---

def _da_cena(inicio, fim, trocas, duracao):
    """(de onde, até onde) o pedaço pode crescer sem mostrar a cena de antes nem a de depois (trocas: as de trocas_de_cena)."""
    return (max([acaba + BEIRADA for comeca, acaba in trocas if comeca < inicio + BEIRADA], default=0.0),
            min([comeca - BEIRADA for comeca, acaba in trocas if acaba > fim - BEIRADA], default=duracao - BEIRADA))


def no_compasso(escolhidos, compasso, trocas, duracao):
    """
    Os pedaços com a duração mudada um pouquinho para cada corte cair na batida da música, sem nunca passar da cena de cada um
    (trocas: as do vídeo comprido, trocas_de_cena). compasso: (o tempo entre as batidas, a primeira delas), em segundos do curto; sem ele,
    ou sem uma batida perto, o pedaço fica como veio.
    """
    if not compasso:
        return list(escolhidos)
    entre, primeira = _sem_pressa(compasso)
    saida, agora = [], 0.0
    for inicio, fim in escolhidos:
        de, ate = _da_cena(inicio, fim, trocas, duracao)
        na_hora = primeira + round((agora + fim - inicio - primeira) / entre) * entre - agora
        cabe = next((tamanho for tamanho in (na_hora, na_hora - entre) if PEDACO[0] * 0.6 <= tamanho <= ate - de + 1e-6), None)
        if cabe is not None:
            inicio = max(de, min(inicio, ate - cabe))
            fim = inicio + cabe
        saida.append((round(inicio, 3), round(fim, 3)))
        agora += fim - inicio
    return saida


def _sem_pressa(compasso):
    """O compasso (no_compasso) com uma batida sim e outra não na música rápida."""
    entre, primeira = compasso
    while entre < 0.42:
        entre *= 2
    return entre, primeira


def _tamanho(partes):
    return sum(fim - inicio for inicio, fim in partes)


def na_musica(escolhidos, video, trocas, duracao):
    """
    (os pedaços com os cortes na batida, o segundo da música em que o curto começa, os segundos em que ela some no fim). A música que acaba
    sozinha no comprido (videos.fim_da_musica) acaba junto com o curto, que leva a última parte dela. A que o criador cortou começa numa
    batida, logo depois do que a abertura toca (ABERTURA_MAIS_LONGA), e some aos poucos.
    """
    compasso = videos.compasso(video)
    entre, primeira = _sem_pressa(compasso) if compasso else (0.0, 0.0)

    def com_a_musica_de(segundo):
        return no_compasso(escolhidos, compasso and (entre, (primeira - segundo) % entre), trocas, duracao)

    fim = videos.fim_da_musica(video)
    if fim:
        # O curto acaba na batida mais perto do fim dela. Mudar o tamanho dele muda o segundo em que a música começa, e a conta volta.
        fim = primeira + round((fim - primeira) / entre) * entre if entre else fim
        de = fim - _tamanho(escolhidos)
        for _vez in range(6):
            partes = com_a_musica_de(de)
            antes, de = de, fim - _tamanho(partes)
            if abs(de - antes) < 0.02 and de >= ABERTURA_MAIS_LONGA:
                return partes, round(de, 3), SUMICO_DO_FIM_DELA
    for de in (primeira + math.ceil((ABERTURA_MAIS_LONGA - primeira) / entre) * entre if entre else ABERTURA_MAIS_LONGA, 0.0):
        partes = com_a_musica_de(de)
        if de + _tamanho(partes) <= duracao:
            break
    return partes, round(de, 3), SUMICO_DA_MUSICA


# --- O vídeo curto ---

def cortar(video, escolhidos, destino, de=0.0, some=SUMICO_DA_MUSICA):
    """
    Grava em destino o vídeo só com os pedaços escolhidos. Com música, ela toca por baixo sem emenda, do segundo `de` dela em diante, e
    some nos últimos `some` segundos (na_musica); no vídeo só com barulho, cada pedaço leva o som dele. Devolve "" ou o motivo fixo.
    """
    com_musica = not videos.mudo(video) and videos.soa_como_musica(video)
    motivo = videos.com_cortes_e_ritmo(video, [(inicio, fim, 1.0) for inicio, fim in escolhidos], destino)
    if motivo or not com_musica:
        return motivo
    curto = videos.duracao(destino)
    with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino))) as pasta:
        pronto = os.path.join(pasta, "com_a_musica.mp4")
        try:
            feito = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", destino, "-i", video, "-filter_complex",
                                    f"[1:a:0]atrim=start={de:.3f},asetpts=PTS-STARTPTS,apad,atrim=0:{curto:.3f},"
                                    f"afade=t=out:st={max(0.0, curto - some):.3f}:d={some}:curve=qua[a]", "-map", "0:v", "-map", "[a]",
                                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", pronto],
                                   capture_output=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return "o ffmpeg não pôs a música"
        if feito.returncode != 0 or not os.path.exists(pronto):
            return "o ffmpeg não pôs a música"
        os.replace(pronto, destino)
    videos.lembrar_a_musica(destino, video, de)
    return ""


def encurtar(video, nome, destino):
    """
    Grava em destino o vídeo comprido sem fala encurtado e devolve os pedaços usados [(início, fim)]; [] quando ele fica inteiro, com o
    porquê no registro. nome: o do produto, para a IA.
    """
    duracao = videos.duracao(video)
    if not nome or duracao <= COMPRIDO:
        return []
    porque = ninguem_fala(video)
    escolhidos = []
    if not porque:
        escolhidos, porque = escolher(video, nome, duracao, pedacos(video, duracao))
    if not porque:
        escolhidos, de, some = na_musica(escolhidos, video, trocas_de_cena(video, duracao), duracao)
        porque = cortar(video, escolhidos, destino, de, some)
    if porque:
        _registrar(INTEIRO, porque)
        return []
    _registrar(ENCURTADO, f"{duracao:.0f} s em {sum(fim - inicio for inicio, fim in escolhidos):.0f} s, {len(escolhidos)} pedaços"
               + (", na batida" if videos.compasso(video) else "") + (", até o fim da música" if some == SUMICO_DO_FIM_DELA else ""))
    return escolhidos


PRAZO_A_MAIS_S = 45             # s de IA que o comprido pede a mais no vídeo pedido na hora: ouvir se há fala e ver os pedaços


def para_postar(video, nome, destino):
    """
    destino, com o vídeo encurtado, para a edição usar no lugar do comprido, ou "" quando ele vai inteiro (encurtar). Desligado (LIGADO) ou
    com um erro, vai sempre inteiro. Usado pelos rascunhos do robô (robo_shopee_video), pelo modo assistente e pelo grupo dos amigos
    (assistente_shopee_video._editar), antes da narração e da separação da voz.
    """
    if not LIGADO or not nome or videos.duracao(video) <= COMPRIDO:
        return ""
    api_gemini.prazo_a_mais(PRAZO_A_MAIS_S)
    try:
        return destino if encurtar(video, nome, destino) else ""
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] O vídeo comprido vai inteiro, o encurtador deu erro: {type(e).__name__}")
        _registrar(INTEIRO, f"erro: {type(e).__name__}")
        return ""


# --- As amostras para o Rafael ver (P475 1) ---

VIDEOS_OLHADOS = 250               # os compridos são poucos: a fila do Viral e o pack inteiros
ESTILOS_DAS_AMOSTRAS = (estilos_da_edicao.DINAMICO, estilos_da_edicao.NORMAL, estilos_da_edicao.ZOEIRA)
DO_CLAUDE = "mudanca_curto"         # o vídeo que o Claude mandou para a amostra, com o link do produto gravado no arquivo


def _link_no_arquivo(caminho):
    """O link do produto que o Claude gravou no próprio arquivo do vídeo (videos.comentario_do_arquivo); "" sem ele."""
    dito = videos.comentario_do_arquivo(caminho)
    return dito if dito.startswith("https://") else ""


def _candidatos(do_claude=DO_CLAUDE):
    """[(arquivo, link)]: primeiro os que o Claude mandou (o começo do nome deles), depois os da Fonte dos Vídeos ainda não usados."""
    pasta = mudancas_rafael.PASTA_DOS_VIDEOS
    nomes = sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []
    mandados = [os.path.join(pasta, nome) for nome in nomes if nome.startswith(do_claude)]
    da_fonte = [(arquivo, link) for _id, arquivo, link, _legenda in narracao._candidatos()]
    return [(arquivo, _link_no_arquivo(arquivo)) for arquivo in mandados] + da_fonte


def compridos(quantos=VIDEOS_OLHADOS):
    """[(arquivo, link, duração)] dos candidatos compridos, sem ouvir nem perguntar nada à IA."""
    saida, olhados = [], 0
    for arquivo, link in _candidatos():
        if olhados >= quantos:
            break
        if arquivo and link and os.path.exists(arquivo) and arquivo.lower().endswith(".mp4"):
            olhados += 1
            duracao = videos.duracao(arquivo)
            if duracao > COMPRIDO:
                saida.append((arquivo, link, duracao))
    return saida


def contar():
    """No log, só os números: quantos dos próximos vídeos passam de COMPRIDO, e em quantos ninguém fala (sem a IA)."""
    achados = compridos()
    sem_fala = [round(duracao) for arquivo, _link, duracao in achados if videos.mudo(arquivo) or narracao.sem_fala(arquivo)]
    print(f"Compridos (mais de {COMPRIDO:.0f} s): {len(achados)}; sem palavra nenhuma: {len(sem_fala)}, de {sem_fala} s")
    return 0


def fazer_as_amostras(quantas=3, de_novo=None):
    """
    No servidor: `quantas` amostras, cada uma com o vídeo como veio, o inteiro editado e o encurtado editado, no mesmo estilo: os dois
    editados na PASTA_DOS_EXEMPLOS e uma cópia leve de tudo nos casos do Claude (casos_robo). de_novo: {os segundos do vídeo como veio:
    (o número, a versão, "inteiro", "curto" ou "" para as duas)} das únicas a refazer, com as outras no lugar. Nada é postado nem
    mandado a ninguém, e o log só tem números e motivos fixos.
    """
    import casos_robo
    pasta = casos_robo.guardar(None, "curtos", "amostra", "o vídeo comprido sem fala encurtado (P475 1), para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    so_estes, faltam = bool(de_novo), dict(de_novo or {})
    if so_estes:
        quantas = len(faltam)
    else:
        shutil.rmtree(PASTA_DOS_EXEMPLOS, ignore_errors=True)
    os.makedirs(PASTA_DOS_EXEMPLOS, exist_ok=True)
    feitas = 0
    for arquivo, link, duracao in compridos():
        if feitas >= quantas:
            break
        if duracao > 61 or so_estes and round(duracao) not in faltam:    # a Shopee Vídeo aceita até 1 minuto
            continue
        produto = narracao._produto(link)
        if not produto:
            continue
        nome, foto, _link = produto
        numero, versao = faltam[round(duracao)] if so_estes else (feitas + 1, "")
        comeco, curto = time.monotonic(), os.path.join(PASTA_DOS_EXEMPLOS, f"{numero}_curto_sem_edicao.mp4")
        # Só uma das versões: o encurtado de antes fica, com os pedaços que a IA já escolheu.
        usados = encurtar(arquivo, nome, curto) if not versao else [(0.0, videos.duracao(curto))]
        if not usados:
            motivo = registro_processos.sequencia("shopee_video", PROCESSO, "2000-01-01 00:00:00")
            print(f"Vídeo de {duracao:.0f} s fica inteiro: {motivo[-1][3] if motivo else 'sem o porquê'}")
            continue    # o pedido segue de pé para outro do mesmo tamanho, e nunca passa para um vídeo que não foi pedido
        faltam.pop(round(duracao), None)
        estilo = ESTILOS_DAS_AMOSTRAS[(numero - 1) % len(ESTILOS_DAS_AMOSTRAS)]
        como, anotado = [], {}
        for entrada, sobra in ((arquivo, "inteiro"), (curto, "curto")):
            if versao not in ("", sobra):
                continue
            destino = os.path.join(PASTA_DOS_EXEMPLOS, f"{numero}_{sobra}.mp4")
            estilos_da_edicao.ULTIMO.clear()
            motivo, jeito, _detalhe = edicao_video.editar_para_postar(entrada, foto, destino, nome, estilo=estilo,
                                                                      anotar=anotado.setdefault(sobra, {}))
            lugar = registro_processos.sequencia("shopee_video", estilos_da_edicao.PROCESSO_DO_LUGAR, "2000-01-01 00:00:00")
            anotado[sobra].update(textos_do_estilo=(estilos_da_edicao.ULTIMO.get("marcas") or {}).get("diario") or [],
                                  lugar_dos_textos=[str(valor) for valor in lugar[-1][2:4]] if lugar else [])
            segundos = f" ({videos.duracao(destino):.0f} s)" if os.path.exists(destino) else ""
            como.append(f"{sobra}: {motivo or jeito}{segundos}")
        for video, sobra in ((arquivo, "como_veio"), (curto, "curto_sem_edicao"), *(
                (os.path.join(PASTA_DOS_EXEMPLOS, f"{numero}_{sobra}.mp4"), sobra) for sobra in ("inteiro", "curto"))):
            if os.path.exists(video) and not videos.copia_leve(video, os.path.join(pasta, f"{numero}_{sobra}.mp4")):
                como.append(f"sem a cópia leve ({sobra})")
        with open(os.path.join(pasta, f"{numero}.json"), "w", encoding="utf-8") as saida:
            json.dump({"nome": nome, "link": link, "pedacos": usados, "duracao": duracao, "estilo": estilo, "como": como,
                       "anotado": anotado}, saida, ensure_ascii=False, indent=1, default=list)
        with open(os.path.join(pasta, f"{numero}_foto.jpg"), "wb") as saida:
            saida.write(foto)
        feitas += 1
        print(f"Amostra {numero}: {estilo}, {duracao:.0f} s em {sum(fim - inicio for inicio, fim in usados):.0f} s, {len(usados)} pedaços, "
              f"{time.monotonic() - comeco:.0f} s de trabalho; {'; '.join(como)}")
    print(f"Amostras nos casos: {feitas} de {quantas}")
    return 0 if feitas else 1


def mandar_as_amostras(quais):
    """
    As amostras que o Claude viu e aprovou (quais: os números, separados por vírgula) no privado do Rafael, em qualidade total: um álbum
    por vídeo, com o inteiro ao lado do encurtado. Com todas mandadas, a pasta sai. No log, só quantas foram.
    """
    numeros = [numero.strip() for numero in (quais or "").split(",") if numero.strip().isdigit()]
    foram = 0
    for ordem, numero in enumerate(numeros, 1):
        par = [os.path.join(PASTA_DOS_EXEMPLOS, f"{numero}_{sobra}.mp4") for sobra in ("inteiro", "curto")]
        if not all(os.path.exists(caminho) for caminho in par):
            continue
        inteiro, curto = (round(videos.duracao(caminho)) for caminho in par)
        foram += bool(avisar_rafael.mandar_videos_lado_a_lado(par, (
            f"🎬 Exemplo {ordem} de {len(numeros)} (P475): o mesmo vídeo, inteiro e encurtado pelo servidor.\n\n"
            f"1º: inteiro, como é hoje, com {inteiro} segundos.\n2º: encurtado, com {curto} segundos.\n\nNada está ligado ainda.")))
    print(f"Exemplos mandados: {foram} de {len(numeros)}")
    if not foram or foram != len(numeros):
        return 1
    shutil.rmtree(PASTA_DOS_EXEMPLOS, ignore_errors=True)
    return 0


def main(argumentos):
    if argumentos[:1] == ["contar"]:
        return contar()
    if argumentos[:1] == ["mandar"]:
        return mandar_as_amostras(argumentos[1] if len(argumentos) > 1 else "")
    if argumentos[:1] == ["amostras"]:
        quantas = argumentos[1] if len(argumentos) > 1 else ""
        de_novo = {int(segundos): (int(numero), versao) for numero, segundos, versao in
                   re.findall(r"\b(\d):(\d{2})(?::(inteiro|curto))?\b", quantas)}
        return fazer_as_amostras(int(quantas) if quantas.isdigit() else 3, de_novo or None)
    print("uso: encurta_video.py contar | amostras [QUANTAS ou, para refazer só algumas, NÚMERO:SEGUNDOS[:inteiro|:curto],...] | "
          "mandar N,N,N")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

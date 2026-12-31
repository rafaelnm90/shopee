"""
O comercial feito com a foto do anúncio, para o produto que paga bem e não tem vídeo pronto nos grupos.

Os campeões, os produtos que já venderam pelos vídeos do Rafael, rendem quase toda a comissão dele, e a das lojas das Ofertas
Exclusivas é a maior que ele recebe; e quase nenhum desses produtos aparece em vídeo novo nos grupos. Uma vez por dia, depois da busca
da madrugada (videos_dos_campeoes), o servidor escolhe um campeão sem vídeo por usar, ou um produto delas, ou, sem nenhum que sirva, um
dos produtos em alta da Shopee, e faz um comercial de uns 13 s com a foto do anúncio: o produto recortado (recorte_da_foto),
de pé numa bancada, com sol, sombra de folhas ou de janela e a câmera andando, de longe e nos detalhes (desenho_do_comercial). O
produto é a própria foto, e nada dele muda. O vídeo sai sem texto e sem som e entra na fila dos vídeos que o Rafael posta, como os
outros: a edição põe a capa, a frase, os textos, a música e a chamada.

A foto passa pelo recorte, que diz se o fundo é liso e se o produto está inteiro, e pela IA, que a olha uma vez antes (serve? quais
são os detalhes?) e outra em cima de uns quadros de prova, antes do desenho, que demora. A do campeão que não serve assim, o Claude
recorta à mão, vê em todos os roteiros e manda ao servidor (guardar_o_recorte), que passa a fazer os comerciais dele sozinho, sem a IA.

No banco (chave comercial_da_foto), o que já foi feito e o que não serviu. No registro e no log, só contagens e textos fixos.

    python3 comercial_da_foto.py fotos            põe nos casos as fotos dos anúncios dos candidatos, para o Claude
    python3 comercial_da_foto.py instalar         baixa o modelo do recorte, se falta
    python3 comercial_da_foto.py amostra [N]      faz o comercial de N candidatos (1) e o põe nos casos, sem entrar na fila

O do produto que o Rafael escolhe, com a foto do anúncio ou com a foto ou o print que ele manda, também sai daqui (fazer_o_pedido).

Usado por: videos_dos_campeoes (a vez do dia), video_do_produto (o produto que ele escolhe) e o video_ia.yml. Pedido do Rafael
(25/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import logging
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta

import casos_robo
import db
import epocas
import irmaos_dos_campeoes
import lojas_pela_comissao
import ofertas_exclusivas
import postador_shopee_video as ps
import registro_processos
import videos
from fuso import fuso_horario

logger = logging.getLogger("Comercial_da_Foto")

CHAVE = "comercial_da_foto"
LIGADO = True
PASTA = os.path.expanduser("~/shopee_video/comerciais")
PROCESSO = "campeões: comercial da foto"
FORMATO = "%Y-%m-%d %H:%M:%S"
# Depois da busca dos vídeos (3h), com a cota grátis da IA já virada, e antes do 1º vídeo do dia.
HORA = 4
GUARDADOS = 2                               # quantos comerciais por usar já bastam, fora os dos campeões, um de cada, e os da época
DA_EPOCA_GUARDADOS = 3                      # os da próxima data do comércio por usar: com estes na fila, a noite é dos outros
MINUTOS_SEM_MEDIDA = 10
_UM_POR_VEZ = asyncio.Lock()                # o do dia e o pedido desenham com o servidor inteiro
FOTOS_POR_DIA, PELA_IA = 60, 12             # as fotos olhadas no dia, e quantas delas podem ir à IA
POR_LOJA, DAS_LOJAS = 15, 80                # os anúncios de cada loja das Ofertas Exclusivas, e quantos ao todo
# O mesmo produto ganha outro comercial, com outros cenários, depois deste tempo; a foto que não serve é olhada de novo depois do outro.
DIAS_DO_MESMO, DIAS_DO_RECUSADO, FEITOS_GUARDADOS = 21, 30, 60
DIAS_DO_CAMPEAO = 7                         # o campeão pode voltar até 3 vezes em 7 dias (P323 1): por semana, um comercial dele
ESPERA_DO_RECORTE, ESPERA_DA_PROVA, ESPERA_DO_DESENHO = 300, 300, 75 * 60     # s, no servidor
AQUI = os.path.dirname(os.path.abspath(__file__))
# O que os programas do recorte e do desenho usam, sem trazer o OpenCV para a memória do robô (o teste confere).
MODELO_DO_RECORTE = os.path.join(os.path.expanduser("~"), "shopee_video", "recorte", "isnet-general-use.onnx")
VEZES_DA_FOTO, FOCO, ALTURA_DO_PRODUTO = 2, 2700, 0.68
# O recorte que o Claude faz à mão, do campeão cuja foto o servidor recusa (a caixa com a marca ao lado, a viseira transparente, o par num
# cenário): o produto com a transparência (png) e as medidas do recorte com as respostas do PROMPT_DA_FOTO (json). Vem no pacote dos
# vídeos editados (edicao_claude), e cada parte começa com isto:
RECORTES = os.path.join(os.path.dirname(MODELO_DO_RECORTE), "do_claude")
PARTES_DO_RECORTE = {"png": b"\x89PNG", "json": b"{"}

FEITO, SEM_FOTO, SEM_RESPOSTA = "feito", "a foto do anúncio não veio", "sem resposta da IA"
SEM_RECORTE, SEM_DESENHO = "o recorte não saiu", "o desenho não terminou"
NAO_SO_O_PRODUTO, POR_CIMA = "a foto não é só do produto", "a foto tem algo por cima do produto"
NAO_FICA_DE_PE, DE_CIMA, PERSONAGEM = "o produto não fica de pé", "a foto é vista de cima", "tem personagem ou marca de outro"
TRANSPARENTE = "o fundo aparece através do produto"
# Por que a prova não passou: o que a IA vê nela (a resposta de cada pergunta que a deixa passar).
PROVA_RUIM = "a prova não ficou boa"
DA_PROVA = {"inteiro": (True, f"{PROVA_RUIM}: falta um pedaço"), "sobra": (False, f"{PROVA_RUIM}: sobrou fundo"),
            "apoiado": (True, f"{PROVA_RUIM}: parece solto no ar"), "de_verdade": (True, f"{PROVA_RUIM}: não parece de verdade")}
SEM_O_PRODUTO = "não achei o produto na foto"
# O que não diz nada contra a foto: o produto é olhado de novo no dia seguinte.
DE_NOVO = (SEM_FOTO, SEM_RESPOSTA, SEM_RECORTE, SEM_DESENHO)
# Os que custaram um pedido à IA (a prova, dois); os outros são do recorte ou da foto que não veio.
DA_IA = (SEM_RESPOSTA, NAO_SO_O_PRODUTO, POR_CIMA, PERSONAGEM, TRANSPARENTE, DE_CIMA, NAO_FICA_DE_PE, SEM_O_PRODUTO,
         *(motivo for _boa, motivo in DA_PROVA.values()))

GRAUS = 28                                  # a foto vista de mais alto não combina com a bancada
DE_CIMA_UM_POUCO = 8                        # daqui em diante, a câmera de perto fica na altura da foto
# Os dois pontos vistos de perto: a que distância um do outro, na medida da cena, e quantos px acima do meio da tela.
LONGE_UM_DO_OUTRO, ACIMA_DO_MEIO = 0.16, 100
# O lugar do produto na tela de 1080x1920, em px: abaixo da miniatura e dos textos da edição, que vão no alto, um ao lado do outro
# (estilos_da_edicao.PE_NO_COMERCIAL), e acima do cartão do produto do app; e onde fica o pé do que está de pé, logo acima da seta.
ALTO_DO_LIVRE, PE_DO_LIVRE, PE_ACIMA_DA_SETA = 515, 1230, 1035
ESCALA_DA_PROVA = 0.4

CENARIOS = {"pedra": "parede de barro, bancada de pedra clara e sombra de palmeira (moda, calçado, bolsa, verão)",
            "madeira": "madeira e a luz do sol pela janela (casa, cozinha, decoração, papelaria, brinquedo)",
            "marmore": "parede clara, mármore e sombra de ramos (beleza, joia, bebê, louça, perfume)",
            "cimento": "cimento e a luz de uma persiana (ferramenta, esporte, eletrônico, carro)"}
# A cor da mesa de cada um, para o produto deitado, e a que distância dela a dele some. E as cores de parede: vai a que mais se separa
# das cores do produto.
MESAS, DA_COR_DELE = {"pedra": "#cdbda4", "madeira": "#a9784e", "marmore": "#d9d6d1", "cimento": "#9b9a97"}, 20
PAREDES = {"pedra": ("#b98a6c", "#c7ae8e", "#8fa08a", "#7f95a3"), "madeira": ("#6f7a5e", "#cdbfa8", "#4f6d75", "#a5654c"),
           "marmore": ("#c9a79c", "#b9c3b4", "#a9bac6", "#d8ccbd"), "cimento": ("#6b7378", "#8f8f8d", "#54616e", "#a08a74")}

PROMPT_DA_FOTO = (
    'Esta é a foto do anúncio de "{nome}", na Shopee. Com ela, um programa vai recortar o produto do fundo branco e pô-lo de pé numa '
    "bancada, ou deitado numa mesa e visto de cima, com sol e sombra, para um comercial. Olhe a foto e responda:\n"
    '- "so_o_produto": ela mostra o produto à venda inteiro num fundo liso, sem pessoa, mão, animal, móvel nem cenário? Um kit do '
    "mesmo produto e o que vem com ele contam como o produto; as letras e as fotos menores em volta não atrapalham.\n"
    '- "da_para_tirar": mesmo num cenário, o produto está inteiro, sem nada na frente nem ninguém segurando, usando ou encostando '
    "nele, e dá para recortar só ele?\n"
    '- "por_cima": há algo que não é do produto em cima dele, tampando um pedaço: letra, preço, selo, seta ou foto menor? Não contam o '
    "que está impresso, costurado ou colado no próprio produto (a etiqueta e o logo da marca) nem a sombra e o reflexo dele no chão.\n"
    '- "em_volta": fora dele, há na foto letra, preço, selo, seta, bolinha de cor, ícone, logo, moldura, foto menor ou outro objeto?\n'
    '- "caixa": a caixa que pega só o produto, inteiro, sem o que está em volta, como [y1, x1, y2, x2], de 0 a 1000 na foto.\n'
    '- "transparente": o fundo branco aparece através dele, como em vidro, plástico transparente, tela, grade ou renda?\n'
    '- "fica_de_pe": do jeito que está na foto, o produto pode estar apoiado numa mesa, com a parte de baixo encostada nela? false '
    "para o que foi fotografado deitado e visto de cima, pendurado, aberto no ar ou no meio de um movimento.\n"
    '- "deitado": com o produto deitado numa mesa e a câmera bem em cima dele, esta mesma imagem pareceria uma foto de verdade? true '
    "para o que é baixo ou se abre na mesa e aparece por inteiro de cima ou bem de frente: chinelo, sandália, roupa aberta ou dobrada, "
    "toalha, tapete, joia, capa de celular, bolsa ou mochila de frente, ferramenta, talher, kit de peças lado a lado. false para o que "
    "a foto mostra de três quartos, com a profundidade dele aparecendo, ou que só existe em pé: panela, garrafa, luminária, móvel, "
    "eletrônico, caixa.\n"
    '- "no_chao": é um móvel ou outra coisa que fica no chão da casa, e não em cima de uma mesa ou bancada (cadeira, banqueta, cômoda, '
    "rack, sapateira, berço, bicicleta, mala grande)?\n"
    '- "graus": de quanto acima a câmera o vê: 0 bem de frente, na altura dele; 15 um pouco de cima; 45 bem de cima; 90 de cima.\n'
    '- "personagem": há nele personagem de desenho, filme ou jogo, time de futebol, o logo de uma marca famosa que parece cópia, ou uma '
    "imitação dela (o nome com uma letra trocada, o logo quase igual, a estampa de letras e símbolos repetidos que copia a dela)?\n"
    '- "detalhes": os dois pontos do produto que mais dão vontade de comprar, vistos de perto (o acabamento, a costura, o painel, o '
    "fecho, o material), longe um do outro, cada um como [y, x], de 0 a 1000 na foto.\n"
    '- "cenario" e "segundo": os dois lugares que mais combinam com ele, diferentes um do outro, entre estes: {cenarios}.\n'
    'Responda só com um JSON: {{"so_o_produto": true ou false, "da_para_tirar": true ou false, "por_cima": true ou false, '
    '"em_volta": true ou false, "caixa": [y1, x1, y2, x2], "transparente": true ou false, '
    '"fica_de_pe": true ou false, "deitado": true ou false, "no_chao": true ou false, "graus": número, "personagem": true ou false, '
    '"detalhes": [[y, x], [y, x]], "cenario": "...", "segundo": "..."}}')

PROMPT_DA_PROVA = (
    'A 1ª imagem é a foto do anúncio de "{nome}". As outras são quadros de um comercial feito com ela: o produto foi recortado do fundo '
    "branco e posto {onde}, com sol e sombra; nas de perto, a câmera corta o produto de propósito. Olhe os quadros com olho "
    "crítico, como quem vai comprar, e responda:\n"
    '- "inteiro": o produto está igual ao da foto, sem pedaço comido nem apagado pelo recorte?\n'
    '- "sobra": ficou nele, em volta ou nos vãos (a alça, entre as pernas), um pedaço do fundo branco da foto, o reflexo dele no chão '
    "da foto ou algo que não é dele?\n"
    '- "apoiado": ele parece mesmo apoiado ali, sem flutuar nem afundar?\n'
    '- "de_verdade": a cena parece uma foto de verdade, com o produto num lugar em que ele ficaria mesmo?\n'
    'Responda só com um JSON: {{"inteiro": true ou false, "sobra": true ou false, "apoiado": true ou false, "de_verdade": true ou '
    'false}}')


PROMPT_DO_PRINT = (
    'Esta imagem foi mandada para mostrar o produto "{nome}": pode ser uma foto dele ou o print de um anúncio, com a tela do celular '
    "em volta. Ache nela a foto maior e mais limpa do produto e dê a caixa que pega só ele, inteiro, sem as letras, os preços e os "
    'botões da tela, como [y1, x1, y2, x2], de 0 a 1000 na imagem. Responda só com um JSON: {{"achei": true ou false, "caixa": [y1, x1, '
    'y2, x2]}}')


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def tem_o_modelo():
    """O modelo do recorte já está no servidor (recorte_da_foto.py instalar)?"""
    return os.path.exists(MODELO_DO_RECORTE)


# --- Os candidatos ---

DO_PRODUTO = ("nome", "link", "imagem", "valor", "vendas", "nota", "irmao", "loja", "pela_comissao")


def _fora(agora, dias=DIAS_DO_MESMO):
    """
    Os produtos que não ganham um comercial agora: o postado que ainda não volta, o que já tem vídeo na fila, o que ganhou um há menos
    de tantos dias e os de foto olhada há pouco.
    """
    import robo_shopee_video as robo
    import videos_dos_campeoes
    estado = ler()
    corte = (agora - timedelta(days=dias)).strftime(FORMATO)
    recusa = (agora - timedelta(days=DIAS_DO_RECUSADO)).strftime(FORMATO)
    return (set(robo.produtos_que_nao_voltam(agora)) | {video["item"] for video in videos_dos_campeoes.por_usar()}
            | {feito["item"] for feito in estado.get("feitos") or [] if feito["em"] >= corte}
            | {item for item, quando in (estado.get("recusados") or {}).items() if quando >= recusa})


def _data_da_vez(agora, ultimos):
    """
    (data, nome) da data do comércio ou da estação que ganha o comercial desta noite (videos_da_epoca.datas_do_comercial), ou None. Uma
    noite é delas, e a outra, dos outros produtos, para os campeões não perderem a vez, sem passar de DA_EPOCA_GUARDADOS por usar de cada
    uma. A data e a estação se revezam nas noites delas (o clima, pedido do Rafael de 30/12/2026).
    """
    import videos_da_epoca
    import videos_dos_campeoes
    if ultimos and ultimos[-1].get("epoca"):
        return None
    na_fila = [video.get("epoca") for video in videos_dos_campeoes.por_usar() if video.get("comercial")]
    cabem = [epoca for epoca in videos_da_epoca.datas_do_comercial(agora) if na_fila.count(epoca[1]) < DA_EPOCA_GUARDADOS]
    ultima = next((feito["epoca"] for feito in reversed(ultimos or []) if feito.get("epoca")), "")
    return next((epoca for epoca in cabem if epoca[1] != ultima), cabem[0] if cabem else None)


def _em_alta(agora, fora):
    """Os produtos em alta da Shopee, na ordem em que o robô escolhe o do vídeo de IA (a época, o que vende mais, o que paga mais)."""
    import robo_shopee_video as robo
    try:
        ofertas, _de_onde = robo.ofertas_para_o_video_de_ia(agora)
        bons, _contas = robo.candidatos_do_video_de_ia(ofertas, fora)
        bons, _epoca = robo.pela_epoca([bom for bom in bons if robo.anuncio_bom(robo.NOTA_MINIMA_DO_VIDEO_DE_IA, bom["vendas"])], agora)
        return robo.pelos_dois_niveis(bons, {}, robo.filtros_do_video_de_ia())[0]
    except Exception as erro:
        logger.warning(f"⚠️ [Comercial] Sem os produtos em alta: {type(erro).__name__}")
        return []


async def candidatos(agora=None, so_campeoes=False, ultimos=None):
    """
    Os produtos sem vídeo, um a um: na noite da próxima data do comércio (_data_da_vez, pelos últimos comerciais), os dela
    (videos_da_epoca.para_o_comercial); depois, os campeões (videos_dos_campeoes.para_o_comercial), os irmãos deles
    (irmaos_dos_campeoes, com a oferta de agora), os das lojas das Ofertas Exclusivas, os das lojas que mais pagam (lojas_pela_comissao,
    idem) e, por fim, os em alta da Shopee, os mesmos do vídeo de IA do robô. {"item", "nome", "link", "imagem", "valor", "vendas",
    "nota", "irmao", "loja", "pela_comissao"}, com o que houver; no campeão, também "campeao", "unidades" e "comissao", e no da data,
    "comissao", "epoca", "ate" e "busca". so_campeoes: só eles e os da data.
    """
    import videos_da_epoca
    import videos_dos_campeoes
    agora, ultimos = _agora(agora), _os_ultimos() if ultimos is None else ultimos
    epoca = await asyncio.to_thread(_data_da_vez, agora, ultimos)
    if epoca:
        ja_foram = [feito["busca"] for feito in ultimos if feito.get("busca")]
        async for produto in videos_da_epoca.para_o_comercial(epoca, await asyncio.to_thread(_fora, agora), ja_foram, agora):
            yield produto
    dos_campeoes = await asyncio.to_thread(_fora, agora, DIAS_DO_CAMPEAO)
    async for produto in videos_dos_campeoes.para_o_comercial(agora, dos_campeoes):
        yield produto
    if so_campeoes:
        return
    fora = await asyncio.to_thread(_fora, agora)
    for produto in irmaos_dos_campeoes.guardados():
        if produto["id"] not in fora and produto.get("imagem") and await videos_dos_campeoes.anuncio_ainda_serve(produto["id"]):
            fora.add(produto["id"])
            yield {"item": produto["id"], **{campo: produto.get(campo) for campo in DO_PRODUTO}}
    for produto in await ofertas_exclusivas.anuncios_bons(agora, POR_LOJA, DAS_LOJAS):
        if produto["id"] not in fora and produto.get("imagem"):
            fora.add(produto["id"])
            yield {"item": produto["id"], **{campo: produto.get(campo) for campo in DO_PRODUTO}}
    for produto in lojas_pela_comissao.guardados():
        if produto["id"] not in fora and produto.get("imagem") and await videos_dos_campeoes.anuncio_ainda_serve(produto["id"]):
            fora.add(produto["id"])
            yield {"item": produto["id"], **{campo: produto.get(campo) for campo in DO_PRODUTO}}
    for produto in await asyncio.to_thread(_em_alta, agora, fora):
        yield {"item": produto["item"], **{campo: produto.get(campo) for campo in DO_PRODUTO}}


# --- A foto ---

def _foto(endereco):
    try:
        return ps.baixar_foto(endereco)
    except Exception as erro:
        logger.warning(f"⚠️ [Comercial] A foto de um anúncio não baixou: {type(erro).__name__}")
        return None


def _rodar(programa, argumentos, espera):
    """Um dos programas de desenho, à parte e com prioridade baixa; None quando ele não termina."""
    comando = ["nice", "-n", "15", sys.executable, os.path.join(AQUI, programa)] + list(argumentos)
    try:
        return subprocess.run(comando, capture_output=True, text=True, timeout=espera)
    except (OSError, subprocess.SubprocessError) as erro:
        logger.warning(f"⚠️ [Comercial] {programa} não terminou: {type(erro).__name__}")
        return None


def recortar(foto, saida, qualquer_fundo=False):
    """O que o recorte_da_foto.recortar diz da foto, com o produto em saida; {} sem ele."""
    feito = _rodar("recorte_da_foto.py", [foto, saida] + ["--qualquer-fundo"] * qualquer_fundo, ESPERA_DO_RECORTE)
    try:
        return json.loads(feito.stdout)
    except (AttributeError, ValueError):
        return {}


async def _perguntar(pergunta, imagens, campos):
    """A resposta da IA às imagens, ou None sem ela ou sem o sim ou não de cada um dos campos."""
    from api_gemini import gerar_texto_gemini
    visto = ps._json_da_ia(await gerar_texto_gemini(pergunta, [(dados, ps.tipo_da_foto(dados)) for dados in imagens]))
    return visto if isinstance(visto, dict) and all(isinstance(visto.get(campo), bool) for campo in campos) else None


async def cortar_a_dele(foto, nome):
    """
    Da foto (o arquivo) que o Rafael mandou, só o pedaço com o produto, no mesmo arquivo: o print vem com a tela do celular em volta.
    Devolve "" ou por que não deu.
    """
    with open(foto, "rb") as arquivo:
        visto = await _perguntar(PROMPT_DO_PRINT.format(nome=nome), [arquivo.read()], ("achei",))
    if not visto:
        return SEM_RESPOSTA
    return (await asyncio.to_thread(cortar_na_caixa, foto, visto["achei"] and visto.get("caixa")))[1]


def cortar_na_caixa(foto, caixa):
    """
    A foto (o arquivo) só com o pedaço da caixa [y1, x1, y2, x2] (de 0 a 1000), no mesmo arquivo: (a caixa cortada, com a folga, ou None,
    "" ou por que não deu).
    """
    try:
        caixa = [float(valor) for valor in caixa or []]
    except (TypeError, ValueError):
        caixa = []
    if len(caixa) != 4 or caixa[2] - caixa[0] < 50 or caixa[3] - caixa[1] < 50:
        return None, SEM_O_PRODUTO
    cortada = foto + ".jpg"
    feito = _rodar("recorte_da_foto.py", ["cortar", foto, cortada, ",".join(f"{valor:.0f}" for valor in caixa)], ESPERA_DO_RECORTE)
    if feito is None or feito.returncode or not os.path.exists(cortada):
        return None, SEM_RECORTE
    os.replace(cortada, foto)
    return json.loads(feito.stdout)["caixa"], ""


def so_ele(foto, saida, visto):
    """
    O recorte de novo, com a foto antes cortada na caixa do produto que a IA deu: as letras e os selos em volta ficam de fora. Os
    detalhes que ela apontou passam para a medida do pedaço. As medidas do recorte ou só o "motivo".
    """
    cortada, porque = cortar_na_caixa(foto, visto.get("caixa"))
    if porque:
        return {"motivo": porque}
    y1, x1, y2, x2 = cortada
    try:
        visto["detalhes"] = [[(float(y) - y1) / (y2 - y1) * 1000, (float(x) - x1) / (x2 - x1) * 1000]
                             for y, x in visto.get("detalhes") or []]
    except (TypeError, ValueError):
        visto["detalhes"] = []
    return recortar(foto, saida, True)


async def ver_a_foto(foto, nome):
    """O que a IA diz da foto (PROMPT_DA_FOTO), ou None sem a resposta dela."""
    cenarios = "; ".join(f'"{chave}" ({como})' for chave, como in CENARIOS.items())
    visto = await _perguntar(PROMPT_DA_FOTO.format(nome=nome, cenarios=cenarios), [foto],
                             ("so_o_produto", "da_para_tirar", "por_cima", "em_volta", "transparente", "fica_de_pe", "deitado",
                              "no_chao", "personagem"))
    try:
        return visto and dict(visto, graus=float(visto["graus"]))
    except (KeyError, TypeError, ValueError):
        return None


def vai_deitado(visto):
    """O produto vai deitado na mesa e visto de cima: o que não fica de pé (ou a foto vê de cima) e, assim, pareceria de verdade."""
    return visto["deitado"] and (not visto["fica_de_pe"] or visto["graus"] > GRAUS)


def por_que_a_foto_nao_serve(visto, insistir=False):
    """
    Por que a foto não dá um comercial, pelo que a IA viu; "" quando dá. insistir: a do produto que ele pediu, que serve também num
    cenário, se dá para tirar só ele de lá.
    """
    de_pe, sozinho = not vai_deitado(visto), visto["so_o_produto"] or insistir and visto["da_para_tirar"]
    motivos = ((not sozinho, NAO_SO_O_PRODUTO), (visto["por_cima"], POR_CIMA), (visto["personagem"], PERSONAGEM),
               (visto["transparente"], TRANSPARENTE), (de_pe and visto["graus"] > GRAUS, DE_CIMA),
               (de_pe and not visto["fica_de_pe"], NAO_FICA_DE_PE))
    return next((motivo for vale, motivo in motivos if vale), "")


# --- O plano ---

def _lab(cor):
    """A cor (r, g, b), de 0 a 255, no espaço em que a distância é a diferença que o olho vê."""
    r, g, b = (((v / 255 + 0.055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in cor)
    x, y, z = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.9505, 0.2126 * r + 0.7152 * g + 0.0722 * b, \
        (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.089
    fx, fy, fz = (v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116 for v in (x, y, z))
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def parede_que_combina(cenario, cores, menos=()):
    """A cor de parede do cenário que mais se separa das cores do produto ([[r, g, b, parte], ...]), fora as de menos."""
    def separa(parede):
        da_parede = _lab([int(parede[i:i + 2], 16) for i in (1, 3, 5)])
        return sum(cor[3] * min(60, math.dist(da_parede, _lab(cor[:3]))) for cor in cores)
    opcoes = [parede for parede in PAREDES[cenario] if parede not in menos] or list(PAREDES[cenario])
    return max(opcoes, key=separa)


# Os roteiros da câmera: o de sempre (DETALHES) e os outros, sorteados. Com um só, todo comercial parecia o mesmo (pedido do Rafael,
# 25/12/2026, 12h45: o roteiro de antes fica, e os novos entram ao lado dele).
DETALHES, DE_PERTO, LUGARES, LUZ, PASSEIO, CORTES = "detalhes", "de_perto", "lugares", "luz", "passeio", "cortes"
ROTEIROS = {DETALHES: "de longe, os dois detalhes e de longe de novo",
            DE_PERTO: "começa nos detalhes, e a câmera recua até o produto inteiro",
            LUGARES: "o produto parado e o lugar trocando em volta dele, três vezes",
            LUZ: "o sol entrando na cena, como de manhã",
            PASSEIO: "um plano só, sem corte: a câmera passeia pelo produto",
            CORTES: "cortes curtos, de um lado, de perto e do outro"}
SEM_REPETIR = 3                             # quantos comerciais seguidos têm roteiros diferentes
DE_TRES_LUGARES, MACIA = (LUGARES, CORTES), {"macia": True}


def roteiro_da_vez(ultimos, sorteio=random):
    """O roteiro do próximo comercial, sorteado entre os que não saíram nos SEM_REPETIR últimos. ultimos: os feitos, o mais novo no fim."""
    usados = [feito.get("roteiro") or DETALHES for feito in ultimos[-SEM_REPETIR:]]
    return sorteio.choice([roteiro for roteiro in ROTEIROS if roteiro not in usados])


def _os_cenarios(visto, ultimos, cores=(), quantos=2):
    """
    Os cenários do comercial: os que a IA escolheu e, faltando, os outros, sem repetir como primeiro o do último comercial. cores: as do
    produto deitado, que não vai numa mesa da cor dele.
    """
    escolhidos = [c for c in (visto.get("cenario"), visto.get("segundo")) if c in CENARIOS]
    escolhidos = list(dict.fromkeys(escolhidos + list(CENARIOS)))
    if cores:
        separa = {c: math.dist(_lab([int(MESAS[c][i:i + 2], 16) for i in (1, 3, 5)]), _lab(cores[0][:3])) for c in CENARIOS}
        escolhidos.sort(key=lambda c: separa[c] < DA_COR_DELE)
    escolhidos = escolhidos[:quantos]
    return [escolhidos[1], escolhidos[0], *escolhidos[2:]] if ultimos and ultimos[0] == escolhidos[0] else escolhidos


def os_detalhes(visto, medidas, unidade):
    """
    Os dois pontos do produto que a IA apontou, na medida da cena ([(x, y)], o x a partir do meio dele e o y a partir do pé). [] sem os
    dois, com um fora dele ou com um colado no outro: a câmera passeia pelo produto inteiro.
    """
    pontos, (largura, altura) = [], medidas["foto"]
    try:
        for y, x in visto.get("detalhes") or []:
            x, y = float(x) / 1000, float(y) / 1000
            if not (medidas["esquerda"] <= x <= medidas["esquerda"] + medidas["largura"]
                    and medidas["alto"] <= y <= medidas["alto"] + medidas["altura"]):
                return []
            pontos.append(((x - medidas["esquerda"] - medidas["largura"] / 2) * largura / unidade,
                           (medidas["alto"] + medidas["altura"] - y) * altura / unidade))
    except (TypeError, ValueError):
        return []
    return pontos[:2] if len(pontos) >= 2 and math.dist(pontos[0], pontos[1]) >= LONGE_UM_DO_OUTRO else []


def montar_o_plano(foto, medidas, visto, ultimos=(), sorteio=random, roteiro=DETALHES):
    """
    O plano do desenho_do_comercial, num dos ROTEIROS: as tomadas do produto inteiro, em dois ou três cenários, e as dos dois detalhes.
    De perto, a câmera vai aos pontos que a IA apontou (os_detalhes); sem eles, vê o produto largo de lado a lado, e o alto e
    estreito, de cima para baixo. O que vai deitado (vai_deitado) é visto de cima, com a câmera virando devagar. ultimos: os cenários
    do comercial anterior.
    """
    largo, alto = medidas["largura"] * medidas["foto"][0], medidas["altura"] * medidas["foto"][1]
    unidade = max(largo, alto / ALTURA_DO_PRODUTO)      # px da foto do anúncio
    largura, altura, deitado = largo / unidade, alto / unidade, vai_deitado(visto)
    lado, semente, cenas = sorteio.choice((1, -1)), sorteio.randrange(1, 9999), []
    for k, cenario in enumerate(_os_cenarios(visto, ultimos, medidas["cores"] if deitado else (), 3 if roteiro in DE_TRES_LUGARES else 2)):
        parede = parede_que_combina(cenario, medidas["cores"], [cena["parede"] for cena in cenas])
        cenas.append({"cenario": cenario, "parede": parede, "lado": lado * (-1) ** k, "semente": semente + k})
    a, b, c = (*cenas, None)[:3]
    inclina = 0.0 if deitado else math.tan(math.radians(min(24, max(8, visto["graus"]))))

    def olhar(distancia, x=0.0, y=None):
        """
        Para onde a câmera olha (ou na altura y dele): o deitado, com o meio dele no meio do lugar livre; o que está de pé, com o pé
        logo acima da seta da edição, ou mais embaixo, quando o alto dele entraria no lugar dos textos.
        """
        if y is None:
            tamanho = altura * FOCO / distancia                 # px
            pe = (ALTO_DO_LIVRE + PE_DO_LIVRE + tamanho) / 2 if deitado \
                else min(PE_DO_LIVRE, max(PE_ACIMA_DA_SETA, ALTO_DO_LIVRE + tamanho))
            y = (pe - 960) * distancia / FOCO
        return [round(x, 4), round(y, 4)]

    # Cada ponto da câmera: (o x dela, a distância, para onde olha, quanto sobe para ver de cima, quantos graus vira).
    def lugar_da_camera(ponto):
        x, distancia, olha, sobe, _giro = ponto
        return [round(x, 4), round(olha[1] + distancia * inclina * sobe, 4), round(distancia, 4)]

    def inteiro(x, distancia, giro=0.0):
        return x * lado, distancia, olhar(distancia), 1.0, giro * lado

    def de_longe(x, vezes, giro):
        """O produto inteiro. vezes: a distância em que ele enche a largura da tela. O deitado quase não sai do lugar, e a câmera vira."""
        return inteiro(x * 0.2, longe * vezes, giro) if deitado else inteiro(x, longe * vezes)

    def no_detalhe(ponto, deriva, vezes):
        """A câmera num ponto do produto, com ele um pouco acima do meio da tela e o pé nunca acima da seta."""
        x, y = ponto
        alto_da_tela = max(75 * vezes, y * FOCO / perto - ACIMA_DO_MEIO)        # px
        return x + deriva, perto * vezes, olhar(perto * vezes, x + deriva * 0.4, alto_da_tela * perto / FOCO)

    # De perto, até onde a foto ainda é nítida.
    perto = min(2.2, max(1.15, largura * 1.25, FOCO / (1.35 * unidade * VEZES_DA_FOTO)))
    sobra, detalhes = max(0.0, largura / 2 - 0.2 * perto), os_detalhes(visto, medidas, unidade)
    if detalhes:
        um = [no_detalhe(detalhes[0], -0.10 * lado, 1.06), no_detalhe(detalhes[0], 0.05 * lado, 0.96)]
        outro = [no_detalhe(detalhes[1], 0.11, 0.97), no_detalhe(detalhes[1], -0.05, 1.03)]
    elif sobra > 0.06:
        um = [(x - 0.09 * lado * s, perto * z, olhar(perto * z, x)) for x, z, s in ((0.60 * sobra, 1.04, 1), (1.24 * sobra, 0.96, -0.6))]
        outro = [(x - 0.12, perto * z, olhar(perto * z, x)) for x, z in ((-1.24 * sobra, 0.96), (-0.60 * sobra, 1.0))]
    else:
        cima, meio = altura - 0.16 * perto, max(75 / FOCO * perto, altura * 0.40)
        um = [(-0.10, perto * 1.04, olhar(perto, 0, cima)), (0.06, perto * 0.96, olhar(perto, 0, (cima + meio) / 2))]
        outro = [(0.12, perto, olhar(perto, 0, meio)), (-0.06, perto * 0.95, olhar(perto))]
    # De perto, a câmera desce um pouco; no que a foto vê mais de cima, não: a sombra se soltava do pé dele, que parecia no ar.
    desce = (1.0, 1.0) if visto["graus"] > DE_CIMA_UM_POUCO else (0.7, 0.5)
    um = [(*lugar, desce[0], giro * lado) for lugar, giro in zip(um, (-6, -2.5) if deitado else (-2.0, -0.4))]
    outro = [(*lugar, desce[1], giro * lado) for lugar, giro in zip(outro, (5, 1.5) if deitado else (1.4, 0))]
    # Quanto mais estreito, mais perto: a câmera de cima não corta nada dele.
    longe = round(min(2.92, max(2.45, 2.92 * largura)), 2) if deitado else 2.92
    if roteiro == DETALHES and deitado:
        filme = [(a, 2.8, inteiro(-0.05, longe * 1.16, -9), inteiro(0.02, longe, -3)), (a, 2.5, *um), (a, 2.5, *outro),
                 (b, 2.7, inteiro(0.06, longe * 1.08, 8), inteiro(0.0, longe, 2.5)),
                 (a, 2.6, inteiro(0.0, longe, -2), inteiro(0.0, longe * 1.14, 2.5))]
    elif roteiro == DETALHES:
        filme = [(a, 2.8, inteiro(-0.24, 3.40), inteiro(0.12, 2.92)), (a, 2.5, *um), (a, 2.5, *outro),
                 (b, 2.7, inteiro(0.60, 3.0), inteiro(0.14, 2.78)), (a, 2.6, inteiro(0.16, 2.92), inteiro(0.0, 3.42))]
    elif roteiro == DE_PERTO:
        filme = [(a, 2.4, *um), (a, 2.4, *outro), (a, 3.4, outro[1], de_longe(-0.10, 1.03, -3), MACIA),
                 (b, 2.7, de_longe(0.55, 1.08, 8), de_longe(0.14, 1.0, 2.5)), (a, 2.4, de_longe(0.16, 1.0, -2), de_longe(0.0, 1.16, 2.5))]
    elif roteiro == LUGARES:
        meio, chega = de_longe(-0.11, 1.10, -5), de_longe(0.0, 1.05, -1)
        filme = [(a, 2.0, de_longe(-0.22, 1.15, -9), meio), (b, 2.0, meio, chega), (c, 2.0, chega, de_longe(0.11, 1.0, 3)),
                 (a, 2.3, *um), (b, 2.3, *outro), (c, 2.6, de_longe(0.16, 1.0, -2), de_longe(0.0, 1.16, 2.5))]
    elif roteiro == LUZ:
        filme = [(a, 2.5, de_longe(-0.24, 1.16, -9), de_longe(0.08, 1.01, -3)), (a, 2.3, *um),
                 (b, 3.6, de_longe(0.42, 1.07, 8), de_longe(0.10, 1.0, 2.5), {"luz": {"chega": [5.05, 2.3]}}), (b, 2.3, *outro),
                 (b, 2.5, de_longe(0.10, 1.0, 2.5), de_longe(-0.06, 1.16, -2.5))]
    elif roteiro == PASSEIO:
        filme = [(a, 2.8, de_longe(-0.34, 1.15, -8), um[0], MACIA), (a, 1.7, *um, MACIA), (a, 2.3, um[1], outro[0], MACIA),
                 (a, 1.7, *outro, MACIA), (a, 3.0, outro[1], de_longe(0.26, 1.0, -2), MACIA),
                 (a, 1.8, de_longe(0.26, 1.0, -2), de_longe(0.05, 1.10, 1.5), MACIA)]
    else:
        filme = [(a, 1.7, de_longe(-0.55, 1.07, -10), de_longe(-0.40, 1.02, -6)), (a, 1.7, *um),
                 (b, 1.7, de_longe(0.55, 1.06, 10), de_longe(0.38, 1.01, 6)), (b, 1.7, *outro),
                 (c, 1.7, de_longe(0.10, 1.04, -4), de_longe(0.0, 1.0, -0.5)), (a, 1.7, um[1], um[0]),
                 (b, 2.6, de_longe(0.16, 1.0, -2), de_longe(0.0, 1.16, 2.5))]
    tomadas, comeca = [], 0
    for cena, dura, de, ate, *mais in filme:
        tomadas.append(dict(cena, comeca=comeca, fim=round(comeca + dura, 2), de=lugar_da_camera(de), ate=lugar_da_camera(ate),
                            olha=de[2], olha_ate=ate[2], giro=de[4], giro_ate=ate[4], **(mais[0] if mais else {})))
        comeca = tomadas[-1]["fim"]
    return {"foto": foto, "inclinacao": visto["graus"], "deitado": deitado, "no_chao": visto["no_chao"] and not deitado,
            "roteiro": roteiro, "duracao": comeca, "tomadas": tomadas}


def segundos_da_prova(tomadas):
    """Os segundos que a IA confere antes do desenho: o produto inteiro em cada cenário e os dois detalhes de perto."""
    pontas = [(ponta[2], quando, tomada) for tomada in tomadas
              for ponta, quando in ((tomada["de"], tomada["comeca"] + 0.04), (tomada["ate"], tomada["fim"] - 0.04))]
    # A ponta em que o sol ainda não chegou mostraria o produto no escuro.
    pontas = [ponta for ponta in pontas if not ("luz" in ponta[2] and ponta[1] < ponta[2]["fim"] - 1)]
    inteiros = {}
    for ponta in pontas:
        cenario = ponta[2]["cenario"]
        inteiros[cenario] = max(inteiros.get(cenario, ponta), ponta, key=lambda uma: uma[0])
    de_perto = sorted(pontas, key=lambda ponta: ponta[0])
    outro = next((ponta for ponta in de_perto if math.dist(ponta[2]["olha"], de_perto[0][2]["olha"]) > LONGE_UM_DO_OUTRO), de_perto[1])
    return sorted(round(quando, 2) for _longe, quando, _tomada in [*inteiros.values(), de_perto[0], outro])


# --- Fazer ---

def _desenhar(plano, destino, *segundos, espera=ESPERA_DO_DESENHO):
    """O vídeo do plano em destino ou, com os segundos, só os quadros deles, em PNG, na pasta destino. True quando o programa terminou."""
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as arquivo:
        json.dump(plano, arquivo)
    try:
        feito = _rodar("desenho_do_comercial.py", [arquivo.name, destino, *map(str, segundos)], espera)
    finally:
        os.remove(arquivo.name)
    if feito is None or feito.returncode or not os.path.exists(destino):
        logger.warning(f"⚠️ [Comercial] O desenho falhou: {(feito.stderr or '').strip().splitlines()[-1:] if feito else ''}")
        return False
    return True


async def a_prova_ficou_boa(plano, foto, nome, pasta):
    """
    A IA olha uns quadros do comercial, menores, antes do desenho inteiro: (True ou False, "" ou por que ele não vai). O recorte que
    comeu um pedaço ou deixou o fundo num vão só aparece aqui.
    """
    quando = segundos_da_prova(plano["tomadas"])
    if not await asyncio.to_thread(_desenhar, dict(plano, escala=ESCALA_DA_PROVA), pasta, *quando, espera=ESPERA_DA_PROVA):
        return False, SEM_DESENHO
    quadros = []
    for nome_do_quadro in sorted(os.listdir(pasta)):
        with open(os.path.join(pasta, nome_do_quadro), "rb") as arquivo:
            quadros.append(arquivo.read())
    onde = ("deitado numa mesa e visto de cima" if plano.get("deitado") else "de pé no chão de uma sala" if plano.get("no_chao")
            else "numa bancada")
    visto = await _perguntar(PROMPT_DA_PROVA.format(nome=nome, onde=onde), [foto, *quadros], ("inteiro", "sobra", "apoiado", "de_verdade"))
    if not visto:
        return False, SEM_RESPOSTA
    motivo = next((motivo for campo, (certa, motivo) in DA_PROVA.items() if visto[campo] is not certa), "")
    return not motivo, motivo


def guardar_o_recorte(item, partes):
    """
    O recorte que o Claude fez à mão da foto do anúncio (RECORTES), no lugar do de antes, com o produto livre para a vez do dia. partes:
    os bytes de cada uma das PARTES_DO_RECORTE. False, e nada guardado, quando uma falta ou delas não sai um plano.
    """
    try:
        if not all(partes[parte].startswith(comeco) for parte, comeco in PARTES_DO_RECORTE.items()):
            return False
        dados = json.loads(partes["json"])
        montar_o_plano("", dados["medidas"], dados["visto"])
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return False
    os.makedirs(RECORTES, exist_ok=True)
    for parte in PARTES_DO_RECORTE:
        with open(os.path.join(RECORTES, f"{item}.{parte}"), "wb") as arquivo:
            arquivo.write(partes[parte])
    db.atualizar_config(CHAVE, lambda dados: dados.update(
        recusados={recusado: em for recusado, em in (dados.get("recusados") or {}).items() if recusado != str(item)}))
    return True


def recorte_do_claude(item):
    """
    O recorte feito à mão do produto: (o arquivo dele, as medidas, o que há na foto), ou None sem ele. Os cenários vêm dos que o Claude
    disse que combinam com ele, sorteados a cada vez.
    """
    base = os.path.join(RECORTES, str(item))
    if not all(os.path.exists(f"{base}.{parte}") for parte in PARTES_DO_RECORTE):
        return None
    with open(f"{base}.json", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    visto = dict(dados["visto"])
    if len(visto.get("cenarios") or []) > 1:
        visto["cenario"], visto["segundo"] = random.sample(visto["cenarios"], 2)
    return f"{base}.png", dados["medidas"], visto


async def _pela_foto(produto, pasta, foto_dele, insistir):
    """
    A foto do anúncio (ou a dele) pelo recorte e pela IA: ("", o arquivo do produto recortado, as medidas, o que a IA viu, a foto), ou só
    por que ela não serve.
    """
    do_produto, recorte = os.path.join(pasta, "foto"), os.path.join(pasta, "produto.png")
    if foto_dele:
        shutil.copyfile(foto_dele, do_produto)
        motivo = await cortar_a_dele(do_produto, produto["nome"])
        if motivo:
            return motivo, "", {}, {}, b""
        with open(do_produto, "rb") as arquivo:
            foto = arquivo.read()
    else:
        foto = await asyncio.to_thread(_foto, produto["imagem"])
        if not foto:
            return SEM_FOTO, "", {}, {}, b""
        with open(do_produto, "wb") as arquivo:
            arquivo.write(foto)
    medidas = await asyncio.to_thread(recortar, do_produto, recorte, bool(foto_dele))
    if "foto" not in medidas and not (insistir and medidas.get("motivo")):
        return medidas.get("motivo") or SEM_RECORTE, "", {}, {}, b""
    visto = await ver_a_foto(foto, produto["nome"])
    motivo = por_que_a_foto_nao_serve(visto, insistir) if visto else SEM_RESPOSTA
    if not motivo and (visto["em_volta"] or "foto" not in medidas):
        medidas = await asyncio.to_thread(so_ele, do_produto, recorte, visto)
        motivo = "" if "foto" in medidas else medidas.get("motivo") or SEM_RECORTE
    return motivo, recorte, medidas, visto, foto


async def fazer(produto, destino, ultimos=(), foto_dele="", insistir=False):
    """
    O comercial do produto em destino. Devolve (FEITO ou por que não, {"cenarios", "roteiro", "a_mao"} dele). O que não gasta a IA vem
    primeiro: a foto passa pelo recorte e, servindo, pela IA (ver_a_foto), pela prova (a_prova_ficou_boa) e só então pelo desenho. A que
    tem letras em volta do produto é cortada na caixa dele e recortada de novo (so_ele); a que o Claude já recortou à mão vai direto ao
    desenho (recorte_do_claude). ultimos: os comerciais já feitos, o mais novo no fim, para o cenário e o roteiro não repetirem os deles.
    foto_dele: o arquivo da foto ou do print que o Rafael mandou, no lugar da do anúncio, com o fundo que ela tiver. insistir: no produto
    que ele pediu e no campeão, a foto que o recorte recusa também vai à IA, e a prova que não passa é refeita uma vez, noutro cenário e
    com outro roteiro.
    """
    with tempfile.TemporaryDirectory(dir=os.path.dirname(destino)) as pasta:
        a_mao = None if foto_dele else await asyncio.to_thread(recorte_do_claude, produto["item"])
        motivo, recorte, medidas, visto, foto = ("", *a_mao, b"") if a_mao else await _pela_foto(produto, pasta, foto_dele, insistir)
        if motivo:
            return motivo, {}
        for vez in range(2 if insistir else 1):
            do_ultimo = (ultimos[-1].get("cenarios") or []) if ultimos else []
            plano = montar_o_plano(recorte, medidas, visto, do_ultimo, roteiro=roteiro_da_vez(ultimos))
            feito = {"cenarios": list(dict.fromkeys(tomada["cenario"] for tomada in plano["tomadas"])), "roteiro": plano["roteiro"],
                     **({"a_mao": True} if a_mao else {})}
            # O recorte à mão já foi visto em todos os roteiros. A IA recusava o chinelo de um pé só: o anúncio vende o par (25/12/2026).
            boa, motivo = (True, "") if a_mao else await a_prova_ficou_boa(plano, foto, produto["nome"],
                                                                          os.path.join(pasta, f"prova_{vez}"))
            if boa or motivo in (SEM_RESPOSTA, SEM_DESENHO):
                break
            ultimos = [*ultimos, feito]         # a 2ª vez, noutro lugar e com outro roteiro
        if not boa:
            return motivo, {}
        if not await asyncio.to_thread(_desenhar, plano, destino) or abs(videos.duracao(destino) - plano["duracao"]) > 0.5:
            return SEM_DESENHO, {}
    return FEITO, feito


async def fazer_um(destino, agora=None, ultimos=(), so_campeoes=False, menos=()):
    """
    O comercial do primeiro candidato que serve, sem os itens de menos: (o produto ou None, os cenários e o roteiro, [(produto,
    resultado) de cada foto olhada]). Para com FOTOS_POR_DIA fotos, com PELA_IA vistas por ela ou, no meio, sem a resposta dela ou sem
    o desenho.
    """
    olhados, pela_ia = [], 0
    async for produto in candidatos(agora, so_campeoes, ultimos or None):
        if produto["item"] in menos:
            continue
        # Dos nove campeões de 25/12/2026, só a foto de um tinha o fundo liso, e os dois que mais rendem ficavam de fora.
        resultado, feito = await fazer(produto, destino, ultimos, insistir=bool(produto.get("campeao")))
        olhados.append((produto, resultado))
        if resultado == FEITO:
            return produto, feito, olhados
        pela_ia += resultado in DA_IA
        if resultado in (SEM_RESPOSTA, SEM_DESENHO) or pela_ia >= PELA_IA or len(olhados) >= FOTOS_POR_DIA:
            break
    return None, {}, olhados


def _guardar(produto, arquivo, feito, agora, minutos):
    """
    O comercial na fila dos vídeos do Rafael (videos_dos_campeoes), com o link do anúncio, e anotado como feito, com os minutos que ele
    levou. Devolve o vídeo guardado.
    """
    import assistente_shopee_video as assistente
    import videos_dos_campeoes
    tipo = next((nome for nome, campo in (("pedido_", "pedido"), ("campeao_", "campeao"), ("epoca_", "epoca"), ("irmao_", "irmao"),
                                          ("exclusiva_", "loja"), ("comissao_", "pela_comissao")) if produto.get(campo)), "")
    ident = f"{tipo}comercial_{int(time.time())}_{random.randint(1000, 9999)}"
    os.makedirs(videos_dos_campeoes.PASTA, exist_ok=True)
    caminho = os.path.join(videos_dos_campeoes.PASTA, f"{ident}.mp4")
    if videos.com_a_marca_do_comercial(arquivo, caminho):
        os.remove(arquivo)
    else:
        shutil.move(arquivo, caminho)
    video = {
        "id": ident, "item": produto["item"], "nome": produto["nome"], "unidades": produto.get("unidades") or 0,
        "comissao": produto.get("comissao") or produto["valor"],
        "caminho_video": caminho, "link_original": produto["link"], "marca": videos.calcular_hash_video(caminho),
        "assinatura": assistente._assinatura_do({"arquivo": caminho}), "imagem": produto["imagem"], "chat_origem": "", "nome_origem": "",
        "msg_id": 0, "comercial": True, "roteiro": feito["roteiro"],
        **{campo: produto[campo] for campo in ("irmao", "loja", "pela_comissao", "pedido", "campeao", "epoca", "ate")
           if produto.get(campo)}}
    videos_dos_campeoes.guardar(video, agora)
    feito = dict(feito, item=produto["item"], em=agora.strftime(FORMATO), minutos=round(minutos, 1),
                 **{campo: produto[campo] for campo in ("epoca", "busca") if produto.get(campo)})
    db.atualizar_config(CHAVE, lambda dados: dados.update(feitos=[*(dados.get("feitos") or []), feito][-FEITOS_GUARDADOS:]))
    return video


def _os_ultimos():
    """Os comerciais já feitos, o mais novo no fim."""
    return ler().get("feitos") or []


def _anotar_os_recusados(olhados, agora):
    """A foto que não serve não é olhada de novo por DIAS_DO_RECUSADO; as anotações mais velhas que isso saem."""
    quando, corte = agora.strftime(FORMATO), (agora - timedelta(days=DIAS_DO_RECUSADO)).strftime(FORMATO)
    novos = {produto["item"]: quando for produto, resultado in olhados if resultado != FEITO and resultado not in DE_NOVO}
    db.atualizar_config(CHAVE, lambda dados: dados.update(
        recusados={**{item: em for item, em in (dados.get("recusados") or {}).items() if em >= corte}, **novos}))


def contas_dos_olhados(olhados):
    """Quantas fotos pararam em cada motivo, para o registro e o log; só textos fixos."""
    contas = {}
    for _produto, resultado in olhados:
        contas[resultado] = contas.get(resultado, 0) + 1
    return ", ".join(f"{quantos} {motivo}" for motivo, quantos in contas.items()) or "sem candidatos"


async def do_dia(agora=None):
    """
    A vez do dia, da HORA em diante: um comercial, uma noite de um produto da próxima data do comércio e a outra do campeão sem vídeo por
    usar que mais rendeu ou, sem nenhum que sirva, dos outros produtos, quando há menos de GUARDADOS deles por usar. As fotos que não
    servem são anotadas e passam a vez à seguinte. True quando a vez rodou.
    """
    import videos_dos_campeoes
    agora, hoje = _agora(agora), _agora(agora).strftime("%Y-%m-%d")
    comeco = videos_dos_campeoes.vez_do_dia(ler(), hoje) if LIGADO and agora.hour >= HORA and tem_o_modelo() else None
    if not comeco:
        return False
    db.atualizar_config(CHAVE, lambda dados: dados.update(comeco))
    try:
        rodou = await _a_vez_do_dia(agora)
    except Exception:
        db.atualizar_config(CHAVE, lambda dados: dados.update(acabada=hoje))
        raise
    db.atualizar_config(CHAVE, lambda dados: dados.update(acabada=hoje))
    return rodou


async def _a_vez_do_dia(agora):
    """O comercial do dia (do_dia), da escolha do produto ao registro. True quando a vez rodou."""
    import videos_dos_campeoes
    cheia = sum(1 for video in videos_dos_campeoes.por_usar()
                if video.get("comercial") and not any(video.get(campo) for campo in ("pedido", "campeao", "epoca"))) >= GUARDADOS
    os.makedirs(PASTA, exist_ok=True)
    comeco, destino = time.monotonic(), os.path.join(PASTA, "fazendo.mp4")
    async with _UM_POR_VEZ:
        produto, feito, olhados = await fazer_um(destino, agora, _os_ultimos(), cheia)
        minutos = (time.monotonic() - comeco) / 60
        if produto:
            await asyncio.to_thread(_guardar, produto, destino, feito, agora, minutos)
    _anotar_os_recusados(olhados, agora)
    if cheia and not olhados:
        registro_processos.registrar("espiao", PROCESSO, "já há comerciais na fila", ok=None)
        return False
    if produto:
        de_onde = ("de um campeão" if produto.get("campeao") else "do clima" if produto.get("epoca") in epocas.NO_CLIMA
                   else "da próxima data" if produto.get("epoca")
                   else "de um irmão dos campeões" if produto.get("irmao")
                   else "das Ofertas Exclusivas" if produto.get("loja")
                   else "das lojas que mais pagam" if produto.get("pela_comissao") else "dos produtos em alta")
        de_onde += ", recortado à mão" if feito.get("a_mao") else ""
        registro_processos.registrar("espiao", PROCESSO, FEITO, f"{de_onde}; roteiro {feito['roteiro']}; a {len(olhados)}ª foto; "
                                                                f"em {minutos:.0f} min", ok=True)
        return True
    falhou = any(resultado in (SEM_DESENHO, SEM_RECORTE) for _produto, resultado in olhados)
    registro_processos.registrar("espiao", PROCESSO, "nenhum", contas_dos_olhados(olhados), ok=False if falhou else None)
    return True


# --- O produto que o Rafael escolhe (video_do_produto) ---

async def fazer_o_pedido(pedido, agora=None):
    """
    O comercial do produto de um pedido dele ({"item", "nome", "link", "imagem", "valor", "foto"}), com a foto que ele mandou ou a do
    anúncio: (o vídeo guardado ou None, FEITO ou por que não). A foto que não serve não fica anotada como ruim: ele pode mandar outra.
    """
    agora, comeco = _agora(agora), time.monotonic()
    os.makedirs(PASTA, exist_ok=True)
    destino, foto = os.path.join(PASTA, "pedido.mp4"), pedido.get("foto") or ""
    async with _UM_POR_VEZ:
        resultado, feito = await fazer(pedido, destino, _os_ultimos(), foto, insistir=True)
        if resultado != FEITO:
            return None, resultado
        return await asyncio.to_thread(_guardar, dict(pedido, pedido=True), destino, feito, agora,
                                       (time.monotonic() - comeco) / 60), FEITO


def minutos_do_ultimo():
    """Quantos minutos levou o mais demorado dos últimos comerciais, da foto ao vídeo; MINUTOS_SEM_MEDIDA antes do 1º."""
    medidos = [feito["minutos"] for feito in (ler().get("feitos") or [])[-5:] if feito.get("minutos")]
    return math.ceil(max(medidos)) if medidos else MINUTOS_SEM_MEDIDA


# --- Para o Claude ---

async def _guardar_as_fotos():
    """Os primeiros candidatos (produtos.json) e a foto de cada um (foto_NN.jpg, na mesma ordem) num caso: (produtos, fotos)."""
    produtos = []
    async for produto in candidatos():
        produtos.append(produto)
        if len(produtos) >= FOTOS_POR_DIA:
            break
    if not produtos:
        return 0, 0
    pasta = casos_robo.guardar(None, "fotos dos anuncios", "amostra", "as fotos dos produtos sem vídeo, para o Claude")
    if not pasta:
        return len(produtos), 0
    fotos = 0
    for numero, produto in enumerate(produtos, 1):
        foto = await asyncio.to_thread(_foto, produto["imagem"])
        if foto:
            fotos += 1
            with open(os.path.join(pasta, f"foto_{numero:02d}.jpg"), "wb") as arquivo:
                arquivo.write(foto)
    with open(os.path.join(pasta, "produtos.json"), "w", encoding="utf-8") as arquivo:
        json.dump(produtos, arquivo, ensure_ascii=False, indent=1)
    return len(produtos), fotos


def fotos_para_o_claude():
    return asyncio.run(_guardar_as_fotos())


def _mais_leve(video):
    """
    A amostra numa cópia leve, no lugar dela: três das inteiras, de uns 37 MB cada, não cabem no pacote dos casos. Sem a cópia, vai
    a inteira.
    """
    leve = video + ".leve.mp4"
    comando = ["ffmpeg", "-y", "-v", "error", "-i", video, "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-an", leve]
    try:
        feita = subprocess.run(comando, capture_output=True, timeout=ESPERA_DA_PROVA).returncode == 0
    except (OSError, subprocess.SubprocessError):
        feita = False
    if feita:
        os.replace(leve, video)
    elif os.path.exists(leve):
        os.remove(leve)


async def _fazer_as_amostras(quantas):
    """Até quantas comerciais dos primeiros candidatos que servem, um de cada, nos casos, sem entrar na fila. Diz só os números."""
    pasta = casos_robo.guardar(None, "comerciais", "amostra", "comerciais feitos com a foto do anúncio, para o Claude")
    feitos, todos, ultimos = 0, [], _os_ultimos()
    for numero in range(1, quantas + 1):
        comeco = time.monotonic()
        vistos = {olhado["item"] for olhado in todos}
        destino = os.path.join(pasta, f"comercial_{numero:02d}.mp4")
        produto, feito, olhados = await fazer_um(destino, None, ultimos, menos=vistos)
        if produto:
            ultimos = [*ultimos, feito]
            await asyncio.to_thread(_mais_leve, destino)
        print(f"Comercial {numero}: {contas_dos_olhados(olhados)}; roteiro {feito.get('roteiro') or 'nenhum'}; "
              f"em {time.monotonic() - comeco:.0f} s", flush=True)
        todos += [dict(olhado, resultado=resultado) for olhado, resultado in olhados]
        feitos += produto is not None
        if not produto:
            break
    with open(os.path.join(pasta, "produtos.json"), "w", encoding="utf-8") as arquivo:
        json.dump(todos, arquivo, ensure_ascii=False, indent=1)
    return feitos


def main(argumentos):
    if not argumentos or argumentos[0] not in ("fotos", "instalar", "amostra"):
        print(__doc__)
        return 2
    logging.disable(logging.CRITICAL)
    try:
        if argumentos[0] == "instalar":
            import recorte_da_foto
            return recorte_da_foto.instalar()
        if argumentos[0] == "amostra":
            quantas = int(argumentos[1]) if argumentos[1:] and argumentos[1].isdigit() else 1
            print(f"Comerciais: {asyncio.run(_fazer_as_amostras(quantas))} nos casos, para o Claude")
            return 0
        produtos, fotos = fotos_para_o_claude()
        print(f"Comercial da foto: {produtos} candidato(s), {fotos} foto(s) nos casos, para o Claude")
        return 0
    except Exception as erro:
        print(f"Comercial da foto: erro inesperado ({type(erro).__name__})")
        return 1
    finally:
        logging.disable(logging.NOTSET)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

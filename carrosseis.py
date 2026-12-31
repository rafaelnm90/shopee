"""
Os carrosséis de casa no Instagram e no TikTok (pedido do Rafael de 13/12/2026, P393 2 a P397 1).

Um carrossel por dia, às 19h, nos dois perfis de casa (decoração, organização e cozinha) que o Rafael cria, no
estilo e no layout do vídeo do Drive que ele mandou: a capa com o título, um slide por produto (a foto, o nome, uma
frase e o preço) e o último com o pedido do QUERO. Os produtos vêm da API de afiliado, escolhidos pelo robô e sempre
relacionados entre si (cada post é um ambiente ou um uso), e o mesmo carrossel vai aos dois apps. Quem comenta QUERO
recebe os links no direct.

Esta é a 1ª parte, a do servidor, sem o celular: o plano de cada carrossel (`planejar`). O tema sai da IA, sem
repetir os últimos (`escolher_o_tema`); as ofertas, das buscas do tema na API (`ofertas_do_tema`): só as de nota
NOTA_MINIMA e VENDIDOS_MINIMOS ou mais, com comissão, sem produto dos carrosséis dos últimos DIAS_SEM_REPETIR dias,
do maior valor para o menor (a comissão das redes vezes o peso dos vendidos, como na escolha dos vídeos, P308 1).
A IA escolhe, entre elas, os PRODUTOS_POR_CARROSSEL que combinam entre si e escreve os textos (`conferir_e_escrever`);
a legenda começa pelo pedido do QUERO entre setas, com os produtos um por linha com o 🔸, e termina com uma
pergunta curta que puxa comentário e as hashtags (`montar_a_legenda`, P399 1; `pergunta_da_ia`, P404 1),
e cada rede ganha os links com a etiqueta do carrossel (`links_das_redes`), para o relatório de vendas mostrar o que
os carrosséis trazem. A capa é a da vez, um e outro: o antes e depois feito pela IA num carrossel e a grade das
fotos no seguinte, com os QUERO de cada tipo contados (`capa_da_vez`, P404 1). O plano fica na tabela carrosseis,
só com ids, textos e números.

A 2ª parte monta os slides no servidor (`montar_slides`), em 4:5, na letra Inter, como os do vídeo: a capa com o
título e a grade das fotos dos produtos, um slide por produto (a foto, o nome curto, o preço e a frase) e o último
com o pedido do QUERO. A amostra (`fazer_a_amostra`, pelo carrosseis.yml) monta um carrossel inteiro, com as fotos dos
anúncios, e o manda só ao privado do Rafael, sem guardar o plano (os produtos e o tema não ficam de fora dos
próximos); os slides vão também aos casos do casos_robo, para o Claude ver o que o Rafael recebeu. As fotos refeitas por IA no Flow, a postagem pelo Motorola e as respostas do QUERO vêm nas partes
seguintes, e nada vai ao ar antes do OK do Rafael na amostra (LIGADO_PADRAO).
Decisões do Rafael: DECISOES.md, Carrosséis no Instagram e no TikTok.
"""
import asyncio
import io
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

import api_gemini
import api_shopee
import avisar_rafael
import db
import etiquetas_dos_links
import links_shopee
import precos_vistos
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

CHAVE_CONFIG = "carrosseis"
REGISTRO = "carrosseis"
PROCESSO_DO_PLANO = "carrossel: plano"
PROCESSO_DA_AMOSTRA = "carrossel: amostra"
# Desligado até o OK do Rafael na amostra (a pergunta P da amostra, com as fotos do Flow, depois do curso).
LIGADO_PADRAO = False
NICHO = "casa (decoração, organização e cozinha)"
REDES = ("instagram", "tiktok")
# O vídeo do Drive mostra 6 produtos por carrossel, além da capa e do slide do QUERO.
PRODUTOS_POR_CARROSSEL = 6
# Os anúncios bons, como na escolha dos vídeos (P309 1): nota 4,5 e 100 vendidos ou mais (o texto da P393).
NOTA_MINIMA = 4.5
VENDIDOS_MINIMOS = 100
# O mesmo produto não volta a um carrossel antes disto, e os últimos temas não se repetem.
DIAS_SEM_REPETIR = 30
TEMAS_LEMBRADOS = 30
BUSCAS_POR_TEMA = 8
OFERTAS_POR_BUSCA = 20
# A IA escolhe os do carrossel entre os candidatos de maior valor (os outros nem vão a ela).
CANDIDATOS_PARA_A_IA = 18
# O peso dos vendidos do anúncio no valor, o mesmo da escolha dos vídeos (P308 1).
PESOS_DOS_VENDIDOS = ((1000, 3), (100, 2), (0, 1))
# Os tamanhos que cabem nos slides de 1080x1350 e na legenda curta do vídeo (o QUERO e poucas hashtags).
LIMITE_DO_TEMA = 60
LIMITE_DA_BUSCA = 40
LIMITE_DO_TITULO = 60
LIMITE_DO_NOME = 28
LIMITE_DA_FRASE = 60
LIMITE_DA_LEGENDA = 400
HASHTAGS = (3, 5)
# A frase de cada produto no slide vende mais pelo benefício que a pessoa sente (a memória, a emoção, o momento que
# ele cria) do que pelo nome técnico ou pelo material (P402 1, da aula 2 do curso 3). O exemplo é o da pergunta.
FRASE_DO_PRODUTO = ("uma frase curta e real pelo benefício que a pessoa sente com ele (a memória, a emoção, o "
                    "momento que ele cria), nunca o nome técnico nem o material. Ex.: o jogo americano dourado da "
                    "mesa posta de Natal fica \"A ceia que todo mundo vai querer fotografar\", e não \"Protege a "
                    "mesa e deixa tudo mais elegante\"")
# A legenda começa pelo pedido do QUERO entre setas, porque embaixo do post só aparecem as primeiras palavras e
# quase ninguém toca no "mais", e lista os produtos, um por linha com o 🔸, porque a pessoa precisa saber quais vai
# receber; as hashtags vêm no fim (P399 1, da aula 2 do curso 3: montar_a_legenda).
QUERO_DA_LEGENDA = "⬇️ Comenta QUERO que eu te mando os links no direct ⬇️"
MARCA_DA_LISTA = "🔸"
# Toda legenda termina com uma pergunta curta que puxa comentário, antes das hashtags (P404 1, da aula 4 do curso 3:
# o carrossel que mais deu certo na aula fechava assim). A IA a escreve pelo tema; sem a dela, vai a padrão.
LIMITE_DA_PERGUNTA = 60
PERGUNTA_PADRAO = "E você, qual desses levaria para a sua casa?"
# A capa, um e outro (P404 1): o antes e depois feito pela IA (o ambiente sem os produtos ao lado dele com os
# produtos, como a mesa com um prato só e a mesa posta) num carrossel e a grade das fotos no seguinte, com os QUERO
# de cada tipo contados. A imagem sai no modo Imagem do Flow, depois do curso; o carrossel que era a vez do antes e
# depois e saiu com a grade (sem a imagem, ou com os produtos mudados pela IA) guarda a grade, e a vez volta.
CAPA_ANTES_E_DEPOIS = "antes_depois"
CAPA_DA_GRADE = "grade"
# O título da capa segue uma das 4 fórmulas que mais param o dedo nos perfis de achadinhos, sem repetir a do
# carrossel anterior e dizendo para quem quando couber; a 5ª da aula, "padrão [marca]", fica de fora porque usa
# marca (P401 1, da aula 2 do curso 3). Cada fórmula: (como a IA lê, o que o título precisa ter, já em minúsculas).
FORMULAS_DO_TITULO = {
    1: ('"Descobri [o que achou] na Shopee"', r"^descobri\b.*\bna shopee\b"),
    2: ('"[o ambiente ou a coisa] com produtos da Shopee"', r"\bcom produtos da shopee\b"),
    3: ('"POV: você [encontrou, montou, deixou...]"', r"^pov\s*:"),
    4: ('"[algo bom] gastando pouco" ou "[algo bom] por menos de R$ X"',
        r"\bgastando pouco\b|\bpor menos de r\$\s*(x|\d+([.,]\d+)?)\b"),
}
# Na fórmula 4 com preço, a IA escreve "R$ X" e o robô põe o valor de verdade (valor_do_por_menos).
PRECO_NO_TITULO = re.compile(r"R\$\s*(X|\d+(?:[.,]\d+)?)\b", re.IGNORECASE)

PROMPT_DO_TEMA = """Você planeja um carrossel de achadinhos da Shopee para um perfil de {nicho} no Instagram e no TikTok.
Hoje é {data}. Proponha UM tema de carrossel: um ambiente da casa ou um uso (ex.: "luminárias para um quarto
aconchegante", "organização da pia da cozinha", "banheiro com cara de hotel"), em que todos os produtos combinem
entre si e façam sentido juntos. Se uma data do comércio estiver a até 30 dias, o tema pode ser dela.
Não repita nem chegue perto destes temas, já usados: {recentes}.
Dê também de {min_buscas} a {max_buscas} buscas curtas, como o comprador escreve na busca da Shopee, uma por tipo de
produto do tema, sem marca.
Responda só com JSON: {{"tema": "...", "buscas": ["...", "..."]}}"""

PROMPT_DO_CONJUNTO = """Você monta um carrossel de achadinhos da Shopee para um perfil de {nicho} no Instagram e no
TikTok. Tema: "{tema}".
Candidatos (número, nome do anúncio e preço):
{candidatos}
Escolha exatamente {quantos} que combinem entre si e com o tema, como se aparecessem juntos no mesmo ambiente: nada de
dois do mesmo tipo de produto, nenhum fora do tema e, entre os parecidos, os de nome mais claro.
Para cada escolhido, escreva:
- "nome": o nome do produto como o comprador procura, sem marca, até {limite_nome} letras;
- "frase": {frase_do_produto}, até {limite_frase} letras.
Escreva também:
- "titulo": o título da capa, que faz a pessoa parar e arrastar, até {limite_titulo} letras, numa destas fórmulas, a que
  combinar com o tema (diga o número dela em "formula"):
{formulas}
  Diga para quem é quando couber (casa pequena, casa alugada, dona de casa, pai de pet). Na fórmula 4 com preço,
  escreva exatamente "R$ X", sem número: o robô põe o valor. Nas outras, nada de preço;
- "hashtags": de {min_hashtags} a {max_hashtags} hashtags do tema, como o comprador procura (ex.: numa mesa posta,
  #enxovaldecasanova, #morarsozinha), cada uma com # e sem espaço, sem marca e nunca com "achadinhos", "afiliado" ou
  "Shopee";
- "pergunta": a pergunta curta do fim da legenda, que faz a pessoa comentar sobre os produtos do tema, até
  {limite_pergunta} letras, terminando com "?" (ex.: na mesa posta de Natal, "E você, qual desses levaria para a sua
  ceia?").
Nada de marca nem de promessa que o anúncio não faz.
Responda só com JSON: {{"titulo": "...", "formula": 1, "hashtags": ["#...", "#..."], "pergunta": "...?", "produtos": [{{"numero": 1, "nome": "...", "frase": "..."}}]}}"""


def agora_br(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(agora=None):
    return agora_br(agora).strftime("%Y-%m-%d %H:%M:%S")


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS carrosseis (id INTEGER PRIMARY KEY AUTOINCREMENT, criado_em TEXT, "
                "tema TEXT, plano TEXT, estado TEXT)")


def ligado():
    return bool((db.ler_config(CHAVE_CONFIG, {}) or {}).get("ligado", LIGADO_PADRAO))


def _json_do_texto(texto):
    """O JSON (dict) da resposta da IA, ou None quando ela não traz um que sirva."""
    achado = re.search(r"\{.*\}", texto or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else None
    except ValueError:
        dados = None
    return dados if isinstance(dados, dict) else None


def _texto(valor, limite):
    """O texto numa linha só, sem espaços sobrando, ou "" quando ele passa do limite ou não é texto."""
    if not isinstance(valor, str):
        return ""
    limpo = " ".join(valor.split())
    return limpo if 0 < len(limpo) <= limite else ""


# --- Memória dos carrosséis ---

def planos_recentes(dias=DIAS_SEM_REPETIR, agora=None):
    """Os planos dos últimos `dias` dias, do mais novo para o mais velho: [{id, criado_em, tema, plano}]."""
    desde = (agora_br(agora) - timedelta(days=dias)).strftime("%Y-%m-%d %H:%M:%S")
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT id, criado_em, tema, plano FROM carrosseis WHERE criado_em >= ? "
                             "ORDER BY criado_em DESC, id DESC", (desde,)).fetchall()
    planos = []
    for id_, criado_em, tema, plano in linhas:
        try:
            dados = json.loads(plano or "{}")
        except ValueError:
            dados = {}
        planos.append({"id": id_, "criado_em": criado_em, "tema": tema or "", "plano": dados})
    return planos


def temas_recentes(limite=TEMAS_LEMBRADOS):
    """Os últimos temas, do mais novo para o mais velho, para a IA não repetir."""
    with db.conexao() as con:
        _criar_tabela(con)
        linhas = con.execute("SELECT tema FROM carrosseis ORDER BY criado_em DESC, id DESC LIMIT ?",
                             (limite,)).fetchall()
    return [tema for (tema,) in linhas if tema]


def produtos_recentes(dias=DIAS_SEM_REPETIR, agora=None):
    """As chaves (links_shopee.chave_produto) dos produtos dos carrosséis dos últimos `dias` dias."""
    return {produto.get("chave") for plano in planos_recentes(dias, agora)
            for produto in plano["plano"].get("produtos") or [] if produto.get("chave")}


def guardar_o_plano(plano, agora=None):
    """Grava o plano (estado "planejado") e devolve o id dele."""
    with db.conexao() as con:
        _criar_tabela(con)
        cursor = con.execute("INSERT INTO carrosseis (criado_em, tema, plano, estado) VALUES (?, ?, ?, ?)",
                             (_momento(agora), plano["tema"], json.dumps(plano, ensure_ascii=False), "planejado"))
        return cursor.lastrowid


# --- O tema ---

async def escolher_o_tema(recentes=None, agora=None):
    """{"tema", "buscas"} que a IA propõe, fora dos temas recentes; None sem resposta que sirva."""
    recentes = temas_recentes() if recentes is None else recentes
    prompt = PROMPT_DO_TEMA.format(nicho=NICHO, data=agora_br(agora).strftime("%d/%m/%Y"),
                                   recentes="; ".join(recentes) or "nenhum ainda",
                                   min_buscas=PRODUTOS_POR_CARROSSEL, max_buscas=BUSCAS_POR_TEMA)
    dados = _json_do_texto(await api_gemini.gerar_texto_gemini(prompt))
    if not dados:
        return None
    tema = _texto(dados.get("tema"), LIMITE_DO_TEMA)
    buscas, vistas = [], set()
    for busca in dados.get("buscas") or []:
        limpa = _texto(busca, LIMITE_DA_BUSCA)
        if limpa and limpa.lower() not in vistas:
            vistas.add(limpa.lower())
            buscas.append(limpa)
    repetido = tema.lower() in {r.lower() for r in recentes}
    if not tema or repetido or len(buscas) < PRODUTOS_POR_CARROSSEL:
        return None
    return {"tema": tema, "buscas": buscas[:BUSCAS_POR_TEMA]}


# --- As ofertas ---

def _numero(valor):
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0


def peso_dos_vendidos(vendas):
    """O peso dos vendidos do anúncio no valor (PESOS_DOS_VENDIDOS, como na escolha dos vídeos, P308 1)."""
    return next(peso for minimo, peso in PESOS_DOS_VENDIDOS if (vendas or 0) >= minimo)


def candidato(oferta):
    """
    A oferta da API como candidato ({chave, nome, preco, nota, vendidos, comissao, valor, foto, link}), ou None
    quando ela não é um anúncio bom (nota, vendidos, comissão e link do produto) ou quando o menor preço dela é de um
    acessório (precos_vistos.preco_de_acessorio): o título diz "por menos de R$ X".
    """
    oferta = oferta or {}
    link = oferta.get("productLink") or ""
    chave = links_shopee.chave_produto(link)
    preco = _numero(oferta.get("priceMin")) or _numero(oferta.get("price"))
    nota, vendidos = _numero(oferta.get("ratingStar")), int(_numero(oferta.get("sales")))
    comissao = _numero(oferta.get("commissionRate"))
    nome = " ".join(str(oferta.get("productName") or "").split())
    if not (chave and nome and preco > 0 and comissao > 0 and nota >= NOTA_MINIMA and vendidos >= VENDIDOS_MINIMOS):
        return None
    if precos_vistos.preco_de_acessorio(oferta):
        return None
    por_venda = round(preco * comissao, 2)
    return {"chave": chave, "nome": nome, "preco": round(preco, 2), "nota": nota, "vendidos": vendidos,
            "comissao": comissao, "por_venda": por_venda, "valor": round(por_venda * peso_dos_vendidos(vendidos), 2),
            "foto": oferta.get("imageUrl") or "", "link": link}


async def ofertas_do_tema(buscas, fora=None, buscar=None):
    """
    Os candidatos das buscas do tema, sem repetir produto e sem os de `fora` (as chaves dos carrosséis recentes),
    do maior valor para o menor.
    """
    buscar = buscar or api_shopee.buscar_ofertas_shopee
    fora = set(fora or ())
    achados = {}
    for busca in buscas:
        for oferta in await buscar(busca, limite=OFERTAS_POR_BUSCA, sort_type=2) or []:
            item = candidato(oferta)
            if item and item["chave"] not in fora and item["chave"] not in achados:
                achados[item["chave"]] = dict(item, busca=busca)
    return sorted(achados.values(), key=lambda c: (-c["valor"], -c["vendidos"]))


# --- O conjunto e os textos ---

def _linha_do_candidato(numero, item):
    preco = f"{item['preco']:.2f}".replace(".", ",")
    return f"{numero}. {item['nome'][:120]} (R$ {preco})"


def _hashtags(legenda):
    return re.findall(r"#\w+", legenda or "")


# As hashtags que dizem que o perfil é de afiliado fazem a rede entregar menos o post (curso 25, aula 319, e a professora
# em outras duas): ficam as de quem compra. Decisão do Claude pela P449 1 (23/12/2026):
# DECISOES.md, Carrosséis no Instagram e no TikTok.
HASHTAG_DE_AFILIADO = re.compile(r"achad|afiliad|shopee|shoppe", re.IGNORECASE)


def hashtags_da_ia(valor):
    """
    As hashtags que a IA deu, cada uma com # e sem espaço, sem repetir e sem as de afiliado (HASHTAG_DE_AFILIADO): a
    lista, ou None quando não serve.
    """
    if not isinstance(valor, list):
        return None
    hashtags, vistas = [], set()
    for item in valor:
        if not isinstance(item, str):
            return None
        tag = item.strip()
        tag = tag if tag.startswith("#") else f"#{tag}"
        if not re.fullmatch(r"#\w+", tag):
            return None
        if tag.lower() not in vistas:
            vistas.add(tag.lower())
            hashtags.append(tag)
    if not HASHTAGS[0] <= len(hashtags) <= HASHTAGS[1]:
        return None
    return [tag for tag in hashtags if not HASHTAG_DE_AFILIADO.search(tag)] or None


def pergunta_da_ia(valor):
    """
    A pergunta do fim da legenda que a IA deu (numa linha, até LIMITE_DA_PERGUNTA letras, terminando com "?" e sem
    hashtag), ou a PERGUNTA_PADRAO quando a dela não serve: a pergunta vai em toda legenda (P404 1).
    """
    pergunta = _texto(valor, LIMITE_DA_PERGUNTA)
    return pergunta if pergunta.endswith("?") and "#" not in pergunta else PERGUNTA_PADRAO


def montar_a_legenda(produtos, hashtags, pergunta=PERGUNTA_PADRAO):
    """
    A legenda do post (P399 1): o pedido do QUERO entre setas, um produto por linha com o 🔸 (o nome curto, na ordem
    dos slides), a pergunta curta que puxa comentário (P404 1) e as hashtags no fim. Até LIMITE_DA_LEGENDA letras:
    as últimas hashtags saem até caber, sem ficar com menos de HASHTAGS[0]. None quando nem assim cabe.
    """
    lista = "\n".join(f"{MARCA_DA_LISTA} {p['nome_curto']}" for p in produtos)
    hashtags = list(hashtags)
    while True:
        legenda = f"{QUERO_DA_LEGENDA}\n\n{lista}\n\n{pergunta}\n\n{' '.join(hashtags)}"
        if len(legenda) <= LIMITE_DA_LEGENDA:
            return legenda
        if len(hashtags) <= HASHTAGS[0]:
            return None
        hashtags.pop()


def _numero_da_formula(valor):
    """O número da fórmula que a IA deu ("3" também vale), ou None (o true do JSON não é o 1)."""
    if isinstance(valor, str) and valor.strip().isdigit():
        valor = int(valor.strip())
    return valor if isinstance(valor, int) and not isinstance(valor, bool) else None


def formulas_da_vez(anterior=None):
    """Os números das fórmulas do título que valem neste carrossel: todas, menos a do carrossel anterior (P401 1)."""
    return [numero for numero in FORMULAS_DO_TITULO if numero != anterior]


def titulo_na_formula(titulo, formula):
    """O título segue a fórmula? Só a 4 leva preço, e o preço nela é o "R$ X" que o robô troca pelo valor."""
    baixo = titulo.lower()
    if formula not in FORMULAS_DO_TITULO or not re.search(FORMULAS_DO_TITULO[formula][1], baixo):
        return False
    return formula == 4 or "r$" not in baixo


def valor_do_por_menos(produtos):
    """
    O X do "por menos de R$ X": o preço do mais caro do carrossel arredondado para cima, sempre acima dele (o de
    R$ 57,90 dá 58, e o de R$ 58,00 dá 59, para o "por menos de" ser verdade).
    """
    return int(max(produto["preco"] for produto in produtos)) + 1


def _ultimo_plano():
    """O plano (dict) do último carrossel guardado, ou {} sem nenhum (ou com o plano estragado)."""
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute("SELECT plano FROM carrosseis ORDER BY criado_em DESC, id DESC LIMIT 1").fetchone()
    try:
        plano = json.loads(linha[0] or "{}") if linha else {}
    except ValueError:
        return {}
    return plano if isinstance(plano, dict) else {}


def formula_do_ultimo():
    """A fórmula do título do último carrossel guardado, ou None (nenhum ainda, ou um de antes da P401 1)."""
    formula = _ultimo_plano().get("formula")
    return formula if formula in FORMULAS_DO_TITULO else None


def capa_da_vez():
    """
    A capa do próximo carrossel, um e outro (P404 1): a grade depois de um com o antes e depois, e o antes e depois
    depois de um com a grade. Vale a capa que o último teve de verdade: o que era a vez do antes e depois e saiu com
    a grade devolve a vez ao antes e depois. Sem carrossel ainda (ou um de antes da P404 1), o antes e depois.
    """
    return CAPA_DA_GRADE if _ultimo_plano().get("capa") == CAPA_ANTES_E_DEPOIS else CAPA_ANTES_E_DEPOIS


async def conferir_e_escrever(tema, candidatos, formula_anterior=None):
    """
    Os PRODUTOS_POR_CARROSSEL que a IA escolhe entre os candidatos, com os textos: {titulo, formula, pergunta, legenda,
    produtos: [candidato + nome_curto + frase]}; None quando a resposta não serve (o número errado, o mesmo produto
    duas vezes, um texto fora do tamanho, o título fora das fórmulas da vez ou as hashtags fora da conta). O título
    segue uma das FORMULAS_DO_TITULO, menos a do carrossel anterior, e o "R$ X" da 4 ganha o valor de
    valor_do_por_menos (P401 1); a pergunta do fim da legenda é a da IA ou a padrão (pergunta_da_ia, P404 1); a
    legenda sai de montar_a_legenda.
    """
    candidatos = list(candidatos)[:CANDIDATOS_PARA_A_IA]
    if len(candidatos) < PRODUTOS_POR_CARROSSEL:
        return None
    da_vez = formulas_da_vez(formula_anterior)
    prompt = PROMPT_DO_CONJUNTO.format(
        nicho=NICHO, tema=tema, quantos=PRODUTOS_POR_CARROSSEL,
        candidatos="\n".join(_linha_do_candidato(n, item) for n, item in enumerate(candidatos, 1)),
        limite_nome=LIMITE_DO_NOME, frase_do_produto=FRASE_DO_PRODUTO, limite_frase=LIMITE_DA_FRASE,
        limite_titulo=LIMITE_DO_TITULO,
        formulas="\n".join(f"  {numero}) {FORMULAS_DO_TITULO[numero][0]}" for numero in da_vez),
        min_hashtags=HASHTAGS[0], max_hashtags=HASHTAGS[1], limite_pergunta=LIMITE_DA_PERGUNTA)
    dados = _json_do_texto(await api_gemini.gerar_texto_gemini(prompt))
    if not dados:
        return None
    titulo = _texto(dados.get("titulo"), LIMITE_DO_TITULO)
    formula = _numero_da_formula(dados.get("formula"))
    hashtags = hashtags_da_ia(dados.get("hashtags"))
    if not titulo or formula not in da_vez or not titulo_na_formula(titulo, formula) or not hashtags:
        return None
    escolhidos, numeros = [], set()
    for produto in dados.get("produtos") or []:
        numero = produto.get("numero") if isinstance(produto, dict) else None
        if not isinstance(numero, int) or not 1 <= numero <= len(candidatos) or numero in numeros:
            return None
        nome, frase = _texto(produto.get("nome"), LIMITE_DO_NOME), _texto(produto.get("frase"), LIMITE_DA_FRASE)
        if not nome or not frase:
            return None
        numeros.add(numero)
        escolhidos.append(dict(candidatos[numero - 1], nome_curto=nome, frase=frase))
    if len(escolhidos) != PRODUTOS_POR_CARROSSEL:
        return None
    if formula == 4:
        titulo = PRECO_NO_TITULO.sub(f"R$ {valor_do_por_menos(escolhidos)}", titulo)
        if len(titulo) > LIMITE_DO_TITULO:
            return None
    pergunta = pergunta_da_ia(dados.get("pergunta"))
    legenda = montar_a_legenda(escolhidos, hashtags, pergunta)
    if not legenda:
        return None
    return {"titulo": titulo, "formula": formula, "pergunta": pergunta, "legenda": legenda, "produtos": escolhidos}


# --- Os links ---

async def links_das_redes(produtos, converter=None):
    """
    {rede: [link de afiliado]} de cada rede (REDES), na ordem dos produtos, com a etiqueta da rede e a do
    carrossel; None quando algum não converte (o post não sai com link sem a marcação de afiliado).
    """
    converter = converter or api_shopee.converter_link_shopee
    links = {}
    for rede in REDES:
        da_rede = []
        for produto in produtos:
            link = await converter(produto["link"], sub_id_nicho=[rede, etiquetas_dos_links.CARROSSEL])
            if not link or link == produto["link"]:
                return None
            da_rede.append(link)
        links[rede] = da_rede
    return links


# --- O plano ---

async def planejar(agora=None, buscar=None, converter=None, guardar=True):
    """
    Monta e guarda o plano de um carrossel: {id, tema, buscas, titulo, formula, pergunta, legenda, produtos, links,
    capa}. None quando falta alguma parte (o motivo fica no registro, só com números e palavras fixas). guardar=False
    (a amostra): o plano não vai à tabela, e o id fica None. capa: a da vez (capa_da_vez, P404 1); a parte do Flow,
    depois do curso, a troca pela grade quando a imagem do antes e depois não sai.
    """
    tema = await escolher_o_tema(agora=agora)
    if not tema:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "sem tema", "a IA não deu um tema que sirva",
                                     ok=False, agora=agora)
        return None
    candidatos = await ofertas_do_tema(tema["buscas"], fora=produtos_recentes(agora=agora), buscar=buscar)
    conjunto = await conferir_e_escrever(tema["tema"], candidatos, formula_anterior=formula_do_ultimo())
    if not conjunto:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "sem conjunto",
                                     f"{len(candidatos)} candidato(s); a IA não fechou {PRODUTOS_POR_CARROSSEL}",
                                     ok=False, agora=agora)
        return None
    links = await links_das_redes(conjunto["produtos"], converter=converter)
    if not links:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "sem links", "um link não converteu",
                                     ok=False, agora=agora)
        return None
    plano = {"tema": tema["tema"], "buscas": tema["buscas"], **conjunto, "links": links, "capa": capa_da_vez()}
    plano["id"] = guardar_o_plano(plano, agora=agora) if guardar else None
    registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "planejado",
                                 f"{len(candidatos)} candidato(s), {len(conjunto['produtos'])} no carrossel",
                                 ok=True, agora=agora)
    return plano


# --- Os slides ---

PASTA = os.path.dirname(os.path.abspath(__file__))
# 4:5, o maior formato do carrossel no Instagram, que o TikTok também aceita.
TAMANHO_DO_SLIDE = (1080, 1350)
# A Inter, a letra do vídeo do Drive (o pedido das fotos dele: "tipografia sans-serif limpa e editorial, semelhante à
# Inter"), de licença aberta (SIL OFL 1.1, em midia/Inter-OFL.txt).
FONTES = {"forte": "Inter-ExtraBold.ttf", "media": "Inter-SemiBold.ttf", "leve": "Inter-Regular.ttf"}
FUNDO = (244, 239, 233)          # o bege claro da capa e do último slide
TINTA = (33, 30, 27)             # o texto escuro
BRANCO = (255, 255, 255)
DESTAQUE = (190, 84, 50)         # o terracota do QUERO
MARGEM = 72
VAO = 24                         # entre as fotos da grade da capa e das miniaturas do último slide
RAIO = 28                        # os cantos arredondados das fotos que não enchem o slide
# A foto até 12% fora do formato enche o espaço dela; a mais longe (a quadrada dos anúncios, no slide 4:5) entra
# inteira, sobre a cor da borda dela (o branco da foto de catálogo some no fundo, e o produto fica solto).
FORA_DO_FORMATO = 0.12
BORDA = 0.02                     # a faixa de cada lado da foto (2%) que dá a cor do fundo
# A parte da foto onde vai o texto com o brilho médio a partir daqui é clara: o texto vai escuro.
BRILHO_DA_CLARA = 140
# O véu do alto, da cor contrária à do texto, some para baixo: o texto fica legível em qualquer foto.
FORCA_DO_VEU = 0.62
QUALIDADE_DO_JPEG = 92
CONVITE_DA_CAPA = "Arraste para o lado →"
CHAMADA_DO_QUERO = ("Comenta", "QUERO", "que eu te mando os links de todos os produtos no direct")


def _fonte(peso, tamanho):
    return ImageFont.truetype(os.path.join(PASTA, "midia", FONTES[peso]), tamanho)


def _linhas(texto, fonte, largura):
    """O texto quebrado entre as palavras para caber na largura (a palavra maior que ela fica sozinha na linha)."""
    linhas, atual = [], ""
    for palavra in texto.split():
        junto = f"{atual} {palavra}".strip()
        if not atual or fonte.getlength(junto) <= largura:
            atual = junto
        else:
            linhas.append(atual)
            atual = palavra
    return linhas + ([atual] if atual else [])


def texto_que_cabe(texto, peso, largura, maximo_de_linhas, maior, menor):
    """
    (fonte, linhas): o maior tamanho, de maior até menor, em que o texto cabe na largura em até maximo_de_linhas;
    sem nenhum, o menor, com o fim cortado em "…" (os textos da IA têm limite e cabem; é só a garantia).
    """
    for tamanho in range(maior, menor - 1, -2):
        fonte = _fonte(peso, tamanho)
        linhas = _linhas(texto, fonte, largura)
        if len(linhas) <= maximo_de_linhas and all(fonte.getlength(linha) <= largura for linha in linhas):
            return fonte, linhas
    fonte = _fonte(peso, menor)
    linhas = _linhas(texto, fonte, largura)[:maximo_de_linhas]
    while linhas and fonte.getlength(linhas[-1] + "…") > largura and len(linhas[-1]) > 1:
        linhas[-1] = linhas[-1][:-1]
    if linhas:
        linhas[-1] = linhas[-1].rstrip(" ,.;:") + "…"
    return fonte, linhas


def _altura(fonte, linhas, entrelinha):
    return len(linhas) * round(fonte.size * entrelinha)


def _escrever(desenho, linhas, fonte, x, y, cor, entrelinha, centro=None):
    """As linhas uma embaixo da outra, a partir de (x, y), ou centradas em centro; devolve o y depois da última."""
    for linha in linhas:
        desenho.text((centro - fonte.getlength(linha) / 2 if centro is not None else x, y), linha, font=fonte,
                     fill=cor)
        y += round(fonte.size * entrelinha)
    return y


def preco_em_reais(preco):
    """R$ 1.234,56, como o brasileiro escreve."""
    return "R$ " + f"{preco:,.2f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def abrir_a_foto(dados):
    """A foto (bytes) aberta em RGB e de pé, como a câmera tirou."""
    return ImageOps.exif_transpose(Image.open(io.BytesIO(dados))).convert("RGB")


def _no_formato(foto, tamanho):
    alvo = tamanho[0] / tamanho[1]
    return abs(foto.width / foto.height - alvo) / alvo <= FORA_DO_FORMATO


def _cantos(tamanho, raio=RAIO):
    mascara = Image.new("L", tamanho, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, tamanho[0] - 1, tamanho[1] - 1), radius=raio, fill=255)
    return mascara


def _quadrado(foto, lado):
    """A foto num quadrado: enche quando é quase quadrada; senão, inteira, no meio de um quadrado branco."""
    if _no_formato(foto, (lado, lado)):
        return ImageOps.fit(foto, (lado, lado), Image.LANCZOS)
    quadro = Image.new("RGB", (lado, lado), BRANCO)
    inteira = ImageOps.contain(foto, (lado, lado), Image.LANCZOS)
    quadro.paste(inteira, ((lado - inteira.width) // 2, (lado - inteira.height) // 2))
    return quadro


def cor_da_borda(foto):
    """A cor média das quatro bordas da foto: o fundo do slide em que ela entra inteira."""
    largura, altura = foto.size
    faixa_x, faixa_y = max(1, round(largura * BORDA)), max(1, round(altura * BORDA))
    partes = [foto.crop((0, 0, largura, faixa_y)), foto.crop((0, altura - faixa_y, largura, altura)),
              foto.crop((0, 0, faixa_x, altura)), foto.crop((largura - faixa_x, 0, largura, altura))]
    somas = [ImageStat.Stat(parte).sum for parte in partes]
    pixels = sum(parte.width * parte.height for parte in partes)
    return tuple(round(sum(soma[canal] for soma in somas) / pixels) for canal in range(3))


def _clara(regiao):
    return ImageStat.Stat(regiao.convert("L")).mean[0] >= BRILHO_DA_CLARA


def _veu(slide, altura, clara):
    """O véu do alto até a altura, branco no fundo claro e preto no escuro, mais forte em cima."""
    altura = max(1, min(altura, slide.height))
    mascara = ImageOps.invert(Image.linear_gradient("L")).resize((slide.width, altura))
    mascara = mascara.point(lambda valor: round(valor * FORCA_DO_VEU))
    slide.paste(Image.new("RGB", (slide.width, altura), BRANCO if clara else (0, 0, 0)), (0, 0), mascara)


def slide_da_capa(titulo, fotos):
    """A capa: o título no alto e a grade das fotos dos produtos (3 por linha), com o convite para arrastar."""
    largura, altura = TAMANHO_DO_SLIDE
    slide = Image.new("RGB", TAMANHO_DO_SLIDE, FUNDO)
    desenho = ImageDraw.Draw(slide)
    fonte, linhas = texto_que_cabe(titulo, "forte", largura - 2 * MARGEM, 3, 104, 64)
    fim_do_titulo = _escrever(desenho, linhas, fonte, MARGEM, 96, TINTA, 1.1)
    fonte_do_convite = _fonte("media", 36)
    topo_do_convite = altura - MARGEM - fonte_do_convite.size
    lado = (largura - 2 * MARGEM - 2 * VAO) // 3
    linhas_da_grade = (len(fotos) + 2) // 3
    grade = linhas_da_grade * lado + (linhas_da_grade - 1) * VAO
    topo = fim_do_titulo + 48 + max(0, (topo_do_convite - 48 - (fim_do_titulo + 48) - grade) // 2)
    for numero, foto in enumerate(fotos):
        x = MARGEM + (numero % 3) * (lado + VAO)
        y = topo + (numero // 3) * (lado + VAO)
        slide.paste(_quadrado(foto, lado), (x, y), _cantos((lado, lado)))
    desenho.text((MARGEM, topo_do_convite), CONVITE_DA_CAPA, font=fonte_do_convite, fill=TINTA)
    return slide


def slide_do_produto(produto, foto):
    """
    O slide de um produto, como os do vídeo: a foto e, no alto à esquerda, o nome curto, o preço e a frase. A foto
    que está no formato do slide enche o slide (a de IA, depois do curso), com o véu do alto; a que não está (a
    quadrada dos anúncios) entra inteira embaixo do texto, sobre a cor da borda dela.
    """
    largura, altura = TAMANHO_DO_SLIDE
    livre = largura - 2 * MARGEM
    fonte_do_nome, nome = texto_que_cabe(produto["nome_curto"], "media", livre, 2, 64, 44)
    fonte_do_preco = _fonte("leve", 50)
    fonte_da_frase, frase = texto_que_cabe(produto["frase"], "leve", livre, 2, 38, 30)
    fim_do_texto = (MARGEM + _altura(fonte_do_nome, nome, 1.15) + 6 + _altura(fonte_do_preco, ["R$"], 1.2) + 18
                    + _altura(fonte_da_frase, frase, 1.25))
    cheia = _no_formato(foto, TAMANHO_DO_SLIDE)
    if cheia:
        slide = ImageOps.fit(foto, TAMANHO_DO_SLIDE, Image.LANCZOS)
        clara = _clara(slide.crop((0, 0, largura, fim_do_texto)))
        _veu(slide, fim_do_texto + 160, clara)
    else:
        slide = Image.new("RGB", TAMANHO_DO_SLIDE, cor_da_borda(foto))
        clara = _clara(slide.crop((0, 0, 8, 8)))
        topo = fim_do_texto + VAO
        inteira = ImageOps.contain(foto, (livre, altura - topo - MARGEM), Image.LANCZOS)
        slide.paste(inteira, ((largura - inteira.width) // 2, topo + (altura - topo - MARGEM - inteira.height) // 2),
                    _cantos(inteira.size))
    desenho = ImageDraw.Draw(slide)
    cor = TINTA if clara else BRANCO
    y = _escrever(desenho, nome, fonte_do_nome, MARGEM, MARGEM, cor, 1.15) + 6
    y = _escrever(desenho, [preco_em_reais(produto["preco"])], fonte_do_preco, MARGEM, y, cor, 1.2) + 18
    _escrever(desenho, frase, fonte_da_frase, MARGEM, y, cor, 1.25)
    return slide


def slide_do_quero(fotos):
    """O último slide: o pedido do QUERO no meio e as miniaturas dos produtos embaixo."""
    largura, altura = TAMANHO_DO_SLIDE
    slide = Image.new("RGB", TAMANHO_DO_SLIDE, FUNDO)
    desenho = ImageDraw.Draw(slide)
    lado = (largura - 2 * MARGEM - (len(fotos) - 1) * VAO) // max(1, len(fotos))
    topo_das_miniaturas = altura - MARGEM - lado
    comenta, quero = _fonte("forte", 96), _fonte("forte", 176)
    fonte_do_resto, resto = texto_que_cabe(CHAMADA_DO_QUERO[2], "leve", largura - 2 * MARGEM - 80, 3, 52, 40)
    bloco = round(96 * 1.1) + round(176 * 1.05) + 24 + _altura(fonte_do_resto, resto, 1.25)
    y = max(MARGEM, (topo_das_miniaturas - 48 - bloco) // 2)
    centro = largura / 2
    y = _escrever(desenho, [CHAMADA_DO_QUERO[0]], comenta, 0, y, TINTA, 1.1, centro=centro)
    y = _escrever(desenho, [CHAMADA_DO_QUERO[1]], quero, 0, y, DESTAQUE, 1.05, centro=centro) + 24
    _escrever(desenho, resto, fonte_do_resto, 0, y, TINTA, 1.25, centro=centro)
    for numero, foto in enumerate(fotos):
        slide.paste(_quadrado(foto, lado), (MARGEM + numero * (lado + VAO), topo_das_miniaturas),
                    _cantos((lado, lado), raio=RAIO // 2))
    return slide


def montar_slides(plano, fotos, pasta):
    """
    Os slides do carrossel em JPEG na pasta (slide_01.jpg...): a capa, um por produto e o do QUERO, na ordem do
    post. fotos: as imagens dos produtos (PIL, abrir_a_foto), na ordem deles. Devolve os caminhos.
    """
    slides = [slide_da_capa(plano["titulo"], fotos)]
    slides += [slide_do_produto(produto, foto) for produto, foto in zip(plano["produtos"], fotos)]
    slides.append(slide_do_quero(fotos))
    caminhos = []
    for numero, slide in enumerate(slides, 1):
        caminho = os.path.join(pasta, f"slide_{numero:02d}.jpg")
        slide.save(caminho, "JPEG", quality=QUALIDADE_DO_JPEG, optimize=True)
        caminhos.append(caminho)
    return caminhos


# --- A amostra ---

def baixar_as_fotos(produtos, baixar=None):
    """
    As fotos dos anúncios (PIL), na ordem dos produtos; None quando alguma não vem (o carrossel não sai pela
    metade). baixar(endereço) -> bytes; sem ele, o do postador (o mesmo dos vídeos).
    """
    if baixar is None:
        import postador_shopee_video as ps   # aqui dentro: o postador é pesado, e só a amostra baixa as fotos
        baixar = ps.baixar_foto
    fotos = []
    for produto in produtos:
        try:
            dados = baixar(produto.get("foto"))
            fotos.append(abrir_a_foto(dados) if dados else None)
        except Exception:
            fotos.append(None)
    return fotos if fotos and all(foto is not None for foto in fotos) else None


def guardar_para_o_claude(caminhos):
    """
    Os slides da amostra também num caso do casos_robo (sem o celular), que o casos_robo.yml leva cifrado ao Claude:
    ele vê o que foi ao privado do Rafael, com os produtos de verdade, sem nada sair do servidor aberto. Nunca
    derruba a amostra. Devolve a pasta do caso, ou None.
    """
    try:
        import casos_robo   # aqui dentro: só a amostra guarda o caso
        pasta = casos_robo.guardar(None, "carrossel", "amostra", "a amostra do carrossel que foi ao privado do Rafael")
        for caminho in caminhos if pasta else []:
            shutil.copy(caminho, pasta)
        return pasta
    except Exception as e:
        logger.warning(f"⚠️ [Carrosséis] Os slides da amostra não foram aos casos: {type(e).__name__}")
        return None


def texto_da_amostra(plano):
    """A legenda do álbum no privado do Rafael: o aviso de que nada foi postado, o tema e a legenda do post."""
    return f"🧪 Amostra do carrossel (nada foi postado)\n\nTema: {plano['tema']}\n\nLegenda:\n{plano['legenda']}"


def links_da_amostra(plano):
    """O que vai depois do álbum: os produtos com o preço e o link do Instagram, e de onde vêm as fotos."""
    linhas = [f"{numero}. {produto['nome_curto']} ({preco_em_reais(produto['preco'])}): {link}"
              for numero, (produto, link) in enumerate(zip(plano["produtos"], plano["links"]["instagram"]), 1)]
    return ("🔗 Os links do carrossel, com a etiqueta do Instagram (no TikTok, os mesmos com a etiqueta dele):\n\n"
            + "\n".join(linhas)
            + "\n\n📷 As fotos desta amostra são as dos anúncios: no carrossel de verdade, cada uma é refeita por IA "
              "no Flow, com o produto em uso numa casa (P395 1).")


async def fazer_a_amostra(agora=None, buscar=None, converter=None, baixar=None, mandar_album=None,
                          mandar_texto=None):
    """
    Um carrossel inteiro, só no privado do Rafael, para o OK dele: o plano sem guardar, as fotos dos anúncios, os
    slides num álbum e os links. Devolve o plano com o número de slides, ou None (o motivo fica no registro).
    """
    plano = await planejar(agora=agora, buscar=buscar, converter=converter, guardar=False)
    if not plano:
        return None
    fotos = baixar_as_fotos(plano["produtos"], baixar=baixar)
    if not fotos:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_AMOSTRA, "sem foto", "a foto de um anúncio não veio",
                                     ok=False, agora=agora)
        return None
    mandar_album = mandar_album or avisar_rafael.mandar_album
    mandar_texto = mandar_texto or avisar_rafael.mandar_texto
    with tempfile.TemporaryDirectory() as pasta:
        caminhos = montar_slides(plano, fotos, pasta)
        foi = mandar_album(caminhos, texto_da_amostra(plano))
        guardar_para_o_claude(caminhos)
    if foi:
        mandar_texto(links_da_amostra(plano))
    registro_processos.registrar(REGISTRO, PROCESSO_DA_AMOSTRA, "mandada" if foi else "não foi",
                                 f"{len(caminhos)} slide(s)", ok=bool(foi), agora=agora)
    return dict(plano, slides=len(caminhos)) if foi else None


def resumo_da_amostra(amostra):
    """O que o carrosseis.yml mostra: só números (o log é público)."""
    if not amostra:
        return "❌ A amostra não foi (o motivo está no registro dos processos)."
    return (f"✅ Amostra no privado do Rafael: {amostra['slides']} slide(s), {len(amostra['produtos'])} produto(s), "
            f"legenda com {len(amostra['legenda'])} letras.")


def resumo_do_plano(plano):
    """O que o teste pelo workflow mostra: só números, nunca o tema, os nomes ou os links (o log é público)."""
    if not plano:
        return "❌ Sem plano (o motivo está no registro dos processos)."
    return (f"✅ Plano nº {plano['id']}: {len(plano['buscas'])} busca(s), {len(plano['produtos'])} produto(s), "
            f"título com {len(plano['titulo'])} letras, legenda com {len(plano['legenda'])} letras e "
            f"{len(_hashtags(plano['legenda']))} hashtag(s), links em {len(plano['links'])} rede(s).")


def main(argumentos):
    if argumentos == ["amostra"]:
        amostra = asyncio.run(fazer_a_amostra())
        print(resumo_da_amostra(amostra))
        return 0 if amostra else 1
    if argumentos == ["plano"]:
        plano = asyncio.run(planejar())
        print(resumo_do_plano(plano))
        return 0 if plano else 1
    print("uso: carrosseis.py amostra|plano")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

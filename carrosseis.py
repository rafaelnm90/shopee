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
A IA escolhe, entre elas, os PRODUTOS_POR_CARROSSEL que combinam entre si e escreve os textos (`conferir_e_escrever`),
e cada rede ganha os links com a etiqueta do carrossel (`links_das_redes`), para o relatório de vendas mostrar o que
os carrosséis trazem. O plano fica na tabela carrosseis, só com ids, textos e números.

As fotos refeitas por IA no Flow, a montagem dos slides, a postagem pelo Motorola e as respostas do QUERO vêm nas
partes seguintes, e nada vai ao ar antes do OK do Rafael na amostra (LIGADO_PADRAO).
Decisões do Rafael: DECISOES.md, Carrosséis no Instagram e no TikTok.
"""
import asyncio
import json
import logging
import re
import sys
from datetime import datetime, timedelta

import api_gemini
import api_shopee
import db
import links_shopee
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

CHAVE_CONFIG = "carrosseis"
REGISTRO = "carrosseis"
PROCESSO_DO_PLANO = "carrossel: plano"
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
LIMITE_DO_TITULO = 40
LIMITE_DO_NOME = 28
LIMITE_DA_FRASE = 60
LIMITE_DA_LEGENDA = 400
HASHTAGS = (3, 5)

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
- "frase": uma frase curta e real sobre o que ele resolve ou como deixa o ambiente, até {limite_frase} letras.
Escreva também:
- "titulo": o título da capa, que faz a pessoa parar e arrastar, até {limite_titulo} letras, sem preço;
- "legenda": a legenda do post, curta, que termina pedindo para comentar QUERO para receber os links no direct, com
  de {min_hashtags} a {max_hashtags} hashtags do tema no fim, até {limite_legenda} letras.
Nada de marca, de promessa que o anúncio não faz nem de preço na legenda.
Responda só com JSON: {{"titulo": "...", "legenda": "...", "produtos": [{{"numero": 1, "nome": "...", "frase": "..."}}]}}"""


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
    quando ela não é um anúncio bom (nota, vendidos, comissão e link do produto).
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


async def conferir_e_escrever(tema, candidatos):
    """
    Os PRODUTOS_POR_CARROSSEL que a IA escolhe entre os candidatos, com os textos: {titulo, legenda, produtos:
    [candidato + nome_curto + frase]}; None quando a resposta não serve (o número errado, o mesmo produto duas
    vezes, um texto fora do tamanho ou a legenda sem o QUERO e as hashtags).
    """
    candidatos = list(candidatos)[:CANDIDATOS_PARA_A_IA]
    if len(candidatos) < PRODUTOS_POR_CARROSSEL:
        return None
    prompt = PROMPT_DO_CONJUNTO.format(
        nicho=NICHO, tema=tema, quantos=PRODUTOS_POR_CARROSSEL,
        candidatos="\n".join(_linha_do_candidato(n, item) for n, item in enumerate(candidatos, 1)),
        limite_nome=LIMITE_DO_NOME, limite_frase=LIMITE_DA_FRASE, limite_titulo=LIMITE_DO_TITULO,
        min_hashtags=HASHTAGS[0], max_hashtags=HASHTAGS[1], limite_legenda=LIMITE_DA_LEGENDA)
    dados = _json_do_texto(await api_gemini.gerar_texto_gemini(prompt))
    if not dados:
        return None
    titulo = _texto(dados.get("titulo"), LIMITE_DO_TITULO)
    legenda = (dados.get("legenda") or "").strip() if isinstance(dados.get("legenda"), str) else ""
    if not titulo or not legenda or len(legenda) > LIMITE_DA_LEGENDA or "quero" not in legenda.lower():
        return None
    if not HASHTAGS[0] <= len(_hashtags(legenda)) <= HASHTAGS[1]:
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
    return {"titulo": titulo, "legenda": legenda, "produtos": escolhidos}


# --- Os links ---

async def links_das_redes(produtos, converter=None):
    """
    {rede: [link de afiliado]} de cada rede (REDES), na ordem dos produtos, com a etiqueta do carrossel e a da
    rede; None quando algum não converte (o post não sai com link sem a marcação de afiliado).
    """
    converter = converter or api_shopee.converter_link_shopee
    links = {}
    for rede in REDES:
        da_rede = []
        for produto in produtos:
            link = await converter(produto["link"], sub_id_nicho=[api_shopee.ETIQUETA_CARROSSEL, rede])
            if not link or link == produto["link"]:
                return None
            da_rede.append(link)
        links[rede] = da_rede
    return links


# --- O plano ---

async def planejar(agora=None, buscar=None, converter=None):
    """
    Monta e guarda o plano de um carrossel: {id, tema, buscas, titulo, legenda, produtos, links}. None quando
    falta alguma parte (o motivo fica no registro, só com números e palavras fixas).
    """
    tema = await escolher_o_tema(agora=agora)
    if not tema:
        registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "sem tema", "a IA não deu um tema que sirva",
                                     ok=False, agora=agora)
        return None
    candidatos = await ofertas_do_tema(tema["buscas"], fora=produtos_recentes(agora=agora), buscar=buscar)
    conjunto = await conferir_e_escrever(tema["tema"], candidatos)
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
    plano = {"tema": tema["tema"], "buscas": tema["buscas"], **conjunto, "links": links}
    plano["id"] = guardar_o_plano(plano, agora=agora)
    registro_processos.registrar(REGISTRO, PROCESSO_DO_PLANO, "planejado",
                                 f"{len(candidatos)} candidato(s), {len(conjunto['produtos'])} no carrossel",
                                 ok=True, agora=agora)
    return plano


def resumo_do_plano(plano):
    """O que o teste pelo workflow mostra: só números, nunca o tema, os nomes ou os links (o log é público)."""
    if not plano:
        return "❌ Sem plano (o motivo está no registro dos processos)."
    return (f"✅ Plano nº {plano['id']}: {len(plano['buscas'])} busca(s), {len(plano['produtos'])} produto(s), "
            f"título com {len(plano['titulo'])} letras, legenda com {len(plano['legenda'])} letras e "
            f"{len(_hashtags(plano['legenda']))} hashtag(s), links em {len(plano['links'])} rede(s).")


def main(argumentos):
    if argumentos != ["plano"]:
        print("uso: carrosseis.py plano")
        return 2
    plano = asyncio.run(planejar())
    print(resumo_do_plano(plano))
    return 0 if plano else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

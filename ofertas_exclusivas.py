"""
As lojas que convidaram a conta do Rafael com uma comissão maior (no app da Shopee, Eu → Criadores & Afiliados → Oferta →
Ofertas Exclusivas).

A API de afiliado já dá essa comissão nos produtos delas, e a escolha do vídeo já a conta. O que ela não diz é quais lojas são:
só a tela do app diz. De tempos em tempos, o robô lê a tela, sem tocar em nada dela (robo_shopee_video.ler_as_exclusivas), e
guarda aqui o nome, a comissão e até quando vale cada convite. Uma vez por dia, a API dá os anúncios bons dessas lojas
(produtos_para_a_busca), e o robô procura vídeos deles nos grupos, como faz com os produtos que já venderam (videos_dos_campeoes).

No banco (chave ofertas_exclusivas), as lojas e os produtos. No registro e no log, só contagens.

Usado por: robo_shopee_video e postador_shopee_video (a tela), videos_dos_campeoes (os produtos), lojas_pela_comissao (bons_da_loja) e
bot_mestre (o achadinho do dia).
Pedido do Rafael (24/12/2026): DECISOES.md, Shopee Vídeo.
"""
import asyncio
import logging
import re
from datetime import datetime, timedelta

import api_shopee
import db
from fuso import fuso_horario

logger = logging.getLogger("Ofertas_Exclusivas")

CHAVE = "ofertas_exclusivas"
FORMATO = "%Y-%m-%d %H:%M:%S"
# Os convites mudam pouco (quase todos não têm data para acabar), e o celular é das aulas: não precisa ser todo dia.
DIAS_ENTRE_LEITURAS = 3
POR_LOJA, PRODUTOS = 4, 16
VEZES_DA_LOJA, ESPERA_DA_LOJA = 3, 3          # as consultas do número da loja, e os s entre elas

# A tela, mapeada em 24/12/2026: cada loja é um cartão, com a foto dela no alto e o nome ao lado.
TITULO, FOTO_DA_LOJA, BARRA_DE_CIMA = "ofertas exclusivas", "AN_ShopHeader_Image_Img", "labelActionBarTitle"
NO_ALTO_DO_CARTAO, AO_LADO_DA_FOTO = 12, 60   # px: o nome começa na altura da foto e logo depois dela
COMISSAO = re.compile(r"^comissão\s+(\d+(?:,\d+)?)\s*%", re.I)
VALIDADE = re.compile(r"^válido de:\s*\d{2}/\d{2}/\d{4}\s*-\s*(\d{2}/\d{2}/\d{4})?", re.I)


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _limpo(texto):
    return " ".join(str(texto or "").split())


def ler():
    return db.ler_config(CHAVE, {}) or {}


# --- A tela do app ---

def na_pagina(lista):
    """A tela (postador_shopee_video.elementos) é a das Ofertas Exclusivas, e não a aba Oferta, que tem um atalho com esse nome?"""
    barra = next((el["caixa"] for el in lista if el["id"] == BARRA_DE_CIMA), None)
    return bool(barra) and any(_limpo(el["texto"]).casefold() == TITULO and barra[1] <= el["caixa"][1] <= barra[3] for el in lista)


def lojas_na_tela(lista):
    """
    As lojas da tela, de cima para baixo: [{"nome", "comissao" (a maior do cartão, em %), "ate" ("AAAA-MM-DD" ou "", sem data
    para acabar), "ativa"}]. No cartão cortado embaixo, falta o que ainda não aparece: a tela seguinte completa (juntar).
    """
    fotos = [el["caixa"] for el in lista if el["id"] == FOTO_DA_LOJA]
    textos = [(el["caixa"], _limpo(el["texto"])) for el in lista if el["texto"].strip()]
    lojas = []
    for numero, (_x1, alto, direita, _y2) in enumerate(fotos):
        embaixo = fotos[numero + 1][1] if numero + 1 < len(fotos) else float("inf")
        nome = next((texto for caixa, texto in textos if abs(caixa[1] - alto) <= NO_ALTO_DO_CARTAO
                     and 0 <= caixa[0] - direita <= AO_LADO_DA_FOTO), "")
        if not nome:
            continue
        do_cartao = [texto for caixa, texto in textos if alto <= caixa[1] < embaixo]
        taxas = [float(achada.group(1).replace(",", ".")) for achada in map(COMISSAO.match, do_cartao) if achada]
        validade = next((achada for achada in map(VALIDADE.match, do_cartao) if achada), None)
        ate = "-".join(reversed(validade.group(1).split("/"))) if validade and validade.group(1) else ""
        lojas.append({"nome": nome, "comissao": max(taxas, default=0.0), "ate": ate,
                      "ativa": any(texto.casefold() == "ativa" for texto in do_cartao)})
    return lojas


def juntar(lidas, da_tela):
    """Junta às lidas ({nome: loja}) as lojas de mais uma tela. True quando a tela trouxe algo novo."""
    antes = {nome: dict(loja) for nome, loja in lidas.items()}
    for loja in da_tela:
        de_antes = lidas.setdefault(loja["nome"], dict(loja))
        de_antes.update(comissao=max(de_antes["comissao"], loja["comissao"]), ate=de_antes["ate"] or loja["ate"],
                        ativa=de_antes["ativa"] or loja["ativa"])
    return lidas != antes


def pendente(agora=None):
    """Está na hora de ler a tela: nenhuma tentativa hoje, e a última leitura há DIAS_ENTRE_LEITURAS dias ou mais?"""
    agora, estado = _agora(agora), ler()
    return ((estado.get("tentado_em") or "")[:10] != agora.strftime("%Y-%m-%d")
            and (estado.get("lido_em") or "")[:10] <= (agora - timedelta(days=DIAS_ENTRE_LEITURAS)).strftime("%Y-%m-%d"))


def anotar_a_tentativa(agora=None):
    db.atualizar_config(CHAVE, lambda dados: dados.update(tentado_em=_agora(agora).strftime(FORMATO)))


def guardar(lidas, agora=None):
    """As lojas da leitura ({nome: loja}) no lugar das de antes; a que continua fica com o número dela na API."""
    def trocar(dados):
        numeros = {loja["nome"]: loja.get("numero") for loja in dados.get("lojas") or []}
        dados.update(lido_em=_agora(agora).strftime(FORMATO),
                     lojas=[dict(loja, numero=numeros.get(loja["nome"])) for loja in lidas.values()])
    db.atualizar_config(CHAVE, trocar)


def lojas(agora=None):
    """As lojas com o convite valendo hoje, a que paga mais primeiro."""
    hoje = _agora(agora).strftime("%Y-%m-%d")
    return sorted((loja for loja in ler().get("lojas") or [] if loja.get("ativa") and (loja.get("ate") or hoje) >= hoje),
                  key=lambda loja: -loja["comissao"])


# --- Os produtos, pela API de afiliado ---

async def _numero_da_loja(loja):
    """O número da loja na API: o já guardado ou o achado pelo nome; None sem ele."""
    if loja.get("numero"):
        return loja["numero"]
    for vez in range(VEZES_DA_LOJA):
        numero = await api_shopee.loja_pelo_nome(loja["nome"])
        if numero is not None:
            break
        await asyncio.sleep(ESPERA_DA_LOJA * (vez + 1))
    if numero:
        def anotar(dados):
            for guardada in dados.get("lojas") or []:
                if guardada["nome"] == loja["nome"]:
                    guardada["numero"] = numero
        db.atualizar_config(CHAVE, anotar)
    return numero or None


def o_que_serve(oferta):
    """
    (o peso na escolha, {"id", "nome", "porcento", "valor", "preco", "nota", "vendas", "imagem", "link"}) do anúncio da API que serve
    para um vídeo, como na escolha do robô (nota, vendidos e o mínimo por venda); None no que não serve.
    """
    import robo_shopee_video as robo    # ele importa o assistente, que importa o videos_dos_campeoes
    porcento, (nota, vendas) = api_shopee.porcento_no_video(oferta), robo.nota_e_vendas(oferta)
    valor = robo.valor_por_venda(float(oferta.get("priceMin") or 0), porcento)
    if not oferta.get("productLink") or not robo.anuncio_bom(nota, vendas) or valor < robo.MINIMO_POR_VENDA:
        return None
    return robo.valor_na_escolha(valor, float(oferta.get("priceMin") or 0), vendas), {
        "id": str(oferta["itemId"]), "nome": oferta.get("productName") or "", "porcento": porcento, "valor": round(valor, 2),
        "preco": float(oferta.get("priceMin") or 0), "nota": nota, "vendas": vendas, "imagem": oferta.get("imageUrl") or "",
        "link": oferta["productLink"]}


async def bons_da_loja(numero, nome, por_loja=POR_LOJA):
    """
    Os anúncios de uma loja (o número dela na API) que servem para um vídeo (o_que_serve), com "loja", até por_loja, do que mais vale
    para o que menos: [(o peso na escolha, o produto)]. Também para as lojas que mais pagam (lojas_pela_comissao).
    """
    servem = [(serve[0], dict(serve[1], loja=nome)) for serve in map(o_que_serve, await api_shopee.ofertas_da_loja(numero)) if serve]
    return sorted(servem, key=lambda par: -par[0])[:por_loja]


async def anuncios_bons(agora=None, por_loja=POR_LOJA, quantos=PRODUTOS):
    """Os bons_da_loja de cada loja com o convite valendo, sem repetir, do que mais vale para o que menos, até quantos."""
    todos = {}
    for loja in lojas(agora):
        numero = await _numero_da_loja(loja)
        for peso, produto in (await bons_da_loja(numero, loja["nome"], por_loja)) if numero else []:
            todos.setdefault(produto["id"], (peso, produto))
    return [produto for _peso, produto in sorted(todos.values(), key=lambda par: -par[0])][:quantos]


async def produtos_para_a_busca(agora=None):
    """Os anuncios_bons do dia, que o videos_dos_campeoes procura nos grupos, também guardados no banco."""
    produtos = await anuncios_bons(agora)
    db.atualizar_config(CHAVE, lambda dados: dados.update(produtos=produtos, produtos_em=_agora(agora).strftime(FORMATO)))
    return produtos

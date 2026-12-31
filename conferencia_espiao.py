"""
O que a API de afiliado da Shopee diz do produto do clone que o bot_mestre põe no
Viral: os números do post, com que o afiliado escolhe o vídeo (numeros_do_post), e a
conferência do nome que a IA do Espião deu ao produto, para o checkup do dia saber se
a análise está certa: depois que o clone sai, o nome da IA é comparado com o da API (o
do link do post), e o registro dos processos anota se confere, sem mudar o post.

Confere quando os dois nomes têm uma palavra de verdade em comum (4 letras ou mais,
sem acento, fora as palavras vazias): o nome da IA é curto ("Garrafa Térmica 🧴") e
o da Shopee é longo, com marca e medidas. Link de vídeo da Shopee Vídeo não tem um
produto só na API e fica como "sem produto na API".
"""
import asyncio
import re
import unicodedata

import assistente_shopee_video
import legendas
import ofertas_exclusivas
import registro_processos

# Quanto a publicação do clone espera a API pelos números do produto: passou disso, o post sai sem eles.
ESPERA_DOS_NUMEROS_S = 15

# Palavras que aparecem em quase todo nome de produto e não dizem qual é.
PALAVRAS_VAZIAS = {
    "para", "com", "sem", "kit", "novo", "nova", "promocao", "oferta", "original", "unidade", "unidades",
    "peca", "pecas", "tamanho", "cores", "frete", "gratis", "envio", "pronta", "entrega", "premium",
}


def palavras(texto):
    """As palavras de verdade do nome: sem acento, minúsculas, 4 letras ou mais, fora as vazias."""
    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return {p for p in re.findall(r"[a-z0-9]+", sem_acento.lower()) if len(p) >= 4 and p not in PALAVRAS_VAZIAS}


def confere(nome_da_ia, nomes_da_api):
    """O nome da IA tem uma palavra de verdade em comum com o nome de algum produto da API?"""
    da_ia = palavras(nome_da_ia)
    return any(da_ia & palavras(nome) for nome in nomes_da_api)


async def numeros_do_post(link):
    """
    (as linhas dos números do post, os produtos do link na API): quanto o produto paga por venda na Shopee Vídeo, a nota e os
    vendidos (legendas.linhas_para_escolher). Sem a resposta da API em ESPERA_DOS_NUMEROS_S, ("", None), e o post sai sem elas.
    A loja que convidou a conta do Rafael com uma comissão maior (ofertas_exclusivas) paga menos aos outros afiliados: o post
    do produto dela vai sem a comissão. Nunca levanta erro.
    """
    try:
        produtos, _destino = await asyncio.wait_for(assistente_shopee_video.produtos_do_link(link), ESPERA_DOS_NUMEROS_S)
        so_dele = {loja["nome"].strip().casefold() for loja in ofertas_exclusivas.lojas()}
    except Exception as e:
        registro_processos.registrar("espiao", "números do post", "API não respondeu", type(e).__name__)
        return "", None
    if not produtos:
        registro_processos.registrar("espiao", "números do post", "sem produto na API")
        return "", produtos
    produto = produtos[0]
    if (produto.get("loja") or "").strip().casefold() in so_dele:
        produto = {**produto, "comissao": 0}
    linhas = legendas.linhas_para_escolher(produto)
    registro_processos.registrar("espiao", "números do post", "com os números" if linhas else "sem número que ajude", ok=True)
    return linhas, produtos


async def anotar(nome_da_ia, link, produtos=None):
    """Anota no registro se o nome da IA confere com o produto do link (produtos: os que a API já deu). Nunca levanta erro."""
    processo = "IA: nome do produto"
    try:
        if produtos is None:
            produtos, _destino = await assistente_shopee_video.produtos_do_link(link)
    except Exception as e:
        registro_processos.registrar("espiao", processo, "API não respondeu", type(e).__name__)
        return
    nomes = [p.get("nome") for p in produtos if p.get("nome")]
    if not nomes:
        registro_processos.registrar("espiao", processo, "sem produto na API")
    elif confere(nome_da_ia, nomes):
        registro_processos.registrar("espiao", processo, "confere", ok=True)
    else:
        registro_processos.registrar("espiao", processo, "não confere", ok=False)

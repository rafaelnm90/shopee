"""
Cliente da API de afiliados da Shopee (GraphQL): converte links em links de
afiliado, busca ofertas e testa chaves.

As credenciais padrão são as que o Rafael manda pelo bot (chave_shopee.py); sem elas,
as do .env (SHOPEE_APP_ID e SHOPEE_APP_SECRET): credenciais(). As funções aceitam
app_id/app_secret de outro afiliado: é assim que os links dos parceiros saem no nome deles.
"""
import asyncio
import os
import json
import time
import hashlib
import re
import sys
import unicodedata
import urllib.parse
import aiohttp
import logging

import links_shopee
from dotenv import load_dotenv

load_dotenv()
SHOPEE_APP_ID = os.getenv('SHOPEE_APP_ID')
SHOPEE_APP_SECRET = os.getenv('SHOPEE_APP_SECRET')

logger = logging.getLogger("API_Shopee")
# A última chave do bot que este robô leu: se o banco falhar numa leitura, ela segue valendo (a do .env pode já ter sido trocada).
_ultima_lida = None


def credenciais():
    """
    (o AppID, a senha) da conta do Rafael, lidos a cada pedido: a chave trocada pelo bot (Acessos do Servidor 🔐 → Chave da Shopee 🔑)
    vale em todos os robôs na hora, sem reiniciar. Sem ela, a do .env.
    """
    global _ultima_lida
    try:
        # Importado aqui: o db troca o sqlite3 do processo, e as ferramentas que só testam chaves não precisam dele.
        import chave_shopee
        _ultima_lida = chave_shopee.guardada()
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não li a chave guardada no banco: {type(e).__name__}")
    return _ultima_lida or (SHOPEE_APP_ID, SHOPEE_APP_SECRET)


def _a_troca_esta_aberta():
    """O Rafael está trocando a chave agora (chave_shopee.troca_aberta)? Na dúvida, não."""
    try:
        import chave_shopee
        return chave_shopee.troca_aberta()
    except Exception:
        return False


def gerar_headers_e_payload(payload_dict, app_id=None, app_secret=None):
    """
    Monta os headers assinados que a API exige: SHA256 de app_id + timestamp +
    payload + secret. Devolve (headers, payload_json); envie exatamente esse
    payload_json, porque a assinatura vale só para ele.

    Sem app_id/app_secret usa as da conta do Rafael (credenciais); com eles, assina
    em nome de outro afiliado (parceiros).
    """
    if not (app_id and app_secret):
        dele_id, dele_senha = credenciais()
        app_id, app_secret = app_id or dele_id, app_secret or dele_senha

    timestamp = int(time.time())
    payload_json = json.dumps(payload_dict, separators=(',', ':'))
    
    fator_base = f"{app_id}{timestamp}{payload_json}{app_secret}"
    assinatura = hashlib.sha256(fator_base.encode('utf-8')).hexdigest()
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={app_id}, Timestamp={timestamp}, Signature={assinatura}"
    }
    return headers, payload_json

def limpar_sub_id(valor, padrao="geral"):
    """
    Deixa o subId só com letras e números (sem acento), até 40 caracteres.

    A Shopee recusa subId com underscore ou outros símbolos (erro 11001 -
    invalid sub id), e a conversão falharia calada, devolvendo o link sem
    rastreio de afiliado. Se não sobrar nada, usa `padrao`.
    """
    texto = unicodedata.normalize("NFKD", str(valor).strip())
    texto = texto.encode("ascii", "ignore").decode("ascii")
    limpo = re.sub(r"[^a-zA-Z0-9]", "", texto)[:40]
    return limpo or padrao

# Onde um link da Shopee diz qual é o produto: no caminho da página do produto
# (Nome-do-produto-i.<loja>.<item> ou product/<loja>/<item>, que cobre também o
# universal-link/product/...), no caminho da página de afiliado por onde passa o link de
# afiliado de outra pessoa (opaanlp/<loja>/<item>) ou num link guardado dentro dos parâmetros
# (an_redir?origin_link=...), por isso a busca vai no texto já decodificado.
PADROES_PAGINA_DO_PRODUTO = (re.compile(r"-i\.(\d+)\.(\d+)"), re.compile(r"/product/(\d+)/(\d+)"))
PADROES_PRODUTO = PADROES_PAGINA_DO_PRODUTO + (re.compile(r"/opaanlp/(\d+)/(\d+)"),)
HOSTS_CURTOS = links_shopee.ENCURTADORES
NAVEGADOR = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}


def produto_do_link(url):
    """
    Link canônico do produto (https://shopee.com.br/product/<loja>/<item>) que o link
    aponta, ou None se ele não leva a um produto (busca, categoria, login...).
    """
    texto = urllib.parse.unquote(urllib.parse.unquote(url or ""))
    for padrao in PADROES_PRODUTO:
        achado = padrao.search(texto)
        if achado:
            return f"https://shopee.com.br/product/{achado.group(1)}/{achado.group(2)}"
    parametros = urllib.parse.parse_qs(urllib.parse.urlsplit(texto).query)
    loja, item = parametros.get("shopid", [""])[0], parametros.get("itemid", [""])[0]
    if loja.isdigit() and item.isdigit():
        return f"https://shopee.com.br/product/{loja}/{item}"
    return None


def tipo_de_link(url):
    """Que página o link abre, numa palavra: serve para o log e o inventário, que não mostram links."""
    if produto_do_link(url):
        return "produto"
    caminho = urllib.parse.urlsplit(url or "").path.lower()
    if _eh_link_curto(url):
        return "link curto"
    if eh_video(url):
        return "vídeo da Shopee Vídeo"
    if "an_redir" in caminho:
        return "redirecionador de afiliado"
    if caminho.startswith("/search"):
        return "busca"
    if "-cat." in caminho or caminho.startswith("/cat"):
        return "categoria"
    if any(trecho in caminho for trecho in ("login", "verify", "captcha")):
        return "login ou verificação"
    if caminho in ("", "/"):
        return "página inicial"
    return "outra página"


async def seguir_link(link, saltos=10):
    """
    Cada endereço por onde o link passa até parar, a começar pelo próprio link. Segue
    um redirecionamento de cada vez para não perder os do meio: a Shopee às vezes manda
    o servidor do produto para outra página (categoria, busca), e o produto só aparece
    num dos saltos.
    """
    caminho = [link]
    try:
        async with aiohttp.ClientSession(headers=NAVEGADOR) as session:
            for _ in range(saltos):
                async with session.get(caminho[-1], allow_redirects=False) as resp:
                    destino = resp.headers.get("Location")
                    if resp.status not in (301, 302, 303, 307, 308) or not destino:
                        break
                caminho.append(urllib.parse.urljoin(caminho[-1], destino))
    except Exception as e:
        logger.error(f"❌ [API Shopee] Erro ao expandir URL: {type(e).__name__}")
    return caminho


def eh_video(link):
    """Link de um vídeo da Shopee Vídeo (sv.shopee.com.br)."""
    host = urllib.parse.urlsplit(link or "").netloc.lower()
    return host.startswith("sv.") and host.endswith("shopee.com.br")


def _eh_link_curto(link):
    host = urllib.parse.urlsplit(link or "").netloc.lower()
    return any(host == h or host.endswith("." + h) for h in HOSTS_CURTOS)


async def link_para_converter(link_original):
    """
    O endereço que vai para a API de afiliado. Link curto: o produto, achado em
    qualquer salto dos redirecionamentos (a própria página do produto, sem os
    parâmetros, ou o link padrão do produto, quando ele aparece na página de afiliado
    de outra pessoa ou guardado num parâmetro). Link de vídeo da Shopee Vídeo:
    o endereço do vídeo inteiro (ver abaixo). Sem produto em lugar nenhum, fica o
    último endereço sem os parâmetros, e o log diz onde o link parou. Link que não é
    curto vai como veio.
    """
    if not _eh_link_curto(link_original):
        return link_original
    caminho = await seguir_link(link_original)
    for endereco in caminho[1:]:
        if any(padrao.search(urllib.parse.urlsplit(endereco).path) for padrao in PADROES_PAGINA_DO_PRODUTO):
            return endereco.split('?')[0]
        # A página de afiliado (opaanlp) é do link de quem postou na origem: convertida como
        # veio, o link novo abre no app uma busca pelo tipo do produto. O link padrão do
        # produto abre o produto.
        produto = produto_do_link(endereco)
        if produto:
            return produto
    if eh_video(caminho[-1]):
        # O link do vídeo não diz qual é o produto: o app descobre pelo vídeo, guiado pelos
        # parâmetros dele (jumpType e companhia). Cortados, o app abre a categoria do
        # produto em vez do produto; por isso o endereço vai inteiro para a API.
        return caminho[-1]
    logger.warning(f"⚠️ [API Shopee] Link sem produto: termina em {tipo_de_link(caminho[-1])}.")
    return caminho[-1].split('?')[0]


# Origem no erros_logs dos links que saíram sem a marcação de afiliado: o /status, o
# monitor de saúde do bot_mestre e o diagnostico.yml contam por ela.
ORIGEM_SEM_CONVERSAO = "Link sem conversão"
# Esperas antes da 2ª e da 3ª tentativa: a API da Shopee às vezes cai por um instante, e
# desistir na primeira falha mandaria o post com o link de outra pessoa.
PAUSAS_ENTRE_TENTATIVAS = (2, 5)
# Os códigos com que a API diz que não reconhece a chave (a senha trocada, o AppID errado): o dela e os da web. Com o Rafael trocando a
# chave agora, o pedido recusado por ela espera a nova, de ESPERA_DA_TROCA em ESPERA_DA_TROCA segundos, enquanto a troca está aberta.
CODIGOS_DA_CHAVE = ("10020", "401", "403")
ESPERA_DA_TROCA = 15


def _registrar_sem_conversao(motivo, sub_id, parceiro, pagina="?"):
    """
    Grava no erros_logs que um link saiu sem a marcação de afiliado, com o robô, o
    subId e o motivo, sem o link. motivo = (frase, tipo, detalhe): o tipo
    (sem_chaves, recusa, sem_resposta) e o detalhe (código da API ou tipo do erro) vão
    também no contexto, que o diagnostico.yml conta sem mostrar o texto. pagina é o tipo
    do endereço que foi à API, pelo tipo_de_link (só o rótulo fixo, nunca o link): a
    recusa 11001, de parâmetro, não diz qual endereço a API não aceitou, e o diagnóstico
    de 18/12 não tinha como saber se era um vídeo, uma busca ou outra página.
    Decisão do Rafael: DECISOES.md, Canal Viral.
    """
    frase, tipo, detalhe = motivo
    robo = os.path.splitext(os.path.basename(sys.argv[0] or ""))[0] or "?"
    sem_marca = "sem a marcação do parceiro" if parceiro else "sem a sua marcação"
    try:
        # Importado aqui: o utils mexe no logging e no sqlite3 do processo, e as
        # ferramentas que só testam chaves não precisam dele.
        from utils import registrar_erro_json
        registrar_erro_json(f"link saiu {sem_marca} ({robo}, subId {sub_id}): {frase}",
                            origem=ORIGEM_SEM_CONVERSAO,
                            contexto_extra={"robo": robo, "tipo": tipo, "detalhe": str(detalhe)[:40],
                                            "pagina": pagina})
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não registrou o link sem conversão: {type(e).__name__}")


def _motivo_da_recusa(status, resposta):
    """A recusa da API: (frase curta com o código e a mensagem do primeiro erro, "recusa", código)."""
    erros = (resposta or {}).get("errors") if isinstance(resposta, dict) else None
    if erros and isinstance(erros, list) and isinstance(erros[0], dict):
        extra = erros[0].get("extensions") or {}
        codigo = extra.get("code", "")
        mensagem = str(extra.get("message") or erros[0].get("message") or "")[:80]
        return f"a API recusou ({codigo} {mensagem})".replace("( ", "(").strip(), "recusa", codigo or status
    return f"a API recusou (status {status})", "recusa", status


# O grupo de cada link de afiliado, a 1ª etiqueta (o Sub_id1 da Shopee); a 2ª é o tipo do post (etiquetas_dos_links). O relatório de vendas
# traz as etiquetas de volta (utmContent), e o vendas.py soma a comissão por grupo e por produto. Pedidos do Rafael (P13 e 30/12/2026):
# DECISOES.md, Financeiro.
ETIQUETA_VIRAL = "viral"
ETIQUETA_AUTORAIS = "autorais"
ETIQUETA_ESPELHADOR = "espelhador"
# A Central de Achadinhos: as ofertas, o Buscador e os avisos de preço dele.
ETIQUETA_ACHADINHOS = "achadinhos"
# O vídeo dos Autorais repostado no Grupo Público.
ETIQUETA_GRUPO_PUBLICO = "grupopublico"
# O link que o robô da Shopee Vídeo abre no celular para curtir o produto de maior comissão
# (o app não abre o endereço /product/ direto; o link curto, sim).
ETIQUETA_SHOPEE_VIDEO = "shopeevideo"
# Os links do Canal Afiliados: os do vídeo do robô da Shopee Vídeo que vai para lá depois de postado (pedidos_do_canal.py) e os do Criar
# Postagem 📝.
ETIQUETA_CANAL_AFILIADOS = "canalafiliados"
# O link de cada vídeo que vai ao grupo dos amigos (amigos_shopee_video.py), o do Rafael: a compra
# de quem abre o link, nos 7 dias da Shopee, fica com ele (pedido de 22/11).
ETIQUETA_GRUPO_DOS_AMIGOS = "grupoamigos"

def etiquetas(sub_ids):
    """Os subIds limpos (até 5, o limite da Shopee) de um texto ou de uma lista de textos."""
    lista = [sub_ids] if isinstance(sub_ids, str) else list(sub_ids or [])
    return [limpar_sub_id(s) for s in lista if str(s).strip()][:5] or ["geral"]


async def converter_link_shopee(link_original, sub_id_nicho="geral", app_id=None, app_secret=None,
                                avisar_falha=True):
    """
    Converte um link da Shopee em link curto de afiliado, marcado com o subId
    do nicho para rastrear de onde veio a venda. sub_id_nicho pode ser uma lista
    (até 5 etiquetas: o grupo, o tipo do post e os detalhes, ["achadinhos", "foto", "casa"]).

    Erro de rede ou recusa da API: tenta de novo duas vezes (PAUSAS_ENTRE_TENTATIVAS).
    Em QUALQUER falha que sobrar (sem chaves, erro de rede, recusa da API) devolve o link
    original: a postagem segue, mas sem rastreio de afiliado. A falha vai para o
    erros_logs (o /status e o monitor de saúde mostram), menos com
    avisar_falha=False, usado pelas ferramentas de diagnóstico. Para saber o
    motivo de uma recusa, use testar_chaves_afiliado.

    Com app_id/app_secret, o link sai no nome do parceiro.
    """
    dele_id, dele_senha = credenciais()
    cred_id, cred_secret = app_id or dele_id, app_secret or dele_senha
    sub_ids = etiquetas(sub_id_nicho)
    sub_id_limpo = "-".join(sub_ids)

    def falhou(motivo, endereco=link_original):
        if avisar_falha:
            _registrar_sem_conversao(motivo, sub_id_limpo, parceiro=bool(app_id),
                                     pagina=tipo_de_link(endereco))
        return link_original

    if not cred_id or not cred_secret:
        logger.warning("⏳ [API Shopee] Chaves ausentes. Ignorando conversão.")
        return falhou(("sem as chaves de afiliado", "sem_chaves", "-"))

    # O link de afiliado sai para o produto, e não para a página onde o redirecionamento
    # parou: se a Shopee manda o servidor para a categoria, o link levaria o cliente para
    # a categoria em vez do produto.
    link_processar = await link_para_converter(link_original)

    endpoint = "https://open-api.affiliate.shopee.com.br/graphql"

    payload = {
        "query": "mutation generateShortLink($originUrl: String!, $subIds: [String!]) { generateShortLink(input: {originUrl: $originUrl, subIds: $subIds}) { shortLink } }",
        "variables": {
            "originUrl": link_processar,
            "subIds": sub_ids
        }
    }

    pausas, tentativa = [0, *PAUSAS_ENTRE_TENTATIVAS], -1
    while pausas:
        pausa, tentativa = pausas.pop(0), tentativa + 1
        if pausa:
            await asyncio.sleep(pausa)
        # A assinatura leva a hora: cada tentativa assina de novo.
        headers, payload_json = gerar_headers_e_payload(payload, app_id, app_secret)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(endpoint, headers=headers, data=payload_json) as response:
                    resposta_dados = await response.json()
                    if response.status == 200 and "data" in resposta_dados and resposta_dados["data"].get("generateShortLink"):
                        return resposta_dados["data"]["generateShortLink"]["shortLink"]
                    logger.error(f"❌ [API Shopee] Falha na conversão (tentativa {tentativa + 1}): {resposta_dados}")
                    motivo = _motivo_da_recusa(response.status, resposta_dados)
        except Exception as e:
            logger.error(f"❌ [API Shopee] Erro de comunicação com o servidor (tentativa {tentativa + 1}): {e}")
            motivo = (f"sem resposta da API ({type(e).__name__})", "sem_resposta", type(e).__name__)
        if not pausas and not app_id and str(motivo[2]) in CODIGOS_DA_CHAVE and _a_troca_esta_aberta():
            pausas.append(ESPERA_DA_TROCA)
    return falhou(motivo, link_processar)

# A busca de ofertas que a API nega (o garimpo, o buscador e o robô da Shopee Vídeo a usam): o
# registro de processos guarda só o código do erro da API e o programa que pediu, para o checkup
# mostrar a causa, sem a palavra buscada nem a mensagem. O robô da Shopee Vídeo conta essas linhas
# perto do produto que o app não deixa na tela final (robo_shopee_video.erros_da_api_da_shopee).
ROBO_DO_REGISTRO = "api_shopee"
PROCESSO_DA_BUSCA_NEGADA = "busca de ofertas negada"
# O código 10000 é o erro de sistema da própria Shopee: passa sozinho, e a mesma busca, uns
# segundos depois, costuma dar certo (o checkup de 05/11 mostrou o código da busca negada que
# aparecia 1 vez por dia; o de 06/11, uma que não passou nem na 2ª; os de 10/11, umas 10 por dia que
# não passaram nem na 3ª, enquanto a 3ª salvava mais buscas que a 2ª; o de 11/11, 9 que não passaram
# nem na 4ª, com a 4ª salvando 3: o erro às vezes dura mais de 20 s).
# A busca tenta de novo até TENTATIVAS_NO_ERRO_DE_SISTEMA vezes, cada espera maior que a anterior
# (ESPERA_NO_ERRO_DE_SISTEMA segundos vezes o número da tentativa: 3, 6, 9, 12 e 15 s), e o registro
# anota em que tentativa a busca foi salva.
CODIGO_DO_ERRO_DE_SISTEMA = "10000"
TENTATIVAS_NO_ERRO_DE_SISTEMA = 6
ESPERA_NO_ERRO_DE_SISTEMA = 3
PROCESSO_DO_ERRO_DE_SISTEMA = "busca de ofertas: erro de sistema da Shopee"


def rotulo_do_codigo(codigo):
    """
    O código do erro da API como o registro guarda: com o ponto do milhar ("código 10.000"), porque
    o registro troca os números de 5 dígitos por #, como ids; "sem código" sem ele.
    """
    return f"código {int(codigo):,}".replace(",", ".") if codigo else "sem código"


# A busca negada pelo erro de sistema da Shopee, como o registro a guarda.
RESULTADO_DO_ERRO_DE_SISTEMA = rotulo_do_codigo(CODIGO_DO_ERRO_DE_SISTEMA)


def codigo_do_erro(erros):
    """O código do 1º erro que a API devolveu, só os dígitos ("" sem código)."""
    primeiro = erros[0] if isinstance(erros, list) and erros and isinstance(erros[0], dict) else {}
    return re.sub(r"\D", "", str((primeiro.get("extensions") or {}).get("code") or ""))[:8]


def _quem_pediu():
    return os.path.splitext(os.path.basename(sys.argv[0] or ""))[0] or "?"


def _registrar_busca_negada(erros):
    codigo = codigo_do_erro(erros)
    quem = _quem_pediu()
    try:
        # Importado aqui, como o utils no link sem conversão: as ferramentas que só testam as
        # chaves não precisam do banco.
        import registro_processos
        registro_processos.registrar(ROBO_DO_REGISTRO, PROCESSO_DA_BUSCA_NEGADA, rotulo_do_codigo(codigo), quem, ok=False)
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não anotou a busca negada: {type(e).__name__}")


class BuscaNegada(Exception):
    """
    A busca de ofertas ficou sem a resposta da API (negada, como o erro de sistema da Shopee que não
    passou em nenhuma tentativa, fora do ar ou sem as chaves): não é o mesmo que a busca não achar
    nada. Só quem pede (negada_levanta=True) a recebe; os outros continuam com a lista vazia.
    """


def _sem_ofertas(negada_levanta, motivo):
    """A lista vazia da busca que falhou, ou BuscaNegada(motivo) para quem pediu."""
    if negada_levanta:
        raise BuscaNegada(motivo)
    return []


# A comissão de um produto num vídeo da Shopee Vídeo. Desde 01/07/2026, a parte da Shopee no canal Shopee Video é de
# 1,5% (Central de Ajuda do Afiliado, artigo 223989: "ajustada de 3% para 1.5%"); os 3% são das vendas pelas redes
# sociais. A comissão extra do vendedor vale nos dois. A API de afiliado dá a das redes sociais: commissionRate, a
# soma da parte da Shopee (shopeeCommissionRate) e da do vendedor (sellerCommissionRate), que vêm separadas em todo
# produto (a sonda do video_ia.yml produtos, em 24/11/2026). O robô e o modo assistente da Shopee Vídeo pedem as
# três e mostram, escolhem e contam o mínimo por venda pela do vídeo. Escolha do Rafael (24/11/2026, P297 1):
# DECISOES.md, Shopee Vídeo.
COMISSAO_DA_SHOPEE_NO_VIDEO = 0.015
COMISSAO_DA_SHOPEE_NAS_REDES = 0.03
CAMPOS_DA_COMISSAO = "commissionRate sellerCommissionRate shopeeCommissionRate"

# O que a busca de ofertas e a lista dos produtos em alta pedem de cada produto.
CAMPOS_DA_OFERTA = ("itemId productName price priceMin priceMax priceDiscountRate ratingStar sales shopName "
                    "imageUrl productLink " + CAMPOS_DA_COMISSAO)
# O número da loja e as categorias do anúncio, da mais larga para a mais certa.
CAMPOS_DA_LOJA = "shopId productCatIds"


def _taxa(valor):
    """A taxa da API (texto ou número, de 0 a 1) como número; None quando ela não veio ou não é número."""
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def comissao_no_video(oferta):
    """
    A taxa (de 0 a 1) que o produto da oferta da API paga num vídeo da Shopee Vídeo: COMISSAO_DA_SHOPEE_NO_VIDEO mais
    a extra do vendedor. A extra é a sellerCommissionRate; sem ela na oferta, o que a commissionRate passa da parte da
    Shopee (a shopeeCommissionRate ou, sem ela, COMISSAO_DA_SHOPEE_NAS_REDES). O produto sem comissão na API
    (commissionRate vazia ou zero) não paga nada.
    """
    oferta = oferta or {}
    total = _taxa(oferta.get("commissionRate"))
    if not total:
        return 0.0
    vendedor = _taxa(oferta.get("sellerCommissionRate"))
    if vendedor is None:
        da_shopee = _taxa(oferta.get("shopeeCommissionRate"))
        vendedor = total - (COMISSAO_DA_SHOPEE_NAS_REDES if da_shopee is None else da_shopee)
    # Arredondado: 0.035 - 0.03 dá 0.0050000000000000044, e a taxa igual tem de ser igual.
    return round(COMISSAO_DA_SHOPEE_NO_VIDEO + max(0.0, vendedor), 6)


def porcento_no_video(oferta):
    """A comissao_no_video em % (1.5 para 1,5%), arredondada: 0.035 * 100 dá 3.5000000000000004."""
    return round(comissao_no_video(oferta) * 100, 4)


async def buscar_ofertas_shopee(keyword, limite=10, app_id=None, app_secret=None, sort_type=2,
                                negada_levanta=False):
    """
    Busca produtos na Shopee por palavra-chave. Devolve a lista de produtos
    (nodes da API) ou lista vazia em qualquer erro; com negada_levanta=True, a
    busca que fica sem a resposta da API levanta BuscaNegada (o robô da Shopee
    Vídeo não deixa um vídeo de lado por uma falha da API).

    sort_type: 1=relevância, 2=mais vendidos, 3=preço maior, 4=preço menor,
    5=maior comissão. O padrão 2 é o do garimpo de ofertas. O buscador usa 1,
    porque ordenar por preço num conjunto pouco relevante traz acessório
    barato em vez do produto (sort_type=4 traz capinha de fone, não fone).
    """
    payload = {
        "query": "query getProductOffer($keyword: String!, $limit: Int!, $sortType: Int) { "
                 "productOfferV2(keyword: $keyword, limit: $limit, sortType: $sortType) { "
                 f"nodes {{ {CAMPOS_DA_OFERTA} }} }} }}",
        "variables": {
            "keyword": keyword,
            "limit": limite,
            "sortType": sort_type
        }
    }
    return await _pedir_ofertas(payload, app_id, app_secret, negada_levanta)


# A lista dos produtos em alta da Shopee (os de melhor desempenho entre os afiliados), sem palavra de busca: o
# listType 2 do productOfferV2, OFERTAS_POR_PAGINA por página (o máximo que a API aceita: com 100, ela recusa),
# página por página, sem repetir produto entre elas. Conferido com a chave do Rafael em 16/11/2026, pela sonda
# do video_ia.yml (produtos): a lista dos de maior comissão (listType 1) vem vazia, e a ordem (sortType) não
# muda a lista sem palavra de busca. O robô da Shopee Vídeo tira dela o produto do vídeo de IA do dia (P234 1).
LISTA_EM_ALTA = 2
OFERTAS_POR_PAGINA = 50
PAGINAS_EM_ALTA = 2


async def ofertas_em_alta_shopee(paginas=PAGINAS_EM_ALTA, app_id=None, app_secret=None, negada_levanta=False):
    """
    Os produtos em alta da Shopee pela API de afiliado, as primeiras `paginas` páginas (OFERTAS_POR_PAGINA em cada
    uma): a lista de produtos (nodes da API, como na busca de ofertas), ou lista vazia em qualquer erro. Com
    negada_levanta=True, a 1ª página que fica sem a resposta da API levanta BuscaNegada; das seguintes, a que
    falha só encerra a lista (as páginas de antes valem).
    """
    ofertas = []
    for pagina in range(1, paginas + 1):
        # Os números vão direto na consulta, como a API os aceitou na sonda.
        payload = {"query": f"query {{ productOfferV2(listType: {LISTA_EM_ALTA}, limit: {OFERTAS_POR_PAGINA}, "
                            f"page: {pagina}) {{ nodes {{ {CAMPOS_DA_OFERTA} }} pageInfo {{ hasNextPage }} }} }}"}
        try:
            nodes, continua = await _pedir_ofertas(payload, app_id, app_secret, negada_levanta or pagina > 1,
                                                   com_a_proxima=True)
        except BuscaNegada:
            if pagina == 1 and negada_levanta:
                raise
            break
        ofertas += nodes or []
        if not nodes or not continua:
            break
    return ofertas


LOJAS_POR_PAGINA, MAIOR_COMISSAO = 50, 2          # o sortType do shopOfferV2


async def loja_pelo_nome(nome):
    """
    O número da loja com este nome, igual ao do app, pela API de afiliado: 0 quando ela não acha nenhuma e None quando não
    responde. Usado pelas lojas das Ofertas Exclusivas (ofertas_exclusivas), que o app mostra só pelo nome.
    """
    def simples(texto):
        return " ".join(str(texto or "").split()).casefold()

    dados = await _consultar(f"query {{ shopOfferV2(keyword: {json.dumps(nome, ensure_ascii=False)}, limit: 10) "
                             "{ nodes { shopId shopName } } }")
    if dados is None:
        return None
    achadas = (dados.get("shopOfferV2") or {}).get("nodes") or []
    return next((int(loja["shopId"]) for loja in achadas if simples(loja.get("shopName")) == simples(nome)), 0)


async def lojas_pela_comissao(paginas=3):
    """
    As lojas com oferta de afiliado, da que mais paga para a que menos (a "Oferta de loja" do site do afiliado): [{"shopId", "shopName",
    "commissionRate", "ratingStar", "periodEndTime"}], até LOJAS_POR_PAGINA de cada página. A página que a API nega encerra a lista.
    """
    lojas = []
    for pagina in range(1, paginas + 1):
        dados = None
        for vez in range(TENTATIVAS_NO_ERRO_DE_SISTEMA):
            dados = await _consultar(f"query {{ shopOfferV2(sortType: {MAIOR_COMISSAO}, limit: {LOJAS_POR_PAGINA}, page: {pagina}) "
                                     "{ nodes { shopId shopName commissionRate ratingStar periodEndTime } } }")
            if dados is not None:
                break
            await asyncio.sleep(ESPERA_NO_ERRO_DE_SISTEMA * (vez + 1))
        da_pagina = ((dados or {}).get("shopOfferV2") or {}).get("nodes") or []
        lojas += da_pagina
        if len(da_pagina) < LOJAS_POR_PAGINA:
            break
    return lojas


async def ofertas_da_loja(loja):
    """
    Os produtos com comissão do vendedor da loja (o número dela), até OFERTAS_POR_PAGINA, os mais vendidos primeiro, com os
    CAMPOS_DA_OFERTA e as categorias; lista vazia em qualquer erro. Sem o isAMSOffer, a API deu erro de sistema em metade das lojas (a
    sonda de 24/12/2026).
    """
    return await _ofertas_com_extra(f"shopId: {int(loja)}")


async def ofertas_da_categoria(categoria):
    """Como as da loja (ofertas_da_loja), com os produtos de uma categoria da Shopee (o número dela), de todas as lojas."""
    return await _ofertas_com_extra(f"productCatId: {int(categoria)}")


async def _ofertas_com_extra(filtro):
    consulta = (f"query {{ productOfferV2({filtro}, isAMSOffer: true, sortType: 2, limit: {OFERTAS_POR_PAGINA}) "
                f"{{ nodes {{ {CAMPOS_DA_OFERTA} {CAMPOS_DA_LOJA} }} }} }}")
    return await _pedir_ofertas({"query": consulta}, None, None, False)


async def oferta_com_a_loja(item):
    """
    A oferta do produto de id item (oferta_do_item), com o número da loja (shopId) e as categorias do anúncio (productCatIds, da mais
    larga para a mais certa). None quando a API não acha o produto, não responde ou devolve outro. Usado pelos irmãos dos campeões
    (irmaos_dos_campeoes).
    """
    if not str(item or "").isdigit():
        return None
    _, no = await _consultar_um_produto(None, item, f"{CAMPOS_DA_OFERTA} {CAMPOS_DA_LOJA}")
    if not no or str(no.get("itemId") or "") != str(item) or not no.get("shopId"):
        return None
    return dict(no, productCatIds=[numero for numero in no.get("productCatIds") or [] if numero])


async def quem_vende(item):
    """
    O anúncio de id item com a loja e o tipo dela (shopType: 1 é a oficial da marca, 2 e 4 as indicadas pela Shopee); None quando a API
    não o acha ou não responde. Usado pela suspeita de réplica (replicas).
    """
    if not str(item or "").isdigit():
        return None
    return (await _consultar_um_produto(None, item, f"{CAMPOS_DA_OFERTA} {CAMPOS_DA_LOJA} shopType"))[1]


async def quem_vende_na_busca(busca):
    """Os anúncios de uma busca, dos mais vendidos para os menos, como no quem_vende; [] sem a resposta da API."""
    dados = await _consultar(f"query {{ productOfferV2(keyword: {json.dumps(busca, ensure_ascii=False)}, sortType: 2, "
                             f"limit: {OFERTAS_POR_PAGINA}) {{ nodes {{ {CAMPOS_DA_OFERTA} {CAMPOS_DA_LOJA} shopType }} }} }}")
    return ((dados or {}).get("productOfferV2") or {}).get("nodes") or []


async def _pedir_ofertas(payload, app_id, app_secret, negada_levanta, com_a_proxima=False):
    """
    O pedido de produtos (productOfferV2) à API de afiliado, com as novas tentativas no erro de sistema da
    Shopee: a lista de produtos (nodes), ou lista vazia em qualquer erro (BuscaNegada com negada_levanta).
    Com com_a_proxima, (a lista, se a API diz que há outra página).
    """
    dele_id, dele_senha = credenciais()
    cred_id, cred_secret = app_id or dele_id, app_secret or dele_senha

    def devolver(nodes, continua=False):
        return (nodes, continua) if com_a_proxima else nodes

    if not cred_id or not cred_secret:
        logger.warning("⏳ [API Shopee] Chaves financeiras ausentes.")
        return devolver(_sem_ofertas(negada_levanta, "sem as chaves"))

    endpoint = "https://open-api.affiliate.shopee.com.br/graphql"
    for tentativa in range(1, TENTATIVAS_NO_ERRO_DE_SISTEMA + 1):
        # A assinatura leva a hora: cada tentativa assina de novo.
        headers, payload_json = gerar_headers_e_payload(payload, app_id, app_secret)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(endpoint, headers=headers, data=payload_json) as response:
                    if response.status != 200:
                        return devolver(_sem_ofertas(negada_levanta, f"status {response.status}"))
                    dados = await response.json()
            erros = dados.get("errors")
            codigo = codigo_do_erro(erros) if erros else ""
            if codigo == CODIGO_DO_ERRO_DE_SISTEMA and tentativa < TENTATIVAS_NO_ERRO_DE_SISTEMA:
                logger.warning("⚠️ [API Shopee] Erro de sistema da Shopee na busca de ofertas: tento de novo.")
                await asyncio.sleep(ESPERA_NO_ERRO_DE_SISTEMA * tentativa)
                continue
            if (codigo in CODIGOS_DA_CHAVE and tentativa < TENTATIVAS_NO_ERRO_DE_SISTEMA and not app_id
                    and _a_troca_esta_aberta()):
                await asyncio.sleep(ESPERA_DA_TROCA)
                continue
            if erros:
                if codigo_do_erro(erros) == CODIGO_DO_ERRO_DE_SISTEMA:
                    # O erro de sistema da própria Shopee que não passou em nenhuma tentativa é dela e passa
                    # sozinho, e quem pediu já trata a busca sem resposta: aviso, não erro (o checkup cobrava
                    # todo dia um erro que não é nosso). O registro continua contando cada um.
                    logger.warning(f"⚠️ [API Shopee] A Shopee seguiu com erro de sistema nas "
                                   f"{TENTATIVAS_NO_ERRO_DE_SISTEMA} tentativas da busca de ofertas.")
                else:
                    logger.error(f"❌ [API Shopee] A API negou o rastreio: {erros[0].get('message')}")
                _registrar_busca_negada(erros)
                return devolver(_sem_ofertas(negada_levanta, rotulo_do_codigo(codigo_do_erro(erros))))
            if tentativa > 1:
                _registrar_nova_tentativa(tentativa)
            lista = dados.get("data", {}).get("productOfferV2", {})
            _anotar_os_precos(lista.get("nodes"))
            return devolver(_sem_capacidade_falsa(lista.get("nodes") or []),
                            bool((lista.get("pageInfo") or {}).get("hasNextPage")))
        except BuscaNegada:
            raise
        except Exception as e:
            logger.error(f"❌ [API Shopee] Erro crítico na prospecção de ofertas: {e}")
            return devolver(_sem_ofertas(negada_levanta, type(e).__name__))
    return devolver(_sem_ofertas(negada_levanta, "sem resposta"))


def _anotar_os_precos(ofertas):
    """O preço de hoje de cada produto da busca, para um post só dizer "o menor preço em N dias" quando for verdade."""
    try:
        # Importado aqui, como o registro: as ferramentas que só testam as chaves não precisam do banco.
        import precos_vistos
        precos_vistos.anotar(ofertas)
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não guardou os preços da busca: {type(e).__name__}")


def _sem_capacidade_falsa(ofertas):
    """As ofertas sem o pen drive, o cartão e o HD de capacidade falsa (precos_vistos.capacidade_falsa), em todo robô."""
    try:
        import precos_vistos
        return [oferta for oferta in ofertas if not precos_vistos.capacidade_falsa(oferta)]
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não olhei a capacidade dos anúncios: {type(e).__name__}")
        return ofertas


def _registrar_nova_tentativa(tentativa):
    try:
        import registro_processos
        registro_processos.registrar(ROBO_DO_REGISTRO, PROCESSO_DO_ERRO_DE_SISTEMA, f"deu certo na {tentativa}ª tentativa",
                                     _quem_pediu(), ok=True)
    except Exception as e:
        logger.error(f"❌ [API Shopee] Não anotou a nova tentativa da busca: {type(e).__name__}")

async def _consultar_um_produto(loja, item, campos):
    """
    O anúncio loja/item na API de afiliado, com os campos pedidos: (True, o nó) quando ela respondeu, com o nó None
    quando ela não acha o produto, e (False, None) quando a consulta não deu certo (rede, chave, limite).
    """
    if not all(credenciais()):
        return False, None
    # Números direto na consulta: declarar a variável como Int64 dá "wrong type". Sem a loja (o relatório de
    # vendas só dá o id do produto), a consulta vai só pelo id.
    filtro = f"shopId: {int(loja)}, itemId: {int(item)}" if loja is not None else f"itemId: {int(item)}"
    payload = {"query": f"query {{ productOfferV2({filtro}, limit: 1) "
                        f"{{ nodes {{ {campos} }} }} }}"}
    headers, corpo = gerar_headers_e_payload(payload)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post("https://open-api.affiliate.shopee.com.br/graphql",
                                    headers=headers, data=corpo) as resposta:
                if resposta.status != 200:
                    return False, None
                dados = await resposta.json(content_type=None) or {}
    except Exception as e:
        logger.warning(f"⚠️ [API Shopee] Consulta de produto falhou: {type(e).__name__}")
        return False, None
    if dados.get("errors"):
        return False, None
    nos = ((dados.get("data") or {}).get("productOfferV2") or {}).get("nodes") or []
    return True, (nos[0] if nos else None)


async def produto_a_venda(loja, item):
    """
    O produto (loja/item) ainda está à venda pela API de afiliado? True se ela acha,
    False se não acha (saiu de linha ou a loja tirou do ar) e None se a consulta não
    deu certo (rede, chave, limite): quem chama não conta a falha como produto fora.
    Usado pela faxina do Acervo Viral (faxina_viral).
    """
    consultou, no = await _consultar_um_produto(loja, item, "itemId")
    return bool(no) if consultou else None


async def link_do_item(item):
    """
    O link do anúncio (o productLink da API de afiliado) do produto de id item, sem a loja: o relatório de vendas
    só dá o id. None quando a API não acha o produto, não responde ou devolve outro (o id é conferido). Usado pela
    segunda chance (P357 2 e P358 1).
    """
    if not str(item or "").isdigit():
        return None
    _, no = await _consultar_um_produto(None, item, "itemId productLink")
    if not no or str(no.get("itemId") or "") != str(item):
        return None
    return no.get("productLink") or None


async def oferta_do_item(item):
    """
    A oferta (os CAMPOS_DA_OFERTA, como na busca) do produto de id item, sem a loja. None quando a API não acha o produto,
    não responde ou devolve outro (o id é conferido). Usado pelo achadinho do que já vendeu.
    """
    if not str(item or "").isdigit():
        return None
    _, no = await _consultar_um_produto(None, item, CAMPOS_DA_OFERTA)
    if not no or str(no.get("itemId") or "") != str(item):
        return None
    _anotar_os_precos([no])
    return no


async def anuncio_do_item(item):
    """
    {"link", "nome"} do anúncio do produto de id item (o productLink e o productName da API de afiliado), sem a loja.
    None quando a API não acha o produto, não responde ou devolve outro (o id é conferido). Usado pela vitrine do
    afiliado (P406 1), que importa o produto pelo link do anúncio.
    """
    if not str(item or "").isdigit():
        return None
    _, no = await _consultar_um_produto(None, item, "itemId productLink productName")
    if not no or str(no.get("itemId") or "") != str(item) or not no.get("productLink"):
        return None
    return {"link": no["productLink"], "nome": no.get("productName") or ""}


async def situacao_do_anuncio(item):
    """
    Como está hoje o anúncio do produto de id item, pela API de afiliado: {"preco", "nota", "vendidos", "porcento"} (a
    comissão num vídeo da Shopee Vídeo, em %), {} quando ela não acha mais o produto e None quando não responde.
    Usado pelo relatório de vendas do Claude, para ver se o campeão que parou de vender ainda está à venda.
    """
    if not str(item or "").isdigit():
        return None
    respondeu, no = await _consultar_um_produto(None, item, "itemId priceMin ratingStar sales " + CAMPOS_DA_COMISSAO)
    if not respondeu:
        return None
    if not no or str(no.get("itemId") or "") != str(item):
        return {}
    return {"preco": _taxa(no.get("priceMin")), "nota": _taxa(no.get("ratingStar")),
            "vendidos": int(_taxa(no.get("sales")) or 0), "porcento": porcento_no_video(no)}


async def _consultar(consulta):
    """O "data" da resposta da API de afiliado a uma consulta escrita inteira, ou None quando ela não dá certo."""
    if not all(credenciais()):
        return None
    return await consultar_com(None, None, consulta)


async def consultar_com(app_id, app_secret, consulta):
    """O _consultar com uma chave dada (a que ainda vai ser guardada, no chave_shopee), ou com a da conta do Rafael, sem ela."""
    headers, corpo = gerar_headers_e_payload({"query": consulta}, app_id, app_secret)
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post("https://open-api.affiliate.shopee.com.br/graphql",
                                    headers=headers, data=corpo) as resposta:
                dados = await resposta.json(content_type=None) if resposta.status == 200 else None
    except Exception as e:
        logger.warning(f"⚠️ [API Shopee] Consulta do relatório falhou: {type(e).__name__}")
        return None
    return None if not dados or dados.get("errors") else dados.get("data") or {}


# O que diz por onde a compra chegou. Um campo que a API não tem derruba a consulta inteira: por isso ela é separada da
# do financeiro, e os campos são conferidos antes na lista que a própria API dá.
CAMPOS_DO_CAMINHO = ("purchaseTime", "clickTime", "device", "referrer", "utmContent")


async def caminho_das_compras(inicio, fim):
    """
    (os campos que a API tem, as compras de inicio a fim, em segundos, com só os CAMPOS_DO_CAMINHO) para o relatório de
    vendas do Claude: se o clique veio do aplicativo ou do site e quanto tempo antes da compra. (None, None) quando a
    API não responde.
    """
    dados = await _consultar('query { __type(name: "ConversionReport") { fields { name } } }')
    campos = [str(c.get("name")) for c in ((dados or {}).get("__type") or {}).get("fields") or []]
    pedir = [c for c in CAMPOS_DO_CAMINHO if not campos or c in campos]
    dados = await _consultar(f"query {{ conversionReport(purchaseTimeStart: {int(inicio)}, purchaseTimeEnd: {int(fim)}, "
                             f"limit: 500) {{ nodes {{ {' '.join(pedir)} }} }} }}")
    if dados is None:
        return (campos, None) if campos else (None, None)
    return campos, (dados.get("conversionReport") or {}).get("nodes") or []


# O que diz se a compra foi do produto ou da loja do link (a venda direta) ou de outra loja (a indireta, que paga só 30% da
# comissão extra do vendedor: Central de Ajuda do Afiliado, "Conheça o Programa de Comissão Extra").
CAMPOS_DA_ATRIBUICAO = ("itemId", "attributionType", "channelType", "displayItemStatus", "actualAmount",
                        "itemTotalCommission", "itemSellerCommission", "itemSellerCommissionRate")


async def _campos_do_tipo(nome):
    """{campo: o nome do tipo dele} de um tipo da API de afiliado, pela lista que ela mesma dá; {} sem a resposta."""
    dados = await _consultar(f'query {{ __type(name: "{nome}") {{ fields {{ name type {{ name ofType {{ name ofType '
                             "{ name ofType { name } } } } } } }")
    campos = {}
    for campo in ((dados or {}).get("__type") or {}).get("fields") or []:
        tipo = campo.get("type") or {}
        while tipo and not tipo.get("name"):        # a lista e o "não nulo" guardam o tipo de verdade por dentro
            tipo = tipo.get("ofType") or {}
        campos[str(campo.get("name"))] = str(tipo.get("name") or "")
    return campos


async def itens_das_compras(inicio, fim):
    """
    (os campos que a API tem em cada item, os itens comprados de inicio a fim, em segundos, com só os
    CAMPOS_DA_ATRIBUICAO e a etiqueta da compra em "utmContent"), para o relatório de vendas do Claude: quantas vendas
    são diretas e quantas indiretas. Itens None quando a API não responde.
    """
    da_compra = await _campos_do_tipo("ConversionReport")
    do_pedido = await _campos_do_tipo(da_compra.get("orders") or "ConversionReportOrder")
    do_item = await _campos_do_tipo(do_pedido.get("items") or "ConversionReportOrderItem")
    pedir = [c for c in CAMPOS_DA_ATRIBUICAO if not do_item or c in do_item]
    dados = await _consultar(f"query {{ conversionReport(purchaseTimeStart: {int(inicio)}, purchaseTimeEnd: {int(fim)}, "
                             f"limit: 500) {{ nodes {{ utmContent orders {{ items {{ {' '.join(pedir)} }} }} }} }} }}")
    if dados is None:
        return sorted(do_item), None
    itens = [dict(item, utmContent=compra.get("utmContent"))
             for compra in (dados.get("conversionReport") or {}).get("nodes") or []
             for pedido in compra.get("orders") or [] for item in pedido.get("items") or []]
    return sorted(do_item), itens


async def nota_e_vendidos(link):
    """
    (a nota, os vendidos) do anúncio a que o link leva, pela API de afiliado: a nota e os vendidos no post do Canal
    Afiliados e do Grupo Público (P326 2). None quando o link não leva a um produto ou a API não o acha ou não
    responde.
    """
    produto = produto_do_link(link)
    if not produto:
        return None
    loja, item = produto.rsplit("/", 2)[-2:]
    _, no = await _consultar_um_produto(loja, item, "ratingStar sales")
    if not no:
        return None
    try:
        return float(no.get("ratingStar") or 0), int(float(no.get("sales") or 0))
    except (TypeError, ValueError):
        return None


async def preco_do_anuncio(link):
    """
    O preço "a partir de" (priceMin) do anúncio a que o link leva, pela API de afiliado: o preço com o cupom do vídeo
    com valor e mínimo no post do Canal Afiliados (P338 1). None quando o link não leva a um produto ou a API não o
    acha ou não responde.
    """
    produto = produto_do_link(link)
    if not produto:
        return None
    loja, item = produto.rsplit("/", 2)[-2:]
    _, no = await _consultar_um_produto(loja, item, "priceMin")
    try:
        preco = float((no or {}).get("priceMin") or 0)
    except (TypeError, ValueError):
        return None
    return preco if preco > 0 else None


async def dados_do_produto(link):
    """
    O nome, o preço (a faixa, de priceMin a priceMax), a nota, os vendidos e o desconto do anúncio a que o link
    leva, pela API de afiliado, no formato das ofertas da busca: o Buscador da Central de Achadinhos mostra o produto do
    link que o membro colou (P375 1). O link curto vem já aberto (link_para_converter). None quando o link não
    leva a um produto ou a API não o acha ou não responde.
    """
    produto = produto_do_link(link)
    if not produto:
        return None
    loja, item = produto.rsplit("/", 2)[-2:]
    _, no = await _consultar_um_produto(loja, item, "productName priceMin priceMax ratingStar sales priceDiscountRate")
    return no or None


# O começo do motivo quando a API não chegou a julgar a chave.
SEM_FALAR, RESPOSTA_ESTRANHA = "Não consegui falar com a Shopee", "Resposta inesperada"


async def testar_chaves_afiliado(link_teste, app_id, app_secret):
    """
    Testa um par App ID + Secret convertendo `link_teste` e devolve (ok, motivo).

    Separada de converter_link_shopee porque aquela esconde a falha devolvendo
    o link original; aqui o motivo da recusa chega a quem chamou (cadastro de
    parceiro).
    """
    if not app_id or not app_secret:
        return False, "Chaves ausentes."

    endpoint = "https://open-api.affiliate.shopee.com.br/graphql"
    payload = {
        "query": "mutation generateShortLink($originUrl: String!, $subIds: [String!]) { generateShortLink(input: {originUrl: $originUrl, subIds: $subIds}) { shortLink } }",
        # subId só com letras e números; com underscore a Shopee recusa (11001).
        "variables": {"originUrl": link_teste, "subIds": [limpar_sub_id("teste cadastro")]}
    }
    headers, payload_json = gerar_headers_e_payload(payload, app_id, app_secret)

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(endpoint, headers=headers, data=payload_json) as response:
                dados = await response.json()

                if response.status == 200 and dados.get("data", {}).get("generateShortLink"):
                    return True, "OK"

                erros = dados.get("errors") or []
                if erros:
                    motivo = erros[0].get("message", "Erro sem descrição.")
                    logger.error(f"❌ [API Shopee] Teste de chaves recusado: {motivo}")
                    return False, motivo

                logger.error(f"❌ [API Shopee] Resposta inesperada no teste: {dados}")
                return False, f"{RESPOSTA_ESTRANHA} (HTTP {response.status})."
    except Exception as e:
        logger.error(f"❌ [API Shopee] Erro de rede no teste de chaves: {e}")
        return False, f"{SEM_FALAR}: {e}"

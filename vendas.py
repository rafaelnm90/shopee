"""
O que vende: a comissão de afiliado separada por canal (a etiqueta, subId, que cada robô
põe nos links) e por produto. Pedido do Rafael (P13): DECISOES.md, Financeiro.

O bot_mestre puxa o relatório de vendas da API de afiliado de hora em hora (consulta de
conversoes) e guarda em cada pedido a etiqueta e os produtos (etiqueta_do_utm e
itens_do_pedido); toda segunda o relatório semanal (texto_semanal) chega no privado do
Rafael. Nomes de produto e valores ficam só no banco e no privado, nunca no log.

Para o Claude (P13 e P135), o relatório privado (relatorio_privado, com a comparação da
tendência dos vídeos da fonte e a dos vídeos com o produto em uso e parado, da P374 1) sai só
cifrado com a chave do registro_privado: "python3 vendas.py cifrado" no servidor, que o workflow
vendas.yml grava no ramo vendas-cifradas.
"""
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timedelta

from etiquetas_dos_links import FOTO, VIDEO, grupo_e_tipo

# Os campos do relatório de vendas. A etiqueta (utmContent) e os produtos são o que diz
# de onde veio cada venda; sem eles (completa=False), o relatório de antes.
_CAMPOS_DO_PEDIDO = "orderId orderStatus"
_CAMPOS_COMPLETOS = ("orderId orderStatus items { itemId itemName itemPrice qty itemTotalCommission "
                     "channelType }")


def consulta_de_conversoes(completa=True):
    """A consulta GraphQL do relatório de conversões."""
    pedido = _CAMPOS_COMPLETOS if completa else _CAMPOS_DO_PEDIDO
    utm = "utmContent" if completa else ""
    return ("query getConversionReport($purchaseTimeStart: Int64!, $purchaseTimeEnd: Int64!, $limit: Int!) {"
            " conversionReport(purchaseTimeStart: $purchaseTimeStart, purchaseTimeEnd: $purchaseTimeEnd, "
            "limit: $limit) { nodes { purchaseTime shopeeCommissionCapped sellerCommission totalCommission "
            f"{utm} orders {{ {pedido} }} }} }} }}")


# O nome de cada lugar no relatório (canal): o grupo e, no que não é um post de vídeo ou de foto, o tipo.
NOMES_DOS_CANAIS = {
    "viral": "Viral (Espião)",
    "autorais": "Autorais",
    "espelhador": "Espelhador de canais",
    "achadinhos": "Achadinhos (garimpo de ofertas)",
    "achadinhos-busca": "Buscador da Central de Achadinhos",
    "achadinhos-aviso": "Aviso de preço do Buscador (Me avise se baixar)",
    "shopeevideo": "Shopee Vídeo (link aberto no celular do robô)",
    "canalafiliados": "Canal Afiliados",
    "grupoamigos": "Grupo dos Amigos (links abertos pelos amigos)",
    "instagram-carrossel": "Carrosséis do Instagram",
    "tiktok-carrossel": "Carrosséis do TikTok",
    "grupopublico": "Grupo Público (vídeos dos Autorais)",
    "canalafiliados-cupons": "Isca de cupons do Canal Afiliados",
    "viral-cupons": "Isca de cupons do Viral",
    "grupopublico-cupons": "Isca de cupons do Grupo Público",
    "achadinhos-cupons": "Avisos das datas duplas na Central de Achadinhos",
    "whatsapp-cupons": "Cupons no WhatsApp do Rafael (véspera das datas duplas)",
    "canalafiliados-chance": "Segunda chance no Canal Afiliados (o produto do pedido não pago, no post da isca)",
    "viral-chance": "Segunda chance no Viral (o produto do pedido não pago, no post da isca)",
    "grupopublico-chance": "Segunda chance no Grupo Público (o produto do pedido não pago, no post da isca)",
    "geral": "Links de antes das etiquetas",
    "": "Sem etiqueta (Shopee Vídeo e compras fora dos links dos robôs)",
}
# A segunda chance (etiquetas_dos_links.CHANCE): o produto do pedido de ontem que ficou sem pagar volta no post da
# isca de cupons do canal de onde veio o clique (P357 2 e P358 1). A API não diz por que o pedido foi cancelado: o
# Pix ou o boleto vencido vira cancelado, e conta também. Decisão do Rafael: DECISOES.md, Canal principal.
SEM_PAGAR = ("UNPAID", "CANCEL")
PAGOS = ("PENDING", "COMPLETED")
# Pedido cancelado não conta na comissão.
CANCELADOS = ("CANCEL", "INVALID", "UNPAID")
PRODUTOS_NO_RELATORIO = 5


def etiqueta_do_utm(utm):
    """
    A etiqueta da venda: os subIds que vieram no utmContent ("achadinhos-casa----"),
    sem os vazios, juntos por "-". "" quando a venda não veio de um link com etiqueta.
    """
    return "-".join(parte for parte in str(utm or "").split("-") if parte.strip())


def canal(etiqueta):
    """
    O lugar da venda no relatório (NOMES_DOS_CANAIS): o grupo do link, com o tipo do post quando ele não é um vídeo nem uma
    foto ("viral", "viral-cupons", "achadinhos-busca"), para cada isca de cupons vir à parte (P334 1).
    """
    grupo, tipo = grupo_e_tipo(etiqueta)
    return grupo if tipo in ("", VIDEO, FOTO) else f"{grupo}-{tipo}"


def lugar_do_pedido(etiqueta):
    """O grupo de onde veio o clique do pedido: o do link do canal, o da isca dele ou o da própria segunda chance."""
    return grupo_e_tipo(etiqueta)[0]


def produto_de_segunda_chance(pedidos, ontem, lugar):
    """
    {"id", "nome"} do produto de um pedido de ontem (a data "AAAA-MM-DD") que ficou sem pagar (sem pagar ainda ou
    cancelado) e veio do lugar ("canalafiliados", "viral" ou "grupopublico"): o de maior comissão e, no empate, o
    da compra mais tarde. Fica de fora o produto que a pessoa comprou e pagou depois, ontem ou hoje, por qualquer
    link. None sem nenhum. A segunda chance (P357 2 e P358 1).
    """
    pagos = {str(item.get("id")) for p in pedidos.values()
             if (p.get("data") or "") >= ontem and str(p.get("status") or "").upper() in PAGOS
             for item in p.get("itens") or []}
    escolhido, melhor = None, None
    for p in pedidos.values():
        status = str(p.get("status") or "").upper()
        if p.get("data") != ontem or not any(s in status for s in SEM_PAGAR):
            continue
        if "etiqueta" not in p or lugar_do_pedido(p["etiqueta"]) != lugar:
            continue
        for item in p.get("itens") or []:
            ident, nome = str(item.get("id") or ""), str(item.get("nome") or "").strip()
            if not ident.isdigit() or not nome or ident in pagos:
                continue
            chave = (float(item.get("comissao") or 0), p.get("hora") or "")
            if melhor is None or chave > melhor:
                escolhido, melhor = {"id": ident, "nome": nome}, chave
    return escolhido


def itens_do_pedido(pedido):
    """
    Os produtos de um pedido do relatório: nome, id, quantidade e comissão de cada um, e o preço de uma unidade
    ("preco"), quando a API o manda, para as vendas por faixa de preço (a compra por impulso, curso 7).
    """
    itens = []
    for item in pedido.get("items") or []:
        try:
            comissao = float(item.get("itemTotalCommission") or 0)
        except (TypeError, ValueError):
            comissao = 0.0
        novo = {"id": str(item.get("itemId") or ""), "nome": str(item.get("itemName") or "")[:120],
                "qtd": int(item.get("qty") or 1), "comissao": round(comissao, 2),
                "tipo": str(item.get("channelType") or "")}
        try:
            preco = float(item.get("itemPrice") or 0)
        except (TypeError, ValueError):
            preco = 0.0
        if preco > 0:
            novo["preco"] = round(preco, 2)
        itens.append(novo)
    return itens


# As faixas do preço de uma unidade, para ver se o produto barato, o da compra por impulso, vende mais (a 7 da I89 e
# o curso 7): o limite de cima de cada faixa, em reais; a última não tem limite.
FAIXAS_DE_PRECO = (20, 50, 100, 200)
SEM_O_PRECO = "sem o preço"


def faixa_de_preco(preco):
    """A faixa do preço de uma unidade (FAIXAS_DE_PRECO), em palavras; SEM_O_PRECO sem ele."""
    if not preco:
        return SEM_O_PRECO
    anterior = 0
    for limite in FAIXAS_DE_PRECO:
        if preco <= limite:
            return f"até R$ {limite}" if not anterior else f"de R$ {anterior} a {limite}"
        anterior = limite
    return f"acima de R$ {FAIXAS_DE_PRECO[-1]}"


def _linhas_por_faixa_de_preco(validos):
    """
    As vendas por faixa do preço de uma unidade (FAIXAS_DE_PRECO): as unidades, a comissão, a parte da comissão e a
    comissão por unidade de cada faixa, na ordem das faixas, e os produtos de antes do preço guardado à parte.
    """
    faixas = {}
    for p in validos.values():
        for item in p.get("itens") or []:
            conta = faixas.setdefault(faixa_de_preco(item.get("preco")), {"qtd": 0, "comissao": 0.0})
            conta["qtd"] += int(item.get("qtd") or 1)
            conta["comissao"] += float(item.get("comissao") or 0)
    total = sum(c["comissao"] for c in faixas.values())
    ordem = [faixa_de_preco(limite) for limite in FAIXAS_DE_PRECO] + [faixa_de_preco(FAIXAS_DE_PRECO[-1] + 1),
                                                                       SEM_O_PRECO]
    return ["", "## Por faixa do preço de uma unidade (a compra por impulso)", ""] + _tabela(
        ("faixa", "unidades", "comissão", "parte da comissão", "comissão por unidade"),
        [(faixa, faixas[faixa]["qtd"], _reais(faixas[faixa]["comissao"]),
          f"{faixas[faixa]['comissao'] * 100 / total:.0f}%" if total else "-",
          _reais(faixas[faixa]["comissao"] / faixas[faixa]["qtd"]) if faixas[faixa]["qtd"] else "-")
         for faixa in ordem if faixa in faixas])


# O histórico das faixas de preço, semana a semana, a partir da resposta do Rafael à P405 (14/12/2026): a escolha do
# robô segue como está, e as vendas de cada faixa são acompanhadas daqui para frente, para o peso de uma faixa vir só
# quando os números mostrarem que ela vende mais. Escolha do Rafael (P405 1): DECISOES.md, Shopee Vídeo.
INICIO_DAS_FAIXAS_POR_SEMANA = "2026-12-14"


def _linhas_das_faixas_por_semana(validos):
    """
    As vendas de cada faixa do preço de uma unidade, semana a semana (de segunda), desde INICIO_DAS_FAIXAS_POR_SEMANA:
    as unidades, a comissão, quantos produtos diferentes e a comissão sem o produto que mais rendeu na faixa naquela
    semana, para separar a faixa que vende por vários produtos da que vende por um só que viralizou.
    """
    semanas = {}
    for p in validos.values():
        data = p.get("data") or ""
        if data < INICIO_DAS_FAIXAS_POR_SEMANA:
            continue
        semana = _semana_de(data)
        for item in p.get("itens") or []:
            faixa = faixa_de_preco(item.get("preco"))
            conta = semanas.setdefault(semana, {}).setdefault(faixa, {"qtd": 0, "comissao": 0.0, "produtos": {}})
            valor = float(item.get("comissao") or 0)
            conta["qtd"] += int(item.get("qtd") or 1)
            conta["comissao"] += valor
            produto = str(item.get("id") or item.get("nome") or "?")
            conta["produtos"][produto] = conta["produtos"].get(produto, 0.0) + valor
    ordem = [faixa_de_preco(limite) for limite in FAIXAS_DE_PRECO] + [faixa_de_preco(FAIXAS_DE_PRECO[-1] + 1),
                                                                       SEM_O_PRECO]
    linhas = []
    for semana in sorted(semanas):
        for faixa in ordem:
            conta = semanas[semana].get(faixa)
            if not conta:
                continue
            sem_o_maior = conta["comissao"] - max(conta["produtos"].values(), default=0.0)
            linhas.append((f"{semana[8:10]}/{semana[5:7]}", faixa, conta["qtd"], _reais(conta["comissao"]),
                           len(conta["produtos"]), _reais(sem_o_maior)))
    return (["", f"## Por faixa do preço, semana a semana, desde {INICIO_DAS_FAIXAS_POR_SEMANA[8:10]}/"
             f"{INICIO_DAS_FAIXAS_POR_SEMANA[5:7]} (P405 1)", ""]
            + _tabela(("semana", "faixa", "unidades", "comissão", "produtos", "comissão sem o que mais rendeu"),
                      linhas))


def _vale(pedido):
    return not any(c in str(pedido.get("status") or "").upper() for c in CANCELADOS)


# A API de afiliado devolve só os pedidos dos últimos 3 meses: o preço que falta num pedido mais antigo não volta.
DIAS_DA_API = 90


def falta_o_preco(pedido, agora):
    """
    O pedido que vale, de menos de DIAS_DA_API dias, com algum produto sem o preço de uma unidade (o pedido guardado
    antes de o relatório pedir o preço): a varredura da madrugada do bot_mestre o busca de novo, para as faixas da
    compra por impulso contarem todas as semanas do relatório, e não só as que vieram depois.
    """
    itens = pedido.get("itens") or []
    if not itens or not _vale(pedido):
        return False
    try:
        dias = (agora.date() - datetime.strptime(str(pedido.get("data")), "%Y-%m-%d").date()).days
    except ValueError:
        return False
    return dias < DIAS_DA_API and any(not item.get("preco") for item in itens)


def resumo(pedidos, desde, ate=None):
    """
    Os pedidos de desde a ate (datas "AAAA-MM-DD"), sem os cancelados: por canal
    ({canal: {"pedidos", "comissao", "confirmada"}}) e os produtos que mais renderam
    [(nome, pedidos, comissao)]. Pedido de antes das etiquetas (sem o campo) fica fora
    dos canais e é contado à parte em "sem_dados".
    """
    canais, produtos, sem_dados = {}, {}, 0
    for p in pedidos.values():
        data = p.get("data") or ""
        if data < desde or (ate and data > ate) or not _vale(p):
            continue
        if "etiqueta" not in p:
            sem_dados += 1
            continue
        c = canais.setdefault(canal(p["etiqueta"]), {"pedidos": 0, "comissao": 0.0, "confirmada": 0.0})
        valor = float(p.get("comissao_total") or 0)
        c["pedidos"] += 1
        c["comissao"] += valor
        if str(p.get("status") or "").upper() == "COMPLETED":
            c["confirmada"] += valor
        for item in p.get("itens") or []:
            nome = item.get("nome") or item.get("id") or "?"
            atual = produtos.setdefault(nome, [0, 0.0])
            atual[0] += 1
            atual[1] += float(item.get("comissao") or 0)
    ranking = sorted(((nome, n, v) for nome, (n, v) in produtos.items()), key=lambda x: (-x[2], -x[1], x[0]))
    return {"canais": canais, "produtos": ranking, "sem_dados": sem_dados}


def vendas_dos_produtos_a_mais(pedidos, postados, desde, ate=None):
    """
    A medição dos produtos a mais da Shopee Vídeo (P73): dos vídeos de link de produto que o
    robô postou (postados: [(dia do post AAAA-MM-DD, [{item, a_mais}])], o itens_postados do
    robo_shopee_video), as vendas de desde a ate do produto do vídeo e dos produtos a mais
    (o mesmo item de outras lojas, P59), cada produto contado só a partir do dia do post dele.
    Sem os cancelados. {"do_video": [vendas, comissão], "a_mais": [vendas, comissão]}.
    Escolha do Rafael (29/10, P73): DECISOES.md, Shopee Vídeo.
    """
    # O item que entrou em mais de um post vale do primeiro post em diante, com o papel dele ali.
    inicio = {}
    for dia, itens in postados:
        for item in itens or []:
            numero = str(item.get("item") or "")
            if numero and (numero not in inicio or dia < inicio[numero][0]):
                inicio[numero] = (dia, bool(item.get("a_mais")))
    contas = {"do_video": [0, 0.0], "a_mais": [0, 0.0]}
    for p in pedidos.values():
        data = p.get("data") or ""
        if data < desde or (ate and data > ate) or not _vale(p):
            continue
        for item in p.get("itens") or []:
            achado = inicio.get(str(item.get("id") or ""))
            if achado and data >= achado[0]:
                conta = contas["a_mais" if achado[1] else "do_video"]
                conta[0] += int(item.get("qtd") or 1)
                conta[1] += float(item.get("comissao") or 0)
    return contas


# A origem das vendas feitas pelos vídeos da Shopee Vídeo do Rafael, no tipo de canal que a Shopee informa em cada
# produto (channelType); a dos links das redes é outra ("Social Medias"). A escolha dos fixados do Perfil conta só
# estas (P317 1).
ORIGEM_DO_VIDEO = "Shopee Video"
# O lugar desses pedidos na conta por grupo: o produto do vídeo é anexado dentro do app, sem link e sem etiqueta.
PELO_VIDEO = "shopeevideo"


def por_grupo(pedidos, desde, ate=None):
    """
    {grupo: {"pedidos", "comissao", "tipos": {o que era o post: pedidos}}} dos pedidos de desde a ate, sem os cancelados: os da Shopee
    Vídeo em PELO_VIDEO, e os outros no grupo da etiqueta do link (etiquetas_dos_links), "" sem ela. É a conta da tela Vendas por Grupo 🧭
    (painel_vendas), pedido do Rafael (30/12/2026): DECISOES.md, Financeiro.
    """
    contas = {}
    for pedido in pedidos.values():
        data = pedido.get("data") or ""
        if data < desde or (ate and data > ate) or not _vale(pedido):
            continue
        grupo, tipo = grupo_e_tipo(pedido.get("etiqueta"))
        if not grupo and any(item.get("tipo") == ORIGEM_DO_VIDEO for item in pedido.get("itens") or []):
            grupo = PELO_VIDEO
        conta = contas.setdefault(grupo, {"pedidos": 0, "comissao": 0.0, "tipos": {}})
        conta["pedidos"] += 1
        conta["comissao"] += float(pedido.get("comissao_total") or 0)
        conta["tipos"][tipo] = conta["tipos"].get(tipo, 0) + 1
    return contas


def vendidos_pelos_videos(pedidos, desde, ate=None):
    """
    {itemId: unidades} vendidas pelos vídeos da Shopee Vídeo do Rafael (a origem ORIGEM_DO_VIDEO) nos pedidos de
    desde a ate (datas "AAAA-MM-DD"), sem os cancelados e os sem pagamento: a escolha dos fixados do Perfil pelas
    vendas (P317 1). Só números.
    """
    vendidos = {}
    for p in pedidos.values():
        data = p.get("data") or ""
        if data < desde or (ate and data > ate) or not _vale(p):
            continue
        for item in p.get("itens") or []:
            numero = str(item.get("id") or "")
            if numero and item.get("tipo") == ORIGEM_DO_VIDEO:
                vendidos[numero] = vendidos.get(numero, 0) + int(item.get("qtd") or 1)
    return vendidos


def _palavras_do_nome(nome):
    """As palavras do nome de um produto, sem acento, maiúscula, emoji nem pontuação, na ordem dele."""
    sem_acento = unicodedata.normalize("NFKD", str(nome or "")).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", sem_acento)


# O nome no cartão do vídeo pode vir cortado, e o do relatório é guardado com até 120 letras.
LETRAS_DO_NOME_CORTADO, PALAVRAS_EM_COMUM, MINIMO_DE_PALAVRAS = 18, 0.8, 4


def item_pelo_nome(pedidos, nome, desde):
    """
    O número (itemId) do produto que os vídeos do Rafael venderam desde `desde` com esse nome, o do cartão embaixo do vídeo; "" sem
    nenhum. O nome cortado vale pelo começo, e o escrito um pouco diferente, com quase todas as palavras em comum; entre dois, o que
    mais vendeu.
    """
    procurado = _palavras_do_nome(nome)
    junto = "".join(procurado)
    if not junto:
        return ""
    vendidos = vendidos_pelos_videos(pedidos, desde)
    nomes = {}
    for pedido in pedidos.values():
        for item in pedido.get("itens") or []:
            if str(item.get("id") or "") in vendidos and item.get("nome"):
                nomes.setdefault(str(item["id"]), set()).add(str(item["nome"]))
    achados = []
    for ident, dele in nomes.items():
        for outro in map(_palavras_do_nome, dele):
            letras = "".join(outro)
            if letras == junto:
                achados.append((3, vendidos[ident], ident))
            elif min(len(letras), len(junto)) >= LETRAS_DO_NOME_CORTADO and (letras.startswith(junto) or junto.startswith(letras)):
                achados.append((2, vendidos[ident], ident))
            elif min(len(set(outro)), len(set(procurado))) >= MINIMO_DE_PALAVRAS and (
                    len(set(outro) & set(procurado)) >= PALAVRAS_EM_COMUM * max(len(set(outro)), len(set(procurado)))):
                achados.append((1, vendidos[ident], ident))
    return max(achados, default=(0, 0, ""))[2]


def _semana_de(data):
    """A segunda-feira da semana de um dia "AAAA-MM-DD", no mesmo formato."""
    dia = datetime.strptime(data[:10], "%Y-%m-%d")
    return (dia - timedelta(days=dia.weekday())).strftime("%Y-%m-%d")


def _reais(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def texto_semanal(pedidos, agora, postados=()):
    """
    O relatório da semana (os 7 dias antes de hoje) no privado do Rafael, em HTML. postados:
    os produtos dos vídeos do robô da Shopee Vídeo (vendas_dos_produtos_a_mais).
    """
    import html
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    desde = (agora - timedelta(days=7)).strftime("%Y-%m-%d")
    r = resumo(pedidos, desde, ate)
    a_mais = _linhas_dos_produtos_a_mais(pedidos, postados, desde, ate)
    titulo = (f"💰 <b>Vendas da semana por canal</b> ({datetime.strptime(desde, '%Y-%m-%d'):%d/%m} a "
              f"{datetime.strptime(ate, '%Y-%m-%d'):%d/%m})")
    if not r["canais"]:
        aviso = ("Ainda sem vendas com etiqueta nesta semana: as etiquetas começaram em 24/10, e os pedidos "
                 "aparecem aqui conforme a Shopee manda o relatório.")
        return f"{titulo}\n\n{aviso}" + "".join(f"\n{linha}" for linha in a_mais)
    linhas = [titulo, ""]
    total = sum(c["comissao"] for c in r["canais"].values())
    for nome, c in sorted(r["canais"].items(), key=lambda x: -x[1]["comissao"]):
        parte = f" ({c['comissao'] * 100 / total:.0f}%)" if total else ""
        linhas.append(f"• <b>{html.escape(NOMES_DOS_CANAIS.get(nome, nome))}</b>: {c['pedidos']} pedido(s), "
                      f"{_reais(c['comissao'])}{parte}; confirmada {_reais(c['confirmada'])}")
    linhas += ["", f"Total: <b>{_reais(total)}</b>"]
    if r["produtos"]:
        linhas += ["", "🏆 <b>Produtos que mais renderam</b>"]
        for nome, n, valor in r["produtos"][:PRODUTOS_NO_RELATORIO]:
            linhas.append(f"• {html.escape(nome[:70])}: {n} pedido(s), {_reais(valor)}")
    linhas += a_mais
    if r["sem_dados"]:
        linhas += ["", f"(+{r['sem_dados']} pedido(s) de antes das etiquetas, fora da conta por canal.)"]
    return "\n".join(linhas)


def _linhas_dos_produtos_a_mais(pedidos, postados, desde, ate):
    """As linhas da medição dos produtos a mais no relatório da semana; nenhuma sem vídeo com eles."""
    if not any(item.get("a_mais") for _dia, itens in postados for item in itens or []):
        return []
    contas = vendas_dos_produtos_a_mais(pedidos, postados, desde, ate)
    (n_video, v_video), (n_mais, v_mais) = contas["do_video"], contas["a_mais"]
    return ["", "🛍️ <b>Produtos a mais da Shopee Vídeo</b> (o mesmo item de outras lojas, nos vídeos do robô)",
            f"• Dos produtos a mais: {n_mais} venda(s), {_reais(v_mais)}",
            f"• Do produto do vídeo: {n_video} venda(s), {_reais(v_video)}"]


# O relatório privado (P13): os produtos que mais renderam e os dias da semana.
PRODUTOS_NO_RELATORIO_PRIVADO = 25
# A origem de cada produto vendido, pelo tipo de canal que a Shopee informa (channelType: a Shopee Vídeo,
# os links das redes, a live): diz se o que vende vem dos vídeos e de quais produtos (P223). Os pedidos
# guardados antes de o bot ler o campo ficam como não informada.
PRODUTOS_POR_ORIGEM = 5
# Os produtos da semana de ontem e da anterior no relatório privado (o novo vendendo e o que parou, P195).
PRODUTOS_DAS_DUAS_SEMANAS = 30
SEM_ORIGEM = "(não informada)"
DIAS_DA_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def _celula(texto):
    return ("" if texto is None else str(texto)).replace("|", "/").replace("\n", " ")


def _tabela(cabecalho, linhas):
    """Uma tabela em Markdown; sem linhas, só o aviso."""
    if not linhas:
        return ["(nenhum)"]
    return (["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
            + ["| " + " | ".join(_celula(c) for c in linha) + " |" for linha in linhas])


def _somar(grupos, chave, pedido):
    conta = grupos.setdefault(chave, {"pedidos": 0, "comissao": 0.0})
    conta["pedidos"] += 1
    conta["comissao"] += float(pedido.get("comissao_total") or 0)


def _ordenados(grupos):
    return sorted(grupos.items(), key=lambda x: (-x[1]["comissao"], -x[1]["pedidos"], str(x[0])))


def relatorio_privado(pedidos, agora):
    """
    As vendas para o Claude propor o que cada robô prioriza (P13), em Markdown: dos pedidos com
    etiqueta até ontem, sem os cancelados (contados à parte), a comissão por canal, por etiqueta,
    por semana, por dia da semana, por hora da compra (só os pedidos com a hora guardada) e por
    dia, os produtos que mais renderam, com os canais de cada um, e os da semana de ontem e da
    anterior, com o que começou a vender e o que parou. Tem nomes e valores: só sai cifrado
    (cifrado()).
    """
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    com_etiqueta = {sn: p for sn, p in pedidos.items() if "etiqueta" in p and (p.get("data") or "") <= ate}
    validos = {sn: p for sn, p in com_etiqueta.items() if _vale(p)}
    linhas = ["# Vendas por canal (P13)", "",
              f"Montado em {agora:%d/%m/%Y %H:%M}, com os pedidos que têm a etiqueta do link até {ate[8:10]}/{ate[5:7]} "
              f"(sem os de hoje). Pedidos de antes das etiquetas, fora da conta: "
              f"{sum(1 for p in pedidos.values() if 'etiqueta' not in p)}."]
    if not com_etiqueta:
        return "\n".join(linhas + ["", "Nenhum pedido com etiqueta ainda."]) + "\n"
    dias = sorted(p["data"] for p in com_etiqueta.values())
    total = sum(float(p.get("comissao_total") or 0) for p in validos.values())
    confirmada = sum(float(p.get("comissao_total") or 0) for p in validos.values()
                     if str(p.get("status") or "").upper() == "COMPLETED")
    cancelados = len(com_etiqueta) - len(validos)
    linhas += [f"De {dias[0][8:10]}/{dias[0][5:7]} a {dias[-1][8:10]}/{dias[-1][5:7]}: {len(validos)} pedido(s) "
               f"valendo, {_reais(total)} de comissão ({_reais(confirmada)} confirmada); {cancelados} cancelado(s) "
               "ou sem pagamento.", ""]

    canais, etiquetas, semanas, dias_da_semana, horas, por_dia = {}, {}, {}, {}, {}, {}
    cancelados_por_canal, confirmada_por_canal, canais_da_semana = {}, {}, {}
    for p in com_etiqueta.values():
        nome = canal(p["etiqueta"])
        if not _vale(p):
            cancelados_por_canal[nome] = cancelados_por_canal.get(nome, 0) + 1
            por_dia.setdefault(p["data"], {"pedidos": 0, "comissao": 0.0, "cancelados": 0})["cancelados"] += 1
            continue
        data = datetime.strptime(p["data"], "%Y-%m-%d")
        valor = float(p.get("comissao_total") or 0)
        _somar(canais, nome, p)
        _somar(etiquetas, p["etiqueta"] or "(sem etiqueta)", p)
        semana = _semana_de(p["data"])
        _somar(semanas, semana, p)
        canais_da_semana.setdefault(semana, {}).setdefault(nome, 0.0)
        canais_da_semana[semana][nome] += valor
        _somar(dias_da_semana, data.weekday(), p)
        if p.get("hora"):
            _somar(horas, int(str(p["hora"])[:2]), p)
        dia = por_dia.setdefault(p["data"], {"pedidos": 0, "comissao": 0.0, "cancelados": 0})
        dia["pedidos"] += 1
        dia["comissao"] += valor
        if str(p.get("status") or "").upper() == "COMPLETED":
            confirmada_por_canal[nome] = confirmada_por_canal.get(nome, 0.0) + valor

    linhas += ["## Por canal (a 1ª etiqueta)", ""] + _tabela(
        ("canal", "pedidos", "comissão", "% da comissão", "confirmada", "cancelados"),
        [(NOMES_DOS_CANAIS.get(nome, nome), c["pedidos"], _reais(c["comissao"]),
          f"{c['comissao'] * 100 / total:.0f}%" if total else "-", _reais(confirmada_por_canal.get(nome, 0.0)),
          cancelados_por_canal.get(nome, 0)) for nome, c in _ordenados(canais)]
        + [(NOMES_DOS_CANAIS.get(nome, nome), 0, _reais(0), "0%", _reais(0), n)
           for nome, n in sorted(cancelados_por_canal.items()) if nome not in canais])
    origens = {}
    for p in validos.values():
        for item in p.get("itens") or []:
            conta = origens.setdefault(item.get("tipo") or SEM_ORIGEM, {"qtd": 0, "comissao": 0.0, "produtos": {}})
            valor = float(item.get("comissao") or 0)
            conta["qtd"] += int(item.get("qtd") or 1)
            conta["comissao"] += valor
            nome = (item.get("nome") or item.get("id") or "?")[:60]
            conta["produtos"][nome] = conta["produtos"].get(nome, 0.0) + valor
    linhas += ["", "## Por origem da venda (o tipo de canal que a Shopee informa em cada produto)", ""] + _tabela(
        ("origem", "unidades", "comissão", f"os {PRODUTOS_POR_ORIGEM} que mais renderam"),
        [(tipo, c["qtd"], _reais(c["comissao"]),
          "; ".join(f"{nome} {_reais(valor)}" for nome, valor in
                    sorted(c["produtos"].items(), key=lambda x: (-x[1], x[0]))[:PRODUTOS_POR_ORIGEM]))
         for tipo, c in sorted(origens.items(), key=lambda x: (-x[1]["comissao"], x[0]))])
    linhas += _linhas_por_faixa_de_preco(validos)
    linhas += _linhas_das_faixas_por_semana(validos)
    linhas += ["", "## Por etiqueta completa", ""] + _tabela(
        ("etiqueta", "pedidos", "comissão"), [(nome, c["pedidos"], _reais(c["comissao"]))
                                               for nome, c in _ordenados(etiquetas)])
    linhas += ["", "## Por semana (de segunda)", ""] + _tabela(
        ("semana", "pedidos", "comissão", "por canal"),
        [(f"{semana[8:10]}/{semana[5:7]}", c["pedidos"], _reais(c["comissao"]),
          ", ".join(f"{NOMES_DOS_CANAIS.get(nome, nome)} {_reais(valor)}" for nome, valor in
                    sorted(canais_da_semana[semana].items(), key=lambda x: -x[1])))
         for semana, c in sorted(semanas.items())])
    linhas += ["", "## Por dia da semana (do pedido)", ""] + _tabela(
        ("dia", "pedidos", "comissão"),
        [(DIAS_DA_SEMANA[d], dias_da_semana[d]["pedidos"], _reais(dias_da_semana[d]["comissao"]))
         for d in sorted(dias_da_semana)])
    com_hora = sum(c["pedidos"] for c in horas.values())
    linhas += ["", f"## Por hora da compra ({com_hora} de {len(validos)} pedido(s) com a hora guardada)", ""]
    linhas += _tabela(("hora", "pedidos", "comissão"),
                      [(f"{h:02d}h", horas[h]["pedidos"], _reais(horas[h]["comissao"])) for h in sorted(horas)])

    produtos = {}
    for p in validos.values():
        for item in p.get("itens") or []:
            nome = (item.get("nome") or item.get("id") or "?")[:80]
            conta = produtos.setdefault(nome, {"pedidos": 0, "qtd": 0, "comissao": 0.0, "canais": set()})
            conta["pedidos"] += 1
            conta["qtd"] += int(item.get("qtd") or 1)
            conta["comissao"] += float(item.get("comissao") or 0)
            conta["canais"].add(NOMES_DOS_CANAIS.get(canal(p["etiqueta"]), canal(p["etiqueta"])))
    mais = sorted(produtos.items(), key=lambda x: (-x[1]["comissao"], -x[1]["pedidos"], x[0]))
    linhas += ["", f"## Produtos que mais renderam ({min(len(mais), PRODUTOS_NO_RELATORIO_PRIVADO)} de {len(mais)})",
               ""] + _tabela(("produto", "pedidos", "unidades", "comissão", "canais"),
                             [(nome, c["pedidos"], c["qtd"], _reais(c["comissao"]), ", ".join(sorted(c["canais"])))
                              for nome, c in mais[:PRODUTOS_NO_RELATORIO_PRIVADO]])
    linhas += _linhas_das_duas_semanas(validos, ate)
    linhas += ["", "## Por dia", ""] + _tabela(
        ("dia", "pedidos", "comissão", "cancelados"),
        [(f"{dia[8:10]}/{dia[5:7]}", c["pedidos"], _reais(c["comissao"]), c["cancelados"])
         for dia, c in sorted(por_dia.items())])
    return "\n".join(linhas) + "\n"


def _linhas_das_duas_semanas(validos, ate):
    """
    Os produtos da semana de ontem (de segunda) e da anterior, para a análise de segunda dizer o
    que começou a vender e o que parou, que o total por produto não separa (P195): cada produto com
    os pedidos e a comissão de cada semana e a situação (novo: a 1ª venda dele é da última semana;
    voltou: vendeu antes, mas não na anterior; continua; parou: vendeu na anterior e não na última).
    """
    dia = datetime.strptime(ate, "%Y-%m-%d")
    ultima = (dia - timedelta(days=dia.weekday())).strftime("%Y-%m-%d")
    anterior = (dia - timedelta(days=dia.weekday() + 7)).strftime("%Y-%m-%d")
    produtos = {}
    for p in validos.values():
        data = p.get("data") or ""
        semana = "ultima" if data >= ultima else "anterior" if data >= anterior else "antes"
        for item in p.get("itens") or []:
            nome = (item.get("nome") or item.get("id") or "?")[:80]
            conta = produtos.setdefault(nome, {"antes": False, "origem": set()})
            conta["origem"].add(item.get("tipo") or SEM_ORIGEM)
            if semana == "antes":
                conta["antes"] = True
                continue
            soma = conta.setdefault(semana, {"pedidos": 0, "comissao": 0.0})
            soma["pedidos"] += 1
            soma["comissao"] += float(item.get("comissao") or 0)

    def situacao(conta):
        if "ultima" not in conta:
            return "parou"
        if "anterior" in conta:
            return "continua"
        return "voltou" if conta["antes"] else "novo"

    def celula(soma):
        return f"{soma['pedidos']} pedido(s), {_reais(soma['comissao'])}" if soma else "-"

    nas_duas = {nome: c for nome, c in produtos.items() if "ultima" in c or "anterior" in c}
    ordem = sorted(nas_duas.items(), key=lambda x: (-x[1].get("ultima", {}).get("comissao", 0.0),
                                                    -x[1].get("anterior", {}).get("comissao", 0.0), x[0]))
    na_ultima = [c for c in nas_duas.values() if "ultima" in c]
    novos = [c for c in na_ultima if situacao(c) == "novo"]
    pararam = [c for c in nas_duas.values() if situacao(c) == "parou"]
    fim = f"{ate[8:10]}/{ate[5:7]}"
    return ["", f"## Produtos da semana de {ultima[8:10]}/{ultima[5:7]} (até {fim}) e da anterior "
                f"({min(len(ordem), PRODUTOS_DAS_DUAS_SEMANAS)} de {len(ordem)})", "",
            f"Na última: {len(na_ultima)} produto(s) com venda, {len(novos)} novo(s) "
            f"({_reais(sum(c['ultima']['comissao'] for c in novos))}). Da anterior, {len(pararam)} pararam "
            f"({_reais(sum(c['anterior']['comissao'] for c in pararam))} nela).", ""] + _tabela(
        ("produto", "origem", f"semana de {anterior[8:10]}/{anterior[5:7]}", f"semana de {ultima[8:10]}/{ultima[5:7]}",
         "situação"),
        [(nome, ", ".join(sorted(c["origem"])), celula(c.get("anterior")), celula(c.get("ultima")), situacao(c))
         for nome, c in ordem[:PRODUTOS_DAS_DUAS_SEMANAS]])


# A comparação da P374 1: as vendas pelos vídeos dos posts com o produto em uso e dos com ele parado, que a IA anota no
# pedido do título (assistente_shopee_video.marca_do_em_uso). Cada post conta as unidades e a comissão dos produtos dele
# vendidos pelos vídeos da Shopee Vídeo (ORIGEM_DO_VIDEO) do dia do post até DIAS_DO_EM_USO - 1 dias depois; o produto
# que está em dois posts conta nos dois, como nos fixados (P317 1): a venda não diz de qual vídeo veio. A escolha do
# vídeo não muda. Escolha do Rafael (11/12/2026, P374 1): DECISOES.md, Shopee Vídeo.
DIAS_DO_EM_USO = 7
TIPOS_DO_EM_USO = (("1", "em uso"), ("0", "parado"))
QUEM_POSTA = ("robo", "assistente")
TITULO_DO_EM_USO = "# Vídeos com o produto em uso × parado (P374 1)"


def vendas_pelo_em_uso(pedidos, posts, ate):
    """
    {"1": conta, "0": conta} dos posts [(dia AAAA-MM-DD, "1" ou "0", [itemId], "robo" ou "assistente")], com conta =
    {"posts", "robo", "assistente", "com_venda", "unidades", "comissao", "abertos"}: os posts de cada tipo (e de quem),
    os que venderam pelos vídeos nos DIAS_DO_EM_USO dias, as unidades e a comissão nesses dias, até ate (ontem), e os
    que ainda estão dentro deles. Sem os cancelados e os sem pagamento.
    """
    return vendas_por_tipo(pedidos, posts, ate, TIPOS_DO_EM_USO)


def vendas_por_tipo(pedidos, posts, ate, tipos, dias=DIAS_DO_EM_USO):
    """
    As vendas pelos vídeos de cada tipo de post (tipos: ((tipo, nome), ...)), como em vendas_pelo_em_uso: {tipo: conta}
    dos posts [(dia, tipo, [itemId], quem)], com as vendas do dia do post até dias - 1 dias depois, até ate.
    """
    vendidos = {}
    for p in pedidos.values():
        data = p.get("data") or ""
        if not data or data > ate or not _vale(p):
            continue
        for item in p.get("itens") or []:
            numero = str(item.get("id") or "")
            if numero and item.get("tipo") == ORIGEM_DO_VIDEO:
                vendidos.setdefault(numero, []).append(
                    (data, int(item.get("qtd") or 1), float(item.get("comissao") or 0)))
    contas = {tipo: {"posts": 0, "robo": 0, "assistente": 0, "com_venda": 0, "unidades": 0, "comissao": 0.0,
                     "abertos": 0} for tipo, _nome in tipos}
    for dia, tipo, itens, quem in posts:
        if tipo not in contas or quem not in QUEM_POSTA or not dia:
            continue
        fim = (datetime.strptime(dia, "%Y-%m-%d") + timedelta(days=dias - 1)).strftime("%Y-%m-%d")
        unidades, comissao = 0, 0.0
        for numero in {str(i) for i in itens or [] if i}:
            for data, qtd, valor in vendidos.get(numero, []):
                if dia <= data <= fim:
                    unidades += qtd
                    comissao += valor
        conta = contas[tipo]
        conta["posts"] += 1
        conta[quem] += 1
        conta["abertos"] += fim > ate
        conta["com_venda"] += unidades > 0
        conta["unidades"] += unidades
        conta["comissao"] += comissao
    return contas


def texto_do_em_uso(pedidos, posts, agora):
    """
    A comparação da P374 1 em Markdown, para a análise de segunda (sai no relatório cifrado, cifrado): os posts com o
    produto em uso e os com ele parado, do robô e do modo assistente, com as vendas pelos vídeos nos DIAS_DO_EM_USO dias
    depois de cada um (vendas_pelo_em_uso).
    """
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    contas = vendas_pelo_em_uso(pedidos, posts, ate)
    linhas = [TITULO_DO_EM_USO, "",
              "Os posts que a IA anotou (os do robô e os do modo assistente marcados com Postei ✅), com as vendas pelos "
              f"vídeos da Shopee Vídeo do dia do post até {DIAS_DO_EM_USO - 1} dias depois, até ontem "
              f"({ate[8:10]}/{ate[5:7]}). O produto que está em dois posts conta nos dois.", ""]
    if not any(c["posts"] for c in contas.values()):
        return "\n".join(linhas + ["Nenhum post anotado ainda."]) + "\n"
    return "\n".join(linhas + _tabela_por_tipo(contas, TIPOS_DO_EM_USO)) + "\n"


def _tabela_por_tipo(contas, tipos):
    """A tabela de cada tipo de post com as vendas pelos vídeos nos DIAS_DO_EM_USO dias (vendas_por_tipo)."""
    return _tabela(
        ("tipo", "posts (robô + assistente)", f"com venda em {DIAS_DO_EM_USO} dias", "unidades", "comissão",
         "comissão por post", f"ainda dentro dos {DIAS_DO_EM_USO} dias"),
        [(nome, f"{c['posts']} ({c['robo']} + {c['assistente']})", c["com_venda"], c["unidades"], _reais(c["comissao"]),
          _reais(c["comissao"] / c["posts"]) if c["posts"] else "-", c["abertos"])
         for tipo, nome in tipos for c in [contas[tipo]]])


def _parte_do_em_uso(pedidos, agora):
    """
    A comparação da P374 1 com os posts anotados do robô (robo_shopee_video.posts_pelo_em_uso) e do modo assistente
    (assistente_shopee_video.postados_pelo_em_uso). O que der errado vira uma linha com o tipo do erro, e o relatório
    sai mesmo assim.
    """
    import contextlib
    try:
        # A saída padrão leva só o texto cifrado (vendas.yml): o que os módulos escreverem vai para a de erros.
        with contextlib.redirect_stdout(sys.stderr):
            import assistente_shopee_video
            import robo_shopee_video
            posts = ([(dia, tipo, itens, "robo") for dia, tipo, itens in robo_shopee_video.posts_pelo_em_uso()]
                     + [(dia, tipo, itens, "assistente")
                        for dia, tipo, itens in assistente_shopee_video.postados_pelo_em_uso()])
    except Exception as e:
        return f"{TITULO_DO_EM_USO}\n\nNão entrou: {type(e).__name__}.\n"
    return texto_do_em_uso(pedidos, posts, agora)


# A comparação da P443 1: as vendas pelos vídeos dos posts sem fala com a voz de IA (P355 1: "voz") e dos que foram
# na vez da música ("musica"), do robô e do modo assistente, contadas como na P374 1. Quando a voz vender mais, de forma
# constante, o Claude pergunta de novo ao Rafael, com os dados, se a edição dele nos rascunhos que esperam o Claude
# passa a narrar (a opção 2 da P443). Escolha do Rafael (21/12/2026, P443 1): DECISOES.md, Trabalho com o Claude.
TIPOS_DA_NARRACAO = (("voz", "com a voz de IA"), ("musica", "na vez da música"))
TITULO_DA_NARRACAO = "# Vídeos sem fala com a voz de IA × na vez da música (P355 1 e P443 1)"


def texto_da_narracao(pedidos, posts, agora):
    """
    A comparação da P443 1 em Markdown, para a análise de segunda (sai no relatório cifrado): os posts sem fala com a
    voz de IA e os na vez da música, do robô e do modo assistente, com as vendas pelos vídeos nos DIAS_DO_EM_USO dias
    depois de cada um (vendas_por_tipo).
    """
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    contas = vendas_por_tipo(pedidos, posts, ate, TIPOS_DA_NARRACAO)
    linhas = [TITULO_DA_NARRACAO, "",
              "Os posts dos vídeos sem fala na medição da voz (os do robô e os do modo assistente marcados com "
              "Postei ✅), com as vendas pelos vídeos da Shopee Vídeo do dia do post até "
              f"{DIAS_DO_EM_USO - 1} dias depois, até ontem ({ate[8:10]}/{ate[5:7]}). O produto que está em dois posts "
              "conta nos dois.", ""]
    if not any(c["posts"] for c in contas.values()):
        return "\n".join(linhas + ["Nenhum post na medição ainda."]) + "\n"
    return "\n".join(linhas + _tabela_por_tipo(contas, TIPOS_DA_NARRACAO)) + "\n"


def _parte_da_narracao(pedidos, agora):
    """
    A comparação da P443 1 com os posts do robô (robo_shopee_video.posts_pela_narracao) e do modo assistente
    (assistente_shopee_video.postados_pela_narracao). O que der errado vira uma linha com o tipo do erro, e o relatório
    sai mesmo assim.
    """
    import contextlib
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import assistente_shopee_video
            import robo_shopee_video
            posts = ([(dia, tipo, itens, "robo") for dia, tipo, itens in robo_shopee_video.posts_pela_narracao()]
                     + [(dia, tipo, itens, "assistente")
                        for dia, tipo, itens in assistente_shopee_video.postados_pela_narracao()])
    except Exception as e:
        return f"{TITULO_DA_NARRACAO}\n\nNão entrou: {type(e).__name__}.\n"
    return texto_da_narracao(pedidos, posts, agora)


# A comparação do rosto: os vídeos em que o rosto de alguém aparece e os outros, que a IA anota no pedido do título
# (assistente_shopee_video.marca_do_rosto), do robô e do modo assistente, contadas como na P374 1. Só mede: com os
# números, o Claude pergunta ao Rafael se o robô prefere os sem rosto (o risco de denúncia de quem aparece).
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
TIPOS_DO_ROSTO = (("1", "com o rosto de alguém"), ("0", "sem rosto"))
TITULO_DO_ROSTO = "# Vídeos com o rosto de alguém × sem rosto"


def texto_do_rosto(pedidos, posts, agora):
    """A comparação do rosto em Markdown, para a análise de segunda (sai no relatório cifrado), como a da P374 1."""
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    contas = vendas_por_tipo(pedidos, posts, ate, TIPOS_DO_ROSTO)
    linhas = [TITULO_DO_ROSTO, "",
              "Os posts que a IA anotou desde 22/12/2026 (os do robô e os do modo assistente marcados com Postei ✅), com "
              f"as vendas pelos vídeos da Shopee Vídeo do dia do post até {DIAS_DO_EM_USO - 1} dias depois, até ontem "
              f"({ate[8:10]}/{ate[5:7]}). O produto que está em dois posts conta nos dois.", ""]
    if not any(c["posts"] for c in contas.values()):
        return "\n".join(linhas + ["Nenhum post anotado ainda."]) + "\n"
    return "\n".join(linhas + _tabela_por_tipo(contas, TIPOS_DO_ROSTO)) + "\n"


def _parte_do_rosto(pedidos, agora):
    """
    A comparação do rosto com os posts do robô (robo_shopee_video.posts_pelo_rosto) e do modo assistente
    (assistente_shopee_video.postados_pelo_rosto). O que der errado vira uma linha com o tipo do erro, e o relatório sai
    mesmo assim.
    """
    import contextlib
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import assistente_shopee_video
            import robo_shopee_video
            posts = ([(dia, tipo, itens, "robo") for dia, tipo, itens in robo_shopee_video.posts_pelo_rosto()]
                     + [(dia, tipo, itens, "assistente")
                        for dia, tipo, itens in assistente_shopee_video.postados_pelo_rosto()])
    except Exception as e:
        return f"{TITULO_DO_ROSTO}\n\nNão entrou: {type(e).__name__}.\n"
    return texto_do_rosto(pedidos, posts, agora)


# A comparação da edição: os vídeos que o Rafael postou com cada estilo do servidor (P447 1), com a edição do Claude no
# lugar dela e os que chegaram nas duas versões, contados como na P374 1. Com os números, o sorteio dos estilos passa a
# pesar mais o que vende mais, com o antes e o depois no privado dele.
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
TIPOS_DO_ESTILO = (("normal", "Normal"), ("zoeira", "Zoeira"), ("dinamico", "Dinâmico"), ("claude", "a edição do Claude"),
                   ("claude_memes", "a edição do Claude com memes"),
                   ("as_duas", "as duas versões (não se sabe qual ele postou)"))
TITULO_DO_ESTILO = "# Vídeos que o Rafael postou, pelo estilo da edição"


def texto_do_estilo(pedidos, posts, agora):
    """A comparação dos estilos em Markdown, para a análise de segunda (sai no relatório cifrado), como a da P374 1."""
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    contas = vendas_por_tipo(pedidos, posts, ate, TIPOS_DO_ESTILO)
    linhas = [TITULO_DO_ESTILO, "",
              "Os vídeos do modo assistente mandados desde 22/12/2026 e marcados com Postei ✅, com as vendas pelos vídeos "
              f"da Shopee Vídeo do dia do post até {DIAS_DO_EM_USO - 1} dias depois, até ontem ({ate[8:10]}/{ate[5:7]}).", ""]
    if not any(c["posts"] for c in contas.values()):
        return "\n".join(linhas + ["Nenhum post com o estilo anotado ainda."]) + "\n"
    return "\n".join(linhas + _tabela_por_tipo(contas, TIPOS_DO_ESTILO)) + "\n"


def _parte_do_estilo(pedidos, agora):
    """
    A comparação dos estilos com os posts do modo assistente (assistente_shopee_video.postados_pelo_estilo). O que der
    errado vira uma linha com o tipo do erro, e o relatório sai mesmo assim.
    """
    import contextlib
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import assistente_shopee_video
            posts = [(dia, tipo, itens, "assistente") for dia, tipo, itens in assistente_shopee_video.postados_pelo_estilo()]
    except Exception as e:
        return f"{TITULO_DO_ESTILO}\n\nNão entrou: {type(e).__name__}.\n"
    return texto_do_estilo(pedidos, posts, agora)


# Os posts da Shopee Vídeo ao lado das vendas pelos vídeos, semana a semana (22/12/2026): 94% da comissão vem deles, e,
# com o celular só no curso (P448 3), quem posta é o Rafael, à mão. A conta mostra se a venda acompanha a quantidade de
# posts e quantos dos vídeos que o modo assistente manda vão ao ar.
SEMANAS_DOS_POSTS = 12
TITULO_DOS_POSTS = "# Posts da Shopee Vídeo e vendas pelos vídeos, semana a semana"


def texto_dos_posts(pedidos, robo, enviados, postados, agora, na_grade=()):
    """
    Cada semana, da mais antiga à de hoje: os posts do robô (robo), os vídeos que o modo assistente mandou (enviados), os
    que o Rafael marcou com o Postei ✅ (postados), os que ele postou sem marcar e a leitura do Perfil achou (na_grade,
    P457 1) e as vendas pelos vídeos, até ontem. Todos são os momentos "AAAA-MM-DD ..." de cada um.
    """
    ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    semanas = [(datetime.strptime(_semana_de(ontem), "%Y-%m-%d") - timedelta(weeks=n)).strftime("%Y-%m-%d")
               for n in range(SEMANAS_DOS_POSTS - 1, -1, -1)]
    contas = {semana: {"robo": 0, "enviados": 0, "postados": 0, "na_grade": 0, "unidades": 0, "comissao": 0.0}
              for semana in semanas}
    for nome, momentos in (("robo", robo), ("enviados", enviados), ("postados", postados), ("na_grade", na_grade)):
        for momento in momentos:
            if momento and momento[:10] <= ontem and _semana_de(momento) in contas:
                contas[_semana_de(momento)][nome] += 1
    for p in pedidos.values():
        data = p.get("data") or ""
        if not data or data > ontem or not _vale(p) or _semana_de(data) not in contas:
            continue
        for item in p.get("itens") or []:
            if item.get("tipo") == ORIGEM_DO_VIDEO:
                contas[_semana_de(data)]["unidades"] += int(item.get("qtd") or 1)
                contas[_semana_de(data)]["comissao"] += float(item.get("comissao") or 0)
    linhas = [TITULO_DOS_POSTS, "",
              "Os posts do robô e os vídeos do modo assistente (os mandados ao Rafael, os marcados com o Postei ✅ e, "
              "desde 24/12/2026, os que ele postou sem marcar e a leitura do Perfil achou), com as vendas pelos vídeos da "
              f"mesma semana, até ontem ({ontem[8:10]}/{ontem[5:7]}).", ""]
    return "\n".join(linhas + _tabela(
        ("semana", "posts do robô", "mandados a ele", "marcados com Postei", "postados sem marcar", "unidades vendidas",
         "comissão"),
        [(f"{semana[8:10]}/{semana[5:7]}", c["robo"], c["enviados"], c["postados"], c["na_grade"], c["unidades"],
          _reais(c["comissao"])) for semana, c in contas.items()])) + "\n"


# Os vídeos que o modo assistente manda ao Rafael, pela hora em que chegam: em quais ele mais posta (com o Motorola só no
# curso, P448 3, quem posta é ele, e quase toda a comissão vem dos vídeos). Só medição: com uma faixa constante à
# frente, o horário do assistente muda para ela (P449 1). DECISOES.md, Shopee Vídeo.
FAIXAS_DA_HORA = ((0, 8), (8, 11), (11, 14), (14, 17), (17, 20), (20, 24))
DIAS_DAS_HORAS = 28
TITULO_DAS_HORAS = f"# Os vídeos mandados ao Rafael pela hora em que chegam (últimos {DIAS_DAS_HORAS} dias)"


def texto_das_horas_do_envio(envios, agora):
    """
    Por faixa da hora do envio, os vídeos mandados ao Rafael (envios: [(enviado_em, postado_em)], "AAAA-MM-DD HH:MM:SS"),
    quantos ele marcou com o Postei ✅, em quanto tempo (a mediana) e quantos Postei ✅ caíram nessa faixa.
    """
    desde = (agora - timedelta(days=DIAS_DAS_HORAS)).strftime("%Y-%m-%d")
    contas = {faixa: {"mandados": 0, "demoras": [], "postei": 0} for faixa in FAIXAS_DA_HORA}

    def faixa_de(momento):
        hora = int(momento[11:13])
        return next(faixa for faixa in FAIXAS_DA_HORA if faixa[0] <= hora < faixa[1])
    for enviado, postado in envios:
        if not enviado or enviado[:10] < desde:
            continue
        contas[faixa_de(enviado)]["mandados"] += 1
        if postado:
            minutos = (datetime.strptime(postado[:16], "%Y-%m-%d %H:%M")
                       - datetime.strptime(enviado[:16], "%Y-%m-%d %H:%M")).total_seconds() / 60
            contas[faixa_de(enviado)]["demoras"].append(max(0, minutos))
            contas[faixa_de(postado)]["postei"] += 1
    linhas = []
    for (de, ate), c in contas.items():
        marcados = len(c["demoras"])
        demora = f"{sorted(c['demoras'])[marcados // 2]:.0f} min" if marcados else "-"
        linhas.append((f"{de}h às {ate}h", c["mandados"], marcados,
                       f"{100 * marcados / c['mandados']:.0f}%" if c["mandados"] else "-", demora, c["postei"]))
    return "\n".join([TITULO_DAS_HORAS, "", "O que ele postou sem marcar o Postei ✅ não aparece.", ""] + _tabela(
        ("hora do envio", "mandados", "marcados com Postei", "%", "demora (mediana)", "Postei nesta faixa"), linhas)) + "\n"


def _parte_dos_posts(pedidos, agora):
    """O texto_dos_posts pelo banco; o que der errado vira uma linha com o tipo do erro."""
    try:
        import db
        with db.conexao() as conexao:
            robo = [linha[0] for linha in conexao.execute(
                "SELECT postado_em FROM shopee_video_rascunhos WHERE estado = 'postado'")]
            envios = conexao.execute("SELECT enviado_em, postado_em, no_ar_em FROM shopee_video_enviados "
                                     "WHERE status = 'enviado' AND COALESCE(amigo, '') = ''").fetchall()
    except Exception as e:
        return f"{TITULO_DOS_POSTS}\n\nNão entrou: {type(e).__name__}.\n"
    return (texto_dos_posts(pedidos, robo, [e[0] for e in envios], [e[1] for e in envios], agora,
                            [e[2] for e in envios if not e[1]])
            + "\n" + texto_das_horas_do_envio([e[:2] for e in envios], agora))


# As visualizações dos vídeos do Perfil, pela leitura de cada manhã (P457 1): se os vídeos voltam a aparecer para mais gente
# (a queda de 03/11/2026, com as 4 punições do mesmo dia; os pontos zeram em 1º de janeiro) e que estilo da edição as
# pessoas mais veem. Os números só saem aqui, no relatório cifrado; no checkup, em %. DECISOES.md, Shopee Vídeo.
TITULO_DAS_VISUALIZACOES = "# Visualizações dos vídeos do Perfil (a leitura de cada manhã, P457 1)"


def texto_das_visualizacoes(ultima, semanas, estilos, aberturas=(), assuntos=()):
    """
    ultima: a última leitura (visualizacoes_shopee_video.ultima_leitura_da_grade); semanas, estilos, aberturas e assuntos: as
    medianas por semana do post, por estilo da edição, por abertura da frase do começo e pelo que ela mostra, o produto, o lugar
    dele ou a frase (medianas_por_semana e medianas_por_estilo).
    """
    if not ultima:
        return f"{TITULO_DAS_VISUALIZACOES}\n\nNenhuma leitura ainda.\n"

    def linhas(partes, nome):
        return [(nome(chave), quantos, *(f"{mediana:.0f} ({lidos} lidos)" if mediana is not None else "-"
                                         for lidos, mediana in idades.values())) for chave, quantos, idades in partes]
    texto = [TITULO_DAS_VISUALIZACOES, "",
             f"A última leitura, em {ultima['em'][:16]}: {ultima['videos']} vídeo(s) na grade, {ultima['novos']} novo(s), "
             f"{ultima['dele']} dos mandados a ele. A mediana é a de cada vídeo com 1 e com 3 dias no ar.", ""]
    colunas = ("vídeos", "vistos em 1 dia", "vistos em 3 dias")
    texto += _tabela(("semana do post", *colunas), linhas(semanas, lambda s: f"{s[8:10]}/{s[5:7]}")) if semanas else [
        "Nenhum vídeo novo desde a 1ª leitura."]
    texto += ["", "Por estilo da edição, os que o modo assistente mandou:", ""]
    texto += _tabela(("estilo", *colunas), linhas(estilos, str)) if estilos else ["Nenhum achado no Perfil ainda."]
    for titulo, coluna, partes in (("Pelo que a abertura da frase mostra", "a abertura mostra", assuntos),
                                   ("Por abertura da frase", "abertura", aberturas)):
        if partes:
            texto += ["", f"{titulo}, desde 01/01/2027:", "", *_tabela((coluna, *colunas), linhas(partes, str))]
    return "\n".join(texto) + "\n"


def texto_da_grade(grade):
    """
    A grade do Perfil na ordem (visualizacoes_shopee_video.grade_na_ordem): a mediana dos vídeos de cada um (os do robô, os
    que o modo assistente mandou e os postados à mão, os de antes do robô entre eles) e, um por linha, cada vídeo.
    """
    if not grade:
        return ""
    grupos = {}
    for video in grade:
        if video["vistas"] is not None:
            grupos.setdefault(("fixado, " if video["fixado"] else "") + video["de_quem"], []).append(video["vistas"])
    texto = ["", "A grade na ordem, os mais novos primeiro, com o número da última leitura de cada vídeo:", ""]
    texto += _tabela(("de quem", "vídeos", "mediana", "o mais visto"),
                     [(quem, len(vistas), f"{statistics.median(vistas):.0f}", max(vistas))
                      for quem, vistas in sorted(grupos.items())])
    # O produto: 1 com a sacolinha na capa, 0 sem ela (com o dia em que sumiu, quando o robô viu) e vazio sem saber.
    texto += ["", "lugar;vistas;de_quem;fixado;no_ar_em;lido_em;produto;sem_produto_desde"]
    texto += [f"{v['posicao'] + 1};{'' if v['vistas'] is None else v['vistas']};{v['de_quem']};{int(v['fixado'])};"
              f"{v['postado_em'][:16]};{v['em'][:10]};{'' if v.get('produto') is None else int(v['produto'])};"
              f"{(v.get('sem_produto_desde') or '')[:10]}" for v in grade]
    return "\n".join(texto) + "\n"


def texto_da_conta(conta):
    """
    A conta do Perfil inteiro (visualizacoes_shopee_video.conta_dos_produtos), do primeiro ao último vídeo: quantos há sem produto e,
    um por linha, o lugar, as visualizações e se tem produto. É dela que o Claude tira os fixados e os que merecem um vídeo novo.
    """
    if not conta or not conta.get("grade"):
        return ""
    texto = ["", f"A conta do Perfil, em {conta['em'][:16]}: {conta['videos']} vídeo(s), {conta['com']} com produto e {conta['sem']} "
             "sem" + ("" if conta.get("fim") else " (não chegou ao último)") + ":", "", "lugar;vistas;produto"]
    return "\n".join(texto + [f"{lugar};{'' if vistas is None else vistas};{produto}" for lugar, vistas, produto in conta["grade"]]) + "\n"


def _parte_das_visualizacoes():
    """O texto_das_visualizacoes e o texto_da_grade pelo banco; o que der errado vira uma linha com o tipo do erro."""
    import contextlib
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import assistente_shopee_video
            import cena_da_frase
            import robo_shopee_video
            import visualizacoes_shopee_video as visualizacoes
            vistos = assistente_shopee_video.vistos_por_estilo()
            return texto_das_visualizacoes(
                visualizacoes.ultima_leitura_da_grade(), visualizacoes.medianas_por_semana(visualizacoes.videos_da_grade()),
                visualizacoes.medianas_por_estilo(vistos), visualizacoes.medianas_por_estilo(vistos, "cena"),
                visualizacoes.medianas_por_estilo(vistos, "cena", lambda cena: cena_da_frase.DE_QUE_FALA.get(cena, cena))) + texto_da_grade(
                    visualizacoes.grade_na_ordem(robo_shopee_video.marcas_dos_posts())) + texto_da_conta(
                        visualizacoes.conta_dos_produtos())
    except Exception as e:
        return f"{TITULO_DAS_VISUALIZACOES}\n\nNão entrou: {type(e).__name__}.\n"


# O tamanho de cada canal com isca de cupons (a conferência de 14/12, da aula 30 do curso 7: os cliques que se perdem
# no caminho até o app): os membros e os posts pela foto das 23:50 do bot_mestre (historico_metricas) e os pedidos
# pelo lugar do clique, nos últimos dias, para ver se algum canal vende bem menos do que o tamanho dele.
CANAIS_DO_TAMANHO = (("principal", "canalafiliados", "Canal Afiliados"), ("viral", "viral", "Viral"),
                     ("publico", "grupopublico", "Grupo Público"))
DIAS_DO_TAMANHO = 28
SEMANAS_DO_TAMANHO = 16
TITULO_DO_TAMANHO = f"# Tamanho dos canais (membros, posts e pedidos dos últimos {DIAS_DO_TAMANHO} dias)"


def texto_do_tamanho(pedidos, metricas, agora):
    """
    A parte do tamanho dos canais, com metricas = {(chave, "AAAA-MM-DD"): valor} da historico_metricas: os membros
    na última foto e na de antes do período, os posts do período e os pedidos que valem com o clique no lugar do
    canal (lugar_do_pedido: o link do canal, a isca e a segunda chance dele), até ontem.
    """
    inicio = (agora - timedelta(days=DIAS_DO_TAMANHO)).strftime("%Y-%m-%d")
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    linhas = [TITULO_DO_TAMANHO, "",
              "Os membros e os posts pela foto das 23:50 do bot; os pedidos pela etiqueta do lugar do clique (o link "
              "do canal, a isca e a segunda chance dele), sem os cancelados. Os posts do Canal Afiliados feitos à mão "
              "saem sem etiqueta e não entram.", "",
              f"| canal | membros agora | membros há {DIAS_DO_TAMANHO} dias | posts | pedidos | pedidos por mil "
              "membros |", "|---|---|---|---|---|---|"]
    for nome, lugar, rotulo in CANAIS_DO_TAMANHO:
        membros = sorted((dia, valor) for (chave, dia), valor in metricas.items() if chave == f"membros_{nome}")
        atual = membros[-1][1] if membros else None
        antes = [valor for dia, valor in membros if dia <= inicio] or [valor for _, valor in membros[:1]]
        posts = sum(valor for (chave, dia), valor in metricas.items()
                    if chave == f"posts_dia_{nome}" and inicio < dia <= ate)
        feitos = sum(1 for p in pedidos.values() if "etiqueta" in p and _vale(p)
                     and inicio < (p.get("data") or "") <= ate and lugar_do_pedido(p["etiqueta"]) == lugar)
        por_mil = f"{feitos * 1000 / atual:.1f}".replace(".", ",") if atual else "-"
        linhas.append(f"| {rotulo} | {'-' if atual is None else atual} | {antes[-1] if antes else '-'} | {posts} | "
                      f"{feitos} | {por_mil} |")
    return "\n".join(linhas + ["", "Os membros no fim de cada mês (o mês de agora, na última foto):", ""]
                     + _membros_por_mes(metricas)
                     + ["", "Os posts de cada semana (de segunda), para ler ao lado dos cliques:", ""]
                     + _posts_por_semana(metricas, ate)) + "\n"


def _posts_por_semana(metricas, ate):
    """
    A tabela dos posts de cada canal, semana a semana, até o dia ate: os cliques dos canais caíram para um quinto entre outubro e
    dezembro de 2026, e só com os posts ao lado se sabe se foram menos vídeos ou menos gente clicando em cada um.
    """
    por_semana = {}
    for (chave, dia), valor in metricas.items():
        if chave.startswith("posts_dia_") and dia <= ate:
            canais = por_semana.setdefault(_semana_de(dia), {})
            nome = chave[len("posts_dia_"):]
            canais[nome] = canais.get(nome, 0) + valor
    return _tabela(("semana",) + tuple(rotulo for _nome, _lugar, rotulo in CANAIS_DO_TAMANHO),
                   [(f"{semana[8:10]}/{semana[5:7]}",) + tuple(canais.get(nome, "-") for nome, _lugar, _rotulo in CANAIS_DO_TAMANHO)
                    for semana, canais in sorted(por_semana.items())[-SEMANAS_DO_TAMANHO:]])


def _membros_por_mes(metricas):
    """
    A tabela dos membros de cada canal na última foto de cada mês, desde a 1ª guardada: quanto os canais cresciam com e
    sem os convites da divulgação, que não saem desde outubro de 2026 (a fila das perguntas).
    """
    por_mes = {}
    for (chave, dia), valor in sorted(metricas.items(), key=lambda item: item[0][1]):
        if chave.startswith("membros_"):
            por_mes.setdefault(dia[:7], {})[chave[len("membros_"):]] = valor
    return _tabela(("mês",) + tuple(rotulo for _nome, _lugar, rotulo in CANAIS_DO_TAMANHO),
                   [(f"{mes[5:7]}/{mes[:4]}",) + tuple(canais.get(nome, "-") for nome, _lugar, _rotulo in CANAIS_DO_TAMANHO)
                    for mes, canais in sorted(por_mes.items())])


def _parte_do_tamanho(pedidos, agora):
    """A parte do tamanho dos canais pelo banco; o que der errado vira uma linha com o tipo do erro."""
    try:
        import db
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT chave, data, valor FROM historico_metricas "
                "WHERE chave LIKE 'membros_%' OR chave LIKE 'posts_dia_%'").fetchall()
    except Exception as e:
        return f"{TITULO_DO_TAMANHO}\n\nNão entrou: {type(e).__name__}.\n"
    return texto_do_tamanho(pedidos, {(chave, dia): int(valor or 0) for chave, dia, valor in linhas}, agora)


# Os produtos que mais renderam, com a última venda e o anúncio de hoje (pedido do Rafael de 21/12/2026: "os fixos
# né eles estão vendendo... se não coloca o outro"): o campeão que parou pode ter saído do ar ou subido de preço, e
# isso não aparece em nenhum outro número.
CAMPEOES = 12
SEMANAS_DOS_CAMPEOES = 5


def campeoes(pedidos, agora, quantos=CAMPEOES):
    """
    Os produtos que mais renderam nos pedidos que valem, até ontem, do que mais rendeu para o que menos: [{"id",
    "nome", "unidades", "comissao", "ultima" (o dia da última venda), "semanas" ({segunda-feira: unidades})}].
    """
    ate = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    contas = {}
    for p in pedidos.values():
        data = p.get("data") or ""
        if not data or data > ate or not _vale(p):
            continue
        semana = _semana_de(data)
        for item in p.get("itens") or []:
            if not item.get("id"):
                continue
            conta = contas.setdefault(str(item["id"]), {"id": str(item["id"]), "nome": item.get("nome") or "?",
                                                        "unidades": 0, "comissao": 0.0, "ultima": "", "semanas": {}})
            quantas = int(item.get("qtd") or 1)
            conta["unidades"] += quantas
            conta["comissao"] += float(item.get("comissao") or 0)
            conta["ultima"] = max(conta["ultima"], data)
            conta["semanas"][semana] = conta["semanas"].get(semana, 0) + quantas
    return sorted(contas.values(), key=lambda c: -c["comissao"])[:quantos]


def _do_anuncio(situacao):
    """O anúncio de hoje em palavras (api_shopee.situacao_do_anuncio)."""
    if situacao is None:
        return "a API não respondeu"
    if not situacao:
        return "NÃO ESTÁ MAIS À VENDA"
    return (f"{_reais(situacao['preco'] or 0)}, nota {situacao['nota'] or 0:.1f}, {situacao['vendidos']} vendidos, "
            f"paga {situacao['porcento']:g}% no vídeo").replace(" nota 0.0,", " sem nota,")


def texto_dos_campeoes(lista, anuncios, agora):
    """A parte dos campeões, com anuncios = {id: api_shopee.situacao_do_anuncio}."""
    segunda = agora - timedelta(days=agora.weekday())
    semanas = [(segunda - timedelta(weeks=n)).strftime("%Y-%m-%d") for n in range(SEMANAS_DOS_CAMPEOES - 1, -1, -1)]
    return "\n".join(["# Os campeões: a última venda e o anúncio hoje", ""] + _tabela(
        ["produto", "unidades", "comissão", "última venda"] + [f"{s[8:10]}/{s[5:7]}" for s in semanas]
        + ["o anúncio hoje"],
        [[c["nome"][:70], c["unidades"], _reais(c["comissao"]), f"{c['ultima'][8:10]}/{c['ultima'][5:7]}"]
         + [c["semanas"].get(s, 0) for s in semanas] + [_do_anuncio(anuncios.get(c["id"]))] for c in lista])) + "\n"


def _parte_dos_campeoes(pedidos, agora):
    """O texto_dos_campeoes com o anúncio de cada um consultado agora na API."""
    import asyncio

    import api_shopee
    lista = campeoes(pedidos, agora)

    async def consultar():
        return {c["id"]: await api_shopee.situacao_do_anuncio(c["id"]) for c in lista}
    return texto_dos_campeoes(lista, asyncio.run(consultar()), agora)


# As compras olhadas para saber por onde elas chegam, e as faixas do tempo entre o clique e a compra.
DIAS_DO_CAMINHO = 30
FAIXAS_DO_CLIQUE = ((3600, "na mesma hora"), (86400, "no mesmo dia"), (7 * 86400, "em até 7 dias"))


def texto_do_caminho(campos, compras):
    """
    Por onde chegou cada compra dos últimos dias, por lugar do clique: o aparelho (o aplicativo ou o site) e quanto
    tempo passou do clique à compra. É a conferência de uma dúvida: o link que abre o site, e não o aplicativo, perde a
    venda de quem compra depois pelo aplicativo? campos: os que a API tem; compras None: ela não respondeu.
    """
    linhas = ["# Por onde a compra chegou, por lugar do clique", ""]
    if campos:
        linhas += ["Os campos do relatório na API: " + ", ".join(campos), ""]
    if compras is None:
        return "\n".join(linhas + ["A API não respondeu a esta consulta."]) + "\n"
    contas, aparelhos = {}, sorted({str(c.get("device") or "não informa") for c in compras})
    for compra in compras:
        conta = contas.setdefault(canal(etiqueta_do_utm(compra.get("utmContent"))), {})
        aparelho = str(compra.get("device") or "não informa")
        conta[aparelho] = conta.get(aparelho, 0) + 1
        try:
            passou = int(compra["purchaseTime"]) - int(compra["clickTime"])
        except (KeyError, TypeError, ValueError):
            continue
        faixa = next((nome for limite, nome in FAIXAS_DO_CLIQUE if passou <= limite), "depois de 7 dias")
        conta[faixa] = conta.get(faixa, 0) + 1
    colunas = aparelhos + [nome for _limite, nome in FAIXAS_DO_CLIQUE] + ["depois de 7 dias"]
    return "\n".join(linhas + _tabela(
        ["lugar", "compras"] + colunas,
        [[NOMES_DOS_CANAIS.get(lugar, lugar), sum(conta.get(a, 0) for a in aparelhos)] + [conta.get(c, 0) for c in colunas]
         for lugar, conta in sorted(contas.items(), key=lambda par: -sum(par[1].get(a, 0) for a in aparelhos))])) + "\n"


def _parte_do_caminho(agora):
    """O texto_do_caminho com as compras dos últimos DIAS_DO_CAMINHO dias, pedidas agora à API e não guardadas."""
    import asyncio

    import api_shopee
    inicio = agora - timedelta(days=DIAS_DO_CAMINHO)
    campos, compras = asyncio.run(api_shopee.caminho_das_compras(inicio.timestamp(), agora.timestamp()))
    return texto_do_caminho(campos, compras)


# A parte da comissão extra do vendedor que a venda indireta paga (Central de Ajuda do Afiliado).
PARTE_DA_INDIRETA = 0.3


def _numero(valor):
    try:
        return float(valor or 0)
    except (TypeError, ValueError):
        return 0.0


def texto_da_atribuicao(campos, itens):
    """
    As vendas diretas (do produto ou da loja do link) e as indiretas (de outra loja) dos últimos dias, por lugar do
    clique, e quanto da comissão extra do vendedor ficou para trás nas indiretas, que pagam só PARTE_DA_INDIRETA dela; e,
    nas vendas pelos vídeos, a comissão extra paga de cada produto, da menor à maior parte da venda, para ver se a de
    descoberta paga mais (a Comissão Extra Dinâmica, desde 01/07/2026). campos: os que a API tem em cada item; itens
    None: ela não respondeu.
    """
    linhas = ["# Vendas diretas e indiretas, por lugar do clique", ""]
    if campos:
        linhas += ["Os campos de cada item na API: " + ", ".join(campos), ""]
    if itens is None:
        return "\n".join(linhas + ["A API não respondeu a esta consulta."]) + "\n"
    itens = [i for i in itens if "cancel" not in str(i.get("displayItemStatus") or "").lower()]
    tipos = sorted({str(i.get("attributionType") or "não informa") for i in itens})
    contas = {}
    for item in itens:
        conta = contas.setdefault(canal(etiqueta_do_utm(item.get("utmContent"))), {"extra": 0.0, "perdida": 0.0})
        tipo, extra = str(item.get("attributionType") or "não informa"), _numero(item.get("itemSellerCommission"))
        conta[tipo] = conta.get(tipo, 0) + 1
        conta["extra"] += extra
        if "different" in tipo.lower():
            conta["perdida"] += extra / PARTE_DA_INDIRETA - extra
    linhas += _tabela(["lugar", "itens"] + tipos + ["extra paga", "extra que ficou para trás"],
                      [[NOMES_DOS_CANAIS.get(lugar, lugar), sum(conta.get(t, 0) for t in tipos)]
                       + [conta.get(t, 0) for t in tipos] + [_reais(conta["extra"]), _reais(conta["perdida"])]
                       for lugar, conta in sorted(contas.items(), key=lambda par: -par[1]["perdida"])])
    dos_videos = [i for i in itens if "video" in str(i.get("channelType") or "").lower()
                  and _numero(i.get("itemSellerCommission")) > 0 and _numero(i.get("actualAmount")) > 0]
    linhas += ["", "## A comissão extra paga nas vendas pelos vídeos, por produto", ""]
    if not dos_videos:
        return "\n".join(linhas + ["Nenhuma venda pelos vídeos com comissão extra."]) + "\n"
    grupos = {}
    for item in dos_videos:
        chave = (item.get("itemId"), item.get("channelType"), str(item.get("attributionType") or "não informa"),
                 str(item.get("itemSellerCommissionRate") or "-"))
        grupos.setdefault(chave, []).append(item)
    pagas = {chave: [_numero(i.get("itemSellerCommission")) for i in vendidos] for chave, vendidos in grupos.items()}
    partes = {chave: [100 * _numero(i.get("itemSellerCommission")) / _numero(i.get("actualAmount")) for i in vendidos]
              for chave, vendidos in grupos.items()}
    return "\n".join(linhas + _tabela(
        ["produto", "canal", "venda", "% que a API diz", "vendas", "extra paga", "% da venda, da menor à maior"],
        [[*chave, len(vendidos), _reais(sum(pagas[chave])), f"{min(partes[chave]):.1f} a {max(partes[chave]):.1f}"]
         for chave, vendidos in sorted(grupos.items(), key=lambda par: -len(par[1]))])) + "\n"


def _parte_da_atribuicao(agora):
    """O texto_da_atribuicao com os itens dos últimos DIAS_DO_CAMINHO dias, pedidos agora à API e não guardados."""
    import asyncio

    import api_shopee
    inicio = agora - timedelta(days=DIAS_DO_CAMINHO)
    campos, itens = asyncio.run(api_shopee.itens_das_compras(inicio.timestamp(), agora.timestamp()))
    return texto_da_atribuicao(campos, itens)


# Cada post do robô numa linha, só números e marcas, para o Claude procurar o que dá mais visualizações: as vendas não
# dizem nada deles (nenhum dos 131 posts com link desde 29/10 vendeu o produto dele), e as visualizações vêm antes delas.
# Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Shopee Vídeo.
TITULO_DOS_NUMEROS = "# Os posts do robô em números, um por linha"
IDADES_DOS_NUMEROS = (1, 3, 7)
# As unidades que os produtos do post venderam pelos vídeos dele nos dias seguintes, ao lado das visualizações: na aula 78 do curso 26
# (26/12/2026), o "produto inútil" é o que dá muita visualização e quase nenhuma venda. O que está em dois posts conta nos dois.
DIAS_DAS_VENDAS_DO_POST = (7, 30)


def _vendidos_depois_do_post(post, pedidos):
    """As unidades dos produtos do post vendidas pelos vídeos (vendidos_pelos_videos) nos DIAS_DAS_VENDAS_DO_POST depois dele."""
    try:
        dia = datetime.strptime((post["postado_em"] or "")[:10], "%Y-%m-%d")
    except ValueError:
        return [None] * len(DIAS_DAS_VENDAS_DO_POST)
    contas = []
    for dias in DIAS_DAS_VENDAS_DO_POST:
        vendidos = vendidos_pelos_videos(pedidos, f"{dia:%Y-%m-%d}", f"{dia + timedelta(days=dias):%Y-%m-%d}")
        contas.append(sum(vendidos.get(item, 0) for item in post.get("da_sacolinha") or ()))
    return contas


def texto_dos_posts_em_numeros(posts, pedidos=None):
    """
    Os posts do robô (robo_shopee_video.posts_em_numeros) em CSV, com as visualizações 1, 3 e 7 dias depois, a última e o que os
    produtos deles venderam pelos vídeos nos dias seguintes (pedidos: os guardados).
    """
    import visualizacoes_shopee_video as visualizacoes
    linhas = [TITULO_DOS_NUMEROS, "", "momento;segundos;" + ";".join(f"vistas_{d}d" for d in IDADES_DOS_NUMEROS)
              + ";ultima;" + ";".join(f"vendidos_{d}d" for d in DIAS_DAS_VENDAS_DO_POST)
              + ";valor;itens;fonte;ia;rotulo_ia;em_uso;rosto;narracao;abertura;chamada;letras;destaques;produto"]
    for post in posts:
        leituras = post["leituras"] or []
        campos = [(post["postado_em"] or "")[:16], post["segundos"],
                  *(visualizacoes.vistas_com_a_idade(post["postado_em"], leituras, dias) for dias in IDADES_DOS_NUMEROS),
                  leituras[-1][1] if leituras else None, *_vendidos_depois_do_post(post, pedidos or {}),
                  post["valor"], post["itens"], post["fonte"],
                  int(post["video_ia"]), int(post["rotulo"]),
                  *(post.get(c) for c in ("em_uso", "rosto", "narracao", "abertura", "chamada", "letras", "destaques")),
                  str(post["produto"] or "")[:60]]
        linhas.append(";".join("" if campo is None else str(campo).replace(";", ",").replace("\n", " ") for campo in campos))
    return "\n".join(linhas) + "\n"


TITULO_DAS_PUNICOES = "# As punições da Shopee Vídeo, uma por linha"


def texto_das_punicoes(punicoes):
    """
    As punições que o robô leu na Saúde do Vídeo (apelacoes_shopee_video.todas) em CSV, da mais velha à mais nova, para
    o Claude conferir se as visualizações dos posts em números caem depois delas; e o recurso de cada uma, com o texto e o
    resultado, para ele aprender o que a Shopee aceita (pedido do Rafael de 26/12/2026).
    """
    import apelacoes_shopee_video as apelacoes
    linhas = []
    for p in punicoes:
        quando = apelacoes._data(p["data_punicao"])
        campos = (f"{quando:%Y-%m-%d}" if quando else p["data_punicao"], p["tipo"], p["postado_em"],
                  "sim" if p["rascunho"] else "não", p["status_app"], (p["apagado_em"] or "")[:10], p["situacao"],
                  (p["recorrida_em"] or "")[:16], p["recorrida_por"] or ("à mão" if p["recorrida_em"] else ""),
                  p["titulo"], p["texto"])
        linhas.append(";".join(str(campo or "").replace(";", ",").replace("\n", " ") for campo in campos))
    return "\n".join([TITULO_DAS_PUNICOES, "", "data;tipo;video_postado_em;do_robo;status_no_app;apagado_em;situacao;recorrida_em;"
                      "recorrida_por;titulo_do_video;texto_do_recurso",
                      *sorted(linhas)]) + "\n"


def _parte_dos_numeros(pedidos=None):
    """
    Os posts do robô em números e as punições; o que der errado vira uma linha com o tipo do erro, e o relatório sai
    mesmo assim.
    """
    import contextlib
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import apelacoes_shopee_video
            import robo_shopee_video
            return (texto_dos_posts_em_numeros(robo_shopee_video.posts_em_numeros(), pedidos) + "\n"
                    + texto_das_punicoes(apelacoes_shopee_video.todas()))
    except Exception as e:
        return f"{TITULO_DOS_NUMEROS}\n\nNão entrou: {type(e).__name__}.\n"


def _parte_dos_cliques(pedidos, agora):
    """Os cliques nos links dele por lugar e por hora, do site do afiliado (cliques_do_site); o erro não derruba o relatório."""
    try:
        import cliques_do_site
        return cliques_do_site.texto(pedidos, agora)
    except Exception as e:
        return f"## Cliques (relatório do site do afiliado)\n\nNão entrou: {type(e).__name__}.\n"


# --- A comissão que se perde ---

# De setembro a dezembro de 2026, de um terço à metade da comissão de cada mês ficou em pedido cancelado ou sem pagar: por produto, por
# preço e por hora, para a escolha dos vídeos saber o que sobra de cada venda. Decisão do Claude pela P449 1 (26/12/2026).
PERDIDOS_NO_RELATORIO = 40
_COLUNAS_DOS_PERDIDOS = ("pedidos", "perdidos", "% dos pedidos", "comissão que valeu", "comissão perdida", "% da comissão")


def _contar_o_pedido(contas, chave, pedido, valor):
    """Soma o pedido (ou a parte dele) à conta da chave: o que valeu e o que se perdeu, em pedidos e em comissão."""
    conta = contas.setdefault(chave, {"pedidos": 0, "perdidos": 0, "valeu": 0.0, "perdeu": 0.0})
    vale = _vale(pedido)
    conta["pedidos"] += 1
    conta["perdidos"] += not vale
    conta["valeu" if vale else "perdeu"] += valor


def _linha_dos_perdidos(chave, conta):
    total = conta["valeu"] + conta["perdeu"]
    return (*chave, conta["pedidos"], conta["perdidos"], f"{conta['perdidos'] * 100 / conta['pedidos']:.0f}%", _reais(conta["valeu"]),
            _reais(conta["perdeu"]), f"{conta['perdeu'] * 100 / total:.0f}%" if total else "-")


def comissao_por_produto(pedidos, desde, ate=None):
    """
    {id do produto: {"nome", "preco", "pedidos", "perdidos", "valeu", "perdeu"}} dos pedidos de desde a ate ("AAAA-MM-DD"). O pedido
    cancelado chega da API sem a comissão de cada produto: a que o bot guardou do pedido vai em partes iguais.
    """
    contas = {}
    for pedido in pedidos.values():
        data, itens = pedido.get("data") or "", pedido.get("itens") or []
        if data < desde or ate and data > ate or not itens:
            continue
        for item in itens:
            ident = str(item.get("id") or item.get("nome") or "?")
            _contar_o_pedido(contas, ident, pedido, float(pedido.get("comissao_total") or 0) / len(itens))
            contas[ident]["nome"] = item.get("nome") or contas[ident].get("nome") or ""
            contas[ident]["preco"] = item.get("preco") or contas[ident].get("preco") or 0
    return contas


def texto_dos_perdidos(pedidos, agora):
    """Onde a comissão se perde (pedido cancelado ou sem pagar): por mês e, nos últimos DIAS_DA_API dias, por estado, preço, hora, dia da
    semana, lugar do clique, tipo de canal e produto."""
    ate, desde = ((agora - timedelta(days=dias)).strftime("%Y-%m-%d") for dias in (1, DIAS_DA_API))
    por_mes, estados, precos, horas, dias, lugares, tipos = {}, {}, {}, {}, {}, {}, {}
    for pedido in pedidos.values():
        data, valor, itens = pedido.get("data") or "", float(pedido.get("comissao_total") or 0), pedido.get("itens") or []
        if not data or data > ate:
            continue
        _contar_o_pedido(por_mes, (f"{data[5:7]}/{data[:4]}", data[:7]), pedido, valor)
        if data < desde:
            continue
        estado = str(pedido.get("status") or "?").upper()
        estados[estado] = estados.get(estado, 0) + 1
        _contar_o_pedido(dias, (("seg", "ter", "qua", "qui", "sex", "sáb", "dom")[datetime.strptime(data, "%Y-%m-%d").weekday()],),
                         pedido, valor)
        if pedido.get("hora"):
            comeco = int(pedido["hora"][:2]) // 3 * 3
            _contar_o_pedido(horas, (f"{comeco:02d}h às {comeco + 3:02d}h",), pedido, valor)
        if "etiqueta" in pedido:
            _contar_o_pedido(lugares, (lugar_do_pedido(pedido["etiqueta"]) or "sem etiqueta",), pedido, valor)
        for item in itens:
            _contar_o_pedido(precos, (faixa_de_preco(item.get("preco")),), pedido, valor / len(itens))
            _contar_o_pedido(tipos, (item.get("tipo") or "?",), pedido, valor / len(itens))
    produtos = sorted(comissao_por_produto(pedidos, desde, ate).values(), key=lambda c: -(c["valeu"] + c["perdeu"]))
    ordem = {faixa_de_preco(limite): k for k, limite in enumerate((*FAIXAS_DE_PRECO, FAIXAS_DE_PRECO[-1] + 1))}
    linhas = ["# A comissão que se perde: pedidos cancelados ou sem pagar", "", "## Por mês", ""]
    linhas += _tabela(("mês", *_COLUNAS_DOS_PERDIDOS), [_linha_dos_perdidos((mes,), conta) for (mes, _ordem), conta in
                                                        sorted(por_mes.items(), key=lambda par: par[0][1])])
    linhas += ["", f"Os últimos {DIAS_DA_API} dias, por estado: "
               + ", ".join(f"{estado} {quantos}" for estado, quantos in sorted(estados.items(), key=lambda par: -par[1]))]
    for titulo, coluna, contas, chave in (
            ("Por faixa do preço de uma unidade", "preço", precos, lambda par: ordem.get(par[0][0], 99)),
            ("Por hora da compra", "hora", horas, lambda par: par[0]),
            ("Por dia da semana", "dia", dias, lambda par: -par[1]["pedidos"]),
            ("Por lugar do clique", "lugar", lugares, lambda par: -par[1]["pedidos"]),
            ("Por tipo de canal", "tipo", tipos, lambda par: -par[1]["pedidos"])):
        linhas += ["", f"## {titulo}", ""] + _tabela((coluna, *_COLUNAS_DOS_PERDIDOS), [
            _linha_dos_perdidos(nome, conta) for nome, conta in sorted(contas.items(), key=chave)])
    linhas += ["", f"## Por produto (os {PERDIDOS_NO_RELATORIO} de maior comissão, contando a perdida)", ""] + _tabela(
        ("produto", "preço", *_COLUNAS_DOS_PERDIDOS),
        [_linha_dos_perdidos((conta["nome"][:70], _reais(conta["preco"]) if conta["preco"] else "-"), conta)
         for conta in produtos[:PERDIDOS_NO_RELATORIO]])
    return "\n".join(linhas) + "\n"


# --- A parte dos pedidos que fica ---

# De setembro a dezembro de 2026, 6 de cada 10 pedidos de produto acima de R$ 200 foram cancelados ou ficaram sem pagar; abaixo disso, de
# 2 a 3. Na escolha dos vídeos, o valor por venda conta só a parte dos pedidos que costuma ficar no preço do produto, medida todo dia nos
# pedidos do Rafael: o caro continua na fila, sem passar na frente só pelo preço. O mínimo por venda e o valor que as mensagens dizem são
# os cheios. Escolha dele (26/12/2026, P473 1): DECISOES.md, Shopee Vídeo.
CHAVE_DA_PARTE_QUE_FICA = "vendas_parte_que_fica"
# Com menos pedidos que isso nos últimos DIAS_DA_API dias, vale a medida de quando ele respondeu.
PEDIDOS_PARA_MEDIR = 40
CAROS, BARATOS = "caros", "baratos"
QUANDO_ELE_RESPONDEU = {CAROS: 0.4, BARATOS: 0.75}


def medir_a_parte_que_fica(pedidos, agora):
    """
    {CAROS: a parte, BARATOS: a parte} dos pedidos dos últimos DIAS_DA_API dias que não foram cancelados nem ficaram sem pagar, os de
    produto acima de FAIXAS_DE_PRECO[-1] e os outros; com menos de PEDIDOS_PARA_MEDIR, a de QUANDO_ELE_RESPONDEU.
    """
    ate, desde = ((agora - timedelta(days=dias)).strftime("%Y-%m-%d") for dias in (1, DIAS_DA_API))
    contas = {CAROS: [0, 0], BARATOS: [0, 0]}
    for pedido in pedidos.values():
        if desde <= (pedido.get("data") or "") <= ate:
            for item in pedido.get("itens") or []:
                if item.get("preco"):
                    conta = contas[CAROS if item["preco"] > FAIXAS_DE_PRECO[-1] else BARATOS]
                    conta[0] += 1
                    conta[1] += _vale(pedido)
    return {grupo: round(ficaram / todos, 2) if todos >= PEDIDOS_PARA_MEDIR else QUANDO_ELE_RESPONDEU[grupo]
            for grupo, (todos, ficaram) in contas.items()}


def parte_que_fica(preco, agora=None):
    """A parte dos pedidos de um produto deste preço que costuma ficar, medida uma vez por dia; sem o preço, a dos baratos."""
    import db
    from fuso import fuso_horario
    agora = agora or datetime.now(fuso_horario)
    dia, medida = agora.strftime("%Y-%m-%d"), db.ler_config(CHAVE_DA_PARTE_QUE_FICA, {}) or {}
    if medida.get("dia") != dia:
        medida = dict(medir_a_parte_que_fica(db.ler_config("banco_pedidos", {}) or {}, agora), dia=dia)
        db.salvar_config(CHAVE_DA_PARTE_QUE_FICA, medida)
    return medida[CAROS if (preco or 0) > FAIXAS_DE_PRECO[-1] else BARATOS]


def contagem_dos_caros(opcoes, escolhida):
    """Quantas opções da escolha são de produto caro e se a escolhida é, para o registro (só números); "" sem nenhuma."""
    caras = [opcao for opcao in opcoes if (opcao.get("preco") or 0) > FAIXAS_DE_PRECO[-1]]
    return (f"; acima de R$ {FAIXAS_DE_PRECO[-1]}: {len(caras)} de {len(opcoes)}, o escolhido "
            + ("também" if (escolhida.get("preco") or 0) > FAIXAS_DE_PRECO[-1] else "não") if caras else "")


# Abaixo disto, a mensagem do vídeo diz que a escolha descontou os pedidos que caem.
MUITOS_CAEM = 0.6


def frase_do_que_fica(preco):
    """Quantos pedidos caem no preço do produto, para a mensagem do vídeo, com o espaço na frente; "" sem o preço ou quando poucos caem."""
    parte = parte_que_fica(preco) if preco else 1
    return (f" Nesse preço, uns {round(10 * (1 - parte))} de cada 10 pedidos são cancelados ou ficam sem pagar, e já descontei isso na "
            "escolha." if parte < MUITOS_CAEM else "")


def cifrado():
    """
    O relatório privado (as vendas, a comissão que se perde, a comparação da tendência da P135, a dos vídeos com o produto em uso
    e parado, da P374 1, os posts de cada semana ao lado das vendas, o tamanho dos canais, os campeões com o anúncio de hoje, por
    onde a compra chegou, as vendas diretas e indiretas, os cliques, os posts do robô em números e as punições), cifrado com
    a chave do registro_privado, a que o Claude tem no ambiente. Só o texto cifrado sai do servidor.
    """
    from cryptography.fernet import Fernet

    import db
    import registro_privado
    import tendencia_shopee_video
    from fuso import fuso_horario
    pedidos = db.ler_config("banco_pedidos", {}) or {}
    agora = datetime.now(fuso_horario)
    texto = (relatorio_privado(pedidos, agora) + "\n" + texto_dos_perdidos(pedidos, agora) + "\n"
             + tendencia_shopee_video.comparacao(pedidos) + "\n"
             + _parte_do_em_uso(pedidos, agora) + "\n" + _parte_da_narracao(pedidos, agora) + "\n"
             + _parte_do_rosto(pedidos, agora) + "\n" + _parte_do_estilo(pedidos, agora) + "\n"
             + _parte_dos_posts(pedidos, agora) + "\n" + _parte_das_visualizacoes() + "\n"
             + _parte_do_tamanho(pedidos, agora) + "\n"
             + _parte_dos_campeoes(pedidos, agora) + "\n"
             + _parte_do_caminho(agora) + "\n" + _parte_da_atribuicao(agora) + "\n"
             + _parte_dos_cliques(pedidos, agora) + "\n" + _parte_dos_numeros(pedidos))
    return Fernet(registro_privado.chave()).encrypt(texto.encode("utf-8")).decode("ascii")


if __name__ == "__main__":
    if sys.argv[1:2] == ["cifrado"]:
        print(cifrado())
    else:
        print("Uso: vendas.py cifrado (o relatório privado, cifrado; para ler: registro_privado.py ler ARQUIVO)")
        sys.exit(2)

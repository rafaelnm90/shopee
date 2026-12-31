"""
A etiqueta de cada link de afiliado (o Sub id da Shopee): de que grupo do Rafael ele é e o que era o post.

A Shopee põe cada parte numa coluna do Relatório de Vendas do Portal do Afiliado (Sub_id1, Sub_id2...), e a API a devolve junta no
utmContent ("viral-video---"). A 1ª parte é sempre o grupo (as ETIQUETA_* do api_shopee), e a 2ª, o tipo do post: um vídeo, uma foto, os
cupons. O que vem depois é detalhe: o nicho, "amigo", "datadupla". Pedido do Rafael (30/12/2026): DECISOES.md, Financeiro.

Até 31/12/2026 a ordem mudava com o robô ("isca-viral", "achadinhos-casa", "busca"), e os pedidos guardados e os cliques desses links
continuam assim no banco: grupo_e_tipo lê as duas formas.

Usado por: bot_mestre, robo_shopee_video, assistente_shopee_video, espelhador_videos_autorais, motor_userbot, avisos_de_preco e carrosseis,
que marcam os links; vendas e painel_vendas, que contam as vendas de cada grupo.
"""
VIDEO, FOTO, CUPONS = "video", "foto", "cupons"
CHANCE, BUSCA, AVISO, CARROSSEL = "chance", "busca", "aviso", "carrossel"
# Como cada tipo aparece para o Rafael.
TIPOS = {VIDEO: "vídeo", FOTO: "foto", CUPONS: "cupons", CHANCE: "segunda chance", BUSCA: "Buscador", AVISO: "aviso de preço",
         CARROSSEL: "carrossel"}
# Os grupos na ordem em que ele os vê no painel das vendas (painel_vendas), com o nome de cada um. A Shopee Vídeo não está aqui: o produto
# dela é anexado dentro do app, sem link e sem etiqueta.
GRUPOS = {
    "canalafiliados": "Vídeos Prontos (Canal Afiliados)",
    "viral": "Vídeos Virais",
    "achadinhos": "Central de Achadinhos",
    "grupopublico": "Grupo Público",
    "grupoamigos": "Fábrica de Vídeos",
    "autorais": "Vídeos Autorais",
    "espelhador": "Espelhador de Canais",
    "whatsapp": "WhatsApp (os cupons da véspera)",
    "instagram": "Instagram",
    "tiktok": "TikTok",
}
ACHADINHOS = "achadinhos"
# Na forma de antes: a marca vinha na frente do grupo, a Central tinha um nome próprio na isca, e o Buscador e o aviso, que são dela, vinham
# sozinhos.
_NA_FRENTE_ANTES = {"isca": CUPONS, "chance": CHANCE, "carrossel": CARROSSEL}
_GRUPO_DE_ANTES = {"central": ACHADINHOS}
_SOZINHOS_ANTES = (BUSCA, AVISO)


def grupo_e_tipo(etiqueta):
    """
    (o grupo, o tipo do post) da etiqueta de um pedido ou de um clique, na forma de agora ("viral-cupons-datadupla") e na de antes
    ("isca-viral-datadupla"). O link de um grupo sem o tipo era o de um vídeo, e o dos Achadinhos, o de uma foto. ("", "") sem etiqueta;
    a que não é de grupo nenhum ("geral") volta sem tipo.
    """
    partes = [parte for parte in str(etiqueta or "").split("-") if parte.strip()]
    if not partes:
        return "", ""
    primeira, resto = partes[0], partes[1:]
    if primeira in _NA_FRENTE_ANTES:
        grupo = resto[0] if resto else ""
        return _GRUPO_DE_ANTES.get(grupo, grupo), _NA_FRENTE_ANTES[primeira]
    if primeira in _SOZINHOS_ANTES:
        return ACHADINHOS, primeira
    if resto and resto[0] in TIPOS:
        return primeira, resto[0]
    if primeira == ACHADINHOS:
        return primeira, VIDEO if VIDEO in resto else FOTO
    return primeira, VIDEO if primeira in GRUPOS else ""

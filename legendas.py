"""
Legenda dos posts de vídeo com link de afiliado e o pedido à IA de nome e hashtags do
produto, iguais em todos os robôs que postam: Espião (motor_userbot na análise
antecipada e bot_mestre no disparo), Espelhador (motor_userbot), Autorais
(espelhador_videos_autorais) e Parceiros (bot_mestre). O Grupo Público tem o padrão
próprio (legenda_grupo_publico), usado pelo bot_mestre em todo vídeo que vai para lá, e o
Canal Afiliados também (legenda_do_canal), usado pelo Criar Postagem 📝 e pelos vídeos do
robô da Shopee Vídeo que vão ao canal depois de postados (bot_mestre).
O assistente da Shopee Vídeo lê o nome do produto de volta da legenda (nome_da_legenda).

Um lugar só para que mudar o formato ou uma categoria valha para todos os canais
(DECISOES.md, Código e manutenção).
"""
import html
import math
import re

# As categorias que a IA pode usar nas hashtags. Fora desta lista, nenhuma.
HASHTAGS = (
    "#RoupasFemininas", "#SapatosFemininos", "#CelularesEDispositivos", "#AcessoriosParaVeiculos", "#Relogios",
    "#AlimentosEBebidas", "#CasaEDecoracao", "#SapatosMasculinos", "#EsportesELazer", "#BolsasMasculinas",
    "#BolsasFemininas", "#RoupasPlusSize", "#ModaInfantil", "#Eletrodomesticos", "#Motocicletas",
    "#AnimaisDomesticos", "#CamerasEDrones", "#Beleza", "#AcessoriosDeModa", "#BrinquedosEHobbies", "#Papelaria",
    "#LivrosERevistas", "#RoupasMasculinas", "#Automoveis", "#MaeEBebe", "#ComputadoresEAcessorios", "#Saude",
    "#ViagensEBagagens", "#JogosEConsoles", "#Audio",
)


# Duas linhas: o nome do produto com um emoji no fim (em todos os robôs, Autorais
# inclusive: DECISOES.md, Vídeos Autorais e contas do pool) e as hashtags da lista. O
# exemplo do organizador de sacos evita a categoria pela palavra ("saco" virar bolsa).
PROMPT_NOME_E_HASHTAGS = (
    "Assista ao vídeo INTEIRO e identifique qual é o produto demonstrado. "
    "Sua resposta deve conter EXATAMENTE duas linhas.\n"
    "Na primeira linha, escreva APENAS o nome do produto acompanhado de um emoji correspondente no final "
    "(Exemplo: Tênis Casual Feminino 👟).\n"
    "Na segunda linha, inclua as hashtags correspondentes aos setores do produto. IMPORTANTE: Se utilizar mais "
    "de uma hashtag, separe-as APENAS com espaços em branco, NUNCA utilize vírgulas.\n"
    "REGRA DE CONTEXTO: Categorize o produto baseando-se estritamente na sua utilidade prática e ambiente de uso. "
    "É terminantemente proibido utilizar atalhos semânticos ou associações literais de palavras (exemplo prático: "
    "um organizador de sacos plásticos de cozinha pertence a #CasaEDecoracao e NUNCA a #BolsasFemininas, pois não "
    "é um acessório de moda).\n"
    "REGRA ABSOLUTA: Você só pode escolher as hashtags desta lista exata, podendo combinar mais de uma se "
    f"aplicável: {', '.join(HASHTAGS)}.\n"
    "É estritamente proibido criar textos de vendas, descrições, inventar novas hashtags, usar gatilhos mentais "
    "ou adicionar frases de encerramento."
)


def separar_nome_e_hashtags(texto_ia):
    """(nome, hashtags) da resposta da IA: a 1ª linha e o resto. Hashtags vazias se vier uma linha só."""
    linhas = (texto_ia or "").split("\n")
    nome = linhas[0].strip()
    hashtags = "\n".join(linhas[1:]).strip() if len(linhas) > 1 else ""
    return nome, hashtags


def montar_legenda(nome, link, hashtags="", numeros=""):
    """
    A legenda em HTML: nome em negrito, o link de afiliado e as hashtags em itálico; com numeros (linhas_para_escolher, só
    no Viral), as linhas dele logo embaixo do nome.
    Nome e hashtags vão escapados: um "&" ou "<" vindo da IA quebraria o HTML e o post.
    """
    legenda = f"<b>{html.escape(nome)}</b>" + (f"\n{html.escape(numeros)}" if numeros else "")
    legenda += f"\n\n🔗 <b>Link do Produto:</b>\n{link}"
    if hashtags:
        legenda += f"\n\n<i>{html.escape(hashtags)}</i>"
    return legenda


def legenda_grupo_publico(credito, nome, link_shopee=None, link_tiktok=None, hashtags=""):
    """
    O padrão dos vídeos do Grupo Público, igual para quem posta (o membro pelo painel, o
    Rafael nos reposts dos Autorais e o parceiro): o crédito de quem postou, o nome do
    produto, um bloco por plataforma com o rótulo (Shopee primeiro, TikTok depois) e as
    hashtags. A parte que falta (sem crédito, sem nome, sem um dos links) não aparece.
    O crédito já vem em HTML (o @ ou o nome clicável); nome e hashtags são escapados.
    Decisão do Rafael: DECISOES.md, Grupo Público e Achadinhos.
    """
    partes = []
    if credito:
        partes.append(f"👤 Vídeo enviado por: {credito}")
    if nome:
        partes.append(f"<b>{html.escape(nome)}</b>")
    if link_shopee:
        partes.append(f"🔶 <b>SHOPEE</b> 🔶\n🔗 Link do Produto:\n{link_shopee}")
    if link_tiktok:
        partes.append(f"⬛ <b>TIKTOK</b> ⬛\n🔗 Link do Produto:\n{link_tiktok}")
    if hashtags:
        partes.append(f"<i>{html.escape(hashtags)}</i>")
    return "\n\n".join(partes)


def legenda_da_ia(texto_ia, link, numeros=""):
    """A legenda a partir da resposta da IA (nome na 1ª linha, hashtags no resto), com os numeros do produto embaixo do nome."""
    nome, hashtags = separar_nome_e_hashtags(texto_ia)
    return montar_legenda(nome, link, hashtags, numeros)


def legenda_so_link(link):
    """Sem o nome da IA: só o link de afiliado, com o rótulo."""
    return f"🔗 <b>Link do Produto:</b>\n{link}"


# O nome que vai no lugar do produto quando a IA não responde (Autorais). Quem lê a
# legenda depois (o assistente da Shopee Vídeo) trata esse nome como "sem nome".
NOME_SEM_IA = "Vídeo do Produto"


def legenda_sem_nome(link):
    """Sem a IA, nos Autorais: o nome genérico em negrito e o link."""
    return f"<b>{NOME_SEM_IA}</b> 🛍️\n\n🔗 <b>Link do Produto:</b>\n{link}"


def nome_da_legenda(legenda):
    """
    O nome do produto em texto puro, lido do negrito da legenda ("&amp;" volta a ser "&").
    Vazio se não houver negrito ou se for o nome genérico de quando a IA não respondeu.
    """
    achado = re.search(r"<b>(.*?)</b>", legenda or "")
    nome = html.unescape(re.sub(r"<[^>]+>", "", achado.group(1))).strip() if achado else ""
    return "" if nome in ("", NOME_SEM_IA) else nome


def hashtags_da_legenda(legenda):
    """
    As hashtags que a legenda já leva (o itálico de montar_legenda), em texto puro e
    separadas por espaço; vazio se não houver. O repost dos Autorais no Grupo Público
    repete as categorias que a IA escolheu para o vídeo (DECISOES.md, Grupo Público e Achadinhos).
    """
    for trecho in reversed(re.findall(r"<i>(.*?)</i>", legenda or "", re.S)):
        tags = [p for p in html.unescape(re.sub(r"<[^>]+>", "", trecho)).split() if p.startswith("#")]
        if tags:
            return " ".join(tags)
    return ""


# --- O padrão do Canal Afiliados ---

# A nota e os vendidos do produto no post do Canal Afiliados, como prova de que
# outras pessoas já compraram (P326 2): só no anúncio com a nota e os vendidos do anúncio bom do
# robô da Shopee Vídeo (P309 1).
NOTA_DA_PROVA = 4.5
VENDIDOS_DA_PROVA = 100


def prova_do_produto(numeros):
    """
    "⭐ 4,8 · 18 mil vendidos" para os (nota, vendidos) da API de afiliado; vazio sem os números ou com a nota abaixo
    de NOTA_DA_PROVA ou os vendidos abaixo de VENDIDOS_DA_PROVA. Os dois vão cortados, nunca para cima: a nota 4,96
    fica 4,9 e os 18.900 vendidos ficam 18 mil.
    """
    try:
        nota, vendidos = float(numeros[0]), int(numeros[1])
    except (TypeError, ValueError, IndexError, KeyError):
        return ""
    if nota < NOTA_DA_PROVA or vendidos < VENDIDOS_DA_PROVA:
        return ""
    # A folga: 4.8 guardado como 4.7999999 não pode virar 4,7.
    nota = math.floor(nota * 10 + 1e-6) / 10
    return f"⭐ {nota:.1f}".replace(".", ",") + f" · {_vendidos_por_extenso(vendidos)} vendidos"


def linhas_para_escolher(produto):
    """
    As linhas com que o afiliado escolhe um vídeo do Viral: quanto o produto paga por venda num vídeo da Shopee Vídeo, em reais e em %,
    e a prova_do_produto. O produto é o da API (preco, comissao em %, nota e vendas); a linha sem o número dela não aparece.
    Decisão do Claude pela P449 1: DECISOES.md, Canal Viral (Espião).
    """
    produto, linhas = produto or {}, []
    porcento = float(produto.get("comissao") or 0)
    valor = float(produto.get("preco") or 0) * porcento / 100
    if valor >= 0.01:
        linhas.append(f"💰 Paga uns R$ {valor:.2f} por venda na Shopee Vídeo ({porcento:g}%)".replace(".", ","))
    prova = prova_do_produto((produto.get("nota"), produto.get("vendas")))
    return "\n".join(linhas + ([prova] if prova else []))


def _vendidos_por_extenso(vendidos):
    """350, "1,5 mil", "18 mil", "1,2 milhão", "3 milhões": como o app mostra, sem arredondar para cima."""
    if vendidos < 1000:
        return str(vendidos)
    if vendidos < 1_000_000:
        return f"{_sem_zero(vendidos // 100 / 10 if vendidos < 10_000 else vendidos // 1000)} mil"
    milhoes = vendidos // 100_000 / 10
    return f"{_sem_zero(milhoes)} {'milhão' if milhoes < 2 else 'milhões'}"


def _sem_zero(numero):
    """O número com uma casa e a vírgula, sem o ",0": 1.5 dá "1,5" e 18 dá "18"."""
    texto = f"{numero:.1f}".replace(".", ",")
    return texto[:-2] if texto.endswith(",0") else texto


# Os posts do Canal Afiliados (o canal principal, Acervo Afiliados Shopee): o título "Vídeo
# N | 📦 Item: ..." numa linha, uma linha divisória e o bloco de cada plataforma (o link do
# vídeo, o texto de apoio e os links dos produtos numerados). O mesmo no Criar Postagem 📝
# e nos vídeos do robô da Shopee Vídeo. Decisão do Rafael (28/10, P64, com o vídeo das
# postagens do canal): DECISOES.md, Canal principal.
LINHA_DO_CANAL = "━━━━━━━━━━━━━━━"
APOIO_LONGO = ("<i>(💡 O nosso grupo é 100% gratuito. Para nos ajudar a continuar trazendo conteúdos, por "
               "favor, clique no link do vídeo acima, assista, curta, comente e siga o perfil! Isso nos ajuda "
               "muito!)</i>\n\n")
APOIO_CURTO = "<i>(💡 Grupo 100% gratuito. Curta e comente nos vídeos para ajudar!)</i>\n\n"
APOIO_RODAPE = "\n<i>(💡 Grupo 100% gratuito. Curta e comente nos vídeos para ajudar!)</i>"
# O limite da legenda de um vídeo no Telegram.
LIMITE_DA_LEGENDA = 1024
# O item que vem do nome do produto (sem a resposta da IA) fica até este tamanho.
TAMANHO_DO_ITEM = 60


def prompt_do_item(numero):
    """O pedido à IA do título do post do canal, vendo o vídeo: "Vídeo N" e "📦 Item: ..."."""
    return (
        f"Assista ao vídeo INTEIRO para identificar o produto ou kit principal. "
        f"Sua resposta deve conter EXATAMENTE duas linhas. "
        f"Na primeira linha, escreva estritamente: 'Vídeo {numero}'. "
        f"Na segunda linha, escreva '📦 Item: ' seguido do nome do produto ou kit identificado. "
        f"Exemplo de saída esperada:\n"
        f"Vídeo {numero}\n"
        f"📦 Item: Kit Dove Reconstrução\n"
        f"Não adicione nenhuma outra palavra, ponto final extra ou descrição."
    )


def titulo_do_item(resposta_ia, numero, produto=""):
    """
    O título do post do canal ("Vídeo N" e "📦 Item: ..." em duas linhas), com o item da
    resposta da IA. Sem ela, ou fora do formato, o item é o nome do produto, até
    TAMANHO_DO_ITEM caracteres sem cortar palavra (sem nome, o genérico NOME_SEM_IA).
    """
    achado = re.search(r"📦\s*Item:\s*(.+)", resposta_ia or "")
    item = achado.group(1).strip() if achado else ""
    if not item:
        palavras, item = (produto or "").split(), ""
        for palavra in palavras:
            if len(f"{item} {palavra}".strip()) > TAMANHO_DO_ITEM:
                break
            item = f"{item} {palavra}".strip()
        item = item or NOME_SEM_IA
    return f"Vídeo {numero}\n📦 Item: {item}"


def legenda_do_canal(titulo, shopee=None, tiktok=None, apoio=APOIO_LONGO, rodape=False, destaque="", provas=None,
                     cupom=""):
    """
    A legenda de um post do Canal Afiliados. shopee e tiktok: (link do vídeo, [links dos
    produtos]) de cada plataforma, ou None. O título vai numa linha só (as quebras viram
    " | ") e escapado; com rodape=True, o texto de apoio vai uma vez só, no fim. destaque: a
    prova do produto principal, embaixo do título; provas: a de cada link dos produtos da
    Shopee, na ordem deles, ao lado do link (P326 2; a vazia não aparece). cupom: a linha do
    preço com o cupom do vídeo, logo embaixo do link do vídeo da Shopee (P338 1).
    """
    titulo_limpo = html.escape((titulo or "").replace("\n", " | "), quote=False)
    legenda = f"<b>{titulo_limpo}</b>\n" + (f"{destaque}\n" if destaque else "") + f"\n{LINHA_DO_CANAL}\n\n"
    if shopee:
        legenda += _bloco_do_canal("🔶 <b>SHOPEE VÍDEO</b> 🔶", shopee, apoio, rodape, provas, cupom)
        legenda += f"\n{LINHA_DO_CANAL}\n\n" if tiktok else "\n"
    if tiktok:
        legenda += _bloco_do_canal("⬛ <b>TIKTOK</b> ⬛", tiktok, apoio, rodape) + "\n"
    if rodape:
        legenda += apoio
    return legenda


def _bloco_do_canal(cabecalho, plataforma, apoio, rodape, provas=None, cupom=""):
    # Os links também escapados: o link copiado de um post pode trazer "&" nos parâmetros.
    link_do_video, links = plataforma
    provas = list(provas or [])
    bloco = f"{cabecalho}\n\n🎬 Link do Vídeo:\n{html.escape(link_do_video or '', quote=False)}\n"
    if cupom:
        bloco += f"{html.escape(cupom, quote=False)}\n"
    if not rodape:
        bloco += apoio
    if links:
        bloco += "🔗 Links dos Produtos:\n" + "".join(
            f"👉 {n}º: {html.escape(link, quote=False)}"
            + (f" ({provas[n - 1]})" if n <= len(provas) and provas[n - 1] else "") + "\n"
            for n, link in enumerate(links, 1))
    return bloco


def legenda_do_canal_que_cabe(titulo, shopee=None, tiktok=None, provas=None, cupom=""):
    """
    A legenda do canal que cabe nos LIMITE_DA_LEGENDA caracteres do Telegram, nos níveis do
    canal: o texto de apoio longo, o curto e só um rodapé. Com as provas dos produtos (P326 2;
    a do 1º vai embaixo do título), depois do rodapé vêm a legenda sem as dos links e a sem
    nenhuma. Com a linha do cupom (P338 1), ela vai em todos esses níveis, e só o último a deixa
    de fora. Devolve (legenda, coube); sem caber nem assim, vem a última (com as duas
    plataformas, o Criar Postagem divide em dois posts).
    """
    provas = list(provas or [])
    destaque = provas[0] if provas else ""
    niveis = [(APOIO_LONGO, False, destaque, provas, cupom), (APOIO_CURTO, False, destaque, provas, cupom),
              (APOIO_RODAPE, True, destaque, provas, cupom)]
    if any(provas):
        niveis += [(APOIO_RODAPE, True, destaque, None, cupom), (APOIO_RODAPE, True, "", None, cupom)]
    if cupom:
        niveis.append((APOIO_RODAPE, True, "", None, ""))
    for apoio, rodape, com_destaque, com_provas, com_cupom in niveis:
        legenda = legenda_do_canal(titulo, shopee, tiktok, apoio, rodape, com_destaque, com_provas, com_cupom)
        if len(legenda) <= LIMITE_DA_LEGENDA:
            return legenda, True
    return legenda, False


def provas_na_legenda(legenda, provas):
    """
    O que coube da nota e dos vendidos (P326 2) na legenda do canal, para o registro do post contar só números: (a do
    1º produto embaixo do título, quantas ao lado dos links, quantos produtos tinham os números).
    """
    provas = list(provas or [])
    linhas = (legenda or "").split("\n")
    no_titulo = bool(provas and provas[0]) and len(linhas) > 1 and linhas[1] == provas[0]
    nos_links = sum(1 for linha in linhas if linha.startswith("👉 ") and "(⭐ " in linha)
    return no_titulo, nos_links, sum(1 for prova in provas if prova)

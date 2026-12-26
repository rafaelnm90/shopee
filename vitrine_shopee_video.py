"""
A vitrine do afiliado da conta da Shopee Vídeo (pedido do Rafael de 15/12/2026, P406 1).

O robô da Shopee Vídeo mantém a Vitrine do Afiliado (Eu → Criadores & Afiliados → Conta → Vitrine do Afiliado): entra o
produto de cada vídeo postado, pelo robô ou pelo Rafael com o Postei ✅ do modo assistente, e até MAIS_VENDIDOS_POR_DIA
por dia da lista dos mais vendidos que o robô já lê (P324 1), com nota e vendidos mínimos; cada um com o nome curto do
cartão do vídeo (P265 1) e nas categorias que a IA escolhe entre as da vitrine (mais de uma quando cabe; uma nova só
quando nenhuma serve, larga e no padrão emoji + nome); e o produto que sumiu da Shopee (P364 1) sai.

Aqui fica a parte sem o celular: o que entra e o que sai, a categoria pela IA e o que já está na vitrine (a chave
CHAVE_DA_VITRINE, com os ids, os nomes e as categorias, só no banco). Os toques ficam no robo_shopee_video
(atualizar_a_vitrine), pelo caminho da Central de Ajuda do Afiliado (Gerenciamento de Produtos → Adicionar Produto →
Adicionar por Link de Importação), nunca pelo Compartilhe para Ganhar.

Decisão do Rafael (17/12/2026, P406 1): DECISOES.md, Shopee Vídeo.
"""
import json
import logging
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime

import db
import postador_shopee_video as ps
from fuso import fuso_horario

logger = logging.getLogger(__name__)

CHAVE_DA_VITRINE = "shopee_video_vitrine"
# Os produtos postados entram a partir do dia da resposta da P406: os de antes encheriam a vitrine de uma vez.
INICIO_DA_VITRINE = "2026-12-17 00:00:00"
MAIS_VENDIDOS_POR_DIA = 3
NOTA_MINIMA = 4.5
VENDIDOS_MINIMOS = 100
# O app aceita até 20 letras no nome da categoria e até 100 no do produto (o mapa de 17/12/2026).
LETRAS_DA_CATEGORIA = 20
LETRAS_DO_NOME = 100
# Por vez, no máximo estes produtos: na vez do curso, o celular volta logo às aulas, e os que sobram vão na seguinte.
POR_VEZ = 6
# O produto que não entrou em tantas vezes fica de fora (o registro diz quantos).
TENTATIVAS = 3
# O produto que entrou sem categoria (a IA sem resposta: o crédito da chave do Google acabou em 17/12/2026, e os
# produtos do dia entraram sem ela) ganha as categorias numa vez seguinte, pelo lápis dele, até SEM_CATEGORIA_POR_VEZ por
# vez, os mais antigos primeiro (relato do Rafael de 18/12/2026, às 10:43). O que a IA respondeu sem categoria, ou cuja
# categoria não ficou marcada, em TENTATIVAS vezes, fica como está, para não tomar sempre o lugar dos outros.
SEM_CATEGORIA_POR_VEZ = 4
# Origem de cada produto, para o registro e o checkup.
DO_ROBO, DO_ASSISTENTE, DOS_MAIS_VENDIDOS = "post do robô", "Postei ✅", "mais vendidos"


def agora_br(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(agora=None):
    return agora_br(agora).strftime("%Y-%m-%d %H:%M:%S")


# O total de vídeos do Perfil, que o app escreve embaixo do nome no alto da página da vitrine ("1261 Shopee Vídeo"): o Rafael
# mostrou onde fica (vídeo dele de 25/12/2026, às 22h29), e o número bateu com a grade contada um a um às 21h12. O robô o anota
# uma vez por dia (robo_shopee_video.anotar_o_total_de_videos): o total que cai sem o robô apagar nada diz que um vídeo saiu do
# ar, e o checkup avisa. DECISOES.md, Shopee Vídeo.
CHAVE_DO_TOTAL = "shopee_video_total_de_videos"
DIAS_DO_TOTAL = 60
TOTAL_DE_VIDEOS = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+) Shopee V[ií]deos?", re.I)


def total_de_videos(lista):
    """O total de vídeos do Perfil na página da vitrine (os elementos da tela), ou None sem ele."""
    achado = next((achado for achado in (TOTAL_DE_VIDEOS.fullmatch(" ".join(el["texto"].split())) for el in lista) if achado), None)
    return int(achado.group(1).replace(".", "")) if achado else None


def guardar_o_total(total, agora=None):
    """O total de hoje, no lugar do que já havia do dia; ficam os últimos DIAS_DO_TOTAL dias lidos."""
    momento = agora_br(agora)

    def anotar(guardado):
        dias = guardado.setdefault("dias", {})
        dias[momento.strftime("%Y-%m-%d")] = {"videos": total, "em": _momento(momento)}
        for dia in sorted(dias)[:-DIAS_DO_TOTAL]:
            del dias[dia]
    db.atualizar_config(CHAVE_DO_TOTAL, anotar)


def totais_de_videos():
    """{dia: {"videos", "em"}} dos totais já lidos."""
    return (db.ler_config(CHAVE_DO_TOTAL, {}) or {}).get("dias") or {}


def ler():
    """O que o robô guardou da vitrine: {"produtos": {itemId: {...}}, "categorias", "feita_em", "mais_vendidos",
    "falhas"}."""
    return db.ler_config(CHAVE_DA_VITRINE, {}) or {}


def na_vitrine():
    """{itemId: {"nome", "anuncio", "categorias", "origem", "em"}} dos produtos que o robô pôs na vitrine."""
    return dict(ler().get("produtos") or {})


def vitrine_pendente(agora=None):
    """A vez da vitrine de hoje ainda não saiu (uma vez por dia)."""
    return (ler().get("feita_em") or "")[:10] != _momento(agora)[:10]


def mais_vendidos_de_hoje(agora=None):
    """Quantos da lista dos mais vendidos já entraram hoje."""
    dados = ler().get("mais_vendidos") or {}
    return int(dados.get("quantos") or 0) if dados.get("dia") == _momento(agora)[:10] else 0


def _desistidos():
    return {item for item, vezes in (ler().get("falhas") or {}).items() if int(vezes or 0) >= TENTATIVAS}


def para_entrar(postados, agora=None):
    """
    Os produtos postados que ainda não estão na vitrine, na ordem do post, sem repetir e sem os que já falharam
    TENTATIVAS vezes: postados = [{"item", "nome", "origem", "postado_em"}] (o nome curto do cartão do vídeo, ou vazio
    quando o robô ainda não o tem). Só os postados desde INICIO_DA_VITRINE.
    """
    dentro, fora, vistos, lista = na_vitrine(), _desistidos(), set(), []
    for produto in sorted(postados, key=lambda p: p.get("postado_em") or ""):
        item = str(produto.get("item") or "")
        if (not item.isdigit() or item in dentro or item in fora or item in vistos
                or (produto.get("postado_em") or "") < INICIO_DA_VITRINE):
            continue
        vistos.add(item)
        lista.append(dict(produto, item=item))
    return lista


def mais_vendidos_que_servem(ofertas, agora=None):
    """
    As ofertas da API dos produtos da lista dos mais vendidos ([{"itemId", "productName", "productLink", "ratingStar",
    "sales"}]) que podem entrar hoje: nota e vendidos mínimos, fora da vitrine, sem repetir, até o que falta para
    MAIS_VENDIDOS_POR_DIA no dia.
    """
    faltam = MAIS_VENDIDOS_POR_DIA - mais_vendidos_de_hoje(agora)
    dentro, fora, lista = na_vitrine(), _desistidos(), []
    for oferta in ofertas:
        item = str(oferta.get("itemId") or "")
        if faltam <= len(lista):
            break
        if not item.isdigit() or item in dentro or item in fora or any(p["item"] == item for p in lista):
            continue
        try:
            nota, vendidos = float(oferta.get("ratingStar") or 0), int(oferta.get("sales") or 0)
        except (TypeError, ValueError):
            continue
        if nota >= NOTA_MINIMA and vendidos >= VENDIDOS_MINIMOS and oferta.get("productLink"):
            lista.append({"item": item, "nome": "", "anuncio": oferta.get("productName") or "",
                          "link": oferta["productLink"], "origem": DOS_MAIS_VENDIDOS})
    return lista


def _simples(texto):
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", texto).strip()


def mesmo_produto(nome_da_lista, nome_da_oferta):
    """O nome da lista dos mais vendidos (cortado na tela) é o começo do nome da oferta da API?"""
    lista, oferta = _simples(nome_da_lista).rstrip(" ."), _simples(nome_da_oferta)
    return bool(lista) and len(lista) >= 12 and oferta.startswith(lista[:40])


def para_sair(sumidos):
    """Os produtos da vitrine que sumiram da Shopee (os itemId de sumidos, da conferência da P364 1)."""
    dentro = na_vitrine()
    return [dict(dentro[item], item=item) for item in sorted(set(map(str, sumidos or ())) & set(dentro))]


def letras_no_app(texto):
    """O tamanho do texto como o contador do app conta: cada emoji de fora do plano básico vale 2."""
    return sum(2 if ord(c) > 0xFFFF else 1 for c in texto or "")


def motivo_da_nova(nome):
    """Por que a categoria nova não serve, em palavras fixas; "" quando serve (categoria_valida)."""
    nome = re.sub(r"\s+", " ", str(nome or "")).strip()
    if not nome or " " not in nome:
        return "falta o emoji e o nome"
    emoji, resto = nome.split(" ", 1)
    if any(ch.isalnum() for ch in emoji):
        return "não começa por um emoji"
    if not any(ch.isalpha() for ch in resto):
        return "falta o nome depois do emoji"
    if letras_no_app(nome) > LETRAS_DA_CATEGORIA:
        return f"passa de {LETRAS_DA_CATEGORIA} letras no contador do app"
    return ""


def categoria_valida(nome):
    """A categoria nova: começa por um emoji, tem um nome depois dele e cabe nas LETRAS_DA_CATEGORIA do app."""
    nome = re.sub(r"\s+", " ", str(nome or "")).strip()
    if not nome or letras_no_app(nome) > LETRAS_DA_CATEGORIA or " " not in nome:
        return ""
    emoji, resto = nome.split(" ", 1)
    if any(ch.isalnum() for ch in emoji) or not any(ch.isalpha() for ch in resto):
        return ""
    return nome


PROMPT_DA_CATEGORIA = """Você organiza a vitrine de afiliado de uma conta da Shopee, com os produtos em categorias.

Produto: {produto}
Categorias que já existem na vitrine (uma por linha):
{categorias}

Escolha em quais categorias que JÁ EXISTEM o produto se encaixa. Pode ser mais de uma, quando ele se encaixa de verdade
em mais de uma. Só quando nenhuma serve, crie UMA categoria nova.

Regras da categoria nova:
- larga, para caber muitos produtos parecidos (ex.: "👗 Roupas", "🏠 Casa e Decoração", "🍳 Cozinha", "🐶 Pet Shop");
- nunca pela cor, pelo tamanho, pelo modelo ou pela marca (nunca "Vestido azul", "Vestido verde");
- sempre um emoji, um espaço e o nome; o nome, sem o emoji, com no máximo {letras} letras, contando os espaços
  (ex.: "🍳 Cozinha", "👓 Óculos").

Responda só com um JSON, sem nada antes ou depois:
{{"categorias": ["nome exato de cada categoria existente que serve"], "nova": "emoji e nome da nova, ou vazio"}}"""


def sem_os_pontos(nome):
    """O nome da categoria como a IA o vê: sem o ".." que a leitura da tela põe no lugar do emoji."""
    return re.sub(r"\s+", " ", str(nome or "").replace("..", " ")).strip()


# O nome da categoria nova, sem o emoji (2 letras no contador do app) e o espaço depois dele.
LETRAS_DO_NOME_DA_CATEGORIA = LETRAS_DA_CATEGORIA - 3


def pedido_da_categoria(produto, existentes, recusada=""):
    """O pedido à IA; recusada: a categoria nova da resposta anterior, fora da regra, para ela escrever outra."""
    nomes = [sem_os_pontos(nome) for nome in existentes or ()]
    pedido = PROMPT_DA_CATEGORIA.format(produto=produto, letras=LETRAS_DO_NOME_DA_CATEGORIA,
                                        categorias="\n".join(nomes) if nomes else "(nenhuma ainda)")
    if recusada:
        pedido += (f"\n\nNa resposta anterior, a categoria nova \"{recusada}\" não serve: "
                   f"{motivo_da_nova(recusada)}. Escreva outra, seguindo as regras.")
    return pedido


def _json_da_resposta(resposta):
    achado = re.search(r"\{.*\}", str(resposta or ""), re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else {}
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


def ler_a_categoria(resposta, existentes):
    """
    (as existentes escolhidas, a nova) da resposta da IA: só os nomes que existem de verdade (o emoji e os espaços
    não contam na comparação), e a nova só quando nenhuma existente serve e ela é válida (categoria_valida).
    """
    dados = _json_da_resposta(resposta)
    pelo_simples = {_simples(nome): nome for nome in existentes or ()}
    escolhidas = []
    for nome in dados.get("categorias") or []:
        existente = pelo_simples.get(_simples(nome))
        if existente and existente not in escolhidas:
            escolhidas.append(existente)
    nova = "" if escolhidas else categoria_valida(dados.get("nova"))
    if nova and _simples(nova) in pelo_simples:
        escolhidas, nova = [pelo_simples[_simples(nova)]], ""
    return escolhidas, nova


async def categorias_pela_ia(produto, existentes):
    """
    (as existentes escolhidas, a nova, o porquê sem categoria) pela IA (ler_a_categoria). A nova fora da regra
    (motivo_da_nova) volta à IA uma vez, com o motivo. O porquê, em palavras fixas para o registro: "" com categoria.
    """
    import api_gemini
    recusada = ""
    for _ in range(2):
        try:
            resposta = await api_gemini.gerar_texto_gemini(pedido_da_categoria(produto, existentes, recusada))
        except Exception as e:
            logger.warning(f"⚠️ [Vitrine] A IA não respondeu a categoria: {type(e).__name__}")
            return [], "", f"a IA não respondeu ({type(e).__name__})"
        if resposta is None:
            # Nenhum modelo da cascata respondeu (a chave sem crédito ou sem cota): como a falha acima, para a vez
            # seguinte não contar a tentativa do produto que ficou sem categoria (robo._categorias_depois).
            return [], "", "a IA não respondeu (nenhum modelo)"
        escolhidas, nova = ler_a_categoria(resposta, existentes)
        if escolhidas or nova:
            return escolhidas, nova, ""
        dados = _json_da_resposta(resposta)
        recusada = re.sub(r"\s+", " ", str(dados.get("nova") or "")).strip()
        if not dados:
            return [], "", "a resposta da IA sem o JSON"
        if not recusada:
            return [], "", "a IA não escolheu nenhuma"
    return [], "", f"a nova da IA {motivo_da_nova(recusada) or 'fora da regra'}"


def nome_na_vitrine(nome, anuncio):
    """O nome do produto na vitrine: o nome curto do cartão do vídeo ou, sem ele, o do anúncio, no limite do app."""
    return re.sub(r"\s+", " ", str(nome or anuncio or "")).strip()[:LETRAS_DO_NOME].strip()


def anotar_entrada(produto, categorias, agora=None):
    """O produto entrou na vitrine (com o nome e as categorias com que ficou)."""
    momento = _momento(agora)

    def guardar(dados):
        produtos = dict(dados.get("produtos") or {})
        produtos[str(produto["item"])] = {"nome": produto.get("nome") or "", "anuncio": produto.get("anuncio") or "",
                                          "categorias": list(categorias), "origem": produto.get("origem") or "",
                                          "em": momento}
        dados["produtos"] = produtos
        (dados.get("falhas") or {}).pop(str(produto["item"]), None)
        if produto.get("origem") == DOS_MAIS_VENDIDOS:
            hoje = momento[:10]
            antes = dados.get("mais_vendidos") or {}
            dados["mais_vendidos"] = {"dia": hoje, "quantos": (antes.get("quantos") or 0) + 1
                                      if antes.get("dia") == hoje else 1}
    db.atualizar_config(CHAVE_DA_VITRINE, guardar)


def sem_categoria():
    """Os produtos da vitrine sem categoria ([{"item", "nome", "anuncio", ...}]), os mais antigos primeiro."""
    lista = [dict(dados, item=item) for item, dados in na_vitrine().items()
             if not dados.get("categorias") and int(dados.get("tentativas_da_categoria") or 0) < TENTATIVAS]
    return sorted(lista, key=lambda produto: produto.get("em") or "")[:SEM_CATEGORIA_POR_VEZ]


def anotar_tentativa_da_categoria(item):
    """Mais uma vez em que o produto sem categoria continuou sem ela, com a resposta da IA (TENTATIVAS)."""
    def guardar(dados):
        produto = (dados.get("produtos") or {}).get(str(item))
        if produto is not None:
            produto["tentativas_da_categoria"] = int(produto.get("tentativas_da_categoria") or 0) + 1
    db.atualizar_config(CHAVE_DA_VITRINE, guardar)


def anotar_as_categorias_do_produto(item, categorias):
    """As categorias com que ficou o produto que tinha entrado sem elas."""
    def guardar(dados):
        produto = (dados.get("produtos") or {}).get(str(item))
        if produto is not None:
            produto["categorias"] = list(categorias)
    db.atualizar_config(CHAVE_DA_VITRINE, guardar)


def anotar_saida(item):
    """O produto saiu da vitrine."""
    db.atualizar_config(CHAVE_DA_VITRINE, lambda dados: (dados.get("produtos") or {}).pop(str(item), None))


def anotar_falha(item):
    """Mais uma vez em que o produto não entrou (com TENTATIVAS, ele fica de fora)."""
    def guardar(dados):
        falhas = dict(dados.get("falhas") or {})
        falhas[str(item)] = int(falhas.get(str(item)) or 0) + 1
        dados["falhas"] = falhas
    db.atualizar_config(CHAVE_DA_VITRINE, guardar)


def anotar_categorias(categorias):
    """As categorias que a vitrine tem agora (lidas na tela)."""
    db.atualizar_config(CHAVE_DA_VITRINE, lambda dados: dados.update(categorias=list(categorias)))


def anotar_resumo(texto, agora=None):
    """O resumo da última vez (só números e motivos fixos do código), para o passo do explorar e o Claude."""
    db.atualizar_config(CHAVE_DA_VITRINE, lambda dados: dados.update(ultima_vez={"em": _momento(agora),
                                                                                 "resumo": texto}))


def anotar_a_vez(agora=None):
    """A vez da vitrine do dia saiu (vitrine_pendente)."""
    db.atualizar_config(CHAVE_DA_VITRINE, lambda dados: dados.update(feita_em=_momento(agora)))


# --- A leitura das telas da vitrine (mapeadas no Motorola em 17/12/2026) ---
# O lugar de cada botão sai da leitura da tela, nunca de um ponto fixo: na mesma noite, a tela do app desceu uns 50 px
# numa das aberturas, e o toque num ponto fixo caiu fora do botão. A leitura da tela devolve cada emoji de fora do
# plano básico como ".." (ps.como_o_android_le): a categoria "🐶 Pet Shop" vem ".. Pet Shop", e os nomes são
# comparados sem o emoji (_simples).
ITENS_DA_CATEGORIA = re.compile(r"^\d+\s+itens?$", re.I)
PRECO_DO_CARTAO = re.compile(r"^R\$\s?\d")
# Os 4 botões quadrados embaixo de cada cartão da aba Produtos (a lixeira, o esconder, o lápis e o subir, da esquerda
# para a direita; no Motorola, 102 x 73 px), de 100 a 320 px abaixo do alto do nome (no Motorola, 175 px).
LARGURA_DO_BOTAO, ALTURA_DO_BOTAO = (80, 130), (50, 100)
BOTOES_ABAIXO_DO_NOME = (100, 320)
TITULO_DA_GESTAO = "Gerenciamento de Produtos"
ABA_DOS_PRODUTOS, ABA_DAS_CATEGORIAS = "Produtos", "Categoria"
ADICIONAR_PRODUTO = "Adicionar Produto"
CRIAR_CATEGORIA = "Criar Categoria"
POR_LINK = "Adicionar por Link de Importação"
ROTULO_DO_LINK = "URL dos Produtos"
ADICIONAR_A_VITRINE = "Adicionar à Vitrine"
ROTULO_DO_NOME = "Nome do Produto"
ROTULO_DA_CATEGORIA = "Categoria"
SALVAR = "Salvar"
SEM_MAIS = "Sem mais"


def _normal(texto):
    return " ".join(str(texto or "").split()).casefold()


def _com_texto(lista, texto):
    """O 1º elemento da tela com esse texto exato (sem caixa nem espaços a mais), ou None."""
    procurado = _normal(texto)
    return next((el for el in lista if _normal(el["texto"]) == procurado), None)


def categorias_na_tela(lista):
    """
    Os nomes das categorias da aba Categoria do Gerenciamento de Produtos na tela, de cima para baixo: o texto logo
    acima de cada "N Itens", na mesma coluna (entre os dois ficam as fotos dos produtos).
    """
    textos = [el for el in lista if el["texto"].strip()]
    nomes = []
    for itens in textos:
        if not ITENS_DA_CATEGORIA.match(itens["texto"].strip()):
            continue
        x1, y1 = itens["caixa"][0], itens["caixa"][1]
        acima = [el for el in textos if el["caixa"][3] <= y1 and y1 - el["caixa"][3] < 400
                 and abs(el["caixa"][0] - x1) < 40 and not ITENS_DA_CATEGORIA.match(el["texto"].strip())]
        if acima:
            nome = max(acima, key=lambda el: el["caixa"][3])["texto"].strip()
            if nome not in nomes:
                nomes.append(nome)
    return nomes


def _eh_botao_do_cartao(el):
    x1, y1, x2, y2 = el["caixa"]
    return (el["clicavel"] and not el["texto"] and not el["descricao"]
            and LARGURA_DO_BOTAO[0] <= x2 - x1 <= LARGURA_DO_BOTAO[1]
            and ALTURA_DO_BOTAO[0] <= y2 - y1 <= ALTURA_DO_BOTAO[1])


def cartoes_na_tela(lista):
    """
    [{"nome", "lixeira", "lapis"}] dos produtos da aba Produtos do Gerenciamento na tela, de cima para baixo: o nome
    (sem o "0" do selo da loja colado) e o centro da lixeira e do lápis, o 1º e o 3º dos 4 botões embaixo do cartão.
    O cartão com os botões fora da tela fica de fora (vem depois de rolar).
    """
    textos = [el for el in lista if el["texto"].strip()]
    botoes = [el for el in lista if _eh_botao_do_cartao(el)]
    cartoes = []
    for preco in textos:
        if not PRECO_DO_CARTAO.match(preco["texto"].strip()):
            continue
        px1, py1 = preco["caixa"][0], preco["caixa"][1]
        acima = [el for el in textos if el["caixa"][3] <= py1 + 5 and py1 - el["caixa"][3] < 60
                 and abs(el["caixa"][0] - px1) < 30 and el is not preco]
        if not acima:
            continue
        nome = max(acima, key=lambda el: el["caixa"][3])
        topo = nome["caixa"][1]
        linha = sorted((b for b in botoes if BOTOES_ABAIXO_DO_NOME[0] <= b["caixa"][1] - topo <= BOTOES_ABAIXO_DO_NOME[1]),
                       key=lambda b: b["caixa"][0])
        if len(linha) != 4:
            continue
        cartoes.append({"nome": ps.sem_o_selo_colado(nome["texto"]).strip(), "lixeira": ps._centro(linha[0]),
                        "lapis": ps._centro(linha[2])})
    return cartoes


def cartao_do_produto(cartoes, produto):
    """O cartão do produto ({"nome", "anuncio"}): pelo nome que a vitrine mostra (o da IA ou o do anúncio)."""
    nomes = [nome for nome in (produto.get("nome"), produto.get("anuncio")) if nome]
    return next((c for c in cartoes for nome in nomes
                 if ps.mesmo_nome(c["nome"], nome) or ps.nome_na_pagina(c["nome"], nome)), None)


def fim_da_lista(lista):
    """O "Sem mais" do fim da lista está na tela?"""
    return _com_texto(lista, SEM_MAIS) is not None


def no_alto_da_lista(lista):
    """A aba Produtos está no alto? O Adicionar Produto é a 1ª linha da lista e sobe com ela."""
    return _com_texto(lista, ADICIONAR_PRODUTO) is not None


# A rodinha do atualizar, que o app põe por cima do alto da lista quando ela é puxada para baixo já no alto: uma imagem
# sem nome, quadrada, no meio da largura (104 x 105 px no Motorola, em cima do Adicionar Produto, 22/12/2026).
LADO_DA_RODINHA = (80, 130)


def atualizando(xml):
    """A lista está sendo atualizada (a rodinha na tela)? Enquanto ela gira, o toque no Adicionar Produto cai nela."""
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return False
    caixas = [(no, ps._limites(no)) for no in raiz.iter("node")]
    meio = max((caixa[2] for _no, caixa in caixas if caixa), default=0) / 2
    for no, caixa in caixas:
        if (not caixa or not no.get("class", "").endswith("ImageView") or no.get("package") == ps.PACOTE_SISTEMA
                or no.get("text") or no.get("content-desc") or no.get("clickable") == "true"):
            continue
        largura, altura = caixa[2] - caixa[0], caixa[3] - caixa[1]
        if (LADO_DA_RODINHA[0] <= largura <= LADO_DA_RODINHA[1] and abs(largura - altura) <= 5
                and abs((caixa[0] + caixa[2]) / 2 - meio) <= 15):
            return True
    return False


def na_gestao(lista, aba=None):
    """A tela é o Gerenciamento de Produtos (na aba pedida: a de Produtos tem o Adicionar Produto, a de Categoria, o
    Criar Categoria), sem uma folha por cima (a de importar ou a Editar Nome do Produto)?"""
    if (_com_texto(lista, TITULO_DA_GESTAO) is None or folha_de_importar(lista) or folha_do_nome(lista)
            or no_formulario(lista)):
        return False
    if aba == ABA_DOS_PRODUTOS:
        return _com_texto(lista, ADICIONAR_PRODUTO) is not None
    if aba == ABA_DAS_CATEGORIAS:
        return _com_texto(lista, CRIAR_CATEGORIA) is not None
    return True


def folha_de_importar(lista):
    """A folha do Adicionar por Link de Importação (o campo URL dos Produtos) está na tela?"""
    return _com_texto(lista, ROTULO_DO_LINK) is not None


def campo_do_link(lista):
    """O campo do link na folha de importar: o EditText logo abaixo do rótulo URL dos Produtos, ou None."""
    rotulo = _com_texto(lista, ROTULO_DO_LINK)
    if not rotulo:
        return None
    return next((el for el in lista if el["classe"] == "EditText" and 0 <= el["caixa"][1] - rotulo["caixa"][3] <= 150),
                None)


# Depois do Adicionar à Vitrine da folha do link, vem a folha Editar Nome do Produto, por cima da lista: o campo com o
# nome do anúncio, o preço, a nota, os vendidos e a taxa, o voltar e o X no alto e outro Adicionar à Vitrine embaixo. O
# produto só entra na vitrine com esse 2º Adicionar à Vitrine (Motorola, 17/12/2026, às 18:35).
EDITAR_NOME_DO_PRODUTO = "Editar Nome do Produto"


def folha_do_nome(lista):
    """A folha Editar Nome do Produto (a de depois do Adicionar à Vitrine da folha do link) está na tela?"""
    return _com_texto(lista, EDITAR_NOME_DO_PRODUTO) is not None


def campo_da_folha_do_nome(lista):
    """O campo do nome na folha Editar Nome do Produto: o EditText logo abaixo do título dela, ou None."""
    titulo = _com_texto(lista, EDITAR_NOME_DO_PRODUTO)
    if not titulo:
        return None
    return next((el for el in lista if el["classe"] == "EditText" and 0 <= el["caixa"][1] - titulo["caixa"][3] <= 150),
                None)


def no_formulario(lista):
    """O formulário do produto (Editar Informações do Produto, ou o Adicionar à Vitrine): o Nome do Produto e o
    Salvar na tela."""
    return _com_texto(lista, ROTULO_DO_NOME) is not None and _com_texto(lista, SALVAR) is not None


# A janela que o app abre por cima do formulário depois do Salvar (Motorola, 19/12/2026, 08:07): "Deseja salvar as
# alterações? Suas mudanças serão aplicadas globalmente a todos os produtos relacionados.", com o Cancelar e o
# Salvar dela. O robô a confirma pelo Salvar da mesma linha do Cancelar, nunca pelo da barra de baixo, que fica
# atrás da janela (licoes_celular.md).
TITULO_DA_JANELA_DE_SALVAR = "Salvar Informações do Produto"


def salvar_da_janela(lista):
    """
    O Salvar da janela de confirmação do formulário (TITULO_DA_JANELA_DE_SALVAR na tela): o da mesma linha do
    Cancelar dela, à direita dele. None sem a janela, sem o Cancelar ou sem esse Salvar.
    """
    if _com_texto(lista, TITULO_DA_JANELA_DE_SALVAR) is None:
        return None
    cancelar = _com_texto(lista, CANCELAR)
    if cancelar is None:
        return None
    _x1, y1, x2, y2 = cancelar["caixa"]
    return next((el for el in lista if _normal(el["texto"]) == _normal(SALVAR)
                 and el["caixa"][1] < y2 and el["caixa"][3] > y1 and el["caixa"][0] >= x2), None)


def campo_do_nome(lista):
    """O campo do nome no formulário do produto: o EditText logo abaixo do rótulo Nome do Produto, ou None."""
    rotulo = _com_texto(lista, ROTULO_DO_NOME)
    if not rotulo:
        return None
    return next((el for el in lista if el["classe"] == "EditText" and 0 <= el["caixa"][1] - rotulo["caixa"][3] <= 150),
                None)


def linha_da_categoria(lista):
    """(o rótulo Categoria do formulário, o texto ao lado dele: as categorias escolhidas ou o convite para escolher)."""
    campo = campo_do_nome(lista)
    rotulos = [el for el in lista if _normal(el["texto"]) == _normal(ROTULO_DA_CATEGORIA)
               and (not campo or el["caixa"][1] > campo["caixa"][3])]
    if not rotulos:
        return None, ""
    rotulo = rotulos[0]
    meio = (rotulo["caixa"][1] + rotulo["caixa"][3]) // 2
    ao_lado = next((el for el in lista if el["texto"].strip() and el is not rotulo
                    and el["caixa"][0] >= rotulo["caixa"][2] - 5 and el["caixa"][1] <= meio <= el["caixa"][3]), None)
    return rotulo, (ao_lado["texto"].strip() if ao_lado else "")


def categorias_escolhidas(texto, categorias):
    """As categorias (da lista) que o texto ao lado do rótulo Categoria mostra, pelo nome sem o emoji."""
    simples = _simples(texto)
    return [nome for nome in categorias if _simples(nome) and _simples(nome) in simples]


# O Escolher o Grupo (o toque na linha Categoria do formulário): uma linha por categoria, com a caixa de marcar à
# esquerda; a marcada tem a imagem do visto dentro da caixa, a vazia, um quadrado que aceita toque (o "checked" do
# Android não muda). O Confirmar de baixo só vale depois de uma mudança. O Adicionar Novo abre a janela Novo Nome do
# Grupo (o campo, Cancelar e Confirmar), que não fecha com a tecla voltar (Motorola, 17/12/2026): sai pelo Cancelar.
ESCOLHER_O_GRUPO = "Escolher o Grupo"
ADICIONAR_NOVO = "Adicionar Novo"
NOVO_NOME_DO_GRUPO = "Novo Nome do Grupo"
CONFIRMAR, CANCELAR = "Confirmar", "Cancelar"


def na_escolha_do_grupo(lista):
    """A tela Escolher o Grupo, sem a janela do nome do grupo novo por cima?"""
    return _com_texto(lista, ESCOLHER_O_GRUPO) is not None and not janela_do_grupo_novo(lista)


def janela_do_grupo_novo(lista):
    """A janela Novo Nome do Grupo está na tela?"""
    return _com_texto(lista, NOVO_NOME_DO_GRUPO) is not None


def campo_do_grupo_novo(lista):
    """O campo da janela Novo Nome do Grupo: o EditText logo abaixo do título dela, ou None."""
    titulo = _com_texto(lista, NOVO_NOME_DO_GRUPO)
    if not titulo:
        return None
    return next((el for el in lista if el["classe"] == "EditText" and 0 <= el["caixa"][1] - titulo["caixa"][3] <= 200),
                None)


def botao_da_janela(lista, texto):
    """O botão (Cancelar ou Confirmar) da janela Novo Nome do Grupo: o de mesmo texto abaixo do título dela."""
    titulo = _com_texto(lista, NOVO_NOME_DO_GRUPO)
    if not titulo:
        return None
    return next((el for el in lista if _normal(el["texto"]) == _normal(texto) and el["caixa"][1] > titulo["caixa"][3]),
                None)


def linhas_do_grupo(xml):
    """
    [{"nome", "marcada", "ponto"}] das categorias do Escolher o Grupo na tela, de cima para baixo: o nome, se a caixa
    está marcada (a imagem do visto dentro dela) e o centro da caixa, onde o toque marca ou desmarca. A linha em que a
    caixa não mostra nem o visto nem o quadrado vazio fica de fora. Lida do retrato da tela inteiro: a imagem do visto
    não tem texto nem toque, e ps.elementos a deixa de fora.
    """
    try:
        raiz = ps.ET.fromstring(xml)
    except ps.ET.ParseError:
        return []
    linhas = []
    for lista in raiz.iter("node"):
        if not lista.get("class", "").endswith("RecyclerView"):
            continue
        for pai in lista.iter("node"):
            filhos = list(pai)
            texto = next((f for f in filhos if f.get("class", "").endswith("TextView") and (f.get("text") or "").strip()),
                         None)
            caixa = next((f for f in filhos if f.get("clickable") == "true"
                          and f.get("class", "").endswith("ViewGroup")), None)
            limites = ps._limites(caixa) if caixa is not None else None
            if texto is None or not limites:
                continue
            dentro = [n for n in caixa.iter("node") if n is not caixa]
            marcada = any(n.get("class", "").endswith("ImageView") for n in dentro)
            vazia = any(n.get("clickable") == "true" for n in dentro)
            if marcada == vazia:
                continue
            x1, y1, x2, y2 = limites
            linhas.append({"nome": texto.get("text").strip(), "marcada": marcada,
                           "ponto": ((x1 + x2) // 2, (y1 + y2) // 2)})
    return linhas


def linha_da_categoria_no_grupo(linhas, nome):
    """A linha do Escolher o Grupo da categoria (pelo nome sem o emoji), ou None."""
    procurado = _simples(nome)
    return next((linha for linha in linhas if procurado and _simples(linha["nome"]) == procurado), None)


# A confirmação da lixeira ainda não foi vista no app: o robô só toca num destes textos, com o Cancelar junto, e a tela
# fica nos casos nas primeiras vezes (P406 1).
BOTOES_DE_EXCLUIR = ("Excluir", "Remover", "Confirmar", "Sim", "Deletar", "Apagar", "OK")


def botao_de_excluir(lista):
    """O botão de confirmar da janela que a lixeira abre (um de BOTOES_DE_EXCLUIR, com o Cancelar), ou None."""
    if _com_texto(lista, CANCELAR) is None:
        return None
    return next((el for texto in BOTOES_DE_EXCLUIR for el in [_com_texto(lista, texto)] if el), None)

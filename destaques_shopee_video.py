"""
Quantos vídeos a página de um produto já mostra em Vídeos em Destaque, o carrossel que fica logo abaixo das avaliações.

No vídeo da estratégia que o Rafael mandou em 16/12/2026 ("qro sem dúvidas implementar isso"), é ali que quem vai comprar vê o
vídeo, e só vale postar em produto com até 5: com mais, quase ninguém chega ao dele. O robô da Shopee Vídeo conta no celular,
nas folgas (robo_shopee_video.contar_os_destaques), os produtos dos próximos vídeos da fonte, e a contagem fica no banco por
uma semana: na escolha do vídeo, no robô e no modo assistente, o produto com lugar vem na frente (robo_shopee_video.
na_ordem_da_escolha), e os passos que o Rafael recebe dizem quantos são (assistente_shopee_video).

Só olha: rola a página do produto e arrasta o carrossel para o lado, sem tocar em vídeo, seta, loja ou compra. O caminho foi
visto no Motorola em 24/12/2026, com a resposta do Rafael à P461: DECISOES.md, Shopee Vídeo.
"""
import time
from datetime import datetime, timedelta

import db
from fuso import fuso_horario

# {"itens": {item: [quantos ou None, o momento]}, "videos": {id do vídeo da fonte: [item, o momento]}}, só ids e números.
CHAVE = "shopee_video_destaques"
POUCOS = 5                          # até tantos, o vídeo dele tem lugar
CONTA_ATE = POUCOS + 1              # com mais um que isso, a conta já diz o que importa
# O lugar na página só vale se alguém passa por ela: o anúncio que quase ninguém compra não ganha a vez por ele. Dos produtos
# que já venderam pelos vídeos do Rafael, o de menos vendidos no anúncio tinha 13 (24/12/2026). DECISOES.md, Shopee Vídeo.
VENDIDOS_PARA_O_LUGAR = 10
DIAS_DA_CONTAGEM = 7                # a página muda: depois disso, conta de novo
HORAS_SEM_CONTAGEM = 24             # o que não deu para contar (ou paga pouco) volta a ser olhado depois disso
COM_LUGAR, SEM_SABER, SEM_LUGAR = 0, 1, 2

# O postador (os toques no celular) é importado dentro das funções: ele importa o modo assistente, que importa este módulo.
# Na página, o título do carrossel e, embaixo dele, os cartões, cada um com um player do app. A loja vem logo depois do
# carrossel: vista sem ele, o produto não tem nenhum vídeo em destaque.
TITULO, LOJA = "vídeos em destaque", "ver loja"
CARTAO = "rn_vod_player_view_with_texture"
PERTO_DO_TITULO = 140               # px entre o pé do título e o alto dos cartões
ROLAGENS_ATE_A_LOJA, ESPERA_DA_ROLAGEM = 9, 1.5
ESPERA_DO_CARROSSEL = 3             # s: ele é a última parte da página a carregar
# O dedo passa pela foto do cartão, acima do play e da legenda, com o cartão longe da barra de baixo (comprar).
DEDO_NO_CARTAO, ATE_ONDE_ARRASTA = 200, 0.8
# O arrasto, em partes da largura: menos de um cartão por vez, para a posição deles dizer sozinha quanto andou.
DE_ONDE, ATE_ONDE = 0.85, 0.5
SEGUNDOS_DO_ARRASTO, ESPERA_DO_ARRASTO = 0.3, 1.2
ARRASTOS_A_MAIS = 3                 # além dos que a conta pede, para o carrossel que anda menos que o dedo
PARADO = 20                         # px: andou menos que isso, chegou ao fim


def _momento(agora=None):
    return (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")


# --- A leitura do carrossel ---

def ler_o_carrossel(xml):
    """
    (o alto dos cartões, [(esquerda, direita, texto)] dos que estão à vista, da esquerda para a direita), ou None sem o
    título na tela. O cartão na borda vem cortado nela.
    """
    import postador_shopee_video as ps
    nos = ps.elementos(xml)
    titulo = next((no for no in nos if no["texto"].strip().casefold() == TITULO), None)
    if not titulo:
        return None
    pe = titulo["caixa"][3]
    caixas = sorted({no["caixa"] for no in nos if no["id"] == CARTAO and 0 <= no["caixa"][1] - pe <= PERTO_DO_TITULO})
    cartoes = []
    for x1, y1, x2, y2 in caixas:
        dentro = [no["texto"] for no in nos if no["texto"] and x1 <= no["caixa"][0] and no["caixa"][2] <= x2
                  and y1 <= no["caixa"][1] and no["caixa"][3] <= y2]
        cartoes.append((x1, x2, dentro[0] if dentro else ""))
    return (caixas[0][1] if caixas else pe), cartoes


def _inteiras(cartoes):
    """[(a esquerda do cartão como se ele estivesse inteiro na tela, o texto)]: o cortado na esquerda conta pela direita."""
    largura = max(x2 - x1 for x1, x2, _texto in cartoes)
    return [(x2 - largura if x1 <= 0 else x1, texto) for x1, x2, texto in cartoes], largura


def quanto_andou(antes, depois, passo):
    """
    Quantos px o carrossel andou entre duas leituras ([(esquerda, texto)]): pelo cartão de mesmo texto nas duas e, sem
    nenhum, pela posição deles, que se repete a cada passo (um arrasto anda menos que um cartão).
    """
    def uma_vez(leitura):
        textos = [texto for _x, texto in leitura if texto]
        return {texto: x for x, texto in leitura if texto and textos.count(texto) == 1}
    de, ate = uma_vez(antes), uma_vez(depois)
    andados = sorted(de[texto] - ate[texto] for texto in de if texto in ate)
    if andados:
        return andados[len(andados) // 2]
    resto = (antes[0][0] - depois[0][0]) % passo
    # Parado, a leitura pode voltar 1 ou 2 px para trás.
    return resto - passo if resto > passo - PARADO // 2 else resto


def _arrastar_o_carrossel(d, y, largura):
    """
    O dedo anda para a esquerda em cima dos cartões e para antes de sair da tela, para o carrossel não seguir sozinho
    (como o cursos_robo.arrastar_sem_embalo).
    """
    de, ate = int(largura * DE_ONDE), int(largura * ATE_ONDE)
    d.swipe_points([(de, y), (ate, y), (ate, y), (ate - 2, y)], SEGUNDOS_DO_ARRASTO)
    time.sleep(ESPERA_DO_ARRASTO)


def contar_no_carrossel(d, tela, ate=CONTA_ATE):
    """
    Quantos cartões o carrossel tem, arrastando para o lado até o último ou até passar de `ate` (aí, o que já viu). A
    posição de cada um diz qual ele é: dois cartões iguais, ou sem texto, não se confundem. None quando a leitura falha.
    """
    import postador_shopee_video as ps
    largura, _altura = d.window_size()
    lido = ler_o_carrossel(tela)
    if not lido or not lido[1]:
        return None
    alto, cartoes = lido
    leitura, cartao = _inteiras(cartoes)
    margem = leitura[0][0]
    passo = min((b[0] - a[0] for a, b in zip(leitura, leitura[1:])), default=cartao)
    total, andou = len(leitura), 0
    for _vez in range(ate + ARRASTOS_A_MAIS):
        cabe_outro = leitura[-1][0] + passo < largura
        if cabe_outro or total >= ate:
            # Com lugar à vista depois do último cartão, não há outro.
            break
        y = alto + DEDO_NO_CARTAO
        if ps.proibido_no_ponto(tela, int(largura * DE_ONDE), y) or ps.proibido_no_ponto(tela, int(largura * ATE_ONDE), y):
            return None
        _arrastar_o_carrossel(d, y, largura)
        tela = d.dump_hierarchy()
        lido = ler_o_carrossel(tela)
        if not lido or not lido[1]:
            return None
        alto, cartoes = lido
        nova, _cartao = _inteiras(cartoes)
        px = quanto_andou(leitura, nova, passo)
        leitura = nova
        if px < PARADO:
            break
        andou += px
        total = max(total, round((andou + leitura[-1][0] - margem) / passo) + 1)
    return total


# --- A página do produto ---

def achar_o_carrossel(d):
    """
    Rola a página completa do produto até os Vídeos em Destaque ficarem num lugar que dá para arrastar. Devolve a tela
    com eles; "" sem nenhum (a loja, que vem depois deles, já apareceu); None quando não deu para saber.
    """
    import postador_shopee_video as ps
    _largura, altura = d.window_size()
    viu_o_titulo = False
    for vez in range(ROLAGENS_ATE_A_LOJA + 1):
        for leitura in range(2):
            tela = d.dump_hierarchy()
            if ps.eh_verificacao(tela):
                return None
            lido = ler_o_carrossel(tela)
            loja = any(no["texto"].strip().casefold() == LOJA for no in ps.elementos(tela))
            if (lido and lido[1]) or not (lido or loja) or leitura:
                break
            # O título sem os cartões, ou a loja sem o título: o carrossel ainda pode estar carregando.
            time.sleep(ESPERA_DO_CARROSSEL)
        if lido and lido[1] and lido[0] + DEDO_NO_CARTAO <= altura * ATE_ONDE_ARRASTA:
            return tela
        viu_o_titulo = viu_o_titulo or bool(lido)
        if loja and not lido:
            return None if viu_o_titulo else ""
        if vez < ROLAGENS_ATE_A_LOJA:
            ps.rolar(d)
            time.sleep(ESPERA_DA_ROLAGEM)
    return None


def contar_na_pagina(d, video, ate=CONTA_ATE):
    """
    (quantos vídeos em destaque o produto tem, "") ou (None, o porquê, só texto fixo), com o link dele já aberto no app:
    abre a página completa (video: {"link", "produto"}), desce até o carrossel e conta. O que passa de `ate` conta como o
    que já foi visto.
    """
    import postador_shopee_video as ps
    ok, resultado, _tela = ps.abrir_pagina_completa(d, video)
    if not ok:
        return None, resultado
    tela = achar_o_carrossel(d)
    if tela is None:
        return None, "não achei os Vídeos em Destaque nem a loja na página"
    quantos = contar_no_carrossel(d, tela, ate) if tela else 0
    return (quantos, "") if quantos is not None else (None, "não li os cartões dos Vídeos em Destaque")


# --- A contagem guardada ---

def _ler():
    guardado = db.ler_config(CHAVE, {}) or {}
    return dict(guardado.get("itens") or {}), dict(guardado.get("videos") or {})


def _desde(agora, **quanto):
    return _momento((agora or datetime.now(fuso_horario)) - timedelta(**quanto))


def _vale(anotado, agora=None):
    """O item já olhado ([quantos, momento]) ainda vale? A contagem, uma semana; o que não deu para contar, um dia."""
    prazo = {"days": DIAS_DA_CONTAGEM} if anotado and anotado[0] is not None else {"hours": HORAS_SEM_CONTAGEM}
    return bool(anotado) and str(anotado[1]) >= _desde(agora, **prazo)


def contagens(agora=None):
    """{item: quantos vídeos em destaque} dos produtos contados há no máximo uma semana."""
    itens, _videos = _ler()
    return {item: anotado[0] for item, anotado in itens.items() if anotado[0] is not None and _vale(anotado, agora)}


def quantos_tem(item, agora=None):
    """Quantos vídeos em destaque o produto tem, pela contagem da semana; None sem ela."""
    return contagens(agora).get(str(item or ""))


def lugar(quantos, vendidos=None):
    """
    COM_LUGAR com até POUCOS vídeos em destaque, SEM_LUGAR com mais, SEM_SABER sem a contagem ou, com os vendidos do anúncio,
    no lugar que não vale nada: o do produto com menos de VENDIDOS_PARA_O_LUGAR.
    """
    if quantos is None or quantos <= POUCOS and vendidos is not None and vendidos < VENDIDOS_PARA_O_LUGAR:
        return SEM_SABER
    return COM_LUGAR if quantos <= POUCOS else SEM_LUGAR


def por_contar(videos, agora=None):
    """Dos próximos vídeos da fonte ([(id, link)]), os que ainda não têm o produto olhado (_vale), sem abrir link nenhum."""
    itens, olhados = _ler()
    return [(ident, link) for ident, link in videos
            if ident not in olhados or (olhados[ident][0] and not _vale(itens.get(olhados[ident][0]), agora))]


def anotar(ident, item, quantos=None, agora=None, contado=True):
    """
    O vídeo da fonte e o produto dele ("" sem produto na API) olhados agora; com contado, também a contagem (None quando
    não deu para contar ou não precisa). O que já passou do prazo sai.
    """
    momento, item = _momento(agora), str(item or "")

    def mudar(guardado):
        itens = {chave: valor for chave, valor in (guardado.get("itens") or {}).items() if _vale(valor, agora)}
        videos = {chave: valor for chave, valor in (guardado.get("videos") or {}).items()
                  if str(valor[1]) >= _desde(agora, days=DIAS_DA_CONTAGEM)}
        videos[ident] = [item, momento]
        if item and contado:
            itens[item] = [quantos, momento]
        guardado.update(itens=itens, videos=videos)
    db.atualizar_config(CHAVE, mudar, {})


def resumo(agora=None):
    """Para o checkup, só números: quantos produtos foram contados na semana e quantos têm lugar para o vídeo dele."""
    achados = list(contagens(agora).values())
    return {"contados": len(achados), "com_lugar": sum(1 for quantos in achados if quantos <= POUCOS),
            "sem_nenhum": sum(1 for quantos in achados if not quantos)}

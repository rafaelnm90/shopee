"""Respostas aos comentários e interação no feed da Shopee Vídeo (interacoes_shopee_video e o robô)."""
import asyncio
from datetime import datetime, timedelta
from xml.sax.saxutils import escape

import pytest

import interacoes_shopee_video as it
import robo_shopee_video as robo
from conftest import inserir
from fuso import fuso_horario

REVISAR = it.revisar            # a de verdade: o conftest a troca pela que não muda nada


def momento(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)


def _el(texto="", desc="", ident="", classe="TextView", caixa=(0, 0, 10, 10), clicavel=False):
    x1, y1, x2, y2 = caixa
    atributos = (f'text="{escape(texto, {chr(34): "&quot;"})}" content-desc="{escape(desc, {chr(34): "&quot;"})}" '
                 f'class="android.widget.{classe}" clickable="{"true" if clicavel else "false"}" package="com.shopee.br"')
    if ident:
        atributos += f' resource-id="com.shopee.br:id/{ident}"'
    return f'<node {atributos} bounds="[{x1},{y1}][{x2},{y2}]"/>'


def _xml(*nos):
    return f'<hierarchy><node class="android.widget.FrameLayout" bounds="[0,0][1080,2400]">{"".join(nos)}</node></hierarchy>'


BARRA = [_el("Live e Vídeo", ident="title", caixa=(430, 2350, 650, 2400), clicavel=True),
         _el("Notificações", ident="title", caixa=(650, 2350, 860, 2400), clicavel=True),
         _el("Eu", ident="title", caixa=(870, 2350, 1080, 2400), clicavel=True),
         _el(ident="sp_bottom_navigation_container", classe="FrameLayout", caixa=(0, 2255, 1080, 2400))]
FILTRO = _el("Lives, Vídeos e Afiliados", caixa=(440, 470, 640, 510), clicavel=True)


def _notificacoes(*linhas, y=600):
    """A lista das Notificações como no Motorola: cada linha com o aviso e a hora embaixo."""
    nos = [_el("Notificações", caixa=(400, 160, 680, 220)), FILTRO]
    for texto in linhas:
        nos += [_el(texto, caixa=(160, y, 1040, y + 60)), _el("Hoje 10:15", caixa=(160, y + 70, 400, y + 100))]
        y += 190
    return _xml(*(nos + BARRA))


def _comentario(nome, texto, y, resposta=False, criador=False, ver="", curtido=False, curtidas=0):
    """
    Um comentário do painel: foto, nome (e o selo), texto, coração (com o número de curtidas
    dentro, quando há), data, Responder (e o "Curtido pelo criador").
    """
    x = 178 if resposta else 84
    nos = [_el(desc="avatar comment item", classe="ImageView", caixa=(x - 40, y - 40, x + 40, y + 40)),
           _el(nome, caixa=(x + 80, y - 30, x + 400, y + 10))]
    if criador:
        nos.append(_el("Criador", caixa=(x + 420, y - 30, x + 520, y + 10)))
    nos += [_el(texto, caixa=(x + 80, y + 30, 1000, y + 80)),
            _el(desc="button comment like", classe="ViewGroup", caixa=(990, y, 1040, y + 50), clicavel=True),
            _el("há 2 horas", caixa=(x + 80, y + 100, x + 250, y + 140)),
            _el("Responder", caixa=(x + 280, y + 100, x + 420, y + 140))]
    if curtidas:
        nos.append(_el(str(curtidas), caixa=(1005, y + 15, 1025, y + 45)))
    if curtido:
        nos.append(_el("Curtido pelo criador", caixa=(x + 450, y + 100, x + 750, y + 140)))
    if ver:
        nos.append(_el(ver, caixa=(x + 80, y + 150, x + 400, y + 190)))
    return nos


def _painel(*comentarios, campo=None):
    """O painel de comentários: o cartão do produto, o título e, embaixo, emojis e o campo."""
    nos = [_el("Vestido Infantil Gatinho Estampado", caixa=(150, 700, 700, 760)), _el("com cupom", caixa=(300, 760, 400, 790)),
           _el("4 Comentários", desc="comments", caixa=(400, 860, 680, 920))]
    for c in comentarios:
        nos += c
    nos += [_el("..", caixa=(40 + 134 * k, 2170, 100 + 134 * k, 2220)) for k in range(8)]
    if campo is None:
        nos += [_el(desc="input add a comment", classe="ViewGroup", caixa=(40, 2290, 930, 2350)),
                _el(desc="send comment", classe="ImageView", caixa=(980, 2290, 1040, 2350))]
    else:
        nos += [_el(campo, desc="input comment", classe="EditText", caixa=(40, 2290, 930, 2350), clicavel=True),
                _el(desc="send comment", classe="ImageView", caixa=(980, 2290, 1040, 2350))]
    return _xml(*nos)


NOTIFICACAO = 'Maria Souza comentou no seu vídeo: "Amei esse vestido, tem tamanho 10?"'


# --- Leitura das telas ---

def test_comentario_da_notificacao_separa_nome_e_texto_e_ignora_os_outros_avisos():
    assert it.comentario_da_notificacao(NOTIFICACAO) == ("Maria Souza", "Amei esse vestido, tem tamanho 10?")
    assert it.comentario_da_notificacao("Ana e mais 2 curtiram seu vídeo.") is None
    assert it.comentario_da_notificacao("Seu vídeo teve mais de 100 visualizações") is None


def test_linhas_das_notificacoes_sem_a_hora_e_sem_o_que_fica_atras_dos_filtros():
    xml = _xml(_el("Notificações", caixa=(400, 160, 680, 220)), FILTRO,
               _el("linha rolada por baixo dos filtros", caixa=(160, 440, 1040, 480)),
               _el(NOTIFICACAO, caixa=(160, 600, 1040, 660)), _el("Hoje 10:15", caixa=(160, 670, 400, 700)),
               _el("Ana curtiu seu vídeo.", caixa=(160, 800, 1040, 860)), _el("24-10 09:02", caixa=(160, 870, 400, 900)),
               _el("linha cortada pela barra", caixa=(160, 2230, 1040, 2290)), *BARRA)
    assert [(t["texto"], t["hora"]) for t in it.linhas_das_notificacoes(xml, "Lives, Vídeos")] == [
        (NOTIFICACAO, "Hoje 10:15"), ("Ana curtiu seu vídeo.", "24-10 09:02")]


def test_painel_separa_comentarios_respostas_e_o_selo_criador():
    xml = _painel(_comentario("Loja Rafa", "Vestido lindo para as meninas ✨ ... mais", 960, criador=True),
                  _comentario("Maria Souza", "Amei esse vestido, tem tamanho 10?", 1250),
                  _comentario("Loja Rafa", "Tem sim!", 1500, resposta=True, criador=True),
                  _comentario("João", "Chegou rápido", 1800))
    painel = it.comentarios_do_painel(xml)
    assert [(c["nome"], c["resposta"], c["criador"]) for c in painel] == [
        ("Loja Rafa", False, True), ("Maria Souza", False, False), ("Loja Rafa", True, True), ("João", False, False)]
    i = it.alvo_no_painel(painel, "Maria Souza", "Amei esse vestido, tem tamanho 10?")
    assert i == 1 and it.do_criador_embaixo(painel, i) == 1 and painel[i]["responder"]
    assert it.do_criador_embaixo(painel, it.alvo_no_painel(painel, "João", "Chegou rápido")) == 0
    assert it.produto_do_painel(xml) == "Vestido Infantil Gatinho Estampado"
    # O emoji lido como ".." na fileira de emojis rápidos não vira comentário.
    assert all(c["texto"] != ".." for c in painel)


def test_comentario_cortado_e_com_emoji_lido_como_pontos_ainda_e_o_mesmo():
    assert it.parecidos("Amei esse vestido, tem tamanho 10? Quero dois ... mais", "Amei esse vestido, tem tamanho 10? Quero dois pra minha filha")
    assert it.parecidos("Lindo .. demais", "Lindo 😍 demais")
    assert not it.parecidos("Lindo", "Feio")
    assert not it.parecidos("A", "Amei")


def test_onde_ficou_a_resposta():
    resposta = "Tem sim! Corre que é sucesso"
    certo = it.comentarios_do_painel(_painel(_comentario("Maria Souza", "Tem tamanho 10?", 1250),
                                             _comentario("Loja Rafa", resposta, 1500, resposta=True, criador=True)))
    assert it.onde_ficou(certo, 0, resposta) == "embaixo"
    errado = it.comentarios_do_painel(_painel(_comentario("Maria Souza", "Tem tamanho 10?", 1250),
                                              _comentario("João", "Chegou rápido", 1500),
                                              _comentario("Loja Rafa", resposta, 1750, resposta=True, criador=True)))
    assert it.onde_ficou(errado, 0, resposta) == "outro lugar"
    assert it.onde_ficou(certo, 0, "outra coisa") is None
    assert it.como_ficou(certo, 0, resposta) == "comentário na tela, resposta embaixo dele, com o selo Criador"
    assert it.como_ficou(errado, 0, resposta) == ("comentário na tela, resposta embaixo de outro comentário, "
                                                  "com o selo Criador")
    assert it.como_ficou(certo, 0, "outra coisa") == "comentário na tela, resposta não vista"
    assert it.como_ficou([], None, resposta) == "painel sem comentários na tela"


def test_resposta_so_fica_no_lugar_errado_com_o_comentario_de_cima_dela_na_tela():
    resposta = "Tem sim! Corre que esse vestido é sucesso"
    # Logo depois de enviar, o painel pode mostrar a resposta com o comentário de cima dela
    # fora da tela (Motorola, 30/10/2026): não dá para dizer onde ela ficou.
    rolado = it.comentarios_do_painel(_painel(_comentario("Loja Rafa", resposta, 960, resposta=True, criador=True),
                                              _comentario("João", "Chegou rápido", 1250)))
    assert it.onde_ficou(rolado, None, resposta) is None
    assert it.como_ficou(rolado, None, resposta) == ("comentário fora da tela, resposta sem o comentário de cima "
                                                     "na tela, com o selo Criador")
    # Solta na lista, fora das respostas: lugar errado, mesmo sem o comentário da pessoa na tela.
    solta = it.comentarios_do_painel(_painel(_comentario("João", "Chegou rápido", 960),
                                             _comentario("Loja Rafa", resposta, 1250, criador=True)))
    assert it.onde_ficou(solta, None, resposta) == "outro lugar"
    assert it.como_ficou(solta, None, resposta).endswith("resposta solta na lista, com o selo Criador")
    # Embaixo do comentário certo, mesmo ainda sem o selo Criador.
    sem_selo = it.comentarios_do_painel(_painel(_comentario("Maria Souza", "Tem tamanho 10?", 1250),
                                                _comentario("Loja Rafa", resposta, 1500, resposta=True)))
    assert it.onde_ficou(sem_selo, 0, resposta) == "embaixo"
    # O comentário curto de outra pessoa, que só começa igual à resposta, não é ela.
    comeco = it.comentarios_do_painel(_painel(_comentario("Maria Souza", "Tem tamanho 10?", 1250),
                                              _comentario("João", "Tem sim", 1500)))
    assert it.onde_ficou(comeco, 0, resposta) is None


def test_o_emoji_que_sai_do_comentario_leva_as_marcas_invisiveis_dele():
    # O comentário mandado ao Rafael em 23/12, 17h52, acabava num quadradinho: o carrinho saiu, e o seletor dele ficou.
    simples = it.texto_simples
    assert simples("Dá uma olhada no carrinho \U0001f6d2\ufe0f", 90) == "Dá uma olhada no carrinho"
    assert simples("Amei \U0001f469\u200d\U0001f373 demais", 90) == "Amei demais"
    # O emoji que fica (o coração) continua com o desenho colorido.
    assert simples("Amei \u2764\ufe0f", 90) == "Amei \u2764\ufe0f"


def test_texto_da_ia_sem_aspas_sem_emoji_que_a_tela_nao_le_e_no_limite():
    assert it.texto_simples('"Pronta pra arrasar 😍✨!"', 150) == "Pronta pra arrasar ✨!"
    assert len(it.texto_simples("palavra " * 40, 80)) <= 80


def test_ia_que_diz_pular_e_ia_fora(monkeypatch):
    import api_gemini
    respostas = iter(["PULAR", None, None])

    async def gerar(prompt):
        return next(respostas)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    assert asyncio.run(it.gerar_resposta("compre no meu site www")) == ""
    assert asyncio.run(it.gerar_comentario("Mini saia")) is None


def test_a_resposta_ao_comentario_puxa_conversa(monkeypatch):
    # 22/12/2026: a resposta termina com uma pergunta, quando couber, menos numa reclamação; o resto da P9 fica igual.
    import api_gemini
    pedidos = []

    async def gerar(prompt):
        pedidos.append(prompt)
        return "Fica lindo na cozinha! ✨ Vai usar em qual cômodo?"

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    resposta = asyncio.run(it.gerar_resposta("Amei!", produto="Porta temperos", anteriores=["Valeu!"]))
    assert resposta.endswith("Vai usar em qual cômodo?")
    assert "termine com uma pergunta curta" in pedidos[0] and "numa reclamação, não" in pedidos[0]
    assert "Porta temperos" in pedidos[0] and "sem prometer nada" in pedidos[0]
    # Quem recebeu o produto errado, com defeito ou falso ouve como resolver.
    assert "pedir a devolução pelo aplicativo da Shopee" in pedidos[0] and it.TAMANHO_DA_RESPOSTA >= 120


def test_ia_sem_nada_especifico_para_dizer_no_feed_responde_curtir(monkeypatch):
    # Escolha do Rafael (P151 1): nem toda curtida vem com comentário. O pedido do comentário
    # continua o mesmo, com a saída de só curtir; a palavra nunca vira o texto do comentário.
    import api_gemini
    pedidos, respostas = [], iter(["Curtir.", "CURTIR 👍", "Que cor linda!", "CURTIR"])

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return next(respostas)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    assert asyncio.run(it.gerar_comentario("Dança nova")) == it.CURTIR
    assert asyncio.run(it.gerar_comentario("Dança nova", imagem=b"\xff\xd8jpeg")) == it.CURTIR
    assert asyncio.run(it.gerar_comentario("Mini saia")) == "Que cor linda!"
    assert all(it.PROMPT_COMENTARIO.split("{legenda}")[0] in prompt and prompt.endswith("escreva só: CURTIR")
               for prompt in pedidos)
    # Nas respostas aos comentários dos vídeos do Rafael não há a saída de só curtir.
    assert asyncio.run(it.gerar_resposta("Amei!")) == "CURTIR"


def test_comentario_do_feed_com_a_tela_do_video_vai_a_ia_com_a_imagem(monkeypatch):
    # Escolha do Rafael (P70): a IA comenta o que aparece no vídeo, não só a legenda.
    import api_gemini
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append((prompt, imagens))
        return "Que cor linda!"

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    assert asyncio.run(it.gerar_comentario("Mini saia", imagem=b"\xff\xd8jpeg")) == "Que cor linda!"
    prompt, imagens = pedidos[-1]
    assert imagens == [(b"\xff\xd8jpeg", "image/jpeg")] and "imagem anexa" in prompt
    assert asyncio.run(it.gerar_comentario("Mini saia")) == "Que cor linda!"
    prompt, imagens = pedidos[-1]
    assert imagens is None and "imagem anexa" not in prompt


def test_numero_do_app_vira_contagem():
    assert it.contagem("3") == 3 and it.contagem("1.234") == 1234
    assert it.contagem("1,2 mil") == 1200 and it.contagem("2K") == 2000 and it.contagem("1,5mi") == 1500000
    assert it.contagem("Comentar") is None and it.contagem("") is None


# As abas do alto do player (Live e Vídeo), como no Motorola.
ABAS = [_el("Vídeos", caixa=(350, 140, 460, 195), clicavel=True), _el("Lives", caixa=(510, 140, 600, 195), clicavel=True),
        _el("Para você", caixa=(660, 140, 810, 195), clicavel=True)]


def _player(autor="Loja da Bia", legenda="Mini saia que veste bem", coracao="like icon", live=False,
            comentarios=None):
    if live:
        return _xml(_el(ident="live_room_in_video_feed_18", classe="FrameLayout", caixa=(0, 0, 1080, 2260)),
                    _el("Diga alguma coisa", ident="tv_send_message", caixa=(200, 2150, 600, 2210), clicavel=True),
                    *ABAS, *BARRA)
    return _xml(_el(ident="rn_vod_player_view_with_surface", classe="FrameLayout", caixa=(0, 0, 1080, 2260)),
                *ABAS,
                _el(desc="video caption user", classe="ViewGroup", caixa=(40, 2030, 460, 2080), clicavel=True),
                _el(autor, caixa=(40, 2030, 460, 2080)),
                _el(desc="video caption title", classe="ViewGroup", caixa=(40, 2100, 820, 2160), clicavel=True),
                _el(legenda, caixa=(40, 2100, 820, 2160)),
                _el(desc="avatar icon", classe="ViewGroup", caixa=(960, 1390, 1040, 1470), clicavel=True),
                _el(desc=coracao, classe="ViewGroup", caixa=(960, 1600, 1040, 1680), clicavel=True),
                _el("12", caixa=(980, 1675, 1020, 1700)),
                _el(desc="comment video icon", classe="ViewGroup", caixa=(960, 1770, 1040, 1840), clicavel=True),
                *([_el(str(comentarios), caixa=(985, 1852, 1020, 1878))] if comentarios is not None else []),
                _el(desc="video share icon", classe="ViewGroup", caixa=(960, 1950, 1040, 2010), clicavel=True),
                *BARRA)


def test_feed_live_e_video():
    assert it.eh_live(_player(live=True)) and it.video_do_feed(_player(live=True)) is None
    video = it.video_do_feed(_player())
    assert video["autor"] == "Loja da Bia" and video["legenda"] == "Mini saia que veste bem"
    assert video["coracao"] == (1000, 1640) and video["balao"] == (1000, 1805)
    assert it.coracao_curtido("like icon") is False and it.coracao_curtido("unlike icon") is True
    assert it.coracao_curtido("…") is None


def _player_do_motorola(compartilhar=True, autor="Loja da Bia"):
    """O vídeo do Para você como o Motorola mostrou em 24/10/2026 (explorar 156): o ícone do alto à
    direita, a foto e o seguir do criador, o cartão do produto e o rótulo de IA."""
    nos = [_el(ident="rn_vod_player_view_with_surface", classe="FrameLayout", caixa=(0, 0, 1080, 2260)), *ABAS,
           _el(desc="search icon", classe="ViewGroup", caixa=(970, 130, 1052, 205), clicavel=True),
           _el(desc="shopee video product card", classe="ViewGroup", caixa=(250, 1820, 975, 1890), clicavel=True),
           _el("Comprar com cupom", caixa=(450, 1830, 780, 1880)),
           _el(desc="close product card", classe="ViewGroup", caixa=(760, 1620, 812, 1670), clicavel=True),
           _el(desc="video caption user", classe="ViewGroup", caixa=(40, 2030, 285, 2082), clicavel=True),
           _el(autor, caixa=(40, 2030, 285, 2082)),
           _el(desc="video caption title", classe="ViewGroup", caixa=(30, 2105, 822, 2161), clicavel=True),
           _el("Mini saia que veste bem... mais", caixa=(30, 2105, 822, 2161)),
           _el(desc="creator profile avatar icon", classe="ViewGroup", caixa=(961, 1393, 1041, 1473), clicavel=True),
           _el(desc="creator profile avatar follow icon", classe="ViewGroup", caixa=(980, 1466, 1024, 1510),
               clicavel=True),
           _el(desc="like icon", classe="ViewGroup", caixa=(962, 1605, 1042, 1685), clicavel=True),
           _el("12", caixa=(985, 1675, 1020, 1700)),
           _el(desc="comment video icon", classe="ViewGroup", caixa=(962, 1766, 1042, 1846), clicavel=True),
           _el("3", caixa=(985, 1858, 1020, 1884))]
    if compartilhar:
        nos += [_el(desc="video share icon", classe="ViewGroup", caixa=(961, 1942, 1041, 2022), clicavel=True),
                _el("Compartilhar", caixa=(940, 2040, 1062, 2070))]
    nos += [_el(desc="video more icon", classe="ViewGroup", caixa=(961, 2128, 1041, 2208), clicavel=True),
            _el("Identificado como conteúdo gerado por IA.", caixa=(40, 2185, 805, 2215)), *BARRA]
    return _xml(*nos)


def test_feed_le_o_video_como_o_motorola_mostra_e_diz_por_que_pula():
    video, motivo = it.ler_o_feed(_player_do_motorola())
    assert motivo == "" and video["autor"] == "Loja da Bia" and video["legenda"].startswith("Mini saia")
    assert video["comentarios"] == 3                                      # o número embaixo do balão
    assert video["coracao"] == (1002, 1645) and video["balao"] == (1002, 1806)
    assert it.ler_o_feed(_player(live=True)) == (None, "live")
    assert it.ler_o_feed(_xml(*ABAS, *BARRA)) == (None, "tela sem o player de vídeo")
    assert it.ler_o_feed(_player_do_motorola(compartilhar=False)) == (None, "sem o compartilhar na coluna da direita")
    assert it.ler_o_feed(_player_do_motorola(autor="")) == (None, "sem o nome do criador")


def test_marcas_guardam_o_fim_e_contam_as_tentativas():
    m = it.marca(NOTIFICACAO)
    assert len(m) == 16 and NOTIFICACAO not in m and not it.terminado(m)
    assert it.guardar_falha(m, "comentario") == 1 and it.guardar_falha(m, "comentario") == 2
    assert not it.terminado(m)
    it.guardar(m, "comentario", "respondido")
    assert it.terminado(m)


# --- O robô no celular ---

@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(robo.time, "sleep", lambda s: None)
    monkeypatch.setattr(robo.ps.time, "sleep", lambda s: None)
    monkeypatch.setattr(robo.random, "uniform", lambda a, b: 0)
    # A limpeza das 4h que volta no mesmo dia (P137) tem testes próprios: no banco novo do teste, ela nunca rodou.
    monkeypatch.setattr(robo, "limpeza_fora_da_hora_pendente", lambda agora=None: False)
    # O vídeo de IA do dia (P232 1) tem testes próprios (test_robo_shopee_video).
    monkeypatch.setattr(robo, "video_de_ia_pendente", lambda config, agora=None: False)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


@pytest.fixture
def avisos(monkeypatch):
    mandados = []
    monkeypatch.setattr(robo.avisar_rafael, "mandar_texto", lambda texto: mandados.append(texto) or True)
    return mandados


class Campo:
    def __init__(self, app):
        self.app = app

    @property
    def exists(self):
        return self.app.em_foco

    def set_text(self, texto):
        self.app.escrito = texto

    def get_text(self):
        return self.app.escrito


class CelularDosComentarios:
    """
    O app nas telas das respostas: início, Notificações, o painel do vídeo e o Responder.
    lugar: onde a resposta aparece depois de enviada ("embaixo", "outro" ou "nenhum").
    rola_ao_enviar: logo depois de enviar, o painel rola até a resposta, e o vídeo e o
    comentário de cima dela saem da tela até o painel ser aberto de novo.
    """

    def __init__(self, linhas=(NOTIFICACAO,), ja_respondido=False, lugar="embaixo", campo="Responder a Maria Souza",
                 abre_sozinho=False, rola_ao_enviar=False, ja_curtido=False, curte=True):
        self.linhas, self.ja_respondido, self.lugar, self.campo = list(linhas), ja_respondido, lugar, campo
        # O coração do comentário da Maria: já curtido antes, e se o toque nele curte (o "Curtido pelo criador").
        self.curtido, self.curte = ja_curtido, curte
        # Como no Motorola: às vezes o painel abre sozinho; outras, só o vídeo, e o robô toca no balão.
        self.abre_sozinho, self.rola_ao_enviar, self.rolado = abre_sozinho, rola_ao_enviar, False
        self.atual, self.em_foco, self.escrito, self.enviadas, self.toques = "inicio", False, "", [], []

    def _comentarios(self):
        nos = [_comentario("Loja Rafa", "Vestido lindo ✨", 960, criador=True),
               _comentario("Maria Souza", "Amei esse vestido, tem tamanho 10?", 1250, curtido=self.curtido)]
        y = 1500
        if self.rolado:
            nos, y = [], 960
        respostas = (["Tem sim!"] if self.ja_respondido else []) + (self.enviadas if self.lugar == "embaixo" else [])
        for texto in respostas:
            nos.append(_comentario("Loja Rafa", texto, y, resposta=True, criador=True))
            y += 250
        nos.append(_comentario("João", "Chegou rápido", y))
        if self.lugar == "outro":
            nos += [_comentario("Loja Rafa", texto, y + 250, resposta=True, criador=True) for texto in self.enviadas]
        return nos

    def dump_hierarchy(self):
        if self.atual == "inicio":
            return _xml(*BARRA)
        if self.atual == "notificacoes":
            return _xml(_el("Notificações", caixa=(400, 160, 680, 220)), FILTRO, *BARRA)
        if self.atual == "lista":
            return _notificacoes(*self.linhas)
        if self.atual == "player":
            return _player("Loja Rafa", "Vestido lindo", coracao="unlike icon")
        teclado = [_el(ident="key_pos_space", classe="FrameLayout", caixa=(300, 1900, 800, 1950))] if self.em_foco else []
        return _painel(*self._comentarios(), campo=self.campo if self.atual == "respondendo" else None)[:-len(
            "</node></hierarchy>")] + "".join(teclado) + "</node></hierarchy>"

    def click(self, x, y):
        import postador_shopee_video as ps
        tocados = [el for el in ps.elementos(self.dump_hierarchy()) if ps._dentro((x, y), el["caixa"])]
        textos = [el["texto"] or el["descricao"] for el in tocados]
        self.toques.append(textos[0] if textos else (x, y))
        if self.atual == "inicio" and "Notificações" in textos:
            self.atual = "notificacoes"
        elif self.atual == "notificacoes" and "Lives, Vídeos e Afiliados" in textos:
            self.atual = "lista"
        elif self.atual == "lista" and any(t in self.linhas for t in textos):
            self.atual, self.rolado = "painel" if self.abre_sozinho else "player", False
        elif self.atual == "player" and "comment video icon" in textos:
            self.atual = "painel"
        elif self.atual == "painel" and "Responder" in textos:
            self.atual, self.em_foco = "respondendo", True
        elif self.atual == "painel" and "button comment like" in textos and not self.rolado and 1250 <= y < 1300:
            self.curtido = self.curtido or self.curte
        elif self.atual == "respondendo" and "send comment" in textos:
            self.enviadas.append(self.escrito)
            self.atual, self.escrito, self.rolado = "painel", "", self.rola_ao_enviar

    def __call__(self, **seletor):
        return Campo(self)

    def press(self, tecla, meta=None):
        if self.em_foco:
            self.em_foco = False
        else:
            self.atual = "inicio"

    def app_start(self, pacote, wait=False):
        pass

    def window_size(self):
        return 1080, 2400

    def swipe(self, *pontos):
        pass


@pytest.fixture
def ia(monkeypatch):
    pedidos = []

    async def resposta(comentario, produto="", legenda="", anteriores=()):
        pedidos.append((comentario, produto))
        return "Tem sim! Corre que esse vestido é sucesso"

    monkeypatch.setattr(it, "gerar_resposta", resposta)
    return pedidos


def test_primeira_vez_so_guarda_o_topo_e_nao_responde(avisos, ia):
    app = CelularDosComentarios()
    assert "guardei o topo" in robo.responder_comentarios(app, momento("2026-10-24 10:00"))
    assert not app.enviadas and not ia
    assert it.resultado_de(it.marca(NOTIFICACAO), "comentario") == "anterior"


def test_comentario_novo_e_respondido_embaixo_dele_e_nao_volta(avisos, ia):
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    app = CelularDosComentarios(linhas=(NOTIFICACAO, "Ana curtiu seu vídeo."))
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert app.enviadas == ["Tem sim! Corre que esse vestido é sucesso"]
    assert ia == [("Amei esse vestido, tem tamanho 10?", "Vestido Infantil Gatinho Estampado")]
    # O topo novo é o aviso com a hora dele (o topo antigo, só com o aviso, ainda vale uma vez).
    assert robo.ler_estado()["respostas_topo"] == it.chave_da_linha(NOTIFICACAO, "Hoje 10:15",
                                                                    momento("2026-10-24 10:00"))
    # O mesmo comentário não é respondido de novo, mesmo com o topo perdido.
    robo.gravar_estado(respostas_topo="outro")
    assert robo.responder_comentarios(app, momento("2026-10-24 11:00")) == "respostas: nenhum comentário novo"
    assert len(app.enviadas) == 1
    assert robo.tentativas_desde("2026-10-24 00:00:00")[-1]["resultado"] == "respondido"


class CelularComHoras(CelularDosComentarios):
    """As Notificações com a hora embaixo de cada aviso: linhas = [(aviso, hora)], da mais nova para a mais velha."""

    def __init__(self, linhas_com_horas, **kwargs):
        super().__init__(linhas=[texto for texto, _hora in linhas_com_horas], **kwargs)
        self.horas = [hora for _texto, hora in linhas_com_horas]

    def dump_hierarchy(self):
        if self.atual != "lista":
            return super().dump_hierarchy()
        nos, y = [_el("Notificações", caixa=(400, 160, 680, 220)), FILTRO], 600
        for texto, hora in zip(self.linhas, self.horas):
            nos += [_el(texto, caixa=(160, y, 1040, y + 60)), _el(hora, caixa=(160, y + 70, 400, y + 100))]
            y += 190
        return _xml(*(nos + BARRA))


def test_a_mesma_pessoa_curtindo_outro_video_depois_da_leitura_nao_esconde_o_comentario_de_antes(avisos, ia):
    # Na leitura das 10:05, o topo era a curtida da Ana das 10:00; depois a Maria comentou (10:30) e a Ana curtiu
    # outro vídeo (11:00). Com o topo só pelo aviso, a leitura parava na curtida nova da Ana e pulava o comentário.
    agora = momento("2026-10-24 12:00")
    robo.gravar_estado(respostas_topo=it.chave_da_linha("Ana curtiu seu vídeo.", "10:00", agora))
    app = CelularComHoras([("Ana curtiu seu vídeo.", "11:00"), (NOTIFICACAO, "10:30"),
                           ("Ana curtiu seu vídeo.", "10:00")])
    assert robo.responder_comentarios(app, agora) == "respostas: 1 respondido"
    assert app.enviadas == ["Tem sim! Corre que esse vestido é sucesso"]
    assert robo.ler_estado()["respostas_topo"] == it.chave_da_linha("Ana curtiu seu vídeo.", "11:00", agora)
    # O topo de antes da hora (só o aviso) ainda vale na 1ª leitura depois da mudança.
    lidas = [{"texto": "Ana curtiu seu vídeo.", "chave": it.chave_da_linha("Ana curtiu seu vídeo.", "11:00", agora)}]
    assert robo.posicao_do_topo(lidas, it.marca("Ana curtiu seu vídeo.")) == 0


def test_chave_da_linha_e_a_mesma_de_um_dia_para_o_outro():
    hoje, amanha = momento("2026-10-24 21:00"), momento("2026-10-25 08:00")
    ana = "Ana curtiu seu vídeo."
    assert it.chave_da_linha(ana, "20:55", hoje) == it.chave_da_linha(ana, "Ontem 20:55", amanha) == it.chave_da_linha(
        ana, "24-10 20:55", amanha)
    # Com a vírgula do app de dezembro de 2026, também.
    assert it.chave_da_linha(ana, "Ontem, 20:55", amanha) == it.chave_da_linha(ana, "24/10/2026 20:55", amanha) == (
        it.chave_da_linha(ana, "20:55", hoje))
    assert it.chave_da_linha(ana, "20:55", hoje) != it.chave_da_linha(ana, "20:56", hoje)


class ListaComprida(CelularDosComentarios):
    """
    As Notificações de meses, com a lista rolando de verdade: linhas = [(aviso, hora, altura)], da mais nova para a mais velha;
    embalo: quanto a lista anda por px do arrasto; de_cada_vez: quantas linhas a rede traz quando a lista chega ao fim dela.
    """
    TOPO, FUNDO = 522, 2255

    def __init__(self, linhas, embalo=1.0, de_cada_vez=1000, guarda_o_lugar=False):
        super().__init__(linhas=[texto for texto, _hora, _altura in linhas])
        self.guarda_o_lugar = guarda_o_lugar
        self.todas, self.embalo, self.de_cada_vez = linhas, embalo, de_cada_vez
        self.carregadas, self.rolado, self.leituras = de_cada_vez, 0, 0

    def _altura(self):
        return sum(altura for _texto, _hora, altura in self.todas[:self.carregadas])

    def dump_hierarchy(self):
        if self.atual != "lista":
            return super().dump_hierarchy()
        self.leituras += 1
        nos, y = [_el("Notificações", caixa=(400, 160, 680, 220)), FILTRO], self.TOPO + 20 - self.rolado
        for texto, hora, altura in self.todas[:self.carregadas]:
            if y + altura > 240 and y < self.FUNDO:
                nos += [_el(escrito, caixa=(160, topo, largura, min(pe, self.FUNDO)))
                        for escrito, topo, pe, largura in ((texto, y + 40, y + altura - 90, 1040), (hora, y + altura - 80, y + altura - 45, 400))
                        if topo < self.FUNDO]
            y += altura
        if self.rolado >= self._altura() - (self.FUNDO - self.TOPO):
            self.carregadas += self.de_cada_vez          # o que falta chega pela rede, e só aparece na leitura seguinte
        return _xml(*(nos + BARRA))

    def swipe(self, _x1, y1, _x2, y2, _segundos=0.4):
        if self.atual != "lista":
            return
        fim = max(0, self._altura() - (self.FUNDO - self.TOPO) + 40)
        self.rolado = int(min(fim, max(0, self.rolado + (y1 - y2) * self.embalo)))

    def click(self, x, y):
        if self.atual == "lista" and y > self.FUNDO:
            self.atual = "inicio"          # a barra de baixo troca de aba também com a lista aberta
        elif self.atual == "lista" and y < self.TOPO:
            return                         # o alto da tela fica por cima das linhas que passaram por ele
        antes = self.atual
        super().click(x, y)
        if antes != "lista" and self.atual == "lista" and not self.guarda_o_lugar:
            self.rolado = 0          # a aba aberta de novo mostra a lista do começo


RECURSO = ('O recurso para o vídeo em "{} 10:00:00" foi analisado. O vídeo não pode ser restaurado porque viola as Diretrizes da '
           'Comunidade da Shopee Video.')


def _meses_de_avisos(dias=60):
    """Uma lista de 2 meses, do dia 24/10/2026 para trás: por dia, 3 curtidas, 1 visita e, de 10 em 10, um recurso e um comentário."""
    linhas = []
    for dia in range(dias):
        data = momento("2026-10-24 09:00") - timedelta(days=dia)
        escrita = "" if not dia else "Ontem, " if dia == 1 else f"{data:%d/%m/%Y} "
        linhas += [(f"Pessoa {dia}-{n} curtiu seu vídeo.", f"{escrita}0{8 - n}:30", 190) for n in range(3)]
        linhas.append((f"@Pessoa {dia} visitou seu perfil da Shopee Video. Venha conferir!", f"{escrita}05:02", 243))
        if dia % 10 == 5:
            linhas.append((RECURSO.format(f"{data:%d-%m-%Y}"), f"{escrita}04:21", 350))
            linhas.append((f'Pessoa {dia} comentou no seu vídeo: "Qual a voltagem?".', f"{escrita}03:17", 243))
    return linhas


@pytest.mark.parametrize("embalo", [1.0, 1.9])
def test_os_avisos_antigos_sao_lidos_sem_pular_nenhum_ate_a_data(embalo):
    app = ListaComprida(_meses_de_avisos(), embalo=embalo, de_cada_vez=20)
    lido = robo.ler_os_avisos_antigos(app, "2026-09-01", agora=momento("2026-10-24 12:00"))
    assert lido["fim"] == "a data pedida" and lido["ate"].startswith("2026-08-3")
    # O recurso e o comentário dos dias 5, 15, 25, 35 e 45 antes de 24/10, com a hora de cada um: nenhum ficou no meio de duas roladas.
    dias = [f"{momento('2026-10-24 09:00') - timedelta(days=n):%Y-%m-%d}" for n in (5, 15, 25, 35, 45)]
    assert [hora for hora, _texto in lido["avisos"]] == [f"{dia} 04:21" for dia in dias]
    assert [hora for hora, _texto in lido["comentarios"]] == [f"{dia} 03:17" for dia in dias]
    assert all("foi analisado" in texto for _hora, texto in lido["avisos"])
    # A rolada que passou do lugar foi voltada, e nada mais foi tocado depois do filtro.
    assert bool(lido["saltos"]) == (embalo > 1) and app.toques[-1] == "Lives, Vídeos e Afiliados"


def test_na_volta_de_uma_pausa_os_comentarios_que_chegaram_nela_sao_respondidos(avisos, ia, monkeypatch):
    # O robô parou em 24/09 (os cursos) e voltou em 24/10: a Maria comentou em 14/10, muitas telas abaixo do alcance de todo dia.
    agora = momento("2026-10-24 12:00")
    linhas = _meses_de_avisos()
    onde = next(i for i, (_texto, hora, _altura) in enumerate(linhas) if hora.startswith("14/10/2026"))
    linhas.insert(onde, (NOTIFICACAO, "14/10/2026 09:00", 243))
    robo.gravar_estado(respostas_topo="um aviso que sumiu", respostas_em="2026-09-24 10:00:00")
    app = ListaComprida(linhas, de_cada_vez=40)
    robo.contar_leitura(agora)
    assert robo.ler_estado()["respostas_desde"] == "2026-09-24 10:00:00"
    abertos = []
    monkeypatch.setattr(robo, "_responder_um", lambda d, texto, momento, roladas, quando: abertos.append((texto, roladas, quando)) or (
        it.guardar(it.marca(texto), "comentario", "respondido", momento) or "respondido"))
    assert robo.responder_comentarios(app, agora) == "respostas: 4 respondido"
    # Do mais velho para o mais novo, nenhum de antes da pausa, e o topo andou: a leitura seguinte volta a ser a de todo dia.
    pergunta = 'Pessoa {} comentou no seu vídeo: "Qual a voltagem?".'
    assert abertos == [(texto, robo.ROLADAS_NA_VOLTA, f"2026-{quando}:00") for texto, quando in (
        (pergunta.format(25), "09-29 03:17"), (pergunta.format(15), "10-09 03:17"), (NOTIFICACAO, "10-14 09:00"),
        (pergunta.format(5), "10-19 03:17"))]
    assert not robo.ler_estado()["respostas_desde"] and robo.ler_estado()["respostas_topo"] == it.chave_da_linha(
        "Pessoa 0-0 curtiu seu vídeo.", "08:30", agora)


@pytest.mark.parametrize("guarda_o_lugar", [False, True])
def test_na_volta_de_uma_pausa_o_video_do_comentario_antigo_e_aberto_e_o_que_nao_cabe_fica(avisos, ia, monkeypatch, guarda_o_lugar):
    agora = momento("2026-10-24 12:00")
    linhas = _meses_de_avisos(20)
    onde = next(i for i, (_texto, hora, _altura) in enumerate(linhas) if hora.startswith("14/10/2026"))
    linhas.insert(onde, (NOTIFICACAO, "14/10/2026 09:00", 243))
    robo.gravar_estado(respostas_topo="um aviso que sumiu", respostas_em="2026-10-10 12:00:00")
    app = ListaComprida(linhas, guarda_o_lugar=guarda_o_lugar)
    # Aberto com as roladas de todo dia, o vídeo dele não é achado; com as da volta, sim.
    with pytest.raises(robo.Parada):
        robo._abrir_notificacao(app, NOTIFICACAO)
    # A aba que guarda o lugar deixou a lista lá embaixo, depois dele: a hora da linha diz que ele está acima.
    app.rolado = 9000 if guarda_o_lugar else 0
    assert robo._responder_um(app, NOTIFICACAO, agora, robo.ROLADAS_NA_VOLTA, "2026-10-14 09:00:00") == "respondido"
    assert app.enviadas == ["Tem sim! Corre que esse vestido é sucesso"]
    # O tempo da rodada acaba antes do 2º comentário: o resto fica para a seguinte, com a pausa ainda valendo.
    monkeypatch.setattr(robo, "_responder_um", lambda d, texto, momento, roladas, quando: it.guardar(
        it.marca(texto), "comentario", "respondido", momento) or "respondido")
    robo.contar_leitura(agora)
    relogio = iter([0, 0] + [robo.TEMPO_DAS_RESPOSTAS] * 9)
    monkeypatch.setattr(robo.time, "monotonic", lambda: next(relogio))
    monkeypatch.setattr(it, "terminado", lambda marca: it.resultado_de(marca, "comentario") == "respondido"
                        and marca != it.marca(NOTIFICACAO))
    assert robo.responder_comentarios(app, agora) == "respostas: 1 respondido; o resto fica para a próxima rodada"
    assert robo.ler_estado()["respostas_continuar"] and robo.ler_estado()["respostas_desde"] == "2026-10-10 12:00:00"


def test_quem_pergunta_um_detalhe_e_respondido_com_o_nome_inteiro_do_anuncio(avisos, ia):
    """
    "Qual a voltagem?", num comentário de 16/12/2026: o cartão do vídeo leva um nome curto, e a voltagem está no nome do anúncio, que o
    banco sabe pelo post do robô ou pelos textos do vídeo que o assistente mandou.
    """
    from types import SimpleNamespace
    curto, inteiro = "Vestido Infantil Gatinho Estampado", "Vestido Infantil Gatinho Estampado Algodão Do 1 Ao 10 Anos Menina"
    legenda = "Vestido lindo ✨"                                 # a do vídeo aberto no celular de mentira
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    assert robo._com_o_nome_do_anuncio(curto, legenda) == curto and robo._com_o_nome_do_anuncio(curto, "") == curto
    ident = robo.criar("video:1", None)
    robo.atualizar(ident, estado="postado", postado_em="2026-10-20 10:00:00", titulo=legenda, produtos=[curto], anuncios=[inteiro])
    app = CelularDosComentarios(linhas=(NOTIFICACAO, "Ana curtiu seu vídeo."))
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert ia == [("Amei esse vestido, tem tamanho 10?", f"{curto} (o nome inteiro no anúncio: {inteiro})")]
    # O aviso no privado do Rafael segue com o nome curto.
    assert curto in avisos[-1] and inteiro not in avisos[-1]
    # O vídeo que o Rafael postou à mão, com os textos do assistente.
    outro = "Garrafa térmica que não vaza #garrafa"
    asv = robo.assistente
    asv.registrar("viral:9", "enviado", agora=momento("2026-10-20 10:00"))
    asv.guardar_o_mandado("viral:9", SimpleNamespace(video=SimpleNamespace(file_id="arq")), asv.para_voltar(
        {"titulo": outro, "comentario": "x"}, [{"nome": "Garrafa Térmica Inox 500ml Bivolt"}], "https://exemplo.com"))
    assert robo._com_o_nome_do_anuncio("🧊 Garrafa que não vaza", outro + " ... mais").endswith("(o nome inteiro no anúncio: Garrafa Térmica "
                                                                                               "Inox 500ml Bivolt)")
    assert "não invente" in it.PROMPT_RESPOSTA and "a voltagem, a medida" in it.PROMPT_RESPOSTA


def test_o_ensaio_da_resposta_vai_ate_o_responder_sem_escrever_nada(ia, monkeypatch):
    import postador_shopee_video as ps
    agora = momento("2026-10-24 12:00")
    monkeypatch.setattr(it, "_agora", lambda agora=None: agora or momento("2026-10-24 12:00"))
    casos = []
    monkeypatch.setattr(robo.casos_robo, "guardar", lambda d, acao, *_a, **_k: casos.append((acao, app.atual)))
    linhas = [linha for linha in _meses_de_avisos() if "comentou" not in linha[0]]
    onde = next(i for i, (_texto, hora, _altura) in enumerate(linhas) if hora.startswith("14/10/2026"))
    linhas.insert(onde, (NOTIFICACAO, "14/10/2026 09:00", 243))
    robo.gravar_estado(respostas_topo="um aviso que sumiu", respostas_em="2026-10-10 12:00:00")
    antes = robo.ler_estado()
    app = ListaComprida(linhas)
    ok, dito = robo.ensaiar_a_resposta(app, agora)
    assert ok and dito.endswith("1 comentário(s) desde a última leitura; o mais velho achado no painel, com 0 resposta(s) do perfil e "
                                "o Responder à vista (nada escrito nem enviado)")
    assert casos == [("respostas", "painel")] and not app.enviadas and not ia and "Responder" not in app.toques
    assert robo.ler_estado() == antes and not it.terminado(it.marca(NOTIFICACAO))
    # Sem nenhum comentário, só diz quantas linhas leu; e a tela que mudou vira o porquê, com o caso.
    app = ListaComprida([linha for linha in linhas if linha[0] != NOTIFICACAO])
    assert robo.ensaiar_a_resposta(app, agora)[1].endswith("0 comentário(s) desde a última leitura")
    app = ListaComprida(linhas)
    monkeypatch.setattr(robo, "_abrir_comentarios", lambda d: (_ for _ in ()).throw(robo.Parada("o painel de comentários não abriu")))
    assert ps.fazer_passo(app, "respostas", "") == (False, "mudou: o painel de comentários não abriu")


def test_os_avisos_antigos_param_no_fim_da_lista_no_pedido_do_robo_e_no_tempo(monkeypatch):
    agora = momento("2026-10-24 12:00")
    curta = robo.ler_os_avisos_antigos(ListaComprida(_meses_de_avisos(8), de_cada_vez=9), "2026-01-01", agora=agora)
    assert curta["fim"] == "o fim da lista" and curta["linhas"] == 8 * 4 + 2 and len(curta["avisos"]) == 1
    respostas = iter([True, True, False])
    pedido = robo.ler_os_avisos_antigos(ListaComprida(_meses_de_avisos()), "2026-01-01", continuar=lambda: next(respostas), agora=agora)
    assert pedido["fim"] == "o robô pediu o celular" and pedido["linhas"] < 30
    relogio = iter(range(0, 10 ** 6, 600))
    monkeypatch.setattr(robo.time, "monotonic", lambda: next(relogio))
    assert robo.ler_os_avisos_antigos(ListaComprida(_meses_de_avisos()), "2026-01-01", agora=agora)["fim"] == "25 minutos"


def test_os_avisos_antigos_vao_depressa_ate_a_data_de_onde_ler():
    agora = momento("2026-10-24 12:00")
    inteira, atalho = ListaComprida(_meses_de_avisos()), ListaComprida(_meses_de_avisos())
    tudo = robo.ler_os_avisos_antigos(inteira, "2026-09-01", agora=agora)
    parte = robo.ler_os_avisos_antigos(atalho, "2026-09-01", "2026-09-25", agora=agora)
    assert atalho.leituras < inteira.leituras * 0.7
    assert [a for a in tudo["avisos"] if a[0] < "2026-09-15"] == [a for a in parte["avisos"] if a[0] < "2026-09-15"] != []


def test_o_passo_avisos_guarda_os_textos_num_caso_e_so_diz_numeros(monkeypatch, tmp_path):
    import postador_shopee_video as ps
    monkeypatch.setattr(ps.cursos_robo, "anotar_o_sinal", lambda: None)
    monkeypatch.setattr(ps.cursos_robo, "pediram_o_celular", lambda desde, menos_de="": False)
    monkeypatch.setattr(robo.casos_robo, "PASTA", str(tmp_path / "casos"))
    monkeypatch.setattr(it, "_agora", lambda agora=None: agora or momento("2026-10-24 12:00"))
    for errado in ("", "ontem", "2026-09-01:hoje"):
        assert ps.fazer_passo(ListaComprida([]), "avisos", errado) == (False, "avisos:AAAA-MM-DD ou avisos:AAAA-MM-DD:AAAA-MM-DD")
    ok, dito = ps.fazer_passo(ListaComprida(_meses_de_avisos()), "avisos", "2026-10-10")
    assert ok and dito.endswith("1 aviso(s) da Shopee e 1 comentário(s) no caso; 0 salto(s); parou por: a data pedida")
    assert "Pessoa" not in dito and "voltagem" not in dito
    (caso,) = (tmp_path / "casos").iterdir()
    assert (caso / "comentarios.txt").read_text(encoding="utf-8") == (
        '2026-10-19 03:17 | Pessoa 5 comentou no seu vídeo: "Qual a voltagem?".\n')
    assert (caso / "avisos.txt").read_text(encoding="utf-8").startswith("2026-10-19 04:21 | O recurso para o vídeo em")


def test_painel_que_abre_sozinho_tambem_serve_e_o_aviso_de_penalidade_pede_a_saude(avisos, ia):
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    penalidade = "[Esta ação gerou pontos de penalidade] O produto adicionado ao seu vídeo foi identificado"
    app = CelularDosComentarios(linhas=(penalidade, NOTIFICACAO, "Ana curtiu seu vídeo."), abre_sozinho=True)
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert "comment video icon" not in app.toques
    assert robo.ler_estado().get("penalidade_vista_em")


def test_comentario_que_o_perfil_ja_respondeu_nao_ganha_outra_resposta(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(ja_respondido=True)
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 já respondido"
    assert not app.enviadas and not ia


def test_resposta_que_vai_para_outro_lugar_avisa_na_hora_e_nao_repete(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(lugar="outro")
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 lugar errado"
    assert any("não ficou embaixo do comentário certo" in a for a in avisos)
    assert it.terminado(it.marca(NOTIFICACAO))
    # Confirmado no painel reaberto, com o caso guardado para o checkup.
    assert _registro_das_respostas() == [("resposta no lugar errado", (
        "na hora: comentário na tela, resposta embaixo de outro comentário, com o selo Criador; "
        "ao reabrir: comentário na tela, resposta embaixo de outro comentário, com o selo Criador"))]
    assert [c.split("-")[-1] for c in robo.casos_robo.casos()] == ["responder"]


def test_resposta_vista_com_o_painel_rolado_e_conferida_no_painel_reaberto_sem_aviso(avisos, ia):
    # No Motorola (30/10/2026), logo depois de enviar, o painel mostrou as respostas sem o
    # comentário de cima delas, e as 4 do dia foram dadas como no lugar errado; no app,
    # estavam embaixo do comentário certo.
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(rola_ao_enviar=True)
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert len(app.enviadas) == 1 and not any("não ficou embaixo" in a for a in avisos)
    assert it.resultado_de(it.marca(NOTIFICACAO), "comentario") == "respondido"
    assert _registro_das_respostas() == [("respondido", (
        "conferida ao reabrir (na hora: comentário fora da tela, resposta sem o comentário de cima na tela, "
        "com o selo Criador)"))]
    assert not robo.casos_robo.casos()


def _registro_das_respostas():
    return [(resultado, detalhe) for _m, _p, resultado, detalhe, _o
            in robo.registro_processos.sequencia("shopee_video", "responder comentário", "2000-01-01 00:00:00")]


def test_resposta_que_nao_aparece_tenta_3_vezes_conferindo_antes_e_depois_desiste(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(lugar="nenhum")
    for vez in range(2):
        assert robo.responder_comentarios(app, momento(f"2026-10-24 1{vez}:00")) == "respostas: 1 falhou"
        assert robo.ler_estado()["respostas_topo"] == "velho"       # o topo só anda com tudo resolvido
    assert robo.responder_comentarios(app, momento("2026-10-24 12:00")) == "respostas: 1 desistiu"
    assert any("fica para você responder à mão" in a for a in avisos)
    assert robo.ler_estado()["respostas_topo"] == it.chave_da_linha(NOTIFICACAO, "Hoje 10:15",
                                                                    momento("2026-10-24 12:00"))


def test_responder_que_nao_abre_o_campo_da_resposta_para_sem_escrever(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(campo="Adicione um comentário")
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 falhou"
    assert not app.enviadas and app.escrito == ""
    assert robo.tentativas_desde("2026-10-24 00:00:00")[0]["passo"] == "tocar em Responder"


def test_comentario_que_a_ia_pula_avisa_e_nao_volta(monkeypatch, avisos):
    async def pular(*args, **kwargs):
        return ""

    monkeypatch.setattr(it, "gerar_resposta", pular)
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios()
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 pulado"
    assert not app.enviadas and avisos and it.terminado(it.marca(NOTIFICACAO))


def test_respostas_tres_vezes_durante_o_dia_com_3_h_entre_elas_e_o_feed_espalhado(monkeypatch):
    # Escolhas do Rafael (P70 e P161 1): as Notificações 3 vezes por dia, das 8h às 22h, sem hora
    # marcada, com pelo menos 3 h entre uma leitura e outra; cada uma a partir do começo da parte
    # dela no dia (8h, 12h40 e 17h20), para as três não saírem todas de manhã.
    assert robo.LEITURAS_DAS_RESPOSTAS == 3 and robo.DURANTE_O_DIA == (8, 22)
    assert not robo.respostas_pendentes(momento("2026-10-24 07:59"))
    assert robo.respostas_pendentes(momento("2026-10-24 08:00"))
    robo.contar_leitura(momento("2026-10-24 08:05"))
    assert robo.leituras_de_hoje(momento("2026-10-24 09:00")) == 1
    assert not robo.respostas_pendentes(momento("2026-10-24 12:35"))
    assert robo.respostas_pendentes(momento("2026-10-24 12:40"))
    robo.gravar_estado(respostas_continuar=True)                          # parou no limite: segue
    assert robo.respostas_pendentes(momento("2026-10-24 09:20"))
    robo.gravar_estado(respostas_continuar=False)
    # A leitura que começou tarde empurra a seguinte para 3 h depois dela.
    robo.contar_leitura(momento("2026-10-24 15:00"))
    assert not robo.respostas_pendentes(momento("2026-10-24 17:20"))
    assert not robo.respostas_pendentes(momento("2026-10-24 17:59"))
    assert robo.respostas_pendentes(momento("2026-10-24 18:00"))
    robo.contar_leitura(momento("2026-10-24 18:00"))
    # Feitas as 3, só no dia seguinte, a partir das 8h.
    assert not robo.respostas_pendentes(momento("2026-10-24 21:30"))
    assert not robo.respostas_pendentes(momento("2026-10-25 07:59"))
    assert robo.respostas_pendentes(momento("2026-10-25 08:00"))
    linhas = [r[2] for r in robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DA_LEITURA,
                                                               "2000-01-01 00:00:00")]
    assert linhas == ["1ª de 3 hoje", "2ª de 3 hoje", "3ª de 3 hoje"]
    # A continuação da leitura que parou no limite da rodada não conta como outra leitura.
    monkeypatch.setattr(robo, "responder_comentarios", lambda d, agora=None: "respostas: nenhum comentário novo")
    robo.gravar_estado(respostas_continuar=True)
    robo._agir(None, "responder", None, False, robo.ler_config(), momento("2026-10-25 08:15"))
    assert robo.leituras_de_hoje(momento("2026-10-25 08:15")) == 0 and not robo.ler_estado()["respostas_continuar"]
    robo._agir(None, "responder", None, False, robo.ler_config(), momento("2026-10-25 08:30"))
    assert robo.leituras_de_hoje(momento("2026-10-25 08:30")) == 1
    # Uma leitura que não saiu até as 22h não sai fora do dia.
    robo.gravar_estado(respostas_leituras={"dia": "2026-10-26", "vezes": 2}, respostas_em="2026-10-26 18:30:00")
    assert not robo.respostas_pendentes(momento("2026-10-26 22:00"))
    # O feed (P152): até 5 por dia, espalhados pelo Horário do Robô (das 8h às 22h: um a cada 2h40).
    agora = momento("2026-10-24 10:00")
    assert robo.feed_pendente(agora)
    robo.gravar_estado(feed_em="2026-10-24 09:00:00")
    assert not robo.feed_pendente(agora)
    assert not robo.feed_pendente(momento("2026-10-24 11:35"))
    assert robo.feed_pendente(momento("2026-10-24 11:40"))
    for n in range(4):
        it.guardar(f"video{n}", "video_feed", "comentado", agora)
    assert robo.feed_pendente(momento("2026-10-24 20:00"))
    it.guardar("video4", "video_feed", it.SO_CURTIDO, agora)
    assert not robo.feed_pendente(momento("2026-10-24 20:00"))


def test_feed_espalhado_no_dia_todo_e_o_que_falha_tenta_de_novo_na_rodada_seguinte(monkeypatch, avisos, ia_do_feed):
    # Escolha do Rafael (P152): os 5 do dia espalhados pelo Horário do Robô (no Dia Todo, um a
    # cada 4h40: a hora das 4h conta, porque acabada a limpeza ela fica livre, P161 1); o que falha
    # não conta, e a rodada seguinte tenta de novo, até dar certo.
    monkeypatch.setattr(robo.cursos_robo, "CURSO_EM_ANDAMENTO", False)  # o Dia Todo de depois do curso (P296 1)
    config = {**robo.PADRAO, "robo_inicio": 0, "robo_fim": 24}
    robo.db.salvar_config(robo.CHAVE_CONFIG, config)
    assert robo.intervalo_do_feed(config) == timedelta(hours=4, minutes=40)
    robo.gravar_estado(conta_marca=it.marca("Loja Rafa"))
    app = CelularDoFeed()
    agora = momento("2026-10-28 00:05")
    assert robo.feed_pendente(agora)
    assert robo._agir(app, "feed", None, False, config, agora) == "feed: 1 vídeo curtido e comentado"
    assert robo.ler_estado()["feed_em"] == "2026-10-28 00:05:00"
    assert not robo.feed_pendente(momento("2026-10-28 04:40"))
    assert robo.feed_pendente(momento("2026-10-28 04:45"))
    # Às 4h, a limpeza vem primeiro; acabada, o feed sai na mesma hora.
    monkeypatch.setattr(robo, "saude_do_dia_pendente", lambda agora=None: False)
    monkeypatch.setattr(robo, "respostas_pendentes", lambda agora=None: False)
    robo.gravar_estado(treino_semana=robo.semana(agora))
    assert robo.o_que_fazer(config, momento("2026-10-28 04:45")) == ("descurtir", None)
    robo.gravar_estado(descurtir_em="2026-10-28 04:00:00", favoritos_limpos=True)
    assert robo.o_que_fazer(config, momento("2026-10-28 04:45")) == ("feed", None)
    # Às 5h, a curtida não pega: nada conta, o feed_em fica, e a rodada das 5:15 tenta de novo.
    app.atual, app.indice = "inicio", 0
    monkeypatch.setattr(app, "click", lambda x, y, original=app.click: None if (x, y) == (1000, 1640)
                        else original(x, y))
    with pytest.raises(robo.Parada, match="coração"):
        robo.interagir_no_feed(app, momento("2026-10-28 05:00"))
    assert robo.ler_estado()["feed_em"] == "2026-10-28 00:05:00"
    assert robo.videos_do_feed_que_faltam(momento("2026-10-28 05:15")) == 4
    assert robo.feed_pendente(momento("2026-10-28 05:15"))
    assert robo.o_que_fazer(config, momento("2026-10-28 05:15")) == ("feed", None)


class CelularDoFeed:
    """O feed Para você: uma live, um vídeo do próprio Rafael e vídeos de outros criadores."""

    def __init__(self, videos=None):
        self.videos = videos or ["live", ("Loja Rafa", "Vestido Infantil Gatinho"), ("Loja da Bia", "Mini saia linda"),
                                 ("Ana Achados", "Copo térmico que gela"), ("Leo", "Fone sem fio")]
        self.atual, self.indice, self.curtidos, self.comentarios = "inicio", 0, set(), {}
        self.em_foco, self.escrito, self.toques = False, "", []

    def _video(self):
        return self.videos[self.indice]

    def dump_hierarchy(self):
        if self.atual == "inicio":
            return _xml(*BARRA)
        video = self._video()
        if self.atual == "player":
            if video == "live":
                return _player(live=True)
            return _player(*video[:2], coracao="unlike icon" if self.indice in self.curtidos else "like icon",
                           comentarios=video[2] if len(video) > 2 else None)
        # O comentário do robô sai com o nome do perfil (o do vídeo do próprio Rafael), não "Eu".
        feitos = [_comentario("Loja Rafa", texto, 1250 + 250 * k)
                  for k, texto in enumerate(self.comentarios.get(self.indice, []))]
        return _painel(*feitos, campo="" if self.atual == "escrevendo" else None)

    def click(self, x, y):
        import postador_shopee_video as ps
        tocados = [el for el in ps.elementos(self.dump_hierarchy()) if ps._dentro((x, y), el["caixa"])]
        textos = [el["texto"] or el["descricao"] for el in tocados]
        self.toques.append(textos[0] if textos else (x, y))
        if self.atual == "inicio" and "Live e Vídeo" in textos:
            self.atual = "player"
        elif self.atual == "player" and any(t in ("like icon", "unlike icon") for t in textos):
            self.curtidos ^= {self.indice}
        elif self.atual == "player" and "comment video icon" in textos:
            self.atual = "painel"
        elif self.atual == "painel" and "input add a comment" in textos:
            self.atual, self.em_foco = "escrevendo", True
        elif self.atual == "escrevendo" and "send comment" in textos:
            self.comentarios.setdefault(self.indice, []).append(self.escrito)
            self.atual, self.escrito = "painel", ""

    def __call__(self, **seletor):
        return Campo(self)

    def press(self, tecla, meta=None):
        if self.em_foco:
            self.em_foco = False
        elif self.atual in ("painel", "escrevendo"):
            self.atual = "player"
        else:
            self.atual = "inicio"

    def app_start(self, pacote, wait=False):
        pass

    def window_size(self):
        return 1080, 2400

    def swipe(self, *pontos):
        self.indice = min(self.indice + 1, len(self.videos) - 1)


@pytest.fixture
def ia_do_feed(monkeypatch):
    imagens = []

    async def comentario(legenda="", anteriores=(), imagem=None):
        imagens.append(imagem)
        return f"Que achado! {len(anteriores)}"

    monkeypatch.setattr(it, "gerar_comentario", comentario)
    monkeypatch.setattr(robo.random, "randint", lambda a, b: a)
    return imagens


def test_feed_prefere_o_video_com_poucos_comentarios(avisos, ia_do_feed):
    # Escolha do Rafael (P70): o comentário do robô fica no alto e é visto.
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda", 500), ("Ana Achados", "Copo térmico que gela", 4)])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {1: ["Que achado! 0"]}
    vistos = [(r, d) for _m, _p, r, d, _o in robo.registro_processos.sequencia("shopee_video", "feed: vídeo olhado", "")]
    # O escolhido leva a faixa dos comentários: o checkup mostra que o robô leu o número.
    assert vistos == [("muitos comentários", ""), ("escolhido", "até 20 comentários")]


def test_feed_sem_video_de_poucos_comentarios_comenta_um_qualquer_na_2a_metade(monkeypatch, avisos, ia_do_feed):
    monkeypatch.setattr(robo, "VIDEOS_OLHADOS_NO_FEED", 2)
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda", 500), ("Ana Achados", "Copo térmico", 300)])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {1: ["Que achado! 0"]}
    vistos = [(r, d) for _m, _p, r, d, _o in robo.registro_processos.sequencia("shopee_video", "feed: vídeo olhado", "")]
    assert vistos == [("muitos comentários", ""), ("escolhido", "mais de 20 comentários")]


def test_feed_anota_quando_nao_le_o_numero_de_comentarios(monkeypatch, avisos, ia_do_feed):
    # Sem o número embaixo do balão, a preferência pelos de poucos comentários não funciona:
    # o registro diz, e o checkup mostra.
    monkeypatch.setattr(robo.random, "randint", lambda a, b: 1)
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda"), ("Ana Achados", "Copo térmico", 7)])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    vistos = [(r, d) for _m, _p, r, d, _o in robo.registro_processos.sequencia("shopee_video", "feed: vídeo olhado", "")]
    assert vistos == [("deixado passar", "sem o número de comentários"), ("escolhido", "até 20 comentários")]


def test_feed_manda_a_tela_do_video_para_a_ia(avisos, ia_do_feed):
    from PIL import Image

    class ComTela(CelularDoFeed):
        def screenshot(self):
            return Image.new("RGB", (1080, 2400), (200, 50, 50))

    app = ComTela(videos=[("Loja da Bia", "Mini saia linda")])
    robo.interagir_no_feed(app, momento("2026-10-24 10:00"))
    assert ia_do_feed[-1][:2] == b"\xff\xd8"                              # JPEG
    import io
    assert Image.open(io.BytesIO(ia_do_feed[-1])).size == robo.TAMANHO_DA_TELA_PARA_A_IA   # metade do tamanho
    # Sem o print, o comentário sai só pela legenda.
    robo.interagir_no_feed(CelularDoFeed(videos=[("Ana Achados", "Copo térmico")]), momento("2026-10-24 11:00"))
    assert ia_do_feed[-1] is None


def test_feed_pula_a_live_e_o_video_do_rafael_curte_e_comenta_um_de_outro_criador(avisos, ia_do_feed):
    robo.gravar_estado(conta_marca=it.marca("Loja Rafa"))
    app = CelularDoFeed()
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.curtidos == {2} and app.comentarios == {2: ["Que achado! 0"]}
    assert it.quantos_desde("video_feed", "comentado", "2026-10-24 00:00:00") == 1
    # O mesmo vídeo não é comentado de novo: o seguinte é o escolhido.
    app.atual, app.indice = "inicio", 0
    robo.interagir_no_feed(app, momento("2026-10-24 12:00"))
    assert app.comentarios == {2: ["Que achado! 0"], 3: ["Que achado! 1"]}


def test_depois_da_troca_do_nome_do_perfil_os_videos_de_antes_continuam_sendo_dele(avisos, ia_do_feed):
    # P467 1: com o nome novo no perfil, o app pode mostrar o de antes por um tempo, e o robô nunca comenta no próprio vídeo.
    assert not robo._da_conta("Loja Rafa") and not robo._da_conta("")
    robo.gravar_estado(conta_marca=it.marca("Nome Novo"), contas_marcas=[it.marca("Loja Rafa"), it.marca("Nome Novo")])
    assert robo._da_conta("Loja Rafa") and robo._da_conta("Nome Novo") and not robo._da_conta("Ana Achados")
    app = CelularDoFeed()
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {2: ["Que achado! 0"]}
    assert robo._live_propria({"anfitriao": "Loja Rafa"}) and not robo._live_propria({"anfitriao": "Ana Achados"})


def test_rodada_do_feed_faz_um_video_so_mesmo_com_os_5_do_dia_por_fazer(avisos, ia_do_feed):
    # Escolha do Rafael (P152): um vídeo por rodada, nunca vários seguidos, mesmo com os 5 do dia
    # por fazer e o dia acabando.
    robo.db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO})
    robo.gravar_estado(conta_marca=it.marca("Loja Rafa"))
    app = CelularDoFeed()
    agora = momento("2026-10-28 20:44")
    resultado = robo._agir(app, "feed", None, False, robo.ler_config(), agora)
    assert resultado == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {2: ["Que achado! 0"]}
    assert robo.videos_do_feed_que_faltam(agora) == robo.interacoes.VIDEOS_NO_FEED_POR_DIA - 1


def test_comentario_que_para_depois_da_curtida_conta_como_so_curtido(monkeypatch, avisos, ia_do_feed):
    # A curtida já saiu quando o comentário para: o vídeo conta nos do dia, para nunca passarem de
    # 5 curtidas por dia com as tentativas de novo (P152), e a parada segue para o caso.
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda")])
    monkeypatch.setattr(robo, "painel_de_comentarios", lambda d, segundos=12: None)
    agora = momento("2026-10-24 10:00")
    with pytest.raises(robo.Parada):
        robo.interagir_no_feed(app, agora)
    assert app.curtidos == {0} and not app.comentarios
    assert it.resultado_de(it.marca("Loja da Bia", "Mini saia linda"), "video_feed") == it.SO_CURTIDO
    assert robo.ler_estado()["feed_em"] == "2026-10-24 10:00:00"
    linhas = robo.registro_processos.sequencia("shopee_video", "feed: comentar", "")
    assert [(r, d.startswith("o comentário parou: ")) for _m, _p, r, d, _o in linhas] == [(it.SO_CURTIDO, True)]


def test_feed_sem_nada_para_dizer_so_curte_e_o_video_conta_no_dia(monkeypatch, avisos, ia_do_feed):
    # Escolha do Rafael (P151 1): sem nada específico para dizer, fica só a curtida; o vídeo conta
    # nos do dia e não volta.
    async def so_curtir(legenda="", anteriores=(), imagem=None):
        return it.CURTIR

    monkeypatch.setattr(it, "gerar_comentario", so_curtir)
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda"), ("Ana Achados", "Copo térmico")])
    agora = momento("2026-10-24 10:00")
    faltavam = robo.videos_do_feed_que_faltam(agora)
    assert robo.interagir_no_feed(app, agora) == "feed: 1 vídeo curtido, sem comentário"
    assert app.curtidos == {0} and not app.comentarios
    assert "comment video icon" not in app.toques                        # o painel de comentários nem abre
    assert it.resultado_de(it.marca("Loja da Bia", "Mini saia linda"), "video_feed") == it.SO_CURTIDO
    assert robo.videos_do_feed_que_faltam(agora) == faltavam - 1
    assert [r for _m, _p, r, _d, _o in robo.registro_processos.sequencia("shopee_video", "feed: comentar", "")] == [
        it.SO_CURTIDO]
    # O mesmo vídeo não volta: na rodada seguinte, o próximo é o escolhido.
    app.atual, app.indice = "inicio", 0
    robo.interagir_no_feed(app, momento("2026-10-24 12:00"))
    assert app.curtidos == {0, 1} and not app.comentarios


def test_feed_com_o_coracao_que_nao_curte_para_sem_comentar(monkeypatch, avisos, ia_do_feed):
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda")])
    monkeypatch.setattr(app, "click", lambda x, y, original=app.click: None if (x, y) == (1000, 1640) else original(x, y))
    with pytest.raises(robo.Parada, match="coração"):
        robo.interagir_no_feed(app, momento("2026-10-24 10:00"))
    assert not app.comentarios


def test_rodada_responde_depois_dos_rascunhos_e_o_feed_por_ultimo(monkeypatch):
    monkeypatch.setattr(robo, "saude_do_dia_pendente", lambda agora=None: False)
    config = {**robo.PADRAO, "robo_pausado": False, "robo_limite_min": 1, "robo_limite_max": 1,
              "robo_inicio": 0, "robo_fim": 24}
    agora = momento("2026-10-27 21:00")
    robo.gravar_estado(treino_semana=robo.semana(agora))
    robo.estado_do_dia(config, agora)
    robo.db.atualizar_config(robo.CHAVE_DIA, lambda plano: plano.update(horarios=["20:00"], feitos=0))
    assert robo.o_que_fazer(config, agora) == ("rascunho", None)
    assert robo.o_que_fazer(config, agora) == ("responder", None)
    robo.contar_leitura(agora)
    assert robo.o_que_fazer(config, agora) == ("feed", None)
    robo.gravar_estado(feed_em="2026-10-27 21:00:00")
    assert robo.o_que_fazer(config, agora) is None


def test_comentario_do_feed_que_nao_aparece_conta_no_dia_e_o_video_nao_volta(monkeypatch, avisos, ia_do_feed):
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda"), ("Ana Achados", "Copo térmico")])
    original = app.click

    def envia_e_some(x, y):
        original(x, y)
        if app.atual == "painel":
            app.comentarios.clear()

    monkeypatch.setattr(app, "click", envia_e_some)
    # 08/11, 23:38: sem o caso, não deu para ver por que o comentário não apareceu. O caso guarda
    # o painel logo depois do envio, antes de o robô sair dele.
    casos = []
    monkeypatch.setattr(robo, "_guardar_caso", lambda d, acao, resultado, motivo, **k: casos.append(
        (acao, resultado, motivo, d.atual)))
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: comentário enviado sem aparecer na lista"
    marca = it.marca("Loja da Bia", "Mini saia linda")
    assert it.resultado_de(marca, "video_feed") == "não confirmado"
    assert it.quantos_desde("video_feed", it.FEITOS_NO_FEED, "2026-10-24 00:00:00") == 1
    assert casos == [("feed", "parou", robo.MOTIVO_DO_FEED_SEM_O_COMENTARIO, "painel")]


class CelularDoFeedQueDemoraAEnviar(CelularDoFeed):
    """
    O envio que demora (Motorola, 22/11/2026, 01:24): depois do toque no enviar, o texto fica no campo, com o
    teclado e os três pontinhos no lugar do enviar, e a leitura da tela traz só a caixa de escrever, por
    `leituras` leituras; aí o comentário entra na lista e a caixa fecha. A rolagem, ou o voltar sem o teclado,
    com o envio no meio fecha a caixa, e o comentário não sai.
    """

    def __init__(self, leituras, **k):
        super().__init__(**k)
        self.leituras, self.faltam = leituras, 0

    def dump_hierarchy(self):
        if self.atual != "enviando":
            return super().dump_hierarchy()
        self.faltam -= 1
        if self.faltam <= 0:
            self.comentarios.setdefault(self.indice, []).append(self.escrito)
            self.atual, self.escrito, self.em_foco = "painel", "", False
            return super().dump_hierarchy()
        teclado = ([_el(ident="key_pos_space", classe="FrameLayout", caixa=(300, 1900, 800, 1950))]
                   if self.em_foco else [])
        return _xml(_el(self.escrito, desc="input comment", classe="EditText", caixa=(40, 2290, 930, 2350),
                        clicavel=True), *teclado)

    def click(self, x, y):
        if self.atual == "enviando":
            self.toques.append((x, y))
            return
        antes = self.atual
        super().click(x, y)
        if antes == "escrevendo" and self.atual == "painel":
            self.escrito = self.comentarios[self.indice].pop()
            self.atual, self.faltam = "enviando", self.leituras

    def press(self, tecla, meta=None):
        if self.atual == "enviando" and not self.em_foco:
            self.atual, self.escrito = "painel", ""
            return
        super().press(tecla, meta)

    def swipe(self, *pontos):
        if self.atual == "enviando":
            self.atual, self.escrito, self.em_foco = "painel", "", False
        elif self.atual != "painel":
            super().swipe(*pontos)


def test_comentario_do_feed_espera_o_envio_que_demora_antes_de_mexer_na_tela(avisos, ia_do_feed):
    # 22/11/2026, 01:24: o envio passou de 12 s, e o voltar e a rolagem do robô, 4 s depois do toque no
    # enviar, fecharam a caixa de escrever com ele no meio. O robô espera o texto sair do campo.
    app = CelularDoFeedQueDemoraAEnviar(leituras=4, videos=[("Loja da Bia", "Mini saia linda")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]}
    assert not robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DO_ENVIO, "")


def test_envio_do_comentario_que_nao_termina_tem_o_motivo_dele(monkeypatch, avisos, ia_do_feed):
    app = CelularDoFeedQueDemoraAEnviar(leituras=1000, videos=[("Loja da Bia", "Mini saia linda")])
    casos = []
    monkeypatch.setattr(robo, "_guardar_caso", lambda d, acao, resultado, motivo, **k: casos.append(motivo))
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: comentário enviado sem aparecer na lista"
    assert casos == [robo.MOTIVO_DO_FEED_SEM_O_ENVIO]
    assert robo.passo_do_motivo(robo.MOTIVO_DO_FEED_SEM_O_ENVIO) == "esperar o envio"
    envios = robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DO_ENVIO, "")
    assert [r for _m, _p, r, _d, _o in envios] == ["envio sem terminar"]
    assert [d for _m, _p, r, d, _o in robo.registro_processos.sequencia("shopee_video", "feed: comentar", "")
            if r == "não confirmado"] == ["o envio não terminou"]
    # Pode ter saído depois: o vídeo não volta e conta no dia, como o enviado sem aparecer.
    assert it.resultado_de(it.marca("Loja da Bia", "Mini saia linda"), "video_feed") == "não confirmado"


class CelularDoFeedSemComentarios(CelularDoFeed):
    """O vídeo sem nenhum comentário: o painel abre sem o título "N Comentários" (Motorola, 25/10/2026)."""

    def dump_hierarchy(self):
        xml = super().dump_hierarchy()
        if self.atual in ("painel", "escrevendo") and not self.comentarios.get(self.indice):
            xml = xml.replace('text="4 Comentários"', 'text="Seja o primeiro"')
        return xml


def test_feed_comenta_no_video_sem_nenhum_comentario(avisos, ia_do_feed):
    # Em 25/10, os 3 comentários do feed que pararam em "o painel de comentários não abriu"
    # eram em vídeos com 0 comentários: o painel abria, mas sem o título que o robô esperava.
    app = CelularDoFeedSemComentarios(videos=[("Loja da Bia", "Mini saia linda")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]}


class CelularDoFeedQueAbreEscrevendo(CelularDoFeed):
    """O vídeo sem nenhum comentário: o painel já abre com o campo de escrever em foco e o teclado (Motorola, 25/10/2026, 12:15)."""

    def click(self, x, y):
        antes = self.atual
        super().click(x, y)
        if antes == "player" and self.atual == "painel":
            self.atual, self.em_foco = "escrevendo", True


def test_feed_escreve_direto_quando_o_painel_ja_abre_escrevendo(avisos, ia_do_feed):
    # Em 25/10 às 12:15, o painel do vídeo sem comentários abriu já com "Adicionar um comentário..."
    # em foco e o teclado: não havia o "add a comment" fechado, e o robô parava.
    app = CelularDoFeedQueAbreEscrevendo(videos=[("Loja da Bia", "Mini saia linda")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]}
    assert "input add a comment" not in app.toques


class CelularDoFeedQueCortaOTexto(CelularDoFeed):
    """O campo de comentar que guarda só a 1ª letra nas primeiras escritas (Motorola, 22/11/2026, 16:39)."""

    def __init__(self, cortes, **k):
        super().__init__(**k)
        self.cortes, self.escritas = cortes, 0

    def __call__(self, **seletor):
        app = self

        class CampoQueCorta(Campo):
            def set_text(self, texto):
                app.escritas += 1
                app.escrito = texto[:1] if app.escritas <= app.cortes else texto

        return CampoQueCorta(self)


def test_comentario_que_fica_pela_metade_no_campo_e_escrito_de_novo_uma_vez(avisos, ia_do_feed):
    # Em 22/11 às 16:39, o campo de comentar do feed ficou só com a 1ª letra, e o comentário parou. O robô
    # escreve de novo uma vez; o registro diz que só a 2ª deu certo, com as letras da 1ª (só números).
    app = CelularDoFeedQueCortaOTexto(1, videos=[("Loja da Bia", "Mini saia linda")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]} and app.escritas == 2
    linhas = robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DO_ENVIO, "")
    assert [(r, d) for _m, _p, r, d, _o in linhas] == [("texto escrito na 2ª vez", "1 de 13 letras na 1ª")]


def test_comentario_que_nao_fica_inteiro_nem_na_2a_escrita_para_sem_enviar(avisos, ia_do_feed):
    # Sem o texto inteiro no campo depois das 2 escritas, nada é enviado; o motivo diz quantas letras ficaram.
    app = CelularDoFeedQueCortaOTexto(2, videos=[("Loja da Bia", "Mini saia linda")])
    with pytest.raises(robo.Parada, match=r"não ficou no campo de escrever \(1 de 13 letras\)"):
        robo.interagir_no_feed(app, momento("2026-10-24 10:00"))
    assert not app.comentarios and app.escritas == 2


class CelularDoFeedComOTecladoNoFoco(CelularDoFeed):
    """
    Com o teclado aberto, a janela dele também tem um nó em foco, e o d(focused=True) sem a classe o acha antes do
    campo (Motorola, 25/11/2026, às 04:22 e às 08:03). O set_text do uiautomator2 toca no meio dele (a tecla "g") e não
    escreve nada; o get_text dele é vazio.
    """

    def __init__(self, **k):
        super().__init__(**k)
        self.no_teclado = 0

    def __call__(self, **seletor):
        app = self
        if self.em_foco and seletor.get("className") != "android.widget.EditText":
            class NoDoTeclado:
                exists = True

                def set_text(self, texto):
                    app.no_teclado += 1
                    app.escrito += "g"

                def get_text(self):
                    return ""

            return NoDoTeclado()
        return Campo(self)


def test_comentario_vai_ao_campo_e_nunca_ao_no_em_foco_do_teclado(avisos, ia_do_feed):
    # Em 25/11/2026, às 04:22 e às 08:03, o comentário parou com "gg" no campo: o robô escrevia e conferia no nó em
    # foco da janela do teclado. A escrita e a conferência vão ao EditText em foco: o comentário sai inteiro.
    app = CelularDoFeedComOTecladoNoFoco(videos=[("Loja da Bia", "Mini saia linda")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]} and app.no_teclado == 0
    assert not robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DO_ENVIO, "")


def test_feed_que_para_guarda_o_caso_com_a_tela_da_hora(monkeypatch, avisos, ia_do_feed):
    # O caso tem de mostrar a tela em que parou (o painel), e não a de depois de sair dela.
    class PainelQueNaoAbre(CelularDoFeed):
        def click(self, x, y):
            super().click(x, y)
            if self.atual == "painel":
                self.atual = "travado"

        def dump_hierarchy(self):
            return _xml(_el("Carregando")) if self.atual == "travado" else super().dump_hierarchy()

    telas = []
    monkeypatch.setattr(robo, "_guardar_caso", lambda d, acao, resultado, motivo, **k: telas.append(d.atual))
    monkeypatch.setattr(robo, "pausa", lambda segundos: None)
    app = PainelQueNaoAbre(videos=[("Loja da Bia", "Mini saia linda")])
    with pytest.raises(robo.Parada, match="painel de comentários") as erro:
        robo.interagir_no_feed(app, momento("2026-10-24 10:00"))
    assert telas == ["travado"] and erro.value.caso_guardado


def test_comentarios_do_painel_dizem_onde_curtir_e_se_ja_esta_curtido():
    painel = it.comentarios_do_painel(_painel(_comentario("Maria Souza", "Amei!", 1250, curtido=True),
                                              _comentario("João", "Chegou rápido", 1500)))
    assert [(c["nome"], c["curtir"], c["curtido"]) for c in painel] == [
        ("Maria Souza", (1015, 1275), True), ("João", (1015, 1525), False)]
    # O "Curtido pelo criador" não vira o texto do comentário.
    assert painel[0]["texto"] == "Amei!"


def test_comentario_respondido_tambem_e_curtido(avisos, ia):
    # Print do Rafael (30/10, 20:57): a resposta saiu, mas o comentário da pessoa ficou sem a curtida.
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios()
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert app.curtido and app.toques.count("button comment like") == 1
    assert _registro_das_curtidas() == ["curtido"]


def test_comentario_ja_curtido_nao_e_tocado_de_novo(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(ja_curtido=True)
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert "button comment like" not in app.toques
    assert _registro_das_curtidas() == ["já curtido"]


def test_curtida_que_nao_aparece_fica_no_registro_e_a_resposta_vale(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(curte=False)
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert _registro_das_curtidas() == ["não confirmado"]
    assert it.resultado_de(it.marca(NOTIFICACAO), "comentario") == "respondido"


def test_resposta_no_lugar_errado_nao_curte_o_comentario(avisos, ia):
    robo.gravar_estado(respostas_topo="velho")
    app = CelularDosComentarios(lugar="outro")
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 lugar errado"
    assert "button comment like" not in app.toques and not _registro_das_curtidas()


def _registro_das_curtidas():
    return [resultado for _m, _p, resultado, _d, _o
            in robo.registro_processos.sequencia("shopee_video", "curtir comentário", "2000-01-01 00:00:00")]


# --- O comentário no próprio vídeo (P148 2) ---

LINK_DO_POST = "https://sv.shopee.com.br/share-video/post1"
TITULO_DO_POST = "Vestido Infantil Gatinho"


class CelularDoPost:
    """
    O vídeo do Rafael aberto pelo link do post (o player do feed) e o painel de comentários
    dele, com os comentários do Rafael (selo Criador; o novo aparece no alto). em_analise: o
    link abre o aviso de vídeo em análise, sem o player.
    """

    def __init__(self, comentarios=(), curtido=False, em_analise=False, removido=False):
        self.atual, self.curtido, self.em_analise, self.removido = "inicio", curtido, em_analise, removido
        self.comentarios, self.curtidos_no_painel = list(comentarios), set()
        self.em_foco, self.escrito, self.toques = False, "", []

    def dump_hierarchy(self):
        if self.atual == "inicio":
            return _xml(*BARRA)
        if self.atual == "player":
            if self.removido:
                return _xml(_el("Este vídeo foi removido", caixa=(300, 1000, 780, 1060)), *BARRA)
            if self.em_analise:
                return _xml(_el("Vídeo em Análise", caixa=(300, 1000, 780, 1060)),
                            _el("em breve estará disponível ao público", caixa=(200, 1080, 880, 1130)), *BARRA)
            return _player("Loja Rafa", TITULO_DO_POST, coracao="unlike icon" if self.curtido else "like icon")
        feitos = [_comentario("Loja Rafa", texto, 1250 + 250 * k, criador=True, curtido=texto in self.curtidos_no_painel)
                  for k, texto in enumerate(self.comentarios)]
        return _painel(*feitos, campo="" if self.atual == "escrevendo" else None)

    def click(self, x, y):
        import postador_shopee_video as ps
        tocados = [el for el in ps.elementos(self.dump_hierarchy()) if ps._dentro((x, y), el["caixa"])]
        textos = [el["texto"] or el["descricao"] for el in tocados]
        self.toques.append(textos[0] if textos else (x, y))
        if self.atual == "player" and any(t in ("like icon", "unlike icon") for t in textos):
            self.curtido = not self.curtido
        elif self.atual == "player" and "comment video icon" in textos:
            self.atual = "painel"
        elif self.atual == "painel" and "input add a comment" in textos:
            self.atual, self.em_foco = "escrevendo", True
        elif self.atual == "escrevendo" and "send comment" in textos:
            self.comentarios.insert(0, self.escrito)
            self.atual, self.escrito, self.em_foco = "painel", "", False
        elif self.atual == "painel" and "button comment like" in textos:
            self.curtidos_no_painel ^= {self.comentarios[round((y - 1275) / 250)]}

    def __call__(self, **seletor):
        return Campo(self)

    def press(self, tecla, meta=None):
        if self.em_foco:
            self.em_foco = False
        elif self.atual in ("painel", "escrevendo"):
            self.atual = "player"
        else:
            self.atual = "inicio"

    def app_start(self, pacote, wait=False):
        pass

    def window_size(self):
        return 1080, 2400

    def swipe(self, *pontos):
        pass


def _postado(link=LINK_DO_POST, quando="2026-11-01 10:00:00"):
    ident = robo.criar("video:1", None)
    robo.atualizar(ident, estado="postado", criado_em=quando, postado_em=quando, link_post=link, titulo=TITULO_DO_POST,
                   produtos=["Vestido Infantil Gatinho Estampado"], comentario="Amei! #achadinhos")
    return ident


@pytest.fixture
def ia_do_proprio(monkeypatch):
    pedidos = []

    async def proprio(produto="", titulo="", anteriores=()):
        pedidos.append(list(anteriores))
        return f"Esse vale muito a pena! {len(pedidos)}"

    monkeypatch.setattr(it, "gerar_proprio", proprio)
    # O registro guarda as datas dos testes (2026-11-01), mais velhas que os 3 dias de sempre.
    monkeypatch.setattr(robo.registro_processos, "DIAS_DO_REGISTRO", 3650)
    return pedidos


@pytest.fixture
def pelo_link(monkeypatch):
    abertos = []
    monkeypatch.setattr(robo.ps, "abrir_link", lambda d, link: abertos.append(link) or setattr(d, "atual", "player"))
    return abertos


def _passos_do_proprio():
    return [(processo, resultado) for _m, processo, resultado, _d, _o in robo.registro_processos.sequencia(
        "shopee_video", "próprio post:", "2000-01-01 00:00:00")]


def test_post_antigo_escolhido_nos_30_dias_e_no_maximo_1_vez_por_semana():
    # Escolha do Rafael (P148 2): 1 post antigo por dia, dos últimos 30 dias, cada um no máximo
    # 1 vez por semana, contando o comentário de depois do post.
    agora = momento("2026-11-10 20:00")
    novo = {"link_post": "https://exemplo.com/a", "postado_em": "2026-11-08 10:00:00"}
    velho = {"link_post": "https://exemplo.com/b", "postado_em": "2026-10-28 10:00:00"}
    fora = {"link_post": "https://exemplo.com/c", "postado_em": "2026-10-05 10:00:00"}
    sem_link = {"link_post": "", "postado_em": "2026-11-09 10:00:00"}
    postados = [velho, novo, fora, sem_link]
    assert it.escolher_post_antigo(postados, agora) is novo              # o mais novo dos nunca comentados
    it.guardar(it.marca_do_post(novo["link_post"]), it.TIPO_DO_POST, "comentado", momento("2026-11-08 10:05"))
    assert it.escolher_post_antigo(postados, agora) is velho
    it.guardar(it.marca_do_post(velho["link_post"]), it.TIPO_DO_ANTIGO, "comentado", momento("2026-11-05 20:00"))
    assert it.escolher_post_antigo(postados, agora) is None              # os dois comentados há menos de 7 dias
    assert it.escolher_post_antigo(postados, momento("2026-11-12 20:30")) is velho


def test_comentario_do_proprio_video_pede_de_novo_quando_repete_e_vai_sem_hashtag(monkeypatch):
    import api_gemini
    pedidos, respostas = [], iter(["Corre que vale a pena!", "Esse é achado! Está nos produtos do vídeo",
                                   "Corre que vale a pena!", "corre que vale a pena"])

    async def gerar(prompt):
        pedidos.append(prompt)
        return next(respostas)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    ja = ["Corre que vale a pena!"]
    assert asyncio.run(it.gerar_proprio("Vestido", TITULO_DO_POST, ja)) == "Esse é achado! Está nos produtos do vídeo"
    assert "Corre que vale a pena!" in pedidos[0] and "sem hashtags" in pedidos[0] and len(pedidos) == 2
    assert asyncio.run(it.gerar_proprio("Vestido", TITULO_DO_POST, ja)) is None   # repetido nas duas vezes


def test_o_comentario_no_proprio_video_fala_do_que_o_video_mostra(monkeypatch):
    import api_gemini
    pedidos = []

    async def gerar(prompt):
        pedidos.append(prompt)
        return "Dobra e guarda em qualquer canto!"

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    asyncio.run(it.gerar_proprio("Ventilador de Mão", TITULO_DO_POST, [], mostra="ventilador de pé que dobra ao meio"))
    asyncio.run(it.gerar_proprio("Ventilador de Mão", TITULO_DO_POST, []))
    assert "O que o vídeo mostra: ventilador de pé que dobra ao meio." in pedidos[0] and "vale o que o vídeo mostra" in pedidos[0]
    assert not any("O que o vídeo mostra:" in pedido for pedido in pedidos[1:] if "Título do vídeo" in pedido and pedido != pedidos[0])


def test_metade_dos_comentarios_no_proprio_video_termina_numa_pergunta(monkeypatch):
    # O vídeo que gera conversa é mais entregue (aula 6 do curso 3), e "Esse aqui vale muito a pena!" não pede resposta de ninguém.
    import api_gemini
    pedidos = []

    async def gerar(prompt):
        pedidos.append(prompt)
        return "Já está nos produtos do vídeo! Você teria na sua cozinha?"

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    monkeypatch.setattr(it.random, "random", lambda: 0.49)
    assert asyncio.run(it.gerar_proprio("Panela", TITULO_DO_POST, [])).endswith("Você teria na sua cozinha?")
    assert it.PERGUNTA_NO_PROPRIO in pedidos[0] and "sem mandar comentar" in pedidos[0]
    # Com o cupom do vídeo valendo, as letras são dele.
    for cupom in ({"cupom": "frete grátis"}, {"cupom_restrito": "R$ 20 em compras acima de R$ 129"}):
        pedidos.clear()
        asyncio.run(it.gerar_proprio("Panela", TITULO_DO_POST, [], **cupom))
        assert pedidos and not any(it.PERGUNTA_NO_PROPRIO in pedido for pedido in pedidos)
    pedidos.clear()
    monkeypatch.setattr(it.random, "random", lambda: 0.51)
    asyncio.run(it.gerar_proprio("Panela", TITULO_DO_POST, []))
    assert it.PERGUNTA_NO_PROPRIO not in pedidos[0]


def test_o_comentario_no_proprio_video_nao_promete(monkeypatch):
    # O título e os textos do vídeo já passavam pela conferência (promessas), e o comentário do Rafael, não.
    respostas = iter(["Meu cabelo parou de cair com esse kit!", "Esse kit vem completo, corre no produto do vídeo"])

    async def pedir(_prompt, _maximo):
        return next(respostas)

    async def como_veio(texto):
        return texto
    monkeypatch.setattr(it, "_pedir", pedir)
    monkeypatch.setattr(it, "revisar", como_veio)
    assert asyncio.run(it.gerar_proprio("Kit Capilar", TITULO_DO_POST, [])) == "Esse kit vem completo, corre no produto do vídeo"
    respostas = iter(["Massageia o pescoço no sofá, olha no produto do vídeo"])
    assert asyncio.run(it.gerar_proprio("Massageador de Pescoço", TITULO_DO_POST, [])).startswith("Massageia o pescoço")
    # O de 26/12/2026: o cooler sem as horas no nome ganhou "Gelada o dia todo".
    respostas = iter(["Cerveja gelada o dia todo! Olha no carrinho", "Cabe a bebida da turma toda! Olha no carrinho"])
    assert asyncio.run(it.gerar_proprio("Caixa Térmica 42 Litros", TITULO_DO_POST, [])).startswith("Cabe a bebida")
    respostas = iter(["Cerveja gelada o dia todo! Olha no carrinho"])
    assert asyncio.run(it.gerar_proprio("Caixa Térmica 24 horas", TITULO_DO_POST, [])).startswith("Cerveja gelada")


def test_depois_do_post_curte_o_video_comenta_e_curte_o_comentario(avisos, ia_do_proprio, pelo_link):
    ident = _postado()
    app = CelularDoPost(comentarios=[TITULO_DO_POST])                     # a legenda do vídeo, com o selo
    assert robo.comentar_depois_do_post(app, ident, momento("2026-11-01 10:01")) == "comentado"
    texto = "Esse vale muito a pena! 1"
    assert pelo_link == [LINK_DO_POST] and app.curtido
    assert app.comentarios[0] == texto and texto in app.curtidos_no_painel
    # A IA recebe o que o Rafael já tem no vídeo, e o texto fica no post para o próximo não repetir.
    assert ia_do_proprio == [[TITULO_DO_POST]]
    assert robo.pegar(ident)["comentarios_proprios"] == [texto]
    assert any(texto in aviso and "curti o vídeo e o comentário" in aviso for aviso in avisos)
    # Pedido do Rafael (19/11): o aviso traz também o link do vídeo, para ele conferir no app.
    assert any(aviso.endswith(f"{texto}\n\n🔗 {LINK_DO_POST}") for aviso in avisos)
    assert it.situacao(it.marca_do_post(LINK_DO_POST), it.TIPO_DO_POST)["resultado"] == "comentado"
    assert {("próprio post: curtir o vídeo", "curtido"), ("próprio post: comentar", "comentado"),
            ("próprio post: curtir o comentário", "curtido")} <= set(_passos_do_proprio())


def test_comentario_no_video_fixado_que_volta_pelo_link_e_o_de_depois_do_post(avisos, ia_do_proprio, pelo_link):
    # Pedido do Rafael (21/11/2026): o vídeo que o robô fixa no Perfil ganha o comentário como o de depois do
    # post; o que parou na hora do Fixar volta na leitura seguinte, pelo link copiado no fixar.
    robo._anotar_o_comentario_do_fixado("0f0f0f0f0f0f0f0f", LINK_DO_POST, "falhou", momento("2026-11-01 10:00"))
    app = CelularDoPost(comentarios=[TITULO_DO_POST])
    assert robo._comentar_de_novo_no_fixado(app, momento("2026-11-01 13:00")) == (
        "fixar no perfil: vídeo fixado antes: comentei nele")
    texto = "Esse vale muito a pena! 1"
    assert pelo_link == [LINK_DO_POST] and app.curtido
    assert app.comentarios[0] == texto and texto in app.curtidos_no_painel
    assert ia_do_proprio == [[TITULO_DO_POST]]
    assert avisos[-1] == (f"💬 Robô da Shopee Vídeo: comentei no vídeo que fixei no seu Perfil e curti o vídeo e o "
                          f"comentário:\n\n{texto}\n\n🔗 {LINK_DO_POST}")
    passos = {(processo, resultado) for _m, processo, resultado, _d, _o in robo.registro_processos.sequencia(
        "shopee_video", "vídeo fixado:", "2000-01-01 00:00:00")}
    assert passos == {("vídeo fixado: curtir o vídeo", "curtido"), ("vídeo fixado: comentar", "comentado"),
                      ("vídeo fixado: curtir o comentário", "curtido")}
    assert robo.comentario_do_fixado_pendente(momento("2026-11-01 13:05")) is None
    # O texto entra nos últimos do robô, para o próximo comentário não repetir.
    assert robo.ler_estado()["proprio_textos"] == [texto]


def test_comentario_de_depois_do_post_fala_do_cupom_do_video_enquanto_ele_vale(monkeypatch, avisos, pelo_link):
    # Escolha do Rafael (26/11/2026, P313 1): enquanto o cupom de frete grátis exclusivo para vídeo vale, o comentário
    # de depois do post fala dele; o do post antigo e o do vídeo fixado, não.
    import api_gemini
    gerar_proprio, pedidos = it.gerar_proprio, []

    async def proprio(produto="", titulo="", anteriores=(), cupom=""):
        pedidos.append(cupom)
        return f"Use o cupom de frete grátis do vídeo! {len(pedidos)}" if cupom else f"Vale a pena! {len(pedidos)}"

    monkeypatch.setattr(it, "gerar_proprio", proprio)
    monkeypatch.setattr(robo.registro_processos, "DIAS_DO_REGISTRO", 3650)
    robo.db.salvar_config(robo.CHAVE_DO_CUPOM_DO_VIDEO, {"lotes": [
        {"de": "2026-11-01 00:00:00", "ate": "2026-11-03 23:59:59"}]})
    assert robo.comentar_depois_do_post(CelularDoPost(comentarios=[TITULO_DO_POST]), _postado(),
                                        momento("2026-11-01 10:01")) == "comentado"
    robo.comentar_no_post(CelularDoPost(comentarios=[TITULO_DO_POST]), robo.pegar(_postado()), antigo=True,
                          agora=momento("2026-11-01 12:00"))
    robo._anotar_o_comentario_do_fixado("0f0f0f0f0f0f0f0f", LINK_DO_POST, "falhou", momento("2026-11-01 13:00"))
    robo._comentar_de_novo_no_fixado(CelularDoPost(comentarios=[TITULO_DO_POST]), momento("2026-11-01 13:30"))
    # Depois do fim do lote, o comentário de depois do post vai sem o cupom.
    robo.comentar_depois_do_post(CelularDoPost(comentarios=[TITULO_DO_POST]), _postado(), momento("2026-11-04 10:01"))
    assert pedidos == [robo.CUPOM_DO_VIDEO, "", "", ""]
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in robo.registro_processos.sequencia(
        "shopee_video", robo.PROCESSO_DO_CUPOM_NO_COMENTARIO, "2000-01-01 00:00:00")] == [("com o cupom", "")]
    # O pedido à IA leva o cupom como ele é, com a regra de não prometer mais do que ele diz.
    textos = []

    async def gerar(prompt):
        textos.append(prompt)
        return "Aproveita o cupom de frete grátis do vídeo!"

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    assert asyncio.run(gerar_proprio("Meia", TITULO_DO_POST, [], cupom=robo.CUPOM_DO_VIDEO)) == (
        "Aproveita o cupom de frete grátis do vídeo!")
    assert robo.CUPOM_DO_VIDEO in textos[0] and "sem prometer mais do que ele diz" in textos[0]
    asyncio.run(gerar_proprio("Meia", TITULO_DO_POST, []))
    assert "cupom" not in textos[1]


def test_comentario_de_depois_do_post_diz_o_preco_com_o_cupom_de_valor_e_minimo(monkeypatch, avisos, pelo_link):
    # Escolha do Rafael (29/11/2026, P338 1), o exemplo da pergunta: enquanto vale o cupom exclusivo para vídeo de
    # R$ 20 em compras acima de R$ 129, o comentário de depois do post da fritadeira de R$ 149 diz que, com ele, ela
    # sai a partir de R$ 129,00. O do produto abaixo do mínimo, o do post antigo e o do vídeo fixado vão sem o preço.
    pedidos = []

    async def proprio(produto="", titulo="", anteriores=(), cupom="", cupom_com_o_preco="", preco=""):
        pedidos.append((cupom_com_o_preco, preco))
        return f"Com o cupom do vídeo sai a partir de {preco}! {len(pedidos)}" if preco else f"Vale! {len(pedidos)}"

    precos = {"https://s.shopee.com.br/caro": 149.0, "https://s.shopee.com.br/barato": 100.0}
    perguntados = []

    async def produtos_do_link(link):
        perguntados.append(link)
        return [{"nome": "Fritadeira", "preco": precos.get(link, 0.0), "comissao": 3.0}], link

    monkeypatch.setattr(it, "gerar_proprio", proprio)
    monkeypatch.setattr(robo.assistente, "produtos_do_link", produtos_do_link)
    monkeypatch.setattr(robo.registro_processos, "DIAS_DO_REGISTRO", 3650)
    robo.db.salvar_config(robo.CHAVE_DO_CUPOM_DO_VIDEO, {"com_minimo": [
        {"de": "2026-11-01 00:00:00", "ate": "2026-11-03 23:59:59", "desconto": 20.0, "minimo": 129.0}]})

    def postado(link):
        ident = _postado()
        robo.atualizar(ident, link=link)
        return ident

    caro = postado("https://s.shopee.com.br/caro")
    assert robo.comentar_depois_do_post(CelularDoPost(comentarios=[TITULO_DO_POST]), caro,
                                        momento("2026-11-01 10:01")) == "comentado"
    robo.comentar_no_post(CelularDoPost(comentarios=[TITULO_DO_POST]), robo.pegar(caro), antigo=True,
                          agora=momento("2026-11-01 12:00"))
    robo._anotar_o_comentario_do_fixado("0f0f0f0f0f0f0f0f", LINK_DO_POST, "falhou", momento("2026-11-01 13:00"))
    robo._comentar_de_novo_no_fixado(CelularDoPost(comentarios=[TITULO_DO_POST]), momento("2026-11-01 13:30"))
    robo.comentar_depois_do_post(CelularDoPost(comentarios=[TITULO_DO_POST]), postado("https://s.shopee.com.br/barato"),
                                 momento("2026-11-01 14:00"))
    # Depois do fim do lote, o de depois do post também vai sem o preço, e a API nem é perguntada.
    robo.comentar_depois_do_post(CelularDoPost(comentarios=[TITULO_DO_POST]), postado("https://s.shopee.com.br/caro"),
                                 momento("2026-11-04 10:01"))
    com_o_preco = ("o cupom de R$ 20,00 de desconto da Shopee exclusivo para a compra feita pelo vídeo, em compras "
                   "acima de R$ 129,00: com ele, o produto sai a partir de R$ 129,00")
    assert pedidos == [(com_o_preco, "R$ 129,00"), ("", ""), ("", ""), ("", ""), ("", "")]
    assert perguntados == ["https://s.shopee.com.br/caro", "https://s.shopee.com.br/barato"]
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in robo.registro_processos.sequencia(
        "shopee_video", robo.PROCESSO_DO_PRECO_NO_COMENTARIO, "2000-01-01 00:00:00")] == [("com o preço", "")]


def test_comentario_com_o_preco_do_cupom_so_vale_com_o_preco_certo(monkeypatch):
    # P338 1: o comentário pedido com o preço com o cupom só vale com esse preço e nenhum outro valor em reais; o que
    # sai sem ele volta uma vez à IA e, sem ele de novo, vai o comentário sem o preço, pelo pedido de sempre.
    import api_gemini
    pedidos, respostas = [], ["Com o cupom do vídeo sai a partir de R$ 129,00!"]

    async def gerar(prompt):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    cupom = "o cupom de R$ 20,00 de desconto, em compras acima de R$ 129,00"
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_com_o_preco=cupom,
                                        preco="R$ 129,00")) == "Com o cupom do vídeo sai a partir de R$ 129,00!"
    assert cupom in pedidos[0] and "a partir de R$ 129,00" in pedidos[0] and "nenhum outro valor" in pedidos[0]
    # Com o preço de antes do cupom junto, ou sem o preço, pede de novo; sem o preço certo nas duas, o de sempre.
    pedidos.clear()
    respostas[:] = ["De R$ 149,00 por R$ 129,00 com o cupom!", "Corre que vale a pena!", "Esse vale muito a pena!"]
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_com_o_preco=cupom,
                                        preco="R$ 129,00")) == "Esse vale muito a pena!"
    assert [cupom in pedido for pedido in pedidos] == [True, True, False]
    assert it.com_o_preco_certo("Sai a partir de R$129 com o cupom", "R$ 129,00")
    assert not it.com_o_preco_certo("Sai bem baratinho com o cupom", "R$ 129,00")
    assert not it.com_o_preco_certo("A partir de R$ 1.299,90", "R$ 129,00")
    assert not it.com_o_preco_certo("A partir de R$ 129,00", "")


def test_comentario_com_o_cupom_restrito_fala_dele_sem_valor_em_reais(monkeypatch):
    # Escolha do Rafael (04/12/2026, P360 1): com o cupom do vídeo restrito pelas Condições a produtos selecionados, o
    # comentário fala dele sem o preço e sem valor nenhum em reais; o que sai com um valor volta uma vez à IA e, com um
    # valor de novo, vai o comentário de sempre, sem o cupom.
    import api_gemini
    pedidos = []
    respostas = ["Com o cupom do vídeo sai por R$ 129,00!", "Confere no carrinho se o cupom vale para ele!"]

    async def gerar(prompt):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    restrito = "o cupom de desconto exclusivo para a compra feita pelo vídeo, que vale só em produtos selecionados"
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_restrito=restrito)) == (
        "Confere no carrinho se o cupom vale para ele!")
    assert all(restrito in pedido and "sem o preço com ele" in pedido for pedido in pedidos) and len(pedidos) == 2
    pedidos.clear()
    respostas[:] = ["Sai por R$ 129,00!", "Tem R$ 20 de desconto!", "Esse vale muito a pena!"]
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_restrito=restrito)) == (
        "Esse vale muito a pena!")
    assert [restrito in pedido for pedido in pedidos] == [True, True, False]
    assert it.sem_valor_em_reais("Confere no carrinho!") and not it.sem_valor_em_reais("Tem R$20 de desconto")


def test_comentario_com_o_cupom_sem_a_folga_fala_dele_sem_o_preco(monkeypatch):
    # Escolha do Rafael (12/12/2026, P388 1): com o produto abaixo do mínimo do cupom mais a folga de 10%, o
    # comentário fala do cupom, com o desconto e o mínimo dele, sem o preço com ele; o que sai com outro valor volta
    # uma vez à IA e, com outro de novo, vai o comentário de sempre, sem o cupom.
    import api_gemini
    pedidos = []
    respostas = ["Com o cupom sai por R$ 112,00!", "Tem cupom de R$ 20 acima de R$ 129,00, confere no carrinho!"]

    async def gerar(prompt):
        pedidos.append(prompt)
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    cupom = "o cupom de R$ 20,00 de desconto exclusivo para a compra feita pelo vídeo, em compras acima de R$ 129,00"
    valores = ("R$ 20,00", "R$ 129,00")
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_sem_o_preco=cupom,
                                        valores_do_cupom=valores)) == (
        "Tem cupom de R$ 20 acima de R$ 129,00, confere no carrinho!")
    assert len(pedidos) == 2 and all(cupom in pedido and "sem dizer o preço do produto com o cupom" in pedido
                                     and "R$ 20,00 e R$ 129,00" in pedido for pedido in pedidos)
    pedidos.clear()
    respostas[:] = ["Sai por R$ 112,00!", "Só R$ 112!", "Esse vale muito a pena!"]
    assert asyncio.run(it.gerar_proprio("Fritadeira", TITULO_DO_POST, [], cupom_sem_o_preco=cupom,
                                        valores_do_cupom=valores)) == "Esse vale muito a pena!"
    assert [cupom in pedido for pedido in pedidos] == [True, True, False]
    assert it.so_os_valores("Confere no carrinho!", valores) and it.so_os_valores("Cupom de R$20!", valores)
    assert not it.so_os_valores("Cupom de R$ 20 e sai por R$ 112", valores)


class CelularQueNaoCurteOComentario(CelularDoPost):
    """O coração do comentário não pega: o toque cai, e o comentário continua sem a curtida."""

    def click(self, x, y):
        import postador_shopee_video as ps
        textos = [el["texto"] or el["descricao"] for el in ps.elementos(self.dump_hierarchy())
                  if ps._dentro((x, y), el["caixa"])]
        if self.atual == "painel" and "button comment like" in textos:
            self.toques.append("button comment like")
            return
        super().click(x, y)


class CelularQueSoMostraONumero(CelularDoPost):
    """
    Como no Motorola (casos de 06/11): curtido, o coração do comentário do próprio Rafael não
    muda de descrição nem traz o "Curtido pelo criador"; só ganha o número de curtidas.
    """

    def dump_hierarchy(self):
        if self.atual not in ("painel", "escrevendo"):
            return super().dump_hierarchy()
        feitos = [_comentario("Loja Rafa", texto, 1250 + 250 * k, criador=True,
                              curtidas=int(texto in self.curtidos_no_painel))
                  for k, texto in enumerate(self.comentarios)]
        return _painel(*feitos, campo="" if self.atual == "escrevendo" else None)


def test_curtida_do_proprio_comentario_se_confirma_pelo_numero_do_coracao(avisos, ia_do_proprio, pelo_link):
    # Casos de 06/11: as 3 curtidas no próprio comentário saíram (o coração vermelho com o "1"), mas
    # ficaram "não confirmado": o robô só olhava o "Curtido pelo criador" e a descrição do coração.
    ident = _postado()
    app = CelularQueSoMostraONumero(comentarios=[TITULO_DO_POST])
    assert robo.comentar_depois_do_post(app, ident, momento("2026-11-01 10:01")) == "comentado"
    assert ("próprio post: curtir o comentário", "curtido") in set(_passos_do_proprio())
    assert app.toques.count("button comment like") == 1                     # um toque só: não descurte


def test_numero_de_curtidas_do_coracao():
    assert [it.numero_de_curtidas(t) for t in ("1", "12", "1.234", "1,2 mil", "", "Responder")] == [1, 12, 1234, 1200, 0, 0]
    painel = it.comentarios_do_painel(_xml(*_painel(_comentario("Ana", "Lindo!", 1250, curtidas=3))))
    assert painel[0]["curtidas"] == 3 and painel[0]["texto"] == "Lindo!"


def test_curtida_do_comentario_que_nao_se_confirma_guarda_o_caso(avisos, ia_do_proprio, pelo_link, monkeypatch):
    # Checkup de 05/11: no post antigo, a curtida no próprio comentário ficou "não confirmado", sem
    # caso guardado. Sem a tela, não se sabe se o toque não pegou ou se a curtida não aparece.
    casos = []
    monkeypatch.setattr(robo.casos_robo, "guardar",
                        lambda d, acao, resultado, motivo, *a, **k: casos.append((acao, resultado, motivo, a[2]["id"])))
    ident = _postado()
    app = CelularQueNaoCurteOComentario(comentarios=[TITULO_DO_POST])
    assert robo.comentar_depois_do_post(app, ident, momento("2026-11-01 10:01")) == "comentado"
    assert ("próprio post: curtir o comentário", "não confirmado") in set(_passos_do_proprio())
    assert casos == [("comentar_post", "curtida não confirmada",
                      "a curtida no comentário do próprio post não se confirmou (não confirmado)", ident)]


def test_video_em_analise_volta_a_cada_30_min_e_na_3a_vez_o_comentario_vai_ao_rafael(avisos, ia_do_proprio,
                                                                                    pelo_link):
    ident = _postado()
    app = CelularDoPost(em_analise=True)
    assert robo.comentar_depois_do_post(app, ident, momento("2026-11-01 10:01")) == "parou"
    assert app.comentarios == [] and avisos == [] and ia_do_proprio == []
    assert robo.comentario_do_post_pendente(momento("2026-11-01 10:20")) is None     # antes dos 30 min
    assert robo.comentario_do_post_pendente(momento("2026-11-01 10:32"))["id"] == ident
    robo.tentar_o_comentario_do_post(app, robo.pegar(ident), momento("2026-11-01 10:32"))
    assert avisos == []
    robo.tentar_o_comentario_do_post(app, robo.pegar(ident), momento("2026-11-01 11:03"))
    # Na 3ª, desiste: o comentário curto, no padrão do comentário do robô (P315 1), vai para ele comentar à mão, e o
    # post não volta mais.
    assert "não consegui comentar" in avisos[-3] and "em análise" in avisos[-3]
    assert avisos[-2:] == [robo.ps.AVISO_COMENTARIO, "Esse vale muito a pena! 1"]
    assert robo.comentario_do_post_pendente(momento("2026-11-01 12:00")) is None
    assert ("próprio post: comentar", "desistiu") in _passos_do_proprio()


def test_coracao_ja_curtido_nao_e_tocado_e_texto_repetido_para_antes_de_escrever(monkeypatch, avisos, pelo_link):
    async def so_repetido(produto="", titulo="", anteriores=()):
        return None

    monkeypatch.setattr(it, "gerar_proprio", so_repetido)
    app = CelularDoPost(comentarios=["Corre que vale a pena!"], curtido=True)
    with pytest.raises(robo.Parada, match="IA não escreveu"):
        robo.comentar_no_post(app, robo.pegar(_postado()))
    assert app.curtido and not {"like icon", "unlike icon"} & set(app.toques)
    assert app.comentarios == ["Corre que vale a pena!"]                    # nada escrito


def test_post_antigo_sai_durante_o_dia_uma_vez_por_dia(monkeypatch, avisos, ia_do_proprio, pelo_link):
    # Escolhas do Rafael (P148 2 e P161 1): 1 por dia, a qualquer hora das 8h às 22h.
    monkeypatch.setattr(robo, "saude_do_dia_pendente", lambda agora=None: False)
    monkeypatch.setattr(robo, "respostas_pendentes", lambda agora=None: False)
    monkeypatch.setattr(robo, "consumir_horarios", lambda config, agora=None: False)
    config = {**robo.PADRAO, "robo_pausado": False}
    robo.db.salvar_config(robo.CHAVE_CONFIG, config)
    ident = _postado(quando="2026-10-28 10:00:00")
    agora = momento("2026-11-01 20:05")
    robo.gravar_estado(treino_semana=robo.semana(agora))
    assert robo.o_que_fazer(config, agora) == ("post_antigo", ident)
    assert robo.post_antigo_pendente(momento("2026-11-01 15:00"))["id"] == ident
    # Fora do dia, não.
    assert robo.post_antigo_pendente(momento("2026-11-01 07:59")) is None
    assert robo.post_antigo_pendente(momento("2026-11-01 22:00")) is None
    app = CelularDoPost()
    assert robo._agir(app, "post_antigo", ident, False, config, agora) == "post antigo: comentado e curtido"
    assert app.curtido and app.comentarios == ["Esse vale muito a pena! 1"]
    # Pedido do Rafael (19/11): o comentário do post antigo também vai ao privado, com o texto e o link.
    assert avisos == ["💬 Robô da Shopee Vídeo: comentei no seu vídeo de 28/10 (o comentário do dia num post antigo) "
                      "e curti o vídeo e o comentário:\n\nEsse vale muito a pena! 1\n\n🔗 " + LINK_DO_POST]
    assert it.antigos_hoje(agora) == 1 and robo.post_antigo_pendente(momento("2026-11-01 20:40")) is None
    # No dia seguinte, o mesmo post não volta antes de 7 dias.
    assert robo.post_antigo_pendente(momento("2026-11-02 20:05")) is None
    assert robo.post_antigo_pendente(momento("2026-11-08 20:10"))["id"] == ident


def test_post_antigo_removido_sai_da_escolha_e_o_proximo_ganha_o_comentario(monkeypatch, avisos, ia_do_proprio,
                                                                            pelo_link):
    # 09/11, 08:22: o link do post antigo abriu "Este vídeo foi removido", e nada marcava o post:
    # ele seria escolhido de novo em toda tentativa, todo dia. Marcado, a escolha passa ao próximo.
    monkeypatch.setattr(robo, "saude_do_dia_pendente", lambda agora=None: False)
    monkeypatch.setattr(robo, "respostas_pendentes", lambda agora=None: False)
    monkeypatch.setattr(robo, "consumir_horarios", lambda config, agora=None: False)
    config = {**robo.PADRAO, "robo_pausado": False}
    robo.db.salvar_config(robo.CHAVE_CONFIG, config)
    removido = _postado(link="https://exemplo.com/removido", quando="2026-10-28 10:00:00")
    outro = _postado(link="https://exemplo.com/outro", quando="2026-10-27 10:00:00")
    agora = momento("2026-11-01 20:05")
    robo.gravar_estado(treino_semana=robo.semana(agora))
    assert robo.post_antigo_pendente(agora)["id"] == removido      # o mais novo dos nunca comentados
    with pytest.raises(robo.Parada) as parada:
        robo.comentar_post_antigo(CelularDoPost(removido=True), robo.pegar(removido), agora)
    assert parada.value.motivo == robo.MOTIVO_DO_POST_REMOVIDO
    assert it.resultado_de(it.marca_do_post("https://exemplo.com/removido"), it.TIPO_DO_REMOVIDO) == "removido"
    assert robo.post_antigo_pendente(momento("2026-11-01 20:40"))["id"] == outro
    assert robo.post_antigo_pendente(momento("2026-11-09 20:40"))["id"] == outro


def test_erro_no_comentario_nunca_desfaz_o_post_e_o_aviso_diz_so_a_curtida_que_saiu(monkeypatch, avisos):
    # O post já foi ao ar: um erro no comentário de depois dele não pode virar "o post não saiu".
    def quebra(d, rascunho, agora=None):
        raise RuntimeError("banco travado")

    monkeypatch.setattr(robo, "tentar_o_comentario_do_post", quebra)
    assert robo.comentar_depois_do_post(CelularDoPost(), _postado()) == "erro"
    aviso = robo._aviso_do_comentario("comentado", "Corre que vale!", ("não confirmado", "curtido"))
    assert "curti o comentário" in aviso and "curti o vídeo" not in aviso and aviso.endswith("Corre que vale!")
    assert "não apareceu na lista" in robo._aviso_do_comentario("não confirmado", "Oi", ("curtido", ""))


# --- O aviso de cada comentário com o link do vídeo (pedido do Rafael, 19/11) ---

LINK_ANTIGO = "https://s.shopee.com.br/linkAntigo"


class ComCopiarLink:
    """
    O compartilhar do player abre a folha com o Copiar link (sem ele, com tem_copiar=False), e o toque nele copia o link
    do vídeo aberto. A área de transferência começa com um link antigo, que nunca pode ir no aviso.
    """

    tem_copiar = True

    def _iniciar_o_link(self):
        self.clipboard, self.folha_aberta = LINK_ANTIGO, False

    def set_clipboard(self, texto):
        self.clipboard = texto

    def _link_do_video(self):
        raise NotImplementedError

    def dump_hierarchy(self):
        if self.folha_aberta:
            nos = [_el("WhatsApp", caixa=(60, 1900, 260, 1960), clicavel=True)]
            if self.tem_copiar:
                nos.append(_el("Copiar link", caixa=(300, 1900, 500, 1960), clicavel=True))
            return _xml(*nos)
        return super().dump_hierarchy()

    def click(self, x, y):
        import postador_shopee_video as ps
        tocados = [el for el in ps.elementos(self.dump_hierarchy()) if ps._dentro((x, y), el["caixa"])]
        textos = [el["texto"] or el["descricao"] for el in tocados]
        if self.folha_aberta:
            self.toques.append(textos[0] if textos else (x, y))
            if "Copiar link" in textos:
                self.clipboard, self.folha_aberta = self._link_do_video(), False
            return
        if self.atual == "player" and "video share icon" in textos:
            self.toques.append("video share icon")
            self.folha_aberta = True
            return
        super().click(x, y)

    def press(self, tecla, meta=None):
        if self.folha_aberta:
            self.folha_aberta = False
            return
        super().press(tecla, meta)


class CelularDoFeedComLink(ComCopiarLink, CelularDoFeed):
    def __init__(self, *args, tem_copiar=True, **kwargs):
        super().__init__(*args, **kwargs)
        self._iniciar_o_link()
        self.tem_copiar = tem_copiar

    def _link_do_video(self):
        return f"https://s.shopee.com.br/video{self.indice}"


class CelularDasRespostasComLink(ComCopiarLink, CelularDosComentarios):
    """Como no Motorola: o voltar com o painel aberto (e sem o teclado) volta ao player do vídeo."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._iniciar_o_link()

    def _link_do_video(self):
        return "https://s.shopee.com.br/meuVideo"

    def press(self, tecla, meta=None):
        if not self.folha_aberta and not self.em_foco and self.atual in ("painel", "respondendo"):
            self.atual = "player"
            return
        super().press(tecla, meta)


def _linhas_do_link():
    return [(r, d) for _m, _p, r, d, _o in robo.registro_processos.sequencia(
        "shopee_video", robo.PROCESSO_DO_LINK_COMENTADO, "2000-01-01 00:00:00")]


def test_comentario_no_feed_vai_ao_privado_com_o_texto_e_o_link_do_video(avisos, ia_do_feed):
    app = CelularDoFeedComLink(videos=[("Ana Achados", "Copo térmico que gela")])
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert app.comentarios == {0: ["Que achado! 0"]}
    assert avisos == ["💬 Robô da Shopee Vídeo: comentei no vídeo de Ana Achados (outro criador), no feed Para você, e "
                      "curti o vídeo:\n\nQue achado! 0\n\n🔗 https://s.shopee.com.br/video0"]
    # O painel fechou antes do compartilhar, e só o Copiar link foi tocado na folha.
    assert app.toques[-2:] == ["video share icon", "Copiar link"]
    assert _linhas_do_link() == [("copiado", "feed")]


def test_sem_o_copiar_link_o_aviso_vai_sem_o_link_e_nunca_com_um_link_antigo(avisos, ia_do_feed):
    app = CelularDoFeedComLink(videos=[("Ana Achados", "Copo térmico que gela")], tem_copiar=False)
    assert robo.interagir_no_feed(app, momento("2026-10-24 10:00")) == "feed: 1 vídeo curtido e comentado"
    assert len(avisos) == 1 and "Que achado! 0" in avisos[0] and LINK_ANTIGO not in avisos[0]
    assert avisos[0].endswith("🔗 O link do vídeo não saiu (sem o Copiar link).")
    assert not app.folha_aberta and "WhatsApp" not in app.toques
    assert _linhas_do_link() == [("sem o link", "feed: sem o Copiar link")]


def test_resposta_ao_comentario_vai_ao_privado_com_o_comentario_a_resposta_e_o_link(avisos, ia):
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    app = CelularDasRespostasComLink(linhas=(NOTIFICACAO, "Ana curtiu seu vídeo."))
    assert robo.responder_comentarios(app, momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert app.enviadas == ["Tem sim! Corre que esse vestido é sucesso"]
    assert avisos == ["💬 Robô da Shopee Vídeo: respondi um comentário no seu vídeo de Vestido Infantil Gatinho "
                      "Estampado:\n\nMaria Souza: Amei esse vestido, tem tamanho 10?\nResposta: Tem sim! Corre que "
                      "esse vestido é sucesso\n\n🔗 https://s.shopee.com.br/meuVideo"]
    assert _linhas_do_link() == [("copiado", "resposta")]


# --- Quem diz que o produto é falsificado ---

@pytest.mark.parametrize("comentario, diz", [
    ("Chegou hoje e é falsificado, que raiva", True),
    ("Veio falso, cuidado", True), ("isso é réplica gente", True), ("Produto pirata", True), ("não é original", True), ("Nao e original não", True),
    ("Comprei e é falso, como devolvo?", True), ("Recebi uma falsificação!!", True), ("é fake", True),
    ("É original ou réplica?", False), ("esse é falsificado?", False), ("Não é falso não, comprei e amei", False), ("não é réplica, é o original", False),
    ("Amei esses cílios falsos", False), ("flor falsa linda demais", False), ("Qual a voltagem?", False), ("Chegou rápido", False), ("", False), (None, False)])
def test_so_quem_diz_que_o_produto_e_falso_vira_alerta(comentario, diz):
    assert it.diz_que_e_falso(comentario) is diz


FALSIFICADO = "Chegou hoje e é falsificado, que raiva"


class CelularDaReclamacao(CelularDasRespostasComLink):
    def __init__(self, **kwargs):
        super().__init__(linhas=(f'Maria Souza comentou no seu vídeo: "{FALSIFICADO}"', "Ana curtiu seu vídeo."), **kwargs)

    def _comentarios(self):
        return [[no.replace("Amei esse vestido, tem tamanho 10?", FALSIFICADO) for no in nos] for nos in super()._comentarios()]


def test_a_reclamacao_de_produto_falso_chega_em_alerta_e_o_produto_nao_volta(avisos, ia):
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    ident = robo.criar("video:1", None)
    robo.atualizar(ident, estado="postado", postado_em="2026-08-20 10:00:00", titulo="Vestido lindo ✨", itens_do_video=["555"])
    depois = momento("2026-10-24 10:00")
    assert robo.produtos_que_nao_voltam(depois) == set()
    assert robo.responder_comentarios(CelularDaReclamacao(), depois) == "respostas: 1 respondido"
    assert avisos == ["🚨 Uma pessoa comentou que o produto do seu vídeo de Vestido Infantil Gatinho Estampado é falsificado:\n\n"
                      f"Maria Souza: {FALSIFICADO}\nResposta: Tem sim! Corre que esse vestido é sucesso\n\nO vídeo fica no ar, como "
                      "está. Se quiser apagar, abra pelo link: a Shopee pode dar pontos de punição por produto falsificado. Vídeo novo dele "
                      "o robô já não faz.\n\n🔗 https://s.shopee.com.br/meuVideo"]
    # Nem meses depois, nem quando ele vende pelos vídeos.
    pedidos = {"p1": {"data": "2026-12-01", "status": "COMPLETED", "itens": [{"id": "555", "qtd": 9, "tipo": robo.vendas.ORIGEM_DO_VIDEO}]}}
    robo.db.salvar_config("banco_pedidos", pedidos)
    dezembro = momento("2026-12-02 10:00")
    assert robo.produtos_que_nao_voltam(dezembro) == {"555"} and robo.campeoes_de_volta(dezembro) == set()
    assert not robo.o_produto_volta("555", "robô", dezembro) and robo.o_produto_volta("777", "robô", dezembro)


def test_a_reclamacao_num_video_postado_a_mao_alerta_sem_dizer_que_o_robo_evita_o_produto(avisos, ia):
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    assert robo.responder_comentarios(CelularDaReclamacao(), momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert avisos[0].startswith("🚨 Uma pessoa") and "o robô já não faz" not in avisos[0]
    assert robo.ditos_falsos() == set()


def test_o_produto_que_ja_estava_fora_nao_alerta_de_novo(avisos, ia):
    # P474: o Rafael já soube e já decidiu; a reclamação seguinte chega como qualquer comentário respondido.
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    ident = robo.criar("video:1", None)
    robo.atualizar(ident, estado="postado", postado_em="2026-10-20 10:00:00", titulo="Vestido lindo ✨", itens_do_video=["555"])
    robo.replicas.tirar(["555"])
    assert robo.responder_comentarios(CelularDaReclamacao(), momento("2026-10-24 10:00")) == "respostas: 1 respondido"
    assert avisos[0].startswith("💬 Robô da Shopee Vídeo: respondi") and "🚨" not in avisos[0] and FALSIFICADO in avisos[0]


@pytest.mark.parametrize("hora, resultado", [("16/10/2026 12:43", "respostas: 1 reclamação antiga, sem resposta"),
                                              ("18/10/2026 12:43", "respostas: 1 respondido"), ("", "respostas: 1 respondido")])
def test_a_reclamacao_que_passou_do_prazo_da_devolucao_fica_sem_resposta(monkeypatch, avisos, hora, resultado):
    # Na volta de uma pausa longa: dizer que dá para devolver, semanas depois, não ajuda quem comprou.
    texto, topo = f'Maria Souza comentou no seu vídeo: "{FALSIFICADO}"', "Ana curtiu seu vídeo."
    robo.gravar_estado(respostas_topo=it.marca(topo))
    monkeypatch.setattr(robo, "_ler_notificacoes", lambda *a, **k: [
        {"texto": texto, "hora": hora, "chave": it.marca(texto)}, {"texto": topo, "hora": "", "chave": it.marca(topo)}])
    monkeypatch.setattr(robo, "_responder_um", lambda d, t, agora, *a: it.guardar(it.marca(t), "comentario", "respondido", agora) or "respondido")
    monkeypatch.setattr(robo, "pausa", lambda *a: None)
    agora = momento("2026-10-24 10:00")
    assert robo.responder_comentarios(None, agora) == resultado and avisos == []
    # Um fim é um fim: a leitura seguinte não volta a ela.
    assert it.terminado(it.marca(texto)) and robo.ler_estado()["respostas_topo"] == it.marca(texto)


def test_a_reclamacao_que_o_robo_nao_responde_tambem_chega_ao_rafael(avisos, monkeypatch):
    async def pula(*_a, **_k):
        return ""
    monkeypatch.setattr(it, "gerar_resposta", pula)
    robo.gravar_estado(respostas_topo=it.marca("Ana curtiu seu vídeo."))
    assert robo.responder_comentarios(CelularDaReclamacao(), momento("2026-10-24 10:00")) == "respostas: 1 pulado"
    assert avisos[0].endswith(f"🚨 A pessoa diz que o produto é falsificado:\nMaria Souza: {FALSIFICADO}")


def test_o_produto_do_video_punido_como_contrafeito_nao_volta_e_o_do_recurso_aceito_volta(avisos):
    """O vídeo do robô, o que o Rafael postou com os passos do assistente e o de recurso aceito."""
    from types import SimpleNamespace
    ap, asv, agora = robo.apelacoes, robo.assistente, momento("2026-12-20 10:00")
    do_robo = robo.criar("video:1", None)
    robo.atualizar(do_robo, estado="postado", postado_em="2026-10-01 10:00:00", titulo="Tênis", itens_do_video=["555"])
    aceito = robo.criar("video:2", None)
    robo.atualizar(aceito, estado="postado", postado_em="2026-10-01 11:00:00", titulo="Bolsa", itens_do_video=["666"])
    titulo = "Relógio de pulso para todo dia #relogio"
    asv.registrar("viral:9", "enviado", agora=momento("2026-10-02 10:00"), item="777")
    asv.guardar_o_mandado("viral:9", SimpleNamespace(video=SimpleNamespace(file_id="arq")), asv.para_voltar(
        {"titulo": titulo, "comentario": "x"}, [{"nome": "Relógio"}], "https://exemplo.com"))
    ap.guardar("Contrafeito", "02/10/2026 10:00:00", "Não Recorrido", titulo="Tênis", rascunho=do_robo, agora=momento("2026-10-02 12:00"))
    ap.guardar("Contrafeito", "03/10/2026 10:00:00", "Não Recorrido", titulo=titulo, agora=momento("2026-10-03 12:00"))
    ap.guardar("Contrafeito", "04/10/2026 10:00:00", "Bem-sucedido", titulo="Bolsa", rascunho=aceito, agora=momento("2026-10-04 12:00"))
    ap.guardar("Produto Irrelevante", "05/10/2026 10:00:00", "Não Recorrido", titulo="Bolsa", rascunho=aceito, agora=momento("2026-10-05 12:00"))
    assert robo.ditos_falsos() == {"555", "777"} == robo.produtos_que_nao_voltam(agora)


# --- Quantos comentários por dia (P266) ---

def _com_faixas(**faixas):
    """A config do painel com as faixas de comentários por dia dos tipos dados (lives, antigos, feed)."""
    config = {**robo.PADRAO, it.CHAVE_DOS_COMENTARIOS: {tipo: list(faixa) for tipo, faixa in faixas.items()}}
    robo.db.salvar_config(robo.CHAVE_CONFIG, config)
    return config


def test_numero_do_dia_sai_da_faixa_do_painel_e_sem_ela_fica_o_de_antes():
    # Escolha do Rafael (P266): ele diz a faixa de cada tipo; sem ela, vale o de antes.
    assert [it.comentarios_do_dia({}, tipo, "2026-11-21") for tipo in it.TIPOS_DE_COMENTARIO] == [0, 1, 5]
    config = {it.CHAVE_DOS_COMENTARIOS: {"lives": [1, 3], "antigos": [2, 2], "feed": [0, 0]}}
    dias = [f"2026-11-{dia:02d}" for dia in range(1, 29)]
    sorteados = [it.comentarios_do_dia(config, it.LIVES, dia) for dia in dias]
    assert set(sorteados) == {1, 2, 3}                                   # cada dia sorteia um número da faixa
    assert sorteados == [it.comentarios_do_dia(config, it.LIVES, dia) for dia in dias]   # o mesmo o dia todo
    assert it.comentarios_do_dia(config, it.ANTIGOS, "2026-11-21") == 2                   # um número só
    assert it.comentarios_do_dia(config, it.FEED, "2026-11-21") == 0                      # 0 desliga
    # A faixa que não serve (de trás para a frente, acima do máximo ou estragada) fica como a de antes.
    for faixa in ([3, 1], [0, it.MAXIMO_DE_COMENTARIOS + 1], ["x"], None):
        assert it.faixa_do_painel({it.CHAVE_DOS_COMENTARIOS: {"feed": faixa}}, it.FEED) is None


def test_feed_pela_faixa_conta_so_os_comentarios_e_sem_ela_o_so_curtido_conta(monkeypatch):
    agora = momento("2026-11-21 10:00")
    it.guardar("v1", "video_feed", it.SO_CURTIDO, agora)
    it.guardar("v2", "video_feed", "comentado", agora)
    robo.db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO})
    assert robo.videos_do_feed_que_faltam(agora) == 3                    # sem a faixa: até 5, os dois contam (P151 1)
    _com_faixas(feed=(3, 3))
    assert robo.videos_do_feed_que_faltam(agora) == 2                    # pela faixa: só o comentado conta
    it.guardar("v3", "video_feed", "não confirmado", agora)
    assert robo.videos_do_feed_que_faltam(agora) == 1
    _com_faixas(feed=(0, 0))
    assert robo.videos_do_feed_que_faltam(agora) == 0 and not robo.feed_pendente(agora)


def test_feed_pela_faixa_so_curtido_procura_outro_e_as_curtidas_sem_comentario_param_no_numero_do_dia(
        monkeypatch, avisos, ia_do_feed):
    # Pela faixa (P266), a curtida sem comentário não conta nem empurra o próximo: a rodada seguinte
    # procura outro vídeo para o comentário. Essas curtidas ficam no máximo no número do dia.
    async def so_curtir(legenda="", anteriores=(), imagem=None):
        return it.CURTIR

    monkeypatch.setattr(it, "gerar_comentario", so_curtir)
    _com_faixas(feed=(1, 1))
    app = CelularDoFeed(videos=[("Loja da Bia", "Mini saia linda"), ("Ana Achados", "Copo térmico")])
    agora = momento("2026-11-21 10:00")
    assert robo.interagir_no_feed(app, agora) == "feed: 1 vídeo curtido, sem comentário"
    assert app.curtidos == {0} and "feed_em" not in robo.ler_estado()
    assert robo.videos_do_feed_que_faltam(agora) == 1 and robo.feed_pendente(momento("2026-11-21 10:15"))
    app.atual, app.indice = "inicio", 0
    assert robo.interagir_no_feed(app, momento("2026-11-21 10:15")) == ("feed: vídeo sem nada para comentar, "
                                                                        "deixado sem curtir")
    assert app.curtidos == {0}                                           # a 2ª, sem comentário, não sai
    assert it.resultado_de(it.marca("Ana Achados", "Copo térmico"), "video_feed") == "pulado"
    linhas = [(r, d) for _m, _p, r, d, _o in robo.registro_processos.sequencia("shopee_video", "feed: comentar", "")]
    assert linhas[-1] == ("pulado sem curtir", robo.MOTIVO_DAS_CURTIDAS_DO_DIA)


def test_feed_pela_faixa_espalha_os_comentarios_do_dia_pelo_horario_do_robo():
    config = _com_faixas(feed=(2, 2))
    assert robo.intervalo_do_feed(config, momento("2026-11-21 10:00")) == timedelta(hours=6, minutes=55)   # 14h / 2
    assert robo.intervalo_do_feed({**robo.PADRAO}) == timedelta(hours=2, minutes=40)                        # o de antes


def test_post_antigo_pela_faixa_varios_por_dia_espalhados_e_3_falhas_param_o_dia(monkeypatch):
    _com_faixas(antigos=(2, 2))
    primeiro = _postado(link="https://s.shopee.com.br/postA", quando="2026-11-10 10:00:00")
    segundo = _postado(link="https://s.shopee.com.br/postB", quando="2026-11-12 10:00:00")
    assert robo.post_antigo_pendente(momento("2026-11-21 08:00"))["id"] == segundo     # o mais novo nunca comentado
    it.guardar(it.marca_do_post("https://s.shopee.com.br/postB"), it.TIPO_DO_ANTIGO, "comentado",
               momento("2026-11-21 08:05"))
    robo.gravar_estado(antigo_dia="2026-11-21", antigo_tentativas=1, antigo_em="2026-11-21 08:05:00",
                       antigo_feito_em="2026-11-21 08:05:00")
    # O 2º do dia espera o espaço do dia (das 8h às 22h, dividido por 2: 6h55).
    assert robo.post_antigo_pendente(momento("2026-11-21 12:00")) is None
    assert robo.post_antigo_pendente(momento("2026-11-21 15:00"))["id"] == primeiro
    it.guardar(it.marca_do_post("https://s.shopee.com.br/postA"), it.TIPO_DO_ANTIGO, "comentado",
               momento("2026-11-21 15:05"))
    assert robo.post_antigo_pendente(momento("2026-11-21 21:00")) is None              # os 2 do dia saíram
    # 3 falhas no dia param o dia (a mesma regra das 3 tentativas de antes).
    robo.gravar_estado(antigo_dia="2026-11-22", antigo_tentativas=3, antigo_em="2026-11-22 08:00:00")
    _com_faixas(antigos=(5, 5))
    assert robo.post_antigo_pendente(momento("2026-11-22 12:00")) is None


def test_fazer_agora_segue_o_numero_do_dia_e_a_live_desligada_nao_e_pedida():
    _com_faixas(lives=(0, 0), antigos=(3, 3), feed=(2, 2))
    agora = momento("2026-11-21 10:00")
    assert robo.feitas_hoje("live", agora) == (0, 0)
    assert robo.pedir_agora("live", agora) == (False, 0, 0)
    assert robo.feitas_hoje("post_antigo", agora) == (0, 3)
    assert robo.feitas_hoje("feed", agora) == (0, 2)


# --- As lives (P266) ---

LINK_DA_LIVE = "https://s.shopee.com.br/liveDaAna"


def _live(anfitriao, mensagens=()):
    """A live na aba Lives como no Motorola (21/11/2026): quem apresenta, as mensagens e a barra de baixo."""
    nos = [_el(ident="live_container_0", classe="LinearLayout", caixa=(0, 0, 1080, 2263)), *ABAS,
           _el(anfitriao, ident="tv_anchor_name", caixa=(132, 268, 289, 308)),
           _el("1,1mil Espectadores", ident="tv_audience_viewer_num", caixa=(132, 308, 349, 341)),
           _el("Seguir", ident="btn_follow", caixa=(360, 268, 530, 342), clicavel=True),
           _el("Compre Agora", ident="tv_show_product_buy_new", caixa=(43, 642, 257, 695))]
    nos += [_el(texto, ident="tv_message", caixa=(53, 1725 + 70 * k, 617, 1765 + 70 * k))
            for k, texto in enumerate(mensagens)]
    nos += [_el("95", ident="tv_product_num", caixa=(32, 2134, 132, 2234), clicavel=True),
            _el("Diga alguma coisa...", ident="tv_send_message", caixa=(174, 2134, 622, 2234), clicavel=True),
            _el(ident="iv_share", classe="ImageView", caixa=(806, 2134, 906, 2234), clicavel=True),
            _el(ident="iv_like", classe="ImageView", caixa=(948, 2134, 1048, 2234), clicavel=True), *BARRA]
    return _xml(*nos)


class CelularDasLives:
    """
    Live e Vídeo → Lives: uma live por vez, a seguinte com o arrasto. O Diga alguma coisa abre o campo com o teclado;
    o enviar põe a mensagem entre as da live (com aparece=False, não põe) e deixa o campo aberto com o teclado,
    como o pior caso. O compartilhar abre a folha com o Copiar link.
    """

    def __init__(self, lives=("Ana Achados", "Loja da Bia"), aparece=True):
        self.lives, self.aparece = list(lives), aparece
        self.atual, self.indice, self.mensagens = "inicio", 0, {}
        self.em_foco, self.teclado, self.escrito, self.toques, self.arrastos = False, False, "", [], 0
        self.clipboard = LINK_ANTIGO

    def dump_hierarchy(self):
        if self.atual == "inicio":
            return _xml(*BARRA)
        if self.atual == "para_voce":
            return _player()
        if self.atual == "campo":
            nos = [_el(ident="rlv_input", classe="RelativeLayout", caixa=(0, 120, 1080, 1637), clicavel=True),
                   _el(self.escrito or "Diga alguma coisa...", ident="et_input_message", classe="EditText",
                       caixa=(32, 1521, 932, 1621), clicavel=True),
                   _el(ident="confrim_btn", classe="ImageView", caixa=(964, 1529, 1048, 1613), clicavel=True)]
            if self.teclado:
                nos.append(_el(ident="keyboard_holder", classe="LinearLayout", caixa=(0, 1637, 1080, 2394)))
            return _xml(*nos)
        if self.atual == "folha":
            return _xml(_el("WhatsApp", caixa=(60, 1900, 260, 1960), clicavel=True),
                        _el("Copiar link", caixa=(300, 1900, 500, 1960), clicavel=True))
        anfitriao = self.lives[self.indice]
        return _live(anfitriao, ["Maria: oi"] + self.mensagens.get(self.indice, []))

    def click(self, x, y):
        import postador_shopee_video as ps
        tocados = [el for el in ps.elementos(self.dump_hierarchy()) if ps._dentro((x, y), el["caixa"])]
        textos = [el["texto"] or el["descricao"] or el["id"] for el in tocados]
        self.toques.append(textos[-1] if textos else (x, y))              # o de dentro, o botão tocado
        if self.atual == "inicio" and "Live e Vídeo" in textos:
            self.atual = "para_voce"
        elif self.atual == "para_voce" and "Lives" in textos:
            self.atual = "live"
        elif self.atual == "live" and "Diga alguma coisa..." in textos:
            self.atual, self.em_foco, self.teclado = "campo", True, True
        elif self.atual == "live" and "iv_share" in textos:
            self.atual = "folha"
        elif self.atual == "folha" and "Copiar link" in textos:
            self.clipboard, self.atual = LINK_DA_LIVE, "live"
        elif self.atual == "campo" and "confrim_btn" in textos:
            if self.aparece:
                self.mensagens.setdefault(self.indice, []).append(f"Loja Rafa: {self.escrito}")
            self.escrito = ""

    def __call__(self, **seletor):
        return Campo(self)

    def press(self, tecla, meta=None):
        if self.teclado:
            self.teclado = False
        elif self.atual in ("campo", "folha"):
            self.atual, self.em_foco = "live", False
        else:
            self.atual = "inicio"

    def app_start(self, pacote, wait=False):
        pass

    def window_size(self):
        return 1080, 2400

    def swipe(self, *pontos):
        self.arrastos += 1
        self.indice = min(self.indice + 1, len(self.lives) - 1)

    def set_clipboard(self, texto):
        self.clipboard = texto

    def screenshot(self):
        from PIL import Image
        return Image.new("RGB", (1080, 2400), (90, 90, 90))


@pytest.fixture
def ia_da_live(monkeypatch):
    pedidos = []

    async def mensagem(imagem, anteriores=()):
        pedidos.append(list(anteriores))
        return f"Que lindo esse kit! {len(anteriores)}"

    monkeypatch.setattr(it, "gerar_mensagem_da_live", mensagem)
    return pedidos


def test_live_le_quem_apresenta_e_acha_a_mensagem_do_robo_entre_as_outras():
    assert it.ler_a_live(_live("Ana Achados")) == ({"anfitriao": "Ana Achados"}, "")
    assert it.ler_a_live(_player()) == (None, "tela sem live")
    assert it.ler_a_live(_live(""))[1] == "live sem o nome de quem apresenta"
    xml = _live("Ana Achados", ["Maria: oi", "Loja Rafa: Que lindo esse kit!"])
    assert it.mensagem_na_live(xml, "Que lindo esse kit!") and not it.mensagem_na_live(xml, "Outra coisa")


def test_sem_a_faixa_as_lives_continuam_puladas():
    robo.db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO})
    assert not robo.live_pendente(momento("2026-11-21 10:00"))
    _com_faixas(lives=(1, 1))
    assert robo.live_pendente(momento("2026-11-21 10:00"))


def test_live_manda_a_mensagem_pelo_campo_confere_e_avisa_com_o_link(avisos, ia_da_live):
    _com_faixas(lives=(2, 2))
    robo.gravar_estado(conta_marca=it.marca("Loja Rafa"))
    app = CelularDasLives()
    agora = momento("2026-11-21 10:00")
    assert robo.comentar_numa_live(app, agora) == "live: mensagem enviada"
    assert app.mensagens == {0: ["Loja Rafa: Que lindo esse kit! 0"]}
    # Na live, só o Diga alguma coisa, o enviar, o compartilhar e o Copiar link: nunca o de comprar.
    assert "Compre Agora" not in app.toques and "95" not in app.toques
    assert {"Diga alguma coisa...", "confrim_btn", "iv_share", "Copiar link"} <= set(app.toques)
    assert avisos == ["💬 Robô da Shopee Vídeo: comentei na live de Ana Achados (outro criador), em Live e Vídeo → "
                      f"Lives:\n\nQue lindo esse kit! 0\n\n🔗 {LINK_DA_LIVE}"]
    assert it.lives_hoje(agora) == 1 and robo.lives_que_faltam(agora) == 1
    assert robo.ler_estado()["live_em"] == "2026-11-21 10:00:00"
    # A 2ª do dia espera o espaço do dia (das 8h às 22h, dividido por 2) e vai a outra live.
    assert not robo.live_pendente(momento("2026-11-21 12:00"))
    assert robo.live_pendente(momento("2026-11-21 17:00"))
    app.atual, app.indice = "inicio", 0
    assert robo.comentar_numa_live(app, momento("2026-11-21 17:00")) == "live: mensagem enviada"
    assert app.mensagens[1] == ["Loja Rafa: Que lindo esse kit! 1"]
    vistas = [r for _m, _p, r, _d, _o in robo.registro_processos.sequencia("shopee_video", "live: olhada", "")]
    assert vistas == ["escolhida", "já comentada hoje", "escolhida"]
    assert robo.lives_que_faltam(momento("2026-11-21 17:00")) == 0


def test_live_que_a_ia_pula_passa_para_a_seguinte_e_a_propria_live_nao_ganha_mensagem(monkeypatch, avisos):
    pedidos = []

    async def mensagem(imagem, anteriores=()):
        pedidos.append(imagem)
        return "" if len(pedidos) == 1 else "Esse kit ficou lindo!"

    monkeypatch.setattr(it, "gerar_mensagem_da_live", mensagem)
    _com_faixas(lives=(1, 1))
    robo.gravar_estado(conta_marca=it.marca("Loja Rafa"))
    app = CelularDasLives(lives=("Loja Rafa", "Ana Achados", "Loja da Bia"))
    assert robo.comentar_numa_live(app, momento("2026-11-21 10:00")) == "live: mensagem enviada"
    assert app.mensagens == {2: ["Loja Rafa: Esse kit ficou lindo!"]} and pedidos[0][:2] == b"\xff\xd8"
    vistas = [r for _m, _p, r, _d, _o in robo.registro_processos.sequencia("shopee_video", "live: olhada", "")]
    assert vistas == ["live do próprio perfil", "pulada pela IA", "escolhida"]
    assert it.resultado_de(it.marca_da_live("Ana Achados", momento("2026-11-21 10:00")), it.TIPO_DA_LIVE) == "pulado"


def test_live_sem_a_mensagem_na_tela_fica_como_nao_confirmada_e_guarda_o_caso(monkeypatch, avisos, ia_da_live):
    casos = []
    monkeypatch.setattr(robo, "_guardar_caso", lambda d, acao, resultado, motivo, **kw: casos.append((acao, motivo)))
    _com_faixas(lives=(1, 1))
    app = CelularDasLives(lives=("Ana Achados",), aparece=False)
    agora = momento("2026-11-21 10:00")
    assert robo.comentar_numa_live(app, agora) == "live: mensagem enviada sem aparecer nas mensagens"
    assert casos == [("live", robo.MOTIVO_DA_LIVE_SEM_A_MENSAGEM)]
    assert it.lives_hoje(agora) == 1                                     # pode ter saído: conta e não repete
    assert "(enviado, mas não apareceu na lista)" in avisos[0]


def test_mensagem_da_live_que_fica_pela_metade_no_campo_e_escrita_de_novo_uma_vez(avisos, ia_da_live):
    # Como no campo de comentar do feed (22/11/2026, 16:39): o texto que fica só com a 1ª letra é escrito de novo.
    class LiveQueCortaOTexto(CelularDasLives):
        escritas = 0

        def __call__(self, **seletor):
            app = self

            class CampoQueCorta(Campo):
                def set_text(self, texto):
                    app.escritas += 1
                    app.escrito = texto[:1] if app.escritas == 1 else texto

            return CampoQueCorta(self)

    _com_faixas(lives=(1, 1))
    app = LiveQueCortaOTexto(lives=("Ana Achados",))
    assert robo.comentar_numa_live(app, momento("2026-11-21 10:00")) == "live: mensagem enviada"
    assert app.mensagens == {0: ["Loja Rafa: Que lindo esse kit! 0"]} and app.escritas == 2
    linhas = robo.registro_processos.sequencia("shopee_video", robo.PROCESSO_DA_LIVE, "", "texto escrito na 2ª vez")
    assert [d for _m, _p, _r, d, _o in linhas] == ["1 de 21 letras na 1ª"]


def test_live_no_registro_so_com_textos_fixos_e_a_marca(avisos, ia_da_live):
    _com_faixas(lives=(1, 1))
    robo.comentar_numa_live(CelularDasLives(), momento("2026-11-21 10:00"))
    for _m, _p, resultado, detalhe, origem in robo.registro_processos.sequencia("shopee_video", "live: ", ""):
        assert "Ana" not in f"{resultado} {detalhe} {origem}" and "kit" not in f"{resultado} {detalhe} {origem}"


def test_rodada_da_live_vem_depois_do_post_antigo_e_antes_do_feed(monkeypatch):
    monkeypatch.setattr(robo, "saude_do_dia_pendente", lambda agora=None: False)
    monkeypatch.setattr(robo, "respostas_pendentes", lambda agora=None: False)
    monkeypatch.setattr(robo, "consumir_horarios", lambda config, agora=None: False)
    monkeypatch.setattr(robo, "post_antigo_pendente", lambda agora=None: None)
    config = _com_faixas(lives=(1, 1), feed=(1, 1))
    agora = momento("2026-11-21 10:00")
    robo.gravar_estado(treino_semana=robo.semana(agora))
    assert robo.o_que_fazer(config, agora) == ("live", None)
    it.guardar(it.marca_da_live("Ana", agora), it.TIPO_DA_LIVE, "comentado", agora)
    assert robo.o_que_fazer(config, agora) == ("feed", None)


@pytest.mark.parametrize("escrito, revisado, vai", [
    # Visto em 21/12/2026, num comentário para colar.
    ("Adeus filme plásticos embolados! Clica no carrinho", "Adeus filmes plásticos embolados! Clica no carrinho", True),
    ("Esse vale a pena ✨", "Esse vale a pena ✨", False),
    # A revisão que muda a frase, o preço ou o emoji não vale.
    ("Corte tudo rapidinho com ela!", "Corte seus legumes em segundos com esta faca!", False),
    ("Sai a partir de R$ 19,90 com o cupom", "Sai a partir de R$ 19,99 com o cupom", False),
    ("Esse vale a pena ✨", "Esse vale à pena", False),
    ("Esse vale a pena ✨", "", False)])
def test_a_revisao_do_comentario_so_mexe_no_portugues(monkeypatch, escrito, revisado, vai):
    import api_gemini
    pedidos = []

    async def ia(pedido):
        pedidos.append(pedido)
        return revisado
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    assert asyncio.run(REVISAR(escrito)) == (revisado if vai else escrito)
    assert len(pedidos) == 1 and pedidos[0].endswith(escrito)


def test_o_comentario_do_proprio_video_passa_pela_revisao(monkeypatch):
    import api_gemini
    respostas = ["Adeus filme plásticos embolados!", "Adeus filmes plásticos embolados!"]

    async def ia(_pedido):
        return respostas.pop(0)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(it, "revisar", REVISAR)
    assert asyncio.run(it.gerar_proprio("Cortador", "Cortador de filme")) == "Adeus filmes plásticos embolados!"
    assert respostas == []


def test_o_corre_pegar_ganha_o_pra_que_a_revisao_da_ia_deixou_passar(monkeypatch):
    import api_gemini

    async def ia(pedido):
        return pedido.rsplit("\n", 1)[1]           # a IA disse que estava certo
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    veio = "Essa mochila já vem com estojo! Corre pegar a sua nos produtos do vídeo"
    assert asyncio.run(REVISAR(veio)) == "Essa mochila já vem com estojo! Corre pra pegar a sua nos produtos do vídeo"
    for certo in ("Corre pra garantir o seu!", "Corre que acaba", "Corre lá ver", "Corre, pega o seu!", "Recorre pegar"):
        assert it.com_o_pra(certo) == certo
    comprido = "Corre ver " + "a" * (it.TAMANHO_DO_PROPRIO - 10)
    assert it.com_o_pra(comprido) == comprido and it.com_o_pra("corre ver esse aqui") == "corre pra ver esse aqui"


def test_sem_a_resposta_da_revisao_o_comentario_vai_como_a_ia_escreveu(monkeypatch):
    import api_gemini

    async def fora(_pedido):
        raise RuntimeError("sem a IA")
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", fora)
    assert asyncio.run(REVISAR("Esse vale a pena!")) == "Esse vale a pena!"

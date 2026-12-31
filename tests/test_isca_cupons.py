"""A isca de cupons (P327 2 e P334 1): 1 post por dia em cada canal com o link da página dos cupons convertido."""
from datetime import datetime, timedelta
from types import SimpleNamespace
from urllib.parse import unquote

import pytest

import api_shopee
import rotinas
import vendas
from conftest import rodar

PAGINA = "https://s.shopee.com.br/cupons-teste"
CONVERTIDO = "https://s.shopee.com.br/isca-convertida"


def _canal_aberto(bm, hoje):
    r = bm.ler_config_rotina()
    r.update({"pausado": False, "pausado_viral": False, "pausado_publico": False, "ultimo_bom_dia": hoje,
              "hora_ultimo_bom_dia": "06:00", "historico_diario": {"data": hoje, "contagem": {}}})
    bm.salvar_config_rotina(r)


@pytest.fixture
def envio(bm, monkeypatch):
    """O que o bot mandou ao Telegram, sem as pausas entre os envios; a IA não pode ser chamada."""
    enviados = []

    async def send_message(chat, texto, **k):
        enviados.append((chat, texto))
        return SimpleNamespace(message_id=len(enviados))

    async def sem_espera(_segundos):
        return None

    async def ia(prompt):
        pytest.fail("a isca não passa pela IA")
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_espera)
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", ia)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 0)
    return enviados


def _conversao(monkeypatch, resposta=CONVERTIDO):
    pedidos = []

    async def converter(link, sub_ids="geral", **k):
        pedidos.append((link, list(sub_ids)))
        return resposta if resposta is not None else link
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    return pedidos


def _linhas(bm):
    return bm.registro_processos.contagem("2000-01-01 00:00:00")


def test_cada_canal_tem_a_sua_isca_com_o_lugar():
    assert {rotinas.canal_da_rotina(t) for t in rotinas.LUGAR_DA_ISCA} == set(rotinas.CANAIS)
    assert set(rotinas.LUGAR_DA_ISCA.values()) == {"canalafiliados", "viral", "grupopublico"}
    assert all(rotinas.conhecida(t) and rotinas.eh_isca(t) for t in rotinas.LUGAR_DA_ISCA)
    assert not rotinas.eh_isca("promo_achadinhos")


def test_isca_sem_o_link_nao_sai_nem_entra_no_historico(bm, relogio, envio, monkeypatch):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    pedidos = _conversao(monkeypatch)
    rodar(bm.disparar_mensagem("isca_cupons"))
    assert envio == [] and pedidos == []
    assert "isca_cupons" not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    assert any(l[1] == "rotina canal principal" and l[2] == "não saiu (sem o link da página dos cupons)" and l[4] == 0
               for l in _linhas(bm))


def test_isca_com_o_link_converte_com_a_marca_e_o_lugar_e_posta_o_texto_fixo(bm, relogio, envio, monkeypatch):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    pedidos = _conversao(monkeypatch)
    botoes = []
    postar = bm.bot.send_message

    async def com_botoes(chat, texto, **k):
        botoes.append(k.get("reply_markup"))
        return await postar(chat, texto, **k)
    monkeypatch.setattr(bm.bot, "send_message", com_botoes)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    # O link do post e o do Mandar no WhatsApp, que diz quem veio por um amigo.
    assert pedidos == [(PAGINA, ["viral", "cupons"]), (PAGINA, ["viral", "cupons", "amigo"])]
    # O de abrir vem em cima, com o link do próprio post (pedido do Rafael de 25/12/2026: "tem pra enviar mas não tem o
    # botão para abrir o link").
    (abrir,), (botao,) = botoes[0].inline_keyboard
    assert (abrir.text, abrir.url, abrir.style) == (rotinas.BOTAO_DOS_CUPONS, CONVERTIDO, "danger")
    assert botao.text == "Mandar no WhatsApp 💬"
    # O texto pronto abre como a mensagem de um amigo (26/12/2026).
    assert unquote(botao.url) == (f"https://wa.me/?text=Lembrei de você 😄 {rotinas.CUPONS_PARA_UM_AMIGO}\n{CONVERTIDO}\n\n"
                                  f"{rotinas.CONVITE_DA_CENTRAL}\n{bm.LINK_CANAL_ACHADINHOS}")
    assert len(envio) == 1
    chat, texto = envio[0]
    assert chat == bm.GRUPO_VIRAL_ID
    assert texto == f"{rotinas.TEXTO_DA_ISCA}\n{CONVERTIDO}" and PAGINA not in texto
    assert bm.ler_config_rotina()["historico_diario"]["contagem"]["isca_cupons_viral"] == ["15:00"]


def test_a_isca_sai_so_com_o_botao_de_abrir_quando_o_link_do_amigo_nao_converte(bm, relogio, envio, monkeypatch):
    relogio("15:00")
    _canal_aberto(bm, datetime.now(bm.fuso_horario).strftime("%Y-%m-%d"))
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})

    async def converter(link, sub_ids="geral", avisar_falha=True, **k):
        assert avisar_falha is ("amigo" not in sub_ids)        # o link que não vai ao post não conta como sem conversão
        return link if "amigo" in sub_ids else CONVERTIDO
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    (abrir,), = rodar(bm.botoes_da_isca("isca_cupons_viral", CONVERTIDO)).inline_keyboard
    assert len(envio) == 1 and abrir.url == CONVERTIDO


@pytest.mark.parametrize("tipo, link", [("link_grupo_viral", "LINK_GRUPO_VIRAL"), ("link_grupo_publico", "LINK_GRUPO_PUBLICO")])
def test_o_convite_do_canal_abre_o_whatsapp_e_o_telegram_com_ele_pronto(bm, relogio, monkeypatch, tipo, link):
    relogio("15:00")
    _canal_aberto(bm, datetime.now(bm.fuso_horario).strftime("%Y-%m-%d"))
    sub = bm.ler_submissao_config()
    sub.update({"grupo_id": -1001, "topicos_rotina": []})
    bm.salvar_submissao_config(sub)
    enviados = []

    async def send_message(chat, texto, **k):
        enviados.append((texto, k.get("reply_markup")))
        return SimpleNamespace(message_id=len(enviados))

    async def texto_do_convite(prompt, reserva, de_outro_canal=False):
        return "Chame um amigo!"

    async def sem_espera(_segundos):
        return None
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    monkeypatch.setattr(bm, "texto_do_convite", texto_do_convite)
    monkeypatch.setattr(bm.asyncio, "sleep", sem_espera)
    monkeypatch.setattr(bm, "contar_videos_pendentes", lambda chat: 0)
    rodar(bm.disparar_mensagem(tipo))
    (convite, sem_botao), (do_link, botoes) = enviados
    endereco = getattr(bm, link)
    assert (convite, sem_botao) == ("Chame um amigo!", None) and endereco in do_link
    (zap,), (telegram,) = botoes.inline_keyboard
    do_amigo = f"Lembrei de você 😄 {rotinas.PARA_UM_AMIGO[tipo]}"
    assert unquote(zap.url) == f"https://wa.me/?text={do_amigo}\n{endereco}"
    assert unquote(telegram.url) == f"https://t.me/share/url?url={endereco}&text={do_amigo}"


def test_isca_cujo_link_nao_converte_nao_sai(bm, relogio, envio, monkeypatch):
    # A conversão que falha devolve o link de antes: a isca não vai sem a marcação.
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    _conversao(monkeypatch, resposta=None)
    rodar(bm.disparar_mensagem("isca_cupons"))
    assert envio == []
    assert "isca_cupons" not in bm.ler_config_rotina()["historico_diario"]["contagem"]
    assert any(l[2] == "não saiu (o link da página dos cupons não converteu)" for l in _linhas(bm))


def test_isca_so_ganha_horario_com_o_link_guardado(bm, relogio):
    relogio("10:00")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)

    def iscas_na_grade():
        bm.scheduler.start()
        try:
            for escopo in ("principal", "viral", "publico"):
                bm.agendar_tarefas_diarias(escopo)
            return sorted(j.id for j in bm.scheduler.get_jobs() if "_isca_cupons" in j.id)
        finally:
            bm.scheduler.shutdown(wait=False)

    async def sem_link():
        return iscas_na_grade()
    assert rodar(sem_link()) == []

    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})

    async def com_link():
        return iscas_na_grade()
    ids = rodar(com_link())
    assert any(i.startswith("job_rotina_isca_cupons_0") for i in ids)
    assert any(i.startswith("job_rotina_isca_cupons_viral_") for i in ids)
    assert any(i.startswith("job_rotina_isca_cupons_publico_") for i in ids)

    # Cada robô com o link dele: só o Viral guardou o seu, e só a isca do Viral ganha horário.
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {rotinas.POR_LUGAR: {"isca_cupons_viral": {"link": PAGINA}}})

    async def so_o_viral():
        return iscas_na_grade()
    ids = rodar(so_o_viral())
    assert ids and all(i.startswith("job_rotina_isca_cupons_viral_") for i in ids)


def test_o_link_guardado_no_painel_vem_convertido_para_conferir(bm, Msg, Est, monkeypatch):
    pedidos = _conversao(monkeypatch)
    agendados = []
    monkeypatch.setattr(bm, "agendar_tarefas_diarias", lambda escopo="todos", manter_horarios=False:
                        agendados.append((escopo, manter_horarios)))
    estado = Est({"menu_origem": "espiao"}, bm.ConfigRotina.aguardando_link_da_isca)
    msg = Msg(f"olha o link: {PAGINA}")
    rodar(bm.salvar_link_da_isca(msg, estado))
    # O botão do painel do Viral guarda o link só do Viral (pedido do Rafael, 30/11/2026).
    assert bm.link_da_isca("isca_cupons_viral") == PAGINA
    assert bm.link_da_isca("isca_cupons") == "" and bm.link_da_isca("isca_cupons_publico") == ""
    assert pedidos == [(PAGINA, ["viral", "cupons"])]
    assert any(CONVERTIDO in s and "Canal Viral" in s for s in msg.saidas)
    # As outras rotinas de hoje ficam no horário já marcado; só a isca do Viral ganha o dela.
    assert agendados == [("viral", True)]
    assert estado.estado == bm.ConfigRotina.menu_principal
    assert bm.db.ler_config(rotinas.CHAVE_DA_ISCA)[rotinas.POR_LUGAR]["isca_cupons_viral"]["por"] == "painel"


def test_o_link_que_nao_converte_nao_e_guardado(bm, Msg, Est, monkeypatch):
    _conversao(monkeypatch, resposta=None)
    estado = Est({"menu_origem": "principal"}, bm.ConfigRotina.aguardando_link_da_isca)
    msg = Msg(PAGINA)
    rodar(bm.salvar_link_da_isca(msg, estado))
    assert bm.link_da_isca("isca_cupons") == ""
    assert estado.estado == bm.ConfigRotina.aguardando_link_da_isca
    msg = Msg("sem link nenhum")
    rodar(bm.salvar_link_da_isca(msg, estado))
    assert bm.link_da_isca("isca_cupons") == "" and "Não achei um link" in msg.saidas[-1]


def test_cada_isca_vem_a_parte_no_relatorio_de_vendas():
    # O pedido guardado de antes de 31/12/2026 traz a marca na frente do lugar, e entra na mesma conta.
    assert vendas.canal("viral-cupons") == vendas.canal("isca-viral") == vendas.canal("viral-cupons-amigo") == "viral-cupons"
    assert vendas.canal("achadinhos-foto-casa") == vendas.canal("achadinhos-casa") == "achadinhos"
    for lugar in rotinas.LUGAR_DA_ISCA.values():
        assert f"{lugar}-cupons" in vendas.NOMES_DOS_CANAIS


def test_checkup_nao_cobra_a_isca_sem_o_link(bm, relogio):
    import checkup
    relogio("21:30")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)

    def a_menos():
        resultado = checkup.rotinas_do_dia()
        return sorted(tipo for canal in resultado.values() for tipo, _f, _e, como in canal["fora_do_previsto"]
                      if como == "a menos" and rotinas.eh_isca(tipo))
    assert a_menos() == []
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    assert a_menos() == sorted(rotinas.LUGAR_DA_ISCA)
    # Com o link de cada robô, só cobra a isca do robô que guardou o dele.
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {rotinas.POR_LUGAR: {"isca_cupons_publico": {"link": PAGINA}}})
    assert a_menos() == ["isca_cupons_publico"]


def test_o_link_de_antes_vale_para_os_3_ate_cada_robo_guardar_o_dele():
    antes = {"link": PAGINA, "guardado_em": "2026-11-28 20:00"}
    assert all(rotinas.link_da_isca(antes, tipo) == PAGINA for tipo in rotinas.LUGAR_DA_ISCA)
    novo = "https://s.shopee.com.br/outra-pagina"
    dados = rotinas.com_o_link_da_isca(antes, "isca_cupons_publico", novo, "2026-11-30 15:00", "painel")
    assert rotinas.link_da_isca(dados, "isca_cupons_publico") == novo
    assert rotinas.link_da_isca(dados, "isca_cupons") == PAGINA == rotinas.link_da_isca(dados, "isca_cupons_viral")
    assert "link" not in dados
    assert rotinas.link_da_isca({}, "isca_cupons") == "" == rotinas.link_da_isca(None, "isca_cupons_viral")


def _pedido_guardado(bm, monkeypatch, resposta=CONVERTIDO):
    pedidos = _conversao(monkeypatch, resposta=resposta)
    agendados, enviados = [], []
    monkeypatch.setattr(bm, "agendar_tarefas_diarias", lambda escopo="todos", manter_horarios=False:
                        agendados.append((escopo, manter_horarios)))

    async def send_message(chat, texto, **k):
        enviados.append((chat, texto))
        return SimpleNamespace(message_id=len(enviados))
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    return pedidos, agendados, enviados


def test_o_pedido_do_claude_guarda_o_link_nos_3_como_o_botao_e_avisa(bm, monkeypatch):
    pedidos, agendados, enviados = _pedido_guardado(bm, monkeypatch)
    bm.db.salvar_config(rotinas.CHAVE_DO_PEDIDO_DA_ISCA, {"link": PAGINA, "lugares": list(rotinas.LUGAR_DA_ISCA)})
    rodar(bm.guardar_o_link_pedido_pelo_claude())
    assert all(bm.link_da_isca(tipo) == PAGINA for tipo in rotinas.LUGAR_DA_ISCA)
    por_lugar = bm.db.ler_config(rotinas.CHAVE_DA_ISCA)[rotinas.POR_LUGAR]
    assert {item["por"] for item in por_lugar.values()} == {"claude"}
    # Cada robô com a etiqueta dele, como pelo botão, e a grade de hoje de cada um.
    assert sorted(lugar for _link, (lugar, _cupons) in pedidos) == sorted(rotinas.LUGAR_DA_ISCA.values())
    assert sorted(agendados) == [("principal", True), ("publico", True), ("viral", True)]
    assert len(enviados) == 1 and enviados[0][0] == bm.ADMIN_ID
    assert enviados[0][1].count(CONVERTIDO) == 3 and PAGINA not in enviados[0][1]
    assert any(l[1] == "link da isca pedido pelo Claude" and l[2] == "guardado" and l[4] == 1 for l in _linhas(bm))
    # O pedido sai do banco: a volta seguinte não guarda de novo nem avisa outra vez.
    rodar(bm.guardar_o_link_pedido_pelo_claude())
    assert len(enviados) == 1 and len(pedidos) == 3


def test_o_pedido_do_claude_que_nao_converte_nao_guarda_e_diz(bm, monkeypatch):
    _pedidos, agendados, enviados = _pedido_guardado(bm, monkeypatch, resposta=None)
    bm.db.salvar_config(rotinas.CHAVE_DO_PEDIDO_DA_ISCA, {"link": PAGINA, "lugares": ["isca_cupons"]})
    rodar(bm.guardar_o_link_pedido_pelo_claude())
    assert bm.link_da_isca("isca_cupons") == "" and agendados == []
    assert len(enviados) == 1 and "não converteu" in enviados[0][1]
    assert any(l[1] == "link da isca pedido pelo Claude" and l[2] == "falhou" and l[4] == 0 for l in _linhas(bm))


def test_sem_pedido_do_claude_nada_acontece(bm, monkeypatch):
    pedidos, agendados, enviados = _pedido_guardado(bm, monkeypatch)
    rodar(bm.guardar_o_link_pedido_pelo_claude())
    assert pedidos == agendados == enviados == []


def test_o_pedido_cifrado_abre_so_com_um_link_da_shopee_e_lugares_de_isca(bm, monkeypatch, capsys):
    from cryptography.fernet import Fernet
    import json
    import registro_privado
    chave = Fernet.generate_key()

    def cifrar(dados):
        return Fernet(chave).encrypt(json.dumps(dados).encode()).decode()
    pedido = rotinas.abrir_o_pedido(cifrar({"link": f"o link: {PAGINA}"}), chave)
    assert pedido == {"link": PAGINA, "lugares": list(rotinas.LUGAR_DA_ISCA)}
    with pytest.raises(rotinas.PedidoRecusado):
        rotinas.abrir_o_pedido(cifrar({"link": "https://exemplo.com.br/cupons"}), chave)
    with pytest.raises(rotinas.PedidoRecusado):
        rotinas.abrir_o_pedido(cifrar({"link": PAGINA, "lugares": ["bom_dia"]}), chave)
    # No servidor, o pedido fica no banco para o bot_mestre, e o log não mostra o link.
    monkeypatch.setattr(registro_privado, "chave", lambda caminho=None: chave)
    assert rotinas.main(["pedir", cifrar({"link": PAGINA, "lugares": ["isca_cupons_viral"]})]) == 0
    import db
    guardado = db.ler_config(rotinas.CHAVE_DO_PEDIDO_DA_ISCA)
    assert guardado["link"] == PAGINA and guardado["lugares"] == ["isca_cupons_viral"]
    saida = capsys.readouterr().out
    assert PAGINA not in saida and "1 lugar" in saida
    assert rotinas.main(["pedir", "nada-cifrado"]) == 1
    assert PAGINA not in capsys.readouterr().out


# A segunda chance (P357 2 e P358 1): o produto do pedido de ontem que ficou sem pagar volta no post da isca
# de cupons do canal de onde veio o clique, com o link marcado com a segunda chance e o lugar.
ONTEM, ANTEONTEM, HOJE = "2026-12-03", "2026-12-02", "2026-12-04"


def _pedido(data, status, etiqueta, ident, nome, comissao, hora="10:00"):
    return {"data": data, "status": status, "etiqueta": etiqueta, "hora": hora,
            "itens": [{"id": ident, "nome": nome, "qtd": 1, "comissao": comissao, "tipo": ""}]}


def _pedidos_de_teste():
    return {
        "a": _pedido(ONTEM, "UNPAID", "viral", "111", "Organizador de gavetas", 1.0),
        "b": _pedido(ONTEM, "CANCELLED", "isca-viral", "222", "Garrafa térmica", 2.0, hora="11:00"),
        "c": _pedido(ONTEM, "UNPAID", "canalafiliados", "333", "Do outro canal", 9.0),
        "d": _pedido(ANTEONTEM, "UNPAID", "viral", "444", "De anteontem", 9.0),
        "e": _pedido(ONTEM, "COMPLETED", "viral", "555", "Pago", 9.0),
        "f": _pedido(ONTEM, "UNPAID", "viral", "666", "Pago depois", 5.0),
        "g": _pedido(HOJE, "PENDING", "", "666", "Pago depois", 5.0),
        "h": _pedido(ONTEM, "INVALID", "viral", "777", "Inválido", 9.0),
    }


def test_a_segunda_chance_escolhe_o_nao_pago_de_ontem_do_canal_que_paga_mais():
    pedidos = _pedidos_de_teste()
    # O cancelado da isca do Viral conta como do Viral e paga mais; o pago depois, o de anteontem, o pago e o
    # inválido ficam de fora.
    assert vendas.produto_de_segunda_chance(pedidos, ONTEM, "viral") == {"id": "222", "nome": "Garrafa térmica"}
    assert vendas.produto_de_segunda_chance(pedidos, ONTEM, "canalafiliados") == {"id": "333", "nome": "Do outro canal"}
    assert vendas.produto_de_segunda_chance(pedidos, ONTEM, "grupopublico") is None
    # No empate da comissão, o da compra mais tarde.
    empate = {"x": _pedido(ONTEM, "UNPAID", "viral", "1", "Cedo", 1.0, hora="08:00"),
              "y": _pedido(ONTEM, "UNPAID", "viral", "2", "Tarde", 1.0, hora="21:00")}
    assert vendas.produto_de_segunda_chance(empate, ONTEM, "viral")["id"] == "2"


def test_a_segunda_chance_vem_a_parte_no_relatorio_e_o_lugar_junta_canal_isca_e_chance():
    assert vendas.canal("viral-chance") == vendas.canal("chance-viral") == "viral-chance"
    for lugar in rotinas.LUGAR_DA_ISCA.values():
        assert f"{lugar}-chance" in vendas.NOMES_DOS_CANAIS
        for etiqueta in (lugar, f"{lugar}-video", f"{lugar}-cupons", f"{lugar}-chance", f"isca-{lugar}", f"chance-{lugar}",
                         f"{lugar}-algo"):
            assert vendas.lugar_do_pedido(etiqueta) == lugar
    assert vendas.lugar_do_pedido("") == ""


def test_o_nome_na_segunda_chance_nunca_acaba_numa_palavra_solta(bm, monkeypatch):
    """31/12/2026, 19h24: o nome do anúncio foi ao Viral cortado em "... Dos Rosas Para 🛒"."""
    ontem = (datetime.now(bm.fuso_horario) - timedelta(days=1)).strftime("%Y-%m-%d")

    async def do_item(_ident):
        return "https://shopee.com.br/product/9/222"

    async def convertido(_link, _etiquetas):
        return CONVERTIDO
    monkeypatch.setattr(bm.api_shopee, "link_do_item", do_item)
    monkeypatch.setattr(bm.api_shopee, "converter_link_shopee", convertido)

    def linha(nome):
        monkeypatch.setattr(bm, "ler_banco_pedidos", lambda: {"a": _pedido(ontem, "UNPAID", "viral", "222", nome, 2.0)})
        texto, link = rodar(bm.linha_da_segunda_chance("isca_cupons_viral")).split("\n")
        assert link == CONVERTIDO
        return texto
    assert linha("Organizador de gavetas") == "Ontem quase levaram: Organizador de gavetas 🛒"
    assert (linha("100 Forminhas Brigadeiro Docinho 4 Pétalas Dos Rosas Para Festa Casamento Aniversário")
            == "Ontem quase levaram: 100 Forminhas Brigadeiro Docinho 4 Pétalas Dos Rosas 🛒")
    assert (linha("Organizador de Gavetas Multiuso Kit com 6 Peças Plástico Resistente Para Cozinha e Banheiro")
            == "Ontem quase levaram: Organizador de Gavetas Multiuso Kit com 6 Peças Plástico 🛒")


def test_o_link_do_item_confere_o_id_que_a_api_devolve(monkeypatch):
    respostas = {"222": (True, {"itemId": 222, "productLink": "https://shopee.com.br/product/9/222"}),
                 "333": (True, {"itemId": 999, "productLink": "https://shopee.com.br/product/9/999"}),
                 "444": (True, None), "555": (False, None)}
    pedidos = []

    async def consultar(loja, item, campos):
        pedidos.append(loja)
        return respostas[str(item)]
    monkeypatch.setattr(api_shopee, "_consultar_um_produto", consultar)
    assert rodar(api_shopee.link_do_item("222")) == "https://shopee.com.br/product/9/222"
    assert rodar(api_shopee.link_do_item("333")) is None
    assert rodar(api_shopee.link_do_item("444")) is None
    assert rodar(api_shopee.link_do_item("555")) is None
    assert rodar(api_shopee.link_do_item("abc")) is None
    assert pedidos == [None, None, None, None]
    # A oferta inteira, para o achadinho do que já vendeu, confere o id do mesmo jeito.
    assert rodar(api_shopee.oferta_do_item(222))["itemId"] == 222 and "priceMax" in api_shopee.CAMPOS_DA_OFERTA
    assert [rodar(api_shopee.oferta_do_item(item)) for item in ("333", "444", "555", "abc", None)] == [None] * 5


def _isca_do_viral(bm, relogio, monkeypatch, link_do_item):
    relogio("15:00")
    hoje = datetime.now(bm.fuso_horario)
    ontem = (hoje - timedelta(days=1)).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje.strftime("%Y-%m-%d"))
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    bm.salvar_banco_pedidos({"a": _pedido(ontem, "UNPAID", "viral", "222", "Garrafa térmica", 2.0)})

    async def link(item):
        return link_do_item
    monkeypatch.setattr(api_shopee, "link_do_item", link)
    return _conversao(monkeypatch)


def test_a_isca_leva_o_produto_nao_pago_de_ontem_com_o_link_da_segunda_chance(bm, relogio, envio, monkeypatch):
    anuncio = "https://shopee.com.br/product/9/222"
    pedidos = _isca_do_viral(bm, relogio, monkeypatch, anuncio)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    assert pedidos == [(PAGINA, ["viral", "cupons"]), (anuncio, ["viral", "chance"]), (PAGINA, ["viral", "cupons", "amigo"])]
    assert len(envio) == 1
    assert envio[0][1] == (f"{rotinas.TEXTO_DA_ISCA}\n{CONVERTIDO}\n"
                           f"Ontem quase levaram: Garrafa térmica 🛒\n{CONVERTIDO}")


def test_sem_o_link_do_produto_a_isca_sai_sem_a_segunda_chance(bm, relogio, envio, monkeypatch):
    pedidos = _isca_do_viral(bm, relogio, monkeypatch, None)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    assert pedidos == [(PAGINA, ["viral", "cupons"]), (PAGINA, ["viral", "cupons", "amigo"])]
    assert envio[0][1] == f"{rotinas.TEXTO_DA_ISCA}\n{CONVERTIDO}"


def test_a_isca_de_outro_canal_nao_leva_o_nao_pago_do_viral(bm, relogio, envio, monkeypatch):
    pedidos = _isca_do_viral(bm, relogio, monkeypatch, "https://shopee.com.br/product/9/222")
    rodar(bm.disparar_mensagem("isca_cupons"))
    assert pedidos == [(PAGINA, ["canalafiliados", "cupons"]), (PAGINA, ["canalafiliados", "cupons", "amigo"])]
    assert envio[0][1] == f"{rotinas.TEXTO_DA_ISCA}\n{CONVERTIDO}"


def test_a_rotina_que_sai_enquanto_a_isca_converte_o_link_nao_perde_a_marca_do_dia(bm, relogio, envio, monkeypatch):
    # 23/12/2026: a isca do Canal Afiliados e o convite dos Achadinhos do Grupo Público saíram quase juntos. A isca, que
    # tinha lido a configuração antes, gravou por cima da marca do convite, e, depois do deploy, o bot o mandou de novo
    # (11:17 e 11:30).
    relogio("11:15")
    hoje = datetime.now(bm.fuso_horario).strftime("%Y-%m-%d")
    _canal_aberto(bm, hoje)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    agora = datetime.now(bm.fuso_horario)

    async def converter(link, sub_ids="geral", **_k):
        if "amigo" not in sub_ids:
            bm.anotar_o_disparo("promo_achadinhos_publico", agora)
        return CONVERTIDO
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    rodar(bm.disparar_mensagem("isca_cupons_viral"))
    assert bm.ler_config_rotina()["historico_diario"]["contagem"] == {"promo_achadinhos_publico": ["11:15"],
                                                                      "isca_cupons_viral": ["11:15"]}


def test_o_disparo_anotado_soma_no_dia_e_comeca_de_novo_no_seguinte(bm):
    agora = datetime(2026, 12, 23, 8, 5, tzinfo=bm.fuso_horario)
    bm.anotar_o_disparo("bom_dia", agora)
    bm.anotar_o_disparo("incentivo", agora.replace(hour=10))
    bm.anotar_o_disparo("incentivo", agora.replace(hour=15))
    dados = bm.ler_config_rotina()
    assert (dados["ultimo_bom_dia"], dados["hora_ultimo_bom_dia"]) == ("2026-12-23", "08:05")
    assert dados["historico_diario"] == {"data": "2026-12-23", "contagem": {"bom_dia": ["08:05"], "incentivo": ["10:05", "15:05"]}}
    bm.anotar_o_disparo("incentivo", agora.replace(day=24))
    assert bm.ler_config_rotina()["historico_diario"] == {"data": "2026-12-24", "contagem": {"incentivo": ["08:05"]}}

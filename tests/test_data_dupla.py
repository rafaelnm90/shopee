"""Os avisos das datas duplas (P377 1): a véspera às 19h e o post sem notificação à 0h da data, com a isca de cupons."""
from datetime import date, datetime
from types import SimpleNamespace

import pytest
import time_machine

import api_shopee
import rotinas
from conftest import rodar

PAGINA = "https://s.shopee.com.br/cupons-teste"
CONVERTIDO = "https://s.shopee.com.br/aviso-convertido"
GRUPO_PUBLICO = -1001234567890


def _instante(bm, dia, mes, hora, minuto=0, ano=2026):
    return datetime(ano, mes, dia, hora, minuto, tzinfo=bm.fuso_horario)


@pytest.fixture
def envio(bm, monkeypatch):
    """(chat, texto, tópico, sem_som) de cada mensagem que o bot mandou; a IA não pode ser chamada."""
    enviados = []

    async def send_message(chat, texto, message_thread_id=None, disable_notification=None, reply_markup=None, **k):
        enviados.append((chat, texto, message_thread_id, disable_notification))
        # O link do aviso também abre pelo botão, em cima do Mandar no WhatsApp (pedido do Rafael de 25/12/2026).
        (abrir,), (para_o_amigo,) = reply_markup.inline_keyboard
        assert (abrir.text, abrir.url) == (rotinas.BOTAO_DOS_CUPONS, texto.split("\n")[-1])
        assert para_o_amigo.url.startswith("https://wa.me/")
        return SimpleNamespace(message_id=len(enviados))

    async def ia(prompt):
        pytest.fail("o aviso da data dupla não passa pela IA")
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    monkeypatch.setattr(bm, "gerar_mensagem_gemini", ia)
    return enviados


@pytest.fixture
def conversao(monkeypatch):
    pedidos = []
    resposta = {"link": CONVERTIDO}

    async def converter(link, sub_ids="geral", **k):
        pedidos.append((link, list(sub_ids)))
        return resposta["link"] if resposta["link"] is not None else link
    monkeypatch.setattr(api_shopee, "converter_link_shopee", converter)
    return SimpleNamespace(pedidos=pedidos, resposta=resposta)


@pytest.fixture
def lugares(bm, monkeypatch):
    """O link da página dos cupons guardado, o Grupo Público com o Geral e um tópico das rotinas, e nada pausado; sem a Central."""
    monkeypatch.setattr(bm, "ESPELHO_ACHADINHOS_DESTINO", None)
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {"link": PAGINA})
    sub = bm.ler_submissao_config()
    sub.update({"grupo_id": GRUPO_PUBLICO, "topicos_rotina": ["1", "55"]})
    bm.salvar_submissao_config(sub)
    r = bm.ler_config_rotina()
    r.update({"pausado": False, "pausado_viral": False, "pausado_publico": False})
    bm.salvar_config_rotina(r)


def _linhas(bm):
    return [l for l in bm.registro_processos.contagem("2000-01-01 00:00:00") if l[1] == bm.PROCESSO_DA_DATA_DUPLA]


def test_a_data_dupla_e_o_dia_igual_ao_mes():
    assert rotinas.data_dupla(date(2026, 12, 12)) == "12.12"
    assert rotinas.data_dupla(date(2027, 1, 1)) == "1.1"
    assert rotinas.data_dupla(date(2026, 11, 11)) == "11.11"
    assert rotinas.data_dupla(date(2026, 12, 11)) is None
    assert rotinas.data_dupla(date(2026, 12, 21)) is None


def test_na_vespera_as_19h_os_tres_lugares_recebem_o_aviso_com_som(bm, envio, conversao, lugares):
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert {(chat, topico) for chat, _t, topico, _s in envio} == {
        (bm.GRUPO_ID, None), (bm.GRUPO_VIRAL_ID, None), (GRUPO_PUBLICO, None), (GRUPO_PUBLICO, 55)}
    esperado = rotinas.texto_da_data(rotinas.TEXTO_DA_VESPERA, date(2026, 12, 12)) + "\n" + CONVERTIDO
    assert all(texto == esperado and sem_som is False for _c, texto, _t, sem_som in envio)
    assert "Amanhã é 12.12" in esperado
    # O link de cada lugar leva a etiqueta dele, a dos cupons e a da data dupla; o do Mandar no WhatsApp, a de quem veio
    # por um amigo.
    assert sorted(etiquetas for _l, etiquetas in conversao.pedidos) == sorted(
        [lugar, "cupons", etiqueta] for lugar in rotinas.LUGAR_DA_ISCA.values()
        for etiqueta in (rotinas.ETIQUETA_DA_DATA_DUPLA, rotinas.ETIQUETA_DO_AMIGO))
    assert all(link == PAGINA for link, _e in conversao.pedidos)
    assert sorted((l[2], l[3], l[4]) for l in _linhas(bm)) == sorted(
        ("enviado (vespera)", tipo, 1) for tipo in rotinas.LUGAR_DA_ISCA)


def test_tres_dias_antes_sai_o_lembrete_do_carrinho(bm, envio, conversao, lugares):
    # Pela aula 326 do curso 25 (24/12/2026): quem monta o carrinho antes compra na data, e o clique vale 7 dias.
    momento = datetime(2026, 12, 29, 12, 0, tzinfo=bm.fuso_horario)
    rodar(bm.avisos_da_data_dupla(momento))
    assert len(envio) == 4 and all(sem_som is False for _c, _t, _topico, sem_som in envio)
    texto = envio[0][1]
    assert "Faltam 3 dias para o 1.1" in texto and "na noite de 31/12" in texto and texto.endswith(CONVERTIDO)
    # Uma vez por lugar, e nada fora da hora nem nos outros dias.
    for dia, hora in ((29, 12), (29, 13), (29, 15), (28, 12), (30, 12)):
        rodar(bm.avisos_da_data_dupla(datetime(2026, 12, dia, hora, 30, tzinfo=bm.fuso_horario)))
    assert len(envio) == 4
    assert {l[2] for l in _linhas(bm)} == {"enviado (lembrete)"}


def test_a_0h_da_data_o_post_sai_sem_notificacao(bm, envio, conversao, lugares):
    rodar(bm.avisos_da_data_dupla(_instante(bm, 12, 12, 0)))
    assert len(envio) == 4
    esperado = rotinas.texto_da_data(rotinas.TEXTO_DO_DIA_DUPLO, date(2026, 12, 12)) + "\n" + CONVERTIDO
    assert all(texto == esperado and sem_som is True for _c, texto, _t, sem_som in envio)
    assert "Começou o 12.12" in esperado


def test_cada_aviso_sai_uma_vez_por_lugar(bm, envio, conversao, lugares):
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19, 30)))
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 20, 59)))
    assert len(envio) == 4
    rodar(bm.avisos_da_data_dupla(_instante(bm, 12, 12, 0)))
    rodar(bm.avisos_da_data_dupla(_instante(bm, 12, 12, 1, 30)))
    assert len(envio) == 8 and [s for *_r, s in envio] == [False] * 4 + [True] * 4


@pytest.mark.parametrize("dia, mes, hora, minuto", [
    (11, 12, 18, 59),   # antes das 19h da véspera
    (11, 12, 21, 0),    # passada a janela do atrasado
    (12, 12, 2, 0),     # passada a janela do post da 0h
    (12, 12, 19, 0),    # o 13/12 não é data dupla
    (10, 12, 19, 0),    # o 11/12 não é data dupla (a véspera é o dia 11)
    (13, 12, 0, 0),     # o 13/12 não é data dupla
])
def test_fora_da_vespera_e_do_dia_nada_sai(bm, envio, conversao, lugares, dia, mes, hora, minuto):
    rodar(bm.avisos_da_data_dupla(_instante(bm, dia, mes, hora, minuto)))
    assert envio == [] and conversao.pedidos == [] and _linhas(bm) == []


def test_o_aviso_que_o_bot_desligado_perdeu_sai_dentro_da_janela(bm, envio, conversao, lugares):
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 20, 40)))
    assert len(envio) == 4 and all(not s for *_r, s in envio)


def test_sem_o_link_nao_sai_e_nao_e_falha(bm, envio, conversao, lugares):
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {})
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert envio == [] and conversao.pedidos == []
    assert sorted((l[2], l[4]) for l in _linhas(bm)) == [
        ("não saiu (vespera: sem o link da página dos cupons)", None)] * 3


def test_o_link_de_cada_lugar_vale_so_ali(bm, envio, conversao, lugares):
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {rotinas.POR_LUGAR: {"isca_cupons_viral": {"link": PAGINA}}})
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert [(chat, topico) for chat, _t, topico, _s in envio] == [(bm.GRUPO_VIRAL_ID, None)]


def test_o_que_nao_converteu_tenta_de_novo_na_janela(bm, envio, conversao, lugares):
    conversao.resposta["link"] = None
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert envio == []
    assert {(l[2], l[4]) for l in _linhas(bm)} == {("não saiu (vespera: o link da página dos cupons não converteu)", 0)}
    conversao.resposta["link"] = CONVERTIDO
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19, 30)))
    assert len(envio) == 4


def test_o_telegram_que_recusa_um_lugar_nao_segura_os_outros(bm, envio, conversao, lugares, monkeypatch):
    enviar = bm.bot.send_message

    async def recusa_no_viral(chat, texto, **k):
        if chat == bm.GRUPO_VIRAL_ID:
            raise RuntimeError("recusado")
        return await enviar(chat, texto, **k)
    monkeypatch.setattr(bm.bot, "send_message", recusa_no_viral)
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert {chat for chat, *_r in envio} == {bm.GRUPO_ID, GRUPO_PUBLICO}
    assert ("não saiu (vespera: o Telegram recusou)", "isca_cupons_viral", 0) in {(l[2], l[3], l[4]) for l in _linhas(bm)}
    # Na tentativa seguinte, só o Viral, que não saiu.
    monkeypatch.setattr(bm.bot, "send_message", enviar)
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19, 30)))
    assert [chat for chat, *_r in envio[3:]] == [bm.GRUPO_VIRAL_ID]


def test_com_as_rotinas_do_lugar_pausadas_ali_nao_sai(bm, envio, conversao, lugares):
    r = bm.ler_config_rotina()
    r["pausado_publico"] = True
    bm.salvar_config_rotina(r)
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert {chat for chat, *_r in envio} == {bm.GRUPO_ID, bm.GRUPO_VIRAL_ID}
    assert ("não saiu (vespera: rotinas pausadas)", "isca_cupons_publico") in {(l[2], l[3]) for l in _linhas(bm)}


def test_sem_o_grupo_publico_configurado_so_os_canais(bm, envio, conversao, lugares):
    sub = bm.ler_submissao_config()
    sub["grupo_id"] = None
    bm.salvar_submissao_config(sub)
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert {chat for chat, *_r in envio} == {bm.GRUPO_ID, bm.GRUPO_VIRAL_ID}


def test_sem_o_horario_dado_vale_o_relogio(bm, envio, conversao, lugares):
    with time_machine.travel(_instante(bm, 11, 12, 19, 0), tick=False):
        rodar(bm.avisos_da_data_dupla())
    assert len(envio) == 4


def test_os_avisos_sao_marcados_por_3_dias(bm, envio, conversao, lugares):
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    rodar(bm.avisos_da_data_dupla(_instante(bm, 12, 12, 0)))
    assert set(bm.db.ler_config(bm.CHAVE_DOS_AVISOS_DA_DATA_DUPLA, {})) == {"2026-12-11 vespera", "2026-12-12 dia"}
    rodar(bm.avisos_da_data_dupla(_instante(bm, 31, 12, 19)))
    assert set(bm.db.ler_config(bm.CHAVE_DOS_AVISOS_DA_DATA_DUPLA, {})) == {"2026-12-31 vespera"}
    assert "Amanhã é 1.1" in envio[-1][1]


def test_na_vespera_o_rafael_recebe_o_texto_pronto_para_o_whatsapp_uma_vez(bm, conversao, lugares, monkeypatch):
    # 22/12/2026 (P449 1, pela aula 303 do curso 25): só no privado dele, com o link da etiqueta própria e o botão de
    # copiar com o texto inteiro, que cabe nas 256 letras do Telegram; fora da véspera, nada, e uma vez por data.
    enviados = []

    async def send_message(chat, texto, reply_markup=None, **k):
        enviados.append((chat, texto, reply_markup.inline_keyboard[0][0]))
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 10, 12, 19, 5)))
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 12, 12, 19, 5)))
    assert enviados == []
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 11, 12, 19, 5)))
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 11, 12, 19, 35)))
    [(chat, texto, botao)] = enviados
    pronto = rotinas.texto_da_data(rotinas.TEXTO_DO_WHATSAPP, date(2026, 12, 12), link=CONVERTIDO)
    assert chat == bm.ADMIN_ID and f"<code>{pronto}</code>" in texto and botao.copy_text.text == pronto
    assert "12.12" in pronto and pronto.endswith(CONVERTIDO) and len(pronto) <= 256
    assert conversao.pedidos == [(PAGINA, [rotinas.ETIQUETA_DO_WHATSAPP, "cupons", rotinas.ETIQUETA_DA_DATA_DUPLA])]
    import vendas
    assert vendas.canal("whatsapp-cupons-datadupla") == vendas.canal("isca-whatsapp-datadupla") == "whatsapp-cupons"
    assert "whatsapp-cupons" in vendas.NOMES_DOS_CANAIS


def test_o_que_a_shopee_anunciou_para_a_data_vai_nos_quatro_textos_so_nela(bm, envio, conversao, lugares, monkeypatch):
    # 27/12/2026 (P449 1, da aula 146 do curso 26): o número da página inicial da Shopee vale só para a data dele, e as outras
    # datas saem sem número nenhum, com o texto de sempre.
    monkeypatch.setattr(rotinas, "ANUNCIADO_PELA_SHOPEE", {date(2027, 1, 1): "R$ 17 milhões em cupons"})
    numero, enviados = " Ela anunciou R$ 17 milhões em cupons. ", []
    for momento in (datetime(2026, 12, 29, 12, 0), datetime(2026, 12, 31, 19, 0), datetime(2027, 1, 1, 0, 0)):
        rodar(bm.avisos_da_data_dupla(momento.replace(tzinfo=bm.fuso_horario)))
        texto = envio[-1][1]
        assert numero in texto and "1.1 na Shopee" in texto and texto.endswith(CONVERTIDO) and "{" not in texto
    assert len(envio) == 12

    async def send_message(chat, texto, reply_markup=None, **k):
        enviados.append(reply_markup.inline_keyboard[0][0].copy_text.text)
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    rodar(bm.texto_da_vespera_para_o_whatsapp(datetime(2026, 12, 31, 19, 5, tzinfo=bm.fuso_horario)))
    assert len(enviados) == 1 and numero in enviados[0] and enviados[0].endswith(CONVERTIDO)
    for modelo in (rotinas.TEXTO_DO_LEMBRETE, rotinas.TEXTO_DA_VESPERA, rotinas.TEXTO_DO_DIA_DUPLO, rotinas.TEXTO_DO_WHATSAPP):
        texto = rotinas.texto_da_data(modelo, date(2027, 2, 2), vespera="01/02", link=CONVERTIDO)
        assert "2.2 na Shopee" in texto and "anunciou" not in texto and "  " not in texto


def test_o_anunciado_e_de_uma_data_dupla_e_cabe_no_botao_de_copiar():
    # O botão de copiar do Telegram aceita 256 letras, e o link convertido da Shopee tem umas 30.
    link = "https://s.shopee.com.br/" + "x" * 12
    for dia in rotinas.ANUNCIADO_PELA_SHOPEE:
        assert rotinas.data_dupla(dia), dia
        assert len(rotinas.texto_da_data(rotinas.TEXTO_DO_WHATSAPP, dia, link=link)) <= 256


def test_o_texto_do_whatsapp_sem_o_link_convertido_tenta_de_novo_depois(bm, conversao, lugares, monkeypatch):
    enviados = []

    async def send_message(chat, texto, **k):
        enviados.append(chat)
    monkeypatch.setattr(bm.bot, "send_message", send_message)
    conversao.resposta["link"] = None       # a API devolve o link como veio: não convertido, não vai
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 11, 12, 19, 5)))
    assert enviados == []
    conversao.resposta["link"] = CONVERTIDO
    rodar(bm.texto_da_vespera_para_o_whatsapp(_instante(bm, 11, 12, 19, 35)))
    assert enviados == [bm.ADMIN_ID]


def test_o_bot_agenda_a_vespera_o_dia_e_a_volta(bm):
    fonte = open(bm.__file__, encoding="utf-8").read()
    for job in ("data_dupla_vespera", "data_dupla_dia", "data_dupla_atrasada"):
        assert f"id='{job}'" in fonte


@pytest.fixture
def central(bm, lugares, monkeypatch):
    """A Central de Achadinhos, com o garimpo das ofertas; devolve o grupo e o tópico das ofertas do dia."""
    monkeypatch.setattr(bm, "ESPELHO_ACHADINHOS_DESTINO", "-1009")
    monkeypatch.setattr(bm, "ESPELHO_ACHADINHOS_TOPICO", "247")
    bm.salvar_achadinhos_config({"nichos": [{"nome": "Casa", "destino": "-1009", "keywords": ["pote"]}]})
    return -1009, 247


def test_a_central_recebe_os_tres_avisos_nas_ofertas_do_dia_com_a_etiqueta_dela(bm, envio, conversao, central):
    # O grupo de quem compra ficava sem os cupons da data (26/12/2026).
    for momento in (datetime(2026, 12, 29, 12, 5, tzinfo=bm.fuso_horario), datetime(2026, 12, 31, 19, 5, tzinfo=bm.fuso_horario),
                    datetime(2026, 12, 31, 19, 30, tzinfo=bm.fuso_horario), datetime(2027, 1, 1, 0, 1, tzinfo=bm.fuso_horario)):
        rodar(bm.avisos_da_data_dupla(momento))
    na_central = [(topico, sem_som) for chat, _texto, topico, sem_som in envio if chat == central[0]]
    assert na_central == [(central[1], False), (central[1], False), (central[1], True)] and len(envio) == 3 * 5
    assert ["achadinhos", "cupons", rotinas.ETIQUETA_DA_DATA_DUPLA] in [etiquetas for _link, etiquetas in conversao.pedidos]
    import vendas
    for etiqueta in ("achadinhos-cupons-datadupla", "isca-central-datadupla"):
        assert vendas.NOMES_DOS_CANAIS[vendas.canal(etiqueta)] == "Avisos das datas duplas na Central de Achadinhos"


def test_na_central_o_link_e_o_de_outro_lugar_e_sem_o_garimpo_nada_sai(bm, envio, conversao, central):
    bm.db.salvar_config(rotinas.CHAVE_DA_ISCA, {rotinas.POR_LUGAR: {"isca_cupons_viral": {"link": PAGINA}}})
    bm.salvar_achadinhos_config({"nichos": []})
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    assert [chat for chat, *_r in envio] == [bm.GRUPO_VIRAL_ID]
    bm.salvar_achadinhos_config({"nichos": [{"nome": "Casa"}]})
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19, 30)))
    assert [chat for chat, *_r in envio] == [bm.GRUPO_VIRAL_ID, central[0]]


def test_cada_aviso_na_central_vai_no_lugar_de_um_achadinho(bm, envio, conversao, central, monkeypatch, relogio):
    # Nenhum post a mais: o garimpo seguinte sai com um achadinho a menos.
    rodar(bm.avisos_da_data_dupla(_instante(bm, 11, 12, 19)))
    relogio("15:00")
    buscados = []

    async def nada():
        return None

    async def escolher(palavras):
        buscados.append(palavras)
        return None, ""
    for nome in ("achadinho_do_que_vendeu", "achadinho_da_exclusiva", "achadinho_da_epoca", "achadinho_do_clima"):
        monkeypatch.setattr(bm, nome, nada)
    monkeypatch.setattr(bm, "escolher_achadinho", escolher)
    monkeypatch.setattr(bm, "sortear_nichos_organico", lambda nichos, config: nichos * 2)
    rodar(bm.processar_garimpo_automatico(forcado=True))
    assert len(buscados) == 2       # o pedido no painel não perde nenhum
    rodar(bm.processar_garimpo_automatico())
    assert len(buscados) == 3
    rodar(bm.processar_garimpo_automatico())
    assert len(buscados) == 5

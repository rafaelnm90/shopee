"""A Chave da Shopee 🔑 (Acessos do Servidor): a chave da API de afiliado trocada pelo Rafael pelo bot (01/01/2027, 19h54)."""
import hashlib
import json
from datetime import datetime, timedelta

import pytest

from conftest import consultar, inserir, rodar

import api_shopee
import chave_shopee
import db

# Montadas em pedaços: chave inteira num teste parece segredo de verdade para o GitGuardian.
NOVA, OUTRA = "AB12" * 8, "CD34" * 8
CONFIGURACOES = "CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)"
LINK, CURTO = "https://shopee.com.br/product/1/2", "https://s.shopee.com.br/novo"


class Api:
    """A API de afiliado de mentira: só reconhece a chave de `valem` e confere a assinatura do pedido, como a de verdade."""
    valem, pedidos, conversoes, fora = {}, [], [], False

    def __init__(self, *_a, **_k): pass

    async def __aenter__(self): return self

    async def __aexit__(self, *_): return False

    def post(self, _url, headers=None, data=None, **_k):
        if Api.fora:
            raise OSError("sem rede")
        partes = dict(p.split("=", 1) for p in headers["Authorization"][len("SHA256 "):].split(", "))
        app_id, hora = partes["Credential"], partes["Timestamp"]
        Api.pedidos.append(app_id)
        certa = hashlib.sha256(f"{app_id}{hora}{data}{Api.valem.get(app_id)}".encode()).hexdigest()
        if app_id not in Api.valem or partes["Signature"] != certa:
            return Resposta({"errors": [{"message": "error [10020]: Invalid Signature", "extensions": {"code": 10020}}]})
        consulta = json.loads(data)["query"]
        if "generateShortLink" in consulta:
            return Resposta({"data": {"generateShortLink": {"shortLink": CURTO}}})
        if "conversionReport" in consulta:
            return Resposta({"data": {"conversionReport": {"nodes": [{"orders": [{"orderId": o}]} for o in Api.conversoes]}}})
        return Resposta({"data": {"productOfferV2": {"nodes": [{"itemId": 1, "productName": "Pote", "priceMin": "9"}]}}})


class Resposta:
    status = 200

    def __init__(self, dados):
        self.dados = dados

    async def __aenter__(self): return self

    async def __aexit__(self, *_): return False

    async def json(self, content_type=None): return self.dados

    async def text(self): return json.dumps(self.dados)


@pytest.fixture
def api(monkeypatch):
    inserir(CONFIGURACOES)
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_ID", "11111111111")
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_SECRET", "antiga")
    monkeypatch.setattr(api_shopee, "_ultima_lida", None)
    monkeypatch.setattr(api_shopee.aiohttp, "ClientSession", Api)
    Api.valem, Api.pedidos, Api.conversoes, Api.fora = {"11111111111": "antiga"}, [], [], False
    esperas = []

    async def dormir(segundos):
        esperas.append(segundos)
        if Api.quando_espera:
            Api.quando_espera(len(esperas))
    Api.quando_espera = None
    monkeypatch.setattr(api_shopee.asyncio, "sleep", dormir)
    Api.esperas = esperas
    return Api


def test_a_chave_do_bot_vale_na_hora_antes_da_do_servidor(api):
    assert api_shopee.credenciais() == ("11111111111", "antiga") and chave_shopee.guardada_em() == ""
    assert rodar(api_shopee.converter_link_shopee(LINK)) == CURTO
    api.valem = {"11111111111": NOVA}
    chave_shopee.guardar("11111111111", NOVA, datetime(2027, 1, 1, 21, 40))
    assert api_shopee.credenciais() == ("11111111111", NOVA) and chave_shopee.guardada_em() == "2027-01-01 21:40"
    assert rodar(api_shopee.converter_link_shopee(LINK)) == CURTO and len(api.pedidos) == 2
    # A do parceiro continua assinando com a dele.
    api.valem["222"] = "dele"
    assert rodar(api_shopee.converter_link_shopee(LINK, app_id="222", app_secret="dele")) == CURTO and api.pedidos[-1] == "222"


def test_o_banco_que_falha_na_leitura_mantem_a_ultima_chave_lida(api, monkeypatch):
    chave_shopee.guardar("11111111111", NOVA)
    assert api_shopee.credenciais()[1] == NOVA

    def caiu():
        raise OSError("banco")
    monkeypatch.setattr(chave_shopee, "guardada", caiu)
    assert api_shopee.credenciais()[1] == NOVA


@pytest.mark.parametrize("texto, achado", [
    (NOVA, ("", NOVA)), (f"AppID: 18300000001\nSenha: {NOVA}", ("18300000001", NOVA)), (f"  {NOVA} 18300000001 ", ("18300000001", NOVA)),
    ("18300000001", ("18300000001", "")), ("como faço?", ("", "")), (NOVA[:16] + " " + NOVA[16:], ("", "")), ("", ("", "")), (None, ("", "")),
    ("1" * 30, ("", "")), ("https://affiliate.shopee.com.br/open_api", ("", ""))])
def test_a_senha_e_o_app_id_dentro_do_texto(texto, achado):
    assert chave_shopee.no_texto(texto) == achado


def test_na_troca_o_link_espera_a_chave_nova_em_vez_de_sair_sem_a_marcacao(api):
    # Ele tocou em Redefinir: a antiga parou de valer, e a nova chega ao bot duas esperas depois.
    api.valem = {"11111111111": NOVA}
    chave_shopee.abrir_a_troca()
    api.quando_espera = lambda quantas: chave_shopee.guardar("11111111111", NOVA) if quantas == 4 else None
    assert rodar(api_shopee.converter_link_shopee(LINK)) == CURTO
    assert api.esperas == [*api_shopee.PAUSAS_ENTRE_TENTATIVAS, api_shopee.ESPERA_DA_TROCA, api_shopee.ESPERA_DA_TROCA]
    # A busca de ofertas também.
    chave_shopee.guardar("11111111111", "velha")
    chave_shopee.abrir_a_troca()
    del api.esperas[:]
    api.quando_espera = lambda quantas: chave_shopee.guardar("11111111111", NOVA)
    assert [o["itemId"] for o in rodar(api_shopee.buscar_ofertas_shopee("pote"))] == [1] and api.esperas == [api_shopee.ESPERA_DA_TROCA]


def test_fora_da_troca_a_chave_recusada_desiste_logo_e_o_parceiro_nunca_espera(api, monkeypatch):
    avisos = []
    monkeypatch.setattr(api_shopee, "_registrar_sem_conversao", lambda motivo, *_a, **_k: avisos.append(motivo[2]))
    api.valem = {"11111111111": NOVA}
    assert rodar(api_shopee.converter_link_shopee(LINK)) == LINK
    # A tela aberta há mais tempo que a janela dela não segura mais nada.
    chave_shopee.abrir_a_troca(datetime.now() - chave_shopee.JANELA_DA_TROCA - timedelta(seconds=1))
    assert rodar(api_shopee.converter_link_shopee(LINK)) == LINK
    chave_shopee.abrir_a_troca()
    assert rodar(api_shopee.converter_link_shopee(LINK, app_id="222", app_secret="x")) == LINK
    assert api.esperas == list(api_shopee.PAUSAS_ENTRE_TENTATIVAS) * 3 and avisos == [10020] * 3


# --- A tela no bot ---

@pytest.fixture
def tela(bm, api):
    return bm.painel_acessos


def _registro():
    return consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = 'Shopee: chave da API trocada'")


def _mandar(tela, texto, Msg, Est):
    msg, est = Msg(texto), Est(estado=tela.AcessosFluxo.aguardando_chave_da_shopee)
    rodar(tela.salvar_chave_da_shopee(msg, est))
    return msg, est


def test_a_tela_ensina_a_trocar_e_segura_os_links(tela, Msg, Est):
    msg, est = Msg(tela.CHAVE_DA_SHOPEE), Est()
    rodar(tela.pedir_chave_da_shopee(msg, est))
    texto = msg.saidas[-1]
    assert chave_shopee.PAGINA in texto and "Redefinir" in texto and "a de sempre" in texto and "60 minutos" in texto
    assert rodar(est.get_state()) == tela.AcessosFluxo.aguardando_chave_da_shopee.state and chave_shopee.troca_aberta()
    botoes = [b.text for linha in tela.teclado_painel().keyboard for b in linha]
    assert tela.CHAVE_DA_SHOPEE in botoes and "a de sempre" in tela.texto_painel(tela.ler_acessos())


def test_a_chave_boa_e_testada_guardada_e_a_mensagem_apagada(tela, api, Msg, Est):
    chave_shopee.abrir_a_troca()
    api.valem = {"11111111111": NOVA}
    msg, _est = _mandar(tela, f"  {NOVA}", Msg, Est)
    assert chave_shopee.guardada() == ("11111111111", NOVA) and msg.apagada and not chave_shopee.troca_aberta()
    assert "Chave nova no ar" in msg.saidas[0] and "trocada em" in msg.saidas[-1]
    assert not any(NOVA in saida for saida in msg.saidas) and _registro() == ("guardada e testada", "", 1)


def _quem_recebe(bm, texto, estado):
    """O nome da função que o bot chama para um texto do Rafael no privado, na ordem em que ele procura: o bot_mestre e os painéis."""
    from types import SimpleNamespace
    msg = SimpleNamespace(text=texto, caption=None, photo=None, video=None, document=None, animation=None, audio=None, voice=None,
                          contact=None, sticker=None, media_group_id=None, message_thread_id=None, reply_to_message=None,
                          message_id=1, content_type="text", new_chat_members=None, left_chat_member=None, entities=None,
                          chat=SimpleNamespace(id=bm.ADMIN_ID, type="private"), from_user=SimpleNamespace(id=bm.ADMIN_ID, is_bot=False))
    for router in (bm.dp, *bm.dp.sub_routers):
        for handler in router.message.handlers:
            if rodar(handler.check(msg, raw_state=estado, state=None, bot=None, event_from_user=msg.from_user))[0]:
                return handler.callback.__name__
    return ""


def test_a_chave_colada_depois_de_o_painel_voltar_sozinho_tambem_vale(bm, tela, api, Msg, Est):
    """
    Com 15 min parado, o painel volta ao Painel Inicial, e o login no site do afiliado, com código, pode passar disso: a chave colada
    ficava sem resposta na conversa, com a de antes já sem valer.
    """
    assert _quem_recebe(bm, NOVA, None) == ""                                     # sem a tela aberta antes, é um texto qualquer
    chave_shopee.abrir_a_troca(datetime.now() - timedelta(minutes=40))
    for estado in (None, tela.AcessosFluxo.menu.state, tela.AcessosFluxo.aguardando_chave_da_shopee.state):
        for texto in (NOVA, f"AppID 99999999999\nSenha {NOVA}"):
            assert _quem_recebe(bm, texto, estado) == "salvar_chave_da_shopee", (estado, texto[:5])
    assert _quem_recebe(bm, "bom dia", None) == _quem_recebe(bm, f"https://shopee.com.br/x?y={NOVA}", None) == ""
    # Ela é testada, guardada e apagada como na tela, e a tela deixa de esperar.
    api.valem = {"11111111111": NOVA}
    msg = Msg(NOVA)
    rodar(tela.salvar_chave_da_shopee(msg, Est()))
    assert chave_shopee.guardada() == ("11111111111", NOVA) and msg.apagada and "Chave nova no ar" in msg.saidas[0]
    assert not chave_shopee.chegou_fora_da_tela(OUTRA)
    # A tela de ontem não conta: um código qualquer colado na conversa não vira a chave.
    chave_shopee.abrir_a_troca(datetime.now() - chave_shopee.ACEITA_FORA_DA_TELA - timedelta(seconds=1))
    assert _quem_recebe(bm, OUTRA, None) == ""


def test_a_senha_que_a_shopee_ainda_nao_conhece_e_testada_de_novo(api):
    api.valem = {}
    api.quando_espera = lambda quantas: api.valem.update({"11111111111": NOVA}) if quantas == 2 else None
    assert rodar(chave_shopee.conferir("11111111111", NOVA)) == chave_shopee.VALE and api.esperas == list(chave_shopee.ESPERAS_DO_TESTE)


@pytest.mark.parametrize("fora, trecho, detalhe", [(False, "recusou", "recusada"), (True, "não respondeu", "sem resposta")])
def test_a_chave_ruim_nao_e_guardada_e_a_tela_continua_esperando(tela, api, Msg, Est, fora, trecho, detalhe):
    api.fora = fora
    msg, est = _mandar(tela, NOVA, Msg, Est)
    assert chave_shopee.guardada() is None and trecho in msg.saidas[-1] and msg.apagada and _registro() == ("não guardada", detalhe, 0)
    assert rodar(est.get_state()) == tela.AcessosFluxo.aguardando_chave_da_shopee.state


def test_a_mesma_chave_de_hoje_e_o_que_nao_e_chave(tela, api, monkeypatch, Msg, Est):
    monkeypatch.setattr(api_shopee, "SHOPEE_APP_SECRET", NOVA)
    api.valem = {"11111111111": NOVA}
    msg, _est = _mandar(tela, NOVA, Msg, Est)
    assert "já usam" in msg.saidas[-1] and "Redefinir" in msg.saidas[-1] and msg.apagada and chave_shopee.guardada() is None
    msg, _est = _mandar(tela, "como faço?", Msg, Est)
    assert "não parece a senha" in msg.saidas[-1] and not msg.apagada and api.pedidos == []


def test_o_app_id_novo_so_entra_com_os_pedidos_da_mesma_conta(tela, api, Msg, Est):
    db.salvar_config("banco_pedidos", {"2701AAA": {}, "2701BBB": {}})
    api.valem, api.conversoes = {"99999999999": NOVA}, ["2701CCC"]
    msg, _est = _mandar(tela, f"AppID 99999999999 Senha {NOVA}", Msg, Est)
    assert "outra conta" in msg.saidas[-1] and chave_shopee.guardada() is None and _registro() == ("não guardada", "outra conta", 0)
    api.conversoes = ["2701CCC", "2701BBB"]
    _mandar(tela, f"AppID 99999999999 Senha {NOVA}", Msg, Est)
    assert chave_shopee.guardada() == ("99999999999", NOVA)


def test_cancelar_volta_aos_acessos_sem_mudar_nada(bm, tela, Msg, Est):
    msg, est = Msg("Cancelar ❌"), Est(estado=tela.AcessosFluxo.aguardando_chave_da_shopee)
    rodar(bm.cancelar_fluxo_global(msg, est))
    assert "Nada foi alterado" in msg.saidas[0] and tela.CHAVE_DA_SHOPEE in str(tela.teclado_painel()) and chave_shopee.guardada() is None


def test_a_chave_recusada_nao_tira_a_etiqueta_e_os_produtos_do_relatorio_de_vendas(bm, api, monkeypatch):
    # O relatório completo só é largado quando a API recusa um campo dele; largado, ele só volta quando o bot reinicia.
    monkeypatch.setattr(bm, "_relatorio_completo", True)
    monkeypatch.setattr(bm.asyncio, "sleep", api_shopee.asyncio.sleep)
    api.valem = {"11111111111": NOVA}
    assert rodar(bm.buscar_dados_financeiros_shopee(3)) == [] and bm._relatorio_completo
    chave_shopee.guardar("11111111111", NOVA)
    api.conversoes = ["2701AAA"]
    assert len(rodar(bm.buscar_dados_financeiros_shopee(3))) == 1 and bm._relatorio_completo


def test_cada_lugar_que_usa_a_chave_e_testado_e_o_log_so_diz_sim_nao_e_contagens(bm, api, capsys):
    """Rafael, 01/01/2027, 21h25: "Verifique se o servidor precisa dessa senha ou então outro lugar q precisa?"."""
    db.salvar_config("banco_pedidos", {"P1": {}})
    api.conversoes = ["P1", "P9"]
    de_antes = (api_shopee.SHOPEE_APP_ID, api_shopee.SHOPEE_APP_SECRET)
    inserir("INSERT INTO parceiros (nome, app_id, app_secret) VALUES ('um', '22223333', ?)", OUTRA)
    inserir("INSERT INTO parceiros (nome, app_id, app_secret) VALUES ('sem chave', '', '')")
    api.valem = {de_antes[0]: NOVA, "22223333": OUTRA}
    chave_shopee.guardar(de_antes[0], NOVA)
    assert chave_shopee.main() == 0
    log = capsys.readouterr().out
    assert log.splitlines() == [
        "a chave dos robôs veio pelo bot: sim", "os links saem com ela: sim", "a busca de ofertas responde com ela: sim",
        "o relatório de vendas vem com ela, da mesma conta: sim", "a de antes, no .env, ainda vale: não",
        "parceiros com a chave deles: 1, e valem 1", "parceiros com a sua chave de antes: 0"]
    assert not any(segredo in log for segredo in (*de_antes, NOVA, OUTRA, "22223333"))
    # O parceiro cadastrado com a chave do Rafael de antes aparece: os links dele parariam de sair com a marcação.
    inserir("INSERT INTO parceiros (nome, app_id, app_secret) VALUES ('ele mesmo', ?, ?)", *de_antes)
    lugares = dict(rodar(chave_shopee.onde_vale()))
    assert lugares["parceiros com a chave deles"] == "2, e valem 1" and lugares["parceiros com a sua chave de antes"] == "1"
    # Sem a chave pelo bot, a do .env é a dos robôs, e não há uma de antes para conferir.
    db.salvar_config(chave_shopee.CHAVE_CONFIG, {})
    api.valem = {de_antes[0]: de_antes[1]}
    lugares = dict(rodar(chave_shopee.onde_vale()))
    assert lugares["a chave dos robôs veio pelo bot"] == "não" and lugares["os links saem com ela"] == "sim"
    assert "a de antes, no .env, ainda vale" not in lugares

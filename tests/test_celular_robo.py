"""Celular do robô (Shopee Vídeo 🎬 → Celular do Robô 📱): achar na rede privada, parear pelo bot e conectar."""
import json
import os
from datetime import datetime, timedelta

import pytest

from conftest import consultar, rodar

IP = "100.70.1.2"


def _textos(teclado):
    return [b.text for linha in teclado.keyboard for b in linha]


@pytest.fixture
def cr(monkeypatch):
    import celular_robo
    monkeypatch.setattr(celular_robo.shutil, "which", lambda nome: f"/usr/bin/{nome}")
    return celular_robo


@pytest.fixture(autouse=True)
def de_verdade(monkeypatch):
    """
    Nos testes, a sonda do adb do celular e o teste do certificado, sem rede, e a conexão sem
    a porta fixa (P382 1) e sem o preparo do celular (P386 1); os testes deles recebem os de
    verdade (com um servidor local, ou o adb de mentira de cada um).
    """
    import celular_robo
    reais = {"sonda": celular_robo.adb_do_celular_responde,
             "certificado": celular_robo.certificado_do_celular_chega,
             "fixar": celular_robo.fixar_a_porta,
             "preparar": celular_robo.preparar_o_celular}
    monkeypatch.setattr(celular_robo, "preparar_o_celular", lambda alvo=None: None)
    # A porta fixa fica fechada, como num celular que ainda não a abriu (os testes dela a abrem).
    monkeypatch.setattr(celular_robo, "adb_do_celular_responde",
                        lambda ip, porta, prazo=0: None if porta == celular_robo.PORTA_FIXA else True)
    monkeypatch.setattr(celular_robo, "certificado_do_celular_chega", lambda ip, porta, prazo=0: None)
    monkeypatch.setattr(celular_robo, "fixar_a_porta", lambda ip, porta, nome="celular", **_k: (True, nome))
    monkeypatch.setattr(celular_robo, "PAUSA_ENTRE_RECONEXOES", 0)
    return reais


def _rede(*pares):
    return json.dumps({"BackendState": "Running", "Peer": {
        str(i): {"HostName": nome, "OS": so, "Online": online, "TailscaleIPs": [ip, "fd7a::1"]}
        for i, (nome, so, online, ip) in enumerate(pares)}})


class AdbFalso:
    """Respostas do adb e do tailscale por comando; guarda o que foi pedido."""

    def __init__(self, rede, pair="Successfully paired to x [guid=adb-1]", connect="connected to x"):
        self.rede, self.pair, self.connect, self.pedidos = rede, pair, connect, []

    def __call__(self, *partes, timeout=0):
        self.pedidos.append(partes)
        if partes[0] == "tailscale":
            return 0, self.rede
        if partes[1] == "pair":
            return (0 if "Successfully" in self.pair else 1), self.pair
        if partes[1] == "connect":
            return 0, self.connect
        if "get-state" in partes:
            return 0, "device"
        prop = partes[-1]
        return 0, {"ro.product.manufacturer": "motorola", "ro.product.model": "moto g84 5G",
                   "ro.build.version.release": "14"}.get(prop, "")


@pytest.mark.parametrize("texto, esperado", [
    ("123456 37123", ("123456", 37123)), ("37123 123456", ("123456", 37123)),
    ("Código 123456\nIP e porta 192.168.0.5:37123", ("123456", 37123)),
    ("12345 37123", None), ("123456", None), ("123456 37123 41000", None), ("abc", None),
])
def test_codigo_e_porta_do_pareamento_em_qualquer_ordem(cr, texto, esperado):
    assert cr.interpretar_pareamento(texto) == esperado


@pytest.mark.parametrize("texto, esperado", [
    ("41235", 41235), ("192.168.0.5:41235", 41235), ("porta 41235", 41235), ("80", None), ("abc", None),
    ("41235 37123", None),
])
def test_porta_da_conexao(cr, texto, esperado):
    assert cr.interpretar_porta(texto) == esperado


def test_acha_so_os_android_da_rede_os_ligados_primeiro(cr, monkeypatch):
    rede = _rede(("servidor", "linux", True, "100.70.0.1"), ("moto-velho", "android", False, "100.70.9.9"),
                 ("moto-g84", "android", True, IP))
    monkeypatch.setattr(cr.av, "_rodar", AdbFalso(rede))
    assert cr.celulares_na_rede() == [{"nome": "moto-g84", "ip": IP, "online": True},
                                      {"nome": "moto-velho", "ip": "100.70.9.9", "online": False}]


def test_pareia_e_conecta_sem_guardar_o_codigo(cr, monkeypatch):
    adb = AdbFalso(_rede(("moto-g84", "android", True, IP)))
    monkeypatch.setattr(cr.av, "_rodar", adb)
    assert cr.parear(IP, 37123, "123456") == (True, "")
    assert ("adb", "pair", f"{IP}:37123", "123456") in adb.pedidos
    assert cr.conectar(IP, 41235) == (True, "motorola moto g84 5G, Android 14")
    assert cr.endereco() == f"{IP}:41235" and cr.conectado()
    assert "123456" not in json.dumps(cr.ler())                          # o código não fica no banco


def test_codigo_errado_explica_em_palavras_simples(cr, monkeypatch):
    adb = AdbFalso(_rede(), pair="Failed: Wrong password or connection was dropped.")
    monkeypatch.setattr(cr.av, "_rodar", adb)
    ok, motivo = cr.parear(IP, 37123, "000000")
    assert not ok and "código não confere" in motivo and IP not in motivo
    assert not cr.ler().get("pareado_em")


def _painel(bm, cr, monkeypatch, rede, **adb):
    monkeypatch.setattr(cr.av, "_rodar", AdbFalso(rede, **adb))
    return bm.painel_shopee_video


def test_botao_no_painel_e_tela_do_celular(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP)))
    assert "Celular do Robô 📱" in _textos(sv.teclado_robo(sv.ler_config()))
    msg, est = Msg("Celular do Robô 📱"), Est()
    rodar(sv.celular_handler(msg, est))
    assert "moto-g84</b> ✅ ligado" in msg.saidas[0] and "Pareado: ⏳ ainda não" in msg.saidas[0]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state


def test_pareamento_pelo_bot_apaga_a_mensagem_do_codigo(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP)))
    est = Est()
    rodar(sv.pedir_pareamento(Msg("Parear Celular 🔗"), est))
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_pareamento.state
    codigo = Msg("123456 37123")
    rodar(sv.receber_pareamento(codigo, est))
    assert codigo.apagada and "Pareado" in codigo.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_porta.state
    assert "123456" not in json.dumps(rodar(est.get_data()))
    porta = Msg("41235")
    rodar(sv.receber_porta(porta, est))
    assert "Celular conectado:</b> motorola moto g84 5G, Android 14" in porta.saidas[-2]
    assert "✅ conectado" in porta.saidas[-1]


def test_codigo_recusado_volta_para_a_tela_do_celular(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP)),
                 pair="Failed: Wrong password or connection was dropped.")
    est = Est(dados={"celular_ip": IP}, estado=sv.ShopeeVideoFluxo.aguardando_pareamento)
    msg = Msg("123456 37123")
    rodar(sv.receber_pareamento(msg, est))
    assert msg.apagada and "Não pareou: o código não confere" in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state


def test_sem_celular_na_rede_ou_com_dois_ligados(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", False, IP)))
    msg = Msg("Parear Celular 🔗")
    rodar(sv.pedir_pareamento(msg, Est()))
    assert "Não achei nenhum celular ligado" in msg.saidas[0]

    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP),
                                            ("celular-do-dia", "android", True, "100.70.3.3")))
    est = Est()
    rodar(sv.pedir_pareamento(Msg("Parear Celular 🔗"), est))
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_escolha_celular.state
    msg = Msg("moto-g84")
    rodar(sv.receber_escolha_celular(msg, est))
    assert "Parear o celular</b> (moto-g84)" in msg.saidas[-1] and rodar(est.get_data())["celular_ip"] == IP


def test_reconectar_so_depois_de_parear(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP)))
    msg = Msg("Reconectar Celular 🔄")
    rodar(sv.pedir_reconexao(msg, Est()))
    assert "ainda não foi pareado" in msg.saidas[0]
    cr.parear(IP, 37123, "123456")
    # Com a depuração desligada, não acha a porta sozinho e pede ao Rafael.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [])
    est, msg = Est(), Msg("Reconectar Celular 🔄")
    rodar(sv.pedir_reconexao(msg, est))
    assert "Não achei sozinho" in msg.saidas[1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.aguardando_porta.state


def test_explorar_no_celular_desconectado_nem_comeca(cr, monkeypatch, capsys):
    import postador_shopee_video as ps
    assert ps.explorar("tela", celular=True) is None
    assert "Celular do Robô" in capsys.readouterr().out


def test_passo_a_passo_para_refazer_depois_do_reset(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    tela = Msg("Celular do Robô 📱")
    rodar(sv.celular_handler(tela, Est()))
    assert "Passo a Passo 📖" in _textos(sv.teclado_celular()) and "resetar o Motorola" in tela.saidas[0]
    # Cada botão explicado, e sem nome de botão quebrado no texto.
    assert "O que cada botão faz" in tela.saidas[0] and "{" not in tela.saidas[0]
    msg, est = Msg("Passo a Passo 📖"), Est(estado=sv.ShopeeVideoFluxo.aguardando_porta)
    rodar(sv.passo_a_passo_handler(msg, est))
    texto = msg.saidas[0]
    for trecho in ("Shopee", "Tailscale", "VPN sempre ativa", "7 vezes", "Manter ativado",
                   "Depuração por Wi-Fi", "Parear Celular 🔗", "Reconectar Celular 🔄", "Disable key expiry"):
        assert trecho in texto
    # O Manter ativado com o texto que o Motorola mostra e o porquê (print do Rafael de 01/11).
    assert "Nunca deixar a tela em modo ocioso" in texto and "a tela não apaga" in texto
    assert len(texto) < 4096                                             # cabe numa mensagem do Telegram
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state


def test_ver_tela_do_celular_manda_o_link_so_conectado(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    assert "Ver Tela do Celular 🖥️" in _textos(sv.teclado_celular())
    abertas = []
    monkeypatch.setattr(sv.av, "abrir_tela", lambda celular=False: abertas.append(celular) or True)
    msg = Msg("Ver Tela do Celular 🖥️")
    rodar(sv.abrir_tela_handler(msg, Est()))
    assert "desconectado" in msg.saidas[0] and abertas == []             # nunca conectou

    monkeypatch.setattr(cr, "conectado", lambda: True)
    msg, est = Msg("Ver Tela do Celular 🖥️"), Est(estado=sv.ShopeeVideoFluxo.aguardando_porta)
    rodar(sv.abrir_tela_handler(msg, est))
    assert abertas == [True] and "link da tela chegou" in msg.saidas[-1] and "Terminei" in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state

    monkeypatch.setattr(sv.av, "abrir_tela", lambda celular=False: False)
    monkeypatch.setattr(sv.av, "_ler_estado_tela", lambda: "erro: o túnel não deu endereço")
    msg = Msg("Ver Tela do Celular 🖥️")
    rodar(sv.abrir_tela_handler(msg, Est()))
    assert "A tela não abriu (o túnel não deu endereço)" in msg.saidas[-1]


def test_acha_a_porta_aberta_da_depuracao(cr):
    # Só portas que o teste controla: as vizinhas da porta aberta podem estar em uso por outro programa da máquina.
    # A presa sem ouvir recusa a conexão, como a porta fechada do celular.
    import socket
    servidor = socket.socket()
    servidor.bind(("127.0.0.1", 0))
    servidor.listen()
    porta = servidor.getsockname()[1]
    calada = socket.socket()
    calada.bind(("127.0.0.1", 0))
    try:
        assert cr.portas_abertas("127.0.0.1", [calada.getsockname()[1], porta]) == [porta]
    finally:
        servidor.close()
        calada.close()


def test_reconecta_sozinho_procurando_a_porta_nova(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000, 39999, 41000])
    tentadas = []
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: tentadas.append(porta) or (
        (True, "moto g(100)") if porta == 41000 else (False, "o celular recusou")))
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    # A porta guardada é tentada uma vez, depois de desfazer a conexão presa; na busca, não de novo.
    # (Os comandos "shell" são a leitura do motivo da queda, na volta.)
    assert [p for p in pedidos if "shell" not in p] == [("adb", "devices"), ("adb", "disconnect", f"{IP}:37000")]
    assert tentadas == [37000, 39999, 41000]


def test_conexao_presa_volta_na_porta_guardada_sem_procurar_outra(cr, monkeypatch):
    # 24/10, 15:09: o robô disse "Depuração desligada" com ela ligada; o adb tinha ficado preso.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: pytest.fail("não devia procurar outra porta"))
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)") if porta == 37000 else (False, "x"))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert pedidos == [("adb", "devices"), ("adb", "disconnect", f"{IP}:37000")]


def test_porta_guardada_aberta_que_nao_conecta_nao_culpa_a_depuracao(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o celular ainda não autorizou este servidor"))
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and "responde no celular" in motivo and "não autorizou" in motivo
    assert "desligada" not in motivo


def test_porta_aberta_que_nao_conecta_reinicia_o_adb_do_servidor_e_tenta_de_novo(cr, monkeypatch):
    # 31/10, 16:09: a porta da depuração respondia, o adb não conectava, e o Retomar também não
    # achava o celular. O servidor do adb preso volta com o kill-server (as chaves do pareamento
    # ficam), e o robô tenta de novo antes de pedir o pareamento.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)") if ("adb", "kill-server") in pedidos
                        else (False, "o adb vê o celular desligado (offline)"))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert ("adb", "kill-server") in pedidos


@pytest.mark.parametrize("saida, motivo", [
    ("error: device offline", "o adb vê o celular desligado (offline)"),
    ("failed to connect to x: Connection reset by peer",
     "o adb não conseguiu (tente de novo; o adb disse: failed to connect to …: Connection reset by peer)"),
])
def test_motivo_do_adb_diz_o_que_o_adb_respondeu_sem_o_endereco(cr, saida, motivo):
    assert cr._motivo((1, saida.replace("x", f"{IP}:37000"))) == motivo


@pytest.mark.parametrize("resposta, esperado", [
    ((0, "device"), "adb: device"), ((1, "error: device offline"), "adb: offline"),
    ((1, "error: device unauthorized"), "adb: não autorizado"), (None, "adb: sem resposta"),
])
def test_estado_do_celular_so_com_estados_e_numeros(cr, monkeypatch, resposta, esperado):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000, 41000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: resposta)
    linha = cr.descrever_estado()
    assert esperado in linha and "porta guardada: aberta" in linha and "portas abertas no celular: 2" in linha
    # O log do android.yml é público: nem o endereço nem a porta.
    assert IP not in linha and "37000" not in linha


@pytest.mark.parametrize("dados, online, portas, motivo", [
    ({}, True, [41000], "ainda não foi pareado"),
    ({"ip": IP, "pareado_em": "x"}, False, [41000], "não está na rede privada"),
    ({"ip": IP, "pareado_em": "x"}, True, [], "Depuração por Wi-Fi está desligada"),
])
def test_sem_achar_o_celular_diz_o_motivo(cr, monkeypatch, dados, online, portas, motivo):
    cr._gravar(**dados)
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": online}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: portas)
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: pytest.fail("não devia conectar"))
    ok, resultado = cr.reconectar_sozinho()
    assert not ok and motivo in resultado


def test_ocupado_ve_a_trava_de_outra_rodada(cr, monkeypatch, tmp_path):
    # O bot vê a rodada que ficou rodando na unidade própria depois de um reinício pela trava.
    monkeypatch.setattr(cr, "ARQUIVO_TRAVA", str(tmp_path / "celular.trava"))
    assert cr.ocupado() is False
    with cr.trava() as livre:
        assert livre and cr.ocupado() is True
    assert cr.ocupado() is False


@pytest.mark.parametrize("saida, motivo", [
    ("failed to authenticate to x", "pareie de novo"),
    ("failed to connect to x: Connection refused", "a porta mudou ou a depuração está desligada"),
    ("algo novo", "o adb não conseguiu"),
])
def test_motivo_do_adb_em_palavras_simples_sem_o_endereco(cr, saida, motivo):
    assert motivo in cr._motivo((1, saida.replace("x", f"{IP}:37000")))
    assert IP not in cr._motivo((1, saida.replace("x", f"{IP}:37000")))


# --- O pareamento vencido (31/10, 16:09: 7 dias depois do pareamento de 24/10, 16:05) ---

@pytest.mark.parametrize("saida, vencido", [
    ("failed to connect to x", True),                                    # a ligação abriu e o celular cortou
    ("failed to authenticate to x", True),
    ("failed to connect to 'x': Connection refused", False),             # a porta não abriu
    ("failed to connect to 'x': Connection timed out", False),
    ("failed to connect to x: Connection reset by peer", False),
])
def test_ligacao_aberta_que_o_celular_nao_aceita_pede_para_parear(cr, saida, vencido):
    # O Rafael mandou a porta certa duas vezes e o bot dizia "confira a porta": o celular não
    # reconhecia mais o servidor, e só parear de novo resolvia.
    motivo = cr._motivo((1, saida.replace("x", f"{IP}:41999")))
    assert cr.pede_pareamento(motivo) is vencido and IP not in motivo and "41999" not in motivo
    if vencido:
        assert "Parear Celular 🔗" in motivo and cr.OPCAO_DO_PRAZO in motivo


def test_o_botao_de_parear_no_motivo_e_o_do_painel(bm, cr):
    assert bm.painel_shopee_video.BOTAO_PAREAR in cr.COMO_PAREAR


def _vencido(cr):
    return cr._motivo((1, f"failed to connect to {IP}:41999"))


def test_porta_nova_que_nao_aceita_o_servidor_nao_culpa_a_porta(cr, monkeypatch):
    # 18:32: com a depuração desligada e ligada, a porta nova abriu, e o bot dizia que nenhuma
    # porta aberta era a da depuração.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41999])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, _vencido(cr)) if porta == 41999
                        else (False, "o celular recusou: a porta mudou ou a depuração está desligada"))
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and cr.pede_pareamento(motivo) and "nenhuma é a da Depuração" not in motivo


def test_porta_guardada_aberta_com_o_pareamento_vencido_pede_para_parear(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, _vencido(cr)))
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and cr.pede_pareamento(motivo) and motivo.startswith("a Depuração por Wi-Fi responde, mas")
    assert "se continuar" not in motivo


@pytest.mark.parametrize("resposta, prazo", [
    ((0, "0"), 0), ((0, "null"), 7), ((0, "604800000"), 7), ((0, "86400000"), 1),
    ((1, "error: device offline"), None), (None, None), ((0, "abc"), None),
])
def test_prazo_do_pareamento_lido_no_celular(cr, monkeypatch, resposta, prazo):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or resposta)
    assert cr.ler_prazo_da_autorizacao() == prazo
    # Só lê a configuração do Android: nada é mudado no celular.
    assert pedidos == [("adb", "-s", f"{IP}:37000", "shell", "settings", "get", "global", cr.CONFIG_DO_PRAZO)]


BATERIA_NA_TOMADA = ("Current Battery Service state:\n  AC powered: true\n  USB powered: false\n"
                     "  Wireless powered: false\n  Dock powered: false\n  status: 5\n  level: 100\n  scale: 100\n")
BATERIA_FORA = ("Current Battery Service state:\n  AC powered: false\n  USB powered: false\n"
                "  Wireless powered: false\n  status: 3\n  level: 37\n  scale: 100\n")


@pytest.mark.parametrize("bateria, manter, energia, texto", [
    (BATERIA_NA_TOMADA, "7\n", {"carregador": True, "bateria": 100, "manter_ativado": True},
     "no carregador, bateria 100%, Manter ativado ligado"),
    (BATERIA_FORA, "0", {"carregador": False, "bateria": 37, "manter_ativado": False},
     "fora do carregador, bateria 37%, Manter ativado desligado"),
    (BATERIA_FORA.replace("USB powered: false", "USB powered: true"), "null",
     {"carregador": True, "bateria": 37, "manter_ativado": False}, "no carregador, bateria 37%, Manter ativado desligado"),
    ("", "", {"carregador": None, "bateria": None, "manter_ativado": None},
     "carregador não lido, Manter ativado não lido"),
])
def test_carga_e_manter_ativado_lidos_no_celular(cr, bateria, manter, energia, texto):
    # Com a tela apagada (11/11/2026), o motivo diz se o celular saiu do carregador ou se o
    # Manter ativado foi desligado.
    assert cr.interpretar_energia(bateria, manter) == energia
    assert cr.descrever_energia(energia) == texto


@pytest.mark.parametrize("saida, acesa", [
    ("Power Manager State:\n  mDirty=0x0\n  mWakefulness=Awake\n  mWakefulnessChanging=false\n", True),
    ("Power Manager State:\n  mWakefulness=Asleep\n  mWakefulnessChanging=false\n", False),
    # O Moto Display (o relógio da tela apagada) é o Android cochilando.
    ("Power Manager State:\n  mWakefulness=Dozing\n", False),
    ("Power Manager State:\n  mWakefulness=Dreaming\n", True),
    ("Power Manager State:\n  mWakefulnessChanging=false\n", None),
    ("", None),
])
def test_tela_acesa_ou_apagada_pelo_estado_do_android(cr, saida, acesa):
    assert cr.interpretar_tela(saida) is acesa


def test_tela_lida_pelo_adb_sem_mudar_nada(cr, monkeypatch):
    assert cr.tela_acesa() is None
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar",
                        lambda *partes, timeout=0: pedidos.append(partes) or (0, "  mWakefulness=Asleep\n"))
    assert cr.tela_acesa() is False
    assert pedidos == [("adb", "-s", f"{IP}:37000", "shell", "dumpsys", "power")]
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, "error: device offline"))
    assert cr.tela_acesa() is None


def test_carga_lida_pelo_adb_sem_mudar_nada(cr, monkeypatch):
    assert cr.descrever_energia(None) == "carga não lida"
    assert cr.ler_energia() is None
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    respostas = {"battery": (0, BATERIA_FORA), cr.CONFIG_DA_TELA_ACESA: (0, "7")}
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or respostas[partes[-1]])
    assert cr.ler_energia() == {"carregador": False, "bateria": 37, "manter_ativado": True}
    # Só lê: a carga e a configuração do Android.
    assert pedidos == [("adb", "-s", f"{IP}:37000", "shell", "dumpsys", "battery"),
                       ("adb", "-s", f"{IP}:37000", "shell", "settings", "get", "global", cr.CONFIG_DA_TELA_ACESA)]
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, "error: device offline"))
    assert cr.ler_energia() is None


@pytest.mark.parametrize("saida, bloqueio", [
    ("ACTIVITY MANAGER ACTIVITIES (dumpsys activity activities)\n  KeyguardController:\n"
     "    mKeyguardShowing=true\n    mAodShowing=false\n    mKeyguardGoingAway=false\n", True),
    ("  KeyguardController:\n    mKeyguardShowing=false\n    mAodShowing=false\n", False),
    # Sem o "m" na frente, como em versões mais novas do Android.
    ("  KeyguardController:\n   KeyguardShowing=true AodShowing=false KeyguardGoingAway=false\n", True),
    ("  KeyguardController:\n    mAodShowing=false\n", None),
    ("", None),
])
def test_tela_de_bloqueio_pelo_estado_do_android(cr, saida, bloqueio):
    # Em 11/11/2026, das 08:27 às 09:33, a tela estava acesa no cadeado, e o robô não sabia (P203 1).
    assert cr.interpretar_bloqueio(saida) is bloqueio


def test_tela_de_bloqueio_lida_pelo_adb_sem_mudar_nada(cr, monkeypatch):
    assert cr.tela_de_bloqueio() is None
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes)
                        or (0, "  KeyguardController:\n    mKeyguardShowing=true\n"))
    assert cr.tela_de_bloqueio() is True
    assert pedidos == [("adb", "-s", f"{IP}:37000", "shell", "dumpsys", "activity", "activities")]
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, "error: device offline"))
    assert cr.tela_de_bloqueio() is None


def test_acender_a_tela_so_como_o_botao_de_ligar(cr, monkeypatch):
    # P203 1: acende a tela (a tecla de acordar, que com a tela acesa não faz nada) e lê de novo; nunca
    # desbloqueia (nem arrasta, nem a tecla de menu, nem o comando que tira a tela de bloqueio).
    assert cr.acender_tela() is None
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    monkeypatch.setattr(cr.time, "sleep", lambda s: None)
    pedidos = []
    respostas = {"keyevent": (0, ""), "dumpsys": (0, "  mWakefulness=Awake\n")}
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes)
                        or respostas[partes[4] if partes[3] == "shell" and partes[4] == "dumpsys" else partes[5]])
    assert cr.acender_tela() is True
    assert pedidos == [("adb", "-s", f"{IP}:37000", "shell", "input", "keyevent", "KEYCODE_WAKEUP"),
                       ("adb", "-s", f"{IP}:37000", "shell", "dumpsys", "power")]
    respostas["dumpsys"] = (0, "  mWakefulness=Asleep\n")
    assert cr.acender_tela() is False
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, "error: device offline"))
    assert cr.acender_tela() is None


def test_prazo_anotado_de_hora_em_hora_e_na_hora_pelo_painel(cr, monkeypatch):
    from datetime import datetime, timedelta
    from fuso import fuso_horario
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    lidas = []
    monkeypatch.setattr(cr, "ler_prazo_da_autorizacao", lambda: lidas.append(1) or 7)
    agora = datetime(2026, 10, 31, 19, 0, tzinfo=fuso_horario)
    assert cr.anotar_prazo(agora=agora) == 7 and lidas == [1]
    assert cr.ler()["prazo_da_autorizacao"] == 7 and cr.ler()["prazo_lido_em"] == "2026-10-31 19:00:00"
    assert cr.anotar_prazo(agora=agora + timedelta(minutes=30)) == 7 and lidas == [1]
    assert cr.anotar_prazo(agora=agora + timedelta(minutes=61)) == 7 and lidas == [1, 1]
    assert cr.anotar_prazo(forcar=True, agora=agora + timedelta(minutes=62)) == 7 and len(lidas) == 3


def test_qr_do_pareamento_no_formato_do_android_e_senha_nova_a_cada_vez(cr):
    # P149 2 (05/11/2026): o pareamento também pelo QR que o Motorola lê na Depuração por Wi-Fi.
    nome, senha, texto = cr.novo_qr()
    assert texto == f"WIFI:T:ADB;S:{nome};P:{senha};;" and nome.startswith("robo-") and len(senha) == 12
    assert senha.isalnum() and nome[5:].isalnum() and cr.novo_qr()[1] != senha
    assert cr.imagem_do_qr(texto)[:4] == b"\x89PNG"


def test_pareamento_pelo_qr_acha_a_porta_nova_pela_rede_privada(cr, monkeypatch):
    # O QR foi feito para o celular achar o computador no mesmo Wi-Fi; pela rede privada o servidor
    # procura a porta que o celular abre depois de ler o QR e pareia nela com a senha do QR.
    varreduras = iter([[39615], [39615], [39615, 41001]])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: next(varreduras, [39615, 41001]))
    pedidos = []
    monkeypatch.setattr(cr, "parear", lambda ip, porta, senha: pedidos.append((ip, porta, senha)) or (porta == 41001, ""))

    def relogio(passo):
        tempos = iter(range(0, 10000, passo))
        return lambda: next(tempos)
    ok, motivo = cr.parear_pelo_qr(IP, "senha", {39615}, relogio=relogio(10), pausa=lambda s: None)
    assert ok and pedidos == [(IP, 41001, "senha")]
    # Sem porta nova até o fim da espera: o QR não foi lido a tempo.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [39615])
    ok, motivo = cr.parear_pelo_qr(IP, "senha", {39615}, espera=300, relogio=relogio(60), pausa=lambda s: None)
    assert not ok and "não achei a porta do pareamento" in motivo
    # A porta nova que não pareia é tentada no máximo duas vezes, e o motivo traz o que o adb disse.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [39615, 41001])
    pedidos.clear()
    monkeypatch.setattr(cr, "parear", lambda ip, porta, senha: pedidos.append(porta) or (False, "o código não confere"))
    ok, motivo = cr.parear_pelo_qr(IP, "senha", {39615}, espera=300, relogio=relogio(30), pausa=lambda s: None)
    assert not ok and pedidos == [41001, 41001] and "não pareou (o código não confere)" in motivo


def test_parear_por_qr_manda_o_qr_pareia_conecta_e_apaga_o_qr(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    assert "Parear por QR 📷" in _textos(sv.teclado_celular())
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [39615])
    monkeypatch.setattr(cr, "novo_qr", lambda: ("robo-teste", "senha", "WIFI:T:ADB;S:robo-teste;P:senha;;"))
    pedidos = []
    monkeypatch.setattr(cr, "parear_pelo_qr", lambda ip, senha, antes, avisar=None: pedidos.append((ip, senha, antes))
                        or (True, ""))
    monkeypatch.setattr(cr, "reconectar_sozinho", lambda **_k: (True, "moto g(100)"))

    def com_foto(msg):
        enviadas = []

        async def answer_photo(foto, caption="", **_):
            enviadas.append(Msg(caption, saidas=msg.saidas))
            enviadas[-1].foto = foto
            return enviadas[-1]
        msg.answer_photo = answer_photo
        return enviadas
    msg = Msg("Parear por QR 📷")
    enviadas = com_foto(msg)
    rodar(sv.pedir_pareamento_pelo_qr(msg, Est()))
    # O QR em PNG, com o caminho no Motorola; a porta procurada é a que não estava aberta antes.
    assert enviadas[0].foto.data[:4] == b"\x89PNG" and "Parear o dispositivo com um código QR" in enviadas[0].text
    assert pedidos == [(IP, "senha", {39615})]
    # A senha do pareamento sai da conversa no fim, e o celular conecta.
    assert enviadas[0].apagada
    assert any("Pareado pelo QR" in s for s in msg.saidas) and any("Celular conectado" in s for s in msg.saidas)
    # Sem achar a porta: o QR sai do mesmo jeito, e o código de 6 dígitos fica de reserva.
    monkeypatch.setattr(cr, "parear_pelo_qr", lambda ip, senha, antes, avisar=None:
                        (False, "não achei a porta do pareamento"))
    msg = Msg("Parear por QR 📷")
    enviadas = com_foto(msg)
    rodar(sv.pedir_pareamento_pelo_qr(msg, Est()))
    assert enviadas[0].apagada and "Não pareou pelo QR" in msg.saidas[-1] and "Parear Celular 🔗" in msg.saidas[-1]
    # No Motorola, o "Pareando dispositivo…" fica girando: a mensagem diz como sair dele.
    assert "toque em voltar" in msg.saidas[-1]


def test_parear_por_qr_mostra_o_andamento_na_legenda_do_qr(bm, cr, monkeypatch, Msg, Est):
    # Vídeo do Rafael de 05/11/2026: o Motorola leu o QR e ficou girando, sem nada no bot dizer o que
    # acontecia. A legenda do QR mostra o que o Motorola já fez, o que o servidor faz e o tempo.
    import time
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [39615])
    monkeypatch.setattr(sv, "ANDAMENTO_DO_QR_A_CADA", 0.02)

    def pareando(ip, senha, antes, avisar):
        for etapa, detalhe in (("procurando", ""), ("pareando", "1"), ("falhou", "o adb não respondeu")):
            avisar(etapa, detalhe)
            time.sleep(0.15)
        return False, "o celular abriu a porta do pareamento, mas não pareou (o adb não respondeu)"
    monkeypatch.setattr(cr, "parear_pelo_qr", pareando)
    legendas = []
    msg = Msg("Parear por QR 📷")

    async def answer_photo(foto, caption="", **_):
        legendas.append(caption)
        enviada = Msg(caption, saidas=msg.saidas)

        async def edit_caption(caption="", **_):
            legendas.append(caption)
        enviada.edit_caption = edit_caption
        return enviada
    msg.answer_photo = answer_photo
    rodar(sv.pedir_pareamento_pelo_qr(msg, Est()))
    assert "📱 Motorola: ⏳ esperando você ler o QR" in legendas[0] and "0:00 de 5:00" in legendas[0]
    assert any("📱 Motorola: ✅ leu o QR e abriu o pareamento" in l and "📡 pareando (tentativa 1 de 2)" in l
               for l in legendas)
    assert any("⚠️ a tentativa não completou (o adb não respondeu)" in l for l in legendas)
    # O relógio gira: cada troca mostra outro.
    relogios = {l.split("<b>Agora</b> ")[1][0] for l in legendas}
    assert len(relogios) > 1
    assert "Não pareou pelo QR" in msg.saidas[-1]


def test_pareamento_pelo_qr_conta_o_andamento_e_a_reconexao_espera(cr, monkeypatch):
    # O kill-server da reconexão do robô derrubaria o pareamento pelo QR no meio: ela espera o fim.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "_reconectar", lambda: pytest.fail("não devia reconectar durante o pareamento"))
    etapas, durante = [], []
    varreduras = iter([[39615], [39615, 41001]])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: next(varreduras, [39615, 41001]))

    def parear(ip, porta, senha):
        durante.append(cr.reconectar_sozinho())
        return (len(durante) > 1, "o adb não respondeu")
    monkeypatch.setattr(cr, "parear", parear)
    tempos = iter(range(0, 10000, 10))
    ok, _ = cr.parear_pelo_qr(IP, "senha", {39615}, relogio=lambda: next(tempos), pausa=lambda s: None,
                              avisar=lambda etapa, detalhe="": etapas.append((etapa, detalhe)))
    assert ok and etapas == [("procurando", ""), ("pareando", "1"), ("falhou", "o adb não respondeu"),
                             ("pareando", "2")]
    assert durante == [(False, cr.PAREANDO_PELO_QR)] * 2
    # No fim, a marca sai e a reconexão volta.
    assert not cr.ler().get("pareando_ate")
    monkeypatch.setattr(cr, "_reconectar", lambda: (False, "x", False))
    assert cr.reconectar_sozinho() == (False, "x")


def test_painel_nao_espera_o_adb_travado(bm, cr, monkeypatch, Msg, Est):
    # Vídeo do Rafael de 04/11/2026: com o adb do celular travado, o Robô Automático 🤖 e o Celular
    # do Robô 📱 esperavam o prazo inteiro do adb a cada tela. Com a ligação falhando há pouco, o
    # painel mostra "desconectado" sem perguntar.
    from datetime import datetime, timedelta
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00", visto_em="2026-11-02 23:43:00",
               falha="o adb não respondeu", falha_em="2026-11-04 22:14:00")
    perguntas = []
    monkeypatch.setattr(cr, "conectado", lambda: perguntas.append("adb") or False)
    agora = datetime(2026, 11, 4, 22, 20)
    assert cr.conectado_no_painel(agora) is False and perguntas == []
    # Passados 20 min, pergunta uma vez; o "não respondeu" vale outros 20 min.
    assert cr.conectado_no_painel(agora + timedelta(minutes=30)) is False and perguntas == ["adb"]
    assert cr.conectado_no_painel(agora + timedelta(minutes=35)) is False and perguntas == ["adb"]
    # Visto depois (o celular voltou): pergunta na hora.
    cr._gravar(visto_em="2026-11-04 23:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: perguntas.append("adb de novo") or True)
    assert cr.conectado_no_painel(agora + timedelta(minutes=41)) is True and perguntas[-1] == "adb de novo"
    # As duas telas usam o conectado do painel.
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    monkeypatch.setattr(cr, "conectado_no_painel", lambda: perguntas.append("painel") or False)
    monkeypatch.setattr(cr, "conectado", lambda: pytest.fail("o painel não espera o adb"))
    rodar(sv.mostrar_robo(Msg("Robô Automático 🤖"), Est()))
    rodar(sv.celular_handler(Msg("Celular do Robô 📱"), Est()))
    assert perguntas[-2:] == ["painel", "painel"]


def test_porta_guardada_que_a_varredura_perde_e_conferida_sozinha(cr, monkeypatch):
    # 04/11/2026, 21:33: a varredura de todas as portas não achou a porta guardada, que respondia
    # no estado logo depois; o robô dizia "Depuração desligada" sem tentar reiniciar o adb.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    conferidas = []
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, portas=cr.PORTAS_DA_DEPURACAO, prazo=0.5:
                        conferidas.append((list(portas)[:2], prazo)) or ([37000] if list(portas) == [37000] else []))
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)") if ("adb", "kill-server") in pedidos
                        else (False, "o adb vê o celular desligado (offline)"))
    monkeypatch.setattr(cr, "anotar_motivo_da_queda", lambda *partes, **nomes: None)
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert ("adb", "kill-server") in pedidos and ([37000], cr.PRAZO_DA_PORTA_GUARDADA) in conferidas
    # A guardada fechada de verdade continua dizendo que a depuração está desligada.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, portas=cr.PORTAS_DA_DEPURACAO, prazo=0.5: [])
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o adb vê o celular desligado (offline)"))
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and "desligada" in motivo


def test_reconexao_que_falha_fica_no_estado_ate_o_celular_voltar(cr, monkeypatch):
    # 04/11/2026: na suspensão o robô não pausa nem avisa sem o celular, e o estado do android.yml
    # mostrava só "adb: sem resposta". O porquê da última reconexão que falhou fica no estado.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: None)
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o celular ainda não autorizou este servidor"))
    ok, motivo = cr.reconectar_sozinho()
    linha = cr.descrever_estado()
    assert not ok and "adb: sem resposta | portas abertas no celular: 1" in linha
    assert f"última reconexão que falhou: {motivo} (" in linha
    # O log do android.yml é público: nem o endereço nem a porta.
    assert IP not in linha and "37000" not in linha
    # Fora da rede privada também aparece.
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": False}])
    assert cr.descrever_estado().startswith("na rede privada: não | última reconexão que falhou:")
    # Voltou: o motivo sai.
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)"))
    monkeypatch.setattr(cr, "anotar_motivo_da_queda", lambda *partes, **nomes: None)
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert "última reconexão que falhou" not in cr.descrever_estado()


def test_estado_mostra_o_prazo_do_pareamento(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "0") if "settings" in partes else (0, "device"))
    assert "adb: device | portas abertas no celular: 1 | prazo do pareamento: sem prazo" in cr.descrever_estado()
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, "error: device offline"))
    assert cr.descrever_estado().endswith("prazo do pareamento: não lido")


def test_reconectar_com_o_pareamento_vencido_manda_parear_sem_pedir_a_porta(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    monkeypatch.setattr(cr, "reconectar_sozinho", lambda **_k: (False, f"a Depuração por Wi-Fi responde, mas {_vencido(cr)}"))
    monkeypatch.setattr(sv, "_escolher_celular", lambda *a: pytest.fail("não devia pedir a porta"))
    msg, est = Msg("Reconectar Celular 🔄"), Est()
    rodar(sv.pedir_reconexao(msg, est))
    assert "Não reconectei" in msg.saidas[-1] and "Parear Celular 🔗" in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state


def test_porta_certa_com_o_pareamento_vencido_manda_parear(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, _vencido(cr)))
    msg, est = Msg("41999"), Est(dados={"celular_ip": IP}, estado=sv.ShopeeVideoFluxo.aguardando_porta)
    rodar(sv.receber_porta(msg, est))
    assert "Parear Celular 🔗" in msg.saidas[-1] and "Confira a porta" not in msg.saidas[-1]
    assert rodar(est.get_state()) == sv.ShopeeVideoFluxo.celular.state


def test_retomar_com_o_pareamento_vencido_diz_para_parear(bm, cr, monkeypatch, Msg, Est):
    sv = bm.painel_shopee_video
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo=sv.robo.MOTIVO_DA_DESCONEXAO)
    monkeypatch.setattr(cr, "reconectar_sozinho", lambda **_k: (False, f"a Depuração por Wi-Fi responde, mas {_vencido(cr)}"))
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est(estado=sv.ShopeeVideoFluxo.aguardando_confirmacao_pausa_robo)))
    resposta = next(t for t in msg.saidas if "Não retomei" in t)
    assert "Parear Celular 🔗" in resposta and "Depois de parear" in resposta
    assert "desligue e ligue de novo" not in resposta and sv.ler_config()["robo_pausado"] is True


def test_painel_do_celular_mostra_o_prazo_do_pareamento(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00", modelo="moto g(100)")
    monkeypatch.setattr(cr, "conectado", lambda: True)
    monkeypatch.setattr(cr, "ler_prazo_da_autorizacao", lambda: 7)
    tela = Msg("Celular do Robô 📱")
    rodar(sv.celular_handler(tela, Est()))
    assert "Conectado, mas o pareamento vence" in tela.saidas[0] and "vence 7 dia(s)" in tela.saidas[0]
    assert cr.OPCAO_DO_PRAZO in tela.saidas[0] and cr.ler()["prazo_da_autorizacao"] == 7
    monkeypatch.setattr(cr, "ler_prazo_da_autorizacao", lambda: 0)
    tela = Msg("Celular do Robô 📱")
    rodar(sv.celular_handler(tela, Est()))
    assert "Tudo certo" in tela.saidas[0] and "✅ sem prazo" in tela.saidas[0]


def test_passo_a_passo_manda_deixar_a_opcao_do_prazo_sempre_ligada(bm, cr, monkeypatch, Msg, Est):
    # Pedido do Rafael (31/10): a opção entra em tudo, inclusive no Passo a Passo do botão.
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    msg = Msg("Passo a Passo 📖")
    rodar(sv.passo_a_passo_handler(msg, Est()))
    assert cr.OPCAO_DO_PRAZO in msg.saidas[0] and "sempre ligada" in msg.saidas[0]
    assert "não reconhece mais o servidor" in msg.saidas[0] and len(msg.saidas[0]) < 4096


class CelularQueVoltou:
    """O adb do celular que acabou de voltar: há quanto tempo está ligado, o registro do Android e o Wi-Fi."""

    def __init__(self, ligado_ha=None, logcat="", wifi="", lista="", adb=""):
        self.ligado_ha, self.logcat, self.wifi, self.lista, self.adb = ligado_ha, logcat, wifi, lista, adb
        self.pedidos = []

    def __call__(self, *partes, timeout=0):
        self.pedidos.append(partes)
        if "/proc/uptime" in partes:
            return (0, f"{self.ligado_ha} 99999.0") if self.ligado_ha is not None else (1, "")
        if "logcat" in partes:
            return 0, self.logcat
        if partes[-2:] == ("dumpsys", "adb"):
            return 0, self.adb
        if "dumpsys" in partes:
            return 0, self.wifi
        if "list-scan-results" in partes:
            return 0, self.lista
        return 0, ""


# Um pedaço do "dumpsys wifi": a conexão de agora (5 GHz) e a última busca de redes, com o mesmo
# ponto duas vezes, o mesmo nome em 2,4 GHz, uma rede de nome parecido e outra rede; depois da
# linha em branco, outra seção do Android, que não conta.
WIFI = "\n".join([
    "Dump of ClientModeImpl:",
    'mWifiInfo SSID: "RedeDeTeste", BSSID: 02:00:00:00:00:01, MAC: 02:00:00:00:00:99, IP: /10.0.0.5, '
    "Security type: 2, Supplicant state: COMPLETED, RSSI: -50, Link speed: 433Mbps, Frequency: 5180MHz, Net ID: 3",
    "Latest scan results:",
    "    BSSID              Frequency      RSSI           Age(sec)     SSID                                 Flags",
    "  02:00:00:00:00:01       5180    -50(0:-52/1:-53)    1.234    RedeDeTeste                       [WPA2-PSK-CCMP][ESS]",
    "  02:00:00:00:00:02       2437    -45(0:-47/1:-48)    1.234    RedeDeTeste                       [WPA2-PSK-CCMP][ESS]",
    "  02:00:00:00:00:03       2412      -70    2.000    RedeDeTeste 2                     [WPA2-PSK-CCMP][ESS]",
    "  02:00:00:00:00:04       5745      -80    3.100    OutraRede                         [WPA2-PSK-CCMP][ESS]",
    "  02:00:00:00:00:01       5180      -51    4.000    RedeDeTeste                       [WPA2-PSK-CCMP][ESS]",
    "",
    "  02:00:00:00:00:05       2437      -40    1.000    RedeDeTeste                       [ESS]",
])


def test_wifi_conta_os_pontos_com_o_mesmo_nome_sem_mostrar_o_nome(cr):
    # Pedido do Rafael (01/11): numa queda longa o registro do Android some; os pontos de Wi-Fi com o
    # mesmo nome dizem se o celular pode ter trocado de ponto (o que desliga a Depuração por Wi-Fi).
    wifi = cr.interpretar_wifi(WIFI)
    assert wifi == {"faixa": "5 GHz", "sinal": -50, "pontos": 2, "por_faixa": {"2,4 GHz": 1, "5 GHz": 1}}
    texto = cr.descrever_wifi(wifi)
    assert texto == "Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo nome (2,4 GHz: 1, 5 GHz: 1)"
    # O log do android.yml é público: nem o nome da rede nem o endereço do ponto.
    assert "RedeDeTeste" not in texto and "02:00" not in texto
    assert cr.interpretar_wifi("sem conexão") is None and cr.descrever_wifi(None) == "Wi-Fi não lido"
    so_a_conexao = WIFI.split("Latest scan results")[0]
    assert cr.descrever_wifi(cr.interpretar_wifi(so_a_conexao)) == (
        "Wi-Fi em 5 GHz, sinal -50 dBm, 0 ponto(s) com o mesmo nome (busca de redes: 0 linha(s) no dumpsys, 0 na "
        "lista, 0 com ponto)")


def test_wifi_le_a_busca_no_formato_de_rotulos_e_mostra_a_forma_quando_nada_bate(cr):
    # 01/11: no Motorola, a contagem saiu 0, e o celular sempre enxerga o próprio ponto. A busca
    # também pode vir como "SSID: ..., BSSID: ..., frequency: ...", e quando nenhuma linha bate, o
    # estado mostra a forma das linhas (o tipo de cada pedaço), nunca o nome, o endereço ou os números.
    conexao = WIFI.split("Latest scan results")[0]
    rotulos = conexao + "\n".join([
        "Latest scan results:",
        '  SSID: "RedeDeTeste", BSSID: 02:00:00:00:00:01, capabilities: [WPA2-PSK-CCMP][ESS], level: -50, '
        "frequency: 5180, timestamp: 123456",
        '  SSID: "RedeDeTeste", BSSID: 02:00:00:00:00:02, capabilities: [WPA2-PSK-CCMP][ESS], level: -45, '
        "frequency: 2437, timestamp: 123456",
        '  SSID: "RedeDeTeste 2", BSSID: 02:00:00:00:00:03, capabilities: [ESS], level: -70, frequency: 2412',
        ""])
    assert cr.interpretar_wifi(rotulos)["por_faixa"] == {"2,4 GHz": 1, "5 GHz": 1}
    estranho = conexao + "\n".join([
        "Latest scan results:",
        "    BSSID              Frequency      RSSI           Age(sec)     SSID                                 Flags",
        "  02:00:00:00:00:01       5180      -50    1.234    5265646554657374                  [WPA2-PSK-CCMP][ESS]",
        ""])
    texto = cr.descrever_wifi(cr.interpretar_wifi(estranho))
    assert texto == ("Wi-Fi em 5 GHz, sinal -50 dBm, 0 ponto(s) com o mesmo nome (busca de redes: 2 linha(s) no dumpsys, 0 na lista, "
                     "1 com ponto; forma: MAC NUM NUM DEC NUM [..])")
    assert "02:00" not in texto and "5180" not in texto and "RedeDeTeste" not in texto
    # Pedaço do nome de outra rede com cara de rótulo ("Casa:") não aparece: só os rótulos do Android.
    outra = conexao + "\n".join([
        "Latest scan results:",
        "  SSID: Casa: 5G, BSSID: 02:00:00:00:00:04, frequency: 5180 level=-60",
        ""])
    texto = cr.descrever_wifi(cr.interpretar_wifi(outra))
    assert texto.endswith("forma: SSID: TXT NUM+unid BSSID: MAC frequency: NUM level=…)")
    assert "Casa" not in texto


def _linha_do_android(texto):
    return f"10-31 22:01:13.456  1234  5678 I AdbDebuggingManager: {texto}"


@pytest.mark.parametrize("ligado_ha, logcat, motivo", [
    # Ligado há 10 min, fora há 2 h: reiniciou no meio.
    (600, "", "reiniciou"),
    # Ligado há 3 dias: a Depuração caiu com o Wi-Fi, pela última linha do Android que a desliga.
    (259200, "\n".join([_linha_do_android("Network disconnected. Disabling adbwifi."),
                        _linha_do_android("Detected wifi network change. Disabling adbwifi.")]), "trocou de ponto"),
    (259200, _linha_do_android("Network disconnected. Disabling adbwifi."), "o Wi-Fi caiu"),
    (259200, _linha_do_android("Wifi disabled. Disabling adbwifi."), "o Wi-Fi foi desligado"),
    (259200, _linha_do_android("Starting adbwifi on port 41999"), "não guardou o motivo"),
    (None, "", "não guardou o motivo"),
])
def test_motivo_da_queda_lido_no_celular_na_volta(cr, monkeypatch, ligado_ha, logcat, motivo):
    # Pergunta do Rafael (31/10, 22:05): por que o celular desconectou de novo? O Android desliga a
    # Depuração por Wi-Fi quando o Wi-Fi cai, quando o celular troca de ponto de Wi-Fi ou quando
    # ele reinicia; na volta, o servidor lê no celular qual foi.
    from datetime import datetime
    from fuso import fuso_horario
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(ligado_ha, logcat))
    agora = datetime(2026, 11, 1, 17, 0, tzinfo=fuso_horario)
    achado, detalhe = cr.motivo_da_queda("2026-11-01 15:00:00", agora=agora)
    assert motivo in achado and "fora há 120 min" in detalhe
    # A linha crua do Android nunca sai: só o motivo fixo.
    assert "adbwifi" not in achado.casefold() and "1234" not in detalhe


def test_queda_longa_guarda_o_tempo_fora_o_tempo_ligado_e_o_wifi_no_registro_e_no_estado(cr, monkeypatch):
    # Queda de 22:05 de 31/10: 13 h fora, o registro do Android já renovado e o motivo perdido. O
    # detalhe (fora há, ligado há e os pontos de Wi-Fi) vai ao registro, ao banco e ao estado.
    from datetime import datetime
    from conftest import consultar
    from fuso import fuso_horario
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(259200, "", wifi=WIFI))
    agora = datetime(2026, 11, 1, 11, 35, tzinfo=fuso_horario)
    assert cr.anotar_motivo_da_queda("2026-10-31 22:05:00", agora=agora) == cr.SEM_O_MOTIVO
    esperado = ("fora há 810 min; ligado há 4320 min; na volta: Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo "
                "nome (2,4 GHz: 1, 5 GHz: 1)")
    assert cr.ler()["ultima_queda"]["detalhe"] == esperado
    assert consultar("SELECT detalhe FROM registro_processos WHERE processo = ?", cr.PROCESSO_DA_QUEDA)[0] == esperado
    # O estado (android.yml), com o celular conectado: há quanto tempo está ligado, o Wi-Fi de agora
    # e a última queda com o detalhe.
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [41000])
    voltou = CelularQueVoltou(7200, "", wifi=WIFI)
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "device") if "get-state" in partes
                        else (0, "0") if "settings" in partes else voltou(*partes))
    linha = cr.descrever_estado()
    assert "prazo do pareamento: sem prazo | ligado há 2 h | Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo nome" in linha
    assert f"última queda: {cr.SEM_O_MOTIVO}; fora há 810 min; ligado há 4320 min" in linha
    assert "RedeDeTeste" not in linha and "02:00" not in linha and IP not in linha


def test_wifi_do_motorola_vem_da_lista_do_cmd_wifi(cr, monkeypatch):
    # 01/11: no Motorola, o "dumpsys wifi" veio sem a busca de redes (0 linhas); a lista da última
    # busca vem do "cmd wifi list-scan-results", que o celular só lê (nenhuma busca nova é pedida).
    so_a_conexao = WIFI.split("Latest scan results")[0]
    tabela = WIFI.split("Latest scan results:\n")[1].split("\n\n")[0]
    assert cr.interpretar_wifi(so_a_conexao, tabela)["por_faixa"] == {"2,4 GHz": 1, "5 GHz": 1}
    recusa = "Exception occurred while executing 'list-scan-results':\njava.lang.SecurityException: sem permissão"
    texto = cr.descrever_wifi(cr.interpretar_wifi(so_a_conexao, recusa))
    assert texto == ("Wi-Fi em 5 GHz, sinal -50 dBm, 0 ponto(s) com o mesmo nome (busca de redes: 0 linha(s) no dumpsys, 2 na lista "
                     "(a lista deu erro), 0 com ponto)")
    # Pelo adb do celular: os dois comandos só leem.
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    adb = CelularQueVoltou(7200, "", wifi=so_a_conexao, lista=tabela)
    monkeypatch.setattr(cr.av, "_rodar", adb)
    assert cr.descrever_wifi(cr.ler_wifi()) == (
        "Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo nome (2,4 GHz: 1, 5 GHz: 1)")
    comandos = [" ".join(p[p.index("shell") + 1:]) for p in adb.pedidos if "shell" in p]
    assert comandos == ["dumpsys wifi", "cmd wifi list-scan-results", "dumpsys adb"]


# O "dumpsys adb": a impressão digital da última chave (com dois-pontos, antes do keystore) e o keystore em texto, com
# 2 pontos de Wi-Fi que permitem a depuração (1 da rede de teste, 1 de outra rede).
DUMPSYS_ADB = "\n".join([
    "ADB MANAGER STATE (dumpsys adb):",
    "  debugging_manager={",
    "    connected_to_adb=true",
    "    last_key_received=AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99",
    "    user_keys=QUJDREVGR0g= servidor@teste",
    "    keystore=<?xml version='1.0' encoding='utf-8' standalone='yes' ?>",
    '<keyStore version="1">',
    '<adbKey key="QUJDREVGR0g= servidor@teste" lastConnection="1765500000000" />',
    '<wifiAP bssid="02:00:00:00:00:01" />',
    '<wifiAP bssid="02:00:00:00:00:09" />',
    "</keyStore>",
    "  }",
])


def test_wifi_conta_os_pontos_da_rede_que_permitem_a_depuracao(cr, monkeypatch):
    # P383 1 (pergunta do Rafael, 12/12 01:15): o ajudante liga a depuração em qualquer Wi-Fi, mas num ponto sem o
    # "Sempre permitir nesta rede" o Android pede a permissão no celular. O estado conta os pontos da rede que já
    # permitem, sem o endereço nem o nome.
    permitidos = cr.interpretar_pontos_permitidos(DUMPSYS_ADB)
    assert permitidos == {"02:00:00:00:00:01", "02:00:00:00:00:09"}
    wifi = cr.interpretar_wifi(WIFI, "", permitidos)
    assert (wifi["permitidos"], wifi["agora_permitido"]) == (1, True)
    texto = cr.descrever_wifi(wifi)
    assert texto == ("Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo nome (2,4 GHz: 1, 5 GHz: 1), 1 com a "
                     "depuração permitida (o de agora: sim; o celular permite em 2 ponto(s) de qualquer rede)")
    assert "02:00" not in texto and "RedeDeTeste" not in texto
    agora_nao = cr.interpretar_wifi(WIFI.replace("BSSID: 02:00:00:00:00:01", "BSSID: 02:00:00:00:00:02"), "",
                                    {"02:00:00:00:00:01"})
    assert cr.descrever_wifi(agora_nao).endswith(
        "1 com a depuração permitida (o de agora: não; o celular permite em 1 ponto(s) de qualquer rede)")
    # O XML binário dos Androids novos (12/12: o estado contou 0): o endereço vem depois do tamanho dele (\x00\x11), e
    # logo depois vem o byte do fim da etiqueta, que é o "3" (0x33). Uma sequência maior com dois-pontos não conta.
    binario = ("    keystore=\x00\x03ABX\x00\x12\x00\x08keyStore\x2f\x00\x03\x00\x11"
               "02:00:00:00:00:02\x33\x00\x02\x32\x00\x04\x2f\x00\x05\x00\x1102:00:00:00:00:0A\x33\x00\x04"
               "AA:BB:CC:DD:EE:FF:00:11\x00")
    assert cr.interpretar_pontos_permitidos(binario) == {"02:00:00:00:00:02", "02:00:00:00:00:0a"}
    # Sem o keystore no dumpsys, a contagem não aparece (nunca um 0 que não foi lido).
    assert cr.interpretar_pontos_permitidos(DUMPSYS_ADB.split("    keystore=")[0]) is None
    assert "permitida" not in cr.descrever_wifi(cr.interpretar_wifi(WIFI))
    # Pelo adb do celular, só lendo.
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(7200, "", wifi=WIFI, adb=DUMPSYS_ADB))
    assert cr.descrever_wifi(cr.ler_wifi()).endswith(
        "1 com a depuração permitida (o de agora: sim; o celular permite em 2 ponto(s) de qualquer rede)")


def test_estado_mostra_a_depuracao_por_wifi_e_a_porta_ao_reiniciar(cr, monkeypatch):
    # 12/12: o estado mostrou nenhuma porta da depuração aberta, com o celular ligado pela porta fixa; a Depuração por
    # Wi-Fi e a porta que o adb abre sozinho ao ligar (e quem pode mudá-la) aparecem, só com palavras do Android.
    alvo = f"{IP}:5555"

    def rodar(*partes, timeout=0):
        if partes[-1] == cr.DEPURACAO_POR_WIFI:
            return 0, "0"
        if partes[-1] == cr.DEPURACAO_USB:
            return 0, "1"
        if "getprop" in partes:
            return (0, "u:object_r:adbd_config_prop:s0") if "-Z" in partes else (0, "")
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", rodar)
    assert cr._depuracao_agora(alvo, cr.DEPURACAO_POR_WIFI) == "desligada"
    assert cr._depuracao_agora(alvo) == "ligada"
    assert cr._porta_ao_reiniciar(alvo) == "nenhuma (adbd_config_prop)"
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "5555") if "-Z" not in partes else (1, ""))
    assert cr._porta_ao_reiniciar(alvo) == "5555 (contexto não lido)"


def test_sinal_do_wifi_de_hora_em_hora_aparece_na_volta_da_queda(cr, monkeypatch):
    # 01/11: o celular enxerga um ponto só com o nome da rede (5 GHz), então a queda das 22:05 não
    # foi troca de ponto; falta saber se foi o sinal fraco. A leitura de hora em hora (junto do
    # prazo do pareamento) guarda a faixa e o sinal, e a volta mostra os de antes da queda.
    from datetime import datetime
    from fuso import fuso_horario
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    fraco = WIFI.replace("RSSI: -50", "RSSI: -81")
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "0") if "settings" in partes
                        else CelularQueVoltou(7200, "", wifi=fraco)(*partes))
    monkeypatch.setattr(cr.shutil, "which", lambda nome: "/usr/bin/adb")
    assert cr.anotar_prazo(agora=datetime(2026, 11, 1, 21, 0, tzinfo=fuso_horario)) == 0
    assert cr.ler()["ultimo_wifi"] == {"resumo": "5 GHz, -81 dBm", "lido_em": "2026-11-01 21:00:00"}
    # Dentro da mesma hora, nada é lido de novo.
    ler_wifi = cr.ler_wifi
    monkeypatch.setattr(cr, "ler_wifi", lambda: pytest.fail("leu o Wi-Fi antes de uma hora"))
    cr.anotar_prazo(agora=datetime(2026, 11, 1, 21, 30, tzinfo=fuso_horario))
    monkeypatch.setattr(cr, "ler_wifi", ler_wifi)
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(259200, "", wifi=WIFI))
    agora = datetime(2026, 11, 2, 11, 35, tzinfo=fuso_horario)
    motivo, detalhe = cr.motivo_da_queda("2026-11-01 22:05:00", agora=agora)
    assert motivo == cr.SEM_O_MOTIVO
    assert detalhe == ("fora há 810 min; ligado há 4320 min; antes da queda (21:00): 5 GHz, -81 dBm; na volta: "
                       "Wi-Fi em 5 GHz, sinal -50 dBm, 2 ponto(s) com o mesmo nome (2,4 GHz: 1, 5 GHz: 1)")
    assert "RedeDeTeste" not in detalhe and "02:00" not in detalhe and len(detalhe) < 240


def test_wifi_que_falha_nao_derruba_o_motivo_da_queda(cr, monkeypatch):
    from datetime import datetime
    from fuso import fuso_horario
    cr._gravar(ip=IP, porta=41000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(259200, ""))
    monkeypatch.setattr(cr, "ler_wifi", lambda: 1 / 0)
    agora = datetime(2026, 11, 1, 17, 0, tzinfo=fuso_horario)
    motivo, detalhe = cr.motivo_da_queda("2026-11-01 15:00:00", agora=agora)
    assert motivo == cr.SEM_O_MOTIVO and detalhe.endswith("Wi-Fi não lido (erro ZeroDivisionError)")


def test_ligacao_presa_na_mesma_porta_nao_le_o_celular(cr, monkeypatch):
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pytest.fail("não devia ler o celular"))
    assert cr.motivo_da_queda("2026-11-01 15:00:00", mesma_porta=True)[0] == cr.LIGACAO_PRESA


def test_volta_do_celular_anota_o_motivo_no_registro_no_estado_e_no_retomar(bm, cr, monkeypatch, Msg, Est):
    from datetime import datetime, timedelta

    from conftest import consultar
    from fuso import fuso_horario
    sv = bm.painel_shopee_video
    # Visto pela última vez há 30 min, pelo relógio do teste: ligado há 3 dias, o celular não
    # reiniciou depois disso (com uma data fixa, a conta dependeria do dia em que o teste roda).
    visto_em = (datetime.now(fuso_horario) - timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00", visto_em=visto_em)
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41000])
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)") if porta == 41000 else (False, "x"))
    monkeypatch.setattr(cr.av, "_rodar", CelularQueVoltou(
        259200, _linha_do_android("Detected wifi network change. Disabling adbwifi.")))
    sv.alterar_config(robo_pausado=True, robo_pausa_motivo=sv.robo.MOTIVO_DA_DESCONEXAO)
    msg = Msg("Confirmar Retomada ✅")
    rodar(sv.salvar_pausa_robo(msg, Est(estado=sv.ShopeeVideoFluxo.aguardando_confirmacao_pausa_robo)))
    resultado, detalhe = consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                                   cr.PROCESSO_DA_QUEDA)
    assert "trocou de ponto de Wi-Fi" in resultado and detalhe.startswith("fora há")
    assert "trocou de ponto de Wi-Fi" in (cr.ler().get("ultima_queda") or {}).get("motivo", "")
    retomado = next(t for t in msg.saidas if "retomado" in t)
    assert "Por que o celular tinha saído: o celular trocou de ponto de Wi-Fi" in retomado
    # O estado (android.yml) mostra a última queda, só com o motivo fixo e a hora.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41000])
    cr._gravar(porta=41000)
    assert "última queda: o celular trocou de ponto de Wi-Fi" in cr.descrever_estado()


def _servidor_de_teste(resposta):
    """Um servidor local que recebe o começo da ligação e responde (ou fica calado, com None)."""
    import contextlib
    import socket
    import threading
    escuta = socket.socket()
    escuta.bind(("127.0.0.1", 0))
    escuta.listen()
    recebido = []

    def atender():
        ligacao, _ = escuta.accept()
        with ligacao:
            recebido.append(ligacao.recv(31, socket.MSG_WAITALL))
            # Espera a sonda fechar; ela pode fechar sem ler o resto (a ligação cai).
            with contextlib.suppress(OSError):
                if resposta is not None:
                    ligacao.sendall(resposta)
                ligacao.recv(64)

    threading.Thread(target=atender, daemon=True).start()
    return escuta, recebido


@pytest.mark.parametrize("resposta, esperado", [
    (b"STLS" + bytes(20), True), (b"AUTH" + bytes(20), True), (b"HTTP/1.1 400 Bad Request\r\n\r\n", False),
    (None, False),
])
def test_sonda_separa_o_adb_do_celular_que_responde_do_calado(de_verdade, resposta, esperado):
    # 04/11/2026: a porta da depuração abria, também a nova, e a conexão não se completava. A sonda
    # manda o começo da ligação do adb (CNXN) e lê a resposta: o adb do celular calado travou.
    import struct
    escuta, recebido = _servidor_de_teste(resposta)
    try:
        assert de_verdade["sonda"]("127.0.0.1", escuta.getsockname()[1], prazo=0.5) is esperado
    finally:
        escuta.close()
    comando, versao, maximo, tamanho, soma, magica = struct.unpack("<6I", recebido[0][:24])
    assert recebido[0][:4] == b"CNXN" and magica == comando ^ 0xFFFFFFFF and versao == 0x01000001
    assert recebido[0][24:] == b"host::\x00" and tamanho == 7 and soma == sum(b"host::\x00") and maximo > 0


def test_sonda_na_porta_fechada_diz_que_nem_aceitou(de_verdade):
    import socket
    fechada = socket.socket()
    fechada.bind(("127.0.0.1", 0))
    porta = fechada.getsockname()[1]
    fechada.close()
    assert de_verdade["sonda"]("127.0.0.1", porta, prazo=0.5) is None


def test_adb_do_celular_calado_pede_para_reiniciar_o_celular(cr, monkeypatch):
    # 04/11/2026, 23:16: depois de desligar e ligar a depuração, a porta nova abria e o adb não
    # conectava; com o adb do celular travado, nem o adb do servidor reiniciado nem parear de novo
    # resolvem: o motivo manda reiniciar o celular.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41000])
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o adb não respondeu"))
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: False)
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and motivo == cr.ADB_DO_CELULAR_TRAVADO and "reinicie o Motorola" in motivo
    assert not cr.pede_pareamento(motivo) and ("adb", "kill-server") not in pedidos
    # Também com a porta guardada aberta e calada: o adb do servidor não é reiniciado à toa.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [37000])
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and motivo == cr.ADB_DO_CELULAR_TRAVADO and ("adb", "kill-server") not in pedidos


def test_porta_nova_em_que_o_adb_responde_reinicia_o_adb_do_servidor(cr, monkeypatch):
    # Com a porta guardada fechada (a depuração foi desligada e ligada), o adb do servidor preso só
    # era reiniciado se a guardada estivesse aberta, e a porta nova nunca conectava.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41000])
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)")
                        if porta == 41000 and ("adb", "kill-server") in pedidos else (False, "o adb não respondeu"))
    quedas = []
    monkeypatch.setattr(cr, "anotar_motivo_da_queda", lambda visto_em, mesma_porta=False, **_: quedas.append(mesma_porta))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert ("adb", "kill-server") in pedidos and quedas == [False]
    # Se nem assim conectar, o adb do servidor é derrubado à força e tentado de novo; sem conectar,
    # o motivo diz que a depuração responde, sem mandar reiniciar o celular.
    pedidos.clear()
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)")
                        if ("pkill", "-KILL", "-x", "adb") in pedidos else (False, "o adb não respondeu"))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert pedidos.index(("adb", "kill-server")) < pedidos.index(("pkill", "-KILL", "-x", "adb"))
    pedidos.clear()
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o adb não respondeu"))
    ok, motivo = cr.reconectar_sozinho()
    assert not ok and "responde no celular, mas o adb não conecta (o adb não respondeu)" in motivo
    assert ("adb", "kill-server") in pedidos and "reinicie" not in motivo
    # Outro motivo (o celular respondeu algo) não derruba o adb do servidor à força.
    pedidos.clear()
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o celular ainda não autorizou este servidor"))
    assert not cr.reconectar_sozinho()[0] and ("pkill", "-KILL", "-x", "adb") not in pedidos


def test_estado_mostra_se_o_adb_do_celular_responde_nas_portas_abertas(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [41000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: None)
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: False)
    linha = cr.descrever_estado()
    assert "portas abertas no celular: 1 | adb do celular responde em 0 de 1 | caminho: " in linha
    assert "certificado do celular: não testado | prazo do pareamento" in linha
    # O log do android.yml é público: nem o endereço nem a porta.
    assert IP not in linha and "41000" not in linha
    # Conectado, o adb já responde: nada é sondado.
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "0") if "settings" in partes else (0, "device"))
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda *_, **__: pytest.fail("conectado não sonda"))
    assert "adb do celular responde" not in cr.descrever_estado()


def _certificado_de_teste(pasta):
    """Um certificado próprio (como o do adb do celular), feito na hora numa pasta do teste."""
    from datetime import datetime

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    chave = ec.generate_private_key(ec.SECP256R1())
    nome = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "adb")])
    certificado = (x509.CertificateBuilder().subject_name(nome).issuer_name(nome).public_key(chave.public_key())
                   .serial_number(x509.random_serial_number()).not_valid_before(datetime(2026, 1, 1))
                   .not_valid_after(datetime(2036, 1, 1)).sign(chave, hashes.SHA256()))
    (pasta / "cert.pem").write_bytes(certificado.public_bytes(serialization.Encoding.PEM))
    (pasta / "chave.pem").write_bytes(chave.private_bytes(serialization.Encoding.PEM,
                                                          serialization.PrivateFormat.PKCS8,
                                                          serialization.NoEncryption()))
    return str(pasta / "cert.pem"), str(pasta / "chave.pem")


@pytest.mark.parametrize("comportamento, esperado", [("tls", True), ("calado", False), ("auth", None)])
def test_certificado_do_celular_chega_ou_se_perde_no_caminho(de_verdade, tmp_path, comportamento, esperado):
    # 04/11/2026: o adb do celular respondia ao começo da ligação e a parte cifrada (a dos
    # certificados, com pacotes maiores) não se completava, nem no pareamento pelo QR.
    import contextlib
    import socket
    import ssl
    import struct
    import threading
    contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    contexto.load_cert_chain(*_certificado_de_teste(tmp_path))
    escuta = socket.socket()
    escuta.bind(("127.0.0.1", 0))
    escuta.listen()
    recebido = []

    def cabecalho(comando):
        numero = int.from_bytes(comando, "little")
        return struct.pack("<6I", numero, 0x01000000, 0, 0, 0, numero ^ 0xFFFFFFFF)

    def atender():
        ligacao, _ = escuta.accept()
        with ligacao, contextlib.suppress(OSError):
            ligacao.recv(31, socket.MSG_WAITALL)
            ligacao.sendall(cabecalho(b"AUTH" if comportamento == "auth" else b"STLS"))
            recebido.append(ligacao.recv(24, socket.MSG_WAITALL))
            if comportamento == "tls":
                contexto.wrap_socket(ligacao, server_side=True)
            # Calado: lê o que chega (o começo da parte cifrada) e não responde, até a sonda fechar.
            while ligacao.recv(4096):
                pass

    threading.Thread(target=atender, daemon=True).start()
    try:
        assert de_verdade["certificado"]("127.0.0.1", escuta.getsockname()[1], prazo=1) is esperado
    finally:
        escuta.close()
    # Depois do STLS do celular, o servidor responde STLS, como o adb, antes da parte cifrada.
    if comportamento != "auth":
        assert recebido and recebido[0][:4] == b"STLS"


def test_caminho_e_ping_ate_o_celular_so_com_estados_e_numeros(cr, monkeypatch):
    respostas = {
        "direto": (0, f"pong from moto ({IP}) via 189.1.2.3:41641 in 33ms"),
        "relay": (1, f"pong from moto ({IP}) via DERP(sao) in 152ms\npong from moto ({IP}) via DERP(sao) "
                     "in 140ms\ndirect connection not established"),
        "nada": (1, "timeout waiting for ping reply"),
    }
    caminho = ["direto"]

    def rodar_falso(*partes, timeout=0):
        if partes[:2] == ("tailscale", "ping"):
            return respostas[caminho[0]]
        if partes[0] == "ping":
            grande = partes[partes.index("-s") + 1] == "1200"
            return (1, "3 packets transmitted, 0 received, 100% packet loss") if grande else \
                (0, f"--- {IP} ping statistics ---\n3 packets transmitted, 3 received, 0% packet loss")
        return None
    monkeypatch.setattr(cr.av, "_rodar", rodar_falso)
    monkeypatch.setattr(cr, "certificado_do_celular_chega", lambda ip, porta, prazo=0: False)
    linha = cr.rede_ate_o_celular(IP, 41000)
    assert linha == ("caminho: direto, 33 ms | ping pequeno: 3 de 3, grande: 0 de 3 | certificado do celular: "
                     "não chega (os pacotes grandes se perdem no caminho)")
    # O log do android.yml é público: nem o endereço nem a porta.
    assert IP not in linha and "41000" not in linha and "189.1" not in linha
    caminho[0] = "relay"
    assert cr.caminho_ate_o_celular(IP) == "pelo relay, 140 ms"
    caminho[0] = "nada"
    assert cr.caminho_ate_o_celular(IP) == "sem resposta"
    # Sem porta do adb que responda, o certificado não é testado; sem o ping no servidor, diz isso.
    monkeypatch.setattr(cr.shutil, "which", lambda nome: None if nome == "ping" else f"/usr/bin/{nome}")
    assert cr.rede_ate_o_celular(IP, None).endswith("ping: sem o ping no servidor | certificado do celular: não testado")


@pytest.mark.parametrize("grupo, dono", [
    ("0::/system.slice/bot_mestre_bot.service\n", "o bot"),
    ("0::/system.slice/robo-shopee-video-20261105010400.service\n", "uma rodada do robô"),
    ("0::/user.slice/user-1001.slice/session-77.scope\n", "uma conexão SSH (workflow ou teste)"),
    ("0::/system.slice/outra.service\n", "outro"),
])
def test_quem_iniciou_o_adb_do_servidor(cr, monkeypatch, grupo, dono):
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (
        0, "4400 3 adb connect x\n4321 135000 adb -L tcp:5037 fork-server server --reply-fd 4"))
    monkeypatch.setattr(cr, "_grupo_do_processo", lambda pid: grupo if pid == "4321" else "")
    assert cr.adb_do_servidor() == (135000, dono)
    # Sem o servidor do adb rodando (ou sem o ps): nada.
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (1, ""))
    assert cr.adb_do_servidor() is None


def test_adb_do_servidor_derrubado_a_forca_fica_no_registro_com_quem_o_iniciou(cr, monkeypatch):
    # Pergunta do Rafael (05/11/2026): por que o celular desconectou sozinho. O adb do servidor travou
    # em 03/11 sem deixar rastro; da próxima vez, o registro diz há quanto tempo ele rodava, quem o
    # iniciou e se o celular voltou.
    from conftest import consultar
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip, *_, **__: [41000])
    pedidos = []

    def rodar_falso(*partes, timeout=0):
        pedidos.append(partes)
        if partes[0] == "ps":
            return 0, "4321 135000 adb -L tcp:5037 fork-server server --reply-fd 4"
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", rodar_falso)
    monkeypatch.setattr(cr, "_grupo_do_processo", lambda pid: "0::/user.slice/user-1001.slice/session-77.scope\n")
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)")
                        if ("pkill", "-KILL", "-x", "adb") in pedidos else (False, "o adb não respondeu"))
    monkeypatch.setattr(cr, "anotar_motivo_da_queda", lambda *partes, **nomes: None)
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    sql = "SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC"
    assert consultar(sql, cr.PROCESSO_DO_ADB_TRAVADO) == (
        "voltou", "rodava há 38 h, iniciado por uma conexão SSH (workflow ou teste)")
    # Nem derrubado à força: o registro diz que não voltou.
    pedidos.clear()
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (False, "o adb não respondeu"))
    assert not cr.reconectar_sozinho()[0]
    assert consultar(sql, cr.PROCESSO_DO_ADB_TRAVADO)[0] == "não voltou"
    # O log do registro é lido pelo checkup, que é público: nem o endereço nem a porta.
    assert IP not in str(consultar("SELECT detalhe FROM registro_processos WHERE processo = ?",
                                   cr.PROCESSO_DO_ADB_TRAVADO))


def test_servidor_do_adb_travado_e_derrubado_antes_da_reconexao_que_insiste(cr, monkeypatch):
    # Pedido do Rafael (05/11/2026): evitar que a queda de 03/11 se repita e reconectar à força depois
    # de derrubar o adb. Sem resposta à lista de aparelhos, o servidor do adb é derrubado na hora, e a
    # reconexão insiste na mesma rodada.
    from conftest import consultar
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    pedidos = []

    def rodar_falso(*partes, timeout=0):
        pedidos.append(partes)
        if partes == ("adb", "devices"):
            return None
        if partes[0] == "ps":
            return 0, "4321 135000 adb -L tcp:5037 fork-server server --reply-fd 4"
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", rodar_falso)
    monkeypatch.setattr(cr, "_grupo_do_processo", lambda pid: "0::/system.slice/bot_mestre_bot.service\n")
    tentativas = iter([(False, "o adb não respondeu", False), (False, "o adb não respondeu", False),
                       (True, "moto g(100)", True)])
    monkeypatch.setattr(cr, "_reconectar", lambda: next(tentativas))
    monkeypatch.setattr(cr, "anotar_motivo_da_queda", lambda *partes, **nomes: None)
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert ("pkill", "-KILL", "-x", "adb") in pedidos and next(tentativas, None) is None
    sql = "SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC"
    assert consultar(sql, cr.PROCESSO_DO_ADB_TRAVADO) == ("voltou", "rodava há 38 h, iniciado por o bot")
    # O servidor que responde não é derrubado, e sem derrubar não se insiste.
    pedidos.clear()
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    cr._gravar(adb_derrubado_em="")
    tentativas = iter([(False, "a Depuração por Wi-Fi está desligada", False), (True, "x", True)])
    monkeypatch.setattr(cr, "_reconectar", lambda: next(tentativas))
    assert cr.reconectar_sozinho()[0] is False
    assert ("pkill", "-KILL", "-x", "adb") not in pedidos and next(tentativas)[0] is True
    # Durante o pareamento pelo QR, nem a pergunta ao adb (que derrubaria o pareamento).
    pedidos.clear()
    cr._gravar(pareando_ate="2999-01-01 00:00:00")
    assert cr.reconectar_sozinho() == (False, cr.PAREANDO_PELO_QR) and pedidos == []


@pytest.mark.parametrize("saida, esperado", [
    ((0, "Android Debug Bridge version 1.0.41\nVersion 34.0.4-debian\nInstalled as /usr/lib/x/adb"),
     "instalado (versão 34.0.4-debian)"),
    (None, "instalado"),
])
def test_versao_do_adb_no_estado(cr, monkeypatch, saida, esperado):
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: saida)
    assert cr.av.versao_do_adb() == esperado


# --- O que aconteceu com a tela e a tomada (11/11/2026) ---

# Um histórico de mentira no formato do "dumpsys batterystats --history": o celular no carregador desde a
# noite, o relógio acertado em 30 s às 01:00, fora da tomada às 06:31, a tela apagada às 06:36 e, às 08:27,
# de volta à tomada, com a tela acesa (o nome de app de mentira nunca sai).
HISTORICO = """Battery History (0% used, 1460 used of 4096KB, 21 strings using 1286):
                    0 (10) RESET:TIME: 2026-11-10-20-00-00
                    0 (2) 100 c0900020 status=full health=good plug=ac temp=290 volt=4380 +running +wake_lock +plugged +screen +wifi
                    0 (2) 100 c0900020 user=0:"0"
          +2h00m00s000ms (2) 100 c0100020 wake_lock=u0a1:"app_de_mentira"
          +5h00m00s000ms (3) 100 TIME:2026-11-11-01-00-30
         +10h31m10s000ms (2) 095 c0100020 status=discharging plug=none -plugged -charging
         +10h36m00s000ms (2) 094 c0000020 -screen
         +10h40m00s000ms (2) 093 c0000020 -screen
         +12h27m05s000ms (2) 081 c0900020 status=charging plug=ac +plugged +screen
         +12h40m00s000ms (2) 081 c0900020 status=not-charging
"""


def test_tela_e_tomada_pelo_historico_do_celular(cr):
    # O histórico do Android diz quando o celular saiu e voltou para a tomada e quando a tela apagou e
    # acendeu: só esses marcos, com a hora (somada ao tempo de cada linha, desde o RESET:TIME e o TIME:
    # do relógio acertado) e a carga, sem repetir o mesmo seguido e sem nada dos apps.
    from datetime import datetime
    agora = datetime(2026, 11, 11, 15, 0)
    marcos = cr.interpretar_historico(HISTORICO, agora=agora)
    assert [(f"{q:%d/%m %H:%M:%S}", marco, carga) for q, marco, carga in marcos] == [
        ("10/11 20:00:00", "carga cheia", 100), ("10/11 20:00:00", "na tomada (carregador)", 100),
        ("10/11 20:00:00", "tela acesa", 100),
        ("11/11 06:31:40", "descarregando", 95), ("11/11 06:31:40", "fora da tomada", 95),
        ("11/11 06:36:30", "tela apagada", 94),
        ("11/11 08:27:35", "carregando", 81), ("11/11 08:27:35", "na tomada (carregador)", 81),
        ("11/11 08:27:35", "tela acesa", 81), ("11/11 08:40:30", "carga em pausa", 81)]
    # Só as últimas horas pedidas.
    assert [marco for _q, marco, _c in cr.interpretar_historico(HISTORICO, agora=agora, horas=8)] == [
        "carregando", "na tomada (carregador)", "tela acesa", "carga em pausa"]
    assert cr.interpretar_historico("", agora=agora) == []
    assert cr.interpretar_historico("lixo\n  +1h (2) 100 +screen\n", agora=agora) == []   # sem a hora de partida
    assert cr.inicio_do_historico(HISTORICO) == datetime(2026, 11, 10, 20, 0)
    assert cr.inicio_do_historico("lixo") is None
    linhas = cr.descrever_tela_e_tomada(marcos, cr.interpretar_motivo_da_tela_apagada(
        "  mWakefulness=Awake\n  mLastSleepReason=timeout\n"), cr.inicio_do_historico(HISTORICO))
    assert linhas == [
        "o histórico do celular começa em 10/11 20:00 (aqui, só as últimas 24 h)",
        "tela: 10/11 20:00 acesa (100%); 11/11 06:36 apagada (94%); 11/11 08:27 acesa (81%; a tomada mexeu junto)",
        "tomada: fora das 11/11 06:31 às 11/11 08:27 (116 min); 10/11 20:00 na tomada (carregador) (100%)",
        "carga fora das piscadas: 10/11 20:00 carga cheia (100%); 11/11 06:31 descarregando (95%); 11/11 08:27 "
        "carregando (81%); 11/11 08:40 carga em pausa (81%)",
        "a tela apagou pela última vez por: tempo sem uso (ela apagou sozinha)"]
    assert not any("app_de_mentira" in linha for linha in cr.descrever_tela_e_tomada(marcos, None))
    assert cr.descrever_tela_e_tomada([], None) == [
        "tela: não acendeu nem apagou", "tomada: não mexeu", "carga fora das piscadas: sem mudança",
        "a tela apagou pela última vez por: motivo não lido"]


# A tomada que sai e volta em segundos, a cada meia hora (o celular do robô em 11/11/2026, com a carga
# perto de 80%), e a tela que apaga ou acende na mesma hora.
HISTORICO_PISCANDO = """Battery History (0% used, 1460 used of 4096KB, 21 strings using 1286):
                    0 (10) RESET:TIME: 2026-11-10-18-00-00
                    0 (2) 100 c0900020 status=full health=good plug=ac temp=290 volt=4380 +running +plugged +screen
          +1h00m00s000ms (2) 100 c0100020 wake_lock=u0a1:"app_de_mentira"
         +12h44m00s000ms (2) 082 c0100020 status=discharging plug=none -plugged
         +12h44m01s000ms (2) 082 c0000020 -screen
         +12h44m20s000ms (2) 081 c0100020 status=not-charging plug=ac +plugged
         +13h12m00s000ms (2) 082 c0100020 status=discharging plug=none -plugged
         +13h12m30s000ms (2) 081 c0100020 status=not-charging plug=ac +plugged
         +13h40m00s000ms (2) 082 c0100020 status=discharging plug=none -plugged
         +13h40m30s000ms (2) 081 c0100020 status=not-charging plug=ac +plugged
         +14h14m00s000ms (2) 082 c0100020 status=discharging plug=none -plugged
         +14h14m01s000ms (2) 082 c0900020 +screen
         +14h14m30s000ms (2) 081 c0900020 status=not-charging plug=ac +plugged
         +15h00m00s000ms (2) 080 c0900020 status=discharging plug=none -plugged
         +15h25m00s000ms (2) 079 c0900020 status=charging plug=ac +plugged
         +15h50m00s000ms (2) 080 c0900020 status=not-charging
"""


def test_a_tomada_que_pisca_vira_contagem_e_a_tela_diz_se_mexeu_junto(cr, monkeypatch):
    # Cada piscada (sai e volta em até 2 min) e a carga junto dela viram uma contagem com as horas: o resto
    # do dia aparece inteiro, e a tela que apagou ou acendeu na mesma hora diz que a tomada piscou junto.
    from datetime import datetime
    marcos = cr.interpretar_historico(HISTORICO_PISCANDO, agora=datetime(2026, 11, 11, 15, 0))
    assert cr.descrever_tela_e_tomada(marcos, "tempo sem uso (ela apagou sozinha)",
                                      cr.inicio_do_historico(HISTORICO_PISCANDO)) == [
        "o histórico do celular começa em 10/11 18:00 (aqui, só as últimas 24 h)",
        "tela: 10/11 18:00 acesa (100%); 11/11 06:44 apagada (82%; a tomada piscou junto); 11/11 08:14 acesa "
        "(82%; a tomada piscou junto)",
        "tomada: saiu e voltou em até 2 min 4 vez(es), às 11/11 06:44, 07:12, 07:40, 08:14; fora das 11/11 09:00 às "
        "11/11 09:25 (25 min); 10/11 18:00 na tomada (carregador) (100%)",
        "carga fora das piscadas: 10/11 18:00 carga cheia (100%); 11/11 09:00 descarregando (80%); 11/11 09:25 "
        "carregando (79%); 11/11 09:50 carga em pausa (80%)",
        "a tela apagou pela última vez por: tempo sem uso (ela apagou sozinha)"]
    # Fora da tomada até o fim do histórico, e o limite do que aparece (com quantos ficaram antes).
    fora = cr.descrever_tela_e_tomada(marcos[:-2], None)
    assert "fora das 11/11 09:00 em diante" in fora[1]
    monkeypatch.setattr(cr, "MARCOS_MOSTRADOS", 2)
    linhas = cr.descrever_tela_e_tomada(marcos, None)
    assert linhas[0] == ("tela: (mais 1 antes); 11/11 06:44 apagada (82%; a tomada piscou junto); 11/11 08:14 "
                         "acesa (82%; a tomada piscou junto)")
    assert linhas[1].startswith("tomada: saiu e voltou em até 2 min 4 vez(es), às 11/11 07:40, 08:14 (e mais 2 "
                                "antes)")


def test_motivo_da_tela_apagada_em_palavras_fixas(cr):
    assert cr.interpretar_motivo_da_tela_apagada("  mLastSleepReason=power_button\n") == "o botão de ligar"
    assert cr.interpretar_motivo_da_tela_apagada("  mLastSleepReason=lid_switch\n") == "lid_switch"
    assert cr.interpretar_motivo_da_tela_apagada("  mWakefulness=Awake\n") is None


def _adb_do_historico(monkeypatch, cr, historico, pedidos):
    """O adb de mentira das leituras do histórico, da tela, da tela de bloqueio e da carga."""
    respostas = {("dumpsys", "batterystats"): (0, historico),
                 ("dumpsys", "power"): (0, "  mWakefulness=Awake\n  mLastSleepReason=timeout\n"),
                 ("dumpsys", "activity"): (0, "  KeyguardController:\n    mKeyguardShowing=true\n"),
                 ("dumpsys", "battery"): (0, BATERIA_NA_TOMADA),
                 ("settings", "get"): (0, "7\n")}
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or respostas[partes[4:6]])
    return respostas


def test_historico_da_tela_e_da_tomada_lido_pelo_adb_sem_mudar_nada(cr, monkeypatch):
    from datetime import datetime
    assert cr.historico_da_tela_e_da_tomada() is None
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    respostas = _adb_do_historico(monkeypatch, cr, HISTORICO, pedidos)
    linhas = cr.historico_da_tela_e_da_tomada(agora=datetime(2026, 11, 11, 15, 0))
    # Como está agora (a tela, a tela de bloqueio e a carga) e o que aconteceu, dos últimos 3 dias.
    assert linhas[0].startswith("agora: tela acesa, com a tela de bloqueio na frente; no carregador, bateria ")
    assert linhas[0].endswith("Manter ativado ligado")
    assert linhas[1] == "o histórico do celular começa em 10/11 20:00 (aqui, só as últimas 72 h)"
    assert "11/11 06:36 apagada (94%)" in linhas[2] and "fora das 11/11 06:31 às 11/11 08:27" in linhas[3]
    assert linhas[-1] == "a tela apagou pela última vez por: tempo sem uso (ela apagou sozinha)"
    # Só lendo: nada de tocar no celular nem de gravar os marcos (quem grava é a rodada do robô).
    assert {partes[4] for partes in pedidos} == {"dumpsys", "settings"}
    assert cr.marcos_guardados() == []
    respostas[("dumpsys", "batterystats")] = (1, "error: device offline")
    assert cr.historico_da_tela_e_da_tomada() is None


def test_marcos_guardados_no_servidor_sem_repetir_e_por_3_dias(cr):
    # O celular apaga o próprio histórico; o servidor junta cada leitura ao que já guardou, sem repetir o
    # que duas leituras trazem nem o estado do começo de um histórico novo (o mesmo marco seguido).
    from datetime import datetime
    agora = datetime(2026, 11, 11, 15, 0)
    antes = [(datetime(2026, 11, 8, 10, 0), "tela apagada", 90),         # mais de 3 dias: sai
             (datetime(2026, 11, 11, 6, 44), "tela apagada", 82),
             (datetime(2026, 11, 11, 6, 44), "fora da tomada", 82),
             (datetime(2026, 11, 11, 8, 14), "na tomada (carregador)", 81),
             (datetime(2026, 11, 11, 8, 14), "tela acesa", 81)]
    # O histórico novo do celular, que começou às 11:16: o estado do começo repete a tela acesa e a tomada.
    novos = [(datetime(2026, 11, 11, 11, 16), "tela acesa", 82),
             (datetime(2026, 11, 11, 11, 16), "na tomada (carregador)", 82),
             (datetime(2026, 11, 11, 11, 22), "fora da tomada", 82),
             (datetime(2026, 11, 11, 11, 22, 20), "na tomada (carregador)", 81)]
    juntos = cr.juntar_marcos(antes, novos + antes[2:], agora)
    assert [(f"{q:%d/%m %H:%M}", m) for q, m, _c in juntos] == [
        ("11/11 06:44", "tela apagada"), ("11/11 06:44", "fora da tomada"),
        ("11/11 08:14", "tela acesa"), ("11/11 08:14", "na tomada (carregador)"),
        ("11/11 11:22", "fora da tomada"), ("11/11 11:22", "na tomada (carregador)")]
    assert cr.juntar_marcos([], [], agora) == []


def test_rodada_guarda_o_historico_do_celular_e_o_estado_mostra_o_guardado(cr, monkeypatch):
    from datetime import datetime
    assert cr.guardar_marcos_do_celular() is None                       # sem o celular, nada
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-24 16:05:00")
    pedidos = []
    respostas = _adb_do_historico(monkeypatch, cr, HISTORICO, pedidos)
    assert cr.guardar_marcos_do_celular(datetime(2026, 11, 11, 15, 0)) == 10
    assert cr.marcos_guardados()[3] == (datetime(2026, 11, 11, 6, 31, 40), "descarregando", 95)
    # O celular apagou o histórico dele (começa de novo às 12:00, já na tomada): o guardado continua.
    respostas[("dumpsys", "batterystats")] = (0, """Battery History (0% used, 10 used of 4096KB):
                    0 (10) RESET:TIME: 2026-11-11-12-00-00
                    0 (2) 081 c0900020 status=not-charging plug=ac +plugged +screen
          +1h00m00s000ms (2) 080 c0900020 -screen
""")
    assert cr.guardar_marcos_do_celular(datetime(2026, 11, 11, 15, 0)) == 11
    linhas = cr.historico_da_tela_e_da_tomada(agora=datetime(2026, 11, 11, 15, 0))
    assert linhas[1] == ("o histórico do celular começa em 11/11 12:00; o guardado no servidor, em 10/11 20:00 "
                         "(aqui, só as últimas 72 h)")
    assert linhas[2] == ("tela: 10/11 20:00 acesa (100%); 11/11 06:36 apagada (94%); 11/11 08:27 acesa (81%; a "
                         "tomada mexeu junto); 11/11 13:00 apagada (80%)")
    # Sem resposta do celular, o guardado fica como estava.
    respostas[("dumpsys", "batterystats")] = (1, "error: device offline")
    assert cr.guardar_marcos_do_celular(datetime(2026, 11, 11, 15, 0)) is None
    assert len(cr.marcos_guardados()) == 11




class CelularDaRotacao:
    """O celular de mentira que responde à rotação da tela pelo d.shell do uiautomator2 (a noite e o explorar)."""

    def __init__(self, rotacao, gira=True, responde=True):
        self.rotacao, self.gira, self.responde, self.comandos = dict(rotacao), gira, responde, []

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes[:3] == ["settings", "get", "system"] and self.responde:
            saida = self.rotacao.get(partes[3], "null") + "\n"
        elif partes[:3] == ["settings", "put", "system"] and self.gira:
            self.rotacao[partes[3]] = partes[4]
        return types.SimpleNamespace(output=saida, exit_code=0)

    def mudancas(self):
        return [c for c in self.comandos if c[:2] == ["settings", "put"]]


def test_a_tela_fica_sempre_em_pe_com_a_rotacao_automatica_desligada(cr):
    # P301 2 (26/11/2026): de madrugada, com o celular de lado e a rotação automática ligada, a página da aula ficou
    # deitada no Chrome. O robô desliga a rotação automática de vez e põe a tela em pé, nessa ordem (com a rotação
    # automática ligada, a posição escolhida não vale), e confere pela leitura.
    deitada = CelularDaRotacao({"accelerometer_rotation": "1", "user_rotation": "1"})
    assert cr.deixar_a_tela_em_pe(deitada) == cr.POSTA_EM_PE
    assert deitada.rotacao == {"accelerometer_rotation": "0", "user_rotation": "0"}
    assert deitada.mudancas() == [["settings", "put", "system", "accelerometer_rotation", "0"],
                                  ["settings", "put", "system", "user_rotation", "0"]]
    # Já em pé: só lê, nada muda.
    em_pe = CelularDaRotacao({"accelerometer_rotation": "0", "user_rotation": "0"})
    assert cr.deixar_a_tela_em_pe(em_pe) == cr.JA_EM_PE and em_pe.mudancas() == []
    # Só a rotação automática ligada, com a tela em pé: ela é desligada, e a posição fica.
    automatica = CelularDaRotacao({"accelerometer_rotation": "1", "user_rotation": "0"})
    assert cr.deixar_a_tela_em_pe(automatica) == cr.POSTA_EM_PE
    assert automatica.mudancas() == [["settings", "put", "system", "accelerometer_rotation", "0"]]
    # O Android que não muda: não ficou em pé. O celular que não responde: sem a leitura, e nada é mudado.
    teimoso = CelularDaRotacao({"accelerometer_rotation": "1", "user_rotation": "1"}, gira=False)
    assert cr.deixar_a_tela_em_pe(teimoso) == cr.NAO_FICOU_EM_PE
    calado = CelularDaRotacao({"accelerometer_rotation": "1"}, responde=False)
    assert cr.deixar_a_tela_em_pe(calado) is None and calado.mudancas() == []


class CelularDasNotificacoes:
    """O celular de mentira que responde às configurações globais pelo d.shell do uiautomator2."""

    def __init__(self, globais, muda=True, responde=True):
        self.globais, self.muda, self.responde, self.comandos = dict(globais), muda, responde, []

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes[:3] == ["settings", "get", "global"] and self.responde:
            saida = self.globais.get(partes[3], "null") + "\n"
        elif partes[:3] == ["settings", "put", "global"] and self.muda:
            self.globais[partes[3]] = partes[4]
        return types.SimpleNamespace(output=saida, exit_code=0)

    def mudancas(self):
        return [c for c in self.comandos if c[:2] == ["settings", "put"]]


def test_as_notificacoes_nunca_descem_por_cima_da_tela(cr):
    # P344 (30/11/2026): nas gravações das aulas 16 e 19 do curso 1, a notificação que desceu no alto tampou o vídeo
    # da aula; o Rafael não usa as notificações neste celular, nem depois do curso. Ela fica só na barra do alto.
    nunca_mudou = CelularDasNotificacoes({})
    assert cr.esconder_as_notificacoes(nunca_mudou) == cr.ESCONDIDAS
    assert nunca_mudou.globais == {"heads_up_notifications_enabled": "0"}
    ligadas = CelularDasNotificacoes({"heads_up_notifications_enabled": "1"})
    assert cr.esconder_as_notificacoes(ligadas) == cr.ESCONDIDAS
    assert ligadas.mudancas() == [["settings", "put", "global", "heads_up_notifications_enabled", "0"]]
    # Já escondidas: só lê, nada muda.
    escondidas = CelularDasNotificacoes({"heads_up_notifications_enabled": "0"})
    assert cr.esconder_as_notificacoes(escondidas) == cr.JA_ESCONDIDAS and escondidas.mudancas() == []
    # O Android que não muda: não ficaram escondidas. O celular que não responde: sem a leitura, e nada é mudado.
    teimoso = CelularDasNotificacoes({"heads_up_notifications_enabled": "1"}, muda=False)
    assert cr.esconder_as_notificacoes(teimoso) == cr.NAO_FICARAM_ESCONDIDAS
    calado = CelularDasNotificacoes({}, responde=False)
    assert cr.esconder_as_notificacoes(calado) is None and calado.mudancas() == []


def test_a_rodada_do_robo_poe_a_tela_em_pe_pelo_adb_do_servidor(cr, monkeypatch):
    # Sem o d do uiautomator2 (a rodada do robô), pelo adb do servidor, com o endereço do celular guardado.
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    rotacao, pedidos = {"accelerometer_rotation": "1", "user_rotation": "0"}, []

    def adb(*partes, timeout=0):
        # ("adb", "-s", endereço, "shell", "settings", "get"|"put", "system", nome[, valor])
        pedidos.append(partes)
        if partes[4:7] == ("settings", "get", "system"):
            return 0, rotacao[partes[7]] + "\n"
        if partes[4:7] == ("settings", "put", "system"):
            rotacao[partes[7]] = partes[8]
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", adb)
    assert cr.deixar_a_tela_em_pe() == cr.POSTA_EM_PE
    assert rotacao == {"accelerometer_rotation": "0", "user_rotation": "0"}
    assert ("adb", "-s", f"{IP}:37000", "shell", "settings", "put", "system", "accelerometer_rotation", "0") in pedidos
    # Sem o celular pareado, nem tenta.
    cr._gravar(ip="", porta=0)
    assert cr.deixar_a_tela_em_pe() is None


MENU_DA_SUITE = ("com.google.android.marvin.talkback/"
                 "com.google.android.accessibility.accessibilitymenu.AccessibilityMenuService")


class CelularDaAcessibilidade:
    """O celular de mentira com os serviços de acessibilidade, pelo d.shell do uiautomator2."""

    def __init__(self, instalados=(MENU_DA_SUITE,), ligados="", ativa="0", lista=True):
        self.instalados, self.lista, self.comandos = list(instalados), lista, []
        self.seguro = {"enabled_accessibility_services": ligados, "accessibility_enabled": ativa}

    def shell(self, partes):
        import types
        self.comandos.append(partes)
        saida = ""
        if partes[:3] == ["settings", "get", "secure"]:
            saida = (self.seguro.get(partes[3]) or "null") + "\n"
        elif partes[:3] == ["settings", "put", "secure"]:
            self.seguro[partes[3]] = partes[4]
        elif partes[:3] == ["settings", "delete", "secure"]:
            self.seguro.pop(partes[3], None)
        elif partes[:3] == ["cmd", "package", "query-services"] and self.lista:
            # O Android escreve "pacote/.Classe" quando a classe começa pelo pacote.
            saida = "".join(f"{s.replace(s.split('/')[0] + '/' + s.split('/')[0], s.split('/')[0] + '/')}\n"
                            for s in self.instalados)
        elif partes[:2] == ["pm", "path"]:
            saida = "".join(f"package:/system/{p}.apk\n" for p in {s.split("/")[0] for s in self.instalados}
                            if p == partes[2])
        return types.SimpleNamespace(output=saida, exit_code=0)


def test_menu_de_acessibilidade_ligado_para_o_curso_e_desligado_como_estava(cr, bm):
    # P333 (28/11/2026): o Chrome 158 só monta a página para a leitura da tela com um serviço de acessibilidade
    # ligado. O servidor liga o Menu de acessibilidade para o curso e, antes da Shopee, o desliga: tudo volta como
    # estava, também a acessibilidade desligada.
    celular = CelularDaAcessibilidade()
    assert cr.ligar_o_menu(celular) == cr.MENU_LIGADO
    assert celular.seguro == {"enabled_accessibility_services": MENU_DA_SUITE, "accessibility_enabled": "1"}
    assert cr.ligar_o_menu(celular) == cr.MENU_JA_LIGADO
    assert cr.desligar_o_menu(celular) == cr.MENU_DESLIGADO
    assert celular.seguro == {"accessibility_enabled": "0"}
    assert cr.desligar_o_menu(celular) == ""   # nada mais a desligar


def test_menu_de_acessibilidade_deixa_os_outros_servicos_como_estavam(cr, bm):
    outro = "com.exemplo.leitor/com.exemplo.leitor.Servico"
    celular = CelularDaAcessibilidade(instalados=(outro, MENU_DA_SUITE), ligados=outro, ativa="1")
    assert cr.ligar_o_menu(celular) == cr.MENU_LIGADO
    assert celular.seguro["enabled_accessibility_services"] == f"{outro}:{MENU_DA_SUITE}"
    assert cr.desligar_o_menu(celular) == cr.MENU_DESLIGADO
    assert celular.seguro == {"enabled_accessibility_services": outro, "accessibility_enabled": "1"}
    # O menu que já estava ligado (por outra pessoa) não é do servidor: o desligar não mexe nele.
    ja = CelularDaAcessibilidade(ligados=MENU_DA_SUITE, ativa="1")
    assert cr.ligar_o_menu(ja) == cr.MENU_JA_LIGADO and cr.desligar_o_menu(ja) == ""
    assert ja.seguro["enabled_accessibility_services"] == MENU_DA_SUITE


def test_menu_de_acessibilidade_sem_o_menu_ou_sem_a_lista_do_android(cr, bm):
    sem = CelularDaAcessibilidade(instalados=("com.exemplo.leitor/com.exemplo.leitor.Servico",))
    assert cr.ligar_o_menu(sem) == cr.SEM_O_MENU
    assert [c for c in sem.comandos if c[:2] == ["settings", "put"]] == []
    # Sem o query-services (Android antigo), o pacote do menu instalado vale.
    antigo = CelularDaAcessibilidade(lista=False)
    assert cr.ligar_o_menu(antigo) == cr.MENU_LIGADO


class ServidorDoUiautomator:
    """O servidor do uiautomator2 no celular, de mentira: só o Configurator (o getConfigurator e o setConfigurator)."""

    def __init__(self, bandeiras=0, responde=True):
        self.config = {"actionAcknowledgmentTimeout": 3000, "keyInjectionDelay": 0, "scrollAcknowledgmentTimeout": 200,
                       "uiAutomationFlags": bandeiras, "waitForIdleTimeout": 10000, "waitForSelectorTimeout": 10000}
        self.responde, self.enviados = responde, []

    def getConfigurator(self):
        if not self.responde:
            raise RuntimeError("sem o servidor do uiautomator2")
        return dict(self.config)

    def setConfigurator(self, info):
        self.enviados.append(dict(info))
        self.config = dict(info)
        return dict(info)


class AparelhoComServidor:
    def __init__(self, servidor):
        self.jsonrpc = servidor


def test_leitura_da_tela_sem_desligar_os_servicos_de_acessibilidade(cr):
    # 28/11/2026, 18:03: com o Menu ligado (P333 1), a aula seguiu em branco: a leitura da tela do uiautomator2
    # desligava o menu (no log do Chrome, ligado, mas nenhum serviço rodando). A opção do Android que não desliga os
    # serviços vai ao Configurator do servidor dele, com o resto da configuração como estava, uma vez só.
    servidor = ServidorDoUiautomator()
    aparelho = AparelhoComServidor(servidor)
    assert cr.leitura_sem_desligar_os_servicos(aparelho) is True
    assert servidor.enviados == [{**ServidorDoUiautomator().config, "uiAutomationFlags": cr.LEITURA_SEM_DESLIGAR}]
    assert cr.leitura_sem_desligar_os_servicos(aparelho) is False   # já estava assim: não reconecta de novo
    assert len(servidor.enviados) == 1
    # As outras opções que já estavam na leitura ficam.
    outra = ServidorDoUiautomator(bandeiras=2)
    assert cr.leitura_sem_desligar_os_servicos(AparelhoComServidor(outra)) is True
    assert outra.config["uiAutomationFlags"] == 2 | cr.LEITURA_SEM_DESLIGAR
    # Sem a resposta do servidor (ou sem o uiautomator2), None, e nada muda.
    calado = ServidorDoUiautomator(responde=False)
    assert cr.leitura_sem_desligar_os_servicos(AparelhoComServidor(calado)) is None
    assert cr.leitura_sem_desligar_os_servicos(object()) is None and calado.enviados == []


DUMPSYS_COM_O_MENU = """ACCESSIBILITY MANAGER (dumpsys accessibility)

currentUserId=0
User state[
     attributes:{id=0, touchExplorationEnabled=false, serviceHandlesDoubleTap=false}
     Bound services:{Service[label=Menu de acessibilidade, feedbackType[FEEDBACK_GENERIC], capabilities=1, \
eventTypes=TYPES_ALL_MASK, notificationTimeout=0, requestA11yBtn=false]}
     Enabled services:{{%s}}
     Binding services:{}
     Crashed services:{}
""" % MENU_DA_SUITE


class CelularDoDumpsys:
    def __init__(self, saida):
        self.saida = saida

    def shell(self, partes):
        import types
        return types.SimpleNamespace(output=self.saida if partes[:2] == ["dumpsys", "accessibility"] else "",
                                     exit_code=0)


def test_servicos_de_acessibilidade_rodando_pelo_dumpsys(cr):
    # O registro do curso diz quantos serviços o Android tem rodando: o menu ligado e suprimido conta 0.
    assert cr.servicos_rodando(CelularDoDumpsys(DUMPSYS_COM_O_MENU)) == 1
    suprimido = DUMPSYS_COM_O_MENU.replace(DUMPSYS_COM_O_MENU[DUMPSYS_COM_O_MENU.index("Bound services:"):
                                                              DUMPSYS_COM_O_MENU.index("     Enabled")],
                                           "Bound services:{}\n")
    assert cr.servicos_rodando(CelularDoDumpsys(suprimido)) == 0
    assert cr.servicos_rodando(CelularDoDumpsys("")) is None   # sem a leitura (ou outro formato)


def test_a_rodada_do_robo_desliga_o_menu_do_curso_antes_da_shopee(monkeypatch):
    import robo_shopee_video as robo
    import celular_robo
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d=None: celular_robo.JA_EM_PE)
    monkeypatch.setattr(celular_robo, "desligar_o_menu", lambda d=None: celular_robo.MENU_DESLIGADO)
    robo._tela_em_pe()
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     robo.PROCESSO_DA_TELA) == (celular_robo.MENU_DESLIGADO, "antes da rodada do robô")


class AdbDaPortaFixa:
    """
    O adb do celular para a porta fixa (P382 1): a porta da depuração (DEPURACAO) conecta; o tcpip
    abre a porta fixa (se `abre`) e reinicia o adb do celular, e a porta da depuração muda; a
    Depuração USB começa como `usb`.
    """
    DEPURACAO = 41235

    def __init__(self, abre=True, usb="0"):
        self.abre, self.usb, self.pedidos, self.reiniciou = abre, usb, [], False

    def __call__(self, *partes, timeout=0):
        self.pedidos.append(partes)
        if partes[1] == "connect":
            porta = int(partes[2].rsplit(":", 1)[1])
            if (porta == 5555 and not (self.reiniciou and self.abre)) or (porta == self.DEPURACAO and self.reiniciou):
                return 1, "failed to connect to 'x', Connection refused"
            return 0, "connected to x"
        if partes[1] == "disconnect":
            return 0, ""
        if "tcpip" in partes:
            self.reiniciou = True
            return 0, "restarting in TCP mode port: 5555"
        if "get-state" in partes:
            if self.reiniciou and partes[2].endswith(f":{self.DEPURACAO}"):
                return 1, "error: device not found"
            return 0, "device"
        if "settings" in partes:
            if "put" in partes:
                self.usb = partes[-1]
                return 0, ""
            return 0, self.usb
        return 0, {"ro.product.manufacturer": "motorola", "ro.product.model": "moto g84 5G",
                   "ro.build.version.release": "14"}.get(partes[-1], "")


SQL_DA_PORTA_FIXA = "SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid DESC"


def _porta_fixa_de_verdade(cr, monkeypatch, de_verdade, adb):
    monkeypatch.setattr(cr, "fixar_a_porta", de_verdade["fixar"])
    monkeypatch.setattr(cr, "PAUSA_DA_PORTA_FIXA", 0)
    monkeypatch.setattr(cr.av, "_rodar", adb)


def test_conectado_pela_depuracao_passa_a_porta_fixa_e_liga_a_depuracao_usb(cr, monkeypatch, de_verdade):
    # P382 1: a troca de ponto de Wi-Fi desliga a Depuração por Wi-Fi, e a porta dela muda; a porta
    # fixa fica aberta até o celular reiniciar. Sem a Depuração USB, o Android pararia o adb inteiro.
    adb = AdbDaPortaFixa()
    _porta_fixa_de_verdade(cr, monkeypatch, de_verdade, adb)
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: True if adb.reiniciou else None)
    assert cr.conectar(IP, 41235) == (True, "motorola moto g84 5G, Android 14")
    assert cr.endereco() == f"{IP}:{cr.PORTA_FIXA}" and cr.PORTA_FIXA == 5555
    assert ("adb", "-s", f"{IP}:41235", "tcpip", "5555") in adb.pedidos
    assert ("adb", "disconnect", f"{IP}:41235") in adb.pedidos
    assert ("adb", "-s", f"{IP}:5555", "shell", "settings", "put", "global", "adb_enabled", "1") in adb.pedidos
    assert consultar(SQL_DA_PORTA_FIXA, cr.PROCESSO_DA_PORTA_FIXA) == (
        "ligada", "aberta agora; depuração USB: ligada agora")
    assert cr.ler()["porta_fixa_em"] and not cr.ler()["porta_fixa_falhou_em"]


def test_porta_fixa_ja_aberta_so_conecta_sem_reiniciar_o_adb_do_celular(cr, monkeypatch, de_verdade):
    # Com a porta fixa aberta, quem estiver usando o celular segue: nada reinicia nem muda.
    adb = AdbDaPortaFixa(usb="1")
    adb.reiniciou = True
    adb.DEPURACAO = 41236
    _porta_fixa_de_verdade(cr, monkeypatch, de_verdade, adb)
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: True)
    assert cr.conectar(IP, 41235)[0] and cr.endereco() == f"{IP}:5555"
    assert not [p for p in adb.pedidos if "tcpip" in p or "put" in p]
    assert consultar(SQL_DA_PORTA_FIXA, cr.PROCESSO_DA_PORTA_FIXA) == (
        "ligada", "já estava aberta; depuração USB: já ligada")


def test_porta_fixa_que_nao_abre_volta_a_porta_nova_da_depuracao_e_espera_24h(cr, monkeypatch, de_verdade):
    # O pedido da porta fixa reinicia o adb do celular e muda a porta da depuração: sem a porta fixa, a
    # conexão vai à porta nova, e o pedido só se repete 24 h depois.
    from datetime import datetime, timedelta
    adb = AdbDaPortaFixa(abre=False)
    _porta_fixa_de_verdade(cr, monkeypatch, de_verdade, adb)
    monkeypatch.setattr(cr, "ESPERA_DA_PORTA_FIXA", 0)
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: None)
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [43000])
    assert cr.conectar(IP, 41235) == (True, "motorola moto g84 5G, Android 14")
    assert cr.endereco() == f"{IP}:43000"
    resultado, detalhe = consultar(SQL_DA_PORTA_FIXA, cr.PROCESSO_DA_PORTA_FIXA)
    assert resultado == "não abriu" and detalhe.startswith("a porta fixa não conectou (") and IP not in detalhe
    assert not cr.pode_pedir_a_porta_fixa()
    assert cr.conectar(IP, 43000)[0] and cr.endereco() == f"{IP}:43000"
    assert len([p for p in adb.pedidos if "tcpip" in p]) == 1
    from fuso import fuso_horario
    assert cr.pode_pedir_a_porta_fixa(datetime.now(fuso_horario) + timedelta(hours=25))


def test_porta_fixa_sem_a_chave_aceita_nao_insiste(cr, monkeypatch):
    # Cada tentativa sem a chave aceita mostraria de novo, no celular, o pedido de permissão.
    monkeypatch.setattr(cr, "ESPERA_DA_PORTA_FIXA", 60)
    tentativas = []
    monkeypatch.setattr(cr, "_conectar", lambda ip, porta: tentativas.append(porta) or (
        False, cr._motivo((1, "failed to authenticate to x"))))
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    ok, motivo = cr._esperar_a_porta_fixa(IP, pausa=lambda s: pytest.fail("não devia esperar"), relogio=lambda: 0)
    assert not ok and cr.pede_pareamento(motivo) and tentativas == [cr.PORTA_FIXA]


def test_reconexao_tenta_a_porta_fixa_antes_de_procurar_a_da_depuracao(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "adb_do_celular_responde", lambda ip, porta, prazo=0: True)
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: pytest.fail("não devia procurar a porta da depuração"))
    tentadas = []
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: tentadas.append(porta) or (
        (True, "moto g(100)") if porta == cr.PORTA_FIXA else (False, "o celular recusou")))
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert tentadas == [37000, cr.PORTA_FIXA]


def test_ligacao_presa_na_porta_fixa_diz_que_a_porta_fixa_ficou_aberta(cr, monkeypatch):
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-11 19:00:00", visto_em="2026-12-11 19:10:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)") if porta == cr.PORTA_FIXA
                        else pytest.fail("não devia tentar outra porta"))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert cr.ler()["ultima_queda"]["motivo"] == cr.LIGACAO_PRESA_NA_PORTA_FIXA
    assert cr.motivo_da_queda("2026-12-11 19:10:00", mesma_porta=True)[0] == cr.LIGACAO_PRESA


def test_estado_mostra_a_porta_fixa_e_a_depuracao_usb_sem_o_numero(cr, monkeypatch):
    # O log do android.yml é público: a porta fixa aparece como "a fixa", nunca o número.
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-11 19:00:00")
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [])
    monkeypatch.setattr(cr, "porta_responde", lambda ip, porta: porta == cr.PORTA_FIXA)
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (
        (0, "1") if "adb_enabled" in partes else (0, "0") if "settings" in partes else (0, "device")))
    linha = cr.descrever_estado()
    assert "porta guardada: a fixa, aberta | adb: device" in linha and "depuração USB: ligada" in linha
    assert "5555" not in linha and IP not in linha
    cr._gravar(porta_fixa_falhou_em="2026-12-11 19:20:00")
    assert "porta fixa: não abriu em 11/12 19:20" in cr.descrever_estado()


def test_painel_do_celular_mostra_a_porta_fixa(bm, cr, monkeypatch, Msg, Est):
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g84", "android", True, IP)))
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-12-11 19:00:00", modelo="moto g84")
    monkeypatch.setattr(cr, "conectado", lambda: True)
    monkeypatch.setattr(cr, "ler_prazo_da_autorizacao", lambda: 0)
    tela = Msg("Celular do Robô 📱")
    rodar(sv.celular_handler(tela, Est()))
    assert "Porta fixa: ⏳ o servidor liga sozinho na próxima conexão" in tela.saidas[0]
    cr._gravar(porta=cr.PORTA_FIXA)
    tela = Msg("Celular do Robô 📱")
    rodar(sv.celular_handler(tela, Est()))
    assert "Porta fixa: ✅ ligada: a troca de Wi-Fi não derruba mais o celular" in tela.saidas[0]
    assert "5555" not in tela.saidas[0]
    passo = Msg("Passo a Passo 📖")
    rodar(sv.passo_a_passo_handler(passo, Est()))
    # Desde a P386 1, o servidor liga a porta fixa com a Depuração USB sozinho, e o guia só conta isso.
    assert "a porta fixa com a Depuração USB" in passo.saidas[0] and "eu faço o resto sozinho" in passo.saidas[0]


class InstalacaoFalsa:
    """O adb install do ajudante: termina depois de `voltas` olhadas, com a saída dada."""

    def __init__(self, saidas, voltas=0):
        self.saidas, self.voltas, self.feitas = list(saidas), voltas, []

    def __call__(self, comando, **_k):
        self.feitas.append(comando)
        saida, voltas = self.saidas.pop(0), self.voltas
        codigo = 0 if "Success" in saida else 1

        class Processo:
            returncode = codigo
            stdout = __import__("io").StringIO(saida)

            def poll(self_inner):
                nonlocal voltas
                if voltas > 0:
                    voltas -= 1
                    return None
                return codigo

            def kill(self_inner):
                pass
        return Processo()


def _adb_do_ajudante(cr, monkeypatch, permissao=True, configuracoes=None):
    """O adb do celular para o ajudante: dumpsys com ou sem a permissão, as configurações e o ARMAR."""
    configuracoes = configuracoes if configuracoes is not None else {cr.DEPURACAO_USB: "1", cr.DEPURACAO_POR_WIFI: "1"}
    pedidos = []

    def rodar(*partes, timeout=0):
        pedidos.append(partes)
        if "dumpsys" in partes:
            linha = f"{cr.PERMISSAO_DO_AJUDANTE}: granted={'true' if permissao else 'false'}"
            return 0, f"Packages:\n  Package [{cr.PACOTE_DO_AJUDANTE}] (abc):\n    {linha}\n"
        if "broadcast" in partes:
            return 0, "Broadcasting: Intent { }\nBroadcast completed: result=0"
        if "settings" in partes and "get" in partes:
            return 0, configuracoes.get(partes[-1], "null")
        if "settings" in partes and "put" in partes:
            configuracoes[partes[-2]] = partes[-1]
            return 0, ""
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", rodar)
    monkeypatch.setattr(cr, "conectado", lambda: True)
    return pedidos


def test_ajudante_instala_da_a_permissao_e_arma(cr, monkeypatch, tmp_path):
    # P383 1: o app nosso liga a Depuração por Wi-Fi depois de o celular reiniciar; o servidor o instala, dá a
    # permissão de mudar a configuração e o arma (o ARMAR também tira o app do "parado" do Android).
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pedidos = _adb_do_ajudante(cr, monkeypatch)
    instalacao = InstalacaoFalsa(["Performing Streamed Install\nSuccess\n"])
    monkeypatch.setattr("subprocess.Popen", instalacao)
    ok, frase = cr.instalar_o_ajudante(apk=str(apk), pausa=lambda s: None)
    assert (ok, frase) == (True, "instalado: com a permissão")
    assert instalacao.feitas == [["adb", "-s", f"{IP}:5555", "install", "-r", str(apk)]]
    assert ("adb", "-s", f"{IP}:5555", "shell", "pm", "grant", cr.PACOTE_DO_AJUDANTE, cr.PERMISSAO_DO_AJUDANTE) \
        in pedidos
    assert ("adb", "-s", f"{IP}:5555", "shell", "am", "broadcast", "-f", "32", "-a", cr.ACAO_DE_ARMAR, "-n",
            cr.RECEPTOR_DO_AJUDANTE) in pedidos
    assert consultar(SQL_DA_PORTA_FIXA, cr.PROCESSO_DO_AJUDANTE) == ("instalado", "com a permissão")


def test_ajudante_de_outra_chave_sai_antes_e_o_play_protect_so_pelo_vigia(cr, monkeypatch, tmp_path):
    # Cada construção assina com uma chave nova: a de antes sai. No aviso do Play Protect, só o vigia toca.
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pedidos = _adb_do_ajudante(cr, monkeypatch)
    instalacao = InstalacaoFalsa(["Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: x]", "Success\n"], voltas=2)
    monkeypatch.setattr("subprocess.Popen", instalacao)
    toques = iter([1, 0, 0, 0, 0, 0])
    ok, frase = cr.instalar_o_ajudante(vigia=lambda: next(toques), apk=str(apk), pausa=lambda s: None)
    assert ok and "1 toque(s) no aviso do Play Protect" in frase
    assert ("adb", "-s", f"{IP}:5555", "uninstall", cr.PACOTE_DO_AJUDANTE) in pedidos
    assert len(instalacao.feitas) == 2


@pytest.mark.parametrize("saida, motivo", [
    ("Failure [INSTALL_FAILED_VERIFICATION_FAILURE: /data/app/tmp/x.apk]", "o Play Protect não deixou instalar"),
    ("Failure [INSTALL_FAILED_ABORTED: User rejected permissions]", "a instalação foi recusada no celular"),
    ("Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]", "o adb não instalou (INSTALL_FAILED_INSUFFICIENT_STORAGE)"),
])
def test_ajudante_que_nao_instala_diz_o_porque_sem_a_saida_crua(cr, monkeypatch, tmp_path, saida, motivo):
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    _adb_do_ajudante(cr, monkeypatch)
    monkeypatch.setattr("subprocess.Popen", InstalacaoFalsa([saida]))
    ok, frase = cr.instalar_o_ajudante(apk=str(apk), pausa=lambda s: None)
    assert not ok and frase == f"não instalado: {motivo}" and "/data" not in frase


def test_ajudante_sem_a_permissao_nao_conta_como_instalado(cr, monkeypatch, tmp_path):
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    _adb_do_ajudante(cr, monkeypatch, permissao=False)
    monkeypatch.setattr("subprocess.Popen", InstalacaoFalsa(["Success\n"]))
    ok, frase = cr.instalar_o_ajudante(apk=str(apk), pausa=lambda s: None)
    assert not ok and frase.startswith("sem a permissão")


def test_ajudante_nao_instala_com_a_depuracao_por_wifi_desligada(cr, monkeypatch, tmp_path):
    # Armado com ela desligada, o ajudante a ligaria na hora, e numa rede que não a permite o Android mostraria o
    # pedido de permissão no celular.
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pedidos = _adb_do_ajudante(cr, monkeypatch, configuracoes={cr.DEPURACAO_USB: "1", cr.DEPURACAO_POR_WIFI: "0"})
    instalacao = InstalacaoFalsa(["Success\n"])
    monkeypatch.setattr("subprocess.Popen", instalacao)
    monkeypatch.setattr(cr, "ponto_de_agora_permitido", lambda alvo: False)
    assert cr.instalar_o_ajudante(apk=str(apk), pausa=lambda s: None) == (
        False, "não instalado: a instalação espera a Depuração por Wi-Fi ligada ou o ponto de Wi-Fi de agora com ela "
               "permitida")
    assert not instalacao.feitas and not [p for p in pedidos if "broadcast" in p or "grant" in p]
    # Num ponto que já permite a depuração (o "Sempre permitir nesta rede"), ela liga sem pedido: instala.
    monkeypatch.setattr(cr, "ponto_de_agora_permitido", lambda alvo: True)
    assert cr.instalar_o_ajudante(apk=str(apk), pausa=lambda s: None)[0]


def test_ponto_de_agora_permitido_pelo_keystore(cr, monkeypatch):
    def celular(wifi, adb):
        return lambda *partes, timeout=0: (0, adb) if partes[-1] == "adb" else (0, wifi)
    monkeypatch.setattr(cr.av, "_rodar", celular(WIFI, DUMPSYS_ADB))
    assert cr.ponto_de_agora_permitido(f"{IP}:5555") is True
    monkeypatch.setattr(cr.av, "_rodar", celular(WIFI.replace("BSSID: 02:00:00:00:00:01", "BSSID: 02:00:00:00:00:02"),
                                                 DUMPSYS_ADB))
    assert cr.ponto_de_agora_permitido(f"{IP}:5555") is False
    # Sem o keystore ou sem a conexão de agora, não se sabe: a instalação espera.
    monkeypatch.setattr(cr.av, "_rodar", celular(WIFI, "ADB MANAGER STATE (dumpsys adb):"))
    assert cr.ponto_de_agora_permitido(f"{IP}:5555") is None
    monkeypatch.setattr(cr.av, "_rodar", celular("sem conexão", DUMPSYS_ADB))
    assert cr.ponto_de_agora_permitido(f"{IP}:5555") is None


def _celular_que_roda_o_teste(cr, monkeypatch, tmp_path, ajudante_liga=True, desliga=True):
    """
    O adb do celular rodando o script_do_teste num sh de verdade, com o settings, o am e o sleep falsos: o am faz o
    ajudante ligar a depuração (ou não), e o settings guarda cada configuração num arquivo.
    """
    import subprocess
    pasta, bin_ = tmp_path / "celular", tmp_path / "bin"
    pasta.mkdir()
    bin_.mkdir()
    (pasta / cr.DEPURACAO_USB).write_text("1")
    (pasta / cr.DEPURACAO_POR_WIFI).write_text("1")
    regra_do_desligar = "" if desliga else f'[ "$3" = {cr.DEPURACAO_POR_WIFI} ] && [ "$4" = 0 ] && exit 0\n'
    scripts = {
        "settings": (f'if [ "$1" = get ]; then cat "{pasta}/$3"; else {regra_do_desligar.strip() or ":"}\n'
                     f'echo -n "$4" > "{pasta}/$3"; fi\n'),
        "am": f'echo "$@" >> "{pasta}/am"\n' + (f'echo -n 1 > "{pasta}/{cr.DEPURACAO_POR_WIFI}"\n' if ajudante_liga
                                                 else ""),
        "sleep": "exit 0\n",
    }
    for nome, corpo in scripts.items():
        (bin_ / nome).write_text("#!/bin/sh\n" + corpo)
        (bin_ / nome).chmod(0o755)
    arquivo = str(pasta / "resultado")
    pedidos = []

    def rodar(*partes, timeout=0):
        pedidos.append(partes)
        comando = partes[-1]
        if "shell" in partes and comando.startswith("nohup sh -c '"):
            assert comando.endswith("' > /dev/null 2>&1 &")
            script = comando[len("nohup sh -c '"):-len("' > /dev/null 2>&1 &")]
            assert "'" not in script
            script = script.replace(cr.ARQUIVO_DO_TESTE_NO_CELULAR, arquivo)
            subprocess.run(["sh", "-c", script], env={"PATH": f"{bin_}:/usr/bin:/bin"}, check=True, timeout=30)
            return 0, ""
        if "cat" in partes:
            try:
                return 0, open(arquivo).read()
            except OSError:
                return 1, "No such file or directory"
        if "rm" in partes:
            if os.path.exists(arquivo):
                os.remove(arquivo)
            return 0, ""
        if "dumpsys" in partes:
            return 0, f"Packages:\n  Package [{cr.PACOTE_DO_AJUDANTE}] (abc):\n    {cr.PERMISSAO_DO_AJUDANTE}: granted=true\n"
        if "settings" in partes and "get" in partes:
            return 0, (pasta / partes[-1]).read_text()
        return 0, ""
    monkeypatch.setattr(cr.av, "_rodar", rodar)
    monkeypatch.setattr(cr, "conectado", lambda: True)
    return pasta, pedidos


def test_teste_do_ajudante_roda_no_celular_e_confere_que_ele_liga_a_depuracao(cr, monkeypatch, tmp_path):
    # Sem reiniciar o celular: o script, solto no celular, desliga a Depuração por Wi-Fi e manda o ARMAR; o ajudante
    # a liga de novo. O resultado vem do arquivo do celular, que sai depois.
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pasta, pedidos = _celular_que_roda_o_teste(cr, monkeypatch, tmp_path)
    assert cr.testar_o_ajudante(pausa=lambda s: None) == (
        True, "teste ok: o ajudante ligou a Depuração por Wi-Fi sozinho")
    assert (pasta / "am").read_text().split() == ["broadcast", "-f", "32", "-a", cr.ACAO_DE_ARMAR, "-n",
                                                   cr.RECEPTOR_DO_AJUDANTE]
    assert (pasta / cr.DEPURACAO_POR_WIFI).read_text() == "1" and not (pasta / "resultado").exists()
    assert cr.ler()["ajudante_teste"]["resultado"] == "teste ok"
    # 12/12, 04:07: armado na instalação, logo antes, o ajudante confere de novo 5 s depois e a ligava de volta no
    # meio do teste. O teste espera essa conferência acabar antes de desligar a depuração.
    script = cr.script_do_teste()
    assert script.startswith(f"sleep {cr.ESPERA_ANTES_DO_TESTE};") and cr.ESPERA_ANTES_DO_TESTE > 5
    assert script.index(f"sleep {cr.ESPERA_ANTES_DO_TESTE};") < script.index(f"{cr.DEPURACAO_POR_WIFI} 0")


def test_teste_do_ajudante_que_nao_liga_deixa_a_depuracao_ligada_pelo_proprio_celular(cr, monkeypatch, tmp_path):
    # Sem o ajudante no prazo, o próprio script a liga de volta: o celular nunca fica sem ela, mesmo com a ligação
    # do adb caída.
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pasta, _ = _celular_que_roda_o_teste(cr, monkeypatch, tmp_path, ajudante_liga=False)
    ok, frase = cr.testar_o_ajudante(pausa=lambda s: None)
    assert not ok and frase.startswith("teste falhou") and "o celular a ligou de volta" in frase
    assert (pasta / cr.DEPURACAO_POR_WIFI).read_text() == "1"


def test_teste_do_ajudante_sem_desligar_nao_conta(cr, monkeypatch, tmp_path):
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    pasta, _ = _celular_que_roda_o_teste(cr, monkeypatch, tmp_path, desliga=False)
    assert cr.testar_o_ajudante(pausa=lambda s: None) == (
        False, "não testado: a Depuração por Wi-Fi não desligou para o teste")
    assert not (pasta / "am").exists()


def test_teste_do_ajudante_le_o_resultado_depois_de_a_ligacao_voltar(cr, monkeypatch, tmp_path):
    # A ligação pela porta fixa pode cair enquanto a depuração desliga: o servidor espera ela voltar para ler.
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    _celular_que_roda_o_teste(cr, monkeypatch, tmp_path)
    ligacao = iter([True, False, False, True])
    monkeypatch.setattr(cr, "conectado", lambda: next(ligacao, True))
    assert cr.testar_o_ajudante(pausa=lambda s: None)[0]


def test_teste_do_ajudante_sem_resultado_no_prazo(cr, monkeypatch, tmp_path):
    cr._gravar(ip=IP, porta=cr.PORTA_FIXA, pareado_em="2026-12-12 00:00:00")
    _celular_que_roda_o_teste(cr, monkeypatch, tmp_path)
    ligacao = iter([True])
    monkeypatch.setattr(cr, "conectado", lambda: next(ligacao, False))
    relogio = iter(range(0, 1000, 5))
    assert cr.testar_o_ajudante(relogio=lambda: next(relogio), pausa=lambda s: None) == (
        False, "não testado: o celular não deu o resultado do teste no prazo")


@pytest.mark.parametrize("porta, usb, wifi, motivo", [
    (37000, "1", "1", "porta fixa"),
    (5555, "0", "1", "Depuração USB"),
    (5555, "1", "0", "Depuração por Wi-Fi ligada nesta rede"),
])
def test_teste_do_ajudante_so_roda_quando_nao_derruba_o_adb(cr, monkeypatch, porta, usb, wifi, motivo):
    # Sem a Depuração USB, desligar a de Wi-Fi pararia o adb inteiro; com ela desligada antes, a rede pode não permitir
    # a depuração (o Android mostraria o pedido no celular).
    cr._gravar(ip=IP, porta=porta, pareado_em="2026-12-12 00:00:00")
    configuracoes = {cr.DEPURACAO_USB: usb, cr.DEPURACAO_POR_WIFI: wifi}
    pedidos = _adb_do_ajudante(cr, monkeypatch, configuracoes=configuracoes)
    ok, frase = cr.testar_o_ajudante(pausa=lambda s: None)
    assert not ok and frase.startswith("não testado") and motivo in frase
    assert not [p for p in pedidos if "put" in p or "nohup" in p[-1]]


def test_estado_diz_se_o_ajudante_esta_instalado(cr, monkeypatch):
    _adb_do_ajudante(cr, monkeypatch)
    assert cr.ajudante_agora(f"{IP}:5555") == "com a permissão"
    _adb_do_ajudante(cr, monkeypatch, permissao=False)
    assert cr.ajudante_agora(f"{IP}:5555") == "sem a permissão"
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, "Unable to find package: x"))
    assert cr.ajudante_agora(f"{IP}:5555") == "não instalado"


def test_nomes_do_ajudante_iguais_aos_do_manifesto(cr):
    # O servidor arma e confere o ajudante pelos nomes do AndroidManifest.xml dele.
    import xml.etree.ElementTree as ET
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    android = "{http://schemas.android.com/apk/res/android}"
    manifesto = ET.parse(os.path.join(raiz, "ajudante_celular", "AndroidManifest.xml")).getroot()
    assert manifesto.get("package") == cr.PACOTE_DO_AJUDANTE
    permissoes = {p.get(android + "name") for p in manifesto.iter("uses-permission")}
    assert cr.PERMISSAO_DO_AJUDANTE in permissoes
    receptor = next(r for r in manifesto.iter("receiver") if r.get(android + "name") == ".AoLigar")
    assert cr.RECEPTOR_DO_AJUDANTE.endswith(receptor.get(android + "name"))
    acoes = {a.get(android + "name") for a in receptor.iter("action")}
    assert {cr.ACAO_DE_ARMAR, "android.intent.action.BOOT_COMPLETED",
            "android.intent.action.LOCKED_BOOT_COMPLETED"} <= acoes
    with open(os.path.join(raiz, "ajudante_celular", "src", "robo", "depuracao", "Depuracao.java"),
              encoding="utf-8") as fonte:
        assert f'CHAVE = "{cr.DEPURACAO_POR_WIFI}"' in fonte.read()


# --- O celular novo ou restaurado de fábrica (P386 1): o preparo a cada conexão ---

class CelularPorPreparar:
    """O adb do celular conectado, para o preparo (P386 1): as configurações, os apps, a bateria e o ajudante."""

    def __init__(self, configuracoes=None, instalados=("com.shopee.br", "com.tailscale.ipn"), excecao=(),
                 bloqueados=(), ajudante="com a permissão"):
        self.configuracoes = {"stay_on_while_plugged_in": "7", "adb_allowed_connection_time": "0", "adb_enabled": "1",
                              **(configuracoes or {})}
        self.instalados, self.excecao, self.bloqueados = set(instalados), set(excecao), set(bloqueados)
        self.ajudante, self.pedidos = ajudante, []

    def __call__(self, *partes, timeout=0):
        self.pedidos.append(partes)
        comando = partes[partes.index("shell") + 1:] if "shell" in partes else partes[1:]
        if comando[:3] == ("settings", "get", "global"):
            return 0, self.configuracoes.get(comando[3], "null")
        if comando[:3] == ("settings", "put", "global"):
            self.configuracoes[comando[3]] = comando[4]
            return 0, ""
        if comando[:2] == ("pm", "path"):
            return (0, f"package:/data/app/{comando[2]}/base.apk") if comando[2] in self.instalados else (1, "")
        if comando[:3] == ("dumpsys", "deviceidle", "whitelist"):
            return 0, "\n".join(["system-excidle,com.android.providers.downloads,10045",
                                 "system,com.google.android.gms,10146"]
                                + [f"user,{pacote},10300" for pacote in sorted(self.excecao)])
        if comando[:3] == ("cmd", "deviceidle", "whitelist"):
            self.excecao.add(comando[3].lstrip("+"))
            return 0, f"Added: {comando[3].lstrip('+')}"
        if comando[:3] == ("cmd", "appops", "get"):
            return 0, "RUN_ANY_IN_BACKGROUND: " + ("ignore" if comando[3] in self.bloqueados else "allow")
        if comando[:3] == ("cmd", "appops", "set"):
            self.bloqueados.discard(comando[3])
            return 0, ""
        if comando[:3] == ("dumpsys", "package", "robo.depuracao"):
            if self.ajudante == "não instalado":
                return 0, "Unable to find package: robo.depuracao"
            permissao = "true" if self.ajudante == "com a permissão" else "false"
            return 0, f"Package [robo.depuracao]\n  android.permission.WRITE_SECURE_SETTINGS: granted={permissao}"
        if comando[:2] == ("pm", "grant"):
            self.ajudante = "com a permissão"
            return 0, ""
        if comando[:2] == ("am", "broadcast"):
            return 0, "Broadcast completed: result=0"
        return 0, ""


def _preparar(cr, monkeypatch, de_verdade, celular, porta=None):
    cr._gravar(ip=IP, porta=porta or cr.PORTA_FIXA, pareado_em="2026-12-12 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: True)
    monkeypatch.setattr(cr.av, "_rodar", celular)
    return de_verdade["preparar"]()


def _estados(relatorio):
    return {item["item"]: item["estado"] for item in relatorio["itens"]}


def test_preparo_liga_o_que_falta_e_diz_o_que_ja_estava(cr, monkeypatch, de_verdade):
    celular = CelularPorPreparar(configuracoes={"stay_on_while_plugged_in": "0"}, excecao={"com.tailscale.ipn"},
                                 bloqueados={"com.shopee.br"})
    relatorio = _preparar(cr, monkeypatch, de_verdade, celular)
    assert _estados(relatorio) == {
        "Manter ativado": "agora", cr.OPCAO_DO_PRAZO: "ok", "Bateria sem restrição da Shopee": "agora",
        "Bateria sem restrição do Tailscale": "ok", "Porta fixa": "ok", "Depuração USB": "ok",
        "Ajudante da depuração": "ok"}
    assert not relatorio["ajudante_falta"]
    # Só pelo adb, sem tocar na tela: o Manter ativado com os 3 carregadores e a bateria da Shopee "Sem restrições".
    pedidos = [p[p.index("shell") + 1:] for p in celular.pedidos if "shell" in p]
    assert ("settings", "put", "global", "stay_on_while_plugged_in", "7") in pedidos
    assert ("cmd", "deviceidle", "whitelist", "+com.shopee.br") in pedidos
    assert ("cmd", "appops", "set", "com.shopee.br", "RUN_ANY_IN_BACKGROUND", "allow") in pedidos
    assert not any(p[0] == "input" for p in pedidos)
    assert cr.ler()["preparo"] == relatorio
    registro = consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", cr.PROCESSO_DO_PREPARO)
    assert registro == ("tudo pronto", "2 ligado(s) agora; faltando: nada")
    texto = cr.texto_do_preparo(relatorio)
    assert "✅ Manter ativado (liguei agora)" in texto and "✅ Bateria sem restrição do Tailscale\n" in texto
    assert "Tudo pronto" in texto and "⚠️" not in texto


def test_preparo_diz_o_que_fica_com_o_rafael(cr, monkeypatch, de_verdade, tmp_path):
    apk = tmp_path / "ajudante.apk"
    apk.write_bytes(b"apk")
    monkeypatch.setattr(cr, "ARQUIVO_DO_AJUDANTE", str(apk))
    celular = CelularPorPreparar(instalados=("com.shopee.br",), excecao={"com.shopee.br"}, ajudante="não instalado")
    relatorio = _preparar(cr, monkeypatch, de_verdade, celular)
    estados = _estados(relatorio)
    assert estados["Bateria sem restrição do Tailscale"] == "falta"
    assert estados["Ajudante da depuração"] == "falta" and relatorio["ajudante_falta"]
    # O Tailscale que falta não ganha a bateria: nada é pedido para ele.
    assert not any("com.tailscale.ipn" in p and "cmd" in p for p in celular.pedidos)
    texto = cr.texto_do_preparo(relatorio)
    assert "⚠️ Bateria sem restrição do Tailscale: o app Tailscale não está instalado" in texto
    assert "⚠️ Ajudante da depuração: não instalado; o servidor o instala pelo explorar" in texto
    assert "<b>Fica com você:</b>\n• instalar o Tailscale e entrar nele" in texto
    # O bot instala o ajudante que falta uma vez por dia (ajudante_por_instalar).
    agora = datetime(2026, 12, 12, 15, 0, tzinfo=cr.fuso_horario)
    assert cr.ajudante_por_instalar(agora)
    cr.anotar_a_tentativa_do_ajudante(agora)
    assert not cr.ajudante_por_instalar(agora + timedelta(hours=23))
    assert cr.ajudante_por_instalar(agora + timedelta(hours=24))


def test_preparo_da_a_permissao_ao_ajudante_instalado_sem_ela(cr, monkeypatch, de_verdade):
    celular = CelularPorPreparar(excecao={"com.shopee.br", "com.tailscale.ipn"}, ajudante="sem a permissão")
    relatorio = _preparar(cr, monkeypatch, de_verdade, celular)
    assert _estados(relatorio)["Ajudante da depuração"] == "agora"
    pedidos = [p[p.index("shell") + 1:] for p in celular.pedidos if "shell" in p]
    assert ("pm", "grant", cr.PACOTE_DO_AJUDANTE, cr.PERMISSAO_DO_AJUDANTE) in pedidos
    assert any(p[:2] == ("am", "broadcast") for p in pedidos)


def test_preparo_sem_a_porta_fixa_espera_a_proxima_conexao(cr, monkeypatch, de_verdade):
    celular = CelularPorPreparar(excecao={"com.shopee.br", "com.tailscale.ipn"})
    relatorio = _preparar(cr, monkeypatch, de_verdade, celular, porta=41235)
    porta = next(item for item in relatorio["itens"] if item["item"] == "Porta fixa")
    assert porta == {"item": "Porta fixa", "estado": "falta", "detalhe": "o servidor a abre na próxima conexão"}
    assert "Depuração USB" not in _estados(relatorio)
    # A porta fixa o servidor resolve sozinho: nada dela fica com o Rafael.
    assert "O que falta o servidor resolve sozinho" in cr.texto_do_preparo(relatorio)


def test_preparo_sem_o_celular_nao_faz_nada(cr, monkeypatch, de_verdade):
    monkeypatch.setattr(cr, "conectado", lambda: False)
    pedidos = []
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: pedidos.append(partes) or (0, ""))
    assert de_verdade["preparar"]() is None and pedidos == []


def test_aviso_do_preparo_so_quando_muda_de_dia_e_sem_repetir(cr):
    tudo_ok = {"itens": [{"item": "Manter ativado", "estado": "ok", "detalhe": ""}]}
    ligado = {"itens": [{"item": "Manter ativado", "estado": "agora", "detalhe": ""}]}
    falta = {"itens": [{"item": "Porta fixa", "estado": "falta", "detalhe": "o servidor a abre na próxima conexão"}]}
    mandados = []

    def mandar(texto):
        mandados.append(texto)
        return True

    dia = datetime(2026, 12, 12, 10, 0, tzinfo=cr.fuso_horario)
    assert not cr.avisar_o_preparo(tudo_ok, dia, mandar)                        # nada mudou: nada vai ao privado
    assert cr.avisar_o_preparo(ligado, dia, mandar) and "liguei agora" in mandados[-1]
    assert not cr.avisar_o_preparo(ligado, dia + timedelta(hours=1), mandar)    # o mesmo aviso, não de novo
    assert not cr.avisar_o_preparo(falta, dia.replace(hour=23), mandar)        # de noite, nada vai ao privado
    assert cr.avisar_o_preparo(falta, dia + timedelta(hours=2), mandar)        # outro aviso, de dia
    assert cr.avisar_o_preparo(ligado, dia + timedelta(hours=25), mandar)      # o mesmo, depois de 24 h
    assert len(mandados) == 3


def test_reconectar_sozinho_prepara_o_celular_na_volta(cr, monkeypatch):
    cr._gravar(ip=IP, porta=37000, pareado_em="2026-10-17 10:00:00")
    monkeypatch.setattr(cr, "conectado", lambda: False)
    monkeypatch.setattr(cr, "celulares_na_rede", lambda: [{"nome": "moto", "ip": IP, "online": True}])
    monkeypatch.setattr(cr, "portas_abertas", lambda ip: [37000])
    monkeypatch.setattr(cr, "conectar", lambda ip, porta: (True, "moto g(100)"))
    monkeypatch.setattr(cr.av, "_rodar", lambda *partes, timeout=0: (0, ""))
    preparos = []
    monkeypatch.setattr(cr, "preparar_depois_da_conexao", lambda avisar=True: preparos.append(avisar))
    assert cr.reconectar_sozinho() == (True, "moto g(100)")
    assert cr.reconectar_sozinho(avisar=False) == (True, "moto g(100)")
    assert cr.reconectar_sozinho(preparar=False) == (True, "moto g(100)")
    assert preparos == [True, False]


def test_preparo_que_falha_nao_derruba_a_conexao(cr, monkeypatch):
    def quebra(alvo=None):
        raise RuntimeError("adb sumiu")

    monkeypatch.setattr(cr, "preparar_o_celular", quebra)
    assert cr.preparar_depois_da_conexao() is None
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?",
                     cr.PROCESSO_DO_PREPARO) == ("não rodou", "RuntimeError")


def test_ajudante_instalado_pelo_explorar_marca_o_teste(cr):
    relatorio = {"itens": [{"item": cr.ITEM_DO_AJUDANTE, "estado": "ok", "detalhe": ""}]}
    cr._gravar(ajudante_teste={"resultado": "teste ok"})
    assert cr.marcar_o_ajudante_instalado(relatorio)["itens"][0]["estado"] == "agora"
    relatorio = {"itens": [{"item": cr.ITEM_DO_AJUDANTE, "estado": "ok", "detalhe": ""}]}
    cr._gravar(ajudante_teste={"resultado": "teste falhou"})
    item = cr.marcar_o_ajudante_instalado(relatorio)["itens"][0]
    assert item["estado"] == "falta" and "teste falhou" in item["detalhe"]


def test_painel_manda_o_preparo_na_conversa_e_instala_o_ajudante(bm, cr, monkeypatch, Msg):
    import asyncio
    sv = bm.painel_shopee_video
    falta = {"em": "2026-12-12 14:00:00", "ajudante_falta": True,
             "itens": [{"item": "Manter ativado", "estado": "agora", "detalhe": ""},
                       {"item": cr.ITEM_DO_AJUDANTE, "estado": "falta",
                        "detalhe": "não instalado; o servidor o instala pelo explorar"}]}
    pronto = {"em": "2026-12-12 14:03:00", "ajudante_falta": False,
              "itens": [{"item": "Manter ativado", "estado": "ok", "detalhe": ""},
                        {"item": cr.ITEM_DO_AJUDANTE, "estado": "ok", "detalhe": ""}]}
    preparos = iter([falta, pronto])
    monkeypatch.setattr(cr, "preparar_o_celular", lambda alvo=None: next(preparos))
    explorados = []

    async def explorar():
        explorados.append(True)
        cr._gravar(ajudante_teste={"resultado": "teste ok"})
        return True

    monkeypatch.setattr(sv, "_ajudante_pelo_explorar", explorar)
    msg = Msg("Reconectar Celular 🔄")

    async def tudo():
        await sv.preparo_no_painel(msg, "2026-12-12 13:59:00")
        await asyncio.gather(*list(sv._tarefas_do_preparo))

    rodar(tudo())
    assert explorados == [True]
    assert "✅ Manter ativado (liguei agora)" in msg.saidas[0] and "Instalando o ajudante agora" in msg.saidas[0]
    assert "✅ Ajudante da depuração: instalado e testado agora" in msg.saidas[1]
    assert cr.ler().get("ajudante_tentado_em")


def test_painel_usa_o_preparo_feito_na_reconexao(bm, cr, monkeypatch, Msg):
    sv = bm.painel_shopee_video
    feito = {"em": "2026-12-12 14:00:05", "ajudante_falta": False,
             "itens": [{"item": "Manter ativado", "estado": "ok", "detalhe": ""}]}
    cr._gravar(preparo=feito)
    chamado = []
    monkeypatch.setattr(cr, "preparar_o_celular", lambda alvo=None: chamado.append(True))
    msg = Msg("Reconectar Celular 🔄")
    rodar(sv.preparo_no_painel(msg, "2026-12-12 14:00:00"))
    assert chamado == [] and "Tudo pronto" in msg.saidas[0]


def test_bot_instala_o_ajudante_que_falta_so_no_horario_e_com_o_celular(bm, cr, monkeypatch):
    import asyncio
    sv = bm.painel_shopee_video
    cr._gravar(preparo={"ajudante_falta": True, "itens": []})
    monkeypatch.setattr(cr, "conectado", lambda: True)
    instalados = []

    async def instalar():
        instalados.append(True)
        return None

    monkeypatch.setattr(sv, "_instalar_o_ajudante_e_conferir", instalar)
    monkeypatch.setattr(sv.robo.ps, "no_horario_das_rodadas", lambda agora=None: False)
    assert not rodar(sv.instalar_o_ajudante_que_falta())
    monkeypatch.setattr(sv.robo.ps, "no_horario_das_rodadas", lambda agora=None: True)

    async def tudo():
        comecou = await sv.instalar_o_ajudante_que_falta()
        await asyncio.gather(*list(sv._tarefas_do_preparo))
        return comecou

    assert rodar(tudo()) and instalados == [True]


def test_passo_a_passo_so_com_as_3_partes(bm, cr, monkeypatch, Msg, Est):
    # P386 1: o Rafael faz só as 3 partes; o resto o servidor liga sozinho depois do pareamento.
    sv = _painel(bm, cr, monkeypatch, _rede(("moto-g100", "android", True, IP)))
    msg = Msg("Passo a Passo 📖")
    rodar(sv.passo_a_passo_handler(msg, Est()))
    texto = msg.saidas[0]
    assert "São 3 partes" in texto and "1️⃣" in texto and "3️⃣" in texto and "4️⃣" not in texto
    assert "eu faço o resto sozinho" in texto and "Parear por QR 📷" in texto
    assert "Configurações → Apps → Shopee → Bateria" not in texto              # a bateria o servidor liga


class _CelularDasVersoes:
    """O celular de mentira que responde o dumpsys package de cada app com a versão dele."""

    def __init__(self, versoes):
        self.versoes = versoes

    def shell(self, comando):
        versao = self.versoes.get(comando[-1])
        saida = f"Packages:\n  versionCode=1 minSdk=24\n  versionName={versao}\n" if versao else ""
        return type("Resposta", (), {"output": saida})()


def test_versoes_dos_apps_vao_ao_registro_so_na_primeira_leitura_e_quando_mudam(bm, cr):
    # Pedido do Rafael de 19/12/2026: aprender com cada passo no celular, também com o app que se atualizou.
    shopee, flow = cr.APPS_ACOMPANHADOS["Shopee"], cr.APPS_ACOMPANHADOS["Flow"]
    d = _CelularDasVersoes({shopee: "3.40.15", flow: "1.2.0"})
    assert cr.anotar_as_versoes_dos_apps(d) == {"Shopee": "3.40.15", "Flow": "1.2.0"}
    assert cr.anotar_as_versoes_dos_apps(d) == {}
    d.versoes[shopee] = "3.41.2"
    assert cr.anotar_as_versoes_dos_apps(d) == {"Shopee": "3.41.2"}
    with cr.db.conexao() as conexao:
        linhas = conexao.execute("SELECT resultado, detalhe FROM registro_processos WHERE processo = ? ORDER BY rowid",
                                 (cr.PROCESSO_DAS_VERSOES,)).fetchall()
    assert [tuple(linha) for linha in linhas] == [("versão lida", "Shopee: 3.40.15"), ("versão lida", "Flow: 1.2.0"),
                                                  ("atualizado", "Shopee: 3.40.15 para 3.41.2")]
    assert cr.db.ler_config(cr.CHAVE)["versoes_dos_apps"] == {"Shopee": "3.41.2", "Flow": "1.2.0"}


def test_versoes_dos_apps_sem_a_leitura_nao_gravam_nada(bm, cr):
    assert cr.anotar_as_versoes_dos_apps(_CelularDasVersoes({})) == {}
    assert cr.anotar_as_versoes_dos_apps(_CelularDasVersoes({cr.APPS_ACOMPANHADOS["Flow"]: "x; rm -rf"})) == {}
    assert "versoes_dos_apps" not in (cr.db.ler_config(cr.CHAVE, {}) or {})


def test_apps_acompanhados_sao_os_pacotes_da_shopee_e_do_flow(cr):
    import android_virtual
    import flow_shopee_video
    assert cr.APPS_ACOMPANHADOS == {"Shopee": android_virtual.PACOTE_SHOPEE, "Flow": flow_shopee_video.PACOTE}

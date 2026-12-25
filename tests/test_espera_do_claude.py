"""
A skill em todas as edições (P434 1): o vídeo do modo assistente e do grupo dos amigos espera a edição do Claude e vai
com a edição normal quando o Claude não pode editar a tempo (espera_do_claude e o tipo VIDEO_DA_FONTE do
edicao_claude).
"""
import os
from datetime import datetime, timedelta

import pytest

import db
import edicao_claude
import espera_do_claude as espera
from conftest import rodar
from fuso import fuso_horario

T0 = datetime(2026, 12, 21, 10, 0, tzinfo=fuso_horario)


@pytest.fixture
def caminho(bm, monkeypatch, tmp_path):
    """O banco com as tabelas, as pastas no tmp, a chamada do Claude sem a rede e a chave da chamada presente."""
    monkeypatch.setattr(edicao_claude, "PASTA", str(tmp_path / "para_o_claude"))
    monkeypatch.setattr(edicao_claude, "PASTA_DOS_EDITADOS", str(tmp_path / "editados"))
    monkeypatch.setattr(espera, "PASTA", str(tmp_path / "esperando"))
    chamadas = []
    monkeypatch.setattr(edicao_claude, "chamar_o_claude", lambda **kw: chamadas.append(kw) or True)
    monkeypatch.setattr(edicao_claude, "_chave_da_chamada", lambda: "x")
    return tmp_path


def _arquivo(caminho, nome, conteudo=b"video"):
    destino = os.path.join(str(caminho), nome)
    with open(destino, "wb") as arquivo:
        arquivo.write(conteudo)
    return destino


def _editado(ident, conteudo=b"corpo do Claude"):
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, f"{ident}.mp4"), "wb") as arquivo:
        arquivo.write(conteudo)


def test_o_video_da_fonte_espera_o_claude_so_enquanto_ele_pode_editar(caminho):
    bruto = _arquivo(caminho, "bruto.mp4")
    assert edicao_claude.guardar("fonte_a", edicao_claude.VIDEO_DA_FONTE, bruto, b"foto", agora=T0)
    # Sem o Claude abrir o pacote em 30 min, vai a edição normal.
    assert edicao_claude.vez("fonte_a", T0 + timedelta(minutes=29)) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("fonte_a", T0 + timedelta(minutes=31)) == edicao_claude.PASSOU_DO_PRAZO
    # Aberto aos 10 min, espera até 2 h depois de aberto.
    numero = "20261221-100500"
    dados = edicao_claude._ler_dados(edicao_claude._pasta("fonte_a"))
    edicao_claude._gravar_dados(edicao_claude._pasta("fonte_a"), dict(dados, exportacoes=[numero]))
    assert edicao_claude.comecar(numero, T0 + timedelta(minutes=10)) == 1
    assert edicao_claude.vez("fonte_a", T0 + timedelta(hours=1)) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("fonte_a", T0 + timedelta(hours=2, minutes=11)) == edicao_claude.PASSOU_DO_PRAZO
    # Com o editado, vai o do Claude.
    _editado("fonte_a")
    assert edicao_claude.vez("fonte_a", T0 + timedelta(hours=3)) == edicao_claude.EDITADO
    # O vídeo de IA do robô continua com as 24 h (P422 1).
    assert edicao_claude.guardar("ia_b", edicao_claude.VIDEO_DE_IA, bruto, agora=T0)
    assert edicao_claude.vez("ia_b", T0 + timedelta(hours=23)) == edicao_claude.ESPERANDO


def test_o_porque_do_claude_sem_o_editado_manda_a_edicao_normal(caminho):
    bruto = _arquivo(caminho, "bruto.mp4")
    assert edicao_claude.guardar("fonte_c", edicao_claude.VIDEO_DA_FONTE, bruto, agora=T0)
    dados = edicao_claude._ler_dados(edicao_claude._pasta("fonte_c"))
    edicao_claude._gravar_dados(edicao_claude._pasta("fonte_c"), dict(dados, nao_deu="vídeo sem o produto"))
    assert edicao_claude.vez("fonte_c", T0 + timedelta(minutes=1)) == edicao_claude.PASSOU_DO_PRAZO


def test_sem_a_chave_da_chamada_o_video_nao_espera(caminho, monkeypatch):
    assert espera.pode_esperar()
    monkeypatch.setattr(edicao_claude, "_chave_da_chamada", lambda: "")
    assert not espera.pode_esperar()
    monkeypatch.setattr(edicao_claude, "_chave_da_chamada", lambda: "x")
    monkeypatch.setattr(edicao_claude, "TODAS_AS_EDICOES", False)
    assert not espera.pode_esperar()


ENVIO = {"tipo": espera.DO_RAFAEL, "video_id": "viral:9", "passos": "passos", "registro": {"item": "11"},
         "refazer": {"textos": {"gancho": "Achei na Shopee"}, "musica": "musica_1", "escolhas": {}}}


def _esperando(caminho, dados=None):
    bruto, normal = _arquivo(caminho, "original.mp4"), _arquivo(caminho, "normal.mp4", b"edicao normal")
    assert espera.esperar(dict(ENVIO), bruto, normal, b"foto", {"nome": "Garrafa", "narracao": "", **(dados or {})}, agora=T0)
    return espera.ident_do("viral:9")


def _entregas(monkeypatch):
    import assistente_shopee_video as assistente
    entregues = []

    async def entregar(bot, admin_id, envio, arquivo, agora=None, aviso=""):
        with open(arquivo, "rb") as conteudo:
            entregues.append((envio["video_id"], conteudo.read()) + ((aviso,) if aviso else ()))

    monkeypatch.setattr(assistente, "entregar_o_envio", entregar)
    return entregues


def test_o_envio_vai_com_a_edicao_do_claude_por_baixo_da_capa_e_da_seta(caminho, monkeypatch):
    import edicao_video
    ident = _esperando(caminho)
    assert ident in espera.ler() and edicao_claude.guardado(ident)
    assert edicao_claude._ler_dados(edicao_claude._pasta(ident))["quem"] == espera.DO_RAFAEL
    entregues, refeitos = _entregas(monkeypatch), []

    def refazer(video, foto, destino, guardado, **kw):
        refeitos.append((open(video, "rb").read(), foto, guardado))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    # No prazo, sem o editado, nada sai.
    assert rodar(espera.tarefa(T0 + timedelta(minutes=5))) == {}
    assert entregues == []
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=20))) == {espera.COM_O_CLAUDE: 1}
    assert entregues == [("viral:9", b"com o Claude")]
    # A capa, a seta e a chamada da edição normal vão por cima do corpo do Claude, sem a música da edição normal.
    corpo, foto, guardado = refeitos[0]
    assert corpo == b"corpo do Claude" and foto == b"foto"
    assert guardado["da_skill"] is True and guardado["musica"] == "" and guardado["textos"]["gancho"]
    # Mandado, o envio sai do banco, do disco e do caminho do Claude.
    assert espera.ler() == {} and not os.path.exists(os.path.join(espera.PASTA, ident))
    assert not edicao_claude.guardado(ident) and not edicao_claude.editado(ident)


def test_o_claude_recebe_o_que_o_robo_poe_por_cima_e_pode_tirar_a_chamada(caminho, monkeypatch):
    # Pedido do Rafael (23/12/2026, 22h11): o Claude monta o vídeo como ele sai e o assiste antes de devolver; e a
    # caixa vermelha do robô não entra no vídeo em que a voz já faz a chamada.
    import edicao_video
    textos = {"gancho": "Achei na Shopee", "chamada": "Garante já a sua"}
    envio = dict(ENVIO, refazer={"textos": textos, "musica": "musica_1", "escolhas": {"moldura": False}})
    bruto, normal = _arquivo(caminho, "original.mp4"), _arquivo(caminho, "normal.mp4", b"edicao normal")
    assert espera.esperar(envio, bruto, normal, b"foto", {"nome": "Air fryer"}, agora=T0)
    ident = espera.ident_do("viral:9")
    pasta = edicao_claude._pasta(ident)
    assert edicao_claude._ler_dados(pasta)["por_cima"] == envio["refazer"]
    _entregas(monkeypatch)
    refeitos = []

    def refazer(video, foto, destino, guardado, **kw):
        refeitos.append(guardado["textos"])
        escolhas.append(guardado["escolhas"])
        sons.append(guardado.get("som_da_capa"))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    escolhas, sons = [], []
    _editado(ident)
    assert edicao_claude._anotar_o_aviso(ident, "opcoes", {edicao_claude.SEM_A_CHAMADA: True, "miniatura_em": 2.0,
                                                           edicao_claude.SOM_DA_CAPA: True})
    assert espera._com_o_claude(ident, espera.ler()[ident])
    assert edicao_claude._anotar_o_aviso(ident, "opcoes", {})
    assert espera._com_o_claude(ident, espera.ler()[ident])
    assert edicao_claude._anotar_o_aviso(ident, "opcoes", {edicao_claude.SEM_A_MINIATURA: True})
    assert espera._com_o_claude(ident, espera.ler()[ident])
    assert refeitos == [dict(textos, chamada=""), textos, textos] and sons == [True, None, None]
    assert escolhas == [{"moldura": False, "miniatura_em": 2.0}, {"moldura": False},
                        {"moldura": False, "miniatura": edicao_video.SEM_MINIATURA}]


def test_o_video_do_rafael_espera_10_min_e_vai_com_a_normal_e_a_do_claude_depois(caminho, monkeypatch):
    # P445 1 (21/12/2026): passou de 10 min sem a edição do Claude, a do robô vai na hora, com o aviso nos passos, e o
    # envio fica esperando só a 2ª versão, sem a reserva; com o editado, a do Claude vai depois, como a 2ª versão.
    import assistente_shopee_video as assistente
    import edicao_video
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)
    segundas = []

    async def segunda(bot, envio, arquivo, admin_id=None, nota=""):
        with open(arquivo, "rb") as conteudo:
            segundas.append((envio["video_id"], conteudo.read()))

    monkeypatch.setattr(assistente, "entregar_a_segunda_versao", segunda)

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=9))) == {} and entregues == []
    assert rodar(espera.tarefa(T0 + timedelta(minutes=10))) == {espera.COM_A_NORMAL_ANTES: 1}
    assert entregues == [("viral:9", b"edicao normal", assistente.AVISO_DA_SEGUNDA_VERSAO_DO_RAFAEL)]
    envio = espera.ler()[ident]
    assert envio[espera.SEGUNDA_VERSAO] is True and edicao_claude.guardado(ident)
    assert not os.path.exists(os.path.join(espera.PASTA, ident, espera.RESERVA))
    # A 1ª versão não vai de novo, e a do Claude vai quando chega.
    assert rodar(espera.tarefa(T0 + timedelta(minutes=12))) == {} and len(entregues) == 1
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=14))) == {espera.COM_A_SEGUNDA_VERSAO: 1}
    assert segundas == [("viral:9", b"com o Claude")] and espera.ler() == {} and not edicao_claude.guardado(ident)


def test_com_o_editado_antes_dos_10_min_vai_so_a_do_claude(caminho, monkeypatch):
    # O editado que chega no prazo vai sozinho, sem a 1ª versão do robô (P445 1).
    import edicao_video
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=8))) == {espera.COM_O_CLAUDE: 1}
    assert entregues == [("viral:9", b"com o Claude")] and espera.ler() == {}


def test_o_video_com_hora_marcada_chega_na_hora_com_a_edicao_do_claude(caminho, monkeypatch):
    # Mensagem do Rafael de 24/12/2026: preparado 1 hora antes, o vídeo automático chega no horário já com a edição do
    # Claude. O editado antes da hora espera por ela; sem o Claude abrir o pacote até a hora, vai a edição do robô.
    import edicao_video
    hora = T0 + espera.ADIANTO
    monkeypatch.setitem(ENVIO, "entregar_em", hora.isoformat())
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    _editado(ident)
    assert rodar(espera.tarefa(hora - timedelta(minutes=1))) == {} and entregues == []
    assert rodar(espera.tarefa(hora)) == {espera.COM_O_CLAUDE: 1}
    assert entregues == [("viral:9", b"com o Claude")] and espera.ler() == {}


def test_com_hora_marcada_o_claude_tem_ate_ela_para_abrir_o_pacote(caminho, monkeypatch):
    hora = T0 + espera.ADIANTO
    monkeypatch.setitem(ENVIO, "entregar_em", hora.isoformat())
    ident = _esperando(caminho, dados={"entregar_em": hora.isoformat()})
    entregues = _entregas(monkeypatch)
    # Os 30 min sem abrir o pacote não valem para ele: até a hora, o Claude ainda pode começar.
    assert edicao_claude.vez(ident, T0 + timedelta(minutes=45)) == edicao_claude.ESPERANDO
    assert rodar(espera.tarefa(T0 + timedelta(minutes=45))) == {}
    # Aberto aos 50 min, na hora ele ainda edita: a do robô vai 10 min depois dela, com o aviso (P445 1).
    numero = "20261221-105000"
    dados = edicao_claude._ler_dados(edicao_claude._pasta(ident))
    edicao_claude._gravar_dados(edicao_claude._pasta(ident), dict(dados, exportacoes=[numero]))
    assert edicao_claude.comecar(numero, T0 + timedelta(minutes=50)) == 1
    assert rodar(espera.tarefa(hora + timedelta(minutes=9))) == {} and entregues == []
    assert rodar(espera.tarefa(hora + timedelta(minutes=10))) == {espera.COM_A_NORMAL_ANTES: 1} and len(entregues) == 1


def test_sem_o_claude_abrir_o_pacote_a_edicao_do_robo_vai_na_hora_marcada(caminho, monkeypatch):
    hora = T0 + espera.ADIANTO
    monkeypatch.setitem(ENVIO, "entregar_em", hora.isoformat())
    _esperando(caminho, dados={"entregar_em": hora.isoformat()})
    entregues = _entregas(monkeypatch)
    assert rodar(espera.tarefa(hora - timedelta(minutes=1))) == {}
    assert rodar(espera.tarefa(hora)) == {espera.COM_A_NORMAL: 1} and entregues[0][1] == b"edicao normal"


def test_a_legenda_diz_o_estilo_so_com_a_edicao_do_servidor(caminho, monkeypatch):
    # 22/12/2026 (P449 1): a edição do servidor do vídeo do horário também sai num estilo sorteado, e a legenda o diz
    # quando é ela que vai (aos 10 min ou sem o Claude); a do Claude tem o estilo dela, e a legenda não diz o do servidor.
    import assistente_shopee_video as assistente
    import edicao_video
    legendas = []

    async def entregar(bot, admin_id, envio, arquivo, agora=None, aviso=""):
        legendas.append(assistente._no_estilo(envio.get("estilo")))

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(assistente, "entregar_o_envio", entregar)
    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    monkeypatch.setitem(ENVIO, "estilo", "zoeira")
    ident = _esperando(caminho)
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=8))) == {espera.COM_O_CLAUDE: 1} and legendas == [""]
    _esperando(caminho)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=10))) == {espera.COM_A_NORMAL_ANTES: 1}
    assert legendas[1:] == [", no estilo Zoeira 😂"]


def test_a_1a_versao_que_falha_tenta_de_novo_na_volta_seguinte(caminho, monkeypatch):
    import assistente_shopee_video as assistente
    ident = _esperando(caminho)
    tentativas = []

    async def falha(bot, admin_id, envio, arquivo, agora=None, aviso=""):
        tentativas.append(aviso)
        raise RuntimeError("telegram fora")

    monkeypatch.setattr(assistente, "entregar_o_envio", falha)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=11))) == {espera.NAO_SAIU: 1}
    envio = espera.ler()[ident]
    assert envio["falhas"] == 1 and not envio.get(espera.SEGUNDA_VERSAO)
    assert os.path.exists(os.path.join(espera.PASTA, ident, espera.RESERVA))
    assert rodar(espera.tarefa(T0 + timedelta(minutes=12))) == {espera.NAO_SAIU: 1} and len(tentativas) == 2


def test_sem_o_claude_a_tempo_vai_a_edicao_normal(caminho, monkeypatch):
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=31))) == {espera.COM_A_NORMAL: 1}
    assert entregues == [("viral:9", b"edicao normal")]
    assert espera.ler() == {} and not edicao_claude.guardado(ident)


def test_o_editado_que_nao_sai_com_a_capa_vai_com_a_edicao_normal(caminho, monkeypatch):
    import edicao_video
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)
    monkeypatch.setattr(edicao_video, "refazer_para_postar", lambda *a, **k: ("o vídeo não abriu", ""))
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=10))) == {espera.COM_A_NORMAL: 1}
    assert entregues == [("viral:9", b"edicao normal")]


def test_o_envio_que_falha_tenta_de_novo_e_desiste_na_terceira(caminho, monkeypatch):
    import assistente_shopee_video as assistente
    _esperando(caminho)

    async def falha(bot, admin_id, envio, arquivo, agora=None):
        raise RuntimeError("telegram fora")

    monkeypatch.setattr(assistente, "entregar_o_envio", falha)
    depois = T0 + timedelta(minutes=40)
    assert rodar(espera.tarefa(depois)) == {espera.NAO_SAIU: 1}
    assert list(espera.ler().values())[0]["falhas"] == 1
    rodar(espera.tarefa(depois))
    rodar(espera.tarefa(depois))
    assert espera.ler() == {}


def test_o_envio_esquecido_vai_com_a_edicao_normal_depois_de_6_h(caminho, monkeypatch):
    ident = _esperando(caminho)
    entregues = _entregas(monkeypatch)
    # O Claude abriu o pacote e não terminou; a espera do envio tem o limite dela.
    db.atualizar_config(espera.CHAVE, lambda valor: valor[ident].update(
        criado_em=(T0 - timedelta(hours=7)).isoformat()))
    monkeypatch.setattr(edicao_claude, "vez", lambda ident, agora=None: edicao_claude.ESPERANDO)
    assert rodar(espera.tarefa(T0)) == {espera.COM_A_NORMAL: 1}
    assert entregues == [("viral:9", b"edicao normal")]


# --- A 2ª versão do pedido do amigo (P438 1) ---

AMIGO = {"id": 7, "mencao": "@ana_teste", "grupo": -1001, "responder_a": 55}
SEGUNDA = {"tipo": espera.DO_AMIGO, "video_id": "viral:12", "amigo": dict(AMIGO), espera.SEGUNDA_VERSAO: True,
           "refazer": {"textos": {"gancho": "Achei na Shopee"}, "musica": "musica_1", "escolhas": {}}}


def _segunda_esperando(caminho):
    bruto, normal = _arquivo(caminho, "original.mp4"), _arquivo(caminho, "normal.mp4", b"edicao normal")
    assert espera.esperar(dict(SEGUNDA), bruto, normal, b"foto", {"nome": "Garrafa", "narracao": "nenhuma"}, agora=T0)
    return espera.ident_do("viral:12")


def _segundas(monkeypatch):
    import assistente_shopee_video as assistente
    entregues = []

    async def entregar(bot, envio, arquivo, admin_id=None, nota=""):
        with open(arquivo, "rb") as conteudo:
            entregues.append((envio["video_id"], conteudo.read()) + ((nota,) if nota else ()))

    async def nao_pode(*a, **k):
        raise AssertionError("a 2ª versão não vai pelo envio de sempre")

    monkeypatch.setattr(assistente, "entregar_a_segunda_versao", entregar)
    monkeypatch.setattr(assistente, "entregar_o_envio", nao_pode)
    return entregues


def test_a_2a_versao_do_amigo_nao_guarda_a_reserva_e_vai_com_o_editado_do_claude(caminho, monkeypatch):
    # Escolha do Rafael (21/12/2026, P438 1): o amigo já tem o vídeo com a edição do robô; a do Claude vai depois, como
    # a 2ª versão, em resposta ao mesmo pedido.
    import edicao_video
    ident = _segunda_esperando(caminho)
    assert not os.path.exists(os.path.join(espera.PASTA, ident, espera.RESERVA))
    assert edicao_claude._ler_dados(edicao_claude._pasta(ident))["quem"] == espera.DO_AMIGO
    entregues = _segundas(monkeypatch)

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=5))) == {}
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=20))) == {espera.COM_A_SEGUNDA_VERSAO: 1}
    assert entregues == [("viral:12", b"com o Claude")]
    assert espera.ler() == {} and not edicao_claude.guardado(ident)


@pytest.mark.parametrize("campo", ["aviso_do_claude", "nao_deu"])
def test_a_nota_do_claude_vai_com_o_video_ou_sozinha(caminho, monkeypatch, campo):
    # O avisos.json do pacote de volta: com o editado, a nota vai na legenda da 2ª versão; sem ele, numa mensagem só,
    # porque a pessoa já tem o vídeo e ainda pode postar o que o Claude viu de errado.
    import assistente_shopee_video as assistente
    import edicao_video
    ident, notas = _segunda_esperando(caminho), []
    entregues = _segundas(monkeypatch)

    def refazer(video, foto, destino, guardado, **kw):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"com o Claude")
        return "", "como"

    async def so_a_nota(bot, envio, nota, admin_id=None):
        notas.append((envio["video_id"], nota))

    monkeypatch.setattr(edicao_video, "refazer_para_postar", refazer)
    monkeypatch.setattr(assistente, "mandar_a_nota", so_a_nota)
    if campo == "aviso_do_claude":
        _editado(ident)
    assert edicao_claude._anotar_o_aviso(ident, campo, "o disco é outro")
    feito = rodar(espera.tarefa(T0 + timedelta(minutes=20)))
    if campo == "aviso_do_claude":
        assert feito == {espera.COM_A_SEGUNDA_VERSAO: 1} and not notas
        assert entregues == [("viral:12", b"com o Claude", "o disco é outro")]
    else:
        assert feito == {espera.SEM_A_SEGUNDA_VERSAO: 1} and entregues == []
        assert notas == [("viral:12", "o disco é outro")]
    assert espera.ler() == {} and not edicao_claude.guardado(ident)


def test_sem_o_claude_a_tempo_a_2a_versao_nao_vai(caminho, monkeypatch):
    # Sem o Claude a tempo, nada mais vai ao grupo: o amigo já tem o vídeo com a edição do robô.
    ident = _segunda_esperando(caminho)
    entregues = _segundas(monkeypatch)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=31))) == {espera.SEM_A_SEGUNDA_VERSAO: 1}
    assert entregues == [] and espera.ler() == {} and not edicao_claude.guardado(ident)


def test_a_2a_versao_que_nao_sai_com_a_capa_nao_vai(caminho, monkeypatch):
    import edicao_video
    ident = _segunda_esperando(caminho)
    entregues = _segundas(monkeypatch)
    monkeypatch.setattr(edicao_video, "refazer_para_postar", lambda *a, **k: ("o vídeo não abriu", ""))
    _editado(ident)
    assert rodar(espera.tarefa(T0 + timedelta(minutes=10))) == {espera.SEM_A_SEGUNDA_VERSAO: 1}
    assert entregues == [] and espera.ler() == {}


def test_desistir_tira_a_2a_versao_da_espera(caminho):
    ident = _segunda_esperando(caminho)
    espera.desistir("viral:12")
    assert espera.ler() == {} and not edicao_claude.guardado(ident)

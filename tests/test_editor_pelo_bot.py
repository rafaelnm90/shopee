"""
editor_pelo_bot: o vídeo solto no privado do Rafael (P428 1) e no grupo dos amigos (P429 3), editado pelo Claude e
devolvido em resposta ao vídeo.
"""
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

import edicao_claude
import editor_pelo_bot as ed
import videos
from conftest import rodar
from fuso import fuso_horario

AGORA = datetime(2026, 12, 20, 12, 30, tzinfo=fuso_horario)
DATA_DO_VIDEO = datetime(2026, 12, 20, 15, 29, 50, tzinfo=timezone.utc)
DIMENSOES, DURACAO = videos.dimensoes, videos.duracao


class Bot:
    """O bot de mentira: o download escreve o vídeo, e o que ele manda fica guardado."""

    def __init__(self):
        self.baixados, self.videos, self.mensagens = [], [], []

    async def download(self, arquivo, destination=None, timeout=30):
        self.baixados.append(arquivo)
        with open(destination, "wb") as saida:
            saida.write(b"video do rafael")

    async def send_video(self, chat_id, **kwargs):
        self.videos.append(dict(kwargs, chat_id=chat_id))
        return SimpleNamespace(message_id=900 + len(self.videos))

    async def send_message(self, chat_id, texto, **kwargs):
        self.mensagens.append((texto, dict(kwargs, chat_id=chat_id)))
        return SimpleNamespace(message_id=800 + len(self.mensagens))


class Mensagem:
    def __init__(self, video=None, documento=None, legenda="", texto="", resposta_a=None, message_id=10):
        self.video, self.document, self.caption, self.text = video, documento, legenda, texto
        self.date = DATA_DO_VIDEO
        self.message_id = message_id
        self.from_user = SimpleNamespace(id=ed.ADMIN_ID)
        self.reply_to_message = SimpleNamespace(message_id=resposta_a) if resposta_a else None
        self.respostas = []

    async def reply(self, texto, **kwargs):
        self.respostas.append((texto, kwargs))
        return SimpleNamespace(message_id=self.message_id + 1)


class Clique:
    def __init__(self, dados):
        self.data = dados
        self.respondido, self.editado, self.botoes_editados = [], [], []
        self.message = SimpleNamespace(edit_text=self._editar, edit_reply_markup=self._editar_os_botoes)

    async def _editar(self, texto, **kwargs):
        self.editado.append(texto)
        self.botoes_editados.append(kwargs.get("reply_markup"))

    async def _editar_os_botoes(self, reply_markup=None, **kwargs):
        self.botoes_editados.append(reply_markup)

    async def answer(self, texto=None, **kwargs):
        self.respondido.append(texto)


def _video(tamanho=5 * 1024 * 1024, duracao=40):
    return SimpleNamespace(file_id="ARQ", file_unique_id="UNI", file_size=tamanho, duration=duracao, width=1080,
                           height=1920)


@pytest.fixture
def bot(monkeypatch):
    falso = Bot()
    monkeypatch.setattr(ed, "bot_instance", falso)
    monkeypatch.setattr(ed, "ADMIN_ID", 77)
    # Sem a chamada de verdade ao GitHub e com espaço no disco.
    monkeypatch.setattr(edicao_claude, "chamar_o_claude", lambda *a, **k: True)
    monkeypatch.setattr(ed, "tem_espaco", lambda tamanho: True)
    # A memória de quando a conta leu as conversas é do processo: cada teste começa sem ela.
    monkeypatch.setattr(ed, "_CONVERSAS_LIDAS", {})
    return falso


@pytest.fixture
def fonte_de_mentira(monkeypatch):
    """A preparação sem o ffmpeg: a fonte é o vídeo baixado, copiado."""
    async def preparar(bruto, destino):
        shutil.copyfile(bruto, destino)
        return ""
    monkeypatch.setattr(ed, "preparar_a_fonte", preparar)


def _pedir(legenda="corta as pausas e põe legenda", **video):
    mensagem = Mensagem(video=_video(**video), legenda=legenda)
    rodar(ed.receber_o_video(mensagem))
    return mensagem, ed.ler_pedidos()[-1]


def test_o_video_solto_pergunta_com_editar_e_nao(bot):
    mensagem, pedido = _pedir()
    assert pedido["estado"] == ed.PERGUNTADO and pedido["mensagem"] == 10 and pedido["arquivo"] == "ARQ"
    assert pedido["pedido"] == "corta as pausas e põe legenda" and pedido["pergunta"] == 11
    texto, kwargs = mensagem.respostas[0]
    assert "Editar este vídeo com o Claude?" in texto and "corta as pausas" in texto
    botoes = kwargs["reply_markup"].inline_keyboard[0]
    assert [botao.callback_data for botao in botoes] == [f"editor:sim:{pedido['id']}", f"editor:nao:{pedido['id']}"]


def test_sem_legenda_o_claude_edita_do_jeito_da_skill(bot):
    mensagem, pedido = _pedir(legenda="")
    assert pedido["pedido"] == "" and "do jeito da skill" in mensagem.respostas[0][0]


def test_o_video_de_mais_de_10_min_nao_vai(bot):
    mensagem = Mensagem(video=_video(duracao=601))
    rodar(ed.receber_o_video(mensagem))
    assert ed.ler_pedidos() == [] and "até 10 min" in mensagem.respostas[0][0]


def test_o_arquivo_de_video_vale_e_o_de_outro_tipo_nao(bot):
    pdf = SimpleNamespace(file_id="P", file_unique_id="U", file_size=10, mime_type="application/pdf")
    rodar(ed.receber_o_video(Mensagem(documento=pdf)))
    assert ed.ler_pedidos() == []
    mov = SimpleNamespace(file_id="M", file_unique_id="U2", file_size=10, mime_type="video/quicktime")
    rodar(ed.receber_o_video(Mensagem(documento=mov)))
    assert ed.ler_pedidos()[0]["arquivo"] == "M"


def test_o_editar_baixa_pelo_bot_o_video_de_ate_20_mb(bot):
    _mensagem, pedido = _pedir()
    clique = Clique(f"editor:sim:{pedido['id']}")
    rodar(ed.tocar_no_botao(clique))
    atual = ed.pedido(pedido["id"])
    assert atual["estado"] == ed.BAIXADO and bot.baixados == ["ARQ"]
    assert open(atual["bruto"], "rb").read() == b"video do rafael"
    assert clique.respondido == ["Pedido anotado ✂️"] and "Combinado" in clique.editado[0]


def test_o_video_grande_fica_para_a_conta_do_rafael(bot):
    _mensagem, pedido = _pedir(tamanho=30 * 1024 * 1024)
    rodar(ed.tocar_no_botao(Clique(f"editor:sim:{pedido['id']}")))
    assert ed.pedido(pedido["id"])["estado"] == ed.BAIXAR and bot.baixados == []


def test_o_nao_e_o_segundo_toque(bot):
    _mensagem, pedido = _pedir()
    rodar(ed.tocar_no_botao(Clique(f"editor:nao:{pedido['id']}")))
    assert ed.pedido(pedido["id"])["estado"] == ed.RECUSADO
    clique = Clique(f"editor:sim:{pedido['id']}")
    rodar(ed.tocar_no_botao(clique))
    assert clique.respondido == ["Este vídeo já foi respondido."] and bot.baixados == []


def test_sem_espaco_no_disco_nada_baixa(bot, monkeypatch):
    monkeypatch.setattr(ed, "tem_espaco", lambda tamanho: False)
    _mensagem, pedido = _pedir()
    clique = Clique(f"editor:sim:{pedido['id']}")
    rodar(ed.tocar_no_botao(clique))
    atual = ed.pedido(pedido["id"])
    assert atual["estado"] == ed.FALHOU and atual["motivo"] == ed.SEM_ESPACO and bot.baixados == []


def _entregue(bot):
    """Um pedido do começo ao fim: a pergunta, o Editar, a fonte, o caminho do Claude e o editado de volta."""
    _mensagem, pedido = _pedir()
    rodar(ed.tocar_no_botao(Clique(f"editor:sim:{pedido['id']}")))
    assert rodar(ed.tarefa()) == {ed.ESPERANDO: 1}
    editado = os.path.join(edicao_claude.PASTA_DOS_EDITADOS, f"{pedido['id']}.mp4")
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(editado, "wb") as saida:
        saida.write(b"editado pelo claude")
    assert rodar(ed.tarefa()) == {ed.ENTREGUE: 1}
    return ed.pedido(pedido["id"])


def test_a_tarefa_prepara_guarda_para_o_claude_e_entrega_em_resposta_ao_video(bot, fonte_de_mentira):
    _mensagem, pedido = _pedir()
    rodar(ed.tocar_no_botao(Clique(f"editor:sim:{pedido['id']}")))
    assert rodar(ed.tarefa()) == {ed.ESPERANDO: 1}
    atual = ed.pedido(pedido["id"])
    assert atual["estado"] == ed.ESPERANDO and not os.path.exists(ed._caminho_do_bruto(pedido["id"]))
    with open(os.path.join(edicao_claude.PASTA, pedido["id"], "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert dados["tipo"] == edicao_claude.VIDEO_DO_RAFAEL and dados["pedido"] == "corta as pausas e põe legenda"
    assert dados["ajuste"] is False and edicao_claude.esperando() == [pedido["id"]]
    # O Claude ainda não devolveu: nada vai ao Rafael.
    assert rodar(ed.tarefa()) == {} and bot.videos == []
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, f"{pedido['id']}.mp4"), "wb") as saida:
        saida.write(b"editado pelo claude")
    assert rodar(ed.tarefa()) == {ed.ENTREGUE: 1}
    entregue = ed.pedido(pedido["id"])
    envio = bot.videos[0]
    assert envio["reply_parameters"].message_id == 10 and "Editado pelo Claude" in envio["caption"]
    assert "responda a este vídeo" in envio["caption"] and entregue["editado_msg"] == 901
    # O caminho do Claude é largado, e a fonte fica para o ajuste.
    assert not os.path.exists(os.path.join(edicao_claude.PASTA, pedido["id"])) and os.path.isfile(entregue["fonte"])


def test_a_resposta_ao_editado_e_um_ajuste_que_volta_ao_claude(bot, fonte_de_mentira):
    pai = _entregue(bot)
    assert ed.responde_a_um_editado(Mensagem(texto="x", resposta_a=pai["editado_msg"]))
    assert not ed.responde_a_um_editado(Mensagem(texto="x", resposta_a=12345))
    assert not ed.responde_a_um_editado(Mensagem(texto="x"))
    ajuste = Mensagem(texto="deixa a legenda maior", resposta_a=pai["editado_msg"], message_id=50)
    rodar(ed.receber_o_ajuste(ajuste))
    novo = ed.ler_pedidos()[-1]
    assert novo["estado"] == ed.PREPARADO and novo["de"] == pai["id"] and novo["fonte"] == pai["fonte"]
    assert novo["anteriores"] == ["corta as pausas e põe legenda"] and novo["mensagem"] == 50
    assert "Ajuste anotado" in ajuste.respostas[0][0]
    rodar(ed.tarefa())
    with open(os.path.join(edicao_claude.PASTA, novo["id"], "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert dados["pedido"] == "deixa a legenda maior" and dados["ajuste"] is True
    assert dados["pedidos_anteriores"] == ["corta as pausas e põe legenda"]


def test_o_ajuste_sem_a_fonte_pede_o_video_de_novo(bot, fonte_de_mentira):
    pai = _entregue(bot)
    os.remove(pai["fonte"])
    ajuste = Mensagem(texto="mais curto", resposta_a=pai["editado_msg"])
    rodar(ed.receber_o_ajuste(ajuste))
    assert "Mande o vídeo de novo" in ajuste.respostas[0][0] and len(ed.ler_pedidos()) == 1


class Conta:
    """A conta do Rafael de mentira (o Telethon): as mensagens da conversa com o bot, da mais nova para a mais velha."""

    def __init__(self, mensagens):
        self.mensagens, self.baixadas = mensagens, []

    async def get_input_entity(self, numero):
        return f"conversa {numero}"

    async def iter_messages(self, conversa, limit=None):
        for mensagem in self.mensagens[:limit]:
            yield mensagem

    async def download_media(self, mensagem, file=None):
        self.baixadas.append(mensagem)
        with open(file, "wb") as saida:
            saida.write(b"video grande")


def _da_conta(tamanho, segundos=0, out=True):
    return SimpleNamespace(out=out, file=SimpleNamespace(size=tamanho), date=DATA_DO_VIDEO + timedelta(seconds=segundos))


def test_a_conta_acha_o_video_grande_pelo_tamanho_e_pela_hora(bot, monkeypatch):
    import conta_reserva
    monkeypatch.setattr(conta_reserva, "id_do_bot", lambda: 123)
    tamanho = 30 * 1024 * 1024
    _mensagem, pedido = _pedir(tamanho=tamanho)
    rodar(ed.tocar_no_botao(Clique(f"editor:sim:{pedido['id']}")))
    certa = _da_conta(tamanho, segundos=3)
    conta = Conta([_da_conta(tamanho, out=False), _da_conta(tamanho + 1), _da_conta(tamanho, segundos=60), certa])
    assert rodar(ed.baixar_pela_conta(conta)) == 1
    atual = ed.pedido(pedido["id"])
    assert conta.baixadas == [certa] and atual["estado"] == ed.BAIXADO
    assert open(atual["bruto"], "rb").read() == b"video grande"


def test_sem_achar_em_uma_hora_falha_e_avisa_o_rafael(bot, monkeypatch):
    import conta_reserva
    monkeypatch.setattr(conta_reserva, "id_do_bot", lambda: 123)
    _mensagem, pedido = _pedir(tamanho=30 * 1024 * 1024)
    rodar(ed.tocar_no_botao(Clique(f"editor:sim:{pedido['id']}")))
    assert rodar(ed.baixar_pela_conta(Conta([]))) == 0
    assert rodar(ed.tarefa()) == {} and ed.pedido(pedido["id"])["estado"] == ed.BAIXAR
    depois = datetime.now(fuso_horario) + ed.PRAZO_DA_CONTA + timedelta(minutes=1)
    assert rodar(ed.tarefa(depois)) == {ed.FALHOU: 1}
    texto, kwargs = bot.mensagens[0]
    assert ed.NAO_ACHOU_NA_CONTA in texto and kwargs["reply_parameters"].message_id == 10


def test_a_pergunta_sem_toque_sai_em_um_dia(bot):
    _mensagem, pedido = _pedir()
    depois = datetime.now(fuso_horario) + ed.PRAZO_DA_PERGUNTA + timedelta(minutes=1)
    assert rodar(ed.tarefa(depois)) == {ed.RECUSADO: 1} and bot.mensagens == []


def _velho(caminho, dias):
    quando = (datetime.now(fuso_horario) - timedelta(days=dias)).timestamp()
    os.utime(caminho, (quando, quando))


def test_a_faxina_tira_o_entregue_velho_e_deixa_a_fonte_do_novo(bot, fonte_de_mentira):
    entregue = _entregue(bot)
    _velho(entregue["fonte"], 1)
    sobra = os.path.join(ed.PASTA, "sobra.bruto")
    pela_metade = os.path.join(ed.PASTA, "outro.bruto.parcial")
    for caminho in (sobra, pela_metade):
        with open(caminho, "wb") as saida:
            saida.write(b"x")
    _velho(sobra, 1)
    # A sobra velha sai; o pela metade de agora fica (a conta pode estar baixando); a fonte do entregue novo fica.
    assert ed.faxina() == 1
    assert os.path.isfile(entregue["fonte"]) and os.path.isfile(pela_metade) and not os.path.exists(sobra)
    # Uma semana depois da entrega, o pedido e a fonte saem.
    depois = datetime.now(fuso_horario) + timedelta(days=ed.DIAS_DO_AJUSTE, minutes=1)
    assert ed.faxina(depois) == 2 and ed.ler_pedidos() == [] and not os.path.exists(entregue["fonte"])


def test_o_roteador_fica_por_ultimo_no_bot_mestre():
    # O vídeo que um fluxo espera (o Criar Postagem, a nota fiscal) fica com ele: o editor vem depois de todos.
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(raiz, "bot_mestre.py"), encoding="utf-8") as arquivo:
        linhas = [linha.strip() for linha in arquivo if linha.strip().startswith("dp.include_router(")]
    assert linhas[-1] == "dp.include_router(editor_pelo_bot.roteador())"
    roteador = ed.roteador()
    assert len(roteador.message.handlers) == 2 and len(roteador.callback_query.handlers) == 1


def test_a_fonte_de_verdade_no_ffmpeg(tmp_path, monkeypatch):
    # Com o ffmpeg na máquina (o servidor tem; o CI não): o vídeo deitado de 2560 vira um de 1920, com o som.
    if not shutil.which("ffmpeg"):
        return
    monkeypatch.setattr(videos, "dimensoes", DIMENSOES)
    monkeypatch.setattr(videos, "duracao", DURACAO)
    bruto, fonte = str(tmp_path / "bruto.mov"), str(tmp_path / "fonte.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=2560x1440:rate=10:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-shortest", "-pix_fmt", "yuv420p", bruto],
                   check=True)
    assert rodar(ed.preparar_a_fonte(bruto, fonte)) == ""
    assert rodar(videos.dimensoes(fonte, timeout=30)) == (1920, 1080) and 1.5 < videos.duracao(fonte) < 2.5
    assert rodar(ed.preparar_a_fonte(str(tmp_path / "nao_existe.mp4"), fonte)) == ed.NAO_ABRE


# --- O grupo dos amigos (P429 3) ---

GRUPO = -1005550001


def _guardar_o_grupo(config):
    """A chave do grupo dos amigos no banco do teste (a tabela nasce com o bot_mestre, que o teste não liga)."""
    import db
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    assert db.salvar_config("grupo_dos_amigos", config)


@pytest.fixture
def grupo(bot, monkeypatch):
    """O grupo dos amigos ligado, com um amigo liberado (o 7), com a edição por ali ligada, como antes de 27/12/2026."""
    monkeypatch.setattr(ed, "EDITA_NO_GRUPO", True)
    _guardar_o_grupo({"grupo": GRUPO, "ligado": True, "liberados": {"7": {"nome": "Ana"}}})
    return GRUPO


def _no_grupo(mensagem, quem=7, nome="Ana", chat=GRUPO):
    mensagem.chat = SimpleNamespace(id=chat, type="supergroup")
    mensagem.from_user = SimpleNamespace(id=quem, first_name=nome, username=None)
    return mensagem


def _clique(dados, quem, chat=GRUPO):
    clique = Clique(dados)
    clique.from_user = SimpleNamespace(id=quem)
    clique.message.chat = SimpleNamespace(id=chat, type="supergroup")
    return clique


def _pedir_no_grupo(quem=7, legenda="corta o começo", **video):
    mensagem = _no_grupo(Mensagem(video=_video(**video), legenda=legenda), quem=quem)
    rodar(ed.receber_o_video(mensagem))
    return mensagem, (ed.ler_pedidos() or [None])[-1]


def test_no_grupo_o_video_do_amigo_liberado_ganha_a_pergunta_com_a_mencao(grupo, monkeypatch):
    monkeypatch.setattr(edicao_claude, "PACK_COMPRADO", False)
    mensagem, pedido = _pedir_no_grupo()
    assert pedido["chat"] == GRUPO and pedido["autor"] == 7 and pedido["no_grupo"] is True
    assert pedido["quem"] == ed.AMIGO and pedido["id"].startswith("amigo_")
    assert pedido["mencao"] == "<a href='tg://user?id=7'>Ana</a>"
    texto, kwargs = mensagem.respostas[0]
    assert texto.startswith("✂️ <a href='tg://user?id=7'>Ana</a>, <b>editar este vídeo com o Claude? Escolha como:</b>")
    assert "Só quem mandou o vídeo toca nos botões" in texto and kwargs["parse_mode"] == "HTML"
    # P440 1 (21/12/2026): no grupo, o painel de escolhas no lugar do Editar ✂️, e o Não embaixo; sem os memes do
    # pacote liberados, o Pack de memes não aparece (P436 3).
    assert "Normal 🎬: a edição de antes, sem zoeira." in texto and "Pack" not in texto
    # No vídeo que a pessoa manda, o painel completo, uma escolha por linha, com cada item explicado (pedido do Rafael
    # de 21/12/2026, 15:35).
    assert "🎙️ <b>Voz do vídeo</b>: manter ou tirar a voz de quem fala no vídeo." in texto
    linhas = kwargs["reply_markup"].inline_keyboard
    assert [[b.text for b in linha] for linha in linhas] == [
        ["💬 Legenda: Sim ✅"], ["🗣️ Narração de IA: Não ❌"], ["🎵 Música de fundo: Sim ✅"],
        ["🎙️ Voz do vídeo: Manter ✅"], ["🔄 Áudio novo: música + narração"], ["Normal 🎬", "Zoeira 😂", "Dinâmico 🎥"],
        ["✅ Aleatório 🎲"], ["✂️ Editar assim"], ["Não"]]
    assert linhas[5][1].callback_data == f"editor:op-tom-zoeira:{pedido['id']}"
    assert all(len(b.callback_data.encode()) <= 64 for linha in linhas for b in linha)
    assert pedido["escolhas"] == {"legenda": True, "narracao": False, "musica": True, "fala": True, "tom": "aleatorio"}


def test_no_grupo_as_escolhas_do_painel_vao_ao_claude_e_valem_no_ajuste(bot, grupo, fonte_de_mentira, monkeypatch):
    # P440 1: as escolhas mudam só os botões; o Editar assim ✂️ é o Editar com o tom e as escolhas, que vão no pacote
    # do Claude, na legenda do editado e no ajuste. Com a conta na faixa da suspensão, os memes do pack não podem (P435 1).
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: False)
    mensagem, pedido = _pedir_no_grupo()
    for acao in ("tom-zoeira", "legenda", "novo"):
        clique = _clique(f"editor:op-{acao}:{pedido['id']}", quem=7)
        rodar(ed.tocar_no_botao(clique))
        assert ed.pedido(pedido["id"])["estado"] == ed.PERGUNTADO and clique.editado == []
    assert [[b.text for b in linha] for linha in clique.botoes_editados[0].inline_keyboard][:6] == [
        ["💬 Legenda: Não ❌"], ["🗣️ Narração de IA: Sim ✅"], ["🎵 Música de fundo: Sim ✅"], ["🔇 Voz do vídeo: Tirar"],
        ["✅ 🔄 Áudio novo: música + narração"], ["Normal 🎬", "✅ Zoeira 😂", "Dinâmico 🎥"]]
    clique = _clique(f"editor:op-ok:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(clique))
    assert ed.pedido(pedido["id"])["tom"] == "zoeira" and "Tom escolhido: Zoeira 😂." in clique.editado[0]
    assert "Legenda: não · Narração: sim · Música: sim · Voz do vídeo: tirar." in clique.editado[0]
    assert rodar(ed.tarefa()) == {ed.ESPERANDO: 1}
    with open(os.path.join(edicao_claude.PASTA, pedido["id"], "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert dados["tom"] == "zoeira" and dados["pack_pode"] is False
    assert dados["escolhas"] == {"legenda": False, "narracao": True, "musica": True, "fala_original": "cortar"}
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, f"{pedido['id']}.mp4"), "wb") as saida:
        saida.write(b"editado pelo claude")
    assert rodar(ed.tarefa()) == {ed.ENTREGUE: 1}
    assert "Tom: Zoeira 😂" in bot.videos[0]["caption"] and "Voz do vídeo: tirar" in bot.videos[0]["caption"]
    entregue = ed.pedido(pedido["id"])
    rodar(ed.receber_no_grupo(_no_grupo(Mensagem(texto="mais curto", resposta_a=entregue["editado_msg"],
                                                 message_id=61))))
    ajuste = ed.ler_pedidos()[-1]
    assert ajuste["tom"] == "zoeira" and ajuste["escolhas"]["fala"] is False


def test_no_grupo_os_botoes_de_tom_de_antes_seguem_valendo(bot, grupo, fonte_de_mentira):
    # A pergunta com os tons, mandada antes do painel (P440 1): o toque num tom segue sendo o Editar naquele tom.
    mensagem, pedido = _pedir_no_grupo()
    clique = _clique(f"editor:tom-zoeira:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(clique))
    assert ed.pedido(pedido["id"])["tom"] == "zoeira" and "Tom escolhido: Zoeira 😂." in clique.editado[0]


def test_no_grupo_o_pack_so_aparece_liberado_e_o_tom_errado_nao_vale(grupo, monkeypatch):
    # P436 3: com os memes liberados, o Pack entre os estilos do painel; o Pack de um painel de quando eles estavam
    # liberados, tocado depois que pararam, não manda o vídeo ao Claude, e o painel volta com os estilos de agora.
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: True)
    mensagem, pedido = _pedir_no_grupo()
    linhas = mensagem.respostas[0][1]["reply_markup"].inline_keyboard
    assert [[b.text for b in linha] for linha in linhas][5:7] == [["Normal 🎬", "Zoeira 😂", "Dinâmico 🎥"],
                                                                  ["Pack de memes 🎭", "✅ Aleatório 🎲"]]
    errado = _clique(f"editor:op-tom-outro:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(errado))
    assert ed.pedido(pedido["id"])["estado"] == ed.PERGUNTADO and errado.editado == []
    rodar(ed.tocar_no_botao(_clique(f"editor:op-tom-pack:{pedido['id']}", quem=7)))
    assert ed.pedido(pedido["id"])["escolhas"]["tom"] == "pack"
    monkeypatch.setattr(edicao_claude, "pack_pode", lambda agora=None: False)
    velho = _clique(f"editor:op-ok:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(velho))
    atual = ed.pedido(pedido["id"])
    assert atual["estado"] == ed.PERGUNTADO and "tom" not in atual and atual["escolhas"]["tom"] == "aleatorio"
    assert velho.respondido == ["O pack de memes não está liberado agora. Escolha outro tom."]
    assert "Pack" not in velho.editado[0] and "corta o começo" in velho.editado[0]
    assert [[b.text for b in linha] for linha in velho.botoes_editados[0].inline_keyboard][5:7] == [
        ["Normal 🎬", "Zoeira 😂", "Dinâmico 🎥"], ["✅ Aleatório 🎲"]]
    # O mesmo painel segue valendo: o Dinâmico 🎥 (P437 1) e o Editar assim.
    rodar(ed.tocar_no_botao(_clique(f"editor:op-tom-dinamico:{pedido['id']}", quem=7)))
    clique = _clique(f"editor:op-ok:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(clique))
    assert ed.pedido(pedido["id"])["tom"] == "dinamico" and "Tom escolhido: Dinâmico 🎥." in clique.editado[0]


def test_no_grupo_so_o_rafael_e_os_liberados_com_o_grupo_ligado(grupo):
    # Quem não foi liberado: o vídeo fica como está, sem pergunta.
    mensagem, pedido = _pedir_no_grupo(quem=8)
    assert pedido is None and mensagem.respostas == []
    # O Rafael sempre pode.
    _mensagem, pedido = _pedir_no_grupo(quem=77)
    assert pedido["quem"] == ed.RAFAEL and pedido["id"].startswith("rafael_") and pedido["no_grupo"] is True
    # Outro grupo, ou o grupo desligado no painel: nada.
    outro = _no_grupo(Mensagem(video=_video()), chat=-1009999)
    rodar(ed.receber_o_video(outro))
    _guardar_o_grupo({"grupo": GRUPO, "ligado": False, "liberados": {"7": {"nome": "Ana"}}})
    desligado = _no_grupo(Mensagem(video=_video()))
    rodar(ed.receber_o_video(desligado))
    assert len(ed.ler_pedidos()) == 1 and outro.respostas == [] and desligado.respostas == []


def test_no_grupo_so_o_dono_do_video_toca_nos_botoes(grupo):
    _mensagem, pedido = _pedir_no_grupo()
    de_outro = _clique(f"editor:sim:{pedido['id']}", quem=8)
    rodar(ed.tocar_no_botao(de_outro))
    assert de_outro.respondido == ["Só quem mandou o vídeo pode responder."]
    assert ed.pedido(pedido["id"])["estado"] == ed.PERGUNTADO
    do_dono = _clique(f"editor:nao:{pedido['id']}", quem=7)
    rodar(ed.tocar_no_botao(do_dono))
    assert ed.pedido(pedido["id"])["estado"] == ed.RECUSADO
    assert do_dono.editado == ["<a href='tg://user?id=7'>Ana</a>\nOk: este vídeo fica sem a edição do Claude."]


def test_no_grupo_o_editado_volta_no_grupo_e_so_o_dono_pede_o_ajuste(bot, grupo, fonte_de_mentira):
    mensagem, pedido = _pedir_no_grupo()
    rodar(ed.tocar_no_botao(_clique(f"editor:sim:{pedido['id']}", quem=7)))
    assert rodar(ed.tarefa()) == {ed.ESPERANDO: 1}
    with open(os.path.join(edicao_claude.PASTA, pedido["id"], "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    # O Claude sabe que é de um amigo e que volta no grupo, nunca o nome.
    assert dados["quem"] == ed.AMIGO and dados["no_grupo"] is True and "Ana" not in json.dumps(dados)
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, f"{pedido['id']}.mp4"), "wb") as saida:
        saida.write(b"editado pelo claude")
    assert rodar(ed.tarefa()) == {ed.ENTREGUE: 1}
    envio = bot.videos[0]
    assert envio["chat_id"] == GRUPO and envio["reply_parameters"].message_id == mensagem.message_id
    assert "Editado pelo Claude</b> para <a href='tg://user?id=7'>Ana</a>" in envio["caption"]
    assert "quem mandou o vídeo responde" in envio["caption"]
    entregue = ed.pedido(pedido["id"])
    # O número da mensagem só vale na conversa dela: o mesmo número no privado não é este editado.
    assert ed.responde_a_um_editado(_no_grupo(Mensagem(texto="x", resposta_a=entregue["editado_msg"]), quem=8))
    assert not ed.responde_a_um_editado(Mensagem(texto="x", resposta_a=entregue["editado_msg"]))
    # A resposta de outra pessoa ao editado não é ajuste; a do dono é.
    de_outro = _no_grupo(Mensagem(texto="mais curto", resposta_a=entregue["editado_msg"], message_id=60), quem=8)
    rodar(ed.receber_no_grupo(de_outro))
    assert len(ed.ler_pedidos()) == 1 and de_outro.respostas == []
    do_dono = _no_grupo(Mensagem(texto="mais curto", resposta_a=entregue["editado_msg"], message_id=61))
    rodar(ed.receber_no_grupo(do_dono))
    novo = ed.ler_pedidos()[-1]
    assert novo["de"] == pedido["id"] and novo["chat"] == GRUPO and novo["autor"] == 7 and novo["no_grupo"] is True
    assert novo["quem"] == ed.AMIGO and novo["mensagem"] == 61
    assert do_dono.respostas[0][0].startswith("<a href='tg://user?id=7'>Ana</a>\n✂️ <b>Ajuste anotado:</b>")


def test_a_trava_do_bot_deixa_passar_no_grupo_so_o_que_e_do_editor(grupo):
    entregue = ed._criar({"estado": ed.ENTREGUE, "editado_msg": 555, "chat": GRUPO, "autor": 7, "no_grupo": True})
    assert entregue
    assert ed.via_verde(_no_grupo(Mensagem(video=_video())))
    assert ed.via_verde(_no_grupo(Mensagem(texto="mais curto", resposta_a=555), quem=8))
    assert not ed.via_verde(_no_grupo(Mensagem(texto="oi")))
    assert not ed.via_verde(_no_grupo(Mensagem(texto="oi", resposta_a=556)))
    assert not ed.via_verde(_no_grupo(Mensagem(video=_video()), chat=-1009999))
    privado = Mensagem(video=_video())
    privado.chat = SimpleNamespace(id=77, type="private")
    assert not ed.via_verde(privado)
    assert ed.via_verde(_clique("editor:sim:x", quem=8), clique=True)
    assert not ed.via_verde(_clique("amigos:quero", quem=8), clique=True)
    assert not ed.via_verde(_clique("editor:sim:x", quem=8, chat=-1009999), clique=True)
    # Sem o grupo dos amigos guardado (antes do 1º /amigos), nada passa.
    _guardar_o_grupo({})
    assert not ed.via_verde(_no_grupo(Mensagem(video=_video())))


def test_na_fabrica_o_video_solto_nao_e_mais_editado_e_no_privado_segue(bot, grupo, monkeypatch):
    # 27/12/2026, 20h12: "eu não quero nem esses". No privado do Rafael, o vídeo solto continua com o Claude.
    _mensagem, de_antes = _pedir_no_grupo()
    monkeypatch.setattr(ed, "EDITA_NO_GRUPO", False)
    entregue = ed._criar({"estado": ed.ENTREGUE, "editado_msg": 555, "chat": GRUPO, "autor": 7, "no_grupo": True})
    assert entregue and not ed.via_verde(_no_grupo(Mensagem(video=_video())))
    assert not ed.via_verde(_no_grupo(Mensagem(texto="mais curto", resposta_a=555)))
    quantos = len(ed.ler_pedidos())
    for quem in (7, 42):
        solta = _no_grupo(Mensagem(video=_video()), quem=quem)
        rodar(ed.receber_o_video(solta))
        assert len(ed.ler_pedidos()) == quantos
    # O botão de uma pergunta de antes ainda responde, e nada vai ao Claude.
    clique = _clique(f"editor:sim:{de_antes['id']}", quem=7)
    assert ed.via_verde(clique, clique=True)
    rodar(ed.tocar_no_botao(clique))
    assert ed.pedido(de_antes["id"])["estado"] == ed.RECUSADO
    rodar(ed.receber_o_video(Mensagem(video=_video())))
    assert len(ed.ler_pedidos()) == quantos + 1 and not ed.ler_pedidos()[-1]["no_grupo"]


def test_no_bot_mestre_o_video_do_grupo_chega_ao_editor_antes_do_interceptar(bm, monkeypatch):
    # O interceptar_envio_livre fica com toda mensagem solta nos grupos; o editor do grupo dos amigos vem antes dele,
    # e a trava (BloqueioAdminMiddleware) deixa o vídeo do amigo passar.
    from aiogram import types
    monkeypatch.setattr(ed, "EDITA_NO_GRUPO", True)
    _guardar_o_grupo({"grupo": GRUPO, "ligado": True, "liberados": {"7": {"nome": "Ana"}}})
    chegaram = []

    async def receber(message):
        chegaram.append(message.message_id)

    monkeypatch.setattr(ed, "receber_no_grupo", receber)
    chat = types.Chat(id=GRUPO, type="supergroup", title="Amigos")
    amiga = types.User(id=7, is_bot=False, first_name="Ana")
    video = types.Video(file_id="ARQ", file_unique_id="UNI", width=1080, height=1920, duration=40, file_size=1000)

    def atualizacao(n, **conteudo):
        return types.Update(update_id=n, message=types.Message(message_id=n, date=datetime.now(), chat=chat,
                                                               from_user=amiga, **conteudo))

    rodar(bm.dp.feed_update(bm.bot, atualizacao(1, video=video, caption="corta o começo")))
    rodar(bm.dp.feed_update(bm.bot, atualizacao(2, text="oi, gente")))
    assert chegaram == [1]
    nomes = [h.callback.__name__ for h in bm.dp.message.handlers]
    assert nomes.index("editor_no_grupo_dos_amigos") < nomes.index("interceptar_envio_livre")


def test_a_conta_baixa_do_grupo_o_video_grande_de_quem_pediu(grupo):
    tamanho = 30 * 1024 * 1024
    _mensagem, pedido = _pedir_no_grupo(tamanho=tamanho)
    rodar(ed.tocar_no_botao(_clique(f"editor:sim:{pedido['id']}", quem=7)))
    assert ed.pedido(pedido["id"])["estado"] == ed.BAIXAR

    def do_grupo(quem, segundos=2):
        return SimpleNamespace(out=False, sender_id=quem, file=SimpleNamespace(size=tamanho),
                               date=DATA_DO_VIDEO + timedelta(seconds=segundos))

    certa = do_grupo(7)

    class ContaSemOGrupoNaMemoria(Conta):
        """Na 1ª procura, a sessão ainda não conhece o grupo: as conversas da conta são lidas uma vez."""
        def __init__(self, mensagens):
            super().__init__(mensagens)
            self.procuradas, self.leu_as_conversas = [], False

        async def get_input_entity(self, chave):
            self.procuradas.append(chave)
            if not self.leu_as_conversas:
                raise ValueError("Could not find the input entity")
            return f"grupo {chave}"

        async def get_dialogs(self):
            self.leu_as_conversas = True

    conta = ContaSemOGrupoNaMemoria([do_grupo(8), certa])
    assert rodar(ed.baixar_pela_conta(conta)) == 1
    assert conta.procuradas == [GRUPO, GRUPO] and conta.leu_as_conversas and conta.baixadas == [certa]
    assert ed.pedido(pedido["id"])["estado"] == ed.BAIXADO


def test_no_grupo_o_video_grande_nao_achado_avisa_no_grupo(bot, grupo):
    _mensagem, pedido = _pedir_no_grupo(tamanho=30 * 1024 * 1024)
    rodar(ed.tocar_no_botao(_clique(f"editor:sim:{pedido['id']}", quem=7)))
    depois = datetime.now(fuso_horario) + ed.PRAZO_DA_CONTA + timedelta(minutes=1)
    assert rodar(ed.tarefa(depois)) == {ed.FALHOU: 1}
    texto, kwargs = bot.mensagens[0]
    assert kwargs["chat_id"] == GRUPO and texto.startswith("<a href='tg://user?id=7'>Ana</a>\n❌")
    assert ed.NAO_ACHOU_NO_GRUPO in texto and ed.NAO_ACHOU_NA_CONTA not in texto


def test_sem_achar_o_grupo_a_conta_le_as_conversas_no_maximo_a_cada_10_min(grupo):
    _mensagem, pedido = _pedir_no_grupo(tamanho=30 * 1024 * 1024)
    rodar(ed.tocar_no_botao(_clique(f"editor:sim:{pedido['id']}", quem=7)))

    class ContaForaDoGrupo(Conta):
        def __init__(self):
            super().__init__([])
            self.leituras = 0

        async def get_input_entity(self, chave):
            raise ValueError("Could not find the input entity")

        async def get_dialogs(self):
            self.leituras += 1

    conta = ContaForaDoGrupo()
    # A volta de 20 em 20 s não lê todas as conversas da conta de novo: uma vez, e outra só 10 min depois.
    assert rodar(ed.baixar_pela_conta(conta)) == 0 and rodar(ed.baixar_pela_conta(conta)) == 0
    assert conta.leituras == 1 and ed.pedido(pedido["id"])["estado"] == ed.BAIXAR
    ed._CONVERSAS_LIDAS[GRUPO] -= ed.ESPERA_DAS_CONVERSAS
    rodar(ed.baixar_pela_conta(conta))
    assert conta.leituras == 2


def test_um_erro_na_via_verde_nao_para_os_outros_grupos(grupo, monkeypatch):
    def quebrado(chat_id):
        raise RuntimeError("banco fora")

    monkeypatch.setattr(ed, "no_grupo_dos_amigos", quebrado)
    assert ed.via_verde(_no_grupo(Mensagem(video=_video()))) is False


# --- Os avisos a quem mandou, enquanto o vídeo espera o Claude (P430 1) ---

def _esperando(pedir=None):
    """Um pedido guardado no caminho do Claude às AGORA (ESPERANDO)."""
    _mensagem, pedido = (pedir or _pedir)()
    clique = Clique(f"editor:sim:{pedido['id']}")
    if pedido.get("no_grupo"):
        clique = _clique(f"editor:sim:{pedido['id']}", quem=pedido["autor"])
    rodar(ed.tocar_no_botao(clique))
    assert rodar(ed.tarefa(agora=AGORA)) == {ed.ESPERANDO: 1}
    return ed.pedido(pedido["id"])


def _o_claude_abre(quando):
    """O Claude abre o pacote exportado nessa hora (o comecei com o número dela)."""
    _dados, nomes = edicao_claude.pacote(agora=quando)
    assert nomes
    assert edicao_claude.comecar(f"{quando:%Y%m%d-%H%M%S}", agora=quando) == len(nomes)


def _a_volta_do_claude(monkeypatch, tmp_path, editados=(), avisos=None):
    """O pacote de volta do Claude, cifrado e recebido pelo servidor (com o ffprobe de mentira: um vídeo em pé)."""
    import registro_privado
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)

    async def dimensoes(caminho, timeout=None):
        return 1080, 1920
    monkeypatch.setattr(edicao_claude.videos, "dimensoes", dimensoes)
    monkeypatch.setattr(edicao_claude.videos, "duracao", lambda caminho, timeout=30: 40.0)
    pasta = tmp_path / "volta_do_claude"
    pasta.mkdir()
    for nome in editados:
        (pasta / f"{nome}.mp4").write_bytes(b"editado pelo claude")
    if avisos:
        (pasta / "avisos.json").write_text(json.dumps(avisos), encoding="utf-8")
    return edicao_claude.receber(edicao_claude.cifrar_editados(str(pasta), chave.decode("ascii"))[0], agora=AGORA)


def test_sem_o_claude_pegar_em_30_min_o_bot_avisa_que_esta_na_fila_uma_vez(bot, fonte_de_mentira):
    _esperando()
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=29))) == {} and bot.mensagens == []
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=30))) == {ed.AVISOU_A_FILA: 1}
    texto, envio = bot.mensagens[0]
    assert texto == ed.AVISO_NA_FILA and "sem crédito" in texto
    assert envio["chat_id"] == 77 and envio["reply_parameters"].message_id == 10
    # Uma vez só, mesmo com o Claude sem pegar o vídeo por horas.
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=5))) == {} and len(bot.mensagens) == 1


def test_o_comeco_o_parado_e_a_volta_do_claude_vao_a_quem_mandou(bot, fonte_de_mentira, monkeypatch, tmp_path):
    atual = _esperando()
    _o_claude_abre(AGORA + timedelta(minutes=2))
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=3))) == {ed.AVISOU_O_COMECO: 1}
    assert bot.mensagens[-1][0] == ed.AVISO_COMECOU
    # Começou antes dos 30 min: o aviso da fila não sai, e o de parado só 2 h depois do começo.
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=2, minutes=1))) == {}
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=2, minutes=2))) == {ed.AVISOU_PARADO: 1}
    assert bot.mensagens[-1][0] == ed.AVISO_PAROU and "parado no meio" in ed.AVISO_PAROU
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=5))) == {}
    # O Claude abre o pacote de novo (o crédito voltou): ele voltou, e o editado chega a quem mandou.
    _o_claude_abre(AGORA + timedelta(hours=6))
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=6, minutes=1))) == {ed.AVISOU_O_COMECO: 1}
    assert bot.mensagens[-1][0] == ed.AVISO_VOLTOU
    assert [texto for texto, _envio in bot.mensagens] == [ed.AVISO_COMECOU, ed.AVISO_PAROU, ed.AVISO_VOLTOU]
    assert all(envio["reply_parameters"].message_id == 10 for _texto, envio in bot.mensagens)
    assert _a_volta_do_claude(monkeypatch, tmp_path, editados=[atual["id"]])["recebidos"] == 1
    assert rodar(ed.tarefa(agora=AGORA + timedelta(hours=6, minutes=30))) == {ed.ENTREGUE: 1}
    assert "O que não deu" not in bot.videos[0]["caption"]


def test_o_que_o_claude_nao_pode_fazer_acaba_o_pedido_com_o_porque(bot, fonte_de_mentira, monkeypatch, tmp_path):
    atual = _esperando()
    porque = "o pedido é para pôr o logo de uma marca, e isso eu não faço"
    assert _a_volta_do_claude(monkeypatch, tmp_path, avisos={atual["id"]: porque})["nao_deu"] == 1
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=5))) == {ed.FALHOU: 1}
    texto, envio = bot.mensagens[-1]
    assert texto.startswith("❌ <b>O Claude não pôde fazer este pedido:</b> o pedido é para pôr o logo")
    assert "mande o vídeo de novo" in texto and envio["reply_parameters"].message_id == 10
    final = ed.pedido(atual["id"])
    assert final["estado"] == ed.FALHOU and final["motivo"] == edicao_claude.NAO_DEU and bot.videos == []
    assert not os.path.exists(os.path.join(edicao_claude.PASTA, atual["id"]))
    # O porquê do Claude vai só a quem pediu: o registro tem só os rótulos fixos.
    import db
    with db.conexao() as conexao:
        linhas = [tuple(linha) for linha in conexao.execute("SELECT detalhe FROM registro_processos").fetchall()]
    assert all("marca" not in str(linha) for linha in linhas)


def test_o_editado_vai_com_o_que_o_claude_nao_pode_fazer_do_pedido(bot, fonte_de_mentira, monkeypatch, tmp_path):
    atual = _esperando()
    aviso = "a música pedida tem direitos autorais: usei uma grátis"
    contagem = _a_volta_do_claude(monkeypatch, tmp_path, editados=[atual["id"]], avisos={atual["id"]: aviso})
    assert contagem["recebidos"] == 1 and contagem["nao_deu"] == 0
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=5))) == {ed.ENTREGUE: 1}
    assert f"O que não deu: <i>{aviso}</i>" in bot.videos[0]["caption"]


def test_no_grupo_os_avisos_vao_no_grupo_com_a_mencao(bot, grupo, fonte_de_mentira):
    _esperando(_pedir_no_grupo)
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=30))) == {ed.AVISOU_A_FILA: 1}
    texto, envio = bot.mensagens[0]
    assert texto == f"<a href='tg://user?id=7'>Ana</a>\n{ed.AVISO_NA_FILA}" and envio["chat_id"] == GRUPO


def test_o_aviso_que_nao_sai_tenta_de_novo_e_desiste_em_3_vezes(bot, fonte_de_mentira, monkeypatch):
    atual = _esperando()

    async def falha(chat_id, texto, **kwargs):
        raise RuntimeError("sem rede")
    monkeypatch.setattr(bot, "send_message", falha)
    for minuto in (30, 31):
        assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=minuto))) == {}
        assert not ed.pedido(atual["id"]).get("avisado_fila")
    assert rodar(ed.tarefa(agora=AGORA + timedelta(minutes=32))) == {}
    assert ed.pedido(atual["id"]).get("avisado_fila") and rodar(ed.tarefa(agora=AGORA + timedelta(minutes=33))) == {}

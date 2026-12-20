"""editor_pelo_bot: o vídeo solto no privado do Rafael, editado pelo Claude e devolvido em resposta a ele (P428 1)."""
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
        self.videos.append(kwargs)
        return SimpleNamespace(message_id=900 + len(self.videos))

    async def send_message(self, chat_id, texto, **kwargs):
        self.mensagens.append((texto, kwargs))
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
        self.respondido, self.editado = [], []
        self.message = SimpleNamespace(edit_text=self._editar)

    async def _editar(self, texto, **kwargs):
        self.editado.append(texto)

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

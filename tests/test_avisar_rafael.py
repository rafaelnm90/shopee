"""avisar_rafael: o aviso de pergunta pendente vai para o ADMIN_ID pelo bot principal."""
import io
import json
import urllib.parse

import pytest

import avisar_rafael
import videos


def test_admin_id_vem_do_bot_mestre(bm):
    assert avisar_rafael.admin_id() == bm.ADMIN_ID


def test_texto_curto_com_assunto_e_link():
    texto = avisar_rafael.montar_texto("  Parceira: confirmar o canal de origem  ", "https://claude.ai/code/x")
    assert "esperando uma resposta sua" in texto and "📌 Parceira: confirmar o canal de origem" in texto
    assert texto.endswith("https://claude.ai/code/x")
    assert len(avisar_rafael.montar_texto("x" * 1000)) < 500


def test_lembrete_do_dia_nao_diz_que_espera_resposta():
    # O Rafael (23/10) recebeu o lembrete das pendências dizendo "esperando uma resposta sua"
    # e procurou uma pergunta que não existia.
    texto = avisar_rafael.montar_texto("Lembrete do dia: 3 pendências (chips dos Autorais)")
    assert texto.startswith("🤖 Lembrete do Claude") and "esperando uma resposta" not in texto
    assert "para ver a lista" in texto and "📌 Lembrete do dia: 3 pendências" in texto


def test_pedido_de_ajuda_diz_o_que_o_claude_pediu():
    # Pedido do Rafael (31/10): o Claude pode pedir uma ajuda dele (um vídeo ensinando algo) e
    # lembrar até ele entregar; o aviso não pode parecer uma pergunta esperando resposta.
    texto = avisar_rafael.montar_texto("Pedido de ajuda: gravar o toque no Ver Mais do Ver Produtos")
    assert texto.startswith("🤖 O Claude pediu uma ajuda sua.") and "esperando uma resposta" not in texto
    assert "📌 Pedido de ajuda: gravar o toque no Ver Mais do Ver Produtos" in texto
    assert "para ver o que ele precisa" in texto


def test_envia_para_o_admin_pelo_bot(bm, monkeypatch):
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(url, dados, timeout=None):
        pedidos.append((url, urllib.parse.parse_qs(dados.decode())))
        return Resposta(json.dumps({"ok": True}).encode())
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)

    assert avisar_rafael.enviar("Pergunta pendente") is True
    url, campos = pedidos[0]
    assert url.endswith("/sendMessage") and campos["chat_id"] == [str(bm.ADMIN_ID)]
    assert "Pergunta pendente" in campos["text"][0]


def test_baixa_pelo_bot_o_arquivo_que_ja_foi_ao_rafael(bm, monkeypatch, tmp_path):
    # O vídeo que ele postou à mão, para o recurso da punição dele: pelo caminho inteiro, com o token do .env.
    pedidos, recusa = [], []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(url, dados=None, timeout=None):
        pedidos.append((url, urllib.parse.parse_qs((dados or b"").decode())))
        if recusa:
            raise ConnectionError(url)
        if url.endswith("/getFile"):
            return Resposta(json.dumps({"ok": True, "result": {"file_path": "videos/file_7.mp4"}}).encode())
        return Resposta(b"o video")
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)
    destino = tmp_path / "video.mp4"
    assert avisar_rafael.baixar("ARQ1", str(destino)) is True and destino.read_bytes() == b"o video"
    (pedido, campos), (arquivo, _) = pedidos
    token = pedido.split("/bot", 1)[1].rsplit("/", 1)[0]
    assert campos["file_id"] == ["ARQ1"] and token and arquivo == f"https://api.telegram.org/file/bot{token}/videos/file_7.mp4"
    # O arquivo grande demais ou que saiu do Telegram: sem erro para quem chamou.
    recusa.append(1)
    assert avisar_rafael.baixar("ARQ1", str(tmp_path / "outro.mp4")) is False


def test_id_da_mensagem_para_apagar_e_editar_depois(bm, monkeypatch):
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(url, dados, timeout=None):
        pedidos.append((url.rsplit("/", 1)[1], urllib.parse.parse_qs(dados.decode())))
        if url.endswith("/deleteMessage"):
            # O Telegram recusa apagar o que passou de 48 h.
            return Resposta(json.dumps({"ok": False, "description": "message can't be deleted"}).encode())
        return Resposta(json.dumps({"ok": True, "result": {"message_id": 88}}).encode())
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)

    assert avisar_rafael.mandar_texto_com_id("Pergunta", html=True) == 88
    assert avisar_rafael.mandar_texto("Pergunta") is True
    assert avisar_rafael.apagar_mensagem(88) is False and avisar_rafael.editar_texto(88, "Respondida") is True
    assert [p[0] for p in pedidos] == ["sendMessage", "sendMessage", "deleteMessage", "editMessageText"]
    assert pedidos[2][1]["message_id"] == ["88"] and pedidos[3][1]["chat_id"] == [str(bm.ADMIN_ID)]
    # O aviso da informação vista é editado em HTML (perguntas_rafael.montar_aviso_visto).
    assert "parse_mode" not in pedidos[3][1]
    assert avisar_rafael.editar_texto(88, "<b>Vista</b>", html=True) is True
    assert pedidos[4][0] == "editMessageText" and pedidos[4][1]["parse_mode"] == ["HTML"]


def test_foto_vai_para_o_admin_pelo_bot(bm, monkeypatch, tmp_path):
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        pedidos.append(pedido)
        return Resposta(json.dumps({"ok": True}).encode())
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)
    imagem = tmp_path / "tela.png"
    imagem.write_bytes(b"\x89PNG imagem")

    assert avisar_rafael.mandar_foto(str(imagem), "Rascunho") is True
    pedido = pedidos[0]
    assert pedido.full_url.endswith("/sendPhoto") and b"\x89PNG imagem" in pedido.data
    assert f'name="chat_id"\r\n\r\n{bm.ADMIN_ID}\r\n'.encode() in pedido.data
    assert b'name="caption"\r\n\r\nRascunho\r\n' in pedido.data


def test_video_vai_para_o_admin_pelo_bot_e_o_grande_demais_nao(bm, monkeypatch, tmp_path):
    # O vídeo que o Google recusou (P29) chega no privado; acima do limite do Bot API, o
    # robô manda só o texto.
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        pedidos.append(pedido)
        return Resposta(json.dumps({"ok": True}).encode())
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)
    video = tmp_path / "video.mp4"
    video.write_bytes(b"\x00\x00\x00 ftypmp42 video")

    assert avisar_rafael.mandar_video(str(video), "Recusado pelo Google") is True
    pedido = pedidos[0]
    assert pedido.full_url.endswith("/sendVideo") and b"ftypmp42 video" in pedido.data
    assert b'name="video"; filename="video.mp4"' in pedido.data
    assert b'name="caption"\r\n\r\nRecusado pelo Google\r\n' in pedido.data

    # O arquivo que o Telegram não mede sozinho leva as medidas e a capa (o clone de 21/12, 10:38).
    monkeypatch.setattr(videos, "medidas_do_envio",
                        lambda caminho: {"width": 1080, "height": 1920, "duration": 15, "capa": b"capa em jpeg"})
    assert avisar_rafael.mandar_video(str(video), "grande") is True
    corpo = pedidos.pop().data
    for nome, valor in (("width", b"1080"), ("height", b"1920"), ("duration", b"15"), ("caption", b"grande")):
        assert b'name="' + nome.encode() + b'"\r\n\r\n' + valor + b"\r\n" in corpo
    assert b'name="thumbnail"; filename="capa.jpg"' in corpo and b"capa em jpeg" in corpo

    monkeypatch.setattr(avisar_rafael, "LIMITE_DO_VIDEO", 5)
    assert avisar_rafael.mandar_video(str(video), "grande") is False and len(pedidos) == 1


def test_dois_videos_lado_a_lado_no_privado(bm, monkeypatch, tmp_path):
    # Os exemplos da P475: o vídeo inteiro e o encurtado num álbum só, com a legenda no 1º.
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        pedidos.append(pedido)
        return Resposta(json.dumps({"ok": True}).encode())
    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)
    grande = {"width": 1080, "height": 1920, "duration": 50, "capa": b"capa em jpeg"}
    monkeypatch.setattr(videos, "medidas_do_envio", lambda caminho: dict(grande) if "inteiro" in caminho else {})
    par = [tmp_path / "1_inteiro.mp4", tmp_path / "1_curto.mp4"]
    for caminho in par:
        caminho.write_bytes(f"mp4 {caminho.name}".encode())

    assert avisar_rafael.mandar_videos_lado_a_lado([str(caminho) for caminho in par], "Exemplo 1 de 3") is True
    pedido = pedidos.pop()
    corpo = pedido.data.decode("utf-8", "replace")
    assert pedido.full_url.endswith("/sendMediaGroup") and f'name="chat_id"\r\n\r\n{bm.ADMIN_ID}\r\n' in corpo
    itens = json.loads(corpo.split('name="media"\r\n\r\n', 1)[1].split("\r\n", 1)[0])
    assert [(item["type"], item["media"], item["supports_streaming"]) for item in itens] == [
        ("video", "attach://video0", True), ("video", "attach://video1", True)]
    assert itens[0]["caption"] == "Exemplo 1 de 3" and "caption" not in itens[1]
    # As medidas e a capa só no que o Telegram não mede sozinho.
    assert (itens[0]["width"], itens[0]["height"], itens[0]["duration"], itens[0]["thumbnail"]) == (1080, 1920, 50, "attach://capa0")
    assert "thumbnail" not in itens[1] and "width" not in itens[1]
    assert "mp4 1_inteiro.mp4" in corpo and "mp4 1_curto.mp4" in corpo and "capa em jpeg" in corpo and 'name="capa0"' in corpo

    with pytest.raises(ValueError):
        avisar_rafael.mandar_videos_lado_a_lado([str(par[0])])
    monkeypatch.setattr(avisar_rafael, "LIMITE_DO_VIDEO", 20)
    assert avisar_rafael.mandar_videos_lado_a_lado([str(caminho) for caminho in par]) is False and not pedidos

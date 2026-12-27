"""
Manda um aviso curto no privado do Rafael pelo bot principal. Usado pelo
workflow avisar.yml para o lembrete diário das pendências e os pedidos de ajuda
do Claude (as perguntas e as informações importantes do Claude vão pelo
perguntas_rafael.py, que usa o mandar_texto_com_id, o apagar_mensagem, o editar_texto e
o tirar_botoes). O tela_android.py
usa o mandar_texto para levar o link da tela do Android, o mudancas_rafael.py manda
por aqui cada mudança do Claude com o antes e o depois, o
postador_shopee_video.py usa o mandar_foto para o print do rascunho, e o
robo_shopee_video.py usa o mandar_video para o vídeo que o Google recusou e o baixar
para o vídeo que o Rafael postou à mão, no recurso da punição dele, o
carrosseis.py, o mandar_album para a amostra dos carrosséis, e o encurta_video.py, o
mandar_videos_lado_a_lado para os exemplos do vídeo encurtado.

    python3 avisar_rafael.py "assunto da pendência" [link da sessão do Claude]

Roda no servidor, onde está o .env com o token do bot. Não é serviço: manda
uma mensagem e sai.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import urllib.parse
import urllib.request
import uuid

from dotenv import load_dotenv

PASTA = os.path.dirname(os.path.abspath(__file__))


def admin_id():
    """O ADMIN_ID fixo do bot_mestre, lido do arquivo para não subir o bot inteiro."""
    with open(os.path.join(PASTA, "bot_mestre.py"), encoding="utf-8") as f:
        casou = re.search(r"^ADMIN_ID\s*=\s*(\d+)", f.read(), re.MULTILINE)
    if not casou:
        raise RuntimeError("ADMIN_ID não encontrado no bot_mestre.py")
    return int(casou.group(1))


def montar_texto(assunto, link=""):
    """
    O lembrete diário das pendências (assunto começando com "Lembrete") não é pergunta:
    dizer que o Claude espera uma resposta fazia o Rafael procurar uma pergunta que não
    existia. O pedido de ajuda (assunto começando com "Pedido de ajuda": um vídeo dele
    ensinando algo, um print, um teste no celular) também não: diz o que o Claude pediu.
    Pedido do Rafael (31/10): DECISOES.md, Trabalho com o Claude.
    """
    if assunto.strip().casefold().startswith("lembrete"):
        topo, fim = "🤖 Lembrete do Claude: o que está pendente.", "Abra a conversa com o Claude para ver a lista."
    elif assunto.strip().casefold().startswith("pedido de ajuda"):
        topo, fim = "🤖 O Claude pediu uma ajuda sua.", "Abra a conversa com o Claude para ver o que ele precisa."
    else:
        topo, fim = "🤖 O Claude está esperando uma resposta sua.", "Abra a conversa com o Claude para responder."
    texto = f"{topo}\n\n📌 {assunto.strip()[:300]}\n\n{fim}"
    if link.strip():
        texto += f"\n{link.strip()}"
    return texto


def _chamar(metodo, campos):
    """Uma chamada ao Bot API no privado do Rafael. Devolve a resposta do Telegram (dict)."""
    load_dotenv(os.path.join(PASTA, ".env"))
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_TOKEN ausente no .env")
    dados = urllib.parse.urlencode({"chat_id": admin_id(), **campos}).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{metodo}", dados, timeout=20) as r:
        return json.loads(r.read().decode())


def baixar(arquivo_tg, destino):
    """
    Traz para destino um arquivo que o bot já mandou ao Rafael (arquivo_tg, o file_id), também depois de a mensagem sair da conversa.
    False quando ele não vem: o Bot API só baixa os de até 20 MB.
    """
    try:
        caminho = (_chamar("getFile", {"file_id": arquivo_tg}).get("result") or {}).get("file_path")
        if not caminho:
            return False
        with urllib.request.urlopen(f"https://api.telegram.org/file/bot{os.getenv('TELEGRAM_TOKEN')}/{caminho}", timeout=120) as r, \
                open(destino, "wb") as saida:
            shutil.copyfileobj(r, saida)
        return True
    except Exception:
        # O texto do erro traz o endereço, com o token do bot: quem chama só sabe que não veio.
        return False


def mandar_texto_com_id(texto, html=False, teclado=None):
    """
    Manda um texto no privado do Rafael e devolve o id da mensagem, para apagar depois
    (True se o Telegram aceitou sem dizer o id; None se recusou). html=True: o texto vem
    em HTML (negrito, o <code> que copia com um toque). teclado: os botões embaixo da
    mensagem, no formato do Bot API (ex.: o Vi ✅ das informações do perguntas_rafael).
    """
    campos = {"text": texto, "disable_web_page_preview": "true"}
    if html:
        campos["parse_mode"] = "HTML"
    if teclado:
        campos["reply_markup"] = json.dumps(teclado, ensure_ascii=False)
    resposta = _chamar("sendMessage", campos)
    if not resposta.get("ok"):
        return None
    return (resposta.get("result") or {}).get("message_id") or True


def mandar_texto(texto, html=False):
    """Manda um texto no privado do Rafael pelo Bot API. Devolve True se o Telegram aceitou."""
    return mandar_texto_com_id(texto, html) is not None


def apagar_mensagem(ident):
    """Apaga uma mensagem do bot no privado. O Telegram só deixa até 48 h depois do envio: False depois disso."""
    try:
        return bool(_chamar("deleteMessage", {"message_id": ident}).get("ok"))
    except Exception:
        return False


def editar_texto(ident, texto, html=False, teclado=None):
    """
    Troca o texto de uma mensagem do bot no privado (o que já não dá para apagar, ou o aviso
    marcado como visto). html=True: o texto vem em HTML. Os botões da mensagem saem, menos os de
    teclado, no formato do Bot API (o lembrete das informações juntas, refeito sem a que foi vista).
    """
    campos = {"message_id": ident, "text": texto}
    if html:
        campos.update(parse_mode="HTML", disable_web_page_preview="true")
    if teclado:
        campos["reply_markup"] = json.dumps(teclado, ensure_ascii=False)
    try:
        return bool(_chamar("editMessageText", campos).get("ok"))
    except Exception:
        return False


def tirar_botoes(ident):
    """Tira os botões de uma mensagem do bot no privado (o texto fica)."""
    try:
        return bool(_chamar("editMessageReplyMarkup", {"message_id": ident}).get("ok"))
    except Exception:
        return False


def _enviar_com_arquivos(metodo, campos, arquivos):
    """
    Uma chamada ao Bot API no privado do Rafael com arquivos (multipart): campos {nome: texto} e arquivos
    [(campo, nome do arquivo, tipo, caminho)]. Devolve True se o Telegram aceitou.
    """
    load_dotenv(os.path.join(PASTA, ".env"))
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise RuntimeError("TELEGRAM_TOKEN ausente no .env")
    fronteira = uuid.uuid4().hex
    partes = []
    for chave, valor in {"chat_id": str(admin_id()), **campos}.items():
        partes.append(f'--{fronteira}\r\nContent-Disposition: form-data; name="{chave}"\r\n\r\n{valor}\r\n'.encode())
    for campo, nome, tipo, caminho in arquivos:
        with open(caminho, "rb") as f:
            conteudo = f.read()
        partes.append(f'--{fronteira}\r\nContent-Disposition: form-data; name="{campo}"; filename="{nome}"\r\n'
                      f"Content-Type: {tipo}\r\n\r\n".encode() + conteudo + b"\r\n")
    partes.append(f"--{fronteira}--\r\n".encode())
    pedido = urllib.request.Request(f"https://api.telegram.org/bot{token}/{metodo}", data=b"".join(partes),
                                    headers={"Content-Type": f"multipart/form-data; boundary={fronteira}"})
    with urllib.request.urlopen(pedido, timeout=120) as r:
        return bool(json.loads(r.read().decode()).get("ok"))


def _mandar_arquivo(metodo, campo, caminho, nome, tipo, legenda):
    """Um arquivo (com legenda) no privado do Rafael pelo Bot API. Devolve True se o Telegram aceitou."""
    return _enviar_com_arquivos(metodo, {"caption": legenda[:1000]}, [(campo, nome, tipo, caminho)])


def mandar_foto(caminho, legenda=""):
    """Manda uma imagem (PNG ou JPEG) no privado do Rafael pelo Bot API. Devolve True se o Telegram aceitou."""
    jpeg = str(caminho).lower().endswith((".jpg", ".jpeg"))
    return _mandar_arquivo("sendPhoto", "photo", caminho, "foto.jpg" if jpeg else "tela.png",
                           "image/jpeg" if jpeg else "image/png", legenda)


# O Bot API só aceita enviar arquivo de até 50 MB.
LIMITE_DO_VIDEO = 50 * 1024 * 1024


def mandar_video(caminho, legenda=""):
    """Manda um vídeo no privado do Rafael pelo Bot API. Devolve True se o Telegram aceitou (False se grande demais)."""
    if os.path.getsize(caminho) > LIMITE_DO_VIDEO:
        return False
    import videos
    medidas = videos.medidas_do_envio(caminho)
    capa = medidas.pop("capa", b"")
    campos = {"caption": legenda[:1000], **{nome: str(valor) for nome, valor in medidas.items()}}
    arquivos = [("video", "video.mp4", "video/mp4", caminho)]
    with tempfile.TemporaryDirectory() as pasta:
        if capa:
            arquivos.append(("thumbnail", "capa.jpg", "image/jpeg", os.path.join(pasta, "capa.jpg")))
            with open(arquivos[-1][3], "wb") as arquivo:
                arquivo.write(capa)
        return _enviar_com_arquivos("sendVideo", campos, arquivos)


# O Telegram junta de 2 a 10 fotos num álbum.
FOTOS_NO_ALBUM = (2, 10)


def mandar_album(caminhos, legenda=""):
    """
    De 2 a 10 imagens JPEG num álbum só no privado do Rafael (sendMediaGroup), com a legenda na 1ª: a amostra
    dos carrosséis, slide por slide, na ordem em que o post mostra. Devolve True se o Telegram aceitou.
    """
    if not FOTOS_NO_ALBUM[0] <= len(caminhos) <= FOTOS_NO_ALBUM[1]:
        raise ValueError("o álbum leva de 2 a 10 fotos")
    fotos = [{"type": "photo", "media": f"attach://foto{numero}"} for numero in range(len(caminhos))]
    if legenda:
        fotos[0]["caption"] = legenda[:1000]
    return _enviar_com_arquivos("sendMediaGroup", {"media": json.dumps(fotos, ensure_ascii=False)},
                                [(f"foto{numero}", f"slide_{numero + 1:02d}.jpg", "image/jpeg", caminho)
                                 for numero, caminho in enumerate(caminhos)])


def mandar_videos_lado_a_lado(caminhos, legenda=""):
    """
    De 2 a 10 vídeos num álbum só no privado do Rafael (sendMediaGroup), um ao lado do outro, com a legenda no 1º. Devolve True se o
    Telegram aceitou; False sem mandar quando, juntos, passam do que o bot envia.
    """
    if not FOTOS_NO_ALBUM[0] <= len(caminhos) <= FOTOS_NO_ALBUM[1]:
        raise ValueError("o álbum leva de 2 a 10 vídeos")
    if sum(os.path.getsize(caminho) for caminho in caminhos) > LIMITE_DO_VIDEO:
        return False
    import videos
    itens, arquivos = [], []
    with tempfile.TemporaryDirectory() as pasta:
        for numero, caminho in enumerate(caminhos):
            medidas = videos.medidas_do_envio(caminho)
            capa = medidas.pop("capa", b"")
            item = {"type": "video", "media": f"attach://video{numero}", "supports_streaming": True, **medidas}
            arquivos.append((f"video{numero}", f"video_{numero + 1}.mp4", "video/mp4", caminho))
            if capa:
                item["thumbnail"] = f"attach://capa{numero}"
                arquivos.append((f"capa{numero}", f"capa_{numero + 1}.jpg", "image/jpeg", os.path.join(pasta, f"capa_{numero}.jpg")))
                with open(arquivos[-1][3], "wb") as arquivo:
                    arquivo.write(capa)
            itens.append(item)
        if legenda:
            itens[0]["caption"] = legenda[:1000]
        return _enviar_com_arquivos("sendMediaGroup", {"media": json.dumps(itens, ensure_ascii=False)}, arquivos)


def enviar(assunto, link=""):
    """O aviso de pergunta sem resposta, ou o lembrete do dia. Devolve True se o Telegram aceitou."""
    return mandar_texto(montar_texto(assunto, link))


if __name__ == "__main__":
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print("uso: avisar_rafael.py \"assunto\" [link]")
        sys.exit(2)
    try:
        ok = enviar(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
    except Exception as e:
        # Só o tipo: a mensagem de erro do urllib pode trazer a URL com o token.
        print(f"❌ Aviso não enviado: {type(e).__name__}")
        sys.exit(1)
    print("✅ Aviso enviado ao Rafael." if ok else "❌ O Telegram recusou o aviso.")
    sys.exit(0 if ok else 1)

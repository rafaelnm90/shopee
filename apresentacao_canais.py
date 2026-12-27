"""
A apresentação dos canais do Rafael: o nome, que a busca do Telegram usa para mostrar o canal a quem procura, a foto, que
aparece ao lado dele, a descrição que a pessoa lê antes de entrar, com o que ela ganha ali, como usar e os outros dois lugares
dele, e a mensagem fixada no alto do canal, "Comece por aqui", para quem acabou de entrar. O Telegram já mostra o link do
próprio canal ao lado, e ele não entra no texto.

Quem põe é o bot_mestre: o nome, a descrição e a foto ao ligar (por_a_apresentacao_dos_canais), uma vez por texto e por
arquivo, e a mensagem fixada ao ligar e uma vez por dia (por_o_comeco_dos_canais). O de antes fica guardado no banco (chaves
apresentacao_canais e, as fotos, fotos_dos_canais), e o que o Rafael mudou, tirou ou fixou à mão fica como ele deixou. O nome,
a foto e a descrição vão sem o nome e o logotipo da Shopee, que os termos do programa de afiliados não deixam na mídia do
afiliado (item 2.3 a); os endereços são os de sempre. Os nomes são a escolha do Rafael na P454, e as fotos, as descrições e a
mensagem fixada, decisões do Claude pela P449 1: DECISOES.md, Canal principal.

O link de indicação do Rafael (o Indique e Ganhe da Shopee) fica só no banco (chave link_de_indicacao): quem o põe é o Claude, cifrado,
pelo avisar.yml (acao=link-indicacao):
    python3 rotinas.py cifrar ARQUIVO.json              (no Claude: o JSON com "link")
    python3 apresentacao_canais.py guardar TEXTO        (no servidor)
"""
import base64
import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timedelta

import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger("Apresentacao_Canais")

CHAVE = "apresentacao_canais"
PROCESSO = "apresentação dos canais"
MAXIMO = 255   # o que o Telegram aceita na descrição de um canal ou grupo

# O Buscador de produtos fica na Central de Achadinhos VIP, com as ofertas; no Grupo Público, o Baixador e os vídeos dos
# membros.
TEXTOS = {
    "canal": (
        "🎬 Vídeos prontos para afiliados, de graça. Toque no link do post para ver o produto, salve o vídeo e poste.\n\n"
        "🔥 Vídeos em alta, todo dia: t.me/acervo_viral_shopee\n"
        "🤝 Grupo de afiliados: t.me/GrupoPublicoAfiliados\n\n"
        "Indique a um amigo que divulga."),
    "viral": (
        "🔥 Vídeos em alta para afiliados, de graça, todo dia. Toque no link do post para ver o produto, salve o vídeo e "
        "poste.\n\n"
        "🎬 Vídeos prontos: t.me/shopee_video_afiliado\n"
        "🤝 Grupo de afiliados: t.me/GrupoPublicoAfiliados\n\n"
        "Indique a um amigo que divulga."),
    "publico": (
        "🤝 Grupo de afiliados, de graça. Baixe vídeos do TikTok, Instagram e Pinterest sem marca d'água e poste os seus.\n\n"
        "🎬 Vídeos prontos: t.me/shopee_video_afiliado\n"
        "🔥 Em alta: t.me/acervo_viral_shopee\n"
        "🛍️ Buscador de produtos: t.me/centraldeachadinhosvip"),
    "central": (
        "🛍️ Ofertas garimpadas todo dia, só de anúncio com nota boa e muita gente que já comprou.\n\n"
        "🔎 Quer um produto? Escreva o nome para o Buscador: ele mostra o mais barato e o mais bem avaliado, e te avisa se "
        "baixar 🔔\n\n"
        "Convide quem ama uma promoção 💬"),
}

# A palavra "vídeos" é a que as pessoas digitam na busca (olhar_canais.BUSCAS); o fim é o nome que os membros já conhecem.
NOMES = {
    "canal": "Vídeos Prontos para Afiliados | Acervo",
    "viral": "Vídeos Virais para Afiliados | Acervo Viral",
}

# A foto sai ao lado do nome na busca e na prévia de cada convite. As que estavam lá até 23/12/2026 traziam o nome antigo do
# canal e o logotipo da Shopee, em letras que não se liam no tamanho da busca. O desenho é nosso
# (.claude/scripts/gerar_fotos_dos_canais.js). Com ANTES no lugar do arquivo, volta a foto que estava lá.
PASTA_DAS_FOTOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia")
FOTOS = {"canal": "foto_do_canal.jpg", "viral": "foto_do_viral.jpg"}
CHAVE_DAS_FOTOS = "fotos_dos_canais"
ANTES = "antes"

POSTA, MUDADA_A_MAO, RECUSADA = "posta", "mudada à mão, ficou como estava", "o Telegram recusou"

# A mensagem fixada no alto do canal: quem acaba de entrar só via o último vídeo, sem saber como usar. A aula 309 do curso 25
# ensina a deixar uma fixada com o que sai ali, como usar e o convite para uma amiga.
PROCESSO_DO_COMECO = "mensagem fixada dos canais"
_COMO_USAR = (
    "1️⃣ <b>Veja o produto:</b> toque no link do post.\n"
    "2️⃣ <b>Pegue o seu link:</b> no app da Shopee, gere o seu link de afiliado desse produto.\n"
    "3️⃣ <b>Salve o vídeo:</b> abra o vídeo, toque nos três pontinhos e em Salvar.\n"
    "4️⃣ <b>Poste</b> o vídeo com o seu link.\n\n"
    "🔎 Procura o vídeo de um produto? Use a busca do canal e escreva o nome dele.")
COMECO = {
    "canal": (
        "📌 <b>COMECE POR AQUI</b>\n\n"
        "Aqui saem vídeos prontos para quem é afiliado, de graça. Para usar:\n\n"
        f"{_COMO_USAR}\n\n"
        "🔥 Vídeos em alta, todo dia: t.me/acervo_viral_shopee\n"
        "🤝 Grupo de afiliados e baixador de vídeos: t.me/GrupoPublicoAfiliados\n"
        "🛍️ Ofertas do dia e buscador de produtos: t.me/centraldeachadinhosvip\n\n"
        "Conhece alguém que divulga? Mande o canal para essa pessoa 👇"),
    "viral": (
        "📌 <b>COMECE POR AQUI</b>\n\n"
        "Aqui saem vídeos em alta para quem é afiliado, de graça, todo dia. Para usar:\n\n"
        f"{_COMO_USAR}\n\n"
        "⏳ Cada vídeo fica aqui 7 dias. Gostou de um? Salve logo.\n\n"
        "🎬 Vídeos prontos: t.me/shopee_video_afiliado\n"
        "🤝 Grupo de afiliados e baixador de vídeos: t.me/GrupoPublicoAfiliados\n"
        "🛍️ Ofertas do dia e buscador de produtos: t.me/centraldeachadinhosvip\n\n"
        "Conhece alguém que divulga? Mande o canal para essa pessoa 👇"),
}
# O programa Indique e Ganhe da Shopee (artigo 151487 da Central do Afiliado): R$ 20 por pessoa que entra no programa pelo convite dele e
# faz 5 vendas em 30 dias. Quem entra nos canais quer ser afiliado, e parte ainda não é. A mensagem diz que ele ganha uma ajuda. Sem o
# link guardado, a linha e o botão não aparecem. Decisão do Claude pela P449 1 (24/12/2026): DECISOES.md, Canal principal.
CHAVE_DA_INDICACAO = "link_de_indicacao"
BOTAO_DA_INDICACAO = "Quero ser afiliado da Shopee 🌱"
LINHA_DA_INDICACAO = ("🌱 <b>Ainda não é afiliado?</b> O cadastro é de graça, no último botão aqui embaixo. A Shopee me dá uma "
                      "ajuda quando você começa a vender.")
ANTES_DA_INDICACAO = "Conhece alguém que divulga?"


def link_da_indicacao():
    """O link do convite dele, ou "" sem ele."""
    return str((db.ler_config(CHAVE_DA_INDICACAO, {}) or {}).get("link") or "")


def texto_do_comeco(lugar):
    """A mensagem fixada do canal, com a linha do convite para ser afiliado quando há o link dele."""
    texto = COMECO[lugar]
    if link_da_indicacao() and ANTES_DA_INDICACAO in texto:
        texto = texto.replace(ANTES_DA_INDICACAO, f"{LINHA_DA_INDICACAO}\n\n{ANTES_DA_INDICACAO}", 1)
    return texto


# No Viral, o Autoexcluir do Telegram que o Rafael ligou em 16/10/2026 apaga cada post com 7 dias (DECISOES.md, Canal Viral):
# a mensagem fixada dá lugar a uma nova antes disso.
RENOVA_COM = {"viral": timedelta(days=6)}
FIXADA, RENOVADA, ACERTADA = "fixada", "renovada", "texto novo"
OUTRA_FIXADA, TIRADA_A_MAO = "outra mensagem está fixada", "tirada à mão, ficou como estava"


def _igual(um, outro):
    """O mesmo texto, sem contar os espaços e as linhas em branco, que o Telegram arruma."""
    return " ".join((um or "").split()) == " ".join((outro or "").split())


async def aplicar(bot, lugares, agora=None):
    """
    Põe em cada lugar ({nome do lugar: chat_id}) a descrição e o nome dele que ainda não foram postos e devolve {lugar:
    estado}, com ":nome" no fim do lugar para o nome. O texto que estava lá fica guardado. O que o Rafael escreveu à mão por
    cima do nosso não é trocado; o que o Telegram recusou tenta de novo da próxima vez que o bot ligar.
    """
    agora, estados = agora or datetime.now(fuso_horario), {}
    for lugar, chat in lugares.items():
        for item, textos, campo, metodo in ((lugar, TEXTOS, "description", "set_chat_description"),
                                            (f"{lugar}:nome", NOMES, "title", "set_chat_title")):
            texto, guardado = textos.get(lugar), (db.ler_config(CHAVE, {}) or {}).get(item) or {}
            if not texto or not chat or guardado.get("texto") == texto:
                continue
            try:
                no_ar = getattr(await bot.get_chat(chat), campo) or ""
                if guardado and not _igual(no_ar, guardado["texto"]):
                    estado = MUDADA_A_MAO
                else:
                    if not _igual(no_ar, texto):
                        await getattr(bot, metodo)(chat, texto)
                    estado = POSTA
            except Exception as e:
                logger.error(f"❌ [Apresentação] O texto novo de {item} não entrou: {type(e).__name__}")
                estados[item] = RECUSADA
                registro_processos.registrar("bot_mestre", PROCESSO, RECUSADA, item, ok=False)
                continue
            # O "antes" é sempre o do Rafael, de antes do 1º texto do robô: é ele que volta, se o Rafael pedir.
            novo = {"texto": texto, "antes": guardado.get("antes", no_ar), "em": agora.strftime("%Y-%m-%d %H:%M"), "estado": estado}

            def guardar(dados, item=item, novo=novo):
                dados[item] = novo
            db.atualizar_config(CHAVE, guardar)
            estados[item] = estado
            registro_processos.registrar("bot_mestre", PROCESSO, estado, item, ok=estado == POSTA or None)
            logger.info(f"📇 [Apresentação] {item}: {estado}.")
    return estados


def _guardar(item, novo):
    def mudar(dados):
        dados[item] = novo
    db.atualizar_config(CHAVE, mudar)


def _foto_para(lugar):
    """Os bytes da foto que o lugar deve ter: a do arquivo de FOTOS ou, com ANTES, a que estava lá; None sem ela."""
    if FOTOS[lugar] == ANTES:
        antes = (db.ler_config(CHAVE_DAS_FOTOS, {}) or {}).get(lugar)
        return base64.b64decode(antes) if antes else None
    with open(os.path.join(PASTA_DAS_FOTOS, FOTOS[lugar]), "rb") as arquivo:
        return arquivo.read()


async def por_as_fotos(bot, lugares, agora=None):
    """
    Põe em cada canal ({nome do lugar: chat_id}) a foto de FOTOS, uma vez por arquivo, e devolve {lugar: estado}. A que estava
    lá antes da 1ª nossa fica guardada no banco. A que o Rafael trocou à mão por cima da nossa não é trocada; o que o Telegram
    recusou tenta de novo da próxima vez que o bot ligar.
    """
    from aiogram.types import BufferedInputFile
    agora, estados = agora or datetime.now(fuso_horario), {}
    for lugar in FOTOS:
        chat, item = lugares.get(lugar), f"{lugar}:foto"
        guardado = (db.ler_config(CHAVE, {}) or {}).get(item) or {}
        foto = _foto_para(lugar) if chat else None
        marca = hashlib.sha256(foto).hexdigest()[:16] if foto else None
        if not foto or guardado.get("marca") == marca:
            continue
        minha = guardado.get("minha")
        try:
            no_ar = getattr(await bot.get_chat(chat), "photo", None)
            if minha and getattr(no_ar, "big_file_unique_id", None) != minha:
                estado = MUDADA_A_MAO
            else:
                if no_ar and not minha and lugar not in (db.ler_config(CHAVE_DAS_FOTOS, {}) or {}):
                    antes = base64.b64encode((await bot.download(no_ar.big_file_id)).read()).decode()

                    def guardar_a_de_antes(dados, lugar=lugar, antes=antes):
                        dados.setdefault(lugar, antes)
                    db.atualizar_config(CHAVE_DAS_FOTOS, guardar_a_de_antes)
                await bot.set_chat_photo(chat, BufferedInputFile(foto, filename="foto.jpg"))
                minha = getattr(getattr(await bot.get_chat(chat), "photo", None), "big_file_unique_id", None)
                estado = POSTA
        except Exception as e:
            logger.error(f"❌ [Apresentação] A foto nova de {item} não entrou: {type(e).__name__}")
            estados[lugar] = RECUSADA
            registro_processos.registrar("bot_mestre", PROCESSO, RECUSADA, item, ok=False)
            continue
        _guardar(item, {"marca": marca, "minha": minha, "em": agora.strftime("%Y-%m-%d %H:%M"), "estado": estado})
        estados[lugar] = estado
        registro_processos.registrar("bot_mestre", PROCESSO, estado, item, ok=estado == POSTA or None)
        logger.info(f"🖼️ [Apresentação] {item}: {estado}.")
    return estados


async def _por_no_alto(bot, chat, texto, teclado, antiga=None):
    """
    Manda a mensagem sem notificar ninguém, fixa e solta a antiga. Devolve o id da nova. A que não deu para fixar sai do
    canal, para não ficar um post solto, e o erro segue para quem chamou.
    """
    nova = await bot.send_message(chat, texto, parse_mode="HTML", reply_markup=teclado, disable_web_page_preview=True,
                                  disable_notification=True)
    try:
        await bot.pin_chat_message(chat_id=chat, message_id=nova.message_id, disable_notification=True)
    except Exception:
        await bot.delete_message(chat_id=chat, message_id=nova.message_id)
        raise
    if antiga:
        try:
            await bot.unpin_chat_message(chat_id=chat, message_id=antiga)
        except Exception as e:
            logger.info(f"📌 [Apresentação] A fixada de antes já não estava lá: {type(e).__name__}")
    return nova.message_id


async def fixar_o_comeco(bot, lugares, teclado_de, agora=None):
    """
    Deixa a mensagem COMECO de cada canal ({nome do lugar: chat_id}) fixada no alto dele, com os botões que o teclado_de(lugar)
    dá, e devolve {lugar: estado} do que mudou. O texto novo entra na mesma mensagem, e a do Viral é trocada antes de o
    Autoexcluir apagar. Com outra mensagem fixada (a do Rafael), nada é posto; a que ele tirou não volta mais.
    """
    agora, estados = agora or datetime.now(fuso_horario), {}
    for lugar in COMECO:
        texto, chat, item = texto_do_comeco(lugar), lugares.get(lugar), f"{lugar}:comeco"
        guardado = (db.ler_config(CHAVE, {}) or {}).get(item) or {}
        if not chat or guardado.get("estado") == TIRADA_A_MAO:
            continue
        minha = guardado.get("mensagem")
        idade = agora - datetime.strptime(guardado["em"], "%Y-%m-%d %H:%M").replace(tzinfo=agora.tzinfo) if minha else None
        velha = bool(minha) and lugar in RENOVA_COM and idade >= RENOVA_COM[lugar]
        novo = dict(guardado)
        try:
            no_alto = getattr(await bot.get_chat(chat), "pinned_message", None)
            no_alto = getattr(no_alto, "message_id", None)
            if no_alto and no_alto != minha:
                estado = OUTRA_FIXADA
            elif minha and not no_alto and not velha:
                estado = TIRADA_A_MAO
            elif not minha or velha:
                novo.update(mensagem=await _por_no_alto(bot, chat, texto, await teclado_de(lugar), minha), texto=texto,
                            em=agora.strftime("%Y-%m-%d %H:%M"))
                estado = RENOVADA if minha else FIXADA
            elif guardado.get("texto") != texto:
                await bot.edit_message_text(texto, chat_id=chat, message_id=minha, parse_mode="HTML",
                                            reply_markup=await teclado_de(lugar), disable_web_page_preview=True)
                novo["texto"], estado = texto, ACERTADA
            else:
                continue
        except Exception as e:
            logger.error(f"❌ [Apresentação] A mensagem fixada de {item} não entrou: {type(e).__name__}")
            estado = RECUSADA
        if estado == guardado.get("estado") and novo == guardado:
            continue   # a mesma recusa ou a mesma outra fixada de ontem: já está no registro
        _guardar(item, dict(novo, estado=estado))
        estados[lugar] = estado
        registro_processos.registrar("bot_mestre", PROCESSO_DO_COMECO, estado, lugar,
                                     ok=False if estado == RECUSADA else None if estado in (OUTRA_FIXADA, TIRADA_A_MAO) else True)
        logger.info(f"📌 [Apresentação] {item}: {estado}.")
    return estados


def guardar_a_indicacao(texto_cifrado, valor_chave):
    """O link de indicação mandado pelo Claude, aberto, conferido e guardado. "" ou o porquê da recusa, sem o dado."""
    from cryptography.fernet import Fernet
    import links_shopee
    dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    link = links_shopee.primeiro_link(str(dados.get("link") or "")) if isinstance(dados, dict) else None
    if not link:
        return "sem um link curto da Shopee"
    guardado = {"link": link, "em": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M")}
    return "" if db.salvar_config(CHAVE_DA_INDICACAO, guardado) else "o link não foi gravado no banco"


def levar_as_de_antes():
    """As fotos que os canais tinham antes das nossas (CHAVE_DAS_FOTOS), num caso, para o Claude as pôr no Drive do Rafael."""
    import casos_robo
    guardadas = db.ler_config(CHAVE_DAS_FOTOS, {}) or {}
    pasta = casos_robo.guardar(None, "fotos-de-antes", "fotos", "as fotos de antes dos canais, para o Claude") if guardadas else None
    for lugar, foto in (guardadas.items() if pasta else ()):
        with open(os.path.join(pasta, f"{lugar}.jpg"), "wb") as arquivo:
            arquivo.write(base64.b64decode(foto))
    print(f"Fotos de antes: {len(guardadas)}")
    _levar_as_de_agora()
    return 0


def _levar_as_de_agora():
    """A foto de agora de cada canal e grupo do Rafael, pelo bot, no tamanho que o Telegram guarda. O log diz só quantas."""
    import urllib.request
    import casos_robo
    from dotenv import load_dotenv
    import registro_admins
    load_dotenv(os.path.join(os.path.expanduser("~"), "shopee", ".env"))
    base = os.getenv("TELEGRAM_TOKEN")

    def pedir(metodo, **dados):
        endereco = f"https://api.telegram.org/bot{base}/{metodo}"
        pedido = urllib.request.Request(endereco, data=json.dumps(dados).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(pedido, timeout=30) as resposta:
            return json.load(resposta)["result"]
    lista, feitas = registro_admins.conversas_do_rafael(), {}
    pasta = casos_robo.guardar(None, "fotos-de-agora", "fotos", "a foto de cada canal e grupo, para o Claude")
    for n, (chat, nome) in enumerate(lista, 1):
        try:
            dados = pedir("getChat", chat_id=int(chat))
            foto = (dados.get("photo") or {}).get("big_file_id")
            if foto:
                caminho = pedir("getFile", file_id=foto)["file_path"]
                with urllib.request.urlopen(f"https://api.telegram.org/file/bot{base}/{caminho}", timeout=60) as resposta, \
                        open(os.path.join(pasta, f"{n:02d}.jpg"), "wb") as arquivo:
                    arquivo.write(resposta.read())
            feitas[f"{n:02d}"] = {"nome": dados.get("title") or nome, "tem_foto": bool(foto)}
        except Exception as e:
            feitas[f"{n:02d}"] = {"nome": str(nome), "erro": type(e).__name__}
    with open(os.path.join(pasta, "lista.json"), "w", encoding="utf-8") as arquivo:
        json.dump(feitas, arquivo, ensure_ascii=False, indent=1)
    print(f"Conversas: {len(feitas)}; com foto: {sum(bool(f.get('tem_foto')) for f in feitas.values())}; "
          f"sem acesso do bot: {sum('erro' in f for f in feitas.values())}")


def main(argumentos):
    if argumentos[:1] == ["fotos-de-antes"]:
        return levar_as_de_antes()
    if len(argumentos) != 2 or argumentos[0] != "guardar":
        print("uso: apresentacao_canais.py guardar TEXTO_CIFRADO")
        return 2
    import registro_privado
    try:
        porque = guardar_a_indicacao(argumentos[1], registro_privado.chave())
    except Exception as e:
        porque = type(e).__name__   # a mensagem de erro pode trazer o dado
    print(f"❌ Recusado: {porque}" if porque else "✅ Link de indicação guardado; entra na mensagem fixada dos canais em até 1 dia.")
    return 1 if porque else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

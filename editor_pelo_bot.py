#!/usr/bin/env python3
"""
O editor pelo bot (P421 1 e P428 1): o vídeo que o Rafael manda solto no privado do bot, editado pelo Claude com a
skill de edição do curso e devolvido em resposta ao vídeo dele. Toda edição é do Claude (a skill fica só no ambiente
dele); o servidor só leva o vídeo e traz o editado, pelo caminho cifrado do edicao_claude.

1. Ele manda o vídeo (ou o arquivo de vídeo) solto no privado, com o pedido na legenda; sem legenda, o Claude edita do
   jeito da skill. O bot pergunta "Editar com o Claude? ✂️", com os botões Editar ✂️ e Não (receber_o_video). O vídeo
   mandado dentro de um fluxo que espera um vídeo (o Criar Postagem) fica com o fluxo: o bot_mestre e os painéis
   tratam antes.
2. No Editar ✂️ (tocar_no_botao), o pedido fica na chave CHAVE. O vídeo de até LIMITE_DO_BOT o bot baixa na hora; o
   maior (o Bot API não baixa), o divulgacao_canal baixa pela conta do Rafael, achando a mensagem dele na conversa com o
   bot pelo tamanho e pela hora (loop_da_conta).
3. A volta de cada minuto do bot_mestre (tarefa) prepara a fonte do Claude (preparar_a_fonte: o lado maior até 1920,
   H.264 e AAC, na posição certa, com a taxa que cabe em TAMANHO_DA_FONTE) e a guarda no caminho do Claude
   (edicao_claude.guardar, tipo VIDEO_DO_RAFAEL, que sempre espera, P422 1), o que chama o Claude na hora (P426 1).
4. O Claude edita pelo pedido, com a skill, vê o vídeo inteiro, corrige e devolve o editado pelo caminho cifrado.
5. A volta seguinte manda o editado em resposta ao vídeo dele e tira o vídeo do caminho do Claude; a fonte fica
   DIAS_DO_AJUSTE dias, para o ajuste.
6. Para mudar algo, ele responde ao editado com o que quer (receber_o_ajuste): o mesmo vídeo vai de novo ao Claude,
   com o pedido novo e os de antes.

Só o Rafael usa (a trava do bot_mestre só deixa ele no privado). O registro tem só rótulos fixos, nunca o pedido: o
texto dele fica só no banco e no pacote cifrado ao Claude. Escolha do Rafael: DECISOES.md, Trabalho com o Claude.

Quem usa: o bot_mestre (roteador, configurar_dependencias e a tarefa de cada minuto) e o divulgacao_canal
(loop_da_conta).
"""
import asyncio
import html
import logging
import os
import shutil
from datetime import datetime, timedelta

import db
import edicao_claude
import registro_processos
import videos
from fuso import fuso_horario

logger = logging.getLogger("Editor_pelo_bot")

bot_instance = None
ADMIN_ID = None

CHAVE = "editor_pelo_bot"
# Fora do repositório, na pasta de trabalho do robô: o vídeo baixado (.bruto) e a fonte preparada (.mp4).
PASTA = os.path.expanduser("~/shopee_video/editor_pelo_bot")
# O Bot API só baixa até 20 MB; o maior vem pela conta do Rafael (o divulgacao_canal).
LIMITE_DO_BOT = 20 * 1024 * 1024
ESPERA_DO_BOT = 180
# O Telegram não manda arquivo maior que 2 GB; e o editado volta com até 10 min (edicao_claude).
MAXIMO_DO_VIDEO = 2000 * 1024 * 1024
DURACAO_MAXIMA = edicao_claude.DURACAO_MAXIMA_DO_RAFAEL
# A fonte que vai ao Claude: o lado maior até 1920 (o editado volta com até 49 MB, e o 4K só pesaria na ida), com a
# taxa que cabe em TAMANHO_DA_FONTE, até TAXA_DA_FONTE. O pacote cifrado vai ao GitHub em pedaços.
LADO_DA_FONTE = 1920
TAXA_DA_FONTE = 8_000_000
TAXA_DO_SOM = 160_000
TAMANHO_DA_FONTE = 300 * 1024 * 1024
ESPERA_DO_PREPARO = 1800
# O disco do servidor não pode lotar: o vídeo só entra com espaço para ele e a fonte, e com o disco abaixo disto.
DISCO_MAXIMO = 0.85
# A fonte fica para o ajuste por estes dias depois da entrega; o pedido sem toque no botão sai depois de um dia. O
# arquivo mexido há menos de ARQUIVO_NOVO a faxina não tira: o vídeo que a conta acabou de baixar ainda não está no
# pedido, e o pela metade de um robô que caiu sai depois de um dia.
DIAS_DO_AJUSTE = 7
ARQUIVO_NOVO = timedelta(minutes=10)
PELA_METADE = timedelta(days=1)
PRAZO_DA_PERGUNTA = timedelta(hours=24)
# A conta do Rafael procura o vídeo de 20 em 20 s; sem achar em uma hora, o pedido falha e o bot avisa.
ESPERA_DA_CONTA = 20
PRAZO_DA_CONTA = timedelta(hours=1)
MENSAGENS_PROCURADAS = 80
DIFERENCA_DA_HORA = 5
TENTATIVAS_DA_ENTREGA = 5

PREFIXO = "editor"
SIM, NAO_QUER = "sim", "nao"

# Os estados de cada pedido.
PERGUNTADO = "perguntado"   # o bot perguntou; esperando o toque
BAIXAR = "baixar"           # o vídeo passa do limite do bot: a conta do Rafael baixa
BAIXADO = "baixado"         # o vídeo está no servidor: falta a fonte
PREPARADO = "preparado"     # a fonte está pronta (o ajuste já nasce assim): falta guardar para o Claude
ESPERANDO = "esperando"     # guardado no caminho do Claude, esperando o editado
ENTREGUE = "entregue"       # o editado foi ao Rafael
RECUSADO = "nao"            # ele tocou no Não, ou não tocou em nada em um dia
FALHOU = "falhou"
FINAIS = (ENTREGUE, RECUSADO, FALHOU)

# O registro de cada passo, só com rótulos fixos (o checkup conta pelo prefixo "edição do Claude: ").
REGISTRO = "shopee_video"
PROCESSO = "edição do Claude: pelo bot"

# Os porquês fixos da falha, que vão ao Rafael e ao registro.
NAO_ACHOU_NA_CONTA = "a sua conta não achou o vídeo na conversa com o bot"
SEM_ESPACO = "o servidor está sem espaço para ele agora"
NAO_ABRE = "o arquivo não abre como vídeo"
LONGO_DEMAIS = "o vídeo passa de 10 min"
SEM_A_FONTE = "a preparação do vídeo não saiu"
SEM_GUARDAR = "o vídeo não foi guardado para o Claude"
SEM_A_ENTREGA = "o editado não foi mandado pelo Telegram"


def configurar_dependencias(bot, scheduler, admin_id):
    """O bot e o Rafael para as mensagens, e a tarefa de cada minuto (preparar, guardar, entregar e a faxina)."""
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id
    scheduler.add_job(tarefa, "interval", minutes=1, id="editor_pelo_bot", replace_existing=True, max_instances=1,
                      coalesce=True)


def roteador():
    """
    O roteador do bot_mestre (incluído por último: os fluxos que esperam um vídeo ficam com ele): o vídeo solto no
    privado, o toque nos botões e a resposta ao editado.
    """
    from aiogram import F, Router
    from aiogram.filters import StateFilter
    router = Router()
    router.message.register(receber_o_video, F.chat.type == "private", F.video | F.document, StateFilter("*"))
    router.callback_query.register(tocar_no_botao, F.data.startswith(f"{PREFIXO}:"))
    router.message.register(receber_o_ajuste, F.chat.type == "private", F.text, F.reply_to_message, StateFilter("*"),
                            responde_a_um_editado)
    return router


# --- Os pedidos (no banco, chave CHAVE) ---

def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(texto):
    try:
        momento = datetime.fromisoformat(str(texto))
    except (TypeError, ValueError):
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=fuso_horario)


def ler_pedidos():
    return [dict(pedido) for pedido in (db.ler_config(CHAVE, {}) or {}).get("pedidos") or []
            if isinstance(pedido, dict) and pedido.get("id")]


def pedido(ident):
    return next((item for item in ler_pedidos() if item["id"] == ident), None)


def _alterar(funcao):
    # A tabela das configurações, caso o divulgacao_canal grave antes de o bot_mestre criá-la.
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")

    def alterar(dados):
        return funcao(dados.setdefault("pedidos", []))
    return db.atualizar_config(CHAVE, alterar, {})


def _mudar(ident, **campos):
    """Muda os campos do pedido no banco, sem apagar o que outro robô gravou no meio. Devolve o pedido mudado."""
    def funcao(pedidos):
        for item in pedidos:
            if item.get("id") == ident:
                item.update(campos)
                return dict(item)
        return None
    return _alterar(funcao)


def _criar(campos, agora=None):
    """Um pedido novo, com o id pela hora (e um número, se a hora já tem um). Devolve o id."""
    base = f"rafael_{_agora(agora):%Y%m%d-%H%M%S}"

    def funcao(pedidos):
        usados = {item.get("id") for item in pedidos}
        ident, numero = base, 1
        while ident in usados:
            numero += 1
            ident = f"{base}-{numero}"
        pedidos.append(dict(campos, id=ident, criado_em=_agora(agora).isoformat()))
        return ident
    return _alterar(funcao)


def _registrar(resultado, detalhe="", ok=None, agora=None):
    registro_processos.registrar(REGISTRO, PROCESSO, resultado, detalhe, ok=ok, agora=agora)


def _caminho_do_bruto(ident):
    return os.path.join(PASTA, f"{edicao_claude.nome_da_pasta(ident)}.bruto")


def _caminho_da_fonte(ident):
    return os.path.join(PASTA, f"{edicao_claude.nome_da_pasta(ident)}.mp4")


def tem_espaco(tamanho):
    """Cabe o vídeo e a fonte dele, sem passar de DISCO_MAXIMO do disco?"""
    os.makedirs(PASTA, exist_ok=True)
    uso = shutil.disk_usage(PASTA)
    precisa = 2 * max(int(tamanho or 0), 0) + TAMANHO_DA_FONTE
    return uso.free > precisa and (uso.used + precisa) / max(uso.total, 1) < DISCO_MAXIMO


# --- O bot: o vídeo solto, os botões e o ajuste ---

def _video_da_mensagem(message):
    """O vídeo da mensagem: o vídeo, ou o arquivo de vídeo (mandado sem compressão). None para o resto."""
    if getattr(message, "video", None):
        return message.video
    documento = getattr(message, "document", None)
    if documento and str(getattr(documento, "mime_type", "") or "").startswith("video/"):
        return documento
    return None


def teclado_da_pergunta(ident):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Editar ✂️", callback_data=f"{PREFIXO}:{SIM}:{ident}"),
        InlineKeyboardButton(text="Não", callback_data=f"{PREFIXO}:{NAO_QUER}:{ident}")]])


def texto_da_pergunta(pedido_escrito):
    if pedido_escrito:
        como = f"O pedido é a legenda: <i>{html.escape(pedido_escrito[:300])}</i>."
    else:
        como = "Sem legenda, o Claude edita do jeito da skill: corta as pausas e põe as legendas da fala."
    return (f"✂️ <b>Editar este vídeo com o Claude?</b>\n{como}\n"
            "O editado chega aqui, em resposta ao seu vídeo. Para mudar algo depois, é só responder ao editado.")


async def receber_o_video(message):
    """O vídeo solto no privado do Rafael: o bot pergunta se é para o Claude editar."""
    if ADMIN_ID is not None and getattr(message.from_user, "id", None) != ADMIN_ID:
        return
    video = _video_da_mensagem(message)
    if not video:
        return
    duracao = int(getattr(video, "duration", 0) or 0)
    tamanho = int(getattr(video, "file_size", 0) or 0)
    if duracao > DURACAO_MAXIMA or tamanho > MAXIMO_DO_VIDEO:
        _registrar("vídeo recusado", LONGO_DEMAIS if duracao > DURACAO_MAXIMA else "o arquivo passa de 2 GB", ok=None)
        await message.reply("✂️ O Claude edita vídeos de até 10 min (o editado volta pelo bot, que só manda até "
                            "50 MB). Mande um trecho menor.")
        return
    legenda = (getattr(message, "caption", None) or "").strip()
    data = getattr(message, "date", None)
    ident = _criar({
        "estado": PERGUNTADO, "mensagem": message.message_id, "arquivo": video.file_id,
        "unico": getattr(video, "file_unique_id", ""), "tamanho": tamanho, "duracao": duracao,
        "largura": int(getattr(video, "width", 0) or 0), "altura": int(getattr(video, "height", 0) or 0),
        "data": data.isoformat() if data else "", "pedido": legenda, "anteriores": []})
    if not ident:
        await message.reply("❌ O pedido não foi guardado (o banco não respondeu). Mande o vídeo de novo.")
        return
    resposta = await message.reply(texto_da_pergunta(legenda), parse_mode="HTML",
                                   reply_markup=teclado_da_pergunta(ident))
    _mudar(ident, pergunta=getattr(resposta, "message_id", None))
    _registrar("vídeo recebido", "pelo bot" if tamanho and tamanho <= LIMITE_DO_BOT else "grande", ok=None)


async def tocar_no_botao(callback):
    """O Editar ✂️ (o vídeo vai ao Claude) ou o Não, na pergunta do vídeo solto."""
    partes = (getattr(callback, "data", "") or "").split(":")
    if len(partes) != 3 or partes[0] != PREFIXO:
        await callback.answer()
        return
    _prefixo, escolha, ident = partes
    atual = pedido(ident)
    if not atual or atual.get("estado") != PERGUNTADO:
        await callback.answer("Este vídeo já foi respondido.")
        return
    if escolha != SIM:
        _mudar(ident, estado=RECUSADO, fim_em=_agora().isoformat())
        await _editar_a_pergunta(callback, "Ok: este vídeo fica sem a edição do Claude.")
        await callback.answer()
        return
    if not tem_espaco(atual.get("tamanho")):
        _mudar(ident, estado=FALHOU, motivo=SEM_ESPACO, fim_em=_agora().isoformat())
        _registrar("não guardado", SEM_ESPACO, ok=False)
        await _editar_a_pergunta(callback, f"❌ Não deu: {SEM_ESPACO}. Tente de novo mais tarde.")
        await callback.answer()
        return
    # O toque responde logo (o Telegram espera a resposta do botão uns segundos); o vídeo baixa depois.
    await callback.answer("Pedido anotado ✂️")
    await _editar_a_pergunta(callback, "✂️ <b>Combinado: o Claude vai editar este vídeo.</b>\nO editado chega aqui, "
                                       "em resposta ao seu vídeo: na hora, se o Claude estiver livre, ou na próxima "
                                       "volta dele.")
    agora = _agora()
    estado = BAIXAR
    tamanho = int(atual.get("tamanho") or 0)
    if tamanho and tamanho <= LIMITE_DO_BOT:
        estado = await _baixar_pelo_bot(atual)
    _mudar(ident, estado=estado, respondido_em=agora.isoformat(),
           **({"bruto": _caminho_do_bruto(ident), "baixado_em": agora.isoformat()} if estado == BAIXADO else {}))


async def _baixar_pelo_bot(atual):
    """O vídeo de até 20 MB, pelo Bot API. BAIXADO, ou BAIXAR (a conta do Rafael tenta) quando não dá."""
    destino = _caminho_do_bruto(atual["id"])
    os.makedirs(PASTA, exist_ok=True)
    try:
        await bot_instance.download(atual["arquivo"], destination=destino + ".parcial", timeout=ESPERA_DO_BOT)
        os.replace(destino + ".parcial", destino)
    except Exception as erro:
        logger.warning(f"⚠️ [Editor pelo bot] O bot não baixou o vídeo: {type(erro).__name__}; a conta tenta.")
        return BAIXAR
    _registrar("baixado", "pelo bot", ok=True)
    return BAIXADO


async def _editar_a_pergunta(callback, texto):
    try:
        await callback.message.edit_text(texto, parse_mode="HTML")
    except Exception as erro:
        logger.warning(f"⚠️ [Editor pelo bot] A pergunta não foi editada: {type(erro).__name__}")


def _pedido_do_editado(mensagem_id):
    """O pedido entregue cujo editado é esta mensagem do bot (None para qualquer outra)."""
    if not mensagem_id:
        return None
    return next((item for item in ler_pedidos()
                 if item.get("estado") == ENTREGUE and item.get("editado_msg") == mensagem_id), None)


def responde_a_um_editado(message):
    """O filtro do ajuste: a resposta do Rafael a um editado entregue (as outras respostas seguem para o bot)."""
    resposta = getattr(message, "reply_to_message", None)
    return bool(resposta) and _pedido_do_editado(getattr(resposta, "message_id", None)) is not None


async def receber_o_ajuste(message):
    """A resposta ao editado com o que mudar: o mesmo vídeo vai de novo ao Claude, com o pedido novo e os de antes."""
    if ADMIN_ID is not None and getattr(message.from_user, "id", None) != ADMIN_ID:
        return
    pai = _pedido_do_editado(getattr(message.reply_to_message, "message_id", None))
    texto = (getattr(message, "text", "") or "").strip()
    if not pai or not texto:
        return
    fonte = pai.get("fonte") or ""
    if not os.path.isfile(fonte):
        await message.reply("❌ O vídeo deste editado já saiu do servidor (fica 7 dias). Mande o vídeo de novo, com o "
                            "pedido na legenda.")
        _registrar("ajuste sem o vídeo", ok=False)
        return
    anteriores = list(pai.get("anteriores") or []) + ([pai["pedido"]] if pai.get("pedido") else [])
    campos = {campo: pai.get(campo) for campo in ("tamanho", "duracao", "largura", "altura")}
    ident = _criar(dict(campos, estado=PREPARADO, mensagem=message.message_id, pedido=texto, anteriores=anteriores,
                        de=pai["id"], fonte=fonte))
    if not ident:
        await message.reply("❌ O ajuste não foi guardado (o banco não respondeu). Responda ao editado de novo.")
        return
    await message.reply("✂️ <b>Ajuste anotado:</b> o Claude refaz este vídeo com o que você pediu, e o novo chega em "
                        "resposta a esta mensagem.", parse_mode="HTML")
    _registrar("ajuste pedido", ok=None)


# --- A conta do Rafael: o vídeo maior que o limite do bot (no divulgacao_canal) ---

async def baixar_pela_conta(client, agora=None):
    """
    Cada pedido em BAIXAR: a mensagem do Rafael na conversa com o bot (a dele, o mesmo tamanho, a mesma hora, até
    DIFERENCA_DA_HORA s), baixada pela conta dele. Devolve quantos baixou. O que não acha fica para a volta seguinte, e
    o bot avisa depois de PRAZO_DA_CONTA.
    """
    pendentes = [item for item in ler_pedidos() if item.get("estado") == BAIXAR]
    if not pendentes:
        return 0
    import conta_reserva   # o número do bot, pelo token do .env
    numero_do_bot = conta_reserva.id_do_bot()
    if not numero_do_bot:
        return 0
    conversa = await client.get_input_entity(numero_do_bot)
    baixados = 0
    for atual in pendentes:
        data = _momento(atual.get("data"))
        tamanho = int(atual.get("tamanho") or 0)
        achada = None
        async for mensagem in client.iter_messages(conversa, limit=MENSAGENS_PROCURADAS):
            arquivo = getattr(mensagem, "file", None)
            if (not getattr(mensagem, "out", False) or not arquivo or not data
                    or int(getattr(arquivo, "size", 0) or 0) != tamanho):
                continue
            if abs((mensagem.date - data).total_seconds()) <= DIFERENCA_DA_HORA:
                achada = mensagem
                break
        if not achada:
            continue
        destino = _caminho_do_bruto(atual["id"])
        os.makedirs(PASTA, exist_ok=True)
        await client.download_media(achada, file=destino + ".parcial")
        os.replace(destino + ".parcial", destino)
        _mudar(atual["id"], estado=BAIXADO, bruto=destino, baixado_em=_agora(agora).isoformat())
        _registrar("baixado", "pela conta", ok=True, agora=agora)
        baixados += 1
    return baixados


async def loop_da_conta(client):
    """No divulgacao_canal: de ESPERA_DA_CONTA em ESPERA_DA_CONTA s, os vídeos grandes que esperam a conta."""
    while True:
        try:
            await baixar_pela_conta(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Editor pelo bot] A conta não baixou o vídeo: {type(erro).__name__}")
        await asyncio.sleep(ESPERA_DA_CONTA)


# --- A fonte do Claude ---

def comando_da_fonte(bruto, destino, duracao):
    """
    O ffmpeg da fonte: o lado maior até LADO_DA_FONTE (o vídeo do celular gira para a posição certa sozinho), H.264 e
    AAC, com a taxa que cabe em TAMANHO_DA_FONTE.
    """
    taxa = int(min(TAXA_DA_FONTE, max(1_000_000, TAMANHO_DA_FONTE * 8 * 0.9 / max(duracao, 1) - TAXA_DO_SOM)))
    escala = (f"scale=w='if(gte(iw,ih),min({LADO_DA_FONTE},iw),-2)':h='if(gte(iw,ih),-2,min({LADO_DA_FONTE},ih))',"
              "scale=trunc(iw/2)*2:trunc(ih/2)*2")
    return ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", bruto, "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", escala, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", str(taxa),
            "-bufsize", str(2 * taxa), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", str(TAXA_DO_SOM), "-ac", "2",
            "-movflags", "+faststart", destino]


async def preparar_a_fonte(bruto, destino):
    """A fonte do Claude a partir do vídeo baixado. "" quando saiu, ou o porquê fixo."""
    duracao = await asyncio.to_thread(videos.duracao, bruto)
    if not duracao:
        return NAO_ABRE
    if duracao > DURACAO_MAXIMA + 1:
        return LONGO_DEMAIS
    provisorio = destino + ".parcial.mp4"
    try:
        processo = await asyncio.create_subprocess_exec(*comando_da_fonte(bruto, provisorio, duracao),
                                                        stdout=asyncio.subprocess.DEVNULL,
                                                        stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        return SEM_A_FONTE
    try:
        await asyncio.wait_for(processo.wait(), timeout=ESPERA_DO_PREPARO)
    except asyncio.TimeoutError:
        processo.kill()
        await processo.wait()
        _apagar(provisorio)
        return SEM_A_FONTE
    if processo.returncode != 0 or not os.path.isfile(provisorio) or not os.path.getsize(provisorio):
        _apagar(provisorio)
        return SEM_A_FONTE
    os.replace(provisorio, destino)
    return ""


def _apagar(caminho):
    try:
        if caminho and os.path.exists(caminho):
            os.remove(caminho)
    except OSError:
        pass


# --- A tarefa de cada minuto ---

async def tarefa(agora=None):
    """Prepara, guarda para o Claude, entrega o editado, avisa o que falhou e faz a faxina. Devolve {estado: quantos}."""
    feitos = {}
    for atual in ler_pedidos():
        estado = atual.get("estado")
        try:
            if estado == BAIXADO:
                resultado = await _preparar(atual, agora)
            elif estado == PREPARADO:
                resultado = await _guardar(atual, agora)
            elif estado == ESPERANDO:
                resultado = await _entregar(atual, agora)
            elif estado == BAIXAR:
                resultado = await _conferir_a_conta(atual, agora)
            elif estado == PERGUNTADO:
                resultado = _conferir_a_pergunta(atual, agora)
            else:
                continue
        except Exception as erro:
            logger.warning(f"⚠️ [Editor pelo bot] O pedido não andou: {type(erro).__name__}")
            continue
        if resultado:
            feitos[resultado] = feitos.get(resultado, 0) + 1
    faxina(agora)
    return feitos


async def _falhar(atual, motivo, agora=None):
    """O pedido que não anda: falhou, com o porquê fixo no registro e na mensagem ao Rafael."""
    _mudar(atual["id"], estado=FALHOU, motivo=motivo, fim_em=_agora(agora).isoformat())
    _registrar("falhou", motivo, ok=False, agora=agora)
    try:
        from aiogram.types import ReplyParameters
        await bot_instance.send_message(
            ADMIN_ID, f"❌ <b>Editor pelo bot:</b> não deu para editar este vídeo: {motivo}. Mande de novo.",
            parse_mode="HTML",
            reply_parameters=ReplyParameters(message_id=atual["mensagem"], allow_sending_without_reply=True)
            if atual.get("mensagem") else None)
    except Exception as erro:
        logger.warning(f"⚠️ [Editor pelo bot] O aviso da falha não saiu: {type(erro).__name__}")
    return FALHOU


async def _preparar(atual, agora=None):
    bruto = atual.get("bruto") or ""
    if not os.path.isfile(bruto):
        return await _falhar(atual, NAO_ABRE, agora)
    fonte = _caminho_da_fonte(atual["id"])
    motivo = await preparar_a_fonte(bruto, fonte)
    _apagar(bruto)
    if motivo:
        return await _falhar(atual, motivo, agora)
    largura, altura = await videos.dimensoes(fonte, timeout=30)
    duracao = await asyncio.to_thread(videos.duracao, fonte)
    atual = _mudar(atual["id"], estado=PREPARADO, fonte=fonte, largura=largura or 0, altura=altura or 0,
                   duracao=round(duracao or 0, 1)) or dict(atual, fonte=fonte)
    _registrar("fonte pronta", ok=True, agora=agora)
    return await _guardar(atual, agora)


async def _guardar(atual, agora=None):
    """A fonte no caminho do Claude (o edicao_claude o chama na hora): ESPERANDO, ou falhou."""
    fonte = atual.get("fonte") or ""
    dados = {"pedido": atual.get("pedido") or "", "pedidos_anteriores": list(atual.get("anteriores") or []),
             "ajuste": bool(atual.get("de")), "duracao": atual.get("duracao"), "largura": atual.get("largura"),
             "altura": atual.get("altura")}
    if not os.path.isfile(fonte) or not await asyncio.to_thread(
            edicao_claude.guardar, atual["id"], edicao_claude.VIDEO_DO_RAFAEL, fonte, None, dados, None, agora):
        return await _falhar(atual, SEM_GUARDAR, agora)
    _mudar(atual["id"], estado=ESPERANDO, guardado_em=_agora(agora).isoformat())
    return ESPERANDO


def legenda_do_editado(atual):
    linhas = ["✂️ <b>Editado pelo Claude</b>"]
    if atual.get("pedido"):
        linhas.append(f"Pedido: <i>{html.escape(str(atual['pedido'])[:400])}</i>")
    linhas.append("Para mudar algo, responda a este vídeo com o que quer.")
    return "\n".join(linhas)


async def _entregar(atual, agora=None):
    """O editado que voltou do Claude, em resposta ao vídeo (ou ao ajuste) do Rafael."""
    caminho = edicao_claude.editado(atual["id"])
    if not caminho:
        return None
    from aiogram.types import FSInputFile, ReplyParameters
    largura, altura = await videos.dimensoes(caminho, timeout=30)
    duracao = await asyncio.to_thread(videos.duracao, caminho)
    try:
        enviado = await bot_instance.send_video(
            ADMIN_ID, video=FSInputFile(caminho), caption=legenda_do_editado(atual), parse_mode="HTML",
            supports_streaming=True, width=largura or None, height=altura or None,
            duration=int(duracao) or None, request_timeout=600,
            reply_parameters=ReplyParameters(message_id=atual["mensagem"], allow_sending_without_reply=True)
            if atual.get("mensagem") else None)
    except Exception as erro:
        tentativas = int(atual.get("tentativas_da_entrega") or 0) + 1
        logger.warning(f"⚠️ [Editor pelo bot] O editado não foi mandado: {type(erro).__name__}")
        if tentativas >= TENTATIVAS_DA_ENTREGA:
            edicao_claude.largar(atual["id"])
            return await _falhar(atual, SEM_A_ENTREGA, agora)
        _mudar(atual["id"], tentativas_da_entrega=tentativas)
        return None
    _mudar(atual["id"], estado=ENTREGUE, editado_msg=getattr(enviado, "message_id", None),
           fim_em=_agora(agora).isoformat())
    edicao_claude.largar(atual["id"])
    _registrar("entregue", "ajuste" if atual.get("de") else "", ok=True, agora=agora)
    return ENTREGUE


async def _conferir_a_conta(atual, agora=None):
    """O vídeo grande que a conta não achou em PRAZO_DA_CONTA: falhou, com o aviso ao Rafael."""
    desde = _momento(atual.get("respondido_em")) or _momento(atual.get("criado_em"))
    if desde and _agora(agora) - desde >= PRAZO_DA_CONTA:
        return await _falhar(atual, NAO_ACHOU_NA_CONTA, agora)
    return None


def _conferir_a_pergunta(atual, agora=None):
    """A pergunta sem toque em PRAZO_DA_PERGUNTA sai, sem aviso (nada foi baixado)."""
    desde = _momento(atual.get("criado_em"))
    if desde and _agora(agora) - desde >= PRAZO_DA_PERGUNTA:
        _mudar(atual["id"], estado=RECUSADO, fim_em=_agora(agora).isoformat())
        return RECUSADO
    return None


def faxina(agora=None):
    """
    Tira do banco os pedidos terminados há DIAS_DO_AJUSTE dias e, da pasta, todo arquivo que nenhum pedido usa mais
    (a fonte de um entregue fica para o ajuste). Devolve quantos arquivos saíram.
    """
    limite = _agora(agora) - timedelta(days=DIAS_DO_AJUSTE)

    def tirar(pedidos):
        ficam = [item for item in pedidos
                 if item.get("estado") not in FINAIS or (_momento(item.get("fim_em")) or _agora(agora)) > limite]
        pedidos[:] = ficam
        return [caminho for item in ficam for caminho in (item.get("bruto"), item.get("fonte")) if caminho]
    em_uso = _alterar(tirar)
    if em_uso is None or not os.path.isdir(PASTA):
        return 0
    em_uso = {os.path.abspath(caminho) for caminho in em_uso}
    saem = 0
    for nome in os.listdir(PASTA):
        caminho = os.path.abspath(os.path.join(PASTA, nome))
        try:
            idade = _agora(agora) - datetime.fromtimestamp(os.path.getmtime(caminho), fuso_horario)
        except OSError:
            continue
        pela_metade = nome.endswith(".parcial") or nome.endswith(".parcial.mp4")
        if caminho in em_uso or idade < ARQUIVO_NOVO or (pela_metade and idade < PELA_METADE):
            continue
        _apagar(caminho)
        saem += 1
    return saem

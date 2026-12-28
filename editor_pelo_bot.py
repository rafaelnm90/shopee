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

Enquanto o vídeo espera o Claude, o bot avisa quem mandou (P430 1, acompanhar), sempre em resposta ao vídeo: o Claude
ainda não pegou o vídeo em ESPERA_DO_AVISO (está na fila: pode estar sem crédito ou editando outro); o Claude começou
(cada vez que ele abre o pacote, o comecei do edicao_claude); o editado não veio PRAZO_DO_EDITADO depois do começo (ele
pode ter parado no meio); e o que o Claude não pôde fazer, com o porquê dele, que acaba o pedido sem o editado ou vai
com o editado, na legenda. Cada aviso sai uma vez.

No privado, só o Rafael (a trava do bot_mestre só deixa ele lá). No grupo dos amigos, desligado desde 27/12/2026 por
pedido dele (EDITA_NO_GRUPO: lá, o Claude só vê os vídeos do robô), o mesmo valia (P429 3) para o
vídeo solto do Rafael e dos amigos liberados, com o grupo ligado no painel: a trava deixa passar o vídeo, o toque no
Editar ✂️ / Não e a resposta a um editado de lá (via_verde); o bot_mestre os trata antes do que fica com as mensagens
soltas dos grupos (receber_no_grupo); só quem mandou o vídeo toca nos botões e pede o ajuste; o vídeo grande a conta
do Rafael baixa do grupo, pela pessoa que mandou; e o editado volta no grupo, em resposta ao vídeo, com a menção. No
grupo, a pergunta traz os tons (Normal, Zoeira, Pack de memes e Aleatório, edicao_claude.TONS; o Pack só com os memes
liberados, P436 3) no lugar do Editar ✂️: o toque num tom é o Editar naquele tom, que vai ao Claude no pacote e vale
também nos ajustes (pedido do Rafael de 20/12/2026, 22:3x).

O registro tem só rótulos fixos, nunca o pedido nem o nome: o texto e a menção ficam só no banco, e o pedido vai no
pacote cifrado ao Claude. Escolha do Rafael: DECISOES.md, Trabalho com o Claude.

Quem usa: o bot_mestre (roteador, via_verde, receber_no_grupo, configurar_dependencias e a tarefa de cada minuto) e o
divulgacao_canal (loop_da_conta).
"""
import asyncio
import html
import logging
import os
import shutil
from datetime import datetime, timedelta

import db
import edicao_claude
import escolhas_da_edicao as escolhas
import registro_processos
import videos
from fuso import fuso_horario
from utils import mencao_do_usuario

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
# A conversa que a sessão da conta não conhece (o grupo dos amigos, P429 3): as conversas da conta são lidas para achá-la,
# no máximo uma vez a cada ESPERA_DAS_CONVERSAS, guardada em _CONVERSAS_LIDAS (na memória do divulgacao_canal).
ESPERA_DAS_CONVERSAS = timedelta(minutes=10)
_CONVERSAS_LIDAS = {}
MENSAGENS_PROCURADAS = 80
DIFERENCA_DA_HORA = 5
TENTATIVAS_DA_ENTREGA = 5
# Os avisos a quem mandou o vídeo enquanto ele espera o Claude (P430 1): na fila, sem o Claude pegar o vídeo em
# ESPERA_DO_AVISO; parado, sem o editado PRAZO_DO_EDITADO depois do começo (a edição de um vídeo curto leva de 15 a 40
# min, e a de um longo pode passar de 1 h). O aviso que o Telegram não manda tenta de novo na volta seguinte, até
# TENTATIVAS_DO_AVISO vezes.
ESPERA_DO_AVISO = timedelta(minutes=30)
PRAZO_DO_EDITADO = timedelta(hours=2)
TENTATIVAS_DO_AVISO = 3
AVISO_NA_FILA = ("⏳ <b>Seu vídeo está na fila do Claude.</b> Ele ainda não pegou o vídeo para editar: pode estar sem "
                 "crédito ou editando outro. Assim que ele começar, eu aviso aqui.")
AVISO_COMECOU = "✂️ <b>O Claude começou a editar este vídeo.</b> O editado chega aqui, em resposta ao vídeo."
AVISO_VOLTOU = "✂️ <b>O Claude voltou a editar este vídeo.</b> O editado chega aqui, em resposta ao vídeo."
AVISO_PAROU = ("⏳ <b>O Claude começou a editar este vídeo, mas o editado ainda não veio.</b> Ele pode ter parado no "
               "meio, sem crédito. O vídeo continua na fila e chega aqui assim que ele terminar.")
AVISOU_A_FILA, AVISOU_O_COMECO, AVISOU_PARADO = "aviso na fila", "aviso do começo", "aviso de parado"

PREFIXO = "editor"
SIM, NAO_QUER = "sim", "nao"
# No grupo dos amigos, os tons (edicao_claude.tons_que_aparecem: o Pack de memes só com os memes liberados, P436 3) são
# o Editar no tom escolhido: o botão manda "tom-<tom>" (pedido do Rafael de 20/12/2026, 22:3x). No privado do Rafael, o
# Editar ✂️ de sempre, e o modo é o sorteado da P435 1.
TOM = "tom-"
# O painel de escolhas da edição no grupo (P440 1, 21/12/2026): cada botão manda "op-<ação>" (escolhas_da_edicao), e o
# Editar assim ✂️ ("op-ok") é o Editar com o tom e as escolhas do painel. Os botões de tom das perguntas de antes seguem
# valendo.
OPCAO = "op-"
# Quem pediu, no id do pedido e no pacote do Claude (nunca o nome): o Rafael ou um amigo do grupo (P429 3).
RAFAEL, AMIGO = "rafael", "amigo"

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
# O vídeo solto mandado no grupo dos amigos (P429 3) ganha a pergunta? Não, desde 27/12/2026, 20h12: lá o Claude só vê os vídeos do robô,
# para ensiná-lo ("eu não quero nem esses"). O do privado dele segue. O que o grupo já tinha pedido termina, e o botão de uma pergunta de
# antes diz que a edição por ali acabou. DECISOES.md, Trabalho com o Claude.
EDITA_NO_GRUPO = False
SEM_A_EDICAO_NO_GRUPO = "A edição de vídeo por aqui acabou. Para pedir um vídeo pronto, use o Quero um vídeo 🎬."

# Os porquês fixos da falha, que vão a quem pediu e ao registro.
NAO_ACHOU_NA_CONTA = "a sua conta não achou o vídeo na conversa com o bot"
NAO_ACHOU_NO_GRUPO = "o vídeo grande não foi achado no grupo"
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
    privado, o toque nos botões (também no grupo dos amigos) e a resposta ao editado. O vídeo e a resposta no grupo
    o bot_mestre trata antes, pelo receber_no_grupo.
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
    """
    Um pedido novo, com o id pela hora (e um número, se a hora já tem um), começando por quem pediu (rafael ou amigo,
    sem o nome). Devolve o id.
    """
    base = f"{campos.get('quem') or RAFAEL}_{_agora(agora):%Y%m%d-%H%M%S}"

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


def teclado_da_pergunta(ident, no_grupo=False, tons=None, feitas=None):
    """
    Os botões da pergunta: no privado, Editar ✂️ e Não; no grupo dos amigos, o painel de escolhas (P440 1), com as
    escolhas feitas até agora, o Editar assim ✂️ e o Não embaixo.
    """
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    nao = f"{PREFIXO}:{NAO_QUER}:{ident}"
    if not no_grupo:
        return InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="Editar ✂️", callback_data=f"{PREFIXO}:{SIM}:{ident}"),
            InlineKeyboardButton(text="Não", callback_data=nao)]])
    return escolhas.teclado(lambda acao: f"{PREFIXO}:{OPCAO}{acao}:{ident}", feitas, tons, nao=nao)


def texto_da_pergunta(pedido_escrito, mencao="", tons=None):
    if pedido_escrito:
        como = f"O pedido é a legenda: <i>{html.escape(pedido_escrito[:300])}</i>."
    else:
        como = "Sem legenda, o Claude edita do jeito da skill: corta as pausas e põe as legendas da fala."
    if mencao:
        if not pedido_escrito:
            como = "Sem pedido escrito, o Claude edita do jeito escolhido nos botões."
        return (f"✂️ {mencao}, <b>editar este vídeo com o Claude? Escolha como:</b>\n{escolhas.COMO_MUDAR}\n"
                f"{escolhas.explicacao()}\n"
                f"{edicao_claude.explicacao_dos_tons(edicao_claude.tons_que_aparecem() if tons is None else tons)}\n"
                f"{como}\n"
                "O editado chega aqui, em resposta ao vídeo. Só quem mandou o vídeo toca nos botões e pede os "
                "ajustes, respondendo ao editado.")
    return (f"✂️ <b>Editar este vídeo com o Claude?</b>\n{como}\n"
            "O editado chega aqui, em resposta ao seu vídeo. Para mudar algo depois, é só responder ao editado.")


def _com_mencao(mencao, texto):
    """No grupo, a mensagem começa pela menção de quem pediu; no privado, fica como está."""
    return f"{mencao}\n{texto}" if mencao else texto


def _chat_da_mensagem(message):
    chat = getattr(message, "chat", None)
    return getattr(chat, "id", None) if chat is not None else ADMIN_ID


def _no_grupo(message):
    chat = getattr(message, "chat", None)
    return chat is not None and getattr(chat, "type", "private") != "private"


async def receber_o_video(message):
    """
    O vídeo solto no privado do Rafael, ou no grupo dos amigos (P429 3): o bot pergunta se é para o Claude editar. No
    grupo, só o vídeo do Rafael e o dos amigos liberados, com o grupo ligado; o de outra pessoa fica como está.
    """
    autor = getattr(getattr(message, "from_user", None), "id", None)
    no_grupo = _no_grupo(message)
    if no_grupo:
        if not pode_no_grupo(message.chat.id, autor):
            return
    elif ADMIN_ID is not None and autor != ADMIN_ID:
        return
    video = _video_da_mensagem(message)
    if not video:
        return
    mencao = mencao_do_usuario(message.from_user) if no_grupo else ""
    duracao = int(getattr(video, "duration", 0) or 0)
    tamanho = int(getattr(video, "file_size", 0) or 0)
    if duracao > DURACAO_MAXIMA or tamanho > MAXIMO_DO_VIDEO:
        _registrar("vídeo recusado", LONGO_DEMAIS if duracao > DURACAO_MAXIMA else "o arquivo passa de 2 GB", ok=None)
        await message.reply(_com_mencao(mencao, "✂️ O Claude edita vídeos de até 10 min (o editado volta pelo bot, "
                                                "que só manda até 50 MB). Mande um trecho menor."), parse_mode="HTML")
        return
    legenda = (getattr(message, "caption", None) or "").strip()
    data = getattr(message, "date", None)
    do_rafael = not no_grupo or (ADMIN_ID is not None and autor == ADMIN_ID)
    ident = _criar({
        "estado": PERGUNTADO, "mensagem": message.message_id, "arquivo": video.file_id,
        "unico": getattr(video, "file_unique_id", ""), "tamanho": tamanho, "duracao": duracao,
        "largura": int(getattr(video, "width", 0) or 0), "altura": int(getattr(video, "height", 0) or 0),
        "data": data.isoformat() if data else "", "pedido": legenda, "anteriores": [],
        "chat": _chat_da_mensagem(message), "autor": autor, "no_grupo": no_grupo, "mencao": mencao,
        "quem": RAFAEL if do_rafael else AMIGO, **({"escolhas": escolhas.novas()} if no_grupo else {})})
    if not ident:
        await message.reply(_com_mencao(mencao, "❌ O pedido não foi guardado (o banco não respondeu). Mande o vídeo "
                                                "de novo."), parse_mode="HTML")
        return
    tons = edicao_claude.tons_que_aparecem() if no_grupo else None
    resposta = await message.reply(texto_da_pergunta(legenda, mencao, tons), parse_mode="HTML",
                                   reply_markup=teclado_da_pergunta(ident, no_grupo, tons, escolhas.novas()))
    _mudar(ident, pergunta=getattr(resposta, "message_id", None))
    detalhe = "pelo bot" if tamanho and tamanho <= LIMITE_DO_BOT else "grande"
    _registrar("vídeo recebido", f"{detalhe}, no grupo" if no_grupo else detalhe, ok=None)


async def tocar_no_botao(callback):
    """
    O Editar ✂️ ou um tom do grupo dos amigos (o vídeo vai ao Claude, no tom escolhido) ou o Não, na pergunta do vídeo
    solto. No grupo, só vale o toque do dono.
    """
    partes = (getattr(callback, "data", "") or "").split(":")
    if len(partes) != 3 or partes[0] != PREFIXO:
        await callback.answer()
        return
    _prefixo, escolha, ident = partes
    tom = escolha[len(TOM):] if escolha.startswith(TOM) else ""
    opcao = escolha[len(OPCAO):] if escolha.startswith(OPCAO) else ""
    if (escolha.startswith(TOM) and tom not in edicao_claude.TONS) or (
            escolha.startswith(OPCAO) and opcao not in escolhas.acoes_validas()):
        await callback.answer()
        return
    atual = pedido(ident)
    if not atual or atual.get("estado") != PERGUNTADO:
        await callback.answer("Este vídeo já foi respondido.")
        return
    # No privado só o Rafael chega aqui (a trava); no grupo, só vale o toque de quem mandou o vídeo.
    if atual.get("no_grupo") and getattr(getattr(callback, "from_user", None), "id", None) != atual.get("autor"):
        await callback.answer("Só quem mandou o vídeo pode responder.", show_alert=True)
        return
    mencao = atual.get("mencao") or ""
    if atual.get("no_grupo") and not EDITA_NO_GRUPO:
        _mudar(ident, estado=RECUSADO, fim_em=_agora().isoformat())
        await _editar_a_pergunta(callback, _com_mencao(mencao, SEM_A_EDICAO_NO_GRUPO))
        await callback.answer()
        return
    feitas = escolhas.normalizar(atual.get("escolhas")) if opcao else None
    if opcao:
        estilo = opcao[len(escolhas.PREFIXO_DO_TOM):] if opcao.startswith(escolhas.PREFIXO_DO_TOM) else ""
        tom = feitas[escolhas.TOM] if opcao == escolhas.EDITAR else estilo
    tons = edicao_claude.tons_que_aparecem() if tom else None
    if tom and tom not in tons:
        # O Pack de uma pergunta de quando os memes estavam liberados (P436 3): nada é editado, e a pergunta fica com os
        # botões de agora (o Pack escolhido volta ao Aleatório), para quem mandou escolher outro tom.
        await callback.answer("O pack de memes não está liberado agora. Escolha outro tom.", show_alert=True)
        feitas = escolhas.normalizar(atual.get("escolhas"))
        if feitas[escolhas.TOM] not in tons:
            feitas[escolhas.TOM] = edicao_claude.TOM_ALEATORIO
        _mudar(ident, escolhas=feitas)
        try:
            await callback.message.edit_text(texto_da_pergunta(atual.get("pedido") or "", mencao, tons),
                                              parse_mode="HTML",
                                              reply_markup=teclado_da_pergunta(ident, True, tons, feitas))
        except Exception as erro:
            logger.warning(f"⚠️ [Editor pelo bot] A pergunta não foi refeita: {type(erro).__name__}")
        return
    if opcao and opcao != escolhas.EDITAR:
        # Uma escolha do painel (P440 1): só os botões mudam; o vídeo espera o Editar assim ✂️.
        feitas = escolhas.aplicar(feitas, opcao)
        _mudar(ident, escolhas=feitas)
        await callback.answer()
        try:
            await callback.message.edit_reply_markup(reply_markup=teclado_da_pergunta(ident, True, None, feitas))
        except Exception as erro:
            logger.warning(f"⚠️ [Editor pelo bot] O painel de escolhas não foi refeito: {type(erro).__name__}")
        return
    if escolha != SIM and not tom:
        _mudar(ident, estado=RECUSADO, fim_em=_agora().isoformat())
        await _editar_a_pergunta(callback, _com_mencao(mencao, "Ok: este vídeo fica sem a edição do Claude."))
        await callback.answer()
        return
    if not tem_espaco(atual.get("tamanho")):
        _mudar(ident, estado=FALHOU, motivo=SEM_ESPACO, fim_em=_agora().isoformat())
        _registrar("não guardado", SEM_ESPACO, ok=False)
        await _editar_a_pergunta(callback, _com_mencao(mencao, f"❌ Não deu: {SEM_ESPACO}. Tente de novo mais tarde."))
        await callback.answer()
        return
    # O toque responde logo (o Telegram espera a resposta do botão uns segundos); o vídeo baixa depois.
    await callback.answer("Pedido anotado ✂️")
    linha_do_tom = f"\nTom escolhido: {edicao_claude.nome_do_tom(tom)}." if tom else ""
    if feitas:
        linha_do_tom += f"\n{escolhas.resumo(feitas)}."
    await _editar_a_pergunta(callback, _com_mencao(
        mencao, "✂️ <b>Combinado: o Claude vai editar este vídeo.</b>" + linha_do_tom
                + "\nO editado chega aqui, em resposta ao vídeo: na hora, se o "
                "Claude estiver livre, ou na próxima volta dele."))
    agora = _agora()
    estado = BAIXAR
    tamanho = int(atual.get("tamanho") or 0)
    if tamanho and tamanho <= LIMITE_DO_BOT:
        estado = await _baixar_pelo_bot(atual)
    _mudar(ident, estado=estado, respondido_em=agora.isoformat(), **({"tom": tom} if tom else {}),
           **({"escolhas": feitas} if feitas else {}),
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


def _pedido_do_editado(chat_id, mensagem_id):
    """
    O pedido entregue cujo editado é esta mensagem do bot, nesta conversa (None para qualquer outra). O número da
    mensagem só vale dentro da conversa: o pedido de antes do grupo, sem a conversa anotada, é do privado do Rafael.
    """
    if not mensagem_id:
        return None
    return next((item for item in ler_pedidos()
                 if item.get("estado") == ENTREGUE and item.get("editado_msg") == mensagem_id
                 and str(item.get("chat", ADMIN_ID)) == str(chat_id)), None)


def responde_a_um_editado(message):
    """O filtro do ajuste: a resposta a um editado entregue nesta conversa (as outras respostas seguem para o bot)."""
    resposta = getattr(message, "reply_to_message", None)
    return bool(resposta) and _pedido_do_editado(_chat_da_mensagem(message),
                                                 getattr(resposta, "message_id", None)) is not None


async def receber_o_ajuste(message):
    """
    A resposta ao editado com o que mudar: o mesmo vídeo vai de novo ao Claude, com o pedido novo e os de antes. No
    grupo, só a resposta de quem mandou o vídeo.
    """
    autor = getattr(getattr(message, "from_user", None), "id", None)
    if not _no_grupo(message) and ADMIN_ID is not None and autor != ADMIN_ID:
        return
    pai = _pedido_do_editado(_chat_da_mensagem(message), getattr(message.reply_to_message, "message_id", None))
    texto = (getattr(message, "text", "") or "").strip()
    if not pai or not texto or (pai.get("no_grupo") and autor != pai.get("autor")):
        return
    mencao = pai.get("mencao") or ""
    fonte = pai.get("fonte") or ""
    if not os.path.isfile(fonte):
        await message.reply(_com_mencao(mencao, "❌ O vídeo deste editado já saiu do servidor (fica 7 dias). Mande o "
                                                "vídeo de novo, com o pedido na legenda."), parse_mode="HTML")
        _registrar("ajuste sem o vídeo", ok=False)
        return
    anteriores = list(pai.get("anteriores") or []) + ([pai["pedido"]] if pai.get("pedido") else [])
    campos = {campo: pai.get(campo) for campo in ("tamanho", "duracao", "largura", "altura", "chat", "autor",
                                                   "no_grupo", "mencao", "quem", "tom", "escolhas")}
    ident = _criar(dict(campos, estado=PREPARADO, mensagem=message.message_id, pedido=texto, anteriores=anteriores,
                        de=pai["id"], fonte=fonte))
    if not ident:
        await message.reply(_com_mencao(mencao, "❌ O ajuste não foi guardado (o banco não respondeu). Responda ao "
                                                "editado de novo."), parse_mode="HTML")
        return
    await message.reply(_com_mencao(mencao, "✂️ <b>Ajuste anotado:</b> o Claude refaz este vídeo com o que você "
                                            "pediu, e o novo chega em resposta a esta mensagem."), parse_mode="HTML")
    _registrar("ajuste pedido", "no grupo" if pai.get("no_grupo") else "", ok=None)


# --- O grupo dos amigos (P429 3) ---

def _config_do_grupo():
    """A chave do grupo dos amigos: o grupo, se está ligado e quem foi liberado (só no bot_mestre)."""
    import amigos_shopee_video
    return amigos_shopee_video.ler()


def no_grupo_dos_amigos(chat_id):
    grupo = _config_do_grupo().get("grupo")
    return grupo is not None and str(chat_id) == str(grupo)


def pode_no_grupo(chat_id, autor):
    """O vídeo desta pessoa no grupo ganha a pergunta (EDITA_NO_GRUPO)? O grupo ligado, e o Rafael ou um amigo liberado."""
    if not EDITA_NO_GRUPO:
        return False
    config = _config_do_grupo()
    grupo = config.get("grupo")
    if grupo is None or str(chat_id) != str(grupo) or not config.get("ligado"):
        return False
    return (ADMIN_ID is not None and str(autor) == str(ADMIN_ID)) or str(autor) in (config.get("liberados") or {})


def via_verde(evento, clique=False):
    """
    O que a trava do bot_mestre deixa passar no grupo dos amigos (P429 3): o vídeo solto, o toque no Editar ✂️ / Não
    e a resposta escrita a um editado entregue ali. Quem pode (o Rafael, os liberados, o dono do vídeo), o
    receber_o_video, o tocar_no_botao e o receber_o_ajuste conferem.
    """
    # A trava passa por aqui em toda mensagem de grupo: um erro do editor não pode parar os outros grupos.
    try:
        base = getattr(evento, "message", None) if clique else evento
        chat = getattr(base, "chat", None)
        if chat is None or getattr(chat, "type", "private") == "private" or not no_grupo_dos_amigos(chat.id):
            return False
        if clique:
            return str(getattr(evento, "data", "") or "").startswith(f"{PREFIXO}:")
        if not EDITA_NO_GRUPO:
            return False
        if _video_da_mensagem(evento) is not None:
            return True
        return bool(getattr(evento, "text", None)) and responde_a_um_editado(evento)
    except Exception as erro:
        logger.warning(f"⚠️ [Editor pelo bot] A via verde do grupo não respondeu: {type(erro).__name__}")
        return False


def mensagem_do_grupo(message):
    """O filtro do handler do bot_mestre no grupo dos amigos: o vídeo solto e a resposta escrita a um editado."""
    return via_verde(message, False)


async def receber_no_grupo(message):
    """No grupo dos amigos: o vídeo solto vai à pergunta, e a resposta a um editado é o ajuste."""
    if _video_da_mensagem(message) is not None:
        await receber_o_video(message)
    else:
        await receber_o_ajuste(message)


# --- A conta do Rafael: o vídeo maior que o limite do bot (no divulgacao_canal) ---

async def _conversa_do_pedido(client, atual, conversas):
    """
    Onde a conta procura o vídeo: no privado, a conversa com o bot; no grupo dos amigos, o grupo (o número do Bot API
    serve ao Telethon; sem ele na memória da sessão, as conversas da conta são lidas uma vez). None quando não acha.
    """
    if atual.get("no_grupo"):
        chave = int(atual.get("chat") or 0)
    else:
        import conta_reserva   # o número do bot, pelo token do .env
        chave = conta_reserva.id_do_bot()
    if not chave:
        return None
    if chave not in conversas:
        try:
            conversas[chave] = await client.get_input_entity(chave)
        except ValueError:
            conversas[chave] = None
            # Ler todas as conversas da conta pesa: no máximo uma vez a cada ESPERA_DAS_CONVERSAS por conversa.
            agora = _agora()
            ultima = _CONVERSAS_LIDAS.get(chave)
            if ultima is None or agora - ultima >= ESPERA_DAS_CONVERSAS:
                _CONVERSAS_LIDAS[chave] = agora
                await client.get_dialogs()
                try:
                    conversas[chave] = await client.get_input_entity(chave)
                except ValueError:
                    pass
    return conversas[chave]


def _e_a_mensagem(mensagem, atual):
    """A mensagem é o vídeo do pedido? De quem pediu (no privado, a da conta), o mesmo tamanho e a mesma hora."""
    data = _momento(atual.get("data"))
    arquivo = getattr(mensagem, "file", None)
    if not arquivo or not data or int(getattr(arquivo, "size", 0) or 0) != int(atual.get("tamanho") or 0):
        return False
    if atual.get("no_grupo"):
        de_quem_pediu = str(getattr(mensagem, "sender_id", None)) == str(atual.get("autor"))
    else:
        de_quem_pediu = bool(getattr(mensagem, "out", False))
    return de_quem_pediu and abs((mensagem.date - data).total_seconds()) <= DIFERENCA_DA_HORA


async def baixar_pela_conta(client, agora=None):
    """
    Cada pedido em BAIXAR: a mensagem de quem pediu, com o mesmo tamanho e a mesma hora (até DIFERENCA_DA_HORA s), na
    conversa com o bot (o Rafael) ou no grupo dos amigos (o Rafael ou o amigo, P429 3), baixada pela conta do Rafael.
    Devolve quantos baixou. O que não acha fica para a volta seguinte, e o bot avisa depois de PRAZO_DA_CONTA.
    """
    pendentes = [item for item in ler_pedidos() if item.get("estado") == BAIXAR]
    if not pendentes:
        return 0
    conversas, baixados = {}, 0
    for atual in pendentes:
        conversa = await _conversa_do_pedido(client, atual, conversas)
        if conversa is None:
            continue
        achada = None
        async for mensagem in client.iter_messages(conversa, limit=MENSAGENS_PROCURADAS):
            if _e_a_mensagem(mensagem, atual):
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
                resultado = await acompanhar(atual, agora)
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


def _destino(atual):
    """A conversa do pedido: o grupo dos amigos ou o privado do Rafael."""
    return atual.get("chat") or ADMIN_ID


async def _falhar(atual, motivo, agora=None):
    """O pedido que não anda: falhou, com o porquê fixo no registro e na mensagem a quem pediu, onde ele pediu."""
    _mudar(atual["id"], estado=FALHOU, motivo=motivo, fim_em=_agora(agora).isoformat())
    _registrar("falhou", motivo, ok=False, agora=agora)
    try:
        from aiogram.types import ReplyParameters
        await bot_instance.send_message(
            _destino(atual), _com_mencao(atual.get("mencao") or "", f"❌ <b>Editor pelo bot:</b> não deu para editar "
                                                                    f"este vídeo: {motivo}. Mande de novo."),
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
    # Quem pediu vai como rafael ou amigo, e no_grupo diz onde o editado chega (nunca o nome).
    dados = {"pedido": atual.get("pedido") or "", "pedidos_anteriores": list(atual.get("anteriores") or []),
             "ajuste": bool(atual.get("de")), "duracao": atual.get("duracao"), "largura": atual.get("largura"),
             "altura": atual.get("altura"), "quem": atual.get("quem") or RAFAEL,
             "no_grupo": bool(atual.get("no_grupo"))}
    if atual.get("tom"):
        # O tom escolhido nos botões do grupo dos amigos: o Claude edita nele, no lugar do modo sorteado (P435 1).
        dados["tom"] = atual["tom"]
    if atual.get("escolhas"):
        # As escolhas do painel do grupo (P440 1): a legenda, a narração, a música e a fala original.
        dados["escolhas"] = escolhas.para_o_claude(atual["escolhas"])
    if not os.path.isfile(fonte) or not await asyncio.to_thread(
            edicao_claude.guardar, atual["id"], edicao_claude.VIDEO_DO_RAFAEL, fonte, None, dados, None, agora):
        return await _falhar(atual, SEM_GUARDAR, agora)
    _mudar(atual["id"], estado=ESPERANDO, guardado_em=_agora(agora).isoformat())
    return ESPERANDO


def legenda_do_editado(atual, aviso=""):
    """A legenda do editado; com o que o Claude não pôde fazer do pedido, o porquê dele (P430 1)."""
    mencao = atual.get("mencao") or ""
    linhas = ["✂️ <b>Editado pelo Claude</b>" + (f" para {mencao}" if mencao else "")]
    if atual.get("pedido"):
        linhas.append(f"Pedido: <i>{html.escape(str(atual['pedido'])[:400])}</i>")
    if edicao_claude.nome_do_tom(atual.get("tom")):
        linhas.append(f"Tom: {edicao_claude.nome_do_tom(atual.get('tom'))}")
    if atual.get("escolhas"):
        linhas.append(escolhas.resumo(atual["escolhas"]))
    if aviso:
        linhas.append(f"O que não deu: <i>{html.escape(aviso[:300])}</i>")
    if atual.get("no_grupo"):
        linhas.append("Para mudar algo, quem mandou o vídeo responde a este vídeo com o que quer.")
    else:
        linhas.append("Para mudar algo, responda a este vídeo com o que quer.")
    return "\n".join(linhas)


async def _entregar(atual, agora=None):
    """O editado que voltou do Claude, em resposta ao vídeo (ou ao ajuste) de quem pediu, onde ele pediu."""
    caminho = edicao_claude.editado(atual["id"])
    if not caminho:
        return None
    from aiogram.types import FSInputFile, ReplyParameters
    aviso = edicao_claude.aviso_do_claude(atual["id"])
    try:
        enviado = await bot_instance.send_video(
            _destino(atual), video=FSInputFile(caminho), caption=legenda_do_editado(atual, aviso), parse_mode="HTML",
            supports_streaming=True, request_timeout=600,
            reply_parameters=ReplyParameters(message_id=atual["mensagem"], allow_sending_without_reply=True)
            if atual.get("mensagem") else None, **await videos.para_o_telegram(caminho))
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
    detalhe = ", ".join(rotulo for rotulo, vale in (("ajuste", atual.get("de")), ("no grupo", atual.get("no_grupo")))
                        if vale)
    _registrar("entregue", detalhe, ok=True, agora=agora)
    return ENTREGUE


async def _avisar(atual, texto):
    """Um aviso a quem pediu, em resposta ao vídeo (ou ao ajuste), onde ele pediu. True quando saiu."""
    try:
        from aiogram.types import ReplyParameters
        await bot_instance.send_message(
            _destino(atual), _com_mencao(atual.get("mencao") or "", texto), parse_mode="HTML",
            reply_parameters=ReplyParameters(message_id=atual["mensagem"], allow_sending_without_reply=True)
            if atual.get("mensagem") else None)
    except Exception as erro:
        logger.warning(f"⚠️ [Editor pelo bot] O aviso não saiu: {type(erro).__name__}")
        return False
    return True


async def _avisar_uma_vez(atual, campo, valor, texto, rotulo, agora=None):
    """
    O aviso que sai uma vez: anotado no campo do pedido quando sai. O que o Telegram não manda tenta de novo na volta
    seguinte, até TENTATIVAS_DO_AVISO vezes, e depois fica como avisado (sem repetir para sempre).
    """
    if await _avisar(atual, texto):
        _mudar(atual["id"], **{campo: valor, "falhas_do_aviso": 0})
        _registrar(rotulo, "no grupo" if atual.get("no_grupo") else "", ok=True, agora=agora)
        return rotulo
    falhas = int(atual.get("falhas_do_aviso") or 0) + 1
    if falhas >= TENTATIVAS_DO_AVISO:
        _mudar(atual["id"], **{campo: valor, "falhas_do_aviso": 0})
        _registrar(rotulo, "não saiu", ok=False, agora=agora)
    else:
        _mudar(atual["id"], falhas_do_aviso=falhas)
    return None


async def _sem_o_pedido(atual, porque, agora=None):
    """O que o Claude não pôde fazer (P430 1): o pedido acaba sem o editado, e quem pediu recebe o porquê dele."""
    await _avisar(atual, f"❌ <b>O Claude não pôde fazer este pedido:</b> {html.escape(porque[:500])}\nPara tentar com "
                         f"outro pedido, mande o vídeo de novo, com o pedido na legenda.")
    edicao_claude.largar(atual["id"])
    _mudar(atual["id"], estado=FALHOU, motivo=edicao_claude.NAO_DEU, fim_em=_agora(agora).isoformat())
    _registrar("não deu", "no grupo" if atual.get("no_grupo") else "", ok=None, agora=agora)
    return FALHOU


async def acompanhar(atual, agora=None):
    """
    O pedido no caminho do Claude: o editado vai a quem pediu, e o que o Claude não pôde fazer acaba o pedido com o
    porquê. Enquanto espera, os avisos da P430 1, cada um uma vez: na fila (ESPERA_DO_AVISO sem o Claude pegar o vídeo),
    o começo (cada vez que ele abre o pacote; da 2ª em diante, que ele voltou) e o parado (PRAZO_DO_EDITADO depois do
    começo, sem o editado).
    """
    ident = atual["id"]
    if edicao_claude.editado(ident):
        return await _entregar(atual, agora)
    porque = edicao_claude.nao_deu(ident)
    if porque:
        return await _sem_o_pedido(atual, porque, agora)
    momento = _agora(agora)
    comecado = edicao_claude.comecado_em(ident)
    if comecado:
        marca = comecado.isoformat()
        if atual.get("avisado_comeco") != marca:
            texto = AVISO_VOLTOU if atual.get("avisado_comeco") else AVISO_COMECOU
            return await _avisar_uma_vez(atual, "avisado_comeco", marca, texto, AVISOU_O_COMECO, agora)
        if momento - comecado >= PRAZO_DO_EDITADO and atual.get("avisado_parou") != marca:
            return await _avisar_uma_vez(atual, "avisado_parou", marca, AVISO_PAROU, AVISOU_PARADO, agora)
        return None
    desde = _momento(atual.get("guardado_em"))
    if desde and momento - desde >= ESPERA_DO_AVISO and not atual.get("avisado_fila"):
        return await _avisar_uma_vez(atual, "avisado_fila", momento.isoformat(), AVISO_NA_FILA, AVISOU_A_FILA, agora)
    return None


async def _conferir_a_conta(atual, agora=None):
    """O vídeo grande que a conta não achou em PRAZO_DA_CONTA: falhou, com o aviso a quem pediu."""
    desde = _momento(atual.get("respondido_em")) or _momento(atual.get("criado_em"))
    if desde and _agora(agora) - desde >= PRAZO_DA_CONTA:
        return await _falhar(atual, NAO_ACHOU_NO_GRUPO if atual.get("no_grupo") else NAO_ACHOU_NA_CONTA, agora)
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

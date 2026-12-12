"""
Os destinos do Espelhador em que a conta perdeu a permissão de postar, e as rotas que pausam
por isso. Decisão do Rafael (P384 1, 12/12/2026): DECISOES.md, Espelhador de canais.

- O motor_userbot marca o destino na 1ª recusa por falta de permissão (`recusou`) e continua
  tentando postar, como sempre (3 tentativas por vídeo). Um envio bom ao destino tira a marca
  (`postou`).
- Com DIAS_ATE_PAUSAR dias de recusas sem nenhum envio bom, a recusa seguinte pausa as rotas
  desse destino (`pausadas`): elas não capturam nem enviam, e os vídeos que esperavam na fila
  delas saem sem ir ao ar.
- O bot_mestre avisa uma vez no privado do Rafael, quando o destino pausa
  (`pendentes_de_aviso`, `marcar_avisados`).
- Pausado, o destino é conferido uma vez por dia pelo motor, só lendo as permissões da conta
  nele (`para_conferir`, `permissoes_deixam_postar`, `conferida`): com a permissão de volta, a
  marca sai e as rotas voltam sozinhas.
- O destino que nenhuma rota usa mais (a rota saiu do painel ou trocou de destino) perde a
  marca (`esquecer_fora_da_lista`).

A marca é do destino, e não da rota, porque a permissão é da conta no destino: renomear a rota
não zera a contagem, e as rotas que mandam ao mesmo destino pausam e voltam juntas. Fica numa
chave própria da tabela configuracoes, e não nas rotas, porque o painel regrava as rotas
inteiras ao editar e apagaria a marca (como o alvos_sem_acesso da divulgação).
Formato: {destino: {"desde": "AAAA-MM-DD HH:MM:SS", "motivo": "...", "pausada_em":
"AAAA-MM-DD HH:MM:SS", "conferida_em": "AAAA-MM-DD", "avisado": bool}}.
"""
from datetime import datetime, timedelta

import db

CHAVE = "espelhador_sem_permissao"
DIAS_ATE_PAUSAR = 7
FORMATO = "%Y-%m-%d %H:%M:%S"

# Os erros do Telegram que querem dizer que a conta não pode postar no destino (pelo nome da
# classe, que não muda entre as versões do Telethon como o módulo dela).
ERROS_DE_PERMISSAO = {
    "ChatWriteForbiddenError", "ChatAdminRequiredError", "ChannelPrivateError", "UserBannedInChannelError",
    "ChatSendMediaForbiddenError", "ChatSendVideosForbiddenError", "ChatSendPlainForbiddenError",
    "ChatRestrictedError", "ChatGuestSendForbiddenError",
}

# Os passos do envio do motor_userbot em que o erro é do destino: o mesmo erro lendo a origem
# (a conta fora do canal vigiado) não diz nada da permissão no destino.
PASSOS_NO_DESTINO = ("achar o destino", "enviar ao destino")

# Os direitos que, tirados da conta (ou de todos os membros), impedem o post de um vídeo com legenda.
DIREITOS_DO_POST = ("view_messages", "send_messages", "send_media", "send_videos")

# Os resultados de recusou().
MARCADA = "marcada"        # a 1ª recusa: a contagem dos 7 dias começa
SEGUINDO = "seguindo"      # recusa dentro dos 7 dias: o vídeo segue nas 3 tentativas de sempre
PAUSOU = "pausou"          # esta recusa pausou as rotas do destino
JA_PAUSADA = "já pausada"


def ler():
    return db.ler_config(CHAVE, {}) or {}


def sem_permissao(erro, passo):
    """True se o erro do envio, no passo dado, é a falta de permissão de postar no destino."""
    return passo in PASSOS_NO_DESTINO and any(
        classe.__name__ in ERROS_DE_PERMISSAO for classe in type(erro).__mro__)


def recusou(destino, motivo, agora=None):
    """
    Anota uma recusa por falta de permissão no destino. Devolve MARCADA, SEGUINDO, PAUSOU ou
    JA_PAUSADA. Pausa só numa recusa, nunca sozinha: sem vídeo para mandar, nada mostra que a
    permissão continua faltando.
    """
    destino = str(destino)
    momento = agora or datetime.now()

    def alterar(dados):
        info = dados.get(destino)
        if not info:
            dados[destino] = {"desde": momento.strftime(FORMATO), "motivo": str(motivo)}
            return MARCADA
        if info.get("pausada_em"):
            return JA_PAUSADA
        info["motivo"] = str(motivo)
        try:
            desde = datetime.strptime(info["desde"], FORMATO)
        except (KeyError, ValueError):
            info["desde"] = momento.strftime(FORMATO)
            return SEGUINDO
        if momento - desde < timedelta(days=DIAS_ATE_PAUSAR):
            return SEGUINDO
        info["pausada_em"] = momento.strftime(FORMATO)
        # A 1ª conferência é no dia seguinte: no dia da pausa, a recusa acabou de acontecer.
        info["conferida_em"] = momento.strftime("%Y-%m-%d")
        info["avisado"] = False
        return PAUSOU

    return db.atualizar_config(CHAVE, alterar)


def postou(destino):
    """Um envio bom ao destino tira a marca. True se ele estava marcado."""
    destino = str(destino)
    if destino not in ler():
        return False
    return bool(db.atualizar_config(CHAVE, lambda dados: dados.pop(destino, None) is not None))


def pausadas(rotas):
    """Os nomes das rotas, entre as dadas, cujo destino está pausado."""
    pausados = {destino for destino, info in ler().items() if info.get("pausada_em")}
    return {str(r.get("nome")) for r in rotas if str(r.get("destino")) in pausados}


def para_conferir(hoje):
    """Os destinos pausados que ainda não foram conferidos hoje (AAAA-MM-DD)."""
    return [destino for destino, info in ler().items()
            if info.get("pausada_em") and info.get("conferida_em") != hoje]


def conferida(destino, pode, hoje):
    """
    A conferência do dia de um destino pausado. Com a permissão de volta (pode), a marca sai e
    as rotas voltam sozinhas: devolve True. Sem ela, anota o dia e devolve False.
    """
    destino = str(destino)

    def alterar(dados):
        if destino not in dados:
            return False
        if pode:
            dados.pop(destino)
            return True
        dados[destino]["conferida_em"] = hoje
        return False

    return bool(db.atualizar_config(CHAVE, alterar))


def permissoes_deixam_postar(entidade, permissoes):
    """
    Pelas permissões da conta no destino (client.get_permissions(entidade, "me")), só lendo:
    True se ela consegue postar um vídeo com legenda. No canal, só o dono ou o admin com
    "publicar mensagens"; no grupo, o membro que não saiu, sem o envio tirado dele nem de
    todos os membros (o dono que fecha o envio do grupo).
    """
    if getattr(permissoes, "is_creator", False):
        return True
    if getattr(permissoes, "has_left", False):
        return False
    participante = getattr(permissoes, "participant", None)
    if getattr(entidade, "broadcast", False):
        direitos = getattr(participante, "admin_rights", None)
        return bool(getattr(permissoes, "is_admin", False) and getattr(direitos, "post_messages", False))
    if getattr(permissoes, "is_admin", False):
        return True
    for proibidos in (getattr(entidade, "default_banned_rights", None), getattr(participante, "banned_rights", None)):
        if proibidos is not None and any(getattr(proibidos, direito, False) for direito in DIREITOS_DO_POST):
            return False
    return True


def pendentes_de_aviso():
    """{destino: info} dos destinos pausados que o Rafael ainda não recebeu no privado."""
    return {destino: info for destino, info in ler().items() if info.get("pausada_em") and not info.get("avisado")}


def marcar_avisados(destinos):
    def alterar(dados):
        for destino in destinos:
            if destino in dados:
                dados[destino]["avisado"] = True
    db.atualizar_config(CHAVE, alterar)


def esquecer_fora_da_lista(rotas):
    """Tira a marca do destino que nenhuma rota usa mais. Devolve quantas saíram."""
    usados = {str(r.get("destino")) for r in rotas}
    if not set(ler()) - usados:
        return 0

    def alterar(dados):
        fora = [destino for destino in dados if destino not in usados]
        for destino in fora:
            dados.pop(destino)
        return len(fora)

    return db.atualizar_config(CHAVE, alterar) or 0

"""
A verificação semanal das mensagens dos membros no Grupo Público (pedido do Rafael:
DECISOES.md, Trabalho com o Claude). Toda segunda às 07:47 a conta principal, no
divulgacao_canal, lê as mensagens dos últimos 7 dias no grupo. O que pode ser contra
as regras gerais vai no privado do Rafael, com quem postou, o link da mensagem, a
regra e o motivo. Só avisa: esta verificação não apaga nem responde nada no grupo. O
convite de outro grupo e o link que não é da Shopee já saem na hora, pelo bot
(propaganda_publico.py, P450 1), que usa a mesma regra dos links daqui (regra_do_link).

Regras gerais (escolha do Rafael, 23/10/2026), numeradas em REGRAS. Link que não é
da Shopee, convite de outro grupo ou canal e a mesma mensagem repetida saem sem IA;
ofensa, golpe e conteúdo adulto ou ilegal, a IA julga em lotes. Mensagens de bots,
dos admins do grupo e da própria conta ficam de fora.

No banco (chave moderacao_publico) e no log público, só números: quantas mensagens,
quantas conferidas, quantas suspeitas por regra. Nomes e textos só no privado.
"""
import asyncio
import json
import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import avisar_rafael
import db
import links_grupos
import links_shopee
import registro_processos
from api_gemini import gerar_texto_gemini

logger = logging.getLogger(__name__)

REGRAS = {
    1: "ofensa, xingamento ou briga",
    2: "golpe ou fraude",
    3: "conteúdo adulto ou ilegal",
    4: "divulgação de outros grupos ou canais",
    5: "link que não é da Shopee",
    6: "mensagem repetida (flood)",
}
CHAVE = "moderacao_publico"
DIA_DA_SEMANA, HORA = "mon", (7, 47)
DIAS = 7
# Mensagens por pedido à IA, e quanto de cada uma ela lê.
LOTE, TAMANHO_DA_MENSAGEM = 40, 500
# A mesma mensagem da mesma pessoa a partir desta vez na semana é flood.
REPETICOES_DO_FLOOD = 3
MAXIMO_NO_AVISO = 30
TAMANHO_DO_AVISO = 3900

LINK = re.compile(r"(?:https?://|www\.)\S+|\b(?:t\.me|telegram\.me|telegram\.dog|wa\.me|chat\.whatsapp\.com)/\S+",
                  re.IGNORECASE)
CONVITE = re.compile(r"\b(?:t\.me|telegram\.me|telegram\.dog|wa\.me|chat\.whatsapp\.com)/", re.IGNORECASE)
# O canal, o grupo ou o convite dentro de um link do Telegram: t.me/nome, t.me/nome/123, t.me/+codigo.
_NO_TELEGRAM = re.compile(r"(?:t\.me|telegram\.me|telegram\.dog)/(?:joinchat/|\+|s/)?([\w-]+)", re.IGNORECASE)
CONVITE_DE_FORA, LINK_DE_FORA = "convite de outro grupo ou canal", "link que não é da Shopee"
# Os canais e grupos do Rafael de sempre; os outros em que ele é dono ou administrador vêm do registro dos
# administradores (meus_enderecos). O convite para um deles não é propaganda dos outros.
CANAIS_DO_RAFAEL = frozenset({"shopee_video_afiliado", "acervo_viral_shopee", "grupopublicoafiliados",
                              "centraldeachadinhosvip"})
# Os links que o Rafael devolveu ao grupo (propaganda_publico.py): não quebram mais a regra.
CHAVE_DOS_LIBERADOS = "links_liberados_publico"

PROMPT = """Você é moderador de um grupo de afiliados da Shopee no Telegram. As regras do grupo:
1) sem ofensa, xingamento ou briga;
2) sem golpe ou fraude (promessa de dinheiro fácil, pedido de pagamento ou de dados, link suspeito);
3) sem conteúdo adulto ou ilegal.
Divulgar produtos da Shopee com link é o normal do grupo e não quebra regra.
Abaixo, as mensagens dos membros, cada uma com o número entre colchetes.
Responda só com um JSON: uma lista de {{"id": número, "regra": 1, 2 ou 3, "motivo": "até 80 caracteres"}}
com as mensagens que quebram alguma regra; [] se nenhuma quebra.

{mensagens}"""


def meus_enderecos():
    """
    Os @ e os códigos de convite dos canais e grupos do Rafael, em minúsculas: os de CANAIS_DO_RAFAEL e os do registro
    dos administradores, com o @ e o convite que as contas dos robôs guardaram deles (links_grupos).
    """
    enderecos = set(CANAIS_DO_RAFAEL)
    try:
        with db.conexao() as conexao:
            grupos = [str(linha[0]) for linha in conexao.execute("SELECT DISTINCT chat_id FROM admins_grupos")]
    except Exception:
        grupos = []
    guardados = links_grupos.ler_todos() if grupos else {}
    for chat_id in grupos:
        dados = guardados.get(chat_id) or {}
        if dados.get("usuario"):
            enderecos.add(dados["usuario"].lower())
        convite = _NO_TELEGRAM.search(dados.get("convite") or "")
        if convite:
            enderecos.add(convite[1].lower())
    return enderecos


def sem_enfeite(link):
    """O link para comparar: sem o protocolo, o www, a barra do fim e a pontuação da frase, em minúsculas no endereço."""
    link = re.sub(r"^https?://", "", str(link or "").strip().rstrip(".,;:!?)]}'\"»…"), flags=re.IGNORECASE)
    host, barra, resto = re.sub(r"^www\.", "", link, flags=re.IGNORECASE).partition("/")
    return (host.lower() + barra + resto).rstrip("/")


def liberados():
    """Os links que o Rafael devolveu ao grupo, como o sem_enfeite os deixa."""
    return set(db.ler_config(CHAVE_DOS_LIBERADOS, []) or [])


def e_da_shopee(link):
    host = urlsplit(link if "://" in link else f"https://{link}").netloc.lower().split(":")[0]
    return host == "shopee.com.br" or host.endswith(".shopee.com.br") or host in links_shopee.ENCURTADORES


def regra_do_link(link, meus=CANAIS_DO_RAFAEL, livres=frozenset(), so_convites=False):
    """
    A regra 4 ou 5 que o link quebra, ou None: o da Shopee nunca, o convite de um canal do Rafael também não, nem o que
    ele já devolveu ao grupo (livres). so_convites: no tópico em que o link de outro site é o uso normal (o Baixador e o
    envio dos vídeos, que aceita o TikTok), só o convite conta.
    """
    if e_da_shopee(link) or sem_enfeite(link) in livres:
        return None
    if CONVITE.search(link):
        dentro = _NO_TELEGRAM.search(link)
        nome = dentro[1].lower() if dentro else ""
        if nome == "c":
            # O t.me/c/<número>/<mensagem> só abre para quem já está no grupo: não convida ninguém.
            return None
        return None if nome and nome in meus else (4, CONVITE_DE_FORA)
    return None if so_convites else (5, LINK_DE_FORA)


def regra_sem_ia(texto, meus=CANAIS_DO_RAFAEL, livres=frozenset(), so_convites=False):
    """A regra 4 ou 5 quebrada por um link da mensagem, ou None."""
    for link in LINK.findall(texto or ""):
        quebra = regra_do_link(link, meus, livres, so_convites)
        if quebra:
            return quebra
    return None


def _normal(texto):
    return " ".join((texto or "").split()).casefold()


def topicos_de_links():
    """Os tópicos do Grupo Público em que o link de outro site é o uso normal: o Baixador e o de envio dos vídeos."""
    import faxina_baixador
    envio = (db.ler_config("submissao_config", {}) or {}).get("topico_envio")
    return {str(faxina_baixador.TOPICO_DOWNLOADER)} | ({str(envio)} if envio else set())


def suspeitas_sem_ia(mensagens, meus=CANAIS_DO_RAFAEL, livres=frozenset(), topicos=frozenset()):
    """
    {id: (regra, motivo)} dos links fora da regra e das mensagens repetidas (flood). topicos: os de topicos_de_links,
    em que só o convite conta.
    """
    suspeitas = {}
    vezes = defaultdict(list)
    for m in mensagens:
        quebra = regra_sem_ia(m["texto"], meus, livres, str(m.get("topico")) in topicos)
        if quebra:
            suspeitas[m["id"]] = quebra
        vezes[(m["autor_id"], _normal(m["texto"]))].append(m["id"])
    for ids in vezes.values():
        for id_msg in ids[REPETICOES_DO_FLOOD - 1:]:
            suspeitas.setdefault(id_msg, (6, f"a mesma mensagem {len(ids)} vezes na semana"))
    return suspeitas


def montar_prompt(lote):
    return PROMPT.format(mensagens="\n".join(f"[{i}] {m['texto'][:TAMANHO_DA_MENSAGEM]}"
                                             for i, m in enumerate(lote)))


def ler_resposta(texto, lote):
    """{id da mensagem: (regra, motivo)} da resposta da IA; regra fora de 1 a 3 é ignorada."""
    achado = re.search(r"\[.*\]", texto or "", re.DOTALL)
    if not achado:
        return None
    try:
        itens = json.loads(achado.group(0))
    except ValueError:
        return None
    suspeitas = {}
    for item in itens if isinstance(itens, list) else []:
        try:
            posicao, regra = int(item.get("id")), int(item.get("regra"))
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= posicao < len(lote) and regra in (1, 2, 3):
            suspeitas[lote[posicao]["id"]] = (regra, str(item.get("motivo") or "")[:80])
    return suspeitas


async def suspeitas_da_ia(mensagens):
    """({id: (regra, motivo)}, quantas mensagens a IA não julgou)."""
    suspeitas, sem_julgar = {}, 0
    for inicio in range(0, len(mensagens), LOTE):
        lote = mensagens[inicio:inicio + LOTE]
        resposta = ler_resposta(await gerar_texto_gemini(montar_prompt(lote)), lote)
        if resposta is None:
            sem_julgar += len(lote)
            continue
        suspeitas.update(resposta)
    return suspeitas, sem_julgar


def link_da_mensagem(grupo, id_msg, usuario=None):
    if usuario:
        return f"https://t.me/{usuario}/{id_msg}"
    return f"https://t.me/c/{str(grupo).replace('-100', '', 1).lstrip('-')}/{id_msg}"


def montar_aviso(grupo, usuario, mensagens, suspeitas, desde, ate):
    """O texto do privado: as suspeitas, uma por item, em pedaços que cabem no Telegram."""
    por_id = {m["id"]: m for m in mensagens}
    periodo = f"{desde.strftime('%d/%m')} a {ate.strftime('%d/%m')}"
    if not suspeitas:
        return [f"🛡️ Grupo Público, verificação da semana ({periodo}): conferi {len(mensagens)} mensagem(ns) "
                "de membros e nenhuma parece contra as regras."]
    linhas = [f"🛡️ Grupo Público, verificação da semana ({periodo}): conferi {len(mensagens)} mensagem(ns) de "
              f"membros e {len(suspeitas)} pode(m) ser contra as regras. Só aviso: nada foi apagado.\n"]
    for n, (id_msg, (regra, motivo)) in enumerate(sorted(suspeitas.items()), 1):
        if n > MAXIMO_NO_AVISO:
            linhas.append(f"... e mais {len(suspeitas) - MAXIMO_NO_AVISO}.")
            break
        m = por_id.get(id_msg, {})
        linhas.append(f"{n}. {m.get('autor', '?')}: {REGRAS[regra]}" + (f" ({motivo})" if motivo else "")
                      + f"\n{link_da_mensagem(grupo, id_msg, usuario)}")
    pedacos, atual = [], ""
    for linha in linhas:
        if len(atual) + len(linha) + 1 > TAMANHO_DO_AVISO:
            pedacos.append(atual)
            atual = ""
        atual += linha + "\n"
    return pedacos + [atual]


def _nome(pessoa):
    usuario = getattr(pessoa, "username", None)
    nome = " ".join(p for p in (getattr(pessoa, "first_name", None), getattr(pessoa, "last_name", None)) if p)
    return f"{nome or 'sem nome'}" + (f" (@{usuario})" if usuario else "")


def _topico(msg):
    """O tópico da mensagem (o id da que o abriu), ou None no geral."""
    resposta = getattr(msg, "reply_to", None)
    if not getattr(resposta, "forum_topic", False):
        return None
    return getattr(resposta, "reply_to_top_id", None) or getattr(resposta, "reply_to_msg_id", None)


async def ler_semana(client, entidade, desde):
    """As mensagens de membros (não bots, não admins, não a própria conta) desde o momento."""
    from telethon.tl.types import ChannelParticipantsAdmins
    admins = set()
    try:
        async for admin in client.iter_participants(entidade, filter=ChannelParticipantsAdmins):
            admins.add(admin.id)
    except Exception as e:
        logger.warning(f"⚠️ [Moderação Público] Não li os admins: {type(e).__name__}")
    mensagens, so_midia, total = [], 0, 0
    async for msg in client.iter_messages(entidade):
        if msg.date < desde:
            break
        total += 1
        pessoa = msg.sender
        # Fora: avisos do Telegram (entrou, saiu), o que sai em nome de um canal ou do
        # próprio grupo (id negativo: o canal ligado, admin anônimo), bots, admins e a conta.
        if getattr(msg, "action", None) or not msg.sender_id or msg.sender_id < 0 or msg.out:
            continue
        if msg.sender_id in admins or getattr(pessoa, "bot", False):
            continue
        texto = msg.message or ""
        if not texto.strip():
            so_midia += 1
            continue
        mensagens.append({"id": msg.id, "autor_id": msg.sender_id, "autor": _nome(pessoa), "texto": texto,
                          "topico": _topico(msg)})
    return mensagens, so_midia, total


@registro_processos.anotar("divulgacao", "verificação semanal do Grupo Público")
async def conferir_semana(client, agora=None):
    """Lê a semana no Grupo Público, avisa o Rafael no privado e guarda só os números."""
    grupo = (db.ler_config("submissao_config", {}) or {}).get("grupo_id")
    if not grupo or grupo == "Não definido":
        logger.info("🛡️ [Moderação Público] Grupo Público não configurado: nada a conferir.")
        return
    agora = agora or datetime.now(timezone.utc)
    desde = agora - timedelta(days=DIAS)
    entidade = await client.get_entity(int(grupo) if str(grupo).lstrip("-").isdigit() else grupo)
    mensagens, so_midia, total = await ler_semana(client, entidade, desde)
    suspeitas = suspeitas_sem_ia(mensagens, meus_enderecos(), liberados(), topicos_de_links())
    sem_ia = [m for m in mensagens if m["id"] not in suspeitas]
    da_ia, sem_julgar = await suspeitas_da_ia(sem_ia)
    suspeitas.update(da_ia)
    por_regra = Counter(REGRAS[regra] for regra, _motivo in suspeitas.values())
    db.salvar_config(CHAVE, {"quando": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "mensagens": total,
                             "de_membros": len(mensagens), "so_midia": so_midia, "suspeitas": len(suspeitas),
                             "nao_julgadas": sem_julgar, "por_regra": dict(por_regra)})
    # O aviso vai pelo Bot API, que espera a resposta: numa thread, para a conta não parar.
    # Se o Telegram recusar, o erro sobe e o registro anota a verificação como falha.
    for pedaco in montar_aviso(grupo, getattr(entidade, "username", None), mensagens, suspeitas, desde, agora):
        await asyncio.to_thread(avisar_rafael.mandar_texto, pedaco)
    logger.info(f"🛡️ [Moderação Público] {len(mensagens)} mensagem(ns) de membros conferida(s), "
                f"{len(suspeitas)} suspeita(s), {sem_julgar} sem julgamento da IA.")

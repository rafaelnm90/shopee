"""
Os vídeos do pack que o Rafael comprou, lidos do grupo do curso em que a conta dele está, sem escrever nada lá.

De LER_A_CADA em LER_A_CADA, o robô baixa os vídeos novos com link da Shopee, poucos por vez, e os guarda em
~/shopee_video/pack por DIAS_GUARDADOS dias. Eles entram na escolha dos vídeos que vão para o Rafael postar na Shopee Vídeo,
junto da fila do Viral (assistente_shopee_video._candidatos, P458 2), sempre com a edição. A outra pessoa (o Acervo Viral, o
Canal Afiliados e o grupo dos amigos), eles só vão com a autorização da dona do pack (PODE_REPASSAR); com ela, completam
também o dia do Viral, junto dos canais abertos (canais_abertos.completar), um de cada assunto do grupo por vez.

A dona pede que o vídeo do pack seja mudado antes de ir ao ar, porque milhares de alunos postam o mesmo e a Shopee pode
tomá-lo por duplicado: o gancho, a capa, os textos e o estilo a nossa edição já põe, e a música é trocada pela nossa no vídeo
em que ninguém fala (sem_a_musica_dele).

A trava: o grupo que não deixa salvar o que posta, ou em que está escrito que é proibido repassar os vídeos, não é lido, e os
guardados saem de uso (porque_nao_pode). As regras achadas ficam guardadas para o Claude ler (para_o_claude): ligar de novo
um grupo que proíbe é uma pergunta ao Rafael.

O nome e o id do grupo ficam fora do código e dos logs, que são públicos: a conta o reconhece pelo apelido do id (GRUPO). No
banco (chave pack_de_videos), a última mensagem lida, as regras e os vídeos guardados.

Usado por: motor_userbot (a leitura, com a conta, e a ida ao Viral), canais_abertos, assistente_shopee_video, bot_mestre (a
linha do painel) e olhar_canais (as regras). Decisão do Rafael: DECISOES.md, Canal Viral.
"""
import asyncio
import logging
import os
import random
import re
import shutil
import time
from datetime import datetime, timedelta, timezone

import db
import registro_processos
from fuso import fuso_horario
from links_shopee import extrair_link_shopee
from videos import calcular_hash_video, mudo, sem_o_som, verificar_e_otimizar_video

logger = logging.getLogger("Pack_de_Videos")

CHAVE = "pack_de_videos"
LIGADO = True
# A dona escreve no grupo que os vídeos são autorais dela, com o uso autorizado para os alunos, com edição (lido em
# 23/12/2026): o Rafael pode postar, e entregar os vídeos a outras pessoas é outra coisa. True só com a autorização dela.
# DECISOES.md, Canal Viral.
PODE_REPASSAR = False
GRUPO = "7a6004de"                # registro_processos.apelido do id do grupo
PASTA = os.path.expanduser("~/shopee_video/pack")
PROCESSO_DA_LEITURA = "pack: leitura do grupo"
PROCESSO_DO_VIDEO = "pack: vídeo"
PROCESSO_DA_MUSICA = "pack: música do vídeo"

COMECO, LER_A_CADA = 4 * 60, 15 * 60          # s
# Poucos por leitura: cada vídeo pequeno é refeito em 720p, e o servidor também edita os vídeos pedidos na hora.
POR_LEITURA, MENSAGENS_POR_LEITURA = 5, 300
PRIMEIRA_LEITURA = timedelta(hours=24)
TENTATIVAS_POR_VIDEO = 3
# O grupo se atualiza uma vez por semana, com uns 285 vídeos: ficam os da semana, até os 150 mais novos, uns 1,5 GB. "o
# servidor tbm não pode lotar viu!" (Rafael).
DIAS_GUARDADOS, MAXIMO_GUARDADOS = 8, 150
MAIOR_VIDEO = 45 * 1024 * 1024    # o bot só envia até 50 MB
DISCO_CHEIO = 70                  # %
FORMATO = "%Y-%m-%d %H:%M:%S"
ID_DO_PACK = re.compile(r"(?:^|[^a-z])pack_\d")

REGRAS_A_CADA = timedelta(hours=24)
PALAVRAS_DAS_REGRAS = ("proibido", "proibida", "repassar", "compartilhar", "revender", "pirataria")
TEXTOS_DAS_REGRAS, LETRAS_DAS_REGRAS = 30, 3000
_REPASSAR = r"(?:compartilh|repass|revend|distribu|encaminh|vazar)"
PROIBIDO = re.compile(
    rf"(?:proibid|n[ãa]o\s+(?:[ée]\s+)?permitid|n[ãa]o\s+pode|n[ãa]o\s+autoriz)[^.!?\n]{{0,80}}?{_REPASSAR}"
    rf"|n[ãa]o\s+(?:compartilhe|repasse|revenda|distribua|encaminhe)"
    rf"|{_REPASSAR}[^.!?\n]{{0,80}}?(?:proibid|[ée]\s+crime|remov|banid)"
    r"|pirataria", re.IGNORECASE)

PROTEGIDO = "o grupo não deixa salvar o que posta"
PROIBE = "o grupo proíbe repassar os vídeos"
SEM_ACESSO = "a conta não está mais no grupo"
SEM_DISCO = "o disco do servidor passou do limite"


def _agora():
    return datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def _guardar(**campos):
    db.atualizar_config(CHAVE, lambda dados: dados.update(campos))


def _apagar(caminho):
    try:
        os.remove(caminho)
    except OSError:
        pass


def _disco_em_uso():
    uso = shutil.disk_usage(os.path.expanduser("~"))
    return uso.used * 100 // max(1, uso.used + uso.free)


# --- Os vídeos guardados ---

def guardados():
    """Os vídeos do pack que ainda têm o arquivo; nenhum com o pack desligado ou com o grupo que proíbe usá-los."""
    estado = ler()
    if not LIGADO or estado.get("porque") in (PROTEGIDO, PROIBE):
        return []
    return [video for video in estado.get("videos") or [] if os.path.exists(video.get("caminho_video") or "")]


def grupo_liberado():
    """O id do grupo do pack quando os vídeos dele podem ser usados; "" com ele desligado, que proíbe ou ainda não lido."""
    estado = ler()
    return "" if not LIGADO or estado.get("porque") in (PROTEGIDO, PROIBE) else str(estado.get("grupo") or "")


def eh_do_pack(id_video):
    """O id é de um vídeo do pack, sozinho, com a fonte na frente ("viral:pack_...") ou no caminho do Claude?"""
    return bool(ID_DO_PACK.search(str(id_video or "")))


def so_do_rafael(id_video):
    """O vídeo é do pack e não pode ir a outra pessoa (PODE_REPASSAR)?"""
    return not PODE_REPASSAR and eh_do_pack(id_video)


def sem_a_musica_dele(id_video, arquivo, destino):
    """
    O vídeo do pack em que ninguém fala, sem o som dele, em destino: a edição põe a nossa música, ou a narração, como no
    vídeo mudo. "" quando ele vai como veio: não é do pack, já é mudo, alguém fala nele ou não deu para ouvir.
    """
    if not eh_do_pack(id_video) or mudo(arquivo):
        return ""
    import narracao_shopee_video as narracao    # ele importa a edição, que importa quem usa este módulo
    if not narracao.sem_fala(arquivo):
        registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA, "com o som dele", "alguém fala nele ou não deu para ouvir")
        return ""
    trocada = sem_o_som(arquivo, destino)
    registro_processos.registrar("shopee_video", PROCESSO_DA_MUSICA, "trocada" if trocada else "não deu para trocar", ok=trocada)
    return destino if trocada else ""


def para_o_viral():
    """Os vídeos que podem completar o dia do Viral, por assunto; nenhum sem a autorização da dona do pack."""
    return por_assunto() if PODE_REPASSAR else []


def por_assunto():
    """Os vídeos guardados numa lista por assunto (tópico) do grupo, o mais novo primeiro: o Viral leva um de cada por vez."""
    listas = {}
    for video in sorted(guardados(), key=lambda v: v.get("data_captura") or "", reverse=True):
        listas.setdefault(video.get("assunto"), []).append(video)
    return list(listas.values())


def tirar(ident):
    """O vídeo que foi à fila do Viral sai da lista do pack; o arquivo fica, que agora é o da fila do Viral."""
    def sem_ele(dados):
        dados["videos"] = [video for video in dados.get("videos") or [] if video.get("id") != ident]
    db.atualizar_config(CHAVE, sem_ele)


def faxina(agora=None):
    """
    Os vídeos com mais de DIAS_GUARDADOS dias, e os além dos MAXIMO_GUARDADOS mais novos, saem com o arquivo; e o arquivo da
    pasta que não é de ninguém (o que sobrou de uma queda, o que o Viral já postou) sai depois de uma hora.
    """
    corte = ((agora or _agora()) - timedelta(days=DIAS_GUARDADOS)).strftime(FORMATO)

    def velhos(dados):
        videos = sorted(dados.get("videos") or [], key=lambda v: v.get("data_captura") or "", reverse=True)
        ficam = [v for v in videos[:MAXIMO_GUARDADOS] if (v.get("data_captura") or "") >= corte]
        dados["videos"] = ficam[::-1]
        return [v for v in videos if v not in ficam]

    for video in db.atualizar_config(CHAVE, velhos) or []:
        _apagar(video.get("caminho_video") or "")
    if not os.path.isdir(PASTA):
        return
    no_viral = (db.ler_config("fila_clonagem", {"fila": []}) or {}).get("fila", [])
    usados = {os.path.basename(item.get("caminho_video") or "") for item in [*(ler().get("videos") or []), *no_viral]}
    for nome in os.listdir(PASTA):
        caminho = os.path.join(PASTA, nome)
        if nome not in usados and os.path.isfile(caminho) and os.path.getmtime(caminho) < time.time() - 3600:
            _apagar(caminho)


# --- A trava ---

async def _regras(client, entidade):
    """O que o grupo diz do uso dos vídeos: a descrição, as mensagens fixadas e as que falam em repassar."""
    from telethon.tl.functions.channels import GetFullChannelRequest
    from telethon.tl.types import InputMessagesFilterPinned
    textos = [getattr((await client(GetFullChannelRequest(entidade))).full_chat, "about", None)]
    async for mensagem in client.iter_messages(entidade, filter=InputMessagesFilterPinned(), limit=20):
        textos.append(mensagem.message)
    for palavra in PALAVRAS_DAS_REGRAS:
        async for mensagem in client.iter_messages(entidade, search=palavra, limit=10):
            textos.append(mensagem.message)
        await asyncio.sleep(1)
    return [texto for texto in dict.fromkeys(" ".join((texto or "").split()) for texto in textos) if texto]


async def porque_nao_pode(client, entidade, agora=None):
    """
    Por que os vídeos do grupo não podem ser usados (PROTEGIDO ou PROIBE), ou None. As regras são lidas de novo a cada
    REGRAS_A_CADA; sem conseguir ler, o erro sobe, e nada é baixado antes de elas serem lidas.
    """
    if getattr(entidade, "noforwards", False):
        return PROTEGIDO
    agora, regras = agora or _agora(), ler().get("regras") or {}
    if (regras.get("em") or "") < (agora - REGRAS_A_CADA).strftime(FORMATO) or regras.get("letras") != LETRAS_DAS_REGRAS:
        textos = await _regras(client, entidade)
        proibem = [texto for texto in textos if PROIBIDO.search(texto)]
        # Os que proíbem vêm primeiro na lista guardada, para o corte nunca tirar justamente eles.
        lidos = [t[:LETRAS_DAS_REGRAS] for t in dict.fromkeys([*proibem, *textos])][:TEXTOS_DAS_REGRAS]
        regras = {"em": agora.strftime(FORMATO), "letras": LETRAS_DAS_REGRAS, "proibe": bool(proibem), "textos": lidos,
                  "novos": [texto for texto in lidos if texto not in (regras.get("textos") or [])]}
        _guardar(regras=regras)
    return PROIBE if regras.get("proibe") else None


def _parar(porque, agora):
    """Anota por que o grupo não foi lido, no registro uma vez por dia. Devolve 0, os vídeos que entraram."""
    estado, dia = ler(), agora.strftime("%Y-%m-%d")
    if estado.get("porque") != porque or estado.get("parado_em") != dia:
        registro_processos.registrar("espiao", PROCESSO_DA_LEITURA, "parada", porque, ok=False)
        logger.warning(f"📦 [Pack] Leitura parada: {porque}.")
    _guardar(porque=porque, parado_em=dia)
    return 0


# --- A leitura ---

async def _grupo(client):
    """O grupo do pack entre as conversas da conta, ou None: a conta saiu ou foi tirada dele."""
    async for dialogo in client.iter_dialogs():
        if registro_processos.apelido(str(dialogo.id)) == GRUPO:
            return dialogo
    return None


async def _novas(client, entidade):
    """As mensagens depois da última lida (na 1ª vez, as da PRIMEIRA_LEITURA), da mais velha para a mais nova."""
    desde, achadas = datetime.now(timezone.utc) - PRIMEIRA_LEITURA, []
    async for mensagem in client.iter_messages(entidade, min_id=ler().get("ultima") or 0, limit=MENSAGENS_POR_LEITURA):
        if mensagem.date and mensagem.date < desde:
            break
        achadas.append(mensagem)
    return achadas[::-1]


def _assunto(mensagem):
    """O tópico do grupo em que a mensagem está (1, o Geral)."""
    resposta = getattr(mensagem, "reply_to", None)
    return getattr(resposta, "reply_to_top_id", None) or getattr(resposta, "reply_to_msg_id", None) or 1


async def _baixar(mensagem, link, dialogo, agora):
    """Baixa um vídeo do grupo e o guarda. False quando ele é grande demais ou já está guardado."""
    ja_tem = ler().get("videos") or []
    if any(link == video.get("link_original") for video in ja_tem):
        registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, "repetido")
        return False
    if (getattr(getattr(mensagem, "file", None), "size", None) or 0) > MAIOR_VIDEO:
        registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, "grande demais")
        return False
    # O nome do arquivo leva o id, que diz também nas medições que o vídeo veio do pack.
    ident = f"pack_{int(time.time())}_{random.randint(1000, 9999)}"
    os.makedirs(PASTA, exist_ok=True)
    baixado = await mensagem.download_media(file=os.path.join(PASTA, ident))
    if not baixado:
        raise FileNotFoundError(ident)
    caminho = await verificar_e_otimizar_video(baixado)
    marca = calcular_hash_video(caminho)
    if not marca or marca in {video.get("marca") for video in ja_tem}:
        _apagar(caminho)
        registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, "repetido")
        return False
    video = {"id": ident, "chat_origem": str(dialogo.id), "nome_origem": dialogo.name, "msg_id": mensagem.id,
             "assunto": _assunto(mensagem), "caminho_video": caminho, "link_original": link, "marca": marca,
             "data_captura": agora.strftime(FORMATO)}
    db.atualizar_config(CHAVE, lambda dados: dados.setdefault("videos", []).append(video))
    registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, "guardado", ok=True)
    return True


async def ler_o_grupo(client, agora=None):
    """
    Uma leitura: até POR_LEITURA vídeos novos com link, os mais velhos primeiro; os outros vão nas seguintes. O vídeo que não
    baixa é tentado de novo na leitura seguinte, até TENTATIVAS_POR_VIDEO vezes. Devolve quantos entraram.
    """
    agora = agora or _agora()
    if _disco_em_uso() >= DISCO_CHEIO:
        return _parar(SEM_DISCO, agora)
    dialogo = await _grupo(client)
    if dialogo is None:
        return _parar(SEM_ACESSO, agora)
    porque = await porque_nao_pode(client, dialogo.entity, agora)
    if porque:
        return _parar(porque, agora)
    _guardar(grupo=str(dialogo.id), lido_em=agora.strftime(FORMATO), porque=None)
    entraram, falhas, ultima = 0, ler().get("falhas") or {}, None
    for mensagem in await _novas(client, dialogo.entity):
        link = extrair_link_shopee(mensagem) if getattr(mensagem, "video", None) else None
        if link and entraram == POR_LEITURA:
            break
        if link:
            try:
                entraram += await _baixar(mensagem, link, dialogo, agora)
            except Exception as erro:
                vezes = falhas.get(str(mensagem.id), 0) + 1
                registro_processos.registrar("espiao", PROCESSO_DO_VIDEO, "não baixou", type(erro).__name__, ok=False)
                if vezes < TENTATIVAS_POR_VIDEO:
                    falhas = {str(mensagem.id): vezes}
                    break
            falhas = {}
            _guardar(ultima=mensagem.id)
        ultima = mensagem.id
    if ultima:
        _guardar(ultima=ultima)
    _guardar(falhas=falhas)
    return entraram


async def loop(client):
    """A faxina e a leitura do grupo de tempos em tempos, com a conta do motor_userbot. Desligado, só a faxina."""
    await asyncio.sleep(COMECO)
    while True:
        try:
            faxina()
            if LIGADO:
                await ler_o_grupo(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Pack] A leitura não terminou: {type(erro).__name__}")
        await asyncio.sleep(LER_A_CADA)


# --- O que aparece ---

def linha_do_painel():
    """O que o painel dos Grupos Vigiados diz do pack; vazio enquanto a 1ª leitura não terminou."""
    estado = ler()
    if not LIGADO or not (estado.get("lido_em") or estado.get("porque")):
        return ""
    if estado.get("porque"):
        return f"📦 <b>Pack que você comprou:</b> parado, porque {estado['porque']}.\n\n"
    viral = " e completam o dia do Viral" if PODE_REPASSAR else ""
    return (f"📦 <b>Pack que você comprou:</b> {len(guardados())} vídeo(s) dos últimos {DIAS_GUARDADOS} dias. Eles entram na "
            f"escolha dos vídeos que vão para você postar{viral}.\n\n")


def para_o_claude():
    """
    O estado do pack e o que o grupo passou a dizer do uso dos vídeos desde a leitura de antes (na 1ª, tudo), para o olho do
    Claude, que o abre em toda retomada (o pacote só sai cifrado).
    """
    estado = ler()
    if not estado:
        return ""
    regras = estado.get("regras") or {}
    linhas = [f"## O pack comprado: {len(guardados())} vídeo(s) guardado(s) em {len(por_assunto())} assunto(s), lido em "
              f"{estado.get('lido_em') or 'nunca'}; {estado.get('porque') or 'sem nada que impeça'}",
              f"regras lidas em {regras.get('em') or 'nunca'}, {'proíbem repassar' if regras.get('proibe') else 'sem proibição'}; "
              f"{len(regras.get('novos') or [])} texto(s) novo(s) de {len(regras.get('textos') or [])}:"]
    return "\n".join(linhas + [f"- {texto}" for texto in regras.get("novos") or []]) + "\n"

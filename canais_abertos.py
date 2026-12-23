"""
Os canais abertos que completam o dia do Acervo Viral, lidos sem entrar em nenhum, junto do pack que o Rafael comprou.

O Espião só recebe as mensagens novas de onde a conta está, e poucas fontes da lista dele ainda mandam vídeo com link: num
dia fraco, o Viral do dia seguinte sai com um terço dos posts de sempre. Por isso, toda noite, quando a captura do dia
ficou abaixo de META_DO_DIA, o robô pega dos canais abertos de vídeos para afiliados os vídeos com link mais vistos das
últimas 24 h, um de cada canal por vez, só até a meta: o Viral nunca passa do que sempre teve.

Os canais saem da busca do próprio Telegram (BUSCAS), uma vez por semana: ficam os que mandaram MINIMO_NA_SEMANA vídeos com
link ou mais, fora os da lista e da lista negra do Espião, os em que a conta está, os do Rafael e os que proíbem salvar o
que postam. Os vídeos do pack (pack_de_videos, P458 2) entram na mesma volta, um de cada assunto do grupo dele por vez. No
banco (chave espiao_canais_abertos), os canais e quantos vídeos entraram em cada dia.

Usado por: motor_userbot, com a conta que lê e a mesma captura das fontes da lista (o link repetido em 24 h e o vídeo
repetido ficam de fora). Ligado (LIGADO) pela resposta do Rafael (23/12/2026, "P456 1"); com False, nenhum canal aberto é
lido nem capturado, e o dia se completa só com o pack. Decisão do Rafael: DECISOES.md, Canal Viral.
"""
import asyncio
import functools
import logging
import random
import time
from datetime import datetime, timedelta, timezone

import convites_nos_grupos
import db
import pack_de_videos
import registro_processos
from fuso import fuso_horario
from links_shopee import extrair_link_shopee
from registro_admins import conversas_do_rafael

logger = logging.getLogger("Canais_Abertos")

CHAVE = "espiao_canais_abertos"
LIGADO = True
PROCESSO_DA_BUSCA = "canais abertos: busca"
PROCESSO_DO_DIA = "canais abertos: vídeos do dia"

# Os posts de um dia normal do Viral (a média dos 7 dias no checkup de 22/12/2026: 30,3).
META_DO_DIA = 30
# A partir desta hora, o que o dia capturou já diz se ele ficou fraco; o que entra até a meia-noite sai amanhã, como o resto.
HORA_DE_COMPLETAR = 21
OLHADA_A_CADA = 10 * 60           # s

BUSCAS = ("vídeos shopee", "videos shopee", "vídeos para afiliados", "vídeos para afiliados shopee", "vídeos prontos shopee",
          "vídeos virais shopee", "vídeos achadinhos shopee", "vídeos grátis afiliados", "shopee vídeo")
RESULTADOS, DIAS_DA_BUSCA, ESPERA_DA_BUSCA_QUE_FALHOU = 50, 7, timedelta(hours=6)
MINIMO_NA_SEMANA, MAXIMO_DE_CANAIS = 5, 40
MENSAGENS_DA_SEMANA, MENSAGENS_DO_DIA = 200, 60
PRAZO_DA_BUSCA, PRAZO_DO_DIA = 15 * 60, 40 * 60   # s de leitura por vez; no dia, com os downloads
RESPIRO = 1.0                     # s entre um canal e outro
DIAS_GUARDADOS = 14


def _agora():
    return datetime.now(fuso_horario)


def ler():
    return db.ler_config(CHAVE, {}) or {}


def _guardar(**campos):
    def juntar(dados):
        dados.update(campos)
        return True
    db.atualizar_config(CHAVE, juntar)


def linha_do_painel():
    """O que o painel do Espião diz dos canais abertos; vazio enquanto a 1ª busca não terminou."""
    guardado = ler()
    if not guardado.get("canais"):
        return ""
    dias = guardado.get("dias") or {}
    ultimo = max(dias, default=None)
    do_pack = f" ({dias[ultimo]['do_pack']} do pack)" if ultimo and dias[ultimo].get("do_pack") else ""
    feito = (f" O último: {datetime.strptime(ultimo, '%Y-%m-%d'):%d/%m}, com {dias[ultimo]['entraram']} vídeo(s){do_pack}."
             if ultimo else "")
    return (f"🌐 <b>Canais abertos:</b> {len(guardado['canais'])}, lidos sem entrar neles. No dia com menos de {META_DO_DIA} vídeos, "
            f"o robô completa com os mais vistos deles.{feito}\n\n")


# --- A busca da semana ---

def busca_devida(agora):
    """Passou da semana desde a última busca (ou das horas desde a que falhou)?"""
    guardado = ler()
    ate = guardado.get("proxima_busca")
    return not ate or agora.strftime("%Y-%m-%d %H:%M") >= ate


async def _de_fora(client):
    """As formas ("-100..." e "@nome") dos canais que não entram: os da lista e da lista negra do Espião, os em que a conta
    está e os do Rafael."""
    alvos = db.ler_config("alvos_espiao", {}) or {}
    formas = {convites_nos_grupos._alvo(a) for a in (*alvos.get("alvos", []), *alvos.get("blacklist", [])) if a}
    formas |= {str(chat_id) for chat_id, _nome in conversas_do_rafael()}
    async for dialogo in client.iter_dialogs():
        formas.add(str(dialogo.id))
    return formas


async def procurar(client, agora=None):
    """Os canais abertos que mandam vídeo com link, pela busca do Telegram, só lendo. Guarda e devolve a lista."""
    from telethon.tl.functions.contacts import SearchRequest
    agora, fim = agora or _agora(), time.monotonic() + PRAZO_DA_BUSCA
    desde, vistos, achados = datetime.now(timezone.utc) - timedelta(days=7), await _de_fora(client), []
    for consulta in BUSCAS:
        for canal in (await client(SearchRequest(q=consulta, limit=RESULTADOS))).chats:
            endereco = getattr(canal, "username", None)
            formas = {f"-100{canal.id}", f"@{(endereco or '').lower()}"}
            if not endereco or not getattr(canal, "broadcast", False) or formas & vistos or time.monotonic() > fim:
                continue
            vistos |= formas
            if getattr(canal, "noforwards", False):
                continue
            na_semana = 0
            try:
                async for mensagem in client.iter_messages(canal, limit=MENSAGENS_DA_SEMANA):
                    if mensagem.date and mensagem.date < desde:
                        break
                    na_semana += bool(getattr(mensagem, "video", None) and extrair_link_shopee(mensagem))
            except Exception as erro:
                logger.debug(f"🌐 [Canais abertos] Um canal da busca não abriu: {type(erro).__name__}")
            if na_semana >= MINIMO_NA_SEMANA:
                achados.append({"endereco": endereco, "nome": canal.title, "na_semana": na_semana})
            await asyncio.sleep(RESPIRO)
        await asyncio.sleep(RESPIRO)
    canais = sorted(achados, key=lambda c: -c["na_semana"])[:MAXIMO_DE_CANAIS]
    _guardar(canais=canais, procurados_em=agora.strftime("%Y-%m-%d %H:%M"),
             proxima_busca=(agora + timedelta(days=DIAS_DA_BUSCA)).strftime("%Y-%m-%d %H:%M"))
    registro_processos.registrar("espiao", PROCESSO_DA_BUSCA, "feita", f"{len(canais)} canal(is)", ok=bool(canais) or None)
    logger.info(f"🌐 [Canais abertos] {len(canais)} canal(is) mandam vídeo com link.")
    return canais


# --- O dia que ficou fraco ---

def capturados_no_dia(agora):
    """Quantos vídeos o Espião pôs hoje na fila do Viral, que saem amanhã."""
    fila = (db.ler_config("fila_clonagem", {"fila": []}) or {}).get("fila", [])
    dia = agora.strftime("%Y-%m-%d")
    return sum(str(item.get("data_captura") or "").startswith(dia) for item in fila)


def dia_por_completar(agora):
    """Quantos vídeos faltam para o dia de sempre, na hora de completar; 0 fora dela, com a meta batida ou com o dia já feito."""
    if agora.hour < HORA_DE_COMPLETAR or agora.strftime("%Y-%m-%d") in (ler().get("dias") or {}):
        return 0
    return max(0, META_DO_DIA - capturados_no_dia(agora))


async def _os_mais_vistos(client, canal, desde):
    """Os vídeos com link do canal nas últimas 24 h, do mais visto ao menos visto: [(mensagem, canal)]."""
    entidade, achados = await client.get_entity(canal["endereco"]), []
    async for mensagem in client.iter_messages(entidade, limit=MENSAGENS_DO_DIA):
        if mensagem.date and mensagem.date < desde:
            break
        if getattr(mensagem, "video", None) and extrair_link_shopee(mensagem):
            achados.append((mensagem, entidade))
    return sorted(achados, key=lambda a: -(getattr(a[0], "views", None) or 0))


async def completar(client, capturar, agora=None, do_pack=None):
    """
    Pega dos canais abertos e do pack os vídeos que faltam para o dia de sempre: o mais visto de cada canal e o mais novo de
    cada assunto do pack primeiro, depois o 2º de cada um. capturar(mensagem, canal) é a captura do Espião, e do_pack(video),
    a ida do vídeo guardado à fila: True quando ele entrou. Devolve quantos entraram.
    """
    agora, fim = agora or _agora(), time.monotonic() + PRAZO_DO_DIA
    faltam, canais = dia_por_completar(agora), list(ler().get("canais") or []) if LIGADO else []
    assuntos = pack_de_videos.por_assunto() if do_pack else []
    if not faltam or not (canais or assuntos):
        return 0
    random.shuffle(canais)
    desde, por_canal = datetime.now(timezone.utc) - timedelta(days=1), []
    for canal in canais:
        try:
            por_canal.append(await _os_mais_vistos(client, canal, desde))
        except Exception as erro:
            logger.debug(f"🌐 [Canais abertos] Um canal não abriu: {type(erro).__name__}")
        await asyncio.sleep(RESPIRO)
    # Cada canal e cada assunto do pack é uma lista de vídeos por pegar: (é do pack?, a chamada que o põe na fila).
    listas = [[(False, functools.partial(capturar, *achado)) for achado in achados] for achados in por_canal]
    listas += [[(True, functools.partial(do_pack, video)) for video in videos] for videos in assuntos]
    random.shuffle(listas)
    entraram = vindos_do_pack = 0
    for vez in range(max(map(len, listas), default=0)):
        for lista in listas:
            if vez < len(lista) and entraram < faltam and time.monotonic() < fim:
                try:
                    entrou = bool(await lista[vez][1]())
                except Exception as erro:
                    entrou = False
                    logger.warning(f"⚠️ [Canais abertos] Um vídeo não entrou: {type(erro).__name__}")
                entraram += entrou
                vindos_do_pack += entrou and lista[vez][0]
    limite = (agora - timedelta(days=DIAS_GUARDADOS)).strftime("%Y-%m-%d")
    dias = {dia: contas for dia, contas in (ler().get("dias") or {}).items() if dia >= limite}
    contas = {"faltavam": faltam, "entraram": entraram, "canais": len(por_canal)}
    if vindos_do_pack:
        contas["do_pack"] = vindos_do_pack
    _guardar(dias={**dias, agora.strftime("%Y-%m-%d"): contas})
    registro_processos.registrar("espiao", PROCESSO_DO_DIA, "completado" if entraram else "nada entrou",
                                 f"{entraram} de {faltam}, de {len(por_canal)} canal(is)"
                                 + (f"; {vindos_do_pack} do pack" if vindos_do_pack else ""), ok=bool(entraram))
    logger.info(f"🌐 [Canais abertos] Dia fraco: entraram {entraram} de {faltam} vídeo(s).")
    return entraram


async def tarefa(client, capturar, agora=None, do_pack=None):
    """Uma olhada: a busca da semana, se venceu, e o dia que ficou fraco, na hora dele. Desligado, nenhum canal é lido."""
    if not LIGADO and not do_pack:
        return
    agora = agora or _agora()
    if LIGADO and busca_devida(agora):
        try:
            await procurar(client, agora)
        except Exception as erro:
            _guardar(proxima_busca=(agora + ESPERA_DA_BUSCA_QUE_FALHOU).strftime("%Y-%m-%d %H:%M"))
            registro_processos.registrar("espiao", PROCESSO_DA_BUSCA, "falhou", type(erro).__name__, ok=False)
            logger.warning(f"⚠️ [Canais abertos] A busca não terminou: {type(erro).__name__}")
    if dia_por_completar(agora):
        await completar(client, capturar, agora, do_pack)


async def loop(client, capturar, do_pack=None):
    while True:
        await asyncio.sleep(OLHADA_A_CADA)
        try:
            await tarefa(client, capturar, do_pack=do_pack)
        except Exception as erro:
            logger.warning(f"⚠️ [Canais abertos] A olhada não terminou: {type(erro).__name__}")

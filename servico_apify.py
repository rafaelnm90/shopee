"""
O serviço da Apify para o Baixador (P452 3, 22/12/2026): a chave da conta grátis e o crédito do mês.

A Shopee bloqueia o servidor no download dos vídeos da Shopee Vídeo, e a Apify, um serviço de fora, os baixa pelo
Baixador (downloader_bot.baixar_pela_apify), só com o crédito grátis do mês. Aqui ficam a chave, que o Rafael manda pelo
bot (Opções do Servidor → Acessos do Servidor 🔐 → Chave do Baixador 🔑, no painel_acessos), a conferência dela, quanto
do crédito já foi e o teste com um vídeo de verdade (o investigar_baixador.py apify).

A chave do bot fica no banco e vale antes da do .env (a do chave_apify.yml, pelo segredo do GitHub). O Baixador a lê a
cada pedido, sem reiniciar. Ela nunca vai a log, a registro nem a uma mensagem.
DECISOES.md, Baixador.
"""
import asyncio
import json
import os
import re
import sys
from datetime import datetime, timedelta

import db

CHAVE_CONFIG = "apify_chave"
# O que o Baixador anota da Shopee Vídeo: a situação do bloqueio, as contas do dia e as recusas da Apify.
CHAVE_CONFERENCIA = "baixador_shopee_video"
# As recusas da chave de antes (que fariam o Baixador esperar um dia com a nova já guardada) e os avisos delas ao Rafael.
RECUSAS = ("apify_sem_credito_em", "apify_aviso_em", "apify_recusada_em", "apify_aviso_da_chave_em")
# Depois de uma recusa (sem crédito ou a chave que não vale), só tenta de novo um dia depois.
ESPERA_DA_RECUSA = timedelta(hours=24)
# Por quanto tempo a volta dos vídeos da Shopee Vídeo é a notícia do convite do Grupo Público.
NOTICIA_VALE = timedelta(days=7)
LIMITES = "https://api.apify.com/v2/users/me/limits"
# Onde o Rafael cria a conta e a chave.
CRIAR_A_CONTA = "https://console.apify.com/sign-up"
CRIAR_A_CHAVE = "https://console.apify.com/settings/integrations"
# A chave vale mesmo colada no meio de um texto.
CHAVE_NO_TEXTO = re.compile(r"apify_api_[A-Za-z0-9]{20,100}")
VALE, RECUSADA, SEM_PERMISSAO, SEM_RESPOSTA = "vale", "recusada", "sem permissão", "sem resposta"
# O teste roda num processo à parte, porque liga o código do Baixador, que é outro robô; o download leva até 150 s.
LIMITE_DO_TESTE_S = 240


def chave_no_texto(texto):
    """A chave da Apify dentro do texto que o Rafael mandou, ou "" sem ela."""
    achada = CHAVE_NO_TEXTO.search(texto or "")
    return achada.group(0) if achada else ""


def chave_apify():
    """A chave da Apify: a que o Rafael mandou pelo bot; sem ela, a do ambiente ou a do .env, lido de novo a cada vez."""
    chave = (db.ler_config(CHAVE_CONFIG, {}) or {}).get("chave") or os.getenv("APIFY_TOKEN")
    if not chave and os.path.exists(".env"):
        from dotenv import dotenv_values
        chave = dotenv_values(".env").get("APIFY_TOKEN")
    return (chave or "").strip() or None


def guardada_em():
    """Quando a chave do bot foi guardada ("AAAA-MM-DD HH:MM"), ou "" sem ela."""
    return (db.ler_config(CHAVE_CONFIG, {}) or {}).get("guardada_em") or ""


def parada(agora=None):
    """Por que a Apify nem é chamada agora ("sem crédito na Apify" ou "a Apify recusou a chave", há menos de um dia); ou None."""
    estado = db.ler_config(CHAVE_CONFERENCIA, {}) or {}
    for marca, motivo in (("apify_sem_credito_em", "sem crédito na Apify"),
                          ("apify_recusada_em", "a Apify recusou a chave")):
        quando = estado.get(marca)
        if quando and (agora or datetime.now()) - datetime.strptime(quando, "%Y-%m-%d %H:%M:%S") < ESPERA_DA_RECUSA:
            return motivo
    return None


def shopee_video_entrega(agora=None):
    """
    O Baixador entrega hoje os vídeos da Shopee Vídeo? Sim sem o bloqueio dela ou, com ele, pela Apify, com a chave e o
    crédito do mês. O painel do tópico e os convites nos grupos dizem a verdade por aqui.
    """
    bloqueada = (db.ler_config(CHAVE_CONFERENCIA, {}) or {}).get("situacao") == "bloqueado"
    return not bloqueada or bool(chave_apify() and not parada(agora))


def _sem_as_recusas(estado):
    for marca in RECUSAS:
        estado.pop(marca, None)


def guardar_a_chave(chave, agora=None):
    """Guarda a chave nova no banco e tira as recusas da de antes, para o Baixador já usar a nova."""
    momento = (agora or datetime.now()).strftime("%Y-%m-%d %H:%M")
    db.salvar_config(CHAVE_CONFIG, {"chave": chave, "guardada_em": momento})
    db.atualizar_config(CHAVE_CONFERENCIA, _sem_as_recusas)


def tirar_a_chave():
    """Tira a chave do banco: o Baixador volta a só ensinar a salvar pelo aplicativo (ou à chave do .env, se houver)."""
    db.salvar_config(CHAVE_CONFIG, {})
    db.atualizar_config(CHAVE_CONFERENCIA, _sem_as_recusas)


def anotar_a_volta(agora=None):
    """O 1º vídeo da Shopee Vídeo que a chave de agora entregou: a hora fica guardada, uma vez, para a notícia da volta."""
    momento = (agora or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")

    def alterar(dados):
        if dados.get("chave"):
            dados.setdefault("voltou_em", momento)
    db.atualizar_config(CHAVE_CONFIG, alterar)


def voltou_ha_pouco(agora=None):
    """O Baixador voltou a entregar os vídeos da Shopee Vídeo nos últimos NOTICIA_VALE dias, e segue entregando?"""
    agora = agora or datetime.now()
    quando = (db.ler_config(CHAVE_CONFIG, {}) or {}).get("voltou_em")
    return bool(quando and agora - datetime.strptime(quando, "%Y-%m-%d %H:%M:%S") < NOTICIA_VALE
                and shopee_video_entrega(agora))


async def _ler_os_limites(chave):
    """(código da resposta, dados) da conta dona da chave; (None, {}) sem resposta da Apify."""
    import aiohttp
    try:
        async with aiohttp.ClientSession() as sessao:
            async with sessao.get(LIMITES, headers={"Authorization": f"Bearer {chave}"}, timeout=20) as resposta:
                dados = (await resposta.json()).get("data") if resposta.status == 200 else None
                return resposta.status, dados or {}
    except Exception:
        return None, {}


def _uso(dados):
    """(usado, limite) do mês em dólares, ou None quando a Apify não disse os dois."""
    usado = (dados.get("current") or {}).get("monthlyUsageUsd")
    limite = (dados.get("limits") or {}).get("maxMonthlyUsageUsd")
    return (usado, limite) if usado is not None and limite is not None else None


async def uso_da_apify():
    """(usado, limite) do mês na Apify, em dólares, ou None sem a chave ou sem resposta."""
    chave = chave_apify()
    if not chave:
        return None
    _status, dados = await _ler_os_limites(chave)
    return _uso(dados)


async def conferir_a_chave(chave):
    """
    A chave nova vale? VALE, RECUSADA (errada, apagada ou vencida), SEM_PERMISSAO (criada com as permissões limitadas)
    ou SEM_RESPOSTA (a Apify não respondeu, e a chave pode estar certa).
    """
    status, _dados = await _ler_os_limites(chave)
    if status == 200:
        return VALE
    return {401: RECUSADA, 403: SEM_PERMISSAO}.get(status, SEM_RESPOSTA)


async def testar_com_um_video():
    """
    Baixa pela Apify o último vídeo pedido ao Baixador, pelo investigar_baixador.py, e devolve o resumo dele: "baixou",
    "mb", "segundos", "motivo", "usado" e "limite" (o crédito do mês). {} quando o teste não rodou até o fim.
    """
    try:
        processo = await asyncio.create_subprocess_exec(
            sys.executable, "investigar_baixador.py", "apify", "--resumo",
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    except OSError:
        return {}
    try:
        saida, _ = await asyncio.wait_for(processo.communicate(), LIMITE_DO_TESTE_S)
    except asyncio.TimeoutError:
        processo.kill()
        await processo.wait()
        return {}
    for linha in reversed(saida.decode(errors="replace").splitlines()):
        if linha.startswith("{"):
            try:
                return json.loads(linha)
            except ValueError:
                return {}
    return {}

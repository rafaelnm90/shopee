"""
Os vídeos que o modo assistente já mandou ao Rafael e ele ainda não postou, de volta ao privado dele para postar à mão: "me envia todos
os vídeos q vc enviou q eu não postei para postar manualmente" (25/12/2026, 16h29).

O banco guarda só o número de cada vídeo mandado: o arquivo, o título, o nome e o comentário estão na conversa dele com o bot, que o
próprio bot não consegue reler. O trabalho fica em dois robôs, pela tabela shopee_video_nao_postados:

1. o painel (painel_nao_postados, no bot_mestre) põe na lista os mandados sem o Postei ✅ que a leitura do Perfil também não achou;
2. a conta principal, no divulgacao_canal (loop_da_conta), acha na conversa os passos de cada um, pelo Postei ✅ embaixo deles, com o
   vídeo que veio antes, e baixa os que vão agora, com as 2ªs versões que chegaram depois. Só lê, sem escrever nada na conversa;
3. o painel confere o anúncio de cada um, deixa de fora o que não dá mais para postar e manda o resto, um por vez.

Cada arquivo sai do servidor depois de mandado, e a sobra, no fim do pedido. No registro, só rótulos e números.

Usado por: divulgacao_canal (loop_da_conta) e painel_nao_postados. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import json
import logging
import os
import re
import shutil
from datetime import datetime, timedelta

import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger("Nao_Postados")

CHAVE = "nao_postados"                      # o pedido da vez
PASTA = os.path.expanduser("~/shopee_video/nao_postados")
PROCESSO = "vídeos não postados"
FORMATO = "%Y-%m-%d %H:%M:%S"
# O estado de cada vídeo da lista: LIBERADO é o que o Claude já olhou, no pedido que ele segura; DE_LADO não volta mais.
PROCURAR, ACHADO, NA_FILA, BAIXAR, BAIXADO = "procurar", "achado", "na fila", "baixar", "baixado"
LIBERADO, MANDADO, FORA, DE_LADO = "liberado", "mandado", "fora", "de lado"
SEM_NA_CONVERSA, SEM_O_ARQUIVO = "não achei na conversa", "o vídeo não baixou da conversa"
# O que já voltou não volta de novo antes disto, no pedido seguinte.
DIAS_ATE_VOLTAR = 7
# O que marca cada mensagem na conversa: o Postei ✅ dos passos (assistente_shopee_video.CALLBACK_POSTEI) e a legenda da 2ª versão
# (o começo da LEGENDA_DA_SEGUNDA_VERSAO_DO_RAFAEL). Escritos aqui porque o divulgacao_canal não carrega o assistente.
DO_POSTEI, COMECO_DA_SEGUNDA = "sv_postei:", "✨ A 2ª versão do seu vídeo"
# Os passos saem logo depois do vídeo; e a 2ª versão chega no mesmo dia ou no seguinte.
ENTRE_O_VIDEO_E_OS_PASSOS = timedelta(minutes=5)
ESPERA_DA_SEGUNDA = timedelta(hours=36)
ESPERA_DO_LACO = 5                          # s
VEZES_DO_DOWNLOAD = 3
_COLUNAS = ("id_unico", "chave", "enviado_em", "item", "estado", "porque", "passos", "msg", "pontos", "mandado_em")
_falhas = {}                                # {id_unico: quantas vezes o download caiu}


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


# --- A lista e o pedido ---

def _criar_a_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_nao_postados (id_unico TEXT PRIMARY KEY, chave TEXT, enviado_em TEXT, "
                "item TEXT, estado TEXT, porque TEXT, passos TEXT, msg INTEGER, pontos REAL, mandado_em TEXT)")


def na_lista(*estados):
    """Os vídeos nesses estados (todos, sem nenhum), na ordem de mandar: os de mais pontos antes e, no empate, os mais novos."""
    with db.conexao() as con:
        _criar_a_tabela(con)
        linhas = con.execute(f"SELECT {', '.join(_COLUNAS)} FROM shopee_video_nao_postados "
                             "ORDER BY COALESCE(pontos, 0) DESC, enviado_em DESC").fetchall()
    lista = [dict(zip(_COLUNAS, linha)) for linha in linhas]
    return [dict(video, passos=json.loads(video["passos"] or "{}")) for video in lista if not estados or video["estado"] in estados]


def mudar(id_unico, **campos):
    """Muda um vídeo da lista (os passos vão em JSON)."""
    if "passos" in campos:
        campos["passos"] = json.dumps(campos["passos"], ensure_ascii=False)
    with db.conexao() as con:
        _criar_a_tabela(con)
        con.execute(f"UPDATE shopee_video_nao_postados SET {', '.join(f'{campo} = ?' for campo in campos)} WHERE id_unico = ?",
                    (*campos.values(), id_unico))


def pedido():
    """O pedido da vez, ou None."""
    return (db.ler_config(CHAVE, {}) or {}).get("pedido") or None


def mudar_o_pedido(**campos):
    def alterar(dados):
        if dados.get("pedido"):
            dados["pedido"].update(campos)
    db.atualizar_config(CHAVE, alterar, {})


def pedir(mandados, quantos=0, segurar=False, agora=None):
    """
    Abre um pedido com os vídeos mandados sem o Postei ✅ ([(id_unico, chave, enviado_em, item)]): quantos vão agora (0: todos) e, com
    segurar, só os que o Claude for liberando, depois de olhar cada um. O que já voltou há menos de DIAS_ATE_VOLTAR e o que ficou de
    lado não entram. Devolve quantos entraram, ou None com um pedido ainda andando.
    """
    if pedido():
        return None
    agora = _agora(agora)
    voltou_ha_pouco = (agora - timedelta(days=DIAS_ATE_VOLTAR)).strftime(FORMATO)
    abertos, entram = {mandado[0]: mandado for mandado in mandados}, 0
    with db.conexao() as con:
        _criar_a_tabela(con)
        antes = {linha[0]: linha[1:] for linha in con.execute(
            "SELECT id_unico, estado, passos, mandado_em FROM shopee_video_nao_postados").fetchall()}
        for id_unico, (estado, _passos, _quando) in antes.items():
            if id_unico not in abertos and estado != DE_LADO:
                con.execute("DELETE FROM shopee_video_nao_postados WHERE id_unico = ?", (id_unico,))
        for id_unico, chave, enviado_em, item in abertos.values():
            estado, passos, quando = antes.get(id_unico, ("", "", ""))
            if estado == DE_LADO or estado == MANDADO and (quando or "") >= voltou_ha_pouco:
                continue
            entram += 1
            if passos and estado != MANDADO:
                con.execute("UPDATE shopee_video_nao_postados SET estado = ?, porque = '' WHERE id_unico = ?", (ACHADO, id_unico))
            else:
                con.execute("INSERT OR REPLACE INTO shopee_video_nao_postados (id_unico, chave, enviado_em, item, estado) "
                            "VALUES (?, ?, ?, ?, ?)", (id_unico, chave, enviado_em, item or "", PROCURAR))
    if entram:
        _falhas.clear()
        db.salvar_config(CHAVE, {"pedido": {"em": agora.strftime(FORMATO), "quantos": int(quantos or 0), "segurar": bool(segurar),
                                            "mandados": 0, "segundas": []}})
    return entram


def fechar():
    """O pedido acabou: as sobras saem do disco, e os que ficaram na fila esperam o próximo."""
    db.salvar_config(CHAVE, {})
    shutil.rmtree(PASTA, ignore_errors=True)


def arquivo(chave):
    return os.path.join(PASTA, f"{chave}.mp4")


def arquivo_da_segunda(msg):
    return os.path.join(PASTA, f"segunda_{msg}.mp4")


def segundas_de(video, atual=None):
    """Os arquivos das 2ªs versões que chegaram até ESPERA_DA_SEGUNDA depois deste vídeo: a capa diz se uma é dele."""
    mandado = datetime.strptime(video["enviado_em"], FORMATO)
    return [arquivo_da_segunda(segunda["msg"]) for segunda in (atual or pedido() or {}).get("segundas") or []
            if timedelta(0) <= datetime.strptime(segunda["em"], FORMATO) - mandado <= ESPERA_DA_SEGUNDA]


# --- Os passos, como estão na conversa ---

def _os_de_copiar(mensagem):
    """[(onde começa, o texto)] do que se copia com um toque na mensagem: o Telegram conta os lugares em UTF-16."""
    cru = (mensagem.message or "").encode("utf-16-le")
    return [(len(cru[:parte.offset * 2].decode("utf-16-le")), cru[parte.offset * 2:(parte.offset + parte.length) * 2].decode("utf-16-le"))
            for parte in mensagem.entities or () if type(parte).__name__ == "MessageEntityCode"]


def _botoes(mensagem):
    return [botao for linha in getattr(getattr(mensagem, "reply_markup", None), "rows", None) or [] for botao in linha.buttons]


def chave_dos_passos(mensagem):
    """A chave do vídeo no Postei ✅ embaixo da mensagem; "" sem ele."""
    dados = [(getattr(botao, "data", None) or b"").decode("utf-8", "ignore") for botao in _botoes(mensagem)]
    return next((dado[len(DO_POSTEI):] for dado in dados if dado.startswith(DO_POSTEI)), "")


def dos_passos(mensagem):
    """
    O que a mensagem dos passos diz (assistente_shopee_video.montar_mensagem): {"titulo", "nomes", "comentario", "link", "produtos",
    "narrado", "feito_por_ia", "mudo"}.
    """
    texto, copiar = mensagem.message or "", _os_de_copiar(mensagem)
    postar, comentar = texto.find("📝"), texto.find("4️⃣")
    do_titulo = [dito for lugar, dito in copiar if postar <= lugar < comentar] if postar >= 0 else []
    link = next((botao.url for botao in _botoes(mensagem) if getattr(botao, "url", None)), "")
    no_texto = re.search(r"🔗 (https?://\S+)", texto)
    produtos = re.findall(r"^(?:\d+\. )?(.+): R\$ ([\d.,]+), comissão ([\d,]+)%$", texto, re.MULTILINE)
    return {"titulo": do_titulo[0] if do_titulo else "", "nomes": do_titulo[1:],
            "comentario": next((dito for lugar, dito in copiar if 0 <= comentar <= lugar), ""),
            "link": link or (no_texto.group(1) if no_texto else ""),
            "produtos": [{"nome": nome, "preco": _numero(preco), "comissao": _numero(comissao)} for nome, preco, comissao in produtos],
            "narrado": "Narração por voz de IA" in texto, "feito_por_ia": "Vídeo feito por IA" in texto,
            "mudo": "Vídeo sem som" in texto}


def _numero(escrito):
    return float(escrito.replace(".", "").replace(",", ".") or 0)


# --- A conta principal, no divulgacao_canal ---

async def _a_conversa(client):
    import conta_reserva   # o número do bot, pelo token do .env
    return await client.get_input_entity(conta_reserva.id_do_bot())


async def achar_na_conversa(client):
    """
    Lê a conversa do mais novo para o mais velho até o vídeo mais antigo da lista e guarda os passos e o vídeo de cada um. O que a
    conversa não tem mais fica de fora. Devolve quantos achou.
    """
    procurados = {video["chave"]: video for video in na_lista(PROCURAR)}
    if not procurados:
        return 0
    desde = (datetime.strptime(min(video["enviado_em"] for video in procurados.values()), FORMATO).replace(tzinfo=fuso_horario)
             - timedelta(hours=1))
    achados, segundas, esperando = {}, [], None
    async for mensagem in client.iter_messages(await _a_conversa(client)):
        if mensagem.date < desde:
            break
        chave = chave_dos_passos(mensagem)
        if chave:
            esperando = (chave, mensagem.date, dos_passos(mensagem)) if chave in procurados and chave not in achados else None
        elif getattr(mensagem, "video", None) and not mensagem.out:
            if (mensagem.message or "").startswith(COMECO_DA_SEGUNDA):
                segundas.append({"msg": mensagem.id, "em": mensagem.date.astimezone(fuso_horario).strftime(FORMATO)})
            elif esperando:
                if esperando[1] - mensagem.date <= ENTRE_O_VIDEO_E_OS_PASSOS:
                    achados[esperando[0]] = (mensagem.id, esperando[2])
                esperando = None
    # As 2ªs versões primeiro: o painel só olha a lista depois de todos saírem de PROCURAR.
    mudar_o_pedido(segundas=segundas)
    for chave, video in procurados.items():
        if chave in achados and achados[chave][1]["titulo"] and achados[chave][1]["link"]:
            mudar(video["id_unico"], estado=ACHADO, msg=achados[chave][0], passos=achados[chave][1])
        else:
            mudar(video["id_unico"], estado=FORA, porque=SEM_NA_CONVERSA)
    registro_processos.registrar("divulgacao", PROCESSO, "conversa lida", f"{len(achados)} de {len(procurados)} achado(s); "
                                 f"{len(segundas)} com a 2ª versão no período", ok=bool(achados))
    return len(achados)


async def _trazer(client, conversa, msg, destino):
    """O vídeo da mensagem no servidor. False quando ela não está mais lá."""
    if os.path.exists(destino):
        return True
    mensagem = await client.get_messages(conversa, ids=msg)
    if not getattr(mensagem, "video", None):
        return False
    parcial = destino[:-len(".mp4")] + ".parcial.mp4"
    await client.download_media(mensagem, file=parcial)
    os.replace(parcial, destino)
    return True


async def baixar(client):
    """Traz um dos vídeos que vão agora, com as 2ªs versões que podem ser dele. True quando havia um."""
    fila = na_lista(BAIXAR)
    if not fila:
        return False
    video = fila[0]
    os.makedirs(PASTA, exist_ok=True)
    try:
        conversa = await _a_conversa(client)
        veio = await _trazer(client, conversa, video["msg"], arquivo(video["chave"]))
        for segunda in (pedido() or {}).get("segundas") or [] if veio else []:
            if arquivo_da_segunda(segunda["msg"]) in segundas_de(video):
                await _trazer(client, conversa, segunda["msg"], arquivo_da_segunda(segunda["msg"]))
    except Exception as erro:
        _falhas[video["id_unico"]] = _falhas.get(video["id_unico"], 0) + 1
        logger.warning(f"⚠️ [Não postados] O vídeo não baixou da conversa: {type(erro).__name__}")
        if _falhas[video["id_unico"]] < VEZES_DO_DOWNLOAD:
            return False
        veio = False
    mudar(video["id_unico"], **({"estado": BAIXADO} if veio else {"estado": FORA, "porque": SEM_O_ARQUIVO}))
    return True


async def loop_da_conta(client):
    """No divulgacao_canal: com um pedido aberto, acha os vídeos na conversa do Rafael com o bot e baixa os que vão agora."""
    while True:
        try:
            if pedido():
                await achar_na_conversa(client)
                while await baixar(client):
                    pass
        except Exception as erro:
            logger.warning(f"⚠️ [Não postados] A conversa não foi lida: {type(erro).__name__}")
        await asyncio.sleep(ESPERA_DO_LACO)

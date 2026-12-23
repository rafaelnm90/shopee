"""
A apresentação dos canais do Rafael: a descrição que a pessoa lê no Telegram antes de entrar, com o que ela ganha ali,
como usar e os outros dois lugares dele. O Telegram já mostra o link do próprio canal ao lado, e ele não entra no texto.

Quem põe é o bot_mestre, ao ligar (por_a_apresentacao_dos_canais), uma vez por texto: o de antes fica guardado no banco
(chave apresentacao_canais), e o que o Rafael mudou à mão depois fica como ele deixou. Sem o nome da Shopee nos textos,
que os termos do programa de afiliados não deixam na mídia do afiliado (item 2.3 a); os endereços são os de sempre.
Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Canal principal.
"""
import logging
from datetime import datetime

import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger("Apresentacao_Canais")

CHAVE = "apresentacao_canais"
PROCESSO = "apresentação dos canais"
MAXIMO = 255   # o que o Telegram aceita na descrição de um canal ou grupo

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
        "🤝 Grupo de afiliados, de graça. Peça um produto e receba as opções com o link, baixe vídeos do TikTok, Instagram "
        "e Pinterest e poste os seus.\n\n"
        "🎬 Vídeos prontos: t.me/shopee_video_afiliado\n"
        "🔥 Vídeos em alta: t.me/acervo_viral_shopee"),
}

POSTA, MUDADA_A_MAO, RECUSADA = "posta", "mudada à mão, ficou como estava", "o Telegram recusou"


def _igual(um, outro):
    """O mesmo texto, sem contar os espaços e as linhas em branco, que o Telegram arruma."""
    return " ".join((um or "").split()) == " ".join((outro or "").split())


async def aplicar(bot, lugares, agora=None):
    """
    Põe em cada lugar ({nome do lugar: chat_id}) o texto dele que ainda não foi posto e devolve {lugar: estado}. O texto
    que estava lá fica guardado. O que o Rafael escreveu à mão por cima do nosso não é trocado; o que o Telegram recusou
    tenta de novo da próxima vez que o bot ligar.
    """
    agora, estados = agora or datetime.now(fuso_horario), {}
    for lugar, chat in lugares.items():
        texto, guardado = TEXTOS.get(lugar), (db.ler_config(CHAVE, {}) or {}).get(lugar) or {}
        if not texto or not chat or guardado.get("texto") == texto:
            continue
        try:
            no_ar = (await bot.get_chat(chat)).description or ""
            if guardado and not _igual(no_ar, guardado["texto"]):
                estado = MUDADA_A_MAO
            else:
                if not _igual(no_ar, texto):
                    await bot.set_chat_description(chat, texto)
                estado = POSTA
        except Exception as e:
            logger.error(f"❌ [Apresentação] O texto novo de {lugar} não entrou: {type(e).__name__}")
            estados[lugar] = RECUSADA
            registro_processos.registrar("bot_mestre", PROCESSO, RECUSADA, lugar, ok=False)
            continue
        # O "antes" é sempre o do Rafael, de antes do 1º texto do robô: é ele que volta, se o Rafael pedir.
        novo = {"texto": texto, "antes": guardado.get("antes", no_ar), "em": agora.strftime("%Y-%m-%d %H:%M"), "estado": estado}

        def guardar(dados, lugar=lugar, novo=novo):
            dados[lugar] = novo
        db.atualizar_config(CHAVE, guardar)
        estados[lugar] = estado
        registro_processos.registrar("bot_mestre", PROCESSO, estado, lugar, ok=estado == POSTA or None)
        logger.info(f"📇 [Apresentação] {lugar}: {estado}.")
    return estados

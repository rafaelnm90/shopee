"""
A apresentação dos canais do Rafael: o nome, que a busca do Telegram usa para mostrar o canal a quem procura, e a descrição
que a pessoa lê antes de entrar, com o que ela ganha ali, como usar e os outros dois lugares dele. O Telegram já mostra o link
do próprio canal ao lado, e ele não entra no texto.

Quem põe é o bot_mestre, ao ligar (por_a_apresentacao_dos_canais), uma vez por texto: o de antes fica guardado no banco
(chave apresentacao_canais), e o que o Rafael mudou à mão depois fica como ele deixou. Sem o nome da Shopee, que os termos do
programa de afiliados não deixam na mídia do afiliado (item 2.3 a); os endereços são os de sempre. Os nomes são a escolha do
Rafael na P454, e as descrições, uma decisão do Claude pela P449 1: DECISOES.md, Canal principal.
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

# A palavra "vídeos" é a que as pessoas digitam na busca (olhar_canais.BUSCAS); o fim é o nome que os membros já conhecem.
NOMES = {
    "canal": "Vídeos Prontos para Afiliados | Acervo",
    "viral": "Vídeos Virais para Afiliados | Acervo Viral",
}

POSTA, MUDADA_A_MAO, RECUSADA = "posta", "mudada à mão, ficou como estava", "o Telegram recusou"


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

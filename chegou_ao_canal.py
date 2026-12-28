"""
O post que chegou ao canal sem o bot ficar sabendo (pergunta do Rafael de 27/12/2026, 10h20: "Pq q as msg do dia 10 e 23 de
dezembro não saíram automaticamente do grupo?").

O bot manda um texto ou um vídeo, o Telegram publica, e a rede cai antes de a resposta voltar: o bot vê um erro, não sabe o número da
mensagem e acha que ela não saiu. Em 10/12/2026, às 15h11, foi assim com um convite do Canal Afiliados: sem o número, ele não entrou na
faxina das 3h (a tabela lixeira_mensagens) e ficou no canal até o Rafael ver. Num vídeo, a nova tentativa, minutos depois, manda o mesmo
outra vez.

Quem lê os canais é a conta principal do Rafael, no divulgacao_canal. No erro de rede, o bot deixa o pedido no banco (para onde foi, o
texto e a hora), a conta procura a mensagem em poucos segundos, só lendo, e devolve o número: o bot segue como se a resposta tivesse
chegado (procurar). O texto que é da faxina entra nela também quando o bot já não espera mais (na_faxina).

O Telegram só deixa o bot apagar mensagem de até 48 h. A que a faxina não conseguiu tirar nesse prazo, a conta principal, dona dos canais,
apaga (apagar_as_antigas), só as que estão na lixeira_mensagens. E a sobra que alguém viu no canal entra nela pelo começo do texto e pela
hora, num pedido cifrado do Claude (avisar.yml, acao=sobra-no-canal).

Usado por: bot_mestre (mandar_ao_canal) e divulgacao_canal (loop_da_conta). Decisão do Claude pela P449 1: DECISOES.md, Canal principal.

    python3 chegou_ao_canal.py cifrar ARQUIVO.json     no ambiente do Claude: {"lugar", "texto", "quando"}
    python3 chegou_ao_canal.py sobra TEXTO_CIFRADO     no servidor: acha a mensagem e a apaga
"""
import asyncio
import html
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import db
import faxina_viral
import pedidos_do_canal
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

ROBO = "divulgacao"
PROCESSO = "post sem resposta do Telegram"
PROCESSO_DAS_ANTIGAS = "faxina dos textos: pela conta principal"
CHAVE = "posts_sem_resposta"
ESPERANDO, CHEGOU, NAO_CHEGOU, SEM_OLHAR = "esperando", "chegou", "não chegou", "não deu para olhar"

ESPERA_DO_BOT = 45                         # s que o bot espera a conta dizer
ESPERA_DO_LACO = 3                         # s entre uma olhada no banco e outra
VALIDADE = 30 * 60                         # s: com a rede fora, a conta tenta por esse tempo
OLHAR_DE_NOVO = 20                         # s depois do pedido: antes disso, a que não está lá ainda pode aparecer
ANTES, DEPOIS = 60, 10 * 60                # s em volta da hora do envio em que a mensagem é procurada
QUANTAS = 60                               # mensagens olhadas em cada busca
MINIMO_DE_LETRAS = 12                      # menos que isso não diz qual é a mensagem
GUARDADOS = 20                             # pedidos já respondidos que ficam no banco
# O prazo do Telegram para o bot, com folga, o tempo entre uma faxina da conta e outra, a espera da que não saiu e quando ela desiste.
PRAZO_DO_BOT = timedelta(hours=47)
ESPERA_DAS_ANTIGAS = 15 * 60
ESPERA_DA_QUE_FALHOU = 6 * 3600
DESISTE_EM = timedelta(days=60)
_falhou_em = {}                            # {a linha da lista: time.monotonic() da última tentativa que não deu certo}

_TAGS = re.compile(r"<[^>]{1,300}>")


def _letras(texto):
    """O texto só com as letras e os números, sem a marcação do HTML: o que o bot mandou e o que está no canal, iguais."""
    return re.sub(r"[\W_]+", "", html.unescape(_TAGS.sub(" ", str(texto or ""))).lower())


# --- O lado do bot ---

def pedir(chat, texto, desde, topico=None, na_faxina=False, validade=VALIDADE):
    """Deixa o pedido no banco e devolve o número dele; None quando o texto é curto demais para reconhecer ou o banco falhou."""
    if len(_letras(texto)) < MINIMO_DE_LETRAS:
        return None

    def por(dados):
        numero = int(dados.get("ultimo") or 0) + 1
        pedidos = [p for p in dados.get("pedidos") or []]
        esperando = [p for p in pedidos if p["estado"] == ESPERANDO]
        respondidos = [p for p in pedidos if p["estado"] != ESPERANDO][-GUARDADOS:]
        dados.update(ultimo=numero, pedidos=respondidos + esperando + [{
            "id": numero, "chat": str(chat), "texto": str(texto)[:1500], "desde": float(desde), "topico": topico,
            "na_faxina": bool(na_faxina), "estado": ESPERANDO, "pedido_em": time.time(), "vale_ate": time.time() + validade}])
        return numero
    return db.atualizar_config(CHAVE, por)


def _o_pedido(numero):
    return next((p for p in db.ler_config(CHAVE, {}).get("pedidos") or [] if p["id"] == numero), {})


async def esperar(numero, limite=None, pausa=1.0):
    """O pedido respondido pela conta, ou como está depois de limite segundos (ESPERA_DO_BOT)."""
    fim = time.monotonic() + (ESPERA_DO_BOT if limite is None else limite)
    while True:
        pedido = _o_pedido(numero)
        if pedido.get("estado") != ESPERANDO or time.monotonic() >= fim:
            return pedido
        await asyncio.sleep(pausa)


async def procurar(chat, texto, desde, topico=None, na_faxina=False, limite=None):
    """
    O número da mensagem que chegou ao canal sem o Telegram responder ao bot; None quando ela não está lá ou a conta não respondeu a tempo.
    desde: a hora do envio (time.time()); topico: o do grupo com tópicos.
    """
    numero = pedir(chat, texto, desde, topico, na_faxina)
    return (await esperar(numero, limite)).get("mensagem") if numero else None


# --- O lado da conta principal ---

def _topico_da(mensagem):
    """O id do tópico em que a mensagem está, ou None no Geral e fora dos grupos com tópicos."""
    resposta = getattr(mensagem, "reply_to", None)
    if not getattr(resposta, "forum_topic", False):
        return None
    return getattr(resposta, "reply_to_top_id", None) or getattr(resposta, "reply_to_msg_id", None)


def e_a_mensagem(mensagem, pedido):
    """
    É a mensagem do pedido: a hora do envio, o tópico e o texto, que começa igual (o pedido da sobra só tem o começo). A da faxina é só
    texto e nunca a fixada.
    """
    quando = mensagem.date.timestamp()
    if not pedido["desde"] - ANTES <= quando <= pedido["desde"] + DEPOIS:
        return False
    if (pedido.get("topico") or None) != _topico_da(mensagem):
        return False
    # O .photo do Telethon também dá a foto da prévia do link: quem diz é o tipo da mídia.
    if pedido.get("na_faxina") and (getattr(mensagem, "pinned", False) or type(getattr(mensagem, "media", None)).__name__
                                    in ("MessageMediaPhoto", "MessageMediaDocument")):
        return False
    return _letras(getattr(mensagem, "raw_text", "")).startswith(_letras(pedido["texto"]))


async def achar(client, pedido):
    """A mensagem do pedido no canal, ou None. No pedido ficam as contas do que estava lá na hora do envio: "na_hora" e "com_o_texto"."""
    ate = pedido["desde"] + DEPOIS
    antes_de = datetime.fromtimestamp(ate, timezone.utc) if ate < time.time() else None
    entidade = await client.get_entity(int(pedido["chat"]))
    pedido.update(na_hora=0, com_o_texto=0)
    async for mensagem in client.iter_messages(entidade, limit=QUANTAS, offset_date=antes_de):
        if mensagem.date.timestamp() < pedido["desde"] - ANTES:
            break
        pedido["na_hora"] += 1
        pedido["com_o_texto"] += _letras(getattr(mensagem, "raw_text", "")).startswith(_letras(pedido["texto"]))
        if e_a_mensagem(mensagem, pedido):
            return mensagem
    return None


def _responder(numero, estado, **mais):
    def por(dados):
        for pedido in dados.get("pedidos") or []:
            if pedido["id"] == numero:
                pedido.update(estado=estado, **mais)
    db.atualizar_config(CHAVE, por)


def por_na_faxina(chat, numero, quando):
    """A mensagem na lista da faxina das 3h, uma vez só, com a hora em que ela saiu (time.time()). Usada também pelo bot_mestre."""
    with db.conexao() as conexao:
        if not conexao.execute("SELECT 1 FROM lixeira_mensagens WHERE chat_id = ? AND msg_id = ?", (str(chat), numero)).fetchone():
            conexao.execute("INSERT INTO lixeira_mensagens (msg_id, chat_id, data_inclusao) VALUES (?, ?, ?)",
                            (numero, str(chat), datetime.fromtimestamp(quando, fuso_horario).strftime("%Y-%m-%d %H:%M:%S")))


async def atender(client):
    """Responde os pedidos que esperam. Devolve quantos respondeu."""
    respondidos = 0
    for pedido in [p for p in db.ler_config(CHAVE, {}).get("pedidos") or [] if p["estado"] == ESPERANDO]:
        try:
            mensagem = await achar(client, pedido)
        except Exception as erro:
            # A rede que derrubou o envio também pode estar fora para a conta: fica para a olhada seguinte.
            if time.time() < pedido["vale_ate"]:
                continue
            _responder(pedido["id"], SEM_OLHAR)
            registro_processos.registrar(ROBO, PROCESSO, SEM_OLHAR, type(erro).__name__, ok=None)
            respondidos += 1
            continue
        if mensagem is None:
            if time.time() - pedido["pedido_em"] >= OLHAR_DE_NOVO:
                _responder(pedido["id"], NAO_CHEGOU, na_hora=pedido.get("na_hora", 0), com_o_texto=pedido.get("com_o_texto", 0))
                registro_processos.registrar(ROBO, PROCESSO, NAO_CHEGOU, ok=None)
                respondidos += 1
            continue
        if pedido["na_faxina"]:
            por_na_faxina(pedido["chat"], mensagem.id, mensagem.date.timestamp())
        _responder(pedido["id"], CHEGOU, mensagem=mensagem.id)
        registro_processos.registrar(ROBO, PROCESSO, CHEGOU, "texto da faxina" if pedido["na_faxina"] else "vídeo ou oferta", ok=True)
        respondidos += 1
    return respondidos


async def apagar_as_antigas(client, agora=None):
    """
    As mensagens da faxina que passaram do prazo do Telegram para o bot, apagadas pela conta principal. Devolve quantas saíram. A que nem
    ela consegue fica para daqui a ESPERA_DA_QUE_FALHOU e sai da lista com DESISTE_EM.
    """
    agora = agora or datetime.now(fuso_horario)
    formato = "%Y-%m-%d %H:%M:%S"
    with db.conexao() as conexao:
        linhas = conexao.execute("SELECT id, msg_id, chat_id, data_inclusao FROM lixeira_mensagens WHERE data_inclusao < ?",
                                 ((agora - PRAZO_DO_BOT).strftime(formato),)).fetchall()
    linhas = [linha for linha in linhas if time.monotonic() - _falhou_em.get(linha[0], -ESPERA_DA_QUE_FALHOU) >= ESPERA_DA_QUE_FALHOU]
    fora, erros = [], []
    for linha, mensagem, chat, incluida in linhas:
        try:
            await client.delete_messages(await client.get_entity(int(chat)), [int(mensagem)])
            fora.append(linha)
        except Exception as erro:
            erros.append(type(erro).__name__)
            _falhou_em[linha] = time.monotonic()
            if str(incluida) < (agora - DESISTE_EM).strftime(formato):
                fora.append(linha)
    if fora:
        with db.conexao() as conexao:
            conexao.executemany("DELETE FROM lixeira_mensagens WHERE id = ?", [(linha,) for linha in fora])
    if linhas:
        apagadas = len(linhas) - len(erros)
        registro_processos.registrar(ROBO, PROCESSO_DAS_ANTIGAS, f"{apagadas} de {len(linhas)}", ", ".join(sorted(set(erros))),
                                     ok=None if erros else True)
    return len(linhas) - len(erros)


async def loop_da_conta(client):
    """No divulgacao_canal: responde os pedidos do bot em poucos segundos e, de tempos em tempos, apaga as que ele não consegue mais."""
    proxima = 0.0
    while True:
        try:
            atendeu = await atender(client)
            if atendeu or time.monotonic() >= proxima:
                await apagar_as_antigas(client)
                proxima = time.monotonic() + ESPERA_DAS_ANTIGAS
        except Exception as erro:
            logger.warning(f"⚠️ [Post sem resposta] A olhada não deu certo: {type(erro).__name__}")
        await asyncio.sleep(ESPERA_DO_LACO)


# --- A sobra que alguém viu no canal (avisar.yml, acao=sobra-no-canal) ---

LUGARES = {"canal": int(pedidos_do_canal.CANAL), "viral": faxina_viral.ACERVO_VIRAL_ID, "central": -1004460669033}


class PedidoRecusado(Exception):
    """O que veio cifrado não diz qual é a mensagem (o texto é fixo, sem o dado)."""


def abrir_o_pedido(texto_cifrado, valor_chave):
    """{"lugar", "texto", "quando"} do Claude, conferidos: (o chat, o começo do texto, a hora do post em time.time())."""
    from cryptography.fernet import Fernet
    dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    if not isinstance(dados, dict) or dados.get("lugar") not in LUGARES:
        raise PedidoRecusado("lugar desconhecido")
    if len(_letras(dados.get("texto"))) < MINIMO_DE_LETRAS:
        raise PedidoRecusado("o começo do texto é curto demais")
    try:
        quando = datetime.strptime(str(dados.get("quando")), "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)
    except ValueError:
        raise PedidoRecusado("sem a hora do post (AAAA-MM-DD HH:MM)")
    return LUGARES[dados["lugar"]], dados["texto"], quando.timestamp()


def _o_que_havia_la(pedido):
    """Na que não foi achada, só contagens: se ela já saiu do canal ou se está lá com outro texto, fixada ou com foto."""
    if "na_hora" not in pedido:
        return ""
    return f" (na hora dela havia {pedido['na_hora']} mensagem(ns), {pedido.get('com_o_texto', 0)} com esse começo)"


async def tirar_a_sobra(chat, texto, quando, limite=50):
    """Pede à conta principal a mensagem do canal e espera: (o estado, se ela já saiu da lista da faxina, quer dizer, foi apagada)."""
    numero = pedir(chat, texto, quando, na_faxina=True)
    pedido = await esperar(numero, limite) if numero else {}
    if pedido.get("estado") != CHEGOU:
        return (pedido.get("estado") or SEM_OLHAR) + _o_que_havia_la(pedido), False
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        with db.conexao() as conexao:
            if not conexao.execute("SELECT 1 FROM lixeira_mensagens WHERE chat_id = ? AND msg_id = ?",
                                   (str(chat), pedido["mensagem"])).fetchone():
                return CHEGOU, True
        await asyncio.sleep(1)
    return CHEGOU, False


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] not in ("cifrar", "sobra"):
        print("uso: chegou_ao_canal.py cifrar ARQUIVO.json | sobra TEXTO_CIFRADO")
        return 2
    acao, valor = argumentos
    import registro_privado
    try:
        if acao == "cifrar":
            from cryptography.fernet import Fernet
            chave = os.getenv(registro_privado.VARIAVEL_CHAVE, "").strip()
            if not chave:
                print(f"❌ {registro_privado.VARIAVEL_CHAVE} ausente no ambiente")
                return 1
            with open(valor, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
            print(Fernet(chave).encrypt(json.dumps(dados, ensure_ascii=False).encode()).decode())
            return 0
        chat, texto, quando = abrir_o_pedido(valor, registro_privado.chave())
        estado, saiu = asyncio.run(tirar_a_sobra(chat, texto, quando))
        if estado != CHEGOU:
            print(f"❌ A mensagem não foi achada no canal: {estado}")
            return 1
        print("✅ Mensagem achada e apagada do canal." if saiu else
              "✅ Mensagem achada e na lista da faxina: sai às 3h ou, com mais de 2 dias, na próxima olhada da conta principal.")
        return 0
    except PedidoRecusado as erro:
        print(f"❌ Recusado: {erro}")
        return 1
    except Exception as erro:
        # Só o tipo: a mensagem de erro pode trazer o dado.
        print(f"❌ Falhou: {type(erro).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

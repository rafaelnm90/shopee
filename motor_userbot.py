"""
Robô motor_userbot (serviço motor_userbot_bot): uma conta de usuário do Telegram
(Telethon, sessão sessao_espiao) com dois trabalhos nos canais que ela enxerga.

Espião: captura os vídeos com link da Shopee postados nos canais-alvo (alvos_espiao)
para a fila de clonagem (configuracoes, chave fila_clonagem) e, em segundo plano,
pede à IA o nome do produto. Quem publica essa fila é o bot_mestre.

Espelhador: para cada rota (rotas_espelhador.py, no banco: origens -> destino), captura o
vídeo com link da Shopee, converte o link para afiliado e enfileira na fila do
banco (fila_espelhador.py). Um laço publica cada item no horário sorteado pelo
motor_filas, respeitando o atraso D+X e o teto diário da rota.

Também confere a cada minuto se alvos e rotas continuam acessíveis (status nos
painéis) e sincroniza os nomes dos tópicos de fórum.

Anti-duplicata (tabela registros_unicos): o mesmo link no mesmo contexto nas últimas
24 h, e o hash do arquivo de vídeo (últimos 1000 por contexto). O contexto é
"espiao", o chat de origem ou o destino de uma rota.

Posts do próprio sistema (esta conta ou o bot) são ignorados, menos no grupo
principal @shopee_video_afiliado: lá o bot posta e esses posts são espelhados de
propósito para outros canais.
"""
import os
import json
import asyncio
import re
from datetime import datetime, timedelta
from telethon import utils
from telethon import TelegramClient, events
from telethon.errors import ChannelPrivateError, FloodWaitError
from dotenv import load_dotenv
from utils import registrar_erro_json, chave_cache_ia, consultar_cache_ia, gravar_cache_ia
from motor_filas import calcular_horarios_distribuicao, aplicar_limite_diario_fila, ler_faixa_limite
from zoneinfo import ZoneInfo

load_dotenv()

FUSO_STR = "America/Sao_Paulo"
fuso_horario = ZoneInfo(FUSO_STR)

# Pasta dos vídeos baixados temporariamente.
os.makedirs("temp", exist_ok=True)

# Importar fuso já trava o processo no horário de Brasília.
from fuso import FUSO_STR, fuso_horario, configurar_logs

API_ID = int(os.getenv('API_ID'))
API_HASH = os.getenv('API_HASH')

from api_gemini import analisar_video_gemini
import api_shopee
from api_shopee import converter_link_shopee
from links_shopee import extrair_link_shopee
import etiquetas_dos_links
import legendas
from videos import calcular_hash_video, para_o_telethon, verificar_e_otimizar_video
import fila_espelhador
import rotas_espelhador
import rotas_sem_permissao  # a rota sem permissão no destino pausa depois de 7 dias (P384 1)
import canais_abertos  # os canais abertos que completam o dia fraco do Viral, lidos sem entrar neles
import nao_postados  # os vídeos mandados que o Rafael ainda não postou, de volta do grupo de onde vieram
import pack_de_videos  # os vídeos do pack que o Rafael comprou (P458 2)
import videos_dos_campeoes  # vídeos novos dos produtos que já venderam pelos vídeos dele
import video_do_produto  # o vídeo do produto que ele escolhe pelo link
import links_grupos  # atalhos dos grupos nos painéis
import registro_processos  # cada processo, 3 dias, para o checkup do dia
import conta_reserva  # a conta nova do Rafael se a principal for banida (P412 e P413)

LIMITE_REGISTROS_HASH = 1000  # hashes de vídeo guardados por contexto na anti-duplicata

logger = configurar_logs(__name__)

def limpar_travas_fantasma(nome_sessao):
    """Apaga os .session-journal/.session.lock que um desligamento forçado deixa e que travam a sessão do Telethon."""
    import glob
    import os
    arquivos_trava = glob.glob(f"{nome_sessao}.session-journal") + glob.glob(f"{nome_sessao}.session.lock")
    for arquivo in arquivos_trava:
        try:
            os.remove(arquivo)
            logger.info(f"🧹 [Auto-cura] Trava fantasma de crash removida: {arquivo}")
        except Exception as e:
            logger.error(f"❌ [Auto-cura] Falha ao tentar remover trava {arquivo}: {e}")

# Só quando este arquivo roda como serviço, antes de o TelegramClient abrir a sessão.
# O bot_mestre também importa este módulo (via painel_espelhos) e não pode apagar a
# trava de uma sessão que o serviço motor_userbot está usando naquele momento.
if __name__ == "__main__":
    limpar_travas_fantasma('sessao_espiao')

# Conta da sessao_espiao: ainda não identificada no log (este robô não registra o
# get_me() ao iniciar). Ela precisa estar dentro de todos os canais vigiados; canal em
# que ela não está, este robô não enxerga. Outras sessões do servidor:
#   sessao_divulgacao         -> conta principal (@Rafaelnm, id 1226920464)
#   sessao_espelhador_isolado -> conta secundária (sem @, id 8940405855)
client = TelegramClient('sessao_espiao', API_ID, API_HASH)

import db
import random

def carregar_alvos():
    """Canais vigiados pelo Espião: "<chat>" ou "<chat>:<tópico>"."""
    dados = db.ler_config("alvos_espiao", padrao={"alvos": []})
    return dados.get("alvos", [])

def ler_excecao_ponte():
    """
    Destino configurado no painel dos Autorais (a "ponte"), em minúsculas, ou None.
    O Espião sempre escuta esse chat, mesmo que ele não esteja na lista de alvos.
    """
    dados = db.ler_config("autorais_config", padrao={})
    val = str(dados.get("destino", "")).strip().lower()
    return val if val else None

def garantir_tabela_registros_unicos():
    """Cria a tabela da anti-duplicata (links já espelhados e hashes de vídeo), se faltar."""
    with db.conexao() as conexao:
        conexao.execute('''
            CREATE TABLE IF NOT EXISTS registros_unicos (
                identificador TEXT,
                contexto TEXT,
                tipo TEXT,
                data_registro TEXT,
                PRIMARY KEY (identificador, contexto)
            )
        ''')

def verificar_e_registrar_espelho(link_shopee, contexto="global"):
    """
    True se o link já foi visto neste contexto nas últimas 24 h. Se não foi,
    registra e devolve False. Em erro de banco devolve False (deixa passar).
    """
    agora = datetime.now()
    agora_str = agora.strftime("%Y-%m-%d %H:%M:%S")
    # O corte sai do mesmo relógio da gravação, o de Brasília: o 'now' do SQLite é a hora de Londres e encurtava as 24 h.
    corte = (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
        
            cursor.execute("DELETE FROM registros_unicos WHERE tipo = 'espelho' AND contexto = ? AND data_registro <= ?", (contexto, corte))
        
            cursor.execute("SELECT 1 FROM registros_unicos WHERE identificador = ? AND contexto = ? AND tipo = 'espelho'", (link_shopee, contexto))
            existe = cursor.fetchone()
        
            if existe:
                return True
            
            cursor.execute("INSERT INTO registros_unicos (identificador, contexto, tipo, data_registro) VALUES (?, ?, 'espelho', ?)", (link_shopee, contexto, agora_str))
        return False
    except Exception as e:
        logger.error(f"❌ Erro ao verificar espelho no SQLite: {e}")
        return False

def verificar_e_registrar_hash(hash_video, contexto="global"):
    """
    True se o hash já existe neste contexto. Se não existe, registra (guardando
    só os LIMITE_REGISTROS_HASH mais recentes) e devolve False. Erro devolve False.
    """
    agora_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
        
            cursor.execute("SELECT 1 FROM registros_unicos WHERE identificador = ? AND contexto = ? AND tipo = 'hash'", (hash_video, contexto))
            existe = cursor.fetchone()
        
            if existe:
                return True
            
            cursor.execute("INSERT INTO registros_unicos (identificador, contexto, tipo, data_registro) VALUES (?, ?, 'hash', ?)", (hash_video, contexto, agora_str))
        
            cursor.execute(f"DELETE FROM registros_unicos WHERE tipo = 'hash' AND contexto = ? AND identificador NOT IN (SELECT identificador FROM registros_unicos WHERE tipo = 'hash' AND contexto = ? ORDER BY data_registro DESC LIMIT {LIMITE_REGISTROS_HASH})", (contexto, contexto))
        
        return False
    except Exception as e:
        logger.error(f"❌ Erro ao verificar hash no SQLite: {e}")
        return False

def ler_fila_clonagem():
    """Fila do Espião (configuracoes, chave fila_clonagem), publicada pelo bot_mestre."""
    return db.ler_config("fila_clonagem", {"fila": []})

def salvar_fila_clonagem(dados):
    db.salvar_config("fila_clonagem", dados)

def novo_id_de_clone():
    """O id de um clone da fila: clone_<segundos de agora>_<4 dígitos>. O arquivo do vídeo leva o mesmo id."""
    return f"clone_{int(datetime.now().timestamp())}_{random.randint(1000, 9999)}"


def salvar_na_fila_clonagem(caminho_video, link_shopee, chat_origem="Desconhecida", nome_origem=None, msg_id=None,
                            id_unico=None):
    """Acrescenta um vídeo capturado pelo Espião à fila de clonagem, ainda não processado."""
    id_unico = id_unico or novo_id_de_clone()
    data_captura = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    nome_origem_str = str(nome_origem) if nome_origem else str(chat_origem)
    
    try:
        dados = ler_fila_clonagem()
        item = {
            "id": id_unico,
            "chat_origem": str(chat_origem),
            "nome_origem": nome_origem_str,
            "msg_id": msg_id,
            "caminho_video": caminho_video,
            "link_original": link_shopee,
            "processado": False,
            "data_captura": data_captura
        }
        dados.setdefault("fila", []).append(item)
        salvar_fila_clonagem(dados)
        logger.info(f"📦 Clone salvo de forma unificada no SQLite com sucesso (ID: {id_unico}).")
        registro_processos.registrar("espiao", "captura de vídeo", "na fila do Viral", ok=True)
    except Exception as e:
        logger.error(f"❌ Erro ao salvar na fila unificada do SQLite: {e}")
        registro_processos.registrar("espiao", "captura de vídeo", "falhou ao salvar", type(e).__name__, ok=False)

def registrar_historico_espiao(nome_grupo):
    """Soma +1 captura no total e no grupo (estatística mostrada no painel do Espião)."""
    historico = db.ler_config("historico_espiao", padrao={"total": 0, "grupos": {}})
    
    historico["total"] = historico.get("total", 0) + 1
    grupos = historico.get("grupos", {})
    grupos[nome_grupo] = grupos.get(nome_grupo, 0) + 1
    historico["grupos"] = grupos
    
    db.salvar_config("historico_espiao", historico)
    logger.info(f"📊 [Estatística] +1 vídeo contabilizado no SQLite para o grupo: {nome_grupo}")

async def gerar_legenda_com_ia_espelhador(caminho_video):
    """Pede à IA o nome do produto e as hashtags (legendas.PROMPT_NOME_E_HASHTAGS). Devolve o texto ou None."""
    return await analisar_video_gemini(caminho_video, legendas.PROMPT_NOME_E_HASHTAGS)

async def chat_do_evento(event):
    """
    O chat da mensagem nova; None quando a conta perdeu o acesso a ele (saiu ou foi
    tirada do canal, que ainda manda a última atualização): não há o que capturar.
    """
    try:
        return await event.get_chat()
    except ChannelPrivateError:
        logger.debug("🔒 Mensagem de um canal a que a conta não tem mais acesso: ignorada.")
        return None


# A última mensagem (qualquer uma) que chegou de cada grupo vigiado do Espião e de cada origem do
# Espelhador, pelo apelido do grupo (registro_processos.apelido, o mesmo do registro): o checkup
# diz, do grupo que parou de mandar vídeo com link, se ele continua mandando mensagem (a conta tem
# acesso e o grupo só não postou vídeo com link) ou se nada chegou dele (o grupo ficou quieto ou a
# conta perdeu o acesso). Fica na memória e vai ao banco a cada GRAVAR_ULTIMAS_A_CADA segundos;
# "desde" diz quando a anotação começou. Checkup de 06/11/2026.
CHAVE_DAS_ULTIMAS_MENSAGENS = "origens_ultima_mensagem"
GRAVAR_ULTIMAS_A_CADA = 300
# O vídeo que chega de um grupo vigiado sem link da Shopee reconhecido, por grupo (o apelido):
# o checkup diz quantos chegaram de cada grupo que parou de mandar vídeo com link.
PROCESSO_DO_VIDEO_SEM_LINK_ESPIAO = "vídeo sem link no grupo vigiado"
PROCESSO_DO_VIDEO_SEM_LINK_ESPELHADOR = "vídeo sem link na origem da rota"
_ultimas_mensagens = {"espiao": {}, "espelhador": {}}


def anotar_mensagem_da_origem(sistema, origem):
    """Anota (na memória) que chegou agora uma mensagem do grupo vigiado origem (como está na lista do painel)."""
    apelido = registro_processos.apelido(str(origem).lower())
    if apelido:
        _ultimas_mensagens[sistema][apelido] = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")


def gravar_ultimas_mensagens():
    """Junta no banco as últimas mensagens anotadas desde a última gravação (sem apagar as de antes)."""
    novas = {sistema: dict(marcas) for sistema, marcas in _ultimas_mensagens.items() if marcas}

    def juntar(dados):
        dados.setdefault("desde", datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"))
        for sistema, marcas in novas.items():
            dados.setdefault(sistema, {}).update(marcas)
        return True

    if not db.atualizar_config(CHAVE_DAS_ULTIMAS_MENSAGENS, juntar):
        return
    for sistema, marcas in novas.items():
        for apelido, momento in marcas.items():
            if _ultimas_mensagens[sistema].get(apelido) == momento:
                del _ultimas_mensagens[sistema][apelido]


async def gravar_ultimas_mensagens_loop():
    while True:
        await asyncio.sleep(GRAVAR_ULTIMAS_A_CADA)
        try:
            gravar_ultimas_mensagens()
        except Exception as e:
            logger.warning(f"⚠️ [Origens] Não gravei a última mensagem dos grupos: {type(e).__name__}")


# O que as conversas da conta (client.get_dialogs()) mostram de cada grupo vigiado do Espião e de cada origem do
# Espelhador: a hora da última mensagem do grupo (qualquer uma, de qualquer tópico), ou que ele não está nas conversas.
# Do grupo de que nada chegou ao robô, o checkup separa o que ficou quieto (a última nas conversas é tão velha quanto a
# anotada), o que postou sem a mensagem chegar ao robô (a das conversas é mais nova) e o que saiu das conversas da conta
# (a conta deixou o grupo ou perdeu o acesso). Lido ao ligar e de CONFERIR_AS_CONVERSAS_A_CADA em
# CONFERIR_AS_CONVERSAS_A_CADA segundos. Checkup de 03/12/2026: dois grupos vigiados sem mensagem havia 27 h, e os
# números não diziam qual dos três era.
PELAS_CONVERSAS = "pelas_conversas"
CONFERIR_AS_CONVERSAS_A_CADA = 6 * 3600


def _formas_do_grupo(entidade):
    """As formas com que um grupo pode estar na lista do painel: as que o interceptar_mensagem compara."""
    formas = [str(entidade.id), f"-100{entidade.id}"]
    if getattr(entidade, "username", None):
        formas.append(f"@{entidade.username.lower()}")
    return formas


def origens_do_espelhador():
    """As origens das rotas do Espelhador, como estão no painel, na ordem das rotas."""
    origens = []
    for rota in rotas_espelhador.ler().get("rotas", []):
        origens += [str(origem) for origem in rota.get("origens", [])]
        if "origem" in rota:
            origens.append(str(rota["origem"]))
    return origens


def anotar_pelas_conversas(dialogos, agora=None):
    """
    Grava, na chave das últimas mensagens (em PELAS_CONVERSAS), o que as conversas da conta mostram de cada grupo
    vigiado: {"em": quando, "espiao": {apelido: hora da última mensagem do grupo, ou None fora das conversas},
    "espelhador": {...}}. Devolve o que gravou.
    """
    ultimas = {}
    for dialogo in dialogos or []:
        entidade, data = getattr(dialogo, "entity", None), getattr(dialogo, "date", None)
        if entidade is None or data is None or getattr(entidade, "id", None) is None:
            continue
        momento = data.astimezone(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
        for forma in _formas_do_grupo(entidade):
            ultimas[forma] = momento
    agora = agora or datetime.now(fuso_horario)
    conferidas = {"em": agora.strftime("%Y-%m-%d %H:%M:%S"), "espiao": {}, "espelhador": {}}
    for sistema, origens in (("espiao", carregar_alvos()), ("espelhador", origens_do_espelhador())):
        for origem in origens:
            origem = str(origem).lower()
            apelido = registro_processos.apelido(origem)
            if apelido:
                conferidas[sistema][apelido] = ultimas.get(origem.split(":")[0])

    def juntar(dados):
        dados[PELAS_CONVERSAS] = conferidas
        return True

    db.atualizar_config(CHAVE_DAS_ULTIMAS_MENSAGENS, juntar)
    return conferidas


async def conferir_as_conversas_loop():
    """De tempos em tempos, lê as conversas da conta e anota a última mensagem de cada grupo vigiado."""
    while True:
        await asyncio.sleep(CONFERIR_AS_CONVERSAS_A_CADA)
        try:
            anotar_pelas_conversas(await client.get_dialogs())
        except Exception as e:
            logger.warning(f"⚠️ [Origens] Não li as conversas da conta: {type(e).__name__}")


@client.on(events.NewMessage)
async def interceptar_mensagem(event):
    """
    Espião: captura para a fila de clonagem o vídeo com link da Shopee postado num
    canal-alvo (ou tópico-alvo). Descarta post sem vídeo, link já capturado nas
    últimas 24 h e vídeo cujo arquivo (hash) já passou por aqui.
    """
    alvos = carregar_alvos()
    
    destino_autorais = ler_excecao_ponte()
    
    chat = await chat_do_evento(event)
    if chat is None:
        return
    chat_id = str(chat.id)
    chat_username = f"@{chat.username.lower()}" if getattr(chat, 'username', None) else ""
    
    # O alvo pode estar salvo com ou sem o -100; compara com as duas formas.
    chat_id_completo = f"-100{chat.id}" if not chat_id.startswith("-100") else chat_id
    
    eh_ponte = False
    if destino_autorais and destino_autorais in [chat_username, chat_id, chat_id_completo]:
        eh_ponte = True

    # A ponte dos Autorais é sempre escutada, mesmo fora da lista de alvos.
    if eh_ponte and destino_autorais not in [str(a).lower() for a in alvos]:
        alvos.append(destino_autorais)

    # Post desta conta ou do bot (ID = número antes do ":" no TELEGRAM_TOKEN) é do próprio sistema.
    try:
        me = await client.get_me()
        remetente_id = getattr(event, 'sender_id', None)
        
        bot_token = os.getenv('TELEGRAM_TOKEN', '')
        bot_oficial_id = int(bot_token.split(':')[0]) if ':' in bot_token else None
        
        foi_nossa_equipe = (remetente_id == me.id) or (remetente_id == bot_oficial_id)
    except Exception:
        foi_nossa_equipe = False

    # Decisão do Rafael (DECISOES.md, Canal Viral): no @shopee_video_afiliado os posts do
    # próprio sistema também são capturados, para serem espelhados em outros canais.
    if foi_nossa_equipe and chat_username != "@shopee_video_afiliado":
        logger.debug("🛡️ [Espião] Postagem do próprio sistema bloqueada (Userbot ou Bot Oficial).")
        return

    if event.out and not eh_ponte and chat_username != "@shopee_video_afiliado":
        logger.info("🛡️ [Espião] Trava de canais ativada: Ignorando evento.")
        return
    
    topico_id_evento = None
    if event.message.reply_to:
        # Post direto no tópico: o tópico vem em reply_to_msg_id. Resposta dentro do
        # tópico: o tópico vem em reply_to_top_id (reply_to_msg_id é a mensagem respondida).
        topico_id_evento = getattr(event.message.reply_to, 'reply_to_top_id', None) or getattr(event.message.reply_to, 'reply_to_msg_id', None)

    # O post precisa vir de um alvo; se o alvo tem tópico, também do tópico certo.
    eh_alvo_espiao = False
    alvo_casado = None
    for alvo in alvos:
        alvo_str = str(alvo).lower()
        alvo_base = alvo_str.split(':')[0]
        alvo_topico = int(alvo_str.split(':')[1]) if ':' in alvo_str and alvo_str.split(':')[1].isdigit() else None
        
        if alvo_base in [chat_id, chat_id_completo, chat_username]:
            if alvo_topico is not None:
                # Tópico Geral: vem sem tópico ou como 1.
                t_evento = topico_id_evento if topico_id_evento else 1
                t_alvo = alvo_topico if alvo_topico else 1
                if t_evento == t_alvo:
                    eh_alvo_espiao, alvo_casado = True, alvo_str
                    break
            else:
                # Alvo sem tópico: escuta o grupo todo.
                eh_alvo_espiao, alvo_casado = True, alvo_str
                break

    if not eh_alvo_espiao:
        return
    anotar_mensagem_da_origem("espiao", alvo_casado)

    texto_original = event.text or ""
    link_capturado = extrair_link_shopee(event)
    
    # Sem link da Shopee é conversa: ignora.
    if link_capturado:
        # O alvo da lista (como está no painel, em minúsculas) vira apelido: o checkup
        # conta por grupo vigiado o que chegou, para achar o que parou de mandar.
        registro_processos.registrar("espiao", "vídeo com link no grupo vigiado", "visto", origem=alvo_casado)
        await capturar_o_video(event, chat, link_capturado, texto_original)
    elif getattr(event, 'video', None) is not None:
        # O vídeo sem link da Shopee reconhecido conta por grupo (só o apelido): do grupo que parou
        # de mandar vídeo com link, o checkup diz se ele ainda manda vídeo (o link num jeito que o
        # robô não reconhece, ou em outra mensagem) ou se parou de mandar vídeo.
        registro_processos.registrar("espiao", PROCESSO_DO_VIDEO_SEM_LINK_ESPIAO, "visto", origem=alvo_casado)


async def capturar_o_video(event, chat, link_capturado, texto_original=""):
    """
    A captura do Espião: o vídeo do post com o link da Shopee vai à fila do Viral, menos o de link já capturado nas
    últimas 24 h e o de arquivo que já passou por aqui. True quando ele entrou na fila. Vale para as fontes da lista
    (interceptar_mensagem) e para os canais abertos que completam o dia (canais_abertos).
    """
    chat_id = str(chat.id)
    chat_id_completo = chat_id if chat_id.startswith("-100") else f"-100{chat_id}"

    # Só vídeo interessa, e isso é checado antes da duplicidade: o link só é
    # registrado como capturado quando há vídeo. Senão um post com foto e link
    # bloquearia por 24 h o post com vídeo do mesmo produto.
    if getattr(event, 'video', None) is None:
        logger.info(f"⏭️ Ignorado: O link {link_capturado} foi encontrado, mas a postagem não contém um anexo de vídeo direto.")
        return False

    if verificar_e_registrar_espelho(link_capturado, contexto="espiao"):
        logger.info(f"🪞 [Espião] Duplicidade barrada! O produto {link_capturado} já foi capturado nas últimas 24 horas.")
        return False  # antes de baixar o vídeo

    logger.info(f"🎯 ALVO LOCALIZADO! Link da Shopee extraído cirurgicamente: {link_capturado}")

    # Post com link de outras lojas segue normalmente; só o link da Shopee é usado.
    if "magazineluiza" in texto_original.lower() or "meli.li" in texto_original.lower() or "mercadolivre" in texto_original.lower():
        logger.info("✂️ Concorrência ignorada: A postagem continha outros domínios, mas apenas o da Shopee foi filtrado.")

    logger.info("📥 Iniciando download do vídeo em segundo plano...")
    # O arquivo leva o id do clone. Com um prefixo só, o Telethon dava o primeiro nome livre
    # ("temp_clone_ (N)"), que volta a ficar livre quando o vídeo de um clone já postado no Viral
    # sai do disco: o item dele, que fica na fila até o fim do dia, passava a apontar para o
    # vídeo novo, e o robô da Shopee Vídeo juntava o link de um vídeo com o arquivo de outro.
    id_unico = novo_id_de_clone()
    caminho_salvo = await event.download_media(file=f"temp/temp_clone_{id_unico}")

    # Vídeo abaixo de 720p é re-renderizado antes de entrar na fila.
    caminho_salvo = await verificar_e_otimizar_video(caminho_salvo)

    hash_arquivo = calcular_hash_video(caminho_salvo)

    if hash_arquivo and verificar_e_registrar_hash(hash_arquivo):
        logger.warning("🚫 Clone bloqueado! O vídeo possui uma assinatura digital idêntica a um ficheiro já processado.")
        registro_processos.registrar("espiao", "captura de vídeo", "repetido, descartado")
        try:
            os.remove(caminho_salvo)
            logger.info("🧹 Ficheiro físico duplicado eliminado com sucesso para poupar espaço.")
        except Exception as e:
            logger.error(f"❌ Erro ao tentar remover ficheiro duplicado: {e}")
        return False

    usuario = getattr(chat, 'username', None)
    nome_chat = getattr(chat, 'title', f"@{usuario.lower()}" if usuario else chat_id)

    salvar_na_fila_clonagem(caminho_salvo, link_capturado, chat_origem=chat_id_completo, nome_origem=nome_chat,
                            msg_id=event.id, id_unico=id_unico)

    registrar_historico_espiao(nome_chat)
    return True


async def capturar_do_canal_aberto(mensagem, canal):
    """A captura de um vídeo de canal aberto (canais_abertos), onde a conta não está e nenhum aviso de mensagem chega."""
    link_capturado = extrair_link_shopee(mensagem)
    return bool(link_capturado) and await capturar_o_video(mensagem, canal, link_capturado, mensagem.text or "")


async def levar_do_pack_ao_viral(video):
    """
    Um vídeo guardado do pack (pack_de_videos) vai à fila do Viral, como uma captura, e sai da lista do pack. False quando o
    link ou o arquivo já passou pelo Viral: ele continua só na escolha dos vídeos da Shopee Vídeo.
    """
    if verificar_e_registrar_espelho(video["link_original"], contexto="espiao") or verificar_e_registrar_hash(video["marca"]):
        return False
    salvar_na_fila_clonagem(video["caminho_video"], video["link_original"], chat_origem=video["chat_origem"],
                            nome_origem=video["nome_origem"], msg_id=video["msg_id"], id_unico=video["id"])
    pack_de_videos.tirar(video["id"])
    registrar_historico_espiao(video["nome_origem"])
    return True

# ---------------- Espelhador ----------------
def ler_espelhos_config():
    """Rotas do Espelhador (rotas_espelhador.py, no banco), editadas pelo painel_espelhos."""
    return rotas_espelhador.ler()

def desligar_esvaziar_agora(nomes):
    """
    Desliga o "Esvaziar agora" das rotas nomes, que o ciclo já reagendou. Grava sobre as
    rotas de agora: o ciclo leu as rotas minutos antes, e o painel pode ter mudado outras
    coisas nesse meio tempo.
    """
    if not nomes:
        return

    def _desligar(atual):
        for r in atual.get("rotas", []):
            if r.get("nome") in nomes:
                r["esvaziar_agora"] = False

    rotas_espelhador.atualizar(_desligar)

def ler_fila_espelhador():
    """Fila do Espelhador (fila_espelhador.CHAVE no banco): itens agendados e o histórico do que já saiu."""
    return fila_espelhador.ler()

# Análise antecipada da fila do Espião: em segundo plano, um vídeo por vez. Fazer na
# captura causaria rajada de chamadas quando vários canais postam juntos (e é assim
# que vem o erro 429 de cota). Com o nome já salvo, a publicação não chama a IA.
INTERVALO_ANALISE_ANTECIPADA = 45   # segundos entre uma análise e outra

async def analisar_fila_espiao_loop():
    """
    Preenche o nome do produto dos itens da fila de clonagem que ainda não têm,
    um por vez, a cada INTERVALO_ANALISE_ANTECIPADA segundos. Usa o cache de IA
    (o Espelhador pode já ter analisado o mesmo post) e desiste de um item após 3
    falhas.
    """
    await asyncio.sleep(120)
    while True:
        try:
            dados = ler_fila_clonagem()
            fila = dados.get("fila", [])

            pendente = None
            for item in fila:
                if item.get("processado"):
                    continue
                if item.get("legenda_ia"):
                    continue
                if int(item.get("tentativas_ia_captura", 0)) >= 3:
                    continue
                caminho = item.get("caminho_video")
                if caminho and os.path.exists(caminho):
                    pendente = item
                    break

            if pendente:
                logger.info(f"🧠 [Análise Antecipada] Processando {pendente.get('id')}...")
                _chave_ia = chave_cache_ia(pendente.get("chat_origem"), pendente.get("msg_id"))
                texto_ia = consultar_cache_ia(_chave_ia)
                if texto_ia:
                    logger.info(f"♻️ [Cache IA] Espião reaproveitou a análise de {_chave_ia}.")
                else:
                    texto_ia = await analisar_video_gemini(pendente.get("caminho_video"), legendas.PROMPT_NOME_E_HASHTAGS)
                    gravar_cache_ia(_chave_ia, texto_ia)

                dados = ler_fila_clonagem()
                for item in dados.get("fila", []):
                    if item.get("id") != pendente.get("id"):
                        continue
                    if texto_ia:
                        linhas = texto_ia.split("\n")
                        nome = linhas[0].strip()
                        tags = "\n".join(linhas[1:]).strip() if len(linhas) > 1 else ""
                        item["legenda_ia"] = texto_ia
                        # "📦 Item: <nome>" é o formato que o painel de filas procura.
                        item["legenda"] = f"📦 Item: {nome}" + (f"\n\n{tags}" if tags else "")
                        logger.info(f"✅ [Análise Antecipada] {pendente.get('id')} → {nome}")
                    else:
                        item["tentativas_ia_captura"] = int(item.get("tentativas_ia_captura", 0)) + 1
                        logger.warning(f"⚠️ [Análise Antecipada] IA falhou ({item['tentativas_ia_captura']}/3) em {pendente.get('id')}.")
                    break
                salvar_fila_clonagem(dados)

        except Exception as e:
            logger.error(f"❌ [Análise Antecipada] Falha no loop: {e}")

        await asyncio.sleep(INTERVALO_ANALISE_ANTECIPADA)

# Quantos dias o já publicado fica na fila como histórico (o relatório do painel
# mostra o que saiu hoje). Sem prazo, a fila crescia ~60 itens por dia e era
# relida e regravada inteira a cada minuto. Decisão do Rafael: DECISOES.md, Espelhador de canais.
DIAS_HISTORICO_ESPELHADOR = 3


def podar_historico(fila, hoje):
    """A fila sem os itens publicados antes de hoje - DIAS_HISTORICO_ESPELHADOR."""
    corte = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=DIAS_HISTORICO_ESPELHADOR)).strftime("%Y-%m-%d")
    return [i for i in fila
            if not (i.get("processado") and i.get("data_postagem") and str(i["data_postagem"]) < corte)]


PROCESSO_DA_ROTA_SEM_PERMISSAO = "rota sem permissão no destino"


def descartar_pela_pausa(item, agora):
    """O vídeo da rota pausada sem permissão sai da fila sem ir ao ar (fica no histórico, como o perdido)."""
    item["processado"] = True
    item["descartado_sem_permissao"] = True
    item["data_postagem"] = agora.strftime("%Y-%m-%d")
    item["horario_postagem"] = agora.strftime("%H:%M")
    # Neutro: é a regra funcionando (P384 1), e a falta de permissão já aparece na marca do destino.
    registro_processos.registrar("espelhador", "envio da rota", "descartado: rota pausada sem permissão")


def anotar_recusa_no_destino(destino, erro, pausadas, rotas):
    """
    A recusa por falta de permissão no destino: a 1ª marca o destino, e a que chega com 7 dias de recusas
    sem nenhum envio bom pausa as rotas dele (pausadas ganha os nomes delas). Decisão do Rafael (P384 1):
    DECISOES.md, Espelhador de canais.
    """
    tipo = type(erro).__name__
    situacao = rotas_sem_permissao.recusou(destino, tipo)
    if situacao == rotas_sem_permissao.MARCADA:
        logger.warning(f"🔒 [Espelhador] Sem permissão de postar em {destino} ({tipo}): as rotas dele continuam "
                       f"tentando por {rotas_sem_permissao.DIAS_ATE_PAUSAR} dias.")
        registro_processos.registrar("espelhador", PROCESSO_DA_ROTA_SEM_PERMISSAO, "1ª recusa, conta os 7 dias", tipo)
    elif situacao == rotas_sem_permissao.PAUSOU:
        logger.warning(f"⏸️ [Espelhador] Rotas de {destino} pausadas: {rotas_sem_permissao.DIAS_ATE_PAUSAR} dias sem "
                       f"permissão de postar. Voltam sozinhas quando a permissão voltar.")
        registro_processos.registrar("espelhador", PROCESSO_DA_ROTA_SEM_PERMISSAO, "pausada depois de 7 dias", tipo)
    if situacao in (rotas_sem_permissao.PAUSOU, rotas_sem_permissao.JA_PAUSADA):
        pausadas.update(rotas_sem_permissao.pausadas(rotas))


async def processar_fila_espelhador_loop():
    """
    Laço do Espelhador, a cada 60 s:
    1. agenda (motor_filas) os itens sem horário cuja data-alvo (captura + D+X da
       rota) chegou, ou todos se a rota pediu "esvaziar agora";
    2. aplica o teto diário de cada rota (excedente sai da fila sem ser postado);
    3. publica os itens vencidos, 15 s entre um e outro.
    Itens publicados ficam na fila como histórico (processado=True) por
    DIAS_HISTORICO_ESPELHADOR dias.
    """
    while True:
        try:
            fila = ler_fila_espelhador().get("fila", [])
            # Como cada item estava agora: no fim, o ciclo grava só o que ele mudou, sem
            # apagar o que a captura ou o painel gravaram enquanto ele publicava.
            foto = fila_espelhador.fotografar(fila)
            if not fila:
                await asyncio.sleep(60)
                continue

            tamanho_lido = len(fila)
            fila = podar_historico(fila, datetime.now(fuso_horario).strftime("%Y-%m-%d"))
            podou_historico = len(fila) != tamanho_lido

            config = ler_espelhos_config()
            rotas = {r.get("nome"): r for r in config.get("rotas", [])}
            # Decisão do Rafael (P384 1): DECISOES.md, Espelhador de canais.
            pausadas = rotas_sem_permissao.pausadas(config.get("rotas", []))

            itens_restantes = []
            agora = datetime.now(fuso_horario)
            hoje_str = agora.strftime("%Y-%m-%d")
            houve_agendamento = False
            houve_disparo = False
            
            # 1. Itens que já podem ser agendados, por rota.
            itens_por_rota_desagendados = {}
            for item in fila:
                nome_rota = item.get("nome_rota")
                rota_config = rotas.get(nome_rota)

                if not rota_config or nome_rota in pausadas: continue

                # "Esvaziar agora" no painel: desfaz o horário para o motor reagendar tudo já.
                esvaziar_agora = rota_config.get("esvaziar_agora", False)
                if esvaziar_agora and not item.get("processado"):
                    item["horario_disparo"] = ""
                    
                if item.get("horario_disparo") or item.get("processado"):
                    continue  # já agendado ou já publicado
                
                data_captura_obj = datetime.strptime(item["data_captura"], "%Y-%m-%d %H:%M:%S")
                intervalo_dias = int(rota_config.get("intervalo_dias", 1))
                data_alvo_str = (data_captura_obj + timedelta(days=intervalo_dias)).strftime("%Y-%m-%d")

                if intervalo_dias == 0 or data_alvo_str <= hoje_str or esvaziar_agora:
                    itens_por_rota_desagendados.setdefault(nome_rota, []).append(item)

            for nome_rota, itens in itens_por_rota_desagendados.items():
                rota_config = rotas.get(nome_rota)
                if not rota_config: continue
                
                config_fila = {
                    "inicio": int(rota_config.get("inicio", 10)),
                    "fim": int(rota_config.get("fim", 22)),
                    "modo": rota_config.get("modo", "ordem"),
                    "intervalo_dias": int(rota_config.get("intervalo_dias", 1)),
                    # Espaçamento padrão: 20 min ± 8 (de 12 a 28 min entre vídeos).
                    "espacamento_base_min": int(rota_config.get("espacamento_min", 20)),
                    "espacamento_variacao_min": int(rota_config.get("espacamento_var", 8)),
                    # O que não couber passa para o dia seguinte; se ficar a mais de D+X+7 dias
                    # da captura, é descartado.
                    "limite_dias_descarte": max(7, int(rota_config.get("intervalo_dias", 1)) + 7)
                }
                
                forcar_rota = rota_config.get("esvaziar_agora", False)
                
                logger.info(f"📅 [Espelhador] Motor Central acionado para {len(itens)} vídeos na rota '{nome_rota}' (Forçar: {forcar_rota})...")
                calcular_horarios_distribuicao(itens, config_fila, forcar=forcar_rota)
                houve_agendamento = True

            # 2. Teto diário por rota. A captura pega tudo; aqui se corta para o número de
            # posts que a rota aceita por dia. O excedente é descartado (não passa para o
            # dia seguinte), e a conta inclui o já agendado e o já publicado; senão o teto
            # seria furado a cada volta.
            for nome_rota_teto, rota_cfg_teto in rotas.items():
                piso_rota, topo_rota = ler_faixa_limite(rota_cfg_teto)
                if not piso_rota:
                    continue
                itens_da_rota = [i for i in fila if i.get("nome_rota") == nome_rota_teto]
                # Semente com o nome da rota: cada rota sorteia o seu teto do dia, e o mesmo
                # em todos os ciclos.
                descartados_teto = aplicar_limite_diario_fila(
                    itens_da_rota, piso_rota, topo_rota, semente=f"espelho:{nome_rota_teto}"
                )
                if descartados_teto:
                    logger.info(f"✂️ [Espelhador] Rota '{nome_rota_teto}': {len(descartados_teto)} "
                                f"vídeo(s) acima da faixa de {piso_rota}-{topo_rota}/dia serão descartados.")

            # 3. Publica os itens cujo horário chegou.
            for item in fila:
                nome_rota = item.get("nome_rota")
                rota_config = rotas.get(nome_rota)
                
                
                if not rota_config:
                    itens_restantes.append(item)
                    continue

                # A rota pausada sem permissão no destino não envia: o vídeo que esperava sai sem ir ao ar.
                if nome_rota in pausadas and not item.get("processado"):
                    descartar_pela_pausa(item, agora)
                    itens_restantes.append(item)
                    houve_disparo = True
                    continue

                # Excedente do teto diário: sai da fila sem ser postado.
                if item.get("descartar_por_limite") and not item.get("processado"):
                    continue
                    
                horario_disparo_str = item.get("horario_disparo")
                deve_disparar = False
                
                if not item.get("processado") and horario_disparo_str:
                    try:
                        horario_disparo_obj = datetime.strptime(horario_disparo_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                        if agora >= horario_disparo_obj:
                            deve_disparar = True
                    except Exception: pass
                
                if deve_disparar:
                    msg_enviada = None
                    erro_disparo = None
                    # O passo em que o envio está, para o registro dizer onde a falha aconteceu
                    # (o checkup só vê rótulos fixos: um ValueError sozinho não diz nada).
                    etapa = "ler a origem"
                    try:
                        chat_origem_bruto = item["chat_origem"]
                        chat_origem = int(chat_origem_bruto) if str(chat_origem_bruto).lstrip('-').isdigit() else chat_origem_bruto
                        msg_id = item["msg_id"]
                        destino = item["destino"]
                        texto = item["texto_processado"]
                        
                        mensagem_original = await client.get_messages(chat_origem, ids=msg_id)
                        if mensagem_original:
                            # O post de origem pode ter sido editado e perdido o vídeo.
                            if getattr(mensagem_original, 'video', None) is None:
                                logger.warning(f"🚫 [Segurança] Espelhador abortou o envio! A mensagem {msg_id} perdeu o formato de vídeo.")
                            else:
                                # Um download serve para a análise da IA e o re-encode. Só chega
                                # aqui o vídeo que passou pelo teto do dia, então nada é desperdício.
                                caminho_disparo = None
                                houve_upscale = False
                                etapa = "baixar o vídeo"
                                try:
                                    caminho_disparo = await mensagem_original.download_media(file="temp/temp_disparo_espelho_")
                                except Exception as e:
                                    logger.error(f"❌ [Espelhador] Download falhou no disparo: {e}")

                                # O re-encode substitui o arquivo no mesmo caminho; se aconteceu,
                                # quem avisa é o dict, não o retorno.
                                if caminho_disparo:
                                    relatorio_upscale = {}
                                    caminho_disparo = await verificar_e_otimizar_video(caminho_disparo, relatorio_upscale)
                                    houve_upscale = bool(relatorio_upscale.get("upscaled"))

                                etapa = "renovar o link"
                                texto = await renovar_link_no_disparo(item, texto)

                                # IA só agora, no vídeo que vai mesmo ao ar.
                                if item.get("legenda_ia_pendente"):
                                    etapa = "legenda da IA"
                                    texto = await montar_legenda_no_disparo(
                                        caminho_disparo, chat_origem, msg_id, item
                                    )

                                etapa = "achar o destino"
                                try:
                                    entidade_destino = await client.get_entity(destino)
                                except ValueError:
                                    id_teste = int(destino) if str(destino).lstrip('-').isdigit() else destino
                                    entidade_destino = await client.get_entity(id_teste)

                                etapa = "enviar ao destino"
                                try:
                                    if houve_upscale and caminho_disparo and os.path.exists(caminho_disparo):
                                        # Sobe o arquivo re-encodado; supports_streaming faz o post sair
                                        # como vídeo reproduzível, não como documento.
                                        logger.info("⬆️ [Espelhador] Enviando o vídeo re-encodado para 720p.")
                                        msg_enviada = await client.send_message(
                                            entidade_destino, texto, file=caminho_disparo, parse_mode="html",
                                            supports_streaming=True, **await para_o_telethon(caminho_disparo))

                                        # O re-encode gera um arquivo com hash diferente do registrado na
                                        # captura. Registrar o hash publicado no destino deixa o anti-loop
                                        # reconhecer o vídeo se ele voltar por um canal vigiado. Só depois
                                        # do envio, para registrar apenas o que foi ao ar.
                                        hash_publicado = calcular_hash_video(caminho_disparo)
                                        if hash_publicado:
                                            verificar_e_registrar_hash(hash_publicado, contexto=str(destino))
                                            logger.info(f"🧬 [Espelhador] Hash do vídeo publicado registado no destino {destino}.")
                                    else:
                                        # Sem re-encode, reaproveita a mídia original por referência (nada
                                        # a subir); o hash dela já foi registrado neste destino na captura.
                                        msg_enviada = await client.send_message(entidade_destino, texto, file=mensagem_original.media, parse_mode="html")
                                finally:
                                    # O temporário é apagado mesmo se o envio falhar no meio; senão a
                                    # pasta temp/ acumula até a faxina das 03h.
                                    if caminho_disparo and os.path.exists(caminho_disparo):
                                        try:
                                            os.remove(caminho_disparo)
                                        except Exception as e:
                                            logger.error(f"❌ [Espelhador] Erro ao remover temporário do disparo: {e}")
                                
                                item["msg_postada_id"] = msg_enviada.id  # o painel monta o link do post publicado
                                logger.info(f"✅ [Espelhador] Disparo concluído na rota '{nome_rota}' para {destino}.")
                                registro_processos.registrar("espelhador", "envio da rota", "enviado", ok=True)
                                # Postou: a permissão está aí, e a contagem dos 7 dias sem ela recomeça do zero.
                                rotas_sem_permissao.postou(destino)

                                await asyncio.sleep(15)  # intervalo mínimo entre envios (anti-ban)
                        else:
                            logger.warning(f"⚠️ [Espelhador] Mensagem original {msg_id} apagada antes do disparo na rota '{nome_rota}'.")
                            registro_processos.registrar("espelhador", "envio da rota", "original apagada antes do envio")
                    except Exception as e:
                        erro_disparo = e
                        logger.error(f"❌ [Espelhador] Falha no disparo da rota '{nome_rota}' ({etapa}): {e}")

                    # Erro antes de o vídeo sair (rede, flood, destino inacessível): o item volta
                    # para a fila e é tentado nos próximos ciclos, até 3 vezes; num flood, só
                    # depois da espera pedida pelo Telegram. Vídeo apagado ou sem vídeo na
                    # origem não é erro e segue direto para o histórico.
                    if erro_disparo is not None and msg_enviada is None:
                        if rotas_sem_permissao.sem_permissao(erro_disparo, etapa):
                            anotar_recusa_no_destino(item.get("destino"), erro_disparo, pausadas, config.get("rotas", []))
                        if nome_rota in pausadas:
                            # Esta recusa pausou a rota: o vídeo não é tentado de novo.
                            descartar_pela_pausa(item, agora)
                            itens_restantes.append(item)
                            houve_disparo = True
                            continue
                        tentativas = int(item.get("tentativas_disparo", 0)) + 1
                        if tentativas < 3:
                            item["tentativas_disparo"] = tentativas
                            if isinstance(erro_disparo, FloodWaitError):
                                espera = int(getattr(erro_disparo, "seconds", 60) or 60) + 30
                                item["horario_disparo"] = (agora + timedelta(seconds=espera)).strftime("%Y-%m-%d %H:%M:%S")
                            logger.warning(f"🔁 [Espelhador] Tentativa {tentativas}/3 falhou na rota '{nome_rota}'; vai de novo num próximo ciclo.")
                            registro_processos.registrar("espelhador", "envio da rota", "falhou, tenta de novo",
                                                         f"{type(erro_disparo).__name__} em {etapa}", ok=False)
                            itens_restantes.append(item)
                            houve_disparo = True
                            continue
                        registrar_erro_json(f"Espelhador desistiu após 3 tentativas na rota '{nome_rota}' ({etapa}): {erro_disparo}", origem="motor_userbot.py")
                        registro_processos.registrar("espelhador", "envio da rota", "desistiu após 3 tentativas",
                                                     f"{type(erro_disparo).__name__} em {etapa}", ok=False)

                    # Publicado (ou perdido: origem apagada, sem vídeo, ou 3 falhas): fica no
                    # histórico como processado e não volta a ser tentado.
                    item["processado"] = True
                    item["data_postagem"] = agora.strftime("%Y-%m-%d")
                    item["horario_postagem"] = agora.strftime("%H:%M")
                    itens_restantes.append(item)
                    houve_disparo = True
                else:
                    itens_restantes.append(item)
                    
            # "Esvaziar agora" vale uma vez: desliga o pedido nas rotas que este ciclo atendeu.
            desligar_esvaziar_agora({r.get("nome") for r in config.get("rotas", []) if r.get("esvaziar_agora")})
                    
            # Grava a fila só se algo mudou (agendamento, publicação ou itens removidos).
            if podou_historico or len(fila) != len(itens_restantes) or houve_agendamento or houve_disparo:
                fila_espelhador.gravar_mudancas(foto, itens_restantes)
            
        except Exception as e:
            logger.error(f"❌ Erro crítico no motor de distribuição do espelhador: {e}")
            registrar_erro_json(f"processar_fila_espelhador_loop: {e}", origem="espelhador.py")
        
        await asyncio.sleep(60)

@client.on(events.NewMessage)
async def motor_espelhador_userbot(event):
    """
    Espelhador, na captura: o vídeo com link da Shopee postado numa origem de rota
    (ou tópico de origem) entra na fila de cada rota, com o link já convertido
    para afiliado. Por rota, descarta: vídeo que nasceu no próprio destino
    (encaminhado de lá), link já postado nesse destino nas últimas 24 h e vídeo
    (hash) já postado nesse destino.
    """
    chat = await chat_do_evento(event)
    if chat is None:
        return
    chat_id_str = str(chat.id)
    chat_username = f"@{chat.username.lower()}" if getattr(chat, 'username', None) else ""
    chat_id_completo = f"-100{chat.id}" if not chat_id_str.startswith("-100") else chat_id_str
    nome_chat = getattr(chat, 'title', chat_username if chat_username else chat_id_str)

    destino_autorais = ler_excecao_ponte()
    eh_ponte = False
    if destino_autorais and destino_autorais in [chat_username, chat_id_str, chat_id_completo]:
        eh_ponte = True

    # Post desta conta ou do bot (ID = número antes do ":" no TELEGRAM_TOKEN) é do próprio sistema.
    try:
        me = await client.get_me()
        remetente_id = getattr(event, 'sender_id', None)
        
        bot_token = os.getenv('TELEGRAM_TOKEN', '')
        bot_oficial_id = int(bot_token.split(':')[0]) if ':' in bot_token else None
        
        foi_nossa_equipe = (remetente_id == me.id) or (remetente_id == bot_oficial_id)
    except Exception:
        foi_nossa_equipe = False

    # Decisão do Rafael (DECISOES.md, Canal Viral): no @shopee_video_afiliado os posts do
    # próprio sistema também são capturados, para serem espelhados em outros canais.
    if foi_nossa_equipe and chat_username != "@shopee_video_afiliado":
        logger.debug("🛡️ [Espelhador] Postagem do próprio sistema bloqueada (Userbot ou Bot Oficial).")
        return

    if event.out and not eh_ponte and chat_username != "@shopee_video_afiliado":
        logger.info("🛡️ [Espelhador] Trava de canais ativada: Postagem própria ignorada.")
        return

    topico_id_evento = None
    if event.message.reply_to:
        # Post direto no tópico: o tópico vem em reply_to_msg_id. Resposta dentro do
        # tópico: o tópico vem em reply_to_top_id (reply_to_msg_id é a mensagem respondida).
        topico_id_evento = getattr(event.message.reply_to, 'reply_to_top_id', None) or getattr(event.message.reply_to, 'reply_to_msg_id', None)

    dados = ler_espelhos_config()
    rotas_ativas, origens_casadas = [], []
    # A rota pausada sem permissão no destino não captura. Decisão do Rafael: DECISOES.md, Espelhador de canais.
    pausadas = rotas_sem_permissao.pausadas(dados.get("rotas", []))

    for r in dados.get("rotas", []):
        origens_rota = [str(o).lower() for o in r.get("origens", [])]
        if "origem" in r:
            origens_rota.append(str(r["origem"]).lower())
            
        # A rota pega o post se ele vem de uma das origens (e do tópico, se a origem tiver um).
        para_esta_rota = False
        origem_casada = None
        for origem in origens_rota:
            origem_base = origem.split(':')[0]
            origem_topico = int(origem.split(':')[1]) if ':' in origem and origem.split(':')[1].isdigit() else None
            
            if origem_base in [chat_id_str, chat_id_completo, chat_username]:
                if origem_topico is not None:
                    t_evento = topico_id_evento if topico_id_evento else 1
                    t_origem = origem_topico if origem_topico else 1
                    if t_evento == t_origem:
                        para_esta_rota, origem_casada = True, origem
                        break
                else:
                    para_esta_rota, origem_casada = True, origem
                    break
                    
        if para_esta_rota:
            origens_casadas.append(origem_casada)
            if str(r.get("nome")) not in pausadas:
                rotas_ativas.append(r)

    # A última mensagem de cada origem vale também para a rota pausada: a origem continua viva.
    for origem_casada in origens_casadas:
        anotar_mensagem_da_origem("espelhador", origem_casada)
    if not rotas_ativas:
        return

    # Só vídeo; foto é ignorada.
    if getattr(event, 'video', None) is None:
        logger.debug("⏭️ [Espelhador] Postagem descartada: Contém o link, mas a mídia não é um vídeo.")
        return

    link_capturado = extrair_link_shopee(event)
    
    if not link_capturado:
        logger.info("⏭️ Postagem ignorada: Não contém link da Shopee (nem embutido).")
        # Como no Espião: o checkup conta o vídeo sem link de cada origem que parou.
        for origem_casada in origens_casadas:
            registro_processos.registrar("espelhador", PROCESSO_DO_VIDEO_SEM_LINK_ESPELHADOR, "visto",
                                         origem=origem_casada)
        return
    
    logger.info(f"🔄 [Espelhador] Interceptação acionada! Mídia e link detetados na origem {chat_id_str}.")
    for origem_casada in origens_casadas:
        registro_processos.registrar("espelhador", "vídeo com link na origem da rota", "visto", origem=origem_casada)
    logger.info("🔗 [Espelhador] A converter o link da Shopee encontrado via API Central...")
    link_final_convertido = await converter_link_shopee(link_capturado, [api_shopee.ETIQUETA_ESPELHADOR, etiquetas_dos_links.VIDEO])
    logger.info("✅ [Espelhador] Sucesso: Link convertido utilizando a função nativa correta.")

    logger.info("📥 [Espelhador] Descarregando vídeo temporário para verificação de duplicidade...")
    caminho_video_temp = await event.download_media(file="temp/temp_analise_espelho_")

    # O download aqui serve só para o hash do vídeo como ele veio, que é o que
    # reconhece o mesmo vídeo aparecendo de novo. O re-encode fica para o disparo: feito
    # aqui, gastaria CPU nos ~100 vídeos do dia, a maioria cortada pelo teto diário.
    
    hash_arquivo = None
    if caminho_video_temp:
        hash_arquivo = calcular_hash_video(caminho_video_temp)
        
        # Registra o hash também no contexto da ORIGEM: se uma rota levar este vídeo de
        # volta para cá, ele é reconhecido e não é espelhado de novo.
        if hash_arquivo:
            verificar_e_registrar_hash(hash_arquivo, contexto=chat_id_str)
            if chat_id_completo != chat_id_str:
                verificar_e_registrar_hash(hash_arquivo, contexto=chat_id_completo)
                
        # Aqui só se aproveita uma análise que já esteja no cache (o Espião lê os mesmos
        # canais). Chamar a IA na captura gastaria cota em vídeos que o teto diário vai
        # descartar; a chamada nova fica para o disparo.
        _chave_ia = chave_cache_ia(getattr(event, 'chat_id', None), getattr(event, 'id', None))
        titulo_ia = consultar_cache_ia(_chave_ia)
        if titulo_ia:
            logger.info(f"♻️ [Cache IA] Espelhador reaproveitou a análise de {_chave_ia}.")
        
        try:
            os.remove(caminho_video_temp)
            logger.info("🧹 [Espelhador] Vídeo temporário removido do servidor após análise.")
        except Exception as e:
            logger.error(f"❌ [Espelhador] Erro ao remover vídeo temporário: {e}")
    else:
        titulo_ia = None

    if titulo_ia:
        texto_processado = legendas.legenda_da_ia(titulo_ia, link_final_convertido)
        logger.info("✅ [Espelhador] Legenda inteligente construída com sucesso (Título -> Link -> Hashtags).")
    else:
        texto_processado = legendas.legenda_so_link(link_final_convertido)
        logger.info("🕓 [Espelhador] Análise da IA adiada para o disparo. Legenda base gravada como fallback.")

    # Sem título vindo do cache, a legenda definitiva é montada na hora de postar.
    legenda_ia_pendente = not bool(titulo_ia)

    forward_origem_id = None
    if getattr(event, 'fwd_from', None) and getattr(event.fwd_from, 'from_id', None):
        try:
            fwd_id = utils.get_peer_id(event.fwd_from.from_id)
            forward_origem_id = f"-100{fwd_id}" if not str(fwd_id).startswith("-100") else str(fwd_id)
        except Exception:
            pass

    for rota in rotas_ativas:
        destino = rota["destino"]
        nome_rota = rota.get("nome", "Desconhecida")
        
        if forward_origem_id and (destino == forward_origem_id or destino.replace("-100", "") == forward_origem_id.replace("-100", "")):
            logger.warning(f"🚫 [Anti-Loop Ativado] O vídeo nasceu no destino ({destino}). Ignorando a clonagem nesta rota.")
            continue
            
        if link_capturado and verificar_e_registrar_espelho(link_capturado, contexto=str(destino)):
            logger.info(f"🪞 [Espelhador] Duplicidade barrada na rota '{nome_rota}'! O link já foi postado neste destino nas últimas 24h.")
            continue
            
        if hash_arquivo and verificar_e_registrar_hash(hash_arquivo, contexto=str(destino)):
            logger.warning(f"🚫 [Espelhador] Loop evitado na rota '{nome_rota}'! O ficheiro de vídeo exato já foi postado neste destino.")
            registro_processos.registrar("espelhador", "captura da rota", "repetido no destino, descartado")
            continue
            
        item = {
            "id": f"espelho_{int(datetime.now().timestamp())}_{chat_id_str}",
            "chat_origem": chat_id_completo,
            "nome_origem": nome_chat,
            "msg_id": event.id,
            "destino": destino,
            "nome_rota": nome_rota,
            "texto_processado": texto_processado,
            # O link convertido fica guardado à parte para o painel e para o disparo
            # remontar a legenda; o original, para o disparo gerar o link de novo
            # (renovar_link_no_disparo).
            "link_convertido": link_final_convertido,
            "link_original": link_capturado,
            "legenda_ia_pendente": legenda_ia_pendente,
            "data_captura": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        # Acrescenta direto no banco: o laço de disparo pode estar no meio de um ciclo.
        fila_espelhador.atualizar(lambda dados, novo=item: dados["fila"].append(novo))
        logger.info(f"📦 [Espelhador] Vídeo enfileirado dinamicamente na rota '{nome_rota}'.")

async def renovar_link_no_disparo(item, texto):
    """
    Gera o link de afiliado de novo na hora de postar e troca na legenda (texto) e no
    item. O vídeo espera horas ou dias na fila, e o link guardado na captura sai com o
    conversor daquela hora: links de produto capturados antes de 05/10 abriam a busca
    no app. Item antigo, sem o link original, reconverte o próprio link guardado: ele
    leva à página de afiliado do produto, onde o conversor acha o produto.
    Se a API falhar, fica o link guardado, que já é do Rafael.
    Decisão do Rafael: DECISOES.md, Canal Viral.
    """
    guardado = item.get("link_convertido") or ""
    origem = item.get("link_original") or guardado
    if not origem:
        return texto
    novo = await converter_link_shopee(origem, [api_shopee.ETIQUETA_ESPELHADOR, etiquetas_dos_links.VIDEO], avisar_falha=False)
    if not novo or novo == origem:
        logger.warning("⚠️ [Espelhador] Link não renovado no disparo; vai o da captura.")
        return texto
    if guardado:
        texto = texto.replace(guardado, novo)
        item["texto_processado"] = (item.get("texto_processado") or "").replace(guardado, novo)
    item["link_convertido"] = novo
    logger.info("🔗 [Espelhador] Link de afiliado gerado de novo no disparo.")
    return texto


async def montar_legenda_no_disparo(caminho_video, chat_origem, msg_id, item):
    """
    Monta a legenda definitiva no momento do disparo, não na captura.

    Só chega aqui o vídeo que sobreviveu ao teto diário e vai mesmo ao ar, então
    cada chamada ao Gemini vira um post — em vez das ~93 por dia que a captura
    gastava em material destinado ao descarte.

    Reaproveita o download que o disparo já faz: a mídia vem do objeto de
    mensagem que acabou de ser buscado, sem ida extra à API. O cache partilhado
    com o Espião continua a valer, consultado antes de qualquer chamada nova.

    Qualquer falha devolve a legenda base (só o link), que é exatamente o
    fallback que já existia quando a IA falhava na captura.
    """
    link = item.get("link_convertido") or ""
    texto_base = item.get("texto_processado") or (legendas.legenda_so_link(link) if link else "")

    try:
        chave = chave_cache_ia(chat_origem, msg_id)
        titulo_ia = consultar_cache_ia(chave)

        if titulo_ia:
            logger.info(f"♻️ [Cache IA] Disparo reaproveitou a análise de {chave}.")
        elif not caminho_video:
            logger.warning("⚠️ [Espelhador] Sem ficheiro para analisar. A postar com a legenda base.")
            return texto_base
        else:
            titulo_ia = await gerar_legenda_com_ia_espelhador(caminho_video)
            gravar_cache_ia(chave, titulo_ia)

        if not titulo_ia:
            logger.warning("⚠️ [Espelhador] IA não devolveu título. A postar com a legenda base.")
            return texto_base

        texto = legendas.legenda_da_ia(titulo_ia, link)

        # Grava no item para o painel e o histórico mostrarem a legenda real.
        item["texto_processado"] = texto
        item["legenda_ia_pendente"] = False
        logger.info("✅ [Espelhador] Legenda inteligente montada no disparo.")
        return texto

    except Exception as e:
        logger.error(f"❌ [Espelhador] Falha ao montar a legenda no disparo: {e}")
        return texto_base

async def validar_e_obter_entidade(client, alvo):
    """
    Resolve um alvo digitado no painel (link t.me, @username ou ID, com ":tópico"
    opcional) testando as variações no Telegram. Devolve (entidade, id_normalizado)
    ou levanta exceção se nenhuma variação funcionar.
    """
    alvo_str = str(alvo).strip()
    
    logger.debug(f"🧹 [Auditor] Higienizando alvo bruto: {alvo_str}")

    # O tópico sai do texto antes da busca e volta no ID normalizado.
    topico_id = None
    if ":" in alvo_str:
        partes = alvo_str.split(":", 1)
        alvo_str = partes[0]
        if partes[1].isdigit():
            topico_id = partes[1]

    # Link privado (t.me/c/12345678/10): vira -100<número>.
    match_privado = re.search(r't\.me/c/(\d+)', alvo_str)
    if match_privado:
        numero_extraido = match_privado.group(1)
        alvo_str = f"-100{numero_extraido}"
        logger.debug(f"🔗 [Auditor] Link privado detetado. Convertido para ID base: {alvo_str}")

    # Username ou link público (t.me/username).
    elif "t.me/" in alvo_str or alvo_str.startswith("@") or not alvo_str.lstrip('-').isdigit():
        username_puro = re.sub(r'https?://(www\.)?t\.me/', '', alvo_str)
        username_puro = username_puro.split('/')[0].split('?')[0]
        username_puro = username_puro.lstrip('@')
        
        variacoes_publicas = [f"@{username_puro}", username_puro]
        
        for var in variacoes_publicas:
            try:
                logger.debug(f"🔍 [Auditor] Testando variação de username: {var}")
                ent = await client.get_entity(var)
                logger.debug(f"✅ [Auditor] Variação {var} aceite pela API do Telegram!")
                id_final = f"{var}:{topico_id}" if topico_id else var
                return ent, id_final
            except Exception:
                continue
        raise Exception("Nenhuma variação de username funcionou.")

    # ID numérico: testa com e sem -100.
    so_numeros = re.sub(r'^-?(100)?', '', alvo_str)
    
    variacoes_numericas = [
        alvo_str, 
        f"-100{so_numeros}", 
        f"-{so_numeros}", 
        so_numeros
    ]
    
    variacoes_unicas = []
    for v in variacoes_numericas:
        if v not in variacoes_unicas:
            variacoes_unicas.append(v)
            
    for var in variacoes_unicas:
        try:
            logger.debug(f"🔍 [Auditor] Testando variação numérica de ID: {var}")
            ent = await client.get_entity(int(var))
            logger.debug(f"✅ [Auditor] Variação {var} aceite pela API do Telegram!")
            id_final = f"{var}:{topico_id}" if topico_id else str(var)
            return ent, id_final
        except Exception:
            continue
            
    raise Exception("Nenhuma variação de ID numérico funcionou.")

async def monitorar_status_alvos():
    """
    A cada minuto, se a lista de alvos ou o destino do Espião mudou no banco,
    confere no Telegram cada um: grava status (ok/erro) e nome para o painel e
    corrige o ID salvo para a forma que funcionou.
    """
    ultimo_alvos = None
    ultimo_destino = None
    ultima_modificacao = 0

    logger.info("🚀 Iniciando monitoramento ultraleve (1 min) para os alvos do Espião...")
    
    while True:
        try:
            # Data de modificação do banco: se não mudou, não há o que conferir.
            try:
                modificacao_atual = os.path.getmtime("banco_dados.db")
            except OSError:
                modificacao_atual = 0

            if modificacao_atual != ultima_modificacao:
                dados_iniciais = db.ler_config("alvos_espiao", {"alvos": [], "canal_destino": None, "status_alvos": {}})
                
                alvos_atuais = [str(a) for a in dados_iniciais.get("alvos", [])]
                destino_atual = str(dados_iniciais.get("canal_destino")) if dados_iniciais.get("canal_destino") else None

                # O banco muda por vários motivos; só confere se mudaram os alvos ou o destino.
                if alvos_atuais != ultimo_alvos or destino_atual != ultimo_destino:
                    logger.info("🔍 [Auditor] Mudança detectada nos alvos do Espião. Iniciando validação...")
                    
                    novos_status_coletados = {}
                    mapa_correcoes = {}
                    
                    for alvo in alvos_atuais:
                        try:
                            entidade, alvo_correto = await validar_e_obter_entidade(client, alvo)
                            links_grupos.guardar_entidade(entidade)
                            nome = getattr(entidade, 'title', getattr(entidade, 'username', str(alvo_correto)))
                            novos_status_coletados[alvo_correto] = {"status": "ok", "nome": nome}
                            
                            if str(alvo) != alvo_correto:
                                mapa_correcoes[str(alvo)] = alvo_correto
                        except Exception:
                            novos_status_coletados[str(alvo)] = {"status": "erro", "erro": "Acesso negado/Link inválido"}
                            
                        await asyncio.sleep(2)  # sem rajada de consultas ao Telegram
                        
                    status_destino_coletado = None
                    if destino_atual:
                        try:
                            entidade_dest, dest_correto = await validar_e_obter_entidade(client, destino_atual)
                            links_grupos.guardar_entidade(entidade_dest)
                            nome_dest = getattr(entidade_dest, 'title', getattr(entidade_dest, 'username', str(dest_correto)))
                            status_destino_coletado = {"status": "ok", "nome": nome_dest}
                            if str(destino_atual) != dest_correto:
                                mapa_correcoes["_destino"] = dest_correto
                        except Exception:
                            status_destino_coletado = {"status": "erro", "nome": str(destino_atual)}
                        await asyncio.sleep(2)
                        
                    dados_frescos = db.ler_config("alvos_espiao", {"alvos": [], "canal_destino": None, "status_alvos": {}})
                    alvos_reais_agora = [str(a) for a in dados_frescos.get("alvos", [])]
                    status_alvos_antigos = dados_frescos.get("status_alvos", {})
                    
                    status_alvos_final = {}
                    nova_lista_alvos = []
                    houve_alteracao = False
                    
                    for alvo in alvos_reais_agora:
                        alvo_final = mapa_correcoes.get(alvo, alvo)
                        nova_lista_alvos.append(alvo_final)
                        if alvo != alvo_final:
                            houve_alteracao = True
                    
                    for alvo_final in nova_lista_alvos:
                        if alvo_final in novos_status_coletados:
                            status_alvos_final[alvo_final] = novos_status_coletados[alvo_final]
                            if status_alvos_antigos.get(alvo_final) != novos_status_coletados[alvo_final]:
                                houve_alteracao = True
                        elif alvo_final in status_alvos_antigos:
                            status_alvos_final[alvo_final] = status_alvos_antigos[alvo_final]
                            
                    for alvo_antigo in status_alvos_antigos.keys():
                        if alvo_antigo not in nova_lista_alvos:
                            houve_alteracao = True
                            
                    destino_fresco = dados_frescos.get("canal_destino")
                    if destino_fresco:
                        if "_destino" in mapa_correcoes and str(destino_fresco) == str(destino_atual):
                            dados_frescos["canal_destino"] = mapa_correcoes["_destino"]
                            houve_alteracao = True
                            
                    if status_destino_coletado and dados_frescos.get("status_destino") != status_destino_coletado:
                        dados_frescos["status_destino"] = status_destino_coletado
                        houve_alteracao = True
                            
                    if houve_alteracao:
                        dados_frescos["alvos"] = nova_lista_alvos
                        dados_frescos["status_alvos"] = status_alvos_final
                        db.salvar_config("alvos_espiao", dados_frescos)
                        
                    ultimo_alvos = nova_lista_alvos
                    ultimo_destino = str(dados_frescos.get("canal_destino")) if dados_frescos.get("canal_destino") else None
                    
                    try:
                        ultima_modificacao = os.path.getmtime("banco_dados.db")
                    except OSError:
                        ultima_modificacao = modificacao_atual
                        
                    logger.info("✅ Auditoria do Espião concluída. Nomes atualizados!")
                else:
                    ultima_modificacao = modificacao_atual

        except Exception as e:
            logger.error(f"⚠️ Erro no loop de monitoramento do Espião: {e}")

        await asyncio.sleep(60)

def _canais_da_rota(rota):
    """Origens e destino da rota, para o auditor saber se o painel trocou os canais no meio."""
    return json.dumps({"origens": rota.get("origens"), "origem": rota.get("origem"),
                       "destino": rota.get("destino")}, sort_keys=True, ensure_ascii=False)


def _assinatura_rotas(rotas):
    return str([{"origens": r.get("origens", [r.get("origem")]), "destino": r.get("destino")} for r in rotas])


async def monitorar_status_espelhos():
    """
    O mesmo que monitorar_status_alvos, para as origens e destinos das rotas do
    Espelhador: status e nome por canal e ID corrigido. Confere de novo quando as
    origens ou os destinos mudam. Grava só o que conferiu, sobre as rotas de agora: a
    conferência espera o Telegram, e o painel pode ter mudado a rota nesse meio tempo.
    """
    ultima_assinatura_rotas = None

    logger.info("🚀 Iniciando monitoramento ultraleve (1 min) para as rotas do Espelhador...")
    while True:
        try:
            dados_espelho = rotas_espelhador.ler()
            rotas = dados_espelho.get("rotas", [])

            # Só confere se mudaram as origens ou destinos das rotas.
            if _assinatura_rotas(rotas) != ultima_assinatura_rotas:
                logger.info("🔍 [Auditor] Mudança detectada nas rotas do Espelhador. Iniciando validação...")
                alterado = False
                vistas = {rota.get("nome"): _canais_da_rota(rota) for rota in rotas}

                for rota in rotas:
                    canais_para_verificar = []
                    
                    if "origens" in rota:
                        for i, c in enumerate(rota["origens"]):
                            canais_para_verificar.append(("origem_lista", c, i))
                    elif "origem" in rota:
                        canais_para_verificar.append(("origem_legado", rota["origem"], None))
                        
                    canais_para_verificar.append(("destino", rota.get("destino"), None))
                    
                    for tipo_ponta, canal, idx in canais_para_verificar:
                        if not canal: continue
                            
                        try:
                            entidade, canal_correto = await validar_e_obter_entidade(client, canal)
                            links_grupos.guardar_entidade(entidade)
                            
                            if str(canal) != canal_correto:
                                if tipo_ponta == "origem_lista": rota["origens"][idx] = canal_correto
                                elif tipo_ponta == "origem_legado": rota["origem"] = canal_correto
                                elif tipo_ponta == "destino": rota["destino"] = canal_correto
                                alterado = True
                                canal = canal_correto 
                            
                            nome_canal = getattr(entidade, 'title', getattr(entidade, 'username', str(canal)))
                            if "status_canais" not in rota: rota["status_canais"] = {}
                            
                            info_atual = rota["status_canais"].get(str(canal), {})
                            if not isinstance(info_atual, dict): info_atual = {}
                            
                            if info_atual.get("status") != "ok" or info_atual.get("nome") != nome_canal:
                                rota["status_canais"][str(canal)] = {"status": "ok", "nome": nome_canal}
                                alterado = True

                            if rota.get("status_verificacao") == "erro":
                                rota["status_verificacao"] = "ok"
                                alterado = True
                                
                        except Exception:
                            if "status_canais" not in rota: rota["status_canais"] = {}
                            info_atual = rota["status_canais"].get(str(canal), {})
                            if not isinstance(info_atual, dict): info_atual = {}
                            
                            if info_atual.get("status") != "erro":
                                rota["status_canais"][str(canal)] = {"status": "erro", "nome": str(canal)}
                                alterado = True
                                
                            if rota.get("status_verificacao") != "erro":
                                rota["status_verificacao"] = "erro"
                                alterado = True
                                
                if alterado:
                    conferidas = {rota.get("nome"): rota for rota in rotas}

                    def _gravar_conferencia(atual):
                        for r in atual.get("rotas", []):
                            conferida = conferidas.get(r.get("nome"))
                            # Rota que o painel criou, renomeou ou cujos canais trocou durante a
                            # conferência fica como está; canais trocados fazem a próxima volta
                            # conferir de novo.
                            if conferida is None or _canais_da_rota(r) != vistas.get(r.get("nome")):
                                continue
                            for campo in ("origens", "origem", "destino", "status_canais", "status_verificacao"):
                                if campo in conferida:
                                    r[campo] = conferida[campo]

                    rotas_espelhador.atualizar(_gravar_conferencia)
                    logger.info("✅ Rotas do Espelhador atualizadas e sincronizadas após auditoria.")

                ultima_assinatura_rotas = _assinatura_rotas(rotas)
                logger.info("✅ Auditoria do Espelhador concluída. Nomes atualizados!")

        except Exception as e:
            logger.error(f"⚠️ Erro na auditoria do espelhador: {e}")
            
        await asyncio.sleep(60)

async def pode_postar_no_destino(destino):
    """
    Só lendo, sem postar nada: True se a conta consegue postar no destino da rota, False se não, None
    se o Telegram pediu para esperar (a conferência fica para a volta seguinte).
    """
    try:
        try:
            entidade = await client.get_entity(destino)
        except ValueError:
            entidade = await client.get_entity(int(destino) if str(destino).lstrip('-').isdigit() else destino)
        permissoes = await client.get_permissions(entidade, "me")
    except FloodWaitError:
        return None
    except Exception:
        return False   # fora do grupo, grupo privado para a conta ou não encontrado
    return rotas_sem_permissao.permissoes_deixam_postar(entidade, permissoes)


async def conferir_rotas_pausadas_loop():
    """
    De 30 em 30 min: o destino em que as rotas pausaram sem permissão é conferido uma vez por dia, só
    lendo as permissões da conta; com a permissão de volta, as rotas voltam sozinhas. Tira também a marca
    do destino que nenhuma rota usa mais. Decisão do Rafael (P384 1): DECISOES.md, Espelhador de canais.
    """
    await asyncio.sleep(120)
    while True:
        try:
            rotas_sem_permissao.esquecer_fora_da_lista(rotas_espelhador.ler().get("rotas", []))
            hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
            for destino in rotas_sem_permissao.para_conferir(hoje):
                pode = await pode_postar_no_destino(destino)
                if pode is None:
                    continue
                if rotas_sem_permissao.conferida(destino, pode, hoje):
                    logger.info(f"▶️ [Espelhador] Rotas de {destino} de volta: a conta voltou a poder postar.")
                    registro_processos.registrar("espelhador", PROCESSO_DA_ROTA_SEM_PERMISSAO,
                                                 "permissão de volta, rota voltou", ok=True)
                else:
                    registro_processos.registrar("espelhador", PROCESSO_DA_ROTA_SEM_PERMISSAO,
                                                 "conferida, ainda sem permissão")
        except Exception as e:
            logger.error(f"⚠️ [Espelhador] Erro na conferência das rotas pausadas: {type(e).__name__}")
        await asyncio.sleep(1800)


async def atualizar_links_todo_dia():
    """
    Uma vez por dia, relê as conversas da conta para guardar o @ e a última mensagem dos
    grupos que entraram depois de ligar (atalhos dos painéis).
    """
    while True:
        await asyncio.sleep(24 * 3600)
        try:
            await links_grupos.atualizar_pela_conta(client, "Motor")
        except Exception as e:
            logger.warning(f"⚠️ [Links] Não consegui reler as conversas: {type(e).__name__}")

async def monitorar_topicos_submissao():
    """
    A cada 10 min, grava no cache de nomes os títulos dos tópicos do grupo de
    submissão (Público) e dos grupos dos alvos com tópico, na chave
    "<grupo>_<tópico>" que os painéis consultam. A API de bot não lista tópicos de
    fórum; só uma conta de usuário consegue.
    """
    # A classe mudou de módulo entre versões do Telethon (channels -> messages)
    try:
        from telethon.tl.functions.messages import GetForumTopicsRequest
        _param_peer = "peer"
    except ImportError:
        from telethon.tl.functions.channels import GetForumTopicsRequest
        _param_peer = "channel"
    from utils import salvar_nome_grupo

    await asyncio.sleep(15)  # Deixa o get_dialogs terminar antes

    while True:
        try:
            config = db.ler_config("submissao_config", padrao={})

            # Inclui os grupos dos alvos com tópico: senão o painel do Espião mostra só o
            # nome do grupo, e vários alvos do mesmo fórum ficam iguais.
            grupos_alvo = []
            if config.get("grupo_id"):
                grupos_alvo.append(str(config.get("grupo_id")))
            try:
                for alvo in carregar_alvos():
                    if ":" in str(alvo):
                        base = str(alvo).split(":", 1)[0].strip()
                        if base not in grupos_alvo:
                            grupos_alvo.append(base)
            except Exception:
                pass

            if not grupos_alvo:
                await asyncio.sleep(600)
                continue

            for grupo_id in grupos_alvo:
                try:
                    entidade = await client.get_entity(int(grupo_id) if grupo_id.lstrip('-').isdigit() else grupo_id)
                    argumentos = {
                        _param_peer: entidade,
                        "offset_date": None,
                        "offset_id": 0,
                        "offset_topic": 0,
                        "limit": 100,
                    }
                    resultado = await client(GetForumTopicsRequest(**argumentos))

                    # Loga só o que mudou: a cada 10 min quase sempre é nada, e
                    # contar os nomes de todos os fóruns lotava o log.
                    novos = 0
                    for topico in getattr(resultado, 'topics', []):
                        topico_id = getattr(topico, 'id', None)
                        titulo = getattr(topico, 'title', None)
                        if topico_id is None or not titulo:
                            continue
                        if salvar_nome_grupo(f"{grupo_id}_{topico_id}", titulo):
                            novos += 1

                    if novos:
                        logger.info(f"🏷️ [Tópicos] {novos} nome(s) de tópico novo(s) ou mudado(s) no grupo {grupo_id}.")
                except Exception as e:
                    logger.warning(f"⚠️ [Tópicos] Falha ao sincronizar os tópicos do grupo {grupo_id}: {e}")

                await asyncio.sleep(3)   # respiro entre fóruns

        except Exception as e:
            logger.warning(f"⚠️ [Tópicos] Falha ao sincronizar nomes dos tópicos: {e}")

        await asyncio.sleep(600)

async def main():
    """Inicia a sessão do Telegram e os laços em segundo plano."""
    logger.info("🕵️ Iniciando o Módulo Espião de Clonagem...")
    garantir_tabela_registros_unicos()
    try:
        with open("status_espelhador.json", "w") as f:
            json.dump({}, f)
    except Exception:
        pass
    await client.start()
    
    logger.info("🔄 Sincronizando banco de dados de grupos e access_hashes...")
    try:
        # Também guarda o @ e a última mensagem de cada grupo: atalhos dos painéis.
        dialogos = await links_grupos.atualizar_pela_conta(client, "Motor")
        logger.info("✅ Sincronização concluída! IDs numéricos agora serão reconhecidos pelo Auditor.")
        try:
            anotar_pelas_conversas(dialogos)
        except Exception as e:
            logger.warning(f"⚠️ [Origens] Não anotei as conversas da conta: {type(e).__name__}")
    except Exception as e:
        logger.warning(f"⚠️ Aviso na sincronização: {e}")
        
    alvos = carregar_alvos()
    logger.info(f"📡 Radar ativo para {len(alvos)} concorrentes.")
    
    # A fila e as rotas do Espelhador saem do arquivo para o banco aqui, quando a versão
    # anterior deste robô já parou: nenhuma gravação velha chega depois da passagem.
    fila_espelhador.passar_arquivo_para_o_banco()
    rotas_espelhador.passar_arquivo_para_o_banco()
    asyncio.create_task(processar_fila_espelhador_loop())
    asyncio.create_task(analisar_fila_espiao_loop())
    asyncio.create_task(monitorar_status_alvos())
    asyncio.create_task(monitorar_status_espelhos())
    asyncio.create_task(conferir_rotas_pausadas_loop())
    asyncio.create_task(atualizar_links_todo_dia())
    asyncio.create_task(monitorar_topicos_submissao())
    asyncio.create_task(gravar_ultimas_mensagens_loop())
    asyncio.create_task(conferir_as_conversas_loop())
    asyncio.create_task(canais_abertos.loop(client, capturar_do_canal_aberto, levar_do_pack_ao_viral))
    asyncio.create_task(pack_de_videos.loop(client))
    asyncio.create_task(videos_dos_campeoes.loop(client))
    asyncio.create_task(video_do_produto.loop(client))
    asyncio.create_task(nao_postados.loop_dos_grupos(client))

    # A conta nova do Rafael se a principal dele for banida (P412 e P413): esta conta se anota (o id e o @, só no
    # banco) e entra pelos convites do preparo. Decisão do Rafael: DECISOES.md, Monitor, deploy e servidor.
    try:
        eu = await client.get_me()
        conta_reserva.anotar_a_conta_do_espiao(getattr(eu, "id", None), getattr(eu, "username", None))
    except Exception as e:
        logger.warning(f"⚠️ [Conta nova] Não anotei a conta do Espião: {type(e).__name__}")
    asyncio.create_task(conta_reserva.loop_das_entradas(client))

    await client.run_until_disconnected()

if __name__ == '__main__':
    asyncio.run(main())

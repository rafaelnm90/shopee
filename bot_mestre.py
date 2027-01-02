"""
Bot mestre (aiogram): o painel do admin no privado e os motores que publicam nos
canais e grupos.

- Canal principal: fila de vídeos (fila_postagens) distribuída entre o Bom Dia e a
  Boa Noite, rotinas de texto da IA, pausa programada e Gerenciar Fila.
- Canal Viral: fila de clonagem do Espião (vídeos capturados pelo motor_userbot,
  publicados com D+X, nome do produto pela IA e link de afiliado) e suas rotinas.
- Grupo Público: submissão guiada pelos membros (a IA aprova e publica), repost de
  vídeos autorais e de parceiros, rotinas e SPAM próprios, buscador de produtos.
- Achadinhos, financeiro (pedidos e comissões da Shopee), faxinas, monitor de
  saúde; o Espelhador e o Disparador de Notas entram como routers.

Os dados ficam no banco_dados.db (filas e a tabela configuracoes). Os jobs vivem no
APScheduler em memória: um restart refaz a grade do dia em main(). O passo dos fluxos
do privado do Rafael fica também no banco (armazem_fsm.py) e volta depois do restart;
as sessões da submissão pública nos grupos se encerram.
"""
import os
import re
import math
import unicodedata
import time
from dotenv import load_dotenv
load_dotenv()

# Importar o fuso já fixa o processo em America/Sao_Paulo.
from fuso import FUSO_STR, fuso_horario, configurar_logs


import json
import asyncio
import random
from datetime import datetime, timedelta
import hashlib
from html import escape as html_escape
from types import SimpleNamespace
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.filters import Command, StateFilter
from aiogram import BaseMiddleware
from typing import Callable, Dict, Any, Awaitable
from aiogram.fsm.storage.base import StorageKey
from aiogram.types import KeyboardButton, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.exceptions import (TelegramBadRequest, TelegramEntityTooLarge, TelegramForbiddenError, TelegramNetworkError,
                                TelegramRetryAfter, TelegramServerError)
import subprocess
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from api_gemini import (gerar_texto_gemini, analisar_video_gemini, MODELOS_CASCATA_GEMINI, clientes_das_chaves, GRATIS,
                        sem_credito)
import api_shopee
import vendas
import videos
from api_shopee import converter_link_shopee, buscar_ofertas_shopee, testar_chaves_afiliado, ORIGEM_SEM_CONVERSAO
import chegou_ao_canal  # o post que chegou ao canal quando a rede caiu no meio do envio
import links_shopee  # achar links da Shopee do mesmo jeito em todos os robôs
from assistente_shopee_video import com_os_acentos  # o acento que faltou no nome do produto
import legendas  # legenda dos posts e pedido de nome e hashtags à IA, iguais em todos os robôs
from links_grupos import nome_clicavel  # nome do grupo como atalho para abri-lo
from links_grupos import arroba as arroba_do_grupo
from teclados import (montar_teclado, teclado_com_cancelar, teclado_cancelar, teclado_aprovar_cancelar, teclado_janela_dia_todo,
                      teclado_relatorios, botoes_para_um_amigo, com_o_botao_de_abrir)
import fila_espelhador  # a fila do Espelhador, no banco
from motor_filas import calcular_horarios_distribuicao, aplicar_limite_diario_fila, ler_faixa_limite, sortear_teto_do_dia, faixa_de_config, recompactar_horarios

import matplotlib.pyplot as plt
import io
import sqlite3
import db
import painel_espelhos
import painel_notas
import painel_shopee_video  # painel do robô da Shopee Vídeo (Outros Canais)
import painel_video_do_produto  # Vídeo de um Produto 🎬: o vídeo do produto que o Rafael escolhe pelo link
import painel_nao_postados  # Não Postados 📼: os vídeos mandados que o Rafael ainda não postou, de volta ao privado
import amigos_shopee_video  # o grupo dos amigos: os vídeos que os amigos liberados pedem no grupo (Shopee Vídeo)
import replicas  # o produto que parece réplica, fora dos vídeos novos e dos achadinhos
import robo_shopee_video  # a suspensão da conta de Shopee Vídeo, que pausa o Canal Afiliados sozinho
import painel_convites  # Convites nos Grupos dos outros (Outros Canais, P452 3)
import painel_acessos  # Acessos do Servidor: Tailscale, Oracle e a senha do backup (Opções do Servidor)
import painel_admins  # Administradores dos grupos e canais (Opções do Servidor)
import registro_privado  # a receita da chave, também a da senha da cópia do backup
import painel_ia  # IA: o link da conversa com o Claude (Opções do Servidor)
import painel_vendas  # Vendas por Grupo 🧭: de onde veio cada venda (Relatório Geral)
import editor_pelo_bot  # o vídeo solto no privado e no grupo dos amigos, editado pelo Claude (P428 1 e P429 3)
import espera_do_claude  # o vídeo do assistente e do grupo dos amigos esperando a edição do Claude (P434 1)
import pool_contas  # contas dos userbots (quem espelha, quem reposta)
import blacklist_captura  # de quem os userbots nunca capturam
import repetidos_publico  # vídeo que já foi ao Grupo Público não vai de novo
import alvos_sem_acesso  # alvos da divulgação a que a conta perdeu o acesso
import rotas_espelhador  # as rotas do Espelhador, no banco
import rotas_sem_permissao  # a rota do Espelhador sem permissão no destino pausa depois de 7 dias (P384 1)
import backup_dados  # backup diário do banco, sessões e .env em ~/backups
import armazem_fsm  # o passo dos fluxos do privado do Rafael também no banco
import alertas  # os graves avisados na hora (robô fora do ar), conferidos também aqui
import registro_processos  # cada processo dos robôs, 3 dias, para o checkup do dia
import conta_reserva  # a conta nova do Rafael se a principal for banida (P412 e P413)
import rotinas  # em que canal sai cada rotina de texto
import conferencia_espiao  # o nome que a IA do Espião deu confere com o produto?
import perguntas_rafael  # as perguntas do Claude no privado, lembradas de hora em hora
import mudancas_rafael  # as mudanças do Claude, com o antes e o depois, e o "volta N" do Rafael
import edicao_claude  # a chamada do Claude na hora, pelo PR de avisos
import propaganda_publico  # a propaganda dos outros sai do Grupo Público na hora
import precos_vistos  # o menor preço de cada produto que os robôs viram em 30 dias
import promessas  # o que nenhum texto nosso promete, também a chamada do Achadinho
import arte_do_achadinho  # a foto do Achadinho com o preço na faixa de baixo
import apresentacao_canais  # a descrição dos canais: o que a pessoa ganha, antes de entrar
import avisos_de_preco  # o Me avise se baixar 🔔 do Buscador da Central de Achadinhos
import canais_abertos  # os canais abertos que completam o dia fraco do Viral
import pack_de_videos  # os vídeos do pack que o Rafael comprou (P458 2)
import faxina_viral  # o resumo da faxina do Acervo Viral, que roda no divulgacao_canal
import envios_em_curso  # na parada do bot, o vídeo que está subindo termina de ir
import epocas  # as datas do comércio: a festa do Bom Dia e o achadinho da época
import etiquetas_dos_links  # o tipo do post na etiqueta de cada link de afiliado
import ofertas_exclusivas  # as lojas que pagam mais à conta dele: o achadinho do dia
import exemplos  # os exemplos das perguntas dos painéis, com o que está valendo agora
import pedidos_do_canal  # os vídeos do robô da Shopee Vídeo que vão ao Canal Afiliados
import servico_apify  # o Baixador entrega os vídeos da Shopee Vídeo? (a chave da Apify, P452 3)
import textos_dos_canais  # o que nenhum texto dos canais promete nem manda fazer
from textos_dos_canais import PROMESSA, REGRA_DO_CONVITE, REGRA_SEM_PROMESSA
import tendencia_shopee_video  # a medição da P135: os sinais de tendência dos vídeos da fonte do robô
import reposicao_shopee_video  # os posts do robô da Shopee Vídeo que perderam o anúncio (P364 1)
from utils import (registrar_erro_json, ler_cache_nomes_grupos, salvar_nome_grupo, validar_e_formatar_alvo,
                   mencao_do_usuario)

logger = configurar_logs(__name__)

# temp/: downloads de passagem (a faxina de disco limpa o que sobra).
os.makedirs("temp", exist_ok=True)

def inicializar_banco_sqlite():
    """
    Cria as tabelas do banco compartilhado e as colunas novas. Roda ao importar o
    módulo; ALTER TABLE de coluna que já existe falha e é ignorado.
    """
    logger.info("🚀 Preparando a fundação de dados em SQLite...")
    with db.conexao() as conexao:
        cursor = conexao.cursor()
    
        # Fila do canal principal (vídeos criados em Criar Postagem).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS fila_postagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_unico TEXT UNIQUE,
                caminho_video TEXT,
                video_id TEXT,
                legenda TEXT,
                data_alvo TEXT,
                status TEXT DEFAULT 'PENDENTE',
                prioridade INTEGER DEFAULT 0,
                data_postagem TEXT,
                horario_postagem TEXT
            )
        ''')
    
        # Configurações de todos os robôs: chave -> JSON (db.ler_config / db.salvar_config).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS configuracoes (
                chave TEXT PRIMARY KEY,
                valor TEXT
            )
        ''')
    
        # Mensagens a apagar na faxina da madrugada (registrar_lixeira).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS lixeira_mensagens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                msg_id INTEGER,
                chat_id TEXT,
                data_inclusao TEXT
            )
        ''')
    
        # Log de erros (registrar_erro_json do utils).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS erros_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                origem TEXT,
                erro TEXT
            )
        ''')

        # fila_autorais (criada pelo espelhador_videos_autorais): colunas da repostagem no Grupo Público.
        try:
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN repostado_publico INTEGER DEFAULT 0")
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN data_repost_publico TEXT")
            logger.info("📦 Banco de dados atualizado: Colunas de Repostagem Pública adicionadas à fila_autorais.")
        except sqlite3.OperationalError:
            pass

        # fila_autorais: data-alvo e status próprios do Grupo Público.
        try:
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN data_alvo_publico TEXT")
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN status_publico TEXT")
            logger.info("📦 Banco de dados atualizado: Colunas 'data_alvo_publico' e 'status_publico' adicionadas à fila_autorais.")
        except sqlite3.OperationalError:
            pass

        # status_publico sozinho, para bancos que já tinham data_alvo_publico (o bloco acima para no primeiro erro).
        try:
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN status_publico TEXT")
            logger.info("📦 Banco de dados atualizado: Coluna 'status_publico' adicionada à fila_autorais.")
        except sqlite3.OperationalError:
            pass
        
        # msg_postada_id: id da mensagem publicada; monta o link "(Destino)" no relatório.
        for _tabela_msg in ("fila_autorais", "fila_publico"):
            try:
                cursor.execute(f"ALTER TABLE {_tabela_msg} ADD COLUMN msg_postada_id INTEGER")
                logger.info(f"📦 Banco de dados atualizado: Coluna 'msg_postada_id' adicionada à {_tabela_msg}.")
            except sqlite3.OperationalError:
                pass

        # fila_publico.caminho_arquivo: vídeo baixado pelo Correio Público (userbot). O bot não
        # consegue copiar do canal de origem, que não é nosso, e publica a partir do disco.
        try:
            cursor.execute("ALTER TABLE fila_publico ADD COLUMN caminho_arquivo TEXT")
            logger.info("📦 Banco de dados atualizado: Coluna 'caminho_arquivo' adicionada à fila_publico.")
        except sqlite3.OperationalError:
            pass

        # fila_autorais.data_postagem: hora real da publicação do retorno, mostrada no relatório.
        try:
            cursor.execute("ALTER TABLE fila_autorais ADD COLUMN data_postagem TEXT")
            logger.info("📦 Banco de dados atualizado: Coluna 'data_postagem' adicionada à fila_autorais.")
        except sqlite3.OperationalError:
            pass

        # Parceiros: afiliados terceiros que repostam com as próprias credenciais. Cada um
        # tem canais, atraso e cota próprios; nada é compartilhado com o dono.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS parceiros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT,
                app_id TEXT,
                app_secret TEXT,
                canal_origem TEXT,
                canal_destino TEXT,
                dias_atraso INTEGER DEFAULT 30,
                limite_diario INTEGER DEFAULT 6,
                ativo INTEGER DEFAULT 1,
                data_cadastro TEXT
            )
        ''')

        # Parceiros: acesso do userbot ao canal de origem, janela de publicação própria
        # (0 a 24 = dia todo) e o @ do parceiro, que credita os vídeos dele na Vídeos da
        # Comunidade do Grupo Público.
        for coluna, tipo in [("origem_ok", "INTEGER DEFAULT 0"), ("origem_erro", "TEXT"),
                             ("janela_inicio", "INTEGER DEFAULT 0"), ("janela_fim", "INTEGER DEFAULT 24"),
                             ("limite_min", "INTEGER DEFAULT 0"), ("limite_max", "INTEGER DEFAULT 0"),
                             ("arroba", "TEXT DEFAULT ''")]:
            try:
                cursor.execute(f"ALTER TABLE parceiros ADD COLUMN {coluna} {tipo}")
            except sqlite3.OperationalError:
                pass

        # Reserva global: um vídeo (ou produto) sai num canal só. Quem reserva primeiro leva:
        # o dono, no sorteio do Grupo Público, ou um parceiro.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS videos_reservados (
                video_id TEXT PRIMARY KEY,
                parceiro_id INTEGER,
                data_reserva TEXT
            )
        ''')

        # Achadinhos já enviados, para o garimpo não repetir item.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS achadinhos_enviados (
                item_id TEXT PRIMARY KEY,
                data_envio TEXT,
                nicho TEXT
            )
        ''')

        # Migração única: a lista antiga (JSON com os últimos 500) vai para a tabela.
        try:
            cursor.execute("SELECT valor FROM configuracoes WHERE chave = 'achadinhos_enviados'")
            antigo = cursor.fetchone()
            if antigo:
                lista_antiga = json.loads(antigo[0])
                if isinstance(lista_antiga, list) and lista_antiga:
                    agora_mig = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    for item_id in lista_antiga:
                        cursor.execute("INSERT OR IGNORE INTO achadinhos_enviados (item_id, data_envio, nicho) VALUES (?, ?, ?)",
                                       (str(item_id), agora_mig, "migrado"))
                    logger.info(f"📦 Migração: {len(lista_antiga)} achadinhos antigos movidos para a memória permanente.")
                cursor.execute("DELETE FROM configuracoes WHERE chave = 'achadinhos_enviados'")
        except Exception as e:
            logger.warning(f"⚠️ Não foi possível migrar a lista antiga de achadinhos: {e}")

        # Métricas diárias, usadas como prova social nas mensagens de rotina.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS historico_metricas (
                data TEXT,
                chave TEXT,
                valor INTEGER,
                PRIMARY KEY (data, chave)
            )
        ''')
        
        # Tentativas de envio de cada vídeo do canal principal (executar_postagem_fila).
        try:
            cursor.execute("ALTER TABLE fila_postagens ADD COLUMN tentativas INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass

        # fila_parceiros (criada pelo robô dos Autorais): link do post de origem no Telegram,
        # mensagem publicada no destino e nome do produto. Sem a tabela, nada a fazer.
        for coluna in ("link_post_origem TEXT DEFAULT ''", "msg_postada_id INTEGER", "nome_produto TEXT DEFAULT ''"):
            try:
                cursor.execute(f"ALTER TABLE fila_parceiros ADD COLUMN {coluna}")
            except sqlite3.OperationalError:
                pass  # coluna já existe ou a tabela ainda não nasceu

        # erros_logs: rastro do código e contexto (registrar_erro_json do utils).
        try:
            cursor.execute("ALTER TABLE erros_logs ADD COLUMN rastro_codigo TEXT")
            cursor.execute("ALTER TABLE erros_logs ADD COLUMN contexto TEXT")
            logger.info("📦 Banco de dados atualizado: Colunas 'rastro_codigo' e 'contexto' adicionadas à tabela erros_logs.")
        except sqlite3.OperationalError:
            pass
    
    logger.info("✅ Estrutura SQLite blindada e pronta para receber operações de leitura/escrita.")

inicializar_banco_sqlite()

API_TOKEN = os.getenv('TELEGRAM_TOKEN')
# ==========================================================================
# Contas que operam neste robô
#
# Bot oficial (aiogram):
#   @ShopeeVbot · id 8707808275
#   → é quem publica no Grupo Público, nos canais dos parceiros e no Acervo Viral
#   → só enxerga chat em que foi adicionado; em canal, precisa ser administrador
#
# Administrador (dono do painel):
#   Rafaelnm (PRINCIPAL) · @Rafaelnm · id 1226920464  ← o ADMIN_ID abaixo
#   → é o único id que os handlers do painel aceitam
#   → é o nome creditado em "👤 Vídeo enviado por" nas repostagens
#
# A conta secundária (id 8940405855) NÃO opera aqui — ela vive nos userbots
# do espelhador. Ver os cabeçalhos de espelhador_videos_autorais.py e
# motor_userbot.py.
# ==========================================================================
ADMIN_ID = 1226920464
GRUPO_ID = -1003909405581
LINK_GRUPO = "https://t.me/shopee_video_afiliado"
GRUPO_VIRAL_ID = -1003932482573
LINK_GRUPO_VIRAL = "https://t.me/acervo_viral_shopee"
LINK_GRUPO_PUBLICO = "https://t.me/GrupoPublicoAfiliados"
LINK_CANAL_ACHADINHOS = "https://t.me/centraldeachadinhosvip"

# Número da próxima postagem do canal principal (contador.txt).
def ler_contador():
    try:
        with open("contador.txt", "r") as f:
            return int(f.read().strip())
    except FileNotFoundError:
        return 1  # arquivo ausente: começa do 1

def salvar_contador(numero):
    with open("contador.txt", "w") as f:
        f.write(str(numero))

def formatar_nome_alvo(alvo, cache_nomes, nome_status=None):
    """
    Monta 'Grupo › Tópico' para alvos de fórum (-100xxx:281); sem isso, alvos do mesmo
    grupo aparecem com nome idêntico. nome_status = nome vindo do status_alvos (é
    sempre o nome do GRUPO).
    """
    alvo_str = str(alvo)
    if ":" not in alvo_str:
        return nome_status or cache_nomes.get(alvo_str) or alvo_str

    base, topico = alvo_str.split(":", 1)
    nome_grupo = nome_status or cache_nomes.get(base) or base
    nome_topico = cache_nomes.get(f"{base}_{topico}") or cache_nomes.get(f"{base}:{topico}")
    if not nome_topico:
        nome_topico = "Geral" if topico.strip() == "1" else f"Tópico {topico}"
    return f"{nome_grupo} › {nome_topico}"

# --- Estados (FSM) dos fluxos do painel ---
class PostagemFluxo(StatesGroup):
    aguardando_video = State()             
    aguardando_confirmacao_nome = State()  
    aguardando_chamada_manual = State()    
    aguardando_decisao_erro = State()
    aguardando_plataforma = State()
    aguardando_link_video_shopee = State()
    aguardando_link_video_tiktok = State()
    # Links coletados separadamente para cada plataforma.
    aguardando_links_shopee = State()
    aguardando_links_tiktok = State()

class ConfigFluxo(StatesGroup):
    aguardando_novo_numero = State()
    aguardando_confirmacao_zerar = State()
    aguardando_confirmacao_zerar_filas = State()
    aguardando_selecao_limpeza = State()  # passo 1: escolher o que limpar
    aguardando_acao_limpeza = State()  # passo 2: confirmar a limpeza
    aguardando_confirmacao_reiniciar = State()
    aguardando_confirmacao_rotinas = State()  # aprovar antes de recalcular a grade

class ConfigDivulgacao(StatesGroup):
    menu_principal = State()
    aguardando_alvos = State()
    aguardando_exclusao_alvo = State()
    aguardando_tipo_edicao = State()
    aguardando_selecao_alvo = State()
    aguardando_valores_unificados = State()
    aguardando_confirmacao_pausa = State()

class ConfigDivulgacaoViral(StatesGroup):
    menu_principal = State()
    aguardando_alvos = State()
    aguardando_exclusao_alvo = State()
    aguardando_tipo_edicao = State()
    aguardando_selecao_alvo = State()
    aguardando_valores_unificados = State()
    aguardando_confirmacao_pausa = State()

class ConfigDivulgacaoEscopo(StatesGroup):
    """Estados compartilhados pelos painéis de SPAM por escopo (Público e
    Achadinhos). Qual painel está aberto fica no FSM em `escopo_div`."""
    menu_principal = State()
    aguardando_alvos = State()
    aguardando_exclusao_alvo = State()
    aguardando_tipo_edicao = State()
    aguardando_selecao_alvo = State()
    aguardando_valores_unificados = State()

class ConfigRotina(StatesGroup):
    menu_principal = State()
    aguardando_novo_horario = State()
    aguardando_confirmacao_pausa = State()
    aguardando_confirmacao_disparo = State()  # disparos manuais do Público
    aguardando_alvos_rotina = State()  # tópicos que recebem as rotinas
    aguardando_confirmacao_alvos_rotina = State()
    aguardando_link_da_isca = State()  # o link da página dos cupons do dia (P327 2)

class ConfigPausa(StatesGroup):
    menu_principal = State()

class PausaProgramadaFluxo(StatesGroup):
    aguardando_data_retorno = State()
    aguardando_selecao_servicos = State()
    aguardando_confirmacao_pausa = State()
    aguardando_intencao_encerramento = State()
    aguardando_confirmacao_encerramento = State()

class EspiaoFluxo(StatesGroup):
    menu_principal = State()
    aguardando_novo_alvo = State()
    aguardando_confirmacao_alvo = State()
    aguardando_remocao_alvo = State()
    aguardando_confirmacao_remocao = State()
    aguardando_canal_destino = State()
    aguardando_confirmacao_destino = State()
    aguardando_confirmacao_forcar_clones = State()
    aguardando_acao_blacklist = State()
    aguardando_blacklist_add = State()
    aguardando_blacklist_remove = State()
    aguardando_confirmacao_blacklist_conflito = State()
    aguardando_acao_analise = State()

class AchadinhosFluxo(StatesGroup):
    menu_principal = State()
    aguardando_nome = State()
    aguardando_destino = State()
    aguardando_keywords = State()
    aguardando_remocao = State()
    aguardando_confirmacao_remocao = State()
    aguardando_selecao_edicao = State()
    aguardando_campo_edicao = State()
    aguardando_novo_valor_edicao = State()
    aguardando_confirmacao_edicao = State()
    aguardando_janela = State()
    aguardando_confirmacao_janela = State()
    aguardando_nichos_ciclo = State()

class SubmissaoAdminFluxo(StatesGroup):
    menu_principal = State()
    aguardando_confirmacao_toggle = State()
    
    # Regras de Repostagem do Grupo Público
    aguardando_repost_dias = State()
    aguardando_repost_limite = State()
    aguardando_confirmacao_repost_dias = State()
    aguardando_confirmacao_repost_limite = State()
    aguardando_confirmacao_pausa_repost = State()
    aguardando_repost_origem = State()
    aguardando_repost_destino = State()
    aguardando_confirmacao_destino = State()  # confirma troca de origem/destino

    # Cadastro de parceiros (8 passos + confirmação)
    parceiro_nome = State()
    parceiro_arroba = State()
    parceiro_app_id = State()
    parceiro_app_secret = State()
    parceiro_origem = State()
    parceiro_destino = State()
    parceiro_dias = State()
    parceiro_limite = State()
    parceiro_confirmar = State()
    parceiro_selecionar = State()
    parceiro_editar_valor = State()
    parceiro_confirmar_exclusao = State()
    parceiro_confirmar_exclusao_total = State()
    
    # Edição do grupo e dos tópicos do módulo de submissão
    aguardando_selecao_edicao_grupo = State()
    aguardando_novo_valor_grupo = State()
    aguardando_confirmacao_grupo = State()

class SubmissaoUsuarioInterativa(StatesGroup):
    painel = State()  # painel único: vídeo e links entram em qualquer ordem

def ler_submissao_config():
    return db.ler_config("submissao_config", padrao={
        "ativo": False, 
        "grupo_id": None, 
        "topico_envio": None, 
        "topico_destino": None,
        "repost_origem": None,
        "repost_dias": 15,
        "repost_limite": 6,
        "repost_pausado": False,
        "repost_data_atual": "",
        "repost_qtd_hoje": 0,
        "repost_ultimo_horario": ""
    })

def salvar_submissao_config(dados):
    db.salvar_config("submissao_config", dados)

def destino_do_repost(config):
    """
    Onde saem os reposts do Grupo Público (os dos Autorais e o Disparar Repost Autoral): o repost_destino do painel
    ("-100123:5", o grupo e o tópico, ou só o grupo) ou, sem ele, o grupo e o tópico de postagem. Devolve (grupo,
    tópico); sem tópico, None.
    """
    repost_destino = config.get("repost_destino")
    if repost_destino:
        if ":" in str(repost_destino):
            grupo, topico = str(repost_destino).split(":")[:2]
            return grupo, int(topico)
        return str(repost_destino), None
    return config.get("grupo_id"), config.get("topico_destino")

class AutoraisFluxo(StatesGroup):
    menu_principal = State()
    aguardando_origem = State()
    aguardando_topico = State() 
    aguardando_confirmacao_origem = State()
    aguardando_destino = State()
    aguardando_confirmacao_destino = State()
    aguardando_dias_retorno = State()
    aguardando_confirmacao_dias_retorno = State()
    aguardando_limite_videos = State()
    aguardando_confirmacao_limite_videos = State()
    aguardando_janela_autorais = State()  # janela de horário do retorno
    aguardando_confirmacao_janela_autorais = State()
    aguardando_confirmacao_pausa_repost = State()
    aguardando_confirmacao_pausa_robo = State()

class RelatoriosFluxo(StatesGroup):
    menu_filas = State()
    aguardando_rota_espelhador = State()  # qual rota do Espelhador mostrar
    aguardando_parceiro_detalhe = State()  # qual parceiro detalhar

class ConfigRotinaEspiao(StatesGroup):
    aguardando_janela = State()
    aguardando_confirmacao_janela = State()
    aguardando_intervalo_espiao = State()
    aguardando_modo = State()
    aguardando_confirmacao_tempo = State()

bot = Bot(token=API_TOKEN)
# O passo dos fluxos do privado do Rafael fica também no banco: o reinício de cada atualização
# não o perde (P146 3, armazem_fsm.py). As sessões da submissão pública nos grupos ficam só na
# memória: o bot as encerra ao subir (limpar_paineis_orfaos).
dp = Dispatcher(storage=armazem_fsm.ArmazemNoBanco(guardar=lambda key: key.chat_id == ADMIN_ID == key.user_id))
_lock_contador = asyncio.Lock()

scheduler = AsyncIOScheduler(timezone=FUSO_STR)

logger.info("🔄 Acoplando o módulo externo Espelhador ao fluxo principal...")
dp.include_router(painel_espelhos.router)

painel_espelhos.configurar_dependencias(bot, scheduler)
logger.info("✅ Módulo Espelhador montado com segurança.")

logger.info("🔄 Acoplando o módulo de Disparo de Notas ao fluxo principal...")
dp.include_router(painel_notas.router)
painel_notas.configurar_dependencias(bot, scheduler)
logger.info("✅ Módulo de Notas montado com segurança.")

dp.include_router(painel_shopee_video.router)
painel_shopee_video.configurar_dependencias(bot, scheduler, ADMIN_ID)
dp.include_router(painel_video_do_produto.router)
dp.include_router(painel_nao_postados.router)
painel_video_do_produto.configurar_dependencias(bot, scheduler)
painel_nao_postados.configurar_dependencias(bot, scheduler)

dp.include_router(amigos_shopee_video.router)
amigos_shopee_video.configurar_dependencias(bot, scheduler, ADMIN_ID)

dp.include_router(avisos_de_preco.router)

dp.include_router(painel_convites.router)
painel_convites.configurar_dependencias(bot, ADMIN_ID)

dp.include_router(painel_acessos.router)
painel_acessos.configurar_dependencias(bot, ADMIN_ID)

dp.include_router(painel_admins.router)
painel_admins.configurar_dependencias(bot, ADMIN_ID)

dp.include_router(painel_ia.router)
painel_ia.configurar_dependencias(bot, ADMIN_ID)

dp.include_router(painel_vendas.router)
painel_vendas.configurar_dependencias(ADMIN_ID)

# A propaganda de fora sai do Grupo Público antes de qualquer fluxo ver a mensagem, também a editada depois (P450 1).
dp.include_router(propaganda_publico.router)
propaganda_publico.configurar_dependencias(bot, ADMIN_ID)
dp.message.outer_middleware(propaganda_publico.PropagandaMiddleware())
dp.edited_message.outer_middleware(propaganda_publico.PropagandaMiddleware())

# Por último: o vídeo solto no privado vai ao editor pelo bot só se nenhum fluxo acima o espera (P428 1).
dp.include_router(editor_pelo_bot.roteador())
editor_pelo_bot.configurar_dependencias(bot, scheduler, ADMIN_ID)
espera_do_claude.configurar_dependencias(bot, scheduler, ADMIN_ID)

# --- Teclados ---
# O padrão (montar_teclado) e os teclados que vários painéis usam iguais
# (teclado_cancelar, teclado_aprovar_cancelar, teclado_janela_dia_todo) vêm do
# teclados.py, o mesmo dos painéis em arquivo próprio.
teclado_lista_negra = montar_teclado([
    [KeyboardButton(text="➕ Add à Blacklist"), KeyboardButton(text="🗑️ Remover da Blacklist")],
    [KeyboardButton(text="Cancelar ❌")],
])
teclado_encerrar_pausa = montar_teclado([[KeyboardButton(text="Encerrar Pausa Agora ▶️")], [KeyboardButton(text="Voltar 🔙")]])

teclado_plataforma = montar_teclado([
    [KeyboardButton(text="Ambos 🛒🎵")],
    [KeyboardButton(text="Apenas Shopee 🛒"), KeyboardButton(text="Apenas TikTok 🎵")],
    [KeyboardButton(text="Cancelar ❌")]
])

# Cancelar só da tela de alvos do Grupo Público. O texto é próprio de propósito: o
# handler usa StateFilter("*") e continua funcionando mesmo sem o passo do FSM (um passo
# parado há mais de um dia não volta do banco: armazem_fsm.HORAS_GUARDADO).
teclado_cancelar_alvos_publico = montar_teclado([[KeyboardButton(text="❌ Cancelar e Voltar às Rotinas")]])

teclado_erro_ia = montar_teclado([
    [KeyboardButton(text="Tentar Novamente 🔄"), KeyboardButton(text="Digitar Manualmente ✍️")],
    [KeyboardButton(text="Cancelar ❌")]
])

teclado_confirmacao = montar_teclado([
    [KeyboardButton(text="Aprovar ✅"), KeyboardButton(text="Digitar Nome ✍️")],
    [KeyboardButton(text="Cancelar ❌")]
])

# Coleta de links e encerramento da postagem.
teclado_finalizar = montar_teclado([
    [KeyboardButton(text="Finalizar ✅")],
    [KeyboardButton(text="Cancelar ❌")]
])

teclado_opcoes_numero = montar_teclado([
    [KeyboardButton(text="Editar Número ✏️"), KeyboardButton(text="Zerar Contador 🔄")],
    [KeyboardButton(text="Voltar 🔙")]
])

def obter_teclado_configuracoes_gerais():
    dados_pausa = ler_pausa_programada()
    texto_botao_pausa = "Retomar Postagens ▶️" if dados_pausa.get("ativa") else "Pausar Postagens 🛑"
    
    botoes = [
        [KeyboardButton(text="Mensagens de Rotina ⏰"), KeyboardButton(text="SPAM em Grupos 📢")],
        [KeyboardButton(text="Editar Número da Postagem 🔢"), KeyboardButton(text=texto_botao_pausa)],
        [KeyboardButton(text="🔄 Atualizar Rotinas"), KeyboardButton(text="Zerar Filas e Tarefas 🧹")],
        [KeyboardButton(text="Voltar 🔙")]
    ]
    return montar_teclado(botoes)

teclado_opcoes_divulgacao = montar_teclado([
    [KeyboardButton(text="Adicionar Alvo ➕"), KeyboardButton(text="Excluir Alvo 🗑️")],
    [KeyboardButton(text="Editar Configurações ⚙️"), KeyboardButton(text="Forçar Disparo Agora 🚀")],
    [KeyboardButton(text="Pausar SPAM ⏸️"), KeyboardButton(text="Voltar às Configs 🔙")]
])

teclado_tipo_edicao = montar_teclado([
    [KeyboardButton(text="Global 🌍"), KeyboardButton(text="Por Alvo 🎯")],
    [KeyboardButton(text="Cancelar ❌")]
])

def obter_teclado_outros_canais():
    return montar_teclado([
        [KeyboardButton(text="Espião Afiliados 🕵️"), KeyboardButton(text="Espelhador de Canais 🔄")],
        [KeyboardButton(text="Vídeos Autorais 🎥"), KeyboardButton(text="Grupo Público 📬")],
        [KeyboardButton(text="Gerador de Achadinhos 🛍️"), KeyboardButton(text="Shopee Vídeo 🎬")],
        [KeyboardButton(text=painel_convites.BOTAO)],
        [KeyboardButton(text="Voltar ao Início 🔙")]
    ])

teclado_outros_canais = obter_teclado_outros_canais()

teclado_menu_achadinhos = montar_teclado([
    [KeyboardButton(text="Adicionar Nicho ➕"), KeyboardButton(text="Remover Nicho 🗑️")],
    [KeyboardButton(text="Editar Nicho ✏️"), KeyboardButton(text="Forçar Garimpo 🚀")],
    [KeyboardButton(text="Janela de Horário ⏰"), KeyboardButton(text="Nichos por Ciclo 🔄")],
    [KeyboardButton(text="SPAM do Achadinhos 📢")],
    [KeyboardButton(text="Voltar aos Canais 🔙")]
])


teclado_edicao_nicho = montar_teclado([
    [KeyboardButton(text="Editar Nome 📝"), KeyboardButton(text="Editar Destino 🎯")],
    [KeyboardButton(text="Editar Tópico 💬"), KeyboardButton(text="Editar Palavras-chave 🔑")],
    [KeyboardButton(text="Cancelar ❌")]
])

# Menu inicial.
def obter_teclado_raiz():
    botoes = [
        [KeyboardButton(text="Canal Afiliados 📺"), KeyboardButton(text="Outros Canais 🗂️")],
        [KeyboardButton(text="Relatório Geral 📊")],
        [KeyboardButton(text="Opções do Servidor ⚙️")]
    ]
    return montar_teclado(botoes)

def obter_teclado_principal():
    botoes = [
        [KeyboardButton(text="Criar Postagem 📝"), KeyboardButton(text="Gerenciar Fila 📋")],
        [KeyboardButton(text="🛠️ Configurações Avançadas")],
        [KeyboardButton(text="Voltar ao Início 🔙")]
    ]
    return montar_teclado(botoes)

# Menu Opções do Servidor.
def obter_teclado_opcoes_servidor():
    botoes = [
        [KeyboardButton(text="Monitorar Servidor 🖥️"), KeyboardButton(text="Zerar Filas e Tarefas 🧹")],
        [KeyboardButton(text="Reiniciar Robôs 🔄"), KeyboardButton(text="Acessos do Servidor 🔐")],
        [KeyboardButton(text=painel_admins.BOTAO), KeyboardButton(text=painel_ia.BOTAO)],
        [KeyboardButton(text="Voltar ao Início 🔙")]
    ]
    return montar_teclado(botoes)

# --- Espião: configuração e análise dos canais vigiados ---
def ler_alvos_espiao():
    padrao = {"alvos": [], "canal_destino": None, "status_alvos": {}}
    return db.ler_config("alvos_espiao", padrao, arquivo_legado="alvos_espiao.json")

def salvar_alvos_espiao(dados):
    db.salvar_config("alvos_espiao", dados)

teclado_menu_espiao = montar_teclado([
    [KeyboardButton(text="Grupos Vigiados 📡")],
    [KeyboardButton(text="Forçar Postagens 🚀")],
    [KeyboardButton(text="⚙️ Automações (SPAM e Rotina)\u200b")],
    [KeyboardButton(text="Voltar aos Canais 🔙")]
])

teclado_automacoes_espiao = montar_teclado([
    [KeyboardButton(text="Rotinas do Espião ⏰"), KeyboardButton(text="SPAM do Espião 📢")],
    [KeyboardButton(text="Voltar ao Menu Espião 🔙")]
])

teclado_automacoes_publico = montar_teclado([
    [KeyboardButton(text="Rotinas do Público ⏰"), KeyboardButton(text="SPAM do Público 📢")],
    [KeyboardButton(text="Voltar ao Painel Público 🔙")]
])

teclado_opcoes_espiao = montar_teclado([
    [KeyboardButton(text="Definir Destino 🎯")],
    [KeyboardButton(text="Adicionar Grupo ➕"), KeyboardButton(text="Remover Grupo 🗑️")],
    [KeyboardButton(text="Editar Janela 🕒"), KeyboardButton(text="Editar Atraso ⏳")],
    [KeyboardButton(text="Analisar Canais Vigiados 🔎")],
    [KeyboardButton(text="Voltar ao Menu Espião 🔙")]
])

# --- O "volta N" das mudanças do Claude ---
# Antes de todo fluxo, para o "volta 3" do Rafael nunca ser lido como a resposta de uma pergunta de painel.
# Decisão do Rafael (P449 1): DECISOES.md, Trabalho com o Claude.

def _fala_de_uma_mudanca(message: types.Message):
    """O filtro: o texto do Rafael no privado fala de uma mudança do Claude? Leva os números e se ele quer a volta."""
    if message.chat.type != "private" or message.from_user is None or message.from_user.id != ADMIN_ID:
        return False
    respondida = message.reply_to_message.message_id if message.reply_to_message else None
    pedido = mudancas_rafael.pedido(message.text, respondida)
    return {"pedido_da_mudanca": pedido} if pedido else False


@dp.message(F.text, _fala_de_uma_mudanca, StateFilter("*"))
async def resposta_a_uma_mudanca(message: types.Message, pedido_da_mudanca):
    """
    O "volta 3" do Rafael, ou o que ele escreveu em resposta à mensagem de uma mudança: fica anotado, ele recebe a
    confirmação, e o Claude é chamado na hora pelo PR de avisos. Se a chamada falhar, ele vê pelo diagnóstico, na
    retomada seguinte.
    """
    numeros, quer_volta = pedido_da_mudanca
    respostas = [mudancas_rafael.responder(numero, message.text, quer_volta) for numero in numeros]
    await message.answer("\n".join(texto for _estado, texto in respostas))
    if any(estado == "anotada" for estado, _texto in respostas):
        registro_processos.registrar("bot_mestre", "mudança do Claude: resposta do Rafael",
                                     "volta pedida" if quer_volta else "comentário", ok=True)
        await asyncio.to_thread(edicao_claude.chamar_o_claude, mudancas_rafael.ACAO_DA_RESPOSTA)


async def mandar_as_mudancas_do_dia():
    """A lista das mudanças que o Claude fez no dia, com o número de cada uma; nada no dia com menos de duas."""
    mensagens = mudancas_rafael.lista_do_dia()
    if not mensagens:
        return
    for texto in mensagens:
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", disable_web_page_preview=True)
    registro_processos.registrar("bot_mestre", "mudança do Claude: lista do dia", "enviada", ok=True)


@dp.message(EspiaoFluxo.menu_principal, F.text == "Analisar Canais Vigiados 🔎")
async def menu_analise_canais_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    
    teclado_analise = montar_teclado([
        [KeyboardButton(text="Listar Todos 📜"), KeyboardButton(text="❌ Erros")],
        [KeyboardButton(text="⚠️ Duplicados")],
        [KeyboardButton(text="Voltar às Opções 🔙")]
    ])
    await message.answer("🔎 <b>Análise de Canais Vigiados</b>\nEscolha a ferramenta que deseja utilizar:", reply_markup=teclado_analise, parse_mode="HTML")
    await state.set_state(EspiaoFluxo.aguardando_acao_analise)

@dp.message(EspiaoFluxo.aguardando_acao_analise, F.text == "❌ Erros")
async def listar_erros_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    if not alvos:
        await message.answer("Não há grupos sendo monitorados.")
        return
        
    cache_nomes = ler_cache_nomes_grupos()
    status_alvos = dados.get("status_alvos", {})
    canais_com_erro = []
    texto = "❌ <b>Canais com Erro de Acesso (Espião)</b>\n\n"
    
    for i, alvo in enumerate(alvos, 1):
        info = status_alvos.get(str(alvo), {})
        if info.get("status") == "erro":
            nome = formatar_nome_alvo(alvo, cache_nomes, info.get("nome"))
            canais_com_erro.append(str(alvo))
            texto += f"<b>{i}.</b> ❌ {nome_clicavel(nome, alvo)} (<code>{alvo}</code>)\n"
            
    if not canais_com_erro:
        await message.answer("✅ <b>Tudo limpo!</b>\nNão há nenhum canal com erro de acesso no Espião.", parse_mode="HTML")
        return
        
    teclado_remover_erros = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Remover Todos com Erro 🗑️", callback_data="remover_erros_espiao")]]
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_remover_erros)

@dp.callback_query(F.data == "remover_erros_espiao")
async def remover_erros_espiao_callback(callback: types.CallbackQuery, state: FSMContext):
    if callback.from_user.id != ADMIN_ID: return
    dados = ler_alvos_espiao()
    alvos_atuais = dados.get("alvos", [])
    status_alvos = dados.get("status_alvos", {})
    
    alvos_limpos = []
    removidos = 0
    for alvo in alvos_atuais:
        info = status_alvos.get(str(alvo), {})
        if info.get("status") == "erro": removidos += 1
        else: alvos_limpos.append(alvo)
            
    if removidos > 0:
        dados["alvos"] = alvos_limpos
        salvar_alvos_espiao(dados)
        await callback.message.edit_text(f"✅ <b>Limpeza Concluída!</b>\n{removidos} canal(is) com erro foram removidos da escuta.", parse_mode="HTML")
    else:
        await callback.message.edit_text("Nenhum canal com erro foi encontrado para remover.")
    await callback.answer()

@dp.message(F.text == "Voltar às Opções 🔙", StateFilter("*"))
async def voltar_opcoes_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await menu_grupos_vigiados(message, state)


# --- Fila do canal principal (fila_postagens) ---
def ler_fila_postagens():
    """
    Fila do canal principal no formato que os menus usam ({"fila": [...]}, com
    data_adicao = data_alvo e postado = CONCLUIDO). Item com ERRO aparece como não postado.
    """
    import os
    # fila_postagens.json da versão antiga: migra para o SQLite uma vez e arquiva.
    if os.path.exists("fila_postagens.json"):
        try:
            logger.info("📦 Migrando dados antigos do JSON para o banco SQLite...")
            with open("fila_postagens.json", "r") as f:
                dados_antigos = json.load(f)
            
            salvar_fila_postagens(dados_antigos)
            os.rename("fila_postagens.json", "fila_postagens_bkp.json")
            logger.info("✅ Migração concluída com sucesso! Ficheiro antigo arquivado.")
        except Exception as e:
            logger.error(f"❌ Erro na migração do JSON: {e}")

    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
        
            # Ordem de exibição: data e depois a ordem dentro do dia.
            cursor.execute("SELECT * FROM fila_postagens ORDER BY data_alvo ASC, prioridade ASC")
            linhas = cursor.fetchall()
        
        fila = []
        for linha in linhas:
            fila.append({
                "id": linha["id_unico"],
                "caminho_video": linha["caminho_video"],
                "video_id": linha["video_id"],
                "legenda": linha["legenda"],
                "data_adicao": linha["data_alvo"],
                "postado": True if linha["status"] == 'CONCLUIDO' else False,
                "horario_postagem": linha["horario_postagem"],
                "data_postagem": linha["data_postagem"],
                "prioridade": linha["prioridade"]
            })
        return {"fila": fila}
    except Exception as e:
        logger.error(f"❌ Erro ao ler fila do SQLite: {e}")
        return {"fila": []}

def salvar_fila_postagens(dados):
    """
    Regrava fila_postagens inteira (DELETE + INSERT). Só a migração do JSON antigo usa;
    o resto do código grava com UPDATE/INSERT pontuais.
    """
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            fila = dados.get("fila", [])
        
            cursor.execute("DELETE FROM fila_postagens")
            for i, item in enumerate(fila):
                status = 'CONCLUIDO' if item.get("postado") else 'PENDENTE'
                cursor.execute('''
                    INSERT INTO fila_postagens 
                    (id_unico, caminho_video, video_id, legenda, data_alvo, status, prioridade, data_postagem, horario_postagem)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    item.get("id"),
                    item.get("caminho_video"),
                    item.get("video_id"),
                    item.get("legenda"),
                    item.get("data_adicao"),
                    status,
                    i + 1,
                    item.get("data_postagem"),
                    item.get("horario_postagem")
                ))
    except Exception as e:
        logger.error(f"❌ Erro ao reescrever fila no SQLite: {e}")


def proxima_vez_do_job(job, agora=None):
    """
    A próxima vez do job, no fuso de Brasília; None sem job ou com ele pausado. Na subida do
    bot, o main() monta a grade do dia antes do scheduler.start(), e o job ainda pendente não
    tem next_run_time: a próxima vez sai do gatilho dele. Sem ela, a grade cairia no padrão da
    config (a Boa Noite às 21:59) no lugar da hora sorteada.
    """
    if not job:
        return None
    if hasattr(job, "next_run_time"):
        quando = job.next_run_time
    else:
        quando = job.trigger.get_next_fire_time(None, agora or datetime.now(fuso_horario))
    return quando.astimezone(fuso_horario) if quando else None


def agendar_fila_postagens():
    """
    Refaz os agendamentos de hoje: espalha os vídeos pendentes entre o Bom Dia e a
    Boa Noite, um por bloco de tempo, com variação aleatória em torno do meio do bloco.
    Com a pausa programada ativa, só desfaz os agendamentos.
    """
    logger.info("🔄 Recalculando e agendando fila de postagens de forma DINÂMICA (Variação 50%)...")
    # Remove os agendamentos anteriores; são refeitos abaixo.
    for job in scheduler.get_jobs():
        if job.id.startswith('job_fila_postagem_'):
            job.remove()

    # Pausa programada: nenhum vídeo sai. Os pendentes voltam a ser agendados quando
    # ela acaba (fim pelo painel ou verificar_retorno_pausa_minuto).
    if ler_pausa_programada().get("ativa"):
        logger.info("⏸️ Pausa programada ativa: nenhum vídeo da fila foi agendado.")
        return

    # Pendentes de hoje. "2000-01-01" marca vídeo que entrou antes do Bom Dia (sai hoje).
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT id_unico FROM fila_postagens WHERE status = 'PENDENTE' AND (data_alvo <= ? OR data_alvo = '2000-01-01') ORDER BY prioridade ASC", (hoje_str,))
            pendentes_hoje = cursor.fetchall()
    except Exception as e:
        logger.error(f"❌ Erro ao ler fila no agendador: {e}")
        return

    if not pendentes_hoje:
        return

    dados_rotina = ler_config_rotina()
    # Vídeo só entre o Bom Dia e a Boa Noite: depois da Boa Noite de hoje, o expediente acabou e
    # os pendentes ficam para a grade do dia seguinte (sem o job dela, a janela ia até as 21:59).
    # Decisão do Rafael: DECISOES.md, Canal principal.
    if dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.info("🌙 A Boa Noite de hoje já saiu: os vídeos pendentes ficam para amanhã.")
        return
    
    # Janela do dia: do próximo Bom Dia até a Boa Noite (horário dos jobs ou o padrão da config).
    limite_inicio = proxima_vez_do_job(scheduler.get_job('job_rotina_bom_dia_0'), agora)
    if not limite_inicio:
        hora_inicio = dados_rotina.get("bom_dia", {}).get("inicio", 6)
        limite_inicio = agora.replace(hour=hora_inicio, minute=0, second=0, microsecond=0)

    limite_fim = proxima_vez_do_job(scheduler.get_job('job_rotina_boa_noite_0'), agora)
    if not limite_fim:
        hora_fim = dados_rotina.get("boa_noite", {}).get("inicio", 21)
        limite_fim = agora.replace(hour=hora_fim, minute=59, second=59, microsecond=0)

    import random
    from datetime import timedelta
    
    # Margem de 15 a 30 min para o vídeo não sair colado ao agora nem ao Bom Dia.
    margem_seguranca = timedelta(minutes=random.randint(15, 30))
    inicio_real = max(agora + margem_seguranca, limite_inicio + margem_seguranca)

    # O expediente já acabou: os vídeos esperam o dia seguinte.
    if inicio_real >= limite_fim:
        logger.warning("⚠️ O expediente de postagens encerrou por hoje. Vídeos aguardarão na fila para amanhã.")
        return

    minutos_disponiveis = (limite_fim - inicio_real).total_seconds() / 60
    qtd_pendentes = len(pendentes_hoje)
    
    # Divide o tempo restante em blocos iguais, um por vídeo.
    espacamento_bloco = minutos_disponiveis / qtd_pendentes
    tempo_acumulado = inicio_real

    for item in pendentes_hoje:
        id_unico = item["id_unico"]
        job_id = f"job_fila_postagem_{id_unico}"
        
        meio_do_bloco = tempo_acumulado + timedelta(minutes=(espacamento_bloco / 2))
        
        # Variação de até 50% do meio-bloco: com bloco de 5 h, o vídeo cai entre 1h15
        # antes e 1h15 depois do meio.
        variacao_max = int((espacamento_bloco / 2) * 0.50)
        
        # Pelo menos 2 min de variação, para bloco muito curto.
        variacao_max = max(2, variacao_max) 
        
        variacao = random.randint(-variacao_max, variacao_max)
        
        horario_final = meio_do_bloco + timedelta(minutes=variacao)

        # Nunca depois da Boa Noite nem no passado.
        if horario_final >= limite_fim:
            horario_final = limite_fim - timedelta(minutes=random.randint(2, 8))
        if horario_final <= agora:
            horario_final = agora + timedelta(minutes=random.randint(5, 15))

        scheduler.add_job(
            executar_postagem_fila, 
            'date', 
            run_date=horario_final, 
            args=[id_unico], 
            id=job_id, 
            replace_existing=True
        )
        logger.info(f"⏳ Postagem {id_unico[:8]} agendada dinamicamente para {horario_final.strftime('%H:%M:%S')}")
        
        tempo_acumulado += timedelta(minutes=espacamento_bloco)

def data_na_fila_do_canal(agora=None):
    """
    A data da fila do canal principal para um vídeo que entra agora: hoje ("2000-01-01",
    a marca de hoje) se o Bom Dia de hoje ainda não saiu, senão amanhã; e nunca antes do
    último vídeo da fila (ninguém fura a fila).
    """
    agora = agora or datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    if ler_config_rotina().get("ultimo_bom_dia") == hoje_str:
        data_alvo = (agora + timedelta(days=1)).strftime("%Y-%m-%d")
        logger.info("⏰ O 'Bom Dia' de hoje já passou. Data base projetada para Amanhã.")
    else:
        data_alvo = "2000-01-01"
        logger.info("⏰ O 'Bom Dia' de hoje ainda não passou (Madrugada/Manhã). Data base projetada para Hoje.")
    fila = ler_fila_postagens().get("fila", [])
    if fila:
        ultima = fila[-1].get("data_adicao", "2000-01-01")
        if ultima != "2000-01-01" and ultima > data_alvo:
            data_alvo = ultima
            logger.info(f"🚧 FIFO: O novo vídeo foi empurrado para o fim da fila: {data_alvo}")
    return data_alvo


def adicionar_na_fila_do_canal(caminho_video, video_id, legenda, data_alvo):
    """Põe o vídeo no fim do dia data_alvo da fila do canal principal. Devolve o id, ou None se o banco falhou."""
    logger.info(f"📅 Inserindo no Banco SQLite de forma concorrente. Data alvo: {data_alvo}")
    id_unico = f"{int(datetime.now().timestamp())}_{random.randint(1000, 9999)}"
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            # Próxima posição dentro do dia.
            cursor.execute("SELECT MAX(prioridade) FROM fila_postagens WHERE data_alvo = ?", (data_alvo,))
            proxima_prioridade = (cursor.fetchone()[0] or 0) + 1
            cursor.execute(
                "INSERT INTO fila_postagens (id_unico, caminho_video, video_id, legenda, data_alvo, prioridade) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (id_unico, caminho_video, video_id, legenda, data_alvo, proxima_prioridade))
        logger.info(f"✅ Vídeo blindado no SQLite com prioridade {proxima_prioridade}.")
        return id_unico
    except Exception as e:
        logger.error(f"❌ Erro grave ao inserir vídeo direto no banco: {e}")
        return None


def quando_publica_no_canal(data_alvo, agora=None):
    """O dia em que o vídeo da fila do canal sai, para o recibo: hoje, amanhã ou o dia da semana."""
    agora = agora or datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    amanha_str = (agora + timedelta(days=1)).strftime("%Y-%m-%d")
    if data_alvo == "2000-01-01" or data_alvo <= hoje_str:
        return f"🟢 <b>hoje</b> — {agora.strftime('%d/%m')}"
    try:
        dia = datetime.strptime(data_alvo, "%Y-%m-%d")
    except ValueError:
        return f"🔵 {data_alvo}"
    dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
    rotulo = "amanhã" if data_alvo == amanha_str else dias[dia.weekday()]
    cor = "🟡" if data_alvo == amanha_str else "🔵"
    return f"{cor} <b>{rotulo}</b> — {dia.strftime('%d/%m')}"


# Os vídeos do robô da Shopee Vídeo que o Rafael aprovou e o robô postou entram na fila do
# canal no padrão dele, como no Criar Postagem 📝. Decisões do Rafael (28/10, P62 a P64):
# DECISOES.md, Canal principal.
PROCESSO_ROBO_NO_CANAL = "canal afiliados: vídeo do robô"
# Erro ao pôr na fila (o banco, o Telegram): tenta de novo nas próximas voltas, até estas.
TENTATIVAS_DO_ROBO_NO_CANAL = 3
# O link do post no registro do "na fila": o checkup conta quantos saíram convertidos.
LINK_DO_POST_CONVERTIDO = "link do post convertido"
LINK_DO_POST_SEM_CONVERSAO = "link do post sem conversão"


async def link_do_post_no_canal(link_post):
    """
    O link do vídeo que o robô postou, no post do canal: convertido em link de afiliado, com a etiqueta do Canal
    Afiliados, para quem abre o vídeo por ele ficar com o cookie de 7 dias do Rafael (os links dos produtos já iam
    assim). A API que não converte (recusa, sem resposta) devolve o link como o app copiou, que vai como antes, e o
    api_shopee anota a falha, que o diagnóstico conta. Devolve (o link, se saiu convertido). O vídeo vai só ao
    canal; o que chega aos outros grupos (o Viral, pelo Espião) segue os painéis de cada robô (P320 e o
    pedido de 28/11: DECISOES.md, Canal principal).
    """
    link = await converter_link_shopee(link_post, [api_shopee.ETIQUETA_CANAL_AFILIADOS, etiquetas_dos_links.VIDEO])
    return (link, True) if link and link != link_post else (link_post, False)


async def com_a_etiqueta_do_canal(escrito):
    """
    (o que vai no post, se ficou com a etiqueta) do que o Rafael escreveu no Criar Postagem 📝 como link do vídeo ou de um produto: o link da
    Shopee de dentro do texto dá lugar ao convertido, com a etiqueta do Canal Afiliados, como nos vídeos do robô. Sem ela, a venda do post se
    misturava com as da Shopee Vídeo, que não têm etiqueta. Sem link da Shopee, ou com o que a API não converte, vai como ele escreveu. Pedido
    do Rafael (30/12/2026): DECISOES.md, Financeiro.
    """
    link = links_shopee.primeiro_link(escrito, links_shopee.PADRAO_LINK_QUALQUER)
    convertido, certo = await link_do_post_no_canal(link) if link else ("", False)
    if not certo:
        return escrito, False
    # O link escrito sem o https vem completo do primeiro_link.
    return escrito.replace(link if link in escrito else link.partition("://")[2], convertido, 1), True


async def levar_videos_do_robo_ao_canal():
    """
    Cada pedido do robô da Shopee Vídeo (pedidos_do_canal: a cópia do vídeo postado, o
    link do post e os links dos produtos) entra no fim da fila do Canal Afiliados: o
    número do contador do Criar Postagem, o item pela IA vendo o vídeo e a legenda do
    canal. O Rafael recebe no privado o número e o dia em que sai.
    """
    for pedido in pedidos_do_canal.pendentes():
        try:
            await _levar_video_do_robo_ao_canal(pedido)
        except Exception as e:
            tentativas = int(pedido.get("tentativas") or 0) + 1
            logger.error(f"❌ [Canal Afiliados] O vídeo do robô não entrou na fila ({tentativas}/"
                         f"{TENTATIVAS_DO_ROBO_NO_CANAL}): {type(e).__name__}")
            registro_processos.registrar("bot_mestre", PROCESSO_ROBO_NO_CANAL, f"erro ({type(e).__name__})", ok=False)
            if tentativas < TENTATIVAS_DO_ROBO_NO_CANAL:
                pedidos_do_canal.atualizar(pedido["id"], tentativas=tentativas)
                continue
            pedidos_do_canal.concluir(pedido["id"])
            await _avisar_do_canal("📺 <b>Canal Afiliados:</b> o vídeo que o robô postou na Shopee Vídeo não "
                                   f"entrou na fila do canal depois de {tentativas} tentativas ({type(e).__name__}).")


async def _levar_video_do_robo_ao_canal(pedido):
    arquivo = pedido.get("arquivo") or ""
    if not os.path.exists(arquivo):
        pedidos_do_canal.concluir(pedido["id"])
        registro_processos.registrar("bot_mestre", PROCESSO_ROBO_NO_CANAL, "de fora - vídeo perdido", ok=False)
        await _avisar_do_canal("📺 <b>Canal Afiliados:</b> o vídeo que o robô postou na Shopee Vídeo não entrou "
                               "na fila do canal: a cópia do vídeo sumiu do servidor.")
        return
    # O número fica no pedido: uma nova tentativa usa o mesmo, sem pular número.
    numero = pedido.get("numero")
    if not numero:
        async with _lock_contador:
            numero = ler_contador()
            salvar_contador(numero + 1)
        pedidos_do_canal.atualizar(pedido["id"], numero=numero)
    try:
        resposta = await analisar_video_gemini(arquivo, legendas.prompt_do_item(numero))
    except Exception as e:
        logger.warning(f"⚠️ [Canal Afiliados] A IA não deu o item do vídeo do robô: {type(e).__name__}")
        resposta = ""
    titulo = legendas.titulo_do_item(resposta, numero, pedido.get("produto", ""))
    link_do_video, convertido = await link_do_post_no_canal(pedido["link_post"])
    # A nota e os vendidos de cada produto, que o robô leu na API ao deixar o pedido (P326 2).
    provas = [legendas.prova_do_produto(numeros) for numeros in pedido.get("numeros") or []]
    agora = datetime.now(fuso_horario)
    data_alvo = data_na_fila_do_canal(agora)
    # O preço com o cupom do vídeo com valor e mínimo, só quando o cupom ainda vale no fim do dia do post (P338 1).
    dia_do_post = agora.strftime("%Y-%m-%d") if data_alvo == "2000-01-01" else data_alvo
    cupom = robo_shopee_video.linha_do_cupom_no_canal(pedido.get("preco"), dia_do_post, agora)
    legenda, _ = legendas.legenda_do_canal_que_cabe(titulo, shopee=(link_do_video, pedido.get("links") or []),
                                                    provas=provas, cupom=cupom)
    if not adicionar_na_fila_do_canal(arquivo, None, legenda, data_alvo):
        raise RuntimeError("a fila do canal não gravou")
    pedidos_do_canal.concluir(pedido["id"])
    detalhe = LINK_DO_POST_CONVERTIDO if convertido else LINK_DO_POST_SEM_CONVERSAO
    no_titulo, nos_links, com_numeros = legendas.provas_na_legenda(legenda, provas)
    if cupom:
        # Se a linha do preço com o cupom coube na legenda (P338 1), para o checkup: só sim ou não.
        detalhe += f"; preço com o cupom: {'sim' if html_escape(cupom, quote=False) in legenda else 'não'}"
    if com_numeros:
        # O que coube da nota e dos vendidos na legenda (P326 2), para o checkup: só números.
        detalhe += (f"; nota e vendidos: no título {'sim' if no_titulo else 'não'}, nos links {nos_links} de "
                    f"{com_numeros}")
    registro_processos.registrar("bot_mestre", PROCESSO_ROBO_NO_CANAL, "na fila", detalhe, ok=True)
    if data_alvo == "2000-01-01" or data_alvo <= agora.strftime("%Y-%m-%d"):
        agendar_fila_postagens()
    sem_links = "" if pedido.get("links") else ("\n\n⚠️ Foi sem os links dos produtos (a API de afiliado não os "
                                                 "achou), só com o link do vídeo.")
    await _avisar_do_canal(f"📺 <b>Canal Afiliados:</b> o vídeo que o robô postou na Shopee Vídeo entrou na fila "
                           f"do canal como <b>Vídeo #{numero}</b>.\n\n📅 Publica {quando_publica_no_canal(data_alvo, agora)}"
                           f"{sem_links}")


async def _avisar_do_canal(texto):
    try:
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML")
    except Exception as e:
        logger.warning(f"⚠️ [Canal Afiliados] O aviso não chegou ao Rafael: {type(e).__name__}")


async def motor_fila_minuto():
    """
    Fiscal de 1 em 1 minuto: no expediente (Bom Dia já saiu, Boa Noite não), se há
    vídeo pendente e nenhum agendado (reinício, falha), refaz a grade.
    """
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    
    dados_pausa = ler_pausa_programada()
    if dados_pausa.get("ativa"): return
    
    dados_rotina = ler_config_rotina()
    ultimo_bd = dados_rotina.get("ultimo_bom_dia", "")
    ultimo_bn = dados_rotina.get("ultimo_boa_noite", "")
    
    if ultimo_bd != hoje_str or ultimo_bn == hoje_str:
        return  # fora do expediente
        
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT COUNT(*) FROM fila_postagens WHERE status = 'PENDENTE' AND (data_alvo <= ? OR data_alvo = '2000-01-01')", (hoje_str,))
            qtd_db = cursor.fetchone()[0]
        
        if qtd_db > 0:
            qtd_jobs = sum(1 for job in scheduler.get_jobs() if job.id.startswith('job_fila_postagem_'))
            
            if qtd_jobs == 0:
                logger.warning("⚠️ O Fiscal detectou vídeos perdidos sem agendamento! Forçando auto-cura da grade...")
                agendar_fila_postagens()
                
    except Exception as e:
        logger.error(f"❌ Erro no Fiscal da Fila: {e}")

MAX_TENTATIVAS_POSTAGEM = 3
MINUTOS_ENTRE_TENTATIVAS = 10


def _file_id_do_video(mensagem):
    """O file_id do vídeo que o bot mandou; None na mensagem de que só o número voltou (mandar_ao_canal)."""
    return getattr(getattr(mensagem, "video", None), "file_id", None)


async def executar_postagem_fila(item_id):
    """
    Publica um vídeo da fila no canal principal (o arquivo do disco ou, sem ele, o
    file_id do Telegram) e marca CONCLUIDO. Falha de envio tenta de novo até
    MAX_TENTATIVAS_POSTAGEM; imagem ou vídeo perdido vira ERRO.
    """
    logger.info(f"📤 Iniciando processamento do vídeo {item_id}...")
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")

    # Job agendado antes de a pausa começar: o vídeo fica pendente para depois dela.
    if ler_pausa_programada().get("ativa"):
        logger.info(f"⏸️ Pausa programada ativa: vídeo {item_id} continua na fila.")
        return

    # Vídeo só entre o Bom Dia e a Boa Noite: o job que chega depois da Boa Noite de hoje (a nova
    # tentativa de um envio que falhou, a grade feita antes de ela mudar) não posta; o vídeo
    # continua pendente e sai na grade do dia seguinte. Decisão do Rafael: DECISOES.md, Canal principal.
    if ler_config_rotina().get("ultimo_boa_noite") == hoje_str:
        logger.info(f"🌙 A Boa Noite de hoje já saiu: o vídeo {item_id} fica para amanhã.")
        registro_processos.registrar("bot_mestre", "postagem canal principal", "para amanhã (depois da Boa Noite)",
                                     ok=None)
        return

    sucesso = False
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT * FROM fila_postagens WHERE id_unico = ?", (item_id,))
            item = cursor.fetchone()
        
            if not item:
                return
            
            # Só publica item PENDENTE: job repetido (fiscal, nova tentativa) não posta duas vezes.
            if item["status"] != 'PENDENTE':
                logger.warning(f"🛑 Bloqueio ativado: O vídeo já foi processado anteriormente (Status: {item['status']}). Postagem duplicada evitada.")
                return
            
            caminho_video = item["caminho_video"]
            video_id = item["video_id"]
            legenda = item["legenda"]
        
            falha_irreversivel = False
            novo_file_id = None
        
            if caminho_video and os.path.exists(caminho_video):
                # Imagem não vai como vídeo: descarta.
                if caminho_video.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')):
                    logger.warning("🚫 [Segurança] Upload cancelado! Ficheiro é uma imagem.")
                    try: os.remove(caminho_video)
                    except: pass
                    falha_irreversivel = True
                else:
                    medidas = await videos.para_o_telegram(caminho_video)
                    msg = await mandar_ao_canal(
                        lambda: bot.send_video(chat_id=GRUPO_ID, video=FSInputFile(caminho_video), caption=legenda,
                                               parse_mode="HTML", **medidas), GRUPO_ID, legenda)
                    novo_file_id = _file_id_do_video(msg)
                    sucesso = True
                    registrar_ultimo_post(GRUPO_ID, "video")  # para a intercalação de vídeo e texto (ver registrar_ultimo_post)
                    logger.info("🚀 [Fluxo] Vídeo enviado com sucesso pelo Motor Central.")
                    # Sem o file_id (a rede caiu, e só o número da mensagem voltou), o arquivo fica para as outras cópias
                    # dele na fila; a faxina do disco tira o que sobrar.
                    if novo_file_id:
                        try: os.remove(caminho_video)
                        except: pass
            elif video_id:
                await mandar_ao_canal(
                    lambda: bot.send_video(chat_id=GRUPO_ID, video=video_id, caption=legenda, parse_mode="HTML"), GRUPO_ID, legenda)
                sucesso = True
            else:
                logger.error("❌ Falha irreversível: Vídeo expirou ou foi perdido fisicamente.")
                falha_irreversivel = True
            
            if sucesso or falha_irreversivel:
                novo_status = 'CONCLUIDO' if sucesso else 'ERRO'
                cursor.execute("UPDATE fila_postagens SET status = ?, data_postagem = ?, horario_postagem = ? WHERE id_unico = ?", (novo_status, hoje_str, agora.strftime("%H:%M"), item_id))
            
                if sucesso and novo_file_id:
                    cursor.execute("UPDATE fila_postagens SET video_id = ?, caminho_video = NULL WHERE caminho_video = ? AND id_unico != ?", (novo_file_id, caminho_video, item_id))
                conexao.commit()
                registro_processos.registrar("bot_mestre", "postagem canal principal",
                                             "postado" if sucesso else "vídeo perdido ou imagem", ok=sucesso)
            
    except Exception as e:
        logger.error(f"❌ Falha crítica ao postar vídeo da fila: {e}")
        desistiu_apos = None
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                if sucesso:
                    # O vídeo já foi para o grupo e a falha veio depois: só falta marcar.
                    # Tentar de novo publicaria duas vezes.
                    cursor.execute("UPDATE fila_postagens SET status = 'CONCLUIDO', data_postagem = ?, horario_postagem = ? WHERE id_unico = ?",
                                   (hoje_str, agora.strftime("%H:%M"), item_id))
                else:
                    cursor.execute("SELECT COALESCE(tentativas, 0) FROM fila_postagens WHERE id_unico = ? AND status = 'PENDENTE'", (item_id,))
                    linha = cursor.fetchone()
                    if linha is not None:
                        tentativas = linha[0] + 1
                        if tentativas < MAX_TENTATIVAS_POSTAGEM:
                            cursor.execute("UPDATE fila_postagens SET tentativas = ? WHERE id_unico = ?", (tentativas, item_id))
                            nova_tentativa = agora + timedelta(minutes=MINUTOS_ENTRE_TENTATIVAS)
                            scheduler.add_job(executar_postagem_fila, 'date', run_date=nova_tentativa, args=[item_id],
                                              id=f"job_fila_postagem_{item_id}", replace_existing=True)
                            logger.warning(f"🔁 Tentativa {tentativas}/{MAX_TENTATIVAS_POSTAGEM} do vídeo {item_id} falhou; nova tentativa às {nova_tentativa.strftime('%H:%M')}.")
                        else:
                            # data_postagem preenchida: a faxina da madrugada tira o item da fila.
                            cursor.execute("UPDATE fila_postagens SET status = 'ERRO', tentativas = ?, data_postagem = ?, horario_postagem = ? WHERE id_unico = ?",
                                           (tentativas, hoje_str, agora.strftime("%H:%M"), item_id))
                            desistiu_apos = tentativas
        except Exception: pass
        # Só depois de fechar a conexão acima: registrar_erro_json grava por outra, que
        # esperaria esta soltar o banco (30 s com o robô parado) e desistiria sem registrar.
        if desistiu_apos:
            registrar_erro_json(f"Canal principal desistiu do vídeo {item_id} após {desistiu_apos} tentativas: {e}", origem="bot_mestre.py")
        registro_processos.registrar(
            "bot_mestre", "postagem canal principal",
            "postado (marcado depois)" if sucesso else "desistiu" if desistiu_apos else "falhou, tenta de novo",
            "" if sucesso else type(e).__name__, ok=bool(sucesso))

# Crédito do repost: o @ do administrador, perguntado ao Telegram.
_cache_credito_repost = {"valor": None, "expira": None}

async def obter_credito_repost():
    """
    Consulta o Telegram e devolve o @username do administrador, sem precisar digitar nada.
    Se a conta não tiver @, cai numa menção clicável pelo ID (que funciona sempre).
    O resultado fica em cache por 24h para não consultar a API a cada postagem.
    """
    agora = datetime.now(fuso_horario)

    if _cache_credito_repost["valor"] and _cache_credito_repost["expira"] and agora < _cache_credito_repost["expira"]:
        return _cache_credito_repost["valor"]

    try:
        usuario = await bot.get_chat(ADMIN_ID)
        if getattr(usuario, "username", None):
            credito = f"@{usuario.username}"
        else:
            nome = getattr(usuario, "first_name", None) or "Administrador"
            credito = f"<a href='tg://user?id={ADMIN_ID}'>{nome}</a>"

        _cache_credito_repost["valor"] = credito
        _cache_credito_repost["expira"] = agora + timedelta(hours=24)
        logger.info(f"👤 Crédito do repost resolvido automaticamente: {credito}")
        return credito
    except Exception as e:
        logger.warning(f"⚠️ Não foi possível obter o @ do administrador ({e}). Usando menção por ID.")
        return f"<a href='tg://user?id={ADMIN_ID}'>Administrador</a>"


def legenda_repost_publico(user_mention, nome_produto, link, legenda_original):
    """
    A legenda do vídeo dos Autorais repostado no Grupo Público (automático e Disparar
    Repost Autoral), no padrão do grupo: o crédito, o nome, o bloco da Shopee e as
    hashtags de categoria que a IA escolheu para o vídeo nos Autorais. Sem hashtags na
    legenda original, sai sem. Decisão do Rafael: DECISOES.md, Grupo Público e Achadinhos.
    """
    return legendas.legenda_grupo_publico(user_mention, nome_produto, link_shopee=link,
                                          hashtags=legendas.hashtags_da_legenda(legenda_original))


async def link_do_repost_publico(legenda_original):
    """
    O link do vídeo dos Autorais no post do Grupo Público, com a etiqueta do grupo: o da legenda tem a dos Autorais, e a venda do grupo
    aparecia como se fosse de lá. Sem a conversão, vai o da legenda, que já é de afiliado. Pedido do Rafael (30/12/2026): DECISOES.md,
    Financeiro.
    """
    link = links_shopee.primeiro_link(legenda_original)
    if not link:
        return "https://shopee.com.br"
    return await converter_link_shopee(link, [api_shopee.ETIQUETA_GRUPO_PUBLICO, etiquetas_dos_links.VIDEO], avisar_falha=False) or link


# --- Pausa programada ---
def ler_pausa_programada():
    padrao = {"ativa": False, "data_retorno": None, "servicos_pausados": []}
    return db.ler_config("pausa_programada", padrao, arquivo_legado="pausa_programada.json")

def salvar_pausa_programada(dados):
    db.salvar_config("pausa_programada", dados)

def exemplo_retorno_da_pausa():
    """O exemplo da data de retorno: amanhã às 15:00, para não mostrar um dia que já passou."""
    return (datetime.now(fuso_horario) + timedelta(days=1)).strftime("%d/%m") + " 15:00"

def recalcular_datas_pos_pausa():
    """
    Depois da pausa, empurra as datas dos pendentes pelo número de dias em que a
    fila ficou parada (de hoje até a data pendente mais antiga), mantendo os
    intervalos entre eles.
    """
    logger.info("🔄 Iniciando recálculo de datas no SQLite pós-pausa...")
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
        
            cursor.execute("SELECT MIN(data_alvo) FROM fila_postagens WHERE status = 'PENDENTE' AND data_alvo != '2000-01-01'")
            resultado = cursor.fetchone()
            menor_data_str = resultado[0] if resultado else None
        
            if not menor_data_str:
                logger.info("⚠️ Fila vazia ou sem datas futuras, nenhum ajuste necessário.")
                return
            
            from datetime import datetime, timedelta
            agora = datetime.now(fuso_horario)
            hoje_obj = agora.date()
            menor_data_obj = datetime.strptime(menor_data_str, "%Y-%m-%d").date()
        
            if menor_data_obj < hoje_obj:
                offset_dias = (hoje_obj - menor_data_obj).days
                logger.info(f"⏳ Deslocamento: {offset_dias} dias. Aplicando offset no banco...")
            
                cursor.execute("SELECT id_unico, data_alvo FROM fila_postagens WHERE status = 'PENDENTE' AND data_alvo != '2000-01-01'")
                itens = cursor.fetchall()
            
                for id_unico, d_str in itens:
                    d_obj = datetime.strptime(d_str, "%Y-%m-%d").date()
                    nova_data = d_obj + timedelta(days=offset_dias)
                    cursor.execute("UPDATE fila_postagens SET data_alvo = ? WHERE id_unico = ?", (nova_data.strftime("%Y-%m-%d"), id_unico))
                
                conexao.commit()
                logger.info("✅ Datas recalculadas no SQLite com sucesso.")
            else:
                logger.info("✅ O primeiro vídeo da fila já está no futuro ou presente. Nenhum offset necessário.")
            
    except Exception as e:
        logger.error(f"❌ Erro ao recalcular datas pós-pausa: {e}")

def retomar_grade_pos_pausa():
    """
    Fim da pausa programada: empurra as datas da fila e refaz a grade de hoje do canal
    principal, como o "Retomar Rotinas". Se o Bom Dia de hoje não saiu, ele sai em
    seguida e abre o expediente; vídeos e rotinas se distribuem até a Boa Noite.
    Depois do horário da Boa Noite o dia já acabou: fica tudo para a grade da madrugada.
    """
    recalcular_datas_pos_pausa()
    # Só agendar_fila_postagens() não basta: o job do Bom Dia que já passou aponta
    # para amanhã, e a fila tomava amanhã como início do expediente de hoje.
    hora_boa_noite = ler_config_rotina().get("boa_noite", {}).get("inicio", 21)
    if datetime.now(fuso_horario).hour < hora_boa_noite:
        agendar_tarefas_diarias(escopo="principal")
    else:
        agendar_fila_postagens()

async def verificar_pausa_diaria():
    """Todo dia às 9h, com a pausa ativa: troca o aviso de pausa no grupo por um novo."""
    logger.info("⏰ Iniciando verificação diária de pausa programada (envio de aviso)...")
    dados_pausa = ler_pausa_programada()
    if not dados_pausa.get("ativa"):
        return
        
    data_retorno_str = dados_pausa.get("data_retorno")
    if not data_retorno_str:
        return
        
    logger.info("🛑 Pausa ativa. Enviando aviso diário ao grupo principal...")
    
    id_aviso_imediato = dados_pausa.get("id_aviso_imediato")
    if id_aviso_imediato:
        logger.info("🧹 Excluindo aviso antigo para dar lugar ao novo aviso diário...")
        await apagar_mensagem_automatica(id_aviso_imediato, GRUPO_ID)

    motivo_salvo = dados_pausa.get("motivo", "organização interna e curadoria de novos conteúdos")
    data_curta = data_retorno_str.split(" ")[0][:5]

    prompt = (
        f"Você é um assistente de afiliados. Crie um aviso MUITO CURTO E DIRETO informando "
        f"que as postagens continuam pausadas para {motivo_salvo}. "
        f"Avise que retornaremos no dia {data_curta}. "
        f"REGRA ABSOLUTA: Use no máximo 2 a 3 linhas e não ultrapasse 150 caracteres. "
        f"Seja direto, não peça desculpas e evite longas explicações. "
        f"Use emojis e entregue APENAS o texto da mensagem final."
    )
    texto = await _texto_da_pausa(prompt, PAUSA_SEM_A_IA.format(data=data_curta))
    
    msg_enviada = await mandar_ao_canal(lambda: bot.send_message(GRUPO_ID, texto), GRUPO_ID, texto)
    dados_pausa["id_aviso_imediato"] = msg_enviada.message_id
    salvar_pausa_programada(dados_pausa)
    
    logger.info("✅ Aviso diário enviado e salvo na memória com sucesso.")

def _pausar_servicos(spam, rotina):
    """Pausa o SPAM em Grupos e as rotinas do canal principal pedidos, só os que estão ligados; devolve os pausados."""
    pausados = []
    if spam:
        dados_div = ler_alvos_divulgacao()
        if not dados_div.get("pausado", False):
            dados_div["pausado"] = True
            salvar_alvos_divulgacao(dados_div)
            pausados.append("spam")
    if rotina:
        dados_rotina = ler_config_rotina()
        if not dados_rotina.get("pausado", False):
            dados_rotina["pausado"] = True
            salvar_config_rotina(dados_rotina)
            pausados.append("rotina")
    return pausados


def _reativar_servicos(servicos):
    """Religa o SPAM em Grupos e as rotinas do canal principal que a pausa tinha parado."""
    if "spam" in servicos:
        dados_div = ler_alvos_divulgacao()
        dados_div["pausado"] = False
        salvar_alvos_divulgacao(dados_div)
        logger.info("✅ SPAM reativado.")
    if "rotina" in servicos:
        dados_rotina = ler_config_rotina()
        dados_rotina["pausado"] = False
        salvar_config_rotina(dados_rotina)
        logger.info("✅ Mensagens de rotina reativadas.")


# O aviso da pausa e o da volta quando a IA não responde.
PAUSA_SEM_A_IA = "⏸️ Postagens pausadas por uns dias. Voltamos em {data}!"
VOLTA_SEM_A_IA = "▶️ Voltamos! Os vídeos já estão saindo de novo por aqui."
# O motivo do aviso da pausa, sorteado; o aviso das 9h repete o mesmo.
MOTIVOS_DA_PAUSA = [
    "manutenção preventiva nos servidores para garantir estabilidade",
    "curadoria minuciosa e validação de um novo lote gigante de vídeos premium de alta conversão",
    "atualização rigorosa no nosso sistema de proteção contra punições e bloqueios nas redes",
    "reestruturação interna e organização do acervo para entregar materiais ainda melhores"
]


async def ligar_pausa_programada(data_retorno_str, spam, rotina, extras=None):
    """
    Liga a pausa programada do canal principal: pausa o SPAM em Grupos e as rotinas pedidos
    (os que estão ligados), posta no grupo o aviso com o dia da volta e desfaz os vídeos
    agendados de hoje. extras vai junto na pausa guardada (a automática marca a origem).
    Devolve os serviços pausados.
    """
    servicos_pausados = _pausar_servicos(spam, rotina)
    motivo_escolhido = random.choice(MOTIVOS_DA_PAUSA)
    logger.info(f"🎲 Motivo de pausa sorteado: {motivo_escolhido}")
    data_curta = data_retorno_str.split(" ")[0][:5]
    prompt = (
        f"Você é um assistente de afiliados. Crie um aviso imediato MUITO CURTO E DIRETO "
        f"informando que as postagens estão pausadas a partir de agora para {motivo_escolhido}. "
        f"Avise que o retorno será no dia {data_curta}. "
        f"REGRA ABSOLUTA: Use no máximo 2 a 3 linhas e não ultrapasse 150 caracteres. "
        f"Seja direto, não peça desculpas longas e não dê explicações chatas. "
        f"Use emojis e entregue APENAS o texto da mensagem final."
    )
    texto_aviso = await _texto_da_pausa(prompt, PAUSA_SEM_A_IA.format(data=data_curta))
    msg_imediata = await mandar_ao_canal(lambda: bot.send_message(GRUPO_ID, texto_aviso), GRUPO_ID, texto_aviso)
    salvar_pausa_programada({
        "ativa": True,
        "data_retorno": data_retorno_str,
        "servicos_pausados": servicos_pausados,
        "id_aviso_imediato": msg_imediata.message_id,
        "motivo": motivo_escolhido,
        **(extras or {}),
    })
    agendar_fila_postagens()  # com a pausa ativa, só desfaz os agendamentos de hoje
    logger.info(f"🛑 Pausa programada até {data_retorno_str}. Aviso imediato disparado. Serviços: {servicos_pausados}")
    return servicos_pausados


async def encerrar_pausa_programada(quando="hoje"):
    """
    Fim da pausa (na data de retorno, pelo botão ou, na automática, quando a suspensão acaba
    antes): troca o aviso do grupo pela mensagem de volta, que sai na faxina da madrugada,
    reativa o SPAM e a rotina que a pausa parou, empurra as datas da fila e refaz a grade.
    quando ("hoje" ou "agora") entra na mensagem de volta. Devolve os serviços reativados.
    """
    dados_pausa = ler_pausa_programada()
    id_aviso = dados_pausa.pop("id_aviso_imediato", None)
    if id_aviso:
        await apagar_mensagem_automatica(id_aviso, GRUPO_ID)
    prompt_retorno = (
        "Você é um assistente de afiliados. Crie uma mensagem MUITO CURTA E EMPOLGANTE "
        "avisando o grupo que a pausa de manutenção acabou, o canal voltou à ativa e os "
        f"vídeos com ofertas voltarão a ser postados normalmente a partir de {quando}. "
        "REGRA ABSOLUTA: Seja direto (máximo 150 caracteres), use emojis animados e entregue APENAS o texto pronto."
    )
    texto_retorno = await _texto_da_pausa(prompt_retorno, VOLTA_SEM_A_IA)
    msg_retorno = await mandar_ao_canal(lambda: bot.send_message(GRUPO_ID, texto_retorno), GRUPO_ID, texto_retorno, na_faxina=True)
    registrar_lixeira(msg_retorno.message_id, GRUPO_ID)
    logger.info("✅ Mensagem de retorno postada no grupo e enviada para a lixeira.")
    servicos = dados_pausa.get("servicos_pausados", [])
    _reativar_servicos(servicos)
    dados_pausa["ativa"] = False
    dados_pausa["servicos_pausados"] = []
    for chave in CHAVES_DA_PAUSA_AUTOMATICA:
        dados_pausa.pop(chave, None)
    salvar_pausa_programada(dados_pausa)
    retomar_grade_pos_pausa()
    logger.info("✅ Serviços reativados e pausa programada encerrada com sucesso.")
    return servicos


# A pausa que o bot liga sozinho quando a Shopee suspende a conta de Shopee Vídeo (o robô lê
# o fim nas Notificações e o guarda em robo_suspenso_ate): o Pausar Postagens do Canal
# Afiliados, com a volta quando o robô da Shopee Vídeo também volta (o fim e a folga dele) e
# o Pausar Ambos. Ela acompanha a suspensão: tirada antes, o canal volta na hora; com data
# nova, a volta muda; a pausa feita à mão com volta mais tarde continua valendo.
# Decisão do Rafael (P86, P87): DECISOES.md, Pausa programada.
ORIGEM_DA_SUSPENSAO = "suspensão da Shopee Vídeo"
PROCESSO_DA_PAUSA_AUTOMATICA = "pausa automática (suspensão da Shopee Vídeo)"
# O que a pausa automática guarda a mais: a origem, o fim da suspensão que ela segue, a volta
# da pausa feita à mão que ela estendeu e os serviços que ela mesma parou nessa pausa.
CHAVES_DA_PAUSA_AUTOMATICA = ("origem", "suspensao_ate", "retorno_manual", "servicos_da_suspensao")
FORMATO_DA_VOLTA = "%d/%m/%Y %H:%M"
# O Rafael encerrou a pausa à mão (Retomar Postagens ▶️) no meio da suspensão: vale o que ele
# fez, e a pausa automática não volta por essa suspensão, nem com data nova, nem esticando uma
# pausa nova dele. A marca fica numa chave própria (a pausa nova grava a sua por cima) e sai
# quando a suspensão acaba: a próxima pausa sozinha de novo. Escolha do Rafael (P92):
# DECISOES.md, Pausa programada.
CHAVE_RETOMADA_NA_SUSPENSAO = "pausa_retomada_na_suspensao"
RETOMADA_PELO_RAFAEL = "retomada pelo Rafael (não pausa de novo nesta suspensão)"
FIM_DA_RETOMADA = "a suspensão retomada acabou (a próxima pausa de novo)"


def _data_da_volta(texto):
    """A data de retorno guardada ("DD/MM/AAAA HH:MM"), em datetime de Brasília; None se não lê."""
    try:
        return datetime.strptime(texto or "", FORMATO_DA_VOLTA).replace(tzinfo=fuso_horario)
    except ValueError:
        return None


def _o_que_para(servicos):
    """O que a pausa para, em texto: os vídeos e, se vierem, o SPAM e as rotinas."""
    nomes = ["os vídeos"] + [nome for chave, nome in (("spam", "o SPAM em Grupos"), ("rotina", "as Mensagens de Rotina"))
                             if chave in servicos]
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


async def _avisar_pausa_automatica(resultado, texto):
    """Anota a pausa automática no registro e avisa o Rafael no privado."""
    registro_processos.registrar("bot_mestre", PROCESSO_DA_PAUSA_AUTOMATICA, resultado, ok=True)
    try:
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML")
    except Exception as e:
        logger.error(f"❌ [Pausa automática] O aviso no privado não foi: {e}")


def marcar_retomada_na_suspensao(agora=None):
    """
    O Rafael vai encerrar a pausa à mão: com a conta de Shopee Vídeo suspensa agora, guarda
    que ele retomou nesta suspensão, e a pausa automática não volta por ela (P92). Devolve o
    fim da suspensão (datetime), ou None sem suspensão.
    """
    config = robo_shopee_video.ler_config()
    agora = agora or datetime.now(fuso_horario)
    if not robo_shopee_video.suspensa(config, agora):
        return None
    db.salvar_config(CHAVE_RETOMADA_NA_SUSPENSAO, {"em": agora.strftime("%Y-%m-%d %H:%M:%S")})
    registro_processos.registrar("bot_mestre", PROCESSO_DA_PAUSA_AUTOMATICA, RETOMADA_PELO_RAFAEL, ok=True)
    return robo_shopee_video.suspenso_ate(config)


async def acompanhar_suspensao_da_shopee_video():
    """
    De minuto em minuto, com o fim da pausa: a pausa automática do Canal Afiliados segue a
    suspensão da conta de Shopee Vídeo. Liga quando ela aparece, muda a volta quando a data
    muda e acaba (ou devolve a pausa feita à mão) quando ela acaba antes. A volta na data
    marcada fica com o verificar_retorno_pausa_minuto, como na pausa feita à mão. Retomada
    pelo Rafael no meio da suspensão, não mexe em nada até ela acabar (P92).
    """
    config = robo_shopee_video.ler_config()
    ate = robo_shopee_video.suspenso_ate(config)
    pausa = ler_pausa_programada()
    automatica = bool(pausa.get("ativa")) and pausa.get("origem") == ORIGEM_DA_SUSPENSAO
    agora = datetime.now(fuso_horario)
    retomada = (db.ler_config(CHAVE_RETOMADA_NA_SUSPENSAO, {}) or {}).get("em")

    if ate and robo_shopee_video.suspensa(config, agora):
        if retomada:
            return
        volta = ate + robo_shopee_video.FOLGA_DA_SUSPENSAO
        marca = ate.strftime("%Y-%m-%d %H:%M:%S")
        if not pausa.get("ativa"):
            servicos = await ligar_pausa_programada(volta.strftime(FORMATO_DA_VOLTA), spam=True, rotina=True,
                                                    extras={"origem": ORIGEM_DA_SUSPENSAO, "suspensao_ate": marca})
            await _avisar_pausa_automatica("ligada", (
                f"🛑 <b>Canal Afiliados pausado sozinho</b>\n\nA Shopee suspendeu a sua conta de Shopee Vídeo até "
                f"{robo_shopee_video.quando_acaba(ate)}. Preenchi o Pausar Postagens 🛑: param {_o_que_para(servicos)} "
                f"até {volta:%d/%m às %H:%M}, quando o robô da Shopee Vídeo também volta. O aviso já foi para o grupo "
                "e é trocado todo dia às 9h; na volta, tudo volta sozinho. Se a Shopee tirar a suspensão antes, o canal "
                "volta na hora."))
            return
        if automatica:
            if pausa.get("suspensao_ate") == marca:
                return
            manual = _data_da_volta(pausa.get("retorno_manual"))
            nova = max(volta, manual) if manual else volta
            pausa.update(data_retorno=nova.strftime(FORMATO_DA_VOLTA), suspensao_ate=marca)
            salvar_pausa_programada(pausa)
            await verificar_pausa_diaria()  # o aviso do grupo, de novo, com o dia novo
            await _avisar_pausa_automatica("data nova", (
                f"🔁 A suspensão da Shopee Vídeo mudou para {robo_shopee_video.quando_acaba(ate)}: a pausa do Canal "
                f"Afiliados agora vai até {nova:%d/%m às %H:%M}, e o aviso do grupo foi trocado."))
            return
        # Pausa feita à mão que acaba antes da suspensão: vai até o fim dela, com o Pausar Ambos.
        manual = _data_da_volta(pausa.get("data_retorno"))
        if not manual or manual >= volta:
            return
        adicionados = _pausar_servicos(spam=True, rotina=True)
        pausa.update(origem=ORIGEM_DA_SUSPENSAO, suspensao_ate=marca, retorno_manual=pausa["data_retorno"],
                     servicos_da_suspensao=adicionados, data_retorno=volta.strftime(FORMATO_DA_VOLTA),
                     servicos_pausados=list(dict.fromkeys(pausa.get("servicos_pausados", []) + adicionados)))
        salvar_pausa_programada(pausa)
        await verificar_pausa_diaria()
        await _avisar_pausa_automatica("estendida (pausa feita à mão)", (
            f"🛑 A Shopee suspendeu a sua conta de Shopee Vídeo até {robo_shopee_video.quando_acaba(ate)}: a pausa "
            f"que você fez no Canal Afiliados, que acabava em {manual:%d/%m às %H:%M}, agora vai até "
            f"{volta:%d/%m às %H:%M}, e o aviso do grupo foi trocado. Se a suspensão acabar antes, ela volta a "
            f"acabar em {manual:%d/%m às %H:%M}."))
        return

    # Sem suspensão agora: a marca da retomada do Rafael sai (a próxima suspensão pausa de
    # novo), e a automática que ainda tinha volta pela frente acabou antes.
    if retomada:
        db.salvar_config(CHAVE_RETOMADA_NA_SUSPENSAO, {})
        registro_processos.registrar("bot_mestre", PROCESSO_DA_PAUSA_AUTOMATICA, FIM_DA_RETOMADA, ok=True)
    if not automatica:
        return
    volta_marcada = _data_da_volta(pausa.get("data_retorno"))
    if volta_marcada and volta_marcada <= agora:
        return
    manual = _data_da_volta(pausa.get("retorno_manual"))
    if manual and manual > agora:
        da_suspensao = pausa.get("servicos_da_suspensao", [])
        _reativar_servicos(da_suspensao)
        pausa["servicos_pausados"] = [s for s in pausa.get("servicos_pausados", []) if s not in da_suspensao]
        pausa["data_retorno"] = pausa["retorno_manual"]
        for chave in CHAVES_DA_PAUSA_AUTOMATICA:
            pausa.pop(chave, None)
        salvar_pausa_programada(pausa)
        await verificar_pausa_diaria()
        await _avisar_pausa_automatica("devolvida à pausa feita à mão", (
            f"✅ A suspensão da Shopee Vídeo acabou: a pausa que você fez no Canal Afiliados continua até "
            f"{manual:%d/%m às %H:%M}, e o aviso do grupo foi trocado."))
        return
    servicos = await encerrar_pausa_programada("agora")
    await _avisar_pausa_automatica("encerrada (a suspensão acabou antes)", (
        f"✅ A suspensão da Shopee Vídeo acabou antes do prazo: o Canal Afiliados voltou agora, com a mensagem de "
        f"volta no grupo, e voltaram {_o_que_para(servicos)}."))


async def verificar_retorno_pausa_minuto():
    """
    De minuto em minuto: primeiro a pausa automática segue a suspensão da Shopee Vídeo;
    chegou a data de retorno, apaga o aviso, posta a volta no grupo, reativa o SPAM e a
    rotina pausados, empurra as datas da fila e reagenda.
    """
    try:
        await acompanhar_suspensao_da_shopee_video()
    except Exception as e:
        logger.error(f"❌ [Pausa automática] A conferência da suspensão da Shopee Vídeo falhou: {e}")
    dados_pausa = ler_pausa_programada()
    if not dados_pausa.get("ativa"):
        return
        
    from datetime import datetime
    hoje = datetime.now(fuso_horario)
    data_retorno_str = dados_pausa.get("data_retorno")
    
    if not data_retorno_str:
        return
        
    try:
        data_retorno = datetime.strptime(data_retorno_str, "%d/%m/%Y %H:%M").replace(tzinfo=fuso_horario)
    except ValueError:
        try:
            data_retorno = datetime.strptime(data_retorno_str, "%d/%m/%Y").date()
            hoje = hoje.date()
        except ValueError:
            return
    
    if hoje >= data_retorno:
        logger.info("⏰ Data e hora de retorno atingidas! Reativando serviços pausados...")
        await encerrar_pausa_programada("hoje")

FRASE_SEM_A_IA = "🚀 Novos materiais disponíveis! Bora postar e converter!"


async def gerar_mensagem_gemini(prompt):
    """Texto da IA para as mensagens do grupo, sem a marcação dela (sem_marcacao); se a IA falhar, uma frase padrão."""
    return textos_dos_canais.sem_marcacao(await gerar_texto_gemini(prompt)) or FRASE_SEM_A_IA


async def _texto_da_pausa(prompt, reserva):
    """O texto da IA para o aviso da pausa e o da volta; sem ela, a reserva: a frase padrão diria que há material novo no meio da pausa."""
    texto = await gerar_mensagem_gemini(prompt)
    return reserva if texto == FRASE_SEM_A_IA else texto


# O convite de uma rotina (outro canal, o grupo): o link vai na mensagem de baixo, e quem fala é o bot. Sem esta
# regra, a IA escrevia "pede o link nos comentários" e "economizei demais" (visto no Grupo Público em 22/12/2026).
# Decisão do Claude pela P449 1: DECISOES.md, Grupo Público e Achadinhos.
ROTINAS_COM_O_LINK_EMBAIXO = ("link_grupo", "promo_")
# As regras dos textos (sem promessa, sem mandar procurar o link noutro lugar): textos_dos_canais.
CONVITE_SEM_A_IA = "Dá uma olhada aqui 👇"
# O que vai no lugar do texto das rotinas sem link embaixo, quando a IA insiste na promessa.
TEXTOS_SEM_PROMESSA = {
    "bom_dia": "☀️ Bom dia! Bora organizar os posts de hoje?",
    "boa_noite": "🌙 Boa noite! Que tal já deixar separados os links de amanhã?",
    "incentivo": "💪 Constância é postar hoje, amanhã e depois. Bora?",
}


async def _texto_conferido(prompt, errado, reserva):
    """O texto da IA sem o que errado(texto) acha, ou a reserva (textos_dos_canais.conferido), também quando a IA não responde."""
    async def so_da_ia(pedido):
        texto = await gerar_mensagem_gemini(pedido)
        return "" if texto == FRASE_SEM_A_IA else texto
    return await textos_dos_canais.conferido(so_da_ia, prompt, errado, reserva)


async def texto_do_convite(prompt, reserva=CONVITE_SEM_A_IA, de_outro_canal=False):
    """
    O texto da IA para uma rotina cujo link vai na mensagem de baixo: sem mandar procurar o link noutro lugar e sem
    promessa. de_outro_canal: a notícia de um canal dele posta noutro, que também não diz "aqui".
    """
    if not de_outro_canal:
        return await _texto_conferido(prompt + REGRA_DO_CONVITE, textos_dos_canais.erra, reserva)

    def erra(texto):
        return textos_dos_canais.erra(texto) or textos_dos_canais.COMO_SE_FOSSE_AQUI.search(texto)
    return await _texto_conferido(prompt + REGRA_DO_CONVITE + textos_dos_canais.REGRA_DE_OUTRO_LUGAR, erra, reserva)


# --- Lixeira: mensagens apagadas na faxina da madrugada ---
def registrar_lixeira(msg_id, chat_id=GRUPO_ID):
    """Guarda a mensagem para ser apagada na faxina da madrugada."""
    try:
        chegou_ao_canal.por_na_faxina(chat_id, msg_id, time.time())
        logger.info(f"💾 ID {msg_id} (Chat: {chat_id}) salvo na lixeira persistente (SQLite) para exclusão na madrugada.")
    except Exception as e:
        logger.error(f"❌ Erro ao registrar lixeira no banco: {e}")


# ==========================================
# Faxina de arquivos órfãos
# temp/ é área de passagem, mas downloads interrompidos ficam para trás. Nunca apagar
# só por idade: sempre cruzar com as filas, senão vídeos agendados (do Espião, por
# exemplo) somem. A fila do canal principal não entra na proteção: sem o arquivo,
# o vídeo sai pelo file_id guardado na criação.
# ==========================================
HORAS_PROTEGIDAS_TEMP = 24        # arquivos recentes podem estar sendo processados
DIAS_RETENCAO_ARCHIVE = 30        # vídeos dos Autorais já publicados
# Os logs do sistema (journal) guardam só os últimos dias: o checkup e o diagnóstico
# leem as últimas 24 h, e sem isso eles cresciam até o limite do Ubuntu (uns 4 GB).
# Escolha do Rafael (P42): DECISOES.md, Monitor, deploy e servidor.
DIAS_DO_JOURNAL = 7

def _caminhos_protegidos():
    """Todo arquivo referenciado por alguma fila pendente. Estes são intocáveis."""
    protegidos = set()

    # Fila do Espião
    try:
        for item in ler_fila_clonagem().get("fila", []):
            if not item.get("processado") and item.get("caminho_video"):
                protegidos.add(os.path.abspath(item["caminho_video"]))
    except Exception:
        pass

    # Fila do Espelhador (no banco; até o motor_userbot passá-la, no arquivo).
    try:
        for item in fila_espelhador.ler().get("fila", []):
            if isinstance(item, dict) and not item.get("processado"):
                for chave in ("caminho_video", "caminho", "caminho_arquivo"):
                    if item.get(chave):
                        protegidos.add(os.path.abspath(item[chave]))
    except Exception:
        pass

    # Fila dos parceiros
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT caminho_video FROM fila_parceiros WHERE processado = 0")
            for (c,) in cursor.fetchall():
                if c: protegidos.add(os.path.abspath(c))
    except Exception:
        pass

    # Grupo Público: o arquivo que o Correio já baixou e o bot ainda não publicou.
    # Sem isto a faxina o apagaria se o item passasse das 24 h protegidas.
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT caminho_arquivo FROM fila_publico WHERE processado = 0")
            for (c,) in cursor.fetchall():
                if c: protegidos.add(os.path.abspath(c))
    except Exception:
        pass


    return protegidos

def diagnostico_temp():
    """
    Divide o peso de temp/ entre o que está preso a alguma fila e o que é lixo.

    Sem a separação, o alerta não diz nada: 3 GB de fila pendente é o sistema
    funcionando, 3 GB de órfão é a faxina falhando.

    Devolve (bytes presos em fila, bytes órfãos, nº de órfãos já fora do prazo).
    """
    try:
        protegidos = _caminhos_protegidos()
        limite = time.time() - (HORAS_PROTEGIDAS_TEMP * 3600)
        bytes_presos = bytes_orfaos = vencidos = 0

        for raiz, _dirs, arquivos in os.walk("temp"):
            for nome in arquivos:
                caminho = os.path.join(raiz, nome)
                try:
                    tamanho = os.path.getsize(caminho)
                    if os.path.abspath(caminho) in protegidos:
                        bytes_presos += tamanho
                    else:
                        bytes_orfaos += tamanho
                        if os.path.getmtime(caminho) <= limite:
                            vencidos += 1
                except Exception:
                    pass

        return bytes_presos, bytes_orfaos, vencidos
    except Exception as e:
        logger.error(f"❌ [Faxina] Falha ao diagnosticar temp/: {e}")
        return 0, 0, 0

@registro_processos.anotar("bot_mestre", "faxina do disco")
async def faxina_disco_periodica():
    """
    Faxina de disco com agenda própria, a cada 6 horas, separada da lixeira das 3h:
    uma falha no SQLite ou nos achadinhos não pode pular a limpeza do disco. Roda
    numa thread porque percorre o sistema de arquivos e não pode prender o event loop.
    Também apara os logs do sistema (aparar_journal).
    """
    await asyncio.to_thread(limpar_arquivos_orfaos)
    await asyncio.to_thread(aparar_journal)

def aparar_journal():
    """Tira do journal o que passou de DIAS_DO_JOURNAL dias. True se o journalctl aceitou."""
    try:
        r = subprocess.run(["sudo", "-n", "journalctl", f"--vacuum-time={DIAS_DO_JOURNAL}d"],
                           capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        logger.warning(f"⚠️ [Faxina] O journal não foi aparado: {type(e).__name__}")
        return False
    if r.returncode != 0:
        logger.warning(f"⚠️ [Faxina] O journal não foi aparado (código {r.returncode}).")
    return r.returncode == 0

def limpar_arquivos_orfaos():
    """Apaga o que não está em fila nenhuma e já passou do prazo de proteção."""
    try:
        protegidos = _caminhos_protegidos()
        limite = time.time() - (HORAS_PROTEGIDAS_TEMP * 3600)
        removidos, bytes_liberados = 0, 0

        for raiz, _dirs, arquivos in os.walk("temp"):
            for nome in arquivos:
                caminho = os.path.join(raiz, nome)
                try:
                    if os.path.abspath(caminho) in protegidos:
                        continue
                    if os.path.getmtime(caminho) > limite:
                        continue
                    tamanho = os.path.getsize(caminho)
                    os.remove(caminho)
                    removidos += 1
                    bytes_liberados += tamanho
                except Exception:
                    pass

        # archive/: vídeos dos Autorais, apagados por idade depois de DIAS_RETENCAO_ARCHIVE dias.
        limite_archive = time.time() - (DIAS_RETENCAO_ARCHIVE * 86400)
        for raiz, _dirs, arquivos in os.walk("archive"):
            for nome in arquivos:
                caminho = os.path.join(raiz, nome)
                try:
                    if os.path.abspath(caminho) in protegidos:
                        continue
                    if os.path.getmtime(caminho) > limite_archive:
                        continue
                    tamanho = os.path.getsize(caminho)
                    os.remove(caminho)
                    removidos += 1
                    bytes_liberados += tamanho
                except Exception:
                    pass

        # As cópias dos vídeos do robô da Shopee Vídeo que saíram da fila do canal sem ir ao
        # ar (a postada a fila apaga na hora).
        try:
            quantos, tamanho = pedidos_do_canal.faxina()
            removidos += quantos
            bytes_liberados += tamanho
        except Exception as e:
            logger.warning(f"⚠️ [Faxina] As cópias do Canal Afiliados não foram limpas: {type(e).__name__}")

        if removidos:
            logger.info(f"🧹 [Faxina] {removidos} arquivo(s) órfão(s) removido(s) — "
                        f"{bytes_liberados / (1024**2):.0f} MB liberados. "
                        f"{len(protegidos)} arquivo(s) preservado(s) por estarem em fila.")
        else:
            logger.info(f"🧹 [Faxina] Nada a remover. {len(protegidos)} arquivo(s) em fila protegidos.")
        return removidos, bytes_liberados
    except Exception as e:
        logger.error(f"❌ [Faxina] Falha ao limpar órfãos: {e}")
        return 0, 0

def relatorio_disco():
    """Resumo do espaço ocupado pelas pastas do projeto."""
    linhas = []
    for pasta in ("temp", "archive", "parceiros"):
        total, qtd = 0, 0
        for raiz, _dirs, arquivos in os.walk(pasta):
            for nome in arquivos:
                try:
                    total += os.path.getsize(os.path.join(raiz, nome))
                    qtd += 1
                except Exception:
                    pass
        linhas.append(f"{pasta}/: {qtd} arq · {total / (1024**2):.0f} MB")
    return "  |  ".join(linhas)

PROCESSO_DOS_QUE_FICARAM = "faxina dos textos: ficaram para a próxima noite"


@registro_processos.anotar("bot_mestre", "faxina da lixeira")
async def varredor_de_lixeira():
    """
    Às 3h: apaga as mensagens da lixeira, poda os achadinhos e o cache da IA e limpa
    os arquivos órfãos.
    """
    logger.info("🧹 Iniciando varredura diária da lixeira persistente (03h00)...")
    try:
        with db.conexao() as conexao:
            mensagens = conexao.execute("SELECT id, msg_id, chat_id FROM lixeira_mensagens").fetchall()
        fora = [id_banco for id_banco, msg_id, chat_id in mensagens if await apagar_mensagem_automatica(msg_id, chat_id)]
        with db.conexao() as conexao:
            conexao.executemany("DELETE FROM lixeira_mensagens WHERE id = ?", [(id_banco,) for id_banco in fora])
        ficaram = len(mensagens) - len(fora)
        if ficaram:
            # A que a rede ou o Telegram não deixaram apagar volta na noite seguinte; passadas 48 h, só a conta principal a tira
            # (chegou_ao_canal.apagar_as_antigas).
            registro_processos.registrar("bot_mestre", PROCESSO_DOS_QUE_FICARAM, f"{ficaram} de {len(mensagens)}", ok=None)
        logger.info(f"✅ Lixeira persistente (SQLite): {len(fora)} mensagem(ns) apagada(s), {ficaram} para a próxima noite.")

        # Aproveita para podar a memória antiga dos achadinhos.
        limpar_achadinhos_antigos()

        # Também roda a cada 6 h em faxina_disco_periodica.
        limpar_arquivos_orfaos()

        # Cache de análises da IA: 30 dias já passou de qualquer publicação.
        try:
            from utils import limpar_cache_ia_antigo, estatisticas_cache_ia
            limpar_cache_ia_antigo(30)
            _tot, _eco = estatisticas_cache_ia()
            logger.info(f"🧠 [Cache IA] {_tot} análise(s) guardada(s) · {_eco} chamada(s) economizada(s).")
        except Exception:
            pass
        logger.info(f"💾 [Disco] {relatorio_disco()}")
    except Exception as e:
        logger.error(f"❌ Erro na varredura da lixeira: {e}")

def agendar_faxina_atrasada():
    """Na subida depois das 3h, o dia ainda sem a faxina (um deploy reiniciou o bot bem nessa hora) = uma daqui a 5 min."""
    agora = datetime.now(fuso_horario)
    if agora.hour < 3 or registro_processos.sequencia("bot_mestre", "faxina da lixeira", agora.strftime("%Y-%m-%d 00:00:00")):
        return
    scheduler.add_job(varredor_de_lixeira, 'date', run_date=agora + timedelta(minutes=5), id='lixeira_atrasada', replace_existing=True)


async def apagar_mensagem_automatica(msg_id, chat_id=GRUPO_ID):
    """
    Apaga a mensagem e devolve se ela está fora do chat, também quando já não existia. False quando a rede ou o Telegram não deixaram:
    engolido, esse erro deixava o texto no canal para sempre.
    """
    try:
        await com_espera_do_telegram(lambda: bot.delete_message(chat_id=chat_id, message_id=msg_id))
        logger.info(f"🧹 Faxina concluída: Mensagem {msg_id} apagada do chat {chat_id}.")
        return True
    except TelegramBadRequest as erro:
        if "not found" in str(erro).lower():
            logger.info(f"⚠️ Faxina: A mensagem {msg_id} já havia sido apagada manualmente.")
            return True
        logger.warning(f"⚠️ Faxina: o Telegram não deixou apagar a mensagem {msg_id}: {type(erro).__name__}")
    except Exception as erro:
        logger.warning(f"⚠️ Faxina: a mensagem {msg_id} não saiu: {type(erro).__name__}")
    return False

# ==========================================
# Histórico de métricas (prova social)
# Um retrato diário de cada canal no SQLite, que sobrevive a restart e deploy.
# ==========================================
def salvar_metrica(dia, chave, valor):
    """Grava (ou troca) o valor da métrica no dia."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("INSERT OR REPLACE INTO historico_metricas (data, chave, valor) VALUES (?, ?, ?)", (dia, chave, int(valor)))
    except Exception as e:
        logger.error(f"❌ [Métricas] Erro ao salvar {chave}: {e}")

def ler_metrica(chave, dias_atras=0):
    """Valor da métrica em um dia específico. None se não houver registro."""
    try:
        dia = (datetime.now(fuso_horario) - timedelta(days=dias_atras)).strftime("%Y-%m-%d")
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT valor FROM historico_metricas WHERE data = ? AND chave = ?", (dia, chave))
            r = cursor.fetchone()
        return r[0] if r else None
    except Exception:
        return None

def crescimento_metrica(chave, dias):
    """Diferença entre hoje e X dias atrás."""
    atual, antigo = ler_metrica(chave, 0), ler_metrica(chave, dias)
    if atual is None or antigo is None:
        return None
    return atual - antigo

def soma_metrica_periodo(chave, dias):
    """Soma dos valores diários no período (para volume, não para saldo)."""
    try:
        ini = (datetime.now(fuso_horario) - timedelta(days=dias)).strftime("%Y-%m-%d")
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT SUM(valor) FROM historico_metricas WHERE chave = ? AND data > ?", (chave, ini))
            r = cursor.fetchone()
        return r[0] if r and r[0] else None
    except Exception:
        return None

def recorde_metrica(chave):
    """Maior valor já registrado para aquela métrica."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT MAX(valor) FROM historico_metricas WHERE chave = ?", (chave,))
            r = cursor.fetchone()
        return r[0] if r and r[0] else None
    except Exception:
        return None

def marco_cruzado(atual, anterior):
    """Devolve o marco redondo atingido hoje, ou None. Denso no começo, aberto depois."""
    if atual is None or anterior is None or atual <= anterior:
        return None
    marcos = [10, 25, 50, 75, 100]
    marcos += list(range(150, 501, 50))
    marcos += list(range(600, 2001, 100))
    marcos += list(range(2500, 100001, 500))
    cruzados = [m for m in marcos if anterior < m <= atual]
    return max(cruzados) if cruzados else None

# A foto do dia sai às 23:50 (main). A do dia que ficou sem ela, porque o bot estava fora do ar nessa hora (o
# deploy de 21/11 reiniciou o bot às 23:49), sai na subida seguinte (tirar_a_foto_que_faltou).
HORA_DAS_METRICAS = (23, 50)


def ultima_metrica_antes(chave, dia):
    """O último valor da métrica antes do dia (AAAA-MM-DD), mesmo com um dia sem a foto no meio; None sem nenhum."""
    try:
        with db.conexao() as conexao:
            r = conexao.execute("SELECT valor FROM historico_metricas WHERE chave = ? AND data < ? "
                                "ORDER BY data DESC LIMIT 1", (chave, dia)).fetchone()
        return r[0] if r else None
    except Exception:
        return None


def dia_sem_a_foto(agora=None):
    """
    O dia (AAAA-MM-DD) que devia ter a foto das métricas e não tem: hoje, depois da HORA_DAS_METRICAS, ou ontem,
    antes dela. None quando ele tem a foto.
    """
    agora = agora or datetime.now(fuso_horario)
    hora = agora.replace(hour=HORA_DAS_METRICAS[0], minute=HORA_DAS_METRICAS[1], second=0, microsecond=0)
    dia = (agora if agora >= hora else agora - timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        with db.conexao() as conexao:
            tem = conexao.execute("SELECT 1 FROM historico_metricas WHERE data = ? LIMIT 1", (dia,)).fetchone()
    except Exception:
        return None
    return None if tem else dia


async def tirar_a_foto_que_faltou():
    """Na subida do bot: o dia que ficou sem a foto das métricas a ganha agora, com a data dele."""
    dia = dia_sem_a_foto()
    if dia:
        logger.info(f"📊 [Métricas] O dia {dia} ficou sem a foto (o bot estava fora do ar às 23:50): tiro agora.")
        await coletar_metricas_diarias(dia)


@registro_processos.anotar("bot_mestre", "métricas do dia")
async def coletar_metricas_diarias(dia=None):
    """Roda às 23:50 e fotografa o dia de cada canal (dia: o AAAA-MM-DD da foto que faltou; sem ele, hoje)."""
    try:
        agora = datetime.now(fuso_horario)
        hoje_str = dia or agora.strftime("%Y-%m-%d")

        config_sub = ler_submissao_config()
        grupo_publico = config_sub.get("grupo_id")

        canais = {
            "principal": GRUPO_ID,
            "viral": GRUPO_VIRAL_ID,
            "publico": grupo_publico
        }

        # Membros / inscritos
        for nome, chat_id in canais.items():
            if not chat_id:
                continue
            try:
                total = await bot.get_chat_member_count(chat_id)
                salvar_metrica(hoje_str, f"membros_{nome}", total)
            except Exception as e:
                logger.warning(f"⚠️ [Métricas] Não consegui contar membros de {nome}: {e}")

        # Vídeos publicados hoje
        posts = {"principal": 0, "viral": 0, "publico": 0}
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()

                cursor.execute("SELECT COUNT(*) FROM fila_postagens WHERE status = 'CONCLUIDO' AND data_postagem = ?", (hoje_str,))
                posts["principal"] = cursor.fetchone()[0] or 0

                try:
                    cursor.execute("SELECT COUNT(*) FROM fila_publico WHERE processado = 1 AND data_postagem LIKE ?", (f"{hoje_str}%",))
                    posts["publico"] = cursor.fetchone()[0] or 0
                except Exception:
                    pass

        except Exception as e:
            logger.warning(f"⚠️ [Métricas] Erro ao contar vídeos: {e}")

        try:
            fila_esp = ler_fila_clonagem().get("fila", [])
            posts["viral"] = len([i for i in fila_esp if i.get("processado") and str(i.get("data_postagem")) == hoje_str])
        except Exception:
            pass

        # Grava o dia e atualiza o acervo acumulado
        for nome, qtd in posts.items():
            salvar_metrica(hoje_str, f"posts_dia_{nome}", qtd)
            # O total do último dia com a foto: um dia sem ela no meio não zera o acervo.
            acumulado_ontem = ultima_metrica_antes(f"posts_total_{nome}", hoje_str) or 0
            salvar_metrica(hoje_str, f"posts_total_{nome}", acumulado_ontem + qtd)

        # Downloader: total acumulado e quantos afiliados já usaram. A tabela
        # downloads_totais nunca é zerada, então o total já é o número desde sempre; o
        # retrato diário habilita os fatos de marco e de crescimento.
        dl_total = dl_usuarios = 0
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("SELECT COALESCE(SUM(total), 0), COUNT(*) FROM downloads_totais")
                dl_total, dl_usuarios = cursor.fetchone()
            salvar_metrica(hoje_str, "downloads_total", dl_total or 0)
            salvar_metrica(hoje_str, "downloads_usuarios", dl_usuarios or 0)
        except Exception:
            # A tabela só existe depois do primeiro download.
            pass

        logger.info(f"📊 [Métricas] Retrato do dia salvo: "
                    f"Principal {posts['principal']} vídeos | Viral {posts['viral']} | Público {posts['publico']} "
                    f"| Downloads {dl_total} ({dl_usuarios} afiliados)")
    except Exception as e:
        logger.error(f"❌ [Métricas] Falha na coleta diária: {e}")

# Modo prova: quais rotinas divulgam qual canal, e como nomeá-lo.
MAPA_PROVA_ROTINAS = {
    "promo_publico": "publico",
    "promo_publico_viral": "publico",
    "promo_principal": "principal",
    "promo_principal_publico": "principal",
    "promo_viral": "viral",
    "promo_viral_publico": "viral",
}
NOMES_CANAIS_PROVA = {
    "publico": "Grupo Público de Afiliados",
    "principal": "canal Vídeos Prontos para Afiliados",
    "viral": "canal Vídeos Virais para Afiliados",
}
CHANCE_MODO_PROVA = 0.40  # 40% prova / 60% pedir
NOTICIA_DO_BAIXADOR = ("o robô do grupo voltou a baixar os vídeos da Shopee Vídeo, sem marca d'água: é só colar o link no "
                       "tópico do Baixador")

# Pisos do downloader. Abaixo disso o número não impressiona e a escada segue
# para os fatos de canal. Suba conforme o bot for crescendo.
PISO_DOWNLOADS_TOTAL = 100
PISO_DOWNLOADS_USUARIOS = 15
PISO_DOWNLOADS_SEMANA = 20


def _fato_downloader():
    """
    Fatos de USO do baixador de vídeos; None se ainda não há número digno.
    Prova de uso vale mais que métrica de vaidade (membro entra e some, download é
    alguém apertando o botão), por isso vem no topo da escada do Público.
    """
    total = ler_metrica("downloads_total", 0)
    if total is None:
        return None
    usuarios = ler_metrica("downloads_usuarios", 0) or 0

    # 1. Marco redondo cruzado hoje. O piso é essencial: a lista de marcos foi feita
    #    para MEMBROS e começa em 10, e "passou de 10 vídeos" seria confessar que
    #    ninguém usa.
    marco = marco_cruzado(total, ler_metrica("downloads_total", 1))
    if marco and marco >= PISO_DOWNLOADS_TOTAL:
        return f"o baixador de vídeos do grupo acabou de passar de {marco} vídeos entregues"

    # 2. Total acumulado com quantas pessoas usaram. Vem antes do volume semanal
    #    de propósito: o total sobe todo dia, então o número nunca empaca; o
    #    semanal, com crescimento estável, repetiria o mesmo valor por semanas.
    if total >= PISO_DOWNLOADS_TOTAL and usuarios >= PISO_DOWNLOADS_USUARIOS:
        return f"{total} vídeos já baixados no grupo por {usuarios} afiliados"

    # 3. Só o total, quando ainda há poucos usuários distintos
    if total >= PISO_DOWNLOADS_TOTAL:
        return f"{total} vídeos já baixados pelo robô do grupo"

    # 4. Volume da semana: socorre a fase inicial, antes do total cruzar o piso
    semana = crescimento_metrica("downloads_total", 7)
    if semana and semana >= PISO_DOWNLOADS_SEMANA:
        return f"{semana} vídeos baixados no grupo nos últimos 7 dias"

    return None


def gerar_fato_prova(canal):
    """
    Desce a escada de fatos e devolve o mais forte que houver.
    None significa 'nenhum número digno' — a rotina volta ao modo PEDIR.
    """
    try:
        # 0. Downloader: só no Grupo Público, e mais forte que qualquer métrica de canal.
        if canal == "publico":
            fato_dl = _fato_downloader()
            if fato_dl:
                return fato_dl

        chave_membros = f"membros_{canal}"
        chave_posts_dia = f"posts_dia_{canal}"
        chave_posts_total = f"posts_total_{canal}"
        total_membros = ler_metrica(chave_membros, 0)

        # 1. Marco redondo atingido hoje
        marco = marco_cruzado(total_membros, ler_metrica(chave_membros, 1))
        if marco:
            return f"o canal acabou de ultrapassar {marco} membros"

        # 2. Recorde de vídeos num único dia
        hoje_posts = ler_metrica(chave_posts_dia, 0)
        recorde = recorde_metrica(chave_posts_dia)
        if hoje_posts and recorde and hoje_posts >= recorde and hoje_posts >= 5:
            return f"recorde batido: {hoje_posts} vídeos publicados num único dia"

        # 3. Crescimento mensal
        x = crescimento_metrica(chave_membros, 30)
        if x and x >= 10:
            return f"{x} novos membros no último mês, somando {total_membros} no total"

        # 4. Crescimento semanal
        x = crescimento_metrica(chave_membros, 7)
        if x and x >= 5:
            return f"{x} novos membros nos últimos 7 dias, somando {total_membros} no total"

        # 5. Crescimento diário
        x = crescimento_metrica(chave_membros, 1)
        if x and x >= 3:
            return f"{x} novos membros só nas últimas 24 horas, somando {total_membros} no total"

        # 6. Volume da semana
        x = soma_metrica_periodo(chave_posts_dia, 7)
        if x and x >= 15:
            return f"{x} vídeos publicados nos últimos 7 dias"

        # 7. Acervo acumulado. No Viral, a faxina tira os vídeos velhos: vale o que está
        #    no canal de fato, e não tudo o que já foi postado.
        x = ler_metrica(chave_posts_total, 0)
        if canal == "viral" and faxina_viral.videos_no_canal() is not None:
            x = faxina_viral.videos_no_canal()
        if x and x >= 30:
            return f"{x} vídeos já disponíveis no acervo"

        return None
    except Exception as e:
        logger.error(f"❌ [Modo Prova] Erro ao gerar fato: {e}")
        return None

# Intercalação: os vídeos são a espinha dorsal dos canais; os textos de rotina entram no meio.
def registrar_ultimo_post(chat_destino, tipo_conteudo):
    """Guarda se a última publicação daquele canal foi 'video' ou 'texto'."""
    try:
        dados = db.ler_config("ultimo_post_canais", {})
        dados[str(chat_destino)] = {
            "tipo": tipo_conteudo,
            "hora": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
        }
        db.salvar_config("ultimo_post_canais", dados)
    except Exception as e:
        logger.error(f"❌ Erro ao registrar último post: {e}")

def obter_ultimo_post(chat_destino):
    """'video' ou 'texto': a última publicação registrada no canal."""
    try:
        dados = db.ler_config("ultimo_post_canais", {})
        return dados.get(str(chat_destino), {}).get("tipo")
    except Exception:
        return None

def contar_videos_pendentes(chat_destino):
    """Vídeos que ainda saem hoje naquele canal, para a intercalação. 0 libera textos seguidos."""
    try:
        alvo = str(chat_destino)

        # Canal principal (fila_postagens)
        if alvo == str(GRUPO_ID):
            # Na pausa programada os vídeos não saem: não há o que intercalar, e contar
            # os pendentes adiaria cada texto de rotina até o fim da pausa.
            if ler_pausa_programada().get("ativa"):
                return 0
            hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("SELECT COUNT(*) FROM fila_postagens WHERE status = 'PENDENTE' AND (data_alvo <= ? OR data_alvo = '2000-01-01')", (hoje,))
                total = cursor.fetchone()[0]
            return total

        # Canal Viral (fila de clonagem do Espião)
        dados_espiao = ler_alvos_espiao()
        if alvo == str(dados_espiao.get("canal_destino")):
            # Só os clones com horário até hoje, como no Público: os de amanhã (D+1)
            # adiavam os textos da noite até o primeiro vídeo do dia seguinte. Clone
            # sem horário ainda não foi distribuído (o motor faz isso a cada minuto).
            hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
            fila = ler_fila_clonagem().get("fila", [])
            return len([
                i for i in fila
                if i.get("processado") not in [True, 1, "true", "True"]
                and i.get("horario_disparo") and i["horario_disparo"][:10] <= hoje
            ])

        # Grupo Público (fila_publico)
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            # Só conta vídeo que pode sair hoje, como no principal: com a fila inteira, um
            # vídeo agendado para daqui a semanas adiava os textos sem nunca sair.
            hoje_pub = datetime.now(fuso_horario).strftime("%Y-%m-%d")
            cursor.execute(
                "SELECT COUNT(*) FROM fila_publico WHERE processado = 0 AND data_alvo <= ?",
                (hoje_pub,)
            )
            total = cursor.fetchone()[0]
        return total
    except Exception as e:
        logger.warning(f"⚠️ Não foi possível contar vídeos pendentes: {e}")
        return 0

# Cada turno de data dupla tem a sua faixa de horas. As faixas não são adjacentes
# de propósito: o menor intervalo possível entre dois turnos é de 2h01, acima do
# piso abaixo (com faixas coladas, um par podia sair com minutos de diferença).
FAIXAS_TURNO_CAMPANHA = {"manha": (8, 11), "tarde": (14, 16), "noite": (19, 21)}

# Piso entre dois avisos da MESMA campanha, conferido na hora de disparar: mesmo
# que o agendamento se atrapalhe (reinício, "Atualizar Rotinas" no meio do dia),
# o segundo aviso morre aqui. Fica logo abaixo dos 121 min garantidos pelas faixas:
# um agendamento legítimo nunca é barrado.
MINUTOS_MINIMOS_CAMPANHA = 110

def horario_dentro_do_turno(agora, turno, horario_sugerido=None):
    """
    Horário válido DENTRO da faixa do turno (manhã, tarde, noite), ou None se o turno
    já passou hoje. Usa horario_sugerido quando ele cai na faixa e no futuro.
    """
    faixa = FAIXAS_TURNO_CAMPANHA.get(turno)
    if not faixa:
        return None
    faixa_ini, faixa_fim = faixa

    limite_turno = agora.replace(hour=faixa_fim, minute=59, second=0, microsecond=0)
    if agora > limite_turno:
        return None  # o turno terminou: fica para amanhã, não vira apêndice de outro

    if horario_sugerido and faixa_ini <= horario_sugerido.hour <= faixa_fim and horario_sugerido > agora:
        return horario_sugerido

    escolhido = agora.replace(hour=random.randint(faixa_ini, faixa_fim),
                              minute=random.randint(0, 59), second=0, microsecond=0)
    if escolhido > agora:
        return escolhido

    # Turno em curso: entra daqui a pouco, mas sem passar do fim da própria faixa.
    from datetime import timedelta as _td
    candidato = agora + _td(minutes=random.randint(3, 10))
    return candidato if candidato <= limite_turno else None

def assunto_anterior_no_canal(dados_rotina, canal, hoje_str):
    """O tipo da última rotina que saiu hoje no canal, pelo histórico do dia; None sem nenhuma."""
    historico = dados_rotina.get("historico_diario", {})
    if historico.get("data") != hoje_str:
        return None
    ultimo, hora_ultima = None, ""
    for tipo, horas in historico.get("contagem", {}).items():
        if not isinstance(horas, list) or not horas or not rotinas.conhecida(tipo):
            continue
        if rotinas.canal_da_rotina(tipo) == canal and horas[-1] >= hora_ultima:
            ultimo, hora_ultima = tipo, horas[-1]
    return ultimo


# Duas rotinas do mesmo canal nunca saem a menos disto uma da outra. A intercalação com os
# vídeos só segura quando ainda há vídeo do dia; no fim do dia saíram duas a 9 min (26/10,
# Viral). As rotinas saem espaçadas: DECISOES.md, Trabalho com o Claude.
MINUTOS_ENTRE_ROTINAS = 10


def minutos_desde_a_ultima_no_canal(dados_rotina, canal, agora):
    """Minutos desde a última rotina que saiu hoje no canal, pelo histórico do dia; None sem nenhuma."""
    historico = dados_rotina.get("historico_diario", {})
    if historico.get("data") != agora.strftime("%Y-%m-%d"):
        return None
    ultima = ""
    for tipo, horas in historico.get("contagem", {}).items():
        if isinstance(horas, list) and horas and rotinas.conhecida(tipo) and rotinas.canal_da_rotina(tipo) == canal:
            ultima = max(ultima, horas[-1])
    if not ultima:
        return None
    hora, minuto = (int(parte) for parte in ultima.split(":"))
    return (agora.hour * 60 + agora.minute) - (hora * 60 + minuto)


# A intercalação segura a rotina, depois de um texto, à espera de um vídeo. No Canal
# Afiliados, com 1 ou 2 vídeos por dia, ela esperaria o dia todo e se perderia depois do Boa
# Noite: espera no máximo isto (min) e nunca passa do fim da janela dela no painel; no canal
# principal, também sai até MINUTOS_ANTES_DO_BOA_NOITE antes do Boa Noite, com folga para o
# espaçamento. Decisão do Rafael (P84): DECISOES.md, Trabalho com o Claude.
ESPERA_MAXIMA_PELO_VIDEO = 60
MINUTOS_ANTES_DO_BOA_NOITE = 30
# Desde quando cada rotina espera um vídeo ({"data", "desde": {tipo: "AAAA-MM-DD HH:MM:SS"}}),
# no banco: o reinício do bot (um deploy) apaga os jobs da memória, e a espera não começa de novo.
CHAVE_ESPERA_PELO_VIDEO = "rotinas_esperando_video"


def janela_de_hoje(config, agora):
    """O começo e o fim de hoje da janela de uma rotina no painel ({"inicio": h, "fim": h})."""
    inicio = agora.replace(hour=int(config.get("inicio", 0)), minute=0, second=0, microsecond=0)
    fim = int(config.get("fim", 24))
    if fim >= 24:
        return inicio, agora.replace(hour=23, minute=59, second=59, microsecond=0)
    return inicio, agora.replace(hour=fim, minute=0, second=0, microsecond=0)


# A rotina do Viral ou do Grupo Público que o sorteio empurrou para depois do fim da janela (o
# espaçamento entre as do mesmo assunto, de 1 a 2 h, ou o desvio das vizinhas) volta para este
# tanto (min) antes do fim.
MINUTOS_ANTES_DO_FIM_DA_JANELA = 10


def dentro_da_janela(horario, config, agora, vizinhas=()):
    """
    O horário sorteado de uma rotina do Viral ou do Grupo Público dentro da janela dela no
    painel: o que passou do fim volta para MINUTOS_ANTES_DO_FIM_DA_JANELA antes dele, a 2 min ou
    mais das vizinhas (os horários já marcados no canal). Com a janela de hoje já passada (o bot
    fora do ar, o painel editado tarde), fica como está: sai logo, para não se perder.
    Decisão do Rafael (P85, refeita como P94): DECISOES.md, Trabalho com o Claude.
    """
    inicio, fim = janela_de_hoje(config, agora)
    if horario <= fim or fim <= agora:
        return horario
    quando = fim - timedelta(minutes=MINUTOS_ANTES_DO_FIM_DA_JANELA)
    piso = max(agora + timedelta(minutes=2), inicio)
    while quando > piso and any(abs((quando - vizinha).total_seconds()) < 120 for vizinha in vizinhas):
        quando -= timedelta(minutes=3)
    return max(quando, piso)


def boa_noite_de_hoje(agora):
    """Quando sai o Boa Noite de hoje (o job marcado); None se não sai mais hoje."""
    quando = proxima_vez_do_job(scheduler.get_job('job_rotina_boa_noite_0'), agora)
    if quando and quando.date() == agora.date():
        return quando
    return None


def espera_pelo_video_desde(tipo, agora):
    """Desde quando a rotina espera um vídeo hoje: a 1ª vez que a intercalação a segurou (já anotada)."""
    hoje = agora.strftime("%Y-%m-%d")

    def alterar(espera):
        if espera.get("data") != hoje:
            espera.clear()
            espera.update({"data": hoje, "desde": {}})
        return espera["desde"].setdefault(tipo, agora.strftime("%Y-%m-%d %H:%M:%S"))
    desde = db.atualizar_config(CHAVE_ESPERA_PELO_VIDEO, alterar, {})
    if not desde:
        return agora
    return datetime.strptime(desde, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)


def fim_da_espera_pelo_video(tipo):
    """A rotina saiu ou se perdeu: a próxima do mesmo assunto começa a esperar do zero."""
    if tipo in (db.ler_config(CHAVE_ESPERA_PELO_VIDEO, {}) or {}).get("desde", {}):
        db.atualizar_config(CHAVE_ESPERA_PELO_VIDEO, lambda espera: espera.get("desde", {}).pop(tipo, None), {})


def limite_da_espera_pelo_video(tipo, dados_rotina, canal, agora):
    """
    Até quando a rotina espera um vídeo: ESPERA_MAXIMA_PELO_VIDEO desde a 1ª espera, sem passar
    do fim da janela dela nem, no canal principal, de MINUTOS_ANTES_DO_BOA_NOITE antes do Boa
    Noite. (limite, o que limitou, em texto fixo para o registro.)
    """
    limites = [(espera_pelo_video_desde(tipo, agora) + timedelta(minutes=ESPERA_MAXIMA_PELO_VIDEO), "1 h")]
    if isinstance(dados_rotina.get(tipo), dict):
        limites.append((janela_de_hoje(dados_rotina[tipo], agora)[1], "fim da janela"))
    boa_noite = boa_noite_de_hoje(agora) if canal == "canal principal" else None
    if boa_noite:
        limites.append((boa_noite - timedelta(minutes=MINUTOS_ANTES_DO_BOA_NOITE), "antes do Boa Noite"))
    return min(limites, key=lambda limite: limite[0])


def proxima_de_outro_assunto(tipo, canal, agora):
    """
    Quando sai hoje a próxima rotina do mesmo canal com outro assunto; None sem nenhuma.
    Bom Dia e Boa Noite não contam: depois do Boa Noite o canal principal não recebe mais rotina.
    """
    horarios = []
    for job in scheduler.get_jobs():
        outro = job.args[0] if job.id.startswith("job_rotina_") and job.args else None
        if (not outro or outro == tipo or outro in ("bom_dia", "boa_noite") or not rotinas.conhecida(outro)
                or rotinas.canal_da_rotina(outro) != canal):
            continue
        quando = proxima_vez_do_job(job, agora)
        if quando and quando > agora and quando.date() == agora.date():
            horarios.append(quando)
    return min(horarios, default=None)


# O Telegram pede para esperar (flood) em canal movimentado: a rotina espera o tempo pedido,
# até este teto, e tenta de novo uma vez, em vez de se perder (26/10, Viral).
ESPERA_MAXIMA_DO_TELEGRAM = 120


async def com_espera_do_telegram(envio):
    """Chama envio() (um envio do bot); no TelegramRetryAfter, espera o pedido e tenta de novo uma vez."""
    try:
        return await envio()
    except TelegramRetryAfter as e:
        if e.retry_after > ESPERA_MAXIMA_DO_TELEGRAM:
            raise
        logger.warning(f"⏳ O Telegram pediu {e.retry_after}s de espera; a rotina tenta de novo depois disso.")
        await asyncio.sleep(e.retry_after + 1)
        return await envio()


async def mandar_ao_canal(envio, chat, texto, topico=None, na_faxina=False, de_antes=None):
    """
    Chama envio() (um envio do bot a um canal ou grupo) e devolve a mensagem. Quando a rede cai antes de o Telegram responder, a
    mensagem pode ter chegado: a conta principal olha o canal (chegou_ao_canal), e a que está lá vale como enviada, só com o número
    (message_id); sem ela, o erro segue. texto: o da mensagem ou a legenda; na_faxina: é das que saem às 3h; de_antes: {"texto",
    "desde"} do envio anterior deste mesmo post, que caiu na rede e pode ter chegado depois.
    Decisão do Claude pela P449 1: DECISOES.md, Canal principal.
    """
    if de_antes:
        numero = await chegou_ao_canal.procurar(chat, de_antes["texto"], de_antes["desde"], topico, na_faxina)
        if numero:
            return SimpleNamespace(message_id=numero)
    desde = time.time()
    try:
        return await com_espera_do_telegram(envio)
    except (TelegramNetworkError, TelegramServerError) as erro:
        numero = await chegou_ao_canal.procurar(chat, texto, desde, topico, na_faxina) if falha_de_rede(erro) else None
        if not numero:
            raise
        logger.info(f"📬 A rede caiu no meio do envio, e a mensagem {numero} estava no canal: vale como enviada.")
        return SimpleNamespace(message_id=numero)


# Uma rotina de cada vez em cada canal: duas que disparavam no mesmo segundo passavam
# juntas pela intercalação (o último post só vira "texto" depois do envio) e saíam coladas
# (25/10, Viral, 0 min). As rotinas saem espaçadas: DECISOES.md, Trabalho com o Claude.
_travas_das_rotinas = {}


async def disparar_mensagem(tipo, forcar=False):
    """
    Dispara uma rotina de texto (gerada pela IA) no canal do tipo: principal, Viral
    ou Grupo Público. Passa pelas pausas, pelo espaçamento das campanhas, pela
    intercalação com os vídeos e pelo expediente; forcar=True só respeita as pausas.
    Uma de cada vez por canal: a segunda espera a primeira sair e já a vê na intercalação.
    """
    async with _travas_das_rotinas.setdefault(rotinas.canal_da_rotina(tipo), asyncio.Lock()):
        await _disparar_mensagem(tipo, forcar)


async def _disparar_mensagem(tipo, forcar=False):
    """O disparo de disparar_mensagem, já com a trava do canal na mão."""
    logger.debug(f"🔍 Validando status antes de disparar a rotina '{tipo}' (Forçar: {forcar})...")
    
    dados_rotina = ler_config_rotina()
    
    # Destino de cada rotina
    canal_rotina = rotinas.canal_da_rotina(tipo)
    is_viral = canal_rotina == "Viral"
    is_publico = canal_rotina == "Grupo Público"
    # No registro dos processos, para o checkup conferir espaçamento e assuntos por canal.
    processo_rotina = f"rotina {canal_rotina}"
    # Chave antiga do banco, sem texto no código: não entra no histórico do dia.
    if not rotinas.conhecida(tipo):
        logger.warning(f"🛑 Disparo abortado ({tipo}): rotina sem texto no código.")
        registro_processos.registrar("bot_mestre", processo_rotina, "ignorada (rotina sem texto no código)", tipo,
                                     ok=False)
        return
    
    chat_destino = GRUPO_ID
    if is_viral:
        chat_destino = GRUPO_VIRAL_ID
    elif is_publico:
        config_sub = ler_submissao_config()
        chat_destino = config_sub.get("grupo_id")
        if not chat_destino or chat_destino == "Não definido":
            logger.warning(f"🛑 Disparo abortado ({tipo}): Grupo Público ainda não configurado.")
            return

    # Pausas das rotinas: valem até para disparo forçado.
    if is_viral and dados_rotina.get("pausado_viral", False):
        logger.info(f"🛑 Disparo abortado ({tipo}): Rotinas do VIRAL estão pausadas.")
        registro_processos.registrar("bot_mestre", processo_rotina, "pausada", tipo)
        fim_da_espera_pelo_video(tipo)
        return
    if is_publico and dados_rotina.get("pausado_publico", False):
        logger.info(f"🛑 Disparo abortado ({tipo}): Rotinas do PÚBLICO estão pausadas.")
        registro_processos.registrar("bot_mestre", processo_rotina, "pausada", tipo)
        fim_da_espera_pelo_video(tipo)
        return
    if not is_viral and not is_publico and dados_rotina.get("pausado", False):
        logger.warning(f"🛑 Disparo abortado ({tipo}): Rotinas do PRINCIPAL estão pausadas.")
        registro_processos.registrar("bot_mestre", processo_rotina, "pausada", tipo)
        fim_da_espera_pelo_video(tipo)
        return


    agora_tz = datetime.now(fuso_horario)
    hoje_str = agora_tz.strftime("%Y-%m-%d")

    # Espaçamento mínimo entre avisos da mesma campanha. Os três turnos da data dupla
    # têm o mesmo 'tipo', e campanhas não passam pelas travas abaixo; esta é a única
    # que as segura. Aviso cedo demais é descartado, não reagendado: o dia já foi
    # avisado.
    if tipo.startswith("campanha_") and not forcar:
        historico_dia = dados_rotina.get("historico_diario", {})
        if historico_dia.get("data") == hoje_str:
            marcas = historico_dia.get("contagem", {}).get(tipo, [])
            if isinstance(marcas, list) and marcas:
                try:
                    ultima = datetime.strptime(marcas[-1], "%H:%M").time()
                    momento = datetime.combine(agora_tz.date(), ultima).replace(tzinfo=fuso_horario)
                    minutos = (agora_tz - momento).total_seconds() / 60
                    if 0 <= minutos < MINUTOS_MINIMOS_CAMPANHA:
                        logger.warning(f"🛑 [Campanha] '{tipo}' descartado: o aviso anterior saiu há "
                                       f"{minutos:.0f} min, abaixo do piso de {MINUTOS_MINIMOS_CAMPANHA} min.")
                        return
                except Exception:
                    pass

    # Intercalação: não posta dois textos seguidos se ainda há vídeo do dia na fila. A rotina
    # espera o vídeo até limite_da_espera_pelo_video; passado ele, sai mesmo depois de outro
    # texto. Decisão do Rafael (P84): DECISOES.md, Trabalho com o Claude.
    if not forcar and not rotinas.sem_espera(tipo):
        estoque_videos = contar_videos_pendentes(chat_destino)
        if obter_ultimo_post(chat_destino) == "texto" and estoque_videos > 0:
            limite, motivo_do_limite = limite_da_espera_pelo_video(tipo, dados_rotina, canal_rotina, agora_tz)
            if agora_tz < limite:
                novo_horario = min(agora_tz + timedelta(minutes=random.randint(20, 45)), limite)
                job_id = f"job_rotina_{tipo}_intercalado_{int(agora_tz.timestamp())}"
                scheduler.add_job(disparar_mensagem, 'date', run_date=novo_horario, args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                logger.info(f"🚦 [Intercalação] '{tipo}' adiado para {novo_horario.strftime('%H:%M')}: o último post foi texto e há {estoque_videos} vídeo(s) na fila.")
                registro_processos.registrar("bot_mestre", processo_rotina, "adiada (intercalação)", tipo)
                return
            logger.info(f"🚦 [Intercalação] '{tipo}' sai sem esperar mais o vídeo ({motivo_do_limite}).")
            registro_processos.registrar("bot_mestre", processo_rotina, f"sem esperar mais o vídeo ({motivo_do_limite})",
                                         tipo)

    # Mesmo assunto em seguida: a última rotina de hoje neste canal foi deste assunto e há
    # outra, de outro assunto, marcada para hoje; esta sai logo depois dela. Sem outra
    # marcada, sai na hora, e fica anotado (o checkup não a cobra). A espera, como a do vídeo,
    # não passa do fim da janela desta rotina no painel (P93 e P94): com a outra marcada só
    # depois do fim, esta sai na hora, anotada também.
    # Decisão do Rafael: DECISOES.md, Trabalho com o Claude.
    em_seguida = None
    if not forcar and not rotinas.sem_espera(tipo):
        if assunto_anterior_no_canal(dados_rotina, canal_rotina, hoje_str) == tipo:
            depois_de = proxima_de_outro_assunto(tipo, canal_rotina, agora_tz)
            fim_da_janela = (janela_de_hoje(dados_rotina[tipo], agora_tz)[1]
                             if isinstance(dados_rotina.get(tipo), dict) else None)
            if depois_de and fim_da_janela and depois_de >= fim_da_janela:
                depois_de, em_seguida = None, rotinas.EM_SEGUIDA_FIM_DA_JANELA
            elif not depois_de:
                em_seguida = rotinas.EM_SEGUIDA_SEM_OUTRO
            if depois_de:
                novo_horario = depois_de + timedelta(minutes=random.randint(10, 25))
                if fim_da_janela:
                    novo_horario = min(novo_horario, fim_da_janela)
                job_id = f"job_rotina_{tipo}_seguido_{int(agora_tz.timestamp())}"
                scheduler.add_job(disparar_mensagem, 'date', run_date=novo_horario, args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                logger.info(f"🔀 [Assunto seguido] '{tipo}' adiado para {novo_horario.strftime('%H:%M')}: a última "
                            f"rotina do {canal_rotina} foi do mesmo assunto.")
                registro_processos.registrar("bot_mestre", processo_rotina, "adiada (mesmo assunto em seguida)", tipo)
                return
    
    # Espaçamento no canal: a menos de MINUTOS_ENTRE_ROTINAS da última, espera completar.
    if not forcar and not rotinas.sem_espera(tipo):
        minutos = minutos_desde_a_ultima_no_canal(dados_rotina, canal_rotina, agora_tz)
        if minutos is not None and 0 <= minutos < MINUTOS_ENTRE_ROTINAS:
            novo_horario = agora_tz + timedelta(minutes=MINUTOS_ENTRE_ROTINAS - minutos + random.randint(1, 10))
            job_id = f"job_rotina_{tipo}_reagendado_{int(agora_tz.timestamp())}"
            scheduler.add_job(disparar_mensagem, 'date', run_date=novo_horario, args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
            logger.info(f"⏱️ [Espaçamento] '{tipo}' adiado para {novo_horario.strftime('%H:%M')}: a última rotina do "
                        f"{canal_rotina} saiu há {minutos} min.")
            registro_processos.registrar("bot_mestre", processo_rotina, "adiada (espaçamento)", tipo)
            return

    # Bom Dia e Boa Noite uma vez por dia; as demais rotinas do principal só no expediente.
    if tipo == "bom_dia" and dados_rotina.get("ultimo_bom_dia") == hoje_str:
        logger.warning("🛑 Bloqueio Anti-Acidente: O 'Bom Dia' já foi enviado hoje.")
        return
    if tipo == "boa_noite" and dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Bloqueio Anti-Acidente: O 'Boa Noite' já foi enviado hoje.")
        return
        
    if tipo not in ["bom_dia", "boa_noite"] and not tipo.startswith("campanha_"):
        if not forcar:
            if not is_viral and not is_publico and dados_rotina.get("ultimo_bom_dia") != hoje_str:
                logger.warning(f"🛑 Disparo abortado ({tipo}): Expediente principal fechado.")
                registro_processos.registrar("bot_mestre", processo_rotina, "fora do expediente (antes do Bom Dia)",
                                             tipo, ok=False)
                fim_da_espera_pelo_video(tipo)
                return
                
            if not is_viral and not is_publico:
                hora_ultimo_bd = dados_rotina.get("hora_ultimo_bom_dia", "")
                if hora_ultimo_bd:
                    hora_bd_obj = datetime.strptime(hora_ultimo_bd, "%H:%M").time()
                    momento_bd = datetime.combine(agora_tz.date(), hora_bd_obj).replace(tzinfo=fuso_horario)
                    minutos_passados = (agora_tz - momento_bd).total_seconds() / 60
                    
                    if minutos_passados < 10:
                        novo_horario = momento_bd + timedelta(minutes=random.randint(12, 25))
                        job_id = f"job_rotina_{tipo}_reagendado_{int(agora_tz.timestamp())}"
                        scheduler.add_job(disparar_mensagem, 'date', run_date=novo_horario, args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                        registro_processos.registrar("bot_mestre", processo_rotina, "adiada (logo depois do Bom Dia)", tipo)
                        return
                        
            if not is_viral and not is_publico and dados_rotina.get("ultimo_boa_noite") == hoje_str:
                registro_processos.registrar("bot_mestre", processo_rotina, "fora do expediente (depois do Boa Noite)",
                                             tipo, ok=False)
                fim_da_espera_pelo_video(tipo)
                return

    # A isca de cupons (P327 2 e P334 1): o texto fixo e o link da página dos cupons convertido;
    # sem o link guardado ou sem a conversão, não sai (e não entra no histórico do dia).
    texto_da_isca = None
    if rotinas.eh_isca(tipo):
        texto_da_isca, motivo = await texto_da_isca_de_cupons(tipo)
        if not texto_da_isca:
            logger.warning(f"🛑 Isca de cupons ({tipo}) não saiu: {motivo}.")
            registro_processos.registrar("bot_mestre", processo_rotina, f"não saiu ({motivo})", tipo, ok=False)
            fim_da_espera_pelo_video(tipo)
            return

    anotar_o_disparo(tipo, agora_tz)
    fim_da_espera_pelo_video(tipo)
    if em_seguida:
        registro_processos.registrar("bot_mestre", processo_rotina, em_seguida, tipo, ok=None)

    contexto_afiliado = (
        "Você é um assistente de suporte para afiliados da Shopee. "
        "REGRA ABSOLUTA: Sua resposta deve ser curta, direta, "
        "contendo NO MÁXIMO 200 CARACTERES no total. "
        "Entregue APENAS o texto da mensagem, sem introduções e sem aspas."
    )

    # Num dia de festa, o Bom Dia e a Boa Noite desejam a festa (rotinas.festa_do_dia).
    festa = rotinas.festa_do_dia(tipo, agora_tz.date(), [data for ano in (agora_tz.year, agora_tz.year + 1)
                                                         for data in epocas.datas_do_comercio(ano)])

    # Prompts da IA
    if festa:
        prompt = f"{contexto_afiliado} {festa[0]}"
    elif tipo == "bom_dia":
        if contar_videos_pendentes(chat_destino) > 0:
            prompt = f"{contexto_afiliado} Crie uma mensagem de bom dia motivadora avisando que os vídeos de hoje estão prontos. Use emojis."
        else:
            # Sem vídeo marcado para hoje, o Bom Dia não promete nenhum.
            prompt = (f"{contexto_afiliado} Crie uma mensagem de bom dia motivadora para quem divulga produtos e vive "
                      "das próprias vendas. Não diga que há vídeos prontos nem prometa vídeos. Use emojis.")
    elif tipo == "boa_noite":
        prompt = f"{contexto_afiliado} Crie uma mensagem de boa noite. Sugira organizar os links para amanhã. Use emojis."
    elif tipo == "incentivo":
        prompt = f"{contexto_afiliado} Crie uma frase de impacto sobre persistência no tráfego orgânico: fale do esforço de cada dia, não do resultado. Use emojis."
    elif tipo == "link_grupo":
        # Sem dizer o que é o canal, a IA o chamava de "grupo de achadinhos" com "ofertas incríveis" (22/12/2026).
        prompt = (f"{contexto_afiliado} Crie um convite pedindo aos membros para chamarem amigos que também divulgam produtos da "
                  "Shopee para este canal, o Vídeos Prontos para Afiliados, de vídeos de produtos para afiliados usarem. Não é um grupo de "
                  "ofertas: não fale em ofertas, descontos nem achadinhos. Não use links. Use emojis.")
    elif tipo == "link_grupo_viral":
        prompt = f"{contexto_afiliado} Peça aos membros para convidarem amigos para o acervo de virais. Não use links. Use emojis."
    elif tipo.startswith("campanha_"):
        # 'campanha_pub_0_08.08' vira 'campanha_0_08.08' antes de fatiar; senão
        # int(partes[1]) receberia "pub".
        partes = tipo.replace("campanha_pub_", "campanha_").split("_")
        dias_restantes = int(partes[1])
        data_dupla = partes[2] if len(partes) > 2 else ""
        if dias_restantes == 0: aviso = f"É HOJE o evento de data dupla {data_dupla}!"
        elif dias_restantes == 1: aviso = f"É AMANHÃ o evento de data dupla {data_dupla}!"
        else: aviso = f"Faltam {dias_restantes} dias para o evento de data dupla {data_dupla}."
        prompt = f"{contexto_afiliado} Crie um alerta baseado nisto: '{aviso}'. Transmita urgência. Máximo 100 caracteres."
        da_campanha = f"🚨 {aviso}"
    elif tipo == "promo_viral":
        prompt = ("Convide para o nosso canal Vídeos Virais para Afiliados, o Acervo Viral: todo dia saem nele vídeos de produtos da Shopee, "
                  "cada um com o link do produto. Fale como quem indica, sem elogio vazio. Máximo 150 caracteres. Sem links.")
    elif tipo == "promo_principal":
        prompt = ("Convide para o nosso canal Vídeos Prontos para Afiliados: um acervo de vídeos de produtos da Shopee para baixar e postar, "
                  "cada um com o link do produto. Fale como quem indica, sem elogio vazio. Máximo 150 caracteres. Sem links.")
    
    elif tipo in ["promo_achadinhos", "promo_achadinhos_viral"]:
        prompt = "Recomende nosso canal Central de Achadinhos VIP. Diga que lá saem ofertas e promoções de produtos garimpados todos os dias, com o link pronto para comprar. Quem fala é o nosso canal: conte o que a pessoa acha lá, sem elogio vazio e sem cara de anúncio. Máximo 200 caracteres, use emojis, sem links."

    elif tipo in ["promo_publico", "promo_publico_viral"]:
        prompt = "Recomende nosso Grupo Público. Explique que é um espaço aberto onde todos os afiliados podem postar seus vídeos com links para divulgação. Destaque que é uma comunidade de ajuda mútua, garantindo que sempre tenham vídeos disponíveis para todos usarem. Seja empolgante, máximo 200 caracteres, use emojis, sem links."
    elif tipo == "link_grupo_publico":
        prompt = "Atue como administrador do grupo público. Peça aos membros para convidarem mais amigos para a nossa comunidade aberta. Lembre-os que aqui todos os afiliados se ajudam postando vídeos e links, garantindo material infinito para todos divulgarem. Seja direto, máximo 200 caracteres, use emojis, sem links."
    elif tipo == "promo_principal_publico":
        prompt = ("Atue como moderador do grupo público. Convide a galera para o nosso canal Vídeos Prontos para Afiliados: um acervo de "
                  "vídeos de produtos da Shopee para baixar e postar, cada um com o link do produto. Máximo 150 caracteres, use emojis, "
                  "sem links.")
    elif tipo == "promo_viral_publico":
        prompt = ("Atue como moderador do grupo público. Convide a galera para o nosso canal Vídeos Virais para Afiliados, o Acervo Viral: "
                  "todo dia saem nele vídeos de produtos da Shopee, cada um com o link do produto. Máximo 150 caracteres, use emojis, "
                  "sem links.")
    elif tipo == "promo_achadinhos_publico":
        prompt = "Atue como moderador do grupo público. Recomende nossa Central de Achadinhos VIP, onde saem ofertas garimpadas todos os dias com o link pronto para comprar. Quem fala é o nosso canal: conte o que a pessoa acha lá, sem elogio vazio e sem cara de anúncio. Máximo 200 caracteres, use emojis, sem links."
    elif tipo in ["isca_cupons", "isca_cupons_viral", "isca_cupons_publico"]:
        prompt = ""  # o texto fixo da isca (texto_da_isca), sem a IA

    # Modo prova: em CHANCE_MODO_PROVA dos disparos, troca o convite por um dado real.
    # Sem número digno, mantém o convite.
    canal_prova, reserva = MAPA_PROVA_ROTINAS.get(tipo), rotinas.convite_sem_a_ia(tipo) or CONVITE_SEM_A_IA
    # A volta do Baixador à Shopee Vídeo é a notícia do convite do Grupo Público na primeira semana (P452 3).
    noticia, de_outro_canal = canal_prova == "publico" and servico_apify.voltou_ha_pouco(), False
    if canal_prova and (noticia or random.random() < CHANCE_MODO_PROVA):
        fato = NOTICIA_DO_BAIXADOR if noticia else gerar_fato_prova(canal_prova)
        if fato:
            de_outro_canal, nome_canal = True, NOMES_CANAIS_PROVA.get(canal_prova, "nosso canal")
            reserva = f"📊 {nome_canal}: {fato}."
            prompt = (
                f"Você é moderador de uma comunidade de afiliados. Escreva um aviso curto e "
                f"empolgante sobre o {nome_canal}, usando EXATAMENTE este dado real: \"{fato}\". "
                f"REGRA ABSOLUTA: não invente nenhum outro número, não arredonde, não altere o dado informado e não diga "
                f"nada do canal além dele. "
                f"Não convide diretamente nem peça para a pessoa entrar: apenas noticie o fato de forma "
                f"que desperte curiosidade. Máximo 200 caracteres, use emojis e entregue APENAS o texto final."
            )
            logger.info(f"📊 [Modo Prova] '{tipo}' usará o fato: {fato}")
        else:
            logger.info(f"📊 [Modo Prova] Sorteado para '{tipo}', mas sem número digno. Mantendo o convite.")

    if tipo.startswith(ROTINAS_COM_O_LINK_EMBAIXO):
        texto = await texto_do_convite(prompt, reserva, de_outro_canal)
    elif tipo in TEXTOS_SEM_PROMESSA:
        texto = await _texto_conferido(prompt + REGRA_SEM_PROMESSA, PROMESSA.search,
                                       festa[1] if festa else TEXTOS_SEM_PROMESSA[tipo])
    elif tipo.startswith("campanha_"):
        texto = await _texto_conferido(prompt + REGRA_SEM_PROMESSA, PROMESSA.search, da_campanha)
    else:
        texto = texto_da_isca or await gerar_mensagem_gemini(prompt)
    botao = await botoes_da_isca(tipo, links_shopee.primeiro_link(texto_da_isca)) if texto_da_isca else None
    
    logger.info(f"🚀 Preparando rotina ({tipo}) para o chat {chat_destino}.")
    
    # Grupo Público: a rotina vai para cada tópico em topicos_rotina (sem lista, o Geral).
    destinos = []
    if is_publico:
        config_sub = ler_submissao_config()
        topicos_rotina = config_sub.get("topicos_rotina", [])
        if topicos_rotina:
            for t in topicos_rotina:
                try: destinos.append(int(t))
                except: pass
        else:
            destinos.append(None)
    else:
        destinos.append(None)

    # Lista vazia (IDs inválidos): manda no Geral em vez de não enviar nada.
    if not destinos:
        destinos.append(None)

    # No Viral, só um vídeo ou outro toca no celular (video_do_viral_toca): o convite chega sem barulho.
    do_som = {"disable_notification": True} if is_viral else {}
    for thread_id in destinos:
        try:
            # A Bot API recusa message_thread_id=1 (o Geral do fórum, "message thread not
            # found"): para postar no Geral, o parâmetro vai como None.
            thread_param = int(thread_id) if thread_id is not None else None
            if thread_param == 1:
                thread_param = None
            
            logger.info(f"📤 Disparando {tipo} para Thread: {thread_param if thread_param else 'Geral'}")
            msg_enviada = await mandar_ao_canal(
                lambda: bot.send_message(chat_destino, texto, message_thread_id=thread_param, reply_markup=botao, **do_som),
                chat_destino, texto, thread_param, na_faxina=True)
            registrar_lixeira(msg_enviada.message_id, chat_destino)
            # A origem é o tópico: no Público a mesma rotina vai a vários tópicos em seguida.
            registro_processos.registrar("bot_mestre", processo_rotina, "enviada", tipo, ok=True,
                                         origem=f"{chat_destino}:{thread_param}")
            
            await asyncio.sleep(1)  # respiro antes do anexo

            async def mandar_o_link(texto_do_link, **mais):
                """A mensagem de baixo, com o link: também sai na faxina das 3h."""
                do_link = await mandar_ao_canal(
                    lambda: bot.send_message(chat_destino, texto_do_link, parse_mode="HTML", message_thread_id=thread_param,
                                             **do_som, **mais),
                    chat_destino, texto_do_link, thread_param, na_faxina=True)
                registrar_lixeira(do_link.message_id, chat_destino)

            # Links que acompanham cada tipo de rotina
            if tipo in rotinas.PARA_UM_AMIGO:
                # O convite do próprio canal: o link, com os botões que abrem o WhatsApp e o Telegram com ele pronto.
                link_do_canal = {"link_grupo": LINK_GRUPO, "link_grupo_viral": LINK_GRUPO_VIRAL}.get(tipo, LINK_GRUPO_PUBLICO)
                await mandar_o_link(f"👇 <b>Mande para um amigo que também divulga:</b>\n{link_do_canal}",
                                    reply_markup=botoes_para_um_amigo(rotinas.PARA_UM_AMIGO[tipo], link_do_canal, telegram=True))
            elif tipo == "promo_viral" or tipo == "promo_viral_publico":
                await mandar_o_link(f"👇 <b>Acesse o canal Vídeos Virais para Afiliados:</b>\n{LINK_GRUPO_VIRAL}")
            elif tipo == "promo_principal" or tipo == "promo_principal_publico":
                await mandar_o_link(f"👇 <b>Acesse o canal Vídeos Prontos para Afiliados:</b>\n{LINK_GRUPO}")
            elif tipo in ["promo_publico", "promo_publico_viral"]:
                await mandar_o_link(f"👇 <b>Entre no Grupo Público de Afiliados:</b>\n{LINK_GRUPO_PUBLICO}")
            elif tipo in ["promo_achadinhos", "promo_achadinhos_viral", "promo_achadinhos_publico"]:
                await mandar_o_link(f"🛍️ <b>Acesse a Central de Achadinhos VIP:</b>\n{LINK_CANAL_ACHADINHOS}")
                
        except Exception as e:
            if "message thread not found" in str(e).lower() or "wrong_id" in str(e).lower():
                logger.error(f"❌ O tópico {thread_id} não existe mais no grupo ou o ID '{thread_id}' é inválido.")
            else:
                logger.error(f"❌ Erro ao enviar rotina {tipo} para thread {thread_id}: {e}")
            registro_processos.registrar("bot_mestre", processo_rotina, "falhou", f"{tipo}: {type(e).__name__}",
                                         ok=False, origem=f"{chat_destino}:{thread_id}")
            
        await asyncio.sleep(4)  # pausa entre tópicos, para não tomar flood do Telegram

    # Para a intercalação: a última publicação deste canal foi um texto.
    registrar_ultimo_post(chat_destino, "texto")

def ler_config_rotina():
    """config_rotina, com as chaves que faltarem preenchidas pelo padrão (e gravadas)."""
    logger.debug("🚀 Iniciando leitura e validação das configurações de rotina...")
    padrao = {
        # Canal principal
        "bom_dia": {"inicio": 6, "fim": 9, "frequencia": 1},
        "incentivo": {"inicio": 10, "fim": 20, "frequencia": 2},
        "boa_noite": {"inicio": 21, "fim": 23, "frequencia": 1},
        "link_grupo": {"inicio": 9, "fim": 21, "frequencia": 3},
        "promo_viral": {"inicio": 10, "fim": 20, "frequencia": 1},
        "promo_publico": {"inicio": 10, "fim": 20, "frequencia": 1},
        "promo_achadinhos": {"inicio": 10, "fim": 20, "frequencia": 1},
        "isca_cupons": {"inicio": 10, "fim": 20, "frequencia": 1},

        # Canal Viral
        "promo_principal": {"inicio": 10, "fim": 20, "frequencia": 1},
        "link_grupo_viral": {"inicio": 9, "fim": 21, "frequencia": 2},
        "promo_publico_viral": {"inicio": 10, "fim": 20, "frequencia": 1},
        "promo_achadinhos_viral": {"inicio": 10, "fim": 20, "frequencia": 1},
        "isca_cupons_viral": {"inicio": 10, "fim": 20, "frequencia": 1},

        # Grupo Público
        "link_grupo_publico": {"inicio": 9, "fim": 21, "frequencia": 2},
        "promo_principal_publico": {"inicio": 10, "fim": 20, "frequencia": 1},
        "promo_viral_publico": {"inicio": 10, "fim": 20, "frequencia": 1},
        "promo_achadinhos_publico": {"inicio": 10, "fim": 20, "frequencia": 1},
        "isca_cupons_publico": {"inicio": 10, "fim": 20, "frequencia": 1},

        "pausado": False,
        "pausado_viral": False,
        "pausado_publico": False,
        "historico_diario": {"data": "", "contagem": {}}
    }
    
    dados = db.ler_config("config_rotina", padrao, arquivo_legado="config_rotina.json")
    
    houve_alteracao = False
    for chave, valor in padrao.items():
        if chave not in dados:
            dados[chave] = valor
            houve_alteracao = True
            
    if houve_alteracao:
        db.salvar_config("config_rotina", dados)
        logger.info("✅ Sucesso: Novas chaves de rotina injetadas e salvas no banco.")
        
    return dados

def salvar_config_rotina(dados):
    db.salvar_config("config_rotina", dados)


# Quantos convites de cada assunto saem por dia no Viral: um do Canal Afiliados, um do Grupo Público, um da Central, um dos
# cupons e dois de convidar amigos. Com uns 20 por dia, quem abria o canal via mais convite do que vídeo.
# Decisão do Rafael (P482): DECISOES.md, Canal Viral.
CONVITES_DO_VIRAL = {"promo_principal": 1, "link_grupo_viral": 2, "promo_publico_viral": 1, "promo_achadinhos_viral": 1,
                     "isca_cupons_viral": 1}
CHAVE_DOS_CONVITES_DO_VIRAL = "viral_convites_por_dia"


def por_os_convites_do_viral():
    """
    Uma vez só, ao ligar: a quantidade da P482 no painel das rotinas do Viral, com a janela de cada uma como está. A que ele já
    tinha posto mais baixa fica, e, dali em diante, vale o que ele mudar no painel. True quando mudou.
    """
    if (db.ler_config(CHAVE_DOS_CONVITES_DO_VIRAL, {}) or {}).get("feito_em"):
        return False
    dados = ler_config_rotina()
    antes = {tipo: dados[tipo].get("frequencia", quantos) for tipo, quantos in CONVITES_DO_VIRAL.items() if isinstance(dados.get(tipo), dict)}
    for tipo, tinha in antes.items():
        dados[tipo]["frequencia"] = min(tinha, CONVITES_DO_VIRAL[tipo])
    salvar_config_rotina(dados)
    db.salvar_config(CHAVE_DOS_CONVITES_DO_VIRAL, {"feito_em": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"), "antes": antes})
    logger.info(f"📉 [Rotinas] Convites do Viral por dia: {sum(antes.values())} → {sum(dados[tipo]['frequencia'] for tipo in antes)}.")
    return True


def anotar_o_disparo(tipo, agora):
    """
    A rotina que sai agora no histórico do dia, gravada por cima da configuração de agora, e não da cópia que o disparo leu:
    entre ler e gravar, a isca espera a conversão do link, e a rotina de outro canal que saiu nesse meio perdia a marca dela.
    Sem a marca, o bot ligando de novo a mandava outra vez (Grupo Público, 23/12/2026, 11:17 e 11:30).
    """
    hoje, hora = agora.strftime("%Y-%m-%d"), agora.strftime("%H:%M")

    def alterar(dados):
        if tipo in ("bom_dia", "boa_noite"):
            dados[f"ultimo_{tipo}"], dados[f"hora_ultimo_{tipo}"] = hoje, hora
        historico = dados.get("historico_diario") or {}
        if historico.get("data") != hoje:
            historico = {"data": hoje, "contagem": {}}
        horas = historico["contagem"].get(tipo)
        historico["contagem"][tipo] = (horas if isinstance(horas, list) else []) + [hora]
        dados["historico_diario"] = historico
    db.atualizar_config("config_rotina", alterar)


def link_da_isca(tipo):
    """O link da página dos cupons do dia que o Rafael guardou no painel do robô da isca do tipo; "" sem ele. Na Central, o 1º dos outros."""
    dados = db.ler_config(rotinas.CHAVE_DA_ISCA, {})
    guardados = [rotinas.link_da_isca(dados, lugar) for lugar in (rotinas.LUGAR_DA_ISCA if tipo == rotinas.CENTRAL else [tipo])]
    return next((guardado for guardado in guardados if guardado), "")


async def texto_da_isca_de_cupons(tipo):
    """
    (texto, "") do post da isca de cupons do canal do tipo: o texto fixo e o link da página dos
    cupons do dia convertido em link de afiliado, com a marca da isca e a etiqueta do lugar
    (rotinas.LUGAR_DA_ISCA). (None, motivo) sem o link guardado ou quando a conversão não sai: a
    isca não vai com o link sem a marcação. Decisão do Rafael (P327 2 e P334 1): DECISOES.md,
    Canal principal.
    """
    link = link_da_isca(tipo)
    if not link:
        return None, "sem o link da página dos cupons"
    convertido = await api_shopee.converter_link_shopee(link, [rotinas.LUGAR_DA_ISCA[tipo], etiquetas_dos_links.CUPONS])
    if not convertido or convertido == link:
        return None, "o link da página dos cupons não converteu"
    texto = f"{rotinas.TEXTO_DA_ISCA}\n{convertido}"
    segunda_chance = await linha_da_segunda_chance(tipo)
    return (f"{texto}\n{segunda_chance}" if segunda_chance else texto), ""


async def botoes_da_isca(tipo, do_post, texto=rotinas.CUPONS_PARA_UM_AMIGO):
    """
    Os botões embaixo da isca de cupons do canal do tipo: o Resgatar os cupons 🏷️, que abre o link do próprio post
    (do_post), e o Mandar no WhatsApp 💬, com o texto pronto e o mesmo link da página dos cupons, com a etiqueta de quem veio
    por um amigo (rotinas.ETIQUETA_DO_AMIGO), e o convite da Central embaixo. Sem a conversão do link do amigo, vai só o de
    abrir.
    """
    link = link_da_isca(tipo)
    convertido = await api_shopee.converter_link_shopee(
        link, [rotinas.lugar_da_isca(tipo), etiquetas_dos_links.CUPONS, rotinas.ETIQUETA_DO_AMIGO], avisar_falha=False)
    para_o_amigo = (botoes_para_um_amigo(texto, convertido, depois=convite_da_central())
                    if convertido and convertido != link else None)
    return com_o_botao_de_abrir(rotinas.BOTAO_DOS_CUPONS, do_post, para_o_amigo)


def convite_da_central():
    """O convite da Central de Achadinhos VIP que vai no WhatsApp embaixo da oferta ou dos cupons (rotinas.CONVITE_DA_CENTRAL)."""
    return f"{rotinas.CONVITE_DA_CENTRAL}\n{LINK_CANAL_ACHADINHOS}"


async def linha_da_segunda_chance(tipo):
    """
    A linha da segunda chance no post da isca de cupons do canal do tipo (P357 2 e P358 1): o produto de um pedido
    de ontem que ficou sem pagar e veio desse canal (vendas.produto_de_segunda_chance), com o link do anúncio
    convertido com a marca da segunda chance e o lugar. "" sem pedido assim ou quando o link não sai: a isca vai
    como sempre. Decisão do Rafael: DECISOES.md, Canal principal.
    """
    lugar = rotinas.LUGAR_DA_ISCA[tipo]
    ontem = (datetime.now(fuso_horario) - timedelta(days=1)).strftime("%Y-%m-%d")
    produto = vendas.produto_de_segunda_chance(ler_banco_pedidos(), ontem, lugar)
    if not produto:
        return ""
    anuncio = await api_shopee.link_do_item(produto["id"])
    if not anuncio:
        logger.warning(f"⚠️ Segunda chance ({tipo}): a API não deu o link do produto; a isca vai sem ela.")
        return ""
    convertido = await api_shopee.converter_link_shopee(anuncio, [lugar, etiquetas_dos_links.CHANCE])
    if not convertido or convertido == anuncio:
        logger.warning(f"⚠️ Segunda chance ({tipo}): o link do produto não converteu; a isca vai sem ela.")
        return ""
    logger.info(f"🎟️ Segunda chance ({tipo}): o produto de um pedido não pago de ontem vai no post da isca.")
    # Encurtado como o do achadinho: em 31/12/2026 o nome foi ao Viral acabando em "Para", a palavra solta do corte.
    nome = limpar_nome_produto(produto["nome"], rotinas.MAXIMO_DO_NOME_NA_SEGUNDA_CHANCE)
    return f"{rotinas.TEXTO_DA_SEGUNDA_CHANCE.format(nome=nome)}\n{convertido}"


# Os avisos das datas duplas (P377 1): o que já saiu, por dia e lugar, para cada aviso sair uma vez.
CHAVE_DOS_AVISOS_DA_DATA_DUPLA = "avisos_da_data_dupla"
PROCESSO_DA_DATA_DUPLA = "data dupla: aviso dos cupons"


def aviso_da_data_dupla_devido(agora):
    """
    (qual, data, texto, sem_som) do aviso da data dupla que cabe agora, ou None (P377 1): três dias antes, o lembrete do
    carrinho; na véspera, da hora do aviso até a janela do atrasado, o aviso da noite dos cupons; no dia, da 0h até a janela,
    o post sem notificação.
    """
    janela = rotinas.JANELA_DO_AVISO_ATRASADO_H
    hoje, amanha = agora.date(), agora.date() + timedelta(days=1)
    dia_do_lembrete = hoje + timedelta(days=rotinas.DIAS_DO_LEMBRETE)
    if rotinas.data_dupla(dia_do_lembrete) and rotinas.HORA_DO_LEMBRETE <= agora.hour < rotinas.HORA_DO_LEMBRETE + janela:
        vespera = (dia_do_lembrete - timedelta(days=1)).strftime("%d/%m")
        return ("lembrete", rotinas.data_dupla(dia_do_lembrete),
                rotinas.texto_da_data(rotinas.TEXTO_DO_LEMBRETE, dia_do_lembrete, vespera=vespera), False)
    if rotinas.data_dupla(amanha) and rotinas.HORA_DO_AVISO_DA_VESPERA <= agora.hour < rotinas.HORA_DO_AVISO_DA_VESPERA + janela:
        return "vespera", rotinas.data_dupla(amanha), rotinas.texto_da_data(rotinas.TEXTO_DA_VESPERA, amanha), False
    if rotinas.data_dupla(hoje) and agora.hour < janela:
        return "dia", rotinas.data_dupla(hoje), rotinas.texto_da_data(rotinas.TEXTO_DO_DIA_DUPLO, hoje), True
    return None


def destinos_da_isca(tipo):
    """(chat, [tópicos]) da isca do tipo, como as rotinas dela: o Público vai a cada tópico das rotinas, e a Central, ao das ofertas do
    dia. chat None no Grupo Público ainda não configurado."""
    if tipo == rotinas.CENTRAL:
        return int(ESPELHO_ACHADINHOS_DESTINO), [int(ESPELHO_ACHADINHOS_TOPICO) or None]
    canal = rotinas.canal_da_rotina(tipo)
    if canal == "Viral":
        return GRUPO_VIRAL_ID, [None]
    if canal != "Grupo Público":
        return GRUPO_ID, [None]
    config_sub = ler_submissao_config()
    chat = config_sub.get("grupo_id")
    if not chat or chat == "Não definido":
        return None, []
    topicos = []
    for t in config_sub.get("topicos_rotina", []) or []:
        try:
            topicos.append(int(t))
        except (TypeError, ValueError):
            pass
    return chat, [None if t == 1 else t for t in topicos] or [None]


async def por_a_apresentacao_dos_canais():
    """Ao ligar e uma vez por dia, o nome, a descrição e a foto do Canal Afiliados e do Viral, a descrição e a foto do Grupo Público e
    da Central de Achadinhos, e a foto dos Autorais e do grupo dos amigos; cada texto e cada arquivo entra uma vez só
    (apresentacao_canais)."""
    publico = ler_submissao_config().get("grupo_id")
    lugares = {"canal": GRUPO_ID, "viral": GRUPO_VIRAL_ID, "central": BUSCA_GRUPO_ID,
               "publico": None if publico == "Não definido" else publico}
    await apresentacao_canais.aplicar(bot, lugares)
    await apresentacao_canais.por_as_fotos(bot, dict(lugares, autorais=pool_contas.obter_destino_autorais(),
                                                     amigos=amigos_shopee_video.ler()["grupo"]))


# A isca de cupons, o convite para um amigo e o endereço do canal nos botões da mensagem fixada (apresentacao_canais.COMECO).
BOTOES_DO_COMECO = {"canal": ("isca_cupons", "link_grupo", LINK_GRUPO),
                    "viral": ("isca_cupons_viral", "link_grupo_viral", LINK_GRUPO_VIRAL)}


async def teclado_do_comeco(lugar):
    """
    Os botões da mensagem fixada do canal: mandar o canal para um amigo, os cupons de hoje, com o mesmo link e as mesmas
    etiquetas da isca do canal, e, por último, o cadastro de afiliado pelo convite do Rafael. Sem o link guardado, ou sem a
    conversão dos cupons, vai sem aquele botão.
    """
    tipo_da_isca, tipo_do_convite, endereco = BOTOES_DO_COMECO[lugar]
    teclado = botoes_para_um_amigo(rotinas.PARA_UM_AMIGO[tipo_do_convite], endereco, telegram=True)
    link = link_da_isca(tipo_da_isca)
    convertido = await api_shopee.converter_link_shopee(
        link, [rotinas.LUGAR_DA_ISCA[tipo_da_isca], etiquetas_dos_links.CUPONS], avisar_falha=False) if link else ""
    if convertido and convertido != link:
        teclado.inline_keyboard.append([InlineKeyboardButton(text="Cupons de hoje na Shopee 🎟️", url=convertido)])
    if apresentacao_canais.link_da_indicacao():
        teclado.inline_keyboard.append([InlineKeyboardButton(text=apresentacao_canais.BOTAO_DA_INDICACAO,
                                                             url=apresentacao_canais.link_da_indicacao())])
    return teclado


async def por_o_comeco_dos_canais():
    """Ao ligar e uma vez por dia, a mensagem "Comece por aqui" fixada no alto do Canal Afiliados e do Viral
    (apresentacao_canais.fixar_o_comeco)."""
    await apresentacao_canais.fixar_o_comeco(bot, {"canal": GRUPO_ID, "viral": GRUPO_VIRAL_ID}, teclado_do_comeco)


def isca_pausada(tipo, dados_rotina):
    """As rotinas do canal da isca estão pausadas (a mesma pausa que segura a isca do dia)? Na Central, sem o garimpo das ofertas."""
    if tipo == rotinas.CENTRAL:
        return not ler_achadinhos_config().get("nichos")
    canal = rotinas.canal_da_rotina(tipo)
    if canal == "Viral":
        return bool(dados_rotina.get("pausado_viral"))
    if canal == "Grupo Público":
        return bool(dados_rotina.get("pausado_publico"))
    return bool(dados_rotina.get("pausado"))


async def avisos_da_data_dupla(agora=None):
    """
    Os avisos das datas duplas (P377 1; decisão do Rafael: DECISOES.md, Canal principal): na véspera de cada data
    dupla (1.1 a 12.12), às 19h, a isca de cupons de cada lugar (o Canal Afiliados, o Viral e o Grupo Público) sai
    com o aviso da noite dos cupons; à 0h da data, um post sem notificação, com o mesmo link; e, três dias antes, ao
    meio-dia, o lembrete do carrinho (rotinas.TEXTO_DO_LEMBRETE, 24/12/2026). O link é o da isca do
    lugar (Link dos Cupons 🔗), convertido com as etiquetas dela e a da data dupla; sem o link, sem a conversão ou
    com as rotinas do lugar pausadas, ali não sai. Cada aviso sai uma vez por lugar; o que o bot desligado perdeu
    ainda sai até a janela do atrasado. Também na Central de Achadinhos (rotinas.CENTRAL), no lugar de um achadinho.
    """
    agora = agora or datetime.now(fuso_horario)
    devido = aviso_da_data_dupla_devido(agora)
    if not devido:
        return
    qual, data, texto, sem_som = devido
    chave_do_dia = f"{agora.strftime('%Y-%m-%d')} {qual}"
    feitos = db.ler_config(CHAVE_DOS_AVISOS_DA_DATA_DUPLA, {})
    dados_rotina = ler_config_rotina()
    for tipo in [*rotinas.LUGAR_DA_ISCA, *([rotinas.CENTRAL] if ESPELHO_ACHADINHOS_DESTINO else [])]:
        if tipo in feitos.get(chave_do_dia, []):
            continue
        if isca_pausada(tipo, dados_rotina):
            registro_processos.registrar("bot_mestre", PROCESSO_DA_DATA_DUPLA, f"não saiu ({qual}: rotinas pausadas)", tipo)
            continue
        chat, topicos = destinos_da_isca(tipo)
        link = link_da_isca(tipo)
        if not chat or not link:
            # Como a isca do dia: sem o grupo ou sem o link do lugar, ali não sai, e não é falha.
            motivo = "sem o grupo" if not chat else "sem o link da página dos cupons"
            registro_processos.registrar("bot_mestre", PROCESSO_DA_DATA_DUPLA, f"não saiu ({qual}: {motivo})", tipo)
            continue
        convertido = await api_shopee.converter_link_shopee(
            link, [rotinas.lugar_da_isca(tipo), etiquetas_dos_links.CUPONS, rotinas.ETIQUETA_DA_DATA_DUPLA])
        if not convertido or convertido == link:
            registro_processos.registrar("bot_mestre", PROCESSO_DA_DATA_DUPLA,
                                         f"não saiu ({qual}: o link da página dos cupons não converteu)", tipo, ok=False)
            continue
        botao, enviados = await botoes_da_isca(tipo, convertido, f"{texto}:"), 0
        for topico in topicos:
            try:
                msg = await mandar_ao_canal(
                    lambda: bot.send_message(chat, f"{texto}\n{convertido}", message_thread_id=topico,
                                             disable_notification=sem_som, reply_markup=botao),
                    chat, f"{texto}\n{convertido}", topico, na_faxina=True)
                registrar_lixeira(msg.message_id, chat)
                enviados += 1
            except Exception as e:
                logger.error(f"❌ [Data dupla] O aviso ({qual}) não saiu em {tipo}: {type(e).__name__}")
        if not enviados:
            registro_processos.registrar("bot_mestre", PROCESSO_DA_DATA_DUPLA, f"não saiu ({qual}: o Telegram recusou)",
                                         tipo, ok=False)
            continue
        if tipo == rotinas.CENTRAL:
            db.atualizar_config(CHAVE_DOS_ACHADINHOS_CEDIDOS, lambda dados: dados.update(quantos=int(dados.get("quantos") or 0) + 1))
        registro_processos.registrar("bot_mestre", PROCESSO_DA_DATA_DUPLA, f"enviado ({qual})", tipo, ok=True)
        logger.info(f"🎟️ [Data dupla] Aviso ({qual}) do {data} enviado em {tipo}.")
        limite = (agora - timedelta(days=3)).strftime("%Y-%m-%d")

        def marcar(dados, tipo=tipo):
            # Fica só o que saiu nos últimos 3 dias.
            for chave in [k for k in dados if k[:10] < limite]:
                del dados[chave]
            dados[chave_do_dia] = sorted(set(dados.get(chave_do_dia, [])) | {tipo})
            return dict(dados)
        feitos = db.atualizar_config(CHAVE_DOS_AVISOS_DA_DATA_DUPLA, marcar) or db.ler_config(
            CHAVE_DOS_AVISOS_DA_DATA_DUPLA, {})


CHAVE_DO_TEXTO_DO_WHATSAPP = "texto_da_vespera_no_whatsapp"
PROCESSO_DO_TEXTO_DO_WHATSAPP = "data dupla: texto para o WhatsApp"


async def texto_da_vespera_para_o_whatsapp(agora=None):
    """
    Na véspera de cada data dupla, logo depois do aviso dos canais, o Rafael recebe no privado um texto curto com o link
    dos cupons, pronto para colar no status do WhatsApp dele e nos grupos em que já está (rotinas.TEXTO_DO_WHATSAPP), com
    o botão de copiar. Uma vez por data; o que não saiu tenta de novo na chamada seguinte.
    """
    agora = agora or datetime.now(fuso_horario)
    data, dia = rotinas.data_dupla(agora.date() + timedelta(days=1)), agora.strftime("%Y-%m-%d")
    if not data or (db.ler_config(CHAVE_DO_TEXTO_DO_WHATSAPP, {}) or {}).get("dia") == dia:
        return
    link = next((guardado for guardado in map(link_da_isca, rotinas.LUGAR_DA_ISCA) if guardado), "")
    if not link:
        registro_processos.registrar("bot_mestre", PROCESSO_DO_TEXTO_DO_WHATSAPP, "não saiu (sem o link dos cupons)")
        return
    convertido = await api_shopee.converter_link_shopee(
        link, [rotinas.ETIQUETA_DO_WHATSAPP, etiquetas_dos_links.CUPONS, rotinas.ETIQUETA_DA_DATA_DUPLA])
    if not convertido or convertido == link:
        registro_processos.registrar("bot_mestre", PROCESSO_DO_TEXTO_DO_WHATSAPP,
                                     "não saiu (o link dos cupons não converteu)", ok=False)
        return
    texto = rotinas.texto_da_data(rotinas.TEXTO_DO_WHATSAPP, agora.date() + timedelta(days=1), link=convertido)
    await bot.send_message(
        ADMIN_ID, f"📲 <b>Amanhã é {data} na Shopee.</b> Se quiser vender também fora do Telegram, cole este texto no "
        "status do seu WhatsApp e nos grupos em que você já está (família, condomínio, academia):\n\n"
        f"<code>{html_escape(texto)}</code>\n\nQuem tocar no link e comprar em até 7 dias dá comissão a você. A compra "
        "de quem mora com você ou usa a mesma internet a Shopee costuma cancelar.",
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
            text="📋 Copiar o texto", copy_text=types.CopyTextButton(text=texto))]]))
    db.salvar_config(CHAVE_DO_TEXTO_DO_WHATSAPP, {"dia": dia})
    registro_processos.registrar("bot_mestre", PROCESSO_DO_TEXTO_DO_WHATSAPP, "enviado", ok=True)


def vezes_de_hoje(tipo):
    """Quantas vezes a rotina saiu hoje (o histórico do dia em config_rotina)."""
    historico = ler_config_rotina().get("historico_diario", {})
    if historico.get("data") != datetime.now(fuso_horario).strftime("%Y-%m-%d"):
        return 0
    marcas = historico.get("contagem", {}).get(tipo, [])
    return len(marcas) if isinstance(marcas, list) else int(marcas or 0)


# O botão do link da página dos cupons no Editar Rotinas ✏️ de cada canal: guarda o link só daquele canal (pedido
# do Rafael, 30/11/2026: com um link só para os 3, o botão no painel de um parecia valer só para ele).
BOTAO_LINK_DA_ISCA = "Link dos Cupons 🔗"
# A isca de cupons de cada painel de rotinas (o menu_origem) e o escopo da grade de cada isca.
ISCA_DO_PAINEL = {"espiao": "isca_cupons_viral", "publico": "isca_cupons_publico", "principal": "isca_cupons"}
ESCOPO_DA_ISCA = {"isca_cupons": "principal", "isca_cupons_viral": "viral", "isca_cupons_publico": "publico"}


def linha_do_link_da_isca(tipo):
    """A linha do painel das rotinas de um canal que diz se o link da página dos cupons (a isca dele) está guardado."""
    if link_da_isca(tipo):
        return "🎟️ <b>Link dos cupons deste canal:</b> guardado (a isca sai na janela dela)\n\n"
    return ("🎟️ <b>Link dos cupons deste canal:</b> ainda não guardado; sem ele, a isca de cupons deste canal não sai "
            f"(Editar Rotinas ✏️ → {BOTAO_LINK_DA_ISCA})\n\n")

# Rotinas de cada robô; o que não está nestas listas é do canal principal.
# As listas ficam no rotinas.py, que o checkup do dia também usa.
ROTINAS_VIRAIS, ROTINAS_PUBLICO = rotinas.ROTINAS_VIRAIS, rotinas.ROTINAS_PUBLICO

def descobrir_escopo_job(job_id):
    """A qual robô o job pertence (principal, viral, publico), pelo tipo da rotina no id."""
    if job_id.startswith('job_campanha_pub_'):
        return "publico"
    if job_id.startswith('job_campanha_'):
        return "principal"
    tipo = None
    m = re.match(r'^job_rotina_(.+?)_(?:intercalado|reagendado|seguido)_\d+$', job_id)
    if m:
        tipo = m.group(1)
    else:
        m = re.match(r'^job_rotina_(.+)_\d+$', job_id)
        if m: tipo = m.group(1)
    if tipo in ROTINAS_VIRAIS: return "viral"
    if tipo in ROTINAS_PUBLICO: return "publico"
    return "principal"

NOMES_AMIGAVEIS_ROTINA = {
    "bom_dia": "Bom Dia", "boa_noite": "Boa Noite", "incentivo": "Incentivo",
    "link_grupo": "Convite do Grupo",
    "promo_viral": "Promo Canal Viral", "promo_publico": "Promo Grupo Público",
    "promo_achadinhos": "Achadinhos VIP",
}

# Os horários das rotinas de hoje ficam no banco: ao ligar o bot (um deploy, um
# reinício), a grade volta com os mesmos horários em vez de sortear de novo. Sorteando a
# cada reinício, a rotina ia para o meio da lacuna que sobrava e, num dia de vários
# deploys, era empurrada até depois do Boa Noite e não saía (24/10: promo_publico 0 de 1).
CHAVE_HORARIOS_ROTINAS = "rotinas_horarios_do_dia"
# As rotinas que passaram com o bot fora do ar saem daqui a poucos minutos, mas com este
# espaço (min) entre elas e as outras do mesmo canal: juntas, saíam coladas.
ESPACO_DAS_ATRASADAS = 10


def _canal_do_job_de_rotina(job_id):
    """O canal da rotina de um job "job_rotina_<tipo>_<n>", ou None se o id for de outro jeito."""
    achado = re.match(r"^job_rotina_(.+)_\d+$", job_id)
    return rotinas.canal_da_rotina(achado.group(1)) if achado else None


def horario_da_rotina(job_id, horario, manter):
    """
    O horário do job de rotina. manter=True (ao ligar o bot): o já marcado hoje, se ainda
    está por vir; o que passou com o bot fora do ar sai daqui a poucos minutos, a
    ESPACO_DAS_ATRASADAS min ou mais das outras rotinas do mesmo canal. Sem marca,
    ou com manter=False (madrugada e painel, que sorteiam de novo), o novo, que fica guardado.
    """
    agora = datetime.now(fuso_horario)
    hoje = agora.strftime("%Y-%m-%d")

    def alterar(grade):
        if grade.get("data") != hoje:
            grade.clear()
            grade.update({"data": hoje, "horarios": {}})
        quando, marcado = horario, grade["horarios"].get(job_id) if manter else None
        if marcado:
            quando = datetime.strptime(marcado, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
            if quando <= agora:
                quando = agora + timedelta(minutes=random.randint(2, 5))
                canal = _canal_do_job_de_rotina(job_id)
                vizinhas = [datetime.strptime(h, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                            for outro, h in grade["horarios"].items()
                            if outro != job_id and _canal_do_job_de_rotina(outro) == canal]
                while any(abs((quando - v).total_seconds()) < ESPACO_DAS_ATRASADAS * 60 for v in vizinhas):
                    quando += timedelta(minutes=random.randint(ESPACO_DAS_ATRASADAS, ESPACO_DAS_ATRASADAS + 5))
        quando = quando.replace(microsecond=0)
        grade["horarios"][job_id] = quando.strftime("%Y-%m-%d %H:%M:%S")
        return quando

    return db.atualizar_config(CHAVE_HORARIOS_ROTINAS, alterar, {}) or horario


# A rotina adiada (intercalação, mesmo assunto em seguida, espaçamento, logo depois do Bom Dia) é um job de data só
# dela; a grade nova do dia (00:01, o bot ligando, a edição do painel) apaga os jobs antigos, e o adiado de hoje que
# ainda não saiu some junto. Em 05/12/2026, a promo_principal do Viral foi adiada às 19:28 e às 19:48 e não saiu mais,
# sem nada no registro: o checkup passa a ver quando isso acontece (ADIADA_APAGADA).
ADIADA_APAGADA = "adiada apagada pela grade nova"
_ID_ADIADO = re.compile(r"^job_rotina_(.+?)_(?:intercalado|reagendado|seguido)_\d+$")


def anotar_adiamento_apagado(job, agora):
    """O registro da rotina adiada de hoje, que ainda ia sair, apagada pela grade nova (ADIADA_APAGADA)."""
    achado = _ID_ADIADO.match(job.id or "")
    quando = getattr(job, "next_run_time", None)
    if not achado or not quando or quando <= agora or quando.date() != agora.date():
        return False
    tipo = achado.group(1)
    registro_processos.registrar("bot_mestre", f"rotina {rotinas.canal_da_rotina(tipo)}", ADIADA_APAGADA, tipo, ok=False)
    return True


def agendar_tarefas_diarias(escopo="todos", manter_horarios=False):
    """
    Sorteia os horários de rotina do dia e refaz os jobs do escopo pedido ("todos",
    "principal", "viral" ou "publico"). Com "todos" (madrugada e ligar o bot), também
    faz a faxina da fila do canal principal e reagenda os vídeos dele. Rotina que já
    saiu hoje não é agendada de novo. manter_horarios=True (ao ligar o bot): os horários
    já marcados hoje continuam (horario_da_rotina).
    """
    logger.info(f"🔄 Sorteando horários de rotina (Escopo: {escopo.upper()})...")
    
    agora_faxina = datetime.now(fuso_horario)
    hoje_faxina_str = agora_faxina.strftime("%Y-%m-%d")
    
    if escopo == "todos":
        # Faxina da madrugada: itens CONCLUIDO/ERRO de dias anteriores saem da fila e, sem outro uso, do disco.
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("SELECT caminho_video FROM fila_postagens WHERE status IN ('CONCLUIDO', 'ERRO') AND data_postagem != ?", (hoje_faxina_str,))
                para_apagar = cursor.fetchall()
                for item in para_apagar:
                    cam = item[0]
                    if cam and os.path.exists(cam):
                        cursor.execute("SELECT COUNT(*) FROM fila_postagens WHERE caminho_video = ? AND status = 'PENDENTE'", (cam,))
                        em_uso = cursor.fetchone()[0]
                        if em_uso == 0:
                            try: os.remove(cam)
                            except: pass
                cursor.execute("DELETE FROM fila_postagens WHERE status IN ('CONCLUIDO', 'ERRO') AND data_postagem != ?", (hoje_faxina_str,))
                apagados = cursor.rowcount
            if apagados > 0: logger.info(f"🧹 Limpeza da madrugada: {apagados} registos antigos eliminados do SQLite.")
        except Exception as e:
            logger.error(f"❌ Erro na faxina da madrugada (SQLite): {e}")
    
    rotinas_virais_lista = ROTINAS_VIRAIS
    rotinas_publico_lista = ROTINAS_PUBLICO
    _escopo_do_job = descobrir_escopo_job

    # Remove os jobs antigos, só do escopo pedido.
    for job in scheduler.get_jobs():
        if job.id.startswith('job_rotina_') or job.id.startswith('job_campanha_'):
            escopo_job = _escopo_do_job(job.id)
            if escopo != "todos" and escopo_job != escopo:
                continue  # de outro robô: não mexe

            anotar_adiamento_apagado(job, agora_faxina)
            job.remove()
            logger.info(f"🧹 Agendamento antigo apagado da memória [{escopo_job}]: {job.id}")

    dados_rotina = ler_config_rotina()
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    
    # 1. Bom Dia e Boa Noite (só no escopo principal)
    if escopo in ["todos", "principal"]:
        for tipo in ["bom_dia", "boa_noite"]:
            if tipo not in dados_rotina or type(dados_rotina[tipo]) is not dict: continue
            ultimo_disparo = dados_rotina.get(f"ultimo_{tipo}", "")
            if ultimo_disparo == hoje_str: continue
            
            config = dados_rotina[tipo]
            inicio = config.get("inicio", 6 if tipo == "bom_dia" else 21)
            fim = config.get("fim", 9 if tipo == "bom_dia" else 23)
            limite_superior = fim - 1 if fim > inicio else fim
            
            minuto_absoluto = random.randint(inicio * 60, limite_superior * 60 + 59)
            hora_sorteada, min_sorteado = divmod(minuto_absoluto, 60)
            horario_candidato = agora.replace(hour=hora_sorteada, minute=min_sorteado, second=0, microsecond=0)
            
            if horario_candidato <= agora:
                horario_candidato = agora + timedelta(minutes=5)
                hora_sorteada, min_sorteado = horario_candidato.hour, horario_candidato.minute
                
            scheduler.add_job(disparar_mensagem, 'cron', hour=hora_sorteada, minute=min_sorteado, timezone=FUSO_STR, args=[tipo], id=f"job_rotina_{tipo}_0", replace_existing=True,
                              misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)

        # 2. Vídeos do canal principal
        agendar_fila_postagens()
    
    # 3. Lacunas do dia: entre Bom Dia, vídeos e Boa Noite
    eventos_fixos = []
    for job in scheduler.get_jobs():
        if job.id.startswith('job_rotina_bom_dia') or job.id.startswith('job_rotina_boa_noite') or job.id.startswith('job_fila_postagem_'):
            tempo_evento = proxima_vez_do_job(job, agora)
            if tempo_evento and tempo_evento.date() == agora.date():
                eventos_fixos.append(tempo_evento)
                    
    ultimo_bd = dados_rotina.get("ultimo_bom_dia", "")
    proximo_bd = proxima_vez_do_job(scheduler.get_job('job_rotina_bom_dia_0'), agora)
    if ultimo_bd == hoje_str: fronteira_inicial = agora
    elif proximo_bd: fronteira_inicial = proximo_bd
    else: fronteira_inicial = max(agora, agora.replace(hour=dados_rotina.get("bom_dia", {}).get("inicio", 6), minute=0, second=0, microsecond=0))
    eventos_fixos.append(fronteira_inicial)
    
    ultimo_bn = dados_rotina.get("ultimo_boa_noite", "")
    proximo_bn = proxima_vez_do_job(scheduler.get_job('job_rotina_boa_noite_0'), agora)
    if ultimo_bn == hoje_str: fronteira_final = agora
    elif proximo_bn: fronteira_final = proximo_bn
    else: fronteira_final = agora.replace(hour=max(0, dados_rotina.get("boa_noite", {}).get("fim", 23) - 1), minute=59, second=59, microsecond=0)
    eventos_fixos.append(fronteira_final)
    
    eventos_fixos.sort()
    
    def encontrar_maior_lacuna_e_inserir(duracao_minima=15, janela=None):
        """
        O meio da maior lacuna entre os eventos do dia, já marcado como evento; None se a maior
        não tem duracao_minima (min). Com janela (o começo e o fim de hoje), só conta a parte de
        cada lacuna dentro dela.
        """
        maior_gap = timedelta(0)
        ponto_insercao = None
        for comeco, fim in zip(eventos_fixos, eventos_fixos[1:]):
            if janela:
                comeco, fim = max(comeco, janela[0]), min(fim, janela[1])
            if fim - comeco > maior_gap:
                maior_gap = fim - comeco
                ponto_insercao = comeco + (maior_gap / 2)
        if ponto_insercao and maior_gap.total_seconds() / 60 >= duracao_minima:
            eventos_fixos.append(ponto_insercao)
            eventos_fixos.sort()
            return ponto_insercao
        return None

    # Só as rotinas que o código conhece: uma chave antiga no banco não ganha horário. A isca de
    # cupons de cada canal, só com o link da página guardado no painel dele (P327 2).
    tipos_restantes = [t for t in dados_rotina.keys() if t not in ["bom_dia", "boa_noite", "pausado", "pausado_viral", "pausado_publico", "ultimo_bom_dia", "ultimo_boa_noite", "historico_diario"]
                       and rotinas.conhecida(t) and (not rotinas.eh_isca(t) or link_da_isca(t))]
    rotinas_virais = [t for t in tipos_restantes if t in rotinas_virais_lista]
    rotinas_publico = [t for t in tipos_restantes if t in rotinas_publico_lista]
    rotinas_principais = [t for t in tipos_restantes if t not in rotinas_virais_lista and t not in rotinas_publico_lista]
    
    hoje_historico = agora.strftime("%Y-%m-%d")
    historico = dados_rotina.get("historico_diario", {})
    contagem_hoje = historico.get("contagem", {}) if historico.get("data") == hoje_historico else {}
    def obter_qtd_disparos(tipo_rotina):
        registro = contagem_hoje.get(tipo_rotina, [])
        return len(registro) if isinstance(registro, list) else registro

    if escopo in ["todos", "principal"]:
        # 4. Rotinas do canal principal, distribuídas nas maiores lacunas, alternando os tipos
        grupos_tarefas = {}
        for tipo in rotinas_principais:
            config = dados_rotina[tipo]
            if type(config) is dict:
                frequencia_total = config.get("frequencia", 1)
                disparos_ja_feitos = obter_qtd_disparos(tipo)
                frequencia_restante = frequencia_total - disparos_ja_feitos
                if frequencia_restante > 0:
                    grupos_tarefas[tipo] = [(tipo, i + disparos_ja_feitos) for i in range(frequencia_restante)]
                    
        tarefas_para_distribuir = []
        chaves_grupos = list(grupos_tarefas.keys())
        while chaves_grupos:
            random.shuffle(chaves_grupos)
            chaves_remover = []
            for chave in chaves_grupos:
                if grupos_tarefas[chave]: tarefas_para_distribuir.append(grupos_tarefas[chave].pop(0))
                if not grupos_tarefas[chave]: chaves_remover.append(chave)
            for chave in chaves_remover: chaves_grupos.remove(chave)
                
        ultimo_tipo_agendado = None
        for tipo, indice in tarefas_para_distribuir:
            duracao_min_gap = 60 if tipo == ultimo_tipo_agendado else 20
            # Cada rotina sai dentro da janela dela no painel, como no Viral e no Grupo Público.
            # Decisão do Rafael (P85): DECISOES.md, Trabalho com o Claude.
            janela = janela_de_hoje(dados_rotina[tipo], agora)
            horario_ideal = encontrar_maior_lacuna_e_inserir(duracao_minima=duracao_min_gap, janela=janela)
            if horario_ideal:
                job_id = f"job_rotina_{tipo}_{indice}"
                scheduler.add_job(disparar_mensagem, 'date', run_date=horario_da_rotina(job_id, horario_ideal, manter_horarios),
                                  args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                ultimo_tipo_agendado = tipo
            else:
                # Sem lacuna livre na janela: um horário dela que ainda vem, entre o Bom Dia e o
                # Boa Noite. Com a janela de hoje já passada (o bot fora do ar, o painel editado
                # tarde), sai logo, para não se perder.
                comeco = max(agora + timedelta(minutes=2), fronteira_inicial, janela[0])
                fim = min(fronteira_final, janela[1])
                minutos_offset = random.randint(30, 90) if tipo == ultimo_tipo_agendado else random.randint(15, 60)
                horario_fallback = agora + timedelta(minutes=minutos_offset)
                if comeco < fim:
                    horario_fallback = comeco + (fim - comeco) * random.random()
                if horario_fallback <= fronteira_inicial: horario_fallback = fronteira_inicial + timedelta(minutes=random.randint(15, 45))
                if horario_fallback >= fronteira_final:
                    horario_fallback = fronteira_final - timedelta(minutes=random.randint(5, 30))
                    if horario_fallback <= agora: horario_fallback = agora + timedelta(minutes=2)
                job_id = f"job_rotina_{tipo}_{indice}"
                scheduler.add_job(disparar_mensagem, 'date', run_date=horario_da_rotina(job_id, horario_fallback, manter_horarios),
                                  args=[tipo], id=job_id, replace_existing=True,
                                  misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                ultimo_tipo_agendado = tipo

        # 5. Datas duplas (dia == mês, ex. 9.9) dos próximos 4 dias: um aviso por turno
        for i in range(4):
            data_futura = agora + timedelta(days=i)
            if data_futura.day == data_futura.month:
                tipo_alerta = f"campanha_{i}_{data_futura.day:02d}.{data_futura.month:02d}"
                turnos_pendentes = ["manha", "tarde", "noite"][obter_qtd_disparos(tipo_alerta):]
                for p in turnos_pendentes:
                    # A lacuna livre é a preferência, mas só vale dentro do turno; fora dele, sorteia
                    # na faixa certa.
                    sugestao = encontrar_maior_lacuna_e_inserir(duracao_minima=10)
                    horario_campanha = horario_dentro_do_turno(agora, p, sugestao)
                    if not horario_campanha:
                        logger.info(f"⏰ [Data Dupla] Turno '{p}' de {tipo_alerta} já passou. Ignorado hoje.")
                        continue
                    scheduler.add_job(disparar_mensagem, 'date', run_date=horario_campanha, args=[tipo_alerta], id=f'job_campanha_{p}', replace_existing=True,
                                      misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                    logger.info(f"🗓️ [Data Dupla] Turno '{p}' marcado para "
                                f"{horario_campanha.strftime('%d/%m às %H:%M')}.")
                break

    if escopo in ["todos", "viral"]:
        # 6. Rotinas do Canal Viral
        grupos_virais = {}
        for tipo in rotinas_virais:
            config = dados_rotina[tipo]
            if type(config) is dict:
                frequencia_total = config.get("frequencia", 1)
                disparos_ja_feitos = obter_qtd_disparos(tipo)
                frequencia_restante = frequencia_total - disparos_ja_feitos
                if frequencia_restante > 0:
                    grupos_virais[tipo] = [(tipo, i + disparos_ja_feitos, config) for i in range(frequencia_restante)]
                    
        tarefas_virais = []
        chaves_virais = list(grupos_virais.keys())
        while chaves_virais:
            random.shuffle(chaves_virais)
            chaves_remover = []
            for chave in chaves_virais:
                if grupos_virais[chave]: tarefas_virais.append(grupos_virais[chave].pop(0))
                if not grupos_virais[chave]: chaves_remover.append(chave)
            for chave in chaves_remover: chaves_virais.remove(chave)
                
        ultimo_tipo_viral = None
        # Os vídeos são a espinha dorsal do Viral: as rotinas se encaixam nas maiores
        # lacunas entre os clones já agendados pelo Espião.
        horarios_ocupados_viral = []
        try:
            for it in ler_fila_clonagem().get("fila", []):
                if it.get("processado") or not it.get("horario_disparo"):
                    continue
                try:
                    h_v = datetime.strptime(it["horario_disparo"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                    if h_v.date() == agora.date() and h_v > agora:
                        horarios_ocupados_viral.append(h_v)
                except Exception:
                    pass
            horarios_ocupados_viral.sort()
            logger.info(f"🎬 [Rotinas Viral] {len(horarios_ocupados_viral)} vídeo(s) do Espião servirão de âncora para hoje.")
        except Exception as e:
            logger.warning(f"⚠️ [Rotinas Viral] Não consegui ler a fila do Espião: {e}")

        def encaixar_na_maior_lacuna(ini_h, fim_h, folga_min=4):
            """Devolve o meio da maior janela livre entre os vídeos, ou None se não couber."""
            limite_ini = agora.replace(hour=int(ini_h), minute=0, second=0, microsecond=0)
            if int(fim_h) >= 24:
                limite_fim = agora.replace(hour=23, minute=50, second=0, microsecond=0)
            else:
                limite_fim = agora.replace(hour=int(fim_h), minute=0, second=0, microsecond=0)

            base = max(agora + timedelta(minutes=5), limite_ini)
            if base >= limite_fim:
                return None

            pontos = [base] + [h for h in horarios_ocupados_viral if base < h < limite_fim] + [limite_fim]
            melhor, maior = None, timedelta(0)
            for i in range(len(pontos) - 1):
                gap = pontos[i + 1] - pontos[i]
                if gap > maior:
                    maior, melhor = gap, pontos[i] + gap / 2
            if melhor and maior >= timedelta(minutes=folga_min * 2):
                encaixe = melhor.replace(second=0, microsecond=0)
                # Com poucos vídeos, o meio da lacuna pode cair fora da janela; a janela manda.
                if encaixe < limite_ini or encaixe > limite_fim:
                    return None
                return encaixe
            return None

        for tipo, indice, config in tarefas_virais:
            encaixe = encaixar_na_maior_lacuna(config.get("inicio", 8), config.get("fim", 22))
            if encaixe:
                horario_candidato = encaixe
                horarios_ocupados_viral.append(encaixe)  # ocupa a lacuna para a próxima rotina
                horarios_ocupados_viral.sort()
            else:
                minuto_absoluto = random.randint(config.get("inicio", 8) * 60, config.get("fim", 22) * 60)
                hora_sorteada, min_sorteado = divmod(minuto_absoluto, 60)
                horario_candidato = agora.replace(hour=hora_sorteada, minute=min_sorteado, second=0, microsecond=0)
            
            if tipo == ultimo_tipo_viral: horario_candidato += timedelta(minutes=random.randint(60, 120))
            if horario_candidato <= fronteira_inicial: horario_candidato = fronteira_inicial + timedelta(minutes=random.randint(5, 60))
            if horario_candidato >= fronteira_final: horario_candidato = fronteira_final - timedelta(minutes=random.randint(5, 60))
            if horario_candidato <= agora: horario_candidato = agora + timedelta(minutes=random.randint(2, 10))
                
            vizinhas_viral = [quando for quando in (proxima_vez_do_job(job_existente, agora)
                                                    for job_existente in scheduler.get_jobs()
                                                    if _escopo_do_job(job_existente.id) == "viral") if quando]
            if any(abs((horario_candidato - quando).total_seconds()) < 120 for quando in vizinhas_viral):
                horario_candidato += timedelta(minutes=random.randint(3, 8))
            # O espaçamento do mesmo assunto e o desvio não passam do fim da janela (P94).
            horario_candidato = dentro_da_janela(horario_candidato, config, agora, vizinhas_viral)
                
            job_id = f"job_rotina_{tipo}_{indice}"
            scheduler.add_job(disparar_mensagem, 'date', run_date=horario_da_rotina(job_id, horario_candidato, manter_horarios),
                              args=[tipo], id=job_id, replace_existing=True,
                              misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
            ultimo_tipo_viral = tipo

    if escopo in ["todos", "publico"]:
        # 7. Rotinas do Grupo Público: como no Viral, encaixadas entre os vídeos já
        # agendados na fila_publico.
        grupos_publico = {}
        for tipo in rotinas_publico:
            config = dados_rotina.get(tipo)
            if type(config) is dict:
                frequencia_total = config.get("frequencia", 1)
                disparos_ja_feitos = obter_qtd_disparos(tipo)
                frequencia_restante = frequencia_total - disparos_ja_feitos
                if frequencia_restante > 0:
                    grupos_publico[tipo] = [(tipo, i + disparos_ja_feitos, config) for i in range(frequencia_restante)]

        tarefas_publico = []
        chaves_publico = list(grupos_publico.keys())
        while chaves_publico:
            random.shuffle(chaves_publico)
            chaves_remover = []
            for chave in chaves_publico:
                if grupos_publico[chave]: tarefas_publico.append(grupos_publico[chave].pop(0))
                if not grupos_publico[chave]: chaves_remover.append(chave)
            for chave in chaves_remover: chaves_publico.remove(chave)

        horarios_ocupados_publico = []
        try:
            with db.conexao() as conexao_pub:
                cursor_pub = conexao_pub.cursor()
                cursor_pub.execute("SELECT horario_disparo FROM fila_publico WHERE processado = 0 AND horario_disparo IS NOT NULL AND horario_disparo != ''")
                for linha_pub in cursor_pub.fetchall():
                    try:
                        h_p = datetime.strptime(linha_pub[0], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                        if h_p.date() == agora.date() and h_p > agora:
                            horarios_ocupados_publico.append(h_p)
                    except Exception:
                        pass
            horarios_ocupados_publico.sort()
            logger.info(f"📬 [Rotinas Público] {len(horarios_ocupados_publico)} vídeo(s) servirão de âncora hoje.")
        except Exception as e:
            logger.warning(f"⚠️ [Rotinas Público] Não consegui ler a fila_publico: {e}")

        def encaixar_lacuna_publico(ini_h, fim_h, folga_min=4):
            """Devolve o meio da maior janela livre entre os vídeos do Público, ou None."""
            limite_ini = agora.replace(hour=int(ini_h), minute=0, second=0, microsecond=0)
            if int(fim_h) >= 24:
                limite_fim = agora.replace(hour=23, minute=50, second=0, microsecond=0)
            else:
                limite_fim = agora.replace(hour=int(fim_h), minute=0, second=0, microsecond=0)

            base = max(agora + timedelta(minutes=5), limite_ini)
            if base >= limite_fim:
                return None

            pontos = [base] + [h for h in horarios_ocupados_publico if base < h < limite_fim] + [limite_fim]
            melhor, maior = None, timedelta(0)
            for i in range(len(pontos) - 1):
                gap = pontos[i + 1] - pontos[i]
                if gap > maior:
                    maior, melhor = gap, pontos[i] + gap / 2
            if melhor and maior >= timedelta(minutes=folga_min * 2):
                encaixe = melhor.replace(second=0, microsecond=0)
                if encaixe < limite_ini or encaixe > limite_fim:
                    return None
                return encaixe
            return None

        ultimo_tipo_publico = None
        for tipo, indice, config in tarefas_publico:
            ini_cfg = int(config.get("inicio", 9))
            fim_cfg = int(config.get("fim", 21))
            encaixe = encaixar_lacuna_publico(ini_cfg, fim_cfg)
            if encaixe:
                horario_candidato = encaixe
                horarios_ocupados_publico.append(encaixe)
                horarios_ocupados_publico.sort()
            else:
                minuto_absoluto = random.randint(ini_cfg * 60, min(fim_cfg, 23) * 60)
                hora_sorteada, min_sorteado = divmod(minuto_absoluto, 60)
                horario_candidato = agora.replace(hour=min(hora_sorteada, 23), minute=min_sorteado, second=0, microsecond=0)

            if tipo == ultimo_tipo_publico:
                horario_candidato += timedelta(minutes=random.randint(60, 120))
            if horario_candidato <= agora:
                horario_candidato = agora + timedelta(minutes=random.randint(3, 12))

            # Anti-colisão só contra as rotinas do próprio Público.
            vizinhas_publico = [quando for quando in (proxima_vez_do_job(job_existente, agora)
                                                      for job_existente in scheduler.get_jobs()
                                                      if _escopo_do_job(job_existente.id) == "publico") if quando]
            if any(abs((horario_candidato - quando).total_seconds()) < 120 for quando in vizinhas_publico):
                horario_candidato += timedelta(minutes=random.randint(3, 8))
            # O espaçamento do mesmo assunto e o desvio não passam do fim da janela (P94).
            horario_candidato = dentro_da_janela(horario_candidato, config, agora, vizinhas_publico)

            job_id = f"job_rotina_{tipo}_{indice}"
            scheduler.add_job(disparar_mensagem, 'date', run_date=horario_da_rotina(job_id, horario_candidato, manter_horarios),
                              args=[tipo], id=job_id, replace_existing=True,
                              misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
            ultimo_tipo_publico = tipo

        # 8. Datas duplas do Grupo Público: 3 turnos no dia do evento, com o prefixo
        # 'job_campanha_pub_' para não colidir com o principal na limpeza por escopo. O
        # disparar_mensagem manda para todos os topicos_rotina.
        for i in range(4):
            data_futura = agora + timedelta(days=i)
            if data_futura.day == data_futura.month:
                tipo_alerta_pub = f"campanha_pub_{i}_{data_futura.day:02d}.{data_futura.month:02d}"
                turnos_pendentes = ["manha", "tarde", "noite"][obter_qtd_disparos(tipo_alerta_pub):]
                for p in turnos_pendentes:
                    if p == "manha":
                        faixa_ini, faixa_fim = 8, 11
                    elif p == "tarde":
                        faixa_ini, faixa_fim = 14, 17
                    else:
                        faixa_ini, faixa_fim = 18, 21

                    # Tenta a maior lacuna do turno; se não couber, sorteia na faixa.
                    horario_campanha = horario_dentro_do_turno(
                        agora, p, encaixar_lacuna_publico(faixa_ini, faixa_fim, folga_min=3)
                    )
                    # Turno vencido fica para amanhã (empurrá-lo para "daqui a pouco" juntava os
                    # três turnos quando "Atualizar Rotinas" rodava à noite).
                    if not horario_campanha:
                        logger.info(f"⏰ [Data Dupla Público] Turno '{p}' já passou. Ignorado hoje.")
                        continue

                    horarios_ocupados_publico.append(horario_campanha)
                    horarios_ocupados_publico.sort()

                    scheduler.add_job(disparar_mensagem, 'date', run_date=horario_campanha,
                                      args=[tipo_alerta_pub], id=f'job_campanha_pub_{p}',
                                      replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
                    logger.info(f"🗓️ [Data Dupla Público] Turno '{p}' marcado para "
                                f"{horario_campanha.strftime('%d/%m às %H:%M')}.")
                break

# O cronômetro dos 15 min fica no APScheduler, que é memória: um restart (deploy) o
# apagava, e o menu aberto antes dele ficava na tela até o Rafael tocar em algo. A
# contagem vai também para o banco, e o main() a rearma ao ligar.
CHAVE_INATIVIDADE = "inatividade_painel_admin"


async def guardar_contagem_inatividade(estado, chat_id, user_id, thread_id, limite):
    """Guarda a contagem do painel, já com a marca que o handler deixou (Painel Inicial ou não)."""
    na_raiz = False
    if estado is not None:
        na_raiz = (await estado.get_data()).get("painel_atual") == "raiz"
    db.salvar_config(CHAVE_INATIVIDADE, {"chat_id": chat_id, "user_id": user_id, "thread_id": thread_id,
                                         "limite": limite.isoformat(), "na_raiz": na_raiz})


def concluir_contagem_inatividade():
    """O painel voltou ao Painel Inicial: um restart não precisa mais devolvê-lo."""
    agora = datetime.now(fuso_horario)

    def _concluir(contagem):
        # Uma contagem nova (toque durante a volta) fica para o restart rearmar.
        try:
            vencida = datetime.fromisoformat(contagem["limite"]) <= agora
        except (KeyError, TypeError, ValueError):
            vencida = True
        if vencida:
            contagem["na_raiz"] = True

    db.atualizar_config(CHAVE_INATIVIDADE, _concluir)


def rearmar_inatividade_apos_reinicio():
    """
    Ao ligar: se o Rafael estava fora do Painel Inicial quando o robô parou, a volta fica
    para o fim dos 15 min contados antes do restart, ou logo após ligar, se já passaram.
    """
    contagem = db.ler_config(CHAVE_INATIVIDADE, {})
    if not contagem or contagem.get("na_raiz", True):
        return
    try:
        limite = datetime.fromisoformat(contagem["limite"])
        user_id = int(contagem["user_id"])
        chat_id = int(contagem["chat_id"])
    except (KeyError, TypeError, ValueError):
        return
    quando = max(limite, datetime.now(fuso_horario) + timedelta(seconds=10))
    scheduler.add_job(resetar_sessao_inatividade, 'date', run_date=quando,
                      args=[chat_id, user_id, contagem.get("thread_id")],
                      id=f"job_inatividade_{user_id}", replace_existing=True)
    logger.info(f"⏰ Contagem de inatividade do painel rearmada depois do restart "
                f"(volta ao Painel Inicial às {quando.strftime('%H:%M')}).")


async def resetar_sessao_inatividade(chat_id: int, user_id: int, thread_id: int = None):
    """Fim dos 15 min sem atividade no painel: limpa o estado (FSM) e devolve o menu inicial."""
    state = FSMContext(storage=dp.storage, key=StorageKey(bot_id=bot.id, chat_id=chat_id, user_id=user_id, thread_id=thread_id))
    estado_atual = await state.get_state()
    data = await state.get_data()
    concluir_contagem_inatividade()

    # Já está na raiz: nada a fazer.
    if not estado_atual and data.get("painel_atual") == "raiz":
        return
        
    logger.info(f"⏳ Cronômetro de inatividade zerou (Tarefa pendente: {estado_atual}). Limpando memória FSM e atualizando a interface minimalista.")
    await state.clear()
    await state.update_data(painel_atual="raiz")
    
    try:
        logger.info("✅ Restaurando o menu principal por inatividade e efetuando limpeza...")
        
        # Aviso temporário, sem botões, apagado em seguida.
        msg_aviso = await bot.send_message(chat_id, "⏳ Sessão expirada por inatividade. Limpando tela...")
        await asyncio.sleep(1.5)
        await bot.delete_message(chat_id=chat_id, message_id=msg_aviso.message_id)
        
        # Volta o menu inicial, só no privado do admin.
        if str(chat_id) == str(ADMIN_ID):
            await bot.send_message(chat_id, "🏠 Painel Inicial restaurado.", reply_markup=obter_teclado_raiz())
        
        logger.info("🧹 Mensagem temporária apagada e botões restaurados com sucesso.")
    except Exception as e:
        # Com o rastro, o checkup mostra o tipo do erro e a linha (o texto do erro fica no log).
        logger.exception(f"❌ Erro ao atualizar o teclado e limpar chat: {e}")

class InatividadeMiddleware(BaseMiddleware):
    """Rearma, a cada mensagem ou clique do admin no privado, o cronômetro de 15 min do painel."""
    async def __call__(
        self,
        handler: Callable[[types.Message, Dict[str, Any]], Awaitable[Any]],
        event: types.Message,
        data: Dict[str, Any]
    ) -> Any:
        # Vale para mensagem e para clique em botão inline (painéis só com botões inline
        # também rearmam a contagem).
        mensagem_base = getattr(event, "message", None) if hasattr(event, "data") else event
        chat = getattr(mensagem_base, "chat", None)

        # Só no painel (chat privado do admin). Em grupos, o wizard de submissão tem o
        # próprio cronômetro, e limpar o estado atrapalharia quem está no meio dele.
        eh_painel_admin = (
            event.from_user
            and event.from_user.id == ADMIN_ID
            and chat is not None
            and chat.type == "private"
        )

        if eh_painel_admin:
            job_id = f"job_inatividade_{event.from_user.id}"

            # Botão ou texto do admin tira a marca de "está no Painel Inicial"; quem mostra o
            # Painel Inicial põe de novo. Assim, ao fim dos 15 min, o painel volta de qualquer
            # menu, e não só dos que estavam no meio de um fluxo. Clique em botão inline não
            # troca o teclado de baixo e não mexe na marca.
            estado = data.get("state")
            if estado is not None and not hasattr(event, "data"):
                await estado.update_data(painel_atual=None)

            from datetime import datetime, timedelta
            novo_limite = datetime.now(fuso_horario) + timedelta(minutes=15)

            thread_id = getattr(mensagem_base, 'message_thread_id', None)
            origem = "clique" if hasattr(event, "data") else "mensagem"
            logger.info(f"⏰ Contagem de inatividade rearmada por {origem} no painel admin.")

            scheduler.add_job(
                resetar_sessao_inatividade,
                'date',
                run_date=novo_limite,
                args=[chat.id, event.from_user.id, thread_id],
                id=job_id,
                replace_existing=True
            )
            try:
                return await handler(event, data)
            finally:
                await guardar_contagem_inatividade(estado, chat.id, event.from_user.id, thread_id, novo_limite)

        return await handler(event, data)

class BloqueioAdminMiddleware(BaseMiddleware):
    """
    Só o admin usa o bot, e só no privado; a exceção são as vias verdes (submissão e buscador).
    """
    async def __call__(
        self,
        handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: Dict[str, Any]
    ) -> Any:
        usuario = getattr(event, "from_user", None)
        
        is_callback = hasattr(event, "data")
        mensagem_base = event.message if is_callback else event
        
        chat = getattr(mensagem_base, "chat", None)
        texto = getattr(event, "text", getattr(event, "data", ""))
        
        # Via verde: mensagem no grupo e tópico de submissão (membros enviam vídeos).
        is_submissao = False
        if chat:
            try:
                config_sub = ler_submissao_config()
                if config_sub and config_sub.get("ativo"):
                    grupo_alvo = config_sub.get("grupo_id")
                    topico_alvo = config_sub.get("topico_envio")
                    
                    thread_id = getattr(mensagem_base, "message_thread_id", None)
                    
                    if str(chat.id) == str(grupo_alvo) and str(thread_id) == str(topico_alvo):
                        is_submissao = True
                        if is_callback: logger.info("🟢 [Via Verde] Clique de botão autorizado no painel de submissão.")
            except Exception:
                pass

        # Via verde do buscador: no tópico de busca o membro escreve livremente. Escopo
        # mínimo: só este grupo, só este tópico, só texto.
        if chat and BUSCA_TOPICO_ID and not is_callback:
            thread_busca = getattr(mensagem_base, "message_thread_id", None)
            if chat.id == BUSCA_GRUPO_ID and (thread_busca or 1) == BUSCA_TOPICO_ID:
                is_submissao = True

        # Via verde do Grupo dos Amigos (P277 1): o /amigos do admin num grupo e o toque de qualquer pessoa no
        # Quero um vídeo 🎬; o grupo certo e quem foi liberado, o amigos_shopee_video confere.
        if chat and chat.type != "private" and amigos_shopee_video.via_verde(
                texto, is_callback, getattr(usuario, "id", None) == ADMIN_ID):
            is_submissao = True

        # Via verde do editor pelo bot no grupo dos amigos (P429 3): o vídeo solto, o toque no Editar ✂️ / Não e a
        # resposta a um editado de lá; quem pode, o editor_pelo_bot confere.
        if chat and chat.type != "private" and editor_pelo_bot.via_verde(event, is_callback):
            is_submissao = True

        # O aviso de serviço de uma coisa que o próprio bot fez num grupo (fixou uma mensagem, trocou a foto) passa só para ser
        # apagado (limpar_aviso_fixacao).
        if chat and chat.type != "private" and not is_callback and getattr(usuario, "id", None) == bot.id and (
                getattr(event, "pinned_message", None) or getattr(event, "new_chat_photo", None)):
            is_submissao = True

        # Via verde do Buscador: o toque de qualquer pessoa no Me avise se baixar 🔔, só no grupo dele.
        if avisos_de_preco.via_verde(event, is_callback, BUSCA_GRUPO_ID):
            is_submissao = True

        # Quem não é o admin só passa pela via verde.
        if usuario and getattr(usuario, "id", None) != ADMIN_ID:
            if not is_submissao:
                return
                
        # O admin no grupo também é barrado (fora da via verde), para o painel não aparecer lá.
        if usuario and getattr(usuario, "id", None) == ADMIN_ID:
            if chat and chat.type != "private" and texto != "/limpar_teclado" and not is_submissao:
                if getattr(event, "text", None): logger.warning("🛡️ [Segurança Global] Comando bloqueado no grupo para evitar exposição visual.")
                return 

        return await handler(event, data)

# Nenhum teclado do painel (ReplyKeyboardMarkup) sai para fora do privado do admin.
# Age no envio, fechando qualquer brecha em grupos. Botões inline não são afetados.
class BloqueioTecladoForaDoPrivadoMiddleware:
    async def __call__(self, make_request, bot, method):
        try:
            markup = getattr(method, "reply_markup", None)
            destino = getattr(method, "chat_id", None)
            if isinstance(markup, types.ReplyKeyboardMarkup) and str(destino) != str(ADMIN_ID):
                method.reply_markup = None
                logger.warning(f"🛡️ [Trava de Teclado] Painel bloqueado fora do privado (chat {destino}).")
        except Exception:
            pass
        return await make_request(bot, method)

bot.session.middleware(BloqueioTecladoForaDoPrivadoMiddleware())


# A conta principal do Rafael banida (P412 e P413): o envio ao privado dele recusado pelo Telegram como conta
# desativada marca o banimento (conta_reserva), e o envio que passa tira a marca do bot. Decisão do Rafael:
# DECISOES.md, Monitor, deploy e servidor.
class ContaPrincipalBanidaMiddleware:
    def __init__(self):
        self.marcada = None

    async def __call__(self, make_request, bot, method):
        if str(getattr(method, "chat_id", None)) != str(ADMIN_ID):
            return await make_request(bot, method)
        try:
            resposta = await make_request(bot, method)
        except TelegramForbiddenError as erro:
            if conta_reserva.erro_de_conta_desativada(erro):
                conta_reserva.marcar_banida("bot")
                self.marcada = True
            raise
        if self.marcada is None:
            self.marcada = "bot" in conta_reserva.banida()
        if self.marcada:
            conta_reserva.desmarcar("bot")
            self.marcada = False
        return resposta


bot.session.middleware(ContaPrincipalBanidaMiddleware())


# Corte de tamanho: o Telegram recusa texto acima de 4096 caracteres (1024 em
# legenda), e a recusa derruba o handler inteiro. Há dezenas de listas montadas
# nos painéis; em vez de limitar cada uma, o corte é feito aqui, por onde passa
# toda chamada à API.
LIMITE_TEXTO_TELEGRAM = 4096
LIMITE_LEGENDA_TELEGRAM = 1024
AVISO_CORTE_TELEGRAM = "\n\n<i>… lista cortada: a mensagem passou do limite do Telegram.</i>"


def _cortar_para_telegram(conteudo, teto):
    """Corta preferindo o fim de uma linha, para não partir uma tag HTML ao meio.

    Cortar no meio de um <code> deixaria a tag aberta e o Telegram devolveria
    "can't parse entities" — trocaríamos um erro por outro. Como essas mensagens são
    listas linha a linha, recuar até a última quebra resolve. Se a quebra estiver
    cedo demais (jogaria fora mais da metade), corta no seco mesmo.
    """
    espaco = teto - len(AVISO_CORTE_TELEGRAM)
    pedaco = conteudo[:espaco]
    quebra = pedaco.rfind("\n")
    if quebra > espaco * 0.5:
        pedaco = pedaco[:quebra]
    return pedaco + AVISO_CORTE_TELEGRAM


class TruncarMensagemLongaMiddleware:
    async def __call__(self, make_request, bot, method):
        try:
            for campo, teto in (("text", LIMITE_TEXTO_TELEGRAM), ("caption", LIMITE_LEGENDA_TELEGRAM)):
                conteudo = getattr(method, campo, None)
                if isinstance(conteudo, str) and len(conteudo) > teto:
                    logger.warning(f"📏 [Trava de Tamanho] {type(method).__name__}.{campo} tinha "
                                   f"{len(conteudo)} caracteres (teto {teto}). Cortado antes do envio.")
                    setattr(method, campo, _cortar_para_telegram(conteudo, teto))
        except Exception:
            pass
        return await make_request(bot, method)


bot.session.middleware(TruncarMensagemLongaMiddleware())
# Por último: conta o pedido já como ele vai, para a parada do bot esperar por ele (esperar_os_envios_em_curso).
envios_a_caminho = envios_em_curso.EnviosEmCurso()
bot.session.middleware(envios_a_caminho)

# Ordem: o bloqueio de quem não é admin roda antes do cronômetro de inatividade.
dp.message.middleware(BloqueioAdminMiddleware())
dp.callback_query.middleware(BloqueioAdminMiddleware())
dp.message.middleware(InatividadeMiddleware())
dp.callback_query.middleware(InatividadeMiddleware())  # cliques também contam como atividade

# ==========================================
# Painel do Grupo Público e repostador
# ==========================================

@dp.message(F.text == "Grupo Público 📬", StateFilter("*"))
async def painel_submissoes(message: types.Message, state: FSMContext):
    """Painel do Grupo Público: moderador (escuta e publica), repostador e rotinas."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    logger.info("👥 Acessando Painel do Grupo Público e Repostador.")
    config = ler_submissao_config()
    status = "🟢 ATIVADO" if config.get("ativo") else "🔴 DESATIVADO"
    
    grupo_id = config.get("grupo_id")
    topico_escuta = config.get("topico_envio")
    topico_vitrine = config.get("topico_destino")

    cache_nomes = ler_cache_nomes_grupos()

    # Chaves dos tópicos no cache de nomes: "<grupo>_<tópico>".
    grupo_id_str = str(grupo_id) if grupo_id else ""

    # Tópico de escuta (onde os membros enviam)
    topico_escuta_str = str(topico_escuta) if topico_escuta else ""
    chave_escuta = f"{grupo_id_str}_{topico_escuta_str}"
    
    nome_escuta = (cache_nomes.get(chave_escuta)
                   or config.get("nome_topico_envio")
                   or "Tópico de Escuta")
    icone_escuta = "✅" if chave_escuta in cache_nomes else "⏳"
    
    if not topico_escuta_str:
        display_escuta = "    ❌ <i>Não definido</i>"
    else:
        display_escuta = f"    {icone_escuta} {nome_clicavel(nome_escuta, chave_escuta)} (<code>{chave_escuta}</code>)"

    # Tópico de postagem (onde o moderador publica)
    topico_vitrine_str = str(topico_vitrine) if topico_vitrine else ""
    chave_vitrine = f"{grupo_id_str}_{topico_vitrine_str}"
    
    nome_vitrine = (cache_nomes.get(chave_vitrine)
                    or config.get("nome_topico_destino")
                    or "Tópico de Postagem")
    icone_vitrine = "✅" if chave_vitrine in cache_nomes else "⏳"
    
    if not topico_vitrine_str:
        display_vitrine = "    ❌ <i>Não definido</i>"
    else:
        display_vitrine = f"    {icone_vitrine} {nome_clicavel(nome_vitrine, chave_vitrine)} (<code>{chave_vitrine}</code>)"

    # Tópicos que recebem as rotinas
    topicos_rotina = config.get("topicos_rotina", [])
    nomes_rotinas_salvos = config.get("nomes_topicos_rotina", {})

    def resolver_nome_topico(numero_topico):
        t_str = str(numero_topico)
        for chave in (f"{grupo_id_str}_{t_str}", f"{grupo_id_str}:{t_str}"):
            if cache_nomes.get(chave):
                return cache_nomes[chave], "✅"

        nome = nomes_rotinas_salvos.get(t_str)
        if nome:
            return nome, "✅"

        if topico_vitrine_str and t_str == topico_vitrine_str:
            return nome_vitrine, icone_vitrine
        if topico_escuta_str and t_str == topico_escuta_str:
            return nome_escuta, icone_escuta

        if t_str == "1":
            return "Geral", "✅"

        return f"Tópico {t_str}", "⏳"

    if topicos_rotina:
        lista_exibicao = []
        for t in topicos_rotina:
            id_completo_topico = f"{grupo_id_str}_{t}"
            nome_t, icone_t = resolver_nome_topico(t)
            lista_exibicao.append(f"    {icone_t} {nome_clicavel(nome_t, id_completo_topico)} (<code>{id_completo_topico}</code>)")
        display_rotinas = "\n" + "\n".join(lista_exibicao)
    else:
        display_rotinas = "\n    ✅ <i>Chat Geral (Padrão)</i>"

    # Repostador
    repost_status = "🔴 PAUSADO" if config.get("repost_pausado") else "🟢 ATIVADO"
    dias = config.get("repost_dias", 15)
    limite = rotulo_cota_de_config(config, "repost_limite_min", "repost_limite_max", "repost_limite")
    
    repost_origem = config.get("repost_origem")
    if repost_origem:
        repost_origem_base = str(repost_origem).split(":")[0].strip()
        nome_repost_origem = cache_nomes.get(repost_origem_base, str(repost_origem_base))
        icone_rep_orig = "✅" if repost_origem_base in cache_nomes else "⏳"
        display_repost_origem = f"    {icone_rep_orig} {nome_clicavel(nome_repost_origem, repost_origem)} (<code>{str(repost_origem).replace(':', '_')}</code>)"
    else:
        config_aut = db.ler_config("autorais_config", {})
        dest_aut = config_aut.get("destino", "Não definido")
        dest_aut_base = str(dest_aut).split(":")[0].strip()
        nome_aut = cache_nomes.get(dest_aut_base, str(dest_aut_base))
        icone_rep_orig = "✅" if dest_aut_base in cache_nomes else "⏳"
        display_repost_origem = f"    {icone_rep_orig} {nome_clicavel(nome_aut, dest_aut)} (<code>{str(dest_aut).replace(':', '_')}</code>) [Padrão]"

    # Destino do repostador: o configurado ou, sem ele, o tópico de postagem.
    repost_destino = config.get("repost_destino")
    if repost_destino:
        repost_dest_base = str(repost_destino).split(":")[0].strip()
        nome_repost_dest = cache_nomes.get(repost_dest_base, str(repost_dest_base))
        icone_rep_dest = "✅" if repost_dest_base in cache_nomes else "⏳"
        display_repost_destino = f"\n    {icone_rep_dest} {nome_clicavel(nome_repost_dest, repost_destino)} (<code>{str(repost_destino).replace(':', '_')}</code>)"
    else:
        display_repost_destino = f"\n{display_vitrine} [Padrão]"

    # Rotinas do Público
    dados_rotina = ler_config_rotina()
    status_rotinas = "🔴 PAUSADAS" if dados_rotina.get("pausado_publico") else "🟢 ATIVAS"

    texto = (
        "📬 <b>PAINEL DO GRUPO PÚBLICO</b>\n"
        "<i>Os três robôs que atuam no seu Supergrupo.</i>\n\n"

        f"⚙️ <b>ROBÔ MODERADOR</b>  ·  {status}\n"
        "<blockquote>"
        f"📥 <b>Escuta</b>\n{display_escuta}\n"
        f"📤 <b>Publica</b>\n{display_vitrine}"
        "</blockquote>\n\n"

        f"♻️ <b>ROBÔ REPOSTADOR</b>  ·  {repost_status}\n"
        "<blockquote>"
        f"📥 <b>Escuta</b>\n{display_repost_origem}\n"
        f"📤 <b>Publica</b>{display_repost_destino}\n"
        f"⏳ Oculto por <b>{dias} dias</b>  ·  📦 <b>{limite} vídeos/dia</b>"
        "</blockquote>\n\n"

        f"⏰ <b>ROTINAS DO GRUPO</b>  ·  {status_rotinas}\n"
        "<blockquote>"
        f"📢 <b>Publicando nos alvos</b>{display_rotinas}"
        "</blockquote>\n\n"

        "Escolha a ação desejada:"
    )
    
    teclado_pub = montar_teclado([
        [KeyboardButton(text="Configurações do Robô Moderador ⚙️")],
        [KeyboardButton(text="Configurações do Robô Repostador ♻️")],
        [KeyboardButton(text="⚙️ Automações do Grupo Público\u200b")],
        [KeyboardButton(text="Parceiros Afiliados 👥")],
        [KeyboardButton(text="Voltar aos Canais 🔙")]
    ])
    await message.answer(texto, reply_markup=teclado_pub, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.menu_principal)

# ==========================================
# Parceiros afiliados (multiusuário do Grupo Público)
# Cada parceiro reposta com as PRÓPRIAS credenciais, nos PRÓPRIOS canais. Os
# vídeos dele saem dos canais de origem dele; o que o dono reservou fica de fora.
# ==========================================
def ler_parceiros(apenas_ativos=False):
    """Parceiros cadastrados (só os ativos, se pedido), em ordem de cadastro."""
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
            sql = "SELECT * FROM parceiros"
            if apenas_ativos:
                sql += " WHERE ativo = 1"
            cursor.execute(sql + " ORDER BY id ASC")
            dados = [dict(l) for l in cursor.fetchall()]
        return dados
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao ler: {e}")
        return []

def salvar_parceiro(dados):
    """Cadastra o parceiro (nasce ativo) e devolve o novo ID, ou None."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute('''
                INSERT INTO parceiros (nome, app_id, app_secret, canal_origem, canal_destino,
                                       dias_atraso, limite_diario, ativo, data_cadastro, arroba)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            ''', (
                dados.get("nome"), dados.get("app_id"), dados.get("app_secret"),
                dados.get("canal_origem"), dados.get("canal_destino"),
                int(dados.get("dias_atraso", 30)), int(dados.get("limite_diario", 6)),
                datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"), dados.get("arroba") or ""
            ))
            conexao.commit()
            novo_id = cursor.lastrowid
        return novo_id
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao salvar: {e}")
        return None

def atualizar_parceiro(parceiro_id, campo, valor):
    """Atualiza UM campo. A lista branca impede injeção pelo nome da coluna."""
    if campo not in ("canal_origem", "canal_destino", "dias_atraso", "limite_diario", "ativo",
                     "origem_ok", "origem_erro", "janela_inicio", "janela_fim",
                     "limite_min", "limite_max", "arroba"):
        return False
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute(f"UPDATE parceiros SET {campo} = ? WHERE id = ?", (valor, int(parceiro_id)))
        return True
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao atualizar {campo}: {e}")
        return False

def excluir_parceiro(parceiro_id):
    """
    Remove o parceiro, a fila dele e os vídeos baixados (parceiros/<id>/, que contam
    no teto de disco de todos os parceiros). As RESERVAS são mantidas de propósito:
    vídeo já entregue a alguém nunca volta ao poço.
    """
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("DELETE FROM parceiros WHERE id = ?", (int(parceiro_id),))
            try:
                cursor.execute("DELETE FROM fila_parceiros WHERE parceiro_id = ?", (int(parceiro_id),))
            except sqlite3.OperationalError:
                pass   # a tabela só nasce na primeira captura de parceiro
        import shutil
        shutil.rmtree(os.path.join("parceiros", str(int(parceiro_id))), ignore_errors=True)
        return True
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao excluir: {e}")
        return False

def buscar_parceiro(parceiro_id):
    """O parceiro pelo ID, ou None."""
    for p in ler_parceiros():
        if str(p.get("id")) == str(parceiro_id):
            return p
    return None

# O @ do parceiro no Telegram: 4 a 32 letras, números ou "_", começando por letra.
_PADRAO_ARROBA = re.compile(r"^[A-Za-z][A-Za-z0-9_]{3,31}$")

def normalizar_arroba(texto):
    """
    "@joao_silva", "joao_silva" ou "t.me/joao_silva" viram "@joao_silva"; "-" vira ""
    (parceiro sem @). Devolve None quando o texto não é um @ válido.
    """
    valor = (texto or "").strip()
    if valor == "-":
        return ""
    valor = re.sub(r"^(?:https?://)?(?:www\.)?t(?:elegram)?\.me/", "", valor).lstrip("@").strip("/")
    return f"@{valor}" if _PADRAO_ARROBA.match(valor) else None

def destino_no_grupo_publico(destino):
    """O destino ("chat" ou "chat:tópico") fica no Grupo Público da submissão?"""
    grupo = ler_submissao_config().get("grupo_id")
    chat = str(destino or "").split(":")[0].strip()
    if not grupo or not chat:
        return False
    return chat.replace("-100", "", 1) == str(grupo).strip().replace("-100", "", 1)

def credito_do_parceiro(p):
    """
    O "👤 Vídeo enviado por" do parceiro, já pronto para o HTML: o @ cadastrado; sem ele,
    o @ público do canal de origem (no canal, o Telegram não diz quem postou); sem
    nenhum @, o nome do cadastro, como o membro sem @. Vazio = sem a linha.
    Decisão do Rafael: DECISOES.md, Parceiros.
    """
    arroba = (p.get("arroba") or "").strip() or arroba_do_grupo(p.get("canal_origem"))
    return arroba or html_escape((p.get("nome") or "").strip())

def legenda_do_parceiro(p, texto_ia, link_final):
    """
    A legenda do vídeo do parceiro. No Grupo Público, o padrão do grupo com "👤 Vídeo
    enviado por" (credito_do_parceiro) e o bloco da Shopee. Nos outros destinos, a
    legenda dos outros robôs; sem a IA, só o link de afiliado.
    Decisão do Rafael: DECISOES.md, Parceiros.
    """
    if destino_no_grupo_publico(p.get("canal_destino")):
        nome, hashtags = legendas.separar_nome_e_hashtags(texto_ia) if texto_ia else ("", "")
        return legendas.legenda_grupo_publico(credito_do_parceiro(p), nome,
                                              link_shopee=link_final, hashtags=hashtags)
    return legendas.legenda_da_ia(texto_ia, link_final) if texto_ia else link_final

def mascarar_segredo(valor):
    """Mostra só o começo e o fim da chave — nunca o segredo inteiro na tela."""
    v = str(valor or "")
    return f"{v[:4]}••••{v[-4:]}" if len(v) > 10 else "••••"

@dp.message(F.text == "Parceiros Afiliados 👥", StateFilter("*"))
async def painel_parceiros(message: types.Message, state: FSMContext):
    """Lista os parceiros com credencial mascarada, canais, atraso, cota, janela e acesso."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()

    parceiros = ler_parceiros()
    texto = "👥 <b>PARCEIROS AFILIADOS</b>\n<i>Afiliados que repostam com as próprias credenciais.</i>\n\n"

    captura_parada = captura_parada_motivo()
    if not parceiros:
        texto += "<i>Nenhum parceiro cadastrado ainda.</i>\n\n"
    else:
        for p in parceiros:
            status = "🟢" if p.get("ativo") else "⏸️"
            texto += (
                f"{status} <b>{p.get('nome')}</b>  ·  <code>#{p.get('id')}</code>\n"
                "<blockquote>"
                f"🔑 App ID: <code>{mascarar_segredo(p.get('app_id'))}</code>\n"
                f"📥 Origem: {rotulo_alvo(p.get('canal_origem'))}\n"
                f"📤 Destino: {rotulo_alvo(p.get('canal_destino'))}\n"
                f"⏳ Oculto por: <b>{p.get('dias_atraso')} dias</b>\n"
                f"📦 Cota Diária: <b>{rotulo_cota_parceiro(p)}</b>\n"
                f"🕒 Janela de Postagem: <b>{p.get('janela_inicio', 0) or 0}h às {p.get('janela_fim', 24) or 24}h</b>\n"
                + (f"🤖 Acesso à origem: ❌ {html_escape(captura_parada)}" if captura_parada else
                   f"🤖 Acesso à origem: {'✅ conectado' if p.get('origem_ok') else '⏳ aguardando entrada'}")
                + (f"\n<i>{p.get('origem_erro')}</i>" if p.get('origem_erro') and not p.get('origem_ok')
                   and not captura_parada else "")
                + "</blockquote>\n\n"
            )

    texto += "Escolha a ação desejada:"

    linhas = [[KeyboardButton(text="Cadastrar Parceiro ➕")]]
    if parceiros:
        linhas.append([KeyboardButton(text="Gerenciar Parceiro 🔧"), KeyboardButton(text="Remover Parceiro 🗑️")])
        linhas.append([KeyboardButton(text="Pausar Todos ⏸️"), KeyboardButton(text="Ativar Todos ▶️")])
        linhas.append([KeyboardButton(text="Excluir Todos 🗑️")])
    linhas.append([KeyboardButton(text="Voltar ao Painel Público 🔙")])

    await message.answer(texto, reply_markup=montar_teclado(linhas), parse_mode="HTML")

# ==========================================
# Motor de publicação dos parceiros
# Roda a cada 2 min. Cada parceiro tem credenciais, canal, atraso e cota
# próprios. Um disparo por ciclo, nunca em lote.
# ==========================================
TETO_DISCO_PARCEIROS_GB_PAINEL = 10  # o mesmo teto do espelhador_videos_autorais

def ler_fila_parceiro_pendente(parceiro_id):
    """Itens ainda não publicados do parceiro, da data-alvo mais antiga para a mais nova."""
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT * FROM fila_parceiros WHERE parceiro_id = ? AND processado = 0 ORDER BY data_alvo ASC",
                           (int(parceiro_id),))
            dados = [dict(l) for l in cursor.fetchall()]
        return dados
    except Exception:
        return []

def atualizar_item_fila_parceiro(id_unico, campo, valor):
    """Atualiza UM campo de um item da fila (lista branca de colunas)."""
    if campo not in ("horario_disparo", "processado", "data_postagem"):
        return
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute(f"UPDATE fila_parceiros SET {campo} = ? WHERE id_unico = ?", (valor, id_unico))
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao atualizar a fila: {e}")

def remover_item_fila_parceiro(id_unico, caminho=None):
    """Apaga o registro e o arquivo: espaço em disco é recurso escasso aqui."""
    if caminho and os.path.exists(caminho):
        try: os.remove(caminho)
        except Exception: pass
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("DELETE FROM fila_parceiros WHERE id_unico = ?", (id_unico,))
    except Exception:
        pass

def ler_fila_parceiro_por_dia_captura(parceiro_id):
    """
    Itens ainda SEM horário definido, agrupados por (dia de captura, data_alvo).

    A chave leva as duas datas porque o `dias_atraso` pode ter sido editado no
    meio do caminho: aí o mesmo dia de captura gera alvos diferentes, e cada
    alvo tem de ter a própria cota.
    """
    grupos = {}
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()

            # A tabela nasce no espelhador, na primeira captura de parceiro. Antes disso
            # ela não existe, o que é normal e não merece log a cada 2 minutos.
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fila_parceiros'")
            if not cursor.fetchone():
                return grupos

            cursor.execute(
                "SELECT * FROM fila_parceiros WHERE parceiro_id = ? AND processado = 0 "
                "AND (horario_disparo IS NULL OR horario_disparo = '')",
                (int(parceiro_id),)
            )
            for linha in cursor.fetchall():
                item = dict(linha)
                dia_captura = (item.get("data_captura") or "")[:10]
                if not dia_captura:
                    continue
                grupos.setdefault((dia_captura, item.get("data_alvo") or ""), []).append(item)
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao agrupar a fila por dia de captura: {e}")
    return grupos

async def fechar_dia_captura_parceiros(incluir_hoje=False):
    """
    Fecha o dia de captura: sorteia a cota do dia e apaga do disco o excedente na hora,
    em vez de esperar o D+X. Sem isso, um parceiro que captura 100 por dia com D+30
    acumularia 3.000 arquivos antes da primeira publicação e estouraria o teto de disco,
    que para a captura de TODOS os parceiros.

    Idempotente: o sorteio da cota e o de quais ficam são determinísticos, então rodar
    de novo no mesmo dia não apaga mais nada. Por isso pode rodar como recuperação a
    cada 2 minutos.

    incluir_hoje=False → fecha só os dias já vencidos (recuperação)
    incluir_hoje=True  → fecha também o dia corrente (cron das 23:55)
    """
    try:
        hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")

        # Fecha a fila de TODOS os parceiros, inclusive os pausados: quem está pausado não
        # captura mais, mas o que já entrou continua ocupando disco.
        for p in ler_parceiros():
            piso, topo = ler_faixa_limite(p)
            if piso <= 0:
                continue  # sem teto configurado: não há o que cortar

            grupos = ler_fila_parceiro_por_dia_captura(p.get("id"))
            for (dia_captura, data_alvo), itens in sorted(grupos.items()):
                if dia_captura > hoje_str:
                    continue
                if dia_captura == hoje_str and not incluir_hoje:
                    continue  # o dia ainda está correndo: só fecha às 23:55

                # A cota é a do dia da publicação, sorteada já aqui.
                cota = sortear_teto_do_dia(f"parceiro:{p.get('id')}",
                                           data_alvo or dia_captura, piso, topo)
                if cota <= 0 or len(itens) <= cota:
                    continue

                # Quais ficam é sorteio reprodutível: uma segunda passagem escolheria os mesmos.
                random.Random(f"parceiro:{p.get('id')}|{dia_captura}|selecao").shuffle(itens)
                excedente = itens[cota:]
                for item in excedente:
                    remover_item_fila_parceiro(item["id_unico"], item.get("caminho_video"))

                logger.info(f"🌙 [Parceiro {p.get('nome')}] Dia {dia_captura} fechado: "
                            f"{cota} de {len(itens)} vídeo(s) mantidos para {data_alvo}, "
                            f"{len(excedente)} apagado(s) do disco.")

    except Exception as e:
        logger.error(f"❌ [Parceiros] Falha no fechamento do dia de captura: {e}")
        registrar_erro_json(f"fechar_dia_captura_parceiros: {e}", origem="bot_mestre.py")

@registro_processos.anotar("bot_mestre", "fechamento do dia dos parceiros")
async def fechamento_do_dia_dos_parceiros():
    """
    O fechamento das 23:55, com o dia corrente. Só este fica no registro: a recuperação do
    motor dos parceiros, a cada 2 min, chama o fechamento direto, e a meta do checkup (1 por
    dia) seria cumprida por ela mesmo sem o das 23:55.
    """
    await fechar_dia_captura_parceiros(incluir_hoje=True)

async def motor_parceiros_step():
    """
    A cada 2 min, para cada parceiro ativo: agenda os vídeos do dia na janela dele, corta
    o excedente da cota e publica um vídeo vencido (link convertido com as credenciais
    dele, legenda da IA).
    """
    # Recuperação: se o serviço estava fora às 23:55, o dia vencido é fechado aqui.
    # Só mexe em dias encerrados, nunca no que ainda está correndo.
    await fechar_dia_captura_parceiros(incluir_hoje=False)

    try:
        agora = datetime.now(fuso_horario)
        hoje_str = agora.strftime("%Y-%m-%d")

        for p in ler_parceiros(apenas_ativos=True):
            pendentes = ler_fila_parceiro_pendente(p.get("id"))
            if not pendentes:
                continue

            # 1. Faxina e agendamento do dia
            desagendados = []
            for item in pendentes:
                if item.get("horario_disparo"):
                    continue
                alvo = item.get("data_alvo") or ""
                if alvo and alvo < (agora - timedelta(days=5)).strftime("%Y-%m-%d"):
                    remover_item_fila_parceiro(item["id_unico"], item.get("caminho_video"))
                    logger.info(f"🗑️ [Parceiro {p.get('nome')}] Vídeo vencido há mais de 5 dias, descartado.")
                    continue
                if alvo and alvo <= hoje_str:
                    desagendados.append(item)

            if desagendados:
                ocupados = [i.get("horario_disparo") for i in pendentes if i.get("horario_disparo")]
                # O descarte por idade acompanha o dias_atraso do parceiro.
                dias_atraso_p = int(p.get("dias_atraso", 30))
                # Janela de publicação própria do parceiro (0 a 24 = dia todo).
                janela_ini = int(p.get("janela_inicio", 0) or 0)
                janela_fim = int(p.get("janela_fim", 24) or 24)
                if janela_ini >= janela_fim:
                    janela_ini, janela_fim = 0, 24
                calcular_horarios_distribuicao(desagendados, {
                    "inicio": janela_ini, "fim": janela_fim, "modo": "aleatorio", "intervalo_dias": 1,
                    "espacamento_base_min": 10, "espacamento_variacao_min": 5,
                    "limite_dias_descarte": dias_atraso_p + 7, "horarios_ocupados": ocupados  # 7 dias de folga depois da data-alvo
                }, forcar=False)
                for item in desagendados:
                    if item.get("descartar_por_idade"):
                        remover_item_fila_parceiro(item["id_unico"], item.get("caminho_video"))
                        continue
                    atualizar_item_fila_parceiro(item["id_unico"], "horario_disparo", item.get("horario_disparo", ""))

            # 1.5. Teto diário: o corte é na publicação. Captura-se tudo; aqui sai quantos vão
            # ao ar por dia, e o excedente é apagado do disco junto com o registro.
            piso_p, topo_p = ler_faixa_limite(p)
            if piso_p > 0:
                agendados_p = [i for i in ler_fila_parceiro_pendente(p.get("id")) if i.get("horario_disparo")]
                # Semente com o ID do parceiro: cada um sorteia o seu número do dia.
                for item in aplicar_limite_diario_fila(agendados_p, piso_p, topo_p,
                                                       semente=f"parceiro:{p.get('id')}"):
                    remover_item_fila_parceiro(item["id_unico"], item.get("caminho_video"))
                    logger.info(f"✂️ [Parceiro {p.get('nome')}] Vídeo acima da faixa "
                                f"{piso_p}-{topo_p}/dia descartado.")

            # 2. Publicação: o primeiro vencido, um por ciclo
            agora_txt = agora.strftime("%Y-%m-%d %H:%M:%S")
            vencidos = [i for i in ler_fila_parceiro_pendente(p.get("id"))
                        if i.get("horario_disparo") and i["horario_disparo"] <= agora_txt]
            if not vencidos:
                continue

            item = sorted(vencidos, key=lambda i: i["horario_disparo"])[0]
            caminho = item.get("caminho_video")

            if not caminho or not os.path.exists(caminho):
                remover_item_fila_parceiro(item["id_unico"])
                logger.warning(f"⚠️ [Parceiro {p.get('nome')}] Arquivo sumiu do disco. Item removido.")
                continue

            # Link convertido com as credenciais DO PARCEIRO: a comissão é dele.
            link_final = await converter_link_shopee(
                item.get("link_original"), "parceiro",
                app_id=p.get("app_id"), app_secret=p.get("app_secret")
            )

            prompt = legendas.PROMPT_NOME_E_HASHTAGS
            texto_ia = await analisar_video_gemini(caminho, prompt)

            nome_produto = ""
            if texto_ia:
                nome_produto, _ = legendas.separar_nome_e_hashtags(texto_ia)
            legenda = legenda_do_parceiro(p, texto_ia, link_final)

            destino_raw = str(p.get("canal_destino") or "")
            chat_destino = destino_raw.split(":")[0].strip()
            thread = destino_raw.split(":")[1].strip() if ":" in destino_raw else None

            try:
                topico, medidas = int(thread) if thread else None, await videos.para_o_telegram(caminho)
                enviada = await mandar_ao_canal(
                    lambda: bot.send_video(chat_id=chat_destino, video=FSInputFile(caminho), caption=legenda, parse_mode="HTML",
                                           message_thread_id=topico, **medidas), chat_destino, legenda, topico)
                logger.info(f"✅ [Parceiro {p.get('nome')}] Vídeo publicado em {chat_destino}.")
                marcar_parceiro_postado(item["id_unico"], caminho, getattr(enviada, "message_id", None),
                                        nome_produto)
                registro_processos.registrar("bot_mestre", "postagem Parceiros", "postado", ok=True)
            except Exception as e:
                logger.error(f"❌ [Parceiro {p.get('nome')}] Falha ao publicar: {e}")
                registro_processos.registrar("bot_mestre", "postagem Parceiros", "falhou, adiada 30 min",
                                             type(e).__name__, ok=False)
                atualizar_item_fila_parceiro(
                    item["id_unico"], "horario_disparo",
                    (agora + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
                )

    except Exception as e:
        logger.error(f"❌ [Parceiros] Falha no motor de publicação: {e}")

# --- Parceiros: selecionar, editar, pausar e excluir ---
def interpretar_faixa_cota(texto):
    """
    Aceita "6" (número fixo) ou "4-8" (faixa). Devolve (piso, topo), ou None
    quando o texto não serve — quem chamou decide o que dizer ao usuário.
    """
    casou = re.match(r"^(\d{1,3})(?:\s*-\s*(\d{1,3}))?$", (texto or "").strip())
    if not casou:
        return None
    piso = int(casou.group(1))
    topo = int(casou.group(2)) if casou.group(2) else piso
    if piso < 1 or topo < piso:
        return None
    return piso, topo

def rotulo_cota(piso, topo):
    """Como uma cota aparece no painel: faixa com a média à vista, ou número fixo."""
    if topo > piso:
        return f"{piso} a {topo}/dia · média {round((piso + topo) / 2)}"
    return f"{piso}/dia (fixo)"

def rotulo_cota_de_config(config, chave_min, chave_max, chave_legado=None):
    """O rótulo pronto a partir da config, sem desempacotar tupla no meio da linha."""
    piso, topo = faixa_de_config(config, chave_min, chave_max, chave_legado)
    return rotulo_cota(piso, topo) if piso else "sem cota"

def texto_cota_por_dia(pergunta, nome, cota):
    """
    A pergunta da cota por dia (Faixa ou Fixo) com os exemplos de agora: a cota que está
    valendo e, do outro jeito, a última que o Rafael mandou (exemplos.py).
    """
    faixa, fixo = exemplos.faixa_e_fixo(nome, cota, "4-8", "6")
    menor, maior = exemplos.partes_da_faixa(faixa)
    return (f"{pergunta}\n\n"
            f"• Faixa: <code>{faixa}</code> — cada dia sorteia um número entre {menor} e {maior} "
            f"(média {exemplos.media(faixa)})\n"
            f"• Fixo: <code>{fixo}</code> — sempre {fixo} por dia\n\n"
            "<i>A faixa existe para a quantidade não ser sempre igual, que é o que denuncia robô.</i>")

def aviso_cota_invalida(nome, cota):
    faixa, fixo = exemplos.faixa_e_fixo(nome, cota, "4-8", "6")
    return f"⚠️ Envie um número (<code>{fixo}</code>) ou uma faixa (<code>{faixa}</code>)."

def cota_do_publico():
    return faixa_de_config(ler_submissao_config(), "repost_limite_min", "repost_limite_max", "repost_limite")

def cota_dos_autorais():
    return faixa_de_config(ler_autorais_config(), "limite_min", "limite_max", "limite_videos")

def exemplo_janela_parceiro(p):
    return exemplos.janela(f"parceiro_{p.get('id')}", p.get("janela_inicio", 0) or 0,
                           p.get("janela_fim", 24) or 24, "8-23")

DIAS_HISTORICO_PARCEIROS = 3   # publicados ficam na fila por 3 dias, só como registro


def marcar_parceiro_postado(id_unico, caminho, msg_id, nome_produto=""):
    """
    Publicado: apaga o vídeo do disco (espaço é recurso escasso) e guarda no registro
    a mensagem do destino e o nome do produto, para a fila mostrar o link do post.
    Os publicados com mais de DIAS_HISTORICO_PARCEIROS dias saem do banco.
    """
    if caminho and os.path.exists(caminho):
        try: os.remove(caminho)
        except Exception: pass
    agora = datetime.now(fuso_horario)
    limite = (agora - timedelta(days=DIAS_HISTORICO_PARCEIROS)).strftime("%Y-%m-%d")
    try:
        with db.conexao() as conexao:
            conexao.execute(
                "UPDATE fila_parceiros SET processado = 1, data_postagem = ?, msg_postada_id = ?, "
                "nome_produto = ?, caminho_video = '' WHERE id_unico = ?",
                (agora.strftime("%Y-%m-%d %H:%M:%S"), msg_id, nome_produto or "", id_unico))
            conexao.execute("DELETE FROM fila_parceiros WHERE processado = 1 AND data_postagem < ?", (limite,))
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao marcar o vídeo como publicado: {e}")


def ler_fila_parceiro_postados(parceiro_id, dia):
    """Publicados no dia (YYYY-MM-DD), para a fila mostrar o link do post no destino."""
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            linhas = conexao.execute(
                "SELECT * FROM fila_parceiros WHERE parceiro_id = ? AND processado = 1 AND data_postagem LIKE ? "
                "ORDER BY data_postagem ASC", (int(parceiro_id), f"{dia}%")).fetchall()
        return [dict(linha) for linha in linhas]
    except Exception:
        return []


def link_post_destino(destino, msg_id):
    """Link da mensagem publicada: t.me/c/<id>/<msg> (ID) ou t.me/<@>/<msg> (@)."""
    base = str(destino or "").split(":")[0].strip()
    if not msg_id or not base:
        return None
    if base.lstrip("-").isdigit():
        return f"https://t.me/c/{base.replace('-100', '', 1).lstrip('-')}/{msg_id}"
    if base.startswith("@"):
        return f"https://t.me/{base[1:]}/{msg_id}"
    return None


def rotulo_arroba_parceiro(p):
    """O @ na tela do parceiro: o cadastrado ou, sem ele, o que vai no crédito no lugar."""
    if (p.get("arroba") or "").strip():
        return p["arroba"]
    canal = arroba_do_grupo(p.get("canal_origem"))
    if canal:
        return f"não cadastrado (o crédito sai com {canal}, do canal de origem)"
    nome = credito_do_parceiro(p)
    return f"não cadastrado (o crédito sai com o nome: {nome})" if nome else "não cadastrado (sem a linha do crédito)"

def rotulo_cota_parceiro(p):
    """Como a cota do parceiro aparece no painel: faixa, número fixo ou sem teto."""
    piso, topo = ler_faixa_limite(p)
    if not piso:
        return "sem teto (publica tudo)"
    if topo > piso:
        hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
        sorteado = sortear_teto_do_dia(f"parceiro:{p.get('id')}", hoje_str, piso, topo)
        return f"{piso} a {topo} vídeos/dia · hoje {sorteado}"
    return f"{piso} vídeos/dia (fixo)"

def teclado_gerenciar_parceiro(p):
    acao = "Pausar Parceiro ⏸️" if p.get("ativo") else "Ativar Parceiro ▶️"
    return montar_teclado([
        [KeyboardButton(text=acao)],
        [KeyboardButton(text="Editar Origem 📥"), KeyboardButton(text="Editar Destino 📤")],
        [KeyboardButton(text="Editar Dias ⏳"), KeyboardButton(text="Editar Cota 📦")],
        [KeyboardButton(text="Editar Janela 🕒"), KeyboardButton(text="Editar @ do Parceiro 👤")],
        [KeyboardButton(text="Excluir Parceiro 🗑️")],
        [KeyboardButton(text="Voltar aos Parceiros 🔙")]
    ])

async def mostrar_parceiro(message, state: FSMContext, parceiro_id):
    """Tela de um parceiro, com os botões de gestão."""
    p = buscar_parceiro(parceiro_id)
    if not p:
        await message.answer("⚠️ Parceiro não encontrado.")
        await painel_parceiros(message, state)
        return

    await state.update_data(parceiro_id=p.get("id"))
    await state.set_state(SubmissaoAdminFluxo.parceiro_selecionar)

    status = "🟢 ATIVO" if p.get("ativo") else "⏸️ PAUSADO"
    await message.answer(
        f"🔧 <b>{p.get('nome')}</b>  ·  <code>#{p.get('id')}</code>  ·  {status}\n\n"
        "<blockquote>"
        f"🔑 App ID: <code>{mascarar_segredo(p.get('app_id'))}</code>\n"
        f"📥 Origem: {rotulo_alvo(p.get('canal_origem'))}\n"
        f"📤 Destino: {rotulo_alvo(p.get('canal_destino'))}\n"
        f"👤 @ no Telegram: {rotulo_arroba_parceiro(p)}\n"
        f"⏳ Oculto por: <b>{p.get('dias_atraso')} dias</b>\n"
        f"📦 Cota Diária: <b>{rotulo_cota_parceiro(p)}</b>\n"
        f"🕒 Janela de Postagem: <b>{p.get('janela_inicio', 0) or 0}h às {p.get('janela_fim', 24) or 24}h</b>\n"
        f"🤖 Acesso à origem: {'✅ conectado' if p.get('origem_ok') else '⏳ aguardando entrada'}"
        "</blockquote>\n\n"
        "Escolha a ação desejada:",
        parse_mode="HTML", reply_markup=teclado_gerenciar_parceiro(p)
    )

@dp.message(F.text == "Remover Parceiro 🗑️", StateFilter("*"))
async def pedir_id_remover_parceiro(message: types.Message, state: FSMContext):
    """
    Atalho do painel: escolher e excluir sem passar por Gerenciar.

    Reaproveita a mesma seleção por número e a MESMA tela de confirmação da
    exclusão que já existia lá dentro — só marca 'remover_direto' para saber
    que, assim que o número chegar, o destino é a confirmação e não o menu.
    """
    if message.from_user.id != ADMIN_ID: return
    parceiros = ler_parceiros()
    if not parceiros:
        await painel_parceiros(message, state); return

    lista = "\n".join(
        f"<b>{p.get('id')}</b> — {p.get('nome')} {'🟢' if p.get('ativo') else '⏸️'}"
        for p in parceiros
    )
    await message.answer(
        f"🗑️ <b>Qual parceiro você quer remover?</b>\n\n{lista}\n\n"
        "<i>Envie apenas o número correspondente. Ainda haverá uma confirmação.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(SubmissaoAdminFluxo.parceiro_selecionar)
    await state.update_data(parceiro_id=None, remover_direto=True)

@dp.message(F.text == "Gerenciar Parceiro 🔧", StateFilter("*"))
async def pedir_id_parceiro(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    parceiros = ler_parceiros()
    if not parceiros:
        await painel_parceiros(message, state); return

    lista = "\n".join(
        f"<b>{p.get('id')}</b> — {p.get('nome')} {'🟢' if p.get('ativo') else '⏸️'}"
        for p in parceiros
    )
    await message.answer(
        f"🔧 <b>Qual parceiro você quer gerenciar?</b>\n\n{lista}\n\n"
        "<i>Envie apenas o número correspondente.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(SubmissaoAdminFluxo.parceiro_selecionar)
    await state.update_data(parceiro_id=None)

@dp.message(SubmissaoAdminFluxo.parceiro_selecionar)
async def acoes_parceiro(message: types.Message, state: FSMContext):
    """Gerenciar parceiro: primeiro recebe o número; depois, a ação escolhida no menu."""
    if message.from_user.id != ADMIN_ID: return
    texto = (message.text or "").strip()

    if texto in ("Cancelar ❌", "Voltar aos Parceiros 🔙"):
        await painel_parceiros(message, state); return

    data = await state.get_data()
    pid = data.get("parceiro_id")

    # Ainda escolhendo pelo número.
    if not pid:
        if not texto.isdigit():
            await message.answer("⚠️ Envie apenas o <b>número</b> do parceiro.", parse_mode="HTML"); return

        # Veio pelo atalho "Remover Parceiro": vai direto à confirmação, a mesma tela
        # usada dentro de Gerenciar.
        if data.get("remover_direto"):
            alvo = buscar_parceiro(texto)
            if not alvo:
                await message.answer("⚠️ Parceiro não encontrado."); return
            await state.update_data(parceiro_id=alvo.get("id"), remover_direto=False)
            await state.set_state(SubmissaoAdminFluxo.parceiro_confirmar_exclusao)
            await message.answer(
                f"🗑️ <b>Excluir {alvo.get('nome')} (#{alvo.get('id')})?</b>\n\n"
                "• O cadastro e as credenciais serão apagados\n"
                "• A fila de vídeos dele será apagada\n"
                "• Os vídeos já reservados <b>não voltam</b> ao acervo\n\n"
                "<i>Esta ação não pode ser desfeita.</i>",
                parse_mode="HTML", reply_markup=teclado_confirmacao
            )
            return

        await mostrar_parceiro(message, state, texto); return

    p = buscar_parceiro(pid)
    if not p:
        await painel_parceiros(message, state); return

    if texto in ("Pausar Parceiro ⏸️", "Ativar Parceiro ▶️"):
        novo = 0 if p.get("ativo") else 1
        atualizar_parceiro(pid, "ativo", novo)
        estado = "ativado" if novo else "pausado"
        aviso = "A fila dele fica intacta: nada é publicado nem capturado." if not novo else "Voltou a capturar e publicar normalmente."
        await message.answer(f"✅ <b>{p.get('nome')}</b> foi <b>{estado}</b>.\n<i>{aviso}</i>", parse_mode="HTML")
        await mostrar_parceiro(message, state, pid); return

    # Cada campo traz a pergunta inteira: cota e janela precisam explicar o formato
    # aceito, o que não cabe numa frase genérica como "Envie o novo <campo>".
    mapa = {
        "Editar Origem 📥":  ("canal_origem",
            "✏️ Envie o novo <b>canal de ORIGEM</b> (de onde os vídeos são pegos):"),
        "Editar Destino 📤": ("canal_destino",
            "✏️ Envie o novo <b>canal de DESTINO</b> (onde o parceiro publica):"),
        "Editar Dias ⏳":     ("dias_atraso",
            "✏️ Envie o novo <b>número de dias de atraso</b> (D+X).\n\n"
            "<i>É quanto tempo o vídeo fica guardado antes de ser publicado.</i>"),
        "Editar Cota 📦":    ("cota",
            texto_cota_por_dia("Quantos vídeos por dia este parceiro pode publicar?",
                               f"parceiro_{pid}_cota", ler_faixa_limite(p))),
        "Editar @ do Parceiro 👤": ("arroba",
            "✏️ Envie o <b>@ do parceiro no Telegram</b> (ex.: <code>@joaosilva</code>).\n\n"
            "<i>Ele aparece em \"👤 Vídeo enviado por\" nos vídeos deste parceiro que vão para a "
            "Vídeos da Comunidade do Grupo Público. Envie <code>-</code> para tirar o @.</i>"),
        "Editar Janela 🕒":  ("janela",
            "Em que horário este parceiro pode publicar?\n\n"
            f"• Formato <code>Inicio-Fim</code> — Exemplo: <code>{exemplo_janela_parceiro(p)}</code>\n"
            "• <code>0-24</code> libera o dia inteiro\n\n"
            "<i>A captura continua 24h; só a publicação respeita a janela.</i>"),
    }
    if texto in mapa:
        campo, pergunta = mapa[texto]
        await state.update_data(campo_edicao=campo)
        await state.set_state(SubmissaoAdminFluxo.parceiro_editar_valor)
        await message.answer(pergunta, parse_mode="HTML", reply_markup=teclado_cancelar)
        return

    if texto == "Excluir Parceiro 🗑️":
        await state.set_state(SubmissaoAdminFluxo.parceiro_confirmar_exclusao)
        await message.answer(
            f"🗑️ <b>Excluir {p.get('nome')} (#{p.get('id')})?</b>\n\n"
            "• O cadastro e as credenciais serão apagados\n"
            "• A fila de vídeos dele será apagada\n"
            "• Os vídeos já reservados <b>não voltam</b> ao acervo\n\n"
            "<i>Esta ação não pode ser desfeita.</i>",
            parse_mode="HTML", reply_markup=teclado_confirmacao
        )
        return

    await message.answer("Use os botões abaixo para escolher a ação.")

@dp.message(SubmissaoAdminFluxo.parceiro_editar_valor)
async def salvar_edicao_parceiro(message: types.Message, state: FSMContext):
    """Grava o campo em edição do parceiro (origem, destino, dias, cota ou janela)."""
    if message.from_user.id != ADMIN_ID: return
    if message.text == "Cancelar ❌":
        data = await state.get_data()
        await mostrar_parceiro(message, state, data.get("parceiro_id")); return

    data = await state.get_data()
    pid, campo = data.get("parceiro_id"), data.get("campo_edicao")
    valor = (message.text or "").strip()

    if campo == "cota":
        # Uma pergunta, duas colunas: faixa "6-10" ou número fixo "6".
        casou = re.match(r"^(\d{1,3})(?:\s*-\s*(\d{1,3}))?$", valor)
        if not casou:
            await message.answer(aviso_cota_invalida(f"parceiro_{pid}_cota", ler_faixa_limite(buscar_parceiro(pid) or {})),
                                 parse_mode="HTML"); return
        piso = int(casou.group(1))
        topo = int(casou.group(2)) if casou.group(2) else piso
        if topo < piso:
            await message.answer("⚠️ O segundo número precisa ser maior que o primeiro.", parse_mode="HTML"); return
        if atualizar_parceiro(pid, "limite_min", piso) and atualizar_parceiro(pid, "limite_max", topo):
            # Zera o campo antigo para não sobrar duas fontes de verdade.
            atualizar_parceiro(pid, "limite_diario", 0)
            exemplos.lembrar_faixa(f"parceiro_{pid}_cota", piso, topo)
            logger.info(f"👥 [Parceiros] #{pid}: cota diária definida para {piso}-{topo}.")
            rotulo = f"{piso} a {topo} vídeos/dia" if topo > piso else f"{piso} vídeos/dia"
            await message.answer(f"✅ <b>Cota atualizada:</b> {rotulo}.", parse_mode="HTML")
        else:
            await message.answer("❌ Não foi possível atualizar.")
        await mostrar_parceiro(message, state, pid)
        return

    if campo == "janela":
        # Uma pergunta, duas colunas: janela_inicio e janela_fim de uma vez.
        casou = re.match(r"^(\d{1,2})\s*-\s*(\d{1,2})$", valor)
        if not casou:
            await message.answer("⚠️ Use o formato <code>Inicio-Fim</code>. Exemplo: "
                                 f"<code>{exemplo_janela_parceiro(buscar_parceiro(pid) or {})}</code>.", parse_mode="HTML"); return
        ini, fim = map(int, casou.groups())
        if ini >= fim or ini < 0 or fim > 24:
            await message.answer("⚠️ O início precisa ser menor que o fim, dentro de 0 a 24.", parse_mode="HTML"); return
        if atualizar_parceiro(pid, "janela_inicio", ini) and atualizar_parceiro(pid, "janela_fim", fim):
            exemplos.lembrar_janela(f"parceiro_{pid}", ini, fim)
            logger.info(f"👥 [Parceiros] #{pid}: janela de publicação definida para {ini}h-{fim}h.")
            await message.answer(f"✅ <b>Janela atualizada:</b> {ini}h às {fim}h.", parse_mode="HTML")
        else:
            await message.answer("❌ Não foi possível atualizar.")
        await mostrar_parceiro(message, state, pid)
        return

    if campo == "arroba":
        arroba = normalizar_arroba(valor)
        if arroba is None:
            await message.answer("⚠️ Esse @ não é válido. Envie no formato <code>@joaosilva</code> "
                                 "ou <code>-</code> para tirar.", parse_mode="HTML"); return
        if atualizar_parceiro(pid, "arroba", arroba):
            logger.info(f"👥 [Parceiros] #{pid}: @ {'definido' if arroba else 'removido'}.")
            await message.answer(f"✅ <b>@ atualizado:</b> {arroba or 'sem @'}.", parse_mode="HTML")
        else:
            await message.answer("❌ Não foi possível atualizar.")
        await mostrar_parceiro(message, state, pid)
        return

    if campo in ("dias_atraso", "limite_diario"):
        if not valor.isdigit():
            await message.answer("⚠️ Envie apenas números.", parse_mode="HTML"); return
        valor = int(valor)
    else:
        msg = await message.answer("⏳ <b>Validando canal...</b>", parse_mode="HTML")
        sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, valor)
        try: await msg.delete()
        except Exception: pass
        if sucesso:
            salvar_nome_grupo(str(id_final).split(":")[0], nome_chat)
            await message.answer(f"✅ Canal validado: <b>{nome_chat}</b>", parse_mode="HTML")
        else:
            id_final = valor
            await message.answer("⚠️ Canal não encontrado. O valor será salvo mesmo assim.", parse_mode="HTML")

        if campo == "canal_origem":
            # A ORIGEM é lida pelo userbot, que só entra sozinho por @username ou link de
            # convite: o formato digitado é preservado (o ID normalizado mataria a entrada
            # automática). O DESTINO é normalizado, porque quem publica é o bot, pelo ID.
            entra_sozinho = valor.startswith("@") or "t.me/" in valor
            valor = valor if entra_sozinho else str(id_final).split(":")[0]

            # Origem trocada: zera o status para o userbot testar o acesso de novo.
            atualizar_parceiro(pid, "origem_ok", 0)
            atualizar_parceiro(pid, "origem_erro", "")

            if not entra_sozinho:
                await message.answer(
                    "⚠️ <i>Esse formato não permite entrada automática. O userbot "
                    "precisa já estar no canal, senão o acesso trava em ⏳.</i>",
                    parse_mode="HTML"
                )
        else:
            valor = id_final

    if atualizar_parceiro(pid, campo, valor):
        logger.info(f"👥 [Parceiros] #{pid}: '{campo}' alterado para {valor}.")
        await message.answer("✅ <b>Atualizado com sucesso!</b>", parse_mode="HTML")
    else:
        await message.answer("❌ Não foi possível atualizar.")

    await mostrar_parceiro(message, state, pid)

@dp.message(SubmissaoAdminFluxo.parceiro_confirmar_exclusao)
async def confirmar_exclusao_parceiro(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    data = await state.get_data()
    pid = data.get("parceiro_id")

    if message.text != "Aprovar ✅":
        await message.answer("❌ Exclusão cancelada.")
        await mostrar_parceiro(message, state, pid); return

    p = buscar_parceiro(pid)
    nome = p.get("nome") if p else pid
    if excluir_parceiro(pid):
        logger.info(f"🗑️ [Parceiros] '{nome}' (#{pid}) excluído. Reservas mantidas.")
        await message.answer(f"🗑️ <b>{nome}</b> foi excluído.\n<i>As reservas dele seguem queimadas.</i>", parse_mode="HTML")
    else:
        await message.answer("❌ Não foi possível excluir.")

    await painel_parceiros(message, state)

@dp.message(F.text.in_(["Pausar Todos ⏸️", "Ativar Todos ▶️"]), StateFilter("*"))
async def alternar_todos_parceiros(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    novo = 0 if "Pausar" in message.text else 1
    for p in ler_parceiros():
        atualizar_parceiro(p.get("id"), "ativo", novo)
    estado = "pausados" if not novo else "ativados"
    await message.answer(f"✅ Todos os parceiros foram <b>{estado}</b>.", parse_mode="HTML")
    await painel_parceiros(message, state)

@dp.message(F.text == "Excluir Todos 🗑️", StateFilter("*"))
async def pedir_exclusao_total(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    total = len(ler_parceiros())
    if not total:
        await painel_parceiros(message, state); return
    await state.set_state(SubmissaoAdminFluxo.parceiro_confirmar_exclusao_total)
    await message.answer(
        f"🗑️ <b>Excluir TODOS os {total} parceiros?</b>\n\n"
        "Cadastros, credenciais e filas serão apagados.\n"
        "As reservas de vídeo <b>não voltam</b> ao acervo.\n\n"
        "<i>Esta ação não pode ser desfeita.</i>",
        parse_mode="HTML", reply_markup=teclado_confirmacao
    )

@dp.message(SubmissaoAdminFluxo.parceiro_confirmar_exclusao_total)
async def confirmar_exclusao_total(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    if message.text != "Aprovar ✅":
        await message.answer("❌ Exclusão cancelada.")
        await painel_parceiros(message, state); return

    total = 0
    for p in ler_parceiros():
        if excluir_parceiro(p.get("id")): total += 1
    logger.warning(f"🗑️ [Parceiros] {total} parceiro(s) excluído(s) em massa.")
    await message.answer(f"🗑️ <b>{total} parceiro(s) excluído(s).</b>", parse_mode="HTML")
    await painel_parceiros(message, state)

# --- Cadastro de parceiro: 7 passos + confirmação ---
teclado_wizard_nav = montar_teclado([[KeyboardButton(text="Voltar ⬅️"), KeyboardButton(text="Cancelar ❌")]])

# Link real, usado só para provar que as credenciais funcionam.
LINK_TESTE_SHOPEE = "https://shopee.com.br/product/366207309/22648772967"

async def testar_credenciais_shopee(app_id, app_secret):
    """
    Prova de verdade: tenta gerar um link de afiliado com as chaves do parceiro.
    Regex não serve aqui — um ID inventado passaria. Só a API sabe se é válido.
    """
    try:
        return await testar_chaves_afiliado(
            LINK_TESTE_SHOPEE, app_id, app_secret
        )
    except Exception as e:
        logger.error(f"❌ [Parceiros] Erro ao testar credenciais: {e}")
        return False, str(e)

async def voltar_passo_parceiro(message, state: FSMContext, destino):
    """Mostra a pergunta do passo do cadastro, sem perder o que já foi digitado."""
    passos = {
        "nome":       ("👤 <b>PASSO 1 de 8 — Nome do parceiro</b>\n\nComo você quer identificar este afiliado? (ex: <i>João Silva</i>)", SubmissaoAdminFluxo.parceiro_nome),
        "arroba":     ("📣 <b>PASSO 2 de 8 — @ do parceiro no Telegram</b>\n\nEnvie o @ dele (ex: <code>@joaosilva</code>). Ele aparece em \"👤 Vídeo enviado por\" nos vídeos deste parceiro que vão para a Vídeos da Comunidade do Grupo Público.\n<i>Sem @? Envie <code>-</code>: o crédito sai com o @ do canal de origem, se ele for público, ou com o nome do parceiro.</i>", SubmissaoAdminFluxo.parceiro_arroba),
        "app_id":     ("🔑 <b>PASSO 3 de 8 — App ID da Shopee</b>\n\nCole o <b>App ID</b> da conta de afiliado deste parceiro.", SubmissaoAdminFluxo.parceiro_app_id),
        "app_secret": ("🔐 <b>PASSO 4 de 8 — App Secret</b>\n\nCole o <b>App Secret</b> deste parceiro.\n<i>⚠️ Dado sensível: apague a mensagem do chat depois de enviar.</i>", SubmissaoAdminFluxo.parceiro_app_secret),
        "origem":     ("📥 <b>PASSO 5 de 8 — Canal de ORIGEM</b>\n\nDe onde este parceiro vai pegar os vídeos?\nEnvie o <b>ID, @username ou link</b> do canal.", SubmissaoAdminFluxo.parceiro_origem),
        "destino":    ("📤 <b>PASSO 6 de 8 — Canal de DESTINO</b>\n\nOnde este parceiro vai publicar os vídeos?", SubmissaoAdminFluxo.parceiro_destino),
        "dias":       ("⏳ <b>PASSO 7 de 8 — Dias de atraso (D+X)</b>\n\nQuantos dias o vídeo fica guardado antes de ser repostado?\n<i>Envie apenas o número. Exemplo: " + exemplos.exemplo("parceiro_novo_dias", 30) + "</i>", SubmissaoAdminFluxo.parceiro_dias),
    }
    texto, novo_estado = passos[destino]
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_wizard_nav)
    await state.set_state(novo_estado)
@dp.message(F.text == "Cadastrar Parceiro ➕", StateFilter("*"))
async def parceiro_passo_nome(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await voltar_passo_parceiro(message, state, "nome")

@dp.message(SubmissaoAdminFluxo.parceiro_nome)
async def parceiro_receber_nome(message: types.Message, state: FSMContext):
    if message.text in ("Cancelar ❌", "Voltar ⬅️"):
        await painel_parceiros(message, state); return

    nome = (message.text or "").strip()
    if len(nome) < 2:
        await message.answer("⚠️ O nome precisa ter pelo menos 2 caracteres. Tente de novo:", parse_mode="HTML"); return

    await state.update_data(nome=nome)
    await voltar_passo_parceiro(message, state, "arroba")

@dp.message(SubmissaoAdminFluxo.parceiro_arroba)
async def parceiro_receber_arroba(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "nome"); return

    arroba = normalizar_arroba(message.text)
    if arroba is None:
        await message.answer(
            "⚠️ Esse @ não é válido. Envie no formato <code>@joaosilva</code> ou <code>-</code> se ele não tiver.",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    await state.update_data(arroba=arroba)
    await voltar_passo_parceiro(message, state, "app_id")

@dp.message(SubmissaoAdminFluxo.parceiro_app_id)
async def parceiro_receber_app_id(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "arroba"); return

    app_id = (message.text or "").strip()
    # Checagem barata de formato. A prova real vem no passo seguinte, contra a API.
    if not app_id.isdigit() or len(app_id) < 6:
        await message.answer(
            "❌ <b>App ID inválido.</b>\n\n"
            "O App ID da Shopee é <b>só números</b> e tem pelo menos 6 dígitos.\n"
            "<i>Confira no painel de afiliado e envie de novo:</i>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    await state.update_data(app_id=app_id)
    await voltar_passo_parceiro(message, state, "app_secret")

@dp.message(SubmissaoAdminFluxo.parceiro_app_secret)
async def parceiro_receber_secret(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "app_id"); return

    app_secret = (message.text or "").strip()
    if len(app_secret) < 16 or " " in app_secret:
        await message.answer(
            "❌ <b>App Secret inválido.</b>\n\n"
            "O Secret é uma sequência longa, sem espaços.\n"
            "<i>Confira e envie de novo:</i>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    # Caractere invisível derruba a assinatura SHA256 sem dar pista (copiar de print ou
    # de painel web traz espaço não-quebrável e afins). Barra aqui.
    if not app_secret.isascii() or not app_secret.isalnum():
        estranhos = [c for c in app_secret if not c.isascii() or not c.isalnum()]
        await message.answer(
            "❌ <b>O Secret veio com caractere estranho.</b>\n\n"
            f"Encontrei: <code>{' '.join(f'U+{ord(c):04X}' for c in estranhos[:5])}</code>\n\n"
            "Isso costuma acontecer quando o Secret é copiado de uma imagem ou "
            "de um painel que insere espaço invisível.\n"
            "<i>Copie de novo pelo botão de cópia do painel da Shopee e cole aqui:</i>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    data = await state.get_data()
    msg = await message.answer("🔍 <b>Testando as credenciais na API da Shopee...</b>", parse_mode="HTML")
    valido, motivo = await testar_credenciais_shopee(data.get("app_id"), app_secret)
    try: await msg.delete()
    except Exception: pass

    if not valido:
        dica = ""
        if "signature" in motivo.lower():
            dica = (
                "\n<b>O que isso significa:</b> a Shopee recalculou a assinatura "
                "com o Secret que ela tem guardado para esse App ID e deu diferente.\n"
                "• O par não é da mesma conta, ou\n"
                "• Falta ou sobra um caractere no Secret\n"
                "<i>Confira o 0 (zero) contra o O (letra) — é onde o erro mora.</i>\n"
            )
        await message.answer(
            "❌ <b>As credenciais foram recusadas pela Shopee.</b>\n\n"
            f"<b>Resposta da API:</b> <code>{motivo}</code>\n"
            f"{dica}\n"
            "<i>Envie o Secret novamente ou toque em Voltar ⬅️ para corrigir o App ID:</i>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    await message.answer("✅ <b>Credenciais válidas!</b> Link de teste gerado com sucesso.", parse_mode="HTML")
    await state.update_data(app_secret=app_secret)
    await voltar_passo_parceiro(message, state, "origem")

@dp.message(SubmissaoAdminFluxo.parceiro_origem)
async def parceiro_receber_origem(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "app_secret"); return

    entrada = (message.text or "").strip()

    msg = await message.answer("⏳ <b>Validando canal de origem...</b>", parse_mode="HTML")
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, entrada)
    try: await msg.delete()
    except Exception: pass

    if not sucesso:
        await message.answer(
            "❌ <b>Canal não encontrado.</b>\n\n"
            "Aceito qualquer um destes formatos:\n"
            "• <b>@usuariodocanal</b>\n"
            "• <b>t.me/+AbCdEf...</b> — link de convite\n"
            "• <b>link do Telegram Web</b>\n"
            "• <b>ID numérico</b> — ex: <code>-1001234567890</code>\n\n"
            "<i>Confira o endereço e tente de novo:</i>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    salvar_nome_grupo(str(id_final).split(":")[0], nome_chat)

    # O userbot só entra sozinho por @username ou link de convite; com ID numérico ele
    # precisa já ser membro. Em vez de bloquear, guarda o ID e avisa: o painel mostra
    # "aguardando entrada" enquanto o acesso não existir.
    entra_sozinho = entrada.startswith("@") or "t.me/" in entrada
    valor_salvo = entrada if entra_sozinho else str(id_final).split(":")[0]

    aviso = "" if entra_sozinho else (
        "\n\n⚠️ <i>Esse formato não permite entrada automática. O userbot precisa "
        "já estar no canal. Se não estiver, adicione ele na mão — ou refaça este "
        "passo com o @username ou o link de convite.</i>"
    )

    await message.answer(f"✅ Origem validada: <b>{nome_chat}</b>{aviso}", parse_mode="HTML")
    await state.update_data(canal_origem=valor_salvo)
    await voltar_passo_parceiro(message, state, "destino")

@dp.message(SubmissaoAdminFluxo.parceiro_destino)
async def parceiro_receber_destino(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "origem"); return

    msg = await message.answer("⏳ <b>Validando canal de destino...</b>", parse_mode="HTML")
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, (message.text or "").strip())
    try: await msg.delete()
    except Exception: pass

    if not sucesso:
        await message.answer(
            "❌ <b>Canal não encontrado.</b>\n\n"
            "O bot precisa <b>ser administrador</b> do canal para publicar nele.\n\n"
            "• Adicione o bot como admin e tente de novo\n"
            "• Ou envie outro <b>@username, ID ou link</b>",
            parse_mode="HTML", reply_markup=teclado_wizard_nav
        )
        return

    salvar_nome_grupo(str(id_final).split(":")[0], nome_chat)
    await message.answer(f"✅ Destino validado: <b>{nome_clicavel(nome_chat, id_final)}</b>", parse_mode="HTML")
    await state.update_data(canal_destino=id_final)
    await voltar_passo_parceiro(message, state, "dias")

@dp.message(SubmissaoAdminFluxo.parceiro_dias)
async def parceiro_receber_dias(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "destino"); return

    valor = (message.text or "").strip()
    if not valor.isdigit() or not (0 <= int(valor) <= 365):
        await message.answer(f"⚠️ Envie um número entre <b>0 e 365</b>. Exemplo: <b>{exemplos.exemplo('parceiro_novo_dias', 30)}</b>",
                             parse_mode="HTML", reply_markup=teclado_wizard_nav); return

    await state.update_data(dias_atraso=int(valor))
    await message.answer(
        "📦 <b>PASSO 8 de 8 — Cota diária</b>\n\n"
        "Quantos vídeos por dia este parceiro pode publicar?\n"
        f"<i>Envie apenas o número. Exemplo: {exemplos.exemplo('parceiro_novo_cota', 6)}</i>",
        parse_mode="HTML", reply_markup=teclado_wizard_nav
    )
    await state.set_state(SubmissaoAdminFluxo.parceiro_limite)

@dp.message(SubmissaoAdminFluxo.parceiro_limite)
async def parceiro_receber_limite(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await painel_parceiros(message, state); return
    if message.text == "Voltar ⬅️":
        await voltar_passo_parceiro(message, state, "dias"); return

    valor = (message.text or "").strip()
    if not valor.isdigit() or not (1 <= int(valor) <= 100):
        await message.answer(f"⚠️ Envie um número entre <b>1 e 100</b>. Exemplo: <b>{exemplos.exemplo('parceiro_novo_cota', 6)}</b>",
                             parse_mode="HTML", reply_markup=teclado_wizard_nav); return

    await state.update_data(limite_diario=int(valor))
    d = await state.get_data()

    await message.answer(
        "📋 <b>CONFIRA O CADASTRO</b>\n\n"
        f"👤 <b>Nome:</b> {d.get('nome')}\n"
        f"📣 <b>@ no Telegram:</b> {d.get('arroba') or 'sem @'}\n"
        f"🔑 <b>App ID:</b> <code>{mascarar_segredo(d.get('app_id'))}</code>  ✅ testado\n"
        f"🔐 <b>Secret:</b> <code>{mascarar_segredo(d.get('app_secret'))}</code>  ✅ testado\n"
        f"📥 <b>Origem:</b> {rotulo_alvo(d.get('canal_origem'))}\n"
        f"📤 <b>Destino:</b> {rotulo_alvo(d.get('canal_destino'))}\n"
        f"⏳ <b>Atraso:</b> D+{d.get('dias_atraso')}\n"
        f"📦 <b>Cota:</b> {d.get('limite_diario')} vídeos/dia\n\n"
        "<i>O parceiro nasce ativo: o userbot tenta entrar no canal de origem e a captura começa quando o acesso der certo.</i>",
        parse_mode="HTML", reply_markup=teclado_confirmacao
    )
    await state.set_state(SubmissaoAdminFluxo.parceiro_confirmar)

@dp.message(SubmissaoAdminFluxo.parceiro_confirmar)
async def parceiro_confirmar_cadastro(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("❌ Cadastro cancelado. Nada foi salvo.")
        await painel_parceiros(message, state); return

    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em <b>Aprovar ✅</b> ou <b>Cancelar ❌</b>.", parse_mode="HTML"); return

    d = await state.get_data()
    novo_id = salvar_parceiro(d)

    if novo_id:
        exemplos.lembrar("parceiro_novo_dias", d.get("dias_atraso"))
        exemplos.lembrar("parceiro_novo_cota", d.get("limite_diario"))
        logger.info(f"👥 [Parceiros] '{d.get('nome')}' cadastrado com o ID {novo_id}.")
        await message.answer(f"✅ <b>Parceiro cadastrado!</b>\n{d.get('nome')} recebeu o ID <code>#{novo_id}</code>.", parse_mode="HTML")
    else:
        await message.answer("❌ Não foi possível salvar. Verifique o log.")

    await painel_parceiros(message, state)

@dp.message(F.text == "Voltar ao Painel Público 🔙", StateFilter("*"))
async def voltar_painel_publico_repost(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await painel_submissoes(message, state)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text == "Configurações do Robô Moderador ⚙️")
async def submenu_robo_moderador(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("⚙️ Acessando submenu de Configurações do Robô Moderador...")

    config = ler_submissao_config()
    status = "🟢 ATIVADO" if config.get("ativo") else "🔴 PAUSADO"
    texto_botao_moderador = "Pausar Robô Moderador ⏸️" if config.get("ativo") else "Retomar Robô Moderador ▶️"

    teclado_mod = montar_teclado([
        [KeyboardButton(text="Definir Tópicos de Moderação 💬")],
        [KeyboardButton(text=texto_botao_moderador)],
        [KeyboardButton(text="Voltar ao Painel Público 🔙")]
    ])

    texto = (
        "⚙️ <b>Configurações do Robô Moderador</b>\n\n"
        f"📊 <b>Status Atual:</b> {status}\n\n"
        "Aqui você liga ou desliga a moderação automática de vídeos e define "
        "os Tópicos que o robô deve escutar e usar para publicar.\n\n"
        "Escolha a ação desejada:"
    )

    await message.answer(texto, reply_markup=teclado_mod, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.menu_principal)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text == "Configurações do Robô Repostador ♻️")
async def submenu_regras_repost_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("♻️ Acessando submenu do Robô Repostador do Grupo Público...")

    config = ler_submissao_config()
    status = "🔴 PAUSADO" if config.get("repost_pausado") else "🟢 ATIVADO"
    texto_repostagem = "Retomar Repostagem ▶️" if config.get("repost_pausado") else "Pausar Repostagem ⏸️"

    teclado = montar_teclado([
        [KeyboardButton(text="Editar Escutando (Público) 📥"), KeyboardButton(text="Editar Postando (Público) 📤")],
        [KeyboardButton(text="Editar Dias (Público) ⏳"), KeyboardButton(text="Editar Limite (Público) 📦")],
        [KeyboardButton(text=texto_repostagem)],
        [KeyboardButton(text="Voltar ao Painel Público 🔙")]
    ])

    texto = (
        "♻️ <b>Configurações do Robô Repostador</b>\n\n"
        f"📊 <b>Status Atual:</b> {status}\n"
        f"⏳ Oculto por: <b>{config.get('repost_dias', 15)} dias</b>\n"
        f"📦 Cota Diária: <b>{rotulo_cota_de_config(config, 'repost_limite_min', 'repost_limite_max', 'repost_limite')}</b>\n\n"
        "Aqui você define de onde os vídeos são puxados, para onde vão, as regras de tempo "
        "e o cota diária — além de pausar ou retomar o robô.\n\n"
        "Escolha a ação desejada:"
    )
    await message.answer(texto, reply_markup=teclado, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.menu_principal)

@dp.message(F.text == "Editar Postando (Público) 📤", StateFilter("*"))
async def pedir_destino_repost_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await message.answer(
        "Envie o <b>ID Numérico, @username ou Link do Telegram Web</b> do canal/tópico de DESTINO para onde o robô vai enviar as repostagens:\n"
        "<i>(Se você não definir, ele continuará postando no Tópico de Postagem por padrão)</i>",
        parse_mode="HTML", 
        reply_markup=teclado_cancelar
    )
    await state.set_state(SubmissaoAdminFluxo.aguardando_repost_destino)

@dp.message(SubmissaoAdminFluxo.aguardando_repost_destino)
async def salvar_destino_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
        
    novo_valor = message.text.strip()
    msg_status = await message.answer("⏳ <b>Validando canal de destino...</b>", parse_mode="HTML")
    
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, novo_valor)
    await msg_status.delete()

    if sucesso:
        await message.answer(f"✅ Destino validado e encontrado: <b>{nome_chat}</b>", parse_mode="HTML")
        salvar_nome_grupo(str(id_final).split(":")[0], nome_chat)
    else:
        import re
        id_final = novo_valor
        if "t.me/c/" in novo_valor:
            so_num = re.search(r't\.me/c/(\d+)', novo_valor)
            if so_num: id_final = f"-100{so_num.group(1)}"
        elif "web.telegram.org" in novo_valor:
             so_num = re.search(r'-(\d+)', novo_valor)
             if so_num: id_final = f"-100{so_num.group(1)}"
        await message.answer("⚠️ <b>Aviso:</b> O bot não conseguiu encontrar este canal na base de dados. O ID será salvo mesmo assim.", parse_mode="HTML")

    await pedir_confirmacao_destino(message, state, "repost_destino", "Destino do Repost", id_final, nome_chat if sucesso else None)

# Confirmação de troca de destino/origem: campos que mudam PARA ONDE o conteúdo vai
# nunca são salvos direto; o admin vê o "antes → depois" e aprova.
def rotulo_alvo(valor):
    """O ID salvo com o nome do canal, quando conhecido."""
    if not valor:
        return "<i>não definido (usando o padrão)</i>"
    base = str(valor).split(":")[0].strip()
    nome = ler_cache_nomes_grupos().get(base)
    return f"<b>{nome_clicavel(nome, valor)}</b> (<code>{str(valor).replace(':', '_')}</code>)" if nome else f"<code>{str(valor).replace(':', '_')}</code>"

async def pedir_confirmacao_destino(message, state: FSMContext, chave, rotulo, id_novo, nome_novo=None):
    """Mostra o antes e o depois de origem/destino do repostador e espera a aprovação."""
    config = ler_submissao_config()
    valor_atual = config.get(chave)

    if str(valor_atual) == str(id_novo):
        await message.answer(f"ℹ️ <b>{rotulo}</b> já estava definido com esse valor. Nada foi alterado.", parse_mode="HTML")
        await submenu_regras_repost_publico(message, state)
        return

    if nome_novo:
        salvar_nome_grupo(str(id_novo).split(":")[0], nome_novo)

    await state.update_data(destino_chave=chave, destino_rotulo=rotulo, destino_id_novo=id_novo)
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_destino)

    await message.answer(
        f"⚠️ <b>Confirmar alteração do {rotulo}?</b>\n\n"
        f"📍 <b>Antes:</b> {rotulo_alvo(valor_atual)}\n"
        f"📍 <b>Depois:</b> {rotulo_alvo(id_novo)}\n\n"
        "<i>Isto muda para onde o conteúdo é enviado. Confirme para aplicar.</i>",
        parse_mode="HTML",
        reply_markup=teclado_confirmacao
    )

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_destino)
async def confirmar_troca_destino(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return

    if message.text == "Cancelar ❌":
        await message.answer("❌ Alteração cancelada. Nada foi modificado.")
        await state.set_state(SubmissaoAdminFluxo.menu_principal)
        await submenu_regras_repost_publico(message, state)
        return

    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em <b>Aprovar ✅</b> ou <b>Cancelar ❌</b>.", parse_mode="HTML")
        return

    data = await state.get_data()
    chave = data.get("destino_chave")
    rotulo = data.get("destino_rotulo", "Destino")
    id_novo = data.get("destino_id_novo")

    config = ler_submissao_config()
    valor_antigo = config.get(chave)
    config[chave] = id_novo
    salvar_submissao_config(config)

    logger.info(f"✅ Painel Público: '{chave}' alterado de {valor_antigo} para {id_novo}.")

    await message.answer(
        f"✅ <b>{rotulo} atualizado com sucesso!</b>\n\n"
        f"📍 <b>Antes:</b> {rotulo_alvo(valor_antigo)}\n"
        f"📍 <b>Agora:</b> {rotulo_alvo(id_novo)}",
        parse_mode="HTML"
    )
    await state.set_state(SubmissaoAdminFluxo.menu_principal)
    await submenu_regras_repost_publico(message, state)

@dp.message(F.text == "Editar Escutando (Público) 📥", StateFilter("*"))
async def pedir_origem_repost_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await message.answer(
        "Envie o <b>ID Numérico, @username ou Link do Telegram Web</b> do canal de ORIGEM de onde o robô vai puxar os vídeos para postar no Grupo Público:\n"
        "<i>(Se você não definir, ele continuará pegando do destino dos Vídeos Autorais)</i>", 
        parse_mode="HTML", 
        reply_markup=teclado_cancelar
    )
    await state.set_state(SubmissaoAdminFluxo.aguardando_repost_origem)

@dp.message(SubmissaoAdminFluxo.aguardando_repost_origem)
async def salvar_origem_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
        
    novo_valor = message.text.strip()
    msg_status = await message.answer("⏳ <b>Validando canal de origem...</b>", parse_mode="HTML")
    
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, novo_valor)
    await msg_status.delete()

    if sucesso:
        await message.answer(f"✅ Origem validada e encontrada: <b>{nome_clicavel(nome_chat, id_final)}</b>", parse_mode="HTML")
        salvar_nome_grupo(str(id_final), nome_chat)
    else:
        import re
        id_final = novo_valor
        if "t.me/c/" in novo_valor:
            so_num = re.search(r't\.me/c/(\d+)', novo_valor)
            if so_num: id_final = f"-100{so_num.group(1)}"
        elif "web.telegram.org" in novo_valor:
             so_num = re.search(r'-(\d+)', novo_valor)
             if so_num: id_final = f"-100{so_num.group(1)}"
        await message.answer("⚠️ <b>Aviso:</b> O bot não conseguiu encontrar este canal na base de dados. O ID será salvo mesmo assim.", parse_mode="HTML")

    await pedir_confirmacao_destino(message, state, "repost_origem", "Origem do Repost", id_final, nome_chat if sucesso else None)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text == "Status do Robô ⏸️")
async def submenu_status_robo_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("⏸️ Acessando submenu de Status do Robô do Grupo Público...")
    config = ler_submissao_config()
    texto_repostagem = "Retomar Repostagem ▶️" if config.get("repost_pausado") else "Pausar Repostagem ⏸️"

    teclado_submenu_pausa = montar_teclado([
        [KeyboardButton(text=texto_repostagem)],
        [KeyboardButton(text="Voltar ao Painel Público 🔙")]
    ])
    await message.answer("⏸️ <b>Controle de Pausa do Repostador</b>\nSelecione a ação:", reply_markup=teclado_submenu_pausa, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.menu_principal)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text.in_(["Pausar Repostagem ⏸️", "Retomar Repostagem ▶️"]))
async def pedir_confirmacao_repostagem_publico(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_repost_pub=acao)

    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)

    texto = f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> a repostagem automática para o Grupo Público?"
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_pausa_repost)

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_pausa_repost)
async def processar_pausa_repostagem_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Ação cancelada.")
        await submenu_regras_repost_publico(message, state) 
        return
    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    config = ler_submissao_config()
    data = await state.get_data()
    acao = data.get("acao_repost_pub")
    
    config["repost_pausado"] = (acao == "pausar")
    salvar_submissao_config(config)

    status = "PAUSADA 🔴" if config["repost_pausado"] else "RETOMADA 🟢"
    logger.info(f"⚙️ Status da repostagem pública alterado para: {status}")
    await message.answer(f"✅ A repostagem automática para o Público foi <b>{status}</b>.", parse_mode="HTML")
    await submenu_regras_repost_publico(message, state)

@dp.message(F.text == "Editar Dias (Público) ⏳", StateFilter("*"))
async def pedir_dias_repost_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    dias = ler_submissao_config().get("repost_dias", 15)
    await message.answer(f"Por quantos <b>dias</b> o vídeo deve ficar arquivado antes de ir para o Grupo Público? (Ex: {dias})",
                         parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(SubmissaoAdminFluxo.aguardando_repost_dias)

@dp.message(SubmissaoAdminFluxo.aguardando_repost_dias)
async def confirmar_dias_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
    if not message.text.isdigit():
        await message.answer("⚠️ Envie apenas números inteiros.", reply_markup=teclado_cancelar)
        return
    novo_valor = int(message.text)
    await state.update_data(novo_valor_dias_pub=novo_valor)
    
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(f"Tem certeza que deseja configurar o atraso para <b>{novo_valor} dias</b>?", parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_repost_dias)

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_repost_dias)
async def processar_dias_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    novo_valor = data.get("novo_valor_dias_pub")
    
    config = ler_submissao_config()
    config["repost_dias"] = novo_valor
    salvar_submissao_config(config)
    
    logger.info(f"✅ Dias de atraso do repost público atualizados para: {novo_valor}")
    await message.answer(f"✅ <b>Tempo de Atraso Atualizado!</b>\nOs vídeos irão para o Grupo Público após {novo_valor} dias da captura original.", parse_mode="HTML")
    await submenu_regras_repost_publico(message, state)

@dp.message(F.text == "Editar Limite (Público) 📦", StateFilter("*"))
async def pedir_limite_repost_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await message.answer(
        texto_cota_por_dia("Quantos vídeos por dia no Grupo Público?", "publico_cota", cota_do_publico()),
        parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(SubmissaoAdminFluxo.aguardando_repost_limite)

@dp.message(SubmissaoAdminFluxo.aguardando_repost_limite)
async def confirmar_limite_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
    faixa = interpretar_faixa_cota(message.text)
    if not faixa:
        await message.answer(aviso_cota_invalida("publico_cota", cota_do_publico()), parse_mode="HTML",
                             reply_markup=teclado_cancelar)
        return

    piso, topo = faixa
    await state.update_data(novo_valor_limite_pub=piso, novo_valor_limite_pub_max=topo)
    
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(f"Tem certeza que deseja definir a cota diária para <b>{rotulo_cota(piso, topo)}</b>?", parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_repost_limite)

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_repost_limite)
async def processar_limite_repost_publico(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_repost_publico(message, state)
        return
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    piso = data.get("novo_valor_limite_pub")
    topo = data.get("novo_valor_limite_pub_max", piso)
    
    config = ler_submissao_config()
    config["repost_limite_min"] = piso
    config["repost_limite_max"] = topo
    # Mantém o campo antigo alinhado, para qualquer leitor que ainda o consulte.
    config["repost_limite"] = piso
    salvar_submissao_config(config)
    exemplos.lembrar_faixa("publico_cota", piso, topo)
    
    logger.info(f"✅ Cota do repost público atualizada para: {piso}-{topo}")
    await message.answer(f"✅ <b>Cota Diária Atualizada!</b>\nO robô enviará <b>{rotulo_cota(piso, topo)}</b> ao Grupo Público.", parse_mode="HTML")
    await submenu_regras_repost_publico(message, state)

# Quando o motor do Grupo Público avisou, por vídeo, que o arquivo ainda não estava no
# disco (o aviso se repete no máximo a cada 6 h).
_avisos_sem_arquivo_publico = {}

async def motor_repost_publico_step():
    """
    Repostador do Grupo Público, a cada 2 min: agenda os vídeos com data-alvo hoje
    na janela, apaga os vencidos e publica um vídeo por ciclo a partir do arquivo que
    o Correio Público (userbot) baixou.
    """
    try:
        config = ler_submissao_config()
        if not config.get("ativo") or config.get("repost_pausado", False):
            return
            
        grupo_id, topico_destino = destino_do_repost(config)
        if not grupo_id:
            return

        # Janela de postagem do repostador.
        janela_inicio = int(config.get("repost_inicio", 10))
        janela_fim = int(config.get("repost_fim", 20))

        agora = datetime.now(fuso_horario)
        hoje_str = agora.strftime("%Y-%m-%d")

        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()

            # 1. Agenda os vídeos de hoje e apaga os vencidos (como no loop dos Autorais).
            cursor.execute("SELECT * FROM fila_publico WHERE processado = 0")
            pendentes = [dict(linha) for linha in cursor.fetchall()]

            itens_desagendados = []
            houve_limpeza = False

            # Tolerância para item que JÁ tem horário: a cada falha ele é adiado 30 min, então
            # sem um limite ficaria em retry eterno. Dois dias bastam para uma falha passageira.
            DIAS_TOLERANCIA_PUBLICO = 2
            limite_encalhe = (agora - timedelta(days=DIAS_TOLERANCIA_PUBLICO)).strftime("%Y-%m-%d")

            for item in pendentes:
                data_alvo = item.get("data_alvo") or ""

                # Passou da tolerância desde a data-alvo: perde a validade e sai da fila.
                if data_alvo and data_alvo < limite_encalhe:
                    cursor.execute("DELETE FROM fila_publico WHERE id_unico = ?", (item["id_unico"],))
                    houve_limpeza = True
                    logger.info(f"🧹 [Auto-Limpeza] Vídeo do Público encalhado desde {data_alvo} removido da fila.")
                    continue

                if item.get("horario_disparo"):
                    continue

                # Data-alvo passou sem horário (robô fora do ar): o vídeo perde a validade, sem
                # avalanche de posts atrasados.
                if data_alvo and data_alvo < hoje_str:
                    cursor.execute("DELETE FROM fila_publico WHERE id_unico = ?", (item["id_unico"],))
                    houve_limpeza = True
                    logger.info(f"🧹 [Auto-Limpeza] Vídeo do Público vencido ({data_alvo}) removido da fila.")
                    continue

                # Data-alvo hoje: entra no agendamento.
                if data_alvo == hoje_str:
                    itens_desagendados.append(item)

            if houve_limpeza:
                conexao.commit()

            if itens_desagendados:
                dias_publico = int(config.get("repost_dias", 15))

                config_fila = {
                    "inicio": janela_inicio,
                    "fim": janela_fim,
                    "modo": "aleatorio",  # Vídeos do Público misturam-se naturalmente
                    "intervalo_dias": 1,  # a data_alvo já tem o atraso; 1 só faz o motor espalhar pela janela
                    # Piso de segurança, não intervalo padrão: com poucos vídeos o motor divide a
                    # janela e espalha pelo dia. O piso só age em volume alto.
                    "espacamento_base_min": 15,
                    "espacamento_variacao_min": 6,
                    "limite_dias_descarte": dias_publico + 7  # 7 dias de folga depois da data-alvo
                }

                logger.info(f"⚙️ [Motor Público] Acionando Motor Central para {len(itens_desagendados)} vídeos de hoje...")
                calcular_horarios_distribuicao(itens_desagendados, config_fila, forcar=False)

                for item in itens_desagendados:
                    if item.get("descartar_por_idade"):
                        cursor.execute("DELETE FROM fila_publico WHERE id_unico = ?", (item["id_unico"],))
                        continue
                    cursor.execute("UPDATE fila_publico SET horario_disparo = ? WHERE id_unico = ?",
                                   (item.get("horario_disparo", ""), item["id_unico"]))
                conexao.commit()

            # 2. Publica, no horário sorteado.
            # Com repost_via_userbot = True na submissao_config, este motor não publica (o envio
            # voltaria para o userbot). O padrão é o bot publicar, creditando o perfil na legenda.
            if config.get("repost_via_userbot", False):
                return

            # Fora da janela nada sai: item atrasado de ontem não pode sair de madrugada.
            if not (janela_inicio <= agora.hour < janela_fim):
                return

            cursor.execute('''
                SELECT * FROM fila_publico
                WHERE processado = 0
                AND horario_disparo IS NOT NULL
                AND horario_disparo != ''
                AND horario_disparo <= ?
                ORDER BY horario_disparo ASC LIMIT 1
            ''', (agora.strftime("%Y-%m-%d %H:%M:%S"),))

            video_alvo = cursor.fetchone()

            if video_alvo:
                id_unico = video_alvo["id_unico"]
                legenda_original = video_alvo["legenda"] or ""
                caminho = dict(video_alvo).get("caminho_arquivo") or ""

                # Quem baixa o arquivo é o userbot (Correio Público, no espelhador): o canal de
                # origem não é nosso e o bot não consegue lê-lo. Aqui o bot só publica do disco.
                if not caminho or not os.path.exists(caminho):
                    # Repete a cada 10 min enquanto o Correio não baixa: o aviso sai uma vez a cada
                    # 6 h por vídeo, e as outras voltas ficam no DEBUG.
                    ultimo_aviso = _avisos_sem_arquivo_publico.get(id_unico)
                    if not ultimo_aviso or agora - ultimo_aviso >= timedelta(hours=6):
                        _avisos_sem_arquivo_publico[id_unico] = agora
                        logger.warning(f"⏳ [Motor Público] Vídeo {id_unico} ainda sem arquivo no disco. "
                                       "O correio do userbot não baixou. Nova tentativa a cada 10 min.")
                    else:
                        logger.debug(f"⏳ [Motor Público] Vídeo {id_unico} continua sem arquivo no disco.")
                    cursor.execute(
                        "UPDATE fila_publico SET horario_disparo = ? WHERE id_unico = ?",
                        ((agora + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"), id_unico)
                    )
                    conexao.commit()
                elif os.path.getsize(caminho) > LIMITE_UPLOAD_BOT_MB * 1024 * 1024:
                    # Rede de segurança: o Correio já barra arquivo grande antes de baixar; se um
                    # escapar, sai da fila em vez de ser recusado para sempre.
                    logger.warning(f"🚫 [Motor Público] Vídeo {id_unico} tem "
                                   f"{os.path.getsize(caminho) / (1024**2):.1f} MB, acima do teto de "
                                   f"{LIMITE_UPLOAD_BOT_MB} MB da Bot API. Item descartado.")
                    cursor.execute("DELETE FROM fila_publico WHERE id_unico = ?", (id_unico,))
                    conexao.commit()
                    try: os.remove(caminho)
                    except Exception: pass
                else:
                    logger.info("🚀 [Motor Público] Vídeo elegível detetado. A iniciar a repostagem...")
                    import re

                    link_shopee = await link_do_repost_publico(legenda_original)

                    match_item = re.search(r'📦\s*Item:\s*([^\n<]+)', legenda_original)
                    nome_produto = match_item.group(1).strip() if match_item else "Produto Exclusivo"

                    user_mention = await obter_credito_repost()

                    legenda_final = legenda_repost_publico(user_mention, nome_produto, link_shopee, legenda_original)

                    # Última checagem da pausa: o config lido no topo pode ter até 2 minutos, e o
                    # upload ainda leva alguns segundos.
                    config_agora = ler_submissao_config()
                    if not config_agora.get("ativo") or config_agora.get("repost_pausado", False):
                        logger.info("⏸️ [Motor Público] Pausa detetada. Publicação abortada.")
                        return

                    try:
                        # O message_id da mensagem publicada monta o link "(Destino)" no relatório.
                        topico, medidas = int(topico_destino) if topico_destino else None, await videos.para_o_telegram(caminho)
                        msg_publicada = await mandar_ao_canal(
                            lambda: bot.send_video(chat_id=grupo_id, video=FSInputFile(caminho), caption=legenda_final,
                                                   parse_mode="HTML", message_thread_id=topico, **medidas),
                            grupo_id, legenda_final, topico)
                        logger.info(f"✅ [Motor Público] Vídeo '{nome_produto}' publicado no Grupo Público.")

                        # O vídeo já está no grupo: se o processado = 1 não gravar, o ciclo seguinte
                        # escolhe o MESMO item e publica de novo ("database is locked" é comum). Por isso
                        # insiste.
                        marcou = False
                        for tentativa in range(1, 7):
                            try:
                                cursor.execute(
                                    "UPDATE fila_publico SET processado = 1, data_postagem = ?, horario_disparo = ?, msg_postada_id = ? WHERE id_unico = ?",
                                    (agora.strftime("%Y-%m-%d %H:%M:%S"), agora.strftime("%Y-%m-%d %H:%M:%S"),
                                     getattr(msg_publicada, "message_id", None), id_unico)
                                )
                                conexao.commit()
                                marcou = True
                                break
                            except Exception as erro_marca:
                                logger.warning(f"⏳ [Motor Público] Tentativa {tentativa}/6 de marcar {id_unico} "
                                               f"como postado falhou: {erro_marca}")
                                await asyncio.sleep(2 * tentativa)

                        if not marcou:
                            # Não deu para registrar. Apaga o arquivo: sem ele, os ciclos seguintes caem
                            # na trava "sem arquivo" (adiam o item) em vez de publicar o vídeo de novo.
                            # O item sai da fila pela tolerância de dias. Melhor um vídeo preso na
                            # fila do que vinte cópias no grupo.
                            try: os.remove(caminho)
                            except Exception: pass
                            logger.error(f"🛑 [Motor Público] {id_unico} foi PUBLICADO mas não foi possível marcar "
                                         "no banco. Arquivo apagado para não republicar. Verifique o SQLite.")
                            registro_processos.registrar("bot_mestre", "postagem Grupo Público",
                                                         "postado sem marcar no banco", ok=False)
                            return

                        registrar_ultimo_post(grupo_id, "video")  # para a intercalação
                        registro_processos.registrar("bot_mestre", "postagem Grupo Público", "postado", ok=True)

                        # O arquivo cumpriu o papel: sai do disco na hora.
                        try: os.remove(caminho)
                        except Exception: pass

                    except Exception as e:
                        logger.error(f"❌ [Motor Público] Falha ao publicar: {e} "
                                     f"| destino={grupo_id!r} topico={topico_destino!r} arquivo={caminho!r}")
                        # Falhou: adia 30 min em vez de deixar o item parado no topo da fila.
                        cursor.execute(
                            "UPDATE fila_publico SET horario_disparo = ? WHERE id_unico = ?",
                            ((agora + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"), id_unico)
                        )
                        conexao.commit()
                        registro_processos.registrar("bot_mestre", "postagem Grupo Público", "falhou, adiada 30 min",
                                                     type(e).__name__, ok=False)
        
    except Exception as e:
        logger.error(f"❌ [Motor Público] Erro estrutural crítico: {e}")
        registro_processos.registrar("bot_mestre", "postagem Grupo Público", "erro no motor", type(e).__name__, ok=False)

# Motor do repostador do Grupo Público: a cada 2 minutos.
scheduler.add_job(motor_repost_publico_step, 'interval', minutes=2, id='motor_repost_publico_loop', replace_existing=True)

# ----------------------------------
# Vídeos Autorais (painel; o robô é o espelhador_videos_autorais)
# ----------------------------------
def ler_autorais_config():
    """autorais_config com o padrão para o que faltar (o robô é o espelhador_videos_autorais)."""
    padrao = {
        "origem": -1003673555953, 
        "origem_topico": None, 
        "destino": "@videos_autorais", 
        "dias_retorno": 15, 
        "limite_videos": 5,
        "inicio": 10,  # janela de postagem: abertura
        "fim": 20,  # janela de postagem: fechamento
        "pausar_repostagem": False,
        "pausar_robo_completo": False
    }
    return db.ler_config("autorais_config", padrao, arquivo_legado="autorais_config.json")

def salvar_autorais_config(dados):
    db.salvar_config("autorais_config", dados)

teclado_menu_autorais = montar_teclado([
    [KeyboardButton(text="Editar Origem 📥"), KeyboardButton(text="Editar Destino 📤")],
    [KeyboardButton(text="Regras de Repostagem ♻️"), KeyboardButton(text="Status do Robô ⏸️")],
    # As contas e os bloqueados só servem a este robô (captura dos Autorais e dos
    # parceiros). Decisão do Rafael: DECISOES.md, Vídeos Autorais e contas do pool.
    [KeyboardButton(text="Contas 👥")],
    [KeyboardButton(text="Voltar aos Canais 🔙")]
])

teclado_submenu_retorno = montar_teclado([
    [KeyboardButton(text="Editar Dias ⏳"), KeyboardButton(text="Editar Limite 📦")],
    [KeyboardButton(text="Janela de Horário ⏰")],
    [KeyboardButton(text="Voltar ao Menu Autorais 🔙")]
])

def calcular_dias_restantes_autorais():
    """Dias até a data-alvo mais próxima da fila de retorno; None se já chegou ou não há fila."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT MIN(data_alvo) FROM fila_autorais")
            resultado = cursor.fetchone()

        if resultado and resultado[0]:
            data_alvo_str = resultado[0]
            
            hoje = datetime.now(fuso_horario).date()
            data_alvo = datetime.strptime(data_alvo_str, "%Y-%m-%d").date()

            dias_restantes = (data_alvo - hoje).days
            
            if dias_restantes > 0:
                return dias_restantes
        return None
    except Exception as e:
        logger.error(f"❌ Erro ao calcular dias para repostagem: {e}")
        return None

@dp.message(F.text == "Vídeos Autorais 🎥", StateFilter("*"))
async def painel_autorais(message: types.Message, state: FSMContext):
    """
    Painel dos Vídeos Autorais: status, origem, destino, contas de plantão e regras do retorno.
    """
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    logger.info("🎥 Acessando painel visual do Bot Vídeos Autorais...")
    config = ler_autorais_config()
    
    origem = config.get("origem", "Não definida")
    topico = config.get("origem_topico")

    # O ID pode vir com tópico ("-100123:1"): separa para não imprimir ":1:1" e para
    # o cache achar o nome.
    if isinstance(origem, str) and ":" in origem:
        _partes_origem = origem.split(":")
        origem = _partes_origem[0].strip()
        if len(_partes_origem) > 1 and _partes_origem[1].strip().isdigit() and not topico:
            topico = int(_partes_origem[1].strip())

    topico_str = f"_{topico}" if topico else ""
    destino = config.get("destino", "Não definido")
    destino_topico_str = ""
    if isinstance(destino, str) and ":" in destino:
        _partes_destino = destino.split(":")
        destino = _partes_destino[0].strip()
        if len(_partes_destino) > 1 and _partes_destino[1].strip().isdigit():
            destino_topico_str = f"_{_partes_destino[1].strip()}"
    dias_retorno = config.get("dias_retorno", 15)
    limite_videos = rotulo_cota_de_config(config, "limite_min", "limite_max", "limite_videos")
    janela_inicio = config.get("inicio", 10)
    janela_fim = config.get("fim", 20)
    
    pausar_repost = config.get("pausar_repostagem", False)
    pausar_robo = config.get("pausar_robo_completo", False)
    
    status_robo = "🔴 Pausado" if pausar_robo else "🟢 Ativo"
    status_repost = "🔴 Pausada" if pausar_repost else "🟢 Ativa"
    
    # Contagem regressiva até o primeiro retorno (só com a repostagem ativa).
    texto_contagem = ""
    if not pausar_repost:
        dias_restantes = calcular_dias_restantes_autorais()
        if dias_restantes:
            texto_contagem = f"⏳ <i>Faltam {dias_restantes} dias para iniciar a repostagem.</i>\n"

    cache_nomes = ler_cache_nomes_grupos()

    # Origem: nome pelo cache, pelo Telegram ou pelo status do Espião.
    nome_origem = str(origem)
    icone_origem = "⏳"
    
    if str(origem) != "Não definida":
        if str(origem) in cache_nomes:
            nome_origem = f"{nome_clicavel(cache_nomes[str(origem)], f'{origem}{topico_str}')} (<code>{origem}{topico_str}</code>)"
            icone_origem = "✅"
        else:
            try:
                chat_obj = await bot.get_chat(origem)
                nome = chat_obj.title or chat_obj.full_name
                nome_origem = f"{nome_clicavel(nome, f'{origem}{topico_str}')} (<code>{origem}{topico_str}</code>)"
                salvar_nome_grupo(str(origem), nome)
                icone_origem = "✅"
            except Exception:
                nome_encontrado_no_espiao = False
                try:
                    dados_espiao = ler_alvos_espiao()
                    status_alvos = dados_espiao.get("status_alvos", {})
                    for alvo_id, dados_alvo in status_alvos.items():
                            if str(dados_alvo.get("id")) == str(origem) or str(dados_alvo.get("id")).replace("-100", "") == str(origem).replace("-100", ""):
                                nome = dados_alvo.get("nome", "Desconhecido")
                                nome_origem = f"{nome_clicavel(nome, f'{origem}{topico_str}')} (<code>{origem}{topico_str}</code>)"
                                salvar_nome_grupo(str(origem), nome)
                                icone_origem = "✅"
                                nome_encontrado_no_espiao = True
                                break
                except Exception: pass

                if not nome_encontrado_no_espiao:
                    nome_origem = f"<code>{origem}{topico_str}</code> - <i>Aguardando leitura do Userbot...</i>"
                    icone_origem = "⏳"
                
    # Destino
    nome_destino = str(destino)
    icone_destino = "⏳"
    if str(destino) != "Não definido":
        if str(destino) in cache_nomes:
            nome_destino = f"{nome_clicavel(cache_nomes[str(destino)], f'{destino}{destino_topico_str}')} (<code>{destino}{destino_topico_str}</code>)"
            icone_destino = "✅"
        else:
            try:
                chat_obj = await bot.get_chat(destino)
                nome = chat_obj.title or chat_obj.full_name
                nome_destino = f"{nome_clicavel(nome, f'{destino}{destino_topico_str}')} (<code>{destino}{destino_topico_str}</code>)"
                salvar_nome_grupo(str(destino), nome)
                icone_destino = "✅"
            except Exception:
                nome_destino = f"<code>{destino}{destino_topico_str}</code> - <i>Acesso Negado</i>"
                icone_destino = "❌"
    
    # Contas de plantão, lidas do pool_contas. Sem conta no pool, o painel mostra o
    # aviso e segue.
    try:
        if pool_contas.listar_contas():
            _espelho = pool_contas.obter_conta_da_funcao(pool_contas.FUNCAO_ESPELHO)
            _rodizio = [pool_contas.nome_da_conta(c) for c in pool_contas.obter_contas_repostagem()]
            texto_plantao = (
                f"<b>- Contas (detalhes em Contas 👥):</b>\n"
                f"    🎯 Captura: <b>{html_escape(pool_contas.nome_da_conta(_espelho)) if _espelho else '⚠️ nenhuma conta (captura parada)'}</b>\n"
                f"    🔁 Repostagem: <b>{html_escape(', '.join(_rodizio)) if _rodizio else '⚠️ nenhuma conta (parada)'}</b>\n\n"
            )
        else:
            texto_plantao = "<b>- Contas de plantão:</b>\n    👤 <i>sessão fixa (nenhuma conta no pool)</i>\n\n"
    except Exception as e_pool:
        logger.error(f"❌ Não consegui ler o pool de contas: {e_pool}")
        texto_plantao = "<b>- Contas de plantão:</b>\n    ⚠️ <i>pool indisponível</i>\n\n"

    
    # Texto do painel
    texto = (
        "🎥 <b>Painel do Bot Vídeos Autorais</b>\n\n"
        f"<b>- Status Geral:</b>\n"
        f"    🤖 Robô Completo: <b>{status_robo}</b>\n"
        f"    ♻️ Repostagem: <b>{status_repost}</b>\n\n"
        f"<b>- Origem atual:</b>\n"
        f"    {icone_origem} {nome_origem}\n\n"
        f"<b>- Destino atual:</b>\n"
        f"    {icone_destino} {nome_destino}\n\n"
        f"{texto_plantao}"
        f"♻️ <b>Regras de Repostagem:</b>\n"
        f"⏳ Oculto por: <b>{dias_retorno} dias</b>\n"
        f"📦 Cota Diária: <b>{limite_videos}</b>\n"
        f"⏰ Janela de Postagem: <b>{janela_inicio}h às {janela_fim}h</b>\n"
        f"{texto_contagem}\n"
        "O robô Espelhador Isolado fará a escuta e o envio em tempo real baseando-se estritamente nestes valores.\n\n"
        "Escolha o que deseja alterar:"
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_menu_autorais)
    await state.set_state(AutoraisFluxo.menu_principal)

# ==========================================================================
# Painel de Contas (Vídeos Autorais → Contas 👥)
# --------------------------------------------------------------------------
# Quem captura e quem reposta, sem abrir o terminal. A regra mora no
# pool_contas.py (e a das pessoas bloqueadas no blacklist_captura.py); aqui é só
# tela. O robô dos Autorais lê os postos de 10 em 10 min.
#
# Mesmo padrão dos outros painéis (Parceiros): lista numerada no texto, botões no
# teclado de baixo, número digitado para escolher e confirmação antes de excluir.
# Decisão do Rafael: DECISOES.md, Vídeos Autorais e contas do pool.
#
# Captura: uma conta. Repostagem: rodízio com todas as contas aptas, menos a da
# captura (que nunca reposta).
# ==========================================================================

class ContasFluxo(StatesGroup):
    painel = State()                 # lista das contas
    escolhendo_conta = State()       # esperando o número (gerenciar ou remover)
    conta = State()                  # tela de uma conta (conta_id nos dados)
    confirmando_exclusao = State()
    aguardando_convite = State()     # link de convite do grupo de origem
    aguardando_papel = State()       # fim do cadastro: captura ou repostagem
    aguardando_nome = State()        # nome novo da conta no painel
    aguardando_situacao = State()    # banida ou saiu, marcada à mão
    bloqueados = State()             # lista de pessoas bloqueadas
    aguardando_bloqueio = State()    # @, ID ou link de quem bloquear
    aguardando_alcance = State()     # onde o bloqueio vale
    aguardando_desbloqueio = State()

BOTAO_CAPTURA = "Usar na Captura 🎯"
BOTAO_REPOSTAGEM = "Usar na Repostagem 🔁"
_PAPEL_DO_BOTAO = {BOTAO_CAPTURA: pool_contas.PAPEL_CAPTURA, BOTAO_REPOSTAGEM: pool_contas.PAPEL_REPOSTAGEM}
BOTAO_NOME_AUTOMATICO = "Usar Nome Automático 🔄"
BOTOES_SITUACAO = {"Foi Banida ⛔": pool_contas.STATUS_BANIDA_GRUPO, "Saiu do Grupo 🚪": pool_contas.STATUS_SAIU,
                   "Deixar Automático 🔄": None}
BOTAO_SO_AUTORAIS = "Só nos Autorais 🎥"
BOTAO_AUTORAIS_PARCEIROS = "Autorais e Parceiros 🌐"


def teclado_painel_contas(tem_contas):
    linhas = [[KeyboardButton(text="Cadastrar Conta ➕")]]
    if tem_contas:
        linhas.append([KeyboardButton(text="Gerenciar Conta 🔧"), KeyboardButton(text="Remover Conta 🗑️")])
    linhas.append([KeyboardButton(text="Pessoas Bloqueadas 🚫")])
    linhas.append([KeyboardButton(text="Voltar ao Menu Autorais 🔙")])
    return montar_teclado(linhas)


def teclado_gerenciar_conta(conta):
    linhas = [[KeyboardButton(text=BOTAO_CAPTURA), KeyboardButton(text=BOTAO_REPOSTAGEM)]]
    if conta["status_grupo"] != pool_contas.STATUS_NO_GRUPO:
        linhas.append([KeyboardButton(text="Colocar no Grupo 🚪"), KeyboardButton(text="Situação no Grupo 📝")])
    linhas.append([KeyboardButton(text="Editar Nome ✏️")])
    linhas.append([KeyboardButton(text="Pausar Conta ⏸️" if conta["habilitada"] else "Reativar Conta ▶️")])
    linhas.append([KeyboardButton(text="Excluir Conta 🗑️")])
    linhas.append([KeyboardButton(text="Voltar às Contas 🔙")])
    return montar_teclado(linhas)


teclado_papel_conta = montar_teclado([[KeyboardButton(text=BOTAO_CAPTURA)], [KeyboardButton(text=BOTAO_REPOSTAGEM)]])



def teclado_bloqueados(tem_manuais):
    linhas = [[KeyboardButton(text="Bloquear Pessoa ➕")]]
    if tem_manuais:
        linhas[0].append(KeyboardButton(text="Desbloquear Pessoa 🗑️"))
    linhas.append([KeyboardButton(text="Voltar às Contas 🔙")])
    return montar_teclado(linhas)


teclado_alcance_bloqueio = montar_teclado([[KeyboardButton(text=BOTAO_SO_AUTORAIS)], [KeyboardButton(text=BOTAO_AUTORAIS_PARCEIROS)],
[KeyboardButton(text="Cancelar ❌")]])


def _avisos_da_conta(conta):
    """O que ainda falta para a conta trabalhar, em palavras."""
    papel = pool_contas.papel_da_conta(conta)
    avisos = []
    situacao, _manual = pool_contas.situacao_no_grupo(conta)
    if situacao == pool_contas.STATUS_BANIDA_GRUPO:
        avisos.append("⛔ Ela foi banida do grupo de origem: só um admin do grupo pode desbanir. "
                      "Enquanto isso, use outra conta.")
    elif situacao == pool_contas.STATUS_SAIU:
        avisos.append("🚪 Ela saiu do grupo de origem: toque em <b>Colocar no Grupo 🚪</b> para voltar.")
    elif situacao != pool_contas.STATUS_NO_GRUPO:
        avisos.append("🚪 Ela não está no grupo de origem: toque em <b>Colocar no Grupo 🚪</b> "
                      "ou adicione a conta pelo app.")
    if papel in (pool_contas.PAPEL_CAPTURA, pool_contas.PAPEL_AMBAS) and conta.get("publica_no_destino") == 0:
        avisos.append("📣 Ela não é admin do canal de destino: torne-a admin com permissão de "
                      "<b>publicar mensagens</b>, senão os vídeos capturados não saem.")
    if not papel or papel == pool_contas.PAPEL_AMBAS:
        avisos.append("🧩 Escolha para que ela serve: <b>Usar na Captura 🎯</b> ou <b>Usar na Repostagem 🔁</b>.")
    return avisos


ERROS_DITOS_NOS_AVISOS = ("o grupo de origem não está nas conversas da conta", "banida do grupo de origem",
                          "saiu do grupo de origem")


def texto_tela_conta(conta):
    """Tela de uma conta: quem é, para que serve, onde está e o que falta."""
    postos = pool_contas.postos_da_conta(conta["id"])
    papel = pool_contas.papel_da_conta(conta)
    if not conta["habilitada"]:
        agora = "⏸️ pausada por você"
    elif pool_contas.FUNCAO_ESPELHO in postos:
        agora = "capturando e publicando no canal de destino"
    elif postos:
        agora = "repostando no grupo de origem (revezamento)"
    else:
        agora = "parada"
    sessao = ("conectada" if conta["status_sessao"] == pool_contas.SESSAO_OK
              else f"desconectada ({conta['status_sessao']})")
    texto = (
        f"👤 {pool_contas.identificar(conta)}\n\n"
        "<blockquote>"
        f"🏷️ Nome: <b>{html_escape(pool_contas.nome_da_conta(conta))}</b>"
        + (" (editado por você)\n" if conta.get("nome_painel") else "\n") +
        f"🧩 Função: <b>{pool_contas.ROTULOS_PAPEL[papel] if papel else 'ainda não escolhida'}</b>\n"
        f"📍 Grupo de origem: <b>{pool_contas.texto_grupo(conta)}</b>\n"
    )
    if papel != pool_contas.PAPEL_REPOSTAGEM:
        texto += f"📣 Canal de destino: <b>{pool_contas.texto_canal(conta)}</b>\n"
    texto += (
        f"⚙️ Agora: <b>{agora}</b>\n"
        f"🔌 Telegram: <b>{sessao}</b>\n"
        f"🆔 Telegram: id {conta['user_id'] or '?'} · "
        f"{('@' + conta['username']) if conta['username'] else 'sem @'} · {conta['nome_exibicao'] or '—'}"
        "</blockquote>\n"
    )
    # O erro que só repete a situação do grupo já está nos avisos abaixo.
    if conta["ultimo_erro"] and conta["ultimo_erro"] not in ERROS_DITOS_NOS_AVISOS:
        texto += f"\n⚠️ <i>{html_escape(conta['ultimo_erro'])}</i>\n"
    avisos = _avisos_da_conta(conta)
    if avisos:
        texto += "\n" + "\n".join(avisos) + "\n"
    return texto + "\nEscolha a ação desejada:"


async def mostrar_painel_contas(message, state):
    """Painel de Contas: os postos, a lista numerada e as ações."""
    # Proteger as próprias contas na lista de bloqueados é barato e tem de valer
    # sempre: roda em silêncio a cada abertura do painel.
    try:
        blacklist_captura.sincronizar_contas_do_pool()
    except Exception as e:
        logger.error(f"❌ [Lista Negra] Falha ao sincronizar ao abrir: {e}")
    await state.set_state(ContasFluxo.painel)
    await state.update_data(conta_id=None, remover_direto=False)
    try:
        contas = pool_contas.listar_contas()
        texto = pool_contas.montar_relatorio_telegram()
    except Exception as e:
        logger.error(f"❌ [Pool] Erro ao abrir o painel: {e}")
        await message.answer(f"❌ Não consegui abrir as contas.\n<code>{e}</code>", parse_mode="HTML")
        return
    await message.answer(texto + "\n\nEscolha a ação desejada:", parse_mode="HTML",
                         reply_markup=teclado_painel_contas(bool(contas)))


async def mostrar_conta(message, state, conta_id):
    conta = pool_contas.obter_conta(conta_id)
    if not conta:
        await message.answer("⚠️ Conta não encontrada.")
        await mostrar_painel_contas(message, state)
        return
    await state.set_state(ContasFluxo.conta)
    await state.update_data(conta_id=conta["id"], remover_direto=False)
    await message.answer(texto_tela_conta(conta), parse_mode="HTML", reply_markup=teclado_gerenciar_conta(conta))


async def nome_grupo_origem():
    """
    Nome do grupo de origem dos Autorais, do cache de nomes (o painel dos Autorais o
    grava ao abrir). Sem ele, uma descrição de onde o grupo está configurado.
    """
    origem = str(ler_autorais_config().get("origem") or "").split(":")[0].strip()
    return ler_cache_nomes_grupos().get(origem) or "configurado em Editar Origem 📥"


async def _conta_do_estado(message, state):
    """A conta aberta na tela; sem ela (restart, conta apagada) volta ao painel."""
    conta = pool_contas.obter_conta((await state.get_data()).get("conta_id") or "")
    if not conta:
        await message.answer("⚠️ Abra a conta de novo em Gerenciar Conta 🔧.")
        await mostrar_painel_contas(message, state)
    return conta


@dp.message(F.text == "Contas 👥", StateFilter("*"))
async def painel_contas_postos(message: types.Message, state: FSMContext):
    """Abre o painel de Contas."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("👥 Abrindo o painel de Contas...")
    await mostrar_painel_contas(message, state)


@dp.message(F.text == "Voltar às Contas 🔙", StateFilter("*"))
async def contas_voltar(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await mostrar_painel_contas(message, state)


# Cancelar em qualquer etapa das Contas volta para a tela de onde veio. Fica antes
# dos handlers que leem texto livre (número, link, @), senão eles o leriam.
@dp.message(StateFilter(ContasFluxo), F.text == "Cancelar ❌")
async def contas_cancelar(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    estado = await state.get_state()
    dados = await state.get_data()
    await message.answer("❌ Nada foi alterado.")
    if estado in (ContasFluxo.aguardando_bloqueio.state, ContasFluxo.aguardando_alcance.state,
                  ContasFluxo.aguardando_desbloqueio.state):
        await mostrar_bloqueados(message, state)
    elif (estado in (ContasFluxo.confirmando_exclusao.state, ContasFluxo.aguardando_convite.state,
                     ContasFluxo.aguardando_nome.state, ContasFluxo.aguardando_situacao.state)
          and dados.get("conta_id") and not dados.get("remover_direto")):
        await mostrar_conta(message, state, dados["conta_id"])
    else:
        await mostrar_painel_contas(message, state)


@dp.message(F.text.in_({"Gerenciar Conta 🔧", "Remover Conta 🗑️"}), StateFilter("*"))
async def contas_pedir_numero(message: types.Message, state: FSMContext):
    """Pede o número da conta, como nos Parceiros. Com uma conta só, Gerenciar abre direto."""
    if message.from_user.id != ADMIN_ID: return
    contas = pool_contas.listar_contas()
    if not contas:
        await mostrar_painel_contas(message, state)
        return
    remover = message.text == "Remover Conta 🗑️"
    if len(contas) == 1 and not remover:
        await mostrar_conta(message, state, contas[0]["id"])
        return
    lista = "\n".join(f"<b>{i}</b> — {pool_contas.identificar(c)}" for i, c in enumerate(contas, 1))
    if remover:
        texto = (f"🗑️ <b>Qual conta você quer remover?</b>\n\n{lista}\n\n"
                 "<i>Envie apenas o número correspondente. Ainda haverá uma confirmação.</i>")
    else:
        texto = f"🔧 <b>Qual conta você quer gerenciar?</b>\n\n{lista}\n\n<i>Envie apenas o número correspondente.</i>"
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(ContasFluxo.escolhendo_conta)
    await state.update_data(conta_id=None, remover_direto=remover)


@dp.message(ContasFluxo.escolhendo_conta)
async def contas_receber_numero(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    contas = pool_contas.listar_contas()
    texto = (message.text or "").strip()
    if not texto.isdigit() or not 1 <= int(texto) <= len(contas):
        await message.answer(f"⚠️ Envie apenas o <b>número</b> da conta (de 1 a {len(contas)}).", parse_mode="HTML")
        return
    conta = contas[int(texto) - 1]
    if (await state.get_data()).get("remover_direto"):
        await _pedir_confirmacao_exclusao(message, state, conta)
    else:
        await mostrar_conta(message, state, conta["id"])


@dp.message(StateFilter(ContasFluxo.conta, ContasFluxo.aguardando_papel), F.text.in_(set(_PAPEL_DO_BOTAO)))
async def contas_definir_papel(message: types.Message, state: FSMContext):
    """Para que serve a conta: captura ou repostagem. Já redistribui os postos."""
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    papel = _PAPEL_DO_BOTAO[message.text]
    _ok, resultado, mudancas = pool_contas.definir_papel(conta["apelido"], papel)
    texto = f"✅ <b>{html_escape(pool_contas.nome_da_conta(conta))}</b>: {pool_contas.ROTULOS_PAPEL[papel]} ({resultado})."
    if mudancas:
        texto += "\n🔄 Postos: " + "; ".join(f"{f}: {m}" for f, _a, _n, m in mudancas)
    await message.answer(texto, parse_mode="HTML")
    await mostrar_conta(message, state, conta["id"])


@dp.message(ContasFluxo.conta, F.text == "Colocar no Grupo 🚪")
async def contas_colocar_no_grupo(message: types.Message, state: FSMContext):
    """Entra pelo link de convite guardado; sem link (ou se ele não serviu), pede um."""
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    if pool_contas.ler_convite():
        aviso = await message.answer(f"⏳ Colocando {pool_contas.nome_da_conta(conta)} no grupo de origem "
                                     "pelo link guardado...")
        ok, resultado = await pool_contas.entrar_no_grupo(conta["apelido"])
        await aviso.edit_text(resultado)
        if ok:
            await mostrar_conta(message, state, conta["id"])
            return
    grupo = html_escape(await nome_grupo_origem())
    await message.answer(
        "🔗 <b>Colocar no grupo de origem</b>\n\n"
        f"O robô pega os vídeos do grupo <b>{grupo}</b>. Para capturar (ou repostar), a conta "
        "precisa ser membro dele.\n\n"
        "Mande o <b>link de convite</b> desse grupo (ex.: <code>https://t.me/+AbCdEf</code>) e o bot "
        "faz a conta entrar sozinha.\n\n"
        "📍 <b>Onde achar o link:</b> no grupo, toque no nome dele → <b>Convidar via link</b>. Só "
        "aparece para quem é admin; se você não for, peça o link a um admin do grupo.\n"
        "<i>O link fica guardado para as próximas contas.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(ContasFluxo.aguardando_convite)


@dp.message(ContasFluxo.aguardando_convite)
async def contas_salvar_convite(message: types.Message, state: FSMContext):
    """Guarda o link e já tenta colocar a conta no grupo."""
    if message.from_user.id != ADMIN_ID: return
    link = (message.text or "").strip()
    if "t.me/+" not in link and "joinchat/" not in link:
        await message.answer("⚠️ Isso não parece um link de convite. Mande algo como "
                             "<code>https://t.me/+AbCdEf</code>.", parse_mode="HTML")
        return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    pool_contas.guardar_convite(link)
    aviso = await message.answer(f"✅ Link guardado. Colocando {pool_contas.nome_da_conta(conta)} no grupo...")
    _ok, resultado = await pool_contas.entrar_no_grupo(conta["apelido"])
    await aviso.edit_text(resultado)
    await mostrar_conta(message, state, conta["id"])


@dp.message(ContasFluxo.conta, F.text.in_({"Pausar Conta ⏸️", "Reativar Conta ▶️"}))
async def contas_pausar(message: types.Message, state: FSMContext):
    """Pausa ou reativa a conta e redistribui os postos."""
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    ligar = message.text == "Reativar Conta ▶️"
    pool_contas.definir_habilitada(conta["apelido"], ligar)
    pool_contas.aplicar_funcoes()
    await message.answer(f"▶️ {pool_contas.nome_da_conta(conta)} voltou a ser usada pelo robô." if ligar
                         else f"⏸️ {pool_contas.nome_da_conta(conta)} pausada: o robô não a usa até você reativar.")
    await mostrar_conta(message, state, conta["id"])


@dp.message(ContasFluxo.conta, F.text == "Editar Nome ✏️")
async def contas_pedir_nome(message: types.Message, state: FSMContext):
    """Pede o nome novo; o automático (@ ou nome do Telegram) continua disponível."""
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    await state.set_state(ContasFluxo.aguardando_nome)
    await message.answer(
        f"✏️ <b>Nome da conta</b>\n\n"
        f"Hoje: <b>{html_escape(pool_contas.nome_da_conta(conta))}</b>\n"
        f"Automático: <b>{html_escape(pool_contas.nome_automatico(conta))}</b> (o @ ou o nome do Telegram)\n\n"
        f"Mande o nome novo (até {pool_contas.LIMITE_NOME_PAINEL} letras). O telefone continua aparecendo "
        f"ao lado.\nPara voltar ao automático, toque em <b>{BOTAO_NOME_AUTOMATICO}</b>.",
        parse_mode="HTML",
        reply_markup=montar_teclado([[KeyboardButton(text=BOTAO_NOME_AUTOMATICO)],
        [KeyboardButton(text="Cancelar ❌")]])
    )


@dp.message(ContasFluxo.aguardando_nome)
async def contas_salvar_nome(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    texto = (message.text or "").strip()
    if texto == BOTAO_NOME_AUTOMATICO:
        pool_contas.definir_nome(conta["apelido"], None)
    elif not texto:
        await message.answer("⚠️ Mande o nome em texto.")
        return
    elif len(texto) > pool_contas.LIMITE_NOME_PAINEL:
        await message.answer(f"⚠️ Nome longo demais: use até {pool_contas.LIMITE_NOME_PAINEL} letras.")
        return
    else:
        pool_contas.definir_nome(conta["apelido"], texto)
    conta = pool_contas.obter_conta(conta["id"])
    await message.answer(f"✅ Nome da conta: <b>{html_escape(pool_contas.nome_da_conta(conta))}</b>.",
                         parse_mode="HTML")
    await mostrar_conta(message, state, conta["id"])


@dp.message(ContasFluxo.conta, F.text == "Situação no Grupo 📝")
async def contas_pedir_situacao(message: types.Message, state: FSMContext):
    """Marca à mão que a conta foi banida ou saiu, quando o robô não tem como descobrir."""
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    await state.set_state(ContasFluxo.aguardando_situacao)
    await message.answer(
        "📝 <b>Situação no grupo de origem</b>\n\n"
        f"Hoje: <b>{pool_contas.texto_grupo(conta)}</b>\n\n"
        "O robô descobre sozinho quando a conta sai ou é banida. Para o que aconteceu antes de ele "
        "saber (ou se ele mostrar errado), marque aqui. Quando a conta voltar ao grupo, a marcação "
        "some sozinha.",
        parse_mode="HTML",
        reply_markup=montar_teclado([[KeyboardButton(text="Foi Banida ⛔"), KeyboardButton(text="Saiu do Grupo 🚪")],
        [KeyboardButton(text="Deixar Automático 🔄")], [KeyboardButton(text="Cancelar ❌")]])
    )


@dp.message(ContasFluxo.aguardando_situacao)
async def contas_salvar_situacao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    if message.text not in BOTOES_SITUACAO:
        await message.answer("Toque em uma das opções abaixo.")
        return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    pool_contas.marcar_situacao(conta["apelido"], BOTOES_SITUACAO[message.text])
    conta = pool_contas.obter_conta(conta["id"])
    await message.answer(f"✅ Grupo de origem: <b>{pool_contas.texto_grupo(conta)}</b>.", parse_mode="HTML")
    await mostrar_conta(message, state, conta["id"])


async def _pedir_confirmacao_exclusao(message, state, conta):
    await state.set_state(ContasFluxo.confirmando_exclusao)
    await state.update_data(conta_id=conta["id"])
    await message.answer(
        f"🗑️ <b>Excluir a conta {html_escape(pool_contas.nome_da_conta(conta))}?</b>\n\n"
        "• Ela deixa de capturar e de repostar\n"
        "• A conta continua existindo no Telegram: só sai deste robô\n"
        "• Para usar de novo, é preciso cadastrar outra vez (com o código do Telegram)",
        parse_mode="HTML", reply_markup=teclado_aprovar_cancelar
    )


@dp.message(ContasFluxo.conta, F.text == "Excluir Conta 🗑️")
async def contas_excluir(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    conta = await _conta_do_estado(message, state)
    if conta:
        await _pedir_confirmacao_exclusao(message, state, conta)


@dp.message(ContasFluxo.confirmando_exclusao)
async def contas_confirmar_exclusao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    if message.text != "Aprovar ✅":
        await message.answer("Toque em <b>Aprovar ✅</b> para excluir ou em <b>Cancelar ❌</b>.", parse_mode="HTML")
        return
    conta = await _conta_do_estado(message, state)
    if not conta:
        return
    pool_contas.remover_conta(conta["apelido"])
    pool_contas.aplicar_funcoes()
    await message.answer(f"✅ Conta <b>{html_escape(pool_contas.nome_da_conta(conta))}</b> excluída.", parse_mode="HTML")
    await mostrar_painel_contas(message, state)


# Um botão de uma versão antiga do painel (dentro da mensagem): avisa onde está o menu.
@dp.callback_query(F.data.startswith(("pc_", "bl_")), StateFilter("*"))
async def contas_botao_antigo(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer("Este menu mudou: abra Vídeos Autorais 🎥 → Contas 👥.", show_alert=True)


# --- Nova conta pelo bot ---
# O mesmo login do terminal (pool_contas.iniciar_login → confirmar_codigo →
# confirmar_senha → finalizar_cadastro), em etapas no chat privado. O cliente do
# login fica em memória só enquanto espera a resposta: 5 min sem resposta, ele é
# desconectado e o cadastro é cancelado. No fim, a conta escolhe o papel.

class NovaContaFluxo(StatesGroup):
    aguardando_telefone = State()
    aguardando_codigo = State()
    aguardando_senha = State()

MINUTOS_LOGIN_CONTA = 5
_login_conta = {}   # login em andamento (só o admin usa): cliente, telefone, codigo_hash, prazo


def _parar_prazo_login():
    tarefa = _login_conta.pop("prazo", None)
    if tarefa and not tarefa.done() and tarefa is not asyncio.current_task():
        tarefa.cancel()


async def _encerrar_login_conta():
    """Desconecta o login em andamento, se houver, e esquece os dados dele."""
    _parar_prazo_login()
    cliente = _login_conta.get("cliente")
    _login_conta.clear()
    if cliente is not None:
        await pool_contas.cancelar_login(cliente)


async def _cadastro_encerrado(message, state, texto):
    """Fim do cadastro sem conta nova (cancelado ou falhou): avisa e volta ao painel."""
    await _encerrar_login_conta()
    await message.answer(texto)
    await mostrar_painel_contas(message, state)


async def _prazo_login_conta(chat_id, state):
    try:
        await asyncio.sleep(MINUTOS_LOGIN_CONTA * 60)
    except asyncio.CancelledError:
        return
    _login_conta.pop("prazo", None)
    await _encerrar_login_conta()
    await state.set_state(ContasFluxo.painel)
    try:
        await bot.send_message(chat_id, f"⌛ Cadastro de conta cancelado: {MINUTOS_LOGIN_CONTA} min sem resposta. "
                                        "Toque em Cadastrar Conta ➕ para recomeçar.",
                               reply_markup=teclado_painel_contas(bool(pool_contas.listar_contas())))
    except Exception:
        pass


def _rearmar_prazo_login(chat_id, state):
    """Cada etapa respondida reinicia os 5 minutos."""
    _parar_prazo_login()
    _login_conta["prazo"] = criar_task(_prazo_login_conta(chat_id, state))


@dp.message(F.text == "Cadastrar Conta ➕", StateFilter("*"))
async def pool_nova_conta(message: types.Message, state: FSMContext):
    """Cadastrar Conta: pede o telefone."""
    if message.from_user.id != ADMIN_ID: return
    await _encerrar_login_conta()
    await state.set_state(NovaContaFluxo.aguardando_telefone)
    await message.answer(
        "➕ <b>Cadastrar Conta</b>\n\nMande o <b>telefone</b> da conta, com DDI.\n"
        "Ex.: <code>+5532999998888</code>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    _rearmar_prazo_login(message.chat.id, state)


@dp.message(StateFilter(NovaContaFluxo), F.text == "Cancelar ❌")
async def pool_nova_conta_cancelar_texto(message: types.Message, state: FSMContext):
    """Cancelar ❌ no meio do cadastro (os handlers abaixo o leriam como resposta)."""
    if message.from_user.id != ADMIN_ID: return
    await _cadastro_encerrado(message, state, "❌ Cadastro de conta cancelado.")


@dp.message(NovaContaFluxo.aguardando_telefone)
async def pool_nova_conta_telefone(message: types.Message, state: FSMContext):
    """Recebe o telefone e pede o código ao Telegram."""
    if message.from_user.id != ADMIN_ID: return
    from telethon import errors as tg_errors
    telefone = "+" + re.sub(r"\D", "", message.text or "")
    if not 10 <= len(telefone) - 1 <= 15:
        await message.answer("⚠️ Telefone inválido. Mande com DDI, ex.: <code>+5532999998888</code>",
                             parse_mode="HTML")
        return

    aviso = await message.answer("⏳ Pedindo o código ao Telegram...")
    erro = None
    try:
        cliente, codigo_hash = await pool_contas.iniciar_login(telefone)
    except tg_errors.PhoneNumberInvalidError:
        erro = "o Telegram não reconhece este número"
    except tg_errors.PhoneNumberBannedError:
        erro = "este número está banido no Telegram"
    except (tg_errors.FloodWaitError, tg_errors.PhoneNumberFloodError) as e:
        erro = f"o Telegram pediu para esperar {getattr(e, 'seconds', None) or 'um tempo'} s antes de tentar de novo"
    except Exception as e:
        erro = f"{type(e).__name__}: {e}"
    if erro:
        await aviso.edit_text(f"❌ Não deu para pedir o código: {erro}.")
        await _cadastro_encerrado(message, state, "Cadastro encerrado.")
        return

    _login_conta.update(cliente=cliente, telefone=telefone, codigo_hash=codigo_hash)
    await state.set_state(NovaContaFluxo.aguardando_codigo)
    await aviso.edit_text(
        "📨 Código enviado para o app do Telegram dessa conta (ou por SMS).\n\n"
        "Mande o código <b>com espaços entre os números</b>, ex.: <code>1 2 3 4 5</code>.\n"
        "<i>Sem os espaços, o Telegram percebe o código numa mensagem e o invalida.</i>",
        parse_mode="HTML"
    )
    _rearmar_prazo_login(message.chat.id, state)


@dp.message(NovaContaFluxo.aguardando_codigo)
async def pool_nova_conta_codigo(message: types.Message, state: FSMContext):
    """Recebe o código (com espaços), apaga a mensagem e confirma o login."""
    if message.from_user.id != ADMIN_ID: return
    from telethon import errors as tg_errors
    codigo = re.sub(r"\D", "", message.text or "")
    try:
        await message.delete()
    except Exception:
        pass
    if not _login_conta.get("cliente"):
        await _cadastro_encerrado(message, state, "⌛ Este cadastro já tinha sido encerrado. "
                                                  "Toque em Cadastrar Conta ➕ para recomeçar.")
        return
    if len(codigo) < 5:
        await message.answer("⚠️ Código incompleto. Mande de novo, com espaços: <code>1 2 3 4 5</code>",
                             parse_mode="HTML")
        return

    try:
        precisa_senha = await pool_contas.confirmar_codigo(
            _login_conta["cliente"], _login_conta["telefone"], codigo, _login_conta["codigo_hash"])
    except tg_errors.PhoneCodeInvalidError:
        await message.answer("⚠️ Código errado. Confira no app e mande de novo, com espaços.")
        _rearmar_prazo_login(message.chat.id, state)
        return
    except tg_errors.PhoneCodeExpiredError:
        await _cadastro_encerrado(message, state, "❌ O código expirou. Isso costuma acontecer quando ele vai "
                                                  "sem espaços. Toque em Cadastrar Conta ➕ e mande o próximo "
                                                  "código com espaços.")
        return
    except Exception as e:
        await _cadastro_encerrado(message, state, f"❌ Falha no login: {type(e).__name__}: {e}")
        return

    if precisa_senha:
        await state.set_state(NovaContaFluxo.aguardando_senha)
        await message.answer("🔐 A conta tem verificação em duas etapas. Mande a senha.\n"
                             "<i>Apago a sua mensagem assim que ler; a senha fica guardada cifrada.</i>",
                             parse_mode="HTML")
        _rearmar_prazo_login(message.chat.id, state)
        return
    await _concluir_nova_conta(message, state, None)


@dp.message(NovaContaFluxo.aguardando_senha)
async def pool_nova_conta_senha(message: types.Message, state: FSMContext):
    """Recebe a senha das duas etapas, apaga a mensagem na hora e conclui o login."""
    if message.from_user.id != ADMIN_ID: return
    from telethon import errors as tg_errors
    senha = message.text or ""
    try:
        await message.delete()
    except Exception:
        pass
    if not _login_conta.get("cliente"):
        await _cadastro_encerrado(message, state, "⌛ Este cadastro já tinha sido encerrado. "
                                                  "Toque em Cadastrar Conta ➕ para recomeçar.")
        return
    try:
        await pool_contas.confirmar_senha(_login_conta["cliente"], senha)
    except tg_errors.PasswordHashInvalidError:
        await message.answer("⚠️ Senha errada. Mande de novo.")
        _rearmar_prazo_login(message.chat.id, state)
        return
    except Exception as e:
        await _cadastro_encerrado(message, state, f"❌ Falha no login: {type(e).__name__}: {e}")
        return
    await _concluir_nova_conta(message, state, senha)


async def _concluir_nova_conta(message, state, senha):
    """Grava a conta no pool, protege na lista de bloqueados e pergunta para que ela serve."""
    _parar_prazo_login()
    cliente, telefone = _login_conta.get("cliente"), _login_conta.get("telefone")
    _login_conta.clear()
    aviso = await message.answer("⏳ Gravando a conta e conferindo o grupo de origem...")
    try:
        apelido, status_grupo, _mudancas = await pool_contas.finalizar_cadastro(cliente, telefone, senha)
    except Exception as e:
        await pool_contas.cancelar_login(cliente)
        await aviso.edit_text(f"❌ Login feito, mas não consegui gravar a conta: {type(e).__name__}: {e}")
        await mostrar_painel_contas(message, state)
        return
    # Na lista de bloqueados já: um vídeo que ela repostar não pode voltar como captura nova.
    try:
        blacklist_captura.sincronizar_contas_do_pool()
    except Exception as e:
        logger.error(f"❌ [Lista Negra] Falha ao proteger a conta nova: {e}")

    conta = pool_contas.obter_conta(apelido)
    situacao = ("✅ Já está no grupo de origem." if status_grupo == pool_contas.STATUS_NO_GRUPO
                else "⚠️ Ainda não está no grupo de origem: depois de escolher, toque em Colocar no Grupo 🚪.")
    await aviso.edit_text(f"✅ <b>Conta {html_escape(pool_contas.nome_da_conta(conta))} cadastrada.</b>\n{situacao}", parse_mode="HTML")
    await state.set_state(ContasFluxo.aguardando_papel)
    await state.update_data(conta_id=conta["id"], remover_direto=False)
    await message.answer(
        "<b>Para que serve esta conta?</b>\n\n"
        "🎯 <b>Captura</b>: pega os vídeos do grupo de origem e publica no canal de destino (uma conta só; "
        "precisa ser admin do canal).\n"
        "🔁 <b>Repostagem</b>: devolve os vídeos ao grupo de origem, revezando com as outras "
        "(se uma cair, as outras seguem).\n\n"
        f"📣 Canal de destino: {pool_contas.texto_canal(conta)}",
        parse_mode="HTML", reply_markup=teclado_papel_conta
    )


async def verificar_saude_contas():
    """
    De 2 em 2 minutos: compara o ✅/❌ de cada conta na função dela com a última
    vez e avisa o admin no privado só do que mudou (conta caiu, voltou, entrou ou
    saiu do posto, posto ficou sem conta, robô dos Autorais sem checar as contas).
    Na primeira rodada (logo depois do deploy) avisa só o que já começa com ❌.
    """
    try:
        contas = pool_contas.listar_contas()
        if not contas:
            return
        ocupacao = pool_contas.ler_ocupacao()
        saude = pool_contas.avaliar_saude(contas, ocupacao, pool_contas.ler_atividade())
    except Exception as e:
        logger.error(f"❌ [Contas] Falha ao avaliar a saúde das contas: {e}")
        return

    agora = {p["chave"]: p for p in saude["postos"]}
    atrasada = saude["checagem_atrasada_min"] is not None
    retrato = {"postos": {k: {"ok": p["ok"], "apelido": p["apelido"]} for k, p in agora.items()},
               "atrasada": atrasada}
    antes = db.ler_config("pool_saude_retrato", None)
    db.salvar_config("pool_saude_retrato", retrato)

    rotulos = pool_contas.ROTULOS_FUNCAO
    linhas = []
    if not antes:
        for p in agora.values():
            if not p["ok"]:
                nome = f" · <b>{p['apelido']}</b>" if p["apelido"] else ""
                linhas.append(f"❌ {rotulos.get(p['funcao'], p['funcao'])}{nome}: {p['motivo']}")
        antes = {"postos": retrato["postos"], "atrasada": atrasada}
    for chave, p in agora.items():
        anterior = antes.get("postos", {}).get(chave)
        rotulo = rotulos.get(p["funcao"], p["funcao"])
        if p["conta_id"] is None:
            if anterior is None:
                linhas.append(f"⚠️ {rotulo}: {p['motivo']}")
        elif anterior is None:
            estado = "" if p["ok"] else f" ❌ {p['motivo']}"
            linhas.append(f"➕ {rotulo}: <b>{p['apelido']}</b> assumiu{estado}")
        elif anterior.get("ok") and not p["ok"]:
            linhas.append(f"❌ {rotulo} · <b>{p['apelido']}</b>: {p['motivo']}")
        elif not anterior.get("ok") and p["ok"]:
            linhas.append(f"✅ {rotulo} · <b>{p['apelido']}</b> voltou a funcionar")
    for chave, anterior in antes.get("postos", {}).items():
        if chave in agora:
            continue
        funcao, _sep, conta_id = chave.partition(":")
        rotulo = rotulos.get(funcao, funcao)
        if conta_id == "vago":
            linhas.append(f"✅ {rotulo}: voltou a ter conta")
        else:
            motivo = pool_contas.motivo_saida(int(conta_id), funcao, ocupacao)
            linhas.append(f"➖ {rotulo}: <b>{anterior.get('apelido')}</b> saiu ({motivo})")
    if atrasada and not antes.get("atrasada"):
        linhas.append("⚠️ As contas não são checadas há mais de "
                      f"{pool_contas.MINUTOS_CHECAGEM_ATRASADA} min: o robô dos Autorais pode estar parado.")
    elif not atrasada and antes.get("atrasada"):
        linhas.append("✅ O robô dos Autorais voltou a checar as contas.")

    if linhas:
        texto = "👥 <b>Contas dos Autorais</b>\n\n" + "\n".join(linhas) + "\n\n<i>Detalhes em Outros Canais → Vídeos Autorais → Contas 👥.</i>"
        try:
            await bot.send_message(ADMIN_ID, texto, parse_mode="HTML")
        except Exception as e:
            logger.error(f"❌ [Contas] Falha ao avisar o admin: {e}")


# ==========================================================================
# Pessoas bloqueadas (Contas 👥 → Pessoas Bloqueadas 🚫)
# --------------------------------------------------------------------------
# Quem o robô dos Autorais não copia para o canal (e por isso nunca reposta). A
# regra mora no blacklist_captura.py; aqui é só tela, no mesmo padrão do painel.
#
# Duas categorias:
#   SUAS CONTAS → entram sozinhas, vindas do pool_contas, valendo em todo lugar.
#                 Não aparecem para desbloquear: tirar uma delas recria o laço de
#                 recaptura (a conta da repostagem devolve o vídeo e a da captura
#                 pegaria de novo).
#   MANUAIS     → quem o Rafael bloqueia. Numeradas, para desbloquear pelo número.
# ==========================================================================

async def mostrar_bloqueados(message, state):
    await state.set_state(ContasFluxo.bloqueados)
    await message.answer(blacklist_captura.montar_relatorio_telegram() + "\n\nEscolha a ação desejada:",
                         parse_mode="HTML", reply_markup=teclado_bloqueados(bool(blacklist_captura.manuais())))


@dp.message(F.text == "Pessoas Bloqueadas 🚫", StateFilter("*"))
async def bloqueados_painel(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await mostrar_bloqueados(message, state)


@dp.message(F.text == "Bloquear Pessoa ➕", StateFilter("*"))
async def bloqueados_pedir_pessoa(message: types.Message, state: FSMContext):
    """Pede quem bloquear (@, ID ou link do perfil)."""
    if message.from_user.id != ADMIN_ID: return
    await state.set_state(ContasFluxo.aguardando_bloqueio)
    await message.answer(
        "🚫 <b>Bloquear Pessoa</b>\n"
        "Os vídeos que essa pessoa postar no grupo de origem <b>não serão copiados para o "
        "canal de destino</b> (e, por isso, nunca serão repostados).\n\n"
        "Envie um destes:\n"
        "• <b>@usuario</b>\n"
        "• <b>ID numérico</b>\n"
        "• <b>link do perfil</b>: abra a conversa com a pessoa no Telegram Web "
        "e cole a barra de endereço inteira\n\n"
        "<i>O link é o mais confiável: ele traz o ID numérico, que a pessoa não "
        "consegue trocar. O @ ela troca quando quiser.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )


@dp.message(ContasFluxo.aguardando_bloqueio)
async def bloqueados_receber_pessoa(message: types.Message, state: FSMContext):
    """Guarda quem bloquear e pergunta onde o bloqueio vale."""
    if message.from_user.id != ADMIN_ID: return
    alvo = (message.text or "").strip().split()
    if not alvo:
        await message.answer("❌ Não entendi. Envie algo como <code>@usuario</code>.", parse_mode="HTML")
        return
    await state.update_data(alvo_bloqueio=alvo[0])
    await state.set_state(ContasFluxo.aguardando_alcance)
    await message.answer(
        f"🚫 Onde o bloqueio de <b>{html_escape(alvo[0])}</b> vale?\n\n"
        "🎥 <b>Só nos Autorais</b>: só no grupo de origem dos Autorais.\n"
        "🌐 <b>Autorais e Parceiros</b>: também nos canais dos parceiros.",
        parse_mode="HTML", reply_markup=teclado_alcance_bloqueio
    )


@dp.message(ContasFluxo.aguardando_alcance)
async def bloqueados_confirmar_alcance(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    if message.text not in (BOTAO_SO_AUTORAIS, BOTAO_AUTORAIS_PARCEIROS):
        await message.answer("Toque em uma das opções abaixo.")
        return
    escopo = (blacklist_captura.ESCOPO_GLOBAL if message.text == BOTAO_AUTORAIS_PARCEIROS
              else blacklist_captura.ESCOPO_AUTORAIS)
    alvo = (await state.get_data()).get("alvo_bloqueio") or ""
    try:
        ok, aviso = await blacklist_captura.adicionar_por_arroba(alvo, escopo=escopo,
                                                                motivo="adicionado pelo painel")
    except Exception as e:
        ok, aviso = False, f"erro inesperado: {e}"
        logger.error(f"❌ [Lista Negra] Erro ao adicionar {alvo}: {e}")
    await message.answer(("✅ " if ok else "❌ ") + aviso, parse_mode="HTML")
    await mostrar_bloqueados(message, state)


@dp.message(F.text == "Desbloquear Pessoa 🗑️", StateFilter("*"))
async def bloqueados_pedir_numero(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    if not blacklist_captura.manuais():
        await mostrar_bloqueados(message, state)
        return
    await state.set_state(ContasFluxo.aguardando_desbloqueio)
    await message.answer(
        "🗑️ <b>Quem você quer desbloquear?</b>\nDigite o <b>número</b> da lista "
        "(bloqueadas por você).\n<i>Para vários, separe por vírgula. Ex.: 1, 3</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )


@dp.message(ContasFluxo.aguardando_desbloqueio)
async def bloqueados_desbloquear(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    lista = blacklist_captura.manuais()
    numeros = [p for p in (message.text or "").replace(" ", "").split(",") if p]
    if not numeros or not all(p.isdigit() and 1 <= int(p) <= len(lista) for p in numeros):
        await message.answer(f"⚠️ Envie o número da pessoa (de 1 a {len(lista)}). Ex.: <code>1</code> ou "
                             "<code>1, 3</code>", parse_mode="HTML")
        return
    respostas = []
    for i in sorted({int(p) for p in numeros}):
        entrada = lista[i - 1]
        ok, aviso = blacklist_captura.remover(entrada["username"] or str(entrada["user_id"]))
        respostas.append(("✅ " if ok else "❌ ") + aviso)
    await message.answer("\n".join(respostas), parse_mode="HTML")
    await mostrar_bloqueados(message, state)


@dp.message(AutoraisFluxo.menu_principal, F.text == "Regras de Repostagem ♻️")
async def submenu_regras_retorno(message: types.Message, state: FSMContext):
    """Menu das regras do retorno D+X: dias, cota e janela."""
    if message.from_user.id != ADMIN_ID: return
    await message.answer("♻️ <b>Regras de Repostagem</b>\nEscolha o que deseja editar:", reply_markup=teclado_submenu_retorno, parse_mode="HTML")
    # Reancora o estado no menu dos Autorais: chamada de dentro do cancelar_fluxo_global
    # (que limpa o estado) ou depois de Aprovar/Cancelar, o estado ficaria vazio e os
    # botões "Editar Dias" / "Editar Limite" parariam de responder.
    await state.set_state(AutoraisFluxo.menu_principal)

@dp.message(AutoraisFluxo.menu_principal, F.text == "Status do Robô ⏸️")
async def submenu_status_robo(message: types.Message, state: FSMContext):
    """Menu de pausa dos Autorais: repostagem (retorno) e robô completo."""
    config = ler_autorais_config()
    texto_repostagem = "Retomar Repostagem ▶️" if config.get("pausar_repostagem") else "Pausar Repostagem ⏸️"
    texto_robo = "Retomar Robô Completo ▶️" if config.get("pausar_robo_completo") else "Pausar Robô Completo ⏸️"

    teclado_submenu_pausa = montar_teclado([
        [KeyboardButton(text=texto_repostagem)],
        [KeyboardButton(text=texto_robo)],
        [KeyboardButton(text="Voltar ao Menu Autorais 🔙")]
    ])
    await message.answer("⏸️ <b>Controle de Pausa</b>\nSelecione o serviço que deseja pausar ou retomar:", reply_markup=teclado_submenu_pausa, parse_mode="HTML")
    # Mesmo motivo do submenu_regras_retorno: os botões dependem deste estado.
    await state.set_state(AutoraisFluxo.menu_principal)

# Pausa da repostagem (retorno D+X)
@dp.message(AutoraisFluxo.menu_principal, F.text.in_(["Pausar Repostagem ⏸️", "Retomar Repostagem ▶️"]))
async def pedir_confirmacao_repostagem(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_repost=acao)

    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)

    texto = f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> a repostagem automática de vídeos antigos?"
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_pausa_repost)

@dp.message(AutoraisFluxo.aguardando_confirmacao_pausa_repost)
async def processar_pausa_repostagem(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Ação cancelada.")
        await submenu_status_robo(message, state) 
        return

    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    config = ler_autorais_config()
    data = await state.get_data()
    acao = data.get("acao_repost")
    
    config["pausar_repostagem"] = (acao == "pausar")
    salvar_autorais_config(config)

    status = "PAUSADA 🔴" if config["pausar_repostagem"] else "RETOMADA 🟢"
    await message.answer(f"✅ A repostagem automática de vídeos antigos foi <b>{status}</b>.", parse_mode="HTML")
    await submenu_status_robo(message, state)

# Pausa do robô completo (captura e retorno)
@dp.message(AutoraisFluxo.menu_principal, F.text.in_(["Pausar Robô Completo ⏸️", "Retomar Robô Completo ▶️"]))
async def pedir_confirmacao_robo(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_robo=acao)

    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)

    texto = f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> o funcionamento geral do robô Espelhador Isolado?"
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_pausa_robo)

@dp.message(AutoraisFluxo.aguardando_confirmacao_pausa_robo)
async def processar_pausa_robo(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Ação cancelada.")
        await submenu_status_robo(message, state) 
        return

    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    config = ler_autorais_config()
    data = await state.get_data()
    acao = data.get("acao_robo")

    config["pausar_robo_completo"] = (acao == "pausar")
    salvar_autorais_config(config)

    status = "PAUSADO 🔴" if config["pausar_robo_completo"] else "RETOMADO 🟢"
    await message.answer(f"✅ O funcionamento geral do robô Espelhador Isolado foi <b>{status}</b>.", parse_mode="HTML")
    await submenu_status_robo(message, state)

# ----------------------------------------------------
# Origem e destino dos Autorais
# ----------------------------------------------------
@dp.message(F.text == "Voltar ao Menu Autorais 🔙", StateFilter("*"))
async def voltar_menu_autorais(message: types.Message, state: FSMContext):
    await painel_autorais(message, state)

@dp.message(AutoraisFluxo.menu_principal, F.text == "Editar Origem 📥")
async def pedir_origem_autorais(message: types.Message, state: FSMContext):
    logger.info("📥 Solicitando nova origem para vídeos autorais...")
    await message.answer("Envie o <b>ID Numérico, @username ou Link do Telegram Web</b> do grupo de ORIGEM de onde o bot vai puxar os vídeos (Ex: -100123456789 ou https://web.telegram.org/a/#-100...):", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AutoraisFluxo.aguardando_origem)

@dp.message(AutoraisFluxo.aguardando_origem)
async def pedir_topico_autorais(message: types.Message, state: FSMContext):
    """Valida a nova origem e pergunta o tópico (ou usa o que veio no link)."""
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
        
    novo_valor = message.text.strip()
    msg_status = await message.answer("⏳ <b>Validando grupo de origem...</b>", parse_mode="HTML")
    
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, novo_valor)
    
    await msg_status.delete()

    if sucesso:
        # Sem acesso ao grupo, a validação devolve o próprio ID no lugar do nome: usa o
        # nome que o userbot já guardou no cache.
        id_base_exibicao = str(id_final).split(":")[0].strip()
        if str(nome_chat).strip() == id_base_exibicao:
            cache_nomes = ler_cache_nomes_grupos()
            nome_chat = cache_nomes.get(id_base_exibicao, nome_chat)
        await message.answer(f"✅ Origem validada e encontrada: <b>{nome_clicavel(nome_chat, id_final)}</b>", parse_mode="HTML")
        salvar_nome_grupo(id_base_exibicao, nome_chat)
    else:
        import re
        id_final = novo_valor
        if "t.me/c/" in novo_valor:
            so_num = re.search(r't\.me/c/(\d+)', novo_valor)
            if so_num: id_final = f"-100{so_num.group(1)}"
        elif "web.telegram.org" in novo_valor:
             so_num = re.search(r'-(\d+)', novo_valor)
             if so_num: id_final = f"-100{so_num.group(1)}"
             
        await message.answer("⚠️ <b>Aviso de Permissão:</b> O Bot Principal não tem permissão para enxergar este grupo. O ID será salvo, pois a Conta Secundária é quem fará a extração física.", parse_mode="HTML")

    # O link pode trazer o tópico ("-100123:1", vindo do "_1"): então não pergunta de
    # novo e vai direto à confirmação.
    partes_id = str(id_final).split(":")
    origem_base = partes_id[0].strip()
    topico_detectado = int(partes_id[1].strip()) if len(partes_id) > 1 and partes_id[1].strip().isdigit() else None
    
    await state.update_data(nova_origem=origem_base, nome_origem_validado=nome_chat)
    
    if topico_detectado is not None:
        await message.answer(
            f"🔎 <b>Tópico detectado automaticamente pelo link:</b> <code>{topico_detectado}</code>\n"
            "<i>Não precisa digitar nada.</i>",
            parse_mode="HTML"
        )
        await confirmar_origem_autorais(message, state, origem_base, topico_detectado, nome_chat)
        return
    
    await message.answer("Agora, digite o <b>NÚMERO DO TÓPICO (Subcanal)</b> que ele deve monitorar.\n\n<i>Dica: Se os vídeos caem no chat 'Geral', digite <b>1</b>. Se for um canal sem tópicos, digite <b>0</b> para ler tudo.</i>", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AutoraisFluxo.aguardando_topico)

async def confirmar_origem_autorais(message, state, nova_origem, topico_final, nome_novo=None):
    """
    Tela de aprovação da ORIGEM, com o antes e o depois. Serve ao caminho automático
    (tópico no link) e ao manual (tópico digitado).
    """
    await state.update_data(origem_pendente=nova_origem, topico_pendente=topico_final)
    
    config = ler_autorais_config()
    origem_antiga = str(config.get("origem", "Não definida")).split(":")[0].strip()
    topico_antigo = config.get("origem_topico")
    
    nome_novo = nome_novo or nova_origem
    sufixo_novo = f"_{topico_final}" if topico_final else ""
    sufixo_antigo = f"_{topico_antigo}" if topico_antigo else ""
    texto_topico_novo = f"Tópico {topico_final}" if topico_final else "Todos os tópicos"
    texto_topico_antigo = f"Tópico {topico_antigo}" if topico_antigo else "Todos os tópicos"
    
    teclado_confirmacao = teclado_aprovar_cancelar
    
    texto = (
        "⚠️ <b>Confirme a alteração da ORIGEM</b>\n\n"
        f"<b>De:</b> <code>{origem_antiga}{sufixo_antigo}</code> ({texto_topico_antigo})\n"
        f"<b>Para:</b> {nome_novo}\n"
        f"<code>{nova_origem}{sufixo_novo}</code> ({texto_topico_novo})\n\n"
        "O robô passará a escutar exclusivamente este grupo/tópico. Deseja aprovar?"
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_origem)

@dp.message(AutoraisFluxo.aguardando_topico)
async def salvar_origem_autorais(message: types.Message, state: FSMContext):
    """Recebe o tópico da origem (0 = o grupo todo) e vai para a aprovação."""
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
    
    entrada_topico = message.text.strip()
    
    # Tolerante: se colarem o link ou "ID_1" de novo, extrai só o tópico.
    if not entrada_topico.isdigit():
        import re
        achado = re.search(r'[_:/](\d+)\s*$', entrada_topico)
        if achado:
            entrada_topico = achado.group(1)
        else:
            await message.answer("⚠️ Formato inválido! Envie apenas o número do tópico (Ex: 1 ou 0).", reply_markup=teclado_cancelar)
            return
        
    topico = int(entrada_topico)
    topico_final = topico if topico > 0 else None
    
    data = await state.get_data()
    nova_origem = str(data.get("nova_origem")).split(":")[0].strip()
    
    await confirmar_origem_autorais(message, state, nova_origem, topico_final, data.get("nome_origem_validado"))

@dp.message(AutoraisFluxo.aguardando_confirmacao_origem)
async def processar_origem_autorais(message: types.Message, state: FSMContext):
    """Grava a origem e o tópico aprovados."""
    if message.text == "Cancelar ❌":
        await message.answer("❌ Operação cancelada. A origem <b>não</b> foi alterada.", parse_mode="HTML")
        await painel_autorais(message, state)
        return
        
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.")
        return
    
    data = await state.get_data()
    nova_origem = data.get("origem_pendente")
    topico_final = data.get("topico_pendente")
    
    config = ler_autorais_config()
    config["origem"] = nova_origem
    config["origem_topico"] = topico_final
    salvar_autorais_config(config)
    
    logger.info(f"✅ Origem dos vídeos autorais salva: {nova_origem} | Tópico: {topico_final}")
    await message.answer("✅ <b>Origem e Tópico salvos com sucesso!</b>", parse_mode="HTML")
    await painel_autorais(message, state)

@dp.message(AutoraisFluxo.menu_principal, F.text == "Editar Destino 📤")
async def pedir_destino_autorais(message: types.Message, state: FSMContext):
    logger.info("📤 Solicitando novo destino para vídeos autorais...")
    await message.answer("Envie o <b>ID Numérico, @username ou Link do Telegram Web</b> do canal de DESTINO para onde o bot vai enviar os vídeos convertidos (Ex: @meu_canal ou https://web.telegram.org/...):", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AutoraisFluxo.aguardando_destino)

@dp.message(AutoraisFluxo.aguardando_destino)
async def salvar_destino_autorais(message: types.Message, state: FSMContext):
    """Valida o novo destino e pede aprovação; avisa se for o mesmo grupo da origem (laço)."""
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
        
    novo_valor = message.text.strip()
    msg_status = await message.answer("⏳ <b>Validando canal de destino...</b>", parse_mode="HTML")
    
    sucesso, id_final, nome_chat = await validar_e_formatar_alvo(bot, novo_valor)

    await msg_status.delete()

    if sucesso:
        # Mesmo tratamento da origem: o nome real do cache quando a validação devolveu o ID.
        id_base_exibicao = str(id_final).split(":")[0].strip()
        if str(nome_chat).strip() == id_base_exibicao:
            cache_nomes = ler_cache_nomes_grupos()
            nome_chat = cache_nomes.get(id_base_exibicao, nome_chat)
        await message.answer(f"✅ Destino validado: <b>{nome_clicavel(nome_chat, id_final)}</b>", parse_mode="HTML")
        salvar_nome_grupo(id_base_exibicao, nome_chat)
    else:
        import re
        id_final = novo_valor
        if "t.me/c/" in novo_valor:
            so_num = re.search(r't\.me/c/(\d+)', novo_valor)
            if so_num: id_final = f"-100{so_num.group(1)}"
        elif "web.telegram.org" in novo_valor:
             so_num = re.search(r'-(\d+)', novo_valor)
             if so_num: id_final = f"-100{so_num.group(1)}"
             
        await message.answer("⚠️ <b>Aviso:</b> O bot não conseguiu encontrar este destino (verifique se ele é administrador do canal). O ID será salvo mesmo assim.", parse_mode="HTML")

    config = ler_autorais_config()
    destino_antigo = config.get("destino", "Não definido")
    
    # Pede aprovação antes de gravar.
    await state.update_data(destino_pendente=id_final, nome_destino_validado=nome_chat)
    
    nome_novo = nome_chat or id_final
    # Exibe no formato do link do Telegram Web ("-100123_1").
    id_final_exibicao = str(id_final).replace(":", "_")
    destino_antigo_exibicao = str(destino_antigo).replace(":", "_")
    origem_atual = str(config.get("origem", "")).split(":")[0].strip()
    
    aviso_loop = ""
    if origem_atual and str(id_final).split(":")[0].strip() == origem_atual:
        aviso_loop = (
            "\n\n🚨 <b>ATENÇÃO:</b> este destino é o <b>mesmo grupo da origem</b>. "
            "Isso cria um <b>loop infinito</b> (o robô reposta o que ele mesmo publicou). "
            "Só aprove se souber o que está fazendo."
        )
    
    teclado_confirmacao = teclado_aprovar_cancelar
    
    texto = (
        "⚠️ <b>Confirme a alteração do DESTINO</b>\n\n"
        f"<b>De:</b> <code>{destino_antigo_exibicao}</code>\n"
        f"<b>Para:</b> {nome_novo}\n"
        f"<code>{id_final_exibicao}</code>\n\n"
        "Todos os vídeos convertidos passarão a ser publicados aqui. Deseja aprovar?"
        f"{aviso_loop}"
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_destino)

@dp.message(AutoraisFluxo.aguardando_confirmacao_destino)
async def processar_destino_autorais(message: types.Message, state: FSMContext):
    """Grava o destino aprovado."""
    if message.text == "Cancelar ❌":
        await message.answer("❌ Operação cancelada. O destino <b>não</b> foi alterado.", parse_mode="HTML")
        await painel_autorais(message, state)
        return
        
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.")
        return
    
    data = await state.get_data()
    id_final = data.get("destino_pendente")
    
    config = ler_autorais_config()
    config["destino"] = id_final
    salvar_autorais_config(config)
    
    logger.info(f"✅ Destino dos vídeos autorais atualizado para: {id_final}")
    await message.answer(f"✅ <b>Destino atualizado com sucesso!</b>\nOs vídeos convertidos serão enviados instantaneamente para: <code>{str(id_final).replace(':', '_')}</code>", parse_mode="HTML")
    await painel_autorais(message, state)

# ----------------------------------------------------
# Dias de retorno e cota diária (com confirmação)
# ----------------------------------------------------
@dp.message(AutoraisFluxo.menu_principal, F.text == "Editar Dias ⏳")
async def pedir_dias_autorais(message: types.Message, state: FSMContext):
    dias = ler_autorais_config().get("dias_retorno", 15)
    await message.answer(f"Por quantos <b>dias</b> o vídeo deve ficar arquivado e oculto até retornar para o grupo de origem? (Ex: {dias})",
                         parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AutoraisFluxo.aguardando_dias_retorno)

@dp.message(AutoraisFluxo.aguardando_dias_retorno)
async def confirmar_dias_autorais(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
        
    if not message.text.isdigit():
        await message.answer("⚠️ Envie apenas números inteiros.", reply_markup=teclado_cancelar)
        return
        
    novo_valor = int(message.text)
    await state.update_data(novo_valor_dias=novo_valor)
    
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(f"Tem certeza que deseja configurar o retorno para <b>{novo_valor} dias</b>?", parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_dias_retorno)

@dp.message(AutoraisFluxo.aguardando_confirmacao_dias_retorno)
async def processar_dias_autorais(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_retorno(message, state)
        return
        
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    novo_valor = data.get("novo_valor_dias")
    
    config = ler_autorais_config()
    config["dias_retorno"] = novo_valor
    salvar_autorais_config(config)
    
    await message.answer(f"✅ <b>Tempo de Retorno Atualizado!</b>\nOs vídeos interceptados ficarão arquivados por {novo_valor} dias antes de serem postados novamente.", parse_mode="HTML")
    await submenu_regras_retorno(message, state)

@dp.message(AutoraisFluxo.menu_principal, F.text == "Editar Limite 📦")
async def pedir_limite_autorais(message: types.Message, state: FSMContext):
    await message.answer(
        texto_cota_por_dia("Quantos vídeos por dia?", "autorais_cota", cota_dos_autorais()),
        parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AutoraisFluxo.aguardando_limite_videos)

@dp.message(AutoraisFluxo.aguardando_limite_videos)
async def confirmar_limite_autorais(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
        
    faixa = interpretar_faixa_cota(message.text)
    if not faixa:
        await message.answer(aviso_cota_invalida("autorais_cota", cota_dos_autorais()), parse_mode="HTML",
                             reply_markup=teclado_cancelar)
        return

    piso, topo = faixa
    await state.update_data(novo_valor_limite=piso, novo_valor_limite_max=topo)
    
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(f"Tem certeza que deseja definir a cota diária para <b>{rotulo_cota(piso, topo)}</b>?", parse_mode="HTML", reply_markup=teclado_confirmacao)
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_limite_videos)

@dp.message(AutoraisFluxo.aguardando_confirmacao_limite_videos)
async def processar_limite_autorais(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await submenu_regras_retorno(message, state)
        return
        
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    piso = data.get("novo_valor_limite")
    topo = data.get("novo_valor_limite_max", piso)
    
    config = ler_autorais_config()
    config["limite_min"] = piso
    config["limite_max"] = topo
    # Mantém o campo antigo alinhado, para qualquer leitor que ainda o consulte.
    config["limite_videos"] = piso
    salvar_autorais_config(config)
    exemplos.lembrar_faixa("autorais_cota", piso, topo)
    
    await message.answer(f"✅ <b>Cota de Retorno Atualizada!</b>\nO robô arquivará <b>{rotulo_cota(piso, topo)}</b>.", parse_mode="HTML")
    await submenu_regras_retorno(message, state)

# ----------------------------------------------------
# Janela de horário do retorno dos Autorais
# ----------------------------------------------------

@dp.message(AutoraisFluxo.menu_principal, F.text == "Janela de Horário ⏰")
async def pedir_janela_autorais(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return

    config = ler_autorais_config()
    inicio = config.get("inicio", 10)
    fim = config.get("fim", 20)

    await message.answer(
        f"Defina a <b>Janela de Horário</b> em que os vídeos de retorno podem ser postados.\n\n"
        f"Envie no formato <code>Inicio-Fim</code> (Exemplo: <code>{exemplos.janela('autorais', inicio, fim, '8-22')}</code>) "
        "ou clique no botão para rodar 24h.\n"
        f"<i>Janela atual: {inicio}h às {fim}h</i>",
        parse_mode="HTML",
        reply_markup=teclado_janela_dia_todo
    )
    await state.set_state(AutoraisFluxo.aguardando_janela_autorais)

@dp.message(AutoraisFluxo.aguardando_janela_autorais)
async def confirmar_janela_autorais(message: types.Message, state: FSMContext):
    """Valida a janela ("8-22" ou dia todo) e pede aprovação, com o espaçamento aproximado."""
    import re

    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return

    texto = message.text.strip()

    if texto == "Dia Todo (24h) 🕛" or texto.lower() == "dia todo":
        inicio, fim = 0, 24
    else:
        match = re.match(r"^(\d{1,2})\s*-\s*(\d{1,2})$", texto)
        if not match:
            config = ler_autorais_config()
            exemplo = exemplos.janela("autorais", config.get("inicio", 10), config.get("fim", 20), "8-22")
            await message.answer(f"⚠️ Formato inválido! Use exatamente como no exemplo: <code>{exemplo}</code>.",
                                 parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
            return
        inicio, fim = map(int, match.groups())
        if inicio >= fim or inicio < 0 or fim > 24:
            await message.answer("⚠️ Valores inválidos! A hora de início precisa ser menor que a do fim (0 a 24).", reply_markup=teclado_janela_dia_todo)
            return

    limite = ler_autorais_config().get("limite_videos", 5)
    minutos_janela = (fim - inicio) * 60
    espaco = int(minutos_janela / limite) if limite else 0

    await state.update_data(janela_inicio=inicio, janela_fim=fim)

    texto_exibicao = "24 horas por dia" if inicio == 0 and fim == 24 else f"entre {inicio}h e {fim}h"
    teclado_conf = teclado_aprovar_cancelar
    await message.answer(
        f"Confirmar a janela de postagem <b>{texto_exibicao}</b>?\n\n"
        f"<i>Com {limite} vídeos/dia, dará cerca de {espaco} minutos entre um vídeo e outro.</i>",
        parse_mode="HTML",
        reply_markup=teclado_conf
    )
    await state.set_state(AutoraisFluxo.aguardando_confirmacao_janela_autorais)

@dp.message(AutoraisFluxo.aguardando_confirmacao_janela_autorais)
async def processar_janela_autorais(message: types.Message, state: FSMContext):
    """Grava a janela aprovada; vale a partir do próximo agendamento."""
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada. A janela <b>não</b> foi alterada.", parse_mode="HTML")
        await submenu_regras_retorno(message, state)
        return

    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.")
        return

    data = await state.get_data()
    inicio = data.get("janela_inicio")
    fim = data.get("janela_fim")

    config = ler_autorais_config()
    config["inicio"] = inicio
    config["fim"] = fim
    salvar_autorais_config(config)
    exemplos.lembrar_janela("autorais", inicio, fim)

    logger.info(f"✅ Janela de postagem dos Autorais atualizada para {inicio}h-{fim}h.")

    texto_exibicao = "24 horas por dia" if inicio == 0 and fim == 24 else f"entre as {inicio}h e as {fim}h"
    await message.answer(
        f"✅ <b>Janela de Postagem Salva!</b>\n"
        f"Os vídeos de retorno serão distribuídos {texto_exibicao}.\n\n"
        f"<i>Vale a partir do próximo agendamento. Vídeos que já têm horário cravado mantêm o horário antigo.</i>",
        parse_mode="HTML"
    )
    await submenu_regras_retorno(message, state)

# Feed central dos achadinhos: todo achadinho cai no tópico do seu nicho E também
# aqui. Os tópicos por categoria servem quem quer só uma delas; o feed é a vitrine
# cheia para quem acabou de entrar. ESPELHO_ACHADINHOS_DESTINO = None desliga.
ESPELHO_ACHADINHOS_DESTINO = "-1004460669033"
ESPELHO_ACHADINHOS_TOPICO = "247"


async def espelhar_no_feed_central(msg_original, legenda, destino_original, thread_original):
    """
    Republica o achadinho no feed central reaproveitando o file_id do primeiro envio
    (nada é baixado nem enviado de novo). Falha aqui nunca derruba a postagem principal.
    """
    if not ESPELHO_ACHADINHOS_DESTINO:
        return

    thread_espelho = None
    if ESPELHO_ACHADINHOS_TOPICO and str(ESPELHO_ACHADINHOS_TOPICO) != "0":
        thread_espelho = int(ESPELHO_ACHADINHOS_TOPICO)

    # O nicho já posta no próprio feed central: não duplica.
    if str(destino_original) == str(ESPELHO_ACHADINHOS_DESTINO) and thread_original == thread_espelho:
        logger.info("🪞 [Achadinhos] Nicho já aponta para o feed central. Espelho dispensado.")
        return

    try:
        file_id = msg_original.photo[-1].file_id
        await asyncio.sleep(random.randint(2, 5))
        await bot.send_photo(
            chat_id=ESPELHO_ACHADINHOS_DESTINO,
            photo=file_id,
            caption=legenda,
            parse_mode="HTML",
            message_thread_id=thread_espelho,
            disable_notification=True,  # a oferta já tocou no tópico dela
            reply_markup=getattr(msg_original, "reply_markup", None)
        )
        logger.info(f"🪞 [Achadinhos] Espelhado no feed central (tópico {ESPELHO_ACHADINHOS_TOPICO}).")
    except Exception as e:
        logger.warning(f"⚠️ [Achadinhos] Falha ao espelhar no feed central: {e}. A postagem principal foi entregue normalmente.")


# Achados do dia: só o que passa do piso de desconto. Sem chamada extra à API: o
# garimpo já ordena por desconto, então o item escolhido já é o de maior desconto
# da busca; aqui só confere a régua e espelha num tópico próprio.
ACHADOS_DESTINO = "-1004460669033"
ACHADOS_TOPICO = "393"  # tópico "Achados do Dia"; 0 desliga
ACHADOS_PISO_DESCONTO = 60  # % mínimo de desconto para virar "achado"
ACHADOS_PULA_FEED_CENTRAL = False  # True = o achado NÃO vai também para o feed central


async def espelhar_achado_do_dia(msg_original, legenda, taxa_desconto, destino_original, thread_original):
    """
    Republica no tópico de achados quando o desconto passa do piso, reaproveitando o
    file_id. Falha aqui nunca derruba a postagem principal.
    """
    if not ACHADOS_TOPICO or str(ACHADOS_TOPICO) == "0":
        return

    try:
        taxa = int(taxa_desconto or 0)
    except (TypeError, ValueError):
        return
    if taxa < ACHADOS_PISO_DESCONTO:
        return

    thread_alvo = int(ACHADOS_TOPICO)
    if str(destino_original) == str(ACHADOS_DESTINO) and thread_original == thread_alvo:
        return  # o nicho já publica aqui, não duplica

    try:
        file_id = msg_original.photo[-1].file_id
        await asyncio.sleep(random.randint(2, 5))
        await bot.send_photo(
            chat_id=ACHADOS_DESTINO,
            photo=file_id,
            caption=f"🔥 <b>ACHADO DO DIA · -{taxa}% OFF</b>\n\n{legenda}",
            parse_mode="HTML",
            message_thread_id=thread_alvo,
            disable_notification=True,  # a oferta já tocou no tópico dela
            reply_markup=getattr(msg_original, "reply_markup", None)
        )
        logger.info(f"🔥 [Achados] Oferta de -{taxa}% espelhada no tópico de achados.")
    except Exception as e:
        logger.warning(f"⚠️ [Achados] Falha ao espelhar: {e}. A postagem principal foi entregue.")


def extrair_destino_e_topico(texto):
    """
    Aceita link do Telegram Web, link t.me/c/ ou o ID cru e devolve (destino,
    thread_id). Devolve (None, None) quando não reconhece, inclusive no link público
    t.me/nomedogrupo, que não traz o ID numérico.
    """
    texto = (texto or "").strip()

    # web.telegram.org/a/#-1004460669033_195  (o _195 é opcional)
    m = re.search(r"#(-100\d+)(?:_(\d+))?", texto)
    if m:
        return m.group(1), m.group(2) or "0"

    # t.me/c/4460669033/195: neste formato o -100 vem omitido
    m = re.search(r"t\.me/c/(\d+)(?:/(\d+))?", texto)
    if m:
        return f"-100{m.group(1)}", m.group(2) or "0"

    # ID cru: -1004460669033, -1004460669033_195 ou -1004460669033:195
    m = re.fullmatch(r"(-?\d{6,})(?:[_:](\d+))?", texto)
    if m:
        destino = m.group(1)
        if not destino.startswith("-"):
            destino = f"-100{destino}"
        return destino, m.group(2) or "0"

    return None, None

# ----------------------------------
# Gerador de Achadinhos: garimpa ofertas na API da Shopee e publica nos nichos
# ----------------------------------
def ler_achadinhos_config():
    """achadinhos_config: nichos (nome, destino, tópico, palavras-chave), janela e sorteio."""
    return db.ler_config("achadinhos_config", {"nichos": []}, arquivo_legado="achadinhos_config.json")

def salvar_achadinhos_config(dados):
    db.salvar_config("achadinhos_config", dados)

def achadinho_ja_enviado(item_id):
    """Se o produto já foi publicado alguma vez (memória permanente, sem limite de tamanho)."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT 1 FROM achadinhos_enviados WHERE item_id = ?", (str(item_id),))
            achou = cursor.fetchone() is not None
        return achou
    except Exception as e:
        logger.error(f"❌ [Achadinhos] Erro ao consultar histórico: {e}")
        return True  # na dúvida, considera já enviado: melhor pular do que repetir

def registrar_achadinho_enviado(item_id, nicho=""):
    """Guarda o produto na memória de publicados."""
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("INSERT OR IGNORE INTO achadinhos_enviados (item_id, data_envio, nicho) VALUES (?, ?, ?)",
                           (str(item_id), datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S"), nicho))
    except Exception as e:
        logger.error(f"❌ [Achadinhos] Erro ao registrar envio: {e}")

# Retenção da memória: 5 anos. Produto mais antigo que isso já mudou de preço ou
# saiu de linha; se reaparecer, vale como oferta nova.
ANOS_RETENCAO_ACHADINHOS = 5

def limpar_achadinhos_antigos():
    """Apaga da memória os produtos publicados há mais de ANOS_RETENCAO_ACHADINHOS anos."""
    try:
        corte = (datetime.now(fuso_horario) - timedelta(days=ANOS_RETENCAO_ACHADINHOS * 365)).strftime("%Y-%m-%d %H:%M:%S")
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("DELETE FROM achadinhos_enviados WHERE data_envio < ?", (corte,))
            removidos = cursor.rowcount
        if removidos > 0:
            logger.info(f"🧹 [Achadinhos] {removidos} produto(s) com mais de {ANOS_RETENCAO_ACHADINHOS} anos removidos da memória.")
    except Exception as e:
        logger.error(f"❌ [Achadinhos] Erro na limpeza por idade: {e}")

def total_achadinhos_enviados():
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT COUNT(*) FROM achadinhos_enviados")
            total = cursor.fetchone()[0]
        return total
    except Exception:
        return 0

# Preço "de/por": a API só devolve o preço ATUAL e a taxa de desconto; o valor
# antigo é deduzido daí.
# Nenhuma promete o que o robô não conferiu ("baixou de novo", "oferta relâmpago", "corre que acaba").
ABERTURAS_ACHADINHO = [
    "😍 Olha esse preço!", "🔥 Achadinho do dia!", "🔎 Garimpei essa pra você!",
    "🛒 Vale dar uma olhada!", "🤩 Achei e trouxe pra você!", "✨ Olha o que eu achei hoje!",
    "👀 Essa passou batido, olha só!", "💰 Boa pra economizar!",
]
# A oferta do garimpo: o desconto mínimo e quantas palavras do nicho ele tenta até achar um anúncio bom. A nota e os
# vendidos mínimos são os da prova do produto (legendas.prova_do_produto), como na Shopee Vídeo. Decisão do Claude pela
# P449 1 (22/12/2026): DECISOES.md, Grupo Público e Achadinhos.
DESCONTO_DO_ACHADINHO, PALAVRAS_POR_GARIMPO = 15, 3
# O nome do produto no post: o curto da IA ou, sem ele, o do anúncio cortado numa palavra.
MAXIMO_DO_NOME_DO_ACHADINHO = 60


def formatar_brl(valor):
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def preco_de_por(preco, taxa):
    """
    Devolve (preco_antigo, preco_atual, taxa). O antigo vem None quando a taxa não
    permite deduzir com segurança.
    """
    try:
        atual = float(str(preco).replace(",", "."))
        taxa = int(taxa or 0)
    except (TypeError, ValueError):
        return None, None, 0
    if taxa <= 0 or taxa >= 100:
        return None, atual, 0
    return atual / (1 - taxa / 100), atual, taxa


async def escolher_achadinho(palavras):
    """
    (a oferta, a palavra da busca) da vez de um nicho: inédita, com o DESCONTO_DO_ACHADINHO, de anúncio com a nota e
    os vendidos da prova_do_produto e sem o preço de um acessório (precos_vistos.preco_de_acessorio); entre elas, a que
    está no menor preço que os robôs já viram, depois a de maior desconto, e por último a que já esteve mais barata
    (precos_vistos: o desconto de um preço que subiu antes). Sem nenhuma na palavra sorteada, tenta outras do nicho, até
    PALAVRAS_POR_GARIMPO. O produto que parece réplica (replicas.fora), nunca. (None, a última palavra) quando não há.
    """
    palavra, fora = "", replicas.fora()
    for palavra in random.sample(palavras, min(len(palavras), PALAVRAS_POR_GARIMPO)):
        ofertas = await buscar_ofertas_shopee(palavra, limite=40)        # 40 produtos por busca, para ter amostra
        vistos = precos_vistos.dos_dias_antes([oferta.get("itemId") for oferta in ofertas])
        ofertas.sort(key=lambda oferta: (precos_vistos.situacao(oferta, vistos.get(str(oferta.get("itemId")))),
                                         int(oferta.get("priceDiscountRate") or 0)), reverse=True)
        for oferta in ofertas:
            if (int(oferta.get("priceDiscountRate") or 0) >= DESCONTO_DO_ACHADINHO
                    and not precos_vistos.preco_de_acessorio(oferta)
                    and legendas.prova_do_produto((oferta.get("ratingStar"), oferta.get("sales")))
                    and str(oferta.get("itemId")) not in fora and not achadinho_ja_enviado(str(oferta.get("itemId")))):
                return oferta, palavra
    return None, palavra


# Uma vez por dia, o achadinho é um produto que já vendeu pelos vídeos do Rafael na Shopee Vídeo, escolhido pelas vendas, e
# não pela busca. O post é igual aos outros e não diz isso: o que vende para ele não vai à vista dos outros afiliados.
# Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Grupo Público e Achadinhos.
DIAS_DO_QUE_VENDEU, CONSULTAS_DO_DIA = 30, 5
PROCESSO_DO_QUE_VENDEU = "achadinho: o que já vendeu"


async def _primeira_oferta_boa(itens):
    """
    (a oferta do 1º produto da lista que ainda não virou achadinho e passa nas regras dos outros (a nota, os vendidos e o preço que não
    é de um acessório) ou None, o resultado para o registro), em até CONSULTAS_DO_DIA consultas. O que parece réplica fica de fora.
    """
    fora = replicas.fora()
    novos = [item for item in itens if str(item) not in fora and not achadinho_ja_enviado(item)]
    for item in novos[:CONSULTAS_DO_DIA]:
        oferta = await api_shopee.oferta_do_item(item)
        if (oferta and legendas.prova_do_produto((oferta.get("ratingStar"), oferta.get("sales")))
                and not precos_vistos.preco_de_acessorio(oferta)):
            return oferta, "oferta achada"
    return None, "nenhum bom" if novos else "nenhum novo"


def _uma_vez_por_dia(chave, agora):
    """True na 1ª vez do dia para esta chave da config dos Achadinhos, que fica marcada; False nas outras."""
    hoje, config = agora.strftime("%Y-%m-%d"), ler_achadinhos_config()
    if config.get(chave) == hoje:
        return False
    config[chave] = hoje
    salvar_achadinhos_config(config)
    return True


async def achadinho_do_que_vendeu(agora=None):
    """
    A oferta do produto que mais vendeu pelos vídeos da Shopee Vídeo nos últimos DIAS_DO_QUE_VENDEU dias e que ainda não
    virou achadinho (_primeira_oferta_boa), uma vez por dia. None sem nenhum: o ciclo segue pela busca do nicho.
    """
    agora = agora or datetime.now(fuso_horario)
    if not _uma_vez_por_dia("vendeu_em", agora):
        return None
    desde = (agora - timedelta(days=DIAS_DO_QUE_VENDEU)).strftime("%Y-%m-%d")
    vendidos, falsos = vendas.vendidos_pelos_videos(ler_banco_pedidos(), desde), robo_shopee_video.ditos_falsos()
    oferta, resultado = await _primeira_oferta_boa(sorted((item for item in vendidos if str(item) not in falsos),
                                                          key=lambda item: (-vendidos[item], item)))
    registro_processos.registrar("bot_mestre", PROCESSO_DO_QUE_VENDEU, resultado, ok=True if oferta else None)
    return oferta


# E um por dia é um produto das lojas das Ofertas Exclusivas da conta dele, as que pagam mais por venda: primeiro o que já tem vídeo
# dele na Shopee Vídeo, que vai com o link do vídeo, e depois o que mais vale. O post não diz isso. Decisão do Claude pela P449 1
# (25/12/2026): DECISOES.md, Grupo Público e Achadinhos.
PROCESSO_DA_EXCLUSIVA = "achadinho: ofertas exclusivas"


async def achadinho_da_exclusiva(agora=None):
    """
    A oferta de um produto das Ofertas Exclusivas (ofertas_exclusivas, a lista que a busca dos vídeos renova todo dia) que ainda não
    virou achadinho (_primeira_oferta_boa), uma vez por dia. None sem nenhum: o ciclo segue pela busca do nicho.
    """
    if not _uma_vez_por_dia("exclusiva_em", agora or datetime.now(fuso_horario)):
        return None
    itens = [str(produto["id"]) for produto in ofertas_exclusivas.ler().get("produtos") or []]
    oferta, resultado = await _primeira_oferta_boa(sorted(itens, key=lambda item: not robo_shopee_video.video_do_produto(item)))
    registro_processos.registrar("bot_mestre", PROCESSO_DA_EXCLUSIVA, resultado, ok=True if oferta else None)
    return oferta


# E um achadinho por dia é um produto da próxima data do comércio, de 30 a 3 dias antes dela, como na escolha dos vídeos da
# Shopee Vídeo (P310 1 e P460 2): em janeiro, a mochila e o estojo. Decisão do Claude pela P449 1 (25/12/2026):
# DECISOES.md, Grupo Público e Achadinhos.
PROCESSO_DA_EPOCA = "achadinho: a época"


async def achadinho_da_epoca(agora=None):
    """
    A oferta de um produto da próxima data do comércio (epocas), pelas palavras dela e com as mesmas regras dos outros
    (escolher_achadinho), uma vez por dia (a chave epoca_em da config). None sem data perto ou sem oferta boa.
    """
    agora = agora or datetime.now(fuso_horario)
    epoca = epocas.proxima_epoca(agora)
    if not epoca or not _uma_vez_por_dia("epoca_em", agora):
        return None
    oferta, _palavra = await escolher_achadinho(epocas.na_shopee(epoca[1]))
    registro_processos.registrar("bot_mestre", PROCESSO_DA_EPOCA, "oferta achada" if oferta else "nenhuma oferta boa", epoca[1],
                                 ok=True if oferta else None)
    return oferta


# E dois por dia, um de cada metade dele, são produtos que o clima da estação faz vender mais (epocas.PALAVRAS_DO_CLIMA): o ventilador no
# verão, o cobertor já no outono. Pedido do Rafael (30/12/2026): DECISOES.md, Grupo Público e Achadinhos.
PROCESSO_DO_CLIMA = "achadinho: o clima"


async def achadinho_do_clima(agora=None):
    """A oferta de um produto do clima de agora, com as regras dos outros (escolher_achadinho), uma vez até as 15h e outra depois."""
    agora = agora or datetime.now(fuso_horario)
    if not _uma_vez_por_dia("clima_em" if agora.hour < 15 else "clima_da_tarde_em", agora):
        return None
    estacao = epocas.estacao(agora)[1]
    oferta, _palavra = await escolher_achadinho(epocas.na_shopee(estacao))
    registro_processos.registrar("bot_mestre", PROCESSO_DO_CLIMA, "oferta achada" if oferta else "nenhuma oferta boa", estacao,
                                 ok=True if oferta else None)
    return oferta


# O preço de cada peça de um kit no post, com a quantidade que o nome do produto diz. Decisão do Claude pela P449 1:
# DECISOES.md, Grupo Público e Achadinhos.
MAXIMO_DE_PECAS = 30
_QUANTIDADE_DO_KIT = re.compile(
    r"\b(?:kit|conjunto|jogo|pacote|combo)\s+(?:com\s+|de\s+|c/\s*)?(\d{1,3})\b"
    r"(?!\s*(?:em\b|x\b|ml\b|l\b|cm\b|mm\b|m\b|kg\b|g\b|w\b|v\b|[%,./]))"
    r"|\b(\d{1,3})\s+(?:pe[çc]as|pares|unidades|itens)\b", re.IGNORECASE)


def preco_de_cada_peca(nome, preco):
    """
    "🧮 Sai a R$ 12,67 cada" para o kit de 2 a MAXIMO_DE_PECAS peças; "" sem a quantidade no nome, com duas
    quantidades nele ou com um sinal de mais ("3 camisetas + 2 bermudas"). O centavo sobe, para nunca prometer menos.
    """
    quantos = {int(a or b) for a, b in _QUANTIDADE_DO_KIT.findall(str(nome or ""))}
    if not preco or "+" in str(nome) or len(quantos) != 1 or not 2 <= max(quantos) <= MAXIMO_DE_PECAS:
        return ""
    return f"🧮 Sai a <b>{formatar_brl(math.ceil(round(preco * 100 / max(quantos), 4)) / 100)}</b> cada"


PROCESSO_DO_VIDEO = "achadinho: vídeo do produto"


async def video_do_achadinho(item, nicho):
    """
    O link do vídeo do Rafael na Shopee Vídeo com o produto do achadinho (robo_shopee_video.video_do_produto), convertido
    com a etiqueta dos Achadinhos e a do vídeo; "" sem o vídeo ou com a conversão que não sai. A prova em vídeo tira a
    desconfiança do preço baixo e leva gente ao perfil dele. Decisão do Claude pela P449 1:
    DECISOES.md, Grupo Público e Achadinhos.
    """
    link = robo_shopee_video.video_do_produto(item)
    if not link:
        return ""
    convertido = await converter_link_shopee(link, [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.VIDEO, nicho], avisar_falha=False)
    certo = bool(convertido) and convertido != link
    registro_processos.registrar("bot_mestre", PROCESSO_DO_VIDEO, "com o link" if certo else "link não converteu", ok=certo)
    return convertido if certo else ""


def montar_legenda_achadinho(nome, preco, taxa, prova, link, gancho=None, varios_precos=False, menor_preco="", video=""):
    """
    A 1ª linha é o produto com o preço, porque a notificação do celular e a lista de conversas só mostram o começo do
    post; a chamada da IA (gancho) vem embaixo. Decisão do Claude pela P449 1: DECISOES.md, Grupo Público e Achadinhos.
    O preço é montado por código, nunca pela IA: o número sai sempre exato e o layout não quebra quando a IA falha.
    prova: a nota e os vendidos do anúncio (legendas.prova_do_produto). Com varios_precos (o preço muda com a cor ou o
    tamanho), o preço é "a partir de", sem o "De" de antes, que seria de outra opção. menor_preco: a frase do
    precos_vistos, só quando o preço de agora é o menor que os robôs viram. video: o link de video_do_achadinho.
    """
    # O sinal de menor num nome de anúncio ou na linha da IA quebraria o HTML, e o post não sairia.
    nome, gancho = html_escape(str(nome), quote=False), html_escape(gancho, quote=False) if gancho else gancho
    gancho = gancho or random.choice(ABERTURAS_ACHADINHO)
    original, atual, taxa = preco_de_por(preco, taxa)
    if atual is None:
        return f"📦 <b>{nome}</b>\n{gancho}\n\n🔗 <b>Confira a oferta aqui</b> 👇\n{link}"

    # O espaço que não quebra: o R$ nunca fica sozinho no fim da linha.
    valor = formatar_brl(atual).replace(" ", "\u00a0")
    linhas = [f"📦 <b>{nome}</b> {'a partir de' if varios_precos else 'por'} <b>{valor}</b>", gancho]
    do_preco = []
    if original and taxa >= 5:
        antes = "" if varios_precos else f"💸 De <s>{formatar_brl(original)}</s>  ·  "
        do_preco.append(f"{antes}🔥 <b>-{taxa}% OFF</b>")
    cada = "" if varios_precos else preco_de_cada_peca(nome, atual)
    if cada:
        do_preco.append(cada)
    if menor_preco:
        do_preco.append(menor_preco)
    if prova:
        do_preco.append(prova)
    if video:
        do_preco.append(f'🎬 <a href="{html_escape(video)}">Veja o produto em vídeo</a>')
    if do_preco:
        linhas += ["", *do_preco]
    linhas += ["", "🔗 <b>Confira a oferta aqui</b> 👇", link, "", "<i>⏳ Preço e estoque podem mudar.</i>"]
    return "\n".join(linhas)


async def botao_do_achadinho(link_original, nicho, nome, preco, varios_precos=False):
    """
    O Mandar no WhatsApp 💬 embaixo do achadinho: o produto com o preço e o link dele, com a etiqueta de quem veio por um
    amigo (rotinas.ETIQUETA_DO_AMIGO), e o convite da Central embaixo. None quando a conversão não sai: o achadinho vai só
    com o Ver na Shopee 🛒, que abre o link do post.
    """
    _antes, atual, _taxa = preco_de_por(preco, 0)
    convertido = await converter_link_shopee(
        link_original, [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.FOTO, nicho, rotinas.ETIQUETA_DO_AMIGO], avisar_falha=False)
    if not convertido or convertido == link_original:
        return None
    por = f" {'a partir de' if varios_precos else 'por'} {formatar_brl(atual)}" if atual else ""
    return botoes_para_um_amigo(f"{nome}{por} na Shopee:", convertido, depois=convite_da_central())


PROCESSO_DA_ARTE = "achadinho: foto"


async def por_o_preco_na_foto(caminho, preco, taxa, varios_precos=False):
    """
    A foto do achadinho com o preço na faixa de baixo (arte_do_achadinho), no mesmo arquivo. Sem o preço ou com a foto que
    não abre, ela vai como veio: a arte nunca impede o post.
    """
    antes, atual, taxa = preco_de_por(preco, taxa)
    if atual is None:
        return
    try:
        with open(caminho, "rb") as arquivo:
            foto = arquivo.read()
        # No texto, o "De" de antes só vai com o preço de uma opção só, e com o desconto que aparece.
        com_antes = formatar_brl(antes) if antes and not varios_precos and taxa >= arte_do_achadinho.DESCONTO_NA_FAIXA else ""
        pronta = await asyncio.to_thread(arte_do_achadinho.montar, foto, formatar_brl(atual), com_antes, taxa, varios_precos)
        with open(caminho, "wb") as arquivo:
            arquivo.write(pronta)
    except Exception as e:
        logger.warning(f"⚠️ [Achadinhos] A foto vai sem o preço ({type(e).__name__}).")
        registro_processos.registrar("bot_mestre", PROCESSO_DA_ARTE, "como veio", type(e).__name__)
        return
    registro_processos.registrar("bot_mestre", PROCESSO_DA_ARTE, "com o preço", ok=True)


def _palavras_do_nome(nome):
    """
    (as palavras, os números) de um nome, para comparar: as palavras de 4 letras ou mais, sem acento e só pelo começo
    (relógio e relógios são a mesma).
    """
    limpo = unicodedata.normalize("NFKD", str(nome or "").lower()).encode("ascii", "ignore").decode()
    return {p[:5] for p in re.findall(r"[a-z]{4,}", limpo)}, set(re.findall(r"\d+", limpo))


def nome_do_achadinho(curto, anuncio):
    """
    O nome do produto no post: o curto da IA, quando ele fala do mesmo produto (uma palavra do anúncio, e nenhum número
    que não esteja nele) e cabe em MAXIMO_DO_NOME_DO_ACHADINHO; senão, o do anúncio, limpo e cortado numa palavra.
    """
    curto = com_os_acentos(limpar_nome_produto(str(curto or "").strip().strip("\"'")), anuncio)
    (palavras, numeros), (do_anuncio, numeros_dele) = _palavras_do_nome(curto), _palavras_do_nome(anuncio)
    if 8 <= len(curto) <= MAXIMO_DO_NOME_DO_ACHADINHO and palavras & do_anuncio and numeros <= numeros_dele:
        return curto
    return limpar_nome_produto(anuncio, limite=MAXIMO_DO_NOME_DO_ACHADINHO) or "Produto Exclusivo"


# A busca por palavra traz produto de fora do nicho (em 22/12/2026, um farol de carro foi para Celular e Acessórios): no
# mesmo pedido dos textos, a IA diz em que tópico ele combina, e o que não combina com nenhum vai só ao feed central, que
# é de tudo. Decisão do Claude pela P449 1: DECISOES.md, Grupo Público e Achadinhos.
SEM_TOPICO_CERTO = 0
PROCESSO_DO_TOPICO = "achadinho: tópico"


def _pedido_do_topico(topicos, da_busca):
    """
    A 3ª linha do pedido à IA: o número do tópico do produto, com o da busca (da_busca, de 1 em diante) de palpite; None no
    produto que não veio de uma busca (achadinho_do_que_vendeu).
    """
    if len(topicos) < 2:
        return ""
    lista = "; ".join(f"{numero} = {nome}" for numero, nome in enumerate(topicos, 1))
    palpite = (f" A busca o achou para o {da_busca}: só mude quando ele claramente não é desse assunto (um farol de carro não "
               "é acessório de celular).") if da_busca else ""
    return (f"Linha 3: só um número, o do tópico do canal em que quem quer esse produto o procuraria: {lista}; ou "
            f"{SEM_TOPICO_CERTO}, quando ele não combina com nenhum.{palpite}\n")


def nicho_do_produto(numero, nicho, vizinhos):
    """
    Onde o produto vai: o nicho do número que a IA disse, na ordem de vizinhos (os do mesmo grupo); sem a resposta dela
    ou com um número que não existe, o da busca (nicho); e, sem nenhum que combine, só o feed central.
    """
    if numero == SEM_TOPICO_CERTO and ESPELHO_ACHADINHOS_DESTINO:
        return {"nome": "ofertas", "destino": ESPELHO_ACHADINHOS_DESTINO, "thread_id": ESPELHO_ACHADINHOS_TOPICO}
    return vizinhos[numero - 1] if numero and 1 <= numero <= len(vizinhos) else nicho


# Quem vende cópia tira a marca do nome do anúncio e deixa o logo no produto ou na caixa. A foto vai no mesmo pedido dos textos, sem
# gastar outro da cota da IA, e o produto que parece réplica (replicas.suspeita) dá lugar ao próximo, até OFERTAS_POR_GARIMPO.
# Decisão do Claude (P449 1): DECISOES.md, Grupo Público e Achadinhos.
OFERTAS_POR_GARIMPO, LADO_DA_FOTO_NA_IA = 3, 640
SEM_MARCA_NA_FOTO = re.compile(r"\W*(?:nenhum|n[ãa]o\b|sem\b|vazio|nada\b)", re.IGNORECASE)


def _foto_para_a_ia(foto):
    """[(a foto do anúncio menor, em JPEG, o tipo)] para o pedido à IA; [] quando ela não abre."""
    from PIL import Image
    try:
        with Image.open(io.BytesIO(foto or b"")) as imagem:
            menor = imagem.convert("RGB")
        menor.thumbnail((LADO_DA_FOTO_NA_IA, LADO_DA_FOTO_NA_IA))
        saida = io.BytesIO()
        menor.save(saida, "JPEG", quality=85)
        return [(saida.getvalue(), "image/jpeg")]
    except Exception:
        return []


async def textos_do_achadinho(anuncio, topicos=(), da_busca=1, foto=None, visto=None):
    """
    (a chamada, o nome curto do produto, o número do tópico dele) da IA para o anúncio, num pedido só. topicos: os nomes
    dos nichos do grupo; da_busca: o número do que o achou. Com a foto do anúncio (bytes), visto recebe a "marca" que a IA
    vê no produto. Sem a IA, uma abertura pronta (repete menos que um texto fixo), o nome do anúncio cortado
    (nome_do_achadinho) e None no tópico.
    """
    logger.info("🧠 [Achadinhos] Estruturando estratégia de Copywriting para o produto...")
    linha_do_topico, imagens = _pedido_do_topico(topicos, da_busca), _foto_para_a_ia(foto)
    da_marca = 3 + bool(linha_do_topico)
    linha_da_marca = (f"Linha {da_marca}: só o nome da marca famosa, do time ou do personagem de desenho cujo nome ou logotipo aparece no "
                      "produto da foto ou na caixa dele; ou \"nenhuma\". Não conta a marca que quase ninguém conhece nem a da loja.\n"
                      ) if imagens else ""
    texto_gerado = await gerar_texto_gemini(
        f"O anúncio de um produto da Shopee tem este nome: {anuncio}\n\n"
        f"Responda em exatamente {2 + bool(linha_do_topico) + bool(imagens)} linhas, sem aspas, sem número na frente e sem mais nada:\n"
        "Linha 1: uma chamada curta (no máximo 8 palavras) para um canal de ofertas do Telegram. Comece com um emoji "
        "que combine com o produto. Foque no benefício ou no desejo que ele desperta, não no preço. Quando for algo de que a "
        "pessoa costuma levar mais de um (roupa de cama, meia, pote, toalha), pode sugerir isso, como \"Leve um para cada "
        "quarto\". Fale como gente, sem palavra difícil. PROIBIDO citar qualquer valor, porcentagem, desconto, frete ou "
        f"prazo. Hoje é {rotinas.epoca_do_ano(datetime.now(fuso_horario))}: nada de outra época do ano (a aula nas férias, o frio no "
        "calor, a festa que já passou). A data é só para não errar: não cite as férias nem a estação, a não ser que o produto seja mesmo dela (a boia, "
        "o biquíni, o ventilador). Não prometa saúde, nem que dura, não estraga ou não machuca, nem o resultado no corpo de quem "
        "usa: no produto de cabelo ou de pele, fale do momento de usar (\"Aquele cuidado antes de dormir\"), e não do que ele "
        "faria (o cabelo mais forte, a pele sem manchas).\n"
        "Linha 2: o nome do produto em até 45 letras, como quem compra procura: o que ele é e, quando o anúncio diz, a "
        "quantidade, o tamanho ou a cor. Só o que está no anúncio, sem marca, sem emoji e sem palavra de propaganda.\n"
        + linha_do_topico + linha_da_marca +
        f"\nExemplo{' das linhas 1 e 2' if linha_do_topico or imagens else ''}, para \"Conjunto De Relógios Femininos De 6 Peças , "
        "De Quartzo Com Pulseira De Liga Unissex\":\n"
        "⌚ O kit perfeito pra cada look do dia\n"
        "Kit com 6 Relógios Femininos de Quartzo", *([imagens] if imagens else []))
    # O "Linha 1:" que a IA às vezes repete não vai ao post.
    linhas = [re.sub(r"^(?:linha\s*[1-4]\s*[:.)-]|[12][.)](?=\s*\D))\s*", "", linha.strip(), flags=re.IGNORECASE).strip('"')
              for linha in str(texto_gerado or "").splitlines() if linha.strip()]
    # A festa que já passou ou ainda está longe também não: em 01/01/2027, a de uma luz de cortina disse "Deixe sua casa com a cara do
    # Natal". Decisão do Claude pela P449 1: DECISOES.md, Grupo Público e Achadinhos.
    serve = linhas and len(linhas[0]) <= 60 and not promessas.promessa(linhas[0], anuncio) and not epocas.festa_fora_da_hora(linhas[0])
    gancho = linhas[0] if serve else random.choice(ABERTURAS_ACHADINHO)
    numero = re.match(r"\d+", linhas[2]) if linha_do_topico and len(linhas) > 2 else None
    if visto is not None and imagens and len(linhas) >= da_marca and not SEM_MARCA_NA_FOTO.match(linhas[da_marca - 1]):
        visto["marca"] = linhas[da_marca - 1]
    return gancho, nome_do_achadinho(linhas[1] if len(linhas) > 1 else "", anuncio), int(numero.group()) if numero else None


def sortear_nichos_organico(nichos, config):
    """
    Escolhe quais nichos entram no ciclo, sem rodízio fixo.

    Cada nicho ganha um peso: quem publicou há pouco tem o peso reduzido, mas nunca
    zerado (repetir o mesmo tópico é o que uma pessoa faz). A memória dos últimos
    sorteados fica no config e sobrevive a restart. O 'nichos_por_ciclo' do painel vale
    como MÉDIA: a quantidade oscila em torno dele.
    """
    memoria = [str(n) for n in (config.get("memoria_nichos") or [])]
    base = max(1, min(int(config.get("nichos_por_ciclo", 2)), len(nichos)))

    # Quantidade do ciclo: oscila entre base-1, base e base+1.
    opcoes_qtd, pesos_qtd = [], []
    for cand, peso in ((base - 1, 0.30), (base, 0.50), (base + 1, 0.20)):
        if 1 <= cand <= len(nichos) + 2:
            opcoes_qtd.append(cand)
            pesos_qtd.append(peso)
    quantidade = random.choices(opcoes_qtd, weights=pesos_qtd, k=1)[0] if opcoes_qtd else base

    escolhidos = []
    for _ in range(quantidade):
        ultimas = {}
        for i, m in enumerate(memoria):
            ultimas[m] = i  # posição mais recente de cada nome

        pesos = []
        for n in nichos:
            nome = str(n.get("nome", "?"))
            pos = ultimas.get(nome)
            distancia = 99 if pos is None else (len(memoria) - pos)
            # acabou de sair -> peso 2.5 | faz tempo -> peso 10 (teto)
            pesos.append(max(1.0, min(10.0, float(distancia) * 2.5)))

        sorteado = random.choices(nichos, weights=pesos, k=1)[0]
        escolhidos.append(sorteado)
        memoria.append(str(sorteado.get("nome", "?")))

    config["memoria_nichos"] = memoria[-6:]  # memória curta: os 6 últimos
    config.pop("posicao_rodizio", None)  # chave da versão antiga (rodízio fixo), não usada mais
    salvar_achadinhos_config(config)
    return escolhidos


def sortear_intervalo_garimpo():
    """
    Quantos minutos até o próximo garimpo. Três perfis com peso, para quebrar a
    cadência de relógio:
      rajada (30%): 12-40 min    -> duas ofertas quase juntas
      normal (45%): 55-160 min   -> ritmo de quem vai olhando ao longo do dia
      sumiço (25%): 190-420 min  -> ninguém fica postando o dia inteiro
    A média fica perto de 2 h.
    """
    perfil = random.choices(("rajada", "normal", "sumico"),
                            weights=(0.30, 0.45, 0.25), k=1)[0]
    if perfil == "rajada":
        return perfil, random.randint(12, 40)
    if perfil == "normal":
        return perfil, random.randint(55, 160)
    return perfil, random.randint(190, 420)


def agendar_proximo_garimpo(primeiro=False):
    """
    Marca o PRÓXIMO garimpo como um job 'date' único; cada ciclo chama esta função de
    novo (um intervalo fixo cravaria o mesmo minuto o dia todo). Horário fora da janela
    não vai para o minuto exato da abertura: cai na primeira hora e meia depois dela.
    """
    try:
        cfg = ler_achadinhos_config()
        hora_inicio = int(cfg.get("inicio", 8))
        hora_fim = int(cfg.get("fim", 22))
        agora = datetime.now(fuso_horario)
        if primeiro:
            # Restart não pode virar gatilho de postagem: se havia um horário sorteado ainda
            # no futuro, ele é restaurado tal e qual (senão cada deploy enfiaria um ciclo extra).
            salvo = cfg.get("proximo_garimpo", "")
            alvo_salvo = None
            if salvo:
                try:
                    alvo_salvo = datetime.strptime(salvo, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                except Exception:
                    alvo_salvo = None
            if alvo_salvo and agora < alvo_salvo <= agora + timedelta(hours=8):
                perfil = "retomada"
                minutos = int((alvo_salvo - agora).total_seconds() // 60)
            else:
                # Primeira subida (ou horário salvo vencido): espera de 3 a 25 min.
                perfil, minutos = "boot", random.randint(3, 25)
        else:
            perfil, minutos = sortear_intervalo_garimpo()

        alvo = agora + timedelta(minutes=minutos)

        # Fora da janela: vai para o próximo expediente, num ponto aleatório.
        if hora_fim > hora_inicio and not (hora_inicio <= alvo.hour < hora_fim):
            base = alvo if alvo.hour < hora_inicio else (alvo + timedelta(days=1))
            alvo = base.replace(hour=hora_inicio, minute=0, second=0, microsecond=0) \
                   + timedelta(minutes=random.randint(0, 90))

        if alvo <= agora:
            alvo = agora + timedelta(minutes=random.randint(3, 12))

        alvo = alvo.replace(second=random.randint(0, 59), microsecond=0)

        scheduler.add_job(ciclo_garimpo_automatico, 'date', run_date=alvo,
                          id='job_garimpo_achadinhos', replace_existing=True)

        # Guarda o horário para sobreviver a restart (ver "retomada" acima).
        cfg["proximo_garimpo"] = alvo.strftime("%Y-%m-%d %H:%M:%S")
        salvar_achadinhos_config(cfg)

        logger.info(f"🎲 [Achadinhos] Perfil '{perfil}': próximo garimpo em "
                    f"{alvo.strftime('%d/%m às %H:%M:%S')} (daqui a {minutos} min).")
    except Exception as e:
        logger.error(f"❌ [Achadinhos] Falha ao reagendar o garimpo: {e}")
        # Rede de segurança: sem reagendar aqui, um erro mataria o motor até o próximo restart.
        try:
            resgate = datetime.now(fuso_horario) + timedelta(minutes=random.randint(45, 120))
            scheduler.add_job(ciclo_garimpo_automatico, 'date', run_date=resgate,
                              id='job_garimpo_achadinhos', replace_existing=True)
        except Exception:
            pass


@registro_processos.anotar("bot_mestre", "garimpo de ofertas")
async def ciclo_garimpo_automatico():
    """
    O que o agendador chama: roda o garimpo e, aconteça o que acontecer, marca o
    próximo (sem o finally, um erro no meio mataria o motor até o próximo restart).
    """
    try:
        await processar_garimpo_automatico()
    except Exception as e:
        logger.error(f"❌ [Achadinhos] Ciclo falhou: {e}")
    finally:
        agendar_proximo_garimpo()


CHAVE_DOS_ACHADINHOS_CEDIDOS = "achadinhos_cedidos"


def ceder_um_achadinho():
    """Um aviso da data dupla saiu na Central no lugar de um achadinho que ainda não foi descontado? Desconta e diz True."""
    if not (db.ler_config(CHAVE_DOS_ACHADINHOS_CEDIDOS, {}) or {}).get("quantos"):
        return False
    db.atualizar_config(CHAVE_DOS_ACHADINHOS_CEDIDOS, lambda dados: dados.update(quantos=int(dados.get("quantos") or 1) - 1))
    return True


async def _foto_do_anuncio(endereco):
    """A foto do anúncio (bytes), ou None quando ela não vem."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(endereco) as resp:
                return await resp.read() if resp.status == 200 else None
    except Exception as e:
        logger.warning(f"⚠️ [Achadinhos] A foto do anúncio não veio: {type(e).__name__}")
        return None


async def _achadinho_do_nicho(nicho, vizinhos):
    """
    (a oferta da vez do nicho, se veio de fora da busca dele, a foto do anúncio, os textos da IA), ou None sem nenhuma boa. A que
    parece réplica (replicas.suspeita, pela marca que a IA vê na foto) fica fora de vez, e vai a próxima, até OFERTAS_POR_GARIMPO.
    """
    nome_nicho = nicho.get("nome")
    for _vez in range(OFERTAS_POR_GARIMPO):
        # O que já vendeu, o das Ofertas Exclusivas, o da época e o do clima não vêm da busca do nicho: a IA diz o tópico de cada um.
        de_fora = (await achadinho_do_que_vendeu() or await achadinho_da_exclusiva() or await achadinho_da_epoca()
                   or await achadinho_do_clima())
        oferta, palavra = (de_fora, "") if de_fora else await escolher_achadinho(nicho.get("keywords", []))
        if not oferta:
            logger.info(f"⏭️ [Achadinhos] '{nome_nicho}': nenhum produto inédito, bom e com {DESCONTO_DO_ACHADINHO}% de "
                        f"desconto (a última busca: '{palavra}'). Poupando a vitrine.")
            registro_processos.registrar("bot_mestre", "achadinho: escolha", "nenhuma oferta boa")
            return None
        logger.info(f"🔎 [Achadinhos] '{nome_nicho}': oferta achada "
                    + ("entre os que já venderam, os exclusivos, os da época ou os do clima." if de_fora else f"em '{palavra}'."))
        foto, visto = await _foto_do_anuncio(oferta.get("imageUrl")), {}
        textos = await textos_do_achadinho(
            limpar_nome_produto(oferta.get("productName")), [n["nome"] for n in vizinhos],
            None if de_fora else vizinhos.index(nicho) + 1 if nicho in vizinhos else 1, foto, visto)
        if not await replicas.suspeita(visto, oferta.get("productName"), oferta.get("itemId"), "achadinho"):
            return oferta, bool(de_fora), foto, textos
        replicas.tirar([oferta.get("itemId")])
        logger.info("🚫 [Achadinhos] A foto mostra uma marca que o anúncio não diz: fica de fora.")
        registro_processos.registrar("bot_mestre", "achadinho: escolha", "parece réplica", ok=None)
    return None


async def processar_garimpo_automatico(forcado=False):
    """
    Um ciclo do garimpo: para cada nicho sorteado, busca ofertas pelas palavras-chave,
    escolhe a de maior desconto entre as inéditas de anúncio bom (escolher_achadinho) e
    publica a foto com a legenda no tópico do nicho, no feed central e, se for o caso,
    nos achados do dia.
    forcado=True ignora a janela.
    """
    # Janela do painel: post de madrugada some no feed até o pessoal acordar, e ainda
    # queima um produto inédito da memória.
    cfg_janela = ler_achadinhos_config()
    hora_inicio = int(cfg_janela.get("inicio", 8))
    hora_fim = int(cfg_janela.get("fim", 22))

    agora = datetime.now(fuso_horario)
    if not forcado and not (hora_inicio <= agora.hour < hora_fim):
        logger.info(f"🌙 [Achadinhos] Fora da janela ({hora_inicio}h–{hora_fim}h). "
                    f"Agora são {agora.strftime('%H:%M')}. Garimpo adiado.")
        return

    logger.info("🕵️‍♂️ [Achadinhos] Iniciando operação de garimpo...")
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    
    if not nichos:
        logger.warning("⚠️ [Achadinhos] O radar está vazio. Adicione nichos ao arquivo achadinhos_config.json.")
        return

    # Sorteio com peso: dá para repetir o mesmo nicho duas vezes seguidas, como faz
    # quem acha duas ofertas boas da mesma categoria.
    nichos_da_vez = sortear_nichos_organico(nichos, config)
    if not forcado and ceder_um_achadinho():
        nichos_da_vez = nichos_da_vez[:-1]
        logger.info("🎟️ [Achadinhos] Um achadinho a menos: o aviso da data dupla saiu no lugar dele.")

    nomes = ", ".join(n.get("nome", "?") for n in nichos_da_vez)
    logger.info(f"🎲 [Achadinhos] Sorteio: {len(nichos_da_vez)} de {len(nichos)} nicho(s) → {nomes}")
    logger.info(f"🧠 [Achadinhos] Memória permanente com {total_achadinhos_enviados()} produtos já publicados.")

    for nicho in nichos_da_vez:
        nome_nicho = nicho.get("nome")
        destino = nicho.get("destino")
        thread_id_nicho = nicho.get("thread_id", "0")

        if not nicho.get("keywords") or not destino:
            continue

        vizinhos = [n for n in nichos if n.get("nome") and str(n.get("destino")) == str(destino)]
        da_vez = await _achadinho_do_nicho(nicho, vizinhos)
        if not da_vez:
            continue
        item_escolhido, de_fora, foto_do_produto, (gancho, nome, numero) = da_vez
        menor_preco = precos_vistos.frase(item_escolhido)
        registro_processos.registrar("bot_mestre", "achadinho: escolha", "oferta achada",
                                     "no menor preço que os robôs viram" if menor_preco else "", ok=True)

        item_id = str(item_escolhido.get("itemId"))
        # O preço de entrada: com o preço mudando com a cor ou o tamanho, o post diz "a partir de".
        minimo, maximo = _preco_num(item_escolhido), _preco_num(item_escolhido, "priceMax")
        varios_precos = bool(minimo and maximo and maximo > minimo)
        preco = minimo if varios_precos else item_escolhido.get("price", "Consultar na Loja")
        taxa_desconto = item_escolhido.get("priceDiscountRate")
        link_original = item_escolhido.get("productLink")

        # Sem a resposta da IA, o de fora da busca do nicho vai só ao feed central.
        certo = nicho_do_produto(SEM_TOPICO_CERTO if de_fora and numero is None else numero, nicho, vizinhos)
        if certo is not nicho:
            if not de_fora:
                logger.info(f"🧭 [Achadinhos] O produto achado em '{nome_nicho}' combina mais com '{certo.get('nome')}'.")
                registro_processos.registrar("bot_mestre", PROCESSO_DO_TOPICO, "sem tópico certo: só nas ofertas do dia"
                                             if numero == SEM_TOPICO_CERTO else "trocado pelo certo", ok=None)
            nome_nicho, destino, thread_id_nicho = certo.get("nome"), certo.get("destino"), certo.get("thread_id", "0")
        link_curto = await converter_link_shopee(link_original, [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.FOTO, nome_nicho])
        botao = com_o_botao_de_abrir(rotinas.BOTAO_DA_OFERTA, link_curto, await botao_do_achadinho(
            link_original, nome_nicho, nome, preco, varios_precos))
        prova = legendas.prova_do_produto((item_escolhido.get("ratingStar"), item_escolhido.get("sales")))
        legenda_final = montar_legenda_achadinho(nome, preco, taxa_desconto, prova, link_curto, gancho, varios_precos,
                                                 menor_preco, await video_do_achadinho(item_id, nome_nicho))
        
        try:
            temp_img = f"temp/temp_achado_{item_id}.jpg"
            if foto_do_produto:
                with open(temp_img, "wb") as f:
                    f.write(foto_do_produto)

            if os.path.exists(temp_img):
                await por_o_preco_na_foto(temp_img, preco, taxa_desconto, varios_precos)
                arquivo_img = FSInputFile(temp_img)
                
                # Tópico do nicho (0 = chat raiz).
                thread_param = None
                if thread_id_nicho and str(thread_id_nicho) != "0":
                    thread_param = int(thread_id_nicho)
                    
                msg_original = await bot.send_photo(chat_id=destino, photo=arquivo_img, caption=legenda_final, parse_mode="HTML",
                                                    message_thread_id=thread_param, reply_markup=botao)
                
                registrar_achadinho_enviado(item_id, nome_nicho)

                # Desconto acima do piso vira "Achado do Dia" num tópico próprio.
                eh_achado = int(taxa_desconto or 0) >= ACHADOS_PISO_DESCONTO if taxa_desconto else False
                await espelhar_achado_do_dia(msg_original, legenda_final, taxa_desconto, destino, thread_param)

                # Além do tópico do nicho, a oferta cai também no feed central.
                if not (eh_achado and ACHADOS_PULA_FEED_CENTRAL):
                    await espelhar_no_feed_central(msg_original, legenda_final, destino, thread_param)
                
                os.remove(temp_img)
                logger.info(f"✅ [Achadinhos] Operação concluída. Oferta fresca entregue ao canal {destino}!")
                
        except Exception as e:
            logger.error(f"❌ [Achadinhos] Falha estrutural ao tratar mídia física do produto: {e}")
            
        # Espaço entre uma oferta e a seguinte no mesmo ciclo: intervalo fixo é assinatura
        # de script. Às vezes emendam, às vezes há uma pausa de minutos.
        if random.random() < 0.45:
            tempo_espera = random.randint(25, 90)  # emendou as duas
        else:
            tempo_espera = random.randint(150, 600)  # deu uma sumida no meio
        logger.info(f"⏳ Diluição de Tráfego: Aguardando {tempo_espera}s antes de processar o próximo nicho...")
        await asyncio.sleep(tempo_espera)

# ----------------------------------
# Handlers de comando e interação do painel
# ----------------------------------

@dp.message(Command("limpar_teclado"), StateFilter("*"))
async def limpar_teclado_grupo(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    msg = await message.answer("🧹 Limpando painel de botões preso no grupo...", reply_markup=types.ReplyKeyboardRemove())
    await asyncio.sleep(2)
    try:
        await msg.delete()
        await message.delete()
    except: pass

@dp.message(Command("start"), F.chat.type == "private", StateFilter("*"))
async def comando_start(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await state.update_data(painel_atual="raiz")
    logger.info("⌨️ Iniciando o bot no Menu Raiz.")
    await message.answer("🏠 Painel de Controle Inicial. Escolha uma área para gerenciar:", reply_markup=obter_teclado_raiz())

@dp.message(F.text.in_(["Opções do Servidor ⚙️", painel_acessos.VOLTAR]), StateFilter("*"))
async def menu_opcoes_servidor_handler(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("⚙️ Acessando o painel de Opções do Servidor.")
    await message.answer("⚙️ <b>Opções do Servidor</b>\nEscolha uma ferramenta de manutenção global:", reply_markup=obter_teclado_opcoes_servidor(), parse_mode="HTML")

@dp.message(F.text == "Monitorar Servidor 🖥️", StateFilter("*"))
async def monitorar_servidor_oracle(message: types.Message, state: FSMContext):
    """Uso de disco e RAM do servidor (df e free), com status e uma tabela resumida."""
    if message.from_user.id != ADMIN_ID: return
    
    logger.info("🖥️ Iniciando auditoria assíncrona de saúde do servidor (Disco e Memória)...")
    msg_status = await message.answer("🖥️ Lendo sensores da máquina Oracle... ⏳")
    
    try:
        # Disco (df -h /)
        comando_disco = await asyncio.create_subprocess_exec("df", "-h", "/", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout_disco, _ = await comando_disco.communicate()
        # a última linha é a da raiz /
        linha_disco = stdout_disco.decode().strip().split('\n')[-1].split()
        
        total_disco = linha_disco[1].replace("G", " GB")
        usado_disco = linha_disco[2].replace("G", " GB")
        livre_disco = linha_disco[3].replace("G", " GB")
        pct_disco_str = linha_disco[4]
        pct_disco = int(pct_disco_str.replace('%', ''))
        
        # RAM (free -m)
        comando_ram = await asyncio.create_subprocess_exec("free", "-m", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout_ram, _ = await comando_ram.communicate()
        linha_ram = stdout_ram.decode().strip().split('\n')[1].split()
        
        total_ram_mb = int(linha_ram[1])
        usado_ram_mb = int(linha_ram[2])
        # coluna 'available' (a mais fiel no Linux atual)
        disp_ram_mb = int(linha_ram[6]) if len(linha_ram) > 6 else int(linha_ram[3])
        
        total_ram_gb = round(total_ram_mb / 1024, 1)
        usado_ram_gb = round(usado_ram_mb / 1024, 1)
        disp_ram_gb = round(disp_ram_mb / 1024, 1)
        
        pct_ram = int((usado_ram_mb / total_ram_mb) * 100) if total_ram_mb > 0 else 0
        
        # Status e ícones: até 75% bom, até 90% atenção, acima disso crítico
        icone_disco = "🟢" if pct_disco < 75 else "🟡" if pct_disco < 90 else "🔴"
        status_disco_txt = "Excelente" if pct_disco < 75 else "Atenção" if pct_disco < 90 else "Crítico"
        
        icone_ram = "🟢" if pct_ram < 75 else "🟡" if pct_ram < 90 else "🔴"
        status_ram_txt = "Excelente" if pct_ram < 75 else "Atenção" if pct_ram < 90 else "Crítico"
        
        if pct_disco < 75 and pct_ram < 75:
            status_geral = "<b>excelente saúde</b> (🟢 Saudável em todos os aspectos primários)"
            texto_risco = "Não há nenhum gargalo de recursos ou risco iminente de queda por esgotamento de hardware."
        elif pct_disco < 90 and pct_ram < 90:
            status_geral = "<b>estado de atenção</b> (🟡 Requer monitoramento)"
            texto_risco = "Os recursos estão sendo bastante utilizados. É recomendável acompanhar o consumo."
        else:
            status_geral = "<b>risco crítico</b> (🔴 Esgotamento iminente)"
            texto_risco = "Atenção! Há um gargalo severo de recursos. Recomenda-se realizar limpeza ou upgrade de hardware imediatamente."

        # Tabela alinhada com <pre>
        tabela = (
            f"<pre>\n"
            f"Recurso | Total | Uso | Livre | Status\n"
            f"----------------------------------------\n"
            f"Disco   | {linha_disco[1]:<5} | {pct_disco_str:<3} | {linha_disco[3]:<5} | {icone_disco} {status_disco_txt}\n"
            f"RAM     | {total_ram_gb:<4}G | {pct_ram:<2}% | {disp_ram_gb:<4}G | {icone_ram} {status_ram_txt}\n"
            f"</pre>"
        )

        # Os comentários de folga só aparecem quando o recurso está mesmo folgado.
        if pct_disco < 75:
            texto_disco = (f"Com apenas {usado_disco} ocupados de um total de {total_disco}, você possui {livre_disco} livres. "
                           "O espaço em disco está bastante confortável para logs, banco de dados ou atualizações de sistema.")
        else:
            texto_disco = f"{usado_disco} ocupados de um total de {total_disco}; restam {livre_disco} livres."
        if pct_ram < 75:
            texto_ram = (f"O sistema está utilizando apenas {usado_ram_gb} GB de um total de {total_ram_gb} GB disponíveis ({total_ram_mb} MB). "
                         f"Você tem aproximadamente {disp_ram_gb} GB livres/disponíveis (<code>available</code>), o que garante uma margem "
                         "extremamente ampla para rodar novas aplicações, containers ou processos pesados.")
        else:
            texto_ram = (f"{usado_ram_gb} GB em uso de um total de {total_ram_gb} GB ({total_ram_mb} MB); "
                         f"cerca de {disp_ram_gb} GB disponíveis (<code>available</code>).")
        observacao = ("<blockquote><b>Observação técnica:</b> A utilização da instância Oracle Cloud Free Tier (4 vCPUs Ampere + 24 GB RAM) "
                      "está super dimensionada para a carga de trabalho atual, garantindo altíssima estabilidade.</blockquote>"
                      if pct_disco < 75 and pct_ram < 75 else "")

        texto = (
            f"Seu servidor está em um estado de {status_geral}. {texto_risco}\n"
            f"Abaixo está o diagnóstico detalhado dos recursos analisados:\n\n"
            
            f"💻 <b>Diagnóstico dos Recursos</b>\n\n"
            
            f"🔹 <b>Disco (/):</b> {icone_disco} <b>{pct_disco}% de Uso</b>\n"
            f"{texto_disco}\n\n"
            
            f"🔹 <b>Memória RAM:</b> {icone_ram} <b>~{pct_ram}% de Uso Real</b>\n"
            f"{texto_ram}\n\n"
            
            f"📊 <b>Resumo do Status</b>\n"
            f"{tabela}\n"
            
            f"{observacao}"
        )
        
        logger.info(f"✅ Auditoria concluída em background. Disco: {pct_disco}% | RAM: {pct_ram}%")
        await msg_status.edit_text(texto, parse_mode="HTML")
        
    except Exception as e:
        logger.error(f"❌ Falha ao tentar coletar métricas no terminal do Linux: {e}")
        await msg_status.edit_text(f"❌ <b>Erro interno ao ler sensores:</b>\n<code>{e}</code>", parse_mode="HTML")

# Nomes para o painel; serviço fora daqui aparece com o nome técnico.
NOMES_AMIGAVEIS_SERVICOS = {
    "bot_mestre_bot": "Bot Mestre (Painel Principal)",
    "motor_userbot_bot": "Motor Espião (Userbot)",
    "espelhador_videos_autorais_bot": "Espelhador (Vídeos Autorais)",
    "divulgacao_canal_bot": "Divulgação de Canais (Spam)",
    "downloader_bot": "Downloader (TikTok/Insta/Pinterest)",
}

def listar_servicos_do_projeto():
    """
    Serviços do projeto: os .service da pasta versionada servicos_linux/. Robô novo entra
    sozinho na lista, basta o .service estar no repositório.
    """
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "servicos_linux")
    try:
        nomes = sorted(f[:-len(".service")] for f in os.listdir(pasta) if f.endswith(".service"))
    except OSError as e:
        logger.error(f"❌ Não consegui ler {pasta}: {e}")
        nomes = []
    if not nomes:
        # Sem a pasta, ao menos o próprio painel é reiniciado.
        logger.warning("⚠️ Nenhum .service encontrado. Usando só o bot_mestre_bot.")
        return ["bot_mestre_bot"]
    return nomes

@dp.message(F.text == "Reiniciar Robôs 🔄", StateFilter("*"))
async def confirmar_reiniciar_robos(message: types.Message, state: FSMContext):
    """Lista os serviços que serão reiniciados e pede confirmação."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("⚠️ Solicitando confirmação para reiniciar os serviços do servidor.")
    
    teclado_confirmacao = montar_teclado([[KeyboardButton(text="Aprovar Reinício ✅"), KeyboardButton(text="Cancelar ❌")]])
    
    servicos = listar_servicos_do_projeto()
    lista_txt = "\n".join(f"🔹 {NOMES_AMIGAVEIS_SERVICOS.get(s, s)}" for s in servicos)
    
    texto = (
        "⚠️ <b>ATENÇÃO!</b>\n\n"
        f"Você está prestes a reiniciar <b>TODOS</b> os {len(servicos)} robôs simultaneamente no servidor Linux:\n\n"
        f"{lista_txt}\n\n"
        "<i>Isso causará uma breve interrupção. O painel ficará mudo por alguns segundos até que o sistema inteiro acorde e se reconecte ao Telegram.</i>\n\n"
        "Confirma o reinício de todos os sistemas?"
    )
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigFluxo.aguardando_confirmacao_reiniciar)

@dp.message(ConfigFluxo.aguardando_confirmacao_reiniciar)
async def processar_reiniciar_robos(message: types.Message, state: FSMContext):
    """Reinicia os outros serviços e, por último, o próprio bot (systemctl, via sudo)."""
    if message.text == "Cancelar ❌":
        await state.clear()
        logger.info("❌ Reinício global cancelado pelo administrador.")
        await message.answer(
            "❌ <b>Reinício cancelado.</b>\n<i>Nenhum robô foi tocado.</i>",
            parse_mode="HTML", reply_markup=obter_teclado_opcoes_servidor()
        )
        return

    if message.text != "Aprovar Reinício ✅":
        await message.answer("Por favor, clique em Aprovar Reinício ✅ ou Cancelar ❌.")
        return

    await state.clear()
    
    # Status sem teclado; o teclado volta na mensagem final.
    msg_status = await message.answer("🔄 <b>Reiniciando os serviços no servidor Linux...</b>\n<i>Aguarde...</i>", parse_mode="HTML")
    
    logger.info("🔄 Comando de reinício global acionado pelo administrador.")
    
    # A lista vem dos .service da pasta versionada.
    servicos = listar_servicos_do_projeto()
    servicos_background = [s for s in servicos if s != "bot_mestre_bot"]

    # 1. Os outros serviços, em segundo plano
    for servico in servicos_background:
        try:
            subprocess.Popen(["sudo", "systemctl", "restart", f"{servico}.service"])
            logger.info(f"✅ Disparado reinício para: {servico}")
        except Exception as e:
            logger.error(f"❌ Erro ao reiniciar {servico}: {e}")
            
    await asyncio.sleep(2)

    # 2. Mensagem final com o teclado, antes de o bot cair
    await msg_status.delete()
    await message.answer(
        f"✅ <b>{len(servicos_background)} Sistemas Secundários Reiniciados!</b>\n"
        "🔄 Reiniciando o Bot Principal agora. O Painel voltará online em 5 segundos!",
        parse_mode="HTML", reply_markup=obter_teclado_opcoes_servidor()
    )
    
    # 3. Ele mesmo por último: o processo morre aqui.
    try:
        logger.info("🔄 Reiniciando o próprio serviço (bot_mestre_bot.service). O script será interrompido agora!")
        subprocess.Popen(["sudo", "systemctl", "restart", "bot_mestre_bot.service"])
    except Exception:
        pass

@dp.message(F.text == "Canal Afiliados 📺", StateFilter("*"))
async def menu_canal_principal(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("📂 Acessando a pasta do Canal Afiliados.")
    await message.answer("📺 <b>Menu do Canal Afiliados</b>\nGerencie as postagens e rotinas abaixo:", reply_markup=obter_teclado_principal(), parse_mode="HTML")

# Pedidos e comissões da Shopee (relatório financeiro)
def ler_banco_pedidos():
    """Pedidos já vistos na API de afiliados: order_id -> data, status e comissões."""
    return db.ler_config("banco_pedidos", padrao={}, arquivo_legado="banco_pedidos.json")

def salvar_banco_pedidos(dados):
    db.salvar_config("banco_pedidos", dados)

# O relatório de vendas pede também a etiqueta do link e os produtos (vendas.py). Se a
# API recusar esses campos, o processo volta ao relatório de antes até reiniciar.
_relatorio_completo = True


async def buscar_dados_financeiros_shopee(dias_retroativos=30):
    """
    Relatório de conversões da API de afiliados dos últimos dias_retroativos dias,
    em fatias de 30 (o limite da API é 31). None sem as chaves da conta.
    """
    global _relatorio_completo
    if not all(api_shopee.credenciais()):
        logger.warning("⏳ [API Shopee] Chaves financeiras ausentes.")
        return None
        
    from datetime import timedelta
    agora = datetime.now(fuso_horario)
    conversoes_totais = []
    
    # A API da Shopee recusa período acima de 31 dias: a busca vai em fatias de 30.
    for i in range(0, dias_retroativos, 30):
        dias_para_puxar = min(30, dias_retroativos - i)
        
        fim_chunk = agora - timedelta(days=i)
        inicio_chunk = fim_chunk - timedelta(days=dias_para_puxar)
        
        start_ts = int(inicio_chunk.replace(hour=0, minute=0, second=0).timestamp())
        end_ts = int(fim_chunk.replace(hour=23, minute=59, second=59).timestamp())
        
        endpoint = "https://open-api.affiliate.shopee.com.br/graphql"
        
        payload = {
            "query": vendas.consulta_de_conversoes(completa=_relatorio_completo),
            "variables": {
                "purchaseTimeStart": str(start_ts),
                "purchaseTimeEnd": str(end_ts),
                "limit": 5000
            }
        }
        
        headers, payload_json = api_shopee.gerar_headers_e_payload(payload)
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(endpoint, headers=headers, data=payload_json) as response:
                    dados_crus = await response.text()
                    if response.status == 200:
                        dados = json.loads(dados_crus)
                        erros_shopee = dados.get("errors")
                        # A chave que não vale (a que o Rafael está trocando) e o erro de sistema da Shopee não dizem nada dos campos.
                        passageiro = bool(erros_shopee) and api_shopee.codigo_do_erro(erros_shopee) in (
                            *api_shopee.CODIGOS_DA_CHAVE, api_shopee.CODIGO_DO_ERRO_DE_SISTEMA)
                        if erros_shopee and _relatorio_completo and not passageiro:
                            # Campo novo (etiqueta e produtos) que a API não aceitou: volta ao
                            # relatório de antes, para o financeiro nunca parar por causa dele.
                            _relatorio_completo = False
                            logger.warning(f"⚠️ [Financeiro] Relatório com etiqueta e produtos recusado; "
                                           f"seguindo sem eles: {str(erros_shopee[0].get('message'))[:80]}")
                            registrar_erro_json("Relatório de vendas com etiqueta e produtos recusado pela API",
                                                origem="bot_mestre.py")
                            return await buscar_dados_financeiros_shopee(dias_retroativos)
                        if erros_shopee:
                            mensagem_erro = erros_shopee[0].get("message", "Erro Desconhecido")
                            logger.error(f"❌ A Shopee recusou a fatia {i} a {i+dias_para_puxar} dias: {mensagem_erro}")
                        else:
                            nodes = dados.get("data", {}).get("conversionReport", {}).get("nodes", [])
                            if nodes:
                                conversoes_totais.extend(nodes)
                                logger.info(f"✅ Fatiamento financeiro ({i} a {i+dias_para_puxar} dias atrás): {len(nodes)} pedidos extraídos.")
                    else:
                        logger.error(f"❌ Erro de Conexão HTTP {response.status}: {dados_crus}")
        except Exception as e:
            logger.error(f"❌ Erro crítico no motor financeiro: {e}")
            
        await asyncio.sleep(1)  # pausa entre as fatias
        
    return conversoes_totais

def processar_e_salvar_pedidos_api(conversoes, ignorar_ledger=False):
    """
    Atualiza o banco de pedidos com as conversões da API e o saldo das comissões
    confirmadas (soma na confirmação, estorna se deixar de estar confirmado). Com
    ignorar_ledger=True só atualiza os pedidos, sem mexer no saldo. Devolve o histórico
    por dia.
    """
    pedidos_db = ler_banco_pedidos()
    
    # Saldo acumulado das comissões confirmadas ("conta bancária virtual").
    saldo_caixa = float(db.ler_config("saldo_caixa_shopee", 0.0))
    houve_atualizacao = False
    from datetime import timezone
    
    if conversoes:
        for conv in conversoes:
            orders = conv.get("orders", [])
            if not orders: continue
            
            c_total = float(conv.get("totalCommission", "0"))
            c_shopee = float(conv.get("shopeeCommissionCapped", "0"))
            c_extra = float(conv.get("sellerCommission", "0"))
            
            dt_obj_utc = datetime.fromtimestamp(conv.get("purchaseTime", 0), tz=timezone.utc)
            dt_obj = dt_obj_utc.astimezone(fuso_horario)
            dt_db_str = dt_obj.strftime("%Y-%m-%d")
            # A hora da compra, para a conta das vendas por hora (P13, vendas.relatorio_privado).
            dt_hora = dt_obj.strftime("%H:%M")
            
            # A etiqueta do link (o robô ou canal que levou à venda) e os produtos do pedido.
            etiqueta = vendas.etiqueta_do_utm(conv.get("utmContent"))
            qtd_itens = len(orders)
            c_total_frac = c_total / qtd_itens
            c_shopee_frac = c_shopee / qtd_itens
            c_extra_frac = c_extra / qtd_itens

            for idx_order, order in enumerate(orders):
                order_sn = order.get("orderId")
                if not order_sn: 
                    order_sn = f"shopee_vid_{conv.get('purchaseTime')}_{idx_order}"
                    
                novo_status = order.get("orderStatus", "").upper()
                
                itens = vendas.itens_do_pedido(order)
                if order_sn in pedidos_db:
                    if conv.get("purchaseTime") and pedidos_db[order_sn].get("hora") != dt_hora:
                        pedidos_db[order_sn]["hora"] = dt_hora
                        houve_atualizacao = True
                    if conv.get("utmContent") is not None and (
                            pedidos_db[order_sn].get("etiqueta") != etiqueta or pedidos_db[order_sn].get("itens") != itens):
                        pedidos_db[order_sn].update(etiqueta=etiqueta, itens=itens)
                        houve_atualizacao = True
                    estado_anterior = pedidos_db[order_sn]["status"]
                    comissao_anterior = pedidos_db[order_sn].get("comissao_total", 0) or 0
                    estava_confirmado = estado_anterior == "COMPLETED"
                    fica_confirmado = novo_status == "COMPLETED"

                    # O saldo é a soma das comissões confirmadas: confirmou agora, entra a
                    # comissão atual; deixou de estar confirmado, sai o que tinha entrado;
                    # continua confirmado com outro valor, entra só a diferença.
                    if not ignorar_ledger:
                        if not estava_confirmado and fica_confirmado:
                            saldo_caixa += c_total_frac
                            logger.info(f"💰 Transição detectada! Pedido confirmado: + R${c_total_frac:.2f}")
                        elif estava_confirmado and not fica_confirmado:
                            saldo_caixa -= comissao_anterior  # estorno
                        elif estava_confirmado and c_total_frac > 0 and c_total_frac != comissao_anterior:
                            saldo_caixa += c_total_frac - comissao_anterior

                    if estado_anterior != novo_status:
                        pedidos_db[order_sn]["status"] = novo_status
                        houve_atualizacao = True

                    # Comissão ajustada pela Shopee
                    if c_total_frac > 0 and comissao_anterior != c_total_frac:
                        pedidos_db[order_sn]["comissao_total"] = c_total_frac
                        pedidos_db[order_sn]["comissao_shopee"] = c_shopee_frac
                        pedidos_db[order_sn]["comissao_vendedor"] = c_extra_frac
                        houve_atualizacao = True
                else:
                    # Pedido novo
                    pedidos_db[order_sn] = {
                        "data": dt_db_str,
                        "status": novo_status,
                        "comissao_total": c_total_frac,
                        "comissao_shopee": c_shopee_frac,
                        "comissao_vendedor": c_extra_frac
                    }
                    if conv.get("purchaseTime"):
                        pedidos_db[order_sn]["hora"] = dt_hora
                    if conv.get("utmContent") is not None:
                        pedidos_db[order_sn].update(etiqueta=etiqueta, itens=itens)
                    houve_atualizacao = True
                    # Já veio confirmado: entra no saldo.
                    if not ignorar_ledger and novo_status == "COMPLETED":
                        saldo_caixa += c_total_frac
                        logger.info(f"💰 Novo pedido já nasceu confirmado! + R${c_total_frac:.2f}")
                    
    if houve_atualizacao:
        salvar_banco_pedidos(pedidos_db)
        if not ignorar_ledger:
            db.salvar_config("saldo_caixa_shopee", saldo_caixa)
            
    # Refaz o histórico por dia (aprovado, pendente, cancelado) usado no relatório e no gráfico.
    # O cancelado junta os cancelados e os não pagos, com a comissão que o bot guardou de cada um
    # (a que se perdeu; R$ 0,00 no que a Shopee já mandou sem comissão). Escolha do Rafael
    # (07/11): DECISOES.md, Financeiro.
    historico_limpo = {}
    for sn, p in pedidos_db.items():
        d_str = p["data"]
        st = p["status"]
        
        if d_str not in historico_limpo:
            historico_limpo[d_str] = {"aprovado": 0.0, "pendente": 0.0, "cancelado": 0.0, "shopee": 0.0, "vendedor": 0.0, "qtd_aprovado": 0, "qtd_pendente": 0, "qtd_cancelado": 0, "clicks": 0}
            
        if st == "COMPLETED":
            historico_limpo[d_str]["aprovado"] += p["comissao_total"]
            historico_limpo[d_str]["shopee"] += p.get("comissao_shopee", 0.0)
            historico_limpo[d_str]["vendedor"] += p.get("comissao_vendedor", 0.0)
            historico_limpo[d_str]["qtd_aprovado"] += 1
        elif st == "PENDING":
            historico_limpo[d_str]["pendente"] += p["comissao_total"]
            historico_limpo[d_str]["qtd_pendente"] += 1
        else:
            historico_limpo[d_str]["cancelado"] += p["comissao_total"]
            historico_limpo[d_str]["qtd_cancelado"] += 1
            
    salvar_historico_financeiro(historico_limpo)
    return historico_limpo

def _disco_da_fila(itens):
    """Bytes que os vídeos da fila ainda ocupam no disco."""
    total = 0
    for item in itens:
        caminho = item.get("caminho_video")
        if caminho and os.path.exists(caminho):
            try:
                total += os.path.getsize(caminho)
            except OSError:
                pass
    return total

def ultima_captura_parceiro(parceiro_id):
    """Data da captura mais recente do parceiro (publicada ou não), ou None."""
    try:
        with db.conexao() as conexao:
            linha = conexao.execute("SELECT MAX(data_captura) FROM fila_parceiros WHERE parceiro_id = ?",
                                    (int(parceiro_id),)).fetchone()
        return linha[0] if linha and linha[0] else None
    except Exception:
        return None

def diagnostico_origem_parceiro(parceiro_id, hoje_str):
    """
    O que chegou hoje do canal de origem do parceiro, contado pelo robô dos Autorais
    (chave diagnostico_parceiros): mensagens, vídeos, com link, capturados e os
    motivos de recusa. Mostra onde a captura parou quando a fila não anda.
    """
    dia = (db.ler_config("diagnostico_parceiros", {}) or {}).get(str(parceiro_id)) or {}
    ultima = dia.get("ultima_mensagem")
    try:
        ultima = datetime.strptime(ultima[:16], "%Y-%m-%d %H:%M").strftime("%d/%m às %H:%M") if ultima else None
    except ValueError:
        pass
    if dia.get("data") != hoje_str or not dia.get("mensagens"):
        texto = "👀 Origem hoje: <b>nada recebido do canal</b>"
        return texto + (f" (última mensagem: {ultima})" if ultima else "")
    texto = (f"👀 Origem hoje: {dia.get('mensagens', 0)} mensagem(ns) · {dia.get('videos', 0)} vídeo(s) · "
             f"{dia.get('com_link', 0)} com link · <b>{dia.get('capturados', 0)} capturado(s)</b>")
    recusas = sorted((dia.get("recusados") or {}).items(), key=lambda x: -x[1])
    if recusas:
        texto += "\n🚫 Recusados: " + " · ".join(f"{html_escape(motivo)} ({qtd})" for motivo, qtd in recusas)
    return texto + (f"\n🕓 Última mensagem: {ultima}" if ultima else "")

def captura_parada_motivo():
    """
    Quem captura dos parceiros é a conta da captura dos Autorais. Com contas no pool e
    o posto vago, nada chega de canal nenhum, e o "acesso à origem" gravado antes
    fica velho. Devolve o motivo, ou None quando há conta capturando.
    """
    try:
        if pool_contas.listar_contas() and not pool_contas.obter_conta_da_funcao(pool_contas.FUNCAO_ESPELHO):
            return ("nenhuma conta está capturando (veja Vídeos Autorais 🎥 → Contas 👥: a conta da "
                    "captura precisa estar no grupo de origem)")
    except Exception as e:
        logger.error(f"❌ [Parceiros] Não consegui ler a conta da captura: {e}")
    return None


def resumo_fila_parceiro(p, itens, hoje_str, disco_todos):
    """
    Topo da fila do parceiro: situação, disco, cota, acesso à origem, a prévia do
    fechamento das 23:55 (cota já sorteada para cada dia e quantos serão
    descartados) e a próxima publicação.
    """
    status = "🟢" if p.get("ativo") else "⏸️"
    parada = captura_parada_motivo()
    if parada:
        acesso = "❌ " + html_escape(parada)
    elif p.get("origem_ok"):
        acesso = "✅"
    else:
        acesso = "⏳ " + html_escape(p.get("origem_erro") or "aguardando a conta da captura entrar no canal")
    ultima = ultima_captura_parceiro(p.get("id"))
    try:
        ultima = datetime.strptime(ultima[:16], "%Y-%m-%d %H:%M").strftime("%d/%m às %H:%M") if ultima else "nenhuma ainda"
    except ValueError:
        pass
    texto = (
        f"{status} <b>{html_escape(p.get('nome'))}</b>  ·  <code>#{p.get('id')}</code>\n"
        "<blockquote>"
        f"📦 Na fila: <b>{len(itens)}</b> vídeo(s)  ·  💾 {_disco_da_fila(itens) / (1024**2):.0f} MB "
        f"({disco_todos / (1024**3):.2f} de {TETO_DISCO_PARCEIROS_GB_PAINEL} GB de todos os parceiros)\n"
        f"⏳ Oculto por: <b>{p.get('dias_atraso')} dias</b>\n"
        f"📅 Cota Diária: <b>{rotulo_cota_parceiro(p)}</b>\n"
        f"🤖 Acesso à origem: {acesso}\n"
        f"📥 Última captura: <b>{ultima}</b>\n"
        f"{diagnostico_origem_parceiro(p.get('id'), hoje_str)}\n"
    )

    por_dia = {}
    for item in itens:
        dia = item.get("data_alvo") or "?"
        por_dia[dia] = por_dia.get(dia, 0) + 1
    piso_p, topo_p = ler_faixa_limite(p)
    linhas_dias = []
    for dia, qtd in sorted(por_dia.items())[:4]:
        marca = "🔵" if dia > hoje_str else "🟢"
        try:
            dia_fmt = datetime.strptime(dia, "%Y-%m-%d").strftime("%d/%m")
        except Exception:
            dia_fmt = dia
        if piso_p:
            cota_dia = sortear_teto_do_dia(f"parceiro:{p.get('id')}", dia, piso_p, topo_p)
            if qtd > cota_dia:
                linhas_dias.append(f"{marca} {dia_fmt}: {qtd} → sorteia {cota_dia}, descarta {qtd - cota_dia}")
            else:
                linhas_dias.append(f"{marca} {dia_fmt}: {qtd} (cabe na cota de {cota_dia})")
        else:
            linhas_dias.append(f"{marca} {dia_fmt}: {qtd} (sem cota, publica tudo)")
    if linhas_dias:
        texto += "🗓️ " + "\n🗓️ ".join(linhas_dias)
        if len(por_dia) > 4:
            texto += f"\n<i>(+{len(por_dia) - 4} dias)</i>"
    else:
        texto += "<i>Fila vazia — aguardando novas capturas.</i>"

    agendados = sorted(i["horario_disparo"] for i in itens if i.get("horario_disparo"))
    if agendados:
        try:
            prox = datetime.strptime(agendados[0], "%Y-%m-%d %H:%M:%S").strftime("%d/%m às %H:%M")
            texto += f"\n🚀 Próxima: <b>{prox}</b>"
        except Exception:
            pass
    return texto + "</blockquote>"

async def mostrar_fila_parceiro(message: types.Message, state: FSMContext, p):
    """
    A fila de um parceiro: o resumo numa mensagem e, depois, os vídeos no mesmo
    card das outras filas (status do dia, captura, previsão e links), em quantas
    mensagens forem precisas. Decisão do Rafael: DECISOES.md, Parceiros.
    """
    from motor_filas import gerar_layout_item_padrao

    agora = datetime.now(fuso_horario)
    itens = ler_fila_parceiro_pendente(p.get("id"))
    itens.sort(key=lambda i: (i.get("data_alvo") or "", i.get("horario_disparo") or ""))
    postados = ler_fila_parceiro_postados(p.get("id"), agora.strftime("%Y-%m-%d"))
    disco_todos = sum(_disco_da_fila(ler_fila_parceiro_pendente(q.get("id"))) for q in ler_parceiros())
    dias = int(p.get("dias_atraso") or 0)

    mensagens = [f"📊 <b>Relatório da Fila do Parceiro (D+{dias})</b>\n\n"
                 + resumo_fila_parceiro(p, itens, agora.strftime("%Y-%m-%d"), disco_todos)]

    if itens or postados:
        nome = html_escape(p.get("nome") or "")
        base_origem = str(p.get("canal_origem") or "").split(":")[0].strip()
        origem = html_escape(ler_cache_nomes_grupos().get(base_origem) or base_origem or "Origem do parceiro")
        janela = f"entre {p.get('janela_inicio', 0) or 0}h e {p.get('janela_fim', 24) or 24}h"
        texto = (f"📡 <b>Rota: {nome}</b> ({len(itens)} vídeos agendados)\n"
                 f"🕒 <b>Postagem:</b> D+{dias}, {janela}\n\n")
        # Como na fila do Grupo Público: os publicados hoje primeiro, depois os agendados.
        for n, item in enumerate(postados + itens, 1):
            card_item = dict(item)
            # Sem horário sorteado, a previsão é a data-alvo gravada na captura, e não a
            # captura + o D+X de hoje (o atraso do parceiro pode ter mudado depois).
            if not card_item.get("horario_disparo") and card_item.get("data_alvo"):
                card_item["data_publicacao"] = card_item["data_alvo"]
            link_destino = None
            if card_item.get("processado"):
                data_post = card_item.get("data_postagem") or ""
                card_item["data_postagem"], _, hora = data_post.partition(" ")
                card_item["horario_postagem"] = hora[:5]
                link_destino = link_post_destino(p.get("canal_destino"), card_item.get("msg_postada_id"))
            # Origem: o post no Telegram de onde o vídeo veio (o link da Shopee fica só para
            # gerar o link de afiliado). Decisão do Rafael: DECISOES.md, Parceiros.
            card = gerar_layout_item_padrao(
                index=n, item=card_item, tipo_fila="Parceiros", atraso_dias=dias, agora=agora,
                fuso_horario=fuso_horario, display_origem=origem,
                link_origem=html_escape(card_item.get("link_post_origem") or ""),
                link_destino=html_escape(link_destino) if link_destino else None,
            )
            # O Telegram corta mensagem acima de 4096 caracteres: continua na próxima.
            if len(texto) + len(card) > 3800:
                mensagens.append(texto)
                texto = f"📡 <b>Rota: {nome} (Continuação)</b>\n\n"
            texto += card
        mensagens.append(texto)

    for i, texto in enumerate(mensagens):
        ultima = i == len(mensagens) - 1
        await message.answer(texto, parse_mode="HTML", disable_web_page_preview=True,
                             reply_markup=obter_teclado_relatorios_filas() if ultima else None)
    await state.set_state(RelatoriosFluxo.menu_filas)

# O botão antigo "Filas dos Parceiros 👥" pode continuar no teclado do celular até o
# menu ser aberto de novo: leva ao mesmo lugar.
@dp.message(F.text.in_({"Fila dos Parceiros 🔍", "Filas dos Parceiros 👥"}), StateFilter("*"))
async def pedir_parceiro_detalhe(message: types.Message, state: FSMContext):
    """Fila dos parceiros: com um parceiro só, abre direto; com mais, pergunta qual."""
    if message.from_user.id != ADMIN_ID: return
    parceiros = ler_parceiros()
    if not parceiros:
        await message.answer("⚠️ Nenhum parceiro cadastrado ainda."); return
    if len(parceiros) == 1:
        await mostrar_fila_parceiro(message, state, parceiros[0]); return

    lista = "\n".join(
        f"<b>{p.get('id')}</b> — {html_escape(p.get('nome'))} {'🟢' if p.get('ativo') else '⏸️'}"
        for p in parceiros
    )
    await message.answer(
        f"🔍 <b>Qual fila você quer abrir?</b>\n\n{lista}\n\n"
        "<i>Envie apenas o número correspondente.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(RelatoriosFluxo.aguardando_parceiro_detalhe)

@dp.message(RelatoriosFluxo.aguardando_parceiro_detalhe)
async def detalhar_fila_parceiro(message: types.Message, state: FSMContext):
    """Recebe o número do parceiro escolhido e mostra a fila dele."""
    if message.from_user.id != ADMIN_ID: return
    texto = (message.text or "").strip()
    if texto in ("Cancelar ❌", "Voltar aos Relatórios 🔙"):
        await menu_relatorios_filas(message, state); return
    if not texto.isdigit():
        await message.answer("⚠️ Envie apenas o <b>número</b> do parceiro.", parse_mode="HTML"); return

    p = buscar_parceiro(texto)
    if not p:
        await message.answer("⚠️ Parceiro não encontrado."); return
    await mostrar_fila_parceiro(message, state, p)

def obter_teclado_relatorios_filas():
    botoes = [
        [KeyboardButton(text="Fila do Espião 🕵️"), KeyboardButton(text="Fila do Espelhador 🔄")],
        [KeyboardButton(text="Fila de Autorais 🎥"), KeyboardButton(text="Fila do Grupo Público 📬")],
        [KeyboardButton(text="Fila dos Parceiros 🔍")],
        [KeyboardButton(text="Voltar aos Relatórios 🔙")]
    ]
    return montar_teclado(botoes)

@dp.message(F.text == "Relatórios de Filas 📋", StateFilter("*"))
async def menu_relatorios_filas(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Acessando o submenu de Relatórios de Filas...")
    
    await state.clear()
    await message.answer("📋 <b>Central de Filas</b>\nEscolha qual fila ou radar deseja analisar:", reply_markup=obter_teclado_relatorios_filas(), parse_mode="HTML")
    await state.set_state(RelatoriosFluxo.menu_filas)
    logger.info("✅ Menu de Relatórios de Filas exibido com sucesso!")

@dp.message(F.text == "Voltar aos Relatórios 🔙", StateFilter("*"))
async def voltar_relatorios_geral(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando ao menu principal de relatórios...")
    await state.clear()
    await menu_relatorio_geral(message, state)

@dp.message(RelatoriosFluxo.menu_filas, F.text == "Fila do Grupo Público 📬")
async def relatorio_fila_publico(message: types.Message, state: FSMContext):
    """
    Relatório da fila do Grupo Público: publicados hoje e agendados, com links de origem
    e destino.
    """
    if message.from_user.id != ADMIN_ID: return
    logger.info("📬 Compilando o relatório da Fila do Grupo Público...")

    config = ler_submissao_config()
    dias_atraso = config.get("repost_dias", 15)
    limite = rotulo_cota_de_config(config, "repost_limite_min", "repost_limite_max", "repost_limite")
    is_pausado = config.get("repost_pausado", False) or not config.get("ativo", False)

    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")

    # Origem de onde os vídeos vêm (repost_origem ou o destino dos Autorais).
    canal_origem = config.get("repost_origem")
    if not canal_origem:
        config_aut = db.ler_config("autorais_config", {})
        canal_origem = config_aut.get("destino", "")
    origem_base = str(canal_origem).split(":")[0].strip()

    # Destino: o grupo (e tópico) onde o vídeo é publicado.
    destino_bruto = config.get("repost_destino") or config.get("grupo_id") or ""
    destino_base = str(destino_bruto).split(":")[0].strip()

    cache_nomes = ler_cache_nomes_grupos()
    display_origem = cache_nomes.get(origem_base, origem_base or "Origem não definida")

    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
            cursor.execute("""
                SELECT * FROM fila_publico
                WHERE processado = 0 OR data_postagem LIKE ?
                ORDER BY data_alvo ASC
            """, (f"{hoje_str}%",))
            linhas = cursor.fetchall()
    except Exception as e:
        logger.error(f"❌ Erro ao ler a fila do Grupo Público: {e}")
        await message.answer(f"❌ Erro interno ao ler o banco de dados: {e}")
        return

    if not linhas:
        await message.answer(
            "📭 <b>A fila do Grupo Público está vazia no momento.</b>\n\n"
            "<i>Ela é preenchida pelo sorteio no momento da captura. Assim que um vídeo novo "
            "for sorteado, ele aparece aqui com a data prevista.</i>",
            parse_mode="HTML"
        )
        return

    itens = []
    for linha in linhas:
        data_post = linha["data_postagem"] or ""
        data_alvo = linha["data_alvo"] or ""
        itens.append({
            "id": str(linha["id_unico"]),
            "msg_id_destino": linha["msg_id_destino"],
            "legenda": linha["legenda"],
            "data_captura": linha["data_captura"],
            "processado": bool(linha["processado"]),
            # horário sorteado, quando já existe; senão, só a data-alvo
            "data_publicacao": (linha["horario_disparo"] or data_alvo),
            "data_postagem": data_post.split(" ")[0] if data_post else "",
            "horario_postagem": data_post.split(" ")[1][:5] if " " in data_post else "",
            "msg_postada_id": dict(linha).get("msg_postada_id"),
            "is_pausado": is_pausado
        })

    # Postados hoje primeiro; depois os agendados, por data.
    itens.sort(key=lambda x: (0 if x["processado"] else 1, x.get("data_publicacao") or ""))
    qtd_pendentes = len([i for i in itens if not i["processado"]])

    from motor_filas import gerar_layout_item_padrao

    status_txt = "🔴 PAUSADO" if is_pausado else "🟢 ATIVO"
    texto_atual = f"📊 <b>Relatório da Fila Grupo Público (D+{dias_atraso})</b>\n\n"
    texto_atual += f"📡 <b>Rota: Repostagem Pública</b> ({qtd_pendentes} vídeos agendados)\n"
    texto_atual += f"🕒 <b>Postagem:</b> D+{dias_atraso}, entre {config.get('repost_inicio', 10)}h e {config.get('repost_fim', 20)}h\n"
    texto_atual += f"📦 <b>Cota Diária:</b> {limite}  ·  ⚙️ {status_txt}\n"

    mensagens_para_enviar = []

    for i, v in enumerate(itens, 1):
        link_origem = ""
        msg_id = v.get("msg_id_destino")
        if msg_id and origem_base:
            if origem_base.lstrip("-").isdigit():
                id_limpo = origem_base.replace("-100", "").replace("-", "")
                link_origem = f"https://t.me/c/{id_limpo}/{msg_id}"
            elif origem_base.startswith("@"):
                link_origem = f"https://t.me/{origem_base.replace('@', '')}/{msg_id}"

        # Link do post no destino: só para item publicado com o id da mensagem gravado
        # (os mais antigos não têm).
        link_destino = None
        msg_postada = v.get("msg_postada_id")
        if v.get("processado") and msg_postada and destino_base:
            if destino_base.lstrip("-").isdigit():
                id_dest_limpo = destino_base.replace("-100", "").replace("-", "")
                link_destino = f"https://t.me/c/{id_dest_limpo}/{msg_postada}"
            elif destino_base.startswith("@"):
                link_destino = f"https://t.me/{destino_base.replace('@', '')}/{msg_postada}"

        linha_video = gerar_layout_item_padrao(
            index=i,
            item=v,
            tipo_fila="Público",
            atraso_dias=dias_atraso,
            agora=agora,
            fuso_horario=fuso_horario,
            display_origem=display_origem,
            link_origem=link_origem,
            link_destino=link_destino
        )

        if len(texto_atual) + len(linha_video) > 3800:
            mensagens_para_enviar.append(texto_atual)
            texto_atual = "📡 <b>Rota: Repostagem Pública (Continuação)</b>\n\n"

        texto_atual += linha_video

    if texto_atual.strip():
        mensagens_para_enviar.append(texto_atual)

    for msg in mensagens_para_enviar:
        await message.answer(msg, parse_mode="HTML", disable_web_page_preview=True)

    logger.info(f"✅ Relatório da Fila do Grupo Público entregue ({len(itens)} itens).")

@dp.message(RelatoriosFluxo.menu_filas, F.text.in_(["Fila do Espelhador 🔄", "Fila do Espião 🕵️", "Fila de Autorais 🎥"]))
@dp.message(RelatoriosFluxo.aguardando_rota_espelhador)
async def relatorio_filas_unificado(message: types.Message, state: FSMContext):
    """
    Relatório das filas do Espião, do Espelhador (por rota) e dos Autorais. Faz também
    o pente fino: tira da fila o que expirou, o que é de rota excluída e o que já foi
    publicado em outro dia.
    """
    if message.from_user.id != ADMIN_ID: return
    
    estado_atual = await state.get_state()
    rota_selecionada = None
    
    # 1. Escolha de rota do Espelhador (quando há mais de uma)
    if estado_atual == RelatoriosFluxo.aguardando_rota_espelhador:
        if message.text == "Voltar aos Relatórios 🔙":
            logger.info("🔙 Cancelando seleção de rota e retornando.")
            await state.clear()
            await menu_relatorios_filas(message, state)
            return
            
        tipo_fila = "Espelhador"
        rota_selecionada = message.text
        logger.info(f"📊 Rota específica selecionada para exibição: {rota_selecionada}")
    else:
        if "Espelhador" in message.text:
            tipo_fila = "Espelhador"
        elif "Autorais" in message.text:
            tipo_fila = "Autorais"
        else:
            tipo_fila = "Espião"
        
        # Espelhador com várias rotas: pergunta qual mostrar.
        if tipo_fila == "Espelhador":
            import painel_espelhos
            dados_rotas = painel_espelhos.ler_espelhos()
            rotas = dados_rotas.get("rotas", [])
            
            if len(rotas) > 1:
                logger.info("🔄 Múltiplas rotas detectadas no Espelhador. Exibindo menu de seleção...")
                botoes = []
                
                botoes.append([KeyboardButton(text="Todos os Espelhos 🌐")])
                
                for r in rotas:
                    botoes.append([KeyboardButton(text=r['nome'])])
                    
                botoes.append([KeyboardButton(text="Voltar aos Relatórios 🔙")])
                
                teclado = montar_teclado(botoes)
                await message.answer("🔄 <b>Múltiplas rotas detectadas!</b>\nQual fila do Espelhador deseja analisar?", reply_markup=teclado, parse_mode="HTML")
                await state.set_state(RelatoriosFluxo.aguardando_rota_espelhador)
                return

    logger.info(f"📊 Iniciando compilação do relatório unificado (Sem limites) para a fila do {tipo_fila}...")
    
    if tipo_fila == "Espião":
        fila_data = ler_fila_clonagem()
        fila = fila_data.get("fila", [])
    elif tipo_fila == "Autorais":
        try:
            with db.conexao(linhas_por_nome=True) as conexao:
                cursor = conexao.cursor()
                # O retorno autoral é publicado no grupo de ORIGEM: é ele o destino do link no relatório.
                _cfg_aut = db.ler_config("autorais_config", {})
                _destino_retorno = str(_cfg_aut.get("origem") or "").split(":")[0].strip()

                cursor.execute("SELECT * FROM fila_autorais ORDER BY data_alvo ASC, horario_disparo ASC")
                linhas = cursor.fetchall()
            
            fila = []
            for linha in linhas:
                fila.append({
                    "id": str(linha["id_unico"]),
                    "msg_id_destino": linha["msg_id_destino"],
                    "legenda": linha["legenda"],
                    "caminho_video": linha["caminho_arquivo"],
                    "data_captura": linha["data_captura"],
                    "data_alvo": linha["data_alvo"],
                    "horario_disparo": linha["horario_disparo"],
                    "processado": bool(linha["processado"]),
                    # Hora real da publicação; item antigo sem a coluna cai no horário sorteado, em vez
                    # de sair em branco.
                    "data_postagem": (dict(linha).get("data_postagem") or linha["horario_disparo"] or "").split(" ")[0],
                    "horario_postagem": ((dict(linha).get("data_postagem") or linha["horario_disparo"] or "") + " ").split(" ")[1][:5],
                    "chat_destino": _destino_retorno,
                    "msg_postada_id": dict(linha).get("msg_postada_id")
                })
        except Exception as e:
            fila = []
            logger.error(f"❌ Erro ao ler fila_autorais: {e}")
    else:
        fila = fila_espelhador.ler().get("fila", [])
        # Para a auto-correção abaixo gravar só o que ela mudou, sem apagar o que o
        # motor_userbot gravou enquanto o relatório era montado.
        foto_espelhador = fila_espelhador.fotografar(fila)

    # D+X configurado (o Espião precisa dele para o pente fino abaixo).
    atraso_dias = 0
    dados_espiao = {}
    if tipo_fila == "Espelhador":
        try:
            atraso_dias = painel_espelhos.ler_espelhos().get("config_global", {}).get("intervalo_dias", 0)
        except: pass
    elif tipo_fila == "Autorais":
        config_aut = ler_autorais_config()
        atraso_dias = config_aut.get("dias_retorno", 15)
    elif tipo_fila == "Espião":
        try:
            logger.info("🔍 Extraindo configurações de destino do Espião via banco SQLite...")
            dados_espiao = ler_alvos_espiao()
            atraso_dias = dados_espiao.get("intervalo_dias", 1)
        except Exception as e:
            logger.error(f"❌ Erro ao resgatar configurações do Espião: {e}")
        
    # Pente fino: tira da fila o que já não vai sair e mantém na tela o que saiu hoje.
    pendentes = []
    agora = datetime.now(fuso_horario)
    agora_str = agora.strftime("%Y-%m-%d %H:%M:%S")
    
    if tipo_fila == "Espião":
        fila_limpa = []
        houve_alteracao = False
        limite_horas = (atraso_dias * 24) + 24  # expira um dia depois do D+X (D+1 -> 48 h)
        
        hoje_str = agora.strftime("%Y-%m-%d")
        
        for item in fila:
            if item.get("processado") in [True, 1, "true", "True"]:
                if str(item.get("data_postagem")) == hoje_str:
                    logger.info(f"👁️ Pente Fino (Relatório): Mantendo o vídeo postado hoje ({item.get('id')}) no visual da fila.")
                    fila_limpa.append(item)
                else:
                    houve_alteracao = True
                continue
                
            data_cap_str = item.get("data_captura", "")
            if data_cap_str:
                try:
                    data_captura = datetime.strptime(data_cap_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                    horas_na_fila = (agora - data_captura).total_seconds() / 3600
                    
                    # Clone preso como "atrasado" além do prazo: sai da fila e do disco.
                    if horas_na_fila > limite_horas:
                        logger.info(f"🧹 Pente Fino (Relatório): Removendo clone expirado ({horas_na_fila:.1f}h).")
                        houve_alteracao = True
                        caminho_video = item.get("caminho_video")
                        if caminho_video and os.path.exists(caminho_video):
                            try: os.remove(caminho_video)
                            except: pass
                        continue
                except ValueError:
                    pass
            
            fila_limpa.append(item)
            
        if houve_alteracao:
            fila_data["fila"] = fila_limpa
            salvar_fila_clonagem(fila_data)
            
        pendentes = fila_limpa
        
    elif tipo_fila == "Autorais":
        fila_limpa = []
        hoje_str = agora.strftime("%Y-%m-%d")
        houve_alteracao = False
        
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
            
                for item in fila:
                    if item.get("processado", False) or item.get("processado") == 1:
                        horario_disp = item.get("horario_disparo", "")
                    
                        # Publicado hoje: fica na tela.
                        if horario_disp and horario_disp.startswith(hoje_str):
                            logger.info(f"👁️ Pente Fino (Relatório): Mantendo o vídeo autoral postado hoje ({item.get('id')}) no visual da fila.")
                            fila_limpa.append(item)
                        else:
                            # Publicado em outro dia: sai do banco, para não acumular.
                            cursor.execute("DELETE FROM fila_autorais WHERE id_unico = ?", (item["id"],))
                            houve_alteracao = True
                        continue
                
                    fila_limpa.append(item)
                
                if houve_alteracao:
                    conexao.commit()
        except Exception as e:
            logger.error(f"❌ Erro no pente fino da fila_autorais: {e}")
            
        pendentes = fila_limpa
        
    elif tipo_fila == "Espelhador":
        import painel_espelhos
        dados_rotas_atualizadas = painel_espelhos.ler_espelhos()
        lista_rotas = dados_rotas_atualizadas.get("rotas", [])

        fila_limpa = []
        houve_alteracao = False
        hoje_str = agora.strftime("%Y-%m-%d")
        
        for item in fila:
            # Liga cada vídeo à sua rota pela origem (rotas antigas) ou pelo nome.
            nome_antigo = item.get("nome_rota", "")
            origem_item = str(item.get("chat_origem", item.get("origem", "")))
            
            rota_encontrada = False
            atraso_dias_rota = 1
            
            for r in lista_rotas:
                if (origem_item and str(r.get("origem", "")) == origem_item) or (nome_antigo and r.get("nome", "") == nome_antigo):
                    rota_encontrada = True
                    nome_atualizado = r.get("nome")
                    atraso_dias_rota = int(r.get("intervalo_dias", 1))
                    
                    if nome_atualizado and nome_antigo != nome_atualizado:
                        item["nome_rota"] = nome_atualizado
                        houve_alteracao = True
                    break

            # Rota excluída: o vídeo órfão sai da fila e do disco.
            if not rota_encontrada:
                logger.info(f"🧹 Pente Fino: Removendo vídeo órfão de uma rota excluída (Rota antiga: {nome_antigo}).")
                houve_alteracao = True
                caminho_video = item.get("caminho_video")
                if caminho_video and os.path.exists(caminho_video):
                    try: os.remove(caminho_video)
                    except: pass
                continue

            # Publicado hoje: fica na tela.
            if item.get("processado", False):
                if item.get("data_postagem") == hoje_str:
                    logger.info(f"👁️ Pente Fino (Relatório): Mantendo o vídeo postado hoje ({item.get('id', 'SemID')}) no visual da fila do Espelhador.")
                    fila_limpa.append(item)
                else:
                    houve_alteracao = True
                continue

            # Validade, como no Espião: um dia depois do D+X da rota.
            data_cap_str = item.get("data_captura", "")
            if data_cap_str:
                try:
                    data_captura = datetime.strptime(data_cap_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                    horas_na_fila = (agora - data_captura).total_seconds() / 3600
                    limite_horas = (atraso_dias_rota * 24) + 24
                    
                    if horas_na_fila > limite_horas:
                        logger.info(f"🧹 Pente Fino (Relatório): Removendo clone do Espelhador expirado ({horas_na_fila:.1f}h). Rota: {item.get('nome_rota')}")
                        houve_alteracao = True
                        caminho_video = item.get("caminho_video")
                        if caminho_video and os.path.exists(caminho_video):
                            try: os.remove(caminho_video)
                            except: pass
                        continue
                except ValueError:
                    pass
                
            fila_limpa.append(item)
            
        # Grava a fila limpa (lixo removido, nomes de rota sincronizados).
        if houve_alteracao:
            if fila_espelhador.gravar_mudancas(foto_espelhador, fila_limpa) is not None:
                logger.info("✅ Auto-correção: Nomes das rotas sincronizados e lixo antigo limpo.")
            else:
                logger.error("❌ Erro ao limpar fila espelhador.")
            
        pendentes = fila_limpa
        
        # Rota escolhida no menu: só os vídeos dela.
        if rota_selecionada and rota_selecionada != "Todos os Espelhos 🌐":
            pendentes = [i for i in pendentes if i.get("nome_rota") == rota_selecionada]
    
    if not pendentes:
        await message.answer(f"📭 A fila do {tipo_fila} está vazia no momento.", parse_mode="HTML")
        logger.info(f"✅ Relatório do {tipo_fila} gerado (Fila vazia).")
        return
        
    cache_nomes = ler_cache_nomes_grupos()
    rotas_agrupadas = {}
    
    if tipo_fila == "Espelhador":
        import painel_espelhos
        dados_rotas = painel_espelhos.ler_espelhos()
        mapa_rotas = {r["nome"]: r for r in dados_rotas.get("rotas", [])}
        
        for item in pendentes:
            nome_rota = item.get("nome_rota", "Rota Desconhecida")
            if nome_rota not in rotas_agrupadas: rotas_agrupadas[nome_rota] = []
            rotas_agrupadas[nome_rota].append(item)
            
    elif tipo_fila == "Autorais":
        mapa_rotas = {
            "Repostagem Autoral": {
                "inicio": ler_autorais_config().get("inicio", 10),
                "fim": ler_autorais_config().get("fim", 20),
                "status_canais": {},
                "intervalo_dias": atraso_dias
            }
        }
        config_aut = ler_autorais_config()
        is_pausado = config_aut.get("pausar_repostagem", False) or config_aut.get("pausar_robo_completo", False)
        
        for item in pendentes:
            item["nome_rota"] = "Repostagem Autoral"
            item["is_pausado"] = is_pausado
        rotas_agrupadas["Repostagem Autoral"] = pendentes

    else: 
        mapa_rotas = {
            "Radar Global": {
                "inicio": dados_espiao.get("inicio", 10),
                "fim": dados_espiao.get("fim", 22),
                "status_canais": dados_espiao.get("status_alvos", {})
            }
        }
        rotas_agrupadas["Radar Global"] = pendentes

    # Ordenação pelo dia em que cada vídeo vai ao ar
    def chave_ordenacao_universal(item, atraso_da_rota):
        """
        Ordena pelo DIA EM QUE O VÍDEO VAI AO AR, não por já ter ou não horário sorteado
        (senão um vídeo de daqui a dias aparecia acima de um que sai amanhã). A previsão do
        card é data_captura + D+X; a ordem usa exatamente a mesma conta.
        """
        # 1. Já publicados encabeçam a lista, do mais cedo para o mais tarde
        if item.get("processado") in [True, 1, "true", "True"]:
            return (0, str(item.get("data_postagem") or ""),
                       str(item.get("horario_postagem") or "00:00"))

        # 2. Horário já sorteado: a informação mais precisa que existe
        horario = item.get("horario_disparo") or item.get("data_publicacao") or ""
        if horario:
            return (1, str(horario)[:19], "")

        # 3. Data-alvo sem hora (Autorais e Público): o sufixo alto põe o item no fim do
        #    próprio dia, depois dos que já têm hora.
        alvo = item.get("data_alvo")
        if alvo:
            return (1, f"{str(alvo)[:10]} 99:99:99", "")

        # 4. Nada agendado ainda: a mesma conta do card (captura + D+X)
        captura = str(item.get("data_captura") or "")
        try:
            formato = "%Y-%m-%d %H:%M:%S" if len(captura) > 10 else "%Y-%m-%d"
            prevista = datetime.strptime(captura, formato) + timedelta(days=int(atraso_da_rota or 0))
            return (1, prevista.strftime("%Y-%m-%d") + " 99:99:99", "")
        except Exception:
            return (2, "9999-12-31", "")

    for nome_rota in rotas_agrupadas:
        # Cada rota do Espelhador tem o próprio D+X; Espião e Autorais usam o global.
        atraso_da_rota = int(mapa_rotas.get(nome_rota, {}).get("intervalo_dias", atraso_dias) or 0)
        rotas_agrupadas[nome_rota].sort(key=lambda i: chave_ordenacao_universal(i, atraso_da_rota))
         
    titulo_atraso = f" (D+{atraso_dias})" if tipo_fila in ["Espião", "Autorais"] else ""

    mensagens_para_enviar = []
    primeira_rota = True

    for nome_rota, itens in rotas_agrupadas.items():
        # Divisória entre uma rota e a próxima.
        if not primeira_rota:
            mensagens_para_enviar.append("➖➖➖➖➖➖➖➖➖➖➖➖➖➖➖\n🔄 <i>Próximo Espelho...</i>\n➖➖➖➖➖➖➖➖➖➖➖➖➖➖➖")

        if primeira_rota:
            texto_atual = f"📊 <b>Relatório da Fila {tipo_fila}{titulo_atraso}</b>\n\n"
            primeira_rota = False
        else:
            texto_atual = ""  # rota nova começa numa mensagem nova

        rota_info = mapa_rotas.get(nome_rota, {})
        inicio = rota_info.get("inicio", 10)
        fim = rota_info.get("fim", 22)
        
        atraso_dias_rota = int(rota_info.get("intervalo_dias", atraso_dias)) 
        status_canais = rota_info.get("status_canais") or rota_info.get("status_alvos") or {}
        
        texto_postagem = "Imediata (D+0)" if atraso_dias_rota == 0 else f"D+{atraso_dias_rota}, entre {inicio}h e {fim}h"
        cabecalho_rota = f"📡 <b>Rota: {nome_rota}</b> ({len([i for i in itens if not i.get('processado')])} vídeos agendados)\n🕒 <b>Postagem:</b> {texto_postagem}\n\n"
        
        texto_atual += cabecalho_rota
        
        for i, v in enumerate(itens, 1):
            data_cap = v.get("data_captura", "Data não registrada")
            
            origem_bruta = str(v.get("chat_origem", v.get("origem", v.get("grupo_id", v.get("canal_id", "")))))
            link_original = v.get("link_original", "")
            msg_id = v.get("mensagem_id") or v.get("msg_id") or v.get("message_id")
            
            # 1. Origem e link (os Autorais têm tratamento próprio)
            if tipo_fila == "Autorais":
                origem_bruta = str(config_aut.get("destino", ""))
                id_destino = str(config_aut.get("origem", ""))
                msg_id = v.get("msg_id_destino")
                
                link_telegram = ""
                if msg_id and origem_bruta:
                    if origem_bruta.lstrip("-").isdigit():
                        chat_id_limpo = origem_bruta.replace("-100", "").replace("-", "")
                        link_telegram = f"https://t.me/c/{chat_id_limpo}/{msg_id}"
                    elif origem_bruta.startswith("@"):
                        username = origem_bruta.replace("@", "")
                        link_telegram = f"https://t.me/{username}/{msg_id}"
                
                link_final_exibicao = link_telegram
                
                # Nome do produto: o "📦 Item:" da legenda ou a primeira linha que não é link.
                legenda = v.get("legenda", "")
                import re
                
                match_item = re.search(r'📦\s*Item:\s*([^\n<]+)', legenda)
                if match_item:
                    nome_produto = match_item.group(1).strip()
                else:
                    legenda_limpa = re.sub(r'<[^>]+>', '', legenda).strip()
                    linhas = legenda_limpa.split('\n')
                    nome_produto = ""
                    
                    for linha in linhas:
                        l = linha.strip()
                        if l and "http" not in l.lower() and "shp.ee" not in l.lower() and not l.startswith("#"):
                            match_video = re.search(r'(?i)^Vídeo\s+\d+\s*\|\s*(.+)', l)
                            if match_video:
                                nome_produto = match_video.group(1).strip()
                            else:
                                nome_produto = l
                            break
                            
                    if not nome_produto:
                        nome_produto = "Produto Autoral (Sem Descrição)"

                # O card do motor_filas mostra nome_origem no topo e o "📦 Item:" da legenda no
                # '└ Nome:': os dois são preenchidos aqui para o card dos Autorais.
                nome_origem_canal = cache_nomes.get(origem_bruta, origem_bruta)
                v["nome_origem"] = f"🎥 {nome_origem_canal[:30]}"
                
                v["legenda"] = f"📦 Item: {nome_produto[:45]}\n{legenda}"
                
                nome_origem = cache_nomes.get(origem_bruta, origem_bruta)
                display_origem = f"📦 Acervo: {nome_origem[:20]}"
                link_destino = None
            else:
                # Outras filas: origem do item ou, sem ela, da rota
                if not origem_bruta or origem_bruta in ["Desconhecida", "Origem desconhecida", "Origem não mapeada", "None"]:
                    nome_rota_item = v.get("nome_rota")
                    if tipo_fila == "Espelhador" and nome_rota_item:
                        import painel_espelhos
                        dados_rotas_temp = painel_espelhos.ler_espelhos()
                        for r in dados_rotas_temp.get("rotas", []):
                            if r.get("nome") == nome_rota_item:
                                origem_bruta = str(r.get("origem", "Desconhecida"))
                                break
                    if not origem_bruta or origem_bruta == "None":
                        origem_bruta = "Desconhecida"

            if origem_bruta in ["Desconhecida", "Origem desconhecida", "Origem não mapeada", "None", ""]:
                if link_original and "t.me/c/" in link_original:
                    try: origem_bruta = "-100" + link_original.split("t.me/c/")[1].split("/")[0]
                    except: pass
                elif link_original and "t.me/" in link_original:
                    try: origem_bruta = "@" + link_original.split("t.me/")[1].split("/")[0]
                    except: pass

            # 2. Link do post no Telegram
            link_telegram = ""
            if msg_id and origem_bruta not in ["Desconhecida", "Origem desconhecida", "Origem não mapeada", "None", ""]:
                if origem_bruta.lstrip("-").isdigit():
                    chat_id_limpo = origem_bruta.replace("-100", "").replace("-", "")
                    link_telegram = f"https://t.me/c/{chat_id_limpo}/{msg_id}"
                elif origem_bruta.startswith("@"):
                    username = origem_bruta.replace("@", "")
                    link_telegram = f"https://t.me/{username}/{msg_id}"
            
            # 3. Link de origem exibido
            link_final_exibicao = link_telegram if link_telegram else link_original
            
            if link_final_exibicao:
                if "t.me" in link_final_exibicao:
                    texto_link = "📥 Origem" if tipo_fila == "Espião" else "Ver Post no Telegram"
                elif "shopee" in link_final_exibicao or "shp.ee" in link_final_exibicao:
                    texto_link = "Ver Produto na Shopee"
                else:
                    texto_link = "Ver Link"
                link_display = f"<a href='{link_final_exibicao}'>{texto_link}</a>"
            else:
                link_display = "<i>Sem link de origem</i>"
                
            if v.get("processado", False) and tipo_fila == "Espião":
                id_destino = str(dados_espiao.get("canal_destino", ""))
                msg_id_postada = v.get("msg_postada_id")
                
                if id_destino and msg_id_postada:
                    if id_destino.lstrip("-").isdigit():
                        id_limpo = id_destino.replace("-100", "").replace("-", "")
                        link_dest = f"https://t.me/c/{id_limpo}/{msg_id_postada}"
                    else:
                        username_dest = id_destino.replace("@", "")
                        link_dest = f"https://t.me/{username_dest}/{msg_id_postada}"
                        
                    link_display += f" | <a href='{link_dest}'>📤 Destino</a>"
                elif id_destino and not id_destino.lstrip("-").isdigit():
                    link_display += f" | <a href='https://t.me/{id_destino.replace('@', '')}'>📤 Destino</a>"
                
            # 4. Nome da origem: item, cache, status dos alvos, rotas e, por fim, o Telegram
            if origem_bruta in ["Desconhecida", "Origem desconhecida", "Origem não mapeada", "None", ""]:
                display_origem = "<code>Pendente de rastreio</code>"
            else:
                nome_origem = origem_bruta
                nome_gravado_no_item = v.get("nome_origem")
                
                if nome_gravado_no_item and str(nome_gravado_no_item) != origem_bruta:
                    nome_origem = str(nome_gravado_no_item)
                    if origem_bruta not in cache_nomes:
                        cache_nomes[origem_bruta] = nome_origem
                        salvar_nome_grupo(origem_bruta, nome_origem)
                elif origem_bruta in cache_nomes:
                    nome_origem = cache_nomes[origem_bruta]
                else:
                    nome_encontrado = None
                    base_dados = locals().get("dados_rotas", {}) if tipo_fila == "Espelhador" else locals().get("dados_espiao", {})
                    status_alvos = base_dados.get("status_alvos", {})
                    
                    for alvo_key, dados_alvo in status_alvos.items():
                        if isinstance(dados_alvo, dict):
                            id_alvo = str(dados_alvo.get("id", ""))
                            if id_alvo and (id_alvo == origem_bruta or id_alvo.replace("-100", "") == origem_bruta.replace("-100", "")):
                                nome_encontrado = dados_alvo.get("nome")
                                break
                                
                    if not nome_encontrado and tipo_fila == "Espelhador":
                        def busca_recursiva(dados, alvo_id):
                            if isinstance(dados, dict):
                                str_id = str(dados.get("id", dados.get("chat_id", dados.get("origem", ""))))
                                if str_id and (str_id == alvo_id or str_id.replace("-100", "") == alvo_id.replace("-100", "")):
                                    return dados.get("nome")
                                for val in dados.values():
                                    res = busca_recursiva(val, alvo_id)
                                    if res: return res
                            elif isinstance(dados, list):
                                for item_lista in dados:
                                    res = busca_recursiva(item_lista, alvo_id)
                                    if res: return res
                            return None
                        nome_encontrado = busca_recursiva(base_dados, origem_bruta)

                    if nome_encontrado:
                        nome_origem = nome_encontrado
                    
                    if (nome_origem == origem_bruta or not nome_origem) and origem_bruta.lstrip("-").isdigit():
                        so_numeros = origem_bruta.replace("-100", "").replace("-", "")
                        variacoes = [origem_bruta, f"-100{so_numeros}", f"-{so_numeros}", so_numeros]
                        variacoes_unicas = list(dict.fromkeys(variacoes))
                        
                        for var in variacoes_unicas:
                            try:
                                chat_obj = await bot.get_chat(var)
                                nome_origem = chat_obj.title or chat_obj.full_name or var
                                origem_bruta = var 
                                break 
                            except Exception:
                                continue
                            finally:
                                await asyncio.sleep(0.3)
                    
                    cache_nomes[origem_bruta] = nome_origem
                    if nome_origem != origem_bruta:
                        salvar_nome_grupo(origem_bruta, nome_origem)
                
                # Nome do canal completo, sem corte.
                display_origem = str(nome_origem) if nome_origem else str(origem_bruta)
                
            # 5. Link de destino (só item publicado)
            link_destino = None
            if v.get("processado", False) or v.get("processado") == 1:
                if tipo_fila == "Espião":
                    id_destino = str(dados_espiao.get("canal_destino", ""))
                else:
                    id_destino = str(v.get("chat_destino") or v.get("destino") or "")
                    
                msg_id_postada = v.get("msg_postada_id") or v.get("mensagem_id_destino") or v.get("msg_id")
                
                if id_destino and msg_id_postada:
                    if id_destino.lstrip("-").isdigit():
                        id_limpo = id_destino.replace("-100", "").replace("-", "")
                        link_destino = f"https://t.me/c/{id_limpo}/{msg_id_postada}"
                    else:
                        username_dest = id_destino.replace("@", "")
                        link_destino = f"https://t.me/{username_dest}/{msg_id_postada}"
                elif id_destino and not id_destino.lstrip("-").isdigit():
                    link_destino = f"https://t.me/{id_destino.replace('@', '')}"

            # 6. Card do item (layout do motor_filas)
            from motor_filas import gerar_layout_item_padrao
            
            linha_video = gerar_layout_item_padrao(
                index=i, 
                item=v, 
                tipo_fila=tipo_fila, 
                atraso_dias=atraso_dias_rota, 
                agora=agora, 
                fuso_horario=fuso_horario, 
                display_origem=display_origem, 
                link_origem=link_final_exibicao, 
                link_destino=link_destino
            )
            
            if len(texto_atual) + len(linha_video) > 3800:
                mensagens_para_enviar.append(texto_atual)
                texto_atual = f"📡 <b>Rota: {nome_rota} (Continuação)</b>\n\n"
                
            texto_atual += linha_video
            
        if texto_atual.strip():
            mensagens_para_enviar.append(texto_atual)

    # Envia relatórios e divisórias em mensagens separadas.
    for msg in mensagens_para_enviar:
        await message.answer(msg, parse_mode="HTML", disable_web_page_preview=True)
        
    logger.info(f"✅ Relatório unificado do {tipo_fila} entregue com sucesso!")

@dp.message(Command("nomeargrupo"), StateFilter("*"))
async def nomear_grupo_manual(message: types.Message, state: FSMContext):
    """
    /nomeargrupo ID Nome: grava o nome no cache, para quando o bot não consegue ler o
    nome sozinho (canal em que só o userbot está).
    """
    if message.from_user.id != ADMIN_ID: return

    partes = message.text.split(maxsplit=2)
    if len(partes) < 3:
        await message.answer(
            "⚠️ <b>Uso:</b> <code>/nomeargrupo ID_ou_@username Nome do Grupo</code>\n\n"
            "Use quando o bot não conseguir puxar o nome sozinho (ex: quando o bot não é membro do canal, só o Espião é).\n"
            "Exemplo: <code>/nomeargrupo -1001234567890 Achadinhos da Maria</code>",
            parse_mode="HTML"
        )
        return

    chat_id_bruto = partes[1]
    nome = partes[2].strip()

    chat_id_limpo = chat_id_bruto.strip()
    if chat_id_limpo.replace('-', '').isdigit():
        numeros = chat_id_limpo.replace('-', '')
        if numeros.startswith("100") and len(numeros) > 10:
            numeros = numeros[3:]
        chat_id_limpo = f"-100{numeros}"

    salvar_nome_grupo(chat_id_limpo, nome)
    
    # Resposta mais específica quando o ID é a origem ou o destino dos Autorais.
    config_autorais = ler_autorais_config()
    
    origem_atual = str(config_autorais.get("origem", ""))
    destino_atual = str(config_autorais.get("destino", ""))
    
    # Variações do ID (com e sem -100)
    id_variacoes = [chat_id_limpo, chat_id_limpo.replace("-100", "-"), chat_id_limpo.replace("-100", "")]
    
    if any(var == origem_atual for var in id_variacoes) or any(var == destino_atual for var in id_variacoes):
         await message.answer(f"✅ Pronto! <code>{chat_id_limpo}</code> vai aparecer como <b>{nome}</b> nos painéis e relatórios.", parse_mode="HTML")
    else:
         await message.answer(f"✅ Nome registado! <code>{chat_id_limpo}</code> foi associado a <b>{nome}</b>.", parse_mode="HTML")

@dp.message(F.text == "Relatório Geral 📊", StateFilter("*"))
async def menu_relatorio_geral(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await message.answer("📊 <b>Central de Relatórios</b>\nEscolha qual métrica deseja analisar:", reply_markup=teclado_relatorios, parse_mode="HTML")

def salvar_historico_financeiro(dados):
    db.salvar_config("historico_financeiro", dados)

@dp.message(F.text == "Relatório Financeiro 💰", StateFilter("*"))
async def gerar_relatorio_financeiro(message: types.Message, state: FSMContext):
    """
    Relatório financeiro: sincroniza os pedidos com a API de afiliados e monta o
    balanço do mês, projeção, histórico mensal e anual, recordes, últimos 7 dias e o
    gráfico.
    """
    if message.from_user.id != ADMIN_ID: return
    msg_status = await message.answer("💰 Sincronizando API Financeira com a Shopee e processando relatório... Aguarde ⏳")
    logger.info("🚀 Acionando extração de dados e recálculo dinâmico pelo Rastreio Individual...")
    
    conversoes = await buscar_dados_financeiros_shopee(30)
    historico_limpo = processar_e_salvar_pedidos_api(conversoes)
    
    from datetime import timedelta
    hoje = datetime.now(fuso_horario)
    data_corte = (hoje - timedelta(days=30)).strftime("%Y-%m-%d")
    
    pagos, pendentes, cancelados = 0, 0, 0
    for k, v in historico_limpo.items():
        if k >= data_corte:
            pagos += v.get("qtd_aprovado", 0)
            pendentes += v.get("qtd_pendente", 0)
            cancelados += v.get("qtd_cancelado", 0)
            
    total_pedidos_geral = pagos + pendentes + cancelados
    taxa_conversao = (pagos / total_pedidos_geral * 100) if total_pedidos_geral > 0 else 0.0
    
    MESES_PT = {
        "01": "Janeiro", "02": "Fevereiro", "03": "Março", "04": "Abril",
        "05": "Maio", "06": "Junho", "07": "Julho", "08": "Agosto",
        "09": "Setembro", "10": "Outubro", "11": "Novembro", "12": "Dezembro"
    }
    MESES_ABREV_PT = {
        "01": "Jan", "02": "Fev", "03": "Mar", "04": "Abr",
        "05": "Mai", "06": "Jun", "07": "Jul", "08": "Ago",
        "09": "Set", "10": "Out", "11": "Nov", "12": "Dez"
    }
        
    mes_atual_str = hoje.strftime("%Y-%m")
    aprovado_mes = sum(v["aprovado"] for k, v in historico_limpo.items() if k.startswith(mes_atual_str))
    pendente_mes = sum(v["pendente"] for k, v in historico_limpo.items() if k.startswith(mes_atual_str))
    
    # Totais por mês e por ano
    dados_por_mes = {}
    dados_por_ano = {}
    
    for data_str, dados_dia in historico_limpo.items():
        mes_key = data_str[:7]
        ano_key = data_str[:4]
        
        if mes_key not in dados_por_mes:
            dados_por_mes[mes_key] = {"aprovado": 0.0, "pendente": 0.0, "cancelado": 0.0, "qtd_aprovado": 0, "qtd_pendente": 0, "qtd_cancelado": 0, "clicks": 0}
        if ano_key not in dados_por_ano:
            dados_por_ano[ano_key] = {"aprovado": 0.0, "pendente": 0.0, "cancelado": 0.0, "qtd_aprovado": 0, "qtd_pendente": 0, "qtd_cancelado": 0, "clicks": 0}
            
        for k in ["aprovado", "pendente", "cancelado", "qtd_aprovado", "qtd_pendente", "qtd_cancelado", "clicks"]:
            dados_por_mes[mes_key][k] += dados_dia.get(k, 0)
            dados_por_ano[ano_key][k] += dados_dia.get(k, 0)
    
    def f_br(valor): return f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    
    nome_mes_extenso = MESES_PT.get(hoje.strftime('%m'), "Atual").upper()
    
    texto = (
        f"📅 <b>BALANÇO DO MÊS DE {nome_mes_extenso}</b>\n\n"
    )
    
    # Projeção do mês: média diária dos dias com dados × dias do mês
    import calendar
    dias_no_mes = calendar.monthrange(hoje.year, hoje.month)[1]
    dia_atual = hoje.day
    
    dias_sincronizados = 0
    for i in range(1, dia_atual + 1):
        d_str = f"{hoje.year}-{hoje.month:02d}-{i:02d}"
        dados_d = historico_limpo.get(d_str, {})
        if dados_d.get("aprovado", 0) + dados_d.get("pendente", 0) + dados_d.get("cancelado", 0) > 0:
            dias_sincronizados = i
            
    faturamento_valido_mes = aprovado_mes + pendente_mes
    estimativa_mensal = 0.0
    
    if dias_sincronizados > 0 and faturamento_valido_mes > 0:
        media_diaria = faturamento_valido_mes / dias_sincronizados
        estimativa_mensal = media_diaria * dias_no_mes
        texto += f"🚀 <b>PROJEÇÃO MENSAL ESTIMADA: R$ {f_br(estimativa_mensal)}</b>\n"
        
        from datetime import timedelta
        ontem = hoje - timedelta(days=1)
        ontem_faturamento_str = ontem.strftime("%Y-%m-%d")
        
        dados_ontem = historico_limpo.get(ontem_faturamento_str, {})
        faturamento_ontem = dados_ontem.get("aprovado", 0.0) + dados_ontem.get("pendente", 0.0)
        
        if media_diaria > 0:
            variacao_ontem = ((faturamento_ontem - media_diaria) / media_diaria) * 100
            sinal_ontem = "📈 +" if variacao_ontem >= 0 else "📉 "
            texto_var = f"{sinal_ontem}{variacao_ontem:.1f}%"
        elif media_diaria == 0 and faturamento_ontem > 0:
            texto_var = "📈 +100.0%"
        else:
            texto_var = "0.0%"
            
        texto += f"⚖️ <b>Média Diária: R$ {f_br(media_diaria)}</b> <i>(Ontem: R$ {f_br(faturamento_ontem)} | {texto_var})</i>\n\n"
    else:
        texto += "🚀 <b>PROJEÇÃO MENSAL ESTIMADA: Calculando...</b>\n\n"
    
    texto += "🗓️ <b>HISTÓRICO MENSAL E CRESCIMENTO</b>\n"
    meses_ordenados_desc = sorted(dados_por_mes.keys(), reverse=True)
    
    for i, mes in enumerate(meses_ordenados_desc):
        dados_m = dados_por_mes[mes]
        total_m = dados_m["aprovado"] + dados_m["pendente"] + dados_m.get("cancelado", 0.0)
        
        try:
            ano_str, mes_str = mes.split('-')
            mes_fmt = f"{MESES_PT.get(mes_str, mes_str)}/{ano_str[2:]}"
        except:
            mes_fmt = mes

        variacao_texto = ""
        if i < len(meses_ordenados_desc) - 1:
            mes_anterior = meses_ordenados_desc[i+1]
            total_ant = dados_por_mes[mes_anterior]["aprovado"] + dados_por_mes[mes_anterior]["pendente"] + dados_por_mes[mes_anterior].get("cancelado", 0.0)
            if total_ant > 0:
                variacao = ((total_m - total_ant) / total_ant) * 100
                sinal = "📈 +" if variacao >= 0 else "📉 "
                variacao_texto = f" <b>({sinal}{variacao:.1f}%)</b>"
            elif total_ant == 0 and total_m > 0:
                variacao_texto = " <b>(📈 +100%)</b>"

        pct_aprov_m = (dados_m['aprovado'] / total_m * 100) if total_m > 0 else 0.0
        pct_pend_m = (dados_m['pendente'] / total_m * 100) if total_m > 0 else 0.0
        pct_canc_m = (dados_m.get('cancelado', 0.0) / total_m * 100) if total_m > 0 else 0.0

        texto += f"• <b>{mes_fmt}</b>: R$ {f_br(total_m)}{variacao_texto}\n"
        texto += f"  ├ Conf: R$ {f_br(dados_m['aprovado'])} ({dados_m['qtd_aprovado']} pedidos - {pct_aprov_m:.1f}%)\n"
        texto += f"  ├ Pend: R$ {f_br(dados_m['pendente'])} ({dados_m['qtd_pendente']} pedidos - {pct_pend_m:.1f}%)\n"
        texto += f"  └ Canc: R$ {f_br(dados_m.get('cancelado', 0.0))} ({dados_m.get('qtd_cancelado', 0)} pedidos - {pct_canc_m:.1f}%)\n\n"

    texto += "🗓️ <b>HISTÓRICO ANUAL E CRESCIMENTO</b>\n"
    anos_ordenados_desc = sorted(dados_por_ano.keys(), reverse=True)
    
    for i, ano in enumerate(anos_ordenados_desc):
        dados_a = dados_por_ano[ano]
        total_a = dados_a["aprovado"] + dados_a["pendente"] + dados_a.get("cancelado", 0.0)
        
        variacao_texto = ""
        if i < len(anos_ordenados_desc) - 1:
            ano_anterior = anos_ordenados_desc[i+1]
            total_ant = dados_por_ano[ano_anterior]["aprovado"] + dados_por_ano[ano_anterior]["pendente"] + dados_por_ano[ano_anterior].get("cancelado", 0.0)
            if total_ant > 0:
                variacao = ((total_a - total_ant) / total_ant) * 100
                sinal = "📈 +" if variacao >= 0 else "📉 "
                variacao_texto = f" <b>({sinal}{variacao:.1f}%)</b>"
            elif total_ant == 0 and total_a > 0:
                variacao_texto = " <b>(📈 +100%)</b>"

        pct_aprov_a = (dados_a['aprovado'] / total_a * 100) if total_a > 0 else 0.0
        pct_pend_a = (dados_a['pendente'] / total_a * 100) if total_a > 0 else 0.0
        pct_canc_a = (dados_a.get('cancelado', 0.0) / total_a * 100) if total_a > 0 else 0.0

        texto += f"• <b>{ano}</b>: R$ {f_br(total_a)}{variacao_texto}\n"
        texto += f"  ├ Conf: R$ {f_br(dados_a['aprovado'])} ({dados_a['qtd_aprovado']} pedidos - {pct_aprov_a:.1f}%)\n"
        texto += f"  ├ Pend: R$ {f_br(dados_a['pendente'])} ({dados_a['qtd_pendente']} pedidos - {pct_pend_a:.1f}%)\n"
        texto += f"  └ Canc: R$ {f_br(dados_a.get('cancelado', 0.0))} ({dados_a.get('qtd_cancelado', 0)} pedidos - {pct_canc_a:.1f}%)\n\n"

    texto += (
        "📊 <b>MÉTRICAS DA VARREDURA (Últimos 30 Dias)</b>\n"
        f"• Taxa de Conversão: <b>{taxa_conversao:.1f}%</b>\n"
        f"• Pedidos Totais: {pagos} Pagos | {pendentes} Pendentes | {cancelados} Cancel.\n"
        "<blockquote><i>A Taxa de Conversão indica a porcentagem de pedidos que foram efetivamente PAGOS (Confirmados) em relação ao volume total de pedidos gerados, ajudando a medir a qualidade e o poder de compra do seu tráfego atual.</i></blockquote>\n\n"
    )

    todos_totais = {}
    for d, vals in historico_limpo.items():
        if d <= hoje.strftime("%Y-%m-%d"):
            v_tot = vals.get("aprovado", 0.0) + vals.get("pendente", 0.0)
            todos_totais[d] = v_tot
            
    if todos_totais:
        melhor_dia_str = max(todos_totais, key=todos_totais.get)
        pior_dia_str = min(todos_totais, key=todos_totais.get)
        media_global = sum(todos_totais.values()) / len(todos_totais)
        
        melhor_dia_br = datetime.strptime(melhor_dia_str, "%Y-%m-%d").strftime("%d/%m/%Y")
        pior_dia_br = datetime.strptime(pior_dia_str, "%Y-%m-%d").strftime("%d/%m/%Y")
        
        texto += "🏆 <b>RECORDES GLOBAIS (Todo o Histórico)</b>\n"
        texto += f"• 🥇 Melhor Dia: {melhor_dia_br} (<b>R$ {f_br(todos_totais[melhor_dia_str])}</b>)\n"
        texto += f"• 📉 Pior Dia: {pior_dia_br} (<b>R$ {f_br(todos_totais[pior_dia_str])}</b>)\n"
        texto += f"• ⚖️ Média Diária: <b>R$ {f_br(media_global)}</b>\n"
        
        texto += f"<blockquote><i>O seu pico histórico de vendas ocorreu em {melhor_dia_br}, gerando um total de R$ {f_br(todos_totais[melhor_dia_str])}. O objetivo principal das automações é elevar gradativamente a sua Média Diária atual (R$ {f_br(media_global)}) para que os dias de recorde se tornem o novo padrão de recebimento.</i></blockquote>\n\n"

    texto += "📈 <b>DESEMPENHO DIÁRIO (Últimos 7 Dias)</b>\n"
    dias_exibicao = [(hoje - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)]
    
    for d_str in dias_exibicao:
        d_br = datetime.strptime(d_str, "%Y-%m-%d").strftime("%d/%m")
        dados_dia = historico_limpo.get(d_str, {"aprovado": 0.0, "pendente": 0.0, "cancelado": 0.0, "qtd_aprovado": 0, "qtd_pendente": 0, "qtd_cancelado": 0})
        v_aprov = dados_dia.get("aprovado", 0.0)
        v_pend = dados_dia.get("pendente", 0.0)
        v_canc = dados_dia.get("cancelado", 0.0)
        q_aprov = dados_dia.get("qtd_aprovado", 0)
        q_pend = dados_dia.get("qtd_pendente", 0)
        q_canc = dados_dia.get("qtd_cancelado", 0)
        v_tot = v_aprov + v_pend + v_canc
        
        pct_aprov_d = (v_aprov / v_tot * 100) if v_tot > 0 else 0.0
        pct_pend_d = (v_pend / v_tot * 100) if v_tot > 0 else 0.0
        pct_canc_d = (v_canc / v_tot * 100) if v_tot > 0 else 0.0
        
        variacao_texto = ""
        d_obj = datetime.strptime(d_str, "%Y-%m-%d")
        d_ant_str = (d_obj - timedelta(days=1)).strftime("%Y-%m-%d")
        
        dados_ant = historico_limpo.get(d_ant_str, {})
        v_tot_ant = dados_ant.get("aprovado", 0.0) + dados_ant.get("pendente", 0.0) + dados_ant.get("cancelado", 0.0)
        
        if v_tot_ant > 0:
            variacao = ((v_tot - v_tot_ant) / v_tot_ant) * 100
            sinal = "📈 +" if variacao >= 0 else "📉 "
            variacao_texto = f" <b>({sinal}{variacao:.1f}%)</b>"
        elif v_tot_ant == 0 and v_tot > 0:
            variacao_texto = " <b>(📈 +100%)</b>"
        
        texto += f"• <b>{d_br}</b>: R$ {f_br(v_tot)}{variacao_texto}\n"
        texto += f"  ├ Conf: R$ {f_br(v_aprov)} ({q_aprov} pedidos - {pct_aprov_d:.1f}%)\n"
        texto += f"  ├ Pend: R$ {f_br(v_pend)} ({q_pend} pedidos - {pct_pend_d:.1f}%)\n"
        texto += f"  └ Canc: R$ {f_br(v_canc)} ({q_canc} pedidos - {pct_canc_d:.1f}%)\n\n"

    await msg_status.delete()
    await message.answer(texto, parse_mode="HTML")
        
    try:
        logger.info("📈 Desenhando gráfico visual estático de 12 meses...")
        
        ano_atual_str = str(hoje.year)
        meses_ano_atual = [f"{ano_atual_str}-{str(m).zfill(2)}" for m in range(1, 13)]
        
        labels_grafico = []
        valores_comissao = []
        valores_pedidos = []
        valores_estimativa = []
        
        mes_atual_grafico = hoje.strftime("%Y-%m")
        
        for m in meses_ano_atual:
            mes_numero = m.split('-')[1]
            labels_grafico.append(MESES_ABREV_PT.get(mes_numero, mes_numero))
                
            v_aprov = dados_por_mes.get(m, {}).get("aprovado", 0.0)
            v_pend = dados_por_mes.get(m, {}).get("pendente", 0.0)
            v_valido = v_aprov + v_pend
            
            valores_comissao.append(v_valido)
            
            q_aprov = dados_por_mes.get(m, {}).get("qtd_aprovado", 0)
            q_pend = dados_por_mes.get(m, {}).get("qtd_pendente", 0)
            # Mês futuro é NaN, não zero: com zero a linha descia até o eixo e parecia queda
            # de vendas.
            valores_pedidos.append(float('nan') if m > mes_atual_grafico else (q_aprov + q_pend))
            
            if m == mes_atual_grafico:
                valores_estimativa.append(estimativa_mensal)
            elif m < mes_atual_grafico:
                valores_estimativa.append(v_valido)
            else:
                valores_estimativa.append(float('nan'))

        logger.info("📈 Estruturando gráfico...")
        fig, ax1 = plt.subplots(figsize=(8, 5), facecolor='#f4f4f9')
        ax1.set_facecolor('#f4f4f9')
        
        bars = ax1.bar(labels_grafico, valores_comissao, color='#00008B', edgecolor='black', linewidth=0.5, label='Comissão Atual (R$)')
        line_est, = ax1.plot(labels_grafico, valores_estimativa, color='#FF0000', marker='^', linestyle=':', linewidth=2, label='Projeção / Fechamento')
        
        ax1.set_ylabel('Comissão (R$)', fontsize=10, color='#333333')
        ax1.grid(axis='y', linestyle='--', alpha=0.5)
        
        ax2 = ax1.twinx()
        line_ped, = ax2.plot(labels_grafico, valores_pedidos, color='#2ca02c', marker='s', linestyle='--', linewidth=2, label='Pedidos Gerados')
        ax2.set_ylabel('Quantidade de Pedidos', fontsize=10, color='#333333')
        
        plt.title(f'Evolução de Faturamento e Vendas ({ano_atual_str})', fontsize=12, fontweight='bold', color='#333333')
        
        offset_y = max([v for v in valores_comissao + valores_estimativa if v == v]) * 0.02 if any(v == v for v in valores_comissao + valores_estimativa) else 0

        # Folga no topo para o rótulo do maior mês não encostar no título, e piso em zero
        # nos dois eixos para a leitura não distorcer.
        validos_esq = [v for v in valores_comissao + valores_estimativa if v == v]
        if validos_esq:
            ax1.set_ylim(bottom=0, top=max(validos_esq) * 1.22)
        validos_dir = [v for v in valores_pedidos if v == v]
        if validos_dir:
            ax2.set_ylim(bottom=0, top=max(validos_dir) * 1.22)

        for bar in bars:
            yval = bar.get_height()
            if yval == yval and yval > 0:
                # Caixa branca atrás do texto, para as linhas não cortarem o número. O rótulo vai
                # no ax2 (desenhado por último) com as coordenadas do ax1: no ax1, a linha de
                # Pedidos passaria por cima, porque zorder só ordena dentro do mesmo eixo.
                ax2.text(
                    bar.get_x() + bar.get_width()/2, yval + offset_y, f'R${yval:.0f}',
                    transform=ax1.transData,
                    ha='center', va='bottom', fontsize=8, fontweight='bold', color='#333333',
                    zorder=10,
                    bbox=dict(boxstyle='round,pad=0.25', facecolor='white', edgecolor='#cccccc', alpha=0.9)
                )

        # Ordem da legenda: Pedidos, Projeção, Comissão.
        lines_1, labels_1 = ax1.get_legend_handles_labels() 
        lines_2, labels_2 = ax2.get_legend_handles_labels() 
        
        todos_handles = lines_1 + lines_2
        todos_labels = labels_1 + labels_2
        mapa_legenda = dict(zip(todos_labels, todos_handles))
        
        ordem_desejada = ['Pedidos Gerados', 'Projeção / Fechamento', 'Comissão Atual (R$)']
        
        handles_ordenados = []
        labels_ordenados = []
        for label in ordem_desejada:
            if label in mapa_legenda:
                handles_ordenados.append(mapa_legenda[label])
                labels_ordenados.append(label)

        ax1.legend(handles_ordenados, labels_ordenados, loc='upper left', fontsize=9)

        ax1.spines['top'].set_visible(False)
        ax2.spines['top'].set_visible(False)

        plt.tight_layout()
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150)
        buf.seek(0)
        plt.close()
        
        logger.info("✅ Imagem do gráfico enviada para o Telegram.")
        await message.answer_photo(photo=types.BufferedInputFile(buf.getvalue(), filename="grafico.png"))
        
    except Exception as e:
        logger.error(f"❌ Falha ao processar e enviar a imagem do gráfico: {e}")

@dp.message(F.text == "Diagnóstico de IA 🧠", StateFilter("*"))
async def gerar_relatorio_ia(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    msg_status = await message.answer("🧠 Iniciando teste de diagnóstico dos motores Gemini... Aguarde ⏳")
    logger.info("🧠 Iniciando teste visual e sequencial da Cascata Gemini...")
    
    texto_modelos = "🧠 <b>STATUS DA CASCATA DE IA (GEMINI)</b>\n"

    # As duas chaves da P415 2: a grátis, quando guardada (Opções do Servidor → IA 🤖), e a paga, do .env.
    for chave, cliente in clientes_das_chaves():
        texto_modelos += ("\n🆓 <b>Chave grátis</b> (a primeira)\n" if chave == GRATIS
                          else "\n💳 <b>Chave paga</b> (só quando a grátis acaba)\n")
        for i, modelo in enumerate(MODELOS_CASCATA_GEMINI, 1):
            try:
                await msg_status.edit_text(f"🧠 <i>Testando motores IA...</i>\n🔎 Verificando motor ({i}/{len(MODELOS_CASCATA_GEMINI)}): <code>{modelo}</code> ⏳", parse_mode="HTML")
            
                response = await asyncio.to_thread(
                    cliente.models.generate_content,
                    model=modelo,
                    contents="Responda apenas 'ok'"
                )
                if response and response.text:
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🟢 Online\n"
                else:
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🟡 Resposta Vazia\n"
            except Exception as e:
                erro_str = str(e).lower()
                if sem_credito(str(e)):
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🔴 Sem crédito (o Prepay da chave)\n"
                elif "429" in erro_str or "quota" in erro_str or "exhausted" in erro_str:
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🟡 Cota Esgotada (Renova aprox. 04h00)\n"
                elif "404" in erro_str or "not found" in erro_str:
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🔴 Descontinuado\n"
                elif "503" in erro_str or "overloaded" in erro_str:
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🔴 Servidor Indisponível\n"
                else:
                    erro_curto = str(e).replace('\n', ' ')[:30]
                    texto_modelos += f"• {i}º <code>{modelo}</code>: 🔴 Erro ({erro_curto}...)\n"

    await msg_status.delete()
    await message.answer(texto_modelos, parse_mode="HTML")

@dp.message(F.text == "Logs de Erros ⚠️", StateFilter("*"))
async def gerar_relatorio_logs(message: types.Message, state: FSMContext):
    """Os últimos erros registrados (erros_logs), com o botão para limpar."""
    if message.from_user.id != ADMIN_ID: return
    msg_status = await message.answer("⚠️ A extrair o histórico de falhas do banco de dados... Aguarde ⏳")
    logger.info("🚀 A iniciar a auditoria da tabela erros_logs...")
    
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()
        
            # Os 5 erros mais recentes
            cursor.execute("SELECT * FROM erros_logs ORDER BY id DESC LIMIT 5")
            erros_db = cursor.fetchall()
        
            cursor.execute("SELECT COUNT(*) FROM erros_logs")
            total_erros = cursor.fetchone()[0]
        
        if total_erros == 0:
            logger.info("✅ A tabela de logs está vazia. Sistema limpo.")
            await msg_status.edit_text("✅ <b>Sistema Limpo!</b>\nNão existe nenhum registo de erros no banco de dados. A automação está a funcionar perfeitamente.", parse_mode="HTML")
            return
            
        logger.info(f"📊 Leitura concluída. Foram encontrados {total_erros} registos no total.")
        
        texto = f"⚠️ <b>Relatório de Erros Recentes</b> (Últimos {len(erros_db)} de {total_erros})\n\n"
        for i, erro in enumerate(erros_db, 1):
            data_hora = erro["timestamp"]
            origem = erro["origem"]
            detalhe = str(erro["erro"])[:200]
            
            texto += f"<b>{i}. ⏱️ {data_hora}</b>\n"
            texto += f"📍 <i>Origem:</i> {origem}\n"
            texto += f"❌ <i>Falha:</i> <code>{detalhe}</code>\n\n"
            
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        teclado_limpar = InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="Limpar Histórico de Erros 🧹", callback_data="limpar_logs")]]
        )
        
        await msg_status.edit_text(texto, parse_mode="HTML", reply_markup=teclado_limpar)
        
    except Exception as e:
        logger.error(f"❌ Falha crítica ao processar a leitura dos logs no SQLite: {e}")
        await msg_status.edit_text(f"❌ <b>Erro interno ao processar os logs:</b>\n<code>{e}</code>", parse_mode="HTML")

from aiogram.types import CallbackQuery

@dp.callback_query(F.data == "limpar_logs")
async def limpar_historico_erros(callback: CallbackQuery):
    """
    Apaga erros_logs e liga a trava_manutencao.txt, que silencia o registro de erros
    até o próximo deploy (o divulgacao_canal apaga a trava ao subir).
    """
    if callback.from_user.id != ADMIN_ID: return
    
    logger.info("🧹 Pedido de exclusão do histórico de erros recebido via botão interativo.")
    
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("DELETE FROM erros_logs")
        
        # Trava que silencia o registro de erros até o próximo deploy (o divulgacao_canal a apaga ao subir).
        with open("trava_manutencao.txt", "w") as f:
            f.write("ativo")
            
        logger.info("✅ Tabela erros_logs limpa e trava_manutencao.txt ativada.")
        await callback.message.edit_text("✅ <b>Histórico Limpo e Trava Ativada!</b>\nOs erros antigos foram apagados do banco de dados. O abafador de ruído está ativo enquanto você faz as correções no código.", parse_mode="HTML")
    except Exception as e:
        logger.error(f"❌ Erro de permissão/sistema ao tentar limpar a tabela de logs: {e}")
        await callback.answer(f"Erro ao apagar: {e}", show_alert=True)
        
    await callback.answer()

# --- Disparos manuais das rotinas (botões do painel) ---
@dp.message(F.text == "Disparar Bom Dia ☀️", StateFilter("*"))
async def manual_bom_dia(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Bom Dia.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Bom Dia já enviado hoje.")
        return await message.answer("⚠️ <b>Bloqueio Anti-Acidente:</b> O 'Bom Dia' de hoje já foi enviado. Ação cancelada.", parse_mode="HTML")
    await message.answer("Gerando e enviando mensagem de Bom Dia... ⏳")
    await disparar_mensagem("bom_dia", forcar=True)
    await message.answer("Mensagem de Bom Dia enviada ao grupo com sucesso! ✅")

@dp.message(F.text == "Disparar Boa Noite 🌙", StateFilter("*"))
async def manual_boa_noite(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Boa Noite.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Boa Noite já enviado hoje.")
        return await message.answer("⚠️ <b>Bloqueio Anti-Acidente:</b> O 'Boa Noite' de hoje já foi enviado. Ação cancelada.", parse_mode="HTML")
    await message.answer("Gerando e enviando mensagem de Boa Noite... ⏳")
    await disparar_mensagem("boa_noite", forcar=True)
    await message.answer("Mensagem de Boa Noite enviada ao grupo com sucesso! ✅")

@dp.message(F.text == "Disparar Incentivo 🔥", StateFilter("*"))
async def manual_incentivo(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Incentivo.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") != hoje_str or dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Fora do expediente permitido.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.", parse_mode="HTML")
    await message.answer("Gerando e enviando mensagem de Incentivo... ⏳")
    await disparar_mensagem("incentivo", forcar=True)
    await message.answer("Mensagem de Incentivo enviada ao grupo com sucesso! ✅")

@dp.message(F.text == "Disparar Convite do Grupo 🔗", StateFilter("*"))
async def manual_link_grupo(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Convite do Grupo.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") != hoje_str or dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Fora do expediente permitido.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação do grupo... ⏳")
    await disparar_mensagem("link_grupo", forcar=True)
    await message.answer("Mensagem de divulgação enviada ao grupo com sucesso! ✅")

# Disparos manuais (Viral)
@dp.message(F.text == "Disparar Convite Viral 🚀", StateFilter("*"))
async def manual_promo_viral(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Promo Viral.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") != hoje_str or dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Fora do expediente permitido.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação do canal parceiro... ⏳")
    await disparar_mensagem("promo_viral", forcar=True)
    await message.answer("Mensagem de Promo Viral enviada ao grupo com sucesso! ✅")

@dp.message(F.text == "Disparar Convite Afiliados 🚀", StateFilter("*"))
async def manual_promo_afiliados(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Convite Afiliados.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_viral", False):
        logger.warning("🛑 Disparo bloqueado: Sistema Viral em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Viral estão <b>PAUSADAS</b>.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação do canal de afiliados... ⏳")
    await disparar_mensagem("promo_principal", forcar=True)
    await message.answer("Propaganda do canal de afiliados enviada ao canal viral com sucesso! ✅")

@dp.message(F.text == "Disparar Convite do Grupo 🔗\u200b", StateFilter("*"))
async def manual_convite_viral(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Convite do Grupo (Viral).")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_viral", False):
        logger.warning("🛑 Disparo bloqueado: Sistema Viral em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Viral estão <b>PAUSADAS</b>.", parse_mode="HTML")
    await message.answer("Gerando e enviando convite do canal viral... ⏳")
    await disparar_mensagem("link_grupo_viral", forcar=True)
    await message.answer("Convite de recrutamento enviado ao canal viral com sucesso! ✅")

@dp.message(F.text == "Disparar Promo Público 👥", StateFilter("*"))
async def manual_promo_publico_viral(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🚀 Comando recebido: Forçando disparo de Promo Público (Viral).")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_viral", False):
        logger.warning("🛑 Disparo bloqueado: Sistema Viral em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Viral estão <b>PAUSADAS</b>.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação do Grupo Público para o canal viral... ⏳")
    await disparar_mensagem("promo_publico_viral", forcar=True)
    await message.answer("Divulgação enviada ao canal viral com sucesso! ✅")

@dp.message(F.text == "Disparar Achadinhos 🛒", StateFilter("*"))
async def manual_promo_achadinhos_viral(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🛒 Comando recebido: Forçando disparo de Achadinhos (Viral).")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_viral", False):
        logger.warning("🛑 Disparo bloqueado: Sistema Viral em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Viral estão <b>PAUSADAS</b>.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação da Central de Achadinhos para o canal viral... ⏳")
    await disparar_mensagem("promo_achadinhos_viral", forcar=True)
    await message.answer("Divulgação enviada ao canal viral com sucesso! ✅")

# Disparos manuais (Grupo Público)
@dp.message(F.text == "Disparar Promo Público 🗣️", StateFilter("*"))
async def manual_promo_publico(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") != hoje_str or dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Fora do expediente permitido.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação do Grupo Público... ⏳")
    await disparar_mensagem("promo_publico", forcar=True)
    await message.answer("Mensagem de Promo Público enviada ao grupo com sucesso! ✅")

@dp.message(F.text == "Disparar Achadinhos 🛍️", StateFilter("*"))
async def manual_promo_achadinhos(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🛍️ Comando recebido: Forçando disparo da Promo Achadinhos.")
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado", False):
        logger.warning("🛑 Disparo bloqueado: Sistema em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Canal Principal estão <b>PAUSADAS</b>.", parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    if dados_rotina.get("ultimo_bom_dia") != hoje_str or dados_rotina.get("ultimo_boa_noite") == hoje_str:
        logger.warning("🛑 Disparo bloqueado: Fora do expediente permitido.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.", parse_mode="HTML")
    await message.answer("Gerando e enviando divulgação da Central de Achadinhos... ⏳")
    await disparar_mensagem("promo_achadinhos", forcar=True)
    await message.answer("Mensagem de Achadinhos VIP enviada ao canal com sucesso! ✅")

# A isca de cupons (P327 2 e P334 1) do canal principal e do Viral; a do Público vai pela confirmação.
DISPAROS_DA_ISCA = {"Disparar Isca de Cupons 🎟️": "isca_cupons", "Disparar Isca de Cupons 🎫": "isca_cupons_viral"}


@dp.message(F.text.in_(list(DISPAROS_DA_ISCA)), StateFilter("*"))
async def manual_isca_de_cupons(message: types.Message):
    """Disparo manual da isca de cupons do principal ou do Viral: valem as pausas e, no principal, o expediente."""
    if message.from_user.id != ADMIN_ID: return
    tipo = DISPAROS_DA_ISCA[message.text]
    viral = tipo == "isca_cupons_viral"
    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_viral" if viral else "pausado", False):
        canal = "do Canal Viral" if viral else "do Canal Principal"
        return await message.answer(f"⚠️ <b>Ação Bloqueada:</b> As rotinas {canal} estão <b>PAUSADAS</b>.",
                                    parse_mode="HTML")
    hoje_str = datetime.now(fuso_horario).strftime("%Y-%m-%d")
    fora_do_expediente = (dados_rotina.get("ultimo_bom_dia") != hoje_str
                          or dados_rotina.get("ultimo_boa_noite") == hoje_str)
    if not viral and fora_do_expediente:
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> Dispare esta mensagem apenas durante o expediente.",
                                    parse_mode="HTML")
    if not link_da_isca(tipo):
        return await message.answer("⚠️ Sem o link da página dos cupons deste canal, a isca não sai. Guarde o link em "
                                    f"Editar Rotinas ✏️ → {BOTAO_LINK_DA_ISCA}.")
    antes = vezes_de_hoje(tipo)
    await message.answer("Enviando a isca de cupons... ⏳")
    await disparar_mensagem(tipo, forcar=True)
    if vezes_de_hoje(tipo) > antes:
        await message.answer("Isca de cupons enviada com sucesso! ✅")
    else:
        await message.answer("⚠️ A isca não saiu: o link da página dos cupons não converteu agora. Tente de novo "
                             "daqui a pouco.")

# Disparos manuais do Público pedem confirmação antes de enviar.
MAPA_DISPAROS_PUBLICO = {
    "Disparar Convite (Próprio) 🔗": ("link_grupo_publico", "Convite (Próprio Grupo) 🔗", "convite para o próprio Grupo Público"),
    "Disparar Promo Principal 🌟": ("promo_principal_publico", "Promo Canal Principal 🌟", "divulgação do Canal Principal"),
    "Disparar Promo Viral 💥": ("promo_viral_publico", "Promo Canal Viral 💥", "divulgação do Canal Viral"),
    "Disparar Achadinhos 🏪": ("promo_achadinhos_publico", "Promo Central de Achadinhos 🏪",
                               "divulgação da Central de Achadinhos"),
    "Disparar Isca de Cupons 🏷️": ("isca_cupons_publico", "Isca de Cupons 🏷️", "isca de cupons")
}

@dp.message(F.text.in_(list(MAPA_DISPAROS_PUBLICO.keys())), StateFilter("*"))
async def pedir_confirmacao_disparo_publico(message: types.Message, state: FSMContext):
    """Disparo manual de rotina do Público: pede confirmação antes de enviar."""
    if message.from_user.id != ADMIN_ID: return

    dados_rotina = ler_config_rotina()
    if dados_rotina.get("pausado_publico", False):
        logger.warning("🛑 Disparo bloqueado: Sistema Público em pausa.")
        return await message.answer("⚠️ <b>Ação Bloqueada:</b> As rotinas do Grupo Público estão <b>PAUSADAS</b>.", parse_mode="HTML")

    tipo, nome_amigavel, descricao = MAPA_DISPAROS_PUBLICO[message.text]
    if rotinas.eh_isca(tipo) and not link_da_isca(tipo):
        return await message.answer("⚠️ Sem o link da página dos cupons deste canal, a isca não sai. Guarde o link em "
                                    f"Editar Rotinas ✏️ → {BOTAO_LINK_DA_ISCA}.")
    await state.update_data(tipo_disparo_publico=tipo, nome_disparo_publico=nome_amigavel, menu_origem="publico")

    teclado_confirmacao = montar_teclado([[KeyboardButton(text="Confirmar Disparo ✅"), KeyboardButton(text="Cancelar ❌")]])

    como = ("o post da isca, com o link da página dos cupons do dia, será enviado" if rotinas.eh_isca(tipo)
            else f"a mensagem de {descricao} será gerada pela IA e enviada")
    texto = (
        f"⚠️ Tem certeza de que deseja <b>DISPARAR AGORA</b> a rotina <b>{nome_amigavel}</b>?\n\n"
        f"<i>({como[0].upper() + como[1:]} imediatamente aos tópicos configurados do Grupo Público)</i>"
    )
    logger.info(f"🛡️ Disparo manual '{tipo}' interceptado. Aguardando confirmação do administrador...")
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigRotina.aguardando_confirmacao_disparo)

@dp.message(ConfigRotina.aguardando_confirmacao_disparo)
async def processar_disparo_publico(message: types.Message, state: FSMContext):
    """Envia a rotina do Público confirmada, forçando (só as pausas valem)."""
    if message.from_user.id != ADMIN_ID: return

    if message.text == "Cancelar ❌":
        logger.info("❌ Disparo manual do Público abortado pelo administrador.")
        await message.answer("Ação cancelada. Nenhuma mensagem foi enviada.")
        await state.update_data(menu_origem="publico")
        await state.set_state(ConfigRotina.menu_principal)
        await submenu_disparos_manuais(message, state)
        return

    if message.text != "Confirmar Disparo ✅":
        await message.answer("Por favor, clique em Confirmar Disparo ✅ ou Cancelar ❌.")
        return

    dados = await state.get_data()
    tipo = dados.get("tipo_disparo_publico")
    nome_amigavel = dados.get("nome_disparo_publico", "Rotina")

    if not tipo:
        await message.answer("⚠️ Sessão expirada. Selecione novamente o disparo desejado.")
        await state.update_data(menu_origem="publico")
        await state.set_state(ConfigRotina.menu_principal)
        await submenu_disparos_manuais(message, state)
        return

    await message.answer(f"⏳ Gerando e enviando <b>{nome_amigavel}</b>...", parse_mode="HTML")
    antes = vezes_de_hoje(tipo)
    await disparar_mensagem(tipo, forcar=True)
    logger.info(f"🚀 Disparo manual confirmado e executado: {tipo}")
    if rotinas.eh_isca(tipo) and vezes_de_hoje(tipo) <= antes:
        await message.answer("⚠️ A isca não saiu: o link da página dos cupons não converteu agora. Tente de novo "
                             "daqui a pouco.")
    else:
        await message.answer(f"✅ <b>{nome_amigavel}</b> enviada ao Grupo Público com sucesso!", parse_mode="HTML")

    await state.update_data(menu_origem="publico")
    await state.set_state(ConfigRotina.menu_principal)
    await submenu_disparos_manuais(message, state)

# --- Tópicos do Grupo Público que recebem as rotinas ---
def extrair_id_topico(entrada, grupo_id_str=""):
    """
    Converte uma entrada do admin no ID numérico do tópico.

    Aceita:
      • https://t.me/c/1234567890/6        -> "6"  (link do tópico, grupo privado)
      • https://t.me/c/1234567890/6/987    -> "6"  (link de MENSAGEM dentro do tópico)
      • https://t.me/meugrupo/6            -> "6"  (grupo público)
      • t.me/c/1234567890/6                -> "6"  (sem https)
      • -1001234567890_6                   -> "6"  (formato exibido no painel)
      • 6                                  -> "6"  (ID cru)

    Devolve (topico, erro): só um dos dois vem preenchido.
    """
    bruto = str(entrada or "").strip()
    if not bruto:
        return None, None

    if "t.me/" in bruto.lower():
        # Forma /c/<id_interno>/<topico>[/<mensagem>]: o terceiro número, quando existe, é
        # a MENSAGEM; o tópico é o segundo.
        m = re.search(r"t\.me/c/(\d+)/(\d+)(?:/(\d+))?", bruto, re.IGNORECASE)
        if m:
            interno, topico = m.group(1), m.group(2)
            esperado = str(grupo_id_str or "").strip().lstrip("-")
            if esperado.startswith("100"):
                esperado = esperado[3:]
            if esperado and esperado.isdigit() and interno != esperado:
                return None, f"<code>{bruto}</code> é de outro grupo (id {interno})"
            return topico, None

        # Forma /<usuario_do_grupo>/<topico>[/<mensagem>], para grupo público.
        m = re.search(r"t\.me/([A-Za-z0-9_]+)/(\d+)(?:/(\d+))?", bruto, re.IGNORECASE)
        if m and m.group(1).lower() != "c":
            return m.group(2), None

        return None, f"não achei o número do tópico em <code>{bruto}</code>"

    # Sem link: "grupo_topico" (como o painel mostra) ou só o número do tópico.
    if "_" in bruto:
        cauda = bruto.split("_")[-1]
        return (cauda, None) if cauda.isdigit() else (None, f"<code>{bruto}</code> não terminou em número")
    if ":" in bruto:
        cauda = bruto.split(":")[-1]
        return (cauda, None) if cauda.isdigit() else (None, f"<code>{bruto}</code> não terminou em número")
    if bruto.isdigit():
        return bruto, None

    return None, f"<code>{bruto}</code> não é um link nem um número"


@dp.message(ConfigRotina.menu_principal, F.text == "Gerenciar Alvos de Postagem 🎯")
async def pedir_alvos_rotina_publico(message: types.Message, state: FSMContext):
    """Mostra os tópicos atuais das rotinas do Público e pede a nova lista."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("🎯 Acessando gestão de alvos das rotinas do Grupo Público...")

    config_sub = ler_submissao_config()
    grupo_id_str = str(config_sub.get("grupo_id") or "")
    topicos_rotina = config_sub.get("topicos_rotina", [])
    cache_nomes = ler_cache_nomes_grupos()

    if topicos_rotina:
        linhas = []
        for t in topicos_rotina:
            chave = f"{grupo_id_str}_{t}"
            nome = cache_nomes.get(chave) or ("Geral" if str(t) == "1" else f"Tópico {t}")
            linhas.append(f"   ✅ {nome_clicavel(nome, chave)} (<code>{chave}</code>)")
        atual = "\n".join(linhas)
    else:
        atual = "   ✅ <i>Chat Geral (Padrão)</i>"

    # Exemplos com o ID interno do próprio grupo: o admin copia e só troca o tópico.
    interno_ex = grupo_id_str.lstrip("-")
    if interno_ex.startswith("100"):
        interno_ex = interno_ex[3:]
    if not interno_ex.isdigit():
        interno_ex = "1234567890"
    link_ex_um = f"https://t.me/c/{interno_ex}/6"
    link_ex_dois = f"https://t.me/c/{interno_ex}/1"

    texto = (
        "🎯 <b>Gerenciar Alvos de Postagem</b>\n\n"
        "Aqui você define <b>em quais tópicos do Grupo Público</b> as mensagens automáticas de divulgação "
        "serão publicadas (Convite ao Grupo, Promo Canal Principal e Promo Canal Viral).\n\n"
        f"📢 <b>Ativos hoje:</b>\n{atual}\n\n"
        "Envie a <b>nova lista</b> de alvos (ela substitui a atual).\n"
        "Abra o tópico no Telegram, toque no nome dele e escolha <b>Copiar Link</b>:\n\n"
        "• <b>Um alvo:</b>\n"
        f"<code>{link_ex_um}</code>\n\n"
        "• <b>Vários alvos</b> — separe por vírgula:\n"
        f"<code>{link_ex_um}, {link_ex_dois}</code>\n\n"
        "<i>Link de mensagem dentro do tópico também serve: o bot descarta o número da mensagem sozinho.</i>\n\n"
        "Para desativar todos e publicar somente no Chat Geral, digite <b>0</b>."
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_cancelar_alvos_publico)
    await state.update_data(menu_origem="publico")
    await state.set_state(ConfigRotina.aguardando_alvos_rotina)

@dp.message(F.text == "❌ Cancelar e Voltar às Rotinas", StateFilter("*"))
async def cancelar_alvos_rotina_publico(message: types.Message, state: FSMContext):
    """
    🔙 Sai da tela de alvos SEM depender do FSM.

    O handler antigo era @dp.message(ConfigRotina.aguardando_alvos_rotina): só
    respondia com o estado vivo. Depois de um 'deploybot' (ou dos 15 min de
    inatividade) o estado sumia, o clique escorregava até o cancelar_fluxo_global
    e o admin caía no menu do Canal Afiliados. Com StateFilter("*") o botão
    funciona nos dois casos.
    """
    if message.from_user.id != ADMIN_ID: return
    logger.info("❌ Edição dos alvos cancelada. Voltando às Rotinas do Público.")

    await state.clear()
    await state.update_data(menu_origem="publico")
    await message.answer("Ação cancelada. Nenhum alvo foi alterado.")
    await gerenciar_rotina_publico(message, state)


@dp.message(ConfigRotina.aguardando_alvos_rotina)
async def confirmar_alvos_rotina_publico(message: types.Message, state: FSMContext):
    """Valida os tópicos digitados para as rotinas do Público e pede confirmação."""
    if message.from_user.id != ADMIN_ID: return

    if message.text == "Cancelar ❌":
        logger.info("❌ Edição dos alvos de postagem cancelada.")
        await message.answer("Ação cancelada. Nenhum alvo foi alterado.")
        await gerenciar_rotina_publico(message, state)
        return

    texto_usuario = (message.text or "").strip()
    grupo_id_str = str(ler_submissao_config().get("grupo_id") or "")

    if texto_usuario == "0":
        topicos_finais = []
    else:
        topicos_finais = []
        problemas = []
        for entrada in texto_usuario.split(","):
            topico, erro = extrair_id_topico(entrada, grupo_id_str)
            if erro:
                problemas.append(erro)
            elif topico and topico != "0" and topico not in topicos_finais:
                # Tópico repetido é ignorado (senão a rotina sairia duas vezes no mesmo tópico).
                topicos_finais.append(topico)

        if problemas:
            await message.answer(
                "⚠️ <b>Não consegui ler alguns alvos:</b>\n• " + "\n• ".join(problemas) +
                "\n\nCorrija e envie a lista de novo, ou use o botão de cancelar.",
                parse_mode="HTML", reply_markup=teclado_cancelar_alvos_publico
            )
            return

        if not topicos_finais:
            await message.answer(
                "⚠️ Não identifiquei nenhum tópico válido.\n\n"
                "Cole o <b>link do tópico</b> (toque no nome do tópico → Copiar Link), "
                "separando por vírgula se forem vários, ou envie <b>0</b> para publicar "
                "somente no Chat Geral.",
                parse_mode="HTML", reply_markup=teclado_cancelar_alvos_publico
            )
            return

    await state.update_data(novos_alvos_rotina=topicos_finais)
    resumo = ", ".join(topicos_finais) if topicos_finais else "Chat Geral (Padrão)"

    teclado_conf = teclado_aprovar_cancelar
    await message.answer(
        f"🎯 As rotinas do Grupo Público passarão a ser publicadas em: <code>{resumo}</code>\n\n"
        "<i>(Os nomes reais dos tópicos serão sincronizados em background pelo Userbot)</i>\n\n"
        "Deseja confirmar esta alteração?",
        parse_mode="HTML", reply_markup=teclado_conf
    )
    await state.set_state(ConfigRotina.aguardando_confirmacao_alvos_rotina)

@dp.message(ConfigRotina.aguardando_confirmacao_alvos_rotina)
async def salvar_alvos_rotina_publico(message: types.Message, state: FSMContext):
    """Grava os tópicos aprovados das rotinas do Público."""
    if message.from_user.id != ADMIN_ID: return

    if message.text == "Cancelar ❌":
        await message.answer("Ação cancelada. Nenhum alvo foi alterado.")
        await gerenciar_rotina_publico(message, state)
        return

    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.")
        return

    dados_state = await state.get_data()
    novos_alvos = dados_state.get("novos_alvos_rotina", [])

    config = ler_submissao_config()
    config["topicos_rotina"] = novos_alvos
    salvar_submissao_config(config)

    logger.info(f"🎯 Alvos das rotinas do Público atualizados para: {novos_alvos or 'Chat Geral'}")
    await message.answer("✅ <b>Alvos de postagem atualizados com sucesso!</b>", parse_mode="HTML")
    await gerenciar_rotina_publico(message, state)

# Sem botão em nenhum teclado, mas fica: só roda digitando o texto exato. Não remover
# como código morto (decisão do Rafael: DECISOES.md, Código e manutenção).
@dp.message(F.text == "Disparar Repost Autoral ♻️", StateFilter("*"))
async def manual_repost_autoral(message: types.Message):
    """Repost manual de um vídeo autoral no Grupo Público (copy_message da origem)."""
    if message.from_user.id != ADMIN_ID: return
    
    config_pub = ler_submissao_config()
    
    chat_destino, topico_vitrine = destino_do_repost(config_pub)
    if not config_pub.get("ativo") or not chat_destino:
        await message.answer("⚠️ <b>Ação Bloqueada:</b> O Painel do Grupo Público está desativado ou não possui um destino configurado.", parse_mode="HTML")
        return
        
    msg_status = await message.answer("♻️ Extraindo um vídeo legível do Canal Autoral...", parse_mode="HTML")
    
    try:
        # Só vídeo que ainda não foi para o Público, nem por outro item com o mesmo vídeo
        # (a origem postou de novo): DECISOES.md, Grupo Público e Achadinhos.
        with db.conexao(linhas_por_nome=True) as conexao:
            recentes = conexao.execute("SELECT * FROM fila_autorais WHERE processado = 1 AND repostado_publico = 0 "
                                       "ORDER BY id_unico DESC LIMIT 30").fetchall()
        autorais_recentes = [v for v in recentes
                             if not repetidos_publico.ja_foi(repetidos_publico.chaves_da_coluna(dict(v).get("chaves_video")))]
    except Exception as e:
        await msg_status.edit_text(f"❌ Erro ao ler banco de autorais: {e}")
        return
        
    if not autorais_recentes:
        await msg_status.edit_text("❌ Não há vídeos recentes ou disponíveis que ainda não tenham sido postados no Público.")
        return
        
    import random
    video_sorteado = random.choice(autorais_recentes)
    file_id = video_sorteado["msg_id_destino"] 
    id_unico = video_sorteado["id_unico"]
    
    if not file_id:
        await msg_status.edit_text("❌ Erro: O vídeo sorteado não tem um File ID válido na nuvem.")
        return
        
    user_mention = await obter_credito_repost()
    
    legenda_original = video_sorteado["legenda"]
    import re
    link_shopee = await link_do_repost_publico(legenda_original)
    
    match_item = re.search(r'📦\s*Item:\s*([^\n<]+)', legenda_original)
    nome_produto = match_item.group(1).strip() if match_item else "Produto Exclusivo"

    legenda_final = legenda_repost_publico(user_mention, nome_produto, link_shopee, legenda_original)
    
    try:
        # Origem: repost_origem ou, sem ela, o destino dos Autorais.
        canal_autorais = config_pub.get("repost_origem")
        if not canal_autorais:
            config_aut = db.ler_config("autorais_config", {})
            canal_autorais = config_aut.get("destino")

        # from_chat_id não aceita o tópico ("-100123:5").
        if canal_autorais:
            canal_autorais = str(canal_autorais).split(":")[0].strip()
        
        kwargs = {}
        if topico_vitrine: 
            kwargs["message_thread_id"] = int(topico_vitrine)
        
        await bot.copy_message(
            chat_id=chat_destino,
            from_chat_id=canal_autorais,
            message_id=int(file_id),
            caption=legenda_final,
            parse_mode="HTML",
            **kwargs
        )
        
        # Marca como repostado no Público.
        agora_str = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
        with db.conexao() as conexao:
            conexao.execute("UPDATE fila_autorais SET repostado_publico = 1, data_repost_publico = ? WHERE id_unico = ?",
                            (agora_str, id_unico))
        repetidos_publico.registrar(repetidos_publico.chaves_da_coluna(dict(video_sorteado).get("chaves_video")), id_unico)
        
        await msg_status.edit_text("✅ <b>Repost Autoral realizado!</b>\nUm vídeo foi puxado e enviado formatado para o Tópico de Postagem do Grupo Público.", parse_mode="HTML")
        logger.info(f"✅ Disparo de repost manual executado com sucesso: {nome_produto}")
    except Exception as e:
        logger.error(f"❌ Erro ao dar copy_message no repost manual: {e}")
        await msg_status.edit_text(f"❌ Erro técnico ao tentar enviar o vídeo: {e}")

@dp.message(F.text == "Cancelar ❌", StateFilter("*"))
async def cancelar_fluxo_global(message: types.Message, state: FSMContext):
    """
    Botão "Cancelar ❌" de qualquer tela: limpa o estado e volta ao menu de onde o
    usuário veio. No Criar Postagem, devolve o número reservado e apaga o vídeo baixado.
    """
    if message.from_user.id != ADMIN_ID: return
    
    estado_atual = await state.get_state()
    logger.info(f"❌ Ação cancelada via botão. Estado anterior: {estado_atual}")

    data = await state.get_data()

    # Cadastro de conta: desconecta o login em andamento.
    if estado_atual and estado_atual.startswith("NovaContaFluxo"):
        await _cadastro_encerrado(message, state, "❌ Cadastro de conta cancelado.")
        return

    # Cancelar o recálculo da grade: nada foi alterado.
    if estado_atual == "ConfigFluxo:aguardando_confirmacao_rotinas":
        await state.clear()
        logger.info("🔙 Recálculo da grade CANCELADO. Nenhum horário foi alterado.")
        await message.answer("❌ Recálculo cancelado. Nenhum horário foi alterado.")
        await menu_configuracoes(message, state)
        return

    if estado_atual == "ConfigFluxo:aguardando_acao_limpeza":
        logger.info("🔙 Cancelamento: Voltando à seleção de limpeza de filas.")
        await message.answer("Ação cancelada. Retornando ao menu de limpeza...")
        await menu_zerar_filas_tarefas(message, state)
        return
        
    # Seleção de limpeza ou reinício cancelados: volta às Opções do Servidor.
    if estado_atual in ["ConfigFluxo:aguardando_selecao_limpeza", "ConfigFluxo:aguardando_confirmacao_reiniciar"]:
        await state.clear()
        await message.answer("Ação cancelada. Nenhuma alteração foi feita no servidor.", reply_markup=obter_teclado_opcoes_servidor())
        return

    # Shopee Vídeo: o ajuste cancelado volta à tela de onde saiu (robô, assistente, celular ou
    # o rascunho do Tirar Produto).
    if estado_atual and estado_atual.startswith("ShopeeVideoFluxo:"):
        await state.clear()
        await message.answer("Ação cancelada. Nada foi alterado.")
        await painel_shopee_video.voltar_depois_de_cancelar(message, state, estado_atual, data)
        return

    # Grupo dos Amigos: o Tirar Amigo cancelado volta à tela dele, sem tirar ninguém.
    if estado_atual and estado_atual.startswith("AmigosFluxo:"):
        await message.answer("Ação cancelada. Nada foi alterado.")
        await amigos_shopee_video.mostrar_painel(message, state)
        return

    # Acessos do Servidor: edição cancelada volta ao painel, sem gravar nada.
    if estado_atual and estado_atual.startswith("AcessosFluxo:"):
        await message.answer("Ação cancelada. Nada foi alterado.")
        await painel_acessos.mostrar_painel(message, state)
        return

    # IA: a chave grátis cancelada volta ao painel da IA, sem gravar nada (P415 2).
    if estado_atual and estado_atual.startswith("ChaveFluxo:"):
        await message.answer("Ação cancelada. Nada foi alterado.")
        await painel_ia.painel_handler(message, state)
        return

    # Achadinhos: o prefixo cobre todos os estados do fluxo (cadastro, edição, remoção).
    if estado_atual and estado_atual.startswith("AchadinhosFluxo:"):
        await state.clear()
        await message.answer("Ação cancelada.")
        await painel_achadinhos(message, state)
        return
        
    # Gerenciar Fila
    if estado_atual and estado_atual.startswith("GerenciarFilaFluxo"):
        await state.clear()
        await message.answer("Ação cancelada.")
        await menu_gerenciar_fila(message, state)
        return
        
    # Espião: forçar clones volta ao menu do Espião; o resto volta aos Grupos Vigiados.
    if estado_atual == "EspiaoFluxo:aguardando_confirmacao_forcar_clones":
        await state.clear()
        await message.answer("Ação cancelada.")
        await menu_espiao_principal(message, state)
        return

    estados_espiao_vigiados = [
        "EspiaoFluxo:aguardando_novo_alvo",
        "EspiaoFluxo:aguardando_confirmacao_alvo",
        "EspiaoFluxo:aguardando_remocao_alvo",
        "EspiaoFluxo:aguardando_confirmacao_remocao",
        "EspiaoFluxo:aguardando_canal_destino",
        "EspiaoFluxo:aguardando_confirmacao_destino",
        "EspiaoFluxo:aguardando_acao_blacklist",
        "EspiaoFluxo:aguardando_blacklist_add",
        "EspiaoFluxo:aguardando_blacklist_remove",
        "EspiaoFluxo:aguardando_confirmacao_blacklist_conflito",
        "EspiaoFluxo:aguardando_acao_analise"
    ]
    
    if estado_atual and (estado_atual in estados_espiao_vigiados or estado_atual.startswith("ConfigRotinaEspiao")):
        await state.clear()
        await message.answer("Ação cancelada. Retornando aos Grupos Vigiados.")
        await menu_grupos_vigiados(message, state)
        return

    # SPAM do canal principal
    if estado_atual and estado_atual.startswith("ConfigDivulgacao:"):
        await state.clear()
        await message.answer("Ação cancelada.")
        await gerenciar_divulgacao(message, state)
        return

    # SPAM do Viral
    if estado_atual and estado_atual.startswith("ConfigDivulgacaoViral"):
        await state.clear()
        await message.answer("Ação cancelada.")
        await gerenciar_divulgacao_viral(message, state)
        return

    # SPAM por escopo (Público / Achadinhos): lê o escopo ANTES de limpar o estado,
    # senão voltaria sempre para o painel errado.
    if estado_atual and estado_atual.startswith("ConfigDivulgacaoEscopo"):
        _info = await state.get_data()
        _escopo = _info.get("escopo_div", "publico")
        await state.clear()
        await message.answer("Ação cancelada.")
        await renderizar_painel_divulgacao(message, state, _escopo)
        return
        
    # Disparador de Notas: volta ao menu dele, sem limpar o estado do módulo.
    if estado_atual and estado_atual.startswith("PainelNotasFluxo"):
        import painel_notas
        await message.answer("Ação cancelada. Voltando ao menu do disparador...", reply_markup=painel_notas.obter_teclado_menu_notas())
        await state.set_state(painel_notas.PainelNotasFluxo.menu_principal)
        return

    # Vídeos Autorais: volta ao submenu de onde veio.
    if estado_atual and estado_atual.startswith("AutoraisFluxo"):
        await state.clear()
        await message.answer("Ação cancelada.")
        
        if estado_atual in ["AutoraisFluxo:aguardando_dias_retorno", "AutoraisFluxo:aguardando_limite_videos", "AutoraisFluxo:aguardando_confirmacao_dias_retorno", "AutoraisFluxo:aguardando_confirmacao_limite_videos", "AutoraisFluxo:aguardando_janela_autorais", "AutoraisFluxo:aguardando_confirmacao_janela_autorais"]:
            await submenu_regras_retorno(message, state)
            
        elif estado_atual in ["AutoraisFluxo:aguardando_confirmacao_pausa_repost", "AutoraisFluxo:aguardando_confirmacao_pausa_robo"]:
            await submenu_status_robo(message, state)
            
        else:
            await painel_autorais(message, state)
            
        return
        
    # Rotinas: volta ao menu de rotinas do canal certo.
    if estado_atual and estado_atual.startswith("ConfigRotina"):
        menu_orig = data.get('menu_origem')
        tipo_edicao = data.get('tipo_edicao')
        await state.clear()
        logger.info("🔙 Cancelando configuração de rotina e redirecionando ao menu correto.")
        await message.answer("Ação cancelada.")

        # Cancelar a edição de uma rotina volta ao submenu "Editar Rotinas" do canal certo.
        if estado_atual in ("ConfigRotina:aguardando_novo_horario", "ConfigRotina:aguardando_link_da_isca"):
            if not menu_orig:
                if tipo_edicao in ROTINAS_VIRAIS:
                    menu_orig = "espiao"
                elif tipo_edicao in ROTINAS_PUBLICO:
                    menu_orig = "publico"
                else:
                    menu_orig = "principal"
            await state.update_data(menu_origem=menu_orig)
            await state.set_state(ConfigRotina.menu_principal)
            await submenu_editar_rotinas(message, state)
            return

        if menu_orig == "espiao" or tipo_edicao in ROTINAS_VIRAIS:
            await gerenciar_rotina_espiao(message, state)
        elif menu_orig == "publico" or tipo_edicao in ROTINAS_PUBLICO:
            await gerenciar_rotina_publico(message, state)
        else:
            await gerenciar_rotina(message, state)
        return

    # Toggle do moderador: volta ao submenu do moderador.
    if estado_atual == "SubmissaoAdminFluxo:aguardando_confirmacao_toggle":
        await state.clear()
        logger.info("🔙 Cancelamento do toggle do Moderador. Retornando ao submenu de Configurações do Robô Moderador.")
        await message.answer("Ação cancelada.")
        await submenu_robo_moderador(message, state)
        return

    # Edição de tópico do Público: volta ao menu de tópicos.
    if estado_atual in ["SubmissaoAdminFluxo:aguardando_novo_valor_grupo", "SubmissaoAdminFluxo:aguardando_confirmacao_grupo"]:
        await state.clear()
        logger.info("🔙 Cancelamento da edição de tópico. Retornando ao menu Definir Tópicos de Moderação.")
        await message.answer("Ação cancelada.")
        await menu_edicao_grupo_publico(message, state)
        return

    # Demais telas do Grupo Público: volta ao painel do Público.
    if estado_atual and estado_atual.startswith("SubmissaoAdminFluxo"):
        await state.clear()
        logger.info("🔙 Cancelamento do Painel de Submissões. Retornando ao painel do Grupo Público.")
        await message.answer("Ação cancelada.")
        await painel_submissoes(message, state)
        return

    # Pausa programada: volta às Configurações.
    if estado_atual and estado_atual.startswith("PausaProgramadaFluxo"):
        await state.clear()
        logger.info("🔙 Cancelamento da Pausa Programada. Voltando para Configurações Avançadas.")
        await message.answer("Ação cancelada. Retornando ao menu de configurações...")
        await menu_configuracoes(message, state)
        return

    logger.info("🔍 Limpeza de memória solicitada. Avaliando necessidade de rollback no contador global...")
    
    # Criar Postagem cancelado: devolve o número reservado ao contador.
    numero_reservado = data.get('numero_reservado')
    if estado_atual and estado_atual.startswith("PostagemFluxo") and numero_reservado is not None:
        async with _lock_contador:
            contador_atual = ler_contador()
            # só se ninguém usou um número depois deste
            if contador_atual == numero_reservado + 1:
                salvar_contador(numero_reservado)
                logger.info(f"⏪ Rollback executado: Número {numero_reservado} foi devolvido ao contador global com sucesso.")
            else:
                logger.warning(f"⚠️ Rollback abortado: O contador já avançou para {contador_atual} e não pode ser revertido com segurança.")

    # Apaga o vídeo baixado para a postagem cancelada.
    caminho_video = data.get('video_path')
    if caminho_video and os.path.exists(caminho_video):
        os.remove(caminho_video)
        logger.info("🧹 Vídeo temporário excluído do servidor devido ao cancelamento.")

    await state.clear()
    await message.answer("Ação cancelada e memória limpa. Voltando ao menu...", reply_markup=obter_teclado_principal())

@dp.message(Command("postar"), StateFilter("*"))
@dp.message(F.text == "Criar Postagem 📝", StateFilter("*"))
async def iniciar_postagem(message: types.Message, state: FSMContext):
    """Criar Postagem: pede o vídeo."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("🎬 Iniciando postagem com IA Copywriter.")
    await message.answer("Excelente! Envie o vídeo do produto e eu criarei a legenda de vendas para você.", reply_markup=teclado_cancelar)
    await state.set_state(PostagemFluxo.aguardando_video)

@dp.message(PostagemFluxo.aguardando_video)
async def receber_video(message: types.Message, state: FSMContext):
    """Baixa o vídeo, reserva o número e pede à IA a identificação do produto."""
    if not message.video:
        await message.answer("Por favor, envie um arquivo de vídeo.", reply_markup=teclado_cancelar)
        return

    msg_status = await message.answer("📥 Baixando e analisando o vídeo com a IA... Aguarde. ⏳", reply_markup=teclado_cancelar)
    file_id = message.video.file_id
    
    try:
        # Reserva o número da postagem já na entrada, com trava (o cancelar devolve).
        async with _lock_contador:
            numero_atual = ler_contador()
            salvar_contador(numero_atual + 1)
            logger.info(f"🔒 Concorrência blindada: Número {numero_atual} reservado. Próximo será {numero_atual + 1}.")

        # 1. Baixa o vídeo
        file_info = await bot.get_file(file_id)
        video_path = f"temp/temp_{file_id}.mp4"
        await bot.download_file(file_info.file_path, destination=video_path)

        # 2. A IA identifica o produto ("Vídeo N" + "📦 Item: ...")
        prompt_ia = legendas.prompt_do_item(numero_atual)
        
        chamada_gerada = await analisar_video_gemini(video_path, prompt_ia)
        if not chamada_gerada:
            raise Exception("Falha total na análise do vídeo pela IA.")
        logger.info("💾 Mantendo o vídeo no servidor para re-upload posterior com data atualizada.")
        
        await state.update_data(video_path=video_path, video_id=file_id, nome_produto=chamada_gerada, links=[], numero_reservado=numero_atual)
        await msg_status.delete()
        
        mensagem_aprovacao = f"{chamada_gerada}\n\n👉 <b>Esta identificação está correta?</b> Escolha uma opção abaixo:"
        
        await message.answer(mensagem_aprovacao, reply_markup=teclado_confirmacao, parse_mode="HTML")
        await state.set_state(PostagemFluxo.aguardando_confirmacao_nome)

    except Exception as e:
        erro_str = str(e)
        logger.error(f"❌ Erro na IA ou Download: {erro_str}")
        logger.info("💾 Mantendo o vídeo original no servidor apesar do erro na IA.")
        await msg_status.delete()
        
        # Traduz o erro para o admin.
        motivo = "Falha no servidor."
        if "file is too big" in erro_str.lower():
            motivo = "O vídeo ultrapassa o limite de 20MB do Telegram para Bots."
        elif "429" in erro_str:
            motivo = "Limite de velocidade da IA atingido. Aguarde 1 minuto."
        else:
            motivo = erro_str[:150] 
            
        await message.answer(f"⚠️ A IA não conseguiu processar este vídeo.\n**Motivo:** {motivo}\n\nO que você deseja fazer agora?", reply_markup=teclado_erro_ia)
        
        # Mantém o arquivo e o número reservado para tentar de novo.
        video_path_recuperacao = f"temp/temp_{file_id}.mp4"
        await state.update_data(video_path=video_path_recuperacao, video_id=file_id, links=[], numero_reservado=numero_atual)
        
        await state.set_state(PostagemFluxo.aguardando_decisao_erro)

@dp.message(PostagemFluxo.aguardando_decisao_erro)
async def processar_erro_ia(message: types.Message, state: FSMContext):
    """Depois de falha da IA: digitar o nome, tentar de novo ou digitar direto o nome."""
    texto = message.text.strip()
    
    if texto == "Digitar Manualmente ✍️":
        logger.info("✍️ Usuário optou por digitar manualmente após erro da IA.")
        await message.answer("Sem problemas. Digite manualmente APENAS O NOME DO PRODUTO ou kit:", reply_markup=teclado_cancelar)
        await state.set_state(PostagemFluxo.aguardando_chamada_manual)
        
    elif texto == "Tentar Novamente 🔄":
        logger.info("🔄 Usuário optou por tentar processar o vídeo na IA novamente.")
        data = await state.get_data()
        video_path = data.get('video_path')
        numero_atual = data.get('numero_reservado')
        
        # O arquivo sumiu: não há o que reenviar.
        if not video_path or not os.path.exists(video_path):
            await message.answer("⚠️ O arquivo de vídeo foi perdido no servidor. Por favor, clique em Cancelar e envie o vídeo novamente.", reply_markup=teclado_erro_ia)
            return
            
        msg_status = await message.answer("🔄 Reenviando vídeo para a IA analisar... Aguarde. ⏳", reply_markup=teclado_cancelar)
        
        prompt_ia = legendas.prompt_do_item(numero_atual)
        
        try:
            chamada_gerada = await analisar_video_gemini(video_path, prompt_ia)
            if not chamada_gerada:
                raise Exception("Falha total na análise de re-processamento.")
            await msg_status.delete()
            
            await state.update_data(nome_produto=chamada_gerada)
            mensagem_aprovacao = f"{chamada_gerada}\n\n👉 <b>Esta identificação está correta?</b> Escolha uma opção abaixo:"
            await message.answer(mensagem_aprovacao, reply_markup=teclado_confirmacao, parse_mode="HTML")
            await state.set_state(PostagemFluxo.aguardando_confirmacao_nome)
            
        except Exception as e:
            erro_str = str(e)
            logger.error(f"❌ Erro na tentativa de reprocessamento: {erro_str}")
            await msg_status.delete()
            motivo = "Falha no servidor."
            if "429" in erro_str:
                motivo = "Limite de velocidade da IA atingido. Aguarde 1 minuto."
            else:
                motivo = erro_str[:150] 
                
            await message.answer(f"⚠️ A IA falhou novamente.\n**Motivo:** {motivo}\n\nO que você deseja fazer agora?", reply_markup=teclado_erro_ia)
            
    elif texto != "Cancelar ❌":
        # Atalho: texto digitado direto na tela de erro vira o nome do produto.
        logger.info("✍️ Atalho: Usuário digitou o texto direto ignorando os botões de erro.")
        data = await state.get_data()
        numero_atual = data.get('numero_reservado')
        
        nome_formatado = f"Vídeo {numero_atual}\n📦 Item: {texto}"
        await state.update_data(nome_produto=nome_formatado)
        await message.answer(f"Identificação salva como:\n\n{nome_formatado}\n\nOnde você postou/vai postar este vídeo?", reply_markup=teclado_plataforma)
        await state.set_state(PostagemFluxo.aguardando_plataforma)

@dp.message(PostagemFluxo.aguardando_confirmacao_nome)
async def confirmar_nome(message: types.Message, state: FSMContext):
    """Aprova o nome da IA, pede para digitar ou aceita o texto digitado como nome."""
    texto = message.text.strip()
    if texto == "Aprovar ✅":
        logger.info("✅ Nome aprovado. Avançando para seleção de plataforma.")
        await message.answer("Onde você postou/vai postar este vídeo?", reply_markup=teclado_plataforma)
        await state.set_state(PostagemFluxo.aguardando_plataforma)
    elif texto == "Digitar Nome ✍️":
        logger.info("✍️ Transição manual solicitada para digitação do nome do produto.")
        await message.answer("Sem problemas. Digite manualmente APENAS O NOME DO PRODUTO:", reply_markup=teclado_cancelar)
        await state.set_state(PostagemFluxo.aguardando_chamada_manual)
    elif texto != "Cancelar ❌":
        # Atalho: texto digitado direto na confirmação vira o nome do produto.
        logger.info("✍️ Atalho: Usuário digitou o texto direto sobrepondo a IA.")
        data = await state.get_data()
        numero_atual = data.get('numero_reservado')
        
        nome_formatado = f"Vídeo {numero_atual}\n📦 Item: {texto}"
        await state.update_data(nome_produto=nome_formatado)
        await message.answer(f"Identificação corrigida e salva como:\n\n{nome_formatado}\n\nOnde você postou/vai postar este vídeo?", reply_markup=teclado_plataforma)
        await state.set_state(PostagemFluxo.aguardando_plataforma)

@dp.message(PostagemFluxo.aguardando_chamada_manual)
async def receber_chamada_manual(message: types.Message, state: FSMContext):
    data = await state.get_data()
    numero_atual = data.get('numero_reservado')
    
    nome_formatado = f"Vídeo {numero_atual}\n📦 Item: {message.text.strip()}"
    
    logger.info(f"✍️ Identificação manual formatada automaticamente: Vídeo {numero_atual}.")
    
    await state.update_data(nome_produto=nome_formatado)
    await message.answer(f"Identificação salva como:\n\n{nome_formatado}\n\nOnde você postou/vai postar este vídeo?", reply_markup=teclado_plataforma)
    await state.set_state(PostagemFluxo.aguardando_plataforma)

@dp.message(PostagemFluxo.aguardando_plataforma)
async def receber_plataforma(message: types.Message, state: FSMContext):
    """Shopee, TikTok ou os dois: define quais links serão pedidos."""
    plataforma = message.text
    if plataforma not in ["Ambos 🛒🎵", "Apenas Shopee 🛒", "Apenas TikTok 🎵"]:
        await message.answer("Por favor, use os botões para escolher a plataforma.")
        return
        
    await state.update_data(plataforma_escolhida=plataforma, links_shopee=[], links_tiktok=[])
    
    if plataforma in ["Ambos 🛒🎵", "Apenas Shopee 🛒"]:
        logger.info("🔀 Direcionando para fluxo de vídeo da Shopee.")
        await message.answer("Certo! Agora envie o <b>Link do Vídeo</b> que você postou na <b>SHOPEE</b>.", reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(PostagemFluxo.aguardando_link_video_shopee)
    else:
        logger.info("🔀 Direcionando para fluxo de vídeo do TikTok.")
        await message.answer("Certo! Agora envie o <b>Link do Vídeo</b> que você postou no <b>TIKTOK</b>.", reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(PostagemFluxo.aguardando_link_video_tiktok)

@dp.message(PostagemFluxo.aguardando_link_video_shopee)
async def receber_link_video_shopee(message: types.Message, state: FSMContext):
    logger.info("📥 Recebido link do vídeo da Shopee.")
    await state.update_data(link_video_shopee=message.text)
    await message.answer("Link do vídeo da Shopee salvo! 🛒\n\nAgora, envie os links dos <b>produtos da SHOPEE</b> um por um. Clique em 'Finalizar' quando terminar.", reply_markup=teclado_finalizar, parse_mode="HTML")
    await state.set_state(PostagemFluxo.aguardando_links_shopee)

@dp.message(PostagemFluxo.aguardando_link_video_tiktok)
async def receber_link_video_tiktok(message: types.Message, state: FSMContext):
    logger.info("📥 Recebido link do vídeo do TikTok.")
    await state.update_data(link_video_tiktok=message.text)
    await message.answer("Link do vídeo do TikTok salvo! 🎵\n\nAgora, envie os links dos <b>produtos do TIKTOK</b> um por um. Clique em 'Finalizar' quando acabar.", reply_markup=teclado_finalizar, parse_mode="HTML")
    await state.set_state(PostagemFluxo.aguardando_links_tiktok)

@dp.message(PostagemFluxo.aguardando_links_shopee)
async def receber_links_shopee(message: types.Message, state: FSMContext):
    data = await state.get_data()
    links = data.get('links_shopee', [])
    
    if message.text in ["Finalizar ✅", "/finalizar"]:
        plataforma = data['plataforma_escolhida']
        if plataforma == "Ambos 🛒🎵":
            logger.info("🔀 Transição manual: Produtos Shopee concluídos.")
            await message.answer("Links da Shopee salvos! 🛒\n\nAgora, envie o <b>Link do Vídeo</b> que você postou no <b>TIKTOK</b>.", reply_markup=teclado_cancelar, parse_mode="HTML")
            await state.set_state(PostagemFluxo.aguardando_link_video_tiktok)
        else:
            logger.info("✅ Fluxo Shopee concluído manualmente.")
            await finalizar_postagem(message, state)
        return

    links.append(message.text)
    await state.update_data(links_shopee=links)
    
    if len(links) >= 6:
        logger.info("✅ 🎯 Limite máximo de links da Shopee alcançado.")
        await message.answer("Link Shopee 6/6 registrado.\nLimite atingido, avançando para a próxima etapa...", parse_mode="HTML")
        
        plataforma = data['plataforma_escolhida']
        if plataforma == "Ambos 🛒🎵":
            logger.info("🔀 Transição automática: solicitando vídeo do TikTok.")
            await message.answer("Links da Shopee salvos! 🛒\n\nAgora, envie o <b>Link do Vídeo</b> que você postou no <b>TIKTOK</b>.", reply_markup=teclado_cancelar, parse_mode="HTML")
            await state.set_state(PostagemFluxo.aguardando_link_video_tiktok)
        else:
            logger.info("✅ Fluxo Shopee concluído por limite automático.")
            await finalizar_postagem(message, state)
    else:
        logger.info(f"🔗 Link Shopee {len(links)}/6 validado.")
        await message.answer(f"Link Shopee {len(links)}/6 registrado. Envie o próximo ou clique em Finalizar.", reply_markup=teclado_finalizar)

@dp.message(PostagemFluxo.aguardando_links_tiktok)
async def receber_links_tiktok(message: types.Message, state: FSMContext):
    data = await state.get_data()
    links = data.get('links_tiktok', [])

    if message.text in ["Finalizar ✅", "/finalizar"]:
        logger.info("✅ Fluxo TikTok concluído manualmente.")
        await finalizar_postagem(message, state)
        return

    links.append(message.text)
    await state.update_data(links_tiktok=links)
    
    if len(links) >= 6:
        logger.info("✅ 🎯 Limite máximo de links do TikTok alcançado.")
        await message.answer("Link TikTok 6/6 registrado.\nLimite atingido, finalizando a postagem...", parse_mode="HTML")
        await finalizar_postagem(message, state)
    else:
        logger.info(f"🔗 Link TikTok {len(links)}/6 validado.")
        await message.answer(f"Link TikTok {len(links)}/6 registrado. Envie o próximo ou clique em Finalizar.", reply_markup=teclado_finalizar)

async def finalizar_postagem(message: types.Message, state: FSMContext):
    """
    Monta a legenda (com os links), põe o vídeo na fila do canal principal no dia
    certo e mostra o recibo. Sem caber nos 1024 caracteres com as duas plataformas,
    vira dois posts (Shopee e TikTok).
    """
    data = await state.get_data()
    nome = data['nome_produto']
    video_id_fallback = data.get('video_id')
    caminho_video_original = data.get('video_path')
    plataforma = data['plataforma_escolhida']
    link_vid_shopee = data.get('link_video_shopee', "")
    link_vid_tiktok = data.get('link_video_tiktok', "")
    links_shopee = data.get('links_shopee', [])
    links_tiktok = data.get('links_tiktok', [])
    
    # A legenda no padrão do canal (legendas.legenda_do_canal), em níveis até caber nos
    # 1024 caracteres do Telegram: o texto de apoio longo, o curto e só um rodapé; com as
    # duas plataformas sem caber, dois posts.
    sem_etiqueta = 0
    if plataforma in ("Ambos 🛒🎵", "Apenas Shopee 🛒"):
        marcados = await asyncio.gather(*[com_a_etiqueta_do_canal(escrito) for escrito in [link_vid_shopee, *links_shopee]])
        link_vid_shopee, links_shopee = marcados[0][0], [link for link, _certo in marcados[1:]]
        sem_etiqueta = sum(not certo for _link, certo in marcados)
    shopee = (link_vid_shopee, links_shopee) if plataforma in ("Ambos 🛒🎵", "Apenas Shopee 🛒") else None
    tiktok = (link_vid_tiktok, links_tiktok) if plataforma in ("Ambos 🛒🎵", "Apenas TikTok 🎵") else None
    legenda_final, coube = legendas.legenda_do_canal_que_cabe(nome, shopee, tiktok)
    nivel_4_ativado = not coube and plataforma == "Ambos 🛒🎵"
    logger.info(f"📏 Legenda do canal: {len(legenda_final)} caracteres.")
    if nivel_4_ativado:
        logger.warning("🚨 A legenda das duas plataformas não cabe: vão dois posts (Shopee e TikTok).")

    # Renova a data do arquivo (sem recomprimir).
    caminho_processado = None
    if caminho_video_original and os.path.exists(caminho_video_original):
        subprocess.run(["touch", caminho_video_original])
        logger.info("📅 Data do arquivo renovada sem recompressão.")

    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    data_agendamento_base = data_na_fila_do_canal(agora)

    def adicionar_a_fila(caminho_vid, vid_id, caption):
        adicionar_na_fila_do_canal(caminho_vid, vid_id, caption, data_agendamento_base)

    caminho_final = caminho_processado if caminho_processado and os.path.exists(caminho_processado) else caminho_video_original
    
    if caminho_processado and caminho_video_original and os.path.exists(caminho_video_original):
        os.remove(caminho_video_original)

    logger.info("🚀 Aplicando blindagem: Assegurando persistência do video_id para o fallback de segurança...")

    if nivel_4_ativado:
        legenda_shopee = legendas.legenda_do_canal(nome, shopee=shopee)
        logger.info(f"📦 A agendar vídeo 1/2 (Shopee) na fila invisível para a data: {data_agendamento_base}.")
        adicionar_a_fila(caminho_final, video_id_fallback, legenda_shopee)
        
        legenda_tiktok = legendas.legenda_do_canal(nome, tiktok=tiktok)
        logger.info(f"📦 A agendar vídeo 2/2 (TikTok) na fila invisível para a data: {data_agendamento_base}.")
        adicionar_a_fila(caminho_final, video_id_fallback, legenda_tiktok)
    else:
        logger.info(f"📦 A agendar vídeo consolidado na fila invisível para a data: {data_agendamento_base}.")
        adicionar_a_fila(caminho_final, video_id_fallback, legenda_final)
        
    logger.info("💾 Ficheiro físico adormecido. A limpeza ocorrerá automaticamente após o upload escalonado.")
    
    async with _lock_contador:
        proximo_numero = ler_contador()

    # Só refaz a grade de hoje se o vídeo for para hoje; vídeo para o futuro não mexe
    # nos horários já marcados.
    if data_agendamento_base == "2000-01-01" or data_agendamento_base <= hoje_str:
        logger.info("🔄 O novo vídeo é para hoje. A recalcular a grelha de publicações em tempo real...")
        agendar_fila_postagens()
    else:
        logger.info(f"⏭️ O novo vídeo é para o futuro ({data_agendamento_base}). A grelha de hoje não será afetada.")

    # Recibo: o número reservado na entrada do vídeo. O contador aponta para o PRÓXIMO, e
    # o robô da Shopee Vídeo também tira números dele (levar_videos_do_robo_ao_canal).
    numero_criado = data.get('numero_reservado') or max(1, proximo_numero - 1)
    detalhe_posts = "2 posts · Shopee + TikTok" if nivel_4_ativado else "1 post"
    quando = quando_publica_no_canal(data_agendamento_base, agora)

    # Quantos já estão na fila desse dia (contando os que acabaram de entrar).
    try:
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT COUNT(*) FROM fila_postagens WHERE data_alvo = ?", (data_agendamento_base,))
            na_fila_do_dia = int(cursor.fetchone()[0] or 0)
    except Exception:
        na_fila_do_dia = 0

    linha_fila = f"\n📋 {na_fila_do_dia} na fila desse dia" if na_fila_do_dia else ""
    if sem_etiqueta:
        linha_fila += f"\n⚠️ {sem_etiqueta} link(s) da Shopee sem a etiqueta do canal: a Shopee não os converteu, e vão como você mandou"

    await message.answer(
        f"✅ <b>Vídeo #{numero_criado} entrou na fila</b>\n\n"
        f"<blockquote>📦 {detalhe_posts}\n"
        f"📅 Publica {quando}"
        f"{linha_fila}</blockquote>\n"
        f"<i>O horário exato é sorteado dentro da janela do dia. Próximo vídeo: #{proximo_numero}.</i>",
        parse_mode="HTML", reply_markup=obter_teclado_principal()
    )
    await state.clear()

# --- Número da postagem ---
@dp.message(F.text == "Editar Número da Postagem 🔢", StateFilter("*"))
async def menu_editar_numero(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    numero_atual = ler_contador()
    await message.answer(f"O próximo vídeo será o <b>{numero_atual}</b>.\nEscolha uma ação abaixo:", reply_markup=teclado_opcoes_numero, parse_mode="HTML")

@dp.message(F.text == "Zerar Contador 🔄")
async def confirmar_zerar_numero(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    numero_atual = ler_contador()
    logger.info("⚠️ Solicitando confirmação de segurança para zerar contador.")
    texto_confirmacao = (
        f"⚠️ <b>Atenção!</b>\n\n"
        f"O vídeo atual está no número <b>{numero_atual}</b> e iremos zerar para o vídeo número <b>1</b>.\n"
        f"Você aprova essa ação?"
    )
    await message.answer(texto_confirmacao, reply_markup=teclado_aprovar_cancelar, parse_mode="HTML")
    await state.set_state(ConfigFluxo.aguardando_confirmacao_zerar)

@dp.message(ConfigFluxo.aguardando_confirmacao_zerar)
async def processar_zerar_numero(message: types.Message, state: FSMContext):
    if message.text == "Aprovar ✅":
        salvar_contador(1)
        logger.info("🔢 Contador zerado pelo administrador após confirmação.")
        await message.answer("Contador zerado com sucesso! O próximo post será o 'Vídeo 1'.", reply_markup=obter_teclado_principal())
        await state.clear()
    else:
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.", reply_markup=teclado_aprovar_cancelar)

@dp.message(F.text == "Editar Número ✏️")
async def pedir_novo_numero(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    numero_atual = ler_contador()
    await message.answer(f"O próximo vídeo será o {numero_atual}.\n\nDigite o novo número que deseja usar (apenas números):", reply_markup=teclado_cancelar)
    await state.set_state(ConfigFluxo.aguardando_novo_numero)

@dp.message(ConfigFluxo.aguardando_novo_numero)
async def salvar_novo_numero(message: types.Message, state: FSMContext):
    if message.text.isdigit():
        novo_numero = int(message.text)
        salvar_contador(novo_numero)
        logger.info(f"🔢 Contador editado manualmente para: {novo_numero}.")
        await message.answer(f"Sucesso! O próximo post será o 'Vídeo {novo_numero}'.", reply_markup=obter_teclado_principal())
        await state.clear()
    else:
        await message.answer(f"Por favor, digite apenas números. Exemplo: {ler_contador()}", reply_markup=teclado_cancelar)

@dp.message(F.text == "🛠️ Configurações Avançadas", StateFilter("*"))
async def menu_configuracoes(message: types.Message, state: FSMContext):
    """Configurações Avançadas do canal principal."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("⚙️ Acessando Dashboard de Configurações Gerais de Automações.")
    
    dados_div = ler_alvos_divulgacao()
    status_spam = "🔴 PAUSADO" if dados_div.get("pausado", False) else "🟢 ATIVO"
    
    dados_rotina = ler_config_rotina()
    status_rotina = "🔴 PAUSADAS" if dados_rotina.get("pausado", False) else "🟢 ATIVAS"
    
    texto = (
        "⚙️ <b>Central de Configurações Gerais</b>\n\n"
        "📊 <b>Status Atual das Automações:</b>\n"
        f"📢 SPAM em Grupos: {status_spam}\n"
        f"⏰ Mensagens de Rotina: {status_rotina}\n\n"
        "Escolha o módulo que deseja configurar abaixo:"
    )
    await message.answer(texto, reply_markup=obter_teclado_configuracoes_gerais(), parse_mode="HTML")

@dp.message(F.text == "🔄 Atualizar Rotinas", StateFilter("*"))
async def confirmar_atualizar_rotinas(message: types.Message, state: FSMContext):
    """Mostra o que será remexido e espera Aprovar/Cancelar antes de recalcular."""
    if message.from_user.id != ADMIN_ID: return

    rotinas_afetadas = []
    videos_afetados = 0

    for job in scheduler.get_jobs():
        if not getattr(job, 'next_run_time', None):
            continue
        if job.id.startswith('job_fila_postagem_'):
            videos_afetados += 1
            continue
        if not (job.id.startswith('job_rotina_') or job.id.startswith('job_campanha_')):
            continue
        if descobrir_escopo_job(job.id) != "principal":
            continue

        hora = job.next_run_time.astimezone(fuso_horario).strftime("%H:%M")
        bruto = job.id.replace("job_rotina_", "").replace("job_campanha_", "")
        if job.id.startswith('job_campanha_'):
            nome = f"Aviso de Campanha ({bruto.title()})"
        else:
            base = re.sub(r'_(?:\d+|(?:intercalado|reagendado)_\d+)$', '', bruto)
            nome = NOMES_AMIGAVEIS_ROTINA.get(base, base.replace("_", " ").title())
        rotinas_afetadas.append((hora, f"🔹 <b>{nome}:</b> {hora}"))

    rotinas_afetadas.sort(key=lambda x: x[0])

    texto = "⚠️ <b>Confirmar Recálculo da Grade</b>\n\n"
    texto += "Os horários abaixo serão apagados e sorteados de novo:\n\n"

    if rotinas_afetadas:
        texto += "\n".join([i[1] for i in rotinas_afetadas]) + "\n\n"
    else:
        texto += "<i>Nenhuma rotina agendada no momento.</i>\n\n"

    if videos_afetados:
        texto += f"🎬 <b>Fila de vídeos:</b> {videos_afetados} vídeo(s) serão redistribuídos.\n\n"

    texto += "Deseja continuar?"

    logger.info(f"🔄 Aguardando aprovação do recálculo ({len(rotinas_afetadas)} rotina(s), {videos_afetados} vídeo(s)).")
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_aprovar_cancelar)
    await state.set_state(ConfigFluxo.aguardando_confirmacao_rotinas)

@dp.message(ConfigFluxo.aguardando_confirmacao_rotinas)
async def resetar_expediente(message: types.Message, state: FSMContext):
    """Recalcula a grade do dia do canal principal (rotinas e vídeos) e mostra o que mudou."""
    if message.from_user.id != ADMIN_ID: return

    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em <b>Aprovar ✅</b> ou <b>Cancelar ❌</b>.", parse_mode="HTML")
        return

    logger.info("🔄 Recálculo APROVADO pelo admin. Executando...")
    msg_status = await message.answer("🔄 Analisando o histórico de hoje e recalculando a grade restante. Aguarde...", reply_markup=teclado_cancelar)
    
    # Horários antes do recálculo
    jobs_antes = {}
    for job in scheduler.get_jobs():
        if getattr(job, 'next_run_time', None):
            jobs_antes[job.id] = job.next_run_time.astimezone(fuso_horario).strftime("%H:%M")

    agendar_tarefas_diarias(escopo="principal")
    
    # Horários depois
    jobs_depois = {}
    for job in scheduler.get_jobs():
        if getattr(job, 'next_run_time', None):
            jobs_depois[job.id] = job.next_run_time.astimezone(fuso_horario).strftime("%H:%M")

    await msg_status.delete()
    
    # Relatório do que mudou, por horário
    texto = "🔄 <b>Grade Recalculada com Sucesso!</b>\n\n"
    texto += "Aqui está o relatório do que mudou no seu dia:\n\n"
    
    mudancas_rotinas = []
    mudancas_videos = []
    
    for job_id, hora_nova in jobs_depois.items():
        hora_antiga = jobs_antes.get(job_id)
        
        if hora_antiga != hora_nova:
            marcador_tempo = f"{hora_antiga} ➡️ {hora_nova}" if hora_antiga else f"Novo Encaixe ➡️ {hora_nova}"
            
            if "rotina" in job_id or "campanha" in job_id:
                import re
                match = re.search(r'job_(?:rotina|campanha)_(.+)_(\d+)$', job_id)
                
                if match:
                    nome_base = match.group(1).replace("_", " ").title()
                    indice = int(match.group(2))
                    
                    if nome_base.lower() in ["bom dia", "boa noite"]:
                        nome_amigavel = nome_base
                    else:
                        nome_amigavel = f"{nome_base} ({indice + 1}º Envio)"
                else:
                    if job_id.startswith("job_campanha_"):
                        turno = job_id.split("_")[-1].title()
                        nome_amigavel = f"Aviso de Campanha ({turno})"
                    else:
                        nome_amigavel = job_id.replace("job_rotina_", "").replace("job_campanha_", "").replace("_", " ").title()
                        
                mudancas_rotinas.append((hora_nova, f"🔹 <b>{nome_amigavel}:</b> {marcador_tempo}"))
                
            elif "fila_postagem" in job_id:
                # Número do vídeo ("Vídeo N") lido da legenda.
                id_unico = job_id.replace("job_fila_postagem_", "")
                nome_video = f"Vídeo {id_unico[:4]}"
                try:
                    import re
                    with db.conexao() as conexao:
                        cursor = conexao.cursor()
                        cursor.execute("SELECT legenda FROM fila_postagens WHERE id_unico = ?", (id_unico,))
                        res = cursor.fetchone()
                        if res:
                            match = re.search(r'(?i)Vídeo\s+\d+', res[0])
                            if match: nome_video = match.group(0).title()
                except: pass
                
                mudancas_videos.append((hora_nova, f"📦 <b>{nome_video}:</b> {marcador_tempo}"))
                
    mudancas_rotinas.sort(key=lambda x: x[0])
    mudancas_videos.sort(key=lambda x: x[0])
    
    if mudancas_rotinas:
        texto += "⏰ <b>Rotinas e Avisos (Por Horário):</b>\n" + "\n".join([item[1] for item in mudancas_rotinas]) + "\n\n"
    if mudancas_videos:
        texto += "🎬 <b>Fila de Vídeos (Por Horário):</b>\n" + "\n".join([item[1] for item in mudancas_videos]) + "\n\n"
        
    if not mudancas_rotinas and not mudancas_videos:
        texto += "<i>Nenhuma mudança de horário ocorreu neste recálculo.</i>\n\n"
        
    texto += "✅ <b>Tudo pronto para rodar!</b>"

    await message.answer(texto, parse_mode="HTML", reply_markup=obter_teclado_configuracoes_gerais())
    await state.clear()

@dp.message(F.text == "Zerar Filas e Tarefas 🧹", StateFilter("*"))
async def menu_zerar_filas_tarefas(message: types.Message, state: FSMContext):
    """Zerar Filas e Tarefas: escolha do que limpar."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("⚠️ Solicitando seleção do tipo de limpeza de filas.")
    
    teclado_opcoes_limpeza = montar_teclado([
        [KeyboardButton(text="Limpar Tudo (Geral) 💥")],
        [KeyboardButton(text="Limpar Fila do Espião 🕵️"), KeyboardButton(text="Limpar Fila Espelhador 🔄")],
        [KeyboardButton(text="Limpar Fila Autorais 🎥"), KeyboardButton(text="Voltar ao Menu Anterior 🔙")]
    ])
    
    texto = (
        "🧹 <b>CENTRAL DE LIMPEZA DO SERVIDOR</b>\n\n"
        "Escolha qual módulo você deseja esvaziar. As suas configurações do robô (textos, horários, alvos) <b>nunca</b> são apagadas.\n\n"
        "🛡️ <i>Nota: A Fila Principal (SQLite) está protegida e nunca será apagada por este menu.</i>\n\n"
        "👉 <b>Fila Espião:</b> Apaga clones retidos no radar e exclui os arquivos de vídeo do servidor.\n"
        "👉 <b>Fila Espelhador:</b> Apaga a repassagem de vídeos pendentes e seus respectivos arquivos.\n"
        "👉 <b>Fila Autorais:</b> Apaga os vídeos de retorno pendentes no banco de dados e arquivos físicos.\n"
        "👉 <b>Geral:</b> Esvazia o Espião, Espelhador, Autorais, apaga o lixo temporário, exclui backups e limpa logs do Ubuntu."
    )
    await message.answer(texto, reply_markup=teclado_opcoes_limpeza, parse_mode="HTML")
    await state.set_state(ConfigFluxo.aguardando_selecao_limpeza)

@dp.message(ConfigFluxo.aguardando_selecao_limpeza)
async def pedir_confirmacao_acao_limpeza(message: types.Message, state: FSMContext):
    """Confirma a limpeza escolhida antes de executar."""
    opcoes_validas = [
        "Limpar Tudo (Geral) 💥", "Limpar Fila do Espião 🕵️", "Limpar Fila Espelhador 🔄", "Limpar Fila Autorais 🎥"
    ]

    # "Voltar" devolve às Opções do Servidor, de onde o usuário veio.
    if message.text in ("Voltar ao Menu Anterior 🔙", "Cancelar ❌"):
        await menu_opcoes_servidor_handler(message, state)
        return

    if message.text not in opcoes_validas:
        await message.answer("Por favor, utilize os botões abaixo para escolher a limpeza.")
        return

    await state.update_data(tipo_limpeza=message.text)

    teclado_confirmacao = montar_teclado([[KeyboardButton(text="Aprovar Exclusão ✅"), KeyboardButton(text="Voltar ao Menu Anterior 🔙")]])

    await message.answer(f"⚠️ <b>Atenção:</b> Você está prestes a executar a operação: <b>{message.text}</b>.\n\nEsta ação apagará arquivos físicos e limpará a fila selecionada. Deseja continuar?", reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigFluxo.aguardando_acao_limpeza)

@dp.message(ConfigFluxo.aguardando_acao_limpeza)
async def processar_zerar_filas_tarefas(message: types.Message, state: FSMContext):
    """
    Executa a limpeza escolhida: tira das filas os pendentes (Espião, Espelhador,
    Autorais) e apaga os arquivos; varre o lixo de temp/; no Limpar Tudo, também os
    .bkp e os logs do sistema.
    """
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return
        
    # Aqui o passo anterior é a própria lista de limpezas, não o menu do servidor.
    if message.text in ("Voltar ao Menu Anterior 🔙", "Cancelar ❌"):
        await menu_zerar_filas_tarefas(message, state)
        return

    if message.text != "Aprovar Exclusão ✅":
        await message.answer("Por favor, utilize os botões para aprovar ou cancelar a exclusão.")
        return

    data = await state.get_data()
    tipo_limpeza = data.get("tipo_limpeza")

    msg_status = await message.answer(f"🧹 <b>Executando: {tipo_limpeza}...</b> Isso pode levar alguns segundos. ⏳", reply_markup=teclado_cancelar, parse_mode="HTML")
    logger.info(f"🚀 Iniciando protocolo de limpeza modular: {tipo_limpeza}")
    
    limpar_tudo = tipo_limpeza == "Limpar Tudo (Geral) 💥"
    limpar_espiao = tipo_limpeza == "Limpar Fila do Espião 🕵️" or limpar_tudo
    limpar_espelhador = tipo_limpeza == "Limpar Fila Espelhador 🔄" or limpar_tudo
    limpar_autorais = tipo_limpeza == "Limpar Fila Autorais 🎥" or limpar_tudo

    relatorio = {
        "espiao": 0,
        "espelhador": 0,
        "autorais": 0,
        "arquivos": 0,
        "espaco_mb": 0.0
    }

    def apagar_arquivo(caminho):
        if caminho and os.path.exists(caminho):
            try:
                tamanho = os.path.getsize(caminho) / (1024 * 1024)
                os.remove(caminho)
                relatorio["arquivos"] += 1
                relatorio["espaco_mb"] += tamanho
            except: pass

    # 1. Espião: tira os pendentes da fila e apaga os arquivos
    if limpar_espiao:
        try:
            fila_clonagem = ler_fila_clonagem()
            mantidos_espiao = []
            for item in fila_clonagem.get("fila", []):
                if item.get("processado") in [True, 1, "true", "True"]:
                    mantidos_espiao.append(item)
                else:
                    apagar_arquivo(item.get("caminho_video"))
                    relatorio["espiao"] += 1
            fila_clonagem["fila"] = mantidos_espiao
            salvar_fila_clonagem(fila_clonagem)
        except Exception:
            pass
            
    # 2. Espelhador: tira os pendentes da fila
    if limpar_espelhador:
        def tirar_pendentes(dados):
            pendentes = [i for i in dados["fila"] if i.get("processado") not in [True, 1, "true", "True"]]
            dados["fila"] = [i for i in dados["fila"] if i.get("processado") in [True, 1, "true", "True"]]
            return pendentes

        for item in fila_espelhador.atualizar(tirar_pendentes) or []:
            apagar_arquivo(item.get("caminho_video"))
            relatorio["espelhador"] += 1

    # 3. Autorais: tira os pendentes da fila de retorno e apaga os arquivos
    if limpar_autorais:
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
            
                cursor.execute("SELECT caminho_arquivo FROM fila_autorais WHERE processado = 0")
                para_apagar = cursor.fetchall()
                for item in para_apagar:
                    apagar_arquivo(item[0])
                    relatorio["autorais"] += 1
                
                cursor.execute("DELETE FROM fila_autorais WHERE processado = 0")
        except Exception:
            pass

    # 4. Pasta temp: apaga o lixo, mas não os arquivos que ainda estão em alguma fila
    # pendente (Espião, Espelhador, Público...) nem os mexidos nos últimos 10 min
    # (download em andamento). Os das filas limpas acima já foram apagados com elas.
    try:
        if os.path.exists("temp"):
            protegidos = _caminhos_protegidos()
            recente = time.time() - 600
            for filename in os.listdir("temp"):
                caminho_completo = os.path.join("temp", filename)
                if not os.path.isfile(caminho_completo):
                    continue
                if os.path.abspath(caminho_completo) in protegidos or os.path.getmtime(caminho_completo) > recente:
                    continue
                apagar_arquivo(caminho_completo)
    except Exception:
        pass

    # 5. Arquivos .bkp da raiz (JSON antigos já migrados), só no Limpar Tudo
    if limpar_tudo:
        try:
            for filename in os.listdir("."):
                if filename.endswith(".bkp") and os.path.isfile(filename):
                    apagar_arquivo(filename)
        except Exception:
            pass

    # 6. Logs do sistema (journalctl, mantém 2 dias), só no Limpar Tudo
    status_ubuntu = "Não executada"
    if limpar_tudo:
        try:
            comando_linux = await asyncio.create_subprocess_exec(
                "sudo", "journalctl", "--vacuum-time=2d",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await comando_linux.communicate()
            if comando_linux.returncode == 0:
                status_ubuntu = "✅ Concluída (Mantendo últimos 2 dias)"
            else:
                status_ubuntu = "⚠️ Falha de permissão (sudo)"
        except Exception:
            status_ubuntu = "❌ Erro ao acessar terminal"

    await msg_status.delete()
    
    texto_final = (
        "✨ <b>Operação Concluída!</b>\n\n"
        "Relatório de eliminação:\n"
        f"🗑️ <b>{relatorio['espiao']}</b> clones do Espião\n"
        f"🗑️ <b>{relatorio['espelhador']}</b> itens do Espelhador\n"
        f"🗑️ <b>{relatorio['autorais']}</b> vídeos de Autorais\n"
        f"🧹 <b>{relatorio['arquivos']}</b> ficheiros físicos temporários apagados\n"
        f"💾 <b>{relatorio['espaco_mb']:.2f} MB</b> liberados no servidor!\n"
    )
    
    if limpar_tudo:
        texto_final += f"\n🖥️ <b>Limpeza do SO:</b>\nLogs do Ubuntu: {status_ubuntu}\n"
        
    texto_final += "\nO seu ambiente de trabalho está atualizado."
    
    # Mostra o relatório e volta ao menu de limpeza.
    await message.answer(texto_final, parse_mode="HTML")
    await menu_zerar_filas_tarefas(message, state)

@dp.message(F.text == "Outros Canais 🗂️", StateFilter("*"))
async def menu_outros_canais(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("🗂️ Acessando a gaveta de Outros Canais.")
    await message.answer("Selecione o robô ou módulo secundário que deseja gerir:", reply_markup=teclado_outros_canais)

@dp.message(F.text == "Voltar ao Início 🔙", StateFilter("*"))
async def voltar_inicio(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await state.update_data(painel_atual="raiz")
    await message.answer("🏠 Voltando ao Painel Inicial.", reply_markup=obter_teclado_raiz())

@dp.message(F.text == "Voltar aos Canais 🔙", StateFilter("*"))
async def voltar_outros_canais(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await message.answer("Selecione o robô ou módulo secundário que deseja gerir:", reply_markup=teclado_outros_canais)

@dp.message(F.text == "Gerador de Achadinhos 🛍️", StateFilter("*"))
async def painel_achadinhos(message: types.Message, state: FSMContext):
    """Painel do Gerador de Achadinhos: nichos, destino, termos, janela e nichos por ciclo."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    cache_nomes = ler_cache_nomes_grupos()
    
    texto = "🛍️ <b>Painel do Gerador de Achadinhos</b>\n\n"
    texto += f"O motor autônomo está configurado para inspecionar <b>{len(nichos)} nicho(s) de mercado</b> em ciclo.\n"
    
    if not nichos:
        texto += "\n<i>Nenhum nicho configurado. Clique em 'Adicionar Nicho ➕' para começar.</i>"
    else:
        for i, nicho in enumerate(nichos, 1):
            # Mesmo formatar_nome_alvo dos outros painéis: com o tópico, nichos do mesmo grupo
            # não aparecem com destino idêntico.
            destino = nicho.get("destino")
            thread_id = str(nicho.get("thread_id", "0") or "0")
            alvo = f"{destino}:{thread_id}" if thread_id != "0" else str(destino)

            # "Grupo › Tópico" vira duas linhas (no celular, uma linha só embola). Sem o
            # separador, o nome inteiro fica na linha do grupo.
            nome_completo = formatar_nome_alvo(alvo, cache_nomes)
            if " › " in nome_completo:
                nome_grupo, nome_topico = nome_completo.split(" › ", 1)
            else:
                nome_grupo, nome_topico = nome_completo, None

            texto += f"\n🎯 <b>{i}. {nicho.get('nome')}</b>\n"
            texto += f"   └ Publica em: {nome_clicavel(nome_grupo, destino)}\n"
            if nome_topico:
                texto += f"   └ Tópico: {nome_clicavel(nome_topico, alvo)}\n"
            texto += f"   └ ID: <code>{alvo}</code>\n"
            texto += f"   └ Termos Rastreados: {', '.join(nicho.get('keywords', []))}\n"
            
    janela_txt = "24h" if config.get("inicio", 8) == 0 and config.get("fim", 22) == 24 \
                 else f"{config.get('inicio', 8)}h às {config.get('fim', 22)}h"
    texto += f"\n\n⏰ <b>Janela de postagem:</b> {janela_txt}"
    texto += f"\n🔄 <b>Nichos por ciclo:</b> {config.get('nichos_por_ciclo', 2)}"
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_menu_achadinhos)
    await state.set_state(AchadinhosFluxo.menu_principal)

@dp.message(F.text == "Forçar Garimpo 🚀", StateFilter("*"))
async def forcar_garimpo_achadinhos(message: types.Message):
    """Roda um garimpo agora, fora da agenda e ignorando a janela."""
    if message.from_user.id != ADMIN_ID: return
    await message.answer("🚀 <b>Motor Acionado!</b> O garimpo extrairá as melhores ofertas nos nichos mapeados de forma silenciosa no servidor. Em instantes elas cairão nos canais.", parse_mode="HTML")
    criar_task(processar_garimpo_automatico(forcado=True))

# --- Achadinhos: adicionar nicho ---
@dp.message(AchadinhosFluxo.menu_principal, F.text == "Adicionar Nicho ➕")
async def pedir_nome_nicho(message: types.Message, state: FSMContext):
    await message.answer("Vamos configurar um novo robô de garimpo!\n\nQual será o <b>Nome deste nicho</b>? (Ex: Achadinhos Tech, Moda Feminina)", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AchadinhosFluxo.aguardando_nome)

@dp.message(AchadinhosFluxo.aguardando_nome)
async def pedir_destino_nicho(message: types.Message, state: FSMContext):
    nome_nicho = message.text.strip()
    await state.update_data(novo_nome_nicho=nome_nicho)
    logger.info(f"🛍️ Criando novo nicho: {nome_nicho}")
    await message.answer(
        f"Nome salvo: <b>{nome_nicho}</b>\n\n"
        "Agora cole o <b>link do tópico</b> onde as ofertas serão postadas.\n\n"
        "<i>Abra o tópico no Telegram Web e copie a URL da barra de endereço. "
        "Também aceito o link t.me/c/... ou o ID cru.</i>\n\n"
        "<code>https://web.telegram.org/a/#-1004460669033_195</code>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(AchadinhosFluxo.aguardando_destino)

@dp.message(AchadinhosFluxo.aguardando_destino)
async def pedir_thread_nicho(message: types.Message, state: FSMContext):
    """Recebe o link do tópico do nicho e pede as palavras-chave."""
    # Um campo só: o link já traz grupo e tópico.
    destino_nicho, thread_id = extrair_destino_e_topico(message.text)

    if not destino_nicho:
        await message.answer(
            "❌ Não consegui achar o ID nesse link.\n\n"
            "<i>O link público (t.me/nomedogrupo) não serve — ele não tem o número. "
            "Abra o tópico no Telegram Web e copie a URL, ou mande o ID direto.</i>",
            parse_mode="HTML", reply_markup=teclado_cancelar
        )
        return

    await state.update_data(novo_destino_nicho=destino_nicho, novo_thread_id=thread_id)

    onde = f"tópico <code>{thread_id}</code>" if thread_id != "0" else "chat principal"
    await message.answer(
        f"✅ Grupo: <code>{destino_nicho}</code> · {onde}\n\n"
        "Por fim, digite as <b>Palavras-chave</b> que o motor usará para rastrear "
        "produtos na Shopee. Separe-as por vírgula.\n"
        "Exemplo: <code>smartwatch, fone bluetooth, gamer</code>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(AchadinhosFluxo.aguardando_keywords)

@dp.message(AchadinhosFluxo.aguardando_keywords)
async def salvar_novo_nicho(message: types.Message, state: FSMContext):
    """Grava o nicho novo."""
    keywords_raw = message.text.strip()
    keywords_lista = [k.strip() for k in keywords_raw.split(",") if k.strip()]
    
    if not keywords_lista:
        await message.answer("Nenhuma palavra-chave detectada. Tente novamente separando por vírgulas:", reply_markup=teclado_cancelar)
        return

    data = await state.get_data()
    nome = data.get("novo_nome_nicho")
    destino = data.get("novo_destino_nicho")
    thread_id = data.get("novo_thread_id", "0")
    
    config = ler_achadinhos_config()
    novo_nicho = {
        "nome": nome,
        "destino": destino,
        "thread_id": thread_id,
        "keywords": keywords_lista
    }
    
    config.setdefault("nichos", []).append(novo_nicho)
    salvar_achadinhos_config(config)
        
    logger.info(f"✅ Nicho '{nome}' adicionado com sucesso e ativo no radar!")
    await message.answer(f"✅ Nicho <b>{nome}</b> criado e ativado com sucesso!", parse_mode="HTML")
    await painel_achadinhos(message, state)

# --- Achadinhos: remover nicho ---
@dp.message(AchadinhosFluxo.menu_principal, F.text == "Remover Nicho 🗑️")
async def pedir_remocao_nicho(message: types.Message, state: FSMContext):
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    
    if not nichos:
        await message.answer("Não há nichos configurados para remover.")
        return
        
    texto = "Qual nicho deseja excluir? Digite o <b>NÚMERO</b> correspondente:\n\n"
    for i, nicho in enumerate(nichos, 1):
        texto += f"<b>{i}.</b> {nicho.get('nome')} (Canal: {nicho.get('destino')})\n"
        
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AchadinhosFluxo.aguardando_remocao)

@dp.message(AchadinhosFluxo.aguardando_remocao)
async def confirmar_remocao_nicho(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o número do nicho.")
        return
        
    indice = int(message.text) - 1
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    
    if 0 <= indice < len(nichos):
        nicho_selecionado = nichos[indice]
        await state.update_data(indice_nicho_remocao=indice)
        
        teclado_confirmacao = montar_teclado([[KeyboardButton(text="Confirmar Exclusão ✅"), KeyboardButton(text="Cancelar ❌")]])
        await message.answer(f"Tem certeza que deseja apagar permanentemente o nicho <b>{nicho_selecionado.get('nome')}</b> do motor?", parse_mode="HTML", reply_markup=teclado_confirmacao)
        await state.set_state(AchadinhosFluxo.aguardando_confirmacao_remocao)
    else:
        await message.answer("Número inválido. Tente novamente:")

@dp.message(AchadinhosFluxo.aguardando_confirmacao_remocao)
async def processar_remocao_nicho(message: types.Message, state: FSMContext):
    if message.text != "Confirmar Exclusão ✅":
        await message.answer("Use os botões para confirmar ou cancelar.")
        return
        
    data = await state.get_data()
    indice = data.get("indice_nicho_remocao")
    
    config = ler_achadinhos_config()
    if indice is not None and 0 <= indice < len(config.get("nichos", [])):
        removido = config["nichos"].pop(indice)
        salvar_achadinhos_config(config)
        logger.info(f"🗑️ Nicho '{removido.get('nome')}' excluído.")
        await message.answer(f"✅ Nicho '{removido.get('nome')}' removido com sucesso!")
    
    await painel_achadinhos(message, state)

# --- Achadinhos: editar nicho ---
@dp.message(AchadinhosFluxo.menu_principal, F.text == "Editar Nicho ✏️")
async def pedir_edicao_nicho(message: types.Message, state: FSMContext):
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    
    if not nichos:
        await message.answer("Não há nichos configurados para editar.")
        return
        
    texto = "Qual nicho deseja editar? Digite o <b>NÚMERO</b> correspondente:\n\n"
    for i, nicho in enumerate(nichos, 1):
        texto += f"<b>{i}.</b> {nicho.get('nome')}\n"
        
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AchadinhosFluxo.aguardando_selecao_edicao)

@dp.message(AchadinhosFluxo.aguardando_selecao_edicao)
async def selecionar_campo_edicao(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o número.")
        return
        
    indice = int(message.text) - 1
    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])
    
    if 0 <= indice < len(nichos):
        nicho = nichos[indice]
        await state.update_data(indice_nicho_edicao=indice)
        
        texto = f"🎯 Editando: <b>{nicho.get('nome')}</b>\nO que você deseja alterar?"
        await message.answer(texto, parse_mode="HTML", reply_markup=teclado_edicao_nicho)
        await state.set_state(AchadinhosFluxo.aguardando_campo_edicao)
    else:
        await message.answer("Número inválido. Tente novamente:")

@dp.message(AchadinhosFluxo.aguardando_campo_edicao)
async def pedir_novo_valor_edicao(message: types.Message, state: FSMContext):
    opcoes = {
        "Editar Nome 📝": ("nome", "Digite o novo <b>Nome</b> para este nicho:"),
        "Editar Destino 🎯": ("destino", "Digite o novo <b>ID do Canal/Grupo</b> de destino:"),
        "Editar Tópico 💬": ("thread_id", "Digite o novo <b>ID do Tópico (Thread)</b> (ou 0 para geral):"),
        "Editar Palavras-chave 🔑": ("keywords", "Digite a nova lista de <b>Palavras-chave</b> separadas por vírgula.\n\n<i>⚠️ A lista atual será substituída por inteiro, não somada. Você verá o antes e o depois antes de confirmar.</i>")
    }
    
    selecao = opcoes.get(message.text)
    if not selecao:
        await message.answer("Use os botões abaixo para escolher o que editar.")
        return
        
    campo, pergunta = selecao
    await state.update_data(campo_edicao=campo)
    await message.answer(pergunta, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(AchadinhosFluxo.aguardando_novo_valor_edicao)

def _mostrar_valor_campo(valor):
    """Lista vira texto legível; o resto sai como está."""
    if isinstance(valor, list):
        return ", ".join(valor) if valor else "(vazio)"
    return str(valor) if valor not in (None, "") else "(vazio)"


@dp.message(AchadinhosFluxo.aguardando_novo_valor_edicao)
async def revisar_edicao_nicho(message: types.Message, state: FSMContext):
    """Mostra o antes e o depois do campo editado e pede confirmação."""
    # Edição destrutiva (a lista antiga some): mostra o antes e o depois e espera
    # confirmação.
    data = await state.get_data()
    indice = data.get("indice_nicho_edicao")
    campo = data.get("campo_edicao")
    novo_valor = message.text.strip()

    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])

    if not (0 <= indice < len(nichos)):
        await message.answer("❌ Nicho não encontrado. A lista pode ter mudado.")
        await painel_achadinhos(message, state)
        return

    if campo == "keywords":
        novo_valor = [k.strip() for k in novo_valor.split(",") if k.strip()]
        if not novo_valor:
            await message.answer("Nenhuma palavra-chave detectada. Separe por vírgulas e tente de novo:",
                                 reply_markup=teclado_cancelar)
            return

    valor_antigo = nichos[indice].get(campo, "")
    await state.update_data(valor_pendente=novo_valor)

    quantia = f" ({len(novo_valor)} palavras)" if campo == "keywords" else ""
    await message.answer(
        f"📋 <b>Confira antes de salvar</b>\n"
        f"Nicho: <b>{nichos[indice].get('nome')}</b> · Campo: <code>{campo}</code>\n\n"
        f"<b>Como está:</b>\n<i>{_mostrar_valor_campo(valor_antigo)}</i>\n\n"
        f"<b>Como vai ficar{quantia}:</b>\n{_mostrar_valor_campo(novo_valor)}\n\n"
        "Confirma a troca?",
        parse_mode="HTML",
        reply_markup=montar_teclado([[KeyboardButton(text="Confirmar ✅")], [KeyboardButton(text="Cancelar ❌")]])
    )
    await state.set_state(AchadinhosFluxo.aguardando_confirmacao_edicao)


@dp.message(AchadinhosFluxo.aguardando_confirmacao_edicao)
async def salvar_edicao_nicho(message: types.Message, state: FSMContext):
    if message.text != "Confirmar ✅":
        await message.answer("Use <b>Confirmar ✅</b> para salvar ou <b>Cancelar ❌</b> para desistir.",
                             parse_mode="HTML")
        return

    data = await state.get_data()
    indice = data.get("indice_nicho_edicao")
    campo = data.get("campo_edicao")
    novo_valor = data.get("valor_pendente")

    config = ler_achadinhos_config()
    nichos = config.get("nichos", [])

    if 0 <= indice < len(nichos):
        nichos[indice][campo] = novo_valor
        salvar_achadinhos_config(config)
        logger.info(f"✏️ Nicho {indice+1} atualizado. Campo '{campo}' alterado.")
        await message.answer("✅ Nicho atualizado com sucesso!")

    await painel_achadinhos(message, state)

@dp.message(AchadinhosFluxo.menu_principal, F.text == "Janela de Horário ⏰")
async def pedir_janela_achadinhos(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return

    config = ler_achadinhos_config()
    inicio = config.get("inicio", 8)
    fim = config.get("fim", 22)

    await message.answer(
        f"Defina a <b>Janela de Horário</b> em que o garimpo pode publicar ofertas.\n\n"
        f"Envie no formato <code>Inicio-Fim</code> (Exemplo: <code>{exemplos.janela('achadinhos', inicio, fim, '8-22')}</code>) "
        "ou clique no botão para rodar 24h.\n"
        f"<i>Janela atual: {inicio}h às {fim}h</i>",
        parse_mode="HTML",
        reply_markup=teclado_janela_dia_todo
    )
    await state.set_state(AchadinhosFluxo.aguardando_janela)


@dp.message(AchadinhosFluxo.aguardando_janela)
async def confirmar_janela_achadinhos(message: types.Message, state: FSMContext):
    if message.text == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return

    texto = message.text.strip()

    if texto == "Dia Todo (24h) 🕛" or texto.lower() == "dia todo":
        inicio, fim = 0, 24
    else:
        match = re.match(r"^(\d{1,2})\s*-\s*(\d{1,2})$", texto)
        if not match:
            config = ler_achadinhos_config()
            exemplo = exemplos.janela("achadinhos", config.get("inicio", 8), config.get("fim", 22), "8-22")
            await message.answer(f"⚠️ Formato inválido! Use exatamente como no exemplo: <code>{exemplo}</code>.",
                                 parse_mode="HTML", reply_markup=teclado_janela_dia_todo)
            return
        inicio, fim = map(int, match.groups())
        if inicio >= fim or inicio < 0 or fim > 24:
            await message.answer("⚠️ Valores inválidos! A hora de início precisa ser menor que a do fim (0 a 24).",
                                 reply_markup=teclado_janela_dia_todo)
            return

    # O intervalo é sorteado (rajada/normal/sumiço), ~2 h na média: a conta sai como
    # faixa, não como número exato.
    ciclos = max(1, (fim - inicio) // 2)
    qtd_nichos = len(ler_achadinhos_config().get("nichos", []))
    total_dia = ciclos * qtd_nichos

    await state.update_data(janela_inicio=inicio, janela_fim=fim)

    texto_exibicao = "24 horas por dia" if inicio == 0 and fim == 24 else f"entre {inicio}h e {fim}h"
    teclado_conf = teclado_aprovar_cancelar
    await message.answer(
        f"Confirmar a janela de garimpo <b>{texto_exibicao}</b>?\n\n"
        f"<i>Dará algo entre {max(1, ciclos - 2)} e {ciclos + 2} ciclo(s) por dia — o "
        f"intervalo é sorteado, não é fixo. Com {qtd_nichos} nicho(s) cadastrado(s), "
        f"fica em torno de {total_dia} publicações diárias no grupo.</i>",
        parse_mode="HTML",
        reply_markup=teclado_conf
    )
    await state.set_state(AchadinhosFluxo.aguardando_confirmacao_janela)


@dp.message(AchadinhosFluxo.aguardando_confirmacao_janela)
async def salvar_janela_achadinhos(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Use <b>Aprovar ✅</b> para salvar ou <b>Cancelar ❌</b> para desistir.",
                             parse_mode="HTML")
        return

    data = await state.get_data()
    config = ler_achadinhos_config()
    config["inicio"] = data.get("janela_inicio", 8)
    config["fim"] = data.get("janela_fim", 22)
    salvar_achadinhos_config(config)
    exemplos.lembrar_janela("achadinhos", config["inicio"], config["fim"])

    logger.info(f"⏰ [Achadinhos] Janela alterada para {config['inicio']}h–{config['fim']}h.")
    await message.answer(f"✅ Janela salva: <b>{config['inicio']}h às {config['fim']}h</b>.", parse_mode="HTML")
    await painel_achadinhos(message, state)

@dp.message(AchadinhosFluxo.menu_principal, F.text == "Nichos por Ciclo 🔄")
async def pedir_nichos_ciclo(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return

    config = ler_achadinhos_config()
    total = len(config.get("nichos", []))
    atual = config.get("nichos_por_ciclo", 2)

    await message.answer(
        f"Quantos nichos o garimpo atende <b>por ciclo</b>?\n\n"
        f"<i>Este valor é a MÉDIA: cada rodada sorteia um pouco mais ou um pouco "
        f"menos, e o nicho é escolhido por sorteio (pode repetir). Quanto menor o "
        f"número, menos posts por vez no grupo.</i>\n\n"
        f"Digite um número de <b>1</b> a <b>{max(1, total)}</b>.\n"
        f"<i>Atualmente: {atual} de {total} nicho(s) por ciclo.</i>",
        parse_mode="HTML", reply_markup=teclado_cancelar
    )
    await state.set_state(AchadinhosFluxo.aguardando_nichos_ciclo)


@dp.message(AchadinhosFluxo.aguardando_nichos_ciclo)
async def salvar_nichos_ciclo(message: types.Message, state: FSMContext):
    config = ler_achadinhos_config()
    total = max(1, len(config.get("nichos", [])))

    try:
        valor = int(message.text.strip())
    except (TypeError, ValueError):
        await message.answer(f"⚠️ Digite apenas um número de 1 a {total}.", reply_markup=teclado_cancelar)
        return

    if not (1 <= valor <= total):
        await message.answer(f"⚠️ O número precisa ficar entre 1 e {total}.", reply_markup=teclado_cancelar)
        return

    config["nichos_por_ciclo"] = valor
    salvar_achadinhos_config(config)

    inicio = int(config.get("inicio", 8))
    fim = int(config.get("fim", 22))
    ciclos = max(1, (fim - inicio) // 2)

    logger.info(f"🔄 [Achadinhos] Rodízio ajustado para {valor} nicho(s) por ciclo.")
    await message.answer(
        f"✅ Salvo: <b>{valor}</b> nicho(s) por ciclo.\n\n"
        f"<i>Com {ciclos} ciclo(s) por dia, dará cerca de {ciclos * valor} publicações "
        f"diárias no grupo, e cada nicho será atendido a cada {max(1, total // valor)} ciclo(s).</i>",
        parse_mode="HTML"
    )
    await painel_achadinhos(message, state)

@dp.message(F.text == "Voltar ao Menu Espião 🔙", StateFilter("*"))
async def voltar_menu_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando ao Menu Principal do Espião...")
    await state.clear()
    await menu_espiao_principal(message, state)

@dp.message(F.text == "⚙️ Automações (SPAM e Rotina)\u200b", StateFilter("*"))
async def menu_automacoes_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("⚙️ Acessando Dashboard de Automações do Espião.")
    
    dados_div = ler_alvos_divulgacao_viral()
    status_spam = "🔴 PAUSADO" if dados_div.get("pausado", False) else "🟢 ATIVO"
    
    dados_rotina = ler_config_rotina()
    status_rotina = "🔴 PAUSADAS" if dados_rotina.get("pausado_viral", False) else "🟢 ATIVAS"
    
    texto = (
        "⚙️ <b>Central de Automações do Espião</b>\n\n"
        "📊 <b>Status Atual das Automações:</b>\n"
        f"📢 SPAM do Viral: {status_spam}\n"
        f"⏰ Rotinas do Viral: {status_rotina}\n\n"
        "Escolha o módulo que deseja configurar abaixo:"
    )
    await message.answer(texto, reply_markup=teclado_automacoes_espiao, parse_mode="HTML")

@dp.message(F.text == "Voltar às Automações 🔙", StateFilter("*"))
async def voltar_para_automacoes_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando à Central de Automações do Espião.")
    await state.clear()
    await menu_automacoes_espiao(message, state)

@dp.message(F.text == "Voltar às Configs 🔙", StateFilter("*"))
async def voltar_para_configs_avancadas(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando à Central de Configurações Avançadas.")
    await state.clear()
    await menu_configuracoes(message, state)

@dp.message(F.text == "Voltar 🔙", StateFilter("*"))
async def voltar_configs(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    await message.answer("Painel de Controle atualizado.", reply_markup=obter_teclado_principal())

# --- Painel do Espião ---
@dp.message(F.text == "Espião Afiliados 🕵️")
async def menu_espiao_principal(message: types.Message, state: FSMContext):
    """Painel do Espião: fila de clonagem, canais vigiados, destino, janela e atraso."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    logger.info("🚀 Iniciando consolidação de estatísticas para o painel do Espião...")
    
    # 1. Vídeos pendentes na fila de clonagem
    fila_data = ler_fila_clonagem()
    fila = fila_data.get("fila", [])
    videos_pendentes = len([item for item in fila if item.get("processado") not in [True, 1, "true", "True"]])
    
   # 2. Canais vigiados e destino
    dados_espiao = ler_alvos_espiao()
    concorrentes = dados_espiao.get("alvos", [])
    qtd_concorrentes = len(concorrentes)
    canal_destino = dados_espiao.get("canal_destino")
    
    # Destino com o nome, não só o ID
    if not canal_destino:
        display_destino = "<i>Não definido</i>"
    else:
        status_destino = dados_espiao.get("status_destino", {})
        nome_dest = status_destino.get("nome", str(canal_destino))
        if nome_dest == str(canal_destino):
            cache_nomes = ler_cache_nomes_grupos()
            nome_dest = cache_nomes.get(str(canal_destino), str(canal_destino))
        
        display_destino = f"{nome_clicavel(nome_dest, canal_destino)} (<code>{canal_destino}</code>)" if nome_dest != str(canal_destino) else f"<code>{canal_destino}</code>"

    # Janela, atraso e modo do Espião
    inicio_e = dados_espiao.get("inicio", 10)
    fim_e = dados_espiao.get("fim", 22)
    modo_e = dados_espiao.get("modo", "aleatorio").title()
    intervalo_e = dados_espiao.get("intervalo_dias", 1)
    
    # 3. Texto do painel
    texto = "🕵️ <b>Painel Principal do Espião</b>\n\n"
    texto += f"📦 <b>Fila de clonagem:</b> {videos_pendentes} vídeos aguardando.\n"
    texto += f"📡 <b>Radar operacional:</b> {qtd_concorrentes} concorrentes vigiados.\n"
    texto += f"🎯 <b>Canal de destino:</b> {display_destino}\n"
    texto += f"🕒 <b>Janela de Postagem:</b> {inicio_e}h às {fim_e}h\n"
    texto += f"📅 <b>Atraso (Defasagem):</b> D+{intervalo_e} (Modo: {modo_e})\n\n"
    texto += "Escolha uma opção para gerenciar:"
    
    logger.info("✅ Sucesso: Painel unificado do Espião renderizado com logs operacionais.")
    await message.answer(texto, reply_markup=teclado_menu_espiao, parse_mode="HTML")

@dp.message(F.text == "Forçar Postagens 🚀", StateFilter("*"))
async def iniciar_esvaziar_clones(message: types.Message, state: FSMContext):
    """Forçar Postagens do Espião: confirma antes de soltar todos os pendentes agora."""
    if message.from_user.id != ADMIN_ID: return
    
    fila_data = ler_fila_clonagem()
    fila = fila_data.get("fila", [])
    
    # Só os pendentes: os já publicados ficam na fila até a faxina.
    qtd_pendentes = len([i for i in fila if i.get("processado") not in [True, 1, "true", "True"]])
    
    if qtd_pendentes == 0:
        await message.answer("A fila de clonagem já está vazia no momento.", reply_markup=teclado_menu_espiao)
        return
        
    teclado_confirmacao = teclado_aprovar_cancelar
    
    await message.answer(f"🚀 Tem certeza que deseja forçar o processamento de <b>{qtd_pendentes} vídeos</b> da fila do Espião imediatamente?", reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(EspiaoFluxo.aguardando_confirmacao_forcar_clones)

@dp.message(EspiaoFluxo.aguardando_confirmacao_forcar_clones)
async def processar_esvaziar_clones(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Operação cancelada.", reply_markup=teclado_menu_espiao)
        await menu_espiao_principal(message, state)
        return

    logger.info("🚀 Iniciando processo de forçar clones para o Espião...")
    
    await message.answer("✅ <b>Clonagens Forçadas!</b>\nOs vídeos pendentes na fila do Espião serão analisados pela IA e postados em instantes. Você receberá um aviso quando o processo terminar.", parse_mode="HTML", reply_markup=teclado_menu_espiao)
    await state.clear()
    
    # Em segundo plano: a rajada leva minutos e o painel não pode travar.
    criar_task(esvaziar_fila_espiao_background(message.chat.id))

async def esvaziar_fila_espiao_background(chat_id):
    """
    Publica a fila do Espião inteira agora, ignorando a janela e o atraso: chama o
    motor (um clone por chamada) até não sobrar pendente e avisa no fim.
    """
    logger.info("🚀 [Espião] Iniciando rajada forçada em background...")
    while True:
        try:
            dados = ler_fila_clonagem()
            
            pendentes = [i for i in dados.get("fila", []) if i.get("processado") not in [True, 1, "true", "True"]]
            
            if not pendentes:
                logger.info("✅ [Espião] Fila de clonagem esvaziada com sucesso!")
                await bot.send_message(chat_id, "✅ <b>Concluído!</b>\nTodos os vídeos retidos na fila do Espião foram analisados pela IA e publicados com sucesso no seu canal.", parse_mode="HTML")
                break
            
            agora = datetime.now(fuso_horario)
            ontem_str = (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
            
            for item in dados.get("fila", []):
                # Captura passa a ser "ontem": nenhum pendente fica preso no atraso (D+X).
                if item.get("processado") not in [True, 1, "true", "True"]:
                    item["data_captura"] = ontem_str
                    
            salvar_fila_clonagem(dados)
            
            # forcar=True ignora a janela e o espaçamento: solta tudo a partir de agora.
            await processar_fila_espiao(forcar=True)
            await asyncio.sleep(5) 
            
        except Exception as e:
            logger.error(f"❌ Erro durante esvaziamento forçado: {e}")
            await bot.send_message(chat_id, "⚠️ Ocorreu um erro durante o processamento em background. A rajada pode ter sido interrompida.")
            break

@dp.message(F.text == "Grupos Vigiados 📡")
async def menu_grupos_vigiados(message: types.Message, state: FSMContext):
    """
    Grupos Vigiados: destino e canais na escuta com o status de acesso (lista longa é resumida).
    """
    if message.from_user.id != ADMIN_ID: return
    logger.info("📡 Acessando a lista de grupos vigiados do Espião...")
    
    dados = ler_alvos_espiao()
        
    alvos = dados.get("alvos", [])
    destino = dados.get("canal_destino", "Não definido")
    status_alvos = dados.get("status_alvos", {})
    status_destino = dados.get("status_destino", {})
    
    texto = "📡 <b>Gestão de Grupos Vigiados</b>\n\n"
    
    if destino != "Não definido":
        nome_dest = status_destino.get("nome", str(destino))
        icone_dest = "❌" if status_destino.get("status") == "erro" else "✅" if status_destino.get("status") == "ok" else "⏳"
        display_destino = f"{icone_dest} {nome_clicavel(nome_dest, destino)} (<code>{destino}</code>)" if nome_dest != str(destino) else f"{icone_dest} <code>{destino}</code>"
    else:
        display_destino = "<i>Não definido</i>"
        
    texto += f"🎯 <b>Canal de Destino:</b> {display_destino}\n\n"
    texto += canais_abertos.linha_do_painel() + pack_de_videos.linha_do_painel()
    texto += "📥 <b>Na Escuta:</b>\n"
    
    mensagens_para_enviar = []
    
    if alvos:
        cache_nomes_vigiados = ler_cache_nomes_grupos()
        linhas_geradas = []
        
        # 1. Monta todas as linhas antes, para saber quais têm erro
        for i, alvo in enumerate(alvos, 1):
            info = status_alvos.get(alvo, {})
            status_ico = "⏳"
            nome_cache = formatar_nome_alvo(alvo, cache_nomes_vigiados)
            detalhe = f"{nome_clicavel(nome_cache, alvo)} <code>({alvo})</code>" if nome_cache else alvo
            
            if info.get("status") == "ok":
                status_ico = "✅"
                # info['nome'] traz só o nome do grupo: recompõe com o tópico.
                nome_ok = formatar_nome_alvo(alvo, cache_nomes_vigiados, info.get("nome"))
                detalhe = f"{nome_clicavel(nome_ok, alvo)} <code>({alvo})</code>"
            elif info.get("status") == "erro":
                status_ico = "❌"
                detalhe = f"<code>{alvo}</code> - <i>Acesso negado/Link inválido</i>"
                
            linhas_geradas.append({
                "texto": f"<code>{i:02d}.</code> {status_ico} {detalhe}\n",
                "tem_erro": status_ico == "❌"
            })

        # 2. Lista grande é resumida
        total = len(linhas_geradas)
        if total <= 15:
            for linha in linhas_geradas:
                texto += linha["texto"]
        else:
            # 5 primeiros, 5 últimos e todos os com erro; os ok do meio viram uma linha de contagem
            for i in range(5):
                texto += linhas_geradas[i]["texto"]

            ocultos_ok = 0
            for i in range(5, total - 5):
                if linhas_geradas[i]["tem_erro"]:
                    if ocultos_ok > 0:
                        texto += f"   <i>... e mais {ocultos_ok} canais operando normalmente ...</i>\n"
                        ocultos_ok = 0
                    texto += linhas_geradas[i]["texto"]
                else:
                    ocultos_ok += 1

            if ocultos_ok > 0:
                texto += f"   <i>... e mais {ocultos_ok} canais operando normalmente ...</i>\n"

            for i in range(total - 5, total):
                texto += linhas_geradas[i]["texto"]
    else:
        texto += "<i>Nenhum grupo sendo monitorado no momento.</i>\n\n"
        
    # Limite de 4096 caracteres do Telegram: corta em várias mensagens
    while len(texto) > 3800:
        corte = texto.rfind('\n', 0, 3800)
        mensagens_para_enviar.append(texto[:corte])
        texto = texto[corte:]
        
    mensagens_para_enviar.append(texto)
    
    for i, msg in enumerate(mensagens_para_enviar):
        if i == len(mensagens_para_enviar) - 1:
            await message.answer(msg, reply_markup=teclado_opcoes_espiao, parse_mode="HTML")
        else:
            await message.answer(msg, parse_mode="HTML")
            
    await state.set_state(EspiaoFluxo.menu_principal)


@dp.message(EspiaoFluxo.aguardando_acao_analise, F.text == "Listar Todos 📜")
async def listar_todos_espiao(message: types.Message, state: FSMContext):
    """Lista completa dos canais vigiados, sem resumir."""
    if message.from_user.id != ADMIN_ID: return
    
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    
    if not alvos:
        await message.answer("Não há grupos sendo monitorados no momento.")
        return
        
    cache_nomes = ler_cache_nomes_grupos()
    status_alvos = dados.get("status_alvos", {})
    
    texto = "📜 <b>Lista Completa de Grupos Vigiados (Espião)</b>\n\n"
    mensagens = []
    
    for i, alvo in enumerate(alvos, 1):
        info = status_alvos.get(str(alvo), {})
        
        status_ico = "❌" if info.get("status") == "erro" else "✅"
        
        nome = formatar_nome_alvo(alvo, cache_nomes, info.get("nome"))
        linha = f"<b>{i}.</b> {status_ico} {nome_clicavel(nome, alvo)} (<code>{alvo}</code>)\n"
        
        # Limite de 4096 caracteres do Telegram: corta em várias mensagens
        if len(texto) + len(linha) > 3800:
            mensagens.append(texto)
            texto = ""
        texto += linha
        
    mensagens.append(texto)
    
    for msg in mensagens:
        await message.answer(msg, parse_mode="HTML")

@dp.message(EspiaoFluxo.aguardando_acao_analise, F.text == "⚠️ Duplicados")
async def verificar_duplicados_espiao(message: types.Message, state: FSMContext):
    """
    Aponta pares que parecem o mesmo canal: mesmo ID (com ou sem -100) e tópico, ou mesmo
    nome entre um @link e um ID.
    """
    if message.from_user.id != ADMIN_ID: return
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    if len(alvos) < 2:
        await message.answer("Não há grupos suficientes para procurar duplicados.")
        return
        
    msg_status = await message.answer("⏳ Analisando a lista em busca de duplicados...")
    cache_nomes = ler_cache_nomes_grupos()
    status_alvos = dados.get("status_alvos", {})
    
    lista_analise = []
    for index, alvo in enumerate(alvos, 1):
        alvo_str = str(alvo)
        info = status_alvos.get(alvo_str, {})
        nome = formatar_nome_alvo(alvo_str, cache_nomes, info.get("nome"))
        status_ico = "❌" if info.get("status") == "erro" else "✅"
        is_num = alvo_str.lstrip("-").replace(":", "").isdigit()
        base_id = alvo_str.split(":")[0].replace("-100", "").replace("-", "") if is_num else alvo_str.split(":")[0]
        topic = alvo_str.split(":")[1] if ":" in alvo_str else "0"
        
        lista_analise.append({
            "index": index, "original": alvo_str, "nome": nome,
            "is_num": is_num, "base_id": base_id, "topic": topic, "status_ico": status_ico
        })

    duplicados = []
    pares_verificados = set()

    for i in range(len(lista_analise)):
        for j in range(i + 1, len(lista_analise)):
            A = lista_analise[i]
            B = lista_analise[j]
            par_key = tuple(sorted([A["original"], B["original"]]))
            if par_key in pares_verificados: continue
            pares_verificados.add(par_key)
            
            if A["base_id"] == B["base_id"] and A["topic"] == B["topic"]:
                duplicados.append((A, B, "Mesmo ID Base"))
            elif A["nome"] == B["nome"] and (A["is_num"] != B["is_num"]):
                duplicados.append((A, B, "Mesmo nome (@Link vs ID)"))

    await msg_status.delete()

    if not duplicados:
        await message.answer("✅ <b>Tudo limpo!</b>\nO sistema não detectou nenhum canal duplicado na sua lista.", parse_mode="HTML")
        return
        
    texto = "⚠️ <b>Aviso: Possíveis Duplicados Detectados</b>\n\n"
    for A, B, motivo in duplicados:
        texto += f"🔹 <b>{nome_clicavel(A['nome'], A['original'])}</b>\n"
        texto += f"   ├ <b>{A['index']}.</b> {A['status_ico']} <code>{A['original']}</code>\n"
        texto += f"   └ <b>{B['index']}.</b> {B['status_ico']} <code>{B['original']}</code>\n"
        texto += f"   <i>(Motivo: {motivo})</i>\n\n"
        
    teclado_remover_dup = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="🤖 Auto-Remover Duplicados", callback_data="remover_duplicados_espiao")]]
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_remover_dup)

@dp.callback_query(F.data == "remover_duplicados_espiao")
async def remover_duplicados_espiao_callback(callback: types.CallbackQuery, state: FSMContext):
    """
    Remove um de cada par duplicado: fica o que está com acesso ok; empatando, o ID
    numérico; senão, o primeiro da lista.
    """
    if callback.from_user.id != ADMIN_ID: return
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    status_alvos = dados.get("status_alvos", {})
    cache_nomes = ler_cache_nomes_grupos()
    
    lista_analise = []
    for index, alvo in enumerate(alvos, 1):
        alvo_str = str(alvo)
        info = status_alvos.get(alvo_str, {})
        nome = formatar_nome_alvo(alvo_str, cache_nomes, info.get("nome"))
        is_num = alvo_str.lstrip("-").replace(":", "").isdigit()
        base_id = alvo_str.split(":")[0].replace("-100", "").replace("-", "") if is_num else alvo_str.split(":")[0]
        topic = alvo_str.split(":")[1] if ":" in alvo_str else "0"
        
        lista_analise.append({
            "original": alvo_str, "nome": nome, "is_num": is_num,
            "status": info.get("status", "ok"), "base_id": base_id, "topic": topic
        })

    alvos_para_remover = set()
    pares_verificados = set()

    for i in range(len(lista_analise)):
        for j in range(i + 1, len(lista_analise)):
            A = lista_analise[i]
            B = lista_analise[j]
            if A["original"] in alvos_para_remover or B["original"] in alvos_para_remover: continue
                
            par_key = tuple(sorted([A["original"], B["original"]]))
            if par_key in pares_verificados: continue
            pares_verificados.add(par_key)
            
            is_dup = False
            if A["base_id"] == B["base_id"] and A["topic"] == B["topic"]: is_dup = True
            elif A["nome"] == B["nome"] and (A["is_num"] != B["is_num"]): is_dup = True

            if is_dup:
                if A["status"] == "ok" and B["status"] == "erro": alvos_para_remover.add(B["original"])
                elif B["status"] == "ok" and A["status"] == "erro": alvos_para_remover.add(A["original"])
                elif A["is_num"] and not B["is_num"]: alvos_para_remover.add(B["original"])
                elif B["is_num"] and not A["is_num"]: alvos_para_remover.add(A["original"])
                else: alvos_para_remover.add(B["original"]) 
                    
    if alvos_para_remover:
        alvos_limpos = [a for a in alvos if str(a) not in alvos_para_remover]
        dados["alvos"] = alvos_limpos
        salvar_alvos_espiao(dados)
        texto_removidos = "✅ <b>Duplicados Removidos Automaticamente!</b>\nOs seguintes canais foram descartados:\n"
        for r in alvos_para_remover: texto_removidos += f"🗑️ <code>{r}</code>\n"
        await callback.message.edit_text(texto_removidos, parse_mode="HTML")
    else:
        await callback.message.edit_text("Nenhum duplicado válido para remoção automática encontrado.")
    await callback.answer()

@dp.message(EspiaoFluxo.menu_principal, F.text == "Adicionar Grupo ➕")
async def pedir_alvo_espiao(message: types.Message, state: FSMContext):
    teclado_dinamico = montar_teclado([
        [KeyboardButton(text="Importar Banco Global 🌍")], 
        [KeyboardButton(text="Lista Negra (Blacklist) ⛔")],
        [KeyboardButton(text="Cancelar ❌")]
    ])
    await message.answer(
        "Envie os @usernames, links ou IDs dos grupos que deseja monitorar como ORIGEM.\n\n"
        "OBS: Você pode enviar vários separando por vírgula (Ex: @grupo1, -100123, https://t.me/grupo2, https://web.telegram.org/a/#-1002856422690):\n\n"
        "<blockquote>💡 <b>Dica:</b> Você pode colar uma lista ou clicar no botão abaixo para puxar o <b>Banco Global</b> (o robô ignorará os grupos duplicados e os da Lista Negra automaticamente).</blockquote>", 
        reply_markup=teclado_dinamico, 
        parse_mode="HTML"
    )
    await state.set_state(EspiaoFluxo.aguardando_novo_alvo)

@dp.message(EspiaoFluxo.aguardando_novo_alvo)
async def processar_novo_alvo_espiao(message: types.Message, state: FSMContext):
    """
    Valida e filtra os canais enviados (ou o Banco Global): barra Lista Negra, o próprio
    destino (loop) e os já vigiados, e pede confirmação.
    """
    texto = message.text
    
    # Lista Negra: mostra os bloqueados com nome e os botões de incluir/remover
    if texto == "Lista Negra (Blacklist) ⛔":
        dados = ler_alvos_espiao()
        blacklist = dados.get("blacklist", [])
        cache_nomes = ler_cache_nomes_grupos()
        texto_bl = "⛔ <b>Lista Negra do Espião</b>\nOs canais abaixo <b>NUNCA</b> serão importados ou monitorados:\n\n"
        
        if blacklist:
            for i, b in enumerate(blacklist, 1): 
                nome = formatar_nome_alvo(b, cache_nomes)
                texto_bl += f"{i}. {nome_clicavel(nome, b)} (<code>{b}</code>)\n"
        else: 
            texto_bl += "<i>A lista negra está vazia.</i>\n"
        
        tcl = teclado_lista_negra
        await message.answer(texto_bl, reply_markup=tcl, parse_mode="HTML")
        await state.set_state(EspiaoFluxo.aguardando_acao_blacklist)
        return
        
    dados_existentes = ler_alvos_espiao()
    alvos_existentes = dados_existentes.get("alvos", [])
    canal_destino = str(dados_existentes.get("canal_destino", ""))
    blacklist = [str(b) for b in dados_existentes.get("blacklist", [])]
    
    is_importacao_global = texto == "Importar Banco Global 🌍"
    
    if is_importacao_global:
        msg_status = await message.answer("⏳ <b>Importando Banco Global e cruzando com a Lista Negra...</b>", parse_mode="HTML", reply_markup=teclado_cancelar)
        from utils import obter_banco_global_origens
        entradas_brutas = obter_banco_global_origens()
        if not entradas_brutas:
            await msg_status.delete()
            await message.answer("⚠️ O Banco Global está vazio no momento.", parse_mode="HTML")
            return
    else:
        import re
        padroes = re.findall(r'(-100\d+(?::\d+)?|@\w+|https?://t\.me/[^\s\)]+)', texto)
        if padroes: entradas_brutas = list(dict.fromkeys(padroes))
        else: entradas_brutas = texto.replace('\n', ',').split(',')
        msg_status = await message.answer("⏳ <b>Validando grupos...</b>", parse_mode="HTML", reply_markup=teclado_cancelar)

    alvos_novos_para_adicionar = []
    alvos_ja_monitorados = []
    alvos_rejeitados = []
    alvos_em_loop = [] 

    for entrada in entradas_brutas:
        entrada_limpa = entrada.strip()
        if not entrada_limpa: continue

        # Do Banco Global os IDs já estão validados: não consulta o Telegram um a um
        if is_importacao_global:
            sucesso = True
            id_final = entrada_limpa
            nome = entrada_limpa
        else:
            sucesso, id_final, nome = await validar_e_formatar_alvo(bot, entrada_limpa)

        if sucesso:
            id_base = id_final.replace("-100", "")
            if id_final in blacklist or id_base in [b.replace("-100", "") for b in blacklist]:
                alvos_rejeitados.append(f"{entrada_limpa} (Blacklist ⛔)")
            elif canal_destino and id_base == canal_destino.replace("-100", ""):
                alvos_em_loop.append(entrada_limpa)
            elif id_final in alvos_existentes:
                alvos_ja_monitorados.append(entrada_limpa)
            elif id_final not in [a["id"] for a in alvos_novos_para_adicionar]:
                alvos_novos_para_adicionar.append({"id": id_final, "nome": nome})
                if not is_importacao_global:
                    salvar_nome_grupo(id_final, nome)
            else:
                alvos_ja_monitorados.append(entrada_limpa) 
        else:
            alvos_rejeitados.append(entrada_limpa)

    await msg_status.delete()

    texto_resposta = ""

    if alvos_novos_para_adicionar:
        texto_resposta += f"✅ <b>{len(alvos_novos_para_adicionar)} NOVO(S) alvo(s) válido(s):</b>\n"
        for av in alvos_novos_para_adicionar[:15]:
            texto_resposta += f"🔹 {nome_clicavel(av['nome'], av['id'])} (<code>{av['id']}</code>)\n"
        if len(alvos_novos_para_adicionar) > 15:
            texto_resposta += f"<i>... e mais {len(alvos_novos_para_adicionar) - 15} alvos.</i>\n"
        texto_resposta += "\n"

    if alvos_em_loop:
        texto_resposta += f"🛑 <b>{len(alvos_em_loop)} bloqueado(s) por Anti-Loop:</b>\n"
        for loop in alvos_em_loop[:10]:
            texto_resposta += f"🔻 <code>{loop}</code>\n"
        if len(alvos_em_loop) > 10:
            texto_resposta += f"<i>... e mais {len(alvos_em_loop) - 10} alvos.</i>\n"
        texto_resposta += "\n"

    if alvos_ja_monitorados:
        texto_resposta += f"ℹ️ <b>{len(alvos_ja_monitorados)} ignorado(s) por já estar no radar:</b>\n"
        for dup in alvos_ja_monitorados[:10]:
            texto_resposta += f"🔸 <code>{dup}</code>\n"
        if len(alvos_ja_monitorados) > 10:
            texto_resposta += f"<i>... e mais {len(alvos_ja_monitorados) - 10} alvos.</i>\n"
        texto_resposta += "\n"

    if alvos_rejeitados:
        texto_resposta += f"❌ <b>{len(alvos_rejeitados)} falharam (Formato inválido/Blacklist):</b>\n"
        for rej in alvos_rejeitados[:10]:
            texto_resposta += f"🔻 <code>{rej}</code>\n"
        if len(alvos_rejeitados) > 10:
            texto_resposta += f"<i>... e mais {len(alvos_rejeitados) - 10} alvos.</i>\n"
        texto_resposta += "\n"

    if not alvos_novos_para_adicionar:
        texto_resposta += "⚠️ <b>Nenhum alvo novo foi aprovado.</b>"
        await message.answer(texto_resposta, parse_mode="HTML")
        await state.clear()
        await menu_grupos_vigiados(message, state)
        return

    await state.update_data(novos_alvos_espiao=alvos_novos_para_adicionar)
    texto_resposta += "Confirma a adição dos novos alvos?"
    
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(texto_resposta, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(EspiaoFluxo.aguardando_confirmacao_alvo)

@dp.message(EspiaoFluxo.aguardando_confirmacao_alvo)
async def confirmar_adicao_alvo_espiao(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ✅ ou Cancelar ❌.", reply_markup=teclado_cancelar)
        return
        
    data = await state.get_data()
    alvos_novos = data.get("novos_alvos_espiao", [])
    
    dados = ler_alvos_espiao()
    alvos_existentes = dados.get("alvos", [])
    
    adicionados = 0
    for av in alvos_novos:
        if av['id'] not in alvos_existentes:
            alvos_existentes.append(av['id'])
            adicionados += 1
            
    if adicionados > 0:
        dados["alvos"] = alvos_existentes
        salvar_alvos_espiao(dados)
        logger.info(f"✅ {adicionados} novos alvos do espião adicionados ao radar.")
        await message.answer(f"✅ <b>{adicionados} alvo(s) adicionado(s) ao radar com sucesso!</b>\nO Userbot verificará o acesso neste(s) canal(is) no próximo ciclo.", parse_mode="HTML")
    else:
        await message.answer("⚠️ Todos os alvos enviados já estavam sendo monitorados pelo Espião.")
        
    await state.clear()
    await menu_grupos_vigiados(message, state)

@dp.message(EspiaoFluxo.aguardando_acao_blacklist)
async def acao_blacklist_espiao(message: types.Message, state: FSMContext):
    if message.text == "➕ Add à Blacklist":
        texto_bl = (
            "Envie os @usernames, links ou IDs dos canais que deseja <b>BLOQUEAR</b> no Espião.\n\n"
            "OBS: Você pode enviar vários separando por vírgula (Ex: @grupo1, -100123, https://t.me/grupo2, https://web.telegram.org/a/#-1002856422690):\n\n"
            "<blockquote>💡 <b>Dica:</b> Você pode colar uma lista inteira. O robô irá ignorar formatos inválidos e bloquear os corretos automaticamente.</blockquote>"
        )
        await message.answer(texto_bl, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(EspiaoFluxo.aguardando_blacklist_add)
    elif message.text == "🗑️ Remover da Blacklist":
        await message.answer("Envie os IDs que deseja liberar (separados por vírgula):", reply_markup=teclado_cancelar)
        await state.set_state(EspiaoFluxo.aguardando_blacklist_remove)

@dp.message(EspiaoFluxo.aguardando_blacklist_add)
async def processar_add_blacklist_espiao(message: types.Message, state: FSMContext):
    """Inclui na Lista Negra. Canal que já está na escuta pede confirmação, porque sai dela."""
    if message.text == "Cancelar ❌":
        await pedir_alvo_espiao(message, state)
        return

    import re
    texto = message.text
    padroes = re.findall(r'(-100\d+(?::\d+)?|@\w+|https?://t\.me/[^\s\)]+|https?://web\.telegram\.org/[^\s\)]+)', texto)
    if padroes: entradas_brutas = list(dict.fromkeys(padroes))
    else: entradas_brutas = texto.replace('\n', ',').split(',')

    msg_status = await message.answer("⏳ A processar e validar IDs para a Lista Negra...", reply_markup=teclado_cancelar)

    dados = ler_alvos_espiao()
    alvos_atuais = dados.get("alvos", [])
    blacklist = dados.get("blacklist", [])

    novos_blacklist = []
    conflitos = []

    for entrada in entradas_brutas:
        entrada_limpa = entrada.strip()
        if not entrada_limpa: continue

        sucesso, id_final, nome = await validar_e_formatar_alvo(bot, entrada_limpa)
        alvo_para_bl = id_final if sucesso else entrada_limpa

        if sucesso:
            salvar_nome_grupo(id_final, nome)

        if alvo_para_bl not in novos_blacklist and alvo_para_bl not in blacklist:
            novos_blacklist.append(alvo_para_bl)

        for alvo_monitorado in alvos_atuais:
            if alvo_para_bl == str(alvo_monitorado) and alvo_monitorado not in conflitos:
                conflitos.append(alvo_monitorado)

    await msg_status.delete()

    if not novos_blacklist:
        await message.answer("Nenhum canal novo válido detetado ou todos já estavam na Lista Negra.")
        await pedir_alvo_espiao(message, state)
        return

    if conflitos:
        await state.update_data(novos_blacklist=novos_blacklist, alvos_para_remover=conflitos)
        cache_nomes = ler_cache_nomes_grupos()
        texto_aviso = (
            "⚠️ <b>Atenção: Conflito Detetado!</b>\n\n"
            "Você está a tentar adicionar canais à Lista Negra que <b>já estão a ser monitorizados</b> pelo Espião.\n\n"
            "Canais que serão <b>AUTOMATICAMENTE REMOVIDOS</b> da escuta:\n"
        )
        for c in conflitos:
            nome_conflito = formatar_nome_alvo(c, cache_nomes)
            texto_aviso += f"🗑️ {nome_clicavel(nome_conflito, c)} (<code>{c}</code>)\n"

        texto_aviso += "\nDeseja aprovar a adição à Lista Negra e a exclusão destes canais da escuta simultaneamente?"

        teclado_conf = teclado_aprovar_cancelar
        await message.answer(texto_aviso, reply_markup=teclado_conf, parse_mode="HTML")
        await state.set_state(EspiaoFluxo.aguardando_confirmacao_blacklist_conflito)
    else:
        for n in novos_blacklist:
            blacklist.append(n)
        dados["blacklist"] = blacklist
        salvar_alvos_espiao(dados)
        
        cache_nomes = ler_cache_nomes_grupos()
        txt_lista = "⛔ <b>Lista Negra do Espião</b>\n"
        for i, b in enumerate(blacklist, 1):
            nome = formatar_nome_alvo(b, cache_nomes)
            txt_lista += f"{i}. {nome_clicavel(nome, b)} (<code>{b}</code>)\n"
            
        texto_final = f"✅ <b>{len(novos_blacklist)} canal(is) bloqueado(s) com sucesso!</b>\n\n{txt_lista}"

        tcl_bl = teclado_lista_negra
        await message.answer(texto_final, parse_mode="HTML", reply_markup=tcl_bl)
        await state.set_state(EspiaoFluxo.aguardando_acao_blacklist)

@dp.message(EspiaoFluxo.aguardando_confirmacao_blacklist_conflito)
async def confirmar_blacklist_conflito_espiao(message: types.Message, state: FSMContext):
    """Inclui na Lista Negra e tira da escuta os canais em conflito."""
    if message.text != "Aprovar ✅":
        await message.answer("Operação cancelada.", reply_markup=teclado_cancelar)
        await pedir_alvo_espiao(message, state)
        return

    data = await state.get_data()
    novos_blacklist = data.get("novos_blacklist", [])
    alvos_para_remover = data.get("alvos_para_remover", [])

    dados = ler_alvos_espiao()
    alvos_atuais = dados.get("alvos", [])
    blacklist = dados.get("blacklist", [])

    alvos_atualizados = [a for a in alvos_atuais if a not in alvos_para_remover]
    dados["alvos"] = alvos_atualizados

    for n in novos_blacklist:
        if n not in blacklist:
            blacklist.append(n)
    dados["blacklist"] = blacklist

    salvar_alvos_espiao(dados)

    cache_nomes = ler_cache_nomes_grupos()
    txt_lista = "\n⛔ <b>Lista Negra Atualizada:</b>\n"
    for i, b in enumerate(blacklist, 1):
        nome = formatar_nome_alvo(b, cache_nomes)
        txt_lista += f"{i}. {nome_clicavel(nome, b)} (<code>{b}</code>)\n"

    texto_final = f"✅ <b>Sucesso!</b>\n⛔ {len(novos_blacklist)} adicionado(s).\n🗑️ {len(alvos_para_remover)} removido(s) da escuta.\n{txt_lista}"

    tcl_bl = teclado_lista_negra
    await message.answer(texto_final, parse_mode="HTML", reply_markup=tcl_bl)
    await state.set_state(EspiaoFluxo.aguardando_acao_blacklist)

@dp.message(EspiaoFluxo.aguardando_blacklist_remove)
async def processar_rem_blacklist_espiao(message: types.Message, state: FSMContext):
    """Tira da Lista Negra os IDs enviados (texto exato)."""
    if message.text == "Cancelar ❌":
        await pedir_alvo_espiao(message, state)
        return

    remover = [s.strip() for s in message.text.split(",")]
    dados = ler_alvos_espiao()
    blacklist = dados.get("blacklist", [])
    nova_blacklist = [b for b in blacklist if b not in remover]
    dados["blacklist"] = nova_blacklist
    salvar_alvos_espiao(dados)
    
    cache_nomes = ler_cache_nomes_grupos()
    txt_lista = "⛔ <b>Lista Negra do Espião</b>\n"
    if nova_blacklist:
        for i, b in enumerate(nova_blacklist, 1):
            nome = formatar_nome_alvo(b, cache_nomes)
            txt_lista += f"{i}. {nome_clicavel(nome, b)} (<code>{b}</code>)\n"
    else:
        txt_lista += "<i>Nenhuma restrição cadastrada.</i>\n"

    texto_final = f"✅ <b>Blacklist atualizada com sucesso!</b>\n\n{txt_lista}"
    
    tcl_bl = teclado_lista_negra
    await message.answer(texto_final, parse_mode="HTML", reply_markup=tcl_bl)
    await state.set_state(EspiaoFluxo.aguardando_acao_blacklist)

@dp.message(EspiaoFluxo.menu_principal, F.text == "Remover Grupo 🗑️")
async def pedir_remocao_espiao(message: types.Message, state: FSMContext):
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    if not alvos:
        await message.answer("Não há concorrentes para remover.", reply_markup=teclado_opcoes_espiao)
        return
    
    texto = "Qual alvo deseja excluir? Digite o <b>NÚMERO</b> correspondente.\n<i>(Para remover vários, separe por vírgula. Ex: 1, 3, 4)</i>\n\n"
    
    mensagens_para_enviar = []
    
    for i, alvo in enumerate(alvos, 1):
        linha = f"{i}. {alvo}\n"
        if len(texto) + len(linha) > 3800:
            mensagens_para_enviar.append(texto)
            texto = ""
        texto += linha
        
    mensagens_para_enviar.append(texto)
    
    for i, msg in enumerate(mensagens_para_enviar):
        if i == len(mensagens_para_enviar) - 1:
            await message.answer(msg, reply_markup=teclado_cancelar, parse_mode="HTML")
        else:
            await message.answer(msg, parse_mode="HTML")
            
    await state.set_state(EspiaoFluxo.aguardando_remocao_alvo)

@dp.message(EspiaoFluxo.aguardando_remocao_alvo)
async def confirmar_remocao_espiao(message: types.Message, state: FSMContext):
    entradas = message.text.replace(' ', '').split(',')
    indices_para_remover = []
    
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    
    for entrada in entradas:
        if entrada.isdigit():
            idx = int(entrada) - 1
            if 0 <= idx < len(alvos) and idx not in indices_para_remover:
                indices_para_remover.append(idx)
                
    if not indices_para_remover:
        await message.answer("⚠️ Nenhum número válido detectado. Tente novamente:", reply_markup=teclado_cancelar)
        return
        
    await state.update_data(indices_remocao=indices_para_remover)
    
    texto_confirmacao = f"Tem certeza de que deseja parar de monitorar os <b>{len(indices_para_remover)} alvo(s)</b> abaixo?\n\n"
    for idx in indices_para_remover:
        texto_confirmacao += f"🗑️ <b>{alvos[idx]}</b>\n"
        
    teclado_confirmacao = teclado_aprovar_cancelar
    await message.answer(texto_confirmacao, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(EspiaoFluxo.aguardando_confirmacao_remocao)

@dp.message(EspiaoFluxo.aguardando_confirmacao_remocao)
async def processar_remocao_espiao(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return
        
    data = await state.get_data()
    indices = data.get("indices_remocao", [])
    
    dados = ler_alvos_espiao()
    alvos = dados.get("alvos", [])
    
    # De trás para frente: o pop() não desloca os índices que ainda faltam
    indices.sort(reverse=True)
    
    removidos = []
    for idx in indices:
        if 0 <= idx < len(alvos):
            removidos.append(alvos.pop(idx))
            
    if removidos:
        salvar_alvos_espiao(dados)
        logger.info(f"🗑️ {len(removidos)} alvos do espião removidos.")
        await message.answer(f"✅ <b>{len(removidos)} alvo(s) removido(s) do radar!</b>", parse_mode="HTML")
    else:
        await message.answer("⚠️ Erro de sincronização. Ação cancelada.")
        
    await menu_grupos_vigiados(message, state)

@dp.message(EspiaoFluxo.menu_principal, F.text == "Definir Destino 🎯")
async def pedir_destino_espiao(message: types.Message, state: FSMContext):
    await message.answer(
        "Envie o <b>ID Numérico, Link ou @username</b> do Canal de DESTINO (Para onde o robô vai enviar os vídeos clonados):\n"
        "<i>Exemplo: -100123456789 ou https://t.me/meucanal</i>", 
        parse_mode="HTML", 
        reply_markup=teclado_cancelar
    )
    await state.set_state(EspiaoFluxo.aguardando_canal_destino)

@dp.message(EspiaoFluxo.aguardando_canal_destino)
async def confirmar_destino_espiao(message: types.Message, state: FSMContext):
    """Valida o destino do Espião, guarda o nome no cache e pede confirmação."""
    msg_status = await message.answer("⏳ Validando o canal de destino e buscando nome...", reply_markup=teclado_cancelar)
    
    sucesso, destino_id, nome = await validar_e_formatar_alvo(bot, message.text.strip())
    
    await msg_status.delete()
    
    if not sucesso:
        await message.answer("⚠️ <b>Canal não encontrado ou formato inválido.</b>\nCertifique-se de que o ID ou link está correto. Tente novamente:", reply_markup=teclado_cancelar, parse_mode="HTML")
        return
        
    salvar_nome_grupo(destino_id, nome)
    await state.update_data(novo_destino=destino_id)
    
    teclado_confirmacao = teclado_aprovar_cancelar
    
    nome_exibicao = f"{nome_clicavel(nome, destino_id)} (<code>{destino_id}</code>)" if nome != destino_id else f"<code>{destino_id}</code>"
    
    await message.answer(f"Os vídeos clonados serão enviados automaticamente para o canal:\n\n<b>{nome_exibicao}</b>\n\nConfirma essa alteração?", reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(EspiaoFluxo.aguardando_confirmacao_destino)

@dp.message(EspiaoFluxo.aguardando_confirmacao_destino)
async def salvar_destino_espiao(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return
        
    data = await state.get_data()
    destino = data.get("novo_destino")
    
    dados = ler_alvos_espiao()
    dados["canal_destino"] = destino
    salvar_alvos_espiao(dados)
    
    logger.info(f"🎯 Canal de destino do espião atualizado para: {destino}")
    await message.answer("✅ Canal de destino configurado com sucesso!")
    
    await menu_grupos_vigiados(message, state)

@dp.message(F.text == "Editar Janela 🕒", StateFilter("*"))
async def iniciar_config_janela_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("🚀 Iniciando configuração isolada da janela de horário do Espião.")
    
    dados = ler_alvos_espiao()
    inicio = dados.get("inicio", 10)
    fim = dados.get("fim", 22)
    
    await message.answer(
        f"Defina a <b>Janela de Horário</b> útil em que o Espião pode postar os vídeos.\n\n"
        f"Envie no formato <code>Inicio-Fim</code> (Exemplo: <code>{exemplos.janela('espiao', inicio, fim, '10-22')}</code>) "
        "ou clique no botão abaixo para rodar 24h:\n"
        f"<i>Janela atual: {inicio}h às {fim}h</i>", 
        reply_markup=teclado_janela_dia_todo,
        parse_mode="HTML"
    )
    await state.set_state(ConfigRotinaEspiao.aguardando_janela)

@dp.message(ConfigRotinaEspiao.aguardando_janela)
async def receber_janela_espiao(message: types.Message, state: FSMContext):
    import re
    texto = message.text.strip()
    
    if texto == "Dia Todo (24h) 🕛" or texto.lower() == "dia todo":
        inicio, fim = 0, 24
    else:
        match = re.match(r"^(\d{1,2})-(\d{1,2})$", texto)
        if not match:
            dados = ler_alvos_espiao()
            exemplo = exemplos.janela("espiao", dados.get("inicio", 10), dados.get("fim", 22), "10-22")
            await message.answer(f"Formato inválido! Use o formato exato como no exemplo: {exemplo}.", reply_markup=teclado_janela_dia_todo)
            return
        inicio, fim = map(int, match.groups())
        if inicio >= fim or inicio < 0 or fim > 24:
            await message.answer("Valores inválidos! A hora de início deve ser menor que a do fim.", reply_markup=teclado_janela_dia_todo)
            return

    await state.update_data(inicio=inicio, fim=fim)
    texto_exibicao = "24 horas por dia" if inicio == 0 and fim == 24 else f"estritamente entre {inicio}h e {fim}h"
    
    teclado_conf = teclado_aprovar_cancelar
    await message.answer(f"Deseja confirmar a nova janela para postar <b>{texto_exibicao}</b>?", parse_mode="HTML", reply_markup=teclado_conf)
    await state.set_state(ConfigRotinaEspiao.aguardando_confirmacao_janela)

@dp.message(ConfigRotinaEspiao.aguardando_confirmacao_janela)
async def confirmar_janela_espiao(message: types.Message, state: FSMContext):
    if message.text != "Aprovar ✅":
        await message.answer("Operação cancelada.")
        await menu_grupos_vigiados(message, state)
        return
        
    data = await state.get_data()
    inicio = data.get("inicio")
    fim = data.get("fim")
    
    dados = ler_alvos_espiao()
    dados["inicio"] = inicio
    dados["fim"] = fim
    salvar_alvos_espiao(dados)
    exemplos.lembrar_janela("espiao", inicio, fim)
    
    texto_exibicao = "24 horas por dia" if inicio == 0 and fim == 24 else f"estritamente entre as {inicio}h e as {fim}h"
    await message.answer(f"✅ <b>Janela do Espião Salva!</b>\nO robô postará {texto_exibicao}.", parse_mode="HTML")
    await state.clear()
    await menu_grupos_vigiados(message, state)

@dp.message(F.text == "Editar Atraso ⏳", StateFilter("*"))
async def iniciar_config_atraso_espiao(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    
    teclado_dias = montar_teclado([
        [KeyboardButton(text="Mesmo Dia (D+0) 🟢")],
        [KeyboardButton(text="Dia Seguinte (D+1) 🟡")],
        [KeyboardButton(text="Dois Dias (D+2) 🔵")],
        [KeyboardButton(text="Cancelar ❌")]
    ])
    await message.answer("Escolha a defasagem temporal (Atraso) das postagens extraídas do Espião:", reply_markup=teclado_dias)
    await state.set_state(ConfigRotinaEspiao.aguardando_intervalo_espiao)

@dp.message(ConfigRotinaEspiao.aguardando_intervalo_espiao)
async def receber_intervalo_espiao(message: types.Message, state: FSMContext):
    mapa_dias = {"Mesmo Dia (D+0) 🟢": 0, "Dia Seguinte (D+1) 🟡": 1, "Dois Dias (D+2) 🔵": 2}
    if message.text not in mapa_dias:
        await message.answer("Por favor, use os botões na tela para escolher o intervalo.", reply_markup=teclado_cancelar)
        return
        
    intervalo = mapa_dias[message.text]
    await state.update_data(intervalo_dias_espiao=intervalo)
    
    if intervalo == 0:
        await state.update_data(modo="ordem")
        teclado_conf = teclado_aprovar_cancelar
        await message.answer("Deseja confirmar o atraso de D+0 (Mesmo Dia) com modo de Ordem de Chegada?", reply_markup=teclado_conf)
        await state.set_state(ConfigRotinaEspiao.aguardando_confirmacao_tempo)
        return
        
    teclado_modo = montar_teclado([[KeyboardButton(text="Aleatório 🔀"), KeyboardButton(text="Ordem de Chegada ⬇️")], [KeyboardButton(text="Cancelar ❌")]])
    await message.answer("Como deseja distribuir os clones retidos dentro da janela estipulada?", reply_markup=teclado_modo)
    await state.set_state(ConfigRotinaEspiao.aguardando_modo)

@dp.message(ConfigRotinaEspiao.aguardando_modo)
async def salvar_config_tempo_espiao(message: types.Message, state: FSMContext):
    if message.text not in ["Aleatório 🔀", "Ordem de Chegada ⬇️"]:
        await message.answer("Por favor, use os botões de seleção para definir o modo.", reply_markup=teclado_cancelar)
        return
        
    modo = "aleatorio" if message.text == "Aleatório 🔀" else "ordem"
    await state.update_data(modo=modo)
    
    data = await state.get_data()
    intervalo = data.get("intervalo_dias_espiao", 1)
    
    teclado_conf = teclado_aprovar_cancelar
    await message.answer(f"Deseja confirmar o atraso de D+{intervalo} com distribuição {message.text}?", reply_markup=teclado_conf)
    await state.set_state(ConfigRotinaEspiao.aguardando_confirmacao_tempo)

@dp.message(ConfigRotinaEspiao.aguardando_confirmacao_tempo)
async def confirmar_tempo_espiao(message: types.Message, state: FSMContext):
    """
    Grava atraso e modo. Mudou o atraso: zera os horários dos pendentes para o motor redistribuir.
    """
    if message.text != "Aprovar ✅":
        await message.answer("Operação cancelada.")
        await menu_grupos_vigiados(message, state)
        return
        
    data = await state.get_data()
    intervalo = data.get("intervalo_dias_espiao", 1)
    modo = data.get("modo", "aleatorio")
    
    dados = ler_alvos_espiao()
    intervalo_antigo = dados.get("intervalo_dias", 1)
    
    dados["intervalo_dias"] = intervalo
    dados["modo"] = modo
    salvar_alvos_espiao(dados)
    
    modo_texto = "Ordem de Chegada ⬇️" if modo == "ordem" else "Aleatório 🔀"
    await message.answer(f"✅ <b>Atraso do Espião Salvo!</b>\nAtraso: D+{intervalo}\nDistribuição: {modo_texto}", parse_mode="HTML")
    await state.clear()
    
    if intervalo_antigo != intervalo:
        fila_data = ler_fila_clonagem()
        houve_reset = False
        for item in fila_data.get("fila", []):
            if item.get("processado") not in [True, 1, "true", "True"]:
                item["horario_disparo"] = "" 
                houve_reset = True
        if houve_reset:
            salvar_fila_clonagem(fila_data)
        await message.answer("⚠️ <b>Gatilho de Recálculo Acionado!</b>\nComo você alterou a defasagem, todos os horários pendentes foram resetados.", parse_mode="HTML")
        
    await menu_grupos_vigiados(message, state)

@dp.message(F.text == "Rotinas do Espião ⏰", StateFilter("*"))
async def gerenciar_rotina_espiao(message: types.Message, state: FSMContext):
    """Rotinas do Canal Viral: janela e disparos por dia de cada uma, e a pausa delas."""
    if message.from_user.id != ADMIN_ID: return
    dados = ler_config_rotina()
    
    config_convite = dados.get("link_grupo_viral", {"inicio": 9, "fim": 21, "frequencia": 2})
    config_promo = dados.get("promo_principal", {"inicio": 10, "fim": 20, "frequencia": 1})
    
    logger.info("⚙️ Acessando painel de Rotinas do Espião...")
    config_pub_viral = dados.get("promo_publico_viral", {"inicio": 10, "fim": 20, "frequencia": 1})
    config_ach_viral = dados.get("promo_achadinhos_viral", {"inicio": 10, "fim": 20, "frequencia": 1})
    config_isca_viral = dados.get("isca_cupons_viral", {"inicio": 10, "fim": 20, "frequencia": 1})

    texto = "⏰ <b>Rotina do Espião (Canal Viral)</b>\n\n"
    texto += "<i>Todas as mensagens abaixo são publicadas NO Canal Viral. O que muda é o que cada uma divulga.</i>\n\n"

    linhas_rotinas = [
        ("Convite do Grupo 🔗", "o próprio Canal Viral", config_convite),
        ("Convite do Grupo Afiliados 🛍️", "o Canal Afiliados", config_promo),
        ("Promoção do Grupo Público 👥", "o Grupo Público", config_pub_viral),
        ("Achadinhos VIP 🛒", "a Central de Achadinhos", config_ach_viral),
        ("Isca de Cupons 🎫", "a página dos cupons do dia (link de afiliado)", config_isca_viral),
    ]

    for nome_rotina, o_que_divulga, cfg in linhas_rotinas:
        texto += f"🔹 <b>{nome_rotina}</b>\n"
        texto += f"   Divulga: {o_que_divulga}\n"
        texto += f"   Janela de Sorteio: {cfg['inicio']}h às {cfg['fim']}h\n"
        texto += f"   Disparos por Dia: {cfg['frequencia']}x\n\n"
    
    texto += linha_do_link_da_isca("isca_cupons_viral")
    texto += "Selecione o que deseja editar abaixo:"
    
    texto_botao_pausa = "Retomar Rotinas ▶️" if dados.get("pausado_viral") else "Pausar Rotinas ⏸️"
    
    teclado = montar_teclado([
        [KeyboardButton(text="Editar Rotinas ✏️"), KeyboardButton(text="Disparos Manuais 🚀")],
        [KeyboardButton(text=texto_botao_pausa), KeyboardButton(text="Voltar às Automações 🔙")]
    ])
    await message.answer(texto, reply_markup=teclado, parse_mode="HTML")
    await state.update_data(menu_origem="espiao")  # "Voltar" e os submenus usam a origem para saber de qual canal são as rotinas
    await state.set_state(ConfigRotina.menu_principal)

@dp.message(ConfigRotina.menu_principal, F.text == "Editar Rotinas ✏️")
async def submenu_editar_rotinas(message: types.Message, state: FSMContext):
    """Teclado de edição das rotinas do canal de origem (Viral, Público ou principal)."""
    if message.from_user.id != ADMIN_ID: return
    
    data = await state.get_data()
    origem = data.get("menu_origem")
    
    if origem == "espiao":
        teclado = montar_teclado([
            [KeyboardButton(text="Editar Convite do Grupo 🔗"), KeyboardButton(text="Editar Convite Afiliados 🚀")],
            [KeyboardButton(text="Editar Promo Público 👥"), KeyboardButton(text="Editar Achadinhos 🛒")],
            [KeyboardButton(text="Editar Isca de Cupons 🎫"), KeyboardButton(text=BOTAO_LINK_DA_ISCA)],
            [KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "✏️ <b>Editar Rotinas (Canal Viral)</b>\nSelecione qual rotina deseja configurar:"
    elif origem == "publico":
        teclado = montar_teclado([
            [KeyboardButton(text="Editar Convite (Próprio) 🔗"), KeyboardButton(text="Editar Promo Principal 🌟")],
            [KeyboardButton(text="Editar Promo Viral 💥"), KeyboardButton(text="Editar Achadinhos 🏪")],
            [KeyboardButton(text="Editar Isca de Cupons 🏷️"), KeyboardButton(text=BOTAO_LINK_DA_ISCA)],
            [KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "✏️ <b>Editar Rotinas (Grupo Público)</b>\nSelecione qual rotina deseja configurar:"
    else:
        teclado = montar_teclado([
            [KeyboardButton(text="Editar Bom Dia ☀️"), KeyboardButton(text="Editar Incentivo 🔥")],
            [KeyboardButton(text="Editar Convite 🔗"), KeyboardButton(text="Editar Convite Viral 🚀")],
            [KeyboardButton(text="Editar Promo Público 🗣️"), KeyboardButton(text="Editar Achadinhos 🛍️")],
            [KeyboardButton(text="Editar Isca de Cupons 🎟️"), KeyboardButton(text=BOTAO_LINK_DA_ISCA)],
            [KeyboardButton(text="Editar Boa Noite 🌙"), KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "✏️ <b>Editar Rotinas (Canal Principal)</b>\nSelecione qual rotina deseja configurar:"
        
    await message.answer(texto, reply_markup=teclado, parse_mode="HTML")

@dp.message(ConfigRotina.menu_principal, F.text == "Disparos Manuais 🚀")
async def submenu_disparos_manuais(message: types.Message, state: FSMContext):
    """Teclado de disparo manual das rotinas do canal de origem (Viral, Público ou principal)."""
    if message.from_user.id != ADMIN_ID: return
    
    data = await state.get_data()
    origem = data.get("menu_origem")
    
    if origem == "espiao":
        logger.info("✅ Montando teclado manual para o Canal Viral.")
        teclado = montar_teclado([
            [KeyboardButton(text="Disparar Convite Afiliados 🚀"), KeyboardButton(text="Disparar Convite do Grupo 🔗\u200b")],
            [KeyboardButton(text="Disparar Promo Público 👥"), KeyboardButton(text="Disparar Achadinhos 🛒")],
            [KeyboardButton(text="Disparar Isca de Cupons 🎫"), KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "🚀 <b>Disparos Manuais (Canal Viral)</b>\nSelecione qual mensagem deseja forçar o envio agora:"
    elif origem == "publico":
        teclado = montar_teclado([
            [KeyboardButton(text="Disparar Convite (Próprio) 🔗"), KeyboardButton(text="Disparar Promo Principal 🌟")],
            [KeyboardButton(text="Disparar Promo Viral 💥"), KeyboardButton(text="Disparar Achadinhos 🏪")],
            [KeyboardButton(text="Disparar Isca de Cupons 🏷️"), KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "🚀 <b>Disparos Manuais (Grupo Público)</b>\nSelecione qual mensagem deseja forçar o envio agora:"
    else:
        teclado = montar_teclado([
            [KeyboardButton(text="Disparar Bom Dia ☀️"), KeyboardButton(text="Disparar Incentivo 🔥")],
            [KeyboardButton(text="Disparar Convite do Grupo 🔗"), KeyboardButton(text="Disparar Convite Viral 🚀")],
            [KeyboardButton(text="Disparar Promo Público 🗣️"), KeyboardButton(text="Disparar Achadinhos 🛍️")],
            [KeyboardButton(text="Disparar Boa Noite 🌙"), KeyboardButton(text="Disparar Isca de Cupons 🎟️")],
            [KeyboardButton(text="🔙 Voltar ao Menu Rotinas")]
        ])
        texto = "🚀 <b>Disparos Manuais (Canal Principal)</b>\nSelecione qual mensagem de rotina deseja forçar o envio agora:"
        
    await message.answer(texto, reply_markup=teclado, parse_mode="HTML")

@dp.message(F.text == "🔙 Voltar ao Menu Rotinas", StateFilter("*"))
async def voltar_menu_rotinas_dinamico(message: types.Message, state: FSMContext):
    """Volta ao menu de rotinas do canal de origem."""
    # Responde em qualquer estado: o FSM vive em memória e um restart ou a expiração
    # por inatividade deixavam o botão sem resposta. Os "Disparar ..." do mesmo
    # teclado também usam StateFilter("*").
    if message.from_user.id != ADMIN_ID: return

    data = await state.get_data()
    origem = data.get("menu_origem")

    if origem == "espiao":
        await gerenciar_rotina_espiao(message, state)
    elif origem == "publico":
        await gerenciar_rotina_publico(message, state)
    elif origem:
        await gerenciar_rotina(message, state)
    else:
        # Sem "menu_origem" o estado se perdeu (restart/inatividade): volta para a raiz.
        await state.clear()
        await state.update_data(painel_atual="raiz")
        await message.answer(
            "⚠️ A sessão anterior expirou (o bot foi reiniciado ou ficou ocioso).\n"
            "🏠 Voltando ao Painel Inicial.",
            reply_markup=obter_teclado_raiz()
        )


# --- Pausas internas (com confirmação): SPAM principal ---
@dp.message(ConfigDivulgacao.menu_principal, F.text.in_(["Pausar SPAM ⏸️", "Retomar SPAM ▶️"]))
async def pedir_confirmacao_pausa_spam(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_pausa_spam=acao)
    
    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)
    
    texto = f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> o SPAM em Grupos?"
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigDivulgacao.aguardando_confirmacao_pausa)

@dp.message(ConfigDivulgacao.aguardando_confirmacao_pausa)
async def processar_pausa_spam_interno(message: types.Message, state: FSMContext):
    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    data = await state.get_data()
    novo_status = True if data.get("acao_pausa_spam") == "pausar" else False

    dados = ler_alvos_divulgacao()
    dados["pausado"] = novo_status
    salvar_alvos_divulgacao(dados)

    if novo_status:
        logger.info("⏸️ SPAM em grupos PAUSADO internamente.")
        await message.answer("⏸️ <b>SPAM em Grupos PAUSADO.</b>\nO Userbot não enviará mais convites.", parse_mode="HTML")
    else:
        logger.info("▶️ SPAM em grupos ATIVADO internamente.")
        await message.answer("▶️ <b>SPAM em Grupos ATIVO.</b>\nO Userbot voltará a operar normalmente.", parse_mode="HTML")

    await gerenciar_divulgacao(message, state)


# --- SPAM Viral ---
@dp.message(ConfigDivulgacaoViral.menu_principal, F.text.in_(["Pausar SPAM ⏸️", "Retomar SPAM ▶️"]))
async def pedir_confirmacao_pausa_spam_viral(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_pausa_spam_viral=acao)
    
    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)
    
    texto = f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> o SPAM Viral?"
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigDivulgacaoViral.aguardando_confirmacao_pausa)

@dp.message(ConfigDivulgacaoViral.aguardando_confirmacao_pausa)
async def processar_pausa_spam_viral_interno(message: types.Message, state: FSMContext):
    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    data = await state.get_data()
    novo_status = True if data.get("acao_pausa_spam_viral") == "pausar" else False

    dados = ler_alvos_divulgacao_viral()
    dados["pausado"] = novo_status
    salvar_alvos_divulgacao_viral(dados)

    if novo_status:
        logger.info("⏸️ SPAM Viral PAUSADO internamente.")
        await message.answer("⏸️ <b>SPAM Viral PAUSADO.</b>\nO Userbot não enviará convites para o Viral.", parse_mode="HTML")
    else:
        logger.info("▶️ SPAM Viral ATIVADO internamente.")
        await message.answer("▶️ <b>SPAM Viral ATIVO.</b>\nO Userbot voltará a operar normalmente para o Viral.", parse_mode="HTML")

    await gerenciar_divulgacao_viral(message, state)

@dp.message(ConfigRotina.menu_principal, F.text.in_(["Pausar Rotinas ⏸️", "Retomar Rotinas ▶️"]))
async def pedir_confirmacao_pausa_rotinas(message: types.Message, state: FSMContext):
    acao = "pausar" if "Pausar" in message.text else "retomar"
    await state.update_data(acao_pausa_rotina=acao)
    
    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)
    
    if acao == "pausar":
        texto = "⚠️ Tem certeza de que deseja <b>PAUSAR</b> as mensagens de rotina deste módulo?"
    else:
        texto = (
            "⚠️ Tem certeza de que deseja <b>RETOMAR</b> as mensagens de rotina?\n\n"
            "🧠 <i>O sistema avaliará o histórico de hoje e distribuirá de forma inteligente apenas as mensagens "
            "que ainda estão faltando para o dia, garantindo uma postagem orgânica sem sobreposições.</i>"
        )
        
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(ConfigRotina.aguardando_confirmacao_pausa)

@dp.message(ConfigRotina.aguardando_confirmacao_pausa)
async def processar_pausa_rotinas_interno(message: types.Message, state: FSMContext):
    """
    Pausa ou retoma as rotinas do canal de origem. Ao retomar, refaz a grade do dia só
    daquele canal, com o que ainda falta sair hoje.
    """
    if "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    data = await state.get_data()
    origem = data.get("menu_origem")
    acao = data.get("acao_pausa_rotina")
    dados_rotina = ler_config_rotina()
    
    novo_status = True if acao == "pausar" else False

    if origem == "espiao":
        dados_rotina["pausado_viral"] = novo_status
        salvar_config_rotina(dados_rotina)
        if novo_status: await message.answer("⏸️ <b>Rotinas do Canal Viral PAUSADAS.</b>", parse_mode="HTML")
        else:
            await message.answer("▶️ <b>Rotinas do Viral ATIVAS.</b>\n🔄 Recalculando grade...", parse_mode="HTML")
            agendar_tarefas_diarias(escopo="viral")
        await gerenciar_rotina_espiao(message, state)
        
    elif origem == "publico":
        dados_rotina["pausado_publico"] = novo_status
        salvar_config_rotina(dados_rotina)
        if novo_status: await message.answer("⏸️ <b>Rotinas do Público PAUSADAS.</b>", parse_mode="HTML")
        else:
            await message.answer("▶️ <b>Rotinas do Público ATIVAS.</b>\n🔄 Recalculando grade...", parse_mode="HTML")
            agendar_tarefas_diarias(escopo="publico")
        await gerenciar_rotina_publico(message, state)
        
    else:
        dados_rotina["pausado"] = novo_status
        salvar_config_rotina(dados_rotina)
        if novo_status: await message.answer("⏸️ <b>Rotinas Principais PAUSADAS.</b>", parse_mode="HTML")
        else:
            await message.answer("▶️ <b>Rotinas Principais ATIVAS.</b>\n🔄 Recalculando grade...", parse_mode="HTML")
            agendar_tarefas_diarias(escopo="principal")
        await gerenciar_rotina(message, state)

@dp.message(PausaProgramadaFluxo.aguardando_selecao_servicos, F.text == "Voltar 🔙")
@dp.message(PausaProgramadaFluxo.aguardando_data_retorno, F.text == "Voltar 🔙")
@dp.message(PausaProgramadaFluxo.aguardando_intencao_encerramento, F.text == "Voltar 🔙")
async def voltar_pausa_para_inicio(message: types.Message, state: FSMContext):
    """"Voltar" dentro da Pausa Programada: volta às Configurações Avançadas."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Comando Voltar acionado na Pausa Programada.")
    await state.clear()
    await message.answer("Operação cancelada. Voltando ao menu de configurações...")
    await menu_configuracoes(message, state)

@dp.message(F.text.in_(["Pausar Postagens 🛑", "Retomar Postagens ▶️"]), StateFilter("*"))
async def iniciar_pausa_programada(message: types.Message, state: FSMContext):
    """Pausa Programada: com pausa ativa, oferece encerrar; senão, pede a data de retorno."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    dados_pausa = ler_pausa_programada()
    
    if dados_pausa.get("ativa"):
        data_retorno = dados_pausa.get("data_retorno")
        texto = f"⚠️ <b>Pausa Programada Ativa!</b>\nO robô está em modo de descanso até <b>{data_retorno}</b>.\n\nDeseja cancelar esta pausa e retomar os serviços agora?"
        teclado = teclado_encerrar_pausa
        await message.answer(texto, reply_markup=teclado, parse_mode="HTML")
        await state.set_state(PausaProgramadaFluxo.aguardando_intencao_encerramento)
        return
        
    await message.answer(f"📅 <b>Configurar Pausa Programada</b>\n\nDigite a data e a hora exatas do seu <b>retorno</b> no formato DD/MM HH:MM (Exemplo: {exemplo_retorno_da_pausa()}).\nO robô voltará a funcionar automaticamente neste momento exato.", parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(PausaProgramadaFluxo.aguardando_data_retorno)

@dp.message(PausaProgramadaFluxo.aguardando_data_retorno)
async def processar_data_retorno(message: types.Message, state: FSMContext):
    """
    Lê o retorno (DD/MM HH:MM; mês já passado vira ano que vem) e oferece os serviços
    do principal que ainda estão ativos para pausar junto.
    """
    import re
    from datetime import datetime
    
    match = re.match(r"^(\d{1,2})/(\d{1,2})\s+(\d{1,2}):(\d{1,2})$", message.text.strip())
    if not match:
        await message.answer(f"Formato inválido. Use DD/MM HH:MM, como por exemplo: {exemplo_retorno_da_pausa()}.", reply_markup=teclado_cancelar)
        return
        
    dia, mes, hora, minuto = map(int, match.groups())
    hoje = datetime.now(fuso_horario)
    ano_atual = hoje.year
    
    try:
        data_retorno = datetime(year=ano_atual, month=mes, day=dia, hour=hora, minute=minuto, tzinfo=fuso_horario)
        if data_retorno <= hoje:
            if data_retorno.month < hoje.month:
                data_retorno = datetime(year=ano_atual + 1, month=mes, day=dia, hour=hora, minute=minuto, tzinfo=fuso_horario)
            else:
                await message.answer("A data e hora de retorno devem estar no futuro. Tente novamente:", reply_markup=teclado_cancelar)
                return
    except ValueError:
        await message.answer("Data ou hora inexistente. Tente novamente:", reply_markup=teclado_cancelar)
        return

    data_retorno_str = data_retorno.strftime("%d/%m/%Y %H:%M")
    await state.update_data(data_retorno_str=data_retorno_str)
    
    logger.info("🔍 Mapeando serviços ativos para a tela de pausa programada...")
    dados_div = ler_alvos_divulgacao()
    spam_ativo = not dados_div.get("pausado", False)
    
    dados_rotina = ler_config_rotina()
    rotina_ativa = not dados_rotina.get("pausado", False)
    
    if not spam_ativo and not rotina_ativa:
        await state.update_data(servicos_selecionados="Nenhum (Apenas Avisos)")
        await message.answer(f"Ambos os serviços já estão pausados manualmente.\nApenas a rotina diária de avisos será agendada até {data_retorno_str}.\nConfirma o agendamento desta pausa?", reply_markup=teclado_com_cancelar("Confirmar Pausa ✅"))
        await state.set_state(PausaProgramadaFluxo.aguardando_confirmacao_pausa)
    else:
        opcoes = []
        if spam_ativo and rotina_ativa:
            opcoes = ["Pausar Ambos", "Apenas SPAM", "Apenas Rotina"]
        elif spam_ativo:
            opcoes = ["Pausar SPAM"]
        elif rotina_ativa:
            opcoes = ["Pausar Rotina"]
            
        botoes = [[KeyboardButton(text=op)] for op in opcoes]
        botoes.append([KeyboardButton(text="Cancelar ❌")])
        
        texto = f"Data e hora de retorno: <b>{data_retorno_str}</b>.\nQuais serviços você deseja pausar automaticamente agora?"
        await message.answer(texto, parse_mode="HTML", reply_markup=montar_teclado(botoes))
        await state.set_state(PausaProgramadaFluxo.aguardando_selecao_servicos)

@dp.message(PausaProgramadaFluxo.aguardando_selecao_servicos)
async def processar_selecao_servicos(message: types.Message, state: FSMContext):
    opcoes_validas = ["Pausar Ambos", "Apenas SPAM", "Apenas Rotina", "Pausar SPAM", "Pausar Rotina"]
    if message.text not in opcoes_validas:
        await message.answer("Use um dos botões para escolher.", reply_markup=teclado_cancelar)
        return
        
    await state.update_data(servicos_selecionados=message.text)
    data = await state.get_data()
    data_retorno_str = data["data_retorno_str"]
    
    teclado_confirmacao = montar_teclado([[KeyboardButton(text="Confirmar Pausa ✅"), KeyboardButton(text="Cancelar ❌")]])
    
    await message.answer(f"Você escolheu: <b>{message.text}</b>\nO robô ficará pausado até <b>{data_retorno_str}</b>.\n\nConfirma o agendamento desta pausa?", reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(PausaProgramadaFluxo.aguardando_confirmacao_pausa)

@dp.message(PausaProgramadaFluxo.aguardando_confirmacao_pausa)
async def confirmar_pausa_programada_final(message: types.Message, state: FSMContext):
    """
    Liga a pausa: pausa os serviços escolhidos, posta o aviso no grupo e desfaz os vídeos
    agendados de hoje.
    """
    if message.text != "Confirmar Pausa ✅":
        await message.answer("Por favor, clique em Confirmar Pausa ✅ ou Cancelar ❌.")
        return

    data = await state.get_data()
    data_retorno_str = data["data_retorno_str"]
    selecao = data.get("servicos_selecionados", "")
    msg_status = await message.answer("⏳ Configurando a pausa e gerando o aviso no grupo...", reply_markup=teclado_cancelar)
    await ligar_pausa_programada(data_retorno_str, spam=selecao in ["Pausar Ambos", "Apenas SPAM", "Pausar SPAM"],
                                 rotina=selecao in ["Pausar Ambos", "Apenas Rotina", "Pausar Rotina"])
    await msg_status.delete()
    await message.answer(f"🛑 <b>Pausa Configurada com Sucesso!</b>\n\nO aviso já foi enviado ao grupo. A partir de amanhã, o robô atualizará esse aviso todos os dias às 09h00 informando o retorno para o dia {data_retorno_str}.\nNo dia marcado, ele acordará automaticamente.", parse_mode="HTML", reply_markup=obter_teclado_principal())
    await state.clear()

@dp.message(PausaProgramadaFluxo.aguardando_intencao_encerramento)
async def pedir_confirmacao_encerramento(message: types.Message, state: FSMContext):
    if message.text == "Encerrar Pausa Agora ▶️":
        teclado_confirmacao = montar_teclado([[KeyboardButton(text="Aprovar Encerramento ✅"), KeyboardButton(text="Cancelar ❌")]])
        await message.answer("⚠️ Tem certeza de que deseja <b>encerrar a pausa agora</b>, recalcular a fila e acordar o robô imediatamente?", reply_markup=teclado_confirmacao, parse_mode="HTML")
        await state.set_state(PausaProgramadaFluxo.aguardando_confirmacao_encerramento)
    else:
        await message.answer("Use os botões abaixo para escolher.", reply_markup=teclado_encerrar_pausa)

@dp.message(PausaProgramadaFluxo.aguardando_confirmacao_encerramento)
async def processar_encerramento_pausa(message: types.Message, state: FSMContext):
    """
    Encerra a pausa agora: troca o aviso pela mensagem de retorno, reativa os serviços
    e refaz a grade de hoje.
    """
    if message.text != "Aprovar Encerramento ✅":
        await message.answer("Por favor, clique em Aprovar Encerramento ✅ ou Cancelar ❌.")
        return

    msg_status = await message.answer("⏳ Gerando mensagem de retorno com a IA...", reply_markup=teclado_cancelar)
    # Antes de encerrar: o minuto da suspensão não pode pausar de novo no meio (P92).
    suspensa_ate = marcar_retomada_na_suspensao()
    await encerrar_pausa_programada("agora")
    await msg_status.delete()

    texto = ("▶️ Pausa programada encerrada! O aviso antigo foi apagado e a mensagem de retorno foi postada no "
             "grupo. Serviços reativados com sucesso!")
    if suspensa_ate:
        # Escolha do Rafael (P92): DECISOES.md, Pausa programada.
        texto += (f"\n\n⚠️ A conta de Shopee Vídeo continua suspensa pela Shopee até "
                  f"{robo_shopee_video.quando_acaba(suspensa_ate)}. Como você retomou, o Canal Afiliados fica no ar "
                  "até lá: não pauso de novo por essa suspensão, nem se a Shopee mudar a data. Na próxima suspensão, "
                  "pauso sozinho de novo.")
    await message.answer(texto, reply_markup=obter_teclado_principal())
    await state.clear()

# --- SPAM em Grupos (divulgação pelo userbot) ---
# Alvo a que a conta perdeu o acesso: o divulgacao_canal pausa (alvos_sem_acesso.py)
# e aqui ficam o aviso no privado, a marca nos três painéis de SPAM e o botão de
# reativar. Decisão do Rafael: DECISOES.md, Divulgação.
def _alvos_cadastrados_divulgacao():
    """Todos os alvos dos quatro escopos de SPAM."""
    chaves = ["alvos_divulgacao", "alvos_divulgacao_viral"]
    chaves += [c["chave"] for c in ESCOPOS_DIVULGACAO_PAINEL.values()]
    alvos = set()
    for chave in chaves:
        alvos.update(str(a) for a in (db.ler_config(chave, {}) or {}).get("alvos", []))
    return alvos

def linha_sem_acesso(alvo, sem_acesso):
    """Linha a mais do alvo no painel de SPAM quando ele está pausado por falta de acesso."""
    info = sem_acesso.get(str(alvo))
    if not info:
        return ""
    desde = info.get("desde", "")
    try:
        desde = datetime.strptime(desde, "%Y-%m-%d %H:%M:%S").strftime("%d/%m %H:%M")
    except ValueError:
        pass
    return f"   🔒 Sem acesso desde {desde}: pausado\n"

def teclado_reativar_alvos(alvos):
    """Um botão 🔓 por alvo pausado."""
    cache_nomes = ler_cache_nomes_grupos()
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🔓 Reativar {formatar_nome_alvo(alvo, cache_nomes)}"[:60],
                              callback_data=f"reat_alvo:{alvos_sem_acesso.codigo(alvo)}")]
        for alvo in alvos
    ])

async def oferecer_reativacao(message: types.Message, alvos, sem_acesso):
    """Depois do painel de SPAM: botões para reativar os alvos dele que estão pausados."""
    pausados = [alvo for alvo in alvos if str(alvo) in sem_acesso]
    if pausados:
        await message.answer("🔒 <b>Alvos pausados por falta de acesso</b>\n"
                             "Quando a conta voltar ao grupo, toque para reativar:",
                             parse_mode="HTML", reply_markup=teclado_reativar_alvos(pausados))

async def avisar_alvos_sem_acesso():
    """De 2 em 2 min: avisa uma vez no privado os alvos que o divulgacao_canal pausou."""
    try:
        alvos_sem_acesso.esquecer_fora_da_lista(_alvos_cadastrados_divulgacao())
        pendentes = list(alvos_sem_acesso.pendentes_de_aviso())
        if not pendentes:
            return
        import html
        cache_nomes = ler_cache_nomes_grupos()
        linhas = [f"• <b>{nome_clicavel(formatar_nome_alvo(alvo, cache_nomes), alvo)}</b> (<code>{html.escape(alvo)}</code>)"
                  for alvo in pendentes]
        texto = ("🔒 <b>Divulgação: a conta perdeu o acesso</b>\n\n" + "\n".join(linhas) +
                 "\n\nA conta foi removida, banida ou o grupo ficou privado. Parei os envios "
                 "para esses alvos. Quando a conta voltar ao grupo, toque para reativar "
                 "(também dá pelos painéis de SPAM).")
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", reply_markup=teclado_reativar_alvos(pendentes))
        alvos_sem_acesso.marcar_avisados(pendentes)
        logger.warning(f"🔒 [Divulgação] Aviso de {len(pendentes)} alvo(s) sem acesso enviado ao admin.")
    except Exception as e:
        logger.error(f"❌ [Divulgação] Falha ao avisar os alvos sem acesso: {e}")

def _data_da_marca(momento):
    """'AAAA-MM-DD HH:MM:SS' da marca como 'DD/MM'; o texto como veio se não for data."""
    try:
        return datetime.strptime(str(momento), rotas_sem_permissao.FORMATO).strftime("%d/%m")
    except ValueError:
        return str(momento or "?")

async def avisar_rotas_sem_permissao():
    """
    De 2 em 2 min: avisa uma vez no privado o destino do Espelhador em que o motor_userbot pausou as rotas, depois
    de 7 dias sem permissão de postar. Decisão do Rafael (P384 1): DECISOES.md, Espelhador de canais.
    """
    try:
        rotas = rotas_espelhador.ler().get("rotas", [])
        rotas_sem_permissao.esquecer_fora_da_lista(rotas)
        pendentes = rotas_sem_permissao.pendentes_de_aviso()
        if not pendentes:
            return
        import html
        cache_nomes = ler_cache_nomes_grupos()
        linhas = []
        for destino, info in pendentes.items():
            nomes = [f"{n}. {html.escape(str(r.get('nome', '')))}" for n, r in enumerate(rotas, 1)
                     if str(r.get("destino")) == destino]
            linhas.append(f"• <b>{' | '.join(nomes) or 'Rota'}</b> → "
                          f"{nome_clicavel(formatar_nome_alvo(destino, cache_nomes), destino)} "
                          f"(sem permissão desde {_data_da_marca(info.get('desde'))})")
        texto = ("⏸️ <b>Espelhador: rota pausada sem permissão no destino</b>\n\n" + "\n".join(linhas) +
                 f"\n\nA conta do Espelhador ficou {rotas_sem_permissao.DIAS_ATE_PAUSAR} dias sem conseguir postar "
                 "nesse destino. Pausei a rota: ela não captura nem envia, e os vídeos que esperavam na fila dela "
                 "saíram sem ir ao ar. Uma vez por dia, confiro, só lendo, se a permissão voltou; voltando, a rota "
                 "volta sozinha.\n\nSe preferir trocar o destino ou tirar a rota: Outros Canais 🗂️ → Espelhador de "
                 "Canais 🔄 → Editar Espelho ✏️ ou Remover Espelho 🗑️.")
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", disable_web_page_preview=True)
        rotas_sem_permissao.marcar_avisados(list(pendentes))
        logger.warning(f"⏸️ [Espelhador] Aviso de {len(pendentes)} destino(s) com a rota pausada enviado ao admin.")
    except Exception as e:
        logger.error(f"❌ [Espelhador] Falha ao avisar as rotas pausadas sem permissão: {type(e).__name__}")

@dp.callback_query(F.data.startswith("reat_alvo:"), StateFilter("*"))
async def reativar_alvo_divulgacao(callback: types.CallbackQuery):
    """Botão 🔓: o alvo volta a receber a partir da próxima hora cheia."""
    if callback.from_user.id != ADMIN_ID: return
    alvo = alvos_sem_acesso.alvo_do_codigo(callback.data.split(":", 1)[1])
    if alvo and alvos_sem_acesso.reativar(alvo):
        logger.info(f"🔓 [Divulgação] {alvo} reativado pelo admin.")
        await callback.answer("🔓 Reativado. Volta a receber a partir da próxima hora cheia.", show_alert=True)
    else:
        await callback.answer("Esse alvo já está ativo.")

    # Some o botão dos alvos que já estão ativos.
    ainda_pausados = {alvos_sem_acesso.codigo(a) for a in alvos_sem_acesso.ler()}
    # Mensagem antiga demais chega sem os botões (InaccessibleMessage).
    marcacao = getattr(callback.message, "reply_markup", None)
    teclado = marcacao.inline_keyboard if marcacao else []
    linhas = [linha for linha in teclado
              if linha and str(linha[0].callback_data).split(":", 1)[-1] in ainda_pausados]
    try:
        await callback.message.edit_reply_markup(
            reply_markup=InlineKeyboardMarkup(inline_keyboard=linhas) if linhas else None)
    except Exception:
        pass

def ler_alvos_divulgacao():
    """Config do SPAM principal; completa repetições e réplicas que faltarem."""
    padrao = {"alvos": [], "frequencia_por_hora": 0, "pausado": False, "forcar_disparo": False, "repeticoes_internas": 6, "replicas_mensagem": 5}
    dados = db.ler_config("alvos_divulgacao", padrao, arquivo_legado="alvos_divulgacao.json")
    
    houve_alteracao = False
    if "repeticoes_internas" not in dados: 
        dados["repeticoes_internas"] = 6
        houve_alteracao = True
    if "replicas_mensagem" not in dados: 
        dados["replicas_mensagem"] = 5
        houve_alteracao = True
        
    if houve_alteracao:
        db.salvar_config("alvos_divulgacao", dados)
        
    return dados

def salvar_alvos_divulgacao(dados):
    db.salvar_config("alvos_divulgacao", dados)

def valores_spam_de_agora(dados, alvo=None):
    """Frequência, repetições e réplicas que valem hoje: as do alvo ou, sem elas, as do padrão global."""
    conf = dados.get("config_alvos", {}).get(alvo, {}) if alvo else {}
    return (conf.get("frequencia", dados.get("frequencia_por_hora", 0)),
            conf.get("repeticoes", dados.get("repeticoes_internas", 6)),
            conf.get("replicas", dados.get("replicas_mensagem", 5)))

async def aviso_valores_spam(state, dados):
    """O aviso de formato errado com o exemplo do que está valendo (global ou do alvo em edição)."""
    info = await state.get_data()
    alvo = None if info.get("edicao_global") else info.get("alvo_em_edicao")
    freq, rep, repl = valores_spam_de_agora(dados, alvo)
    return f"Formato inválido. Envie os três números isolados por vírgula (Exemplo: {freq}, {rep}, {repl})."

@dp.message(F.text == "SPAM em Grupos 📢")
async def gerenciar_divulgacao(message: types.Message, state: FSMContext):
    """Painel do SPAM em Grupos: padrão global, alvos e o ajuste de cada um."""
    if message.from_user.id != ADMIN_ID: return
    dados = ler_alvos_divulgacao()
    alvos = dados.get("alvos", [])
    freq_g = dados.get("frequencia_por_hora", 0)
    rep_int_g = dados.get("repeticoes_internas", 6)
    rep_msg_g = dados.get("replicas_mensagem", 5)
    status_pausa = "⏸️ Pausado" if dados.get("pausado") else "▶️ Rodando"
    config_alvos = dados.get("config_alvos", {})
    sem_acesso = alvos_sem_acesso.ler()

    texto = f"📊 <b>Status da Divulgação</b> [{status_pausa}]\n\n"
    texto += "🌍 <b>Padrão Global:</b>\n"
    texto += f"Frequência: {freq_g} msgs/hora\nRepetições no Texto: {rep_int_g}x\nRéplicas por Disparo: {rep_msg_g}x\n\n"
    texto += "🎯 <b>Alvos Ativos:</b>\n"
    
    if alvos:
        for i, alvo in enumerate(alvos, 1):
            conf = config_alvos.get(alvo, {})
            f_a = conf.get("frequencia", freq_g)
            ri_a = conf.get("repeticoes", rep_int_g)
            rm_a = conf.get("replicas", rep_msg_g)
            
            marcador = " (Personalizado)" if conf else ""
            texto += f"{i}. {alvo}{marcador}\n"
            texto += f"   └ Freq: {f_a}/h | Rep: {ri_a}x | Rép: {rm_a}x\n"
            texto += linha_sem_acesso(alvo, sem_acesso)
    else:
        texto += "Nenhum alvo cadastrado no momento.\n"
        
    texto_botao_pausa = "Retomar SPAM ▶️" if dados.get("pausado") else "Pausar SPAM ⏸️"
    teclado_dinamico_spam = montar_teclado([
        [KeyboardButton(text="Adicionar Alvo ➕"), KeyboardButton(text="Excluir Alvo 🗑️")],
        [KeyboardButton(text="Editar Configurações ⚙️"), KeyboardButton(text="Forçar Disparo Agora 🚀")],
        [KeyboardButton(text=texto_botao_pausa), KeyboardButton(text="Voltar às Configs 🔙")]
    ])
        
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_dinamico_spam)
    await oferecer_reativacao(message, alvos, sem_acesso)
    await state.set_state(ConfigDivulgacao.menu_principal)

@dp.message(ConfigDivulgacao.menu_principal, F.text == "Adicionar Alvo ➕")
async def pedir_alvo(message: types.Message, state: FSMContext):
    await message.answer("Envie os links ou IDs dos grupos separados por vírgula.\nExemplo: <code>https://t.me/grupo1, -1009999999</code>", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacao.aguardando_alvos)

@dp.message(ConfigDivulgacao.aguardando_alvos)
async def salvar_alvo(message: types.Message, state: FSMContext):
    """Valida e grava os alvos novos do SPAM principal."""
    entradas = [alvo.strip() for alvo in message.text.split(",") if alvo.strip()]
    if not entradas:
        await message.answer("Nenhum alvo detectado. Tente novamente:", reply_markup=teclado_cancelar)
        return

    # Mesma validação do Viral: cru, o link do Telegram Web entrava como URL e o
    # Telethon falhava no disparo sem dizer o motivo.
    novos_alvos = []
    recusados = []
    for entrada in entradas:
        ok, alvo_formatado, nome = await validar_e_formatar_alvo(bot, entrada)
        if ok:
            novos_alvos.append(alvo_formatado)
        else:
            recusados.append(entrada)

    if recusados:
        await message.answer(
            "⚠️ Não consegui validar:\n" + "\n".join(f"• <code>{r}</code>" for r in recusados) +
            "\n\n<i>Use o ID numérico, o link t.me ou a URL do Telegram Web. "
            "Para grupos privados, a conta do userbot precisa estar dentro.</i>",
            parse_mode="HTML"
        )

    if not novos_alvos:
        await message.answer("Nenhum alvo válido. Tente novamente:", reply_markup=teclado_cancelar)
        return

    dados = ler_alvos_divulgacao()
    dados["alvos"].extend(novos_alvos)
    dados["alvos"] = list(dict.fromkeys(dados["alvos"]))
    salvar_alvos_divulgacao(dados)
    
    logger.info(f"✅ Novos alvos adicionados: {novos_alvos}")
    await message.answer("Alvos adicionados com sucesso!", reply_markup=obter_teclado_configuracoes_gerais())
    await state.clear()

@dp.message(ConfigDivulgacao.menu_principal, F.text == "Excluir Alvo 🗑️")
async def pedir_exclusao(message: types.Message, state: FSMContext):
    dados = ler_alvos_divulgacao()
    alvos = dados.get("alvos", [])
    if not alvos:
        await message.answer("Não há alvos cadastrados para excluir.", reply_markup=teclado_opcoes_divulgacao)
        return
        
    texto = "Qual alvo deseja excluir? Digite o <b>NÚMERO</b> correspondente da lista abaixo:\n\n"
    for i, alvo in enumerate(alvos, 1):
        texto += f"{i}. {alvo}\n"
    await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacao.aguardando_exclusao_alvo)

@dp.message(ConfigDivulgacao.aguardando_exclusao_alvo)
async def processar_exclusao(message: types.Message, state: FSMContext):
    """Exclui o alvo pelo número (e o ajuste personalizado dele)."""
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o NÚMERO do alvo.", reply_markup=teclado_cancelar)
        return
        
    indice = int(message.text) - 1
    dados = ler_alvos_divulgacao()
    alvos = dados.get("alvos", [])
    
    if 0 <= indice < len(alvos):
        removido = alvos.pop(indice)
        dados["alvos"] = alvos
        dados.get("config_alvos", {}).pop(removido, None)
        salvar_alvos_divulgacao(dados)
        logger.info(f"🗑️ Alvo removido com sucesso: {removido}")
        await message.answer(f"Alvo '{removido}' excluído com sucesso!", reply_markup=obter_teclado_configuracoes_gerais())
        await state.clear()
    else:
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(ConfigDivulgacao.menu_principal, F.text == "Editar Configurações ⚙️")
async def iniciar_edicao_spam(message: types.Message, state: FSMContext):
    await message.answer("Deseja editar o Padrão Global ou configurar um Alvo Específico?", reply_markup=teclado_tipo_edicao)
    await state.set_state(ConfigDivulgacao.aguardando_tipo_edicao)

@dp.message(ConfigDivulgacao.aguardando_tipo_edicao, F.text.in_(["Global 🌍", "Por Alvo 🎯"]))
async def selecionar_tipo_edicao(message: types.Message, state: FSMContext):
    """Edição do padrão global ou de um alvo: pede os três valores ou o número do alvo."""
    is_global = message.text == "Global 🌍"
    await state.update_data(edicao_global=is_global)
    
    dados = ler_alvos_divulgacao()
    
    if is_global:
        freq_atual = dados.get("frequencia_por_hora", 0)
        rep_atual = dados.get("repeticoes_internas", 6)
        repl_atual = dados.get("replicas_mensagem", 5)
        
        texto_explicativo = (
            "🌍 <b>Edição do Padrão Global</b>\n\n"
            "Envie os três valores juntos separados por vírgula nesta exata ordem:\n\n"
            "<b>1️⃣ Frequência:</b> Disparos por hora efetuados pelo bot.\n"
            "<b>2️⃣ Repetições:</b> Blocos de texto contidos na mensagem longa.\n"
            "<b>3️⃣ Réplicas:</b> Mensagens disparadas seguidas na mesma rajada.\n\n"
            f"<i>Exemplo com a sua configuração atual:</i>\n<code>{freq_atual}, {rep_atual}, {repl_atual}</code>"
        )
        await message.answer(texto_explicativo, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacao.aguardando_valores_unificados)
    else:
        alvos = dados.get("alvos", [])
        if not alvos:
            await message.answer("Não há alvos para editar. Adicione um primeiro.", reply_markup=teclado_opcoes_divulgacao)
            await state.set_state(ConfigDivulgacao.menu_principal)
            return
        
        texto = "Qual alvo deseja personalizar? Digite o <b>NÚMERO</b> correspondente da lista abaixo:\n\n"
        for i, alvo in enumerate(alvos, 1):
            texto += f"{i}. {alvo}\n"
        await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacao.aguardando_selecao_alvo)

@dp.message(ConfigDivulgacao.aguardando_selecao_alvo)
async def selecionar_alvo_edicao(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o NÚMERO.", reply_markup=teclado_cancelar)
        return
    indice = int(message.text) - 1
    dados = ler_alvos_divulgacao()
    alvos = dados.get("alvos", [])
    
    if 0 <= indice < len(alvos):
        alvo_selecionado = alvos[indice]
        await state.update_data(alvo_em_edicao=alvo_selecionado)
        
        config_alvos = dados.get("config_alvos", {})
        conf_alvo = config_alvos.get(alvo_selecionado, {})
        
        freq_atual = conf_alvo.get("frequencia", dados.get("frequencia_por_hora", 0))
        rep_atual = conf_alvo.get("repeticoes", dados.get("repeticoes_internas", 6))
        repl_atual = conf_alvo.get("replicas", dados.get("replicas_mensagem", 5))
        
        texto_explicativo = (
            f"🎯 <b>Edição do Alvo:</b> {alvo_selecionado}\n\n"
            "Envie os três valores juntos separados por vírgula nesta exata ordem:\n\n"
            "<b>1️⃣ Frequência:</b> Disparos por hora efetuados pelo bot.\n"
            "<b>2️⃣ Repetições:</b> Blocos de texto contidos na mensagem longa.\n"
            "<b>3️⃣ Réplicas:</b> Mensagens disparadas seguidas na mesma rajada.\n\n"
            f"<i>Exemplo com a sua configuração atual:</i>\n<code>{freq_atual}, {rep_atual}, {repl_atual}</code>"
        )
        await message.answer(texto_explicativo, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacao.aguardando_valores_unificados)
    else:
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(ConfigDivulgacao.aguardando_valores_unificados)
async def salvar_valores_unificados(message: types.Message, state: FSMContext):
    """Grava frequência, repetições e réplicas (global ou do alvo escolhido)."""
    import re
    match = re.match(r"^(\d+)\s*,\s*(\d+)\s*,\s*(\d+)$", message.text.strip())
    
    if not match:
        await message.answer(await aviso_valores_spam(state, ler_alvos_divulgacao()), reply_markup=teclado_cancelar)
        return
        
    freq, rep, repl = map(int, match.groups())
    
    data = await state.get_data()
    is_global = data.get("edicao_global")
    alvo = data.get("alvo_em_edicao")
    
    dados = ler_alvos_divulgacao()
    if "config_alvos" not in dados:
        dados["config_alvos"] = {}
        
    if is_global:
        dados["frequencia_por_hora"] = freq
        dados["repeticoes_internas"] = rep
        dados["replicas_mensagem"] = repl
        msg_final = f"✅ <b>Padrão Global atualizado!</b>\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"
    else:
        if alvo not in dados["config_alvos"]:
            dados["config_alvos"][alvo] = {}
        dados["config_alvos"][alvo]["frequencia"] = freq
        dados["config_alvos"][alvo]["repeticoes"] = rep
        dados["config_alvos"][alvo]["replicas"] = repl
        msg_final = f"✅ <b>Alvo personalizado atualizado!</b>\nAlvo: {alvo}\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"
        
    salvar_alvos_divulgacao(dados)
    logger.info(f"⚙️ Configuração salva numa única passagem. Global: {is_global} | Freq: {freq}, Rep: {rep}, Repl: {repl}")
    
    await message.answer(msg_final, reply_markup=obter_teclado_configuracoes_gerais(), parse_mode="HTML")
    await state.clear()

@dp.message(ConfigDivulgacao.menu_principal, F.text == "Forçar Disparo Agora 🚀")
async def acionar_disparo_imediato(message: types.Message):
    """Marca forcar_disparo; o userbot vê e dispara a rajada em até 5 s."""
    dados = ler_alvos_divulgacao()
    if dados.get("pausado", False):
        await message.answer("⚠️ <b>Ação Bloqueada:</b> O SPAM Principal está <b>PAUSADO</b>. Retome-o antes de tentar disparos manuais.", parse_mode="HTML")
        return
        
    dados["forcar_disparo"] = True
    salvar_alvos_divulgacao(dados)
    logger.info("🚀 Comando de disparo forçado enviado para o arquivo JSON.")
    await message.answer("🚀 <b>Disparo Imediato Acionado!</b>\nO Userbot detectará o comando e enviará a rajada de convites em até 5 segundos.", parse_mode="HTML", reply_markup=teclado_opcoes_divulgacao)

# --- SPAM do Viral (Espião) ---
def ler_alvos_divulgacao_viral():
    """Config do SPAM do Viral; completa repetições e réplicas que faltarem."""
    padrao = {"alvos": [], "frequencia_por_hora": 0, "pausado": False, "forcar_disparo": False, "repeticoes_internas": 6, "replicas_mensagem": 5}
    dados = db.ler_config("alvos_divulgacao_viral", padrao, arquivo_legado="alvos_divulgacao_viral.json")
    
    houve_alteracao = False
    if "repeticoes_internas" not in dados: 
        dados["repeticoes_internas"] = 6
        houve_alteracao = True
    if "replicas_mensagem" not in dados: 
        dados["replicas_mensagem"] = 5
        houve_alteracao = True
        
    if houve_alteracao:
        db.salvar_config("alvos_divulgacao_viral", dados)
        
    return dados

def salvar_alvos_divulgacao_viral(dados):
    db.salvar_config("alvos_divulgacao_viral", dados)

@dp.message(F.text == "SPAM do Espião 📢", StateFilter("*"))
async def gerenciar_divulgacao_viral(message: types.Message, state: FSMContext):
    """Painel do SPAM do Viral: padrão global, alvos e o ajuste de cada um."""
    if message.from_user.id != ADMIN_ID: return
    logger.info("📢 Acessando o painel de SPAM do Canal Viral...")
    dados = ler_alvos_divulgacao_viral()
    alvos = dados.get("alvos", [])
    freq_g = dados.get("frequencia_por_hora", 0)
    rep_int_g = dados.get("repeticoes_internas", 6)
    rep_msg_g = dados.get("replicas_mensagem", 5)
    status_pausa = "⏸️ Pausado" if dados.get("pausado") else "▶️ Rodando"
    config_alvos = dados.get("config_alvos", {})
    sem_acesso = alvos_sem_acesso.ler()

    texto = f"📊 <b>Status da Divulgação do Viral</b> [{status_pausa}]\n\n"
    texto += "🌍 <b>Padrão Global:</b>\n"
    texto += f"Frequência: {freq_g} msgs/hora\nRepetições no Texto: {rep_int_g}x\nRéplicas por Disparo: {rep_msg_g}x\n\n"
    texto += "🎯 <b>Alvos Ativos:</b>\n"
    
    if alvos:
        for i, alvo in enumerate(alvos, 1):
            conf = config_alvos.get(alvo, {})
            f_a = conf.get("frequencia", freq_g)
            ri_a = conf.get("repeticoes", rep_int_g)
            rm_a = conf.get("replicas", rep_msg_g)
            
            marcador = " (Personalizado)" if conf else ""
            texto += f"{i}. {alvo}{marcador}\n"
            texto += f"   └ Freq: {f_a}/h | Rep: {ri_a}x | Rép: {rm_a}x\n"
            texto += linha_sem_acesso(alvo, sem_acesso)
    else:
        texto += "Nenhum alvo cadastrado no momento.\n"
        
    texto_botao_pausa = "Retomar SPAM ▶️" if dados.get("pausado") else "Pausar SPAM ⏸️"
    teclado_dinamico_spam_viral = montar_teclado([
        [KeyboardButton(text="Adicionar Alvo Viral ➕"), KeyboardButton(text="Excluir Alvo Viral 🗑️")],
        [KeyboardButton(text="Editar Configs Viral ⚙️"), KeyboardButton(text="Forçar Disparo Viral 🚀")],
        [KeyboardButton(text=texto_botao_pausa), KeyboardButton(text="Voltar às Automações 🔙")]
    ])
        
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado_dinamico_spam_viral)
    await oferecer_reativacao(message, alvos, sem_acesso)
    await state.set_state(ConfigDivulgacaoViral.menu_principal)

@dp.message(ConfigDivulgacaoViral.menu_principal, F.text == "Adicionar Alvo Viral ➕")
async def pedir_alvo_viral(message: types.Message, state: FSMContext):
    await message.answer("Envie os links ou IDs dos grupos separados por vírgula para o SPAM VIRAL.\nExemplo: <code>https://t.me/grupo_viral, -1009999999</code>", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacaoViral.aguardando_alvos)

@dp.message(ConfigDivulgacaoViral.aguardando_alvos)
async def salvar_alvo_viral(message: types.Message, state: FSMContext):
    """Valida e grava os alvos novos do SPAM do Viral."""
    entradas = [alvo.strip() for alvo in message.text.split(",") if alvo.strip()]
    if not entradas:
        await message.answer("Nenhum alvo detectado. Tente novamente:", reply_markup=teclado_cancelar)
        return

    # Valida e converte para o ID: cru, o link do Telegram Web entrava como URL e o
    # Telethon falhava no disparo sem dizer o motivo.
    novos_alvos = []
    recusados = []
    for entrada in entradas:
        ok, alvo_formatado, nome = await validar_e_formatar_alvo(bot, entrada)
        if ok:
            novos_alvos.append(alvo_formatado)
        else:
            recusados.append(entrada)

    if recusados:
        await message.answer(
            "⚠️ Não consegui validar:\n" + "\n".join(f"• <code>{r}</code>" for r in recusados) +
            "\n\n<i>Use o ID numérico, o link t.me ou a URL do Telegram Web. "
            "Para grupos privados, a conta do userbot precisa estar dentro.</i>",
            parse_mode="HTML"
        )

    if not novos_alvos:
        await message.answer("Nenhum alvo válido. Tente novamente:", reply_markup=teclado_cancelar)
        return

    dados = ler_alvos_divulgacao_viral()
    dados["alvos"].extend(novos_alvos)
    dados["alvos"] = list(dict.fromkeys(dados["alvos"]))
    salvar_alvos_divulgacao_viral(dados)
    
    logger.info(f"✅ Novos alvos virais adicionados: {novos_alvos}")
    await message.answer("Alvos do Viral adicionados com sucesso!")
    await gerenciar_divulgacao_viral(message, state)

@dp.message(ConfigDivulgacaoViral.menu_principal, F.text == "Excluir Alvo Viral 🗑️")
async def pedir_exclusao_viral(message: types.Message, state: FSMContext):
    dados = ler_alvos_divulgacao_viral()
    alvos = dados.get("alvos", [])
    if not alvos:
        await message.answer("Não há alvos cadastrados para excluir.")
        await gerenciar_divulgacao_viral(message, state)
        return
        
    texto = "Qual alvo do Viral deseja excluir? Digite o <b>NÚMERO</b> correspondente da lista abaixo:\n\n"
    for i, alvo in enumerate(alvos, 1):
        texto += f"{i}. {alvo}\n"
    await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacaoViral.aguardando_exclusao_alvo)

@dp.message(ConfigDivulgacaoViral.aguardando_exclusao_alvo)
async def processar_exclusao_viral(message: types.Message, state: FSMContext):
    """Exclui o alvo do Viral pelo número (e o ajuste personalizado dele)."""
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o NÚMERO do alvo.", reply_markup=teclado_cancelar)
        return
        
    indice = int(message.text) - 1
    dados = ler_alvos_divulgacao_viral()
    alvos = dados.get("alvos", [])
    
    if 0 <= indice < len(alvos):
        removido = alvos.pop(indice)
        dados["alvos"] = alvos
        dados.get("config_alvos", {}).pop(removido, None)
        salvar_alvos_divulgacao_viral(dados)
        logger.info(f"🗑️ Alvo viral removido com sucesso: {removido}")
        await message.answer(f"Alvo Viral '{removido}' excluído com sucesso!")
        await gerenciar_divulgacao_viral(message, state)
    else:
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(ConfigDivulgacaoViral.menu_principal, F.text == "Editar Configs Viral ⚙️")
async def iniciar_edicao_spam_viral(message: types.Message, state: FSMContext):
    await message.answer("Deseja editar o Padrão Global ou configurar um Alvo Específico para o Viral?", reply_markup=teclado_tipo_edicao)
    await state.set_state(ConfigDivulgacaoViral.aguardando_tipo_edicao)

@dp.message(ConfigDivulgacaoViral.aguardando_tipo_edicao, F.text.in_(["Global 🌍", "Por Alvo 🎯"]))
async def selecionar_tipo_edicao_viral(message: types.Message, state: FSMContext):
    is_global = message.text == "Global 🌍"
    await state.update_data(edicao_global=is_global)
    
    dados = ler_alvos_divulgacao_viral()
    
    if is_global:
        freq_atual = dados.get("frequencia_por_hora", 0)
        rep_atual = dados.get("repeticoes_internas", 6)
        repl_atual = dados.get("replicas_mensagem", 5)
        
        texto_explicativo = (
            "🌍 <b>Edição do Padrão Global (Viral)</b>\n\n"
            "Envie os três valores juntos separados por vírgula nesta exata ordem:\n\n"
            "<b>1️⃣ Frequência:</b> Disparos por hora efetuados pelo bot.\n"
            "<b>2️⃣ Repetições:</b> Blocos de texto contidos na mensagem longa.\n"
            "<b>3️⃣ Réplicas:</b> Mensagens disparadas seguidas na mesma rajada.\n\n"
            f"<i>Exemplo com a sua configuração atual:</i>\n<code>{freq_atual}, {rep_atual}, {repl_atual}</code>"
        )
        await message.answer(texto_explicativo, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacaoViral.aguardando_valores_unificados)
    else:
        alvos = dados.get("alvos", [])
        if not alvos:
            await message.answer("Não há alvos para editar. Adicione um primeiro.")
            await gerenciar_divulgacao_viral(message, state)
            return
        
        texto = "Qual alvo deseja personalizar? Digite o <b>NÚMERO</b> correspondente da lista abaixo:\n\n"
        for i, alvo in enumerate(alvos, 1):
            texto += f"{i}. {alvo}\n"
        await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacaoViral.aguardando_selecao_alvo)

@dp.message(ConfigDivulgacaoViral.aguardando_selecao_alvo)
async def selecionar_alvo_edicao_viral(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o NÚMERO.", reply_markup=teclado_cancelar)
        return
    indice = int(message.text) - 1
    dados = ler_alvos_divulgacao_viral()
    alvos = dados.get("alvos", [])
    
    if 0 <= indice < len(alvos):
        alvo_selecionado = alvos[indice]
        await state.update_data(alvo_em_edicao=alvo_selecionado)
        
        config_alvos = dados.get("config_alvos", {})
        conf_alvo = config_alvos.get(alvo_selecionado, {})
        
        freq_atual = conf_alvo.get("frequencia", dados.get("frequencia_por_hora", 0))
        rep_atual = conf_alvo.get("repeticoes", dados.get("repeticoes_internas", 6))
        repl_atual = conf_alvo.get("replicas", dados.get("replicas_mensagem", 5))
        
        texto_explicativo = (
            f"🎯 <b>Edição do Alvo (Viral):</b> {alvo_selecionado}\n\n"
            "Envie os três valores juntos separados por vírgula nesta exata ordem:\n\n"
            "<b>1️⃣ Frequência:</b> Disparos por hora efetuados pelo bot.\n"
            "<b>2️⃣ Repetições:</b> Blocos de texto contidos na mensagem longa.\n"
            "<b>3️⃣ Réplicas:</b> Mensagens disparadas seguidas na mesma rajada.\n\n"
            f"<i>Exemplo com a sua configuração atual:</i>\n<code>{freq_atual}, {rep_atual}, {repl_atual}</code>"
        )
        await message.answer(texto_explicativo, reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(ConfigDivulgacaoViral.aguardando_valores_unificados)
    else:
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(ConfigDivulgacaoViral.aguardando_valores_unificados)
async def salvar_valores_unificados_viral(message: types.Message, state: FSMContext):
    """Grava frequência, repetições e réplicas do Viral (global ou do alvo)."""
    import re
    match = re.match(r"^(\d+)\s*,\s*(\d+)\s*,\s*(\d+)$", message.text.strip())
    
    if not match:
        await message.answer(await aviso_valores_spam(state, ler_alvos_divulgacao_viral()), reply_markup=teclado_cancelar)
        return
        
    freq, rep, repl = map(int, match.groups())
    
    data = await state.get_data()
    is_global = data.get("edicao_global")
    alvo = data.get("alvo_em_edicao")
    
    dados = ler_alvos_divulgacao_viral()
    if "config_alvos" not in dados:
        dados["config_alvos"] = {}
        
    if is_global:
        dados["frequencia_por_hora"] = freq
        dados["repeticoes_internas"] = rep
        dados["replicas_mensagem"] = repl
        msg_final = f"✅ <b>Padrão Global (Viral) atualizado!</b>\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"
    else:
        if alvo not in dados["config_alvos"]:
            dados["config_alvos"][alvo] = {}
        dados["config_alvos"][alvo]["frequencia"] = freq
        dados["config_alvos"][alvo]["repeticoes"] = rep
        dados["config_alvos"][alvo]["replicas"] = repl
        msg_final = f"✅ <b>Alvo personalizado (Viral) atualizado!</b>\nAlvo: {alvo}\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"
        
    salvar_alvos_divulgacao_viral(dados)
    logger.info(f"⚙️ Configuração Viral salva. Global: {is_global} | Freq: {freq}, Rep: {rep}, Repl: {repl}")
    
    await message.answer(msg_final, parse_mode="HTML")
    await gerenciar_divulgacao_viral(message, state)

@dp.message(ConfigDivulgacaoViral.menu_principal, F.text == "Forçar Disparo Viral 🚀")
async def acionar_disparo_imediato_viral(message: types.Message):
    """Marca forcar_disparo do Viral; o userbot vê e dispara a rajada."""
    dados = ler_alvos_divulgacao_viral()
    if dados.get("pausado", False):
        await message.answer("⚠️ <b>Ação Bloqueada:</b> O SPAM Viral está <b>PAUSADO</b>. Retome-o antes de tentar disparos manuais.", parse_mode="HTML")
        return
        
    dados["forcar_disparo"] = True
    salvar_alvos_divulgacao_viral(dados)
    logger.info("🚀 Comando de disparo forçado enviado para o JSON do Viral.")
    await message.answer("🚀 <b>Disparo Imediato Viral Acionado!</b>\nO Userbot detectará o comando e enviará a rajada de convites.", parse_mode="HTML")

# --- SPAM por escopo (Grupo Público e Central de Achadinhos) ---
# Os mesmos handlers atendem os dois; o escopo aberto fica no FSM (escopo_div).
# Outro painel é só mais uma entrada no dicionário. Padrão conservador: 1
# mensagem, 1 repetição, 1x por hora, começando pausado.
ESCOPOS_DIVULGACAO_PAINEL = {
    "publico": {
        "rotulo": "Grupo Público",
        "chave": "alvos_divulgacao_publico",
        "link": LINK_GRUPO_PUBLICO,
        "voltar": "Voltar às Automações do Público 🔙",
    },
    "achadinhos": {
        "rotulo": "Central de Achadinhos",
        "chave": "alvos_divulgacao_achadinhos",
        "link": LINK_CANAL_ACHADINHOS,
        "voltar": "Voltar ao Gerador de Achadinhos 🔙",
    },
}

def ler_alvos_divulgacao_escopo(escopo):
    """Config do SPAM do escopo; completa as chaves que faltarem com o padrão."""
    conf = ESCOPOS_DIVULGACAO_PAINEL[escopo]
    padrao = {"alvos": [], "frequencia_por_hora": 1, "pausado": True,
              "forcar_disparo": False, "repeticoes_internas": 1, "replicas_mensagem": 1}
    dados = db.ler_config(conf["chave"], padrao)

    houve_alteracao = False
    for chave, valor in padrao.items():
        if chave not in dados:
            dados[chave] = valor
            houve_alteracao = True
    if houve_alteracao:
        db.salvar_config(conf["chave"], dados)
    return dados

def salvar_alvos_divulgacao_escopo(escopo, dados):
    db.salvar_config(ESCOPOS_DIVULGACAO_PAINEL[escopo]["chave"], dados)

async def _escopo_div_atual(state: FSMContext):
    """Lê do FSM qual painel está aberto. Cai no público se algo se perder."""
    dados = await state.get_data()
    escopo = dados.get("escopo_div")
    return escopo if escopo in ESCOPOS_DIVULGACAO_PAINEL else "publico"

async def renderizar_painel_divulgacao(message: types.Message, state: FSMContext, escopo: str):
    """Painel do SPAM do escopo: link divulgado, padrão, volume e alvos."""
    conf = ESCOPOS_DIVULGACAO_PAINEL[escopo]
    dados = ler_alvos_divulgacao_escopo(escopo)
    alvos = dados.get("alvos", [])
    freq_g = dados.get("frequencia_por_hora", 1)
    rep_int_g = dados.get("repeticoes_internas", 1)
    rep_msg_g = dados.get("replicas_mensagem", 1)
    status_pausa = "⏸️ Pausado" if dados.get("pausado") else "▶️ Rodando"
    config_alvos = dados.get("config_alvos", {})
    sem_acesso = alvos_sem_acesso.ler()

    # Volume por disparo = réplicas x repetições, mostrado na tela.
    volume = rep_msg_g * rep_int_g

    texto = f"📢 <b>SPAM · {conf['rotulo']}</b> [{status_pausa}]\n\n"
    texto += f"🔗 Divulga: <code>{conf['link']}</code>\n\n"
    texto += "🌍 <b>Padrão Global:</b>\n"
    texto += f"Frequência: {freq_g}x/hora\nRepetições no Texto: {rep_int_g}x\nRéplicas por Disparo: {rep_msg_g}x\n"
    texto += f"📊 <b>Volume:</b> {volume} anúncio(s) por disparo · {volume * freq_g}/hora por grupo\n\n"
    texto += "🎯 <b>Alvos Ativos:</b>\n"

    if alvos:
        for i, alvo in enumerate(alvos, 1):
            c = config_alvos.get(alvo, {})
            f_a = c.get("frequencia", freq_g)
            ri_a = c.get("repeticoes", rep_int_g)
            rm_a = c.get("replicas", rep_msg_g)
            marcador = " (Personalizado)" if c else ""
            texto += f"{i}. {alvo}{marcador}\n"
            texto += f"   └ Freq: {f_a}/h | Rep: {ri_a}x | Rép: {rm_a}x\n"
            texto += linha_sem_acesso(alvo, sem_acesso)
    else:
        texto += "Nenhum alvo cadastrado no momento.\n"

    texto_botao_pausa = "Retomar Divulgação ▶️" if dados.get("pausado") else "Pausar Divulgação ⏸️"
    teclado = montar_teclado([
        [KeyboardButton(text="Adicionar Alvo SPAM ➕"), KeyboardButton(text="Excluir Alvo SPAM 🗑️")],
        [KeyboardButton(text="Editar Configs SPAM ⚙️"), KeyboardButton(text="Forçar Disparo SPAM 🚀")],
        [KeyboardButton(text=texto_botao_pausa), KeyboardButton(text=conf["voltar"])]
    ])

    await message.answer(texto, parse_mode="HTML", reply_markup=teclado)
    await oferecer_reativacao(message, alvos, sem_acesso)
    await state.set_state(ConfigDivulgacaoEscopo.menu_principal)
    await state.update_data(escopo_div=escopo)

# Entradas: um handler por escopo
@dp.message(F.text == "SPAM do Público 📢", StateFilter("*"))
async def abrir_spam_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("📢 Acessando SPAM do Grupo Público.")
    await state.clear()
    await renderizar_painel_divulgacao(message, state, "publico")

@dp.message(F.text == "SPAM do Achadinhos 📢", StateFilter("*"))
async def abrir_spam_achadinhos(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("📢 Acessando SPAM da Central de Achadinhos.")
    await state.clear()
    await renderizar_painel_divulgacao(message, state, "achadinhos")

# --- Adicionar alvo ---
@dp.message(ConfigDivulgacaoEscopo.menu_principal, F.text == "Adicionar Alvo SPAM ➕")
async def pedir_alvo_div(message: types.Message, state: FSMContext):
    await message.answer(
        "Envie os links ou IDs dos grupos separados por vírgula.\n"
        "Exemplo: <code>https://t.me/grupo1, -1009999999</code>",
        reply_markup=teclado_cancelar, parse_mode="HTML"
    )
    await state.set_state(ConfigDivulgacaoEscopo.aguardando_alvos)

@dp.message(ConfigDivulgacaoEscopo.aguardando_alvos)
async def salvar_alvo_div(message: types.Message, state: FSMContext):
    escopo = await _escopo_div_atual(state)
    entradas = [a.strip() for a in message.text.split(",") if a.strip()]
    if not entradas:
        await message.answer("Nenhum alvo detectado. Tente novamente:", reply_markup=teclado_cancelar)
        return

    # Mesma validação do Viral: cru, o alvo falhava no Telethon sem dizer o motivo.
    novos_alvos, recusados = [], []
    for entrada in entradas:
        ok, alvo_formatado, nome = await validar_e_formatar_alvo(bot, entrada)
        if ok:
            novos_alvos.append(alvo_formatado)
        else:
            recusados.append(entrada)

    if recusados:
        await message.answer(
            "⚠️ Não consegui validar:\n" + "\n".join(f"• <code>{r}</code>" for r in recusados) +
            "\n\n<i>Use o ID numérico, o link t.me ou a URL do Telegram Web. "
            "Para grupos privados, a conta do userbot precisa estar dentro.</i>",
            parse_mode="HTML"
        )

    if not novos_alvos:
        await message.answer("Nenhum alvo válido. Tente novamente:", reply_markup=teclado_cancelar)
        return

    dados = ler_alvos_divulgacao_escopo(escopo)
    dados["alvos"].extend(novos_alvos)
    dados["alvos"] = list(dict.fromkeys(dados["alvos"]))
    salvar_alvos_divulgacao_escopo(escopo, dados)

    logger.info(f"✅ [SPAM/{escopo}] Novos alvos: {novos_alvos}")
    await message.answer("Alvos adicionados com sucesso!")
    await renderizar_painel_divulgacao(message, state, escopo)

# --- Excluir alvo ---
@dp.message(ConfigDivulgacaoEscopo.menu_principal, F.text == "Excluir Alvo SPAM 🗑️")
async def pedir_exclusao_div(message: types.Message, state: FSMContext):
    escopo = await _escopo_div_atual(state)
    alvos = ler_alvos_divulgacao_escopo(escopo).get("alvos", [])
    if not alvos:
        await message.answer("Não há alvos cadastrados para excluir.")
        await renderizar_painel_divulgacao(message, state, escopo)
        return

    texto = "Qual alvo deseja excluir? Digite o <b>NÚMERO</b> correspondente:\n\n"
    for i, alvo in enumerate(alvos, 1):
        texto += f"{i}. {alvo}\n"
    await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacaoEscopo.aguardando_exclusao_alvo)

@dp.message(ConfigDivulgacaoEscopo.aguardando_exclusao_alvo)
async def processar_exclusao_div(message: types.Message, state: FSMContext):
    escopo = await _escopo_div_atual(state)
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas o NÚMERO do alvo.", reply_markup=teclado_cancelar)
        return

    indice = int(message.text) - 1
    dados = ler_alvos_divulgacao_escopo(escopo)
    alvos = dados.get("alvos", [])

    if 0 <= indice < len(alvos):
        removido = alvos.pop(indice)
        dados["alvos"] = alvos
        dados.get("config_alvos", {}).pop(removido, None)
        salvar_alvos_divulgacao_escopo(escopo, dados)
        logger.info(f"🗑️ [SPAM/{escopo}] Alvo removido: {removido}")
        await message.answer(f"Alvo '{removido}' excluído com sucesso!")
        await renderizar_painel_divulgacao(message, state, escopo)
    else:
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)

# --- Editar configurações ---
@dp.message(ConfigDivulgacaoEscopo.menu_principal, F.text == "Editar Configs SPAM ⚙️")
async def iniciar_edicao_div(message: types.Message, state: FSMContext):
    await message.answer("Deseja editar o Padrão Global ou configurar um Alvo Específico?", reply_markup=teclado_tipo_edicao)
    await state.set_state(ConfigDivulgacaoEscopo.aguardando_tipo_edicao)

@dp.message(ConfigDivulgacaoEscopo.aguardando_tipo_edicao, F.text.in_(["Global 🌍", "Por Alvo 🎯"]))
async def selecionar_tipo_edicao_div(message: types.Message, state: FSMContext):
    escopo = await _escopo_div_atual(state)
    is_global = message.text == "Global 🌍"
    await state.update_data(edicao_global=is_global)

    if is_global:
        freq, rep, repl = valores_spam_de_agora(ler_alvos_divulgacao_escopo(escopo))
        await message.answer(
            "Envie os três números separados por vírgula:\n"
            "<b>Frequência/hora, Repetições no texto, Réplicas por disparo</b>\n\n"
            f"<i>Exemplo com a sua configuração atual:</i>\n<code>{freq}, {rep}, {repl}</code>",
            reply_markup=teclado_cancelar, parse_mode="HTML"
        )
        await state.set_state(ConfigDivulgacaoEscopo.aguardando_valores_unificados)
        return

    alvos = ler_alvos_divulgacao_escopo(escopo).get("alvos", [])
    if not alvos:
        await message.answer("Não há alvos cadastrados ainda.")
        await renderizar_painel_divulgacao(message, state, escopo)
        return

    texto = "Qual alvo deseja configurar? Digite o <b>NÚMERO</b>:\n\n"
    for i, alvo in enumerate(alvos, 1):
        texto += f"{i}. {alvo}\n"
    await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(ConfigDivulgacaoEscopo.aguardando_selecao_alvo)

@dp.message(ConfigDivulgacaoEscopo.aguardando_selecao_alvo)
async def selecionar_alvo_edicao_div(message: types.Message, state: FSMContext):
    escopo = await _escopo_div_atual(state)
    if not message.text.isdigit():
        await message.answer("Digite apenas o NÚMERO do alvo.", reply_markup=teclado_cancelar)
        return

    indice = int(message.text) - 1
    alvos = ler_alvos_divulgacao_escopo(escopo).get("alvos", [])
    if not (0 <= indice < len(alvos)):
        await message.answer("Número inválido. Tente novamente:", reply_markup=teclado_cancelar)
        return

    await state.update_data(alvo_em_edicao=alvos[indice])
    freq, rep, repl = valores_spam_de_agora(ler_alvos_divulgacao_escopo(escopo), alvos[indice])
    await message.answer(
        f"Configurando <code>{alvos[indice]}</code>.\n\n"
        "Envie os três números separados por vírgula:\n"
        "<b>Frequência/hora, Repetições no texto, Réplicas por disparo</b>\n\n"
        f"<i>Exemplo com a configuração atual dele:</i>\n<code>{freq}, {rep}, {repl}</code>",
        reply_markup=teclado_cancelar, parse_mode="HTML"
    )
    await state.set_state(ConfigDivulgacaoEscopo.aguardando_valores_unificados)

@dp.message(ConfigDivulgacaoEscopo.aguardando_valores_unificados)
async def salvar_valores_div(message: types.Message, state: FSMContext):
    """Grava os três valores; avisa quando o volume passa de 6 anúncios por disparo."""
    escopo = await _escopo_div_atual(state)
    match = re.match(r"^(\d+)\s*,\s*(\d+)\s*,\s*(\d+)$", message.text.strip())
    if not match:
        await message.answer(await aviso_valores_spam(state, ler_alvos_divulgacao_escopo(escopo)), reply_markup=teclado_cancelar)
        return

    freq, rep, repl = map(int, match.groups())
    info = await state.get_data()
    is_global = info.get("edicao_global")
    alvo = info.get("alvo_em_edicao")
    rotulo = ESCOPOS_DIVULGACAO_PAINEL[escopo]["rotulo"]

    dados = ler_alvos_divulgacao_escopo(escopo)
    if "config_alvos" not in dados:
        dados["config_alvos"] = {}

    if is_global:
        dados["frequencia_por_hora"] = freq
        dados["repeticoes_internas"] = rep
        dados["replicas_mensagem"] = repl
        msg_final = f"✅ <b>Padrão Global ({rotulo}) atualizado!</b>\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"
    else:
        dados["config_alvos"].setdefault(alvo, {})
        dados["config_alvos"][alvo]["frequencia"] = freq
        dados["config_alvos"][alvo]["repeticoes"] = rep
        dados["config_alvos"][alvo]["replicas"] = repl
        msg_final = f"✅ <b>Alvo personalizado ({rotulo}) atualizado!</b>\nAlvo: {alvo}\nFrequência: {freq}x/h | Repetições: {rep}x | Réplicas: {repl}x"

    volume = repl * rep
    if volume > 6:
        msg_final += (f"\n\n⚠️ <b>Atenção:</b> isso são <b>{volume} anúncios por disparo</b> "
                      f"({volume * freq}/hora por grupo). Volume alto é o gatilho clássico "
                      f"de PeerFloodError na sessão do userbot.")

    salvar_alvos_divulgacao_escopo(escopo, dados)
    logger.info(f"⚙️ [SPAM/{escopo}] Config salva. Global: {is_global} | {freq},{rep},{repl}")

    await message.answer(msg_final, parse_mode="HTML")
    await renderizar_painel_divulgacao(message, state, escopo)

# --- Pausar / retomar ---
@dp.message(ConfigDivulgacaoEscopo.menu_principal, F.text.in_(["Pausar Divulgação ⏸️", "Retomar Divulgação ▶️"]))
async def alternar_pausa_div(message: types.Message, state: FSMContext):
    """Pausa ou retoma o SPAM do escopo (sem confirmação)."""
    escopo = await _escopo_div_atual(state)
    dados = ler_alvos_divulgacao_escopo(escopo)
    dados["pausado"] = not dados.get("pausado", False)
    salvar_alvos_divulgacao_escopo(escopo, dados)
    estado_txt = "PAUSADA" if dados["pausado"] else "RETOMADA"
    logger.info(f"⏯️ [SPAM/{escopo}] Divulgação {estado_txt}.")
    await message.answer(f"✅ Divulgação <b>{estado_txt}</b>.", parse_mode="HTML")
    await renderizar_painel_divulgacao(message, state, escopo)

# --- Disparo manual ---
@dp.message(ConfigDivulgacaoEscopo.menu_principal, F.text == "Forçar Disparo SPAM 🚀")
async def acionar_disparo_div(message: types.Message, state: FSMContext):
    """Marca forcar_disparo do escopo; o userbot vê em até 5 s."""
    escopo = await _escopo_div_atual(state)
    dados = ler_alvos_divulgacao_escopo(escopo)
    if dados.get("pausado", False):
        await message.answer("⚠️ <b>Ação Bloqueada:</b> esta divulgação está <b>PAUSADA</b>. Retome-a antes de disparos manuais.", parse_mode="HTML")
        return
    if not dados.get("alvos"):
        await message.answer("⚠️ Nenhum alvo cadastrado. Adicione ao menos um grupo antes.")
        return

    dados["forcar_disparo"] = True
    salvar_alvos_divulgacao_escopo(escopo, dados)
    logger.info(f"🚀 [SPAM/{escopo}] Disparo forçado gravado no banco.")
    await message.answer("🚀 <b>Disparo Imediato Acionado!</b>\nO Userbot detecta o comando em até 5 segundos.", parse_mode="HTML")

# --- Central de Automações do Grupo Público ---
# Como a do Espião: status do SPAM (fora do grupo) e das rotinas (dentro dele).
@dp.message(F.text == "⚙️ Automações do Grupo Público\u200b", StateFilter("*"))
async def menu_automacoes_publico(message: types.Message, state: FSMContext):
    """Central de Automações do Grupo Público."""
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("⚙️ Acessando Central de Automações do Grupo Público.")

    status_spam = "🔴 PAUSADO" if ler_alvos_divulgacao_escopo("publico").get("pausado", False) else "🟢 ATIVO"
    status_rotina = "🔴 PAUSADAS" if ler_config_rotina().get("pausado_publico", False) else "🟢 ATIVAS"

    texto = (
        "⚙️ <b>Central de Automações do Grupo Público</b>\n\n"
        "📊 <b>Status Atual das Automações:</b>\n"
        f"📢 SPAM do Público: {status_spam}\n"
        f"⏰ Rotinas do Público: {status_rotina}\n\n"
        "<i>SPAM divulga o grupo em OUTROS grupos. Rotinas postam DENTRO do grupo.</i>\n\n"
        "Escolha o módulo que deseja configurar abaixo:"
    )
    await message.answer(texto, reply_markup=teclado_automacoes_publico, parse_mode="HTML")

@dp.message(F.text == "Rotinas do Público ⏰", StateFilter("*"))
async def abrir_rotinas_publico(message: types.Message, state: FSMContext):
    """Abre o painel de rotinas do Público pela Central."""
    if message.from_user.id != ADMIN_ID: return
    await gerenciar_rotina_publico(message, state)

@dp.message(F.text == "Voltar às Automações do Público 🔙", StateFilter("*"))
async def voltar_para_automacoes_publico(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando à Central de Automações do Grupo Público.")
    await state.clear()
    await menu_automacoes_publico(message, state)

@dp.message(F.text == "Voltar ao Gerador de Achadinhos 🔙", StateFilter("*"))
async def voltar_para_painel_achadinhos(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: return
    logger.info("🔙 Retornando ao Painel do Gerador de Achadinhos.")
    await state.clear()
    await painel_achadinhos(message, state)


# --- Mensagens de rotina do canal principal ---
@dp.message(F.text == "Mensagens de Rotina ⏰")
async def gerenciar_rotina(message: types.Message, state: FSMContext):
    """Painel de rotinas do canal principal: janela e disparos por dia de cada uma."""
    if message.from_user.id != ADMIN_ID: return
    dados = ler_config_rotina()
    texto = "⏰ <b>Configuração de Janelas e Frequência</b>\n\n"
    
    nomes_amigaveis = {
        "bom_dia": "Bom Dia ☀️",
        "boa_noite": "Boa Noite 🌙",
        "incentivo": "Incentivo 🔥",
        "link_grupo": "Convite do Grupo 🔗",
        "promo_viral": "Convite do Grupo Viral 🚀",
        "promo_publico": "Promo Público 🗣️",
        "promo_achadinhos": "Achadinhos VIP 🛍️",
        "isca_cupons": "Isca de Cupons 🎟️"
    }
    
    ordem_exibicao = ["bom_dia", "incentivo", "link_grupo", "promo_viral", "promo_publico",
                      "promo_achadinhos", "isca_cupons", "boa_noite"]
    
    for tipo in ordem_exibicao:
        if tipo in dados:
            config = dados[tipo]
            nome_exibicao = nomes_amigaveis.get(tipo, tipo.replace("_", " ").title())
            texto += f"🔹 <b>{nome_exibicao}</b>\n"
            texto += f"   Janela de Sorteio: {config['inicio']}h às {config['fim']}h\n"
            texto += f"   Disparos por Dia: {config['frequencia']}x\n\n"
        
    texto += linha_do_link_da_isca("isca_cupons")
    texto_botao_pausa = "Retomar Rotinas ▶️" if dados.get("pausado") else "Pausar Rotinas ⏸️"
    teclado_dinamico_rotina = montar_teclado([
        [KeyboardButton(text="Editar Rotinas ✏️"), KeyboardButton(text="Disparos Manuais 🚀")],
        [KeyboardButton(text=texto_botao_pausa), KeyboardButton(text="Voltar às Configs 🔙")]
    ])
    
    texto += "Selecione o que deseja gerir abaixo:"
    await message.answer(texto, reply_markup=teclado_dinamico_rotina, parse_mode="HTML")
    await state.update_data(menu_origem="principal")
    await state.set_state(ConfigRotina.menu_principal)

# Cada botão "Editar ..." dos 3 canais e a rotina que ele edita.
TIPOS_DOS_BOTOES_DE_EDITAR = {
    "Editar Bom Dia ☀️": "bom_dia",
    "Editar Boa Noite 🌙": "boa_noite",
    "Editar Incentivo 🔥": "incentivo",
    "Editar Convite 🔗": "link_grupo",
    "Editar Convite Viral 🚀": "promo_viral",
    "Editar Promo Público 🗣️": "promo_publico",
    "Editar Convite Afiliados 🚀": "promo_principal",
    "Editar Convite do Grupo 🔗": "link_grupo_viral",
    "Editar Promo Público 👥": "promo_publico_viral",
    "Editar Convite (Próprio) 🔗": "link_grupo_publico",
    "Editar Promo Principal 🌟": "promo_principal_publico",
    "Editar Promo Viral 💥": "promo_viral_publico",
    "Editar Achadinhos 🛍️": "promo_achadinhos",
    "Editar Achadinhos 🛒": "promo_achadinhos_viral",
    "Editar Achadinhos 🏪": "promo_achadinhos_publico",
    "Editar Isca de Cupons 🎟️": "isca_cupons",
    "Editar Isca de Cupons 🎫": "isca_cupons_viral",
    "Editar Isca de Cupons 🏷️": "isca_cupons_publico"
}


@dp.message(ConfigRotina.menu_principal, F.text.in_(list(TIPOS_DOS_BOTOES_DE_EDITAR)))
async def pedir_horario_rotina(message: types.Message, state: FSMContext):
    """Pede a janela (e a quantidade, se não for Bom Dia/Boa Noite) da rotina escolhida."""
    logger.info(f"✏️ Iniciando edição da rotina: {message.text}")
    logger.info(f"✏️ Processando edição da rotina selecionada: {message.text}")
    tipo = TIPOS_DOS_BOTOES_DE_EDITAR[message.text]
    logger.info(f"✅ Sucesso: Botão mapeado internamente para a chave '{tipo}'.")
    
    dados_atuais = ler_config_rotina()
    config_atual = dados_atuais.get(tipo, {"inicio": 6, "fim": 9, "frequencia": 1})
    inicio_ex = config_atual["inicio"]
    fim_ex = config_atual["fim"]
    freq_ex = config_atual["frequencia"]
    
    if tipo in ["bom_dia", "boa_noite"]:
        await message.answer(
            f"Vamos configurar a janela de sorteio para <b>{message.text}</b>.\n"
            "Atenção: A quantidade de envios para esta rotina é fixada em 1x ao dia.\n\n"
            "Envie os dados no seguinte formato: <code>HoraInicio-HoraFim</code>\n\n"
            f"Exemplo atualizado com a sua configuração:\n<code>{inicio_ex}-{fim_ex}</code>",
            reply_markup=teclado_cancelar,
            parse_mode="HTML"
        )
    else:
        await message.answer(
            f"Vamos configurar a janela de sorteio e a quantidade de envios para <b>{message.text}</b>.\n\n"
            "Envie os dados no seguinte formato: <code>HoraInicio-HoraFim, Quantidade</code>\n\n"
            f"Exemplo atualizado com a sua configuração:\n<code>{inicio_ex}-{fim_ex}, {freq_ex}</code>",
            reply_markup=teclado_cancelar,
            parse_mode="HTML"
        )
    await state.update_data(tipo_edicao=tipo)
    await state.set_state(ConfigRotina.aguardando_novo_horario)

@dp.message(ConfigRotina.aguardando_novo_horario)
async def salvar_horario_rotina(message: types.Message, state: FSMContext):
    """Valida e grava a janela da rotina e refaz a grade de hoje do canal dela."""
    import re
    data = await state.get_data()
    tipo = data['tipo_edicao']
    
    if tipo in ["bom_dia", "boa_noite"]:
        # Bom Dia e Boa Noite: só a janela; saem 1x por dia
        match = re.match(r"^(\d{1,2})-(\d{1,2})$", message.text.strip())
        if not match:
            atual = ler_config_rotina().get(tipo, {"inicio": 6, "fim": 9, "frequencia": 1})
            await message.answer(f"Formato inválido! Use o formato exato como no exemplo: {atual['inicio']}-{atual['fim']}",
                                 reply_markup=teclado_cancelar)
            return
        
        inicio, fim = map(int, match.groups())
        freq = 1
    else:
        # Demais rotinas: janela e quantidade por dia
        match = re.match(r"^(\d{1,2})-(\d{1,2}),\s*(\d+)$", message.text.strip())
        if not match:
            atual = ler_config_rotina().get(tipo, {"inicio": 10, "fim": 20, "frequencia": 3})
            await message.answer("Formato inválido! Use o formato exato como no exemplo: "
                                 f"{atual['inicio']}-{atual['fim']}, {atual['frequencia']}", reply_markup=teclado_cancelar)
            return
            
        inicio, fim, freq = map(int, match.groups())
    
    if inicio >= fim or inicio < 0 or fim > 23 or freq < 1:
        await message.answer("Valores inválidos! A hora de início deve ser menor que a do fim (entre 0 e 23) e a quantidade mínima é 1.", reply_markup=teclado_cancelar)
        return
        
    dados = ler_config_rotina()
    dados[tipo] = {"inicio": inicio, "fim": fim, "frequencia": freq}
    salvar_config_rotina(dados)
    
    logger.info(f"✅ Configuração de {tipo} atualizada: {inicio}h até {fim}h, {freq}x ao dia.")
    
    # Sorteia de novo já hoje, só no canal da rotina editada
    origem = data.get("menu_origem")

    if origem == "espiao":
        agendar_tarefas_diarias(escopo="viral")
        texto_ok = "✅ Configuração salva! Os novos horários do Canal Viral já foram sorteados e agendados para hoje."
    elif origem == "publico":
        agendar_tarefas_diarias(escopo="publico")
        texto_ok = "✅ Configuração salva! Os novos horários do Grupo Público já foram sorteados e agendados para hoje."
    else:
        origem = "principal"
        agendar_tarefas_diarias(escopo="principal")
        texto_ok = "✅ Configuração salva! Os novos horários do Canal Principal já foram sorteados e agendados para hoje."

    await message.answer(texto_ok)

    # Fica no menu de rotinas para editar outra em seguida
    await state.update_data(menu_origem=origem)
    await state.set_state(ConfigRotina.menu_principal)

    # Público: mostra o painel completo de rotinas, já com o valor salvo (igual ao
    # "Voltar ao Menu Rotinas"); os outros voltam ao submenu de edição.
    if origem == "publico":
        await gerenciar_rotina_publico(message, state)
    else:
        await submenu_editar_rotinas(message, state)

@dp.message(ConfigRotina.menu_principal, F.text == BOTAO_LINK_DA_ISCA)
async def pedir_link_da_isca(message: types.Message, state: FSMContext):
    """Pede o link da página dos cupons do dia do canal deste painel, copiado do app da Shopee (P327 2 e P334 1)."""
    if message.from_user.id != ADMIN_ID: return
    tipo = ISCA_DO_PAINEL.get((await state.get_data()).get("menu_origem") or "principal", "isca_cupons")
    nome = rotinas.NOME_DO_LUGAR_DA_ISCA[tipo]
    outros = [rotinas.NOME_DO_LUGAR_DA_ISCA[outro] for outro in rotinas.LUGAR_DA_ISCA if outro != tipo]
    atual = link_da_isca(tipo)
    texto = (f"🎟️ <b>Link da página dos cupons do dia ({nome})</b>\n\n"
             "No app da Shopee: <b>Início → Cupons</b> → o botão de compartilhar no alto da página → copie o "
             "link e cole aqui.\n\n"
             f"O robô converte o link em link de afiliado, com a marca da isca do {nome}, e posta "
             f"\"{html_escape(rotinas.TEXTO_DA_ISCA)}\" com ele no {nome}, na janela da Isca de Cupons dele. "
             f"Este link vale só para o {nome}: o {outros[0]} e o {outros[1]} têm o deles, no Editar Rotinas ✏️ "
             "de cada um.\n\n"
             + (f"Link de agora: {html_escape(atual)}" if atual else "Ainda não há link guardado para ele."))
    await message.answer(texto, reply_markup=teclado_cancelar, parse_mode="HTML", disable_web_page_preview=True)
    await state.set_state(ConfigRotina.aguardando_link_da_isca)


async def guardar_o_link_da_isca(link, tipo, por):
    """
    Guarda o link da página dos cupons só para a isca do tipo (por: "painel" ou "claude") e a põe na grade de hoje do
    canal dela (os horários já marcados das outras rotinas continuam). O link convertido, para o Rafael conferir; None
    quando ele não converte em link de afiliado, e aí nada é guardado.
    """
    convertido = await api_shopee.converter_link_shopee(link, [rotinas.LUGAR_DA_ISCA[tipo], etiquetas_dos_links.CUPONS])
    if not convertido or convertido == link:
        return None
    agora = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M")

    def guardar(dados):
        novos = rotinas.com_o_link_da_isca(dados, tipo, link, agora, por)
        dados.clear()
        dados.update(novos)

    db.atualizar_config(rotinas.CHAVE_DA_ISCA, guardar)
    logger.info(f"🎟️ Link da isca de cupons do {rotinas.NOME_DO_LUGAR_DA_ISCA[tipo]} guardado ({por}).")
    agendar_tarefas_diarias(escopo=ESCOPO_DA_ISCA[tipo], manter_horarios=True)
    return convertido


@dp.message(ConfigRotina.aguardando_link_da_isca)
async def salvar_link_da_isca(message: types.Message, state: FSMContext):
    """
    Guarda o link da página dos cupons do canal deste painel e mostra o link convertido para ele conferir. O link que
    não converte não é guardado.
    """
    if message.from_user.id != ADMIN_ID: return
    link = links_shopee.primeiro_link(message.text or "", links_shopee.PADRAO_LINK_QUALQUER)
    if not link:
        await message.answer("Não achei um link da Shopee na mensagem. Cole só o link copiado do app.",
                             reply_markup=teclado_cancelar)
        return
    data = await state.get_data()
    origem = data.get("menu_origem") or "principal"
    tipo = ISCA_DO_PAINEL.get(origem, "isca_cupons")
    convertido = await guardar_o_link_da_isca(link, tipo, "painel")
    if not convertido:
        await message.answer("⚠️ O link não converteu em link de afiliado agora, e não foi guardado. Confira se é "
                             "o link da página dos cupons e mande de novo.", reply_markup=teclado_cancelar)
        return
    nome = rotinas.NOME_DO_LUGAR_DA_ISCA[tipo]
    await message.answer(f"✅ Link guardado no {nome}! Este é o link que vai no post do {nome} (toque nele para "
                         f"conferir que abre a página dos cupons):\n{convertido}\n\n"
                         f"A isca já entrou na grade de hoje do {nome}.", disable_web_page_preview=True)
    await state.update_data(menu_origem=origem)
    await state.set_state(ConfigRotina.menu_principal)
    await submenu_editar_rotinas(message, state)


async def guardar_o_link_pedido_pelo_claude():
    """
    O link da página dos cupons que o Claude mandou guardar (avisar.yml, acao=link-cupons; pedido do Rafael, 30/11/2026:
    "como se eu tivesse feito de forma manual"): guardado em cada canal do pedido pelo mesmo caminho do botão Link dos
    Cupons 🔗 (guardar_o_link_da_isca), com o aviso no privado do Rafael, com o link convertido de cada um para ele
    conferir. O pedido sai do banco antes, e um pedido nunca é guardado duas vezes.
    """
    if not db.ler_config(rotinas.CHAVE_DO_PEDIDO_DA_ISCA, None):
        return

    def tirar(dados):
        pedido = dict(dados)
        dados.clear()
        return pedido

    pedido = db.atualizar_config(rotinas.CHAVE_DO_PEDIDO_DA_ISCA, tirar) or {}
    if not pedido.get("link"):
        return
    linhas, guardados = [], 0
    lugares = [tipo for tipo in pedido.get("lugares") or list(rotinas.LUGAR_DA_ISCA) if rotinas.eh_isca(tipo)]
    for tipo in lugares:
        nome = rotinas.NOME_DO_LUGAR_DA_ISCA[tipo]
        try:
            convertido = await guardar_o_link_da_isca(str(pedido["link"]), tipo, "claude")
        except Exception as e:
            logger.error(f"❌ Link da isca de cupons do {nome} pedido pelo Claude: {type(e).__name__}")
            convertido = None
        if convertido:
            guardados += 1
            linhas.append(f"🔸 {nome}: {convertido}")
        else:
            linhas.append(f"⚠️ {nome}: o link não converteu em link de afiliado agora, e não foi guardado aqui.")
    registro_processos.registrar("bot_mestre", "link da isca pedido pelo Claude", "guardado" if guardados else "falhou",
                                 f"{guardados} de {len(lugares)} canais", ok=guardados == len(lugares))
    texto = ("✅ <b>Link dos Cupons guardado pelo Claude</b>, como pelo botão Link dos Cupons 🔗 do Editar Rotinas ✏️ "
             "de cada canal. Toque em cada link para conferir que abre a página dos cupons:\n\n"
             + "\n".join(html_escape(linha) for linha in linhas)
             + ("\n\nA isca já entrou na grade de hoje de cada um." if guardados else ""))
    try:
        await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", disable_web_page_preview=True)
    except Exception as e:
        logger.warning(f"⚠️ Aviso do link dos cupons guardado pelo Claude não saiu: {type(e).__name__}")

# --- Gerenciar Fila de Postagens (canal principal) ---
class GerenciarFilaFluxo(StatesGroup):
    menu_principal = State()
    aguardando_posicao_excluir = State()
    aguardando_confirmacao_exclusao = State()
    aguardando_posicao_editar = State()
    aguardando_nova_legenda = State()
    aguardando_posicao_reordenar = State()
    aguardando_nova_posicao = State()
    aguardando_decisao_limiar = State()  # vídeo na divisa entre dois dias: qual data?
    aguardando_confirmacao_reordenar = State()
    aguardando_data_posicao = State()
    aguardando_posicao_numeracao = State()
    aguardando_nova_numeracao = State()
    aguardando_posicao_publicar = State()
    aguardando_confirmacao_publicar = State()

teclado_gerenciar_fila = montar_teclado([
    [KeyboardButton(text="Publicar Agora 🚀")],
    [KeyboardButton(text="Excluir Vídeo 🗑️")],
    [KeyboardButton(text="Editar Numeração 🔢"), KeyboardButton(text="Mover Posição ↕️")],
    [KeyboardButton(text="Editar Legenda ✏️"), KeyboardButton(text="Voltar 🔙")]
])

@dp.message(F.text == "Gerenciar Fila 📋", StateFilter("*"))
async def menu_gerenciar_fila(message: types.Message, state: FSMContext):
    """
    Gerenciar Fila: vídeos pendentes e os postados hoje, com o lote, a previsão e a hora
    agendada, entre o Bom Dia e a Boa Noite.
    """
    if message.from_user.id != ADMIN_ID: return
    await state.clear()
    logger.info("📋 Acessando o painel de gerenciamento de fila...")
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    texto = "📋 <b>Gerenciador de Fila de Postagens</b>\n"
    texto += f"Total de vídeos agendados: <b>{len(fila)}</b>\n\n"
    
    # Bom Dia e Boa Noite de hoje: o horário agendado ou o que já saiu
    from datetime import datetime
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    
    hora_bd, hora_bn = "Não agendado", "Não agendado"
    for job in scheduler.get_jobs():
        if job.id == 'job_rotina_bom_dia_0' and getattr(job, 'next_run_time', None):
            if job.next_run_time.astimezone(fuso_horario).date() == agora.date():
                hora_bd = job.next_run_time.astimezone(fuso_horario).strftime("%H:%M")
        if job.id == 'job_rotina_boa_noite_0' and getattr(job, 'next_run_time', None):
            if job.next_run_time.astimezone(fuso_horario).date() == agora.date():
                hora_bn = job.next_run_time.astimezone(fuso_horario).strftime("%H:%M")
    
    dados_rotina = ler_config_rotina()
    data_dia_br = agora.strftime("%d/%m")
    
    if dados_rotina.get("ultimo_bom_dia") == hoje_str:
        hora_exata_bd = dados_rotina.get("hora_ultimo_bom_dia")
        hora_bd = f"{hora_exata_bd}" if hora_exata_bd else "Indisponível"
        
    if dados_rotina.get("ultimo_boa_noite") == hoje_str:
        hora_exata_bn = dados_rotina.get("hora_ultimo_boa_noite")
        hora_bn = f"{hora_exata_bn}" if hora_exata_bn else "Indisponível"
        
    texto += f"☀️ <b>Bom Dia ({data_dia_br}):</b> {hora_bd}\n"
    texto += "━━━━━━━━━━━━━━━━━━\n"
    
    if fila:
        logger.info("🔍 Lendo itens da fila para montagem do painel visual enriquecido...")
        import re
        
        dados_pausa = ler_pausa_programada()
        is_pausado = dados_pausa.get("ativa", False)
        
        imprimiu_bn = False
        
        for i, item in enumerate(fila, 1):
            legenda = item.get("legenda", "")
            data_adicao_str = item.get("data_adicao", "")
            is_postado = item.get("postado", False)
            data_postagem_str = item.get("data_postagem", "")
            
            # Só os pendentes e os postados hoje
            if is_postado and data_postagem_str != hoje_str:
                continue
            
            # Vídeo de hoje? A divisória da Boa Noite separa hoje do resto.
            is_hoje = (data_adicao_str == "2000-01-01" or (data_adicao_str and data_adicao_str <= hoje_str))
            
            if not is_hoje and not is_postado and not imprimiu_bn:
                texto += "━━━━━━━━━━━━━━━━━━\n"
                texto += f"🌙 <b>Boa Noite ({data_dia_br}):</b> {hora_bn}\n\n"
                imprimiu_bn = True
            
            # Número ("Vídeo N") e nome do item tirados da legenda
            match_video = re.search(r'(?i)Vídeo\s+\d+', legenda)
            match_item = re.search(r'📦\s*Item:\s*([^\n<]+)', legenda)
            
            nome_video = match_video.group(0).title() if match_video else "Vídeo ?"
            nome_item = match_item.group(1).strip() if match_item else "Sem descrição"
            
            logger.info(f"⚙️ Tratando segurança de string para a legenda do item {i}...")
            legenda_segura = str(legenda) if legenda is not None else ""
            
            if is_postado:
                horario_envio = item.get("horario_postagem", "Horário indisponível")
                if "[ERRO: VÍDEO PERDIDO]" in legenda_segura:
                    status_previsao_final = f"❌ <b>FALHA: Vídeo perdido às {horario_envio}</b>"
                else:
                    status_previsao_final = f"✅ <b>Postado hoje às {horario_envio}</b>"
            else:
                if data_adicao_str == "2000-01-01":
                    data_br = "Manual (Prioridade)"
                elif data_adicao_str:
                    try:
                        data_br = datetime.strptime(data_adicao_str, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except:
                        data_br = "Data desconhecida"
                else:
                    data_br = "Data desconhecida"
                    
                if is_pausado:
                    status_previsao = "Pausado 🛑"
                elif data_adicao_str == "2000-01-01" or data_adicao_str <= hoje_str:
                    status_previsao = "Hoje 🟢"
                else:
                    # Toda data futura aparece como Amanhã (a data exata está no Lote)
                    status_previsao = "Amanhã 🟡"

                # Hora exata só para os de hoje: a do job agendado
                hora_agendada_str = ""
                if status_previsao == "Hoje 🟢":
                    job_id_esperado = f"job_fila_postagem_{item.get('id')}"
                    job_encontrado = scheduler.get_job(job_id_esperado)
                    
                    if job_encontrado and getattr(job_encontrado, 'next_run_time', None):
                        hora_exata = job_encontrado.next_run_time.astimezone(fuso_horario).strftime("%H:%M")
                        hora_agendada_str = f" às {hora_exata}"
                    
                status_previsao_final = f"{status_previsao}{hora_agendada_str}"
                
            texto += f"<b>{i}. {nome_video}</b> | 📦 {nome_item}\n"
            if is_postado:
                texto += f"   └ Status: {status_previsao_final}\n\n"
            else:
                texto += f"   └ Lote (Data-Alvo): {data_br} | Previsão: {status_previsao_final}\n\n"
                
        # Sem vídeo de amanhã, a divisória da Boa Noite vai no fim
        if not imprimiu_bn:
            texto += "━━━━━━━━━━━━━━━━━━\n"
            texto += f"🌙 <b>Boa Noite ({data_dia_br}):</b> {hora_bn}\n\n"
            
        logger.info("✅ Painel visual da fila montado com metadados e fronteiras com sucesso.")
    else:
        texto += "\n<i>A sua fila está completamente vazia no momento.</i>\n\n"
        texto += "━━━━━━━━━━━━━━━━━━\n"
        texto += f"🌙 <b>Boa Noite ({data_dia_br}):</b> {hora_bn}\n\n"
        logger.info("⚠️ Fila vazia detectada ao montar o painel.")

    texto += "O que deseja fazer com a fila?"

    await message.answer(texto, reply_markup=teclado_gerenciar_fila, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.menu_principal)

@dp.message(GerenciarFilaFluxo.menu_principal, F.text == "Voltar 🔙")
async def sair_menu_fila(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Painel de Controle atualizado.", reply_markup=obter_teclado_principal())

async def aplicar_renumeracao_e_salvar(fila_ids_ordenada, message, state, numero_base=None):
    """
    Grava a ordem (prioridade) e renumera o "Vídeo N" das legendas em sequência, a partir
    de numero_base ou do menor número da lista. Depois refaz a grade do principal.
    """
    import re
    logger.info("🔄 Reorganizando prioridades e numeração no SQLite...")
    
    try:
        with db.conexao(linhas_por_nome=True) as conexao:
            cursor = conexao.cursor()

            if numero_base is not None:
                menor_numero = numero_base
            else:
                menor_numero = float('inf')
                for id_item in fila_ids_ordenada:
                    cursor.execute("SELECT legenda FROM fila_postagens WHERE id_unico = ?", (id_item,))
                    resultado = cursor.fetchone()
                    if resultado:
                        match = re.search(r'(?i)Vídeo\s+(\d+)', resultado["legenda"])
                        if match:
                            num = int(match.group(1))
                            if num < menor_numero:
                                menor_numero = num
                if menor_numero == float('inf'):
                    async with _lock_contador:
                        menor_numero = ler_contador()

            numero_atual_cascata = menor_numero

            for i, id_item in enumerate(fila_ids_ordenada):
                cursor.execute("SELECT legenda FROM fila_postagens WHERE id_unico = ?", (id_item,))
                resultado = cursor.fetchone()
                if resultado:
                    legenda_antiga = resultado["legenda"]
                    nova_legenda = re.sub(r'(?i)(Vídeo\s+)\d+', rf'\g<1>{numero_atual_cascata}', legenda_antiga, count=1)
                    nova_prioridade = i + 1

                    cursor.execute("UPDATE fila_postagens SET legenda = ?, prioridade = ? WHERE id_unico = ?", (nova_legenda, nova_prioridade, id_item))
                    numero_atual_cascata += 1


        async with _lock_contador:
            # O contador passa a ser o próximo da sequência, maior ou menor que o atual:
            # o próximo vídeo criado continua a numeração da fila.
            salvar_contador(numero_atual_cascata)
            logger.info(f"✅ Auto-correção do banco concluída. Novo contador global forçado para: {numero_atual_cascata}.")

        # Refaz a grade do principal (como o "Atualizar Rotinas") para os horários
        # seguirem a nova ordem.
        logger.info("🔄 Alteração na fila detectada. Acionando recálculo inteligente dos horários...")
        agendar_tarefas_diarias(escopo="principal")  # só o principal; Viral e Público ficam como estão

        await message.answer("✅ Operação concluída com sucesso!\n🔄 A fila e os horários foram sincronizados perfeitamente.")
        await menu_gerenciar_fila(message, state)
    except Exception as e:
        logger.error(f"❌ Erro ao organizar SQLite: {e}")
        await message.answer(f"❌ Erro interno ao salvar no banco: {e}")

@dp.message(GerenciarFilaFluxo.menu_principal, F.text.in_(["Publicar Agora 🚀", "Excluir Vídeo 🗑️", "Editar Numeração 🔢", "Mover Posição ↕️", "Editar Legenda ✏️"]))
async def trava_fila_vazia(message: types.Message, state: FSMContext):
    """Botões da fila: sem vídeo pendente, avisa e volta; senão, segue para o fluxo do botão."""
    if message.from_user.id != ADMIN_ID: return
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    videos_pendentes = [item for item in fila if not item.get("postado", False)]
    
    if not videos_pendentes:
        logger.warning(f"⚠️ Fila: Tentativa de usar '{message.text}' bloqueada (Fila vazia).")
        await message.answer(f"⚠️ <b>Ação Bloqueada:</b> A sua fila de vídeos está vazia no momento.\n\nNão há nenhum vídeo agendado para poder utilizar a função de {message.text.split(' ')[1]}.", parse_mode="HTML")
        await menu_gerenciar_fila(message, state)
        return
        
    # Há pendentes: segue para o fluxo do botão
    if message.text == "Excluir Vídeo 🗑️":
        await pedir_exclusao_fila(message, state)
    elif message.text == "Editar Legenda ✏️":
        await pedir_edicao_fila(message, state)
    elif message.text == "Mover Posição ↕️":
        await pedir_reordenar_fila(message, state)
    elif message.text == "Editar Numeração 🔢":
        await pedir_edicao_numeracao_fila(message, state)
    elif message.text == "Publicar Agora 🚀":
        await pedir_posicao_publicar(message, state)

async def pedir_exclusao_fila(message: types.Message, state: FSMContext):
    await message.answer("Digite o <b>NÚMERO</b> da posição do vídeo que deseja excluir:", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_posicao_excluir)

@dp.message(GerenciarFilaFluxo.aguardando_posicao_excluir)
async def confirmar_posicao_exclusao_fila(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    posicao = int(message.text) - 1
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        import re
        if fila[posicao].get("postado", False):
            logger.warning(f"⚠️ Fila: Tentativa de excluir vídeo já postado na posição {posicao+1} bloqueada.")
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Este vídeo já foi postado e serve apenas como histórico. Por favor, escolha outro número ou clique em Cancelar ❌.", parse_mode="HTML")
            return
            
        legenda = fila[posicao].get("legenda", "")
        if legenda:
            legenda_limpa = re.sub(r'<[^>]+>', '', legenda)
            resumo = legenda_limpa.split('\n')[0]
        else:
            resumo = "Vídeo sem descrição"
            
        await state.update_data(posicao_excluir=posicao)
        logger.info(f"🗑️ Fila: Solicitação de exclusão para posição {posicao+1} iniciada. Aguardando confirmação.")
        
        teclado_confirmacao_exclusao = montar_teclado([[KeyboardButton(text="Aprovar Exclusão ✅"), KeyboardButton(text="Cancelar ❌")]])
        
        await message.answer(f"Você selecionou o vídeo na posição <b>{posicao+1}</b>:\n📝 <i>{resumo}...</i>\n\nTem certeza de que deseja excluir este vídeo da fila?", reply_markup=teclado_confirmacao_exclusao, parse_mode="HTML")
        await state.set_state(GerenciarFilaFluxo.aguardando_confirmacao_exclusao)
    else:
        await message.answer("Número de posição inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(GerenciarFilaFluxo.aguardando_confirmacao_exclusao)
async def processar_exclusao_fila(message: types.Message, state: FSMContext):
    """
    Exclui o vídeo (e o arquivo, se nenhum outro usa) e renumera a fila a partir do menor
    número de antes.
    """
    if message.text != "Aprovar Exclusão ✅":
        await message.answer("Por favor, utilize os botões abaixo para aprovar ou cancelar a exclusão.")
        return
        
    data = await state.get_data()
    posicao = data.get("posicao_excluir")
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if posicao is not None and 0 <= posicao < len(fila):
        import re
        
        menor_numero_antes = float('inf')
        for f_item in fila:
            match = re.search(r'(?i)Vídeo\s+(\d+)', f_item.get("legenda", ""))
            if match:
                num = int(match.group(1))
                if num < menor_numero_antes:
                    menor_numero_antes = num
        if menor_numero_antes == float('inf'): menor_numero_antes = None

        item_removido = fila.pop(posicao)
        id_remover = item_removido.get("id")
        caminho_video = item_removido.get("caminho_video")
        
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("DELETE FROM fila_postagens WHERE id_unico = ?", (id_remover,))
        except Exception as e:
            logger.error(f"❌ Erro ao apagar do banco: {e}")

        if caminho_video and os.path.exists(caminho_video):
            ainda_usado = any(x.get("caminho_video") == caminho_video for x in fila)
            if not ainda_usado:
                try: os.remove(caminho_video)
                except: pass
                
        logger.info(f"🗑️ Vídeo {id_remover} apagado do banco.")
        
        fila_ids = [item["id"] for item in fila]
        await aplicar_renumeracao_e_salvar(fila_ids, message, state, numero_base=menor_numero_antes)
    else:
        await message.answer("Erro de sincronização. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

async def pedir_edicao_fila(message: types.Message, state: FSMContext):
    await message.answer("Digite o <b>NÚMERO</b> da posição do vídeo que deseja editar:", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_posicao_editar)

@dp.message(GerenciarFilaFluxo.aguardando_posicao_editar)
async def processar_posicao_editar_fila(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    posicao = int(message.text) - 1
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        if fila[posicao].get("postado", False):
            logger.warning(f"⚠️ Fila: Tentativa de editar legenda de vídeo já postado na posição {posicao+1} bloqueada.")
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Este vídeo já foi postado e serve apenas como histórico. Por favor, escolha outro número ou clique em Cancelar ❌.", parse_mode="HTML")
            return
            
        await state.update_data(posicao_edicao=posicao)
        legenda_atual = fila[posicao].get("legenda", "")
        
        await message.answer(f"Aqui está a legenda atual para copiar e editar:\n\n<code>{legenda_atual}</code>\n\nEnvie agora a <b>NOVA LEGENDA COMPLETA</b>:", parse_mode="HTML", reply_markup=teclado_cancelar)
        await state.set_state(GerenciarFilaFluxo.aguardando_nova_legenda)
    else:
        await message.answer("Número de posição inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(GerenciarFilaFluxo.aguardando_nova_legenda)
async def salvar_nova_legenda_fila(message: types.Message, state: FSMContext):
    """Grava a legenda nova (com a formatação do Telegram)."""
    data = await state.get_data()
    posicao = data.get("posicao_edicao")
    nova_legenda = message.html_text 
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        id_item = fila[posicao]["id"]
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("UPDATE fila_postagens SET legenda = ? WHERE id_unico = ?", (nova_legenda, id_item))
            logger.info(f"✏️ Fila: Legenda do vídeo {id_item} atualizada no SQLite.")
        except Exception as e:
            logger.error(f"❌ Erro ao editar legenda: {e}")
            
        await message.answer("✅ Legenda atualizada com sucesso direto no banco de dados!")
        await menu_gerenciar_fila(message, state)
    else:
        await message.answer("Erro de sincronização. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

async def pedir_reordenar_fila(message: types.Message, state: FSMContext):
    """Mover Posição: pede a posição do vídeo; com 1 pendente, vai direto para a data."""
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    indices_pendentes = [i for i, item in enumerate(fila) if not item.get("postado", False)]
    
    # Só 1 pendente: não há posição para escolher, só a data
    if len(indices_pendentes) == 1:
        posicao_unica = indices_pendentes[0]
        await state.update_data(posicao_origem=posicao_unica, nova_posicao=posicao_unica)
        
        agora = datetime.now(fuso_horario)
        hoje_str = agora.strftime("%Y-%m-%d")
        
        dados_rotina = ler_config_rotina()
        expediente_encerrado = dados_rotina.get("ultimo_boa_noite") == hoje_str
        
        opcoes = []
        if not expediente_encerrado:
            opcoes.append("Hoje 🟢")
        opcoes.append("Amanhã 🟡")
        
        # Hoje (se a Boa Noite não saiu), amanhã e os 3 dias seguintes
        for i in range(2, 5):
            d_futuro = agora + timedelta(days=i)
            opcoes.append(f"{d_futuro.strftime('%d/%m/%Y')} 🔵")
            
        botoes = [[KeyboardButton(text=op)] for op in opcoes[:3]]
        if len(opcoes) > 3:
            botoes.append([KeyboardButton(text=op) for op in opcoes[3:]])
        botoes.append([KeyboardButton(text="Cancelar ❌")])
        
        teclado_escolha_data = montar_teclado(botoes)
        
        logger.info("↕️ Fila: Atalho acionado (Apenas 1 vídeo na fila). Pulando perguntas de posição.")
        await message.answer("Como há <b>apenas 1 vídeo pendente</b>, não é necessário escolher posições.\n\nPara quando deseja agendar este vídeo?", reply_markup=teclado_escolha_data, parse_mode="HTML")
        await state.set_state(GerenciarFilaFluxo.aguardando_data_posicao)
        return

    await message.answer("Digite o <b>NÚMERO</b> da posição atual do vídeo que deseja mover:", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_posicao_reordenar)

@dp.message(GerenciarFilaFluxo.aguardando_posicao_reordenar)
async def pedir_nova_posicao_fila(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    posicao_atual = int(message.text) - 1
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao_atual < len(fila):
        import re
        if fila[posicao_atual].get("postado", False):
            logger.warning(f"⚠️ Fila: Tentativa de mover vídeo já postado na posição {posicao_atual+1} bloqueada.")
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Este vídeo já foi postado e serve apenas como histórico. Por favor, escolha outro número ou clique em Cancelar ❌.", parse_mode="HTML")
            return
            
        legenda = fila[posicao_atual].get("legenda", "")
        if legenda:
            legenda_limpa = re.sub(r'<[^>]+>', '', legenda)
            resumo = legenda_limpa.split('\n')[0]
        else:
            resumo = "Vídeo sem descrição"
            
        await state.update_data(posicao_origem=posicao_atual)
        logger.info(f"↕️ Fila: Posição de origem {posicao_atual+1} selecionada para mover.")
        await message.answer(f"O vídeo selecionado na posição <b>{posicao_atual+1}</b> é:\n📝 <i>{resumo}...</i>\n\nPara qual posição deseja enviá-lo? (Ex: 1 para o topo)", reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(GerenciarFilaFluxo.aguardando_nova_posicao)
    else:
        await message.answer("Número de posição inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(GerenciarFilaFluxo.aguardando_nova_posicao)
async def salvar_nova_posicao_fila(message: types.Message, state: FSMContext):
    """
    Calcula a data do vídeo na posição nova pelos vizinhos; na divisa entre dois dias,
    pergunta.
    """
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    nova_posicao = int(message.text) - 1
    data = await state.get_data()
    posicao_origem = data.get("posicao_origem")

    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao_origem < len(fila):
        # Não pode ocupar o lugar de um vídeo já postado
        if 0 <= nova_posicao < len(fila) and fila[nova_posicao].get("postado", False):
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Você não pode mover um vídeo pendente para o lugar de um vídeo que já foi postado.\n\nEscolha uma posição livre abaixo dos postados:", parse_mode="HTML")
            return

        if nova_posicao < 0: nova_posicao = 0
        
        await state.update_data(nova_posicao=nova_posicao)
        
        # 1. Tira o vídeo da posição atual (numa cópia da fila)
        fila_simulada = fila.copy()
        item_movido = fila_simulada.pop(posicao_origem)
        
        agora = datetime.now(fuso_horario)
        hoje_str = agora.strftime("%Y-%m-%d")
        amanha_str = (agora + timedelta(days=1)).strftime("%Y-%m-%d")
        
        def format_date(d_str):
            if d_str == "2000-01-01" or d_str <= hoje_str: return "Hoje 🟢"
            if d_str == amanha_str: return "Amanhã 🟡"
            try: return f"{datetime.strptime(d_str, '%Y-%m-%d').strftime('%d/%m/%Y')} 🔵"
            except: return "Data Desconhecida"
        
        # Era o único vídeo: hoje, ou amanhã se a Boa Noite já saiu
        if len(fila_simulada) == 0:
            dados_rotina = ler_config_rotina()
            expediente_encerrado = dados_rotina.get("ultimo_boa_noite") == hoje_str
            nova_data_adicao = amanha_str if expediente_encerrado else "2000-01-01"
            await state.update_data(nova_data_adicao=nova_data_adicao)
            await enviar_confirmacao_reordenar(message, state, fila, posicao_origem, nova_posicao)
            return
            
        # 2. Põe na posição nova para ver os vizinhos
        is_ultimo_item = False
        if nova_posicao >= len(fila_simulada):
            fila_simulada.append(item_movido)
            nova_posicao_virtual = len(fila_simulada) - 1
            is_ultimo_item = True
        else:
            fila_simulada.insert(nova_posicao, item_movido)
            nova_posicao_virtual = nova_posicao
            
        # 3. Data dos vizinhos
        date_prev = None
        date_next = None
        
        if is_ultimo_item:
            date_prev = fila_simulada[nova_posicao_virtual - 1].get("data_adicao", "2000-01-01")
            
            # Fim da fila: o vizinho de baixo é amanhã (a fila não passa de amanhã).
            if date_prev == "2000-01-01" or date_prev <= hoje_str:
                date_next = amanha_str
            else:
                date_next = amanha_str
                
            logger.info(f"🚧 Fila: Movimento para o final da fila. Limiar aberto gerado com trava diária: {date_prev} vs {date_next}.")
        else:
            # No meio da fila: os vizinhos reais, limitados a amanhã
            if nova_posicao_virtual > 0:
                date_prev = fila_simulada[nova_posicao_virtual - 1].get("data_adicao", "2000-01-01")
                
            if nova_posicao_virtual < len(fila_simulada) - 1:
                date_next = fila_simulada[nova_posicao_virtual + 1].get("data_adicao", "2000-01-01")
                
            if date_prev and date_prev > amanha_str: date_prev = amanha_str
            if date_next and date_next > amanha_str: date_next = amanha_str
        
        # 4. Vizinhos em dias diferentes: o usuário escolhe a data
        if date_prev and date_next:
            label_prev = format_date(date_prev)
            label_next = format_date(date_next)
            
            if label_prev != label_next:
                await state.update_data(data_limiar_prev=date_prev, data_limiar_next=date_next)
                
                botoes = [
                    [KeyboardButton(text=label_prev), KeyboardButton(text=label_next)],
                    [KeyboardButton(text="Cancelar ❌")]
                ]
                teclado_limiar = montar_teclado(botoes)
                
                texto_pergunta = (
                    f"🤔 <b>Decisão de Limiar</b>\n\n"
                    f"A posição escolhida fica na divisa de datas ou no final da fila.\n"
                    f"Você deseja que este vídeo seja agendado para <b>{label_prev}</b> ou empurrado para <b>{label_next}</b>?"
                )
                logger.info(f"🚧 Fila: Limiar de data detectado ({label_prev} vs {label_next}). Solicitando decisão.")
                await message.answer(texto_pergunta, reply_markup=teclado_limiar, parse_mode="HTML")
                await state.set_state(GerenciarFilaFluxo.aguardando_decisao_limiar)
                return 

        # 5. Mesmo dia dos dois lados: herda a data do vizinho
        if date_prev: nova_data_adicao = date_prev
        elif date_next: nova_data_adicao = date_next
        else: nova_data_adicao = "2000-01-01"
            
        await state.update_data(nova_data_adicao=nova_data_adicao)
        await enviar_confirmacao_reordenar(message, state, fila, posicao_origem, nova_posicao)
    else:
        await message.answer("Erro de sincronização. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

@dp.message(GerenciarFilaFluxo.aguardando_decisao_limiar)
async def processar_decisao_limiar(message: types.Message, state: FSMContext):
    """Data escolhida na divisa entre dois dias."""
    texto = message.text
    
    if texto == "Cancelar ❌":
        await cancelar_fluxo_global(message, state)
        return

    data = await state.get_data()
    date_prev = data.get("data_limiar_prev")
    date_next = data.get("data_limiar_next")
    posicao_origem = data.get("posicao_origem")
    nova_posicao = data.get("nova_posicao")
    
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")
    amanha_str = (agora + timedelta(days=1)).strftime("%Y-%m-%d")
    
    def format_date(d_str):
        if d_str == "2000-01-01" or d_str <= hoje_str: return "Hoje 🟢"
        if d_str == amanha_str: return "Amanhã 🟡"
        try: return f"{datetime.strptime(d_str, '%Y-%m-%d').strftime('%d/%m/%Y')} 🔵"
        except: return "Data Desconhecida"
        
    label_prev = format_date(date_prev)
    label_next = format_date(date_next)
    
    nova_data_adicao = None
    if texto == label_prev:
        nova_data_adicao = date_prev
    elif texto == label_next:
        nova_data_adicao = date_next
        
    if not nova_data_adicao:
        await message.answer("Por favor, utilize os botões na tela para escolher a data.")
        return
        
    logger.info(f"✅ Decisão de limiar recebida: O vídeo herdará a data '{texto}'.")
    await state.update_data(nova_data_adicao=nova_data_adicao)
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    await enviar_confirmacao_reordenar(message, state, fila, posicao_origem, nova_posicao)

@dp.message(GerenciarFilaFluxo.aguardando_data_posicao)
async def processar_data_posicao_fila(message: types.Message, state: FSMContext):
    """Data escolhida no atalho de 1 vídeo."""
    texto = message.text
    if "Hoje" in texto or "Amanhã" in texto or "🔵" in texto:
        pass
    else:
        await message.answer("Por favor, escolha uma opção válida através dos botões.")
        return

    data = await state.get_data()
    posicao_origem = data.get("posicao_origem")
    nova_posicao = data.get("nova_posicao")
    
    agora = datetime.now(fuso_horario)
    
    if "Hoje" in texto: 
        nova_data_adicao = "2000-01-01"
    elif "Amanhã" in texto: 
        nova_data_adicao = (agora + timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        import re
        match = re.search(r'(\d{2}/\d{2}/\d{4})', texto)
        if match:
            nova_data_adicao = datetime.strptime(match.group(1), "%d/%m/%Y").strftime("%Y-%m-%d")
        else:
            nova_data_adicao = (agora + timedelta(days=2)).strftime("%Y-%m-%d")
            
    await state.update_data(nova_data_adicao=nova_data_adicao)
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    await enviar_confirmacao_reordenar(message, state, fila, posicao_origem, nova_posicao)

async def enviar_confirmacao_reordenar(message: types.Message, state: FSMContext, fila, posicao_origem, nova_posicao):
    """Mostra a mudança de posição e a data nova e pede confirmação."""
    import re
    from datetime import datetime
    legenda = fila[posicao_origem].get("legenda", "")
    if legenda:
        legenda_limpa = re.sub(r'<[^>]+>', '', legenda)
        resumo = legenda_limpa.split('\n')[0]
    else:
        resumo = "Vídeo sem descrição"

    teclado_confirmacao = montar_teclado([[KeyboardButton(text="Aprovar Mudança ✅"), KeyboardButton(text="Cancelar ❌")]])
    
    data = await state.get_data()
    nova_data_adicao = data.get("nova_data_adicao")
    
    if nova_data_adicao == "2000-01-01":
        data_amigavel = "Imediato/Hoje"
    else:
        data_amigavel = datetime.strptime(nova_data_adicao, "%Y-%m-%d").strftime("%d/%m/%Y")
    
    texto = f"Você está prestes a alterar o agendamento do vídeo:\n📝 <i>{resumo}...</i>\n\n"
    
    # A posição só aparece se mudou (o atalho de 1 vídeo só muda a data)
    if posicao_origem != nova_posicao:
        texto += f"Da posição <b>{posicao_origem + 1}</b> ➡️ Para a posição <b>{nova_posicao + 1}</b>.\n"
        
    texto += f"🗓️ Nova Data Alvo: <b>{data_amigavel}</b>\n\n"
    texto += "Confirma essa alteração?"
    
    logger.info("↕️ Fila: Coleta finalizada. Pedindo confirmação para confirmar as alterações.")
    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_confirmacao_reordenar)

@dp.message(GerenciarFilaFluxo.aguardando_confirmacao_reordenar)
async def processar_confirmacao_reordenar(message: types.Message, state: FSMContext):
    """Grava a data nova, aplica a ordem e renumera."""
    if message.text != "Aprovar Mudança ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    posicao_origem = data.get("posicao_origem")
    nova_posicao = data.get("nova_posicao")
    nova_data_adicao = data.get("nova_data_adicao")

    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])

    if 0 <= posicao_origem < len(fila):
        fila_simulada = fila.copy()
        item_movido = fila_simulada.pop(posicao_origem)
        
        id_movido = item_movido.get("id")
        try:
            with db.conexao() as conexao:
                cursor = conexao.cursor()
                cursor.execute("UPDATE fila_postagens SET data_alvo = ? WHERE id_unico = ?", (nova_data_adicao, id_movido))
            
            # Foi para depois de hoje: sai o job que o publicaria hoje
            agora = datetime.now(fuso_horario)
            hoje_str = agora.strftime("%Y-%m-%d")
            if nova_data_adicao != "2000-01-01" and nova_data_adicao > hoje_str:
                job_id_remover = f"job_fila_postagem_{id_movido}"
                try:
                    scheduler.remove_job(job_id_remover)
                    logger.info(f"🧹 Agendamento de memória removido para o vídeo {id_movido} (Movido para o futuro).")
                except: pass
                
        except Exception as e:
            logger.error(f"❌ Erro ao mudar data_alvo no DB: {e}")
            
        fila_simulada.insert(nova_posicao, item_movido)
        
        logger.info("↕️ Fila: Confirmação recebida. Vídeo reordenado via SQLite.")
        
        fila_ids = [item["id"] for item in fila_simulada]
        await aplicar_renumeracao_e_salvar(fila_ids, message, state)
    else:
        await message.answer("Erro de sincronização. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

async def pedir_edicao_numeracao_fila(message: types.Message, state: FSMContext):
    await message.answer("Digite o <b>NÚMERO</b> da posição do vídeo na fila que deseja alterar a numeração:", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_posicao_numeracao)

@dp.message(GerenciarFilaFluxo.aguardando_posicao_numeracao)
async def pedir_novo_numero_fila(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    posicao = int(message.text) - 1
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        import re
        if fila[posicao].get("postado", False):
            logger.warning(f"⚠️ Fila: Tentativa de editar numeração de vídeo já postado na posição {posicao+1} bloqueada.")
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Este vídeo já foi postado e serve apenas como histórico. Por favor, escolha outro número ou clique em Cancelar ❌.", parse_mode="HTML")
            return
            
        legenda = fila[posicao].get("legenda", "")
        if legenda:
            legenda_limpa = re.sub(r'<[^>]+>', '', legenda)
            resumo = legenda_limpa.split('\n')[0]
        else:
            resumo = "Vídeo sem descrição"
            
        await state.update_data(posicao_numeracao=posicao)
        logger.info(f"🔢 Fila: Posição {posicao+1} selecionada para edição de numeração.")
        await message.answer(f"O vídeo selecionado na posição <b>{posicao+1}</b> é:\n📝 <i>{resumo}...</i>\n\nQual será o <b>NOVO NÚMERO</b> deste vídeo?", reply_markup=teclado_cancelar, parse_mode="HTML")
        await state.set_state(GerenciarFilaFluxo.aguardando_nova_numeracao)
    else:
        await message.answer("Número de posição inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(GerenciarFilaFluxo.aguardando_nova_numeracao)
async def salvar_nova_numeracao_fila(message: types.Message, state: FSMContext):
    """Renumera do vídeo escolhido até o fim, a partir do número digitado."""
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    novo_numero_inicial = int(message.text)
    data = await state.get_data()
    posicao = data.get("posicao_numeracao")
    
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        logger.info(f"🔄 Iniciando renumeração via SQLite a partir da posição {posicao+1}...")
        
        # Renumera daqui até o fim da fila
        fila_ids_alvo = [item["id"] for item in fila[posicao:]]
        await aplicar_renumeracao_e_salvar(fila_ids_alvo, message, state, numero_base=novo_numero_inicial)
    else:
        await message.answer("Erro de sincronização. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

async def pedir_posicao_publicar(message: types.Message, state: FSMContext):
    await message.answer("Digite o <b>NÚMERO</b> da posição do vídeo na fila que deseja publicar imediatamente:", reply_markup=teclado_cancelar, parse_mode="HTML")
    await state.set_state(GerenciarFilaFluxo.aguardando_posicao_publicar)

@dp.message(GerenciarFilaFluxo.aguardando_posicao_publicar)
async def preparar_publicacao_imediata(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Por favor, digite apenas números.", reply_markup=teclado_cancelar)
        return
        
    posicao = int(message.text) - 1
    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if 0 <= posicao < len(fila):
        import re
        if fila[posicao].get("postado", False):
            logger.warning(f"⚠️ Fila: Tentativa de publicar novamente vídeo já postado na posição {posicao+1} bloqueada.")
            await message.answer("⚠️ <b>Ação Bloqueada:</b> Este vídeo já foi postado e serve apenas como histórico. Por favor, escolha outro número ou clique em Cancelar ❌.", parse_mode="HTML")
            return
            
        legenda = fila[posicao].get("legenda", "")
        if legenda:
            legenda_limpa = re.sub(r'<[^>]+>', '', legenda)
            resumo = legenda_limpa.split('\n')[0]
        else:
            resumo = "Vídeo sem descrição"
            
        await state.update_data(posicao_publicar=posicao)
        logger.info(f"🚀 Fila: Preparando publicação antecipada para a posição {posicao+1}.")
        
        teclado_confirmacao_publicar = montar_teclado([[KeyboardButton(text="Publicar Vídeo 🚀"), KeyboardButton(text="Cancelar ❌")]])
        
        await message.answer(f"Você selecionou o vídeo na posição <b>{posicao+1}</b>:\n📝 <i>{resumo}...</i>\n\nTem certeza de que deseja publicar este vídeo agora mesmo e recalcular o restante da fila?", reply_markup=teclado_confirmacao_publicar, parse_mode="HTML")
        await state.set_state(GerenciarFilaFluxo.aguardando_confirmacao_publicar)
    else:
        await message.answer("Número de posição inválido. Tente novamente:", reply_markup=teclado_cancelar)

@dp.message(GerenciarFilaFluxo.aguardando_confirmacao_publicar)
async def processar_publicacao_imediata(message: types.Message, state: FSMContext):
    """
    Publica agora um vídeo da fila no canal principal e marca CONCLUIDO. As outras cópias
    do mesmo arquivo passam a usar o file_id do envio.
    """
    if message.text != "Publicar Vídeo 🚀":
        await message.answer("Por favor, utilize os botões abaixo para aprovar ou cancelar a publicação.")
        return

    data = await state.get_data()
    posicao = data.get("posicao_publicar")

    fila_data = ler_fila_postagens()
    fila = fila_data.get("fila", [])
    
    if posicao is not None and 0 <= posicao < len(fila):
        item = fila[posicao]
        
        # Publica com a numeração que já está na legenda
        legenda_disparo = item.get("legenda", "")
        
        logger.info(f"🚀 Iniciando antecipação do vídeo na posição {posicao+1}. Mantendo a numeração original.")
        
        caminho_video = item.get("caminho_video")
        video_id = item.get("video_id")
        
        msg_status = await message.answer("📤 A preparar ficheiros e a publicar o vídeo agora mesmo... Aguarde.", reply_markup=teclado_cancelar)
        
        sucesso_upload = False
        novo_file_id = None  # só existe quando sobe o arquivo do disco
        try:
            if caminho_video and os.path.exists(caminho_video):
                # Arquivo de imagem não sobe como vídeo
                if caminho_video.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')):
                    logger.warning("🚫 [Segurança] Disparo imediato abortado! O ficheiro é uma imagem.")
                    raise Exception("O ficheiro físico validado é uma imagem e não um vídeo.")
                    
                arquivo = FSInputFile(caminho_video)
                msg = await bot.send_video(chat_id=GRUPO_ID, video=arquivo, caption=legenda_disparo, parse_mode="HTML",
                                           **await videos.para_o_telegram(caminho_video))
                novo_file_id = msg.video.file_id
                sucesso_upload = True
                try: os.remove(caminho_video)
                except: pass
            elif video_id:
                await bot.send_video(chat_id=GRUPO_ID, video=video_id, caption=legenda_disparo, parse_mode="HTML")
                sucesso_upload = True
        except Exception as e:
            logger.error(f"❌ Falha no disparo imediato: {e}")
            if caminho_video and os.path.exists(caminho_video):
                try: os.rename(caminho_video, caminho_video + ".pendente")
                except: pass
            await msg_status.delete()
            await message.answer(f"Ocorreu um erro técnico ao publicar o vídeo: {e}")
            await menu_gerenciar_fila(message, state)
            return
            
        await msg_status.delete()
            
        if sucesso_upload:
            logger.info("✅ Vídeo manual submetido. Atualizando SQLite...")
            
            agora_manual = datetime.now(fuso_horario)
            id_unico = item["id"]
            
            try:
                with db.conexao() as conexao:
                    cursor = conexao.cursor()
                    cursor.execute("UPDATE fila_postagens SET status = 'CONCLUIDO', data_postagem = ?, horario_postagem = ? WHERE id_unico = ?", 
                                   (agora_manual.strftime("%Y-%m-%d"), agora_manual.strftime("%H:%M"), id_unico))
                               
                    if novo_file_id:
                        cursor.execute("UPDATE fila_postagens SET video_id = ?, caminho_video = NULL WHERE caminho_video = ? AND id_unico != ?", 
                                       (novo_file_id, caminho_video, id_unico))
            except Exception as e:
                logger.error(f"❌ Erro ao atualizar status manual no DB: {e}")
            
            if caminho_video and os.path.exists(caminho_video):
                ainda_usado = any(x.get("caminho_video") == caminho_video and not x.get("postado", False) for x in fila)
                if not ainda_usado:
                    try: os.remove(caminho_video)
                    except: pass
            
            await message.answer("🚀 Publicação realizada com sucesso!\n✅ O vídeo foi marcado como concluído direto no banco de dados.")
            await menu_gerenciar_fila(message, state)
    else:
        await message.answer("Erro de sincronização ou posição inválida. Operação cancelada.")
        await menu_gerenciar_fila(message, state)

# --- Motor do Espião (fila de clonagem) ---
def ler_fila_clonagem():
    padrao = {"fila": []}
    return db.ler_config("fila_clonagem", padrao, arquivo_legado="fila_clonagem.json")

def salvar_fila_clonagem(dados):
    db.salvar_config("fila_clonagem", dados)

# O clone que não sai por falha de rede volta para a fila de 10 em 10 min, por até 1 h: a rede
# do servidor até o Telegram às vezes fica fora mais de meia hora de madrugada. Na 7ª falha,
# fica de lado como as outras falhas.
MAX_FALHAS_DE_REDE_DO_CLONE = 7
ESPERA_DA_REDE_DO_CLONE_MIN = 10


def falha_de_rede(erro):
    """
    A falha do envio ao Telegram que passa com o tempo: a rede, a conexão fechada no deploy e o erro do próprio servidor
    dele (5xx), que em 31/12/2026, às 22h13, tirou um vídeo do Viral da fila sem ele ter saído. O arquivo acima do
    limite da Bot API (TelegramEntityTooLarge, que o aiogram põe entre os erros de rede) nunca passa: tentar de novo
    só manda o mesmo arquivo grande outra vez.
    """
    return isinstance(erro, (TelegramNetworkError, TelegramServerError)) and not isinstance(erro, TelegramEntityTooLarge)


# Quantas vezes o Viral toca no celular de quem está no canal: um vídeo a cada HORAS_ENTRE_TOQUES, dentro da
# JANELA_DO_TOQUE, uns 4 por dia. Os outros vídeos e os convites (disparar_mensagem) chegam sem barulho: com uns 30
# vídeos e 20 convites por dia, tocar em todos cansa, e quem cansa cala o canal.
# Decisão do Claude pela P449 1: DECISOES.md, Canal Viral.
CHAVE_DO_TOQUE_DO_VIRAL = "viral_ultimo_toque"
JANELA_DO_TOQUE = (8, 22)
HORAS_ENTRE_TOQUES = 3.5


def video_do_viral_toca(agora):
    """O vídeo que sai agora no Viral toca no celular dos membros?"""
    if not JANELA_DO_TOQUE[0] <= agora.hour < JANELA_DO_TOQUE[1]:
        return False
    ultimo = (db.ler_config(CHAVE_DO_TOQUE_DO_VIRAL, {}) or {}).get("quando")
    try:
        antes = datetime.strptime(ultimo or "", "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
    except ValueError:
        return True
    # O relógio que voltou não cala o canal para sempre.
    return not timedelta(0) <= agora - antes < timedelta(hours=HORAS_ENTRE_TOQUES)


async def processar_fila_espiao(forcar=False):
    """
    Motor do Espião, de minuto em minuto: trata os atrasados, distribui os horários
    dos clones pendentes (D+X, janela, espaçamento), recompacta a grade e publica no
    máximo um clone vencido, com o nome do produto pela IA e o link de afiliado.
    forcar=True (Forçar Postagens) solta todos os pendentes a partir de agora.
    """
    dados_espiao = ler_alvos_espiao()
    canal_destino = dados_espiao.get("canal_destino")
    if not canal_destino: return 
        
    fila_data = ler_fila_clonagem()
    fila = fila_data.get("fila", [])
    intervalo_dias = dados_espiao.get("intervalo_dias", 1)
    
    inicio_janela = dados_espiao.get("inicio", 10)
    fim_janela = dados_espiao.get("fim", 22)
    modo = dados_espiao.get("modo", "aleatorio")
    
    agora = datetime.now(fuso_horario)
    hoje_str = agora.strftime("%Y-%m-%d")

    # --- 0. Atrasados (anti-avalanche) ---
    # Robô fora do ar deixa horários vencerem. Na volta, não despeja tudo de uma vez:
    # descarta o que é velho demais e redistribui o resto no que sobra do dia.
    LIMITE_DIAS_DESCARTE = 5
    corte_descarte = agora - timedelta(days=LIMITE_DIAS_DESCARTE)
    descartados = 0
    resgatados = 0

    fila_sobrevivente = []
    for item in fila:
        if item.get("processado") or not item.get("horario_disparo"):
            fila_sobrevivente.append(item)
            continue

        try:
            hd_obj = datetime.strptime(item["horario_disparo"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
        except Exception:
            fila_sobrevivente.append(item)
            continue

        # Vencer agora é normal (vira publicação no bloco 2). Atraso de verdade é mais de
        # 30 min sem publicar, sinal de que o robô esteve fora do ar.
        TOLERANCIA_ATRASO_MIN = 30
        if hd_obj <= (agora - timedelta(minutes=TOLERANCIA_ATRASO_MIN)):
            if hd_obj < corte_descarte:
                # Mais de 5 dias de atraso: perdeu a validade, sai da fila (e do disco)
                caminho = item.get("caminho_video")
                if caminho and os.path.exists(caminho):
                    try: os.remove(caminho)
                    except Exception: pass
                descartados += 1
                continue
            # Venceu, mas ainda vale: sem horário, entra na redistribuição de hoje
            item["horario_disparo"] = ""
            resgatados += 1

        fila_sobrevivente.append(item)

    if descartados or resgatados:
        fila_data["fila"] = fila_sobrevivente
        fila = fila_sobrevivente
        salvar_fila_clonagem(fila_data)
        logger.info(f"🛟 [Espião] Anti-avalanche: {resgatados} clone(s) atrasado(s) reagendado(s) e "
                    f"{descartados} descartado(s) por passar de {LIMITE_DIAS_DESCARTE} dias.")

    # --- 1. Distribuição dos horários ---
    itens_para_agendar = []
    
    for item in fila:
        if item.get("processado"): continue
        
        # Forçar Postagens: todos os pendentes perdem o horário e saem a partir de agora
        if forcar: item["horario_disparo"] = ""
        
        if not item.get("horario_disparo"):
            data_cap_str = item.get("data_captura", "")
            if data_cap_str:
                try:
                    data_cap_obj = datetime.strptime(data_cap_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                except ValueError:
                    data_cap_obj = datetime.strptime(data_cap_str.split(" ")[0], "%Y-%m-%d").replace(tzinfo=fuso_horario)
                    
                data_alvo_obj = data_cap_obj + timedelta(days=intervalo_dias)
                dia_alvo = data_alvo_obj.strftime("%Y-%m-%d")
                
                # Só os que já chegaram no dia (captura + D+X), ou todos se forçado
                if dia_alvo <= hoje_str or forcar:
                    itens_para_agendar.append(item)

    if itens_para_agendar:
        config_fila = {
            "inicio": inicio_janela,
            "fim": fim_janela,
            "modo": modo,
            "intervalo_dias": intervalo_dias,
            # Espaçamento orgânico: 10 min ± 5 entre vídeos
            "espacamento_base_min": 10,
            "espacamento_variacao_min": 5,
            # O que não cabe no dia passa para o seguinte; passando do limite, descarta. O
            # limite acompanha o D+X: fixo em 5, atraso maior que 5 fazia o vídeo nascer
            # vencido e voltar sem horário.
            "limite_dias_descarte": max(7, int(intervalo_dias) + 7),
            # Horários já ocupados: o lote novo entra depois do último agendado, sem
            # se sobrepor.
            "horarios_ocupados": [
                i.get("horario_disparo") for i in fila
                if not i.get("processado") and i.get("horario_disparo")
            ]
        }
        
        # O motor central aplica o D+X, a janela e o espaçamento
        calcular_horarios_distribuicao(itens_para_agendar, config_fila, forcar)
        
        # Sai da fila (e do disco) o que o motor marcou como velho demais
        marcados = [i for i in fila_data.get("fila", []) if i.get("descartar_por_idade")]
        if marcados:
            for m in marcados:
                caminho = m.get("caminho_video")
                if caminho and os.path.exists(caminho):
                    try: os.remove(caminho)
                    except Exception: pass
            fila_data["fila"] = [i for i in fila_data.get("fila", []) if not i.get("descartar_por_idade")]
            fila = fila_data["fila"]
            logger.info(f"🗑️ [Espião] {len(marcados)} clone(s) descartado(s): passariam de {config_fila['limite_dias_descarte']} dias desde a captura.")

        salvar_fila_clonagem(fila_data)
        logger.info(f"📅 [Espião] Motor Central acionado! {len(itens_para_agendar)} clones organizados com sucesso.")

    # --- 1.5. Recompactação ---
    # Vídeo publicado, descartado ou removido deixa buraco na grade. O que tinha
    # transbordado para dias seguintes volta para os dias com vaga. Só grava quando
    # algo mudou.
    movidos_recompactacao = recompactar_horarios(fila, {
        "inicio": inicio_janela,
        "fim": fim_janela,
        "intervalo_dias": intervalo_dias,
        "espacamento_base_min": 10,
        "espacamento_variacao_min": 5
    }, agora)
    if movidos_recompactacao:
        salvar_fila_clonagem(fila_data)
        logger.info(f"🧲 [Espião] {len(movidos_recompactacao)} vídeo(s) antecipado(s) "
                    f"para dias que tinham vaga.")

    # --- 2. Publicação ---
    itens_para_disparar = []
    for item in fila:
        if not item.get("processado") and item.get("horario_disparo"):
            try:
                hd_obj = datetime.strptime(item["horario_disparo"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                if hd_obj <= agora:
                    itens_para_disparar.append(item)
            except Exception: pass

    # No máximo um por ciclo (o job roda a cada minuto): mesmo com 50 vencidos, sai
    # um por minuto.
    if len(itens_para_disparar) > 1:
        itens_para_disparar.sort(key=lambda i: i.get("horario_disparo", ""))
        logger.info(f"🚦 [Espião] {len(itens_para_disparar)} clones vencidos. Publicando 1 por ciclo.")
        itens_para_disparar = itens_para_disparar[:1]

    if not itens_para_disparar:
        hoje_faxina = agora.strftime("%Y-%m-%d")
        fila_limpa = [i for i in fila if not i.get("processado") or i.get("data_postagem") == hoje_faxina]
        if len(fila_limpa) != len(fila):
            fila_data["fila"] = fila_limpa
            salvar_fila_clonagem(fila_data)
        return

    for item_pendente in itens_para_disparar:
        # Trava de silêncio: nenhum clone a 2 min de uma rotina do Viral; o vídeo não é
        # reagendado, só espera o próximo ciclo. Janela curta de propósito: com ~29
        # rotinas por dia, zonas de ±15 min se encostariam e a fila nunca sairia.
        JANELA_SILENCIO_MIN = 2

        conflito_silencio = False

        for job in scheduler.get_jobs():
            # Todas as rotinas do Viral (ROTINAS_VIRAIS), e só elas.
            eh_rotina_viral = job.id.startswith("job_rotina_") and descobrir_escopo_job(job.id) == "viral"
            if eh_rotina_viral and getattr(job, 'next_run_time', None):
                tempo_rotina = job.next_run_time.astimezone(fuso_horario)
                if abs((agora - tempo_rotina).total_seconds() / 60) <= JANELA_SILENCIO_MIN:
                    conflito_silencio = True
                    break

        if conflito_silencio:
            # Só pula este ciclo: o horário fica e o clone sai assim que a rotina passar.
            logger.info(f"🤫 [Espião] Rotina do Viral a menos de {JANELA_SILENCIO_MIN} min. Aguardando o próximo ciclo.")
            return
            
        caminho_video = item_pendente["caminho_video"]
        link_original = item_pendente["link_original"]
        item_id = item_pendente["id"]

        if not os.path.exists(caminho_video):
            item_pendente["processado"] = True
            salvar_fila_clonagem(fila_data)
            continue
        if os.path.getsize(caminho_video) > LIMITE_UPLOAD_BOT_MB * 1024 * 1024:
            # O arquivo acima do teto da Bot API nunca sai (o Telegram devolve TelegramEntityTooLarge): fica de fora
            # antes da IA, sem gastar a análise, como na fila do Público, com um aviso, não um erro (checkup de 27/11).
            logger.warning(f"🚫 [Espião] Clone {item_id} tem {os.path.getsize(caminho_video) / (1024**2):.1f} MB, "
                           f"acima do teto de {LIMITE_UPLOAD_BOT_MB} MB da Bot API: fica de fora.")
            registro_processos.registrar("bot_mestre", "postagem Viral",
                                         f"de fora - acima de {LIMITE_UPLOAD_BOT_MB} MB", ok=None)
            try: os.rename(caminho_video, caminho_video + ".pendente")
            except Exception: pass
            item_pendente["processado"] = True
            salvar_fila_clonagem(fila_data)
            continue

        logger.info(f"🕵️ Processando clone agendado: {item_id}")
        link_final = await converter_link_shopee(link_original, [api_shopee.ETIQUETA_VIRAL, etiquetas_dos_links.VIDEO])
        
        try:
            prompt_espiao = legendas.PROMPT_NOME_E_HASHTAGS
            # Reaproveita a análise feita na captura (motor_userbot): sem isso o vídeo seria
            # analisado duas vezes, gastando cota do Gemini à toa.
            texto_ia = item_pendente.get("legenda_ia")
            if texto_ia:
                logger.info(f"♻️ [Espião] Nome reaproveitado da análise antecipada ({item_id}).")
            else:
                texto_ia = await analisar_video_gemini(caminho_video, prompt_espiao)
            if not texto_ia: raise Exception("IA não retornou dados.")
        except Exception as e:
            registrar_erro_json(f"processar_fila_espiao IA: {e}", origem="espiao.py")
            texto_ia = None

        # Retentativa: 429/503 do Gemini costumam passar. Em vez de publicar sem nome na
        # primeira falha, o clone volta para a fila e tenta de novo daqui a 30 min.
        MAX_TENTATIVAS_IA = 3
        INTERVALO_RETENTATIVA_MIN = 30

        if not texto_ia:
            tentativas = int(item_pendente.get("tentativas_ia", 0)) + 1
            if tentativas < MAX_TENTATIVAS_IA:
                novo_horario = (agora + timedelta(minutes=INTERVALO_RETENTATIVA_MIN)).strftime("%Y-%m-%d %H:%M:%S")
                for f_item in fila_data.get("fila", []):
                    if f_item.get("id") == item_pendente.get("id"):
                        f_item["tentativas_ia"] = tentativas
                        f_item["horario_disparo"] = novo_horario
                        break
                salvar_fila_clonagem(fila_data)
                logger.warning(f"🧠 [Espião] IA indisponível (tentativa {tentativas}/{MAX_TENTATIVAS_IA}). "
                               f"Clone adiado para {novo_horario[11:16]}.")
                continue
            logger.warning(f"🧠 [Espião] IA falhou {MAX_TENTATIVAS_IA}x. Publicando somente com o link de afiliado.")

        produtos_do_clone = None
        if texto_ia:
            # Quanto o produto paga por venda, a nota e os vendidos, com que o afiliado escolhe o vídeo.
            numeros, produtos_do_clone = await conferencia_espiao.numeros_do_post(link_original)
            legenda_postagem = legendas.legenda_da_ia(texto_ia, link_final, numeros)
        else:
            # Sem texto da IA: só o link de afiliado
            legenda_postagem = link_final
        
        try:
            if caminho_video.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')):
                raise Exception("O ficheiro retido é uma imagem.")
            medidas = await videos.para_o_telegram(caminho_video)
            de_antes, mandado_em = item_pendente.pop("mandado", None), time.time()
            toca = video_do_viral_toca(agora)
            msg_enviada = await mandar_ao_canal(
                lambda: bot.send_video(chat_id=canal_destino, video=FSInputFile(caminho_video), caption=legenda_postagem,
                                       parse_mode="HTML", disable_notification=not toca, **medidas),
                canal_destino, legenda_postagem, de_antes=de_antes)
            if toca:
                db.salvar_config(CHAVE_DO_TOQUE_DO_VIRAL, {"quando": agora.strftime("%Y-%m-%d %H:%M:%S")})

            # Guarda o ID da mensagem no destino e a legenda publicada (com o nome da IA)
            item_pendente["msg_postada_id"] = msg_enviada.message_id
            item_pendente["legenda"] = legenda_postagem
            
            registrar_ultimo_post(canal_destino, "video")  # Intercalação
            logger.info(f"✅ Clone {item_id} publicado com sucesso! ID: {msg_enviada.message_id}")
            registro_processos.registrar("bot_mestre", "postagem Viral", "postado", ok=True)
            if texto_ia:
                # Em segundo plano: a consulta à API não segura o próximo clone.
                asyncio.create_task(conferencia_espiao.anotar(legendas.separar_nome_e_hashtags(texto_ia)[0],
                                                              link_original, produtos_do_clone))
            try: os.remove(caminho_video)
            except: pass
        except Exception as e:
            falhas_de_rede = item_pendente.get("falhas_de_rede", 0) + 1
            if falha_de_rede(e) and falhas_de_rede < MAX_FALHAS_DE_REDE_DO_CLONE:
                # A rede falhou (o deploy, por exemplo, fecha a conexão do bot no meio do envio):
                # o clone não saiu e volta para a fila daqui a pouco, em vez de se perder.
                item_pendente["falhas_de_rede"] = falhas_de_rede
                # Se chegou ao canal depois que a conta principal parou de olhar, a volta não o manda outra vez.
                item_pendente["mandado"] = {"texto": legenda_postagem, "desde": mandado_em}
                item_pendente["horario_disparo"] = (agora + timedelta(minutes=ESPERA_DA_REDE_DO_CLONE_MIN)
                                                    ).strftime("%Y-%m-%d %H:%M:%S")
                salvar_fila_clonagem(fila_data)
                logger.warning(f"🌐 [Espião] Clone {item_id} não saiu por falha de rede "
                               f"({falhas_de_rede}/{MAX_FALHAS_DE_REDE_DO_CLONE}): volta em "
                               f"{ESPERA_DA_REDE_DO_CLONE_MIN} min.")
                registro_processos.registrar("bot_mestre", "postagem Viral", "adiada (rede)", type(e).__name__, ok=None)
                continue
            if isinstance(e, TelegramEntityTooLarge):
                # Passou do teto da Bot API mesmo abaixo dos LIMITE_UPLOAD_BOT_MB: nunca sai, e não é erro do código.
                logger.warning(f"🚫 [Espião] Clone {item_id} acima do limite de envio do Telegram: fica de fora.")
                registro_processos.registrar("bot_mestre", "postagem Viral", "de fora - acima do limite do Telegram",
                                             ok=None)
            else:
                logger.error(f"❌ Falha ao postar clone: {e}")
                registro_processos.registrar("bot_mestre", "postagem Viral", "falhou", type(e).__name__, ok=False)
            try: os.rename(caminho_video, caminho_video + ".pendente")
            except: pass
            
        item_pendente["processado"] = True
        item_pendente["data_postagem"] = agora.strftime("%Y-%m-%d")
        item_pendente["horario_postagem"] = agora.strftime("%H:%M")
        salvar_fila_clonagem(fila_data)
        
        # Folga entre publicações do mesmo ciclo (no forçado, um atrás do outro)
        await asyncio.sleep(15)

@registro_processos.anotar("bot_mestre", "financeiro (API da Shopee)")
async def sincronizar_financeiro_horario():
    """De hora em hora: pedidos dos últimos 3 dias na API da Shopee para o banco."""
    logger.info("⏰ [Financeiro] Iniciando sincronização em background com a API Shopee...")
    
    conversoes = await buscar_dados_financeiros_shopee(3)
    if conversoes:
        processar_e_salvar_pedidos_api(conversoes)
        logger.info("✅ [Financeiro] Varredura horária concluída. Banco de Pedidos atualizado.")

@registro_processos.anotar("bot_mestre", "relatório semanal de vendas")
async def relatorio_semanal_de_vendas():
    """
    Toda segunda: a comissão dos 7 dias antes por canal (a etiqueta de cada robô nos links)
    e os produtos que mais renderam, no privado. Pedido do Rafael (P13).
    Decisão do Rafael: DECISOES.md, Financeiro
    """
    # Os produtos dos vídeos do robô da Shopee Vídeo: a medição dos produtos a mais (P73).
    texto = vendas.texto_semanal(ler_banco_pedidos(), datetime.now(fuso_horario),
                                 painel_shopee_video.robo.itens_postados())
    await bot.send_message(ADMIN_ID, texto, parse_mode="HTML")


async def anotar_tendencia_da_fonte():
    """
    Uma vez por dia, os sinais de tendência dos produtos dos vídeos mais novos da fonte do robô
    da Shopee Vídeo, junto da comissão (só anota; a escolha do robô não muda). Escolha do
    Rafael (P135): DECISOES.md, Shopee Vídeo.
    """
    await tendencia_shopee_video.anotar()


async def conferir_os_anuncios_dos_posts():
    """
    Uma vez por dia, os produtos do vídeo dos posts do robô da Shopee Vídeo pela API de afiliado: o post que perdeu o
    anúncio vai ao privado do Rafael, com o mesmo produto em outra loja, e fica guardado para o robô pôr o produto num
    vídeo novo. Escolha do Rafael (P364 1): DECISOES.md, Shopee Vídeo.
    """
    try:
        await asyncio.to_thread(reposicao_shopee_video.conferir)
    except Exception as e:
        logger.warning(f"⚠️ [Reposição] A conferência dos anúncios dos posts deu erro: {type(e).__name__}")
        reposicao_shopee_video.anotar_o_erro(e)


def agendar_conferencia_atrasada():
    """Na subida depois da hora da conferência dos anúncios, o dia ainda sem ela = uma conferência daqui a 15 min."""
    if datetime.now(fuso_horario).time() < reposicao_shopee_video.HORA_DA_CONFERENCIA:
        return
    try:
        if reposicao_shopee_video.ja_conferiu_hoje():
            return
    except Exception as e:
        logger.warning(f"⚠️ [Reposição] Não deu para ler a conferência do dia: {type(e).__name__}")
        return
    scheduler.add_job(conferir_os_anuncios_dos_posts, 'date',
                      run_date=datetime.now(fuso_horario) + timedelta(minutes=15), id='reposicao_atrasada',
                      replace_existing=True)


def agendar_tendencia_atrasada():
    """
    Na subida: o dia ainda sem a anotação da tendência = uma anotação daqui a 10 min. Antes da hora
    do job da manhã, nada: ele ainda vem hoje.
    """
    if datetime.now(fuso_horario).time() < tendencia_shopee_video.HORA_DA_ANOTACAO:
        return
    try:
        if tendencia_shopee_video.ja_anotou():
            return
    except Exception as e:
        logger.warning(f"⚠️ [Tendência] Não deu para ler a anotação do dia: {type(e).__name__}")
        return
    scheduler.add_job(anotar_tendencia_da_fonte, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=10),
                      id='tendencia_atrasada', replace_existing=True)


@registro_processos.anotar("bot_mestre", "financeiro: varredura dos pendentes")
async def varredura_retroativa_pendentes():
    """
    Madrugada: com pedido ainda pendente no banco, busca de novo desde o mais antigo
    (até 90 dias) para fechar confirmados e cancelados. Conta também o pedido guardado
    sem o preço de cada produto (vendas.falta_o_preco), que volta com ele.
    """
    logger.info("🌙 [Pente Fino] Iniciando varredura de madrugada para caçar pedidos pendentes antigos...")

    pedidos_db = ler_banco_pedidos()
    if not pedidos_db:
        return

    agora = datetime.now(fuso_horario)
    data_mais_antiga = agora
    tem_pendentes = False

    for order_sn, dados in pedidos_db.items():
        if dados.get("status") == "PENDING" or vendas.falta_o_preco(dados, agora):
            tem_pendentes = True
            try:
                data_pedido = datetime.strptime(dados["data"], "%Y-%m-%d").replace(tzinfo=fuso_horario)
                if data_pedido < data_mais_antiga:
                    data_mais_antiga = data_pedido
            except ValueError:
                pass
                
    if not tem_pendentes:
        logger.info("✅ [Pente Fino] Nenhum pedido pendente nem sem o preço no banco de dados. Varredura suspensa.")
        return
        
    dias_retroativos = (agora - data_mais_antiga).days + 1
    # A API só devolve os últimos 3 meses: no máximo 90 dias (e no mínimo 5).
    if dias_retroativos > 90: dias_retroativos = 90
    if dias_retroativos < 5: dias_retroativos = 5
    
    logger.info(f"🔍 [Pente Fino] Pendentes antigos detetados! A requisitar relatório dos últimos {dias_retroativos} dias à Shopee...")
    
    conversoes = await buscar_dados_financeiros_shopee(dias_retroativos)
    if conversoes:
        processar_e_salvar_pedidos_api(conversoes)
        logger.info("✅ [Pente Fino] Varredura profunda concluída! Pendentes antigos consolidados (Confirmados ou Cancelados).")

@registro_processos.anotar("bot_mestre", "conferência diária dos grupos")
async def checkup_diario_grupos():
    """Relatório diário ao admin: canais do Espião e rotas do Espelhador com falha de acesso."""
    logger.info("🚀 Consolidando relatório de saúde diário do sistema...")
    
    relatorio = "📊 <b>Relatório Diário de Saúde dos Robôs</b>\n\n"
    
    # 1. Espião: canais com falha de acesso (status gravado pelo userbot)
    try:
        dados_espiao = ler_alvos_espiao()
            
        alvos = dados_espiao.get("alvos", [])
        status_alvos = dados_espiao.get("status_alvos", {})
        
        erros_espiao = 0
        for alvo in alvos:
            info = status_alvos.get(alvo, {})
            if info.get("status") == "erro":
                erros_espiao += 1
                
        relatorio += "👁️ <b>Espião de Afiliados:</b>\n"
        relatorio += f"✅ Ativos: {len(alvos) - erros_espiao}\n"
        relatorio += f"🔴 Com falhas de acesso: {erros_espiao}\n"
    except Exception as e:
        logger.error(f"Erro na auditoria do espião: {e}")
        relatorio += "👁️ <b>Espião de Afiliados:</b> <i>Dados não encontrados.</i>\n"

    relatorio += "\n"
    
    # 2. Espelhador: rotas com falha
    rotas = painel_espelhos.ler_espelhos().get("rotas", [])
    if rotas:
        erros_espelho = [r for r in rotas if r.get("status_verificacao") == "erro"]
        
        relatorio += "🔄 <b>Espelhador de Canais:</b>\n"
        relatorio += f"✅ Rotas ativas: {len(rotas) - len(erros_espelho)}\n"
        relatorio += f"🔴 Rotas quebradas: {len(erros_espelho)}\n"
    else:
        relatorio += "🔄 <b>Espelhador de Canais:</b> <i>Nenhuma rota configurada.</i>\n"
        
    relatorio += "\n<i>*O Userbot testa a conexão constantemente e converte usernames para IDs. Use os painéis para verificar e corrigir as falhas apontadas acima.</i>"
    
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=relatorio, parse_mode="HTML")
        logger.info("✅ Relatório de saúde diário consolidado e enviado ao administrador com sucesso.")
    except Exception as e:
        logger.error(f"⚠️ Erro ao disparar a mensagem do relatório diário: {e}")

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text.in_(["Pausar Robô Moderador ⏸️", "Retomar Robô Moderador ▶️", "Ativar Robô Moderador ⚙️", "Desativar Robô Moderador 🛑"]))
async def pedir_confirmacao_toggle(message: types.Message, state: FSMContext):
    """Pausar/retomar o Robô Moderador do Grupo Público: pede confirmação."""
    if message.from_user.id != ADMIN_ID: return
    config = ler_submissao_config()
    if not config.get("grupo_id"):
        return await message.answer("⚠️ Você precisa configurar o Grupo e os Tópicos primeiro.")

    acao = "pausar" if config.get("ativo") else "retomar"
    await state.update_data(acao_moderador_pub=acao)

    texto_botao = "Confirmar Pausa ✅" if acao == "pausar" else "Confirmar Retomada ✅"
    teclado_confirmacao = teclado_com_cancelar(texto_botao)

    texto = (
        f"⚠️ Tem certeza de que deseja <b>{'PAUSAR' if acao == 'pausar' else 'RETOMAR'}</b> a moderação automática de vídeos neste grupo?\n\n"
        "<i>(Quando em execução, a IA analisa e aprova automaticamente os vídeos enviados pelos membros no tópico de escuta)</i>"
    )

    await message.answer(texto, reply_markup=teclado_confirmacao, parse_mode="HTML")
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_toggle)

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_toggle)
async def processar_toggle_submissoes(message: types.Message, state: FSMContext):
    """Liga ou desliga a moderação automática das submissões."""
    if not message.text or "Confirmar" not in message.text:
        await message.answer("Por favor, clique no botão para confirmar ou cancelar.")
        return

    dados = await state.get_data()
    acao = dados.get("acao_moderador_pub")

    config = ler_submissao_config()
    if acao in ("pausar", "retomar"):
        config["ativo"] = (acao == "retomar")
    else:
        config["ativo"] = not config.get("ativo", False)
    salvar_submissao_config(config)

    if config["ativo"]:
        icone = "▶️"
        status = "RETOMADO"
    else:
        icone = "⏸️"
        status = "PAUSADO"

    logger.info(f"⚙️ Status do Robô Moderador alterado para: {status}")
    await message.answer(f"{icone} O Robô Moderador foi <b>{status}</b> com sucesso.", parse_mode="HTML")
    await submenu_robo_moderador(message, state)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text == "Configurações do Robô de Rotina do Grupo Público ⏰")
async def gerenciar_rotina_publico(message: types.Message, state: FSMContext):
    """Rotinas do Grupo Público: tópicos alvo, janela e disparos por dia de cada uma, e a pausa."""
    dados = ler_config_rotina()
    
    # Nomes dos tópicos das rotinas: cache, nome salvo, papel do tópico (postagem/escuta), Geral ou "Tópico N"
    config_sub = ler_submissao_config()
    grupo_id = config_sub.get("grupo_id")
    grupo_id_str = str(grupo_id) if grupo_id else ""
    
    topico_escuta = config_sub.get("topico_envio")
    topico_escuta_str = str(topico_escuta) if topico_escuta else ""
    chave_escuta = f"{grupo_id_str}_{topico_escuta_str}"
    
    topico_vitrine = config_sub.get("topico_destino")
    topico_vitrine_str = str(topico_vitrine) if topico_vitrine else ""
    chave_vitrine = f"{grupo_id_str}_{topico_vitrine_str}"
    
    cache_nomes = ler_cache_nomes_grupos()
    
    nome_escuta = cache_nomes.get(chave_escuta) or config_sub.get("nome_topico_envio") or "Tópico de Escuta"
    icone_escuta = "✅" if chave_escuta in cache_nomes else "⏳"
    
    nome_vitrine = cache_nomes.get(chave_vitrine) or config_sub.get("nome_topico_destino") or "Tópico de Postagem"
    icone_vitrine = "✅" if chave_vitrine in cache_nomes else "⏳"

    topicos_rotina = config_sub.get("topicos_rotina", [])
    nomes_rotinas_salvos = config_sub.get("nomes_topicos_rotina", {})

    def resolver_nome_topico(numero_topico):
        t_str = str(numero_topico)
        for chave in (f"{grupo_id_str}_{t_str}", f"{grupo_id_str}:{t_str}"):
            if cache_nomes.get(chave):
                return cache_nomes[chave], "✅"

        nome = nomes_rotinas_salvos.get(t_str)
        if nome:
            return nome, "✅"

        if topico_vitrine_str and t_str == topico_vitrine_str:
            return nome_vitrine, icone_vitrine
        if topico_escuta_str and t_str == topico_escuta_str:
            return nome_escuta, icone_escuta

        if t_str == "1":
            return "Geral", "✅"

        return f"Tópico {t_str}", "⏳"

    if topicos_rotina:
        lista_exibicao = []
        for t in topicos_rotina:
            id_completo_topico = f"{grupo_id_str}_{t}"
            nome_t, icone_t = resolver_nome_topico(t)
            lista_exibicao.append(f"   {icone_t} {nome_clicavel(nome_t, id_completo_topico)} (<code>{id_completo_topico}</code>)")
        display_rotinas = "\n" + "\n".join(lista_exibicao)
    else:
        display_rotinas = "\n   ✅ <i>Chat Geral (Padrão)</i>"

    texto = "⏰ <b>Rotinas do Grupo Público</b>\n\n"
    texto += f"📢 <b>Alvos das Rotinas:</b>{display_rotinas}\n"
    texto += "<i>(Use o botão \"Gerenciar Alvos de Postagem 🎯\" para ativar ou desativar estes locais)</i>\n\n"
    
    config_pub = dados.get("link_grupo_publico", {"inicio": 9, "fim": 21, "frequencia": 2})
    config_princ = dados.get("promo_principal_publico", {"inicio": 10, "fim": 20, "frequencia": 1})
    config_vir = dados.get("promo_viral_publico", {"inicio": 10, "fim": 20, "frequencia": 1})
    config_ach = dados.get("promo_achadinhos_publico", {"inicio": 10, "fim": 20, "frequencia": 1})
    config_isca = dados.get("isca_cupons_publico", {"inicio": 10, "fim": 20, "frequencia": 1})
    
    texto += f"🔹 <b>Convite (Próprio Grupo) 🔗</b>\n   Janela: {config_pub['inicio']}h às {config_pub['fim']}h | {config_pub['frequencia']}x/dia\n\n"
    texto += f"🔹 <b>Promo Canal Principal 🌟</b>\n   Janela: {config_princ['inicio']}h às {config_princ['fim']}h | {config_princ['frequencia']}x/dia\n\n"
    texto += f"🔹 <b>Promo Canal Viral 💥</b>\n   Janela: {config_vir['inicio']}h às {config_vir['fim']}h | {config_vir['frequencia']}x/dia\n\n"
    texto += f"🔹 <b>Promo Central de Achadinhos 🏪</b>\n   Janela: {config_ach['inicio']}h às {config_ach['fim']}h | {config_ach['frequencia']}x/dia\n\n"
    texto += (f"🔹 <b>Isca de Cupons 🏷️</b>\n   Janela: {config_isca['inicio']}h às {config_isca['fim']}h | "
              f"{config_isca['frequencia']}x/dia\n\n")
    texto += linha_do_link_da_isca("isca_cupons_publico")

    texto_botao_pausa = "Retomar Rotinas ▶️" if dados.get("pausado_publico") else "Pausar Rotinas ⏸️"
    teclado = montar_teclado([
        [KeyboardButton(text="Editar Rotinas ✏️"), KeyboardButton(text="Disparos Manuais 🚀")],
        [KeyboardButton(text="Gerenciar Alvos de Postagem 🎯")],
        [KeyboardButton(text=texto_botao_pausa)],
        [KeyboardButton(text="Voltar às Automações do Público 🔙")]
    ])
    await message.answer(texto, reply_markup=teclado, parse_mode="HTML")
    await state.update_data(menu_origem="publico")
    await state.set_state(ConfigRotina.menu_principal)

@dp.message(ConfigRotina.menu_principal, F.text == "Voltar ao Painel Público 🔙")
async def voltar_pub_rotinas(message: types.Message, state: FSMContext):
    """Volta ao painel do Grupo Público."""
    await state.clear()
    await painel_submissoes(message, state)

@dp.message(SubmissaoAdminFluxo.menu_principal, F.text == "Definir Tópicos de Moderação 💬")
async def menu_edicao_grupo_publico(message: types.Message, state: FSMContext):
    """Tópicos de Moderação: escolha entre o tópico de escuta e o de postagem."""
    logger.info("⚙️ Acessando submenu modular de configuração de tópicos.")
    
    teclado = montar_teclado([
        [KeyboardButton(text="Editar Tópico de Escuta 💬"), KeyboardButton(text="Editar Tópico de Postagem 📤")],
        [KeyboardButton(text="Voltar às Configurações 🔙")]
    ])
    
    texto = (
        "💬 <b>Tópicos de Moderação</b>\n\n"
        "Defina os dois tópicos do Grupo Público em que o Robô Moderador atua:\n\n"
        "📥 <b>Tópico de Escuta:</b> o tópico que o robô fica vigiando. É onde os membros "
        "enviam os vídeos para serem analisados pela IA.\n\n"
        "📤 <b>Tópico de Postagem:</b> o tópico onde o robô publica automaticamente os vídeos "
        "que foram aprovados na análise.\n\n"
        "<i>(Os alvos das mensagens automáticas de divulgação ficam em ⚙️ Automações do Grupo Público › Rotinas do Público ⏰)</i>\n\n"
        "Selecione qual tópico deseja alterar:"
    )
    await message.answer(texto, parse_mode="HTML", reply_markup=teclado)
    await state.set_state(SubmissaoAdminFluxo.aguardando_selecao_edicao_grupo)

@dp.message(SubmissaoAdminFluxo.aguardando_selecao_edicao_grupo)
async def selecionar_campo_grupo_publico(message: types.Message, state: FSMContext):
    """Pede o link do tópico escolhido, com exemplo da configuração atual."""
    if message.text == "Voltar às Configurações 🔙":
        await state.set_state(SubmissaoAdminFluxo.menu_principal)
        await submenu_robo_moderador(message, state)
        return

    # O exemplo usa o grupo e os tópicos atuais
    config_atual = ler_submissao_config()
    grupo_id_atual = str(config_atual.get("grupo_id") or "")

    def montar_exemplo(topico_atual):
        if grupo_id_atual and topico_atual not in (None, ""):
            return f"<code>{grupo_id_atual}_{topico_atual}</code>"
        return "<code>-1001234567890_5</code>\n<i>(exemplo genérico: o grupo ainda não foi definido)</i>"

    opcoes = {
        "Editar Tópico de Escuta 💬": ("escuta",
            "📥 <b>Tópico de Escuta</b>\n\n"
            "Envie o Link ou o ID numérico do tópico onde os membros enviam os vídeos.\n\n"
            "<i>Exemplo atualizado com a sua configuração:</i>\n"
            f"{montar_exemplo(config_atual.get('topico_envio'))}"
        ),
        "Editar Tópico de Postagem 📤": ("vitrine",
            "📤 <b>Tópico de Postagem</b>\n\n"
            "Envie o Link ou o ID numérico do tópico onde o robô irá publicar automaticamente os vídeos aprovados.\n\n"
            "<i>Exemplo atualizado com a sua configuração:</i>\n"
            f"{montar_exemplo(config_atual.get('topico_destino'))}"
        )
    }
    
    selecao = opcoes.get(message.text)
    if not selecao:
        await message.answer("⚠️ Use os botões abaixo para escolher o que editar.")
        return
        
    campo, pergunta = selecao
    await state.update_data(campo_edicao_grupo=campo, nome_campo_visual=message.text)
    
    await message.answer(pergunta, parse_mode="HTML", reply_markup=teclado_cancelar)
    await state.set_state(SubmissaoAdminFluxo.aguardando_novo_valor_grupo)

@dp.message(SubmissaoAdminFluxo.aguardando_novo_valor_grupo)
async def receber_novo_valor_grupo(message: types.Message, state: FSMContext):
    """
    Lê o tópico (escuta/postagem: grupo e tópico; rotina: lista de tópicos) e pede
    confirmação. Sem conseguir validar no Telegram, extrai os IDs do link.
    """
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await menu_edicao_grupo_publico(message, state)
        return

    data = await state.get_data()
    campo = data.get("campo_edicao_grupo")
    texto_usuario = message.text.strip()
    
    msg_status = await message.answer("⏳ Validando entrada...", reply_markup=teclado_cancelar)

    if campo not in ("escuta", "vitrine", "rotina"):
        await msg_status.delete()
        await message.answer("⚠️ Sessão de edição expirada. Selecione novamente o que deseja editar.")
        await menu_edicao_grupo_publico(message, state)
        return

    if campo in ["escuta", "vitrine"]:
        sucesso, id_final, nome = await validar_e_formatar_alvo(bot, texto_usuario)
        await msg_status.delete()
        
        if sucesso:
            if ":" in id_final:
                grupo_id, topico_id = id_final.split(":")
            else:
                grupo_id = id_final
                topico_id = "0"
            
            salvar_nome_grupo(grupo_id, nome)
            await state.update_data(novo_grupo_id=grupo_id, novo_topico_id=int(topico_id))
            texto_conf = f"✅ Canal/Tópico encontrado: <b>{nome}</b> (ID: <code>{topico_id}</code>)\n\nDeseja confirmar e salvar esta alteração?"
        else:
            import re
            if "t.me/c/" in texto_usuario:
                so_num = re.search(r't\.me/c/(\d+)', texto_usuario)
                grupo_id = f"-100{so_num.group(1)}" if so_num else texto_usuario
                # Link de mensagem (.../<tópico>/<mensagem>): o tópico é o segundo número, não o
                # último.
                m_link = re.search(r't\.me/c/(\d+)/(\d+)(?:/(\d+))?', texto_usuario)
                topico_id = m_link.group(2) if m_link else "0"
            else:
                grupo_id = texto_usuario
                topico_id = "0"
                
            await state.update_data(novo_grupo_id=grupo_id, novo_topico_id=int(topico_id))
            texto_conf = f"⚠️ O bot não encontrou este chat na base. Os IDs extraídos foram:\nGrupo: <code>{grupo_id}</code>\nTópico: <code>{topico_id}</code>\n\nDeseja forçar o salvamento mesmo assim?"

    elif campo == "rotina":
        await msg_status.delete()
        if texto_usuario == "0":
            topicos_finais = []
            texto_conf = "✅ Você definiu que as rotinas irão para o <b>Chat Geral (Padrão)</b>.\n\nDeseja confirmar esta alteração?"
        else:
            # Outra entrada para a mesma config 'topicos_rotina': usa o extrair_id_topico do
            # "Gerenciar Alvos" para os dois caminhos lerem o link do mesmo jeito.
            grupo_id_rot = str(ler_submissao_config().get("grupo_id") or "")
            topicos_finais = []
            problemas = []
            for entrada in texto_usuario.split(","):
                topico, erro = extrair_id_topico(entrada, grupo_id_rot)
                if erro:
                    problemas.append(erro)
                elif topico and topico != "0" and topico not in topicos_finais:
                    topicos_finais.append(topico)

            if problemas or not topicos_finais:
                detalhe = ("\n• " + "\n• ".join(problemas)) if problemas else ""
                await message.answer(
                    "⚠️ <b>Não consegui ler os alvos.</b>" + detalhe +
                    "\n\nCole o <b>link do tópico</b> (toque no nome do tópico → Copiar Link), "
                    "separando por vírgula se forem vários, ou envie <b>0</b> para o Chat Geral.",
                    parse_mode="HTML", reply_markup=teclado_cancelar
                )
                return

            texto_conf = f"✅ Tópicos de rotina extraídos: <code>{', '.join(topicos_finais)}</code>\n<i>(Os nomes reais serão sincronizados em background pelo Userbot)</i>\n\nDeseja confirmar esta alteração?"

        await state.update_data(novos_topicos_rotina=topicos_finais)

    teclado_conf = teclado_aprovar_cancelar
    await message.answer(texto_conf, parse_mode="HTML", reply_markup=teclado_conf)
    await state.set_state(SubmissaoAdminFluxo.aguardando_confirmacao_grupo)

@dp.message(SubmissaoAdminFluxo.aguardando_confirmacao_grupo)
async def confirmar_salvamento_grupo(message: types.Message, state: FSMContext):
    """Grava o tópico confirmado na config de submissão."""
    if message.text == "Cancelar ❌":
        await message.answer("Operação cancelada.")
        await menu_edicao_grupo_publico(message, state)
        return
        
    if message.text != "Aprovar ✅":
        await message.answer("Por favor, clique em Aprovar ou Cancelar.")
        return

    data = await state.get_data()
    campo = data.get("campo_edicao_grupo")
    
    config = ler_submissao_config()
    
    if campo == "escuta":
        config["grupo_id"] = data.get("novo_grupo_id")
        config["topico_envio"] = data.get("novo_topico_id")
    elif campo == "vitrine":
        config["grupo_id"] = data.get("novo_grupo_id")
        config["topico_destino"] = data.get("novo_topico_id")
    elif campo == "rotina":
        config["topicos_rotina"] = data.get("novos_topicos_rotina")

    salvar_submissao_config(config)
    
    logger.info(f"✅ Painel Público: Configuração '{campo}' atualizada com sucesso.")
    await message.answer("✅ <b>Configuração atualizada com sucesso!</b>", parse_mode="HTML")
    
    await painel_submissoes(message, state)

# --- Painel fixo de submissão (aberto a todos) ---
from aiogram.filters import Command

TEXTO_BOTAO_OFERTAS = (
    "👋 <b>Divulgue a sua oferta aqui!</b>\n\n"
    "Toque no botão abaixo e um painel só seu vai abrir. É só mandar:\n\n"
    "🎥 O <b>vídeo</b> do produto\n"
    "🔶 O seu <b>link da Shopee</b>\n"
    "⬛ O seu <b>link do TikTok</b>\n\n"
    "<i>Os dois links são bem-vindos, mas basta um deles para publicar.</i>\n\n"
    "Pode enviar na ordem que quiser — o painel marca sozinho o que já chegou.\n\n"
    "<i>💡 Deixe o link já copiado antes de começar: você tem 3 minutos a cada envio.</i>\n"
    "<i>✅ As ofertas aprovadas pela nossa IA vão para o mural com os seus créditos!</i>"
)

# O painel de submissão fica sempre como a última mensagem do tópico: é recriado
# embaixo e o anterior, apagado.
_lock_botao_ofertas = asyncio.Lock()

# O Telegram só deixa o bot apagar mensagem com menos de 48 h: o painel é renovado
# quando faz 24 h, para o anterior sempre poder sair e ficar um só no tópico.
# Decisão do Rafael: DECISOES.md, Grupo Público e Achadinhos.
IDADE_RENOVAR_PAINEL = timedelta(hours=24)

def teclado_do_envio():
    """O botão do painel fixo de submissão."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Iniciar Postagem de Oferta", callback_data="iniciar_wizard_oferta")]])


async def conferir_botao_ofertas_ao_ligar():
    """
    Ao ligar: o painel fixo de submissão que ainda está no tópico fica onde está, só com o texto de agora; o que não está
    mais lá é mandado de novo. Mandar um painel a cada reinício deixava "mensagem não lida" para os membros, sem nada
    novo, uma vez por deploy. Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Grupo Público e Achadinhos.
    """
    config = ler_submissao_config()
    if config.get("grupo_id") and config.get("msg_botao_ofertas"):
        try:
            await bot.edit_message_text(TEXTO_BOTAO_OFERTAS, chat_id=config["grupo_id"], message_id=int(config["msg_botao_ofertas"]),
                                        parse_mode="HTML", reply_markup=teclado_do_envio())
            return
        except Exception as e:
            erro = str(e).lower()
            if not any(sumiu in erro for sumiu in ("not found", "can't be edited", "message_id_invalid")):
                if "message is not modified" not in erro:
                    logger.warning(f"⚠️ [Painel Fixo] Não consegui conferir o painel de submissão: {type(e).__name__}")
                return
            logger.info("📌 [Painel Fixo] O painel de submissão não está mais no tópico: vai um novo.")
    await reenviar_botao_ofertas()


async def reenviar_botao_ofertas():
    """Recria o painel fixo de submissão no fim do tópico de escuta e o fixa."""
    async with _lock_botao_ofertas:
        config = ler_submissao_config()
        grupo_id = config.get("grupo_id")
        topico_envio = config.get("topico_envio")

        if not grupo_id or topico_envio is None:
            logger.warning("⚠️ [Painel Fixo] Grupo ou Tópico de Escuta não configurado. Reenvio abortado.")
            return

        thread_param = int(topico_envio) if int(topico_envio) not in (0, 1) else None

        try:
            msg = await bot.send_message(
                chat_id=grupo_id,
                text=TEXTO_BOTAO_OFERTAS,
                reply_markup=teclado_do_envio(),
                parse_mode="HTML",
                message_thread_id=thread_param,
                disable_notification=True
            )
        except Exception as e:
            logger.error(f"❌ [Painel Fixo] Falha ao reenviar o painel de submissão: {e}")
            return

        # Só apaga o anterior depois que o novo está no ar: o tópico nunca fica sem painel
        msg_antiga = config.get("msg_botao_ofertas")
        if msg_antiga and msg_antiga != msg.message_id:
            try:
                await bot.delete_message(chat_id=grupo_id, message_id=int(msg_antiga))
            except Exception as e:
                logger.warning(f"⚠️ [Painel Fixo] Não consegui apagar o painel anterior (ID {msg_antiga}): "
                               f"{type(e).__name__}. Ele fica duplicado no tópico até ser apagado à mão.")

        config["msg_botao_ofertas"] = msg.message_id
        config["msg_botao_ofertas_em"] = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
        salvar_submissao_config(config)

        # Fixa sem notificação. O pin do anterior cai sozinho quando ele é apagado.
        try:
            await bot.pin_chat_message(
                chat_id=grupo_id,
                message_id=msg.message_id,
                disable_notification=True
            )
        except Exception as e:
            logger.warning(f"⚠️ [Painel Fixo] Não consegui fixar: {e}")

        logger.info(f"📌 [Painel Fixo] Painel de submissão recriado no fim do tópico (ID {msg.message_id}).")

@registro_processos.anotar("bot_mestre", "botão de ofertas")
async def renovar_botao_ofertas_velho(agora=None):
    """Job de hora em hora: recria o painel de submissão que já fez IDADE_RENOVAR_PAINEL."""
    config = ler_submissao_config()
    if not config.get("msg_botao_ofertas"):
        return
    agora = agora or datetime.now(fuso_horario)
    try:
        criado = datetime.strptime(config.get("msg_botao_ofertas_em") or "", "%Y-%m-%d %H:%M:%S")
        criado = criado.replace(tzinfo=fuso_horario)
    except ValueError:
        criado = None  # painel de antes da renovação: idade desconhecida, renova já
    if criado and agora - criado < IDADE_RENOVAR_PAINEL:
        return
    logger.info("🔁 [Painel Fixo] Painel de submissão com 24 h: renovando para o anterior poder ser apagado.")
    await reenviar_botao_ofertas()

@dp.message(F.pinned_message | F.new_chat_photo)
async def limpar_aviso_fixacao(message: types.Message):
    """Apaga o aviso de serviço "fixou uma mensagem" e o da foto nova do grupo (apresentacao_canais)."""
    # O aviso "fixou uma mensagem" se acumularia a cada recriação do painel.
    try: await message.delete()
    except Exception: pass

@dp.channel_post(F.pinned_message | F.new_chat_photo | F.new_chat_title, F.chat.id.in_({GRUPO_ID, GRUPO_VIRAL_ID}))
async def limpar_aviso_fixacao_no_canal(message: types.Message):
    """Os avisos de serviço do Canal Afiliados e do Viral: a mensagem fixada "Comece por aqui", a foto e o nome trocados."""
    try: await message.delete()
    except Exception: pass

@dp.message(Command("botao_ofertas"))
async def gerar_botao_permanente(message: types.Message):
    """/botao_ofertas: recria o painel fixo de submissão e apaga o comando."""
    logger.info(f"📥 Solicitada criação do botão público no tópico. Usuário: {message.from_user.id}")
    
    await reenviar_botao_ofertas()
            
    try: 
        await message.delete()
    except Exception: 
        pass

# --- Submissão pública: painel guiado por botões ---

import asyncio

def checar_permissao_topico(message: types.Message):
    """
    (True, config) se a mensagem é do tópico de escuta do Grupo Público, com a moderação
    ligada e de um usuário (não bot); senão (False, None).
    """
    config = ler_submissao_config()
    if not config.get("ativo"): 
        return False, None
    grupo_id = config.get("grupo_id")
    topico_envio = config.get("topico_envio")
    if not grupo_id or topico_envio is None: 
        return False, None
        
    chat_id_str = str(message.chat.id)
    if chat_id_str != str(grupo_id) and chat_id_str.replace("-100", "") != str(grupo_id).replace("-100", ""): 
        return False, None
    if str(message.message_thread_id or 0) != str(topico_envio): 
        return False, None
    if message.from_user.is_bot: 
        return False, None  # outros bots: evita loop
        
    return True, config

# Cronômetro do painel
TEMPO_LIMITE_WIZARD = 180          # segundos por passo (reinicia a cada etapa)
INTERVALO_CRONOMETRO_WIZARD = 15   # de quanto em quanto a contagem é atualizada na tela

def texto_com_cronometro(texto_base, restante=None):
    """Anexa a linha do cronômetro ao texto do passo."""
    if restante is None:
        restante = TEMPO_LIMITE_WIZARD
    minutos, segundos = divmod(max(0, int(restante)), 60)
    return f"{texto_base}\n\n⏱️ <b>Tempo restante para envio:</b> {minutos:02d}:{segundos:02d}"

async def armar_cronometro_wizard(chat_id, message_id, thread_id, state: FSMContext, texto_base, teclado):
    """
    Registra o passo atual e dispara a contagem regressiva.
    Cada passo gera uma sessão nova: o cronômetro antigo detecta a troca e se encerra sozinho,
    então o tempo reinicia a cada etapa sem sobrepor edições.
    """
    sessao_id = f"{message_id}_{int(datetime.now(fuso_horario).timestamp() * 1000)}"
    await state.update_data(
        msg_wizard_id=message_id,
        texto_wizard_base=texto_base,
        sessao_wizard_id=sessao_id
    )
    criar_task(cronometro_sessao_wizard(chat_id, message_id, thread_id, state, sessao_id, teclado))

async def cronometro_sessao_wizard(chat_id, message_id, thread_id, state: FSMContext, sessao_id, teclado):
    """Edita a mensagem do passo a cada intervalo, descontando o tempo. Ao zerar, cancela a sessão."""
    restante = TEMPO_LIMITE_WIZARD

    while restante > INTERVALO_CRONOMETRO_WIZARD:
        await asyncio.sleep(INTERVALO_CRONOMETRO_WIZARD)
        restante -= INTERVALO_CRONOMETRO_WIZARD

        data = await state.get_data()
        # Mudou de passo ou cancelou: este cronômetro acaba. Fica no log porque uma saída
        # muda aqui pareceria uma task morta.
        sessao_atual = data.get("sessao_wizard_id")
        if sessao_atual != sessao_id:
            motivo = "sessão trocada" if sessao_atual else "FSM limpo (state.clear)"
            logger.info(f"⏹️ [Cronômetro] Encerrando sessão {sessao_id}: {motivo}. Restavam {restante}s.")
            return

        texto_base = data.get("texto_wizard_base")
        if not texto_base:
            logger.warning(f"⚠️ [Cronômetro] Sessão {sessao_id} sem texto_wizard_base. Encerrando.")
            return

        try:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=message_id,
                text=texto_com_cronometro(texto_base, restante),
                parse_mode="HTML",
                reply_markup=teclado
            )
        except Exception as e:
            # Falha que se repete congela o painel na tela com a task viva: vira log.
            # "message is not modified" é normal e fica quieto.
            if "not modified" not in str(e).lower():
                logger.warning(f"⚠️ [Cronômetro] Falha ao editar painel {message_id} ({restante}s restantes): {type(e).__name__}: {e}")

    await asyncio.sleep(restante)

    data = await state.get_data()
    if data.get("sessao_wizard_id") != sessao_id:
        return

    # Já tem vídeo e pelo menos um link: em vez de descartar, pergunta antes (1 min).
    if data.get("video_file_id") and (data.get("link_shopee") or data.get("link_tiktok")):
        await abrir_confirmacao_expiracao(chat_id, message_id, thread_id, state)
        return

    # Expirou sem material suficiente: limpa a sessão, apaga o painel e avisa (o aviso some sozinho)
    await state.clear()
    await apagar_painel(chat_id, message_id)

    mencao = data.get("mencao_wizard") or "membro"
    try:
        aviso = await bot.send_message(
            chat_id,
            f"⌛ <b>Tempo esgotado, {mencao}!</b>\n\nA sua submissão foi cancelada por inatividade. "
            "É só tocar em <b>🎬 Iniciar Postagem de Oferta</b> no painel abaixo para começar de novo.",
            parse_mode="HTML",
            message_thread_id=thread_id
        )
        await asyncio.sleep(20)
        await aviso.delete()
    except Exception:
        pass

# --- Resgate depois do prazo (1 minuto extra) ---
TEMPO_CONFIRMACAO_EXPIRACAO = 60        # segundos para o membro decidir
INTERVALO_CRONOMETRO_CONFIRMACAO = 10   # de quanto em quanto a contagem é atualizada

def teclado_confirmacao_expiracao(dono_id):
    """Botões da pergunta de resgate. Só o dono da sessão pode responder."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Publicar agora 🚀", callback_data=f"wz_concluir:{dono_id}")],
        [InlineKeyboardButton(text="Cancelar ❌", callback_data=f"cancelar_wizard:{dono_id}")]
    ])

def texto_confirmacao_expiracao(data, restante=None):
    """Aviso de prazo esgotado. Não pergunta se quer cancelar: anuncia a publicação."""
    if restante is None:
        restante = TEMPO_CONFIRMACAO_EXPIRACAO
    minutos, segundos = divmod(max(0, int(restante)), 60)

    mencao = data.get("mencao_wizard") or "membro"
    tem_shopee = bool(data.get("link_shopee"))
    tem_tiktok = bool(data.get("link_tiktok"))

    return (
        f"⏱️ <b>{mencao}, o seu tempo de envio terminou!</b>\n\n"
        "Mas relaxa — está tudo salvo:\n\n"
        "✅ Vídeo\n"
        f"{'✅' if tem_shopee else '🔶'} Link da <b>Shopee</b>\n"
        f"{'✅' if tem_tiktok else '⬛'} Link do <b>TikTok</b>\n\n"
        f"🚀 <b>Vou publicar a sua oferta em {minutos:02d}:{segundos:02d}.</b>\n\n"
        "💡 <i>Quer incluir mais um link antes? Cole aqui no chat que eu espero.</i>"
    )

async def abrir_confirmacao_expiracao(chat_id, message_id, thread_id, state: FSMContext):
    """Transforma o painel expirado na pergunta de resgate e arma o prazo de 1 minuto."""
    data = await state.get_data()
    dono_id = data.get("dono_wizard")
    if not dono_id:
        return

    # A confirmação vira a sessão ativa: os cronômetros antigos param e, se o membro
    # mexer no painel, esta contagem também para.
    sessao_conf = f"conf_{message_id}_{int(datetime.now(fuso_horario).timestamp() * 1000)}"
    await state.update_data(sessao_wizard_id=sessao_conf)

    teclado = teclado_confirmacao_expiracao(dono_id)
    try:
        await bot.edit_message_text(
            chat_id=chat_id, message_id=message_id,
            text=texto_confirmacao_expiracao(data),
            parse_mode="HTML", reply_markup=teclado
        )
    except Exception:
        pass

    logger.info(f"🛟 [Wizard] Prazo esgotado com material completo. Pergunta de resgate aberta para o dono {dono_id}.")
    criar_task(cronometro_confirmacao_expiracao(chat_id, message_id, thread_id, state, sessao_conf, teclado))

async def cronometro_confirmacao_expiracao(chat_id, message_id, thread_id, state: FSMContext, sessao_conf, teclado):
    """1 minuto para decidir. Silêncio absoluto = publicação automática da oferta."""
    restante = TEMPO_CONFIRMACAO_EXPIRACAO

    while restante > INTERVALO_CRONOMETRO_CONFIRMACAO:
        await asyncio.sleep(INTERVALO_CRONOMETRO_CONFIRMACAO)
        restante -= INTERVALO_CRONOMETRO_CONFIRMACAO

        data = await state.get_data()
        # Respondeu, cancelou ou mandou item novo: esta contagem para
        if data.get("sessao_wizard_id") != sessao_conf:
            return

        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id,
                text=texto_confirmacao_expiracao(data, restante),
                parse_mode="HTML", reply_markup=teclado
            )
        except Exception:
            pass

    await asyncio.sleep(restante)

    data = await state.get_data()
    if data.get("sessao_wizard_id") != sessao_conf:
        return

    # Sem resposta: publica a oferta pronta em vez de jogá-la fora.
    logger.info(f"🚀 [Wizard] Prazo de resgate esgotado. Publicando automaticamente a oferta de {data.get('dono_wizard')}.")
    await wizard_publicar_oferta(None, state, chat_forcado=chat_id, mencao_forcada=data.get("mencao_wizard"))

# --- Buscador de produtos ---
# O membro escreve o que procura no tópico e recebe três opções da Shopee com link
# de afiliado. Três, e não "o menor preço": a API busca por palavra-chave só na
# Shopee, então não dá para afirmar menor preço do mercado nem que dois resultados
# são o mesmo item. Melhor mostrar as opções e a faixa e deixar o membro escolher.
BUSCA_GRUPO_ID = -1004460669033
BUSCA_TOPICO_ID = 1  # 1 = General; 0 desliga o buscador
BUSCA_LIMPAR_AVISOS = True   # apaga "Fulano entrou no grupo" do General
BUSCA_LIMITE_DIARIO = 10     # por membro
BUSCA_MIN_CARACTERES = 3
BUSCA_NOTA_MINIMA = 4.0  # descarta anúncio com nota baixa
BUSCA_RESULTADOS_API = 30
# Só os N primeiros por relevância entram na escolha das três opções. Sem esse
# corte o "mais barato" pega a cauda: em "fone bluetooth", capinha a R$ 2,90.
BUSCA_JANELA_RELEVANCIA = 25
BUSCA_VENDAS_MINIMAS = 20    # corta anúncio novo sem histórico
BUSCA_DEBOUNCE_PAINEL = 5    # minutos de silêncio antes de recriar o painel
BUSCA_MINUTOS_APAGAR_FALHA = 3  # busca que não deu em nada some junto com a pergunta


def _iniciar_tabela_buscas():
    """Cria a tabela do limite diário de buscas por membro."""
    try:
        with db.conexao() as conexao:
            conexao.execute("""
                CREATE TABLE IF NOT EXISTS buscas_diarias (
                    user_id INTEGER,
                    data TEXT,
                    total INTEGER DEFAULT 0,
                    PRIMARY KEY (user_id, data)
                )
            """)
    except Exception as e:
        logger.error(f"❌ [Busca] Falha ao criar tabela: {e}")


def contar_buscas_hoje(user_id):
    """Buscas do membro hoje (0 se der erro)."""
    try:
        hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
        with db.conexao() as conexao:
            cursor = conexao.cursor()
            cursor.execute("SELECT total FROM buscas_diarias WHERE user_id = ? AND data = ?", (user_id, hoje))
            r = cursor.fetchone()
        return r[0] if r else 0
    except Exception:
        return 0


def registrar_busca(user_id):
    """Soma uma busca ao membro no dia."""
    try:
        hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
        with db.conexao() as conexao:
            conexao.execute("""
                INSERT INTO buscas_diarias (user_id, data, total) VALUES (?, ?, 1)
                ON CONFLICT(user_id, data) DO UPDATE SET total = total + 1
            """, (user_id, hoje))
    except Exception as e:
        logger.error(f"❌ [Busca] Falha ao registrar: {e}")


# Conectivos não entram na deduplicação: sem isso "De Ouvido ... De Longa
# Duração" perde o segundo "De" e a frase quebra.
_CONECTIVOS_TITULO = {"de","da","do","das","dos","com","para","por","e","em",
                      "no","na","a","o","as","os","um","uma","sem","ao","aos"}


def limpar_nome_produto(nome, limite=999):
    """Vendedor da Shopee empilha palavra-chave no título: 'Chinelo Bebê Chinelo
    Infantil Baby Chinelo Baby Chinelo Bebe'. Remove a repetição (ignorando
    acento e caixa) e corta em fronteira de palavra, nunca no meio. O título que já vem
    cortado do anúncio ("Porta Joias (Sem Ca") perde o parêntese que não fecha, e o acento que
    o vendedor esqueceu volta: "Relogio Feminino" foi ao Achadinhos em 27/12/2026."""
    palavras = re.sub(r"\s+(?=[,;:.](\s|$))", "", str(nome or "")).split()
    vistas, saida = set(), []
    for p in palavras:
        chave = unicodedata.normalize("NFKD", p.lower()).encode("ascii", "ignore").decode()
        chave = re.sub(r"[^a-z0-9]", "", chave)
        if chave and chave not in _CONECTIVOS_TITULO:
            if chave in vistas:
                continue
            vistas.add(chave)
        saida.append(p)

    texto = " ".join(saida)
    if len(texto) > limite:
        texto = texto[:limite].rsplit(" ", 1)[0]

    texto = re.sub(r"\s*[(\[][^()\[\]]*$", "", texto)

    # Tira conectivo pendurado no fim ("... Bluetooth De…") e o sinal que ele deixa solto
    partes = texto.rstrip(" -–|/,+&").split()
    while partes and re.sub(r"[^a-z0-9]", "", partes[-1].lower()) in _CONECTIVOS_TITULO:
        partes.pop()
    texto = " ".join(partes)

    return com_os_acentos(texto, nome)


def _preco_num(oferta, campo="priceMin"):
    """priceMin por padrão: é o preço de entrada do produto. O campo 'price'
    sozinho engana quando há variação — o membro vê R$ 18,98 e na variante que
    ele quer custa R$ 23,98."""
    try:
        v = float(str(oferta.get(campo) or oferta.get("price")).replace(",", "."))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _faixa_preco(oferta):
    """Devolve 'R$ 18,98' ou 'R$ 18,98 a R$ 23,98' quando o produto tem variação."""
    minimo = _preco_num(oferta, "priceMin")
    maximo = _preco_num(oferta, "priceMax")
    if minimo is None:
        return None
    if maximo is None or abs(maximo - minimo) < 0.01:
        return formatar_brl(minimo)
    return f"{formatar_brl(minimo)} a {formatar_brl(maximo)}"


def detalhes_da_oferta(oferta):
    """
    A linha embaixo do nome no Buscador: a faixa de preço, a nota, os vendidos e o desconto (de 5% para cima); e, quando
    o preço de agora é o menor que os robôs viram, a frase do precos_vistos na linha de baixo.
    """
    try:
        taxa = int(oferta.get("priceDiscountRate") or 0)
    except (TypeError, ValueError):
        taxa = 0
    try:
        nota = float(oferta.get("ratingStar") or 0)
    except (TypeError, ValueError):
        nota = 0
    try:
        vendas = int(float(oferta.get("sales") or 0))
    except (TypeError, ValueError):
        vendas = 0

    faixa = _faixa_preco(oferta)
    detalhes = [faixa] if faixa else []
    if nota:
        detalhes.append(f"⭐ {nota:.1f}")
    if vendas:
        detalhes.append(f"{vendas:,} vendidos".replace(",", "."))
    if taxa and taxa >= 5:
        detalhes.append(f"-{taxa}%")
    return "\n".join(linha for linha in ("  ·  ".join(detalhes), precos_vistos.frase(oferta)) if linha)


def escolher_destaques(ofertas):
    """Devolve (lista de (rótulo, oferta), menor_preco, maior_preco).

    Três ângulos cobrem intenções de compra diferentes: quem quer gastar pouco,
    quem quer segurança e quem quer pechincha. Sem repetir o mesmo item.
    """
    # A API já devolve em ordem de relevância (sortType=1). Cortar a cauda aqui
    # é o que impede o "mais barato" de puxar item que nada tem a ver.
    pool = ofertas[:BUSCA_JANELA_RELEVANCIA]

    validos = []
    for o in pool:
        if _preco_num(o) is None:
            continue
        try:
            nota = float(o.get("ratingStar") or 0)
        except (TypeError, ValueError):
            nota = 0
        # Nota 0 costuma ser produto novo sem avaliação: passa. Nota baixa, não.
        if nota and nota < BUSCA_NOTA_MINIMA:
            continue
        if int(o.get("sales") or 0) < BUSCA_VENDAS_MINIMAS:
            continue
        validos.append(o)

    if not validos:
        return [], None, None

    escolhas, usados = [], set()

    def pegar(rotulo, chave, reverso=True, entre=validos):
        candidatos = [o for o in entre if str(o.get("itemId")) not in usados]
        if not candidatos:
            return
        melhor = sorted(candidatos, key=chave, reverse=reverso)[0]
        usados.add(str(melhor.get("itemId")))
        escolhas.append((rotulo, melhor))

    # O anúncio que só é barato por causa de um acessório (a meia no anúncio do sapato) não é o mais barato.
    do_produto = [o for o in validos if not precos_vistos.preco_de_acessorio(o)] or validos
    pegar("💰 <b>MAIS BARATO</b>", lambda o: _preco_num(o), reverso=False, entre=do_produto)
    # 'sales' só existe se a query do api_shopee.py pedir. Sem ele o critério
    # continua funcionando, só perde o desempate por volume de vendas.
    pegar("⭐ <b>MELHOR AVALIADO</b>", lambda o: (float(o.get("ratingStar") or 0), int(o.get("sales") or 0)))
    pegar("🔥 <b>MAIOR DESCONTO</b>", lambda o: int(o.get("priceDiscountRate") or 0))

    precos = [_preco_num(o) for o in do_produto]
    return escolhas, min(precos), max(precos)


async def montar_resposta_busca(termo, ofertas, total_bruto):
    """
    Texto da resposta: as três opções com link de afiliado, preço, nota e vendas, e a
    faixa de preço das opções. None se nada passou no filtro.
    """
    escolhas, menor, maior = escolher_destaques(ofertas)
    if not escolhas:
        return None

    linhas = [f"🔎 <b>{termo}</b> · {total_bruto} resultados\n"]

    for rotulo, oferta in escolhas:
        nome = oferta.get("productName", "Produto")
        link = await converter_link_shopee(oferta.get("productLink"), [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.BUSCA])

        linhas.append(rotulo)
        linhas.append(f"<a href='{link}'>{html_escape(limpar_nome_produto(nome), quote=False)}</a>")
        linhas.append(detalhes_da_oferta(oferta))
        linhas.append("")

    if menor and maior and maior > menor:
        # "Entre as opções que separei": a faixa é só dos itens que passaram no filtro,
        # não dos 30 que a API devolveu.
        linhas.append(f"<i>Entre as opções que separei, os preços vão de {formatar_brl(menor)} a {formatar_brl(maior)}.</i>")

    return "\n".join(linhas)


def texto_do_link_colado(link, dados):
    """
    A resposta ao link da Shopee colado no tópico: o mesmo produto, com o link de afiliado no nome e a linha
    de preço, nota e vendidos, como cada opção da busca. Sem os dados do produto (página que não é produto,
    como loja, categoria ou cupons, ou a API sem resposta), só o link da mesma página.
    """
    if dados and dados.get("productName"):
        linhas = ["🔗 <b>Produto que você mandou</b>\n",
                  f"<a href='{link}'>{html_escape(limpar_nome_produto(dados.get('productName')), quote=False)}</a>"]
        detalhes = detalhes_da_oferta(dados)
        if detalhes:
            linhas.append(detalhes)
        return "\n".join(linhas)
    return f"🔗 <b>Link que você mandou</b>\n\n<a href='{link}'>Abrir na Shopee</a>"


async def responder_link_colado(message, link_colado):
    """
    O link da Shopee que o membro cola no tópico do Buscador volta como o mesmo produto (ou a mesma página),
    com o link de afiliado e a etiqueta da busca, em vez de virar palavras de busca (P375 1). O link curto
    é aberto antes, para o link novo levar ao produto. Sem a conversão, a resposta é a falha que some com a
    pergunta, nunca o link que o membro colou (que pode ser de outro afiliado). True se o link foi entregue.
    """
    # Decisão do Rafael (P375 1): DECISOES.md, Buscador de produtos.
    procurando = await message.reply("🔗 Gerando o seu link...")
    try:
        destino = await api_shopee.link_para_converter(link_colado)
        convertido = await converter_link_shopee(destino, [api_shopee.ETIQUETA_ACHADINHOS, etiquetas_dos_links.BUSCA])
        if not convertido or convertido in (destino, link_colado):
            await procurando.edit_text(
                "😕 Não consegui gerar o link desse produto agora.\n\n"
                f"<i>Tente de novo daqui a pouco. Esta tentativa some em {BUSCA_MINUTOS_APAGAR_FALHA} minutos.</i>",
                parse_mode="HTML"
            )
            criar_task(_apagar_busca_falha(message.chat.id, [procurando.message_id, message.message_id]))
            logger.warning(f"⚠️ [Busca] Link colado sem conversão ({api_shopee.tipo_de_link(destino)}).")
            return False
        dados = await api_shopee.dados_do_produto(destino)
        # O id do produto vem do link aberto: com ele, o preço dá para acompanhar (avisos_de_preco).
        produto = api_shopee.produto_do_link(destino)
        await procurando.edit_text(texto_do_link_colado(convertido, dados), parse_mode="HTML", disable_web_page_preview=True,
                                   reply_markup=botao_do_aviso(procurando.message_id, [dict(dados, itemId=produto.rsplit("/", 1)[-1])]
                                                               if dados and produto else []))
        logger.info(f"✅ [Busca] Link colado entregue ({api_shopee.tipo_de_link(destino)}).")
        return True
    except Exception as e:
        logger.error(f"❌ [Busca] Falha no link colado: {type(e).__name__}")
        registrar_erro_json(f"buscador_produtos (link colado): {e}", origem="bot_mestre.py")
        try:
            await procurando.edit_text(
                f"⚠️ Deu problema ao gerar o link. Tente de novo em alguns instantes.\n\n"
                f"<i>Esta tentativa some em {BUSCA_MINUTOS_APAGAR_FALHA} minutos.</i>",
                parse_mode="HTML"
            )
            criar_task(_apagar_busca_falha(message.chat.id, [procurando.message_id, message.message_id]))
        except Exception:
            pass
        return False


def botao_do_aviso(mensagem, ofertas):
    """O Me avise se baixar 🔔 embaixo da resposta do Buscador, com os produtos dela guardados; None quando nenhum dá para acompanhar."""
    return avisos_de_preco.teclado() if avisos_de_preco.guardar_resposta(mensagem, avisos_de_preco.itens_das(ofertas)) else None


async def conferir_avisos_de_preco(agora=None):
    """O preço dos produtos de quem tocou no Me avise se baixar 🔔: de manhã, à noite e, nas datas duplas, logo depois da 0h, sem som."""
    agora = agora or datetime.now(fuso_horario)
    if avisos_de_preco.e_hora(agora):
        await avisos_de_preco.conferir(bot, BUSCA_GRUPO_ID, detalhes_da_oferta, agora, sem_som=agora.hour == 0)


# A linha do link colado (P376 1): o membro que já achou o produto no app sabe que pode colar o link
# (responder_link_colado, P375 1). Decisão do Rafael: DECISOES.md, Buscador de produtos.
TEXTO_PAINEL_BUSCA = (
    "🔎 <b>Escreva aqui o que você procura</b>\n\n"
    "Mande o nome do produto neste tópico e eu vasculho a Shopee para você.\n\n"
    "🔗 <b>Já achou um produto?</b> Cole o link da Shopee aqui e eu mostro a nota, as vendas e o preço.\n\n"
    "<b>Quanto mais específico, melhor</b>\n"
    "• <code>fone bluetooth</code> → genérico demais\n"
    "• <code>fone bluetooth com cancelamento de ruido</code> → bem melhor\n\n"
    "<b>Você recebe três opções</b>\n"
    "💰 <b>Mais barato</b> — para gastar pouco\n"
    "⭐ <b>Melhor avaliado</b> — para não errar\n"
    "🔥 <b>Maior desconto</b> — a pechincha da busca\n\n"
    "🔔 <b>Não tem pressa?</b> Embaixo da resposta, toque em <b>Me avise se baixar</b>: eu confiro o preço todo dia, "
    f"por {avisos_de_preco.DIAS_DO_AVISO} dias, e te marco aqui quando ele cair.\n\n"
    "Mostro preço, nota, quantidade vendida e a faixa de preço das opções que separei.\n"
    "Quando o produto tem variação, aparece a faixa (ex: R$ 18,98 a R$ 23,98) — "
    "assim você não se surpreende ao abrir o link.\n\n"
    f"<b>Limite:</b> {BUSCA_LIMITE_DIARIO} buscas por dia, por pessoa. Zera à meia-noite.\n\n"
    "<i>Busco no catálogo da Shopee. Não é comparação com outras lojas — "
    "é a melhor seleção dentro do que a Shopee tem para o seu termo.</i>"
)

# Nos dias antes de cada data dupla (1.1 a 12.12), o painel começa pelo convite a pedir já o que se quer comprar. É o mesmo
# painel, editado no lugar: nenhuma mensagem a mais no grupo.
DIAS_DO_CONVITE_DA_DATA = 7
CONVITE_DA_DATA = ("🛒 <b>O {data} está chegando.</b> Escreva já o que você quer comprar e toque em <b>Me avise se baixar 🔔</b>: se o "
                   "preço cair, eu te marco aqui.\n\n")


def texto_do_painel_busca(agora=None):
    """O texto do painel do Buscador, com o convite da data dupla nos DIAS_DO_CONVITE_DA_DATA dias antes dela."""
    hoje = (agora or datetime.now(fuso_horario)).date()
    datas = (rotinas.data_dupla(hoje + timedelta(days=dias)) for dias in range(1, DIAS_DO_CONVITE_DA_DATA + 1))
    data = next((data for data in datas if data), None)
    return (CONVITE_DA_DATA.format(data=data) if data else "") + TEXTO_PAINEL_BUSCA


# O painel do buscador fica sempre como a última mensagem do tópico (mesmo esquema
# do painel de submissão).
_lock_painel_busca = asyncio.Lock()
_task_debounce_busca = None


async def reenviar_painel_busca():
    """Recria o painel do buscador no fim do tópico e o fixa. True se publicou."""
    async with _lock_painel_busca:
        if not BUSCA_TOPICO_ID:
            return
        thread_param = None if BUSCA_TOPICO_ID == 1 else BUSCA_TOPICO_ID

        try:
            msg = await bot.send_message(
                chat_id=BUSCA_GRUPO_ID, text=texto_do_painel_busca(), parse_mode="HTML",
                message_thread_id=thread_param, disable_web_page_preview=True,
                disable_notification=True
            )
        except Exception as e:
            logger.error(f"❌ [Painel Busca] Falha ao reenviar: {e}")
            return False

        # Só apaga o anterior depois que o novo está no ar: o tópico nunca fica sem painel
        registro = db.ler_config("painel_busca_msg", {})
        antiga = registro.get("id")
        if antiga and antiga != msg.message_id:
            try: await bot.delete_message(chat_id=BUSCA_GRUPO_ID, message_id=int(antiga))
            except Exception: pass

        db.salvar_config("painel_busca_msg", {"id": msg.message_id, "versao": versao_do_painel_busca(),
                                              "em": datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")})

        try:
            await bot.pin_chat_message(chat_id=BUSCA_GRUPO_ID, message_id=msg.message_id,
                                       disable_notification=True)
        except Exception as e:
            logger.warning(f"⚠️ [Painel Busca] Não consegui fixar: {e}")

        logger.info(f"📌 [Painel Busca] Painel recriado no fim do tópico (ID {msg.message_id}).")
        return True


async def renovar_painel_busca_velho(agora=None):
    """
    Ao ligar e de hora em hora: recria o painel do buscador que já fez IDADE_RENOVAR_PAINEL. O Telegram apaga cada mensagem
    da Central de Achadinhos com 4 dias (o Autoexcluir do grupo), e só uma busca nova trazia o painel de volta: sem buscas,
    o tópico ficava vazio. Com 24 h, o anterior ainda pode ser apagado pelo bot. DECISOES.md, Buscador de produtos.
    """
    registro = db.ler_config("painel_busca_msg", {})
    if not registro.get("id"):
        return
    try:
        criado = datetime.strptime(registro.get("em") or "", "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
    except ValueError:
        criado = None      # painel de antes da renovação: idade desconhecida, renova já
    if criado and (agora or datetime.now(fuso_horario)) - criado < IDADE_RENOVAR_PAINEL:
        await atualizar_texto_do_painel_busca()     # o convite da data dupla entra e sai no lugar
        return
    renovado = await reenviar_painel_busca()
    registro_processos.registrar("bot_mestre", "painel do buscador", "renovado" if renovado else "não saiu", ok=bool(renovado))


def versao_do_painel_busca():
    """A marca do texto do painel (12 letras do SHA-1): muda quando o texto muda no código."""
    return hashlib.sha1(texto_do_painel_busca().encode("utf-8")).hexdigest()[:12]


async def atualizar_texto_do_painel_busca():
    """
    Ao ligar: o painel do tópico com o texto de antes (o texto mudou no código, como a linha do link
    colado, P376 1) é editado no lugar, sem mensagem nova nem notificação, em vez de esperar a próxima
    busca recriá-lo. Sem a mensagem para editar, o painel é recriado no fim do tópico.
    """
    if not BUSCA_TOPICO_ID:
        return
    async with _lock_painel_busca:
        registro = db.ler_config("painel_busca_msg", {})
        if not registro.get("id") or registro.get("versao") == versao_do_painel_busca():
            return
        try:
            await bot.edit_message_text(chat_id=BUSCA_GRUPO_ID, message_id=int(registro["id"]),
                                        text=texto_do_painel_busca(), parse_mode="HTML",
                                        disable_web_page_preview=True)
            editado = True
        except Exception as e:
            # O texto que já está lá igual ao novo não é falha: só falta a marca.
            editado = "message is not modified" in str(e).lower()
            if not editado:
                logger.warning(f"⚠️ [Painel Busca] Não consegui editar o texto do painel: {type(e).__name__}")
        if editado:
            db.salvar_config("painel_busca_msg", {**registro, "versao": versao_do_painel_busca()})
            logger.info("📌 [Painel Busca] Texto do painel atualizado no lugar.")
            return
    await reenviar_painel_busca()


async def _esperar_e_reenviar_busca(segundos):
    """Espera o debounce e recria o painel (cancelada se vier outra busca)."""
    try:
        await asyncio.sleep(segundos)
    except asyncio.CancelledError:
        return
    await reenviar_painel_busca()


def agendar_painel_busca(minutos=BUSCA_DEBOUNCE_PAINEL):
    """Debounce: cada busca nova reinicia a contagem. O painel só desce quando
    a conversa esfria, em vez de piscar a cada mensagem."""
    global _task_debounce_busca
    if _task_debounce_busca and not _task_debounce_busca.done():
        _task_debounce_busca.cancel()
    _task_debounce_busca = criar_task(_esperar_e_reenviar_busca(minutos * 60))


async def _apagar_busca_falha(chat_id, ids, minutos=BUSCA_MINUTOS_APAGAR_FALHA):
    """Apaga a resposta de falha E a pergunta que a gerou.

    Só a resposta não basta: some o "não achei nada" e fica a pergunta órfã,
    parecendo que o robô ignorou o membro. Busca bem-sucedida NUNCA é apagada —
    é ela que dá vida ao tópico e ensina pelo exemplo o que dá para pedir.
    """
    try:
        await asyncio.sleep(minutos * 60)
    except asyncio.CancelledError:
        return
    for msg_id in ids:
        try:
            await bot.delete_message(chat_id=chat_id, message_id=msg_id)
        except Exception:
            pass
    logger.info("🧹 [Busca] Tentativa sem resultado removida do tópico.")


def eh_topico_da_busca(message: types.Message) -> bool:
    """
    Mensagem no tópico do buscador. No General o message_thread_id vem None (um
    filtro '== 1' nunca casaria): o 'or 1' trata None como 1.
    """
    if not BUSCA_TOPICO_ID:
        return False
    return (message.message_thread_id or 1) == BUSCA_TOPICO_ID


@dp.message(
    F.chat.id == BUSCA_GRUPO_ID,
    eh_topico_da_busca,
    F.text,
    StateFilter(None),
)
async def buscador_produtos(message: types.Message):
    """
    Busca na Shopee pedida no tópico: três opções com link de afiliado e limite diário
    por membro (o admin não conta). Os filtros ficam no decorator: se o handler casasse
    qualquer mensagem de grupo e filtrasse no corpo, consumiria o update e o
    interceptar_envio_livre do Grupo Público nunca rodaria.
    """
    termo = (message.text or "").strip()

    if termo.startswith("/"):
        return

    if len(termo) < BUSCA_MIN_CARACTERES:
        aviso = await message.reply("🔎 Escreva com um pouco mais de detalhe o que você procura.")
        await asyncio.sleep(20)
        try: await aviso.delete()
        except Exception: pass
        return

    user_id = message.from_user.id
    if user_id != ADMIN_ID:
        usadas = contar_buscas_hoje(user_id)
        if usadas >= BUSCA_LIMITE_DIARIO:
            aviso = await message.reply(
                f"⏳ Você já fez suas <b>{BUSCA_LIMITE_DIARIO}</b> buscas de hoje.\n"
                "O contador zera à meia-noite.", parse_mode="HTML"
            )
            await asyncio.sleep(30)
            try: await aviso.delete()
            except Exception: pass
            return

    # O link da Shopee colado volta como o mesmo produto, com o link de afiliado (P375 1). O log não
    # guarda o link, só que veio um.
    link_colado = links_shopee.primeiro_link(termo, links_shopee.PADRAO_LINK_QUALQUER)
    if link_colado:
        logger.info(f"🔗 [Busca] {user_id} colou um link da Shopee.")
        if await responder_link_colado(message, link_colado):
            if user_id != ADMIN_ID:
                registrar_busca(user_id)
            agendar_painel_busca()
        return

    logger.info(f"🔎 [Busca] {user_id} procurando: '{termo}'")
    procurando = await message.reply("🔎 Procurando na Shopee...")

    try:
        # sort_type=1 = relevância. O padrão (2, mais vendidos) trazia campeões de venda
        # que mal encostavam no termo.
        ofertas = await buscar_ofertas_shopee(termo, limite=BUSCA_RESULTADOS_API, sort_type=1)
        texto = await montar_resposta_busca(termo, ofertas, len(ofertas))
        
        if not texto:
            await procurando.edit_text(
                f"😕 Não achei nada confiável para <b>{termo}</b>.\n\n"
                f"<i>Tente outras palavras ou seja mais específico. "
                f"Esta tentativa some em {BUSCA_MINUTOS_APAGAR_FALHA} minutos.</i>",
                parse_mode="HTML"
            )
            criar_task(_apagar_busca_falha(message.chat.id, [procurando.message_id, message.message_id]))
            return

        if user_id != ADMIN_ID:
            registrar_busca(user_id)

        escolhidas = [oferta for _rotulo, oferta in escolher_destaques(ofertas)[0]]
        await procurando.edit_text(texto, parse_mode="HTML", disable_web_page_preview=True,
                                   reply_markup=botao_do_aviso(procurando.message_id, escolhidas))
        logger.info(f"✅ [Busca] Resposta entregue para '{termo}'.")

        # O painel volta para o fim do tópico quando a conversa esfriar
        agendar_painel_busca()

    except Exception as e:
        logger.error(f"❌ [Busca] Falha ao buscar '{termo}': {e}")
        registrar_erro_json(f"buscador_produtos ({termo}): {e}", origem="bot_mestre.py")
        try:
            await procurando.edit_text(
                f"⚠️ Deu problema na busca. Tente de novo em alguns instantes.\n\n"
                f"<i>Esta tentativa some em {BUSCA_MINUTOS_APAGAR_FALHA} minutos.</i>",
                parse_mode="HTML"
            )
            criar_task(_apagar_busca_falha(message.chat.id, [procurando.message_id, message.message_id]))
        except Exception:
            pass


@dp.message(F.chat.id == BUSCA_GRUPO_ID, F.new_chat_members | F.left_chat_member)
async def limpar_avisos_entrada(message: types.Message):
    """Remove 'Fulano entrou no grupo' do General. São mensagens de serviço,
    sem .text, então nunca chegam ao buscador — mas sujam a tela."""
    if not BUSCA_LIMPAR_AVISOS:
        return
    try:
        await message.delete()
    except Exception:
        pass


@dp.message(Command("painelbusca"), StateFilter("*"))
async def publicar_painel_busca(message: types.Message):
    """Publica (ou recria no fim do tópico) o painel fixo do buscador."""
    if message.from_user.id != ADMIN_ID: return

    if not BUSCA_TOPICO_ID:
        await message.answer("⚠️ Defina o <code>BUSCA_TOPICO_ID</code> no código antes.", parse_mode="HTML")
        return

    # Mesmo painel do debounce, rastreado: ao recriar, o anterior é apagado.
    if await reenviar_painel_busca():
        await message.answer("✅ Painel do buscador publicado e fixado no fim do tópico.")
    else:
        await message.answer("⚠️ Não consegui publicar o painel do buscador. Veja o log.")


# O /amigos fica antes do interceptar_envio_livre, que fica com toda mensagem solta nos grupos.
@dp.message(Command("amigos"), F.chat.type.in_(["supergroup", "group"]), StateFilter("*"))
async def comando_grupo_dos_amigos(message: types.Message):
    """O /amigos do Rafael no grupo dos amigos: guarda o grupo e fixa o botão Quero um vídeo 🎬 (P277 1)."""
    await amigos_shopee_video.comando_amigos(message)


# O editor pelo bot no grupo dos amigos (P429 3) também fica antes do interceptar_envio_livre: o vídeo solto e a
# resposta a um editado de lá.
@dp.message(F.chat.type.in_(["supergroup", "group"]), editor_pelo_bot.mensagem_do_grupo, StateFilter("*"))
async def editor_no_grupo_dos_amigos(message: types.Message):
    """O vídeo solto do Rafael ou de um amigo liberado no grupo dos amigos, e o ajuste pela resposta ao editado."""
    await editor_pelo_bot.receber_no_grupo(message)


@dp.message(F.chat.type.in_(["supergroup", "group"]), StateFilter(None))
async def interceptar_envio_livre(message: types.Message, state: FSMContext):
    """
    Mensagem solta no tópico de escuta: sai do tópico. Se já é vídeo ou link, abre o painel
    com o item marcado; senão, mostra o botão de iniciar por 15 s.
    """

    permitido, config = checar_permissao_topico(message)
    if not permitido: 
        return

    # Vê se o envio já serve antes de apagar a mensagem
    video_id = message.video.file_id if message.video else None
    link_shopee = extrair_link_wizard(message.text, PADRAO_LINK_SHOPEE) if message.text else None
    link_tiktok = extrair_link_wizard(message.text, PADRAO_LINK_TIKTOK) if message.text else None

    # Envio avulso sai do tópico
    try: 
        await message.delete()
    except Exception: 
        pass

    mencao = montar_mencao_usuario(message.from_user)

    # Mandou algo válido sem tocar no botão: o painel abre já com o item marcado.
    if video_id or link_shopee or link_tiktok:
        logger.info(f"🚀 [Painel Automático] Envio válido detectado de {message.from_user.id}. Abrindo painel.")
        await criar_painel_submissao(
            message.chat.id, message.message_thread_id, message.from_user, state,
            video_id=video_id, link_shopee=link_shopee, link_tiktok=link_tiktok
        )

        if video_id:
            item = "o seu <b>vídeo</b>"
        elif link_shopee:
            item = "o seu <b>link da Shopee</b>"
        else:
            item = "o seu <b>link do TikTok</b>"

        aviso_auto = await message.answer(
            f"🚀 {mencao}, recebi {item} e já abri o seu painel logo acima. Continue por lá!",
            parse_mode="HTML"
        )
        await asyncio.sleep(8)
        try: await aviso_auto.delete()
        except Exception: pass
        return

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    teclado_iniciar = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎬 Iniciar Postagem de Oferta", callback_data="iniciar_wizard_oferta")]
    ])

    aviso = await message.answer(
        f"👋 Olá, {mencao}! Para submeter uma oferta, envie o <b>vídeo</b> ou o seu "
        f"<b>link da Shopee</b> aqui — ou toque no botão abaixo para abrir o seu painel:",
        reply_markup=teclado_iniciar,
        parse_mode="HTML"
    )
    
    await asyncio.sleep(15)
    try: 
        await aviso.delete()
    except Exception: 
        pass

    # Devolve o painel fixo para o fim do tópico
    await reenviar_botao_ofertas()

# Os botões levam o ID de quem abriu a sessão: só o dono mexe
def teclado_wizard_cancelar(dono_id):
    """Botão Cancelar com o ID do dono da sessão."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Cancelar", callback_data=f"cancelar_wizard:{dono_id}")]
    ])

def teclado_wizard_tiktok(dono_id):
    """Botões Pular TikTok e Cancelar com o ID do dono da sessão."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Pular TikTok ⏭️", callback_data=f"pular_tiktok:{dono_id}")],
        [InlineKeyboardButton(text="❌ Cancelar Tudo", callback_data=f"cancelar_wizard:{dono_id}")]
    ])

def dono_do_callback(callback: types.CallbackQuery):
    """Extrai o ID do dono embutido no callback_data. None = botão antigo, sem dono."""
    partes = (callback.data or "").split(":")
    if len(partes) > 1 and partes[1].lstrip("-").isdigit():
        return int(partes[1])
    return None

async def bloquear_intruso_wizard(callback: types.CallbackQuery):
    """Devolve True se quem clicou NÃO é o dono da sessão."""
    dono = dono_do_callback(callback)
    if dono is not None and callback.from_user.id != dono:
        await callback.answer(
            "⛔ Esta submissão pertence a outro membro.\n\n"
            "Toque em 🎬 Iniciar Postagem de Oferta no painel para abrir a sua.",
            show_alert=True
        )
        logger.info(f"🔒 [Trava de Autoria] Usuário {callback.from_user.id} tentou mexer na sessão de {dono}.")
        return True
    return False

# Links aceitos no painel (mesmos padrões do espelhador)
import re as _re_wizard
PADRAO_LINK_SHOPEE = links_shopee.PADRAO_LINK_SHOPEE
PADRAO_LINK_TIKTOK = _re_wizard.compile(r'(?:https?://)?(?:www\.)?(?:vm\.tiktok\.com|vt\.tiktok\.com|tiktok\.com)/[^\s]+', _re_wizard.IGNORECASE)

def extrair_link_wizard(texto, padrao):
    """Devolve a URL limpa se o texto contiver um link válido daquele domínio."""
    return links_shopee.primeiro_link(texto, padrao)

# --- Painel de submissão: texto e teclado ---
def montar_mencao_usuario(user):
    """Menção clicável: usa o @ quando existe, senão um link pelo ID (a mesma do grupo dos amigos)."""
    return mencao_do_usuario(user)

def montar_texto_painel(data):
    """Monta o texto do painel a partir do que já foi enviado."""
    tem_video = bool(data.get("video_file_id"))
    tem_shopee = bool(data.get("link_shopee"))
    tem_tiktok = bool(data.get("link_tiktok"))

    # Publicável: vídeo + pelo menos um link
    pronto = tem_video and (tem_shopee or tem_tiktok)

    texto = "📋 <b>Painel de Submissão de Oferta</b>\n"
    mencao = data.get("mencao_wizard")
    if mencao:
        texto += f"👤 <b>Painel de:</b> {mencao}\n"
    texto += "\n"
    texto += "🎉 <b>Você já pode concluir a sua postagem!</b>\n\n" if pronto else "Complete os requisitos abaixo:\n\n"
    texto += f"{'✅' if tem_video else '🎬'} Vídeo do produto\n"
    texto += f"{'✅' if tem_shopee else '🔶'} Link da <b>Shopee</b>\n"
    texto += f"{'✅' if tem_tiktok else '⬛'} Link do <b>TikTok</b>\n\n"
    if not pronto:
        texto += "<i>Obrigatório: o vídeo + pelo menos um dos dois links.</i>\n\n"

    aguardando = data.get("aguardando_wizard")
    if aguardando == "video":
        texto += "👉 <b>Envie agora o vídeo do produto.</b>\n\n"
    elif aguardando == "shopee":
        texto += "👉 <b>Cole agora o seu link de afiliado da Shopee.</b>\n\n"
    elif aguardando == "tiktok":
        texto += "👉 <b>Cole agora o seu link do TikTok.</b>\n\n"

    texto += "<i>Mande o vídeo e os links aqui no chat, na ordem que preferir. O painel se atualiza sozinho.</i>"
    return texto, pronto

def montar_teclado_painel(dono_id, data):
    """Teclado dinâmico: só mostra o que ainda falta, e libera Concluir quando der."""
    tem_video = bool(data.get("video_file_id"))
    tem_shopee = bool(data.get("link_shopee"))
    tem_tiktok = bool(data.get("link_tiktok"))
    pronto = tem_video and (tem_shopee or tem_tiktok)

    linhas = []

    # O painel detecta os envios sozinho; um botão de "enviar" não abriria seletor
    # nenhum e só confundiria. Ficam as ações reais.
    if pronto:
        linhas.append([InlineKeyboardButton(text="Concluir Oferta ✅", callback_data=f"wz_concluir:{dono_id}")])

    linhas.append([InlineKeyboardButton(text="Cancelar ❌", callback_data=f"cancelar_wizard:{dono_id}")])

    return InlineKeyboardMarkup(inline_keyboard=linhas)

async def renderizar_painel(chat_id, thread_id, state: FSMContext):
    """Reescreve o painel e rearma o cronômetro do passo."""
    data = await state.get_data()
    msg_id = data.get("msg_wizard_id")
    dono_id = data.get("dono_wizard")
    if not msg_id or not dono_id:
        return

    texto, _ = montar_texto_painel(data)
    teclado = montar_teclado_painel(dono_id, data)

    try:
        await bot.edit_message_text(
            chat_id=chat_id, message_id=msg_id,
            text=texto_com_cronometro(texto), parse_mode="HTML", reply_markup=teclado
        )
    except Exception:
        pass

    await armar_cronometro_wizard(chat_id, msg_id, thread_id, state, texto, teclado)

# Anti-órfão: cronômetro e FSM vivem na memória; um restart mata as sessões, mas
# os painéis ficam no grupo. Cada painel aberto é registrado no banco e varrido
# na inicialização.
LIMITE_REGISTRO_PAINEIS = 200  # acima disso o mais antigo sai do registro (e vira órfão)

def registrar_painel_aberto(chat_id, message_id):
    """Registra o painel aberto para a varredura anti-órfão da próxima subida."""
    try:
        abertos = db.ler_config("paineis_wizard_abertos", [])
        abertos.append({"chat_id": chat_id, "message_id": message_id})

        # O que sai da lista nunca mais é varrido (vira órfão permanente): por isso o teto
        # é alto e o descarte vai para o log.
        if len(abertos) > LIMITE_REGISTRO_PAINEIS:
            perdidos = len(abertos) - LIMITE_REGISTRO_PAINEIS
            logger.warning(f"⚠️ [Anti-Órfão] {perdidos} painel(is) saíram do registro sem "
                           f"terem sido varridos e ficarão no grupo para sempre.")
            abertos = abertos[-LIMITE_REGISTRO_PAINEIS:]

        db.salvar_config("paineis_wizard_abertos", abertos)
    except Exception as e:
        logger.error(f"❌ Erro ao registrar painel aberto: {e}")

def desregistrar_painel(chat_id, message_id):
    """Tira do registro o painel que já saiu do grupo: a varredura fica só com os órfãos."""
    try:
        abertos = db.ler_config("paineis_wizard_abertos", [])
        restantes = [p for p in abertos
                     if not (str(p.get("chat_id")) == str(chat_id) and p.get("message_id") == message_id)]
        if len(restantes) != len(abertos):
            db.salvar_config("paineis_wizard_abertos", restantes)
    except Exception as e:
        logger.error(f"❌ Erro ao tirar painel do registro: {e}")

async def apagar_painel(chat_id, message_id):
    """Apaga o painel do grupo e, se saiu, do registro anti-órfão."""
    try:
        await bot.delete_message(chat_id, message_id)
    except Exception:
        return False
    desregistrar_painel(chat_id, message_id)
    return True

async def limpar_paineis_orfaos():
    """
    Apaga na subida todo painel de submissão registrado.
    É sempre seguro: as sessões da submissão ficam só na memória (o armazem_fsm guarda no
    banco só o privado do Rafael), nenhuma sobrevive ao restart, então qualquer painel
    registrado já está morto de qualquer forma.
    """
    try:
        abertos = db.ler_config("paineis_wizard_abertos", [])
        if not abertos:
            return

        removidos = neutralizados = 0
        pendentes = []

        for painel in abertos:
            chat_id = painel.get("chat_id")
            message_id = painel.get("message_id")
            tentativas = int(painel.get("tentativas", 0) or 0)

            try:
                await bot.delete_message(chat_id, message_id)
                removidos += 1
                continue
            except Exception as e:
                motivo = str(e)

            # Apagar falhou. Quase sempre é o limite do Telegram: bot só apaga a própria
            # mensagem de grupo em até 48 h, salvo admin com "can_delete_messages". Editar
            # não tem limite: o painel perde botões e cronômetro e passa a dizer que acabou.
            try:
                await bot.edit_message_text(
                    chat_id=chat_id, message_id=message_id,
                    text=("⏱️ <b>Sessão encerrada.</b>\n"
                          "Este painel expirou. Use o painel fixo do tópico para abrir um novo."),
                    parse_mode="HTML", reply_markup=None
                )
                neutralizados += 1
                continue
            except Exception:
                pass

            # Nem apagou nem editou: tenta de novo na próxima subida, até 3 vezes.
            if tentativas < 3:
                painel["tentativas"] = tentativas + 1
                pendentes.append(painel)
                logger.warning(f"⚠️ [Anti-Órfão] Painel {message_id} resistiu "
                               f"(tentativa {tentativas + 1}/3): {motivo}")
            else:
                logger.error(f"❌ [Anti-Órfão] Painel {message_id} desistido após 3 tentativas. "
                             f"Confira se o bot é admin com permissão de apagar mensagens. Último erro: {motivo}")

        db.salvar_config("paineis_wizard_abertos", pendentes)
        logger.info(f"🧹 [Anti-Órfão] {removidos} painel(is) apagado(s), {neutralizados} "
                    f"neutralizado(s) por edição, {len(pendentes)} guardado(s) para a próxima subida.")
    except Exception as e:
        logger.error(f"❌ [Anti-Órfão] Erro na varredura de painéis: {e}")

# Um painel por membro. O botão "Iniciar Postagem" fica sempre à mão na barra da
# mensagem fixada, e o painel novo nasce no fim do tópico, fora da vista: o membro toca
# de novo achando que não abriu. O anterior não pode ficar na tela com o cronômetro parado.
_travas_painel_membro = {}

def _trava_painel_membro(chat_id, user_id):
    """A trava de abertura de painel daquele membro naquele grupo."""
    return _travas_painel_membro.setdefault((str(chat_id), user_id), asyncio.Lock())

async def painel_aberto(state: FSMContext):
    """O ID do painel em uso pelo membro, ou None se ele não tem sessão aberta."""
    if await state.get_state() != SubmissaoUsuarioInterativa.painel.state:
        return None
    return (await state.get_data()).get("msg_wizard_id")

async def criar_painel_submissao(chat_id, thread_id, user, state: FSMContext, video_id=None, link_shopee=None, link_tiktok=None):
    """
    Cria o painel do zero, já podendo vir pré-preenchido.
    Usada tanto pelo botão quanto pela abertura automática (quando o membro
    manda o vídeo ou o link sem clicar em nada).

    Se o membro já tem um painel aberto, o novo toma o lugar dele e o anterior sai do
    grupo. Vídeo ou link que chega enquanto outro envio do mesmo membro está abrindo o
    painel (encaminhou os dois juntos) entra no painel aberto, como qualquer envio.
    """
    async with _trava_painel_membro(chat_id, user.id):
        anterior = await painel_aberto(state)
        if anterior and (video_id or link_shopee or link_tiktok):
            novos = {"video_file_id": video_id, "link_shopee": link_shopee, "link_tiktok": link_tiktok}
            await state.update_data(aguardando_wizard=None, **{k: v for k, v in novos.items() if v})
            await renderizar_painel(chat_id, thread_id, state)
            return None

        msg_painel = await _abrir_painel_novo(chat_id, thread_id, user, state, video_id, link_shopee, link_tiktok)

        # Só depois do novo no ar e da sessão trocada: o cronômetro do anterior para
        # sozinho e não tenta editar a mensagem que saiu.
        if anterior and anterior != msg_painel.message_id:
            await apagar_painel(chat_id, anterior)
            logger.info(f"🔁 [Wizard] Painel {anterior} de {user.id} trocado pelo novo {msg_painel.message_id}.")
        return msg_painel

async def _abrir_painel_novo(chat_id, thread_id, user, state: FSMContext, video_id, link_shopee, link_tiktok):
    """Manda o painel ao tópico, registra no anti-órfão e abre a sessão com o cronômetro."""
    dono_id = user.id
    mencao = montar_mencao_usuario(user)
    dados = {
        "dono_wizard": dono_id, "mencao_wizard": mencao,
        "video_file_id": video_id, "link_shopee": link_shopee, "link_tiktok": link_tiktok
    }
    texto, _ = montar_texto_painel(dados)
    teclado = montar_teclado_painel(dono_id, dados)

    thread_param = int(thread_id) if thread_id and int(thread_id) not in (0, 1) else None

    msg_painel = await bot.send_message(
        chat_id, texto_com_cronometro(texto), parse_mode="HTML",
        reply_markup=teclado, message_thread_id=thread_param
    )

    registrar_painel_aberto(chat_id, msg_painel.message_id)  # anti-órfão

    await state.set_state(SubmissaoUsuarioInterativa.painel)
    await state.update_data(
        dono_wizard=dono_id, mencao_wizard=mencao,
        video_file_id=video_id, link_shopee=link_shopee, link_tiktok=link_tiktok,
        aguardando_wizard=None
    )

    await armar_cronometro_wizard(chat_id, msg_painel.message_id, thread_id, state, texto, teclado)
    return msg_painel

@dp.callback_query(F.data == "iniciar_wizard_oferta")
async def wizard_abrir_painel(callback: types.CallbackQuery, state: FSMContext):
    """Botão "Iniciar Postagem de Oferta": abre um painel novo para quem tocou."""
    await criar_painel_submissao(
        callback.message.chat.id, callback.message.message_thread_id,
        callback.from_user, state
    )
    await callback.answer()

@dp.callback_query(F.data.startswith("wz_"), StateFilter("*"))
async def wizard_acao_painel(callback: types.CallbackQuery, state: FSMContext):
    """Botões do painel (só o dono): concluir, continuar depois do prazo ou o item esperado."""
    if await bloquear_intruso_wizard(callback):
        return

    acao = (callback.data or "").split(":")[0]

    if acao == "wz_concluir":
        await callback.answer()
        await wizard_publicar_oferta(callback, state)
        return

    # "Continuar": volta o painel de onde parou e reinicia os 3 minutos
    if acao == "wz_continuar":
        data = await state.get_data()
        if not data.get("dono_wizard"):
            await callback.answer("⚠️ Esta submissão já foi encerrada. Toque em 🎬 Iniciar Postagem de Oferta.", show_alert=True)
            return
        await callback.answer("👍 Tempo renovado! Continue de onde parou.")
        await state.update_data(aguardando_wizard=None)
        await renderizar_painel(callback.message.chat.id, callback.message.message_thread_id, state)
        return

    mapa = {"wz_video": "video", "wz_shopee": "shopee", "wz_tiktok": "tiktok"}
    await state.update_data(aguardando_wizard=mapa.get(acao))
    await callback.answer()
    await renderizar_painel(callback.message.chat.id, callback.message.message_thread_id, state)

# Teto de download da Bot API: get_file() recusa arquivo maior ("file is too big").
LIMITE_DOWNLOAD_BOT_MB = 20

# Teto de upload da Bot API: acima disso o send_video é recusado e o vídeo nunca
# sairia da fila. O Correio Público barra na origem com o mesmo limite.
LIMITE_UPLOAD_BOT_MB = 50

@dp.message(SubmissaoUsuarioInterativa.painel)
async def wizard_receber_item(message: types.Message, state: FSMContext):
    """
    Vídeo ou link mandado pelo dono durante a sessão: marca no painel e confirma.
    Vídeo acima do teto de download é recusado na hora.
    """

    permitido, config = checar_permissao_topico(message)
    if not permitido: return

    try: await message.delete()
    except Exception: pass

    data = await state.get_data()
    dono_id = data.get("dono_wizard")
    if dono_id and message.from_user.id != dono_id:
        return

    mencao = data.get("mencao_wizard") or "membro"
    confirmacao = None

    if message.video:
        # Barra o arquivo grande já aqui: o download de mais de 20 MB só falharia no fim,
        # depois de o membro preencher tudo.
        tamanho_video = message.video.file_size or 0
        if tamanho_video > LIMITE_DOWNLOAD_BOT_MB * 1024 * 1024:
            aviso = await message.answer(
                f"⚠️ {mencao}, este vídeo tem <b>{tamanho_video / (1024**2):.1f} MB</b> e o robô "
                f"só consegue analisar até <b>{LIMITE_DOWNLOAD_BOT_MB} MB</b>.\n\n"
                "Mande uma versão mais leve (corte alguns segundos ou reduza a qualidade). "
                "O painel continua aberto de onde parou.",
                parse_mode="HTML"
            )
            await asyncio.sleep(12)
            try: await aviso.delete()
            except Exception: pass
            return

        substituiu = bool(data.get("video_file_id"))
        await state.update_data(video_file_id=message.video.file_id, aguardando_wizard=None)
        confirmacao = f"🔄 {mencao}, vídeo <b>substituído</b> pelo novo." if substituiu else f"✅ {mencao}, vídeo recebido!"
    elif message.text:
        texto_recebido = message.text.strip()

        link_shopee = extrair_link_wizard(texto_recebido, PADRAO_LINK_SHOPEE)
        link_tiktok = extrair_link_wizard(texto_recebido, PADRAO_LINK_TIKTOK)

        if link_shopee:
            substituiu = bool(data.get("link_shopee"))
            await state.update_data(link_shopee=link_shopee, aguardando_wizard=None)
            confirmacao = f"🔄 {mencao}, link da Shopee <b>substituído</b>." if substituiu else f"✅ {mencao}, link da Shopee recebido!"
        elif link_tiktok:
            substituiu = bool(data.get("link_tiktok"))
            await state.update_data(link_tiktok=link_tiktok, aguardando_wizard=None)
            confirmacao = f"🔄 {mencao}, link do TikTok <b>substituído</b>." if substituiu else f"✅ {mencao}, link do TikTok recebido!"

    if confirmacao:
        await renderizar_painel(message.chat.id, message.message_thread_id, state)
        aviso = await message.answer(confirmacao, parse_mode="HTML")
        await asyncio.sleep(4)
        try: await aviso.delete()
        except Exception: pass
    else:
        aviso = await message.answer(
            f"⚠️ {mencao}, não reconheci o envio.\n\n"
            "Mande um <b>vídeo</b> ou cole um <b>link completo</b> da Shopee ou do TikTok.\n"
            "<i>Exemplo: https://s.shopee.com.br/AbCdEf123</i>",
            parse_mode="HTML"
        )
        await asyncio.sleep(8)
        try: await aviso.delete()
        except Exception: pass

# --- Conclusão: a IA avalia e publica no mural ---
async def wizard_publicar_oferta(callback: types.CallbackQuery, state: FSMContext, chat_forcado=None, mencao_forcada=None):
    """
    A IA avalia o vídeo; aprovado, publica no tópico de postagem com o nome do produto,
    os links e as hashtags e credita o membro. Com veredito (ou erro), apaga o painel
    depois de 15 s e recria o fixo; se a IA não responde, o painel fica com o motivo.
    """
    # Duas entradas: o "Concluir Oferta" ou a publicação automática quando o minuto
    # extra também expira (sem callback).
    if callback:
        message = callback.message
    else:
        message = SimpleNamespace(chat=SimpleNamespace(id=chat_forcado))
    config = ler_submissao_config()

    data = await state.get_data()
    msg_wizard_id = data.get("msg_wizard_id")
    video_id = data.get("video_file_id")
    link_shopee = data.get("link_shopee")
    link_tiktok = data.get("link_tiktok")

    # Publicável: vídeo + pelo menos um link
    if not video_id or not (link_shopee or link_tiktok):
        if callback:
            await callback.answer("⚠️ Faltam itens obrigatórios: vídeo e pelo menos um link.", show_alert=True)
        return

    try:
        await bot.edit_message_text(
            chat_id=message.chat.id, message_id=msg_wizard_id,
            text="⏳ <b>Avaliando Oferta...</b>\n\nA IA está analisando o seu vídeo para garantir que ele segue as regras da comunidade.",
            parse_mode="HTML"
        )
    except: pass

    await state.clear()  # encerra a sessão e o cronômetro

    try:
        file_info = await bot.get_file(video_id)
        video_path = f"temp/submissao_{video_id}.mp4"
        await bot.download_file(file_info.file_path, destination=video_path)

        prompt = (
            "Você atua como moderador de segurança de um grupo de e-commerce. Assista ao vídeo INTEIRO. "
            "REGRAS DE APROVAÇÃO: O vídeo DEVE ser a demonstração de um produto físico para venda. "
            "REGRAS DE REJEIÇÃO: NÃO PODE conter nudez, violência, memes, dancinhas, vídeos pessoais ou ser apenas texto. "
            "Sua resposta deve conter EXATAMENTE TRÊS linhas.\n"
            "Linha 1: Escreva estritamente '[APROVADO]' ou '[REJEITADO]'.\n"
            "Linha 2: Se rejeitado, dê um motivo curto. Se aprovado, escreva APENAS o nome do produto acompanhado de um emoji correspondente no final (Ex: Tênis Casual Feminino 👟).\n"
            "Linha 3: Se rejeitado, deixe em branco. Se aprovado, inclua as hashtags correspondentes aos setores do produto. IMPORTANTE: Separe-as APENAS com espaços em branco, NUNCA utilize vírgulas. "
            "REGRA ABSOLUTA DE HASHTAGS: Você SÓ PODE escolher hashtags desta lista exata, podendo combinar mais de uma se aplicável: "
            f"{' '.join(legendas.HASHTAGS)}. "
            "É estritamente proibido criar textos de vendas, descrições, inventar novas hashtags ou adicionar mensagens extras."
        )

        analise_ia = await analisar_video_gemini(video_path, prompt)
        try: os.remove(video_path)
        except: pass

        if not analise_ia:
            # Mostra o motivo real guardado pelo api_gemini (ULTIMO_ERRO_IA), não só "falha
            # temporária".
            import api_gemini
            motivo_ia = (api_gemini.ULTIMO_ERRO_IA or "motivo não registrado")[:200]
            logger.error(f"❌ [Submissão] A IA não respondeu → {motivo_ia}")
            try:
                await bot.edit_message_text(
                    chat_id=message.chat.id, message_id=msg_wizard_id,
                    text=f"❌ <b>Falha temporária na IA.</b> Tente submeter novamente.\n\n<code>{motivo_ia}</code>",
                    parse_mode="HTML"
                )
            except: pass
            return

        linhas = analise_ia.split('\n')
        veredicto = linhas[0].strip().upper()

        user_obj = callback.from_user if callback else None
        if mencao_forcada:
            user_mention = mencao_forcada
        elif user_obj:
            user_mention = montar_mencao_usuario(user_obj)
        else:
            user_mention = "um membro"

        if "[APROVADO]" in veredicto:
            nome_produto = linhas[1].strip() if len(linhas) > 1 else "Oferta Exclusiva 🛍️"
            hashtags_ia = linhas[2].strip() if len(linhas) > 2 else ""

            legenda_final = legendas.legenda_grupo_publico(user_mention, nome_produto, link_shopee,
                                                           link_tiktok, hashtags_ia)

            await bot.send_video(
                chat_id=message.chat.id, video=video_id, caption=legenda_final,
                parse_mode="HTML", message_thread_id=config.get("topico_destino")
            )
            registrar_ultimo_post(message.chat.id, "video")  # intercalação

            try:
                await bot.edit_message_text(
                    chat_id=message.chat.id, message_id=msg_wizard_id,
                    text=f"🎉 <b>Aprovado!</b> A dica de {user_mention} já está brilhando no mural!",
                    parse_mode="HTML"
                )
            except: pass
        else:
            motivo = linhas[1].strip() if len(linhas) > 1 else "Conteúdo inadequado para e-commerce."
            try:
                await bot.edit_message_text(
                    chat_id=message.chat.id, message_id=msg_wizard_id,
                    text=f"🛑 <b>Oferta Rejeitada.</b>\n👤 Usuário: {user_mention}\n<b>Motivo:</b> {motivo}",
                    parse_mode="HTML"
                )
            except: pass

    except Exception as e:
        logger.error(f"❌ Erro na submissão guiada: {e}")
        # Nomeia a causa mais comum (teto de download) em vez de "erro interno".
        if "too big" in str(e).lower():
            texto_erro = (
                "❌ <b>Vídeo grande demais.</b>\n\nO robô só consegue baixar arquivos de até "
                f"<b>{LIMITE_DOWNLOAD_BOT_MB} MB</b> para a análise da IA. Mande uma versão mais leve."
            )
        else:
            texto_erro = "❌ Ocorreu um erro interno ao processar o arquivo."
        try: await bot.edit_message_text(chat_id=message.chat.id, message_id=msg_wizard_id, text=texto_erro, parse_mode="HTML")
        except: pass

    await asyncio.sleep(15)
    await apagar_painel(message.chat.id, msg_wizard_id)

    await reenviar_botao_ofertas()

@dp.callback_query(F.data.startswith("cancelar_wizard"), StateFilter("*"))
async def wizard_cancelar(callback: types.CallbackQuery, state: FSMContext):
    """Cancelamento pelo dono: limpa a sessão, apaga o painel e recria o fixo."""
    # Só o dono da sessão cancela
    if await bloquear_intruso_wizard(callback):
        return

    data = await state.get_data()
    msg_wizard_id = data.get("msg_wizard_id")
    await state.clear()

    try:
        await callback.message.edit_text("❌ Envio de oferta cancelado.")
    except: pass

    await asyncio.sleep(3)
    if msg_wizard_id:
        await apagar_painel(callback.message.chat.id, msg_wizard_id)
    else:
        try: await callback.message.delete()
        except: pass

    await reenviar_botao_ofertas()
from aiogram.types import ReplyKeyboardRemove

@dp.message(Command("limpar_painel"))
async def limpar_teclado_fantasma(message: types.Message):
    """/limpar_painel: tira o teclado do admin da tela do grupo."""
    if message.from_user.id != ADMIN_ID: return
    
    aviso = await message.answer(
        "🧹 <b>Limpando lixo visual...</b>\nO painel de administração foi removido deste grupo!", 
        reply_markup=ReplyKeyboardRemove(),
        parse_mode="HTML"
    )
    
    # Apaga o comando e o aviso depois de 4 s
    await asyncio.sleep(4)
    try: 
        await message.delete()
        await aviso.delete()
    except: pass

# Tasks com referência forte: o event loop só guarda referência fraca das tasks de
# asyncio.create_task, e task coletada morre sem exceção nem log (foi o cronômetro
# travado em 03:00). Este conjunto as segura até terminarem.
_tarefas_vivas = set()

def criar_task(coro):
    """asyncio.create_task guardando a referência até a task terminar."""
    tarefa = asyncio.create_task(coro)
    _tarefas_vivas.add(tarefa)
    tarefa.add_done_callback(_tarefas_vivas.discard)
    return tarefa

# Falha em task assíncrona some sem passar por except nenhum (o painel de
# submissão travou assim, em 00:00, sem log). Isto a leva para o log.
def capturar_falha_task(loop, contexto):
    """Exception handler do loop: falha de task vai para o log e para o registro de erros."""
    excecao = contexto.get("exception")
    try:
        if excecao:
            logger.error(f"🚨 [Task Órfã] {type(excecao).__name__}: {excecao}")
            registrar_erro_json(f"Task assíncrona: {type(excecao).__name__}: {excecao}", origem="asyncio")
        else:
            logger.error(f"🚨 [Task Órfã] {contexto.get('message', 'erro sem descrição')}")
    except Exception:
        pass  # o capturador não pode gerar outro erro

# --- Backup diário (backup_dados.py) ---
# Às 03:40, depois da lixeira das 03:00. Se o robô sobe com o último backup
# velho (mais de 24 h), faz um 5 min depois de subir, sem esperar a madrugada.
IDADE_MAXIMA_BACKUP_H = 30     # o monitor de saúde avisa acima disso
# Quanto um job de hora em hora (monitor de saúde, botão de ofertas) pode atrasar e
# ainda rodar, em segundos, quando o laço do bot está ocupado na hora marcada.
FOLGA_DOS_JOBS_DE_HORA = 600

async def backup_diario():
    """Gera o backup do dia; se falhar, registra o erro e avisa no privado."""
    try:
        caminho, tamanho, removidos = await asyncio.to_thread(backup_dados.fazer_backup)
        logger.info(f"💾 [Backup] {os.path.basename(caminho)} criado ({tamanho / 1024 / 1024:.1f} MB); "
                    f"{removidos} antigo(s) removido(s).")
        registro_processos.registrar("bot_mestre", "backup diário", "feito", ok=True)
    except Exception as e:
        logger.error(f"❌ [Backup] Falhou ({type(e).__name__}): {e}")
        registro_processos.registrar("bot_mestre", "backup diário", "falhou", type(e).__name__, ok=False)
        registrar_erro_json(f"backup_diario: {type(e).__name__}: {e}", origem="backup_dados.py")
        try:
            await bot.send_message(ADMIN_ID, f"💾 <b>O backup diário falhou</b>\n<code>{type(e).__name__}</code>. "
                                             "Detalhes no /status.", parse_mode="HTML")
        except Exception:
            pass
        return
    await mandar_copia_fora(caminho)

# --- Cópia do backup fora do servidor ---
# O backup fica no mesmo servidor e se perderia junto com ele (disco, conta da Oracle).
# Depois de cada backup, o pacote vai cifrado no privado do Rafael, onde fica só a mais
# nova; a senha é própria, vai uma vez, e ele a guarda fora do Telegram. Pedido do Rafael
# (P146 1): DECISOES.md, Monitor, deploy e servidor.
PROCESSO_DA_COPIA = "cópia do backup fora do servidor"
# A rede até o Telegram às vezes cai por um tempo (de madrugada, o Viral e a cópia caíram
# juntos por uns 40 min): a cópia que não sai por falha de rede tenta de novo com o mesmo
# pacote, a cada 30 min, até 4 vezes, e o aviso no privado só vem quando a última não sai.
TENTATIVAS_DA_COPIA_NA_REDE = 4
ESPERA_DA_COPIA_NA_REDE_MIN = 30

def texto_da_senha_da_copia(valor):
    """A mensagem com a senha da cópia, mandada uma vez por senha."""
    return ("🔐 <b>Senha da cópia do backup</b>\n\n"
            "Todo dia, depois do backup das 03:40, eu mando aqui uma cópia cifrada do banco, dos logins "
            "das contas e das chaves dos robôs (fica só a mais nova). Se o servidor se perder, é com ela "
            "que tudo volta. Sem esta senha, a cópia não abre:\n\n"
            f"<code>{valor}</code>\n\n"
            "Guarde a senha <b>fora do Telegram</b> (no Google Drive, num bloco de notas ou anotada no papel) "
            "e toque em <b>Guardei a senha ✅</b>: eu apago esta mensagem. Não mande a senha para ninguém, "
            "nem no chat do Claude.\n\n"
            "Depois, diga onde a guardou em <b>Opções do Servidor ⚙️ → Acessos do Servidor 🔐 → "
            f"{painel_acessos.EDITAR_BACKUP}</b>: o lugar vai na legenda de cada cópia.")

def legenda_da_copia(quando, tamanho, onde=None):
    """
    A legenda da cópia no privado, com onde está a senha (Acessos do Servidor 🔐): com o
    servidor fora do ar o painel não abre, mas a última cópia continua na conversa.
    """
    onde = painel_acessos.onde_esta_a_senha() if onde is None else onde
    senha = (f"Abre com a senha guardada em: {painel_acessos.texto_do_onde(onde)}" if onde else
             "Abre com a senha que você guardou. Diga onde ela está em Opções do Servidor ⚙️ → "
             f"Acessos do Servidor 🔐 → {painel_acessos.EDITAR_BACKUP}.")
    return (f"💾 <b>Cópia do backup de {quando:%d/%m} às {quando:%H:%M}</b>, cifrada "
            f"({tamanho / 1024 / 1024:.1f} MB). Fica só a mais nova aqui.\n🔑 {senha}")

async def mandar_senha_da_copia():
    """Manda a senha da cópia ao Rafael, uma vez por senha (o servidor gera outra se a perder)."""
    valor = backup_dados.chave_da_copia()
    marca = registro_privado.id_da_chave(valor)
    if (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("avisado_chave") == marca:
        return
    teclado = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Guardei a senha ✅", callback_data="backup_senha_guardada")]])
    mensagem = await bot.send_message(ADMIN_ID, texto_da_senha_da_copia(valor.decode("ascii")),
                                      parse_mode="HTML", reply_markup=teclado)
    db.atualizar_config(backup_dados.CHAVE_STATUS,
                        lambda s: s.update(avisado_chave=marca, mensagem_da_chave=mensagem.message_id))
    logger.info("🔐 [Backup] Senha da cópia fora do servidor enviada ao admin.")

def agendar_copia_de_novo(pacote, tentativa):
    """A cópia que a falha de rede não deixou sair volta daqui a pouco, com o mesmo pacote."""
    scheduler.add_job(mandar_copia_fora, 'date',
                      run_date=datetime.now(fuso_horario) + timedelta(minutes=ESPERA_DA_COPIA_NA_REDE_MIN),
                      args=[pacote, tentativa + 1], id='copia_do_backup_de_novo', replace_existing=True)
    logger.warning(f"🌐 [Backup] A cópia fora do servidor não saiu por falha de rede "
                   f"({tentativa}/{TENTATIVAS_DA_COPIA_NA_REDE}): tento de novo em "
                   f"{ESPERA_DA_COPIA_NA_REDE_MIN} min.")
    registro_processos.registrar("bot_mestre", PROCESSO_DA_COPIA, "adiada (rede)", f"{tentativa}ª vez", ok=None)


async def mandar_copia_fora(pacote, tentativa=1):
    """
    Manda o pacote cifrado no privado (sem som) e apaga a cópia de antes: fica só a mais
    nova. A nova sai antes de a velha sumir, para nunca ficar sem nenhuma. A de mais de
    48 h o Telegram não deixa o bot apagar: fica lá. A que a rede não deixa sair tenta de
    novo (agendar_copia_de_novo); tentativa é a vez desta.
    """
    cifrado = None
    try:
        await mandar_senha_da_copia()
        cifrado = await asyncio.to_thread(backup_dados.cifrar_copia, pacote)
        tamanho = os.path.getsize(cifrado)
        if tamanho > backup_dados.LIMITE_DA_COPIA:
            registro_processos.registrar("bot_mestre", PROCESSO_DA_COPIA, "grande demais",
                                         f"{tamanho / 1024 / 1024:.0f} MB", ok=False)
            await bot.send_message(ADMIN_ID, "💾 <b>A cópia do backup não foi para o seu privado</b>\n"
                                             "O pacote passou do limite do Telegram (49 MB). O backup do "
                                             "servidor está feito; avise o Claude.", parse_mode="HTML")
            return
        quando = datetime.now(fuso_horario)
        mensagem = await bot.send_document(
            ADMIN_ID, FSInputFile(cifrado, filename=f"backup_{quando:%Y-%m-%d_%H%M}.cifrado"),
            caption=legenda_da_copia(quando, tamanho),
            parse_mode="HTML", disable_notification=True)
        anterior = (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("mensagem")
        db.atualizar_config(backup_dados.CHAVE_STATUS, lambda s: s.update(
            mensagem=mensagem.message_id, enviada_em=quando.strftime("%Y-%m-%d %H:%M:%S"), tamanho=tamanho))
        if anterior and anterior != mensagem.message_id:
            try:
                await bot.delete_message(ADMIN_ID, anterior)
            except Exception:
                pass
        registro_processos.registrar("bot_mestre", PROCESSO_DA_COPIA, "enviada",
                                     f"{tamanho / 1024 / 1024:.1f} MB", ok=True)
        logger.info(f"💾 [Backup] Cópia cifrada no privado do admin ({tamanho / 1024 / 1024:.1f} MB).")
    except Exception as e:
        if falha_de_rede(e) and tentativa < TENTATIVAS_DA_COPIA_NA_REDE:
            agendar_copia_de_novo(pacote, tentativa)
            return
        logger.error(f"❌ [Backup] A cópia fora do servidor falhou ({type(e).__name__})")
        registro_processos.registrar("bot_mestre", PROCESSO_DA_COPIA, "falhou", type(e).__name__, ok=False)
        registrar_erro_json(f"mandar_copia_fora: {type(e).__name__}", origem="backup_dados.py")
        try:
            await bot.send_message(ADMIN_ID, "💾 <b>A cópia do backup não foi para o seu privado</b>\n"
                                             f"<code>{type(e).__name__}</code>. O backup do servidor está "
                                             "feito; tento de novo no próximo.", parse_mode="HTML")
        except Exception:
            pass
    finally:
        if cifrado:
            try:
                os.remove(cifrado)
            except OSError:
                pass

def linha_da_copia_fora(agora=None):
    """A linha do /status com a idade da última cópia do backup no privado."""
    enviada = (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("enviada_em") or ""
    try:
        quando = datetime.strptime(enviada, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
    except ValueError:
        return "⚠️ Cópia do backup no seu privado: ainda não saiu"
    horas = ((agora or datetime.now(fuso_horario)) - quando).total_seconds() / 3600
    icone = "🔐" if horas <= IDADE_MAXIMA_BACKUP_H else "⚠️"
    return f"{icone} Cópia do backup no seu privado: há {horas:.0f} h"

@dp.callback_query(F.data == "backup_senha_guardada", StateFilter("*"))
async def senha_da_copia_guardada(callback: types.CallbackQuery):
    """Guardei a senha ✅: apaga a mensagem da senha (ela fica só com o Rafael e no servidor)."""
    if callback.from_user.id != ADMIN_ID: return
    db.atualizar_config(backup_dados.CHAVE_STATUS, lambda s: s.update(
        mensagem_da_chave=None, senha_guardada_em=datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")))
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer("🔐 Mensagem apagada. A senha fica só com você (e no servidor, para cifrar as cópias).",
                          show_alert=True)

def agendar_copia_atrasada():
    """Na subida: sem cópia fora do servidor nas últimas 24 h e com backup = manda a dele em 5 min."""
    enviada = (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("enviada_em") or ""
    if enviada >= (datetime.now(fuso_horario) - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S"):
        return
    ultimo = backup_dados.ultimo_backup()
    if ultimo is None or ultimo[1] > 24:
        return  # o backup atrasado (agendar_backup_atrasado) já manda a cópia depois dele
    scheduler.add_job(mandar_copia_fora, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=5),
                      args=[ultimo[0]], id='copia_do_backup_atrasada', replace_existing=True)
    logger.info("💾 [Backup] Sem cópia fora do servidor nas últimas 24 h: uma sai em 5 min.")

def agendar_backup_atrasado():
    """Na subida: último backup com mais de 24 h (ou nenhum) = um backup daqui a 5 min."""
    ultimo = backup_dados.ultimo_backup()
    if ultimo is None or ultimo[1] > 24:
        scheduler.add_job(backup_diario, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=5),
                          id='backup_atrasado', replace_existing=True)
        logger.info("💾 [Backup] Último backup velho ou inexistente: um novo sai em 5 min.")

# --- Perguntas do Claude ao Rafael ---

def _botoes_do_bot_api(teclado):
    """Os botões no formato do Bot API (o do perguntas_rafael) como o aiogram manda."""
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(**botao) for botao in linha]
                                                 for linha in teclado["inline_keyboard"]])


async def lembrar_perguntas_do_claude():
    """
    A cada volta, manda de novo no privado cada pergunta do Claude ainda sem resposta
    cujo último aviso tem 1 h ou mais (perguntas_rafael.py). Pedido do Rafael:
    DECISOES.md, Trabalho com o Claude.
    """
    async def enviar(texto):
        mensagem = await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", disable_web_page_preview=True)
        # O id volta para o perguntas_rafael apagar o lembrete quando a pergunta for respondida.
        return mensagem.message_id

    # O lembrete novo apaga o anterior: ficam a pergunta (ou o aviso) e o último lembrete, que ainda
    # dá para apagar na resposta ou no visto (pedidos do Rafael, 10/11, e P197 1).
    async def apagar(mensagem):
        try:
            await bot.delete_message(ADMIN_ID, mensagem)
            return True
        except Exception:
            return False
    enviados = await perguntas_rafael.lembrar(enviar, apagar=apagar)
    if enviados:
        logger.info(f"❓ [Perguntas do Claude] {enviados} lembrete(s) no privado.")
        registro_processos.registrar("bot_mestre", "lembrete de pergunta do Claude", "enviado", str(enviados), ok=True)

    # As informações importantes do Claude, do mesmo jeito, até o Vi ✅ (pedido do Rafael, 09/11), e
    # todas juntas numa mensagem, com o Vi ✅ de cada uma (pedido do Rafael, 19/11).
    async def enviar_com_botao(texto, teclado):
        mensagem = await bot.send_message(ADMIN_ID, texto, parse_mode="HTML", disable_web_page_preview=True,
                                          reply_markup=_botoes_do_bot_api(teclado))
        return mensagem.message_id

    informacoes = await perguntas_rafael.lembrar_informacoes(enviar_com_botao, apagar=apagar)
    if informacoes:
        logger.info(f"📌 [Informações do Claude] {informacoes} informação(ões) lembrada(s) no privado.")
        registro_processos.registrar("bot_mestre", "lembrete de informação do Claude", "enviado", str(informacoes),
                                     ok=True)


@dp.callback_query(F.data.startswith(perguntas_rafael.CALLBACK_VI))
async def informacao_vista(callback: types.CallbackQuery):
    """
    O Vi ✅ da informação importante do Claude: os lembretes param e todos saem do privado, também
    o tocado; fica o aviso de onde ela veio, marcado como visto, sem o botão. Pedidos do Rafael
    (09/11 e 10/11): DECISOES.md, Trabalho com o Claude. O lembrete junto de outras que ainda esperam
    o ok fica, sem a vista e com o Vi ✅ das outras (pedido do Rafael, 19/11).
    """
    if callback.from_user is None or callback.from_user.id != ADMIN_ID:
        return
    ident = callback.data.split(":", 1)[1]
    cod = perguntas_rafael.codigo_da_informacao(ident) if ident.isdigit() else ""
    mudou = bool(cod) and perguntas_rafael.marcar_vista(cod)
    await callback.answer("✅ Anotado: você viu. Parei de lembrar." if mudou else "Esta informação já estava vista.")
    tocada = getattr(callback.message, "message_id", None)
    fica, sair, refazer = perguntas_rafael.depois_da_vista(cod, tocada) if cod else (None, [], {})
    if tocada not in refazer:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
    if not cod:
        return
    informacao = perguntas_rafael.informacao(cod)
    apagadas = []
    for mensagem in sair:
        if mensagem in refazer:
            # Junto de outras que ainda esperam o ok: fica, só com elas (sai da lista desta).
            texto, teclado = perguntas_rafael.aviso_das_informacoes(refazer[mensagem])
            try:
                await bot.edit_message_text(texto, chat_id=ADMIN_ID, message_id=mensagem, parse_mode="HTML",
                                            disable_web_page_preview=True, reply_markup=_botoes_do_bot_api(teclado))
            except Exception:
                pass
            apagadas.append(mensagem)
            continue
        try:
            await bot.delete_message(ADMIN_ID, mensagem)
            apagadas.append(mensagem)
        except Exception:
            # Mais de 48 h: o Telegram não deixa apagar; o texto vira "vista".
            try:
                await bot.edit_message_text(perguntas_rafael.texto_da_vista(cod), chat_id=ADMIN_ID,
                                            message_id=mensagem)
            except Exception:
                pass
    if not informacao:
        return
    perguntas_rafael.tirar_mensagens_da_informacao(informacao["id"], apagadas)
    if fica is not None:
        try:
            await bot.edit_message_text(perguntas_rafael.montar_aviso_visto(informacao), chat_id=ADMIN_ID,
                                        message_id=fica, parse_mode="HTML", disable_web_page_preview=True)
        except Exception:
            pass


# --- Monitor de saúde ---
# Checa a cada hora e só fala quando há problema; cada tipo de alerta repete no
# máximo a cada 6 horas.
LIMITE_DISCO_PCT = 80          # % de uso da partição
LIMITE_TEMP_GB = 3             # pasta temp/
LIMITE_FILA_PARADA_H = 4       # horas sem publicar com fila vencida
INTERVALO_REALERTA_H = 6       # não repete o mesmo alerta antes disso

def _ja_alertou(chave):
    """Evita spam: o mesmo alerta só volta depois do intervalo."""
    try:
        registro = db.ler_config("alertas_saude", {})
        ultimo = registro.get(chave)
        if ultimo:
            quando = datetime.strptime(ultimo, "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
            if (datetime.now(fuso_horario) - quando).total_seconds() < INTERVALO_REALERTA_H * 3600:
                return True
        registro[chave] = datetime.now(fuso_horario).strftime("%Y-%m-%d %H:%M:%S")
        db.salvar_config("alertas_saude", registro)
        return False
    except Exception:
        return False

def _tamanho_pasta_gb(pasta):
    """Tamanho da pasta em GB (arquivos que somem no meio são ignorados)."""
    total = 0
    try:
        for raiz, _d, arquivos in os.walk(pasta):
            for nome in arquivos:
                try: total += os.path.getsize(os.path.join(raiz, nome))
                except OSError: pass
    except Exception:
        pass
    return total / (1024 ** 3)

@registro_processos.anotar("bot_mestre", "monitor de saúde")
async def monitor_saude():
    """Roda de hora em hora. Silencioso quando está tudo bem."""
    alertas = []
    try:
        # 1. Disco
        try:
            import shutil
            uso = shutil.disk_usage("/")
            pct = uso.used / uso.total * 100
            if pct >= LIMITE_DISCO_PCT and not _ja_alertou("disco"):
                alertas.append(f"💾 <b>Disco em {pct:.0f}%</b>\nRestam {uso.free / (1024**3):.1f} GB livres.")
        except Exception:
            pass

        # 2. Pasta temp/
        temp_gb = _tamanho_pasta_gb("temp")
        if temp_gb >= LIMITE_TEMP_GB and not _ja_alertou("temp"):
            # Roda a faxina antes de avisar: só avisar deixava a pasta crescer até as 03h.
            removidos, liberados = await asyncio.to_thread(limpar_arquivos_orfaos)
            presos, orfaos, vencidos = await asyncio.to_thread(diagnostico_temp)
            temp_gb = _tamanho_pasta_gb("temp")

            partes = [f"🗂️ <b>Pasta temp/ com {temp_gb:.1f} GB</b>"]
            if removidos:
                partes.append(f"🧹 Faxina automática liberou {liberados / (1024**2):.0f} MB agora "
                              f"({removidos} arquivo(s)).")
            if presos >= orfaos:
                partes.append(f"📦 {presos / (1024**3):.1f} GB estão presos a filas pendentes e a faxina "
                              f"não pode tocar. É volume de fila, não lixo — reduza os prazos das rotas "
                              f"ou o teto diário se quiser encolher.")
            else:
                partes.append(f"🗑️ {orfaos / (1024**3):.1f} GB são órfãos, dos quais {vencidos} arquivo(s) "
                              f"já passaram das {HORAS_PROTEGIDAS_TEMP}h de proteção. Se este número não "
                              f"cair no próximo ciclo, algo está a escrever em temp/ sem apagar.")
            alertas.append("\n".join(partes))

        # 3. Fila do Espião vencida sem publicar
        try:
            agora = datetime.now(fuso_horario)
            fila = ler_fila_clonagem().get("fila", [])
            vencidos = 0
            mais_antigo = None
            for item in fila:
                if item.get("processado") or not item.get("horario_disparo"):
                    continue
                try:
                    hd = datetime.strptime(item["horario_disparo"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
                except Exception:
                    continue
                if hd <= agora:
                    vencidos += 1
                    if mais_antigo is None or hd < mais_antigo:
                        mais_antigo = hd
            if mais_antigo:
                atraso_h = (agora - mais_antigo).total_seconds() / 3600
                if atraso_h >= LIMITE_FILA_PARADA_H and not _ja_alertou("fila_espiao"):
                    alertas.append(f"⏸️ <b>Fila do Espião travada</b>\n{vencidos} vídeo(s) vencido(s), "
                                   f"o mais antigo há {atraso_h:.0f}h.")
        except Exception:
            pass

        # 4. Erros acumulando na última hora (tabela erros_logs do registrar_erro_json)
        try:
            recentes = contar_erros_recentes(horas=1)
            if recentes >= 10 and not _ja_alertou("erros"):
                alertas.append(f"🐛 <b>{recentes} erros na última hora</b>\nConfira o painel de erros.")
        except Exception:
            pass

        # 5. Nada publicado hoje pelo Espião, com fila do dia
        try:
            hoje = datetime.now(fuso_horario).strftime("%Y-%m-%d")
            fila = ler_fila_clonagem().get("fila", [])
            postados_hoje = len([i for i in fila if i.get("processado") and str(i.get("data_postagem", "")).startswith(hoje)])
            # Só os clones com horário até hoje: os de amanhã (D+1) não deviam ter saído.
            pendentes = len([
                i for i in fila
                if not i.get("processado")
                and i.get("horario_disparo") and i["horario_disparo"][:10] <= hoje
            ])
            hora = datetime.now(fuso_horario).hour
            if hora >= 12 and postados_hoje == 0 and pendentes > 5 and not _ja_alertou("sem_postagem"):
                alertas.append(f"🔇 <b>Nenhuma publicação hoje</b>\n{pendentes} vídeo(s) na fila e nada saiu até as {hora}h.")
        except Exception:
            pass

        # 6. Parceiro ativo cuja origem a conta da captura não acessa: nada é capturado
        try:
            for p in ler_parceiros(apenas_ativos=True):
                if p.get("origem_ok") == 0 and p.get("origem_erro") and not _ja_alertou(f"parceiro_{p.get('id')}"):
                    alertas.append(f"👥 <b>Parceiro {html_escape(p.get('nome'))} sem captura</b>\n"
                                   f"A conta da captura não acessa a origem: {html_escape(p.get('origem_erro'))}")
        except Exception:
            pass

        # 7. Backup diário parado
        try:
            ultimo = backup_dados.ultimo_backup()
            idade = ultimo[1] if ultimo else None
            if (idade is None or idade > IDADE_MAXIMA_BACKUP_H) and not _ja_alertou("backup"):
                quando = f"o último tem {idade:.0f} h" if idade is not None else "não há nenhum em ~/backups"
                alertas.append(f"💾 <b>Backup atrasado</b>\n{quando}.")
        except Exception:
            pass

        # 8. Link que saiu sem a marcação de afiliado (a API da Shopee falhou na hora).
        # Decisão do Rafael: DECISOES.md, Canal Viral.
        try:
            sem_marca = contar_links_sem_conversao(horas=1)
            if sem_marca and not _ja_alertou("link_sem_conversao"):
                alertas.append(f"🔗 <b>{sem_marca} link(s) sem a sua marcação de afiliado</b>\n"
                               "Na última hora, a Shopee não converteu e o post saiu com o link original. "
                               "O robô e o motivo estão no /status.")
        except Exception:
            pass

        # 9. Faxina do Acervo Viral sem poder apagar (a conta principal precisa ser admin do canal).
        try:
            problema = faxina_viral.problema_de_permissao()
            if problema and not _ja_alertou("faxina_viral"):
                alertas.append(problema)
        except Exception:
            pass

        if alertas:
            texto = "🩺 <b>ALERTA DE SAÚDE DO SISTEMA</b>\n\n" + "\n\n".join(alertas)
            await bot.send_message(ADMIN_ID, texto, parse_mode="HTML")
            logger.warning(f"🩺 [Saúde] {len(alertas)} alerta(s) enviado(s) ao admin.")

    except Exception as e:
        logger.error(f"❌ [Saúde] Falha no monitor: {e}")

@registro_processos.anotar("bot_mestre", "graves: robôs fora do ar")
async def conferir_graves_do_servidor():
    """
    De hora em hora, os graves que só o alertas.py vê (robô fora do ar, o robô da Shopee
    Vídeo sem rodar, o prazo do pareamento ligado no Motorola dele e, na suspensão, o celular
    do robô sem ligação por falha do servidor), avisados no privado do Rafael como no
    diagnóstico: o GitHub pula boa parte das rodadas agendadas dele, e o aviso chegava horas
    depois. Sem resposta do systemctl, confere só os outros (os robôs fora do ar ficam para o
    diagnóstico).
    """
    caidos = await asyncio.to_thread(alertas.servicos_fora)
    so = alertas.GRAVES_DO_SERVIDOR if caidos is not None else tuple(
        c for c in alertas.GRAVES_DO_SERVIDOR if c != "fora:")
    if caidos is None:
        logger.warning("🩺 [Graves] O systemctl não respondeu: os robôs fora do ar ficam para o diagnóstico.")
    await asyncio.to_thread(alertas.verificar, caidos or [], None, None, so)


async def conferir_o_celular_do_robo():
    """
    De 15 em 15 min, entre as conferências de hora em hora, só o grave do celular do robô sem
    ligação por falha do servidor na suspensão (alertas.CELULAR_DO_SERVIDOR): o robô tenta
    reconectar a cada 15 min, e o aviso sai logo depois dos 30 min sem a ligação.
    Escolha do Rafael (05/11, P155 1): DECISOES.md, Shopee Vídeo. Também o ajudante do celular que
    o preparo de uma conexão viu faltando (P386 1): o bot o instala pelo explorar, no Horário do
    Robô, sem esperar a instalação.
    """
    await asyncio.to_thread(alertas.verificar, [], None, None, (alertas.CELULAR_DO_SERVIDOR,))
    try:
        await painel_shopee_video.instalar_o_ajudante_que_falta()
    except Exception as e:
        logger.warning(f"⚠️ [Celular do robô] O ajudante que falta não foi instalado agora: {type(e).__name__}")


def contar_links_sem_conversao(horas=24):
    """Links que saíram sem a marcação de afiliado (o api_shopee registra no erros_logs)."""
    corte = (datetime.now(fuso_horario) - timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as con:
            return con.execute("SELECT COUNT(*) FROM erros_logs WHERE origem = ? AND timestamp >= ?",
                               (ORIGEM_SEM_CONVERSAO, corte)).fetchone()[0]
    except sqlite3.Error:
        return 0


def contar_erros_recentes(horas=1):
    """Erros gravados pelo registrar_erro_json (tabela erros_logs) nas últimas horas."""
    corte = (datetime.now(fuso_horario) - timedelta(hours=horas)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            total = conexao.execute("SELECT COUNT(*) FROM erros_logs WHERE timestamp >= ?", (corte,)).fetchone()[0]
        return total
    except sqlite3.Error:
        return 0


# --- /status: o que está no ar, sem abrir o servidor ---
SERVICOS_SISTEMA = (
    ("bot_mestre_bot", "Bot Mestre"),
    ("divulgacao_canal_bot", "Divulgação"),
    ("motor_userbot_bot", "Motor Userbot"),
    ("espelhador_videos_autorais_bot", "Autorais"),
    ("downloader_bot", "Baixador"),
)


def estado_servico(nome):
    """(estado, desde, reinícios) pelo systemctl; ('?', '', None) fora do servidor."""
    try:
        r = subprocess.run(["systemctl", "show", f"{nome}.service", "-p", "ActiveState",
                            "-p", "ActiveEnterTimestamp", "-p", "NRestarts"],
                           capture_output=True, text=True, timeout=5)
        props = dict(linha.split("=", 1) for linha in r.stdout.splitlines() if "=" in linha)
    except Exception:
        return "?", "", None
    desde = ""
    partes = (props.get("ActiveEnterTimestamp") or "").split()
    if len(partes) >= 3:   # "Sat 2026-10-03 18:40:00 -03"
        try:
            desde = datetime.strptime(f"{partes[1]} {partes[2]}", "%Y-%m-%d %H:%M:%S").strftime("%d/%m %H:%M")
        except ValueError:
            pass
    return props.get("ActiveState") or "?", desde, props.get("NRestarts")


def versao_no_ar():
    """Commit em que o servidor está (o deploy faz git reset para o commit aprovado)."""
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%h %cd", "--date=format:%d/%m %H:%M"],
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() or "?"
    except Exception:
        return "?"


def montar_status():
    """Texto do /status: serviços, versão, disco, contas dos Autorais e últimos erros."""
    import html
    import shutil
    linhas = ["🩺 <b>Status do sistema</b>", f"📦 Versão no ar: <code>{html.escape(versao_no_ar())}</code>", ""]
    for nome, rotulo in SERVICOS_SISTEMA:
        estado, desde, reinicios = estado_servico(nome)
        icone = "✅" if estado == "active" else ("❔" if estado == "?" else "❌")
        extra = f" · desde {desde}" if desde else ""
        if reinicios and reinicios != "0":
            extra += f" · {reinicios} reinício(s) automático(s)"
        linhas.append(f"{icone} {rotulo}: <b>{estado}</b>{extra}")

    try:
        uso = shutil.disk_usage("/")
        linhas.append(f"\n💾 Disco: {uso.used / uso.total * 100:.0f}% usado "
                      f"({uso.free / (1024 ** 3):.1f} GB livres)")
    except Exception:
        pass
    try:
        ultimo = backup_dados.ultimo_backup()
        if ultimo:
            icone = "🗄️" if ultimo[1] <= IDADE_MAXIMA_BACKUP_H else "⚠️"
            linhas.append(f"{icone} Último backup: há {ultimo[1]:.0f} h ({ultimo[2] / 1024 / 1024:.1f} MB)")
        else:
            linhas.append("⚠️ Nenhum backup em ~/backups")
        linhas.append(linha_da_copia_fora())
    except Exception:
        pass

    try:
        contas = pool_contas.listar_contas()
        if contas:
            saude = pool_contas.avaliar_saude(contas, pool_contas.ler_ocupacao(), pool_contas.ler_atividade())
            ok = sum(1 for p in saude["postos"] if p["ok"])
            linhas.append(f"👥 Contas dos Autorais: {ok}/{len(saude['postos'])} ✅ (detalhes em Vídeos Autorais → Contas 👥)")
    except Exception:
        pass

    try:
        linhas.append(html.escape(faxina_viral.linha_status()))
    except Exception:
        pass

    sem_marca = contar_links_sem_conversao(24)
    linhas.append(f"🔗 Links sem a sua marcação de afiliado (24 h): <b>{sem_marca}</b>"
                  + (" ⚠️" if sem_marca else " ✅"))
    linhas.append(f"\n🐛 Erros na última hora: <b>{contar_erros_recentes(1)}</b>")
    try:
        with db.conexao() as conexao:
            ultimos = conexao.execute(
                "SELECT timestamp, origem, erro FROM erros_logs ORDER BY id DESC LIMIT 5").fetchall()
    except sqlite3.Error:
        ultimos = []
    for quando, origem, erro in ultimos:
        linhas.append(f"• <code>{html.escape(str(quando)[5:16])}</code> [{html.escape(str(origem))}] "
                      f"{html.escape(str(erro)[:90])}")
    return "\n".join(linhas)


@dp.message(Command("status"), StateFilter("*"))
async def comando_status(message: types.Message, state: FSMContext):
    """/status: serviços no ar, versão, disco, contas e últimos erros (só o admin)."""
    if message.from_user.id != ADMIN_ID: return
    await message.answer(montar_status(), parse_mode="HTML")


# --- main(): agenda os jobs e sobe o bot (fica no fim do arquivo) ---
PROCESSO_DA_PARADA = "parada do robô"


@dp.shutdown()
async def esperar_os_envios_em_curso():
    """
    O systemd parou o bot (deploy ou reinício): nenhum job novo começa, e o vídeo que está subindo termina de ir antes de o aiogram
    fechar a conexão (envios_em_curso). Cortado no meio, ele já podia estar no canal, e a fila o mandava de novo.
    """
    if scheduler.running:
        scheduler.pause()
    havia, segundos, ficaram = await envios_a_caminho.esperar()
    if havia:
        resultado, detalhe = envios_em_curso.em_palavras(havia, segundos, ficaram)
        logger.info(f"🛬 Parada do bot: {resultado} ({detalhe}).")
        registro_processos.registrar("bot_mestre", PROCESSO_DA_PARADA, resultado, detalhe, ok=not ficaram)


def sair_sem_esperar_as_threads():
    """
    O fim do bot depois que o systemd o para (deploy ou reinício): sai na hora, sem esperar as threads que ainda
    trabalham. A IA responde numa thread (api_gemini, até LIMITE_DA_RESPOSTA_S), e o asyncio e o Python esperam cada
    thread acabar antes de sair: com uma resposta da IA a caminho, o bot passava do tempo que o systemd espera (90 s)
    e era morto à força (checkup: "não parou no tempo e foi morto"). O que a thread fazia se perde como na parada à
    força, mas sem os 90 s com o bot fora do ar; o que foi gravado no banco já está lá.
    """
    import logging
    logging.shutdown()
    os._exit(0)


async def main():
    """Agenda os jobs, monta a grade de hoje, limpa painéis órfãos e começa o polling."""
    # Grade do dia, todo dia às 00:01
    scheduler.add_job(agendar_tarefas_diarias, 'cron', hour=0, minute=1, timezone=FUSO_STR)
    
    # Tabela do buscador; lixeira persistente às 03:00
    _iniciar_tabela_buscas()
    scheduler.add_job(varredor_de_lixeira, 'cron', hour=3, minute=0, timezone=FUSO_STR)
    agendar_faxina_atrasada()

    # A lista das mudanças do Claude no dia (P449 1).
    scheduler.add_job(mandar_as_mudancas_do_dia, 'cron', hour=mudancas_rafael.HORA_DA_LISTA[0],
                      minute=mudancas_rafael.HORA_DA_LISTA[1], timezone=FUSO_STR, id='mudancas_do_dia',
                      replace_existing=True, misfire_grace_time=3600)

    # Os jobs de hora em hora (ou a cada 6 h) rodam num minuto fixo, e não "1 h depois de
    # ligar": cada deploy reinicia o bot, e o intervalo recomeçava do zero, pulando vezes.
    # O checkup cobra a meta de cada job (pedido do Rafael, P12).
    # Decisão do Rafael: DECISOES.md, Monitor, deploy e servidor
    # Faxina de disco a cada 6 h, além do varredor das 03h: com 24 h de proteção e uma
    # passagem por dia, um órfão criado logo depois das 03h esperava quase 48 h.
    scheduler.add_job(faxina_disco_periodica, 'cron', hour='*/6', minute=13, timezone=FUSO_STR,
                      id='faxina_disco_loop', replace_existing=True)

    # Monitor de saúde (avisa o admin no privado)
    # Com folga para atrasar: sem ela, o job que acha o laço ocupado por mais de 1 s na
    # hora marcada é pulado (24/10: 19 de 24).
    scheduler.add_job(monitor_saude, 'cron', minute=7, timezone=FUSO_STR, id='monitor_saude_loop',
                      replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
    # Os graves que o diagnóstico do GitHub conferia sozinho (robô fora do ar e o robô da
    # Shopee Vídeo sem rodar), também aqui: o GitHub pula boa parte das rodadas dele.
    scheduler.add_job(conferir_graves_do_servidor, 'cron', minute=37, timezone=FUSO_STR,
                      id='graves_do_servidor_loop', replace_existing=True,
                      misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
    # O celular do robô sem ligação por falha do servidor na suspensão, também entre elas (P155 1).
    scheduler.add_job(conferir_o_celular_do_robo, 'cron', minute='7,22,52', timezone=FUSO_STR,
                      id='celular_do_robo_loop', replace_existing=True,
                      misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)

    # Os vídeos do robô da Shopee Vídeo, aprovados e postados, para a fila do Canal Afiliados.
    scheduler.add_job(levar_videos_do_robo_ao_canal, 'interval', minutes=5, id='robo_no_canal_loop',
                      replace_existing=True, coalesce=True)

    # Perguntas do Claude sem resposta: confere a cada 5 min e lembra de hora em hora,
    # contando do último aviso (um restart não adianta nem atrasa o lembrete).
    scheduler.add_job(lembrar_perguntas_do_claude, 'interval', minutes=5, id='perguntas_do_claude_loop',
                      replace_existing=True)
    # O link dos cupons que o Claude manda guardar pelo avisar.yml (acao=link-cupons) entra em até 1 min.
    scheduler.add_job(guardar_o_link_pedido_pelo_claude, 'interval', minutes=1, id='link_da_isca_pedido_loop',
                      replace_existing=True)

    # Painel de submissão do Grupo Público: renovado com 24 h, antes do limite de 48 h
    # do Telegram para o bot apagar o anterior
    scheduler.add_job(renovar_botao_ofertas_velho, 'cron', minute=37, timezone=FUSO_STR, id='renovar_painel_ofertas',
                      replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)

    # O painel do Buscador, na Central de Achadinhos: renovado com 24 h, antes de o Autoexcluir do grupo o apagar.
    scheduler.add_job(renovar_painel_busca_velho, 'cron', minute=43, timezone=FUSO_STR, id='renovar_painel_busca',
                      replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)

    # O Me avise se baixar 🔔 do Buscador: de manhã, à noite e, só nas datas duplas, logo depois da 0h.
    scheduler.add_job(conferir_avisos_de_preco, 'cron', hour='0,10,20', minute=23, timezone=FUSO_STR, id='avisos_de_preco',
                      replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)

    # Backup diário do banco, sessões e .env (e um já, se o último estiver velho)
    scheduler.add_job(backup_diario, 'cron', hour=3, minute=40, timezone=FUSO_STR,
                      id='backup_diario', replace_existing=True)
    agendar_backup_atrasado()
    agendar_copia_atrasada()
    # Os passos dos fluxos parados há mais de um dia saem do banco (armazem_fsm).
    try:
        armazem_fsm.faxina()
    except Exception as e:
        logger.warning(f"⚠️ [FSM] Faxina dos passos guardados falhou ({type(e).__name__}).")

    # Contas dos Autorais: avisa no privado quando uma conta para ou volta na função dela
    scheduler.add_job(verificar_saude_contas, 'interval', minutes=2, id='saude_contas_loop', replace_existing=True)

    # Divulgação: avisa no privado o alvo que o userbot pausou por falta de acesso
    scheduler.add_job(avisar_alvos_sem_acesso, 'interval', minutes=2, id='alvos_sem_acesso_loop', replace_existing=True)
    scheduler.add_job(avisar_rotas_sem_permissao, 'interval', minutes=2, id='rotas_sem_permissao_loop', replace_existing=True)
    # O registro dos administradores é montado pelo divulgacao_canal; o aviso sai daqui.
    scheduler.add_job(painel_admins.avisar_mudancas, 'interval', minutes=15, id='admins_mudancas_loop', replace_existing=True)
    scheduler.add_job(painel_admins.avisar_registro_privado, 'interval', minutes=15, id='registro_privado_aviso', replace_existing=True)

    # Motor de publicação dos parceiros
    scheduler.add_job(motor_parceiros_step, 'interval', minutes=2, id='motor_parceiros_loop', replace_existing=True)

    # Fechamento do dia de captura dos parceiros: sorteia a cota e apaga o excedente
    # do disco no mesmo dia, sem esperar os 30 dias do D+X.
    scheduler.add_job(fechamento_do_dia_dos_parceiros, 'cron', hour=23, minute=55,
                      timezone=FUSO_STR, id='fechamento_dia_parceiros', replace_existing=True)

    # Métricas do dia (prova social das rotinas)
    scheduler.add_job(coletar_metricas_diarias, 'cron', hour=HORA_DAS_METRICAS[0], minute=HORA_DAS_METRICAS[1],
                      timezone=FUSO_STR, id='coleta_metricas_diarias', replace_existing=True)
    scheduler.add_job(tirar_a_foto_que_faltou, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=1),
                      id='metricas_que_faltaram', replace_existing=True, misfire_grace_time=None)

    # Os avisos das datas duplas (P377 1): o lembrete três dias antes, a véspera às 19h e o post sem som à 0h da data. Na
    # janela do atrasado, a cada 30 min, sai o que ainda não saiu (a conversão ou o Telegram que falhou); ao ligar, o que
    # o bot desligado perdeu. Cada aviso sai uma vez por lugar.
    ultima_hora = rotinas.JANELA_DO_AVISO_ATRASADO_H - 1
    scheduler.add_job(avisos_da_data_dupla, 'cron', minute='0,30', timezone=FUSO_STR,
                      hour=f"{rotinas.HORA_DO_AVISO_DA_VESPERA}-{rotinas.HORA_DO_AVISO_DA_VESPERA + ultima_hora}",
                      id='data_dupla_vespera', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA,
                      coalesce=True)
    scheduler.add_job(avisos_da_data_dupla, 'cron', minute='0,30', timezone=FUSO_STR,
                      hour=f"{rotinas.HORA_DO_LEMBRETE}-{rotinas.HORA_DO_LEMBRETE + ultima_hora}",
                      id='data_dupla_lembrete', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA,
                      coalesce=True)
    scheduler.add_job(avisos_da_data_dupla, 'cron', hour=f"0-{ultima_hora}", minute='0,30', timezone=FUSO_STR,
                      id='data_dupla_dia', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA,
                      coalesce=True)
    scheduler.add_job(avisos_da_data_dupla, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=1),
                      id='data_dupla_atrasada', replace_existing=True, misfire_grace_time=None)
    scheduler.add_job(por_a_apresentacao_dos_canais, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=1),
                      id='apresentacao_dos_canais', replace_existing=True, misfire_grace_time=None)
    # E uma vez por dia: a foto nova chega ao servidor sem reiniciar o bot (o deploy não reinicia ninguém por uma imagem).
    scheduler.add_job(por_a_apresentacao_dos_canais, 'cron', hour=10, minute=16, timezone=FUSO_STR,
                      id='apresentacao_dos_canais_do_dia', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA,
                      coalesce=True)
    # A mensagem fixada dos canais: ao ligar e, todo dia, a do Viral que está para vencer (o Autoexcluir de 7 dias).
    scheduler.add_job(por_o_comeco_dos_canais, 'date', run_date=datetime.now(fuso_horario) + timedelta(minutes=2),
                      id='comeco_dos_canais_ao_ligar', replace_existing=True, misfire_grace_time=None)
    scheduler.add_job(por_o_comeco_dos_canais, 'cron', hour=10, minute=19, timezone=FUSO_STR,
                      id='comeco_dos_canais', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA, coalesce=True)
    # Na véspera, o texto pronto para o WhatsApp do Rafael, no privado, logo depois dos avisos dos canais.
    scheduler.add_job(texto_da_vespera_para_o_whatsapp, 'cron', minute='5,35', timezone=FUSO_STR,
                      hour=f"{rotinas.HORA_DO_AVISO_DA_VESPERA}-{rotinas.HORA_DO_AVISO_DA_VESPERA + ultima_hora}",
                      id='data_dupla_whatsapp', replace_existing=True, misfire_grace_time=FOLGA_DOS_JOBS_DE_HORA,
                      coalesce=True)
    
    # Aviso diário da Pausa Programada (09:00)
    scheduler.add_job(verificar_pausa_diaria, 'cron', hour=9, minute=0, timezone=FUSO_STR)
    
    # Fim da Pausa Programada (de minuto em minuto)
    logger.info("🚀 Iniciando monitoramento de retomada de pausa minuto a minuto...")
    scheduler.add_job(verificar_retorno_pausa_minuto, 'interval', minutes=1, timezone=FUSO_STR)
    
    # Motor do Espião (de minuto em minuto)
    scheduler.add_job(processar_fila_espiao, 'interval', minutes=1, timezone=FUSO_STR)

    # Sincronização financeira com a Shopee (de hora em hora)
    scheduler.add_job(sincronizar_financeiro_horario, 'cron', minute=0, timezone=FUSO_STR)
    
    # Pente fino dos pedidos pendentes antigos (02:00)
    scheduler.add_job(varredura_retroativa_pendentes, 'cron', hour=2, minute=0, timezone=FUSO_STR)
    # Toda segunda de manhã: as vendas da semana por canal e por produto (vendas.py).
    scheduler.add_job(relatorio_semanal_de_vendas, 'cron', day_of_week='mon', hour=9, minute=13,
                      timezone=FUSO_STR, id='relatorio_semanal_vendas', replace_existing=True)
    # Todo dia de manhã: os sinais de tendência dos vídeos da fonte do robô (P135; e um já, se o
    # dia ainda não tem).
    scheduler.add_job(anotar_tendencia_da_fonte, 'cron', hour=tendencia_shopee_video.HORA_DA_ANOTACAO.hour,
                      minute=tendencia_shopee_video.HORA_DA_ANOTACAO.minute, timezone=FUSO_STR,
                      id='tendencia_da_fonte', replace_existing=True)
    agendar_tendencia_atrasada()
    # Todo dia: os anúncios dos posts do robô da Shopee Vídeo, e o aviso do post que perdeu o dele (P364 1; e uma já,
    # se o dia ainda não tem).
    scheduler.add_job(conferir_os_anuncios_dos_posts, 'cron', hour=reposicao_shopee_video.HORA_DA_CONFERENCIA.hour,
                      minute=reposicao_shopee_video.HORA_DA_CONFERENCIA.minute, timezone=FUSO_STR,
                      id='reposicao_dos_posts', replace_existing=True)
    agendar_conferencia_atrasada()

    # Relatório diário de saúde dos canais (11:00)
    scheduler.add_job(checkup_diario_grupos, 'cron', hour=11, minute=0, timezone=FUSO_STR)

    # Garimpo do Achadinhos: cada ciclo agenda o seguinte com intervalo sorteado
    # (rajada/normal/sumiço), sem horário fixo.
    agendar_proximo_garimpo(primeiro=True)
    
    # Fiscal da fila do principal (de minuto em minuto)
    scheduler.add_job(motor_fila_minuto, 'interval', minutes=1, timezone=FUSO_STR)
    
    por_os_convites_do_viral()
    # Grade de hoje já na subida, com os horários que já estavam marcados (um deploy não
    # empurra as rotinas para mais tarde).
    agendar_tarefas_diarias(manter_horarios=True)

    # Menu que estava aberto quando o robô parou volta ao Painel Inicial no horário certo
    rearmar_inatividade_apos_reinicio()

    scheduler.start()
    logger.info("🔍 Verificando status de pausa programada na inicialização...")
    dados_pausa = ler_pausa_programada()
    if dados_pausa.get("ativa") and "rotina" in dados_pausa.get("servicos_pausados", []):
        dados_rotina = ler_config_rotina()
        dados_rotina["pausado"] = True
        salvar_config_rotina(dados_rotina)
        logger.info("⏸️ Rotinas estavam em pausa programada. Marcado como pausado no JSON com sucesso.")
    # Falhas de tasks assíncronas vão para o log
    asyncio.get_running_loop().set_exception_handler(capturar_falha_task)

    # Painéis de submissão que o restart deixou órfãos
    await limpar_paineis_orfaos()
    await conferir_botao_ofertas_ao_ligar()
    await atualizar_texto_do_painel_busca()
    await renovar_painel_busca_velho()

    await dp.start_polling(bot)
    # O polling só acaba quando o systemd para o bot: sai sem esperar as threads (sair_sem_esperar_as_threads).
    sair_sem_esperar_as_threads()

if __name__ == '__main__':
    asyncio.run(main())

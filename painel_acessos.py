"""
Acessos do Servidor: roteador do bot_mestre (Opções do Servidor → Acessos do Servidor 🔐).

Mostra, no privado do Rafael, onde entrar em cada serviço por trás dos robôs, no
mesmo formato das Informações de Acesso do Disparador de Notas (link, login para
copiar e senha escondida):
- Tailscale: a rede privada que liga o servidor ao celular de verdade. Entra pelo
  Google, então guarda só qual conta Google; a senha é a do Google e não fica aqui.
- Oracle Cloud: onde o servidor dos robôs roda. Guarda o nome da conta na nuvem,
  o e-mail e a senha.
- Cópia do backup (a que o bot manda todo dia no privado): onde o Rafael guardou a
  senha dela (o link do arquivo ou o lugar), nunca a senha. A legenda de cada cópia
  mostra o mesmo lugar, para achá-la mesmo com o servidor fora do ar.
- Curso que o robô grava (P288 3): o link, o login e a senha do curso, que o Rafael
  manda ao Claude na conversa (pedido dele, 22/11) e o Claude guarda por aqui; o robô
  usa para entrar no curso no Chrome do celular quando precisar.
- Cursos guardados para depois (pedido dele de 13/12: "Esse botão não deve ser apenas do
  próximo e sim de todos os cursos q eu qser inserir"): a lista dos cursos que ele quer
  pôr na gravação, cada um com o nome, o link, o login (e-mail ou usuário) e a senha,
  pelos botões Adicionar, Editar e Remover Curso ou pelo Claude. O curso de cima continua
  o que o robô grava agora; quando ele acabar, o próximo da lista passa para o lugar dele.
- Chave do Baixador 🔑 (P452 3, 22/12/2026): a chave da conta grátis da Apify, o serviço que
  baixa os vídeos da Shopee Vídeo para o Baixador enquanto a Shopee bloqueia o servidor. A
  tela ensina a criar a conta e a chave; a que ele manda é conferida, guardada (servico_apify)
  e testada na hora com o último vídeo pedido ao Baixador.
- Chave da Shopee 🔑 (01/01/2027, 19h54: "Mas não seria mais seguro mudar?"): a chave da API de
  afiliado, que cria os links e lê as vendas. A tela ensina a criar outra no site do afiliado; a
  que ele manda é testada criando um link, guardada (chave_shopee) e vale em todos os robôs na hora.
Os dados são do Rafael e vêm pelo próprio bot (botões Editar) ou, cifrados com a
chave do servidor, pelo Claude (avisar.yml, acao=acesso: `guardar`), na chave
"acessos_servidor" das configurações: o repositório é público, então nada disso
fica no código. A mensagem em que ele manda a senha é apagada da conversa logo
depois de guardada, e nenhum dado vai para o log.
Decisão do Rafael: DECISOES.md, Monitor, deploy e servidor.
"""
import asyncio
import html
import json
import logging
import os
import re
import sys

from aiogram import Router, Bot, types, F
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import KeyboardButton
from teclados import montar_teclado

import api_shopee
import chave_shopee
import db
import edicao_claude
import mudancas_rafael
import registro_processos
import servico_apify

logger = logging.getLogger("Acessos")

router = Router()
bot_instance = None
ADMIN_ID = None

CHAVE_CONFIG = "acessos_servidor"
LINK_TAILSCALE = "https://login.tailscale.com/"
LINK_ORACLE = "https://cloud.oracle.com/"
MANTER = "Manter como Está ⏭️"
EDITAR_BACKUP = "Editar Senha do Backup ✏️"
LIMITE_DO_ONDE = 500
# A senha da cópia (uma chave Fernet: 43 letras e um "=") não fica aqui: só onde ela está.
PARECE_A_SENHA = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{43}=")
# O que cada serviço guarda: os campos dos botões Editar, os únicos que o guardar aceita.
CAMPOS = {"tailscale": ("email",), "oracle": ("conta", "email", "senha"), "backup": ("onde",),
          "curso": ("link", "email", "senha")}
NOMES = {"tailscale": "a conta do Tailscale", "oracle": "o acesso da Oracle",
         "backup": "onde está a senha da cópia do backup", "curso": "o acesso do curso que o robô grava",
         "cursos": "o acesso de curso guardado para depois"}
# A lista dos cursos guardados para depois (CHAVE_CONFIG, "cursos"), cada um com estes campos.
CAMPOS_DO_CURSO = ("nome", "link", "login", "senha")
ADICIONAR_CURSO = "Adicionar Curso ➕"
EDITAR_CURSO = "Editar Curso ✏️"
REMOVER_CURSO = "Remover Curso 🗑️"
CONFIRMAR_REMOCAO = "Remover ✅"
LIMITE_DO_LOGIN = 200
LIMITE_DO_NOME_DO_CURSO = 60
MAXIMO_DE_CURSOS = 20
# O curso ainda não tem botão Editar: o Rafael manda o acesso ao Claude, que guarda pelo guardar.
SEM_O_CURSO = "<i>não cadastrado (mande ao Claude na conversa)</i>"
CHAVE_DO_BAIXADOR = "Chave do Baixador 🔑"
TIRAR_A_CHAVE_DO_BAIXADOR = "Tirar a Chave do Baixador 🗑️"
PROCESSO_DA_CHAVE = "Baixador: chave da Apify"
CHAVE_DA_SHOPEE = "Chave da Shopee 🔑"
PROCESSO_DA_SHOPEE = "Shopee: chave da API trocada"
# Tratado no bot_mestre, junto do botão Opções do Servidor ⚙️, dono daquele teclado.
VOLTAR = "Voltar às Opções do Servidor 🔙"


def configurar_dependencias(bot: Bot, admin_id):
    global bot_instance, ADMIN_ID
    bot_instance, ADMIN_ID = bot, admin_id


def _admin(message):
    return message.from_user is not None and message.from_user.id == ADMIN_ID


class AcessosFluxo(StatesGroup):
    menu = State()
    aguardando_tailscale_email = State()
    aguardando_oracle_conta = State()
    aguardando_oracle_email = State()
    aguardando_oracle_senha = State()
    aguardando_backup_onde = State()
    aguardando_chave_do_baixador = State()
    aguardando_chave_da_shopee = State()
    aguardando_curso_escolha = State()
    aguardando_curso_remocao = State()
    aguardando_curso_nome = State()
    aguardando_curso_link = State()
    aguardando_curso_login = State()
    aguardando_curso_senha = State()


# --- Dados ---

def ler_acessos():
    """{"tailscale": {...}, "oracle": {...}, "backup": {...}}, com dicionário vazio no que falta cadastrar."""
    dados = db.ler_config(CHAVE_CONFIG, {}) or {}
    return {servico: dict(dados.get(servico) or {}) for servico in CAMPOS}


def salvar_servico(servico, campos):
    """Grava os campos de um serviço, sem mexer no outro."""
    def alterar(dados):
        dados.setdefault(servico, {}).update(campos)
    db.atualizar_config(CHAVE_CONFIG, alterar)


def ler_cursos():
    """
    Os cursos guardados para depois, na ordem em que entraram: [{nome, link, login, senha}]. O lugar único do
    próximo curso, de antes da lista, entra como o 1º, até a lista ser gravada de novo.
    """
    dados = db.ler_config(CHAVE_CONFIG, {}) or {}
    cursos = [{campo: str(curso.get(campo) or "") for campo in CAMPOS_DO_CURSO}
              for curso in (dados.get("cursos") or []) if isinstance(curso, dict)]
    antigo = dados.get("proximo_curso") or {}
    if isinstance(antigo, dict) and antigo.get("link") and not any(c["link"] == antigo["link"] for c in cursos):
        cursos.insert(0, {"nome": "Próximo curso", **{campo: str(antigo.get(campo) or "")
                                                       for campo in CAMPOS_DO_CURSO if campo != "nome"}})
    return cursos


def salvar_cursos(cursos):
    """Grava a lista inteira dos cursos guardados (e tira o lugar único de antes dela)."""
    def alterar(dados):
        dados["cursos"] = [{campo: curso.get(campo, "") for campo in CAMPOS_DO_CURSO} for curso in cursos]
        dados.pop("proximo_curso", None)
    db.atualizar_config(CHAVE_CONFIG, alterar)


def onde_esta_a_senha():
    """Onde o Rafael guardou a senha da cópia do backup, ou "" se ainda não disse."""
    return (ler_acessos()["backup"].get("onde") or "").strip()


def texto_do_onde(onde):
    """O lugar no HTML do Telegram: o link fica clicável; um lugar escrito aparece como veio."""
    if re.fullmatch(r"https?://\S+", onde or ""):
        link = html.escape(onde, quote=True)
        return f'<a href="{link}">{link}</a>'
    return html.escape(onde or "")


def parece_email(texto):
    texto = (texto or "").strip()
    usuario, arroba, dominio = texto.partition("@")
    return bool(usuario and arroba and "." in dominio and " " not in texto)


def link_do_site(texto):
    """
    O endereço do site como o Rafael escreve (com ou sem o https://), ou "" se não parece um. O link também vale no meio
    do texto, porque o compartilhar do celular põe o título da página antes dele, e com a 1ª letra maiúscula do teclado
    (Https://).
    """
    texto = (texto or "").strip()
    com_o_https = re.search(r"https?://\S+", texto, re.I)
    if com_o_https:
        inicio, resto = com_o_https.group(0).split("://", 1)
        texto = f"{inicio.lower()}://{resto}"
    elif texto:
        texto = "https://" + texto
    return texto if re.fullmatch(r"https?://[^\s/]+\.[^\s]+", texto) else ""


# --- Painel ---

def teclado_painel():
    return montar_teclado([
        [KeyboardButton(text="Editar Tailscale ✏️"), KeyboardButton(text="Editar Oracle ✏️")],
        [KeyboardButton(text=EDITAR_BACKUP)],
        [KeyboardButton(text=CHAVE_DA_SHOPEE), KeyboardButton(text=CHAVE_DO_BAIXADOR)],
        [KeyboardButton(text=ADICIONAR_CURSO)],
        [KeyboardButton(text=EDITAR_CURSO), KeyboardButton(text=REMOVER_CURSO)],
        [KeyboardButton(text=VOLTAR)],
    ])


def teclado_pergunta(tem_valor):
    """Cancelar e, quando já há um valor guardado, o botão para mantê-lo."""
    linhas = [[KeyboardButton(text=MANTER)]] if tem_valor else []
    return montar_teclado(linhas + [[KeyboardButton(text="Cancelar ❌")]])


def _copiavel(valor, botao):
    if valor:
        return f"<code>{html.escape(valor)}</code>"
    return f"<i>não cadastrado (toque em {botao})</i>"


def _bloco_do_curso(numero, curso):
    link = texto_do_onde(curso["link"]) if curso.get("link") else "<i>sem link</i>"
    login = f"<code>{html.escape(curso['login'])}</code>" if curso.get("login") else "<i>sem login</i>"
    senha = f"<tg-spoiler>{html.escape(curso['senha'])}</tg-spoiler>" if curso.get("senha") else "<i>sem senha</i>"
    return (f"<b>{numero}. {html.escape(curso.get('nome') or 'Curso')}</b>\n🔗 <b>Link:</b> {link}\n"
            f"👤 <b>Login:</b> {login}\n🔑 <b>Senha:</b> {senha}")


def texto_painel(acessos, cursos=None):
    tailscale, oracle = acessos["tailscale"], acessos["oracle"]
    senha = oracle.get("senha")
    senha_oracle = (f"<tg-spoiler>{html.escape(senha)}</tg-spoiler>" if senha
                    else "<i>não cadastrada (toque em Editar Oracle ✏️)</i>")
    onde = (acessos["backup"].get("onde") or "").strip()
    onde_backup = texto_do_onde(onde) if onde else f"<i>não cadastrado (toque em {EDITAR_BACKUP})</i>"
    curso = acessos["curso"]
    link_do_curso = texto_do_onde(curso["link"]) if curso.get("link") else SEM_O_CURSO
    login_do_curso = f"<code>{html.escape(curso['email'])}</code>" if curso.get("email") else SEM_O_CURSO
    senha_do_curso = (f"<tg-spoiler>{html.escape(curso['senha'])}</tg-spoiler>" if curso.get("senha")
                      else SEM_O_CURSO.replace("cadastrado", "cadastrada"))
    cursos = ler_cursos() if cursos is None else cursos
    lista = ("\n\n".join(_bloco_do_curso(numero, curso) for numero, curso in enumerate(cursos, 1)) if cursos
             else f"<i>nenhum ainda (toque em {ADICIONAR_CURSO})</i>")
    return (
        "🔐 <b>Acessos do Servidor (Privado)</b>\n\n"
        "🌐 <b>Tailscale (rede privada do celular):</b>\n"
        f"🔗 <b>Link:</b> {LINK_TAILSCALE}\n"
        "🔓 <b>Entrar:</b> pelo Google (botão <i>Sign in with Google</i>)\n"
        f"👤 <b>Conta Google:</b> {_copiavel(tailscale.get('email'), 'Editar Tailscale ✏️')}\n"
        "🔑 <b>Senha:</b> a da sua conta Google\n\n"
        "☁️ <b>Oracle Cloud (servidor dos robôs):</b>\n"
        f"🔗 <b>Link:</b> {LINK_ORACLE}\n"
        f"🏢 <b>Nome da conta na nuvem:</b> {_copiavel(oracle.get('conta'), 'Editar Oracle ✏️')}\n"
        f"👤 <b>Login:</b> {_copiavel(oracle.get('email'), 'Editar Oracle ✏️')}\n"
        f"🔑 <b>Senha:</b> {senha_oracle}\n\n"
        "💾 <b>Cópia do backup (a que chega aqui todo dia):</b>\n"
        f"🔑 <b>Onde está a senha:</b> {onde_backup}\n\n"
        "🛒 <b>Shopee (a chave que cria os seus links e lê as suas vendas):</b>\n"
        f"🔑 <b>Chave:</b> {situacao_da_chave_da_shopee()}\n\n"
        "📥 <b>Baixador (a conta grátis da Apify, que baixa os vídeos da Shopee Vídeo):</b>\n"
        f"🔑 <b>Chave:</b> {situacao_da_chave_do_baixador()}\n\n"
        "🎓 <b>Curso que o robô grava (aulas para o Claude estudar):</b>\n"
        f"🔗 <b>Link:</b> {link_do_curso}\n"
        f"👤 <b>Login:</b> {login_do_curso}\n"
        f"🔑 <b>Senha:</b> {senha_do_curso}\n\n"
        "📚 <b>Cursos guardados para depois (entram na gravação quando o de cima acabar):</b>\n"
        f"{lista}\n\n"
        "<i>(Toque na senha para revelá-la ou nos logins para copiar)</i>"
    )


def _dia_e_hora(quando):
    """O "AAAA-MM-DD HH:MM" do banco como "01/01 às 21:40"."""
    dia, hora = quando.split(" ")
    _ano, mes, data = dia.split("-")
    return f"{data}/{mes} às {hora}"


def situacao_da_chave_da_shopee():
    """A linha da chave da Shopee no painel e na tela dela: quando foi trocada, nunca a chave."""
    quando = chave_shopee.guardada_em()
    return f"trocada em {_dia_e_hora(quando)}" if quando else "a de sempre, guardada no servidor"


def situacao_da_chave_do_baixador():
    """A linha da chave da Apify no painel e na tela dela: quando foi guardada, nunca a chave."""
    quando = servico_apify.guardada_em()
    if quando:
        return f"guardada em {_dia_e_hora(quando)}"
    if servico_apify.chave_apify():
        return "guardada no servidor"
    return f"<i>não cadastrada (toque em {CHAVE_DO_BAIXADOR})</i>"


async def mostrar_painel(message: types.Message, state: FSMContext):
    await state.clear()                       # tira a senha digitada dos dados do fluxo
    await state.set_state(AcessosFluxo.menu)
    await message.answer(texto_painel(ler_acessos()), parse_mode="HTML", reply_markup=teclado_painel())


# Os botões funcionam em qualquer estado (StateFilter("*")): depois de um reinício o
# estado do FSM some, mas o teclado continua na tela do Rafael.
@router.message(F.text == "Acessos do Servidor 🔐", StateFilter("*"))
async def painel_handler(message: types.Message, state: FSMContext):
    if not _admin(message): return
    logger.info("🔐 Consultando os acessos do servidor.")
    await mostrar_painel(message, state)


@router.message(F.text == "Editar Tailscale ✏️", StateFilter("*"))
async def pedir_tailscale(message: types.Message, state: FSMContext):
    if not _admin(message): return
    atual = ler_acessos()["tailscale"].get("email")
    await state.clear()
    await message.answer(
        "🌐 Qual é a <b>conta Google</b> com que você entra no Tailscale? Envie o e-mail.\n\n"
        "<i>A senha é a do Google e não fica guardada aqui: quem visse o bot teria a sua "
        "conta Google inteira.</i>",
        parse_mode="HTML", reply_markup=teclado_pergunta(bool(atual)))
    await state.set_state(AcessosFluxo.aguardando_tailscale_email)


@router.message(F.text == "Editar Oracle ✏️", StateFilter("*"))
async def pedir_oracle_conta(message: types.Message, state: FSMContext):
    if not _admin(message): return
    atual = ler_acessos()["oracle"].get("conta")
    await state.clear()
    await message.answer(
        "☁️ <b>Oracle (1 de 3):</b> qual é o <b>nome da conta na nuvem</b> "
        "(<i>Cloud Account Name</i>)?\n\n"
        "<i>É o primeiro campo da tela de entrada da Oracle e vem no e-mail de boas-vindas dela. "
        "Nada é gravado antes da última pergunta: Cancelar ❌ não muda nada.</i>",
        parse_mode="HTML", reply_markup=teclado_pergunta(bool(atual)))
    await state.set_state(AcessosFluxo.aguardando_oracle_conta)


@router.message(F.text == EDITAR_BACKUP, StateFilter("*"))
async def pedir_backup(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.clear()
    await message.answer(
        "💾 Onde está guardada a <b>senha da cópia do backup</b>? Envie o link (ex.: o do arquivo no "
        "Google Drive) ou escreva o lugar.\n\n"
        "<i>Guardo só onde ela está, nunca a senha. O lugar aparece aqui e na legenda de cada cópia, "
        "para você achar a senha mesmo com o servidor fora do ar.</i>",
        parse_mode="HTML", reply_markup=teclado_pergunta(bool(onde_esta_a_senha())))
    await state.set_state(AcessosFluxo.aguardando_backup_onde)


@router.message(F.text == CHAVE_DO_BAIXADOR, StateFilter("*"))
async def pedir_chave_do_baixador(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.clear()
    tem_chave = bool(servico_apify.guardada_em())
    tirar = (f"🗑️ <b>{TIRAR_A_CHAVE_DO_BAIXADOR}</b>: tira a chave, e o Baixador volta a só ensinar a salvar o vídeo "
             "pelo aplicativo da Shopee.\n" if tem_chave else "")
    await message.answer(
        f"🔑 <b>Chave do Baixador:</b> {situacao_da_chave_do_baixador()}\n\n"
        "A Shopee não deixa o servidor baixar os vídeos da Shopee Vídeo. A Apify, um serviço de fora, baixa por ele na "
        "conta grátis: US$ 5 de crédito por mês, sem cartão, e cada mil vídeos custam a partir de US$ 1,20.\n\n"
        "<b>Como criar a chave (uma vez só)</b>\n"
        f"1. Abra {servico_apify.CRIAR_A_CONTA} e crie a conta grátis (pode ser com o Google). Se o site pedir um "
        "cartão, pare: não precisa.\n"
        f"2. Já dentro da conta, abra {servico_apify.CRIAR_A_CHAVE}\n"
        "3. Em <b>Personal API tokens</b>, toque em <b>Create a new token</b>.\n"
        "4. Dê um nome, como robo. No prazo (Expiration), troque os 90 dias pela opção sem vencimento (No "
        "expiration). Não marque a opção de limitar as permissões.\n"
        "5. Copie a chave logo que ela aparecer, porque o site só a mostra uma vez, e mande aqui.\n\n"
        "Eu confiro a chave, guardo, apago a sua mensagem e testo na hora com um vídeo de verdade.\n\n"
        "<b>O que cada botão faz</b>\n"
        f"{tirar}"
        "❌ <b>Cancelar ❌</b>: volta sem mudar nada.",
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=montar_teclado(([[KeyboardButton(text=TIRAR_A_CHAVE_DO_BAIXADOR)]] if tem_chave else [])
                                    + [[KeyboardButton(text="Cancelar ❌")]]))
    await state.set_state(AcessosFluxo.aguardando_chave_do_baixador)


@router.message(F.text == CHAVE_DA_SHOPEE, StateFilter("*"))
async def pedir_chave_da_shopee(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.clear()
    chave_shopee.abrir_a_troca()
    minutos = round(chave_shopee.JANELA_DA_TROCA.total_seconds() / 60)
    await message.answer(
        f"🔑 <b>Chave da Shopee:</b> {situacao_da_chave_da_shopee()}\n\n"
        "É com ela que os robôs criam os seus links de afiliado e leem as suas vendas. Trocando, a de antes para de "
        "valer na hora.\n\n"
        "<b>Como trocar (uns 2 minutos)</b>\n"
        f"1. No navegador, abra {chave_shopee.PAGINA} e entre na sua conta de afiliado, se ele pedir.\n"
        "2. A página mostra o <b>AppID</b> (só números) e a <b>Senha</b>. Embaixo da senha, toque em <b>Redefinir</b> e "
        "confirme.\n"
        "3. Copie a senha nova inteira.\n"
        "4. Volte aqui e mande a senha. Se o AppID também mudou, mande os dois na mesma mensagem.\n\n"
        "Eu apago a sua mensagem, testo a chave criando um link, e todos os robôs passam a usar na hora.\n\n"
        f"<i>Pelos próximos {minutos} minutos, os posts que precisarem de um link esperam a chave nova, para nenhum sair "
        "sem a sua comissão. Se só quis olhar, toque em Cancelar ❌: nada muda.</i>",
        parse_mode="HTML", disable_web_page_preview=True,
        reply_markup=montar_teclado([[KeyboardButton(text="Cancelar ❌")]]))
    await state.set_state(AcessosFluxo.aguardando_chave_da_shopee)


def teclado_dos_cursos(cursos):
    """Um botão por curso guardado ("1. Nome"), para escolher qual editar ou remover, e o Cancelar."""
    linhas = [[KeyboardButton(text=f"{numero}. {(curso.get('nome') or 'Curso')[:40]}")]
              for numero, curso in enumerate(cursos, 1)]
    return montar_teclado(linhas + [[KeyboardButton(text="Cancelar ❌")]])


@router.message(F.text == ADICIONAR_CURSO, StateFilter("*"))
async def pedir_curso_novo(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.clear()
    if len(ler_cursos()) >= MAXIMO_DE_CURSOS:
        await message.answer(f"⚠️ Já há {MAXIMO_DE_CURSOS} cursos guardados: remova um antes de pôr outro.")
        await mostrar_painel(message, state)
        return
    await state.update_data(acao="adicionar")
    await message.answer(
        "📚 <b>Curso novo (1 de 4):</b> qual é o <b>nome</b> do curso (ou da plataforma)?\n\n"
        "<i>Fica na lista dos cursos guardados para depois, sem mexer no curso que o robô grava agora. "
        "Nada é gravado antes da última pergunta: Cancelar ❌ não muda nada.</i>",
        parse_mode="HTML", reply_markup=teclado_pergunta(False))
    await state.set_state(AcessosFluxo.aguardando_curso_nome)


@router.message(F.text.in_([EDITAR_CURSO, REMOVER_CURSO]), StateFilter("*"))
async def escolher_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    await state.clear()
    cursos = ler_cursos()
    if not cursos:
        await message.answer(f"📚 Nenhum curso guardado ainda. Toque em {ADICIONAR_CURSO} para pôr o primeiro.")
        await mostrar_painel(message, state)
        return
    acao = "editar" if message.text == EDITAR_CURSO else "remover"
    await state.update_data(acao=acao)
    await message.answer(f"📚 Qual curso você quer {acao}? Toque nele.", reply_markup=teclado_dos_cursos(cursos))
    await state.set_state(AcessosFluxo.aguardando_curso_escolha)


# --- Respostas dentro de cada edição ---
# Ficam depois de todos os botões: no aiogram ganha o primeiro handler que casar, e um
# botão tocado no meio de uma edição tem de abrir o botão, não virar resposta.

@router.message(AcessosFluxo.aguardando_tailscale_email)
async def salvar_tailscale(message: types.Message, state: FSMContext):
    if not _admin(message): return
    if message.text != MANTER:
        if not parece_email(message.text):
            await message.answer("⚠️ Envie o e-mail da conta Google (ex.: <code>nome@gmail.com</code>).",
                                 parse_mode="HTML")
            return
        salvar_servico("tailscale", {"email": message.text.strip()})
        logger.info("✅ Acessos: conta do Tailscale atualizada.")
        await message.answer("✅ Conta do Tailscale guardada.")
    await mostrar_painel(message, state)


@router.message(AcessosFluxo.aguardando_oracle_conta)
async def receber_oracle_conta(message: types.Message, state: FSMContext):
    if not _admin(message): return
    texto = (message.text or "").strip()
    if not texto:
        await message.answer("⚠️ Envie o nome da conta na nuvem em texto.")
        return
    if texto != MANTER:
        await state.update_data(conta=texto)
    atual = ler_acessos()["oracle"].get("email")
    await message.answer("☁️ <b>Oracle (2 de 3):</b> qual é o <b>e-mail</b> (login) da conta?",
                         parse_mode="HTML", reply_markup=teclado_pergunta(bool(atual)))
    await state.set_state(AcessosFluxo.aguardando_oracle_email)


@router.message(AcessosFluxo.aguardando_oracle_email)
async def receber_oracle_email(message: types.Message, state: FSMContext):
    if not _admin(message): return
    if message.text != MANTER:
        if not parece_email(message.text):
            await message.answer("⚠️ Envie o e-mail de login da Oracle (ex.: <code>nome@gmail.com</code>).",
                                 parse_mode="HTML")
            return
        await state.update_data(email=message.text.strip())
    atual = ler_acessos()["oracle"].get("senha")
    await message.answer(
        "☁️ <b>Oracle (3 de 3):</b> qual é a <b>senha</b>?\n\n"
        "<i>Assim que eu guardar, apago a sua mensagem com a senha desta conversa. "
        "Ela aparece só aqui, escondida, no Acessos do Servidor 🔐.</i>",
        parse_mode="HTML", reply_markup=teclado_pergunta(bool(atual)))
    await state.set_state(AcessosFluxo.aguardando_oracle_senha)


@router.message(AcessosFluxo.aguardando_oracle_senha)
async def salvar_oracle(message: types.Message, state: FSMContext):
    if not _admin(message): return
    texto = message.text or ""
    if not texto.strip():
        await message.answer("⚠️ Envie a senha em texto.")
        return
    campos = {chave: valor for chave, valor in (await state.get_data()).items() if chave in ("conta", "email")}
    if texto != MANTER:
        campos["senha"] = texto
        try:
            await message.delete()
            apagada = "Apaguei a sua mensagem com a senha."
        except Exception as e:
            logger.warning(f"⚠️ Acessos: não consegui apagar a mensagem da senha ({type(e).__name__}).")
            apagada = "⚠️ Não consegui apagar a sua mensagem com a senha: apague-a você, por favor."
    else:
        apagada = ""
    if campos:
        salvar_servico("oracle", campos)
    logger.info("✅ Acessos: dados da Oracle atualizados.")
    await message.answer(f"✅ Acesso da Oracle guardado. {apagada}".strip())
    await mostrar_painel(message, state)


@router.message(AcessosFluxo.aguardando_backup_onde)
async def salvar_backup(message: types.Message, state: FSMContext):
    if not _admin(message): return
    texto = (message.text or "").strip()
    if texto != MANTER:
        if PARECE_A_SENHA.search(texto):
            # A senha no banco, junto da cópia, abriria a cópia para quem visse o bot.
            try:
                await message.delete()
                apagada = "Apaguei a sua mensagem."
            except Exception as e:
                logger.warning(f"⚠️ Acessos: não consegui apagar a mensagem com a senha ({type(e).__name__}).")
                apagada = "Apague a sua mensagem, por favor."
            await message.answer(f"⚠️ Isso parece a própria senha, e ela não fica no bot. {apagada} "
                                 "Envie só onde ela está (o link do arquivo ou o lugar).")
            return
        if not texto or len(texto) > LIMITE_DO_ONDE:
            await message.answer(f"⚠️ Envie o link ou o lugar em texto (até {LIMITE_DO_ONDE} caracteres).")
            return
        salvar_servico("backup", {"onde": texto})
        logger.info("✅ Acessos: onde está a senha da cópia do backup atualizado.")
        await message.answer("✅ Guardei onde está a senha da cópia do backup.")
    await mostrar_painel(message, state)


# O que dizer da chave que não foi guardada, por situação (servico_apify.conferir_a_chave).
CHAVE_NAO_GUARDADA = {
    servico_apify.RECUSADA: ("⚠️ A Apify recusou essa chave. Confira se copiou a chave inteira ou crie outra, e mande "
                             "de novo."),
    servico_apify.SEM_PERMISSAO: ("⚠️ Essa chave foi criada com as permissões limitadas e não serve para baixar. Crie "
                                  "outra sem marcar essa opção, e mande de novo."),
    servico_apify.SEM_RESPOSTA: ("⚠️ A Apify não respondeu agora, e não guardei a chave. Mande de novo em alguns "
                                 "minutos."),
}


def _dolares(valor):
    return f"US$ {valor:.2f}".replace(".", ",")


def texto_do_teste(resumo):
    """O resultado do teste com o último vídeo pedido ao Baixador, para o Rafael."""
    credito = (f" Crédito do mês: {_dolares(resumo['usado'])} usados de {_dolares(resumo['limite'])}."
               if resumo.get("limite") else "")
    if resumo.get("baixou"):
        megas = str(resumo.get("mb", "")).replace(".", ",")
        return (f"✅ Funcionou: o último vídeo pedido ao Baixador veio pela Apify em {resumo.get('segundos', '?')} s "
                f"({megas} MB).{credito}\n\nO Baixador já entrega os vídeos da Shopee Vídeo, e o painel do tópico dele "
                "muda sozinho em uns 4 minutos.")
    if resumo.get("motivo") == "nenhum vídeo pedido ainda":
        return (f"✅ A chave vale.{credito} Ninguém pediu um vídeo da Shopee Vídeo ainda, então o 1º pedido é o teste.")
    motivo = html.escape(resumo.get("motivo") or "o teste não terminou")
    return (f"⚠️ A chave vale e está guardada, mas o vídeo do teste não veio ({motivo}).{credito} O Claude já foi "
            "chamado para ver a causa.")


@router.message(AcessosFluxo.aguardando_chave_do_baixador)
async def salvar_chave_do_baixador(message: types.Message, state: FSMContext):
    if not _admin(message): return
    texto = (message.text or "").strip()
    if texto == TIRAR_A_CHAVE_DO_BAIXADOR:
        servico_apify.tirar_a_chave()
        registro_processos.registrar("bot_mestre", PROCESSO_DA_CHAVE, "tirada")
        await message.answer("🗑️ Chave tirada. O Baixador volta a ensinar a salvar o vídeo pelo aplicativo da Shopee.")
        await mostrar_painel(message, state)
        return
    chave = servico_apify.chave_no_texto(texto)
    if not chave:
        await message.answer("⚠️ Isso não parece a chave da Apify: ela é um texto só, que começa com "
                             "<code>apify_api_</code>. Mande de novo ou toque em Cancelar.", parse_mode="HTML")
        return
    try:
        await message.delete()
        apagada = "Apaguei a sua mensagem com a chave."
    except Exception as e:
        logger.warning(f"⚠️ Acessos: não consegui apagar a mensagem da chave ({type(e).__name__}).")
        apagada = "⚠️ Não consegui apagar a sua mensagem com a chave: apague-a você, por favor."
    situacao = await servico_apify.conferir_a_chave(chave)
    if situacao != servico_apify.VALE:
        registro_processos.registrar("bot_mestre", PROCESSO_DA_CHAVE, "não guardada", situacao, ok=False)
        await message.answer(f"{CHAVE_NAO_GUARDADA[situacao]} {apagada}")
        return
    servico_apify.guardar_a_chave(chave)
    logger.info("✅ Acessos: chave da Apify guardada.")
    await message.answer(f"✅ Chave guardada. {apagada} Estou testando com o último vídeo pedido ao Baixador: leva até "
                         "uns 3 minutos, e o resultado chega aqui.")
    await mostrar_painel(message, state)
    resumo = await servico_apify.testar_com_um_video()
    if resumo.get("baixou"):
        servico_apify.anotar_a_volta()
    registro_processos.registrar("bot_mestre", PROCESSO_DA_CHAVE, "guardada e testada" if resumo.get("baixou")
                                 else "guardada, sem o vídeo do teste", resumo.get("motivo") or "",
                                 ok=bool(resumo.get("baixou")))
    await message.answer(texto_do_teste(resumo))
    # O Claude segue daqui: o anúncio da volta do Baixador e os convites ou, sem o vídeo, a causa (P452 3).
    await asyncio.to_thread(edicao_claude.chamar_o_claude, mudancas_rafael.ACAO_DA_RESPOSTA)


# O que dizer da chave da Shopee que não foi guardada, por situação (chave_shopee.conferir).
SHOPEE_NAO_GUARDADA = {
    chave_shopee.RECUSADA: ("⚠️ A Shopee recusou essa chave. Confira se copiou a senha inteira, sem espaço no meio, e "
                            "mande de novo."),
    chave_shopee.SEM_RESPOSTA: ("⚠️ A Shopee não respondeu agora, e não guardei a chave. Mande de novo daqui a 1 "
                                "minuto."),
}


# A chave colada depois de o painel voltar sozinho ao Painel Inicial (15 min parado) é a mesma resposta.
@router.message(StateFilter(None, AcessosFluxo.menu), F.chat.type == "private", F.text.func(chave_shopee.chegou_fora_da_tela))
@router.message(AcessosFluxo.aguardando_chave_da_shopee)
async def salvar_chave_da_shopee(message: types.Message, state: FSMContext):
    if not _admin(message): return
    app_id, senha = chave_shopee.no_texto(message.text)
    if not senha:
        await message.answer("⚠️ Isso não parece a senha da API: ela é um texto só, comprido, com letras e números. Copie "
                             "a senha inteira no site e mande aqui, ou toque em Cancelar.")
        return
    try:
        await message.delete()
        apagada = "Apaguei a sua mensagem com a senha."
    except Exception as e:
        logger.warning(f"⚠️ Acessos: não consegui apagar a mensagem da chave da Shopee ({type(e).__name__}).")
        apagada = "⚠️ Não consegui apagar a sua mensagem com a senha: apague-a você, por favor."

    async def nao_guardei(situacao, aviso):
        registro_processos.registrar("bot_mestre", PROCESSO_DA_SHOPEE, "não guardada", situacao, ok=False)
        await message.answer(f"{aviso} {apagada}")

    de_agora, senha_de_agora = api_shopee.credenciais()
    app_id = app_id or de_agora
    if (app_id, senha) == (de_agora, senha_de_agora):
        await nao_guardei("a mesma de antes", "⚠️ Essa é a senha que os robôs já usam. No site, toque em Redefinir e mande a "
                                              "nova.")
        return
    situacao = await chave_shopee.conferir(app_id, senha)
    if situacao != chave_shopee.VALE:
        await nao_guardei(situacao, SHOPEE_NAO_GUARDADA[situacao])
        return
    if app_id != de_agora and not await chave_shopee.da_mesma_conta(app_id, senha):
        await nao_guardei("outra conta", "⚠️ Essa chave funciona, mas não achei nela os seus pedidos: parece ser de outra conta "
                                         "de afiliado, e a comissão iria para ela. Não guardei. Confira se entrou na sua conta.")
        return
    chave_shopee.guardar(app_id, senha)
    registro_processos.registrar("bot_mestre", PROCESSO_DA_SHOPEE, "guardada e testada", ok=True)
    logger.info("✅ Acessos: chave da Shopee trocada.")
    await message.answer(f"✅ <b>Chave nova no ar.</b> Criei um link de teste com ela, e todos os robôs já a usam. {apagada}\n\n"
                         "A de antes não vale mais, nem para quem tiver uma cópia dela.", parse_mode="HTML")
    await mostrar_painel(message, state)


def _curso_escolhido(dados):
    """O curso guardado que está sendo editado (pelo índice no fluxo), ou {} no curso novo."""
    cursos, indice = ler_cursos(), dados.get("indice")
    return dict(cursos[indice]) if isinstance(indice, int) and 0 <= indice < len(cursos) else {}


async def _perguntar_campo(message, state, campo, editando):
    perguntas = {
        "link": "📚 <b>Curso (2 de 4):</b> qual é o <b>link do site</b> do curso (a página onde você entra nele)?",
        "login": "📚 <b>Curso (3 de 4):</b> qual é o <b>login</b> (o e-mail ou o usuário com que você entra)?",
        "senha": ("📚 <b>Curso (4 de 4):</b> qual é a <b>senha</b>?\n\n<i>Assim que eu guardar, apago a sua "
                  "mensagem com a senha desta conversa. Ela aparece só aqui, escondida, no Acessos do Servidor 🔐.</i>"),
    }
    await message.answer(perguntas[campo], parse_mode="HTML", reply_markup=teclado_pergunta(editando))
    await state.set_state(getattr(AcessosFluxo, f"aguardando_curso_{campo}"))


@router.message(AcessosFluxo.aguardando_curso_escolha)
async def receber_escolha_do_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    cursos, dados = ler_cursos(), await state.get_data()
    achado = re.match(r"\s*(\d+)", message.text or "")
    numero = int(achado.group(1)) if achado else 0
    if not 1 <= numero <= len(cursos):
        await message.answer("⚠️ Toque num dos cursos da lista.", reply_markup=teclado_dos_cursos(cursos))
        return
    await state.update_data(indice=numero - 1)
    curso = cursos[numero - 1]
    if dados.get("acao") == "remover":
        await message.answer(
            f"🗑️ Remover o curso <b>{numero}. {html.escape(curso.get('nome') or 'Curso')}</b>? O acesso dele sai "
            "do servidor.", parse_mode="HTML",
            reply_markup=montar_teclado([[KeyboardButton(text=CONFIRMAR_REMOCAO)], [KeyboardButton(text="Cancelar ❌")]]))
        await state.set_state(AcessosFluxo.aguardando_curso_remocao)
        return
    await message.answer("📚 <b>Curso (1 de 4):</b> qual é o <b>nome</b> do curso (ou da plataforma)?",
                         parse_mode="HTML", reply_markup=teclado_pergunta(True))
    await state.set_state(AcessosFluxo.aguardando_curso_nome)


@router.message(AcessosFluxo.aguardando_curso_remocao)
async def confirmar_remocao_do_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    indice = (await state.get_data()).get("indice")
    cursos = ler_cursos()
    if message.text == CONFIRMAR_REMOCAO and isinstance(indice, int) and 0 <= indice < len(cursos):
        cursos.pop(indice)
        salvar_cursos(cursos)
        logger.info("🗑️ Acessos: um curso guardado foi removido.")
        await message.answer("🗑️ Curso removido.")
    else:
        await message.answer("Nada foi removido.")
    await mostrar_painel(message, state)


@router.message(AcessosFluxo.aguardando_curso_nome)
async def receber_nome_do_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    dados = await state.get_data()
    editando = dados.get("acao") == "editar"
    texto = (message.text or "").strip()
    if not (editando and texto == MANTER):
        if not texto or texto == MANTER or len(texto) > LIMITE_DO_NOME_DO_CURSO or "\n" in texto:
            await message.answer(f"⚠️ Envie o nome do curso numa linha só (até {LIMITE_DO_NOME_DO_CURSO} caracteres).")
            return
        await state.update_data(nome=texto)
    await _perguntar_campo(message, state, "link", editando)


@router.message(AcessosFluxo.aguardando_curso_link)
async def receber_link_do_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    editando = (await state.get_data()).get("acao") == "editar"
    if not (editando and message.text == MANTER):
        link = link_do_site(message.text) if message.text != MANTER else ""
        if not link:
            await message.answer("⚠️ Envie o link do site do curso (ex.: <code>https://plataforma.com.br</code>).",
                                 parse_mode="HTML")
            return
        await state.update_data(link=link)
    await _perguntar_campo(message, state, "login", editando)


@router.message(AcessosFluxo.aguardando_curso_login)
async def receber_login_do_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    editando = (await state.get_data()).get("acao") == "editar"
    texto = (message.text or "").strip()
    if not (editando and texto == MANTER):
        if not texto or texto == MANTER or len(texto) > LIMITE_DO_LOGIN or "\n" in texto:
            await message.answer(f"⚠️ Envie o login numa linha só (até {LIMITE_DO_LOGIN} caracteres).")
            return
        await state.update_data(login=texto)
    await _perguntar_campo(message, state, "senha", editando)


@router.message(AcessosFluxo.aguardando_curso_senha)
async def salvar_curso(message: types.Message, state: FSMContext):
    if not _admin(message): return
    dados = await state.get_data()
    editando = dados.get("acao") == "editar"
    texto = message.text or ""
    if not texto.strip() or (texto == MANTER and not editando):
        await message.answer("⚠️ Envie a senha em texto.")
        return
    curso = _curso_escolhido(dados) if editando else {}
    curso.update({campo: dados[campo] for campo in ("nome", "link", "login") if dados.get(campo)})
    apagada = ""
    if texto != MANTER:
        curso["senha"] = texto
        try:
            await message.delete()
            apagada = "Apaguei a sua mensagem com a senha."
        except Exception as e:
            logger.warning(f"⚠️ Acessos: não consegui apagar a mensagem da senha ({type(e).__name__}).")
            apagada = "⚠️ Não consegui apagar a sua mensagem com a senha: apague-a você, por favor."
    cursos = ler_cursos()
    indice = dados.get("indice")
    if editando and isinstance(indice, int) and 0 <= indice < len(cursos):
        cursos[indice] = curso
    else:
        cursos.append(curso)
    salvar_cursos(cursos)
    logger.info("✅ Acessos: um curso guardado foi atualizado.")
    await message.answer(f"✅ Curso guardado. {apagada}".strip())
    await mostrar_painel(message, state)


# --- Linha de comando (avisar.yml, acao=acesso; o cifrar roda no ambiente do Claude) ---

class Recusado(Exception):
    """O que veio cifrado não é um acesso que o painel guarda (a mensagem é fixa, sem o dado)."""


def cifrar(dados, valor_chave):
    from cryptography.fernet import Fernet
    return Fernet(valor_chave).encrypt(json.dumps(dados, ensure_ascii=False).encode()).decode()


def _curso_para_guardar(curso):
    """O curso que veio cifrado, limpo e conferido ({nome, link, login, senha}); Recusado quando algo não vale."""
    if not isinstance(curso, dict) or set(curso) - set(CAMPOS_DO_CURSO):
        raise Recusado("campo desconhecido no curso")
    limpo = {campo: curso.get(campo).strip() if isinstance(curso.get(campo), str) else "" for campo in CAMPOS_DO_CURSO}
    if not all(limpo.values()):
        raise Recusado("curso sem todos os campos")
    if len(limpo["nome"]) > LIMITE_DO_NOME_DO_CURSO or "\n" in limpo["nome"]:
        raise Recusado("o nome do curso não vale")
    if len(limpo["login"]) > LIMITE_DO_LOGIN or "\n" in limpo["login"]:
        raise Recusado("o login do curso não vale")
    limpo["link"] = link_do_site(limpo["link"])
    if not limpo["link"]:
        raise Recusado("o link do curso não vale")
    return limpo


def guardar_cifrado(texto_cifrado, valor_chave):
    """
    No servidor: abre o que o Claude mandou cifrado com a chave do servidor (ex.:
    {"backup": {"onde": "..."}}, só os CAMPOS dos botões Editar, ou {"cursos": [{nome, link,
    login, senha}]}, os cursos guardados para depois) e guarda como o botão guardaria. Confere
    tudo antes de gravar e devolve só os nomes dos serviços.
    """
    from cryptography.fernet import Fernet
    dados = json.loads(Fernet(valor_chave).decrypt(texto_cifrado.strip().encode()).decode())
    if not isinstance(dados, dict) or not dados:
        raise Recusado("nada para guardar")
    cursos_novos = []
    for servico, campos in dados.items():
        if servico == "cursos":
            if not isinstance(campos, list) or not campos:
                raise Recusado("nenhum curso")
            cursos_novos = [_curso_para_guardar(curso) for curso in campos]
            continue
        if servico not in CAMPOS or not isinstance(campos, dict) or not campos:
            raise Recusado("serviço desconhecido")
        for campo, valor in campos.items():
            if campo not in CAMPOS[servico] or not isinstance(valor, str) or not valor.strip():
                raise Recusado("campo desconhecido ou vazio")
        if servico == "backup" and (len(campos["onde"].strip()) > LIMITE_DO_ONDE
                                    or PARECE_A_SENHA.search(campos["onde"])):
            raise Recusado("o lugar da senha do backup não vale")
        if servico == "curso" and "link" in campos and not re.fullmatch(r"https://\S+", campos["link"].strip()):
            raise Recusado("o link do curso não vale")
        if servico == "curso" and "email" in campos and not parece_email(campos["email"]):
            raise Recusado("o login do curso não vale")
    lista = ler_cursos()
    if cursos_novos and len(lista) + len([c for c in cursos_novos
                                          if not any(g["link"] == c["link"] for g in lista)]) > MAXIMO_DE_CURSOS:
        raise Recusado("cursos demais")
    for servico, campos in dados.items():
        if servico != "cursos":
            salvar_servico(servico, {campo: valor.strip() for campo, valor in campos.items()})
    if cursos_novos:
        for curso in cursos_novos:
            # O mesmo site já guardado é atualizado, sem entrar duas vezes na lista.
            mesmo = next((i for i, guardado in enumerate(lista) if guardado["link"] == curso["link"]), None)
            if mesmo is None:
                lista.append(curso)
            else:
                lista[mesmo] = curso
        salvar_cursos(lista)
    return list(dados)


def texto_da_confirmacao(servicos):
    """O aviso no privado do Rafael: o que foi guardado e onde ver, sem o dado."""
    return (f"🔐 Guardei {' e '.join(NOMES[s] for s in servicos)} no "
            "<b>Opções do Servidor ⚙️ → Acessos do Servidor 🔐</b>.")


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] not in ("cifrar", "guardar"):
        print("uso: painel_acessos.py cifrar ARQUIVO.json | guardar TEXTO_CIFRADO")
        return 2
    acao, valor = argumentos
    import registro_privado
    try:
        if acao == "cifrar":
            chave = os.getenv(registro_privado.VARIAVEL_CHAVE, "").strip()
            if not chave:
                print(f"❌ {registro_privado.VARIAVEL_CHAVE} ausente no ambiente")
                return 1
            with open(valor, encoding="utf-8") as arquivo:
                print(cifrar(json.load(arquivo), chave))
            return 0
        servicos = guardar_cifrado(valor, registro_privado.chave())
        import avisar_rafael
        avisado = avisar_rafael.mandar_texto(texto_da_confirmacao(servicos), html=True)
        print(f"✅ Guardado no Acessos do Servidor: {', '.join(servicos)}"
              + ("" if avisado else " (o aviso no privado não saiu)"))
        return 0
    except Recusado as e:
        print(f"❌ Recusado: {e}")
        return 1
    except Exception as e:
        # Só o tipo: a mensagem de erro pode trazer o dado.
        print(f"❌ Falhou: {type(e).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

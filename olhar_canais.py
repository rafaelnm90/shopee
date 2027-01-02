"""
O olho do Claude nos canais e grupos do Rafael (pedido dele de 21/12/2026: "Eu gostaria q fosse regra vc visualizar
tudo q está acontecendo no robô, ver os processos e resultados para verificar erros e possíveis melhoras").

O checkup diz quantos posts saíram; aqui o Claude vê os posts como quem está no canal: o texto de cada mensagem das últimas
horas, os botões, as visualizações, a capa dos vídeos, os quadros dos mais novos e as mensagens fixadas, que o bot muda no
lugar. Vale para todo canal e grupo em que o Rafael é dono ou administrador (a lista do registro_admins, que acha sozinha os que
ele criar depois) e para a conversa dele com o bot, onde chegam os vídeos e os avisos, sem as mensagens com dado de acesso. O
radar faz o mesmo, só com o texto, nos grupos dos outros em que a conta dele já está (pedido das 18:16: as conversas, as dúvidas
e as mudanças de regra da Shopee), com o que a IA separou; lá, nada é postado nem respondido. As vistas dizem quantas pessoas
veem cada tipo de post dos canais dele, por hora e por dia, na última semana (toda segunda), com as estatísticas que o Telegram dá ao
dono do canal (estatisticas_dos_canais: a notificação ligada, quem entrou e de onde veio). Os grupos dizem em quais grupos dos
outros as pessoas podem divulgar (convites_nos_grupos.py, P452 3). A busca diz em que lugar os canais dele aparecem quando
alguém procura no Telegram, e quais canais o Telegram mostra como parecidos com os dele. As fontes dizem que canais e grupos dos
outros, em que a conta já está, mandam vídeo com link da Shopee, e se os robôs já os capturam. As fontes de fora dizem o que
acontece com cada grupo da lista do Espião e que canais abertos, dos que a busca do Telegram mostra, mandam vídeo com link,
lidos sem entrar em nenhum. Os vendidos trazem os vídeos dos canais dele que são dos produtos que mais venderam pela Shopee
Vídeo, para o Claude ver o que os fez vender. Os cursos são os grupos do Telegram das aulas em que o Rafael deixou a conta entrar
(grupos_dos_cursos.py, P486 2). A aba é a pasta Vendas do Telegram dele, lida todo dia para o relatório no privado, e a
resposta a uma pergunta de lá, pela conta dele, sai por aqui também (aba_vendas.py, P488 2).

Quem lê é a conta principal, dentro do divulgacao_canal: uma sessão do Telethon não pode estar em dois processos. O
olhar_canais.yml deixa o pedido no banco (CHAVE), o laço da conta (loop_da_conta) o atende em poucos segundos, só
lendo, e o resultado fica em PASTA até o próximo. Usado por: divulgacao_canal (o laço) e olhar_canais.yml (a mão).

O repositório e os logs do Actions são públicos, e aqui há nomes e mensagens de pessoas: o pacote só sai cifrado, com
a chave do registro_privado, e no log vão só as contagens.

    python3 olhar_canais.py olhar [HORAS] | radar [HORAS] | vistas | grupos | busca | fontes | fontes-fora | vendidos
                                                             pede e espera ficar pronto (no servidor)
    python3 olhar_canais.py cursos [TEXTO_CIFRADO]           os grupos dos cursos: o pedido cifrado do Claude ou só o que há de novo
    python3 olhar_canais.py aba [HORAS]                      a aba Vendas: o que chegou desde a última leitura, ou nas últimas HORAS
    python3 olhar_canais.py responder TEXTO_CIFRADO          as respostas do Claude nos grupos da aba, pela conta do Rafael (P488 2)
    python3 olhar_canais.py cifrado                          o último pacote, cifrado (no servidor)
    python3 olhar_canais.py apagar                           apaga o último pacote (no servidor)
    python3 olhar_canais.py ler ARQUIVO PASTA                abre no scratchpad do Claude
"""
import asyncio
import io
import json
import logging
import os
import re
import shutil
import statistics
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone

from cryptography.fernet import Fernet, InvalidToken

import aba_vendas
import caderno_da_edicao
import convites_nos_grupos
import db
import estatisticas_dos_canais
import fuso
import gaveta_dos_amigos
import grupos_dos_cursos
import links_shopee
import pack_de_videos
import videos_dos_campeoes
import registro_processos
import rotinas
import utils
import videos
from registro_admins import conversas_do_rafael

logger = logging.getLogger("Olhar_Canais")

ROBO = "divulgacao"
PROCESSO = "olhar do Claude"
CHAVE = "olhar_canais"
PASTA = os.path.expanduser("~/shopee_video/olhar")
OLHAR, RADAR, VISTAS, GRUPOS, BUSCA, FONTES = "olhar", "radar", "vistas", "grupos", "busca", "fontes"
FONTES_DE_FORA, VENDIDOS, CURSOS, ABA, RESPONDER = "fontes-fora", "vendidos", "cursos", "aba", "responder"
TIPOS = (OLHAR, RADAR, VISTAS, GRUPOS, BUSCA, FONTES, FONTES_DE_FORA, VENDIDOS)
PEDIDO, PRONTO, FALHOU = "pedido", "pronto", "falhou"

PASTAS_DO_SISTEMA = ("/usr/local/bin", "/usr/bin", "/bin")
ESPERA_DO_LACO = 5                # s entre uma olhada no banco e outra
VALIDADE_DO_PEDIDO = timedelta(minutes=10)
LIMITE_DA_ESPERA = 420            # s que o workflow espera o pacote ficar pronto
# O mesmo nas fontes de fora, que leem a lista do Espião e os canais da busca, e no radar, que passa pela IA.
LIMITE_DA_ESPERA_DE_FORA = 660
HORAS_PADRAO, HORAS_DO_RADAR, HORAS_MAXIMAS = 3, 24, 48

# Os tetos de cada olhada: o pacote cabe na leitura do Claude, e a conta não pede demais ao Telegram.
MENSAGENS_POR_CONVERSA = 80
FIXADAS_POR_CONVERSA, LETRAS_DA_FIXADA = 8, 500
LETRAS_DO_TEXTO = 1200
# Na conversa do Rafael com o bot, os passos de cada postagem vão inteiros (cortados em 1200, faltava o fim deles, com o
# comentário e o Rótulo de IA: 23/12); os lembretes de hora em hora, que repetem a pergunta, só com o começo.
LETRAS_NO_PRIVADO, LETRAS_DO_LEMBRETE = 4096, 160
QUADROS_POR_CONVERSA, QUADROS_POR_VIDEO = 3, 5
# Os vídeos que o robô e o Claude fizeram (na conversa com o bot, no grupo dos amigos e nos rascunhos) vêm inteiros, com as
# medidas, para a ficha de cada um. Pedido do Rafael (25/12/2026, 4h52): DECISOES.md, Trabalho com o Claude.
INTEIROS_POR_OLHADA, TAMANHO_DOS_INTEIROS, TROCA_DE_CENA = 8, 250 * 1024 * 1024, 0.25
# Os cadernos dos vídeos que o servidor editou sozinho (caderno_da_edicao), para o Claude repetir a edição e consertar o robô.
CADERNOS_POR_OLHADA, TAMANHO_DOS_CADERNOS = 6, 30 * 1024 * 1024
# Os vídeos novos guardados para o Rafael postar: os dos campeões e os do pack.
CAMPEOES_POR_OLHADA, DO_PACK_POR_OLHADA = 6, 4
TAMANHO_DO_VIDEO = 25 * 1024 * 1024
TAMANHO_DE_TODOS = 160 * 1024 * 1024
CAPAS_POR_FOLHA, COLUNAS, LARGURA_DA_CAPA = 24, 8, 150
LARGURA_DA_FOTO = 240   # a foto de cada canal e grupo, na folha delas
LARGURA_DO_QUADRO = 210

# As vistas contam o post com pelo menos um dia no ar, que já juntou quase todas as visualizações dele, nos DIAS_DAS_VISTAS
# antes disso. As faixas da hora são as mesmas da tabela dos vídeos mandados ao Rafael (vendas.py).
DIAS_DAS_VISTAS, MENSAGENS_DAS_VISTAS = 7, 600
FAIXAS_DA_HORA = ((0, 8), (8, 11), (11, 14), (14, 17), (17, 20), (20, 24))
SAUDACAO = re.compile(r"\b(?:bom dia|boa tarde|boa noite)\b", re.IGNORECASE)

GRUPOS_DO_RADAR, MENSAGENS_DO_RADAR, LETRAS_DO_RADAR = 25, 200, 400
MINIMO_DE_LETRAS_NO_RADAR = 25
# O radar passa por um filtro de palavras (de graça) e depois pela IA, que separa o que importa em lotes; sem a
# resposta dela, o lote vai como está, até LETRAS_SEM_A_IA.
LETRAS_DO_LOTE, LOTES_DO_RADAR, LETRAS_SEM_A_IA = 24000, 6, 20000
INTERESSA = re.compile(
    r"regra|regulament|diretriz|pol[ií]tica|puni|penali|bloque|suspen|banid|algoritmo|visualiza|alcance|entreg|comiss"
    r"|cupo[mn]|campanha|atualiz|mudou|mudan[çc]a|novidade|liber|limite|reutiliza|recurso|apela|viola|irrelevante"
    r"|imposto|pagamento|saque|convers|vend(?:eu|i|endo)|algu[ée]m|\?", re.IGNORECASE)
PROMPT_DO_RADAR = """Abaixo, mensagens de grupos brasileiros de afiliados da Shopee, cada uma com o número entre colchetes.
Escolha só as que ajudam um afiliado que posta na Shopee Vídeo:
1) mudança de regra, política, comissão, cupom ou campanha da Shopee;
2) punição, bloqueio ou perda de alcance, com o motivo ou o que a pessoa fez;
3) novidade do app ou de uma ferramenta;
4) dica de alcance ou de venda com o resultado de quem usou;
5) dúvida que várias pessoas têm.
Propaganda, saudação, pedido de vídeo e link solto ficam de fora.
Responda só com um JSON: uma lista de {{"id": número, "tipo": 1 a 5, "resumo": "até 120 caracteres"}}; [] se nenhuma.

{mensagens}"""

TIPOS_DO_RADAR = {1: "Regras, comissão, cupons e campanhas", 2: "Punições e perda de alcance", 3: "Novidades",
                  4: "Dicas com resultado", 5: "Dúvidas comuns", None: "Sem a IA (o lote como veio)"}

# A mensagem da conversa com o bot que traz senha, chave ou acesso nunca entra no pacote, nem cifrada.
DADO_DE_ACESSO = re.compile(r"senha|password|api[ _-]?key|\bchave\b|\btoken\b|login|acessos do servidor|🔐|🔑",
                            re.IGNORECASE)
FORA_DO_PACOTE = "[mensagem com dado de acesso, fora do pacote]"
# A chave de ligar e desligar da tela do app, nos passos do modo assistente ("desligue Permitir a reutilização (a 1ª
# chave)"), não é dado de acesso: sem isto, os passos de cada vídeo ficavam fora do pacote (22/12/2026).
CHAVE_DE_TELA = "(a 1ª chave)"
# A chave colada sozinha, sem a palavra ao lado (a da Shopee, a do Google, a da Apify): letras e números seguidos, fora de um link.
UMA_CHAVE = re.compile(r"(?<![\w-])(?=[\w-]*[A-Za-z])(?=[\w-]*\d)[\w-]{24,}(?![\w-])")
UM_LINK = re.compile(r"\S*(?:://|www\.|\w\.[a-z]{2,}/)\S*", re.IGNORECASE)
# O e-mail mandado sozinho é a resposta a uma pergunta de login.
SO_UM_EMAIL = re.compile(r"\S+@\S+\.\S+")

# O que um post nunca deveria mostrar: sobra de programação, formatação crua e aviso de erro.
SOBRAS = (
    (re.compile(r"\bNone\b|\bundefined\b|\bnull\b|\bNaN\b"), "um valor vazio do código aparece no texto"),
    (re.compile(r"Traceback|Exception|Error:"), "um erro de programa aparece no texto"),
    (re.compile(r"\{[a-z_]+\}"), "um espaço que o robô devia preencher ficou em branco"),
    (re.compile(r"</?(?:b|i|u|code|a|pre)\b[^>]*>"), "a formatação aparece crua (HTML)"),
    (re.compile(r"\*\*\S|\S\*\*"), "a formatação aparece crua (asteriscos)"),
)
# O nome do produto com sobra: dois espaços, espaço antes da vírgula, a barra que separa outros nomes e o parêntese que
# não fecha (o nome cortado no meio).
SOBRA_NO_NOME = re.compile(r"\S {2,}\S|\s,|\s\|\s|\([^)]*$")
LINK = re.compile(r"https?://\S+|\bt\.me/\S+", re.IGNORECASE)
CONVITE = re.compile(r"\b(?:t\.me|telegram\.me|wa\.me|chat\.whatsapp\.com)/", re.IGNORECASE)


def _agora():
    return datetime.now()


def _hora(quando):
    """A data do Telegram (UTC) no horário de Brasília, em "dd/mm HH:MM"."""
    if quando is None:
        return "?"
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    return quando.astimezone(fuso.fuso_horario).strftime("%d/%m %H:%M")


# --- O pedido no banco ---

def pedir(tipo=OLHAR, horas=HORAS_PADRAO, **mais):
    """Deixa o pedido para a conta principal (mais: o que o dos cursos traz). Devolve o número dele."""
    horas = max(1, min(int(horas), HORAS_MAXIMAS))
    numero = _agora().strftime("%Y%m%d-%H%M%S")
    db.salvar_config(CHAVE, {**mais, "id": numero, "tipo": tipo, "horas": horas, "estado": PEDIDO,
                             "em": _agora().isoformat(timespec="seconds")})
    return numero


def _pedido_da_vez():
    """O pedido que espera a conta, ou None (o velho demais fica para trás: quem pediu já desistiu dele)."""
    pedido = db.ler_config(CHAVE, {}) or {}
    if pedido.get("estado") != PEDIDO:
        return None
    try:
        velho = _agora() - datetime.fromisoformat(pedido["em"]) > VALIDADE_DO_PEDIDO
    except (KeyError, ValueError):
        return None
    return None if velho else pedido


def _fechar(numero, estado, **mais):
    def mudar(atual):
        if (atual or {}).get("id") == numero:
            for usado in ("convites", "respostas"):     # o convite e o texto de uma resposta não ficam guardados depois de usados
                atual.pop(usado, None)
            atual.update({"estado": estado, "pronto_em": _agora().isoformat(timespec="seconds"), **mais})
        return atual
    db.atualizar_config(CHAVE, mudar, {})


def esperar(numero, limite=LIMITE_DA_ESPERA, pausa=3):
    """O pedido pronto ou que falhou, ou None quando a conta não o atendeu a tempo."""
    ate = time.monotonic() + limite
    while time.monotonic() < ate:
        pedido = db.ler_config(CHAVE, {}) or {}
        if pedido.get("id") == numero and pedido.get("estado") in (PRONTO, FALHOU):
            return pedido
        time.sleep(pausa)
    return None


# --- As conversas ---

def _id_do_bot():
    """O id do bot do Rafael, que é o começo da chave dele no Telegram; None sem ela."""
    comeco = (os.getenv("TELEGRAM_TOKEN") or "").split(":")[0]
    return int(comeco) if comeco.isdigit() else None


def _topico(mensagem):
    """O id do tópico do grupo de fórum em que a mensagem está, ou None."""
    resposta = getattr(mensagem, "reply_to", None)
    if not getattr(resposta, "forum_topic", False):
        return None
    return getattr(resposta, "reply_to_top_id", None) or getattr(resposta, "reply_to_msg_id", None)


def _de_quem(mensagem, id_do_rafael):
    quem = getattr(mensagem, "sender", None)
    if quem is None or getattr(quem, "title", None):
        return "canal"
    if getattr(quem, "bot", False):
        return "bot"
    if getattr(quem, "id", None) == id_do_rafael:
        return "Rafael"
    nome = " ".join(p for p in (getattr(quem, "first_name", None), getattr(quem, "last_name", None)) if p)
    return f"membro {nome or getattr(quem, 'id', '?')}"


def _da_midia(mensagem):
    """A mídia da mensagem em palavras ("" sem ela)."""
    arquivo = getattr(mensagem, "file", None)
    if getattr(mensagem, "video", None):
        largura, altura = getattr(arquivo, "width", None), getattr(arquivo, "height", None)
        return (f"vídeo de {getattr(arquivo, 'duration', None) or 0:.0f} s"
                + (f", {largura}x{altura}" if largura and altura else "")
                + f", {(getattr(arquivo, 'size', None) or 0) / 1048576:.1f} MB")
    if getattr(mensagem, "photo", None):
        return "foto"
    if getattr(mensagem, "sticker", None):
        return "figurinha"
    if getattr(mensagem, "voice", None) or getattr(mensagem, "audio", None):
        return "áudio"
    if getattr(mensagem, "document", None):
        return "arquivo"
    return ""


def _dos_botoes(mensagem):
    """O texto dos botões de baixo da mensagem, por linha."""
    linhas = getattr(getattr(mensagem, "reply_markup", None), "rows", None) or []
    return " / ".join(" | ".join(str(getattr(b, "text", "")) for b in linha.buttons) for linha in linhas)


# Como o _da_midia mostra o vídeo que saiu sem as medidas.
SEM_AS_MEDIDAS = re.compile(r"vídeo de 0 s|vídeo de \d+ s, (?:320x320|1x1),")


def resumir(mensagem, id_do_rafael=None, nomes_dos_topicos=None, no_privado=False):
    """A mensagem do Telegram no que o Claude precisa ver, em texto simples."""
    texto = (getattr(mensagem, "message", None) or "").strip()
    if no_privado and (DADO_DE_ACESSO.search(texto.replace(CHAVE_DE_TELA, "")) or SO_UM_EMAIL.fullmatch(texto)
                       or UMA_CHAVE.search(UM_LINK.sub(" ", texto))):
        texto = FORA_DO_PACOTE
    limite = LETRAS_DO_TEXTO
    if no_privado:
        limite = LETRAS_DO_LEMBRETE if texto.startswith("🔔 Lembrete") else LETRAS_NO_PRIVADO
    reacoes = getattr(getattr(mensagem, "reactions", None), "results", None) or []
    topico = _topico(mensagem)
    return {
        "id": mensagem.id, "hora": _hora(getattr(mensagem, "date", None)), "de": _de_quem(mensagem, id_do_rafael),
        "texto": texto[:limite], "cortado": len(texto) > limite, "midia": _da_midia(mensagem),
        "botoes": _dos_botoes(mensagem), "vistas": getattr(mensagem, "views", None),
        "reacoes": sum(getattr(r, "count", 0) or 0 for r in reacoes),
        "topico": (nomes_dos_topicos or {}).get(topico, f"tópico {topico}") if topico else "",
        "responde": getattr(getattr(mensagem, "reply_to", None), "reply_to_msg_id", None) if not topico else None,
    }


def produto_do_post(texto):
    """O nome do produto da oferta, como ele aparece no post; "" no que não é oferta (o aviso, os passos, a isca)."""
    if not links_shopee.PADRAO_LINK_QUALQUER.search(texto):
        return ""
    com_a_caixa = re.search(r"📦\s*(?:Item:)?\s*(.+)", texto)
    if com_a_caixa:
        return com_a_caixa.group(1).strip()
    return texto.strip().split("\n")[0].strip() if "Link do Produto" in texto else ""


def suspeitas(resumos):
    """
    [(id, porquê)] do que salta aos olhos sem precisar de IA: a sobra de programação num post do bot ou do canal, o
    vídeo que o Telegram mostra sem as medidas (quadrado, 0 segundo, sem capa), o nome do produto com sobra, o mesmo
    produto de novo no mesmo tópico (a oferta que vai a dois tópicos é de propósito) e o convite ou link de fora da
    Shopee mandado por um membro. É só por onde o Claude começa a olhar; quem julga é ele, vendo a mensagem.
    """
    achadas, vistos = [], {}
    for r in sorted(resumos, key=lambda x: x["id"]):
        texto = r["texto"]
        if r["de"] in ("bot", "canal"):
            achadas += [(r["id"], porque) for padrao, porque in SOBRAS if padrao.search(texto)]
            if SEM_AS_MEDIDAS.match(r.get("midia") or ""):
                achadas.append((r["id"], "o vídeo sem as medidas: quadrado, com 0 segundo e sem capa"))
            nome = produto_do_post(texto)
            if nome and SOBRA_NO_NOME.search(nome):
                achadas.append((r["id"], "o nome do produto com sobra ou cortado"))
            igual = (r.get("topico") or "", re.sub(r"[\W_]+", " ", nome.casefold()).strip())
            if igual[1]:
                if igual in vistos:
                    achadas.append((r["id"], f"o mesmo produto da mensagem {vistos[igual]}"))
                vistos.setdefault(igual, r["id"])
        elif r["de"].startswith("membro"):
            links = LINK.findall(texto)
            if any(CONVITE.search(link) for link in links):
                achadas.append((r["id"], "um membro divulga outro grupo ou contato"))
            elif any(not links_shopee.PADRAO_LINK_QUALQUER.search(link) for link in links):
                achadas.append((r["id"], "um membro mandou link de fora da Shopee"))
    return achadas


async def _membros(client, entidade):
    """Quantos membros o canal ou grupo tem; None na conversa com o bot e sem dar para ler."""
    try:
        from telethon.tl.functions.channels import GetFullChannelRequest
        return (await client(GetFullChannelRequest(entidade))).full_chat.participants_count
    except Exception:   # a conversa com o bot não é canal, e a contagem é só um número a mais
        return getattr(entidade, "participants_count", None)


def em_texto(nome, resumos, membros=None, folhas=(), inteiros=(), fixadas=()):
    """
    A conversa no canais.md: os vídeos inteiros (_inteiro), o que salta aos olhos primeiro, as mensagens, da mais velha para a
    mais nova, e as fixadas de antes (_fixadas).
    """
    linhas = [f"## {nome}" + (f" ({membros} membros)" if membros else "") + f": {len(resumos)} mensagem(ns)"]
    if folhas:
        linhas.append("Imagens: " + ", ".join(folhas))
    linhas += [f"Vídeo inteiro: {inteiro}" for inteiro in inteiros]
    achadas = suspeitas(resumos)
    if achadas:
        linhas.append("Olhar primeiro: " + "; ".join(f"#{ident} {porque}" for ident, porque in achadas))
    for r in sorted(resumos, key=lambda x: x["id"]):
        cabeca = [f"#{r['id']} {r['hora']}", r["de"]]
        cabeca += [r["topico"]] if r["topico"] else []
        cabeca += [r["midia"]] if r["midia"] else []
        cabeca += [f"{r['vistas']} vistas"] if r["vistas"] is not None else []
        cabeca += [f"{r['reacoes']} reações"] if r["reacoes"] else []
        cabeca += [f"responde a #{r['responde']}"] if r["responde"] else []
        linhas.append("\n" + " | ".join(cabeca))
        if r["texto"]:
            linhas.append(r["texto"] + (" [cortado]" if r["cortado"] else ""))
        if r["botoes"]:
            linhas.append(f"botões: {r['botoes']}")
    for r in fixadas:
        mudada = f" (mudada {r['mudada']})" if r["mudada"] else ""
        linhas.append("\n" + " | ".join([f"Fixada: #{r['id']} {r['hora']}{mudada}"] + ([r["topico"]] if r["topico"] else [])))
        linhas += [r["texto"][:LETRAS_DA_FIXADA]] if r["texto"] else []
        linhas += [f"botões: {r['botoes']}"] if r["botoes"] else []
    return "\n".join(linhas) + "\n"


# --- As imagens ---

def _juntar(imagens, destino, largura, colunas):
    """
    Uma folha só com as imagens ([(rótulo, bytes ou caminho)]), o rótulo embaixo de cada uma. Uma imagem que não abre
    sai da folha. Devolve quantas entraram.
    """
    from PIL import Image, ImageDraw
    prontas = []
    for rotulo, imagem in imagens:
        try:
            aberta = Image.open(io.BytesIO(imagem) if isinstance(imagem, bytes) else imagem).convert("RGB")
            prontas.append((rotulo, aberta.resize((largura, max(1, round(largura * aberta.height / aberta.width))))))
        except Exception:
            continue
    if not prontas:
        return 0
    alto = max(imagem.height for _rotulo, imagem in prontas)
    linhas = (len(prontas) + colunas - 1) // colunas
    folha = Image.new("RGB", (min(colunas, len(prontas)) * (largura + 4), linhas * (alto + 16)), (18, 18, 18))
    desenho = ImageDraw.Draw(folha)
    for k, (rotulo, imagem) in enumerate(prontas):
        linha, coluna = divmod(k, colunas)
        folha.paste(imagem, (coluna * (largura + 4), linha * (alto + 16)))
        desenho.text((coluna * (largura + 4) + 3, linha * (alto + 16) + alto + 2), rotulo, fill=(255, 255, 0))
    folha.save(destino, quality=78)
    return len(prontas)


async def _foto_do_perfil(client, entidade, apelido):
    """A foto do canal ou grupo, [(rótulo, bytes)] para a folha; [] sem ela."""
    try:
        dados = await client.download_profile_photo(entidade, file=bytes)
    except Exception:
        dados = None
    return [(apelido, dados)] if dados else []


async def _capas(client, mensagens, pasta, apelido):
    """As folhas com a capa de cada vídeo e foto da conversa (a miniatura do Telegram, sem baixar o arquivo)."""
    com_imagem = [m for m in mensagens if getattr(m, "video", None) or getattr(m, "photo", None)]
    capas = []
    for m in com_imagem[:2 * CAPAS_POR_FOLHA]:
        try:
            dados = await client.download_media(m, file=bytes, thumb=-1)
        except Exception:
            dados = None
        if dados:
            capas.append((f"#{m.id}", dados))
    folhas = []
    for inicio in range(0, len(capas), CAPAS_POR_FOLHA):
        nome = f"{apelido}_capas_{inicio // CAPAS_POR_FOLHA + 1}.jpg"
        if await asyncio.to_thread(_juntar, capas[inicio:inicio + CAPAS_POR_FOLHA], os.path.join(pasta, nome),
                                   LARGURA_DA_CAPA, COLUNAS):
            folhas.append(nome)
    return folhas


async def _quadros(client, mensagens, pasta, apelido, sobra):
    """
    Os quadros dos vídeos mais novos da conversa, do começo ao fim de cada um, numa folha por vídeo. sobra: os bytes
    que ainda cabem nesta olhada. Devolve (folhas, bytes gastos, vídeos que não deram os quadros).
    """
    folhas, gastos, sem_quadros = [], 0, 0
    for m in mensagens:
        tamanho = getattr(getattr(m, "file", None), "size", None) or 0
        if len(folhas) + sem_quadros >= QUADROS_POR_CONVERSA:
            break
        if not getattr(m, "video", None) or not tamanho or tamanho > TAMANHO_DO_VIDEO or gastos + tamanho > sobra:
            continue
        temporaria, antes = os.path.join(pasta, f"_{apelido}_{m.id}"), len(folhas)
        os.makedirs(temporaria, exist_ok=True)
        try:
            caminho = await client.download_media(m, file=os.path.join(temporaria, "video.mp4"))
            gastos += tamanho
            if caminho and await asyncio.to_thread(videos.quadros, caminho, temporaria, QUADROS_POR_VIDEO,
                                                   LARGURA_DO_QUADRO):
                imagens = [(f"#{m.id} {i}/{QUADROS_POR_VIDEO}", os.path.join(temporaria, f"quadro_{i}.jpg"))
                           for i in range(1, QUADROS_POR_VIDEO + 1)]
                nome = f"{apelido}_video_{m.id}.jpg"
                if await asyncio.to_thread(_juntar, imagens, os.path.join(pasta, nome), LARGURA_DO_QUADRO,
                                           QUADROS_POR_VIDEO):
                    folhas.append(nome)
        except Exception as erro:
            logger.warning(f"⚠️ [Olhar] Não consegui os quadros de um vídeo: {type(erro).__name__}")
        finally:
            shutil.rmtree(temporaria, ignore_errors=True)
        sem_quadros += len(folhas) == antes
    return folhas, gastos, sem_quadros


def _inteiro(caminho, pasta, nome):
    """As folhas do vídeo inteiro (videos.folhas_do_video_inteiro) e as medidas dele, numa linha do canais.md; "" sem elas."""
    folhas = videos.folhas_do_video_inteiro(caminho, os.path.join(pasta, nome))
    if not folhas:
        return ""
    volume = videos.volume_do_som(caminho)
    return (f"{', '.join(os.path.basename(folha) for folha in folhas)} ({videos.duracao(caminho):.1f} s, "
            f"{len(videos.cortes(caminho, TROCA_DE_CENA))} troca(s) de cena, "
            + ("sem som" if volume is None else f"som a {volume:.1f} LUFS") + ")")


async def _inteiros(client, mensagens, pasta, apelido):
    """
    Os vídeos mais novos da conversa, cada um visto inteiro (_inteiro), até INTEIROS_POR_OLHADA e TAMANHO_DOS_INTEIROS. Devolve
    (as linhas deles, quantos não deram as folhas).
    """
    linhas, sobra, sem_folhas = [], TAMANHO_DOS_INTEIROS, 0
    for m in mensagens:
        tamanho = getattr(getattr(m, "file", None), "size", None) or 0
        if len(linhas) + sem_folhas >= INTEIROS_POR_OLHADA:
            break
        if not getattr(m, "video", None) or not tamanho or tamanho > sobra:
            continue
        temporaria, linha = os.path.join(pasta, f"_{apelido}_{m.id}"), ""
        os.makedirs(temporaria, exist_ok=True)
        try:
            sobra -= tamanho
            caminho = await client.download_media(m, file=os.path.join(temporaria, "video.mp4"))
            linha = await asyncio.to_thread(_inteiro, caminho, pasta, f"{apelido}_inteiro_{m.id}") if caminho else ""
        except Exception as erro:
            logger.warning(f"⚠️ [Olhar] Não consegui ver um vídeo inteiro: {type(erro).__name__}")
        finally:
            shutil.rmtree(temporaria, ignore_errors=True)
        linhas += [linha] * bool(linha)
        sem_folhas += not linha
    return linhas, sem_folhas


async def _dos_rascunhos(pasta, desde):
    """As linhas (_inteiro) dos vídeos dos rascunhos do robô feitos de desde (AAAA-MM-DD HH:MM:SS) em diante, os mais novos antes."""
    try:
        with db.conexao() as conexao:
            feitos = conexao.execute("SELECT id, arquivo FROM shopee_video_rascunhos WHERE criado_em >= ? ORDER BY id DESC LIMIT ?",
                                     (desde, INTEIROS_POR_OLHADA)).fetchall()
    except db.sqlite3.OperationalError:         # o robô ainda não criou a tabela
        return []
    linhas = [await asyncio.to_thread(_inteiro, arquivo, pasta, f"rascunho_{ident}")
              for ident, arquivo in feitos if arquivo and os.path.exists(arquivo)]
    return [linha for linha in linhas if linha]


async def _da_gaveta(pasta):
    """As linhas (_inteiro) dos vídeos prontos do grupo dos amigos, com a marca de cada um: o Claude os vê antes de alguém receber."""
    linhas = []
    for envio in gaveta_dos_amigos.ler()["prontos"][:INTEIROS_POR_OLHADA]:
        marca, arquivo = gaveta_dos_amigos.marca(envio), gaveta_dos_amigos.caminho(envio)
        linha = await asyncio.to_thread(_inteiro, arquivo, pasta, f"gaveta_{marca}") if os.path.exists(arquivo) else ""
        linhas += [f"{marca}: {linha}"] * bool(linha)
    return linhas


def _dos_cadernos(pasta, desde):
    """As marcas dos cadernos da edição de desde (datetime) em diante que foram no pacote, os mais novos, até TAMANHO_DOS_CADERNOS."""
    foram, gastos = [], 0
    for marca in caderno_da_edicao.novos(desde, CADERNOS_POR_OLHADA):
        if gastos >= TAMANHO_DOS_CADERNOS:
            break
        tamanho = caderno_da_edicao.levar(marca, pasta)
        foram += [marca] * bool(tamanho)
        gastos += tamanho
    return foram


async def _dos_guardados(pasta, desde):
    """
    As folhas dos vídeos guardados para o Rafael postar que entraram de desde (AAAA-MM-DD HH:MM:SS) em diante, uma por vídeo: os
    dos campeões, com a foto do anúncio na frente para a conferência do produto, e os do pack. Só as que saíram.
    """
    def novos(guardados, quantos):
        entraram = [v for v in guardados if (v.get("data_captura") or "") >= desde]
        return sorted(entraram, key=lambda v: v["data_captura"], reverse=True)[:quantos]
    folhas = []
    for video in (novos(videos_dos_campeoes.por_usar(), CAMPEOES_POR_OLHADA)
                  + novos(pack_de_videos.guardados(), DO_PACK_POR_OLHADA)):
        temporaria = os.path.join(pasta, f"_{video['id']}")
        os.makedirs(temporaria, exist_ok=True)
        try:
            if await asyncio.to_thread(videos.quadros, video["caminho_video"], temporaria, QUADROS_POR_VIDEO, LARGURA_DO_QUADRO):
                imagens = [("o anúncio", await asyncio.to_thread(_foto_do_anuncio, video.get("imagem")))]
                imagens += [(f"{i}/{QUADROS_POR_VIDEO}", os.path.join(temporaria, f"quadro_{i}.jpg"))
                            for i in range(1, QUADROS_POR_VIDEO + 1)]
                nome = f"{video['id']}.jpg"
                if await asyncio.to_thread(_juntar, imagens, os.path.join(pasta, nome), LARGURA_DO_QUADRO, len(imagens)):
                    folhas.append(nome)
        except Exception as erro:
            logger.warning(f"⚠️ [Olhar] Não consegui a folha de um vídeo guardado: {type(erro).__name__}")
        finally:
            shutil.rmtree(temporaria, ignore_errors=True)
    return folhas


def _foto_do_anuncio(endereco):
    """A foto do anúncio (bytes), ou b"" sem ela: a folha sai só com os quadros."""
    if not endereco:
        return b""
    import postador_shopee_video as ps
    try:
        return ps.baixar_foto(endereco) or b""
    except Exception:
        return b""


# --- A leitura, na conta principal ---

async def _mensagens(client, entidade, desde, quantas):
    """As mensagens da conversa depois de desde (UTC), da mais nova para a mais velha, até quantas."""
    lista = []
    async for m in client.iter_messages(entidade, limit=quantas):
        if m.date and m.date < desde:
            break
        if getattr(m, "action", None) is None:      # sem os avisos de entrada, de saída e de mensagem fixada
            lista.append(m)
    return lista


async def _fixadas(client, entidade, ja_vistas):
    """
    As mensagens fixadas do canal ou grupo que não estão entre as das últimas horas: o "Comece por aqui" e os painéis do Buscador e
    do Baixador. O bot os muda no lugar, e a mudança nunca aparece como mensagem nova.
    """
    from telethon.tl.types import InputMessagesFilterPinned
    try:
        return [m async for m in client.iter_messages(entidade, limit=FIXADAS_POR_CONVERSA, filter=InputMessagesFilterPinned)
                if m.id not in ja_vistas]
    except Exception as erro:       # a conversa sem as fixadas não perde as mensagens dela
        logger.info(f"Olhar: as fixadas de uma conversa não vieram ({type(erro).__name__}).")
        return []


async def olhar(client, horas, pasta):
    """
    O pacote do olhar em pasta: o canais.md e as folhas. Uma conversa que não abre fica anotada e não derruba as
    outras. Devolve as contagens: conversas, mensagens, imagens, suspeitas e as que não abriram.
    """
    desde = datetime.now(timezone.utc) - timedelta(hours=horas)
    eu = await client.get_me()
    nomes = utils.ler_cache_nomes_grupos()
    conversas = [(int(chat_id), nome, False) for chat_id, nome in conversas_do_rafael()]
    bot = _id_do_bot()
    if bot:
        conversas.append((bot, "A conversa do Rafael com o bot", True))
    contas = {"conversas": 0, "mensagens": 0, "imagens": 0, "suspeitas": 0, "sem_quadros": 0, "sem_abrir": 0}
    partes, sobra, fotos, dos_amigos = [], TAMANHO_DE_TODOS, [], (db.ler_config("grupo_dos_amigos", {}) or {}).get("grupo")
    for i, (chat_id, nome, no_privado) in enumerate(conversas, 1):
        apelido = f"{i:02d}"
        try:
            entidade = await client.get_entity(chat_id)
            fotos += [] if no_privado else await _foto_do_perfil(client, entidade, apelido)
            mensagens = await _mensagens(client, entidade, desde, MENSAGENS_POR_CONVERSA)
        except Exception as erro:
            contas["sem_abrir"] += 1
            partes.append(f"## {apelido}. {nome}: não abriu ({type(erro).__name__})\n")
            continue
        topicos = {int(chave.rsplit("_", 1)[1]): valor for chave, valor in nomes.items()
                   if chave.startswith(f"{chat_id}_") and chave.rsplit("_", 1)[1].isdigit()}
        resumos = [resumir(m, getattr(eu, "id", None), topicos, no_privado) for m in mensagens]
        # A imagem da mensagem com dado de acesso também fica de fora.
        visiveis = [m for m, r in zip(mensagens, resumos) if r["texto"] != FORA_DO_PACOTE]
        folhas, inteiros = await _capas(client, visiveis, pasta, apelido), []
        if no_privado or chat_id == dos_amigos:
            inteiros, sem_quadros = await _inteiros(client, visiveis, pasta, apelido)
        else:
            dos_videos, gastos, sem_quadros = await _quadros(client, visiveis, pasta, apelido, sobra)
            sobra -= gastos
            folhas += dos_videos
        presas = [] if no_privado else await _fixadas(client, entidade, {m.id for m in mensagens})
        presas = [{**resumir(m, getattr(eu, "id", None), topicos),
                   "mudada": _hora(m.edit_date) if getattr(m, "edit_date", None) else ""} for m in presas]
        partes.append(em_texto(f"{apelido}. {nome}", resumos, await _membros(client, entidade), folhas, inteiros, presas))
        contas["conversas"] += 1
        contas["mensagens"] += len(resumos)
        contas["imagens"] += len(folhas) + len(inteiros)
        contas["suspeitas"] += len(suspeitas(resumos))
        contas["sem_quadros"] += sem_quadros
    if fotos:   # como a pessoa vê cada canal e grupo na busca e na prévia do convite
        contas["imagens"] += bool(await asyncio.to_thread(_juntar, fotos, os.path.join(pasta, "fotos_dos_canais.jpg"),
                                                          LARGURA_DA_FOTO, COLUNAS))
    comeco = (_agora() - timedelta(hours=horas)).strftime(videos_dos_campeoes.FORMATO)
    novos, rascunhos = await _dos_guardados(pasta, comeco), await _dos_rascunhos(pasta, comeco)
    na_gaveta = await _da_gaveta(pasta)
    cadernos = await asyncio.to_thread(_dos_cadernos, pasta, _agora() - timedelta(hours=horas))
    contas["imagens"] += len(novos) + len(rascunhos) + len(na_gaveta)
    dos_guardados = "Vídeos novos guardados para ele postar: " + ", ".join(novos) + "\n" if novos else ""
    dos_guardados += "".join(f"Rascunho do robô, inteiro: {linha}\n" for linha in rascunhos)
    dos_guardados += "".join(f"Pronto para o grupo dos amigos, inteiro: {linha}\n" for linha in na_gaveta)
    dos_guardados += "".join(f"Caderno da edição (repetir_edicao.py): caderno_{marca}\n" for marca in cadernos)
    with open(os.path.join(pasta, "canais.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# Os canais e grupos do Rafael, as últimas {horas} h (até {_agora():%d/%m %H:%M})\n\n"
                      + "\n".join(partes + [pack_de_videos.para_o_claude(), videos_dos_campeoes.para_o_claude(), dos_guardados]))
    return contas


def _lotes(itens):
    """As mensagens do radar em lotes de até LETRAS_DO_LOTE, no máximo LOTES_DO_RADAR."""
    lotes, atual, letras = [], [], 0
    for item in itens:
        if atual and letras + len(item["texto"]) > LETRAS_DO_LOTE:
            lotes.append(atual)
            atual, letras = [], 0
        atual.append(item)
        letras += len(item["texto"])
    return (lotes + [atual] if atual else lotes)[:LOTES_DO_RADAR]


async def separar_do_radar(itens):
    """
    O que importa entre as mensagens do radar, pela IA: ([item com "tipo" e "resumo"], quantos lotes ela não julgou).
    O lote sem resposta vai inteiro, sem o tipo, até LETRAS_SEM_A_IA.
    """
    from api_gemini import gerar_texto_gemini   # aqui dentro: abrir o pacote, no ambiente do Claude, não tem a chave da IA
    escolhidos, sem_ia, letras = [], 0, 0
    for lote in _lotes(itens):
        pedido = PROMPT_DO_RADAR.format(mensagens="\n".join(f"[{i}] {item['texto']}" for i, item in enumerate(lote)))
        achado = re.search(r"\[.*\]", await gerar_texto_gemini(pedido) or "", re.DOTALL)
        try:
            resposta = json.loads(achado.group(0)) if achado else None
        except ValueError:
            resposta = None
        if not isinstance(resposta, list):
            sem_ia += 1
            for item in lote:
                letras += len(item["texto"])
                if letras <= LETRAS_SEM_A_IA:
                    escolhidos.append(dict(item, tipo=None, resumo=""))
            continue
        for escolha in resposta:
            try:
                item, tipo = lote[int(escolha["id"])], int(escolha["tipo"])
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            escolhidos.append(dict(item, tipo=tipo, resumo=str(escolha.get("resumo") or "")[:160]))
    return escolhidos, sem_ia


async def radar(client, horas, pasta):
    """
    As conversas dos grupos dos outros em que a conta já está, só o texto e só lendo: dos grupos (não os canais) com
    mensagem nova, os mais recentes primeiro, sem os do Rafael, o que a IA separou como novidade, regra, punição,
    dica ou dúvida. Devolve as contagens.
    """
    desde = datetime.now(timezone.utc) - timedelta(hours=horas)
    dele = {chat_id for chat_id, _nome in conversas_do_rafael()}
    contas = {"conversas": 0, "mensagens": 0, "separadas": 0, "sem_ia": 0, "sem_abrir": 0}
    itens, vistos = [], set()
    async for dialogo in client.iter_dialogs():
        if contas["conversas"] >= GRUPOS_DO_RADAR or (dialogo.date and dialogo.date < desde and not dialogo.pinned):
            break
        if not dialogo.is_group or str(dialogo.id) in dele:
            continue
        try:
            mensagens = await _mensagens(client, dialogo.entity, desde, MENSAGENS_DO_RADAR)
        except Exception:
            contas["sem_abrir"] += 1
            continue
        contas["conversas"] += 1
        for m in reversed(mensagens):
            texto = " ".join((m.message or "").split())
            sem_links = LINK.sub("", texto).strip()
            contas["mensagens"] += 1
            if (len(sem_links) < MINIMO_DE_LETRAS_NO_RADAR or sem_links.casefold() in vistos
                    or not INTERESSA.search(sem_links)):
                continue
            vistos.add(sem_links.casefold())    # a mesma propaganda vai a vários grupos
            itens.append({"grupo": dialogo.name, "id": m.id, "hora": _hora(m.date), "texto": texto[:LETRAS_DO_RADAR]})
        await asyncio.sleep(0.5)                    # respiro entre grupos, para o Telegram não mandar esperar
    escolhidos, contas["sem_ia"] = await separar_do_radar(itens)
    contas["separadas"] = len(escolhidos)
    linhas = [f"# Os grupos dos outros, as últimas {horas} h (até {_agora():%d/%m %H:%M}): {contas['mensagens']} "
              f"mensagem(ns) em {contas['conversas']} grupo(s), {len(escolhidos)} separada(s)", ""]
    for tipo, nome in TIPOS_DO_RADAR.items():
        do_tipo = [item for item in escolhidos if item["tipo"] == tipo]
        if do_tipo:
            linhas += [f"## {nome}", ""]
            linhas += [f"- {item['grupo']} #{item['id']} {item['hora']}: "
                       + (f"**{item['resumo']}** " if item["resumo"] else "") + item["texto"] for item in do_tipo]
            linhas.append("")
    with open(os.path.join(pasta, "radar.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(linhas))
    return contas


def tipo_do_post(mensagem):
    """O tipo do post de um canal, pelo que ele leva: a isca, o vídeo, o convite, a saudação, a foto ou outro texto."""
    texto = getattr(mensagem, "message", None) or ""
    if rotinas.TEXTO_DA_ISCA in texto:
        return "isca de cupons"
    if getattr(mensagem, "video", None):
        return "vídeo"
    if "t.me/" in texto or "telegram.me/" in texto:
        return "convite"
    if SAUDACAO.search(texto[:120]):
        return "bom dia e boa noite"
    return "foto" if getattr(mensagem, "photo", None) else "outro texto"


def _tabela_das_vistas(titulo, grupos, membros):
    """Uma linha por grupo: quantos posts, a mediana das visualizações e a parte dos membros que ela é."""
    linhas = [f"| {titulo} | posts | visualizações (mediana) | dos membros |", "|---|---|---|---|"]
    for nome, numeros in grupos:
        if numeros:
            meio = statistics.median(numeros)
            parte = f"{100 * meio / membros:.1f}%" if membros else "?"
            linhas.append(f"| {nome} | {len(numeros)} | " + f"{meio:g} | {parte} |".replace(".", ","))
    return linhas


async def vistas(client, _horas, pasta):
    """
    Quantas pessoas veem cada post dos canais do Rafael, só lendo: os posts com 1 a DIAS_DAS_VISTAS + 1 dias no ar, por
    tipo, por faixa da hora e por dia (muitos posts num dia dividem a atenção?). O grupo não conta visualização e fica de
    fora. Devolve as contagens.
    """
    ate = datetime.now(timezone.utc) - timedelta(days=1)
    contas, partes = {"conversas": 0, "posts": 0, "sem_abrir": 0}, []
    for chat_id, nome in conversas_do_rafael():
        try:
            entidade = await client.get_entity(int(chat_id))
            mensagens = await _mensagens(client, entidade, ate - timedelta(days=DIAS_DAS_VISTAS), MENSAGENS_DAS_VISTAS)
        except Exception as erro:
            contas["sem_abrir"] += 1
            partes.append(f"## {nome}: não abriu ({type(erro).__name__})\n")
            continue
        posts = [(m.date.astimezone(fuso.fuso_horario), tipo_do_post(m), m.views) for m in mensagens
                 if getattr(m, "views", None) is not None and m.date and m.date <= ate]
        if not posts:
            continue
        membros = await _membros(client, entidade)
        try:
            do_telegram = await estatisticas_dos_canais.de_um_canal(client, entidade)
        except Exception as erro:
            logger.warning(f"⚠️ [Olhar] As estatísticas do Telegram não vieram: {type(erro).__name__}")
            do_telegram = f"As estatísticas do Telegram não vieram ({type(erro).__name__})."
        contas["conversas"] += 1
        contas["posts"] += len(posts)
        tipos, dias = sorted({p[1] for p in posts}), sorted({p[0].date() for p in posts})
        partes.append("\n".join(
            [f"## {nome}" + (f" ({membros} membros)" if membros else ""), ""]
            + _tabela_das_vistas("tipo", [(tipo, [v for _q, seu, v in posts if seu == tipo]) for tipo in tipos], membros)
            + [""] + _tabela_das_vistas("hora do post", [(f"{de}h às {fim}h", [v for q, _t, v in posts if de <= q.hour < fim])
                                                         for de, fim in FAIXAS_DA_HORA], membros)
            + [""] + _tabela_das_vistas("dia", [(f"{dia:%d/%m}", [v for q, _t, v in posts if q.date() == dia])
                                                for dia in dias], membros)
            + (["", do_telegram] if do_telegram else [])) + "\n")
    with open(os.path.join(pasta, "vistas.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# Quem vê os posts dos canais, em {DIAS_DAS_VISTAS} dias (até {ate.astimezone(fuso.fuso_horario):%d/%m %H:%M}, "
                      "só os posts com 1 dia ou mais no ar)\n\n" + "\n".join(partes))
    return contas


async def grupos(client, _horas, pasta):
    """
    Os grupos dos outros em que a conta já está e quais deixam divulgar, no grupos.md; a leitura fica também na tela
    Convites nos Grupos do Rafael (convites_nos_grupos.ler_e_guardar).
    """
    lidos, sem_abrir = await convites_nos_grupos.ler_e_guardar(client)
    deixam = sum(convites_nos_grupos.situacao(grupo) == convites_nos_grupos.DEIXA for grupo in lidos)
    with open(os.path.join(pasta, "grupos.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# Os grupos dos outros, os últimos {convites_nos_grupos.DIAS} dias (até {_agora():%d/%m %H:%M}): "
                      f"{len(lidos)} com conversa, {deixam} em que as pessoas divulgam\n\n"
                      + convites_nos_grupos.em_texto(lidos) + "\n")
    return {"conversas": len(lidos), "deixam": deixam, "sem_abrir": sem_abrir}


# O que uma pessoa digita na busca do Telegram atrás do que os canais do Rafael têm; a sem acento é como muita gente escreve.
BUSCAS = ("vídeos shopee", "videos shopee", "vídeos para afiliados", "vídeos para afiliados shopee", "vídeos prontos shopee",
          "vídeos virais shopee", "shopee vídeo", "afiliados shopee", "afiliado shopee", "achadinhos shopee", "achadinhos",
          "ofertas shopee", "cupons shopee", "baixar vídeo shopee", "baixador de vídeos",
          # As palavras dos nomes que os canais dele têm desde 23/12/2026 (P454 1): se nem elas os mostram, falta outra coisa.
          "vídeos virais para afiliados", "vídeos prontos para afiliados", "vídeos virais", "vídeos prontos", "acervo viral",
          "acervo de vídeos")
RESULTADOS_DA_BUSCA, PRIMEIROS_DA_BUSCA = 50, 10


def _linha_do_canal(canal, capturados=()):
    """Um canal da busca numa linha: o nome, o endereço, os membros, o tipo e se os robôs já capturam os vídeos dele."""
    outros = [u.username for u in getattr(canal, "usernames", None) or [] if getattr(u, "active", False)]
    endereco, membros = getattr(canal, "username", None) or (outros[0] if outros else None), getattr(canal, "participants_count", None)
    if not getattr(canal, "title", None):
        return "uma pessoa ou um bot"
    return (canal.title + (f" (@{endereco})" if endereco else "") + (f", {membros} membros" if membros else "")
            + (", canal" if getattr(canal, "broadcast", False) else ", grupo")
            + (", fonte dos robôs" if {f"-100{getattr(canal, 'id', '')}", f"@{(endereco or '').lower()}"} & set(capturados) else ""))


def _regras_do_lugar(entidade, inteiro):
    """O que o Telegram deixa ali: em quantos dias ele apaga os posts e, num grupo, se os membros podem pôr amigos."""
    apaga = getattr(inteiro, "ttl_period", None)
    regras = [f"apaga os posts com {apaga // 86400} dias" if apaga else "não apaga os posts"]
    if not getattr(entidade, "broadcast", False):
        proibido = getattr(getattr(entidade, "default_banned_rights", None), "invite_users", False)
        regras.append("os membros não podem pôr amigos" if proibido else "os membros podem pôr amigos")
    return ", ".join(regras)


async def _parecidos(client, chat_id, nome):
    """
    Os canais que o Telegram mostra como parecidos com o dele (quem tem os mesmos membros), com o que o novato lê no dele: a
    descrição, a mensagem fixada, a última, com o dia dela, e as regras do lugar.
    """
    from telethon.tl.functions.channels import GetChannelRecommendationsRequest, GetFullChannelRequest
    try:
        entidade = await client.get_entity(int(chat_id))
        inteiro = await client(GetFullChannelRequest(entidade))
        descricao = " ".join((getattr(inteiro.full_chat, "about", "") or "").split())
        no_alto = getattr(inteiro.full_chat, "pinned_msg_id", None)
        fixada = await client.get_messages(entidade, ids=no_alto) if no_alto else None
        achados = await client(GetChannelRecommendationsRequest(channel=entidade)) if getattr(entidade, "broadcast", False) else None
    except Exception as erro:
        return f"## Parecidos com {nome}: não abriu ({type(erro).__name__})\n"
    canais = list(getattr(achados, "chats", None) or [])
    texto = " ".join((getattr(fixada, "message", "") or "").split())[:300]
    dela = f"{fixada.date:%d/%m/%Y}, {texto or 'sem texto'}" if fixada else "nenhuma"
    return "\n".join([f"## {nome}: {_linha_do_canal(entidade)}", f"descrição: {descricao or 'sem descrição'}",
                      f"fixada: {dela}", f"regras: {_regras_do_lugar(entidade, inteiro.full_chat)}",
                      f"parecidos: {getattr(achados, 'count', len(canais))}"] + [f"- {_linha_do_canal(canal)}" for canal in canais]) + "\n"


async def busca(client, _horas, pasta):
    """
    Em que lugar os canais do Rafael aparecem quando alguém procura no Telegram (BUSCAS), só lendo, com os PRIMEIROS_DA_BUSCA
    de cada uma, e os canais parecidos com os dele. A conta é a dona dos canais, e o Telegram pode pô-los à parte, na lista
    dela mesma (my_results): a posição só vale na lista de todos. Devolve as contagens.
    """
    from telethon import utils as do_telethon
    from telethon.tl.functions.contacts import SearchRequest
    meus, capturados = {int(chat_id): nome for chat_id, nome in conversas_do_rafael()}, convites_nos_grupos.fontes()
    contas, partes, resumo = {"buscas": 0, "aparece": 0, "sem_abrir": 0}, [], []
    for consulta in BUSCAS:
        try:
            achado = await client(SearchRequest(q=consulta, limit=RESULTADOS_DA_BUSCA))
        except Exception as erro:
            contas["sem_abrir"] += 1
            resumo.append(f"| {consulta} | não abriu ({type(erro).__name__}) | | |")
            continue
        canais = {do_telethon.get_peer_id(canal): canal for canal in achado.chats}
        todos = [do_telethon.get_peer_id(lugar) for lugar in achado.results]
        dele = [f"{meus[ident]} em {posicao}º" for posicao, ident in enumerate(todos, 1) if ident in meus]
        a_parte = [meus[ident] for ident in map(do_telethon.get_peer_id, achado.my_results) if ident in meus]
        contas["buscas"] += 1
        contas["aparece"] += bool(dele)
        resumo.append(f"| {consulta} | {', '.join(dele) or 'nenhum'} | {', '.join(a_parte) or 'nenhum'} | {len(todos)} |")
        partes.append("\n".join([f"## {consulta}"] + [f"{posicao}. {_linha_do_canal(canais.get(ident), capturados)}"
                                                      for posicao, ident in enumerate(todos[:PRIMEIROS_DA_BUSCA], 1)]) + "\n")
        await asyncio.sleep(2)
    for chat_id, nome in meus.items():
        partes.append(await _parecidos(client, chat_id, nome))
    with open(os.path.join(pasta, "busca.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join([f"# Os canais do Rafael na busca do Telegram ({_agora():%d/%m %H:%M})", "",
                                 "| o que a pessoa digita | na lista de todos | na lista da própria conta | resultados |",
                                 "|---|---|---|---|"] + resumo) + "\n\n" + "\n".join(partes))
    return contas


# As fontes de vídeo: os DIAS_DAS_FONTES últimos dias de cada conversa, até PRAZO_DAS_FONTES s de leitura no total (o
# workflow espera LIMITE_DA_ESPERA).
DIAS_DAS_FONTES, MENSAGENS_DAS_FONTES, PRAZO_DAS_FONTES, RESPIRO_DAS_FONTES = 7, 300, 330, 0.4
PRAZO_DA_BUSCA_DAS_FONTES = 240   # s para os canais abertos da busca, depois da lista do Espião


async def _contar_os_videos(client, entidade, desde):
    """(vídeos com link da Shopee, vídeos, hora da última mensagem) da conversa desde a data, só lendo."""
    com_link, videos_dela, ultima = 0, 0, None
    async for mensagem in client.iter_messages(entidade, limit=MENSAGENS_DAS_FONTES):
        ultima = ultima or mensagem.date
        if mensagem.date and mensagem.date < desde:
            break
        if getattr(mensagem, "video", None):
            videos_dela += 1
            com_link += bool(links_shopee.extrair_link_shopee(mensagem))
    return com_link, videos_dela, ultima


async def fontes(client, _horas, pasta):
    """
    Quantos vídeos com link da Shopee cada canal e grupo dos outros em que a conta já está mandou na última semana, só
    lendo, e se os robôs já os capturam: em 22/12/2026, só 8 dos 99 grupos do Espião tinham mandado vídeo no dia. Devolve
    as contagens.
    """
    desde, fim = datetime.now(timezone.utc) - timedelta(days=DIAS_DAS_FONTES), time.monotonic() + PRAZO_DAS_FONTES
    dele, capturados = {chat_id for chat_id, _nome in conversas_do_rafael()}, convites_nos_grupos.fontes()
    contas, achadas = {"conversas": 0, "fontes_novas": 0, "sem_abrir": 0}, []
    async for dialogo in client.iter_dialogs():
        if time.monotonic() > fim or (dialogo.date and dialogo.date < desde and not dialogo.pinned):
            break
        if not (dialogo.is_group or dialogo.is_channel) or str(dialogo.id) in dele:
            continue
        try:
            com_link, videos_dela, _ultima = await _contar_os_videos(client, dialogo.entity, desde)
        except Exception:
            contas["sem_abrir"] += 1
            continue
        contas["conversas"] += 1
        if videos_dela:
            endereco = (getattr(dialogo.entity, "username", None) or "").lower()
            capturada = bool({str(dialogo.id), f"@{endereco}"} & capturados)
            contas["fontes_novas"] += bool(com_link and not capturada)
            achadas.append((com_link, videos_dela, capturada, f"{dialogo.name} ({dialogo.id}" + (f", @{endereco}" if endereco else "") + ")",
                            getattr(dialogo.entity, "participants_count", None)))
        await asyncio.sleep(RESPIRO_DAS_FONTES)
    linhas = [f"| {nome} | {membros or '?'} | {com_link} | {quantos} | {'sim' if capturada else 'não'} |"
              for com_link, quantos, capturada, nome, membros in sorted(achadas, key=lambda f: (f[0], f[1]), reverse=True)]
    with open(os.path.join(pasta, "fontes.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# Quem manda vídeo com link da Shopee, os últimos {DIAS_DAS_FONTES} dias (até {_agora():%d/%m %H:%M})\n\n"
                      "| canal ou grupo | membros | vídeos com link | vídeos | os robôs capturam |\n|---|---|---|---|---|\n"
                      + "\n".join(linhas) + "\n")
    return contas


# O que acontece com cada grupo da lista do Espião, em palavras fixas.
MANDA, SEM_LINK, PARADO = "manda vídeo com link", "sem vídeo com link na semana", "parado há mais de uma semana"
FORA_DA_CONTA, NAO_ABRE, SEM_TEMPO = "a conta não está nele", "a conta não está nele, e ele não abre", "não deu tempo de ler"


async def _situacao_da_fonte(client, alvo, dialogo, desde):
    """(situação, vídeos com link, vídeos, hora da última mensagem) de um grupo da lista do Espião."""
    if dialogo is not None and dialogo.date and dialogo.date < desde:
        return PARADO, 0, 0, dialogo.date
    try:
        entidade = dialogo.entity if dialogo is not None else await client.get_entity(int(alvo) if alvo.startswith("-") else alvo)
        com_link, quantos, ultima = await _contar_os_videos(client, entidade, desde)
    except Exception:
        return NAO_ABRE, 0, 0, None
    if dialogo is None:
        return FORA_DA_CONTA, com_link, quantos, ultima
    return (MANDA if com_link else SEM_LINK), com_link, quantos, ultima


async def fontes_de_fora(client, _horas, pasta):
    """
    De onde o Espião pode ter mais vídeos, só lendo e sem entrar em nenhum canal: o que acontece com cada grupo da lista
    dele (a conta está nele? ele posta? manda vídeo com link?), porque a conta só recebe as mensagens novas de onde ela
    está, e, dos canais abertos que a busca do Telegram mostra (BUSCAS), quais mandam vídeo com link e estão fora da
    lista. Devolve as contagens.
    """
    from telethon.tl.functions.contacts import SearchRequest
    desde, fim = datetime.now(timezone.utc) - timedelta(days=DIAS_DAS_FONTES), time.monotonic() + PRAZO_DAS_FONTES
    dialogos = {}
    async for dialogo in client.iter_dialogs():
        dialogos[str(dialogo.id)] = dialogo
        if getattr(dialogo.entity, "username", None):
            dialogos["@" + dialogo.entity.username.lower()] = dialogo
    alvos = list(dict.fromkeys(convites_nos_grupos._alvo(alvo) for alvo in
                               (db.ler_config("alvos_espiao", {}) or {}).get("alvos", []) if alvo))
    contas = {"fontes_da_lista": len(alvos), "mandam": 0, "de_fora": 0, "abertos": 0}
    lista, abertos, vistos = [], [], set(alvos) | {str(chat_id) for chat_id, _nome in conversas_do_rafael()}
    for alvo in sorted(alvos, key=lambda a: dialogos.get(a) is None):
        dialogo = dialogos.get(alvo)
        if time.monotonic() > fim:
            lista.append((0, alvo, SEM_TEMPO, 0, None))
            continue
        situacao, com_link, quantos, ultima = await _situacao_da_fonte(client, alvo, dialogo, desde)
        contas["mandam"] += situacao == MANDA
        contas["de_fora"] += situacao in (FORA_DA_CONTA, NAO_ABRE)
        if dialogo is not None:
            vistos.add(str(dialogo.id))
        lista.append((com_link, f"{getattr(dialogo, 'name', '') or ''} ({alvo})".strip(), situacao, quantos, ultima))
        if situacao != PARADO:
            await asyncio.sleep(RESPIRO_DAS_FONTES)
    fim = time.monotonic() + PRAZO_DA_BUSCA_DAS_FONTES
    for consulta in BUSCAS:
        try:
            achados = (await client(SearchRequest(q=consulta, limit=RESULTADOS_DA_BUSCA))).chats
        except Exception:
            continue
        for canal in achados:
            formas = {f"-100{canal.id}", f"@{(getattr(canal, 'username', None) or '').lower()}"}
            if time.monotonic() > fim or not getattr(canal, "username", None) or formas & vistos:
                continue
            vistos |= formas
            try:
                com_link, quantos, ultima = await _contar_os_videos(client, canal, desde)
            except Exception:
                continue
            contas["abertos"] += bool(com_link)
            if com_link:
                abertos.append((com_link, _linha_do_canal(canal), consulta, quantos, ultima))
            await asyncio.sleep(RESPIRO_DAS_FONTES)
        await asyncio.sleep(2)

    def tabela(titulo, coluna, linhas):
        return [f"# {titulo}", "", f"| canal ou grupo | {coluna} | vídeos com link | vídeos | última mensagem |", "|---|---|---|---|---|"] + [
            f"| {nome} | {meio} | {com_link} | {quantos} | {f'{ultima:%d/%m/%Y}' if ultima else '?'} |"
            for com_link, nome, meio, quantos, ultima in sorted(linhas, key=lambda l: (-l[0], l[2], l[1]))] + [""]
    with open(os.path.join(pasta, "fontes_fora.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("\n".join(
            tabela(f"A lista do Espião na última semana (até {_agora():%d/%m %H:%M})", "situação", lista)
            + tabela("Os canais abertos da busca, fora da lista, que mandam vídeo com link", "achado por", abertos)) + "\n")
    return contas


# Dos produtos que mais venderam pelos vídeos dele, quantos olhar, e quantos vídeos trazer de cada um: o mais antigo (na conta
# dele, o que vende é vídeo de meses atrás) e o mais visto.
VENDIDOS_OLHADOS, POSTS_POR_VENDIDO, VIDEOS_POR_VENDIDO = 8, 30, 2
TAMANHO_DOS_VENDIDOS = 36 * 1024 * 1024        # cifrado, o pacote cresce um terço, e o GitHub reclama acima de 50 MB


async def _posts_do_vendido(client, campeao, conversas):
    """[(nome da conversa, mensagem)] dos posts com vídeo do produto nos canais e grupos do Rafael, do mais antigo ao mais novo."""
    from telethon.tl.types import InputMessagesFilterVideo
    procuras = (videos_dos_campeoes.ler().get("buscas") or {}).get(campeao["id"]) or re.findall(
        r"[^\W\d_]{4,}", campeao["nome"])[:2]
    achados = {}
    for chat_id, nome in conversas:
        for procura in procuras:
            async for m in client.iter_messages(int(chat_id), search=procura, filter=InputMessagesFilterVideo(),
                                                limit=POSTS_POR_VENDIDO):
                achados.setdefault((chat_id, m.id), (nome, m))
    return sorted(achados.values(), key=lambda par: par[1].date)


async def vendidos(client, _horas, pasta):
    """
    Os vídeos dos canais do Rafael que são dos produtos que mais venderam pela Shopee Vídeo (videos_dos_campeoes.campeoes), no
    vendidos.md: de cada produto, a linha de todo post achado (a data, as visualizações, a duração e o texto) e o arquivo dos
    VIDEOS_POR_VENDIDO. Só lê.
    """
    conversas, partes, sobra = conversas_do_rafael(), [], TAMANHO_DOS_VENDIDOS
    contas = {"buscas": 0, "posts": 0, "videos": 0, "sem_abrir": 0}
    for i, campeao in enumerate(videos_dos_campeoes.campeoes()[:VENDIDOS_OLHADOS], 1):
        linhas = [f"## {i}. {campeao['nome']}", f"{campeao['unidades']} unidade(s) e R$ {campeao['comissao']:.2f} de comissão em "
                  f"{videos_dos_campeoes.DIAS_DAS_VENDAS} dias"]
        contas["buscas"] += 1
        try:
            posts = await _posts_do_vendido(client, campeao, conversas)
        except Exception as erro:
            contas["sem_abrir"] += 1
            partes.append("\n".join(linhas + [f"não abriu ({type(erro).__name__})"]))
            continue
        contas["posts"] += len(posts)
        escolhidos = [m for _nome, m in posts[:1]] + sorted(
            (m for _nome, m in posts[1:]), key=lambda m: -(getattr(m, "views", None) or 0))[:VIDEOS_POR_VENDIDO - 1]
        for nome, m in posts:
            arquivo, tamanho = "", getattr(getattr(m, "file", None), "size", None) or 0
            if any(m is escolhido for escolhido in escolhidos) and 0 < tamanho <= min(sobra, TAMANHO_DO_VIDEO):
                destino = f"{i:02d}_{m.id}.mp4"
                try:
                    if await client.download_media(m, file=os.path.join(pasta, destino)):
                        arquivo, sobra = f" | {destino}", sobra - tamanho
                        contas["videos"] += 1
                except Exception as erro:
                    logger.warning(f"⚠️ [Olhar] Não consegui um vídeo dos vendidos: {type(erro).__name__}")
            texto = " ".join((getattr(m, "message", None) or "").split())[:200]
            linhas.append(f"- {m.date:%d/%m/%Y %H:%M} UTC | {nome} | {getattr(m, 'views', None) or 0} visualização(ões) | "
                          f"{round(getattr(getattr(m, 'file', None), 'duration', None) or 0)} s{arquivo} | {texto}")
        partes.append("\n".join(linhas))
    with open(os.path.join(pasta, "vendidos.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write(f"# Os vídeos dos produtos que mais venderam (até {_agora():%d/%m %H:%M})\n\n" + "\n\n".join(partes) + "\n")
    return contas


async def _montar_o_pacote(client, pedido, tipo):
    """A leitura pedida na PASTA, no lugar da anterior, só quando ela acaba inteira. Devolve as contagens."""
    provisoria = PASTA + ".parcial"
    shutil.rmtree(provisoria, ignore_errors=True)
    os.makedirs(provisoria)
    ler = {RADAR: radar, VISTAS: vistas, GRUPOS: grupos, BUSCA: busca,
           FONTES: fontes, FONTES_DE_FORA: fontes_de_fora, VENDIDOS: vendidos}.get(tipo, olhar)
    try:
        if tipo == CURSOS:
            contas = await grupos_dos_cursos.ler(client, pedido, provisoria)
        elif tipo == ABA:
            contas = await aba_vendas.ler(client, pedido.get("desde_horas"), provisoria)
        else:
            contas = await ler(client, int(pedido.get("horas") or HORAS_PADRAO), provisoria)
        shutil.rmtree(PASTA, ignore_errors=True)
        os.replace(provisoria, PASTA)
    finally:
        shutil.rmtree(provisoria, ignore_errors=True)
    return contas


async def atender(client):
    """Atende o pedido que espera, se houver um. Devolve o estado dele, ou None sem pedido."""
    pedido = _pedido_da_vez()
    if not pedido:
        return None
    tipo = pedido.get("tipo") or OLHAR
    try:
        contas = await (aba_vendas.responder(client, pedido["respostas"]) if tipo == RESPONDER else _montar_o_pacote(client, pedido, tipo))
    except Exception as erro:
        _fechar(pedido["id"], FALHOU, motivo=type(erro).__name__)
        registro_processos.registrar(ROBO, PROCESSO, "falhou", f"{tipo}: {type(erro).__name__}", ok=False)
        return FALHOU
    _fechar(pedido["id"], PRONTO, contas=contas)
    registro_processos.registrar(ROBO, PROCESSO, "pronto", f"{tipo}: {contagens(contas)}", ok=True)
    return PRONTO


def alcancar_o_ffmpeg():
    """O serviço da divulgação nasce com o PATH só do venv, sem o ffmpeg dos quadros: as pastas do sistema entram no fim."""
    pastas = [pasta for pasta in os.environ.get("PATH", "").split(os.pathsep) if pasta]
    os.environ["PATH"] = os.pathsep.join(pastas + [pasta for pasta in PASTAS_DO_SISTEMA if pasta not in pastas])


async def loop_da_conta(client):
    """No divulgacao_canal: de ESPERA_DO_LACO em ESPERA_DO_LACO s, atende o pedido do Claude."""
    alcancar_o_ffmpeg()
    while True:
        try:
            await atender(client)
        except Exception as erro:
            logger.warning(f"⚠️ [Olhar] O pedido do Claude não foi atendido: {type(erro).__name__}")
        await asyncio.sleep(ESPERA_DO_LACO)


# --- O pacote ---

def contagens(contas):
    """As contagens em palavras fixas: o que pode ir ao log público."""
    nomes = {"conversas": "conversa(s)", "mensagens": "mensagem(ns)", "posts": "post(s) com visualizações",
             "imagens": "folha(s) de imagens",
             "deixam": "em que as pessoas divulgam", "buscas": "busca(s)", "aparece": "em que um canal dele aparece",
             "videos": "vídeo(s) no pacote", "arquivos": "arquivo(s) no pacote", "entrou": "em que a conta entrou",
             "capas": "capa(s) no privado do Rafael", "sem_entrar": "convite(s) que não abriram o grupo",
             "fontes_novas": "que manda(m) vídeo com link e os robôs não capturam",
             "fontes_da_lista": "grupo(s) na lista do Espião", "mandam": "que manda(m) vídeo com link",
             "de_fora": "em que a conta não está", "abertos": "canal(is) aberto(s) fora da lista com vídeo com link",
             "de_gente": "de gente conversando ou de aviso", "perguntas": "pergunta(s) sem resposta", "propaganda": "de propaganda, fora",
             "de_outro": "que outra leitura já traz", "pessoas": "com uma pessoa, sem ler",
             aba_vendas.RESPONDIDAS: "resposta(s) no grupo", aba_vendas.JA_RESPONDERAM: "que alguém já respondeu",
             aba_vendas.VELHAS: "de antes de ontem", aba_vendas.SUMIDAS: "com a pergunta apagada",
             aba_vendas.DO_DIA: "além do limite do dia", aba_vendas.FORA_DA_ABA: "fora da aba",
             aba_vendas.NAO_SERVEM: "com link, propaganda ou tamanho errado", aba_vendas.PARADAS: "na parada do Telegram",
             aba_vendas.RECUSADAS: "que o Telegram recusou",
             "suspeitas": "para olhar primeiro", "separadas": "separada(s) pela IA", "sem_ia": "lote(s) sem a IA",
             "sem_quadros": "vídeo(s) sem os quadros", "sem_abrir": "sem abrir"}
    return ", ".join(f"{contas[chave]} {nome}" for chave, nome in nomes.items() if chave in (contas or {}))


def cifrado():
    """O último pacote, num zip cifrado com a chave do servidor (a do registro_privado)."""
    import registro_privado   # aqui dentro: o divulgacao_canal não precisa dele
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as pacote:
        for nome in sorted(os.listdir(PASTA)) if os.path.isdir(PASTA) else []:
            pacote.write(os.path.join(PASTA, nome), nome)
    return Fernet(registro_privado.chave()).encrypt(memoria.getvalue()).decode("ascii")


def apagar():
    havia = os.path.isdir(PASTA)
    shutil.rmtree(PASTA, ignore_errors=True)
    return havia


def abrir(texto_cifrado, valor_chave, destino):
    """Abre o pacote do ramo numa pasta (no scratchpad do Claude, nunca no repositório). Devolve os arquivos."""
    dados = Fernet(valor_chave.strip().encode("ascii")).decrypt(texto_cifrado.strip().encode("ascii"))
    with zipfile.ZipFile(io.BytesIO(dados)) as pacote:
        pacote.extractall(destino)
        return sorted(pacote.namelist())


def _ler(caminho, destino):
    import registro_privado
    valor = os.environ.get(registro_privado.VARIAVEL_CHAVE, "")
    if not valor:
        print(f"Falta a variável {registro_privado.VARIAVEL_CHAVE} no ambiente do Claude.")
        return 1
    with open(caminho, encoding="ascii") as arquivo:
        texto_cifrado = arquivo.read()
    try:
        nomes = abrir(texto_cifrado, valor, destino)
    except (InvalidToken, ValueError):
        print("A chave do ambiente não abre este arquivo: o servidor pode ter gerado outra (o bot manda a nova).")
        return 1
    print(f"{len(nomes)} arquivo(s) em {destino}: " + ", ".join(nomes))
    return 0


def _pedir_e_esperar(tipo, horas, **mais):
    demorados = (FONTES_DE_FORA, RADAR, CURSOS, ABA)
    pedido = esperar(pedir(tipo, horas, **mais), LIMITE_DA_ESPERA_DE_FORA if tipo in demorados else LIMITE_DA_ESPERA)
    if pedido is None:
        print("A conta principal não atendeu a tempo (o divulgacao_canal está no ar?).")
        return 1
    if pedido["estado"] == FALHOU:
        print(f"A leitura falhou: {pedido.get('motivo')}")
        return 1
    print(f"Pronto: {contagens(pedido.get('contas'))}")
    return 0


def _pedir_os_cursos(texto_cifrado):
    """Os grupos dos cursos: com o pedido cifrado do Claude (convites, data, arquivos) ou, sem ele, só o que chegou de novo."""
    import registro_privado
    try:
        mais = grupos_dos_cursos.abrir_o_pedido(texto_cifrado, registro_privado.chave()) if texto_cifrado else {}
    except grupos_dos_cursos.PedidoRecusado as erro:
        print(f"❌ Recusado: {erro}")
        return 1
    return _pedir_e_esperar(CURSOS, HORAS_PADRAO, **mais)


def _responder(texto_cifrado):
    """As respostas do Claude nos grupos da aba, pela conta principal (P488 2)."""
    import registro_privado
    try:
        respostas = aba_vendas.abrir_as_respostas(texto_cifrado, registro_privado.chave())
    except aba_vendas.PedidoRecusado as erro:
        print(f"❌ Recusado: {erro}")
        return 1
    return _pedir_e_esperar(RESPONDER, HORAS_PADRAO, respostas=respostas)


def main(argumentos):
    if argumentos and argumentos[0] == CURSOS and len(argumentos) <= 2:
        return _pedir_os_cursos(argumentos[1] if len(argumentos) == 2 else "")
    if argumentos and argumentos[0] == RESPONDER and len(argumentos) == 2:
        return _responder(argumentos[1])
    if argumentos and argumentos[0] == ABA and len(argumentos) <= 2:
        # Sem as horas, cada conversa é lida desde a última vez; com elas, a mesma janela é lida de novo (o pacote que se perdeu).
        horas = int(argumentos[1]) if len(argumentos) == 2 and argumentos[1].isdigit() else 0
        return _pedir_e_esperar(ABA, HORAS_PADRAO, desde_horas=min(horas, HORAS_MAXIMAS))
    if argumentos and argumentos[0] in TIPOS and len(argumentos) <= 2:
        padrao = HORAS_DO_RADAR if argumentos[0] == RADAR else HORAS_PADRAO
        horas = argumentos[1] if len(argumentos) == 2 else ""
        return _pedir_e_esperar(argumentos[0], int(horas) if horas.isdigit() and int(horas) else padrao)
    if argumentos == ["cifrado"]:
        print(cifrado())
        return 0
    if argumentos == ["apagar"]:
        print("Pacote apagado do servidor." if apagar() else "Nenhum pacote no servidor.")
        return 0
    if len(argumentos) == 3 and argumentos[0] == "ler":
        return _ler(argumentos[1], argumentos[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

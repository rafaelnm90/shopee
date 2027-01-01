#!/usr/bin/env python3
"""
A edição dos vídeos com a skill de edição do curso, feita pelo Claude (P420 1, P421 1 e P422 1).

A skill fica só no ambiente do Claude: a licença dela proíbe distribuir, e ela nunca vem ao servidor nem ao
repositório. Toda edição com ela é do Claude, que vê cada vídeo inteiro antes de devolver (a regra de 19/12/2026,
11:02). Este módulo é o caminho do servidor até ele e de volta:

1. O robô guarda o vídeo que espera a edição numa pasta própria (guardar): o vídeo como veio (o bruto do Flow), a foto
   do anúncio e o que o Claude precisa saber dele (dados.json: o tipo, o nome do produto, a fala pedida e quando ficou
   pronto).
2. O workflow edicao_claude.yml, com exportar, leva os que esperam, cifrados com a chave do registro_privado, ao ramo
   videos-para-o-claude (um commit só, trocado a cada exportação: o ramo não acumula histórico), em pedaços de até
   45 MB (videos.zip.cifrado.00, .01...), porque o GitHub recusa o arquivo grande (o vídeo do Rafael).
3. O Claude junta os pedaços na ordem e abre o pacote no scratchpad (ler), edita cada vídeo com a skill, vê o vídeo
   inteiro, corrige, escreve a lição no licoes_edicao.md e cifra os editados (cifrar), que sobem ao ramo
   videos-editados (o texto maior que 45 MB em pedaços, editados.zip.cifrado.00, .01...).
4. O mesmo workflow, com receber, junta os pedaços, traz o pacote ao servidor (receber: só o vídeo de quem espera,
   conferido pelo ffprobe) e apaga o ramo.
5. O robô usa o editado (vez e editado) no lugar do bruto: a capa, a seta, a miniatura e a chamada do fim vão por cima,
   como hoje (edicao_video.editar_para_postar com corpo_da_skill). Depois do rascunho, larga a pasta (largar).

O que espera sem o editado por ESPERA_MAXIMA (24 h, P422 1, contadas de quando o vídeo ficou pronto) vai com a edição
de hoje do robô (vez). Nada se acumula: a faxina tira o que passou de DIAS_NO_SERVIDOR dias.

A skill em todas as edições (P434 1, TODAS_AS_EDICOES): o vídeo da fonte que o modo assistente manda no horário
(VIDEO_DA_FONTE) também espera o Claude, por menos tempo: ESPERA_SEM_COMECAR (30 min) sem o Claude abrir o pacote, ou
ESPERA_DEPOIS_DO_COMECO (2 h) depois de aberto sem o editado, os tempos dos avisos da P430 1; o que o Claude não pode
fazer (nao_deu) vai na hora. Sem ele a tempo, o vídeo vai com a edição normal, que o espera_do_claude guarda de reserva:
é ele quem espera e entrega esses vídeos, com a capa, a seta e a chamada da edição normal por cima do editado. O
pedido na hora (o Quero um vídeo 🎬 do grupo dos amigos e o Enviar 1 Agora 📤, P438 1 e P447 1) já foi com a edição do
servidor, e o editado vai depois, como a 2ª versão (o segunda_versao e o estilo_da_primeira nos dados); sem ele a tempo,
nada mais vai.

O acompanhamento de quem mandou (P430 1): cada exportação ganha um número (AAAAMMDD-HHMMSS), anotado nos dados de cada
vídeo dela e no pacote (exportacao.txt). Quando o Claude abre o pacote, o edicao_claude.yml com comecei e esse número
marca os vídeos dela que ainda esperam (comecar, comecado_em), e o bot avisa quem mandou (editor_pelo_bot). O que o
Claude não pode fazer volta no avisos.json do pacote de volta ({nome: porquê}): com o editado, o porquê vai com ele
(aviso_do_claude); sem o editado, o pedido do vídeo mandado ao bot acaba e o bot manda o porquê (nao_deu; o vídeo de IA
do robô segue com o prazo de 24 h). O texto vai só aos dados do vídeo no servidor e a quem pediu, nunca ao registro nem
ao log.

O vídeo como ele sai (pedido do Rafael, 23/12/2026, 22h11: uma legenda minha saiu por cima da outra): o dados.json do
vídeo da fonte traz em por_cima o que o robô põe em cima do corpo do Claude (a capa, a miniatura, a seta e a chamada),
para o Claude montar aqui o vídeo final e assisti-lo inteiro antes de devolver (.claude/scripts/como_ele_ve.py). E o
opcoes.json do pacote de volta ({nome: {"sem_a_chamada": true, "miniatura_em": 2.0, "som_da_capa": true}}) tira a chamada
vermelha do vídeo em que a voz já faz a chamada, para não haver duas falando ao mesmo tempo (sem_a_chamada), e deixa a miniatura
para depois da frase do começo, que assim vai de ponta a ponta no alto (miniatura_em, em segundos do corpo; 24/12/2026). Com
som_da_capa, o som do corpo começa SEGUNDOS_DA_FOTO antes da imagem dele: é o som da capa, que senão vai em silêncio (24/12/2026).
A miniatura vai em todo vídeo, e os textos dão lugar a ela (pedido do Rafael, 25/12/2026): o cifrar não fecha o pacote com letras
nos dois cantos de cima (onde_a_miniatura_nao_cabe), nem com uma opção que ele não conhece (opcoes_que_nao_servem).
E cada vídeo leva a ficha da revisão dele, respondida depois de pronto (fichas.json, PERGUNTAS_DA_FICHA; pedido do Rafael, 01/01/2027: a
abertura tem a ver com o produto ou com a frase, nova quando nenhuma das prontas tem, e todo vídeo do Claude é analisado): sem ela, o pacote
não fecha. O nome da abertura, que a ficha diz, vai com o vídeo, para a comparação das visualizações de cada uma (abertura).

A espera (LIGADA) está ligada desde o teste de ponta a ponta de 20/12/2026 (P424 1): desligada, os vídeos vão com a
edição de hoje, sem esperar.

O repositório e os logs do Actions são públicos: o pacote só abre com a chave do servidor, e o registro e os logs têm só
contagens e rótulos fixos, nunca o produto.

O teste do caminho (P424 1): teste guarda o vídeo do Flow mais novo do servidor como se esperasse a edição, e amostra,
com o editado de volta, manda ao privado do Rafael o vídeo como o robô o faria e tira o teste do caminho.

O vídeo do Rafael (o editor pelo bot, P428 1, editor_pelo_bot.py): o vídeo que ele manda ao bot entra no mesmo caminho,
com o tipo VIDEO_DO_RAFAEL e o pedido dele nos dados; o dos amigos no grupo dos amigos (P429 3) também, com o tipo
VIDEO_DO_RAFAEL (o vídeo mandado ao bot) e quem pediu nos dados (rafael ou amigo, nunca o nome). Ele sempre espera o Claude (P422 1: sem o prazo de 24 h, só a
faxina de DIAS_DO_RAFAEL dias) e volta pelo bot, que só manda até MAXIMO_DO_EDITADO_DO_RAFAEL, deitado ou em pé.

A chamada na hora (P426 1): cada vídeo guardado dispara o edicao_claude.yml com a ação chamar (chamar_o_claude), pela
chave do GitHub do .env; o workflow exporta o vídeo e deixa o aviso no PR de avisos, que acorda a conversa do Claude.
testar-chamada dispara o teste da chave (o aviso de teste no PR).

Quem usa:
- robo_shopee_video: vez, editado e largar (o vídeo de IA do dia);
- editor_pelo_bot: guardar, editado e largar (o vídeo que o Rafael manda ao bot), e comecado_em, nao_deu e
  aviso_do_claude (os avisos a quem mandou, P430 1);
- espera_do_claude: o vídeo da fonte do modo assistente, com sem_a_chamada e miniatura_em;
- edicao_claude.yml: contar, cifrado, receber - (o pacote do Claude na entrada padrão), comecei NUMERO, teste e
  amostra;
- chave_chamar_claude.yml: testar-chamada, depois de gravar a chave no .env;
- Claude: ler ARQUIVO PASTA e cifrar PASTA ARQUIVO, no scratchpad.

    python3 edicao_claude.py contar | cifrado | receber ARQUIVO|- | comecei NUMERO | faxina | teste | amostra |
        testar-chamada | ler ARQUIVO PASTA | cifrar PASTA ARQUIVO
"""
import asyncio
import io
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime, timedelta

from cryptography.fernet import Fernet, InvalidToken

import pack_de_videos
import registro_processos
import videos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

# A espera do vídeo de IA pelo editado do Claude. Ligada depois do teste de ponta a ponta de 20/12/2026, com a volta
# pelo ramo videos-editados (P424 1). Desligada, cada vídeo de IA vai com a edição de hoje, sem esperar: é o jeito de
# parar o caminho sem tirar o código, se a volta deixar de funcionar.
LIGADA = True

# Fora do repositório, na pasta de trabalho do robô.
PASTA = os.path.expanduser("~/shopee_video/para_o_claude")
PASTA_DOS_EDITADOS = os.path.expanduser("~/shopee_video/editados")
RAMO_DE_IDA = "videos-para-o-claude"
RAMO_DE_VOLTA = "videos-editados"
ARQUIVO_DE_IDA = "videos.zip.cifrado"
ARQUIVO_DE_VOLTA = "editados.zip.cifrado"
# O vídeo que espera a edição do Claude por mais que isto vai com a edição de hoje do robô (P422 1).
ESPERA_MAXIMA = timedelta(hours=24)
# Nada fica no servidor por mais que isto, nem o que ninguém largou (o robô parado, o vídeo que não virou rascunho).
DIAS_NO_SERVIDOR = 3
# O pacote de ida cabe num commit do GitHub sem aviso (os vídeos de IA têm uns 3 a 7 MB): o que não cabe vai na próxima.
MAXIMO_DO_PACOTE = 40 * 1024 * 1024
# O editado que volta: um vídeo de verdade, de até este tamanho e desta duração.
MAXIMO_DO_EDITADO = 60 * 1024 * 1024
DURACAO_MAXIMA = 180.0
# O do Rafael volta pelo bot, que só manda até 50 MB, e pode ser deitado e mais longo (P428 1). Ele sempre espera o
# Claude (P422 1): a faxina só o tira depois de DIAS_DO_RAFAEL dias.
MAXIMO_DO_EDITADO_DO_RAFAEL = 49 * 1024 * 1024
DURACAO_MAXIMA_DO_RAFAEL = 600.0
DIAS_DO_RAFAEL = 30

# Os tipos de vídeo que esperam o Claude: o vídeo de IA do dia do robô (P420 1), o teste do caminho (P424 1), o vídeo
# mandado ao bot, pelo Rafael (P428 1) ou por um amigo no grupo dos amigos (P429 3), e o vídeo da fonte do modo
# assistente e do Quero um vídeo 🎬 do grupo dos amigos (P434 1: espera_do_claude).
VIDEO_DE_IA = "video_ia"
TESTE = "teste"
VIDEO_DO_RAFAEL = "video_do_rafael"
VIDEO_DA_FONTE = "video_da_fonte"
TIPOS = (VIDEO_DE_IA, TESTE, VIDEO_DO_RAFAEL, VIDEO_DA_FONTE)
# A skill em todas as edições (P434 1): o vídeo da fonte espera o Claude só enquanto ele pode editar. Sem o Claude
# abrir o pacote em ESPERA_SEM_COMECAR, ou sem o editado ESPERA_DEPOIS_DO_COMECO depois de aberto (os tempos dos
# avisos da P430 1), ou com o porquê de não dar (nao_deu), o vídeo vai com a edição normal do robô. Decisão do Rafael:
# DECISOES.md, Trabalho com o Claude.
TODAS_AS_EDICOES = True
ESPERA_SEM_COMECAR = timedelta(minutes=30)
ESPERA_DEPOIS_DO_COMECO = timedelta(hours=2)

# O tom que quem manda um vídeo no grupo dos amigos escolhe para a edição dele (pedido do Rafael de
# 20/12/2026, 22:3x): vai no dados.json do vídeo ("tom"), e o Claude edita nele. Sem o tom (o robô, o assistente e o
# privado do Rafael), o modo de cada edição é o sorteado da P435 1. O Dinâmico (uma cena nova a cada frase, com
# passagens de cinema) entrou com a P437 1, no sorteio e nos botões.
# Decisão do Rafael: DECISOES.md, Trabalho com o Claude
TOM_NORMAL, TOM_ZOEIRA, TOM_DINAMICO, TOM_PACK, TOM_ALEATORIO = "normal", "zoeira", "dinamico", "pack", "aleatorio"
TONS = {TOM_NORMAL: "Normal 🎬", TOM_ZOEIRA: "Zoeira 😂", TOM_DINAMICO: "Dinâmico 🎥", TOM_PACK: "Pack de memes 🎭",
        TOM_ALEATORIO: "Aleatório 🎲"}
# O que cada botão faz, na mensagem da pergunta, só dos tons que aparecem nela.
EXPLICACOES_DOS_TONS = {TOM_NORMAL: "Normal 🎬: a edição de antes, sem zoeira.", TOM_ZOEIRA: "Zoeira 😂: com humor.",
                        TOM_DINAMICO: "Dinâmico 🎥: uma cena nova a cada frase, com passagens de cinema.",
                        TOM_PACK: "Pack de memes 🎭: com os memes do pack.",
                        TOM_ALEATORIO: "Aleatório 🎲: o Claude escolhe."}
# Os memes do pacote (P435 1): comprado e posto no Drive pelo Rafael em 25/12/2026 (DECISOES.md, Trabalho com o Claude). Mesmo
# assim, ele para enquanto a conta está na faixa da suspensão (6 pontos ou mais na Saúde do Vídeo), até os pontos zerarem.
PACK_COMPRADO = True

# A vez do vídeo (vez): o editado chegou, ainda espera, passou do prazo ou não está no caminho. E, no rascunho, o
# vídeo que o Rafael pediu agora no De IA ✨ antes de o editado voltar, e o corpo do Claude que não saiu na edição.
EDITADO = "editado"
ESPERANDO = "esperando"
PASSOU_DO_PRAZO = "passou do prazo"
FORA_DO_CAMINHO = ""
PEDIDO_AGORA = "o Rafael pediu agora (De IA)"
CORPO_SEM_A_EDICAO = "o corpo do Claude não saiu na edição"

# O registro de cada passo, só com rótulos fixos e contagens (o checkup conta).
REGISTRO = "shopee_video"
PROCESSO_DA_ESPERA = "edição do Claude: espera"
PROCESSO_DA_VOLTA = "edição do Claude: volta"
GUARDADO = "guardado para o Claude"
SEM_GUARDAR = "não guardado"
VEIO_EDITADO = "editado pelo Claude"
COM_A_EDICAO_DE_HOJE = "com a edição de hoje"
SEM_O_CLAUDE_NO_PRAZO = "o Claude não editou em 24 h"
SEM_O_CLAUDE_NO_PRAZO_DA_FONTE = "o Claude não editou no prazo do vídeo da fonte"
RECUSADO = "editado recusado"
SEM_QUEM_ESPERE = "ninguém espera este vídeo"
# O acompanhamento de quem mandou (P430 1): o número de cada exportação, os últimos guardados nos dados de cada vídeo,
# e o porquê do que o Claude não pode fazer, com até MAXIMO_DO_AVISO letras.
PROCESSO_DO_COMECO = "edição do Claude: começo"
COMECADOS = "começados"
NAO_DEU = "o Claude não pôde fazer o pedido"
NUMERO_DA_EXPORTACAO = re.compile(r"\d{8}-\d{6}")
EXPORTACOES_GUARDADAS = 10
MAXIMO_DO_AVISO = 500
ARQUIVO_DA_EXPORTACAO = "exportacao.txt"
ARQUIVO_DOS_AVISOS = "avisos.json"
# O que o Claude escolhe do que o robô põe por cima do corpo dele: SEM_A_CHAMADA, a caixa vermelha do fim, e MINIATURA_EM,
# o segundo do corpo em que a miniatura entra (até MINIATURA_NO_MAXIMO_EM; edicao_video.MINIATURA_EM).
ARQUIVO_DAS_OPCOES = "opcoes.json"
# A revisão de cada vídeo, que o Claude escreve depois de ver o pronto inteiro; fica com ele, e só o nome da abertura vai no pacote.
ARQUIVO_DAS_FICHAS = "fichas.json"
PERGUNTAS_DA_FICHA = {
    "abertura": "o nome dela, dois-pontos e o que ela tem a ver com este produto ou com a frase, vista sem ler nada (palmilha: ...; sem "
                "abertura, nenhuma: ...)? Se nenhuma das prontas tem, criar uma nova",
    "produto": "o que foi comparado, peça por peça, com a foto do anúncio?",
    "textos": "o que foi lido no tamanho real, e nada tapa nada (busca, cartão, ícones, seta, miniatura)?",
    "som": "começo, emendas, última palavra e o volume da abertura contra o do resto: o que foi medido ou ouvido?",
    "ficou_ruim": "o que não estava bom na primeira versão, e o que mudou?",
    "ensinou": "o que este vídeo ensina para o próximo e para o robô?",
}
COPIA = "copia"                         # no vídeo que só vai para comparar (o "antes" de uma mudança): o que ele é, no lugar das respostas
MENOR_RESPOSTA = 15                     # letras: menos que isso não é uma resposta
# O nome da abertura, no começo da resposta da ficha, vai com o vídeo (ABERTURA, nas opções dele), para a comparação das visualizações de
# cada uma (01/01/2027; assistente_shopee_video, coluna cena).
NOME_DA_ABERTURA, ABERTURA = re.compile(r"\s*([a-zà-ú_]{2,20})\s*:\s*\S", re.I), "abertura"
SEM_A_CHAMADA, MINIATURA_EM, MINIATURA_NO_MAXIMO_EM = "sem_a_chamada", "miniatura_em", 6.0
SOM_DA_CAPA = "som_da_capa"         # o som do corpo já traz, no começo, o da capa (edicao_video, som_da_abertura)
# As letras embaixo da miniatura são as impressas no produto (a capa de um livro), e não as da edição: o Claude viu, e ela vai por cima.
LETRAS_DO_PRODUTO = "letras_do_produto"
# O corpo tem um meme do pack do Rafael (26/12/2026): só para as medições separarem os vídeos com e sem meme.
# DECISOES.md, Trabalho com o Claude.
COM_MEMES = "com_memes"

# O nome da pasta de cada vídeo: só letras, números, hífen e sublinhado (o id do vídeo de IA, "ia:2026-12-19", vira
# "ia_2026-12-19"); o que volta do Claude passa pela mesma régua.
# A chamada na hora (P426 1, 20/12/2026): quando um vídeo novo fica esperando a edição, o servidor dispara o
# edicao_claude.yml com a ação chamar, pela chave do GitHub que o Rafael criou (só a permissão de disparar as tarefas
# deste repositório; no .env como VARIAVEL_DA_CHAMADA, nunca no log). O workflow leva o vídeo cifrado ao ramo de ida e
# deixa um aviso, só com a contagem, no PR de avisos, em que a conversa do Claude está inscrita: o aviso a acorda, e o
# Claude edita logo, também de noite. Sem a chave, nada é chamado, e o vídeo espera a retomada seguinte (ou as 24 h da
# P422 1).
VARIAVEL_DA_CHAMADA = "CHAMAR_CLAUDE_TOKEN"
REPOSITORIO = "rafaelnm90/shopee"
WORKFLOW_DA_CHAMADA = "edicao_claude.yml"
ACAO_DA_CHAMADA = "chamar"
ACAO_DO_TESTE_DA_CHAMADA = "testar-chamada"
ESPERA_DA_CHAMADA = 20
PROCESSO_DA_CHAMADA = "edição do Claude: chamada"
CHAMADO = "chamado"
SEM_A_CHAVE = "sem a chave"
CHAMADA_RECUSADA = "chamada recusada"

_FORA_DO_NOME = re.compile(r"[^0-9A-Za-z_-]+")
NOME_DO_VIDEO = re.compile(r"[0-9A-Za-z_-]{1,80}")
# Os vídeos do antes e do depois de uma mudança do Claude (P449 1): vêm no mesmo pacote de volta, com este começo no
# nome, e ficam até a mensagem da mudança levá-los (mudancas_rafael.PASTA_DOS_VIDEOS); os esquecidos saem sozinhos.
VIDEO_DA_MUDANCA = re.compile(r"mudanca_[0-9a-z_]{1,60}")
DIAS_DO_VIDEO_DA_MUDANCA = 3
# O recorte que o Claude faz à mão da foto de um campeão (comercial_da_foto.RECORTES) também vem no pacote de volta: duas partes, com o
# número do anúncio no nome.
PARTE_DO_RECORTE = re.compile(r"recorte_(\d{5,20})\.(png|json)")


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def nome_da_pasta(ident):
    """O nome da pasta de um vídeo pelo id dele ("" com um id que não serve)."""
    nome = _FORA_DO_NOME.sub("_", str(ident or "")).strip("_")[:80]
    return nome if NOME_DO_VIDEO.fullmatch(nome or "") else ""


def _pasta(ident):
    nome = nome_da_pasta(ident)
    return os.path.join(PASTA, nome) if nome else ""


def _editado(ident):
    nome = nome_da_pasta(ident)
    return os.path.join(PASTA_DOS_EDITADOS, f"{nome}.mp4") if nome else ""


def _ler_dados(pasta):
    try:
        with open(os.path.join(pasta, "dados.json"), encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {}


def _gravar_dados(pasta, dados):
    """Grava os dados do vídeo de uma vez (num provisório trocado pelo de antes: quem lê nunca vê o arquivo pela metade)."""
    provisorio = os.path.join(pasta, "dados.json.novo")
    with open(provisorio, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=1)
    os.replace(provisorio, os.path.join(pasta, "dados.json"))


def _momento(texto):
    """O momento guardado em texto (o isoformat, com o fuso) de volta a datetime; None sem ele."""
    try:
        momento = datetime.fromisoformat(str(texto))
    except (TypeError, ValueError):
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=fuso_horario)


def pack_pode(agora=None):
    """
    Se os memes do pacote podem entrar na edição agora (P435 1): o pacote comprado (PACK_COMPRADO) e a conta fora da
    faixa da suspensão, pelos pontos da última leitura da Saúde do Vídeo. Vai no dados.json de cada vídeo, para o
    Claude, e decide o botão Pack de memes 🎭 do grupo dos amigos.
    """
    if not PACK_COMPRADO:
        return False
    try:
        import apelacoes_shopee_video
        return apelacoes_shopee_video.pontos_de_agora(agora=agora) < apelacoes_shopee_video.PONTOS_DA_SUSPENSAO
    except Exception as e:
        logger.warning(f"⚠️ [Edição do Claude] Os pontos da Saúde não foram lidos: {type(e).__name__}")
        return False


def nome_do_tom(tom):
    """O nome do tom como o botão o mostra ("" para o tom que não existe ou nenhum)."""
    return TONS.get(str(tom or ""), "")


def tons_que_aparecem(agora=None):
    """
    Os tons dos botões do grupo dos amigos, na ordem: o Pack de memes 🎭 só aparece com os memes do pacote liberados
    (pack_pode: o pacote no Drive e lido pelo Claude, e a conta fora da faixa da suspensão); até lá, ficam o Normal, a
    Zoeira e o Aleatório (P436 3). O Aleatório sorteia só entre os que podem entrar.
    """
    pode = pack_pode(agora)
    return {tom: nome for tom, nome in TONS.items() if tom != TOM_PACK or pode}


def explicacao_dos_tons(tons):
    """A linha que explica os botões da pergunta, só dos tons que aparecem nela."""
    return " ".join(EXPLICACOES_DOS_TONS[tom] for tom in tons if tom in EXPLICACOES_DOS_TONS)


def guardar(ident, tipo, bruto, foto=None, dados=None, pronto_em=None, agora=None):
    """
    Guarda o vídeo que espera a edição do Claude: o bruto (uma ligação no disco quando dá, para não ocupar o dobro), a
    foto do anúncio (caminho ou bytes) e os dados que o Claude precisa (dados: só o que serve à edição). pronto_em:
    quando o vídeo ficou pronto, datetime ou texto ("AAAA-MM-DD HH:MM:SS", no horário de Brasília); o prazo da P422 1
    conta dele, e, sem ele, de agora. Devolve True quando guardou.
    """
    pasta = _pasta(ident)
    if not pasta or tipo not in TIPOS or not bruto or not os.path.isfile(bruto):
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, SEM_GUARDAR, "sem o vídeo ou o id", ok=False,
                                     agora=agora)
        return False
    try:
        os.makedirs(pasta, exist_ok=True)
        destino = os.path.join(pasta, "bruto.mp4")
        if os.path.exists(destino):
            os.remove(destino)
        try:
            os.link(bruto, destino)
        except OSError:
            shutil.copyfile(bruto, destino)
        if isinstance(foto, (bytes, bytearray)):
            with open(os.path.join(pasta, "foto.jpg"), "wb") as arquivo:
                arquivo.write(foto)
        elif foto and os.path.isfile(foto):
            shutil.copyfile(foto, os.path.join(pasta, "foto.jpg"))
        pronto = _momento(pronto_em) if isinstance(pronto_em, str) else pronto_em
        conteudo = dict(dados or {}, id=str(ident), tipo=tipo,
                        pronto_em=(pronto or _agora(agora)).isoformat(), guardado_em=_agora(agora).isoformat(),
                        pack_pode=pack_pode(agora), trocar_a_musica=pack_de_videos.eh_do_pack(ident))
        with open(os.path.join(pasta, "dados.json"), "w", encoding="utf-8") as arquivo:
            json.dump(conteudo, arquivo, ensure_ascii=False, indent=1)
    except OSError as e:
        logger.warning(f"⚠️ [Edição do Claude] O vídeo não foi guardado: {type(e).__name__}")
        shutil.rmtree(pasta, ignore_errors=True)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, SEM_GUARDAR, type(e).__name__, ok=False,
                                     agora=agora)
        return False
    registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, GUARDADO, tipo, ok=True, agora=agora)
    if LIGADA:
        chamar_o_claude(agora=agora)
    return True


def _chave_da_chamada():
    """A chave do GitHub da chamada: a do ambiente ou, sem ela, a do .env do projeto, lido a cada vez (a chave nova vale
    sem reiniciar o robô). "" sem ela."""
    valor = os.environ.get(VARIAVEL_DA_CHAMADA, "")
    if not valor:
        try:
            from dotenv import dotenv_values
            valor = dotenv_values(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")).get(
                VARIAVEL_DA_CHAMADA) or ""
        except Exception:
            valor = ""
    return valor.strip()


def chamar_o_claude(acao=ACAO_DA_CHAMADA, urlopen=None, agora=None):
    """
    Dispara o edicao_claude.yml com a ação (a chamada de um vídeo novo, ou o teste da chave), pela chave do GitHub do
    .env. True com o pedido aceito (204). Sem a chave, só anota no registro. O log e o registro dizem só o resultado e o
    código da resposta, nunca a chave.
    """
    import urllib.error
    import urllib.request
    chave = _chave_da_chamada()
    if not chave:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_CHAMADA, SEM_A_CHAVE, acao, agora=agora)
        return False
    pedido = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORIO}/actions/workflows/{WORKFLOW_DA_CHAMADA}/dispatches",
        data=json.dumps({"ref": "main", "inputs": {"acao": acao}}).encode(), method="POST",
        headers={"Authorization": f"Bearer {chave}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "robo-shopee-video"})
    try:
        with (urlopen or urllib.request.urlopen)(pedido, timeout=ESPERA_DA_CHAMADA) as resposta:
            codigo = getattr(resposta, "status", 0)
    except urllib.error.HTTPError as e:
        codigo = e.code
    except Exception as e:
        codigo = type(e).__name__
    ok = codigo == 204
    registro_processos.registrar(REGISTRO, PROCESSO_DA_CHAMADA, CHAMADO if ok else CHAMADA_RECUSADA,
                                 acao if ok else f"{acao}: {codigo}", ok=ok, agora=agora)
    if ok:
        logger.info(f"📣 [Edição do Claude] Chamada disparada ({acao}).")
    else:
        logger.warning(f"⚠️ [Edição do Claude] A chamada não saiu ({acao}: {codigo}).")
    return ok


def guardado(ident):
    """O vídeo está guardado esperando o Claude (ou já com o editado)?"""
    pasta = _pasta(ident)
    return bool(pasta) and os.path.isfile(os.path.join(pasta, "bruto.mp4"))


def esperando():
    """Os nomes das pastas dos vídeos guardados que ainda não têm o editado, do mais velho para o mais novo."""
    if not os.path.isdir(PASTA):
        return []
    nomes = []
    for nome in os.listdir(PASTA):
        pasta = os.path.join(PASTA, nome)
        if (NOME_DO_VIDEO.fullmatch(nome) and os.path.isfile(os.path.join(pasta, "bruto.mp4"))
                and not os.path.isfile(_editado(nome))):
            nomes.append((str(_ler_dados(pasta).get("pronto_em") or ""), nome))
    return [nome for _quando, nome in sorted(nomes)]


def editado(ident):
    """O caminho do vídeo editado pelo Claude que já voltou ("" sem ele)."""
    caminho = _editado(ident)
    return caminho if caminho and os.path.isfile(caminho) else ""


def vez(ident, agora=None):
    """
    A vez do vídeo no caminho do Claude: EDITADO (o editado voltou), ESPERANDO (dentro do prazo), PASSOU_DO_PRAZO
    (ESPERA_MAXIMA depois de pronto, sem o editado: vai com a edição de hoje, P422 1) ou FORA_DO_CAMINHO (não foi
    guardado para o Claude). O vídeo da fonte (P434 1) passa do prazo ESPERA_SEM_COMECAR depois de pronto sem o Claude
    abrir o pacote (o que tem hora marcada para chegar, até ela), ESPERA_DEPOIS_DO_COMECO depois de aberto sem o
    editado, ou com o porquê de não dar (nao_deu).
    """
    if editado(ident):
        return EDITADO
    if not guardado(ident):
        return FORA_DO_CAMINHO
    dados = _ler_dados(_pasta(ident))
    pronto = _momento(dados.get("pronto_em"))
    if pronto is None:
        return PASSOU_DO_PRAZO
    if dados.get("tipo") == VIDEO_DA_FONTE:
        comecado = _momento(dados.get("comecado_em"))
        if dados.get("nao_deu"):
            return PASSOU_DO_PRAZO
        if comecado is not None:
            return PASSOU_DO_PRAZO if _agora(agora) - comecado >= ESPERA_DEPOIS_DO_COMECO else ESPERANDO
        # O vídeo automático do Rafael vem antes do horário dele (entregar_em) e espera o Claude abrir o pacote até lá.
        horario = _momento(dados.get("entregar_em"))
        limite = max(pronto + ESPERA_SEM_COMECAR, horario) if horario else pronto + ESPERA_SEM_COMECAR
        return PASSOU_DO_PRAZO if _agora(agora) >= limite else ESPERANDO
    if _agora(agora) - pronto >= ESPERA_MAXIMA:
        return PASSOU_DO_PRAZO
    return ESPERANDO


def bruto(ident):
    """O vídeo como veio, guardado para o Claude ("" sem ele): a edição de por cima do corpo vê o original."""
    pasta = _pasta(ident)
    caminho = os.path.join(pasta, "bruto.mp4") if pasta else ""
    return caminho if caminho and os.path.isfile(caminho) else ""


def foto(ident):
    """A foto do anúncio guardada com o vídeo ("" sem ela)."""
    pasta = _pasta(ident)
    caminho = os.path.join(pasta, "foto.jpg") if pasta else ""
    return caminho if caminho and os.path.isfile(caminho) else ""


def largar(ident):
    """Tira o vídeo do caminho do Claude (a pasta dele e o editado): depois do rascunho, ou quando ele não vai mais."""
    pasta, caminho = _pasta(ident), _editado(ident)
    if pasta:
        shutil.rmtree(pasta, ignore_errors=True)
    if caminho and os.path.exists(caminho):
        try:
            os.remove(caminho)
        except OSError:
            pass


def faxina(agora=None):
    """
    Tira o que passou de DIAS_NO_SERVIDOR dias (a pasta e o editado; o vídeo do Rafael, DIAS_DO_RAFAEL dias) e o editado
    sem a pasta. Devolve quantos.
    """
    limite = _agora(agora) - timedelta(days=DIAS_NO_SERVIDOR)
    limite_do_rafael = _agora(agora) - timedelta(days=DIAS_DO_RAFAEL)
    saem = 0
    if os.path.isdir(PASTA):
        for nome in os.listdir(PASTA):
            pasta = os.path.join(PASTA, nome)
            dados = _ler_dados(pasta)
            guardado_em = _momento(dados.get("guardado_em"))
            if guardado_em is None:
                try:
                    guardado_em = datetime.fromtimestamp(os.path.getmtime(pasta), fuso_horario)
                except OSError:
                    continue
            if guardado_em < (limite_do_rafael if dados.get("tipo") == VIDEO_DO_RAFAEL else limite):
                largar(nome)
                saem += 1
    if os.path.isdir(PASTA_DOS_EDITADOS):
        for arquivo in os.listdir(PASTA_DOS_EDITADOS):
            nome = arquivo[:-4] if arquivo.endswith(".mp4") else ""
            if not nome or not os.path.isdir(os.path.join(PASTA, nome)):
                try:
                    os.remove(os.path.join(PASTA_DOS_EDITADOS, arquivo))
                    saem += 1
                except OSError:
                    pass
    return saem


def _anotar_a_exportacao(pasta, numero):
    """O número da exportação nos dados do vídeo (os últimos EXPORTACOES_GUARDADAS): o comecei acha os vídeos por ele."""
    dados = _ler_dados(pasta)
    if not dados:
        return
    dados["exportacoes"] = [item for item in dados.get("exportacoes") or [] if item != numero][
        -(EXPORTACOES_GUARDADAS - 1):] + [numero]
    try:
        _gravar_dados(pasta, dados)
    except OSError as e:
        logger.warning(f"⚠️ [Edição do Claude] A exportação não foi anotada: {type(e).__name__}")


def pacote(agora=None):
    """
    (os vídeos que esperam o Claude num zip, em bytes; os nomes que foram). Do mais velho para o mais novo, até
    MAXIMO_DO_PACOTE: o que não cabe vai na próxima exportação. b"" sem nenhum. O número da exportação (P430 1) vai nos
    dados de cada vídeo e no exportacao.txt do pacote.
    """
    memoria, nomes, tamanho = io.BytesIO(), [], 0
    numero = f"{_agora(agora):%Y%m%d-%H%M%S}"
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_STORED) as arquivo_zip:
        for nome in esperando():
            pasta = os.path.join(PASTA, nome)
            arquivos = [arquivo for arquivo in ("bruto.mp4", "foto.jpg", "dados.json")
                        if os.path.isfile(os.path.join(pasta, arquivo))]
            peso = sum(os.path.getsize(os.path.join(pasta, arquivo)) for arquivo in arquivos)
            if nomes and tamanho + peso > MAXIMO_DO_PACOTE:
                break
            _anotar_a_exportacao(pasta, numero)
            for arquivo in arquivos:
                arquivo_zip.write(os.path.join(pasta, arquivo), f"{nome}/{arquivo}")
            nomes.append(nome)
            tamanho += peso
        if nomes:
            arquivo_zip.writestr(ARQUIVO_DA_EXPORTACAO, numero)
    return (memoria.getvalue() if nomes else b""), nomes


def comecar(numero, agora=None):
    """
    O Claude abriu o pacote desta exportação (P430 1): os vídeos dela que ainda esperam o editado ganham o comecado_em
    (o bot avisa quem mandou que o Claude começou). Abrir de novo, depois de parar no meio, troca a hora. Devolve
    quantos; 0 com um número que não serve.
    """
    if not NUMERO_DA_EXPORTACAO.fullmatch(str(numero or "")):
        return 0
    marcados = 0
    for nome in esperando():
        pasta = os.path.join(PASTA, nome)
        dados = _ler_dados(pasta)
        if numero not in (dados.get("exportacoes") or []):
            continue
        dados["comecado_em"] = _agora(agora).isoformat()
        try:
            _gravar_dados(pasta, dados)
        except OSError as e:
            logger.warning(f"⚠️ [Edição do Claude] O começo não foi anotado: {type(e).__name__}")
            continue
        marcados += 1
    registro_processos.registrar(REGISTRO, PROCESSO_DO_COMECO, COMECADOS, f"{marcados} vídeo(s)", ok=bool(marcados),
                                 agora=agora)
    return marcados


def comecado_em(ident):
    """Quando o Claude abriu o pacote com este vídeo (a última vez), ou None (P430 1)."""
    return _momento(_ler_dados(_pasta(ident)).get("comecado_em")) if guardado(ident) else None


def nao_deu(ident):
    """O porquê de o Claude não poder fazer o pedido deste vídeo ("" sem ele): o pedido acaba sem o editado (P430 1)."""
    return str(_ler_dados(_pasta(ident)).get("nao_deu") or "") if guardado(ident) else ""


def aviso_do_claude(ident):
    """O que o Claude não pôde fazer no editado que voltou ("" sem nada): vai com ele a quem pediu (P430 1)."""
    return str(_ler_dados(_pasta(ident)).get("aviso_do_claude") or "") if guardado(ident) else ""


def _opcoes_do_editado(ident):
    opcoes = _ler_dados(_pasta(ident)).get("opcoes") if guardado(ident) else None
    return opcoes if isinstance(opcoes, dict) else {}


def sem_a_chamada(ident):
    """O Claude pediu este vídeo sem a chamada vermelha do robô: a voz (ou o corpo dele) já faz a chamada."""
    return bool(_opcoes_do_editado(ident).get(SEM_A_CHAMADA))


def miniatura_em(ident):
    """O segundo do corpo em que o Claude pediu a miniatura, depois da frase do começo dele; 0.0, desde o começo."""
    return float(_opcoes_do_editado(ident).get(MINIATURA_EM) or 0.0)


def som_da_capa(ident):
    """O som do corpo do Claude começa na capa, os segundos da foto do começo antes da imagem dele."""
    return bool(_opcoes_do_editado(ident).get(SOM_DA_CAPA))


def com_memes(ident):
    """O corpo do Claude tem um meme do pack: o estilo dele nas contas das vendas e das visualizações."""
    return bool(_opcoes_do_editado(ident).get(COM_MEMES))


def abertura(ident):
    """O nome da abertura da frase do corpo do Claude (a ficha dele); "" sem ela."""
    return str(_opcoes_do_editado(ident).get(ABERTURA) or "")


def _nome_da_abertura(resposta):
    """O nome da abertura no começo da resposta da ficha ("palmilha: o próprio chinelo"); "" sem ele."""
    achado = NOME_DA_ABERTURA.match(str(resposta or ""))
    return achado[1].lower() if achado else ""


def cifrado(agora=None):
    """O pacote dos que esperam, cifrado com a chave do servidor (a do registro_privado); "" sem nenhum."""
    import registro_privado   # aqui dentro: o robô não precisa dele para guardar
    dados, _nomes = pacote(agora)
    return Fernet(registro_privado.chave()).encrypt(dados).decode("ascii") if dados else ""


def _maximo_do_editado(tipo):
    return MAXIMO_DO_EDITADO_DO_RAFAEL if tipo == VIDEO_DO_RAFAEL else MAXIMO_DO_EDITADO


def _conferir_o_video(caminho, tipo=""):
    """
    O porquê fixo de o editado não servir ("" quando serve): o tamanho, o ffprobe e a duração. O do Rafael pode ser
    deitado e mais longo, e volta com até o que o bot manda.
    """
    tamanho = os.path.getsize(caminho)
    if not tamanho or tamanho > _maximo_do_editado(tipo):
        return "tamanho fora do esperado"
    # Pelo ffprobe (o dimensoes é assíncrono: o receber roda na linha de comando, sem outro laço aberto).
    largura, altura = asyncio.run(videos.dimensoes(caminho, timeout=30))
    if not largura or not altura:
        return "não abre como vídeo"
    if altura < largura and tipo != VIDEO_DO_RAFAEL:
        return "não está em pé"
    duracao = videos.duracao(caminho)
    if not duracao or duracao > (DURACAO_MAXIMA_DO_RAFAEL if tipo == VIDEO_DO_RAFAEL else DURACAO_MAXIMA):
        return "duração fora do esperado"
    return ""


def _guardar_o_video_da_mudanca(arquivo_zip, item, temporaria, agora=None):
    """O antes ou o depois de uma mudança do Claude vai à pasta dela. Devolve se ele serviu."""
    import mudancas_rafael
    pasta = mudancas_rafael.PASTA_DOS_VIDEOS
    os.makedirs(pasta, exist_ok=True)
    corte = (agora or datetime.now(fuso_horario)).timestamp() - DIAS_DO_VIDEO_DA_MUDANCA * 86400
    for velho in os.listdir(pasta):
        if os.path.getmtime(os.path.join(pasta, velho)) < corte:
            os.remove(os.path.join(pasta, velho))
    nome = os.path.basename(item.filename)
    if item.file_size > MAXIMO_DO_EDITADO_DO_RAFAEL:
        return False
    provisorio = os.path.join(temporaria, nome)
    with arquivo_zip.open(item) as origem, open(provisorio, "wb") as destino:
        shutil.copyfileobj(origem, destino)
    if _conferir_o_video(provisorio, VIDEO_DO_RAFAEL):
        return False
    os.replace(provisorio, os.path.join(pasta, nome))
    return True


def _recortes(nomes):
    """Os recortes feitos à mão entre os arquivos: {o número do anúncio: {a parte: o nome do arquivo}}."""
    achados = {}
    for nome in nomes:
        parte = PARTE_DO_RECORTE.fullmatch(os.path.basename(nome))
        if parte:
            achados.setdefault(parte[1], {})[parte[2]] = nome
    return achados


def _guardar_os_recortes(arquivo_zip):
    """Os recortes feitos à mão do pacote de volta vão ao comercial da foto: (quantos serviram, quantos não)."""
    import comercial_da_foto
    serviram = [comercial_da_foto.guardar_o_recorte(item, {parte: arquivo_zip.read(nome) for parte, nome in partes.items()})
                for item, partes in _recortes(arquivo_zip.namelist()).items()]
    return serviram.count(True), serviram.count(False)


def _avisos_do_pacote(arquivo_zip):
    """O avisos.json do pacote de volta ({nome: porquê}, P430 1), só com os nomes e textos que servem; {} sem ele."""
    try:
        avisos = json.loads(arquivo_zip.read(ARQUIVO_DOS_AVISOS).decode("utf-8"))
    except (KeyError, ValueError, UnicodeDecodeError):
        return {}
    if not isinstance(avisos, dict):
        return {}
    return {str(nome): " ".join(str(texto).split())[:MAXIMO_DO_AVISO] for nome, texto in avisos.items()
            if NOME_DO_VIDEO.fullmatch(str(nome)) and isinstance(texto, str) and texto.strip()}


def _opcoes_certas(opcoes):
    """{nome: {"sem_a_chamada": True, "miniatura_em": 2.0}} do opcoes.json, só com os nomes e as escolhas que existem."""
    certas = {}
    for nome, quais in (opcoes.items() if isinstance(opcoes, dict) else ()):
        if not NOME_DO_VIDEO.fullmatch(str(nome)) or not isinstance(quais, dict):
            continue
        espera = quais.get(MINIATURA_EM)
        certa = {**{escolha: True for escolha in (SEM_A_CHAMADA, SOM_DA_CAPA, LETRAS_DO_PRODUTO, COM_MEMES) if quais.get(escolha) is True},
                 **({MINIATURA_EM: round(float(espera), 2)} if isinstance(espera, (int, float))
                    and not isinstance(espera, bool) and 0 < espera <= MINIATURA_NO_MAXIMO_EM else {}),
                 **({ABERTURA: quais[ABERTURA]} if _nome_da_abertura(f"{quais.get(ABERTURA)}: x") == quais.get(ABERTURA) else {})}
        if certa:
            certas[str(nome)] = certa
    return certas


def opcoes_que_nao_servem(opcoes, nomes):
    """
    O que há de errado no opcoes.json da pasta dos editados, em palavras; [] quando tudo serve. nomes: os dos vídeos dela. Em
    25/12/2026, uma cópia antiga deste código não conhecia uma delas e a jogou fora sem dizer nada: o vídeo chegou ao Rafael com a
    miniatura por cima dos textos.
    """
    if not isinstance(opcoes, dict):
        return ["não é uma lista de vídeos com as opções de cada um"]
    erros, certas = [], _opcoes_certas(opcoes)
    for nome, quais in opcoes.items():
        if nome not in nomes:
            erros.append(f"{nome}: não há esse vídeo na pasta")
        elif not isinstance(quais, dict):
            erros.append(f"{nome}: as opções não são uma lista")
        else:
            erros += [f"{nome}: {escolha}, que este código não conhece ou com um valor que não serve"
                      for escolha, valor in quais.items() if valor is not False and escolha not in certas.get(nome, {})]
    return erros


def _opcoes_do_pacote(arquivo_zip):
    """O opcoes.json do pacote de volta (_opcoes_certas); {} sem ele."""
    try:
        return _opcoes_certas(json.loads(arquivo_zip.read(ARQUIVO_DAS_OPCOES).decode("utf-8")))
    except (KeyError, ValueError, UnicodeDecodeError):
        return {}


def _anotar_o_aviso(ident, campo, texto):
    pasta = _pasta(ident)
    dados = _ler_dados(pasta)
    if not dados:
        return False
    dados[campo] = texto
    try:
        _gravar_dados(pasta, dados)
    except OSError:
        return False
    return True


def receber(texto_cifrado, agora=None):
    """
    O pacote do Claude (cifrado com a chave do servidor): cada <nome>.mp4 de um vídeo que espera, conferido, vai à
    PASTA_DOS_EDITADOS. O que ninguém espera e o que não serve ficam de fora. O avisos.json (P430 1): o aviso de um
    vídeo que voltou editado vai com ele (anotado antes de o editado entrar, para o bot nunca o mandar sem o aviso); o
    de um vídeo sem o editado é o que o Claude não pôde fazer, e o pedido acaba com o porquê. O opcoes.json diz o que do
    robô não vai por cima de cada editado (sem_a_chamada). Os mudanca_*.mp4 são o
    antes e o depois de uma mudança do Claude (P449 1), e os recorte_*, a foto de um campeão que ele recortou à mão. Devolve
    {"recebidos", "recusados", "sem_quem_espere", "nao_deu", "opcoes"} (só contagens; opcoes: quantas foram anotadas).
    """
    import registro_privado
    contagem = {"recebidos": 0, "recusados": 0, "sem_quem_espere": 0, "nao_deu": 0, "opcoes": 0}
    dados = Fernet(registro_privado.chave()).decrypt(texto_cifrado.strip().encode("ascii"))
    os.makedirs(PASTA_DOS_EDITADOS, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=PASTA_DOS_EDITADOS) as temporaria, \
            zipfile.ZipFile(io.BytesIO(dados)) as arquivo_zip:
        avisos, opcoes = _avisos_do_pacote(arquivo_zip), _opcoes_do_pacote(arquivo_zip)
        contagem["recebidos"], contagem["recusados"] = _guardar_os_recortes(arquivo_zip)
        com_o_video = {os.path.basename(item.filename)[:-4] for item in arquivo_zip.infolist()
                       if not item.is_dir() and item.filename.endswith(".mp4")}
        for ident, texto in avisos.items():
            # Só o vídeo mandado ao bot acaba sem o editado: o de IA do robô segue com o prazo de 24 h (P422 1).
            tipo = str(_ler_dados(_pasta(ident)).get("tipo") or "") if guardado(ident) else ""
            if ident not in com_o_video and tipo == VIDEO_DO_RAFAEL and not editado(ident) \
                    and _anotar_o_aviso(ident, "nao_deu", texto):
                contagem["nao_deu"] += 1
                registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, NAO_DEU, tipo, ok=None, agora=agora)
        for item in arquivo_zip.infolist():
            nome = os.path.basename(item.filename)
            if item.is_dir() or not nome.endswith(".mp4"):
                continue
            ident = nome[:-4]
            if VIDEO_DA_MUDANCA.fullmatch(ident):
                serviu = _guardar_o_video_da_mudanca(arquivo_zip, item, temporaria, agora)
                contagem["recebidos" if serviu else "recusados"] += 1
                continue
            if not NOME_DO_VIDEO.fullmatch(ident) or not guardado(ident):
                contagem["sem_quem_espere"] += 1
                registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, RECUSADO, SEM_QUEM_ESPERE, ok=False,
                                             agora=agora)
                continue
            tipo = str(_ler_dados(_pasta(ident)).get("tipo") or "")
            if item.file_size > _maximo_do_editado(tipo):
                contagem["recusados"] += 1
                registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, RECUSADO, "tamanho fora do esperado",
                                             ok=False, agora=agora)
                continue
            provisorio = os.path.join(temporaria, f"{ident}.mp4")
            with arquivo_zip.open(item) as origem, open(provisorio, "wb") as destino:
                shutil.copyfileobj(origem, destino)
            motivo = _conferir_o_video(provisorio, tipo)
            if motivo:
                contagem["recusados"] += 1
                registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, RECUSADO, motivo, ok=False, agora=agora)
                continue
            if ident in avisos:
                _anotar_o_aviso(ident, "aviso_do_claude", avisos[ident])
            # Sempre: o editado de novo, sem a escolha, volta a ter a chamada do robô.
            _anotar_o_aviso(ident, "opcoes", opcoes.get(ident, {}))
            contagem["opcoes"] += len(opcoes.get(ident, {}))
            os.replace(provisorio, _editado(ident))
            contagem["recebidos"] += 1
            registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, VEIO_EDITADO, tipo, ok=True, agora=agora)
    return contagem


# O teste do caminho (P424 1, 20/12/2026): com o robô pausado pelo curso, nenhum vídeo de IA espera o Claude. O teste
# guarda o vídeo do Flow mais novo do servidor como se esperasse (guardar_o_teste), o Claude o edita pelo caminho de
# sempre (a ida, a skill, a volta pelo ramo videos-editados) e a amostra (amostra_do_teste) monta o vídeo como o robô o
# faria, com a capa, a seta, a miniatura e a chamada do fim por cima do corpo do Claude, e o manda só ao privado do
# Rafael. Depois da amostra, o teste sai do caminho. Nada vai ao ar, e nenhum rascunho usa o teste.
PREFIXO_DO_TESTE = f"{TESTE}_"
LEGENDA_DO_TESTE = ("🧪 Teste do caminho da minha edição (P424 1): este vídeo de IA foi editado por mim com a skill, "
                    "foi ao servidor pelo caminho cifrado e voltou com a capa, a seta, a miniatura e a chamada do robô "
                    "por cima, como vai sair nos rascunhos. Só no seu privado: nada foi postado.")


def _video_do_flow_para_o_teste():
    """(o vídeo do Flow mais novo do servidor, a foto dele ou None, o que o Flow anotou dele) ou None sem vídeo."""
    import db
    import flow_shopee_video   # aqui dentro: só o teste lê a pasta do Flow
    pasta = flow_shopee_video.PASTA
    if not os.path.isdir(pasta):
        return None
    nomes = sorted((nome for nome in os.listdir(pasta)
                    if nome.endswith(".mp4") and os.path.isfile(os.path.join(pasta, nome))),
                   key=lambda nome: os.path.getmtime(os.path.join(pasta, nome)), reverse=True)
    # O vídeo com a foto do anúncio ao lado (a amostra.jpg da amostra.mp4, a producao_DIA.jpg da producao_DIA.mp4) vem
    # na frente: a capa e a miniatura do robô saem dela.
    com_foto = [nome for nome in nomes if os.path.isfile(os.path.join(pasta, nome[:-4] + ".jpg"))]
    escolhido = (com_foto or nomes or [None])[0]
    if not escolhido:
        return None
    foto = os.path.join(pasta, escolhido[:-4] + ".jpg")
    dados = {}
    config = db.ler_config(flow_shopee_video.CHAVE, {}) or {}
    for chave in ("amostra", "producao"):
        atual = config.get(chave) or {}
        if os.path.basename(str(atual.get("arquivo") or "")) == escolhido:
            dados = {campo: atual.get(campo) for campo in ("nome", "fala", "formato") if atual.get(campo)}
    return os.path.join(pasta, escolhido), (foto if os.path.isfile(foto) else None), dados


def guardar_o_teste(agora=None):
    """
    Guarda como teste o vídeo do Flow mais novo do servidor, com a foto do anúncio e o que o Flow anotou dele (o nome,
    a fala e o formato). Devolve o nome da pasta do teste ("" sem vídeo do Flow ou sem guardar).
    """
    achado = _video_do_flow_para_o_teste()
    if not achado:
        return ""
    bruto, foto, dados = achado
    ident = f"{TESTE}:{_agora(agora):%Y-%m-%dT%H%M}"
    return nome_da_pasta(ident) if guardar(ident, TESTE, bruto, foto, dados, agora=agora) else ""


def amostra_do_teste(agora=None):
    """
    Cada teste que já voltou editado: o vídeo como o robô o faria (o corpo do Claude com a capa, a seta, a miniatura
    e a chamada do fim), só ao privado do Rafael, e o teste sai do caminho. O que ainda espera fica. Devolve
    {"mandadas", "esperando", "falhas"} (só contagens).
    """
    import avisar_rafael
    import edicao_video   # aqui dentro: a amostra é a única coisa daqui que edita
    contagem = {"mandadas": 0, "esperando": 0, "falhas": 0}
    if not os.path.isdir(PASTA):
        return contagem
    for nome in sorted(os.listdir(PASTA)):
        pasta = os.path.join(PASTA, nome)
        if not nome.startswith(PREFIXO_DO_TESTE) or not guardado(nome):
            continue
        corpo = editado(nome)
        if not corpo:
            contagem["esperando"] += 1
            continue
        dados = _ler_dados(pasta)
        foto = None
        if os.path.isfile(os.path.join(pasta, "foto.jpg")):
            # A foto vai em bytes, como o robô a passa (a do anúncio, baixada).
            with open(os.path.join(pasta, "foto.jpg"), "rb") as arquivo:
                foto = arquivo.read()
        destino = os.path.join(pasta, "amostra.mp4")
        try:
            motivo, _como, _detalhe = edicao_video.editar_para_postar(
                os.path.join(pasta, "bruto.mp4"), foto, destino, str(dados.get("nome") or ""), rotulo_de_ia=True,
                corpo_da_skill=corpo)
            if motivo or not os.path.isfile(destino) or not avisar_rafael.mandar_video(destino, LEGENDA_DO_TESTE):
                contagem["falhas"] += 1
                registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, "amostra do teste não saiu",
                                             "sem a edição" if motivo else "sem o envio", ok=False, agora=agora)
                continue
        except Exception as e:
            contagem["falhas"] += 1
            registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, "amostra do teste não saiu", type(e).__name__,
                                         ok=False, agora=agora)
            continue
        contagem["mandadas"] += 1
        registro_processos.registrar(REGISTRO, PROCESSO_DA_VOLTA, "amostra do teste no privado", ok=True, agora=agora)
        largar(nome)
    return contagem


def anotar_a_vez(resultado, agora=None, tipo=VIDEO_DE_IA):
    """
    O registro do que o rascunho salvo usou: a edição do Claude ou a de hoje, com o porquê fixo (o prazo de 24 h do
    vídeo de IA, o da fonte, de 30 min sem abrir ou 2 h depois de aberto, ou o pedido no De IA ✨). O corpo que não
    saiu na edição já foi anotado na hora.
    """
    if resultado == EDITADO:
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, "rascunho com a edição do Claude", ok=True,
                                     agora=agora)
    elif resultado in (PASSOU_DO_PRAZO, PEDIDO_AGORA):
        porque = (PEDIDO_AGORA if resultado == PEDIDO_AGORA
                  else SEM_O_CLAUDE_NO_PRAZO_DA_FONTE if tipo == VIDEO_DA_FONTE else SEM_O_CLAUDE_NO_PRAZO)
        registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, COM_A_EDICAO_DE_HOJE, porque, ok=None,
                                     agora=agora)


def anotar_o_corpo_sem_a_edicao(agora=None):
    """O registro do corpo do Claude que não saiu com a capa e a seta por cima: o vídeo vai com a edição de hoje."""
    registro_processos.registrar(REGISTRO, PROCESSO_DA_ESPERA, COM_A_EDICAO_DE_HOJE, CORPO_SEM_A_EDICAO, ok=False,
                                 agora=agora)


# --- O lado do Claude (no scratchpad, nunca no repositório) ---

def abrir(texto_cifrado, valor_chave, destino):
    """
    Abre o pacote do ramo videos-para-o-claude numa pasta. Devolve (os nomes dos vídeos, o número da exportação, que o
    comecei leva: "" no pacote de antes dele).
    """
    dados = Fernet(valor_chave.strip().encode("ascii")).decrypt(texto_cifrado.strip().encode("ascii"))
    numero = ""
    with zipfile.ZipFile(io.BytesIO(dados)) as arquivo_zip:
        for item in arquivo_zip.infolist():
            partes = item.filename.split("/")
            # Só NOME/arquivo, com o nome de um vídeo: nada sai da pasta de destino.
            if len(partes) == 2 and NOME_DO_VIDEO.fullmatch(partes[0]) and partes[1] in ("bruto.mp4", "foto.jpg",
                                                                                          "dados.json"):
                arquivo_zip.extract(item, destino)
            elif item.filename == ARQUIVO_DA_EXPORTACAO:
                lido = arquivo_zip.read(item).decode("ascii", "replace").strip()
                numero = lido if NUMERO_DA_EXPORTACAO.fullmatch(lido) else ""
    nomes = sorted(nome for nome in os.listdir(destino) if os.path.isdir(os.path.join(destino, nome)))
    return nomes, numero


def _as_fichas(pasta):
    """O fichas.json da pasta dos editados: {nome: respostas}; None sem um que se leia."""
    try:
        with open(os.path.join(pasta, ARQUIVO_DAS_FICHAS), encoding="utf-8") as arquivo:
            fichas = json.load(arquivo)
    except (OSError, ValueError):
        return None
    return {nome: ficha for nome, ficha in fichas.items() if isinstance(ficha, dict)} if isinstance(fichas, dict) else None


def _opcoes_da_pasta(pasta, nomes):
    """
    O opcoes.json da pasta dos editados, conferido (opcoes_que_nao_servem), com a abertura que a ficha de cada vídeo diz: ValueError com o
    que não serve; {} sem nada.
    """
    caminho, pedidas = os.path.join(pasta, ARQUIVO_DAS_OPCOES), {}
    if os.path.isfile(caminho):
        with open(caminho, encoding="utf-8") as arquivo:
            pedidas = json.load(arquivo)
        erros = opcoes_que_nao_servem(pedidas, nomes)
        if erros:
            raise ValueError(f"{ARQUIVO_DAS_OPCOES}: " + "; ".join(erros))
    opcoes = _opcoes_certas(pedidas)
    for nome, ficha in (_as_fichas(pasta) or {}).items():
        qual = _nome_da_abertura(ficha.get(ABERTURA))
        if qual and nome in nomes and not nome.startswith(DE_UMA_MUDANCA):
            opcoes.setdefault(nome, {})[ABERTURA] = qual
    return opcoes


def cifrar_editados(pasta, valor_chave):
    """
    Os <nome>.mp4 da pasta (os editados pelo Claude), o avisos.json dela ({nome: porquê}: o que não deu para fazer, com
    ou sem o editado, P430 1), o opcoes.json (sem_a_chamada, miniatura_em, som_da_capa, letras_do_produto) e as duas partes de
    cada recorte_* num zip cifrado com a chave. Devolve (texto, nomes dos editados, nomes dos avisos). A opção que não serve e o recorte sem uma
    das partes levantam ValueError com o porquê: o pacote não é feito.
    """
    recortes = _recortes(sorted(os.listdir(pasta)))
    if any(len(partes) != 2 for partes in recortes.values()):
        raise ValueError("falta uma das partes de um recorte (o png e o json)")
    nomes = sorted(arquivo[:-4] for arquivo in os.listdir(pasta)
                   if arquivo.endswith(".mp4") and NOME_DO_VIDEO.fullmatch(arquivo[:-4]))
    avisos = {}
    if os.path.isfile(os.path.join(pasta, ARQUIVO_DOS_AVISOS)):
        with open(os.path.join(pasta, ARQUIVO_DOS_AVISOS), encoding="utf-8") as arquivo:
            lidos = json.load(arquivo)
        avisos = {str(nome): str(texto) for nome, texto in (lidos if isinstance(lidos, dict) else {}).items()
                  if NOME_DO_VIDEO.fullmatch(str(nome)) and str(texto).strip()}
    opcoes = _opcoes_da_pasta(pasta, nomes)
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_STORED) as arquivo_zip:
        for arquivo in [f"{nome}.mp4" for nome in nomes] + [nome for partes in recortes.values() for nome in partes.values()]:
            arquivo_zip.write(os.path.join(pasta, arquivo), arquivo)
        if avisos:
            arquivo_zip.writestr(ARQUIVO_DOS_AVISOS, json.dumps(avisos, ensure_ascii=False))
        if opcoes:
            arquivo_zip.writestr(ARQUIVO_DAS_OPCOES, json.dumps(opcoes))
    return (Fernet(valor_chave.strip().encode("ascii")).encrypt(memoria.getvalue()).decode("ascii"), nomes,
            sorted(avisos))


def fichas_que_faltam(pasta, nomes):
    """
    O que falta na revisão dos vídeos da pasta dos editados, em palavras; [] com a de todos respondida depois de o vídeo ficar pronto.
    A ficha do que só vai para comparar tem uma resposta só (COPIA).
    """
    if not nomes:
        return []
    caminho, fichas = os.path.join(pasta, ARQUIVO_DAS_FICHAS), _as_fichas(pasta)
    if fichas is None:
        return [f"não há um {ARQUIVO_DAS_FICHAS} que se leia na pasta"]
    faltam = []
    for nome in nomes:
        ficha = fichas.get(nome) or {}
        perguntas = (COPIA,) if COPIA in ficha else tuple(PERGUNTAS_DA_FICHA)
        vazias = [qual for qual in perguntas if len(str(ficha.get(qual) or "").strip()) < MENOR_RESPOSTA]
        if vazias:
            faltam.append(f"{nome}: sem resposta em {', '.join(vazias)}")
        elif COPIA not in ficha and not _nome_da_abertura(ficha[ABERTURA]):
            faltam.append(f"{nome}: a abertura não começa pelo nome dela e dois-pontos")
        elif os.path.getmtime(caminho) < os.path.getmtime(os.path.join(pasta, f"{nome}.mp4")):
            faltam.append(f"{nome}: o vídeo mudou depois da revisão; ver de novo e salvar a ficha")
    return faltam


# O vídeo mandado solto ao bot e o de uma mudança vão sem as peças do robô por cima (editor_pelo_bot, mudancas_rafael).
DE_UMA_MUDANCA = "mudanca_"
SEM_AS_PECAS_DO_ROBO = ("rafael_", "amigo_", DE_UMA_MUDANCA)


def onde_a_miniatura_nao_cabe(pasta, nomes, opcoes):
    """
    Os vídeos da pasta dos editados com letras nos dois cantos de cima, onde a miniatura do robô taparia uma delas
    (edicao_video.canto_no_corpo), em palavras; [] com o lugar dela livre em todos. O de LETRAS_DO_PRODUTO passa.
    """
    os.environ.setdefault("GEMINI_API_KEY", "x")        # os módulos do robô a pedem ao abrir; aqui ninguém chama a IA
    import edicao_video
    achados = []
    for nome in nomes:
        if nome.startswith(SEM_AS_PECAS_DO_ROBO) or (opcoes.get(nome) or {}).get(LETRAS_DO_PRODUTO):
            continue
        espera = (opcoes.get(nome) or {}).get(MINIATURA_EM)
        escolhas = edicao_video.escolhas_certas({edicao_video.MINIATURA_EM: espera} if espera else {})
        _canto, resultado, detalhe = edicao_video.canto_no_corpo(os.path.join(pasta, f"{nome}.mp4"), escolhas)
        if resultado == edicao_video.COM_LETRAS_NOS_DOIS:
            achados.append(f"{nome}: {detalhe}")
    return achados


def _chave_do_ambiente():
    import registro_privado
    valor = os.environ.get(registro_privado.VARIAVEL_CHAVE, "")
    if not valor:
        print(f"Falta a variável {registro_privado.VARIAVEL_CHAVE} no ambiente do Claude.")
    return valor


def _ler(caminho, destino):
    valor = _chave_do_ambiente()
    if not valor:
        return 1
    with open(caminho, encoding="ascii") as arquivo:
        texto_cifrado = arquivo.read()
    try:
        nomes, numero = abrir(texto_cifrado, valor, destino)
    except (InvalidToken, ValueError):
        print("A chave do ambiente não abre este arquivo: o servidor pode ter gerado outra (o bot manda a nova).")
        return 1
    print(f"{len(nomes)} vídeo(s) em {destino}:")
    for nome in nomes:
        print(f"   {nome}")
    if numero:
        print(f"Exportação {numero}: o edicao_claude.yml com comecei e este número avisa quem mandou (P430 1).")
    return 0


def _cifrar(pasta, destino):
    valor = _chave_do_ambiente()
    if not valor:
        return 1
    try:
        texto, nomes, avisos = cifrar_editados(pasta, valor)
    except ValueError as e:
        print(f"❌ Nada foi cifrado. {e}. A pasta do código está em dia com a main?")
        return 1
    recortes = len(_recortes(os.listdir(pasta)))
    if not nomes and not avisos and not recortes:
        print(f"Nenhum <nome>.mp4 nem o {ARQUIVO_DOS_AVISOS} na pasta.")
        return 1
    tapados = onde_a_miniatura_nao_cabe(pasta, nomes, _opcoes_da_pasta(pasta, nomes))
    if tapados:
        print("❌ Nada foi cifrado. A miniatura vai em todo vídeo, e taparia o texto em " + "; ".join(tapados)
              + ". Os textos dão lugar a ela: refazer com o canto dela livre. As letras são as impressas no produto, e não as da "
              f"edição? {LETRAS_DO_PRODUTO} no {ARQUIVO_DAS_OPCOES}.")
        return 1
    sem_revisao = fichas_que_faltam(pasta, nomes)
    if sem_revisao:
        print("❌ Nada foi cifrado. Falta a revisão do próprio vídeo (regra do Rafael): " + "; ".join(sem_revisao) + ". As perguntas:")
        for qual, pergunta in PERGUNTAS_DA_FICHA.items():
            print(f"   {qual}: {pergunta}")
        return 1
    with open(destino, "w", encoding="ascii") as arquivo:
        arquivo.write(texto)
    for nome, quais in _opcoes_da_pasta(pasta, nomes).items():
        print(f"   {nome}: " + ", ".join(escolha if valor is True else f"{escolha} {valor}" for escolha, valor in quais.items()))
    a_mao = f", mais {recortes} recorte(s) de campeão," if recortes else ""
    print(f"{len(nomes)} editado(s) e {len(avisos)} aviso(s){a_mao} cifrado(s) em {destino}.")
    return 0


def main(argumentos):
    if argumentos == ["contar"]:
        print(len(esperando()))
    elif argumentos == ["cifrado"]:
        print(cifrado())
    elif argumentos == ["faxina"]:
        print(f"{faxina()} vídeo(s) tirado(s) do caminho do Claude.")
    elif argumentos == ["teste"]:
        if not guardar_o_teste():
            print("❌ Nenhum vídeo do Flow no servidor para o teste.")
            return 1
        print(f"✅ Teste guardado: {len(esperando())} vídeo(s) esperando a edição do Claude.")
    elif argumentos == [ACAO_DO_TESTE_DA_CHAMADA]:
        if not chamar_o_claude(ACAO_DO_TESTE_DA_CHAMADA):
            print("❌ A chamada não saiu (sem a chave no .env, ou o GitHub recusou: o código está no registro).")
            return 1
        print("✅ Chamada de teste disparada: o aviso vai ao PR de avisos.")
    elif argumentos == ["amostra"]:
        contagem = amostra_do_teste()
        print(f"Amostras do teste no privado: {contagem['mandadas']}; ainda esperando o editado: "
              f"{contagem['esperando']}; falhas: {contagem['falhas']}.")
        return 1 if contagem["falhas"] else 0
    elif len(argumentos) == 2 and argumentos[0] == "receber":
        if argumentos[1] == "-":
            texto = sys.stdin.read()
        else:
            with open(argumentos[1], encoding="ascii") as arquivo:
                texto = arquivo.read()
        try:
            contagem = receber(texto)
        except (InvalidToken, ValueError, zipfile.BadZipFile):
            print("❌ O pacote não abre com a chave do servidor.")
            return 1
        print(f"Editados recebidos: {contagem['recebidos']}; recusados: {contagem['recusados']}; "
              f"sem quem espere: {contagem['sem_quem_espere']}; o Claude não pôde fazer: {contagem['nao_deu']}; "
              f"opções da edição: {contagem['opcoes']}.")
        return 0 if not contagem["recusados"] else 1
    elif len(argumentos) == 2 and argumentos[0] == "comecei":
        if not NUMERO_DA_EXPORTACAO.fullmatch(argumentos[1]):
            print("❌ O número da exportação não serve (AAAAMMDD-HHMMSS).")
            return 1
        print(f"Começados: {comecar(argumentos[1])} vídeo(s) da exportação.")
    elif len(argumentos) == 3 and argumentos[0] == "ler":
        return _ler(argumentos[1], argumentos[2])
    elif len(argumentos) == 3 and argumentos[0] == "cifrar":
        return _cifrar(argumentos[1], argumentos[2])
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

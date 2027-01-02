#!/usr/bin/env python3
"""
Checkup do dia: o que pode ter dado errado nos robôs, em números que o Claude
confere sozinho. Roda no servidor pelo checkup.yml (todo dia às 22:20 e à mão);
o Claude lê o resultado na rotina do checkup diário, investiga cada ponto de
atenção e corrige pelo PR. O que ainda não dá para conferir por aqui ganha uma
seção nova (DECISOES.md, Trabalho com o Claude).

Só lê, menos a memória dos próprios pontos de atenção (tabela checkup_pontos: a forma
de cada ponto, com os números trocados por #). O repositório e os logs do Actions são
públicos: saem só números,
estados, horários e trechos fixos do código (arquivo:linha e o texto fixo de
cada chamada de log ou de registrar_erro_json, com {…} no lugar das variáveis).
Nunca o texto de um erro, de um log, de uma fila ou do banco.

Seções: erros registrados (erros_logs), log de cada robô (quedas, rastros de
erro pelo tipo e pelo lugar do código, avisos e erros por lugar do código),
processos dos robôs (registro_processos.py), rotinas e divulgação (espaçamento,
assunto repetido em seguida e o que saiu contra o configurado), postagens de
hoje por fila, captura por grupo de origem (Espião, Espelhador e parceiros, pela
posição na lista do painel), produto repetido entre parceiros ou com a conta
principal, a verificação semanal do Grupo Público (só os números), robô da Shopee
Vídeo (com as respostas aos comentários, o feed e os vídeos postados que esperam a fila
do Canal Afiliados), as sobreposições (uma tarefa no
horário de outra), Baixador e backup, e a meta de cada job (esperado × feito). No fim, os pontos de atenção, cada um marcado como novo,
repetido há N dias ou que voltou, e os que se resolveram desde o checkup anterior.

Com `robo-agora`, só as linhas do robô da Shopee Vídeo que o diagnostico.yml mostra de
hora em hora para a retomada do Claude (a cada 3 h): paradas, erros e pulados nas
últimas 3 h e 12 h, os aprovados que passaram da hora de ir ao ar e os postados que
esperam a fila do Canal Afiliados.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import alvos_sem_acesso
import apelacoes_shopee_video
import backup_dados
import casos_robo
import celular_robo
import conta_reserva
import convites_nos_grupos
import cursos_robo
import db
import destaques_shopee_video
import edicao_claude
import inventario
import links_shopee
import mudancas_rafael
import pedidos_do_canal
import perguntas_rafael
import registro_processos
import rotas_espelhador
import rotas_sem_permissao
import rotinas
import vendas
import visualizacoes_shopee_video
from fuso import fuso_horario

# Erro que já tem seção própria no diagnostico.yml (Links sem conversão).
ORIGENS_A_PARTE = ("Link sem conversão",)
# Um erro é "novo" quando não apareceu nos 7 dias antes das últimas 24 h.
DIAS_PARA_NOVO = 7
# Item de fila com horário vencido há mais que isso e ainda não postado.
ATRASO_TOLERADO = timedelta(minutes=30)
# O backup roda às 03:40; mais de 26 h sem um novo quer dizer que um dia falhou.
IDADE_MAXIMA_BACKUP_H = 26
# Fila sem nenhum post até a noite, com média de pelo menos isso por dia, é ponto de atenção.
MEDIA_PARA_COBRAR = 2
HORA_PARA_COBRAR = 18
# Processo com pelo menos tantas falhas, e não menos falhas que acertos, é ponto de atenção.
FALHAS_PARA_COBRAR = 3
# Rotinas do mesmo canal com menos que isso entre uma e outra saíram "juntas". Na
# divulgação, o piso é a regra dela: 15 min entre dois envios ao mesmo grupo. Mais que
# PICO_PARA_COBRAR envios em JANELA_DO_PICO min, somando todos os grupos, é rajada.
INTERVALO_CURTO_ROTINA = 10
# Rotina adiada há menos que isto ainda tem o novo disparo marcado (a intercalação adia
# de 20 a 45 min): sai depois do checkup, então não é cobrada como "a menos".
MINUTOS_DA_ADIADA = 60
# A rotina é sorteada na janela dela no painel e não espera o vídeo além do fim (P84, P85);
# depois do fim, só o espaçamento entre rotinas a empurra, até isto (min).
FOLGA_DA_JANELA = 30
INTERVALO_CURTO_DIVULGACAO = 15
JANELA_DO_PICO, PICO_PARA_COBRAR = 5, 10
# Quantos lugares do código mostrar por robô no log.
LUGARES_POR_ROBO = 5
# As chaves do robo_shopee_video (sem importá-lo, que traz a IA e o celular junto; o
# tests/test_checkup.py confere que são as mesmas). O robô começa pausado.
CHAVE_CONFIG_SV, CHAVE_DIA_SV = "shopee_video", "shopee_video_robo_dia"
# O vídeo da fonte separado para o próximo rascunho, que espera a edição do Claude (P434 1 e P443 1), o mesmo de
# robo_shopee_video.CHAVE_DO_SEPARADO (o teste confere).
CHAVE_DO_SEPARADO_SV = "shopee_video_separado_para_o_claude"
# O estado do robô (a última leitura da Saúde do Vídeo, entre outras coisas).
CHAVE_ESTADO_SV = "shopee_video_robo"
# A pausa do robô sem o celular (a mesma do robo_shopee_video.MOTIVO_DA_DESCONEXAO).
MOTIVO_DA_DESCONEXAO_SV = "celular desconectado"
# A folga depois do fim da suspensão (a mesma do robo_shopee_video.FOLGA_DA_SUSPENSAO).
FOLGA_DA_SUSPENSAO_SV = timedelta(minutes=15)
# Os Rascunhos por Dia do robô e os Vídeos por Dia do assistente que valem enquanto o Rafael não
# muda no painel (os PADRAO do robo_shopee_video e do painel_shopee_video; o tests/test_checkup.py
# confere). O checkup mostra a faixa e com que faixa e pontos o plano do dia foi feito: em 06/11 o
# plano saiu com 1 rascunho, e nada mostrava a faixa que o robô leu.
FAIXA_PADRAO_DO_ROBO_SV, FAIXA_PADRAO_DO_ASSISTENTE_SV = (1, 2), (5, 10)
# Resultados do robô da Shopee Vídeo que pedem investigação.
RESULTADOS_RUINS = ("erro", "parou", "verificação", "treino parou")
# O aprovado que passou da hora de ir ao ar há mais que isso (a rodada é a cada 15 min).
ATRASO_DO_APROVADO = timedelta(minutes=30)
# O painel chama a rodada do robô a cada 15 min: o aprovado previsto para depois da última rodada do Horário
# do Robô só sai no começo do Horário seguinte (horario_seguinte).
RODADA_DO_ROBO_SV = timedelta(minutes=15)
# O vídeo postado pelo robô que espera mais que isso (em minutos) para entrar na fila do
# Canal Afiliados: o bot_mestre confere os pedidos a cada 5 min.
ESPERA_DO_CANAL = 30
# O celular do robô sem conexão: a última reconexão falhou depois da última vez em que o servidor o
# viu (as datas do celular_robo), e faz mais que isto. Na suspensão o robô não avisa o Rafael do
# celular fora (é esperado: ele pode tirar o Motorola do carregador), e o adb do servidor travado
# ficou 37 h sem ninguém ver (03/11 a 05/11/2026). O checkup aponta, só com as horas e o motivo
# fixo da última reconexão.
CHAVE_CELULAR_SV = "celular_robo"
CELULAR_FORA_MAXIMO = timedelta(hours=3)
# As janelas que a retomada do Claude lê no diagnóstico (a cada 3 h; às 8h, a noite toda).
JANELAS_DA_RETOMADA = (3, 12)
# A hora em que o robô da Shopee Vídeo só descurte (P25); o tests/test_checkup.py confere
# que é a mesma do robo_shopee_video.
HORA_DO_DESCURTIR_SV = 4
# A rodada da hora do descurtir que não chegou à limpeza, com o porquê (o mesmo do
# robo_shopee_video.PROCESSO_SEM_LIMPEZA; o tests/test_checkup.py confere).
PROCESSO_SEM_LIMPEZA_SV = "hora do descurtir: rodada sem a limpeza"
# A rodada que achou o celular com o explorar e não rodou (o mesmo do robo_shopee_video.PROCESSO_SEM_O_CELULAR; o
# tests/test_checkup.py confere): contada no meio do atraso de um post aprovado.
PROCESSO_SEM_O_CELULAR_SV = "rodada sem o celular"
# Cada rodada que o bot põe no celular (o painel_shopee_video anota o início) e o mais que uma dura: o
# robo_shopee_video.MAXIMO_DA_RODADA e o minuto a mais do systemd (o tests/test_checkup.py confere).
PROCESSO_DA_RODADA_SV = "rodada fora do bot"
DURACAO_DA_RODADA_SV = timedelta(minutes=31)
# O alerta do celular de antes que ficou no privado: pela P205 1 ele sai quando vem o novo (os mesmos
# textos do robo_shopee_video.PROCESSO_DO_ALERTA e O_DE_ANTES_FICOU; o tests/test_checkup.py confere).
PROCESSO_DO_ALERTA_SV = "alerta do celular"
# O tempo de cada vídeo pedido na hora (P447 1: assistente_shopee_video.PROCESSO_DO_TEMPO).
PROCESSO_DO_TEMPO_SV = "assistente: tempo do vídeo na hora"
O_DE_ANTES_FICOU_SV = "o de antes ficou no privado"


def mascarar(texto):
    """Números longos (ids de chat, de mensagem) viram #."""
    return re.sub(r"-?\d{5,}", "#", str(texto or ""))


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(quando):
    return quando.strftime("%Y-%m-%d %H:%M:%S")


# --- Erros registrados ---

def modelos_de_erro():
    """Cada registrar_erro_json do código, para ligar a linha do erros_logs ao lugar que a gravou."""
    def eh_registro(n):
        nome = getattr(n.func, "id", None) or getattr(n.func, "attr", None)
        return "erro" if nome == "registrar_erro_json" else None
    return inventario.modelos_de_chamadas(eh_registro)


def lugar_do_erro(erro, modelos):
    """(arquivo:linha, texto fixo) de quem gravou o erro, ou None."""
    for regex, onde, texto, *_ in modelos:
        if regex.match(erro or ""):
            return onde, texto
    return None


def erros_registrados(agora=None):
    """
    Os erros_logs das últimas 24 h agrupados por origem, lugar do código e tipo da
    exceção: [{origem, lugar, texto, tipo, qtd, ultimo, novo}], o mais frequente primeiro.
    """
    agora = _agora(agora)
    desde, antes = agora - timedelta(hours=24), agora - timedelta(hours=24, days=DIAS_PARA_NOVO)
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT timestamp, origem, erro, rastro_codigo FROM erros_logs WHERE timestamp >= ?",
                (_momento(antes),)).fetchall()
    except sqlite3.OperationalError:
        return []
    modelos = modelos_de_erro()
    grupos = {}
    for quando, origem, erro, rastro in linhas:
        if origem in ORIGENS_A_PARTE:
            continue
        lugar = lugar_do_erro(erro, modelos)
        onde, tipo = inventario.classificar_erro(erro, rastro)
        lugar, texto = lugar or ("(sem lugar no código)", mascarar(onde))
        grupo = grupos.setdefault((mascarar(origem), lugar, texto, tipo), {"qtd": 0, "ultimo": "", "antes": 0})
        if (quando or "") >= _momento(desde):
            grupo["qtd"] += 1
            grupo["ultimo"] = max(grupo["ultimo"], quando or "")
        else:
            grupo["antes"] += 1
    saida = [{"origem": origem, "lugar": lugar, "texto": texto, "tipo": tipo, "qtd": g["qtd"],
              "ultimo": g["ultimo"][11:16], "novo": not g["antes"]}
             for (origem, lugar, texto, tipo), g in grupos.items() if g["qtd"]]
    return sorted(saida, key=lambda e: -e["qtd"])


# --- Log de cada robô ---

# A rodada do robô da Shopee Vídeo e as vezes do curso (a gravação e o ajudante que lê as
# gravações) rodam cada vez numa unidade própria do systemd (painel_shopee_video, cursos_robo):
# o log delas é lido pelo nome no journal, não pelo serviço.
LOGS_POR_NOME = ("robo_shopee_video", cursos_robo.NOME_DA_NOITE_NO_LOG, cursos_robo.NOME_DO_AJUDANTE_NO_LOG)
# As unidades de nome fixo, as do curso: os eventos do systemd delas mostram a vez que saiu com
# falha sem o registro do fim (a de 05:12 de 11/12/2026 parou no meio de uma aula, e nada no
# checkup dizia por quê).
UNIDADES_DOS_LOGS = {cursos_robo.NOME_DA_NOITE_NO_LOG: cursos_robo.UNIDADE_DA_NOITE,
                     cursos_robo.NOME_DO_AJUDANTE_NO_LOG: cursos_robo.UNIDADE_DO_AJUDANTE}


def _desde(desde=None):
    """O começo da leitura do journal: as últimas 24 h ou, com `desde` (epoch), a partir dele, sem passar de 24 h."""
    if desde is None:
        return "24 hours ago"
    return f"@{int(max(desde, time.time() - 24 * 3600))}"


def ler_journal(servico, desde=None):
    filtro = ["-t", servico] if servico in LOGS_POR_NOME else ["-u", f"{servico}.service"]
    r = subprocess.run(["sudo", "-n", "journalctl", *filtro, "--since", _desde(desde),
                        "-o", "cat", "-q"], capture_output=True, text=True, timeout=180)
    if r.returncode and not r.stdout:
        # Sem acesso ao journal não é o mesmo que um dia sem log.
        raise PermissionError(f"journalctl saiu com {r.returncode}")
    return [linha for linha in r.stdout.splitlines() if linha.strip()]


# O que o systemd anotou de cada robô, com a hora: diz se uma parada foi o robô caindo
# sozinho (o systemd o reinicia) ou o robô que demorou a parar num reinício (deploy) e foi
# morto. Só as palavras fixas do systemd, nunca o texto do robô.
REINICIO_AUTOMATICO = "reinício automático"
MORTO_AO_PARAR = "não parou no tempo e foi morto"
TERMINOU_COM_FALHA = "terminou com falha"
SAIU = "o processo saiu"
EVENTOS_DO_SYSTEMD = (
    (re.compile(r"Scheduled restart job"), REINICIO_AUTOMATICO),
    (re.compile(r"State 'stop-sigterm' timed out"), MORTO_AO_PARAR),
    (re.compile(r"Main process exited, code=(\w+), status=(\w+)/(\w+)"), SAIU + " ({0}, {2})"),
    (re.compile(r"Failed with result '([\w-]+)'"), TERMINOU_COM_FALHA + " ({0})"),
)
# A saída normal de uma parada pedida (deploy, painel) não conta.
SAIDAS_NORMAIS = {"SUCCESS", "TERM"}
# A vez do curso só acaba sozinha: nenhum código a para por um sinal (o deploy, não; ela para entre as aulas pelo
# código novo). A que sai pelo TERM foi parada de fora, no meio de uma aula.
SAIDAS_NORMAIS_DO_CURSO = {"SUCCESS"}


def eventos_do_systemd(linhas, normais=SAIDAS_NORMAIS):
    """
    [(HH:MM, evento)] das linhas do journal em short-iso que o systemd escreveu sobre o robô. normais: as saídas do
    processo que não contam (SAIDAS_NORMAIS; nas vezes do curso, SAIDAS_NORMAIS_DO_CURSO).
    """
    eventos = []
    for linha in linhas:
        if " systemd[1]: " not in linha:
            continue
        mensagem = linha.split(" systemd[1]: ", 1)[1]
        for padrao, texto in EVENTOS_DO_SYSTEMD:
            achado = padrao.search(mensagem)
            if not achado:
                continue
            if texto.startswith(SAIU) and achado.group(3) in normais:
                break
            eventos.append((linha[11:16], texto.format(*achado.groups())))
            break
    return eventos


def ler_eventos_do_systemd(servico, normais=SAIDAS_NORMAIS, desde=None):
    """Os eventos do systemd do serviço nas últimas 24 h (ou desde `desde`, epoch), na hora de Brasília."""
    r = subprocess.run(["sudo", "-n", "journalctl", "-u", f"{servico}.service", "--since", _desde(desde),
                        "-o", "short-iso", "-q"], capture_output=True, text=True, timeout=180,
                       env={**os.environ, "TZ": "America/Sao_Paulo"})
    return eventos_do_systemd(r.stdout.splitlines(), normais)


# As rodadas do robô e as vezes do curso são um processo novo a cada vez, com o código que está no disco ao começar: o
# log delas, lido pelo nome, não tem o "Started" do systemd, e o "último início" delas é a chegada do código de agora
# (o arquivo .py do projeto que o deploy mudou por último). O rastro e a saída no meio de antes dela são de um código
# que já mudou: a queda da vez do curso das 02:27 de 12/12/2026, corrigida às 08:51 (PR #770), ainda virava ponto de
# atenção no checkup das 22:45, como se fosse depois do último início.
COM_O_CODIGO_DE_AGORA = "com o código de agora"
DEPOIS_DO_ULTIMO_INICIO = "depois do último início"


def chegada_do_codigo(pasta=None):
    """A hora (epoch) em que o código de agora chegou ao disco: o .py do projeto mudado por último."""
    pasta = pasta or os.path.dirname(os.path.abspath(__file__))
    return max((os.path.getmtime(os.path.join(pasta, nome)) for nome in os.listdir(pasta) if nome.endswith(".py")),
               default=0.0)


def depois_do_codigo(servico, desde):
    """
    O que um log lido pelo nome trouxe desde a chegada do código de agora (no máximo 24 h): {"rastros",
    "rastros_por_lugar"} e, nas unidades de nome fixo, "eventos" (os do systemd, como em ler_eventos_do_systemd).
    None sem acesso ao journal.
    """
    try:
        linhas = ler_journal(servico, desde=desde)
        depois = {"rastros": sum(1 for l in linhas if l.startswith("Traceback (most recent call last)")),
                  "rastros_por_lugar": rastros_do_log(linhas)}
        if servico in UNIDADES_DOS_LOGS:
            depois["eventos"] = ler_eventos_do_systemd(UNIDADES_DOS_LOGS[servico], SAIDAS_NORMAIS_DO_CURSO,
                                                       desde=desde)
        return depois
    except Exception:
        return None


def inicios_de_hoje(linhas):
    """Os minutos do dia em que o systemd ligou o robô (deploy, reinício), das linhas em short-iso."""
    return [_minutos(linha[11:16]) for linha in linhas
            if " systemd[1]: " in linha and linha.split(" systemd[1]: ", 1)[1].startswith("Started ")]


def ler_inicios_de_hoje(servico):
    """
    Quando o systemd ligou o serviço hoje, na hora de Brasília: o bot_mestre refaz a grade das
    rotinas ao ligar. [] sem acesso ao journal.
    """
    try:
        r = subprocess.run(["sudo", "-n", "journalctl", "-u", f"{servico}.service", "--since", "today",
                            "-o", "short-iso", "-q"], capture_output=True, text=True, timeout=180,
                           env={**os.environ, "TZ": "America/Sao_Paulo"})
    except (OSError, subprocess.SubprocessError):
        return []
    return inicios_de_hoje(r.stdout.splitlines())


def _lugar_do_quadro(caminho, linha, funcao):
    """O quadro do rastro como arquivo:linha (função); de biblioteca, o caminho dentro dela."""
    if "site-packages/" in caminho:
        return f"{caminho.split('site-packages/', 1)[1]}:{linha}"
    return f"{os.path.basename(caminho)}:{linha} ({funcao})"


def _eh_do_projeto(caminho):
    return caminho.endswith(".py") and "site-packages/" not in caminho and not caminho.startswith("/usr/")


def rastros_do_log(linhas):
    """
    Os rastros de erro do log agrupados pelo tipo da exceção e pelo último lugar do
    código do projeto por onde passaram (ou, sem nenhum, o último da biblioteca):
    [(tipo, lugar, quantidade)], o mais frequente primeiro. A mensagem da exceção,
    que pode ter dados, não sai.
    """
    grupos, i = {}, 0
    while i < len(linhas):
        if not linhas[i].startswith("Traceback (most recent call last)"):
            i += 1
            continue
        do_projeto = de_biblioteca = None
        i += 1
        while i < len(linhas) and linhas[i][:1] in (" ", "\t"):
            quadro = re.match(r'\s+File "([^"]+)", line (\d+), in (\S+)', linhas[i])
            if quadro:
                caminho, linha, funcao = quadro.groups()
                lugar = _lugar_do_quadro(caminho, linha, funcao)
                if _eh_do_projeto(caminho):
                    do_projeto = lugar
                else:
                    de_biblioteca = lugar
            i += 1
        tipo = re.match(r"([A-Za-z_][\w.]*)", linhas[i].strip()) if i < len(linhas) else None
        chave = (tipo.group(1) if tipo else "?", do_projeto or de_biblioteca or "?")
        grupos[chave] = grupos.get(chave, 0) + 1
    return sorted(((tipo, lugar, qtd) for (tipo, lugar), qtd in grupos.items()), key=lambda r: -r[2])


def resumo_do_log(linhas, modelos):
    """
    O que o log de um robô diz das últimas 24 h, só em números e lugares do código:
    inícios, quedas (o systemd reiniciou sozinho), rastros de erro, avisos e erros
    por lugar do código.
    """
    nivel_de = {onde: nivel for _r, onde, _t, _f, _i, nivel in modelos}
    ranking, _sem_modelo = inventario.perfil_do_log(linhas, modelos)
    problemas = [(onde, texto, nivel_de.get(onde), qtd) for (onde, texto), qtd in ranking
                 if nivel_de.get(onde) in ("warning", "error", "exception", "critical")]
    # O log sai sem hora (-o cat): o último "Started" separa o que veio depois do último
    # início (deploy ou reinício). Um erro que o código novo corrigiu fica só antes dele.
    inicios = [i for i, l in enumerate(linhas) if l.startswith("Started ")]
    depois = linhas[inicios[-1] + 1:] if inicios else linhas
    return {
        "inicios": len(inicios),
        # Queda é o reinício que o systemd fez sozinho; o "Failed with result" também sai quando
        # o deploy mata o robô que demorou a parar (eventos_do_systemd mostra qual foi).
        "quedas": sum(1 for l in linhas if "Scheduled restart job" in l),
        "rastros": sum(1 for l in linhas if l.startswith("Traceback (most recent call last)")),
        "rastros_por_lugar": rastros_do_log(linhas),
        "rastros_depois": sum(1 for l in depois if l.startswith("Traceback (most recent call last)")),
        "rastros_depois_por_lugar": rastros_do_log(depois),
        "avisos": sum(qtd for _o, _t, nivel, qtd in problemas if nivel == "warning"),
        "erros": sum(qtd for _o, _t, nivel, qtd in problemas if nivel != "warning"),
        "problemas": problemas,
    }


# --- Processos dos robôs ---

def processos_do_dia(agora=None):
    """
    O registro dos processos das últimas 24 h por robô e processo: acertos, falhas,
    neutros, cada resultado com o detalhe (textos fixos do código) e a hora da última falha
    ("ultima_falha", HH:MM), para ver se ela continuou depois de uma correção.
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    processos = {}
    for robo, processo, resultado, detalhe, ok, qtd in registro_processos.contagem(desde):
        p = processos.setdefault((robo, processo), {"ok": 0, "falhas": 0, "neutros": 0, "resultados": []})
        p["ok" if ok == 1 else "falhas" if ok == 0 else "neutros"] += qtd
        p["resultados"].append((resultado, detalhe, ok, qtd))
    for chave, momento in registro_processos.ultimas_falhas(desde).items():
        if chave in processos and momento:
            processos[chave]["ultima_falha"] = momento[11:16]
    return processos


def _a_ultima_falha(p, antes=" (", depois=")"):
    """A hora da última falha do processo nas 24 h ("a última às HH:MM", entre antes e depois); vazio sem ela."""
    return f"{antes}a última às {p['ultima_falha']}{depois}" if p.get("ultima_falha") else ""


def vezes_paradas_pelo_codigo_novo(agora=None):
    """
    As vezes do curso que pararam pelo código trocado no disco (o deploy, cursos_robo.CODIGO_NOVO) nas últimas 24 h,
    com os minutos até a vez seguinte ligar: a seguinte devia começar logo, pelo painel, a cada minuto, e a aula
    seguinte à parada de 30/11/2026 só foi guardada 29 min depois. [(HH:MM da parada, minutos ou None sem a seguinte)].
    """
    return vezes_paradas_por(cursos_robo.CODIGO_NOVO, agora)


def vezes_paradas_por(motivo, agora=None):
    """
    As vezes do curso que pararam por esse motivo nas últimas 24 h, com os minutos até a vez seguinte ligar: também as
    paradas entre as aulas para a Saúde do Vídeo do dia (cursos_robo.ENTRE_AS_AULAS, P348 2), em que a seguinte liga
    depois da leitura. [(HH:MM da parada, minutos ou None sem a seguinte)].
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_NOITE, desde)
    parada = "parou: " + motivo
    vezes = []
    for indice, (momento, _processo, resultado, detalhe, _origem) in enumerate(linhas):
        if resultado != "concluída" or parada not in (detalhe or ""):
            continue
        seguinte = next((linha[0] for linha in linhas[indice + 1:] if linha[2] == "ligada"), None)
        minutos = None
        if seguinte:
            antes, depois = (datetime.strptime(m, "%Y-%m-%d %H:%M:%S") for m in (momento, seguinte))
            minutos = round((depois - antes).total_seconds() / 60)
        vezes.append((momento[11:16], minutos))
    return vezes


# --- Metas: o que cada job devia fazer em 24 h ---
# Pedido do Rafael (P12, DECISOES.md, Monitor, deploy e servidor): cada atividade diz o
# que devia fazer no dia, e o checkup compara com o que o registro de processos anotou.
# (robô, processo): (execuções esperadas em 24 h, o mínimo que não cobra). Os de hora em
# hora têm folga para um reinício no minuto do job.
METAS = {
    ("bot_mestre", "monitor de saúde"): (24, 21),
    ("bot_mestre", "graves: robôs fora do ar"): (24, 21),
    ("bot_mestre", "botão de ofertas"): (24, 21),
    ("bot_mestre", "financeiro (API da Shopee)"): (24, 21),
    ("bot_mestre", "faxina do disco"): (4, 3),
    ("bot_mestre", "faxina da lixeira"): (1, 1),
    ("bot_mestre", "métricas do dia"): (1, 1),
    ("bot_mestre", "fechamento do dia dos parceiros"): (1, 1),
    ("bot_mestre", "financeiro: varredura dos pendentes"): (1, 1),
    ("bot_mestre", "conferência diária dos grupos"): (1, 1),
    ("bot_mestre", "backup diário"): (1, 1),
    ("bot_mestre", "cópia do backup fora do servidor"): (1, 1),
    ("divulgacao", "registro dos administradores"): (1, 1),
    ("divulgacao", "faxina do Acervo Viral"): (4, 3),
    ("divulgacao", "faxina do tópico do Baixador"): (144, 100),
    ("shopee_video", "resumo das 22h"): (1, 1),
    ("shopee_video", "descurtir tudo (4h)"): (1, 1),
    ("shopee_video", "descurtir em Meus Favoritos (comprador)"): (1, 1),
    ("bot_mestre", "tendência dos vídeos da fonte"): (1, 1),
    ("shopee_video", "reposição: conferência dos anúncios dos posts"): (1, 1),
}
# Os processos que acontecem quando há o que fazer (um pedido, uma postagem, um envio):
# não têm uma quantidade certa por dia e entram na seção dos processos e nas seções de
# cada atividade (filas, rotinas, captura, Shopee Vídeo). O começo do nome basta (os
# processos com o escopo no fim, como "envio (grupos)"). O tests/test_checkup.py barra
# processo novo de robô que não esteja aqui nem em METAS.
SEM_META = {
    ("api_shopee", "busca de ofertas negada"), ("api_shopee", "busca de ofertas: erro de sistema da Shopee"),
    ("autorais", "Correio Público: download"), ("autorais", "captura de parceiro"),
    ("autorais", "captura para o canal"), ("autorais", "repostagem ao grupo"), ("autorais", "checagem da conta"),
    ("baixador", "Shopee pela Apify"), ("baixador", "conferência semanal da Shopee Vídeo"),
    ("baixador", "mensagem sem link"), ("baixador", "pedido "), ("baixador", "parada do robô"), ("bot_mestre", "parada do robô"),
    ("bot_mestre", "canal afiliados: "), ("bot_mestre", "garimpo de ofertas"), ("bot_mestre", "data dupla: "),
    ("bot_mestre", "lembrete de pergunta do Claude"), ("bot_mestre", "lembrete de informação do Claude"),
    ("bot_mestre", "link da isca pedido pelo Claude"), ("bot_mestre", "mudança do Claude: "),
    ("bot_mestre", "propaganda no Grupo Público"), ("bot_mestre", "achadinho: "), ("bot_mestre", "apresentação dos canais"),
    ("bot_mestre", "mensagem fixada dos canais"), ("bot_mestre", "painel do buscador"), ("bot_mestre", "aviso de preço: "),
    ("bot_mestre", "pausa automática"), ("bot_mestre", "Baixador: "), ("bot_mestre", "Shopee: chave da API trocada"),
    ("conta_nova", "conta nova: "), ("divulgacao", "conta nova: "), ("divulgacao", "convite"), ("espiao", "conta nova: "),
    ("carrosseis", "carrossel: "),
    ("curso", "aula do curso"), ("curso", "noite do curso"), ("curso", "tela do celular"),
    ("curso", "ajudante do curso"), ("curso", "celular no curso"), ("curso", "Chrome do celular"),
    ("curso", "regravações depois do curso"), ("curso", "aulas repetidas conferidas"), ("curso", "vídeo do YouTube"),
    ("curso", "páginas das aulas já vistas"), ("curso", "algo novo na plataforma"),
    ("shopee_video", "saúde do dia no curso"), ("shopee_video", "edição do Claude: "), ("shopee_video", "pack: "),
    ("bot_mestre", "relatório semanal de vendas"),
    ("bot_mestre", "postagem "), ("bot_mestre", "rotina "),
    ("divulgacao", "envio ("), ("divulgacao", "verificação semanal do Grupo Público"),
    ("divulgacao", "olhar do Claude"), ("divulgacao", "post sem resposta do Telegram"),
    ("divulgacao", "faxina dos textos: "), ("bot_mestre", "faxina dos textos: "),
    ("espelhador", "captura da rota"), ("espelhador", "envio da rota"),
    ("espelhador", "rota sem permissão no destino"),
    ("espelhador", "vídeo com link na origem da rota"),
    ("espiao", "canais abertos: "), ("espiao", "pack: "), ("espiao", "campeões: "),
    ("espiao", "vídeo do produto pedido"), ("shopee_video", "assistente: vídeo do produto pedido"),
    ("shopee_video", "vídeo do Claude para postar"),
    ("divulgacao", "vídeos não postados"), ("shopee_video", "vídeos não postados: envio"),
    ("espiao", "vídeos não postados: nos grupos"),
    ("espiao", "captura de vídeo"), ("espiao", "vídeo com link no grupo vigiado"), ("espiao", "IA: nome do produto"),
    ("espiao", "números do post"),
    ("espiao", "vídeo sem link no grupo vigiado"), ("espelhador", "vídeo sem link na origem da rota"),
    ("notas", "envio de nota fiscal"),
    ("shopee_video", "anexar o produto"), ("shopee_video", "sinais do app no anexar"),
    ("shopee_video", "nome do produto no vídeo"), ("shopee_video", "cupom do produto"),
    ("shopee_video", "cupom do vídeo: "), ("shopee_video", "mais vendidos: "), ("shopee_video", "campanhas: "),
    ("shopee_video", "ofertas exclusivas: "), ("shopee_video", "cliques do site: "), ("shopee_video", "perfil: "),
    ("shopee_video", "vitrine do afiliado"), ("shopee_video", "vídeos em destaque"), ("shopee_video", "total de vídeos do Perfil"),
    ("shopee_video", "assistente: envio"), ("shopee_video", "assistente: links a mais"),
    ("shopee_video", "assistente: escolha do vídeo"), ("shopee_video", "assistente: horários do dia"),
    ("shopee_video", "comentário: revisão do português"),
    ("shopee_video", "assistente: comentário para colar"), ("shopee_video", PROCESSO_DO_TEMPO_SV),
    ("shopee_video", "grupo dos amigos: "),
    ("shopee_video", "canal afiliados: "),
    ("shopee_video", "conferência da IA (produto × vídeo)"), ("shopee_video", "conferência da IA: o que mudou"),
    ("shopee_video", "conferência da IA: a marca que o anúncio não diz"), ("shopee_video", "conferência da IA: quadros × foto"),
    ("shopee_video", "conferência da IA: o que o Claude disse ser o mesmo"),
    ("shopee_video", "vídeo da fonte: "),
    ("shopee_video", "aviso de punição para recorrer"), ("shopee_video", "punição: "),
    ("shopee_video", "conferir a tela final"),
    ("shopee_video", "curtir o produto"), ("shopee_video", "descurtir no fim do rascunho"),
    ("shopee_video", "feed: "), ("shopee_video", "próprio post: "), ("shopee_video", "post antigo: "),
    ("shopee_video", "notificações (respostas)"), ("shopee_video", "leitura das respostas"),
    ("shopee_video", "fazer agora"),
    ("shopee_video", "link do post"), ("shopee_video", "link do vídeo comentado"),
    ("shopee_video", "leitura da tela"),
    ("shopee_video", "preparo interrompido"),
    ("shopee_video", PROCESSO_DA_RODADA_SV), ("shopee_video", "título da IA"),
    ("shopee_video", "voltar no app"), ("shopee_video", "app travado"), ("shopee_video", "app reaberto"),
    ("shopee_video", "produto de loja de férias"), ("shopee_video", "produto esgotado"), ("shopee_video", "comissão: "),
    ("shopee_video", "edição do vídeo: "), ("shopee_video", "visualizações na grade"),
    ("shopee_video", "vídeos no Perfil"),
    ("shopee_video", "responder comentário"), ("shopee_video", "curtir comentário"),
    ("shopee_video", "enviar comentário"),
    ("shopee_video", "espaços livres: "),
    ("shopee_video", "tempo do rascunho"), ("shopee_video", "ver produtos: "),
    ("shopee_video", "capa no post"), ("shopee_video", "cor da capa no post"), ("shopee_video", "efeitos na edição"),
    ("shopee_video", "outra cor: "), ("shopee_video", "tirar produto no post"),
    ("shopee_video", "preparar 1 agora"), ("shopee_video", "celular: motivo da queda"),
    ("shopee_video", "celular: adb do servidor derrubado à força"), ("shopee_video", "celular: porta fixa"),
    ("shopee_video", "celular: ajudante da depuração"), ("shopee_video", "celular: preparo"),
    ("shopee_video", "celular: versão dos apps"),
    ("shopee_video", "postar agora"),
    ("shopee_video", "horários perdidos na volta"), ("shopee_video", "celular no fim da rodada"),
    ("shopee_video", "horários cobertos pelo assistente"), ("shopee_video", "assistente: postei"),
    ("shopee_video", "assistente: mandar outro"),
    ("shopee_video", "produto do vídeo: "), ("shopee_video", "escolha pelo valor por venda"),
    ("shopee_video", "escolha pela época"),
    ("shopee_video", "editar o rascunho"), ("shopee_video", "refazer o rascunho editado"),
    ("shopee_video", "horário sem rascunho"), ("shopee_video", "plano de hoje refeito"),
    ("shopee_video", "tela do celular"), ("shopee_video", "alerta do celular"),
    ("shopee_video", "vídeo de IA do dia"), ("shopee_video", "amostra do vídeo de IA"),
    ("shopee_video", "rascunho recusado"), ("shopee_video", "aprovação dos rascunhos"),
    ("shopee_video", "curtidas nas notificações"), ("shopee_video", "fixar no perfil"),
    ("shopee_video", "vídeo fixado: "), ("shopee_video", "fixados: "), ("shopee_video", "live: "),
    ("shopee_video", "comentários por dia"),
    ("shopee_video", PROCESSO_SEM_LIMPEZA_SV), ("shopee_video", PROCESSO_SEM_O_CELULAR_SV),
}


def classificado(robo, processo):
    """O processo tem meta (METAS) ou está entre os que acontecem quando há o que fazer (SEM_META)?"""
    return (robo, processo) in METAS or any(r == robo and processo.startswith(p) for r, p in SEM_META)


def metas_do_dia(processos):
    """Para cada job com meta: (robô, processo, esperado, feito, mínimo), pelo registro das últimas 24 h."""
    return [(robo, processo, esperado, sum(processos.get((robo, processo), {}).get(k, 0)
                                           for k in ("ok", "falhas", "neutros")), minimo)
            for (robo, processo), (esperado, minimo) in METAS.items()]


# --- Memória dos pontos de atenção ---
# Pedido do Rafael (P12): cada ponto mostra se é novo, se repete há dias ou se voltou
# depois de resolvido (a correção não funcionou), e o checkup lista o que se resolveu.
# Guarda só a forma do ponto (o texto fixo do código, com os números trocados por #).
DIAS_DA_MEMORIA = 30


def chave_do_ponto(ponto):
    """O ponto sem os números: o mesmo problema em dias diferentes tem a mesma chave."""
    return re.sub(r"\d+(?:[.,:]\d+)*", "#", ponto)


def _criar_tabela_pontos(con):
    con.execute("CREATE TABLE IF NOT EXISTS checkup_pontos (dia TEXT, chave TEXT, PRIMARY KEY (dia, chave))")


def lembrar_pontos(pontos, agora=None):
    """
    Guarda os pontos de hoje (o checkup rodado de novo no mesmo dia troca os de hoje) e
    devolve ({ponto: marca}, resolvidos): a marca é "novo", "há N dias seguidos" ou
    "voltou" (já tinha aparecido e sumido); resolvidos são as chaves do checkup anterior
    que não aparecem hoje.
    """
    agora = _agora(agora)
    hoje = agora.strftime("%Y-%m-%d")
    with db.conexao() as con:
        _criar_tabela_pontos(con)
        historico = con.execute("SELECT dia, chave FROM checkup_pontos WHERE dia < ?", (hoje,)).fetchall()
        con.execute("DELETE FROM checkup_pontos WHERE dia = ? OR dia < ?",
                    (hoje, (agora - timedelta(days=DIAS_DA_MEMORIA)).strftime("%Y-%m-%d")))
        # A linha vazia marca que o checkup rodou no dia, mesmo sem nenhum ponto.
        con.executemany("INSERT OR IGNORE INTO checkup_pontos (dia, chave) VALUES (?, ?)",
                        [(hoje, "")] + [(hoje, chave_do_ponto(p)) for p in pontos])
    dias = sorted({dia for dia, _ in historico}, reverse=True)
    por_dia = defaultdict(set)
    for dia, chave in historico:
        por_dia[dia].add(chave)
    marcas = {}
    for ponto in pontos:
        chave = chave_do_ponto(ponto)
        seguidos = 0
        for dia in dias:
            if chave not in por_dia[dia]:
                break
            seguidos += 1
        if seguidos:
            marcas[ponto] = f"há {seguidos + 1} dias seguidos"
        elif any(chave in chaves for chaves in por_dia.values()):
            marcas[ponto] = "voltou"
        else:
            marcas[ponto] = "novo"
    hoje_chaves = {chave_do_ponto(p) for p in pontos}
    resolvidos = sorted(c for c in por_dia[dias[0]] if c and c not in hoje_chaves) if dias else []
    return marcas, resolvidos


# --- Rotinas e divulgação ---

def _minutos(hora):
    horas, minutos = str(hora).split(":")[:2]
    return int(horas) * 60 + int(minutos)


def _hhmm(minutos):
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def rotinas_do_dia(agora=None, inicios=()):
    """
    As rotinas de texto de hoje por canal, pelo histórico que o bot guarda
    (config_rotina.historico_diario: cada rotina e os horários em que saiu): quantas
    saíram, o menor intervalo, os intervalos curtos, as vezes em que o mesmo assunto
    saiu em seguida, quantas de cada assunto, as que saíram fora da janela do painel e as
    que saíram a mais ou a menos que o configurado (a menos só depois do fim da janela
    daquela rotina e sem pausa). A que
    falta mas foi adiada há pouco (MINUTOS_DA_ADIADA) ainda vai tentar: fica em "adiadas",
    sem cobrar; a de ontem que ficou adiada e não saiu vem em "ontem_sem_sair".
    inicios: os minutos do dia em que o bot_mestre ligou (ler_inicios_de_hoje). Ao ligar,
    ele refaz a grade, e a rotina cuja janela já passou sai logo, para não se perder (P85):
    a que saiu depois do fim da janela com o bot ligado depois dele vem em
    "depois_do_reinicio", sem cobrar.
    """
    agora = _agora(agora)
    config = db.ler_config("config_rotina", {}) or {}
    historico = config.get("historico_diario") or {}
    contagem = historico.get("contagem", {}) if historico.get("data") == agora.strftime("%Y-%m-%d") else {}
    saidas = {canal: [] for canal in rotinas.CANAIS}
    for tipo, horarios in contagem.items():
        # Chave antiga no banco, sem texto no código: não é agendada e nunca saiu de verdade.
        if not rotinas.conhecida(tipo):
            continue
        for hora in horarios if isinstance(horarios, list) else []:
            saidas[rotinas.canal_da_rotina(tipo)].append((_minutos(hora), tipo))
    pausado = {"canal principal": config.get("pausado"), "Viral": config.get("pausado_viral"),
               "Grupo Público": config.get("pausado_publico")}
    # A isca de cupons de um canal sem o link guardado no painel dele não é agendada (P327 2): a que não saiu não conta.
    dados_da_isca = db.ler_config(rotinas.CHAVE_DA_ISCA, {})
    resultado = {}
    for canal, lista in saidas.items():
        lista.sort()
        # O Bom Dia, a Boa Noite e as campanhas saem na hora deles, sem esperar os 10 min da
        # anterior (rotinas.sem_espera): o intervalo antes deles não conta.
        intervalos = [b[0] - a[0] for a, b in zip(lista, lista[1:]) if not rotinas.sem_espera(b[1])]
        # O mesmo assunto em seguida que a regra deixa (sem outro assunto marcado no dia, ou só
        # depois do fim da janela dela) não conta; o bot anota a hora e o porquê de cada um.
        sem_outro = em_seguida_sem_outro(canal, agora)
        pares = [(a, b, next((porque for tipo, minuto, porque in sem_outro
                              if tipo == b[1] and -1 <= minuto - b[0] <= MINUTOS_DA_ANOTACAO), None))
                 for a, b in zip(lista, lista[1:]) if a[1] == b[1]]
        por_assunto = Counter(tipo for _m, tipo in lista)
        fora_da_janela, tipos_fora_da_janela, depois_do_reinicio = [], [], []
        for minuto, tipo in lista:
            if not _fora_da_janela(config.get(tipo), minuto):
                continue
            texto = f"{_hhmm(minuto)} {tipo} (janela {config[tipo]['inicio']}h às {config[tipo]['fim']}h)"
            fim = int(config[tipo]["fim"]) * 60
            reinicio = max((i for i in inicios if fim <= i <= minuto), default=None) if minuto > fim else None
            if reinicio is not None:
                depois_do_reinicio.append(f"{texto}, com o bot ligado às {_hhmm(reinicio)}")
            else:
                fora_da_janela.append(texto)
                tipos_fora_da_janela.append(tipo)
        fora, adiadas, linhas = [], [], {}
        for tipo, regra in config.items():
            if (not isinstance(regra, dict) or "frequencia" not in regra or not rotinas.conhecida(tipo)
                    or rotinas.canal_da_rotina(tipo) != canal
                    or (rotinas.eh_isca(tipo) and not rotinas.link_da_isca(dados_da_isca, tipo))):
                continue
            esperado, feitas = int(regra.get("frequencia") or 0), por_assunto.get(tipo, 0)
            if feitas > esperado:
                fora.append((tipo, feitas, esperado, "a mais"))
            elif feitas < esperado and agora.hour >= int(regra.get("fim", 24)) and not pausado[canal]:
                linhas[tipo] = linha_do_tempo_da_rotina(canal, tipo, agora)
                ultima = linhas[tipo][-1] if linhas[tipo] else None
                if (ultima and ultima[1].startswith("adiada")
                        and 0 <= agora.hour * 60 + agora.minute - _minutos(ultima[0]) < MINUTOS_DA_ADIADA):
                    adiadas.append((tipo, feitas, esperado, ultima[0]))
                else:
                    fora.append((tipo, feitas, esperado, "a menos"))
        resultado[canal] = {
            "linha_do_tempo": {tipo: linhas.get(tipo) or linha_do_tempo_da_rotina(canal, tipo, agora)
                               for tipo in [t for t, *_ in fora] + tipos_fora_da_janela},
            "adiadas": adiadas, "ontem_sem_sair": adiadas_de_ontem(canal, agora),
            "enviadas": len(lista), "menor": min(intervalos) if intervalos else None,
            "curtos": sum(1 for i in intervalos if i < INTERVALO_CURTO_ROTINA),
            "seguidos": sum(1 for _a, _b, deixado in pares if not deixado),
            "seguidos_sem_outro": sum(1 for _a, _b, deixado in pares if deixado),
            "pares_seguidos": [f"{_hhmm(a[0])} {a[1]} → {_hhmm(b[0])} {b[1]}"
                               + (f" ({deixado})" if deixado else "") for a, b, deixado in pares],
            "por_assunto": por_assunto, "fora_do_previsto": fora, "pausado": bool(pausado[canal]),
            "fora_da_janela": fora_da_janela, "tipos_fora_da_janela": tipos_fora_da_janela,
            "depois_do_reinicio": depois_do_reinicio,
        }
    return resultado


def _fora_da_janela(regra, minuto):
    """A rotina saiu (minuto do dia) antes da janela dela no painel ou mais de FOLGA_DA_JANELA min depois?"""
    if not isinstance(regra, dict) or "inicio" not in regra or "fim" not in regra:
        return False
    return minuto < int(regra["inicio"]) * 60 or minuto > int(regra["fim"]) * 60 + FOLGA_DA_JANELA


def adiadas_de_ontem(canal, agora=None):
    """
    As rotinas do canal que ontem ficaram adiadas e não saíram depois: a última linha do
    registro de ontem é uma adiada, e ela não saiu logo depois da meia-noite. O checkup
    das 22:20 vê a rotina ainda adiada; esta conferência, no dia seguinte, diz se saiu.
    [(tipo, HH:MM da última adiada)].
    """
    agora = _agora(agora)
    ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d")
    ultima, logo_depois = {}, set()
    for momento, _p, resultado, detalhe, _o in registro_processos.sequencia(
            "bot_mestre", f"rotina {canal}", f"{ontem} 00:00:00"):
        if momento[:10] == ontem:
            ultima[detalhe] = (momento[11:16], resultado)
        elif momento[11:13] == "00":
            logo_depois.add(detalhe)
    return sorted((tipo, hora) for tipo, (hora, resultado) in ultima.items()
                  if resultado.startswith("adiada") and tipo not in logo_depois)


# A anotação da rotina que sai em seguida vem logo depois da hora que o histórico guarda (antes
# do texto da IA): até estes minutos.
MINUTOS_DA_ANOTACAO = 3


def em_seguida_sem_outro(canal, agora=None):
    """
    As rotinas de hoje no canal que saíram logo depois de outra do mesmo assunto porque não
    havia outro assunto marcado, ou só depois do fim da janela dela (o bot anota; a regra
    deixa): [(tipo, minuto do dia, o porquê, como o bot anotou entre parênteses)].
    """
    desde = _agora(agora).strftime("%Y-%m-%d 00:00:00")
    return [(detalhe, _minutos(momento[11:16]), resultado[resultado.find("(") + 1:resultado.rfind(")")])
            for momento, _p, resultado, detalhe, _o in registro_processos.sequencia("bot_mestre", f"rotina {canal}", desde)
            if resultado in rotinas.EM_SEGUIDA_QUE_A_REGRA_DEIXA]


def linha_do_tempo_da_rotina(canal, tipo, agora=None):
    """
    O que o registro diz da rotina hoje, em ordem: [(HH:MM, resultado)] (enviada, adiada,
    pausada...). Mostra onde se perdeu a que saiu a menos; só horas e textos fixos do código.
    """
    desde = _agora(agora).strftime("%Y-%m-%d 00:00:00")
    return [(momento[11:16], resultado)
            for momento, _p, resultado, detalhe, _o in registro_processos.sequencia("bot_mestre", f"rotina {canal}", desde)
            if detalhe == tipo]


def marcados_da_rotina(tipo, agora=None):
    """
    Os horários da rotina na grade de hoje, em ordem ("HH:MM"): a que passou com o bot reiniciando ganha um novo
    (bot_mestre.horario_da_rotina). Com os inícios do bot, mostra se a que saiu a menos se perdeu num reinício.
    """
    grade = db.ler_config("rotinas_horarios_do_dia", {}) or {}
    if grade.get("data") != _agora(agora).strftime("%Y-%m-%d"):
        return []
    return sorted(str(horario)[11:16] for ident, horario in (grade.get("horarios") or {}).items()
                  if re.fullmatch(rf"job_rotina_{re.escape(tipo)}_\d+", ident))


def divulgacao_do_dia(agora=None):
    """
    Os envios da divulgação nas últimas 24 h, pelo registro dos processos (o grupo vai
    só como apelido): envios, grupos, o menor intervalo no mesmo grupo, os envios ao
    mesmo grupo abaixo do piso, as vezes em que um grupo que recebe mais de um assunto
    recebeu o mesmo em seguida, e o pico de envios em JANELA_DO_PICO min.
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    linhas = registro_processos.sequencia("divulgacao", "envio (", desde, resultado="enviado")
    por_grupo = defaultdict(list)
    for momento, processo, _resultado, _detalhe, origem in linhas:
        por_grupo[origem].append((datetime.strptime(momento, "%Y-%m-%d %H:%M:%S"), processo))
    menor, curtos, seguidos = None, 0, 0
    for envios in por_grupo.values():
        varios_assuntos = len({processo for _m, processo in envios}) > 1
        for (m1, p1), (m2, p2) in zip(envios, envios[1:]):
            intervalo = (m2 - m1).total_seconds() / 60
            menor = intervalo if menor is None else min(menor, intervalo)
            curtos += intervalo < INTERVALO_CURTO_DIVULGACAO
            seguidos += varios_assuntos and p1 == p2
    momentos = sorted(m for envios in por_grupo.values() for m, _p in envios)
    pico, inicio = 0, 0
    for fim, momento in enumerate(momentos):
        while momento - momentos[inicio] > timedelta(minutes=JANELA_DO_PICO):
            inicio += 1
        pico = max(pico, fim - inicio + 1)
    return {"envios": len(linhas), "grupos": len(por_grupo), "menor": menor, "curtos": curtos,
            "seguidos": seguidos, "pico": pico, "por_assunto": Counter(processo for _m, processo, *_ in linhas)}


# As configurações da divulgação, uma por assunto (as chaves do divulgacao_canal.ESCOPOS, que importa o Telethon).
CHAVES_DA_DIVULGACAO = (("principal", "alvos_divulgacao"), ("viral", "alvos_divulgacao_viral"),
                        ("público", "alvos_divulgacao_publico"), ("achadinhos", "alvos_divulgacao_achadinhos"))


def estado_da_divulgacao():
    """
    Por que a divulgação manda ou não manda, por assunto: "ativo, 12 alvo(s), 2 sem acesso", "pausado, 5 alvo(s)" ou
    "nunca configurado". Em 22/12/2026, o checkup mostrava 0 envios por dia havia dois meses, sem dizer por quê. Só
    números.
    """
    sem_acesso = set(alvos_sem_acesso.ler())
    linhas = []
    for nome, chave in CHAVES_DA_DIVULGACAO:
        config = db.ler_config(chave, None)
        if not config:
            linhas.append(f"{nome}: nunca configurado")
            continue
        alvos = [str(alvo) for alvo in config.get("alvos") or []]
        fora = sum(alvo in sem_acesso for alvo in alvos)
        linhas.append(f"{nome}: {'pausado' if config.get('pausado') else 'ativo'}, {len(alvos)} alvo(s)"
                      + (f", {fora} sem acesso" if fora else ""))
    return linhas


# --- Captura por grupo de origem e parceiros ---

def _por_origem(robo, prefixo, agora):
    """(últimas 24 h, as 24 h antes, as 24 h antes dessas): quantos registros por apelido de origem."""
    cortes = [_momento(agora - timedelta(hours=24 * dias)) for dias in (1, 2)]
    dias = (Counter(), Counter(), Counter())
    for momento, _p, _r, _d, origem in registro_processos.sequencia(robo, prefixo, _momento(agora - timedelta(hours=72))):
        dias[0 if momento >= cortes[0] else 1 if momento >= cortes[1] else 2][origem] += 1
    return dias


# O grupo que mandava todo dia e parou com o porquê à vista (checkup de 19/12/2026: o nº 11 e o nº 15 do Espião e o
# nº 22 do Espelhador voltavam como ponto de atenção, e a causa era sempre do grupo). "sem vídeo": o robô viu mensagem
# dele nas últimas 24 h, e outros grupos do mesmo sistema mandaram vídeo (a captura funciona, o grupo só não postou
# vídeo). "quieto": as conversas da conta não têm nada mais novo do que o robô viu dele. Os dois ficam na linha do
# sistema, e o ponto de atenção fica para o que o robô pode ter perdido: a mensagem mais nova nas conversas, o grupo
# fora delas, sem a leitura ou sem a anotação.
SEM_VIDEO = "sem vídeo"
QUIETO = "quieto"
DA_ROTA_PAUSADA = "da rota pausada sem permissão (P384 1)"
FOLGA_DAS_CONVERSAS = timedelta(minutes=10)


def _porque_parou(visto, conversa, outros_com_video, agora):
    """SEM_VIDEO, QUIETO ou None do grupo que mandava todo dia e parou (visto: a última mensagem anotada pelo robô)."""
    if not visto:
        return None
    momento = datetime.strptime(visto, "%Y-%m-%d %H:%M:%S")
    if agora.replace(tzinfo=None) - momento <= timedelta(hours=24):
        # Manda mensagem e não vídeo: só explica com a captura funcionando nos outros grupos.
        return SEM_VIDEO if outros_com_video else None
    if conversa and conversa != NAO_LIDO and (datetime.strptime(conversa, "%Y-%m-%d %H:%M:%S")
                                              <= momento + FOLGA_DAS_CONVERSAS):
        return QUIETO
    return None


def _resumo_das_origens(origens, contagens, ultimas=None, desde=None, sem_link=None, conversas=None, conversas_em=None,
                        agora=None):
    """
    Pela posição na lista do painel (1, 2, 3...): quantas origens, quantas mandaram vídeo nas
    24 h, as que não mandaram, as que pararam (mandaram nas 48 h antes), as que mandavam nos dois
    dias antes e pararam, e os vídeos de cada dia (para ver se o volume caiu). Só as que mandavam
    todo dia viram ponto de atenção: as que postam de vez em quando param e voltam a cada dia
    (checkup de 04/11/2026: 7 por sistema num dia, outras 7 no seguinte). Com as últimas
    mensagens que o motor_userbot anotou ({apelido: momento}, desde o momento desde), também a
    última mensagem (qualquer uma) de cada grupo que parou: "ultima_dos_que_pararam", {posição:
    momento ou None}, None sem a anotação, e "anotacao_desde". Com sem_link (os vídeos sem link
    das últimas 24 h, {apelido: quantos}), "sem_link_dos_que_pararam", {posição: quantos}: o grupo
    que parou ainda manda vídeo, sem o link que o robô reconhece? Com conversas (o que as conversas
    da conta mostram, {apelido: momento da última mensagem do grupo, ou None fora delas}, lidas em
    conversas_em), "conversas_dos_que_pararam", {posição: momento, None ou NAO_LIDO}, e "conversas_em". Com as
    últimas e agora, "porque_parou", {posição: SEM_VIDEO ou QUIETO} dos que mandavam todo dia e pararam com o porquê
    à vista (_porque_parou).
    """
    recente, ontem, anteontem = contagens
    apelidos = [registro_processos.apelido(str(o).lower()) for o in origens]
    pararam = [i + 1 for i, a in enumerate(apelidos) if not recente[a] and (ontem[a] or anteontem[a])]
    todo_dia = [i + 1 for i, a in enumerate(apelidos) if not recente[a] and ontem[a] and anteontem[a]]
    com_video = sum(1 for a in apelidos if recente[a])
    porque = {}
    if ultimas is not None and agora is not None:
        for n in todo_dia:
            motivo = _porque_parou(ultimas.get(apelidos[n - 1]), (conversas or {}).get(apelidos[n - 1], NAO_LIDO),
                                   com_video, agora)
            if motivo:
                porque[n] = motivo
    return {
        "origens": len(apelidos),
        "com_video": com_video,
        "sem_video": [i + 1 for i, a in enumerate(apelidos) if not recente[a]],
        "pararam": pararam,
        "pararam_todo_dia": todo_dia,
        "porque_parou": porque,
        "por_dia": tuple(sum(dia[a] for a in apelidos) for dia in contagens),
        "ultima_dos_que_pararam": ({n: ultimas.get(apelidos[n - 1]) for n in pararam}
                                   if ultimas is not None else None),
        "anotacao_desde": desde if ultimas is not None else None,
        "sem_link_dos_que_pararam": ({n: sem_link[apelidos[n - 1]] for n in pararam}
                                     if sem_link is not None else None),
        "conversas_dos_que_pararam": ({n: conversas.get(apelidos[n - 1], NAO_LIDO) for n in pararam}
                                      if conversas is not None else None),
        "conversas_em": conversas_em if conversas is not None else None,
    }


# A última mensagem de cada grupo vigiado, que o motor_userbot anota (checkup de 06/11/2026): do
# grupo que parou de mandar vídeo, diz se ele continua mandando mensagem (a conta tem acesso e o
# grupo só não postou vídeo com link) ou se nada chegou dele (quieto, ou a conta perdeu o acesso).
CHAVE_DAS_ULTIMAS_MENSAGENS = "origens_ultima_mensagem"
# E o que as conversas da conta mostram de cada grupo vigiado, que o motor_userbot lê ao ligar e de 6 em 6 h
# (motor_userbot.anotar_pelas_conversas, checkup de 03/12/2026): do grupo de que nada chegou, separa o que ficou quieto
# (a última nas conversas é tão velha quanto a anotada), o que postou sem a mensagem chegar ao robô (a das conversas é
# mais nova) e o que saiu das conversas da conta (a conta deixou o grupo ou perdeu o acesso).
PELAS_CONVERSAS = "pelas_conversas"
NAO_LIDO = "não lido"


def _horas_desde(momento, agora):
    return (agora.replace(tzinfo=None) - datetime.strptime(momento, "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600


def _ultima_do_grupo(momento, desde, agora):
    """A última mensagem de um grupo que parou, para o checkup: "há N h", ou nenhuma desde o começo da anotação."""
    if momento:
        return f"há {_horas_desde(momento, agora):.0f} h"
    if desde:
        return f"nenhuma desde {datetime.strptime(desde, '%Y-%m-%d %H:%M:%S'):%d/%m %H:%M}"
    return "nenhuma anotada"


def _pelas_conversas(valor, em, agora):
    """O que as conversas da conta mostram de um grupo que parou: a última mensagem dele, ou que não está nelas."""
    if valor == NAO_LIDO or not em:
        return " (não lido nas conversas da conta)"
    lidas = f"lidas há {_horas_desde(em, agora):.0f} h"
    if valor is None:
        return f" (fora das conversas da conta, {lidas})"
    return f" (nas conversas da conta: última há {_horas_desde(valor, agora):.0f} h, {lidas})"


def _os_de_todo_dia(c):
    """Os que mandavam todo dia e pararam, com o porquê à vista: "nº 11 quieto, nº 15 sem vídeo, nº 22"."""
    porque = c.get("porque_parou", {})
    return ", ".join(f"nº {n}" + (f" {porque[n]}" if n in porque else "") for n in c["pararam_todo_dia"])


def _ultimas_dos_que_pararam(c, agora):
    """As últimas mensagens dos grupos que pararam, "nº 2 há 30 h | nº 5 nenhuma desde 06/11 23:30"."""
    ultimas = c.get("ultima_dos_que_pararam")
    if not ultimas:
        return ""
    sem_link = c.get("sem_link_dos_que_pararam")
    conversas = c.get("conversas_dos_que_pararam")

    def videos_sem_link(n):
        return f" ({sem_link.get(n, 0)} vídeo(s) sem link em 24 h)" if sem_link is not None else ""

    def nas_conversas(n):
        if conversas is None:
            return ""
        return _pelas_conversas(conversas.get(n, NAO_LIDO), c.get("conversas_em"), agora)
    return " | ".join(f"nº {n} {_ultima_do_grupo(ultimas.get(n), c.get('anotacao_desde'), agora)}{videos_sem_link(n)}"
                      f"{nas_conversas(n)}" for n in sorted(ultimas))


def captura_por_origem(agora=None):
    """
    O que chegou de cada grupo vigiado: Espião (vídeo com link em cada alvo), Espelhador
    (em cada origem das rotas, na ordem das rotas) e parceiros (capturas de cada um).
    """
    agora = _agora(agora)
    alvos = (db.ler_config("alvos_espiao", {}) or {}).get("alvos", [])
    anotadas = db.ler_config(CHAVE_DAS_ULTIMAS_MENSAGENS, {}) or {}
    ultimas = {sistema: anotadas.get(sistema, {}) if anotadas else None for sistema in ("espiao", "espelhador")}
    pelas_conversas = anotadas.get(PELAS_CONVERSAS) or {}
    conversas = {sistema: pelas_conversas.get(sistema) if pelas_conversas else None
                 for sistema in ("espiao", "espelhador")}
    origens_das_rotas, das_rotas_pausadas = [], set()
    marcas = rotas_sem_permissao.ler()
    for rota in rotas_espelhador.ler().get("rotas", []):
        da_rota = [str(o) for o in rota.get("origens", [])]
        if "origem" in rota:
            da_rota.append(str(rota["origem"]))
        # A rota pausada sem permissão no destino (P384 1) não captura de propósito: as posições das origens dela.
        if (marcas.get(str(rota.get("destino"))) or {}).get("pausada_em"):
            das_rotas_pausadas.update(range(len(origens_das_rotas) + 1, len(origens_das_rotas) + len(da_rota) + 1))
        origens_das_rotas += da_rota
    parceiros = []
    try:
        with db.conexao() as conexao:
            parceiros = [str(linha[0]) for linha in conexao.execute("SELECT id FROM parceiros ORDER BY id")]
    except sqlite3.OperationalError:
        pass
    espelhador = _resumo_das_origens(origens_das_rotas,
                                     _por_origem("espelhador", "vídeo com link na origem da rota", agora),
                                     ultimas["espelhador"], anotadas.get("desde"),
                                     _por_origem("espelhador", "vídeo sem link na origem da rota", agora)[0],
                                     conversas["espelhador"], pelas_conversas.get("em"), agora)
    # Checkup de 20/12/2026: a rota nº 1 pausou em 19/12 (P384 1), e as origens dela que mandavam todo dia viraram
    # ponto de atenção. A parada é a da pausa, que volta sozinha com a permissão: fica à vista na linha, sem o ponto.
    for n in espelhador["pararam_todo_dia"]:
        if n in das_rotas_pausadas:
            espelhador["porque_parou"][n] = DA_ROTA_PAUSADA
    return {
        "Espião": _resumo_das_origens(alvos, _por_origem("espiao", "vídeo com link no grupo vigiado", agora),
                                      ultimas["espiao"], anotadas.get("desde"),
                                      _por_origem("espiao", "vídeo sem link no grupo vigiado", agora)[0],
                                      conversas["espiao"], pelas_conversas.get("em"), agora),
        "Espelhador": espelhador,
        "Parceiros": _resumo_das_origens(parceiros, _por_origem("autorais", "captura de parceiro", agora)),
    }


# O que o motor_userbot grava no erros_logs quando o Espelhador desiste de postar um vídeo numa rota, na 3ª tentativa
# (motor_userbot.py): o nome da rota entre as aspas e a etapa (um texto fixo do código) entre os parênteses.
DESISTENCIA_DO_ESPELHADOR = re.compile(r"^Espelhador desistiu após 3 tentativas na rota '(.*)' \(([^)]*)\): ")


def rotas_que_nao_postam(agora=None):
    """
    As rotas do Espelhador que desistiram de postar nas últimas 24 h, pela posição na lista de rotas do painel, nunca
    pelo nome: [(nº, vezes, etapa)], da que mais desistiu para a que menos ("fora da lista" para a rota que já saiu do
    painel). Checkup de 26/11/2026: 22 vídeos desistidos com a conta sem permissão de escrever num destino, e o
    registro não dizia qual rota.
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    posicoes = {str(rota.get("nome")): n for n, rota in enumerate(rotas_espelhador.ler().get("rotas", []), 1)}
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute("SELECT erro FROM erros_logs WHERE timestamp >= ? AND origem = ?",
                                     (desde, "motor_userbot.py")).fetchall()
    except sqlite3.OperationalError:
        return []
    contagem = {}
    for (erro,) in linhas:
        achado = DESISTENCIA_DO_ESPELHADOR.match(str(erro or ""))
        if achado:
            chave = (posicoes.get(achado.group(1), "fora da lista"), achado.group(2))
            contagem[chave] = contagem.get(chave, 0) + 1
    return sorted(((n, vezes, etapa) for (n, etapa), vezes in contagem.items()), key=lambda r: (-r[1], str(r[0])))


def linha_das_rotas_que_nao_postam(agora=None):
    """A linha do checkup com as rotas do Espelhador que desistiram de postar (rotas_que_nao_postam); "" sem nenhuma."""
    rotas = rotas_que_nao_postam(agora)
    if not rotas:
        return ""
    return ("   rotas que desistiram de postar em 24 h (pela posição na lista de rotas do painel): "
            + " | ".join(f"{f'nº {n}' if isinstance(n, int) else n} {vezes}x ({etapa})" for n, vezes, etapa in rotas))


def rotas_sem_permissao_no_destino():
    """
    [(nº, desde, pausada_em)] das rotas do Espelhador cujo destino está marcado sem permissão de postar (P384 1),
    pela posição na lista de rotas do painel: as datas (AAAA-MM-DD) da 1ª recusa e da pausa ("" se ainda não pausou).
    """
    marcas = rotas_sem_permissao.ler()
    saida = []
    for n, rota in enumerate(rotas_espelhador.ler().get("rotas", []), 1):
        info = marcas.get(str(rota.get("destino")))
        if info:
            saida.append((n, str(info.get("desde", ""))[:10], str(info.get("pausada_em") or "")[:10]))
    return saida


def linha_das_rotas_sem_permissao():
    """A linha do checkup com as rotas sem permissão no destino (contando os 7 dias ou pausadas); "" sem nenhuma."""
    rotas = rotas_sem_permissao_no_destino()
    if not rotas:
        return ""
    partes = [f"nº {n} pausada desde {pausada} (sem permissão desde {desde})" if pausada
              else f"nº {n} sem permissão desde {desde} (pausa com {rotas_sem_permissao.DIAS_ATE_PAUSAR} dias)"
              for n, desde, pausada in rotas]
    return "   rotas sem permissão no destino (P384 1, pela posição na lista de rotas do painel): " + " | ".join(partes)


def _chave_resolvida(chave, conexao):
    """A chave do link curto trocada pela do produto, quando o espelhador já abriu o link."""
    if not chave or not chave.startswith("curto_"):
        return chave
    try:
        linha = conexao.execute("SELECT chave_final FROM links_resolvidos WHERE codigo_curto = ?",
                                (chave[len("curto_"):],)).fetchone()
    except sqlite3.OperationalError:
        return chave
    return linha[0] if linha and linha[0] else chave


def parceiros_repetidos(agora=None):
    """
    Nos últimos 3 dias: produtos capturados para mais de um parceiro, e produtos de
    parceiro que também saíram pela conta principal (reservados no sorteio do Público
    ou na fila do Viral).
    """
    agora = _agora(agora)
    desde = _momento(agora - timedelta(days=3))
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT parceiro_id, chave_produto FROM fila_parceiros WHERE chave_produto IS NOT NULL "
                "AND chave_produto != '' AND data_captura >= ?", (desde,)).fetchall()
            por_chave = defaultdict(set)
            for parceiro, chave in linhas:
                por_chave[_chave_resolvida(chave, conexao)].add(parceiro)
            da_conta = set()
            try:
                da_conta |= {_chave_resolvida(c, conexao) for (c,) in conexao.execute(
                    "SELECT video_id FROM videos_reservados WHERE parceiro_id = 0 AND data_reserva >= ? "
                    "AND video_id NOT LIKE 'doc_%'", (desde,))}
            except sqlite3.OperationalError:
                pass
            for item in (db.ler_config("fila_clonagem", {}) or {}).get("fila", []):
                if str(item.get("data_captura") or "") >= desde[:10]:
                    da_conta.add(_chave_resolvida(links_shopee.chave_produto(item.get("link_original")), conexao))
    except sqlite3.OperationalError:
        return {"capturas": 0, "entre_parceiros": 0, "com_a_conta": 0}
    return {"capturas": len(linhas),
            "entre_parceiros": sum(1 for parceiros in por_chave.values() if len(parceiros) > 1),
            "com_a_conta": sum(1 for chave in por_chave if chave in da_conta)}


# --- Grupo Público: verificação semanal ---

def verificacao_do_publico(agora=None):
    """
    A última verificação semanal das mensagens do Grupo Público (moderacao_publico.py):
    quando, quantas de membros, suspeitas por regra. Só números. None se nunca rodou.
    """
    dados = db.ler_config("moderacao_publico", {}) or {}
    if not dados.get("quando"):
        return None
    quando = datetime.strptime(dados["quando"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=fuso_horario)
    return {**dados, "horas": (_agora(agora) - quando).total_seconds() / 3600}


# --- Postagens de hoje ---

def _contar(sql, *params):
    try:
        with db.conexao() as conexao:
            return conexao.execute(sql, params).fetchone()[0] or 0
    except sqlite3.OperationalError:
        return None


def _media_da_metrica(chave, hoje):
    """Média de posts por dia nos 7 dias antes de hoje, pelo retrato das 23:50 (historico_metricas)."""
    try:
        with db.conexao() as conexao:
            valores = [v for (v,) in conexao.execute(
                "SELECT valor FROM historico_metricas WHERE chave = ? AND data < ? ORDER BY data DESC LIMIT 7",
                (chave, hoje))]
    except sqlite3.OperationalError:
        return None
    return sum(valores) / len(valores) if valores else None


def _media_da_tabela(tabela, hoje):
    """Média de posts por dia nos 7 dias antes de hoje, pela data_postagem da própria fila."""
    inicio = (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=7)).strftime("%Y-%m-%d")
    total = _contar(f"SELECT COUNT(*) FROM {tabela} WHERE processado = 1 "
                    "AND substr(data_postagem, 1, 10) >= ? AND substr(data_postagem, 1, 10) < ?", inicio, hoje)
    return None if total is None else total / 7


def _depois_da_boa_noite(hoje):
    """
    Os vídeos do canal principal postados hoje depois da Boa Noite (o vídeo só sai entre o Bom
    Dia e a Boa Noite; DECISOES.md, Canal principal): {"boa_noite": a hora dela ou None,
    "depois_da_boa_noite": [(hora do post, tentativas antes dele)]}. Só horas e números.
    """
    rotina = db.ler_config("config_rotina", {}) or {}
    boa_noite = rotina.get("hora_ultimo_boa_noite") if rotina.get("ultimo_boa_noite") == hoje else None
    depois = []
    if boa_noite:
        try:
            with db.conexao() as conexao:
                depois = conexao.execute(
                    "SELECT horario_postagem, COALESCE(tentativas, 0) FROM fila_postagens WHERE status = 'CONCLUIDO' "
                    "AND data_postagem = ? AND horario_postagem > ? ORDER BY horario_postagem",
                    (hoje, boa_noite)).fetchall()
        except sqlite3.OperationalError:
            depois = []
    return {"boa_noite": boa_noite, "depois_da_boa_noite": [(hora, int(vezes or 0)) for hora, vezes in depois]}


def postagens_de_hoje(agora=None):
    """
    Por fila: postados hoje, ainda na fila para hoje, atrasados (horário vencido há mais
    de 30 min, ou dia anterior no canal principal) e a média dos 7 dias anteriores.
    """
    agora = _agora(agora)
    hoje, limite = agora.strftime("%Y-%m-%d"), _momento(agora - ATRASO_TOLERADO)
    filas = {}

    pausa = db.ler_config("pausa_programada", {}) or {}
    filas["Canal principal"] = {
        # Com a pausa programada (à mão ou a da suspensão da Shopee Vídeo), os pendentes esperam a
        # volta, que refaz as datas: o atraso e o dia sem post são o esperado.
        "pausado": (pausa.get("data_retorno") or "sem data") if pausa.get("ativa") else None,
        "postados": _contar("SELECT COUNT(*) FROM fila_postagens WHERE status = 'CONCLUIDO' AND data_postagem = ?", hoje),
        "para_hoje": _contar("SELECT COUNT(*) FROM fila_postagens WHERE status = 'PENDENTE' AND data_alvo = ?", hoje),
        # '2000-01-01' é a marca de "postar já", não um dia atrasado.
        "atrasados": _contar("SELECT COUNT(*) FROM fila_postagens WHERE status = 'PENDENTE' "
                             "AND data_alvo < ? AND data_alvo != '2000-01-01'", hoje),
        "media": _media_da_metrica("posts_dia_principal", hoje),
    }
    filas["Canal principal"].update(_depois_da_boa_noite(hoje))

    fila_viral = (db.ler_config("fila_clonagem", {}) or {}).get("fila", [])
    pendentes = [i for i in fila_viral if not i.get("processado")]
    filas["Viral"] = {
        "postados": sum(1 for i in fila_viral if i.get("processado") and str(i.get("data_postagem")) == hoje),
        "para_hoje": sum(1 for i in pendentes if str(i.get("horario_disparo") or "").startswith(hoje)),
        "atrasados": sum(1 for i in pendentes if i.get("horario_disparo") and i["horario_disparo"] < limite),
        "media": _media_da_metrica("posts_dia_viral", hoje),
    }

    for nome, tabela, metrica in (("Grupo Público", "fila_publico", "posts_dia_publico"),
                                  ("Autorais", "fila_autorais", None),
                                  ("Parceiros", "fila_parceiros", None)):
        filas[nome] = {
            "postados": _contar(f"SELECT COUNT(*) FROM {tabela} WHERE processado = 1 "
                                "AND substr(data_postagem, 1, 10) = ?", hoje),
            "para_hoje": _contar(f"SELECT COUNT(*) FROM {tabela} WHERE processado = 0 AND data_alvo = ?", hoje),
            "atrasados": _contar(f"SELECT COUNT(*) FROM {tabela} WHERE processado = 0 "
                                 "AND horario_disparo != '' AND horario_disparo < ?", limite),
            "media": _media_da_metrica(metrica, hoje) if metrica else _media_da_tabela(tabela, hoje),
        }
    return filas


# --- Robô da Shopee Vídeo ---

def celular_fora(agora=None):
    """
    O celular do robô sem conexão há mais de CELULAR_FORA_MAXIMO, com a última reconexão falhando
    depois da última vez em que o servidor o viu: (horas, motivo fixo da falha, hora da falha) ou None.
    """
    agora = _agora(agora)
    dados = db.ler_config(CHAVE_CELULAR_SV, {}) or {}
    visto, falha_em = dados.get("visto_em") or "", dados.get("falha_em") or ""
    if not dados.get("pareado_em") or not visto or not falha_em or falha_em <= visto:
        return None
    try:
        fora = agora.replace(tzinfo=None) - datetime.strptime(visto, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    if fora < CELULAR_FORA_MAXIMO:
        return None
    return int(fora.total_seconds() // 3600), dados.get("falha") or "?", falha_em[11:16]


def _faixa_do_painel(config, chaves, padrao):
    """(mínimo, máximo, padrão?) da faixa de posts por dia do painel; sem ela no banco, a padrão."""
    piso, topo = (config.get(chave) for chave in chaves)
    if piso is None or topo is None:
        return (*padrao, True)
    return piso, topo, False


def _rotulo_da_faixa(piso, topo):
    return f"{piso}" if piso == topo else f"{piso} a {topo}"


def linha_das_faixas(robo_sv):
    """
    As faixas de posts por dia do painel (a do robô e a do assistente), com o que fica pelos pontos
    de penalidade (P145) e, quando o plano de hoje foi feito com outra faixa ou outros pontos, com
    quais: só números.
    """
    pontos = robo_sv.get("pontos") or 0
    partes = []
    for nome, (piso, topo, padrao) in (("Rascunhos por Dia do robô", robo_sv["faixa"]),
                                       ("Vídeos por Dia do assistente", robo_sv["faixa_do_assistente"])):
        texto = f"{nome}: {_rotulo_da_faixa(piso, topo)}" + (" (a padrão, nunca mudada no painel)" if padrao else "")
        de, ate, _teto = apelacoes_shopee_video.faixa_pelos_pontos(piso, topo, pontos)
        if (de, ate) != (piso, topo):
            texto += f", pelos pontos {_rotulo_da_faixa(de, ate)}"
        partes.append(texto)
    feito = robo_sv.get("feito_com") or {}
    faixa = feito.get("faixa") or []
    if len(faixa) == 2 and (tuple(faixa) != tuple(robo_sv["faixa"][:2]) or feito.get("pontos") != pontos):
        partes.append(f"o plano de hoje foi feito com a faixa {_rotulo_da_faixa(faixa[0], faixa[1])} e "
                      f"{feito.get('pontos')} ponto(s)")
    return " | ".join(partes)


def saude_no_curso_da_shopee_video(config, agora=None):
    """
    Com o robô parado durante o curso o dia todo (como o robo_shopee_video.pausado_pelo_curso), a Saúde do Vídeo do
    dia, que ele lê de manhã entre uma aula e outra (P348 2): {"lida": "HH:MM" ou "", "tentada": "HH:MM" ou ""} de
    hoje; None fora da pausa do curso.
    """
    motivo = config.get("robo_pausa_motivo") or ""
    if not (cursos_robo.curso_o_dia_todo() and config.get("robo_pausado", True) and motivo != MOTIVO_DA_DESCONEXAO_SV
            and (motivo == cursos_robo.MOTIVO_DA_PAUSA or config.get("pausado_pelo_curso_em"))):
        return None
    estado = db.ler_config(CHAVE_ESTADO_SV, {}) or {}
    hoje = _agora(agora).strftime("%Y-%m-%d")

    def de_hoje(campo):
        momento = estado.get(campo) or ""
        return momento[11:16] if momento.startswith(hoje) else ""
    return {"lida": de_hoje("saude_lida_em"), "tentada": de_hoje("saude_tentada_em")}


def _linha_da_saude_no_curso(saude):
    """A linha da Saúde do Vídeo do dia no curso (P348 2); vazia fora da pausa do curso."""
    if saude is None:
        return ""
    if saude["lida"]:
        return f"Saúde do Vídeo do dia no curso (P348 2): lida às {saude['lida']}"
    if saude["tentada"]:
        return f"Saúde do Vídeo do dia no curso (P348 2): tentada às {saude['tentada']}, sem ler"
    return "Saúde do Vídeo do dia no curso (P348 2): ainda não lida hoje"


# O total de vídeos do Perfil que o robô anota todo dia (a mesma chave do vitrine_shopee_video.CHAVE_DO_TOTAL; o
# tests/test_checkup.py confere). O Rafael mostrou onde o app o diz em 25/12/2026, às 22h29: DECISOES.md, Shopee Vídeo.
CHAVE_DO_TOTAL_SV = "shopee_video_total_de_videos"


def total_de_videos_do_perfil():
    """
    O total de vídeos do Perfil que o app escreve na página da Vitrine do Afiliado, na última leitura e na do dia lido antes
    dela: {"dia", "videos", "antes", "dia_antes", "postados" (os que o robô postou e os que o Rafael postou entre as duas),
    "apagados" (pelo robô, no mesmo tempo), "caiu" (menos vídeos do que antes, fora os que o robô apagou)}; None sem leitura.
    """
    totais = (db.ler_config(CHAVE_DO_TOTAL_SV, {}) or {}).get("dias") or {}
    if not totais:
        return None
    dia = max(totais)
    antes = max((outro for outro in totais if outro < dia), default=None)
    dados = {"dia": dia, "videos": totais[dia]["videos"], "antes": None, "dia_antes": antes, "postados": 0, "apagados": 0,
             "caiu": False}
    if not antes:
        return dados
    de, ate = totais[antes]["em"], totais[dia]["em"]

    def contar(tabela, coluna):
        try:
            with db.conexao() as con:
                return con.execute(f"SELECT COUNT(*) FROM {tabela} WHERE {coluna} > ? AND {coluna} <= ?", (de, ate)).fetchone()[0]
        except sqlite3.OperationalError:
            return 0        # a tabela ainda não existe
    import assistente_shopee_video
    dados.update(antes=totais[antes]["videos"], apagados=contar("shopee_video_punicoes", "apagado_em"),
                 postados=contar("shopee_video_rascunhos", "postado_em")
                 + contar("shopee_video_enviados", assistente_shopee_video.QUANDO_FOI_AO_AR))
    dados["caiu"] = dados["videos"] < dados["antes"] - dados["apagados"]
    return dados


def _dia_curto(dia):
    """"2026-12-25" → "25/12"."""
    return f"{dia[8:10]}/{dia[5:7]}"


def _linha_do_total(total):
    """O total de vídeos do Perfil numa linha do checkup; "" sem leitura."""
    if not total:
        return ""
    linha = f"   total pelo app, na Vitrine do Afiliado: {total['videos']} em {_dia_curto(total['dia'])}"
    if total["antes"] is None:
        return linha
    return linha + (f"; {total['antes']} em {_dia_curto(total['dia_antes'])} ({total['videos'] - total['antes']:+d}); postados que o "
                    f"robô conhece nesse tempo: {total['postados']}; apagados por ele: {total['apagados']}")


def pontos_do_total():
    """O ponto de atenção do total de vídeos do Perfil que caiu sem o robô apagar tudo isso; [] sem a queda."""
    total = total_de_videos_do_perfil()
    if not total or not total["caiu"]:
        return []
    return [f"Vídeos no Perfil: o total caiu de {total['antes']} ({_dia_curto(total['dia_antes'])}) para {total['videos']} "
            f"({_dia_curto(total['dia'])}), e o robô apagou {total['apagados']}: a Shopee tirou algum ou o Rafael apagou"]


def _linhas_do_perfil(agora=None):
    """
    A leitura das visualizações do Perfil (P457 1) no checkup: quantos vídeos, os novos e os mandados ao Rafael achados na
    última, e cada estilo da edição contra os outros, só em %. Vazia sem nenhuma leitura.
    """
    ultima = visualizacoes_shopee_video.ultima_leitura_da_grade()
    if not ultima:
        return []
    import assistente_shopee_video
    linhas = [f"Vídeos no Perfil (P457 1): a última leitura em {ultima['em'][8:10]}/{ultima['em'][5:7]}, às "
              f"{ultima['em'][11:16]}: {ultima['videos']} vídeo(s), {ultima['novos']} novo(s), {ultima['dele']} dos mandados "
              "ao Rafael"]
    produtos = visualizacoes_shopee_video.conta_dos_produtos()
    if produtos:
        linhas.append(f"   com produto na capa (a conta de {produtos['em'][8:10]}/{produtos['em'][5:7]}): "
                      f"{produtos['com']}; sem produto: {produtos['sem']}, {produtos['fixados_sem']} deles fixado(s); "
                      + (f"{produtos['videos']} vídeo(s) no Perfil" if produtos.get("fim")
                         else f"só os {produtos['videos']} mais novos: a leitura não chegou ao último"))
    total = _linha_do_total(total_de_videos_do_perfil())
    if total:
        linhas.append(total)
    desde = (_agora(agora) - timedelta(days=DIAS_DAS_METADES)).strftime("%Y-%m-%d %H:%M:%S")
    for estilo, quantos, idades in visualizacoes_shopee_video.diferencas_por_estilo(
            assistente_shopee_video.vistos_por_estilo(desde)):
        linhas.append(f"   {estilo}: {quantos} vídeo(s)" + "".join(
            f" | com {dias} dia(s): " + (f"{diferenca:+d}% contra os outros estilos" if diferenca is not None
                                         else "sem comparação ainda") for dias, diferenca in idades.items()))
    return linhas


def robo_da_shopee_video(agora=None):
    """Plano de hoje, rascunhos salvos hoje e as tentativas ruins das últimas 24 h (ação, resultado, passo)."""
    agora = _agora(agora)
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    pausado = config.get("robo_pausado", True)
    # A conta de Shopee Vídeo suspensa pela Shopee: o robô espera o fim e não salva nada.
    suspenso = ""
    try:
        fim = datetime.strptime(config.get("robo_suspenso_ate") or "", "%Y-%m-%d %H:%M:%S")
        if agora.replace(tzinfo=None) < fim + FOLGA_DA_SUSPENSAO_SV:
            suspenso = fim.strftime("%d/%m %H:%M")
    except ValueError:
        pass
    plano = db.ler_config(CHAVE_DIA_SV, {}) or {}
    hoje = agora.strftime("%Y-%m-%d")
    horarios = plano.get("horarios", []) if plano.get("data") == hoje else []
    # Os pontos de penalidade da última leitura da Saúde do Vídeo (0 se de antes do trimestre):
    # com 4 ou mais, a escada da P145 diminui os rascunhos do dia.
    pontos = apelacoes_shopee_video.pontos_de_agora(agora=agora)
    faixa = _faixa_do_painel(config, ("robo_limite_min", "robo_limite_max"), FAIXA_PADRAO_DO_ROBO_SV)
    faixa_do_assistente = _faixa_do_painel(config, ("limite_min", "limite_max"), FAIXA_PADRAO_DO_ASSISTENTE_SV)
    vencidos = sum(1 for h in horarios if h <= agora.strftime("%H:%M"))
    # Os que passaram sem tentativa: pulados na pausa do Rafael ou na suspensão, de fora na volta
    # do celular por falta de espaço no resto do dia, ou fechados pelos vídeos que o assistente
    # mandou sem o celular e o Rafael marcou com Postei ✅ (cobertos, P156 1). O checkup não os cobra.
    sem_tentar = int(plano.get("sem_tentar") or 0) if plano.get("data") == hoje else 0
    cobertos = len(plano.get("cobertos") or []) if plano.get("data") == hoje else 0
    # Os horários a mais no lugar dos rascunhos recusados de hoje (P235 1).
    no_lugar = len(plano.get("no_lugar_de_recusados") or []) if plano.get("data") == hoje else 0
    # O horário vencido que espera a edição do Claude do vídeo separado (P434 1 e P443 1) ainda não foi tentado: o
    # checkup não o cobra enquanto ele espera, dentro dos prazos da P434 1.
    esperando_o_claude = 0
    separado = db.ler_config(CHAVE_DO_SEPARADO_SV, {}) or {}
    if (plano.get("data") == hoje and isinstance(separado, dict) and separado.get("ident")
            and edicao_claude.vez(separado["ident"], agora) == edicao_claude.ESPERANDO):
        esperando_o_claude = max(0, vencidos - int(plano.get("feitos") or 0))
    # Pela tabela dos rascunhos, que guarda todos; o histórico das tentativas pode ter
    # começado depois.
    salvos = _contar("SELECT COUNT(*) FROM shopee_video_rascunhos WHERE criado_em >= ? "
                     "AND estado NOT IN ('pulado', 'preparando')", hoje)
    linhas = tentativas_recentes(24, agora)
    ruins = [(acao, resultado, passo, qtd) for acao, resultado, passo, qtd, _p, _u in linhas
             if resultado in RESULTADOS_RUINS]
    atrasados, minutos = aprovados_atrasados(agora)
    postados = aprovados_postados(agora)
    pulados = _contar("SELECT COUNT(*) FROM shopee_video_rascunhos WHERE criado_em >= ? AND estado = 'pulado'", hoje)
    # As punições da Saúde do Vídeo que esperam o recurso do Rafael (apelacoes_shopee_video).
    punicoes = _contar("SELECT COUNT(*) FROM shopee_video_punicoes WHERE situacao = 'pendente'")
    # O que o Espião trouxe do Canal Afiliados para a fila do Viral: o robô e o modo assistente
    # não pegam (o loop; pedido do Rafael, 30/10).
    fila_viral = (db.ler_config("fila_clonagem", {"fila": []}) or {}).get("fila", [])
    do_canal = sum(1 for item in fila_viral if str(item.get("chat_origem")) == pedidos_do_canal.CANAL)
    return {"ativo": not pausado, "suspenso": suspenso, "horarios": len(horarios), "vencidos": vencidos,
            "sem_tentar": sem_tentar, "cobertos": cobertos, "no_lugar": no_lugar, "salvos": salvos or 0,
            "esperando_o_claude": esperando_o_claude,
            "pulados": pulados or 0,
            "ruins": ruins, "linhas": linhas,
            "punicoes": punicoes or 0, "atrasados": atrasados, "minutos_de_atraso": minutos,
            "pontos": pontos, "faixa": faixa, "faixa_do_assistente": faixa_do_assistente,
            "feito_com": plano.get("feito_com") if plano.get("data") == hoje else None,
            "postados": postados, "canal_parados": pedidos_do_canal.parados(ESPERA_DO_CANAL, agora),
            "do_canal_no_viral": do_canal, "celular_fora": celular_fora(agora),
            "saude_no_curso": saude_no_curso_da_shopee_video(config, agora)}


# A medição dos produtos a mais da Shopee Vídeo (P73) conta desde o dia em que eles entraram
# no robô (29/10/2026, PR #285).
INICIO_DOS_PRODUTOS_A_MAIS = "2026-10-29"
# As tentativas do robô por dia (a mesma chave do robo_shopee_video.CHAVE_TENTATIVAS_POR_DIA).
CHAVE_TENTATIVAS_POR_DIA_SV = "shopee_video_tentativas_por_dia"


def produtos_a_mais_da_shopee_video(agora=None):
    """
    A medição dos produtos a mais da Shopee Vídeo (P73), desde INICIO_DOS_PRODUTOS_A_MAIS: os
    rascunhos de link de produto salvos e postados com eles, quantos produtos a mais, as vendas
    do produto do vídeo e dos a mais (a parte dos a mais na comissão em %, nunca o valor), as
    punições de Produto Irrelevante e se estão ligados. Só números.
    """
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT estado, postado_em, itens FROM shopee_video_rascunhos WHERE criado_em >= ? "
                "AND itens IS NOT NULL", (INICIO_DOS_PRODUTOS_A_MAIS,)).fetchall()
    except sqlite3.OperationalError:
        linhas = []
    salvos = com_a_mais = a_mais = 0
    postados = []
    # Em que estado está cada rascunho com produtos a mais (esperando o Rafael, aprovado, recusado...).
    estados_com_a_mais = Counter()
    for estado, postado_em, itens in linhas:
        try:
            itens = json.loads(itens or "[]")
        except ValueError:
            continue
        if estado in ("pulado", "preparando") or not itens:
            continue
        salvos += 1
        quantos = sum(1 for item in itens if item.get("a_mais"))
        com_a_mais += bool(quantos)
        a_mais += quantos
        if quantos:
            estados_com_a_mais[estado] += 1
        if estado == "postado" and postado_em:
            postados.append((postado_em[:10], itens))
    contas = vendas.vendas_dos_produtos_a_mais(db.ler_config("banco_pedidos", {}) or {}, postados,
                                               INICIO_DOS_PRODUTOS_A_MAIS)
    total = contas["do_video"][1] + contas["a_mais"][1]
    punicoes = _contar("SELECT COUNT(*) FROM shopee_video_punicoes WHERE criada >= ? "
                       "AND LOWER(tipo) LIKE '%irrelevante%'", INICIO_DOS_PRODUTOS_A_MAIS)
    # Os rascunhos que não saíram e as verificações, pela contagem por dia (o histórico guarda 3 dias).
    tentativas = Counter()
    for dia, contagem in (db.ler_config(CHAVE_TENTATIVAS_POR_DIA_SV, {}) or {}).items():
        if dia >= INICIO_DOS_PRODUTOS_A_MAIS:
            tentativas.update(contagem)
    return {"ligados": config.get("robo_produtos_a_mais", True),
            "parados": bool(config.get("robo_produtos_a_mais_parados")),
            "salvos": salvos, "com_a_mais": com_a_mais, "a_mais": a_mais, "postados": len(postados),
            "estados_com_a_mais": dict(sorted(estados_com_a_mais.items())),
            "postados_com_a_mais": sum(1 for _dia, itens in postados if any(i.get("a_mais") for i in itens)),
            "vendas_do_video": contas["do_video"][0], "vendas_a_mais": contas["a_mais"][0],
            "parte_a_mais": round(contas["a_mais"][1] * 100 / total) if total else None,
            "punicoes": punicoes or 0,
            "tentativas": {resultado: tentativas[f"rascunho: {resultado}"] for resultado in ("salvo", "pulado",
                                                                                            "parou", "erro")},
            "verificacoes": sum(n for chave, n in tentativas.items() if chave.endswith(": verificação"))}


def linha_das_punicoes_por_post(medicao):
    """
    Quais posts do robô levaram punição, por característica e por fonte (P146 2): só
    contagens (punidos/posts), nunca o título, o produto ou o texto da punição.
    """
    partes = [f"posts do robô {medicao['posts']}, punidos {medicao['punidos']}, "
              f"punições sem post do robô ligado {medicao['fora_do_robo']} "
              f"(sem a tela do vídeo lida {medicao.get('fora_sem_a_tela', 0)})"]
    for nome, com, com_punidos, sem, sem_punidos in medicao["caracteristicas"]:
        if com:
            partes.append(f"{nome}: com {com_punidos}/{com}, sem {sem_punidos}/{sem}")
    if medicao["fontes"]:
        partes.append("fontes: " + ", ".join(f"{fonte} {punidos}/{posts}" for fonte, posts, punidos in medicao["fontes"]))
    return "Punições por tipo de post (P146 2): " + " | ".join(partes)


def _linha_dos_produtos_a_mais(medicao):
    """A linha da medição dos produtos a mais (P73) no checkup."""
    if medicao["ligados"]:
        situacao = "ligados"
    else:
        situacao = "parados por punição de produto" if medicao["parados"] else "desligados no painel"
    parte = f" ({medicao['parte_a_mais']}% da comissão)" if medicao["parte_a_mais"] is not None else ""
    estados = ": " + ", ".join(f"{estado} {n}" for estado, n in medicao.get("estados_com_a_mais", {}).items()) \
        if medicao.get("estados_com_a_mais") else ""
    return (f"Produtos a mais (P73, desde {INICIO_DOS_PRODUTOS_A_MAIS[8:]}/{INICIO_DOS_PRODUTOS_A_MAIS[5:7]}): "
            f"{situacao} | rascunhos de link de produto salvos {medicao['salvos']} (com produtos a mais "
            f"{medicao['com_a_mais']}{estados}; produtos a mais {medicao['a_mais']}) | postados {medicao['postados']} (com "
            f"produtos a mais {medicao['postados_com_a_mais']}) | vendas: {medicao['vendas_do_video']} do produto do "
            f"vídeo, {medicao['vendas_a_mais']} dos produtos a mais{parte} | punições de Produto Irrelevante: "
            f"{medicao['punicoes']} | tentativas de rascunho: "
            + ", ".join(f"{resultado} {n}" for resultado, n in medicao["tentativas"].items())
            + f" | verificações: {medicao['verificacoes']}")


# A medição da capa com chamada (P76): os vídeos postados nestes últimos dias (os mesmos do
# painel, robo_shopee_video.DIAS_DA_COMPARACAO).
DIAS_DA_COMPARACAO_DA_CAPA = 21


def capa_com_chamada_da_shopee_video(agora=None):
    """
    A medição da capa com chamada da Shopee Vídeo (P76): se está ligada (e desde quando), os
    postados com e sem a chamada, os sem a marca da capa e a comparação das visualizações em
    cada idade (visualizacoes_shopee_video.comparar). O checkup só mostra contagens e %.
    """
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    limite = (_agora(agora) - timedelta(days=DIAS_DA_COMPARACAO_DA_CAPA)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, chamada, marca, vistas FROM shopee_video_rascunhos WHERE estado = 'postado' "
                "AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        linhas = []
    videos = []
    for postado_em, chamada, marca, vistas in linhas:
        try:
            vistas = json.loads(vistas or "[]")
        except ValueError:
            vistas = []
        videos.append({"postado_em": postado_em, "chamada": chamada, "marca": marca, "vistas": vistas})
    desde = config.get("capa_com_chamada_desde") or ""
    return {"ligada": bool(config.get("capa_com_chamada")), "desde": desde,
            **visualizacoes_shopee_video.comparar(videos, desde)}


def _linha_da_capa_com_chamada(medicao):
    """A linha da medição da capa com chamada (P76) no checkup: só contagens e a diferença em %."""
    desde = medicao["desde"]
    situacao = (f"ligada desde {desde[8:10]}/{desde[5:7]}" if medicao["ligada"] and desde
                else "ligada" if medicao["ligada"] else "desligada")
    com, sem = medicao["com"], medicao["sem"]
    partes = [f"Capa com chamada (P76): {situacao}",
              f"postados com a marca da capa: com a chamada {com['videos']}, sem {sem['videos']} "
              f"(lidos {com['lidos']} e {sem['lidos']}); sem a marca {medicao['sem_marca']}"]
    for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
        diferenca = visualizacoes_shopee_video.diferenca_em_porcento(medicao, dias)
        comparado = f"a chamada {diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
        partes.append(f"com {dias} dia(s): {comparado} ({com['idades'][dias][0]} com, {sem['idades'][dias][0]} sem)")
    return " | ".join(partes)


def foto_do_comeco_da_shopee_video(agora=None):
    """
    A medição da foto do começo de 1,5 s da Shopee Vídeo (P221 1): os postados nestes últimos dias com a foto de
    1,5 s e com a de 2 s de antes, os sem a marca da capa e a comparação das visualizações em cada idade
    (visualizacoes_shopee_video.comparar_a_foto). O checkup só mostra contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DA_COMPARACAO_DA_CAPA)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, segundos_da_foto, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # A tabela sem a coluna (o robô a cria na rodada seguinte ao deploy): ainda não há o que comparar.
        linhas = []
    videos = []
    for postado_em, segundos, marca, vistas in linhas:
        try:
            vistas = json.loads(vistas or "[]")
        except ValueError:
            vistas = []
        videos.append({"postado_em": postado_em, "segundos_da_foto": segundos or "", "marca": marca,
                       "vistas": vistas})
    return visualizacoes_shopee_video.comparar_a_foto(videos)


def _linha_da_foto_do_comeco(medicao):
    """A linha da medição da foto do começo (P221 1) no checkup: só contagens e a diferença em %."""
    curta, antes = medicao["com"], medicao["sem"]
    nova = (" e ".join(medicao["segundos"]) or "1,5") + " s"
    partes = [f"Foto do começo (P221 1): com {nova} {curta['videos']}, com 2 s {antes['videos']} "
              f"(postados com a marca da capa; lidos {curta['lidos']} e {antes['lidos']})"]
    for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
        diferenca = visualizacoes_shopee_video.diferenca_em_porcento(medicao, dias)
        comparado = f"a de {nova} {diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
        partes.append(f"com {dias} dia(s): {comparado} ({curta['idades'][dias][0]} com {nova}, "
                      f"{antes['idades'][dias][0]} com 2 s)")
    return " | ".join(partes)


def narracao_da_shopee_video(agora=None):
    """
    A medição da narração por voz de IA da Shopee Vídeo (P355 1): os vídeos sem fala postados nestes últimos dias com
    a narração na voz de mulher e os que foram sem ela, na vez da música, e a comparação das visualizações em cada
    idade (visualizacoes_shopee_video.comparar_a_narracao), na janela das três meio a meio (DIAS_DAS_METADES, P391 1).
    O checkup só mostra contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DAS_METADES)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, narracao, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # A tabela sem a coluna (o robô a cria na rodada seguinte ao deploy): ainda não há o que comparar.
        linhas = []
    videos = []
    for postado_em, narracao, marca, vistas in linhas:
        try:
            vistas = json.loads(vistas or "[]")
        except ValueError:
            vistas = []
        videos.append({"postado_em": postado_em, "narracao": narracao or "", "marca": marca, "vistas": vistas})
    return visualizacoes_shopee_video.comparar_a_narracao(videos)


def _linha_da_narracao(medicao):
    """
    A linha da medição da narração por voz de IA (P355 1) no checkup: só contagens, a diferença em % e o
    acompanhamento de quem está na frente (P391 1).
    """
    com, sem = medicao["com"], medicao["sem"]
    partes = [f"Narração por voz de IA (P355 1), nos vídeos sem fala: com a voz {com['videos']}, na vez da música "
              f"{sem['videos']} (postados com a marca da capa; lidos {com['lidos']} e {sem['lidos']})"]
    for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
        diferenca = visualizacoes_shopee_video.diferenca_em_porcento(medicao, dias)
        comparado = f"a voz {diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
        partes.append(f"com {dias} dia(s): {comparado} ({com['idades'][dias][0]} com a voz, "
                      f"{sem['idades'][dias][0]} na vez da música)")
    partes += _acompanhamento(medicao, "narracao")
    return " | ".join(partes)


# Os formatos do vídeo de IA que o checkup mostra pelo nome (as chaves fixas de flow_shopee_video.ESTILOS, conferidas
# no teste): o que não for um deles vai como OUTRO_FORMATO_SV, e nada além deles vai ao log (P269 1).
FORMATOS_DO_VIDEO_DE_IA_SV = ("vendedor", "maos_e_voz", "unboxing", "comedia_16s", "propaganda_tv", "demonstracao",
                              "fala", "inusitado", "comedia")
OUTRO_FORMATO_SV = "outro"
# A propaganda de TV com um dos personagens (P278 1) conta à parte da que mostra só o produto (propaganda_tv), para
# saber se o personagem traz mais visualizações.
PROPAGANDA_COM_PERSONAGEM_SV = "propaganda_tv_personagem"


def formatos_do_video_de_ia_da_shopee_video(agora=None):
    """
    A medição dos formatos do vídeo de IA da Shopee Vídeo (P269 1): os vídeos de IA postados nestes últimos dias, cada
    formato (o "formato" do rascunho, ou o "estilo" nos de antes dele; a propaganda com personagem, P278 1, à
    parte) contra os outros vídeos de IA (visualizacoes_shopee_video.comparar_os_formatos). O checkup só mostra os
    formatos, contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DA_COMPARACAO_DA_CAPA)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, video_ia, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # A tabela sem a coluna (o robô a cria na rodada seguinte ao deploy): ainda não há o que comparar.
        linhas = []
    videos = []
    for postado_em, video_ia, marca, vistas in linhas:
        try:
            dados = json.loads(video_ia or "{}")
            vistas = json.loads(vistas or "[]")
        except ValueError:
            continue
        if not isinstance(dados, dict) or not dados:
            # Os vídeos da fonte ficam de fora: a medição é só entre os vídeos de IA.
            continue
        formato = str(dados.get("formato") or dados.get("estilo") or "")
        if formato not in FORMATOS_DO_VIDEO_DE_IA_SV:
            formato = OUTRO_FORMATO_SV
        elif formato == visualizacoes_shopee_video.FORMATO_DA_PROPAGANDA and dados.get("personagem"):
            formato = PROPAGANDA_COM_PERSONAGEM_SV
        videos.append({"postado_em": postado_em, "marca": marca, "vistas": vistas, "formato": formato})
    return visualizacoes_shopee_video.comparar_os_formatos(videos)


def _linhas_dos_formatos(medicao):
    """
    As linhas da medição dos formatos do vídeo de IA (P269 1) no checkup: o total e, para cada formato, quantos
    postados e lidos e a diferença em % contra os outros vídeos de IA em cada idade. Só formatos, contagens e %.
    """
    _, primeira = medicao[0]
    total = primeira["com"]["videos"] + primeira["sem"]["videos"]
    linhas = [f"Formatos do vídeo de IA (P269 1): {total} vídeo(s) de IA postado(s) com a marca da capa nestes "
              f"{DIAS_DA_COMPARACAO_DA_CAPA} dias"
              + (f" ({primeira['sem_marca']} sem a marca)" if primeira["sem_marca"] else "")
              + "; cada formato contra os outros vídeos de IA"]
    for formato, comparacao in medicao:
        com, sem = comparacao["com"], comparacao["sem"]
        partes = [f"   {formato}: {com['videos']} (lidos {com['lidos']})"]
        for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
            diferenca = visualizacoes_shopee_video.diferenca_em_porcento(comparacao, dias)
            comparado = f"{diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
            partes.append(f"com {dias} dia(s): {comparado} ({com['idades'][dias][0]} contra "
                          f"{sem['idades'][dias][0]})")
        linhas.append(" | ".join(partes))
    return linhas


# --- As três meio a meio da Shopee Vídeo (P391 1) ---
# A frase do começo (P390 1), a narração por voz de IA (P355 1) e o pedido do vídeo de IA em JSON (P387 1) ficam meio
# a meio para sempre, sem vencedor: são jeitos diferentes que podem chegar ao mesmo resultado (o Rafael, 12/12). O
# checkup faz o acompanhamento de quem está na frente, pelas visualizações da maior idade da comparação, e, com
# VIDEOS_DO_ALARME de cada jeito e um deles ALARME_DA_METADE % ou mais abaixo do outro, o alarme vira um ponto de
# atenção, para o Claude levar os números ao Rafael, que decide (nada muda sozinho). A janela é maior que a das outras
# medições porque o robô pausado pelo curso espalha os posts por mais dias.
VIDEOS_DO_ALARME = 10
ALARME_DA_METADE = 30
DIAS_DAS_METADES = 60
# Cada meio a meio: (o nome no ponto de atenção, o jeito do grupo "com", o jeito do grupo "sem"), como a linha diz.
NOMES_DAS_METADES = {
    "abertura": ("frase do começo (P390 1)", "a fórmula", "a de hoje"),
    "narracao": ("narração por voz de IA (P355 1)", "a voz", "a música"),
    "pedido": ("pedido do vídeo de IA (P387 1)", "o JSON", "o jeito de hoje"),
}


def frente_da_metade(medicao):
    """
    O acompanhamento de uma das três meio a meio (P391 1), pelas medianas da maior idade da comparação:
    ("com" ou "sem", o jeito na frente; quantos % o outro fica abaixo dele; quantos vídeos tem o jeito que tem
    menos), ou None sem as duas medianas. No empate, o jeito é None.
    """
    maior = max(visualizacoes_shopee_video.IDADES_DA_COMPARACAO)
    n_com, m_com = medicao["com"]["idades"][maior]
    n_sem, m_sem = medicao["sem"]["idades"][maior]
    if not m_com or not m_sem:
        return None
    if m_com == m_sem:
        return None, 0, min(n_com, n_sem)
    lado, melhor, pior = ("com", m_com, m_sem) if m_com > m_sem else ("sem", m_sem, m_com)
    return lado, round((melhor - pior) * 100 / melhor), min(n_com, n_sem)


def alarme_da_metade(frente):
    """O alarme (P391 1): VIDEOS_DO_ALARME ou mais de cada jeito e o de trás ALARME_DA_METADE % ou mais abaixo."""
    return bool(frente) and frente[0] is not None and frente[2] >= VIDEOS_DO_ALARME and frente[1] >= ALARME_DA_METADE


def _acompanhamento(medicao, chave):
    """
    As partes da linha com o acompanhamento de quem está na frente (P391 1), com os nomes da meio a meio `chave` de
    NOMES_DAS_METADES; sem as duas medianas, nenhuma.
    """
    _nome, nome_com, nome_sem = NOMES_DAS_METADES[chave]
    frente = frente_da_metade(medicao)
    if frente is None:
        return []
    maior = max(visualizacoes_shopee_video.IDADES_DA_COMPARACAO)
    lado, abaixo, menos = frente
    if lado is None:
        texto = f"na frente com {maior} dia(s): empate"
    else:
        melhor, pior = (nome_com, nome_sem) if lado == "com" else (nome_sem, nome_com)
        texto = f"na frente com {maior} dia(s): {melhor} ({pior} {abaixo}% abaixo)"
    if menos >= VIDEOS_DO_ALARME:
        texto += f", com {VIDEOS_DO_ALARME} ou mais de cada"
    partes = [texto]
    if alarme_da_metade(frente):
        partes.append(f"alarme: {ALARME_DA_METADE}% ou mais abaixo (ponto de atenção)")
    return partes


def alarmes_das_metades(agora=None):
    """Os pontos de atenção das três meio a meio (P391 1): só os nomes fixos, contagens e %."""
    medicoes = {"abertura": abertura_da_shopee_video(agora), "narracao": narracao_da_shopee_video(agora),
                "pedido": pedido_do_video_de_ia_da_shopee_video(agora)}
    maior = max(visualizacoes_shopee_video.IDADES_DA_COMPARACAO)
    pontos = []
    for chave, (nome, nome_com, nome_sem) in NOMES_DAS_METADES.items():
        frente = frente_da_metade(medicoes[chave])
        if not alarme_da_metade(frente):
            continue
        lado, abaixo, menos = frente
        melhor, pior = (nome_com, nome_sem) if lado == "com" else (nome_sem, nome_com)
        pontos.append(f"Meio a meio da Shopee Vídeo: {nome}: na frente, {melhor}; {pior} fica {abaixo}% abaixo com "
                      f"{maior} dia(s) ({menos} ou mais vídeos de cada); levar os números ao Rafael, sem mudar nada "
                      "(P391 1)")
    return pontos


def pedido_do_video_de_ia_da_shopee_video(agora=None):
    """
    A medição do pedido em JSON do vídeo de IA da Shopee Vídeo (P387 1): os vídeos de IA postados nestes últimos dias
    com o pedido em JSON e os do jeito de hoje (o "pedido" da coluna video_ia), e a comparação das visualizações em
    cada idade (visualizacoes_shopee_video.comparar_o_pedido). O checkup só mostra contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DAS_METADES)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, video_ia, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # A tabela sem a coluna (o robô a cria na rodada seguinte ao deploy): ainda não há o que comparar.
        linhas = []
    videos = []
    for postado_em, video_ia, marca, vistas in linhas:
        try:
            dados = json.loads(video_ia or "{}")
            vistas = json.loads(vistas or "[]")
        except ValueError:
            continue
        if not isinstance(dados, dict) or dados.get("pedido") not in ("json", "hoje"):
            # Os vídeos da fonte e os de IA de antes da medição ficam de fora.
            continue
        videos.append({"postado_em": postado_em, "pedido": dados["pedido"], "marca": marca, "vistas": vistas})
    return visualizacoes_shopee_video.comparar_o_pedido(videos)


def _linha_do_pedido_em_json(medicao):
    """
    A linha da medição do pedido em JSON (P387 1) no checkup: só contagens, a diferença em % e o acompanhamento de
    quem está na frente (P391 1).
    """
    com, sem = medicao["com"], medicao["sem"]
    partes = [f"Pedido do vídeo de IA em JSON (P387 1): em JSON {com['videos']}, do jeito de hoje {sem['videos']} "
              f"(postados com a marca da capa; lidos {com['lidos']} e {sem['lidos']})"]
    for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
        diferenca = visualizacoes_shopee_video.diferenca_em_porcento(medicao, dias)
        comparado = f"o JSON {diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
        partes.append(f"com {dias} dia(s): {comparado} ({com['idades'][dias][0]} em JSON, "
                      f"{sem['idades'][dias][0]} do jeito de hoje)")
    partes += _acompanhamento(medicao, "pedido")
    return " | ".join(partes)


# A medição da frase do começo nas fórmulas da aula 268 do curso 7 (P390 1): um vídeo da fonte abre com "Achei na
# Shopee" ou "POV: você" e o seguinte com a frase de hoje; o acompanhamento e o alarme são os das três meio a meio
# (P391 1).


def abertura_da_shopee_video(agora=None):
    """
    A medição da frase do começo da Shopee Vídeo (P390 1): os vídeos postados nestes últimos dias com a frase na
    fórmula e com a de hoje (a coluna abertura do rascunho), e a comparação das visualizações em cada idade
    (visualizacoes_shopee_video.comparar_a_abertura). O checkup só mostra contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DAS_METADES)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, abertura, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # A tabela sem a coluna (o robô a cria na rodada seguinte ao deploy): ainda não há o que comparar.
        linhas = []
    videos = []
    for postado_em, abertura, marca, vistas in linhas:
        try:
            vistas = json.loads(vistas or "[]")
        except ValueError:
            vistas = []
        videos.append({"postado_em": postado_em, "abertura": abertura or "", "marca": marca, "vistas": vistas})
    return visualizacoes_shopee_video.comparar_a_abertura(videos)


def horarios_da_shopee_video(agora=None):
    """
    A medição da hora dos posts da Shopee Vídeo (a aula 1 da mentoria em grupo do curso 21, 20/12/2026, só medindo):
    os posts do robô destes últimos dias, a comparação das visualizações de cada parte do dia contra as outras
    (visualizacoes_shopee_video.comparar_os_horarios) e quantos posts por dia nos dias até o último post
    (posts_por_dia). O checkup só mostra contagens e %.
    """
    limite = (_agora(agora) - timedelta(days=DIAS_DAS_METADES)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postado_em, marca, vistas FROM shopee_video_rascunhos "
                "WHERE estado = 'postado' AND postado_em >= ?", (limite,)).fetchall()
    except sqlite3.OperationalError:
        # Sem a tabela (o robô a cria na 1ª rodada): ainda não há post para medir.
        linhas = []
    videos = []
    for postado_em, marca, vistas in linhas:
        try:
            vistas = json.loads(vistas or "[]")
        except ValueError:
            vistas = []
        videos.append({"postado_em": postado_em, "marca": marca, "vistas": vistas})
    return (visualizacoes_shopee_video.comparar_os_horarios(videos),
            visualizacoes_shopee_video.posts_por_dia([v["postado_em"] for v in videos]))


def _linha_dos_horarios(medicao):
    """A linha da hora dos posts: cada parte do dia contra as outras, em % com cada idade, e os posts por dia."""
    horarios, por_dia = medicao
    partes = ["Hora dos posts (aula 1 do curso 21, só medindo)"]
    for nome, comparacao in horarios:
        com = comparacao["com"]
        idades = []
        for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
            diferenca = visualizacoes_shopee_video.diferenca_em_porcento(comparacao, dias)
            idades.append(f"{diferenca:+d}% com {dias} dia(s)" if diferenca is not None
                          else f"sem comparação com {dias} dia(s)")
        partes.append(f"{nome} {com['videos']} post(s), contra as outras: " + ", ".join(idades))
    if por_dia:
        media = f"{por_dia['media']:.1f}".replace(".", ",")
        partes.append(f"posts por dia nos {por_dia['dias']} dias até o último: média {media}, de "
                      f"{por_dia['minimo']} a {por_dia['maximo']}, {por_dia['dias_sem']} dia(s) sem post")
    else:
        partes.append("posts por dia: nenhum post")
    return " | ".join(partes)


def _linha_da_abertura(medicao):
    """
    A linha da medição da frase do começo (P390 1) no checkup: só contagens, a diferença em % e o acompanhamento de
    quem está na frente (P391 1).
    """
    com, sem = medicao["com"], medicao["sem"]
    partes = [f"Frase do começo na fórmula (P390 1): \"Achei na Shopee\" ou \"POV\" {com['videos']}, a de hoje "
              f"{sem['videos']} (postados com a marca da capa; lidos {com['lidos']} e {sem['lidos']})"]
    for dias in visualizacoes_shopee_video.IDADES_DA_COMPARACAO:
        diferenca = visualizacoes_shopee_video.diferenca_em_porcento(medicao, dias)
        comparado = f"a fórmula {diferenca:+d}%" if diferenca is not None else "sem comparação ainda"
        partes.append(f"com {dias} dia(s): {comparado} ({com['idades'][dias][0]} na fórmula, "
                      f"{sem['idades'][dias][0]} com a de hoje)")
    partes += _acompanhamento(medicao, "abertura")
    return " | ".join(partes)


# Os lugares livres do produto e do rosto que a IA deu em cada rascunho (P212 1 e P220 1), para achar por que um
# texto nosso ficou de fora: os nomes da lista dela (os mesmos de edicao_video.LUGARES_DA_IA, conferidos no
# teste), e nada além deles vai ao log.
LUGARES_DA_IA_SV = ("alto_esquerda", "alto_direita", "meio", "esquerda", "direita")
MINIATURA_A_ESQUERDA_SV = "esquerda"


def _so_os_lugares(lista):
    """Os nomes da lista da IA (LUGARES_DA_IA_SV), na ordem; o que não for um deles fica de fora."""
    return [lugar for lugar in lista or () if isinstance(lugar, str) and lugar in LUGARES_DA_IA_SV]


def lugares_da_ia_nos_rascunhos(agora=None):
    """
    Os rascunhos das últimas 24 h em que a IA deu os lugares de cada momento dos nossos textos (P220 1) e, em
    algum momento, o alto do lado dos textos (o oposto ao da miniatura) não estava entre os livres, ou seja, em
    que algum texto pode ter ficado de fora pelo produto ou um rosto: [(HH:MM do rascunho, o alto dos textos,
    os livres no vídeo todo, [(início, fim, os livres no momento)])]. Só os nomes fixos dos lugares e números.
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute("SELECT criado_em, edicao FROM shopee_video_rascunhos WHERE criado_em >= ? "
                                     "AND edicao IS NOT NULL AND edicao != '' ORDER BY criado_em", (desde,)).fetchall()
    except sqlite3.OperationalError:
        linhas = []
    achados = []
    for criado_em, edicao in linhas:
        try:
            guardado = json.loads(edicao or "{}")
        except ValueError:
            continue
        textos = (guardado or {}).get("textos") or {}
        momentos = []
        for item in textos.get("lugares_nos_momentos") or ():
            try:
                momentos.append((float(item[0]), float(item[1]), _so_os_lugares(item[2])))
            except (TypeError, ValueError, IndexError):
                momentos = []
                break
        if not momentos:
            continue
        lado = ((guardado.get("escolhas") or {}).get("miniatura")) or ""
        alto = "alto_direita" if lado == MINIATURA_A_ESQUERDA_SV else "alto_esquerda"
        if all(alto in livres for _inicio, _fim, livres in momentos):
            continue
        achados.append(((criado_em or "")[11:16], alto, _so_os_lugares(textos.get("lugares")), momentos))
    return achados


def _linhas_dos_lugares_da_ia(achados):
    """As linhas dos lugares da IA nos rascunhos com algum texto de fora pelo produto ou um rosto (P220 1)."""
    linhas = [f"Lugares da IA nos rascunhos com o alto ocupado em algum momento (24 h): {len(achados)}"]
    for hora, alto, no_video, momentos in achados:
        nos_momentos = " | ".join(f"{inicio:.1f}-{fim:.1f} s: {', '.join(livres) or 'nenhum'}"
                                  for inicio, fim, livres in momentos)
        linhas.append(f"   {hora} (os textos no {alto}): vídeo todo: {', '.join(no_video) or 'nenhum'} | "
                      f"momentos: {nos_momentos}")
    return linhas


def _janela_do_robo_sv():
    """(início, fim) do Horário do Robô que vale, em horas: o do painel, sem a madrugada do curso (P296 1)."""
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    return cursos_robo.horario_do_robo(config.get("robo_inicio", HORARIO_DO_ROBO_SV[0]),
                                       config.get("robo_fim", HORARIO_DO_ROBO_SV[1]))


def horario_seguinte(previsto, janela):
    """
    O começo do Horário do Robô seguinte, quando o aprovado foi previsto para depois da última rodada do dia (nos
    últimos RODADA_DO_ROBO_SV antes do fim do Horário, a rodada pode não vir), ou None. Esse aprovado sai no começo
    do Horário seguinte, como manda a regra do que não cabe no dia (DECISOES.md, Shopee Vídeo), e a espera da noite
    não é atraso: em 27/11, o aprovado às 23:42, previsto para as 23:52, saiu às 04:23 (a última rodada foi às 23:50),
    e o checkup apontou 270 min de atraso.
    """
    inicio, fim = janela
    minutos = previsto.hour * 60 + previsto.minute
    if inicio <= 0 and fim >= 24:
        return None                         # no Dia Todo, as rodadas seguem pela meia-noite
    if not fim * 60 - RODADA_DO_ROBO_SV.total_seconds() // 60 <= minutos < fim * 60:
        return None
    dia = previsto.date() + timedelta(days=1)
    return datetime(dia.year, dia.month, dia.day, inicio)


def aprovados_postados(agora=None):
    """
    Os aprovados que foram ao ar nas últimas 24 h: [(aprovado HH:MM, previsto HH:MM,
    postado HH:MM, atraso em min, o que o robô fez no meio)]. O atraso é do postado sobre o
    previsto: diz se outra tarefa (um preparo longo segurando o celular, a pausa) atrasou o
    post; no que atrasou mais de ATRASO_DO_APROVADO, o que ele fez no meio (no_meio_do_atraso).
    O previsto para depois da última rodada do dia que saiu no Horário seguinte conta o atraso
    do começo dele (horario_seguinte).
    """
    agora = _agora(agora)
    janela = _janela_do_robo_sv()
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT aprovado_em, postar_em, postado_em FROM shopee_video_rascunhos WHERE estado = 'postado' "
                "AND postado_em >= ? AND postar_em IS NOT NULL ORDER BY postado_em",
                (_momento(agora - timedelta(hours=24)),)).fetchall()
    except sqlite3.OperationalError:
        return []
    postados = []
    for aprovado, previsto, postado in linhas:
        try:
            quando_previsto = datetime.strptime(previsto, "%Y-%m-%d %H:%M:%S")
            quando_postado = datetime.strptime(postado, "%Y-%m-%d %H:%M:%S")
        except (TypeError, ValueError):
            continue
        seguinte = horario_seguinte(quando_previsto, janela)
        no_dia_seguinte = seguinte is not None and quando_postado >= seguinte
        de_onde = seguinte if no_dia_seguinte else quando_previsto
        atraso = int((quando_postado - de_onde).total_seconds() // 60)
        no_meio = (no_meio_do_atraso(_momento(de_onde), postado)
                   if atraso > ATRASO_DO_APROVADO.total_seconds() // 60 else "")
        if no_dia_seguinte:
            no_meio = "; ".join(p for p in (f"saiu no Horário seguinte, das {seguinte:%H:%M}", no_meio) if p)
        postados.append(((aprovado or "")[11:16] or "?", previsto[11:16], postado[11:16], atraso, no_meio))
    return postados


def no_meio_do_atraso(previsto, postado):
    """
    O que o robô fez entre o previsto e o postado de um aprovado atrasado: as tentativas por
    ação, os pedidos do Preparar 1 Agora (09/11: um post saiu 36 min depois, e o checkup não
    dizia o que segurou o celular) e as rodadas que acharam o celular com o explorar (24/11). Só
    ações e contagens; "" sem nada no meio.
    """
    try:
        with db.conexao() as conexao:
            acoes = conexao.execute(
                "SELECT acao, COUNT(*) FROM shopee_video_tentativas WHERE momento >= ? AND momento < ? "
                "GROUP BY acao ORDER BY 2 DESC, 1", (previsto, postado)).fetchall()
    except sqlite3.OperationalError:
        acoes = []
    pedidos = sum(1 for momento, *_ in registro_processos.sequencia("shopee_video", PROCESSO_DO_BOTAO, previsto, "pedido")
                  if momento < postado)
    sem_o_celular = sum(1 for momento, *_ in registro_processos.sequencia("shopee_video", PROCESSO_SEM_O_CELULAR_SV,
                                                                          previsto) if momento < postado)
    partes = [", ".join(f"{acao} {qtd}" for acao, qtd in acoes)] if acoes else []
    if pedidos:
        partes.append(f"Preparar 1 Agora {pedidos}")
    if sem_o_celular:
        partes.append(f"rodada sem o celular (o explorar com ele) {sem_o_celular}")
    return f"no meio: {'; '.join(partes)}" if partes else ""


def tentativas_recentes(horas, agora=None):
    """
    As tentativas ruins e os pulados das últimas `horas`, por ação, resultado e passo, com a
    hora (HH:MM) da primeira e da última vez: diz se o que parou continua depois de uma
    correção. Só frases fixas do código, nunca o produto nem o motivo.
    """
    agora = _agora(agora)
    vistos = RESULTADOS_RUINS + ("pulado",)
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT acao, resultado, passo, COUNT(*), MIN(momento), MAX(momento) FROM shopee_video_tentativas "
                f"WHERE momento >= ? AND resultado IN ({','.join('?' * len(vistos))}) GROUP BY 1, 2, 3 "
                "ORDER BY 4 DESC, 6 DESC",
                (_momento(agora - timedelta(hours=horas)), *vistos)).fetchall()
    except sqlite3.OperationalError:
        return []
    return [(acao, resultado, passo, qtd, (primeiro or "")[11:16], (ultimo or "")[11:16])
            for acao, resultado, passo, qtd, primeiro, ultimo in linhas]


# O vídeo que parou no rascunho por uma falha que não é dele (o "parou") volta nas rodadas seguintes, até
# as tentativas a mais do horário (P182 1 e P216 1, no anexar o produto; a rodada interrompida também). O
# checkup conta, pelo id do vídeo de cada tentativa, quantos voltaram e quantos viraram rascunho; as
# tentativas sem o vídeo (de antes de ele ser anotado) não contam.
HORAS_DOS_QUE_VOLTAM = 24


def videos_que_voltam(agora=None):
    """
    Os vídeos que pararam no rascunho nas últimas HORAS_DOS_QUE_VOLTAM horas, por passo (o da primeira
    parada de cada um): {passo: [parados, voltaram, viraram rascunho, ainda não voltaram]}. Voltou: teve
    outra tentativa do rascunho depois da parada; virou rascunho: uma delas salvou. Só passos e contagens.
    """
    agora = _agora(agora)
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT video, resultado, passo FROM shopee_video_tentativas WHERE acao = 'rascunho' "
                "AND momento >= ? AND COALESCE(video, '') != '' ORDER BY momento, id",
                (_momento(agora - timedelta(hours=HORAS_DOS_QUE_VOLTAM)),)).fetchall()
    except sqlite3.OperationalError:
        return {}
    parada, depois = {}, {}
    for video, resultado, passo in linhas:
        if video in parada:
            depois[video].append(resultado)
        elif resultado == "parou":
            parada[video], depois[video] = passo or "?", []
    por_passo = {}
    for video, passo in parada.items():
        contas = por_passo.setdefault(passo, [0, 0, 0, 0])
        contas[0] += 1
        contas[1] += bool(depois[video])
        contas[2] += "salvo" in depois[video]
        contas[3] += not depois[video]
    return por_passo


def _linhas_dos_que_voltam(por_passo):
    """As linhas de videos_que_voltam: o total e, embaixo, cada passo (o de mais paradas primeiro)."""
    def contas(numeros):
        parados, voltaram, viraram, faltam = numeros
        return f"{parados} | voltaram {voltaram} | viraram rascunho {viraram} | ainda não voltaram {faltam}"
    total = [sum(c[i] for c in por_passo.values()) for i in range(4)]
    linhas = [f"Vídeos que pararam no rascunho e voltam nas rodadas seguintes (P182 1 e P216 1; "
              f"{HORAS_DOS_QUE_VOLTAM} h): " + (contas(total) if por_passo else "nenhum")]
    linhas += [f"   {passo}: {contas(c)}" for passo, c in sorted(por_passo.items(), key=lambda p: (-p[1][0], p[0]))]
    return linhas


def aprovados_atrasados(agora=None):
    """
    Os rascunhos que o Rafael aprovou e passaram da hora de ir ao ar há mais de
    ATRASO_DO_APROVADO: quantos e há quantos minutos está o mais atrasado. O previsto para
    depois da última rodada do dia conta do começo do Horário seguinte (horario_seguinte).
    """
    agora = _agora(agora)
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute(
                "SELECT postar_em FROM shopee_video_rascunhos WHERE estado = 'aprovado' "
                "AND postar_em IS NOT NULL AND postar_em <= ?",
                (_momento(agora - ATRASO_DO_APROVADO),)).fetchall()
    except sqlite3.OperationalError:
        return 0, 0
    if not linhas:
        return 0, 0
    janela, agora_local, atrasos = _janela_do_robo_sv(), agora.replace(tzinfo=None), []
    for (postar_em,) in linhas:
        try:
            previsto = datetime.strptime(postar_em, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            atrasos.append(0)
            continue
        de_onde = horario_seguinte(previsto, janela) or previsto
        if agora_local - de_onde > ATRASO_DO_APROVADO:
            atrasos.append(int((agora_local - de_onde).total_seconds() // 60))
    return len(atrasos), max(atrasos, default=0)


def _linha_da_tentativa(tentativa):
    """Uma linha de tentativas_recentes, com a hora da primeira e da última vez."""
    acao, resultado, passo, qtd, primeiro, ultimo = tentativa
    quando = f"às {ultimo}" if qtd == 1 or primeiro == ultimo else f"de {primeiro} a {ultimo}"
    return f"   {qtd}x {acao} → {resultado} em \"{passo or '?'}\" ({quando})"


# As leituras e a vez do robô que não viram tentativa (a vitrine, os mais vendidos, as campanhas...): a parada delas fica
# só no registro, e a retomada não a via (a vitrine de 19/12/2026, às 08:08, só apareceu nos casos). Os nomes são os
# do robo_shopee_video (o teste confere).
PROCESSOS_FORA_DAS_TENTATIVAS = ("vitrine do afiliado", "mais vendidos: leitura da lista", "mais vendidos: leitura da tendência",
                                 "campanhas: leitura da lista", "ofertas exclusivas: leitura das lojas",
                                 "cliques do site: leitura")


def paradas_fora_das_tentativas(horas, agora=None):
    """
    As paradas e os erros das leituras do robô que não viram tentativa (PROCESSOS_FORA_DAS_TENTATIVAS) nas últimas
    `horas`: [(processo, resultado, quantas, a 1ª HH:MM, a última HH:MM)]. Só os nomes fixos do código, sem o detalhe.
    """
    agora = _agora(agora)
    desde = _momento(agora - timedelta(hours=horas))
    juntas = {}
    for processo in PROCESSOS_FORA_DAS_TENTATIVAS:
        for momento, nome, resultado, _d, _o in registro_processos.sequencia("shopee_video", processo, desde):
            if nome != processo or not (resultado == "parou" or str(resultado).startswith("erro")):
                continue
            quantas, primeira, _ultima = juntas.get((nome, resultado), (0, momento, momento))
            juntas[(nome, resultado)] = (quantas + 1, primeira, momento)
    return [(nome, resultado, quantas, primeira[11:16], ultima[11:16])
            for (nome, resultado), (quantas, primeira, ultima) in juntas.items()]


def linha_do_assistente(agora):
    """
    Os horários que o modo assistente sorteou para hoje e quantos já passaram, para o Claude espalhar os vídeos que ele mesmo
    manda ao Rafael longe destes. Só horas.
    """
    import assistente_shopee_video
    estado = db.ler_config(assistente_shopee_video.CHAVE_DIA, {}) or {}
    if estado.get("data") != assistente_shopee_video.hoje(agora):
        return "Modo assistente, horários de hoje: o plano do dia ainda não saiu"
    return (f"Modo assistente, horários de hoje: {', '.join(estado['horarios']) or 'nenhum'} | já passaram "
            f"{assistente_shopee_video.vencidos(estado, agora)}")


def robo_agora(agora=None):
    """
    As linhas do diagnóstico de hora em hora para a retomada do Claude (a cada 3 h): as
    paradas, os erros e os pulados do robô da Shopee Vídeo nas janelas de 3 h e 12 h, os
    aprovados que passaram da hora de ir ao ar e os postados que esperam a fila do Canal
    Afiliados; os horários do modo assistente de hoje; e as respostas do Rafael às mudanças do
    Claude que ainda esperam (o "volta N", P449 1). Só ações, passos fixos, horas e números.
    Pedido do Rafael: DECISOES.md, Trabalho com o Claude.
    """
    agora = _agora(agora)
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    linhas = [mudancas_rafael.linha_do_diagnostico(), linha_do_assistente(agora)]
    for horas in JANELAS_DA_RETOMADA:
        recentes = tentativas_recentes(horas, agora)
        ruins = sum(qtd for _a, resultado, _p, qtd, *_h in recentes if resultado in RESULTADOS_RUINS)
        pulados = sum(qtd for _a, resultado, _p, qtd, *_h in recentes if resultado == "pulado")
        linhas.append(f"Robô agora, últimas {horas} h: paradas ou erros {ruins} | pulados {pulados}")
        linhas += [_linha_da_tentativa(t) for t in recentes]
        fora = paradas_fora_das_tentativas(horas, agora)
        linhas.append(f"Robô agora, últimas {horas} h: paradas nas leituras (vitrine, mais vendidos, campanhas) "
                      f"{sum(quantas for _p, _r, quantas, *_h in fora)}")
        linhas += [f"   {quantas}x {processo} → {resultado} (das {primeira} às {ultima})"
                   for processo, resultado, quantas, primeira, ultima in fora]
    atrasados, minutos = aprovados_atrasados(agora)
    situacao = "pausada" if config.get("robo_pausado", True) else "ativa"
    linhas.append(f"Aprovados que passaram da hora (mais de {int(ATRASO_DO_APROVADO.total_seconds() // 60)} min): "
                  f"{atrasados}" + (f" (o mais atrasado há {minutos} min)" if atrasados else "")
                  + f" | Postagem: {situacao} | Canal Afiliados, postados esperando a fila há mais de "
                  f"{ESPERA_DO_CANAL} min: {pedidos_do_canal.parados(ESPERA_DO_CANAL, agora)}")
    return linhas


# --- Sobreposições ---

# O que o robô da Shopee Vídeo faz no celular, pelo nome no registro e pela ação da
# tentativa: o que fica de fora é do bot (rodada, assistente, avisos), não do celular.
PROCESSOS_DO_DESCURTIR = ("descurtir tudo (4h)", "descurtir em Meus Favoritos (comprador)")
# As respostas aos comentários dos vídeos do Rafael e o comentário do post antigo saem durante o
# dia (P161 1); o feed se espalha pelo dia todo (P152). O comentário de depois do post vai com o
# post (P148 2).
PROCESSOS_DE_INTERACAO = ("post antigo:",)
# As mensagens nas lives (P266) se espalham pelo dia como o feed e contam como ele.
PROCESSOS_DO_FEED = ("feed:", "live:")
PROCESSOS_DAS_RESPOSTAS = ("notificações (respostas)", "responder comentário")
PROCESSOS_DE_PREPARO = ("curtir o produto", "anexar o produto", "conferência da IA", "conferir a tela final",
                        "título da IA", "produto de loja de férias", "produto esgotado", "descurtir no fim do rascunho",
                        "preparo interrompido", "próprio post:", "nome do produto no vídeo", "cupom do produto")
# O vídeo de IA do dia no Flow (P232 1) usa o celular como um preparo.
ACOES_DE_INTERACAO, ACOES_DE_PREPARO = ("post_antigo",), ("rascunho", "postar", "comentar_post", "refazer", "video_ia")
# Apagar um rascunho recusado não é preparo, mas conta na hora do descurtir. Decisão do Rafael:
# DECISOES.md, Shopee Vídeo.
ACOES_EM_QUALQUER_HORARIO = ("apagar",)
# O rascunho que o Rafael pede no Preparar 1 Agora vale a qualquer hora: o que o robô faz até
# PREPARO_DO_BOTAO depois do pedido (o registro "preparar 1 agora") não é sobreposição. O post
# pedido no Postar Agora 🚀 (P138, o registro "postar agora") e o que ele pede no Fazer Agora ⏩
# (P162 1, o registro "fazer agora": o pedido e a rodada que o faz) também valem a qualquer hora.
PROCESSO_DO_BOTAO = "preparar 1 agora"
PROCESSO_DO_POSTAR_AGORA = "postar agora"
PROCESSO_DO_FAZER_AGORA = "fazer agora"
PREPARO_DO_BOTAO = timedelta(minutes=30)


def _tipo_da_atividade(processo=None, acao=None):
    """
    'descurtir', 'interação' (o comentário do post antigo), 'feed', 'respostas', 'preparo'
    (preparar e postar), 'apagar' (o rascunho recusado) ou None (outra coisa).
    """
    if acao:
        return ("descurtir" if acao == "descurtir" else "interação" if acao in ACOES_DE_INTERACAO
                else "feed" if acao in ("feed", "live") else "respostas" if acao == "responder"
                else "preparo" if acao in ACOES_DE_PREPARO
                else "apagar" if acao in ACOES_EM_QUALQUER_HORARIO else None)
    if processo.startswith(PROCESSOS_DO_DESCURTIR):
        return "descurtir"
    if processo.startswith(PROCESSOS_DE_INTERACAO):
        return "interação"
    if processo.startswith(PROCESSOS_DO_FEED):
        return "feed"
    if processo.startswith(PROCESSOS_DAS_RESPOSTAS):
        return "respostas"
    if processo.startswith(PROCESSOS_DE_PREPARO):
        return "preparo"
    return None


def atividades_do_celular(agora=None):
    """
    O que o robô da Shopee Vídeo fez no celular nas últimas 24 h, em ordem: [(momento,
    tipo, o quê)], pelas tentativas (ação e resultado) e pelo registro dos processos (cada
    passo). Só ações, resultados e nomes fixos do código.
    """
    agora = _agora(agora)
    desde = _momento(agora - timedelta(hours=24))
    atividades = []
    try:
        with db.conexao() as conexao:
            tentativas = conexao.execute("SELECT momento, acao, resultado FROM shopee_video_tentativas "
                                         "WHERE momento >= ?", (desde,)).fetchall()
    except sqlite3.OperationalError:
        tentativas = []
    for momento, acao, resultado in tentativas:
        tipo = _tipo_da_atividade(acao=acao)
        if tipo:
            atividades.append((momento, tipo, f"{acao} → {resultado}"))
    for momento, processo, resultado, _d, _o in registro_processos.sequencia("shopee_video", "", desde):
        tipo = _tipo_da_atividade(processo=processo)
        if tipo:
            atividades.append((momento, tipo, f"{processo} → {resultado}"))
    return sorted(atividades)


def sobreposicoes(agora=None):
    """
    Uma tarefa em cima da outra nas últimas 24 h, para o Claude conferir (pergunta do
    Rafael, 25/10: "a sobreposição pode atrapalhar"). O celular tem uma trava (uma tarefa
    de cada vez); aqui entra o que cai no horário de outra ou fora do horário dela:
    - na hora do descurtir (4h), outra atividade do robô antes de a limpeza acabar: ela é a 1ª
      coisa do dia, e só acabada a hora fica livre (P25 e P161 1);
    - leitura das respostas fora do dia (DURANTE_O_DIA_SV) ou a menos de ESPACO_DAS_RESPOSTAS_SV
      da anterior, e o comentário do post antigo fora do dia (P161 1); o feed se espalha pelo
      dia todo e não conta aqui (P152);
    - rotinas de texto do mesmo canal a menos de INTERVALO_CURTO_ROTINA min uma da outra;
    - os envios do modo assistente (só com o robô pausado: um cobre o outro).
    Só horas, ações e nomes fixos do código.
    """
    agora = _agora(agora)
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    desde = _momento(agora - timedelta(hours=24))
    atividades = atividades_do_celular(agora)
    # O último passo da limpeza na hora dela, em cada dia: o que veio antes dele na hora furou a vez dela.
    fim_da_limpeza = {momento[:10]: momento for momento, tipo, _o in atividades
                      if tipo == "descurtir" and int(momento[11:13]) == HORA_DO_DESCURTIR_SV}
    # Do Preparar 1 Agora vale só o pedido: o próximo vídeo do mesmo pedido é da mesma rodada.
    botao = [datetime.strptime(m, "%Y-%m-%d %H:%M:%S")
             for processo, resultado in ((PROCESSO_DO_BOTAO, "pedido"), (PROCESSO_DO_POSTAR_AGORA, None),
                                         (PROCESSO_DO_FAZER_AGORA, None))
             for m, _p, _r, _d, _o in registro_processos.sequencia("shopee_video", processo, desde, resultado)]

    def pedido_no_botao(momento):
        quando = datetime.strptime(momento, "%Y-%m-%d %H:%M:%S")
        return any(b <= quando <= b + PREPARO_DO_BOTAO for b in botao)

    # A rodada que o bot pôs no celular antes da hora do descurtir e passou dela (o rascunho começado às 03:55 que
    # acaba às 04:01) não furou a vez da limpeza: o robô não escolheu outra coisa na hora, e a limpeza é a 1ª coisa
    # que ele começa nela (P161 1). Vem à parte; a que começa na hora e faz outra coisa antes da limpeza é ponto.
    inicios = [m for m, *_ in registro_processos.sequencia("shopee_video", PROCESSO_DA_RODADA_SV, desde)]

    def da_rodada_de_antes(momento):
        inicio = max((m for m in inicios if m <= momento), default="")
        return (inicio != "" and inicio < f"{momento[:10]} {HORA_DO_DESCURTIR_SV:02d}:00:00"
                and datetime.strptime(momento, "%Y-%m-%d %H:%M:%S")
                - datetime.strptime(inicio, "%Y-%m-%d %H:%M:%S") <= DURACAO_DA_RODADA_SV)

    no_descurtir, pedidos_no_botao, de_antes = [], [], []
    for momento, tipo, o_que in atividades:
        if (int(momento[11:13]) == HORA_DO_DESCURTIR_SV and tipo != "descurtir"
                and momento < fim_da_limpeza.get(momento[:10], "")):
            (pedidos_no_botao if pedido_no_botao(momento) else de_antes if da_rodada_de_antes(momento)
             else no_descurtir).append((momento[11:16], o_que))

    def fora_do_dia(momento):
        return not DURANTE_O_DIA_SV[0] <= int(momento[11:13]) < DURANTE_O_DIA_SV[1]

    leituras = registro_processos.sequencia("shopee_video", PROCESSO_DA_LEITURA_SV, desde)
    leituras_fora = [(momento[11:16], resultado) for momento, _p, resultado, _d, _o in leituras
                     if fora_do_dia(momento) and not pedido_no_botao(momento)]
    leituras_coladas = [(antes[0][11:16], depois[0][11:16]) for antes, depois in zip(leituras, leituras[1:])
                        if antes[0][:10] == depois[0][:10] and not pedido_no_botao(depois[0])
                        and datetime.strptime(depois[0], "%Y-%m-%d %H:%M:%S")
                        - datetime.strptime(antes[0], "%Y-%m-%d %H:%M:%S") < ESPACO_DAS_RESPOSTAS_SV]
    antigo_fora = [(momento[11:16], o_que) for momento, tipo, o_que in atividades
                   if tipo == "interação" and fora_do_dia(momento) and not pedido_no_botao(momento)]
    coladas = {}
    for canal, horarios in rotinas_coladas(agora).items():
        if horarios:
            coladas[canal] = horarios
    assistente = [(momento[11:16], resultado) for momento, _p, resultado, _d, _o in registro_processos.sequencia(
        "shopee_video", "assistente: envio", desde)]
    rodadas, sem_limpeza = rodadas_na_hora_do_descurtir(agora)
    return {"no_descurtir": no_descurtir, "pedidos_no_botao": pedidos_no_botao, "rodadas_no_descurtir": rodadas,
            "sem_limpeza": sem_limpeza, "da_rodada_de_antes": de_antes,
            "leituras_fora": leituras_fora, "leituras_coladas": leituras_coladas, "antigo_fora": antigo_fora,
            "rotinas_coladas": coladas, "assistente": assistente, "na_hora": tempos_do_video_na_hora(desde),
            "robo_ativo": not config.get("robo_pausado", True)}


def tempos_do_video_na_hora(desde):
    """
    [(HH:MM, segundos)] de cada vídeo pedido na hora (o Quero um vídeo 🎬 e o Enviar 1 Agora 📤), do começo do preparo à
    entrega (P447 1, "de 2 a 4 min": assistente_shopee_video.PROCESSO_DO_TEMPO).
    """
    tempos = []
    for momento, _p, _r, detalhe, _o in registro_processos.sequencia("shopee_video", PROCESSO_DO_TEMPO_SV, desde):
        achado = re.match(r"(\d+) s ao todo", detalhe or "")
        if achado:
            tempos.append((momento[11:16], int(achado.group(1))))
    return tempos


def texto_do_video_na_hora(tempos):
    """A linha do checkup com o tempo dos vídeos pedidos na hora."""
    if not tempos:
        return "Vídeo na hora (P447 1, 24 h): nenhum pedido"
    segundos = sorted(s for _hora, s in tempos)
    hora, maior = max(tempos, key=lambda t: t[1])
    return (f"Vídeo na hora (P447 1, 24 h, a meta é de 2 a 4 min): {len(tempos)} pedido(s), metade em até "
            f"{segundos[(len(segundos) - 1) // 2] / 60:.1f} min, o mais demorado em {maior / 60:.1f} min (às {hora})")


def rodadas_na_hora_do_descurtir(agora=None):
    """
    As rodadas do robô que o bot pôs no celular na hora do descurtir, nas últimas 24 h
    ([HH:MM]), e as que não chegaram à limpeza ainda por fazer ([(HH:MM, o porquê)]): com a
    limpeza que não rodou na hora, diz se o robô nem rodou ou o que o segurou.
    """
    desde = _momento(_agora(agora) - timedelta(hours=24))
    rodadas = [momento[11:16] for momento, *_ in registro_processos.sequencia("shopee_video", PROCESSO_DA_RODADA_SV,
                                                                              desde)
               if int(momento[11:13]) == HORA_DO_DESCURTIR_SV]
    sem_limpeza = [(momento[11:16], resultado) for momento, _p, resultado, _d, _o in registro_processos.sequencia(
        "shopee_video", PROCESSO_SEM_LIMPEZA_SV, desde)]
    return rodadas, sem_limpeza


def rotinas_coladas(agora=None):
    """
    As rotinas de texto de hoje que saíram a menos de INTERVALO_CURTO_ROTINA min da
    anterior no mesmo canal: {canal: [(HH:MM, tipo, HH:MM, tipo)]}, pelo histórico do bot. O Bom
    Dia, a Boa Noite e as campanhas não esperam a anterior (rotinas.sem_espera) e não contam.
    """
    agora = _agora(agora)
    config = db.ler_config("config_rotina", {}) or {}
    historico = config.get("historico_diario") or {}
    contagem = historico.get("contagem", {}) if historico.get("data") == agora.strftime("%Y-%m-%d") else {}
    saidas = {canal: [] for canal in rotinas.CANAIS}
    for tipo, horarios in contagem.items():
        if rotinas.conhecida(tipo):
            for hora in horarios if isinstance(horarios, list) else []:
                saidas[rotinas.canal_da_rotina(tipo)].append((_minutos(hora), str(hora)[:5], tipo))
    resultado = {}
    for canal, lista in saidas.items():
        lista.sort()
        resultado[canal] = [(a[1], a[2], b[1], b[2]) for a, b in zip(lista, lista[1:])
                            if b[0] - a[0] < INTERVALO_CURTO_ROTINA and not rotinas.sem_espera(b[2])]
    return resultado


# --- Respostas aos comentários e feed da Shopee Vídeo ---

# Os mesmos de interacoes_shopee_video (o tests/test_checkup.py confere): o limite dos vídeos
# do feed por dia, que não é meta (P10, P151 1 e P152), e o que conta nele (o comentado, o
# enviado sem aparecer e o só curtido).
VIDEOS_NO_FEED_POR_DIA = 5
SO_CURTIDO_NO_FEED = "só curtido"
FEITOS_NO_FEED = ("comentado", "não confirmado", SO_CURTIDO_NO_FEED)
# Também de lá: o comentário do dia num post antigo (P148 2).
POSTS_ANTIGOS_POR_DIA = 1
# Os mesmos do robo_shopee_video (o tests/test_checkup.py confere): as respostas e o post antigo
# saem durante o dia (DURANTE_O_DIA_SV), sem hora marcada; as respostas, LEITURAS_DAS_RESPOSTAS_SV
# vezes por dia, cada leitura a partir do começo da parte dela no dia e a pelo menos
# ESPACO_DAS_RESPOSTAS_SV da anterior, e cada leitura nova fica no registro (PROCESSO_DA_LEITURA_SV,
# P161 1). O robô roda no Horário do Robô (o padrão, HORARIO_DO_ROBO_SV).
DURANTE_O_DIA_SV = (8, 22)
LEITURAS_DAS_RESPOSTAS_SV = 3
ESPACO_DAS_RESPOSTAS_SV = timedelta(hours=3)
PROCESSO_DA_LEITURA_SV = "leitura das respostas"
HORARIO_DO_ROBO_SV = (8, 22)


def leituras_das_notificacoes(agora=None):
    """
    (feitas, esperadas) hoje: as leituras das Notificações para responder (o registro de cada
    leitura nova, P161 1) e quantas já deviam ter saído: uma por parte do dia (DURANTE_O_DIA_SV
    dividido em LEITURAS_DAS_RESPOSTAS_SV partes iguais), cobrada depois que a parte acaba; a parte
    que cai toda fora do Horário do Robô não é cobrada.
    """
    agora = _agora(agora)
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    robo = (int(config.get("robo_inicio", HORARIO_DO_ROBO_SV[0])), int(config.get("robo_fim", HORARIO_DO_ROBO_SV[1])))
    leituras = registro_processos.sequencia("shopee_video", PROCESSO_DA_LEITURA_SV,
                                            agora.strftime("%Y-%m-%d 00:00:00"))
    feitas = sum(1 for momento, *_ in leituras if momento <= _momento(agora))
    inicio, fim = (hora * 60 for hora in DURANTE_O_DIA_SV)
    parte = (fim - inicio) / LEITURAS_DAS_RESPOSTAS_SV
    agora_em_minutos = agora.hour * 60 + agora.minute
    esperadas = 0
    for vez in range(LEITURAS_DAS_RESPOSTAS_SV):
        comeco, acaba = inicio + vez * parte, inicio + (vez + 1) * parte
        if agora_em_minutos < acaba:
            break
        esperadas += max(comeco, robo[0] * 60) < min(acaba, robo[1] * 60)
    return feitas, max(esperadas, feitas)


# Os seguidores que o robô anota (a mesma chave do robo_shopee_video.CHAVE_SEGUIDORES; o
# tests/test_checkup.py confere). Escolha do Rafael (P70).
CHAVE_SEGUIDORES_SV = "shopee_video_seguidores"


def seguidores_da_shopee_video(agora=None):
    """
    Se os seguidores do perfil em Shopee Vídeo foram lidos hoje e quanto mudaram em 1 e em 7
    dias (a leitura de hoje menos a do dia mais novo até lá; None sem leitura). Só a variação:
    o número fica no banco.
    """
    agora = _agora(agora)
    dias = (db.ler_config(CHAVE_SEGUIDORES_SV, {}) or {}).get("dias") or {}
    hoje = agora.strftime("%Y-%m-%d")

    def variacao(n):
        limite = (agora - timedelta(days=n)).strftime("%Y-%m-%d")
        antes = [dia for dia in sorted(dias) if dia <= limite]
        return dias[hoje] - dias[antes[-1]] if hoje in dias and antes else None

    return {"lido_hoje": hoje in dias, "dia": variacao(1), "semana": variacao(7)}


def _variacao(numero):
    """+3, -1, 0 ou "sem leitura de antes"."""
    return "sem leitura de antes" if numero is None else f"{numero:+d}"


def comentarios_do_dia_sv(tipo, agora=None):
    """
    (número do dia, pela faixa do painel?) dos comentários do tipo ("lives", "antigos" ou "feed"), pela mesma conta
    do robô (interacoes_shopee_video, P266). Sem conseguir ler, o de antes, sem a faixa.
    """
    try:
        import interacoes_shopee_video
        config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
        return (interacoes_shopee_video.comentarios_do_dia(config, tipo, _agora(agora).strftime("%Y-%m-%d")),
                interacoes_shopee_video.faixa_do_painel(config, tipo) is not None)
    except Exception:
        return {"lives": 0, "antigos": POSTS_ANTIGOS_POR_DIA, "feed": VIDEOS_NO_FEED_POR_DIA}[tipo], False


# Os dias das vendas do fixar pelas vendas (o robo_shopee_video.DIAS_DAS_VENDAS_DOS_FIXADOS; o tests/test_checkup.py
# confere).
DIAS_DAS_VENDAS_DOS_FIXADOS = 7


def vendas_dos_posts_do_robo(agora=None):
    """
    As vendas pelos vídeos nos dias do fixar pelas vendas (P317 1): as unidades de todos os produtos e quantos posts do
    robô venderam, pelos produtos da sacolinha de cada um (o do vídeo, o do post e os a mais), como o
    robo_shopee_video.vendidos_dos_posts. Sem nenhum post com venda, a entrada pelas vendas não faz nada nem anota no
    registro. Só números.
    """
    agora = _agora(agora)
    desde = (agora - timedelta(days=DIAS_DAS_VENDAS_DOS_FIXADOS - 1)).strftime("%Y-%m-%d")
    vendidos = vendas.vendidos_pelos_videos(db.ler_config("banco_pedidos", {}) or {}, desde)
    try:
        with db.conexao() as conexao:
            linhas = conexao.execute("SELECT itens_do_video, itens FROM shopee_video_rascunhos "
                                     "WHERE estado = 'postado'").fetchall()
    except sqlite3.OperationalError:
        linhas = []
    posts = unidades = 0
    for itens_do_video, itens in linhas:
        try:
            do_video, do_post = json.loads(itens_do_video or "[]"), json.loads(itens or "[]")
        except ValueError:
            continue
        produtos = ({str(item) for item in do_video if item}
                    | {str(item.get("item")) for item in do_post if isinstance(item, dict) and item.get("item")})
        vendeu = sum(vendidos.get(produto, 0) for produto in produtos)
        posts += bool(vendeu)
        unidades += vendeu
    return {"pelos_videos": sum(vendidos.values()), "posts": posts, "dos_posts": unidades}


def interacoes_da_shopee_video(agora=None):
    """
    As respostas aos comentários dos vídeos e o feed, pelo registro de processos: cada
    resultado das respostas nas últimas 24 h, os comentários com mais de uma resposta do
    perfil, as vezes em que as Notificações foram lidas hoje (P70), os vídeos do feed hoje
    (até o limite, sem meta, e quantos só curtidos: P151 1), com a hora de cada um (espalhados
    pelo dia, P152), o mesmo vídeo do feed feito mais de uma vez em 3 dias e os
    seguidores (P70). Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    agora = _agora(agora)
    desde, hoje = _momento(agora - timedelta(hours=24)), agora.strftime("%Y-%m-%d 00:00:00")
    respostas = registro_processos.sequencia("shopee_video", "responder comentário", desde)
    # O enviado que não apareceu na lista também conta (pode ter saído), e o só curtido também.
    feed = [linha for linha in registro_processos.sequencia("shopee_video", "feed: comentar",
                                                            _momento(agora - timedelta(days=3)))
            if linha[2] in FEITOS_NO_FEED]
    curtidas = registro_processos.sequencia("shopee_video", "feed: curtir", desde)
    return {
        "respostas": dict(Counter(resultado for _m, _p, resultado, _d, _o in respostas)),
        # "já respondido" com "2 resposta(s) do perfil" ou mais: o comentário ganhou resposta repetida.
        "duplicadas": sum(1 for _m, _p, resultado, detalhe, _o in respostas
                          if resultado == "já respondido" and not str(detalhe).startswith("1 ")),
        "rodou_hoje": bool(registro_processos.sequencia("shopee_video", "notificações (respostas)", hoje)),
        # As leituras das Notificações de hoje e as que já deviam ter saído (P70 e P161 1).
        **dict(zip(("leituras_hoje", "leituras_esperadas"), leituras_das_notificacoes(agora))),
        "feed_hoje": sum(1 for momento, *_ in feed if momento >= hoje),
        "feed_so_curtidos": sum(1 for momento, _p, resultado, *_ in feed
                                if momento >= hoje and resultado == SO_CURTIDO_NO_FEED),
        # O número do dia de cada tipo de comentário e se ele vem da faixa do painel (P266).
        **{f"{tipo}_do_dia": numero for tipo, (numero, _faixa) in
           ((tipo, comentarios_do_dia_sv(tipo, agora)) for tipo in ("lives", "antigos", "feed"))},
        "feed_pela_faixa": comentarios_do_dia_sv("feed", agora)[1],
        "lives_hoje": sum(1 for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "live: comentar", hoje) if resultado in ("comentado", "não confirmado")),
        "lives_nao_confirmadas": sum(1 for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "live: comentar", hoje) if resultado == "não confirmado"),
        "feed_horas": [momento[11:16] for momento, *_ in feed if momento >= hoje],
        "feed_repetidos": sum(1 for n in Counter(o for *_x, o in feed if o).values() if n > 1),
        "curtidas": dict(Counter(resultado for _m, _p, resultado, _d, _o in curtidas)),
        # O comentário respondido também é curtido (pedido do Rafael, 30/10).
        "curtir_comentarios": dict(Counter(resultado for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "curtir comentário", desde))),
        "lives": len(registro_processos.sequencia("shopee_video", "feed: vídeo olhado", desde, resultado="live pulada")),
        "seguidores": seguidores_da_shopee_video(agora),
        # O comentário no próprio vídeo (P148 2): o de depois do post (24 h), as curtidas e o do post antigo.
        "proprio": dict(Counter(resultado for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "próprio post: comentar", desde))),
        "proprio_curtidas": dict(Counter(
            f"{passo.split(': ', 1)[1]} → {resultado}" for prefixo in ("próprio post: curtir", "post antigo: curtir")
            for _m, passo, resultado, _d, _o in registro_processos.sequencia("shopee_video", prefixo, desde))),
        "antigos_hoje": sum(1 for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "post antigo: comentar", hoje) if resultado in ("comentado", "não confirmado")),
        "antigos_parados": sum(1 for _m, _p, resultado, _d, _o in registro_processos.sequencia(
            "shopee_video", "post antigo: comentar", hoje) if resultado == "parou"),
        "antigo_possivel": post_antigo_para_hoje(agora),
    }


def post_antigo_para_hoje(agora=None):
    """
    Algum post do robô ainda pode ganhar o comentário de post antigo hoje (P148 2), pela mesma
    escolha do robô? Sem conseguir ler, False: o checkup não cobra.
    """
    try:
        import interacoes_shopee_video
        with db.conexao(linhas_por_nome=True) as conexao:
            postados = [dict(linha) for linha in conexao.execute(
                "SELECT link_post, postado_em FROM shopee_video_rascunhos WHERE estado = 'postado'")]
        return interacoes_shopee_video.escolher_post_antigo(postados, _agora(agora)) is not None
    except Exception:
        return False


# --- A IA ---

def pedidos_da_ia():
    """
    Quantos pedidos cada chave da IA respondeu em cada dia (os últimos 7, api_gemini.CHAVE_DO_USO). A principal vem antes, e a
    reserva só entra quando ela não responde (P415 2) e nas amostras do Claude: a que cresce mostra que um processo novo passou do
    limite do dia. As duas são do plano grátis desde 20/12/2026.
    """
    import api_gemini
    dados = db.ler_config(api_gemini.CHAVE_DO_USO, {}) or {}
    dias = [f"{dia[8:10]}/{dia[5:7]} {int(uso.get(api_gemini.GRATIS, 0))} e {int(uso.get(api_gemini.PAGA, 0))}"
            for dia, uso in sorted(dados.items())]
    return f"IA, pedidos atendidos por dia (chave principal e chave reserva, as duas grátis): {'; '.join(dias) or 'nenhum'}"


def quem_mais_pediu_a_ia(quantos=12):
    """
    As funções dos robôs que mais pediram à IA no último dia da conta (api_gemini._quem_pediu), as duas chaves juntas: é por
    onde começar quando a cota do dia da principal acaba cedo e o resto vai na reserva.
    """
    import api_gemini
    dados = db.ler_config(api_gemini.CHAVE_DO_USO, {}) or {}
    dia = max((d for d, uso in dados.items() if uso.get(api_gemini.QUEM)), default=None)
    if dia is None:
        return "IA, quem mais pediu: nenhum pedido contado"
    em_ordem = sorted(dados[dia][api_gemini.QUEM].items(), key=lambda par: (-int(par[1]), par[0]))
    partes = [f"{nome} {int(vezes)}" for nome, vezes in em_ordem[:quantos]]
    resto = em_ordem[quantos:]
    if resto:
        partes.append(f"mais {len(resto)} função(ões) {sum(int(vezes) for _, vezes in resto)}")
    return f"IA, quem mais pediu em {dia[8:10]}/{dia[5:7]}: {'; '.join(partes)}"


# --- Baixador e backup ---

def baixador(linhas):
    """Entregues e falhas de download nas últimas 24 h, pelas linhas fixas do log do Baixador."""
    total = {}
    for contagem in inventario.contar_baixador(linhas).values():
        for evento, qtd in contagem.items():
            total[evento] = total.get(evento, 0) + qtd
    return total


def idade_da_copia_fora(agora=None):
    """Há quanto tempo saiu a última cópia cifrada do backup no privado do Rafael (P146 1)."""
    enviada = (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("enviada_em") or ""
    try:
        quando = datetime.strptime(enviada, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return "ainda não saiu"
    return f"há {(_agora(agora).replace(tzinfo=None) - quando).total_seconds() / 3600:.1f} h"


def senha_da_copia():
    """
    Se o Rafael já tocou em Guardei a senha ✅ (a mensagem da senha sai do privado) e se o
    lugar dela está no Acessos do Servidor 🔐. Só sim ou não: o lugar nunca vai para o log.
    """
    import painel_acessos
    guardada = (db.ler_config(backup_dados.CHAVE_STATUS, {}) or {}).get("senha_guardada_em") or ""
    try:
        tocado = f"Guardei a senha ✅ em {datetime.strptime(guardada, '%Y-%m-%d %H:%M:%S'):%d/%m %H:%M}"
    except ValueError:
        tocado = "Guardei a senha ✅ ainda não tocado"
    lugar = "sim" if painel_acessos.onde_esta_a_senha() else "não"
    return f"senha da cópia: {tocado}, lugar no Acessos do Servidor: {lugar}"


# --- Pontos de atenção ---

# --- Esperando o Rafael ---
# Os pontos cuja causa é algo que só o Rafael faz (e que já está no lembrete diário dele)
# saem dos pontos de atenção e vão para uma linha só, para o que é novo aparecer. A causa
# de cada um é conferida aqui, nos números do dia: resolvida, o ponto volta a contar. Pedido
# do Rafael (P146 5): DECISOES.md, Trabalho com o Claude.
SEM_CONTA_DE_REPOSTAGEM = "sem conta de repostagem"
O_QUE_ESPERA_O_RAFAEL = {
    "chips": "chips novos dos Autorais (Outros Canais → Vídeos Autorais 🎥 → Contas 👥 → Cadastrar Conta ➕)",
    "rota": ("a rota do Espelhador sem permissão de postar no destino: com 7 dias sem permissão, ela pausa sozinha e "
             "volta sozinha quando a permissão voltar (P384 1); antes disso, dá para tirar ou trocar a rota (Outros "
             "Canais 🗂️ → Espelhador de Canais 🔄 → Remover Espelho 🗑️, ou Editar Espelho ✏️ → a rota → 🎯 Editar "
             "Destino)"),
    "depuracao": ("ligar uma vez a Depuração por Wi-Fi no Motorola (Configurações → Sistema → Opções do "
                  "desenvolvedor); depois, o servidor volta sozinho e fixa a porta (P382 1)"),
}
# O ponto do celular do robô fora da rede do adb (pontos_de_atencao). Com a porta fixa (P382 1), a falha com a
# Depuração por Wi-Fi desligada e nenhuma porta aberta só o Rafael resolve: vai para "Esperando o Rafael".
CELULAR_SEM_CONEXAO = "Celular do robô da Shopee Vídeo: sem conexão"
# O processo e o resultado que o motor_userbot anota quando a recusa por falta de permissão pausa as rotas do destino
# (P384 1): o vídeo dessa recusa sai da fila como descartado, sem a falha do envio, e a linha de erro dela fica no log
# (checkup de 19/12/2026: 67 linhas de erro para 66 falhas). Os textos são os do motor_userbot (o teste confere).
PROCESSO_DA_ROTA_SEM_PERMISSAO = "rota sem permissão no destino"
PAUSOU_A_ROTA = "pausada depois de 7 dias"


def _sem_conta_de_repostagem(processos):
    """Nas últimas 24 h, a repostagem dos Autorais só falhou por não ter conta (os chips novos)."""
    p = (processos or {}).get(("autorais", "repostagem ao grupo"))
    return bool(p) and not p["ok"] and any(r[0] == SEM_CONTA_DE_REPOSTAGEM and not r[2] for r in p["resultados"])


def linha_das_vendas_dos_posts(v):
    """A linha do fixar pelas vendas (P317 1): sem post do robô com venda, a entrada pelas vendas não anota nada."""
    return (f"Fixar pelas vendas (P317 1): vendas pelos vídeos em {DIAS_DAS_VENDAS_DOS_FIXADOS} dias: "
            f"{v['pelos_videos']} unidade(s) | posts do robô com venda: {v['posts']} ({v['dos_posts']} unidade(s))"
            + ("" if v["posts"] else " | sem post com venda, a entrada pelas vendas não anota nada"))


def _de_permissao(detalhe):
    """O detalhe da falha do envio é um dos erros do Telegram de quem não pode postar no destino."""
    return any(nome in (detalhe or "") for nome in rotas_sem_permissao.ERROS_DE_PERMISSAO)


def _rota_sem_permissao(processos):
    """
    (falhas, desistências, pausas) do envio do Espelhador quando, nas últimas 24 h, toda falha dele foi a falta de
    permissão no destino (o dono do grupo fechou o envio para os membros: só ele abre de novo, ou o Rafael tira ou troca
    a rota); com outra falha no meio, None. As pausas são as recusas que pausaram as rotas (PAUSOU_A_ROTA).
    """
    p = (processos or {}).get(("espelhador", "envio da rota"))
    falhas = [r for r in (p or {}).get("resultados", []) if r[2] == 0]
    if any(not _de_permissao(r[1]) for r in falhas):
        return None
    pausa = (processos or {}).get(("espelhador", PROCESSO_DA_ROTA_SEM_PERMISSAO))
    pausas = sum(r[3] for r in (pausa or {}).get("resultados", []) if r[0] == PAUSOU_A_ROTA)
    if not falhas and not pausas:
        return None
    return sum(r[3] for r in falhas), sum(r[3] for r in falhas if r[0].startswith("desistiu")), pausas


def _da_rota_sem_permissao(ponto, rota):
    """
    O ponto que vem só da rota sem permissão, conferido pelos números: o envio da rota, as linhas de erro do
    motor_userbot (uma por falha e uma pela recusa que pausou a rota) e o erro gravado no erros_logs (um por
    desistência).
    """
    falhas, desistencias, pausas = rota
    if ponto.startswith("espelhador: envio da rota:"):
        return True
    do_log = re.match(r"motor_userbot_bot: (\d+) linha\(s\) de erro no log", ponto)
    if do_log:
        return int(do_log.group(1)) == falhas + pausas
    do_banco = re.match(r"erro (?:novo|repetido): (\d+)x motor_userbot\.py:\d+ ", ponto)
    return bool(do_banco) and int(do_banco.group(1)) == desistencias


def pontos_da_conta_nova():
    """
    A conta nova se a principal for banida (P412 e P413, conta_reserva): a marca do banimento e o preparo que
    não ficou certo, só com estados e números. (linhas da seção, pontos de atenção).
    """
    linha, problema = conta_reserva.resumo_do_preparo()
    marcas = conta_reserva.banida()
    linhas = [f"Preparo: {linha}",
              "Conta principal: " + ("banida (marcada por " + ", ".join(f"{por} desde {quando}" for por, quando
                                                                      in sorted(marcas.items())) + ")"
                                     if marcas else "de pé")]
    pontos = []
    if marcas:
        pontos.append("conta principal do Rafael banida (marcada por " + ", ".join(sorted(marcas)) + ")")
    if problema:
        pontos.append(f"conta nova: o preparo não ficou certo ({problema})")
    return linhas, pontos


def pontos_dos_convites(processos, agora=None):
    """Os convites nos grupos dos outros (P452 3), só em números: (a linha da seção, os pontos de atenção)."""
    r = convites_nos_grupos.resumo()
    parado = r["parado_ate"] if r["parado_ate"] > _agora(agora).strftime("%Y-%m-%d") else ""
    feitos = (processos or {}).get((convites_nos_grupos.ROBO, convites_nos_grupos.PROCESSO), {}).get("ok", 0)
    linha = (f"Convites nos grupos: {'ligados' if r['ligado'] else 'parados'} | grupos lidos {r['lidos']}, deixam divulgar "
             f"{r['deixam']}, marcados {r['marcados']}, saíram {r['fora']} | enviados em 24 h {feitos}, hoje {r['hoje']}"
             + (f" | parados pelo Telegram até {parado}" if parado else ""))
    pontos = [f"Convites nos grupos: parados pelo Telegram até {parado} (sinal de spam)"] if parado else []
    if r["ligado"] and not parado and r["marcados"] > r["fora"] and not feitos:
        pontos.append("Convites nos grupos: ligados, com grupo marcado, e nenhum convite saiu em 24 h")
    return linha, pontos


def separar_o_que_espera_o_rafael(pontos, processos):
    """(pontos de atenção, [(ponto, o que ele precisa fazer)]) — os que esperam o Rafael à parte."""
    esperando, ficam = [], []
    sem_conta = _sem_conta_de_repostagem(processos)
    rota = _rota_sem_permissao(processos)
    for ponto in pontos:
        if sem_conta and (ponto.startswith("autorais: repostagem ao grupo:")
                          or re.match(r"Autorais: \d+ item\(ns\) atrasado\(s\) na fila", ponto)):
            esperando.append((ponto, O_QUE_ESPERA_O_RAFAEL["chips"]))
        elif rota and _da_rota_sem_permissao(ponto, rota):
            esperando.append((ponto, O_QUE_ESPERA_O_RAFAEL["rota"]))
        elif ponto.startswith(CELULAR_SEM_CONEXAO) and celular_robo.DEPURACAO_DESLIGADA in ponto:
            esperando.append((ponto, O_QUE_ESPERA_O_RAFAEL["depuracao"]))
        else:
            ficam.append(ponto)
    return ficam, esperando


def pontos_de_atencao(erros, logs, filas, robo_sv, baixados, backup, agora=None, processos=None,
                      rotinas_hoje=None, divulgacao=None, captura=None, repetidos=None, publico=None,
                      interacoes=None, metas=None, sobre=None):
    """As frases fixas, com números, do que o Claude precisa investigar."""
    agora = _agora(agora)
    pontos = []
    for e in erros:
        if e["novo"] or e["qtd"] >= 3:
            marca = "erro novo" if e["novo"] else "erro repetido"
            pontos.append(f"{marca}: {e['qtd']}x {e['lugar']} ({e['tipo']}, origem {e['origem']})")
    for servico, r in logs.items():
        if r["quedas"]:
            pontos.append(f"{servico}: caiu e o systemd reiniciou {r['quedas']} vez(es)")
        mortos = sum(1 for _hora, evento in r.get("eventos", ()) if evento == MORTO_AO_PARAR)
        if mortos:
            pontos.append(f"{servico}: não parou no tempo ao ser parado e o systemd o matou {mortos} vez(es)")
        if servico in UNIDADES_DOS_LOGS:
            # A vez do curso que caiu ou foi parada de fora: o serviço que cai volta pelo systemd (as quedas), e a
            # vez, não. Cada saída fora do normal tem a linha do processo que saiu (SAIDAS_NORMAIS_DO_CURSO).
            # Só a saída com o código de agora cobra (depois_do_codigo); sem ela, as das 24 h.
            com_o_codigo = "eventos_depois" in r
            saidas = [hora for hora, evento in r.get("eventos_depois", r.get("eventos", ())) if evento.startswith(SAIU)]
            if saidas:
                pontos.append(f"{servico}: a unidade saiu no meio {len(saidas)} vez(es) "
                              f"{COM_O_CODIGO_DE_AGORA if com_o_codigo else 'em 24 h'} (a última às {saidas[-1]})")
        # Rastro só de antes do último início (o deploy trouxe o código novo) não cobra:
        # a seção do log mostra quantos vieram depois.
        depois = r.get("rastros_depois", r["rastros"])
        if depois:
            lugares = r.get("rastros_depois_por_lugar") or r.get("rastros_por_lugar") or [("?", "?", depois)]
            tipo, lugar, qtd = lugares[0]
            pontos.append(f"{servico}: {depois} rastro(s) de erro no log {r.get('marco', DEPOIS_DO_ULTIMO_INICIO)} "
                          f"({r['rastros']} em 24 h; mais comum: {tipo} em {lugar}, {qtd}x)")
        erros_do_log = [p for p in r["problemas"] if p[2] != "warning"]
        if erros_do_log:
            onde, _t, _n, qtd = erros_do_log[0]
            pontos.append(f"{servico}: {r['erros']} linha(s) de erro no log (mais comum: {onde}, {qtd}x)")
    for nome, f in filas.items():
        if f.get("pausado"):
            continue
        if f["atrasados"]:
            pontos.append(f"{nome}: {f['atrasados']} item(ns) atrasado(s) na fila")
        if f.get("depois_da_boa_noite"):
            pontos.append(f"{nome}: {len(f['depois_da_boa_noite'])} vídeo(s) depois da Boa Noite ({f['boa_noite']})")
        if (f["postados"] == 0 and (f["media"] or 0) >= MEDIA_PARA_COBRAR and agora.hour >= HORA_PARA_COBRAR):
            pontos.append(f"{nome}: nenhum post hoje (média de {f['media']:.1f} por dia)")
    tentados = robo_sv["vencidos"] - robo_sv.get("sem_tentar", 0) - robo_sv.get("esperando_o_claude", 0)
    if robo_sv["ativo"] and not robo_sv.get("suspenso") and robo_sv["salvos"] < tentados:
        pontos.append(f"Robô da Shopee Vídeo: {tentados} horário(s) com tentativa hoje e "
                      f"{robo_sv['salvos']} rascunho(s) salvo(s) ({robo_sv.get('pulados', 0)} vídeo(s) pulado(s))")
    for acao, resultado, passo, qtd in robo_sv["ruins"]:
        pontos.append(f"Robô da Shopee Vídeo: {acao} → {resultado} em \"{passo or '?'}\" {qtd}x")
    tarde = [atraso for _a, _p, _q, atraso, *_m in robo_sv.get("postados", [])
             if atraso > ATRASO_DO_APROVADO.total_seconds() // 60]
    if tarde:
        pontos.append(f"Robô da Shopee Vídeo: {len(tarde)} aprovado(s) foram ao ar com mais de "
                      f"{int(ATRASO_DO_APROVADO.total_seconds() // 60)} min de atraso (o maior: {max(tarde)} min)")
    if robo_sv["ativo"] and not robo_sv.get("suspenso") and robo_sv.get("atrasados"):
        pontos.append(f"Robô da Shopee Vídeo: {robo_sv['atrasados']} aprovado(s) passaram da hora de ir ao ar "
                      f"(o mais atrasado há {robo_sv['minutos_de_atraso']} min)")
    # Pausado pelo curso, a Saúde do Vídeo do dia sai de manhã, entre uma aula e outra (P348 2).
    saude = robo_sv.get("saude_no_curso")
    if saude is not None and not saude["lida"] and agora.hour >= HORA_PARA_COBRAR:
        pontos.append("Robô da Shopee Vídeo: a Saúde do Vídeo do dia não foi lida no curso (P348 2)"
                      + (f"; tentada às {saude['tentada']}" if saude["tentada"] else ""))
    if robo_sv.get("celular_fora"):
        horas, motivo, quando = robo_sv["celular_fora"]
        pontos.append(f"{CELULAR_SEM_CONEXAO} há {horas} h (a última reconexão, às {quando}, "
                      f"falhou: {motivo})")
    if robo_sv.get("canal_parados"):
        pontos.append(f"Canal Afiliados: {robo_sv['canal_parados']} vídeo(s) postado(s) pelo robô da Shopee Vídeo "
                      f"esperando há mais de {ESPERA_DO_CANAL} min para entrar na fila do canal")
    if interacoes:
        respostas = interacoes["respostas"]
        if respostas.get("resposta no lugar errado"):
            pontos.append(f"Respostas da Shopee Vídeo: {respostas['resposta no lugar errado']} resposta(s) que não "
                          "ficaram embaixo do comentário certo")
        if respostas.get("sem resposta"):
            pontos.append(f"Respostas da Shopee Vídeo: {respostas['sem resposta']} comentário(s) que ficaram sem "
                          "resposta depois de 3 tentativas")
        if interacoes["duplicadas"]:
            pontos.append(f"Respostas da Shopee Vídeo: {interacoes['duplicadas']} comentário(s) com mais de uma "
                          "resposta do perfil")
        feed_do_dia = interacoes.get("feed_do_dia", VIDEOS_NO_FEED_POR_DIA)
        if interacoes.get("feed_pela_faixa"):
            # Pela faixa do painel (P266), os comentários contam no número do dia, e as curtidas sem comentário
            # ficam no máximo nele.
            comentados = interacoes["feed_hoje"] - interacoes.get("feed_so_curtidos", 0)
            if comentados > feed_do_dia:
                pontos.append(f"Feed da Shopee Vídeo: {comentados} comentários hoje (o número do dia é {feed_do_dia})")
            if interacoes.get("feed_so_curtidos", 0) > feed_do_dia:
                pontos.append(f"Feed da Shopee Vídeo: {interacoes['feed_so_curtidos']} curtidas sem comentário hoje "
                              f"(o máximo é o número do dia, {feed_do_dia})")
        elif interacoes["feed_hoje"] > feed_do_dia:
            pontos.append(f"Feed da Shopee Vídeo: {interacoes['feed_hoje']} vídeos hoje (o limite é "
                          f"{feed_do_dia})")
        if interacoes.get("lives_hoje", 0) > interacoes.get("lives_do_dia", 0):
            pontos.append(f"Lives da Shopee Vídeo: {interacoes['lives_hoje']} mensagens hoje (o número do dia é "
                          f"{interacoes.get('lives_do_dia', 0)})")
        if interacoes["feed_repetidos"]:
            pontos.append(f"Feed da Shopee Vídeo: {interacoes['feed_repetidos']} vídeo(s) comentado(s) mais de uma "
                          "vez em 3 dias")
        if interacoes.get("proprio", {}).get("desistiu"):
            pontos.append(f"Comentário no próprio vídeo: {interacoes['proprio']['desistiu']} post(s) sem o comentário "
                          "depois de 3 tentativas")
        antigos_do_dia = interacoes.get("antigos_do_dia", POSTS_ANTIGOS_POR_DIA)
        if interacoes.get("antigos_hoje", 0) > antigos_do_dia:
            pontos.append(f"Comentário no próprio vídeo: {interacoes['antigos_hoje']} posts antigos comentados hoje (o "
                          f"número do dia é {antigos_do_dia})")
        # A meta do dia: com o robô no ar, as Notificações lidas e o post antigo. O feed e as lives se espalham
        # pelo dia inteiro e não são cobrados antes do fim dele (P151 1 e P266).
        if robo_sv["ativo"] and not robo_sv.get("suspenso") and agora.hour >= HORA_PARA_COBRAR:
            if not interacoes["rodou_hoje"]:
                pontos.append("Respostas da Shopee Vídeo: as Notificações não foram lidas hoje")
            elif interacoes.get("leituras_hoje", 1) < interacoes.get("leituras_esperadas", 1):
                pontos.append(f"Respostas da Shopee Vídeo: as Notificações foram lidas "
                              f"{interacoes['leituras_hoje']} de {interacoes['leituras_esperadas']} vezes hoje")
            if not (interacoes.get("seguidores") or {"lido_hoje": True})["lido_hoje"]:
                pontos.append("Seguidores da Shopee Vídeo: não lidos hoje (o robô lê no Perfil, com a Saúde "
                              "do Vídeo)")
            if interacoes.get("antigos_hoje", 0) < antigos_do_dia and interacoes.get("antigo_possivel"):
                pontos.append(f"Comentário no próprio vídeo: {interacoes['antigos_hoje']} de {antigos_do_dia} "
                              "post(s) antigo(s) comentado(s) hoje")
    if sobre:
        dia = f"das {DURANTE_O_DIA_SV[0]}h às {DURANTE_O_DIA_SV[1]}h"
        if sobre["no_descurtir"]:
            pontos.append(f"Sobreposição: {len(sobre['no_descurtir'])} atividade(s) do robô da Shopee Vídeo na hora "
                          f"do descurtir ({HORA_DO_DESCURTIR_SV}h) antes de a limpeza acabar")
        if sobre["leituras_fora"]:
            pontos.append(f"Sobreposição: {len(sobre['leituras_fora'])} leitura(s) das respostas fora do dia ({dia})")
        if sobre["leituras_coladas"]:
            pontos.append(f"Sobreposição: {len(sobre['leituras_coladas'])} leitura(s) das respostas a menos de "
                          f"{int(ESPACO_DAS_RESPOSTAS_SV.total_seconds() // 3600)} h da anterior")
        if sobre["antigo_fora"]:
            pontos.append(f"Sobreposição: {len(sobre['antigo_fora'])} comentário(s) no post antigo fora do dia ({dia})")
    for robo, processo, esperado, feito, minimo in metas or []:
        if feito < minimo:
            pontos.append(f"{robo}: {processo}: rodou {feito} vez(es) em 24 h, o esperado é {esperado}")
    for (robo, processo), p in (processos or {}).items():
        if p["falhas"] >= FALHAS_PARA_COBRAR and p["falhas"] >= p["ok"]:
            resultado, detalhe, _ok, qtd = max((r for r in p["resultados"] if r[2] == 0), key=lambda r: r[3])
            pontos.append(f"{robo}: {processo}: {p['falhas']} falha(s) e {p['ok']} acerto(s) "
                          f"(mais comum: {resultado}{f' - {detalhe}' if detalhe else ''}, {qtd}x"
                          f"{_a_ultima_falha(p, '; ', '')})")
    alertas = (processos or {}).get(("shopee_video", PROCESSO_DO_ALERTA_SV), {}).get("resultados", [])
    ficou = sum(qtd for _resultado, detalhe, _ok, qtd in alertas if detalhe == O_DE_ANTES_FICOU_SV)
    if ficou:
        pontos.append(f"shopee_video: {PROCESSO_DO_ALERTA_SV}: {ficou} vez(es) o alerta de antes ficou no privado "
                      "(pela P205 1, ele sai quando vem o novo)")
    for canal, r in (rotinas_hoje or {}).items():
        if r["curtos"]:
            pontos.append(f"Rotinas do {canal}: {r['curtos']} intervalo(s) abaixo de {INTERVALO_CURTO_ROTINA} min "
                          f"(menor: {r['menor']} min)")
        if r["seguidos"]:
            pontos.append(f"Rotinas do {canal}: {r['seguidos']} vez(es) o mesmo assunto em seguida")
        for tipo, feitas, esperado, sentido in r["fora_do_previsto"]:
            pontos.append(f"Rotinas do {canal}: {tipo} saiu {feitas} vez(es), configurado {esperado} ({sentido})")
        for tipo, _hora in r.get("ontem_sem_sair", []):
            pontos.append(f"Rotinas do {canal}: ontem, {tipo} ficou adiada e não saiu")
        if r.get("fora_da_janela"):
            pontos.append(f"Rotinas do {canal}: {len(r['fora_da_janela'])} vez(es) fora da janela do painel")
    if divulgacao and divulgacao["curtos"]:
        pontos.append(f"Divulgação: {divulgacao['curtos']} envio(s) ao mesmo grupo com menos de "
                      f"{INTERVALO_CURTO_DIVULGACAO} min (menor: {divulgacao['menor']:.0f} min)")
    if divulgacao and divulgacao["seguidos"]:
        pontos.append(f"Divulgação: {divulgacao['seguidos']} vez(es) o mesmo assunto em seguida no mesmo grupo")
    if divulgacao and divulgacao["pico"] >= PICO_PARA_COBRAR:
        pontos.append(f"Divulgação: {divulgacao['pico']} envios em {JANELA_DO_PICO} min (rajada)")
    for sistema, c in (captura or {}).items():
        sem_porque = [n for n in c.get("pararam_todo_dia", []) if n not in c.get("porque_parou", {})]
        if sem_porque:
            pontos.append(f"{sistema}: pararam de mandar vídeo (mandavam todo dia nos 2 dias antes): nº "
                          + ", nº ".join(map(str, sem_porque)) + " da lista do painel")
    if repetidos and repetidos["entre_parceiros"]:
        pontos.append(f"Parceiros: {repetidos['entre_parceiros']} produto(s) capturado(s) para mais de um parceiro "
                      "nos últimos 3 dias")
    if repetidos and repetidos["com_a_conta"]:
        pontos.append(f"Parceiros: {repetidos['com_a_conta']} produto(s) de parceiro que também saíram pela conta "
                      "principal nos últimos 3 dias")
    # Uma vez por semana: o ponto aparece só no checkup do dia em que ela rodou, e cobra
    # se passou de 8 dias sem rodar (a de segunda não rodou).
    if publico and publico["horas"] <= 24 and publico.get("suspeitas"):
        pontos.append(f"Grupo Público: {publico['suspeitas']} mensagem(ns) suspeita(s) na verificação semanal "
                      "(o Rafael recebeu no privado)")
    if publico and publico["horas"] > 8 * 24:
        pontos.append(f"Grupo Público: a verificação semanal não roda há {publico['horas'] / 24:.0f} dias")
    falhas = baixados.get("falha(s) de download", 0)
    if falhas >= 3 and falhas > baixados.get("entregue(s)", 0):
        pontos.append(f"Baixador: {falhas} falha(s) de download e {baixados.get('entregue(s)', 0)} entregue(s)")
    if backup is None:
        pontos.append("Backup: nenhum em ~/backups")
    elif backup[1] > IDADE_MAXIMA_BACKUP_H:
        pontos.append(f"Backup: o último tem {backup[1]:.0f} h")
    return pontos


# --- Saída ---

def _num(valor):
    return "?" if valor is None else valor


def main():
    agora = _agora()
    print(f"Checkup de {agora.strftime('%d/%m %H:%M')} (últimas 24 h)")

    print("\n== Erros registrados (erros_logs, sem os Links sem conversão)")
    erros = erros_registrados(agora)
    for e in erros:
        print(f"{e['qtd']:4}x  origem {e['origem']} | {e['lugar']} \"{e['texto']}\" | {e['tipo']} | "
              f"último {e['ultimo']}{' | NOVO' if e['novo'] else ''}")
    if not erros:
        print("nenhum")

    print("\n== Log de cada robô")
    modelos = inventario.modelos_de_log()
    logs, linhas_baixador, sem_journal = {}, [], []
    codigo = chegada_do_codigo()
    for servico in inventario.SERVICOS + LOGS_POR_NOME:
        try:
            linhas = ler_journal(servico)
        except Exception as e:
            print(f"{servico}: sem acesso ao journal ({type(e).__name__})")
            sem_journal.append(f"{servico}: sem acesso ao journal, o log não foi conferido")
            continue
        if servico == "downloader_bot":
            linhas_baixador = linhas
        r = logs[servico] = resumo_do_log(linhas, modelos)
        if servico in UNIDADES_DOS_LOGS:
            try:
                r["eventos"] = ler_eventos_do_systemd(UNIDADES_DOS_LOGS[servico], SAIDAS_NORMAIS_DO_CURSO)
            except Exception as e:
                print(f"   systemd: sem os eventos ({type(e).__name__})")
        elif servico not in LOGS_POR_NOME:
            try:
                r["eventos"] = ler_eventos_do_systemd(servico)
            except Exception as e:
                print(f"   systemd: sem os eventos ({type(e).__name__})")
        if servico in LOGS_POR_NOME:
            depois = depois_do_codigo(servico, codigo)
            if depois is not None:
                r["marco"] = COM_O_CODIGO_DE_AGORA
                r["rastros_depois"], r["rastros_depois_por_lugar"] = depois["rastros"], depois["rastros_por_lugar"]
                if "eventos" in depois:
                    r["eventos_depois"] = depois["eventos"]
        marco = r.get("marco", DEPOIS_DO_ULTIMO_INICIO)
        print(f"{servico}: {len(linhas)} linha(s) | inícios {r['inicios']} | quedas {r['quedas']} | "
              f"rastros {r['rastros']} ({r['rastros_depois']} {marco}) | avisos {r['avisos']} | "
              f"erros {r['erros']}")
        if r.get("eventos"):
            print("   systemd: " + " | ".join(f"{hora} {evento}" for hora, evento in r["eventos"]))
        for onde, texto, nivel, qtd in r["problemas"][:LUGARES_POR_ROBO]:
            print(f"   {qtd:5}x {nivel:8} {onde:34} {texto}")
        depois_por_lugar = {(tipo, lugar): qtd for tipo, lugar, qtd in r["rastros_depois_por_lugar"]}
        for tipo, lugar, qtd in r["rastros_por_lugar"][:LUGARES_POR_ROBO]:
            print(f"   {qtd:5}x rastro   {tipo} em {lugar} ({depois_por_lugar.get((tipo, lugar), 0)} {marco})")

    print("\n== Processos dos robôs (registro, últimas 24 h)")
    processos = processos_do_dia(agora)
    for (robo, processo), p in processos.items():
        print(f"{robo}: {processo}: acertos {p['ok']} | falhas {p['falhas']}{_a_ultima_falha(p)} | "
              f"outros {p['neutros']}")
        for resultado, detalhe, _ok, qtd in p["resultados"]:
            print(f"   {qtd:5}x {resultado}{f' - {detalhe}' if detalhe else ''}")
    if not processos:
        print("nenhum processo registrado")
    for hora, minutos in vezes_paradas_pelo_codigo_novo(agora):
        print(f"curso: vez parada pelo código novo às {hora}; "
              + (f"a seguinte ligou {minutos} min depois" if minutos is not None else "a seguinte ainda não ligou"))
    for hora, minutos in vezes_paradas_por(cursos_robo.ENTRE_AS_AULAS, agora):
        print(f"curso: vez parada entre as aulas para a Saúde do Vídeo do dia às {hora}; "
              + (f"a seguinte ligou {minutos} min depois" if minutos is not None else "a seguinte ainda não ligou"))

    print("\n== Metas do dia (esperado × feito em 24 h)")
    for robo, processo, esperado, feito, minimo in metas_do_dia(processos):
        print(f"{'✅' if feito >= minimo else '⚠️'} {robo}: {processo}: {feito} de {esperado}")

    print("\n== Rotinas de texto de hoje (por canal)")
    inicios_do_bot = ler_inicios_de_hoje("bot_mestre_bot")
    rotinas_hoje = rotinas_do_dia(agora, inicios_do_bot)
    for canal, r in rotinas_hoje.items():
        menor = "—" if r["menor"] is None else f"{r['menor']} min"
        print(f"{canal}{' (pausado)' if r['pausado'] else ''}: enviadas {r['enviadas']} | menor intervalo {menor} | "
              f"abaixo de {INTERVALO_CURTO_ROTINA} min {r['curtos']} | mesmo assunto em seguida {r['seguidos']}"
              + (f" (mais {r['seguidos_sem_outro']} que a regra deixa: sem outro assunto marcado na janela)"
                 if r.get("seguidos_sem_outro") else ""))
        if r["por_assunto"]:
            print("   " + " | ".join(f"{tipo}: {qtd}" for tipo, qtd in sorted(r["por_assunto"].items())))
        for par in r.get("pares_seguidos", []):
            print(f"   mesmo assunto em seguida: {par}")
        for tipo, feitas, esperado, sentido in r["fora_do_previsto"]:
            passos = ", ".join(f"{hora} {resultado}" for hora, resultado in r["linha_do_tempo"].get(tipo, []))
            print(f"   {tipo} ({feitas} de {esperado}, {sentido}): {passos or 'nada no registro hoje'}")
            if sentido == "a menos":
                print(f"      marcada na grade de hoje: {', '.join(marcados_da_rotina(tipo, agora)) or '?'} | o bot ligou às: "
                      f"{', '.join(_hhmm(minuto) for minuto in inicios_do_bot) or 'não ligou de novo'}")
        for tipo, feitas, esperado, hora in r["adiadas"]:
            print(f"   {tipo} ({feitas} de {esperado}): adiada às {hora}, ainda vai tentar de novo")
        for tipo, hora in r["ontem_sem_sair"]:
            print(f"   ontem: {tipo} ficou adiada às {hora} e não saiu")
        for linha, tipo in zip(r["fora_da_janela"], r.get("tipos_fora_da_janela", [])):
            passos = ", ".join(f"{hora} {resultado}" for hora, resultado in r["linha_do_tempo"].get(tipo, []))
            print(f"   fora da janela do painel: {linha}: {passos or 'nada no registro hoje'}")
        for linha in r.get("depois_do_reinicio", []):
            print(f"   depois do fim da janela, logo depois de o bot ligar (a grade refeita, P85): {linha}")
    divulgacao = divulgacao_do_dia(agora)
    menor = "—" if divulgacao["menor"] is None else f"{divulgacao['menor']:.0f} min"
    print(f"Divulgação (24 h): envios {divulgacao['envios']} | grupos {divulgacao['grupos']} | "
          f"menor intervalo no mesmo grupo {menor} | abaixo de {INTERVALO_CURTO_DIVULGACAO} min {divulgacao['curtos']} | "
          f"mesmo assunto em seguida {divulgacao['seguidos']} | pico em {JANELA_DO_PICO} min {divulgacao['pico']}")
    if divulgacao["por_assunto"]:
        print("   " + " | ".join(f"{p}: {q}" for p, q in sorted(divulgacao["por_assunto"].items())))
    print("   configuração: " + " | ".join(estado_da_divulgacao()))
    linha_dos_convites, dos_convites = pontos_dos_convites(processos, agora)
    print(linha_dos_convites)

    print("\n== Captura por grupo de origem (pela posição na lista do painel)")
    captura = captura_por_origem(agora)
    for sistema, c in captura.items():
        sem = ", ".join(f"nº {n}" for n in c["sem_video"]) or "nenhuma"
        hoje, ontem, anteontem = c["por_dia"]
        print(f"{sistema}: {c['origens']} na lista | com vídeo em 24 h: {c['com_video']} | vídeos: 24 h {hoje}, "
              f"24-48 h {ontem}, 48-72 h {anteontem} | sem vídeo em 24 h: {sem}"
              + (f" | pararam: {', '.join(f'nº {n}' for n in c['pararam'])}" if c["pararam"] else "")
              + (f" (mandavam todo dia: {_os_de_todo_dia(c)})" if c["pararam_todo_dia"] else ""))
        ultimas = _ultimas_dos_que_pararam(c, _agora(agora))
        if ultimas:
            # A última mensagem (qualquer uma) de cada grupo que parou: recente, o grupo só não
            # postou vídeo com link; nenhuma, ficou quieto ou a conta perdeu o acesso, e as conversas
            # da conta dizem qual: a mesma hora, quieto; mais nova, a mensagem não chegou ao robô;
            # fora delas, a conta saiu do grupo.
            print(f"   última mensagem de cada grupo que parou: {ultimas}")
        linha = linha_das_rotas_que_nao_postam(agora) if sistema == "Espelhador" else ""
        if linha:
            print(linha)
        linha = linha_das_rotas_sem_permissao() if sistema == "Espelhador" else ""
        if linha:
            print(linha)
    repetidos = parceiros_repetidos(agora)
    print(f"Parceiros (3 dias): capturas com produto identificado {repetidos['capturas']} | mesmo produto em mais "
          f"de um parceiro {repetidos['entre_parceiros']} | também na conta principal {repetidos['com_a_conta']}")

    publico = verificacao_do_publico(agora)
    if publico:
        regras = " | ".join(f"{regra}: {n}" for regra, n in sorted((publico.get("por_regra") or {}).items()))
        print(f"\n== Grupo Público (verificação semanal de {publico['quando'][:16]})\n"
              f"mensagens {publico.get('mensagens', 0)} | de membros {publico.get('de_membros', 0)} | "
              f"suspeitas {publico.get('suspeitas', 0)} | sem julgamento da IA {publico.get('nao_julgadas', 0)}"
              + (f"\n   {regras}" if regras else ""))

    abertas = [p["codigo"] for p in perguntas_rafael.abertas()]
    # As informações também: a que o Rafael viu pelo Vi ✅ no privado sai da lista do Claude por aqui.
    informacoes = [i["codigo"] for i in perguntas_rafael.informacoes_abertas()]
    print(f"\n== Perguntas do Claude ao Rafael\nsem resposta: {len(abertas)}"
          + (f" ({', '.join(abertas)}; o bot lembra de hora em hora)" if abertas else "")
          + f"\ninformações sem o Vi ✅: {len(informacoes)}"
          + (f" ({', '.join(informacoes)}; o bot lembra de hora em hora, todas juntas)" if informacoes else ""))

    print("\n== Postagens de hoje")
    filas = postagens_de_hoje(agora)
    for nome, f in filas.items():
        media = "?" if f["media"] is None else f"{f['media']:.1f}"
        pausa = f" | pausado até {f['pausado']} (a volta refaz as datas)" if f.get("pausado") else ""
        depois = f.get("depois_da_boa_noite") or []
        boa_noite = (f" | depois da Boa Noite ({f['boa_noite']}): {len(depois)} ("
                     + ", ".join(hora for hora, _v in depois)
                     + f"; com nova tentativa: {sum(1 for _h, vezes in depois if vezes)})") if depois else ""
        print(f"{nome}: postados {_num(f['postados'])} | ainda para hoje {_num(f['para_hoje'])} | "
              f"atrasados {_num(f['atrasados'])} | média dos 7 dias anteriores {media}/dia{pausa}{boa_noite}")

    print("\n== Robô da Shopee Vídeo")
    robo_sv = robo_da_shopee_video(agora)
    situacao = 'ativo' if robo_sv['ativo'] else 'pausado'
    if robo_sv["suspenso"]:
        situacao += f" | conta suspensa pela Shopee até {robo_sv['suspenso']}"
    if robo_sv.get("punicoes"):
        situacao += f" | punições esperando recurso: {robo_sv['punicoes']}"
    if robo_sv.get("pontos"):
        situacao += f" | pontos de penalidade {robo_sv['pontos']}"
    print(f"{situacao} | horários hoje {robo_sv['horarios']}"
          + (f" ({robo_sv['no_lugar']} no lugar de recusado(s))" if robo_sv.get("no_lugar") else "") + " | "
          f"vencidos {robo_sv['vencidos']} (sem tentativa: {robo_sv['sem_tentar']}"
          + (f", fechados pelo assistente: {robo_sv['cobertos']}" if robo_sv.get("cobertos") else "") + ") | "
          f"rascunhos salvos hoje {robo_sv['salvos']} | "
          f"vídeos pulados hoje {robo_sv['pulados']}")
    print(linha_das_faixas(robo_sv))
    # O caso completo de cada falha fica cifrado para o Claude (casos_robo.yml exportar) e
    # sai depois de analisado (casos_robo.yml apagar).
    print(f"Casos guardados para o checkup do Claude: {len(casos_robo.casos())}")
    if _linha_da_saude_no_curso(robo_sv.get("saude_no_curso")):
        print(_linha_da_saude_no_curso(robo_sv.get("saude_no_curso")))
    for linha in _linhas_do_perfil():
        print(linha)
    fora = robo_sv.get("celular_fora")
    print("Celular do robô: " + (f"sem conexão há {fora[0]} h (a última reconexão, às {fora[2]}, falhou: {fora[1]})"
                                 if fora else f"nenhuma queda de mais de "
                                              f"{int(CELULAR_FORA_MAXIMO.total_seconds() // 3600)} h agora"))
    for tentativa in robo_sv.get("linhas", []):
        print(_linha_da_tentativa(tentativa))
    for linha in _linhas_dos_que_voltam(videos_que_voltam(agora)):
        print(linha)
    print(f"Aprovados que passaram da hora de ir ao ar: {robo_sv['atrasados']}"
          + (f" (o mais atrasado há {robo_sv['minutos_de_atraso']} min)" if robo_sv["atrasados"] else ""))
    for aprovado, previsto, postado, atraso, no_meio in robo_sv.get("postados", []):
        print(f"   aprovado {aprovado} → previsto {previsto} → postado {postado} (atraso {atraso} min"
              + (f"; {no_meio}" if no_meio else "") + ")")
    print(f"Canal Afiliados: postados esperando a fila do canal há mais de {ESPERA_DO_CANAL} min: "
          f"{robo_sv['canal_parados']}")
    print(f"Fila do Viral: vídeos que vieram do Canal Afiliados (o robô e o assistente não os pegam): "
          f"{robo_sv['do_canal_no_viral']}")
    print(_linha_dos_produtos_a_mais(produtos_a_mais_da_shopee_video(agora)))
    print(linha_das_punicoes_por_post(apelacoes_shopee_video.punicoes_por_tipo_de_post()))
    print(_linha_da_capa_com_chamada(capa_com_chamada_da_shopee_video(agora)))
    print(_linha_da_foto_do_comeco(foto_do_comeco_da_shopee_video(agora)))
    print(_linha_da_narracao(narracao_da_shopee_video(agora)))
    for linha in _linhas_dos_formatos(formatos_do_video_de_ia_da_shopee_video(agora)):
        print(linha)
    print(_linha_do_pedido_em_json(pedido_do_video_de_ia_da_shopee_video(agora)))
    print(_linha_da_abertura(abertura_da_shopee_video(agora)))
    print(_linha_dos_horarios(horarios_da_shopee_video(agora)))
    contados = destaques_shopee_video.resumo(agora)
    print(f"Vídeos em Destaque na página dos produtos, contados na semana: {contados['contados']} | com lugar (até "
          f"{destaques_shopee_video.POUCOS}): {contados['com_lugar']} | sem nenhum: {contados['sem_nenhum']}")
    for linha in _linhas_dos_lugares_da_ia(lugares_da_ia_nos_rascunhos(agora)):
        print(linha)

    interacoes = interacoes_da_shopee_video(agora)
    respostas = " | ".join(f"{resultado}: {qtd}" for resultado, qtd in sorted(interacoes["respostas"].items()))
    curtir = " | ".join(f"{resultado}: {qtd}" for resultado, qtd in sorted(interacoes["curtir_comentarios"].items()))
    print(f"Respostas aos comentários (24 h): {respostas or 'nenhuma'} | com mais de uma resposta do perfil: "
          f"{interacoes['duplicadas']} | Notificações lidas hoje: {interacoes['leituras_hoje']} de "
          f"{interacoes['leituras_esperadas']} vezes | curtir o comentário respondido: {curtir or 'nenhum'}")
    curtidas = " | ".join(f"{resultado}: {qtd}" for resultado, qtd in sorted(interacoes["curtidas"].items()))
    horas = f" ({', '.join(interacoes['feed_horas'])})" if interacoes.get("feed_horas") else ""
    jeito_do_feed = ("pela faixa do painel, os comentários contam" if interacoes.get("feed_pela_faixa")
                     else "limite, sem meta")
    print(f"Feed: vídeos hoje {interacoes['feed_hoje']} (número do dia {interacoes.get('feed_do_dia')}, "
          f"{jeito_do_feed}; só curtidos {interacoes.get('feed_so_curtidos', 0)}){horas} | mesmo vídeo "
          f"mais de uma vez (3 dias): {interacoes['feed_repetidos']} | curtir (24 h): {curtidas or 'nenhum'} | "
          f"lives puladas no feed (24 h): {interacoes['lives']}")
    print(f"Lives (P266): mensagens hoje {interacoes.get('lives_hoje', 0)} de {interacoes.get('lives_do_dia', 0)} "
          f"(sem aparecer nas mensagens: {interacoes.get('lives_nao_confirmadas', 0)})")
    proprio = " | ".join(f"{resultado}: {qtd}" for resultado, qtd in sorted(interacoes["proprio"].items()))
    curtidas_do_proprio = " | ".join(f"{passo}: {qtd}" for passo, qtd in sorted(interacoes["proprio_curtidas"].items()))
    print(f"Comentário no próprio vídeo (P148 2): depois do post (24 h): {proprio or 'nenhum'} | posts antigos "
          f"hoje: {interacoes['antigos_hoje']} de {interacoes.get('antigos_do_dia', POSTS_ANTIGOS_POR_DIA)} "
          f"(paradas: {interacoes['antigos_parados']}) | "
          f"curtidas (24 h): {curtidas_do_proprio or 'nenhuma'}")
    seguidores = interacoes["seguidores"]
    print(f"Seguidores (Shopee Vídeo): lidos hoje: {'sim' if seguidores['lido_hoje'] else 'não'} | em 1 dia: "
          f"{_variacao(seguidores['dia'])} | em 7 dias: {_variacao(seguidores['semana'])}")
    print(linha_das_vendas_dos_posts(vendas_dos_posts_do_robo(agora)))

    print("\n== Sobreposições (uma tarefa no horário de outra, 24 h)")
    sobre = sobreposicoes(agora)
    dia = f"das {DURANTE_O_DIA_SV[0]}h às {DURANTE_O_DIA_SV[1]}h"
    for titulo, lista in ((f"Robô na hora do descurtir ({HORA_DO_DESCURTIR_SV}h) antes de a limpeza acabar",
                           sobre["no_descurtir"]),
                          (f"Leitura das respostas fora do dia ({dia})", sobre["leituras_fora"]),
                          (f"Comentário no post antigo fora do dia ({dia})", sobre["antigo_fora"])):
        print(f"{titulo}: {len(lista)}")
        for hora, o_que in lista[:10]:
            print(f"   {hora} {o_que}")
    print(f"Leituras das respostas a menos de {int(ESPACO_DAS_RESPOSTAS_SV.total_seconds() // 3600)} h da anterior: "
          f"{len(sobre['leituras_coladas'])}" + "".join(f"\n   {antes} → {depois}"
                                                       for antes, depois in sobre["leituras_coladas"][:10]))
    rodadas = sobre["rodadas_no_descurtir"]
    print(f"Rodadas na hora do descurtir ({HORA_DO_DESCURTIR_SV}h): {len(rodadas)}"
          + (f" ({', '.join(rodadas[:8])})" if rodadas else "")
          + f" | sem chegar à limpeza: {len(sobre['sem_limpeza'])}")
    for hora, porque in sobre["sem_limpeza"][:8]:
        print(f"   {hora} {porque}")
    if sobre["pedidos_no_botao"]:
        print(f"   à parte, pedidos nos botões do painel (valem a qualquer hora): {len(sobre['pedidos_no_botao'])} - "
              + ", ".join(hora for hora, _o in sobre["pedidos_no_botao"][:10]))
    if sobre["da_rodada_de_antes"]:
        print(f"   à parte, da rodada que começou antes das {HORA_DO_DESCURTIR_SV}h (não furou a vez da limpeza): "
              f"{len(sobre['da_rodada_de_antes'])} - "
              + ", ".join(f"{hora} {o_que}" for hora, o_que in sobre["da_rodada_de_antes"][:10]))
    print("Rotinas de texto coladas (menos de "
          f"{INTERVALO_CURTO_ROTINA} min no mesmo canal): {sum(len(v) for v in sobre['rotinas_coladas'].values())}")
    for canal, pares in sobre["rotinas_coladas"].items():
        for hora_a, tipo_a, hora_b, tipo_b in pares:
            print(f"   {canal}: {hora_a} {tipo_a} → {hora_b} {tipo_b}")
    envios = ", ".join(f"{hora} {resultado}" for hora, resultado in sobre["assistente"])
    print(f"Modo assistente (24 h, só manda com o robô pausado): {envios or 'nenhum envio'}")
    print(texto_do_video_na_hora(sobre["na_hora"]))
    print(pedidos_da_ia())
    print(quem_mais_pediu_a_ia())

    print("\n== Baixador e backup")
    baixados = baixador(linhas_baixador)
    print(" | ".join(f"{evento}: {qtd}" for evento, qtd in sorted(baixados.items())) or "nenhum evento")
    backup = backup_dados.ultimo_backup()
    print(("Backup: nenhum" if backup is None else f"Backup: o último tem {backup[1]:.1f} h")
          + f" | cópia no privado do Rafael: {idade_da_copia_fora(agora)} | {senha_da_copia()}")

    pontos = sem_journal + pontos_de_atencao(erros, logs, filas, robo_sv, baixados, backup, agora, processos,
                                             rotinas_hoje, divulgacao, captura, repetidos, publico, interacoes,
                                             metas_do_dia(processos), sobre)
    pontos += alarmes_das_metades(agora) + pontos_do_total()
    print("\n== Conta nova se a principal cair (P413)")
    linhas_da_conta, pontos_da_conta = pontos_da_conta_nova()
    print("\n".join(linhas_da_conta))
    pontos += pontos_da_conta + dos_convites
    pontos, esperando = separar_o_que_espera_o_rafael(pontos, processos)
    marcas, resolvidos = lembrar_pontos(pontos, agora)
    # O que passou a esperar o Rafael não saiu "resolvido": só mudou de lista.
    resolvidos = [c for c in resolvidos if c not in {chave_do_ponto(p) for p, _o in esperando}]
    print(f"\n== Pontos de atenção ({len(pontos)})")
    for ponto in pontos:
        print(f"⚠️ {ponto} [{marcas[ponto]}]")
    if not pontos:
        print("nenhum")
    print(f"\n== Esperando o Rafael ({len(esperando)}; estão no lembrete diário dele)")
    for ponto, o_que in esperando:
        print(f"⏳ {ponto} → {o_que}")
    if not esperando:
        print("nenhum")
    print(f"\n== Resolvidos desde o checkup anterior ({len(resolvidos)})")
    for chave in resolvidos:
        print(f"✅ {chave}")
    if not resolvidos:
        print("nenhum")


if __name__ == "__main__":
    if sys.argv[1:] == ["robo-agora"]:
        print("\n".join(robo_agora()))
    else:
        main()

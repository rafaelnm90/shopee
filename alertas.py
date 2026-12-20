#!/usr/bin/env python3
"""
O aviso na hora dos erros graves, no privado do Rafael (pedido dele, P12: DECISOES.md,
Monitor, deploy e servidor). O diagnostico.yml roda, de hora em hora no servidor:

    python3 alertas.py verificar "SERVIÇOS FORA DO AR"

Cada grave é avisado uma vez e de novo só depois de REPETIR_DEPOIS, se continuar; quando
some, o Rafael recebe o "voltou ao normal". A saída (o log do Actions, que é público) tem
só o rótulo fixo de cada grave; o Claude lê a seção "Graves agora" nas retomadas e corrige
sem esperar o checkup da noite.

Os robôs já avisam na hora os graves que eles mesmos veem (conta suspensa, celular
desconectado, resposta no lugar errado, comentário sem resposta); aqui ficam os que
nenhum robô vê sozinho: robô fora do ar, disco cheio, backup atrasado, erros demais na
última hora, o robô da Shopee Vídeo sem rodar, no Motorola dele a opção que impede o
Android de cortar o pareamento desligada (o robô a lê de hora em hora: celular_robo), na
suspensão da conta, o celular dele sem ligação por falha do servidor (P155 1), e a IA dos
robôs sem resposta (_ia_parada: em 17/12/2026, a chave do Google ficou sem o crédito
pré-pago, e todos os robôs passaram horas sem a IA sem que ninguém soubesse).

O GitHub pula boa parte das rodadas agendadas do diagnóstico (em 27 e 28/10, 8 de 37), e o
aviso "na hora" chegava com horas de atraso. Por isso o bot_mestre também confere, de hora
em hora no próprio servidor, os graves que só este módulo vê (robô fora do ar, o robô da
Shopee Vídeo sem rodar, o prazo do pareamento, o celular e a IA dos robôs sem resposta):
servicos_fora + verificar(..., so=GRAVES_DO_SERVIDOR). Disco,
backup e erros o monitor de saúde do bot_mestre já confere sozinho.
"""
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta

import avisar_rafael
import backup_dados
import conta_reserva
import cursos_robo
import db
from fuso import fuso_horario

CHAVE = "alertas_graves"
REPETIR_DEPOIS = timedelta(hours=6)
DISCO_MAXIMO = 90
IDADE_MAXIMA_BACKUP_H = 26
ERROS_NA_HORA = 10
# O robô da Shopee Vídeo roda a cada 15 min no Horário do Robô (painel_shopee_video).
SEM_RODADA = timedelta(minutes=60)
# As chaves do robo_shopee_video (sem importá-lo, que traz a IA e o celular junto; o
# tests/test_alertas.py confere que são as mesmas).
CHAVE_CONFIG_SV, CHAVE_ESTADO_SV = "shopee_video", "shopee_video_robo"
# O celular do robô (celular_robo.CHAVE e celular_robo.OPCAO_DO_PRAZO, conferidas no mesmo
# teste): o prazo do pareamento que o robô leu, e até quando a leitura vale. Sem leitura
# recente (robô pausado, celular fora), não avisa nem dá o "voltou ao normal".
CHAVE_CELULAR = "celular_robo"
OPCAO_DO_PRAZO = "Desativar o tempo limite da autorização adb"
LEITURA_DO_PRAZO_VALE = timedelta(hours=3)
NOMES = {"bot_mestre_bot": "bot principal (bot_mestre)", "divulgacao_canal_bot": "da divulgação",
         "motor_userbot_bot": "do Espião e do Espelhador", "espelhador_videos_autorais_bot": "dos Autorais",
         "downloader_bot": "Baixador"}


# Na suspensão da conta o robô não pausa sem o celular, porque o Rafael pode levá-lo (pedido dele
# de 24/10). A queda que vira aviso é só a falha do servidor (P155 1): o Motorola na rede privada e
# a Depuração por Wi-Fi respondendo (o motivo da última reconexão começa com DEPURACAO_RESPONDE, o
# celular_robo.DEPURACAO_RESPONDE, conferido no tests/test_alertas.py), e a ligação sem voltar
# sozinha há CELULAR_FORA_PELO_SERVIDOR. O robô tenta reconectar a cada 15 min: a falha mais velha
# que FALHA_DO_CELULAR_VALE é de quando ele parou de tentar e não diz como está agora. Fora da
# suspensão, o robô já pausa e avisa sozinho. Escolha do Rafael (05/11, P155 1): DECISOES.md,
# Shopee Vídeo.
DEPURACAO_RESPONDE = "a Depuração por Wi-Fi responde"
CELULAR_FORA_PELO_SERVIDOR = timedelta(minutes=30)
FALHA_DO_CELULAR_VALE = timedelta(minutes=45)
CELULAR_DO_SERVIDOR = "celular_servidor"


# A IA dos robôs (as chaves do Google, api_gemini): os modelos mais baratos da cascata, uma chamada curta em
# cada um, até um responder, na chave grátis e depois na paga (P415 2). Sem resposta de nenhum, é grave; com o
# erro do crédito pré-pago, o aviso diz o que o Rafael faz (só ele põe crédito na conta dele). A grátis só no
# limite do dia (ou do minuto) não é grave: pela escolha dele ("se tiver crédito usa, senão não usa"), sem
# crédito na paga os robôs esperam a cota voltar, de madrugada.
CHAVE_DA_IA = "ia_sem_resposta"
MODELOS_DA_CONFERENCIA = 2
PISTAS_DO_CREDITO = ("sem crédito pré-pago", "faturamento")
# O que o bot_mestre confere sozinho de hora em hora (o começo da chave de cada grave); o celular
# do robô, também de 15 em 15 min (CELULAR_DO_SERVIDOR).
GRAVES_DO_SERVIDOR = ("fora:", "robo_sv", "prazo_adb", CELULAR_DO_SERVIDOR, CHAVE_DA_IA)
# A conta principal do Rafael banida pelo Telegram (conta_reserva, P412 e P413): o aviso não chega ao privado
# dela, que fecha com o banimento; o diagnóstico fica vermelho (o e-mail do GitHub), e o Claude vê na retomada.
CHAVE_DA_CONTA = "conta_principal"
# Como o diagnóstico: um serviço parado é conferido de novo depois disto, porque o systemd
# o religa sozinho em segundos e o reinício não é grave.
ESPERA_PARA_CONFIRMAR = 60


def servicos_fora(espera=ESPERA_PARA_CONFIRMAR):
    """
    Os serviços de NOMES fora do ar, conferidos duas vezes (com `espera` s entre elas), como
    o diagnóstico; None quando o systemctl não responde (aí não se sabe quem está no ar).
    """
    def fora():
        return [s for s in NOMES if subprocess.run(["systemctl", "is-active", "--quiet", f"{s}.service"],
                                                   timeout=30).returncode != 0]
    try:
        caidos = fora()
        if caidos and espera:
            time.sleep(espera)
            caidos = fora()
    except (OSError, subprocess.SubprocessError):
        return None
    return caidos


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _momento(quando):
    return quando.strftime("%Y-%m-%d %H:%M:%S")


def _disco_em_uso():
    uso = shutil.disk_usage("/")
    return uso.used * 100 // uso.total


def _erros_na_ultima_hora(agora):
    try:
        with db.conexao() as con:
            return con.execute("SELECT COUNT(*) FROM erros_logs WHERE timestamp >= ? AND origem != ?",
                               (_momento(agora - timedelta(hours=1)), "Link sem conversão")).fetchone()[0]
    except sqlite3.OperationalError:
        return 0


def _robo_sem_rodar(agora):
    """Minutos sem rodada do robô da Shopee Vídeo, quando ele devia estar rodando; senão None."""
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    if config.get("robo_pausado", True):
        return None
    try:
        if agora.replace(tzinfo=None) < datetime.strptime(config.get("robo_suspenso_ate") or "", "%Y-%m-%d %H:%M:%S"):
            return None
    except ValueError:
        pass
    # Enquanto o curso não termina, a madrugada é dele e o robô não roda (P296 1): ela não conta.
    inicio, fim = cursos_robo.horario_do_robo(config.get("robo_inicio", 9), config.get("robo_fim", 21))
    comeco = agora.replace(hour=int(inicio), minute=0, second=0, microsecond=0)
    if not (int(inicio) <= agora.hour < int(fim)) or agora - comeco < SEM_RODADA:
        return None
    ultima = (db.ler_config(CHAVE_ESTADO_SV, {}) or {}).get("ultima_rodada_em") or ""
    # Retomado há pouco, conta da retomada: a última rodada é de antes da pausa.
    ultima = max(ultima, config.get("robo_retomado_em") or "")
    try:
        parada = agora - datetime.strptime(ultima, "%Y-%m-%d %H:%M:%S").replace(tzinfo=agora.tzinfo)
    except ValueError:
        return None
    return int(parada.total_seconds() // 60) if parada > SEM_RODADA else None


def _prazo_do_pareamento(agora):
    """
    Em quantos dias o Android corta o pareamento do celular do robô, pela última leitura do
    robô (0: a opção OPCAO_DO_PRAZO ligada, sem prazo); None sem leitura recente.
    """
    dados = db.ler_config(CHAVE_CELULAR, {}) or {}
    try:
        lido_em = datetime.strptime(dados.get("prazo_lido_em") or "", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    if agora.replace(tzinfo=None) - lido_em > LEITURA_DO_PRAZO_VALE:
        return None
    prazo = dados.get("prazo_da_autorizacao")
    return prazo if isinstance(prazo, int) else None


def _suspensa(agora):
    """A conta de Shopee Vídeo está suspensa pela Shopee agora (a data que o robô guardou)?"""
    config = db.ler_config(CHAVE_CONFIG_SV, {}) or {}
    try:
        return agora.replace(tzinfo=None) < datetime.strptime(config.get("robo_suspenso_ate") or "",
                                                              "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return False


def _celular_do_robo(agora):
    """
    O celular do robô pela última reconexão dele: "ligado" (visto depois da última falha), (minutos
    fora, o motivo) na falha do servidor durante a suspensão, há CELULAR_FORA_PELO_SERVIDOR ou mais,
    ou None (fora por outro motivo, só há pouco, fora da suspensão ou sem leitura recente: não é caso
    de aviso agora, e o que foi avisado fica como está, sem o "voltou ao normal").
    """
    dados = db.ler_config(CHAVE_CELULAR, {}) or {}
    visto, falha_em = dados.get("visto_em") or "", dados.get("falha_em") or ""
    if not dados.get("pareado_em") or not visto:
        return None
    if not falha_em or falha_em <= visto:
        return "ligado"
    try:
        momento = agora.replace(tzinfo=None)
        fora = momento - datetime.strptime(visto, "%Y-%m-%d %H:%M:%S")
        idade_da_falha = momento - datetime.strptime(falha_em, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    falha = dados.get("falha") or ""
    if (fora < CELULAR_FORA_PELO_SERVIDOR or idade_da_falha > FALHA_DO_CELULAR_VALE
            or not falha.startswith(DEPURACAO_RESPONDE) or not _suspensa(agora)):
        return None
    return int(fora.total_seconds() // 60), falha


# O limite da chave grátis, que volta sozinho (api_gemini.tempo_fora).
LIMITES_DA_GRATIS = ("cota do dia", "cota do minuto")


def _ia_parada():
    """
    O motivo de a IA não responder nos modelos mais baratos da cascata que o projeto de cada chave enxerga
    (MODELOS_DA_CONFERENCIA, uma chamada curta em cada um, parando no primeiro que responde), na chave grátis, quando guardada, e
    na paga; "" quando um deles responde ou quando a grátis só está no limite dela, e None quando não
    dá para conferir (sem a chave da IA no servidor). Com as duas chaves, o motivo diz o de cada uma.
    """
    try:
        import api_gemini   # aqui dentro: o cliente da IA nasce com a chave do .env
    except Exception:
        return None
    chaves = [chave for chave, _ in api_gemini.clientes_das_chaves()]
    motivos = {}
    for chave in chaves:
        motivos[chave] = []
        for modelo in reversed(api_gemini.MODELOS_CASCATA_GEMINI):
            resposta = api_gemini.testar_modelo(modelo, com_limite=True, chave=chave)
            if resposta == "responde":
                return ""
            # O modelo que o projeto da chave não enxerga não conta: o Google tira os antigos de quem chega, e
            # o projeto da grátis criado em 20/12 não vê o mais barato da cascata. Sem esse pulo, a grátis no
            # limite do dia viraria grave ("modelo não encontrado" não é limite).
            if resposta != "modelo não encontrado":
                motivos[chave].append(resposta)
            if len(motivos[chave]) >= MODELOS_DA_CONFERENCIA:
                break
        motivos[chave] = motivos[chave] or ["modelo não encontrado"]
    if len(chaves) == 1:
        return "; ".join(dict.fromkeys(motivos[chaves[0]]))
    if all(motivo.startswith(LIMITES_DA_GRATIS) for motivo in motivos[api_gemini.GRATIS]):
        return ""
    return "; ".join(f"chave {'grátis' if chave == api_gemini.GRATIS else 'paga'}: "
                     f"{', '.join(dict.fromkeys(motivos[chave]))}" for chave in chaves)


def _texto_da_ia(motivo):
    """
    O aviso da IA sem resposta: com as duas chaves, o motivo de cada uma e onde conferir; sem o crédito
    pré-pago, o que o Rafael faz; com outro motivo, só o motivo.
    """
    if motivo.startswith("chave grátis:"):
        return (f"🚨 A IA dos robôs parou: nenhuma das duas chaves do Google (Gemini) responde ({motivo}). Confira a "
                "chave grátis em Opções do Servidor → IA 🤖 (ela pode ter sido apagada no AI Studio) e o crédito "
                "da paga no Google AI Studio (aistudio.google.com → Billing). Enquanto isso, os robôs usam os "
                "textos de reserva onde a IA faltaria.")
    if any(pista in motivo for pista in PISTAS_DO_CREDITO):
        return ("🚨 A IA dos robôs parou: a chave do Google (Gemini) está sem crédito. Para voltar, mande a chave "
                "grátis pelo bot (Opções do Servidor → IA 🤖) ou ponha crédito no Prepay: entre no Google AI Studio "
                "(aistudio.google.com) com a conta dona da chave e abra Billing (Faturamento). Enquanto isso, os "
                "robôs usam os textos de reserva onde a IA faltaria.")
    return (f"🚨 A IA dos robôs não responde (o que o Google disse: {motivo}). Os robôs usam os textos de reserva "
            "onde a IA faltaria, e o Claude investiga na próxima retomada.")


def _duracao(minutos):
    return f"{minutos} min" if minutos < 120 else f"{minutos // 60} h"


def graves(caidos=(), agora=None):
    """
    {chave: texto do aviso} dos graves de agora. caidos: os serviços fora do ar (o
    diagnóstico confere 2 vezes). Texto None: o grave não deu para conferir agora (fica
    como está, sem aviso novo nem "voltou ao normal").
    """
    agora = _agora(agora)
    achados = {}
    for servico in caidos:
        achados[f"fora:{servico}"] = (f"🚨 O robô {NOMES.get(servico, servico)} está fora do ar. O systemd tenta "
                                      "religar sozinho; se não voltar, o Claude investiga na próxima retomada.")
    disco = _disco_em_uso()
    if disco >= DISCO_MAXIMO:
        achados["disco"] = f"🚨 O disco do servidor está com {disco}% em uso. A faxina precisa rodar."
    backup = backup_dados.ultimo_backup()
    if backup is None or backup[1] > IDADE_MAXIMA_BACKUP_H:
        idade = "nenhum backup" if backup is None else f"o último tem {backup[1]:.0f} h"
        achados["backup"] = f"🚨 Backup atrasado: {idade} (o diário é às 03:40)."
    erros = _erros_na_ultima_hora(agora)
    if erros >= ERROS_NA_HORA:
        achados["erros"] = f"🚨 {erros} erros registrados na última hora. Detalhes no /status."
    parado = _robo_sem_rodar(agora)
    if parado:
        achados["robo_sv"] = (f"🚨 O robô da Shopee Vídeo está ativo e no horário, mas não roda há {parado} min. "
                              "O Claude investiga na próxima retomada.")
    # A opção fica sempre ligada (pedido do Rafael: DECISOES.md, Shopee Vídeo): sem ela, o
    # pareamento vence e o robô perde o celular.
    prazo = _prazo_do_pareamento(agora)
    if prazo is None:
        achados["prazo_adb"] = None
    elif prazo:
        achados["prazo_adb"] = (f"🚨 No Motorola do robô, a opção {OPCAO_DO_PRAZO} está desligada: sem ela, o "
                                f"Android corta o pareamento {prazo} dia(s) depois de feito e o robô perde o "
                                "celular. Ligue em Configurações → Sistema → Opções do desenvolvedor → "
                                f"{OPCAO_DO_PRAZO} (logo abaixo da Depuração por Wi-Fi).")
    celular = _celular_do_robo(agora)
    if celular is None:
        achados[CELULAR_DO_SERVIDOR] = None
    elif celular != "ligado":
        minutos, falha = celular
        achados[CELULAR_DO_SERVIDOR] = (
            f"📱 O celular do robô está sem ligação com o servidor há {_duracao(minutos)}, mas o Motorola está na "
            "rede e a Depuração por Wi-Fi responde: a falha é do servidor, não do celular. O robô tenta de novo a "
            "cada 15 min, e o Claude investiga na próxima retomada. Na suspensão, só esta falha vira aviso: se "
            f"foi você que levou o celular ou desligou a depuração, não vem aviso.\n\nO que o servidor viu: {falha}.")
    ia = _ia_parada()
    if ia is None:
        achados[CHAVE_DA_IA] = None
    elif ia:
        achados[CHAVE_DA_IA] = _texto_da_ia(ia)
    if conta_reserva.banida():
        achados[CHAVE_DA_CONTA] = (
            "🚨 A sua conta principal do Telegram foi recusada como desativada (banida). Os bots seguem postando. "
            "Abra o bot com a conta nova e fale com o Claude na conversa de sempre.")
    return achados


ROTULOS = {"disco": "disco cheio", "backup": "backup atrasado", "erros": "erros demais na última hora",
           "robo_sv": "robô da Shopee Vídeo sem rodar",
           "prazo_adb": "prazo do pareamento ligado no celular do robô",
           CELULAR_DO_SERVIDOR: "celular do robô sem ligação por falha do servidor",
           CHAVE_DA_IA: "IA dos robôs sem resposta",
           CHAVE_DA_CONTA: "conta principal do Rafael banida"}


def rotulo(chave):
    """O rótulo fixo de um grave, para o log público."""
    if chave.startswith("fora:"):
        return f"{chave[5:]} fora do ar"
    return ROTULOS.get(chave, chave)


def verificar(caidos=(), agora=None, mandar=None, so=None):
    """
    Avisa os graves novos (e de novo os que passam de REPETIR_DEPOIS) e o que voltou ao
    normal. Com so (começos de chave, como GRAVES_DO_SERVIDOR), confere só esses: os outros
    avisados ficam como estão. Devolve as chaves dos graves de agora (os conferidos).
    """
    agora = _agora(agora)
    mandar = mandar or avisar_rafael.mandar_texto

    def conferido(chave):
        return so is None or chave.startswith(tuple(so))

    atuais = {c: t for c, t in graves(caidos, agora).items() if conferido(c)}
    avisados = db.ler_config(CHAVE, {}) or {}
    for chave, texto in atuais.items():
        if texto and avisados.get(chave, "") <= _momento(agora - REPETIR_DEPOIS):
            if mandar(texto):
                avisados[chave] = _momento(agora)
    for chave in [c for c in avisados if c not in atuais and conferido(c)]:
        mandar(f"✅ Voltou ao normal: {rotulo(chave)}.")
        del avisados[chave]
    db.salvar_config(CHAVE, avisados)
    return sorted(c for c, texto in atuais.items() if texto)


def main(argumentos):
    if not argumentos or argumentos[0] != "verificar":
        print(__doc__)
        return 2
    caidos = argumentos[1].split() if len(argumentos) > 1 else []
    atuais = verificar(caidos)
    print(f"Graves agora: {len(atuais)}" + (" | " + " | ".join(rotulo(c) for c in atuais) if atuais else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

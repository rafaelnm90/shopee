"""
As punições da Shopee Vídeo e o texto da apelação de cada uma, que o robô envia sozinho
no app (Apelar aqui) ou, quando não consegue, o Rafael copia e cola. Pedidos do Rafael:
DECISOES.md, Shopee Vídeo.

O caminho:
- o robô (robo_shopee_video.py) lê no Motorola a tela Saúde do Vídeo, uma vez por dia,
  quando acha uma punição nova nas Notificações, quando acha a suspensão da conta e
  pelo botão Gerar Apelação ⚖️; cada punição entra na tabela shopee_video_punicoes, com
  o vídeo (título e data do post) e o texto que a IA escreveu (gerar_texto);
- desde 30/11/2026 (pedido do Rafael), o robô recorre sozinho de cada punição nova com o
  Apelar aqui: escreve o texto na Razão para apelar e envia (guardar com
  recorrida_pelo_robo), e avisa uma vez no privado (aviso_do_recurso);
- o que ele não consegue enviar fica pendente: o bot_mestre (painel_shopee_video, lembrar)
  manda no privado o aviso com o texto para colar e o repete de hora em hora, a qualquer
  hora, como as perguntas do Claude, até o Rafael tocar em Já recorri ou Não vou recorrer;
  se a Saúde do Vídeo mostrar que ela já foi recorrida, para também;
- o vídeo de Produto Irrelevante com o recurso recusado (ou o Não vou recorrer), o postado
  pelo robô e também o que ele não postou, é apagado por ele no Perfil, conferido pelo título
  da punição (para_apagar, P183 2 e P351 1);
- Relatório Geral 📊 → Saúde da Shopee Vídeo 🩺 mostra as punições (texto_saude).

O texto só diz o que é verdade: punição por propriedade intelectual de vídeo que veio de
outro canal nunca ganha texto dizendo que o vídeo é dele; ganha o texto sem autoria
(texto_sem_autoria: afiliado, o produto vendido na própria Shopee), e o aviso diz de onde
veio o vídeo. Nenhum texto pede a revisão: o recurso já é o pedido, e os 200 caracteres vão
para os fatos que a pessoa da Shopee confere na tela (so_os_fatos). Na punição de Produto
Irrelevante, a IA compara os quadros do vídeo com a foto do anúncio (comparar): o texto diz em
que segundo o produto aparece de perto e o que é igual, detalhe por detalhe, e o que não bate vai
só ao aviso do Rafael. Os recursos com resposta vão junto, para a IA aprender com eles
(exemplos_dos_recursos). O que cada resposta da Shopee ensinou: licoes_recursos.md.

Os pontos de penalidade também dizem quantos posts por dia o robô e o modo assistente fazem
(a escada da P144 e da P145, faixa_pelos_pontos): de 0 a 3, a faixa do painel; acima, uma
parte dela com um teto, até os pontos baixarem (recurso aceito) ou zerarem, no começo de
cada trimestre (pontos_de_agora).
"""
import html
import io
import json
import logging
import math
import os
import re
import shutil
from datetime import datetime, timedelta

import db
import videos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

INTERVALO = timedelta(hours=1)
# O campo "Razão para apelar" do app aceita até 200 caracteres.
TAMANHO_DO_TEXTO = 200
# A Saúde do Vídeo mostra as violações dos últimos 30 dias.
DIAS_DA_SAUDE = 30
# Status da apelação, como o app escreve.
NAO_RECORRIDO = "Não Recorrido"
# Punições sem recurso com o texto na tela Saúde da Shopee Vídeo (cabe na mensagem do Telegram).
PENDENTES_NA_TELA = 5
# O que o Rafael decidiu (ou o app mostrou) sobre cada punição.
PENDENTE, RECORRIDA, NAO_VAI, ENCERRADA = "pendente", "recorrida", "nao_vai", "encerrada"
# O recurso deu certo: a Shopee marca "Bem-sucedido" ou tira a punição da Saúde do Vídeo
# (com isso os pontos baixam, e a suspensão que dependia deles some). Saiu da lista por ter
# mais de 30 dias: fora da janela.
ACEITA, RETIRADA, FORA_DA_JANELA, RECUSADA = "aceita", "retirada", "fora_da_janela", "recusada"
SUMIU = "sumiu"                         # saiu da lista, e os pontos não caíram: não dá para dizer que o recurso deu certo
ROTULOS = {PENDENTE: "⏳ não recorrida (lembrando de hora em hora)", RECORRIDA: "✅ recorrida",
           NAO_VAI: "🚫 você escolheu não recorrer", ENCERRADA: "⌛ o prazo do recurso acabou",
           ACEITA: "🎉 recurso aceito", RETIRADA: "🎉 a Shopee tirou a punição (recurso aceito)",
           FORA_DA_JANELA: "📅 saiu dos últimos 30 dias", RECUSADA: "❌ a Shopee não aceitou o recurso",
           SUMIU: "🔎 saiu da lista da Shopee, sem o resultado do recurso"}
# Depois do Já recorri, o robô olha a Saúde do Vídeo de hora em hora até sair o resultado
# (escolha do Rafael em 24/10, P6), por até estes dias: o Já recorri tocado sem o recurso
# enviado não deixa o robô olhando para sempre.
DIAS_ESPERANDO_O_RESULTADO = 7
HORAS_PARA_APAGAR = 48                  # o Telegram só deixa apagar a mensagem até aí
# A escala dos pontos de penalidade na Saúde do Vídeo (0 a 15, Motorola em 24/10/2026) e,
# como o Rafael explicou (24/10/2026), com quantos a Shopee suspende as postagens: com 5
# não há suspensão, com 6 há; o recurso aceito tira os pontos da punição.
PONTOS_DA_ESCALA = 15
PONTOS_DA_SUSPENSAO = 6
# A tabela oficial (Central de Ajuda do Afiliado, "Acompanhe a Saúde da conta e os indicadores
# de seus vídeos", lida em 03/11/2026): a partir de quantos pontos, quantos dias sem postar
# (None = para sempre). Os pontos zeram no começo de cada trimestre (MESES_DO_TRIMESTRE).
BANIMENTOS = ((15, None), (12, 30), (9, 7), (6, 3))
MESES_DO_TRIMESTRE = (1, 4, 7, 10)
# A quantos dias de os pontos zerarem o que é mais forte passa a esperar (falta_pouco_para_zerar).
DIAS_ATE_ZERAR = 10
# A escada dos posts por dia pelos pontos (P144 e P145, escolhas do Rafael em 03/11/2026):
# de 0 a 3 pontos, a faixa do painel; acima, (a partir de quantos pontos, a parte da faixa do
# painel, o teto por dia). A parte é sempre da faixa que o Rafael pôs no painel, não do teto do
# degrau anterior: de 4 a 5, a metade; de 6 a 8, a metade da metade. Sem parte, a faixa inteira
# até o teto; teto 0, nenhum post até os pontos zerarem. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
ESCADA_DOS_PONTOS = ((12, None, 0), (9, None, 2), (6, 0.25, 6), (4, 0.5, 8))
NOMES_DAS_PARTES = {0.5: "metade da sua faixa", 0.25: "um quarto da sua faixa"}
# Com estes pontos ou mais, só o produto do vídeo vai ao post: sem os produtos a mais (P145).
PONTOS_SO_O_PRODUTO_DO_VIDEO = 4
# Onde o robô guarda a última leitura da Saúde do Vídeo (saude_pontos e saude_lida_em): a
# CHAVE_ESTADO do robo_shopee_video, lida aqui também pelo modo assistente, que não importa o robô.
CHAVE_DA_SAUDE = "shopee_video_robo"
# Fontes que são vídeos do próprio Rafael: só nelas o texto pode dizer que o vídeo é dele.
FONTES_PROPRIAS = ("autorais",)
CALLBACK_RECORRI, CALLBACK_NAO_VAI = "apel_ok:", "apel_nao:"
# A punição por produto que não é o do vídeo: o app escreve "Produto Irrelevante" (a regra 2
# das diretrizes, conteúdo irrelevante). A Central de Ajuda pede que o vídeo marcado assim seja
# apagado; senão, a conta pode ser banida.
PUNICAO_DE_PRODUTO = "irrelevante"
# O vídeo marcado como Produto Irrelevante sai depois do recurso recusado ou do Não vou recorrer
# (P183 2 e P185 1): o robô o apaga no Perfil, conferido pelo título (robo_shopee_video.
# apagar_os_recusados, pelo caminho do vídeo do Rafael de 30/11/2026), o que ele postou e também o
# que ele não postou (o do modo assistente ou o postado à mão, P351 1), pelo título lido na
# punição. A punição sem o título fica com o Rafael. Nunca enquanto outra punição do mesmo vídeo
# espera o recurso ou teve o recurso aceito: o vídeo pode voltar. Depois de TENTATIVAS_DE_APAGAR
# tentativas sem apagar, o robô para e pede ao Rafael. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
SITUACOES_PARA_APAGAR = (RECUSADA, NAO_VAI)
SITUACOES_QUE_GUARDAM_O_VIDEO = (PENDENTE, RECORRIDA, ACEITA, RETIRADA, SUMIU)
TENTATIVAS_DE_APAGAR = 3
CAMINHO_PARA_APAGAR = ("Perfil em Shopee Vídeo → Vídeos → o vídeo com \"Removido por violar as diretrizes da "
                       "comunidade\" → Excluir → Confirmar")


def _momento(agora=None):
    return (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")


# --- Os pontos e a escada dos posts por dia ---

def inicio_do_trimestre(agora=None):
    """O começo do trimestre de agora: a Shopee zera os pontos no 1º de janeiro, abril, julho e outubro."""
    agora = agora or datetime.now(fuso_horario)
    mes = max(m for m in MESES_DO_TRIMESTRE if m <= agora.month)
    return agora.replace(month=mes, day=1, hour=0, minute=0, second=0, microsecond=0)


def _proximo_trimestre(agora=None):
    """O começo do trimestre seguinte: a hora em que os pontos zeram de novo."""
    inicio = inicio_do_trimestre(agora)
    mes = inicio.month + 3
    return inicio.replace(year=inicio.year + (mes > 12), month=(mes - 1) % 12 + 1)


def quando_zeram(agora=None):
    """O dia em que os pontos zeram de novo ("01/01"): o começo do trimestre seguinte."""
    return _proximo_trimestre(agora).strftime("%d/%m")


def pontos_de_agora(estado=None, agora=None):
    """
    Os pontos de penalidade da última leitura da Saúde do Vídeo (estado: o do robô; sem ele, lido
    do banco). Sem leitura, 0; a leitura de antes do começo do trimestre também vale 0, porque
    a Shopee zera os pontos nesse dia.
    """
    estado = (db.ler_config(CHAVE_DA_SAUDE, {}) or {}) if estado is None else estado
    lida = str(estado.get("saude_lida_em") or "")
    try:
        pontos = max(0, int(estado.get("saude_pontos")))
    except (TypeError, ValueError):
        return 0
    if lida[:10] < inicio_do_trimestre(agora).strftime("%Y-%m-%d"):
        return 0
    return pontos


def falta_pouco_para_zerar(agora=None):
    """
    A conta está com os pontos da suspensão (o Nível 0 na hora, artigo 224365 da Central de Ajuda), e eles zeram em até
    DIAS_ATE_ZERAR dias: o vídeo mais forte rende mais depois do que agora (videos_dos_campeoes).
    """
    agora = agora or datetime.now(fuso_horario)
    return (_proximo_trimestre(agora) - agora <= timedelta(days=DIAS_ATE_ZERAR)
            and pontos_de_agora(agora=agora) >= PONTOS_DA_SUSPENSAO)


def degrau_dos_pontos(pontos):
    """O degrau da escada para estes pontos, (a partir de, parte da faixa, teto), ou None (a faixa do painel)."""
    for degrau in ESCADA_DOS_PONTOS:
        if pontos >= degrau[0]:
            return degrau
    return None


def faixa_pelos_pontos(piso, topo, pontos):
    """
    A faixa de posts por dia pelos pontos: (piso, topo, teto). Até 3 pontos, a do painel, sem teto
    (None); acima, a parte dela que o degrau diz (arredondada para cima, pelo menos 1), e o que passa
    do teto vira o teto: a faixa vai do mínimo até o teto, e o sorteio do dia corre nela inteira
    (pedido do Rafael, 03/11: "sempre pensando na faixa"). Mínimo acima do teto, só o teto.
    """
    degrau = degrau_dos_pontos(pontos)
    if not degrau:
        return piso, topo, None
    _a_partir, parte, teto = degrau
    if parte:
        piso, topo = (max(1, math.ceil(n * parte)) if n else n for n in (piso, topo))
    if teto:
        piso, topo = (min(n, teto) if n else n for n in (piso, topo))
    return piso, topo, teto


def quantos_pelos_pontos(semente, dia, piso, topo, pontos):
    """Quantos posts o dia faz: o sorteio de sempre, na faixa pelos pontos (já limitada pelo teto)."""
    from motor_filas import sortear_teto_do_dia
    piso, topo, teto = faixa_pelos_pontos(piso, topo, pontos)
    if teto == 0:
        return 0
    return sortear_teto_do_dia(semente, dia, piso, topo)


def rotulo_dos_pontos(pontos, agora=None, piso=None, topo=None):
    """
    A linha dos painéis com o porquê da faixa menor ("" de 0 a 3 pontos): os pontos, o degrau, a
    faixa que fica com a faixa do painel (piso e topo, quando vêm) e quando os pontos zeram.
    """
    degrau = degrau_dos_pontos(pontos)
    if not degrau:
        return ""
    zeram = quando_zeram(agora)
    if degrau[2] == 0:
        return (f"⛔ Pelos pontos de penalidade (<b>{pontos}</b>): nenhum post até os pontos baixarem "
                f"(recurso aceito) ou zerarem em <b>{zeram}</b>")
    parte = f"{NOMES_DAS_PARTES[degrau[1]]}, " if degrau[1] else ""
    fica = ""
    if piso:
        de, ate, _teto = faixa_pelos_pontos(piso, topo, pontos)
        fica = f" (fica <b>{de} a {ate}</b>)" if ate and ate > de else f" (fica <b>{de}</b>)"
    return (f"⚠️ Pelos pontos de penalidade (<b>{pontos}</b>): {parte}até <b>{degrau[2]} por dia</b>{fica}, só "
            f"com o produto do vídeo, até os pontos baixarem (recurso aceito) ou zerarem em <b>{zeram}</b>")


def aviso_acima_do_teto(feitos, teto, pontos, oque="rascunhos"):
    """
    O aviso do Preparar 1 Agora e do Postar Agora quando o dia já chegou ao teto pelos pontos
    (o botão continua valendo: é pedido do Rafael). "" sem teto ou abaixo dele.
    """
    if pontos < PONTOS_SO_O_PRODUTO_DO_VIDEO or feitos < teto:
        return ""
    return (f"\n\n⚠️ Hoje já foram <b>{feitos}</b> {oque}, e o teto pelos pontos de penalidade ({pontos}) é "
            f"<b>{teto}</b> por dia: este passa do teto.")


def nota_dos_pontos(pontos):
    """O que estes pontos querem dizer, pela tabela oficial: a restrição e o próximo degrau."""
    for minimo, dias in BANIMENTOS:
        if pontos >= minimo:
            atual = "banimento para sempre" if dias is None else f"cada alerta novo, {dias} dias sem postar"
            break
    else:
        atual = "nenhuma restrição"
    proximo = next(((m, d) for m, d in sorted(BANIMENTOS) if m > pontos), None)
    if not proximo:
        return atual
    m, d = proximo
    return f"{atual}; com {m}, " + ("banimento para sempre" if d is None else f"{d} dias sem postar")


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_punicoes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, chave TEXT UNIQUE, tipo TEXT, data_punicao TEXT, "
                "status_app TEXT, titulo TEXT, postado_em TEXT, rascunho INTEGER, fonte TEXT, texto TEXT, "
                "observacao TEXT, situacao TEXT, criada TEXT, lida_em TEXT, ultimo_aviso TEXT, "
                "avisos INTEGER DEFAULT 0, recorrida_em TEXT, mensagens TEXT, recorrida_por TEXT, apagado_em TEXT, "
                "apagar_tentativas INTEGER DEFAULT 0)")
    # As colunas que vieram depois entram na tabela que já existe no servidor.
    existentes = {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_punicoes)")}
    for coluna, tipo in (("recorrida_em", "TEXT"), ("mensagens", "TEXT"), ("recorrida_por", "TEXT"),
                         ("apagado_em", "TEXT"), ("apagar_tentativas", "INTEGER DEFAULT 0")):
        if coluna not in existentes:
            con.execute(f"ALTER TABLE shopee_video_punicoes ADD COLUMN {coluna} {tipo}")


COLUNAS = ("id", "chave", "tipo", "data_punicao", "status_app", "titulo", "postado_em", "rascunho", "fonte",
           "texto", "observacao", "situacao", "criada", "lida_em", "ultimo_aviso", "avisos", "recorrida_em",
           "mensagens", "recorrida_por", "apagado_em", "apagar_tentativas")
# Quem enviou o recurso que o robô mandou sozinho (recorrida_por); o Já recorri do Rafael deixa vazio.
PELO_ROBO = "robô"


def _ler(linhas):
    return [dict(zip(COLUNAS, linha)) for linha in linhas]


def chave(tipo, data_punicao):
    """Uma punição é o tipo e a data dela, como a Saúde do Vídeo mostra."""
    return f"{' '.join(str(tipo).split())}|{' '.join(str(data_punicao).split())}"


def recorrida_no_app(status_app):
    return bool(status_app) and status_app.strip().casefold() != NAO_RECORRIDO.casefold()


def aceita_no_app(status_app):
    """O app marca o recurso aceito como "Bem-sucedido"."""
    return "sucedid" in (status_app or "").casefold() and "mal" not in (status_app or "").casefold()


def recusada_no_app(status_app):
    """O recurso que a Shopee não aceitou: "Recusado" (visto em 26/12/2026) ou as outras formas comuns."""
    texto = (status_app or "").casefold()
    return any(palavra in texto for palavra in ("malsucedid", "mal-sucedid", "recusad", "rejeitad", "negad",
                                                "reprovad", "falhou", "não aceit"))


def situacao_de(tipo, data_punicao):
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute("SELECT situacao FROM shopee_video_punicoes WHERE chave = ?",
                            (chave(tipo, data_punicao),)).fetchone()
        return linha[0] if linha else None


def conhecida(tipo, data_punicao):
    """A punição já está na tabela? (o robô não precisa abrir o vídeo dela de novo)"""
    with db.conexao() as con:
        _criar_tabela(con)
        return con.execute("SELECT 1 FROM shopee_video_punicoes WHERE chave = ?",
                           (chave(tipo, data_punicao),)).fetchone() is not None


def guardar(tipo, data_punicao, status_app, titulo="", postado_em="", rascunho=None, fonte="", texto="",
            observacao="", pode_apelar=True, agora=None, recorrida_pelo_robo=False):
    """
    Guarda uma punição nova, ou atualiza o status do app de uma conhecida. A que já foi
    recorrida no app nunca é lembrada; a pendente que o app mostra recorrida para de
    ser lembrada, e o robô passa a esperar o resultado dela, como no Já recorri; a que
    não tem mais o Apelar aqui (prazo acabou) também não é lembrada.
    A nova que o robô acabou de recorrer (recorrida_pelo_robo) entra já recorrida, com a
    hora, e nunca é lembrada: o robô a guarda depois do Enviar, e o bot_mestre não chega
    a ver a punição pendente. Devolve o id.
    """
    k = chave(tipo, data_punicao)
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute("SELECT id, situacao FROM shopee_video_punicoes WHERE chave = ?", (k,)).fetchone()
        if linha:
            ident, situacao = linha
            if situacao == SUMIU:
                situacao = PENDENTE         # voltou para a lista
            if situacao == PENDENTE and recorrida_no_app(status_app):
                situacao = RECORRIDA
            if aceita_no_app(status_app) and situacao not in (RETIRADA, FORA_DA_JANELA):
                situacao = ACEITA
            elif recusada_no_app(status_app) and situacao in (PENDENTE, RECORRIDA):
                situacao = RECUSADA
            con.execute("UPDATE shopee_video_punicoes SET status_app = ?, situacao = ?, lida_em = ?, "
                        "recorrida_em = COALESCE(recorrida_em, ?) WHERE id = ?",
                        (status_app, situacao, _momento(agora), _momento(agora) if situacao == RECORRIDA else None, ident))
            return ident
        situacao = (ACEITA if aceita_no_app(status_app) else RECUSADA if recusada_no_app(status_app)
                    else RECORRIDA if recorrida_no_app(status_app) or recorrida_pelo_robo
                    else PENDENTE if pode_apelar else ENCERRADA)
        cursor = con.execute(
            "INSERT INTO shopee_video_punicoes (chave, tipo, data_punicao, status_app, titulo, postado_em, rascunho, "
            "fonte, texto, observacao, situacao, criada, lida_em, recorrida_em, recorrida_por) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (k, tipo, data_punicao, status_app, titulo, postado_em, rascunho, fonte, texto, observacao, situacao,
             _momento(agora), _momento(agora), _momento(agora) if recorrida_pelo_robo else None,
             PELO_ROBO if recorrida_pelo_robo else None))
        return cursor.lastrowid


def pegar(ident):
    with db.conexao() as con:
        _criar_tabela(con)
        return next(iter(_ler(con.execute(f"SELECT {', '.join(COLUNAS)} FROM shopee_video_punicoes WHERE id = ?",
                                          (ident,)).fetchall())), None)


def todas():
    """Da mais nova para a mais velha (pela ordem em que o robô achou)."""
    with db.conexao() as con:
        _criar_tabela(con)
        return _ler(con.execute(f"SELECT {', '.join(COLUNAS)} FROM shopee_video_punicoes ORDER BY id DESC").fetchall())


def marcar(ident, situacao, agora=None):
    """
    O Rafael tocou em Já recorri ou Não vou recorrer: o lembrete para. False se já não
    estava pendente. Já recorri guarda a hora: o robô passa a esperar o resultado.
    """
    with db.conexao() as con:
        _criar_tabela(con)
        cursor = con.execute("UPDATE shopee_video_punicoes SET situacao = ?, recorrida_em = ? WHERE id = ? AND "
                             "situacao = ?", (situacao, _momento(agora) if situacao == RECORRIDA else None, ident,
                                              PENDENTE))
        return cursor.rowcount > 0


def esperando_resultado(agora=None):
    """
    As punições que o Rafael recorreu (Já recorri) há menos de DIAS_ESPERANDO_O_RESULTADO
    dias e ainda sem resultado: o robô olha a Saúde do Vídeo de hora em hora por elas.
    """
    corte = _momento((agora or datetime.now(fuso_horario)) - timedelta(days=DIAS_ESPERANDO_O_RESULTADO))
    return [p for p in todas() if p["situacao"] == RECORRIDA and (p["recorrida_em"] or "") >= corte]


# --- O vídeo de Produto Irrelevante que o robô apaga (P183 2, P185 1 e P351 1) ---

def _titulo_que_conta(titulo):
    """O título sem espaços repetidos e sem a diferença de maiúsculas: o mesmo vídeo em duas punições."""
    return " ".join(str(titulo or "").split()).casefold()


def mesmo_video(p, q):
    """As duas punições são do mesmo vídeo? Pelo rascunho do robô, pelo título ou pela hora do post."""
    if p.get("rascunho") and p.get("rascunho") == q.get("rascunho"):
        return True
    titulo = _titulo_que_conta(p.get("titulo"))
    if titulo and titulo == _titulo_que_conta(q.get("titulo")):
        return True
    return bool(p.get("postado_em")) and p.get("postado_em") == q.get("postado_em")


def para_apagar():
    """
    As punições cujo vídeo o robô apaga agora, da mais velha para a mais nova, uma por vídeo: Produto
    Irrelevante, com o recurso recusado ou o Não vou recorrer (SITUACOES_PARA_APAGAR) e com o título, que ele confere
    no vídeo antes de apagar (robo_apaga: o vídeo postado por ele e também o que ele não postou, P351 1); ainda não
    apagado e com menos de TENTATIVAS_DE_APAGAR tentativas. Nunca enquanto outra punição do mesmo vídeo espera o
    recurso ou teve o recurso aceito (SITUACOES_QUE_GUARDAM_O_VIDEO), nem enquanto uma punição sem título (de que não
    se sabe o vídeo) espera.
    """
    lista = todas()
    if any(q["situacao"] in (PENDENTE, RECORRIDA) and not (q["titulo"] or "").strip() for q in lista):
        return []
    escolhidas = []
    for p in lista[::-1]:
        if (not robo_apaga(p) or p["situacao"] not in SITUACOES_PARA_APAGAR or p["apagado_em"]
                or (p["apagar_tentativas"] or 0) >= TENTATIVAS_DE_APAGAR):
            continue
        if any(q["id"] != p["id"] and mesmo_video(p, q) and (q["situacao"] in SITUACOES_QUE_GUARDAM_O_VIDEO
                                                            or q["apagado_em"]) for q in lista):
            continue
        if any(mesmo_video(p, e) for e in escolhidas):
            continue
        escolhidas.append(p)
    return escolhidas


def marcar_apagado(p, agora=None):
    """O robô apagou o vídeo: todas as punições do mesmo vídeo ficam com a hora, e ele não tenta de novo."""
    momento = _momento(agora)
    with db.conexao() as con:
        _criar_tabela(con)
        for q in todas():
            if q["id"] == p["id"] or mesmo_video(p, q):
                con.execute("UPDATE shopee_video_punicoes SET apagado_em = ? WHERE id = ?", (momento, q["id"]))


def contar_tentativa_de_apagar(p, de_vez=False):
    """
    Mais uma tentativa de apagar que não deu certo; de_vez: a que não adianta repetir (o robô para já, como na
    última). Devolve quantas já foram.
    """
    with db.conexao() as con:
        _criar_tabela(con)
        if de_vez:
            con.execute("UPDATE shopee_video_punicoes SET apagar_tentativas = MAX(COALESCE(apagar_tentativas, 0), ?) "
                        "WHERE id = ?", (TENTATIVAS_DE_APAGAR, p["id"]))
        else:
            con.execute("UPDATE shopee_video_punicoes SET apagar_tentativas = COALESCE(apagar_tentativas, 0) + 1 "
                        "WHERE id = ?", (p["id"],))
        return con.execute("SELECT apagar_tentativas FROM shopee_video_punicoes WHERE id = ?",
                           (p["id"],)).fetchone()[0]


def _data(data_punicao):
    try:
        return datetime.strptime(" ".join(str(data_punicao).split()), "%d/%m/%Y %H:%M:%S").replace(tzinfo=fuso_horario)
    except ValueError:
        return None


def juntar_as_renovadas(vistas, agora=None):
    """
    A Shopee, ao recusar o recurso, troca a data da punição na lista pela da recusa: a de antes some, e a mesma volta como se fosse nova.
    Em 26/12/2026, a que sumiu virou "deu certo" no privado do Rafael, com o recurso recusado. Depois de uma leitura completa da lista
    (vistas: as chaves dela), as duas viram uma só: a guardada leva a data, o status e a situação de agora, e a repetida sai. Devolve
    as que mudaram, para o aviso do resultado.
    """
    lista, renovadas = todas(), []
    for nova in lista:
        if nova["chave"] not in vistas or nova["situacao"] not in (RECUSADA, ACEITA, RECORRIDA):
            continue
        antiga = next((p for p in lista if p["id"] < nova["id"] and p["chave"] not in vistas and p["tipo"] == nova["tipo"]
                       and p["situacao"] in (PENDENTE, RECORRIDA, RETIRADA, SUMIU) and mesmo_video(p, nova)), None)
        if not antiga:
            continue
        with db.conexao() as con:
            con.execute("DELETE FROM shopee_video_punicoes WHERE id = ?", (nova["id"],))
            con.execute("UPDATE shopee_video_punicoes SET chave = ?, data_punicao = ?, status_app = ?, situacao = ?, lida_em = ? "
                        "WHERE id = ?", (nova["chave"], nova["data_punicao"], nova["status_app"], nova["situacao"], _momento(agora),
                                         antiga["id"]))
        renovadas.append(pegar(antiga["id"]))
    return renovadas


def retirar_ausentes(vistas, agora=None, cairam=True):
    """
    Depois de uma leitura completa da Saúde do Vídeo: a punição guardada que não está
    mais na lista saiu. Com menos de 30 dias, a Shopee a tirou (recurso aceito), se os pontos
    caíram (cairam); sem eles caírem, ela só sumiu (SUMIU). Com mais, saiu da janela. Devolve
    as que o Rafael esperava (pendentes ou recorridas) e que saíram, para o aviso.
    """
    agora = agora or datetime.now(fuso_horario)
    retiradas = []
    for p in todas():
        if p["chave"] in vistas or p["situacao"] in (RETIRADA, FORA_DA_JANELA):
            continue
        data = _data(p["data_punicao"])
        recente = data is None or agora - data < timedelta(days=DIAS_DA_SAUDE - 1)
        nova = (RETIRADA if cairam else SUMIU) if recente else FORA_DA_JANELA
        with db.conexao() as con:
            con.execute("UPDATE shopee_video_punicoes SET situacao = ?, lida_em = ? WHERE id = ?",
                        (nova, _momento(agora), p["id"]))
        if recente and p["situacao"] in (PENDENTE, RECORRIDA):
            retiradas.append(dict(p, situacao=nova))
    return retiradas


def vencidas(agora=None):
    """As pendentes que ainda não foram avisadas ou cujo último aviso tem 1 h ou mais."""
    limite = _momento((agora or datetime.now(fuso_horario)) - INTERVALO)
    return [p for p in todas()[::-1]
            if p["situacao"] == PENDENTE and (not p["ultimo_aviso"] or p["ultimo_aviso"] <= limite)]


def resolvidas_com_avisos(agora=None):
    """
    As que a leitura da Saúde viu resolvidas (o recurso já no app, o resultado dele) e ainda têm no privado avisos que pedem para
    recorrer, das últimas HORAS_PARA_APAGAR (o que o Telegram deixa apagar). A decidida num botão não guarda mais nenhum.
    """
    limite = _momento((agora or datetime.now(fuso_horario)) - timedelta(hours=HORAS_PARA_APAGAR))
    return [p for p in todas()[::-1]
            if p["situacao"] != PENDENTE and (p["ultimo_aviso"] or "") >= limite and json.loads(p["mensagens"] or "[]")]


def marcar_aviso(ident, agora=None, mensagem=None):
    """O aviso saiu; mensagem: o id dele no privado, para apagar quando o Rafael decidir."""
    with db.conexao() as con:
        _criar_tabela(con)
        linha = con.execute("SELECT mensagens FROM shopee_video_punicoes WHERE id = ?", (ident,)).fetchone()
        mensagens = json.loads((linha[0] if linha else None) or "[]")
        if type(mensagem) is int:
            mensagens.append(mensagem)
        con.execute("UPDATE shopee_video_punicoes SET ultimo_aviso = ?, avisos = COALESCE(avisos, 0) + 1, "
                    "mensagens = ? WHERE id = ?", (_momento(agora), json.dumps(mensagens), ident))


def mensagens_de(ident):
    """Os ids, no privado, do aviso e dos lembretes da punição."""
    p = pegar(ident)
    return json.loads((p or {}).get("mensagens") or "[]")


def guardar_mensagens(ident, mensagens):
    with db.conexao() as con:
        _criar_tabela(con)
        con.execute("UPDATE shopee_video_punicoes SET mensagens = ? WHERE id = ?", (json.dumps(mensagens), ident))


# --- O aviso no privado ---

def texto_para_copiar(p):
    """
    O texto do recurso da punição: o guardado (so_os_fatos: os textos de antes pediam a revisão)
    ou, na de propriedade intelectual de vídeo de outro canal guardada sem texto, o texto sem
    autoria pelo título (P31).
    """
    if p.get("texto"):
        return so_os_fatos(p["texto"])
    if not so_com_autoria_verdadeira(p.get("tipo"), p.get("fonte")):
        return texto_sem_autoria(titulo=p.get("titulo") or "")
    return ""


def de_produto(tipo):
    """A punição é a do produto irrelevante, cujo vídeo precisa ser apagado?"""
    return PUNICAO_DE_PRODUTO in (tipo or "").casefold()


def robo_apaga(p):
    """
    O robô apaga sozinho o vídeo desta punição, se ela não sair pelo recurso? A de produto irrelevante com o título,
    que ele confere na legenda do vídeo antes do Excluir: o vídeo que ele postou (P183 2) e também o que ele não
    postou, o do modo assistente ou o postado à mão (P351 1). Sem o título, não há como conferir: o Rafael apaga.
    """
    return de_produto(p.get("tipo")) and bool((p.get("titulo") or "").strip())


def pedido_para_apagar(p):
    """
    Texto simples para a hora em que o vídeo da punição p pode ser apagado (Não vou recorrer ou
    o recurso recusado): só na punição de produto irrelevante; nas outras, nada. Com o título, o
    robô o apaga sozinho (robo_apaga); sem ele, o Rafael apaga à mão.
    """
    if not de_produto(p.get("tipo")):
        return ""
    if robo_apaga(p):
        return ("🗑️ O vídeo marcado como Produto Irrelevante sai na próxima leitura da Saúde do Vídeo: o robô o apaga "
                "sozinho no Perfil, depois de conferir que a legenda do vídeo é o título da punição, e te avisa aqui.")
    return ("🗑️ A Shopee pede que o vídeo marcado como Produto Irrelevante seja apagado: pode apagar agora. A punição "
            "veio sem o título do vídeo, e o robô só apaga conferindo o título; este, apague à mão: "
            f"{CAMINHO_PARA_APAGAR}.")


def aviso_do_recurso(p):
    """O aviso, uma vez só, do recurso que o robô enviou sozinho: a punição, o vídeo e o texto enviado."""
    linhas = [f"⚖️ Robô da Shopee Vídeo: recorri sozinho da punição {p['tipo']} ({p['data_punicao']})."]
    if p.get("titulo"):
        linhas.append(f"🎬 Vídeo: {p['titulo'][:150]}")
    if p.get("postado_em"):
        linhas.append(f"📅 Postado em: {p['postado_em']}")
    texto = texto_para_copiar(p)
    linhas += ["", f"✍️ O que escrevi em Razão para apelar ({len(texto)} de {TAMANHO_DO_TEXTO} caracteres):", texto]
    if p.get("observacao"):
        linhas += ["", f"🔎 {p['observacao']}"]
    linhas += ["", "O recurso já está com a Shopee. Eu leio o resultado na Saúde do Vídeo e te conto."]
    if de_produto(p["tipo"]):
        linhas += ["", "🗑️ O vídeo fica no Perfil enquanto o recurso está em análise. "
                   + ("Se a Shopee recusar, eu o apago sozinho, conferindo o título." if robo_apaga(p) else
                      "A punição veio sem o título do vídeo: se a Shopee recusar, eu te aviso para apagar à mão.")]
    return "\n".join(linhas)


def montar_aviso(p):
    """O aviso em HTML: a punição, o vídeo, o texto para copiar com um toque e onde colar."""
    avisos = p.get("avisos") or 0
    topo = ("⚖️ <b>A Shopee puniu um vídeo seu: dá para recorrer</b>" if not avisos
            else f"🔔 <b>Lembrete {avisos + 1}: a punição da Shopee Vídeo ainda espera o recurso</b>")
    linhas = [topo, "", f"🚫 <b>Punição:</b> {html.escape(p['tipo'])} ({html.escape(p['data_punicao'])})"]
    if p["titulo"]:
        linhas.append(f"🎬 <b>Vídeo:</b> {html.escape(p['titulo'][:150])}")
    if p["postado_em"]:
        linhas.append(f"📅 <b>Postado em:</b> {html.escape(p['postado_em'])}")
    if p["observacao"]:
        linhas += ["", f"ℹ️ {html.escape(p['observacao'])}"]
    texto = texto_para_copiar(p)
    if texto:
        linhas += ["", f"👇 Toque no texto para copiar ({len(texto)} de {TAMANHO_DO_TEXTO} caracteres):",
                   f"<code>{html.escape(texto)}</code>"]
    linhas += ["", "📲 No app: Notificações (ou Eu → Criadores &amp; Afiliados → Saúde do Vídeo) → o vídeo → "
                   "<b>Apelar aqui</b> → cole em Razão para apelar → <b>Enviar</b>. Não apague o vídeo enquanto o "
                   "recurso estiver em análise."]
    if de_produto(p["tipo"]):
        linhas += ["", "🗑️ A Shopee pede que o vídeo marcado como Produto Irrelevante seja apagado: se não for "
                       "recorrer, pode apagar logo; se recorrer, só se a Shopee recusar o recurso (eu aviso aqui)."
                   + (" O robô o apaga sozinho na hora certa, conferindo o título." if robo_apaga(p) else "")]
    linhas += ["", "Lembro de hora em hora até você tocar num dos botões abaixo."]
    return "\n".join(linhas)


def botoes(p):
    """Os botões do aviso: qualquer um dos dois para o lembrete."""
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Já recorri", callback_data=f"{CALLBACK_RECORRI}{p['id']}"),
        InlineKeyboardButton(text="🚫 Não vou recorrer", callback_data=f"{CALLBACK_NAO_VAI}{p['id']}")]])


async def lembrar(enviar, agora=None):
    """
    Manda o aviso de cada punição pendente nunca avisada, e de novo a cada hora.
    enviar(texto, p) é a função do bot (async, devolve o id da mensagem, que fica guardado
    para apagar depois, ou True se saiu). Um aviso que não sai fica para a próxima volta.
    Devolve quantos saíram.
    """
    enviados = 0
    for p in vencidas(agora):
        try:
            mensagem = await enviar(montar_aviso(p), p)
            if mensagem:
                marcar_aviso(p["id"], agora, mensagem)
                enviados += 1
        except Exception as e:
            logger.warning(f"⚠️ [Apelação Shopee Vídeo] Aviso da punição {p['id']} não saiu: {type(e).__name__}")
    return enviados


# --- O texto da apelação ---

PROMPT = """Você escreve o texto de um recurso (apelação) para a Shopee Vídeo, em português do Brasil.
Ele vai no campo "Razão para apelar", que aceita no máximo {limite} caracteres. Quem lê é uma pessoa da Shopee, com o vídeo e o anúncio \
abertos e pouco tempo: ela só aceita o que consegue conferir na tela, e recusa a justificativa vaga.

Regras:
- No máximo {limite} caracteres, contando espaços, num parágrafo só, com frases curtas e educadas, no tom de uma pessoa falando.
- Só fatos que estão abaixo. Nunca invente nada (marca, autorização, que o vídeo é original) que não esteja aqui.
- Use o espaço para os fatos que mostram que o vídeo cumpre a regra da punição: o que o vídeo mostra, as peças, a cor e o material do \
produto, o produto anexado e para que ele serve.
- Com a comparação do vídeo com a foto do anúncio, comece pelo segundo em que o produto aparece de perto, quando ele estiver nela, diga \
os detalhes iguais, um por um, e que eles são os da foto do anúncio, como "Aos 8 s dá para ver de perto: recortes cinza, etiqueta rosa e \
sola branca com frisos, como na foto do anúncio." São eles que mostram que o produto anexado é o do vídeo. O que a comparação diz que não \
bate fica fora do texto, e então ele não diz que o produto é idêntico nem o mesmo em tudo.{fecho}
- Quando a comparação disser que não há outro produto em destaque no vídeo, diga isso também, em poucas palavras, no espaço que sobrar.
- Sem a comparação, o título que diz o produto anexado é um fato que serve: a Shopee confere também o produto citado na fala, nas letras \
e na legenda do post. Com ela, o espaço é dos detalhes, e não do título.
- Nunca só "é o mesmo produto do anúncio": diga o que se vê de igual. E nada que ninguém confere na tela: que o vídeo foi comparado ou \
conferido antes, que você tem certeza, que houve um engano.
- Não peça a revisão nem a reconsideração e não agradeça: o recurso já é o pedido, e cada caractere vale mais com um fato.
- Se o nome do produto puder ser confundido com outra coisa (ex.: "botijão térmico" com botijão de gás), deixe claro o que o produto é.
- Escreva com a acentuação e a ortografia corretas do português, também no nome do produto, que pode vir sem acento.
- Sem hashtags, emojis, aspas ou link. Devolva só o texto.
{exemplos}
Punição: {tipo}
Explicação da Shopee: {explicacao}
Título do vídeo: {titulo}
Produto anexado ao vídeo: {produtos}
O que a IA viu no vídeo antes de postar: {conferencia}
Comparação do vídeo com a foto do anúncio anexado: {comparacao}
De onde veio o vídeo: {origem}
"""


# Os argumentos que o Rafael pedia à outra IA, de abril a agosto de 2026 (mensagem dele de 26/12): o produto do vídeo é o do link, e a
# oferta não induz ninguém ao erro. O segundo é o porquê da regra e fecha o texto, só quando a comparação não achou nada diferente.
QUEM_COMPRA = "Quem compra pelo link recebe o que viu no vídeo."
FECHO = f"""
- No espaço que sobrar, feche com o que a regra protege: ninguém é enganado, porque quem compra pelo link recebe o que viu no vídeo, como \
"{QUEM_COMPRA}\""""


# A frase que pede a revisão (ou agradece) só gasta os 200 caracteres do campo: quem recorre já
# está pedindo a revisão. Pedido do Rafael (03/11): DECISOES.md, Shopee Vídeo.
PEDIDO_DE_REVISAO = re.compile(r"(revis[aã]o|revisar|revisem|reconsider|reavalia|rean[aá]lise|solicit|\bpe[çc]o\b|"
                               r"\bpedimos\b|\baguardo\b|\bgostaria\b|agrade[çc]o|obrigad[oa])", re.IGNORECASE)


# A frase que quem lê o recurso não tem como conferir na tela: metade do texto recusado em 26/12/2026 dizia que o vídeo tinha sido
# comparado com o anúncio antes do post, e a Shopee recusa a justificativa insuficiente (artigo 163016 da Central de Ajuda).
# Pedido do Rafael (26/12/2026): DECISOES.md, Shopee Vídeo.
NINGUEM_CONFERE = re.compile(r"\b(?:comparad|conferid|verificad|checad)[oa]s?\b|\bconfirm\w+|\bcertezas?\b|\bengano\b|\bequ[ií]voc\w+"
                             r"|\binjust\w+|\bantes d[eoa]s? (?:\w+ ){0,3}(?:public|post)\w*", re.IGNORECASE)


def so_os_fatos(texto):
    """
    O texto sem as frases que pedem a revisão da punição ou agradecem nem as que quem lê não tem como conferir
    (NINGUEM_CONFERE). Sem nenhuma frase de fato, o texto volta como veio (melhor um texto que nenhum).
    """
    frases = [f for f in re.split(r"(?<=[.!?])\s+", " ".join(str(texto or "").split())) if f]
    fatos = [f for f in frases if not PEDIDO_DE_REVISAO.search(f) and not NINGUEM_CONFERE.search(f)]
    return " ".join(fatos) if fatos else " ".join(frases)


# Quantos recursos de cada resultado vão no pedido, do mais novo para o mais velho.
EXEMPLOS_DE_CADA = 2


def exemplos_dos_recursos(tipo):
    """
    Os textos dos recursos da mesma regra que a Shopee já respondeu, para a IA aprender com eles o que ela aceita e o que recusa; "" sem
    nenhum. O robô melhora com cada resposta, sem esperar o Claude.
    """
    da_regra = [p for p in todas() if p["texto"] and (de_produto(p["tipo"]) if de_produto(tipo)
                                                      else p["tipo"].casefold() == (tipo or "").casefold())]
    linhas = [f"- A Shopee {verbo}: {' '.join(p['texto'].split())}" for situacao, verbo in ((ACEITA, "aceitou"), (RECUSADA, "recusou"))
              for p in [p for p in da_regra if p["situacao"] == situacao][:EXEMPLOS_DE_CADA]]
    return "\nRecursos desta regra que a Shopee já respondeu. Aprenda com eles, sem copiar as frases:\n" + "\n".join(linhas) + "\n" \
        if linhas else ""


def _encurtar(texto, limite=TAMANHO_DO_TEXTO):
    """Corta no fim da última frase que cabe; sem frase inteira, no último espaço."""
    texto = " ".join(str(texto or "").replace('"', "").split())
    if len(texto) <= limite:
        return texto
    corte = texto[:limite]
    fim = max(corte.rfind(". "), corte.rfind("! "), corte.rfind("? "))
    if fim >= limite // 2:
        return corte[:fim + 1]
    return corte[:corte.rfind(" ")].rstrip(",;:") + "."


def so_com_autoria_verdadeira(tipo, fonte):
    """
    Punição por propriedade intelectual (ou direitos autorais) de vídeo que não é do
    Rafael: o texto diria que o vídeo é dele, o que não é verdade.
    """
    texto = (tipo or "").casefold()
    autoral = "propriedade intelectual" in texto or "direito" in texto
    return not autoral or (fonte or "") in FONTES_PROPRIAS


# O recurso da punição por propriedade intelectual de vídeo que veio de outro canal: só o que
# é verdade, sem dizer que o vídeo é do Rafael nem que é original. Escolha do Rafael (P31):
# DECISOES.md, Shopee Vídeo.
TEXTO_SEM_AUTORIA = "Sou afiliado da Shopee. Este vídeo divulga {produto}, vendido na própria Shopee e anexado ao vídeo."


def texto_sem_autoria(produtos=(), titulo=""):
    """
    O texto sem autoria, com até TAMANHO_DO_TEXTO caracteres: o nome do produto anexado (ou o
    título do vídeo sem as hashtags), cortado numa palavra se não couber.
    """
    nome = " ".join(str((produtos or [""])[0] or "").split()) or " ".join(
        palavra for palavra in str(titulo or "").split() if not palavra.startswith("#"))
    if not nome:
        return TEXTO_SEM_AUTORIA.format(produto="o produto do vídeo")
    cabe = TAMANHO_DO_TEXTO - len(TEXTO_SEM_AUTORIA.format(produto="o produto "))
    if len(nome) > cabe:
        nome = nome[:cabe].rsplit(" ", 1)[0].rstrip(",;:-")
    return TEXTO_SEM_AUTORIA.format(produto=f"o produto {nome}")


async def gerar_texto(tipo, explicacao="", titulo="", produtos=(), conferencia="", fonte="", tentativas=2, comparacao=""):
    """
    O texto do recurso, com até 200 caracteres, ou ("", observação) quando não cabe
    texto verdadeiro. comparacao: o que é igual e o que não bate entre o vídeo e a foto do anúncio
    (em_palavras). Devolve (texto, observacao).
    """
    if not so_com_autoria_verdadeira(tipo, fonte):
        return texto_sem_autoria(produtos, titulo), (
            "O vídeo veio de outro canal (não é dos Autorais): o texto não diz que ele é seu, só que você é "
            "afiliado e divulga o produto vendido na própria Shopee. Nesse caso a Shopee costuma manter a remoção.")
    import api_gemini
    origem = {"autorais": "gravado pelo próprio criador (Autorais)"}.get(fonte, f"de outro canal ({fonte})"
                                                                           if fonte else "não se sabe")
    prompt = PROMPT.format(limite=TAMANHO_DO_TEXTO, tipo=tipo, explicacao=explicacao or "—", titulo=titulo or "—",
                           produtos=", ".join(produtos) or "—", conferencia=conferencia or "—", origem=origem,
                           comparacao=comparacao or "—", exemplos=exemplos_dos_recursos(tipo),
                           fecho=FECHO if comparacao and NAO_BATE not in comparacao else "")
    # A resposta que pede a revisão, ou que diz o que ninguém confere, vai de novo à IA; na última, sai só essa frase.
    respostas = []
    for _ in range(tentativas):
        resposta = await api_gemini.gerar_texto_gemini(prompt)
        texto = " ".join(str(resposta or "").replace('"', "").split())
        if texto and len(texto) <= TAMANHO_DO_TEXTO and not (PEDIDO_DE_REVISAO.search(texto) or NINGUEM_CONFERE.search(texto)):
            return texto, ""
        if texto:
            respostas.append(so_os_fatos(texto))
    for texto in respostas:
        if len(texto) <= TAMANHO_DO_TEXTO:
            return texto, ""
    if respostas:
        return _encurtar(respostas[0]), ""
    return "", "A IA não respondeu agora: toque em Gerar Apelação ⚖️ (Relatório Geral 📊 → Saúde da Shopee Vídeo 🩺) para tentar de novo."


# --- O que é igual entre o vídeo punido e o anúncio ---
# Em 26/12/2026, o recurso de um vídeo marcado como Produto Irrelevante só dizia que o produto era o mesmo, sem dizer o que se via de
# igual, e o Rafael perguntou em que parte do vídeo ele não batia. Nessa punição, a IA compara os quadros do vídeo com a foto do anúncio
# (comparar): os detalhes iguais vão ao texto do recurso, um por um, e o que não bate vai só ao aviso dele, para o texto nunca dizer que
# é igual o que não é. DECISOES.md, Shopee Vídeo.
#
# O vídeo que o Rafael postou à mão vem do Telegram. O do robô sai do servidor depois do post, e os quadros dele ficam guardados na hora
# do post, uns 400 KB por vídeo: quase toda punição veio no dia do post ou no seguinte.
PASTA_DOS_QUADROS = os.path.expanduser("~/shopee_video/quadros")
FOTO_DO_ANUNCIO = "anuncio"
DIAS_DOS_QUADROS = 15
QUADROS_DO_VIDEO = 6
LARGURA_DOS_QUADROS = 480
# O vídeo editado começa pela foto do anúncio e pela abertura: comparada com ela mesma, a foto seria sempre igual.
SEGUNDOS_DO_COMECO = 3.5
MAXIMO_DE_DETALHES = 4
VAO_ENTRE_AS_DUAS = 24                  # px de branco entre a foto do anúncio e o quadro, lado a lado
LETRAS_DO_DETALHE = 90
PROMPT_DA_COMPARACAO = """A Shopee Vídeo tirou do ar o vídeo de um afiliado dizendo que o produto anexado não é o do vídeo. \
Compare os dois, para o recurso dizer só o que é verdade.
As {quadros} primeiras imagens são quadros do vídeo, na ordem dele. A última é a foto do anúncio anexado: "{nome}".
A foto pequena num canto dos quadros é a própria foto do anúncio, posta na edição: ela não conta, nem as letras por cima do vídeo.
Olhe só o produto, nunca a pessoa, o fundo nem a arrumação da foto, e responda em português do Brasil:
- "iguais": de 2 a {maximo} detalhes do produto que se veem nos quadros e na foto e são iguais nos dois, o que mais o identifica primeiro \
(a cor, o desenho ou a estampa, o formato, a sola, a etiqueta, os botões, as peças). Cada um em até 6 palavras, dizendo o detalhe, como \
"cinza com o contorno rosa" ou "sola branca em ondas", nunca só "a mesma cor". Lista vazia quando o produto é outro.
- "diferentes": os detalhes do produto que se veem nos dois e não são iguais, com o que cada um mostra, em até 12 palavras, como \
"na língua, uma seta na foto e um nome no vídeo". Lista vazia sem nenhum. Seja honesto: o que parece diferente precisa estar aqui, e o \
que não dá para ver não entra em nenhuma das duas. Cada parte do produto entra numa lista só: a etiqueta da mesma cor com outras letras \
é um detalhe diferente, e não um igual.
- "perto": o número do quadro em que o produto aparece inteiro e grande na tela, como na foto, com mais desses detalhes iguais à vista; 0 \
quando nenhum serve.
- "so_ele": true quando nenhum outro produto aparece em destaque nos quadros (quem mostra, a roupa da pessoa, os móveis e o cenário não \
contam); false quando aparece.
Responda só com um JSON: {{"iguais": ["..."], "diferentes": ["..."], "perto": 0, "so_ele": true}}"""


class Quadro(bytes):
    """Um quadro do vídeo (JPG, em bytes) com o segundo dele no vídeo postado, para o recurso dizer onde olhar; None sem saber."""
    segundo = None

    @classmethod
    def no_segundo(cls, dados, segundo):
        quadro = cls(dados)
        quadro.segundo = segundo
        return quadro


def _tempos_dos_quadros(segundos, quantos=QUADROS_DO_VIDEO, editado=True):
    """Os instantes dos quadros, espalhados; no vídeo editado, depois do começo dele (no curto, depois do primeiro terço)."""
    comeco = min(SEGUNDOS_DO_COMECO, segundos / 3) if editado else 0
    return [comeco + (segundos - comeco) * (n + 0.5) / quantos for n in range(quantos)]


def quadros_do_video(arquivo, quantos=QUADROS_DO_VIDEO, largura=LARGURA_DOS_QUADROS, editado=True):
    """Os quadros (Quadro) do vídeo, na ordem dele; [] quando ele não abre. editado=False: o vídeo da fonte, olhado desde o começo."""
    segundos = videos.duracao(arquivo)
    tempos, quadros = _tempos_dos_quadros(segundos, quantos, editado), []
    for tempo, imagem in zip(tempos, videos.quadros_dos_tempos(arquivo, tempos, largura) if segundos > 0 else []):
        saida = io.BytesIO()
        imagem.save(saida, "JPEG", quality=85)
        quadros.append(Quadro.no_segundo(saida.getvalue(), round(tempo)))
    return quadros


def guardar_os_quadros(ident, arquivo, foto="", agora=None, atraso=0):
    """
    Os quadros do vídeo que o robô acabou de postar (ident: o rascunho dele) e a foto do produto do post (foto, o caminho dela), para o
    recurso de uma punição que venha. Os de mais de DIAS_DOS_QUADROS dias saem aqui. atraso: quantos segundos o vídeo postado tem antes
    do começo deste arquivo (a capa da edição); None sem saber, e então os quadros ficam sem o segundo. Devolve quantos quadros ficaram.
    """
    limite = (agora or datetime.now(fuso_horario)).timestamp() - DIAS_DOS_QUADROS * 86400
    for nome in os.listdir(PASTA_DOS_QUADROS) if os.path.isdir(PASTA_DOS_QUADROS) else []:
        pasta = os.path.join(PASTA_DOS_QUADROS, nome)
        if os.path.getmtime(pasta) < limite:
            shutil.rmtree(pasta, ignore_errors=True)
    quadros = quadros_do_video(arquivo)
    if quadros:
        pasta = os.path.join(PASTA_DOS_QUADROS, str(ident))
        os.makedirs(pasta, exist_ok=True)
        for n, quadro in enumerate(quadros, 1):
            segundo = getattr(quadro, "segundo", None)
            quando = "" if segundo is None or atraso is None else f"_{round(segundo + atraso)}s"
            with open(os.path.join(pasta, f"quadro_{n}{quando}.jpg"), "wb") as saida:
                saida.write(quadro)
        if foto:
            shutil.copyfile(foto, os.path.join(pasta, FOTO_DO_ANUNCIO))
    return len(quadros)


def quadros_guardados(ident):
    """(os quadros do vídeo postado pelo robô, na ordem dele, e a foto do produto do post ou None), de guardar_os_quadros."""
    pasta = os.path.join(PASTA_DOS_QUADROS, str(ident))
    lidos = {}
    for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else []:
        segundo = re.search(r"_(\d+)s\.jpg$", nome)
        with open(os.path.join(pasta, nome), "rb") as imagem:
            lidos[nome] = Quadro.no_segundo(imagem.read(), int(segundo.group(1)) if segundo else None)
    foto = lidos.pop(FOTO_DO_ANUNCIO, None)
    return list(lidos.values()), foto


def _em_jpeg(foto):
    """A foto do anúncio (JPG, PNG ou WebP, em bytes) em JPG, para ir à IA com os quadros."""
    from PIL import Image
    saida = io.BytesIO()
    Image.open(io.BytesIO(foto)).convert("RGB").save(saida, "JPEG", quality=90)
    return saida.getvalue()


def lado_a_lado(foto, quadro, altura=900):
    """A foto do anúncio à esquerda e o quadro do vídeo à direita (bytes), numa imagem só (JPG), da mesma altura: a IA compara os dois."""
    from PIL import Image
    imagens = [Image.open(io.BytesIO(imagem)).convert("RGB") for imagem in (foto, quadro)]
    imagens = [imagem.resize((round(imagem.width * altura / imagem.height), altura)) for imagem in imagens]
    junta = Image.new("RGB", (sum(imagem.width for imagem in imagens) + VAO_ENTRE_AS_DUAS, altura), "white")
    junta.paste(imagens[0], (0, 0))
    junta.paste(imagens[1], (imagens[0].width + VAO_ENTRE_AS_DUAS, 0))
    saida = io.BytesIO()
    junta.save(saida, "JPEG", quality=90)
    return saida.getvalue()


def _detalhes(valor):
    """Os detalhes de uma das listas da IA, em texto corrido e sem repetir."""
    textos = [" ".join(str(texto).split()).rstrip(".;,")[:LETRAS_DO_DETALHE] for texto in valor if texto] if isinstance(valor, list) else []
    return list(dict.fromkeys(filter(None, textos)))[:MAXIMO_DE_DETALHES]


async def comparar(quadros, foto, nome):
    """
    O que é igual e o que não bate entre os quadros do vídeo e a foto do anúncio, pela IA: {"iguais": [...], "diferentes": [...]}; com o
    quadro em que os iguais se veem de perto, também "segundo", o do vídeo postado (Quadro), e, sem outro produto em destaque no vídeo,
    "so_ele". {} sem nenhum detalhe dela.
    """
    import api_gemini
    prompt = PROMPT_DA_COMPARACAO.format(quadros=len(quadros), nome=nome, maximo=MAXIMO_DE_DETALHES)
    resposta = await api_gemini.gerar_texto_gemini(prompt, imagens=[(imagem, "image/jpeg") for imagem in [*quadros, _em_jpeg(foto)]])
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        dados = json.loads(achado.group(0)) if achado else None
    except ValueError:
        dados = None
    detalhes = {lista: _detalhes(dados.get(lista)) for lista in ("iguais", "diferentes")} if isinstance(dados, dict) else {}
    perto = dados.get("perto") if detalhes.get("iguais") else None
    segundo = getattr(quadros[perto - 1], "segundo", None) if type(perto) is int and 1 <= perto <= len(quadros) else None
    if not any(detalhes.values()):
        return {}
    return {**detalhes, **({} if segundo is None else {"segundo": segundo}), **({"so_ele": True} if dados.get("so_ele") is True else {})}


# A segunda olhada no que a comparação achou diferente, antes de um vídeo bom ficar de lado por um engano dela: em 01/01/2027, nos 36 vídeos
# da amostra, ela achou 9 dos 10 de outro produto, e também "a mão está mexendo nos lápis". DECISOES.md, Shopee Vídeo.
OUTRO_PRODUTO = "outro produto"
PROMPT_DA_SEGUNDA_OLHADA = """Você confere um vídeo de afiliado antes de ele ir para a Shopee Vídeo. A Shopee pune quando o produto \
anexado não é o mesmo item do vídeo, e o de outro modelo, de outra cor ou com uma peça trocada não é o mesmo item.
As {quadros} primeiras imagens são quadros do vídeo, na ordem dele. A última é a foto do anúncio anexado: "{nome}".
Alguém olhou as imagens e anotou o que lhe pareceu diferente:
{pontos}
Olhe cada ponto de novo, com calma, no produto dos quadros e no da foto, e diga o que ele é:
- "outro produto": a parte se vê bem nos dois e não é a mesma: o formato, o número de peças, botões ou camadas, o lugar de uma peça, a \
cor, a estampa, o logotipo, o nome ou o número do modelo. Quem compra pela foto recebe uma coisa diferente da que viu no vídeo.
- "imagem": a diferença é da luz, do ângulo, do foco, do tamanho na tela, do produto aberto, montado ou em uso, da arrumação, da mão, do \
cenário ou da embalagem, ou uma das imagens não mostra bem essa parte.
- "igual": olhando de novo, os dois são iguais nesse ponto.
Quando a foto ou o nome do anúncio tem mais de uma cor ou estampa, o vídeo de uma delas é do mesmo produto. No kit de peças do mesmo tipo, \
o vídeo de uma delas também.
Responda só com um JSON: {{"pontos": [{{"ponto": 1, "o_que_e": "outro produto", "porque": "em até 12 palavras"}}]}}"""


async def segunda_olhada(quadros, foto, nome, diferentes):
    """
    Dos detalhes que a comparação achou diferentes (comparar), os que dizem que o produto é outro: [(detalhe, porquê)], na ordem dela; []
    quando nenhum diz. None sem a resposta da IA.
    """
    import api_gemini
    prompt = PROMPT_DA_SEGUNDA_OLHADA.format(quadros=len(quadros), nome=nome, pontos="\n".join(
        f"{numero}. {detalhe}" for numero, detalhe in enumerate(diferentes, 1)))
    resposta = await api_gemini.gerar_texto_gemini(prompt, imagens=[(imagem, "image/jpeg") for imagem in [*quadros, _em_jpeg(foto)]])
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        pontos = json.loads(achado.group(0)).get("pontos") if achado else None
    except ValueError:
        pontos = None
    if not isinstance(pontos, list):
        return None
    de_outro = {ponto.get("ponto"): " ".join(str(ponto.get("porque") or "").split()) for ponto in pontos
                if isinstance(ponto, dict) and ponto.get("o_que_e") == OUTRO_PRODUTO}
    return [(detalhe, de_outro[numero]) for numero, detalhe in enumerate(diferentes, 1) if numero in de_outro]


NAO_BATE = "Não bate"
SO_ELE = "Nenhum outro produto em destaque no vídeo."


def em_palavras(comparacao):
    """A comparação em frases, para o texto do recurso e para o aviso do Rafael; "" sem nenhum detalhe."""
    partes = [f"De perto aos {comparacao['segundo']} s do vídeo."] if comparacao.get("segundo") else []
    partes += [f"{rotulo}: {'; '.join(comparacao[chave])}." for chave, rotulo in (("iguais", "Igual nos dois"), ("diferentes", NAO_BATE))
               if comparacao.get(chave)]
    # Nos recursos que o Rafael escrevia à mão até agosto de 2026, todos diziam isto: a regra é do vídeo com um produto e o link de outro.
    partes += [SO_ELE] if comparacao.get("so_ele") else []
    return " ".join(partes)


def texto_da_comparacao(comparacao):
    """
    O texto do recurso só com o que a comparação achou, sem a IA, para quando ela não responde na hora de escrever: o segundo, os
    detalhes iguais que cabem no campo e o produto sozinho no vídeo. "" sem nenhum detalhe igual.
    """
    iguais = comparacao.get("iguais") or []
    comeco = f"Aos {comparacao['segundo']} s dá para ver de perto: " if comparacao.get("segundo") else "O vídeo mostra: "
    sozinho, recebe = SO_ELE if comparacao.get("so_ele") else "", "" if comparacao.get("diferentes") else QUEM_COMPRA
    for quantos in range(len(iguais), 0, -1):
        detalhes = " e ".join(filter(None, [", ".join(iguais[:quantos - 1]), iguais[quantos - 1]]))
        for fim in ((sozinho, recebe), (recebe,), (sozinho,), ()):
            texto = " ".join(filter(None, [f"{comeco}{detalhes}, como na foto do anúncio.", *fim]))
            if len(texto) <= TAMANHO_DO_TEXTO:
                return texto
    return ""


# --- A tela Saúde da Shopee Vídeo ---

# --- Quais posts levam punição (P146 2) ---
# Cada punição que o robô lê na Saúde do Vídeo fica ligada ao post dele que a levou (coluna
# rascunho, pelo rascunho_do_post do robô); aqui ela é cruzada com o que o post tinha, para o
# Rafael decidir com números o que desligar. Só conta: nada muda no robô. Pedido do Rafael
# (P146 2): DECISOES.md, Shopee Vídeo.

def _lista(valor):
    """A coluna em JSON do rascunho como lista (vazia quando não há)."""
    try:
        lido = json.loads(valor) if valor else []
    except (TypeError, ValueError):
        return []
    return lido if isinstance(lido, list) else []


def _tem_dicionario(valor):
    """A coluna em JSON do rascunho é um dicionário com alguma coisa dentro?"""
    try:
        lido = json.loads(valor) if valor else {}
    except (TypeError, ValueError):
        return False
    return isinstance(lido, dict) and bool(lido)


# O vídeo de IA do dia do Google Flow (P232 1) entra na medição, para o Rafael ver se os vídeos de IA levam mais
# punição que os da fonte.
CARACTERISTICAS_DO_POST = ("produtos a mais", "troca de loja", "produto achado pela IA", "outra foto de capa",
                           "outra cor", "chamada na capa", "letras na capa", "rótulo de IA", "vídeo de IA do Flow",
                           "Ver Produtos")
# Desde quando cada característica é anotada: os posts de antes ficam fora da conta dela.
ANOTADA_DESDE = {"troca de loja": "03/11", "produto achado pela IA": "06/11", "letras na capa": "08/11"}


def _tem(nome, r):
    """
    O post (rascunho postado) tem a característica? None = o rascunho não anotou (a troca de
    loja é anotada desde 03/11 nos de link de produto e desde 05/11 nos de Ver Produtos; o produto
    achado pela IA, desde 06/11, só nos de link de produto; as letras na foto do anúncio da capa,
    desde 08/11, P181 2, menos quando a IA não respondeu): fica fora da conta dessa linha.
    """
    if nome == "produtos a mais":
        return any(isinstance(i, dict) and i.get("a_mais") for i in _lista(r["itens"]))
    if nome == "troca de loja":
        return {"1": True, "0": False}.get(r["trocado"])
    if nome == "produto achado pela IA":
        # O produto do link não era o do vídeo, e o robô achou o do vídeo (P158 2).
        return {"1": True, "0": False}.get(r["achado"])
    if nome == "outra foto de capa":
        return bool(_lista(r["outras_capas"]))
    if nome == "outra cor":
        return bool(_lista(r["outra_cor"]))
    if nome == "chamada na capa":
        return r["chamada"] == "1"
    if nome == "letras na capa":
        return {"1": True, "0": False}.get(r["letras"])
    if nome == "rótulo de IA":
        return bool(r["rotulo_ia"])
    if nome == "vídeo de IA do Flow":
        return _tem_dicionario(r["video_ia"])
    return bool(_lista(r["links_dos_produtos"]))  # Ver Produtos
_COLUNAS_DO_POST = ("id", "postado_em", "fonte", "itens", "trocado", "achado", "outras_capas", "outra_cor", "chamada",
                    "letras", "rotulo_ia", "video_ia", "links_dos_produtos")


def punicoes_por_tipo_de_post():
    """
    Os posts do robô e quais levaram punição, por característica e por fonte:
    {"posts", "punidos", "fora_do_robo", "desde", "caracteristicas": [(nome, com, com_punidos,
    sem, sem_punidos)], "fontes": [(fonte, posts, punidos)], "tipos": [(tipo, quantas)]}.
    fora_do_robo: as punições de vídeo que não é post do robô (ou que o robô não achou).
    """
    with db.conexao(linhas_por_nome=True) as con:
        _criar_tabela(con)
        punicoes = con.execute("SELECT tipo, rascunho, titulo, postado_em FROM shopee_video_punicoes").fetchall()
        tem_rascunhos = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' "
                                    "AND name = 'shopee_video_rascunhos'").fetchone()
        existentes = {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_rascunhos)")} \
            if tem_rascunhos else set()
        colunas = [c if c in existentes else f"NULL AS {c}" for c in _COLUNAS_DO_POST]
        posts = con.execute(f"SELECT {', '.join(colunas)} FROM shopee_video_rascunhos WHERE estado = 'postado' "
                            "ORDER BY postado_em").fetchall() if tem_rascunhos else []
    ids = {r["id"] for r in posts}
    punidos = {p["rascunho"] for p in punicoes if p["rascunho"] in ids}
    caracteristicas = []
    for nome in CARACTERISTICAS_DO_POST:
        contas = {True: [0, 0], False: [0, 0]}
        for r in posts:
            valor = _tem(nome, r)
            if valor is None:
                continue
            contas[bool(valor)][0] += 1
            contas[bool(valor)][1] += r["id"] in punidos
        caracteristicas.append((nome, *contas[True], *contas[False]))
    fontes = {}
    for r in posts:
        conta = fontes.setdefault(r["fonte"] or "?", [0, 0])
        conta[0] += 1
        conta[1] += r["id"] in punidos
    tipos = {}
    for p in punicoes:
        tipos[p["tipo"] or "?"] = tipos.get(p["tipo"] or "?", 0) + 1
    # Sem post do robô ligado: a punição que o robô achou já recorrida no app, ou já conhecida,
    # fica guardada sem ele abrir a tela do vídeo (sem título nem hora do post); as outras ele leu
    # e o vídeo não casou com nenhum post dele (outro vídeo da conta, como os do modo assistente).
    fora = [p for p in punicoes if p["rascunho"] not in ids]
    return {"posts": len(posts), "punidos": len(punidos), "fora_do_robo": len(fora),
            "fora_sem_a_tela": sum(1 for p in fora if not (p["titulo"] or p["postado_em"])),
            "desde": (posts[0]["postado_em"] or "")[:10] if posts else "",
            "caracteristicas": caracteristicas, "fontes": sorted((f, *c) for f, c in fontes.items()),
            "tipos": sorted(tipos.items(), key=lambda par: (-par[1], par[0]))}


def _parte(punidos, posts):
    return f"{punidos} de {posts} ({round(punidos * 100 / posts)}%)" if posts else "nenhum post"


def linhas_das_punicoes_por_post(medicao):
    """As linhas da Saúde da Shopee Vídeo com a medição (só as características que algum post teve)."""
    if not medicao["posts"]:
        return []
    desde = medicao["desde"]
    linhas = ["", f"<b>Quais posts levaram punição</b> ({medicao['posts']} posts do robô desde "
                  f"{desde[8:10]}/{desde[5:7]}; {medicao['punidos']} punidos)"]
    for nome, com, com_punidos, sem, sem_punidos in medicao["caracteristicas"]:
        if com:
            nota = f" (anotada desde {ANOTADA_DESDE[nome]})" if nome in ANOTADA_DESDE else ""
            linhas.append(f"• Com {nome}: {_parte(com_punidos, com)} · sem: {_parte(sem_punidos, sem)}{nota}")
    if medicao["fontes"]:
        linhas.append("• Por fonte: " + " · ".join(f"{html.escape(fonte)} {_parte(punidos, posts)}"
                                                   for fonte, posts, punidos in medicao["fontes"]))
    if medicao["fora_do_robo"]:
        sem_a_tela = medicao.get("fora_sem_a_tela", 0)
        linhas.append(f"• Punições sem post do robô ligado: {medicao['fora_do_robo']} (de {sem_a_tela}, o robô não leu "
                      "a tela do vídeo, porque já estavam recorridas ou são de antes da leitura; as outras são de "
                      "vídeos que não são posts do robô)")
    linhas.append("<i>Só mostra os números; desligar alguma coisa continua com você.</i>")
    return linhas


def texto_saude(config, estado_robo=None, agora=None):
    """
    Relatório Geral 📊 → Saúde da Shopee Vídeo 🩺: a suspensão, os pontos de penalidade
    e as punições dos últimos 30 dias, como o robô leu no Motorola (estado_robo).
    """
    import robo_shopee_video as robo
    agora = agora or datetime.now(fuso_horario)
    estado_robo = estado_robo or {}
    linhas = ["🩺 <b>Saúde da Shopee Vídeo</b>", ""]
    if robo.suspensa(config, agora):
        linhas.append(f"⛔ Conta suspensa pela Shopee até <b>{robo.quando_acaba(robo.suspenso_ate(config))}</b>.")
    else:
        linhas.append("✅ Conta sem suspensão.")
    pontos = estado_robo.get("saude_pontos")
    if pontos is not None:
        linhas.append(f"⚠️ Pontos de penalidade: <b>{pontos}</b> ({nota_dos_pontos(pontos)}; zeram em "
                      f"{quando_zeram(agora)}; recurso aceito tira pontos)")
        escada = rotulo_dos_pontos(pontos_de_agora(estado_robo, agora), agora)
        if escada:
            linhas.append(escada)
    lida = estado_robo.get("saude_lida_em") or ""
    try:
        lida = datetime.strptime(lida, "%Y-%m-%d %H:%M:%S").strftime("%d/%m às %H:%M")
    except ValueError:
        lida = "ainda não olhou"
    linhas.append(f"🔎 Última olhada na Saúde do Vídeo do Motorola: <b>{lida}</b>")
    corte = _momento(agora - timedelta(days=DIAS_DA_SAUDE))
    recentes = [p for p in todas() if (p["criada"] or "") >= corte]
    linhas += ["", f"<b>Punições dos últimos {DIAS_DA_SAUDE} dias: {len(recentes)}</b>"]
    for p in recentes[:15]:
        titulo = f"\n   🎬 {html.escape(p['titulo'][:80])}" if p["titulo"] else ""
        pelo_robo = " pelo robô" if p["situacao"] == RECORRIDA and p["recorrida_por"] == PELO_ROBO else ""
        apagado = f"\n   🗑️ vídeo apagado pelo robô em {_dia(p['apagado_em'])}" if p["apagado_em"] else ""
        linhas.append(f"• {html.escape(p['tipo'])} ({html.escape(p['data_punicao'])}): "
                      f"{ROTULOS.get(p['situacao'], p['situacao'])}{pelo_robo}{titulo}{apagado}")
    # O texto de cada punição ainda sem recurso, também aqui, para copiar a qualquer hora (pedido
    # do Rafael, 25/10: "onde que eu posso ver?").
    pendentes = [p for p in recentes if p["situacao"] == PENDENTE][:PENDENTES_NA_TELA]
    if pendentes:
        linhas += ["", "<b>Para recorrer</b> (toque no texto para copiar):"]
        for p in pendentes:
            texto = texto_para_copiar(p)
            linhas.append(f"🎬 {html.escape((p['titulo'] or p['tipo'])[:80])}")
            linhas.append(f"<code>{html.escape(texto)}</code>" if texto else
                          "   sem texto ainda: toque em Gerar Apelação ⚖️")
        linhas.append("📲 No app: Notificações (ou Eu → Criadores &amp; Afiliados → Saúde do Vídeo) → o vídeo → "
                      "<b>Apelar aqui</b> → cole em Razão para apelar → <b>Enviar</b>. Depois toque em "
                      "<b>✅ Já recorri</b> no aviso do privado, para os lembretes pararem.")
    linhas += linhas_das_punicoes_por_post(punicoes_por_tipo_de_post())
    linhas += ["", "<b>O que o botão faz</b>",
               "⚖️ <b>Gerar Apelação</b>: o robô olha agora a Saúde do Vídeo no Motorola e recorre sozinho de cada "
               "punição nova (o texto da IA na Razão para apelar e o Enviar); a que ele não consegue enviar chega "
               "aqui com o texto pronto e os botões Já recorri e Não vou recorrer. Ele também olha sozinho uma vez "
               "por dia, e apaga o vídeo dele marcado como Produto Irrelevante quando o recurso é recusado."]
    return "\n".join(linhas)


def _dia(momento):
    """ "AAAA-MM-DD HH:MM:SS" → "DD/MM" (o que não for data fica como veio)."""
    try:
        return datetime.strptime(momento, "%Y-%m-%d %H:%M:%S").strftime("%d/%m")
    except (TypeError, ValueError):
        return str(momento or "")


def ler_explicacao(texto):
    """A explicação da Shopee, sem espaços repetidos e sem o "Apelar aqui." do fim."""
    return re.sub(r"\s*Apelar aqui\.?\s*$", "", " ".join(str(texto or "").split()))


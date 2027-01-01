"""
Acesso ao Gemini (Google) para gerar texto e analisar vídeos.

As duas funções tentam os modelos de MODELOS_CASCATA_GEMINI em ordem e passam
para o próximo quando um falha, estoura a cota, responde vazio ou passa do
limite de tempo de cada pedido (LIMITE_DA_RESPOSTA_S). Modelo sem cota, que não
existe ou que falha depois de muito tempo fica de fora da cascata por um tempo,
para todos os robôs (_fora_ate e a chave ia_modelos_fora no banco).

As chaves (P415 2): a grátis, de um projeto sem faturamento, que o Rafael manda
pelo bot (Opções do Servidor → IA 🤖) e fica no banco (CHAVE_DA_GRATIS), vem
primeiro; a do .env (GEMINI_KEY), a paga, só entra quando nenhum modelo da
grátis responde (quase sempre o limite do dia do plano grátis). A chave sem
crédito fica de fora por um tempo (ESPERA_SEM_CREDITO_S), e aí os robôs usam os
textos de reserva. Sem a grátis guardada, vale só a do .env, como antes.

O vídeo pedido na hora (P447 1) pergunta com pressa (com_pressa): cada modelo tem
menos tempo para responder, o vídeo sobe ao Google uma vez só, e, passado o prazo,
quem pergunta segue sem a resposta.
"""
import atexit
import os
import re
import asyncio
import contextlib
import contextvars
import logging
import sys
import threading
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from google import genai

import db

load_dotenv()
GEMINI_API_KEY = os.getenv('GEMINI_KEY')

client_genai = genai.Client(api_key=GEMINI_API_KEY)

# As duas chaves dos robôs, pela escolha do Rafael (P415 2, 18/12/2026): "a paga só quando o limite do dia
# acabar. Se tiver crédito, ok, aí usa, senão aí não usa". A grátis é a de um projeto sem faturamento, que ele
# cria no AI Studio e manda pelo bot (painel_ia); a paga é a do .env, a do projeto com o faturamento e o crédito
# pré-pago dele (com os créditos promocionais do Google, gastos antes do dinheiro dele). Desde 20/12/2026, quando ele
# tirou o faturamento daquele projeto, as duas são do Nível gratuito, cada uma com o limite dela, e nada é cobrado:
# GRATIS é a "Shopee principal", e PAGA, a "Shopee reserva". Os nomes GRATIS e PAGA vão ao log e ao banco; a chave
# mesmo, nunca. DECISOES.md, Código e manutenção.
GRATIS, PAGA = "gratis", "paga"
CHAVE_DA_GRATIS = "ia_chave_gratis"   # {"chave": "...", "guardada_em": "AAAA-MM-DD HH:MM"}
RELEITURA_DA_GRATIS_S = 60            # o bot guarda a chave num processo e os robôs a leem nos deles
# A chave sem crédito (o crédito pré-pago zerado: todas as chaves do projeto param juntas, pela página do
# Google) fica de fora por este tempo, em vez de gastar uma chamada em cada modelo a cada pedido.
ESPERA_SEM_CREDITO_S = 15 * 60
SEM_CREDITO = "sem crédito"
# Quantos pedidos cada chave respondeu por dia (só números), para o painel e o checkup; ficam os últimos dias.
CHAVE_DO_USO = "ia_uso_das_chaves"    # {"AAAA-MM-DD": {"gratis": n, "paga": n, "quem": {"módulo.função": n}}}
DIAS_DO_USO = 7
# Quem pediu cada um: a função dos robôs por trás do pedido (_quem_pediu), para o checkup dizer em que a cota grátis do dia
# é gasta. Em 26/12/2026 ela acabou às 11h26, com 462 pedidos, e o resto do dia foi na chave paga, sem dar para saber em quê.
QUEM = "quem"
PASTA_DOS_ROBOS = os.path.dirname(os.path.abspath(__file__))
DE_FORA = "outros"
# As funções que só levam o pedido de outra: a conta vai para quem as chamou.
SO_REPASSAM = frozenset({"_resposta_da_ia", "_resposta_das_fotos", "_json_das_fotos", "_perguntar", "perguntar_com_as_imagens",
                         "_perguntar_de_cada_um", "_pela_ia", "_pedir", "_so_texto", "_texto_certo", "gerar_mensagem_gemini"})
_gratis = {"lida_em": None, "chave": None, "cliente": None}


def _novo_cliente(chave):
    """O cliente do Google para a chave (os testes o trocam, para nunca chamar a IA de verdade)."""
    return genai.Client(api_key=chave)


def chave_gratis():
    """A chave grátis guardada pelo bot, relida do banco a cada RELEITURA_DA_GRATIS_S; None sem ela."""
    agora = time.time()   # não o monotonic, que mede só o tempo de cada pedido aos modelos
    if _gratis["lida_em"] is None or agora - _gratis["lida_em"] >= RELEITURA_DA_GRATIS_S:
        try:
            dados = db.ler_config(CHAVE_DA_GRATIS, {})
            chave = (dados.get("chave") or None) if isinstance(dados, dict) else None
        except Exception:
            chave = _gratis["chave"]
        _gratis["lida_em"] = agora
        if chave != _gratis["chave"]:
            _gratis.update(chave=chave, cliente=_novo_cliente(chave) if chave else None)
    return _gratis["chave"]


def cliente_da_gratis():
    """O cliente da chave grátis, ou None sem ela."""
    return _gratis["cliente"] if chave_gratis() else None


def _tabela_das_configuracoes():
    """A tabela das configurações, caso este robô grave antes de o bot_mestre criá-la."""
    with db.conexao() as con:
        con.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def guardar_chave_gratis(chave, agora=None):
    """Guarda a chave grátis que o Rafael mandou pelo bot (painel_ia). True se gravou."""
    quando = (agora or datetime.now()).strftime("%Y-%m-%d %H:%M")
    _tabela_das_configuracoes()
    gravou = db.salvar_config(CHAVE_DA_GRATIS, {"chave": chave, "guardada_em": quando})
    _gratis["lida_em"] = None
    return gravou


def tirar_chave_gratis():
    """Tira a chave grátis: os robôs voltam a usar só a do .env."""
    _tabela_das_configuracoes()
    gravou = db.salvar_config(CHAVE_DA_GRATIS, {})
    _gratis["lida_em"] = None
    return gravou


def quando_a_gratis_foi_guardada():
    """A data e a hora em que a chave grátis foi guardada ("AAAA-MM-DD HH:MM"), ou None sem ela."""
    dados = db.ler_config(CHAVE_DA_GRATIS, {})
    return dados.get("guardada_em") if isinstance(dados, dict) and dados.get("chave") else None


def _quem_pediu():
    """
    "módulo.função" de quem fez o pedido: a primeira função dos robôs, fora deste módulo, que não só repassa o de outra
    (SO_REPASSAM); DE_FORA quando ninguém deles aparece. Só nomes do código, nunca o que foi pedido.
    """
    quadro, repassou = sys._getframe(1), None
    while quadro is not None:
        codigo = quadro.f_code
        pasta, arquivo = os.path.split(os.path.abspath(codigo.co_filename))
        modulo = os.path.splitext(arquivo)[0]
        if pasta == PASTA_DOS_ROBOS and modulo != "api_gemini" and not codigo.co_name.startswith("<"):
            nome = f"{modulo}.{codigo.co_name}"
            if codigo.co_name not in SO_REPASSAM:
                return nome
            repassou = repassou or nome
        quadro = quadro.f_back
    return repassou or DE_FORA


def _contar_o_uso(chave, quem=DE_FORA, agora=None):
    """Soma 1 ao dia da chave que respondeu e a quem pediu (CHAVE_DO_USO) e tira os dias mais velhos que DIAS_DO_USO."""
    if _fundo.get() is not None:
        _fundo.get().respondidos += 1
    hoje = (agora or datetime.now()).date()

    def alterar(dados):
        for dia in [d for d in dados if d < (hoje - timedelta(days=DIAS_DO_USO - 1)).isoformat()]:
            del dados[dia]
        do_dia = dados.setdefault(hoje.isoformat(), {})
        do_dia[chave] = int(do_dia.get(chave, 0)) + 1
        de_quem = do_dia.setdefault(QUEM, {})
        de_quem[quem] = int(de_quem.get(quem, 0)) + 1

    try:
        _tabela_das_configuracoes()
        db.atualizar_config(CHAVE_DO_USO, alterar)
    except Exception:
        pass


def uso_do_dia(agora=None):
    """{"gratis": n, "paga": n}: os pedidos que cada chave respondeu hoje."""
    dados = db.ler_config(CHAVE_DO_USO, {})
    do_dia = dados.get((agora or datetime.now()).date().isoformat(), {}) if isinstance(dados, dict) else {}
    return {GRATIS: int(do_dia.get(GRATIS, 0)), PAGA: int(do_dia.get(PAGA, 0))}

# Ordem de tentativa: o primeiro modelo que responder vence. Cada modelo tem a própria
# cota diária, por isso a lista é longa: o melhor vem primeiro e os outros seguram o
# dia quando a cota dos de cima acaba. Toda semana o Claude confere a página de
# descontinuação do Google e o modelos_ia.yml: sai todo modelo que o Google descontinuou
# (mesmo que ainda responda redirecionado) e entram os modelos novos de texto que a chave
# enxerga e respondem. Escolha do Rafael (P36): DECISOES.md, Código e manutenção.
MODELOS_CASCATA_GEMINI = [
    "gemini-helium",
    "gemini-4-hydrogen",
    "gemini-3.1-pro-preview",
    "gemini-pro-latest",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-flash-lite-latest",
    "gemini-2.5-flash-lite",
]

# Os que o Google descontinuou e saíram da cascata (P36). A chave ainda os enxerga (o Google
# redireciona ou atende por um tempo), e o modelos_ia.yml os mostra à parte para nenhum
# voltar à cascata como se fosse novo (o 3.7 Flash vai para o 3.8, o 3.5 Flash para o 3.6,
# o 3.1 Flash-Lite preview foi desligado pelo Google, em 01/12/2026 o 2.5 Flash vai para o
# 3.5 Flash-Lite e o 2.5 Pro para o 3.8 Flash, e o 4 Argon, descontinuado em 01/12/2026, vai para o
# 4 Carbon, que não tem cota grátis; o 3.1 Flash-Lite, descontinuado com o fim em 07/05/2027, vai
# para o 3.5 Flash-Lite).
DESCONTINUADOS = (
    "gemini-4-argon",
    "gemini-3.7-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite-preview",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.5-pro",
)

logger = logging.getLogger("API_Gemini")

# Modelo que respondeu "sem cota" (429) ou "modelo não existe" (404) fica de fora
# da cascata por um tempo, em vez de gastar uma chamada a cada pedido: eram ~300
# por dia batendo em cota estourada. A pausa vale para todos os robôs: fica também
# no banco (CHAVE_DA_PAUSA), porque cada rodada do robô da Shopee Vídeo é um processo
# novo, que sem o banco gastaria de novo uma chamada no modelo sem cota.
# Se todos estiverem de fora, a cascata tenta todos, como se não houvesse a pausa.
_fora_ate = {}                      # modelo -> time.time() em que volta
CHAVE_DA_PAUSA = "ia_modelos_fora"  # {modelo: time.time() em que volta}
ESPERA_COTA_S = 10 * 60             # cota estourada sem prazo informado
ESPERA_MODELO_INEXISTENTE_S = 6 * 3600
# Cada pedido a um modelo tem um limite de tempo: o modelo com problema no Google pode segurar o
# pedido por muitos minutos (12/11: o título de 2 rascunhos levou 21 min, com um modelo da cascata
# dando erro do servidor, e uma rodada do robô da Shopee Vídeo passou dos 30 min dela). Passado o
# limite, vale o próximo modelo da cascata.
LIMITE_DA_RESPOSTA_S = 4 * 60
# O modelo que falha depois de muito tempo (o limite acima, ou um erro do servidor que demora) fica
# de fora da cascata por um tempo, como o sem cota, para todos os robôs; o erro rápido não tira.
DEMORA_QUE_TIRA_DA_VEZ_S = 60
ESPERA_MODELO_LENTO_S = 15 * 60

# A pressa do vídeo pedido na hora (P447 1). Nas amostras de 22/12/2026, a mesma edição levou de 15 s a 9 min: um modelo
# lento do Google segurava cada pergunta por até LIMITE_DA_RESPOSTA_S, e o vídeo subia de novo a cada uma. Com pressa,
# cada modelo tem LIMITE_COM_PRESSA_S para responder. O que passa disso, ou responde depois de LENTO_COM_PRESSA_S, vai
# para o fim da fila dos pedidos com pressa por ESPERA_MODELO_LENTO_S; os outros robôs, que podem esperar, seguem com a
# cascata de sempre. Passado o PRAZO_DA_PRESSA_S de espera pela IA, nenhum pedido sai: quem pergunta segue sem a resposta,
# como quando a IA falha. O trabalho do servidor não gasta o prazo: na amostra de 24/12/2026, a voz e a edição o gastavam
# inteiro, e a Zoeira saía sem as palavras fortes e os emojis, que a IA nem chegava a escolher.
LIMITE_COM_PRESSA_S = 45
LENTO_COM_PRESSA_S = 25
PRAZO_DA_PRESSA_S = 150
MENOR_LIMITE_S = 10                 # o Google recusa um limite menor que este
SEM_TEMPO = "sem tempo: o prazo do vídeo pedido na hora acabou"
_lentos_com_pressa = {}             # o nome da pausa (_nome_da_pausa) -> time.time() em que volta à ordem de sempre
_pressa = contextvars.ContextVar("pressa_da_ia", default=None)


class _Pressa:
    """Um vídeo pedido na hora: o prazo dos pedidos dele à IA, o vídeo já no Google e a conta dos pedidos."""

    def __init__(self, prazo):
        self.prazo = prazo
        self.pedidos, self.segundos, self.mais_lento, self.sem_tempo = 0, 0.0, 0.0, 0
        self._trava, self._travas, self._no_google = threading.Lock(), {}, {}
        self._gasto, self._pedindo, self._desde = 0.0, 0, 0.0

    def gasto(self):
        """Os segundos em que o vídeo esperou a IA, com um pedido ou vários ao mesmo tempo."""
        with self._trava:
            return self._gasto + (time.monotonic() - self._desde if self._pedindo else 0.0)

    def resta(self):
        """Os segundos que faltam para o prazo: só a espera pela IA conta, e não o trabalho do servidor entre um pedido e outro."""
        return self.prazo - self.gasto()

    @contextlib.contextmanager
    def pedindo(self):
        """O relógio do prazo anda enquanto há um pedido à IA aberto."""
        with self._trava:
            if not self._pedindo:
                self._desde = time.monotonic()
            self._pedindo += 1
        try:
            yield
        finally:
            with self._trava:
                self._pedindo -= 1
                if not self._pedindo:
                    self._gasto += time.monotonic() - self._desde

    def anotar(self, segundos):
        with self._trava:
            self.pedidos += 1
            self.segundos += segundos
            self.mais_lento = max(self.mais_lento, segundos)

    def video_no_google(self, chave, cliente, caminho, enviar):
        """O vídeo no Google, enviado uma vez só por chave: as perguntas seguintes, também as de outra thread, o usam."""
        estado = os.stat(caminho) if os.path.exists(caminho) else None
        nome = (chave, caminho, *((estado.st_mtime_ns, estado.st_size) if estado else ()))
        with self._trava:
            trava = self._travas.setdefault(nome, threading.Lock())
        with trava:
            if nome not in self._no_google:
                self._no_google[nome] = (cliente, enviar())
            return self._no_google[nome][1]

    def apagar_do_google(self):
        """Tira do Google os vídeos enviados, para não gastar a cota de armazenamento."""
        with self._trava:
            enviados, self._no_google = list(self._no_google.values()), {}
        for cliente, arquivo in enviados:
            _apagar_do_google(cliente, arquivo)

    def resumo(self):
        """A conta dos pedidos, só números: "7 pedido(s) à IA, 48 s somados, o mais lento em 22 s"."""
        return (f"{self.pedidos} pedido(s) à IA, {self.segundos:.0f} s somados, o mais lento em {self.mais_lento:.0f} s"
                + (f", {self.sem_tempo} sem tempo" if self.sem_tempo else ""))


@contextlib.contextmanager
def com_pressa(prazo=PRAZO_DA_PRESSA_S):
    """
    Os pedidos à IA feitos dentro do bloco, também os das tarefas e threads que ele abre, vão com pressa (P447 1): os do
    vídeo pedido na hora. Dá a conta deles (_Pressa.resumo). Os vídeos enviados saem do Google no fim, numa thread à
    parte, para a entrega não esperar.
    """
    pressa = _Pressa(prazo)
    ficha = _pressa.set(pressa)
    try:
        yield pressa
    finally:
        _pressa.reset(ficha)
        threading.Thread(target=pressa.apagar_do_google, daemon=True).start()


def mais_tempo(segundos=2 * LIMITE_COM_PRESSA_S):
    """Mais prazo para o pedido sem o qual o vídeo pedido na hora não vai (o título). Sem pressa, nada muda."""
    pressa = _pressa.get()
    if pressa is not None:
        pressa.prazo = max(pressa.prazo, pressa.gasto() + segundos)


def prazo_a_mais(segundos):
    """Mais segundos no prazo do vídeo pedido na hora, pelo pedido que só alguns vídeos fazem (o encurta_video). Sem pressa, nada muda."""
    pressa = _pressa.get()
    if pressa is not None:
        pressa.prazo += segundos


# O trabalho de fundo (a busca da madrugada dos campeões e as amostras do Claude) pode esperar: a cota do minuto volta logo, e o pedido
# espera por ela até ESPERA_DO_FUNDO_S, e tenta de novo até VOLTAS_DO_FUNDO vezes. E as amostras só vão à chave reserva: em 27/12/2026,
# as da manhã gastaram o limite do dia do melhor modelo na principal, a primeira dos vídeos do Rafael.
ESPERA_DO_FUNDO_S, VOLTAS_DO_FUNDO = 90, 3
SEM_COTA_NO_FUNDO = "sem cota agora, e este trabalho pode esperar"
# A tarefa inteira na reserva, pelo ambiente: as amostras que o Claude pede no video_ia.yml, que no fim dizem a conta.
_da_tarefa = SimpleNamespace(so_na=PAGA, respondidos=0, sem_resposta=0) if os.getenv("IA_SO_NA_RESERVA") else None
_fundo = contextvars.ContextVar("trabalho_de_fundo_da_ia", default=_da_tarefa)
if _da_tarefa is not None:
    atexit.register(lambda: print(f"IA, só na chave reserva: {_da_tarefa.respondidos} pedido(s) respondido(s) e "
                                  f"{_da_tarefa.sem_resposta} sem resposta"))


@contextlib.contextmanager
def de_fundo(so_na=None):
    """
    Os pedidos à IA feitos dentro do bloco, também os das tarefas e threads que ele abre, são de um trabalho que pode esperar: sem
    cota, ele espera a do minuto e não insiste nos modelos em pausa. so_na: só esta chave (GRATIS ou PAGA), quando há as duas. Dá a
    conta deles: respondidos e sem_resposta.
    """
    conta = SimpleNamespace(so_na=so_na, respondidos=0, sem_resposta=0)
    ficha = _fundo.set(conta)
    try:
        yield conta
    finally:
        _fundo.reset(ficha)


def _espera_do_fundo(volta):
    """
    Os segundos até o 1º modelo voltar, para o pedido do trabalho de fundo tentar de novo; None fora dele, com algum modelo ainda na
    vez, com a volta longe (a cota do dia) ou na última das VOLTAS_DO_FUNDO.
    """
    fundo = _fundo.get()
    if fundo is None or volta >= VOLTAS_DO_FUNDO or _vez_das_chaves():
        return None
    fora, melhores = _pausas_de_agora(), _melhores.get()
    servem = [modelo for modelo in MODELOS_CASCATA_GEMINI if melhores is None or not melhores.so_eles or modelo not in LEVES]
    voltam = [fora.get(_nome_da_pausa(modelo, chave), 0) for chave, _cliente in _chaves_de_agora() for modelo in servem]
    espera = min(voltam, default=float("inf")) - time.time()
    return max(1.0, espera) if espera <= ESPERA_DO_FUNDO_S else None


def _sem_resposta_no_fundo():
    """True, com o pedido na conta, quando ele é de um trabalho de fundo: ficar sem resposta é o combinado, e não uma falha."""
    fundo = _fundo.get()
    if fundo is None:
        return False
    fundo.sem_resposta += 1
    logger.info(f"⏸️ [IA] Sem resposta: {SEM_COTA_NO_FUNDO}.")
    return True


# Os modelos leves, os do fim da cascata, respondem quando a cota do dia dos bons acaba, e erram muito mais no que pede olho: em
# 01/01/2027, à tarde, a conferência do produto com a foto do anúncio deixou passar 7 vídeos de outro produto em 29, com a cota dos bons
# acabada na chave principal e a da reserva inteira, sem nenhum pedido no dia. Quem pede com_os_melhores vai aos bons das duas chaves
# antes de qualquer leve. As duas são do Nível gratuito, e nada é cobrado (DECISOES.md, Código e manutenção).
LEVES = frozenset(modelo for modelo in MODELOS_CASCATA_GEMINI if "lite" in modelo) | {"gemini-3-flash-preview"}
_melhores = contextvars.ContextVar("os_melhores_modelos_da_ia", default=None)


@contextlib.contextmanager
def com_os_melhores(so_eles=False):
    """
    Os pedidos à IA feitos dentro do bloco, também os das tarefas e threads que ele abre, vão aos modelos bons das duas chaves antes dos
    LEVES; so_eles: aos leves, nunca. Dá os que responderam (modelos, na ordem das respostas).
    """
    conta = SimpleNamespace(so_eles=so_eles, modelos=[])
    ficha = _melhores.set(conta)
    try:
        yield conta
    finally:
        _melhores.reset(ficha)


def _anotar_quem_respondeu(modelo):
    conta = _melhores.get()
    if conta is not None:
        conta.modelos.append(modelo)


# O que a IA respondeu durante uma edição, para o Claude repetir a mesma edição depois (caderno_da_edicao). Só quem abre o bloco recebe, e
# nada disso vai a log.
_caderno = contextvars.ContextVar("respostas_da_ia", default=None)


@contextlib.contextmanager
def anotando():
    """
    As respostas da IA aos pedidos feitos dentro do bloco, também os das tarefas e threads que ele abre, na ordem em que chegaram:
    [{"quem": "módulo.função" de quem pediu, "resposta": o texto, ou None sem resposta}].
    """
    respostas = []
    ficha = _caderno.set(respostas)
    try:
        yield respostas
    finally:
        _caderno.reset(ficha)


def _no_caderno(quem, texto):
    """O próprio texto da resposta, depois de anotado para quem abriu o bloco (anotando)."""
    if _caderno.get() is not None:
        _caderno.get().append({"quem": quem, "resposta": texto})
    return texto


def _no_relogio_da_pressa():
    """O bloco de um pedido à IA, que conta no prazo do vídeo pedido na hora; sem pressa, nada muda."""
    pressa = _pressa.get()
    return pressa.pedindo() if pressa is not None else contextlib.nullcontext()


def _sem_tempo():
    """True quando o prazo do vídeo pedido na hora acabou: o pedido nem sai."""
    pressa = _pressa.get()
    if pressa is None or pressa.resta() >= MENOR_LIMITE_S:
        return False
    pressa.sem_tempo += 1
    return True


def _anotar_a_pressa(modelo, chave, segundos):
    """Com pressa, soma o pedido à conta e manda o modelo lento para o fim da fila (_lentos_no_fim)."""
    pressa = _pressa.get()
    if pressa is None:
        return
    pressa.anotar(segundos)
    if segundos >= LENTO_COM_PRESSA_S:
        _lentos_com_pressa[_nome_da_pausa(modelo, chave)] = time.time() + ESPERA_MODELO_LENTO_S


def _lentos_no_fim(modelos, chave):
    """Os modelos da vez, com os que demoraram há pouco num pedido com pressa por último."""
    agora = time.time()
    return sorted(modelos, key=lambda m: _lentos_com_pressa.get(_nome_da_pausa(m, chave), 0) > agora)


def segundos_ate_virada_da_cota():
    """A cota diária do Gemini vira à meia-noite do horário do Pacífico."""
    agora = datetime.now(ZoneInfo("America/Los_Angeles"))
    virada = (agora + timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return (virada - agora).total_seconds()


def tempo_fora(erro_txt):
    """
    (segundos, motivo) que o modelo fica de fora por esse erro, ou None se o erro
    não é de cota nem de modelo inexistente (aí ele continua na cascata).
    """
    if "429" in erro_txt or "RESOURCE_EXHAUSTED" in erro_txt.upper() or "quota" in erro_txt.lower():
        if "PerDay" in erro_txt:
            return segundos_ate_virada_da_cota(), "cota do dia"
        prazo = re.search(r"retry\w*\W{0,6}(?:in\s+)?(\d+(?:\.\d+)?)s", erro_txt, re.IGNORECASE)
        if prazo:
            return float(prazo.group(1)) + 5, "cota do minuto"
        return ESPERA_COTA_S, "cota"
    if "NOT_FOUND" in erro_txt.upper():
        return ESPERA_MODELO_INEXISTENTE_S, "modelo não encontrado"
    return None


def _pausas_do_banco():
    """{modelo: hora em que volta} que os robôs guardaram no banco; {} quando não dá para ler."""
    try:
        dados = db.ler_config(CHAVE_DA_PAUSA, {})
        return {modelo: float(volta) for modelo, volta in dados.items()} if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _guardar_pausa(modelo, volta):
    """Grava no banco a pausa do modelo, para os outros robôs e as próximas rodadas; tira as vencidas."""
    def alterar(dados):
        agora = time.time()
        for vencido in [m for m, v in dados.items() if not isinstance(v, (int, float)) or v <= agora]:
            del dados[vencido]
        dados[modelo] = max(volta, dados.get(modelo, 0))

    try:
        _tabela_das_configuracoes()
        db.atualizar_config(CHAVE_DA_PAUSA, alterar)
    except Exception:
        pass


def _nome_da_pausa(modelo, chave=PAGA):
    """O nome da pausa no banco: o modelo, na chave paga (a do .env, como sempre foi), e "gratis/modelo" na grátis."""
    return modelo if chave == PAGA else f"{chave}/{modelo}"


def _pausas_de_agora():
    """As pausas do banco somadas às deste processo: {nome: hora em que volta}."""
    fora = _pausas_do_banco()
    for nome, volta in _fora_ate.items():
        fora[nome] = max(volta, fora.get(nome, 0))
    return fora


def _modelos_da_vez(chave=PAGA, ultima=True):
    """
    Os modelos da cascata sem pausa nesta chave. Com todos de fora, a última chave da vez tenta todos, como se
    não houvesse a pausa (o comportamento de sempre, com uma chave só); outra chave fica sem nenhum, e a vez passa
    para a seguinte.
    """
    agora = time.time()
    fora = _pausas_de_agora()
    livres = [m for m in MODELOS_CASCATA_GEMINI if fora.get(_nome_da_pausa(m, chave), 0) <= agora]
    if livres or not ultima:
        return livres
    return list(MODELOS_CASCATA_GEMINI)


def sem_credito(erro_txt):
    """
    True quando o erro é o do crédito pré-pago zerado (a chave inteira parada), e não a cota de um modelo: a do
    dia e a do minuto do plano grátis voltam sozinhas e ficam com a pausa do modelo (tempo_fora).
    """
    texto = (erro_txt or "").lower().replace("_", "").replace(" ", "")
    if any(pista in texto for pista in ("freetier", "perday", "perminute")):
        return False
    return "prepay" in texto or "paymentrequired" in texto or ("credit" in texto and "billing" in texto)


def _chave_parada(chave):
    """True enquanto a chave está de fora por falta de crédito."""
    return _pausas_de_agora().get(f"{SEM_CREDITO}:{chave}", 0) > time.time()


def _chaves_de_agora():
    """
    [(chave, cliente)] na ordem da P415 2: a grátis, quando guardada, e a do .env. A chave sem crédito fica de fora até a pausa dela
    passar, e o trabalho de fundo pode ir só a uma das duas (de_fundo).
    """
    chaves = []
    gratis, fundo = cliente_da_gratis(), _fundo.get()
    if gratis is not None and not _chave_parada(GRATIS):
        chaves.append((GRATIS, gratis))
    if not _chave_parada(PAGA):
        chaves.append((PAGA, client_genai))
    so_na = fundo.so_na if fundo is not None and gratis is not None else None
    return [par for par in chaves if so_na in (None, par[0])]


def _vez_das_chaves():
    """
    [(chave, cliente, modelos)]: as chaves de agora (_chaves_de_agora), cada uma com os modelos dela fora das pausas. O trabalho de fundo
    não insiste nos modelos em pausa: sem nenhum, ele espera ou fica para depois. Quem pediu com_os_melhores tem os bons de todas as
    chaves antes dos leves; sem nenhum fora das pausas, a vez de sempre.
    """
    chaves, no_fundo, melhores = _chaves_de_agora(), _fundo.get() is not None, _melhores.get()
    if melhores is not None:
        livres = [(chave, cliente, _modelos_da_vez(chave, ultima=False)) for chave, cliente in chaves]
        vez = [(chave, cliente, [modelo for modelo in modelos if (modelo in LEVES) is leve])
               for leve in ((False,) if melhores.so_eles else (False, True)) for chave, cliente, modelos in livres]
        vez = [(chave, cliente, _lentos_no_fim(modelos, chave) if _pressa.get() is not None else modelos)
               for chave, cliente, modelos in vez if modelos]
        if vez or melhores.so_eles:
            return vez
    vez = []
    for posicao, (chave, cliente) in enumerate(chaves):
        modelos = _modelos_da_vez(chave, ultima=posicao == len(chaves) - 1 and not no_fundo)
        if _pressa.get() is not None:
            modelos = _lentos_no_fim(modelos, chave)
        if modelos:
            vez.append((chave, cliente, modelos))
    return vez


def tempo_fora_pela_demora(segundos):
    """(segundos, motivo) que o modelo que falhou depois de `segundos` fica de fora, ou None se falhou rápido."""
    if segundos >= DEMORA_QUE_TIRA_DA_VEZ_S:
        return ESPERA_MODELO_LENTO_S, "lento"
    return None


def limite_da_resposta(limite=LIMITE_DA_RESPOSTA_S):
    """
    A configuração de cada pedido aos modelos: o limite de tempo (LIMITE_DA_RESPOSTA_S, ou o pedido; com pressa,
    LIMITE_COM_PRESSA_S, e nunca além do prazo).
    """
    from google.genai import types
    pressa, segundos = _pressa.get(), limite
    if pressa is not None:
        segundos = max(MENOR_LIMITE_S, min(LIMITE_COM_PRESSA_S, pressa.resta()))
    return types.GenerateContentConfig(http_options=types.HttpOptions(timeout=int(segundos * 1000)))


def _tirar_da_vez(modelo, erro_txt, segundos=0.0, chave=PAGA):
    """
    Tira o modelo da cascata desta chave conforme o erro, ou porque falhou depois de `segundos` demais,
    neste robô e no banco. True se tirou; SEM_CREDITO quando a chave inteira ficou de fora (o crédito
    pré-pago zerado vale para todos os modelos dela, e a vez passa para a chave seguinte).
    """
    if sem_credito(erro_txt):
        nome = f"{SEM_CREDITO}:{chave}"
        _fora_ate[nome] = time.time() + ESPERA_SEM_CREDITO_S
        _guardar_pausa(nome, _fora_ate[nome])
        volta = datetime.now() + timedelta(seconds=ESPERA_SEM_CREDITO_S)
        logger.warning(f"⏸️ [IA] Chave {chave} sem crédito: fora até {volta:%d/%m %H:%M}.")
        return SEM_CREDITO
    fora = tempo_fora(erro_txt) or tempo_fora_pela_demora(segundos)
    if fora is None:
        return False
    segundos, motivo = fora
    nome = _nome_da_pausa(modelo, chave)
    _fora_ate[nome] = time.time() + segundos
    _guardar_pausa(nome, _fora_ate[nome])
    volta = datetime.now() + timedelta(seconds=segundos)
    logger.warning(f"⏸️ [IA] {modelo} fora da cascata da chave {chave} até {volta:%d/%m %H:%M} ({motivo}).")
    return True


# Motivo da última falha de analisar_video_gemini. O bot_mestre mostra na tela de
# submissão quando a análise falha, em vez de um genérico "falha temporária".
ULTIMO_ERRO_IA = None

# Onde foi o tempo das análises de vídeo desde o último zerar_tempos_da_ia(): quantas análises, os
# segundos do envio do vídeo, do processamento dele no Google e das respostas dos modelos, e quantos
# modelos foram pedidos. Em 10/11, o título de um rascunho levou 15 min, e a rodada do robô da Shopee
# Vídeo passou do limite dela sem dizer onde o tempo foi. Só o robô, que faz uma análise de cada
# vez, lê (o bot_mestre pode fazer duas juntas e misturar as somas).
TEMPOS_DA_IA = {"analises": 0, "envio": 0.0, "processamento": 0.0, "resposta": 0.0, "modelos": 0}
# O pedido mais demorado a um modelo desde o último zerar_tempos_da_ia(): {"modelo", "segundos",
# "resultado"} (o resultado em palavras fixas: "respondeu", "vazio" ou "erro" com o tipo), ou None.
# Em 12/11, os 21 min de 2 títulos não diziam qual modelo segurou o pedido.
MAIS_LENTO = None


def zerar_tempos_da_ia():
    global MAIS_LENTO
    TEMPOS_DA_IA.update(analises=0, envio=0.0, processamento=0.0, resposta=0.0, modelos=0)
    MAIS_LENTO = None


def _anotar_o_mais_lento(modelo, segundos, resultado):
    global MAIS_LENTO
    if MAIS_LENTO is None or segundos > MAIS_LENTO["segundos"]:
        MAIS_LENTO = {"modelo": modelo, "segundos": segundos, "resultado": resultado}


@contextlib.contextmanager
def _medir(parte):
    """Soma em TEMPOS_DA_IA[parte] o tempo do bloco, com erro ou sem; a medida (.segundos) fica com o bloco."""
    medida = SimpleNamespace(segundos=0.0)
    comeco = time.monotonic()
    try:
        yield medida
    finally:
        medida.segundos = time.monotonic() - comeco
        TEMPOS_DA_IA[parte] += medida.segundos


# Os códigos do Google (finish_reason e block_reason) de resposta vazia pelo conteúdo do
# pedido (o vídeo junto com o texto): se repetem para o mesmo pedido. Quem pediu a análise
# põe o vídeo de lado; não é falha do robô nem da IA.
BLOQUEIOS_DO_CONTEUDO = {"PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "SAFETY", "IMAGE_SAFETY"}


def codigos_do_google(texto):
    """Os códigos de finish_reason e block_reason que aparecem no texto, sem o STOP."""
    return set(re.findall(r"(?:finish|block)_reason=<?(?:\w+\.)?([A-Z_]{3,})", texto or "")) - {"STOP"}


# O que o Google respondeu na última análise recusada pelo conteúdo, para o aviso ao Rafael:
# {"codigos": [...], "categorias": [(categoria, nível), ...]}; None se a última não foi
# recusada. O Google não diz o motivo detalhado: só o código e, às vezes, a categoria.
ULTIMA_RECUSA = None


def _nome_do_google(valor):
    """O nome de um enum do Google (HarmCategory.HARM_CATEGORY_X, BlockedReason.Y), sem o prefixo."""
    return str(getattr(valor, "name", valor) or "").rsplit(".", 1)[-1]


def categorias_da_recusa(response):
    """As categorias que o Google marcou (bloqueadas ou com nível médio ou alto): {(categoria, nível)}."""
    marcadas = set()
    avaliacoes = list(getattr(getattr(response, "prompt_feedback", None), "safety_ratings", None) or [])
    for cand in getattr(response, "candidates", None) or []:
        avaliacoes += list(getattr(cand, "safety_ratings", None) or [])
    for avaliacao in avaliacoes:
        nivel = _nome_do_google(getattr(avaliacao, "probability", ""))
        if getattr(avaliacao, "blocked", False) or nivel in ("MEDIUM", "HIGH"):
            marcadas.add((_nome_do_google(getattr(avaliacao, "category", "")), nivel))
    return marcadas


class ConteudoBloqueado(Exception):
    """Nenhum modelo deu o texto, e algum recusou o pedido pelo conteúdo (BLOQUEIOS_DO_CONTEUDO)."""


def _motivo_resposta_vazia(response):
    """Explica por que a resposta veio sem texto (bloqueio de segurança, corte, filtro)."""
    try:
        pedacos = []
        feedback = getattr(response, "prompt_feedback", None)
        if feedback:
            pedacos.append(f"prompt_feedback={feedback}")
        for cand in (getattr(response, "candidates", None) or []):
            razao = getattr(cand, "finish_reason", None)
            if razao:
                pedacos.append(f"finish_reason={razao}")
            seguranca = getattr(cand, "safety_ratings", None)
            if seguranca:
                pedacos.append(f"safety={seguranca}")
        return " ; ".join(str(p) for p in pedacos) or "resposta sem candidatos"
    except Exception as e:
        return f"motivo ilegível ({e})"

async def gerar_texto_gemini(prompt, imagens=None):
    """
    Gera texto com o primeiro modelo da cascata que responder. imagens: [(bytes, tipo)] que
    vão junto com o pedido (a tela de um vídeo, para a IA falar do que aparece nele).

    Devolve o texto ou None se todos falharem (não grava ULTIMO_ERRO_IA).
    """
    conteudo = prompt
    if imagens:
        from google.genai import types
        conteudo = [*(types.Part.from_bytes(data=dados, mime_type=tipo) for dados, tipo in imagens), prompt]
    quem = _quem_pediu()
    with _no_relogio_da_pressa():
        return _no_caderno(quem, await _texto_da_cascata(conteudo, quem))


async def _texto_da_cascata(conteudo, quem):
    volta, acabou = 0, False
    while not acabou:
        volta += 1
        acabou, texto = await _uma_passada(conteudo, quem)
        if texto:
            return texto
        espera = None if acabou else _espera_do_fundo(volta)
        if espera is None:
            break
        await asyncio.sleep(espera)
    if not acabou and not _sem_resposta_no_fundo():
        logger.error("❌ [IA] Falha crítica: Nenhum motor da cascata respondeu.")
    return None


async def _uma_passada(conteudo, quem):
    """Os modelos da vez, um a um: (acabou, o texto do 1º que responder). Acaba também quando o prazo do pedido com pressa passou."""
    for chave, cliente, modelos in _vez_das_chaves():
        for modelo_nome in modelos:
            if _sem_tempo():
                logger.warning(f"⚠️ [IA] {SEM_TEMPO}.")
                return True, None
            comeco = time.monotonic()
            try:
                logger.debug(f"⏳ [IA] Consultando motor: {modelo_nome} (chave {chave})...")

                response = await asyncio.to_thread(
                    cliente.models.generate_content,
                    model=modelo_nome,
                    contents=conteudo,
                    config=limite_da_resposta(),
                )
                if _pressa.get() is not None:
                    _anotar_a_pressa(modelo_nome, chave, time.monotonic() - comeco)

                if response and response.text:
                    logger.info(f"✅ [IA] Sucesso com o modelo {modelo_nome} (chave {chave})!")
                    _contar_o_uso(chave, quem)
                    _anotar_quem_respondeu(modelo_nome)
                    return True, response.text.strip()

            except Exception as e:
                gasto = time.monotonic() - comeco
                _anotar_a_pressa(modelo_nome, chave, gasto)
                tirou = _tirar_da_vez(modelo_nome, str(e), gasto, chave)
                if tirou == SEM_CREDITO:
                    break
                if not tirou:
                    logger.warning(f"⚠️ [IA] Erro no modelo {modelo_nome} (chave {chave}): {str(e)[:80]}...")
                continue
    return False, None


class _FicaParaDepois(Exception):
    """O pedido de um trabalho de fundo (de_fundo) ficou sem resposta."""


class _EnvioFalhou(Exception):
    """O vídeo não subiu ao Google nas tentativas (o erro de rede da última fica em __cause__)."""


def _enviar_ao_google(chave, cliente, caminho_video):
    """O vídeo no Google Storage, já processado. O envio tem 3 tentativas; sem nenhuma, _EnvioFalhou."""
    logger.info(f"🚀 [IA] Iniciando upload do vídeo para o Google Storage (chave {chave})...")
    video_gemini = None
    with _medir("envio"):
        for tentativa in range(3):
            try:
                video_gemini = cliente.files.upload(file=caminho_video)
                if video_gemini:
                    break
            except Exception as erro_rede:
                logger.warning(f"⚠️ [IA] Tentativa {tentativa+1}/3 falhou por instabilidade: {erro_rede}")
                if tentativa < 2:
                    time.sleep(3)
                else:
                    raise _EnvioFalhou() from erro_rede
    try:
        with _medir("processamento"):
            while video_gemini.state.name == "PROCESSING":
                logger.info("⏳ [IA] O vídeo está sendo processado nos servidores da Google...")
                if _sem_tempo():
                    raise Exception(SEM_TEMPO)
                time.sleep(2)
                video_gemini = cliente.files.get(name=video_gemini.name)

        if video_gemini.state.name == "FAILED":
            raise Exception("Falha de processamento no servidor do Google.")
    except BaseException:
        _apagar_do_google(cliente, video_gemini)
        raise
    logger.info("✅ [IA] Vídeo pronto! Gerando a copy...")
    return video_gemini


def _apagar_do_google(cliente, video_gemini):
    """Tira o vídeo do Google; a falha só vai ao log (o Google apaga sozinho em 2 dias)."""
    if not video_gemini:
        return
    try:
        cliente.files.delete(name=video_gemini.name)
        logger.info("🧹 [IA] Vídeo excluído do servidor do Google para liberar cota.")
    except Exception as e_del:
        logger.warning(f"⚠️ [IA] Falha ao excluir vídeo do Google: {e_del}")


def _analisar_na_chave(chave, cliente, modelos, caminho_video, partes_das_imagens, prompt, falhas, recusa,
                       ultima=True):
    """
    A análise do vídeo numa chave: o envio (o arquivo fica no projeto da chave, então cada chave sobe
    o seu), o processamento e os modelos dela em ordem. O texto, ou None com o motivo de cada modelo
    em `falhas` e as recusas pelo conteúdo em `recusa`. O vídeo sai do Google no fim, com sucesso ou
    não, para não gastar a cota de armazenamento; com pressa, ele fica para as outras perguntas sobre
    ele e sai no fim delas (com_pressa). A falha do envio levanta o erro na última chave da vez e,
    antes dela, passa a vez à chave seguinte.
    """
    pressa = _pressa.get()
    try:
        if pressa is None:
            video_gemini = _enviar_ao_google(chave, cliente, caminho_video)
        else:
            video_gemini = pressa.video_no_google(chave, cliente, caminho_video,
                                                  lambda: _enviar_ao_google(chave, cliente, caminho_video))
    except _EnvioFalhou as e:
        if ultima:
            raise e.__cause__
        falhas.append(f"chave {chave}: envio {type(e.__cause__).__name__}")
        return None

    try:
        for modelo_nome in modelos:
            if _sem_tempo():
                falhas.append(SEM_TEMPO)
                return None
            TEMPOS_DA_IA["modelos"] += 1
            medida = SimpleNamespace(segundos=0.0)
            try:
                with _medir("resposta") as medida:
                    response = cliente.models.generate_content(
                        model=modelo_nome,
                        contents=[video_gemini, *partes_das_imagens, prompt],
                        config=limite_da_resposta(),
                    )
                _anotar_a_pressa(modelo_nome, chave, medida.segundos)

                texto = None
                try:
                    texto = response.text
                except Exception as erro_texto:
                    falhas.append(f"{modelo_nome}: .text falhou ({erro_texto})")

                _anotar_o_mais_lento(modelo_nome, medida.segundos, "respondeu" if texto else "vazio")
                if texto:
                    logger.info(f"✅ [IA] Sucesso com o modelo {modelo_nome} (chave {chave})!")
                    _anotar_quem_respondeu(modelo_nome)
                    return texto.strip()

                # Respondeu, mas vazio: quase sempre é bloqueio de segurança do Google.
                motivo = _motivo_resposta_vazia(response)
                falhas.append(f"{modelo_nome}: VAZIO ({motivo})")
                if BLOQUEIOS_DO_CONTEUDO & codigos_do_google(motivo):
                    recusa["vezes"] += 1
                    recusa["codigos"] |= codigos_do_google(motivo)
                    recusa["categorias"] |= categorias_da_recusa(response)
                logger.warning(f"⚠️ [IA] {modelo_nome} devolveu resposta vazia → {motivo}")

            except Exception as erro_modelo:
                erro_txt = str(erro_modelo)
                _anotar_a_pressa(modelo_nome, chave, medida.segundos)
                _anotar_o_mais_lento(modelo_nome, medida.segundos, f"erro {type(erro_modelo).__name__}")
                falhas.append(f"{modelo_nome}: {type(erro_modelo).__name__} {erro_txt[:150]}")
                tirou = _tirar_da_vez(modelo_nome, erro_txt, medida.segundos, chave)
                if tirou == SEM_CREDITO:
                    return None
                if not tirou:
                    logger.warning(f"⚠️ [IA] Erro em {modelo_nome}: {type(erro_modelo).__name__} → {erro_txt[:200]}")
        return None
    finally:
        if pressa is None:
            _apagar_do_google(cliente, video_gemini)


async def analisar_video_gemini(caminho_video, prompt, imagens=None):
    """
    Sobe o vídeo para o Gemini, espera o processamento e pede a análise com
    `prompt`, tentando os modelos da cascata em ordem. imagens: [(bytes, tipo)] que
    vão junto com o vídeo (a foto do anúncio, para a IA comparar com o vídeo); com um
    rótulo, [(bytes, tipo, texto)], o texto vai logo antes da imagem, para a IA saber de
    qual anúncio é cada foto.

    O vídeo é sempre apagado do Google no final, com sucesso ou não, para não
    gastar a cota de armazenamento. O upload tem 3 tentativas. Com as duas chaves
    (P415 2), a grátis tenta primeiro, e a paga sobe o vídeo dela só quando nenhum
    modelo da grátis respondeu (_analisar_na_chave). Roda numa thread porque a SDK
    é bloqueante. Devolve o texto ou None; em falha, o motivo fica em ULTIMO_ERRO_IA.
    """
    quem = _quem_pediu()   # antes da thread, que não mostra quem pediu
    return _no_caderno(quem, await _analise_do_video(caminho_video, prompt, imagens, quem))


async def _analise_do_video(caminho_video, prompt, imagens, quem):
    """O analisar_video_gemini, com quem já sabido."""
    global ULTIMO_ERRO_IA, ULTIMA_RECUSA
    ULTIMA_RECUSA = None
    if _sem_tempo():
        ULTIMO_ERRO_IA = SEM_TEMPO
        logger.warning(f"⚠️ [IA] {SEM_TEMPO}.")
        return None

    def processar_ia():
        TEMPOS_DA_IA["analises"] += 1
        from google.genai import types
        partes_das_imagens = []
        for dados, tipo, *rotulo in imagens or []:
            partes_das_imagens += [*rotulo, types.Part.from_bytes(data=dados, mime_type=tipo)]

        falhas = []   # motivo de cada modelo, para a mensagem de erro final
        # Os modelos que responderam vazio pelo conteúdo do pedido e o que o Google disse nessas recusas.
        recusa = {"vezes": 0, "codigos": set(), "categorias": set()}
        for volta in range(1, VOLTAS_DO_FUNDO + 1):
            vez = _vez_das_chaves()
            if not vez and _fundo.get() is None:
                raise Exception("Nenhuma chave da IA com crédito agora (a chave paga parada por falta de crédito).")
            for posicao, (chave, cliente, modelos) in enumerate(vez):
                texto = _analisar_na_chave(chave, cliente, modelos, caminho_video, partes_das_imagens, prompt,
                                           falhas, recusa, ultima=posicao == len(vez) - 1)
                if texto:
                    _contar_o_uso(chave, quem)
                    return texto
                if recusa["vezes"]:
                    # A recusa pelo conteúdo se repete na outra chave: o crédito da paga não vai nela.
                    break
            espera = None if recusa["vezes"] else _espera_do_fundo(volta)
            if espera is None:
                break
            time.sleep(espera)
        if not recusa["vezes"] and _sem_resposta_no_fundo():
            raise _FicaParaDepois()

        mensagem = "Todos os modelos da cascata falharam → " + " | ".join(falhas)
        # Com uma recusa pelo conteúdo, quem pediu põe o vídeo de lado (os outros modelos
        # sem cota ou com erro passageiro não mudam isso).
        if recusa["vezes"]:
            raise ConteudoBloqueado(mensagem, {"codigos": sorted(recusa["codigos"]),
                                               "categorias": sorted(recusa["categorias"])})
        raise Exception(mensagem)

    try:
        with _no_relogio_da_pressa():
            return await asyncio.to_thread(processar_ia)
    except _FicaParaDepois:
        ULTIMO_ERRO_IA = SEM_COTA_NO_FUNDO
        return None
    except ConteudoBloqueado as e:
        # Quem pediu põe o vídeo de lado: aviso, não erro do robô.
        mensagem, ULTIMA_RECUSA = e.args
        ULTIMO_ERRO_IA = mensagem[:400]
        logger.warning(f"🚫 [IA] O Google recusou o pedido pelo conteúdo (vídeo e texto): {mensagem}")
        return None
    except Exception as e:
        ULTIMO_ERRO_IA = str(e)[:400]
        logger.error(f"❌ [IA] Falha crítica na análise do vídeo: {e}")
        return None


# --- Os modelos que a chave enxerga (modelos_ia.yml) ---

# Modelos de generateContent que não servem aos robôs (imagem, voz, embeddings, vídeo do Omni...).
FORA_DOS_ROBOS = ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use", "veo", "imagen",
                  "transcribe", "banana", "customtools", "omni")


def modelos_da_chave():
    """Os modelos Gemini de texto (generateContent) que a chave do .env enxerga, só os nomes."""
    nomes = (m.name.split("/")[-1] for m in client_genai.models.list() if "generateContent" in (m.supported_actions or []))
    return sorted(n for n in nomes if n.startswith("gemini") and not any(p in n for p in FORA_DOS_ROBOS))


# As pistas do erro de cota sem prazo (nem o do dia, nem o do minuto), em palavras fixas para o log público do
# modelos_ia.yml: o crédito pago que acabou só volta pelo faturamento da chave, coisa do Rafael; a cota do plano
# grátis vira sozinha. Em 17/12/2026, às 20:2x, os 13 modelos da chave deram só "cota", sem dizer qual.
PISTAS_DA_COTA = (("prepay", "sem crédito pré-pago"), ("credit", "sem crédito"), ("billing", "faturamento"),
                  ("freetier", "plano grátis"), ("perminute", "do minuto"), ("perday", "do dia"),
                  ("project", "do projeto"))


def pistas_da_cota(erro_txt):
    """As pistas fixas que o texto do erro de cota traz (PISTAS_DA_COTA), entre parênteses; "" sem nenhuma."""
    texto = (erro_txt or "").lower()
    pistas = [rotulo for chave, rotulo in PISTAS_DA_COTA if chave in texto]
    return f" ({', '.join(dict.fromkeys(pistas))})" if pistas else ""


def clientes_das_chaves():
    """[(chave, cliente)] na ordem de uso: a grátis, quando guardada, e a paga (a do .env)."""
    gratis = cliente_da_gratis()
    return ([(GRATIS, gratis)] if gratis is not None else []) + [(PAGA, client_genai)]


def testar_modelo(modelo, com_limite=False, chave=PAGA, cliente=None, limite=LIMITE_DA_RESPOSTA_S):
    """
    Uma chamada curta ao modelo: "responde", ou o motivo fixo de não responder (a cota, com as pistas dela).
    com_limite: com o limite de tempo dos pedidos (LIMITE_DA_RESPOSTA_S, ou o de limite, em segundos), para quem não
    pode ficar preso esperando (o aviso dos graves, alertas.py). chave: a do .env (PAGA) ou a grátis (GRATIS); cliente:
    o de uma chave que ainda não foi guardada (a que o Rafael manda pelo bot, conferida antes de guardar).
    """
    if cliente is None:
        cliente = client_genai if chave == PAGA else cliente_da_gratis()
    if cliente is None:
        return "sem a chave"
    try:
        extra = {"config": limite_da_resposta(limite)} if com_limite else {}
        resposta = cliente.models.generate_content(model=modelo, contents="Responda só: ok", **extra)
        return "responde" if (resposta and resposta.text) else "resposta vazia"
    except Exception as e:
        fora = tempo_fora(str(e))
        if not fora:
            return f"erro {type(e).__name__}"
        return fora[1] + pistas_da_cota(str(e)) if fora[1] == "cota" else fora[1]


# O teste do modelos_ia.yml tem 8 minutos para todos os modelos nas duas chaves. Em 28/12/2026, um pedido sem resposta
# segurou os outros até o fim deles, e o log saiu vazio: cada modelo tem o seu limite, e quatro vão ao mesmo tempo.
LIMITE_DO_TESTE_S = 45
TESTES_AO_MESMO_TEMPO = 4


def testar_todos(modelos, chave=PAGA):
    """{modelo: o que ele respondeu à chamada curta}, na chave pedida, cada um por até LIMITE_DO_TESTE_S."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(TESTES_AO_MESMO_TEMPO) as fila:
        respostas = fila.map(lambda modelo: testar_modelo(modelo, True, chave, limite=LIMITE_DO_TESTE_S), modelos)
        return dict(zip(modelos, respostas))


def relatorio_dos_modelos(da_chave, testar=None):
    """
    As linhas do modelos_ia.yml: cada modelo da cascata, se a chave enxerga e (com testar)
    se responde, e os modelos de texto da chave que não estão na cascata. Só nomes de
    modelo e motivos fixos: o log do Actions é público.
    """
    def situacao(modelo):
        partes = ["na chave" if modelo in da_chave else "fora da chave"]
        if testar:
            partes.append(testar(modelo))
        return ", ".join(partes)

    linhas = ["== Cascata (na ordem)"] + [f"{modelo}: {situacao(modelo)}" for modelo in MODELOS_CASCATA_GEMINI]
    novos = [m for m in da_chave if m not in MODELOS_CASCATA_GEMINI and m not in DESCONTINUADOS]
    linhas.append("== Modelos de texto da chave fora da cascata")
    linhas += [f"{modelo}: {situacao(modelo)}" for modelo in novos] or ["nenhum"]
    velhos = [m for m in DESCONTINUADOS if m in da_chave]
    linhas.append("== Descontinuados pelo Google que a chave ainda enxerga (não voltam)")
    linhas += velhos or ["nenhum"]
    return linhas


def relatorio_da_gratis(testar=None):
    """
    As linhas da chave grátis no modelos_ia.yml (P415 2): se o bot guardou uma e, com testar, cada modelo da
    cascata nela. Só nomes de modelo, datas e motivos fixos; a chave mesmo, nunca.
    """
    guardada = quando_a_gratis_foi_guardada()
    if not guardada:
        return ["== Chave grátis (a primeira dos robôs, P415 2)", "nenhuma guardada pelo bot"]
    linhas = [f"== Chave grátis (a primeira dos robôs, P415 2): guardada em {guardada}"]
    if testar:
        linhas += [f"{modelo}: {testar(modelo, chave=GRATIS)}" for modelo in MODELOS_CASCATA_GEMINI]
    return linhas


if __name__ == "__main__":
    if not sys.argv[1:] or sys.argv[1] != "modelos":
        print("Uso: python3 api_gemini.py modelos [--testar]")
        sys.exit(2)
    logging.disable(logging.CRITICAL)
    testando, enxerga = "--testar" in sys.argv, modelos_da_chave()
    # As linhas de cada chave saem logo que ela acaba: o que passar do tempo do workflow não leva as de antes.
    na_paga = testar_todos([m for m in {**dict.fromkeys(MODELOS_CASCATA_GEMINI), **dict.fromkeys(enxerga)}
                            if m not in DESCONTINUADOS]) if testando else None
    print("\n".join(relatorio_dos_modelos(enxerga, na_paga and na_paga.get)), flush=True)
    na_gratis = testar_todos(MODELOS_CASCATA_GEMINI, GRATIS) if testando and quando_a_gratis_foi_guardada() else None
    print("\n".join(relatorio_da_gratis(na_gratis and (lambda modelo, chave: na_gratis[modelo]))), flush=True)

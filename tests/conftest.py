"""
Base dos testes: ambiente falso, pasta temporária e fakes do Telegram.

Os robôs leem o .env e gravam em caminhos relativos (banco_dados.db, temp/,
archive/). Aqui as variáveis são montadas na hora (nenhuma credencial real, nada
com cara de token para o GitGuardian) e cada teste roda numa pasta vazia, com
banco novo. Nada toca a rede: Telegram e IA são substituídos por fakes.

Rodar: python3 -m pytest tests -q
Opções (o CI usa as duas, em várias rodadas):
  --ordem aleatoria   embaralha a ordem dos testes; a semente sai no fim, e
                      --ordem <semente> repete a mesma ordem.
  --relogio HH:MM     cada teste começa nessa hora de Brasília (de hoje), com o
                      relógio andando a partir dali.
"""
import asyncio
import importlib
import logging
import os
import random
import sqlite3
import sys
import tempfile
from types import SimpleNamespace

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from cryptography.fernet import Fernet  # noqa: E402

os.environ.update({
    "TELEGRAM_TOKEN": "123456789:" + "A" * 35,
    "TELEGRAM_TOKEN_DOWNLOADER": "123456789:" + "B" * 35,
    "API_ID": "12345",
    "API_HASH": "0" * 32,
    "GEMINI_KEY": "teste",
    "SHOPEE_APP_ID": "1",
    "SHOPEE_APP_SECRET": "teste",
    "BREVO_API_KEY": "teste",
    "BREVO_SENHA": "teste",
    "GMAIL_SENHA": "teste",
    "EMAIL_REMETENTE_NOTAS": "teste@exemplo.com",
    "NOME_REMETENTE_NOTAS": "teste",
    "CHAVE_MESTRA_CONTAS": Fernet.generate_key().decode(),
})

# A importação dos robôs já cria pastas e arquivos (temp/notas_fiscais, sessões):
# que seja numa pasta descartável, uma vez, antes de qualquer teste. Importados só
# no primeiro teste que os usa, as sobras cairiam na pasta desse teste, e o
# resultado dependeria da ordem em que os testes rodam.
os.chdir(tempfile.mkdtemp(prefix="shopee_testes_"))
for _modulo in ("bot_mestre", "pool_contas", "espelhador_videos_autorais", "divulgacao_canal",
                "downloader_bot"):
    importlib.import_module(_modulo)

import pytest  # noqa: E402
import time_machine  # noqa: E402
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

FUSO_TESTES = ZoneInfo("America/Sao_Paulo")


def pytest_addoption(parser):
    parser.addoption("--ordem", default=None, metavar="aleatoria|SEMENTE",
                     help="Embaralha a ordem dos testes; com um número, repete uma ordem anterior.")
    parser.addoption("--relogio", default=None, metavar="HH:MM[:SS]",
                     help="Cada teste começa nessa hora de Brasília; o relógio anda a partir dali.")


def _semente(config):
    ordem = config.getoption("--ordem")
    if not ordem:
        return None
    if not hasattr(config, "_semente_ordem"):
        config._semente_ordem = random.randrange(10**6) if ordem == "aleatoria" else int(ordem)
    return config._semente_ordem


def pytest_collection_modifyitems(config, items):
    # Teste que só passa numa certa ordem depende de sobra deixada por outro teste.
    semente = _semente(config)
    if semente is not None:
        random.Random(semente).shuffle(items)


def pytest_terminal_summary(terminalreporter, config):
    if config.getoption("--relogio"):
        terminalreporter.write_line(f"Relógio dos testes: {config.getoption('--relogio')} (Brasília)")
    semente = _semente(config)
    if semente is not None:
        terminalreporter.write_line(f"Ordem aleatória: semente {semente} (repita com --ordem {semente})")


def _instante(hora):
    h, m, *s = (int(x) for x in hora.split(":"))
    return datetime.now(FUSO_TESTES).replace(hour=h, minute=m, second=s[0] if s else 0, microsecond=0)


@pytest.fixture(autouse=True)
def relogio_da_rodada(request):
    """Com --relogio, todo teste roda naquela hora: o CI passa a suíte de madrugada, de dia e de noite."""
    hora = request.config.getoption("--relogio")
    if not hora:
        yield
        return
    with time_machine.travel(_instante(hora), tick=True):
        yield


@pytest.fixture
def relogio():
    """relogio("15:00"): o teste passa a acontecer nessa hora de Brasília, com o relógio andando."""
    viagens = []

    def fixar(hora):
        viagem = time_machine.travel(_instante(hora), tick=True)
        viagem.start()
        viagens.append(viagem)
    yield fixar
    for viagem in reversed(viagens):
        viagem.stop()


@pytest.fixture(autouse=True)
def pasta_limpa(tmp_path, monkeypatch):
    """Cada teste numa pasta vazia: banco, temp/ e archive/ novos."""
    monkeypatch.chdir(tmp_path)
    os.makedirs("temp", exist_ok=True)
    os.makedirs("archive", exist_ok=True)
    logging.disable(logging.CRITICAL)
    yield
    logging.disable(logging.NOTSET)


@pytest.fixture(autouse=True)
def celular_na_pasta_do_teste(tmp_path, monkeypatch):
    """
    A trava do celular, os rascunhos, os casos do robô, as cópias do Canal Afiliados, os vídeos que esperam a edição
    do Claude e os vídeos de todos os segundos das aulas na pasta do teste, nunca na casa de quem roda.
    """
    import apelacoes_shopee_video
    import caderno_da_edicao
    import casos_robo
    import celular_robo
    import cursos_robo
    import edicao_claude
    import editor_pelo_bot
    import flow_shopee_video
    import encurta_video
    import gaveta_dos_amigos
    import nitidez_do_video
    import pack_de_videos
    import pedidos_do_canal
    import robo_shopee_video
    import videos_dos_campeoes
    monkeypatch.setattr(celular_robo, "ARQUIVO_TRAVA", str(tmp_path / "celular.trava"))
    # As gravações das aulas que esperam o ajudante e os arquivos do Flow (a foto da produção) também: os testes que
    # não trocavam essas pastas escreviam na casa de quem roda.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(tmp_path / "aulas_brutas"))
    monkeypatch.setattr(flow_shopee_video, "PASTA", str(tmp_path / "flow"))
    monkeypatch.setattr(edicao_claude, "PASTA", str(tmp_path / "para_o_claude"))
    monkeypatch.setattr(edicao_claude, "PASTA_DOS_EDITADOS", str(tmp_path / "editados"))
    monkeypatch.setattr(editor_pelo_bot, "PASTA", str(tmp_path / "editor_pelo_bot"))
    monkeypatch.setattr(robo_shopee_video, "PASTA_RASCUNHOS", str(tmp_path / "rascunhos"))
    monkeypatch.setattr(casos_robo, "PASTA", str(tmp_path / "casos"))
    monkeypatch.setattr(pedidos_do_canal, "PASTA", str(tmp_path / "canal"))
    monkeypatch.setattr(apelacoes_shopee_video, "PASTA_DOS_QUADROS", str(tmp_path / "quadros"))
    monkeypatch.setattr(pack_de_videos, "PASTA", str(tmp_path / "pack"))
    monkeypatch.setattr(gaveta_dos_amigos, "PASTA", str(tmp_path / "gaveta"))
    monkeypatch.setattr(nitidez_do_video, "PASTA", str(tmp_path / "nitidez"))
    monkeypatch.setattr(caderno_da_edicao, "PASTA", str(tmp_path / "cadernos"))
    monkeypatch.setattr(encurta_video, "PASTA_DOS_EXEMPLOS", str(tmp_path / "exemplos_curtos"))
    monkeypatch.setattr(videos_dos_campeoes, "PASTA", str(tmp_path / "campeoes"))
    monkeypatch.setattr(cursos_robo, "PASTA_DOS_SEGUNDOS", str(tmp_path / "segundos"))


@pytest.fixture(autouse=True)
def sem_reconhecimento_de_voz(monkeypatch):
    """
    Os testes rodam sem rede: o reconhecimento de voz (faster-whisper) nunca baixa o modelo. O de
    mentira falha ao abrir, e as legendas ficam com o tempo da IA; o teste que quer as palavras do
    áudio põe o seu no lugar (sys.modules["faster_whisper"]).
    """
    import sys
    import types

    class SemModelo:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("os testes não baixam o modelo de voz")

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=SemModelo))
    # A fala que um teste ouviu e as medidas do som não passam ao seguinte (o videos.py guarda as de cada arquivo).
    from collections import OrderedDict

    import videos
    monkeypatch.setattr(videos, "_falas_ouvidas", OrderedDict())
    monkeypatch.setattr(videos, "_medidas", OrderedDict())


@pytest.fixture(autouse=True)
def sem_a_oferta_de_outro_teste(monkeypatch):
    """A oferta que o modo assistente guarda de cada link por 3 h (_ofertas_vistas) não passa de um teste ao seguinte."""
    import assistente_shopee_video
    monkeypatch.setattr(assistente_shopee_video, "_ofertas_vistas", {})


@pytest.fixture(autouse=True)
def produto_conferido_no_assistente(monkeypatch):
    """
    No modo assistente, o produto do link é sempre o do vídeo: a conferência com a foto do anúncio são mais pedidos à IA
    e à API, que os testes do envio não esperam. Os da conferência chamam a de verdade.
    """
    import assistente_shopee_video

    async def confere(_video):
        return True
    monkeypatch.setattr(assistente_shopee_video, "_o_produto_confere", confere)


@pytest.fixture(autouse=True)
def sem_a_revisao_do_comentario(monkeypatch):
    """
    O comentário escrito pela IA de mentira vai como veio: a revisão do português (interacoes.revisar) é mais um pedido
    à IA, que os testes que contam os pedidos não esperam. Os da revisão chamam a de verdade.
    """
    import interacoes_shopee_video

    async def como_veio(texto):
        return texto
    monkeypatch.setattr(interacoes_shopee_video, "revisar", como_veio)


@pytest.fixture(autouse=True)
def curso_so_de_madrugada(monkeypatch):
    """
    Os testes valem para o jeito de sempre do curso, só de madrugada e com o robô no Horário dele; o curso o dia todo
    (P332 1, enquanto ele não termina) fica só nos testes que o ligam.
    """
    import cursos_robo
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", False)


@pytest.fixture(autouse=True)
def sem_o_leitor_de_texto(monkeypatch):
    """
    O leitor do texto do criador (o tesseract), a medida dos rostos, a nitidez refeita, a fala cortada, os defeitos da origem, a caixinha
    no lugar do título, a estrela da IA e o caderno da edição: só os testes deles os ligam.
    """
    import caderno_da_edicao
    import caixinha_do_titulo
    import defeitos_da_origem
    import estrela_da_ia
    import fala_cortada
    import nitidez_do_video
    import rostos
    import texto_do_criador
    monkeypatch.setattr(texto_do_criador, "LIGADO", False)
    monkeypatch.setattr(rostos, "LIGADO", False)
    monkeypatch.setattr(nitidez_do_video, "LIGADO", False)
    monkeypatch.setattr(fala_cortada, "LIGADO", False)
    monkeypatch.setattr(defeitos_da_origem, "LIGADO", False)
    monkeypatch.setattr(estrela_da_ia, "LIGADO", False)
    monkeypatch.setattr(caixinha_do_titulo, "LIGADA", False)
    monkeypatch.setattr(caderno_da_edicao, "LIGADO", False)


@pytest.fixture(autouse=True)
def sem_a_conta_principal(monkeypatch):
    """No erro de rede, o bot não espera a conta principal olhar o canal (chegou_ao_canal): só os testes dela esperam."""
    import chegou_ao_canal
    monkeypatch.setattr(chegou_ao_canal, "ESPERA_DO_BOT", 0)
    monkeypatch.setattr(chegou_ao_canal, "_falhou_em", {})


@pytest.fixture(autouse=True)
def sem_ia_de_verdade(monkeypatch):
    """
    Os testes rodam sem rede: o pedido que chega ao cliente do Google (o teste que não pôs a sua IA de mentira) falha
    na hora, como a IA sem resposta, em vez de tentar a rede. O teste que quer a resposta põe o seu no lugar.
    """
    import api_gemini

    class SemRede:
        """Cada parte do cliente (models, files...) existe e fica a mesma, para o teste pôr a sua no lugar com o
        monkeypatch; o pedido feito por ela falha na hora."""

        def __getattr__(self, nome):
            if nome.startswith("__"):
                raise AttributeError(nome)
            parte = SemRede()
            object.__setattr__(self, nome, parte)
            return parte

        def __call__(self, *args, **kwargs):
            raise RuntimeError("os testes não chamam a IA de verdade")

    monkeypatch.setattr(api_gemini, "client_genai", SemRede())
    # A chave grátis (P415 2) que um teste guarda no banco também ganha um cliente sem rede, e a memória dela e
    # das pausas começa vazia em cada teste (um teste não depende do que o outro deixou).
    monkeypatch.setattr(api_gemini, "_novo_cliente", lambda chave: SemRede())
    monkeypatch.setattr(api_gemini, "_gratis", {"lida_em": None, "chave": None, "cliente": None})
    monkeypatch.setattr(api_gemini, "_fora_ate", {})


@pytest.fixture(autouse=True)
def sem_telegram_de_verdade(monkeypatch):
    """
    Os testes rodam sem rede: a chamada ao Bot API pelo urllib (o aviso no privado do Rafael, do avisar_rafael) que o
    teste não pôs no lugar falha na hora, em vez de tentar o Telegram com o token falso, e o teste falha no fim,
    dizendo qual aviso ficou sem a sua versão de mentira (ex.: a fixture avisos).
    """
    import urllib.request
    original = urllib.request.urlopen
    tentativas = []

    def urlopen(pedido, *args, **kwargs):
        endereco = pedido.full_url if isinstance(pedido, urllib.request.Request) else str(pedido)
        if "api.telegram.org" in endereco:
            tentativas.append(endereco.rsplit("/", 1)[-1])
            raise ConnectionRefusedError("os testes não falam com o Telegram de verdade")
        return original(pedido, *args, **kwargs)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    yield
    assert not tentativas, f"o teste tentou o Telegram de verdade ({', '.join(tentativas)}): ponha o aviso no lugar"


@pytest.fixture(autouse=True)
def sem_consulta_de_produto_de_verdade(monkeypatch):
    """
    Os testes rodam sem rede: a consulta de um anúncio à API de afiliado (a nota e os vendidos do post do canal,
    P326 2, e o produto à venda da faxina do Viral) não sai, como a API sem resposta. O teste que quer a resposta põe
    a sua no lugar.
    """
    import api_shopee

    async def sem_rede(loja, item, campos):
        return False, None

    async def sem_resposta(_consulta):
        return None
    monkeypatch.setattr(api_shopee, "_consultar_um_produto", sem_rede)
    monkeypatch.setattr(api_shopee, "_consultar", sem_resposta)       # o relatório de vendas do Claude


@pytest.fixture
def bm(monkeypatch):
    """bot_mestre com banco novo, agendador novo e sem esperas (asyncio.sleep instantâneo)."""
    import bot_mestre
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    bot_mestre.inicializar_banco_sqlite()
    monkeypatch.setattr(bot_mestre, "scheduler", AsyncIOScheduler(timezone=bot_mestre.FUSO_STR))
    bot_mestre._login_conta.clear()
    return bot_mestre


@pytest.fixture
def pc():
    import pool_contas
    pool_contas.inicializar_tabelas()
    return pool_contas


@pytest.fixture
def esp(monkeypatch):
    """espelhador_videos_autorais com as contas zeradas."""
    import espelhador_videos_autorais as modulo
    for nome, valor in (("client", None), ("conta_captura", None), ("modo_sessao_fixa", False),
                        ("clientes_repost", {}), ("ordem_rodizio", []), ("_espera_repost", {}),
                        ("_ultimo_repostador", None)):
        monkeypatch.setattr(modulo, nome, valor)
    return modulo


class Mensagem:
    """Mensagem do Telegram falsa: guarda o que o bot respondeu e se foi apagada."""

    def __init__(self, texto="", user_id=None, saidas=None):
        import bot_mestre
        self.text = texto
        self.html_text = texto
        self.from_user = SimpleNamespace(id=user_id or bot_mestre.ADMIN_ID, username=None, first_name="Admin")
        self.chat = SimpleNamespace(id=1)
        self.message_id = 1
        self.apagada = False
        self.saidas = saidas if saidas is not None else []

    async def answer(self, texto, **kwargs):
        self.saidas.append(texto)
        return Mensagem(texto, saidas=self.saidas)

    async def edit_text(self, texto, **kwargs):
        self.saidas.append(texto)
        return self

    async def delete(self):
        self.apagada = True


class Estado:
    """FSMContext falso."""

    def __init__(self, dados=None, estado=None):
        self.estado, self.dados = estado, dict(dados or {})

    async def get_state(self):
        return getattr(self.estado, "state", self.estado)

    async def set_state(self, estado):
        self.estado = estado

    async def clear(self):
        self.estado, self.dados = None, {}

    async def get_data(self):
        return dict(self.dados)

    async def update_data(self, **kwargs):
        self.dados.update(kwargs)


@pytest.fixture
def Msg():
    return Mensagem


@pytest.fixture
def Est():
    return Estado


def na_tela_menor(imagem):
    """
    A imagem da edição (os bytes, o caminho ou a do PIL) no PIL, na tela de 720x1280 em que os lugares são pensados: o
    arquivo sai em 1080x1920 (videos.ESCALA).
    """
    import io

    from PIL import Image

    import videos
    aberta = imagem if isinstance(imagem, Image.Image) else Image.open(io.BytesIO(imagem) if isinstance(imagem, bytes) else imagem)
    return aberta.resize(tuple(round(lado / videos.ESCALA) for lado in aberta.size), Image.BOX)


def rodar(coro):
    """asyncio.run com nome curto."""
    return asyncio.run(coro)


def inserir(sql, *params):
    conexao = sqlite3.connect("banco_dados.db")
    conexao.execute(sql, params)
    conexao.commit()
    conexao.close()


def consultar(sql, *params):
    conexao = sqlite3.connect("banco_dados.db")
    linha = conexao.execute(sql, params).fetchone()
    conexao.close()
    return linha


@pytest.fixture
def curso_em_andamento(monkeypatch):
    """O curso ainda em andamento: os testes do que o robô faz nele não mudam no dia em que ele termina (CURSO_EM_ANDAMENTO)."""
    import cursos_robo
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", True)


def sem_deploy_no_meio(monkeypatch):
    """
    A vez do curso com o código do disco igual ao da memória. O relógio de mentira (--relogio) pode ficar antes da hora em
    que os arquivos foram gravados, e o módulo que ela carregasse primeiro pareceria trocado pelo deploy
    (cursos_robo.OlhoNoCodigo): o começo da vez vale depois de todos eles.
    """
    import cursos_robo
    pasta = os.path.dirname(os.path.abspath(cursos_robo.__file__))
    ultimo = max(os.path.getmtime(os.path.join(pasta, nome)) for nome in os.listdir(pasta) if nome.endswith(".py"))
    olho = cursos_robo.OlhoNoCodigo
    monkeypatch.setattr(cursos_robo, "OlhoNoCodigo", lambda: olho(comeco=ultimo + 1))

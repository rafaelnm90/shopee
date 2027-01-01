"""O olho do Claude nos canais e grupos do Rafael (pedido dele de 21/12/2026)."""
import asyncio
import io
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest
from cryptography.fernet import Fernet

import api_gemini
import db
import olhar_canais as oc
import registro_admins
from conftest import rodar

RAFAEL = 77
BOT = 123456


@pytest.fixture(autouse=True)
def pasta(tmp_path, monkeypatch):
    monkeypatch.setattr(oc, "PASTA", str(tmp_path / "olhar"))
    monkeypatch.setenv("TELEGRAM_TOKEN", f"{BOT}:falso")
    monkeypatch.setattr(oc.time, "sleep", lambda _s: None)
    registro_admins.inicializar_tabelas()             # a tabela das configurações também
    return tmp_path


def _foto():
    from PIL import Image
    memoria = io.BytesIO()
    Image.new("RGB", (90, 160), (200, 30, 30)).save(memoria, "JPEG")
    return memoria.getvalue()


def _msg(ident, texto="", minutos=5, quem=None, video=False, **mais):
    return N(id=ident, message=texto, date=datetime.now(timezone.utc) - timedelta(minutes=minutos), sender=quem,
             video=video or None, photo=None, sticker=None, voice=None, audio=None, document=None, action=None,
             file=N(duration=12, width=720, height=1280, size=3 * 1048576) if video else None,
             views=mais.get("views"), reactions=mais.get("reactions"), reply_markup=mais.get("reply_markup"),
             reply_to=mais.get("reply_to"))


class Conta:
    """A conta principal do Telegram, com as conversas numa tabela."""

    def __init__(self, conversas, quebradas=(), fixadas=None):
        self.conversas, self.quebradas, self.baixados, self.fixadas = conversas, set(quebradas), [], fixadas or {}

    async def get_me(self):
        return N(id=RAFAEL)

    async def get_entity(self, chat_id):
        if chat_id in self.quebradas:
            raise ValueError("sem acesso")
        return N(id=chat_id, participants_count=223)

    async def iter_messages(self, entidade, limit=None, filter=None):
        for m in (self.fixadas if filter else self.conversas).get(entidade.id, [])[:limit]:
            yield m

    async def iter_dialogs(self):
        for chat_id in self.conversas:
            yield N(id=chat_id, name=f"Grupo {chat_id}", is_group=chat_id != 9, pinned=False,
                    date=datetime.now(timezone.utc), entity=N(id=chat_id))

    async def download_media(self, mensagem, file=None, thumb=None):
        if thumb is not None:
            return _foto()
        self.baixados.append(mensagem.id)
        with open(file, "wb") as arquivo:
            arquivo.write(b"video")
        return file


def _cadastrar(*grupos):
    with db.conexao() as conexao:
        for chat_id, nome in grupos:
            conexao.execute("INSERT INTO admins_grupos (chat_id, chat_nome, user_id) VALUES (?, ?, 1)", (chat_id, nome))


def _quadros_falsos(_caminho, destino, quantos, _largura):
    for i in range(1, quantos + 1):
        with open(os.path.join(destino, f"quadro_{i}.jpg"), "wb") as arquivo:
            arquivo.write(_foto())
    return quantos


def _canais_md():
    with open(os.path.join(oc.PASTA, "canais.md"), encoding="utf-8") as arquivo:
        return arquivo.read()


def test_o_pacote_traz_as_mensagens_e_as_imagens_de_cada_canal(monkeypatch):
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    _cadastrar(("-100500", "Acervo Viral"), ("-100600", "Grupo Público"))
    botao = N(rows=[N(buttons=[N(text="Entrar"), N(text="Ver")])])
    conta = Conta({
        -100500: [_msg(12, "🔥 Vestido longo https://s.shopee.com.br/x", video=True, views=41, reply_markup=botao),
                  _msg(11, "velha", minutos=60 * 9)],
        -100600: [_msg(31, "alguém tem vídeo de panela?", quem=N(first_name="Ana", last_name=None, id=5, bot=False))],
        BOT: [_msg(90, "Não mandei: vídeo preparado", quem=N(bot=True, id=BOT))]})
    numero = oc.pedir(horas=3)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = _canais_md()
    assert "Acervo Viral (223 membros): 1 mensagem(ns)" in texto
    assert "vídeo de 12 s, 720x1280, 3.0 MB" in texto and "41 vistas" in texto and "botões: Entrar | Ver" in texto
    assert "velha" not in texto                       # só as últimas horas
    assert "membro Ana" in texto and "Não mandei" in texto
    assert {"01_capas_1.jpg", "01_video_12.jpg"} <= set(os.listdir(oc.PASTA))
    assert not [nome for nome in os.listdir(oc.PASTA) if nome.startswith("_")]      # o vídeo baixado não fica
    pedido = oc.esperar(numero)
    assert pedido["estado"] == oc.PRONTO and pedido["contas"]["mensagens"] == 3


def test_o_pacote_mostra_as_fixadas_que_o_bot_muda_no_lugar():
    # O painel do Buscador ganhou o convite do 1.1 em 25/12, e o olhar não o mostrava: ele é mudado no lugar, sem mensagem nova.
    _cadastrar(("-100500", "Central"),)
    mudada = datetime.now(timezone.utc)
    painel = _msg(40, "🔎 Buscador\nO 1.1 está chegando" + "." * 900, minutos=60 * 24 * 9)
    painel.edit_date = mudada
    conta = Conta({-100500: [_msg(90, "oferta de agora")], BOT: []},
                  fixadas={-100500: [_msg(90, "oferta de agora"), painel], BOT: [painel]})
    oc.pedir()
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = _canais_md()
    assert f"(mudada {oc._hora(mudada)})" in texto and "O 1.1 está chegando" in texto
    assert texto.count("Fixada: #") == 1 and texto.count("oferta de agora") == 1       # a que já está nas mensagens não repete
    assert "." * (oc.LETRAS_DA_FIXADA + 1) not in texto


def test_a_conversa_sem_as_fixadas_traz_as_mensagens():
    class SemFixadas(Conta):
        async def iter_messages(self, entidade, limit=None, filter=None):
            if filter:
                raise ValueError("sem permissão")
            async for m in Conta.iter_messages(self, entidade, limit):
                yield m
    _cadastrar(("-100500", "Central"),)
    oc.pedir()
    assert rodar(oc.atender(SemFixadas({-100500: [_msg(90, "oferta de agora")], BOT: []}))) == oc.PRONTO
    assert "oferta de agora" in _canais_md() and "Fixada" not in _canais_md()


def test_o_pacote_mostra_a_foto_de_cada_canal(monkeypatch):
    # A foto do canal ficou com o nome antigo e a marca da Shopee depois da troca dos nomes (23/12), sem ninguém ver.
    _cadastrar(("-100500", "Acervo Viral"), ("-100600", "Grupo Público"), ("-100700", "Sem foto"))
    conta, pedidas = Conta({-100500: [], -100600: [], -100700: [], BOT: []}), []

    async def foto(entidade, file=None):
        pedidas.append(entidade.id)
        return None if entidade.id == -100700 else _foto()
    conta.download_profile_photo = foto
    oc.pedir()
    assert rodar(oc.atender(conta)) == oc.PRONTO
    assert "fotos_dos_canais.jpg" in os.listdir(oc.PASTA) and sorted(pedidas) == [-100700, -100600, -100500]


def test_o_claude_abre_o_pacote_sem_a_chave_da_ia(tmp_path):
    # No ambiente do Claude não há .env: um módulo que pede a chave ao ser importado impediria a leitura dos canais.
    raiz = os.path.dirname(os.path.abspath(oc.__file__))
    sem_chave = {nome: valor for nome, valor in os.environ.items() if nome not in ("GEMINI_API_KEY", "BOT_TOKEN")}
    feito = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {raiz!r}); import olhar_canais"],
                           cwd=tmp_path, env=sem_chave, capture_output=True, text=True, timeout=120)
    assert feito.returncode == 0, feito.stderr[-500:]


def test_o_pacote_mostra_os_videos_novos_que_esperam_o_rafael_ao_lado_do_anuncio(monkeypatch):
    import postador_shopee_video as ps

    def video(ident, horas, **mais):
        quando = (oc._agora() - timedelta(hours=horas)).strftime(oc.videos_dos_campeoes.FORMATO)
        return {"id": ident, "caminho_video": f"{ident}.mp4", "data_captura": quando, **mais}

    def quadros(caminho, *resto):
        if caminho == "campeao_3.mp4":
            raise OSError("não abre")
        return _quadros_falsos(caminho, *resto)
    fotos, colunas, juntar = [], [], oc._juntar
    monkeypatch.setattr(oc.videos, "quadros", quadros)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: fotos.append(endereco) or _foto())
    monkeypatch.setattr(oc, "_juntar", lambda imagens, destino, largura, quantas: colunas.append(juntar(
        imagens, destino, largura, quantas)) or colunas[-1])
    monkeypatch.setattr(oc.videos_dos_campeoes, "por_usar", lambda: [
        video("campeao_1", 1, imagem="https://foto/1"), video("campeao_2", 9), video("campeao_3", 1)])
    monkeypatch.setattr(oc.pack_de_videos, "guardados", lambda: [video("pack_1", 2), video("pack_2", 30)])
    oc.pedir(horas=3)
    assert rodar(oc.atender(Conta({BOT: []}))) == oc.PRONTO
    assert sorted(os.listdir(oc.PASTA)) == ["campeao_1.jpg", "canais.md", "pack_1.jpg"]     # o de antes e o que não abre ficam de fora
    assert colunas == [oc.QUADROS_POR_VIDEO + 1, oc.QUADROS_POR_VIDEO] and fotos == ["https://foto/1"]
    assert "Vídeos novos guardados para ele postar: campeao_1.jpg, pack_1.jpg" in _canais_md()


def test_o_dado_de_acesso_da_conversa_com_o_bot_nunca_entra_no_pacote(monkeypatch):
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    conta = Conta({BOT: [_msg(5, "🔐 Curso\nLogin: fulano\nSenha: segredo123", video=True), _msg(4, "Tudo certo")]})
    oc.pedir()
    rodar(oc.atender(conta))
    texto = _canais_md()
    assert "segredo123" not in texto and "fulano" not in texto
    assert oc.FORA_DO_PACOTE in texto and "Tudo certo" in texto
    assert conta.baixados == [] and os.listdir(oc.PASTA) == ["canais.md"]           # nem a imagem dela


def test_a_chave_colada_sozinha_na_conversa_com_o_bot_nunca_entra_no_pacote(monkeypatch):
    # A mensagem com a chave que o bot não conseguiu apagar: sem a palavra "senha" ao lado, ela passava pelo filtro e ia ao pacote.
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    chaves = ["AB12" * 8, "é essa aqui " + "cd34" * 8, "AQ." + "Ab_9-" * 9, "12345678901\n" + "EF56" * 8]
    link = "https://shopee.com.br/produto-i.1.2?sp_atk=" + "ab12" * 8
    conta = Conta({BOT: [_msg(9 - i, texto) for i, texto in enumerate([*chaves, link, "O código do vídeo é 20270101-120128"])]})
    oc.pedir()
    rodar(oc.atender(conta))
    texto = _canais_md()
    assert texto.count(oc.FORA_DO_PACOTE) == len(chaves) and not any(pedaco in texto for pedaco in ("AB12", "cd34", "Ab_9", "EF56"))
    assert "produto-i.1.2" in texto and "20270101-120128" in texto


def test_os_passos_do_assistente_entram_no_pacote_e_o_email_de_um_login_nao(monkeypatch):
    # O "(a 1ª chave)" dos passos de cada vídeo escondia a mensagem inteira, como se fosse uma chave de acesso.
    import re
    import assistente_shopee_video
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    passos = "1️⃣ Salve o vídeo.\n" + re.sub(r"<[^>]+>", "", assistente_shopee_video.LEMBRETE_DA_REUTILIZACAO)
    conta = Conta({BOT: [_msg(5, passos), _msg(4, "fulano@exemplo.com"), _msg(3, "a chave da IA é 123")]})
    oc.pedir()
    rodar(oc.atender(conta))
    texto = _canais_md()
    assert "Permitir a reutilização (a 1ª chave)" in texto
    assert "fulano@exemplo.com" not in texto and "123" not in texto and texto.count(oc.FORA_DO_PACOTE) == 2


def test_a_conversa_que_nao_abre_nao_derruba_as_outras():
    _cadastrar(("-100500", "Acervo Viral"), ("-100600", "Grupo Público"))
    conta = Conta({-100600: [_msg(1, "oi")], BOT: []}, quebradas=[-100500])
    numero = oc.pedir()
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = _canais_md()
    assert "Acervo Viral: não abriu (ValueError)" in texto and "oi" in texto
    assert oc.esperar(numero)["contas"]["sem_abrir"] == 1


def test_a_leitura_que_falha_avisa_quem_pediu_e_fica_no_registro():
    class Quebrada(Conta):
        async def get_me(self):
            raise ConnectionError("caiu")
    numero = oc.pedir()
    assert rodar(oc.atender(Quebrada({}))) == oc.FALHOU
    assert oc.esperar(numero)["motivo"] == "ConnectionError"
    assert not os.path.exists(oc.PASTA) and not os.path.exists(oc.PASTA + ".parcial")
    with db.conexao() as conexao:
        linhas = conexao.execute("SELECT resultado, ok FROM registro_processos WHERE processo = ?",
                                 (oc.PROCESSO,)).fetchall()
    assert [tuple(linha) for linha in linhas] == [("falhou", 0)]


def test_sem_pedido_e_com_o_pedido_velho_a_conta_nao_le_nada():
    conta = Conta({})
    assert rodar(oc.atender(conta)) is None
    oc.pedir()
    db.atualizar_config(oc.CHAVE, lambda p: p.update(em=(datetime.now() - timedelta(hours=1)).isoformat()), {})
    assert rodar(oc.atender(conta)) is None


def test_quem_pede_desiste_quando_a_conta_nao_atende(capsys):
    assert oc.esperar(oc.pedir(), limite=0.01) is None


def test_o_que_salta_aos_olhos():
    aviso = "Bom dia! Os vídeos de hoje já estão prontos para você postar e vender muito na Shopee."

    def resumo(ident, de, texto):
        return {"id": ident, "de": de, "texto": texto}
    achadas = dict(oc.suspeitas([
        resumo(1, "canal", aviso), resumo(2, "canal", aviso), resumo(3, "bot", "Produto: None"),
        resumo(4, "bot", "Oi, {nome}!"), resumo(5, "canal", "<b>Oferta</b>"),
        resumo(6, "membro Zé", "entra aí https://t.me/outrogrupo"), resumo(7, "membro Bia", "https://site.com/x"),
        resumo(8, "membro Lu", "https://s.shopee.com.br/abc"), resumo(9, "Rafael", "https://t.me/meugrupo"),
        resumo(10, "bot", "Vestido midi com 30% de desconto")]))
    assert achadas == {3: "um valor vazio do código aparece no texto",        # o aviso de todo dia se repete de propósito
                       4: "um espaço que o robô devia preencher ficou em branco",
                       5: "a formatação aparece crua (HTML)", 6: "um membro divulga outro grupo ou contato",
                       7: "um membro mandou link de fora da Shopee"}


def test_o_produto_repetido_o_nome_com_sobra_e_o_video_sem_as_medidas():
    link = "\n\n🔗 Link do Produto:\nhttps://s.shopee.com.br/"

    def resumo(ident, texto, topico="", midia="vídeo de 9 s, 720x1280, 3.0 MB"):
        return {"id": ident, "de": "canal", "texto": texto, "topico": topico, "midia": midia}
    achadas = dict(oc.suspeitas([
        resumo(1, "Ventilador de Mesa 🌀" + link + "a"),
        resumo(2, "🌀 Ventilador de mesa" + link + "b"),                                   # o mesmo, com outro link
        resumo(3, "🔥 Leve hoje\n📦 Manta de Sofá\nhttps://s.shopee.com.br/c", "Casa"),
        resumo(4, "🔥 Leve hoje\n📦 Manta de Sofá\nhttps://s.shopee.com.br/c", "Ofertas"),  # de propósito em 2 tópicos
        resumo(5, "📦 Item: Capa Azul | Capa para Colchão\nhttps://s.shopee.com.br/d"),
        resumo(6, "📦 Relógio De 6 Peças , Rosa\nhttps://s.shopee.com.br/e"),
        resumo(7, "📦 Kit com 6 (Sem Ca\nhttps://s.shopee.com.br/f"),
        resumo(8, "Kit de Manicure 💅" + link + "g", midia="vídeo de 0 s, 320x320, 17.3 MB"),
        resumo(9, "Os cupons de hoje\nhttps://s.shopee.com.br/h"), resumo(10, "Os cupons de hoje\nhttps://s.shopee.com.br/h"),
        resumo(11, "Tênis (preto)" + link + "i", midia="vídeo de 10 s, 720x1280, 1.0 MB")]))
    assert achadas == {2: "o mesmo produto da mensagem 1", 5: "o nome do produto com sobra ou cortado",
                       6: "o nome do produto com sobra ou cortado", 7: "o nome do produto com sobra ou cortado",
                       8: "o vídeo sem as medidas: quadrado, com 0 segundo e sem capa"}


def test_o_video_que_nao_da_os_quadros_aparece_na_contagem(monkeypatch):
    # Sem o ffmpeg no PATH do serviço, os quadros não saíam e nada dizia (22/12).
    monkeypatch.setattr(oc.videos, "quadros", lambda *_a: 0)
    _cadastrar(("-100500", "Acervo Viral"))
    conta = Conta({-100500: [_msg(n, "Vestido", video=True) for n in range(12, 6, -1)], BOT: []})
    numero = oc.pedir()
    rodar(oc.atender(conta))
    contas = oc.esperar(numero)["contas"]
    assert contas["sem_quadros"] == oc.QUADROS_POR_CONVERSA == len(conta.baixados)        # sem insistir em todos
    assert "3 vídeo(s) sem os quadros" in oc.contagens(contas)


def _folhas_falsas(caminho, prefixo, **_mais):
    with open(f"{prefixo}_1.jpg", "wb") as folha:
        folha.write(_foto())
    return [f"{prefixo}_1.jpg"]


def test_os_videos_feitos_pelo_robo_vem_inteiros_para_a_analise(monkeypatch, tmp_path):
    # Pedido do Rafael (25/12/2026, 4h52): analisar cada vídeo gerado ou editado, do começo ao fim. Com os 5 quadros de cada um,
    # o texto que aparece antes da imagem passava.
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    monkeypatch.setattr(oc.videos, "folhas_do_video_inteiro", _folhas_falsas)
    monkeypatch.setattr(oc.videos, "duracao", lambda _v: 22.3)
    monkeypatch.setattr(oc.videos, "cortes", lambda _v, limiar=0.3: [4.0, 9.5])
    monkeypatch.setattr(oc.videos, "volume_do_som", lambda caminho: None if "rascunho" in caminho else -16.04)
    _cadastrar(("-100500", "Acervo Viral"), ("-100700", "Os amigos"))
    db.salvar_config("grupo_dos_amigos", {"grupo": -100700})
    rascunho = tmp_path / "rascunho_3.mp4"
    rascunho.write_bytes(b"video")
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE shopee_video_rascunhos (id INTEGER, criado_em TEXT, arquivo TEXT)")
        conexao.executemany("INSERT INTO shopee_video_rascunhos VALUES (?, ?, ?)", [
            (3, f"{oc._agora():%Y-%m-%d %H:%M:%S}", str(rascunho)), (2, f"{oc._agora():%Y-%m-%d %H:%M:%S}", "/apagado.mp4"),
            (1, "2026-01-01 10:00:00", str(rascunho))])
    # Os vídeos prontos do grupo dos amigos vêm com a marca, para o Claude tirar o ruim antes de alguém receber.
    pronto = tmp_path / "editado.mp4"
    pronto.write_bytes(b"video")
    oc.gaveta_dos_amigos.guardar({"video_id": "viral:clone_1", "item": "11", "passos": "🎬 {quem_pediu}, o do guarda-chuva"}, str(pronto))
    marca = oc.gaveta_dos_amigos.marca(oc.gaveta_dos_amigos.ler()["prontos"][0])
    muitos = [_msg(n, "Mochila", video=True) for n in range(60, 60 - oc.INTEIROS_POR_OLHADA - 2, -1)]
    conta = Conta({-100500: [_msg(12, "Vestido", video=True)], -100700: [_msg(20, "Tênis", video=True)], BOT: muitos})
    numero = oc.pedir()
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto, guardados = _canais_md(), set(os.listdir(oc.PASTA))
    assert "Vídeo inteiro: 02_inteiro_20_1.jpg (22.3 s, 2 troca(s) de cena, som a -16.0 LUFS)" in texto
    assert "Rascunho do robô, inteiro: rascunho_3_1.jpg (22.3 s, 2 troca(s) de cena, sem som)" in texto
    assert texto.count("Vídeo inteiro: 03_inteiro_") == oc.INTEIROS_POR_OLHADA and texto.count("Rascunho do robô") == 1
    assert f"Pronto para o grupo dos amigos, inteiro: {marca}: gaveta_{marca}_1.jpg (22.3 s" in texto and len(marca) == 8
    # Nos canais, seguem os 5 quadros dos mais novos; o vídeo baixado nunca fica.
    assert "01_video_12.jpg" in guardados and "02_video_20.jpg" not in guardados
    assert not [nome for nome in guardados if nome.startswith("_") or nome.endswith(".mp4")]
    contas = oc.esperar(numero)["contas"]
    assert contas["sem_quadros"] == 0 and contas["imagens"] >= oc.INTEIROS_POR_OLHADA + 4


def test_o_video_que_nao_abre_inteiro_aparece_na_contagem(monkeypatch):
    monkeypatch.setattr(oc.videos, "folhas_do_video_inteiro", lambda *_a, **_k: [])
    conta = Conta({BOT: [_msg(5, "Mochila", video=True), _msg(4, "sem vídeo")]})
    numero = oc.pedir()
    rodar(oc.atender(conta))
    assert oc.esperar(numero)["contas"]["sem_quadros"] == 1 and "Vídeo inteiro" not in _canais_md()


def test_o_ffmpeg_do_sistema_entra_no_path_do_servico(monkeypatch):
    monkeypatch.setenv("PATH", "/home/ubuntu/shopee/venv/bin")
    oc.alcancar_o_ffmpeg()
    oc.alcancar_o_ffmpeg()
    assert os.environ["PATH"].split(os.pathsep) == ["/home/ubuntu/shopee/venv/bin", "/usr/local/bin", "/usr/bin", "/bin"]


def test_quantos_membros_o_canal_tem(monkeypatch):
    class Aberta:
        async def __call__(self, pedido):
            return N(full_chat=N(participants_count=345))
    from telethon.tl import functions
    monkeypatch.setattr(functions.channels, "GetFullChannelRequest", lambda entidade: entidade)
    assert rodar(oc._membros(Aberta(), N())) == 345
    assert rodar(oc._membros(Conta({}), N(participants_count=12))) == 12      # sem dar para ler, o que a conversa diz
    assert rodar(oc._membros(Conta({}), N())) is None                         # a conversa com o bot


def test_as_vistas_por_tipo_hora_e_dia_so_dos_posts_com_um_dia_no_ar(monkeypatch, tmp_path):
    # O post novo ainda junta visualizações, e a mensagem de grupo não tem a conta delas.
    from fuso import fuso_horario
    _cadastrar(("-1001", "Viral"), ("-1002", "O grupo"), ("-1003", "Fora do ar"))
    ontem = datetime.now(fuso_horario).replace(hour=18, minute=30) - timedelta(days=2)

    def post(ident, texto, dias, hora, vistas, video=False):
        m = _msg(ident, texto, video=video, views=vistas)
        m.date = (ontem - timedelta(days=dias)).replace(hour=hora).astimezone(timezone.utc)
        return m
    novo = _msg(9, "📦 Copo", video=True, views=1)
    conta = Conta({-1001: [novo, post(8, "📦 Copo", 0, 18, 12, True), post(7, "📦 Tapete", 0, 18, 7, True),
                           post(6, f"{oc.rotinas.TEXTO_DA_ISCA}\nhttps://s.shopee.com.br/x", 1, 9, 20),
                           post(5, "Bom dia! 🌞", 1, 8, 9), post(4, "Entra no canal: https://t.me/canal", 1, 12, 4)],
                   -1002: [post(3, "oi", 0, 18, None)]}, quebradas={-1003})

    async def membros(_client, _entidade):
        return 200
    monkeypatch.setattr(oc, "_membros", membros)
    oc.pedir(oc.VISTAS)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "vistas.md"), encoding="utf-8").read()
    assert "## Viral (200 membros)" in texto and "O grupo" not in texto and "## Fora do ar: não abriu" in texto
    for linha in ("| vídeo | 2 | 9,5 | 4,8% |", "| isca de cupons | 1 | 20 | 10,0% |", "| bom dia e boa noite | 1 | 9 | 4,5% |",
                  "| convite | 1 | 4 | 2,0% |", "| 17h às 20h | 2 | 9,5 | 4,8% |", "| 8h às 11h | 2 | 14,5 | 7,2% |",
                  f"| {ontem:%d/%m} | 2 | 9,5 | 4,8% |"):
        assert linha in texto, linha
    assert db.ler_config(oc.CHAVE, {})["contas"] == {"conversas": 1, "posts": 5, "sem_abrir": 1}
    assert oc.contagens({"conversas": 1, "posts": 5}) == "1 conversa(s), 5 post(s) com visualizações"


def _radar(monkeypatch, resposta):
    pedidos = []

    async def ia(prompt):
        pedidos.append(prompt)
        return resposta
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    _cadastrar(("100", "Meu grupo"))
    conta = Conta({100: [_msg(1, "alguém sabe da regra do meu grupo, que o olhar já mostra?")],
                   200: [_msg(6, "bom dia, meninas, lindo dia para todas nós"),
                         _msg(5, "https://s.shopee.com.br/so-link"),
                         _msg(4, "Alguém mais levou punição por produto irrelevante hoje?"),
                         _msg(3, "Alguém mais levou punição por produto irrelevante hoje?"),
                         _msg(2, "Promoção: entre no meu grupo de cupons agora mesmo")],
                   9: [_msg(7, "um canal com regra, que não é conversa de grupo nenhum")]})
    oc.pedir(oc.RADAR, 24)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    with open(os.path.join(oc.PASTA, "radar.md"), encoding="utf-8") as arquivo:
        return arquivo.read(), pedidos


def test_o_radar_traz_dos_grupos_dos_outros_so_o_que_a_ia_separou(monkeypatch):
    texto, pedidos = _radar(monkeypatch, 'Pronto: [{"id": 1, "tipo": 2, "resumo": "punição por irrelevante"}, '
                                         '{"id": 99, "tipo": 1}, {"id": "x"}]')
    assert len(pedidos) == 1 and pedidos[0].count("produto irrelevante") == 1      # sem repetir
    assert "so-link" not in pedidos[0] and "meu grupo, que" not in pedidos[0] and "um canal" not in pedidos[0]
    assert "bom dia" not in pedidos[0]                                             # o filtro de palavras
    assert "## Punições e perda de alcance" in texto and "**punição por irrelevante**" in texto
    assert "Promoção" not in texto and "1 separada(s)" in texto


def test_o_radar_sem_a_resposta_da_ia_traz_o_lote_como_veio(monkeypatch):
    texto, _pedidos = _radar(monkeypatch, None)
    assert "## Sem a IA" in texto and "produto irrelevante" in texto and "Promoção" in texto
    assert db.ler_config(oc.CHAVE)["contas"]["sem_ia"] == 1


def test_o_radar_nao_passa_do_teto_de_lotes():
    itens = [{"texto": "x" * 400}] * 1000
    lotes = oc._lotes(itens)
    assert len(lotes) == oc.LOTES_DO_RADAR and all(sum(len(i["texto"]) for i in lote) <= oc.LETRAS_DO_LOTE
                                                   for lote in lotes)
    assert oc._lotes([]) == []


def test_o_pacote_cifrado_abre_no_ambiente_do_claude(monkeypatch, tmp_path):
    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda caminho=None: chave)
    os.makedirs(oc.PASTA)
    with open(os.path.join(oc.PASTA, "canais.md"), "w", encoding="utf-8") as arquivo:
        arquivo.write("# teste")
    texto = oc.cifrado()
    assert "teste" not in texto
    assert oc.abrir(texto, chave.decode(), str(tmp_path / "aberto")) == ["canais.md"]
    assert oc.apagar() and not oc.apagar()
    with zipfile.ZipFile(io.BytesIO(Fernet(chave).decrypt(oc.cifrado().encode()))) as pacote:
        assert pacote.namelist() == []


def test_o_log_publico_so_tem_contagens(capsys, monkeypatch):
    monkeypatch.setattr(oc, "pedir", lambda tipo, horas: f"{tipo}-{horas}")
    monkeypatch.setattr(oc, "esperar", lambda numero, *_: {"estado": oc.PRONTO, "numero": numero,
                                                       "contas": {"conversas": 5, "mensagens": 40, "nome": "x"}})
    assert oc.main(["olhar"]) == 0 and oc.main(["radar", "12"]) == 0
    assert capsys.readouterr().out == "Pronto: 5 conversa(s), 40 mensagem(ns)\n" * 2


def test_as_fontes_dizem_quem_manda_video_com_link_e_se_os_robos_capturam(monkeypatch):
    _cadastrar(("-1005", "O dele"))
    oc.db.salvar_config("alvos_espiao", {"alvos": ["@capturado"]})
    velho = 60 * 24 * 9
    link = "https://s.shopee.com.br/abc"

    class Contas(Conta):
        async def iter_dialogs(self):
            for ident, nome, endereco in ((-1005, "O dele", None), (-1001, "Novo", None), (-1002, "Capturado", "Capturado"),
                                          (-1003, "Só conversa", None), (-1004, "Quebrado", None)):
                yield N(id=ident, name=nome, is_group=ident == -1003, is_channel=True, pinned=False,
                        date=datetime.now(timezone.utc), entity=N(id=ident, username=endereco, participants_count=970))

        async def iter_messages(self, entidade, limit=None):
            if entidade.id == -1004:
                raise ValueError("fechou")
            for m in self.conversas.get(entidade.id, [])[:limit]:
                yield m
    conta = Contas({-1001: [_msg(1, link, video=True), _msg(2, "sem link", video=True), _msg(3, link, minutos=velho, video=True)],
                    -1002: [_msg(4, link, video=True)], -1003: [_msg(5, link)]})

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(oc.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(oc.links_shopee, "extrair_link_shopee", lambda m: link if link in m.message else None)
    oc.pedir(oc.FONTES)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "fontes.md"), encoding="utf-8").read()
    assert "| Novo (-1001) | 970 | 1 | 2 | não |" in texto and "| Capturado (-1002, @capturado) | 970 | 1 | 1 | sim |" in texto
    assert "O dele" not in texto and "Só conversa" not in texto
    assert oc.db.ler_config(oc.CHAVE, {})["contas"] == {"conversas": 3, "fontes_novas": 1, "sem_abrir": 1}


def _canal(ident, titulo, membros, endereco=None, canal=True):
    from telethon.tl import types
    return types.Channel(id=ident, title=titulo, photo=types.ChatPhotoEmpty(), date=datetime.now(timezone.utc),
                         username=endereco, participants_count=membros, broadcast=canal, megagroup=not canal)


def test_as_fontes_de_fora_dizem_por_que_cada_fonte_do_espiao_nao_manda_e_acham_as_abertas(monkeypatch):
    from telethon.tl import types
    from telethon.tl.functions.contacts import SearchRequest
    _cadastrar(("-1005", "O dele"))
    oc.db.salvar_config("alvos_espiao", {"alvos": ["@Manda", "https://t.me/semlink", "-1003", "@fora", "-1009:12", "-1009:15"]})
    agora, link = datetime.now(timezone.utc), "https://s.shopee.com.br/abc"
    aberto, dele, fechado = _canal(20, "Vídeos Abertos", 900, "abertos"), _canal(5, "O dele", 9, "dele"), _canal(21, "Sem endereço", 5)
    entrou = []

    class Contas(Conta):
        async def iter_dialogs(self):
            for ident, nome, endereco, dias in ((-1001, "Manda", "manda", 0), (-1002, "Sem link", "SemLink", 1), (-1003, "Parado", None, 30)):
                yield N(id=ident, name=nome, is_group=False, is_channel=True, pinned=False, date=agora - timedelta(days=dias),
                        entity=N(id=ident, username=endereco))

        async def get_entity(self, alvo):
            if alvo == "@fora":
                return N(id=-1004)
            raise ValueError("fechado")

        async def iter_messages(self, entidade, limit=None):
            for m in self.conversas.get(entidade.id, [])[:limit]:
                yield m

        async def __call__(self, pedido):
            entrou.append(pedido)
            return types.contacts.Found(my_results=[], results=[], chats=[aberto, dele, fechado], users=[])
    conta = Contas({-1001: [_msg(1, link, video=True), _msg(2, link, video=True)], -1002: [_msg(3, "sem", video=True)],
                    -1004: [_msg(4, link, video=True)], 20: [_msg(5, link, video=True), _msg(6, "sem", video=True)]})

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(oc.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(oc.links_shopee, "extrair_link_shopee", lambda m: link if link in m.message else None)
    monkeypatch.setattr(oc, "conversas_do_rafael", lambda: [("-1005", "O dele")])
    oc.pedir(oc.FONTES_DE_FORA)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "fontes_fora.md"), encoding="utf-8").read()
    hoje = f"{agora:%d/%m/%Y}"
    assert f"| Manda (@manda) | {oc.MANDA} | 2 | 2 | {hoje} |" in texto
    assert f"| Sem link (@semlink) | {oc.SEM_LINK} | 0 | 1 | {hoje} |" in texto
    assert f"| Parado (-1003) | {oc.PARADO} | 0 | 0 | {agora - timedelta(days=30):%d/%m/%Y} |" in texto
    assert f"| (@fora) | {oc.FORA_DA_CONTA} | 1 | 1 | {hoje} |" in texto
    # Os tópicos do mesmo grupo contam uma vez, e o que não abre fica dito.
    assert texto.count("(-1009)") == 1 and f"| (-1009) | {oc.NAO_ABRE} | 0 | 0 | ? |" in texto
    # Dos abertos da busca, só o de fora que manda vídeo com link, uma vez, sem o do Rafael nem o sem endereço.
    assert texto.count("Vídeos Abertos (@abertos), 900 membros, canal") == 1 and f"| {oc.BUSCAS[0]} | 1 | 2 | {hoje} |" in texto
    assert "O dele" not in texto and "Sem endereço" not in texto
    # Só lê: a única coisa que pede ao Telegram, além das mensagens, é a busca.
    assert {type(p) for p in entrou} == {SearchRequest}
    assert oc.db.ler_config(oc.CHAVE, {})["contas"] == {"fontes_da_lista": 5, "mandam": 1, "de_fora": 2, "abertos": 1}


def test_as_fontes_de_fora_sem_tempo_dizem_o_que_ficou_sem_ler(monkeypatch):
    oc.db.salvar_config("alvos_espiao", {"alvos": ["@um", "@dois"]})
    monkeypatch.setattr(oc, "PRAZO_DAS_FONTES", -1)
    monkeypatch.setattr(oc, "PRAZO_DA_BUSCA_DAS_FONTES", -1)
    monkeypatch.setattr(oc, "BUSCAS", ())
    monkeypatch.setattr(oc, "conversas_do_rafael", lambda: [])

    class Vazia(Conta):
        async def iter_dialogs(self):
            for d in ():
                yield d
    oc.pedir(oc.FONTES_DE_FORA)
    assert rodar(oc.atender(Vazia({}))) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "fontes_fora.md"), encoding="utf-8").read()
    assert texto.count(oc.SEM_TEMPO) == 2


def test_a_busca_diz_em_que_lugar_os_canais_dele_aparecem_e_os_parecidos(monkeypatch):
    from telethon.tl import types
    from telethon.tl.functions.channels import GetChannelRecommendationsRequest, GetFullChannelRequest
    from telethon.tl.functions.contacts import SearchRequest
    _cadastrar(("-1000000000005", "Acervo"), ("-1000000000006", "Grupo"))
    oc.db.salvar_config("alvos_espiao", {"alvos": ["https://t.me/Prontos"]})
    outro, dele = _canal(9, "Vídeos Prontos", 544, "prontos"), _canal(5, "Acervo", 223, "acervo")
    pedidos = []

    class Buscadora:
        async def get_entity(self, chat_id):
            return dele if chat_id == -1000000000005 else _canal(6, "Grupo", 93, canal=False)

        async def __call__(self, pedido):
            pedidos.append(pedido)
            if isinstance(pedido, GetFullChannelRequest):
                return N(full_chat=N(about="Vídeos  de graça\ntodo dia", pinned_msg_id=77 if pedido.channel is dele else None))
            if isinstance(pedido, GetChannelRecommendationsRequest):
                return types.messages.ChatsSlice(count=31, chats=[outro])
            if pedido.q == oc.BUSCAS[0]:
                return types.contacts.Found(my_results=[], results=[types.PeerUser(3), types.PeerChannel(9), types.PeerChannel(5)],
                                            chats=[outro, dele], users=[])
            if pedido.q == oc.BUSCAS[1]:
                return types.contacts.Found(my_results=[types.PeerChannel(5)], results=[types.PeerChannel(9)], chats=[outro, dele], users=[])
            raise ValueError("não deu")

        async def get_messages(self, entidade, ids):
            assert (entidade, ids) == (dele, 77)
            return N(message="Comece por\naqui", date=datetime(2026, 12, 1, 12, 0))

    async def sem_esperar(_s):
        return None
    monkeypatch.setattr(oc.asyncio, "sleep", sem_esperar)
    oc.pedir(oc.BUSCA)
    assert rodar(oc.atender(Buscadora())) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "busca.md"), encoding="utf-8").read()
    assert f"| {oc.BUSCAS[0]} | Acervo em 3º | nenhum | 3 |" in texto
    assert f"| {oc.BUSCAS[1]} | nenhum | Acervo | 1 |" in texto            # a dona do canal o vê à parte
    assert "1. uma pessoa ou um bot\n2. Vídeos Prontos (@prontos), 544 membros, canal, fonte dos robôs\n3. Acervo (@acervo)" in texto
    assert ("## Acervo: Acervo (@acervo), 223 membros, canal\ndescrição: Vídeos de graça todo dia\nfixada: 01/12/2026, "
            "Comece por aqui\nregras: não apaga os posts\nparecidos: 31\n- Vídeos Prontos") in texto
    assert "## Grupo: Grupo, 93 membros, grupo\n" in texto
    assert "fixada: nenhuma\nregras: não apaga os posts, os membros podem pôr amigos\nparecidos: 0" in texto
    # O Telegram só dá os parecidos de canal, e nada aqui escreve em lugar nenhum.
    assert sum(isinstance(p, GetChannelRecommendationsRequest) for p in pedidos) == 1
    assert {type(p) for p in pedidos} == {SearchRequest, GetFullChannelRequest, GetChannelRecommendationsRequest}
    contas = oc.contagens({"buscas": 2, "aparece": 1, "sem_abrir": 13})
    assert contas == "2 busca(s), 1 em que um canal dele aparece, 13 sem abrir"


def test_as_regras_do_lugar():
    fechado = N(broadcast=False, default_banned_rights=N(invite_users=True))
    assert oc._regras_do_lugar(fechado, N(ttl_period=None)) == "não apaga os posts, os membros não podem pôr amigos"
    # O Acervo Viral, com o Autoexcluir de 7 dias que o Rafael ligou em 16/10.
    assert oc._regras_do_lugar(N(broadcast=True), N(ttl_period=7 * 86400)) == "apaga os posts com 7 dias"


def test_o_divulgacao_canal_atende_o_olhar():
    with open(os.path.join(os.path.dirname(oc.__file__), "divulgacao_canal.py"), encoding="utf-8") as arquivo:
        assert "olhar_canais.loop_da_conta(client)" in arquivo.read()


def test_o_laco_segue_depois_de_um_erro(monkeypatch):
    vezes = []

    async def atender(_client):
        vezes.append(1)
        raise RuntimeError("caiu")

    async def dormir(_s):
        if len(vezes) == 2:
            raise asyncio.CancelledError
    monkeypatch.setattr(oc, "atender", atender)
    monkeypatch.setattr(oc.asyncio, "sleep", dormir)
    with pytest.raises(asyncio.CancelledError):
        rodar(oc.loop_da_conta(None))
    assert len(vezes) == 2


def test_na_conversa_com_o_bot_os_passos_vao_inteiros_e_os_lembretes_so_com_o_comeco():
    # 23/12: o fim dos passos (o comentário para colar e o Rótulo de IA) ficava de fora do pacote.
    from types import SimpleNamespace as N
    passos, lembrete = "🎬 Postagem pronta " + "x" * 2500 + " fim dos passos", "🔔 Lembrete 4: " + "a mesma pergunta " * 80

    def resumo(texto, **opcoes):
        return oc.resumir(N(id=1, message=texto, date=None, reply_markup=None, reply_to=None, reactions=None), **opcoes)

    inteiro = resumo(passos, no_privado=True)
    assert inteiro["texto"].endswith("fim dos passos") and not inteiro["cortado"]
    curto = resumo(lembrete, no_privado=True)
    assert len(curto["texto"]) == oc.LETRAS_DO_LEMBRETE and curto["cortado"]
    no_canal = resumo(passos)
    assert len(no_canal["texto"]) == oc.LETRAS_DO_TEXTO and no_canal["cortado"]


def test_os_vendidos_trazem_os_videos_dos_produtos_que_venderam(monkeypatch):
    # 24/12/2026: em 30 dias, quase toda a comissão veio de três vídeos dele de março e abril. O Claude os vê para saber por quê.
    monkeypatch.setattr(oc.videos_dos_campeoes, "campeoes", lambda: [
        {"id": "1", "nome": "Chinelo Adulto Leve", "unidades": 304, "comissao": 1087.0},
        {"id": "2", "nome": "Placa Pix Acrílico", "unidades": 36, "comissao": 23.2}])
    oc.db.salvar_config(oc.videos_dos_campeoes.CHAVE, {"buscas": {"1": ["chinelo dedo"]}})
    monkeypatch.setattr(oc, "conversas_do_rafael", lambda: [("-100500", "Acervo"), ("-100600", "Grupo")])
    dia = 24 * 60
    antigo, visto, outro = (_msg(7, "Vídeo 12 | Chinelo de dedo", dia * 200, video=True, views=90),
                            _msg(40, "Chinelo de novo", dia * 90, video=True, views=300),
                            _msg(80, "Chinelo de agora", dia, video=True, views=20))
    procuras = []

    class Dele(Conta):
        async def iter_messages(self, entidade, limit=None, search=None, filter=None):
            procuras.append((entidade, search))
            if entidade == -100500 and search == "Placa":
                raise ValueError("sem acesso")
            for m in [outro, visto, antigo] if (entidade, search) == (-100500, "chinelo dedo") else []:
                yield m
    conta = Dele({})
    oc.pedir(oc.VENDIDOS)
    assert rodar(oc.atender(conta)) == oc.PRONTO
    texto = open(os.path.join(oc.PASTA, "vendidos.md"), encoding="utf-8").read()
    # O mais antigo e o mais visto vêm com o arquivo; todos os posts, com a data, as visualizações e o texto, do mais antigo ao novo.
    assert conta.baixados == [7, 40] and sorted(n for n in os.listdir(oc.PASTA) if n.endswith(".mp4")) == ["01_40.mp4", "01_7.mp4"]
    assert texto.index("Vídeo 12") < texto.index("Chinelo de novo") < texto.index("Chinelo de agora")
    assert "| 300 visualização(ões) | 12 s | 01_40.mp4 |" in texto and "304 unidade(s)" in texto
    assert "## 2. Placa Pix Acrílico" in texto and "não abriu (ValueError)" in texto
    # Sem a busca escrita pela IA, valem as primeiras palavras do nome.
    assert procuras == [(-100500, "chinelo dedo"), (-100600, "chinelo dedo"), (-100500, "Placa")]
    assert oc.contagens({"buscas": 2, "posts": 3, "videos": 2, "sem_abrir": 1}) == (
        "3 post(s) com visualizações, 2 busca(s), 2 vídeo(s) no pacote, 1 sem abrir")

"""O olho do Claude nos canais e grupos do Rafael (pedido dele de 21/12/2026)."""
import asyncio
import io
import os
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

    def __init__(self, conversas, quebradas=()):
        self.conversas, self.quebradas, self.baixados = conversas, set(quebradas), []

    async def get_me(self):
        return N(id=RAFAEL)

    async def get_entity(self, chat_id):
        if chat_id in self.quebradas:
            raise ValueError("sem acesso")
        return N(id=chat_id, participants_count=223)

    async def iter_messages(self, entidade, limit=None):
        for m in self.conversas.get(entidade.id, [])[:limit]:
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


def test_o_dado_de_acesso_da_conversa_com_o_bot_nunca_entra_no_pacote(monkeypatch):
    monkeypatch.setattr(oc.videos, "quadros", _quadros_falsos)
    conta = Conta({BOT: [_msg(5, "🔐 Curso\nLogin: fulano\nSenha: segredo123", video=True), _msg(4, "Tudo certo")]})
    oc.pedir()
    rodar(oc.atender(conta))
    texto = _canais_md()
    assert "segredo123" not in texto and "fulano" not in texto
    assert oc.FORA_DO_PACOTE in texto and "Tudo certo" in texto
    assert conta.baixados == [] and os.listdir(oc.PASTA) == ["canais.md"]           # nem a imagem dela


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
    longo = "Bom dia! Os vídeos de hoje já estão prontos para você postar e vender muito na Shopee."

    def resumo(ident, de, texto):
        return {"id": ident, "de": de, "texto": texto}
    achadas = dict(oc.suspeitas([
        resumo(1, "canal", longo), resumo(2, "canal", longo), resumo(3, "bot", "Produto: None"),
        resumo(4, "bot", "Oi, {nome}!"), resumo(5, "canal", "<b>Oferta</b>"),
        resumo(6, "membro Zé", "entra aí https://t.me/outrogrupo"), resumo(7, "membro Bia", "https://site.com/x"),
        resumo(8, "membro Lu", "https://s.shopee.com.br/abc"), resumo(9, "Rafael", "https://t.me/meugrupo"),
        resumo(10, "bot", "Vestido midi com 30% de desconto")]))
    assert achadas == {2: "o mesmo texto da mensagem 1", 3: "um valor vazio do código aparece no texto",
                       4: "um espaço que o robô devia preencher ficou em branco",
                       5: "a formatação aparece crua (HTML)", 6: "um membro divulga outro grupo ou contato",
                       7: "um membro mandou link de fora da Shopee"}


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
    monkeypatch.setattr(oc, "esperar", lambda numero: {"estado": oc.PRONTO, "numero": numero,
                                                       "contas": {"conversas": 5, "mensagens": 40, "nome": "x"}})
    assert oc.main(["olhar"]) == 0 and oc.main(["radar", "12"]) == 0
    assert capsys.readouterr().out == "Pronto: 5 conversa(s), 40 mensagem(ns)\n" * 2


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

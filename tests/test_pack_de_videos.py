"""Os vídeos do pack que o Rafael comprou: a leitura do grupo, a trava das regras, a escolha e o Viral (pack_de_videos, P458 2)."""
import os
import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as N

import pytest

import canais_abertos as ca
import db
import pack_de_videos as pack
from conftest import inserir, rodar

AGORA = datetime(2026, 12, 23, 14, 0, tzinfo=pack.fuso_horario)
GRUPO = -1001234567890


@pytest.fixture(autouse=True)
def _base(bm, monkeypatch):
    import registro_processos

    async def sem_esperar(_s):
        return None

    async def como_veio(caminho, *_a):
        return caminho
    monkeypatch.setattr(pack.asyncio, "sleep", sem_esperar)
    monkeypatch.setattr(pack, "verificar_e_otimizar_video", como_veio)
    monkeypatch.setattr(pack, "GRUPO", registro_processos.apelido(str(GRUPO)))
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: 25)


class _Post:
    """Uma mensagem do grupo: o vídeo com o link (ou sem), no tópico dela."""

    def __init__(self, ident, link=True, video=True, topico=None, horas=1, tamanho=1000, miolo=None, quebra=0):
        self.id, self.video, self.miolo, self.quebra = ident, object() if video else None, miolo or f"vídeo {ident}", quebra
        self.message = self.text = self.raw_text = f"Achado https://s.shopee.com.br/p{ident}" if link else "bom dia"
        self.entities = self.reply_markup = self.media = self.buttons = None
        self.file = N(size=tamanho)
        self.reply_to = N(reply_to_top_id=None, reply_to_msg_id=topico) if topico else None
        self.date = datetime.now(timezone.utc) - timedelta(hours=horas)

    async def download_media(self, file):
        if self.quebra:
            self.quebra -= 1
            if self.quebra % 2:
                return None
            raise ConnectionError("caiu")
        with open(file + ".mp4", "wb") as arquivo:
            arquivo.write(self.miolo.encode())
        return file + ".mp4"


class _Conta:
    """A conta que lê o grupo; anota tudo o que pediu ao Telegram, para provar que nada é escrito."""

    def __init__(self, posts=(), sobre="Vídeos prontos para o seu dia a dia", fixadas=(), achadas=(), dentro=True, protegido=False):
        self.posts, self.sobre, self.fixadas, self.achadas = list(posts), sobre, fixadas, achadas
        self.dentro, self.protegido, self.pedidos, self.leituras = dentro, protegido, [], []

    async def __call__(self, pedido):
        self.pedidos.append(type(pedido).__name__)
        return N(full_chat=N(about=self.sobre))

    async def iter_dialogs(self):
        yield N(id=-100999, name="Outro", entity=N(noforwards=False))
        if self.dentro:
            yield N(id=GRUPO, name="O grupo", entity=N(noforwards=self.protegido))

    async def iter_messages(self, _entidade, limit=None, min_id=0, filter=None, search=None):
        self.leituras.append("fixadas" if filter else search or "novas")
        if filter or search:
            for texto in (self.fixadas if filter else self.achadas)[:limit]:
                yield N(message=texto)
            return
        for post in sorted(self.posts, key=lambda p: -p.id)[:limit]:
            if post.id > min_id:
                yield post


def _registros():
    with db.conexao() as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'registro_processos'").fetchone():
            return []
        return con.execute("SELECT processo, resultado, detalhe, ok FROM registro_processos WHERE processo LIKE 'pack%' "
                           "ORDER BY rowid").fetchall()


def _guardado(ident, assunto=1, dia="2026-12-23", hora="10:00:00", link=None, marca=None):
    os.makedirs(pack.PASTA, exist_ok=True)
    caminho = os.path.join(pack.PASTA, f"{ident}.mp4")
    with open(caminho, "wb") as arquivo:
        arquivo.write(ident.encode())
    video = {"id": ident, "chat_origem": str(GRUPO), "nome_origem": "O grupo", "msg_id": 7, "assunto": assunto,
             "caminho_video": caminho, "link_original": link or f"https://s.shopee.com.br/{ident}", "marca": marca or ident,
             "data_captura": f"{dia} {hora}"}
    db.atualizar_config(pack.CHAVE, lambda dados: dados.setdefault("videos", []).append(video))
    return video


def test_a_leitura_guarda_os_videos_com_link_aos_poucos_e_segue_de_onde_parou(monkeypatch):
    monkeypatch.setattr(pack, "POR_LEITURA", 2)
    conta = _Conta([_Post(10, horas=30), _Post(11, topico=5), _Post(12, link=False), _Post(13, video=False), _Post(14, topico=8),
                    _Post(15)])
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 2 and pack.ler()["ultima"] == 14
    primeiro = pack.guardados()[0]
    assert (primeiro["msg_id"], primeiro["assunto"], primeiro["link_original"], primeiro["chat_origem"]) == (
        11, 5, "https://s.shopee.com.br/p11", str(GRUPO))
    assert primeiro["id"].startswith("pack_") and primeiro["id"] in os.path.basename(primeiro["caminho_video"])
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 1 and rodar(pack.ler_o_grupo(conta, AGORA)) == 0
    assert [v["msg_id"] for v in pack.guardados()] == [11, 14, 15]     # o de 30 h atrás, antes da 1ª leitura, fica de fora
    assert conta.pedidos == ["GetFullChannelRequest"]                  # só lê, e as regras são lidas uma vez por dia
    assert [r[1] for r in _registros()] == ["guardado"] * 3
    assert "O grupo" not in str(_registros())


def test_o_repetido_e_o_grande_ficam_de_fora_e_o_que_nao_baixou_volta():
    conta = _Conta([_Post(1), _Post(2, miolo="vídeo 1"), _Post(3, tamanho=pack.MAIOR_VIDEO + 1), _Post(4, quebra=1), _Post(5, quebra=9),
                    _Post(6)])
    conta.posts[5].text = conta.posts[5].message = conta.posts[5].raw_text = "https://s.shopee.com.br/p1"
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 1 and pack.ler()["ultima"] == 3        # a 4 caiu: a leitura para nela
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 1 and pack.ler()["ultima"] == 4        # voltou; agora a 5 é que não baixa
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 0 and pack.ler()["ultima"] == 4
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == 0 and pack.ler()["ultima"] == 6        # a 3ª falha dela a deixa de lado
    assert [v["msg_id"] for v in pack.guardados()] == [1, 4]
    assert [r[1] for r in _registros()] == ["guardado", "repetido", "grande demais", "não baixou", "guardado", "não baixou",
                                            "não baixou", "não baixou", "repetido"]
    assert sorted(os.listdir(pack.PASTA)) == sorted(os.path.basename(v["caminho_video"]) for v in pack.guardados())


@pytest.mark.parametrize("texto, proibe", [
    ("🚫 É PROIBIDO compartilhar os vídeos deste grupo com outras pessoas", True),
    ("Não é permitido revender nem distribuir o conteúdo", True), ("Pessoal, não repassem: pirataria é crime!", True),
    ("Quem for pego repassando o acesso será removido do grupo", True), ("Por favor, não compartilhe o link do grupo", True),
    ("Vídeos prontos, organizados e práticos pra usar no dia a dia", False), ("É proibido postar com marca d'água na Shopee", False),
    ("Agora é só compartilhar nos seus grupos e vender muito!", False), ("Seu vídeo foi penalizado? Toque em Apelar aqui", False)])
@pytest.mark.parametrize("onde", ["sobre", "fixadas", "achadas"])
def test_o_grupo_que_proibe_repassar_nao_e_usado(texto, proibe, onde):
    conta = _Conta([_Post(1)], **{onde: texto if onde == "sobre" else [texto]})
    _guardado("pack_1_1")
    assert rodar(pack.ler_o_grupo(conta, AGORA)) == (0 if proibe else 1)
    assert pack.ler()["porque"] == (pack.PROIBE if proibe else None)
    assert len(pack.guardados()) == (0 if proibe else 2)          # os guardados de antes também saem de uso
    assert texto in pack.para_o_claude()
    assert ("parado, porque o grupo proíbe" in pack.linha_do_painel()) is proibe
    if proibe:
        rodar(pack.ler_o_grupo(conta, AGORA + timedelta(minutes=15)))
        assert _registros() == [(pack.PROCESSO_DA_LEITURA, "parada", pack.PROIBE, 0)]      # uma vez por dia no registro


def test_o_grupo_protegido_sem_a_conta_ou_o_disco_cheio_param_a_leitura(monkeypatch):
    for conta, porque in ((_Conta([_Post(1)], protegido=True), pack.PROTEGIDO), (_Conta([_Post(1)], dentro=False), pack.SEM_ACESSO)):
        assert rodar(pack.ler_o_grupo(conta, AGORA)) == 0 and pack.ler()["porque"] == porque
        assert "novas" not in conta.leituras
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: pack.DISCO_CHEIO)
    assert rodar(pack.ler_o_grupo(_Conta([_Post(1)]), AGORA)) == 0 and pack.ler()["porque"] == pack.SEM_DISCO
    # Com o disco de volta, a leitura volta sozinha.
    monkeypatch.setattr(pack, "_disco_em_uso", lambda: 30)
    assert rodar(pack.ler_o_grupo(_Conta([_Post(1)]), AGORA)) == 1 and pack.ler()["porque"] is None


def test_sem_ler_as_regras_nada_e_baixado():
    class SemRegras(_Conta):
        async def __call__(self, pedido):
            raise ConnectionError("sem rede")
    conta = SemRegras([_Post(1)])
    with pytest.raises(ConnectionError):
        rodar(pack.ler_o_grupo(conta, AGORA))
    assert "videos" not in pack.ler() and "novas" not in conta.leituras


def test_o_claude_ve_as_regras_uma_vez_e_depois_so_as_novas():
    conta = _Conta([_Post(1)], fixadas=["Como usar os vídeos"])
    rodar(pack.ler_o_grupo(conta, AGORA))
    assert "2 texto(s) novo(s) de 2:" in pack.para_o_claude() and "- Como usar os vídeos" in pack.para_o_claude()
    conta.fixadas = ["Como usar os vídeos", "É proibido repassar os vídeos"]
    rodar(pack.ler_o_grupo(conta, AGORA + timedelta(hours=23)))
    assert pack.ler()["porque"] is None                                     # as regras são lidas de novo a cada 24 h
    rodar(pack.ler_o_grupo(conta, AGORA + timedelta(hours=25)))
    assert pack.ler()["porque"] == pack.PROIBE and "1 texto(s) novo(s) de 3:" in pack.para_o_claude()
    assert "- É proibido repassar os vídeos" in pack.para_o_claude() and "- Como usar" not in pack.para_o_claude()


def test_a_faxina_tira_os_velhos_e_o_arquivo_sem_dono_e_deixa_o_do_viral():
    velho, novo, no_viral, sobra, baixando = (_guardado("pack_1_1", dia="2026-12-15", hora="13:00:00"), _guardado("pack_2_2"),
                                              _guardado("pack_3_3"), _guardado("pack_4_4"), _guardado("pack_5_5"))
    db.salvar_config("fila_clonagem", {"fila": [{"id": "pack_3_3", "caminho_video": no_viral["caminho_video"]}]})
    for video in (no_viral, sobra, baixando):
        pack.tirar(video["id"])
    for video in (novo, no_viral, sobra):
        os.utime(video["caminho_video"], (1, 1))
    os.utime(baixando["caminho_video"], (time.time(), time.time()))        # a hora do teste, que não é a do disco
    pack.faxina(AGORA)
    assert [v["id"] for v in pack.guardados()] == ["pack_2_2"]
    assert [os.path.exists(v["caminho_video"]) for v in (velho, novo, no_viral, sobra, baixando)] == [False, True, True, False, True]


def test_o_video_do_pack_entra_na_escolha_da_shopee_video_uma_vez_so(monkeypatch):
    import assistente_shopee_video as assistente
    db.salvar_config("fila_clonagem", {"fila": [{"id": "clone_1_1", "caminho_video": "temp/temp_clone_clone_1_1.mp4",
                                                 "link_original": "https://s.shopee.com.br/x", "data_captura": "2026-12-23 09:00:00"}]})
    video = _guardado("pack_2_2")
    assert [c[0] for c in assistente._candidatos("viral")] == ["viral:pack_2_2", "viral:clone_1_1"]     # o mais novo primeiro
    assert assistente._candidatos("viral")[0][1:3] == (video["caminho_video"], video["link_original"])
    db.atualizar_config("fila_clonagem", lambda d: d["fila"].append(dict(video)))
    assert [c[0] for c in assistente._candidatos("viral")] == ["viral:pack_2_2", "viral:clone_1_1"]
    db.salvar_config("fila_clonagem", {"fila": []})
    monkeypatch.setattr(pack, "LIGADO", False)
    assert assistente._candidatos("viral") == []


def test_o_dia_do_viral_se_completa_com_um_de_cada_assunto_do_pack_e_dos_canais_abertos(monkeypatch):
    noite = AGORA.replace(hour=21, minute=10)
    monkeypatch.setattr(pack, "PODE_REPASSAR", True)
    monkeypatch.setattr(ca, "META_DO_DIA", 5)
    monkeypatch.setattr(ca.random, "shuffle", lambda lista: None)
    db.salvar_config("fila_clonagem", {"fila": [{"id": "1", "data_captura": "2026-12-23 10:00:00"}]})
    for ident, assunto, hora in (("a1", 5, "09:00:00"), ("a2", 5, "11:00:00"), ("a3", 5, "12:00:00"), ("b1", 8, "08:00:00")):
        _guardado(ident, assunto, hora=hora)
    ca._guardar(canais=[{"endereco": "aberto"}])

    async def os_mais_vistos(*_a):
        return [("post 1", "canal"), ("post 2", "canal")]
    monkeypatch.setattr(ca, "_os_mais_vistos", os_mais_vistos)
    entraram = []

    async def capturar(mensagem, _canal):
        entraram.append(mensagem)
        return True

    async def do_pack(video):
        entraram.append(video["id"])
        return video["id"] != "a3"        # já passou pelo Viral: dá a vez
    assert rodar(ca.completar(None, capturar, noite, do_pack)) == 4
    assert entraram == ["post 1", "a3", "b1", "post 2", "a2"]
    assert ca.ler()["dias"]["2026-12-23"] == {"faltavam": 4, "entraram": 4, "canais": 1, "do_pack": 2}
    assert "com 4 vídeo(s) (2 do pack)." in ca.linha_do_painel()
    with db.conexao() as con:
        assert con.execute("SELECT detalhe FROM registro_processos WHERE processo = ?", (ca.PROCESSO_DO_DIA,)).fetchall() == [
            ("4 de 4, de 1 canal(is); 2 do pack",)]


def test_sem_os_canais_abertos_o_dia_se_completa_so_com_o_pack(monkeypatch):
    noite = AGORA.replace(hour=21, minute=10)
    monkeypatch.setattr(pack, "PODE_REPASSAR", True)
    monkeypatch.setattr(ca, "LIGADO", False)
    monkeypatch.setattr(ca, "META_DO_DIA", 1)
    db.salvar_config("fila_clonagem", {"fila": []})
    ca._guardar(canais=[{"endereco": "aberto"}])
    _guardado("a1")

    async def nunca(*_a):
        pytest.fail("desligado, nenhum canal aberto é lido")

    async def do_pack(_video):
        return True
    monkeypatch.setattr(ca, "_os_mais_vistos", nunca)
    monkeypatch.setattr(ca, "procurar", nunca)
    rodar(ca.tarefa(None, nunca, noite, do_pack))
    assert ca.ler()["dias"]["2026-12-23"]["entraram"] == 1


def test_sem_a_autorizacao_da_dona_o_video_do_pack_so_vai_ao_rafael(monkeypatch):
    # O grupo diz que os vídeos são autorais da dona, com o uso autorizado para os alunos (lido em 23/12/2026): o Rafael pode
    # postar; o Viral, o grupo dos amigos e o Canal Afiliados levam o vídeo a outras pessoas.
    import assistente_shopee_video as assistente
    import pedidos_do_canal
    import robo_shopee_video as robo
    noite = AGORA.replace(hour=21, minute=10)
    os.makedirs("temp", exist_ok=True)
    with open("temp/temp_clone_clone_1_1.mp4", "wb") as arquivo:
        arquivo.write(b"do viral")
    db.salvar_config("fila_clonagem", {"fila": [{"id": "clone_1_1", "caminho_video": "temp/temp_clone_clone_1_1.mp4",
                                                 "link_original": "https://s.shopee.com.br/x", "data_captura": "2026-12-23 09:00:00"}]})
    _guardado("pack_2_2")
    pedidos = []
    monkeypatch.setattr(pedidos_do_canal, "pedir", lambda *a, **k: pedidos.append(a))
    monkeypatch.setattr(robo, "produtos_para_o_canal", lambda _r: [("Copo", "https://s.shopee.com.br/x")])
    monkeypatch.setattr(robo, "numeros_dos_produtos", lambda _links: [])
    monkeypatch.setattr(robo, "preco_para_o_canal", lambda _link: None)
    rascunho = {"id": 1, "id_video": "viral:pack_2_2", "arquivo": "a.mp4", "produtos": ["Copo"]}

    async def do_pack(_video):
        return True
    for autorizado, do_amigo, entraram in ((False, "viral:clone_1_1", 0), (True, "viral:pack_2_2", 1)):
        monkeypatch.setattr(pack, "PODE_REPASSAR", autorizado)
        assert assistente.proximo_video("viral")["id"] == "viral:pack_2_2"
        assert assistente.proximo_video("viral", para_outro=True)["id"] == do_amigo
        assert rodar(ca.completar(None, None, noite, do_pack)) == entraram
        robo.levar_ao_canal(rascunho, "https://br.shp.ee/post")
        assert len(pedidos) == entraram
        robo.levar_ao_canal(dict(rascunho, id_video="viral:clone_1_1"), "https://br.shp.ee/post")
        assert len(pedidos.copy()) == entraram + 1
        pedidos.clear()
        pack._guardar(lido_em="2026-12-23 14:00:00")
        assert ("completam o dia do Viral" in pack.linha_do_painel()) is autorizado


def test_o_video_do_pack_vai_a_fila_do_viral_como_uma_captura(bm):
    import motor_userbot as mu
    mu.garantir_tabela_registros_unicos()
    inserir("INSERT INTO registros_unicos VALUES ('marca ja vista', 'global', 'hash', '2026-12-23 08:00:00')")
    novo = _guardado("pack_1_1")
    do_mesmo_link, do_mesmo_arquivo = _guardado("pack_2_2", link=novo["link_original"]), _guardado("pack_3_3", marca="marca ja vista")
    assert [rodar(mu.levar_do_pack_ao_viral(v)) for v in (novo, do_mesmo_link, do_mesmo_arquivo)] == [True, False, False]
    fila = mu.ler_fila_clonagem()["fila"]
    assert [(i["id"], i["caminho_video"], i["link_original"], i["chat_origem"], i["msg_id"], i["processado"]) for i in fila] == [
        ("pack_1_1", novo["caminho_video"], novo["link_original"], str(GRUPO), 7, False)]
    # O que foi ao Viral sai da lista do pack com o arquivo no lugar; os outros continuam na escolha da Shopee Vídeo.
    assert os.path.exists(novo["caminho_video"]) and [v["id"] for v in pack.guardados()] == ["pack_2_2", "pack_3_3"]


def test_o_grupo_do_pack_conta_como_fonte_dos_robos_e_o_painel_mostra_quantos():
    import convites_nos_grupos
    assert pack.linha_do_painel() == "" and pack.para_o_claude() == ""
    rodar(pack.ler_o_grupo(_Conta([_Post(1), _Post(2)]), AGORA))
    assert str(GRUPO) in convites_nos_grupos.fontes()
    assert "📦 <b>Pack que você comprou:</b> 2 vídeo(s) dos últimos 8 dias" in pack.linha_do_painel()
    assert "sem proibição" in pack.para_o_claude() and "sem nada que impeça" in pack.para_o_claude()


# --- A música trocada no vídeo em que ninguém fala ---

def _sem_a_fala(monkeypatch, fala=False, mudo=False):
    """O vídeo do pack de mentira: se alguém fala e se ele já é mudo; a cópia sem o som é um arquivo com outro conteúdo."""
    import narracao_shopee_video as narracao

    def sem_o_som(_caminho, destino, **_k):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"sem o som")
        return True
    monkeypatch.setattr(pack, "mudo", lambda _caminho: mudo)
    monkeypatch.setattr(pack, "sem_o_som", sem_o_som)
    monkeypatch.setattr(narracao, "sem_fala", lambda _caminho: not fala)
    return narracao


@pytest.mark.parametrize("ident, fala, mudo, troca, registros", [
    ("viral:pack_1_1", False, False, True, [("trocada", "")]),
    ("viral:pack_1_1", True, False, False, [("com o som dele", "alguém fala nele ou não deu para ouvir")]),
    ("viral:pack_1_1", False, True, False, []), ("viral:clone_1_1", False, False, False, [])])
def test_a_musica_do_video_do_pack_sai_quando_ninguem_fala(monkeypatch, tmp_path, ident, fala, mudo, troca, registros):
    # A dona do pack pede a música trocada em todo vídeo postado: milhares de alunos postam o mesmo (23/12/2026).
    _sem_a_fala(monkeypatch, fala, mudo)
    destino = str(tmp_path / "v_sem_a_musica.mp4")
    assert pack.sem_a_musica_dele(ident, "v.mp4", destino) == (destino if troca else "")
    assert [(resultado, detalhe) for _p, resultado, detalhe, _ok in _registros()] == registros


def test_o_video_sem_o_som_fica_com_a_imagem_igual(tmp_path):
    import shutil
    import subprocess

    import videos
    if not shutil.which("ffmpeg"):
        pytest.skip("sem o ffmpeg")
    original, destino = str(tmp_path / "v.mp4"), str(tmp_path / "s.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=90x160:rate=10:duration=1", "-f", "lavfi",
                    "-i", "sine=duration=1", "-shortest", original], check=True)
    assert videos.tem_audio(original) and videos.sem_o_som(original, destino)
    assert not videos.tem_audio(destino) and videos.mudo(destino)
    assert abs(videos.duracao(destino) - videos.duracao(original)) < 0.2
    assert not videos.sem_o_som(str(tmp_path / "nao_existe.mp4"), str(tmp_path / "n.mp4"))


@pytest.mark.parametrize("vez, na_edicao", [("musica", b"sem o som"), ("voz", b"narrado"), ("", b"sem o som")])
def test_a_edicao_do_video_do_pack_recebe_ele_sem_a_musica(monkeypatch, tmp_path, vez, na_edicao):
    import assistente_shopee_video as assistente
    import edicao_video
    import postador_shopee_video as ps
    narracao = _sem_a_fala(monkeypatch)
    editados, narrados = [], []

    def narrar(video, _nome, destino, **_k):
        with open(video, "rb") as arquivo:
            narrados.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"narrado")
        return vez

    def editar(video, *_a, **_k):
        with open(video, "rb") as arquivo:
            editados.append((video, arquivo.read()))
        return "", edicao_video.COM_LEGENDAS, ""
    monkeypatch.setattr(ps, "baixar_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(narracao, "narrar_para_postar", narrar)
    monkeypatch.setattr(narracao, "com_a_nossa_musica", lambda _video: True)
    monkeypatch.setattr(assistente.separacao, "separar_para_postar", lambda *_a: "sem fala")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    original = tmp_path / "original.mp4"
    original.write_bytes(b"com a musica do pack")
    produtos = [{"nome": "Copo", "imagem": "https://cf.shopee.com.br/g"}]
    for ident, narrado, editado in (("viral:pack_1_1", b"sem o som", na_edicao),
                                    ("viral:clone_1_1", b"com a musica do pack", b"narrado" if vez == "voz" else
                                     b"com a musica do pack")):
        assert assistente._editar({"id": ident, "arquivo": str(original)}, produtos, str(tmp_path / "pronto.mp4"), narrar=True,
                                  estilo="normal") == ""
        assert narrados[-1] == narrado and editados[-1][1] == editado
    # As cópias de passagem saem do disco, e o original fica.
    assert not os.path.exists(tmp_path / "pronto_sem_a_musica.mp4") and original.read_bytes() == b"com a musica do pack"


def test_o_rascunho_do_robo_com_video_do_pack_vai_sem_a_musica_dele(monkeypatch, tmp_path):
    import robo_shopee_video as robo
    narracao = _sem_a_fala(monkeypatch)
    editados = []

    def editar(video, _foto, destino, *_a, anotar=None, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        anotar["refazer"] = {"textos": {}}
        return "", robo.edicao_video.COM_LEGENDAS, ""
    db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO, "edicao_ligada": True})
    monkeypatch.setattr(robo.ps, "anuncio_do_produto", lambda _video: {"foto": b"\xff\xd8\xfffoto", "nome": "Copo", "preco": 9.9})
    monkeypatch.setattr(robo, "cupom_do_video", lambda *_a: "")
    monkeypatch.setattr(narracao, "narrar_para_postar", lambda *_a: narracao.SO_A_MUSICA)
    monkeypatch.setattr(robo.edicao_video, "editar_para_postar", editar)
    original, copia, edicao = tmp_path / "original.mp4", str(tmp_path / "copia.mp4"), {}
    original.write_bytes(b"com a musica do pack")
    robo.copiar_para_o_rascunho({"id": "viral:pack_1_1", "arquivo": str(original), "link": "https://s.shopee.com.br/x"}, "viral",
                                copia, edicao=edicao, narrar=True)
    assert editados == [b"sem o som"]
    # O Editar ✏️ refaz a partir do vídeo sem a música do pack.
    with open(edicao["guardado"]["original"], "rb") as arquivo:
        assert arquivo.read() == b"sem o som"
    assert not os.path.exists(tmp_path / "copia_sem_a_musica.mp4") and original.exists()


def test_o_claude_sabe_que_a_musica_do_video_do_pack_e_para_trocar(tmp_path):
    import json

    import edicao_claude
    bruto = tmp_path / "bruto.mp4"
    bruto.write_bytes(b"video")
    for ident, trocar in (("fonte_viral:pack_1_1", True), ("fonte_viral:clone_1_1", False)):
        assert edicao_claude.guardar(ident, edicao_claude.VIDEO_DA_FONTE, str(bruto))
        with open(os.path.join(edicao_claude._pasta(ident), "dados.json"), encoding="utf-8") as arquivo:
            assert json.load(arquivo)["trocar_a_musica"] is trocar

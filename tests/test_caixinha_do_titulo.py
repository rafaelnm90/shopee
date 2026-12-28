"""O título que o criador deixou parado no alto some atrás de uma caixinha escura, com os nossos textos nela (P480 1, 27/12/2026)."""
import json
import os
import shutil
import subprocess

import pytest

import caixinha_do_titulo as caixinha
import edicao_video
import estilos_da_edicao
import registro_processos
import videos
from conftest import consultar, inserir

SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
LIDAS = [("pov", 132, 192, 190, 221), ("nao", 208, 192, 270, 221), ("sei", 289, 192, 330, 221), ("presente", 233, 248, 390, 283)]
CERTA = {"falta": [False] * 3, "marca": False}


@pytest.fixture(autouse=True)
def _ligada(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    registro_processos.registrar("shopee_video", "outro", "x", "", ok=None)
    monkeypatch.setattr(caixinha, "LIGADA", True)
    monkeypatch.setattr(caixinha.shutil, "which", lambda _nome: "/usr/bin/tesseract")


def _no_registro():
    return consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", caixinha.PROCESSO)


# --- O título ---

def _do_meio(andou=30.0):
    """A imagem do meio do alto de um vídeo com um título de duas linhas e um emoji na 2ª, e quanto cada ponto dela anda."""
    numpy = pytest.importorskip("numpy")
    y, x = numpy.mgrid[0:434, 0:720]
    meio = (120 + 20 * numpy.sin(x / 90) * numpy.cos(y / 70)).astype(numpy.uint8)
    for y1, y2, x1, x2 in ((192, 221, 130, 570), (248, 283, 170, 390), (244, 288, 400, 450)):
        meio[y1:y2, x1:x2] = numpy.where(x[y1:y2, x1:x2] // 5 % 2, 250, 120)
    return meio, numpy.full(meio.shape, andou, numpy.float32)


def test_o_titulo_vem_inteiro_com_o_que_o_leitor_nao_leu(monkeypatch):
    # O leitor perdeu o fim da 1ª linha e o emoji da 2ª: a beirada firme na imagem do meio diz até onde o título vai.
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: _do_meio())
    monkeypatch.setattr(caixinha.texto_do_criador, "_ler", lambda _quadro, _limite, _conta: list(LIDAS))
    x1, y1, x2, y2 = caixinha.titulo("v.mp4")
    assert abs(x1 - 130) <= 4 and y1 == 192 and abs(x2 - 570) <= 6 and 286 <= y2 <= 290 and caixinha.cabe([x1, y1, x2, y2])


@pytest.mark.parametrize("andou, lidas", [
    (4.0, LIDAS),               # a letra impressa no produto parado: a imagem em volta não anda
    (30.0, LIDAS[:1]), (30.0, []), (30.0, [("eu", 10, 10, 30, 30), ("vi", 40, 10, 60, 30)])])
def test_o_que_nao_e_um_titulo_fica(monkeypatch, andou, lidas):
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: _do_meio(andou))
    monkeypatch.setattr(caixinha.texto_do_criador, "_ler", lambda _quadro, _limite, _conta: list(lidas))
    assert caixinha.titulo("v.mp4") is None


def test_sem_o_leitor_ou_sem_abrir_o_video_nao_ha_titulo(monkeypatch):
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: None)
    assert caixinha.titulo("v.mp4") is None
    monkeypatch.setattr(caixinha.shutil, "which", lambda _nome: None)
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: pytest.fail("sem o leitor, nem olha"))
    assert caixinha.titulo("v.mp4") is None


@pytest.mark.parametrize("lidas, achou", [(LIDAS, True), (LIDAS[:2], False)])
def test_a_letra_clara_numa_parede_clara_e_lida_esticada(monkeypatch, lidas, achou):
    """
    O blush de 28/12/2026: a letra branca numa parede clara, que o leitor não lia, e a caixinha não foi. Na imagem esticada, uma cortina
    também parece letra, e o título pede uma palavra a mais.
    """
    numpy = pytest.importorskip("numpy")
    y, x = numpy.mgrid[0:434, 0:720]
    meio = (196 + 12 * numpy.sin(x / 90) * numpy.cos(y / 70)).astype(numpy.uint8)
    letras = numpy.zeros(meio.shape, bool)
    for y1, y2, x1, x2 in ((192, 221, 130, 570), (248, 283, 170, 390)):
        letras[y1:y2, x1:x2] = x[y1:y2, x1:x2] // 5 % 2 == 1
    meio[letras] = 238
    lidos = []

    def ler(imagem, _limite, _conta):
        # O leitor só lê a letra escura num fundo claro, bem separada dele.
        lidos.append(float(imagem[~letras].mean()) - float(imagem[letras].mean()))
        return list(lidas) if lidos[-1] > 90 else []
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: (meio, numpy.full(meio.shape, 30.0, numpy.float32)))
    monkeypatch.setattr(caixinha.texto_do_criador, "_ler", ler)
    lugar = caixinha.titulo("v.mp4")
    assert len(lidos) == 2 and lidos[0] < 0 and bool(lugar) is achou
    if achou:
        assert abs(lugar[0] - 130) <= 4 and lugar[1] == 192 and abs(lugar[2] - 570) <= 6 and abs(lugar[3] - 283) <= 4


def test_a_beirada_do_video_nao_e_do_titulo(monkeypatch):
    # O mesmo vídeo tem uma borda preta fina dos lados: a linha dela, de cima a baixo, levava o título até o pé da leitura.
    meio, anda = _do_meio()
    meio[:, :100], meio[:, 640:] = 8, 8
    monkeypatch.setattr(caixinha, "_o_meio_do_alto", lambda _video: (meio, anda))
    monkeypatch.setattr(caixinha.texto_do_criador, "_ler", lambda _quadro, _limite, _conta: list(LIDAS))
    x1, _y1, x2, y2 = caixinha.titulo("v.mp4")
    assert abs(x1 - 130) <= 4 and abs(x2 - 570) <= 6 and y2 <= 290


def test_a_palavra_solta_longe_nao_entra_no_titulo():
    assert caixinha._o_bloco(LIDAS + [("mor", 600, 20, 660, 40)]) == LIDAS and caixinha._o_bloco([]) == []


@pytest.mark.parametrize("lugar, sim", [([132, 192, 567, 281], True), ([40, 192, 567, 281], False), ([132, 120, 567, 200], False),
                                        ([132, 192, 567, 345], False)])
def test_so_o_titulo_que_some_inteiro_atras_dela(lugar, sim):
    assert caixinha.cabe(lugar) is sim


# --- O que ela taparia ---

def _da_ia(monkeypatch, resposta):
    pedidos = []
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda video, inicio, fim, caixa: pedidos.append((inicio, fim, caixa)) or b"jpg")
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pergunta, imagens: pedidos.append((pergunta, len(imagens)))
                        or (resposta if isinstance(resposta, str) else json.dumps(resposta)))
    monkeypatch.setattr(videos, "duracao", lambda _video, **_: 9.0)
    return pedidos


@pytest.mark.parametrize("resposta, porque", [
    (CERTA, ""), (dict(CERTA, falta=[False, True, False]), caixinha.FAZ_FALTA), (dict(CERTA, marca=True), caixinha.UMA_MARCA),
    ("", caixinha.SEM_A_IA), ({"falta": [False] * 3}, caixinha.SEM_A_IA), (dict(CERTA, falta=[False]), caixinha.SEM_A_IA),
    (dict(CERTA, marca="não"), caixinha.SEM_A_IA)])
def test_a_ia_ve_o_que_ela_taparia(monkeypatch, resposta, porque):
    pedidos = _da_ia(monkeypatch, resposta)
    assert caixinha.porque_nao("v.mp4", "Gloss") == porque
    x, y, largura, altura = caixinha.CAIXA
    assert [pedido[:2] for pedido in pedidos[:3]] == [(0.0, 3.0), (3.0, 6.0), (6.0, 9.0)] and pedidos[0][2] == (x, y, x + largura, y + altura)
    assert "Gloss" in pedidos[3][0] and pedidos[3][1] == 3


def test_nenhum_rosto_fica_atras_dela(monkeypatch):
    pedidos = _da_ia(monkeypatch, CERTA)
    monkeypatch.setattr(caixinha.rostos, "do_video", lambda _video: [(1.0, 250, 160, 450, 380), (1.5, 250, 160, 450, 380)])
    assert caixinha.porque_nao("v.mp4", "Gloss") == caixinha.UM_ROSTO and pedidos == []


# --- Nos textos ---

def _textos(**mais):
    return {"nome": "Gloss", "legendas": [], "canto_ocupado": True, "outro_canto_ocupado": True, "texto_no_video": True,
            "por_cima": [(26.0, 72.0, 18.0, 24.0, 0.0, 35.0), (10.0, 40.0, 70.0, 76.0, 3.0, 5.0)], "lugares": [], **mais}


def test_com_a_caixinha_os_textos_seguem_como_se_o_titulo_nao_existisse(monkeypatch):
    monkeypatch.setattr(videos, "duracao", lambda _video, **_: 20.0)
    monkeypatch.setattr(caixinha, "titulo", lambda _video: [132, 192, 567, 281])
    monkeypatch.setattr(caixinha, "porque_nao", lambda _video, _nome: "")
    textos = _textos()
    assert caixinha.entra("v.mp4", textos, "Gloss") is True
    # Só a coisa dele no alto sai da lista: a de baixo continua com o lugar dela.
    assert textos["por_cima"] == [(10.0, 40.0, 70.0, 76.0, 3.0, 5.0)] and textos["titulo"] == [132, 192, 567, 281]
    assert edicao_video.lugar_dos_textos(textos) == "alto" and edicao_video.miniatura_no_video(textos) == edicao_video.LARGURA_DA_MINIATURA
    assert edicao_video.lugares_nos_momentos(textos) == [(0.0, 20.0, ["alto"])]
    assert _no_registro() == (caixinha.POSTA, "")


@pytest.mark.parametrize("mais, lugar, porque, anotado", [
    ({"legendas": [(0.0, 2.0, "Olha só")]}, None, "", None),        # com alguém falando, o título dele fica (P478)
    ({"falas": "Olha só"}, None, "", None), ({"legendas": None}, None, "", None),
    ({"nome": ""}, None, "", None),                                 # sem o nome, ela ficaria vazia nos vãos
    ({}, [], "", None),                                             # sem título nenhum, nada no registro
    ({}, [132, 100, 567, 281], "", caixinha.NAO_CABE), ({}, [132, 192, 567, 281], caixinha.UMA_MARCA, caixinha.UMA_MARCA)])
def test_sem_a_caixinha_os_textos_ficam_como_vieram(monkeypatch, mais, lugar, porque, anotado):
    monkeypatch.setattr(caixinha, "titulo", lambda _video: pytest.fail("não era para olhar") if lugar is None else lugar or None)
    monkeypatch.setattr(caixinha, "porque_nao", lambda _video, _nome: porque)
    textos = _textos(**mais)
    antes = dict(textos)
    assert caixinha.entra("v.mp4", textos, "Gloss") is False and textos == antes
    assert _no_registro() == ((caixinha.FICOU, anotado) if anotado else None)


def test_o_erro_na_conferencia_nao_derruba_a_edicao(monkeypatch):
    monkeypatch.setattr(caixinha, "titulo", lambda _video: 1 / 0)
    assert caixinha.entra("v.mp4", _textos(), "Gloss") is False


# --- No desenho ---

LUGAR = [132, 192, 567, 281]


def _com_um_titulo():
    """Um quadro (RGB, 1080x1920) cinza com um título branco escrito no LUGAR."""
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    quadro = numpy.full((1920, 1080, 3), 150, numpy.uint8)
    x1, y1, x2, y2 = (round(lado * videos.ESCALA) for lado in LUGAR)
    quadro[y1:y2, x1:x2][:, ::12] = 255
    quadro[y1:y2, x1:x2][:, 1::12] = 255
    return quadro


def test_o_titulo_some_atras_do_vidro_e_o_resto_da_imagem_fica():
    quadro = _com_um_titulo()
    import desenho_dos_estilos as desenho
    plano = {"so_a_caixinha": True, "titulo": LUGAR, "caixinha": list(caixinha.CAIXA), "duracao": 1.0}
    feito = desenho.Desenho(plano).quadro(quadro, 0.0)
    x, y, largura, altura = (round(lado * videos.ESCALA) for lado in caixinha.CAIXA)
    dentro = feito[y + 40:y + altura - 40, x + 40:x + largura - 40].astype(int)
    # Nenhuma letra, nem mancha: o vidro é escuro e liso, com a mesma cor onde o título estava e onde não estava.
    assert dentro.max() < 90 and dentro.max() - dentro.min() <= 6
    # Longe dela, a imagem é a mesma, e o quadro que veio não muda.
    assert (feito[y + altura + 60:] == quadro[y + altura + 60:]).all() and (feito[:y - 60] == quadro[:y - 60]).all()
    assert (quadro == _com_um_titulo()).all()


@SEM_FFMPEG
def test_a_edicao_normal_recebe_o_video_ja_com_a_caixinha_e_o_som_dele(tmp_path):
    pytest.importorskip("cv2")
    video, novo = str(tmp_path / "v.mp4"), str(tmp_path / "novo.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=360x640:r=30:d=1", "-f", "lavfi", "-i",
                    "sine=frequency=300:duration=1", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", video], check=True)
    assert estilos_da_edicao.com_a_caixinha(video, LUGAR, novo) == ""
    assert videos.medidas_na_tela(novo) == (1080, 1920) and abs(videos.duracao(novo) - videos.duracao(video)) < 0.1 and videos.tem_audio(novo)
    quadro = subprocess.run(["ffmpeg", "-v", "error", "-i", novo, "-frames:v", "1", "-vf", "scale=720:1280,format=gray", "-f", "rawvideo", "-"],
                            capture_output=True, check=True).stdout
    assert quadro[240 * 720 + 360] < 80 < 110 < quadro[900 * 720 + 360]
    assert sorted(nome for nome in os.listdir(tmp_path) if nome.endswith((".mp4", ".json"))) == ["novo.mp4", "v.mp4"]


# --- Nos estilos ---

@pytest.mark.parametrize("estilo", [estilos_da_edicao.ZOEIRA, estilos_da_edicao.DINAMICO])
def test_a_caixinha_nunca_fica_vazia_e_os_textos_cabem_nela(monkeypatch, estilo):
    import random
    monkeypatch.setattr(videos, "mudo", lambda _video: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda _video: -20.0)
    monkeypatch.setattr(estilos_da_edicao, "cortes_do_video", lambda *_a: [])
    curtos = [{"inicio": a, "fim": b, "texto": texto, "forte": texto.split()[-1], "emoji": "fogo"} for a, b, texto in
              ((4.0, 6.0, "Os três me encararam"), (12.0, 13.0, "O rosa ficou sem dono"), (22.0, 23.0, "E eu fiquei com ele"))]
    textos = {"nome": "Kit de gloss", "chamada": "Garanta o seu kit", "titulo": LUGAR, "no_alto": "direita"}
    marcas = {"fala": "nada", "fortes": set(), "emojis": [(1, "fogo")], "arremate": None, "produto": [], "rostos": [], "textos": curtos,
              "musica": True, "musica_certa": True, "na_caixinha": True, "alto_ocupado": []}
    plano = estilos_da_edicao.plano_do_video("v.mp4", estilo, "Kit", textos, [], 24.0, marcas, letra=estilos_da_edicao.LETRAS[estilo][0],
                                             sorte=random.Random(3))
    assert plano["titulo"] == LUGAR and plano["caixinha"] == list(caixinha.CAIXA) and plano["emojis"] == []
    x, y, largura, altura = caixinha.CAIXA
    tempos = []
    for texto in plano["textos"]:
        for linha in texto["linhas"]:
            assert y <= linha["y"] - linha["tam"] * 0.55 and linha["y"] + linha["tam"] * 0.55 <= y + altura
        tempos.append((min(palavra["t"] for linha in texto["linhas"] for palavra in linha["palavras"]), texto["fim"]))
    tempos = sorted(tempos + [tuple(plano["chamada"])])
    vaos = [seguinte[0] - antes[1] for antes, seguinte in zip([(0.0, 0.0)] + tempos, tempos + [(24.0, 24.0)])]
    assert max(vaos) <= estilos_da_edicao.CAIXINHA_VAZIA + 0.1


def _tempos(textos):
    return [(texto["texto"], texto["inicio"], texto["fim"]) for texto in textos]


def test_cada_texto_sai_com_a_cena_dele_e_no_vao_entram_a_vantagem_e_o_nome():
    # O vídeo do gloss: "Os três me encararam" ficava na caixinha 7 s, com um gloss só na mão.
    curtos = [{"inicio": 0.9, "fim": 4.0, "texto": "Era só um presente", "forte": "presente", "emoji": ""},
              {"inicio": 4.6, "fim": 8.4, "texto": "Os três me encararam", "forte": "três", "emoji": ""},
              {"inicio": 12.0, "fim": 30.0, "texto": "O rosa ficou sem dono", "forte": "dono", "emoji": ""}]
    feitos = _tempos(estilos_da_edicao.sem_a_caixinha_vazia(curtos, ["Três cores no kit", "Kit de gloss"], (30.0, 33.5), 36.0))
    assert feitos == [
        ("Era só um presente", 0.9, 4.6), ("Os três me encararam", 4.6, 8.4), ("Três cores no kit", 8.45, 12.0),
        ("O rosa ficou sem dono", 12.0, 16.5), ("Kit de gloss", 16.55, 21.0), ("Três cores no kit", 21.05, 25.5),
        ("Kit de gloss", 25.55, 30.0),
        # Depois da chamada vermelha, que também vai na caixinha.
        ("Três cores no kit", 33.55, 36.0)]


@pytest.mark.parametrize("curtos,enchem,feitos", [
    # Só o nome: ele fica o vídeo todo, sem piscar.
    ([], ["Kit de gloss"], [("Kit de gloss", 0.05, 20.0)]),
    # O vão em que outro texto só piscaria: o de antes o cobre.
    ([(0.0, 2.0, "Um"), (3.9, 6.0, "Dois")], ["Kit de gloss"], [("Um", 0.0, 3.9), ("Dois", 3.9, 7.5), ("Kit de gloss", 7.55, 20.0)]),
    # No começo, sem um texto de antes, o nome entra num vão menor.
    ([(1.5, 5.0, "Um")], ["Kit"], [("Kit", 0.05, 1.5), ("Um", 1.5, 5.0), ("Kit", 5.05, 20.0)]),
    # Nunca o mesmo texto duas vezes seguidas.
    ([(5.0, 9.0, "Kit de gloss")], ["Kit de gloss"], [("Kit de gloss", 5.0, 20.0)]),
    # A cena que passa depressa: o texto dela fica o tempo de ler, e o vão conta dali.
    ([(0.0, 0.5, "Um")], ["Kit de gloss"], [("Um", 0.0, 1.6), ("Kit de gloss", 1.65, 20.0)]),
    ([], [], [])])
def test_os_vaos_da_caixinha(curtos, enchem, feitos):
    curtos = [{"inicio": de, "fim": ate, "texto": texto, "forte": "", "emoji": ""} for de, ate, texto in curtos]
    if len(curtos) == 2:
        curtos[1]["fim"] = 7.5
    assert _tempos(estilos_da_edicao.sem_a_caixinha_vazia(curtos, enchem, None, 20.0)) == feitos


# --- Na edição Normal ---

@pytest.mark.parametrize("lado,de,ate", [(edicao_video.MINIATURA_A_DIREITA, 44, 476), (edicao_video.MINIATURA_A_ESQUERDA, 244, 676)])
@pytest.mark.parametrize("comeco", [None, "Espera até ver a terceira cor"])
def test_na_normal_os_textos_vao_dentro_da_caixinha_um_depois_do_outro(monkeypatch, lado, de, ate, comeco):
    postos = {}

    def editar(*_a, letreiros=(), anotar=None, **_k):
        postos.update(letreiros=letreiros, textos=anotar["textos"])
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    monkeypatch.setattr(edicao_video, "com_pulinho", lambda letreiro: letreiro)
    momentos = [{"inicio": a, "fim": b, "texto": texto, "forte": "", "emoji": ""} for a, b, texto in
                ((0.9, 4.0, "Jurei que era só um presente"), (4.6, 8.4, "Os três me encararam desse jeito"), (12.0, 16.4, "O rosa ficou sem dono"))]
    livres = [[0.0, 24.0, ["alto", "alto_direita"]]]
    escolhas = {"miniatura": lado, edicao_video.NA_CAIXINHA: ["Três cores no mesmo kit", "Kit de gloss"]}
    edicao_video._editor_2_no_original("v.mp4", b"foto", "p.mp4", 24.0, comeco, None, "Garanta o seu kit", "alto", vidro=True,
                                       escolhas=escolhas, nos_momentos=livres, momentos=momentos)
    assert {"Garanta o seu kit", "Três cores no mesmo kit", "Kit de gloss", "O rosa ficou sem dono"} <= set(postos["textos"])
    assert comeco is None or comeco in postos["textos"]
    _x, y, _largura, altura = caixinha.CAIXA
    folga, fim = edicao_video.FOLGA_DO_MOMENTO, 0.0
    for imagem, inicio, sai, x, topo in sorted(postos["letreiros"], key=lambda letreiro: letreiro[1]):
        largura, alta = edicao_video._medidas_do_png(imagem)
        assert de <= x + folga and x + largura - folga <= ate and abs(x + largura / 2 - (de + ate) / 2) <= 1
        assert y <= topo + folga and topo + alta - folga <= y + altura
        assert 0 <= inicio - fim <= estilos_da_edicao.CAIXINHA_VAZIA, (inicio, fim)
        fim = sai
    assert 24.0 - fim <= 0.11


def test_por_cima_do_corpo_de_um_estilo_so_a_chamada_entra_na_caixinha(monkeypatch):
    # Na 1ª prova da Zoeira, os textos dos vãos entraram por cima dos que o estilo já tinha desenhado: um em cima do outro, ninguém lia.
    postos = []
    monkeypatch.setattr(edicao_video, "editar", lambda *_a, letreiros=(), **_k: postos.extend(letreiros) or "")
    monkeypatch.setattr(edicao_video, "com_pulinho", lambda letreiro: letreiro)
    _motivo, resumo = edicao_video._editor_2_no_original(
        "corpo.mp4", b"foto", "p.mp4", 24.0, None, None, "Garanta o seu kit", "alto", vidro=True, nos_momentos=[[0.0, 24.0, ["alto"]]],
        escolhas={"miniatura": edicao_video.MINIATURA_A_DIREITA, edicao_video.NA_CAIXINHA: []})
    assert resumo["textos"] == ["Garanta o seu kit"] and len(postos) == 1
    imagem, _inicio, _fim, x, y = postos[0]
    largura, altura = edicao_video._medidas_do_png(imagem)
    assert (x, y) == caixinha.no_meio(largura, altura, edicao_video.MINIATURA_A_DIREITA)


@pytest.mark.parametrize("vieram,ficam", [(["Três cores", "Kit"], ["Três cores", "Kit"]), (True, None), ([], []), (["", "Kit"], None),
                                          (None, None)])
def test_so_vai_na_caixinha_com_os_textos_dos_vaos(vieram, ficam):
    assert edicao_video.escolhas_certas({edicao_video.NA_CAIXINHA: vieram}).get(edicao_video.NA_CAIXINHA) == ficam
    assert caixinha.que_enchem({"vantagem": "Três cores", "nome": "Kit"}) == ["Três cores", "Kit"]
    assert caixinha.que_enchem({"vantagem": "", "nome": "Kit"}) == ["Kit"]


# --- Na edição inteira ---

def _edicao(monkeypatch, tmp_path, entra=True, sai=True):
    """O editar_para_postar com a IA, a caixinha e o Editor 2 falsos; devolve o que o Editor 2 recebeu em cada edição."""
    recebidos = []

    def entrou(_video, textos, _nome):
        if entra:
            caixinha._sem_o_titulo(textos, LUGAR, 12.0)
        return entra

    def com_a_caixinha(_video, titulo, destino):
        assert titulo == LUGAR
        if sai:
            open(destino, "wb").close()
        return "" if sai else estilos_da_edicao.SEM_O_DESENHO

    def editar_2(video, _foto, _destino, _comeco, _meio, fim, lugar, *_resto, escolhas=None, **_mais):
        recebidos.append((os.path.basename(video), os.path.exists(video), lugar, escolhas.get(edicao_video.NA_CAIXINHA)))
        return "", {"textos": [fim], "original": 12.0}
    monkeypatch.setattr(caixinha, "entra", entrou)
    monkeypatch.setattr(estilos_da_edicao, "com_a_caixinha", com_a_caixinha)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *_a, **_k: _textos(chamada="Garanta o seu"))
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *_a, **_k: pytest.fail("a caixinha já foi conferida") if entra else ({}, 0, 0))
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda _video, quantas=1, **_: [("calma", "/m/musica_calma.m4a")])
    monkeypatch.setattr(edicao_video, "capa_ligada", lambda: False)
    monkeypatch.setattr(videos, "duracao", lambda _video, timeout=30: 12.0)
    bruto = tmp_path / "bruto.mp4"
    bruto.write_bytes(b"v")
    return recebidos, str(bruto), str(tmp_path / "pronto.mp4")


def test_a_edicao_normal_vai_por_cima_da_caixinha_e_o_editar_a_refaz(monkeypatch, tmp_path):
    recebidos, bruto, destino = _edicao(monkeypatch, tmp_path)
    anotado = {}
    assert edicao_video.editar_para_postar(bruto, b"foto", destino, "Gloss", anotar=anotado)[0] == ""
    assert recebidos == [("pronto.mp4.caixinha.mp4", True, "alto", ["Gloss"])] and not os.path.exists(destino + ".caixinha.mp4")
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert edicao_video.refazer_para_postar(bruto, b"foto", destino, guardado, lado=edicao_video.MINIATURA_A_ESQUERDA)[0] == ""
    assert recebidos[1:] == recebidos[:1] and not os.path.exists(destino + ".caixinha.mp4")
    # O corpo pronto já a traz: nada é desenhado de novo.
    assert edicao_video.refazer_para_postar(bruto, b"foto", destino, dict(guardado, da_skill=True))[0] == ""
    assert recebidos[2][0] == "bruto.mp4"


def test_o_estilo_ja_traz_os_textos_e_nada_mais_enche_a_caixinha(monkeypatch, tmp_path):
    recebidos, bruto, destino = _edicao(monkeypatch, tmp_path)
    monkeypatch.setattr(estilos_da_edicao, "com_a_caixinha", lambda *_a: pytest.fail("o corpo do estilo já a traz"))
    corpo = tmp_path / "corpo.mp4"
    corpo.write_bytes(b"v")
    monkeypatch.setattr(edicao_video, "_corpo_do_estilo", lambda *_a, **_k: (str(corpo), "Zoeira", {}))
    anotado = {}
    assert edicao_video.editar_para_postar(bruto, b"foto", destino, "Gloss", estilo=estilos_da_edicao.ZOEIRA, anotar=anotado)[0] == ""
    assert recebidos == [("corpo.mp4", True, "alto", [])] and anotado["refazer"]["escolhas"][edicao_video.NA_CAIXINHA] == []


def test_a_caixinha_que_nao_sai_deixa_o_titulo_dele_sem_nada_nosso_por_cima(monkeypatch, tmp_path):
    recebidos, bruto, destino = _edicao(monkeypatch, tmp_path, sai=False)
    anotado = {}
    assert edicao_video.editar_para_postar(bruto, b"foto", destino, "Gloss", anotar=anotado)[0] == ""
    assert recebidos == [("bruto.mp4", True, edicao_video.SEM_LUGAR, None)] and _no_registro() == (caixinha.NAO_SAIU, estilos_da_edicao.SEM_O_DESENHO)
    # O rascunho que foi com ela e, no Editar, não consegue a caixinha: fica como estava.
    com_ela = dict(anotado["refazer"], escolhas=dict(anotado["refazer"]["escolhas"], **{edicao_video.NA_CAIXINHA: ["Gloss"]}))
    assert edicao_video.refazer_para_postar(bruto, b"foto", destino, com_ela) == (edicao_video.SEM_A_CAIXINHA, "")


def test_sem_o_titulo_nada_muda(monkeypatch, tmp_path):
    recebidos, bruto, destino = _edicao(monkeypatch, tmp_path, entra=False)
    monkeypatch.setattr(estilos_da_edicao, "com_a_caixinha", lambda *_a: pytest.fail("não era para desenhar"))
    assert edicao_video.editar_para_postar(bruto, b"foto", destino, "Gloss")[0] == ""
    assert recebidos[0][0] == "bruto.mp4" and recebidos[0][3] is None


@pytest.mark.parametrize("como", [{"corpo_da_skill": "corpo.mp4"}, {"da_foto": True}, {"avisos": True},
                                  {"escolhas": {"miniatura": edicao_video.SEM_MINIATURA}}])
def test_quem_nao_leva_a_caixinha(monkeypatch, tmp_path, como):
    recebidos, bruto, destino = _edicao(monkeypatch, tmp_path)
    monkeypatch.setattr(caixinha, "entra", lambda *_a: pytest.fail("não era para olhar"))
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *_a, **_k: ({}, 0, 0))
    if "corpo_da_skill" in como:
        como = {"corpo_da_skill": bruto}
    assert edicao_video.editar_para_postar(bruto, b"foto", destino, "Gloss", **como)[0] == ""

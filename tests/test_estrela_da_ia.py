"""A estrela que a ferramenta de IA do Google deixa no canto do vídeo (estrela_da_ia.py): só a desenhada aqui."""
import shutil
import subprocess

import pytest

import assistente_shopee_video as asv
import estrela_da_ia
import videos
from conftest import consultar

np = pytest.importorskip("numpy")
cv2 = pytest.importorskip("cv2")
SEM_FFMPEG = shutil.which("ffmpeg") is None


def _cena(quantos=14, altura=640, largura=360, anda=6):
    """Os quadros de uma câmera que passeia por uma textura, em cinza."""
    sorteio = np.random.default_rng(3)
    fundo = cv2.GaussianBlur(sorteio.normal(0, 1, (altura + 200, largura + 200)).astype(np.float32), (0, 0), 5)
    fundo = (fundo - fundo.min()) / (fundo.max() - fundo.min()) * 150 + 50
    fundo += cv2.GaussianBlur(sorteio.normal(0, 1, fundo.shape).astype(np.float32), (0, 0), 1.2) * 10
    return np.stack([fundo[k * anda:k * anda + altura, k * anda:k * anda + largura] for k in range(quantos)]).clip(0, 255)


def _com(quadros, forma, x=0.833, y=0.906, alfa=0.4, anda=0):
    """Os quadros com a forma, meio transparente, por cima do canto: parada, ou andando com a câmera."""
    quadros, lado = quadros.copy(), forma.shape[0]
    for k, quadro in enumerate(quadros):
        esquerda, topo = round(quadro.shape[1] * x - lado / 2) - k * anda, round(quadro.shape[0] * y - lado / 2) - k * anda
        ali = quadro[topo:topo + lado, esquerda:esquerda + lado]
        ali += (255 - ali) * alfa * forma
    return quadros


def _outras_formas(lado=25):
    y, x = np.mgrid[0:lado, 0:lado] - lado // 2
    mais = np.zeros((lado, lado), np.float32)
    mais[9:16, :] = mais[:, 9:16] = 1
    cinco = np.zeros((lado * 8, lado * 8), np.uint8)
    pontas = [(lado * 4 * (1 + (1 if k % 2 == 0 else 0.5) * f(np.radians(k * 36 - 90)))) for k in range(10) for f in (np.cos, np.sin)]
    cv2.fillPoly(cinco, [np.int32(pontas).reshape(-1, 2)], 255)
    return {"losango": (abs(x) + abs(y) <= lado // 2).astype(np.float32), "círculo": (x ** 2 + y ** 2 <= (lado // 2) ** 2).astype(np.float32),
            "mais": mais, "cinco pontas": cv2.resize(cinco, (lado, lado), interpolation=cv2.INTER_AREA).astype(np.float32) / 255}


@pytest.mark.parametrize("lado, x, y", [(25, 0.833, 0.906), (13, 0.93, 0.96), (33, 0.8, 0.88)])
def test_a_estrela_parada_no_canto_e_achada_em_qualquer_tamanho(lado, x, y):
    # O colar e a caixa térmica: a mesma estrela, com 8% e com 4% da largura da tela.
    achada = estrela_da_ia.achar(_com(_cena(), estrela_da_ia.desenho(lado), x, y))
    assert achada["tem"] is True and achada["lugar"][:2] == pytest.approx([x, y], abs=0.015)


def test_no_lugar_em_que_a_ferramenta_a_desenha_a_nota_menor_ja_basta(monkeypatch):
    # O ralador de 01/01/2027: a estrela à vista, no ponto exato da ferramenta, com a nota logo abaixo do corte.
    fraca = _com(_cena(), estrela_da_ia.desenho(13), 0.932, 0.962)
    fora = _com(_cena(), estrela_da_ia.desenho(13), 0.8, 0.962)
    monkeypatch.setattr(estrela_da_ia, "NOTA_MINIMA", 1.01)
    assert estrela_da_ia.achar(fraca)["tem"] is True
    assert estrela_da_ia.achar(fora)["tem"] is False
    monkeypatch.setattr(estrela_da_ia, "LUGAR_DELA", (0.5, 0.5))
    assert estrela_da_ia.achar(fraca)["tem"] is False


def test_o_que_nao_e_a_estrela_nao_conta():
    cena = _cena()
    assert estrela_da_ia.achar(cena)["tem"] is False
    # O brilho e a estampa do produto andam com a câmera.
    assert estrela_da_ia.achar(_com(cena, estrela_da_ia.desenho(25), 0.93, 0.95, anda=4))["tem"] is False
    for nome, forma in _outras_formas().items():
        assert estrela_da_ia.achar(_com(cena, forma))["tem"] is False, nome
    # Um quadro pequeno demais para o canto não quebra.
    assert estrela_da_ia.achar(cena[:, :40, :40])["tem"] is False


@pytest.mark.skipif(SEM_FFMPEG, reason="sem o ffmpeg")
def test_o_video_com_a_estrela_e_medido_uma_vez_so(monkeypatch, tmp_path):
    monkeypatch.setattr(estrela_da_ia, "LIGADO", True)
    medidas, medir = [], estrela_da_ia._medir
    monkeypatch.setattr(estrela_da_ia, "_medir", lambda video: medidas.append(video) or medir(video))

    def gravar(nome, quadros):
        caminho = str(tmp_path / nome)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "360x640", "-r", "4", "-i", "-",
                        "-pix_fmt", "yuv420p", caminho], input=quadros.astype(np.uint8).tobytes(), check=True)
        return caminho
    com, sem = gravar("com.mp4", _com(_cena(), estrela_da_ia.desenho(25))), gravar("sem.mp4", _cena())
    assert [estrela_da_ia.no_video(video) for video in (com, sem, com, sem)] == [True, False, True, False]
    assert medidas == [com, sem]
    # Sem o arquivo, com o que não é vídeo ou desligada, não.
    lixo = tmp_path / "lixo.mp4"
    lixo.write_bytes(b"nada")
    assert not estrela_da_ia.no_video(str(tmp_path / "nenhum.mp4")) and not estrela_da_ia.no_video(str(lixo))
    monkeypatch.setattr(estrela_da_ia, "LIGADO", False)
    assert not estrela_da_ia.no_video(com)


def test_a_estrela_liga_o_rotulo_de_ia_mesmo_com_a_ia_vendo_filmado(monkeypatch, tmp_path):
    # O colar de 28/12/2026: a IA disse que não era feito por IA, e a estrela estava no canto o vídeo todo.
    video = tmp_path / "v.mp4"
    video.write_bytes(b"sem a marca no arquivo")
    monkeypatch.setattr(estrela_da_ia, "no_video", lambda caminho: caminho == str(video))
    textos = asv.com_a_marca_de_ia({"feito_por_ia": False, "sinal_ia": ""}, str(video))
    assert textos == {"feito_por_ia": True, "sinal_ia": asv.SINAL_DA_ESTRELA}
    assert consultar("SELECT resultado FROM registro_processos WHERE processo = ?", asv.PROCESSO_DO_FEITO_POR_IA) == ("pela estrela na imagem",)
    # Com a marca no arquivo, ela já basta, e a imagem nem é medida.
    monkeypatch.setattr(videos, "marca_de_ia", lambda _caminho: True)
    monkeypatch.setattr(estrela_da_ia, "no_video", lambda _caminho: pytest.fail("mediu à toa"))
    assert asv.com_a_marca_de_ia({"feito_por_ia": False}, str(video))["sinal_ia"] == asv.SINAL_DO_ARQUIVO

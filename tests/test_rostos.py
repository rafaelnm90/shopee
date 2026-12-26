"""O rosto na tela, medido no servidor (rostos.py): só o desenhado aqui, de ninguém."""
import shutil
import subprocess

import pytest

import edicao_video
import rostos

SEM_FFMPEG = shutil.which("ffmpeg") is None


def _rosto_desenhado(lado=260, centro=(342, 300)):
    """A tela de 720x1280 com um rosto desenhado: a cabeça, os olhos, o nariz e a boca, com as sombras que os detectores procuram."""
    from PIL import Image, ImageDraw, ImageFilter
    pele, (cx, cy), u = (214, 162, 130), centro, lado / 100
    imagem = Image.new("RGB", (720, 1280), (150, 156, 160))
    desenho = ImageDraw.Draw(imagem)

    def tom(vezes):
        return tuple(min(255, int(valor * vezes)) for valor in pele)

    def oval(x, y, rx, ry, cor):
        desenho.ellipse((cx + (x - rx) * u, cy + (y - ry) * u, cx + (x + rx) * u, cy + (y + ry) * u), fill=cor)
    oval(0, -10, 51, 62, (60, 44, 38))
    desenho.rectangle((cx - 20 * u, cy + 45 * u, cx + 20 * u, cy + 90 * u), fill=tom(0.8))
    oval(0, 6, 43, 54, tom(1))
    oval(0, -24, 32, 13, tom(1.16))
    for lado_do_rosto in (-1, 1):
        x = lado_do_rosto * 19.7
        oval(x, -3.8, 14.6, 6.2, tom(0.61))
        oval(x, -11.8, 13.1, 2.6, (76, 54, 46))
        oval(x, -3.3, 6.5, 3.2, (205, 196, 188))
        oval(x, -3.3, 3.6, 3.4, (48, 34, 30))
        oval(lado_do_rosto * 22, 18.2, 11, 9, tom(1.21))
    oval(0, 4.2, 4.5, 17, tom(1.14))
    oval(0, 20.2, 8, 3.4, tom(0.72))
    oval(0, 39.2, 11.7, 4.6, (150, 78, 74))
    oval(0, 48.2, 10, 2.6, tom(0.84))
    return imagem.filter(ImageFilter.GaussianBlur(lado / 80))


def _video(tmp_path, imagens, nome="v.mp4"):
    """Um vídeo com cada imagem por 1 segundo."""
    for n, imagem in enumerate(imagens):
        imagem.save(tmp_path / f"{nome}_{n}.png")
    destino = tmp_path / nome
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", str(tmp_path / f"{nome}_%d.png"), "-r", "10",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(destino)], check=True)
    return str(destino)


@pytest.mark.skipif(SEM_FFMPEG, reason="precisa do ffmpeg")
def test_o_rosto_de_quem_aparece_e_medido_no_lugar_dele(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    from PIL import Image
    monkeypatch.setattr(rostos, "LIGADO", True)
    sem_ninguem = Image.new("RGB", (720, 1280), (150, 156, 160))
    video = _video(tmp_path, [_rosto_desenhado(), _rosto_desenhado(200, (400, 330)), sem_ninguem, sem_ninguem, sem_ninguem, sem_ninguem])
    achados = rostos.do_video(video)
    assert achados and all(segundo < 2.2 for segundo, *_caixa in achados)
    segundo, x1, y1, x2, y2 = achados[0]
    # A caixa pega os olhos, o nariz e a boca do rosto desenhado em (342, 300).
    assert segundo < 1 and x1 < 292 and x2 > 392 and y1 < 280 and y2 > 400
    # O texto do alto por cima da boca cobre o rosto; o que fica embaixo dele, ou noutra hora, não.
    lugares = [(0.3, 1.5, (68, 380, 445, 480)), (0.3, 1.5, (68, 700, 445, 780)), (3.5, 5.0, (68, 380, 445, 480))]
    assert rostos.cobertos(achados, lugares) == [True, False, False]
    # O mesmo arquivo é medido uma vez só.
    monkeypatch.setattr(rostos, "_medir", lambda video: pytest.fail("mediu de novo"))
    assert rostos.do_video(video) is achados


@pytest.mark.skipif(SEM_FFMPEG, reason="precisa do ffmpeg")
def test_sem_ninguem_no_video_nao_ha_rosto(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    from PIL import Image, ImageDraw
    monkeypatch.setattr(rostos, "LIGADO", True)
    caixa = Image.new("RGB", (720, 1280), (235, 235, 235))
    ImageDraw.Draw(caixa).rectangle((200, 400, 520, 900), fill=(40, 90, 160))
    assert rostos.do_video(_video(tmp_path, [caixa] * 3)) == []


def test_o_que_so_um_quadro_ve_nao_conta():
    achado = (1.25, 280, 70, 405, 195)
    assert rostos._confirmados([achado]) == []
    assert rostos._confirmados([achado, (1.25, 500, 700, 560, 760)]) == []                  # no mesmo quadro, não confirma
    assert rostos._confirmados([achado, (1.75, 284, 74, 409, 199)]) == [achado, (1.75, 284, 74, 409, 199)]
    assert rostos._confirmados([achado, (3.75, 284, 74, 409, 199)]) == []                   # longe demais no tempo
    assert rostos._confirmados([achado, (1.75, 284, 900, 409, 1025)]) == []                 # e no lugar


def test_encostar_na_beira_do_rosto_ainda_nao_e_cobrir():
    rosto = [(2.0, 280, 70, 400, 190)]
    assert rostos.cobertos(rosto, [(1.0, 3.0, (68, 185, 445, 260)), (1.0, 3.0, (68, 150, 445, 260))]) == [False, True]
    assert rostos.alturas([(0.25, 280, 70, 400, 190), (5.75, 280, 70, 400, 190)], 6.0) == [(0.0, 0.75, 70, 190), (5.25, 6.0, 70, 190)]
    # Sem o vídeo ou com a medida que falha, nenhum rosto: a edição segue com a resposta da IA.
    assert rostos.do_video("nao_existe.mp4") == []


def _conferir(monkeypatch, da_ia, medidos):
    import json
    textos = {"nome": "Vestido", "gancho": "Achei o vestido", "vantagem": "Tecido fluido", "chamada": "Garanta o seu", "manchetes": "vidro",
              "lugares": ["alto_esquerda"], "lugares_nos_momentos": [[0.3, 3.3, ["alto_esquerda"]], [4.3, 7.3, ["alto_esquerda"]],
                                                                     [8.3, 11.3, ["alto_esquerda"]]]}
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, *a, **k: 12.0)
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda *a: b"f")
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pedido, imagens: json.dumps({"cobre": da_ia}) if da_ia else "")
    monkeypatch.setattr(rostos, "do_video", lambda video: medidos)
    resposta = edicao_video.conferir_o_alto("v.mp4", textos)
    return resposta, [bool(momento[2]) for momento in textos["lugares_nos_momentos"]], edicao_video.resultado_do_alto(*resposta)


def test_o_texto_nao_vai_em_cima_do_rosto_mesmo_com_a_ia_dizendo_que_esta_livre(monkeypatch):
    # 26/12/2026: num vestido longo, "Tecido fluido e caimento elegante" e a chamada vermelha ficaram em cima da boca da moça, e a IA
    # tinha dito que o alto estava livre nos três momentos.
    na_boca = [(segundo, 280, 70, 405, 195) for segundo in (4.75, 5.25, 8.75, 9.25)]
    (conferidos, livres, discordou), entram, (resultado, detalhe) = _conferir(monkeypatch, [False] * 3, na_boca)
    assert (conferidos, livres) == (3, 1) and entram == [True, False, False] and discordou["rosto"] == 2
    assert resultado == edicao_video.ALTO_LIVRE_EM_PARTE and detalhe.endswith("2 com um rosto que só a medida viu")
    # Sem a resposta da IA, a medida sozinha já tira os textos de cima do rosto; os outros ficam como estavam.
    (conferidos, livres, discordou), entram, (resultado, detalhe) = _conferir(monkeypatch, None, na_boca)
    assert livres is None and entram == [True, False, False] and discordou["motivo"] == edicao_video.ALTO_SEM_A_IA
    assert resultado == edicao_video.ALTO_SEM_RESPOSTA and "2 com um rosto" in detalhe
    # Sem rosto medido, vale a resposta dela, como antes.
    resposta, entram, _registro = _conferir(monkeypatch, [False, True, False], [])
    assert resposta == (3, 2, {"livre": 1, "ocupado": 0}) and entram == [True, False, True]


def test_o_texto_do_estilo_foge_do_rosto_medido(monkeypatch):
    import estilos_da_edicao as ee
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: {"musica": True, "produto": [], "rostos": []})
    monkeypatch.setattr(ee, "textos_dos_momentos", lambda *a, **k: [])
    monkeypatch.setattr(ee, "cortes_do_video", lambda *a, **k: [])
    monkeypatch.setattr(rostos, "do_video", lambda video: [(2.25, 280, 400, 400, 520)])
    marcas = ee.marcas_da_ia("v.mp4", ee.ZOEIRA, "Vestido", [], 9.0)
    assert marcas["rostos"] == [(1.75, 2.75, 400, 520)]

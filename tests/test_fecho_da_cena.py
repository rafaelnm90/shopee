"""
O fecho dos vídeos que o servidor edita sozinho (cena_da_frase.fazer_o_fecho): a cena do começo de trás para a frente, por cima do
último quadro, com a chamada na letra dela, e a música que segue. Do vídeo que o Rafael preferiu em 25/12/2026, 0h29.
"""
import subprocess

import pytest

import cena_da_frase
import db
import edicao_video
import olhar_critico
import videos
from test_cena_da_frase import CENA, FRASE, SEM_FFMPEG, _com_musica, _comando, _de_mentira, _no_tempo, _quadro
from test_cena_da_frase import banco as banco_da_cena

banco = banco_da_cena
FECHO = {"video": "fecho.mp4", "som": "fecho.wav", "segundos": 2.0, "antes": 0.5, "cena": "cortina"}


def _registros(processo=cena_da_frase.PROCESSO_DO_FECHO):
    with db.conexao() as con:
        return con.execute("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid", (processo,)).fetchall()


def test_cada_fecho_comeca_no_ultimo_quadro_tapa_a_tela_e_deixa_a_chamada(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from PIL import Image

    import desenho_da_cena
    caminho = tmp_path / "quadro.png"
    caminho.write_bytes(_quadro())
    inteiro = numpy.asarray(Image.open(caminho).convert("RGB")).astype(int)
    for nome in cena_da_frase.CENAS:
        cena_que_fecha, fecha, duracao = cena_da_frase.tempos_do_fecho(nome)
        assert abs(duracao * 30 - round(duracao * 30)) < 0.05 and duracao >= fecha + 1.5, nome
        cena = desenho_da_cena.Cena({"quadro": str(caminho), "cena": cena_que_fecha, "cor": [120, 24, 48], "fecho": True,
                                     "frase": cena_da_frase.FRASE_DO_FECHO, "revela": fecha, "duracao": duracao})
        # O 1º quadro é o último do vídeo, sem a frase: um emenda no outro.
        assert numpy.abs(_no_tempo(cena, 0.0) - inteiro).mean() < 6, nome
        ultimo = _no_tempo(cena, duracao - 1 / 30)
        assert ultimo[1100:1240, 40:680].mean() < 0.62 * inteiro[1100:1240, 40:680].mean(), nome
        r, g, b = (ultimo[200:660, 60:660, k] for k in range(3))
        dourado = (r > 215) & (g > 180) & (r - b > 45)
        assert dourado.mean() > 0.012, nome
        # A chamada fica embaixo da miniatura, que segue na tela, e acima da seta.
        linhas = numpy.nonzero(dourado.any(axis=1))[0] + 200
        letras = numpy.nonzero(((ultimo > 225).all(axis=2))[230:330, 480:660])[0]
        assert linhas.max() < 690 and len(letras) == 0, (nome, linhas.min(), linhas.max())


def test_sem_saber_do_produto_no_fim_o_holofote_da_lugar_a_luz():
    assert cena_da_frase.tempos_do_fecho(cena_da_frase.HOLOFOTE) == cena_da_frase.tempos_do_fecho(cena_da_frase.LUZ)
    assert cena_da_frase.tempos_do_fecho(cena_da_frase.ZIPER)[0] == cena_da_frase.ZIPER


def test_o_ziper_corre_de_volta_com_o_puxador_para_o_outro_lado(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    import desenho_da_cena
    caminho, graus = tmp_path / "quadro.png", []
    caminho.write_bytes(_quadro())
    _cena, fecha, duracao = cena_da_frase.tempos_do_fecho("ziper")
    plano = {"quadro": str(caminho), "cena": "ziper", "cor": [40, 60, 170], "frase": cena_da_frase.FRASE_DO_FECHO, "revela": fecha,
             "duracao": duracao}
    desenho_da_cena._o_cursor.cache_clear()
    original = desenho_da_cena._o_cursor
    monkeypatch.setattr(desenho_da_cena, "_o_cursor", lambda inclinado: graus.append(inclinado) or original(inclinado))
    desenho_da_cena.Cena(dict(plano, fecho=True)).no_tempo(fecha * 0.75)
    desenho_da_cena.Cena(dict(plano, revela=1.45, duracao=2.5)).no_tempo(1.45 + 0.25)
    assert graus[0] > 10 and graus[1] < -10


def test_o_fecho_vai_depois_do_video_com_a_seta_e_a_miniatura_por_cima():
    com_o_fecho = dict(CENA, desde_a_foto=True, fecho=FECHO)
    comando, filtro = _comando(cena=com_o_fecho, corpo=10.0)
    assert "[cena][so_o_corpo][fecho]concat=n=3:v=1:a=0[corpo]" in filtro
    entradas = [comando[i + 1] for i, x in enumerate(comando) if x == "-i"]
    assert entradas[-2:] == ["fecho.mp4", "fecho.wav"] and f"[{len(entradas) - 2}:v]" in filtro and f"[{len(entradas) - 1}:a]" in filtro
    # O som dele entra meio segundo antes do fim do vídeo (a foto, 1,5 s, a cena, 2 s, e os 10 s dele), e o do vídeo não estala.
    assert "adelay=13000|13000[do_fecho]" in filtro and "[sem_o_fecho][do_fecho]amix=inputs=2" in filtro and filtro.count("[a]") == 1
    assert "atrim=0:10.000,afade=t=out:st=9.970:d=0.03" in filtro
    # No vídeo mudo, a nossa música toca do começo ao fim, e o fecho só põe o som dele.
    _c, filtro = _comando(cena=dict(CENA, fecho=dict(FECHO, antes=0.0)), com_audio=False, musica="musica_calma.m4a", total=15.5, corpo=10.0)
    assert "adelay=13500|13500[do_fecho]" in filtro and "atrim=0:15.500" in filtro
    # O que ficou sem o som dele vai só com a imagem; sem o fecho, nada muda.
    _c, filtro = _comando(cena=dict(CENA, fecho=dict(FECHO, som=None)), corpo=10.0)
    assert "do_fecho" not in filtro and "[fecho]concat=n=3" in filtro
    _c, filtro = _comando(cena=CENA, corpo=10.0)
    assert "fecho" not in filtro and "atrim=0:10.000" not in filtro


@SEM_FFMPEG
def test_a_musica_do_video_segue_pelo_fecho_no_compasso(tmp_path):
    # A música tem uma volta de 4 s: a continuação começa num ponto igual ao do fim do vídeo (16 s).
    de, parecido, antes = videos.continuacao_da_musica(_com_musica(tmp_path / "a.mp4"), 2.6)
    assert parecido > 0.9 and min(de % 4, 4 - de % 4) < 0.03 and antes < 0.3
    # Sem trecho parecido, do começo dela; a que já acabou, e o vídeo que não dá para medir, ficam sem.
    sem = videos.continuacao_da_musica(_com_musica(tmp_path / "b.mp4", voltas=2, parecida=False), 2.6)
    assert sem[0] == 0.0 and sem[1] < videos.SEMELHANCA_DA_EMENDA
    quieto = str(tmp_path / "c.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "a.mp4"), "-af", "afade=t=out:st=13:d=1", "-c:v", "copy", quieto],
                   check=True)
    assert videos.continuacao_da_musica(quieto, 2.6) is None
    assert videos.continuacao_da_musica(str(tmp_path / "nao_ha.mp4"), 2.6) is None
    # A que some no último meio segundo segue do ponto em que ainda estava cheia, e o fecho entra antes por ela.
    some = str(tmp_path / "d.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "a.mp4"), "-af", "afade=t=out:st=15.4:d=0.6", "-c:v", "copy", some],
                   check=True)
    de, parecido, antes = videos.continuacao_da_musica(some, 2.6)
    assert 0.2 <= antes <= 0.6 and parecido > 0.9 and min((de + antes) % 4, 4 - (de + antes) % 4) < 0.08


@SEM_FFMPEG
def test_o_video_acaba_com_o_fecho_e_a_musica_nao_para(tmp_path):
    pytest.importorskip("cv2")
    video, destino = _com_musica(tmp_path / "v.mp4", voltas=2), str(tmp_path / "d.mp4")
    textos = {"gancho": FRASE, "tem_musica": True}
    cena = edicao_video._a_cena_da_frase(video, textos, "", (120, 24, 48), str(tmp_path), qual="cortina", da_foto=1.5)
    edicao_video._por_o_fecho(cena, video, video, textos, (120, 24, 48), str(tmp_path), segundos=1.5)
    fecho = cena["fecho"]
    assert fecho["cena"] == "cortina" and videos.duracao(fecho["video"]) == pytest.approx(fecho["segundos"], abs=0.05)
    assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5, cena=cena) == ""
    assert videos.duracao(destino) == pytest.approx(1.5 + cena["segundos"] + 8 + fecho["segundos"], abs=0.2)
    niveis = videos.som_por_janela(destino, 0.25)
    fim_do_video = round((1.5 + cena["segundos"] + 8) / 0.25)
    assert min(niveis[fim_do_video - 4:fim_do_video + 4]) > -35             # nenhum buraco onde um emenda no outro
    # O fecho é de propósito: a conferência do pronto não o toma por defeito.
    achados = olhar_critico.defeitos(destino, video, 1.5 + cena["segundos"], fecho["segundos"])
    assert not {olhar_critico.PRETO, olhar_critico.PARADO, olhar_critico.DURACAO} & set(achados)


@SEM_FFMPEG
def test_o_ultimo_quadro_e_o_do_fim_mesmo_com_o_som_mais_comprido(tmp_path):
    import io

    from PIL import Image
    video = str(tmp_path / "v.mp4")
    # A tela muda de cor no fim, e o som passa 1 s da imagem.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:size=360x640:rate=30:duration=2", "-f", "lavfi", "-i",
                    "color=c=blue:size=360x640:rate=30:duration=0.4", "-f", "lavfi", "-i", "sine=frequency=440:duration=3.4",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p", video], check=True)
    r, _g, b = Image.open(io.BytesIO(videos.quadro_na_tela(video, None))).convert("RGB").getpixel((360, 640))
    assert b > 200 and r < 60
    r, _g, b = Image.open(io.BytesIO(videos.quadro_na_tela(video, 0))).convert("RGB").getpixel((360, 640))
    assert r > 200 and b < 60 and videos.quadro_na_tela(str(tmp_path / "nao_ha.mp4"), None) is None


def test_a_musica_do_fecho_e_a_que_ja_toca(monkeypatch):
    do_plano = {"som": {"musica": {"arquivo": "musica_calma.m4a", "de": 6.154, "ganho_db": -2.0}}}
    base = edicao_video._musica_do_fecho("v.mp4", {}, "", do_plano, 12.0)
    # A mesma música, do ponto em que o vídeo acaba, subindo no meio segundo em que a dele desce.
    assert base == {"arquivo": "musica_calma.m4a", "de": 6.154, "anda": 11.5, "ganho_db": -2.0, "antes": 0.5}
    monkeypatch.setattr(videos, "volume_do_som", lambda video: -22.0)
    monkeypatch.setattr(videos, "continuacao_da_musica", lambda som, depois: segue)
    segue = (4.2, 0.8, 0.25)
    assert edicao_video._musica_do_fecho("v.mp4", {"tem_musica": False}, "", None, 12.0) == {
        "arquivo": "v.mp4", "de": 4.2, "ganho_db": 6.0, "antes": 0.25}
    segue = None
    assert edicao_video._musica_do_fecho("v.mp4", {"tem_musica": True}, "", None, 12.0) is None
    # Com alguém falando, a dele sem a voz, a que já abriu a cena; sem ela, só o som do fecho.
    com_voz = {"tem_musica": True, "legendas": [(8.0, 11.8, "garanta o seu")]}
    assert edicao_video._musica_do_fecho("v.mp4", com_voz, "", None, 12.0) is None
    da_cena = {"arquivo": "a_musica_dele.wav", "de": 7.5, "ganho_db": 16.0, "ate_db": 6.0}
    assert edicao_video._musica_do_fecho("v.mp4", com_voz, "", None, 12.0, da_cena) == {
        "arquivo": "a_musica_dele.wav", "de": 0.0, "ganho_db": 16.0, "antes": 0.25}


def _pronta(monkeypatch, duracao=12.0):
    pedidos = []
    monkeypatch.setattr(videos, "duracao", lambda video, timeout=30: duracao)
    monkeypatch.setattr(videos, "quadro_na_tela", lambda video, segundos, timeout=60, do_arquivo=False: (video, segundos, do_arquivo))
    monkeypatch.setattr(edicao_video, "_musica_do_fecho", lambda *a: {"arquivo": "m"})
    monkeypatch.setattr(cena_da_frase, "fazer_o_fecho", lambda *a: pedidos.append(a) or dict(FECHO))
    return pedidos


def test_o_fecho_so_vai_com_a_cena_e_quando_cabe_na_shopee_video(monkeypatch, banco):
    pedidos = _pronta(monkeypatch)
    cena = dict(CENA, cena="cortina")
    edicao_video._por_o_fecho(cena, "v.mp4", "corpo.mp4", {}, (1, 2, 3), "pasta")
    assert cena["fecho"] == FECHO and pedidos == [(("corpo.mp4", None, True), "cortina", "pasta", (1, 2, 3), {"arquivo": "m"})]
    # No vídeo mudo, a nossa música já toca até o fim.
    edicao_video._por_o_fecho(dict(CENA, cena="cortina"), "v.mp4", "v.mp4", {}, None, "pasta", mudo=True)
    assert pedidos[-1][-1] is None
    # A foto, a cena, o vídeo e o fecho passam de 1 minuto.
    _pronta(monkeypatch, 55.5)
    comprida = dict(CENA, cena="cortina")
    edicao_video._por_o_fecho(comprida, "v.mp4", "v.mp4", {}, None, "pasta")
    edicao_video._por_o_fecho(None, "v.mp4", "v.mp4", {}, None, "pasta")
    monkeypatch.setattr(cena_da_frase, "FECHO_LIGADO", False)
    edicao_video._por_o_fecho(comprida, "v.mp4", "v.mp4", {}, None, "pasta")
    assert "fecho" not in comprida
    assert _registros() == [("a cortina que abre", "2.0 s", 1), ("a cortina que abre", "2.0 s", 1), ("sem o fecho", cena_da_frase.LONGO_DEMAIS, None)]


def test_o_fecho_que_nao_sai_nao_segura_o_video(monkeypatch, banco, tmp_path):
    fazer = cena_da_frase.fazer_o_fecho
    _pronta(monkeypatch)
    cena = dict(CENA, cena="cortina")
    # O último quadro preto (o vídeo que apaga no fim) fica como está.
    for falha, porque in ((lambda *a: 1 / 0, cena_da_frase.SEM_O_DESENHO), (lambda *a: fazer(None, *a[1:]), cena_da_frase.FIM_RUIM)):
        monkeypatch.setattr(cena_da_frase, "fazer_o_fecho", falha)
        edicao_video._por_o_fecho(cena, "v.mp4", "v.mp4", {}, None, str(tmp_path))
        assert "fecho" not in cena and _registros()[-1][:2] == ("sem o fecho", porque)


def test_o_editar_refaz_o_fecho_e_a_conferencia_sabe_o_tempo_dele(monkeypatch, tmp_path, banco):
    recebidos, anotado = _de_mentira(monkeypatch, None), {}
    monkeypatch.setattr(edicao_video, "_a_cena_da_frase", lambda *a, **k: dict(CENA, cena="cortina", frase=FRASE))
    _pronta(monkeypatch)
    destino = tmp_path / "r.mp4"
    destino.write_bytes(b"video")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", str(destino), "Vestido", anotar=anotado)[0] == ""
    assert recebidos[-1][3]["fecho"] == FECHO and anotado["refazer"]["fecho"] is True
    assert edicao_video.segundos_a_mais(str(destino)) == 3.5 and edicao_video.segundos_no_fim(str(destino)) == 2.0
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", str(destino), anotado["refazer"])[0] == ""
    assert recebidos[-1][3]["fecho"] == FECHO
    # O rascunho de antes do fecho sai como saiu.
    edicao_video.refazer_para_postar("v.mp4", b"foto", str(destino), {k: v for k, v in anotado["refazer"].items() if k != "fecho"})
    assert "fecho" not in recebidos[-1][3]


def test_a_conferencia_desconta_o_fecho(monkeypatch):
    def medido(video, espera=180):
        return {"preto": [(16.0, 18.0)] if video == "pronto.mp4" else [], "parado": 1.8 if video == "pronto.mp4" else 0.0, "pico": -6.0,
                "duracao": 18.0 if video == "pronto.mp4" else 12.0, "tamanho": videos.TELA_DO_ARQUIVO}
    monkeypatch.setattr(olhar_critico, "medir", medido)
    monkeypatch.setattr(videos, "mudo", lambda video: False)
    monkeypatch.setattr(olhar_critico, "comeco_mudo", lambda video: False)
    assert olhar_critico.defeitos("pronto.mp4", "v.mp4", 4.0, 2.0) == []
    assert olhar_critico.PRETO in olhar_critico.defeitos("pronto.mp4", "v.mp4", 4.0) and \
        olhar_critico.DURACAO in olhar_critico.defeitos("pronto.mp4", "v.mp4", 4.0)

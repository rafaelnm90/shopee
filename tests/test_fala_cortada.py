"""A frase que o vídeo de origem corta no meio de uma palavra sai da fala (fala_cortada; o vídeo da piscina, 27/12/2026)."""
import shutil
import subprocess

import pytest

import fala_cortada as fala
import registro_processos
import separacao_shopee_video as separacao
import videos
from conftest import inserir

np = pytest.importorskip("numpy")
SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
# A fala da piscina: a frase inteira acaba em 3,0 s, e a seguinte para no meio do "família". O reconhecimento ouve a palavra inteira.
PALAVRAS = [(0.2, 0.6, "Com"), (0.6, 1.0, "3"), (1.0, 1.5, "metros,"), (1.7, 2.3, "material"), (2.3, 3.0, "durável,"),
            (3.2, 3.4, "é"), (3.4, 3.8, "perfeita"), (3.8, 4.0, "pra"), (4.0, 4.4, "família.")]


@pytest.fixture(autouse=True)
def _banco(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(fala, "LIGADO", True)


def _voz(trechos, dura, some=0.0):
    """Uma voz de mentira: som alto nos trechos [(de, até)], quase calada fora deles; `some`: os segundos em que o fim vai sumindo."""
    t = np.arange(round(dura * fala.TAXA)) / fala.TAXA
    volume = np.full_like(t, 0.002)
    for de, ate in trechos:
        volume[(t >= de) & (t < ate)] = 0.3
    if some:
        volume *= np.clip((dura - t) / some, 0.0005, 1)
    return volume * np.sin(2 * np.pi * 180 * t)


FRASES = [(0.2, 1.5), (1.7, 3.0), (3.2, 4.2)]


def test_a_fala_que_para_no_meio_da_palavra_volta_ao_fim_da_frase_de_antes():
    som = _voz(FRASES, 4.2)
    assert fala.cortada_no_fim(som, PALAVRAS)
    para, ficam = fala.onde_para(som, PALAVRAS)
    assert 3.0 <= para <= 3.1 and [p[2] for p in PALAVRAS[:ficam]][-1] == "durável,"


@pytest.mark.parametrize("som, palavras", [
    (_voz(FRASES, 4.2, some=0.25), PALAVRAS),                                        # a última palavra some aos poucos: inteira
    (_voz(FRASES, 5.0), PALAVRAS),                                                   # acaba, e sobra silêncio... com o corte seco
    (_voz(FRASES, 4.2), PALAVRAS[:5]),                                               # o som alto do fim não é fala
    (_voz([(0.2, 1.0)], 1.0), PALAVRAS[:2]),                                         # quase nada foi dito
])
def test_a_fala_que_acaba_inteira_nao_conta_como_cortada(som, palavras):
    # O silêncio depois da fala só livra o vídeo quando ele é de verdade: o corte seco seguido de silêncio também é um corte.
    seco = som.size == round(5.0 * fala.TAXA)
    assert fala.cortada_no_fim(som, palavras) is seco


@pytest.mark.parametrize("trechos, palavras", [
    ([(0.2, 4.2)], PALAVRAS),                                                        # sem pausa nenhuma
    (FRASES, [(de, ate, palavra.rstrip(",.")) for de, ate, palavra in PALAVRAS]),    # a pausa não é fim de frase
    ([(0.2, 0.9), (1.1, 4.2)], PALAVRAS),                                            # a pausa fica longe do fim de frase ouvido... e cedo
])
def test_sem_a_pausa_certa_a_fala_fica_como_veio(trechos, palavras):
    assert fala.onde_para(_voz(trechos, 4.2), palavras) is None


def test_a_pausa_mais_longa_ganha_das_do_meio_das_palavras():
    # O fechar da boca do "p" e do "t" também cala o som, por menos tempo.
    som = _voz([(0.2, 1.5), (1.7, 3.0), (3.2, 3.45), (3.55, 4.2)], 4.2)
    assert 3.0 <= fala.onde_para(som, PALAVRAS)[0] <= 3.1


def _anotado():
    return registro_processos.sequencia("shopee_video", fala.PROCESSO, "2000-01-01 00:00:00")


def _video(tmp_path, monkeypatch, trechos=tuple(FRASES), palavras=tuple(PALAVRAS), dura=4.2, sem_musica=True):
    caminho = str(tmp_path / "v.mp4")
    som = (_voz(trechos, dura) * 32767).astype(np.int16).tobytes()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(fala.TAXA), "-ac", "1", "-i", "-", "-f", "lavfi", "-t",
                    str(dura), "-i", "color=c=gray:s=90x160:r=10", "-c:a", "aac", "-b:a", "160k", caminho], input=som, check=True)
    monkeypatch.setattr(videos, "_ouvir_as_palavras", lambda caminho, modelo: list(palavras))
    monkeypatch.setattr(separacao, "sem_musica", lambda video: sem_musica)
    return caminho


@SEM_FFMPEG
def test_o_video_vai_sem_a_frase_cortada_e_a_legenda_ja_sabe(tmp_path, monkeypatch):
    video, destino = _video(tmp_path, monkeypatch), str(tmp_path / "inteira.mp4")
    assert fala.para_postar(video, destino) == destino
    monkeypatch.setattr(videos, "_ouvir_as_palavras", lambda *a: pytest.fail("a fala que ficou já é conhecida"))
    assert [p[2] for p in videos.palavras_faladas(destino)] == ["Com", "3", "metros,", "material", "durável,"]
    volumes = fala._volumes(fala._som(destino))
    assert volumes[180:290].mean() > -20 and volumes[312:410].max() < -60 and abs(videos.duracao(destino) - 4.2) < 0.15
    assert fala.SAIU in _anotado()[-1]


@SEM_FFMPEG
def test_com_musica_ou_sem_a_pausa_o_video_segue_como_veio_e_o_registro_conta(tmp_path, monkeypatch):
    destino = str(tmp_path / "inteira.mp4")
    assert fala.para_postar(_video(tmp_path, monkeypatch, sem_musica=False), destino) == "" and fala.COM_MUSICA in _anotado()[-1]
    assert fala.para_postar(_video(tmp_path, monkeypatch, trechos=[(0.2, 4.2)]), destino) == "" and fala.SEM_A_PAUSA in _anotado()[-1]
    antes = len(_anotado())
    # O vídeo sem fala e o de fala inteira nem são anotados.
    assert fala.para_postar(_video(tmp_path, monkeypatch, palavras=()), destino) == ""
    monkeypatch.setattr(fala, "LIGADO", False)
    assert fala.para_postar(_video(tmp_path, monkeypatch), destino) == "" and len(_anotado()) == antes


# --- Na edição ---

def _sem_a_frase(monkeypatch):
    def refazer(video, destino):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"inteira")
        return destino
    monkeypatch.setattr(fala, "para_postar", refazer)


def test_no_modo_assistente_a_edicao_ja_comeca_sem_a_frase_cortada(monkeypatch, tmp_path):
    import assistente_shopee_video as assistente
    import edicao_video
    import narracao_shopee_video as narracao
    import postador_shopee_video as ps
    editados = []

    def editar(video, *_a, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        return "", edicao_video.COM_LEGENDAS, ""
    _sem_a_frase(monkeypatch)
    monkeypatch.setattr(ps, "baixar_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(narracao, "narrar_para_postar", lambda *_a, **_k: "")
    monkeypatch.setattr(separacao, "separar_para_postar", lambda *_a: "")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    original = tmp_path / "original.mp4"
    original.write_bytes(b"cortada")
    video, produtos = {"id": "viral:clone_1_1", "arquivo": str(original)}, [{"nome": "Piscina", "imagem": "https://cf.shopee.com.br/g"}]
    assert assistente._editar(video, produtos, str(tmp_path / "pronto.mp4"), narrar=True) == "" and editados == [b"inteira"]
    assert not (tmp_path / "pronto_fala_inteira.mp4").exists() and original.read_bytes() == b"cortada"


def test_no_rascunho_do_robo_o_editar_tambem_fica_sem_a_frase_cortada(monkeypatch, tmp_path):
    import db
    import robo_shopee_video as robo
    editados = []

    def editar(video, _foto, destino, *_a, anotar=None, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        anotar["refazer"] = {"textos": {}}
        return "", robo.edicao_video.COM_LEGENDAS, ""
    _sem_a_frase(monkeypatch)
    db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO, "edicao_ligada": True})
    monkeypatch.setattr(robo.ps, "anuncio_do_produto", lambda _video: {"foto": b"\xff\xd8\xfffoto", "nome": "Piscina", "preco": 9.9})
    monkeypatch.setattr(robo, "cupom_do_video", lambda *_a: "")
    monkeypatch.setattr(robo.narracao, "narrar_para_postar", lambda *_a: "")
    monkeypatch.setattr(robo.separacao, "separar_para_postar", lambda *_a: "")
    monkeypatch.setattr(robo.edicao_video, "editar_para_postar", editar)
    original, copia, edicao = tmp_path / "original.mp4", str(tmp_path / "copia.mp4"), {}
    original.write_bytes(b"cortada")
    robo.copiar_para_o_rascunho({"id": "viral:clone_1_1", "arquivo": str(original), "link": "https://s.shopee.com.br/x"}, "viral", copia,
                                edicao=edicao, narrar=True)
    assert editados == [b"inteira"]
    with open(edicao["guardado"]["original"], "rb") as arquivo:
        assert arquivo.read() == b"inteira"
    assert not (tmp_path / "copia_fala_inteira.mp4").exists() and original.exists()

"""
A separação da voz e da música (P367 1): a transformada de ida e volta, a separação em pedaços com bordas, a música
que abafa a fala, a mistura nova, a escolha dos vídeos das amostras e a legenda, sem o modelo de verdade.
"""
import os

import numpy as np

import separacao_shopee_video as sep


def test_a_transformada_vai_e_volta_sem_mudar_o_som():
    som = np.random.default_rng(1).standard_normal((2, sep.HOP * (sep.DIM_T - 1))).astype(np.float32) * 0.1
    espectro = sep.stft(som)
    assert espectro.shape == (2, sep.N_FFT // 2 + 1, sep.DIM_T)
    assert float(np.max(np.abs(sep.istft(espectro, som.shape[1]) - som))) < 1e-5


def test_a_separacao_em_pedacos_devolve_o_som_inteiro_no_tamanho_certo():
    # O modelo de mentira devolve a própria entrada: a "voz" é o som (corrigido pela COMPENSACAO), e o resto, o que
    # sobra. Vale para o som mais curto que um pedaço e para o que passa de vários.
    entradas = []

    def prever(entrada):
        entradas.append(entrada.shape)
        return entrada

    for segundos in (2.0, 13.5):
        t = np.arange(int(segundos * sep.TAXA)) / sep.TAXA
        tom = (0.2 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
        som = np.stack([tom, tom * 0.5])
        voz, resto = sep.separar(som, prever)
        assert voz.shape == som.shape and resto.shape == som.shape
        meio = slice(sep.TAXA // 2, -sep.TAXA // 2)
        assert np.allclose(voz[:, meio], som[:, meio] * sep.COMPENSACAO, atol=1e-3)
        assert np.allclose(voz + resto, som, atol=1e-6)
    assert set(entradas) == {(1, 4, sep.DIM_F, sep.DIM_T)} and len(entradas) >= 4


def test_a_musica_abafa_a_fala_perto_do_volume_dela():
    # O vídeo do gabinete de 06/12: a fala em -18,5 e a música em -19,9 (só 1,4 dB abaixo).
    assert sep.musica_abafa(-18.5, -19.9)
    assert not sep.musica_abafa(-16.0, -30.0) and not sep.musica_abafa(None, -20.0)


def test_a_mistura_nova_poe_a_fala_no_volume_das_musicas_e_a_musica_bem_baixa(monkeypatch, tmp_path):
    feitos = []

    class Feito:
        returncode = 0

    def rodar(comando, **kw):
        feitos.append(comando)
        open(comando[-1], "wb").close()
        return Feito()

    monkeypatch.setattr(sep.subprocess, "run", rodar)
    destino = str(tmp_path / "depois.mp4")
    assert sep.remisturar("video.mp4", ("voz.wav", "musica.wav", -18.5, -19.9), destino)
    filtros = feitos[0][feitos[0].index("-filter_complex") + 1]
    # A fala sobe 2,5 dB (de -18,5 a -16) e a música desce 10,1 dB (de -19,9 a -30); a imagem vai copiada.
    assert "[1:a]volume=2.5dB" in filtros and "[2:a]volume=-10.1dB" in filtros and "normalize=0" in filtros
    assert feitos[0][feitos[0].index("-c:v") + 1] == "copy"


def test_as_amostras_escolhem_videos_com_fala_e_a_musica_abafando(monkeypatch, tmp_path):
    arquivos = {nome: str(tmp_path / f"{nome}.mp4") for nome in ("curto", "mudo", "sem_fala", "baixa", "certo")}
    for caminho in arquivos.values():
        open(caminho, "wb").close()
    monkeypatch.setattr(sep.narracao, "_candidatos",
                        lambda: [(i, caminho, f"https://s.example/{i}", "") for i, caminho in enumerate(arquivos.values())])
    monkeypatch.setattr(sep.videos, "duracao", lambda arquivo: 3.0 if arquivo == arquivos["curto"] else 20.0)
    monkeypatch.setattr(sep.videos, "mudo", lambda arquivo: arquivo == arquivos["mudo"])
    monkeypatch.setattr(sep.videos, "palavras_faladas",
                        lambda arquivo: [] if arquivo == arquivos["sem_fala"] else ["palavra"] * 10)
    volumes = {arquivos["baixa"]: (-16.0, -30.0), arquivos["certo"]: (-18.5, -19.9)}
    monkeypatch.setattr(sep, "separar_o_video", lambda arquivo, pasta, prever: ("v.wav", "m.wav", *volumes[arquivo]))
    monkeypatch.setattr(sep.narracao, "_produto", lambda link: ("Gabinete", b"foto", "https://s.example/anuncio"))
    escolhidos = sep.escolher_videos(lambda entrada: entrada, str(tmp_path / "amostras"))
    assert [(arquivo, nome) for arquivo, _duracao, _separado, (nome, _link) in escolhidos] == [
        (arquivos["certo"], "Gabinete")]
    # A pasta do vídeo com a música baixa (o 2º olhado) sai; a do escolhido fica para a mistura.
    assert not os.path.exists(str(tmp_path / "amostras" / "video_2"))
    assert os.path.exists(str(tmp_path / "amostras" / "video_3"))


def test_a_legenda_da_amostra_diz_o_antes_e_o_depois():
    separado = ("v.wav", "m.wav", -18.5, -19.9)
    antes = sep.legenda_da_amostra(1, 3, "antes", separado, "Gabinete", "https://s.example/a")
    depois = sep.legenda_da_amostra(1, 3, "depois", separado, "Gabinete", "https://s.example/a")
    assert antes.startswith("🎚️ Amostra 1 de 3, ANTES") and "-18.5 LUFS" in antes and "-19.9 LUFS" in antes
    assert "DEPOIS" in depois and "-16 LUFS" in depois and "-30 LUFS" in depois and "Gabinete" in depois


def test_a_acao_desconhecida_mostra_a_ajuda():
    assert sep.main(["outra"]) == 2

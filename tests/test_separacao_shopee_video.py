"""
A separação da voz e da música (P367 1 e P371 1): a transformada de ida e volta, a separação em pedaços com bordas, a
música que abafa a fala, a mistura nova, a fala ou o canto pela IA, a separação nos vídeos que vão ao ar, a escolha dos
vídeos das amostras e a legenda, sem o modelo de verdade.
"""
import io
import os
import wave

import numpy as np
import pytest

import db
import separacao_shopee_video as sep


def _registros():
    with db.conexao() as conexao:
        if not conexao.execute("SELECT 1 FROM sqlite_master WHERE name = 'registro_processos'").fetchone():
            return []
        return conexao.execute("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY id",
                               (sep.PROCESSO_DA_SEPARACAO,)).fetchall()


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
    monkeypatch.setattr(sep.videos, "duracao", lambda arquivo: 20.0)
    monkeypatch.setattr(sep.narracao, "onde_o_fundo_sobe", lambda voz, duracao: [(3.3, 4.7)] if (voz, duracao) == ("voz.wav", 20.0) else 1 / 0)
    destino = str(tmp_path / "depois.mp4")
    assert sep.remisturar("video.mp4", ("voz.wav", "musica.wav", -18.5, -19.9), destino)
    filtros = feitos[0][feitos[0].index("-filter_complex") + 1]
    # E sobe onde a voz para, como na narração.
    sobe = sep.videos.volume_nos_trechos([(3.3, 4.7)], sep.narracao.SOBE_NAS_PAUSAS, sep.narracao.RAMPA_DA_PAUSA)
    assert f"[2:a]volume=-10.1dB,{sobe}[musica]" in filtros
    # A fala sobe 2,5 dB (de -18,5 a -16) e a música desce 10,1 dB (de -19,9 a -30); a imagem vai copiada.
    assert "[1:a]volume=2.5dB" in filtros and "[2:a]volume=-10.1dB" in filtros and "normalize=0" in filtros
    assert feitos[0][feitos[0].index("-c:v") + 1] == "copy"


def test_as_amostras_escolhem_videos_com_fala_e_a_musica_abafando(monkeypatch, tmp_path, capsys):
    nomes = ("curto", "mudo", "sem_fala", "baixa", "cantado", "certo")
    arquivos = {nome: str(tmp_path / f"{nome}.mp4") for nome in nomes}
    for caminho in arquivos.values():
        open(caminho, "wb").close()
    monkeypatch.setattr(sep.narracao, "_candidatos",
                        lambda: [(i, caminho, f"https://s.example/{i}", "") for i, caminho in enumerate(arquivos.values())])
    monkeypatch.setattr(sep.videos, "duracao", lambda arquivo: 3.0 if arquivo == arquivos["curto"] else 20.0)
    monkeypatch.setattr(sep.videos, "mudo", lambda arquivo: arquivo == arquivos["mudo"])
    monkeypatch.setattr(sep.videos, "palavras_faladas",
                        lambda arquivo: [] if arquivo == arquivos["sem_fala"] else ["palavra"] * 10)
    volumes = {arquivos["baixa"]: (-16.0, -30.0), arquivos["cantado"]: (-15.0, -16.0),
               arquivos["certo"]: (-18.5, -19.9)}
    monkeypatch.setattr(sep, "separar_o_video", lambda arquivo, pasta, prever: ("v.wav", "m.wav", *volumes[arquivo]))
    # O cantor da música cantando não entra nas amostras (pedido do Rafael, 10/12).
    perguntados = []

    def porque_nao_separar(arquivo):
        perguntados.append(arquivo)
        return sep.COM_CANTO if arquivo == arquivos["cantado"] else ""

    monkeypatch.setattr(sep, "porque_nao_separar", porque_nao_separar)
    monkeypatch.setattr(sep.narracao, "_produto", lambda link: ("Gabinete", b"foto", "https://s.example/anuncio"))
    escolhidos = sep.escolher_videos(lambda entrada: entrada, str(tmp_path / "amostras"))
    assert [(arquivo, nome) for arquivo, _duracao, _separado, (nome, _link) in escolhidos] == [
        (arquivos["certo"], "Gabinete")]
    # A IA só ouve os vídeos com a música abafando a fala, e o log público diz só os números e os porquês fixos.
    assert perguntados == [arquivos["cantado"], arquivos["certo"]]
    assert ("Vídeos olhados: 4; com a música abafando a fala: 2; 1 com o porquê \"alguém canta\"; com alguém falando, "
            "sem canto, e com o produto: 1") in capsys.readouterr().out
    # As pastas do vídeo com a música baixa (o 2º olhado) e do cantado saem; a do escolhido fica para a mistura.
    assert not os.path.exists(str(tmp_path / "amostras" / "video_2"))
    assert not os.path.exists(str(tmp_path / "amostras" / "video_3"))
    assert os.path.exists(str(tmp_path / "amostras" / "video_4"))


def test_a_ia_diz_se_e_fala_ou_canto(monkeypatch):
    # Pedido do Rafael (10/12, depois da P371 1): a separação só com alguém falando; com o cantor da música cantando,
    # mesmo junto com alguém falando, o vídeo fica como veio. Sem a resposta da IA, também.
    respostas = []
    monkeypatch.setattr(sep, "_resposta_da_ia", lambda video, pedido: respostas.pop(0))
    respostas[:] = [{"fala": True, "canto": False}, {"fala": True, "canto": True}, {"fala": False, "canto": True},
                    {"fala": False, "canto": False}, {}, {"fala": "sim", "canto": False}]
    assert [sep.porque_nao_separar("v.mp4") for _ in range(6)] == [
        "", sep.COM_CANTO, sep.COM_CANTO, sep.SEM_FALA, sep.SEM_A_IA, sep.SEM_A_IA]
    # O pedido fala do canto junto com a fala e do rap.
    assert "mesmo junto com alguém falando" in sep.PROMPT_DA_FALA_OU_CANTO and "rap" in sep.PROMPT_DA_FALA_OU_CANTO


def test_a_resposta_da_ia_vem_do_json_dela(monkeypatch):
    import api_gemini
    respostas = ['```json\n{"fala": true, "canto": false}\n```', "sem json", None]

    async def analisar_video_gemini(video, pedido):
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar_video_gemini)
    assert sep._resposta_da_ia("v.mp4", "pedido") == {"fala": True, "canto": False}
    assert sep._resposta_da_ia("v.mp4", "pedido") == {}
    assert sep._resposta_da_ia("v.mp4", "pedido") == {}


def _video_para_postar(monkeypatch, tmp_path, volumes=(-18.5, -19.9), resposta=None, modelo=True, mistura=True):
    """O vídeo com fala de 20 s, com o modelo, a separação, a IA e a mistura de mentira; devolve (video, destino, feitos)."""
    video, destino = str(tmp_path / "v.mp4"), str(tmp_path / "rascunho_separado.mp4")
    with open(video, "wb") as arquivo:
        arquivo.write(b"original")
    feitos = {"ia": 0, "mistura": 0}
    monkeypatch.setattr(sep.videos, "duracao", lambda arquivo: 20.0)
    monkeypatch.setattr(sep.videos, "mudo", lambda arquivo: False)
    monkeypatch.setattr(sep.videos, "palavras_faladas", lambda arquivo: [(0.5, 0.9, "olha")] * 10)

    def _modelo():
        if not modelo:
            raise OSError("sem o modelo")
        return lambda entrada: entrada

    def separar_o_video(arquivo, pasta, prever):
        assert os.path.isdir(pasta)
        return os.path.join(pasta, "voz.wav"), os.path.join(pasta, "musica.wav"), *volumes

    def resposta_da_ia(arquivo, pedido):
        feitos["ia"] += 1
        return {"fala": True, "canto": False} if resposta is None else resposta

    def remisturar(arquivo, separado, saida):
        feitos["mistura"] += 1
        with open(saida, "wb") as arquivo_saida:
            arquivo_saida.write(b"separado")
        return mistura

    monkeypatch.setattr(sep, "_modelo", _modelo)
    monkeypatch.setattr(sep, "separar_o_video", separar_o_video)
    monkeypatch.setattr(sep, "_resposta_da_ia", resposta_da_ia)
    monkeypatch.setattr(sep, "remisturar", remisturar)
    return video, destino, feitos


def test_o_video_com_alguem_falando_e_a_musica_abafando_vai_separado(monkeypatch, tmp_path):
    # Escolha do Rafael (10/12, P371 1): nos vídeos que vão ao ar, a fala separada e a música bem baixa, só quando a
    # música abafa a fala e alguém fala, sem ninguém cantando.
    video, destino, feitos = _video_para_postar(monkeypatch, tmp_path)
    assert sep.separar_para_postar(video, destino) == sep.SEPARADO
    with open(destino, "rb") as arquivo:
        assert arquivo.read() == b"separado"
    assert feitos == {"ia": 1, "mistura": 1}
    assert not os.path.exists(str(tmp_path / "rascunho_separado_separacao"))
    assert _registros() == [(sep.FALA_SEPARADA, "a fala em -18.5 LUFS e a música em -19.9 LUFS", 1)]


def test_com_alguem_cantando_ou_sem_a_ia_o_video_fica_como_veio(monkeypatch, tmp_path):
    # Pedido do Rafael (10/12): com o cantor da música cantando, a separação deixaria a experiência pior.
    for resposta, porque in (({"fala": True, "canto": True}, sep.COM_CANTO), ({"fala": False, "canto": False},
                                                                             sep.SEM_FALA), ({}, sep.SEM_A_IA)):
        video, destino, feitos = _video_para_postar(monkeypatch, tmp_path, resposta=resposta)
        assert sep.separar_para_postar(video, destino) == ""
        assert feitos == {"ia": 1, "mistura": 0} and not os.path.exists(destino)
        assert _registros()[-1] == (sep.FICA_COMO_VEIO, f"{porque}; a fala em -18.5 LUFS e a música em -19.9 LUFS",
                                    None)


def test_a_musica_que_nao_abafa_nem_pergunta_a_ia(monkeypatch, tmp_path):
    video, destino, feitos = _video_para_postar(monkeypatch, tmp_path, volumes=(-16.0, -30.0))
    assert sep.separar_para_postar(video, destino) == ""
    assert feitos == {"ia": 0, "mistura": 0}
    assert _registros() == [(sep.SEM_ABAFAR, "a fala em -16.0 LUFS e a música em -30.0 LUFS", None)]


def test_a_separacao_que_falha_deixa_o_video_como_veio_e_fica_no_registro(monkeypatch, tmp_path):
    video, destino, _feitos = _video_para_postar(monkeypatch, tmp_path, modelo=False)
    assert sep.separar_para_postar(video, destino) == ""
    video, destino, _feitos = _video_para_postar(monkeypatch, tmp_path, mistura=False)
    assert sep.separar_para_postar(video, destino) == ""
    assert not os.path.exists(destino)
    monkeypatch.setattr(sep, "separar_o_video", lambda arquivo, pasta, prever: None)
    assert sep.separar_para_postar(video, destino) == ""
    assert _registros() == [(sep.SEM_A_SEPARACAO, sep.SEM_O_MODELO, 0), (sep.SEM_A_SEPARACAO, sep.MISTURA_QUE_FALHOU, 0),
                            (sep.SEM_A_SEPARACAO, sep.SEM_O_SOM, 0)]


def test_sem_fala_mudo_fora_da_duracao_ou_desligada_nem_separa(monkeypatch, tmp_path):
    video, destino, feitos = _video_para_postar(monkeypatch, tmp_path)
    monkeypatch.setattr(sep.videos, "palavras_faladas", lambda arquivo: [(0.5, 0.9, "olha")] * 5)
    assert sep.separar_para_postar(video, destino) == ""
    monkeypatch.setattr(sep.videos, "palavras_faladas", lambda arquivo: None)
    assert sep.separar_para_postar(video, destino) == ""
    monkeypatch.setattr(sep.videos, "palavras_faladas", lambda arquivo: [(0.5, 0.9, "olha")] * 10)
    monkeypatch.setattr(sep.videos, "mudo", lambda arquivo: True)
    assert sep.separar_para_postar(video, destino) == ""
    monkeypatch.setattr(sep.videos, "mudo", lambda arquivo: False)
    for duracao in (5.0, 181.0):
        monkeypatch.setattr(sep.videos, "duracao", lambda arquivo, duracao=duracao: duracao)
        assert sep.separar_para_postar(video, destino) == ""
    monkeypatch.setattr(sep.videos, "duracao", lambda arquivo: 20.0)
    assert sep.separar_para_postar(str(tmp_path / "nao_existe.mp4"), destino) == ""
    monkeypatch.setattr(sep, "SEPARACAO_NOS_POSTS", False)
    assert sep.separar_para_postar(video, destino) == ""
    assert feitos == {"ia": 0, "mistura": 0} and _registros() == []


def test_a_legenda_da_amostra_diz_o_antes_e_o_depois():
    separado = ("v.wav", "m.wav", -18.5, -19.9)
    antes = sep.legenda_da_amostra(1, 3, "antes", separado, "Gabinete", "https://s.example/a")
    depois = sep.legenda_da_amostra(1, 3, "depois", separado, "Gabinete", "https://s.example/a")
    assert antes.startswith("🎚️ Amostra 1 de 3, ANTES") and "-18.5 LUFS" in antes and "-19.9 LUFS" in antes
    assert "DEPOIS" in depois and "-16 LUFS" in depois and "-30 LUFS" in depois and "Gabinete" in depois


def test_a_acao_desconhecida_mostra_a_ajuda():
    assert sep.main(["outra"]) == 2


# --- A música do vídeo sem a voz, para a abertura (25/12/2026) ---

def _tom(segundos, volume=0.2):
    t = np.arange(int(segundos * sep.TAXA)) / sep.TAXA
    return np.stack([volume * np.sin(2 * np.pi * 330 * t)] * 2).astype(np.float32)


def test_a_musica_sem_a_voz_vale_quando_e_musica_e_o_video_e_separado_uma_vez_so(monkeypatch, tmp_path):
    video = str(tmp_path / "v.mp4")
    open(video, "wb").write(b"v")
    volume, musica, separados = -30.0, True, []
    monkeypatch.setattr(sep, "ler_o_som", lambda caminho: _tom(20.0))
    monkeypatch.setattr(sep, "_modelo", lambda: "o modelo")
    monkeypatch.setattr(sep, "separar", lambda som, prever: separados.append((som.shape[1] / sep.TAXA, prever)) or (som * 0, som))
    monkeypatch.setattr(sep.videos, "volume_do_som", lambda caminho: volume)
    monkeypatch.setattr(sep.videos, "soa_como_musica", lambda caminho: musica)
    monkeypatch.setattr(sep.videos, "tem_batida", lambda caminho: True)
    som, medido, batida = sep.so_a_musica(video)
    assert som.startswith(b"RIFF") and medido == -30.0 and batida
    assert sep.so_a_musica(video)[0] == som and separados == [(sep.SEGUNDOS_DA_MUSICA, "o modelo")]
    # A baixa demais e o que não é música não valem; nem eles são medidos de novo.
    for volume, musica in ((-50.0, True), (-30.0, False), (None, True)):
        video = str(tmp_path / f"{volume}{musica}.mp4")
        open(video, "wb").write(b"v")
        assert sep.so_a_musica(video) is None and sep.so_a_musica(video) is None
    assert len(separados) == 4


def test_o_som_diz_que_so_ha_a_voz_e_o_barulho(monkeypatch, tmp_path):
    palavras, musica, barulho = [(0.0, 0.4, "Olha")], False, False
    monkeypatch.setattr(sep.videos, "palavras_faladas", lambda caminho: palavras)
    monkeypatch.setattr(sep.videos, "so_barulho", lambda caminho: barulho)
    monkeypatch.setattr(sep, "ler_o_som", lambda caminho: _tom(8.0))
    monkeypatch.setattr(sep, "_modelo", lambda: "o modelo")
    monkeypatch.setattr(sep, "separar", lambda som, prever: (som, som))
    monkeypatch.setattr(sep.videos, "volume_do_som", lambda caminho: -30.0)
    monkeypatch.setattr(sep.videos, "soa_como_musica", lambda caminho: musica)

    def novo(nome):
        video = str(tmp_path / nome)
        open(video, "wb").write(b"v")
        return video
    # Com fala, pelo que sobra do vídeo sem a voz; a separação que não sai não diz nada.
    assert sep.sem_musica(novo("barulho.mp4"))
    musica = True
    assert not sep.sem_musica(novo("musica.mp4"))
    monkeypatch.setattr(sep, "separar", lambda som, prever: 1 / 0)
    assert not sep.sem_musica(novo("falhou.mp4"))
    # Sem fala, pelo som inteiro; sem o reconhecimento de voz, ninguém sabe.
    palavras = []
    assert not sep.sem_musica(novo("sem_fala.mp4"))
    barulho = True
    assert sep.sem_musica(novo("sem_fala.mp4"))
    palavras = None
    assert not sep.sem_musica(novo("sem_fala.mp4"))


def test_sem_o_modelo_ou_sem_o_som_nao_ha_musica_para_a_abertura(monkeypatch):
    monkeypatch.setattr(sep, "ler_o_som", lambda caminho: None)
    assert sep.so_a_musica("v.mp4") is None

    def sem_modelo():
        raise FileNotFoundError
    monkeypatch.setattr(sep, "ler_o_som", lambda caminho: _tom(5.0))
    monkeypatch.setattr(sep, "_modelo", sem_modelo)
    assert sep.so_a_musica("v.mp4") is None
    # A separação que falha no meio também não segura o vídeo.
    monkeypatch.setattr(sep, "_modelo", lambda: "o modelo")
    monkeypatch.setattr(sep, "separar", lambda som, prever: 1 / 0)
    assert sep.so_a_musica("v.mp4") is None


def test_a_separacao_do_envio_serve_tambem_para_a_abertura(monkeypatch, tmp_path):
    # Nos rascunhos do robô e no assistente, o vídeo com fala já foi separado: a abertura não o separa de novo.
    video, destino = str(tmp_path / "v.mp4"), str(tmp_path / "d.mp4")
    open(video, "wb").write(b"v")
    lidos = []

    def ler(caminho):
        lidos.append(os.path.basename(caminho))
        return _tom(19.0)
    monkeypatch.setattr(sep, "ler_o_som", ler)
    monkeypatch.setattr(sep, "_modelo", lambda: "o modelo")
    monkeypatch.setattr(sep, "separar", lambda som, prever: (som, som * 0.5))
    monkeypatch.setattr(sep.videos, "volume_do_som", lambda caminho: -16.0 if "voz" in caminho else -30.0)
    monkeypatch.setattr(sep.videos, "soa_como_musica", lambda caminho: True)
    monkeypatch.setattr(sep.videos, "tem_batida", lambda caminho: False)
    assert sep._separar(video, destino, str(tmp_path))[0] == sep.SEM_ABAFAR and lidos == ["v.mp4", "musica.wav"]
    som, medido, batida = sep.so_a_musica(video)
    assert som.startswith(b"RIFF") and medido == -30.0 and not batida and lidos == ["v.mp4", "musica.wav"]
    # E no vídeo que vai com a voz separada: a mesma música, no volume com que ela ficou nele, sem a subida das pausas.
    monkeypatch.setattr(sep.videos, "volume_do_som", lambda caminho: -16.0 if "voz" in caminho else -18.0)
    monkeypatch.setattr(sep, "porque_nao_separar", lambda video: "")
    monkeypatch.setattr(sep, "remisturar", lambda video, separado, destino: open(destino, "wb").write(b"remisturado"))
    assert sep._separar(video, destino, str(tmp_path))[0] == sep.FALA_SEPARADA
    monkeypatch.setattr(sep, "separar", lambda som, prever: pytest.fail("separou de novo"))
    with wave.open(io.BytesIO(sep.so_a_musica(destino)[0])) as arquivo:
        ondas = np.frombuffer(arquivo.readframes(sep.TAXA), dtype="<i2") / 32768
    assert np.abs(ondas).max() == pytest.approx(0.2 * 10 ** (-12 / 20), rel=0.02)          # de -18 a -30 LUFS

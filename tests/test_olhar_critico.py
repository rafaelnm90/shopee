"""
A conferência do vídeo pronto antes de ir (olhar_critico), pedido do Rafael de 23/12/2026, 22h11: o quadro preto, a imagem
congelada, o vídeo mudo e a duração errada, sem contar o que já vem no vídeo de origem.
"""
import os
import shutil
import subprocess

import pytest

import db
import olhar_critico as olhar

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")

SOM = "sine=frequency=440:sample_rate=44100"


def _video(destino, segundos=4, filtro="null", som=True, tamanho="1080x1920"):
    """Um vídeo que se mexe o tempo todo (o testsrc2), com o filtro por cima."""
    entradas = ["-f", "lavfi", "-i", f"testsrc2=size={tamanho}:rate=15:duration={segundos}"]
    if som:
        entradas += ["-f", "lavfi", "-i", f"{SOM}:duration={segundos}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *entradas, "-vf", filtro, "-af" if som else "-t",
                    "volume=0.3" if som else str(segundos), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    str(destino)], check=True)
    return str(destino)


@pytest.fixture(scope="module")
def bom(tmp_path_factory):
    return _video(tmp_path_factory.mktemp("olhar") / "bom.mp4")


def test_o_video_bom_passa_e_o_estragado_nao(tmp_path, bom):
    assert olhar.defeitos(bom, bom) == []
    preto = _video(tmp_path / "preto.mp4", filtro="drawbox=c=black:t=fill:enable='between(t,2,2.4)'")
    assert olhar.defeitos(preto, bom) == [olhar.PRETO]
    # O preto que já vem no vídeo de origem não é da edição, nem o escurecer do fim.
    assert olhar.defeitos(preto, preto) == []
    fim = _video(tmp_path / "fim.mp4", filtro="drawbox=c=black:t=fill:enable='gte(t,3.75)'")
    assert olhar.defeitos(fim, bom) == []
    mudo = _video(tmp_path / "mudo.mp4", som=False)
    assert olhar.defeitos(mudo, bom) == [olhar.MUDO]


def test_o_comeco_em_silencio_e_defeito_mas_nao_pede_outra_edicao(tmp_path, bom):
    comeca_mudo = str(tmp_path / "comeca_mudo.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", bom, "-c:v", "copy", "-af", "volume=0:enable='lt(t,1.5)'", comeca_mudo],
                   check=True)
    assert olhar.defeitos(comeca_mudo, bom) == [olhar.COMECO_MUDO]
    assert not olhar.pedem_outra_edicao([]) and not olhar.pedem_outra_edicao([olhar.COMECO_MUDO])
    assert olhar.pedem_outra_edicao([olhar.COMECO_MUDO, olhar.PRETO])


def test_a_imagem_congelada_e_a_duracao_errada(tmp_path, bom):
    parado = _video(tmp_path / "parado.mp4", segundos=1, filtro="tpad=stop_mode=clone:stop_duration=3")
    com_som = str(tmp_path / "parado_com_som.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", parado, "-f", "lavfi", "-i", f"{SOM}:duration=4", "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", com_som], check=True)
    assert olhar.defeitos(com_som, bom) == [olhar.PARADO]
    # A foto parada da capa não conta: são os segundos da abertura.
    assert olhar.defeitos(com_som, bom, abertura=3.0) == [olhar.DURACAO]
    curto = _video(tmp_path / "curto.mp4", segundos=2)
    assert olhar.defeitos(curto, bom) == [olhar.DURACAO]
    deitado = _video(tmp_path / "deitado.mp4", tamanho="1920x1080")
    assert olhar.TAMANHO in olhar.defeitos(deitado, bom)


def test_o_que_nao_abre_nao_segura_o_video(tmp_path):
    ruim = tmp_path / "ruim.mp4"
    ruim.write_bytes(b"nada")
    assert olhar.medir(str(ruim)) is None and olhar.defeitos(str(ruim)) == []


def test_o_registro_diz_so_os_rotulos(bm):
    olhar.anotar([])
    olhar.anotar([olhar.PRETO], refeito=True)
    olhar.anotar([olhar.PRETO, olhar.MUDO])
    with db.conexao() as conexao:
        linhas = [tuple(linha) for linha in conexao.execute(
            "SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid", (olhar.PROCESSO,))]
    assert linhas == [(olhar.SEM_DEFEITO, "", 1), (olhar.REFEITO, olhar.PRETO, None),
                      (olhar.COM_DEFEITO, f"{olhar.PRETO}, {olhar.MUDO}", 0)]
    assert os.path.exists(olhar.__file__)

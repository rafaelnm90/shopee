"""As folhas de conferência do vídeo pronto (.claude/scripts/como_ele_ve.py e as dos Não Postados) mostram o que o app da Shopee corta e tapa."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

import edicao_video

CAMINHO = Path(__file__).resolve().parent.parent / ".claude" / "scripts" / "como_ele_ve.py"
LARGURA = 360


def _modulo():
    especificacao = importlib.util.spec_from_file_location("como_ele_ve", CAMINHO)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def _quadro(saida, rotulo_de_ia):
    """A cor de cada ponto (em px do vídeo de 720x1280) de um quadro cinza com o que o app tapa por cima."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=1080x1920:d=0.1", "-frames:v", "1", "-vf",
                    f"scale={LARGURA}:-2,{edicao_video.o_que_o_app_tapa(LARGURA, rotulo_de_ia)}", "-pix_fmt", "rgb24", str(saida)],
                   check=True)
    cru, tamanho = saida.read_bytes(), LARGURA * LARGURA * 16 // 9 * 3
    vezes = LARGURA / edicao_video.TELA[0]

    def cor(x, y):
        lugar = len(cru) - tamanho + (round(y * vezes) * LARGURA + round(x * vezes)) * 3
        return tuple(cru[lugar:lugar + 3])
    return cor


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_a_coluna_dos_icones_do_app_fica_vermelha_nas_folhas(tmp_path):
    # Mensagem do Rafael de 25/12/2026, 17h57: a legenda passava por baixo dos ícones da direita, e as folhas não os mostravam.
    cor = _quadro(tmp_path / "quadro.ppm", True)
    dentro, acima, na_legenda = (cor(edicao_video.COLUNA_DOS_ICONES + 30, edicao_video.ALTO_DOS_ICONES + 60),
                                 cor(edicao_video.COLUNA_DOS_ICONES + 30, edicao_video.ALTO_DOS_ICONES - 60),
                                 cor(edicao_video.DIREITA_DA_LEGENDA + 6, edicao_video.PE_DA_LEGENDA - 80))
    assert dentro[0] > dentro[1] + 60
    assert max(acima) - min(acima) < 12 and max(na_legenda) - min(na_legenda) < 12


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_o_cartao_do_produto_sobe_com_o_rotulo_de_ia_nas_folhas(tmp_path):
    # 26/12/2026: dois vídeos narrados foram ao Rafael com a 2ª linha da legenda embaixo do cartão, e as folhas não o mostravam.
    na_2a_linha = edicao_video.PE_DA_LEGENDA - 10
    com, sem = _quadro(tmp_path / "com.ppm", True), _quadro(tmp_path / "sem.ppm", False)
    assert com(400, na_2a_linha)[0] > sem(400, na_2a_linha)[0] + 40
    # A legenda que sobe com ele fica livre.
    assert com(400, na_2a_linha - edicao_video.SUBIDA_COM_O_ROTULO_DE_IA) == sem(400, na_2a_linha)


def test_as_folhas_do_claude_sabem_do_rotulo(monkeypatch, tmp_path):
    m, pedidos = _modulo(), []
    monkeypatch.setattr(m.subprocess, "run", lambda comando, **_k: pedidos.append(comando[comando.index("-vf") + 1]))
    for rotulo in (True, False):
        m.folhas("v.mp4", str(tmp_path / "v"), rotulo)
    assert m.LARGURA == LARGURA and [edicao_video.o_que_o_app_tapa(LARGURA, rotulo) in pedido
                                     for rotulo, pedido in zip((True, False), pedidos)] == [True, True]

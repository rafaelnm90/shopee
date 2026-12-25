"""As folhas de conferência do vídeo pronto (.claude/scripts/como_ele_ve.py) mostram o que o app da Shopee corta e tapa."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

import edicao_video

CAMINHO = Path(__file__).resolve().parent.parent / ".claude" / "scripts" / "como_ele_ve.py"


def _modulo():
    especificacao = importlib.util.spec_from_file_location("como_ele_ve", CAMINHO)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_a_coluna_dos_icones_do_app_fica_vermelha_nas_folhas(tmp_path):
    # Mensagem do Rafael de 25/12/2026, 17h57: a legenda passava por baixo dos ícones da direita, e as folhas não os mostravam.
    m, saida = _modulo(), tmp_path / "quadro.ppm"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=1080x1920:d=0.1", "-frames:v", "1", "-vf",
                    f"scale={m.LARGURA}:-2,{m.o_que_o_app_tapa()}", "-pix_fmt", "rgb24", str(saida)], check=True)
    cru, tamanho = saida.read_bytes(), m.LARGURA * m.LARGURA * 16 // 9 * 3
    vezes = m.LARGURA / edicao_video.TELA[0]

    def cor(x, y):
        lugar = len(cru) - tamanho + (round(y * vezes) * m.LARGURA + round(x * vezes)) * 3
        return tuple(cru[lugar:lugar + 3])

    dentro, acima, na_legenda = (cor(edicao_video.COLUNA_DOS_ICONES + 30, edicao_video.ALTO_DOS_ICONES + 60),
                                 cor(edicao_video.COLUNA_DOS_ICONES + 30, edicao_video.ALTO_DOS_ICONES - 60),
                                 cor(edicao_video.DIREITA_DA_LEGENDA - 10, edicao_video.PE_DA_LEGENDA - 30))
    assert dentro[0] > dentro[1] + 60
    assert max(acima) - min(acima) < 12 and max(na_legenda) - min(na_legenda) < 12

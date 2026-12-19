"""edicao_claude: o caminho dos vídeos até o Claude (a skill de edição, P421 1) e de volta, com o prazo da P422 1."""
import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet

import edicao_claude
import videos
from fuso import fuso_horario

AGORA = datetime(2026, 12, 20, 10, 0, tzinfo=fuso_horario)
# O ffprobe de verdade, guardado antes do de mentira, para o teste com o ffmpeg da máquina.
DIMENSOES, DURACAO = videos.dimensoes, videos.duracao


def _bruto(tmp_path, nome="bruto.mp4", conteudo=b"video do flow"):
    caminho = tmp_path / nome
    caminho.write_bytes(conteudo)
    return str(caminho)


def _video(caminho, tamanho="360x640"):
    """O editado de mentira: o ffprobe de mentira lê o tamanho escrito nele (em pé por padrão)."""
    caminho.write_bytes(tamanho.encode("ascii"))
    return str(caminho)


@pytest.fixture(autouse=True)
def ffprobe_de_mentira(monkeypatch):
    """O CI roda sem o ffmpeg: o tamanho vem do arquivo de mentira, e a duração é de 8 s."""
    async def dimensoes(caminho, timeout=None):
        try:
            largura, altura = open(caminho, "rb").read().decode("ascii").split("x")
            return int(largura), int(altura)
        except (OSError, ValueError, UnicodeDecodeError):
            return None, None

    monkeypatch.setattr(edicao_claude.videos, "dimensoes", dimensoes)
    monkeypatch.setattr(edicao_claude.videos, "duracao", lambda caminho, timeout=30: 8.0)


@pytest.fixture
def chave(monkeypatch):
    import registro_privado
    valor = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: valor)
    return valor


def test_o_nome_da_pasta_vem_do_id_sem_nada_que_saia_da_pasta():
    assert edicao_claude.nome_da_pasta("ia:2026-12-19") == "ia_2026-12-19"
    assert edicao_claude.nome_da_pasta("../../etc") == "etc"
    assert edicao_claude.nome_da_pasta("") == "" and edicao_claude.nome_da_pasta(None) == ""
    assert edicao_claude.nome_da_pasta(":::") == ""


def test_o_video_guardado_espera_o_claude_ate_24_h_depois_de_pronto(tmp_path):
    # P422 1: o prazo conta de quando o vídeo ficou pronto no Flow, não de quando foi guardado.
    pronto = AGORA - timedelta(hours=2)
    assert edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), foto=b"foto",
                                 dados={"nome": "Climatizador"}, pronto_em=pronto, agora=AGORA)
    pasta = os.path.join(edicao_claude.PASTA, "ia_2026-12-20")
    assert sorted(os.listdir(pasta)) == ["bruto.mp4", "dados.json", "foto.jpg"]
    with open(os.path.join(pasta, "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    assert dados["id"] == "ia:2026-12-20" and dados["tipo"] == "video_ia" and dados["nome"] == "Climatizador"
    assert edicao_claude.esperando() == ["ia_2026-12-20"]
    assert edicao_claude.vez("ia:2026-12-20", AGORA) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("ia:2026-12-20", pronto + timedelta(hours=23, minutes=59)) == edicao_claude.ESPERANDO
    assert edicao_claude.vez("ia:2026-12-20", pronto + timedelta(hours=24)) == edicao_claude.PASSOU_DO_PRAZO
    # O que não foi guardado fica fora do caminho: vai como hoje.
    assert edicao_claude.vez("ia:2026-12-21", AGORA) == edicao_claude.FORA_DO_CAMINHO


def test_sem_o_video_nada_e_guardado(tmp_path):
    assert not edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, str(tmp_path / "nao_existe.mp4"))
    assert not edicao_claude.guardar("", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path))
    assert not edicao_claude.guardar("ia:2026-12-20", "outro tipo", _bruto(tmp_path))
    assert edicao_claude.esperando() == []


def test_ida_e_volta_cifradas_so_com_o_editado_de_quem_espera(tmp_path, chave):
    edicao_claude.guardar("ia:2026-12-19", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4"),
                          pronto_em=AGORA - timedelta(days=1, hours=1), agora=AGORA)
    edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4"), foto=b"foto",
                          dados={"nome": "Climatizador"}, pronto_em=AGORA, agora=AGORA)
    texto = edicao_claude.cifrado()
    assert texto.startswith("gAAAAA") and "Climatizador" not in texto
    # O Claude abre no scratchpad: do mais velho para o mais novo, só bruto, foto e dados.
    nomes = edicao_claude.abrir(texto, chave.decode("ascii"), str(tmp_path / "aberto"))
    assert nomes == ["ia_2026-12-19", "ia_2026-12-20"]
    assert sorted(os.listdir(tmp_path / "aberto" / "ia_2026-12-20")) == ["bruto.mp4", "dados.json", "foto.jpg"]

    editados = tmp_path / "editados_do_claude"
    editados.mkdir()
    _video(editados / "ia_2026-12-20.mp4")
    _video(editados / "ia_2026-12-19.mp4", tamanho="640x360")   # deitado: não serve
    _video(editados / "ninguem_espera.mp4")
    volta, _nomes = edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))
    contagem = edicao_claude.receber(volta, agora=AGORA)
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 1}
    assert edicao_claude.vez("ia:2026-12-20", AGORA) == edicao_claude.EDITADO
    assert edicao_claude.editado("ia:2026-12-20").endswith("ia_2026-12-20.mp4")
    assert edicao_claude.vez("ia:2026-12-19", AGORA) == edicao_claude.PASSOU_DO_PRAZO
    # O que já voltou não vai de novo ao Claude.
    assert edicao_claude.esperando() == ["ia_2026-12-19"]
    # Nada do produto no registro: só os rótulos fixos.
    import db
    with db.conexao() as conexao:
        linhas = conexao.execute("SELECT processo, resultado, detalhe FROM registro_processos").fetchall()
    linhas = [tuple(linha) for linha in linhas]
    assert ("edição do Claude: volta", "editado pelo Claude", "video_ia") in linhas
    assert ("edição do Claude: volta", "editado recusado", "não está em pé") in linhas
    assert all("Climatizador" not in str(linha) for linha in linhas)


def test_o_pacote_de_ida_cabe_no_limite_e_o_resto_vai_na_proxima(tmp_path, monkeypatch):
    monkeypatch.setattr(edicao_claude, "MAXIMO_DO_PACOTE", 30)
    edicao_claude.guardar("ia:1", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4", b"x" * 20),
                          pronto_em=AGORA - timedelta(hours=3), agora=AGORA)
    edicao_claude.guardar("ia:2", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4", b"y" * 20),
                          pronto_em=AGORA, agora=AGORA)
    dados, nomes = edicao_claude.pacote()
    # O 1º vai sempre, mesmo maior que o limite; o 2º fica para a próxima.
    assert nomes == ["ia_1"] and dados
    edicao_claude.largar("ia:1")
    assert edicao_claude.pacote()[1] == ["ia_2"]
    edicao_claude.largar("ia:2")
    assert edicao_claude.pacote() == (b"", [])


def test_largar_e_a_faxina_nao_deixam_nada_acumular(tmp_path, chave):
    edicao_claude.guardar("ia:velho", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "a.mp4"),
                          agora=AGORA - timedelta(days=4))
    edicao_claude.guardar("ia:novo", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, "b.mp4"), agora=AGORA)
    os.makedirs(edicao_claude.PASTA_DOS_EDITADOS, exist_ok=True)
    with open(os.path.join(edicao_claude.PASTA_DOS_EDITADOS, "sem_pasta.mp4"), "wb") as arquivo:
        arquivo.write(b"x")
    assert edicao_claude.faxina(AGORA) == 2
    assert edicao_claude.esperando() == ["ia_novo"]
    assert os.listdir(edicao_claude.PASTA_DOS_EDITADOS) == []
    editados = tmp_path / "volta"
    editados.mkdir()
    _video(editados / "ia_novo.mp4")
    edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0], agora=AGORA)
    edicao_claude.largar("ia:novo")
    assert not edicao_claude.guardado("ia:novo") and not edicao_claude.editado("ia:novo")
    assert edicao_claude.vez("ia:novo", AGORA) == edicao_claude.FORA_DO_CAMINHO


def test_a_volta_com_outra_chave_nao_entra(tmp_path, chave):
    edicao_claude.guardar("ia:1", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    _video(editados / "ia_1.mp4")
    outra = Fernet.generate_key().decode("ascii")
    with pytest.raises(Exception):
        edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), outra)[0])
    assert edicao_claude.vez("ia:1", AGORA) == edicao_claude.ESPERANDO


def test_linha_de_comando(tmp_path, chave, capsys, monkeypatch):
    import registro_privado
    edicao_claude.guardar("ia:2026-12-20", edicao_claude.VIDEO_DE_IA, _bruto(tmp_path), agora=AGORA)
    assert edicao_claude.main(["contar"]) == 0 and capsys.readouterr().out.strip() == "1"
    assert edicao_claude.main(["cifrado"]) == 0
    ida = tmp_path / "videos.zip.cifrado"
    ida.write_text(capsys.readouterr().out.strip())
    monkeypatch.setenv(registro_privado.VARIAVEL_CHAVE, chave.decode("ascii"))
    assert edicao_claude.main(["ler", str(ida), str(tmp_path / "abertos")]) == 0
    assert "1 vídeo(s)" in capsys.readouterr().out
    editados = tmp_path / "editados_do_claude"
    editados.mkdir()
    _video(editados / "ia_2026-12-20.mp4")
    volta = tmp_path / "editados.zip.cifrado"
    assert edicao_claude.main(["cifrar", str(editados), str(volta)]) == 0
    assert "1 editado(s)" in capsys.readouterr().out
    assert edicao_claude.main(["receber", str(volta)]) == 0
    assert capsys.readouterr().out.strip() == "Editados recebidos: 1; recusados: 0; sem quem espere: 0."
    assert edicao_claude.main(["contar"]) == 0 and capsys.readouterr().out.strip() == "0"
    # Sem a chave no ambiente do Claude, nem lê nem cifra.
    monkeypatch.delenv(registro_privado.VARIAVEL_CHAVE)
    assert edicao_claude.main(["ler", str(ida), str(tmp_path / "outra")]) == 1
    assert edicao_claude.main([]) == 2


def test_o_editado_de_verdade_passa_pelo_ffprobe(tmp_path, chave, monkeypatch):
    # Com o ffmpeg na máquina (o servidor tem; o CI não), a conferência de verdade: o vídeo em pé entra, o deitado não.
    if not shutil.which("ffmpeg"):
        return
    monkeypatch.setattr(videos, "dimensoes", DIMENSOES)
    monkeypatch.setattr(videos, "duracao", DURACAO)
    for nome in ("ia:1", "ia:2"):
        edicao_claude.guardar(nome, edicao_claude.VIDEO_DE_IA, _bruto(tmp_path, f"{nome[-1]}.mp4"), agora=AGORA)
    editados = tmp_path / "volta"
    editados.mkdir()
    for nome, tamanho in (("ia_1", "360x640"), ("ia_2", "640x360")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"color=c=0x3060a0:size={tamanho}:rate=10:duration=1", "-pix_fmt", "yuv420p",
                        str(editados / f"{nome}.mp4")], check=True)
    contagem = edicao_claude.receber(edicao_claude.cifrar_editados(str(editados), chave.decode("ascii"))[0])
    assert contagem == {"recebidos": 1, "recusados": 1, "sem_quem_espere": 0}

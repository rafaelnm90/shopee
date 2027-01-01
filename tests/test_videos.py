"""videos: medir a resolução, subir para 720p e a assinatura do arquivo do mesmo jeito em todos os robôs."""
import ast
import asyncio
import glob
import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

import edicao_video
import videos
from conftest import rodar

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Processo:
    """Processo de mentira: devolve a saída combinada e, no ffmpeg, cria o arquivo de saída."""

    def __init__(self, comando, saida=b"", codigo=0, demora=0):
        self.comando, self.saida, self.returncode, self.demora = comando, saida, codigo, demora
        self.morto = False

    async def communicate(self):
        await asyncio.sleep(self.demora)
        if self.comando[0] == "ffmpeg" and self.returncode == 0:
            open(self.comando[-1], "wb").write(b"video 720p")
        return self.saida, b""

    def kill(self):
        self.morto = True


def _programas(monkeypatch, sonda=b"480x854\n", codigo_sonda=0, codigo_ffmpeg=0, demora_sonda=0):
    chamados = []

    async def executar(*comando, **_):
        if comando[0] == "ffprobe":
            processo = _Processo(comando, sonda, codigo_sonda, demora_sonda)
        else:
            processo = _Processo(comando, codigo=codigo_ffmpeg)
        chamados.append(processo)
        return processo

    monkeypatch.setattr(videos.asyncio, "create_subprocess_exec", executar)
    return chamados


def test_dimensoes_le_o_ffprobe(monkeypatch):
    _programas(monkeypatch, sonda=b"720x1280\n")
    assert rodar(videos.dimensoes("v.mp4")) == (720, 1280)
    for sonda, codigo in ((b"", 0), (b"N/A\n", 0), (b"720x1280\n", 1)):
        _programas(monkeypatch, sonda=sonda, codigo_sonda=codigo)
        assert rodar(videos.dimensoes("v.mp4")) == (None, None), (sonda, codigo)


def test_dimensoes_desiste_no_tempo_limite(monkeypatch):
    chamados = _programas(monkeypatch, demora_sonda=5)
    assert rodar(videos.dimensoes("v.mp4", timeout=0.01)) == (None, None)
    assert chamados[0].morto


def test_video_pequeno_vira_720p_no_mesmo_caminho(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video 480p")
    chamados = _programas(monkeypatch, sonda=b"480x854\n")
    relatorio = {}
    assert rodar(videos.verificar_e_otimizar_video(str(video), relatorio)) == str(video)
    assert video.read_bytes() == b"video 720p"
    assert relatorio == {"upscaled": True}
    assert videos.FILTRO_720P in chamados[1].comando
    assert not os.path.exists(f"{video}_upscaled.mp4")


def test_video_bom_ou_ilegivel_fica_como_esta(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"original")
    for sonda in (b"720x1280\n", b"1080x1920\n", b""):
        chamados = _programas(monkeypatch, sonda=sonda)
        relatorio = {}
        rodar(videos.verificar_e_otimizar_video(str(video), relatorio))
        assert [p.comando[0] for p in chamados] == ["ffprobe"], sonda
        assert relatorio == {} and video.read_bytes() == b"original"


def test_ffmpeg_falhou_mantem_o_original(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"original")
    _programas(monkeypatch, codigo_ffmpeg=1)
    relatorio = {}
    rodar(videos.verificar_e_otimizar_video(str(video), relatorio))
    assert relatorio == {} and video.read_bytes() == b"original"
    assert rodar(videos.verificar_e_otimizar_video(str(tmp_path / "sumiu.mp4"))) == str(tmp_path / "sumiu.mp4")


def test_assinatura_igual_para_o_mesmo_conteudo(tmp_path):
    a, b, c = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "c.mp4"
    a.write_bytes(b"video" * 50000)
    b.write_bytes(b"video" * 50000)
    c.write_bytes(b"outro" * 50000)
    assert videos.calcular_hash_video(str(a)) == videos.calcular_hash_video(str(b))
    assert videos.calcular_hash_video(str(a)) != videos.calcular_hash_video(str(c))
    assert videos.calcular_hash_video(str(tmp_path / "sumiu.mp4")) is None


def test_os_robos_usam_o_modulo():
    import downloader_bot
    import espelhador_videos_autorais as autorais
    import motor_userbot
    assert motor_userbot.verificar_e_otimizar_video is videos.verificar_e_otimizar_video
    assert motor_userbot.calcular_hash_video is videos.calcular_hash_video
    assert autorais.verificar_e_otimizar_video is videos.verificar_e_otimizar_video
    assert downloader_bot.videos is videos


def test_nenhum_arquivo_tem_a_propria_receita_de_video():
    # Uma cópia nova faria um ajuste no tratamento do vídeo valer para um robô e não para outro.
    copias = []
    for arquivo in glob.glob(os.path.join(PASTA, "*.py")):
        if os.path.basename(arquivo) == "videos.py":
            continue
        texto = open(arquivo, encoding="utf-8").read()
        for receita in ('"ffprobe"', "scale=720:1280", "def verificar_e_otimizar_video",
                        "def calcular_hash_video"):
            if receita in texto:
                copias.append((os.path.basename(arquivo), receita))
    assert copias == []


def test_quadros_espalhados_do_video(tmp_path):
    # Os casos das falhas do robô da Shopee Vídeo levam alguns quadros do vídeo (casos_robo).
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        assert videos.quadros("nao_existe.mp4", str(tmp_path)) == 0
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=10",
                    str(video)], check=True)
    assert videos.quadros(str(video), str(tmp_path), quantos=3, largura=160) == 3
    assert sorted(p.name for p in tmp_path.glob("quadro_*.jpg")) == ["quadro_1.jpg", "quadro_2.jpg", "quadro_3.jpg"]
    lixo = tmp_path / "lixo.mp4"
    lixo.write_bytes(b"nao e video")
    assert videos.quadros(str(lixo), str(tmp_path / "x")) == 0


def test_video_mudo_sem_trilha_ou_em_silencio(tmp_path):
    # Escolha do Rafael (P48): o vídeo sem som nenhum ganha uma música da Shopee na postagem.
    import shutil
    import subprocess
    assert videos.mudo(str(tmp_path / "nao_existe.mp4")) is False
    if not shutil.which("ffmpeg"):
        return

    def gravar(nome, *som):
        caminho = str(tmp_path / nome)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:size=64x64:rate=10:duration=2",
                        *som, "-shortest", caminho], check=True)
        return caminho
    assert videos.mudo(gravar("sem_trilha.mp4")) is True
    assert videos.mudo(gravar("silencio.mp4", "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=8000",
                              "-map", "0:v", "-map", "1:a")) is True
    assert videos.mudo(gravar("apito.mp4", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                              "-map", "0:v", "-map", "1:a")) is False


def test_palavras_faladas_pelo_reconhecimento_de_voz(monkeypatch, tmp_path):
    # O tempo de cada palavra vem do som do vídeo (o faster-whisper, em CPU), para as legendas da fala.
    import sys
    import types
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video")
    pedidos = []

    class Modelo:
        def __init__(self, nome, device, compute_type):
            pedidos.append((nome, device, compute_type))

        def transcribe(self, caminho, language, vad_filter, word_timestamps):
            pedidos.append((language, vad_filter, word_timestamps))
            palavra = lambda inicio, fim, texto: types.SimpleNamespace(start=inicio, end=fim, word=texto)
            return iter([types.SimpleNamespace(words=[palavra(1.0, 1.3, " Olha"), palavra(1.3, 1.5, " só")]),
                         types.SimpleNamespace(words=[palavra(1.5, 1.6, " "), palavra(2.0, 2.6, " vestido.")])]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    assert videos.palavras_faladas(str(video)) == [(1.0, 1.3, "Olha"), (1.3, 1.5, "só"), (2.0, 2.6, "vestido.")]
    assert pedidos == [(videos.MODELO_DA_FALA, "cpu", "int8"), ("pt", True, True)]
    # O vídeo que não existe, o reconhecimento que não abre e a biblioteca que falta: None (num arquivo ainda não
    # ouvido: o que já foi ouvido fica guardado, test_a_fala_ouvida_fica_guardada_enquanto_o_arquivo_nao_muda).
    assert videos.palavras_faladas(str(tmp_path / "outro.mp4")) is None
    video.write_bytes(b"outro video")

    class SemModelo:
        def __init__(self, *args, **kwargs):
            raise OSError("sem o modelo")

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=SemModelo))
    assert videos.palavras_faladas(str(video)) is None
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    assert videos.palavras_faladas(str(video)) is None


def test_a_fala_ouvida_fica_guardada_enquanto_o_arquivo_nao_muda(monkeypatch, tmp_path):
    # A narração, a separação da voz e a edição perguntam pelo mesmo vídeo: ele é ouvido uma vez só, até mudar.
    import sys
    import types
    ouvidos = []

    class Modelo:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, caminho, **kwargs):
            ouvidos.append(caminho)
            palavra = types.SimpleNamespace(start=0.5, end=0.9, word=f" palavra{len(ouvidos)}")
            return iter([types.SimpleNamespace(words=[palavra])]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video")
    primeira = videos.palavras_faladas(str(video))
    assert primeira == [(0.5, 0.9, "palavra1")]
    primeira.append("mexida por quem chamou")
    assert videos.palavras_faladas(str(video)) == [(0.5, 0.9, "palavra1")]
    assert len(ouvidos) == 1
    # O arquivo que muda é ouvido de novo.
    video.write_bytes(b"video mudado")
    assert videos.palavras_faladas(str(video)) == [(0.5, 0.9, "palavra2")]
    # Só as últimas FALAS_GUARDADAS ficam.
    monkeypatch.setattr(videos, "FALAS_GUARDADAS", 2)
    for numero in range(3):
        (tmp_path / f"{numero}.mp4").write_bytes(b"x" * (numero + 1))
        videos.palavras_faladas(str(tmp_path / f"{numero}.mp4"))
    assert len(videos._falas_ouvidas) == 2
    ouvidos.clear()
    videos.palavras_faladas(str(tmp_path / "0.mp4"))
    assert len(ouvidos) == 1


def test_fala_em_trechos_para_o_claude_ler_a_aula(monkeypatch, tmp_path):
    # P288 3: a fala inteira de uma aula gravada, trecho por trecho, com o segundo de cada um (cursos_robo).
    import sys
    import types
    video = tmp_path / "aula.mkv"
    video.write_bytes(b"video")
    pedidos = []

    class Modelo:
        def __init__(self, nome, device, compute_type):
            pedidos.append((nome, device, compute_type))

        def transcribe(self, caminho, language, vad_filter):
            pedidos.append((language, vad_filter))
            trecho = lambda inicio, texto: types.SimpleNamespace(start=inicio, end=inicio + 3, text=texto)
            return iter([trecho(0.5, " Bem-vindos à aula."), trecho(4.0, "  "), trecho(6.2, " Primeiro passo.")]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    assert videos.fala_em_trechos(str(video)) == [(0.5, "Bem-vindos à aula."), (6.2, "Primeiro passo.")]
    assert pedidos == [(videos.MODELO_DA_FALA, "cpu", "int8"), ("pt", True)]
    assert videos.fala_em_trechos(str(tmp_path / "outra.mkv")) is None
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    assert videos.fala_em_trechos(str(video)) is None


def test_o_vao_grande_da_fala_da_aula_e_ouvido_de_novo(monkeypatch, tmp_path):
    # Aula 9:12, 01/01/2027: o reconhecimento de voz pulou duas janelas de 30 s seguidas, com a professora falando.
    import sys
    import types
    video = tmp_path / "aula.mkv"
    video.write_bytes(b"video")
    ouvidos, cortados, falha = [], [], []
    trecho = lambda inicio, fim, texto: types.SimpleNamespace(start=inicio, end=fim, text=texto)

    class Modelo:
        def __init__(self, nome, device, compute_type):
            pass

        def transcribe(self, caminho, language, vad_filter, **mais):
            ouvidos.append((caminho, mais))
            if caminho == str(video):
                return iter([trecho(0.5, 30.0, " Abre a conversa."), trecho(30.0, 82.4, " Olha o resumo."),
                             trecho(142.6, 160.0, " Manda os links.")]), None
            if falha:
                raise RuntimeError("sem memória")
            return iter([trecho(1.0, 20.0, " Confere a validade."), trecho(20.5, 58.0, " E se já esgotou.")]), None

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=Modelo))
    monkeypatch.setattr(videos, "duracao", lambda caminho: 165.0)
    monkeypatch.setattr(videos.subprocess, "run", lambda comando, **opcoes: cortados.append(comando))
    assert videos.fala_em_trechos(str(video)) == [(0.5, "Abre a conversa."), (30.0, "Olha o resumo."), (83.4, "Confere a validade."),
                                                 (102.9, "E se já esgotou."), (142.6, "Manda os links.")]
    # Só o pedaço do vão é cortado e ouvido, sem o texto de antes por perto.
    comando = cortados[0]
    assert len(cortados) == 1 and comando[comando.index("-ss") + 1] == "82.40" and comando[comando.index("-t") + 1] == "60.20"
    assert ouvidos[1] == (comando[-1], {"condition_on_previous_text": False})
    # O vão que não dá para ouvir de novo não perde o resto da fala.
    falha.append(True)
    assert videos.fala_em_trechos(str(video)) == [(0.5, "Abre a conversa."), (30.0, "Olha o resumo."), (142.6, "Manda os links.")]
    # O fim do arquivo também é um vão; a aula sem fala nenhuma não é ouvida duas vezes.
    assert videos._vaos_da_fala([(3.0, 9.0, "a")], 40.0) == [(9.0, 40.0)] and videos._vaos_da_fala([(21.0, 30.0, "a")], 40.0) == [(0.0, 21.0)]


def test_folhas_de_quadros_espalhados_para_o_claude(tmp_path):
    # P288 3: até `maximo` quadros do começo ao fim, 5 lado a lado por folha (a receita do ver_video.sh).
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        assert videos.folhas_de_quadros("nao_existe.mp4", str(tmp_path)) == 0
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=100:size=160x120:rate=2",
                    str(video)], check=True)
    pasta = tmp_path / "folhas"
    pasta.mkdir()
    # 100 s com até 10 quadros: um a cada 10 s, 5 por folha, 2 folhas de 5 x 80 px (e o espaço entre eles).
    assert videos.folhas_de_quadros(str(video), str(pasta), maximo=10, largura=80) == 2
    from PIL import Image
    with Image.open(pasta / "folha_01.jpg") as folha:
        assert folha.size[0] >= 5 * 80
    assert videos.folhas_de_quadros(str(tmp_path / "nao_existe.mp4"), str(pasta)) == 0
    # A folha das amostras: uma imagem só, com os quadros espalhados pelo vídeo inteiro.
    folha_unica = tmp_path / "amostra.jpg"
    assert videos.folha_de_quadros(str(video), str(folha_unica), quantos=4, largura=80) is True
    with Image.open(folha_unica) as folha:
        assert folha.size == (4 * 80, 60)
    assert videos.folha_de_quadros(str(tmp_path / "nao_existe.mp4"), str(tmp_path / "outra.jpg")) is False


def test_as_folhas_do_video_inteiro_nao_pulam_nada(tmp_path):
    # Pedido do Rafael (25/12/2026, 4h52): cada vídeo visto do começo ao fim, 2 quadros de cada segundo, 40 por folha.
    import shutil
    import subprocess
    assert videos.folhas_do_video_inteiro(str(tmp_path / "nao_existe.mp4"), str(tmp_path / "f")) == []
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    # Cinza nos 20 s da 1ª folha e branco nos 5 s da 2ª: nenhum pedaço fica de fora.
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=90x160:r=10:d=25", "-vf",
                    "drawbox=c=white:t=fill:enable='gte(t,20)'", str(video)], check=True)
    folhas = videos.folhas_do_video_inteiro(str(video), str(tmp_path / "f"), largura=40)
    assert [nome.rsplit("/", 1)[1] for nome in folhas] == ["f_1.jpg", "f_2.jpg"]
    from PIL import Image
    with Image.open(folhas[0]) as folha:
        assert folha.size[0] == 10 * 40 and 100 < folha.convert("L").getpixel((395, folha.size[1] - 5)) < 150
    with Image.open(folhas[1]) as folha:
        assert folha.convert("L").getpixel((20, 10)) > 220
    curto = tmp_path / "curto.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-t", "3", str(curto)], check=True)
    assert len(videos.folhas_do_video_inteiro(str(curto), str(tmp_path / "c"), largura=40)) == 1


def test_abertura_do_exemplo_com_a_passagem_de_uma_capa_para_a_outra(tmp_path):
    # P175 1: só a abertura, para o exemplo do painel; o 1º quadro é a capa da grade inteira e, em
    # `passagem` segundos, ela se desfaz na do vídeo aberto.
    import io
    import shutil
    import subprocess

    from PIL import Image
    if not shutil.which("ffmpeg"):
        return

    def png(cor):
        saida = io.BytesIO()
        Image.new("RGB", (720, 1280), cor).save(saida, "PNG")
        return saida.getvalue()

    destino = str(tmp_path / "abertura.mp4")
    assert videos.abertura_com_passagem(png((220, 30, 30)), png((30, 30, 220)), destino, 2, 0.3) == ""
    assert abs(videos.duracao(destino) - 2) < 0.1

    def vermelho(numero):
        saida = subprocess.run(["ffmpeg", "-v", "error", "-i", destino, "-vf", f"select=eq(n\\,{numero})",
                                "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        aberta = Image.open(io.BytesIO(saida)).convert("RGB")
        assert aberta.size == videos.TELA_DO_ARQUIVO
        return aberta.getpixel((540, 960))[0]

    assert vermelho(0) > 200 and 60 < vermelho(5) < 190 and vermelho(12) < 40 and vermelho(50) < 40
    assert videos.abertura_com_passagem(b"nao e imagem", png((0, 0, 0)), destino) == "a capa não é uma imagem que abre"


def test_passagem_entre_as_capas_so_com_o_tempo_dela():
    # Sem a passagem, a capa do resto cobre a do 1º quadro do 2º quadro em diante (P129); com ela, a
    # do resto entra aos poucos por cima (P175 1).
    corte = videos.comando_foto_e_miniatura("f.jpg", "v.mp4", "d.mp4", 2, 180, (576, 128), False, capa="c.png",
                                            capa_do_resto="r.png")
    assert "enable='gte(n,1)'" in corte[corte.index("-filter_complex") + 1]
    suave = videos.comando_foto_e_miniatura("f.jpg", "v.mp4", "d.mp4", 2, 180, (576, 128), False, capa="c.png",
                                            capa_do_resto="r.png", passagem=0.3)
    filtro = suave[suave.index("-filter_complex") + 1]
    assert "fade=t=in:st=0.0167:d=0.300:alpha=1" in filtro and "gte(n,1)" not in filtro


def test_a_miniatura_espera_a_frase_do_comeco_sair():
    # 24/12/2026: com a frase do começo de ponta a ponta no alto, a miniatura entra só depois dela.
    base = dict(foto="f.jpg", video="v.mp4", destino="d.mp4", segundos=1.5, miniatura=180, centro=(576, 128), com_audio=False)
    filtro = lambda comando: comando[comando.index("-filter_complex") + 1]
    de_sempre = filtro(videos.comando_foto_e_miniatura(**base))
    assert "[corpo][mini]overlay=x=864-w/2:y=192-h/2:shortest=1[comfoto]" in de_sempre and "gte(t," not in de_sempre
    depois = filtro(videos.comando_foto_e_miniatura(**base, espera_da_miniatura=2.0))
    assert "shortest=1:enable='gte(t,2.000)'[comfoto]" in depois and "fade=t=in:st=2.000:d=0.25:alpha=1[mini]" in depois
    # Com a miniatura que troca de foto, a 1ª entra na hora dela e as outras seguem na vez.
    trocando = filtro(videos.comando_foto_e_miniatura(**base, espera_da_miniatura=2.0, outras=("g.jpg",), troca=5.0))
    assert "enable='gte(t,2.000)*lt(t,5.000)'" in trocando and "enable='gte(t,2.000)*gte(t,5.000)'" in trocando
    assert trocando.count("fade=t=in:st=2.000") == 1



# --- As cores no celular (P204 1) ---

def _cadeias(comando):
    """{entrada: o filtro que começa nela} do -filter_complex de um comando do ffmpeg."""
    filtro = comando[comando.index("-filter_complex") + 1]
    return {parte.split("]", 1)[0] + "]": parte for parte in filtro.split(";") if parte.startswith("[")}


def test_cada_imagem_entra_na_tabela_do_hd_e_o_video_do_criador_fica_como_veio():
    # P204 1: o celular lê o vídeo em HD na tabela BT.709. Cada imagem (a capa, a do resto da
    # abertura, a miniatura e as outras fotos, a seta e a moldura) passa por ela antes de entrar no
    # vídeo, e o arquivo sai com a etiqueta; o vídeo do criador não passa por conversão nenhuma.
    comando = videos.comando_foto_e_miniatura(
        "f.jpg", "v.mp4", "d.mp4", 2, 180, (576, 128), True, seta="s.apng", centro_seta=(360, 900),
        capa="c.png", outras=["o.jpg"], troca=1.0, capa_do_resto="r.png", moldura="m.png", passagem=0.3)
    cadeias = _cadeias(comando)
    # A capa, a foto da miniatura, a seta, a outra foto, a capa do resto e a moldura.
    for entrada in ("[0:v]", "[2:v]", "[3:v]", "[5:v]", "[6:v]", "[7:v]"):
        assert videos.NA_TABELA_DO_HD in cadeias[entrada], entrada
    assert videos.NA_TABELA_DO_HD not in cadeias["[1:v]"] and "color_matrix" not in cadeias["[1:v]"]
    assert comando[-len(videos.ETIQUETA_DAS_CORES) - 3:-3] == videos.ETIQUETA_DAS_CORES
    so_a_miniatura = videos.comando_foto_e_miniatura("f.jpg", "v.mp4", "d.mp4", 2, 180, (576, 128), False)
    assert videos.NA_TABELA_DO_HD in _cadeias(so_a_miniatura)["[2:v]"]
    remontado = videos.comando_cortes_e_ritmo("v.mp4", [(0, 2, 1.0)], "d.mp4", False,
                                              [("t.png", 0, 1, 10, 10), ("l.png", 1, 2, 10, 10)])
    assert all(videos.NA_TABELA_DO_HD in _cadeias(remontado)[e] for e in ("[1:v]", "[2:v]"))
    assert "color_matrix" not in _cadeias(remontado)["[0:v]"]
    assert remontado[-len(videos.ETIQUETA_DAS_CORES) - 3:-3] == videos.ETIQUETA_DAS_CORES


def test_a_edicao_sai_em_1080_e_o_video_comprido_cabe_no_que_o_bot_manda(monkeypatch, tmp_path):
    # Escolha do Rafael (24/12/2026, P464 3): os lugares são pensados em 720x1280, e o arquivo sai em 1080x1920.
    assert [videos.px(medida) for medida in (0, 47, 180, 368, 720, 1280)] == [0, 71, 270, 552, 1080, 1920]
    # O vídeo de 15 s cabe de sobra e vai sem limite; o de 1 minuto leva a taxa máxima, e o arquivo fica abaixo de 50 MB.
    assert videos.taxa_que_cabe(15) == 0
    taxa = videos.taxa_que_cabe(62)
    assert 5000 < taxa < 6500 and (taxa + 128) * 1000 / 8 * 62 < 47 * 1024 * 1024
    base = dict(foto="f.jpg", video="v.mp4", destino="d.mp4", segundos=1.5, miniatura=180, centro=(576, 128), com_audio=False)
    assert "-maxrate" not in videos.comando_foto_e_miniatura(**base)
    comando = videos.comando_foto_e_miniatura(**base, taxa=taxa)
    assert comando[comando.index("-maxrate") + 1] == f"{taxa}k" and comando[comando.index("-bufsize") + 1] == f"{2 * taxa}k"
    # O pronto vai pouco comprimido: a Shopee comprime de novo, e o contorno do produto sumia (Rafael, 27/12/2026, 21h15).
    assert videos.QUALIDADE_DO_PRONTO <= 20 and comando[comando.index("-crf") + 1] == str(videos.QUALIDADE_DO_PRONTO)
    # A duração conta a capa, a cena da frase e o vídeo.
    pedidos = []
    monkeypatch.setattr(videos, "duracao", lambda caminho, timeout=30: 56.5)
    monkeypatch.setattr(videos, "imagem_abre", lambda caminho: True)
    monkeypatch.setattr(videos, "tem_audio", lambda caminho: False)
    monkeypatch.setattr(videos, "taxa_que_cabe", lambda segundos: pedidos.append(segundos) or 0)
    monkeypatch.setattr(videos.subprocess, "run", lambda comando, **k: SimpleNamespace(returncode=1))
    assert videos.com_foto_e_miniatura("v.mp4", b"foto", str(tmp_path / "d.mp4"), 1.5,
                                       cena={"video": "c.mp4", "som": "", "segundos": 2.0, "revela": 1.5}).startswith("o ffmpeg")
    assert pedidos == [60.0]


def test_cortes_e_ritmo_com_zoom_aproxima_o_trecho_em_9_por_16():
    # O corte do parado do vídeo de IA (P255 1): o trecho depois de cada corte entra com um zoom leve, para o pulo
    # parecer de propósito. Cada trecho já vai a 1080x1920 antes da emenda, e o recorte do zoom fica em 9:16 exato.
    zoom = "crop=990:1760,scale=1080:1920:flags=lanczos,setsar=1"
    assert videos.recorte_do_zoom(1.08) == zoom
    comando = videos.comando_cortes_e_ritmo("v.mp4", [(0, 3.59, 1.0, 1.0), (8.37, 13.29, 1.0, 1.08)], "d.mp4", True)
    filtro = comando[comando.index("-filter_complex") + 1]
    assert f"setpts=(PTS-STARTPTS)/1,{videos.FILTRO_DA_EDICAO},setsar=1[c0]" in filtro
    assert f"setpts=(PTS-STARTPTS)/1,{videos.FILTRO_DA_EDICAO},setsar=1,{zoom}[c1]" in filtro
    assert "concat=n=2:v=1:a=1" in filtro
    # Sem zoom em nenhum trecho, o comando é o de sempre (o do Editor 2).
    sem_zoom = videos.comando_cortes_e_ritmo("v.mp4", [(0, 2, 1.0)], "d.mp4", False)
    filtro = sem_zoom[sem_zoom.index("-filter_complex") + 1]
    assert "crop=" not in filtro and "setpts=(PTS-STARTPTS)/1[c0]" in filtro


def test_letreiro_animado_comeca_a_animacao_na_hora_em_que_entra():
    # P240 1: a caixa do alto com o pulinho (APNG) começa a animação no início dela; a parada (a legenda da fala)
    # vale o vídeo todo, sem atraso.
    remontado = videos.comando_cortes_e_ritmo("v.mp4", [(0, 9, 1.0)], "d.mp4", False,
                                              [("nome.apng", 4.3, 7.3, 10, 10), ("fala.png", 1.0, 3.0, 10, 900)])
    assert "setpts=PTS+4.300/TB" in _cadeias(remontado)["[1:v]"]
    assert "setpts" not in _cadeias(remontado)["[2:v]"]
    assert videos.animada(b"\x89PNG\r\n\x1a\n....IHDR....acTL....IDAT") is True
    assert videos.animada(b"\x89PNG\r\n\x1a\n....IHDR....IDAT....tEXtacTL") is False


def test_cores_das_imagens_no_video_como_o_celular_le(tmp_path):
    # P204 1, com o ffmpeg de verdade: lido na tabela do HD, como o celular lê, o rosa da capa e da
    # miniatura e o vermelho da moldura saem com a cor escolhida (antes, o rosa saía mais claro), o
    # arquivo leva a etiqueta e o vídeo do criador fica com as cores que veio.
    import io
    import json
    import shutil
    import subprocess

    from PIL import Image, ImageDraw
    if not shutil.which("ffmpeg"):
        return
    rosa, vermelho = (230, 90, 150), (220, 30, 40)

    def imagem(im, formato="PNG"):
        saida = io.BytesIO()
        im.save(saida, formato)
        return saida.getvalue()

    def quadro(video, segundo):
        saida = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", video, "-vf",
                                "scale=in_color_matrix=bt709:out_color_matrix=bt709,format=rgb24", "-frames:v", "1",
                                "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
        # O editado sai em 1080x1920, e os lugares são pensados em 720x1280.
        return Image.open(io.BytesIO(saida)).convert("RGB").resize((720, 1280), Image.BOX)

    def perto(cor, esperada, folga=6):
        return all(abs(a - b) <= folga for a, b in zip(cor, esperada))

    criador = str(tmp_path / "criador.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "smptehdbars=size=720x1280:rate=30:duration=2",
                    "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-crf", "16",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", criador], check=True)
    capa = Image.new("RGB", (720, 1280), (0, 0, 0))
    ImageDraw.Draw(capa).rectangle([0, 0, 719, 299], fill=rosa)
    moldura = Image.new("RGBA", videos.TELA_DO_ARQUIVO, (0, 0, 0, 0))
    ImageDraw.Draw(moldura).rectangle([videos.px(lado) for lado in (100, 900, 620, 1100)], outline=vermelho + (255,), width=30)
    destino = str(tmp_path / "editado.mp4")
    assert videos.com_foto_e_miniatura(criador, imagem(Image.new("RGB", (400, 400), rosa), "JPEG"), destino,
                                       segundos=1, capa=imagem(capa), moldura=imagem(moldura)) == ""
    etiqueta = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=color_space,color_primaries,"
         "color_transfer", "-of", "json", destino], capture_output=True, text=True).stdout)["streams"][0]
    assert etiqueta == {"color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709"}
    assert perto(quadro(destino, 0).getpixel((360, 150)), rosa)
    corpo, fonte = quadro(destino, 2.4), quadro(criador, 1.4)
    assert perto(corpo.getpixel((576, 128)), rosa) and perto(corpo.getpixel((110, 1000)), vermelho)
    for ponto in ((50, 400), (300, 400), (650, 400), (400, 1200)):
        assert perto(corpo.getpixel(ponto), fonte.getpixel(ponto), 4), ponto


# --- O volume do som de cada vídeo editado (P222 1) ---

def _som(caminho):
    """(volume em LUFS, pico em dBTP) do som do arquivo, pelo loudnorm do ffmpeg de verdade."""
    import json
    import re
    import subprocess
    saida = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", caminho, "-vn", "-af",
                            "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    dados = json.loads(re.findall(r"\{[^{}]*\}", saida)[-1])
    return float(dados["input_i"]), float(dados["input_tp"])


def _video_com_som(caminho, som, segundos=4):
    """Um vídeo cinza com o som que o lavfi faz (som: a fonte de áudio do lavfi)."""
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s=360x640:d={segundos}",
                    "-f", "lavfi", "-i", som, "-shortest", "-c:v", "libx264", "-c:a", "aac", "-b:a", "128k", caminho],
                   check=True)


def test_o_trecho_sem_som_nenhum_no_meio_do_video(monkeypatch, tmp_path):
    # O vídeo parado para carregar grava o silêncio do aparelho; a fala baixinha e o barulho do lugar não contam.
    import shutil
    import subprocess
    dito = (b"[silencedetect @ 0x55] silence_start: -0.002\n[silencedetect @ 0x55] silence_end: 4.1 | silence_duration: 4.1\n"
            b"[silencedetect @ 0x55] silence_start: 59.6\n[silencedetect @ 0x55] silence_end: 193.84 | silence_duration: 134.24\n"
            b"[silencedetect @ 0x55] silence_start: 1506\n")
    respostas = [subprocess.CompletedProcess([], 0, b"", dito), subprocess.CompletedProcess([], 0, b"", b"size=N/A"),
                 subprocess.CompletedProcess([], 1, b"", b"silence_start: 1"), OSError()]

    def ffmpeg(comando, **_opcoes):
        assert f"silencedetect=noise={videos.NIVEL_SEM_SOM_DB}dB:d=10" in comando
        resposta = respostas.pop(0)
        if isinstance(resposta, OSError):
            raise resposta
        return resposta

    with monkeypatch.context() as mudo:
        mudo.setattr(videos.subprocess, "run", ffmpeg)
        assert videos.trechos_sem_som("aula.mkv") == [(0.0, 4.1), (59.6, 193.84), (1506.0, None)]
        assert videos.trechos_sem_som("aula.mkv") == []
        assert videos.trechos_sem_som("aula.mkv") is None and videos.trechos_sem_som("aula.mkv") is None
    if not shutil.which("ffmpeg"):
        return
    # Um som baixo (-46 dB), 3 s de silêncio e o som de novo.
    com_buraco = str(tmp_path / "com_buraco.mp4")
    _video_com_som(com_buraco, "sine=frequency=440:duration=9:sample_rate=44100,volume=0.04,volume=0:enable='between(t,3,6)'", 9)
    (inicio, fim), = videos.trechos_sem_som(com_buraco, minimo=2)
    assert abs(inicio - 3) < 0.2 and abs(fim - 6) < 0.2


def test_volume_do_som_em_lufs_e_o_ganho_sem_estourar(tmp_path):
    # Escolha do Rafael (13/11, P222 1): o som de cada vídeo editado vai ao volume das nossas músicas. A medida é a
    # das redes (LUFS), e o som que sobe passa pelo limitador, sem estourar.
    import io
    import shutil
    import subprocess

    from PIL import Image
    if not shutil.which("ffmpeg"):
        return
    baixo, alto = str(tmp_path / "baixo.mp4"), str(tmp_path / "alto.mp4")
    _video_com_som(baixo, "sine=frequency=440:duration=4:sample_rate=44100,volume=0.1")
    _video_com_som(alto, "sine=frequency=440:duration=4:sample_rate=44100,volume=0.316")
    medido_baixo, medido_alto = videos.volume_do_som(baixo), videos.volume_do_som(alto)
    assert abs((medido_alto - medido_baixo) - 10.0) < 0.5
    # Sem a trilha de áudio, no silêncio ou no arquivo que não abre, não há medida (o vídeo fica como veio).
    mudo, silencio = str(tmp_path / "mudo.mp4"), str(tmp_path / "silencio.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=360x640:d=2", mudo], check=True)
    _video_com_som(silencio, "anullsrc=channel_layout=stereo:sample_rate=44100", 2)
    assert videos.volume_do_som(mudo) is None and videos.volume_do_som(silencio) is None
    assert videos.volume_do_som(str(tmp_path / "nao_existe.mp4")) is None
    # O ganho leva o som até onde se pede: +6 dB no baixinho.
    saida = io.BytesIO()
    Image.new("RGB", (400, 400), (200, 120, 40)).save(saida, "JPEG")
    foto, destino = saida.getvalue(), str(tmp_path / "editado.mp4")
    assert videos.com_foto_e_miniatura(baixo, foto, destino, segundos=1, ganho=6.0) == ""
    assert abs(_som(destino)[0] - (medido_baixo + 6.0)) < 1.0
    # Com picos que estourariam (+10 dB num som que já chega perto do máximo), o limitador os segura abaixo de 0.
    picos = str(tmp_path / "picos.mp4")
    _video_com_som(picos, "aevalsrc=0.02*sin(2*PI*440*t)+0.9*lt(mod(t\\,1)\\,0.002):s=44100:d=4")
    assert videos.com_foto_e_miniatura(picos, foto, destino, segundos=1, ganho=10.0) == ""
    assert _som(destino)[1] < 0.0


def test_o_ganho_entra_no_som_do_video_e_nao_na_musica():
    # P222 1: o som do vídeo sobe ou desce o ganho, e o que sobe passa pelo limitador; a música de fundo, que já
    # está no volume certo, fica como está.
    def filtro(comando):
        return comando[comando.index("-filter_complex") + 1]

    base = dict(foto="f.jpg", video="v.mp4", destino="d.mp4", segundos=2, miniatura=180, centro=(576, 128),
                com_audio=True)
    assert (f"volume=6.00dB,alimiter=limit={videos.PICO_DO_SOM}:level=disabled[som]"
            in filtro(videos.comando_foto_e_miniatura(**base, ganho=6.0)))
    assert "volume=-4.00dB[som]" in filtro(videos.comando_foto_e_miniatura(**base, ganho=-4.0))
    assert "volume=" not in filtro(videos.comando_foto_e_miniatura(**base))
    assert "volume=" not in filtro(videos.comando_foto_e_miniatura(**base, musica="m.m4a", total=10.0, ganho=6.0))


def test_juntar_as_partes_do_video_de_ia_de_16_s(tmp_path):
    # P246 1: quando o Flow baixa só a continuação do Estender, a original e a continuação viram um vídeo só, a
    # original primeiro, no tamanho dela e com o som das duas.
    import shutil
    import subprocess
    destino = str(tmp_path / "juntos.mp4")
    assert videos.juntar([str(tmp_path / "nao_existe.mp4")], destino) == "a 1ª parte não é um vídeo que abre"
    if not shutil.which("ffmpeg"):
        return

    def gravar(nome, tamanho, som=True):
        caminho = str(tmp_path / nome)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        f"color=c=red:size={tamanho}:rate=24:duration=2",
                        *(["-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-map", "0:v", "-map", "1:a"]
                          if som else []), "-shortest", caminho], check=True)
        return caminho
    original, continuacao = gravar("original.mp4", "360x640"), gravar("continuacao.mp4", "720x1280")
    pastas = {p.name for p in tmp_path.iterdir() if p.is_dir()}
    assert videos.juntar([original, continuacao], destino) == ""
    assert abs(videos.duracao(destino) - 4.0) < 0.3
    assert asyncio.run(videos.dimensoes(destino)) == (360, 640) and videos.tem_audio(destino)
    # Uma parte sem som: o vídeo sai inteiro, sem som.
    assert videos.juntar([original, gravar("muda.mp4", "360x640", som=False)], destino) == ""
    assert abs(videos.duracao(destino) - 4.0) < 0.3 and not videos.tem_audio(destino)
    # A pasta de trabalho do ffmpeg não fica para trás.
    assert {p.name for p in tmp_path.iterdir() if p.is_dir()} == pastas


def test_sem_som_so_nos_trechos(tmp_path):
    # P444 1: a marca falada no vídeo de IA fica muda só no trecho dela; o resto do som e a duração ficam iguais.
    import shutil
    destino = str(tmp_path / "sem_marca.mp4")
    assert videos.sem_som_nos_trechos(str(tmp_path / "x.mp4"), [], destino) == "sem trecho para deixar mudo"
    assert videos.sem_som_nos_trechos(str(tmp_path / "x.mp4"), [(1, 2)], destino) == "o vídeo não tem som"
    if not shutil.which("ffmpeg"):
        return
    original = str(tmp_path / "apito.mp4")
    _video_com_som(original, "sine=frequency=440:duration=4")
    pastas = {p.name for p in tmp_path.iterdir() if p.is_dir()}
    assert videos.sem_som_nos_trechos(original, [(1.0, 1.5), (2.5, 3.0)], destino) == ""
    volumes = videos.som_por_janela(destino, janela=0.25)
    # As janelas de 1,0 a 1,5 s e de 2,5 a 3,0 s ficam mudas; as de fora, com o apito.
    assert all(volumes[i] < -60 for i in (4, 5, 10, 11)), volumes
    assert all(volumes[i] > -40 for i in (0, 1, 2, 7, 8, 13, 14)), volumes
    assert abs(videos.duracao(destino) - videos.duracao(original)) < 0.1
    assert asyncio.run(videos.dimensoes(destino)) == asyncio.run(videos.dimensoes(original))
    # A pasta de trabalho do ffmpeg não fica para trás.
    assert {p.name for p in tmp_path.iterdir() if p.is_dir()} == pastas


def test_desenho_dos_pontos_e_o_mesmo_video_pela_assinatura():
    # P307: cada quadro vira um desenho de 64 bits (cada ponto comparado com o da direita); o quadro liso não tem.
    degraus = [coluna * 20 for _linha in range(8) for coluna in range(9)]
    assert videos.desenho_dos_pontos(degraus) == "0" * 16
    assert videos.desenho_dos_pontos(degraus[::-1]) == "f" * 16
    assert videos.desenho_dos_pontos([128] * 72) is None and videos.desenho_dos_pontos(degraus[:10]) is None
    # O ruído da compressão (vizinhos quase iguais) não vira bit; o quadro de listras tem desenho, sem bit nenhum.
    listras = [(200 if linha % 2 else 0) + (coluna % 2) * 2 for linha in range(8) for coluna in range(9)]
    assert videos.desenho_dos_pontos(listras) == "0" * 16
    quatro = "20.0;" + ";".join(["f0f0f0f0f0f0f0f0"] * 4)
    assert videos.mesmo_video(quatro, "20.4;" + ";".join(["f0f0f0f0f0f0f0f1"] * 4))       # recomprimido
    assert not videos.mesmo_video(quatro, "22.0;" + ";".join(["f0f0f0f0f0f0f0f0"] * 4))   # outra duração
    um_diferente = "20.0;f0f0f0f0f0f0f0f0;f0f0f0f0f0f0f0f0;f0f0f0f0f0f0f0f0;0f0f0f0f0f0f0f0f"
    dois_diferentes = "20.0;f0f0f0f0f0f0f0f0;f0f0f0f0f0f0f0f0;0f0f0f0f0f0f0f0f;0f0f0f0f0f0f0f0f"
    assert videos.mesmo_video(quatro, um_diferente) and not videos.mesmo_video(quatro, dois_diferentes)
    # Os quadros lisos ficam de fora; com menos de 2 para comparar, não é o mesmo.
    assert videos.mesmo_video("20.0;f0f0f0f0f0f0f0f0;-;f0f0f0f0f0f0f0f0;-", quatro)
    assert not videos.mesmo_video("20.0;f0f0f0f0f0f0f0f0;-;-;-", quatro)
    assert not videos.mesmo_video("", quatro) and not videos.mesmo_video(None, quatro)
    assert not videos.mesmo_video("x;y", quatro)


def test_assinatura_reconhece_o_mesmo_video_noutro_arquivo(tmp_path):
    # P307, com o ffmpeg de verdade: o mesmo vídeo recomprimido e noutro tamanho tem a mesma assinatura; outro vídeo
    # (o mesmo desenho espelhado), não. O vídeo de uma cor só não tem assinatura.
    import shutil
    import subprocess
    assert videos.assinatura_do_video(str(tmp_path / "nao_existe.mp4")) is None
    if not shutil.which("ffmpeg"):
        return

    def gravar(nome, *filtro, origem="testsrc=duration=6:size=320x568:rate=10"):
        caminho = str(tmp_path / nome)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", origem, *filtro, caminho], check=True)
        return caminho

    original = videos.assinatura_do_video(gravar("original.mp4"))
    copia = videos.assinatura_do_video(gravar("copia.mp4", "-vf", "scale=160:284", "-crf", "35"))
    espelhado = videos.assinatura_do_video(gravar("espelhado.mp4", "-vf", "hflip"))
    assert original and copia and espelhado
    assert videos.mesmo_video(original, copia) and not videos.mesmo_video(original, espelhado)
    assert videos.assinatura_do_video(gravar("liso.mp4", origem="color=c=blue:size=64x64:rate=10:duration=3")) is None


def _tela_da_aula(desenho=(), tamanho=(320, 180)):
    """Uma tela branca de mentira com os retângulos pretos de desenho (um slide, um item, o mouse)."""
    from PIL import Image, ImageDraw
    imagem = Image.new("RGB", tamanho, "white")
    pincel = ImageDraw.Draw(imagem)
    for caixa in desenho:
        pincel.rectangle(caixa, fill="black")
    return imagem


def test_fotos_da_tela_nova_quando_para_e_a_ultima_imagem_da_de_antes(tmp_path):
    # P331 1: foto em cada tela nova que para (o slide, o item que apareceu nele), com a última imagem da tela de antes
    # quando ela mudou depois da foto (o item piscando, que não parou); o mouse andando na mesma tela não vira foto. O
    # vídeo é olhado de segundo em segundo (pedido do Rafael, 28/11/2026).
    assert videos.FOTO_A_CADA == 1
    titulo, item, outro, fim = (10, 10, 310, 40), (170, 100, 300, 115), (10, 10, 160, 170), (10, 100, 310, 170)
    novo_item = (170, 60, 310, 75)
    amostras = []
    for segundo in range(0, 200, videos.FOTO_A_CADA):
        if segundo < 20:
            desenho = [titulo]
        elif segundo < 30:
            desenho = [titulo] + ([item] if segundo % 2 else [])
        elif segundo < 130:
            x = 200 + segundo % 40
            desenho = [outro, (x, 152, x + 2, 154)] + ([novo_item] if segundo >= 80 else [])
        else:
            desenho = [titulo, fim]
        amostras.append((segundo, _tela_da_aula(desenho)))
    pasta = tmp_path / "aula"
    pasta.mkdir()
    fotos = videos.fotos_da_tela("aula.mkv", str(pasta), amostras=amostras)
    assert [segundo for segundo, _nome in fotos] == [0, 29, 30, 80, 130]
    assert sorted(os.listdir(pasta)) == [nome for _segundo, nome in fotos]
    tipos = [tipo for _s, _i, tipo in videos.escolher_as_fotos(amostras)]
    assert tipos == ["nova", "antes", "nova", "nova", "nova"]


def test_fotos_da_tela_a_mudanca_pequena_que_para_a_cada_5_s(tmp_path):
    # Pedido do Rafael (28/11/2026): a palavra que aparece na tela (pequena, menos que uma tela nova) também vira foto
    # quando para, no máximo uma a cada FOTO_PEQUENA s (5 s desde a P337 1, a comparação mais sensível); uma a cada 6 s
    # dá uma foto a cada palavra.
    assert videos.FOTO_PEQUENA == 5
    amostras = []
    for segundo in range(0, 66):
        palavras = [(20 + 30 * (numero - 1), 60, 39 + 30 * (numero - 1), 79) for numero in range(1, segundo // 6 + 1)]
        amostras.append((segundo, _tela_da_aula([(10, 10, 310, 30)] + palavras)))
    pasta = tmp_path / "aula"
    pasta.mkdir()
    fotos = videos.fotos_da_tela("aula.mkv", str(pasta), amostras=amostras)
    assert [segundo for segundo, _nome in fotos] == list(range(0, 61, 6))
    assert [tipo for _s, _i, tipo in videos.escolher_as_fotos(amostras)] == ["nova"] + ["pequena"] * 10


def _com_a_camera_no_canto(segundo, desenho):
    """A tela da aula com a câmera de quem dá a aula num canto, mexendo a cada segundo (outro tom de cinza)."""
    from PIL import ImageDraw
    imagem = _tela_da_aula(desenho)
    cinza = 30 if segundo == 0 else 120 + (segundo % 2) * 100
    ImageDraw.Draw(imagem).rectangle((250, 10, 309, 59), fill=(cinza, cinza, cinza))
    return imagem


def test_fotos_da_tela_o_numero_que_aparece_com_a_camera_mexendo_no_canto(monkeypatch):
    # P337 1 (a comparação mais sensível): o número que aparece no slide por 4 s vira foto mesmo com a câmera de quem
    # dá a aula mexendo no canto; antes, a câmera, que não para, segurava a foto até a de um minuto, e o número que
    # sumia antes dela ficava de fora. A câmera sozinha continua dando só a foto de um minuto.
    titulo, numero = (10, 10, 230, 30), (150, 120, 169, 134)

    def fotos(com_numero):
        amostras = [(segundo, _com_a_camera_no_canto(segundo, [titulo] + ([numero] if com_numero and
                                                                          40 <= segundo < 44 else [])))
                    for segundo in range(0, 130)]
        return [(segundo, tipo) for segundo, _imagem, tipo in videos.escolher_as_fotos(amostras)]

    assert (40, "pequena") in fotos(True)
    assert fotos(False) == [(0, "nova"), (60, "parada"), (121, "parada")]
    # Sem a parte que não para de mexer (como antes), o número ficava sem foto.
    monkeypatch.setattr(videos, "VIVA_DESDE", 10 ** 6)
    assert [segundo for segundo, _tipo in fotos(True)] == [0, 60, 121]


def test_fotos_da_tela_a_tela_que_volta_nao_vira_foto_repetida(tmp_path):
    # Pedido do Rafael (28/11/2026): o slide e o programa, um depois do outro, ficam com uma foto cada; a tela igual à
    # de uma foto que já ficou não vira outra, e o número delas vai ao aula.json com o das candidatas.
    slide, programa, outro = [(10, 10, 310, 40)], [(10, 10, 160, 170)], [(10, 10, 310, 40), (10, 100, 310, 170)]
    amostras = [(segundo, _tela_da_aula(slide if segundo < 30 or 60 <= segundo < 90 else
                                        programa if segundo < 120 else outro)) for segundo in range(0, 150)]
    pasta = tmp_path / "aula"
    pasta.mkdir()
    numeros = {}
    fotos = videos.fotos_da_tela("aula.mkv", str(pasta), amostras=amostras, numeros=numeros)
    assert [segundo for segundo, _nome in fotos] == [0, 30, 120]
    assert numeros == {"candidatas": 3, "repetidas": 2, "cortadas": []}
    assert sorted(os.listdir(pasta)) == [nome for _segundo, nome in fotos]


def test_fotos_da_tela_uma_por_minuto_na_mudanca_que_nao_para(tmp_path):
    # P331 1: a pessoa se mexendo num canto (mudança que não para) dá uma foto por minuto, não uma a cada mudança.
    canto = (250, 10, 289, 39)
    amostras = [(segundo, _tela_da_aula([(10, 100, 310, 170)] + ([canto] if segundo % 2 == 0 else [])))
                for segundo in range(0, 181, videos.FOTO_A_CADA)]
    assert [segundo for segundo, _nome in videos.fotos_da_tela("aula.mkv", str(tmp_path), amostras=amostras)] == [
        0, 61]


def test_fotos_da_tela_no_limite_por_minuto_as_novas_primeiro():
    # A trava de FOTOS_POR_MINUTO em média, só para o vídeo com defeito (pedido do Rafael, 28/11/2026: o servidor não
    # pode lotar); passado dela, saem primeiro as de um minuto, depois as da mudança pequena, e do tipo que não cabe
    # inteiro ficam as mais espalhadas.
    # Desde a P337 1, 30 por minuto: a aula de tela gravada (o app rolando) passava das 20.
    assert videos.FOTOS_POR_MINUTO == 30
    novas = [(segundo, f"tela_{segundo:06d}.jpg", "nova") for segundo in range(0, 60)]
    assert [foto[0] for foto in videos.no_limite(novas, 60)] == list(range(0, 60, 2))
    antes = [(segundo, f"tela_{segundo:06d}.jpg", "antes") for segundo in (40, 41, 42, 43)]
    pequenas = [(segundo, f"tela_{segundo:06d}.jpg", "pequena") for segundo in (45, 46, 47, 48)]
    paradas = [(segundo, f"tela_{segundo:06d}.jpg", "parada") for segundo in (50, 51, 52, 53)]
    ficam = videos.no_limite(novas[:25] + antes + pequenas + paradas, 60)
    assert ficam == sorted(novas[:25] + antes + pequenas[:1])
    assert videos.no_limite(novas[:30], 60) == novas[:30]


def test_fotos_da_tela_cortadas_pela_trava_vao_para_o_claude_puxar(tmp_path):
    # P337 1: a foto que passa da trava sai da pasta, mas o segundo dela vai nos números, para o telas.txt dizer onde
    # o Claude puxa do vídeo de todos os segundos.
    amostras = [(segundo, _tela_da_aula([(10, 10 + 2 * segundo, 310, 12 + 2 * segundo)])) for segundo in range(0, 60)]
    pasta = tmp_path / "aula"
    pasta.mkdir()
    numeros = {}
    fotos = videos.fotos_da_tela("aula.mkv", str(pasta), amostras=amostras, numeros=numeros)
    assert len(fotos) == videos.FOTOS_POR_MINUTO and numeros["candidatas"] > len(fotos)
    assert len(numeros["cortadas"]) == numeros["candidatas"] - len(fotos)
    assert not set(numeros["cortadas"]) & {segundo for segundo, _nome in fotos}
    assert sorted(os.listdir(pasta)) == [nome for _segundo, nome in fotos]


def test_fotos_da_tela_de_quem_fala_para_a_camera_uma_por_minuto(tmp_path):
    # P331 1: a imagem que não para de mexer (a pessoa falando para a câmera) não assenta: uma foto por minuto, como na
    # mudança que não para, e não uma a cada segundo; a última imagem, igual à de uma foto, não vira outra.
    mexe = (0, 20, -20)
    amostras = [(segundo, _tela_da_aula([(100 + mexe[segundo % 3], 30, 220 + mexe[segundo % 3], 170)]))
                for segundo in range(0, 130, videos.FOTO_A_CADA)]
    pasta = tmp_path / "aula"
    pasta.mkdir()
    numeros = {}
    fotos = videos.fotos_da_tela("aula.mkv", str(pasta), amostras=amostras, numeros=numeros)
    assert [segundo for segundo, _nome in fotos] == [0, 61, 122]
    assert numeros == {"candidatas": 3, "repetidas": 1, "cortadas": []}


def test_prazo_das_fotos_pela_duracao_da_aula(monkeypatch):
    # A aula de horas é olhada até o fim (pedido do Rafael, 28/11/2026): o prazo cresce com a duração.
    monkeypatch.setattr(videos, "duracao", lambda caminho: 3 * 3600)
    assert videos.prazo_das_fotos("aula.mkv") == 3 * 3600 * videos.PRAZO_POR_SEGUNDO
    monkeypatch.setattr(videos, "duracao", lambda caminho: 0.0)
    assert videos.prazo_das_fotos("aula.mkv") == videos.PRAZO_DAS_FOTOS


def test_folhas_das_fotos_com_o_minuto_de_cada_uma(tmp_path, monkeypatch):
    for segundo in (0, 28, 75, 3725):
        _tela_da_aula().save(tmp_path / f"tela_{segundo:06d}.jpg")
    fotos = [(segundo, f"tela_{segundo:06d}.jpg") for segundo in (0, 28, 75, 3725)]
    monkeypatch.setattr(videos, "ALTURA_DA_FOLHA", 2 * (180 + videos.FAIXA_DO_MINUTO))
    assert videos.folhas_das_fotos(fotos, str(tmp_path)) == [("telas_001.jpg", [0, 28]), ("telas_002.jpg", [75, 3725])]
    from PIL import Image
    with Image.open(tmp_path / "telas_001.jpg") as folha:
        assert folha.size == (320, 2 * (180 + videos.FAIXA_DO_MINUTO))
    assert [videos.minuto_do_video(s) for s in (0, 75, 3725)] == ["00:00", "01:15", "1:02:05"]


def test_amostras_da_tela_recortadas_no_video(tmp_path):
    import shutil
    import subprocess
    assert list(videos.amostras_da_tela(str(tmp_path / "nao_existe.mkv"))) == []
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=7:size=320x240:rate=10",
                    str(video)], check=True)
    assert videos.tamanho_do_quadro(str(video)) == (320, 240)
    amostras = list(videos.amostras_da_tela(str(video), (10, 21, 101, 60)))
    assert [segundo for segundo, _imagem in amostras] == list(range(0, 7, videos.FOTO_A_CADA))
    assert {imagem.size for _segundo, imagem in amostras} == {(100, 60)}


# --- O vídeo grande no Telegram (o clone de 21/12/2026, 10:38) ---

def _grande(monkeypatch, tmp_path, bytes_a_mais=1):
    monkeypatch.setattr(videos, "GRANDE_PARA_O_TELEGRAM", 10)
    video = tmp_path / "grande.mp4"
    video.write_bytes(b"v" * (10 + bytes_a_mais))
    monkeypatch.setattr(videos, "medidas_na_tela", lambda caminho: (1080, 1920))
    monkeypatch.setattr(videos, "duracao", lambda caminho: 14.6)
    monkeypatch.setattr(videos, "capa_do_envio", lambda caminho: b"jpeg")
    return str(video)


def test_video_grande_vai_com_as_medidas_e_a_capa(monkeypatch, tmp_path):
    # Acima de 10 MB o Telegram não mede o arquivo: sem as medidas, ele sai quadrado, com 0 segundo e sem capa.
    video = _grande(monkeypatch, tmp_path)
    medidas = rodar(videos.para_o_telegram(video))
    capa = medidas.pop("thumbnail")
    assert medidas == {"width": 1080, "height": 1920, "duration": 15}
    assert (capa.data, capa.filename) == (b"jpeg", "capa.jpg")
    da_conta = rodar(videos.para_o_telethon(video))
    atributo, = da_conta["attributes"]
    assert (atributo.w, atributo.h, atributo.duration, atributo.supports_streaming) == (1080, 1920, 15, True)
    assert da_conta["thumb"] == b"jpeg"


def test_video_que_o_telegram_mede_sozinho_vai_como_sempre(monkeypatch, tmp_path):
    video = _grande(monkeypatch, tmp_path, bytes_a_mais=0)
    assert rodar(videos.para_o_telegram(video)) == rodar(videos.para_o_telethon(video)) == {}
    assert rodar(videos.para_o_telegram(str(tmp_path / "nao_existe.mp4"))) == {}


def test_video_grande_que_nao_da_para_ler_vai_sem_as_medidas(monkeypatch, tmp_path):
    video = _grande(monkeypatch, tmp_path)
    monkeypatch.setattr(videos, "medidas_na_tela", lambda caminho: (0, 0))
    monkeypatch.setattr(videos, "duracao", lambda caminho: 0.0)
    monkeypatch.setattr(videos, "capa_do_envio", lambda caminho: b"")
    assert rodar(videos.para_o_telegram(video)) == rodar(videos.para_o_telethon(video)) == {}


def test_capa_do_envio_e_um_jpeg_pequeno(tmp_path):
    import io
    import shutil
    import subprocess

    from PIL import Image
    assert videos.capa_do_envio(str(tmp_path / "nao_existe.mp4")) == b""
    if not shutil.which("ffmpeg"):
        return
    for segundos in ("2", "0.2"):                          # o vídeo mais curto que o meio segundo da capa também
        video = tmp_path / f"v{segundos}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc=duration={segundos}:size=720x1280:rate=10",
                        str(video)], check=True)
        capa = videos.capa_do_envio(str(video))
        with Image.open(io.BytesIO(capa)) as imagem:
            assert (imagem.format, imagem.size) == ("JPEG", (180, 320))
        assert len(capa) < 200 * 1024                      # o teto do Telegram para a capa


# O vídeo que já está no Telegram vai pelo id dele, sem arquivo para medir.
IDS_DO_TELEGRAM = {"video_id", "file_id_guardado"}
MANDAM_VIDEO = {"send_video": "para_o_telegram", "answer_video": "para_o_telegram", "send_file": "para_o_telethon"}


def _envios_de_video():
    """(o arquivo, o envio, o que ele leva em **) de cada um; o nome de uma variável (**medidas) vale pelo que a função pôs nela antes."""
    for caminho in sorted(glob.glob(os.path.join(PASTA, "*.py"))):
        with open(caminho, encoding="utf-8") as arquivo:
            arvore = ast.parse(arquivo.read())
        for funcao in ast.walk(arvore):
            if not isinstance(funcao, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            postos = {}
            for no in ast.walk(funcao):
                if isinstance(no, ast.Assign):
                    alvo, valor = no.targets[0], no.value
                    juntos = zip(alvo.elts, valor.elts) if isinstance(alvo, ast.Tuple) and isinstance(valor, ast.Tuple) else [(alvo, valor)]
                    postos.update({nome.id: ast.unparse(posto) for nome, posto in juntos if isinstance(nome, ast.Name)})
            for no in ast.walk(funcao):
                if isinstance(no, ast.Call) and getattr(no.func, "attr", "") in MANDAM_VIDEO:
                    soltos = [ast.unparse(chave.value) for chave in no.keywords if chave.arg is None]
                    yield os.path.basename(caminho), no, [postos.get(solto, solto) for solto in soltos]


def test_todo_envio_de_video_do_disco_leva_as_medidas():
    faltam, conferidos = [], 0
    for nome, no, soltos in _envios_de_video():
        video = next((chave.value for chave in no.keywords if chave.arg in ("video", "file")), None)
        if isinstance(video, ast.Name) and video.id in IDS_DO_TELEGRAM:
            continue
        conferidos += 1
        if not any(MANDAM_VIDEO[no.func.attr] in solto for solto in soltos):
            faltam.append(f"{nome}:{no.lineno}")
    assert not faltam, f"mande com **await videos.para_o_telegram(caminho): {faltam}"
    assert conferidos >= 18


def test_acha_a_imagem_sem_as_bordas_pretas_do_video(tmp_path):
    if not shutil.which("ffmpeg"):
        pytest.skip("sem o ffmpeg nesta máquina")
    # O vídeo quadrado colado no meio de uma tela em pé, como muitos da fonte.
    caminho = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=size=180x180:rate=10:duration=3",
                    "-vf", "pad=180:320:0:70:black", "-pix_fmt", "yuv420p", caminho], check=True)
    largura, altura, x, y, ate_x, ate_y = videos.imagem_sem_as_bordas(caminho)
    assert (largura, altura) == (180, 320) and x <= 2 and ate_x >= 178
    assert abs(y - 70) <= 4 and abs(ate_y - 250) <= 4
    assert videos.imagem_sem_as_bordas(str(tmp_path / "nada.mp4")) is None


def test_a_borda_preta_fina_do_video_sai_na_edicao_normal(tmp_path):
    # Na amostra do chinelo (24/12/2026), o vídeo da fonte trazia uns 4 px pretos do lado, e eles iam ao vídeo pronto.
    if not shutil.which("ffmpeg"):
        pytest.skip("sem ffmpeg")
    import io

    from PIL import Image
    caminho, pronto = str(tmp_path / "borda.mp4"), str(tmp_path / "pronto.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=352x640:r=30:d=2", "-vf",
                    "pad=360:640:4:0:color=black", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", caminho], check=True)
    assert videos.tela_720p(caminho) == videos.FILTRO_720P and videos.recorte_lembrado(caminho) is None
    recorte = videos.recorte_da_tela(caminho)
    assert recorte and videos.tela_720p(caminho) == f"crop={recorte},{videos.ENCHE_A_TELA_720P}"
    assert videos.tela_da_edicao(caminho) == f"crop={recorte},{videos.ENCHE_A_TELA_DA_EDICAO}"
    foto = io.BytesIO()
    Image.new("RGB", (400, 400), (200, 90, 90)).save(foto, "JPEG")
    assert videos.com_foto_e_miniatura(caminho, foto.getvalue(), pronto, segundos=1) == ""
    # Com os textos na tela, o Normal passa antes pela remontagem.
    com_textos = str(tmp_path / "com_textos.mp4")
    assert videos.com_cortes_e_ritmo(caminho, [(0.0, 2.0, 1.0)], com_textos) == ""
    for arquivo, segundo in ((caminho, 1.0), (pronto, 2.0), (com_textos, 1.0)):
        quadro = Image.open(io.BytesIO(videos.quadro_na_tela(arquivo, segundo))).convert("L")
        assert quadro.size == (720, 1280) and min(quadro.getpixel((x, 900)) for x in (0, 2, 717, 719)) > 90, arquivo
    # A mesma imagem com outro som leva o mesmo recorte, sem medir de novo.
    copia = str(tmp_path / "copia.mp4")
    shutil.copy(caminho, copia)
    videos.mesmo_recorte(caminho, copia)
    assert videos.recorte_lembrado(copia) == recorte


def test_o_ponto_do_video_na_tela(monkeypatch):
    # O vídeo em pé enche a tela; o quadrado fica no meio dela, com as faixas pretas em cima e embaixo.
    monkeypatch.setattr(videos, "medidas_na_tela", lambda caminho: (360, 640))
    assert videos.na_tela("v.mp4", 50, 48) == [360, 614]
    monkeypatch.setattr(videos, "medidas_na_tela", lambda caminho: (500, 500))
    assert videos.na_tela("v.mp4", 0, 0) == [0, 280] and videos.na_tela("v.mp4", 100, 100) == [720, 1000]
    monkeypatch.setattr(videos, "medidas_na_tela", lambda caminho: (0, 0))
    assert videos.na_tela("v.mp4", 50, 50) is None


def test_cada_medida_do_mesmo_video_e_feita_uma_vez_so_ate_ele_mudar(monkeypatch, tmp_path):
    # P447 1: a música, a narração e a montagem perguntam pelo mesmo vídeo; a conta é feita uma vez, também com duas
    # perguntas ao mesmo tempo, e o arquivo que muda é medido de novo. O que não deu para medir é tentado de novo.
    import threading
    medidos, liberado = [], threading.Event()

    def medir(caminho, prazo):
        medidos.append(caminho)
        liberado.wait(5)
        return None if len(medidos) == 1 else -20.0
    monkeypatch.setattr(videos, "_medir_o_volume", medir)
    video = tmp_path / "v.mp4"
    video.write_bytes(b"video")
    liberado.set()
    assert videos.volume_do_som(str(video)) is None and videos.volume_do_som(str(video)) == -20.0
    assert videos.volume_do_som(str(video)) == -20.0 and len(medidos) == 2
    video.write_bytes(b"video mudado")
    liberado.clear()
    ditos = []
    juntos = [threading.Thread(target=lambda: ditos.append(videos.volume_do_som(str(video)))) for _ in range(3)]
    for fio in juntos:
        fio.start()
    liberado.set()
    for fio in juntos:
        fio.join(10)
    assert ditos == [-20.0] * 3 and len(medidos) == 3
    # Sem o arquivo, nada fica guardado.
    assert videos.volume_do_som(str(tmp_path / "nao_existe.mp4")) == -20.0 and len(medidos) == 4
    assert not videos._travas_dos_arquivos


def test_os_textos_entram_na_mesma_gravacao_da_capa(tmp_path):
    # P464 3 (1080): o vídeo é gravado uma vez só. O texto vai no corpo, nos segundos dele, por baixo da miniatura, e o que
    # vem antes (a foto do começo) fica sem ele.
    import io
    import shutil
    import subprocess

    from PIL import Image
    if not shutil.which("ffmpeg"):
        return

    def imagem(cor, lado):
        saida = io.BytesIO()
        Image.new("RGBA", lado, cor).save(saida, "PNG")
        return saida.getvalue()
    video, destino = str(tmp_path / "v.mp4"), str(tmp_path / "d.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:size=720x1280:rate=30:duration=3",
                    "-pix_fmt", "yuv420p", video], check=True)
    letreiro = (imagem((255, 0, 0, 255), (300, 150)), 1.0, 2.0, 100, 600)
    assert videos.com_foto_e_miniatura(video, imagem((0, 0, 0, 255), (400, 400)), destino, segundos=1, miniatura=0,
                                       letreiros=[letreiro]) == ""

    def cor_em(segundo, x, y):
        quadro = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", destino, "-frames:v", "1", "-f",
                                 "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
        return Image.open(io.BytesIO(quadro)).convert("RGB").getpixel((x, y))
    # O canto de cima à esquerda em (100, 600) da tela de 720x1280 é o (150, 900) do vídeo em 1080x1920.
    assert videos.medidas_na_tela(destino) == videos.TELA_DO_ARQUIVO
    vermelho = cor_em(2.5, 160, 910)
    assert vermelho[0] > 200 and vermelho[2] < 60
    for segundo, x, y in ((1.5, 160, 910), (3.5, 160, 910), (2.5, 140, 910), (2.5, 160, 890)):
        r, _g, b = cor_em(segundo, x, y)
        assert b > 200 and r < 60, (segundo, x, y)
    assert abs(videos.duracao(destino) - 4.0) < 0.1


def test_a_palavra_de_depois_da_pausa_nao_fica_sozinha_na_tela():
    # Na amostra de 24/12, o "A" de "A sujeira sai fácil" entrava 1,8 s antes do resto: o reconhecimento de voz conta a
    # pausa como parte da palavra seguinte.
    inicio, fim, palavra = videos._sem_a_pausa(24.63, 26.39, "A")
    assert (fim, palavra) == (26.39, "A") and round(fim - inicio, 2) == 0.6
    # A que dura o que se leva para dizê-la fica como veio, também a comprida e a arrastada um pouco.
    for palavra, segundos in (("sujeira", 0.9), ("a", 0.1), ("muito", 1.0), ("impermeabilizante", 1.6)):
        assert videos._sem_a_pausa(10.0, 10.0 + segundos, palavra) == (10.0, 10.0 + segundos, palavra)


def test_as_trocas_de_cena_do_video(tmp_path):
    # O corte seco e a troca de cor no meio do vídeo; o arquivo que não abre não tem nenhuma.
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        return
    video = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=white:size=320x568:rate=30:duration=2", "-f", "lavfi",
                    "-i", "color=c=black:size=320x568:rate=30:duration=1.5", "-f", "lavfi", "-i",
                    "color=c=yellow:size=320x568:rate=30:duration=2", "-filter_complex", "[0][1][2]concat=n=3:v=1:a=0",
                    "-pix_fmt", "yuv420p", video], check=True)
    assert videos.cortes(video) == [2.0, 3.5]
    assert videos.cortes(str(tmp_path / "nao_existe.mp4")) == []


def test_varios_quadros_do_video_numa_passada_so(tmp_path):
    # O quadro de cada tempo, na ordem, com a largura pedida; o vídeo que não abre, ou o tempo depois do fim, não dá nenhum.
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        return
    video = str(tmp_path / "v.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=white:size=320x568:rate=30:duration=2", "-f", "lavfi",
                    "-i", "color=c=black:size=320x568:rate=30:duration=1.5", "-filter_complex", "[0][1]concat=n=2:v=1:a=0",
                    "-pix_fmt", "yuv420p", video], check=True)
    vistos = videos.quadros_dos_tempos(video, [2.5, 0.0, 1.9, 2.1, 1.95], largura=120)
    assert [imagem.size for imagem in vistos] == [(120, 212)] * 5
    assert [imagem.getpixel((60, 100))[0] > 128 for imagem in vistos] == [True, True, True, False, False]
    assert videos.quadros_dos_tempos(video, [1.0, 9.0]) == [] and videos.quadros_dos_tempos(video, []) == []
    assert videos.quadros_dos_tempos(str(tmp_path / "nao_existe.mp4"), [1.0]) == []


# --- Música ou barulho (25/12/2026) ---

def _wav(destino, som, taxa=44100):
    import wave

    import numpy
    with wave.open(str(destino), "wb") as arquivo:
        arquivo.setnchannels(1)
        arquivo.setsampwidth(2)
        arquivo.setframerate(taxa)
        arquivo.writeframes((numpy.clip(som, -1, 1) * 32767).astype(numpy.int16).tobytes())
    return str(destino)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_a_musica_tem_batida_ou_notas_e_o_barulho_da_cena_nao(tmp_path):
    numpy = pytest.importorskip("numpy")
    taxa, sorte = 44100, numpy.random.default_rng(3)
    tempo = numpy.arange(taxa * 12) / taxa
    nota = numpy.arange(taxa // 2) / taxa
    batida = numpy.concatenate([numpy.sin(2 * numpy.pi * f * nota) * numpy.exp(-6 * nota) for f in (262, 330, 392, 523) * 6]) * 0.5
    acorde = sum(numpy.sin(2 * numpy.pi * f * (1 + numpy.floor(tempo / 3) / 6) * tempo) for f in (220, 277, 330, 440)) * 0.1
    chiado = sorte.standard_normal(len(tempo)) * 0.1
    maos = numpy.zeros(len(tempo))
    for inicio in (sorte.uniform(0, 11.8, 36) * taxa).astype(int):
        maos[inicio:inicio + 5000] += sorte.standard_normal(5000) * numpy.exp(-numpy.arange(5000) / 1300) * 0.3
    sons = {nome: _wav(tmp_path / f"{nome}.wav", som) for nome, som in
            {"batida": batida, "acorde": acorde, "chiado": chiado, "maos": maos, "nada": numpy.zeros(len(tempo))}.items()}
    assert [videos.tem_batida(sons[nome]) for nome in ("batida", "acorde", "chiado", "maos", "nada")] == [True] + [False] * 4
    assert [videos.soa_como_musica(sons[nome]) for nome in ("batida", "acorde", "chiado", "maos", "nada")] == [True] * 2 + [False] * 3
    # Mais baixa, a mesma música dá a mesma medida; o arquivo que não abre e o curto demais, nenhuma.
    baixa = videos.batida_e_notas(_wav(tmp_path / "baixa.wav", batida * 0.02))
    assert baixa == pytest.approx(videos.batida_e_notas(sons["batida"]), abs=0.12)
    assert videos.batida_e_notas(str(tmp_path / "nao_ha.mp4")) == (0.0, 0.0)
    assert videos.batida_e_notas(_wav(tmp_path / "curto.wav", batida[:taxa])) == (0.0, 0.0)
    # O que não deu para medir não é barulho: ninguém sabe o que é.
    assert [videos.so_barulho(sons[nome]) for nome in ("batida", "acorde", "chiado", "maos", "nada")] == [False] * 2 + [True] * 3
    assert not videos.so_barulho(str(tmp_path / "nao_ha.mp4")) and not videos.so_barulho(str(tmp_path / "curto.wav"))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_as_nossas_musicas_tem_batida():
    for _nome, arquivo in edicao_video.MUSICAS:
        assert videos.tem_batida(os.path.join(edicao_video.PASTA_DA_MIDIA, arquivo)), arquivo


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_as_passagens_de_cena_pegam_o_corte_parecido_e_a_mistura_e_nao_a_camera_que_anda(tmp_path):
    # 27/12/2026: o mesmo chinelo, no mesmo lugar, noutra cor, passava sem a nota do ffmpeg ver o corte, e a mistura de duas cenas também.
    def cena(cor, produto, segundos, anda=0):
        return (f"color=c={cor}:s=240x320:r=30:d={segundos},drawbox=x=60:y=80:w=130:h=120:color={produto}:t=fill,"
                f"drawbox=x=100:y=110:w=40:h=40:color=black:t=fill,crop=180:320:'{anda}*t':0")
    video = str(tmp_path / "cenas.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", cena("0xE8E0D8", "0x2040A0", 2, anda=12), "-f", "lavfi", "-i",
         cena("0xE8E0D8", "0x40A040", 2, anda=12), "-f", "lavfi", "-i", cena("0x503020", "0xF0F0F0", 2), "-filter_complex",
         "[0][1]concat=n=2:v=1[a];[a]settb=1/30,fps=30[a1];[2]settb=1/30,fps=30[b1];[a1][b1]xfade=transition=fade:duration=0.5:offset=3.5",
         "-pix_fmt", "yuv420p", video], check=True, capture_output=True)
    assert not any(1.9 < t < 2.1 for t in videos.cortes(video))
    corte, mistura = videos.passagens(video)
    assert abs(corte[0] - 2.0) <= 0.07 and corte[1] - corte[0] <= 0.07
    assert abs(mistura[0] - 3.55) <= 0.15 and abs(mistura[1] - 3.95) <= 0.15
    # Quem não abre não tem passagem nenhuma.
    assert videos.passagens(str(tmp_path / "nada.mp4")) == []
    # As duas medidas juntas: o corte que só os quadros viram e a mistura, cada um uma vez.
    assert [round(inicio) for inicio, _fim in videos.trocas_de_cena(video)] == [2, 4]


def test_a_troca_que_a_nota_nao_ve_tambem_conta(monkeypatch):
    # 27/12/2026: em 34 vídeos da fonte, a nota do ffmpeg deixava passar 32 trocas, e o texto de uma cena ficava com a seguinte.
    monkeypatch.setattr(videos, "cortes", lambda caminho, limiar: [1.8, 2.7, 4.67] if limiar == 0.2 else [2.7])
    monkeypatch.setattr(videos, "passagens", lambda caminho: [(1.8, 1.8), (3.2, 3.2), (4.6, 4.87)])
    assert videos.trocas_de_cena("v.mp4", 0.2) == [(1.8, 1.8), (2.7, 2.7), (3.2, 3.2), (4.6, 4.87)]
    assert videos.trocas_de_cena("v.mp4") == [(1.8, 1.8), (2.7, 2.7), (3.2, 3.2), (4.6, 4.87)]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_o_compasso_da_musica_diz_onde_cada_batida_cai(tmp_path):
    # O vídeo encurtado (P475 1) corta na batida: num som com uma batida a cada 0,6 s a partir de 0,25 s, a conta tem de achar as duas
    # coisas, e, 20 batidas depois, continuar em cima.
    numpy = pytest.importorskip("numpy")
    taxa, som = 44100, None
    som = numpy.random.default_rng(5).standard_normal(taxa * 14) * 0.01
    toque = numpy.sin(2 * numpy.pi * 180 * numpy.arange(9000) / taxa) * numpy.exp(-numpy.arange(9000) / 1800) * 0.7
    for inicio in numpy.arange(0.25, 13.5, 0.6):
        som[int(inicio * taxa):int(inicio * taxa) + 9000] += toque
    entre, primeira = videos.compasso(_wav(tmp_path / "batida.wav", som))
    assert entre == pytest.approx(0.6, abs=0.004) or entre == pytest.approx(1.2, abs=0.008)
    fora = (primeira - 0.25) / 0.6
    assert abs(fora - round(fora)) * 0.6 < 0.06
    # Sem batida (o chiado) ou sem som, nenhum compasso.
    assert videos.compasso(_wav(tmp_path / "chiado.wav", numpy.random.default_rng(6).standard_normal(taxa * 8) * 0.1)) is None
    assert videos.compasso(str(tmp_path / "nao_ha.mp4")) is None


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_a_copia_leve_e_menor_e_leva_o_som(tmp_path):
    grande, leve = tmp_path / "grande.mp4", tmp_path / "leve.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2", "-f", "lavfi", "-i",
                    "sine=440:d=2", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(grande)],
                   check=True)
    assert videos.copia_leve(str(grande), str(leve))
    assert videos.tamanho_do_quadro(str(leve)) == (540, 960) and videos.tem_audio(str(leve))
    assert abs(videos.duracao(str(leve)) - 2) < 0.2 and leve.stat().st_size < grande.stat().st_size
    assert not videos.copia_leve(str(tmp_path / "sumiu.mp4"), str(tmp_path / "nada.mp4"))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sem o ffmpeg")
@pytest.mark.parametrize("ritmo, filtro, nasceu", [
    (24, "", True),                                         # como a ferramenta de IA o fez
    (24, "fps=30", True),                                   # posto em 30 pelo editor, com um quadro repetido a cada cinco
    (30, "", False),                                        # a câmera do celular
    (25, "fps=30", False),                                  # outra câmera, a 25: o repetido vem a cada seis
    (30, "tpad=stop_mode=clone:stop_duration=3", False)])   # o filmado que acaba parado
def test_o_video_que_nasceu_a_24_quadros_por_segundo_e_o_de_ia(tmp_path, ritmo, filtro, nasceu):
    # Os feitos por IA da fonte iam como filmados, sem o Rótulo de IA e sem cada detalhe comparado com o anúncio.
    arquivo = str(tmp_path / "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=216x384:rate={ritmo}:duration=5",
                    "-vf", filtro or "null", "-fps_mode", "passthrough", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", arquivo],
                   check=True)
    assert videos.nasceu_a_24(arquivo) is nasceu


def test_o_anuncio_filmado_e_montado_com_cortes_rapidos_nao_conta_como_de_ia(monkeypatch):
    # A máscara de cabelo de 01/01/2027: salão de verdade, montada a 24, com três cenas de menos de meio segundo em fila. Os de IA seguram
    # cada cena; a emenda de 0,07 s no fim de um deles, sozinha, não conta.
    monkeypatch.setattr(videos, "nasceu_a_24", lambda caminho: caminho != "filmado a 30.mp4")
    monkeypatch.setattr(videos, "duracao", lambda caminho: 8.08)
    trocas = {"mascara.mp4": [(1.53, 1.54), (3.07, 3.08), (5.07, 5.08), (5.46, 5.47), (5.93, 5.96), (6.33, 6.33)],
              "ia.mp4": [(0.8, 0.8), (1.9, 1.9)], "uma cena.mp4": [], "emenda no fim.mp4": [(8.01, 8.01)], "filmado a 30.mp4": []}
    monkeypatch.setattr(videos, "trocas_de_cena", lambda caminho: trocas[caminho])
    assert {caminho: videos.no_ritmo_da_ia(caminho) for caminho in trocas} == {
        "mascara.mp4": False, "ia.mp4": True, "uma cena.mp4": True, "emenda no fim.mp4": True, "filmado a 30.mp4": False}


def test_o_arquivo_que_nao_abre_nao_diz_que_nasceu_a_24(tmp_path):
    (tmp_path / "ruim.mp4").write_bytes(b"nada")
    assert videos.nasceu_a_24(str(tmp_path / "ruim.mp4")) is False


@pytest.mark.parametrize("saltos, nasceu", [
    ([5] * 20, True), ([6, 4] * 10, True),              # o gabinete de 01/01/2027, que perdeu quadros em outro editor
    ([5] * 12 + [18] + [5] * 12, True),                 # com uma cena parada no meio
    ([10, 5, 25, 5, 15, 5, 20, 5], True),               # o que quase não se mexe, e só alguns repetidos aparecem
    ([6] * 20, False), ([6, 12] * 10, False),           # os filmados a 25
    ([6, 3, 5, 4, 7] * 8, False),                       # o filmado que repete sem passo certo (as placas do pack)
    ([5] * 3 + [60], False), ([], False)])
def test_o_repetido_a_cada_cinco_quadros_diz_que_o_video_nasceu_a_24(saltos, nasceu):
    np = pytest.importorskip("numpy")
    muda = np.full(sum(saltos) + 12, 3.0)
    for lugar in np.cumsum([4, *saltos]) if saltos else []:
        muda[lugar] = 0.05
    assert videos._repete_como_24(muda) is nasceu

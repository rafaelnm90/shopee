"""A foto e o título que o criador deixou parados no alto saem com a imagem aproximada, sem faixa nenhuma (tira_do_alto; o Rafael, em 27/12/2026)."""
import json
import os
import shutil
import subprocess

import pytest

import edicao_video
import registro_processos
import tira_do_alto as alto
import videos
from conftest import consultar, inserir

SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")


@pytest.fixture(autouse=True)
def _banco():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _quadros(foto=(116, 6, 172, 66), anda=True, camera=True):
    """48 quadros em tons de cinza de uma imagem que anda, com a foto (x1, y1, x2, y2, em px de 180x320) parada por cima."""
    numpy = pytest.importorskip("numpy")
    y, x = numpy.mgrid[0:alto.ALTURA, 0:alto.LARGURA]
    quadros = numpy.stack([128 + 90 * numpy.sin((x + (7 * k if camera else 0)) / 9) * numpy.cos((y + (5 * k if camera else 0)) / 13)
                           for k in range(alto.QUADROS)]).astype(numpy.float32)
    if foto:
        x1, y1, x2, y2 = foto
        dentro = 200 + 40 * numpy.sin(x[y1:y2, x1:x2] / 3)
        for k, quadro in enumerate(quadros):
            quadro[y1:y2, x1:x2] = dentro if anda is True else dentro + 30 * (k % 3)
    return quadros


@pytest.mark.parametrize("foto, ate", [
    ((116, 6, 172, 66), 68),                    # a do vídeo da piscina: 240x240 px no canto da direita, até 265 de 1.280
    ((8, 6, 66, 62), 64),                       # a mesma no canto da esquerda
    ((60, 0, 120, 40), 42)])                    # no meio, encostada no alto
def test_a_foto_parada_no_alto_e_achada_pelos_pixels(monkeypatch, foto, ate):
    monkeypatch.setattr(alto, "_os_quadros", lambda video: _quadros(foto))
    assert alto.parada_no_alto("v.mp4") == ate / alto.ALTURA


@pytest.mark.parametrize("quadros", [
    lambda: _quadros(None),                                 # sem foto nenhuma
    lambda: _quadros(camera=False),                         # a câmera no tripé: o fundo também não anda
    lambda: _quadros((116, 120, 172, 180)),                 # no meio da tela
    lambda: _quadros((116, 30, 172, 90)),                   # perto demais do meio: a imagem ficaria grande demais
    lambda: _quadros((0, 0, 180, 60)),                      # de ponta a ponta: uma faixa, não uma foto
    lambda: _quadros((140, 6, 152, 60)),                    # estreita demais
    lambda: _quadros(anda=False),                           # a figura que mexe
    lambda: None])                                          # o vídeo que não abre
def test_o_que_nao_e_a_foto_parada_fica(monkeypatch, quadros):
    monkeypatch.setattr(alto, "_os_quadros", lambda video: quadros())
    assert alto.parada_no_alto("v.mp4") is None


# --- O título escrito ---

def _do_meio(andou=30.0, emojis=True):
    """A imagem do meio do alto de um vídeo com um título de duas linhas e um emoji na 2ª, e quanto cada ponto dela anda."""
    numpy = pytest.importorskip("numpy")
    y, x = numpy.mgrid[0:434, 0:720]
    meio = (120 + 20 * numpy.sin(x / 90) * numpy.cos(y / 70)).astype(numpy.uint8)
    for y1, y2, x1, x2 in ((192, 221, 130, 570), (248, 283, 170, 390)) + (((244, 288, 400, 450),) if emojis else ()):
        meio[y1:y2, x1:x2] = numpy.where(x[y1:y2, x1:x2] // 5 % 2, 250, 120)
    return meio, numpy.full(meio.shape, andou, numpy.float32)


LIDAS = [("pov", 132, 192, 190, 221), ("nao", 208, 192, 270, 221), ("sei", 289, 192, 330, 221), ("presente", 233, 248, 390, 283)]


@pytest.mark.parametrize("andou, lidas, ate", [
    (30.0, LIDAS, 296 / 1280),                      # até o pé do emoji, com a folga do contorno
    (4.0, LIDAS, None),                             # a letra impressa no produto parado: a imagem em volta não anda
    (30.0, LIDAS[:1], None), (30.0, [], None),      # uma palavra solta não é um título
    (30.0, [(nome, x1, y1 + 160, x2, y2 + 160) for nome, x1, y1, x2, y2 in LIDAS], None)])     # baixo demais: a imagem ficaria perto demais
def test_o_titulo_parado_e_achado_na_imagem_do_meio(monkeypatch, andou, lidas, ate):
    monkeypatch.setattr(alto.shutil, "which", lambda _nome: "/usr/bin/tesseract")
    monkeypatch.setattr(alto, "_o_meio_do_alto", lambda _video: _do_meio(andou))
    monkeypatch.setattr(alto.texto_do_criador, "_ler", lambda _quadro, _limite, _conta: list(lidas))
    achado = alto.titulo_no_alto("v.mp4")
    assert achado is None if ate is None else abs(achado - ate) <= 2 / 1280


def test_a_palavra_solta_longe_nao_entra_no_titulo():
    assert alto._o_bloco(LIDAS + [("mor", 600, 20, 660, 40)]) == LIDAS and alto._o_bloco([]) == []


def test_sem_o_leitor_nao_ha_titulo(monkeypatch):
    monkeypatch.setattr(alto.shutil, "which", lambda _nome: None)
    monkeypatch.setattr(alto, "_o_meio_do_alto", lambda _video: pytest.fail("sem o leitor, nem olha"))
    assert alto.titulo_no_alto("v.mp4") is None


@pytest.mark.parametrize("ligado, foto, ha", [(True, None, (0.2, alto.TITULO_ESCRITO)), (False, None, (None, "")),
                                              (True, 0.21, (0.21, alto.FOTO_COLADA))])
def test_a_foto_vem_antes_do_titulo_que_so_e_procurado_ligado(monkeypatch, ligado, foto, ha):
    monkeypatch.setattr(alto, "TITULO", ligado)
    monkeypatch.setattr(alto, "parada_no_alto", lambda _video: foto)
    monkeypatch.setattr(alto, "titulo_no_alto", lambda _video: 0.2)
    assert alto.o_que_ha("v.mp4") == ha


@pytest.mark.parametrize("fala, resposta, sai", [
    (False, {"falta": [False] * 3, "meio": [40] * 3, "marca": False}, True),
    (True, {"falta": [False] * 3, "meio": [40] * 3, "marca": False}, False),        # com alguém falando, o título dele fica (P478)
    (False, {"falta": [False] * 3, "meio": [40] * 3, "marca": True}, False),        # o logo de uma loja e o @ nunca saem
    (False, {"falta": [False] * 3, "meio": [40] * 3}, False)])
def test_o_titulo_sai_quando_ninguem_fala_e_nao_e_uma_marca(monkeypatch, fala, resposta, sai):
    registro_processos.registrar("shopee_video", "outro", "x", "", ok=None)
    pedidos = _da_ia(monkeypatch, resposta)
    monkeypatch.setattr(alto, "TITULO", True)
    monkeypatch.setattr(alto, "_alguem_fala", lambda _video: fala)
    monkeypatch.setattr(videos, "medidas_na_tela", lambda _video: (720, 1280))
    monkeypatch.setattr(alto, "parada_no_alto", lambda _video: None)
    monkeypatch.setattr(alto, "titulo_no_alto", lambda _video: 0.225)
    monkeypatch.setattr(videos, "aproximado", lambda _video, _destino, *como: como == (0.225, 0.4))
    assert alto.sem_a_foto("v.mp4", "Gloss", "/p/pronto.mp4") == (("/p/pronto.mp4.aproximado.mp4", [0.225, 0.4]) if sai else ("", None))
    if not fala:
        assert "um título escrito no alto" in pedidos[3][0] and '"marca"' in pedidos[3][0]
        ficou = consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", alto.PROCESSO_DO_TITULO)
        assert ficou[0] == (alto.SAIU if sai else alto.FICOU)
        assert sai or ficou[1] == (alto.UMA_MARCA if "marca" in resposta else alto.SEM_A_IA)


# --- O que sai junto ---

def _da_ia(monkeypatch, resposta):
    pedidos = []
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda video, inicio, fim, caixa: pedidos.append((inicio, fim, caixa))
                        or b"jpg")
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pergunta, imagens: pedidos.append((pergunta, len(imagens)))
                        or (resposta if isinstance(resposta, str) else json.dumps(resposta)))
    monkeypatch.setattr(videos, "duracao", lambda video: 9.0)
    return pedidos


def test_a_ia_ve_o_que_sai_e_diz_onde_o_produto_esta(monkeypatch):
    pedidos = _da_ia(monkeypatch, {"falta": [False, False, False], "meio": [40, 50, 60]})
    assert alto.o_que_sai("v.mp4", 0.2125, "Piscina") == ("", 0.5)
    # Três momentos, com o alto inteiro marcado, e o nome do produto na pergunta.
    assert [pedido[:2] for pedido in pedidos[:3]] == [(0.0, 3.0), (3.0, 6.0), (6.0, 9.0)] and pedidos[0][2] == (0, 0, 719, 272)
    assert "Piscina" in pedidos[3][0] and pedidos[3][1] == 3
    assert "uma foto colada no alto" in pedidos[3][0] and "marca" not in pedidos[3][0]


@pytest.mark.parametrize("resposta, porque", [
    ({"falta": [False, True, False], "meio": [40, 50, 60]}, alto.FAZ_FALTA), ("", alto.SEM_A_IA),
    ({"falta": [False], "meio": [50]}, alto.SEM_A_IA), ({"falta": ["não"] * 3}, alto.SEM_A_IA)])
def test_o_que_faz_falta_ou_fica_sem_resposta_deixa_o_video_como_veio(monkeypatch, resposta, porque):
    _da_ia(monkeypatch, resposta)
    assert alto.o_que_sai("v.mp4", 0.2, "Piscina")[0] == porque


@pytest.mark.parametrize("rosto, fica", [
    ((1.0, 200, 180, 420, 460), True), ((1.0, 200, 20, 420, 240), True), ((1.0, 304, 284, 396, 376), True),
    ((1.0, 304, 330, 396, 422), False)])
def test_a_cabeca_que_seria_cortada_deixa_o_video_como_veio(monkeypatch, rosto, fica):
    # No vestido da amostra, a IA disse que nada fazia falta, e a cabeça de quem o veste saía da tela: o rosto medido começa 12 px abaixo do
    # corte, e o cabelo, acima dele.
    pedidos = _da_ia(monkeypatch, {"falta": [False] * 3, "meio": [50, 50, 50]})
    monkeypatch.setattr(videos, "duracao", lambda _video: 9.0)
    monkeypatch.setattr(alto.rostos, "do_video", lambda _video: [rosto, (1.5, *rosto[1:])])
    assert alto.o_que_sai("v.mp4", 0.2125, "Vestido") == ((alto.UM_ROSTO, 0.5) if fica else ("", 0.5))
    assert bool(pedidos) != fica


def test_sem_o_meio_do_produto_vai_o_meio_da_tela(monkeypatch):
    _da_ia(monkeypatch, {"falta": [False] * 3, "meio": [50, "direita", 130]})
    assert alto.o_que_sai("v.mp4", 0.2, "Piscina") == ("", 0.5)


# --- O vídeo aproximado ---

def _um_video(monkeypatch, medidas=(720, 1280), corte=0.2125, falta="", sai=True):
    feitos = []
    monkeypatch.setattr(videos, "medidas_na_tela", lambda video: medidas)
    monkeypatch.setattr(alto, "parada_no_alto", lambda video: corte)
    monkeypatch.setattr(alto, "o_que_sai", lambda video, corte, nome, coisa: (falta, 0.4))
    monkeypatch.setattr(videos, "aproximado", lambda video, destino, corte, meio: feitos.append((video, destino, corte, meio)) or sai)
    return feitos


def _no_registro():
    return consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", alto.PROCESSO)


def test_o_video_com_a_foto_vai_aproximado(monkeypatch):
    registro_processos.registrar("shopee_video", "outro", "x", "", ok=None)
    feitos = _um_video(monkeypatch)
    assert alto.sem_a_foto("v.mp4", "Piscina", "/p/pronto.mp4") == ("/p/pronto.mp4.aproximado.mp4", [0.2125, 0.4])
    assert feitos == [("v.mp4", "/p/pronto.mp4.aproximado.mp4", 0.2125, 0.4)]
    assert _no_registro() == (alto.SAIU, "21% do alto, com o produto em 40% da largura")


@pytest.mark.parametrize("muda, porque", [
    ({"falta": alto.FAZ_FALTA}, alto.FAZ_FALTA), ({"sai": False}, alto.NAO_SAIU)])
def test_o_que_nao_da_certo_vai_como_veio_e_conta_no_registro(monkeypatch, muda, porque):
    registro_processos.registrar("shopee_video", "outro", "x", "", ok=None)
    _um_video(monkeypatch, **muda)
    assert alto.sem_a_foto("v.mp4", "Piscina", "/p/pronto.mp4") == ("", None)
    assert _no_registro() == (alto.FICOU, porque)


@pytest.mark.parametrize("muda, nome", [({"corte": None}, "Piscina"), ({"medidas": (1280, 720)}, "Piscina"), ({"medidas": None}, "Piscina"),
                                        ({}, "")])
def test_sem_a_foto_deitado_ou_sem_o_nome_nada_muda(monkeypatch, muda, nome):
    registro_processos.registrar("shopee_video", "outro", "x", "", ok=None)
    feitos = _um_video(monkeypatch, **muda)
    assert alto.sem_a_foto("v.mp4", nome, "/p/pronto.mp4") == ("", None)
    assert feitos == [] and _no_registro() is None


def test_o_erro_na_conferencia_nao_derruba_a_edicao(monkeypatch):
    def quebra(video):
        raise MemoryError
    _um_video(monkeypatch)
    monkeypatch.setattr(alto, "parada_no_alto", quebra)
    assert alto.sem_a_foto("v.mp4", "Piscina", "/p/pronto.mp4") == ("", None)


@pytest.mark.parametrize("meio, x", [(0.5, 76), (0.0, 0), (1.0, 152)])
def test_a_imagem_aproximada_enche_a_tela_sem_faixa(monkeypatch, tmp_path, meio, x):
    # "Essa parte de baixo embaçada ficou muito ruim" (o Rafael, 27/12/2026, 20h49): nada é completado, a imagem só fica maior.
    comandos, destino = [], tmp_path / "a.mp4"

    def ffmpeg(comando, **_):
        comandos.append(comando)
        destino.write_bytes(b"mp4")
        return subprocess.CompletedProcess(comando, 0)
    monkeypatch.setattr(videos, "medidas_na_tela", lambda video: (720, 1280))
    monkeypatch.setattr(videos.subprocess, "run", ffmpeg)
    assert videos.aproximado("v.mp4", str(destino), 0.2125, meio)
    filtro = comandos[0][comandos[0].index("-vf") + 1]
    assert filtro.startswith(f"crop=568:1008:{x}:272,scale=1080:1920:") and "pad" not in filtro and "blur" not in filtro


@SEM_FFMPEG
def test_do_comeco_ao_fim_num_video_de_verdade(monkeypatch, tmp_path):
    pytest.importorskip("numpy")
    video, destino = str(tmp_path / "v.mp4"), str(tmp_path / "pronto.mp4")
    anda = "nullsrc=s=360x640:r=10:d=4,geq=lum='128+90*sin((X+T*70)/18)*cos((Y+T*50)/26)':cb=128:cr=128"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", anda, "-f", "lavfi", "-i", "color=white:s=112x120:r=10:d=4",
                    "-f", "lavfi", "-i", "sine=frequency=440:d=4", "-filter_complex", "[0][1]overlay=232:12", "-map", "2:a", "-c:a", "aac",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", video], check=True)
    corte = alto.parada_no_alto(video)
    assert 132 / 640 <= corte <= 142 / 640
    monkeypatch.setattr(alto, "o_que_sai", lambda video, corte, nome, coisa: ("", 0.5))
    novo, como = alto.sem_a_foto(video, "Piscina", destino)
    assert videos.medidas_na_tela(novo) == (1080, 1920) and abs(videos.duracao(novo) - 4) < 0.15 and videos.tem_audio(novo)
    assert alto.parada_no_alto(novo) is None and como == [round(corte, 4), 0.5]


def test_o_som_ja_ouvido_vale_para_o_video_aproximado(monkeypatch, tmp_path):
    antes, agora, inteira = tmp_path / "antes.mp4", tmp_path / "agora.mp4", tmp_path / "inteira.mp4"
    for n, arquivo in enumerate((antes, agora, inteira)):
        arquivo.write_bytes(b"x" * (n + 1))
    monkeypatch.setattr(videos, "_ouvir_as_palavras", lambda caminho, modelo: [(0.0, 1.0, str(os.path.getsize(caminho)))])
    videos.palavras_faladas(str(antes))
    videos.medida_uma_vez("volume", str(antes), lambda: -14.0)
    videos.medida_uma_vez("trocas de cena", str(antes), lambda: ((1.0, 0.5),))
    videos.lembrar_a_musica(str(antes), str(inteira), 3.0)
    videos.mesmo_som(str(antes), str(agora))
    assert videos.palavras_faladas(str(agora)) == [(0.0, 1.0, "1")] and videos.musica_de_antes(str(agora)) == (str(inteira), 3.0)
    assert videos.medida_uma_vez("volume", str(agora), lambda: 0.0) == -14.0
    # A imagem é outra: as trocas de cena são medidas de novo.
    assert videos.medida_uma_vez("trocas de cena", str(agora), lambda: ()) == ()


# --- Na edição ---

def test_a_edicao_inteira_ve_o_video_aproximado_e_o_editar_o_refaz(monkeypatch, tmp_path):
    aproximado, vistos, montados = str(tmp_path / "r.mp4.aproximado.mp4"), [], []

    def sem_a_foto(video, nome, destino):
        vistos.append((video, nome))
        open(aproximado, "wb").close()
        return aproximado, [0.21, 0.4]

    def editar_2(video, *_, **__):
        montados.append((video, os.path.exists(video)))
        return "", {"textos": ["Piscina"], "legendas": 0}
    monkeypatch.setattr(alto, "sem_a_foto", sem_a_foto)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, *_: vistos.append(video)
                        or {"nome": "Piscina", "lugar": "alto"})
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda video, quantas=1, **_: [("calma", "/m/musica_calma.m4a")])
    monkeypatch.setattr(edicao_video, "capa_ligada", lambda: False)
    monkeypatch.setattr(videos, "duracao", lambda video, timeout=30: 12.0)
    anotado, destino = {}, str(tmp_path / "r.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Piscina", anotar=anotado)[0] == ""
    # A IA e a montagem veem o vídeo aproximado, que sai do disco no fim.
    assert vistos == [("v.mp4", "Piscina"), aproximado] and montados == [(aproximado, True)] and not os.path.exists(aproximado)
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert guardado["aproximado"] == [0.21, 0.4]
    # O Editar ✏️ refaz o mesmo corte a partir do vídeo original, sem perguntar à IA.
    refeitos = []
    monkeypatch.setattr(alto, "de_novo", lambda video, destino, como: refeitos.append((video, como)) or open(aproximado, "wb").close()
                        or aproximado)
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado)[0] == ""
    assert refeitos == [("v.mp4", [0.21, 0.4])] and montados[-1] == (aproximado, True) and not os.path.exists(aproximado)
    # Sem o vídeo aproximado, os lugares guardados não servem: o Editar diz que não deu, e o rascunho fica como estava.
    monkeypatch.setattr(alto, "de_novo", lambda video, destino, como: "")
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado) == (alto.NAO_SAIU, "")


@pytest.mark.parametrize("como", [{"corpo_da_skill": "corpo.mp4"}, {"da_foto": True}, {"avisos": True}])
def test_o_editado_pelo_claude_o_comercial_e_o_de_avisos_vao_como_vieram(monkeypatch, tmp_path, como):
    monkeypatch.setattr(alto, "sem_a_foto", lambda *_: pytest.fail("não era para olhar"))
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, *_: {})
    monkeypatch.setattr(edicao_video, "editar_2", lambda video, *_, **__: ("", {}))
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda video, quantas=1, **_: [None])
    monkeypatch.setattr(videos, "duracao", lambda video, timeout=30: 12.0)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Piscina", **como)[0] == ""


def test_as_amostras_poem_nos_casos_o_antes_e_o_depois_dos_que_tem_a_foto(monkeypatch, tmp_path, capsys):
    # Antes de o conserto ir ao ar, o Claude vê a resposta da IA de verdade, com o código do ramo; o log fica só com números.
    import casos_robo
    import encurta_video
    import narracao_shopee_video as narracao
    pasta, fonte = tmp_path / "caso", tmp_path / "fonte"
    pasta.mkdir()
    fonte.mkdir()
    for nome in ("mudanca_alto_1.mp4", "com_a_foto.mp4", "sem_a_foto.mp4", "fora_do_limite.mp4"):
        (fonte / nome).write_bytes(b"video")
    pedidos = []

    def candidatos(do_claude):
        pedidos.append(do_claude)
        return [(str(fonte / nome), "https://s.shopee.com.br/um-produto" + ("#Terno" if "mudanca" in nome else ""))
                for nome in ("mudanca_alto_1.mp4", "com_a_foto.mp4", "sumiu.mp4", "sem_a_foto.mp4", "fora_do_limite.mp4")]
    monkeypatch.setattr(encurta_video, "_candidatos", candidatos)
    monkeypatch.setattr(casos_robo, "guardar", lambda *_a, **_k: str(pasta))
    monkeypatch.setattr(narracao, "_produto", lambda _link: ("Produto Secreto", b"foto", "link"))
    monkeypatch.setattr(alto, "parada_no_alto", lambda arquivo: None if "sem_a_foto" in arquivo else 0.2125)
    vistos = []

    def perguntar(arquivo, _corte, nome, _coisa):
        vistos.append(nome)
        return [False, "com_a_foto" in arquivo, False], 0.6, False
    monkeypatch.setattr(alto, "_perguntar", perguntar)
    monkeypatch.setattr(videos, "aproximado", lambda _video, novo, *_como: open(novo, "wb").write(b"novo") > 0)
    monkeypatch.setattr(videos, "copia_leve", lambda video, destino: shutil.copy(video, destino) and True)
    assert alto.fazer_as_amostras(2) == 0 and pedidos == [alto.DO_CLAUDE]
    dito = capsys.readouterr().out
    assert "Vídeos olhados: 3; com a foto do criador parada no alto: 2" in dito and "Produto Secreto" not in dito and "https" not in dito
    assert f"Amostra 1 (foto): 21% do alto; {alto.SAIU}; falta em cada momento: não, não, não" in dito and vistos == ["Terno", "Produto Secreto"]
    assert f"Amostra 2 (foto): 21% do alto; {alto.FAZ_FALTA}; falta em cada momento: não, sim, não" in dito
    # O que ficou vai só como veio, e o aproximado inteiro não pesa no pacote.
    assert sorted(os.listdir(pasta)) == ["1_aproximado.mp4", "1_como_veio.mp4", "2_como_veio.mp4"]

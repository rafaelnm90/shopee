"""A nitidez refeita do vídeo que já vem fraco da fonte (nitidez_do_video; pedido do Rafael de 27/12/2026, 21h15)."""
import json
import os
import shutil
import subprocess

import pytest

import nitidez_do_video as nitidez
import registro_processos
import videos
from conftest import inserir

SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
LARGURA, ALTURA = 360, 640


@pytest.fixture(autouse=True)
def _banco(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(nitidez, "LIGADO", True)


def _cena(k, de=0):
    """Um quadro (BGR) de listras largas em diagonal que andam; `de` muda o desenho e a cor, como numa troca de cena."""
    np = pytest.importorskip("numpy")
    y, x = np.mgrid[0:ALTURA, 0:LARGURA]
    listras = ((x * (1 if not de else -1) + y * (0.5 if not de else 1.4) + 3 * k) // 40 % 2).astype(np.uint8)
    claro, escuro = ((60, 200, 230), (90, 60, 30)) if not de else ((235, 225, 90), (160, 40, 120))
    return np.where(listras[..., None] == 1, np.array(claro, np.uint8), np.array(escuro, np.uint8))


def _gravar(caminho, quadros, borrao=0.0, som=False):
    """Os quadros num arquivo de vídeo, borrados quando `borrao` vem (px)."""
    comando = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{LARGURA}x{ALTURA}", "-r", "30", "-i", "-"]
    if som:
        comando += ["-f", "lavfi", "-t", f"{len(quadros) / 30:.3f}", "-i", "sine=440"]
    comando += ["-vf", (f"gblur=sigma={borrao}," if borrao else "") + "format=yuv420p", "-c:v", "libx264", "-crf", "12"]
    subprocess.run([*comando, *(["-c:a", "aac"] if som else []), str(caminho)], input=b"".join(q.tobytes() for q in quadros), check=True)
    return str(caminho)


def _os_quadros(video):
    return list(nitidez._quadros(video, 1080, 1920, "", "tv"))


@SEM_FFMPEG
def test_a_medida_separa_o_video_borrado_do_nitido(tmp_path):
    quadros = [_cena(k) for k in range(12)]
    bom = nitidez.medir(_gravar(tmp_path / "bom.mp4", quadros))
    fraco = nitidez.medir(_gravar(tmp_path / "fraco.mp4", quadros, borrao=0.9))
    assert fraco > 1.4 * bom and nitidez.pede(fraco)
    # Sem beirada nenhuma, não há o que medir, e o vídeo segue como veio.
    np = pytest.importorskip("numpy")
    liso = _gravar(tmp_path / "liso.mp4", [np.full((ALTURA, LARGURA, 3), 120, np.uint8)] * 12)
    assert nitidez.medir(liso) == 0.0 and not nitidez.pede(0.0)


@SEM_FFMPEG
def test_o_fraco_sai_mais_nitido_no_tamanho_do_arquivo_e_com_o_mesmo_som(tmp_path):
    fraco = _gravar(tmp_path / "fraco.mp4", [_cena(k) for k in range(14)], borrao=0.9, som=True)
    antes, destino = nitidez.medir(fraco), str(tmp_path / "nitido.mp4")
    feito = nitidez.refazer(fraco, destino, antes)
    assert feito["quadros"] == 14 and videos.medidas_na_tela(destino) == (1080, 1920) and videos.tem_audio(destino)
    # A rede passa só pelas chaves (a 1ª, uma a cada 4 ou mais e a última); o resto vem do movimento.
    assert feito["pela_rede"] <= 1 + 14 // 4 + 1
    assert nitidez.medir(destino) < 0.7 * antes
    # E a cor é a mesma, medida nos valores do arquivo (P204 1 e a regra da Shopee: o produto igual ao do anúncio).
    np = pytest.importorskip("numpy")
    for velho, novo in zip(_os_quadros(fraco)[::4], _os_quadros(destino)[::4]):
        assert np.abs(velho.reshape(-1, 3).mean(0) - novo.reshape(-1, 3).mean(0)).max() < 1.5


@SEM_FFMPEG
def test_a_troca_de_cena_no_meio_nao_mistura_as_duas(tmp_path):
    np = pytest.importorskip("numpy")
    # A troca cai entre duas chaves (o quadro 6, com a rede no 4 e a seguinte dele).
    quadros = [_cena(k) for k in range(6)] + [_cena(k, de=1) for k in range(6)]
    video, destino = _gravar(tmp_path / "duas.mp4", quadros, borrao=0.9), str(tmp_path / "nitido.mp4")
    assert nitidez.refazer(video, destino, nitidez.medir(video))["quadros"] == 12
    for antes, depois in zip(_os_quadros(video), _os_quadros(destino)):
        assert np.abs(antes.astype(np.int16) - depois.astype(np.int16)).mean() < 5


def test_o_que_o_movimento_nao_explica_passa_pela_rede():
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    pytest.importorskip("onnxruntime")
    refaz = nitidez.Nitidez(LARGURA, ALTURA, 5.0)
    quadro, outra = _cena(0), _cena(0, de=1)
    detalhe = np.full((ALTURA, LARGURA, 3), 4.0, np.float32)
    # As duas chaves são de outra cena: nada delas serve.
    assert refaz.do_meio(quadro, refaz.grande(quadro), [(detalhe, refaz.pequeno(outra), 1), (detalhe, refaz.pequeno(outra), 3)]) is None
    # Uma da mesma cena já basta, e o detalhe dela vem quase inteiro.
    vindo = refaz.do_meio(quadro, refaz.grande(quadro), [(detalhe, refaz.pequeno(quadro), 1), (detalhe * 0, refaz.pequeno(outra), 3)])
    assert vindo is not None and 3.0 < float(vindo.mean()) <= 4.0


def test_o_que_gira_rapido_fica_com_a_firmeza_do_proprio_quadro(monkeypatch):
    # Um massageador de madeira girando sobre um tapete: a rede passava em 63 de 75 quadros, e o vídeo não ficava pronto a tempo.
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    pytest.importorskip("onnxruntime")
    refaz, meio = nitidez.Nitidez(LARGURA, ALTURA, 5.0), ALTURA // 2
    quadro, chave = _cena(0), _cena(0)
    chave[meio:] = 0                    # nela, a metade de baixo é outra coisa: nenhum movimento leva ao que o quadro mostra ali
    antes, detalhe = refaz.grande(quadro), np.full((ALTURA, LARGURA, 3), 9.0, np.float32)
    feito = refaz.do_meio(quadro, antes, [(detalhe, refaz.pequeno(chave), 1)])
    # Em cima, o que a rede acrescentou à chave; embaixo, a firmeza do próprio quadro, e nenhuma passada a mais.
    assert refaz.passadas == 0 and abs(float(feito[:meio - 120].mean()) - 9.0) < 0.5
    assert np.abs(feito[meio + 120:] - refaz.firmeza(antes)[meio + 120:]).mean() < 1.0
    # O quadro da rede logo depois dele vai do mesmo jeito, para a imagem não pulsar de quatro em quatro quadros.
    da_rede = refaz.da_chave(antes, detalhe)
    assert abs(float(da_rede[:meio - 120].mean()) - 9.0) < 0.5
    assert np.abs(da_rede[meio + 120:] - refaz.firmeza(antes)[meio + 120:]).mean() < 1.0
    # Sem quadro do meio antes dele, vai inteiro.
    assert refaz.da_chave(antes, detalhe) is detalhe


@pytest.mark.parametrize("explicou, passo", [(None, 4), (0.4, 4), (0.8, 6), (0.93, 8), (1.0, 8)])
def test_a_rede_vai_mais_longe_quanto_mais_o_movimento_explica(explicou, passo):
    assert nitidez.passo_seguinte(explicou) == passo


@SEM_FFMPEG
def test_o_passo_alonga_no_video_calmo_e_volta_na_troca_de_cena(monkeypatch, tmp_path):
    # Pedido de 27/12, 21h15: a nitidez refeita leva minutos. No vídeo que anda devagar, a rede passa por menos quadros.
    passos, de_verdade = [], nitidez.passo_seguinte
    monkeypatch.setattr(nitidez, "passo_seguinte", lambda explicou: passos.append((explicou, de_verdade(explicou))) or passos[-1][1])
    # O desenho parado o movimento explica por inteiro. A troca cai no meio de um bloco.
    quadros = [_cena(0)] * 26 + [_cena(0, de=1)] * 22
    video, destino = _gravar(tmp_path / "duas.mp4", quadros, borrao=0.9), str(tmp_path / "nitido.mp4")
    feito = nitidez.refazer(video, destino, 5.0)
    assert feito["quadros"] == 48
    assert [passo for _explicou, passo in passos] == [4, 8, 8, 8, 4, 8, 8]
    # O bloco da troca é o que ninguém explica, e a rede passa por ele mais vezes, só nele.
    assert min(explicou for explicou, _passo in passos[1:]) == passos[4][0] < nitidez.SEM_EXPLICACAO
    assert feito["pela_rede"] < 1 + 48 // 4


def test_a_trama_miuda_fica_como_era():
    # A água e a trama do tecido: a rede as alisava ou riscava, e ali fica o quadro de antes.
    np = pytest.importorskip("numpy")
    pytest.importorskip("onnxruntime")
    cv2 = pytest.importorskip("cv2")
    y, x = np.mgrid[0:ALTURA, 0:LARGURA]
    trama = 128 + 34 * np.sin(x * 2 * np.pi / 7) * np.sin(y * 2 * np.pi / 7)
    quadro = cv2.GaussianBlur(np.repeat(trama[..., None], 3, 2).astype(np.uint8), (0, 0), 0.8)
    refaz = nitidez.Nitidez(LARGURA, ALTURA, 5.0)
    antes = refaz.grande(quadro)
    feito = antes + refaz.detalhe(quadro, antes)
    assert feito.std() > 0.85 * antes.std()
    assert np.corrcoef(feito[:, :, 1].ravel(), antes[:, :, 1].ravel())[0, 1] > 0.9


@SEM_FFMPEG
def test_o_que_passaria_do_tempo_para_no_comeco(tmp_path):
    fraco = _gravar(tmp_path / "fraco.mp4", [_cena(k) for k in range(20)], borrao=0.9)
    assert nitidez.refazer(fraco, str(tmp_path / "nitido.mp4"), 8.0, ate=0.01) == {"motivo": nitidez.DEMORADA}


def _programa(monkeypatch, beirada, feito=None):
    """O programa à parte de mentira: a medida e, no 2º pedido, o que ele responde (gravando o arquivo quando dá certo)."""
    pedidos = []

    def responde(argumentos, espera):
        pedidos.append(argumentos)
        if argumentos[0] == "medir":
            return {"beirada": beirada, "pede": nitidez.pede(beirada)}
        if (feito or {}).get("quadros"):
            with open(argumentos[1], "wb") as arquivo:
                arquivo.write(b"video")
        return feito or {}
    monkeypatch.setattr(nitidez, "_programa", responde)
    return pedidos


def _anotado():
    return registro_processos.sequencia("shopee_video", nitidez.PROCESSO, "2000-01-01 00:00:00")[-1]


def test_so_o_video_fraco_passa_pela_rede(monkeypatch, tmp_path):
    destino = str(tmp_path / "nitido.mp4")
    pedidos = _programa(monkeypatch, 2.1)
    assert nitidez.para_postar("v.mp4", destino) == "" and len(pedidos) == 1
    assert nitidez.NAO_PEDE in _anotado() and not os.path.exists(destino)
    pedidos = _programa(monkeypatch, 5.2, {"quadros": 450, "pela_rede": 115, "segundos": 600})
    assert nitidez.para_postar("v.mp4", destino, ate=900) == destino
    assert pedidos[1] == ["v.mp4", destino, "--beirada", "5.20", "--ate", "900"] and nitidez.FEITA in _anotado()


def test_o_que_nao_sai_segue_como_veio(monkeypatch, tmp_path):
    _programa(monkeypatch, 5.2, {"motivo": nitidez.DEMORADA})
    assert nitidez.para_postar("v.mp4", str(tmp_path / "nitido.mp4")) == ""
    assert nitidez.NAO_SAIU in _anotado() and nitidez.DEMORADA in _anotado()
    _programa(monkeypatch, 0)
    assert nitidez.para_postar("v.mp4", str(tmp_path / "nitido.mp4")) == "" and nitidez.SEM_BEIRADAS in _anotado()
    monkeypatch.setattr(nitidez, "LIGADO", False)
    monkeypatch.setattr(nitidez, "_programa", lambda *a: pytest.fail("desligada, nem mede"))
    assert nitidez.para_postar("v.mp4", str(tmp_path / "nitido.mp4")) == ""


def test_o_programa_que_nao_responde_nao_derruba_a_edicao(monkeypatch):
    monkeypatch.setattr(nitidez.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired("x", 1)))
    assert nitidez._programa(["medir", "v.mp4"], 1) == {} and nitidez.beirada_do("v.mp4") == 0.0


def test_o_programa_imprime_so_json(monkeypatch, capsys):
    monkeypatch.setattr(nitidez, "medir", lambda video: 5.214)
    assert nitidez.main(["medir", "v.mp4"]) == 0
    assert json.loads(capsys.readouterr().out) == {"beirada": 5.21, "pede": True}
    monkeypatch.setattr(nitidez, "refazer", lambda video, destino, beirada, ate: {"quadros": 9, "beirada": beirada, "ate": ate})
    assert nitidez.main(["v.mp4", "d.mp4", "--beirada", "4.10", "--ate", "600"]) == 0
    assert json.loads(capsys.readouterr().out) == {"quadros": 9, "beirada": 4.1, "ate": 600.0}
    monkeypatch.setattr(nitidez, "medir", lambda video: 0.0)
    assert nitidez.main(["v.mp4", "d.mp4"]) == 0 and json.loads(capsys.readouterr().out) == {"motivo": nitidez.SEM_BEIRADAS}


# --- No modo assistente ---

@pytest.mark.parametrize("com_calma", [0, 900])
def test_a_edicao_e_feita_em_cima_do_nitido_e_a_copia_sai_do_disco(monkeypatch, tmp_path, com_calma):
    import assistente_shopee_video as assistente
    import edicao_video
    import fala_cortada
    import narracao_shopee_video as narracao
    import postador_shopee_video as ps
    pedidos, ouvidos, editados = [], [], []

    def refazer(video, destino, ate):
        pedidos.append((os.path.basename(video), ate))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"nitido")
        return destino

    def editar(video, *_a, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        return "", edicao_video.COM_LEGENDAS, ""
    monkeypatch.setattr(nitidez, "para_postar", refazer)
    monkeypatch.setattr(fala_cortada, "para_postar", lambda video, destino: ouvidos.append(os.path.basename(video)) or "")
    monkeypatch.setattr(ps, "baixar_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(narracao, "narrar_para_postar", lambda *_a, **_k: narracao.SO_A_MUSICA)
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    original = tmp_path / "original.mp4"
    original.write_bytes(b"como veio")
    video, produtos = {"id": "viral:clone_1_1", "arquivo": str(original)}, [{"nome": "Piscina", "imagem": "https://cf.shopee.com.br/g"}]
    assert assistente._editar(video, produtos, str(tmp_path / "pronto.mp4"), narrar=True, com_calma=com_calma) == ""
    assert pedidos == ([("original.mp4", 900)] if com_calma else []) and editados == [b"nitido" if com_calma else b"como veio"]
    assert ouvidos == ["pronto_nitido.mp4" if com_calma else "original.mp4"]
    assert not (tmp_path / "pronto_nitido.mp4").exists() and original.read_bytes() == b"como veio"


# --- Nos rascunhos do robô: adiantada enquanto o vídeo separado espera o horário ---

def _comandos(monkeypatch, beirada, resultado=0):
    monkeypatch.setattr(nitidez, "beirada_do", lambda _video: beirada)
    comandos = []
    return comandos, lambda argumentos: comandos.append(argumentos) or resultado


def test_a_nitidez_do_proximo_rascunho_sai_numa_unidade_propria(monkeypatch):
    comandos, rodar = _comandos(monkeypatch, 2.1)
    assert nitidez.adiantar("v.mp4", "robo_1", rodar) is False and comandos == []
    comandos, rodar = _comandos(monkeypatch, 5.2)
    assert nitidez.adiantar("v.mp4", "robo_1", rodar) is True
    (ligada,) = comandos
    assert ligada[:4] == ["sudo", "-n", "systemd-run", f"--unit={nitidez.UNIDADE}"] and "--property=Nice=10" in ligada
    assert ligada[-3:] == ["adiantar", "v.mp4", "robo_1"]
    # O do rascunho seguinte tira o que sobrou do anterior e para a unidade que ainda roda: ela é uma só.
    comandos, rodar = _comandos(monkeypatch, 5.2)
    assert nitidez.adiantar("w.mp4", "robo_2", rodar) is True
    assert comandos[0] == ["sudo", "-n", "systemctl", "stop", nitidez.UNIDADE] and len(comandos) == 2
    assert os.listdir(nitidez.PASTA) == ["robo_2.pedida"]
    # Sem a unidade, o rascunho segue como veio, e o registro diz.
    comandos, rodar = _comandos(monkeypatch, 5.2, resultado=1)
    assert nitidez.adiantar("w.mp4", "robo_3", rodar) is False and nitidez.NAO_SAIU in _anotado()
    monkeypatch.setattr(nitidez, "LIGADO", False)
    assert nitidez.adiantar("w.mp4", "robo_3", lambda _a: pytest.fail("desligada, nem liga")) is False


@pytest.mark.parametrize("fica_pronto", [True, False])
def test_o_ensaio_faz_o_caminho_do_rascunho_e_limpa_a_pasta(monkeypatch, capsys, fica_pronto):
    monkeypatch.setattr(nitidez, "_da_fonte", lambda _quantos: [("bom.mp4", 2.0), ("fraco.mp4", 5.0)])
    monkeypatch.setattr(nitidez, "beirada_do", lambda video: 5.0 if video == "fraco.mp4" else 2.6)
    monkeypatch.setattr(nitidez.videos, "duracao", lambda _video, timeout=30: 19.0)
    ligados = []

    def rodar(argumentos):
        ligados.append(argumentos)
        if fica_pronto and "adiantar" in argumentos:
            assert argumentos[-2:] == ["fraco.mp4", nitidez.ENSAIO]
            os.makedirs(nitidez.PASTA, exist_ok=True)
            open(nitidez._pronto(nitidez.ENSAIO), "wb").close()
        return 0
    monkeypatch.setattr(nitidez, "_rodar", rodar)
    monkeypatch.setattr(nitidez.time, "sleep", lambda _s: None)
    assert nitidez.ensaiar(espera=0.05) == (0 if fica_pronto else 1)
    dito = capsys.readouterr().out
    assert ("beirada de 5.0 px para 2.6 px" in dito) is fica_pronto and "Pasta limpa: sim" in dito and "fraco" not in dito
    assert len(ligados) == 2 and ligados[1][2:4] == ["systemctl", "stop"]
    # Com o rascunho de verdade em andamento, o ensaio não mexe na pasta.
    with open(nitidez._pedida("robo_1"), "w", encoding="utf-8"):
        pass
    assert nitidez.ensaiar() == 1 and os.listdir(nitidez.PASTA) == ["robo_1.pedida"] and len(ligados) == 2


def test_o_rascunho_so_usa_o_video_inteiro(monkeypatch):
    _comandos_, rodar = _comandos(monkeypatch, 5.2)
    assert nitidez.adiantado("v.mp4", "robo_1") == ""
    assert nitidez.adiantar("v.mp4", "robo_1", rodar)
    # Ainda rodando: o rascunho vai sem ela, e o registro conta.
    assert nitidez.adiantado("v.mp4", "robo_1") == "" and nitidez.ATRASADA in _anotado()

    def refazer(_video, destino, ate=nitidez.ESPERA):
        assert os.listdir(nitidez.PASTA) == ["robo_1.pedida"]
        with open(destino, "wb") as arquivo:
            arquivo.write(b"nitido")
        assert nitidez.adiantado("v.mp4", "robo_1") == ""
        return destino
    monkeypatch.setattr(nitidez, "para_postar", refazer)
    assert nitidez.main(["adiantar", "v.mp4", "robo_1"]) == 0
    pronto = nitidez.adiantado("v.mp4", "robo_1")
    assert os.path.basename(pronto) == "robo_1.mp4" and nitidez.USADA in _anotado()
    assert nitidez.adiantado("w.mp4", "robo_2") == "" and nitidez.adiantado("w.mp4", "") == ""
    parados = []
    nitidez.largar(lambda argumentos: parados.append(argumentos) or 0)
    assert len(parados) == 1 and os.listdir(nitidez.PASTA) == []
    nitidez.largar(lambda _a: pytest.fail("sem nada pedido, nada a parar"))
    # A que não sai não deixa sobra com o nome que o rascunho procura.
    monkeypatch.setattr(nitidez, "para_postar", lambda _video, destino, ate=nitidez.ESPERA: open(destino, "wb").close() or "")
    assert nitidez.main(["adiantar", "v.mp4", "robo_1"]) == 1 and os.listdir(nitidez.PASTA) == []


def test_o_rascunho_do_robo_e_editado_em_cima_do_nitido_que_fica_ate_o_separado_sair(monkeypatch, tmp_path):
    import db
    import robo_shopee_video as robo
    editados = []

    def editar(video, _foto, destino, _nome, anotar=None, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        anotar["refazer"] = {"textos": {}}
        return "", robo.edicao_video.COM_LEGENDAS, ""
    db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO, "edicao_ligada": True})
    monkeypatch.setattr(robo.ps, "anuncio_do_produto", lambda _video: {"foto": b"\xff\xd8\xfffoto", "nome": "Piscina", "preco": 9.9})
    monkeypatch.setattr(robo, "cupom_do_video", lambda *_a: "")
    monkeypatch.setattr(robo.narracao, "narrar_para_postar", lambda *_a: "")
    monkeypatch.setattr(robo.separacao, "separar_para_postar", lambda *_a: "")
    monkeypatch.setattr(robo.edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(nitidez, "_rodar", lambda _argumentos: 0)
    original, copia, edicao = tmp_path / "original.mp4", str(tmp_path / "copia.mp4"), {}
    original.write_bytes(b"como veio")
    video = {"id": "viral:clone_1_1", "arquivo": str(original), "link": "https://s.shopee.com.br/x"}
    nome = robo.ident_da_fonte(video["id"])
    os.makedirs(nitidez.PASTA)
    with open(os.path.join(nitidez.PASTA, f"{nome}.mp4"), "wb") as arquivo:
        arquivo.write(b"nitido")
    robo.copiar_para_o_rascunho(video, "viral", copia, edicao=edicao, narrar=True)
    assert editados == [b"nitido"]
    with open(edicao["guardado"]["original"], "rb") as arquivo:
        assert arquivo.read() == b"nitido"
    # O rascunho que para no celular volta no horário seguinte com ele; com o separado solto, ele sai do disco.
    assert os.listdir(nitidez.PASTA) == [f"{nome}.mp4"] and original.exists()
    db.salvar_config(robo.CHAVE_DO_SEPARADO, {"video": video, "ident": nome, "separado_em": "2026-10-22T09:00:00"})
    robo.soltar_o_separado("rascunho salvo", tirar_a_reserva=False)
    assert os.listdir(nitidez.PASTA) == []


def test_a_imagem_que_vai_ser_aproximada_conta_como_fica_na_tela(monkeypatch, tmp_path):
    # O vídeo com a foto do criador no alto vai aproximado (tira_do_alto), e a beirada de 3,3 px passa a ter 4,3.
    monkeypatch.setattr(nitidez.tira_do_alto, "parada_no_alto", lambda _video: 0.225)
    pedidos = _programa(monkeypatch, 3.3, {"quadros": 450, "pela_rede": 115, "segundos": 600})
    destino = str(tmp_path / "nitido.mp4")
    assert nitidez.para_postar("v.mp4", destino) == destino
    # A rede trabalha com a medida do arquivo, que ainda não foi aproximado.
    assert pedidos[1][2:4] == ["--beirada", "3.30"] and round(nitidez.beirada_na_tela("v.mp4"), 1) == 4.3

"""Os estilos da edição do servidor (estilos_da_edicao e desenho_dos_estilos): o plano, o som e o desenho."""
import json
import os
import random
import shutil
import subprocess

import pytest

import edicao_video
import estilos_da_edicao as ee
import videos

FALA = "Esse aqui é o melhor protetor solar agora pro verão, ele tem 70 FPS, é muito resistente à água e ainda é toque seco."


def palavras(texto, inicio=0.0, passo=0.3, dura=0.26):
    return [{"texto": p, "t": round(inicio + i * passo, 2), "fim": round(inicio + i * passo + dura, 2)}
            for i, p in enumerate(texto.split())]


def em_blocos(texto, letras=22, **tempo):
    return [" ".join(p["texto"] for p in bloco) for bloco in ee.blocos_da_fala(palavras(texto, **tempo), set(), letras)]


# --- Os blocos da fala ---

def test_a_legenda_quebra_onde_a_frase_quebra():
    # A divisão simples (encher até caber) partia "ele tem 70 | FPS" e juntava o fim de uma frase com o começo de outra.
    blocos = em_blocos(FALA)
    assert "ele tem 70 FPS," in blocos and "agora pro verão," in blocos
    assert not any(bloco.split()[-1].lower() in edicao_video.PALAVRAS_DE_LIGACAO | ee.PEDEM_A_SEGUINTE for bloco in blocos)
    assert " ".join(blocos) == FALA                          # nenhuma palavra se perde nem troca de lugar
    assert all(len(bloco) <= 22 and len(bloco.split()) <= ee.PALAVRAS_DO_BLOCO for bloco in blocos)


def test_a_pausa_e_o_fim_da_frase_separam_os_blocos():
    fala = palavras("Olha só") + palavras("que lindo.", inicio=2.0) + palavras("Amei demais", inicio=2.6)
    blocos = [[p["texto"] for p in b] for b in ee.blocos_da_fala(fala, set(), 24)]
    assert blocos == [["Olha", "só"], ["que", "lindo."], ["Amei", "demais"]]


def test_uma_palavra_maior_que_o_bloco_vai_sozinha_e_inteira():
    assert em_blocos("tem otorrinolaringologicamente comprovado", letras=20)[1] == "otorrinolaringologicamente"


def test_cada_bloco_tem_um_destaque_so():
    fala = palavras("protetor solar que protege")
    bloco = ee.blocos_da_fala(fala, {0, 1, 3}, 40)[0]
    assert [p["forte"] for p in bloco] == [True, True, False, False]


# --- As marcas da IA ---

def test_as_marcas_erradas_da_ia_ficam_de_fora(monkeypatch):
    resposta = {"fala": "produto", "musica": "sim", "fortes": [0, 5, 99, "x", 3, True], "arremate": 77,
                "emojis": [{"palavra": 5, "emoji": "sol"}, {"palavra": 5, "emoji": "dinossauro"}, {"palavra": 200, "emoji": "sol"},
                           "sol"],
                "produto": [{"inicio": 1, "x": 50, "y": 60}, {"inicio": "a"}, {"inicio": 3, "x": 400, "y": 0}],
                "rostos": [{"inicio": 0, "fim": 5, "topo": 5, "base": 20}, {"inicio": 0, "fim": 5, "topo": 30, "base": 10}]}
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: resposta)
    marcas = ee.marcas_da_ia("v.mp4", ee.ZOEIRA, "Protetor", palavras(FALA), 9.0)
    assert marcas["fala"] == "produto" and "musica" not in marcas and marcas["arremate"] is None
    assert marcas["fortes"] == {0, 5}                        # "o" (3) é de ligação; 99, "x" e True não são números dela
    assert marcas["emojis"] == [(5, "sol")]
    assert marcas["produto"] == [(1, 360, 768), (3, 634, 154)]    # o lugar fora da tela volta para dentro dela
    assert marcas["rostos"] == [(0, 5, 64, 256)]


def test_sem_a_resposta_da_ia_a_palavra_mais_longa_e_a_forte(monkeypatch):
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: {})
    marcas = ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Protetor", palavras(FALA), 9.0)
    assert {palavras(FALA)[i]["texto"] for i in marcas["fortes"]} >= {"melhor", "protetor"}
    assert not marcas["respondeu"] and marcas["emojis"] == [] and marcas["produto"] == []


def test_a_conversa_de_fundo_vira_video_sem_fala(monkeypatch):
    # O massageador de 21/12: a fala era conversa de fundo e não podia virar legenda (lição 43).
    pedidos = []

    def ia(video, pedido):
        pedidos.append(pedido)
        if "As palavras faladas" in pedido:
            return {"fala": "conversa"}
        return {"musica": False, "suspense": 4, "textos": [
            {"inicio": 0, "texto": "Quando o pé pede arrego", "forte": "arrego", "emoji": "tonto"},
            {"inicio": 0.5, "texto": "Colado no de antes", "forte": "", "emoji": ""},
            {"inicio": 3, "texto": "Só hoje com 50% de desconto", "forte": "hoje", "emoji": ""},
            {"inicio": 5, "texto": "Mas o pé agradece", "forte": "agradece", "emoji": "invalido"}]}
    monkeypatch.setattr(ee, "_perguntar", ia)
    marcas = ee.marcas_da_ia("v.mp4", ee.ZOEIRA, "Massageador", palavras("a minha é de biqueira"), 10.0)
    assert len(pedidos) == 2 and marcas["fala"] == "conversa"
    # O colado no de antes não dá tempo de ler, e o do desconto promete; o emoji de fora da lista sai, e o texto fica.
    assert [(t["texto"], t["emoji"]) for t in marcas["textos"]] == [("Quando o pé pede arrego", "tonto"),
                                                                    ("Mas o pé agradece", "")]


def test_os_pedidos_a_ia_dizem_as_regras(monkeypatch):
    pedido = ee._pedido_sem_fala(ee.ZOEIRA, "Mop", 12.0, 6)
    assert "nome de marca" in pedido and "corpo" in pedido and "sem mandar comprar" in pedido and "preço" in pedido
    assert "0:Esse 1:aqui" in ee._pedido_com_fala(ee.DINAMICO, "Protetor", palavras(FALA), 9.0)


# --- O plano ---

def plano(estilo, texto=FALA, marcas=None, duracao=9.0, musica="/m/musica_calma.m4a", monkeypatch=None, **mais):
    legendas = [(0.0, duracao - 0.5, texto, [(p["t"], p["fim"]) for p in palavras(texto)])] if texto else []
    marcas = {"fala": "produto", "fortes": {4, 5, 6, 12, 16, 22}, "emojis": [(5, "sol"), (18, "gota")], "arremate": 16,
              "produto": [(0, 400, 700)], "rostos": [], **(marcas or {})}
    return ee.plano_do_video("v.mp4", estilo, "Protetor", {"chamada": "Toca aqui"}, legendas, duracao, marcas,
                             musica=musica, cor=(30, 90, 210), letra=mais.pop("letra", ee.LETRAS[estilo][0]),
                             sorte=random.Random(3), **mais)


@pytest.fixture
def som_do_video(monkeypatch):
    """O som do vídeo, sem ffmpeg: um vídeo com voz a -24 LUFS e as pausas em silêncio."""
    estado = {"mudo": False, "fundo": 40.0, "irregular": False}
    monkeypatch.setattr(videos, "mudo", lambda v: estado["mudo"])
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -24.0)
    monkeypatch.setattr(ee, "fundo_das_pausas", lambda v, p: estado["fundo"])
    monkeypatch.setattr(ee, "_voz_irregular", lambda v, p: estado["irregular"])
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d: [])
    return estado


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("letra", [0, 1, 2])
def test_todo_texto_fica_no_lugar_livre_do_app(som_do_video, estilo, letra):
    # Abaixo da miniatura e da chamada do robô e acima da seta, dentro do que o app mostra (lição 47).
    p = plano(estilo, letra=ee.LETRAS[estilo][letra])
    assert ee.PE <= edicao_video.CAIXA_DAS_SETINHAS[1] and ee.TOPO > 1280 * 0.26
    for texto in p["textos"]:
        for linha in texto["linhas"]:
            frase = " ".join(w["texto"] for w in linha["palavras"])
            assert ee.TOPO <= linha["y"] - linha["tam"] * 0.55 and linha["y"] + linha["tam"] * 0.55 <= ee.PE + 2, frase
            assert ee._largura(frase, p["letra"], linha["tam"]) <= ee.LARGURA_DOS_TEXTOS + 1, frase
    for emoji in p["emojis"]:
        assert emoji["y"] + emoji["tam"] / 2 <= edicao_video.CAIXA_DAS_SETINHAS[1]


def test_as_palavras_aparecem_quando_sao_ditas_e_todas(som_do_video):
    p = plano(ee.DINAMICO)
    na_tela = [(w["texto"], w["t"]) for t in p["textos"] for linha in t["linhas"] for w in linha["palavras"]]
    ditas = [(ee._limpa(w["texto"]).lower(), w["t"]) for w in palavras(FALA)]
    assert [w.lower() for w, _t in na_tela] == [w for w, _t in ditas]
    assert all(0 <= dita - tela <= ee.ADIANTA + 0.011 for (_w, tela), (_x, dita) in zip(na_tela, ditas))
    fins = [t["fim"] for t in p["textos"]]
    assert fins == sorted(fins) and fins[-1] <= 9.0


def test_a_palavra_forte_contrasta_com_o_produto():
    # A palavra azul sumia no frasco azul (22/12/2026).
    for _ in range(20):
        de_cima, de_baixo, contorno = ee._cores_da_palavra_forte((30, 90, 210), random.Random(_))
        assert de_baixo not in ((40, 130, 255),) and max(contorno) < 70
    assert ee._cores_da_palavra_forte(None, random.Random(1)) in ee.DEGRADES
    assert ee._cores_da_palavra_forte((240, 240, 240), random.Random(2)) in ee.DEGRADES


def test_o_zoom_nao_corta_a_cabeca_de_quem_aparece():
    marcas = {"rostos": [(0, 8, 51, 230)]}
    y = ee._sem_cortar_o_rosto(700, 1.18, 1.0, 2.0, marcas)
    assert y + (51 - y) * 1.18 >= 15                         # o alto do rosto continua na tela
    assert ee._sem_cortar_o_rosto(700, 1.18, 9.0, 9.5, marcas) == 700     # sem rosto naquela hora, o pedido


def test_o_texto_foge_do_rosto(som_do_video):
    # Com um rosto no alto da faixa dos textos, cada bloco desce até o pé dela; sem ele, fica no alto.
    pes = lambda p: [t["linhas"][-1]["y"] + t["linhas"][-1]["tam"] * 0.58 for t in p["textos"]]
    assert min(pes(plano(ee.ZOEIRA, marcas={"rostos": [(0, 9, 300, 520)], "emojis": []}))) >= ee.PE - 3
    assert min(t["linhas"][0]["y"] for t in plano(ee.ZOEIRA)["textos"]) < ee.TOPO + 80


def test_o_suspense_so_entra_num_vao_sem_texto():
    blocos = [[{"t": 0.1, "fim": 1.0}], [{"t": 4.0, "fim": 5.0}], [{"t": 5.5, "fim": 6.5}]]
    assert ee._lugar_do_suspense(2.0, blocos, 10) == 2.0
    assert ee._lugar_do_suspense(5.1, blocos, 10) == 2.81    # não cabe entre o 2º e o 3º: o vão mais perto
    assert ee._lugar_do_suspense(9.0, blocos, 10) is None    # longe demais do momento que a IA viu


def test_no_dinamico_cada_cena_tem_a_sua_passagem_e_a_troca_cai_no_corte_do_video(som_do_video, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d: [3.05])
    p = plano(ee.DINAMICO)
    cenas, passagens = p["cenas"], p["passagens"]
    assert cenas[0]["t"] == 0 and cenas[-1]["fim"] == 9.0 and [c["t"] for c in cenas[1:]] == [c["fim"] for c in cenas[:-1]]
    assert 3.05 in [c["t"] for c in cenas] and len(passagens) == len(cenas) - 1
    assert all(c["fim"] - c["t"] >= ee.CENA_MINIMA - 0.01 for c in cenas)
    tipos = [t["tipo"] for t in passagens]
    assert all(a != b for a, b in zip(tipos, tipos[1:]))
    assert p["emojis"] == [] and [e["som"] for e in p["som"]["efeitos"]].count("whoosh") == len(passagens)
    # O impacto nunca cai em cima de uma passagem.
    assert all(not t["t"] - 0.3 < i < t["fim"] + 0.25 for i in p["impactos"] for t in passagens)


def test_o_mesmo_estilo_nunca_vem_duas_vezes_seguidas(bm):     # bm: o banco com as tabelas
    vezes = [ee.estilo_da_vez() for _ in range(12)]
    assert all(a != b for a, b in zip(vezes, vezes[1:])) and set(vezes) <= set(ee.ESTILOS)
    assert ee.estilo_da_vez(ee.ZOEIRA) == ee.ZOEIRA == ee.estilo_da_vez(ee.ZOEIRA)       # o pedido manda
    assert ee.estilo_da_vez() != ee.ZOEIRA


# --- O som ---

def test_a_musica_so_entra_no_video_sem_musica(som_do_video):
    # "Duas músicas em cima, não faz sentido" (Rafael, 21/12/2026).
    com = plano(ee.ZOEIRA, marcas={"musica": False})["som"]
    assert com["musica"]["de"] == ee.MUSICA_CHEIA["musica_calma.m4a"] and com["musica"]["ganho_db"] == ee.MUSICA_COM_VOZ
    assert com["original"]["ganho_db"] == 8.0 and len(com["musica"]["abaixar"]) == 1
    assert "musica" not in plano(ee.ZOEIRA, marcas={"musica": True})["som"]
    som_do_video["fundo"] = 6.0                              # a IA não ouviu, mas o fundo das pausas está cheio
    assert "musica" not in plano(ee.ZOEIRA, marcas={"musica": False})["som"]
    som_do_video["fundo"] = 40.0
    assert "musica" not in plano(ee.ZOEIRA, com_musica=False)["som"]                      # desligada no painel


def test_a_conversa_de_fundo_nao_fica_no_som(som_do_video):
    textos = [{"inicio": 0.0, "texto": "Pé cansado", "forte": "cansado", "emoji": ""},
              {"inicio": 3.0, "texto": "Pé feliz", "forte": "feliz", "emoji": ""}]
    p = plano(ee.ZOEIRA, marcas={"fala": "conversa", "textos": textos, "suspense": None})
    assert "original" not in p["som"] and p["som"]["musica"]["ganho_db"] == 0.0 and not p["som"]["musica"]["abaixar"]
    na_tela = " ".join(w["texto"] for t in p["textos"] for linha in t["linhas"] for w in linha["palavras"])
    assert na_tela == "PÉ CANSADO PÉ FELIZ"


def test_o_volume_de_cada_som_e_o_medido():
    # O ganho de cada efeito sai do volume dele: um arquivo trocado sem medir de novo sairia alto ou baixo demais.
    if not shutil.which("ffmpeg"):
        pytest.skip("sem ffmpeg")
    import numpy
    for nome, volume in ee.VOLUME_DOS_SONS.items():
        dados = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(ee.PASTA, "sons", f"{nome}.flac"), "-f", "f32le",
                                "-ac", "1", "-ar", "48000", "-"], capture_output=True, check=True).stdout
        som, janela = numpy.frombuffer(dados, numpy.float32), 14400
        maior = max(numpy.sqrt(numpy.mean(som[i:i + janela] ** 2)) for i in range(0, max(1, len(som) - janela // 2), 2400))
        assert abs(20 * numpy.log10(maior) - volume) < 1.0, nome
        assert ee._ganho(nome, True) <= ee._ganho(nome, False)


# --- O vídeo que serve ---

@pytest.mark.parametrize("textos, medidas, duracao, porque", [
    ({}, (720, 1280), 10, "sem os textos da IA"),
    ({"nome": "x"}, (720, 1280), 3, "a duração do vídeo"),
    ({"nome": "x"}, (1280, 720), 10, "o vídeo não é em pé"),
    ({"nome": "x", "texto_no_video": True}, (720, 1280), 10, "o vídeo já tem texto próprio na tela"),
    ({"nome": "x", "legenda_no_video": True}, (720, 1280), 10, "o vídeo já tem texto próprio na tela"),
    ({"nome": "x", "por_cima": [(10, 90, 35, 45, 0.0, 6.0)]}, (720, 1280), 10,
     "o criador pôs algo no lugar dos nossos textos"),
    ({"nome": "x", "por_cima": [(10, 90, 35, 45, 0.0, 2.0)]}, (720, 1280), 10, ""),
    ({"nome": "x"}, (1080, 1920), 10, "")])
def test_o_video_que_nao_serve_vai_com_a_edicao_normal(monkeypatch, textos, medidas, duracao, porque):
    monkeypatch.setattr(videos, "medidas_na_tela", lambda video: medidas)
    assert ee.porque_nao_serve("v.mp4", textos, duracao) == porque


# --- O desenho, com um vídeo de verdade ---

@pytest.fixture
def video(tmp_path):
    """Um vídeo de 6 s cujo brilho sobe sem parar (cada quadro é diferente do anterior), com um tom no som."""
    if not shutil.which("ffmpeg"):
        pytest.skip("sem ffmpeg")
    caminho = str(tmp_path / "bruto.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=black:s=360x640:r=30:d=6,geq=lum='40+N':cb=128:cr=128", "-f", "lavfi", "-i",
                    "sine=frequency=300:sample_rate=48000:duration=6", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
                    "yuv420p", "-c:a", "aac", "-shortest", caminho], check=True)
    return caminho


def brilhos(caminho, x=20, y=1200):
    """O brilho de um canto sem texto, quadro a quadro."""
    dados = subprocess.run(["ffmpeg", "-v", "error", "-i", caminho, "-vf", f"crop=16:16:{x}:{y},scale=1:1,format=gray", "-f",
                            "rawvideo", "-"], capture_output=True, check=True).stdout
    return list(dados)


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_o_video_desenhado_anda_do_comeco_ao_fim_e_tem_a_mesma_duracao(video, tmp_path, monkeypatch, estilo):
    # Na 1ª versão (22/12/2026), cada pedaço depois do primeiro repetia o 1º quadro dele, e a imagem congelava.
    monkeypatch.setattr(ee, "_perguntar", lambda v, pedido: {})
    monkeypatch.setattr(edicao_video, "legendas_no_tempo", lambda v, legendas: (
        [(0.2, 5.0, "Olha só que coisa linda demais", [(0.2 + i * 0.8, 0.8 + i * 0.8) for i in range(6)])], "", ""))
    (tmp_path / "saida").mkdir()
    destino = str(tmp_path / "saida" / "corpo.mp4")
    textos = {"nome": "Luminária", "legendas": [(0.2, 5.0, "Olha só que coisa linda demais")], "chamada": "Toca aqui"}
    porque, plano = ee.corpo(video, estilo, "Luminária", textos, destino,
                             musica=os.path.join(edicao_video.PASTA_DA_MIDIA, "musica_calma.m4a"), cor=(200, 30, 40))
    assert porque == "" and plano["estilo"] == estilo
    assert videos.medidas_na_tela(destino) == (720, 1280) and abs(videos.duracao(destino) - videos.duracao(video)) < 0.1
    vistos = brilhos(destino)
    assert abs(len(vistos) - 180) <= 2
    parados = sum(1 for a, b in zip(vistos[::10], vistos[10::10]) if b <= a)
    # O clarão e as passagens mexem no brilho por uns quadros; fora deles, ele sobe do começo ao fim.
    assert parados <= 3 and vistos[-20] > vistos[70] + 40 > vistos[5] + 70
    assert -30 < videos.volume_do_som(destino) < -8
    assert os.listdir(tmp_path / "saida") == ["corpo.mp4"]                   # nada pela metade fica na pasta


def test_o_desenho_que_falha_deixa_a_edicao_normal(tmp_path, monkeypatch, som_do_video):
    monkeypatch.setattr(ee, "_perguntar", lambda v, pedido: {})
    monkeypatch.setattr(ee, "desenhar", lambda plano, destino: ee.SEM_O_DESENHO)
    monkeypatch.setattr(videos, "duracao", lambda v: 9.0)
    monkeypatch.setattr(videos, "medidas_na_tela", lambda v: (720, 1280))
    destino = str(tmp_path / "corpo.mp4")
    porque, _plano = ee.corpo("v.mp4", ee.ZOEIRA, "Luminária", {"nome": "Luminária", "gancho": "Olha só isso"}, destino)
    assert porque == ee.SEM_O_DESENHO and not os.path.exists(destino)


def test_editar_para_postar_poe_as_pecas_do_robo_por_cima_do_estilo(tmp_path, monkeypatch):
    chamadas, video = {}, str(tmp_path / "bruto.mp4")
    monkeypatch.setattr(videos, "mudo", lambda v: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -16.0)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *a, **k: {
        "nome": "Luminária", "chamada": "Toca aqui", "vantagem": "Dobra e carrega", "gancho": "Cansou do escuro?",
        "legendas": [(0.0, 2.0, "Olha isso")], "musica": "calma"})
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *a, **k: ({}, 0, 0))

    def corpo(video, estilo, nome, textos, destino, escolhas=None, musica="", cor=None):
        chamadas["corpo"] = (estilo, nome, os.path.basename(musica))
        open(destino, "wb").write(b"corpo")
        return "", {}

    def editar_2(video, foto, destino, comeco, meio, fim, *resto, **mais):
        chamadas["editar_2"] = (os.path.basename(video), comeco, meio, fim, resto[2], resto[6])
        return "", {"textos": [fim], "original": 6.0}
    monkeypatch.setattr(ee, "corpo", corpo)
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    destino = str(tmp_path / "pronto.mp4")
    motivo, como, _detalhe = edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.ZOEIRA)
    assert motivo == "" and como.endswith("no estilo Zoeira") and chamadas["corpo"] == (ee.ZOEIRA, "Luminária",
                                                                                        "musica_calma.m4a")
    # Por cima do corpo, só a chamada do fim: sem a frase do começo, a vantagem, a música e a legenda de novo.
    assert chamadas["editar_2"] == ("pronto_estilo.mp4", None, None, "Toca aqui", None, [])
    assert not os.path.exists(str(tmp_path / "pronto_estilo.mp4"))
    # O vídeo que não serve para o estilo vai com a edição de sempre.
    monkeypatch.setattr(ee, "corpo", lambda *a, **k: ("o vídeo não é em pé", None))
    motivo, como, _detalhe = edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.ZOEIRA)
    assert motivo == "" and "no estilo" not in como and chamadas["editar_2"][0] == "bruto.mp4"


def test_um_erro_no_estilo_nunca_deixa_a_pessoa_sem_o_video(monkeypatch, tmp_path):
    monkeypatch.setattr(ee, "_corpo", lambda *a: 1 / 0)
    assert ee.corpo("v.mp4", ee.ZOEIRA, "Luminária", {}, str(tmp_path / "c.mp4")) == ("erro (ZeroDivisionError)", None)
    assert ee.corpo("v.mp4", ee.NORMAL, "Luminária", {}, str(tmp_path / "c.mp4"))[0] == "o estilo é o normal"


# --- As peças ---

def test_as_letras_tem_os_acentos_do_portugues_e_os_emojis_existem():
    from PIL import ImageFont
    vazio = {}
    for letra in {json.dumps(letra, sort_keys=True) for letras in ee.LETRAS.values() for letra in letras}:
        arquivo = os.path.join(ee.PASTA, "letras", json.loads(letra)["arquivo"])
        fonte = ImageFont.truetype(arquivo, 60)
        vazio[arquivo] = fonte.getmask("\uffff").getbbox()
        for c in "ãõçáéíóúâêôÃÕÇÁÉÍÓÚÂÊÔ!?%0123456789":
            assert fonte.getmask(c).getbbox() and bytes(fonte.getmask(c)) != bytes(fonte.getmask("\uffff")), (arquivo, c)
    assert len(ee.EMOJIS) >= 100 and {"sol", "olhos", "fogo", "rindo"} <= set(ee.EMOJIS)
    assert os.path.exists(os.path.join(ee.PASTA, "LICENCAS.md"))

"""
A cena da frase do começo dos vídeos que o servidor edita sozinho (cena_da_frase e desenho_da_cena): a frase em partes, a
escolha da cena, os desenhos, o som e o lugar dela entre a capa e o vídeo. Pedido do Rafael de 24/12/2026, P463 1.
"""
import io
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime

import pytest

import cena_da_frase
import db
import edicao_video
import estilos_da_edicao
import olhar_critico
import separacao_shopee_video
import videos
from conftest import na_tela_menor
from fuso import fuso_horario

SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
FRASE = "Achei na Shopee o vestido que rouba a cena"
SEM_BUSCA = "O vestido que rouba a cena"        # a mesma, sem a abertura da busca na vez dela


def _no_tempo(cena, t):
    """O quadro da cena nesse segundo (numpy), na tela de 720x1280."""
    import numpy
    from PIL import Image
    desenhado = cena.no_tempo(t)
    assert desenhado.shape == (1920, 1080, 3)       # a cena sai no tamanho do vídeo
    return numpy.asarray(na_tela_menor(Image.fromarray(desenhado))).astype(int)


def _na_tela(desenhado):
    """O desenho (numpy, no tamanho do vídeo) na tela de 720x1280."""
    import numpy
    from PIL import Image
    return numpy.asarray(na_tela_menor(Image.fromarray(numpy.clip(desenhado, 0, 255).astype("uint8"))))


def _quadro(cor=(200, 150, 110)):
    """Um 1º quadro claro, com um produto no meio."""
    from PIL import Image, ImageDraw
    imagem = Image.new("RGB", (720, 1280), cor)
    desenho = ImageDraw.Draw(imagem)
    for y in range(0, 1280, 80):
        desenho.rectangle((0, y, 720, y + 36), fill=(236, 228, 214))
    desenho.rectangle((210, 520, 510, 1000), fill=(120, 24, 48))
    saida = io.BytesIO()
    imagem.save(saida, "PNG")
    return saida.getvalue()


@pytest.fixture
def banco():
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def test_a_frase_vai_em_partes_com_a_mais_forte_no_fim():
    partes = cena_da_frase.partes_da_frase
    assert partes(FRASE) == {"cima": "Achei na Shopee", "linhas": ["o vestido que"], "forte": "rouba a cena"}
    assert partes("Achei na Shopee a air fryer que deixa ver tudo")["forte"] == "deixa ver tudo"
    assert partes("Chega de protetor que fica melado") == {"cima": "", "linhas": ["Chega de protetor que"], "forte": "fica melado"}
    # A do "POV: você..." leva só o POV em cima; a comprida, o meio em duas linhas.
    assert partes("POV: você não torce mais pano")["cima"] == "POV"
    comprida = partes("Olha como esse vestido valoriza a silhueta!")
    assert len(comprida["linhas"]) == 2 and comprida["forte"] == "a silhueta!"
    assert partes("Cansou de chinelo duro que machuca?")["linhas"] == ["Cansou de chinelo", "duro que"]
    # A linha de cima não acaba em "de", e o "sem" e o "não" vão com o que negam.
    assert partes("Quem passa o dia de chinelo ama")["forte"] == "de chinelo ama"
    assert partes("Fure e rompa sem sofrer na obra")["forte"] == "sem sofrer na obra"
    assert partes("POV: você não torce mais pano")["forte"] == "não torce mais pano"
    # A curta vai inteira em dourado, e nada se perde nem fica um artigo sozinho no meio.
    assert partes("Achei na Shopee a serra mármore") == {"cima": "Achei na Shopee", "linhas": [], "forte": "a serra mármore"}
    for frase in (FRASE, "Um detalhe simples muda a manhã", "Fure e rompa sem sofrer na obra", "Dá vontade de comer a caixa inteira",
                  "Procurando a bermuda ideal para a praia?", "Quem mora de aluguel precisa disso", "Achei na Shopee",
                  "Olha a variedade de estampas desse kit", "Lindo!"):
        partida = partes(frase)
        juntas = " ".join([partida["cima"]] + partida["linhas"] + [partida["forte"]]).split()
        assert juntas == frase.split() and len(partida["forte"]) <= cena_da_frase.MAXIMO_DA_FORTE, partida
        assert all(len(linha) > 3 for linha in partida["linhas"]), partida
    assert partes("") is None and partes(None) is None


def test_a_cena_e_a_da_ia_ou_a_das_palavras_e_nunca_a_do_video_anterior(banco):
    assert cena_da_frase.escolher({"cenas": ["luz"], "gancho": SEM_BUSCA}, "Air fryer") == "luz"
    # A mesma escolha no vídeo seguinte dá lugar à que combina com o produto; o tênis, ao laço do cadarço.
    assert cena_da_frase.escolher({"cenas": ["luz"], "gancho": SEM_BUSCA}, "Tênis feminino") == "cadarco"
    assert cena_da_frase.escolher({"cenas": ["inventada"], "gancho": SEM_BUSCA}, "Tênis feminino") != "cadarco"
    for nome, cena in (("Tesoura de poda", "corte"), ("Mop giratório", "embacado"), ("Luminária de mesa", "luz"),
                       ("Calça legging", "cortina"), ("Batom matte", "camarim"), ("Chaveiro", "")):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == cena, nome
    ultimas = [cena_da_frase.escolher({"cenas": ["holofote"]}, "Chaveiro") for _ in range(12)]
    assert all(a != b for a, b in zip(ultimas, ultimas[1:])) and set(ultimas) <= set(cena_da_frase.CENAS)


def test_das_que_combinam_vai_a_que_esta_ha_mais_tempo_sem_aparecer(banco):
    # 25/12/2026: com uma escolha só da IA por vídeo, 18 de 25 aberturas eram a cortina ou a lâmina, e a caixa, nenhuma.
    textos = {"gancho": SEM_BUSCA, "cenas": ["cortina", "corte", "caixa"]}
    assert [cena_da_frase.escolher(textos, "Vestido") for _ in range(6)] == ["cortina", "corte", "caixa"] * 2
    # A que só ela faz sentido vai sempre que não é a do vídeo anterior, e o zíper, no que fecha com zíper, passa na frente.
    assert cena_da_frase.escolher({"gancho": SEM_BUSCA, "cenas": ["corte"]}, "Tesoura") == "corte"
    da_mochila = {"gancho": SEM_BUSCA, "cenas": ["luz", "ziper", "cortina"]}
    assert [cena_da_frase.escolher(da_mochila, "Mochila Escolar") for _ in range(3)] == ["ziper", "luz", "ziper"]
    assert len(db.ler_config(cena_da_frase.CHAVE, {})["usadas"]) == 10


def test_a_busca_so_vai_na_frase_de_quem_procurou_e_entra_na_vez_dela(banco):
    """A barra de busca (28/12/2026): quem diz se ela serve é a frase, e não a IA, e ela se reveza com as que combinam com o produto."""
    for frase, eh in ((FRASE, True), ("Como tirar mancha do sofá sem lavar", True), ("Existe um rodo que torce sozinho", True),
                      ("Como assim esse rodo torce sozinho?", False), ("POV: você achou o rodo", False), (SEM_BUSCA, False),
                      ("Eu: não tenho um tênis que combina com tudo", False), ("", False), (None, False)):
        assert cena_da_frase.de_busca("Rodo", frase) is eh, frase
    textos = {"gancho": FRASE, "cenas": ["luz", "corte"]}
    assert [cena_da_frase.escolher(textos, "Chaveiro") for _ in range(6)] == ["luz", "corte", "busca"] * 2
    # A do próprio produto e a feita para ele passam na frente, e, sem a escolha da IA, ela se reveza com a das palavras.
    assert cena_da_frase.escolher({"gancho": FRASE, "cenas": ["ziper"]}, "Mochila Escolar") == "ziper"
    assert cena_da_frase.escolher(textos, "Relógio Masculino") == "mostrador"
    assert [cena_da_frase.escolher({"gancho": FRASE}, "Calça legging") for _ in range(4)] == ["cortina", "busca"] * 2
    # Na frase que não é de busca, nunca, nem por sorteio.
    assert "busca" not in [cena_da_frase.escolher({"gancho": SEM_BUSCA}, "Chaveiro") for _ in range(30)]
    # Com o texto do criador no 1º quadro, ela serve: tapa o quadro inteiro.
    assert "busca" in cena_da_frase.TAPAM_TUDO and "busca" in cena_da_frase.NOMES and "busca" in cena_da_frase.SONS


def test_a_conversa_so_vai_na_frase_em_duas_falas_e_entra_na_vez_dela(banco):
    """Os balões (28/12/2026): só na frase que já é uma conversa, em qualquer produto, e na vez dela, como a busca."""
    assert cena_da_frase.PELA_FRASE == ("busca", "conversa") and "conversa" in cena_da_frase.TAPAM_TUDO
    for frase, eh in ((DUAS_FALAS, True), ("eu:queria uma cadeira boa", True), ("Eu não sabia que existia", False), (FRASE, False),
                      (None, False)):
        assert cena_da_frase.de_conversa("Tênis", frase) is eh, frase
    textos = {"gancho": DUAS_FALAS, "cenas": ["luz", "corte"]}
    assert [cena_da_frase.escolher(textos, "Chaveiro") for _ in range(6)] == ["luz", "corte", "conversa"] * 2
    assert cena_da_frase.escolher({"gancho": DUAS_FALAS, "cenas": ["ziper"]}, "Mochila Escolar") == "ziper"
    assert [cena_da_frase.escolher({"gancho": DUAS_FALAS}, "Calça legging") for _ in range(4)] == ["cortina", "conversa"] * 2
    assert "conversa" not in [cena_da_frase.escolher({"gancho": SEM_BUSCA}, "Chaveiro") for _ in range(30)]
    # A cena guardada no rascunho só fica se a frase trocada no Editar ainda for dela; as outras servem em qualquer frase.
    assert cena_da_frase.serve_na_frase("conversa", DUAS_FALAS) and not cena_da_frase.serve_na_frase("conversa", FRASE)
    assert cena_da_frase.serve_na_frase("busca", FRASE) and not cena_da_frase.serve_na_frase("busca", DUAS_FALAS)
    assert cena_da_frase.serve_na_frase("luz", FRASE) and not cena_da_frase.serve_na_frase("", FRASE)


def test_no_balao_a_frase_vai_sem_o_nome_de_quem_fala_e_em_linhas_dele():
    no_balao = lambda frase: cena_da_frase.no_balao(cena_da_frase.partes_da_frase(frase))
    assert no_balao(DUAS_FALAS) == {"cima": "", "linhas": ["não tenho", "um tênis que"], "forte": "combina com tudo"}
    assert no_balao("Eu: cansada de escorregar no banheiro molhado")["linhas"] == ["cansada de escorregar", "no banheiro"]
    assert no_balao("Eu: cansada") == {"cima": "", "linhas": [], "forte": "cansada"}


def test_a_resposta_da_ia_so_deixa_as_cenas_que_existem():
    assert cena_da_frase.da_resposta({"cenas": ["luz", "inventada", "luz", 3, "caixa", "corte", "cortina"]}) == ["luz", "caixa", "corte"]
    assert cena_da_frase.da_resposta({"cenas": "holofote"}) == ["holofote"]
    assert cena_da_frase.da_resposta({"cenas": None}) == cena_da_frase.da_resposta({}) == cena_da_frase.da_resposta(None) == []


DUAS_FALAS = "Eu: não tenho um tênis que combina com tudo"


def test_a_frase_em_duas_falas_leva_a_resposta_da_shopee():
    # Aula 78 do curso 26 (26/12/2026): a queixa de quem ainda não tem o produto, e ele aparecendo como a resposta da Shopee.
    partes = cena_da_frase.partes_da_frase
    assert partes(DUAS_FALAS) == {"cima": "", "linhas": ["Eu: não tenho", "um tênis que"], "forte": "combina com tudo",
                                  "resposta": "A Shopee:"}
    # Quem fala nunca vai na parte dourada, nem na frase curta, que iria inteira nela.
    assert partes("eu : perdi tudo") == {"cima": "", "linhas": ["Eu: perdi"], "forte": "tudo", "resposta": "A Shopee:"}
    assert partes("Eu: cansei")["linhas"] == ["Eu:"]
    assert cena_da_frase.com_a_resposta(DUAS_FALAS) == DUAS_FALAS + "\nA Shopee:"
    # Sem os dois pontos, é uma frase como as outras.
    for frase in (FRASE, "Eu não sabia que precisava disso", "Meu eu: uma história", "Eu:", "", None):
        assert not cena_da_frase.em_duas_falas(frase) and cena_da_frase.com_a_resposta(frase) == frase
        assert "resposta" not in (partes(frase) or {})
    # Ela fica mais tempo, para a resposta ser lida antes de o produto aparecer.
    sem = "E u não tenho um tênis que combina com tudo"
    assert cena_da_frase.tempos(DUAS_FALAS, "luz")[0] == pytest.approx(
        cena_da_frase.tempos(sem, "luz")[0] + cena_da_frase.A_RESPOSTA_FICA, abs=0.001)


def test_a_resposta_entra_embaixo_da_frase_pouco_antes_de_o_produto_aparecer():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_cena as desenho
    revela, _duracao = cena_da_frase.tempos(DUAS_FALAS, "luz")
    frase = desenho.Frase(cena_da_frase.partes_da_frase(DUAS_FALAS), revela)
    sozinha = desenho.Frase({**cena_da_frase.partes_da_frase(DUAS_FALAS), "resposta": ""}, revela)
    assert frase.ate - frase.de > sozinha.ate - sozinha.de + desenho.LETRA_DA_RESPOSTA

    def claros(t, **como):
        """Quanto há de letra branca na faixa da resposta."""
        quadro = numpy.zeros((desenho.ALTURA, desenho.LARGURA, 3), numpy.uint8)
        frase.no_quadro(quadro, t, **como)
        faixa = quadro[round(desenho.E * (frase.ate - desenho.LETRA_DA_RESPOSTA)):round(desenho.E * frase.ate)]
        return int((faixa.min(2) > 200).sum())
    entra = revela - desenho.A_RESPOSTA_ENTRA[0]
    assert claros(entra - 0.05) == 0 and claros(revela - 0.05) > 1500
    # O giz escreve a frase inteira, com a resposta, antes da hora dela.
    assert claros(entra - 0.3, inteira=True) > 1500


@pytest.mark.parametrize("cena", cena_da_frase.CENAS)
def test_a_frase_mais_comprida_em_duas_falas_cabe_em_cada_cena(cena, tmp_path):
    comprida = "Eu: nunca acho nada nesta gaveta tão bagunçada"
    assert len(comprida) == edicao_video.MAXIMO_DO_GANCHO
    feita, _revela = _desenho(tmp_path, cena, frase=cena_da_frase.partes_da_frase(comprida))
    # Embaixo da busca do app (y 210 de 1920) e em cima do lacre, do selo, do zíper e da seta.
    embaixo = {"caixa": 636, "livro": 720, "ziper": 560}.get(cena, 760)
    assert feita.frase.de >= 140 and feita.frase.ate <= embaixo, (cena, feita.frase.de, feita.frase.ate)


@pytest.mark.parametrize("cena", cena_da_frase.CENAS)
def test_a_frase_nunca_encosta_na_seta_do_app(cena, tmp_path):
    """
    A seta entra aos 2,5 s, com a frase ainda na tela, e sobe 40 px com o Rótulo de IA: na geladeira, no climatizador e na tábua, a perna do
    "g" de "organizado" ficava em cima dela (medido em 01/01/2027).
    """
    numpy = pytest.importorskip("numpy")
    x1, y1, x2, y2 = seta = edicao_video.caixa_das_setinhas(edicao_video.SUBIDA_COM_O_ROTULO_DE_IA)
    frase = cena_da_frase.partes_da_frase("POV: você tem o quarto de criança organizado")
    feita, _revela = _desenho(tmp_path, cena, frase=frase, seta=list(seta))
    letras = numpy.asarray(feita.frase.mascara_forte) > 90
    linhas, colunas = numpy.nonzero(letras)
    y, x = (linhas + feita.frase.y_da_forte) / videos.ESCALA, (colunas + feita.frase._x_de(letras.shape[1])) / videos.ESCALA
    assert not ((x > x1) & (x < x2) & (y > y1) & (y < y2)).any() and feita.frase.de >= 140


def test_a_frase_so_sobe_quando_encostaria_na_seta(tmp_path):
    frase = cena_da_frase.partes_da_frase("POV: você tem o quarto de criança organizado")
    alta = edicao_video.caixa_das_setinhas(edicao_video.SUBIDA_COM_O_ROTULO_DE_IA)
    no_lugar = _desenho(tmp_path, "geladeira", frase=frase)[0].frase.de
    assert no_lugar - 60 < _desenho(tmp_path, "geladeira", frase=frase, seta=list(alta))[0].frase.de < no_lugar - 20
    # A que não chega nela, e a seta toda acima da frase, não mudam nada.
    curta = {seta: _desenho(tmp_path, "geladeira", seta=seta)[0].frase.de for seta in (None, tuple(alta), (69, 100, 234, 200))}
    assert len(set(curta.values())) == 1


def test_por_que_o_video_vai_sem_a_cena():
    porque = cena_da_frase.por_que_nao
    textos = {"gancho": FRASE, "lugar": "alto"}
    assert porque(textos, 20.0, 1.5) == ""
    assert porque(dict(textos, gancho=""), 20.0, 1.5) == cena_da_frase.SEM_FRASE
    assert porque(dict(textos, texto_no_video=True), 20.0, 1.5) == cena_da_frase.TEXTO_DO_CRIADOR
    # A Shopee Vídeo aceita até 1 minuto, com a capa e a cena.
    assert porque(textos, 58.0, 1.5) == cena_da_frase.LONGO_DEMAIS
    # O vídeo que abre num fade ou numa cor só não tem o que revelar.
    from PIL import Image
    preto = io.BytesIO()
    Image.new("RGB", (720, 1280), (4, 4, 4)).save(preto, "PNG")
    assert not cena_da_frase.quadro_serve(preto.getvalue()) and not cena_da_frase.quadro_serve(b"nada")
    assert cena_da_frase.quadro_serve(_quadro())


def test_a_frase_comprida_fica_mais_tempo_e_a_cena_acaba_num_quadro_inteiro():
    curta, longa = cena_da_frase.tempos(FRASE, "luz"), cena_da_frase.tempos("Achei na Shopee o cortador de filme que não embola", "luz")
    assert curta[0] == pytest.approx(1.5, abs=0.06) and longa[0] > curta[0] and longa[0] <= cena_da_frase.FICA_NO_MAXIMO
    for cena in cena_da_frase.CENAS:
        revela, duracao = cena_da_frase.tempos(FRASE, cena)
        assert abs(duracao * videos.QUADROS_POR_SEGUNDO - round(duracao * videos.QUADROS_POR_SEGUNDO)) < 0.05
        assert duracao >= revela + cena_da_frase.REVELACAO[cena]


def test_cada_cena_esconde_a_imagem_mostra_a_frase_e_acaba_no_1o_quadro_do_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from PIL import Image

    import desenho_da_cena
    assert desenho_da_cena.CENAS == cena_da_frase.CENAS and desenho_da_cena.REVELACAO == cena_da_frase.REVELACAO
    # Toda abertura tem o nome, o som e o assunto dela (o produto, o lugar, a frase ou qualquer um), para a comparação das visualizações.
    assert set(cena_da_frase.CENAS) == set(cena_da_frase.NOMES) == set(cena_da_frase.SONS) == set(cena_da_frase.DE_QUE_FALA)
    caminho = tmp_path / "quadro.png"
    caminho.write_bytes(_quadro())
    inteiro = numpy.asarray(Image.open(caminho).convert("RGB")).astype(int)
    for nome in cena_da_frase.CENAS:
        revela, duracao = cena_da_frase.tempos(FRASE, nome)
        cena = desenho_da_cena.Cena({"quadro": str(caminho), "cena": nome, "cor": [120, 24, 48], "centro": None,
                                     "frase": cena_da_frase.partes_da_frase(FRASE), "revela": revela, "duracao": duracao})
        com_a_frase = _no_tempo(cena, revela - 0.05)
        # A imagem fica escondida, no escuro ou, nas nuvens, no vidro embaçado, no lençol, na água e no tanque do climatizador, que são
        # claros, sem nada das listras dela à vista; e a parte forte da frase, dourada, no meio da tela.
        (dela, do_video) = (quadro[1100:1240, 40:680].mean((1, 2)) for quadro in (com_a_frase, inteiro))
        claras = nome in ("nuvens", "vapor", "lencol", "agua", "climatizador")
        assert numpy.polyfit(do_video, dela, 1)[0] < 0.1 if claras else dela.mean() < 0.62 * do_video.mean(), nome
        # No holofote, a frase sobe, e o meio da tela fica com o produto, que a luz achou; na caixa e no livro, com o selo; no
        # tecido, com o zíper; na folhinha, com o calendário; no cadarço, com o laço; no paletó, com o botão; nos faróis, com a moto; e, no
        # teclado, com ele. A barra da busca fica um pouco acima do meio, e o balão da conversa, mais, com o da resposta embaixo. Na
        # geladeira, a frase desce, embaixo do desenho da criança.
        alto = {"holofote": slice(190, 430), "caixa": slice(190, 430), "seda": slice(190, 430), "livro": slice(380, 600),
                "ziper": slice(230, 470), "folhinha": slice(190, 440), "cadarco": slice(190, 430), "paleto": slice(190, 430),
                "farois": slice(190, 430), "teclado": slice(190, 430), "busca": slice(400, 610),
                "conversa": slice(300, 500), "geladeira": slice(540, 720)}.get(nome, slice(430, 640))
        r, g, b = (com_a_frase[alto, 60:660, k] for k in range(3))
        dourado = (r > 215) & (g > 180) & (r - b > 45)
        assert dourado.mean() > 0.02, nome
        # No último quadro, a frase já saiu, e ele é o 1º quadro do vídeo: um emenda no outro.
        ultimo = _no_tempo(cena, duracao - 1 / videos.QUADROS_POR_SEGUNDO)
        assert numpy.abs(ultimo - inteiro).mean() < 6, (nome, numpy.abs(ultimo - inteiro).mean())


@pytest.mark.parametrize("frase", ["Achei na Shopee o chinelo que me espera na porta do box", "POV: você e o bebê dormiram à noite toda",
                                   "Achei na Shopee o organizador que arruma a gaveta"])
def test_a_frase_fica_longe_das_beiras_que_o_app_corta(frase):
    # 25/12: a parte dourada ia quase até a beira do que o app mostra (edicao_video.VISIVEL_NO_APP).
    pytest.importorskip("cv2")
    import desenho_da_cena
    escrita = desenho_da_cena.Frase(cena_da_frase.partes_da_frase(frase), revela=2.0)
    esquerda, _alto, direita, _pe = escrita.mascara_forte.getbbox()
    sobra = (desenho_da_cena.LARGURA - escrita.mascara_forte.size[0]) / 2
    visivel = [videos.px(x) for x in edicao_video.VISIVEL_NO_APP]
    assert esquerda + sobra >= visivel[0] + 25 and direita + sobra <= visivel[1] - 25


def _desenho(tmp_path, nome, **mais):
    pytest.importorskip("cv2")
    import desenho_da_cena
    caminho = tmp_path / "quadro.png"
    caminho.write_bytes(_quadro())
    revela, duracao = cena_da_frase.tempos(FRASE, nome)
    plano = {"quadro": str(caminho), "cena": nome, "cor": None, "centro": None, "frase": cena_da_frase.partes_da_frase(FRASE),
             "revela": revela, "duracao": duracao}
    return desenho_da_cena.Cena(dict(plano, **mais)), revela


def test_o_holofote_so_vai_com_o_produto_num_lugar_que_a_luz_alcanca(banco, tmp_path):
    # Na amostra de 24/12/2026, sem saber onde o produto estava, a luz achou a mão da pessoa.
    assert cena_da_frase.a_luz_alcanca([367, 614])
    assert not any(cena_da_frase.a_luz_alcanca(onde) for onde in (None, [367, 420], [367, 1000], [20, 700]))
    for _ in range(12):
        assert cena_da_frase.escolher({"cenas": ["holofote"], "gancho": FRASE}, "Chaveiro") != "holofote"
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert cena_da_frase.escolher({"cenas": ["holofote"], "gancho": FRASE}, "Chaveiro", onde=[367, 614]) == "holofote"
    # O que a IA diz do lugar dele, e a resposta torta, que não vale.
    assert cena_da_frase.produto_no_comeco({"x": 51, "y": "48"}) == [51.0, 48.0]
    for bruto in (None, [51, 48], {"x": 51}, {"x": 510, "y": 480}, {"x": "meio", "y": 3}):
        assert cena_da_frase.produto_no_comeco(bruto) is None
    assert '"produto_em"' in edicao_video.prompt_dos_textos("Chaveiro")
    # A luz fica no produto, e o resto do quadro, no escuro.
    cena, revela = _desenho(tmp_path, "holofote", centro=[360, 700])
    quadro = _no_tempo(cena, revela - 0.05)
    assert quadro[660:740, 320:400, 0].mean() > 90 and quadro[1100:1200, 560:700].mean() < 45


def test_a_caixa_tem_a_frase_na_aba_de_cima_e_o_lacre_na_juncao(tmp_path):
    import desenho_da_cena as desenho
    comprida = "Achei na Shopee o cortador de filme que não embola nunca"
    cena, revela = _desenho(tmp_path, "caixa", cor=[30, 60, 200], frase=cena_da_frase.partes_da_frase(comprida))
    # A frase mais comprida cabe inteira na aba de cima, longe do lacre e do fio do alto.
    assert 60 < cena.frase.de < cena.frase.ate < desenho.JUNCAO - desenho.RAIO_DO_LACRE - 20
    fechada = _no_tempo(cena, 0.9 * revela)
    lacre = fechada[desenho.JUNCAO - 40:desenho.JUNCAO + 40, 320:400]
    assert lacre[..., 0].mean() > 150 and (lacre[..., 0] - lacre[..., 2]).mean() > 60
    # O papelão escuro puxa para a cor do produto, e a imagem não aparece antes da hora.
    papelao = fechada[1000:1200, 100:620].reshape(-1, 3).mean(axis=0)
    assert papelao[2] > papelao[0] + 10 and papelao.max() < 70
    # No meio da abertura, o vídeo aparece na fresta, entre as abas que ainda tapam o alto e o pé da tela.
    abrindo = _no_tempo(cena, revela + 0.5 * cena_da_frase.REVELACAO["caixa"])
    assert abrindo[desenho.JUNCAO - 60:desenho.JUNCAO + 60, 60:200].mean() > 60 and abrindo[1200:1270, 60:660].mean() < 60


def test_a_capa_do_livro_so_vira_no_que_tem_folhas(banco):
    for nome in ("Livro de Receitas", "Agenda 2027", "Kit 2 Cadernos", "Bíblia Sagrada", "Álbum de Figurinhas", "Planner Semanal"):
        assert cena_da_frase.de_folhear(nome, "Olha isso"), nome
    for nome in ("Protetor Solar de Uso Diário", "Camisa Manga Longa", "Mochila", "Suporte de Celular"):
        assert not cena_da_frase.de_folhear(nome, "Olha isso"), nome
    # Nem a escolha da IA nem o sorteio põem a capa num produto sem folhas.
    assert "livro" not in {cena_da_frase.escolher({"cenas": ["livro"], "gancho": FRASE}, "Chaveiro") for _ in range(20)}
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert cena_da_frase.escolher({"gancho": FRASE}, "Agenda 2027") == "livro"
    assert cena_da_frase.escolher({"cenas": ["livro"], "gancho": FRASE}, "Agenda 2027") != "livro"      # nunca a do vídeo anterior
    # Com o texto de quem gravou atrás da frase, ela também tapa o quadro inteiro.
    textos = {"gancho": FRASE, "cenas": ["livro"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert cena_da_frase.escolher(textos, "Livro de Receitas") == "livro"


def test_a_capa_do_livro_vira_com_as_folhas_atras_dela(tmp_path):
    import desenho_da_cena as desenho
    comprida = "Achei na Shopee o livro que mudou como eu penso sobre dinheiro"
    cena, revela = _desenho(tmp_path, "livro", cor=[30, 60, 200], frase=cena_da_frase.partes_da_frase(comprida))
    # A frase mais comprida fica dentro da moldura e em cima do selo.
    assert 60 < cena.frase.de < cena.frase.ate < desenho.SELO_DO_LIVRO - desenho.RAIO_DO_LACRE - 20
    assert cena.frase.mascara_forte.size[0] - 2 * videos.px(40) <= desenho.E * desenho.LARGURA_NO_LIVRO + 1
    fechada = _no_tempo(cena, 0.9 * revela)
    couro = fechada[960:1160, 120:620].reshape(-1, 3).mean(axis=0)
    assert couro[2] > couro[0] + 30
    selo = fechada[desenho.SELO_DO_LIVRO - 40:desenho.SELO_DO_LIVRO + 40, 345:425]
    assert selo[..., 0].mean() > 150 and (selo[..., 0] - selo[..., 2]).mean() > 60
    # No meio, a capa já virou, e o papel claro das folhas tapa a tela; o vídeo aparece por último.
    folhas = _no_tempo(cena, revela + 0.55 * cena_da_frase.REVELACAO["livro"])[300:1000, 60:360].reshape(-1, 3).mean(axis=0)
    assert folhas.min() > 95 and folhas[0] > folhas[2]


def test_o_ziper_so_corre_no_que_fecha_com_ziper(banco):
    # A abertura do vídeo da mochila que o Rafael preferiu (25/12/2026), nos produtos em que ela faz sentido.
    for nome in ("Mochila Escolar com Estojo", "Bolsa Transversal", "Estojo 3 Andares", "Mala de Bordo", "Jaqueta Corta Vento",
                 "Necessaire de Viagem", "Lancheira Térmica", "Capa de Notebook com Zíper"):
        assert cena_da_frase.de_ziper(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "ziper", nome
    for nome in ("Vestido Longo", "Bolsa de Água Quente", "Organizador de Porta-Malas", "Chaveiro"):
        assert not cena_da_frase.de_ziper(nome, "Olha isso"), nome
    # A frase que fala da bolsa de quem usa não faz do batom um produto com zíper: ele continua com o espelho de camarim.
    assert cena_da_frase.pelas_palavras("Batom Matte", "Achei na Shopee o batom que cabe na bolsa") == "camarim"
    # Nem a escolha da IA nem o sorteio põem o zíper num produto sem ele.
    assert "ziper" not in {cena_da_frase.escolher({"cenas": ["ziper"], "gancho": FRASE}, "Chaveiro") for _ in range(20)}
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert cena_da_frase.escolher({"gancho": FRASE}, "Mochila Escolar") == "ziper"
    assert cena_da_frase.escolher({"cenas": ["ziper"], "gancho": FRASE}, "Mochila Escolar") != "ziper"     # nunca a do vídeo anterior
    # Com o texto de quem gravou atrás da frase, ele também tapa o quadro inteiro.
    textos = {"gancho": FRASE, "cenas": ["ziper"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert cena_da_frase.escolher(textos, "Mochila Escolar") == "ziper"
    assert '\"ziper\"' in edicao_video.prompt_dos_textos("Mochila")


def test_a_cortina_abre_com_a_propria_cortina_e_a_persiana_com_a_persiana(banco):
    # 26/12/2026: um vídeo de cortina abriu com a persiana subindo, que é outro produto.
    for nome in ("Cortina de Trilho Blackout com Linho", "Cortinas para Sala e Quarto", "Cortina Box Banheiro Antimofo",
                 "Suporte para Cortina"):
        assert cena_da_frase.a_do_produto(nome, "Olha isso") == cena_da_frase.pelas_palavras(nome, "Olha isso") == "cortina", nome
    for nome in ("Persiana Horizontal de Alumínio", "Cortina Rolô Blackout", "Cortina Romana Translúcida"):
        assert cena_da_frase.a_do_produto(nome, "Olha isso") == cena_da_frase.pelas_palavras(nome, "Olha isso") == "persiana", nome
    for nome in ("Biquíni Cortininha com Bojo", "Biquíni Cortina", "Cortina de LED 3 metros", "Pisca Cortina de Natal", "Tapete para Sala"):
        assert cena_da_frase.a_do_produto(nome, "Olha isso") == "", nome
    assert cena_da_frase.pelas_palavras("Cortina de LED 3 metros", "") == "luz"
    assert cena_da_frase.pelas_palavras("Tapete Felpudo", "") == "persiana"
    assert cena_da_frase.pelas_palavras("Biquíni Cortininha com Bojo", "") == "onda"         # a da praia, e não a lâmina do corte
    # A frase que fala da cortina não faz do varal uma cortina.
    assert cena_da_frase.a_do_produto("Varal de Chão", "Minha cortina secou rápido") == ""
    # Ela vem antes das que a IA escolheu, e nunca em dois vídeos seguidos.
    textos = {"gancho": FRASE, "cenas": ["persiana", "luz"]}
    assert [cena_da_frase.escolher(textos, "Cortina Blackout") for _ in range(3)] == ["cortina", "persiana", "cortina"]


def test_o_tecido_so_voa_na_roupa_leve(banco):
    """A abertura do vestido que o Rafael aprovou (26/12/2026): serve ao que é de pano leve, e não ao que só tem a palavra parecida."""
    for nome in ("Vestido Longo Soltinho", "Saia midi plissada", "Kit 3 Blusinhas Femininas", "Camisa de linho", "Kimono de praia",
                 "Pijama infantil", "Lenço de seda", "Saída de praia tricô"):
        assert cena_da_frase.de_tecido_leve(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "tecido", nome
    for nome in ("Lenço umedecido", "Lenços de papel", "Calça jeans", "Casaco de inverno", "Tênis", "Luminária", "Mochila"):
        assert not cena_da_frase.de_tecido_leve(nome, "Olha isso"), nome
    # No lençol, ele voa quando a IA o escolhe; pelas palavras, é ele que é puxado da cama.
    assert cena_da_frase.de_tecido_leve("Jogo de Lençol Casal", "") and cena_da_frase.pelas_palavras("Jogo de Lençol Casal", "") == "lencol"
    # A frase não põe pano no que não é roupa, e a escolha da IA também não.
    assert not cena_da_frase.de_tecido_leve("Ferro de passar", "Meu vestido ficou novo")
    assert "tecido" not in {cena_da_frase.escolher({"cenas": ["tecido"], "gancho": SEM_BUSCA}, "Panela") for _ in range(20)}
    # No vestido, ela passa na frente das outras que a IA deu, e nunca em dois vídeos seguidos.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["cortina", "tecido"]}
    assert [cena_da_frase.escolher(textos, "Vestido Longo") for _ in range(4)] == ["tecido", "cortina", "tecido", "cortina"]
    assert '\"tecido\"' in edicao_video.prompt_dos_textos("Vestido")


def test_o_tecido_claro_leva_a_frase_no_ouro_fundo_e_voa_com_ela(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_tecido
    assert desenho_do_tecido.e_clara((245, 245, 245)) and desenho_do_tecido.e_clara([244, 167, 198])
    assert not any(desenho_do_tecido.e_clara(cor) for cor in (None, [45, 45, 45], [230, 90, 150], [180, 184, 190]))
    cena, revela = _desenho(tmp_path, "tecido", cor=[245, 245, 245])
    lida = _no_tempo(cena, revela - 0.05)
    faixa = lida[430:640, 60:660].astype(int)
    letra = (faixa[..., 0] < 190) & (faixa[..., 0] - faixa[..., 2] > 60)
    assert lida[700:1200].mean() > 190 and 0.02 < letra.mean() < 0.30
    # Na roupa de cor, o pano é da cor dela, e a frase, a dourada de sempre.
    de_cor = _no_tempo(_desenho(tmp_path, "tecido", cor=[30, 90, 210])[0], revela - 0.05)[700:1200].reshape(-1, 3).mean(0)
    assert de_cor[2] > 1.8 * de_cor[0]
    # O pano solta sem pulo, leva a frase e sai inteiro da tela.
    antes, solto = _no_tempo(cena, revela - 0.02).astype(int), _no_tempo(cena, revela + 0.02).astype(int)
    assert numpy.abs(solto - antes).mean() < 6
    voo = cena_da_frase.REVELACAO["tecido"]
    tapado = [numpy.abs(_no_tempo(cena, revela + parte * voo).astype(int) - _no_tempo(cena, revela + voo).astype(int)).mean()
              for parte in (0.2, 0.55, 0.8, 0.98)]
    assert tapado == sorted(tapado, reverse=True) and tapado[-1] < 2 < tapado[1]


def test_os_fogos_so_abrem_no_que_e_de_festa(banco, monkeypatch):
    """A abertura do Ano Novo (26/12/2026): só onde ela faz sentido, e o que vai à mesa da virada, só perto dela."""
    dia = lambda mes, qual: datetime(2026, mes, qual, 15, tzinfo=fuso_horario)
    for nome in ("Balão Metalizado 2027", "Kit 100 Bexigas", "Kit Decoração de Festa", "Vela de Aniversário", "Vestido Branco Réveillon"):
        assert cena_da_frase.de_festa(nome, "Olha isso", dia(7, 3)), nome
    for nome in ("Blusa Manga Balão", "Saia Balão", "Caneca Presente de Aniversário", "Vestido de Festa Longo", "Chaveiro"):
        assert not cena_da_frase.de_festa(nome, "Olha isso", dia(12, 26)), nome
    # A taça é do brinde só de 10 de dezembro até o Ano Novo; no resto do ano, ela é da cozinha.
    assert [cena_da_frase.de_festa("Kit 6 Taças", "", dia(*quando)) for quando in ((12, 9), (12, 10), (12, 31), (1, 2), (6, 20))] == \
        [False, True, True, False, False]
    # Nem a escolha da IA nem o sorteio põem os fogos num sapato; no balão, eles passam na frente e nunca vão em dois vídeos seguidos.
    assert "fogos" not in {cena_da_frase.escolher({"cenas": ["fogos"], "gancho": SEM_BUSCA}, "Sapato") for _ in range(20)}
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["luz", "fogos"], "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Balão de Festa") for _ in range(4)] == ["fogos", "luz", "fogos", "luz"]
    # O céu tapa a tela: ele também serve com o texto de quem gravou atrás da frase.
    db.salvar_config(cena_da_frase.CHAVE, {})
    do_criador = {"gancho": SEM_BUSCA, "cenas": ["fogos"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert cena_da_frase.escolher(do_criador, "Kit 100 Bexigas") == "fogos"
    assert '\"fogos\"' in edicao_video.prompt_dos_textos("Balão")


def test_os_fogos_abrem_em_volta_da_frase_e_o_ultimo_mostra_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_dos_fogos
    cena, revela = _desenho(tmp_path, "fogos", frase=cena_da_frase.partes_da_frase("Achei na Shopee o balão que enche a festa de cor"))
    # Cada fogo do céu tem a hora dele, longe das letras, e o primeiro cabe na frase mais curta.
    antes, onde = [fogo[0] for fogo in desenho_dos_fogos.FOGOS], [fogo[2] for fogo in desenho_dos_fogos.FOGOS[:-1]]
    assert antes == sorted(antes, reverse=True) and antes[-1] == 0 and antes[0] < cena_da_frase.FICA
    assert all(not cena.frase.de - 60 < y < cena.frase.ate + 60 for y in onde)
    escuro = _no_tempo(cena, 0.0)
    for quanto, x, y, raio, _cor in desenho_dos_fogos.FOGOS[:-1]:
        aberto = _no_tempo(cena, revela - quanto + 0.12)
        em_volta = (slice(max(0, y - 90), y + 90), slice(max(0, x - 90), min(720, x + 90)))
        assert aberto[em_volta].mean() > escuro[em_volta].mean() + 12, (quanto, aberto[em_volta].mean(), escuro[em_volta].mean())
    # O último abre o vídeo do meio para fora: no começo dele, o meio já é o vídeo, e o canto de baixo ainda é a noite.
    dura = cena_da_frase.REVELACAO["fogos"]
    no_fim, abrindo = _no_tempo(cena, revela + dura), _no_tempo(cena, revela + 0.14 * dura)
    assert numpy.abs(abrindo[1150:1270, 20:160] - no_fim[1150:1270, 20:160]).mean() > 60
    # Na metade da cena, o clarão já passou: o vídeo está inteiro na tela, e a câmera acaba de voltar ao lugar.
    aberto, quase = (numpy.abs(_no_tempo(cena, revela + parte * dura) - no_fim).mean() for parte in (0.70, 0.97))
    assert aberto < 12 and quase < 3


@SEM_FFMPEG
def test_o_som_dos_fogos_estoura_na_hora_de_cada_um():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_dos_fogos
    nome, comeca, _volume = cena_da_frase.SONS["fogos"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, ate: float(numpy.sqrt((som[int(max(0, de) * taxa):int(ate * taxa)] ** 2).mean()))
    for antes, *_resto in desenho_dos_fogos.FOGOS:
        hora = comeca - antes
        assert forca(hora, hora + 0.10) > 1.4 * forca(hora - 0.08, hora - 0.01), antes
    # O último, o que mostra o vídeo, é o mais forte, e o som inteiro cabe na frase mais curta.
    assert forca(comeca, comeca + 0.25) > max(forca(comeca - antes, comeca - antes + 0.25) for antes, *_resto in desenho_dos_fogos.FOGOS[:-1])
    assert comeca < cena_da_frase.FICA


def test_a_onda_so_passa_no_que_vai_a_praia(banco):
    """A abertura do verão (26/12/2026): só onde ela faz sentido."""
    for nome in ("Biquíni Cortininha", "Maiô Feminino", "Toalha de Praia", "Óculos de Sol Polarizado", "Guarda-Sol Articulado",
                 "Caixa Térmica 32L", "Protetor Solar", "Kit 2 Cadeira de Praia Alumínio Varanda Piscina"):
        assert cena_da_frase.de_praia(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "onda", nome
    # No chinelo e na piscina, ela se reveza com a que é deles (01/01/2027).
    for nome, dele in (("Chinelo Masculino Slide", "palmilha"), ("Bóia Inflável", "agua")):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert cena_da_frase.de_praia(nome, "Olha isso")
        assert [cena_da_frase.escolher({"gancho": SEM_BUSCA}, nome) for _ in range(4)] == [dele, "onda"] * 2, nome
    # Na saída de praia, na canga e na bolsa, ela vai quando a IA a escolhe; pelas palavras, vão o pano ao vento e o zíper.
    assert [cena_da_frase.pelas_palavras(nome, "") for nome in ("Saída de Praia", "Canga de Praia", "Bolsa de Praia")] == \
        ["tecido", "tecido", "ziper"] and all(map(lambda nome: cena_da_frase.de_praia(nome, ""), ("Canga", "Bolsa de Praia")))
    for nome in ("Pantufa Chinelo de Pelúcia", "Chinelo de Quarto", "Cooler PC RGB", "Torneira Boia", "Boia para Caixa d'Água",
                 "Piscina de Bolinhas", "Aspirador de Piscina", "Bomba de Piscina", "Prancha de Cabelo", "Vestido Verão", "Luz Solar"):
        assert not cena_da_frase.de_praia(nome, "Olha isso"), nome
    # A frase não leva à praia o que não é de lá, e a escolha da IA também não.
    assert not cena_da_frase.de_praia("Luminária", "A luz que imita a praia")
    assert "onda" not in {cena_da_frase.escolher({"cenas": ["onda"], "gancho": SEM_BUSCA}, "Panela") for _ in range(20)}
    # No chinelo, ela passa na frente das outras que a IA deu, e nunca em dois vídeos seguidos.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["cortina", "onda"], "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Chinelo Slide") for _ in range(4)] == ["onda", "cortina", "onda", "cortina"]
    # A areia tapa a tela: ela também serve com o texto de quem gravou atrás da frase.
    db.salvar_config(cena_da_frase.CHAVE, {})
    do_criador = {"gancho": SEM_BUSCA, "cenas": ["onda"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert cena_da_frase.escolher(do_criador, "Biquíni") == "onda"
    assert '\"onda\"' in edicao_video.prompt_dos_textos("Chinelo")


def test_a_onda_leva_a_frase_da_areia_e_ao_recuar_mostra_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_onda
    comprida = "Achei na Shopee o chinelo que aguenta o verão inteiro na areia"
    cena, revela = _desenho(tmp_path, "onda", frase=cena_da_frase.partes_da_frase(comprida))
    dura, onda = cena_da_frase.REVELACAO["onda"], cena.onda
    # A 1ª onda chega perto e volta sem molhar a frase, nem na frase mais comprida.
    mais_alta = min(onda.frente(k / 60) for k in range(int(revela * 60))) + float(onda.beirada.min())
    assert cena.frase.ate + 20 < mais_alta < 1000
    # A frase se lê na areia: o tom é o dela, com o dourado em cima.
    lida = _no_tempo(cena, revela - 0.05)
    areia, faixa = lida[150:300].reshape(-1, 3).mean(0), lida[int(cena.frase.de):int(cena.frase.ate), 60:660].astype(int)
    assert areia[0] > areia[1] > areia[2] + 15 and 0.02 < (faixa.sum(2) > 560).mean() < 0.35
    # A 2ª cobre a tela inteira de água e espuma, com a frase embaixo dela.
    coberta = _no_tempo(cena, revela + dura * (desenho_da_onda.COBRE + desenho_da_onda.FERVE) / 2).astype(int)
    assert (coberta[..., 2] > coberta[..., 0] - 12).mean() > 0.97
    # Ao recuar, ela mostra o vídeo do alto para baixo, e no fim só ele fica.
    no_fim = _no_tempo(cena, revela + dura).astype(int)
    falta = [numpy.abs(_no_tempo(cena, revela + parte * dura).astype(int) - no_fim).mean() for parte in (0.60, 0.80, 0.90, 0.99)]
    assert falta == sorted(falta, reverse=True) and falta[-1] < 3 < falta[1]
    no_meio = numpy.abs(_no_tempo(cena, revela + 0.75 * dura).astype(int) - no_fim)
    assert no_meio[:120].mean() < 0.4 * no_meio[1000:].mean()


@SEM_FFMPEG
def test_o_som_da_onda_e_mais_forte_quando_ela_cobre_a_tela():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_onda
    nome, comeca, _volume = cena_da_frase.SONS["onda"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de: float(numpy.sqrt((som[int(de * taxa):int((de + 0.2) * taxa)] ** 2).mean()))
    volumes = [forca(k / 10) for k in range(int(10 * len(som) / taxa) - 2)]
    cobre = comeca + desenho_da_onda.COBRE * cena_da_frase.REVELACAO["onda"]
    assert abs(volumes.index(max(volumes)) / 10 + 0.1 - cobre) < 0.25
    # Ela chega baixinho e vai embora aos poucos, sem corte.
    assert volumes[0] < 0.15 * max(volumes) and volumes[-1] < 0.1 * max(volumes) and comeca < cena_da_frase.FICA


def test_a_viseira_so_sobe_no_que_e_de_moto(banco):
    """A abertura que nasceu no vídeo do capacete (26/12/2026): só onde ela faz sentido."""
    for nome in ("Capacete Fechado Preto Fosco", "Viseira Fumê", "Viseira para Capacete", "Luva para Moto", "Capa de Chuva Moto e Bagageiro",
                 "Suporte de Celular para Moto", "Intercomunicador Bluetooth", "Balaclava Motoqueiro", "Capacete Infantil"):
        assert cena_da_frase.de_moto(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "viseira", nome
    for nome in ("Capacete de Obra com Jugular", "Capacete Bike com Luz", "Capacete Capilar de LED", "Viseira Feminina de Praia",
                 "Capinha para Moto G54", "Celular Moto G 5G", "Película Moto Edge 40", "Motosserra a Bateria", "Moto Serra Elétrica",
                 "Moto de Brinquedo a Fricção", "Controle Remoto", "Tapete de Sala"):
        assert not cena_da_frase.de_moto(nome, "Olha isso"), nome
    assert "viseira" not in {cena_da_frase.escolher({"cenas": ["viseira"], "gancho": "Pra quem anda de moto"}, "Panela") for _ in range(20)}
    # No capacete, ela passa na frente das outras que a IA deu, e nunca em dois vídeos seguidos.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["luz", "viseira"], "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Capacete Fechado") for _ in range(4)] == ["viseira", "luz", "viseira", "luz"]
    # O vidro escuro tapa a tela: ela também serve com o texto de quem gravou atrás da frase.
    db.salvar_config(cena_da_frase.CHAVE, {})
    do_criador = {"gancho": SEM_BUSCA, "cenas": ["viseira"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert cena_da_frase.escolher(do_criador, "Capacete Fechado") == "viseira"
    assert '\"viseira\"' in edicao_video.prompt_dos_textos("Capacete")


def test_a_viseira_sobe_com_a_frase_e_mostra_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_viseira
    cena, revela = _desenho(tmp_path, "viseira")
    dura, viseira = cena_da_frase.REVELACAO["viseira"], cena.viseira
    # Fechada, a tela é o vidro escuro da noite, com a frase acesa nele e as luzes da estrada passando, sem encostar no que ela diz.
    fechada, antes = _no_tempo(cena, revela - 0.05).astype(int), _no_tempo(cena, revela - 0.25).astype(int)
    assert fechada[700:].mean() < 60 and 0.02 < (fechada[int(cena.frase.de):int(cena.frase.ate), 60:660].sum(2) > 560).mean() < 0.35
    assert cena.frase.ate < desenho_da_viseira.HORIZONTE[1] - 40 and numpy.abs(fechada - antes)[560:900].max() > 90
    # Ela só sobe: a beirada do meio vai na frente da dos lados, e a frase vai com ela, sem sumir no lugar.
    meio = [viseira.beirada(revela + parte * dura) for parte in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    assert [linha[540] for linha in meio] == sorted((linha[540] for linha in meio), reverse=True) and meio[0].min() > 1280 > meio[1][540]
    assert meio[3][540] < meio[3][10] - 60 and meio[-1].max() < 0
    subindo = _no_tempo(cena, revela + 0.07 * dura).astype(int)
    acesas = [numpy.flatnonzero((quadro[:640, 60:660].sum(2) > 640).sum(1) > 12) for quadro in (fechada, subindo)]
    assert len(acesas[1]) and acesas[1].max() < acesas[0].max() - 40
    # O vídeo aparece de baixo para cima, e no fim só ele fica.
    no_fim = _no_tempo(cena, revela + dura).astype(int)
    falta = [numpy.abs(_no_tempo(cena, revela + parte * dura).astype(int) - no_fim).mean() for parte in (0.1, 0.3, 0.5, 0.8, 1.0)]
    assert falta == sorted(falta, reverse=True) and falta[-1] == 0
    mudou = numpy.abs(_no_tempo(cena, revela + 0.2 * dura).astype(int) - fechada)
    assert mudou[1000:].mean() > 5 * mudou[:100].mean()


@SEM_FFMPEG
def test_a_moto_passa_antes_e_a_trava_estala_quando_a_viseira_sobe():
    numpy = pytest.importorskip("numpy")
    nome, comeca, _volume = cena_da_frase.SONS["viseira"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    # A moto cresce enquanto a frase está na tela e vai embora antes de a viseira subir.
    assert forca(0.0, 0.1) < 0.2 * forca(0.8, 0.2) and forca(comeca - 0.05, 0.05) < 0.6 * forca(0.8, 0.2)
    # A batida do fim é o mais forte, com ela já lá em cima; e o som começa com a frase, não antes da cena.
    pico = int(numpy.abs(som).argmax()) / taxa
    assert 0.6 * cena_da_frase.REVELACAO["viseira"] < pico - comeca < cena_da_frase.REVELACAO["viseira"] and comeca < cena_da_frase.FICA
    assert forca(len(som) / taxa - 0.1, 0.1) < 0.02


def test_a_lousa_so_vai_no_que_e_de_escola(banco):
    """A abertura da Volta às Aulas (26/12/2026): só onde ela faz sentido."""
    for nome in ("Kit 100 Canetas Coloridas", "Lápis de Cor 48 Cores", "Marca Texto Pastel", "Apontador Elétrico",
                 "Brinquedo de Alfabetização", "Quadro Negro Infantil"):
        assert cena_da_frase.de_escola(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "lousa", nome
    # No caderno vai a capa dele, e, na mochila e no estojo, pelas palavras, o zíper; a lousa se reveza com elas quando a IA dá as duas.
    for nome, das_palavras in (("Caderno Inteligente A5", "caderno"), ("Mochila Escolar Infantil", "ziper"),
                               ("Estojo Escolar Box", "ziper"), ("Lancheira Térmica", "ziper")):
        assert cena_da_frase.de_escola(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == das_palavras, nome
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["livro", "lousa", "luz"], "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Caderno Inteligente A5") for _ in range(4)] == ["caderno", "livro", "caderno", "lousa"]
    # Sem a escolha da IA, a lousa se reveza com a capa do caderno, em vez de abrir todos os vídeos de escola (28/12/2026).
    db.salvar_config(cena_da_frase.CHAVE, {})
    da_escola = [cena_da_frase.escolher({"gancho": SEM_BUSCA}, "Kit 100 Canetas Coloridas") for _ in range(4)]
    assert da_escola in (["lousa", "caderno"] * 2, ["caderno", "lousa"] * 2)
    for nome in ("Caneta Delineador", "Lápis de Olho Preto", "Caneta Touch para Celular", "Caneta Tira Manchas", "Estojo de Maquiagem",
                 "Mochila de Viagem", "Borracha da Geladeira", "Quadro Decorativo", "Livro de Receitas", "Tapete de Sala"):
        assert not cena_da_frase.de_escola(nome, "Olha isso"), nome
    assert "lousa" not in {cena_da_frase.escolher({"cenas": ["lousa"], "gancho": "Pra volta às aulas"}, "Panela") for _ in range(20)}
    assert '\"lousa\"' in edicao_video.prompt_dos_textos("Caderno") and "lousa" in cena_da_frase.TAPAM_TUDO


def test_o_giz_escreve_a_frase_e_o_apagador_mostra_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_lousa
    cena, revela = _desenho(tmp_path, "lousa")
    dura, linhas = cena_da_frase.REVELACAO["lousa"], cena.lousa.linhas
    # As linhas são escritas de cima para baixo, uma depois da outra, e a frase fica pronta antes de o apagador chegar.
    assert len(linhas) >= 3 and all(antes[5] <= depois[4] and antes[1] <= depois[0] for antes, depois in zip(linhas, linhas[1:]))
    assert linhas[0][4] == desenho_da_lousa.COMECA and linhas[-1][5] <= revela - desenho_da_lousa.ANTES_DE_APAGAR
    limpa, pronta = _no_tempo(cena, 0.0), _no_tempo(cena, revela - 0.02)
    assert limpa[:, :, 1].mean() > limpa[:, :, 0].mean() + 12                      # a lousa verde
    a, b, c, d, comeca, acaba = linhas[-1]
    a, b, meio = round(a / 1.5), round(b / 1.5), round((c + d) / 3)
    na_metade = _no_tempo(cena, (comeca + acaba) / 2)
    escrito = lambda quadro, lado: float(numpy.abs(quadro[a:b, lado].astype(int) - limpa[a:b, lado]).mean())
    esquerda, direita = slice(round(c / 1.5), meio - 60), slice(meio + 60, round(d / 1.5))
    assert escrito(na_metade, esquerda) > 8 > 0.5 > escrito(na_metade, direita) and escrito(pronta, direita) > 8
    # O apagador limpa a faixa de cima, a do meio e a de baixo, nessa ordem, e no fim só o vídeo fica.
    no_fim = _no_tempo(cena, revela + dura).astype(int)
    falta = lambda parte, de, ate: float(numpy.abs(_no_tempo(cena, revela + parte * dura).astype(int) - no_fim)[de:ate].mean())
    assert falta(0.36, 40, 400) < 0.4 * falta(0.36, 480, 840) and falta(0.69, 480, 820) < 0.4 * falta(0.69, 900, 1240)
    assert falta(0.999, 0, 1280) < 3


@SEM_FFMPEG
def test_o_som_do_giz_vem_antes_e_o_do_apagador_em_tres_passadas():
    numpy = pytest.importorskip("numpy")
    nome, comeca, _volume = cena_da_frase.SONS["lousa"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    # O giz para antes de o apagador começar; cada passada cresce no meio dela.
    assert forca(0.1, 0.7) > 20 * forca(comeca - 0.3, 0.25) and comeca < cena_da_frase.FICA
    passada = cena_da_frase.REVELACAO["lousa"] / 3.06
    for k in range(3):
        inicio = comeca + k * passada
        assert forca(inicio + 0.15, 0.12) > 1.4 * forca(inicio + passada - 0.02, 0.05), k
    assert forca(len(som) / taxa - 0.1, 0.1) < 0.02


def test_a_capa_do_caderno_vira_na_espiral_e_a_camera_a_deixa_fora_da_tela(tmp_path):
    """A abertura do vídeo que o Claude fez para um kit de volta às aulas (28/12/2026)."""
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_caderno as desenho
    assert desenho.tom_da_capa([20, 20, 20]) == desenho.tom_da_capa(None) == desenho.AZUL
    rosa = desenho.tom_da_capa([232, 90, 150])
    assert max(rosa) <= desenho.FUNDO_DA_COR and rosa[0] > rosa[2] > rosa[1]            # a cor do produto, funda, para o ouro aparecer
    cena, revela = _desenho(tmp_path, "caderno")
    dura = cena_da_frase.REVELACAO["caderno"]
    fechado, no_fim = _no_tempo(cena, revela - 0.02).astype(int), _no_tempo(cena, revela + dura).astype(int)
    # Fechado, a mesa de madeira à esquerda, a espiral no lugar dela e a capa azul no resto; a frase no meio da capa que se vê.
    r, _g, b = (fechado[700:760, :, k] for k in range(3))
    assert (r - b)[:, 4:40].mean() > 40 and (b - r)[:, 130:700].mean() > 30
    arame = fechado[:, round(desenho.ESPIRAL) - 14:round(desenho.ESPIRAL) + 14].min(2)
    assert (arame > 200).mean() > 0.02 and (fechado[:, 130:700].min(2)[700:] > 200).mean() < 0.002
    # A capa vira de lado a lado, sempre para a frente, e a câmera anda atrás dela.
    como = [cena.caderno.como_esta(revela + k * dura / 20) for k in range(21)]
    assert como[0] == (0.0, 0.0) and como[-1] == (180.0, 1.0) and como == sorted(como)
    perto = lambda parte, de, ate: float(numpy.abs(_no_tempo(cena, revela + parte * dura).astype(int) - no_fim)[:, de:ate].mean())
    # No meio, o vídeo já aparece à direita, com a capa ainda à esquerda; no fim, a espiral e a mesa saíram, e só ele fica.
    assert perto(0.40, 560, 720) < 0.6 * perto(0.05, 560, 720) and perto(0.40, 0, 90) > 25 and perto(0.999, 0, 720) < 3


@SEM_FFMPEG
def test_o_som_da_capa_comeca_com_a_folha_e_acaba_com_ela_deitando():
    numpy = pytest.importorskip("numpy")
    nome, comeca, _volume = cena_da_frase.SONS["caderno"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int((comeca + de) * taxa):int((comeca + de + dura) * taxa)] ** 2).mean()))
    # Ela corre no ar no meio do giro e bate quando chega ao outro lado, já quase no fim da revelação.
    assert forca(0.35, 0.15) > 0.05 and forca(0.84, 0.10) > 3 * forca(1.02, 0.10)
    assert forca(len(som) / taxa - comeca - 0.1, 0.1) < 0.01


def test_a_porta_so_vai_no_que_e_da_casa_e_nunca_por_sorteio(banco):
    """A porta de entrada que se abre (26/12/2026): no que é da casa ou se calça ao chegar nela."""
    for nome in ("Fechadura Digital Biométrica", "Capacho Bem Vindo", "Maçaneta Preta Fosca", "Campainha Sem Fio", "Tapete de Porta Entrada"):
        assert cena_da_frase.a_do_produto(nome, "") == "porta" == cena_da_frase.escolher({"cenas": ["luz"], "gancho": FRASE}, nome), nome
        db.salvar_config(cena_da_frase.CHAVE, {})
    for nome in ("Pantufa de Unicórnio", "Sapateira 5 Andares", "Porta-chaves de Parede", "Aparador de Sala Industrial"):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == "porta", nome
    for nome in ("Campainha para Bicicleta", "Trinco do Carro", "Porta Temperos Giratório", "Porta Retrato 10x15", "Aparador de Pelos"):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") != "porta", nome
    # A escolha da IA vale no móvel e no chinelo, e não no tênis; e, sem ela, a porta nunca é sorteada.
    da_ia = {"cenas": ["porta"], "gancho": "Olha isso"}
    for nome, vai in (("Sofá Retrátil", True), ("Chinelo Nuvem", True), ("Tênis de Corrida", False), ("Vestido Longo", False)):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert (cena_da_frase.escolher(da_ia, nome) == "porta") is vai, nome
    assert "porta" not in {cena_da_frase.escolher({"cenas": [], "gancho": "Olha isso"}, "Panela") for _ in range(40)}
    assert '\"porta\"' in edicao_video.prompt_dos_textos("Sofá") and "porta" in cena_da_frase.TAPAM_TUDO


def test_a_macaneta_desce_e_a_porta_se_abre_da_direita_para_a_esquerda(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_porta
    cena, revela = _desenho(tmp_path, "porta")
    dura, no_fim = cena_da_frase.REVELACAO["porta"], _no_tempo(cena, 99).astype(int)
    antes, abaixada = (_no_tempo(cena, t).astype(int) for t in (revela - 0.4, revela - 0.02))
    # Embaixo da alavanca parada só há porta; abaixada, ela brilha ali.
    onde = (slice(686, 712), slice(538, 580))
    assert abaixada[onde].max(2).mean() > antes[onde].max(2).mean() + 25
    diferenca = lambda quadro, lado: float(numpy.abs(quadro - no_fim)[300:620, lado].mean())
    meio = _no_tempo(cena, revela + 0.42 * dura).astype(int)
    assert diferenca(abaixada, slice(560, 640)) > 25                                   # a porta tapa tudo até o fim da frase
    assert diferenca(meio, slice(600, 640)) < 0.6 * diferenca(abaixada, slice(600, 640)) and diferenca(meio, slice(80, 200)) > 25
    assert numpy.abs(_no_tempo(cena, revela + 0.999 * dura).astype(int) - no_fim).mean() < 3
    # Ela só gira para dentro, e a câmera só anda para a frente, até a folha e o batente saírem da tela.
    jeito = [cena.porta.como_esta(revela + dura * k / 20) for k in range(21)]
    assert jeito[0] == (0.0, 0.0) and jeito[-1] == pytest.approx((desenho_da_porta.ABERTA, desenho_da_porta.ENTRA))
    assert all(a[0] <= b[0] and a[1] <= b[1] for a, b in zip(jeito, jeito[1:]))


@pytest.mark.parametrize("nome, em", [("porta", 0.45), ("viseira", 0.35), ("fogos", 0.20), ("luz", 0.76), ("nuvens", 0.86)])
def test_a_claridade_da_abertura_nao_apaga_o_desenho_do_produto_branco(tmp_path, nome, em):
    """O vídeo chega mais claro e assenta (26/12/2026): o chinelo branco virava uma mancha sem desenho por uns 0,3 s."""
    numpy = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    listrado = numpy.full((1280, 720, 3), 240, numpy.uint8)
    listrado[(numpy.arange(1280) // 20) % 2 == 0] = 216                                # as ranhuras da sola
    Image.fromarray(listrado).save(tmp_path / "branco.png")
    cena, revela = _desenho(tmp_path, nome, quadro=str(tmp_path / "branco.png"))
    no_fim, claro = (_no_tempo(cena, t)[840:960, 480:560].astype(float).mean((1, 2))
                     for t in (99, revela + em * cena_da_frase.REVELACAO[nome]))
    assert claro.mean() > no_fim.mean() + 3, "ele chega mais claro"
    assert claro.max() < 254.5 and numpy.ptp(claro) > 0.25 * numpy.ptp(no_fim), "e com o desenho"


def test_a_porta_vai_na_cor_do_produto_escura_para_o_ouro_aparecer():
    pytest.importorskip("cv2")
    import desenho_da_porta
    for sem_cor in (None, (240, 240, 238), (30, 30, 30)):
        assert desenho_da_porta.tom_da_porta(sem_cor) == desenho_da_porta.PINTURA
    vermelha, amarela = desenho_da_porta.tom_da_porta((220, 40, 60)), desenho_da_porta.tom_da_porta((250, 210, 60))
    assert max(vermelha) <= 84 and vermelha[0] > 2 * vermelha[1] and max(amarela) <= 84 and min(amarela[:2]) > 1.5 * amarela[2]


@SEM_FFMPEG
def test_o_trinco_da_porta_estala_na_hora_em_que_ela_se_abre():
    numpy = pytest.importorskip("numpy")
    nome, comeca, _volume = cena_da_frase.SONS["porta"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    pico = float(numpy.argmax(numpy.abs(som)) / taxa)
    assert comeca - 0.05 < pico < comeca + 0.10
    assert forca(0.07, 0.08) > 4 * forca(0.0, 0.05) and forca(comeca + 0.3, 0.4) > 3 * forca(len(som) / taxa - 0.12, 0.12)


def test_as_nuvens_so_vao_no_que_e_macio_ou_de_dormir(banco):
    """A câmera que entra nas nuvens do amanhecer (27/12/2026): no travesseiro, na manta, no berço e no chinelo nuvem."""
    for nome in ("Travesseiro Nasa Viscoelástico", "Kit 2 Fronhas", "Manta Microfibra Casal", "Edredom Queen Dupla Face", "Naninha de Bebê",
                 "Berço Portátil", "Chinelo Masculino Nuvem", "Luminária Nuvem", "Máscara de Dormir 3D", "Móbile Musical para Berço"):
        assert cena_da_frase.de_nuvem(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "nuvens", nome
    for nome in ("Manta Térmica Aluminizada", "Manta Asfáltica 10m", "Câmera Wifi com Gravação em Nuvem", "Escova de Dente Nuvem",
                 "Colchão Inflável de Piscina", "Controle Gamepad Mobile", "Suporte de Celular Berço", "Almofada de Carimbo", "Chinelo Slide"):
        assert not cena_da_frase.de_nuvem(nome, "Olha isso"), nome
    # Pelo nome, e não pela frase; e a escolha da IA não a põe em outra coisa.
    assert not cena_da_frase.de_nuvem("Tapete", "O tapete que parece uma nuvem")
    assert "nuvens" not in {cena_da_frase.escolher({"cenas": ["nuvens"], "gancho": FRASE}, "Panela") for _ in range(20)}
    # No chinelo nuvem, ela e a onda se revezam, na frente das outras que a IA deu.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": FRASE, "cenas": ["cortina", "nuvens", "onda"], "por_cima": []}
    vieram = [cena_da_frase.escolher(textos, "Chinelo Nuvem") for _ in range(4)]
    assert set(vieram[:2]) == {"nuvens", "onda"} and vieram[:2] == vieram[2:]
    assert '\"nuvens\"' in edicao_video.prompt_dos_textos("Manta") and "nuvens" in cena_da_frase.TAPAM_TUDO


def test_a_camera_entra_na_nuvem_e_a_nevoa_se_abre_do_meio_para_as_beiradas(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_das_nuvens
    cena, revela = _desenho(tmp_path, "nuvens")
    dura, no_fim = cena_da_frase.REVELACAO["nuvens"], _no_tempo(cena, 99).astype(float)
    na_hora = lambda parte: _no_tempo(cena, revela + parte * dura).astype(float)
    # Dentro da nuvem, a tela inteira fica clara: nem a frase, nem o céu, nem o vídeo.
    assert na_hora(sum(desenho_das_nuvens.BRANCO) / 2).min() > 205
    # Depois, o meio da tela aparece antes dos cantos, e o último quadro é o do vídeo.
    longe = lambda quadro, linhas, colunas: float(numpy.abs(quadro - no_fim)[linhas, colunas].mean())
    abrindo = na_hora(0.72)
    assert longe(abrindo, slice(560, 720), slice(280, 440)) < 0.5 * longe(abrindo, slice(20, 140), slice(20, 140))
    assert numpy.abs(na_hora(0.999) - no_fim).mean() < 3
    # A crista de cada banco cabe nele: nenhuma nuvem com o alto cortado reto.
    assert all(banco[0, :, 3].max() < 0.02 and banco[-1, :, 3].min() > 0.9 for banco, *_resto in cena.nuvens.bancos)


@SEM_FFMPEG
def test_o_vento_das_nuvens_e_mais_forte_quando_a_nevoa_tampa_a_tela():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_das_nuvens
    nome, comeca, _volume = cena_da_frase.SONS["nuvens"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = [float(numpy.sqrt((som[k:k + 4410] ** 2).mean())) for k in range(0, len(som) - 4410, 2205)]
    branca = comeca + desenho_das_nuvens.BRANCO[0] * desenho_das_nuvens.REVELACAO
    assert abs(forca.index(max(forca)) * 0.05 + 0.05 - branca) < 0.13
    assert max(forca) > 3 * forca[int(comeca * 0.6 / 0.05)] and forca[-1] < 0.1 * max(forca)


def test_o_calendario_so_vai_no_que_e_da_folga(banco):
    """Os dias da semana arrancados até o sábado (27/12/2026): no chinelo, na bermuda, no churrasco, na rede e na pescaria."""
    for nome in ("Chinelo Masculino Slide", "Bermuda Jeans Masculina", "Cooler Térmico 32 Litros", "Churrasqueira a Bafo Portátil",
                 "Kit 12 Espetos Inox", "Rede de Descanso Casal", "Cadeira de Praia Reclinável", "Kit Pesca com Molinete", "Baralho Truco",
                 "Barraca Camping 4 Pessoas", "Bola de Futebol Society"):
        assert cena_da_frase.de_folga(nome, "Olha isso"), nome
    for nome in ("Chinelo de Banho Antiderrapante", "Bermuda de Compressão Treino", "Cooler Gamer para Notebook", "Isca para Barata",
                 "Rede de Proteção para Janela", "Cadeira de Escritório", "Bola de Pilates", "Capa de Banco Pescador", "Rede Wifi Repetidor",
                 "Vestido Longo", "Caixa Térmica para Marmita"):
        assert not cena_da_frase.de_folga(nome, "Olha isso"), nome
    # Pelo nome, e não pela frase; e a escolha da IA não a põe em outra coisa.
    assert not cena_da_frase.de_folga("Panela", "O fim de semana pede um churrasco")
    assert "folhinha" not in {cena_da_frase.escolher({"cenas": ["folhinha"], "gancho": FRASE}, "Panela") for _ in range(20)}
    # Pelas palavras, ela vai no que não tem outra abertura só dele; no chinelo, ela e a onda se revezam quando a IA dá as duas.
    assert cena_da_frase.pelas_palavras("Churrasqueira Portátil", "Olha isso") == "folhinha"
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": FRASE, "cenas": ["cortina", "folhinha", "onda"], "por_cima": []}
    vieram = [cena_da_frase.escolher(textos, "Chinelo Slide") for _ in range(4)]
    assert set(vieram[:2]) == {"folhinha", "onda"} and vieram[:2] == vieram[2:]
    assert '\"folhinha\"' in edicao_video.prompt_dos_textos("Chinelo") and "folhinha" in cena_da_frase.TAPAM_TUDO


def test_os_dias_da_semana_saem_um_a_um_e_atras_do_sabado_esta_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_folhinha as desenho
    cena, revela = _desenho(tmp_path, "folhinha")
    folhinha, dura = cena.folhinha, cena_da_frase.REVELACAO["folhinha"]
    # Cinco dias, um a cada passo, desde o começo da cena, e o sábado fica à vista antes de se abrir.
    assert len(folhinha.saem) == 5 and folhinha.saem[0] >= 0 and folhinha.saem[-1] == pytest.approx(revela - desenho.DO_SABADO)
    assert numpy.allclose(numpy.diff(folhinha.saem), desenho.PASSO)
    y, x = round(folhinha.y0 / desenho.E) + 8, round(folhinha.x0 / desenho.E) + 6
    canto = slice(y, y + 30), slice(x, x + 24)
    papel, do_sol = (_no_tempo(cena, t)[canto].astype(float).mean((0, 1)) for t in (max(0, folhinha.saem[0] - 0.01), revela - 0.05))
    assert papel.min() > 200 and do_sol[0] > 200 and do_sol[2] < 0.55 * do_sol[0], "a folha branca do dia e a do sábado, na cor do sol"
    # Quando a folha dele se levanta, o vídeo aparece no lugar dela, a parede ainda está em volta, e o último quadro é o do vídeo.
    no_fim = _no_tempo(cena, 99).astype(float)
    diferenca = lambda parte: numpy.abs(_no_tempo(cena, revela + parte * dura).astype(float) - no_fim)
    assert diferenca(0.35)[20:200, 20:120].mean() > 25 and diferenca(0.999).mean() < 3
    vezes = [diferenca(parte).mean() for parte in (0.0, 0.45, 0.7, 0.9, 0.999)]
    assert all(a >= b - 1 for a, b in zip(vezes, vezes[1:])), vezes


def test_o_calendario_cabe_embaixo_da_frase_mais_comprida_e_longe_do_cartao(tmp_path):
    pytest.importorskip("cv2")
    import desenho_da_folhinha as desenho
    for frase in (FRASE, "Achei na Shopee o chinelo que me espera na porta do box", "Eu: meu pé não aguenta mais esse sapato apertado"):
        cena, _revela = _desenho(tmp_path, "folhinha", frase=cena_da_frase.partes_da_frase(frase))
        folhinha = cena.folhinha
        assert folhinha.y0 - folhinha.cabeca >= (cena.frase.ate + 20) * desenho.E, frase
        assert folhinha.y0 + folhinha.alta <= desenho.ATE * desenho.E + 2 and folhinha.alta >= 200 * desenho.E, (frase, folhinha.alta)


def test_a_parede_do_calendario_vai_na_cor_do_produto_escura_para_o_ouro_aparecer():
    pytest.importorskip("cv2")
    import desenho_da_folhinha as desenho
    for sem_cor in (None, (240, 240, 238), (30, 30, 30)):
        assert desenho.tom_da_parede(sem_cor) == desenho.PAREDE
    vermelha, verde = desenho.tom_da_parede((220, 40, 60)), desenho.tom_da_parede((40, 200, 90))
    assert max(vermelha + verde) <= desenho.CLARIDADE and vermelha[0] > 2 * vermelha[1] and verde[1] > 1.4 * verde[2]


@SEM_FFMPEG
def test_o_papel_rasga_na_hora_em_que_cada_folha_sai():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_folhinha as desenho
    nome, comeca, _volume = cena_da_frase.SONS["folhinha"]
    # O som começa na 1ª folha arrancada, e a imagem se revela em `comeca` dele.
    assert comeca == pytest.approx(desenho.PASSO * (len(desenho.SEMANA) - 1) + desenho.DO_SABADO)
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-af", "highpass=f=1800", "-ac", "1", "-ar", str(taxa), "-f", "s16le",
                          "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    for k in range(len(desenho.SEMANA)):
        assert forca(k * desenho.PASSO + 0.05, 0.09) > 2 * forca(k * desenho.PASSO + 0.185, 0.05), k


def test_o_ponteiro_do_mostrador_so_vai_no_relogio_e_vem_antes_das_outras(banco):
    """O mostrador do vídeo do relógio, de que o Rafael gostou (27/12/2026, 12h53: "achei legal e bem diferente")."""
    for nome in ("Smartwatch Relógio Inteligente Masculino", "Relógio de Parede Grande Moderno", "Relogio Feminino Dourado", "Smart Watch W59",
                 "Despertador Digital Led", "Cronômetro Esportivo", "Timer para Cozinha Magnético"):
        assert cena_da_frase.de_relogio(nome, "Olha isso"), nome
        assert cena_da_frase.a_do_produto(nome, "Olha isso") == cena_da_frase.pelas_palavras(nome, "Olha isso") == "mostrador", nome
    for nome in ("Carregador Magnético para Smartwatch", "Película para Relógio", "Caixa para Relógios 6 Lugares", "Relógio Comparador",
                 "Relógio de Luz Bifásico", "Porta Relógio de Veludo", "Fone Bluetooth", "Bateria de Relógio"):
        assert not cena_da_frase.de_relogio(nome, "Olha isso"), nome
    # Pelo nome, e não pela frase; e a escolha da IA não o põe em outra coisa.
    assert not cena_da_frase.de_relogio("Panela", "Todo relógio marca a hora do almoço")
    assert "mostrador" not in {cena_da_frase.escolher({"cenas": ["mostrador"], "gancho": FRASE}, "Panela") for _ in range(20)}
    # Nunca em dois vídeos seguidos, mesmo no mesmo relógio.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": FRASE, "cenas": ["luz", "holofote"], "por_cima": []}
    vieram = [cena_da_frase.escolher(textos, "Relógio Smartwatch", onde=(360, 700)) for _ in range(4)]
    assert vieram[0::2] == ["mostrador"] * 2 and set(vieram[1::2]) <= {"luz", "holofote"}
    assert '\"mostrador\"' in edicao_video.prompt_dos_textos("Relógio") and "mostrador" in cena_da_frase.TAPAM_TUDO


def test_o_ponteiro_da_a_volta_e_mostra_o_video_por_onde_passa(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_mostrador as desenho
    cena, revela = _desenho(tmp_path, "mostrador")
    mostrador, dura = cena.mostrador, cena_da_frase.REVELACAO["mostrador"]
    # O ponto dos segundos pula a cada tique e chega ao alto na hora em que o ponteiro sai.
    assert [round(mostrador.dos_segundos(revela - k * desenho.TIQUE - 0.01)) for k in (0, 1, 2)] == [0, -6, -12]
    no_fim = _no_tempo(cena, 99).astype(float)
    longe = lambda t, caixa: numpy.abs(_no_tempo(cena, t).astype(float) - no_fim)[caixa].mean()
    # Longe do ponteiro, que deixa um rastro de luz atrás dele.
    direita, esquerda = (slice(60, 300), slice(560, 700)), (slice(60, 300), slice(20, 160))
    na_metade = revela + dura * desenho.VOLTA / 2
    assert longe(revela - 0.02, direita) > 40 and longe(revela - 0.02, esquerda) > 40
    assert longe(na_metade, direita) < 25 and longe(na_metade, esquerda) > 40, "metade da volta mostra a metade da direita"
    vezes = [longe(revela + parte * dura, slice(None)) for parte in (0.0, 0.3, 0.6, 0.85, 0.999)]
    assert all(a >= b - 1 for a, b in zip(vezes, vezes[1:])) and vezes[-1] < 3, vezes


def _com_um_relogio(x, y, raio, tamanho=(1080, 1920)):
    """O quadro do vídeo com um relógio de frente em (x, y), em px dele, na frente de uma parede."""
    numpy = pytest.importorskip("numpy")
    cv2 = pytest.importorskip("cv2")
    quadro = numpy.full((tamanho[1], tamanho[0], 3), (196, 190, 182), numpy.uint8)
    cv2.rectangle(quadro, (x - raio // 2, 0), (x + raio // 2, tamanho[1]), (52, 50, 54), -1)
    cv2.circle(quadro, (x, y), raio, (150, 152, 158), -1, cv2.LINE_AA)
    cv2.circle(quadro, (x, y), raio - 26, (14, 15, 20), -1, cv2.LINE_AA)
    return quadro


def test_o_anel_do_mostrador_pousa_no_relogio_que_aparece_de_frente():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_mostrador as desenho
    quadro = _com_um_relogio(600, 1050, 240)
    x, y, raio = desenho.achar_o_relogio(quadro)
    assert abs(x - 400) < 14 and abs(y - 700) < 14 and 138 < raio < 170, (x, y, raio)
    assert desenho.achar_o_relogio(quadro, (430, 640)) == (x, y, raio)
    # O redondo longe do lugar do produto não é ele, e a parede sem nada também não.
    assert desenho.achar_o_relogio(quadro, (120, 300)) is None
    assert desenho.achar_o_relogio(numpy.full((1920, 1080, 3), (196, 190, 182), numpy.uint8)) is None
    # No fim, o anel está na borda dele; sem relógio de frente, já passou da tela.
    dourado = lambda quadro: (quadro[..., 0] - quadro[..., 2] > 45) & (quadro[..., 0] > 170)
    for alvo, onde in ((quadro, True), (numpy.full((1920, 1080, 3), (196, 190, 182), numpy.uint8), False)):
        feito = desenho.Mostrador(1.45, alvo)
        fim = feito.no_tempo(alvo, lambda tela: None, 1.45 + 0.93 * desenho.REVELACAO)
        linhas, colunas = numpy.nonzero(dourado(fim))
        assert bool(len(linhas)) == onde
        if onde:
            assert abs(colunas.mean() - 600) < 40 and abs(linhas.mean() - 1050) < 40 and linhas.max() - linhas.min() < 620


def test_o_fundo_do_mostrador_vai_no_tom_do_produto_escuro_para_o_ouro_aparecer():
    pytest.importorskip("cv2")
    import desenho_do_mostrador as desenho
    for sem_cor in (None, (240, 240, 238), (30, 30, 30), (150, 146, 140)):
        assert desenho.tom_do_mostrador(sem_cor) == desenho.FUNDO
    vermelho, verde = desenho.tom_do_mostrador((220, 40, 60)), desenho.tom_do_mostrador((40, 200, 90))
    assert max(vermelho + verde) <= desenho.CLARIDADE and vermelho[0] > 2 * vermelho[1] and verde[1] > 1.6 * verde[2]


def test_a_frase_mais_comprida_cabe_dentro_dos_riscos_do_mostrador(tmp_path):
    pytest.importorskip("cv2")
    import desenho_da_cena
    import desenho_do_mostrador as desenho
    for frase in (FRASE, "Achei na Shopee o relógio que me avisa de tudo", "Eu: nunca sei que horas são sem pegar o celular"):
        cena, _revela = _desenho(tmp_path, "mostrador", frase=cena_da_frase.partes_da_frase(frase))
        y, por_dentro = desenho.CENTRO[1], desenho.RAIO - 36
        for nome, imagem, _x, alto, _atraso in cena.frase.partes:
            meia = desenho_da_cena.Image.fromarray(imagem[..., 3]).point(lambda a: 255 * (a > 200)).getbbox()
            canto = ((meia[2] - meia[0]) / 2 / desenho.E, max(abs((alto + meia[k]) / desenho.E - y) for k in (1, 3)))
            assert (canto[0] ** 2 + canto[1] ** 2) ** 0.5 <= por_dentro + 6, (frase, nome, canto)


@SEM_FFMPEG
def test_os_tiques_caem_quando_o_ponto_dos_segundos_pula():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_mostrador as desenho
    nome, comeca, _volume = cena_da_frase.SONS["mostrador"]
    assert comeca == pytest.approx(5 * desenho.TIQUE) and comeca <= cena_da_frase.FICA
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    for k in range(5):
        assert forca(k * desenho.TIQUE, 0.05) > 20 * forca(k * desenho.TIQUE + 0.15, 0.10), k
    # Depois, o ar do ponteiro, que sobe e passa, e o anel que encaixa.
    assert forca(comeca + 0.45, 0.2) > 2 * forca(comeca + 0.08, 0.1) and forca(comeca + 1.10, 0.05) > 5 * forca(comeca + 0.98, 0.08)


def test_a_camera_que_acha_o_foco_serve_a_qualquer_produto_e_e_a_da_placa_de_pix(banco):
    """Toda abertura nova dos vídeos do Claude vai também ao robô (pedido do Rafael, 27/12/2026, 14h06)."""
    for nome in ("Placa Pix QR Code Display Para Pagamento Em Acrílico", "Plaquinha de Pix para Balcão", "Adesivo Pix para Loja",
                 "Display com QR Code Personalizado", "Totem de Mesa QRCode"):
        assert cena_da_frase.a_do_produto(nome, "Olha isso") == "foco", nome
    for nome in ("Chinelo Slide 10% no Pix", "Suporte de Celular para Carro no Pix", "Placa Decorativa de Metal",
                 "Display de Bolo Giratório"):
        assert cena_da_frase.a_do_produto(nome, "Olha isso") != "foco", nome
    assert cena_da_frase.pelas_palavras("Ring Light com Tripé", "Olha isso") == cena_da_frase.pelas_palavras("Webcam HD", "") == "foco"
    # A IA pode dizê-la em qualquer produto, e, como o vídeo aparece borrado atrás da frase, o texto do criador a tira.
    textos = {"cenas": ["foco"], "gancho": FRASE, "por_cima": []}
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert cena_da_frase.escolher(textos, "Panela") == "foco"
    db.salvar_config(cena_da_frase.CHAVE, {})
    do_criador = dict(textos, por_cima=[(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)])
    assert cena_da_frase.escolher(do_criador, "Panela") in cena_da_frase.TAPAM_TUDO
    # Nunca em dois vídeos seguidos, nem na placa.
    db.salvar_config(cena_da_frase.CHAVE, {})
    placa = [cena_da_frase.escolher({"cenas": ["luz"], "gancho": FRASE, "por_cima": []}, "Placa Pix") for _ in range(4)]
    assert placa[0::2] == ["foco"] * 2 and "foco" not in placa[1::2]
    assert '"foco"' in edicao_video.prompt_dos_textos("Panela")


def _nitidez(quadro):
    import cv2
    import numpy
    return float(cv2.Laplacian(cv2.cvtColor(quadro.astype(numpy.uint8), cv2.COLOR_RGB2GRAY), cv2.CV_64F).var())


def test_a_camera_fica_fora_de_foco_na_frase_e_o_acha_quando_ela_acaba(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_foco as desenho
    cena, revela = _desenho(tmp_path, "foco", centro=[360, 700])
    embaixo = lambda t: _no_tempo(cena, t)[900:1240, 40:680]
    no_fim = _nitidez(embaixo(99))
    assert _nitidez(embaixo(0.1)) < 0.02 * no_fim and _nitidez(embaixo(revela - 0.05)) < 0.02 * no_fim
    # No bipe, a imagem já está nítida (a câmera ainda chega um pouco mais perto).
    assert _nitidez(embaixo(revela + desenho.ACHOU + 0.05)) > 0.4 * no_fim
    # Ela quase acha duas vezes no meio da frase: o borrão diminui e volta.
    borrao = lambda parte: cena.foco._borrao(revela * parte)
    assert all(borrao(parte) < borrao(parte - 0.2) - 4 and borrao(parte) < borrao(parte + 0.2) - 4 for parte in desenho.QUASE)
    # Os cantos: brancos em volta da frase, verdes no produto na hora em que o foco trava, e nada deles no fim.
    x0, y0, x1, y1 = (round(lado) for lado in cena.foco.no_produto)
    verde = lambda quadro: ((quadro[..., 1] > 150) & (quadro[..., 1] - quadro[..., 0] > 60))[y0 - 60:y1 + 60, x0 - 60:x1 + 60].sum()
    travou = revela + desenho.ACHOU + 0.1
    assert verde(_no_tempo(cena, travou)) > 300 and verde(_no_tempo(cena, revela - 0.05)) == verde(_no_tempo(cena, 99)) == 0
    acima, ao_lado = round(cena.foco.na_frase[1]), round(cena.foco.na_frase[0])
    canto = _no_tempo(cena, revela - 0.1)[acima - 8:acima + 12, ao_lado + 20:ao_lado + 60]
    assert (canto.min(axis=2) > 200).sum() > 60, "o canto do leitor em volta da frase"
    assert numpy.abs(_no_tempo(cena, revela + 0.999 * desenho.REVELACAO) - _no_tempo(cena, 99)).mean() < 2


def _com_um_qr(x, y, lado, tamanho=(1080, 1920)):
    """O quadro do vídeo com uma placa preta e um QR code em (x, y), o canto do alto à esquerda dele, em px."""
    numpy = pytest.importorskip("numpy")
    cv2 = pytest.importorskip("cv2")
    quadro = numpy.full((tamanho[1], tamanho[0], 3), (206, 226, 216), numpy.uint8)
    cv2.rectangle(quadro, (x - 90, y - 380), (x + lado + 90, y + lado + 90), (18, 18, 20), -1)
    codigo = cv2.QRCodeEncoder.create().encode("SEU PIX AQUI")
    quadro[y:y + lado, x:x + lado] = cv2.resize(codigo, (lado, lado), interpolation=cv2.INTER_NEAREST)[..., None]
    return quadro


def test_os_cantos_correm_ate_o_qr_code_do_quadro():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_foco as desenho
    quadro = _com_um_qr(420, 900, 300)
    x0, y0, x1, y1 = desenho.achar_o_qr(quadro)
    assert max(abs(a - b) for a, b in zip((x0, y0, x1, y1), (280, 600, 480, 800))) < 26, (x0, y0, x1, y1)
    # O QR vale mais que o lugar que a IA disse; sem ele, os cantos vão ao produto.
    alvo = desenho.Foco(1.45, quadro, 300, 520, (200, 300)).no_produto
    assert alvo[0] < x0 and alvo[1] < y0 and alvo[2] > x1 and alvo[3] > y1 and alvo[2] - alvo[0] < 300
    liso = numpy.full((1920, 1080, 3), (196, 190, 182), numpy.uint8)
    xadrez = numpy.kron(numpy.indices((24, 14)).sum(0) % 2, numpy.ones((80, 80), numpy.uint8))[:1920, :1080, None].repeat(3, 2) * 200
    assert desenho.achar_o_qr(liso) is None and desenho.achar_o_qr(xadrez) is None


def test_os_cantos_no_produto_ficam_no_que_o_app_mostra_e_longe_da_seta():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_foco as desenho
    liso = numpy.full((1920, 1080, 3), (196, 190, 182), numpy.uint8)
    onde = lambda centro: desenho.Foco(1.45, liso, 300, 520, centro).no_produto
    (de_x, ate_x), (de_y, ate_y) = desenho.ONDE_CABE
    for centro in (None, (360, 640), (30, 100), (700, 1250), (270, 640), (420, 900), (200, 820)):
        x0, y0, x1, y1 = onde(centro)
        assert de_x <= x0 < x1 <= ate_x and de_y <= y0 < y1 <= ate_y, (centro, x0, y0, x1, y1)
        assert x1 - x0 == y1 - y0 == desenho.LADO_NO_PRODUTO
    # Do meio da tela, eles saem um pouco para o lado e não encostam na seta; no produto da esquerda, ficam nele.
    assert onde(None)[0] >= desenho.A_SETA[2] and onde(None) == onde((360, 640))
    assert onde((270, 640)) == [105, 475, 435, 805]


@SEM_FFMPEG
def test_o_bipe_toca_na_hora_em_que_os_cantos_ficam_verdes():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_foco as desenho
    nome, comeca, _volume = cena_da_frase.SONS["foco"]
    assert comeca <= cena_da_frase.FICA
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    # Só os dois tons do bipe, que o motorzinho da lente quase não tem.
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-af", "bandpass=f=1800:width_type=h:w=700", "-ac", "1", "-ar", str(taxa),
                          "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    trava = comeca + desenho.ACHOU
    assert forca(trava + 0.01, 0.06) > 5 * forca(trava - 0.12, 0.08) and forca(trava + 0.10, 0.08) > 5 * forca(trava - 0.12, 0.08)


# As que o Claude só tinha nos vídeos dele (pedido do Rafael, 27/12/2026, 14h06: "a medida q vc for fazendo pode add no robô").
@pytest.mark.parametrize("cena, serve, nao_serve", [
    ("vapor", ("Chuveiro Elétrico 220V", "Kit 4 Toalhas de Banho", "Rodo Limpa Vidros", "Chinelo de Banho Antiderrapante", "Saboneteira",
               "Tapete para Banheiro"),
     ("Toalha de Mesa Redonda", "Toalha de Praia", "Colar com Banho de Ouro 18k", "Espelho Retrovisor para Moto", "Panela de Arroz",
      "Espelho Decorativo para Sala", "Shampoo para Cachorro", "Forma para Banho-Maria")),
    ("cadarco", ("Tênis Casual Masculino", "Chuteira Society", "Coturno Feminino", "Cadarço Encerado"),
     ("Mesa de Tênis de Mesa", "Raquete de Tênis", "Tênis Slip On Feminino", "Tênis sem Cadarço", "Palmilha para Tênis", "Chinelo Slide",
      "Escova para Limpar Tênis", "Panela")),
    ("paleto", ("Terno Slim Masculino", "Blazer Feminino Alongado", "Camisa Social Manga Longa", "Gravata Borboleta"),
     ("Capa para Terno", "Cabide para Terno", "Fantasia de Smoking", "Camisa Polo", "Suporte Interno")),
    ("seda", ("Sandália de Salto Bloco", "Perfume Masculino 100ml", "Brinco de Pérola", "Bolsa Feminina", "Óculos de Sol", "Tênis Casual"),
     ("Bolsa Térmica", "Bolsa de Água Quente", "Organizador de Joias", "Óculos de Proteção", "Sapateira 6 Andares", "Panela")),
    ("plastico", ("Cortador de Filme Plástico", "Papel Filme 28 cm", "Seladora de Embalagens", "Plástico Bolha 10 m", "Saco a Vácuo"),
     ("Película de Vidro para Celular", "Filme Fotográfico", "Papel Higiênico", "Panela", "Aspirador a Vácuo")),
    ("farois", ("Suporte Veicular de Celular", "Kit Farol LED H4", "Aspirador Automotivo Portátil", "Farol de Milha para Moto",
                "Lanterna Traseira de Bicicleta", "Organizador de Porta-Malas", "Luva para Moto", "Retrovisor Universal Par"),
     ("Lanterna Tática Recarregável", "Lanterna Japonesa de Papel", "Carro de Controle Remoto", "Caminhão de Brinquedo", "Capinha Moto G54",
      "Cadeirinha para Carro", "Espelho de Carro para Bebê", "Volante Gamer", "Carro de Mão", "Capacete de Obra", "Panela",
      "Tapete de Sala")),
    ("teclado", ("Kit Teclado e Mouse Gamer", "Mouse sem Fio Recarregável", "Suporte para Notebook", "Headset com Microfone", "Mesa para PC",
                 "Mouse Pad Grande", "Cadeira Gamer Reclinável"),
     ("Teclado Musical Infantil", "Mochila para Notebook", "Capa para Notebook 15,6", "Kit 10 pcs de Pregadores", "Camiseta Gamer",
      "Fechadura Digital com Teclado", "Webcam Full HD", "Mickey Mouse de Pelúcia", "Mousse para Cabelo", "Panela", "Tapete de Sala")),
    ("caderno", ("Caderno Universitário 10 Matérias", "Fichário Argolado A4", "Kit Escolar Completo", "Lancheira Escolar"),
     ("Uniforme Escolar", "Livro de Receitas", "Capinha para Tablet Escolar", "Panela", "Tapete de Sala")),
    ("lencol", ("Kit 2 Cadeira de Jantar Estofada", "Mesa de Cabeceira com Gaveta", "Painel para TV 55 Polegadas", "Sofá Retrátil 3 Lugares",
                "Conjunto 4 Cadeiras Eames", "Novo Rack Suspenso", "Guarda-Roupa Casal", "Sapateira 5 Andares", "Jogo de Lençol Casal 400 Fios"),
     ("Luminária de Mesa LED", "Capa para Sofá 3 Lugares", "Almofada para Cadeira", "Cadeira Gamer Reclinável", "Cadeira de Praia Alumínio",
      "Cama para Cachorro", "Cama Elástica Infantil", "Mesa Digitalizadora", "Jogo de Mesa Posta", "Toalha de Mesa", "Raquete de Tênis de Mesa",
      "Kit 4 Pés para Mesa", "Lenço Umedecido", "Panela", "Tapete de Sala")),
    ("camarim", ("Batom Líquido Matte", "Kit Gloss Labial 3 Unidades", "Base Matte Cover Up", "Pó Compacto Facial", "Máscara de Cílios Volume",
                 "Máscara Capilar Hidratação 1kg", "Paleta de Sombras 40 Cores", "Esmalte Kit 6 Cores", "Escova Secadora 3 em 1", "Sérum Facial",
                 "Creme para as Mãos", "Perfume Feminino 100ml", "Unhas Postiças 24 un", "Fixador de Maquiagem Spray", "Penteadeira com Gaveta",
                 "Espelho Redondo Decorativo Sala", "Fibra Cabelo Cacheado Orgânico"),
     ("Pó de Café Torrado", "Base Giratória para TV", "Máscara de Solda", "Paleta de Pintura Acrílica", "Esmalte Sintético 900ml", "Escova de Dente",
      "Escova para Louça", "Secador de Roupas", "Creme Dental", "Perfume para Carro", "Perfume de Ambiente", "Espelho Led Banheiro",
      "Espelho Retrovisor Moto", "Espelho 4x2 para Tomada", "Guarda-roupa com Espelho", "Porta Joias com Espelho", "Cortador de Unha Pet",
      "Panela", "Tapete de Sala")),
])
def test_as_aberturas_dos_videos_do_claude_so_vao_no_produto_delas(banco, cena, serve, nao_serve):
    eh = cena_da_frase.SO_NO_PRODUTO[cena]
    for nome in serve:
        assert eh(nome, "Olha isso"), nome
    for nome in nao_serve:
        assert not eh(nome, "Olha isso"), nome
    # A escolha da IA vale no produto dela, e não a põe em outra coisa.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"cenas": [cena], "gancho": FRASE, "por_cima": []}
    assert cena_da_frase.escolher(textos, serve[0]) == cena
    assert cena not in {cena_da_frase.escolher(textos, nao_serve[-2]) for _ in range(12)}
    assert f'\"{cena}\"' in edicao_video.prompt_dos_textos(serve[0]) and cena in cena_da_frase.NOMES and cena in cena_da_frase.SONS


def test_no_que_e_de_beleza_o_camarim_se_reveza_com_a_cortina_e_no_espelho_vem_antes_de_todas(banco):
    textos = {"gancho": SEM_BUSCA, "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Batom Líquido Matte") for _ in range(4)] == ["camarim", "cortina"] * 2
    assert cena_da_frase.a_do_produto("Espelho de Mesa com Luz", "Olha isso") == "camarim" and "camarim" in cena_da_frase.TAPAM_TUDO
    # O protetor solar vai à praia, o shampoo é do banho, e o guarda-roupa com espelho é um móvel.
    for nome, cena in (("Protetor Solar FPS 60", "onda"), ("Shampoo e Condicionador", "vapor"), ("Guarda-roupa com Espelho", "lencol"),
                       ("Espelho Led para Banheiro", "vapor")):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == cena, nome


def test_as_lampadas_do_camarim_acendem_de_baixo_para_cima_e_a_camera_entra_no_espelho(tmp_path):
    """O espelho de camarim (28/12/2026): as fileiras acendem uma a uma, a imagem aparece no vidro, e ele cresce até passar da tela."""
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_camarim as desenho
    cena, revela = _desenho(tmp_path, "camarim")
    # A 1ª fileira acende depois do começo da cena mais curta, e a última acaba antes de a frase sair.
    assert desenho.ANTES <= cena_da_frase.FICA and desenho.PASSO * (desenho.FILEIRAS - 1) + desenho.ACENDE < desenho.ANTES - 0.2
    acesa = lambda quadro, lampada: quadro[round(lampada[1]), round(lampada[0])].min() > 200
    no_meio = _no_tempo(cena, revela - desenho.ANTES + 5 * desenho.PASSO)
    for lampada in desenho.as_lampadas():
        assert not acesa(_no_tempo(cena, max(0.0, revela - desenho.ANTES)), lampada) and acesa(_no_tempo(cena, revela - 0.05), lampada), lampada
        assert acesa(no_meio, lampada) == (lampada[2] < 4) or lampada[2] == 4, lampada
        # As lâmpadas ficam no que o app mostra, embaixo da busca dele.
        assert edicao_video.VISIVEL_NO_APP[0] < lampada[0] - desenho.LAMPADA and lampada[1] - desenho.LAMPADA >= 146, lampada
    # A imagem aparece dentro do vidro, reduzida, e chega ao tamanho dela com a moldura já fora da tela.
    inteira, dura = _no_tempo(cena, 99).astype(float), desenho.REVELACAO
    vezes = [numpy.abs(_no_tempo(cena, revela + parte * dura).astype(float) - inteira).mean() for parte in (0.0, 0.3, 0.6, 0.8, 0.97)]
    assert vezes == sorted(vezes, reverse=True) and vezes[-1] < 3 < 25 < vezes[1], vezes


def test_a_moldura_do_camarim_vai_na_cor_do_produto_escura_para_a_luz_aparecer():
    pytest.importorskip("cv2")
    import desenho_do_camarim as desenho
    for sem_cor in (None, (240, 240, 238), (30, 30, 30), (150, 146, 140)):
        assert desenho.tom_da_moldura(sem_cor) == desenho.SEM_COR
    vermelho, azul = desenho.tom_da_moldura((220, 40, 60)), desenho.tom_da_moldura((60, 170, 220))
    assert max(vermelho + azul) <= 96 and vermelho[0] > 2 * vermelho[1] and azul[2] > 2 * azul[0]


@SEM_FFMPEG
def test_cada_fileira_de_lampadas_soa_na_hora_em_que_acende():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_camarim as desenho
    nome, antes, _volume = cena_da_frase.SONS["camarim"]
    assert antes == desenho.ANTES
    arquivo = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac")
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-af", "highpass=f=900", "-ac", "1", "-ar", "44100", "-f", "s16le", "-"],
                         capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * 44100):int((de + dura) * 44100)] ** 2).mean()))
    for k in range(desenho.FILEIRAS):
        assert forca(k * desenho.PASSO + 0.028, 0.02) > 3 * forca(k * desenho.PASSO + 0.005, 0.02), k
    # E o ar da câmera que entra, na revelação.
    assert forca(antes + 0.10, 0.20) > 3 * forca(antes - 0.12, 0.10)


def test_o_calcado_sem_cadarco_so_desamarra_quando_a_frase_fala_disso(banco):
    """No tênis sem cadarço, o laço faz sentido com a frase que fala dele; no chinelo, nunca ("não tem muito haver", Rafael, 01/01/2027)."""
    assert cena_da_frase.de_amarrar("Tênis Slip On sem Cadarço", "Nunca mais amarre o tênis")
    for nome in ("Chinelo Slide Masculino", "Papete Masculina", "Sandália Rasteirinha"):
        assert not cena_da_frase.de_amarrar(nome, "Cansado de amarrar tênis pra sair?"), nome
        textos = {"cenas": ["cadarco"], "gancho": "Cansado de amarrar tênis pra sair?", "por_cima": []}
        assert "cadarco" not in {cena_da_frase.escolher(textos, nome) for _ in range(12)}, nome
    assert not cena_da_frase.de_amarrar("Panela", "Cansado de amarrar o avental?")
    assert cena_da_frase.pelas_palavras("Tênis Casual", "Olha isso") == cena_da_frase.pelas_palavras("Coturno Tratorado", "") == "cadarco"
    assert cena_da_frase.pelas_palavras("Toalha de Banho Felpuda", "Olha isso") == "vapor"
    assert cena_da_frase.pelas_palavras("Blazer Feminino", "Olha isso") == "paleto"
    assert cena_da_frase.pelas_palavras("Papel Filme com Cortador", "Olha isso") == "plastico"
    assert cena_da_frase.pelas_palavras("Perfume Masculino", "Olha isso") == "seda"


def test_a_agua_so_vai_no_que_e_de_piscina_ou_leva_agua(banco):
    """A água com a gota (01/01/2027): na piscina, com os azulejos dela; na torneira e na garrafa, limpa."""
    for nome in ("Piscina Infantil 1000 Litros", "Kit 3 Boias Infláveis Redonda", "Colete Inflável Infantil", "Bomba de Piscina",
                 "Boia com Cobertura Guarda-Sol Piscina", "Óculos de Natação"):
        assert cena_da_frase.de_agua(nome, "Olha isso") and cena_da_frase.de_piscina(nome, "Olha isso"), nome
    for nome in ("Extensor de Torneira 1080", "Filtro de Água", "Garrafa Térmica 1 Litro", "Squeeze Inox", "Mangueira Mágica 30m",
                 "Aquário 20 Litros", "Garrafão com Torneira Água Suco Café", "Jarra de Vidro", "Boia para Caixa d'Água com Torneira"):
        assert cena_da_frase.de_agua(nome, "Olha isso") and not cena_da_frase.de_piscina(nome, "Olha isso"), nome
    # A piscina do nome é só um lugar; a outra bebida, o que guarda a garrafa e o que tem "aquário" no nome não levam água.
    for nome in ("Guarda-Sol Gigante Praia Piscina", "Caixa Térmica 34 Litros Praia Piscina", "Kit 4 Cadeiras Bar Piscina Sala",
                 "Biquíni Praia Piscina", "Piscina de Bolinhas", "Garrafa de Vinho", "Abridor de Garrafas", "Gabinete Gamer Aquário",
                 "Mochila com Lancheira e Garrafa", "Purificador de Ar", "Mangueira de Gás", "Climatizador com Água", "Panela"):
        assert not cena_da_frase.de_agua(nome, "Olha isso"), nome
    # Na própria piscina, ela vem antes das outras que a IA deu, e nunca em dois vídeos seguidos.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"cenas": ["onda", "luz"], "gancho": SEM_BUSCA, "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Piscina Inflável 300L") for _ in range(4)] == ["agua", "onda"] * 2
    assert "agua" in cena_da_frase.TAPAM_TUDO and '\"agua\"' in edicao_video.prompt_dos_textos("Torneira")


def test_a_palmilha_so_anda_no_calcado_aberto_e_com_a_tira_dele(banco, monkeypatch, tmp_path):
    """A palmilha (01/01/2027): a tira é a do produto, pelo vídeo ou pelo nome, e a que não tem desenho fica com outra abertura."""
    for nome in ("Chinelo Slide Masculino", "Chinelo de Dedo Feminino Palmilha Macia", "Papete Masculina", "Sandália Rasteirinha",
                 "Kit 2 Pares Chinelo Nuvem", "Tamanco Salto Baixo"):
        assert cena_da_frase.de_calcado_aberto(nome, "Olha isso"), nome
    for nome in ("Pantufa de Pelúcia", "Sandália Salto Bloco", "Babuche Infantil", "Tênis Casual", "Palmilha de Gel para Chinelo",
                 "Chaveiro Chinelo", "Sapateira para Chinelos", "Panela"):
        assert not cena_da_frase.de_calcado_aberto(nome, "Olha isso"), nome
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"cenas": ["palmilha"], "gancho": SEM_BUSCA, "por_cima": []}
    assert cena_da_frase.escolher(dict(textos, tira="faixa"), "Sandália Papete") == "palmilha"
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert "palmilha" not in {cena_da_frase.escolher(dict(textos, tira="outra"), "Sandália Papete") for _ in range(12)}
    # O desenho leva a tira que a IA viu; sem ela, a do nome do anúncio. E a água leva os azulejos só na piscina.
    planos = []
    monkeypatch.setattr(cena_da_frase, "quadro_serve", lambda png: True)
    monkeypatch.setattr(cena_da_frase, "desenhar", lambda plano, video: planos.append(plano) or "")
    monkeypatch.setattr(cena_da_frase, "fazer_o_som", lambda *a, **k: True)
    for nome, tira in (("Chinelo Masculino", "dedo"), ("Chinelo Masculino", None), ("Chinelo de Dedo", None), ("Chinelo de Dedo", "faixa")):
        cena_da_frase.fazer(b"png", FRASE, "palmilha", str(tmp_path), nome=nome, tira=tira)
    assert [plano.get("dedo") for plano in planos] == [True, None, True, None]
    planos.clear()
    for nome in ("Piscina Infantil", "Torneira Gourmet"):
        cena_da_frase.fazer(b"png", FRASE, "agua", str(tmp_path), nome=nome)
    assert [plano.get("piscina") for plano in planos] == [True, None]
    assert '\"tira\"' in edicao_video.prompt_dos_textos("Chinelo")


def test_a_gota_cai_e_o_video_aparece_nos_aneis_dela(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_agua as desenho
    cena, revela = _desenho(tmp_path, "agua", piscina=True)
    inteira, dura = _no_tempo(cena, 99).astype(float), desenho.REVELACAO
    # O vídeo aparece primeiro onde a gota caiu, e só no fim nas beiradas.
    perto = lambda quadro, x, y: numpy.abs(quadro[y - 24:y + 24, x - 24:x + 24].astype(float) - inteira[y - 24:y + 24, x - 24:x + 24]).mean()
    (gx, gy), no_meio = (round(v) for v in desenho.GOTA), _no_tempo(cena, revela + 0.45 * dura)
    assert perto(no_meio, gx, gy + 60) < 40 < perto(no_meio, 60, 1230)
    vezes = [numpy.abs(_no_tempo(cena, revela + parte * dura).astype(float) - inteira).mean() for parte in (0.0, 0.3, 0.6, 0.97)]
    assert vezes == sorted(vezes, reverse=True) and vezes[-1] < 4, vezes
    # Atrás da frase, a água fica mais calma e mais escura, para ela ser lida.
    sem_frase = lambda onde: None
    com, sem = (_na_tela(agua.no_tempo(cena.quadro, escrever, revela - 0.4))[470:590, 90:630].astype(float)
                for agua, escrever in ((cena.agua, lambda onde: cena.frase.no_quadro(onde, revela - 0.4, fica=True)),
                                       (desenho.Agua(revela), sem_frase)))
    escuras = com.max(axis=2) < 200
    assert escuras.mean() > 0.4 and com[escuras].mean() < 0.9 * sem[escuras].mean()
    # Os azulejos são só da piscina.
    limpa = desenho.Agua(revela, azulejos=False)
    assert numpy.abs(_na_tela(limpa.no_tempo(cena.quadro, sem_frase, 0.5)).astype(float)
                     - _na_tela(desenho.Agua(revela).no_tempo(cena.quadro, sem_frase, 0.5))).mean() > 2


def test_a_palmilha_bate_no_chao_e_sai_andando_na_cor_do_produto(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_palmilha as desenho
    cena, revela = _desenho(tmp_path, "palmilha", cor=[210, 40, 60])
    calcado = cena.palmilha
    # Entre uma batida e outra, a ponta sobe; em cada uma, ele está no chão. Depois, dois passos, e ele já saiu da tela no fim.
    for bate in desenho.BATE:
        assert calcado.onde(revela + bate - 0.06)[1] > 0.5 and calcado.onde(revela + bate)[1] == 0 and calcado.onde(revela + bate)[0] == 0
    desceu = [calcado.onde(revela + t)[0] for t in (0.0, 0.2, desenho.PASSO, desenho.PASSO + desenho.PARADA, 0.9, desenho.REVELACAO)]
    assert desceu == sorted(desceu) and desceu[2] == desceu[3] == desenho.ANDA[0] and desceu[-1] == desenho.ANDA[1]
    # As batidas cabem na cena da frase mais curta.
    assert -desenho.BATE[0] + desenho.LEVANTA <= cena_da_frase.FICA + 0.05
    # A tira vai na cor do produto: a larga cobre o pé inteiro, e a em V deixa o meio livre.
    r, g, b = _no_tempo(cena, 0.3)[60:120, 300:420].reshape(-1, 3).mean(0)
    assert r > 1.8 * max(g, b)
    larga, em_v = (desenho.Palmilha(revela, (210, 40, 60), dedo) for dedo in (False, True))
    na_tela = lambda qual: _na_tela(qual.no_tempo(cena.quadro, lambda onde: None, 0.3)).astype(float)
    assert numpy.abs(na_tela(larga)[150:210, 330:390] - na_tela(em_v)[150:210, 330:390]).mean() > 15
    # Na palmilha clara e na sem cor, a frase vai no ouro fundo; na escura, no dourado de sempre.
    assert desenho.claro(None) and desenho.claro((240, 236, 226)) and not desenho.claro((30, 34, 60))


@SEM_FFMPEG
def test_a_gota_as_batidas_da_palmilha_e_o_vento_soam_na_hora_deles():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_palmilha as desenho

    def forca_de(cena, filtro):
        nome, comeca, _volume = cena_da_frase.SONS[cena]
        cru = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), "-af", filtro, "-ac",
                              "1", "-ar", "44100", "-f", "s16le", "-"], capture_output=True)
        som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
        return lambda de, dura: float(numpy.sqrt((som[int((comeca + de) * 44100):int((comeca + de + dura) * 44100)] ** 2).mean()))
    pe = forca_de("palmilha", "lowpass=f=420")
    for bate in (*desenho.BATE, desenho.PASSO):
        assert pe(bate, 0.05) > 6 * pe(max(bate - 0.08, -cena_da_frase.SONS["palmilha"][1]), 0.02), bate
    gota = forca_de("agua", "anull")
    assert gota(0.0, 0.12) > 2 * gota(-0.30, 0.20) and gota(0.0, 0.12) > 2 * gota(0.90, 0.2)
    # No ventilador, o clique, o motor que cresce até a revelação e a rajada, a parte mais forte, com as letras voando.
    import desenho_do_ventilador
    vento, liga = forca_de("ventilador", "anull"), desenho_do_ventilador.LIGA
    assert vento(liga - 0.02, 0.05) > 1.5 * vento(liga + 0.08, 0.08)
    sobe = [vento(t, 0.1) for t in (-0.50, -0.30, -0.10, 0.10)]
    assert sobe == sorted(sobe) and vento(0.15, 0.3) > 3 * vento(0.95, 0.2)
    # Na gaveta, a madeira corre enquanto ela anda, e a batida macia é a hora em que ela para.
    import desenho_da_gaveta
    corre, para = forca_de("gaveta", "anull"), desenho_da_gaveta.PARA * desenho_da_gaveta.REVELACAO
    grave = forca_de("gaveta", "lowpass=f=160")
    assert corre(0.20, 0.3) > 4 * corre(para - 0.14, 0.06) and grave(para - 0.05, 0.08) > 3 * grave(para - 0.16, 0.08)
    # Na geladeira, a borracha desgruda antes, a parte mais forte, e a porta corre depois.
    import desenho_da_geladeira
    porta = forca_de("geladeira", "anull")
    assert porta(-desenho_da_geladeira.ANTES, 0.10) > 3 * porta(-0.03, 0.05) and porta(0.20, 0.2) > 2 * porta(1.0, 0.2)
    # No climatizador, o bipe do botão e o vento, que cresce com a câmera e some quando ela passa.
    import desenho_do_climatizador
    sopra, liga = forca_de("climatizador", "anull"), desenho_do_climatizador.LIGA
    assert sopra(liga, 0.08) > 3 * sopra(liga - 0.07, 0.05)
    assert sopra(0.35, 0.3) > 3 * sopra(-0.20, 0.1) and sopra(0.35, 0.3) > 3 * sopra(1.08, 0.05)
    # Na tábua, uma batida por rodela e a raspada da faca, que acaba quando ela sai.
    import desenho_da_tabua
    raspa, cai = forca_de("tabua", "anull"), desenho_da_tabua.CAI + 0.86 * desenho_da_tabua.QUEDA
    assert all(raspa(cai + desenho_da_tabua.CADA * k, 0.02) > 1.5 * raspa(cai + desenho_da_tabua.CADA * k - 0.018, 0.012) for k in (0, 1, 2))
    assert raspa(0.25, 0.3) > 4 * raspa(-0.16, 0.05) and raspa(0.25, 0.3) > 6 * raspa(0.98, 0.04)


def test_o_ventilador_so_liga_no_que_faz_vento_com_pas_e_grade(banco):
    """O ventilador (01/01/2027): no de mesa, no de coluna e no de mão; nunca no que só vem com ele nem na peça dele."""
    for nome in ("Ventilador de Mesa Turbo 40cm 6 Pás", "Mini Ventilador Portátil USB com Suporte Celular", "Kit 2 Ventiladores de Parede",
                 "Circulador de Ar 30cm Preto", "Ventilador de Coluna Motor Potente", "Novo Mini Ventilador Turbo"):
        assert cena_da_frase.de_vento(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "ventilador", nome
    for nome in ("Ventilador de Teto com Luminária", "Cooler Ventilador para Notebook", "Hélice para Ventilador 40cm", "Capa de Ventilador",
                 "Suporte de Parede para Ventilador", "Lampião Lanterna com Ventilador", "Boné com Mini Ventilador", "Secador de Cabelo",
                 "Climatizador de Ar 45 Litros", "Mini Climatizador de Ar Ventilador Umidificador", "Panela"):
        assert not cena_da_frase.de_vento(nome, "Olha isso"), nome
    # No próprio ventilador, ele vem antes das outras que a IA deu, e nunca em dois vídeos seguidos.
    textos = {"cenas": ["luz", "foco"], "gancho": SEM_BUSCA, "por_cima": []}
    for nome, vem in (("Mini Ventilador de Mão", ["ventilador", "luz", "ventilador", "foco"]), ("Panela", ["luz", "foco", "luz", "foco"])):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert [cena_da_frase.escolher(textos, nome) for _ in range(4)] == vem, nome
    assert "ventilador" in cena_da_frase.TAPAM_TUDO and '\"ventilador\"' in edicao_video.prompt_dos_textos("Ventilador")


def test_o_ventilador_liga_leva_as_letras_e_a_camera_passa_pela_grade(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_ventilador as desenho
    cena, revela = _desenho(tmp_path, "ventilador", cor=[40, 90, 210])
    dele, inteira = cena.ventilador, _no_tempo(cena, 99).astype(float)
    # Parado até o clique; depois, as pás andam cada vez mais, e a ponta delas borra.
    parado, antes = dele._giro(revela + desenho.LIGA - 0.05), dele._giro(revela + desenho.LIGA)
    assert parado == antes and parado[1] == 0
    andou = [dele._giro(revela + t) for t in (-0.5, -0.3, -0.1, 0.1)]
    passos = [b[0] - a[0] for a, b in zip([parado] + andou, andou)]
    assert passos == sorted(passos) and passos[0] > 0 and [arco for _giro, arco in andou] == sorted(arco for _giro, arco in andou)
    # O clique cabe na cena da frase mais curta, com a frase já inteira na tela.
    assert -desenho.LIGA < cena_da_frase.FICA - 0.6
    # As pás vão na cor do produto.
    pas = _no_tempo(cena, 0.3)[500:1000, 60:660].reshape(-1, 3).astype(int)
    azuis = (pas[:, 2] > pas[:, 0] + 50) & (pas[:, 2] > 90)
    assert azuis.mean() > 0.12
    # O vento leva uma letra de cada vez, e cada uma está na tela de quem olha, maior e em outro lugar, antes de sumir.
    _cor, _tapa, _sossego, letras = dele._a_folha(lambda onde: cena.frase.no_quadro(onde, revela, fica=True), True)
    assert len(letras) >= len(FRASE.replace(" ", "")) * 0.6
    # O vídeo aparece por trás da grade, e no fim ele é o quadro inteiro.
    longe = [numpy.abs(_no_tempo(cena, revela + parte * desenho.REVELACAO).astype(float) - inteira).mean() for parte in (0.0, 0.3, 0.6, 0.97)]
    assert longe == sorted(longe, reverse=True) and longe[-1] < 4, longe


def test_a_gaveta_so_se_abre_no_que_guarda_em_gaveta(banco):
    """A gaveta (01/01/2027): no organizador, na colmeia, no porta-talher, no gaveteiro e na cômoda; nunca na peça dela nem na da geladeira."""
    for nome in ("Organizador De Gaveta 32x32x10cm 24 Divisórias Peças Íntimas", "Kit 3 Colmeias Organizadoras Guarda Roupa",
                 "Porta Talheres Extensível 5 Divisórias", "Gaveteiro Plástico 4 Gavetas com Rodízios", "Criado-Mudo Retrô 2 Portas",
                 "Cômoda 8 Gavetas com Corrediça Telescópica", "Organizador de Mesa 3 Gavetas"):
        assert cena_da_frase.de_gaveta(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "gaveta", nome
    for nome in ("Kit 10 Puxadores para Gaveta Preto", "Corrediça Telescópica para Gaveta 45cm", "Trava de Segurança para Gavetas e Armários",
                 "Papel Adesivo para Gaveta", "Organizador de Geladeira com Gaveta", "Necessaire Organizador Mala Viagem Gaveta",
                 "Organizador de Banheiro 2 Cestos", "Colmeia para Climatizador", "Guarda-chuva", "Panela"):
        assert not cena_da_frase.de_gaveta(nome, "Olha isso"), nome
    # Na própria cômoda, ela vem antes das outras que a IA deu, e nunca em dois vídeos seguidos.
    textos = {"cenas": ["luz", "foco"], "gancho": SEM_BUSCA, "por_cima": []}
    for nome, vem in (("Cômoda 5 Gavetas", ["gaveta", "luz", "gaveta", "foco"]), ("Panela", ["luz", "foco", "luz", "foco"])):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert [cena_da_frase.escolher(textos, nome) for _ in range(4)] == vem, nome
    assert "gaveta" in cena_da_frase.TAPAM_TUDO and '\"gaveta\"' in edicao_video.prompt_dos_textos("Organizador de gaveta")


def test_a_gaveta_se_abre_e_o_video_esta_dentro_dela(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_gaveta as desenho
    import desenho_em_planos
    cena, revela = _desenho(tmp_path, "gaveta", cor=[40, 150, 130])
    dela, inteira = cena.gaveta, _no_tempo(cena, 99).astype(float)
    # Fechada até quase a revelação; depois, ela só sai, e a câmera só sobe.
    assert numpy.abs(_no_tempo(cena, revela - 0.5) - _no_tempo(cena, revela - desenho.ANTES - 0.02)).mean() < 1.5
    andou = [dela._andou(revela + parte * desenho.REVELACAO) for parte in (0.0, 0.2, 0.4, 0.6, desenho.PARA, 1.0)]
    assert andou == sorted(andou) and andou[-1][0] == andou[-2][0] == 1 and andou[-1][1] == 1
    # De cima, o fundo dela é a tela inteira: o vídeo chega ao lugar dele sem um pulo.
    canto = desenho_em_planos.na_camera((-dela.meio_de_dentro, dela.fundo, dela.sai - desenho.GROSSA - dela.comprida), dela._a_camera(1.0))
    assert abs(desenho.MEIO_X + desenho.FOCO * canto[0] / canto[2]) < 1 and abs(desenho.MEIO_Y + desenho.FOCO * canto[1] / canto[2]) < 1
    longe = [numpy.abs(_no_tempo(cena, revela + parte * desenho.REVELACAO).astype(float) - inteira).mean() for parte in (0.0, 0.7, 0.9, 0.995)]
    assert longe == sorted(longe, reverse=True) and longe[-1] < 4, longe
    # O forro dos lados vai na cor do produto, e no produto branco ele é de linho.
    assert desenho.forro([40, 150, 130])[1] > desenho.forro([40, 150, 130])[0] + 60 and desenho.forro([250, 250, 250]) == desenho.FORRO


def test_a_geladeira_so_se_abre_no_que_vai_nela(banco):
    """A geladeira (01/01/2027): no pote, na marmita, na garrafa e no organizador dela; nunca na bolsa térmica nem no climatizador."""
    for nome in ("Kit 10 Marmitas Potes 800ml com Travas", "Kit Potes Herméticos", "Cesto Organizador de Geladeira com Gaveta",
                 "Forma de Gelo com Tampa", "Porta Ovos 24", "Mini Geladeira Portátil 4L"):
        assert cena_da_frase.de_geladeira(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "geladeira", nome
    # Na garrafa de água, a da água vem antes pelas palavras, e a da geladeira, quando a IA a escolhe.
    for nome in ("Garrafa de Água 1 Litro com Canudo", "Squeeze Academia 700ml", "Jarra de Vidro com Tampa 1,5L"):
        assert cena_da_frase.de_geladeira(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "agua", nome
    assert cena_da_frase.de_geladeira("Garrafão Térmico 5 Litros Água Gelada Suco Café", "Olha isso")
    for nome in ("Bolsa Térmica Marmita", "Mochila Térmica Bag Freezer", "Caixa Térmica Cooler 12L Porta Latas", "Abridor de Garrafas",
                 "Garrafa Térmica para Café", "Climatizador de Ar Frio Refrigerador", "Ímã de Geladeira Decorativo", "Borracha para Geladeira",
                 "Pote de Ração", "Kit Mochila Lancheira Garrafa", "Panela"):
        assert not cena_da_frase.de_geladeira(nome, "Olha isso"), nome
    # Na própria geladeira, ela vem antes das outras que a IA deu, e nunca em dois vídeos seguidos.
    textos = {"cenas": ["luz", "foco"], "gancho": SEM_BUSCA, "por_cima": []}
    for nome, vem in (("Mini Geladeira Portátil", ["geladeira", "luz", "geladeira", "foco"]), ("Panela", ["luz", "foco", "luz", "foco"])):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert [cena_da_frase.escolher(textos, nome) for _ in range(4)] == vem, nome
    assert "geladeira" in cena_da_frase.TAPAM_TUDO and '\"geladeira\"' in edicao_video.prompt_dos_textos("Marmita")


def test_o_climatizador_so_liga_no_que_refresca_por_aletas(banco):
    """O climatizador (01/01/2027): nele, no ar-condicionado e no miniventilador com água; nunca na peça dele nem no ventilador."""
    for nome in ("Climatizador de Ar Portátil 16 Litros 127V", "Ar Condicionado Split 9000 BTUs Frio 220V", "MINI Refrigerador De Ar Umidificador",
                 "Mini Ventilador Climatizador Ar Condicionado Portátil USB", "GRANDE Ar Condicionado Climatizador Umidificador Mesa",
                 "Ventilador De Ar Portátil Para Escritório Umidificador Com Led e Reservatório De Água",
                 "Climatizador de Ar com Controle Remoto", "Climatizador Industrial 80 Litros Motor 250W"):
        assert cena_da_frase.de_clima(nome, "Olha isso") and not cena_da_frase.de_vento(nome, "Olha isso"), nome
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == cena_da_frase.a_do_produto(nome, "Olha isso") == "climatizador", nome
    for nome in ("Bomba de Água para Climatizador 18 Watts", "Placa Evaporativa Colmeia De Climatizador 16 Litros", "Capa para Ar Condicionado",
                 "Controle Universal para Ar Condicionado", "Climatizador de Ar Automotivo Teto Caminhão", "Limpa Ar Condicionado Spray",
                 "Mini Ventilador Portátil USB", "Ventilador de Coluna 40cm", "Umidificador de Ar Difusor", "Caixa Térmica 20 Litros Resfriamento 24h"):
        assert not cena_da_frase.de_clima(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") != "climatizador", nome
    # Sem o tanque de água, só o ar-condicionado que não diz ser climatizador.
    assert cena_da_frase.so_de_ar("Ar Condicionado Split 9000 BTUs") and not cena_da_frase.so_de_ar("Climatizador de Ar 16 Litros")
    assert not cena_da_frase.so_de_ar("Mini Ar Condicionado Ventilador Umidificador")
    textos = {"cenas": ["luz", "foco"], "gancho": SEM_BUSCA, "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Climatizador de Ar 16 Litros") for _ in range(4)] == ["climatizador", "luz", "climatizador", "foco"]
    assert "climatizador" in cena_da_frase.TAPAM_TUDO and '\"climatizador\"' in edicao_video.prompt_dos_textos("Climatizador de Ar")


def test_a_tabua_so_vai_no_que_corta_ou_cozinha(banco):
    """A tábua (01/01/2027): na faca, na tábua, no fatiador, no processador, na panela; nunca na de passar, na faca de mato nem no computador."""
    for nome in ("Fatiador de Legumes com Lâmina Inox", "Mini Processador de Alho Elétrico", "Liquidificador 1200W", "Air Fryer 4L Antiaderente",
                 "Ralador de Queijo Manual", "Cortador de Legumes 14 em 1", "Frigideira Antiaderente 24cm", "Pipoqueira de Micro-ondas",
                 "Jogo de Facas 6 Peças Inox", "Tábua de Corte Bambu Grande"):
        assert cena_da_frase.de_cozinhar(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") == "tabua", nome
    for nome in ("Tábua de Passar Roupa", "Faca Tática Militar", "Ralador para os Pés", "Processador Intel i5", "Mixer de Som 4 Canais",
                 "Cortador de Unhas", "Cortador de Plástico Filme", "Kit Comidinha de Cortar Brinquedo", "Escorredor de Louça"):
        assert not cena_da_frase.de_cozinhar(nome, "Olha isso") and cena_da_frase.pelas_palavras(nome, "Olha isso") != "tabua", nome
    # Na faca e na tábua, ela é o próprio produto e vem antes; no resto da cozinha, ela se reveza com os azulejos.
    textos = {"cenas": ["luz", "foco"], "gancho": SEM_BUSCA, "por_cima": []}
    assert [cena_da_frase.escolher(textos, "Tábua de Corte Bambu") for _ in range(4)] == ["tabua", "luz", "tabua", "foco"]
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert {cena_da_frase.escolher({"gancho": "Olha isso"}, "Ralador de Queijo") for _ in range(4)} == {"tabua", "azulejo"}
    assert "tabua" in cena_da_frase.TAPAM_TUDO and '\"tabua\"' in edicao_video.prompt_dos_textos("Ralador de Queijo")


def test_os_legumes_caem_em_volta_da_frase_e_a_faca_os_empurra_para_fora(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_tabua as desenho
    cena, revela = _desenho(tmp_path, "tabua", cor=[40, 90, 200])
    inteira = _no_tempo(cena, 99).astype(float)
    # Nenhuma rodela cai em cima da frase nem da seta vermelha do app (edicao_video), e todas já caíram antes de a faca chegar.
    for nome, x, y, raio, _giro in desenho.RODELAS:
        for x0, y0, x1, y1 in ((110, 420, 610, 700), (62, 690, 232, 826)):
            perto = (min(max(x, x0), x1), min(max(y, y0), y1))
            assert numpy.hypot(x - perto[0], y - perto[1]) >= raio - 6, nome
    assert desenho.CAI + desenho.CADA * (len(desenho.RODELAS) - 1) + desenho.QUEDA < -desenho.ANTES
    vermelho = lambda t: int(((q := _no_tempo(cena, t).astype(int))[..., 0] - q[..., 2] > 110).sum())
    caindo = [vermelho(revela + t) for t in (-1.37, -1.0, -0.7, -0.2)]
    assert caindo == sorted(caindo) and caindo[-1] > 3 * max(1, caindo[0]) + 2000, caindo
    # A faca só desce, e, atrás dela, o vídeo já é o inteiro; na frente, ainda a tábua.
    desce = [desenho.faca_em(t) for t in (-desenho.ANTES, 0.1, 0.3, 0.5, 0.7, desenho.REVELACAO)]
    assert desce == sorted(desce) and desce[0] < -60 and desce[-1] > 1280 + 60
    dela, onde = cena.tabua, desenho.faca_em(0.42)
    quadro = _na_tela(dela.no_tempo(cena.quadro, lambda tela: None, revela + 0.42)).astype(float)
    atras, na_frente = slice(0, int(onde) - 110), slice(int(onde) + 260, 1280)
    assert numpy.abs(quadro[atras] - inteira[atras]).mean() < 1 and numpy.abs(quadro[na_frente] - inteira[na_frente]).mean() > 40
    # O pano vai na cor do produto; no branco, no preto e no sem cor, no vermelho de cantina.
    assert desenho.do_pano([40, 90, 200])[2] == 176 and desenho.do_pano([240, 240, 240]) == desenho.do_pano(None) == desenho.SEM_COR


def test_as_aletas_viram_de_cima_para_baixo_e_a_camera_passa_entre_elas(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_climatizador as desenho
    cena, revela = _desenho(tmp_path, "climatizador", cor=[40, 90, 200])
    inteira = _no_tempo(cena, 99).astype(float)
    # Cada uma começa depois da de cima, e todas acabam abertas antes de a câmera passar.
    for desde in (0.0, 0.1, 0.2):
        viradas = [desenho.virou(k, desde) for k in range(desenho.ALETAS)]
        assert viradas == sorted(viradas, reverse=True) and viradas[0] > viradas[-1], desde
    assert desenho.virou(desenho.ALETAS - 1, 0.6 * desenho.REVELACAO) == 1 and desenho.virou(0, desenho.VIRA) == 0
    # O botão e as luzes acendem um a um, antes de elas virarem.
    painel = lambda t: float(_no_tempo(cena, t)[desenho.PAINEL[1]:desenho.PAINEL[3], 420:650, 2].astype(float).max())
    aceso = lambda t, x: float(_no_tempo(cena, t)[200:236, x - 8:x + 8].astype(float).mean())
    liga = revela + desenho.LIGA
    assert all(aceso(liga + 0.30 + desenho.LUZ * k, 540 + 36 * k) > 1.5 * aceso(liga, 540 + 36 * k) for k in range(3)) and painel(liga + 0.5) > 200
    # A frase sai com as aletas, antes de elas passarem gigantes pela câmera, e o vídeo aparece cada vez mais.
    longe = [numpy.abs(_no_tempo(cena, revela + parte * desenho.REVELACAO).astype(float) - inteira).mean() for parte in (0.0, 0.4, 0.7, 0.995)]
    assert longe == sorted(longe, reverse=True) and longe[-1] < 12, longe
    # O plástico vai claro, na cor do produto; no produto branco ou preto, branco. Sem água, não há a janela azul dela.
    assert min(desenho.plastico([40, 90, 200])) > 60 and desenho.plastico([30, 30, 30]) == desenho.plastico(None) == desenho.BRANCO
    com, sem = (desenho.Climatizador(1.5, None, agua).corpo[round(1200 * desenho.E), round(360 * desenho.E)].astype(float) for agua in (True, False))
    assert com[2] - com[0] > 60 and abs(sem[2] - sem[0]) < 12


def test_a_porta_da_geladeira_se_abre_para_quem_olha_e_o_video_esta_la_dentro(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_geladeira as desenho
    import desenho_em_planos
    cena, revela = _desenho(tmp_path, "geladeira", cor=[40, 150, 130])
    dela, inteira = cena.geladeira, _no_tempo(cena, 99).astype(float)
    # A borracha segura; ela desgruda com um tranco, e a porta só abre, até passar da beirada da tela.
    graus = [desenho.abriu(t) for t in (-desenho.ANTES, -0.06, 0.1, 0.3, 0.5, desenho.ABRE_ATE * desenho.REVELACAO)]
    assert graus[0] == 0 and abs(graus[1] - desenho.DESCOLA) < 0.01 and graus == sorted(graus) and abs(graus[-1] - desenho.ABERTA) < 0.01
    # Ela abre para fora: a beirada do puxador cresce na tela.
    alta = lambda t: int((_no_tempo(cena, t)[:, 600:640].astype(float).std(axis=1) > 0).sum())
    assert numpy.abs(_no_tempo(cena, revela - 0.5) - _no_tempo(cena, revela - desenho.ANTES - 0.02)).mean() < 1.5 and alta(revela) > 0
    # Lá dentro, no fim, o fundo é a tela inteira: o vídeo chega ao lugar dele sem um pulo.
    camera = dela._a_camera(revela + desenho.REVELACAO)
    canto = desenho_em_planos.na_camera((-dela.meia, dela.teto, -desenho.FUNDURA), camera)
    assert abs(desenho.MEIO_X + desenho.FOCO * canto[0] / canto[2]) < 1 and abs(desenho.MEIO_Y + desenho.FOCO * canto[1] / canto[2]) < 1
    longe = [numpy.abs(_no_tempo(cena, revela + parte * desenho.REVELACAO).astype(float) - inteira).mean() for parte in (0.0, 0.5, 0.8, 0.995)]
    assert longe == sorted(longe, reverse=True) and longe[-1] < 4, longe
    # O esmalte vai na cor do produto, escuro o bastante para o dourado; no produto branco, o azul.
    assert max(desenho.esmalte([40, 250, 130])) <= desenho.FUNDO_DA_COR + 1 and desenho.esmalte([250, 250, 250]) == desenho.ESMALTE


def test_a_mao_limpa_o_vidro_de_cima_para_baixo(tmp_path):
    pytest.importorskip("cv2")
    import desenho_do_vapor as desenho
    cena, revela = _desenho(tmp_path, "vapor")
    parte = {"alto": slice(200, 330), "meio": slice(660, 760), "pe": slice(1050, 1200)}
    # As listras da parede do quadro: no vidro embaçado, elas somem.
    listras = lambda t, onde: float(_no_tempo(cena, t)[parte[onde], 540:630].mean(axis=(1, 2)).std())
    assert all(listras(revela - 0.05, onde) < 0.3 * listras(99, onde) for onde in parte)
    # Cada passada limpa uma faixa: a 1ª, o alto; a 2ª, o meio; e a 3ª, o pé.
    uma, duas = revela + desenho.PASSADA, revela + 2 * desenho.PASSADA + 0.02
    assert listras(uma, "alto") > 0.8 * listras(99, "alto") and listras(uma, "pe") < 0.3 * listras(99, "pe")
    assert listras(duas, "meio") > 0.8 * listras(99, "meio")
    assert listras(revela + desenho.REVELACAO - 0.03, "pe") > 0.8 * listras(99, "pe")


def test_o_laco_encolhe_o_no_cede_e_as_pontas_fogem(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_cadarco as desenho
    cena, revela = _desenho(tmp_path, "cadarco")
    laco = lambda t: cena.cadarco._laco(t)[..., 3] > 0.9
    colunas = lambda t: numpy.flatnonzero(laco(t)[:260].any(axis=0) & ~laco(t)[330:].any(axis=0))
    amarrado, puxado = laco(0.5).sum(), laco(revela + desenho.PUXA - 0.03).sum()
    assert amarrado > 1.15 * puxado > 0, "as voltas encolhem"
    # O nó cede: as duas metades se afastam do meio até sair da tela, e o vídeo já está claro.
    no_meio = lambda t: laco(t)[:, desenho.NO[0] - 40:desenho.NO[0] + 40].sum()
    assert no_meio(revela + desenho.PUXA - 0.03) > 3000 and no_meio(revela + desenho.PUXA + 0.25) == 0
    assert laco(revela + desenho.PUXA + desenho.FOGE - 0.01).sum() < 0.12 * amarrado and len(colunas(0.5))
    escuro, claro = (_no_tempo(cena, t)[1050:1200, 90:630].mean() for t in (revela + 0.2, revela + desenho.PUXA + 0.34))
    assert escuro < 0.3 * claro
    # O laço fica embaixo da frase mais comprida, e as pontas dele não passam pela seta vermelha (de 65 a 228 e de 651 a 783).
    alto = numpy.flatnonzero(laco(0.5).any(axis=1))[0] + desenho.FAIXA[0]
    for frase in (FRASE, "Achei na Shopee o tênis que não precisa amarrar", "Eu: meu tênis sempre desamarra no meio da rua"):
        outra, _revela = _desenho(tmp_path, "cadarco", frase=cena_da_frase.partes_da_frase(frase))
        assert outra.frase.ate * desenho.E <= alto + 6, (frase, outra.frase.ate)
    embaixo = laco(0.5)[round(690 * desenho.E) - desenho.FAIXA[0]:round(783 * desenho.E) - desenho.FAIXA[0], :round(228 * desenho.E)]
    assert not embaixo.any()


def test_o_paleto_se_desabotoa_e_as_abas_saem_da_tela(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_cena
    import desenho_do_paleto as desenho
    cena, revela = _desenho(tmp_path, "paleto", cor=[60, 70, 120])
    no_fim = _no_tempo(cena, 99)
    longe = lambda t, colunas: float(numpy.abs(_no_tempo(cena, t) - no_fim)[1000:1200, colunas].mean())
    inteira, meio = slice(20, 700), slice(350, 410)
    assert longe(revela - 0.05, inteira) > 60 and longe(revela + desenho.DESABOTOA * desenho.REVELACAO, meio) > 60
    abrindo = revela + 0.44 * desenho.REVELACAO
    assert longe(abrindo, meio) < 0.4 * longe(revela - 0.05, meio) and longe(abrindo, inteira) > 1.5 * longe(abrindo, meio)
    assert longe(revela + 0.99 * desenho.REVELACAO, inteira) < 6
    # O pano na cor do produto, sem ficar preto nem branco demais, e o forro que não some nele.
    assert desenho.tom_do_tecido((10, 10, 12)).max() >= desenho.CLARIDADE[0] and desenho.tom_do_tecido((255, 255, 255)).max() <= 216
    assert tuple(desenho.tom_do_forro(desenho.tom_do_tecido((40, 60, 140)))) == desenho.FORRO_NO_AZUL
    assert tuple(desenho.tom_do_forro(desenho.tom_do_tecido(None))) in (desenho.FORRO, desenho.FORRO_NO_AZUL)
    # A frase mais comprida cabe dentro da gola, que vai fechando até o botão.
    for frase in (FRASE, "Achei na Shopee o terno que me salvou no casamento", "Eu: nunca sei que roupa usar no casamento"):
        outra, _revela = _desenho(tmp_path, "paleto", frase=cena_da_frase.partes_da_frase(frase))
        for parte, imagem, _x, alto, _atraso in outra.frase.partes:
            letras = desenho_da_cena.Image.fromarray(imagem[..., 3]).point(lambda a: 255 * (a > 200)).getbbox()
            meia, pe = (letras[2] - letras[0]) / 2, alto + letras[3]
            assert meia <= float(desenho._gola(numpy.float64(pe))) + 10, (frase, parte, meia, pe)


def test_a_caixa_se_abre_no_papel_de_seda_e_ele_se_afasta(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_seda as desenho
    cena, revela = _desenho(tmp_path, "seda", cor=[160, 40, 60])
    no_fim = _no_tempo(cena, 99)
    no_meio = lambda t: _no_tempo(cena, t)[560:900, 250:470]
    papel = no_meio(revela + desenho.PAPEL[0])
    assert papel.mean() > 160 and (papel.max(axis=2) - papel.min(axis=2)).mean() < 40, "o papel claro, sem cor"
    assert no_meio(revela - 0.05).mean() < 90
    sai = lambda parte: revela + desenho.PAPEL[0] + parte * desenho.PAPEL[1]
    longe = [float(numpy.abs(_no_tempo(cena, sai(parte)) - no_fim).mean()) for parte in (0.0, 0.5, 0.8, 0.99)]
    assert all(a > b for a, b in zip(longe, longe[1:])) and longe[-1] < 4, longe
    # Parado, o papel por cima do vídeo sai de uma conta só, igual à inteira.
    quadro = cena.quadro
    uma_vez, inteira = cena.seda.no_tempo(quadro, revela), cena.seda._por_cima(quadro.astype(numpy.float32), 0.0)
    assert numpy.abs(uma_vez - inteira).max() < 0.6


def test_a_lamina_corta_o_plastico_junto_com_a_frase(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_plastico as desenho
    cena, revela = _desenho(tmp_path, "plastico")
    no_fim = _no_tempo(cena, 99)
    longe = lambda t: numpy.abs(_no_tempo(cena, t) - no_fim).mean(axis=2)
    # A luz da lâmina corre da esquerda, embaixo, para a direita, em cima, em cima da linha do corte.
    antes = _no_tempo(cena, revela - 0.01).min(axis=2) < 150
    aceso = lambda t: numpy.argwhere((_no_tempo(cena, t).min(axis=2) > 225) & antes)
    (x0, y0), (x1, y1) = desenho.LINHA
    onde = [aceso(revela + desenho.CORTA * parte).mean(axis=0) * desenho.E for parte in (0.25, 0.5)]
    assert onde[0][1] < onde[1][1] and all(abs(y - (y0 + (y1 - y0) * (x - x0) / (x1 - x0))) < 60 for y, x in onde), onde
    # Depois dela, o vídeo aparece na fresta da diagonal, os dois cantos ainda têm o plástico, e no fim não sobra nada.
    depois = longe(revela + desenho.CORTA + 0.12)
    assert depois[560:640, 330:390].mean() < 14 and depois[20:120, 20:200].mean() > 30 and depois[1160:1260, 520:700].mean() > 30
    assert longe(revela + 0.99 * desenho.REVELACAO).mean() < 4


def test_o_farol_e_o_da_moto_ou_o_do_carro_pelo_nome_do_produto(monkeypatch, banco, tmp_path):
    """Pedido do Rafael (27/12/2026, 16h58): as aberturas que já existem nos vídeos do Claude e as novas, no robô."""
    assert cena_da_frase.pelas_palavras("Suporte Veicular de Celular", "Olha isso") == "farois"
    assert cena_da_frase.pelas_palavras("Luva para Moto", "Olha isso") == "viseira"
    # O próprio farol: ela vem antes das outras que a IA deu.
    db.salvar_config(cena_da_frase.CHAVE, {})
    assert cena_da_frase.escolher({"cenas": ["luz", "corte"], "gancho": FRASE, "por_cima": []}, "Farol de Milha LED") == "farois"
    planos = []
    monkeypatch.setattr(cena_da_frase, "quadro_serve", lambda png: True)
    monkeypatch.setattr(cena_da_frase, "desenhar", lambda plano, video: planos.append(plano) or "")
    monkeypatch.setattr(cena_da_frase, "fazer_o_som", lambda *a, **k: True)
    for nome in ("Suporte Veicular", "Suporte de Celular para Moto e Carro", "Farol de Bike"):
        assert cena_da_frase.fazer(b"png", FRASE, "farois", str(tmp_path), nome=nome)["cena"] == "farois"
    assert [plano.get("carro") for plano in planos] == [True, None, None]


@pytest.mark.parametrize("carro", [False, True])
def test_o_farol_acende_e_a_luz_dele_vira_o_video(tmp_path, carro):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_farol as desenho
    cena, revela = _desenho(tmp_path, "farois", carro=carro)
    (x, y), dura = (round(medida) for medida in desenho.CENTRO), desenho.REVELACAO

    def no_vidro(quadro, dy=0, lado=8):
        return float(quadro[y + dy - lado:y + dy + lado, x - lado:x + lado].mean())
    apagado, fraco = _no_tempo(cena, revela - 0.6), _no_tempo(cena, revela - 0.1)
    # Apagado, com a frase em cima dele; a lanterninha acende antes, só embaixo, e o farol fica para a hora da revelação.
    assert no_vidro(apagado) < 60 and cena.frase.ate < y - desenho.ARO - 14
    assert no_vidro(fraco, 48, 4) > 150 > 3 * no_vidro(apagado, 48, 4) and no_vidro(fraco, -40) < 90
    ligado = _no_tempo(cena, revela + 0.12)
    assert no_vidro(ligado) > 245 and no_vidro(ligado, 66) > 240
    # O clarão é do tamanho do farol: quase nada da tela fica branco, e ela não pisca (uma subida só de luz).
    assert (ligado.min(2) > 225).mean() < 0.06
    luz = [float(_no_tempo(cena, revela + parte * dura).mean()) for parte in (0.0, 0.13, 0.3, 0.45, 0.6, 0.8, 1.0)]
    assert max(luz) < 1.25 * max(luz[-1], luz[1]) and all(depois > 0.9 * antes for antes, depois in zip(luz[1:5], luz[2:5]))
    # O vídeo sai de dentro dele para os cantos, e no fim só ele fica.
    no_fim = _no_tempo(cena, revela + dura).astype(int)
    meio = numpy.abs(_no_tempo(cena, revela + 0.55 * dura).astype(int) - no_fim)
    assert meio[y - 40:y + 40, x - 40:x + 40].mean() < 0.6 * meio[:80, :80].mean()
    assert numpy.abs(_no_tempo(cena, revela + 0.999 * dura).astype(int) - no_fim).mean() < 3


def test_no_teclado_a_frase_e_digitada_e_no_mouse_tambem(banco):
    """O produto que já é a abertura: ela vem antes das outras que a IA deu (28/12/2026, o vídeo do kit de teclado do Claude)."""
    textos = {"cenas": ["luz", "caixa"], "gancho": FRASE, "por_cima": []}
    assert cena_da_frase.escolher(textos, "Kit Teclado e Mouse Gamer RGB") == "teclado"
    assert cena_da_frase.pelas_palavras("Mouse Gamer", "Olha isso") == "teclado"
    assert cena_da_frase.pelas_palavras("Mochila para Notebook", "Olha isso") == "ziper"
    assert cena_da_frase.pelas_palavras("Fechadura Digital com Teclado Numérico", "Olha isso") == "porta"


def test_cada_letra_digitada_tem_a_hora_dela_e_a_cena_o_tempo_delas():
    for frase in (FRASE, DUAS_FALAS, "O teclado", "POV: você montou o seu cantinho gamer sem gastar",
                  "Eu: nunca acho nada nesta gaveta tão bagunçada"):
        partes = cena_da_frase.partes_da_frase(frase)
        antes, revela = cena_da_frase.teclas_da_frase(partes), cena_da_frase.tempos(frase, "teclado")[0]
        assert len(antes) == sum(map(len, [*partes["linhas"], partes["forte"], partes.get("resposta", "")]))
        assert antes == sorted(antes, reverse=True) and antes[-1] == cena_da_frase.PAUSA
        # A 1ª letra logo que a cena começa, e a mais comprida sem passar muito do tempo das outras cenas.
        assert revela - antes[0] >= cena_da_frase.COMECA_A_DIGITAR - 0.001 and cena_da_frase.FICA <= revela < 2.6
        # O som começa antes da mais comprida.
        assert antes[0] < cena_da_frase.SONS["teclado"][1]


def test_a_frase_aparece_letra_por_letra_e_a_tecla_dela_acende(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_teclado as desenho
    assert [desenho._sem_acento(letra) for letra in "ãÉç3?"] == ["A", "E", "Ç", "E", ","]
    cena, revela = _desenho(tmp_path, "teclado")
    teclado = cena.teclado
    assert [tecla for _hora, tecla, _linha, _k in teclado.teclas][:4] == [letra.upper() for letra in cena.frase.digitadas[0]["texto"][:4]]
    faixas = [slice(round(linha["de"] / videos.ESCALA), round(linha["ate"] / videos.ESCALA)) for linha in teclado.digitada.linhas]
    letras = lambda quadro, n: int((quadro[faixas[n], 60:660].max(2) > 200).sum())
    comeco, meio, fim = (_no_tempo(cena, t) for t in (0.0, teclado.teclas[len(cena.frase.digitadas[0]["texto"]) // 2][0], revela - 0.05))
    # Nada escrito no começo (só o cursor, que pisca), metade da 1ª linha no meio dela, sem a seguinte, e tudo antes do Enter.
    assert letras(comeco, 0) < 160 and 160 < letras(meio, 0) < 0.8 * letras(fim, 0) and letras(meio, len(faixas) - 1) == 0
    assert letras(fim, len(faixas) - 1) > 1000

    def na_tecla(quadro, tecla):
        x0, y0, x1, y1 = teclado.lugares[tecla]
        import cv2
        x, y = cv2.perspectiveTransform(numpy.float32([[((x0 + x1) / 2, (y0 + y1) / 2)]]), teclado.jeito)[0, 0]
        x, y = round(x / videos.ESCALA), round((y + teclado.de) / videos.ESCALA)
        return float(quadro[y - 9:y + 9, x - 9:x + 9].mean())
    hora, tecla, _linha, _k = next(dela for dela in teclado.teclas if dela[1] not in " AEO")
    assert na_tecla(_no_tempo(cena, hora + 0.01), tecla) > 2 * na_tecla(comeco, tecla)
    # O teclado fica embaixo da frase e acima do cartão do produto do app.
    assert cena.frase.ate + 30 <= teclado.de / videos.ESCALA and teclado.ate / videos.ESCALA < 870


def test_a_luz_corre_do_enter_e_deixa_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_teclado as desenho
    cena, revela = _desenho(tmp_path, "teclado")
    x, y = (round(medida / videos.ESCALA) for medida in cena.teclado.do_enter)
    no_fim = _no_tempo(cena, revela + desenho.REVELACAO).astype(int)
    falta = lambda quadro, onde: float(numpy.abs(quadro[onde].astype(int) - no_fim[onde]).mean())
    perto, longe = (slice(y - 40, y + 40), slice(x - 40, x + 40)), (slice(1180, 1270), slice(20, 110))
    meio = _no_tempo(cena, revela + 0.6 * desenho.REVELACAO)
    assert falta(meio, perto) < 0.4 * falta(meio, longe)
    # Um clarão só, e o último quadro já é o do vídeo.
    luz = [float(_no_tempo(cena, revela + parte * desenho.REVELACAO).mean()) for parte in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    assert luz == sorted(luz) or max(luz) < 1.15 * luz[-1]
    assert numpy.abs(_no_tempo(cena, revela + 0.999 * desenho.REVELACAO).astype(int) - no_fim).mean() < 3


def test_na_barra_de_busca_a_frase_e_digitada_ao_lado_da_lupa(tmp_path):
    pytest.importorskip("cv2")
    import desenho_da_busca as desenho
    cena, revela = _desenho(tmp_path, "busca")
    alto, pe = (round(medida / videos.ESCALA) for medida in (cena.busca.alto, cena.busca.pe))
    do_texto = (slice(alto + 6, pe - 6), slice(desenho.DO_TEXTO - 6, desenho.DIREITA - 16))
    letras = lambda quadro: int((quadro[do_texto].max(2) > 205).sum())
    teclas = cena.busca.digitada.teclas
    comeco, meio, fim = (_no_tempo(cena, t) for t in (0.0, teclas[len(teclas) // 2][0], revela - 0.35))
    # Vazia no começo (só o cursor), meia frase no meio, e ela inteira antes de a barra se acender.
    assert letras(comeco) < 200 < letras(meio) < 0.8 * letras(fim)
    # A miúda (Achei na Shopee) fica acima da barra, e a lupa, dourada, à esquerda do texto.
    miuda = slice(round(cena.frase.de), alto - 4)
    assert (fim[miuda, 200:520].max(2) > 200).sum() > 100 and cena.frase.do_texto > alto
    lupa = fim[alto + 6:pe - 6, desenho.ESQUERDA + 24:desenho.DO_TEXTO - 8]
    assert ((lupa[..., 0] > 190) & (lupa[..., 0] - lupa[..., 2] > 50)).sum() > 120
    # A barra fica no que o app mostra e acima da seta, e o Enter a acende.
    assert desenho.ESQUERDA >= 47 and desenho.DIREITA <= 673 and pe < 690
    beira = (slice(alto - 30, alto - 8), slice(200, 520))
    assert _no_tempo(cena, revela - 0.02)[beira].mean() > fim[beira].mean() + 12


@pytest.mark.parametrize("frase", ["Achei na Shopee o cortador de filme que não embola", "Como tirar mancha do sofá sem precisar lavar",
                                   "Existe um organizador de gaveta que cabe tudo", "Achei na Shopee"])
def test_a_frase_mais_comprida_cabe_na_barra_de_busca(tmp_path, frase):
    pytest.importorskip("cv2")
    import desenho_da_busca as desenho
    cena, _revela = _desenho(tmp_path, "busca", frase=cena_da_frase.partes_da_frase(frase))
    for linha in cena.frase.digitadas:
        ate = (linha["x"] + linha["letra"].getlength(linha["texto"])) / videos.ESCALA
        assert linha["x"] / videos.ESCALA == pytest.approx(desenho.DO_TEXTO, abs=1) and ate <= desenho.DIREITA - 28, linha["texto"]


def test_a_barra_de_busca_se_abre_no_video_e_o_fundo_vai_no_tom_do_produto(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_busca as desenho
    vermelha, revela = _desenho(tmp_path, "busca", cor=[200, 40, 44])
    sem_cor, _ = _desenho(tmp_path, "busca")
    fora = (slice(700, 1250), slice(60, 660))
    r, _g, b = _no_tempo(vermelha, 0.5)[fora].mean((0, 1))
    r_sem, _g, b_sem = _no_tempo(sem_cor, 0.5)[fora].mean((0, 1))
    assert r > 1.6 * b and b_sem > 1.2 * r_sem and max(r, b_sem) < 90       # escuro, para o ouro da frase aparecer
    no_fim = _no_tempo(vermelha, revela + desenho.REVELACAO).astype(int)
    falta = lambda quadro, onde: float(numpy.abs(quadro[onde].astype(int) - no_fim[onde]).mean())
    meio, canto = (slice(470, 540), slice(260, 460)), (slice(1180, 1270), slice(20, 110))
    # A janela cresce da barra para as beiras: no meio dela já é o vídeo, e o canto ainda é o fundo.
    da_barra = _no_tempo(vermelha, revela + 0.35 * desenho.REVELACAO)
    assert falta(da_barra, canto) > 40 and falta(da_barra, canto) > 3 * falta(da_barra, meio)
    assert numpy.abs(_no_tempo(vermelha, revela + 0.999 * desenho.REVELACAO).astype(int) - no_fim).mean() < 3


def _a_conversa(tmp_path, frase=DUAS_FALAS, **mais):
    """A cena da conversa com o tempo da frase dela."""
    revela, duracao = cena_da_frase.tempos(frase, "conversa")
    return _desenho(tmp_path, "conversa", frase=cena_da_frase.partes_da_frase(frase), revela=revela, duracao=duracao, **mais)[0], revela


def test_na_conversa_o_balao_entra_a_direita_e_os_pontinhos_da_resposta_a_esquerda(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_conversa as desenho
    cena, revela = _a_conversa(tmp_path)
    conversa = cena.conversa
    x0, alto, x1, pe = (round(k / videos.ESCALA) for k in conversa.resposta)
    meu = (slice(round(cena.frase.do_texto), round(cena.frase.ate)), slice(round(cena.frase.esquerda), desenho.DIREITA - 20))
    letras = lambda quadro: int((quadro[meu].max(2) > 215).sum())
    vazia, parada, digita = (_no_tempo(cena, t) for t in (conversa.entra, revela - desenho.DIGITA - 0.02, revela - 0.30))
    # O balão de quem fala entra com a frase e fica; o da resposta, claro, só nos últimos instantes, embaixo dele e do outro lado.
    assert letras(vazia) < 50 < 2000 < letras(parada) and letras(digita) == pytest.approx(letras(parada), rel=0.05)
    da_resposta = lambda quadro: float(quadro[alto + 12:pe - 12, x0 + 14:x1 - 14].mean())
    assert da_resposta(parada) < 110 < 170 < da_resposta(digita)
    # Os três pontinhos sobem um depois do outro.
    onde = (slice(alto + 6, pe - 6), slice(x0 + 24, x1 - 24))
    outro = _no_tempo(cena, revela - 0.08)
    escuros = [(quadro[onde].max(2) < 150) for quadro in (digita, outro)]
    assert all(e.sum() > 300 for e in escuros) and (escuros[0] != escuros[1]).sum() > 60
    # Tudo no que o app mostra e acima da seta, e o texto dentro do balão.
    assert x0 >= 47 + 12 and desenho.DIREITA + 12 <= 673 and pe <= 660 and cena.frase.de - desenho.FOLGA_ALTO - 40 > 140
    for linha in cena.frase.digitadas:
        assert linha["x"] / videos.ESCALA + linha["larga"] <= desenho.DIREITA - desenho.FOLGA_DOS_LADOS + 1, linha["texto"]
    assert numpy.abs(parada.astype(int) - _no_tempo(cena, revela - desenho.DIGITA - 0.10).astype(int)).mean() < 2


@pytest.mark.parametrize("frase", ["Eu: nunca acho nada nesta gaveta tão bagunçada", "Eu: cansada",
                                   "Eu: queria um vestido longo e bem fresquinho",
                                   "Eu: preciso de um organizador que caiba embaixo da pia da cozinha"])
def test_a_frase_curta_ou_comprida_cabe_no_balao(tmp_path, frase):
    pytest.importorskip("cv2")
    import desenho_da_conversa as desenho
    cena, revela = _a_conversa(tmp_path, frase)
    assert max(linha["larga"] for linha in cena.frase.digitadas) <= desenho.LARGA_DO_TEXTO + 1
    # A seta vermelha começa a 691 px: entre os dois, um vão.
    assert cena.conversa.resposta[3] / videos.ESCALA <= 672 and cena.conversa.entra >= desenho.ENTRA_DEPOIS_DE
    assert revela - cena.conversa.entra >= desenho.ENTRA - 0.01


def test_o_balao_da_resposta_cresce_e_e_o_video(tmp_path):
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_conversa as desenho
    cena, revela = _a_conversa(tmp_path, cor=[200, 40, 44])
    r, _g, b = _no_tempo(cena, 0.5)[700:1250, 60:660].mean((0, 1))
    assert r > 1.6 * b                          # o fundo, na cor do produto
    no_fim = _no_tempo(cena, revela + desenho.REVELACAO).astype(int)
    falta = lambda quadro, onde: float(numpy.abs(quadro[onde].astype(int) - no_fim[onde]).mean())
    da_resposta, canto = (slice(580, 650), slice(90, 200)), (slice(1180, 1270), slice(600, 700))
    cresce = _no_tempo(cena, revela + 0.35 * desenho.REVELACAO)
    assert falta(cresce, canto) > 40 and falta(cresce, canto) > 3 * falta(cresce, da_resposta)
    assert numpy.abs(_no_tempo(cena, revela + 0.999 * desenho.REVELACAO).astype(int) - no_fim).mean() < 3


@SEM_FFMPEG
def test_cada_bolha_da_conversa_soa_na_hora_do_balao_dela():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_conversa as desenho
    nome, antes, _volume = cena_da_frase.SONS["conversa"]
    arquivo = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac")
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", "44100", "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int((antes + de) * 44100):int((antes + de + dura) * 44100)] ** 2).mean()))
    for quando in (-desenho.ENTRA, -desenho.DIGITA, 0.0):
        sossego = max(-antes, quando - 0.10)
        assert forca(quando + (0.05 if quando else 0.0), 0.06) > 5 * forca(sossego, quando - 0.02 - sossego), quando
    assert forca(-antes, antes - desenho.ENTRA) < 0.001


@SEM_FFMPEG
@pytest.mark.parametrize("cena, frase", [("teclado", FRASE), ("teclado", "O teclado silencioso"), ("teclado", DUAS_FALAS), ("busca", FRASE),
                                         ("busca", "Como tirar mancha do sofá sem lavar")])
def test_cada_tecla_soa_na_hora_da_letra_dela_e_nada_antes_da_primeira(tmp_path, cena, frase):
    """O som é um só para todas as frases, contado do Enter para trás: o que sobra no começo dele sai (28/12/2026)."""
    numpy = pytest.importorskip("numpy")
    antes, (revela, duracao) = cena_da_frase.teclas_da_frase(cena_da_frase.partes_da_frase(frase)), cena_da_frase.tempos(frase, cena)
    da_foto, destino, taxa = 1.5, str(tmp_path / "cena.wav"), 44100
    assert cena_da_frase.fazer_o_som(cena, da_foto + revela, da_foto + duracao, destino, None, da_foto + revela - antes[0])
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", destino, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    assert len(som) / taxa == pytest.approx(da_foto + duracao, abs=0.01)
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    primeira = da_foto + revela - antes[0]
    assert forca(0.0, primeira - 0.01) < 0.0005 < forca(primeira, 0.03)
    for quanto in sorted(set(antes)):
        batida = da_foto + revela - quanto
        assert forca(batida, 0.012) > 1.2 * forca(batida - 0.014, 0.010), quanto
    # O Enter, com a luz que cresce depois dele.
    assert forca(da_foto + revela - 0.02, 0.05) > 4 * forca(da_foto + revela - 0.20, 0.10) and forca(da_foto + revela + 0.35, 0.2) > 0.01


@SEM_FFMPEG
def test_o_som_de_cada_uma_cai_na_hora_do_movimento_dela():
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_da_seda
    import desenho_do_cadarco
    import desenho_do_farol
    import desenho_do_paleto
    import desenho_do_plastico
    import desenho_do_vapor
    taxa = 44100

    def forca_de(cena, filtro="anull"):
        nome, comeca, _volume = cena_da_frase.SONS[cena]
        arquivo = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac")
        cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-af", filtro, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"],
                             capture_output=True)
        som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
        return lambda de, dura: float(numpy.sqrt((som[int((comeca + de) * taxa):int((comeca + de + dura) * taxa)] ** 2).mean()))
    passa, passada = forca_de("vapor"), desenho_do_vapor.PASSADA
    assert all(passa((k + 0.40) * passada, 0.08) > 2.5 * passa((k + 0.94) * passada, 0.02) for k in range(3))
    cede = forca_de("cadarco", "lowpass=f=300")
    assert cede(desenho_do_cadarco.PUXA, 0.04) > 6 * cede(desenho_do_cadarco.PUXA - 0.10, 0.08)
    botao, casa = forca_de("paleto", "lowpass=f=420"), desenho_do_paleto.DESABOTOA * desenho_do_paleto.REVELACAO
    assert botao(casa, 0.03) > 6 * botao(casa - 0.06, 0.04)
    papel, afasta = forca_de("seda", "highpass=f=5000"), desenho_da_seda.PAPEL[0]
    assert papel(afasta + 0.25, 0.3) > 2 * papel(afasta - 0.22, 0.15)
    lamina = forca_de("plastico")
    assert lamina(0.6 * desenho_do_plastico.CORTA, 0.10) > 3 * lamina(-0.20, 0.15)
    rele = forca_de("farois")
    assert rele(0.0, 0.05) > 5 * rele(-0.30, 0.20) and rele(-desenho_do_farol.LANTERNINHA_EM, 0.05) > 2 * rele(-0.30, 0.20)


def test_o_movimento_do_tecido_vem_pronto_no_repositorio():
    pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    import desenho_do_tecido as tecido
    for movimento, cena in ((tecido.VENTO, "tecido"), (tecido.PUXADO, "lencol")):
        malha, instantes = tecido.malha(movimento), tecido.NA_BRISA * tecido.SOLTA + tecido.NO_VOO * tecido.VOO[movimento]
        assert malha.shape[1:] == (tecido.LINHAS, tecido.COLUNAS, 3) and abs(len(malha) - instantes) <= 3
        assert os.path.getsize(tecido.arquivo(movimento)) < 800_000 and tecido.VOO[movimento] == cena_da_frase.REVELACAO[cena]
    assert cena_da_frase.FICA_NO_MAXIMO <= tecido.SOLTA


def test_o_lencol_que_cobre_o_movel_e_puxado_para_cima_com_a_frase(tmp_path):
    """A abertura do vídeo das duas cadeiras que o Claude fez para 02/01 (28/12/2026)."""
    numpy = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    cena, revela = _desenho(tmp_path, "lencol", cor=[30, 90, 210])
    lida, dura = _no_tempo(cena, revela - 0.05), cena_da_frase.REVELACAO["lencol"]
    # Ele é sempre claro, com o produto de qualquer cor, e a frase vai no ouro fundo.
    faixa = lida[430:640, 60:660].astype(int)
    letra = (faixa[..., 0] < 190) & (faixa[..., 0] - faixa[..., 2] > 60)
    assert lida[700:1200].mean() > 190 and numpy.ptp(lida[700:1200].reshape(-1, 3).mean(0)) < 25 and 0.02 < letra.mean() < 0.30
    no_fim = _no_tempo(cena, revela + dura).astype(int)
    tapa = lambda parte, linhas, colunas: float(numpy.abs(_no_tempo(cena, revela + parte * dura).astype(int) - no_fim)[linhas, colunas].mean())
    antes, solto = _no_tempo(cena, revela - 0.02).astype(int), _no_tempo(cena, revela + 0.02).astype(int)
    assert numpy.abs(solto - antes).mean() < 6
    # Puxado pelo meio, ele sai dos lados e do pé primeiro, e do alto, onde está a mão, por último.
    pe, lado, alto = (slice(1060, 1260), slice(200, 520)), (slice(700, 1000), slice(0, 60)), (slice(60, 260), slice(300, 420))
    assert tapa(0.20, *pe) > 25 and tapa(0.85, *pe) < 6 and tapa(0.70, *lado) < 0.3 * tapa(0.20, *lado) and tapa(0.70, *alto) > 25
    assert tapa(0.999, slice(0, 1280), slice(0, 720)) < 2


@SEM_FFMPEG
def test_o_som_do_lencol_cresce_com_a_mao_e_acaba_com_ele_fora_da_tela():
    numpy = pytest.importorskip("numpy")
    nome, comeca, _volume = cena_da_frase.SONS["lencol"]
    arquivo, taxa = os.path.join(cena_da_frase.PASTA_DOS_SONS, nome + ".flac"), 44100
    cru = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-ac", "1", "-ar", str(taxa), "-f", "s16le", "-"], capture_output=True)
    som = numpy.frombuffer(cru.stdout, numpy.int16) / 32768
    forca = lambda de, dura: float(numpy.sqrt((som[int(de * taxa):int((de + dura) * taxa)] ** 2).mean()))
    assert comeca < 0.1 and forca(0.35, 0.20) > 1.3 * forca(0.10, 0.10) and forca(1.0, 0.1) < 0.01


def test_o_ziper_corre_e_as_duas_partes_do_tecido_saem_da_tela(tmp_path):
    import desenho_da_cena as desenho
    comprida = "Achei na Shopee a mochila que cabe tudo e ainda sobra espaço"
    cena, revela = _desenho(tmp_path, "ziper", cor=[30, 60, 200], frase=cena_da_frase.partes_da_frase(comprida))
    # A frase mais comprida fica inteira em cima do zíper, longe da costura e do alto que o app cobre.
    assert 120 < cena.frase.de < cena.frase.ate < desenho.LINHA_DO_ZIPER - 56
    # O puxador parado acaba acima da seta que pede o toque, que entra antes de ele correr.
    assert desenho.LINHA_DO_ZIPER + (14 + 84 + 62) / desenho.E < edicao_video.CENTRO_DA_SETA[1] - edicao_video.TAMANHO_DA_SETA[1] / 2 + 6
    fechado = _no_tempo(cena, 0.9 * revela)
    pano = fechado[800:1200, 60:660].reshape(-1, 3).mean(axis=0)
    assert pano[2] > pano[0] + 40                                       # o tecido, na cor do produto
    dentes = fechado[desenho.LINHA_DO_ZIPER - 9:desenho.LINHA_DO_ZIPER + 9, 300:680]
    assert (dentes[..., 0] - dentes[..., 2]).mean() > 30                # os dentes dourados
    # No meio, o vídeo aparece à esquerda, por onde o cursor passou, e o tecido ainda tapa a direita e o pé da tela.
    abrindo = _no_tempo(cena, revela + 0.40 * cena_da_frase.REVELACAO["ziper"])
    linha = desenho.LINHA_DO_ZIPER
    assert abrindo[linha - 20:linha + 20, 20:120].mean() > 120 and abrindo[linha - 8:linha + 8, 640:700, 2].mean() < 130
    assert abrindo[1150:1270, 60:660].mean() < 90
    # As duas partes saem inteiras antes do fim, sem um pedaço que some de repente.
    antes, depois = (_no_tempo(cena, revela + parte * cena_da_frase.REVELACAO["ziper"]) for parte in (0.96, 1.0))
    assert abs(antes - depois).mean() < 4
    # No produto preto, branco ou cinza, o tecido vai no grafite.
    preta, revela = _desenho(tmp_path, "ziper", cor=[45, 45, 45])
    pano = _no_tempo(preta, 0.9 * revela)[800:1200, 60:660].reshape(-1, 3).mean(axis=0)
    assert pano.max() - pano.min() < 16 and pano.max() < 80


def test_a_persiana_e_os_azulejos_so_vao_no_que_e_da_casa(banco):
    # As duas de 25/12/2026, à tarde. Elas falam de um lugar: num sapato, não fariam sentido ("quando não fizer sentido, pode ter outro
    # tipo de abertura", o Rafael, 25/12, 1h56).
    for nome in ("Tapete Felpudo", "Capa de Sofá", "Almofada Decorativa"):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == "persiana", nome
    # No móvel e no jogo de lençol, ela se reveza com o lençol puxado (28/12/2026).
    for nome in ("Cadeira de Jantar", "Jogo de Lençol Casal"):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == "lencol", nome
        assert {cena_da_frase.escolher({"gancho": "Olha isso"}, nome) for _ in range(4)} == {"lencol", "persiana"}, nome
    db.salvar_config(cena_da_frase.CHAVE, {})
    for nome in ("Porta Temperos Giratório", "Escorredor de Louça", "Lixeira de Pia"):
        assert cena_da_frase.pelas_palavras(nome, "Olha isso") == "azulejo", nome
    # No que vai na geladeira, eles se revezam com a porta dela (01/01/2027).
    for nome in ("Kit Potes Herméticos", "Organizador de Geladeira"):
        db.salvar_config(cena_da_frase.CHAVE, {})
        assert {cena_da_frase.escolher({"gancho": "Olha isso"}, nome) for _ in range(4)} == {"geladeira", "azulejo"}, nome
    sorteadas = {cena_da_frase.escolher({"gancho": SEM_BUSCA}, "Chaveiro") for _ in range(60)}
    assert not sorteadas & {"persiana", "azulejo"} and len(sorteadas) >= 5
    # Quem vê o vídeo é a IA: a que ela escolhe vai, também com o texto de quem gravou atrás da frase, que as duas tapam.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["azulejo", "persiana"], "por_cima": [(28.7, 72.2, 44.8, 60.9, 0.0, 1.45)]}
    assert [cena_da_frase.escolher(textos, "Mop") for _ in range(4)] == ["azulejo", "persiana"] * 2
    # Menos no que se usa no corpo: em 26/12/2026, um tênis filmado num quarto abriu com a persiana.
    db.salvar_config(cena_da_frase.CHAVE, {})
    textos = {"gancho": SEM_BUSCA, "cenas": ["persiana", "luz"], "por_cima": []}
    assert "persiana" not in {cena_da_frase.escolher(textos, "Tênis Casual Feminino") for _ in range(8)}
    for nome in ("Kit 3 Blusas", "Perfume 100ml", "Bolsa Transversal", "Sapatilha"):
        assert cena_da_frase.de_usar(nome, ""), nome
    for nome in ("Organizador de Bolsas", "Sapateira", "Relógio de Parede", "Bolsa de Água Quente"):
        assert not cena_da_frase.de_usar(nome, ""), nome
    prompt = edicao_video.prompt_dos_textos("Mop")
    assert '"persiana"' in prompt and '"azulejo"' in prompt


def test_a_persiana_vira_as_laminas_e_sobe(tmp_path):
    import desenho_da_cena as desenho
    cena, revela = _desenho(tmp_path, "persiana", cor=[30, 60, 200])
    dura, lamina = cena_da_frase.REVELACAO["persiana"], desenho.ALTURA / desenho.LAMINAS / desenho.E
    fechada = _no_tempo(cena, 0.9 * revela)
    pano = fechada[1000:1200, 160:560].reshape(-1, 3).mean(axis=0)
    assert pano[2] > pano[0] + 40                                       # as lâminas, na cor do produto
    # No meio, o vídeo aparece nos vãos, e a lâmina, no meio de cada uma; as letras já se foram.
    abrindo = _no_tempo(cena, revela + 0.42 * dura)
    na_lamina, no_vao = ([abrindo[int((k + parte) * lamina), 135:205].mean() for k in range(2, 16)] for parte in (0.5, 1.0))
    assert min(no_vao) > max(na_lamina) + 25
    # Na subida, o pé da tela já é o vídeo, e as lâminas juntas ainda tapam o alto.
    subindo = _no_tempo(cena, revela + 0.88 * dura)
    assert abs(subindo[1100:1270, 60:660] - _no_tempo(cena, revela + dura)[1100:1270, 60:660]).mean() < 12
    assert subindo[int(4 * lamina), 160:560].mean() < 130
    antes, depois = (_no_tempo(cena, revela + parte * dura) for parte in (0.98, 1.0))
    assert abs(antes - depois).mean() < 5


def test_os_azulejos_viram_da_frase_para_fora(tmp_path):
    cena, revela = _desenho(tmp_path, "azulejo", cor=[30, 60, 200])
    dura = cena_da_frase.REVELACAO["azulejo"]
    parede = _no_tempo(cena, 0.9 * revela)
    assert parede[1000:1200, 60:660, 2].mean() > parede[1000:1200, 60:660, 0].mean() + 40        # o esmalte, na cor do produto
    no_fim = _no_tempo(cena, revela + dura)
    # Os da frase já mostram o vídeo quando os do canto de baixo ainda são a parede.
    abrindo = _no_tempo(cena, revela + 0.56 * dura)
    assert abs(abrindo[540:600, 260:460] - no_fim[540:600, 260:460]).mean() < 14
    assert abs(abrindo[1180:1260, 20:100] - parede[1180:1260, 20:100]).mean() < 14
    antes = _no_tempo(cena, revela + 0.98 * dura)
    assert abs(antes - no_fim).mean() < 5


def test_o_fio_da_cortina_se_apaga_atras_das_letras(tmp_path):
    cena, revela = _desenho(tmp_path, "cortina")
    meio = int((cena.frase.de + cena.frase.ate) / 2)
    apagado = cena._atras_da_frase(1.2)
    assert apagado[meio] > 0.85 and apagado[80] == apagado[1200] == 0
    # Antes de a frase entrar e depois de ela sair, ele brilha inteiro.
    assert cena._atras_da_frase(0.0)[meio] == 0 and cena._atras_da_frase(revela + 0.4)[meio] == 0
    fio = _no_tempo(cena, 0.02)[40:120, 340:380]
    assert ((fio[..., 0] > 130) & (fio[..., 0] - fio[..., 2] > 40)).mean() > 0.03


def _comando(**mais):
    base = dict(foto="f.jpg", video="v.mp4", destino="d.mp4", segundos=1.5, miniatura=180, centro=(576, 128), com_audio=True,
                seta="s.apng", centro_seta=(100, 900))
    comando = videos.comando_foto_e_miniatura(**dict(base, **mais))
    return comando, comando[comando.index("-filter_complex") + 1]


CENA = {"video": "cena.mp4", "som": "cena.wav", "segundos": 2.0, "revela": 1.5}


def test_a_cena_vai_entre_a_capa_e_o_video_e_o_que_e_do_video_espera_por_ela():
    comando, filtro = _comando(cena=CENA, sem_seta=[(3.0, 4.0)], outras=("g.jpg",), troca=5.0)
    assert "[cena][so_o_corpo]concat=n=2:v=1:a=0[corpo]" in filtro
    entradas = [comando[i + 1] for i, x in enumerate(comando) if x == "-i"]
    assert entradas[-2:] == ["cena.mp4", "cena.wav"] and f"[{len(entradas) - 2}:v]" in filtro and f"[{len(entradas) - 1}:a]" in filtro
    # A capa em silêncio, o som da cena e o do vídeo, um depois do outro.
    assert "[4:a][da_cena][som]concat=n=3:v=0:a=1[a]" in filtro
    # A miniatura e as trocas dela, e o que o criador pôs por cima, contam do começo do vídeo.
    assert "gte(t,2.000)*lt(t,7.000)" in filtro and "gte(t,7.000)" in filtro and "between(t,5.000,6.000)" in filtro
    # Sem a cena, nada disso.
    _sem, filtro = _comando(sem_seta=[(3.0, 4.0)])
    assert "so_o_corpo" not in filtro and "da_cena" not in filtro and "between(t,3.000,4.000)" in filtro


def test_a_musica_do_video_mudo_vai_abafada_ate_a_imagem_se_revelar():
    _c, filtro = _comando(cena=CENA, com_audio=False, musica="musica_calma.m4a", total=20.0)
    assert f"lowpass=f={videos.CORTE_DO_ABAFADO}" in filtro and "(t-3.000)" in filtro and "adelay=1500|1500[da_cena]" in filtro
    assert "[abrindo][da_cena]amix" in filtro and f"volume='{videos.VOLUME_DO_ABAFADO:.3f}*(1-" in filtro
    # A música que quase não tem grave vai mais alta na parte abafada.
    mais = videos.VOLUME_DO_ABAFADO * videos.MAIS_NO_ABAFADO["musica_fofa.m4a"]
    _c, filtro = _comando(cena=CENA, com_audio=False, musica="midia/musica_fofa.m4a", total=20.0)
    assert f"volume='{mais:.3f}*(1-" in filtro
    # A cena que ficou sem o som dela não cala a música.
    _c, filtro = _comando(cena=dict(CENA, som=None), com_audio=False, musica="musica_calma.m4a", total=20.0)
    assert "[abrindo]anull[a]" in filtro
    comando, filtro = _comando(cena=dict(CENA, som=None))
    assert "[4:a][som]concat=n=2:v=0:a=1[a]" in filtro and comando[comando.index("lavfi") + 2] == "3.5"


def _video(destino, segundos=3, som=True):
    entradas = ["-f", "lavfi", "-i", f"testsrc2=size=720x1280:rate=30:duration={segundos}"]
    if som:
        entradas += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={segundos}"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", *entradas, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    str(destino)], check=True)
    return str(destino)


@SEM_FFMPEG
def test_o_video_sai_com_a_cena_no_tempo_certo_e_com_o_som_dela(tmp_path):
    pytest.importorskip("cv2")
    video = _video(tmp_path / "v.mp4")
    base = {"arquivo": video, "de": 0.0, "ganho_db": 0.0}
    cena = cena_da_frase.fazer(videos.quadro_na_tela(video, 0, do_arquivo=True), FRASE, "luz", str(tmp_path), base=base)
    assert isinstance(cena, dict), cena
    assert videos.duracao(cena["video"]) == pytest.approx(cena["segundos"], abs=0.05) and os.path.getsize(cena["som"]) > 1000
    destino = str(tmp_path / "d.mp4")
    assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5, cena=cena) == ""
    assert videos.duracao(destino) == pytest.approx(1.5 + cena["segundos"] + 3, abs=0.15) and not videos.mudo(destino)
    # O escuro da cena é de propósito: a conferência do vídeo pronto não o toma por defeito.
    assert olhar_critico.PRETO not in olhar_critico.defeitos(destino, video, 1.5 + cena["segundos"])


def _comeco_mudo(video, segundos=1.0):
    """O começo do vídeo pronto está em silêncio?"""
    dito = subprocess.run(["ffmpeg", "-hide_banner", "-t", str(segundos), "-i", video, "-vn", "-af", "volumedetect", "-f", "null",
                           "-"], capture_output=True, text=True).stderr
    return float(dito.split("max_volume:")[1].split("dB")[0]) < -60


# Até 24/12/2026, a foto do começo ia em silêncio em todo vídeo com som próprio: 1,5 s parado e mudo.
def test_o_som_da_cena_cobre_tambem_a_foto_do_comeco():
    comando, filtro = _comando(cena=dict(CENA, desde_a_foto=True))
    assert "anullsrc" not in " ".join(comando) and "da_cena" not in filtro
    assert comando.count("cena.wav") == 1 and "[abre][som]amix=inputs=2" in filtro and "adelay=3500|3500[som]" in filtro
    # Sem a cena, o som da foto; e o corpo do Claude, que já traz o dela no começo do som dele.
    comando, filtro = _comando(som_da_abertura="foto.wav", outras=("g.jpg",), troca=5.0)
    assert "[4:a]" in filtro and "adelay=1500|1500[som]" in filtro and "[5:v]scale" in filtro and "foto.wav" in comando
    comando, filtro = _comando(som_da_abertura=videos.NO_CORPO, outras=("g.jpg",), troca=5.0)
    assert "[1:a]aresample=44100,aformat=channel_layouts=stereo[a]" in filtro and "adelay" not in filtro
    assert "[4:v]scale" in filtro and "anullsrc" not in " ".join(comando)
    # O vídeo mudo e o da nossa música do começo ao fim não mudam.
    assert "abre" not in _comando(som_da_abertura="foto.wav", com_audio=False)[1]
    assert "abre" not in _comando(som_da_abertura="foto.wav", musica="musica_calma.m4a", total=20.0)[1]


@SEM_FFMPEG
def test_a_foto_do_comeco_sai_com_som_e_o_do_video_no_tempo_dele(tmp_path):
    video, destino = _video(tmp_path / "v.mp4"), str(tmp_path / "d.mp4")
    assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5) == "" and _comeco_mudo(destino)
    for base in ({"arquivo": video, "de": 0.0, "ganho_db": 0.0}, {"arquivo": video, "de": 0.0, "ganho_db": 0.0, "ate_db": -12.0}):
        som = cena_da_frase.som_da_foto(1.5, str(tmp_path), base)
        assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5, som_da_abertura=som) == "" and not _comeco_mudo(destino)
        assert videos.duracao(destino) == pytest.approx(4.5, abs=0.1)
    assert cena_da_frase.som_da_foto(1.5, str(tmp_path), None) is None


def _com_musica(destino, baixinho=0.0, voltas=4, notas=(262, 330, 392, 523, 440, 349, 294, 494), parecida=True):
    """Um vídeo com uma música de 4 s que se repete, com o começo `baixinho` (s) uns 30 dB abaixo dela."""
    import numpy
    taxa, rng = 44100, numpy.random.default_rng(7)
    tempo = numpy.arange(int(taxa * 0.5)) / taxa
    volta = lambda alturas: numpy.concatenate([numpy.sin(2 * numpy.pi * f * tempo) * numpy.exp(-3 * tempo) for f in alturas])
    som = numpy.concatenate([volta(notas) if parecida else volta(rng.integers(200, 1800, 8)) for _ in range(voltas)]) * 0.4
    som[:int(taxa * baixinho)] *= 0.03
    arquivo = str(destino) + ".raw"
    (som * 32767).astype(numpy.int16).tofile(arquivo)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=360x640:rate=30:duration={len(som) / taxa}",
                    "-f", "s16le", "-ar", str(taxa), "-ac", "1", "-i", arquivo, "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", str(destino)], check=True)
    return str(destino)


# Em 24/12/2026, a música do vídeo que começava baixinha deixava um buraco bem quando a imagem se abria.
@SEM_FFMPEG
def test_a_abertura_emenda_na_primeira_batida_da_musica_do_video(tmp_path):
    def fora_do_compasso(de):
        """Quanto o fim do som da abertura cai longe de um ponto igual ao do começo do vídeo: a música tem uma volta de 4 s."""
        return min((de + 1.5) % 4, 4 - (de + 1.5) % 4)
    batida, de, parecido = videos.emenda_da_musica(_com_musica(tmp_path / "a.mp4", baixinho=1.0), 1.5)
    assert batida == pytest.approx(1.0, abs=0.06) and parecido > 0.9 and fora_do_compasso(de) < 0.03
    # A que já começa no volume dela emenda no próprio começo, e a sem volta parecida volta ao começo numa batida (de 0,5 em 0,5 s).
    batida, de, parecido = videos.emenda_da_musica(_com_musica(tmp_path / "b.mp4"), 1.5)
    assert batida == 0.0 and parecido > 0.9 and fora_do_compasso(de) < 0.03
    batida, de, parecido = videos.emenda_da_musica(_com_musica(tmp_path / "c.mp4", baixinho=1.0, voltas=2, parecida=False), 1.5)
    assert batida == pytest.approx(1.0, abs=0.06) and parecido < videos.SEMELHANCA_DA_EMENDA and de >= 0
    assert abs((de + 1.5) * 2 - round((de + 1.5) * 2)) < 0.1
    # O vídeo sem som, o curto demais e o que não abre ficam como estavam.
    assert videos.emenda_da_musica(_video(tmp_path / "d.mp4", som=False), 1.5) == (0.0, 0.0, 0.0)
    assert videos.emenda_da_musica(_video(tmp_path / "e.mp4"), 1.5) == (0.0, 0.0, 0.0)
    assert videos.emenda_da_musica(str(tmp_path / "nao_ha.mp4"), 1.5) == (0.0, 0.0, 0.0)


def _que_acaba(destino, fim):
    """Uma música de 12 s: a que acaba sozinha, a cortada no meio, a que some num instante ou a que acaba e deixa 2 s de silêncio."""
    filtros = {"sozinha": ",afade=t=out:st=10:d=2:curve=qua", "cortada": "", "num instante": ",afade=t=out:st=11.7:d=0.3",
               "e o silêncio": ",afade=t=out:st=8:d=2:curve=qua"}
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=90x160:d=12:r=30", "-f", "lavfi", "-i",
                    "aevalsrc='0.3*sin(330*2*PI*t)*(0.4+0.6*exp(-6*mod(t,0.5)))':d=12:s=44100", "-filter_complex",
                    f"[1:a]anull{filtros[fim]}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt",
                    "yuv420p", "-c:a", "aac", str(destino)], check=True)
    return str(destino)


# O Rafael ouvia o corte da música no fim dos exemplos do encurtador (P477, 27/12/2026).
@SEM_FFMPEG
def test_a_musica_que_acaba_no_video_e_a_que_o_criador_cortou(tmp_path):
    fins = {fim: videos.fim_da_musica(_que_acaba(tmp_path / f"{n}.mp4", fim))
            for n, fim in enumerate(("sozinha", "cortada", "num instante", "e o silêncio"))}
    assert 11.4 < fins["sozinha"] < 12.0 and 9.4 < fins["e o silêncio"] < 10.0
    assert fins["cortada"] == fins["num instante"] == 0.0
    assert videos.fim_da_musica(_video(tmp_path / "d.mp4", som=False)) == 0.0
    assert videos.fim_da_musica(str(tmp_path / "nao_ha.mp4")) == 0.0


@SEM_FFMPEG
def test_o_comeco_baixinho_da_musica_nao_deixa_buraco_no_video(tmp_path):
    video, destino = _com_musica(tmp_path / "v.mp4", baixinho=1.0), str(tmp_path / "d.mp4")

    def niveis(base):
        som = cena_da_frase.som_da_foto(1.5, str(tmp_path), base)
        assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5, som_da_abertura=som) == ""
        return videos.duracao(som), videos.som_por_janela(destino, 0.5)
    antes, buraco = niveis({"arquivo": video, "de": 0.0, "ganho_db": 0.0})
    batida, de, _parecido = videos.emenda_da_musica(video, 1.5)
    depois, corrido = niveis({"arquivo": video, "de": de, "ganho_db": 0.0, "passa": batida})
    # Os 2 s do meio: o fim da foto e o primeiro segundo do vídeo, que era o começo baixinho da música.
    assert max(buraco[3:5]) < -40 and min(corrido[:9]) > -32
    assert antes == pytest.approx(1.5, abs=0.02) and depois == pytest.approx(1.5 + batida, abs=0.02)
    assert corrido[6:12] == pytest.approx(buraco[6:12], abs=0.5)        # da batida em diante, o vídeo é o mesmo


def test_a_cena_sabe_onde_a_seta_do_app_fica(monkeypatch, tmp_path, banco):
    """A seta sobe com o Rótulo de IA, e a cena recebe o lugar dela, também no Editar ✏️; no vídeo sem a seta, nenhum (01/01/2027)."""
    lugares = []
    _de_mentira(monkeypatch, None)
    monkeypatch.setattr(edicao_video, "editar_2", lambda *a, **k: ("", {"textos": [], "legendas": 0}))
    monkeypatch.setattr(edicao_video, "_a_cena_da_frase",
                        lambda *a, seta="não veio", **k: lugares.append(seta) or dict(CENA, cena="luz", frase=FRASE))
    destino, anotado = str(tmp_path / "r.mp4"), {}
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido")
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido", rotulo_de_ia=True, anotar=anotado)
    edicao_video.refazer_para_postar("v.mp4", b"foto", destino, anotado["refazer"])
    alta = edicao_video.caixa_das_setinhas(edicao_video.SUBIDA_COM_O_ROTULO_DE_IA)
    assert lugares == [edicao_video.caixa_das_setinhas(0), alta, alta]
    escolhas = dict(edicao_video.escolhas_do_painel(), setinhas=False)
    assert edicao_video._lugar_da_seta(escolhas, True) is None


def test_a_edicao_escolhe_o_som_da_foto_do_comeco(monkeypatch, tmp_path, banco):
    recebidos, pedidos = [], []
    _de_mentira(monkeypatch, None)

    def editar_2(*resto, **opcoes):
        recebidos.append(opcoes.get("som_da_abertura"))
        return "", {"textos": [], "legendas": 0}

    def som_da_foto(video, textos, pasta, musica="", plano=None, segundos=None):
        pedidos.append((video, segundos))
        return "foto.wav"
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "_som_da_foto", som_da_foto)
    destino, anotado = str(tmp_path / "r.mp4"), {}
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido", anotar=anotado)
    edicao_video.refazer_para_postar("v.mp4", b"foto", destino, anotado["refazer"])
    assert recebidos == ["foto.wav"] * 2 and pedidos == [("v.mp4", None), ("v.mp4", 1.5)]
    # O corpo do Claude só leva o som na capa quando ele o pôs lá.
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido", corpo_da_skill="c.mp4")
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido", corpo_da_skill="c.mp4", som_da_capa=True, anotar=anotado)
    edicao_video.refazer_para_postar("c.mp4", b"foto", destino, anotado["refazer"])
    assert recebidos[2:] == [None, videos.NO_CORPO, videos.NO_CORPO]
    # A cena já cobre a foto, e a nossa música, quando é o som do vídeo, toca desde ela.
    monkeypatch.setattr(edicao_video, "_a_cena_da_frase", lambda *a, **k: dict(CENA, cena="luz", frase=FRASE))
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido")
    monkeypatch.setattr(edicao_video, "_a_cena_da_frase", lambda *a, **k: None)
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda *a, **k: [("calma", "musica_calma.m4a")])
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido")
    assert recebidos[5:] == [None, None] and len(pedidos) == 2
    assert [p for p in os.listdir(tmp_path) if p.startswith("tmp")] == []


@pytest.mark.parametrize("base, anotado", [
    ({"arquivo": "v.mp4", "de": 0.0, "ganho_db": 0.0, "qual": edicao_video.A_DO_VIDEO}, "a do próprio vídeo"),
    ({"arquivo": "musica_calma.m4a", "de": 4.6, "ganho_db": 0.0, "qual": edicao_video.A_QUE_SEGUE}, "a nossa, que segue no vídeo"),
    (None, edicao_video.SEM_SOM_NA_FOTO)])
def test_o_registro_diz_de_onde_veio_o_som_da_foto(monkeypatch, banco, base, anotado):
    monkeypatch.setattr(edicao_video, "_musica_da_cena", lambda *a: base)
    monkeypatch.setattr(cena_da_frase, "som_da_foto", lambda segundos, pasta, base: base and "foto.wav")
    assert edicao_video._som_da_foto("v.mp4", {}, "pasta") == ("foto.wav" if base else None)
    assert _anotados(edicao_video.PROCESSO_DO_SOM_DA_FOTO) == [anotado]


def _anotados(processo):
    with db.conexao() as con:
        return [resultado for resultado, in con.execute("SELECT resultado FROM registro_processos WHERE processo = ? ORDER BY rowid",
                                                        (processo,))]


def _de_mentira(monkeypatch, cena):
    """O editar_para_postar sem o ffmpeg nem a IA: devolve o que o Editor 2 recebeu."""
    recebidos = []
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *a, **k: {
        "nome": "Vestido", "vantagem": "Com fenda", "gancho": FRASE, "chamada": "Garanta o seu", "lugar": "alto", "falas": [],
        edicao_video.CHAVE_DAS_MANCHETES: edicao_video.MANCHETES_NO_VIDRO})
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *a, **k: (0, 0, None))
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda *a, **k: [None])
    monkeypatch.setattr(edicao_video, "_a_cena_da_frase", lambda *a, **k: cena)

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", *resto, **opcoes):
        recebidos.append((nome, vantagem, chamada, opcoes.get("cena")))
        return "", {"textos": [texto for texto in (nome, vantagem, chamada) if texto], "legendas": 0}

    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    return recebidos


def test_com_a_cena_a_frase_nao_se_repete_por_cima_do_video_e_o_editar_a_refaz(monkeypatch, tmp_path, banco):
    cena = dict(CENA, cena="cortina", frase=FRASE)
    recebidos, anotado = _de_mentira(monkeypatch, cena), {}
    destino = tmp_path / "r.mp4"
    destino.write_bytes(b"video")
    motivo, _como, _detalhe = edicao_video.editar_para_postar("v.mp4", b"foto", str(destino), "Vestido", anotar=anotado)
    assert not motivo and recebidos == [(None, "Com fenda", "Garanta o seu", cena)]
    assert anotado["refazer"]["cena"] == "cortina" and edicao_video.segundos_a_mais(str(destino)) == 3.5
    # O Editar ✏️ do rascunho refaz a mesma cena; o corpo editado pelo Claude já traz a dele.
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", str(destino), anotado["refazer"])[0] == ""
    assert recebidos[-1][0] is None and recebidos[-1][3] == cena
    edicao_video.refazer_para_postar("corpo.mp4", b"foto", str(destino), dict(anotado["refazer"], da_skill=True))
    assert recebidos[-1][3] is None
    edicao_video.editar_para_postar("v.mp4", b"foto", str(destino), "Vestido", corpo_da_skill="corpo.mp4")
    assert recebidos[-1][3] is None
    assert [p for p in os.listdir(tmp_path) if p.startswith("tmp")] == []


def test_a_cena_e_so_do_comeco_e_o_video_acaba_no_produto(monkeypatch, tmp_path, banco):
    # Pedido do Rafael (25/12/2026, 10h25): "Eu gosto da animação de entrada apenas para a entrada a finalização eu não estou
    # gostando". O rascunho feito quando o vídeo fechava com ela, refeito no Editar ✏️, também acaba no último quadro dele.
    cena = dict(CENA, cena="cortina", frase=FRASE)
    recebidos, anotado = _de_mentira(monkeypatch, cena), {}
    destino = tmp_path / "r.mp4"
    destino.write_bytes(b"video")
    edicao_video.editar_para_postar("v.mp4", b"foto", str(destino), "Vestido", anotar=anotado)
    assert "fecho" not in anotado["refazer"]
    edicao_video.refazer_para_postar("v.mp4", b"foto", str(destino), dict(anotado["refazer"], fecho=True))
    # A chamada vermelha dos últimos segundos continua por cima dele (P442 1).
    assert recebidos[-1] == (None, "Com fenda", "Garanta o seu", cena) and "fecho" not in recebidos[-1][3]


def test_sem_a_cena_a_frase_volta_para_cima_do_video(monkeypatch, tmp_path, banco):
    recebidos, anotado = _de_mentira(monkeypatch, None), {}
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Vestido", anotar=anotado)
    assert recebidos == [(FRASE, "Com fenda", "Garanta o seu", None)] and "cena" not in anotado["refazer"]


def test_os_textos_do_estilo_seguem_da_frase_que_ja_abriu_sozinha(monkeypatch):
    pedidos = []

    def perguntar(video, pedido):
        pedidos.append(pedido)
        return {"textos": [{"inicio": 0.2, "texto": "Olha esse laço", "forte": "laço"}]}
    monkeypatch.setattr(estilos_da_edicao, "_perguntar", perguntar)
    monkeypatch.setattr(edicao_video, "revisar_lugares", lambda lugares: None)
    for estilo in (estilos_da_edicao.ZOEIRA, estilos_da_edicao.DINAMICO):
        marcas = estilos_da_edicao.marcas_da_ia("v.mp4", estilo, "Sandália", [], 12.0,
                                                {"gancho": "Sua casa vai entender", "frase_na_cena": True})
        assert "Antes do vídeo, esta frase abre sozinha na tela: \"Sua casa vai entender\"" in pedidos[-1]
        assert marcas["textos"][0]["texto"] == "Olha esse laço"
    # Sem a cena, o Dinâmico abre com a frase, como antes.
    marcas = estilos_da_edicao.marcas_da_ia("v.mp4", estilos_da_edicao.DINAMICO, "Sandália", [], 12.0, {"gancho": "Sua casa vai entender"})
    assert "O 1º texto é esta frase" in pedidos[-1] and marcas["textos"][0]["texto"] == "Sua casa vai entender"


def test_o_desenho_em_mais_pedacos_tem_todos_os_quadros_na_ordem(tmp_path):
    # Os quadros em que a tela se abre custam várias vezes os da tela parada: em pedaços curtos, nenhum núcleo fica com todos eles.
    pytest.importorskip("cv2")
    if not shutil.which("ffmpeg"):
        pytest.skip("sem o ffmpeg")
    import numpy
    destino, programa = str(tmp_path / "v.mp4"), tmp_path / "cinzas.py"
    # Num processo só dele, como no robô: os pedaços nascem de um processo em que o OpenCV ainda não abriu as threads.
    programa.write_text(CINZAS, encoding="utf-8")
    subprocess.run([sys.executable, str(programa), destino], check=True, timeout=100,
                   env=dict(os.environ, PYTHONPATH=os.path.dirname(videos.__file__)))
    saida = subprocess.run(["ffmpeg", "-v", "error", "-i", destino, "-vf", "scale=2:2", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                           capture_output=True).stdout
    tons = numpy.frombuffer(saida, dtype=numpy.uint8).reshape(-1, 4).mean(axis=1)
    assert len(tons) == 47 and list(tons) == sorted(tons) and tons[-1] - tons[0] > 150
    # O zíper parado, que é o mesmo em mais da metade dos quadros, é feito uma vez só.
    import desenho_da_cena
    caminho = tmp_path / "quadro.png"
    caminho.write_bytes(_quadro())
    revela, duracao = cena_da_frase.tempos(FRASE, "ziper")
    cena = desenho_da_cena.Cena({"quadro": str(caminho), "cena": "ziper", "cor": [40, 60, 170], "frase": cena_da_frase.partes_da_frase(FRASE),
                                 "revela": revela, "duracao": duracao})
    com, cena.fechado = cena.no_tempo(0.9), None
    assert (com == cena.no_tempo(0.9)).all()


CINZAS = """
import sys
import numpy
import desenho_dos_estilos as base

def cinzas(plano, de, ate):
    for k in range(de, ate):
        yield numpy.full((base.ALTURA, base.LARGURA, 3), 20 + 4 * k, numpy.uint8)

assert base.em_pedacos(cinzas, {}, 47, sys.argv[1], 4, 8) == 47
"""


# --- Uma música só, da capa ao fim ---
# O Rafael, em 25/12/2026, 1h54, de um vídeo com uma música nossa na abertura e a dele depois: "dá um choque de quebra de ritmo".

def test_a_nossa_que_vai_no_video_e_a_que_abre_a_cena(monkeypatch, banco, tmp_path):
    do_plano = {"som": {"musica": {"arquivo": "musica_calma.m4a", "de": 6.154, "ganho_db": -2.0}}}
    # Do ponto logo antes do dela no vídeo: uma emenda na outra. Na música baixinha, o vídeo começa 2 compassos dentro da parte cheia.
    for musica, plano, antes in (("", do_plano, 4.154), ("musica_calma.m4a", None, 10.308)):
        base = edicao_video._musica_da_cena("v.mp4", {}, musica, plano, 2.0, str(tmp_path))
        assert base["arquivo"] == "musica_calma.m4a" and base["de"] == pytest.approx(antes, abs=0.001) and base["ate_db"] == -2.0
    monkeypatch.setattr(videos, "mudo", lambda video: True)
    assert edicao_video._musica_da_cena("v.mp4", {}, "", None, 2.0, str(tmp_path)) is None
    assert _anotados(edicao_video.PROCESSO_DA_MUSICA_DO_COMECO) == [edicao_video.A_QUE_SEGUE] * 2


@pytest.mark.parametrize("emenda, anotado", [((1.05, 21.9, 0.8), edicao_video.COMECO_COBERTO), ((0.0, 9.2, 0.7), edicao_video.EMENDADA),
                                              ((0.0, 0.0, 0.1), edicao_video.SEM_EMENDA)])
def test_sem_ninguem_falando_a_abertura_leva_a_musica_do_video_mesmo_sem_a_ia_a_ouvir(monkeypatch, banco, emenda, anotado):
    monkeypatch.setattr(videos, "mudo", lambda video: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda video: -22.0)
    monkeypatch.setattr(videos, "emenda_da_musica", lambda som, antes: emenda if (som, antes) == ("v.mp4", 3.8) else None)
    for textos in ({"tem_musica": True}, {}, {"tem_musica": False, "legendas": [], "falas": []}):
        base = edicao_video._musica_da_cena("v.mp4", textos, "", None, 3.8, "pasta")
        assert (base["arquivo"], base["de"], base["passa"], base["ganho_db"]) == ("v.mp4", emenda[1], emenda[0], 6.0)
    assert _anotados(edicao_video.PROCESSO_DA_EMENDA) == [anotado] * 3
    assert _anotados(edicao_video.PROCESSO_DA_MUSICA_DO_COMECO) == [edicao_video.A_DO_VIDEO] * 3


# No relógio dos exemplos da P477, a música recomeçava do zero quando o vídeo entrava, fora da batida (27/12/2026).
def test_no_encurtado_a_abertura_toca_o_que_vem_logo_antes_na_musica_inteira(monkeypatch, banco, tmp_path):
    monkeypatch.setattr(videos, "mudo", lambda video: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda video: -22.0)
    monkeypatch.setattr(videos, "emenda_da_musica", lambda som, antes: (0.0, 0.0, 0.1))
    inteiro, curto = (str(tmp_path / nome) for nome in ("inteiro.mp4", "curto.mp4"))
    for caminho in (inteiro, curto):
        with open(caminho, "wb") as arquivo:
            arquivo.write(b"um video")
    videos.lembrar_a_musica(curto, inteiro, 5.117)
    base = edicao_video._musica_da_cena(curto, {}, "", None, 3.8, "pasta")
    assert base["arquivo"] == inteiro and base["de"] == pytest.approx(1.317) and base["passa"] == 0.0 and base["ganho_db"] == 6.0
    # A abertura mais comprida que o que sobrou antes, e o inteiro que já não está no disco, voltam à conta de sempre.
    assert edicao_video._musica_da_cena(curto, {}, "", None, 5.5, "pasta")["arquivo"] == curto
    os.remove(inteiro)
    assert edicao_video._musica_da_cena(curto, {}, "", None, 3.8, "pasta")["arquivo"] == curto
    assert _anotados(edicao_video.PROCESSO_DA_EMENDA) == [edicao_video.SEGUIDA] + [edicao_video.SEM_EMENDA] * 2


# Em 28/12/2026, a abertura do vídeo narrado ia muda (a introdução da música some por baixo da voz, e a separação não acha nada).
def test_no_narrado_pelo_robo_a_abertura_toca_a_que_vai_por_baixo_da_voz(monkeypatch, banco, tmp_path):
    monkeypatch.setattr(videos, "mudo", lambda video: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda video: {"narrado.mp4": -18.0, "original.mp4": -24.0}[os.path.basename(video)])
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda video: pytest.fail("separou à toa"))
    narrado, original, musica = (str(tmp_path / nome) for nome in ("narrado.mp4", "original.mp4", "musica_fofa.m4a"))
    for caminho in (narrado, original, musica):
        with open(caminho, "wb") as arquivo:
            arquivo.write(b"um som")
    com_voz = {"legendas": [(0.3, 2.0, "oi")]}
    # A nossa: o trecho logo antes do que segue no vídeo, que desce para o volume dela quando a voz entra.
    videos.lembrar_o_fundo(narrado, musica, 16.154, -14.0, True)
    base = edicao_video._musica_da_cena(narrado, com_voz, "", None, 3.8, str(tmp_path))
    assert base["arquivo"] == musica and base["de"] == pytest.approx(12.354) and (base["ganho_db"], base["ate_db"]) == (0.0, -12.0)
    # A do próprio vídeo: a do arquivo de antes da voz, no trecho que emenda no começo dela.
    videos.lembrar_o_fundo(narrado, original, 0.0, -6.0, False)
    monkeypatch.setattr(videos, "soa_como_musica", lambda som: True)
    monkeypatch.setattr(videos, "emenda_da_musica", lambda som, antes: (0.0, 7.5, 0.8) if (som, antes) == (original, 3.8) else 1 / 0)
    base = edicao_video._musica_da_cena(narrado, com_voz, "", None, 3.8, str(tmp_path))
    assert (base["arquivo"], base["de"], base["ganho_db"], base["ate_db"]) == (original, 7.5, 6.0, -4.0)
    # O que tocava antes da voz é só o barulho da cena: a abertura vai com o som dela.
    monkeypatch.setattr(videos, "soa_como_musica", lambda som: False)
    assert edicao_video._musica_da_cena(narrado, com_voz, "", None, 3.8, str(tmp_path)) is None
    assert _anotados(edicao_video.PROCESSO_DA_MUSICA_DO_COMECO) == [edicao_video.A_QUE_SEGUE, edicao_video.A_DO_VIDEO, edicao_video.SO_O_DA_CENA]


def test_a_abertura_mais_comprida_cabe_na_parte_cheia_de_cada_musica_nossa():
    mais_longa = max(cena_da_frase.tempos(frase, cena)[1] for cena in cena_da_frase.CENAS for frase in (
        "Achei na Shopee uma mochila que cabe a escola toda", "Eu: um chinelo macio. A Shopee: olha esse aqui"))
    assert edicao_video.SEGUNDOS_DA_FOTO + mais_longa <= videos.ABERTURA_MAIS_LONGA
    assert set(videos.COMPASSO_DA_MUSICA) == set(videos.MUSICA_CHEIA)
    for musica, cheia in videos.MUSICA_CHEIA.items():
        comeca, compasso = videos.comeco_depois_da_abertura(f"midia/{musica}"), videos.COMPASSO_DA_MUSICA[musica]
        # A abertura começa já na parte cheia, e o vídeo, no começo de um compasso, para a volta da música não tropeçar.
        assert comeca - videos.ABERTURA_MAIS_LONGA >= cheia - 0.001
        assert comeca / compasso == pytest.approx(round(comeca / compasso), abs=0.01), musica
    assert videos.comeco_depois_da_abertura("outra.m4a") == 0.0


@SEM_FFMPEG
def test_a_abertura_da_para_ouvir_no_alto_falante_do_celular_em_cada_musica_nossa(tmp_path):
    # 01/01/2027: abafada abaixo de 480 Hz, a abertura tocava de 7 a 15 LU abaixo do resto no alto-falante de um celular, que quase
    # não toca abaixo de uns 400 Hz. Agora, no máximo 8,5 abaixo nele e nunca mais de 3 acima num fone de ouvido.
    from concurrent.futures import ThreadPoolExecutor
    pasta = os.path.join(os.path.dirname(os.path.abspath(videos.__file__)), "midia")
    celular = "highpass=f=420:p=2,"

    def volume(som, de, ate, antes=""):
        saida = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", som, "-af", f"atrim={de}:{ate},{antes}ebur128", "-f", "null",
                                "-"], capture_output=True, text=True).stderr
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", saida)[-1])

    def medir(musica):
        arquivo, som = os.path.join(pasta, musica), str(tmp_path / f"{musica}.wav")
        comeca = videos.comeco_depois_da_abertura(arquivo) - 3.6
        filtro = (f"[0:a]aresample=44100,aformat=channel_layouts=stereo,atrim={comeca:.3f}:{comeca + 13.6:.3f},asetpts=PTS-STARTPTS[m];"
                  + videos.abafar_ate(3.6, "[m]", "[s]", arquivo))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", arquivo, "-filter_complex", filtro, "-map", "[s]", som], check=True)
        return musica, volume(som, 0, 3.5) - volume(som, 3.8, 13.6), volume(som, 0, 3.5, celular) - volume(som, 3.8, 13.6, celular)

    with ThreadPoolExecutor(4) as varias:
        medidas = list(varias.map(medir, sorted(videos.MUSICA_CHEIA)))
    assert [m for m, inteiro, _celular in medidas if inteiro > 3.0] == []
    assert [(m, round(no_celular, 1)) for m, _inteiro, no_celular in medidas if no_celular < -8.5] == []


def test_com_alguem_falando_a_abertura_leva_a_musica_do_video_sem_a_voz(monkeypatch, banco, tmp_path):
    achada = (b"o wav da musica", -34.0, True)
    monkeypatch.setattr(videos, "mudo", lambda video: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda video: -22.0)
    monkeypatch.setattr(videos, "emenda_da_musica", lambda som, antes: (0.0, 7.5, 0.8))
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda video: achada)
    com_voz = {"tem_musica": True, "legendas": [(0.3, 2.0, "oi")]}
    base = edicao_video._musica_da_cena("v.mp4", com_voz, "", None, 3.8, str(tmp_path))
    # A que vai bem baixa por baixo da voz abre no volume das nossas e desce para o dela quando a voz entra.
    assert base["de"] == 7.5 and base["ganho_db"] == 16.0 and base["ate_db"] == 6.0 and base["qual"] == edicao_video.A_DELE_SEM_A_VOZ
    with open(base["arquivo"], "rb") as arquivo:
        assert arquivo.read() == b"o wav da musica"
    achada = (b"quase calada", -41.0, True)
    assert edicao_video._musica_da_cena("v.mp4", com_voz, "", None, 3.8, str(tmp_path))["ganho_db"] == edicao_video.SOBE_SEM_A_VOZ
    # Sem música nenhuma por baixo da voz, a cena vai só com o som dela: outra música ali seria uma troca.
    achada = None
    assert edicao_video._musica_da_cena("v.mp4", com_voz, "", None, 3.8, str(tmp_path)) is None
    # O "não há música" da IA não vale contra o som: em 26/12/2026, ele deixava a abertura muda.
    achada = (b"a que a IA nao ouviu", -30.0, False)
    assert edicao_video._musica_da_cena("v.mp4", dict(com_voz, tem_musica=False), "", None, 3.8, str(tmp_path))["ganho_db"] == 12.0
    # Com as pausas da fala em silêncio, nem separa.
    monkeypatch.setattr(edicao_video, "_pode_ter_musica", lambda video: False)
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda video: pytest.fail("separou à toa"))
    assert edicao_video._musica_da_cena("v.mp4", com_voz, "", None, 3.8, str(tmp_path)) is None
    assert _anotados(edicao_video.PROCESSO_DA_MUSICA_DO_COMECO) == [
        edicao_video.A_DELE_SEM_A_VOZ] * 2 + [edicao_video.SO_O_DA_CENA, edicao_video.A_DELE_SEM_A_VOZ, edicao_video.SO_O_DA_CENA]


@SEM_FFMPEG
def test_a_abertura_e_o_video_tocam_a_mesma_musica(monkeypatch, banco, tmp_path):
    # O caso do porta-joias: a IA disse que não havia música, e a da abertura era outra, com um buraco antes da do vídeo.
    numpy = pytest.importorskip("numpy")
    video, destino = _com_musica(tmp_path / "v.mp4"), str(tmp_path / "d.mp4")
    som = edicao_video._som_da_foto(video, {"tem_musica": False}, str(tmp_path))
    assert videos.com_foto_e_miniatura(video, _quadro(), destino, 1.5, som_da_abertura=som) == ""
    niveis = videos.som_por_janela(destino, 0.25)
    assert min(niveis[:10]) > -32
    # Abafada, a abertura ainda é a música do vídeo: os graves dela se acham no som dele.
    graves = []
    for arquivo in (destino, video):
        saida = subprocess.run(["ffmpeg", "-v", "error", "-i", arquivo, "-vn", "-ac", "1", "-ar", "8000", "-af", "lowpass=f=400",
                                "-f", "s16le", "-"], capture_output=True).stdout
        graves.append(numpy.frombuffer(saida, dtype=numpy.int16).astype(float))
    molde, dele = graves[0][1600:9600], graves[1]
    parecidos = [float(numpy.dot(molde, dele[i:i + 8000]) / (numpy.linalg.norm(molde) * numpy.linalg.norm(dele[i:i + 8000]) + 1e-9))
                 for i in range(0, len(dele) - 8000, 8)]
    assert max(parecidos) > 0.8


def test_os_numeros_da_frase_tem_a_altura_das_letras_grandes():
    """Na letra da frase, o "40" parecia um "4o" (01/01/2027): cada número chega à altura das maiúsculas e para na linha delas."""
    import desenho_da_cena
    fonte = desenho_da_cena._fonte(desenho_da_cena.SERIFA, 200)
    _, alto, _, pe = fonte.getbbox("H")
    for numero in "0123456789":
        _, topo, _, fim = fonte.getbbox(numero)
        assert abs(topo - alto) <= 12 and abs(fim - pe) <= 12, numero


def test_a_ia_escolhe_a_cena_com_os_textos():
    pedido = edicao_video.prompt_dos_textos("Vestido")
    assert "\"cenas\": como a imagem se revela" in pedido and "\"cenas\": [\"...\"]" in pedido
    # A barra de busca e a conversa ficam fora do pedido: quem diz se elas servem é a frase.
    for cena in cena_da_frase.CENAS:
        assert (f"\"{cena}\"" in pedido) is (cena not in cena_da_frase.PELA_FRASE), cena


def test_com_o_texto_do_criador_atras_da_frase_a_cortina_ou_a_caixa_tapa_tudo(banco):
    # Na amostra do forno, de 24/12/2026, o "Forninho" do criador aparecia no escuro, atrás do "no forno novo".
    forninho = (28.7, 72.2, 44.8, 60.9, 0.0, 1.45)
    textos = {"gancho": "Meu bolo agora cresce inteiro no forno novo", "cenas": [cena_da_frase.LUZ], "por_cima": [forninho]}
    cenas = [cena_da_frase.escolher(textos, "Forno") for _ in range(4)]
    assert set(cenas) == {cena_da_frase.CORTINA, cena_da_frase.CAIXA} and all(a != b for a, b in zip(cenas, cenas[1:]))
    # Longe da frase (no pé da tela), depois do começo ou sem o tempo, ele não muda a cena.
    for caixa in ((28.7, 72.2, 80.0, 90.0, 0.0, 1.45), (28.7, 72.2, 44.8, 60.9, 3.0, 5.0), (28.7, 72.2, 44.8, 60.9)):
        assert not cena_da_frase.do_criador_no_comeco({"por_cima": [caixa]})
    assert not cena_da_frase.do_criador_no_comeco({}) and not cena_da_frase.do_criador_no_comeco(None)

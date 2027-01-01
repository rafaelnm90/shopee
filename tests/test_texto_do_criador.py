"""
O texto que o criador pôs por cima do vídeo, achado pelo leitor do servidor (texto_do_criador): a palavra parada enquanto a
imagem anda, o que entra na lista da IA e como os nossos textos fogem dela.
"""
import shutil
import subprocess

import pytest

import edicao_video
import estilos_da_edicao as ee
import texto_do_criador as tc


def _palavra(texto, x=247, y=614, largura=200, altura=50):
    return texto, x, y, x + largura, y + altura


def test_so_a_palavra_parada_com_a_imagem_andando_e_do_criador():
    # O forno de 24/12/2026: "Forninho" (lido uma vez com uma letra trocada) e "Nardelle" parados, e a caixa que anda.
    lidas = [[_palavra("nardelle", y=704, altura=36)],
             [_palavra("forminho"), _palavra("nardelle", y=704, altura=36), _palavra("fragil", y=900)],
             [_palavra("forninho", altura=49), _palavra("nardelle", y=702, altura=38), _palavra("fragil", y=940)],
             [_palavra("fragil", y=980)]]
    achado, = tc.paradas(lidas, lambda a, b: 20.0)
    x1, y1, x2, y2, primeiro, ultimo, palavras = achado
    assert (primeiro, ultimo) == (0, 2) and y1 == 614 and y2 == 740 and len(palavras) == 2
    # Com a câmera parada, a palavra pode estar impressa no produto: quem decide é a IA.
    assert tc.paradas(lidas, lambda a, b: 1.0) == []
    # Vista num quadro só, ou com um buraco no meio, não conta; a que anda devagar com a imagem também não.
    assert tc.paradas([[_palavra("oferta")], [], [_palavra("oferta")]], lambda a, b: 30.0) == []
    devagar = [[_palavra("cartago", y=600 + 4 * k)] for k in range(5)]
    assert all(ultimo - primeiro == 1 for *_c, primeiro, ultimo, _p in tc.paradas(devagar, lambda a, b: 3.0 * (b - a) + 3))
    assert tc.paradas(devagar, lambda a, b: 2.0 * (b - a)) == []
    # O título fixo e o que passa ficam separados: cada um com o tempo dele.
    fixo = [[_palavra("loja", y=100), _palavra("rodas", y=170)] if k < 3 else [_palavra("loja", y=100)] for k in range(9)]
    assert sorted(ultimo for *_c, ultimo, _p in tc.paradas(fixo, lambda a, b: 30.0)) == [2, 8]


def test_o_leitor_diz_as_palavras_com_certeza():
    cabecalho = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
    linhas = ["5\t1\t1\t1\t1\t1\t10\t20\t100\t30\t91.5\tRetrátil!", "5\t1\t1\t1\t1\t2\t10\t60\t100\t30\t30\tborrão",
              "5\t1\t1\t1\t1\t3\t10\t90\t40\t30\t95\tde", "5\t1\t1\t1\t1\t4\t10\t90\t400\t300\t95\tENORME", "4\t1\t1"]
    assert tc.palavras_do_tsv(cabecalho + "\n".join(linhas)) == [("retratil", 10, 20, 110, 50)]
    assert tc.palavras_do_tsv("") == [] and tc.palavras_do_tsv(None) == []


@pytest.mark.parametrize("escrito, avisa", [
    ("Feito por IA |", True), ("IMAGENS GERADAS POR I.A.", True), ("Vídeo criado com inteligência artificial", True),
    ("Conteúdo de IA", True), ("AI-generated", True), ("Made with AI", True), ("Feita pela IA", True),
    ("Feito por Lia", False), ("Feito por mim", False), ("feito com amor", False), ("Kit de malas", False), ("IA", False)])
def test_o_aviso_de_que_uma_ia_fez_o_video(escrito, avisa):
    tsv = "level\n" + "\n".join(f"5\t1\t1\t1\t1\t{k}\t10\t20\t100\t30\t90\t{palavra}" for k, palavra in enumerate(escrito.split(), 1))
    linhas = tc.linhas_do_tsv(tsv.replace("AI-generated", "AI\n5\t1\t1\t1\t1\t2\t10\t20\t100\t30\t90\tgenerated"))
    assert len(linhas) == 1 and bool(tc.AVISO_DE_IA.search(linhas[0])) is avisa
    assert tc.linhas_do_tsv("") == [] and tc.linhas_do_tsv(None) == []


def test_o_aviso_vale_em_mais_de_um_quadro_e_o_video_e_lido_uma_vez(monkeypatch, tmp_path):
    # As malas de 31/12/2026: "Feito por IA" no pé da tela o vídeo todo, e o vídeo ia sem o Rótulo de IA.
    import numpy
    video, lidos = tmp_path / "v.mp4", []
    video.write_bytes(b"video")
    monkeypatch.setattr(tc, "LIGADO", True)
    monkeypatch.setattr(tc.shutil, "which", lambda programa: "/usr/bin/tesseract")
    quantos = {"aviso": 2}

    def quadros(caminho, espera, pedaco=None):
        lidos.append(caminho)
        return [numpy.full((4, 4), k, numpy.uint8) for k in range(40)]

    def leitura(imagem, limite, conta):
        k = int(imagem[0, 0])
        frase = "Feito por IA" if 0 < k <= 4 * quantos["aviso"] and k % 4 == 0 else "Kit de malas"
        return "level\n" + "\n".join(f"5\t1\t1\t1\t1\t{n}\t0\t0\t9\t9\t90\t{palavra}" for n, palavra in enumerate(frase.split()))
    monkeypatch.setattr(tc, "_quadros", quadros)
    monkeypatch.setattr(tc, "_leitura", leitura)
    monkeypatch.setattr(tc, "QUADROS_DO_AVISO", 10)                 # os quadros 0, 4, 8...
    assert tc.avisa_que_e_de_ia(str(video)) is True and tc.avisa_que_e_de_ia(str(video)) is True
    assert lidos == [str(video)]
    # Lido num quadro só, pode ser engano do leitor. O arquivo novo é lido de novo.
    quantos["aviso"] = 1
    video.write_bytes(b"outro video")
    assert tc.avisa_que_e_de_ia(str(video)) is False and len(lidos) == 2
    # Sem o arquivo, sem o leitor ou desligado, não.
    assert tc.avisa_que_e_de_ia(str(tmp_path / "nenhum.mp4")) is False
    quantos["aviso"] = 2
    monkeypatch.setattr(tc.shutil, "which", lambda programa: None)
    video.write_bytes(b"mais um")
    assert tc.avisa_que_e_de_ia(str(video)) is False and len(lidos) == 2


def test_o_aviso_do_criador_liga_o_rotulo_de_ia(monkeypatch, tmp_path):
    import assistente_shopee_video as asv
    video = tmp_path / "v.mp4"
    video.write_bytes(b"filmado")
    anotados = []
    monkeypatch.setattr(asv.registro_processos, "registrar", lambda *a, **k: anotados.append(a[2]))
    monkeypatch.setattr(tc, "avisa_que_e_de_ia", lambda caminho: caminho == str(video))
    textos = asv.com_a_marca_de_ia({"feito_por_ia": False, "sinal_ia": ""}, str(video))
    assert textos == {"feito_por_ia": True, "sinal_ia": asv.SINAL_DO_AVISO} and anotados == ["pelo aviso escrito no vídeo"]
    # A estrela e a marca do arquivo dizem antes.
    monkeypatch.setattr(asv.estrela_da_ia, "no_video", lambda caminho: True)
    assert asv.sinal_de_ia(str(video)) == asv.SINAL_DA_ESTRELA
    monkeypatch.setattr(asv.videos, "marca_de_ia", lambda caminho: True)
    assert asv.sinal_de_ia(str(video)) == asv.SINAL_DO_ARQUIVO
    monkeypatch.undo()
    assert asv.sinal_de_ia(str(tmp_path / "nenhum.mp4")) == ""


def test_o_que_a_ia_nao_viu_entra_na_lista_dela(monkeypatch):
    anotados = []
    monkeypatch.setattr(tc, "LIGADO", True)
    monkeypatch.setattr(tc.registro_processos, "registrar", lambda *a, **k: anotados.append(a[2:4]))
    caixa = (34.0, 69.0, 47.0, 59.0, 0.0, 1.45)
    achado = {"caixa": caixa, "palavras": ["forninho", "nardelle"]}
    assert tc.juntar({"nome": "Forno"}, [achado])["por_cima"] == [caixa]
    # A que a IA já deu, no mesmo lugar e no mesmo tempo, não entra de novo; a do outro momento entra.
    da_ia = (30.0, 72.0, 45.0, 62.0, 0.0, 2.0)
    assert tc.juntar({"por_cima": [da_ia]}, [achado])["por_cima"] == [da_ia]
    assert "por_cima" not in tc.juntar({}, [dict(achado, passa=False)])      # o que fica o vídeo todo é com a IA
    depois = dict(achado, caixa=caixa[:4] + (5.0, 7.0))
    assert tc.juntar({"por_cima": [da_ia]}, [depois])["por_cima"] == [da_ia, depois["caixa"]]
    textos = {"nome": "Forno"}
    assert tc.juntar(textos, None) == {"nome": "Forno"} and tc.juntar(textos, []) == {"nome": "Forno"}
    assert [r for r, _d in anotados] == [tc.A_MAIS, tc.NADA_A_MAIS, tc.NADA_A_MAIS, tc.A_MAIS, tc.SEM_LEITOR,
                                      tc.NADA_A_MAIS]


def test_a_fala_que_o_criador_ja_escreveu_nao_ganha_a_nossa_legenda():
    legendas = [(0.0, 3.0, "Gente, olha essa caixa térmica com espaço interno"), (3.0, 6.0, "e a alça retrátil com rodas")]
    achados = [{"caixa": (10, 90, 60, 66, 0.0, 3.0), "palavras": ["olha", "essa", "caixa", "termica", "espaco"]},
               {"caixa": (10, 90, 60, 66, 3.0, 6.0), "palavras": ["alca", "retratil", "rodas"]}]
    textos = tc.juntar({"legendas": legendas}, achados)
    assert textos["legenda_no_video"] is True and edicao_video.legendas_da_fala(textos)[0] == []
    # O título do criador, que ninguém fala, não é a legenda da fala.
    titulo = [{"caixa": (10, 90, 10, 16, 0.0, 6.0), "palavras": ["modua", "store", "suas", "bebidas", "sempre", "geladas"]}]
    assert "legenda_no_video" not in tc.juntar({"legendas": legendas}, titulo)


def _titulo_lido(*leituras):
    return [{"caixa": (16.0, 81.0, 13.9, 18.4, inicio, fim), "palavras": palavras} for inicio, fim, palavras in leituras]


# Como o leitor viu, em 27/12/2026, o "Pov: Não sei o que te dar de presente", parado o vídeo todo na letra fina e clara.
O_TITULO_DO_GLOSS = _titulo_lido((0.1, 1.45, ["pre"]), (0.6, 2.45, ["presente"]), (1.6, 2.95, ["nao"]), (4.1, 5.45, ["que", "dar"]),
                                 (5.1, 10.45, ["pov", "nao", "seio", "que"]), (7.6, 13.45, ["presente"]), (11.1, 15.45, ["nao"]),
                                 (11.6, 12.95, ["dar"]), (12.1, 13.95, ["selo"]), (13.1, 15.45, ["pov"]), (14.1, 15.45, ["seio", "que"]))


def test_os_nossos_embaixo_do_titulo_fixo_do_criador(monkeypatch):
    # O sim do Rafael na P478 (27/12/2026). Desligado, valia a P52: o vídeo que já vem com texto na maior parte do tempo ia sem os nossos.
    anotados = []
    monkeypatch.setattr(tc.registro_processos, "registrar", lambda *a, **k: anotados.append(a[3]))
    assert tc.NOSSOS_EMBAIXO_DO_TITULO is True and tc.e_um_titulo(O_TITULO_DO_GLOSS)
    monkeypatch.setattr(tc, "NOSSOS_EMBAIXO_DO_TITULO", False)
    com_as_duas = {"legendas": [], "legenda_no_video": True, "texto_no_video": True}
    textos = tc.juntar(dict(com_as_duas), O_TITULO_DO_GLOSS)
    assert textos["legenda_no_video"] is textos["texto_no_video"] is True and "só um título fixo, sem fala" in anotados[-1]
    monkeypatch.setattr(tc, "NOSSOS_EMBAIXO_DO_TITULO", True)
    textos = tc.juntar(dict(com_as_duas), O_TITULO_DO_GLOSS)
    assert textos["legenda_no_video"] is textos["texto_no_video"] is False and "só um título fixo, sem fala" in anotados[-1]
    monkeypatch.setattr(ee.videos, "medidas_na_tela", lambda _v: (720, 1280))
    assert ee.porque_nao_serve("v.mp4", dict(textos, por_cima=[]), 16.0) == ""
    assert ee.porque_nao_serve("v.mp4", {"legendas": [], "legenda_no_video": True}, 16.0) == "o vídeo já tem texto próprio na tela"
    # Os textos que mudam a cada cena são a historinha dele: o nosso não entra por cima dela.
    muda = _titulo_lido((0.0, 3.0, ["olha", "essa", "caixa"]), (3.0, 6.0, ["abre", "dos", "lados"]), (6.0, 9.0, ["cabe", "tudo"]),
                        (9.0, 12.0, ["leva", "para", "praia"]))
    assert not tc.e_um_titulo(muda) and not tc.e_um_titulo([]) and not tc.e_um_titulo(None)
    assert tc.juntar({"legendas": [], "legenda_no_video": True}, muda)["legenda_no_video"] is True
    # Com alguém falando, ou sem a IA ter dito se fala, vale o que ela disse: duas legendas na tela é pior do que nenhuma.
    for legendas in ({"legendas": [(0.0, 3.0, "Olha que gloss lindo")]}, {}):
        assert tc.juntar(dict(legendas, legenda_no_video=True), O_TITULO_DO_GLOSS)["legenda_no_video"] is True


def test_o_leitor_corre_ao_lado_da_ia_e_entra_nos_textos(monkeypatch):
    caixa = (34.0, 69.0, 47.0, 59.0, 0.0, 1.45)
    monkeypatch.setattr(tc, "achar", lambda video: [{"caixa": caixa, "palavras": ["forninho"]}])
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video: 20.0)
    monkeypatch.setattr(edicao_video, "_resposta_da_ia", lambda video, pedido, *a, **k: {"nome": "Forno elétrico", "lugares": ["alto"]})
    assert caixa in edicao_video.textos_da_tela("v.mp4", "Forno")["por_cima"]

    def quebra(video):
        raise RuntimeError("sem leitor")
    monkeypatch.setattr(tc, "achar", quebra)
    assert edicao_video.textos_da_tela("v.mp4", "Forno")["nome"]


def test_o_texto_do_estilo_foge_do_texto_do_criador():
    # O do criador no alto da faixa por 2 s: o nosso vai embaixo dele; sem o tempo dele, fica no lugar de sempre.
    marcas = {"do_criador": [(0.0, 2.0, 380, 520)]}
    livre = ee._centro_do_bloco(3.0, 5.0, 100, ee.ZOEIRA, marcas)
    assert livre == ee._centro_do_bloco(0.0, 1.5, 100, ee.ZOEIRA, {})
    fugiu = ee._centro_do_bloco(0.0, 1.5, 100, ee.ZOEIRA, marcas)
    assert fugiu - 50 >= 520 and fugiu + 50 <= ee.PE
    # Com o criador no lugar todo, o nosso não entra, e os outros blocos ficam.
    tudo = {"do_criador": [(0.0, 2.0, 0, 1280)]}
    assert ee._centro_do_bloco(0.0, 1.5, 100, ee.DINAMICO, tudo) is None
    blocos = ee._tempos_dos_textos([{"inicio": 0.0, "texto": "Assa por igual", "forte": "", "emoji": ""},
                                    {"inicio": 4.0, "texto": "Cabe a travessa", "forte": "", "emoji": ""}], 8.0)
    na_tela, lugares = ee.textos_no_lugar(blocos, ee.DINAMICO, ee.LETRAS[ee.DINAMICO][0], tudo, 8.0)
    assert len(na_tela) == len(lugares) == 1 and lugares[0][0] > 3
    assert ee._do_criador([(34.0, 69.0, 47.0, 59.0, 0.0, 1.45), (0, 5, 47, 59, 0, 1), (34, 69, 47, 59)]) \
        == [(0.0, 1.45, 47.0 * 12.8, 59.0 * 12.8)]


@pytest.mark.skipif(not shutil.which("tesseract") or not shutil.which("ffmpeg"), reason="sem o tesseract ou sem o ffmpeg")
def test_o_leitor_de_verdade_num_video_que_anda(tmp_path, monkeypatch):
    monkeypatch.setattr(tc, "LIGADO", True)
    caminho = str(tmp_path / "v.mp4")
    letra = ee.os.path.join(ee.PASTA, "letras", "Poppins-ExtraBold.ttf")
    filtro = (f"boxblur=20,eq=brightness=-0.3,scroll=horizontal=0.02,drawtext=fontfile={letra}:text='Forninho novo':"
              "fontsize=70:fontcolor=white:borderw=4:x=(w-tw)/2:y=600:enable='lt(t,2)'")
    feito = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "smptebars=size=720x1280:rate=10:duration=3",
                            "-vf", filtro, "-c:v", "libx264", caminho], capture_output=True)
    if feito.returncode:
        pytest.skip("o ffmpeg daqui não desenha letras")
    achados = tc.achar(caminho)
    assert len(achados) == 1 and {"forninho", "novo"} & set(achados[0]["palavras"])
    esquerda, direita, topo, base, inicio, fim = achados[0]["caixa"]
    assert topo < 50 < base and inicio == 0.0 and 1.5 < fim < 2.6
    assert tc.achar(str(tmp_path / "nao_existe.mp4")) is None


def test_as_letras_que_ha_num_lugar_da_tela(monkeypatch):
    # O canto da miniatura no vídeo que o Claude editou (25/12/2026, 10h25): o que conta é a letra que entra nele, parada ou não.
    import numpy
    pedidos = []
    canto = (66.0, 91.0, 11.7, 25.8)

    def quadros(video, espera, pedaco=None):
        pedidos.append(pedaco)
        return [numpy.full((300, 476), k, numpy.uint8) for k in range(8)]

    monkeypatch.setattr(tc, "LIGADO", True)
    monkeypatch.setattr(tc.shutil, "which", lambda _p: "/usr/bin/tesseract")
    monkeypatch.setattr(tc, "_quadros", quadros)

    def ler(por_quadro):
        def _ler(quadro, _limite, conta):
            conta["leituras"] += 1
            return por_quadro(int(quadro[0, 0]))
        monkeypatch.setattr(tc, "_ler", _ler)
        return tc.no_lugar("v.mp4", canto)

    # O pedaço lido começa bem antes do canto: 34% da tela no x 0, e o canto entra no x 230.
    assert ler(lambda k: [("palmilha", 60, 120, 330, 170)] if 2 <= k < 5 else []) == 1.5
    assert pedidos[0] == pytest.approx((34.0, 100, 7.7, 29.8))
    assert ler(lambda k: [("antes", 60, 120, 225, 170), ("embaixo", 300, 280, 400, 299)]) == 0
    monkeypatch.setattr(tc, "_quadros", lambda *a: [])
    assert tc.no_lugar("v.mp4", canto) is None
    monkeypatch.setattr(tc, "_quadros", quadros)
    monkeypatch.setattr(tc, "LIGADO", False)
    assert tc.no_lugar("v.mp4", canto) is None


@pytest.mark.skipif(not shutil.which("tesseract") or not shutil.which("ffmpeg"), reason="precisa do tesseract e do ffmpeg")
def test_o_leitor_de_verdade_le_so_o_canto_e_so_depois_da_hora(tmp_path, monkeypatch):
    monkeypatch.setattr(tc, "LIGADO", True)
    video, fonte = str(tmp_path / "v.mp4"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    texto = f"drawtext=fontfile={fonte}:text='PALMILHA MACIA':fontsize=60:fontcolor=black:x=110:y=210:enable='lt(t,2)'"
    feito = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=0xE8E0D4:s=720x1280:r=10:d=4", "-vf", texto,
                            "-pix_fmt", "yuv420p", video], capture_output=True)
    if feito.returncode:
        pytest.skip("o ffmpeg daqui não escreve texto")
    direita, embaixo = (66.0, 91.0, 11.7, 25.8), (66.0, 91.0, 60.0, 75.0)
    assert tc.no_lugar(video, direita) == pytest.approx(2.0, abs=0.5)
    assert tc.no_lugar(video, embaixo) == 0 and tc.no_lugar(video, direita, desde=2.5) == 0


def test_o_video_que_no_ritmo_da_ia_liga_o_rotulo_de_ia(monkeypatch, tmp_path):
    # A raquete, o gabinete e o vestido (01/01/2027): feitos por IA, sem a estrela e sem o aviso, iam como filmados.
    import assistente_shopee_video as asv
    video = tmp_path / "v.mp4"
    video.write_bytes(b"de ia")
    anotados = []
    monkeypatch.setattr(asv.registro_processos, "registrar", lambda *a, **k: anotados.append(a[2]))
    monkeypatch.setattr(asv.videos, "no_ritmo_da_ia", lambda caminho: caminho == str(video))
    textos = asv.com_a_marca_de_ia({"feito_por_ia": False, "sinal_ia": ""}, str(video))
    assert textos == {"feito_por_ia": True, "sinal_ia": asv.SINAL_DO_RITMO} and anotados == ["pelos 24 quadros por segundo"]
    # O aviso que o criador escreveu diz antes.
    monkeypatch.setattr(tc, "avisa_que_e_de_ia", lambda caminho: True)
    assert asv.sinal_de_ia(str(video)) == asv.SINAL_DO_AVISO

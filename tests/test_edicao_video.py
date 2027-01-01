"""edicao_video e videos.com_foto_e_miniatura: a foto do produto no começo, a miniatura no canto e a seta do Rafael, com o ffmpeg de mentira (e de verdade, quando a máquina tem)."""
import io
import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

import db
import edicao_video
import estilos_da_edicao
import videos
from conftest import consultar, inserir, na_tela_menor


@pytest.fixture(autouse=True)
def _foto_do_comeco_sem_som(monkeypatch):
    # O som da foto do começo (24/12/2026) pede o vídeo de verdade: ele tem os testes dele no test_cena_da_frase.
    monkeypatch.setattr(edicao_video, "_som_da_foto", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _revisao_sem_resposta(monkeypatch):
    # Os textos da tela passam pela revisão da ortografia, uma chamada de texto à IA: nos testes
    # ela fica sem resposta, como sem rede, e o teste que a confere põe a sua.
    import api_gemini

    async def sem_resposta(prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", sem_resposta)


def _programas(monkeypatch, largura_da_foto="800", audio="1", codigo_ffmpeg=0):
    """ffprobe e ffmpeg de mentira: guarda cada comando e, no ffmpeg que dá certo, cria a saída."""
    comandos = []

    def run(comando, capture_output=True, text=False, timeout=None):
        comandos.append(comando)
        if comando[0] == "ffprobe":
            saida = largura_da_foto if "v:0" in comando else audio
            return SimpleNamespace(returncode=0, stdout=saida + "\n")
        if codigo_ffmpeg == 0:
            with open(comando[-1], "wb") as arquivo:
                arquivo.write(b"editado")
        return SimpleNamespace(returncode=codigo_ffmpeg, stdout=b"")

    monkeypatch.setattr(edicao_video.videos.subprocess, "run", run)
    return comandos


def test_vale_em_todas_as_fontes_so_depois_de_ligar():
    # O Rafael confirmou que todos os grupos e vídeos dele são autorais: a edição vale em
    # todas as fontes do robô, só depois de ele ligar (DECISOES.md, Shopee Vídeo).
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    fontes = ("autorais", "viral", "principal", "publico")
    assert edicao_video.FONTES_COM_EDICAO == fontes
    assert not any(edicao_video.vale_para(fonte) for fonte in fontes)
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    assert all(edicao_video.vale_para(fonte) for fonte in fontes) and not edicao_video.vale_para("outra")


def test_edita_com_a_foto_no_comeco_a_miniatura_no_canto_e_a_seta(monkeypatch, tmp_path):
    # Vídeo do Rafael (25/10): a miniatura no alto à direita (P120: um pouco menor e logo abaixo
    # da barra de busca) e a seta dele embaixo à esquerda, até o fim.
    comandos = _programas(monkeypatch)
    pasta = tmp_path / "rascunhos"
    pasta.mkdir()
    destino = str(pasta / "rascunho.mp4")
    assert edicao_video.editar("video.mp4", b"foto", destino) == ""
    with open(destino, "rb") as arquivo:
        assert arquivo.read() == b"editado"
    ffmpeg = comandos[-1]
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    assert "1080:1920" in filtro and "720:1280" not in filtro        # o arquivo sai em 1080x1920 (P464 3)
    largura, mx, my = (videos.px(medida) for medida in (edicao_video.LARGURA_DA_MINIATURA, *edicao_video.CENTRO_DA_MINIATURA))
    assert f"-t {edicao_video.SEGUNDOS_DA_FOTO}" in " ".join(ffmpeg) and f"scale={largura}:-2" in filtro
    assert f"overlay=x={mx}-w/2:y={my}-h/2:shortest=1" in filtro
    # A mãozinha entra só no vídeo, aos 2,5 s, junto com o cartão do app, aparecendo aos poucos e com a volta dela
    # começando ali (P239 1), e a volta (os 25 quadros do arquivo) se repete até o fim.
    assert _mao_no_filtro() in filtro
    cx, cy = (videos.px(medida) for medida in edicao_video.CENTRO_DA_SETA)
    assert f"[comfoto][seta]overlay=x={cx}-w/2:y={cy}-h/2:shortest=1,format=yuv420p[editado]" in filtro
    assert "[foto][editado]concat=n=2:v=1:a=0[v]" in filtro
    entradas = [ffmpeg[i + 1] for i, parte in enumerate(ffmpeg) if parte == "-i"]
    assert entradas[3] == edicao_video.SETA
    # Com som: o áudio do vídeo começa depois da foto, que vai em silêncio.
    assert "[4:a][som]concat=n=2:v=0:a=1[a]" in filtro and "[a]" in ffmpeg
    # Só o vídeo editado fica na pasta do rascunho.
    assert os.listdir(pasta) == ["rascunho.mp4"]
    # Escolha do Rafael (29/10, P81): sem a nossa miniatura, o vídeo passa direto, e as outras
    # entradas (a seta e o silêncio) continuam com os mesmos números.
    assert edicao_video.editar("video.mp4", b"foto", destino, miniatura=False) == ""
    ffmpeg = comandos[-1]
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    assert "[corpo]null[semmoldura]" in filtro and "[mini]" not in filtro and f"scale={largura}:-2" not in filtro
    # A moldura do cartão (P128) entra por último, por cima do corpo do vídeo, e sai em [comfoto]. Ela
    # espera o cartão do app aparecer: entra ESPERA_DA_MOLDURA segundos depois do fim da abertura
    # (vídeos do Rafael das 00:32 e 00:36 de 03/11, P140 2: a moldura vazia ficava solta).
    assert ffmpeg[[i for i, parte in enumerate(ffmpeg) if parte == "-i"][-1] + 1].endswith("moldura.png")
    espera = edicao_video.ESPERA_DA_MOLDURA
    assert 1 <= espera <= 2
    assert (f"[5:v]{videos.POR_CIMA}[moldura];[semmoldura][moldura]overlay=0:0:shortest=1"
            f":enable='gte(t,{espera:.3f})'[comfoto]") in filtro
    assert [ffmpeg[i + 1] for i, parte in enumerate(ffmpeg) if parte == "-i"][3] == edicao_video.SETA
    assert _mao_no_filtro() in filtro and "[4:a][som]concat=n=2:v=0:a=1[a]" in filtro


def _mao_no_filtro():
    """A entrada da mãozinha no ffmpeg (P239 1): aos ENTRADA_DA_MAOZINHA s do vídeo, depois da foto da abertura."""
    espera = edicao_video.ENTRADA_DA_MAOZINHA - edicao_video.SEGUNDOS_DA_FOTO
    return (f"[3:v]{videos.POR_CIMA},loop=loop=-1:size=25:start=0,setpts=PTS+{espera:.3f}/TB,"
            f"fade=t=in:st={espera:.3f}:d={edicao_video.SURGIR_DA_MAOZINHA:.3f}:alpha=1[seta]")


@pytest.mark.parametrize("escrita, certa", [
    ("Garanta já o seu no link", "Garanta já o seu"), ("Garanta o seu na nossa lojinha", "Garanta o seu"),
    ("Clique no link da bio!", "Toque no produto aqui embaixo"), ("Peça já pelo link!", "Toque no produto aqui embaixo"),
    ("Leve o seu clicando no link abaixo", "Leve o seu"), ("Link na bio", "Toque no produto aqui embaixo"),
    ("Garanta o seu na Shopee", "Garanta o seu na Shopee"), ("Toque no produto e leve o seu", "Toque no produto e leve o seu"),
    ("Frete grátis pelo vídeo", "Frete grátis pelo vídeo"), ("Leve um para o seu perfil de casa", None)])
def test_a_chamada_nao_manda_para_link_nem_diz_que_a_loja_e_nossa(escrita, certa):
    # Olhar crítico de 23/12/2026: na Shopee Vídeo não há link, e a loja não é do Rafael.
    pronta = edicao_video.chamada_no_lugar_certo(escrita)
    if certa is not None:
        assert pronta == certa
    assert 0 < len(pronta) <= max(len(escrita), len(edicao_video.CHAMADA_DE_RESERVA))
    textos = edicao_video._sem_promocao_nos_textos({"chamada": escrita, "vantagem": "Não amassa"}, cupom="frete grátis")
    assert textos["chamada"] == pronta and textos["vantagem"] == "Não amassa"


@pytest.mark.parametrize("escrita, certa", [
    ("Garanta o seu calça jeans", "Garanta a sua calça jeans"), ("Garanta a sua relógio", "Garanta o seu relógio"),
    ("Garanta o seu cadeiras", "Garanta as suas cadeiras"), ("Garanta o seu iluminação de led", "Garanta a sua iluminação de led"),
    ("Leve a sua aspirador", "Leve o seu aspirador"), ("Garanta o seu chinelos", "Garanta os seus chinelos"),
    ("Leve o kit taças de vidro", "Leve o kit de taças de vidro"),
    # O que a terminação não diz, ou engana, fica como veio.
    *((certo, certo) for certo in (
        "Garanta o seu pijama", "Garanta o seu sofá", "Garanta o seu porta joias", "Garanta o seu guarda-roupa", "Garanta o seu tênis",
        "Garanta a sua moto elétrica", "Garanta o seu óculos", "Garanta o seu colchão", "Garanta o seu kit de taças", "Garanta o seu!",
        "Garanta o seu kit 2 cadeiras", "Garanta o seu kit simples", "Garanta o seu quebra cabeça", "Garanta a sua flor"))])
def test_o_seu_da_chamada_concorda_com_o_produto(escrita, certa):
    # Amostra de 28/12/2026: "Garanta o seu calça jeans" e "Garanta o seu kit taças e bowl de vidro".
    assert edicao_video._vantagem_e_chamada({"chamada": escrita}, {})["chamada"] == certa


def test_a_chamada_cortada_pelo_tamanho_nao_fica_com_a_frase_pela_metade():
    # Amostra de 24/12/2026: "Garanta já o seu na nossa lojinha" tem uma letra a mais que o tamanho e foi cortada antes
    # de o lugar que não existe sair: a caixa vermelha disse "GARANTA JÁ O SEU NA NOSSA".
    assert edicao_video._vantagem_e_chamada({"chamada": "Garanta já o seu na nossa lojinha"}, {}) == {
        "chamada": "Garanta já o seu"}
    assert edicao_video._vantagem_e_chamada({"chamada": "Toque no produto e leve o seu chinelo"}, {}) == {
        "chamada": "Toque no produto e leve o seu"}
    assert edicao_video._so_letras("Garanta já o seu na nossa vitrine", 32) == "Garanta já o seu"


def test_seta_vermelha_pulsa_para_baixo_acima_do_cartao():
    # Escolha do Rafael (05/12/2026, P365 1): no lugar da mãozinha amarela, a seta vermelha bem chamativa, com
    # "TOQUE NO PRODUTO" numa caixa vermelha em cima, pulsando para baixo uma vez por segundo, acima do cartão do
    # produto, sem encostar nele (o cartão é do app e muda de tamanho e de lugar em cada celular), com o contorno
    # branco e a sombra leve (P127), num fundo transparente.
    from PIL import Image
    with Image.open(edicao_video.SETA) as arquivo:
        assert arquivo.format == "PNG" and arquivo.mode == "RGBA"
        assert arquivo.size == tuple(videos.px(lado) for lado in edicao_video.TAMANHO_DA_SETA)
        inicio, quadros = edicao_video.PULSO_DA_SETA
        assert (inicio, quadros) == (0, arquivo.n_frames) and arquivo.info.get("duration") == 40   # 25 por segundo
        assert quadros == 25
        vistos = []
        for n in range(arquivo.n_frames):
            arquivo.seek(n)
            vistos.append(na_tela_menor(arquivo.convert("RGBA")))
    largura, altura = vistos[0].size

    def vermelho(p):
        return p[3] > 200 and p[0] > 200 and p[1] < 60 and p[2] < 60

    def branco(p):
        return p[3] > 200 and min(p[:3]) > 230

    # Vermelha em todos os quadros; o pé desce até o meio da volta e sobe de novo.
    pes = [max(y for x in range(largura) for y in range(altura) if vermelho(q.getpixel((x, y)))) for q in vistos]
    assert pes[0] < pes[12] and pes[24] < pes[12] and max(pes) - min(pes) >= 10
    # A caixa do texto em cima, vermelha com as letras brancas, parada em todos os quadros.
    topo = [[q.getpixel((x, y)) for x in range(30, 172) for y in range(14, 68)] for q in vistos]
    assert all(len([p for p in caixa if vermelho(p)]) > 3000 and len([p for p in caixa if branco(p)]) > 600
               for caixa in topo)
    assert all(caixa == topo[0] for caixa in topo)
    # O contorno branco vai inteiro em volta da caixa, também em cima, onde a margem o cortava (visto em 23/12/2026).
    lados = {"cima": [vistos[0].getpixel((largura // 2, y)) for y in range(altura)],
             "esquerda": [vistos[0].getpixel((x, 20)) for x in range(largura)],
             "direita": [vistos[0].getpixel((x, 20)) for x in range(largura - 1, -1, -1)]}
    for lado, pontos in lados.items():
        primeiro = next(n for n, p in enumerate(pontos) if vermelho(p))
        assert len([p for p in pontos[max(0, primeiro - 6):primeiro] if branco(p)]) >= 2, lado
    # O contorno branco, o fundo transparente, nada escuro e opaco e a margem sem nada.
    pixels = [vistos[0].getpixel((x, y)) for x in range(largura) for y in range(altura)]
    assert len([p for p in pixels if p[3] == 0]) > len(pixels) * 0.4
    assert not [p for p in pixels if p[3] > 200 and max(p[:3]) < 120]
    margem = edicao_video.MARGEM_DA_SETA
    assert all(q.getpixel((x, y))[3] == 0 for q in vistos for x in range(largura) for y in range(altura)
               if x < margem or y < margem or x >= largura - margem or y >= altura - margem)
    # No vídeo, o pé da seta fica bem acima do cartão do produto, e a caixa, dentro do que o app mostra.
    assert edicao_video.CAIXA_DAS_SETINHAS[3] <= edicao_video.CARTAO_DO_PRODUTO[1] - 60
    assert edicao_video.CAIXA_DAS_SETINHAS[0] >= edicao_video.VISIVEL_NO_APP[0]
    assert os.path.getsize(edicao_video.SETA) < 1024 * 1024


def test_moldura_do_cartao_fica_em_volta_do_cartao_do_produto(monkeypatch):
    # Escolha do Rafael (02/11, P128, em teste): a moldura em volta do cartão do produto que o app
    # mostra embaixo, no lugar em que ele aparece no celular dele, abaixo da seta e da legenda da
    # fala, acima da linha do Ver Produtos e dentro do que o app mostra do vídeo aberto; no vermelho
    # do destaque (03/11, P140 2).
    imagem = na_tela_menor(edicao_video.moldura_do_cartao())
    assert imagem.mode == "RGBA" and imagem.size == edicao_video.TELA
    x1, y1, x2, y2 = edicao_video.CARTAO_DO_PRODUTO
    folga, grossura = edicao_video.FOLGA_DO_CARTAO, edicao_video.GROSSURA_DA_MOLDURA_DO_CARTAO
    meio_x, meio_y = (x1 + x2) // 2, (y1 + y2) // 2
    vermelho = edicao_video.VERMELHO_DO_DESTAQUE
    # Vermelho na moldura, nos quatro lados; transparente no cartão, na folga e fora dela.
    for ponto in ((x1 - folga - grossura // 2, meio_y), (x2 + folga + grossura // 2, meio_y),
                  (meio_x, y1 - folga - grossura // 2), (meio_x, y2 + folga + grossura // 2)):
        pixel = imagem.getpixel(ponto)
        assert pixel[3] > 200 and sum(abs(a - b) for a, b in zip(pixel[:3], vermelho)) < 30, ponto
    for ponto in ((meio_x, meio_y), (x1 - folga // 2, meio_y), (meio_x, y1 - folga - grossura - 3), (10, 10)):
        assert imagem.getpixel(ponto)[3] == 0, ponto
    caixa = imagem.getchannel("A").getbbox()
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    assert esquerda <= caixa[0] and caixa[2] <= direita
    # Abaixo da legenda da fala (a mãozinha encosta no cartão, P239 1) e acima da linha do Ver Produtos (y 1122).
    assert edicao_video.PE_DA_LEGENDA < caixa[1] and caixa[3] <= 1115
    # Na cor escolhida no painel (P192 1), no mesmo lugar.
    azul = edicao_video.CORES_DO_DESTAQUE["azul"]
    na_cor = na_tela_menor(edicao_video.moldura_do_cartao(cor=azul))
    assert na_cor.getchannel("A").getbbox() == caixa
    pixel = na_cor.getpixel((x1 - folga - grossura // 2, meio_y))
    assert pixel[3] > 200 and sum(abs(a - b) for a, b in zip(pixel[:3], azul)) < 30


def test_com_o_rotulo_de_ia_a_moldura_as_setinhas_e_a_legenda_sobem_com_o_cartao(monkeypatch, tmp_path):
    # Print e vídeo do Rafael de 03/11 (07:08 e 07:10): com o Rótulo de IA, o app põe embaixo a linha
    # "Identificado como conteúdo gerado por IA" e o cartão do produto sobe uns 40 px no vídeo; a
    # moldura ficava no lugar de sempre, embaixo do cartão ("ele tem que subir a moldura nesses
    # casos"). Ela sobe junto, com as setinhas e a legenda da fala, no mesmo lugar em relação ao cartão.
    subida = edicao_video.SUBIDA_COM_O_ROTULO_DE_IA
    assert 30 <= subida <= 50
    de_sempre = na_tela_menor(edicao_video.moldura_do_cartao()).getchannel("A").getbbox()
    com_rotulo = na_tela_menor(edicao_video.moldura_do_cartao(True)).getchannel("A").getbbox()
    assert com_rotulo == (de_sempre[0], de_sempre[1] - subida, de_sempre[2], de_sempre[3] - subida)
    # A edição: as setinhas e a moldura sobem; sem o rótulo, ficam onde estavam.
    pedidos = []

    def com_foto_e_miniatura(video, foto, destino, segundos, largura, centro, seta, centro_seta, *args, **opcoes):
        pedidos.append((centro_seta, opcoes.get("moldura")))
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", com_foto_e_miniatura)
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, rotulo_de_ia=True) == ""
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino) == ""
    cx, cy = edicao_video.CENTRO_DA_SETA
    assert pedidos == [((cx, cy - subida), edicao_video.moldura_do_cartao(True)),
                       ((cx, cy), edicao_video.moldura_do_cartao())]
    # A legenda da fala sobe o mesmo tanto.
    legenda = [(1.0, 3.0, "Olha que lindo esse vestido")]
    assert ([y for *_, y in edicao_video.letreiros_da_fala(legenda, 10.0, subida)]
            == [y - subida for *_, y in edicao_video.letreiros_da_fala(legenda, 10.0)])
    # O Editor 2 leva o rótulo até a legenda e a edição.
    vistos = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        vistos.extend([[y for *_, y in letreiros][-1], rotulo_de_ia])
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    edicao_video._editor_2_no_original("v.mp4", b"foto", destino, 10.0, "", "", "", "alto", legendas=legenda,
                                       rotulo_de_ia=True)
    assert vistos == [edicao_video.letreiros_da_fala(legenda, 10.0, subida)[-1][-1], True]
    # E o vídeo que vai ao ar leva o rótulo ao Editor 2.
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    repasses = []

    def editar_2(*args, **opcoes):
        repasses.append(args[13] if len(args) > 13 else opcoes.get("rotulo_de_ia"))
        return "", {"textos": ["Bolsa"], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa", rotulo_de_ia=True)
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")
    assert repasses == [True, False]


def test_edicao_de_verdade_tem_a_seta_sem_fundo_ate_o_fim(tmp_path):
    # Com o ffmpeg de verdade: num vídeo claro, onde a seta está o vermelho aparece e o resto
    # do recorte dela continua claro (sem o quadrado preto), também depois do fim do arquivo.
    if not shutil.which("ffmpeg"):
        assert edicao_video.editar(str(tmp_path / "nao_existe.mp4"), b"foto", str(tmp_path / "r.mp4")) != ""
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=6",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), foto.read_bytes(), str(destino)) == ""

    def onde_fica_a_seta(segundo):
        quadro = tmp_path / f"quadro_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            tela = imagem.convert("RGB")
        assert tela.size == (720, 1280)
        cx, cy = edicao_video.CENTRO_DA_SETA
        recorte = [tela.getpixel((x, y)) for x in range(cx - 90, cx + 90, 2) for y in range(cy - 68, cy + 68, 2)]
        # A seta vermelha (P365 1).
        vermelhos = [p for p in recorte if p[0] > 200 and p[1] < 60 and p[2] < 60]
        # O quadrado preto (a transparência perdida) seria quase preto; a borda do vermelho no vídeo fica escura,
        # mas não preta.
        escuros = [p for p in recorte if max(p) < 40]
        return len(vermelhos) / len(recorte), escuros

    # Na foto (os primeiros SEGUNDOS_DA_FOTO), nada de seta; ela começa a se desenhar com o vídeo.
    foto_s = edicao_video.SEGUNDOS_DA_FOTO
    assert onde_fica_a_seta(foto_s - 0.1) == (0, [])
    # A moldura do cartão do produto (P128) também só entra no vídeo, e só ESPERA_DA_MOLDURA (1,5 s)
    # depois da abertura, com o cartão do app já na tela (P140 2): 1 s depois da foto, ainda não; 2 s, sim.
    def na_moldura(segundo):
        quadro = tmp_path / f"moldura_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            tela = imagem.convert("RGB")
        x1, y1, _x2, y2 = edicao_video.CARTAO_DO_PRODUTO
        x = x1 - edicao_video.FOLGA_DO_CARTAO - edicao_video.GROSSURA_DA_MOLDURA_DO_CARTAO // 2
        return [tela.getpixel((x, y)) for y in range(y1 + 20, y2 - 20, 10)]
    cor = edicao_video.VERMELHO_DO_DESTAQUE
    for segundo in (1.0, foto_s + 1.0):
        assert not [p for p in na_moldura(segundo) if sum(abs(a - b) for a, b in zip(p, cor)) < 70], segundo
    assert all(sum(abs(a - b) for a, b in zip(p, cor)) < 70 for p in na_moldura(foto_s + 2.0))
    # A seta entra aos 2,5 s do vídeo, junto com o cartão do app (P239 1): antes, nada dela; logo depois, ela.
    entrada = edicao_video.ENTRADA_DA_MAOZINHA
    assert onde_fica_a_seta(entrada - 0.15) == (0, [])
    vermelho, escuros = onde_fica_a_seta(entrada + 0.3)
    assert vermelho > 0 and not escuros
    # 5,5 s de vídeo: depois do fim do arquivo, já na volta repetida da seta.
    vermelho, escuros = onde_fica_a_seta(foto_s + 5.5)
    assert vermelho > 0.02 and not escuros


def test_foto_do_comeco_e_capa_dos_avisos_no_fundo_preto(tmp_path):
    # Escolha do Rafael (29/10, P72): o app usa o primeiro quadro como capa na grade do perfil,
    # e o número de visualizações, em letras brancas, some num fundo branco.
    capa = na_tela_menor(edicao_video.capa_com_avisos(_foto_jpg())).convert("RGB")
    # O alto e o pé da capa, fora da foto e dos avisos: onde a grade põe o número.
    assert max(capa.getpixel((360, 20))) < 20 and max(capa.getpixel((360, 1250))) < 20
    if not shutil.which("ffmpeg"):
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), foto.read_bytes(), str(destino)) == ""
    quadro = tmp_path / "quadro.ppm"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", "0.5", "-i", str(destino), "-frames:v", "1", str(quadro)],
                   check=True)
    with na_tela_menor(quadro) as imagem:
        tela = imagem.convert("RGB")
    # A foto quadrada fica no meio da tela; acima e abaixo dela, o fundo preto.
    assert max(tela.getpixel((360, 60))) < 30 and max(tela.getpixel((360, 1220))) < 30
    vermelho, _, azul = tela.getpixel((360, 640))
    assert azul > 120 and vermelho < 90


def _foto_jpg():
    import io

    from PIL import Image
    saida = io.BytesIO()
    Image.new("RGB", (800, 800), (200, 120, 40)).save(saida, "JPEG")
    return saida.getvalue()


def test_capa_da_bebida_alcoolica_tem_a_foto_e_os_tres_avisos(monkeypatch, tmp_path):
    # Escolha do Rafael (26/10, P43): os avisos da Shopee na capa, que é o começo do vídeo.
    capa = na_tela_menor(edicao_video.capa_com_avisos(_foto_jpg())).convert("RGB")
    assert capa.size == edicao_video.TELA
    meio = (edicao_video.AREA_DA_FOTO[0] + edicao_video.AREA_DA_FOTO[1]) // 2
    assert capa.getpixel((360, meio)) == (200, 120, 40) or max(abs(a - b) for a, b in zip(
        capa.getpixel((360, meio)), (200, 120, 40))) < 8
    cima, baixo = edicao_video.AREA_DOS_AVISOS
    faixa = [capa.getpixel((x, y)) for x in range(0, 720, 4) for y in range(cima, baixo, 4)]
    assert sum(1 for p in faixa if max(p) < 40) > len(faixa) * 0.6       # a faixa preta
    assert sum(1 for p in faixa if min(p) > 200) > 50                     # as letras brancas
    assert edicao_video.capa_com_avisos(b"nao e imagem") is None
    # Na edição, a capa abre o vídeo no lugar da foto.
    comandos = _programas(monkeypatch)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(tmp_path / "v.mp4"), _foto_jpg(), str(destino), avisos=True) == ""
    ffmpeg = _edicoes(comandos)[0]
    assert ffmpeg[ffmpeg.index("-i") + 1].endswith("capa.png")
    comandos.clear()
    # Sem os avisos, a abertura é a foto do anúncio em tela cheia, montada à parte: a foto que vai
    # ao ffmpeg é a da miniatura, com a moldura (P115), e a do começo vai sem ela (P119).
    assert edicao_video.editar(str(tmp_path / "v.mp4"), _foto_jpg(), str(destino)) == ""
    ffmpeg = _edicoes(comandos)[0]
    assert ffmpeg[ffmpeg.index("-i") + 1].endswith("capa.png")


def test_edicao_de_verdade_da_bebida_alcoolica_abre_com_os_avisos(tmp_path):
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), _foto_jpg(), str(destino), avisos=True) == ""

    def faixa_escura(segundo):
        quadro = tmp_path / f"quadro_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            tela = imagem.convert("RGB")
        cima, baixo = edicao_video.AREA_DOS_AVISOS
        pontos = [tela.getpixel((x, y)) for x in range(0, 720, 8) for y in range(cima + 10, baixo - 10, 8)]
        return sum(1 for p in pontos if max(p) < 60) / len(pontos)

    # O primeiro quadro (a capa) tem a faixa dos avisos; o vídeo depois da foto, não.
    assert faixa_escura(0) > 0.5 and faixa_escura(2.5) < 0.1

def test_video_sem_som_sai_sem_som(monkeypatch, tmp_path):
    comandos = _programas(monkeypatch, audio="")
    assert edicao_video.editar("video.mp4", b"foto", str(tmp_path / "r.mp4")) == ""
    ffmpeg = comandos[-1]
    assert "anullsrc" not in " ".join(ffmpeg) and "[a]" not in ffmpeg


def test_sem_foto_foto_que_nao_abre_ou_ffmpeg_falhou_nao_deixa_arquivo(monkeypatch, tmp_path):
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar("video.mp4", None, destino) == "a foto do anúncio não veio"
    # Uma imagem que não abre prenderia o ffmpeg em laço: nem chega a ele (só a medida do som do vídeo, P222 1).
    comandos = _programas(monkeypatch, largura_da_foto="0")
    assert edicao_video.editar("video.mp4", b"x", destino) == "a foto do anúncio não é uma imagem que abre"
    assert comandos and all(c[0] == "ffprobe" for c in comandos if c not in _medidas_do_som(comandos))
    _programas(monkeypatch, codigo_ffmpeg=1)
    assert edicao_video.editar("video.mp4", b"foto", destino) == "o ffmpeg falhou (código 1)"
    assert not os.path.exists(destino)


def _medidas_do_som(comandos):
    """Os comandos do ffmpeg que só medem o volume do som do vídeo (videos.volume_do_som, P222 1)."""
    return [c for c in comandos if c[0] == "ffmpeg" and "loudnorm=print_format=json" in c]


def _edicoes(comandos):
    """Os comandos do ffmpeg que editam o vídeo, sem os que só medem o som."""
    return [c for c in comandos if c[0] == "ffmpeg" and c not in _medidas_do_som(comandos)]


def test_ganho_do_som_leva_ao_volume_das_musicas_com_teto_na_subida():
    # Escolha do Rafael (13/11, P222 1): todo vídeo editado sai no volume das nossas músicas (-16 LUFS), sem
    # estourar; o baixinho sobe no máximo 10 dB, e a diferença que não se ouve (menos de 1 dB) fica como veio.
    ganho = edicao_video.ganho_do_som
    assert (ganho(-20.0), ganho(-10.0), ganho(-30.0), ganho(-16.5), ganho(-15.2), ganho(-14.9), ganho(None)) == (
        4.0, -6.0, 10.0, 0.0, 0.0, -1.1, 0.0)


def test_editar_iguala_o_volume_do_som_e_o_registro_conta(monkeypatch, tmp_path):
    # P222 1: a edição mede o som do vídeo e o leva ao volume das nossas músicas; com a música de fundo (o vídeo
    # mudo, P55), ela é o som, e nada é medido. O que vai ao ar anota quanto o som subiu ou desceu.
    import registro_processos as rp
    pedidos, medidos = [], []
    monkeypatch.setattr(edicao_video.videos, "volume_do_som", lambda video, *a, **k: medidos.append(video) or -26.0)
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura",
                        lambda video, foto, destino, *args, **opcoes: pedidos.append(opcoes.get("ganho")) or "")
    anotado = {}
    assert edicao_video.editar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), anotar=anotado) == ""
    assert pedidos == [10.0] and anotado["volume"] == {"medido": -26.0, "ganho": 10.0}
    medidos.clear()
    assert edicao_video.editar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), musica="m.m4a") == ""
    assert pedidos[-1] == 0.0 and medidos == []
    # No que vai ao ar (o Editor 2 e o Editor 1 de reserva), o registro diz quanto o som subiu ou desceu.
    montados, _editados = _versoes_de_mentira(monkeypatch)
    volumes = [{"medido": -26.0, "ganho": 10.0}, {"medido": -9.0, "ganho": -7.0}, {"medido": -15.6, "ganho": 0.0}]

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        if anotar is not None:
            anotar["volume"] = volumes.pop(0)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")[0] == ""
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")[0] == ""
    _o_editor_2_nao_sai(monkeypatch)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")[1] == edicao_video.SO_COM_O_EDITOR_1
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_VOLUME, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        ("subiu", "+10.0 dB (no limite da subida); o som estava em -26.0 LUFS"),
        ("desceu", "-7.0 dB; o som estava em -9.0 LUFS"),
        ("ficou como veio", "+0.0 dB; o som estava em -15.6 LUFS")]


def test_a_foto_do_comeco_fica_1_5_s_com_o_giro_inteiro_em_cima_dela(monkeypatch, tmp_path):
    # Escolha do Rafael (13/11, P221 1): o Giro que o robô põe no começo do vídeo cai entre uns 0,7 e 1,1 s; a foto
    # fica 1,5 s, com o Giro inteiro em cima dela, e o vídeo do criador começa meio segundo antes dos 2 s de antes.
    assert 1.1 < edicao_video.SEGUNDOS_DA_FOTO == 1.5 < edicao_video.SEGUNDOS_DA_FOTO_SEM_ANOTACAO == 2.0
    comandos = _programas(monkeypatch)
    monkeypatch.setattr(edicao_video.videos, "volume_do_som", lambda video, *a, **k: None)
    assert edicao_video.editar("video.mp4", _foto_jpg(), str(tmp_path / "r.mp4")) == ""
    texto = " ".join(_edicoes(comandos)[-1])
    # A foto e o silêncio dela (o som do vídeo começa depois da foto), os dois com 1,5 s.
    assert "-loop 1 -t 1.5 -i" in texto and "-t 1.5 -i anullsrc" in texto
    # O Editar ✏️ de um rascunho refaz a foto com o tempo com que ele foi feito.
    assert edicao_video.editar("video.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), segundos=2.0) == ""
    assert "-loop 1 -t 2.0 -i" in " ".join(_edicoes(comandos)[-1])


def test_o_rascunho_guarda_o_tempo_da_foto_e_o_editar_refaz_com_ele(monkeypatch, tmp_path):
    # P221 1: o rascunho guarda o tempo da foto do começo; o Editar ✏️ refaz o vídeo com ele, e o rascunho de antes
    # da P221 1, que não o guardou, com os 2 s com que foi feito.
    import json
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    pedidos = []

    def editar_2(video, foto, destino, *args, segundos=None, **opcoes):
        pedidos.append(segundos)
        return "", {"textos": ["Bolsa"], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    anotado = {}
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa", anotar=anotado)[0] == ""
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert guardado["segundos_da_foto"] == 1.5
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado)[0] == ""
    de_antes = {chave: valor for chave, valor in guardado.items() if chave != "segundos_da_foto"}
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, de_antes)[0] == ""
    # O que vai ao ar usa o tempo de agora (o editar põe SEGUNDOS_DA_FOTO no lugar do None).
    assert pedidos == [None, 1.5, 2.0]


def test_ffmpeg_que_demora_demais_desiste(monkeypatch, tmp_path):
    def run(comando, **kwargs):
        if comando[0] == "ffprobe":
            return SimpleNamespace(returncode=0, stdout="800\n")
        raise subprocess.TimeoutExpired(comando, kwargs.get("timeout"))

    monkeypatch.setattr(edicao_video.videos.subprocess, "run", run)
    assert edicao_video.editar("video.mp4", b"foto", str(tmp_path / "r.mp4")).startswith("o ffmpeg passou de")


def _fontes_de_mentira(monkeypatch, candidatos, fonte_do_robo="autorais"):
    """O exemplo com as fontes de mentira ({fonte: [(id, arquivo, link, legenda)]}) e a foto e o nome fixos."""
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {"fonte": fonte_do_robo})
    monkeypatch.setattr(edicao_video.assistente, "candidatos_nao_usados", lambda fonte: candidatos.get(fonte, []))
    monkeypatch.setattr(edicao_video.ps, "foto_do_produto",
                        lambda video: None if "sem-foto" in video["link"] else b"foto")
    monkeypatch.setattr(edicao_video.ps, "nome_do_produto", lambda video: "Copo Térmico")
    editados = []
    monkeypatch.setattr(edicao_video, "editar", lambda video, foto, destino: editados.append(video) or "")
    return editados


def _exemplo_simples():
    """O exemplo com o Editor 1 só (sem IA nem versões): a escolha do vídeo é a mesma dos dois editores."""
    return edicao_video._exemplo("ids", lambda arquivo, link, foto: (
        edicao_video.editar(arquivo, foto, "exemplo.mp4"), None))[:2]


def test_exemplo_usa_o_proximo_video_do_robo_com_arquivo_link_e_foto(monkeypatch, tmp_path):
    sem_arquivo, com_foto = str(tmp_path / "sumiu.mp4"), str(tmp_path / "a.mp4")
    open(com_foto, "wb").close()
    editados = _fontes_de_mentira(monkeypatch, {"autorais": [
        ("1", sem_arquivo, "https://s.shopee.com.br/a", ""), ("2", com_foto, None, ""),
        ("3", com_foto, "https://s.shopee.com.br/sem-foto", ""), ("4", com_foto, "https://s.shopee.com.br/b", "")]})
    assert _exemplo_simples() == ("Copo Térmico", "")
    assert editados == [com_foto]


def test_cada_exemplo_mostra_um_video_novo_e_recomeca_no_fim(monkeypatch, tmp_path):
    # Pedido do Rafael (25/10): cada toque em Ver Exemplo da Edição mostra um vídeo novo, o
    # próximo que o robô pegaria para postar (a fonte do robô primeiro), sem postar.
    videos = {nome: str(tmp_path / f"{nome}.mp4") for nome in ("v1", "v2", "a1")}
    for caminho in videos.values():
        open(caminho, "wb").close()
    editados = _fontes_de_mentira(monkeypatch, {
        "viral": [("viral:1", videos["v1"], "https://s.shopee.com.br/1", ""),
                  ("viral:2", videos["v2"], "https://s.shopee.com.br/2", "")],
        "autorais": [("a1", videos["a1"], "https://s.shopee.com.br/3", "")]}, fonte_do_robo="viral")
    for _ in range(4):
        assert _exemplo_simples()[0] == "Copo Térmico"
    assert editados == [videos["v1"], videos["v2"], videos["a1"], videos["v1"]]


def test_exemplo_sem_video_diz_o_motivo(monkeypatch):
    _fontes_de_mentira(monkeypatch, {})
    nome, motivo = _exemplo_simples()
    assert nome is None and motivo == "nenhum vídeo com o arquivo e o link no servidor agora"


def test_exemplo_procura_nas_outras_fontes_quando_a_do_robo_so_tem_ver_produtos(monkeypatch, tmp_path):
    # 25/10: os próximos do Viral eram quase todos de Ver Produtos (sem uma foto só) e os dois
    # com foto já tinham sido mostrados; o exemplo olhava só os 10 primeiros do Viral e falhava.
    arquivo = str(tmp_path / "v.mp4")
    open(arquivo, "wb").close()
    viral = [(f"viral:{i}", arquivo, f"https://s.shopee.com.br/sem-foto-{i}", "") for i in range(12)]
    editados = _fontes_de_mentira(monkeypatch, {"viral": viral, "autorais": [
        ("a1", arquivo, "https://s.shopee.com.br/a1", "")]}, fonte_do_robo="viral")
    fotos = []
    monkeypatch.setattr(edicao_video.ps, "foto_do_produto",
                        lambda video: fotos.append(video["link"]) or (None if "sem-foto" in video["link"] else b"foto"))
    assert _exemplo_simples() == ("Copo Térmico", "")
    assert editados == [arquivo] and fotos[-1].endswith("/a1")
    assert len(fotos) == edicao_video.VIDEOS_POR_FONTE + 1
    # Os sem foto ficam lembrados: o toque seguinte não pergunta de novo à API por eles.
    fotos.clear()
    _exemplo_simples()
    assert not [link for link in fotos if "sem-foto-0" in link]


def test_sem_video_novo_com_foto_recomeca_pelos_ja_mostrados(monkeypatch, tmp_path):
    arquivo = str(tmp_path / "v.mp4")
    open(arquivo, "wb").close()
    editados = _fontes_de_mentira(monkeypatch, {"viral": [
        ("viral:1", arquivo, "https://s.shopee.com.br/1", ""),
        ("viral:2", arquivo, "https://s.shopee.com.br/sem-foto-2", "")]}, fonte_do_robo="viral")
    for _ in range(3):
        assert _exemplo_simples() == ("Copo Térmico", "")
    assert len(editados) == 3
    assert db.ler_config(edicao_video.CHAVE_EXEMPLOS, {})["ids"] == ["viral:1"]


def test_so_videos_sem_foto_diz_que_nenhum_tem_a_foto(monkeypatch, tmp_path):
    arquivo = str(tmp_path / "v.mp4")
    open(arquivo, "wb").close()
    _fontes_de_mentira(monkeypatch, {"viral": [("viral:1", arquivo, "https://s.shopee.com.br/sem-foto-1", "")]},
                       fonte_do_robo="viral")
    for _ in range(2):
        nome, motivo = _exemplo_simples()
        assert nome is None and motivo.startswith("nenhum dos próximos vídeos tem a foto do anúncio")


# --- Editor 2 (pedido do Rafael, 27/10: o Editor 1 sem as partes paradas, com trechos
# acelerados e uma câmera lenta curta, e os textos da tela; só no exemplo até ele escolher) ---

def _movimentos(*partes):
    """Movimento de mentira, 10 medidas por segundo: partes = [(segundos, quanto mexe)]."""
    return [quanto for segundos, quanto in partes for _ in range(round(segundos * 10))]


def _remontado(trechos):
    return sum((fim - inicio) / velocidade for inicio, fim, velocidade in trechos)


def test_ritmo_tira_o_parado_acelera_o_calmo_e_poe_camera_lenta_na_acao():
    movimentos = _movimentos((3, 0.1), (4, 6.0), (3, 2.0), (2, 9.0), (3, 6.0))
    trechos = edicao_video.ritmo(movimentos, 15)
    # Os 3 s parados do começo saem inteiros; o resto fica, na ordem.
    assert trechos[0][0] == 3.0 and trechos[-1][1] == 15
    assert all(trechos[i][1] <= trechos[i + 1][0] for i in range(len(trechos) - 1))
    velocidades = {v for *_, v in trechos}
    assert velocidades == {1.0, edicao_video.ACELERADO, edicao_video.CAMERA_LENTA}
    # A câmera lenta fica no segundo de mais ação (de 10 a 12 s) e dura 1 s.
    lentos = [(inicio, fim) for inicio, fim, v in trechos if v == edicao_video.CAMERA_LENTA]
    assert len(lentos) == 1 and 10 <= lentos[0][0] and lentos[0][1] <= 12 and lentos[0][1] - lentos[0][0] == 1
    # O calmo (de 7 a 10 s) vai acelerado, num trecho só.
    acelerados = [(inicio, fim) for inicio, fim, v in trechos if v == edicao_video.ACELERADO]
    assert len(acelerados) == 1 and 7 <= acelerados[0][0] and acelerados[0][1] <= 10
    # Nenhum trecho normal ou acelerado com menos de 1,5 s: o ritmo não fica soluçando.
    assert all(fim - inicio >= edicao_video.TRECHO_MINIMO for inicio, fim, v in trechos
               if v != edicao_video.CAMERA_LENTA and fim != 15)


def test_ritmo_nao_corta_parado_curto_nem_deixa_o_video_curto_demais():
    # Meio segundo parado no meio só acelera, não sai.
    trechos = edicao_video.ritmo(_movimentos((4, 5.0), (0.5, 0.1), (4.5, 5.0)), 9)
    assert trechos[0][0] == 0 and trechos[-1][1] == 9 and _remontado(trechos) > 8
    # 7 s parados num vídeo de 10 s: cortar deixaria 3 s. O vídeo fica com 8 s ou mais.
    trechos = edicao_video.ritmo(_movimentos((7, 0.1), (3, 5.0)), 10)
    assert _remontado(trechos) >= edicao_video.MINIMO_DO_REMONTADO
    # Sem medição (o vídeo não abriu no ffmpeg), fica inteiro como está.
    assert edicao_video.ritmo([], 12) == [(0.0, 12, 1.0)] and edicao_video.ritmo([1.0], 0) == []


def test_textos_um_de_cada_vez_e_o_que_nao_cabe_sai():
    horarios = edicao_video.horarios_dos_textos(["nome", "vantagem", "chamada"], 12)
    assert [t for t, *_ in horarios] == ["nome", "vantagem", "chamada"]
    assert all(fim - inicio <= edicao_video.SEGUNDOS_DE_CADA_TEXTO for _, inicio, fim in horarios)
    assert all(horarios[i][2] < horarios[i + 1][1] for i in range(2)) and horarios[-1][2] <= 12
    # Vídeo curto: cada texto precisa de 1,5 s; o do fim sai primeiro.
    assert [t for t, *_ in edicao_video.horarios_dos_textos(["nome", "vantagem", "chamada"], 4)] == ["nome", "vantagem"]
    assert edicao_video.horarios_dos_textos(["nome"], 1) == []


def test_a_chamada_do_video_comprido_fica_perto_do_fim():
    # O relógio de 46 s de 27/12/2026: a chamada saiu aos 34 s, e os 12 últimos ficaram sem texto nenhum.
    partes, perto = ["frase", None, "chamada"], edicao_video.CHAMADA_PERTO_DO_FIM
    antes, (inicio, fim) = edicao_video.horarios_dos_textos(partes, 46.5)[0], edicao_video.horarios_dos_textos(partes, 46.5)[1][1:]
    assert antes == ("frase", 0.3, 3.3) and (inicio, fim) == (46.5 - perto, 46.5 - perto + edicao_video.SEGUNDOS_DE_CADA_TEXTO)
    # Nos curtos, como sempre: aos 2/3 do vídeo.
    assert edicao_video.horarios_dos_textos(partes, 15)[1][1:] == (10.3, 13.3)
    assert estilos_da_edicao.tempo_da_chamada({"chamada": "Toque aqui"}, 46.5) == (inicio - edicao_video.ENTRE_OS_TEXTOS,
                                                                                  fim + edicao_video.ENTRE_OS_TEXTOS)
    assert estilos_da_edicao._hora_da_chamada(46.5) == inicio


def test_chamada_para_o_produto_no_lugar_do_preco(monkeypatch):
    # Escolha do Rafael (29/10, P80): o preço ficava parado no vídeo e não batia com o do cartão
    # do app (o do Pix, mais baixo). No lugar dele, uma chamada para o produto anexado embaixo,
    # que a IA escreve para cada vídeo, numa caixa vermelha (03/11, P140 2); o preço e o desconto
    # ficam só no cartão, sempre atualizados.
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"nome": "Copo Térmico", "vantagem": "Mantém gelado", '
                '"chamada": "Toque no produto aqui embaixo 👇 #oferta", "lugar": "alto"}')

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    textos = edicao_video.textos_da_tela("v.mp4", "Copo Térmico Inox 500 ml")
    assert textos["chamada"] == "Toque no produto aqui embaixo" and len(textos["chamada"]) <= edicao_video.MAXIMO_DA_CHAMADA
    assert "\"chamada\"" in pedidos[0] and "aqui embaixo" in pedidos[0] and "fora da Shopee" in pedidos[0]
    assert "sem preço, desconto" in pedidos[0] and not hasattr(edicao_video, "texto_do_preco")

    with na_tela_menor(edicao_video.letreiro(textos["chamada"], edicao_video.FUNDO_DA_CHAMADA,
                                                     edicao_video.LUGARES_DOS_TEXTOS["alto"][2])) as imagem:
        # Dentro da caixa do alto, com o fundo transparente em volta e o vermelho do destaque.
        assert imagem.mode == "RGBA" and imagem.width <= 720 and imagem.getpixel((0, 0))[3] == 0
        vermelho, verde, _azul, opaco = imagem.getpixel((imagem.width // 2, 8))
        assert opaco > 150 and vermelho > 180 and verde < 120


def test_chamada_vai_vermelha_e_em_caixa_alta_nas_mesmas_linhas():
    # Vídeos do Rafael das 00:32 e 00:36 de 03/11 (P140 2): a última mensagem, a chamada para o
    # produto, chamava pouco a atenção no laranja; vai numa caixa vermelha, com o texto em CAIXA
    # ALTA, e cabe nas mesmas 2 linhas da caixa do alto (a letra desce um pouco mais que a dos
    # outros textos, porque a maiúscula é mais larga).
    assert edicao_video.FUNDO_DA_CHAMADA[:3] == edicao_video.VERMELHO_DO_DESTAQUE
    assert edicao_video.LARANJA_DA_SHOPEE != edicao_video.VERMELHO_DO_DESTAQUE
    _x, _topo, largura, linhas = edicao_video.LUGARES_DOS_TEXTOS["alto"]
    chamada = "Garanta sua garrafa na Shopee!"
    caixa = edicao_video.letreiro_da_chamada(chamada, largura, linhas)
    assert caixa == edicao_video.letreiro(chamada.upper(), edicao_video.FUNDO_DA_CHAMADA, largura, linhas,
                                          edicao_video.LETRA_MENOR_DA_CHAMADA)
    assert caixa != edicao_video.letreiro(chamada, edicao_video.FUNDO_DA_CHAMADA, largura, linhas)
    with na_tela_menor(caixa) as imagem:
        menor = edicao_video.LETRA_MENOR_DA_CHAMADA
        # 2 linhas: a margem de 18 px em cima e embaixo e a altura de cada linha (1,25 da letra).
        assert imagem.height <= 2 * round(edicao_video.LETRA_DOS_TEXTOS[0] * 1.25) + 36
        assert imagem.height >= 2 * round(menor * 1.25) + 36 and imagem.width <= largura + 56
        r, g, b, opaco = imagem.getpixel((imagem.width // 2, 8))
        assert opaco > 150 and sum(abs(x - y) for x, y in zip((r, g, b), edicao_video.VERMELHO_DO_DESTAQUE)) < 30
    # No vídeo, a chamada vai por ela; o nome e a vantagem continuam no fundo escuro, como escritos.
    letreiros, textos = edicao_video._letreiros([("Copo Térmico", edicao_video.FUNDO_DOS_TEXTOS),
                                                 ("Mantém gelado", edicao_video.FUNDO_DOS_TEXTOS),
                                                 (chamada, edicao_video.FUNDO_DA_CHAMADA)], "alto", 30.0)
    assert textos == ["Copo Térmico", "Mantém gelado", chamada]
    assert letreiros[-1][0] == caixa
    assert letreiros[0][0] == edicao_video.letreiro("Copo Térmico", edicao_video.FUNDO_DOS_TEXTOS, largura, linhas)


def test_textos_da_ia_vem_limpos_e_curtos(monkeypatch):
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('ok {"nome": "Copo Térmico 🥤 de Inox Grande Premium Novo", '
                '"vantagem": "Mantém gelado o dia todo #top"}')

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    textos = edicao_video.textos_das_versoes("v.mp4", "Copo Térmico Marca X 500 ml")
    # A IA respondeu sem a frase do começo (P343 2): ela fica vazia, e a parte do começo vai com o nome.
    assert textos == {"nome": "Copo Térmico de Inox Grande", "vantagem": "Mantém gelado o dia todo top",
                      "gancho": "", "manchetes": "vidro"}
    assert "Copo Térmico Marca X 500 ml" in pedidos[0] and "marca" in pedidos[0]

    async def sem_resposta(video, prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", sem_resposta)
    assert edicao_video.textos_das_versoes("v.mp4", "Copo") == {}


def test_editor_2_de_verdade_e_o_video_original_sem_cortes_com_os_textos(tmp_path):
    # Pedido do Rafael (vídeo de 28/10): o 1º vídeo do Editor 2, o que vai ao ar, é o vídeo
    # original, inteiro e na velocidade dele, só com a foto, a miniatura, a seta e as legendas.
    if not shutil.which("ffmpeg"):
        assert edicao_video.editar_2(str(tmp_path / "nao_existe.mp4"), b"foto", str(tmp_path / "r.mp4"))[0] != ""
        return
    video = tmp_path / "v.mp4"
    # 3 s parados, 9 s mexendo e 3 s parados de novo, com som.
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xd0c0a0:size=360x640:rate=30:duration=3",
                    "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=9",
                    "-f", "lavfi", "-i", "color=c=0xa0c0d0:size=360x640:rate=30:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=15",
                    "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map", "3:a",
                    "-shortest", str(video)], check=True)
    destino = tmp_path / "editado.mp4"
    motivo, resumo = edicao_video.editar_2(str(video), _foto_jpg(), str(destino), "Copo Térmico", "",
                                           "Toque no produto aqui embaixo", lugar="meio")
    assert motivo == ""
    # Nada sai: o vídeo inteiro, mais a foto no começo.
    assert abs(edicao_video.videos.duracao(str(destino)) - (15 + edicao_video.SEGUNDOS_DA_FOTO)) < 0.3
    assert edicao_video.videos.tem_audio(str(destino))
    assert resumo["textos"] == ["Copo Térmico", "Toque no produto aqui embaixo"]

    def ponto(segundo, onde):
        quadro = tmp_path / f"quadro_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            return imagem.convert("RGB").getpixel(onde)

    caixa = (360, edicao_video.LUGARES_DOS_TEXTOS["meio"][1] + 6)
    # Os 3 s parados do começo e do fim continuam lá, com a cor deles.
    meio_da_tela = (360, 700)
    assert all(abs(a - b) < 30 for a, b in zip(ponto(2.5, meio_da_tela), (0xd0, 0xc0, 0xa0)))
    assert all(abs(a - b) < 30 for a, b in zip(ponto(16.5, meio_da_tela), (0xa0, 0xc0, 0xd0)))
    # O nome logo depois da foto (caixa escura) e a chamada na 2ª metade (caixa vermelha, P80 e P140 2).
    assert max(ponto(3.0, caixa)) < 80
    vermelho, verde, azul = ponto(11.0, caixa)
    assert vermelho > 180 and verde < 120 and azul < 100
    # Sem o lugar da IA, o texto vai no padrão: no alto, à esquerda, ao lado da miniatura (P46).
    motivo, resumo = edicao_video.editar_2(str(video), _foto_jpg(), str(destino), "Copo", "", "")
    x, topo, *_ = edicao_video.LUGARES_DOS_TEXTOS[edicao_video.LUGAR_PADRAO]
    assert motivo == "" and resumo["lugar"] == "alto" and max(ponto(2.8, (x + 12, topo + 6))) < 80


def test_remontar_sem_som_nao_mexe_no_som(monkeypatch, tmp_path):
    comandos = _programas(monkeypatch, audio="")
    trechos = [(0.0, 2.0, 1.0), (3.0, 5.0, 1.5)]
    assert edicao_video.videos.com_cortes_e_ritmo("v.mp4", trechos, str(tmp_path / "r.mp4")) == ""
    filtro = comandos[-1][comandos[-1].index("-filter_complex") + 1]
    assert "asplit" not in filtro and "atempo" not in filtro and "concat=n=2:v=1:a=0" in filtro
    assert "trim=start=3.000:end=5.000,setpts=(PTS-STARTPTS)/1.5" in filtro
    assert edicao_video.videos.com_cortes_e_ritmo("v.mp4", [], str(tmp_path / "r.mp4")) != ""


def test_exemplos_dos_dois_editores_tem_a_lista_propria_e_a_chamada_da_ia(monkeypatch, tmp_path):
    # Pedido do Rafael (27/10): dois editores, o 1 sem legendas e o 2 com legendas, cada um com o
    # vídeo completo e as versões; cada um com a lista própria dos vídeos já mostrados.
    videos = {nome: str(tmp_path / f"{nome}.mp4") for nome in ("v1", "v2")}
    for caminho in videos.values():
        open(caminho, "wb").close()
    _fontes_de_mentira(monkeypatch, {"viral": [
        ("viral:1", videos["v1"], "https://s.shopee.com.br/1", ""),
        ("viral:2", videos["v2"], "https://s.shopee.com.br/2", "")]}, fonte_do_robo="viral")
    monkeypatch.setattr(edicao_video, "_produto_do_link", lambda link: {"nome": "Copo Marca X", "preco": 39.9})
    versoes = [{"vantagem": "Tampa firme", "inicio": 4.0, "fim": 6.0, "chamada": "Veja aqui"}]
    monkeypatch.setattr(edicao_video, "textos_das_versoes", lambda video, nome, *_: {
        "nome": "Copo Térmico", "vantagem": "Gelado o dia todo", "chamada": "Toque no copo aqui embaixo",
        "versoes": versoes, "falas": [], "lugar": "meio"})
    pedidos, partes_do_completo = [], []

    def editar_1_e_versoes(video, foto, destino, versoes_da_ia=(), falas=None, miniatura=True, escolhas=None,
                           musica_da_ia=""):
        pedidos.append((1, video, list(versoes_da_ia), falas, miniatura))
        return "", {"versoes": []}

    def editar_2_e_versoes(video, foto, destino, nome="", vantagem="", versoes_da_ia=(), chamada="", falas=None,
                           lugar=None, miniatura=True, legendas=(), cor=None, escolhas=None, lugares=None,
                           por_cima=(), nos_momentos=None, musica_da_ia="", partes=None, vidro=False):
        pedidos.append((2, video, nome, vantagem, list(versoes_da_ia), chamada, lugar, miniatura))
        partes_do_completo.append(partes)
        return "", {"versoes": []}

    monkeypatch.setattr(edicao_video, "editar_1_e_versoes", editar_1_e_versoes)
    monkeypatch.setattr(edicao_video, "editar_2_e_versoes", editar_2_e_versoes)
    nome, motivo, resumo = edicao_video.exemplo_editor_1("exemplo.mp4")
    assert (nome, motivo) == ("Copo Térmico", "") and resumo["versoes_da_ia"] == 1 and resumo["lugar_da_ia"]
    nome, motivo, resumo = edicao_video.exemplo_editor_2("exemplo.mp4")
    # O Editor 1 já mostrou o v1; o Editor 2 tem a lista dele e começa pelo v1 também. Os textos ficam sempre no
    # alto, ao lado da miniatura (P220 1): o lugar que a IA deu só diz se o alto está livre.
    assert (nome, motivo) == ("Copo Térmico", "") and resumo["textos_da_ia"]
    inteira = edicao_video.LARGURA_DA_MINIATURA
    assert pedidos == [(1, videos["v1"], versoes, [], inteira),
                       (2, videos["v1"], "Copo Térmico", "Gelado o dia todo", versoes, "Toque no copo aqui embaixo",
                        "alto", inteira)]
    # O completo leva as partes da tela (P343 2): sem a frase do começo nos textos, os 3 de antes.
    assert partes_do_completo == [("Copo Térmico", "Gelado o dia todo", "Toque no copo aqui embaixo")]
    dados = db.ler_config(edicao_video.CHAVE_EXEMPLOS, {})
    assert dados["ids"] == ["viral:1"] and dados["ids_2"] == ["viral:1"]
    edicao_video.exemplo_editor_2("exemplo.mp4")
    assert pedidos[-1][1] == videos["v2"]
    # Escolha do Rafael (P52): o vídeo que já tem texto próprio na tela vai sem as nossas legendas.
    monkeypatch.setattr(edicao_video, "textos_das_versoes", lambda video, nome, *_: {
        "nome": "Presilha", "vantagem": "Firme", "versoes": versoes, "falas": [], "lugar": "alto",
        "texto_no_video": True})
    _, _, resumo = edicao_video.exemplo_editor_2("exemplo.mp4")
    assert pedidos[-1][-2] == edicao_video.SEM_LUGAR and resumo["texto_no_video"]
    # Escolha do Rafael (29/10, P81): o criador pôs coisa no canto da nossa miniatura, e os dois
    # exemplos vão sem ela, como o vídeo que vai ao ar; as nossas legendas continuam (P82).
    monkeypatch.setattr(edicao_video, "textos_das_versoes", lambda video, nome, *_: {
        "nome": "Cortina", "vantagem": "Tecido com relevo", "versoes": versoes, "falas": [], "lugar": "alto",
        "canto_ocupado": True})
    _, _, resumo = edicao_video.exemplo_editor_1("exemplo.mp4")
    assert pedidos[-1][0] == 1 and pedidos[-1][-1] == 0 and resumo["miniatura"] == 0
    _, _, resumo = edicao_video.exemplo_editor_2("exemplo.mp4")
    assert pedidos[-1][0] == 2 and pedidos[-1][-1] == 0 and pedidos[-1][-2] == "alto"
    assert resumo["miniatura"] == 0
    # Escolha do Rafael (29/10, P97): com a coisa dele logo abaixo do canto, os dois exemplos levam
    # a miniatura menor, como o vídeo que vai ao ar.
    monkeypatch.setattr(edicao_video, "textos_das_versoes", lambda video, nome, *_: {
        "nome": "Mercadinho", "vantagem": "Brincar de vender", "versoes": versoes, "falas": [], "lugar": "alto",
        "canto_ocupado": True, "por_cima": [(55.0, 95.0, 24.5, 30.0)]})
    for exemplo in (edicao_video.exemplo_editor_1, edicao_video.exemplo_editor_2):
        _, _, resumo = exemplo("exemplo.mp4")
        assert pedidos[-1][-1] == 132 and resumo["miniatura"] == 132


def test_onde_alguem_fala_o_ritmo_nao_corta_nao_acelera_nem_poe_camera_lenta():
    # Escolha do Rafael (P45, 27/10): no 1º exemplo, o começo da fala saiu junto com a parte
    # parada. 3 s parados com fala, 3 s calmos com fala, 2 s de ação com fala e 6 s de ação.
    movimentos = _movimentos((3, 0.1), (3, 2.0), (2, 9.0), (6, 6.0))
    com_fala = edicao_video.janelas_com_fala([(0.2, 7.9)], 14)
    trechos = edicao_video.ritmo(movimentos, 14, com_fala=com_fala)
    assert trechos[0][:2] == (0.0, 8.5) and trechos[0][2] == 1.0
    lentos = [(inicio, fim) for inicio, fim, v in trechos if v == edicao_video.CAMERA_LENTA]
    assert lentos and all(inicio >= 8.0 for inicio, _ in lentos)
    # Sem fala, os mesmos 3 s parados saem.
    assert edicao_video.ritmo(movimentos, 14)[0][0] == 3.0


def test_janelas_com_fala_pela_ia_com_folga_ou_pelo_som():
    # Pela IA: de 1,0 a 1,6 s, com 0,3 s de folga de cada lado (0,7 a 1,9 s).
    assert edicao_video.janelas_com_fala([(1.0, 1.6)], 5) == {1, 2, 3}
    assert edicao_video.janelas_com_fala([], 5) == frozenset()
    # Sem a IA (None): as janelas com som acima do silêncio, também música.
    volumes = [-100.0, -20.0, -55.0, -30.0]
    assert edicao_video.janelas_com_fala(None, 2, volumes) == {1, 3}


def test_ia_diz_onde_tem_fala_e_resposta_torta_vira_sem_resposta(monkeypatch):
    import api_gemini

    def responde(texto):
        async def analisar(video, prompt, imagens=None):
            return texto
        monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)

    responde('{"nome": "Copo", "vantagem": "", "falas": [[0.5, 3], [4, 6.5], [9, 8]]}')
    assert edicao_video.textos_das_versoes("v.mp4", "Copo") == {"nome": "Copo", "falas": [(0.5, 3.0), (4.0, 6.5)],
                                                                 "gancho": "", "manchetes": "vidro"}
    responde('{"nome": "Copo", "falas": []}')
    assert edicao_video.textos_das_versoes("v.mp4", "Copo")["falas"] == []
    responde('{"nome": "Copo", "falas": "o vídeo inteiro"}')
    assert "falas" not in edicao_video.textos_das_versoes("v.mp4", "Copo")
    # O lugar dos textos (P46 e P47): os de LUGARES_DOS_TEXTOS ou "nenhum"; o resto não vale.
    for lugar in ("meio", "esquerda", "direita", "nenhum"):
        responde('{"nome": "Copo", "lugar": "%s"}' % lugar)
        assert edicao_video.textos_das_versoes("v.mp4", "Copo")["lugar"] == lugar
    responde('{"nome": "Copo", "lugar": "embaixo"}')
    assert "lugar" not in edicao_video.textos_das_versoes("v.mp4", "Copo")


def test_volume_do_som_por_janela(tmp_path):
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    # 1 s de silêncio e 1 s de apito.
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:size=64x64:rate=10:duration=2",
                    "-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=8000:d=1",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1:sample_rate=8000",
                    "-filter_complex", "[1:a][2:a]concat=n=2:v=0:a=1[a]", "-map", "0:v", "-map", "[a]",
                    str(video)], check=True)
    volumes = edicao_video.videos.som_por_janela(str(video))
    # O AAC pode deixar um restinho depois do fim: as 4 primeiras janelas são as que contam.
    assert len(volumes) >= 4 and max(volumes[:2]) < edicao_video.SILENCIO < min(volumes[2:4])
    assert all(type(v) is float for v in volumes)
    sem_som = tmp_path / "mudo.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:size=64x64:rate=10:duration=1",
                    str(sem_som)], check=True)
    assert edicao_video.videos.som_por_janela(str(sem_som)) == []


def test_texto_da_tela_menor_cabe_ao_lado_da_miniatura():
    # Escolha do Rafael (P46, 27/10): a caixa grande cobria o produto; agora uns 7% da tela, e
    # no alto ela cabe à esquerda da miniatura, com folga.
    for texto in ("Confortável e cheio de estilo", "Cintura alta e ótima modelagem", "Aparador Buffet Retrô",
                  "Mantém a bebida gelada por 24 horas", "Toque no produto aqui embaixo"):
        for lugar, (x, topo, largura, linhas) in edicao_video.LUGARES_DOS_TEXTOS.items():
            with na_tela_menor(edicao_video.letreiro(texto, largura_maxima=largura,
                                                             linhas_maximas=linhas)) as imagem:
                assert imagem.width * imagem.height <= 0.08 * 720 * 1280, (texto, lugar)
                if lugar == "alto":
                    comeco_da_miniatura = edicao_video.CANTO_DA_MINIATURA[0] - edicao_video.LARGURA_DA_MINIATURA
                    assert x + imagem.width < comeco_da_miniatura - 10 and topo + imagem.height < 280
                if lugar in ("esquerda", "direita"):
                    # Nos lados (P47): estreita, longe do meio da tela, acima da seta e dos
                    # botões do app à direita.
                    topo_da_seta = edicao_video.CAIXA_DAS_SETINHAS[1]
                    assert imagem.width <= 0.34 * 720 and topo + imagem.height < topo_da_seta, (texto, lugar)


def test_seta_e_textos_dentro_do_que_o_app_mostra():
    # Escolha do Rafael (P71, vídeo de 28/10 às 23:20): no celular dele o app corta as bordas do
    # vídeo e a barra de busca cobria o alto da caixa do texto: os textos ficam dentro do que o app
    # mostra, abaixo da busca. A seta vermelha fica acima do cartão do produto, sem encostar nele: o cartão é do
    # app e muda de tamanho e de lugar em cada celular (P365 1, 05/12/2026).
    from PIL import Image, ImageSequence
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    with Image.open(edicao_video.SETA) as seta:
        volta = [na_tela_menor(q.convert("RGBA")) for q in ImageSequence.Iterator(seta)]
    caixas = [q.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox() for q in volta]
    largura, altura = volta[0].size
    quadros = [q.tobytes() for q in volta]
    # O pé da seta é o pé do vermelho dela (o contorno branco fica em volta), no ponto mais baixo da volta.
    vermelhos = [max((n // 4 // largura for n in range(0, len(q), 4)
                      if q[n + 3] > 200 and q[n] > 200 and q[n + 1] < 60 and q[n + 2] < 60), default=0)
                 for q in quadros]
    cx, cy = edicao_video.CENTRO_DA_SETA
    pe_da_seta = cy - altura // 2 + max(vermelhos)
    assert 60 <= edicao_video.CARTAO_DO_PRODUTO[1] - pe_da_seta <= 130
    assert cx - largura // 2 + min(c[0] for c in caixas if c) >= esquerda
    for texto in ("Óculos de Sol Hexagonal", "Mantém a bebida gelada por 24 horas", "Design elegante e moderno",
                  "Toque no produto aqui embaixo"):
        for lugar, (x, topo, largura_maxima, linhas) in edicao_video.LUGARES_DOS_TEXTOS.items():
            with na_tela_menor(edicao_video.letreiro(texto, largura_maxima=largura_maxima,
                                                             linhas_maximas=linhas)) as imagem:
                inicio = (720 - imagem.width) // 2 if x is None else (720 + x - imagem.width if x < 0 else x)
                assert esquerda + 10 <= inicio and inicio + imagem.width <= direita - 10, (texto, lugar)
                assert topo >= edicao_video.FIM_DA_BARRA_DE_BUSCA + 5, lugar


def test_editor_2_nos_lados_e_sem_lugar_livre_sem_texto(monkeypatch, tmp_path):
    # Escolha do Rafael (P47, 27/10): no vídeo do conjunto, o alto cobriu o rosto da modelo e
    # o meio cobriria o conjunto. A IA ganha os lados e, sem lugar livre, o vídeo vai sem texto.
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    monkeypatch.setattr(edicao_video.videos, "movimento", lambda video, por_segundo=10, timeout=120: [5.0] * 120)
    montados = _textos_montados(monkeypatch)
    destino = str(tmp_path / "r.mp4")

    motivo, resumo = edicao_video.editar_2("v.mp4", b"foto", destino, "Conjunto Corset e Saia", "Modelo elegante",
                                           "Confira no produto abaixo", lugar="nenhum")
    # Sem texto, o vídeo vai como no Editor 1.
    assert motivo == "" and montados == [] and resumo["textos"] == [] and resumo["lugar"] == "nenhum"

    # O lugar das caixas, sem o pulinho da entrada e da saída (P240 1), que tem os testes dele.
    monkeypatch.setattr(edicao_video, "com_pulinho", lambda letreiro: letreiro)
    edicao_video.editar_2("v.mp4", b"foto", destino, "Conjunto Corset e Saia", "", "Confira no produto abaixo",
                          lugar="esquerda")
    margem = edicao_video.LUGARES_DOS_TEXTOS["esquerda"][0]
    assert [(x, topo) for _, _, _, x, topo in montados[-1]] == [(margem, 400), (margem, 400)]

    edicao_video.editar_2("v.mp4", b"foto", destino, "Conjunto Corset e Saia", "", "Confira no produto abaixo",
                          lugar="direita")
    for imagem, _, _, x, topo in montados[-1]:
        # Encostado na direita: a caixa termina à mesma distância da borda que a da esquerda.
        assert topo == 400 and x + _medidas(imagem)[0] == 720 - margem


def test_texto_da_ia_comprido_nao_termina_em_palavra_de_ligacao():
    # Exemplo do Editor 2 de 27/10: a vantagem passou do limite e o corte deixou
    # "Caimento fluido e amarração na" na tela.
    corta = edicao_video._so_letras
    assert corta("Caimento fluido e amarração na cintura", 36) == "Caimento fluido e amarração"
    assert corta("Mantém gelado por muito tempo com tampa", 36) == "Mantém gelado por muito tempo"
    assert corta("Copo Térmico", 28) == "Copo Térmico"
    assert edicao_video.MAXIMO_DA_VANTAGEM == 36


def test_a_chamada_cortada_pelo_tamanho_fica_inteira(monkeypatch):
    # Exemplo de 27/12/2026: "Garanta o seu brinquedo anti", de "anti estresse", na caixa vermelha do fim.
    def chamada(texto):
        return edicao_video._vantagem_e_chamada({"chamada": texto}, {}).get("chamada")
    assert chamada("Garanta o seu brinquedo anti estresse") == "Garanta o seu brinquedo"
    assert chamada("Toque no produto e garanta a sua bolsa") == "Toque no produto"
    assert chamada("Clique no carrinho e leve o seu squishy") == "Clique no carrinho e leve o seu"
    assert chamada("Veja mais detalhes desse produto aqui embaixo") == "Veja mais detalhes"
    assert chamada("Leve para dentro da sua casa hoje o conforto") == "Leve para dentro da sua casa"
    assert chamada("Garanta sua bolsa de praia") == "Garanta sua bolsa de praia"
    # O que sobra curto demais dá lugar à de reserva; o texto que coube fica como veio.
    assert chamada("Garanta sua supermochilaimpermeável grande") == edicao_video.CHAMADA_DE_RESERVA
    assert chamada("Garanta já") == "Garanta já"


def test_o_texto_que_ninguem_entende_sai_na_revisao(monkeypatch, capsys):
    # Exemplos de 27/12/2026: "Cores intensas com acabamento", cortado antes do "brilhante", e "Garanta o seu brinquedo anti".
    import json
    import logging
    import re

    import api_gemini
    import registro_processos as rp
    ditos = []
    monkeypatch.setattr(logging, "disable", lambda *_a: None)

    async def revisar(prompt, imagens=None):
        assert '"sem_sentido"' in prompt and "Gíria, piada" in prompt
        textos = json.loads(re.search(r"\{.*\}", prompt, re.S).group(0))
        return json.dumps({**textos, "sem_sentido": [chave for chave, texto in textos.items() if texto in ditos]})
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", revisar)

    def revisado(**textos):
        return edicao_video._revisar_ortografia({"gancho": "Vai dar dó de dar", "nome": "Kit de gloss", **textos})
    ditos[:] = ["Cores intensas com acabamento"]
    textos = revisado(vantagem="Cores intensas com acabamento", chamada="Garanta o seu")
    assert (textos["vantagem"], textos["chamada"], textos["gancho"]) == ("", "Garanta o seu", "Vai dar dó de dar")
    ditos[:] = ["Garanta o seu brinquedo anti"]
    textos = revisado(vantagem="Macio de apertar", chamada="Garanta o seu brinquedo anti")
    assert (textos["vantagem"], textos["chamada"]) == ("Macio de apertar", edicao_video.CHAMADA_DE_RESERVA)
    # A frase do começo e o nome têm as conferências deles, e a revisão que não entende quase nada não vale.
    ditos[:] = ["Vai dar dó de dar"]
    assert revisado(vantagem="Macio", chamada="Garanta o seu")["gancho"] == "Vai dar dó de dar"
    ditos[:] = ["Macio", "Garanta o seu"]
    assert revisado(vantagem="Macio", chamada="Garanta o seu")["vantagem"] == "Macio"
    detalhes = [l[3] for l in rp.contagem("2000-01-01 00:00:00") if l[1] == edicao_video.PROCESSO_DA_ORTOGRAFIA]
    assert sorted(set(detalhes)) == ["nada a corrigir; 1 sem sentido", "nada a corrigir; 2 sem sentido, demais: ficam"]
    # A prova da revisão (video_ia.yml, textos-amostras com "revisao") diz a sem sentido que passou e a boa que saiu.
    ditos[:] = ["Garanta o seu brinquedo anti", "Vai dar dó de dar"]
    capsys.readouterr()
    assert edicao_video.main(["textos-amostras", "revisao"]) == 0
    dito = capsys.readouterr().out
    assert "Passaram: Fechando o teste com cheiro; tiradas por engano: Vai dar dó de dar" in dito
    assert "Amostra da revisão: 1 de 4 sem sentido achadas" in dito


def _no_original(trechos, segundo):
    """O segundo do vídeo original que a versão mostra no segundo dado dela."""
    for a, b, v in trechos:
        if segundo < (b - a) / v:
            return a + segundo * v
        segundo -= (b - a) / v
    return None


def test_versoes_seguem_do_gancho_e_cada_uma_tem_um_tamanho():
    # Escolha do Rafael (P49): nas versões do conjunto de jardim, todas voltavam ao começo do
    # vídeo depois do gancho e terminavam iguais, com o mesmo tamanho. Agora o 1º vídeo é o
    # completo (pedido de 27/10) e cada versão segue do seu gancho (o que vinha antes vai para
    # o fim), com um tamanho: uns 3/4 do completo e a mais curta.
    trechos = [(0.0, 8.0, 1.0), (8.0, 12.0, edicao_video.ACELERADO), (12.0, 20.0, 1.0)]
    inteira = edicao_video._segundos_remontados(trechos)
    # O 2º gancho começa a 2 s do começo do vídeo (onde o completo começa) e o 3º a 1 s do 1º:
    # não viram versão.
    versoes = edicao_video.planejar_versoes(trechos, [(13.0, 15.0), (2.0, 3.5), (14.0, 15.5), (6.0, 7.0)],
                                            frozenset())
    assert [v["gancho"] for v in versoes] == [0, 3]
    primeira, segunda = versoes
    assert primeira["trechos"] == [(13.0, 20.0, 1.0), (0.0, pytest.approx(7.0), 1.0)] and primeira["curta"]
    assert segunda["trechos"][:2] == [(6.0, 8.0, 1.0), (8.0, 12.0, edicao_video.ACELERADO)] and segunda["curta"]
    assert segunda["trechos"][2][0] == 12.0 and segunda["trechos"][2][1] == pytest.approx(12.0 + inteira * 0.5 - 2.0 - 4.0 / 1.5)
    tamanhos = [edicao_video._segundos_remontados(v["trechos"]) for v in versoes]
    assert tamanhos == pytest.approx([inteira * 0.75, inteira * 0.5])
    # Em nenhum segundo dois vídeos (o completo e as versões) mostram a mesma parte do vídeo.
    todos = [trechos] + [v["trechos"] for v in versoes]
    for n, uma in enumerate(todos):
        for outra in todos[n + 1:]:
            segundos = [t / 10 for t in range(int(min(tamanhos) * 10))]
            assert min(abs(_no_original(uma, t) - _no_original(outra, t)) for t in segundos) >= 2
    # Nenhum pedaço do vídeo aparece duas vezes na mesma versão.
    for versao in versoes:
        pedacos = sorted((a, b) for a, b, _ in versao["trechos"])
        assert all(pedacos[i][1] <= pedacos[i + 1][0] for i in range(len(pedacos) - 1))
    # Vídeo curto: nenhuma versão fica com menos de MINIMO_DO_REMONTADO.
    curtas = edicao_video.planejar_versoes([(0.0, 10.0, 1.0)], [(0.0, 2.0), (5.0, 7.0)], frozenset())
    assert [edicao_video._segundos_remontados(v["trechos"]) for v in curtas] == [edicao_video.MINIMO_DO_REMONTADO]


def test_versao_nao_abre_com_fala_nem_corta_a_fala_e_sem_gancho_so_o_completo():
    # P45: onde alguém fala, o vídeo fica inteiro e na ordem; o gancho nunca tem fala, e o corte
    # do fim de uma versão mais curta não cai no meio de uma fala: ela fica inteira.
    trechos = [(0.0, 12.0, 1.0)]
    com_fala = edicao_video.janelas_com_fala([(0.5, 3.0)], 12.0)
    versoes = edicao_video.planejar_versoes(trechos, [(1.0, 2.5), (6.0, 7.5)], com_fala)
    assert [v["gancho"] for v in versoes] == [1] and versoes[0]["trechos"] == [(6.0, 12.0, 1.0), (0.0, 3.5, 1.0)]
    com_fala = edicao_video.janelas_com_fala([(6.5, 8.0)], 20.0)
    _, segunda = edicao_video.planejar_versoes([(0.0, 20.0, 1.0)], [(3.0, 5.0), (17.0, 18.0)], com_fala)
    assert segunda["curta"] and segunda["trechos"] == [(17.0, 20.0, 1.0), (0.0, 8.5, 1.0)]
    # Gancho fora dos trechos (parte parada que saiu) ou curto demais não serve: só o completo.
    assert edicao_video.planejar_versoes([(0.0, 5.0, 1.0), (8.0, 12.0, 1.0)], [(5.2, 7.8), (3.0, 3.5)],
                                         frozenset()) == []
    assert edicao_video.planejar_versoes(trechos, [], frozenset()) == []


def test_versoes_da_ia(monkeypatch):
    import api_gemini

    def responde(texto):
        async def analisar(video, prompt, imagens=None):
            assert "o vídeo completo e versões diferentes dele" in prompt and "Bolsa" in prompt
            assert "pelo menos 3 segundos entre o começo do vídeo e o começo de um momento" in prompt
            return texto
        monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)

    responde('{"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "lugar": "esquerda", "falas": [], "versoes": ['
             '{"vantagem": "Várias cores", "inicio": 0.5, "fim": 2.5, "chamada": "Escolha a sua aqui embaixo"},'
             '{"vantagem": "Fechamento com zíper", "inicio": "6", "fim": 8, "chamada": "Toque no produto"},'
             '{"vantagem": "", "inicio": 9, "fim": 10}, {"vantagem": "Torta", "inicio": 5, "fim": 4},'
             '{"vantagem": "Leve", "inicio": 9, "fim": 11, "chamada": "Veja aqui"},'
             '{"vantagem": "Quarta", "inicio": 11, "fim": 12}]}')
    textos = edicao_video.textos_das_versoes("v.mp4", "Bolsa")
    assert textos["nome"] == "Bolsa de Palha" and textos["lugar"] == "esquerda" and textos["falas"] == []
    assert textos["vantagem"] == "Leve e resistente"
    assert [(v["vantagem"], v["inicio"], v["fim"], v["chamada"]) for v in textos["versoes"]] == [
        ("Várias cores", 0.5, 2.5, "Escolha a sua aqui embaixo"), ("Fechamento com zíper", 6.0, 8.0, "Toque no produto"),
        ("Leve", 9.0, 11.0, "Veja aqui")]
    responde("sem JSON")
    assert edicao_video.textos_das_versoes("v.mp4", "Bolsa") == {}


def _textos_montados(monkeypatch):
    """Os letreiros [(imagem, início, fim, x, y)] que a montagem recebeu, uma lista por vídeo com algum."""
    montados = []

    def editar(*partes, letreiros=(), **campos):
        if letreiros:
            montados.append(list(letreiros))
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    return montados


def _o_editor_2_nao_sai(monkeypatch):
    """A montagem com os textos por cima falha, e a do Editor 1 (sem eles) segue como estava."""
    de_antes = edicao_video.editar
    monkeypatch.setattr(edicao_video, "editar", lambda *partes, letreiros=(), **campos: (
        "o ffmpeg falhou" if letreiros else de_antes(*partes, **campos)))


def _versoes_de_mentira(monkeypatch, musicas=None):
    """
    Vídeo de 12 s com 4 s acelerados no meio, e o que o ffmpeg e o Editor 1 receberam (em
    musicas, se vier, a música de fundo de cada vídeo editado).
    """
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    monkeypatch.setattr(edicao_video, "ritmo", lambda movimentos, duracao, por_segundo=10, com_fala=frozenset(): [
        (0.0, 4.0, 1.0), (4.0, 8.0, edicao_video.ACELERADO), (8.0, 12.0, 1.0)])
    monkeypatch.setattr(edicao_video.videos, "movimento", lambda video, por_segundo=10, timeout=120: [])
    montados, editados = [], []

    def com_cortes_e_ritmo(video, trechos, destino, letreiros=(), espera=300):
        montados.append((list(trechos), len(letreiros)))
        return ""

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        editados.append((os.path.basename(video), os.path.basename(destino)))
        if letreiros:
            # O vídeo inteiro, com os textos na mesma gravação da capa.
            montados.append(([(0.0, 12.0, 1.0)], len(letreiros)))
        if musicas is not None:
            musicas.append(os.path.basename(musica) if musica else None)
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_cortes_e_ritmo", com_cortes_e_ritmo)
    monkeypatch.setattr(edicao_video, "editar", editar)
    return montados, editados


VERSOES_DA_IA = [{"vantagem": "Fechamento com zíper", "inicio": 9.0, "fim": 10.5, "chamada": "Toque no produto"},
                 {"vantagem": "Várias cores", "inicio": 4.5, "fim": 6.0, "chamada": "Escolha a sua"}]


def test_editor_1_entrega_o_original_e_as_versoes_remontadas_sem_textos(monkeypatch, tmp_path):
    # Pedidos do Rafael (27/10): o Editor 1 sem legendas entrega o vídeo completo e as versões,
    # cada uma seguindo do seu momento e com um tamanho (P49). (Vídeo de 28/10, 00:12) o mesmo
    # padrão do Editor 2: o original sem cortes e as versões remontadas, só sem legendas.
    montados, editados = _versoes_de_mentira(monkeypatch)
    motivo, resumo = edicao_video.editar_1_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), VERSOES_DA_IA, falas=[])
    # O original vai inteiro direto ao Editor 1; as versões são remontadas antes.
    assert motivo == "" and editados == [("v.mp4", "exemplo_1.mp4"), ("remontado_2.mp4", "exemplo_2.mp4"),
                                         ("remontado_3.mp4", "exemplo_3.mp4")]
    # As mesmas versões do Editor 2 (o trecho calmo acelerado), sem nenhum texto por cima.
    montados_1 = list(montados)
    montados.clear()
    edicao_video.editar_2_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), "Bolsa de Palha", "Leve",
                                    VERSOES_DA_IA, "Garanta a sua aqui embaixo", falas=[], lugar="alto")
    assert [m[0] for m in montados_1] == [m[0] for m in montados[1:]]
    assert [m[0][0] for m in montados_1] == [(9.0, 12.0, 1.0), (4.5, 8.0, edicao_video.ACELERADO)]
    assert [m[1] for m in montados_1] == [0, 0]
    assert all(not v["textos"] for v in resumo["versoes"]) and resumo["inteiro"] == 12.0
    assert resumo["remontagem"]["acelerados"] == 1
    assert [(v["gancho"], v["curta"]) for v in resumo["versoes"]] == [
        (None, False), ((9.0, 10.5), True), ((4.5, 6.0), True)]
    assert [v["remontado"] for v in resumo["versoes"]] == [
        12.0, pytest.approx(9.0), pytest.approx(edicao_video.MINIMO_DO_REMONTADO)]
    assert [v["vantagem"] for v in resumo["versoes"]] == ["", "Fechamento com zíper", "Várias cores"]
    # Sem momento que sirva, só o original: o próprio vídeo com o Editor 1, sem remontar.
    montados.clear()
    editados.clear()
    _, resumo = edicao_video.editar_1_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), [], falas=[])
    assert montados == [] and editados == [("v.mp4", "exemplo_1.mp4")]
    assert [v["gancho"] for v in resumo["versoes"]] == [None]


def test_editor_2_entrega_o_completo_e_cada_versao_com_os_textos_dela(monkeypatch, tmp_path):
    # Pedidos do Rafael (27/10): o Editor 2 com legendas entrega o vídeo completo e as versões;
    # (vídeo de 28/10) o 1º é o vídeo original, sem cortes nem mudança de velocidade, só com as
    # edições; as versões é que são modificadas.
    montados, editados = _versoes_de_mentira(monkeypatch)
    motivo, resumo = edicao_video.editar_2_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), "Bolsa de Palha",
                                           "Leve e resistente", VERSOES_DA_IA, "Garanta a sua aqui embaixo", falas=[],
                                           lugar="alto")
    assert motivo == "" and [e[1] for e in editados] == ["exemplo_1.mp4", "exemplo_2.mp4", "exemplo_3.mp4"]
    # O 1º é o vídeo inteiro, numa parte só e na velocidade dele, com os 3 textos.
    assert montados[0] == ([(0.0, 12.0, 1.0)], 3)
    # As versões são remontadas (o trecho calmo acelerado) e abrem no seu momento.
    assert [m[0][0] for m in montados[1:]] == [(9.0, 12.0, 1.0), (4.5, 8.0, edicao_video.ACELERADO)]
    assert [m[1] for m in montados[1:]] == [3, 3]
    # Até uns 3/4 e 1/2 do vídeo original (12 s), nunca menos de 8 s.
    assert [edicao_video._segundos_remontados(m[0]) for m in montados[1:]] == [
        pytest.approx(9.0), pytest.approx(edicao_video.MINIMO_DO_REMONTADO)]
    completo, segunda, terceira = resumo["versoes"]
    assert resumo["inteiro"] == 12.0 and completo["remontado"] == 12.0
    # O que a remontagem muda nas versões, para a legenda delas.
    assert resumo["remontagem"]["acelerados"] == 1 and resumo["remontagem"]["cortado"] == 0
    # O preço não entra mais (P80): o original fecha com a chamada da IA para o produto.
    assert completo["gancho"] is None and completo["textos"] == [
        "Bolsa de Palha", "Leve e resistente", "Garanta a sua aqui embaixo"]
    # Nas versões, a vantagem do gancho abre e a chamada da versão fecha.
    assert segunda["textos"] == ["Fechamento com zíper", "Bolsa de Palha", "Toque no produto"]
    assert terceira["textos"][0] == "Várias cores" and terceira["textos"][-1] == "Escolha a sua"
    assert segunda["gancho"] == (9.0, 10.5) and segunda["curta"] and not completo["curta"]
    # Sem lugar livre (P47), todos vão sem os textos.
    montados.clear()
    _, resumo = edicao_video.editar_2_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), "Bolsa", "Leve",
                                      VERSOES_DA_IA, "Garanta a sua aqui embaixo", falas=[], lugar="nenhum")
    # O original vai direto ao Editor 1 (sem texto, nada a pôr por cima); as versões, sem texto.
    assert [m[1] for m in montados] == [0, 0] and all(v["textos"] == [] for v in resumo["versoes"])
    # Os textos ficam sempre no alto (P220 1): com o alto fora da lista da IA (o produto ou um rosto ali na maior
    # parte do vídeo), nem o completo nem as versões os levam, mesmo com o meio livre.
    montados.clear()
    _, resumo = edicao_video.editar_2_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), "Bolsa", "Leve",
                                                VERSOES_DA_IA, "Garanta a sua aqui embaixo", falas=[], lugar="alto",
                                                lugares=["meio"])
    assert [m[1] for m in montados] == [0, 0] and all(v["textos"] == [] for v in resumo["versoes"])
    assert resumo["nao_entraram"] == {"pelo_criador": 0, "pelo_produto": 3}


def test_unboxing_vai_com_a_musica_no_lugar_do_som_e_sem_a_legenda_da_fala(monkeypatch, tmp_path):
    # Escolha do Rafael (19/11, P256 2): o vídeo de IA de unboxing não tem fala; a música de fundo vai no lugar do
    # som, mesmo com o som da embalagem, e sem a legenda da fala. O vídeo com som de sempre continua sem a música.
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Sandália", "vantagem": "Confortável", "falas": [], "lugar": "alto"})
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    monkeypatch.setattr(edicao_video, "fala_no_som_baixinho", lambda video, ouviu_fala=False: ("", -14.0))
    repasses = []

    def editar_2(*args, **opcoes):
        repasses.append((args[8], opcoes["escolhas"]["legenda"]))
        return "", {"textos": ["Sandália"], "legendas": 0}

    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    destino = str(tmp_path / "r.mp4")
    anotado = {}
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Sandália", musica_no_lugar=True,
                                           anotar=anotado)[0] == ""
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Sandália")[0] == ""
    (musica, legenda), (sem_musica, com_legenda) = repasses
    assert musica and musica.endswith(".m4a") and legenda is False
    assert sem_musica is None and com_legenda is True
    # O Editar ✏️ do rascunho refaz com a mesma música e sem a legenda.
    assert anotado["refazer"]["musica"] and anotado["refazer"]["escolhas"]["legenda"] is False


def _textos_da_tela(monkeypatch, textos):
    """A IA de mentira dos textos da tela; devolve os nomes de produto que ela recebeu."""
    pedidos = []
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, *_: pedidos.append(nome) or dict(textos))
    return pedidos


def test_o_que_vai_ao_ar_e_o_completo_do_editor_2_com_as_legendas(monkeypatch, tmp_path):
    # Escolhas do Rafael (28/10, P50 e o vídeo seguinte): os rascunhos do robô e o modo
    # assistente vão com o vídeo original do Editor 2 (a foto, a miniatura, a seta e as
    # legendas, sem cortes); as versões modificadas ficam só no exemplo.
    montados, editados = _versoes_de_mentira(monkeypatch)
    pedidos = _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente",
                                            "chamada": "Garanta a sua aqui embaixo", "falas": [], "lugar": "alto"})
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa Palha Marca X") == (
        "", edicao_video.COM_LEGENDAS, "")
    # Um vídeo só: a remontagem inteira com o nome, a vantagem e a chamada, e o Editor 1 por cima.
    assert pedidos == ["Bolsa Palha Marca X"]
    # O vídeo original inteiro, sem cortes nem mudança de velocidade (pedido do Rafael, 28/10).
    assert montados == [([(0.0, 12.0, 1.0)], 3)]
    assert editados == [("v.mp4", "rascunho.mp4")]
    # Sem lugar livre do produto e do rosto (P47), o alto, lugar fixo dos textos (P220 1), também não está: o
    # Editor 2 vai sem os textos, e o registro diz por quê.
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve", "falas": [], "lugar": "nenhum"})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.SEM_O_LUGAR_FIXO)
    # Escolha do Rafael (P52): o vídeo que já tem texto próprio na tela vai sem as nossas legendas.
    montados.clear()
    _textos_da_tela(monkeypatch, {"nome": "Presilha", "vantagem": "Firme", "lugar": "alto", "texto_no_video": True})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Presilha") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.TEXTO_JA_NO_VIDEO)
    assert montados == []
    # Sem a resposta da IA, o vídeo vai sem os textos (o preço não entra mais, P80).
    _textos_da_tela(monkeypatch, {})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.SEM_OS_TEXTOS_DA_IA)
    assert montados == []


def test_sem_o_editor_2_o_que_vai_ao_ar_e_o_editor_1(monkeypatch, tmp_path):
    # Escolha do Rafael (28/10, P51): se o Editor 2 não sai, o vídeo vai com o Editor 1 (foto,
    # miniatura e seta, sem legendas), e o detalhe diz por quê.
    montados, editados = _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    _o_editor_2_nao_sai(monkeypatch)
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa") == (
        "", edicao_video.SO_COM_O_EDITOR_1, "o Editor 2 não saiu: o ffmpeg falhou")
    assert editados == [("v.mp4", "rascunho.mp4")]

    # Um erro no meio do Editor 2 também.
    def quebra(*args, **kwargs):
        raise RuntimeError("quebrou")
    monkeypatch.setattr(edicao_video, "editar_2", quebra)
    editados.clear()
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa") == (
        "", edicao_video.SO_COM_O_EDITOR_1, "o Editor 2 não saiu: erro (RuntimeError)")
    assert editados == [("v.mp4", "rascunho.mp4")]


def test_sem_a_foto_nada_vai_ao_ar_e_a_ia_nem_e_chamada(monkeypatch, tmp_path):
    _programas(monkeypatch)
    pedidos = _textos_da_tela(monkeypatch, {"nome": "Bolsa"})
    motivo, _, _ = edicao_video.editar_para_postar("v.mp4", None, str(tmp_path / "r.mp4"), "Bolsa")
    assert motivo == "a foto do anúncio não veio" and pedidos == [] and not os.path.exists(tmp_path / "r.mp4")


def test_bebida_alcoolica_vai_ao_ar_com_os_avisos_no_editor_2_e_no_editor_1(monkeypatch, tmp_path):
    # Escolha do Rafael (26/10, P43): a capa com os avisos abre o vídeo, com o Editor 2 também.
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Vinho Tinto", "vantagem": "Encorpado", "falas": [], "lugar": "alto"})
    avisos = []

    def editar(video, foto, destino, com_avisos=False, musica=None, capa=None, miniatura=True,
               outras_fotos=(), rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        avisos.append(com_avisos)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vinho", avisos=True)[1] == (
        edicao_video.COM_LEGENDAS + edicao_video.COM_OS_AVISOS)
    _o_editor_2_nao_sai(monkeypatch)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vinho", avisos=True)[1] == (
        edicao_video.SO_COM_O_EDITOR_1 + edicao_video.COM_OS_AVISOS)
    assert avisos == [True, True]


def test_textos_da_tela_pede_so_o_do_video_completo(monkeypatch):
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"nome": "Copo Térmico", "vantagem": "Mantém gelado 🧊", "lugar": "meio", '
                '"capa": "Copo sempre gelado", "textos_do_video": [{"inicio": 0, "fim": 9}]}')

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 10.0)
    textos = edicao_video.textos_da_tela("v.mp4", "Copo Marca X")
    assert textos == {"nome": "Copo Térmico", "vantagem": "Mantém gelado", "lugar": "meio", "texto_no_video": True,
                      "parte_com_texto": 0.9, "capa": "Copo sempre gelado", "gancho": "", "manchetes": "vidro"}
    assert "Copo Marca X" in pedidos[0] and "versoes" not in pedidos[0] and "textos_do_video" in pedidos[0]
    # O vídeo com texto próprio na tela fica sem lugar para as nossas legendas (P52); os outros, sempre no alto
    # (P220 1), e o lugar único que a IA dava antes da P212 1 só diz se o alto está livre.
    assert edicao_video.lugar_dos_textos(textos) == edicao_video.SEM_LUGAR
    assert edicao_video.lugar_dos_textos({"lugar": "meio", "texto_no_video": False}) == "alto"
    assert edicao_video.lugares_dos_textos({"lugar": "meio"}) == ["meio"]
    assert edicao_video.lugares_dos_textos({"lugar": edicao_video.SEM_LUGAR}) == []
    assert edicao_video.lugares_dos_textos({}) is None


def test_chamada_fala_do_cupom_do_video_enquanto_ele_vale(monkeypatch, tmp_path):
    # Escolha do Rafael (26/11/2026, P313 1): enquanto o cupom de frete grátis exclusivo para vídeo vale, a chamada
    # fala dele, sem prometer mais do que ele diz; só a chamada, e o registro conta se a IA falou dele.
    import api_gemini
    import registro_processos as rp
    cupom = "o cupom de frete grátis da Shopee exclusivo para a compra feita pelo vídeo, sem valor mínimo"
    sem, com = edicao_video.prompt_dos_textos("Meia"), edicao_video.prompt_dos_textos("Meia", cupom=cupom)
    assert cupom not in sem and "sem prometer mais do que o cupom diz" not in sem
    assert com.index('- "chamada"') < com.index(cupom) < com.index("Regras da Shopee Vídeo")
    assert "única exceção à regra de não falar de promoção" in com and "o nome, a vantagem e a capa" in com
    pedidos, chamadas = [], iter(["Frete grátis pelo vídeo", "Confira aqui embaixo"])

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"nome": "Meia Térmica", "vantagem": "Aquece o pé", "capa": "Meia quentinha", '
                f'"chamada": "{next(chamadas)}"}}')

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 10.0)
    sem_miniatura = edicao_video.SEM_MINIATURA
    assert edicao_video.textos_da_tela("v.mp4", "Meia", sem_miniatura, cupom=cupom)["chamada"] == (
        "Frete grátis pelo vídeo")
    assert edicao_video.textos_da_tela("v.mp4", "Meia", sem_miniatura, cupom=cupom)["chamada"] == "Confira aqui embaixo"
    assert all(cupom in pedido for pedido in pedidos)
    linhas = sorted((l[2], l[3], l[5]) for l in rp.contagem("2000-01-01 00:00:00")
                    if l[1] == edicao_video.PROCESSO_DO_CUPOM_NA_CHAMADA)
    assert linhas == [("com o cupom", "", 1), ("sem o cupom", "a IA não falou do cupom na chamada", 1)]
    # A edição do rascunho passa o cupom à IA dos textos só quando ele vem.
    recebidos = []
    monkeypatch.setattr(edicao_video, "textos_da_tela",
                        lambda video, nome, lado, **opcoes: recebidos.append(opcoes.get("cupom", "")) or {})
    _versoes_de_mentira(monkeypatch)
    destino = str(tmp_path / "rascunho.mp4")
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Meia", cupom=cupom)
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Meia")
    assert recebidos == [cupom, ""]


def test_o_texto_perde_o_acento_que_a_palavra_nao_tem():
    # Num vídeo de protetor solar (01/01/2027), a pessoa diz "super fluido", e a legenda saiu "super fluído". A revisão da ortografia
    # pela IA não passa pelas legendas da fala: as palavras que ela mais erra assim são trocadas pelo próprio código.
    trecho = {"inicio": 5.95, "fim": 10.35, "texto": "Olha só como ele é super fluído e absorve na pele."}
    assert edicao_video._trecho_da_fala(trecho)[2] == "Olha só como ele é super fluido e absorve na pele."
    assert edicao_video._so_letras("FLUÍDO, Gratuíto e dois ítens", 200) == "FLUIDO, Gratuito e dois itens"
    assert edicao_video._so_letras("As jóias de côco", 200) == "As joias de coco"
    certo = "Construído com saída de água, distribuída em três níveis"                 # o acento certo fica
    assert edicao_video._so_letras(certo, 200) == certo


def test_texto_da_ia_com_letra_fora_do_portugues_e_corrigido_ou_sai(monkeypatch):
    # 30/10: a capa com chamada saiu com "Por dentro tem pelüia bem macia" (o certo é pelúcia), e o
    # Rafael recusou o rascunho. Letra que não existe no português faz a IA reescrever só o texto;
    # sem conserto, o texto sai (a capa de sempre), e o registro anota.
    import api_gemini
    import registro_processos as rp
    correcoes = []

    async def analisar(video, prompt, imagens=None):
        return ('{"nome": "Meia-Calça Térmica", "vantagem": "Por dentro tem pelüia bem macia", '
                '"chamada": "Confira aqui embaixo", "capa": "Meia-calça quentinha"}')

    async def corrigir(prompt, imagens=None):
        if prompt.startswith("Revise a ortografia"):
            return None
        correcoes.append(prompt)
        return correcoes_da_ia.pop(0)

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", corrigir)
    correcoes_da_ia = ['"Por dentro tem pelúcia bem macia"']
    textos = edicao_video.textos_da_tela("v.mp4", "Meia")
    assert textos["vantagem"] == "Por dentro tem pelúcia bem macia" and textos["nome"] == "Meia-Calça Térmica"
    assert len(correcoes) == 1 and "pelüia" in correcoes[0]
    # A correção que volta errada (ou nada) tira o texto: a vantagem não vai para a capa.
    correcoes_da_ia = ["Por dentro tem pelüia bem macia"]
    assert "vantagem" not in edicao_video.textos_da_tela("v.mp4", "Meia")
    correcoes_da_ia = [None]
    assert "vantagem" not in edicao_video.textos_da_tela("v.mp4", "Meia")
    linhas = [(l[2], l[5]) for l in rp.contagem("2000-01-01 00:00:00")
              if l[1] == edicao_video.PROCESSO_DA_ORTOGRAFIA and l[2] in ("corrigida", "texto tirado")]
    assert sorted(linhas) == [("corrigida", 1), ("texto tirado", 2)]
    assert edicao_video.letras_fora_do_portugues("Ação, pão e crème") == ["è"]
    assert edicao_video.letras_fora_do_portugues("Mantém gelado o dia todo, 100% à prova") == []
    assert edicao_video.letras_fora_do_portugues("Qualidade de 1ª linha, nº 1") == []
    assert "ortografia" in edicao_video.PROMPT_DOS_TEXTOS and "ortografia" in edicao_video.PROMPT_DAS_VERSOES


def test_revisao_pega_o_erro_so_com_letras_do_portugues(monkeypatch):
    # Pedido do Rafael (30/10): pegar também o erro feito só com letras do português (o acento que
    # falta, a letra trocada), que a conferência das letras não vê. Uma chamada de texto revisa
    # todos os textos do vídeo de uma vez, e fica só a revisão que mexeu na ortografia.
    import json
    import re

    import api_gemini
    import registro_processos as rp
    pedidos = []
    revisoes = {"Garrafa Termica": "Garrafa Térmica", "Mantem gelado o dia todo": "Mantém gelado o dia todo",
                "Toque no produtu": "Toque no produto",
                "Gelada por horas": "Compre agora a melhor garrafa do Brasil"}

    async def analisar(video, prompt, imagens=None):
        return ('{"nome": "Garrafa Termica", "vantagem": "Mantem gelado o dia todo", "chamada": "Veja aqui embaixo", '
                '"capa": "Garrafa bem gelada", '
                '"versoes": [{"vantagem": "Gelada por horas", "inicio": 1, "fim": 3, "chamada": "Toque no produtu"}]}')

    async def revisar(prompt, imagens=None):
        pedidos.append(prompt)
        textos = json.loads(re.search(r"\{.*\}", prompt, re.S).group(0))
        return json.dumps({chave: revisoes.get(texto, texto) for chave, texto in textos.items()}, ensure_ascii=False)

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", revisar)
    textos = edicao_video.textos_da_tela("v.mp4", "Garrafa 12 horas")
    assert (textos["nome"], textos["vantagem"], textos["chamada"]) == (
        "Garrafa Térmica", "Mantém gelado o dia todo", "Veja aqui embaixo")
    assert len(pedidos) == 1 and pedidos[0].startswith("Revise a ortografia") and "Mantem gelado" in pedidos[0]
    # As versões do exemplo vão na mesma chamada; a revisão que muda a frase não vale.
    pedidos.clear()
    textos = edicao_video.textos_das_versoes("v.mp4", "Garrafa")
    assert len(pedidos) == 1 and textos["vantagem"] == "Mantém gelado o dia todo"
    assert [(v["vantagem"], v["chamada"]) for v in textos["versoes"]] == [("Gelada por horas", "Toque no produto")]
    # Sem resposta, os textos ficam como a IA os deu.
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", lambda prompt, imagens=None: _sem_resposta())
    assert edicao_video.textos_da_tela("v.mp4", "Garrafa 12 horas")["nome"] == "Garrafa Termica"
    linhas = [(l[2], l[3]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == edicao_video.PROCESSO_DA_ORTOGRAFIA]
    assert sorted(linhas) == [("revisada", "2 corrigido(s)"), ("revisada", "3 corrigido(s)"),
                              ("sem a revisão", "a IA não respondeu")]
    # Só a ortografia: palavra a mais, texto maior que o máximo, letra fora do português ou nada mudado não valem.
    assert edicao_video._so_ortografia("Mantem gelado", "Mantém gelado", 36) == "Mantém gelado"
    assert edicao_video._so_ortografia("Leve", "Leve e muito resistente", 36) == ""
    assert edicao_video._so_ortografia("Copo Termico de Inox Grande", "Copo Térmico de Inox Grandes", 27) == ""
    assert edicao_video._so_ortografia("pelucia macia", "pelüia macia", 36) == ""
    assert edicao_video._so_ortografia("Leve", "Leve", 36) == ""


async def _sem_resposta():
    return None


def test_remontar_pode_trocar_a_ordem_dos_trechos(tmp_path):
    # Os Editores 3 e 4 abrem cada versão com um momento do meio do vídeo: o ffmpeg monta na ordem da lista.
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:size=360x640:rate=30:duration=2",
                    "-f", "lavfi", "-i", "color=c=green:size=360x640:rate=30:duration=2",
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", str(video)], check=True)
    destino = tmp_path / "r.mp4"
    assert edicao_video.videos.com_cortes_e_ritmo(str(video), [(2.0, 4.0, 1.0), (0.0, 2.0, 1.0)], str(destino)) == ""

    def cor(segundo):
        quadro = tmp_path / f"q_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            return imagem.convert("RGB").getpixel((360, 640))
    vermelho, verde, _ = cor(0.5)
    assert verde > 100 and vermelho < 80
    vermelho, verde, _ = cor(3.0)
    assert vermelho > 150 and verde < 80



def test_legendas_seguidas_nao_ficam_juntas_no_quadro_da_troca(tmp_path):
    # Vídeo do Rafael das 14:47 de 10/11: na troca de uma legenda da fala para a seguinte, um quadro
    # mostrava as duas juntas, uma por cima da outra ("a priduradouroção"). A legenda acaba quando a
    # seguinte começa (letreiros_da_fala): no quadro desse instante, só a seguinte fica na tela.
    if not shutil.which("ffmpeg"):
        return
    import io

    from PIL import Image

    def quadrado(cor):
        saida = io.BytesIO()
        Image.new("RGBA", (60, 60), cor + (255,)).save(saida, "PNG")
        return saida.getvalue()
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=360x640:rate=30:duration=2",
                    str(video)], check=True)
    destino = tmp_path / "r.mp4"
    letreiros = [(quadrado((230, 20, 20)), 0.0, 1.0, 100, 100), (quadrado((20, 20, 230)), 1.0, 2.0, 300, 100)]
    assert edicao_video.videos.com_cortes_e_ritmo(str(video), [(0.0, 2.0, 1.0)], str(destino), letreiros) == ""

    def quadro(numero):
        saida = tmp_path / f"q{numero}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(destino), "-vf", f"select=eq(n\\,{numero})",
                        "-frames:v", "1", str(saida)], check=True)
        with na_tela_menor(saida) as imagem:
            return imagem.convert("RGB")
    antes, troca = quadro(29), quadro(30)                 # 30 quadros por segundo: o 30 é o de 1,0 s
    assert antes.getpixel((130, 130))[0] > 180 and antes.getpixel((330, 130))[2] < 180
    assert troca.getpixel((130, 130))[0] < 180 and troca.getpixel((330, 130))[2] > 180

def _caixa_vermelha(largura=300, altura=100):
    from PIL import Image
    saida = io.BytesIO()
    Image.new("RGBA", (videos.px(largura), videos.px(altura)), (230, 20, 20, 255)).save(saida, "PNG")
    return saida.getvalue()


def _quadros_do_pulinho(apng):
    """[(duração em ms, caixa visível no quadro, transparência no meio)] de cada quadro do APNG."""
    from PIL import Image
    quadros = []
    with Image.open(io.BytesIO(apng)) as imagem:
        for numero in range(imagem.n_frames):
            imagem.seek(numero)
            rgba = na_tela_menor(imagem.convert("RGBA"))
            quadros.append((imagem.info["duration"], rgba.getchannel("A").getbbox(),
                            rgba.getpixel((rgba.width // 2, rgba.height // 2))[3]))
    return quadros


def test_caixa_do_alto_entra_com_o_pulinho_e_sai_sumindo():
    # Escolha do Rafael (16/11, P240 1): a caixa nasce menor e transparente, passa um pouco do tamanho dela e
    # assenta em 0,25 s, fica parada no lugar de antes e sai sumindo e encolhendo em 0,2 s.
    caixa = _caixa_vermelha()
    assert not videos.animada(caixa)
    apng, inicio, fim, x, y = edicao_video.com_pulinho((caixa, 4.3, 7.3, 200, 300))
    assert videos.animada(apng) and (inicio, fim) == (4.3, 7.3)
    quadros = _quadros_do_pulinho(apng)
    assert sum(duracao for duracao, _, _ in quadros) == 3000
    duracoes = [duracao for duracao, _, _ in quadros]
    parada = duracoes.index(max(duracoes))
    # A caixa parada fica no mesmo lugar e do mesmo tamanho de antes.
    esquerda, topo, direita, baixo = quadros[parada][1]
    assert (x + esquerda, y + topo, direita - esquerda, baixo - topo) == pytest.approx((200, 300, 300, 100), abs=1)
    assert quadros[parada][2] == 255
    entrada, saida = quadros[:parada], quadros[parada + 1:]
    larguras = [caixa[2] - caixa[0] if caixa else 0 for _, caixa, _ in entrada]
    assert entrada[0][1] is None and entrada[1][2] < 255
    assert max(larguras) > 300 * 1.05 and larguras[1] < 300 * 0.75
    assert sum(duracao for duracao, _, _ in entrada) == pytest.approx(edicao_video.ENTRADA_DAS_CAIXAS * 1000, abs=20)
    # A saída: cada quadro mais transparente e menor, até o fim da janela.
    assert sum(duracao for duracao, _, _ in saida) == pytest.approx(edicao_video.SAIDA_DAS_CAIXAS * 1000, abs=40)
    transparencias = [meio for _, _, meio in saida]
    assert transparencias == sorted(transparencias, reverse=True) and transparencias[-1] < 80
    assert saida[-1][1][2] - saida[-1][1][0] < 300


def test_pulinho_na_janela_curta_cabe_nela():
    # A janela curta (o vídeo curto divide o tempo entre os textos) leva a entrada e a saída mais curtas.
    for janela in (0.5, 0.2):
        quadros = _quadros_do_pulinho(edicao_video.com_pulinho((_caixa_vermelha(), 1.0, 1.0 + janela, 0, 0))[0])
        assert sum(duracao for duracao, _, _ in quadros) == round(janela * 1000)


def test_editor_2_poe_o_pulinho_so_nas_caixas_do_alto(monkeypatch, tmp_path):
    # P240 1: o nome, a vantagem e a chamada entram com o pulinho; a legenda da fala, embaixo, fica parada.
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    montados = _textos_montados(monkeypatch)
    motivo, resumo = edicao_video.editar_2("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Copo Térmico",
                                           "Mantém gelado o dia todo", "Garanta o seu aqui embaixo", lugar="alto",
                                           legendas=[(1.0, 3.0, "Olha que lindo esse copo")])
    assert motivo == "" and len(resumo["textos"]) == 3 and resumo["legendas"] == 1
    animados = [videos.animada(imagem) for imagem, *_ in montados[0]]
    assert animados == [True, True, True, False]


def test_caixa_com_pulinho_no_video_de_verdade(tmp_path):
    # O ffmpeg lê o APNG com o tempo de cada quadro: antes do início, nada; logo depois, a caixa menor; no meio,
    # a caixa inteira no lugar dela; depois do fim, nada.
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:size=720x1280:rate=30:duration=3",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    destino = tmp_path / "r.mp4"
    letreiro = edicao_video.com_pulinho((_caixa_vermelha(), 1.0, 2.5, 200, 300))
    assert edicao_video.videos.com_cortes_e_ritmo(str(video), [(0.0, 3.0, 1.0)], str(destino), [letreiro]) == ""

    def vermelho(numero):
        saida = tmp_path / f"q{numero}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(destino), "-vf", f"select=eq(n\\,{numero})",
                        "-frames:v", "1", str(saida)], check=True)
        with na_tela_menor(saida) as imagem:
            return imagem.convert("RGB").getchannel("R").point(lambda v: 255 if v > 60 else 0).getbbox()
    assert vermelho(28) is None                                   # 0,93 s
    esquerda, topo, direita, baixo = vermelho(32)                 # 1,07 s: nascendo, menor
    assert direita - esquerda < 290 and 200 < esquerda
    assert vermelho(48) == (200, 300, 500, 400)                   # 1,6 s: parada, no lugar dela
    assert vermelho(77) is None                                   # 2,57 s


def test_as_musicas_de_fundo_estao_na_midia():
    # Escolhas do Rafael: as 3 músicas feitas pelo Claude do zero (28/10, P55: animada, calma e divertida), sem
    # música de ninguém, para os vídeos sem som, e mais 8, cada uma com o clima de outros tipos de vídeo (16/11,
    # P242 1).
    assert [nome for nome, _ in edicao_video.MUSICAS] == [
        "animada", "calma", "divertida", "romântica", "elegante", "energia", "tecnologia", "fofa", "aconchegante",
        "tropical", "mistério"]
    assert len({arquivo for _, arquivo in edicao_video.MUSICAS}) == len(edicao_video.MUSICAS)
    for _, arquivo in edicao_video.MUSICAS:
        caminho = os.path.join(edicao_video.PASTA_DA_MIDIA, arquivo)
        assert os.path.getsize(caminho) > 100_000


def test_video_sem_som_ganha_a_musica_da_vez_e_o_rodizio_anda(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    assert edicao_video.musicas_de_fundo("com_som.mp4", 3) == [None, None, None]
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    nomes = [edicao_video.musicas_de_fundo("mudo.mp4")[0][0] for _ in range(len(edicao_video.MUSICAS) + 1)]
    # O rodízio passa por todas, na ordem, e volta à 1ª.
    assert nomes == [nome for nome, _ in edicao_video.MUSICAS] + ["animada"]
    # Cada versão do exemplo leva outra música, a partir da da vez.
    assert [m[0] for m in edicao_video.musicas_de_fundo("mudo.mp4", 3)] == ["calma", "divertida", "romântica"]
    assert edicao_video.musicas_de_fundo("mudo.mp4")[0][1].endswith(os.path.join("midia", "musica_divertida.m4a"))
    # A vez fica junto da configuração, sem apagar o resto.
    assert db.ler_config("shopee_video", {})["edicao_ligada"]


def test_o_que_vai_ao_ar_sem_som_leva_a_musica_e_o_registro_diz(monkeypatch, tmp_path):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    musicas = []
    _versoes_de_mentira(monkeypatch, musicas)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa") == (
        "", edicao_video.COM_LEGENDAS + edicao_video.COM_MUSICA, "")
    assert musicas == ["musica_animada.m4a"]
    # Com som, nada muda.
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")[1] == edicao_video.COM_LEGENDAS
    assert musicas[-1] is None


def test_a_ia_escolhe_a_musica_e_o_rodizio_fica_para_quando_ela_nao_diz(monkeypatch):
    # Escolha do Rafael (16/11, P241 1): a música do vídeo sem som é a que a IA diz que combina com ele; sem a
    # resposta dela, a da vez no rodízio, que só anda quando é usado.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    anotado = {}
    assert edicao_video.musicas_de_fundo("mudo.mp4", anotar=anotado, escolhida="calma")[0][0] == "calma"
    assert anotado["musica"] == {"nome": "calma", "pela_ia": True}
    # As versões do exemplo levam as outras, na ordem depois da escolhida.
    assert [m[0] for m in edicao_video.musicas_de_fundo("mudo.mp4", 3, escolhida="divertida")] == [
        "divertida", "romântica", "elegante"]
    # Sem a resposta da IA (ou com uma que não é das nossas), a da vez: o rodízio não andou com as da IA.
    assert edicao_video.musicas_de_fundo("mudo.mp4", anotar=anotado, escolhida="")[0][0] == "animada"
    assert anotado["musica"] == {"nome": "animada", "pela_ia": False}
    assert edicao_video.musicas_de_fundo("mudo.mp4", escolhida="rock")[0][0] == "calma"
    # Com som, nada muda, e nada é anotado.
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    monkeypatch.setattr(edicao_video.videos, "volume_do_som", lambda video: -16.0)
    anotado = {}
    assert edicao_video.musicas_de_fundo("com_som.mp4", escolhida="calma", anotar=anotado) == [None]
    assert anotado == {}


def test_a_ia_diz_a_musica_pelo_clima_de_cada_uma():
    # P241 1: os dois pedidos que veem o vídeo (o do que vai ao ar e o do exemplo) trazem as nossas músicas com o
    # clima de cada uma, e a resposta vale só com um nome delas, mesmo com maiúscula ou o clima depois.
    nomes = [nome for nome, _ in edicao_video.MUSICAS]
    assert list(edicao_video.CLIMA_DAS_MUSICAS) == nomes
    for prompt in (edicao_video.prompt_dos_textos("Copo"), edicao_video.prompt_das_versoes("Copo")):
        assert '"musica": "..."' in prompt
        for nome, clima in edicao_video.CLIMA_DAS_MUSICAS.items():
            assert f"{nome} ({clima})" in prompt
    musica = edicao_video.musica_da_ia
    assert (musica("calma"), musica("Calma (lo-fi tranquilo)"), musica("DIVERTIDA."), musica("rock"), musica(None),
            musica(3), musica("a calma")) == ("calma", "calma", "divertida", "", "", "", "")
    assert edicao_video._nome_lugar_e_falas({"musica": "Animada"})["musica"] == "animada"
    # As novas, com acento no nome (P242 1), valem com ou sem ele na resposta.
    assert (musica("Romantica"), musica("romântica"), musica("misterio (pizzicato)"), musica("Aconchegante")) == (
        "romântica", "romântica", "mistério", "aconchegante")
    assert "musica" not in edicao_video._nome_lugar_e_falas({"musica": "sertanejo"})


def test_o_que_vai_ao_ar_leva_a_musica_da_ia_e_o_registro_diz_de_onde_veio(monkeypatch, tmp_path):
    # P241 1: no rascunho do robô e no modo assistente, o vídeo sem som leva a música que a IA escolheu; sem ela, a
    # da vez. O registro conta cada uma, com o nome da música.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    musicas = []
    _versoes_de_mentira(monkeypatch, musicas)
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    destino = str(tmp_path / "rascunho.mp4")
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve", "falas": [], "lugar": "alto",
                                  "musica": "divertida"})
    anotado = {}
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa", anotar=anotado)[0] == ""
    assert musicas == ["musica_divertida.m4a"] and anotado["refazer"]["musica"] == "divertida"
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve", "falas": [], "lugar": "alto"})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")[0] == ""
    assert musicas[-1] == "musica_animada.m4a"
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DA_MUSICA,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [(edicao_video.ESCOLHIDA_PELA_IA, "divertida"),
                                              (edicao_video.DA_VEZ_NO_RODIZIO, "animada")]


def test_exemplo_leva_a_musica_que_a_ia_escolheu(monkeypatch, tmp_path):
    # P241 1: no exemplo do painel, o vídeo completo sem som leva a música da IA, como o que vai ao ar.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    _versoes_de_mentira(monkeypatch, [])
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    destino = str(tmp_path / "exemplo.mp4")
    _motivo, resumo = edicao_video.editar_2_e_versoes("v.mp4", b"foto", destino, "Bolsa de Palha", "Leve", [],
                                                      "Garanta a sua", [], lugar="alto", musica_da_ia="calma")
    assert resumo["versoes"][0]["musica"] == "calma"
    _motivo, resumo = edicao_video.editar_1_e_versoes("v.mp4", b"foto", destino, [], [], musica_da_ia="divertida")
    assert resumo["versoes"][0]["musica"] == "divertida"


def test_som_baixo_demais_mesmo_com_a_subida_maxima():
    # Escolha do Rafael (16/11, P237 1): o som que, mesmo subindo os 10 dB, fica mais de 6 dB abaixo das nossas
    # músicas (-16 LUFS), ou seja, abaixo de -32 LUFS. O vídeo de IA da geladeira veio em -37,5.
    baixinho = edicao_video.baixinho_demais
    assert (baixinho(-37.5), baixinho(-32.1), baixinho(-32.0), baixinho(-26.0), baixinho(-9.0), baixinho(None)) == (
        True, True, False, False, False, False)


def test_video_baixinho_sem_fala_ganha_a_musica_e_o_com_fala_fica_com_o_som(monkeypatch):
    # P237 1: o vídeo em que ninguém fala e cujo som fica baixo demais ganha a música de fundo da vez, como o mudo; o
    # que tem fala (a IA ouviu, ou o reconhecimento de voz achou palavras) e o que não dá para ouvir ficam com o som.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    volume, palavras, ouvidos = [-37.5], [[]], []
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    monkeypatch.setattr(edicao_video.videos, "volume_do_som", lambda video, *a, **k: volume[0])
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: ouvidos.append(video) or palavras[0])
    anotado = {}
    assert edicao_video.musicas_de_fundo("ia.mp4", anotar=anotado)[0][0] == "animada"
    assert anotado == {"baixinho": {"fala": edicao_video.SEM_FALA_NO_SOM, "medido": -37.5},
                       "musica": {"nome": "animada", "pela_ia": False}}
    # Cada versão do exemplo leva a sua, como no mudo.
    assert [m[0] for m in edicao_video.musicas_de_fundo("ia.mp4", 2)] == ["calma", "divertida"]
    # A fala que a IA ouviu basta: o reconhecimento de voz nem é chamado.
    ouvidos.clear()
    anotado = {}
    assert edicao_video.musicas_de_fundo("fala.mp4", ouviu_fala=True, anotar=anotado) == [None]
    assert anotado["baixinho"]["fala"] == edicao_video.COM_FALA_NO_SOM and ouvidos == []
    # O reconhecimento de voz achou palavras: fica o som.
    palavras[0] = [(0.4, 0.8, "olha")]
    anotado = {}
    assert edicao_video.musicas_de_fundo("fala.mp4", anotar=anotado) == [None]
    assert anotado["baixinho"]["fala"] == edicao_video.COM_FALA_NO_SOM
    # Sem conseguir ouvir o vídeo, fica o som.
    palavras[0] = None
    anotado = {}
    assert edicao_video.musicas_de_fundo("v.mp4", anotar=anotado) == [None]
    assert anotado["baixinho"]["fala"] == edicao_video.SEM_OUVIR_A_FALA
    # O som que a subida máxima leva perto das músicas fica como estava, sem perguntar ao reconhecimento de voz.
    volume[0], palavras[0] = -30.0, []
    ouvidos.clear()
    anotado = {}
    assert edicao_video.musicas_de_fundo("v.mp4", anotar=anotado) == [None] and anotado == {} and ouvidos == []


def test_o_que_vai_ao_ar_baixinho_sem_fala_leva_a_musica_e_o_registro_diz(monkeypatch, tmp_path):
    # P237 1: no que vai ao ar (rascunho do robô e modo assistente), o vídeo baixinho sem fala sai com a música de
    # fundo, que o Editar ✏️ guarda; o registro diz se o som foi trocado pela música ou ficou, e por quê.
    import registro_processos as rp
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    musicas = []
    _versoes_de_mentira(monkeypatch, musicas)
    textos = {"nome": "Geladeira", "vantagem": "Espaçosa", "falas": [], "lugar": "alto"}
    _textos_da_tela(monkeypatch, textos)
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: False)
    monkeypatch.setattr(edicao_video.videos, "volume_do_som", lambda video, *a, **k: -37.5)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: [])
    destino, anotado = str(tmp_path / "rascunho.mp4"), {}
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Geladeira", anotar=anotado) == (
        "", edicao_video.COM_LEGENDAS + edicao_video.COM_MUSICA, "")
    assert musicas == ["musica_animada.m4a"] and anotado["refazer"]["musica"] == "animada"
    # Com alguém falando, o vídeo fica com o som dele (subindo o máximo, P222 1).
    _textos_da_tela(monkeypatch, dict(textos, falas=[(0.5, 2.0)], legendas=[(0.5, 2.0, "Olha essa geladeira")]))
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Geladeira")[1].startswith(
        edicao_video.COM_LEGENDAS)
    assert musicas[-1] is None
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_BAIXINHO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.TROCADO_PELA_MUSICA, "sem fala; o som estava em -37.5 LUFS"),
        (edicao_video.FICOU_O_SOM, "com fala; o som estava em -37.5 LUFS")]


def test_exemplo_sem_som_tem_uma_musica_em_cada_video(monkeypatch, tmp_path):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    musicas = []
    _versoes_de_mentira(monkeypatch, musicas)
    monkeypatch.setattr(edicao_video.videos, "mudo", lambda video: True)
    _, resumo = edicao_video.editar_1_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), VERSOES_DA_IA,
                                                falas=[])
    assert musicas == ["musica_animada.m4a", "musica_calma.m4a", "musica_divertida.m4a"]
    assert [v["musica"] for v in resumo["versoes"]] == ["animada", "calma", "divertida"]
    musicas.clear()
    _, resumo = edicao_video.editar_2_e_versoes("v.mp4", b"foto", str(tmp_path / "exemplo.mp4"), "Bolsa", "Leve",
                                                VERSOES_DA_IA, "Garanta a sua aqui embaixo", falas=[], lugar="alto")
    assert musicas == ["musica_calma.m4a", "musica_divertida.m4a", "musica_romantica.m4a"]
    assert [v["musica"] for v in resumo["versoes"]] == ["calma", "divertida", "romântica"]


def test_comando_com_musica_poe_ela_no_video_inteiro_em_laco(monkeypatch, tmp_path):
    comandos = _programas(monkeypatch, audio="")
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 10.0)
    assert edicao_video.editar("video.mp4", b"foto", str(tmp_path / "r.mp4"), musica="musica.m4a") == ""
    ffmpeg = comandos[-1]
    texto = " ".join(ffmpeg)
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    assert "-i musica.m4a" in texto and "anullsrc" not in texto
    # A música é a 5ª entrada (foto, vídeo, miniatura, seta), do começo da foto ao fim: 1,5 + 10 s (P221 1), em volta.
    assert ("[4:a]aresample=44100,aformat=channel_layouts=stereo,atrim=start=0,asetpts=PTS-STARTPTS,"
            "aloop=loop=-1:size=2000000000,atrim=0:11.500") in filtro
    assert "afade=t=in:d=0.3" in filtro and "afade=t=out:st=10.000:d=1.5[a]" in filtro
    assert "[1:a]" not in filtro and "[a]" in ffmpeg


def test_cada_musica_do_robo_tem_a_parte_cheia_anotada_e_comeca_nela():
    # 22/12/2026: a música começava pela introdução, uns 10 dB mais baixa e de até 22 s, e o vídeo de 10 a 15 s acabava
    # dentro dela.
    assert set(edicao_video.videos.MUSICA_CHEIA) == {arquivo for _nome, arquivo in edicao_video.MUSICAS}
    comando = edicao_video.videos.comando_foto_e_miniatura(
        foto="f.jpg", video="v.mp4", destino="d.mp4", segundos=2, miniatura=180, centro=(576, 128), com_audio=False,
        musica="midia/musica_calma.m4a", total=10.0)
    assert "atrim=start=6.154,asetpts" in comando[comando.index("-filter_complex") + 1]


def test_edicao_de_verdade_do_video_sem_som_sai_com_a_musica(tmp_path):
    if not shutil.which("ffmpeg"):
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    assert edicao_video.videos.mudo(str(video))
    destino = tmp_path / "editado.mp4"
    musica = os.path.join(edicao_video.PASTA_DA_MIDIA, "musica_calma.m4a")
    assert edicao_video.editar(str(video), foto.read_bytes(), str(destino), musica=musica) == ""
    assert not edicao_video.videos.mudo(str(destino))
    assert abs(edicao_video.videos.duracao(str(destino)) - (edicao_video.SEGUNDOS_DA_FOTO + 3.0)) < 0.3


# --- A capa com chamada (escolha do Rafael, 29/10, P76) ---

def _capa(chamada):
    return na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), chamada)).convert("RGB")


def _claros(imagem, caixa, passo=4):
    x1, y1, x2, y2 = caixa
    return sum(1 for x in range(x1, x2, passo) for y in range(y1, y2, passo) if min(imagem.getpixel((x, y))) > 200)


def _cor_de(imagem, ponto, cor):
    return max(abs(a - b) for a, b in zip(imagem.getpixel(ponto), cor)) < 8


def _pretos(imagem, caixa, passo=4):
    x1, y1, x2, y2 = caixa
    return all(max(imagem.getpixel((x, y))) < 20 for x in range(x1, x2, passo) for y in range(y1, y2, passo))


def test_capa_da_grade_com_a_frase_em_cima_e_so_o_fio_fino_embaixo():
    # Print da grade de 09/11: a frase no meio da faixa de baixo se misturava com o número de
    # visualizações ("▷ 9" encostado em "com rodinhas"). Escolha do Rafael (10/11, P188 2, a "3b"): a
    # frase vai numa faixa no alto do quadro, à esquerda da sacolinha, longe do número; a foto tampa o
    # que a grade mostra abaixo dela (P168 e P169 1), sem nada no preto do fundo (vídeo das 01:04 de
    # 07/11). Vídeo do Rafael das 11:54 de 10/11 (P196 1): embaixo, em vez da faixa grossa, só um fio
    # fino, como no vídeo aberto, e o número fica em cima da foto, como nos outros posts.
    capa = _capa("Organize sua cozinha")
    assert capa.size == edicao_video.TELA
    x1, cima, x2, baixo = edicao_video.lugar_da_foto()
    alto, pe_da_grade = edicao_video.GRADE_NO_CELULAR
    assert (x1, cima, x2, baixo) == (0, edicao_video.PE_DA_FAIXA_DE_CIMA, 720, edicao_video.PE_DA_FOTO_NA_GRADE)
    # O fio com uma vez e meia a grossura da P196 1 à vista na grade (print de 14/11, 09:34, P226 3): a grade corta
    # uns 6 px a mais embaixo, e ficam uns 15 px da cor.
    assert alto < cima < baixo < pe_da_grade and pe_da_grade - baixo == edicao_video.FIO_NA_GRADE == 21
    # A foto tampa o lugar todo, de uma beirada à outra.
    assert capa.crop((0, cima, 720, baixo)).tobytes() == edicao_video._foto_da_grade(_foto_jpg()).tobytes()
    # A faixa de cima vem do alto do quadro até a foto, e o fio de baixo vai da foto até o fim do
    # quadro, de uma beirada à outra; nada no preto do fundo.
    for ponto in [(0, 0), (719, 0), (0, cima - 1), (719, cima - 1), (360, alto - 30), (0, baixo), (719, baixo),
                  (360, baixo + 2), (3, pe_da_grade - 1), (716, 1279)]:
        assert _cor_de(capa, ponto, edicao_video.LARANJA_DA_SHOPEE), ponto
    assert not any(max(capa.getpixel((x, y))) < 20 for x in range(0, 720, 3) for y in range(0, 1280, 3))
    # As letras brancas só no retângulo da frase, na faixa de cima, no meio dele: à esquerda da
    # sacolinha e longe do número de visualizações, que fica embaixo, em cima da foto.
    esquerda, cima_das_letras, direita, pe_das_letras = edicao_video.lugar_das_letras_na_grade()
    sx1, _sy1, _sx2, sy2 = edicao_video.SACOLINHA_DA_GRADE
    _nx1, ny1, _nx2, ny2 = edicao_video.NUMERO_DA_GRADE
    assert alto < cima_das_letras and pe_das_letras < cima and direita < sx1 and sy2 < cima
    assert cima < ny1 and ny2 < baixo
    letras = [(x, y) for x in range(720) for y in range(0, cima) if min(capa.getpixel((x, y))) > 200]
    assert letras and _claros(capa, (0, cima, 720, 1280)) == 0
    xs, ys = [x for x, _y in letras], [y for _x, y in letras]
    assert esquerda - 1 <= min(xs) and max(xs) <= direita and cima_das_letras - 1 <= min(ys) and max(ys) <= pe_das_letras
    assert abs((min(xs) + max(xs)) / 2 - (esquerda + direita - 1) / 2) <= 3
    assert abs((min(ys) + max(ys)) / 2 - (cima_das_letras + pe_das_letras - 1) / 2) <= 3
    # Em duas linhas, na maior letra que cabe, até o teto (print de 07/11, 02:49); com a frase no meio
    # (P198 1), a de 20 letras fica um pouco menor que o teto, e a curta continua nele.
    fonte, linhas = edicao_video._quebra_da_grade("Organize sua cozinha", _fonte_da_capa(), direita - esquerda,
                                                  pe_das_letras - cima_das_letras)
    assert len(linhas) == 2 and 76 <= fonte.size < edicao_video.LETRAS_NA_GRADE[0]
    fonte, linhas = edicao_video._quebra_da_grade("Banho de verniz", _fonte_da_capa(), direita - esquerda,
                                                  pe_das_letras - cima_das_letras)
    assert len(linhas) == 2 and fonte.size == edicao_video.LETRAS_NA_GRADE[0]


def test_capa_da_grade_so_com_o_fio_fino_embaixo_e_o_numero_em_cima_da_foto():
    # Vídeo do Rafael das 11:54 de 10/11: "tanto a capa qnto o vídeo tivesse esse padrão com apenas um
    # fio pequeno embaixo, não pode destoar tanto assim não"; com as imagens das opções no print do
    # perfil, "P196 1". No pedaço que a grade mostra, a cor da faixa embaixo é só o fio (com uma vez e
    # meia a grossura da P196 1, pelo print de 14/11 às 09:34, P226 3); no lugar do número de
    # visualizações, a foto, como nos outros posts; e a foto quadrada tampa o lugar perdendo menos de 1%
    # de cada lado, sem esticar.
    alto, _pe_da_grade = edicao_video.GRADE_NO_CELULAR
    capa_png = edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha")
    grade = na_tela_menor(edicao_video.recorte_da_grade(capa_png)).convert("RGB")
    laranja = edicao_video.LARANJA_DA_SHOPEE
    linhas_na_cor = [y for y in range(edicao_video.PE_DA_FAIXA_DE_CIMA - alto, grade.height)
                     if all(_cor_de(grade, (x, y), laranja) for x in (0, 360, 719))]
    assert linhas_na_cor == list(range(grade.height - edicao_video.FIO_NA_GRADE, grade.height))
    nx1, ny1, nx2, ny2 = edicao_video.NUMERO_DA_GRADE
    assert all(_cor_de(grade, (x, y - alto), (200, 120, 40)) for x in range(nx1, nx2, 8) for y in range(ny1, ny2, 8))
    # A quadrada perde só uns 1% de cada lado: tampa sem esticar, com a mesma escala nos dois sentidos.
    x1, cima, x2, baixo = edicao_video.lugar_da_foto()
    escala = (baixo - cima) / 800
    assert edicao_video._foto_que_tampa(_foto_jpg(), x2 - x1, baixo - cima).size == (x2 - x1, baixo - cima)
    assert 0 < (800 * escala - (x2 - x1)) / 2 / (800 * escala) < 0.012


def test_capa_da_grade_sem_preto_com_a_faixa_e_o_fio_em_qualquer_foto():
    # Vídeo do Rafael das 01:04 de 07/11: "não é para ter nada de preto ali". Com a frase em cima
    # (P188 2), a faixa de cima vem do alto do quadro até a foto, e o fio de baixo (P196 1) vai da foto
    # até o fim do quadro, em qualquer formato de foto; a frase, em duas linhas grandes, no meio do
    # retângulo dela.
    import io

    from PIL import Image

    def foto(largura, altura):
        saida = io.BytesIO()
        Image.new("RGB", (largura, altura), (128, 128, 128)).save(saida, "PNG")
        return saida.getvalue()

    marrom = (124, 84, 56)
    _x1, cima, _x2, baixo = edicao_video.lugar_da_foto()
    for tamanho in ((800, 800), (800, 600), (600, 800), (1200, 500)):
        capa = na_tela_menor(edicao_video.capa_com_chamada(foto(*tamanho), "Potes para biscoitos",
                                                                   cor=marrom)).convert("RGB")
        # Nada no preto do fundo, no quadro todo.
        assert not any(max(capa.getpixel((x, y))) < 30 for x in range(0, 720, 2) for y in range(0, 1280, 2)), tamanho
        # A faixa e o fio nas beiradas do quadro, e a foto entre eles.
        assert all(_cor_de(capa, (x, y), marrom) for x in (0, 719) for y in range(0, cima)), tamanho
        assert all(_cor_de(capa, (x, y), marrom) for x in (0, 360, 719) for y in range(baixo, 1280)), tamanho
        assert _cor_de(capa, (360, cima + 1), (128, 128, 128)), tamanho
        assert _cor_de(capa, (360, baixo - 2), (128, 128, 128)), tamanho
    # A frase em duas linhas grandes, no meio do retângulo dela.
    esquerda, cima_das_letras, direita, pe_das_letras = edicao_video.lugar_das_letras_na_grade()
    letras = [(x, y) for x in range(720) for y in range(0, cima) if min(capa.getpixel((x, y))) > 200]
    xs, ys = [x for x, _y in letras], [y for _x, y in letras]
    assert min(xs) >= esquerda - 1 and max(xs) <= direita and min(ys) >= cima_das_letras - 1 and max(ys) <= pe_das_letras
    linhas_com_letras = sorted(set(ys))
    vaos = [b - a for a, b in zip(linhas_com_letras, linhas_com_letras[1:]) if b - a > 1]
    assert len(vaos) == 1, "duas linhas"
    assert abs((min(xs) + max(xs)) / 2 - (esquerda + direita - 1) / 2) <= 3
    assert abs((min(ys) + max(ys)) / 2 - (cima_das_letras + pe_das_letras - 1) / 2) <= 3
    # Bem maior que a letra de uma linha só que cabia antes (até 84, P171).
    fonte, linhas = edicao_video._quebra_da_grade("Potes para biscoitos", _fonte_da_capa(), direita - esquerda,
                                                  pe_das_letras - cima_das_letras)
    assert len(linhas) == 2 and fonte.size > 84
def _fonte_da_capa():
    import os

    import matplotlib
    return os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf")


def test_frase_da_grade_em_letra_harmonica_nem_enorme_nem_pequena():
    # Print do Rafael de 07/11, 02:49: "Bolsa espaçosa", em duas linhas na letra 120, enchia a faixa
    # toda ("ficou feio muito grande"); "pode reduzir um pouco o tamanho do texto para ficar mais
    # harmônico [...] Mas tbm não deixe muito pequeno". A letra vai até LETRAS_NA_GRADE, maior que a de
    # uma linha de antes (84, P171) e menor que a que enchia a faixa; na faixa de cima (P188 2), as
    # duas linhas cabem no retângulo da frase, no meio dele.
    esquerda, cima, direita, baixo = edicao_video.lugar_das_letras_na_grade()
    fonte, linhas = edicao_video._quebra_da_grade("Bolsa espaçosa", _fonte_da_capa(), direita - esquerda, baixo - cima)
    assert linhas == ["Bolsa", "espaçosa"] and fonte.size == edicao_video.LETRAS_NA_GRADE[0]
    assert 84 < edicao_video.LETRAS_NA_GRADE[0] < 120
    capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), "Bolsa espaçosa",
                                                               cor=(205, 93, 132))).convert("RGB")
    ys = [y for x in range(esquerda, direita) for y in range(cima, baixo) if min(capa.getpixel((x, y))) > 200]
    altura = max(ys) - min(ys) + 1
    assert 0.8 * (baixo - cima) < altura <= baixo - cima
    assert abs((min(ys) + max(ys)) / 2 - (cima + baixo - 1) / 2) <= 3
def test_foto_quase_quadrada_tampa_e_a_outra_fica_inteira():
    # P168: só a foto que perde no máximo CORTE_MAXIMO_AO_TAMPAR ao tampar aumenta cortando (a
    # quadrada, a um pouco mais alta ou mais larga); a outra não é cortada (estica, P169 1). A que
    # não abre não tampa.
    import io

    from PIL import Image

    def foto(largura, altura):
        saida = io.BytesIO()
        Image.new("RGB", (largura, altura), (200, 120, 40)).save(saida, "JPEG")
        return saida.getvalue()

    for largura, altura in ((800, 800), (1000, 1000), (770, 800), (800, 780)):
        assert edicao_video._foto_que_tampa(foto(largura, altura), 720, 728).size == (720, 728), (largura, altura)
    for largura, altura in ((800, 600), (600, 800), (800, 700), (700, 800)):
        assert edicao_video._foto_que_tampa(foto(largura, altura), 720, 728) is None, (largura, altura)
    assert edicao_video._foto_que_tampa(b"nao e imagem", 720, 728) is None
    # Na capa da grade com a frase em cima (P188 2) e só o fio fino embaixo (P196 1), o lugar da foto
    # é quase quadrado: a quadrada, a maioria, tampa perdendo só uns 1% de cada lado, sem esticar; a
    # mais larga, de 7:6, estica (P169 1).
    x1, cima, x2, baixo = edicao_video.lugar_da_foto()
    lugar = (x2 - x1, baixo - cima)
    for largura, altura in ((800, 800), (1000, 1000), (790, 800), (800, 780)):
        assert edicao_video._foto_que_tampa(foto(largura, altura), *lugar).size == lugar, (largura, altura)
    for largura, altura in ((840, 726), (1000, 864)):
        assert edicao_video._foto_que_tampa(foto(largura, altura), *lugar) is None, (largura, altura)
    # O corte sai por igual dos dois lados: o meio da foto fica no meio.
    listrada = Image.new("RGB", (800, 780), (0, 0, 0))
    listrada.paste((255, 255, 255), (390, 0, 410, 780))
    saida = io.BytesIO()
    listrada.save(saida, "PNG")
    tampada = edicao_video._foto_que_tampa(saida.getvalue(), 720, 728)
    brancos = [x for x in range(720) if min(tampada.getpixel((x, 364))) > 200]
    assert abs((min(brancos) + max(brancos)) / 2 - 359.5) <= 2


def test_capa_da_grade_com_a_foto_que_nao_e_quadrada_estica_ate_15_e_o_resto_fica_desfocado():
    # P169 1 (vídeo do Rafael das 23:29 de 06/11): a foto que não é quase do formato do lugar (com o
    # fio fino embaixo, P196 1, o lugar é quase quadrado) estica só até 15% na direção em que falta e,
    # se ainda não tampar, o que faltar fica com a própria foto desfocada; nada de preto no que a grade
    # mostra, e nada da foto é cortado. O fio de baixo vai até o fim do quadro. A foto fica no meio do
    # desfocado, com ele por igual dos dois lados (P206 1, 11/11: no exemplo, a foto embaixo e o
    # desfocado só em cima).
    import io

    from PIL import Image

    def listrada(largura, altura):
        imagem = Image.new("RGB", (largura, altura), (200, 120, 40))
        for x in range(0, largura, 40):
            imagem.paste((40, 90, 200), (x, 0, x + 20, altura))
        saida = io.BytesIO()
        imagem.save(saida, "PNG")
        return saida.getvalue(), imagem

    # Ponto a ponto, no tamanho do arquivo.
    x1, cima, x2, baixo = (videos.px(medida) for medida in edicao_video.lugar_da_foto())
    alto, pe_da_grade = (videos.px(medida) for medida in edicao_video.GRADE_NO_CELULAR)
    largura, altura = x2 - x1, baixo - cima
    ponta, pe = videos.TELA_DO_ARQUIVO
    assert (x1, x2) == (0, ponta) and alto < cima < baixo < pe_da_grade
    for tamanho in ((800, 560), (1000, 800), (600, 800)):
        foto, imagem = listrada(*tamanho)
        capa = Image.open(io.BytesIO(edicao_video.capa_com_chamada(foto, "Leve"))).convert("RGB")
        # Nada de preto no que a grade mostra.
        assert not any(max(capa.getpixel((x, y))) < 20 for x in range(0, ponta, 3)
                       for y in range(alto, pe_da_grade, 3)), tamanho
        escala = min(largura / imagem.width, altura / imagem.height)
        esticada = (round(min(largura, imagem.width * escala * 1.15)), round(min(altura, imagem.height * escala * 1.15)))
        # A foto inteira, esticada no máximo 15%, no meio do lugar dela, na altura e na largura.
        x, y = (largura - esticada[0]) // 2, cima + (altura - esticada[1]) // 2
        assert capa.crop((x, y, x + esticada[0], y + esticada[1])).tobytes() == imagem.resize(esticada,
                                                                                             Image.LANCZOS).tobytes()
        assert max(esticada[0] / (imagem.width * escala), esticada[1] / (imagem.height * escala)) <= 1.15 + 0.01
        if esticada == (largura, altura):
            continue
        # O resto, a própria foto desfocada, dos dois lados dela, por igual (no máximo 1 px de diferença):
        # as listras se misturam, sem o laranja nem o azul puros.
        if esticada[0] == largura:
            fora = ((0, cima, ponta, y), (0, y + esticada[1], ponta, baixo))
            sobras = (y - cima, baixo - y - esticada[1])
        else:
            fora = ((0, cima, x, baixo), (x + esticada[0], cima, ponta, baixo))
            sobras = (x, largura - x - esticada[0])
        assert min(sobras) > 0 and abs(sobras[0] - sobras[1]) <= 1, (tamanho, sobras)
        for x1_fora, y1_fora, x2_fora, y2_fora in fora:
            pontos = [capa.getpixel((px, py)) for px in range(x1_fora, x2_fora, 2) for py in range(y1_fora, y2_fora, 2)]
            assert pontos and not any(p in ((200, 120, 40), (40, 90, 200)) for p in pontos), tamanho
    # A foto mais larga que a quadrada, que não tampa perdendo só 7%, estica até tampar, sem desfocado
    # (no máximo 15%).
    foto, imagem = listrada(880, 800)
    assert edicao_video._foto_que_tampa(foto, largura, altura) is None
    capa = Image.open(io.BytesIO(edicao_video.capa_com_chamada(foto, "Leve"))).convert("RGB")
    assert capa.crop((0, cima, ponta, baixo)).tobytes() == imagem.resize((largura, altura), Image.LANCZOS).tobytes()
    assert _cor_de(capa, (ponta // 2, cima - 1), edicao_video.LARANJA_DA_SHOPEE)
    assert _cor_de(capa, (3, pe - 1), edicao_video.LARANJA_DA_SHOPEE)


def _listrada(largura, altura):
    """Uma foto sem branco nenhum (listras laranja e azuis), de largura x altura px."""
    from PIL import Image
    imagem = Image.new("RGB", (largura, altura), (200, 120, 40))
    for x in range(0, largura, 40):
        imagem.paste((40, 90, 200), (x, 0, x + 20, altura))
    return imagem


def _jpeg(imagem):
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=90)
    return saida.getvalue()


def _colada_no_branco(foto, lugar, lado=1000):
    """A foto (PIL) colada num quadrado branco de lado px, no lugar (x, y), em JPEG, como as lojas fazem."""
    from PIL import Image
    quadrado = Image.new("RGB", (lado, lado), "white")
    quadrado.paste(foto, lugar)
    return _jpeg(quadrado)


def test_foto_colada_num_quadrado_branco_perde_as_faixas_brancas_nas_capas():
    # Print do Rafael de 11/11 às 20:33 (a mesa e cadeiras): a foto deitada, colada pela loja num
    # quadrado branco, ia à capa com uma faixa branca em cima e outra embaixo. Escolha dele (P206 1 e
    # P207 1): as faixas saem antes das duas capas, também as dos lados na foto em pé, e a foto que
    # fica tampa o lugar como as outras (até 15% esticada e o resto desfocado, no meio). A foto de
    # fundo branco (o produto no meio, com o branco em volta, como o banho de verniz do print) fica
    # como está.
    from PIL import Image, ImageDraw

    com_faixas = _colada_no_branco(_listrada(1000, 680), (0, 160))
    onde, caixa = edicao_video.faixas_brancas(com_faixas)
    assert onde == edicao_video.FAIXAS_EM_CIMA_E_EMBAIXO
    assert (caixa[0], caixa[2]) == (0, 1000) and abs(caixa[1] - 160) <= 2 and abs(caixa[3] - 840) <= 2, caixa
    sem = edicao_video.sem_faixas_brancas(com_faixas)
    assert Image.open(io.BytesIO(sem)).width == 1000 and abs(Image.open(io.BytesIO(sem)).height - 680) <= 4
    # As duas capas saem da foto sem as faixas: as mesmas da foto que já veio sem elas.
    for no_video in (False, True):
        assert (edicao_video.capa_com_chamada(com_faixas, "Mesa e cadeiras", no_video=no_video)
                == edicao_video.capa_com_chamada(sem, "Mesa e cadeiras", no_video=no_video)), no_video

    def linhas_brancas(capa, x1, x2, y1, y2):
        return [y for y in range(y1, y2, 2) if all(min(capa.getpixel((x, y))) > 235 for x in range(x1, x2, 8))]
    # Na grade, nenhuma linha branca no lugar da foto (antes, as faixas iam de uma beirada à outra).
    x1, cima, x2, baixo = edicao_video.lugar_da_foto()
    grade = na_tela_menor(edicao_video.capa_com_chamada(com_faixas, "Mesa e cadeiras")).convert("RGB")
    assert not linhas_brancas(grade, x1, x2, cima, baixo)
    # No vídeo aberto, a foto inteira logo abaixo da faixa de cima, sem o branco em cima dela.
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    aberto = na_tela_menor(edicao_video.capa_com_chamada(com_faixas, "Mesa e cadeiras", no_video=True))
    assert not linhas_brancas(aberto.convert("RGB"), esquerda + 4, direita - 4, cima, cima + 400)
    # A cor da faixa olha a foto como ela fica na capa: a faixa branca (o produto branco) não some mais
    # nas faixas brancas de enchimento, que saíram.
    branco = edicao_video.CORES_DO_PRODUTO["branco"]
    assert edicao_video.cor_da_faixa(com_faixas, branco) == edicao_video.cor_da_faixa(sem, branco) == branco
    # A foto em pé, colada no quadrado branco: as faixas dos lados saem (P207 1).
    em_pe = _colada_no_branco(_listrada(600, 1000), (200, 0))
    onde, caixa = edicao_video.faixas_brancas(em_pe)
    assert onde == edicao_video.FAIXAS_DOS_LADOS
    assert (caixa[1], caixa[3]) == (0, 1000) and abs(caixa[0] - 200) <= 2 and abs(caixa[2] - 800) <= 2, caixa
    # Ficam como estão: a foto de fundo branco (o produto no meio, com o branco em volta, e o produto
    # largo, de uma beirada à outra, sem borda reta), a faixa só em cima, a faixa fina (menos de 3% da
    # foto), a foto sem branco e a foto que não abre.
    fundo_branco = Image.new("RGB", (1000, 1000), "white")
    ImageDraw.Draw(fundo_branco).ellipse((300, 250, 700, 750), fill=(200, 120, 40))
    largo = Image.new("RGB", (1000, 1000), "white")
    ImageDraw.Draw(largo).ellipse((-40, 300, 1040, 700), fill=(40, 90, 200))
    for foto in (_jpeg(fundo_branco), _jpeg(largo), _colada_no_branco(_listrada(1000, 840), (0, 160)),
                 _colada_no_branco(_listrada(1000, 960), (0, 20)), _jpeg(_listrada(1000, 1000)), b"nao e imagem"):
        assert edicao_video.faixas_brancas(foto) is None
        assert edicao_video.sem_faixas_brancas(foto) is foto


def test_foto_com_uma_coluna_branca_na_beirada_tambem_perde_as_faixas_brancas():
    # A foto da loja às vezes tem uma coluna branca fina na beirada (a sobra do recorte): as tiras
    # dos lados conferidas (5% da largura) passam dela e acham a foto. Em 12/11, a constante dessas
    # tiras tinha o mesmo nome da tira da conferência da faixa na grade (0,8%), que valia por cima.
    foto = _listrada(1000, 680)
    foto.paste((255, 255, 255), (990, 0, 1000, 680))
    onde, caixa = edicao_video.faixas_brancas(_colada_no_branco(foto, (0, 160)))
    assert onde == edicao_video.FAIXAS_EM_CIMA_E_EMBAIXO and abs(caixa[1] - 160) <= 2 and abs(caixa[3] - 840) <= 2


def test_foto_com_uma_janela_clara_encostada_na_borda_tambem_perde_as_faixas_brancas():
    # A foto em pé de um vestido (24/12), com uma janela clara encostada na borda da direita: 17% das linhas logo antes da
    # faixa eram brancas, e a capa saiu com as duas faixas brancas dos lados.
    foto = _listrada(600, 1000)
    foto.paste((255, 255, 255), (560, 100, 600, 280))
    onde, caixa = edicao_video.faixas_brancas(_colada_no_branco(foto, (200, 0)))
    assert onde == edicao_video.FAIXAS_DOS_LADOS and abs(caixa[0] - 200) <= 2 and abs(caixa[2] - 800) <= 2, caixa


def test_edicao_anota_as_faixas_brancas_tiradas_da_foto(monkeypatch, tmp_path):
    # O registro conta as fotos que perdem as faixas brancas antes das capas (P206 1 e P207 1), para o
    # checkup mostrar; a foto sem as faixas não anota nada.
    import api_gemini
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Mesa de jantar", "vantagem": "Para 4 pessoas", "capa": "Mesa e cadeiras",
                                  "lugar": "alto"})

    async def ia(prompt, imagens=None):
        return '{"letras": false}'

    async def ia_do_video(video, prompt):
        return None
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(api_gemini, "analisar_video_gemini", ia_do_video)
    monkeypatch.setattr(edicao_video, "capa_com_chamada", lambda *a, **k: b"capa")
    monkeypatch.setattr(edicao_video, "editar_2", lambda *a, **k: ("", {"textos": ["Mesa"], "legendas": 0}))
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    fotos = (_colada_no_branco(_listrada(1000, 680), (0, 160)), _foto_jpg(),
             _colada_no_branco(_listrada(600, 1000), (200, 0)))
    for foto in fotos:
        edicao_video.editar_para_postar("v.mp4", foto, str(tmp_path / "r.mp4"), "Mesa", anotar={})
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DAS_FAIXAS_BRANCAS,
                                                       "2000-01-01 00:00:00")
    assert [r[2] for r in linhas] == [edicao_video.FAIXAS_EM_CIMA_E_EMBAIXO, edicao_video.FAIXAS_DOS_LADOS]


def test_foto_em_tela_cheia_como_o_ffmpeg_punha_antes_da_moldura():
    # Vídeo do Rafael das 22:01 de 01/11 (P119): sem a capa, a foto do começo é a do anúncio no
    # maior tamanho que cabe na tela, no meio, no fundo preto (o FILTRO_720P), também a que não é
    # quadrada, e sem a moldura laranja da miniatura.
    import io

    from PIL import Image

    def foto(largura, altura):
        saida = io.BytesIO()
        Image.new("RGB", (largura, altura), (200, 120, 40)).save(saida, "JPEG")
        return saida.getvalue()

    quadrada = na_tela_menor(edicao_video.foto_em_tela_cheia(foto(200, 200))).convert("RGB")
    assert quadrada.size == edicao_video.TELA
    x1, y1, x2, y2 = edicao_video.FOTO_DA_CAPA
    for ponto in [(x1 + 1, y1 + 1), (x2 - 2, y1 + 1), (x1 + 1, y2 - 2), (x2 - 2, y2 - 2), (x1 + 3, 640)]:
        assert _cor_de(quadrada, ponto, (200, 120, 40)), ponto
    assert _pretos(quadrada, (0, 0, 720, y1)) and _pretos(quadrada, (0, y2, 720, 1280))
    # A de pé (3:4) vai de um lado ao outro e mais alta, como o ffmpeg a punha.
    de_pe = na_tela_menor(edicao_video.foto_em_tela_cheia(foto(600, 800))).convert("RGB")
    assert _cor_de(de_pe, (2, 170), (200, 120, 40)) and _cor_de(de_pe, (717, 1109), (200, 120, 40))
    assert _pretos(de_pe, (0, 0, 720, 158)) and _pretos(de_pe, (0, 1122, 720, 1280))
    assert edicao_video.foto_em_tela_cheia(b"nao e imagem") is None


def test_edicao_de_verdade_abre_com_a_foto_sem_a_moldura_da_miniatura(tmp_path):
    # Com o ffmpeg de verdade: a foto que vai ao ffmpeg é a da miniatura, com a moldura (P115),
    # mas os 2 primeiros segundos mostram a foto do anúncio grande, sem a moldura (P119).
    if not shutil.which("ffmpeg"):
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=4",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), foto.read_bytes(), str(destino)) == ""
    quadro = tmp_path / "quadro.ppm"
    subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(destino), "-frames:v", "1", str(quadro)], check=True)
    with na_tela_menor(quadro) as imagem:
        tela = imagem.convert("RGB")
    x1, y1, x2, y2 = edicao_video.FOTO_DA_CAPA
    # As pontas e as bordas da foto são da foto: nada do laranja da moldura nem dos cantos dela.
    for ponto in [(x1 + 4, y1 + 4), (x2 - 5, y1 + 4), (x1 + 4, y2 - 5), (x2 - 5, y2 - 5), (x1 + 4, 640), (360, y1 + 4)]:
        assert max(abs(a - b) for a, b in zip(tela.getpixel(ponto), (48, 96, 160))) < 24, ponto
    assert _pretos(tela, (0, 0, 720, y1 - 4)) and _pretos(tela, (0, y2 + 4, 720, 1280))


def test_frase_da_capa_fica_dentro_do_que_o_app_mostra_do_video_aberto():
    # Vídeo do Rafael (31/10, 08:38): com o vídeo aberto, o app corta os lados do quadro, e o
    # "C" e o "l" de "Caimento impecável" ficavam cortados nas pontas da faixa. A frase fica dentro do
    # que o app mostra do vídeo aberto, com a margem. Escolha do Rafael (10/11, P189 B): ela é a mesma
    # nas duas capas e fica no mesmo lugar, para não se mexer ao abrir o vídeo.
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    folga = edicao_video.MARGEM_DA_FAIXA // 2
    pe = edicao_video.PE_DA_FAIXA_DE_CIMA
    for frase in ("Caimento impecável", "Organize sua cozinha", "Acaba com a bagunça da cozinha"):
        capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), frase, no_video=True)).convert("RGB")
        assert _claros(capa, (esquerda + folga, 0, direita - folga, pe), passo=2) > 50, frase
        assert _claros(capa, (0, 0, esquerda + folga, 1280), passo=1) == 0, frase
        assert _claros(capa, (direita - folga, 0, 720, 1280), passo=1) == 0, frase
        da_grade = _capa(frase)
        assert _claros(da_grade, (0, 0, esquerda + folga, 1280), passo=1) == 0, frase
        letras = edicao_video.lugar_das_letras_na_grade()
        assert capa.crop(letras).tobytes() == da_grade.crop(letras).tobytes(), frase
def test_capa_do_video_aberto_com_a_faixa_de_cima_e_a_foto_inteira_logo_abaixo():
    # No vídeo aberto, que corta mais dos lados que a grade (P129), o resto da abertura vai com a foto
    # inteira (P160 2). Escolha do Rafael (10/11, P189 B): a mesma faixa de cima da capa da grade,
    # com a frase parada ao abrir o vídeo, e a foto inteira logo abaixo dela, com o fio embaixo da
    # foto, acima do cartão do produto que o app põe por cima do vídeo.
    capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha",
                                                               no_video=True)).convert("RGB")
    assert capa.size == edicao_video.TELA
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    assert edicao_video.lados_da_capa(True) == (esquerda, direita) and edicao_video.lados_da_capa() == (0, 720)
    x1, cima, x2, baixo = edicao_video.lugar_da_foto(True)
    fio = edicao_video.FIO_DA_CAPA
    assert (x1, cima, x2) == (esquerda, edicao_video.PE_DA_FAIXA_DE_CIMA, direita)
    assert baixo + fio < edicao_video.CARTAO_NO_VIDEO_ABERTO
    # A faixa de cima, de um lado ao outro do que o app mostra.
    for x in (esquerda, direita - 1):
        assert all(_cor_de(capa, (x, y), edicao_video.LARANJA_DA_SHOPEE) for y in range(0, cima, 7)), x
    # A foto quadrada inteira, no maior tamanho que cabe, logo abaixo da faixa e no meio da largura.
    lado = min(direita - esquerda, baixo - cima)
    inicio = esquerda + (direita - esquerda - lado) // 2
    for ponto in [(inicio, cima), (inicio + lado - 1, cima), (360, cima + lado // 2), (inicio, cima + lado - 1)]:
        assert _cor_de(capa, ponto, (200, 120, 40)), ponto
    # O fio logo abaixo do pé da foto, de um lado ao outro do que o app mostra.
    for x in (esquerda, 360, direita - 1):
        assert _cor_de(capa, (x, cima + lado), edicao_video.LARANJA_DA_SHOPEE), x
        assert _cor_de(capa, (x, cima + lado + fio - 1), edicao_video.LARANJA_DA_SHOPEE), x
    # Preto só fora do que o app mostra: nos lados da foto, a cor, e embaixo do fio (onde fica o cartão do produto),
    # a cor escurecendo até o pé da tela (P303 1).
    assert _pretos(capa, (0, 0, esquerda, 1280), passo=2) and _pretos(capa, (direita, 0, 720, 1280), passo=2)
    laranja = edicao_video.LARANJA_DA_SHOPEE
    assert all(_cor_de(capa, (x, y), laranja) for x in range(esquerda, inicio, 5) for y in range(cima, cima + lado, 9))
    assert _cor_de(capa, (360, cima + lado + fio), laranja)
    assert _cor_de(capa, (360, 1279), tuple(round(canal * edicao_video.ESCURO_NO_PE) for canal in laranja))
    # A frase só na faixa de cima.
    assert _claros(capa, (esquerda, 0, direita, cima)) > 50 and _claros(capa, (0, cima, 720, 1280)) == 0
    # O exemplo do painel mostra o que o app mostra do vídeo aberto: a faixa de um lado ao outro.
    recorte = na_tela_menor(edicao_video.recorte_do_video_aberto(
        edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha", no_video=True))).convert("RGB")
    assert abs(recorte.width - (direita - esquerda)) <= 1 and recorte.height == 1280
    assert _cor_de(recorte, (0, 0), edicao_video.LARANJA_DA_SHOPEE)
    assert _cor_de(recorte, (recorte.width - 1, 0), edicao_video.LARANJA_DA_SHOPEE)
def test_video_aberto_com_a_cor_do_produto_em_volta_da_foto_escurecendo_ate_embaixo():
    # Escolha do Rafael (26/11, P303 1, do vídeo dele das 07:12): o vão preto embaixo e dos lados da foto, no começo
    # do vídeo aberto, vai na cor do produto, escurecendo até o pé da tela, onde o app escreve o @ da loja e o título
    # em branco; fora do que o app mostra, o preto continua (por ele, a grade diz qual das capas mostra).
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    x1, cima, x2, baixo = edicao_video.lugar_da_foto(True)
    pe = cima + min(x2 - x1, baixo - cima) + edicao_video.FIO_DA_CAPA
    for nome in ("bege", "azul", "branco", "rosa", "amarelo"):
        cor = edicao_video.cor_da_faixa(_foto_jpg(), edicao_video.CORES_DO_PRODUTO[nome])
        capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), "Leve", no_video=True,
                                                                   cor=cor)).convert("RGB")
        assert _pretos(capa, (0, 0, esquerda, 1280), passo=3) and _pretos(capa, (direita, 0, 720, 1280), passo=3), nome
        # Dos lados da foto e no começo do vão embaixo, a cor inteira.
        assert _cor_de(capa, (esquerda + 3, cima + 100), cor) and _cor_de(capa, (direita - 3, pe - 3), cor), nome
        # Do fio para baixo, cada vez mais escura, até ESCURO_NO_PE dela no pé da tela.
        somas = [sum(capa.getpixel((360, y))) for y in range(pe, 1280, 16)]
        assert all(a >= b for a, b in zip(somas, somas[1:])) and somas[0] > somas[-1], nome
        assert _cor_de(capa, (360, 1279), tuple(round(canal * edicao_video.ESCURO_NO_PE) for canal in cor)), nome
        # Onde o app escreve em branco, a letra branca contrasta também com as cores claras.
        assert all(edicao_video.letra_que_contrasta(capa.getpixel((x, y))) == edicao_video.LETRA_BRANCA
                   for x in (esquerda + 10, 360) for y in range(1150, 1280, 10)), nome


def test_faixa_nos_lados_diz_qual_capa_a_grade_mostrou():
    # No post, a grade mostra o 1º quadro (a capa da grade, a faixa de lado a lado) ou outro quadro
    # da abertura (a do vídeo aberto, a faixa só no meio, P129); sem a faixa, não dá para dizer.
    import io

    from PIL import Image
    caixa = (100, 300, 454, 772)

    def grade(capa_png):
        tela = Image.new("RGB", (1080, 2400), (240, 240, 240))
        esquerda, direita = edicao_video.LADOS_NA_GRADE
        cima, baixo = edicao_video.VISIVEL_NA_GRADE
        capa = na_tela_menor(capa_png).convert("RGB").crop((esquerda, cima, direita, baixo))
        tela.paste(capa.resize((caixa[2] - caixa[0], caixa[3] - caixa[1])), caixa[:2])
        return tela

    assert edicao_video.faixa_nos_lados(grade(edicao_video.capa_com_chamada(_foto_jpg(), "Leve")), caixa) is True
    assert edicao_video.faixa_nos_lados(
        grade(edicao_video.capa_com_chamada(_foto_jpg(), "Leve", no_video=True)), caixa) is False
    # A foto laranja da Shopee também não engana: na do vídeo aberto, os lados ficam no preto.
    laranja = io.BytesIO()
    Image.new("RGB", (800, 800), edicao_video.LARANJA_DA_SHOPEE).save(laranja, "JPEG", quality=95)
    assert edicao_video.faixa_nos_lados(
        grade(edicao_video.capa_com_chamada(laranja.getvalue(), "Leve", no_video=True)), caixa) is False
    assert edicao_video.faixa_nos_lados(grade(edicao_video.foto_em_tela_cheia(_foto_jpg())), caixa) is None
    assert edicao_video.faixa_nos_lados(grade(edicao_video.foto_em_tela_cheia(_foto_jpg())), (0, 0, 20, 20)) is None


def test_faixa_so_no_meio_com_uma_letra_bem_na_coluna_do_centro():
    # Na capa do vídeo aberto, a faixa de cima só no meio (P189 B), e a frase, à esquerda da
    # sacolinha e dos ícones do app (P165 1), fora do meio do quadro: uma letra pode cruzar bem a
    # coluna do centro. A faixa só no meio continua reconhecida pelas outras colunas do meio.
    from PIL import Image, ImageDraw
    caixa = (100, 300, 454, 772)
    tela = Image.new("RGB", (1080, 2400), (240, 240, 240))
    desenho = ImageDraw.Draw(tela)
    desenho.rectangle(caixa, fill=(0, 0, 0))
    alto, baixo = edicao_video.GRADE_NO_CELULAR
    altura = round((edicao_video.PE_DA_FAIXA_DE_CIMA - alto) * (caixa[3] - caixa[1]) / (baixo - alto))
    cima = caixa[1]
    desenho.rectangle((caixa[0] + 20, cima, caixa[2] - 20, cima + altura), fill=edicao_video.LARANJA_DA_SHOPEE)
    meio = (caixa[0] + caixa[2]) // 2
    desenho.rectangle((meio - 4, cima + altura // 4, meio + 4, cima + altura * 3 // 4), fill=(255, 255, 255))
    assert edicao_video.faixa_nos_lados(tela, caixa) is False
def test_abertura_de_verdade_tem_a_capa_da_grade_so_no_1o_quadro(tmp_path, monkeypatch):
    # Com o ffmpeg de verdade (P129) e a passagem desligada (PASSAGEM_NOS_VIDEOS): o 1º quadro, que o
    # app usa como capa da grade, tem a faixa de uma beirada à outra do vídeo; do 2º em diante, a do
    # vídeo aberto (preto onde a outra é laranja). Com a passagem, que vale nos vídeos (P178 1), o
    # teste seguinte.
    if not shutil.which("ffmpeg"):
        return
    monkeypatch.setattr(edicao_video, "PASSAGEM_NOS_VIDEOS", False)
    video, foto = tmp_path / "v.mp4", _foto_jpg()
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x808080:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    capas = (edicao_video.capa_com_chamada(foto, "Leve"), edicao_video.capa_com_chamada(foto, "Leve", no_video=True))
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), foto, str(destino), capa=capas) == ""

    def quadro(numero):
        saida = tmp_path / f"q{numero}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(destino), "-vf", f"select=eq(n\\,{numero})",
                        "-frames:v", "1", str(saida)], check=True)
        with na_tela_menor(saida) as imagem:
            return imagem.convert("RGB")

    ponto = (edicao_video.VISIVEL_NO_APP[0] // 2, (edicao_video.PE_DA_FOTO_NA_GRADE + edicao_video.TELA[1]) // 2)
    assert _cor_de(quadro(0), ponto, edicao_video.LARANJA_DA_SHOPEE)
    # Até o penúltimo quadro da foto (P221 1: 1,5 s, 45 quadros).
    for numero in (1, 30, round(edicao_video.SEGUNDOS_DA_FOTO * 30) - 2):
        assert max(quadro(numero).getpixel(ponto)) < 40, numero


def test_abertura_de_verdade_com_a_passagem_suave_entre_as_capas(tmp_path):
    # Escolha do Rafael (07/11, P175 1): o 1º quadro continua a capa da grade, inteira, e ela se desfaz
    # na do vídeo aberto em PASSAGEM_DA_CAPA segundos, sem o pulo de um quadro para o outro. Ele viu o
    # exemplo e a passagem vale também nos vídeos que vão ao ar (08/11, P178 1).
    if not shutil.which("ffmpeg"):
        return
    assert edicao_video.PASSAGEM_NOS_VIDEOS
    video, foto = tmp_path / "v.mp4", _foto_jpg()
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x808080:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    capas = (edicao_video.capa_com_chamada(foto, "Leve"), edicao_video.capa_com_chamada(foto, "Leve", no_video=True))
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), foto, str(destino), capa=capas) == ""

    def quadro(numero):
        saida = tmp_path / f"q{numero}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(destino), "-vf", f"select=eq(n\\,{numero})",
                        "-frames:v", "1", str(saida)], check=True)
        with na_tela_menor(saida) as imagem:
            return imagem.convert("RGB")

    # No ponto em que a capa da grade tem a cor do fio e a do vídeo aberto tem o preto do fundo.
    ponto = (edicao_video.VISIVEL_NO_APP[0] // 2, (edicao_video.PE_DA_FOTO_NA_GRADE + edicao_video.TELA[1]) // 2)
    assert _cor_de(quadro(0), ponto, edicao_video.LARANJA_DA_SHOPEE)
    vermelho = [quadro(numero).getpixel(ponto)[0] for numero in (2, 5, 8)]
    assert vermelho[0] > vermelho[1] > vermelho[2] > 40, vermelho          # a faixa vai sumindo aos poucos
    fim = round(edicao_video.PASSAGEM_DA_CAPA * 30) + 2
    for numero in (fim, 30, round(edicao_video.SEGUNDOS_DA_FOTO * 30) - 2):
        assert max(quadro(numero).getpixel(ponto)) < 40, numero


def test_frase_da_capa_vai_numa_linha_a_comprida_em_duas_e_sem_frase_nao_ha_capa():
    esquerda, cima_das_letras, direita, pe_das_letras = edicao_video.lugar_das_letras_na_grade()
    largura, altura = direita - esquerda, pe_das_letras - cima_das_letras
    # A frase de uma palavra vai numa linha só, na letra do teto.
    fonte, linhas = edicao_video._quebra_da_grade("Leve", _fonte_da_capa(), largura, altura)
    assert (fonte.size, linhas) == (edicao_video.LETRAS_NA_GRADE[0], ["Leve"])
    # A curta (até MAXIMO_DA_CAPA letras, P106) vai em duas linhas grandes (print de 07/11, 02:49); com
    # a frase no meio (P198 1), a de quase 20 letras fica um pouco menor.
    for curta in ("Organize sua cozinha", "Mochila impermeável", "Limpeza sem esforço", "Gelado o dia todo"):
        assert len(curta) <= edicao_video.MAXIMO_DA_CAPA
        fonte, linhas = edicao_video._quebra_da_grade(curta, _fonte_da_capa(), largura, altura)
        assert len(linhas) == 2 and fonte.size >= 70, curta
    # A comprida (o nome ou a vantagem, sem a curta) também cabe, em duas linhas, sem a 1ª terminar
    # numa palavra de ligação.
    assert edicao_video._quebra_da_grade("Acaba com a bagunça da cozinha", _fonte_da_capa(), largura, altura)[1] == [
        "Acaba com a bagunça", "da cozinha"]
    longa = "Organiza todos os temperos em segundos"[:edicao_video.MAXIMO_DA_VANTAGEM]
    fonte, linhas = edicao_video._quebra_da_grade(longa, _fonte_da_capa(), largura, altura)
    assert len(linhas) == 2 and fonte.size >= edicao_video.LETRAS_NA_GRADE[1]
    # A frase só muda a faixa de cima (P188 2): a foto e o fio de baixo ficam iguais.
    capa, curta = _capa(longa), _capa("Leve")
    pe = edicao_video.PE_DA_FAIXA_DE_CIMA
    abaixo = (0, pe, 720, 1280)
    assert capa.crop(abaixo).tobytes() == curta.crop(abaixo).tobytes()
    assert _claros(capa, (0, 0, 720, pe)) > 50 and _claros(capa, abaixo) == 0
    # As duas linhas da comprida no meio do retângulo da frase.
    ys = [y for x in range(esquerda, direita) for y in range(0, pe) if min(capa.getpixel((x, y))) > 200]
    assert min(ys) >= cima_das_letras - 1 and max(ys) <= pe_das_letras
    assert abs((min(ys) + max(ys)) / 2 - (cima_das_letras + pe_das_letras - 1) / 2) <= 3
    # Sem a frase ou com a foto que não abre, não há capa com chamada (vai a capa de sempre).
    assert edicao_video.capa_com_chamada(_foto_jpg(), "") is None
    assert edicao_video.capa_com_chamada(b"nao e imagem", "Leve") is None
    # O exemplo do painel mostra também o pedaço que a grade do celular do Rafael mostra, com a
    # largura toda: a foto, a faixa e o fio vão até as bordas, sem preto nenhum (P168).
    capa_png = edicao_video.capa_com_chamada(_foto_jpg(), "Leve")
    recorte = na_tela_menor(edicao_video.recorte_da_grade(capa_png)).convert("RGB")
    alto, baixo = edicao_video.GRADE_NO_CELULAR
    assert recorte.size == (720, baixo - alto) and recorte.width * 4 == recorte.height * 3
    capa = na_tela_menor(capa_png).convert("RGB")
    assert recorte.tobytes() == capa.crop((0, alto, 720, baixo)).tobytes()
    fio = edicao_video.PE_DA_FOTO_NA_GRADE - alto
    for x in (0, recorte.width - 1):
        assert _cor_de(recorte, (x, 0), edicao_video.LARANJA_DA_SHOPEE), x
        assert _cor_de(recorte, (x, pe - alto + 2), (200, 120, 40)), x
        assert _cor_de(recorte, (x, fio - 3), (200, 120, 40)), x
        assert _cor_de(recorte, (x, fio + 2), edicao_video.LARANJA_DA_SHOPEE), x
        assert _cor_de(recorte, (x, recorte.height - 1), edicao_video.LARANJA_DA_SHOPEE), x
def test_capa_com_chamada_so_vai_ao_ar_ligada_e_nunca_na_bebida_alcoolica(monkeypatch, tmp_path):
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "lugar": "alto"})
    capas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        capas.append(capa)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    destino = str(tmp_path / "r.mp4")
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    # Desligada (o padrão), a capa é a de antes.
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")[1] == edicao_video.COM_LEGENDAS
    assert capas == [None]
    # Ligada no painel, sem a frase curta da IA vai o nome do produto (P131), e o registro diz.
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")[1] == (
        edicao_video.COM_LEGENDAS + edicao_video.COM_A_CHAMADA)
    # O 1º quadro vai com a capa da grade, e o resto da abertura com a do vídeo aberto (P129).
    assert capas[-1] == (edicao_video.capa_com_chamada(_foto_jpg(), "Bolsa de Palha"),
                         edicao_video.capa_com_chamada(_foto_jpg(), "Bolsa de Palha", no_video=True))
    assert all(capa[:8] == b"\x89PNG\r\n\x1a\n" for capa in capas[-1])
    # A bebida alcoólica fica com a capa dos avisos (P43).
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Vinho", avisos=True)[1] == (
        edicao_video.COM_LEGENDAS + edicao_video.COM_OS_AVISOS)
    assert capas[-1] is None
    # Sem a frase, o nome e a vantagem da IA, a capa de antes também.
    _textos_da_tela(monkeypatch, {"lugar": "alto"})
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")
    assert capas[-1] is None
    # A capa que não sai (a letra que não abre, por exemplo) não segura o vídeo: vai a capa de antes.
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "lugar": "alto"})

    def quebrada(foto, chamada, no_video=False):
        raise OSError("sem a letra")
    monkeypatch.setattr(edicao_video, "capa_com_chamada", quebrada)
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")[1] == edicao_video.COM_LEGENDAS
    assert capas[-1] is None


def test_capa_com_a_frase_abre_o_video_no_robo_e_no_assistente(monkeypatch, tmp_path):
    # Escolha do Rafael (02/11, P125): a capa com a frase abre o vídeo, no rascunho do robô e no
    # modo assistente; o 1º quadro vai com a capa da grade e o resto da abertura com a do vídeo
    # aberto (P129). Desligada, o vídeo abre sem ela.
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "capa": "Leve e forte",
                                  "lugar": "alto"})
    aberturas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        aberturas.append(capa)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")[1] == (
        edicao_video.COM_LEGENDAS + edicao_video.COM_A_CHAMADA)
    assert aberturas[-1] == (edicao_video.capa_com_chamada(_foto_jpg(), "Leve e forte"),
                             edicao_video.capa_com_chamada(_foto_jpg(), "Leve e forte", no_video=True))
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: False})
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")[1] == edicao_video.COM_LEGENDAS
    assert aberturas[-1] is None


def test_faixa_laranja_acha_a_faixa_da_capa_no_print_e_nao_acha_sem_ela():
    # O robô confere a capa do post pela faixa laranja no print (marcar_o_post): na capa, a faixa
    # está onde o desenho a pôs; num print com a capa reduzida dentro de um quadro, no lugar
    # proporcional, mesmo com as letras brancas no meio.
    from PIL import Image
    capa = _capa("Organize sua cozinha")
    cima, baixo, esquerda, direita = edicao_video.faixa_laranja(capa)
    # A maior das duas faixas da capa (P188 2): a de cima, com a frase, de uma beirada à outra, do alto
    # do quadro até a foto.
    assert (esquerda, direita) == (0, edicao_video.TELA[0])
    assert (cima, baixo) == (0, edicao_video.PE_DA_FAIXA_DE_CIMA)
    tela = Image.new("RGB", (1080, 2400), (30, 30, 30))
    escala = 957 / 720
    tela.paste(capa.resize((957, round(1280 * escala))), (61, 267))
    medida = edicao_video.faixa_laranja(tela, (61, 267, 1018, 1969))
    assert medida is not None
    assert abs(medida[0] - (267 + cima * escala)) <= 2 and abs(medida[1] - (267 + baixo * escala)) <= 2
    assert abs(medida[2] - (61 + esquerda * escala)) <= 2 and abs(medida[3] - (61 + direita * escala)) <= 2
    # A foto sem a faixa (a capa de sempre) não tem faixa nenhuma.
    assert edicao_video.faixa_laranja(na_tela_menor(edicao_video.foto_em_tela_cheia(_foto_jpg()))) is None
def test_faixa_laranja_mede_a_faixa_inteira_com_letras_grossas_e_cortadas_nas_pontas():
    # No print do celular, as linhas do meio das letras têm mais branco (e a borda borrada delas)
    # que laranja, e a medida pegaria só o pedaço da faixa acima das letras; com a faixa maior que
    # a caixa, as letras chegam às pontas.
    from PIL import Image, ImageDraw
    laranja, branco, borda = edicao_video.LARANJA_DA_SHOPEE, (255, 255, 255), (246, 166, 150)
    for cortadas in (False, True):
        tela = Image.new("RGB", (800, 600), (20, 20, 20))
        desenho = ImageDraw.Draw(tela)
        desenho.rectangle((100, 200, 699, 299), fill=laranja)
        for x in range(100 if cortadas else 130, 699 if cortadas else 669, 20):
            desenho.rectangle((x, 230, x + 12, 269), fill=branco)
            desenho.rectangle((x + 13, 230, x + 14, 269), fill=borda)
        assert edicao_video.faixa_laranja(tela) == (200, 300, 100, 700), cortadas
    # O branco da foto logo acima da faixa (sem laranja nenhum) não entra na medida.
    tela = Image.new("RGB", (800, 600), (20, 20, 20))
    desenho = ImageDraw.Draw(tela)
    desenho.rectangle((100, 100, 699, 199), fill=branco)
    desenho.rectangle((100, 200, 699, 299), fill=laranja)
    assert edicao_video.faixa_laranja(tela) == (200, 300, 100, 700)


def test_faixa_laranja_pequena_em_cima_de_uma_moldura_laranja_no_print_do_celular():
    # No print do celular (JPEG, qualidade 80), a faixa da capa reduzida tem as letras pequenas, que
    # cortariam a faixa em dois pedaços baixos demais, e o laranja de uma moldura dos lados, na
    # mesma linha, esticaria as pontas dela: a medida acha a faixa inteira, no tamanho dela.
    from PIL import Image, ImageDraw
    quadro, meio = (61, 267, 1018, 1969), (540, 1118)
    capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), "Madeira maciça")).convert("RGB")
    # O fundo: uma foto com os lados da moldura laranja por dentro (P115), nas mesmas linhas da
    # faixa, separados dela por outras cores.
    fundo = na_tela_menor(edicao_video.foto_em_tela_cheia(_foto_jpg())).convert("RGB")
    x1, y1, x2, y2 = edicao_video.FOTO_DA_CAPA
    desenho = ImageDraw.Draw(fundo)
    desenho.rectangle((x1 + 40, y1 + 40, x1 + 53, y2 - 41), fill=edicao_video.LARANJA_DA_SHOPEE)
    desenho.rectangle((x2 - 54, y1 + 40, x2 - 41, y2 - 41), fill=edicao_video.LARANJA_DA_SHOPEE)
    cima, baixo, esquerda, direita = edicao_video.faixa_laranja(capa)
    for escala in (0.443, 0.8, 957 / 720):
        tela = Image.new("RGB", (1080, 2520), "black")
        tela.paste(fundo.resize((quadro[2] - quadro[0], quadro[3] - quadro[1])), quadro[:2])
        reduzida = capa.resize((round(capa.width * escala), round(capa.height * escala)))
        x, y = meio[0] - reduzida.width // 2, meio[1] - reduzida.height // 2
        tela.paste(reduzida, (x, y))
        jpeg = io.BytesIO()
        tela.save(jpeg, format="JPEG", quality=80)
        medida = edicao_video.faixa_laranja(Image.open(io.BytesIO(jpeg.getvalue())).convert("RGB"), quadro)
        assert medida is not None, escala
        # A faixa da capa, no tamanho dela (a medida do print erra uns pontos).
        esperada = (y + cima * escala, y + baixo * escala, x + esquerda * escala, x + direita * escala)
        assert all(abs(m - e) <= 4 for m, e in zip(medida, esperada)), (escala, medida, esperada)


def test_capa_com_chamada_vai_em_todos_os_videos(monkeypatch, tmp_path):
    # Escolha do Rafael (30/10, P100): ligada, a chamada vai na capa de todos os vídeos (antes,
    # P77, alternava um sim e outro não); o vídeo sem a frase, o nome e a vantagem da IA vai com a
    # capa de sempre.
    _versoes_de_mentira(monkeypatch)
    capas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        capas.append(capa is not None)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    destino = str(tmp_path / "r.mp4")
    com_vantagem = {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "lugar": "alto"}
    for textos in (com_vantagem, com_vantagem, {"lugar": "alto"}, com_vantagem, com_vantagem):
        _textos_da_tela(monkeypatch, textos)
        edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Bolsa")
    assert capas == [True, True, False, True, True]


def test_exemplo_da_capa_usa_o_proximo_video_e_a_vantagem_da_ia(monkeypatch):
    _fontes_de_mentira(monkeypatch, {"autorais": [("autorais:1", "/tmp/a.mp4", "https://s.shopee.com.br/a", "")]})
    monkeypatch.setattr(edicao_video.os.path, "exists", lambda caminho: True)
    monkeypatch.setattr(edicao_video.ps, "foto_do_produto", lambda video: _foto_jpg())
    monkeypatch.setattr(edicao_video, "_produto_do_link", lambda link: {"nome": "Copo Térmico", "preco": 30.0})
    _textos_da_tela(monkeypatch, {"vantagem": "Gelado por 12 horas"})
    nome, motivo, exemplo = edicao_video.exemplo_capa()
    assert (nome, motivo, exemplo["chamada"]) == ("Copo Térmico", "", "Gelado por 12 horas")
    assert exemplo["capa"][:4] == b"\x89PNG" and exemplo["grade"][:4] == b"\x89PNG"
    # E o que o app mostra do vídeo aberto no resto da abertura (P129).
    assert exemplo["video"] == edicao_video.recorte_do_video_aberto(
        edicao_video.capa_com_chamada(_foto_jpg(), "Gelado por 12 horas", no_video=True))
    # E o começo do vídeo, em MP4, com a passagem de uma capa para a outra (P175 1).
    if shutil.which("ffmpeg"):
        assert exemplo["abertura"][4:8] == b"ftyp"
    # Com a frase curta da IA para a capa (P106), é ela que vai.
    _textos_da_tela(monkeypatch, {"nome": "Copo Térmico", "vantagem": "Gelado por 12 horas", "capa": "Gelado 12 horas"})
    assert edicao_video.exemplo_capa()[2]["chamada"] == "Gelado 12 horas"
    # Sem a curta, o nome do produto (P131); sem a frase, o nome e a vantagem da IA, o exemplo diz por quê.
    _textos_da_tela(monkeypatch, {"nome": "Copo Térmico", "vantagem": "Gelado por 12 horas"})
    assert edicao_video.exemplo_capa()[2]["chamada"] == "Copo Térmico"
    _textos_da_tela(monkeypatch, {"lugar": "meio"})
    assert edicao_video.exemplo_capa()[:2] == (
        None, "a IA não escreveu a frase da capa, o nome nem a vantagem do produto deste vídeo")


def test_frase_curta_da_capa_vem_da_ia_e_a_longa_fica_de_fora_sem_ser_cortada(monkeypatch):
    # Escolhas do Rafael (30/10, P106; 02/11, P122; 30/11, P345 1): a IA escreve só para a capa uma
    # frase de 2 a 5 palavras, até 24 letras, que sai em letra grande; a maior que isso não é cortada
    # (perderia o sentido) e, sem a certa nem na 2ª vez (aqui a IA não responde), a capa vai com
    # o nome do produto.
    import api_gemini
    respostas = iter([
        '{"nome": "Cubo", "vantagem": "Estimula o desenvolvimento do bebê", "capa": "Cubo que estimula"}',
        '{"nome": "Cubo", "vantagem": "Estimula o desenvolvimento do bebê", '
        '"capa": "Cubo que estimula o bebê todo dia"}'])

    async def analisar(video, prompt, imagens=None):
        return next(respostas)

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(edicao_video, "_revisar_ortografia", lambda textos: textos)
    assert '"capa"' in edicao_video.PROMPT_DOS_TEXTOS and "até 24 caracteres" in edicao_video.PROMPT_DOS_TEXTOS
    curta = edicao_video.textos_da_tela("v.mp4", "Cubo")
    assert curta["capa"] == "Cubo que estimula" and edicao_video.frase_da_capa(curta) == "Cubo que estimula"
    assert "capa_de_novo" not in curta
    longa = edicao_video.textos_da_tela("v.mp4", "Cubo")
    # Sem a curta nem na 2ª vez, o nome do produto (P131).
    assert "capa" not in longa and edicao_video.frase_da_capa(longa) == "Cubo"
    assert (longa["capa_de_novo"], longa["sem_a_capa"]) == (edicao_video.LONGA_DEMAIS, edicao_video.SEM_FRASE)
    assert edicao_video.MAXIMOS_DOS_TEXTOS["capa"] == edicao_video.MAXIMO_DA_CAPA == 24


def _ia_dos_textos(monkeypatch, resposta_do_video, frases_de_novo):
    """
    A IA de mentira que vê o vídeo (resposta_do_video, o JSON) e a das chamadas só de texto: o
    pedido da frase da capa de novo responde, em ordem, com frases_de_novo; os outros (a
    revisão, a ortografia) ficam sem resposta. Devolve os pedidos da frase de novo.
    """
    import api_gemini
    pedidos, frases = [], iter(frases_de_novo)

    async def analisar(video, prompt, imagens=None):
        return resposta_do_video

    async def texto(prompt, imagens=None):
        if prompt.startswith("Escreva a frase da capa"):
            pedidos.append(prompt)
            return next(frases, None)
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", texto)
    return pedidos


def test_frase_da_capa_longa_demais_volta_a_ia_uma_vez_com_o_tamanho(monkeypatch):
    # No print da grade de 02/11 (16:06), a capa "Remove bolinhas de tecido" não dizia o que era o
    # produto (P122): a frase da IA passou do limite e a capa foi com a vantagem. Agora a frase
    # que não segue a regra volta à IA uma vez, só ela, dizendo o que estava errado.
    import json
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Removedor de Bolinhas", "vantagem": "Remove bolinhas de tecido",
        "capa": "Removedor de bolinhas de roupa"}), ['"Removedor sem fio."'])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    assert textos["capa"] == "Removedor sem fio" and edicao_video.frase_da_capa(textos) == "Removedor sem fio"
    assert textos["capa_de_novo"] == edicao_video.LONGA_DEMAIS and "sem_a_capa" not in textos
    assert len(pedidos) == 1
    # O pedido diz o produto, a vantagem e o tamanho da de antes.
    for pedaco in ("Removedor de Bolinhas", "Remove bolinhas de tecido", "tem 30 caracteres, mais que 24",
                   "o nome do produto como o comprador procura", "até 24 caracteres", "Nunca o nome de uma marca"):
        assert pedaco in pedidos[0], pedaco
    assert edicao_video.registro_da_frase(textos, textos["capa"]) == (
        "curta na 2ª vez", "a 1ª: mais de 24 letras; 17 letras", True)


def test_dos_jeitos_da_frase_da_capa_vai_o_1o_que_segue_a_regra_sem_pedir_de_novo(monkeypatch):
    # 25/12/2026: com um jeito só, 16 de 30 frases passavam das 24 letras, e cada uma pedia a IA outra vez.
    import json
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Removedor de Bolinhas", "vantagem": "Remove bolinhas de tecido",
        "capa": ["Removedor de bolinhas de roupa", "Remove bolinhas", "Removedor sem fio", "Removedor"]}), [])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    assert textos["capa"] == "Remove bolinhas" and textos["capa_opcao"] == 2 and "capa_de_novo" not in textos and not pedidos
    assert edicao_video.registro_da_frase(textos, textos["capa"]) == ("curta", "a 2ª opção; 15 letras", True)
    # Nenhum dos três serve: a 1ª volta à IA, com o que estava errado nela.
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Removedor de Bolinhas", "vantagem": "Remove bolinhas de tecido",
        "capa": ["Removedor de bolinhas de roupa", "Melhor visibilidade", "Removedor"]}), ["Removedor sem fio"])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    assert textos["capa"] == "Removedor sem fio" and textos["capa_de_novo"] == edicao_video.LONGA_DEMAIS
    assert "tem 30 caracteres, mais que 24" in pedidos[0]


def test_frase_da_capa_sem_dizer_o_que_e_o_produto_volta_a_ia(monkeypatch):
    # A P122: a frase começa pelo que é o produto. "Melhor visibilidade", numa viseira de carro,
    # só trazia a vantagem: volta à IA, que reescreve começando pelo produto.
    import json
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Viseira para Carro", "vantagem": "Melhor visibilidade", "capa": "Melhor visibilidade"}),
        ["Viseira contra o sol"])
    textos = edicao_video.textos_da_tela("v.mp4", "Viseira")
    assert textos["capa"] == "Viseira contra o sol" and textos["capa_de_novo"] == edicao_video.SEM_O_PRODUTO
    assert '"Melhor visibilidade" não começa pelo que é o produto' in pedidos[0]


def test_sem_a_frase_certa_nem_na_2a_vez_a_capa_vai_com_o_nome_e_o_registro_diz_por_que(monkeypatch):
    import json
    _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Removedor de Bolinhas", "vantagem": "Remove bolinhas de tecido",
        "capa": "Removedor de bolinhas de roupa"}), ["Removedor de bolinhas elétrico"])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    # Escolha do Rafael (02/11, P131 1): sem a frase certa nem na 2ª vez, o nome do produto, que diz o
    # que ele é; sem o nome, a vantagem.
    assert "capa" not in textos and edicao_video.frase_da_capa(textos) == "Removedor de Bolinhas"
    assert edicao_video.registro_da_frase(textos, edicao_video.frase_da_capa(textos)) == (
        "o nome (sem a curta)", "a 1ª: mais de 24 letras; a 2ª: mais de 24 letras; 21 letras", None)
    sem_nome = {"vantagem": "Remove bolinhas de tecido", "capa_de_novo": edicao_video.SEM_FRASE,
                "sem_a_capa": edicao_video.SEM_FRASE}
    assert edicao_video.frase_da_capa(sem_nome) == "Remove bolinhas de tecido"
    assert edicao_video.registro_da_frase(sem_nome, edicao_video.frase_da_capa(sem_nome)) == (
        "a vantagem (sem a curta nem o nome)", "a 1ª: sem frase; a 2ª: sem frase; 25 letras", None)
    # O nome comprido cabe em duas linhas, no retângulo da frase na faixa de cima (P188 2).
    esquerda, cima, direita, baixo = edicao_video.lugar_das_letras_na_grade()
    fonte, linhas = edicao_video._quebra_da_grade("Removedor de Bolinhas Elétrico", _fonte_da_capa(), direita - esquerda,
                                                  baixo - cima)
    assert len(linhas) == 2 and fonte.size >= edicao_video.LETRAS_NA_GRADE[1]
    # Sem a frase da IA nenhuma vez (a IA de texto sem resposta).
    _ia_dos_textos(monkeypatch, json.dumps({"nome": "Removedor de Bolinhas", "vantagem": "Remove bolinhas"}), [])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    assert (textos["capa_de_novo"], textos["sem_a_capa"]) == (edicao_video.SEM_FRASE, edicao_video.SEM_FRASE)
    # Sem o nome nem a vantagem, a IA não teria de onde tirar a frase: não pede de novo.
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({"lugar": "meio"}), ["Removedor sem fio"])
    textos = edicao_video.textos_da_tela("v.mp4", "Removedor")
    assert pedidos == [] and "capa" not in textos and edicao_video.frase_da_capa(textos) == ""


# --- A marca nos nossos textos (P345 1, capa das amostras de 22/12) ---

def _registro_da_marca():
    import registro_processos as rp
    return [(r[2], r[3]) for r in rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_MARCA, "2000-01-01 00:00:00")]


def test_capa_com_a_marca_volta_a_ia_e_vai_com_o_que_o_produto_e(monkeypatch):
    # Uma capa das amostras de 22/12 saiu com a marca e a linha do kit, embora o pedido já dissesse "nunca o nome de uma
    # marca" (P345 1): a IA diz também as marcas que vê, e o servidor confere.
    import json
    pedidos = _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Kit Cabelo Fada Marca Tal", "vantagem": "Quatro itens num kit só", "capa": "Kit Fada Marca Tal",
        "gancho": "Meu cabelo mudou", "chamada": "Garanta o seu kit da Marca Tal!", "marcas": ["Marca Tal", "Fada"]}),
        ["Kit completo para cabelo"])
    textos = edicao_video.textos_da_tela("v.mp4", "Kit Cabelo Fada Marca Tal 4 itens")
    assert textos["capa"] == "Kit completo para cabelo" and textos["capa_de_novo"] == edicao_video.COM_A_MARCA
    # O pedido diz qual nome não entra; o do nome e o da chamada saem, e o resto do texto fica.
    assert '"Kit Fada Marca Tal" traz o nome de uma marca (marca tal, fada)' in pedidos[0]
    assert (textos["nome"], textos["chamada"], textos["vantagem"], textos["gancho"]) == (
        "Kit Cabelo", "Garanta o seu kit", "Quatro itens num kit só", "Meu cabelo mudou")
    assert _registro_da_marca() == [(edicao_video.MARCA_TIRADA, "a capa, o nome, a chamada")]
    # Com a marca também na 2ª vez, vai o nome sem ela.
    _ia_dos_textos(monkeypatch, json.dumps({
        "nome": "Perfume Fada", "vantagem": "Perfume Fada dura o dia todo", "capa": "Perfume Fada",
        "gancho": "Todo mundo ama Fada", "marcas": ["Fada"]}), ["Perfume Fada doce"])
    textos = edicao_video.textos_da_tela("v.mp4", "Perfume Fada")
    assert "capa" not in textos and edicao_video.frase_da_capa(textos) == "Perfume"
    # A vantagem e a frase do começo com a marca ficam de fora: sem a palavra, perderiam o sentido.
    assert (textos["vantagem"], textos["gancho"]) == ("", "")
    assert edicao_video.partes_na_tela(textos)[:2] == ("Perfume", None)


def test_sem_marca_ou_sem_a_lista_os_textos_ficam_como_vieram(monkeypatch):
    import json
    resposta = {"nome": "Copo Térmico", "vantagem": "Mantém gelado", "capa": "Copo térmico gelado",
                "gancho": "Achei na Shopee o copo", "chamada": "Garanta na Shopee"}
    for marcas, registro in (([], (edicao_video.SEM_MARCA, "")), (None, (edicao_video.MARCAS_SEM_RESPOSTA, "")),
                             # A Shopee não é a marca do produto, e palavra solta ou curta demais não casa com nada.
                             (["Shopee", "de", "Kit", "X", 7], (edicao_video.SEM_MARCA, ""))):
        _ia_dos_textos(monkeypatch, json.dumps(dict(resposta, **({} if marcas is None else {"marcas": marcas}))), [])
        textos = edicao_video.textos_da_tela("v.mp4", "Copo")
        assert {chave: textos[chave] for chave in resposta} == resposta
        assert _registro_da_marca()[-1] == registro
    assert '"marcas": []' in edicao_video.PROMPT_DOS_TEXTOS


def test_o_texto_sem_a_marca_perde_so_as_palavras_dela():
    marcas = edicao_video.marcas_do_produto(["Marca-Tal", "Fadá"])
    assert marcas == [["marca", "tal"], ["fada"]]
    for texto, limpo in (("Garanta o seu kit da Marca Tal!", "Garanta o seu kit"), ("Garanta já o Fada aqui", "Garanta já aqui"),
                         ("Perfume FADA, 50 ml", "Perfume 50 ml"), ("Kit Marca Tal", ""), ("Kit da Fada", ""),
                         ("Fadas de pelúcia", "Fadas de pelúcia"), ("A marca é boa", "A marca é boa"), ("", "")):
        assert edicao_video.sem_a_marca(texto, marcas) == limpo, texto
    assert edicao_video.marcas_do_produto("Marca Tal") is None


def test_frase_da_capa_comeca_pelo_que_e_o_produto():
    # A 1ª palavra (sem artigo nem número na frente) tem o mesmo começo de uma palavra do nome:
    # o plural, o diminutivo e o acento não atrapalham.
    for frase, nome in (("Travessas 3 tamanhos", "Travessa de Vidro"), ("Sapatinho macio", "Sapato Infantil"),
                        ("Mesinha dobrável", "Mesa Portátil"), ("A calça que modela", "Calça Jeans Feminina"),
                        ("3 travessas de vidro", "Travessas"), ("Tênis bem leve", "Tenis Casual"),
                        ("Copo sempre gelado", "Kit Copo Térmico"), ("Calça que modela", "")):
        assert edicao_video.comeca_pelo_produto(frase, nome), (frase, nome)
    for frase, nome in (("Melhor visibilidade", "Viseira para Carro"), ("Conforto e estilo", "Tênis Infantil"),
                        ("Bolsa de praia", "Bolinhas de Gel"), ("Caimento impecável", "Calça Jeans")):
        assert not edicao_video.comeca_pelo_produto(frase, nome), (frase, nome)
    # De 2 a 5 palavras, até 24 letras (P345 1).
    assert edicao_video.por_que_a_frase_nao_serve("Removedor", "Removedor") == edicao_video.FORA_DAS_PALAVRAS
    serve = edicao_video.por_que_a_frase_nao_serve
    assert serve("Kit de 3 a 5 potes", "Kit de Potes") == edicao_video.FORA_DAS_PALAVRAS
    assert serve("Kit 3 travessas de vidro", "Kit Travessas de Vidro") == ""
    assert serve("Kit 3 travessas de vidros", "Kit Travessas") == edicao_video.LONGA_DEMAIS
    assert edicao_video.por_que_a_frase_nao_serve("Calça que modela bem demais", "Calça") == edicao_video.LONGA_DEMAIS
    assert edicao_video.por_que_a_frase_nao_serve("", "Calça") == edicao_video.SEM_FRASE
    assert edicao_video.por_que_a_frase_nao_serve("Calça que modela", "Calça Jeans") == ""


def test_frase_da_capa_sem_o_elogio_vazio_com_a_medida_curta_e_o_comeco_do_anuncio(monkeypatch):
    # Dois vídeos de 01/01/2027: "Garrafão térmico 5 litros" tem 25 letras, e a 2ª resposta da IA foi "Garrafão térmico bom"; e
    # "Cortador de filme" dava lugar a "Dispenser de papel", porque a IA chamou o cortador de "Dispenser Papel Filme".
    pedidas = []
    monkeypatch.setattr(edicao_video, "_pedir_a_frase_de_novo", lambda *a, **k: pedidas.append(a) or "Garrafão térmico muito bom")
    capa = lambda opcoes, nome, anuncio="": edicao_video._com_a_frase_da_capa(opcoes, {"nome": nome}, (), anuncio)
    garrafao = ["Garrafão térmico 5 litros", "Galão de água térmica", "Botijão térmico"]
    assert capa(garrafao, "Garrafão Térmico com Torneira")["capa"] == "Garrafão térmico 5L" and not pedidas
    assert capa(garrafao[1:], "Garrafão Térmico com Torneira")["capa"] == "Garrafão térmico" and pedidas
    anuncio = "Cortador de Plástico Filme PVC Dispenser de Papel Filme com Lâmina Interna para Cortes Rápidos"
    assert capa(["Cortador de filme", "Dispenser de papel"], "Dispenser Papel Filme", anuncio)["capa"] == "Cortador de filme"
    assert capa(["Cortador de filme", "Dispenser de papel"], "Dispenser Papel Filme")["capa"] == "Dispenser de papel"
    # Só a 1ª palavra do anúncio diz o que ele é; o kit e o número não contam, e a vantagem que vem depois também não.
    assert edicao_video.comeca_pelo_produto("Marmita com trava", "Kit Potes", "Kit 10 Marmita Potes 800ml com Travas Laterais")
    assert not edicao_video.comeca_pelo_produto("Travas laterais", "Kit Potes", "Kit 10 Marmita Potes 800ml com Travas Laterais")
    # O que diz algo do produto fica, e o elogio que é só metade do nome também; a medida que já cabe fica por extenso.
    for frase, certa in (("Fone de ouvido top", "Fone de ouvido"), ("Caneca bom dia", "Caneca bom dia"), ("Fone ótimo", "Fone"),
                         ("Tapete de 2 metros", "Tapete de 2 metros"), ("Organizador de 30 centímetros", "Organizador de 30cm")):
        assert edicao_video._enxuta(frase) == certa, frase


def test_frase_da_capa_e_o_nome_como_o_comprador_procura_e_a_vantagem_so_se_couber():
    # Escolha do Rafael (30/11, P345 1, do vídeo dele das 07:58 com a grade do Perfil): com o produto e a
    # vantagem em até 20 letras (P122), a IA cortava o que diz o tipo ("Aquecedor rápido" num aquecedor de
    # mamadeira parecia de ambiente). A capa diz o nome do produto como o comprador procura, o tipo e para
    # que serve, até 24 letras; a vantagem só entra se couber; nunca o nome de uma marca.
    for prompt in (edicao_video.prompt_dos_textos("Calça"), edicao_video._CAPA_NO_PROMPT):
        for pedaco in ("o nome do produto como o comprador procura na Shopee", "diz o tipo e para que serve",
                       "só entra depois do nome, se ainda couber", "nunca o nome de uma marca",
                       "de três jeitos, do melhor para o mais curto, cada um de 2 a 5 palavras e até 24 caracteres"):
            assert pedaco in prompt, pedaco
        assert "começa pelo que é o produto e traz a vantagem" not in prompt
    assert "Nunca o nome de uma marca" in edicao_video.PROMPT_DA_FRASE_DA_CAPA
    # Os exemplos que a IA recebe seguem a regra e cabem no retângulo da frase em letra grande; o nome com
    # a vantagem a mais, sem caber nas 24 letras, encolheria a letra quase pela metade.
    esquerda, cima, direita, baixo = edicao_video.lugar_das_letras_na_grade()
    largura, altura = direita - esquerda, baixo - cima
    for exemplo, nome in (("Aquecedor de mamadeira", "Aquecedor de Mamadeira"), ("Serra mármore", "Serra Mármore"),
                          ("Caixa de som com luzes", "Caixa de Som"), ("Mop giratório que seca", "Mop Giratório")):
        assert f'"{exemplo}"' in edicao_video._CAPA_NO_PROMPT, exemplo
        assert f'"{exemplo}"' in edicao_video.PROMPT_DA_FRASE_DA_CAPA, exemplo
        assert edicao_video.por_que_a_frase_nao_serve(exemplo, nome) == "", exemplo
        fonte, linhas = edicao_video._quebra_da_grade(exemplo, _fonte_da_capa(), largura, altura)
        assert len(linhas) <= 2 and fonte.size >= 60, exemplo
    fonte, _linhas = edicao_video._quebra_da_grade("Kit 3 travessas de vidro", _fonte_da_capa(), largura, altura)
    assert fonte.size >= 56
    fonte, _linhas = edicao_video._quebra_da_grade("Aquecedor de mamadeira rápido", _fonte_da_capa(), largura, altura)
    assert fonte.size < 50


def test_capa_vai_com_a_frase_curta_e_sem_ela_com_o_nome(monkeypatch, tmp_path):
    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    frases = []
    # A capa do vídeo aberto (P129) usa a mesma frase: conta só a da grade.
    monkeypatch.setattr(edicao_video, "_capa_da_vez",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: (None if no_video else
                                                                                     frases.append(frase))
                        or b"\x89PNG")
    monkeypatch.setattr(edicao_video, "editar", lambda *a, **k: "")
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    destino = str(tmp_path / "r.mp4")
    longa = {"nome": "Cubo", "vantagem": "Estimula o desenvolvimento do bebê", "lugar": "alto"}
    _textos_da_tela(monkeypatch, dict(longa, capa="Estimula o bebê"))
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Cubo")
    _textos_da_tela(monkeypatch, longa)
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Cubo")
    # Sem a curta, o nome do produto (P131).
    assert frases == ["Estimula o bebê", "Cubo"]
    registro = [(r, d) for _m, _p, r, d, _o in rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_FRASE_DA_CAPA,
                                                            "2000-01-01 00:00:00")]
    assert registro == [("curta", "15 letras"), ("o nome (sem a curta)", "4 letras")]


def test_sem_a_miniatura_o_canto_mostra_o_proprio_video(tmp_path):
    # Escolha do Rafael (29/10, P81): com o ffmpeg de verdade, sem a nossa miniatura o canto de
    # cima à direita fica com o próprio vídeo; com ela, com a foto do produto.
    if not shutil.which("ffmpeg"):
        assert edicao_video.editar(str(tmp_path / "nao_existe.mp4"), b"foto", str(tmp_path / "r.mp4"),
                                   miniatura=False) != ""
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=4",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    # Escolha do Rafael (29/10, P97): a miniatura menor fica no mesmo canto de cima à direita;
    # a ponta de baixo à esquerda da de sempre volta a mostrar o próprio vídeo.
    (cx, cy), lado = edicao_video.CANTO_DA_MINIATURA, edicao_video.LARGURA_DA_MINIATURA
    dentro_do_canto, ponta_de_baixo = (cx - 26, cy + 22), (cx - lado + 14, cy + lado - 13)
    for miniatura, azuis in ((True, (True, True, True)), (False, (False, False, False)),
                             (lado * 3 // 4 // 2 * 2, (True, True, False))):
        destino = tmp_path / f"editado_{miniatura}.mp4"
        assert edicao_video.editar(str(video), foto.read_bytes(), str(destino), miniatura=miniatura) == ""
        quadro = tmp_path / f"quadro_{miniatura}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-ss", "3", "-i", str(destino), "-frames:v", "1", str(quadro)],
                       check=True)
        with na_tela_menor(quadro) as imagem:
            for ponto, azul in zip((edicao_video.CENTRO_DA_MINIATURA, dentro_do_canto, ponta_de_baixo), azuis):
                r, g, b = imagem.convert("RGB").getpixel(ponto)
                assert (b > r + 60) == azul, (miniatura, ponto)


def test_miniatura_vai_com_a_moldura_e_a_foto_do_comeco_como_antes(monkeypatch, tmp_path):
    # Pedido do Rafael (vídeo das 15:35 de 01/11, P115): a moldura laranja com os cantos
    # arredondados em volta da miniatura, dentro do lugar de sempre dela. A foto do começo volta a
    # ser como antes, sem a moldura (vídeo das 22:01 de 01/11, P119).
    pedidos, molduras = [], []

    def com_foto_e_miniatura(video, foto, destino, segundos, largura, centro, *args, outras=(), **opcoes):
        pedidos.append((foto, largura, centro, args[4], list(outras)))
        molduras.append(opcoes.get("moldura"))
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", com_foto_e_miniatura)
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, outras_fotos=[_foto_jpg()]) == ""
    foto, largura, centro, capa, outras = pedidos[-1]
    # A moldura do cartão do produto vai junto (P128).
    assert molduras[-1] == edicao_video.moldura_do_cartao() and molduras[-1][:8] == b"\x89PNG\r\n\x1a\n"
    assert (largura, centro) == (edicao_video.LARGURA_DA_MINIATURA, edicao_video.CENTRO_DA_MINIATURA)
    for miniatura in [foto] + outras:
        imagem = na_tela_menor(miniatura)
        assert imagem.mode == "RGBA" and imagem.size == (largura, largura)
        # Os cantos transparentes, a moldura laranja na borda e a foto no meio.
        assert imagem.getpixel((0, 0))[3] == 0 and imagem.getpixel((largura - 1, largura - 1))[3] == 0
        assert _cor_de(imagem.convert("RGB"), (largura // 2, 2), edicao_video.LARANJA_DA_SHOPEE)
        assert _cor_de(imagem.convert("RGB"), (largura // 2, largura // 2), (200, 120, 40))
    # Sem a capa, a foto do começo vai como antes: a do anúncio, em tela cheia no fundo preto,
    # sem a moldura da miniatura (P119).
    assert capa == edicao_video.foto_em_tela_cheia(_foto_jpg())
    # A miniatura menor (P97) leva a moldura do tamanho dela; sem a miniatura (P81), a foto vai
    # como veio; a foto que não abre também (o ffmpeg diz o motivo).
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, miniatura=120) == ""
    assert na_tela_menor(pedidos[-1][0]).size == (120, 120)
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, miniatura=False) == ""
    assert pedidos[-1][0] == _foto_jpg()
    assert edicao_video.editar("v.mp4", b"nao abre", destino) == ""
    assert pedidos[-1][0] == b"nao abre" and pedidos[-1][3] is None
    # Com a capa (a da frase, a dos avisos), ela abre o vídeo como veio.
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, capa=b"capa") == ""
    assert pedidos[-1][3] == b"capa"


def test_fotos_que_cabem_com_pelo_menos_3_segundos_cada():
    # Escolha do Rafael (30/10, P103): cada foto da miniatura que troca fica pelo menos 3 s; no
    # vídeo curto demais para todas, ficam as primeiras, as que pagam mais por venda.
    assert edicao_video.MINIMO_POR_FOTO == 3
    casos = ((30, 4), (60, 2), (15, 6), (14.9, 6), (5, 3), (0, 3), (9, 1))
    assert [edicao_video.fotos_que_cabem(duracao, quantas) for duracao, quantas in casos] == [4, 2, 5, 4, 1, 1, 1]


def test_a_miniatura_troca_entre_todas_as_fotos_uma_volta_so(monkeypatch, tmp_path):
    # Escolha do Rafael (30/10, P103): a miniatura troca, no mesmo canto, entre a foto do 1º
    # produto e as outras fotos diferentes dos produtos do post, na ordem, uma volta só, com o
    # vídeo dividido igual (9 s com 3 fotos: 3 s cada), e a última fica até o fim. As outras fotos
    # entram por último: a seta e o som continuam com os mesmos números. Cada foto cabe no quadrado
    # da miniatura, sem esticar.
    comandos = _programas(monkeypatch)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda caminho: 9.0)
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar("video.mp4", b"foto", destino, outras_fotos=[b"bola", b"triangulo"]) == ""
    ffmpeg = comandos[-1]
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    entradas = [ffmpeg[i + 1] for i, parte in enumerate(ffmpeg) if parte == "-i"]
    # A moldura do cartão do produto (P128) entra por último: as outras entradas não mudam de número.
    assert len(entradas) == 8 and entradas[3] == edicao_video.SETA and entradas[7].endswith("moldura.png")
    assert entradas[5].endswith("outra_0.jpg") and entradas[6].endswith("outra_1.jpg")
    lado = videos.px(edicao_video.LARGURA_DA_MINIATURA)
    quadrado = (f"scale={lado}:{lado}:force_original_aspect_ratio=decrease,format=rgba,"
                f"pad={lado}:{lado}:(ow-iw)/2:(oh-ih)/2:color=black@0")
    assert all(f"[{entrada}:v]{quadrado},{videos.POR_CIMA}[mini{n}]" in filtro for n, entrada in enumerate((2, 5, 6)))
    mx, my = (videos.px(medida) for medida in edicao_video.CENTRO_DA_MINIATURA)
    lugar = f"overlay=x={mx}-w/2:y={my}-h/2:shortest=1"
    assert f"[corpo][mini0]{lugar}:enable='lt(t,3.000)'[mini0_no_corpo]" in filtro
    assert f"[mini0_no_corpo][mini1]{lugar}:enable='gte(t,3.000)*lt(t,6.000)'[mini1_no_corpo]" in filtro
    assert f"[mini1_no_corpo][mini2]{lugar}:enable='gte(t,6.000)'[semmoldura]" in filtro
    assert _mao_no_filtro() in filtro and "[4:a][som]concat=n=2:v=0:a=1[a]" in filtro
    # A foto que não abre fica de fora, e as que sobram dividem o vídeo igual.
    monkeypatch.setattr(edicao_video.videos, "imagem_abre", lambda caminho: not caminho.endswith("outra_0.jpg"))
    assert edicao_video.editar("video.mp4", b"foto", destino, outras_fotos=[b"nao abre", b"triangulo"]) == ""
    ffmpeg = comandos[-1]
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    entradas = [ffmpeg[i + 1] for i, parte in enumerate(ffmpeg) if parte == "-i"]
    assert len(entradas) == 7 and entradas[5].endswith("outra_1.jpg")
    assert "enable='lt(t,4.500)'" in filtro and "enable='gte(t,4.500)'[semmoldura]" in filtro
    # Sem a nossa miniatura (P81), nada troca, e as outras fotos nem entram; sem a duração do
    # vídeo, a miniatura fica uma só.
    assert edicao_video.editar("video.mp4", b"foto", destino, miniatura=False, outras_fotos=[b"bola"]) == ""
    ffmpeg = comandos[-1]
    assert "mini0" not in ffmpeg[ffmpeg.index("-filter_complex") + 1] and ffmpeg.count("-i") == 6
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda caminho: 0.0)
    assert edicao_video.editar("video.mp4", b"foto", destino, outras_fotos=[b"bola"]) == ""
    ffmpeg = comandos[-1]
    assert f"[2:v]scale={lado}:-2,{videos.POR_CIMA},{videos.REPETIR}[mini]" in ffmpeg[ffmpeg.index("-filter_complex") + 1] and ffmpeg.count("-i") == 6
    # No que vai ao ar, o registro diz; sem a nossa miniatura, não.
    _versoes_de_mentira(monkeypatch)
    pedidas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        pedidas.append(list(outras_fotos))
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    _textos_da_tela(monkeypatch, {"nome": "Cubo", "vantagem": "Estimula o bebê", "lugar": "alto"})
    como = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Cubo", outras_fotos=[b"bola", b"tri"])[1]
    assert como.endswith(edicao_video.COM_A_MINIATURA_ALTERNADA) and pedidas == [[b"bola", b"tri"]]
    _textos_da_tela(monkeypatch, {"nome": "Cubo", "vantagem": "Estimula o bebê", "lugar": "alto",
                                  "canto_ocupado": True})
    como = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Cubo", outras_fotos=[b"bola"])[1]
    assert edicao_video.COM_A_MINIATURA_ALTERNADA not in como
    como = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Cubo")[1]
    assert edicao_video.COM_A_MINIATURA_ALTERNADA not in como


def test_a_miniatura_de_verdade_mostra_cada_foto_uma_vez_pelo_mesmo_tempo(tmp_path):
    # Com o ffmpeg de verdade (P103): vídeo de 9 s com 3 fotos, 3 s cada, na ordem do post; a foto
    # em pé cabe no quadrado da miniatura e não desce além dele.
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=9",
                    str(video)], check=True)
    fotos = {}
    for nome, cor, tamanho in (("azul", "0x3060a0", "200x200"), ("vermelha", "0xc03030", "200x200"),
                               ("verde", "0x30a040", "100x200")):
        fotos[nome] = tmp_path / f"{nome}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={cor}:size={tamanho}",
                        "-frames:v", "1", str(fotos[nome])], check=True)
    destino = tmp_path / "editado.mp4"
    assert edicao_video.editar(str(video), fotos["azul"].read_bytes(), str(destino),
                               outras_fotos=[fotos["vermelha"].read_bytes(), fotos["verde"].read_bytes()]) == ""

    def cor(segundo, ponto=edicao_video.CENTRO_DA_MINIATURA):
        quadro = tmp_path / f"quadro_{segundo}.ppm"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(segundo), "-i", str(destino), "-frames:v", "1",
                        str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            r, g, b = imagem.convert("RGB").getpixel(ponto)
        if min(r, g, b) > 150:
            return "fundo"
        return "azul" if b > r + 60 else "vermelha" if r > b + 60 else "verde" if g > r + 60 and g > b + 60 else "?"

    # O vídeo começa depois dos 2 s da foto: 1,5 s, 4,5 s e 7,5 s do vídeo.
    assert [cor(s) for s in (3.5, 6.5, 9.5)] == ["azul", "vermelha", "verde"]
    centro_x, centro_y = edicao_video.CENTRO_DA_MINIATURA
    assert cor(9.5, (centro_x, centro_y + edicao_video.LARGURA_DA_MINIATURA // 2 + 20)) == "fundo"


def test_sem_a_nossa_miniatura_quando_o_criador_ja_pos_coisa_no_canto(monkeypatch, tmp_path):
    # Escolha do Rafael (29/10, P81): no vídeo da cortina, o criador já tinha posto a colagem das
    # cores no alto, e a nossa miniatura cobriu a ponta dela. Quando a IA vê foto, quadro, texto
    # ou figura do criador no canto de cima à direita, a nossa miniatura fica de fora (a foto do
    # começo, a seta e as legendas continuam), e o registro diz.
    _versoes_de_mentira(monkeypatch)
    miniaturas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        miniaturas.append(miniatura)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    destino = str(tmp_path / "r.mp4")
    ocupado = {"nome": "Cortina", "vantagem": "Tecido com relevo", "lugar": "alto", "canto_ocupado": True}
    _textos_da_tela(monkeypatch, ocupado)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Cortina") == (
        "", edicao_video.COM_LEGENDAS + edicao_video.SEM_A_MINIATURA, "")
    assert miniaturas == [0]
    # Canto livre, ou sem a resposta da IA: a miniatura vai, como sempre.
    for textos in (dict(ocupado, canto_ocupado=False), {}):
        miniaturas.clear()
        _textos_da_tela(monkeypatch, textos)
        assert edicao_video.SEM_A_MINIATURA not in edicao_video.editar_para_postar("v.mp4", b"foto", destino,
                                                                                  "Cortina")[1]
        assert miniaturas == [edicao_video.LARGURA_DA_MINIATURA]
    # Sem o Editor 2, o Editor 1 também vai sem ela.
    _o_editor_2_nao_sai(monkeypatch)
    _textos_da_tela(monkeypatch, ocupado)
    miniaturas.clear()
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Cortina")[1] == (
        edicao_video.SO_COM_O_EDITOR_1 + edicao_video.SEM_A_MINIATURA)
    assert miniaturas == [0]


def test_canto_so_com_o_que_foi_filmado_nao_tira_a_miniatura(monkeypatch, tmp_path):
    # Vídeo do Rafael das 22:38 de 02/11 ("Pq não veio a miniatura?"): a IA contou como coisa do
    # criador no alto a caixa do produto, filmada atrás do brinquedo, e a miniatura saiu (P81).
    # Quando a resposta tira ou diminui a miniatura, uma pergunta só sobre o canto confere: só
    # filmado, a miniatura fica do tamanho de sempre; com algo posto por cima, ou sem resposta,
    # fica a 1ª.
    import json

    import api_gemini
    primeira = {"nome": "Brinquedo Fofo", "vantagem": "Macio de apertar", "lugar": "alto", "canto_ocupado": True,
                "por_cima_no_alto": [{"esquerda": 60, "direita": 100, "topo": 3, "base": 35}]}
    pedidos = []

    def com_o_canto(por_cima, resposta=primeira):
        async def analisar(video, prompt, imagens=None):
            canto = "Olhe só o canto de cima à direita" in prompt
            pedidos.append("canto" if canto else "textos")
            if canto:
                return json.dumps({"o_que_ha_no_canto": "a caixa do produto", "por_cima_na_edicao": por_cima})
            return json.dumps(resposta)
        monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)

    async def texto(prompt, imagens=None):
        return None
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", texto)
    com_o_canto(False)
    textos = edicao_video.textos_da_tela("v.mp4", "Brinquedo")
    assert pedidos == ["textos", "canto"]
    assert edicao_video.miniatura_no_video(textos) == edicao_video.LARGURA_DA_MINIATURA
    assert textos["canto_filmado"] == "a coisa do criador no alto começa a 3% da altura"
    for por_cima in (True, None):
        com_o_canto(por_cima)
        textos = edicao_video.textos_da_tela("v.mp4", "Brinquedo")
        assert edicao_video.miniatura_no_video(textos) == 0 and "canto_filmado" not in textos
    # Com o canto livre na 1ª resposta, não há o que conferir: uma chamada só.
    pedidos.clear()
    com_o_canto(False, dict(primeira, canto_ocupado=False, por_cima_no_alto=[]))
    edicao_video.textos_da_tela("v.mp4", "Brinquedo")
    assert pedidos == ["textos"]
    # No que vai ao ar, o registro diz que a miniatura ficou e o que a 1ª resposta dizia.
    _versoes_de_mentira(monkeypatch)
    miniaturas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        miniaturas.append(miniatura)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    _textos_da_tela(monkeypatch, {"nome": "Brinquedo Fofo", "lugar": "alto", "canto_ocupado": False,
                                  "canto_filmado": "a coisa do criador no alto começa a 3% da altura"})
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Brinquedo")
    assert miniaturas == [edicao_video.LARGURA_DA_MINIATURA]
    linhas = [(l[2], l[3]) for l in edicao_video.registro_processos.contagem("2000-01-01 00:00:00")
              if l[1] == edicao_video.PROCESSO_DO_CANTO]
    assert linhas == [(edicao_video.CANTO_FILMADO, "a 1ª resposta: a coisa do criador no alto começa a 3% da altura")]


def test_a_miniatura_sai_quando_a_legenda_do_criador_passa_por_ela(monkeypatch, tmp_path):
    # Print do Rafael (29/10): num rascunho, a legenda do criador, centralizada logo abaixo da
    # barra de busca, passava por baixo da ponta da nossa miniatura, e a IA tinha dito que o
    # canto estava livre (P81). Ela diz também onde fica cada coisa que o criador pôs por cima
    # do vídeo (desde a P212 1, em qualquer parte da tela e com o tempo), e a miniatura não passa
    # por nenhuma, com a folga: diminui para ficar acima dela (P97) ou, quando nem com 2/3 do
    # tamanho cabe, sai. A lista de antes, só do alto e sem o tempo, ainda é lida.
    for prompt in (edicao_video.PROMPT_DOS_TEXTOS, edicao_video.PROMPT_DAS_VERSOES):
        assert "\"por_cima_do_video\"" in prompt and "em qualquer parte da tela" in prompt
        assert "em qualquer momento do vídeo" in prompt
    legenda = {"esquerda": 29, "direita": 69, "topo": 11, "base": 14}
    textos = edicao_video._nome_lugar_e_falas({"canto_ocupado": False, "por_cima_no_alto": [legenda]})
    assert textos == {"canto_ocupado": False, "por_cima": [(29.0, 69.0, 11.0, 14.0)]}
    assert edicao_video.miniatura_no_video(textos) == 0
    # A IA errando um pouco para fora da miniatura (até uns 66% da largura) ainda conta, pela folga.
    assert edicao_video.miniatura_no_video({"por_cima": [(30.0, 66.5, 11.0, 14.0)]}) == 0
    # Longe dela (no alto à esquerda, ou logo abaixo), a miniatura fica inteira.
    for longe in ((5.0, 50.0, 5.0, 12.0), (20.0, 80.0, 29.0, 33.0)):
        assert edicao_video.miniatura_no_video({"canto_ocupado": False, "por_cima": [longe]}) == (
            edicao_video.LARGURA_DA_MINIATURA)
    # Resposta em fração, com os lados trocados, ou sem os quatro números.
    assert edicao_video._por_cima_no_alto([{"esquerda": 0.69, "direita": 0.29, "topo": 0.18, "base": 0.15},
                                           {"esquerda": "x"}, "texto", {"esquerda": 1, "direita": 2},
                                           {"esquerda": float("nan"), "direita": 2, "topo": 1, "base": 2}]) == [
        (29.0, 69.0, 15.0, 18.0)]
    assert edicao_video._por_cima_no_alto(None) == [] and "por_cima" not in edicao_video._nome_lugar_e_falas(
        {"por_cima_no_alto": []})
    # No que vai ao ar, ela desce para logo embaixo da legenda (25/12/2026, 19h: a miniatura vai em todo vídeo) e, com uma
    # legenda que chega ao meio da tela, onde ela encostaria na seta, o vídeo vai sem ela.
    _versoes_de_mentira(monkeypatch)
    miniaturas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        miniaturas.append((miniatura, escolhas.get(edicao_video.MINIATURA_ABAIXO)))
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", lambda _v, lugares, _n, _o, **_k: ([False] * len(lugares), ""))
    for base, desce in ((14.0, 60), (42.0, None)):
        _textos_da_tela(monkeypatch, {"nome": "Clipe de Unha", "vantagem": "Tira o gel sem esforço", "lugar": "alto",
                                      "texto_no_video": True, "canto_ocupado": False, "por_cima": [(29.0, 69.0, 11.0, base)]})
        como = edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Clipe de Unha")[1]
        assert como.endswith(edicao_video.SEM_A_MINIATURA) is not bool(desce)
        assert miniaturas.pop() == ((180, [desce, 180]) if desce else (0, None))


def test_a_miniatura_fica_do_tamanho_de_sempre_abaixo_da_barra_de_busca_e_longe_da_borda():
    # Vídeo do Rafael das 22:01 de 01/11 (P120): a miniatura ficava grudada no canto de cima à
    # direita, embaixo do ícone da barra de busca do app. A ponta de cima fica abaixo da barra de
    # busca e a da direita um pouco para dentro da borda que o app mostra. Print dele das 01:29 de
    # 02/11 (P121): uns 15% menor (152 px), ela ficou pequena demais; fica do tamanho de sempre.
    largura = edicao_video.LARGURA_DA_MINIATURA
    canto_x, canto_y = edicao_video.CANTO_DA_MINIATURA
    largura_da_tela, altura = edicao_video.TELA
    assert largura == 180 == largura_da_tela // 4
    assert canto_y >= edicao_video.FIM_DA_BARRA_DE_BUSCA + 5
    assert edicao_video.VISIVEL_NO_APP[1] - canto_x >= 12
    # Os textos do Editor 2 não passam por ela: o do alto fica ao lado, o do meio logo abaixo.
    x, _topo, largura_maxima, _linhas = edicao_video.LUGARES_DOS_TEXTOS["alto"]
    assert x + largura_maxima + 56 < canto_x - largura
    topo_do_meio = edicao_video.LUGARES_DOS_TEXTOS["meio"][1]
    assert topo_do_meio >= canto_y + largura + 10
    # O pedido à IA diz o lugar do meio onde ele fica, logo abaixo da miniatura.
    assert f"\"meio\" (centralizado, entre uns {round(topo_do_meio * 100 / altura)}% e" in edicao_video.PROMPT_DOS_TEXTOS
    # A IA olha o lugar onde ela fica, com a folga (P81), e o pedido diz o mesmo lugar.
    comeco, fim, desde, ate = edicao_video.CANTO_OLHADO_PELA_IA
    folga = edicao_video.FOLGA_DA_MINIATURA
    assert comeco * largura_da_tela / 100 <= canto_x - largura - folga and canto_x <= fim * largura_da_tela / 100
    assert desde * altura / 100 <= canto_y - folga and canto_y + largura + folga <= ate * altura / 100
    for pedir in (edicao_video.prompt_dos_textos, edicao_video.prompt_das_versoes):
        assert f"de uns {comeco}% a {fim}% da largura e de uns {desde}% a {ate}% da altura" in pedir("Bolsa")
    # O que o criador pôs bem no alto, acima dela, não a tira mais do vídeo.
    assert edicao_video.miniatura_no_video({"canto_ocupado": False, "por_cima": [(70.0, 95.0, 1.0, 7.0)]}) == largura


def test_a_miniatura_diminui_para_caber_acima_do_que_o_criador_pos(monkeypatch, tmp_path):
    # Escolha do Rafael (29/10, P97): no rascunho das 23:09, o balão de resposta da criadora
    # ficava logo abaixo do canto da nossa miniatura, e a folga a tirou, mas ela caberia acima
    # dele. A miniatura diminui, no mesmo canto, só o necessário para ficar acima da coisa do
    # criador sem encostar (a folga); menor que 2/3 do tamanho de sempre, fica de fora.
    editar_de_verdade = edicao_video.editar
    assert edicao_video.CANTO_DA_MINIATURA == (657, 150) and edicao_video.MENOR_MINIATURA == 120
    assert edicao_video.centro_da_miniatura(edicao_video.LARGURA_DA_MINIATURA) == edicao_video.CENTRO_DA_MINIATURA
    balao = (55.0, 95.0, 24.5, 30.0)
    largura = edicao_video.miniatura_no_video({"canto_ocupado": False, "por_cima": [balao]})
    assert largura == 132 and not edicao_video._cruza_a_miniatura(balao, largura)
    x, y = edicao_video.centro_da_miniatura(largura)
    assert (x + largura // 2, y - largura // 2) == edicao_video.CANTO_DA_MINIATURA
    # Sem encostar: a base da miniatura fica a folga acima do topo do balão.
    assert y + largura // 2 + edicao_video.FOLGA_DA_MINIATURA <= balao[2] * edicao_video.TELA[1] / 100
    # A IA viu o balão no canto (canto_ocupado) e disse onde: vale a conta do lugar.
    assert edicao_video.miniatura_no_video({"canto_ocupado": True, "por_cima": [balao]}) == 132
    # Com 2/3 do tamanho ainda vai; menor que isso, fica de fora.
    assert edicao_video.miniatura_no_video({"por_cima": [(55.0, 95.0, 23.5, 30.0)]}) == 120
    assert edicao_video.miniatura_no_video({"por_cima": [(55.0, 95.0, 23.4, 30.0)]}) == 0
    # Com várias, a mais alta decide.
    assert edicao_video.miniatura_no_video({"por_cima": [balao, (40.0, 80.0, 24.0, 28.0)]}) == 126
    # O canto ocupado sem nenhuma coisa no canto dizendo onde: fica de fora, como na P81.
    assert edicao_video.miniatura_no_video({"canto_ocupado": True, "por_cima": [(5.0, 40.0, 2.0, 8.0)]}) == 0
    # O que vai ao ar leva a miniatura menor, e o registro diz.
    _versoes_de_mentira(monkeypatch)
    miniaturas = []

    def editar(video, foto, destino, avisos=False, musica=None, capa=None, miniatura=True, outras_fotos=(),
               rotulo_de_ia=False, cor=None, escolhas=None, por_cima=(), anotar=None, segundos=None, letreiros=()):
        miniaturas.append(miniatura)
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    _textos_da_tela(monkeypatch, {"nome": "Mercadinho", "vantagem": "Brincar de vender", "lugar": "alto",
                                  "canto_ocupado": True, "por_cima": [balao]})
    como = edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Mercadinho")[1]
    assert como.endswith(edicao_video.COM_A_MINIATURA_MENOR) and miniaturas == [132]
    # A edição recebe a largura e o centro no mesmo canto.
    pedidos = []
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura",
                        lambda video, foto, destino, segundos, miniatura, centro, *resto, **opcoes: pedidos.append(
                            (miniatura, centro)) or "")
    for pedida, esperada in ((True, (180, (567, 240))), (132, (132, (591, 216))), (False, (0, (657, 150)))):
        assert editar_de_verdade("v.mp4", b"foto", str(tmp_path / "r.mp4"), miniatura=pedida) == ""
        assert pedidos.pop() == esperada

def test_os_quadros_do_criador_nao_tiram_as_nossas_legendas():
    # Escolha do Rafael (29/10, P82): a IA contava como texto próprio do vídeo (P52) os quadros
    # que o criador pôs por cima com a foto do produto (as cores, a quantidade), e as nossas
    # legendas saíam (4 de 9 rascunhos editados em 29/10). O texto dentro deles não conta mais,
    # e as legendas entram onde não os cobrem, no momento de cada uma (P212 1: a IA diz onde e
    # quando eles aparecem); a IA também diz se o canto da miniatura está livre.
    for prompt in (edicao_video.PROMPT_DOS_TEXTOS, edicao_video.PROMPT_DAS_VERSOES):
        assert "nem o texto dentro das fotos e quadros do produto que o vídeo pôs por cima" in prompt
        assert "Aqui não contam as fotos, quadros e textos que o próprio vídeo pôs por cima da imagem" in prompt
        assert "\"por_cima_do_video\"" in prompt
        assert "\"canto_ocupado\"" in prompt and "não contam marca d'água, logo nem nome do perfil" in prompt
    assert edicao_video._nome_lugar_e_falas({"canto_ocupado": True, "texto_no_video": "sim"}) == {
        "canto_ocupado": True}
    assert edicao_video.miniatura_no_video({"canto_ocupado": True}) == 0
    assert edicao_video.miniatura_no_video({"canto_ocupado": False}) == edicao_video.LARGURA_DA_MINIATURA
    assert edicao_video.miniatura_no_video({}) == edicao_video.LARGURA_DA_MINIATURA


def test_texto_do_criador_so_no_fim_nao_tira_os_nossos_textos(monkeypatch):
    # Rascunho dos fones de 02/11 (vídeo do Rafael das 09:21): as duas frases do criador só
    # apareciam nos últimos 5 s de 26, e a IA disse que o vídeo tinha texto próprio na maior
    # parte do tempo; o rascunho foi sem os nossos textos. A P52 vale para mais da metade do
    # tempo: a IA diz os trechos, e a conta é feita aqui.
    import api_gemini
    respostas, duracoes = [], []

    async def analisar(video, prompt, imagens=None):
        return respostas.pop(0)

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: duracoes.append(video) or 26.4)
    respostas.append('{"nome": "Fone", "lugar": "alto", "textos_do_video": [{"inicio": 20.5, "fim": 23.0}, '
                     '{"inicio": 23.0, "fim": 26.0}]}')
    textos = edicao_video.textos_da_tela("v.mp4", "Fone Marca X")
    assert textos["texto_no_video"] is False and textos["parte_com_texto"] == 0.21
    assert edicao_video.lugar_dos_textos(textos) == "alto"
    # Na maior parte do tempo, continua sem os nossos (o que se cruza conta uma vez).
    respostas.append('{"nome": "Fone", "lugar": "alto", "textos_do_video": [{"inicio": 0, "fim": 10}, '
                     '{"inicio": 5, "fim": 20}, {"inicio": 6, "fim": 8}]}')
    textos = edicao_video.textos_da_tela("v.mp4", "Fone Marca X")
    assert textos["texto_no_video"] is True and textos["parte_com_texto"] == 0.76
    assert edicao_video.lugar_dos_textos(textos) == edicao_video.SEM_LUGAR
    # As versões do exemplo seguem a mesma conta.
    respostas.append('{"nome": "Fone", "lugar": "meio", "textos_do_video": [{"inicio": 24, "fim": 99}]}')
    assert edicao_video.textos_das_versoes("v.mp4", "Fone Marca X")["texto_no_video"] is False
    # Sem nenhum trecho, a duração só é lida para os momentos dos nossos textos (P220 1), não para essa conta, e o
    # vídeo leva os nossos textos.
    duracoes.clear()
    respostas.append('{"nome": "Fone", "lugar": "alto", "textos_do_video": []}')
    assert "texto_no_video" not in edicao_video.textos_da_tela("v.mp4", "Fone Marca X") and len(duracoes) == 1
    # Os trechos: o que passa do fim do vídeo é cortado, e o que veio errado fica de fora.
    assert edicao_video._trechos_com_texto([{"inicio": 3, "fim": 1}, {"inicio": "x", "fim": 2}, "texto",
                                            {"inicio": -1, "fim": 2}, {"inicio": 2, "fim": 4.5}]) == [(2.0, 4.5)]
    assert edicao_video._trechos_com_texto(None) is None
    assert edicao_video.parte_com_texto_proprio([(8.0, 30.0)], 10.0) == 0.2
    assert edicao_video.parte_com_texto_proprio([(1.0, 2.0)], 0.0) is None


def test_o_que_foi_filmado_nao_conta_como_coisa_do_criador():
    # Rascunho dos fones de 02/11: a IA contou o nome escrito na capa de uma revista em cima da
    # mesa como texto do criador no canto da nossa miniatura (P81), e a miniatura saiu. Só conta
    # o que o criador acrescentou por cima na edição; cada texto nosso não cobre o que ele pôs
    # por cima no momento em que o texto aparece (P52, P82 e P212 1).
    for pedir in (edicao_video.prompt_dos_textos, edicao_video.prompt_das_versoes):
        texto = pedir("Fone")
        assert edicao_video._O_QUE_FOI_FILMADO_NAO_CONTA in texto
        assert "uma revista ou a tela de um celular" in texto and "nunca contam" in texto
        assert "as coisas filmadas também não" in texto and "nome do perfil nem as coisas filmadas" in texto
        assert "onde e quando aparecem, em qualquer parte da tela" in texto
        assert '"textos_do_video": []' in texto and '"texto_no_video"' not in texto


def test_o_registro_diz_por_que_a_miniatura_ficou_menor_ou_de_fora(monkeypatch, tmp_path):
    # O registro dizia só "sem a nossa miniatura": separa o canto ocupado sem dizer onde (P81)
    # da coisa do criador no alto que passa por ela (P97), e o texto próprio diz a parte do tempo.
    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    destino = str(tmp_path / "rascunho.mp4")
    base = {"nome": "Fone", "vantagem": "Encaixe firme", "chamada": "Toque aqui embaixo", "lugar": "alto"}
    _textos_da_tela(monkeypatch, dict(base, canto_ocupado=True))
    assert edicao_video.SEM_A_MINIATURA in edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Fone")[1]
    # O porquê de ela não ir ao outro canto de cima também (P213 1).
    _textos_da_tela(monkeypatch, dict(base, canto_ocupado=True, outro_canto_ocupado=True,
                                      por_cima=[(55.0, 95.0, 25.0, 30.0)]))
    assert edicao_video.COM_A_MINIATURA_MENOR in edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Fone")[1]
    # Com o canto livre, a miniatura vai inteira, e nada é anotado.
    _textos_da_tela(monkeypatch, dict(base, canto_ocupado=False))
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Fone")
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_CANTO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        ("de fora", f"{edicao_video.CANTO_SEM_DIZER_ONDE}; {edicao_video.OUTRO_CANTO_SEM_RESPOSTA}"),
        ("menor", f"a coisa do criador no alto começa a 25% da altura; {edicao_video.OUTRO_CANTO_OCUPADO}")]
    # O texto próprio na maior parte do tempo diz quanto, no detalhe do registro da edição.
    _textos_da_tela(monkeypatch, dict(base, texto_no_video=True, parte_com_texto=0.76))
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Fone") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.TEXTO_JA_NO_VIDEO + " (76% do tempo)")


# --- As legendas da fala (escolha do Rafael, 01/11, P118) ---

def _medidas(imagem):
    """(largura, altura) do PNG de um letreiro, nas medidas da tela de 720x1280."""
    return edicao_video._medidas_do_png(imagem)


def test_a_seta_tem_o_tamanho_que_a_legenda_usa():
    from PIL import Image
    with Image.open(edicao_video.SETA) as seta:
        assert seta.size == tuple(videos.px(lado) for lado in edicao_video.TAMANHO_DA_SETA)


def test_legenda_da_fala_fica_logo_acima_do_cartao_a_direita_da_mao():
    # O pé da legenda logo acima do cartão do produto, também com a mãozinha encostando no cartão (P239 1: a
    # legenda fica onde está), à direita da mão, sem cobri-la, e dentro do que o app mostra.
    letreiros = edicao_video.letreiros_da_fala([(1.0, 3.0, "Olha que lindo esse vestido")], 10.0)
    assert len(letreiros) == 1
    imagem, inicio, fim, x, y = letreiros[0]
    largura, altura = _medidas(imagem)
    # O pé e o lado da seta sem a margem transparente do arquivo (onde ficam o contorno e a sombra).
    margem = edicao_video.MARGEM_DA_SETA
    direita_da_seta = edicao_video.CENTRO_DA_SETA[0] + edicao_video.TAMANHO_DA_SETA[0] // 2 - margem
    assert (inicio, fim) == (1.0, 3.0) and y + altura == edicao_video.PE_DA_LEGENDA == 866
    assert edicao_video.PE_DA_LEGENDA <= edicao_video.COMECO_DO_CARTAO_DO_PRODUTO
    assert x > direita_da_seta and x + largura <= edicao_video.VISIVEL_NO_APP[1]
    # Pedido do Rafael (02/11): a legenda para antes da coluna dos ícones do app à direita (o perfil,
    # o coração e os comentários), que começa em x 586 no celular dele.
    assert edicao_video.COLUNA_DOS_ICONES == 586
    assert x + largura <= edicao_video.DIREITA_DA_LEGENDA < edicao_video.COLUNA_DOS_ICONES
    longas = edicao_video.letreiros_da_fala(
        [(1.0, 6.0, "Fechamento prático, zíper frontal e punhos com zíper, variedade de tamanhos disponível")], 10.0)
    assert longas
    for imagem, _inicio, _fim, x, _y in longas:
        assert x + _medidas(imagem)[0] <= edicao_video.DIREITA_DA_LEGENDA
    # Até 2 linhas (LINHAS_DA_LEGENDA): a frase curta vai numa linha só.
    assert altura < edicao_video.LETRA_DOS_TEXTOS[0] * 2 * edicao_video.LINHAS_DA_LEGENDA
    curta = edicao_video.letreiros_da_fala([(1.0, 3.0, "Olha que lindo")], 10.0)[0][0]
    assert _medidas(curta)[1] < edicao_video.LETRA_DOS_TEXTOS[0] * 2


def test_trecho_que_nao_cabe_em_duas_linhas_e_dividido_com_o_tempo_repartido():
    texto = ("Esse aqui é o melhor organizador que eu já comprei na Shopee, cabe tudo dentro e ainda "
             "fica bonito na bancada da cozinha")
    letreiros = edicao_video.letreiros_da_fala([(2.0, 8.0, texto)], 20.0)
    assert len(letreiros) >= 2
    assert letreiros[0][1] == 2.0 and letreiros[-1][2] == 8.0
    for (_, _, fim, _, _), (_, inicio, _, _, _) in zip(letreiros, letreiros[1:]):
        assert fim == inicio
    for imagem, _, _, x, y in letreiros:
        largura, altura = _medidas(imagem)
        assert y + altura == edicao_video.PE_DA_LEGENDA and x + largura <= edicao_video.DIREITA_DA_LEGENDA


def test_fala_longa_vira_varias_legendas_sem_perder_nenhuma_palavra():
    # Pedido do Rafael (02/11, vídeo das 12:28): a legenda da fala é exatamente o que foi dito. Na
    # jaqueta, com o limite de 50 letras por trecho no pedido, a IA encurtou "Couro ecológico premium,
    # fabricada em couro de alta qualidade" e pulou a frase do revestimento. A frase longa vem inteira
    # e é dividida aqui, em legendas de até 2 linhas, com o tempo repartido e todas as palavras.
    texto = ("Couro ecológico premium, fabricada em couro de alta qualidade, resistente e sustentável. "
             "Revestimento interno em poliéster ou veludo para melhor aquecimento.")
    pedacos = edicao_video.pedacos_da_legenda(30.0, 38.0, texto)
    assert len(pedacos) >= 3 and " ".join(p[2] for p in pedacos) == texto
    assert pedacos[0][0] == 30.0 and pedacos[-1][1] == 38.0
    for (_, fim, _, _), (inicio, _, _, _) in zip(pedacos, pedacos[1:]):
        assert fim == inicio
    for inicio, fim, parte, imagem in pedacos:
        assert imagem and fim > inicio
    # O corte fica perto do meio, de preferência depois de uma vírgula ou de um ponto.
    assert edicao_video._ponto_de_corte("Couro ecológico premium, fabricada em couro".split()) == 3
    assert edicao_video._ponto_de_corte("um dois três quatro".split()) == 2


def test_legenda_quebra_nas_pausas_sem_separar_o_nome_do_produto():
    # Vídeo do Rafael das 14:47 de 10/11: a fala comprida foi dividida em "com esse kit de / banho de" e
    # "verniz para seus cabelos. / Clica no link e compre já!", com o nome do produto cortado entre duas
    # legendas. Escolha dele (P199 1): a troca de legenda não separa "banho de verniz", e nem ela nem a
    # troca de linha deixam "de", "e", "com", "para"... no fim; o ponto e a vírgula seguem preferidos.
    texto = ("Tratamento potente e duradouro com esse kit de banho de verniz para seus cabelos. "
             "Clica no link e compre já!")
    pedacos = edicao_video.pedacos_da_legenda(0.0, 8.0, texto)
    assert [parte for _i, _f, parte, _imagem in pedacos] == [
        "Tratamento potente e duradouro", "com esse kit de banho de verniz", "para seus cabelos.",
        "Clica no link e compre já!"]

    def linhas(parte):
        return edicao_video.letra_e_linhas_da_legenda(parte)[1]
    assert [linhas(parte) for _i, _f, parte, _imagem in pedacos] == [
        ["TRATAMENTO POTENTE", "E DURADOURO"], ["COM ESSE KIT", "DE BANHO DE VERNIZ"], ["PARA SEUS", "CABELOS."],
        ["CLICA NO LINK", "E COMPRE JÁ!"]]
    # Na letra maior, "com esse kit de / banho de verniz" era a única quebra que cabia: a letra um pouco
    # menor, que quebra sem a ligação no fim da 1ª linha, ganha dela (com a letra de 34 a 28 px, P214 1).
    assert edicao_video.letra_e_linhas_da_legenda("com esse kit de banho de verniz")[0] < \
        edicao_video.LETRA_DA_LEGENDA[0]
    assert edicao_video.letra_e_linhas_da_legenda("Resultado visível desde a primeira") == (
        edicao_video.LETRA_DA_LEGENDA[0] - 2, ["RESULTADO VISÍVEL", "DESDE A PRIMEIRA"])
    # Sem ligação nem pontuação no caminho, a 1ª linha fica a mais comprida que cabe, como antes.
    assert linhas("Deixa o cabelo brilhante hoje") == ["DEIXA O CABELO", "BRILHANTE HOJE"]
    assert linhas("Leve") == ["LEVE"] and edicao_video._linhas_da_legenda("", lambda linha: True) == ([], True)


def test_o_pedido_da_ia_quer_a_fala_inteira_palavra_por_palavra():
    pedido = edicao_video.prompt_dos_textos("Jaqueta")
    for exigido in ("palavra por palavra", "sem resumir", "sem pular nenhuma frase", "Siga o áudio, não a imagem"):
        assert exigido in pedido
    # Sem limite de tamanho por trecho: com ele, a IA encurtava a fala.
    assert "trechos curtos" not in pedido and "caracteres, como [" not in pedido


def test_legendas_que_se_encostam_cortam_e_a_curta_demais_sai():
    letreiros = edicao_video.letreiros_da_fala(
        [(0.0, 3.0, "Primeira fala"), (2.5, 2.7, "rápida"), (2.7, 6.0, "Segunda fala"), (9.5, 14.0, "Fim")], 11.0)
    # A primeira acaba quando a seguinte começa; a de 0,2 s sai; a última fica dentro do vídeo.
    assert [(inicio, fim) for _, inicio, fim, _, _ in letreiros] == [(0.0, 2.5), (2.7, 6.0), (9.5, 11.0)]


def test_a_legenda_vai_embaixo_em_caixa_alta_na_letra_grossa_estreitada_com_a_sombra():
    # Escolha do Rafael (12/11, P214 1): a legenda da fala embaixo, ao lado das setinhas, com a letra da que
    # ficou em teste no meio da tela: em CAIXA ALTA, grossa e estreitada, branca com o contorno preto e a
    # sombra ("mais pra frente"), de 34 a 28 px, em até 2 linhas, sempre na mesma altura.
    import numpy
    assert edicao_video.LETRA_DA_LEGENDA == (34, 28) and edicao_video.LINHAS_DA_LEGENDA == 2
    # Em CAIXA ALTA: a fala como foi dita dá a mesma legenda que ela em maiúsculas.
    imagem = edicao_video.legenda_da_fala("Olha que lindo")
    assert imagem == edicao_video.legenda_da_fala("OLHA QUE LINDO")
    # Na maior letra que cabe, estreitada: 85% da largura da letra normal.
    assert edicao_video.letra_e_linhas_da_legenda("Olha que lindo") == (34, ["OLHA QUE LINDO"])
    normal = edicao_video._medida_da_linha("OLHA QUE LINDO", edicao_video._fonte_da_legenda(34))[1]
    assert _medidas(imagem)[0] == round(normal * edicao_video.ESTREITA_DA_LEGENDA) < normal
    # Branca com o contorno preto e a sombra (preto semitransparente à direita e embaixo das letras).
    pixels = numpy.asarray(na_tela_menor(imagem).convert("RGBA")).reshape(-1, 4).astype(int)
    cor, alfa = pixels[:, :3], pixels[:, 3]
    brancos = int(((alfa > 240) & (cor.min(axis=1) > 230)).sum())
    pretos = int(((alfa > 240) & (cor.max(axis=1) < 30)).sum())
    sombra = int(((alfa >= 190) & (alfa <= 210) & (cor.max(axis=1) < 30)).sum())
    assert brancos > 300 and pretos > 300 and sombra > 50
    # Sempre na mesma altura, com o pé no das setinhas, entre elas e os ícones do app.
    letreiros = edicao_video.letreiros_da_fala(
        [(0.0, 2.0, "Olha que lindo"), (2.0, 4.0, "esse vestido de festa é perfeito para o verão")], 5.0)
    assert len(letreiros) >= 2
    for png, _inicio, _fim, x, y in letreiros:
        largura, altura = _medidas(png)
        assert y + altura == edicao_video.PE_DA_LEGENDA
        assert edicao_video.ESQUERDA_DA_LEGENDA <= x and x + largura <= edicao_video.DIREITA_DA_LEGENDA
    # A palavra sozinha que não cabe nem na menor letra vai encolhida até caber: nenhuma palavra sai.
    longa = edicao_video.pedacos_da_legenda(0.0, 2.0, "Inconstitucionalissimamente")
    assert [parte for _i, _f, parte, _imagem in longa] == ["Inconstitucionalissimamente"]
    assert _medidas(longa[0][3])[0] <= edicao_video.DIREITA_DA_LEGENDA - edicao_video.ESQUERDA_DA_LEGENDA
    # O pedido à IA não quer mais onde fica o produto em cada trecho da fala (era só da legenda do meio).
    assert '"produto": [' not in edicao_video.prompt_dos_textos("Vestido")


# As palavras de um vídeo no áudio (o reconhecimento de voz, em segundos) e as legendas da IA com o tempo
# dela adiantado, como no vídeo do Rafael das 19:29 de 02/11 (até 2 s antes da fala).
AUDIO_DO_VESTIDO = [(1.0, 1.3, "Olha"), (1.3, 1.5, "só"), (1.5, 1.8, "esse"), (1.8, 2.4, "vestido,"),
                    (4.0, 4.2, "não"), (4.2, 4.8, "amassa"), (4.8, 5.0, "e"), (5.0, 5.6, "seca"), (5.6, 5.9, "rápido.")]
FALA_DO_VESTIDO = [(0.5, 2.0, "Olha só esse vestido,"), (2.0, 4.0, "não amassa e seca rapidinho.")]


def test_as_legendas_da_fala_seguem_o_tempo_do_audio():
    no_tempo, achadas, total = edicao_video.legendas_no_tempo_da_fala(FALA_DO_VESTIDO, AUDIO_DO_VESTIDO)
    # A palavra que o áudio não reconheceu ("rapidinho") fica depois da última achada.
    assert (achadas, total) == (8, 9)
    assert [(inicio, fim, texto) for inicio, fim, texto, _tempos in no_tempo] == [
        (1.0, 2.7, "Olha só esse vestido,"), (4.0, 6.2, "não amassa e seca rapidinho.")]
    assert no_tempo[1][3] == [(4.0, 4.2), (4.2, 4.8), (4.8, 5.0), (5.0, 5.6), (5.6, 5.9)]
    # Na tela: cada uma na hora da fala dela, a 1ª até um pouco depois da última palavra.
    letreiros = edicao_video.letreiros_da_fala(no_tempo, 10.0)
    assert [(inicio, fim) for _, inicio, fim, _, _ in letreiros] == [(1.0, 2.7), (4.0, 6.2)]
    # Com menos da metade das palavras da IA no áudio, o tempo fica o da IA.
    assert edicao_video.legendas_no_tempo_da_fala(FALA_DO_VESTIDO, [(0.0, 0.5, "outra"), (0.5, 1.0, "coisa")])[0] is None
    assert edicao_video.legendas_no_tempo_da_fala(FALA_DO_VESTIDO, [])[0] is None


def test_palavra_com_hifen_e_sem_acento_acha_a_do_audio():
    no_tempo, achadas, total = edicao_video.legendas_no_tempo_da_fala(
        [(0.0, 1.0, "Kit mesa posta de café")], [(2.0, 2.3, "kit"), (2.3, 2.6, "mesa"), (2.6, 3.0, "-posta"),
                                                 (3.0, 3.1, "de"), (3.1, 3.6, "cafe")])
    assert (achadas, total) == (5, 5) and no_tempo[0][:2] == (2.0, 3.9)


def test_palavras_que_faltam_ficam_entre_as_vizinhas():
    tempos = [None, (1.0, 1.5), None, None, (3.0, 3.5), None]
    edicao_video._preencher_os_tempos(tempos)
    assert tempos == [(0.7, 1.0), (1.0, 1.5), (1.5, 2.25), (2.25, 3.0), (3.0, 3.5), (3.5, 3.8)]


def test_a_palavra_que_o_som_nao_confirma_fica_junto_da_legenda_dela():
    # Na amostra narrada de 24/12/2026, o som não confirmou o "Toque" da chamada, e ele apareceu sozinho 8 s antes, colado no
    # fim da frase anterior, do outro lado do silêncio.
    legendas = [(0.0, 2.0, "O calor aperta de vez."), (9.0, 10.5, "Toque no produto.")]
    ouvidas = [(0.0, 0.2, "o"), (0.2, 0.6, "calor"), (0.6, 1.0, "aperta"), (1.0, 1.2, "de"), (9.3, 9.5, "no"), (9.5, 10.0, "produto")]
    no_tempo, achadas, total = edicao_video.legendas_no_tempo_da_fala(legendas, ouvidas)
    assert (achadas, total) == (6, 8)
    # O "vez" fica logo depois do "de", e o "Toque", logo antes do "no".
    assert no_tempo[0][:2] == (0.0, 1.8) and no_tempo[0][3][-1] == (1.2, 1.5)
    assert no_tempo[1][0] == 9.0 and no_tempo[1][3][0] == (9.0, 9.3)
    # Sem um silêncio no meio, como antes: repartido igual entre as vizinhas.
    tempos = [(0.0, 0.5), None, (0.9, 1.2)]
    edicao_video._preencher_os_tempos(tempos, [0, 1, 1])
    assert tempos == [(0.0, 0.5), (0.5, 0.9), (0.9, 1.2)]


def test_a_legenda_longa_divide_quando_a_palavra_e_dita():
    palavras = [f"palavra{n}" for n in range(24)]
    tempos = [(1.0 + n * 0.5, 1.4 + n * 0.5) for n in range(24)]
    pedacos = edicao_video.pedacos_da_legenda(1.0, 13.4, " ".join(palavras), tempos)
    assert len(pedacos) > 1 and " ".join(texto for _i, _f, texto, _im in pedacos) == " ".join(palavras)
    for inicio, _fim, texto, _imagem in pedacos[1:]:
        assert inicio == tempos[palavras.index(texto.split()[0])][0]


def test_sem_o_reconhecimento_de_voz_as_legendas_ficam_com_o_tempo_da_ia(monkeypatch, tmp_path):
    video = str(tmp_path / "v.mp4")
    open(video, "wb").write(b"video")
    # O reconhecimento de mentira do conftest não abre (os testes não baixam o modelo).
    assert edicao_video.legendas_no_tempo(video, FALA_DO_VESTIDO) == (
        FALA_DO_VESTIDO, edicao_video.PELO_TEMPO_DA_IA, edicao_video.SEM_O_RECONHECIMENTO)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda caminho: AUDIO_DO_VESTIDO)
    legendas, resultado, detalhe = edicao_video.legendas_no_tempo(video, FALA_DO_VESTIDO)
    assert (resultado, detalhe) == (edicao_video.PELO_AUDIO, "8 de 9 palavras no áudio")
    assert legendas[0][:2] == (1.0, 2.7)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda caminho: [(0.0, 0.5, "outra")])
    assert edicao_video.legendas_no_tempo(video, FALA_DO_VESTIDO) == (
        FALA_DO_VESTIDO, edicao_video.PELO_TEMPO_DA_IA, f"{edicao_video.FALA_NAO_BATEU} (0 de 9 palavras no áudio)")
    assert edicao_video.legendas_no_tempo(video, []) == ([], "", "")


def test_a_resposta_da_ia_vira_as_legendas_so_com_os_trechos_certos():
    textos = edicao_video._nome_lugar_e_falas({
        "legendas": [{"inicio": 3, "fim": 4.5, "texto": "e não amassa"},
                     {"inicio": 0.5, "fim": 2, "texto": "Olha só esse vestido 😍"},
                     {"inicio": 5, "fim": 4, "texto": "ao contrário"},
                     {"inicio": "x", "fim": 6, "texto": "sem número"},
                     {"inicio": 6, "fim": 7, "texto": "Straße"}, "quebrado"],
        "legenda_no_video": False})
    assert textos["legendas"] == [(0.5, 2.0, "Olha só esse vestido"), (3.0, 4.5, "e não amassa")]
    assert textos["legenda_no_video"] is False
    assert "legendas" not in edicao_video._nome_lugar_e_falas({"legendas": "nenhuma"})


def test_sem_fala_ou_com_a_fala_ja_escrita_o_video_vai_sem_as_legendas():
    fala = [(0.5, 2.0, "Olha só esse vestido")]
    assert edicao_video.legendas_da_fala({"legendas": fala}) == (fala, "")
    assert edicao_video.legendas_da_fala({"legendas": []}) == ([], edicao_video.SEM_FALA)
    assert edicao_video.legendas_da_fala({"legendas": fala, "legenda_no_video": True}) == (
        [], edicao_video.LEGENDA_JA_NO_VIDEO)
    assert edicao_video.legendas_da_fala({}) == ([], edicao_video.SEM_AS_LEGENDAS_DA_IA)


def test_os_dois_pedidos_a_ia_trazem_as_legendas_da_fala(monkeypatch):
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"nome": "Vestido", "vantagem": "Tecido leve", "lugar": "alto", "legenda_no_video": false, '
                '"legendas": [{"inicio": 0.5, "fim": 2.0, "texto": "Olha só esse vestido"}]}')

    async def sem_revisao(prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", sem_revisao)
    textos = edicao_video.textos_da_tela("v.mp4", "Vestido Marca X")
    assert textos["legendas"] == [(0.5, 2.0, "Olha só esse vestido")] and textos["legenda_no_video"] is False
    assert edicao_video.textos_das_versoes("v.mp4", "Vestido Marca X")["legendas"] == textos["legendas"]
    # Só a voz de gente falando em português: sem fala, música, canto ou outra língua, nenhuma. A narração de quem
    # não aparece também é fala (vídeo da sapateira, 29/11: o locutor narrava, e a IA disse que ninguém falava).
    # Depois de cada um, a pergunta só sobre a letra cantada (vídeo dos bodies, 20/12).
    principais = [pedido for pedido in pedidos if pedido != edicao_video.PROMPT_DA_LETRA_CANTADA]
    assert len(principais) == 2 and pedidos.count(edicao_video.PROMPT_DA_LETRA_CANTADA) == 2
    for pedido in principais:
        assert '"legendas"' in pedido and '"legenda_no_video"' in pedido and "não música nem canto" in pedido
        assert "também a de quem narra sem aparecer" in pedido and "locutor" in pedido


def _ia_da_fala(monkeypatch, conferencia, palavras):
    """
    A IA de mentira do vídeo narrado: a 1ª resposta diz que ninguém fala, e a da conferência da fala é a dada
    (conferencia, um JSON); palavras é o que o reconhecimento de voz ouve. Devolve os pedidos feitos à IA.
    """
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        if "O reconhecimento de voz ouviu" in prompt:
            return conferencia
        if prompt == edicao_video.PROMPT_DA_LETRA_CANTADA:
            return '{"canto": false, "fala": true, "legendas": []}'
        return ('{"nome": "Sapateira", "vantagem": "Cinco andares", "lugar": "alto", "legenda_no_video": false, '
                '"legendas": []}')

    async def sem_revisao(prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", sem_revisao)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: palavras)
    return pedidos


def test_a_narracao_que_a_ia_nao_ouviu_e_conferida_pelo_reconhecimento_de_voz(monkeypatch):
    import registro_processos as rp
    # Vídeo da sapateira (29/11): o locutor narrava do começo ao fim, sem aparecer, e a 1ª resposta da IA disse que
    # ninguém falava. O reconhecimento de voz ouviu a fala, e a IA, ouvindo de novo, deu as legendas.
    ouvidas = [(1.1 + i * 0.4, 1.4 + i * 0.4, palavra) for i, palavra in enumerate(
        "Uma solução simples para acabar com a bagunça".split())]
    pedidos = _ia_da_fala(monkeypatch, '{"fala": true, "legendas": [{"inicio": 1.1, "fim": 4.4, "texto": '
                                       '"Uma solução simples para acabar com a bagunça dos sapatos."}]}', ouvidas)
    textos = edicao_video.textos_da_tela("v.mp4", "Sapateira")
    assert textos["legendas"] == [(1.1, 4.4, "Uma solução simples para acabar com a bagunça dos sapatos.")]
    assert edicao_video.legendas_da_fala(textos) == (textos["legendas"], "")
    # A 2ª pergunta leva o que o reconhecimento ouviu; o registro diz o que ela achou, só com números. Depois dela,
    # a pergunta do canto (sem canto: as legendas ficam).
    assert "Uma solução simples para acabar com a bagunça" in pedidos[1]
    assert pedidos[2] == edicao_video.PROMPT_DA_LETRA_CANTADA and len(pedidos) == 3
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_FALA_CONFERIDA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.FALA_ACHADA, "1 trecho(s); 8 palavra(s) no reconhecimento de voz")]
    # O exemplo do painel confere do mesmo jeito.
    assert edicao_video.textos_das_versoes("v.mp4", "Sapateira")["legendas"] == textos["legendas"]


def test_a_conferencia_da_fala_nao_poe_legenda_na_musica_nem_pergunta_sem_fala_ouvida(monkeypatch):
    import registro_processos as rp
    cantadas = [(i * 0.5, i * 0.5 + 0.4, "lá") for i in range(6)]
    # A música cantada: o reconhecimento ouve palavras, a IA diz que é canto, e o vídeo segue sem legendas.
    pedidos = _ia_da_fala(monkeypatch, '{"fala": false, "legendas": []}', cantadas)
    textos = edicao_video.textos_da_tela("v.mp4", "Sapateira")
    assert textos["legendas"] == [] and len(pedidos) == 2
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_FALA_CONFERIDA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.FALA_NAO_ACHADA, "música, canto ou outra língua; 6 palavra(s) no reconhecimento de voz")]
    # Com menos de PALAVRAS_PARA_CONFERIR palavras ouvidas, ou sem o reconhecimento de voz, nenhuma 2ª pergunta.
    for ouvidas in (cantadas[:edicao_video.PALAVRAS_PARA_CONFERIR - 1], None):
        pedidos = _ia_da_fala(monkeypatch, '{"fala": true, "legendas": []}', ouvidas)
        assert edicao_video.textos_da_tela("v.mp4", "Sapateira")["legendas"] == [] and len(pedidos) == 1
    # A fala já escrita na tela vai sem as nossas legendas (P118): nada a conferir.
    textos = {"legendas": [], "legenda_no_video": True}
    pedidos = _ia_da_fala(monkeypatch, '{"fala": true, "legendas": []}', cantadas)
    assert edicao_video._conferir_a_fala("v.mp4", textos) == textos and pedidos == []


def _ia_da_letra_cantada(monkeypatch, legendas, canto):
    """
    A IA de mentira do vídeo com música: a 1ª resposta dá as legendas dadas (o que ela ouviu, também a letra cantada),
    e a pergunta do canto responde canto (um JSON, ou "" sem resposta). Devolve os pedidos feitos à IA.
    """
    import json

    import api_gemini
    pedidos = []
    primeira = json.dumps({"nome": "Body infantil", "vantagem": "Tecido macio", "lugar": "alto",
                           "legenda_no_video": False, "legendas": legendas})

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return canto if prompt == edicao_video.PROMPT_DA_LETRA_CANTADA else primeira

    async def sem_revisao(prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", sem_revisao)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: None)
    return pedidos


def test_a_letra_cantada_nao_ganha_legenda(monkeypatch):
    import registro_processos as rp
    # Vídeo dos bodies infantis (20/12): uma música cantada do começo ao fim, ninguém falando, e a 1ª resposta da IA
    # deu a letra como legenda. A pergunta do canto tira as legendas, e o porquê fica o do canto.
    letra = [{"inicio": 1.6, "fim": 3.4, "texto": "Chegou a festa"}, {"inicio": 13.8, "fim": 15.2, "texto": "Lá lá lá"}]
    pedidos = _ia_da_letra_cantada(monkeypatch, letra, '{"canto": true, "fala": false, "legendas": []}')
    textos = edicao_video.textos_da_tela("v.mp4", "Body infantil")
    assert textos["legendas"] == [] and pedidos[-1] == edicao_video.PROMPT_DA_LETRA_CANTADA
    assert edicao_video.legendas_da_fala(textos) == ([], edicao_video.SO_CANTO)
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_LETRA_CANTADA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [(edicao_video.SO_A_LETRA, "2 trecho(s) de legenda; 0 só da fala")]
    # O exemplo do painel confere do mesmo jeito.
    assert edicao_video.textos_das_versoes("v.mp4", "Body infantil")["legendas"] == []


def test_com_fala_e_canto_juntos_so_a_fala_ganha_legenda(monkeypatch):
    import registro_processos as rp
    # Alguém fala por cima de uma música cantada: ficam só as legendas da fala que a pergunta do canto escreve.
    misturadas = [{"inicio": 0.5, "fim": 2.0, "texto": "Olha esse body"}, {"inicio": 2.0, "fim": 3.5, "texto": "Lá lá lá"}]
    so_da_fala = '{"canto": true, "fala": true, "legendas": [{"inicio": 0.5, "fim": 2.0, "texto": "Olha esse body"}]}'
    _ia_da_letra_cantada(monkeypatch, misturadas, so_da_fala)
    textos = edicao_video.textos_da_tela("v.mp4", "Body infantil")
    assert textos["legendas"] == [(0.5, 2.0, "Olha esse body")]
    assert edicao_video.legendas_da_fala(textos) == ([(0.5, 2.0, "Olha esse body")], "")
    # Sem as legendas só da fala nessa resposta, nenhuma: na dúvida, a letra não entra.
    _ia_da_letra_cantada(monkeypatch, misturadas, '{"canto": true, "fala": true, "legendas": []}')
    assert edicao_video.legendas_da_fala(edicao_video.textos_da_tela("v.mp4", "Body infantil")) == (
        [], edicao_video.SO_CANTO)
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_LETRA_CANTADA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.LETRA_E_FALA, "2 trecho(s) de legenda; 1 só da fala, 3 de 6 palavra(s) iguais nas duas escutas"),
        (edicao_video.LETRA_E_FALA, "2 trecho(s) de legenda; 0 só da fala, 0 de 6 palavra(s) iguais nas duas escutas")]


def test_a_fala_com_canto_chega_com_o_nome_que_a_ia_da_ao_campo_e_so_quando_as_duas_escutas_batem(monkeypatch):
    # 01/01/2027: a IA chamou o começo de cada trecho de "comeco", às vezes com o tempo em minutos e segundos, e todo vídeo de
    # fala por cima de uma música cantada ficava sem legenda.
    fala = [{"inicio": 0.0, "fim": 2.0, "texto": "Olha esse gabinete"}, {"inicio": 2.0, "fim": 4.0, "texto": "Ele tem rodinhas"}]
    _ia_da_letra_cantada(monkeypatch, fala, '{"canto": true, "fala": true, "legendas": [{"comeco": 0, "fim": "00:02", '
                                            '"texto": "Olha esse gabinete"}, {"comeco": "00:02", "fim": 4, "texto": "Ele tem rodinhas"}]}')
    assert edicao_video.textos_da_tela("v.mp4", "Gabinete")["legendas"] == [
        (0.0, 2.0, "Olha esse gabinete"), (2.0, 4.0, "Ele tem rodinhas")]
    # O pedido diz os nomes dos campos.
    assert '"inicio" e "fim"' in edicao_video.PROMPT_DA_LETRA_CANTADA and '"texto"' in edicao_video.PROMPT_DA_LETRA_CANTADA
    # A voz enrolada do vídeo do gabinete: a 1ª escuta deu três frases, e a do canto, um pedaço de uma. Sem legenda.
    enrolada = [{"inicio": 0.0, "fim": 2.0, "texto": "Olhada nesse gabinete."},
                {"inicio": 2.0, "fim": 6.0, "texto": "Ele é super caro, bem mais fácil de ver."},
                {"inicio": 6.0, "fim": 8.0, "texto": "E tem umas rodinhas que você vai amar."}]
    _ia_da_letra_cantada(monkeypatch, enrolada, '{"canto": true, "fala": true, "legendas": [{"comeco": 5, "fim": 6, '
                                                '"texto": "Ele tem rodinhas"}, {"comeco": 7, "fim": 7, "texto": "você vai amar."}]}')
    textos = edicao_video.textos_da_tela("v.mp4", "Gabinete")
    assert edicao_video.legendas_da_fala(textos) == ([], edicao_video.SO_CANTO)


def test_sem_canto_ou_sem_resposta_as_legendas_ficam_e_sem_legenda_nao_pergunta(monkeypatch):
    import registro_processos as rp
    fala = [{"inicio": 0.5, "fim": 2.0, "texto": "Olha esse body"}]
    for resposta, resultado in (('{"canto": false, "fala": true, "legendas": []}', edicao_video.SEM_LETRA),
                                ("", edicao_video.LETRA_SEM_RESPOSTA)):
        _ia_da_letra_cantada(monkeypatch, fala, resposta)
        assert edicao_video.textos_da_tela("v.mp4", "Body infantil")["legendas"] == [(0.5, 2.0, "Olha esse body")]
        assert rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_LETRA_CANTADA,
                            "2000-01-01 00:00:00")[-1][2] == resultado
    # Sem legendas (ninguém fala) ou com a fala já escrita na tela: nenhuma pergunta do canto.
    pedidos = _ia_da_letra_cantada(monkeypatch, [], '{"canto": true, "fala": false, "legendas": []}')
    assert edicao_video.textos_da_tela("v.mp4", "Body infantil")["legendas"] == []
    assert edicao_video.PROMPT_DA_LETRA_CANTADA not in pedidos
    textos = {"legendas": [(0.5, 2.0, "Olha esse body")], "legenda_no_video": True}
    assert edicao_video._sem_a_letra_cantada("v.mp4", textos) == textos


# --- A legenda que não bate com a voz (amostras de 22/12) ---

FLORES_NA_VOZ = "Olha que flores lindas, parece até buquê de verdade"
FLORES_TROCADAS = "Olha só que lavandas lindas, parece até buquê de verdade"
APARADOR_NA_VOZ = "Gente, olha que lindo esse aparador. A combinação do branco com madeira deixa a sala elegante"
APARADOR_PELA_METADE = "Essa combinação do branco com madeira deixa a sala elegante"


def _ouvido(texto):
    """As palavras que o reconhecimento de voz de mentira ouviu, uma a cada 0,4 s."""
    return [(round(i * 0.4, 2), round(i * 0.4 + 0.3, 2), palavra) for i, palavra in enumerate(texto.split())]


def _fora(legenda, ouvido):
    return [(escrito, ouviu, quantas) for escrito, ouviu, quantas
            in edicao_video.o_que_nao_bate([(0.0, 5.0, legenda)], _ouvido(ouvido))]


def test_a_palavra_trocada_e_a_frase_pulada_na_legenda_sao_achadas():
    # "Flores lindas" saiu "lavandas lindas": a IA escreveu o que viu na imagem.
    assert _fora(FLORES_TROCADAS, FLORES_NA_VOZ) == [("lavandas", "flores", 1)]
    # A 1ª frase inteira ficou de fora.
    assert _fora(APARADOR_PELA_METADE, APARADOR_NA_VOZ) == [
        ("Essa", "Gente, olha que lindo esse aparador. A", 4)]


def test_o_que_so_soa_diferente_nao_e_erro_da_legenda():
    assert _fora("Já adquire o seu!", "Já adquiro seu!") == []
    assert _fora("Quer mais conforto pro pequeno?", "Comforto para o pequeno?") == []
    assert _fora("Olha pra esse aparador", "Olha para esse a parador") == []
    # O número escrito de outro jeito e a palavra que só a legenda tem (o reconhecimento perde palavras).
    assert _fora("Tem forro cem por cento algodão", "Tem forro 100% algodão") == []
    assert _fora("Olha só que lindo esse vestido", "que lindo esse vestido") == []
    assert _fora(FLORES_NA_VOZ, FLORES_NA_VOZ) == []


def _ia_da_legenda(monkeypatch, legenda, ouvido, conferencia, canto='{"canto": false, "fala": true, "legendas": []}'):
    """
    A IA de mentira do vídeo com fala: a 1ª resposta dá a legenda dada, a pergunta do canto responde canto, e a da
    conferência com o som, conferencia (o texto da legenda nova, ou "" sem resposta). Devolve os pedidos.
    """
    import json

    import api_gemini
    pedidos = []

    def trechos(texto):
        return [{"inicio": 0.0, "fim": 5.0, "texto": texto}]

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        if prompt == edicao_video.PROMPT_DA_LETRA_CANTADA:
            return canto
        if "não batem nestes pontos" in prompt:
            return json.dumps({"legendas": trechos(conferencia)}) if conferencia else ""
        return json.dumps({"nome": "Vaso de flores", "vantagem": "Parece de verdade", "lugar": "alto",
                           "legenda_no_video": False, "legendas": trechos(legenda)})

    async def sem_revisao(prompt, imagens=None):
        return None

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", sem_revisao)
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: _ouvido(ouvido) if ouvido else None)
    return pedidos


def _legenda_conferida():
    import registro_processos as rp
    return [(r[2], r[3]) for r in rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_LEGENDA_CONFERIDA,
                                               "2000-01-01 00:00:00")]


def test_a_legenda_que_nao_bate_com_a_voz_e_ouvida_de_novo_e_corrigida(monkeypatch):
    pedidos = _ia_da_legenda(monkeypatch, FLORES_TROCADAS, FLORES_NA_VOZ, FLORES_NA_VOZ)
    textos = edicao_video.textos_da_tela("v.mp4", "Vaso de flores")
    assert textos["legendas"] == [(0.0, 5.0, FLORES_NA_VOZ)]
    # A pergunta diz o ponto que não bate, com os dois lados, e a legenda inteira volta por ela.
    assert "a legenda diz 'lavandas', e o servidor ouviu 'flores'" in pedidos[-1] and len(pedidos) == 3
    assert _legenda_conferida() == [(edicao_video.LEGENDA_CORRIGIDA, "1 ponto(s), 1 palavra(s) fora da legenda, 0 depois")]
    # O exemplo do painel confere do mesmo jeito.
    assert edicao_video.textos_das_versoes("v.mp4", "Vaso de flores")["legendas"] == textos["legendas"]


CARREGADOR_NA_VOZ = ("Olha que praticidade para o seu carro! Carregador com cabos retráteis e conexão para diferentes aparelhos. "
                     "Aproveita e clica na sacolinha.")
CARREGADOR_NO_SERVIDOR = ("Olha aqui para a cidade para o seu carro. Carregador com cabos retrátas e conexão para diferentes "
                          "aparelhos. Aproveita e clica na sacolinha.")


def test_o_que_o_servidor_ouviu_errado_e_soa_igual_nunca_vira_legenda(monkeypatch):
    # Vídeo do carregador (01/01/2027): a IA ouviu certo, o reconhecimento de voz errou "que praticidade", e a pergunta da
    # conferência copiou o erro para a legenda. O ponto que soa igual não vai mais à pergunta.
    assert _fora(CARREGADOR_NA_VOZ, CARREGADOR_NO_SERVIDOR) == []
    pedidos = _ia_da_legenda(monkeypatch, CARREGADOR_NA_VOZ, CARREGADOR_NO_SERVIDOR, CARREGADOR_NO_SERVIDOR)
    textos = edicao_video.textos_da_tela("v.mp4", "Carregador de carro")
    assert textos["legendas"] == [(0.0, 5.0, CARREGADOR_NA_VOZ)] and len(pedidos) == 2
    # Com um ponto de verdade no mesmo vídeo (uma frase que a legenda pulou), a resposta traz a frase, e o que ela só
    # copiou do servidor volta ao que a IA tinha ouvido.
    pulada = CARREGADOR_NA_VOZ.replace("Aproveita e clica na sacolinha.", "").strip()
    _ia_da_legenda(monkeypatch, pulada, CARREGADOR_NO_SERVIDOR, CARREGADOR_NO_SERVIDOR)
    textos = edicao_video.textos_da_tela("v.mp4", "Carregador de carro")
    assert textos["legendas"] == [(0.0, 5.0, CARREGADOR_NA_VOZ.replace("!", "."))]
    # O que soa diferente segue a resposta: "flores" no lugar de "lavandas".
    assert edicao_video._sem_copiar_o_reconhecimento([(0.0, 5.0, FLORES_NA_VOZ)], [(0.0, 5.0, FLORES_TROCADAS)],
                                                     _ouvido(FLORES_NA_VOZ)) == [(0.0, 5.0, FLORES_NA_VOZ)]


def test_a_legenda_que_bate_com_a_voz_nao_gasta_outra_pergunta(monkeypatch):
    pedidos = _ia_da_legenda(monkeypatch, FLORES_NA_VOZ, FLORES_NA_VOZ, "outra coisa")
    assert edicao_video.textos_da_tela("v.mp4", "Vaso de flores")["legendas"] == [(0.0, 5.0, FLORES_NA_VOZ)]
    assert len(pedidos) == 2 and _legenda_conferida() == [(edicao_video.LEGENDA_BATE, "")]


def test_a_legenda_nova_pior_ou_sem_resposta_nao_entra(monkeypatch):
    # O reconhecimento de voz também erra: a legenda nova que deixa mais palavras de fora do que a de antes não entra.
    _ia_da_legenda(monkeypatch, FLORES_TROCADAS, FLORES_NA_VOZ, "Olha que lindas")
    assert edicao_video.textos_da_tela("v.mp4", "Vaso de flores")["legendas"] == [(0.0, 5.0, FLORES_TROCADAS)]
    _ia_da_legenda(monkeypatch, FLORES_TROCADAS, FLORES_NA_VOZ, "")
    assert edicao_video.textos_da_tela("v.mp4", "Vaso de flores")["legendas"] == [(0.0, 5.0, FLORES_TROCADAS)]
    assert _legenda_conferida() == [
        (edicao_video.LEGENDA_MANTIDA, "1 ponto(s), 1 palavra(s) fora da legenda, 4 depois"),
        (edicao_video.LEGENDA_SEM_RESPOSTA, "1 ponto(s), 1 palavra(s) fora da legenda")]


# As palavras e os tempos que o reconhecimento de voz ouviu no vídeo cortado em cima da fala (amostra 2 de 22/12).
CONFORTO_NO_SOM = [(0.0, 0.52, "Comforto"), (0.52, 0.62, "para"), (0.62, 0.66, "o"), (0.66, 0.76, "seu"),
                   (0.76, 1.32, "pequeno?"), (1.7, 1.86, "Esse"), (1.86, 2.1, "kit"), (2.1, 2.3, "é"), (2.3, 2.9, "macio.")]


def test_a_palavra_que_a_voz_nao_teve_tempo_de_dizer_sai_da_legenda():
    # A voz já entra em "conforto", e a IA completava o começo: "Procurando conforto" numa vez, "Quer mais" noutra.
    def limpa(*textos, som=CONFORTO_NO_SOM):
        legendas, quantas = edicao_video.sem_as_inventadas([(0.0, 3.0, texto) for texto in textos], som)
        return [texto for _inicio, _fim, texto in legendas], quantas
    assert limpa("Procurando conforto pro seu pequeno?", "Esse kit é macio.") == (
        ["Conforto pro seu pequeno?", "Esse kit é macio."], 1)
    assert limpa("Quer mais", "conforto pro seu pequeno? Esse kit é macio.") == (
        ["conforto pro seu pequeno? Esse kit é macio."], 2)
    # Também no meio da fala, entre duas palavras coladas.
    assert limpa("Conforto para o seu queridíssimo pequeno? Esse kit é macio.") == (
        ["Conforto para o seu pequeno? Esse kit é macio."], 1)
    # Cabe no tempo (o reconhecimento perde palavras), ou ouviu outra coisa no lugar: fica.
    assert limpa("Quer conforto para o seu pequeno?")[1] == 0
    assert limpa("Conforto para o seu pequeno? Gente, esse kit é macio.")[1] == 0
    flores = [(0.0, 0.06, "É"), (0.06, 0.14, "que"), (0.14, 0.52, "flores"), (0.52, 1.28, "lindas,")]
    assert limpa("Olha que flores lindas", som=flores) == (["Olha que flores lindas"], 0)
    # A palavra depois da última ouvida fica, e a legenda nunca some inteira.
    assert limpa("Olha que flores lindas demais", som=flores)[1] == 0
    assert limpa("Compre agora", som=flores) == (["Compre agora"], 0)


def test_a_palavra_inventada_sai_do_que_vai_ao_ar_e_o_registro_conta(monkeypatch):
    legenda = "Procurando conforto pro seu pequeno? Esse kit é macio."
    _ia_da_legenda(monkeypatch, legenda, "x", "")
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas", lambda video: CONFORTO_NO_SOM)
    textos = edicao_video.textos_da_tela("v.mp4", "Kit infantil")
    assert textos["legendas"] == [(0.0, 5.0, "Conforto pro seu pequeno? Esse kit é macio.")]
    assert _legenda_conferida() == [(edicao_video.LEGENDA_BATE, ""), (edicao_video.LEGENDA_SEM_A_INVENTADA, "1 palavra(s)")]


def test_com_alguem_cantando_a_letra_que_o_servidor_ouviu_nao_volta_para_a_legenda(monkeypatch):
    # Com fala e música cantada, o reconhecimento de voz ouve a letra também: a legenda é só a da fala (20/12).
    canto = '{"canto": true, "fala": true, "legendas": [{"inicio": 0.0, "fim": 2.0, "texto": "Olha essas flores"}]}'
    pedidos = _ia_da_legenda(monkeypatch, "Olha essas flores chegou a festa",
                             "Olha essas flores chegou a festa todo mundo dançando", "todo mundo dançando", canto)
    assert edicao_video.textos_da_tela("v.mp4", "Vaso de flores")["legendas"] == [(0.0, 2.0, "Olha essas flores")]
    assert len(pedidos) == 2 and _legenda_conferida() == []


def test_a_legenda_da_nossa_narracao_e_o_proprio_texto_que_a_voz_leu(monkeypatch, tmp_path):
    import narracao_shopee_video as narracao
    # Ouvindo a narração de volta, a IA escreveu "trás" no lugar de "traz": o texto já é conhecido, e nenhuma pergunta
    # sobre a fala é feita.
    video = str(tmp_path / "narrado.mp4")
    open(video, "wb").write(b"narrado")
    narracao.guardar_o_roteiro(video, "Quer cuidar dos fios em casa? Esse kit traz tônico e máscara.", 6.0)
    pedidos = _ia_da_legenda(monkeypatch, "Quer cuidar dos fios em casa? Esse kit trás tônico e máscara",
                             "Quer cuidar dos fios em casa? Esse kit trás tônico e máscara", "")
    textos = edicao_video.textos_da_tela(video, "Kit para os cabelos")
    assert [texto for _i, _f, texto in textos["legendas"]] == ["Quer cuidar dos fios em casa?",
                                                               "Esse kit traz tônico e máscara."]
    assert textos["legenda_no_video"] is False and len(pedidos) == 1
    assert _legenda_conferida() == [(edicao_video.LEGENDA_DO_ROTEIRO, "")]
    # O vídeo que não foi narrado aqui segue o caminho da fala.
    outro = str(tmp_path / "outro.mp4")
    open(outro, "wb").write(b"outro video")
    assert narracao.legendas_do_roteiro(outro) == [] and narracao.legendas_do_roteiro("nao_existe.mp4") == []


def test_o_que_vai_ao_ar_leva_as_legendas_da_fala_e_o_registro_conta(monkeypatch, tmp_path):
    import registro_processos as rp
    montados, editados = _versoes_de_mentira(monkeypatch)
    fala = [(0.5, 2.0, "Olha só esse vestido"), (3.0, 4.5, "o tecido é bem leve")]
    _textos_da_tela(monkeypatch, {"nome": "Vestido", "vantagem": "Tecido leve", "chamada": "Toque aqui embaixo",
                                  "lugar": "alto", "legendas": fala, "legenda_no_video": False})
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido") == (
        "", edicao_video.COM_LEGENDAS + edicao_video.COM_AS_LEGENDAS_DA_FALA, "")
    # Os 3 textos da tela e as 2 legendas por cima do vídeo inteiro, e depois o Editor 1.
    assert montados == [([(0.0, 12.0, 1.0)], 5)] and editados[-1][1] == "rascunho.mp4"
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DAS_LEGENDAS, "2000-01-01 00:00:00")
    # Com as palavras e os segundos de fala: o checkup vê se a IA resume a fala (pedido do Rafael, 02/11).
    assert [(r[2], r[3]) for r in registro] == [("postas", "2 trecho(s), 9 palavra(s) em 3 s de fala")]
    # Sem o reconhecimento de voz (o de mentira do conftest), o tempo é o da IA, e o registro diz por quê.
    tempo = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_TEMPO_DAS_LEGENDAS, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in tempo] == [(edicao_video.PELO_TEMPO_DA_IA, edicao_video.SEM_O_RECONHECIMENTO)]

    # Sem lugar para os textos (P47), as legendas da fala vão do mesmo jeito.
    montados.clear()
    _textos_da_tela(monkeypatch, {"nome": "Vestido", "lugar": edicao_video.SEM_LUGAR, "legendas": fala})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido")[1] == (
        edicao_video.SEM_LEGENDAS_NA_TELA + edicao_video.COM_AS_LEGENDAS_DA_FALA)
    assert montados == [([(0.0, 12.0, 1.0)], 2)]

    # O vídeo que já tem a fala escrita na tela vai sem elas, e o registro diz por quê.
    montados.clear()
    _textos_da_tela(monkeypatch, {"nome": "Vestido", "lugar": edicao_video.SEM_LUGAR, "legendas": fala,
                                  "legenda_no_video": True})
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido")[1] == edicao_video.SEM_LEGENDAS_NA_TELA
    assert montados == []
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DAS_LEGENDAS, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == ("sem as legendas", edicao_video.LEGENDA_JA_NO_VIDEO)


def test_o_exemplo_do_editor_2_mostra_as_legendas_da_fala_como_vai_ao_ar(monkeypatch, tmp_path):
    video = str(tmp_path / "v1.mp4")
    open(video, "wb").close()
    _fontes_de_mentira(monkeypatch, {"viral": [("viral:1", video, "https://s.shopee.com.br/1", "")]},
                       fonte_do_robo="viral")
    monkeypatch.setattr(edicao_video, "_produto_do_link", lambda link: {"nome": "Vestido Marca X", "preco": 59.9})
    fala = [(0.5, 2.0, "Olha só esse vestido")]
    monkeypatch.setattr(edicao_video, "textos_das_versoes", lambda video, nome, *_: {
        "nome": "Vestido", "vantagem": "Tecido leve", "lugar": "alto", "legendas": fala, "falas": [[0.5, 2.0]]})
    recebidas = []

    def editar_2_e_versoes(video, foto, destino, nome="", vantagem="", versoes_da_ia=(), chamada="", falas=None,
                           lugar=None, miniatura=True, legendas=(), cor=None, escolhas=None, lugares=None,
                           por_cima=(), nos_momentos=None, musica_da_ia="", partes=None, vidro=False):
        recebidas.append(list(legendas))
        return "", {"versoes": []}

    monkeypatch.setattr(edicao_video, "editar_2_e_versoes", editar_2_e_versoes)
    edicao_video.exemplo_editor_2("exemplo.mp4")
    assert recebidas == [fala]
    # Com o reconhecimento de voz, o exemplo também leva as legendas no tempo do áudio.
    recebidas.clear()
    monkeypatch.setattr(edicao_video.videos, "palavras_faladas",
                        lambda caminho: [(1.5, 1.8, "Olha"), (1.8, 2.0, "só"), (2.0, 2.3, "esse"), (2.3, 2.9, "vestido")])
    inserir("DELETE FROM configuracoes")
    edicao_video.exemplo_editor_2("exemplo.mp4")
    assert [legenda[:3] for legenda in recebidas[0]] == [(1.5, 3.2, "Olha só esse vestido")]


def test_ia_diz_se_a_foto_do_anuncio_tem_letras(monkeypatch):
    # Escolha do Rafael (08/11, P181 2): a foto do anúncio vai inteira à capa, com as letras que
    # tiver; a IA só diz se ela tem letras, vendo só a foto, para a medição das punições.
    import api_gemini
    respostas, pedidos = [], []

    async def ia(prompt, imagens=None):
        pedidos.append((prompt, [tipo for _dados, tipo in imagens or []]))
        return respostas.pop(0)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    foto = _foto_jpg()
    for resposta, esperado in (('{"letras": true}', edicao_video.COM_LETRAS),
                               ('```json\n{"letras": false}\n```', edicao_video.SEM_LETRAS),
                               (None, edicao_video.SEM_RESPOSTA_DAS_LETRAS),
                               ("sem json", edicao_video.SEM_RESPOSTA_DAS_LETRAS),
                               ('{"letras": "sim"}', edicao_video.SEM_RESPOSTA_DAS_LETRAS)):
        respostas.append(resposta)
        assert edicao_video.letras_da_foto(foto) == esperado, resposta
    assert pedidos == [(edicao_video.PROMPT_DAS_LETRAS_DA_FOTO, ["image/jpeg"])] * 5
    # A foto que não abre nem vai à IA.
    assert edicao_video.letras_da_foto(b"nao e imagem") == edicao_video.SEM_RESPOSTA_DAS_LETRAS
    assert edicao_video.letras_da_foto(None) == edicao_video.SEM_RESPOSTA_DAS_LETRAS
    assert len(pedidos) == 5


def test_capa_que_vai_ao_ar_usa_a_foto_do_anuncio_inteira_mesmo_com_letras(monkeypatch, tmp_path):
    # Escolha do Rafael (08/11, P181 2): sem corte e sem quadro do vídeo. Com as letras numa beirada
    # (que antes saíam pelo corte) ou em cima do produto (que antes levavam a um quadro do vídeo), a
    # capa da grade e a do vídeo aberto saem da foto do anúncio inteira; o registro diz se ela tinha
    # letras, e o rascunho do robô as anota (anotar), para a medição de quais posts levam punição.
    import api_gemini
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "capa": "Leve e forte",
                                  "lugar": "alto"})
    letras = ['{"letras": true, "sobre_o_produto": false, "caixa": [150, 0, 1000, 1000]}',
              '{"letras": true, "sobre_o_produto": true, "caixa": [0, 0, 1000, 1000]}']
    pedidos = []

    async def ia(prompt, imagens=None):
        pedidos.append(prompt)
        if "recorte" in prompt:                    # a conferência do corte, de antes da P181 2
            return '{"inteiro": true}'
        return letras.pop(0) if letras else None

    async def ia_do_video(video, prompt):
        return None
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(api_gemini, "analisar_video_gemini", ia_do_video)
    capas = []
    monkeypatch.setattr(edicao_video, "capa_com_chamada",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: capas.append(foto) or b"capa")
    monkeypatch.setattr(edicao_video, "editar_2", lambda *a, **k: ("", {"textos": ["Bolsa"], "legendas": 0}))
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    anotados = []
    for _vez in range(2):
        anotado = {}
        edicao_video.editar_para_postar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), "Bolsa", anotar=anotado)
        anotados.append(anotado.get("letras"))
    assert capas == [_foto_jpg()] * 4
    # Uma pergunta só à IA por vídeo: se a foto tem letras (nada de corte nem de quadro do vídeo).
    assert pedidos == [edicao_video.PROMPT_DAS_LETRAS_DA_FOTO] * 2
    assert anotados == ["1", "1"]
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DAS_LETRAS_DA_FOTO,
                                                       "2000-01-01 00:00:00")
    assert [r[2] for r in linhas] == [edicao_video.COM_LETRAS] * 2
    # Sem a resposta da IA, a foto vai do mesmo jeito, e o rascunho não anota (fica fora da medição).
    letras[:] = ['{"letras": false}']
    for esperado in ("0", ""):
        anotado = {}
        edicao_video.editar_para_postar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), "Bolsa", anotar=anotado)
        assert anotado["letras"] == esperado
    assert capas == [_foto_jpg()] * 8
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ? ORDER BY id DESC",
                     edicao_video.PROCESSO_DAS_LETRAS_DA_FOTO) == (edicao_video.SEM_RESPOSTA_DAS_LETRAS, 0)
    # No modo assistente (sem anotar), fora da medição, a foto vai inteira sem a pergunta à IA.
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), "Bolsa")
    assert len(pedidos) == 4 and capas == [_foto_jpg()] * 10
    # Desligada, a capa não sai e a IA nem olha a foto.
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: False})
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), str(tmp_path / "r.mp4"), "Bolsa", anotar=anotado)
    assert len(pedidos) == 4 and "letras" not in anotado and len(capas) == 10


def test_exemplo_da_capa_usa_a_foto_do_anuncio_inteira(monkeypatch):
    # O exemplo do painel mostra a capa como ela vai ao ar (P181 2): a foto do anúncio inteira, mesmo
    # com as letras numa beirada (que antes saíam pelo corte), sem perguntar nada à IA sobre elas.
    import api_gemini
    respostas = ['{"letras": true, "sobre_o_produto": false, "caixa": [150, 0, 1000, 1000]}', '{"inteiro": true}']
    pedidos = []

    async def ia(prompt, imagens=None):
        pedidos.append(prompt)
        return respostas.pop(0) if respostas else None
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(edicao_video, "_produto_do_link", lambda link: {"nome": "Bolsa de Palha"})
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, *_: {"capa": "Leve e forte"})
    capas = []
    monkeypatch.setattr(edicao_video, "capa_com_chamada",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: capas.append(foto) or None)
    feitos = []
    monkeypatch.setattr(edicao_video, "_exemplo", lambda chave, editar_um: feitos.append(
        editar_um("v.mp4", "link", _foto_jpg())))
    edicao_video.exemplo_capa()
    assert capas == [_foto_jpg()] and feitos == [("a capa com a chamada não saiu", None)]
    assert pedidos == []


# --- A cor de cada vídeo (P159 2) ---

def test_cada_cor_do_produto_tem_um_tom_e_a_letra_que_contrasta():
    # Escolha do Rafael (06/11, P159 2): a cor principal do produto no lugar do laranja e do preto,
    # com a letra branca ou preta, a de mais contraste. O vermelho (a cor da chamada final), o
    # "colorido" (que a IA não deve mais dizer, P179 1) e o sem a cor da IA ficam com as cores de sempre.
    assert edicao_video.cor_do_produto("Azul") == edicao_video.CORES_DO_PRODUTO["azul"]
    assert edicao_video.cor_do_produto(" azul-claro ") == edicao_video.CORES_DO_PRODUTO["azul-claro"]
    for nome in ("vermelho", "colorido", "", None, "fúcsia"):
        assert edicao_video.cor_do_produto(nome) is None, nome
    branca, preta = edicao_video.LETRA_BRANCA, edicao_video.LETRA_PRETA
    # As cores de sempre continuam com a letra branca.
    for cor in (edicao_video.LARANJA_DA_SHOPEE, edicao_video.FUNDO_DOS_TEXTOS, edicao_video.FUNDO_DA_CHAMADA):
        assert edicao_video.letra_que_contrasta(cor) == branca
    for nome, letra in (("preto", branca), ("azul", branca), ("verde", branca), ("rosa", branca),
                        ("amarelo", preta), ("branco", preta), ("bege", preta)):
        assert edicao_video.letra_que_contrasta(edicao_video.CORES_DO_PRODUTO[nome]) == letra, nome
    # A IA escolhe da lista, pelo nome, nos dois pedidos; a resposta fora dela vale como sem a cor.
    assert edicao_video._nome_lugar_e_falas({"cor": "Amarelo"})["cor"] == "amarelo"
    assert edicao_video._nome_lugar_e_falas({"cor": "vermelho"})["cor"] == "vermelho"
    assert "cor" not in edicao_video._nome_lugar_e_falas({"cor": "fúcsia"})
    for prompt in (edicao_video.PROMPT_DOS_TEXTOS, edicao_video.PROMPT_DAS_VERSOES):
        assert '"cor"' in prompt and all(nome in prompt for nome in edicao_video.CORES_DO_PRODUTO)


def test_paleta_maior_com_o_tom_mais_parecido_com_o_do_produto():
    # Escolha do Rafael (26/11, P304 1, do vídeo dele das 07:15): na grade, os rosas saíam todos no mesmo rosa e os
    # cinzas no mesmo cinza. São 35 tons fixos, do claro ao escuro de cada cor, todos diferentes uns dos outros, e a
    # IA diz o mais parecido com o do produto; os nomes de antes continuam com o tom de antes (o rascunho os guarda).
    cores = edicao_video.CORES_DO_PRODUTO
    assert len(cores) == 35 and len(set(cores.values())) == 35
    assert all(nome == nome.lower() and " " not in nome for nome in cores)
    assert all(sum(abs(a - b) for a, b in zip(tom, outro)) >= 40
               for nome, tom in cores.items() for outro_nome, outro in cores.items() if nome < outro_nome)
    antes = {"preto": (45, 45, 45), "branco": (245, 245, 245), "cinza": (120, 120, 120), "prata": (180, 184, 190),
             "azul": (30, 90, 210), "azul-claro": (80, 170, 235), "azul-marinho": (25, 45, 105),
             "verde": (35, 150, 75), "verde-claro": (130, 205, 95), "amarelo": (250, 205, 35),
             "dourado": (205, 165, 65), "laranja": edicao_video.LARANJA_DA_SHOPEE, "rosa": (230, 90, 150),
             "roxo": (125, 65, 175), "lilás": (185, 145, 225), "marrom": (115, 75, 45), "bege": (220, 195, 155)}
    assert all(cores[nome] == tom for nome, tom in antes.items())
    # O berço rosa-claro, a bicicleta pink e a colcha salmão (o exemplo da P304): cada um no seu tom.
    tons = [edicao_video.cor_do_produto(nome) for nome in ("rosa-bebê", "pink", "salmão")]
    assert None not in tons and len(set(tons)) == 3
    textos = edicao_video._nome_lugar_e_falas({"cor": "Pink", "cor_2": "grafite"})
    assert (textos["cor"], textos["cor_2"]) == ("pink", "grafite")
    assert edicao_video.nome_da_cor(cores["verde-água"]) == "verde-água"
    assert edicao_video.cor_guardada("verde-água") == cores["verde-água"]
    for prompt in (edicao_video.PROMPT_DOS_TEXTOS, edicao_video.PROMPT_DAS_VERSOES):
        assert "no tom mais parecido com o dele" in prompt and "não um tom da mesma cor" in prompt


def test_produto_de_varias_cores_vai_na_cor_que_mais_aparece_nele():
    # Escolha do Rafael (08/11, P179 1): no produto de várias cores, a IA diz a cor da lista que mais
    # aparece nele, e o "colorido" (que deixava o vídeo no laranja de sempre) sai dos dois pedidos; o
    # vermelho continua na lista, para ficar com as cores de sempre.
    for pedir in (edicao_video.prompt_dos_textos, edicao_video.prompt_das_versoes):
        pedido = pedir("Pote")
        assert "colorido" not in pedido
        assert "várias cores, diga a que mais aparece nele" in pedido
        assert "vermelho" in pedido
    # Se a IA ainda disser "colorido", o vídeo fica com as cores de sempre, e o registro conta.
    assert edicao_video._nome_lugar_e_falas({"cor": "Colorido"})["cor"] == "colorido"
    assert edicao_video.cor_do_produto("colorido") is None


def test_capa_com_a_cor_do_produto_nas_faixas_com_a_letra_que_contrasta():
    _x1, cima, _x2, baixo = edicao_video.lugar_da_foto()
    for nome, letra_branca in (("azul", True), ("amarelo", False), ("branco", False)):
        cor = edicao_video.CORES_DO_PRODUTO[nome]
        capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha",
                                                                   cor=cor)).convert("RGB")
        for ponto in [(360, 0), (0, 0), (719, cima - 1), (0, baixo), (719, baixo + 5)]:
            assert _cor_de(capa, ponto, cor), (nome, ponto)
        # Na grade, o fio de baixo vai do pé da foto até o fim do quadro na mesma cor, também nas claras
        # (P171, que respondeu a P170, e P196 1).
        assert _cor_de(capa, (3, 1279), cor) and _cor_de(capa, (360, 1279), cor)
        assert all(_cor_de(capa, (x, y), cor) for x in range(0, 720, 6) for y in range(baixo, 1280, 6)), nome
        # A frase, na faixa de cima, na letra que contrasta.
        pontos = [capa.getpixel((x, y)) for x in range(0, 720, 2) for y in range(0, cima, 2)]
        brancos = sum(1 for p in pontos if min(p) > 250)
        pretos = sum(1 for p in pontos if max(p) < 50)
        assert (brancos > 50 and pretos == 0) if letra_branca else (pretos > 50 and brancos == 0), nome
def test_caixa_do_nome_e_moldura_da_miniatura_na_cor_do_produto():
    azul, amarelo = edicao_video.CORES_DO_PRODUTO["azul"], edicao_video.CORES_DO_PRODUTO["amarelo"]
    assert edicao_video.caixa_dos_textos() == edicao_video.FUNDO_DOS_TEXTOS
    assert edicao_video.caixa_dos_textos(azul) == azul + (edicao_video.ALFA_DA_CAIXA_DA_COR,)
    import numpy
    caixa = na_tela_menor(edicao_video.letreiro("Copo Térmico", edicao_video.caixa_dos_textos(amarelo)))
    pontos = numpy.asarray(caixa.convert("RGBA")).reshape(-1, 4)
    pontos = pontos[pontos[:, 3] > 200, :3]
    assert (pontos.max(axis=1) < 50).any() and not (pontos.min(axis=1) > 220).any()
    largura = edicao_video.LARGURA_DA_MINIATURA
    miniatura = na_tela_menor(edicao_video.miniatura_com_moldura(_foto_jpg(), cor=azul)).convert("RGB")
    assert _cor_de(miniatura, (largura // 2, 2), azul)
    assert _cor_de(miniatura, (largura // 2, largura // 2), (200, 120, 40))


def test_video_que_vai_ao_ar_leva_a_cor_do_produto_e_o_registro_conta(monkeypatch, tmp_path):
    # A cor que a IA disse vai na capa da grade e na do vídeo aberto, no Editor 2 (a caixa do nome
    # e da vantagem e a moldura da miniatura) e no rascunho do robô (anotar). O produto vermelho e o
    # sem a cor ficam com as cores de sempre.
    _versoes_de_mentira(monkeypatch)
    textos = {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "capa": "Bolsa leve e forte",
              "lugar": "alto", "cor": "azul"}
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_LETRAS)
    capas, editores = [], []
    monkeypatch.setattr(edicao_video, "capa_com_chamada",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: capas.append(cor) or b"capa")

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
                 lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False):
        editores.append(cor)
        return "", {"textos": [nome], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    azul = edicao_video.CORES_DO_PRODUTO["azul"]
    foto = _foto_do_anuncio((250, 250, 250), (45, 80, 180))
    for cor, esperada, nome in (("azul", azul, "azul"), ("vermelho", None, ""), (None, None, "")):
        _textos_da_tela(monkeypatch, {**textos, "cor": cor} if cor else {k: v for k, v in textos.items() if k != "cor"})
        capas.clear()
        editores.clear()
        anotado = {}
        edicao_video.editar_para_postar("v.mp4", foto, str(tmp_path / "r.mp4"), "Bolsa", anotar=anotado)
        # O que o Editar ✏️ precisa (P192 1) vai junto, em "refazer".
        anotado.pop("refazer")
        assert (capas, editores, anotado) == ([esperada, esperada], [esperada], {"cor": nome, "letras": "0"}), cor
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DA_COR,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [("azul", ""), (edicao_video.COM_AS_CORES_DE_SEMPRE, "vermelho"),
                                              (edicao_video.COM_AS_CORES_DE_SEMPRE, "a IA não disse a cor")]


def test_faixa_da_capa_na_cor_do_produto_e_achada_no_print():
    # O post confere a faixa da capa na cor que o rascunho guardou (marcar_o_post): azul com a letra
    # branca, amarelo com a preta e o grafite do preto, no fundo preto da capa.
    from PIL import Image
    caixa = (100, 300, 454, 772)

    def grade(capa_png):
        tela = Image.new("RGB", (1080, 2400), (240, 240, 240))
        esquerda, direita = edicao_video.LADOS_NA_GRADE
        cima, baixo = edicao_video.VISIVEL_NA_GRADE
        capa = na_tela_menor(capa_png).convert("RGB").crop((esquerda, cima, direita, baixo))
        tela.paste(capa.resize((caixa[2] - caixa[0], caixa[3] - caixa[1])), caixa[:2])
        return tela

    for nome in ("azul", "amarelo", "preto", "branco"):
        cor = edicao_video.CORES_DO_PRODUTO[nome]
        png = edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha", cor=cor)
        capa = na_tela_menor(png).convert("RGB")
        assert edicao_video.faixa_laranja(capa, cor=cor) == (0, edicao_video.PE_DA_FAIXA_DE_CIMA, 0,
                                                             edicao_video.TELA[0]), nome
        # Pelo laranja de sempre, ela não é achada.
        assert edicao_video.faixa_laranja(capa) is None, nome
        assert edicao_video.faixa_nos_lados(grade(png), caixa, cor) is True, nome
        no_video = edicao_video.capa_com_chamada(_foto_jpg(), "Organize sua cozinha", no_video=True, cor=cor)
        assert edicao_video.faixa_nos_lados(grade(no_video), caixa, cor) is False, nome


def _foto_de_fundo(fundo, produto=(200, 30, 40)):
    """Uma foto de anúncio de mentira, 800x800: o produto (um retângulo) no meio do fundo, longe do pé da foto."""
    import io

    from PIL import Image, ImageDraw
    imagem = Image.new("RGB", (800, 800), fundo)
    ImageDraw.Draw(imagem).rectangle((200, 100, 600, 500), fill=produto)
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=95)
    return saida.getvalue()


def _foto_branca(desenhar=None):
    """Uma foto de mentira, 800x800, de fundo branco, com o que desenhar (ImageDraw) põe nela."""
    import io

    from PIL import Image, ImageDraw
    imagem = Image.new("RGB", (800, 800), (250, 250, 250))
    if desenhar:
        desenhar(ImageDraw.Draw(imagem))
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=95)
    return saida.getvalue()


def test_faixa_que_some_no_fundo_da_foto_vai_na_2a_cor_do_produto():
    # Print do Rafael de 07/11, 04:15 (P173): o pote branco numa foto de fundo branco, com a faixa
    # branca, sumia na foto, e isso tem de ser evitado daqui pra frente: o fio e a faixa das duas capas
    # vão na 2ª cor que mais se destaca no produto (no vermelho, o laranja da Shopee, como na P159 2), e
    # o post confere a faixa nela. Sem a 2ª cor, ou com ela sumindo também, vai um tom mais escuro da
    # cor (no branco, um cinza-claro) e, no fundo escuro, um mais claro (P174 3). Na foto que não é da
    # cor da faixa, ela continua na do produto.
    branco, azul = edicao_video.CORES_DO_PRODUTO["branco"], edicao_video.CORES_DO_PRODUTO["azul"]
    preto, laranja = edicao_video.CORES_DO_PRODUTO["preto"], edicao_video.LARANJA_DA_SHOPEE
    escuro = (60, 50, 40)
    fundo_branco, fundo_laranja = _foto_de_fundo((250, 250, 250)), _foto_de_fundo(laranja, produto=azul)
    assert [edicao_video.cor_da_segunda(nome) for nome in ("azul", " Vermelho ", "", None, "xadrez")] == [
        azul, laranja, None, None, None]
    cinza_claro, laranja_claro = (176, 176, 176), (243, 127, 104)
    assert edicao_video.tons_da_cor(branco)[:2] == [cinza_claro, (122, 122, 122)]
    assert edicao_video.tons_da_cor(laranja)[0] == laranja_claro and edicao_video.tons_da_cor(preto)[0] == (104, 104, 104)
    assert edicao_video.cor_da_faixa(fundo_branco, branco, azul) == azul
    assert edicao_video.cor_da_faixa(fundo_branco, branco, edicao_video.cor_da_segunda("vermelho")) == laranja
    assert edicao_video.cor_da_faixa(fundo_branco, branco) == cinza_claro
    assert edicao_video.cor_da_faixa(fundo_branco) == laranja
    assert edicao_video.cor_da_faixa(fundo_laranja) == laranja_claro
    assert edicao_video.cor_da_faixa(fundo_laranja, None, azul) == azul
    assert edicao_video.cor_da_faixa(fundo_laranja, edicao_video.CORES_DO_PRODUTO["laranja"]) == laranja_claro
    # O produto preto na foto de fundo escuro: um tom mais claro.
    assert edicao_video.cor_da_faixa(_foto_de_fundo((50, 50, 50), produto=(200, 30, 40)), preto) == (104, 104, 104)
    assert edicao_video.cor_da_faixa(fundo_laranja, branco, azul) == branco
    assert edicao_video.cor_da_faixa(_foto_jpg(), branco, azul) == branco
    assert edicao_video.cor_da_faixa(b"", branco, azul) == branco
    # Metade do pé da foto no azul: a 2ª cor sumiria também, e vai o tom mais escuro do branco.
    assert edicao_video.cor_da_faixa(_foto_branca(lambda d: d.rectangle((0, 700, 399, 799), fill=azul)),
                                     branco, azul) == cinza_claro
    # Só o alto da foto no branco (um chão escuro embaixo): o fio sumiria nele, e os dois vão na 2ª cor.
    assert edicao_video.cor_da_faixa(_foto_branca(lambda d: d.rectangle((0, 300, 799, 799), fill=escuro)),
                                     branco, azul) == azul
    # Menos de um quarto da beirada na cor da faixa não troca.
    assert edicao_video.cor_da_faixa(_foto_branca(lambda d: d.rectangle((160, 0, 799, 799), fill=escuro)),
                                     branco, azul) == branco
    assert [edicao_video.nome_da_cor(cor) for cor in (laranja, None, preto, azul, cinza_claro)] == [
        "", "", "preto", "azul", "#b0b0b0"]
    assert [edicao_video.cor_guardada(texto) for texto in ("#b0b0b0", "azul", "", None, "#zzzzzz", "vermelho")] == [
        cinza_claro, azul, None, None, None, None]

    frase = "Creme para cachos"
    _x1, cima, _x2, baixo = edicao_video.lugar_da_foto()
    capa = na_tela_menor(edicao_video.capa_com_chamada(fundo_branco, frase, cor=branco,
                                                               segunda=azul)).convert("RGB")
    for ponto in [(360, 0), (0, cima - 1), (719, cima - 1), (0, baixo), (719, baixo + 5), (3, 1279)]:
        assert _cor_de(capa, ponto, azul), ponto
    pontos = [capa.getpixel((x, y)) for x in range(0, 720, 2) for y in range(0, cima, 2)]
    assert sum(1 for p in pontos if min(p) > 250) > 50 and not any(max(p) < 50 for p in pontos)
    # O robô confere no post a faixa na cor que o rascunho guardou (o nome dela).
    cor_guardada = edicao_video.cor_do_produto(edicao_video.nome_da_cor(edicao_video.cor_da_faixa(fundo_branco, branco,
                                                                                                azul)))
    assert edicao_video.faixa_laranja(capa, cor=cor_guardada) == (0, cima, 0, edicao_video.TELA[0])
    # A do vídeo aberto vai na mesma cor: a faixa de cima e o fio logo abaixo da foto.
    no_video = na_tela_menor(edicao_video.capa_com_chamada(fundo_branco, frase, no_video=True, cor=branco,
                                                                   segunda=azul)).convert("RGB")
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    assert _cor_de(no_video, (esquerda + 2, 3), azul) and _cor_de(no_video, (direita - 2, cima - 3), azul)
    # O fio logo abaixo da foto (quadrada) fica dentro do vão em volta dela, na mesma cor, que escurece até o pé da
    # tela (P303 1).
    x1, cima_da_foto, x2, baixo_da_foto = edicao_video.lugar_da_foto(True)
    pe_da_foto = cima_da_foto + min(x2 - x1, baixo_da_foto - cima_da_foto)
    assert all(_cor_de(no_video, (360, y), azul) for y in range(pe_da_foto, pe_da_foto + edicao_video.FIO_DA_CAPA))
    assert _cor_de(no_video, (esquerda + 2, pe_da_foto - 10), azul)
    assert _cor_de(no_video, (360, 1279), tuple(round(canal * edicao_video.ESCURO_NO_PE) for canal in azul))
    # Sem a 2ª cor, o cinza-claro (o tom mais escuro do branco), com a letra preta, e o post o confere
    # pelo #rrggbb que o rascunho guarda; no fundo laranja, um laranja mais claro, nas duas.
    capa = na_tela_menor(edicao_video.capa_com_chamada(fundo_branco, frase, cor=branco)).convert("RGB")
    assert _cor_de(capa, (360, 0), cinza_claro) and _cor_de(capa, (3, 1279), cinza_claro)
    pontos = [capa.getpixel((x, y)) for x in range(0, 720, 2) for y in range(0, cima, 2)]
    assert sum(1 for p in pontos if max(p) < 50) > 50 and not any(min(p) > 250 for p in pontos)
    assert edicao_video.faixa_laranja(capa, cor=edicao_video.cor_guardada(edicao_video.nome_da_cor(cinza_claro))) == (
        0, cima, 0, edicao_video.TELA[0])
    capa = na_tela_menor(edicao_video.capa_com_chamada(fundo_laranja, "Bolsa espaçosa")).convert("RGB")
    assert all(_cor_de(capa, ponto, laranja_claro) for ponto in [(360, 0), (3, 1279), (719, baixo)])
    no_video = na_tela_menor(edicao_video.capa_com_chamada(fundo_laranja, "Bolsa espaçosa",
                                                                   no_video=True)).convert("RGB")
    assert _cor_de(no_video, (esquerda + 2, 3), laranja_claro)
    # Na foto que não é da cor da faixa, a faixa branca continua.
    capa = na_tela_menor(edicao_video.capa_com_chamada(fundo_laranja, frase, cor=branco,
                                                               segunda=azul)).convert("RGB")
    assert _cor_de(capa, (3, 1279), branco) and _cor_de(capa, (360, 0), branco)


def _foto_do_anuncio(fundo, objeto=None, lugar=(100, 100, 700, 700)):
    """Uma foto de anúncio de 800x800 no fundo, com um objeto da cor dada no lugar (JPEG, bytes)."""
    import io
    from PIL import Image, ImageDraw
    imagem = Image.new("RGB", (800, 800), fundo)
    if objeto:
        ImageDraw.Draw(imagem).rectangle(lugar, fill=objeto)
    arquivo = io.BytesIO()
    imagem.save(arquivo, "JPEG", quality=92)
    return arquivo.getvalue()


def test_a_capa_do_produto_sem_cor_vai_na_cor_viva_da_foto():
    # P465 1: no produto branco, cinza ou preto, a faixa na cor dele saía cinza, e a capa se apagava na grade. Ela vai na
    # cor viva que mais aparece na foto do anúncio (a tábua dourada do cortador branco); nos produtos coloridos, nada muda.
    cores = edicao_video.CORES_DO_PRODUTO
    tabua = _foto_do_anuncio((214, 162, 84), (245, 245, 245), (200, 200, 600, 500))
    for nome in edicao_video.SEM_COR:
        cor, segunda = edicao_video.cores_da_capa({"cor": nome, "cor_2": "cinza"}, tabua)
        assert _perto(cor, (214, 162, 84), 24) and segunda is None, nome
    assert edicao_video.cores_da_capa({"cor": "bege", "cor_2": "branco"}, tabua) == (cores["bege"], cores["branco"])
    assert edicao_video.cores_da_capa({"cor": "mostarda"}, tabua) == (cores["mostarda"], None)
    # O vermelho e o vídeo sem a cor da IA continuam no laranja de sempre.
    assert edicao_video.cores_da_capa({"cor": "vermelho"}, tabua) == edicao_video.cores_da_capa({}, tabua) == (None, None)


def test_a_cor_viva_sai_da_foto_num_tom_vivo_e_sem_a_pele():
    viva = edicao_video.cor_viva
    # A madeira apagada pelas sombras vai num tom vivo dela; o azul da caixa de som preta, no azul.
    import colorsys
    matiz, saturacao, brilho = colorsys.rgb_to_hsv(*(canal / 255 for canal in viva(_foto_do_anuncio((250, 250, 250),
                                                                                                    (138, 108, 69)))))
    assert abs(matiz - 34 / 360) < 0.02 and saturacao >= 0.6 and brilho >= 0.65
    assert _perto(viva(_foto_do_anuncio((250, 250, 250), (0, 100, 200), (300, 300, 500, 500))), (0, 100, 200), 24)
    # Sem cor viva (o forno preto no fundo branco), só com a pele de quem mostra ou sem abrir, nenhuma.
    assert viva(_foto_do_anuncio((250, 250, 250), (30, 30, 30))) is None
    assert viva(_foto_do_anuncio((250, 250, 250), (198, 134, 100))) is None
    assert viva(b"") is None
    # Aí vai a 2ª cor do produto, quando ela aparece na foto, ou o laranja da Shopee.
    forno = _foto_do_anuncio((250, 250, 250), (30, 30, 30))
    assert edicao_video.cores_da_capa({"cor": "preto", "cor_2": "rosa"}, forno) == (None, None)
    assert edicao_video.cores_da_capa({"cor": "preto", "cor_2": "prata"}, forno) == (None, None)
    # Na foto só com cores claras, a clara que mais aparece, num tom vivo dela, nunca a pele de quem mostra (25/12).
    matiz, saturacao, brilho = colorsys.rgb_to_hsv(*(canal / 255 for canal in viva(_foto_do_anuncio(
        (205, 150, 125), (170, 140, 212), (250, 100, 550, 500)))))
    assert abs(matiz - 265 / 360) < 0.02 and saturacao >= 0.6


def test_a_capa_nunca_vai_numa_cor_que_a_foto_do_anuncio_nao_mostra():
    # Capas de 24/12: a IA diz a cor do produto do vídeo, e o anúncio mostrava o de outra cor: a faixa marrom com o chinelo
    # branco, com a caixa vermelha e com a lingerie lilás. A faixa só vai numa cor que aparece na foto; sem ela, na cor
    # viva da própria foto ou no laranja da Shopee.
    cores, capa = edicao_video.CORES_DO_PRODUTO, edicao_video.cores_da_capa
    chinelo = _foto_do_anuncio((112, 112, 112), (214, 212, 224))
    assert edicao_video.cor_fora_da_foto({"cor": "marrom"}, chinelo) and capa({"cor": "marrom"}, chinelo) == (None, None)
    caixa = _foto_do_anuncio((250, 250, 250), (175, 30, 50))
    assert _perto(capa({"cor": "marrom", "cor_2": "azul"}, caixa)[0], (175, 30, 50), 30)
    # O marrom tem a matiz da pele de quem mostra o produto: só os pontos escuros contam para ele.
    lingerie = _foto_do_anuncio((205, 150, 125), (170, 140, 212), (250, 100, 550, 500))
    assert edicao_video.cor_fora_da_foto({"cor": "marrom"}, lingerie)
    roxo = capa({"cor": "marrom"}, lingerie)[0]
    assert roxo[2] > roxo[0] > roxo[1]
    # O produto na cor dele continua na cor dele, também o de madeira e o num tom perto do da lista.
    mesa = _foto_do_anuncio((235, 232, 226), (112, 72, 44), (250, 400, 550, 700))
    assert capa({"cor": "marrom"}, mesa) == (cores["marrom"], None)
    mochila = _foto_do_anuncio((250, 250, 250), (45, 50, 130))
    assert capa({"cor": "azul", "cor_2": "pink"}, mochila) == (cores["azul"], None)
    # Sem a foto para comparar, a cor da IA vale; o produto sem cor segue a P465 1.
    assert capa({"cor": "marrom"}, b"") == (cores["marrom"], None)
    assert not edicao_video.cor_fora_da_foto({"cor": "preto"}, chinelo) and not edicao_video.cor_fora_da_foto({}, chinelo)


def test_o_rascunho_da_cor_que_nao_esta_na_foto_leva_a_da_foto_na_capa_e_na_miniatura(monkeypatch, tmp_path):
    # A capa e a moldura da miniatura, que mostram a foto do anúncio, vão na cor da foto; a cena da frase, que abre no
    # vídeo, continua na cor do produto do vídeo; o post confere a faixa na cor em que ela saiu, e o Editar ✏️ a refaz.
    _versoes_de_mentira(monkeypatch)
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_LETRAS)
    capas, frases, editores = [], [], []
    monkeypatch.setattr(edicao_video, "capa_com_chamada", lambda foto, frase, no_video=False, cor=None, segunda=None:
                        capas.append(cor) or frases.append(frase) or b"capa")

    def editar_2(video, foto, destino, *_args, cor=None, **_opcoes):
        editores.append(cor)
        return "", {"textos": ["x"], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    _textos_da_tela(monkeypatch, {"nome": "Kit de cabelo", "vantagem": "Rende mais", "capa": "Kit para cabelo marrom",
                                  "lugar": "alto", "cor": "marrom"})
    foto = _foto_do_anuncio((250, 250, 250), (175, 30, 50))
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", foto, str(tmp_path / "r.mp4"), "Kit", anotar=anotado)
    guardado, da_foto = anotado["refazer"], tuple(anotado["refazer"]["cor_da_capa"])
    assert _perto(da_foto, (175, 30, 50), 30) and capas == [da_foto, da_foto] and editores == [da_foto]
    assert frases == ["Kit para cabelo", "Kit para cabelo"] and guardado["frase"] == "Kit para cabelo"
    assert edicao_video.cor_guardada(anotado["cor"]) == da_foto
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DA_CAPA_PELA_FOTO,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [(edicao_video.A_COR_VIVA, "marrom, que não está na foto")]
    capas.clear()
    assert edicao_video.refazer_para_postar("v.mp4", foto, str(tmp_path / "s.mp4"), guardado)[0] == ""
    assert capas == [da_foto, da_foto] and editores[-1] == da_foto


def test_a_frase_da_capa_nao_diz_a_cor_que_a_foto_nao_mostra():
    # "Jaqueta de yoga rosa" em cima da foto da jaqueta branca (capa de 24/12).
    sem = edicao_video.sem_a_cor_de_fora
    branca = _foto_do_anuncio((120, 122, 120), (236, 234, 226))
    assert sem("Jaqueta de yoga rosa", branca) == "Jaqueta de yoga"
    assert sem("Blusa canelada vermelha", branca) == "Blusa canelada"
    # Com a cor na foto, fica; e fica o que não é a cor do produto, o preto (sem matiz para conferir) e a frase curta.
    rosa = _foto_do_anuncio((250, 250, 250), (232, 96, 152))
    assert sem("Jaqueta de yoga rosa", rosa) == "Jaqueta de yoga rosa"
    for frase in ("Espremedor de laranja", "Jaqueta rosa", "Jaqueta de yoga preta", "Jaqueta de yoga", ""):
        assert sem(frase, branca) == frase, frase


def _perto(cor, outra, folga):
    return cor is not None and sum(abs(a - b) for a, b in zip(cor, outra)) <= folga


def test_o_rascunho_guarda_a_cor_viva_da_capa_e_o_editar_a_refaz(monkeypatch, tmp_path):
    # P465 1: a capa das duas aberturas vai na cor viva, a moldura da miniatura continua na cor do produto, o post confere a
    # faixa na cor em que ela saiu, e o Editar ✏️ a refaz igual; o rascunho de antes continua na cor do produto.
    _versoes_de_mentira(monkeypatch)
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_LETRAS)
    capas, editores = [], []
    monkeypatch.setattr(edicao_video, "capa_com_chamada",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: capas.append(cor) or b"capa")

    def editar_2(video, foto, destino, *_args, cor=None, **_opcoes):
        editores.append(cor)
        return "", {"textos": ["x"], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    _textos_da_tela(monkeypatch, {"nome": "Cortador de Filme", "vantagem": "Corta reto", "capa": "Cortador de filme",
                                  "lugar": "alto", "cor": "branco", "cor_2": "cinza"})
    foto = _foto_do_anuncio((60, 60, 60), (214, 162, 84))
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", foto, str(tmp_path / "r.mp4"), "Cortador", anotar=anotado)
    guardado, viva = anotado["refazer"], tuple(anotado["refazer"]["cor_da_capa"])
    branco = edicao_video.CORES_DO_PRODUTO["branco"]
    assert _perto(viva, (214, 162, 84), 24) and capas == [viva, viva] and editores == [branco]
    assert anotado["cor"] == "#%02x%02x%02x" % viva and edicao_video.cor_guardada(anotado["cor"]) == viva
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DA_CAPA_PELA_FOTO,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [(edicao_video.A_COR_VIVA, "branco")]
    capas.clear()
    assert edicao_video.refazer_para_postar("v.mp4", foto, str(tmp_path / "s.mp4"), guardado)[0] == ""
    assert capas == [viva, viva] and editores[-1] == branco
    capas.clear()
    del guardado["cor_da_capa"]
    edicao_video.refazer_para_postar("v.mp4", foto, str(tmp_path / "s.mp4"), guardado)
    assert capas == [branco, branco]


def test_ia_diz_a_2a_cor_do_produto():
    # P173: a IA diz também a 2ª cor que mais se destaca no produto, da mesma lista, diferente da
    # principal; o "colorido" e o nome fora da lista ficam de fora.
    assert '"cor_2"' in edicao_video.prompt_dos_textos("Pote")
    assert '"cor_2"' in edicao_video.prompt_das_versoes("Pote")
    for dados, segunda in (({"cor": "branco", "cor_2": " Azul "}, "azul"), ({"cor": "branco", "cor_2": "vermelho"}, "vermelho"),
                           ({"cor": "branco", "cor_2": "branco"}, None), ({"cor": "branco", "cor_2": "colorido"}, None),
                           ({"cor": "branco", "cor_2": "xadrez"}, None), ({"cor": "branco"}, None),
                           ({"cor_2": "roxo"}, "roxo")):
        assert edicao_video._nome_lugar_e_falas(dados).get("cor_2") == segunda, dados


def test_video_com_a_faixa_que_some_na_foto_guarda_a_cor_em_que_ela_saiu(monkeypatch, tmp_path):
    # P173 e P174 3: com o fio e a faixa na 2ª cor do produto (ou, sem ela, num tom mais escuro) no lugar do creme que
    # sumia na foto, o rascunho guarda a cor em que a faixa saiu (o robô confere a faixa no post nela)
    # e o registro conta; a capa recebe a cor do produto e a 2ª (e troca só o fio e a faixa), e a caixa
    # do nome e da vantagem e a moldura da miniatura continuam na cor do produto.
    _versoes_de_mentira(monkeypatch)
    textos = {"nome": "Creme de Cabelo", "vantagem": "Cachos definidos", "capa": "Creme para cachos", "lugar": "alto",
              "cor": "creme"}
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_LETRAS)
    capas, editores = [], []
    monkeypatch.setattr(edicao_video, "capa_com_chamada",
                        lambda foto, frase, no_video=False, cor=None, segunda=None: capas.append((cor, segunda))
                        or b"capa")

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
                 lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False):
        editores.append(cor)
        return "", {"textos": [nome], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DA_CAPA: True})
    creme, azul = edicao_video.CORES_DO_PRODUTO["creme"], edicao_video.CORES_DO_PRODUTO["azul"]
    fundo_creme = _foto_do_anuncio(creme, azul, (250, 250, 550, 550))
    pe_azul = _foto_do_anuncio(creme, azul, (0, 700, 399, 799))
    # A 2ª cor que a foto não mostra também não vai na capa (25/12).
    for foto, segunda, tom, guardada in ((fundo_creme, "azul", azul, "azul"), (fundo_creme, None, None, "#ada490"),
                                         (pe_azul, "azul", azul, "#ada490"), (_foto_jpg(), "azul", None, "creme")):
        _textos_da_tela(monkeypatch, dict(textos, cor_2=segunda) if segunda else textos)
        capas.clear()
        editores.clear()
        anotado = {}
        edicao_video.editar_para_postar("v.mp4", foto, str(tmp_path / "r.mp4"), "Creme de Cabelo", anotar=anotado)
        anotado.pop("refazer")
        assert (capas, editores, anotado) == ([(creme, tom), (creme, tom)], [creme],
                                              {"cor": guardada, "letras": "0"}), guardada
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DA_FAIXA_QUE_SOME,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [(edicao_video.A_2A_COR, "azul"),
                                              (edicao_video.TOM_MAIS_ESCURO, edicao_video.SEM_A_2A_COR),
                                              (edicao_video.TOM_MAIS_ESCURO, edicao_video.A_2A_COR_SOME_TAMBEM)]


def test_frase_acaba_antes_da_sacolinha_e_dos_icones_do_app():
    # Escolha do Rafael (06/11, P165 1): no vídeo aberto, o coração e os ícones da direita do app
    # ficavam por cima do fim da frase; ela acaba antes deles. Com a frase em cima (P188 2 e P189 B),
    # o retângulo dela acaba antes da sacolinha da grade e da coluna de ícones do vídeo aberto, nas
    # duas capas, e a faixa continua de um lado ao outro. Escolha do Rafael (10/11, P198 1): no print
    # das 14:47, a frase ficava 86 px à esquerda do meio no vídeo aberto; o retângulo dela fica no meio
    # do que o vídeo aberto mostra (o meio da grade também), ainda antes da sacolinha e dos ícones.
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    x1, _cima, x2, _baixo = edicao_video.lugar_das_letras_na_grade()
    fim = min(edicao_video.SACOLINHA_DA_GRADE[0], edicao_video.ICONES_NO_VIDEO_ABERTO) - edicao_video.MARGEM_DA_FAIXA
    assert x2 == fim and x1 - esquerda == direita - x2 and (x1 + x2) / 2 == edicao_video.TELA[0] / 2
    assert x1 > esquerda + edicao_video.MARGEM_DA_FAIXA
    pe = edicao_video.PE_DA_FAIXA_DE_CIMA
    for frase in ("Almofada respirável", "Almofada ortopédica respirável"):
        for no_video in (True, False):
            capa = na_tela_menor(edicao_video.capa_com_chamada(_foto_jpg(), frase,
                                                                       no_video=no_video)).convert("RGB")
            letras = [x for x in range(0, 720) for y in range(0, pe, 2) if min(capa.getpixel((x, y))) > 200]
            assert letras and max(letras) <= fim and min(letras) >= x1 - 1, (frase, no_video)
            assert abs((min(letras) + max(letras)) / 2 - (x1 + x2 - 1) / 2) <= 3, (frase, no_video)
            assert abs((min(letras) + max(letras)) / 2 - (esquerda + direita - 1) / 2) <= 3, (frase, no_video)
            assert _cor_de(capa, (direita - 2, pe - 3), edicao_video.LARANJA_DA_SHOPEE), (frase, no_video)


# --- Itens do vídeo no painel (P191 1 e P192 1) ---

def _edicao_de_mentira(monkeypatch):
    """O que a edição pediu ao ffmpeg (videos.com_foto_e_miniatura): a largura, o centro, a mãozinha e a moldura."""
    pedidos = []

    def com_foto_e_miniatura(video, foto, destino, segundos, largura, centro, seta, centro_seta, *args, **opcoes):
        pedidos.append({"largura": largura, "centro": centro, "seta": seta, "moldura": opcoes.get("moldura")})
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", com_foto_e_miniatura)
    return pedidos


def test_itens_do_video_comecam_como_eram(monkeypatch, tmp_path):
    # Escolha do Rafael (10/11, P192 1): tudo começa igual a hoje.
    assert edicao_video.escolhas_do_painel() == edicao_video.ESCOLHAS_PADRAO == {
        "miniatura": "direita", "legenda": True, "setinhas": True, "moldura": True, "cor": "vermelho"}
    # O que não vale fica o padrão.
    assert edicao_video.escolhas_certas({"miniatura": "embaixo", "legenda": "sim", "cor": "roxo"}) == (
        edicao_video.ESCOLHAS_PADRAO)
    pedidos = _edicao_de_mentira(monkeypatch)
    destino = str(tmp_path / "r.mp4")
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino) == ""
    assert pedidos == [{"largura": edicao_video.LARGURA_DA_MINIATURA, "centro": edicao_video.CENTRO_DA_MINIATURA,
                        "seta": edicao_video.SETA, "moldura": edicao_video.moldura_do_cartao()}]


def test_itens_do_video_mudam_a_edicao(monkeypatch, tmp_path):
    # Escolhas do Rafael (10/11, P191 1 e P192 1): a miniatura à esquerda ou sem ela, a mãozinha (a chave
    # "setinhas", P231 1) e a moldura do cartão com ou sem, e a cor da moldura.
    pedidos = _edicao_de_mentira(monkeypatch)
    destino = str(tmp_path / "r.mp4")
    largura = edicao_video.LARGURA_DA_MINIATURA
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas={"miniatura": "esquerda"}) == ""
    canto_x, canto_y = edicao_video.CANTO_DA_ESQUERDA
    assert pedidos[-1]["centro"] == (canto_x + largura // 2, canto_y + largura // 2)
    # O espelho do canto de sempre, dentro do que o app mostra do vídeo aberto.
    esquerda, direita = edicao_video.VISIVEL_NO_APP
    assert canto_x - esquerda == direita - edicao_video.CANTO_DA_MINIATURA[0] > 0
    assert canto_y == edicao_video.CANTO_DA_MINIATURA[1] > edicao_video.FIM_DA_BARRA_DE_BUSCA
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas={"miniatura": "sem"}) == ""
    assert pedidos[-1]["largura"] == 0
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas={"setinhas": False, "moldura": False}) == ""
    assert pedidos[-1]["seta"] is None and pedidos[-1]["moldura"] is None
    # Em azul, a moldura; a mãozinha continua a de sempre, amarela (P231 1).
    azul = edicao_video.CORES_DO_DESTAQUE["azul"]
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas={"cor": "azul"}) == ""
    assert pedidos[-1]["moldura"] == edicao_video.moldura_do_cartao(False, azul)
    assert pedidos[-1]["seta"] == edicao_video.SETA
    # Na cor do produto; sem ela (o produto vermelho), no vermelho de sempre.
    verde = edicao_video.CORES_DO_PRODUTO["verde"]
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, cor=verde, escolhas={"cor": "produto"}) == ""
    assert pedidos[-1]["moldura"] == edicao_video.moldura_do_cartao(False, verde)
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas={"cor": "produto"}) == ""
    assert pedidos[-1]["seta"] == edicao_video.SETA and pedidos[-1]["moldura"] == edicao_video.moldura_do_cartao()


def test_miniatura_a_esquerda_leva_os_textos_do_alto_para_a_direita_e_a_ia_olha_o_canto_dela():
    # P192 1: com a miniatura à esquerda, os textos do alto passam para a direita, e a IA confere o canto
    # da esquerda; a resposta sobre o canto da direita não vale para ela.
    letreiros, _textos = edicao_video._letreiros([("Bolsa de Palha", edicao_video.FUNDO_DOS_TEXTOS)], "alto", 10.0,
                                                 edicao_video.MINIATURA_A_ESQUERDA)
    imagem, _inicio, _fim, x, topo = letreiros[0]
    largura_do_texto = _medidas(imagem)[0]
    margem, topo_do_alto = edicao_video.LUGARES_DOS_TEXTOS["alto"][:2]
    assert x + largura_do_texto == edicao_video.TELA[0] - margem and topo == topo_do_alto
    centro_x, _ = edicao_video.centro_da_miniatura(edicao_video.LARGURA_DA_MINIATURA, edicao_video.MINIATURA_A_ESQUERDA)
    assert x > centro_x + edicao_video.LARGURA_DA_MINIATURA // 2
    # À direita, o lugar de sempre.
    de_sempre = edicao_video._letreiros([("Bolsa de Palha", edicao_video.FUNDO_DOS_TEXTOS)], "alto", 10.0)[0][0]
    assert de_sempre[3] == margem
    pedido = edicao_video.prompt_dos_textos("Bolsa", edicao_video.MINIATURA_A_ESQUERDA)
    assert "o canto de cima à esquerda do vídeo (de uns 5% a 38% da largura" in pedido
    # A IA diz o alto dos dois lados (P213 1), e o "alto" dos nossos textos é o do lado oposto à miniatura.
    assert "\"alto_direita\" (no topo, à direita, a partir de uns 35% da largura" in pedido
    assert "E o mesmo do canto de cima à direita (de uns 62% a 95% da largura, na mesma altura)" in pedido
    lugares = {"lugares": ["alto_esquerda", "alto_direita", "meio"]}
    assert edicao_video.lugares_dos_textos(lugares, edicao_video.MINIATURA_A_ESQUERDA) == ["alto", "meio"]
    assert edicao_video.lugares_dos_textos(lugares) == ["alto", "meio"]
    assert edicao_video.lugares_dos_textos({"lugares": ["alto_direita"]}) == []
    assert "o canto de cima à direita do vídeo (de uns 62% a 95% da largura" in edicao_video.prompt_dos_textos("Bolsa")
    # A coisa do criador no canto da esquerda tira a miniatura da esquerda, não a da direita.
    no_canto_da_esquerda = {"canto_ocupado": False, "por_cima": [(8.0, 30.0, 10.0, 20.0)]}
    assert edicao_video.miniatura_no_video(no_canto_da_esquerda, edicao_video.MINIATURA_A_ESQUERDA) == 0
    assert edicao_video.miniatura_no_video(no_canto_da_esquerda) == edicao_video.LARGURA_DA_MINIATURA
    # O canto ocupado que a IA disse olhando o da direita não vale para a esquerda (e vice-versa).
    ocupado = {"canto_ocupado": True, "por_cima": []}
    assert edicao_video.miniatura_no_video(ocupado) == 0
    assert edicao_video.miniatura_no_video(ocupado, edicao_video.MINIATURA_A_ESQUERDA) == (
        edicao_video.LARGURA_DA_MINIATURA)
    ocupado["lado_olhado"] = edicao_video.MINIATURA_A_ESQUERDA
    assert edicao_video.miniatura_no_video(ocupado, edicao_video.MINIATURA_A_ESQUERDA) == 0
    assert edicao_video.miniatura_no_video(ocupado, edicao_video.SEM_MINIATURA) == 0


def test_textos_da_tela_olham_o_canto_do_lado_da_miniatura(monkeypatch):
    pedidos = []
    monkeypatch.setattr(edicao_video, "_resposta_da_ia", lambda video, prompt: pedidos.append(prompt) or {
        "nome": "Bolsa", "canto_ocupado": True, "por_cima_no_alto": []})
    monkeypatch.setattr(edicao_video, "_revisar_ortografia", lambda textos: textos)
    textos = edicao_video.textos_da_tela("v.mp4", "Bolsa", edicao_video.MINIATURA_A_ESQUERDA)
    assert textos["lado_olhado"] == edicao_video.MINIATURA_A_ESQUERDA
    # A 2ª pergunta, só do canto, é a do canto da esquerda.
    assert "canto de cima à esquerda" in pedidos[0] and "Olhe só o canto de cima à esquerda" in pedidos[1]
    # Sem a miniatura, nenhuma 2ª pergunta.
    pedidos.clear()
    textos = edicao_video.textos_da_tela("v.mp4", "Bolsa", edicao_video.SEM_MINIATURA)
    assert len(pedidos) == 1 and "lado_olhado" not in textos


def test_o_que_vai_ao_ar_segue_os_itens_do_painel(monkeypatch, tmp_path):
    # P192 1: os itens que o Rafael escolhe no painel valem para os próximos vídeos que vão ao ar, e o
    # jeito do registro diz o que mudou.
    import registro_processos as rp
    fala = [(0.5, 2.0, "Olha só essa bolsa")]
    lados = []
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, lado="direita": lados.append(lado) or {
        "nome": "Bolsa", "vantagem": "Leve", "chamada": "Toque aqui", "lugar": "alto", "legendas": fala})
    recebidos = []

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
                 lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False):
        recebidos.append({"miniatura": miniatura, "legendas": list(legendas), "escolhas": escolhas})
        return "", {"textos": [nome], "legendas": len(legendas)}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    destino = str(tmp_path / "r.mp4")
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DAS_ESCOLHAS: {
        "miniatura": "sem", "legenda": False, "setinhas": False, "moldura": False, "cor": "azul"}})
    _motivo, como, _detalhe = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")
    assert lados == ["sem"] and recebidos[-1]["miniatura"] == 0 and recebidos[-1]["legendas"] == []
    assert recebidos[-1]["escolhas"]["cor"] == "azul" and not recebidos[-1]["escolhas"]["setinhas"]
    assert como == (edicao_video.COM_LEGENDAS + edicao_video.SEM_A_MINIATURA_PELO_PAINEL + edicao_video.SEM_AS_SETINHAS
                    + edicao_video.SEM_A_MOLDURA_DO_CARTAO)
    assert edicao_video.SEM_A_MINIATURA in como
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DAS_LEGENDAS, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == ("sem as legendas", edicao_video.LEGENDAS_DESLIGADAS)
    # Sem a miniatura pelo painel, o canto dela não vai ao registro como "de fora".
    assert rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_CANTO, "2000-01-01 00:00:00") == []
    # À esquerda, com a cor do produto na moldura (a mãozinha é sempre amarela, P231 1).
    db.salvar_config("shopee_video", {edicao_video.CHAVE_DAS_ESCOLHAS: {"miniatura": "esquerda", "cor": "produto"}})
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, lado="direita": lados.append(lado) or {
        "nome": "Bolsa", "lugar": "alto", "legendas": fala, "cor": "verde"})
    _motivo, como, _detalhe = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa")
    assert lados[-1] == "esquerda" and recebidos[-1]["miniatura"] == edicao_video.LARGURA_DA_MINIATURA
    assert recebidos[-1]["legendas"] and edicao_video.COM_A_MINIATURA_A_ESQUERDA in como
    assert como == (edicao_video.COM_LEGENDAS + edicao_video.COM_A_MINIATURA_A_ESQUERDA
                    + ", moldura na cor do produto" + edicao_video.COM_AS_LEGENDAS_DA_FALA)


def test_o_editar_refaz_a_edicao_sem_a_ia_mudando_so_a_miniatura_e_a_legenda(monkeypatch, tmp_path):
    # Escolhas do Rafael (10/11, P191 1 e P192 1): o Editar ✏️ do rascunho refaz a edição com o que a IA já
    # disse (guardado pelo editar_para_postar), mudando só a miniatura e a legenda daquele vídeo.
    fala = [(0.5, 2.0, "Olha só essa bolsa")]
    _textos_da_tela(monkeypatch, {"nome": "Bolsa", "vantagem": "Leve", "chamada": "Toque aqui", "lugar": "alto",
                                  "legendas": fala, "cor": "azul", "por_cima": [(8.0, 30.0, 10.0, 20.0)]})
    recebidos = []

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
                 lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False):
        recebidos.append({"nome": nome, "lugar": lugar, "musica": musica, "capa": capa, "miniatura": miniatura,
                          "outras": list(outras_fotos), "legendas": [legenda[:3] for legenda in legendas],
                          "rotulo": rotulo_de_ia, "cor": cor, "escolhas": escolhas})
        return "", {"textos": [nome], "legendas": len(legendas)}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "musicas_de_fundo",
                        lambda video, quantas=1, **_: [("calma", "/m/musica_calma.m4a")])
    monkeypatch.setattr(edicao_video, "_capa_da_vez", lambda foto, frase, no_video=False, cor=None, segunda=None:
                        f"{frase}|{no_video}".encode())
    monkeypatch.setattr(edicao_video, "capa_ligada", lambda: True)
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_LETRAS)
    anotado = {}
    destino = str(tmp_path / "r.mp4")
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa", outras_fotos=[b"outra"], rotulo_de_ia=True,
                                    anotar=anotado)
    guardado = anotado["refazer"]
    # O que vai ao banco é JSON.
    import json
    guardado = json.loads(json.dumps(guardado))
    assert guardado["musica"] == "calma" and guardado["rotulo_de_ia"] and guardado["frase"]
    original = recebidos[-1]
    # Refazer sem mudar nada dá o mesmo vídeo: os mesmos textos, a mesma capa, a mesma música e a mesma miniatura.
    motivo, como = edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado, [b"outra"])
    assert motivo == "" and recebidos[-1]["musica"].endswith("musica_calma.m4a")
    assert {k: v for k, v in recebidos[-1].items() if k != "musica"} == {k: v for k, v in original.items() if k != "musica"}
    assert como.startswith(edicao_video.COM_LEGENDAS) and edicao_video.COM_AS_LEGENDAS_DA_FALA in como
    # À esquerda e sem a legenda: o que o criador pôs no canto da esquerda tira a miniatura (P81 e P97).
    motivo, como = edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado, [b"outra"],
                                                    edicao_video.MINIATURA_A_ESQUERDA, False)
    assert motivo == "" and recebidos[-1]["miniatura"] == 0 and recebidos[-1]["legendas"] == []
    assert recebidos[-1]["outras"] == [] and recebidos[-1]["escolhas"]["miniatura"] == "esquerda"
    assert not recebidos[-1]["escolhas"]["legenda"] and edicao_video.COM_AS_LEGENDAS_DA_FALA not in como
    # Sem a miniatura.
    edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado, [], edicao_video.SEM_MINIATURA, True)
    assert recebidos[-1]["miniatura"] == 0 and recebidos[-1]["legendas"] == [(0.5, 2.0, "Olha só essa bolsa")]


# --- Os textos da tela desviam do que o criador pôs por cima (P212 1) e a miniatura vai ao outro canto (P213 1) ---

# No vídeo da garrafinha (19:37 de 12/11), o criador tinha frases no alto no começo e no fim, e o nome e a chamada
# ficaram em cima delas: o lugar único da IA valia para os 3 textos.
FRASE_NO_COMECO = (10.0, 60.0, 12.0, 19.0, 0.0, 2.0)
FRASE_NO_FIM = (10.0, 60.0, 12.0, 19.0, 9.0, 12.0)
QUADRO_NO_FIM = (15.0, 60.0, 26.0, 37.0, 9.0, 12.0)


def test_os_textos_ficam_no_alto_e_o_que_cobriria_o_criador_na_hora_dele_nao_aparece():
    # Escolha do Rafael (13/11, P220 1): os 3 textos ficam sempre no mesmo lugar (no alto, ao lado da miniatura) e
    # nunca mudam de lugar; o que, na hora dele, cairia em cima do que o criador pôs por cima não aparece, e os
    # outros aparecem normalmente.
    textos = [("Garrafinha infantil", edicao_video.FUNDO_DOS_TEXTOS), ("Não vaza na mochila", edicao_video.FUNDO_DOS_TEXTOS),
              ("Garanta a sua aqui", edicao_video.FUNDO_DA_CHAMADA)]
    anotado = {}
    letreiros, postos = edicao_video._letreiros(textos, "alto", 12.0, edicao_video.MINIATURA_A_DIREITA, ["alto", "meio"],
                                                [FRASE_NO_COMECO, FRASE_NO_FIM, QUADRO_NO_FIM], anotado)
    # O nome (de 0,3 a 3,3 s) cruzaria a frase do começo no alto e a chamada (8,3 a 11,3 s), a do fim: os dois não
    # aparecem, e o meio, livre na lista, não é usado; a vantagem (4,3 a 7,3 s) fica no alto.
    assert postos == ["Não vaza na mochila"] and anotado == {"pelo_criador": 2, "pelo_produto": 0}
    x_do_alto, alto = edicao_video.LUGARES_DOS_TEXTOS["alto"][:2]
    assert [(inicio, x, y) for _imagem, inicio, _fim, x, y in letreiros] == [(4.3, x_do_alto, alto)]
    # A folga do tempo: a frase que some 0,2 s antes do texto aparecer ainda conta (a IA acerta o tempo só mais ou
    # menos); a que some 0,5 s antes, não.
    caixa = (68, 150, 400, 230)
    assert edicao_video._cobre_o_criador(caixa, 2.2, 5.0, [FRASE_NO_COMECO])
    assert not edicao_video._cobre_o_criador(caixa, 2.5, 5.0, [FRASE_NO_COMECO])
    # Sem nada do criador, ou só com o que veio sem o tempo (os rascunhos de antes), os 3 no alto.
    for por_cima in ((), [FRASE_NO_COMECO[:4]]):
        anotado = {}
        letreiros, postos = edicao_video._letreiros(textos, "alto", 12.0, lugares=["alto", "meio"], por_cima=por_cima,
                                                    anotar=anotado)
        assert len(postos) == 3 and {(x, y) for *_resto, x, y in letreiros} == {(x_do_alto, alto)} and anotado == {}
    # O alto fora da lista da IA (ocupado pelo produto ou por um rosto na maior parte do vídeo, P47) não põe nenhum,
    # mesmo com outro lugar livre.
    anotado = {}
    assert edicao_video._letreiros(textos, "alto", 12.0, lugares=["meio"], anotar=anotado) == ([], [])
    assert anotado == {"pelo_criador": 0, "pelo_produto": 3}
    assert edicao_video._letreiros(textos, "alto", 12.0, lugares=[]) == ([], [])


# No vídeo do celular de 13/11, a pessoa mexia o celular na mão: ele passava pelo alto na hora da vantagem. Os 3
# textos de um vídeo de 12 s entram de 0,3 a 3,3 s, de 4,3 a 7,3 s e de 8,3 a 11,3 s.
MOMENTOS_DO_CELULAR = [(0.3, 3.3, ["alto", "meio"]), (4.3, 7.3, ["esquerda"]), (8.3, 11.3, ["alto"])]


def test_o_texto_cujo_lugar_fixo_cobre_o_produto_na_hora_dele_nao_aparece():
    # Escolha do Rafael (13/11, P220 1): o texto que, na hora dele, cairia em cima do produto ou de um rosto não
    # aparece; os outros ficam no lugar de sempre, no tempo deles. A IA diz os lugares livres de cada momento.
    textos = [("Celular", edicao_video.FUNDO_DOS_TEXTOS), ("Tela grande", edicao_video.FUNDO_DOS_TEXTOS),
              ("Garanta o seu aqui", edicao_video.FUNDO_DA_CHAMADA)]
    x_do_alto, alto = edicao_video.LUGARES_DOS_TEXTOS["alto"][:2]
    anotado = {}
    letreiros, postos = edicao_video._letreiros(textos, "alto", 12.0, edicao_video.MINIATURA_A_DIREITA,
                                                ["esquerda", "alto"], (), anotado, MOMENTOS_DO_CELULAR)
    assert postos == ["Celular", "Garanta o seu aqui"] and anotado == {"pelo_criador": 0, "pelo_produto": 1}
    assert [(inicio, x, y) for _imagem, inicio, _fim, x, y in letreiros] == [(0.3, x_do_alto, alto),
                                                                           (8.3, x_do_alto, alto)]
    # O momento vale mais que a lista do vídeo todo: o alto ocupado na maior parte do vídeo, mas livre na hora do
    # nome e da chamada, deixa os dois entrarem.
    letreiros, postos = edicao_video._letreiros(textos, "alto", 12.0, lugares=[], nos_momentos=MOMENTOS_DO_CELULAR)
    assert postos == ["Celular", "Garanta o seu aqui"]
    # O texto sem momento que cruze o tempo dele fica com a lista do vídeo todo.
    so_o_nome = MOMENTOS_DO_CELULAR[:1]
    assert edicao_video._letreiros(textos, "alto", 12.0, lugares=["alto"], nos_momentos=so_o_nome)[1] == [
        "Celular", "Tela grande", "Garanta o seu aqui"]
    assert edicao_video._letreiros(textos, "alto", 12.0, lugares=["meio"], nos_momentos=so_o_nome)[1] == ["Celular"]
    # O momento que cruza o tempo do texto em parte também conta: livre só no que é livre nos dois.
    assert edicao_video._lugares_na_hora(3.0, 5.0, MOMENTOS_DO_CELULAR) == []
    assert edicao_video._lugares_na_hora(0.0, 0.2, MOMENTOS_DO_CELULAR) is None
    # Com a miniatura à esquerda, o alto é o da direita, ao lado dela, e a lista da IA é lida do mesmo lado.
    textos_da_ia = {"lugares_nos_momentos": [[0.3, 3.3, ["alto_esquerda"]], [4.3, 7.3, ["alto_direita"]],
                                             [8.3, 11.3, ["alto_direita", "meio"]]]}
    esquerda = edicao_video.MINIATURA_A_ESQUERDA
    letreiros, postos = edicao_video._letreiros(
        textos, "alto", 12.0, esquerda, nos_momentos=edicao_video.lugares_nos_momentos(textos_da_ia, esquerda))
    assert postos == ["Tela grande", "Garanta o seu aqui"]
    for imagem, _inicio, _fim, x, y in letreiros:
        assert x + _medidas(imagem)[0] == edicao_video.TELA[0] - x_do_alto and y == alto


def _momento(inicio, fim, texto, **mais):
    """Um texto do momento, como a IA o devolve (estilos_da_edicao.textos_da_normal)."""
    return dict({"inicio": inicio, "fim": fim, "texto": texto, "forte": ""}, **mais)


HISTORINHA = [_momento(0.5, 4.4, "Já chega com o estojo"), _momento(4.4, 7.0, "Cada lápis no seu elástico"),
              _momento(7.0, 9.6, "Aqui vai a garrafinha"), _momento(9.6, 14.0, "E ainda fica levinha"),
              _momento(14.0, 14.9, "Partiu aula"), _momento(15.0, 20.0, "Hoje ela é a minha de todo dia")]


def test_os_textos_do_momento_vao_nos_vaos_dos_outros():
    # O jeito do vídeo que o Rafael preferiu em 25/12/2026: um texto curto na hora de cada coisa, um de cada vez na tela.
    def vaos(momentos, ocupados):
        return [(m["texto"], m["inicio"], m["fim"]) for m in edicao_video.momentos_nos_vaos(momentos, ocupados, 20.0)]
    chamada = [(11.0, 14.0)]
    assert vaos(HISTORINHA, chamada) == [
        ("Já chega com o estojo", 0.5, 3.7), ("Cada lápis no seu elástico", 4.4, 6.75), ("Aqui vai a garrafinha", 7.0, 9.35),
        ("Hoje ela é a minha de todo dia", 15.0, 18.2)]
    # Com a frase do começo no vídeo, o 1º espera ela sair; o que passa pela chamada fica do lado em que sobra mais dele.
    assert vaos([_momento(0.5, 6.0, "Um")], [(0.3, 3.3)]) == [("Um", 3.55, 6.0)]
    assert vaos([_momento(8.0, 13.0, "Um"), _momento(13.0, 18.0, "Dois")], chamada) == [("Um", 8.0, 10.75), ("Dois", 14.25, 17.45)]
    assert vaos([], chamada) == vaos(None, ()) == []
    # O que a chamada deixa com 1,4 s só fica quando dá para ler nesse tempo (o kit de gloss de 27/12/2026).
    assert vaos([_momento(9.35, 13.0, "Esse marrom chegou cheio de marra")], chamada) == []
    assert vaos([_momento(9.35, 13.0, "O marrom veio com marra")], chamada) == [("O marrom veio com marra", 9.35, 10.75)]
    # O que já se sabe do lugar dele vai junto, e o que veio da IA não muda.
    veio = _momento(1.0, 9.0, "Um", livre=False)
    assert edicao_video.momentos_nos_vaos([veio], (), 20.0) == [_momento(1.0, 4.2, "Um", livre=False)] and veio["fim"] == 9.0


def test_a_letra_dos_textos_do_momento_e_a_mesma_no_video_inteiro_e_a_forte_vai_na_cor_do_produto():
    import io
    import numpy
    from PIL import Image
    curto = _momento(0, 3, "Já vem junto", forte="junto")
    comprido = _momento(3, 6, "Coloquei as correntes nos ganchinhos", forte="ganchinhos")
    # O maior tamanho em que o mais comprido cabe em duas linhas vale para todos.
    maior, menor = edicao_video.LETRA_DO_MOMENTO
    assert edicao_video.tamanho_dos_momentos([curto]) == maior
    tamanho = edicao_video.tamanho_dos_momentos([curto, comprido])
    assert menor <= tamanho < maior and edicao_video._linhas_do_momento(comprido["texto"], tamanho) == [
        "COLOQUEI AS CORRENTES", "NOS GANCHINHOS"]
    # O 2º tom do produto, claro; sem cor nele, a do produto; no produto sem cor, o amarelo.
    rosa = edicao_video.cor_do_momento({"cor": "azul", "cor_2": "pink"})
    assert rosa[0] == 255 and rosa[1] < 120 and 140 < rosa[2] < 200
    azul = edicao_video.cor_do_momento({"cor": "azul", "cor_2": "branco"})
    assert azul[2] == 255 and azul[0] < 120
    assert edicao_video.cor_do_momento({"cor": "preto", "cor_2": "cinza"}) == edicao_video.cor_do_momento({}) == edicao_video.COR_DA_FORTE
    # Só a palavra forte na cor, e o texto do lado da miniatura, nunca embaixo dela.
    imagem, x, y = edicao_video._momento_no_lugar(comprido, tamanho, rosa)
    pontos = numpy.asarray(Image.open(io.BytesIO(imagem)).convert("RGBA")).astype(int)
    rosados = (numpy.abs(pontos[..., :3] - numpy.array(rosa)).sum(axis=2) < 20) & (pontos[..., 3] > 250)
    metade = pontos.shape[0] // 2
    assert rosados[metade:].sum() > 500 and rosados[:metade - 6].sum() == 0
    largura = edicao_video._medidas_do_png(imagem)[0]
    esquerda_da_miniatura = edicao_video.TELA[0] - 234
    assert x >= 40 and x + largura <= esquerda_da_miniatura and y >= 130
    do_outro_lado = edicao_video._momento_no_lugar(comprido, tamanho, rosa, edicao_video.MINIATURA_A_ESQUERDA)[1]
    assert do_outro_lado + largura == edicao_video.TELA[0] - x
    # O comprido demais para a menor letra vai em três linhas.
    assert edicao_video.letreiro_do_momento(_momento(0, 3, "E ainda sobra um bom espaço para o carregador do notebook"), menor)


def test_o_texto_do_momento_que_cobriria_o_produto_nao_aparece():
    textos = [(None, edicao_video.VIDRO), (None, edicao_video.VIDRO), ("Garanta a sua", edicao_video.FUNDO_DA_CHAMADA)]
    momentos = [_momento(0.5, 3.0, "Já chega com o estojo", livre=True), _momento(3.0, 6.0, "Cada lápis no lugar", livre=False),
                _momento(6.0, 9.0, "E fica levinha")]
    anotado = {}
    letreiros, postos = edicao_video._letreiros(textos, "alto", 18.0, lugares=["alto"], anotar=anotado, momentos=momentos)
    assert postos == ["Já chega com o estojo", "E fica levinha", "Garanta a sua"] and anotado == {"pelo_criador": 0, "pelo_produto": 1}
    assert [(inicio, fim) for _imagem, inicio, fim, _x, _y in letreiros] == [(0.5, 2.75), (6.0, 9.0), (12.3, 15.3)]
    # Sem a conferência, vale a lista do vídeo todo; e o que o criador pôs por cima tira o texto da hora dele.
    assert edicao_video._letreiros(textos, "alto", 18.0, lugares=["meio"], momentos=momentos)[1] == ["Já chega com o estojo"]
    postos = edicao_video._letreiros(textos, "alto", 18.0, lugares=["alto"], por_cima=[(10.0, 60.0, 12.0, 19.0, 0.0, 2.0)],
                                     momentos=momentos)[1]
    assert postos == ["E fica levinha", "Garanta a sua"]


def test_o_alto_de_cada_texto_do_momento_e_conferido_na_mesma_pergunta(monkeypatch):
    import json
    vistos = []
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, *a, **k: 18.0)
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda video, inicio, fim, caixa: vistos.append((inicio, fim, caixa)) or b"f")
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pedido, imagens: json.dumps({"cobre": [False, False, True, False]}))
    textos = {"nome": "Mochila", "gancho": "Você leva tudo arrumado", "vantagem": "Vários bolsos", "chamada": "Toque aqui embaixo",
              "manchetes": "vidro", "lugares": ["alto_esquerda"],
              "lugares_nos_momentos": [[0.3, 3.3, ["alto_esquerda"]], [6.3, 9.3, ["alto_esquerda"]], [12.3, 15.3, ["alto_esquerda"]]],
              "momentos": [_momento(0.5, 3.0, "Já chega com o estojo"), _momento(3.0, 6.0, "Cada lápis no lugar")]}
    # A vantagem deu lugar à historinha: confere a frase do começo, a chamada e os dois textos do momento.
    assert edicao_video.partes_na_tela(textos) == ("Você leva tudo arrumado", None, "Toque aqui embaixo")
    conferidos, livres, discordou = edicao_video.conferir_o_alto("v.mp4", textos, na_cena=True)
    assert (conferidos, livres, discordou) == (4, 3, {"livre": 0, "ocupado": 0})
    assert [(inicio, fim) for inicio, fim, _caixa in vistos] == [(0.3, 3.3), (12.3, 15.3), (0.5, 2.75), (3.0, 6.0)]
    assert textos["momentos"] == [_momento(0.5, 2.75, "Já chega com o estojo", livre=False),
                                  _momento(3.0, 6.0, "Cada lápis no lugar", livre=True)]
    assert [m[:2] for m in textos["lugares_nos_momentos"]] == [[0.3, 3.3], [12.3, 15.3]]
    # Sem a resposta, os textos seguem com a lista do vídeo todo.
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pedido, imagens: "")
    textos["momentos"] = [_momento(0.5, 3.0, "Já chega com o estojo")]
    assert edicao_video.conferir_o_alto("v.mp4", textos, na_cena=True)[1] is None
    assert textos["momentos"] == [_momento(0.5, 3.0, "Já chega com o estojo")]


@pytest.mark.parametrize("estilo", ["", "normal", "zoeira"])
def test_no_video_sem_fala_a_edicao_normal_leva_a_historinha_no_lugar_da_vantagem(monkeypatch, tmp_path, estilo):
    # O modo assistente e o grupo dos amigos pedem o Normal pelo nome (estilos_da_edicao.estilo_da_vez), e o robô, sem nome nenhum:
    # até 27/12/2026, só o do robô ganhava a historinha. A Zoeira que não sai também vai com a edição normal, inteira.
    import estilos_da_edicao
    monkeypatch.setattr(estilos_da_edicao, "corpo", lambda *_a: ("a IA não respondeu", None))
    _versoes_de_mentira(monkeypatch)
    pedidos, editores = [], []
    monkeypatch.setattr(estilos_da_edicao, "textos_da_normal", lambda video, nome, duracao, textos, na_cena: pedidos.append(
        (nome, duracao, na_cena)) or [_momento(4.0, 7.0, "Já chega com o estojo")])
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda video, textos, lado, nome, **mais: (0, 0, {}))

    def editar_2(video, foto, destino, comeco="", meio="", fim="", *_args, momentos=(), **_opcoes):
        editores.append((comeco, meio, fim, [m["texto"] for m in momentos]))
        return "", {"textos": ["x"], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    textos = {"nome": "Mochila", "gancho": "Você leva tudo arrumado", "vantagem": "Vários bolsos", "chamada": "Toque aqui embaixo",
              "manchetes": "vidro", "lugar": "alto", "legendas": [], "falas": []}
    _textos_da_tela(monkeypatch, textos)
    monkeypatch.setattr(edicao_video.cena_da_frase, "LIGADA", False)
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Mochila Escolar", anotar=anotado, estilo=estilo)
    assert pedidos == [("Mochila Escolar", 12.0, False)]
    assert editores == [("Você leva tudo arrumado", None, "Toque aqui embaixo", ["Já chega com o estojo"])]
    # O Editar ✏️ refaz com os mesmos textos; com a miniatura do outro lado, sem o lugar que foi conferido só neste.
    guardado = anotado["refazer"]
    guardado["textos"]["momentos"] = [_momento(4.0, 7.0, "Já chega com o estojo", livre=False)]
    recebidos = []
    monkeypatch.setattr(edicao_video, "editar_2", lambda *_args, momentos=(), **_opcoes: recebidos.append(momentos) or (
        "", {"textos": ["x"], "legendas": 0}))
    edicao_video.refazer_para_postar("v.mp4", b"foto", str(tmp_path / "s.mp4"), guardado)
    edicao_video.refazer_para_postar("v.mp4", b"foto", str(tmp_path / "s.mp4"), guardado, lado=edicao_video.MINIATURA_A_ESQUERDA)
    assert recebidos == [[_momento(4.0, 7.0, "Já chega com o estojo", livre=False)], [_momento(4.0, 7.0, "Já chega com o estojo")]]
    # Com alguém falando, com texto do criador por cima ou sem a historinha, a vantagem fica no meio, como sempre.
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    for mais in ({"legendas": [(0.5, 2.0, "Olha essa mochila")]}, {"falas": [[0.5, 2.0]]},
                 {"por_cima": [(10.0, 60.0, 12.0, 19.0, 0.0, 2.0)]}):
        pedidos.clear()
        _textos_da_tela(monkeypatch, dict(textos, **mais))
        edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Mochila Escolar", estilo=estilo)
        assert pedidos == [] and editores[-1][1] == "Vários bolsos" and editores[-1][3] == [], mais

    def quebrado(*_args):
        raise RuntimeError("a IA caiu")
    monkeypatch.setattr(estilos_da_edicao, "textos_da_normal", quebrado)
    _textos_da_tela(monkeypatch, textos)
    assert edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Mochila Escolar", estilo=estilo)[0] == ""
    assert editores[-1][1] == "Vários bolsos"
    linhas = edicao_video.registro_processos.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DO_MOMENTO,
                                                       "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in linhas] == [(edicao_video.COM_OS_DO_MOMENTO, "1 texto(s)"),
                                              (edicao_video.SEM_OS_DO_MOMENTO, "erro (RuntimeError)")]


def test_a_ia_recebe_os_momentos_e_os_textos_ficam_sempre_no_alto(monkeypatch):
    # Escolha do Rafael (13/11, P220 1): a IA recebe os momentos dos nossos textos e diz os lugares livres do
    # produto e do rosto em cada um; os textos ficam sempre no alto (nunca vão a outro lugar), e só o que cairia em
    # cima do produto ou de um rosto na hora dele não aparece. O Editar ✏️ guarda os momentos.
    import api_gemini
    pedidos = []

    async def analisar(video, prompt, imagens=None):
        pedidos.append(prompt)
        return ('{"nome": "Copo Térmico", "vantagem": "Mantém gelado", "chamada": "Toque aqui embaixo", '
                '"gancho": "Ninguém acredita que fica gelado", "lugares": ["esquerda", "alto_esquerda"], '
                '"lugares_nos_momentos": [["meio"], ["alto_esquerda"], ["alto_esquerda", "direita"]]}')

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, *a, **k: 12.0)
    textos = edicao_video.textos_da_tela("v.mp4", "Copo Térmico Inox 500 ml")
    # Os momentos são os da frase do começo, da vantagem no meio (P442 1) e da chamada.
    assert "nestes momentos do vídeo" in pedidos[0] and "o 1º (a frase do começo) de 0,3 s a 3,3 s" in pedidos[0]
    assert "o 2º (a vantagem) de 4,3 s a 7,3 s" in pedidos[0] and "o 3º (a chamada) de 8,3 s a 11,3 s" in pedidos[0]
    assert textos["lugares_nos_momentos"] == [[0.3, 3.3, ["meio"]], [4.3, 7.3, ["alto_esquerda"]],
                                              [8.3, 11.3, ["alto_esquerda", "direita"]]]
    assert "lugares_nos_momentos" in edicao_video.TEXTOS_GUARDADOS
    guardado = edicao_video._textos_guardados(edicao_video.textos_para_guardar(textos))
    assert guardado["lugares_nos_momentos"] == textos["lugares_nos_momentos"]
    # O 1º lugar da lista do vídeo todo é a esquerda, mas os textos ficam no alto.
    assert edicao_video.lugar_dos_textos(textos) == "alto"
    caixa = edicao_video.FUNDO_DOS_TEXTOS
    comeco, meio, fim = edicao_video.partes_na_tela(textos)
    letreiros, postos = edicao_video._letreiros(
        [(comeco, caixa), (meio, caixa), (fim, edicao_video.FUNDO_DA_CHAMADA)],
        edicao_video.lugar_dos_textos(textos), 12.0, lugares=edicao_video.lugares_dos_textos(textos),
        nos_momentos=edicao_video.lugares_nos_momentos(textos))
    # No começo, o alto está ocupado pelo produto (só o meio livre), e a frase não entra; a vantagem e a chamada
    # ficam no alto.
    assert postos == ["Mantém gelado", "Toque aqui embaixo"]
    assert [(round(inicio, 1), round(fim, 1)) for _imagem, inicio, fim, _x, _y in letreiros] == [
        (4.3, 7.3), (8.3, 11.3)]


def test_a_frase_do_comeco_na_formula_so_na_vez_dela_e_a_de_hoje_fica_como_esta():
    # Escolha do Rafael (12/12, P390 1), pela aula 268 do curso 7: na vez da fórmula, a frase do começo é pedida com
    # "Achei na Shopee" ou "POV: você", sem preço nem promoção; na de hoje, o pedido fica como estava (P343 2).
    hoje = edicao_video.prompt_dos_textos("Mop giratório")
    formula = edicao_video.prompt_dos_textos("Mop giratório", formula=True)
    assert hoje == edicao_video.prompt_dos_textos("Mop giratório", formula=False)
    assert "curiosidade ou de emoção" in hoje and "Achei na Shopee" not in hoje
    assert "curiosidade ou de emoção" not in formula and "POV: você" in formula and "Achei na Shopee" in formula
    assert "baratinho" in formula and "sem preço, desconto, promoção" in formula
    assert formula.replace(edicao_video._GANCHO_NA_FORMULA, edicao_video._GANCHO_NO_PROMPT) == hoje
    # Os exemplos cabem no tamanho da frase.
    for exemplo in ("Achei na Shopee o mop que torce", "POV: você não torce mais pano", "Eu: cansei de torcer pano na mão"):
        assert exemplo in formula and len(exemplo) <= edicao_video.MAXIMO_DO_GANCHO
    # A fórmula pelo começo da frase, sem caixa nem acento; o resto fica fora dela.
    assert edicao_video.na_formula("Achei na Shopee o mop que torce")
    assert edicao_video.na_formula("achei na shopee: mop que torce") and edicao_video.na_formula("POV: Você não torce")
    assert edicao_video.na_formula("pov voce acorda descansada")
    assert edicao_video.na_formula("Eu: cansei de torcer pano") and not edicao_video.na_formula("Eu não torço mais pano")
    assert not edicao_video.na_formula("Um detalhe simples muda a faxina")
    assert not edicao_video.na_formula("Achei o mop na Shopee") and not edicao_video.na_formula("POV: o mop torce")
    assert not edicao_video.na_formula("")
    # Como a frase saiu: na fórmula só na vez dela; a de hoje com a frase; sem a frase, ou fora da fórmula na vez
    # dela, fora da medição.
    assert edicao_video.abertura_dos_textos({"gancho": "POV: você não torce mais pano"}, True) == "formula"
    assert edicao_video.abertura_dos_textos({"gancho": "Limpa tudo num instante"}, True) == ""
    assert edicao_video.abertura_dos_textos({"gancho": "Limpa tudo num instante"}, False) == "hoje"
    assert edicao_video.abertura_dos_textos({"gancho": ""}, True) == ""
    assert edicao_video.abertura_dos_textos({}, False) == ""


def test_a_frase_em_duas_falas_e_a_3a_formula_e_nenhuma_se_repete_no_video_seguinte(monkeypatch):
    # Decisão do Claude pela P449 1 (26/12/2026), da aula 78 do curso 26: "Eu: ..." e a resposta da Shopee, que é o produto.
    import json

    import api_gemini
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    achado, pov, eu = "Achei na Shopee o mop que torce", "POV: você não torce mais pano", "Eu: cansei de torcer pano na mão"
    assert [edicao_video.qual_formula(frase) for frase in (achado, pov, eu, "Limpa tudo num instante", "")] == [
        edicao_video.O_ACHADO, edicao_video.O_POV, edicao_video.AS_DUAS_FALAS, "", ""]
    # A resposta é do robô: a que a IA escreve junto sai.
    for junto in (eu + " / A Shopee:", eu + "\nShopee:", eu + ". a shopee :"):
        assert edicao_video._frase_limpa(junto) == eu
    assert edicao_video._frase_limpa("Todo mundo pergunta: Shopee:") == "Todo mundo pergunta: Shopee:"
    # O vídeo não abre com a fórmula do anterior dela quando há outra que serve; na vez da frase de hoje, não muda nada.
    opcoes = ["Achei na Shopee o mop perfeito", achado, pov, eu]

    def escolhida(formula=True, das=opcoes):
        return edicao_video._com_a_melhor_frase({"nome": "Mop"}, das, "Mop Giratório", formula)["gancho"]
    assert escolhida() == achado
    for abriu, vem in ((achado, pov), (pov, achado), (eu, achado)):
        edicao_video._anotar_a_abertura(None, True, edicao_video.COM_A_FORMULA, abriu)
        assert edicao_video.a_ultima_formula() == edicao_video.qual_formula(abriu) and escolhida() == vem
    edicao_video._anotar_a_abertura(None, True, edicao_video.COM_A_FORMULA, achado)
    assert escolhida(das=[achado]) == achado and escolhida(das=[achado, eu]) == eu
    # A que não apareceu no vídeo e a frase de hoje não contam.
    edicao_video._anotar_a_abertura(None, True, "", pov)
    edicao_video._anotar_a_abertura(None, False, edicao_video.FRASE_DE_HOJE, "Limpa tudo num instante")
    assert edicao_video.a_ultima_formula() == edicao_video.O_ACHADO
    # Quem lê de novo vê as duas falas e sabe que a resposta é o produto.
    pedidos = []

    async def ia(pedido, imagens=None):
        pedidos.append(pedido)
        return json.dumps({"ordem": [2, 1]})
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    assert edicao_video._lidas_de_novo([pov, eu], "Mop", "torce o pano") == [eu, pov]
    assert f"2. {eu} / A Shopee:" in pedidos[0] and "a resposta é o próprio produto" in pedidos[0]
    edicao_video._lidas_de_novo([pov, achado], "Mop", "torce o pano")
    assert "A Shopee:" not in pedidos[1]


def test_sem_nenhuma_opcao_que_sirva_a_ia_escreve_outras_e_a_frase_generica_nunca_vai(monkeypatch):
    # O exemplo do relógio de 27/12/2026 abriu com a frase da 1ª resposta, "Achado incrível que vai facilitar seu dia".
    anotados = []
    monkeypatch.setattr(edicao_video.registro_processos, "registrar",
                        lambda robo, processo, resultado, detalhe="", ok=True, **_: anotados.append((processo, resultado, detalhe)))
    ruins, boa = ["Relógio perfeito para você", "Chega de relógio que trava"], "Vejo quem ligou sem pegar o celular"

    def com(opcoes, outras, primeira="Achado incrível que vai facilitar seu dia"):
        pedidos = []

        def de_novo():
            pedidos.append(1)
            return outras
        textos = edicao_video._com_a_melhor_frase({"nome": "Relógio", "gancho": primeira}, opcoes, "Relógio Inteligente", de_novo=de_novo)
        return textos["gancho"], len(pedidos), anotados[-1][1:]
    assert com(ruins, [ruins[0], boa]) == (boa, 1, (edicao_video.UMA_DAS_OPCOES, "a 2ª"))
    assert com([boa], ruins) == (boa, 0, (edicao_video.UMA_DAS_OPCOES, "a 1ª"))
    # Sem nenhuma nas duas vezes: a da 1ª resposta fica, menos a que serve para qualquer produto.
    assert com(ruins, ruins)[:2] == ("", 1) and anotados[-1][1] == edicao_video.SEM_NENHUMA_FRASE
    assert com(ruins, [], "O despertador mora no meu pulso")[:2] == ("O despertador mora no meu pulso", 1)
    assert anotados[-1][1] == edicao_video.A_DA_PRIMEIRA_RESPOSTA


def test_a_frase_do_comeco_nunca_repete_a_primeira_fala(monkeypatch):
    # As malas de 31/12/2026: a IA não deu as opções, e a frase da 1ª resposta era a própria primeira fala, que a legenda disse de novo.
    anotados = []
    monkeypatch.setattr(edicao_video.registro_processos, "registrar",
                        lambda robo, processo, resultado, detalhe="", ok=True, **_: anotados.append((processo, resultado, detalhe)))
    falas = [(0.0, 2.0, "Vai viajar e quer praticidade?"), (2.0, 6.7, "Esse kit de malas de bordo é ideal para organizar seus pertences.")]
    repetida, vantagem = "Vai viajar e quer praticidade no voo?", "No tamanho padrão para viajar"

    def com(opcoes, vantagem=vantagem, legendas=falas, gancho=repetida):
        textos = {"nome": "Kit Malas de Bordo", "gancho": gancho, "vantagem": vantagem, "legendas": legendas}
        saiu = edicao_video._com_a_melhor_frase(textos, opcoes, "KIT MALA DE VIAGEM PARA BORDO 10 KG")
        return saiu["gancho"], saiu["vantagem"], anotados[-1][1]
    assert com([]) == (vantagem, "", edicao_video.A_VANTAGEM_NO_LUGAR)
    # Também a opção da IA que diz o mesmo; a que diz outra coisa vai, e a vantagem fica no lugar dela.
    assert com([repetida, "Cabe embaixo do banco do avião"]) == ("Cabe embaixo do banco do avião", vantagem, edicao_video.UMA_DAS_OPCOES)
    assert com([repetida]) == (vantagem, "", edicao_video.A_VANTAGEM_NO_LUGAR) and anotados[-1][2] == edicao_video.REPETE_A_FALA
    # Sem uma vantagem que sirva, a frase fica. Sem fala no começo, ou com outra fala, nada muda.
    assert com([], vantagem="")[0] == repetida and com([], vantagem="Mala perfeita para você")[0] == repetida
    for legendas in (None, [], [(3.0, 5.0, falas[0][2])], [(0.0, 2.0, "Olha o que chegou aqui em casa")]):
        assert com([], legendas=legendas) == (repetida, vantagem, edicao_video.A_DA_PRIMEIRA_RESPOSTA)
    # Falar do mesmo produto não é repetir a fala.
    assert not edicao_video.repete_a_fala("Achei as malas que cabem no avião", [(0.0, 4.0, "Essas malas de bordo cabem em tudo")])


@pytest.mark.parametrize("escrita, certa", [
    ("Garanta o seu toque aqui embaixo", "Garanta o seu! Toque aqui"), ("Leve a sua clique no produto", "Leve a sua! Clique no produto"),
    ("Toque aqui embaixo garanta o seu", "Toque aqui embaixo!"), ("Garanta o seu aqui embaixo", "Garanta o seu aqui embaixo"),
    ("Dê o seu toque no look", "Dê o seu toque no look"), ("Toque no produto e garanta", "Toque no produto e garanta")])
def test_a_chamada_com_duas_frases_coladas_ganha_a_pontuacao(escrita, certa):
    # O exemplo do relógio de 27/12/2026: "GARANTA O SEU TOQUE AQUI EMBAIXO" parece que a pessoa garante um toque.
    assert edicao_video._vantagem_e_chamada({"chamada": escrita}, {})["chamada"] == certa


def test_sem_a_cena_a_resposta_da_shopee_vai_na_ultima_linha_do_vidro(monkeypatch):
    textos = {"gancho": "Eu: não sei onde guardar as cobertas", "nome": "Baú", "vantagem": "", "chamada": "Toque aqui",
              edicao_video.CHAVE_DAS_MANCHETES: edicao_video.MANCHETES_NO_VIDRO}
    comeco = edicao_video.partes_na_tela(textos)[0]
    assert comeco == "Eu: não sei onde guardar as cobertas\nA Shopee:"
    assert edicao_video.partes_na_tela(dict(textos, gancho="Cabe a coberta inteira"))[0] == "Cabe a coberta inteira"
    # Os rascunhos de antes, na caixa, ficam como saíram.
    assert "\n" not in edicao_video.partes_na_tela({"gancho": textos["gancho"], "chamada": ""})[0]
    from PIL import ImageDraw
    escritas, escrever = [], ImageDraw.ImageDraw.text

    def text(self, xy, texto, *resto, **como):
        escritas.append(texto)
        return escrever(self, xy, texto, *resto, **como)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", text)
    _imagem, _x, _y = edicao_video._letreiro_no_lugar(comeco, edicao_video.VIDRO, "alto")
    assert escritas == ["Eu: não sei onde", "guardar as cobertas", "A Shopee:"]
    # A caixa que a IA confere no alto é a do texto com a resposta, e acaba onde a miniatura acaba, com a folga.
    assert edicao_video.caixas_do_alto(textos)[0][3] <= 350
    # A frase que precisa de todas as linhas vai sem ela.
    escritas.clear()
    edicao_video.manchete_no_vidro("Eu: nunca acho nada nesta gaveta tão bagunçada\nA Shopee:", 330, 3)
    assert len(escritas) == 3 and "A Shopee:" not in escritas


def test_a_vez_da_formula_anda_e_o_rascunho_anota_so_a_frase_que_apareceu(bm, monkeypatch, tmp_path):
    # P390 1: um vídeo da medição na fórmula, o seguinte na de hoje; a vez só anda no vídeo que pede os textos, a da
    # fórmula que a IA não segue volta, e o vídeo fora da medição (o grupo dos amigos, o de IA, os exemplos) não mexe na
    # vez nem anota nada. A frase que não aparece no vídeo também fica de fora da medição.
    _versoes_de_mentira(monkeypatch)
    pedidos, respostas = [], []

    def textos_da_tela(video, nome, *_, formula=None, **__):
        pedidos.append(formula)
        dados = {"nome": "Mop giratório", "vantagem": "Torce sem molhar", "gancho": respostas.pop(0),
                 "chamada": "Toque no produto aqui embaixo", "falas": [], "lugar": "alto"}
        if formula is not None:
            dados["abertura"] = edicao_video.abertura_dos_textos(dados, formula)
        return dados
    monkeypatch.setattr(edicao_video, "textos_da_tela", textos_da_tela)
    destino = str(tmp_path / "rascunho.mp4")

    def editar(gancho, **opcoes):
        respostas.append(gancho)
        anotar = {}
        edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Mop", anotar=anotar, **opcoes)
        return pedidos[-1], anotar.get("abertura")
    assert editar("Achei na Shopee o mop que torce", medir_a_abertura=True) == (True, "formula")
    assert editar("Um detalhe simples muda a faxina", medir_a_abertura=True) == (False, "hoje")
    # Na vez da fórmula, a IA escreveu fora dela: fora da medição, e a vez da fórmula volta.
    assert editar("Limpa tudo num instante", medir_a_abertura=True) == (True, "")
    assert editar("POV: você não torce mais pano", medir_a_abertura=True) == (True, "formula")
    # Fora da medição: sem a vez e sem a anotação; a vez seguinte continua a de hoje.
    assert editar("Achei na Shopee o mop que torce") == (None, None)
    assert editar("Achei o mop", medir_a_abertura=True, frase="Achei o mop") == (None, None)       # a que o Claude escolheu
    assert edicao_video.tirar_a_vez_da_formula() == edicao_video.FRASE_DE_HOJE
    # A frase que não aparece no vídeo (cobriria o produto, um rosto ou o que o criador pôs por cima) fica de fora.
    monkeypatch.setattr(edicao_video, "_letreiros", lambda *a, **k: ([], []))
    assert editar("Achei na Shopee o mop que torce", medir_a_abertura=True) == (True, "")
    assert edicao_video.tirar_a_vez_da_formula() == edicao_video.COM_A_FORMULA
    # O do grupo dos amigos abre com a fórmula em metade das vezes, por sorteio, fora da medição e sem mexer na vez (27/12/2026).
    for sorte, formula in ((0.4, True), (0.6, False)):
        monkeypatch.setattr(edicao_video.random, "random", lambda sorte=sorte: sorte)
        assert editar("Achei na Shopee o mop que torce", sortear_a_abertura=True) == (formula, None)
    assert edicao_video.tirar_a_vez_da_formula() == edicao_video.FRASE_DE_HOJE


def test_a_edicao_diz_quando_ha_algo_para_ler_na_tela():
    # A gaveta do grupo dos amigos só guarda o vídeo com texto do começo ao fim (gaveta_dos_amigos.por_que_nao_serve).
    plano = {"textos": [{"linhas": [{"palavras": [{"t": 2.0}, {"t": 1.5}]}, {"palavras": [{"t": 2.4}]}], "fim": 4.004},
                        {"linhas": [], "fim": 9.0}]}
    assert edicao_video._tempos_na_tela(plano, {"na_tela": [(8.0, 11.0), (0.3, 1.2)]}) == [[0.3, 1.2], [1.5, 4.0], [8.0, 11.0]]
    assert edicao_video._tempos_na_tela(None, {}) == [] == edicao_video._tempos_na_tela({}, None)


def test_os_textos_com_a_palavra_que_todo_mundo_conhece_e_o_que_importa_a_quem_compra():
    # Curso 25, aula 318 (decisão pela P449 1, 23/12): as mesmas regras nas duas metades da frase do começo (a P390 1
    # compara as fórmulas, e não o jeito de escrever), no exemplo com as versões e na narração por voz de IA.
    import narracao_shopee_video as narracao
    regra = edicao_video._JEITO_NO_PROMPT
    pedidos = [edicao_video.prompt_dos_textos("Mop giratório", formula=formula) for formula in (False, True)]
    for pedido in pedidos + [edicao_video.prompt_das_versoes("Mop giratório")]:
        assert pedido.count(regra) == 1
        # Antes das regras da Shopee Vídeo (sem marca, sem prometer o que o vídeo não mostra), que valem para tudo.
        assert pedido.index(regra) < pedido.index("Regras da Shopee Vídeo")
    for trecho in ("que todo mundo conhece", "em voz alta", "antes que acabe"):
        assert trecho in regra
    # As fórmulas ficam fora da regra comum, ou a metade de hoje copiaria o exemplo delas.
    assert "Achei na Shopee" not in regra and "POV" not in regra
    assert "que todo mundo conhece" in narracao.PROMPT_DO_ROTEIRO


def test_cada_video_recebe_so_alguns_jeitos_da_frase_do_comeco_sorteados():
    # Com os seis no mesmo pedido, a IA passa do tamanho; e, com os mesmos três sempre, um vídeo abre como o outro (28/12/2026).
    pedidos = {edicao_video._frases_de_hoje() for _ in range(60)}
    quantos = [sum(jeito in pedido for jeito in edicao_video.JEITOS_DA_FRASE_DE_HOJE) for pedido in pedidos]
    assert set(quantos) == {edicao_video.JEITOS_POR_VIDEO} and len(pedidos) > 10
    assert all(pedido.startswith("de curiosidade ou de emoção") and not pedido.endswith(".") for pedido in pedidos)
    assert all(any(jeito in pedido for pedido in pedidos) for jeito in edicao_video.JEITOS_DA_FRASE_DE_HOJE)
    # Os exemplos seguem as regras que o servidor confere, ou a IA aprenderia a frase que ele recusa.
    exemplos = {"Mop Giratório com Balde": ["Pare de torcer o pano na mão", "Ama casa limpa, mas odeia torcer o pano?",
                                            "Espera aí... um rodo que torce sozinho?"],
                "Organizador de Gaveta": ["Sua gaveta não fecha? Olha isso"], "Varal Retrátil": ["Espera aí... um varal que some?"],
                "Aspirador de Mesa USB": ["É tipo um aspirador, só que pro teclado"],
                "Centrífuga para Salada": ["É tipo um secador, só que de salada"],
                "Mochila Escolar": ["Antes de comprar mochila, olha os bolsos"],
                "Panela Antiaderente": ["Antes de comprar panela, olha essa tampa"],
                "Tira Pelos": ["Se você tem cachorro, precisa ver isso"]}
    todos = edicao_video._FRASES_DE_HOJE + "".join(edicao_video.JEITOS_DA_FRASE_DE_HOJE)
    for nome, frases in exemplos.items():
        for frase in frases:
            assert f'"{frase}"' in todos and len(frase) <= edicao_video.TAMANHO_PEDIDO, frase
            assert edicao_video.por_que_a_frase_do_comeco_nao_serve(frase, nome) == "", frase


def test_a_frase_do_comeco_sai_da_pergunta_so_dela_e_o_servidor_confere_cada_opcao(monkeypatch):
    # Amostras de 23/12: pedida junto com os outros campos, a frase saía "Achei na Shopee o chinelo perfeito" ou "Achei
    # na Shopee a serra mármore". Agora sai dos fatos do vídeo, e a que serve para qualquer produto não entra.
    import json

    import api_gemini
    import registro_processos as rp
    pedidos, respostas = [], []
    video = {"mostra": "a mão empurra o fundo e o gelo solta inteiro", "dor": "o gelo gruda na forma", "marcas": ["Tal"],
             "nome": "Forma de Gelo", "vantagem": "Solta fácil", "capa": "Forma de gelo com tampa", "chamada": "Veja aqui",
             "gancho": "Achei na Shopee a forma que solta"}

    async def analisar(arquivo, prompt, imagens=None):
        return json.dumps(video)

    async def texto(prompt, imagens=None):
        pedidos.append(prompt)
        # Os quadros do vídeo vão junto, na ordem: sem eles, a IA inventava o que não se vê ("não pinica").
        assert not respostas or imagens == [(b"quadro 1", "image/jpeg"), (b"quadro 2", "image/jpeg")]
        return respostas.pop(0) if respostas else None

    def quadros(arquivo, pasta, quantos=4, largura=360):
        for numero in (2, 1):
            with open(os.path.join(pasta, f"quadro_{numero}.jpg"), "wb") as saida:
                saida.write(f"quadro {numero}".encode())
        return 2

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", texto)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda arquivo, timeout=30: 10.0)
    monkeypatch.setattr(edicao_video.videos, "quadros", quadros)

    def frase(formula, *opcoes):
        pedidos.clear()
        respostas[:] = [json.dumps({"frases": list(opcoes)})]
        return edicao_video.textos_da_tela("v.mp4", "Forma de Gelo Tal 8 un", edicao_video.SEM_MINIATURA,
                                           formula=formula)["gancho"]

    assert frase(True, "Achei na Shopee a forma perfeita", "Achei na Shopee a forma de gelo", "O gelo solta fácil",
                 "Achei na Shopee a forma que solta o gelo inteiro", "Achei na Shopee a forma da Tal que solta",
                 "Achei na Shopee gelo com desconto", "POV: você solta o gelo inteiro") == "POV: você solta o gelo inteiro"
    # A pergunta leva os fatos e o nome sem a marca, e pede as fórmulas só na vez delas.
    assert "a mão empurra o fundo" in pedidos[0] and "o gelo gruda na forma" in pedidos[0] and "Tal" not in pedidos[0]
    assert "Achei na Shopee" in pedidos[0] and "Quem mora de aluguel" not in pedidos[0]
    assert frase(False, "Achei na Shopee a forma que solta", "Olha como o gelo sai fácil.") == "Olha como o gelo sai fácil"
    assert "Achei na Shopee" not in pedidos[0] and "curiosidade ou de emoção" in pedidos[0]
    # Sem a fórmula, a frase também pode dizer para quem é o produto, quando ele é de um grupo certo de pessoas.
    assert "Quem mora de aluguel precisa disso" in pedidos[0]
    assert frase(False, "Quem faz festa em casa precisa disso", "O gelo sai fácil") == "Quem faz festa em casa precisa disso"
    # Nenhuma opção serve, ou a IA não responde, nem na 2ª vez: fica a da 1ª resposta, menos a que serve para qualquer produto.
    assert frase(True, "Achei na Shopee a forma top") == video["gancho"]
    assert sum("3 primeiros segundos" in pedido for pedido in pedidos) == 2
    respostas[:] = ["sem json"]
    assert edicao_video.textos_da_tela("v.mp4", "Forma", edicao_video.SEM_MINIATURA)["gancho"] == video["gancho"]
    video["gancho"] = "Achei na Shopee a forma ideal"
    assert frase(True, "Achei na Shopee a forma top") == ""
    linhas = [(l[2], l[3], l[5]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == edicao_video.PROCESSO_DA_MELHOR_FRASE]
    assert sorted(linhas) == [
        ("a da 1ª resposta", "a IA não deu as opções", 1), ("a da 1ª resposta", "serve para qualquer produto", 1),
        ("nenhuma: o nome no lugar", "serve para qualquer produto", 1),
        ("uma das opções", "a 1ª", 1), ("uma das opções", "a 2ª", 1), ("uma das opções", "a 7ª", 1)]
    # Os outros jeitos dessa metade: cada vídeo recebe três, sorteados (28/12/2026).
    def sorteia(*trechos):
        monkeypatch.setattr(edicao_video.random, "sample", lambda jeitos, quantos: [
            next(jeito for jeito in jeitos if trecho in jeito) for trecho in trechos])

    sorteia("Pare de", "Olha isso", "mas odeia")
    # A que manda parar com o incômodo (o livrinho dos ganchos da aula 101 do curso 26) também só entra na metade sem a fórmula.
    assert frase(False, "Pare de bater a forma na pia", "O gelo sai fácil") == "Pare de bater a forma na pia"
    assert "Pare de torcer o pano na mão" in pedidos[0]
    # E a pergunta a quem vive o incômodo, com o convite para olhar, que na cena vai grande, embaixo dela.
    assert frase(False, "Seu gelo nunca sai da forma? Olha isso", "O gelo sai fácil") == "Seu gelo nunca sai da forma? Olha isso"
    assert "Sua gaveta não fecha? Olha isso" in pedidos[0]
    assert edicao_video.cena_da_frase.partes_da_frase("Seu gelo nunca sai da forma? Olha isso") == {
        "cima": "", "linhas": ["Seu gelo nunca", "sai da forma?"], "forte": "Olha isso"}
    # E a que junta o que a pessoa ama com o trabalho que ela odeia (aula 6 do curso 32), partida na vírgula, com o trabalho em dourado.
    assert frase(False, "Ama gelo, mas odeia bater a forma?", "O gelo sai fácil") == "Ama gelo, mas odeia bater a forma?"
    assert "Ama coco fresco, mas odeia tirar a polpa?" in pedidos[0]
    assert edicao_video.cena_da_frase.partes_da_frase("Ama batata frita, mas odeia limpar o fogão?") == {
        "cima": "", "linhas": ["Ama batata frita,", "mas odeia"], "forte": "limpar o fogão?"}
    # O espanto, a comparação e a de quem vai comprar (a aula 1 do curso 35), também inteiras na cena.
    sorteia("Espera aí", "só que", "Antes de comprar")
    novas = {"Espera aí... uma forma que solta o gelo?": (["Espera aí...", "uma forma que"], "solta o gelo?"),
             "É tipo um saca-rolha, só que de gelo": (["É tipo um saca-rolha,"], "só que de gelo"),
             "Antes de comprar forma, olha esse fundo": (["Antes de comprar forma,"], "olha esse fundo")}
    for opcao, (linhas_dela, forte) in novas.items():
        assert frase(False, opcao, "O gelo sai fácil") == opcao
        assert edicao_video.cena_da_frase.partes_da_frase(opcao) == {"cima": "", "linhas": linhas_dela, "forte": forte}
    assert "Espera aí... um rodo que torce sozinho?" in pedidos[0] and "Pare de" not in pedidos[0]
    frase(True, "POV: você solta o gelo inteiro")
    assert not any(jeito in pedidos[0] for jeito in ("Pare de", "Olha isso", "mas odeia", "Espera aí", "É tipo", "Antes de comprar"))
    # Sem os fatos, a pergunta nem sai.
    pedidos.clear()
    assert edicao_video.opcoes_da_frase_do_comeco("Forma", {"dor": "gruda"}) == [] and not pedidos
    # A frase que o Claude escolheu vai como ele a escreveu, sem as duas perguntas da frase e fora da medição.
    textos = edicao_video.textos_da_tela("v.mp4", "Forma", edicao_video.SEM_MINIATURA, frase="Achei a forma que solta o gelo.")
    assert textos["gancho"] == "Achei a forma que solta o gelo" and "abertura" not in textos
    assert not any("As frases:" in pedido or "3 primeiros segundos" in pedido for pedido in pedidos)


def test_as_frases_do_comeco_sao_lidas_de_novo_por_quem_assiste(monkeypatch):
    # 26/12/2026: um tênis abriu com "POV: você esqueceu que o dia tem dez horas", que segue todas as regras e não quer dizer nada.
    import json

    import api_gemini
    import registro_processos as rp
    sem_sentido, boa, outra = "você esqueceu que o dia tem dez horas", "Já sei com que tênis eu vou", "Fui de tênis novo e perguntaram"
    respostas, pedidos = [], []

    async def ia(pedido, imagens=None):
        pedidos.append((pedido, bool(imagens)))
        return respostas.pop(0)
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(edicao_video, "_quadros_para_a_ia", lambda video: [(b"1", "image/jpeg")])

    def opcoes(ordem, *frases):
        respostas[:] = [json.dumps({"frases": list(frases or (sem_sentido, boa, outra))}), ordem]
        return edicao_video.opcoes_da_frase_do_comeco("Tênis Casual", {"mostra": "mostra um tênis com detalhe rosa"})
    assert opcoes('{"ordem": [3, 2, 3, 9, true, "1"]}') == [outra, boa]
    # Ela lê só as frases, com o que o vídeo mostra, sem os quadros.
    assert pedidos[1][0].count("mostra um tênis com detalhe rosa") == 1 and f"1. {sem_sentido}\n2. {boa}" in pedidos[1][0]
    assert [com_quadros for _pedido, com_quadros in pedidos] == [True, False]
    for sem_resposta in ("sem json", '{"ordem": []}', None):
        assert opcoes(sem_resposta) == [sem_sentido, boa, outra]                # como vieram
    assert opcoes("nem pergunta", boa) == [boa] and respostas == ["nem pergunta"]
    linhas = [(l[2], l[3], l[5]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == edicao_video.PROCESSO_DE_QUEM_LE]
    assert sorted(linhas) == [("lidas de novo", "2 de 3 ficam", 1), ("sem resposta", "", 3)]


def test_por_que_uma_opcao_da_frase_do_comeco_nao_serve():
    porque = edicao_video.por_que_a_frase_do_comeco_nao_serve
    nome = "Serra Mármore Corta Piso"
    assert porque("Achei na Shopee a serra mármore", nome, True) == "só diz o nome do produto"
    assert porque("Achei na Shopee essa serra", nome, True) == "só diz o nome do produto"
    # O que a imagem já mostra não prende ninguém: o nome com um adjetivo, ou a frase que começa pelo produto.
    assert porque("Achei na Shopee a serra bonita", nome, True) == "só descreve o produto"
    assert porque("POV: você comprou serra bonita", nome, True) == "só descreve o produto"
    assert porque("Serra azul com cabo e proteção", nome) == "só descreve o produto"
    for boa in ("Achei na Shopee a serra sem pó", "Achei na Shopee a serra que não trava",
                "POV: você troca o piso sem quebradeira"):
        assert porque(boa, nome, True) == "", boa
    assert porque("Troquei o piso sem quebradeira", nome) == ""
    assert porque("Potência de verdade", nome) == porque("A serra incrível", nome) == "serve para qualquer produto"
    assert porque("Troquei tudo com desconto", nome) == "fala de preço, desconto ou pressa"
    assert porque("Reformei a casa inteira sem quebradeira nem poeira", nome) == "longa demais"
    assert porque("Troquei o piso sem pó", nome, True) == "fora da fórmula"
    assert porque("POV: você troca o piso sem pó", nome) == "na fórmula, fora da vez"
    assert porque("A Tal troca o piso sem pó", nome, marcas=[["tal"]]) == "com o nome de uma marca"
    assert porque(" !? ", nome) == "sem frase"
    # Amostras de 23/12: a marca que virou nome da coisa, também quando a IA não a dá como marca, e o achado que não é o
    # produto (uma forma de gelo com "Achei na Shopee a comidinha pronta em minutos").
    assert porque("Achei na Shopee a maquita que não trava", nome, True) == "com o nome de uma marca"
    assert porque("Achei na Shopee a obra pronta em minutos", nome, True) == "sem dizer o que é o produto"
    assert porque("POV: você faz cachos com o babyliss", "Modelador de Cachos", True) == "com o nome de uma marca"
    # "Relógio igualzinho ao caro na Shopee" (amostra de 23/12): a cópia de outro produto é contrafeito para a Shopee.
    for copia in ("Relógio igualzinho ao caro na Shopee", "Parece bolsa idêntica à de grife", "Imita o famoso e dura",
                  "Réplica que ninguém percebe"):
        assert porque(copia, "Relógio Digital") == "parece cópia de outro produto", copia
    assert porque("Igual à comida da minha vó", "Panela") == ""
    assert edicao_video.tem_marca("Chinelo Havaianas", []) and not edicao_video.tem_marca("Chinelo macio", None)
    sem_as_marcas = edicao_video._sem_marca_nos_textos({"nome": "Chinelo Havaianas", "gancho": "O Crocs do verão"}, None)
    assert sem_as_marcas == {"nome": "Chinelo", "gancho": ""}


def test_a_frase_longa_do_comeco_vai_em_tres_linhas_sem_passar_do_pe_da_miniatura():
    # Amostras de 23/12: em 36 letras, a IA só conseguia as frases que descrevem o produto; as que se falam de verdade
    # têm de 38 a 46. A curta e a vantagem ficam como estavam, em até 2 linhas.
    longa, curta = "Achei na Shopee a árvore que cabe na mesinha", "O fim do calor nas pernas"
    assert len(curta) <= edicao_video.MAXIMO_EM_DUAS_LINHAS < len(longa) <= edicao_video.MAXIMO_DO_GANCHO
    margem, medidas = edicao_video.MARGEM_DO_VIDRO, {}
    for frase in (longa, curta):
        imagem, x, y = edicao_video._letreiro_no_lugar(frase, edicao_video.VIDRO, "alto")
        largura, altura = na_tela_menor(imagem).size
        medidas[frase] = (x + largura - margem, y + altura - margem)
    assert medidas[curta][1] < medidas[longa][1] <= 330 and medidas[longa][0] <= 470
    assert edicao_video._letreiro_no_lugar(curta, edicao_video.VIDRO, "alto")[0] == edicao_video.manchete_no_vidro(curta, 340)
    # A conferência do alto olha o retângulo dela; com um texto a menos, cada momento leva o maior dos retângulos.
    textos = {"gancho": longa, "nome": "Árvore", "vantagem": "Cabe em qualquer canto", "chamada": "Toque no produto",
              "manchetes": "vidro"}
    do_alto = edicao_video.caixas_do_alto(textos)
    assert do_alto[0][3] >= medidas[longa][1] > do_alto[1][3]
    sem_a_chamada = edicao_video.caixas_do_alto(dict(textos, chamada=""))
    assert len(sem_a_chamada) == 3 and len(set(sem_a_chamada)) == 1 and sem_a_chamada[0][3] == do_alto[0][3]


def test_nenhum_texto_nosso_fala_de_desconto_nem_inventa_pressa(monkeypatch):
    # Amostras de 23/12: "Garanta o seu com desconto na aba" e "Garante o seu antes que acabe", embora o pedido proíba
    # (P80). A chamada dá lugar à de reserva; a vantagem e a frase do começo ficam de fora.
    import registro_processos as rp
    fala = edicao_video.fala_de_promocao
    assert fala("Garanta o seu com desconto na aba") and fala("Garante o seu antes que acabe") and fala("Só R$ 20")
    assert fala("Corra e garanta o seu") and not fala("Garanta o seu aqui embaixo") and not fala("100% algodão")
    assert not fala("Tênis para quem corre") and not fala("") and not fala(None)
    # Dizer que é caro também é falar de preço (o relógio de 27/12/2026); a cara do relógio, não.
    assert fala("Parece caro mas coube no bolso") and fala("Paguei e não me arrependi") and not fala("Cansou da cara dele?")
    # O cupom do vídeo libera só a chamada, e nunca a pressa (P313 1).
    assert fala("Frete grátis pelo vídeo") and not fala("Frete grátis pelo vídeo", com_cupom=True)
    assert fala("Cupom só hoje", com_cupom=True)

    def limpos(cupom="", **textos):
        return edicao_video._sem_promocao_nos_textos(dict(textos), cupom)

    assert limpos(chamada="Últimas unidades!", vantagem="Barato e bom", gancho="Olha o preço", nome="Copo") == {
        "chamada": edicao_video.CHAMADA_DE_RESERVA, "vantagem": "", "gancho": "", "nome": "Copo"}
    assert len(edicao_video.CHAMADA_DE_RESERVA) <= edicao_video.MAXIMO_DA_CHAMADA
    assert limpos("o cupom de frete grátis", chamada="Frete grátis aqui", gancho="Frete grátis") == {
        "chamada": "Frete grátis aqui", "gancho": ""}
    linhas = [(l[2], l[3], l[5]) for l in rp.contagem("2000-01-01 00:00:00") if l[1] == edicao_video.PROCESSO_DA_PROMOCAO]
    assert sorted(linhas) == [("com promoção, tirada", "a frase do começo", 1),
                              ("com promoção, tirada", "a vantagem, a frase do começo, a chamada", 1)]
    # A frase da capa que fala disso volta à IA, como a que traz a marca.
    assert edicao_video.por_que_a_frase_nao_serve("Copo em promoção", "Copo Térmico") == edicao_video.COM_PROMOCAO


def test_as_amostras_dos_textos_mostram_cada_opcao_e_o_porque(monkeypatch, tmp_path, capsys):
    # Uma mudança nos textos é vista antes de ir ao ar: os próximos vídeos da fonte, metade na fórmula, no caso do Claude;
    # no log, só números.
    import json

    import casos_robo
    import estilos_da_edicao
    import narracao_shopee_video as narracao
    pasta, fonte, pedidos = tmp_path / "caso", [], []
    pasta.mkdir()
    for numero in range(8):
        (tmp_path / f"{numero}.mp4").write_bytes(b"video")
        fonte.append((str(numero), str(tmp_path / f"{numero}.mp4"), "" if numero == 1 else "https://s.shopee.com.br/x", ""))
    monkeypatch.setattr(casos_robo, "guardar", lambda *args, **opcoes: str(pasta))
    monkeypatch.setattr(narracao, "_candidatos", lambda: fonte)
    monkeypatch.setattr(narracao, "_produto", lambda link: ("Manta Segredo", b"foto", link))
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda arquivo: 12.0)
    monkeypatch.setattr(subprocess, "run", lambda *args, **opcoes: None)

    def responder(video, pedido):
        pedidos.append((os.path.basename(video), "POV: você" in pedido))
        return {"mostra": "enrola o bebê", "nome": "Manta", "gancho": "Uma manta muito macia para o seu bebê dormir a noite"}

    monkeypatch.setattr(edicao_video, "_resposta_da_ia", responder)
    monkeypatch.setattr(edicao_video, "opcoes_da_frase_do_comeco", lambda nome, dados, formula, video: (
        ["POV: você dorme a noite toda"] if formula else ["A manta ideal"]))
    monkeypatch.setattr(edicao_video, "AMOSTRAS_DOS_TEXTOS", 3)
    # Do vídeo sem fala, vai também o que a narração por voz de IA diria.
    monkeypatch.setattr(narracao, "sem_fala", lambda arquivo: arquivo.endswith("2.mp4"))
    monkeypatch.setattr(narracao, "roteiro_do_tamanho", lambda video, nome, duracao, palavras, diario=None: (
        "Que frio na madrugada! Ela traz praticidade. Toque no produto aqui embaixo."))

    def dos_momentos(video, estilo, nome, duracao, frase, na_cena, marcas, emojis, diario):
        assert na_cena and frase == ""          # a opção desse vídeo não serve
        diario.extend([[1, 0.5, 4.0, "a manta aberta", "Segredo guardado", ""], [2, 4.0, 8.0, "a manta", "", "sem o que dizer"]])
    monkeypatch.setattr(estilos_da_edicao, "textos_dos_momentos", dos_momentos)
    assert edicao_video.fazer_as_amostras_dos_textos() == 0
    assert pedidos == [("0.mp4", True), ("2.mp4", False), ("3.mp4", True)]
    guardadas = json.loads((pasta / "textos.json").read_text(encoding="utf-8"))
    assert [amostra["opcoes"] for amostra in guardadas] == [
        [["POV: você dorme a noite toda", ""]], [["A manta ideal", "serve para qualquer produto"]],
        [["POV: você dorme a noite toda", ""]]]
    log = capsys.readouterr().out
    assert ["voz" in amostra for amostra in guardadas] == [False, True, False]
    assert guardadas[1]["voz"]["comercial"] == ["Ela traz praticidade."] and guardadas[1]["voz"]["duracao"] == 12.0
    assert "Fala da narração: 1 de 1 vídeo(s) sem fala; 1 frase(s) com tom de comercial" in log and "madrugada" not in log
    assert guardadas[1]["estilos"]["zoeira"]["momentos"][0][3] == "a manta aberta" and "estilos" not in guardadas[0]
    assert "Textos curtos, dinamico: 1 em 2 momento(s)" in log and "fora: sem o que dizer" in log
    assert "Textos: 3 de 3 vídeo(s) com a resposta da IA, 3 acima do tamanho" in log and "Segredo" not in log
    assert "Frase do começo: 2 de 3 com uma opção que serve; 3 opções" in log and "'serve para qualquer produto': 1" in log


def test_a_resposta_da_ia_com_um_erro_de_escrita_ainda_se_le():
    # Na amostra das 16h30 de 24/12/2026, 5 de 11 respostas com os textos dos momentos não abriram.
    ler = edicao_video._json_do_texto
    assert ler('```json\n{"a": 1, "lista": [1, 2,],}\n```') == {"a": 1, "lista": [1, 2]}
    assert ler('{"texto": "duas\nlinhas"}') == {"texto": "duas\nlinhas"}
    quebrada = '{"historia": "x", "textos": [{"numero": 1, "texto": "Cabe tudo"}, {"numero": 2, "texto": "a "caixa" azul"}]}'
    assert ler(quebrada) == {"textos": [{"numero": 1, "texto": "Cabe tudo"}]}
    dentro = '{"textos": [{"numero": 1, "jeitos": [{"texto": "Cabe tudo"}]}, {"numero": 2, "jeitos": [{"texto": "a "caixa""}]}]}'
    assert ler(dentro) == {"textos": [{"numero": 1, "jeitos": [{"texto": "Cabe tudo"}]}]}
    for texto in ("", None, "não sei", "[1, 2]", '{"a": "b" "c"}'):
        assert ler(texto) is None


def test_a_frase_do_comeco_entra_no_lugar_do_nome_e_da_vantagem():
    # Escolha do Rafael (30/11, P343 2), do curso: o vídeo abre com 1 frase de curiosidade ou emoção escrita pela
    # IA, no lugar do nome e da vantagem; a parte do meio fica sem texto, e a chamada continua no fim, como antes.
    for prompt in (edicao_video.PROMPT_DOS_TEXTOS, edicao_video.PROMPT_DAS_VERSOES):
        assert '"gancho"' in prompt and "curiosidade ou de emoção" in prompt
    # A frase vem limpa e no tamanho; a que passa dele não é cortada (pela metade, ela não diz nada), e, como a que não
    # veio, fica vazia (o nome abre o vídeo). Sem a resposta da IA, nada muda.
    assert edicao_video._com_o_gancho({"gancho": "  Todo mundo pergunta onde comprei 😍 "}, {}) == {
        "gancho": "Todo mundo pergunta onde comprei"}
    longa = "Um detalhe simples que ninguém repara muda a sua manhã"
    assert len(longa) > edicao_video.MAXIMO_DO_GANCHO
    assert edicao_video._com_o_gancho({"gancho": longa}, {}) == {"gancho": ""}
    assert edicao_video._com_o_gancho({"nome": "Copo"}, {"nome": "Copo"}) == {"nome": "Copo", "gancho": ""}
    assert edicao_video._com_o_gancho(None, {}) == {}
    assert "gancho" in edicao_video.TEXTOS_GUARDADOS
    # Na tela, nos rascunhos de antes da P442 1 (sem a marca das manchetes no vidro): a frase no começo, o meio vazio
    # e a chamada no fim; sem a frase, o nome no começo.
    textos = {"gancho": "Todo mundo pergunta onde comprei", "nome": "Copo Térmico", "vantagem": "Gelado o dia todo",
              "chamada": "Toque aqui embaixo"}
    assert edicao_video.partes_na_tela(textos) == ("Todo mundo pergunta onde comprei", None, "Toque aqui embaixo")
    assert edicao_video.partes_na_tela(dict(textos, gancho="")) == ("Copo Térmico", None, "Toque aqui embaixo")
    assert edicao_video.tem_texto_na_tela({"gancho": ""}) is False
    # O rascunho de antes da frase (o Editar ✏️) continua com o nome, a vantagem e a chamada, como saiu.
    antigo = {chave: valor for chave, valor in textos.items() if chave != "gancho"}
    assert edicao_video.partes_na_tela(antigo) == ("Copo Térmico", "Gelado o dia todo", "Toque aqui embaixo")
    # Os momentos deles: a frase de 0,3 s a 3,3 s e a chamada de 8,3 s a 11,3 s, no tempo de antes; o meio sem
    # texto. O pedido à IA, desde a P442 1, leva os 3 momentos (a vantagem no meio).
    assert edicao_video.momentos_dos_textos(12.0) == [(0.3, 3.3), (4.3, 7.3), (8.3, 11.3)]
    assert edicao_video.momentos_dos_textos(12.0, textos) == [(0.3, 3.3), (8.3, 11.3)]
    assert edicao_video.momentos_dos_textos(12.0, antigo) == [(0.3, 3.3), (4.3, 7.3), (8.3, 11.3)]
    caixa = edicao_video.FUNDO_DOS_TEXTOS
    comeco, meio, fim = edicao_video.partes_na_tela(textos)
    letreiros, postos = edicao_video._letreiros(
        [(comeco, caixa), (meio, caixa), (fim, edicao_video.FUNDO_DA_CHAMADA)], "alto", 12.0)
    assert postos == ["Todo mundo pergunta onde comprei", "Toque aqui embaixo"]
    assert [(round(inicio, 1), round(fim, 1)) for _imagem, inicio, fim, _x, _y in letreiros] == [
        (0.3, 3.3), (8.3, 11.3)]
    # A 2ª pergunta do alto confere os 2 momentos, cada um com o retângulo do texto dele.
    assert len(edicao_video.caixas_do_alto(textos)) == 2
    assert len(edicao_video.caixas_do_alto(antigo)) == 3


def test_as_manchetes_vao_no_vidro_com_a_vantagem_no_meio():
    # Escolha do Rafael (21/12/2026, P439, P441 e P442 1): a frase do começo e a vantagem, no meio do vídeo, vão no
    # vidro escuro, com as palavras distribuídas como na caixa de antes (duas linhas parecidas, do mesmo tamanho); a
    # chamada continua na caixa vermelha. Os rascunhos de antes, no Editar ✏️, ficam como saíram.
    textos = {"gancho": "O fim do calor nas pernas", "nome": "Bermuda", "vantagem": "Tecido de seda gelada que refresca",
              "chamada": "Toque no produto e garanta o seu", "manchetes": "vidro"}
    assert edicao_video.manchetes_no_vidro(textos) and "manchetes" in edicao_video.TEXTOS_GUARDADOS
    assert edicao_video.partes_na_tela(textos) == ("O fim do calor nas pernas", "Tecido de seda gelada que refresca",
                                                   "Toque no produto e garanta o seu")
    assert edicao_video.momentos_dos_textos(12.0, textos) == [(0.3, 3.3), (4.3, 7.3), (8.3, 11.3)]
    # Sem a vantagem, o meio fica vazio e a chamada continua no fim.
    sem_vantagem = dict(textos, vantagem="")
    assert edicao_video.partes_na_tela(sem_vantagem)[1] is None
    assert edicao_video.momentos_dos_textos(12.0, sem_vantagem) == [(0.3, 3.3), (8.3, 11.3)]
    # As linhas como na caixa de antes: "O fim do calor / nas pernas", nunca a 1ª acabando numa palavra de ligação.
    medir = len
    assert edicao_video._linhas_da_manchete("O fim do calor nas pernas".split(), medir, 14, 2) == [
        "O fim do calor", "nas pernas"]
    assert edicao_video._linhas_da_manchete("Fica gelado".split(), medir, 14, 2) == ["Fica gelado"]
    assert edicao_video._linhas_da_manchete("Um texto grande demais para duas".split(), medir, 8, 2) is None
    assert edicao_video._linhas_da_manchete("Um texto grande demais para três".split(), medir, 16, 3) == [
        "Um texto grande", "demais para três"]
    assert edicao_video._linhas_da_manchete("Um texto grande demais para três".split(), medir, 13, 3) == [
        "Um texto", "grande demais", "para três"]
    # O vidro: a caixa meio transparente, com as letras brancas, no lugar da caixa de antes (a sombra na folga do PNG).
    imagem, x, y = edicao_video._letreiro_no_lugar("O fim do calor nas pernas", edicao_video.VIDRO, "alto")
    antes, x_antes, y_antes = edicao_video._letreiro_no_lugar("O fim do calor nas pernas",
                                                              edicao_video.FUNDO_DOS_TEXTOS, "alto")
    margem = edicao_video.MARGEM_DO_VIDRO
    assert (x + margem, y + margem) == (x_antes, y_antes)
    vidro = na_tela_menor(imagem).convert("RGBA")
    largura, altura = vidro.size
    meio_da_caixa = vidro.getpixel((margem + 6, altura // 2))
    assert 100 <= meio_da_caixa[3] <= 200 and max(meio_da_caixa[:3]) < 40
    assert vidro.getpixel((0, 0))[3] < 20
    claros = sum(1 for px in vidro.getdata() if px[3] > 200 and min(px[:3]) > 230)
    assert claros > 500
    # Com a miniatura à esquerda, a caixa vai ao alto da direita, terminando onde a de antes terminaria.
    imagem, x, _y = edicao_video._letreiro_no_lugar("O fim do calor nas pernas", edicao_video.VIDRO, "alto",
                                                    edicao_video.MINIATURA_A_ESQUERDA)
    assert x + edicao_video._medidas_do_png(imagem)[0] - margem == edicao_video.TELA[0] - 68
    # Os retângulos da 2ª pergunta do alto são os do vidro, um por texto; os rascunhos de antes, os da caixa.
    assert len(edicao_video.caixas_do_alto(textos)) == 3
    assert len(edicao_video.caixas_do_alto(sem_vantagem)) == 2
    antigo = {chave: valor for chave, valor in textos.items() if chave != "manchetes"}
    assert edicao_video.partes_na_tela(antigo)[1] is None and len(edicao_video.caixas_do_alto(antigo)) == 2


def test_o_editor_2_poe_a_frase_e_a_vantagem_no_vidro_e_a_chamada_na_caixa_vermelha(monkeypatch, tmp_path):
    # P442 1: no Editor 2 com vidro=True, as duas manchetes saem no vidro (o fundo escuro meio transparente) e a
    # chamada, vermelha; sem ele, as caixas de antes.
    from PIL import Image
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    fundos = []

    def editar(*partes, letreiros=(), **campos):
        for imagem, *_ in letreiros:
            quadros = Image.open(io.BytesIO(imagem))
            quadros.seek(getattr(quadros, "n_frames", 1) // 2)
            caixa = quadros.convert("RGBA")
            # Um ponto da caixa antes das letras, que ficam no meio dela.
            fundos.append(caixa.getpixel((int(caixa.width * 0.1), caixa.height // 2)))
        return ""
    monkeypatch.setattr(edicao_video, "editar", editar)
    for vidro in (True, False):
        fundos.clear()
        motivo, resumo = edicao_video.editar_2("v.mp4", b"foto", str(tmp_path / "r.mp4"), "O fim do calor nas pernas",
                                               "Tecido de seda gelada", "Garanta o seu aqui", lugar="alto",
                                               vidro=vidro)
        assert motivo == "" and len(resumo["textos"]) == 3 and len(fundos) == 3
        frase, vantagem, chamada = fundos
        assert chamada[0] > chamada[1] + 80 and chamada[3] >= 190
        if vidro:
            assert all(max(cor[:3]) < 40 and 100 <= cor[3] <= 200 for cor in (frase, vantagem))
        else:
            assert all(cor[3] >= 190 for cor in (frase, vantagem))


def test_o_que_vai_ao_ar_abre_com_a_frase_do_comeco_e_o_registro_conta(monkeypatch, tmp_path):
    # P343 2 no que vai ao ar (os rascunhos do robô, o modo assistente e o grupo dos amigos, pelo editar_para_postar):
    # a frase do começo e a chamada na tela, sem o nome e a vantagem; o registro conta quantos abrem com a frase.
    import json

    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    escritos = []
    letreiros_de_verdade = edicao_video._letreiros

    def letreiros(textos, *args, **kwargs):
        escritos.append([texto for texto, _fundo in textos])
        return letreiros_de_verdade(textos, *args, **kwargs)
    monkeypatch.setattr(edicao_video, "_letreiros", letreiros)
    base = {"nome": "Bolsa de Palha", "vantagem": "Leve e resistente", "chamada": "Garanta a sua aqui embaixo",
            "falas": [], "lugar": "alto"}
    _textos_da_tela(monkeypatch, dict(base, gancho="Ninguém acredita no tamanho"))
    destino = str(tmp_path / "rascunho.mp4")
    anotado = {}
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa Palha", anotar=anotado)[0] == ""
    assert escritos[-1] == ["Ninguém acredita no tamanho", None, "Garanta a sua aqui embaixo"]
    # Sem a frase da IA, o nome abre o vídeo, e o registro diz por quê.
    _textos_da_tela(monkeypatch, dict(base, gancho=""))
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Bolsa Palha")[0] == ""
    assert escritos[-1] == ["Bolsa de Palha", None, "Garanta a sua aqui embaixo"]
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_GANCHO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [(edicao_video.COM_O_GANCHO, ""),
                                                (edicao_video.COM_O_NOME_NO_COMECO, edicao_video.SEM_O_GANCHO_DA_IA)]
    # O Editar ✏️ refaz com a frase que o rascunho guardou; o rascunho de antes dela, com os 3 textos de antes,
    # sem a frase e sem o registro dela.
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert guardado["textos"]["gancho"] == "Ninguém acredita no tamanho"
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado)[0] == ""
    assert escritos[-1] == ["Ninguém acredita no tamanho", None, "Garanta a sua aqui embaixo"]
    de_antes = dict(guardado, textos={chave: valor for chave, valor in guardado["textos"].items()
                                      if chave != "gancho"})
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, de_antes)[0] == ""
    assert escritos[-1] == ["Bolsa de Palha", "Leve e resistente", "Garanta a sua aqui embaixo"]
    assert len(rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_GANCHO, "2000-01-01 00:00:00")) == 2


def test_a_ia_diz_os_lugares_livres_e_onde_e_quando_o_criador_pos_coisa_por_cima():
    # P212 1: a IA diz a lista dos lugares livres do produto e do rosto (o alto dos dois lados, P213 1) e, de cada
    # coisa que o criador pôs por cima, onde e quando ela aparece.
    textos = edicao_video._nome_lugar_e_falas({
        "lugares": ["meio", "alto_esquerda", "meio", "embaixo", {"x": 1}], "outro_canto_ocupado": False,
        "por_cima_do_video": [
            {"esquerda": 10, "direita": 60, "topo": 12, "base": 19, "inicio": 0, "fim": 2},
            {"esquerda": 0.5, "direita": 0.1, "topo": 0.6, "base": 0.7},
            {"esquerda": 5, "direita": 9, "topo": 1, "base": 2, "inicio": 3, "fim": 1},
            {"esquerda": "x"}, "texto"]})
    assert textos["lugares"] == ["meio", "alto_esquerda"] and textos["outro_canto_ocupado"] is False
    # A que veio sem o tempo certo conta o vídeo inteiro.
    ate = edicao_video.ATE_O_FIM
    assert textos["por_cima"] == [(10.0, 60.0, 12.0, 19.0, 0.0, 2.0), (10.0, 50.0, 60.0, 70.0, 0.0, ate),
                                  (5.0, 9.0, 1.0, 2.0, 0.0, ate)]
    # Os textos ficam sempre no alto (P220 1): a lista só diz se ele está livre.
    assert edicao_video.lugar_dos_textos(textos) == "alto"
    assert edicao_video.lugares_dos_textos(textos) == ["meio", "alto"]
    # Com a miniatura à esquerda, o alto da esquerda é dela, e o nosso alto (o da direita) não está livre.
    assert edicao_video.lugares_dos_textos(textos, edicao_video.MINIATURA_A_ESQUERDA) == ["meio"]
    # Nenhum lugar livre do produto e do rosto (P47): o alto também não, e os textos não entram (_letreiros).
    assert edicao_video.lugares_dos_textos(edicao_video._nome_lugar_e_falas({"lugares": []})) == []
    assert edicao_video.lugares_dos_textos({"lugares": ["alto_esquerda"]}, edicao_video.MINIATURA_A_ESQUERDA) == []
    # A lista só com nomes que não existem vale como sem a lista: o lugar único, se veio.
    assert edicao_video._nome_lugar_e_falas({"lugares": ["embaixo"], "lugar": "meio"}) == {"lugar": "meio"}
    # O texto próprio na maior parte do tempo (P52) continua tirando os nossos.
    assert edicao_video.lugar_dos_textos({"lugares": ["meio"], "texto_no_video": True}) == edicao_video.SEM_LUGAR
    # O que o Editar ✏️ guarda volta igual.
    guardado = edicao_video._textos_guardados(edicao_video.textos_para_guardar(textos))
    assert guardado["por_cima"] == textos["por_cima"] and guardado["lugares"] == textos["lugares"]
    assert guardado["outro_canto_ocupado"] is False


def test_o_que_vai_ao_ar_deixa_de_fora_o_texto_que_atrapalha_e_o_registro_conta(monkeypatch, tmp_path):
    # P220 1 no que vai ao ar: o nome e a chamada cairiam nas frases do criador no alto e não entram, a vantagem
    # fica no alto, e o registro diz quantos ficaram de fora e por quê.
    import registro_processos as rp
    montados, _editados = _versoes_de_mentira(monkeypatch)
    base = {"nome": "Garrafinha infantil", "vantagem": "Não vaza na mochila", "chamada": "Garanta a sua aqui",
            "lugares": ["alto_esquerda", "meio"], "canto_ocupado": False, "outro_canto_ocupado": False}
    _textos_da_tela(monkeypatch, dict(base, por_cima=[FRASE_NO_COMECO, FRASE_NO_FIM, QUADRO_NO_FIM]))
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa") == (
        "", edicao_video.COM_LEGENDAS, "")
    assert montados[-1][1] == 1
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        ("algum ficou de fora", "2 pelo que o criador pôs por cima, 0 pelo produto ou um rosto")]
    # O registro diz também, em todo vídeo, se a IA respondeu com a lista e com o tempo das coisas do criador.
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_LUGARES, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [(edicao_video.COM_A_LISTA, edicao_video.COM_O_TEMPO)]
    # Com o criador por cima do alto o vídeo todo, nenhum texto entra (o meio livre não é usado), e o detalhe
    # diz por quê.
    _textos_da_tela(monkeypatch, dict(base, por_cima=[FRASE_NO_COMECO[:4] + (0.0, 12.0)]))
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.SEM_O_LUGAR_FIXO)
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (
        "nenhum entrou", "3 pelo que o criador pôs por cima, 0 pelo produto ou um rosto")
    # Com os lugares de cada momento: a vantagem cairia em cima do produto na hora dela e não entra.
    _textos_da_tela(monkeypatch, dict(base, lugares_nos_momentos=[
        [0.3, 3.3, ["alto_esquerda"]], [4.3, 7.3, ["meio"]], [8.3, 11.3, ["alto_esquerda"]]]))
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa") == (
        "", edicao_video.COM_LEGENDAS, "")
    assert montados[-1][1] == 2
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (
        "algum ficou de fora", "0 pelo que o criador pôs por cima, 1 pelo produto ou um rosto")
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_LUGARES, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (edicao_video.COM_OS_MOMENTOS, edicao_video.NADA_DO_CRIADOR)
    # Sem nada do criador por cima e com o alto livre, os 3 entram e nada é anotado.
    _textos_da_tela(monkeypatch, base)
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa")
    assert len(rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")) == 3
    assert montados[-1][1] == 3
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_LUGARES, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (edicao_video.COM_A_LISTA, edicao_video.NADA_DO_CRIADOR)
    # A resposta só com o lugar único (sem a lista) e as coisas do criador sem o tempo também ficam no registro.
    _textos_da_tela(monkeypatch, {"nome": "Garrafinha infantil", "lugar": "alto", "por_cima": [FRASE_NO_COMECO[:4]]})
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa")
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_LUGARES, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (edicao_video.SEM_A_LISTA, edicao_video.SEM_O_TEMPO)


# --- As setinhas e a moldura do cartão somem enquanto o que o criador pôs passa por elas (P218 1) ---

# No rascunho do creme de cabelo (vídeo do Rafael das 13:10 de 13/11), a frase da criadora ficava no meio da tela,
# em 2 linhas, de uns 2 s a 9 s, e as setinhas ficavam em cima do começo da 2ª linha.
FRASE_SOBRE_AS_SETINHAS = (12.0, 88.0, 54.0, 62.0, 2.0, 9.0)
# Uma legenda do criador embaixo, que passa pelas linhas dos lados da moldura do cartão.
LEGENDA_SOBRE_A_MOLDURA = (5.0, 95.0, 78.0, 84.0, 4.0, 6.0)
# Uma coisa do criador inteira dentro do cartão do produto: no app, fica embaixo dele, e a moldura não a cobre.
DENTRO_DO_CARTAO = (20.0, 70.0, 75.0, 82.0, 0.0, 12.0)


def test_caixa_das_setinhas_e_o_que_se_ve_delas_no_arquivo():
    # O lugar das setinhas que o que o criador pôs por cima não pode cruzar (P218 1) é o que se vê delas no vídeo,
    # em todos os quadros da cascata, com o contorno e a sombra.
    from PIL import Image, ImageSequence
    caixa = None
    largura, altura = edicao_video.TAMANHO_DA_SETA
    with Image.open(edicao_video.SETA) as seta:
        for quadro in ImageSequence.Iterator(seta):
            dela = na_tela_menor(quadro.convert("RGBA")).getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
            if dela:
                caixa = dela if caixa is None else (min(caixa[0], dela[0]), min(caixa[1], dela[1]),
                                                     max(caixa[2], dela[2]), max(caixa[3], dela[3]))
    cx, cy = edicao_video.CENTRO_DA_SETA
    x, y = cx - largura // 2, cy - altura // 2
    assert edicao_video.CAIXA_DAS_SETINHAS == (x + caixa[0], y + caixa[1], x + caixa[2], y + caixa[3])
    # Com o Rótulo de IA, sobem com o cartão, como as setinhas no vídeo.
    subida = edicao_video.SUBIDA_COM_O_ROTULO_DE_IA
    x1, y1, x2, y2 = edicao_video.CAIXA_DAS_SETINHAS
    assert edicao_video.caixa_das_setinhas(subida) == (x1, y1 - subida, x2, y2 - subida)


def test_setinhas_e_moldura_somem_so_enquanto_o_que_o_criador_pos_passa_por_elas(monkeypatch, tmp_path):
    # Escolha do Rafael (13/11, P218 1): no rascunho do creme de cabelo, as nossas setinhas ficavam por cima do
    # começo da 2ª linha da frase que a criadora pôs no vídeo. As setinhas (e a moldura do cartão, se o que o
    # criador pôs passa por ela) somem só no tempo em que a coisa dele está naquele lugar, e voltam depois.
    sob = edicao_video.tempos_sob_o_criador
    setinhas, moldura = [edicao_video.caixa_das_setinhas()], edicao_video.linhas_da_moldura()
    folga, espera = edicao_video.FOLGA_NO_TEMPO_DO_CRIADOR, edicao_video.ESPERA_DEPOIS_DO_CRIADOR
    tudo = [FRASE_SOBRE_AS_SETINHAS, LEGENDA_SOBRE_A_MOLDURA, DENTRO_DO_CARTAO, FRASE_NO_COMECO, QUADRO_NO_FIM]
    assert sob(setinhas, tudo) == [(2.0 - folga, 9.0 + espera)]
    assert sob(moldura, tudo) == [(4.0 - folga, 6.0 + espera)]
    # O que fica longe delas, o que fica dentro do cartão e o que veio sem o tempo (rascunhos de antes da P212 1)
    # não tiram nada; os trechos que se encostam viram um só.
    assert sob(setinhas + moldura, [DENTRO_DO_CARTAO, FRASE_NO_COMECO, FRASE_SOBRE_AS_SETINHAS[:4]]) == []
    seguida = FRASE_SOBRE_AS_SETINHAS[:4] + (8.8, 11.0)
    assert sob(setinhas, [FRASE_SOBRE_AS_SETINHAS, seguida]) == [(2.0 - folga, 11.0 + espera)]
    # A edição leva os trechos ao ffmpeg e anota o que sumiu; sem as setinhas ou sem a moldura no painel, nada delas.
    pedidos = []

    def com_foto_e_miniatura(video, foto, destino, *args, **opcoes):
        pedidos.append((opcoes.get("sem_seta"), opcoes.get("sem_moldura")))
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", com_foto_e_miniatura)
    destino, anotado = str(tmp_path / "r.mp4"), {}
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, por_cima=tudo, anotar=anotado) == ""
    assert pedidos[-1] == ([(2.0 - folga, 9.0 + espera)], [(4.0 - folga, 6.0 + espera)])
    assert anotado == {"sob_o_criador": {"setinhas": [(2.0 - folga, 9.0 + espera)],
                                         "moldura": [(4.0 - folga, 6.0 + espera)]}}
    # O que o Editor 2 já anotou da legenda da fala (P224 1) continua junto.
    anotado = {"sob_o_criador": {"legenda": [(10.5, 12.0)]}}
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, por_cima=tudo, anotar=anotado) == ""
    assert anotado["sob_o_criador"] == {"legenda": [(10.5, 12.0)], "setinhas": [(2.0 - folga, 9.0 + espera)],
                                        "moldura": [(4.0 - folga, 6.0 + espera)]}
    sem_nada = dict(edicao_video.ESCOLHAS_PADRAO, setinhas=False, moldura=False)
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino, escolhas=sem_nada, por_cima=tudo) == ""
    assert pedidos[-1] == ([], [])
    assert edicao_video.editar("v.mp4", _foto_jpg(), destino) == "" and pedidos[-1] == ([], [])
    # No ffmpeg, a seta e a moldura ficam desligadas dentro dos trechos; a moldura continua esperando o cartão.
    ffmpeg = videos.comando_foto_e_miniatura("f.jpg", "v.mp4", "d.mp4", 2, 180, (567, 240), True, seta="s.apng",
                                             centro_seta=(142, 796), pulso_da_seta=(0, 25), moldura="m.png",
                                             espera_da_moldura=1.5, sem_seta=[(1.7, 9.3)],
                                             sem_moldura=[(3.7, 6.3), (8.0, 9.0)])
    filtro = ffmpeg[ffmpeg.index("-filter_complex") + 1]
    assert ("[comfoto][seta]overlay=x=213-w/2:y=1194-h/2:shortest=1:enable='not(between(t,1.700,9.300))',"
            "format=yuv420p[editado]") in filtro
    assert ("[semmoldura][moldura]overlay=0:0:shortest=1:enable='gte(t,1.500)*not(between(t,3.700,6.300)"
            "+between(t,8.000,9.000))'[comfoto]") in filtro


def test_setinhas_somem_de_verdade_so_no_trecho_do_criador(tmp_path):
    # Com o ffmpeg de verdade (P218 1): a mãozinha amarela (P231 1) some enquanto a frase do criador está no lugar
    # dela e volta depois; o tempo conta do fim da abertura, e a mão só entra com o cartão do app (P239 1).
    if not shutil.which("ffmpeg"):
        return
    video, foto = tmp_path / "v.mp4", tmp_path / "foto.jpg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0xf0e0c0:size=360x640:rate=30:duration=6",
                    str(video)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x3060a0:size=200x200",
                    "-frames:v", "1", str(foto)], check=True)
    destino = tmp_path / "editado.mp4"
    frase = FRASE_SOBRE_AS_SETINHAS[:4] + (2.0, 3.0)
    assert edicao_video.editar(str(video), foto.read_bytes(), str(destino), por_cima=[frase]) == ""

    def amarelos(segundo):
        quadro = tmp_path / "quadro.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(edicao_video.SEGUNDOS_DA_FOTO + segundo), "-i",
                        str(destino), "-frames:v", "1", str(quadro)], check=True)
        with na_tela_menor(quadro) as imagem:
            tela = imagem.convert("RGB")
        x1, y1, x2, y2 = edicao_video.CAIXA_DAS_SETINHAS
        return sum(1 for x in range(x1, x2, 3) for y in range(y1, y2, 3)
                   if (lambda r, g, b: r > 200 and g < 60 and b < 60)(*tela.getpixel((x, y))))
    assert amarelos(0.5) == 0 and amarelos(1.5) > 30 and amarelos(2.5) == 0 and amarelos(4.5) > 30


def test_o_que_vai_ao_ar_tira_as_setinhas_sob_o_criador_e_o_registro_conta(monkeypatch, tmp_path):
    # P218 1 no que vai ao ar: o Editor 2 leva o que o criador pôs por cima até a edição das setinhas e da moldura,
    # e o registro diz em quantos trechos e por quantos segundos elas sumiram; o Editor 1 de reserva também.
    import registro_processos as rp
    editar = edicao_video.editar
    _versoes_de_mentira(monkeypatch)
    monkeypatch.setattr(edicao_video, "editar", editar)
    pedidos = []

    def com_foto_e_miniatura(video, foto, destino, *args, **opcoes):
        pedidos.append((opcoes.get("sem_seta"), opcoes.get("sem_moldura")))
        return ""
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", com_foto_e_miniatura)
    base = {"nome": "Creme de cabelo", "vantagem": "Hidrata na hora", "chamada": "Garanta o seu aqui",
            "lugares": ["alto_esquerda"], "canto_ocupado": False, "outro_canto_ocupado": False}
    _textos_da_tela(monkeypatch, dict(base, por_cima=[FRASE_SOBRE_AS_SETINHAS]))
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Creme")[0] == ""
    folga, espera = edicao_video.FOLGA_NO_TEMPO_DO_CRIADOR, edicao_video.ESPERA_DEPOIS_DO_CRIADOR
    assert pedidos[-1] == ([(2.0 - folga, 9.0 + espera)], [])
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_SOB_O_CRIADOR, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [("as setinhas sumiram", "setinhas: 1 trecho(s), 8 s; na seta: 12-88% x 54-62%")]
    # Sem nada do criador no lugar delas, nada é anotado.
    _textos_da_tela(monkeypatch, dict(base, por_cima=[FRASE_NO_COMECO]))
    edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Creme")
    assert pedidos[-1] == ([], []) and len(rp.sequencia("shopee_video", edicao_video.PROCESSO_SOB_O_CRIADOR,
                                                        "2000-01-01 00:00:00")) == 1
    # Com o Editor 2 que não sai, o Editor 1 de reserva também tira a moldura sob a legenda do criador.
    _o_editor_2_nao_sai(monkeypatch)
    _textos_da_tela(monkeypatch, dict(base, por_cima=[LEGENDA_SOBRE_A_MOLDURA]))
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Creme")[1].startswith(
        edicao_video.SO_COM_O_EDITOR_1)
    assert pedidos[-1] == ([], [(4.0 - folga, 6.0 + espera)])
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_SOB_O_CRIADOR, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == ("a moldura sumiu", "moldura: 1 trecho(s)")


def test_a_seta_so_some_o_video_inteiro_se_o_criador_colou_mesmo_algo_ali(monkeypatch, tmp_path):
    # 26/12/2026: a piscina foi sem a seta os 11 s inteiros, com o texto do criador só no alto. Antes de sumir por boa parte do vídeo,
    # o lugar dela é conferido nos quadros.
    import json

    import registro_processos as rp
    editar = edicao_video.editar
    _versoes_de_mentira(monkeypatch)
    monkeypatch.setattr(edicao_video, "editar", editar)
    pedidos, vistos, respostas = [], [], [[False], [True], None]
    monkeypatch.setattr(edicao_video.videos, "com_foto_e_miniatura", lambda *args, **opcoes: pedidos.append(opcoes["sem_seta"]) or "")
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda video, inicio, fim, caixa: vistos.append((inicio, fim, caixa)) or b"f")

    def responder(pedido, imagens):
        assert "seta nossa" in pedido and len(imagens) == 1
        resposta = respostas.pop(0)
        return json.dumps({"cobre": resposta}) if resposta is not None else ""
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", responder)
    monkeypatch.setattr(edicao_video, "_conferir_o_alto_ao_lado", lambda *a, **k: None)
    monkeypatch.setattr(edicao_video, "letras_da_foto", lambda foto: edicao_video.SEM_RESPOSTA_DAS_LETRAS)
    base = {"nome": "Piscina", "vantagem": "Com cobertura", "chamada": "Garanta a sua", "lugares": ["alto_esquerda"],
            "canto_ocupado": False, "outro_canto_ocupado": False}
    o_video_todo = (5.0, 95.0, 10.0, 90.0, 0.0, 12.0)
    _textos_da_tela(monkeypatch, dict(base, por_cima=[o_video_todo]))
    destino, sumida = str(tmp_path / "rascunho.mp4"), [(0.0, 13.0)]
    for esperado in ([], sumida, sumida):
        anotado = {}
        assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Piscina", anotar=anotado)[0] == ""
        assert pedidos[-1] == esperado and vistos[-1] == (0.0, 12.0, edicao_video.CAIXA_DAS_SETINHAS)
        # O Editar ✏️ do rascunho refaz com a mesma resposta.
        assert anotado["refazer"]["escolhas"].get(edicao_video.SETA_LIVRE) == (True if esperado == [] else None)
    registro = [(r[2], r[3]) for r in rp.sequencia("shopee_video", edicao_video.PROCESSO_DA_SETA, "2000-01-01 00:00:00")]
    onde = "5-95% x 10-90%"
    assert registro == [("livre", onde), ("ocupado", onde), (edicao_video.ALTO_SEM_RESPOSTA, f"{edicao_video.ALTO_SEM_A_IA}: {onde}")]
    # A que some por pouco tempo segue a regra de sempre, sem gastar a pergunta.
    _textos_da_tela(monkeypatch, dict(base, por_cima=[FRASE_SOBRE_AS_SETINHAS[:4] + (2.0, 4.0)]))
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Piscina")[0] == "" and len(vistos) == 3
    assert pedidos[-1] and edicao_video.escolhas_certas({edicao_video.SETA_LIVRE: "sim"}) == edicao_video.escolhas_certas({})
    # No corpo que o Claude editou, o lugar dela já ficou livre.
    _textos_da_tela(monkeypatch, dict(base, por_cima=[o_video_todo]))
    monkeypatch.setattr(edicao_video, "_canto_no_corpo", lambda corpo, escolhas: edicao_video.MINIATURA_A_DIREITA)
    assert edicao_video.editar_para_postar("v.mp4", _foto_jpg(), destino, "Piscina", corpo_da_skill="corpo.mp4")[0] == ""
    assert pedidos[-1] == [] and len(vistos) == 3


def test_a_resposta_por_quadro_ou_fora_do_formato_nao_tira_a_seta(monkeypatch):
    # 26/12/2026, 7h40: com um lugar só, a IA respondeu por quadro, e a piscina ficou outra vez sem a seta.
    respostas, pedidos = [], []
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda *_a: b"f")
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda _pedido, imagens: pedidos.append(len(imagens)) or respostas.pop(0))

    def cobrem(quantos, *textos):
        respostas[:] = textos
        return edicao_video._o_que_cobrem("v.mp4", [(0.0, 9.0, (1, 2, 3, 4))] * quantos, pedido=edicao_video.PROMPT_DA_SETA)
    assert cobrem(1, '{"cobre": [false, false, false]}') == cobrem(1, '{"cobre": false}') == ([False], "")
    assert cobrem(1, '{"cobre": [false, true, false]}') == cobrem(1, '{"cobre": [true]}') == ([True], "")
    assert cobrem(2, '{"cobre": [false, true]}') == ([False, True], "") and len(pedidos) == 5
    # Fora do formato, ela é pedida mais uma vez; calada, não.
    assert cobrem(2, '{"cobre": [false, false, true]}', '{"cobre": [true, false]}') == ([True, False], "") and pedidos[5:] == [2, 2]
    assert cobrem(1, "Não dá para ver.", '{"cobre": "não"}') == (None, edicao_video.ALTO_FORA_DO_FORMATO) and not respostas
    assert cobrem(1, " ") == (None, edicao_video.ALTO_SEM_A_IA) and len(pedidos) == 10


# O texto que a criadora escreveu na altura da nossa legenda da fala, nos últimos segundos do vídeo: o "Corre pro
# carrinho" do vídeo do quadro do leão (vídeo do Rafael de 14/11, 08:15).
TEXTO_NA_ALTURA_DA_LEGENDA = (30.0, 90.0, 63.0, 68.0, 10.8, 12.0)


def test_legenda_da_fala_some_so_enquanto_o_texto_do_criador_passa_por_ela():
    # Escolha do Rafael (14/11, P224 1): no vídeo do quadro do leão, nos últimos 2 s, a nossa legenda da fala ficou
    # na mesma altura do texto da criadora, e as letras se misturavam. Ela some nesse tempo, como as setinhas
    # (P218 1), e a parte de fora dele continua.
    letreiros = edicao_video.letreiros_da_fala([(1.0, 4.0, "olha que lindo esse quadro"),
                                                (9.0, 12.0, "corre pro carrinho")], 12.5)
    assert [(letreiro[1], letreiro[2]) for letreiro in letreiros] == [(1.0, 4.0), (9.0, 12.0)]
    folga = edicao_video.FOLGA_NO_TEMPO_DO_CRIADOR
    ficam, sumiram = edicao_video.fala_fora_do_criador(letreiros, [TEXTO_NA_ALTURA_DA_LEGENDA, FRASE_NO_COMECO])
    assert ficam == [letreiros[0], (letreiros[1][0], 9.0, round(10.8 - folga, 2)) + letreiros[1][3:]]
    assert sumiram == [(10.8 - folga, 12.0)]
    # O que o criador pôs longe dela (a frase no alto), o que veio sem o tempo e nada do criador não tiram nada.
    assert edicao_video.fala_fora_do_criador(letreiros, [FRASE_NO_COMECO, TEXTO_NA_ALTURA_DA_LEGENDA[:4]]) == (
        letreiros, [])
    assert edicao_video.fala_fora_do_criador(letreiros, ()) == (letreiros, [])
    # No meio de uma legenda, ficam as duas pontas; a ponta mais curta que MINIMO_NA_TELA sai.
    meio = TEXTO_NA_ALTURA_DA_LEGENDA[:4] + (2.0, 2.2)
    ficam, sumiram = edicao_video.fala_fora_do_criador(letreiros, [meio])
    assert [(letreiro[1], letreiro[2]) for letreiro in ficam] == [(1.0, 1.7), (3.2, 4.0), (9.0, 12.0)]
    quase_no_comeco = TEXTO_NA_ALTURA_DA_LEGENDA[:4] + (9.4, 12.0)
    ficam, _ = edicao_video.fala_fora_do_criador(letreiros, [quase_no_comeco])
    assert ficam == [letreiros[0]]


def test_setinhas_esperam_o_texto_do_criador_sair_de_verdade():
    # Pedido junto da P224 1: no vídeo do quadro do leão, a IA deu o fim do texto da criadora uns 0,7 s antes da
    # hora, e as setinhas voltavam com ele ainda na tela. Agora elas esperam até depois do fim de verdade.
    fim_da_ia = 11.3
    frase = FRASE_SOBRE_AS_SETINHAS[:4] + (9.0, fim_da_ia)
    trechos = edicao_video.tempos_sob_o_criador([edicao_video.caixa_das_setinhas()], [frase])
    assert len(trechos) == 1 and trechos[0][1] >= fim_da_ia + 0.7
    # O começo continua com a folga de sempre.
    assert trechos[0][0] == 9.0 - edicao_video.FOLGA_NO_TEMPO_DO_CRIADOR


def test_o_que_vai_ao_ar_tira_a_legenda_da_fala_sob_o_criador_e_o_registro_conta(monkeypatch, tmp_path):
    # P224 1 no que vai ao ar: o Editor 2 tira a legenda da fala do tempo em que o texto do criador passa pelo
    # lugar dela, e o registro diz em quantos trechos e por quantos segundos.
    import registro_processos as rp
    montados, _editados = _versoes_de_mentira(monkeypatch)
    fala = [(0.5, 2.0, "Olha só esse vestido"), (3.0, 4.5, "o tecido é bem leve")]
    texto_da_criadora = TEXTO_NA_ALTURA_DA_LEGENDA[:4] + (3.2, 4.5)
    _textos_da_tela(monkeypatch, {"nome": "Vestido", "vantagem": "Tecido leve", "chamada": "Toque aqui embaixo",
                                  "lugar": "alto", "legendas": fala, "legenda_no_video": False,
                                  "por_cima": [texto_da_criadora]})
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Vestido") == (
        "", edicao_video.COM_LEGENDAS + edicao_video.COM_AS_LEGENDAS_DA_FALA, "")
    # Os 3 textos da tela e só a 1ª legenda: a 2ª fica toda no tempo do texto da criadora.
    assert montados == [([(0.0, 12.0, 1.0)], 4)]
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_SOB_O_CRIADOR, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [("a legenda da fala sumiu", "legenda: 1 trecho(s), 2 s")]
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DAS_LEGENDAS, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [("postas", "1 trecho(s), 9 palavra(s) em 3 s de fala")]


# A cor do produto que o criador pôs no canto de cima à direita, o vídeo todo (P213 1).
CORES_NO_CANTO_DA_DIREITA = (70.0, 95.0, 10.0, 20.0, 0.0, 30.0)


def test_a_miniatura_vai_para_o_outro_canto_de_cima_quando_o_dela_tem_coisa_do_criador(monkeypatch):
    # Escolha do Rafael (12/11, P213 1): com coisa do criador no canto da miniatura, ela vai inteira para o outro
    # canto de cima, quando a IA diz que ele está livre e a pergunta só sobre ele confirma; senão, fica como antes
    # (diminui ou sai, P81 e P97).
    perguntas, respostas = [], []
    monkeypatch.setattr(edicao_video, "_resposta_da_ia", lambda video, prompt: perguntas.append(prompt) or respostas.pop(0))
    direita, esquerda = edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA
    ocupado = {"canto_ocupado": True, "outro_canto_ocupado": False, "por_cima": [CORES_NO_CANTO_DA_DIREITA]}
    respostas.append({"por_cima_na_edicao": False})
    textos = dict(ocupado)
    assert edicao_video.canto_da_miniatura("v.mp4", textos, direita) == esquerda and "outro_canto" not in textos
    assert "canto de cima à esquerda" in perguntas[-1] and "da borda até uns 45%" in perguntas[-1]
    # No outro canto, ela cabe inteira: nada do criador passa por ela lá.
    assert edicao_video.miniatura_no_video(textos, esquerda) == edicao_video.LARGURA_DA_MINIATURA
    # A pergunta só sobre o outro canto viu coisa do criador, ou não respondeu: fica no do painel.
    for resposta, porque in (({"por_cima_na_edicao": True}, edicao_video.OUTRO_CANTO_NA_2A_PERGUNTA),
                             ({}, edicao_video.OUTRO_CANTO_SEM_A_2A)):
        respostas.append(resposta)
        textos = dict(ocupado)
        assert edicao_video.canto_da_miniatura("v.mp4", textos, direita) == direita and textos["outro_canto"] == porque
    # Sem perguntar de novo: o outro canto ocupado, coisa do criador passando pela miniatura lá, a IA sem dizer do
    # outro canto, o canto do painel livre, sem a miniatura ou sem a resposta da IA.
    perguntas.clear()
    no_canto_da_esquerda = (8.0, 30.0, 10.0, 20.0, 0.0, 30.0)
    for textos, lado, porque in (
            (dict(ocupado, outro_canto_ocupado=True), direita, edicao_video.OUTRO_CANTO_OCUPADO),
            (dict(ocupado, por_cima=[CORES_NO_CANTO_DA_DIREITA, no_canto_da_esquerda]), direita,
             edicao_video.OUTRO_CANTO_OCUPADO),
            ({"canto_ocupado": True}, direita, edicao_video.OUTRO_CANTO_SEM_RESPOSTA),
            ({"canto_ocupado": False, "outro_canto_ocupado": False}, direita, None),
            (dict(ocupado), edicao_video.SEM_MINIATURA, None), ({}, direita, None)):
        assert edicao_video.canto_da_miniatura("v.mp4", textos, lado) == lado and textos.get("outro_canto") == porque
    assert perguntas == []
    # Com a miniatura à esquerda no painel, o outro canto é o da direita.
    respostas.append({"por_cima_na_edicao": False})
    textos = {"canto_ocupado": True, "outro_canto_ocupado": False, "lado_olhado": esquerda,
              "por_cima": [no_canto_da_esquerda]}
    assert edicao_video.canto_da_miniatura("v.mp4", textos, esquerda) == direita
    assert "canto de cima à direita" in perguntas[-1]
    # O outro_canto_ocupado vale só para o outro canto: dito sem onde, a miniatura não vai para lá (P81).
    assert edicao_video.miniatura_no_video({"outro_canto_ocupado": True}, esquerda) == 0
    assert edicao_video.miniatura_no_video({"outro_canto_ocupado": True}) == edicao_video.LARGURA_DA_MINIATURA


def test_no_outro_canto_os_textos_do_alto_trocam_de_lado_e_o_editar_guarda_o_canto(monkeypatch, tmp_path):
    # P213 1 no que vai ao ar: a miniatura vai ao canto da esquerda, os nossos textos do alto vão para a direita, o
    # jeito e o registro dizem, e o Editar ✏️ guarda o canto em que ela saiu.
    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Garrafa", "vantagem": "Leve", "chamada": "Toque aqui",
                                  "lugares": ["alto_esquerda", "alto_direita", "meio"], "canto_ocupado": True,
                                  "outro_canto_ocupado": False, "por_cima": [CORES_NO_CANTO_DA_DIREITA]})
    perguntas = []
    monkeypatch.setattr(edicao_video, "_resposta_da_ia",
                        lambda video, prompt: perguntas.append(prompt) or {"por_cima_na_edicao": False})
    recebidos = []

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, cor=None, escolhas=None,
                 lugares=None, por_cima=(), nos_momentos=None, segundos=None, vidro=False):
        recebidos.append({"lugar": lugar, "lugares": lugares, "por_cima": list(por_cima), "miniatura": miniatura,
                          "lado": escolhas["miniatura"]})
        return "", {"textos": [nome], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    anotado = {}
    destino = str(tmp_path / "rascunho.mp4")
    motivo, como, _detalhe = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Garrafa", anotar=anotado,
                                                             escolhas=edicao_video.ESCOLHAS_PADRAO)
    assert motivo == "" and len(perguntas) == 1
    assert recebidos[-1] == {"lugar": "alto", "lugares": ["alto", "meio"], "por_cima": [CORES_NO_CANTO_DA_DIREITA],
                             "miniatura": edicao_video.LARGURA_DA_MINIATURA, "lado": edicao_video.MINIATURA_A_ESQUERDA}
    assert edicao_video.COM_A_MINIATURA_NO_OUTRO_CANTO in como and edicao_video.COM_A_MINIATURA_A_ESQUERDA not in como
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_CANTO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.MINIATURA_NO_OUTRO_CANTO, "o do painel: a coisa do criador no alto começa a 10% da altura")]
    # O "alto" com a miniatura à esquerda é o da direita, ao lado dela.
    letreiros, _postos = edicao_video._letreiros([("Garrafa", edicao_video.FUNDO_DOS_TEXTOS)], "alto", 10.0,
                                                 edicao_video.MINIATURA_A_ESQUERDA, ["alto"])
    imagem, _inicio, _fim, x, _y = letreiros[0]
    assert x + _medidas(imagem)[0] == edicao_video.TELA[0] - edicao_video.LUGARES_DOS_TEXTOS["alto"][0]
    # O Editar ✏️ refaz no canto guardado, sem perguntar à IA; o lado que o Rafael escolhe nele vale como escolhido.
    import json
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert guardado["escolhas"]["miniatura"] == edicao_video.MINIATURA_A_ESQUERDA
    perguntas.clear()
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado)[0] == ""
    assert recebidos[-1] == recebidos[0] and perguntas == []
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado, lado=edicao_video.MINIATURA_A_DIREITA,
                                            legenda=False)[0] == ""
    assert recebidos[-1]["lado"] == edicao_video.MINIATURA_A_DIREITA and recebidos[-1]["miniatura"] == 0
    assert recebidos[-1]["lugares"] == ["alto", "meio"] and perguntas == []


def _ia_do_alto(monkeypatch, resposta):
    """A IA de mentira da 2ª pergunta do alto e os quadros de mentira; devolve (pedidos, quadros) para conferir."""
    import api_gemini
    pedidos, quadros = [], []

    async def ia(prompt, imagens=None):
        pedidos.append((prompt, list(imagens or ())))
        return resposta

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia)
    monkeypatch.setattr(edicao_video, "_quadros_do_momento",
                        lambda video, inicio, fim, caixa: quadros.append((inicio, fim, caixa)) or b"\xff\xd8 quadros")
    return pedidos, quadros


def test_o_alto_de_cada_momento_e_conferido_nos_quadros(monkeypatch):
    # Vídeo do Rafael de 13/11 ("Pq não veio legenda de incentivo?"): no rascunho que ele mostrou, a IA deu o alto
    # como ocupado pelo produto nos 3 momentos, e nenhum texto entrou, com o alto livre no vídeo todo. Cada momento é
    # conferido nos quadros, com o retângulo do texto desenhado: o livre ganha o alto, o coberto fica sem ele, e o que
    # a 1ª deu como livre e os quadros veem livre continua com ele (P220 1).
    pedidos, quadros = _ia_do_alto(monkeypatch, '{"cobre": [false, false, true]}')
    textos = {"nome": "Organizador", "lugares": ["alto_esquerda", "meio"],
              "lugares_nos_momentos": [[0.3, 2.4, ["meio"]], [2.9, 5.0, ["alto_esquerda"]], [5.5, 7.6, []]]}
    assert edicao_video.conferir_o_alto("v.mp4", textos, edicao_video.MINIATURA_A_DIREITA,
                                        "Organizador de gaveta") == (3, 2, {"livre": 0, "ocupado": 1})
    assert textos["lugares_nos_momentos"] == [[0.3, 2.4, ["meio", "alto_esquerda"]], [2.9, 5.0, ["alto_esquerda"]],
                                              [5.5, 7.6, []]]
    # Sem a vantagem e a chamada, os tempos mudam, e cada momento leva o retângulo dos maiores textos.
    assert quadros == [(0.3, 2.4, edicao_video.CAIXA_DO_ALTO), (2.9, 5.0, edicao_video.CAIXA_DO_ALTO),
                       (5.5, 7.6, edicao_video.CAIXA_DO_ALTO)]
    prompt, imagens = pedidos[-1]
    assert "Organizador de gaveta" in prompt and len(imagens) == 3 and imagens[0][1] == "image/jpeg"
    assert edicao_video.resultado_do_alto(3, 2, {"livre": 0, "ocupado": 1}) == (
        edicao_video.ALTO_LIVRE_EM_PARTE,
        "2 de 3 momento(s) com o alto livre nos quadros; 1 ocupado(s) pela 1ª resposta e livre(s) nos quadros")
    # Com a miniatura à esquerda, os textos vão ao alto da direita, e o retângulo também.
    textos = {"nome": "Organizador", "lugares_nos_momentos": [[0.3, 2.4, ["alto_esquerda"]]]}
    _ia_do_alto(monkeypatch, '{"cobre": [false]}')
    assert edicao_video.conferir_o_alto("v.mp4", textos, edicao_video.MINIATURA_A_ESQUERDA) == (
        1, 1, {"livre": 0, "ocupado": 1})
    assert textos["lugares_nos_momentos"] == [[0.3, 2.4, ["alto_esquerda", "alto_direita"]]]
    assert edicao_video.caixa_do_alto(edicao_video.MINIATURA_A_ESQUERDA) == (250, 150, 652, 296)
    # Sem a resposta (ou com outro número de respostas), vale a 1ª, e o registro diz por quê: a IA calada, a
    # resposta fora do formato ou um quadro que não saiu.
    for resposta, motivo in ((None, edicao_video.ALTO_SEM_A_IA), ("  ", edicao_video.ALTO_SEM_A_IA),
                             ('{"cobre": []}', edicao_video.ALTO_FORA_DO_FORMATO),
                             ('{"cobre": "não"}', edicao_video.ALTO_FORA_DO_FORMATO),
                             ("Não dá para ver os quadros.", edicao_video.ALTO_FORA_DO_FORMATO)):
        textos = {"nome": "Organizador", "lugares_nos_momentos": [[0.3, 2.4, ["meio"]]]}
        _ia_do_alto(monkeypatch, resposta)
        assert edicao_video.conferir_o_alto("v.mp4", textos) == (1, None, {"motivo": motivo})
        assert textos["lugares_nos_momentos"] == [[0.3, 2.4, ["meio"]]]
        assert edicao_video.resultado_do_alto(1, None, {"motivo": motivo}) == (
            edicao_video.ALTO_SEM_RESPOSTA, f"1 momento(s) a conferir; {motivo}")
    import api_gemini

    async def ia_que_falha(prompt, imagens=None):
        raise RuntimeError("sem cota")

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", ia_que_falha)
    textos = {"nome": "Organizador", "lugares_nos_momentos": [[0.3, 2.4, ["meio"]]]}
    assert edicao_video.conferir_o_alto("v.mp4", textos) == (1, None, {"motivo": edicao_video.ALTO_SEM_A_IA})
    pedidos, _quadros = _ia_do_alto(monkeypatch, '{"cobre": [false]}')
    monkeypatch.setattr(edicao_video, "_quadros_do_momento", lambda video, inicio, fim, caixa: None)
    assert edicao_video.conferir_o_alto("v.mp4", textos) == (1, None, {"motivo": edicao_video.ALTO_SEM_OS_QUADROS})
    assert pedidos == [] and textos["lugares_nos_momentos"] == [[0.3, 2.4, ["meio"]]]
    assert edicao_video.resultado_do_alto(1, None) == (edicao_video.ALTO_SEM_RESPOSTA, "1 momento(s) a conferir")
    # Sem os lugares de cada momento, os 3 momentos partem da lista do vídeo todo.
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 9.0)
    pedidos, quadros = _ia_do_alto(monkeypatch, '{"cobre": [false, false, false]}')
    textos = {"nome": "Organizador", "lugares": ["meio"]}
    assert edicao_video.conferir_o_alto("v.mp4", textos) == (3, 3, {"livre": 0, "ocupado": 3})
    assert [livres for _inicio, _fim, livres in textos["lugares_nos_momentos"]] == [["meio", "alto_esquerda"]] * 3
    assert edicao_video.resultado_do_alto(3, 3) == (edicao_video.ALTO_LIVRE, "3 de 3 momento(s) com o alto livre nos quadros")


def test_o_alto_que_a_ia_deu_como_livre_tambem_e_conferido_e_o_texto_no_rosto_sai(monkeypatch):
    # Vídeo do Rafael de 27/11 (17:31): no post de uma moça com os frascos na mão, a 1ª resposta deu o alto como livre
    # nos 3 momentos, nada conferia, e os 3 textos ficaram em cima do rosto dela ("ficou bem em cima do rosto dela").
    # Todo momento é conferido nos quadros: o coberto perde o alto, mesmo com a 1ª dizendo livre (P220 1).
    pedidos, quadros = _ia_do_alto(monkeypatch, '{"cobre": [true, false, true]}')
    textos = {"nome": "Perfume em spray", "vantagem": "Alta projeção e fixação",
              "chamada": "Use o cupom de frete grátis", "lugares": ["alto_esquerda", "meio"],
              "lugares_nos_momentos": [[0.3, 2.4, ["alto_esquerda", "meio"]], [2.9, 5.0, ["alto_esquerda"]],
                                       [5.5, 7.6, ["alto_esquerda"]]]}
    assert edicao_video.conferir_o_alto("v.mp4", textos, edicao_video.MINIATURA_A_DIREITA, "Perfume em spray") == (
        3, 1, {"livre": 2, "ocupado": 0})
    assert textos["lugares_nos_momentos"] == [[0.3, 2.4, ["meio"]], [2.9, 5.0, ["alto_esquerda"]], [5.5, 7.6, []]]
    assert len(pedidos) == 1 and len(pedidos[0][1]) == 3
    # Cada momento leva o retângulo do texto dele, do tamanho dele.
    assert [caixa for _inicio, _fim, caixa in quadros] == edicao_video.caixas_do_alto(textos)
    assert edicao_video.resultado_do_alto(3, 1, {"livre": 2, "ocupado": 0}) == (
        edicao_video.ALTO_LIVRE_EM_PARTE,
        "1 de 3 momento(s) com o alto livre nos quadros; 2 livre(s) pela 1ª resposta e coberto(s) nos quadros")
    # Sem lista nenhuma da IA (os textos entravam sem conferir), os 3 momentos também são conferidos.
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 9.0)
    _ia_do_alto(monkeypatch, '{"cobre": [true, true, true]}')
    textos = {"nome": "Perfume em spray", "vantagem": "Alta fixação", "chamada": "Use o cupom de frete grátis"}
    assert edicao_video.conferir_o_alto("v.mp4", textos) == (3, 0, {"livre": 3, "ocupado": 0})
    assert [livres for _inicio, _fim, livres in textos["lugares_nos_momentos"]] == [[]] * 3
    # Sem a resposta, eles continuam sem a lista e entram, como antes.
    _ia_do_alto(monkeypatch, None)
    textos = {"nome": "Perfume em spray", "vantagem": "Alta fixação", "chamada": "Use o cupom de frete grátis"}
    assert edicao_video.conferir_o_alto("v.mp4", textos) == (3, None, {"motivo": edicao_video.ALTO_SEM_A_IA})
    assert "lugares_nos_momentos" not in textos


def test_no_produto_que_enche_a_tela_o_texto_vai_no_pedaco_liso_dele(monkeypatch):
    # Escolha do Rafael (26/12/2026, P472 1): a cortina foi sem nenhum texto nosso, porque o alto era sempre dela. O texto pode ir onde só
    # há pano, e nunca em cima de um rosto nem do detalhe que o vídeo está mostrando, como a argola ou a barra.
    import json
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, *a, **k: 9.0)
    rostos_vistos = []
    monkeypatch.setattr(edicao_video.rostos, "do_video", lambda video: rostos_vistos)
    monkeypatch.setattr(edicao_video.rostos, "cobertos", lambda achados, lugares: [n in achados for n in range(len(lugares))])

    def conferida(cobre, dentro, liso, no_rosto=()):
        rostos_vistos[:] = no_rosto
        pedidos, _quadros = _ia_do_alto(monkeypatch, json.dumps({"cobre": cobre, "dentro": dentro, "liso": liso}))
        textos = {"nome": "Cortina", "vantagem": "Olha o caimento dela", "chamada": "Toque aqui embaixo", "lugares": ["meio"],
                  "lugares_nos_momentos": [[0.3, 2.4, []], [3.2, 5.3, ["meio"]], [6.3, 8.4, []]]}
        dita = edicao_video.conferir_o_alto("v.mp4", textos, edicao_video.MINIATURA_A_DIREITA, "Cortina de linho")
        return dita, ["alto_esquerda" in livres for _inicio, _fim, livres in textos["lugares_nos_momentos"]], pedidos[0][0]

    # O pano liso fica livre; a argola e a barra, não, mesmo com o "liso" da IA, que também pode dizer o que não há ali.
    dita, no_alto, prompt = conferida([True, True, True], ["pano liso da cortina, sem argolas nem barra", "argolas e trilho", "pano"],
                                      [True, True, False])
    assert no_alto == [True, False, False] and dita == (3, 1, {"livre": 0, "ocupado": 1, "liso": 1})
    assert "\"liso\"" in prompt and "\"dentro\"" in prompt and "vai de um lado ao outro" in prompt
    assert edicao_video.resultado_do_alto(*dita) == (
        edicao_video.ALTO_NO_LISO, "1 de 3 momento(s) com o alto livre nos quadros; 1 num pedaço liso do produto que enche a tela; "
                                   "1 ocupado(s) pela 1ª resposta e livre(s) nos quadros")
    # O rosto que o servidor mede vale mais que tudo.
    dita, no_alto, _ = conferida([True, True, True], ["pano", "pano", "pano"], [True, True, True], no_rosto=[1])
    assert no_alto == [True, False, True] and dita[2]["liso"] == 2
    # Fora do pedaço liso, nada muda: o produto coberto continua sem o texto, e o lugar livre não conta como liso.
    dita, no_alto, _ = conferida([True, False, True], ["a bolsa", "parede", "a alça"], [False, True, True])
    assert no_alto == [False, True, False] and "liso" not in dita[2]
    # Sem o que há ali, fora do formato ou respondido por quadro, só vale o que veio inteiro.
    lisos = edicao_video._lisos_na_resposta
    assert lisos('{"cobre": [true], "dentro": ["pano", "pano", "pano"], "liso": [true, true, true]}', 1) == [True]
    assert lisos('{"cobre": [true], "dentro": ["pano", "a barra", "pano"], "liso": [true, true, true]}', 1) == [False]
    assert lisos('{"cobre": true, "dentro": "o tapete", "liso": true}', 1) == [True]
    for resposta in ('{"cobre": [true, true]}', '{"cobre": [true, true], "liso": [true, true]}', "nada",
                     '{"cobre": [true, true], "dentro": ["pano"], "liso": [true, true]}',
                     '{"cobre": [true, true], "dentro": ["", " "], "liso": [true, "sim"]}'):
        assert lisos(resposta, 2) == [False, False], resposta


def test_o_retangulo_de_cada_texto_e_o_do_tamanho_dele_no_lugar_dele():
    # A 2ª pergunta do alto vê o retângulo do texto de cada momento onde ele fica, do tamanho dele, com a folga, e
    # dentro do retângulo dos maiores; quando falta ou se repete um dos 3, cada momento leva o dos maiores.
    caixa = edicao_video.caixa_dos_textos(None)
    textos = {"nome": "Perfume em spray", "vantagem": "Alta projeção e fixação",
              "chamada": "Use o cupom de frete grátis"}
    folga = edicao_video.FOLGA_DA_CAIXA_DO_ALTO
    for lado in (edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA):
        caixas = edicao_video.caixas_do_alto(textos, lado)
        maior = edicao_video.caixa_do_alto(lado)
        for (texto, fundo), retangulo in zip(((textos["nome"], caixa), (textos["vantagem"], caixa),
                                              (textos["chamada"], edicao_video.FUNDO_DA_CHAMADA)), caixas):
            imagem, x, y = edicao_video._letreiro_no_lugar(texto, fundo, "alto", lado)
            largura, altura = _medidas(imagem)
            assert retangulo == (x - folga, y - folga, x + largura + folga, y + altura + folga), (lado, texto)
            assert maior[0] - folga <= retangulo[0] and retangulo[2] <= maior[2] + folga
            assert retangulo[3] <= maior[3] + folga
        # O nome curto fica num retângulo menor que o dos maiores.
        assert caixas[0][2] - caixas[0][0] < maior[2] - maior[0]
    for incompletos in ({"nome": "Kit", "vantagem": "Kit", "chamada": "Use o cupom"},
                        {"nome": "Kit", "chamada": "Use o cupom"}):
        assert edicao_video.caixas_do_alto(incompletos) == [edicao_video.CAIXA_DO_ALTO] * 3


def test_o_retangulo_da_conferencia_cobre_os_maiores_textos_do_alto():
    # O retângulo desenhado nos quadros é onde os nossos textos do alto ficam: os maiores cabem nele, também o que
    # não cabe em 2 linhas e fica com 3, na letra menor.
    caixa = edicao_video.caixa_dos_textos(None)
    for lado in (edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA):
        x1, y1, x2, y2 = edicao_video.caixa_do_alto(lado)
        for texto, fundo in (("Organizador de gaveta modular", caixa), ("Cabe tudo e deixa a gaveta arrumada", caixa),
                             ("Mantém tudo organizado no dia a dia", caixa),
                             ("GARANTA O SEU AQUI EMBAIXO AGORA MESMO", edicao_video.FUNDO_DA_CHAMADA)):
            imagem, x, y = edicao_video._letreiro_no_lugar(texto, fundo, "alto", lado)
            largura, altura = _medidas(imagem)
            assert x1 <= x and x + largura <= x2 and y1 <= y and y + altura <= y2, (lado, texto)


def test_quadros_do_momento_de_verdade_com_o_retangulo(tmp_path):
    # Com o ffmpeg de verdade: os quadros do momento lado a lado, cada um como fica na edição (720x1280, pela
    # metade), com o retângulo vermelho dos textos e a cena dentro dele como era.
    import io

    from PIL import Image
    if not shutil.which("ffmpeg"):
        return
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x2050c0:size=360x640:rate=30:duration=3",
                    str(video)], check=True)
    assert edicao_video.videos.quadro_na_tela(str(tmp_path / "nao_existe.mp4"), 1.0) is None
    png = edicao_video.videos.quadro_na_tela(str(video), 1.0)
    with Image.open(io.BytesIO(png)) as quadro:
        assert quadro.size == edicao_video.TELA
    # O que é desenhado por cima dele sai no tamanho do arquivo.
    with Image.open(io.BytesIO(edicao_video.videos.quadro_na_tela(str(video), 1.0, do_arquivo=True))) as quadro:
        assert quadro.size == videos.TELA_DO_ARQUIVO
    caixa = edicao_video.caixa_do_alto()
    with Image.open(io.BytesIO(edicao_video._quadros_do_momento(str(video), 0.0, 3.0, caixa))) as folha:
        folha = folha.convert("RGB")
        assert folha.size == (edicao_video.TELA[0] // 2 * edicao_video.QUADROS_DO_ALTO, edicao_video.TELA[1] // 2)
        for n in range(edicao_video.QUADROS_DO_ALTO):
            esquerda = n * edicao_video.TELA[0] // 2
            borda = folha.getpixel((esquerda + caixa[0] // 2 + 1, (caixa[1] + caixa[3]) // 4))
            dentro = folha.getpixel((esquerda + (caixa[0] + caixa[2]) // 4, (caixa[1] + caixa[3]) // 4))
            assert borda[0] > 200 and borda[1] < 60 and borda[2] < 60, borda
            assert dentro[2] > 150 and dentro[0] < 80, dentro
    assert edicao_video._quadros_do_momento(str(tmp_path / "nao_existe.mp4"), 0.0, 3.0, caixa) is None


def test_o_que_vai_ao_ar_confere_o_alto_ocupado_e_o_texto_entra(monkeypatch, tmp_path):
    # O caso do vídeo de 13/11 no que vai ao ar: a 1ª resposta deu o alto como ocupado nos 3 momentos; a 2ª
    # pergunta o viu livre nos quadros, os 3 textos entram, o registro conta, e o Editar ✏️ guarda os lugares já
    # conferidos.
    import json

    import registro_processos as rp
    montados, _editados = _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {
        "nome": "Organizador modular", "vantagem": "Cabe tudo na gaveta", "chamada": "Garanta o seu aqui",
        "lugares": ["alto_esquerda", "meio"], "canto_ocupado": False, "outro_canto_ocupado": False,
        "lugares_nos_momentos": [[0.3, 3.8, ["meio"]], [4.3, 7.8, ["meio"]], [8.3, 11.8, []]]})
    _ia_do_alto(monkeypatch, '{"cobre": [false, false, false]}')
    anotado = {}
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Organizador", anotar=anotado) == (
        "", edicao_video.COM_LEGENDAS, "")
    assert montados[-1][1] == 3
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_ALTO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [(
        edicao_video.ALTO_LIVRE,
        "3 de 3 momento(s) com o alto livre nos quadros; 3 ocupado(s) pela 1ª resposta e livre(s) nos quadros")]
    assert not rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert all("alto_esquerda" in livres for _i, _f, livres in guardado["textos"]["lugares_nos_momentos"])
    # Com o alto coberto pelo produto nos quadros, os textos continuam de fora, como a 1ª disse.
    _ia_do_alto(monkeypatch, '{"cobre": [true, true, true]}')
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Organizador") == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.SEM_O_LUGAR_FIXO)
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_ALTO, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (edicao_video.ALTO_OCUPADO, "0 de 3 momento(s) com o alto livre nos quadros")
    # Com a resposta fora do formato (outro número de respostas), o registro diz por que ficou sem ela.
    _ia_do_alto(monkeypatch, '{"cobre": [false]}')
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Organizador")
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_ALTO, "2000-01-01 00:00:00")
    assert (registro[-1][2], registro[-1][3]) == (
        edicao_video.ALTO_SEM_RESPOSTA, f"3 momento(s) a conferir; {edicao_video.ALTO_FORA_DO_FORMATO}")


def test_o_que_vai_ao_ar_tira_o_texto_que_os_quadros_veem_no_rosto(monkeypatch, tmp_path):
    # O caso do post de 27/11 no que vai ao ar: a 1ª resposta deu o alto como livre nos 3 momentos, e os quadros
    # mostram o retângulo de cada texto no rosto da moça: nenhum dos 3 entra, o registro diz que a 1ª discordou, e o
    # Editar ✏️ guarda os lugares já conferidos.
    import json

    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {
        "nome": "Perfume em spray", "vantagem": "Alta projeção e fixação", "chamada": "Use o cupom de frete grátis",
        "lugares": ["alto_esquerda", "meio"], "canto_ocupado": False, "outro_canto_ocupado": False,
        "lugares_nos_momentos": [[0.3, 3.8, ["alto_esquerda"]], [4.3, 7.8, ["alto_esquerda"]],
                                 [8.3, 11.8, ["alto_esquerda", "meio"]]]})
    _ia_do_alto(monkeypatch, '{"cobre": [true, true, true]}')
    anotado = {}
    destino = str(tmp_path / "rascunho.mp4")
    assert edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Perfume em spray", anotar=anotado) == (
        "", edicao_video.SEM_LEGENDAS_NA_TELA, edicao_video.SEM_O_LUGAR_FIXO)
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_ALTO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [(
        edicao_video.ALTO_OCUPADO,
        "0 de 3 momento(s) com o alto livre nos quadros; 3 livre(s) pela 1ª resposta e coberto(s) nos quadros")]
    fora = rp.sequencia("shopee_video", edicao_video.PROCESSO_DOS_TEXTOS_DE_FORA, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in fora] == [
        ("nenhum entrou", "0 pelo que o criador pôs por cima, 3 pelo produto ou um rosto")]
    guardado = json.loads(json.dumps(anotado["refazer"]))
    assert all("alto_esquerda" not in livres for _i, _f, livres in guardado["textos"]["lugares_nos_momentos"])


def test_o_comercial_da_foto_vai_com_a_miniatura_e_os_textos_ao_lado_dela(monkeypatch, tmp_path):
    # Pedido do Rafael de 25/12/2026, 10h47, com o vídeo do chinelo sem ela: "Mas cadê a miniatura? É importante ter a miniatura no
    # vídeo tbm". O texto do estilo sabe de que lado ela está.
    _versoes_de_mentira(monkeypatch)
    lados, textos_do_estilo, pedidos = [], [], []
    direita, esquerda = edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA

    def textos_da_tela(video, nome, lado=direita, **opcoes):
        lados.append(lado)
        return {"gancho": "O chinelo do banho", "chamada": "Toque no produto", "lugar": "alto", "falas": [], "legendas": []}

    def corpo_do_estilo(video, estilo, produto, textos, *resto):
        textos_do_estilo.append(textos.get("da_foto"))
        return "estilo.mp4", "Dinâmico", None

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None, capa=None,
                 miniatura=True, *resto, escolhas=None, **opcoes):
        pedidos.append((miniatura, escolhas["miniatura"]))
        return "", {"textos": [], "legendas": 0}
    monkeypatch.setattr(edicao_video, "textos_da_tela", textos_da_tela)
    monkeypatch.setattr(edicao_video, "_corpo_do_estilo", corpo_do_estilo)
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "_largar_o_corpo", lambda corpo: None)
    for opcoes in ({"da_foto": True, "estilo": "dinamico"}, {"estilo": "dinamico"}, {"da_foto": True},
                   {"da_foto": True, "estilo": "dinamico", "escolhas": {"miniatura": esquerda}}):
        edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Chinelo", **opcoes)
    inteira = edicao_video.LARGURA_DA_MINIATURA
    assert lados == [direita] * 3 + [esquerda] and pedidos == [(inteira, direita)] * 3 + [(inteira, esquerda)]
    assert textos_do_estilo == [direita, None, esquerda]


def test_o_estilo_recebe_o_canto_em_que_a_miniatura_ficou(monkeypatch, tmp_path):
    # Com a coisa do criador no canto dela, a miniatura vai ao outro (P213 1), e os textos do estilo no alto vão ao lado certo.
    _versoes_de_mentira(monkeypatch)
    cantos = []
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *_, **__: {
        "gancho": "O relógio que faltava", "chamada": "Toque no produto", "lugar": "alto", "falas": [], "legendas": []})
    monkeypatch.setattr(edicao_video, "canto_da_miniatura", lambda video, textos, lado: edicao_video.MINIATURA_A_ESQUERDA)
    monkeypatch.setattr(edicao_video, "_corpo_do_estilo", lambda video, estilo, produto, textos, destino, escolhas, *resto:
                        cantos.append(escolhas["miniatura"]) or ("estilo.mp4", "Dinâmico", None))
    monkeypatch.setattr(edicao_video, "editar_2", lambda *a, **k: ("", {"textos": [], "legendas": 0}))
    monkeypatch.setattr(edicao_video, "_largar_o_corpo", lambda corpo: None)
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Relógio", estilo="dinamico")
    assert cantos == [edicao_video.MINIATURA_A_ESQUERDA]


def test_o_estilo_espera_a_conferencia_do_alto_e_o_registro_a_conta_uma_vez(monkeypatch, tmp_path):
    # O relógio e a mochila inteiros de 27/12/2026: os textos do estilo iam para o lugar da 1ª resposta da IA, antes da conferência.
    import json

    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {
        "nome": "Relógio", "vantagem": "", "chamada": "Garanta o seu relógio", "lugares": ["meio"], "canto_ocupado": False,
        "outro_canto_ocupado": False, "lugares_nos_momentos": [[0.3, 3.8, ["meio"]], [4.3, 7.8, ["meio"]], [8.3, 11.8, []]]})
    _ia_do_alto(monkeypatch, '{"cobre": [false, false, false]}')
    vistos = []

    def corpo_do_estilo(video, estilo, produto, textos, destino, escolhas, *resto):
        antes = textos["lugares_nos_momentos"]
        vistos.append(([livres for _i, _f, livres in antes], [livres for _i, _f, livres in escolhas[edicao_video.ALTO_CONFERIDO]()]))
        return "estilo.mp4", "Dinâmico", None
    monkeypatch.setattr(edicao_video, "_corpo_do_estilo", corpo_do_estilo)
    monkeypatch.setattr(edicao_video, "_largar_o_corpo", lambda corpo: None)
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Relógio", estilo="dinamico", anotar=anotado)
    antes, conferidos = vistos[0]
    assert len(conferidos) == len(antes) and all("alto_esquerda" in livres for livres in conferidos)
    assert len(rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_ALTO, "2000-01-01 00:00:00")) == 1
    # Quem espera é do estilo: não vai para o que o rascunho guarda.
    assert edicao_video.ALTO_CONFERIDO not in json.dumps(anotado, default=str)


def test_o_estilo_sabe_que_o_video_vai_com_o_rotulo_de_ia(monkeypatch, tmp_path):
    # O vestido de 26/12/2026: a seta subia com o cartão do app, e a legenda do estilo não.
    import estilos_da_edicao
    _versoes_de_mentira(monkeypatch)
    pedidos = []

    def corpo(video, estilo, nome, textos, destino, *resto):
        pedidos.append(bool(textos.get("com_o_rotulo")))
        return "", None
    monkeypatch.setattr(estilos_da_edicao, "corpo", corpo)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *_, **__: {"chamada": "Toque no produto", "lugar": "alto", "falas": []})
    monkeypatch.setattr(edicao_video, "editar_2", lambda *_, **__: ("", {"textos": [], "legendas": 0}))
    monkeypatch.setattr(edicao_video, "_largar_o_corpo", lambda corpo: None)
    for rotulo in (True, False):
        edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Vestido", estilo="zoeira", rotulo_de_ia=rotulo)
    assert pedidos == [True, False]


def test_a_miniatura_nunca_tapa_as_letras_do_video_que_o_claude_editou(monkeypatch, tmp_path):
    # O chinelo de 25/12/2026, 10h25: ela tapou o fim de todos os textos do vídeo do Claude. "Pq o texto ficou cortado", escreveu o
    # Rafael. Com letras no canto dela, ela vai ao outro; com letras nos dois (a capa de um livro), fica no dela: "É importante ter
    # a miniatura no vídeo tbm".
    _versoes_de_mentira(monkeypatch)
    letras, lidos, pedidos, anotados = {}, [], [], []
    direita, esquerda = edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA
    lugares = {(66, 91, 12, 26): direita, (9, 34, 12, 26): esquerda}

    def no_lugar(video, caixa, desde):
        lado = lugares[tuple(round(valor) for valor in caixa)]
        lidos.append((video, lado, desde))
        return letras.get(lado, 0)

    monkeypatch.setattr(edicao_video.texto_do_criador, "no_lugar", no_lugar)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *_, **__: {"chamada": "Toque no produto", "lugar": "alto", "falas": []})
    monkeypatch.setattr(edicao_video.registro_processos, "registrar", lambda _r, processo, resultado, detalhe="", **_o: anotados.append(
        (resultado, detalhe)) if processo == edicao_video.PROCESSO_DAS_LETRAS_NO_CANTO else None)

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None, capa=None,
                 miniatura=True, *resto, escolhas=None, **opcoes):
        pedidos.append((miniatura, escolhas["miniatura"]))
        return "", {"textos": [], "legendas": 0}

    monkeypatch.setattr(edicao_video, "editar_2", editar_2)

    def editar(**opcoes):
        anotado = {}
        edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Chinelo", anotar=anotado, **opcoes)
        return anotado["refazer"]

    inteira = edicao_video.LARGURA_DA_MINIATURA
    # Os textos do Claude ao lado dela: o canto está livre, e ela vai como sempre. Sem o leitor no servidor, também.
    for valor, resultado in ((0.5, "canto livre"), (None, "sem o leitor")):
        letras[direita] = valor
        guardado = editar(corpo_da_skill="corpo.mp4", miniatura_em=2.5)
        assert pedidos.pop() == (inteira, direita) and lidos.pop() == ("corpo.mp4", direita, 2.5) and not lidos
        assert anotados.pop() == (resultado, "") and guardado["escolhas"]["miniatura"] == direita
    letras[direita] = 9.5
    assert editar(corpo_da_skill="corpo.mp4")["escolhas"]["miniatura"] == esquerda
    assert pedidos.pop() == (inteira, esquerda) and [lado for _v, lado, _d in lidos] == [direita, esquerda]
    assert anotados.pop() == ("no outro canto, sem letras", "9.5 s com letras à direita")
    letras[esquerda] = 3.0
    guardado = editar(corpo_da_skill="corpo.mp4")
    assert pedidos.pop() == (inteira, direita) and guardado["escolhas"]["miniatura"] == direita
    assert anotados.pop() == ("letras nos dois cantos: fica no dela", "9.5 s com letras à direita; 3.0 s com letras à esquerda")
    # O vídeo do modo assistente volta do Claude pelo refazer; no Editar ✏️, o lado que o Rafael escolhe vale.
    do_envio = dict(guardado, escolhas=dict(guardado["escolhas"], miniatura=direita))
    letras[esquerda] = 0
    edicao_video.refazer_para_postar("corpo.mp4", b"foto", str(tmp_path / "r2.mp4"), do_envio)
    assert pedidos.pop() == (inteira, esquerda)
    quantos = len(lidos)
    edicao_video.refazer_para_postar("corpo.mp4", b"foto", str(tmp_path / "r3.mp4"), do_envio, lado=direita)
    assert pedidos.pop() == (inteira, direita) and len(lidos) == quantos
    # No vídeo que o servidor edita, o lugar dos textos já foge dela: nada é lido.
    editar()
    assert pedidos.pop() == (inteira, direita) and len(lidos) == quantos


def test_sem_a_miniatura_os_textos_do_alto_vao_no_meio():
    # Ao lado da miniatura, eles vão à esquerda; sem ela, ficavam num canto, com o resto do alto vazio.
    largura, sem = edicao_video.TELA[0], edicao_video.SEM_MINIATURA
    for fundo in (edicao_video.FUNDO_DA_CHAMADA, edicao_video.VIDRO):
        imagem, x, _y = edicao_video._letreiro_no_lugar("Toque no produto", fundo, "alto", sem)
        assert abs(x + edicao_video._medidas_do_png(imagem)[0] / 2 - largura / 2) <= 1
        assert edicao_video._letreiro_no_lugar("Toque no produto", fundo, "alto")[1] < x
    imagem, x, _y = edicao_video._momento_no_lugar({"texto": "Já tá no pé", "forte": "pé"}, 60, (255, 200, 0), sem)
    assert abs(x + edicao_video._medidas_do_png(imagem)[0] / 2 - largura / 2) <= 1
    x1, y1, x2, y2 = edicao_video.caixa_do_alto(sem)
    assert x1 + x2 == largura and (x2 - x1, y1, y2) == (402, 150, 296)
    # No meio, ele passa pelos dois cantos: só está livre com os dois livres.
    assert edicao_video.lugares_dos_textos({"lugares": ["alto_esquerda", "meio"]}, sem) == ["meio"]
    assert edicao_video.lugares_dos_textos({"lugares": ["alto_esquerda", "alto_direita"]}, sem) == ["alto"]


def test_no_estilo_com_a_fala_ja_chamando_a_caixa_vermelha_fica_de_fora(monkeypatch, tmp_path):
    # Na amostra de 24/12, a legenda dizia "clica no carrinho abaixo" e, ao mesmo tempo, a caixa vermelha dizia "toque no
    # produto aqui embaixo": duas chamadas juntas.
    for frase in ("Clica no carrinho abaixo", "toque no produto aqui embaixo", "e garanta já o seu", "compre agora",
                  "pega o seu", "corre no link"):
        assert edicao_video.a_fala_ja_chama({"legendas": [(0.0, 1.0, "olha"), (5.0, 6.0, frase)]}), frase
    for frase in ("um tecido de toque macio", "vale a compra", "eu garanto que é bom", "ela pega o ônibus"):
        assert not edicao_video.a_fala_ja_chama({"legendas": [(5.0, 6.0, frase)]}), frase
    assert not edicao_video.a_fala_ja_chama({}) and not edicao_video.a_fala_ja_chama(None)
    _versoes_de_mentira(monkeypatch)
    fala = ["clica no carrinho abaixo"]
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *_, **__: {
        "gancho": "Você precisa ver isso", "chamada": "Toque no produto", "lugar": "alto", "falas": [],
        "legendas": [(0.5, 2.0, fala[0])]})
    monkeypatch.setattr(edicao_video, "_corpo_do_estilo", lambda *a: ("estilo.mp4", "Zoeira", None))
    pedidos = []

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", *resto, **opcoes):
        pedidos.append((video, chamada))
        return "", {"textos": [], "legendas": 0}

    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    monkeypatch.setattr(edicao_video, "_largar_o_corpo", lambda corpo: None)
    anotado = {}
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Recamier", anotar=anotado, estilo="zoeira")
    # O Editar ✏️ também a deixa de fora.
    assert pedidos == [("estilo.mp4", "")] and anotado["refazer"]["textos"].get("chamada", "") == ""
    # A fala que só mostra o produto fica com a caixa de sempre; sem a legenda na tela (desligada no painel), também.
    pedidos.clear()
    fala[0] = "olha que móvel maravilhoso"
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r2.mp4"), "Recamier", estilo="zoeira")
    fala[0] = "clica no carrinho abaixo"
    edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r3.mp4"), "Recamier", estilo="zoeira",
                                    escolhas={"legenda": False})
    assert pedidos == [("estilo.mp4", "Toque no produto")] * 2


def test_o_corpo_editado_pelo_claude_leva_so_a_capa_a_seta_a_miniatura_e_a_chamada(monkeypatch, tmp_path):
    # P420 1 e P421 1: o vídeo de IA editado pelo Claude com a skill de edição do curso já tem a legenda e os textos
    # dela. Por cima vão só a capa, a seta, a miniatura e a chamada do fim, como hoje; a IA vê o vídeo como veio, e o
    # Editar ✏️ refaz do mesmo jeito, sem a legenda da fala.
    _versoes_de_mentira(monkeypatch)
    vistos = []
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome, *_, **__: vistos.append(video) or {
        "gancho": "Você precisa ver isso", "chamada": "Toque no produto", "lugar": "alto", "falas": [],
        "legendas": [(0.5, 2.0, "o frescor que faltava")]})
    pedidos = []

    def editar_2(video, foto, destino, nome="", vantagem="", chamada="", lugar=None, avisos=False, musica=None,
                 capa=None, miniatura=True, outras_fotos=(), legendas=(), rotulo_de_ia=False, **opcoes):
        pedidos.append((video, nome, vantagem, chamada, musica, list(legendas), rotulo_de_ia))
        return "", {"textos": [chamada], "legendas": 0}

    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    anotado = {}
    motivo, como, _detalhe = edicao_video.editar_para_postar("bruto.mp4", b"foto", str(tmp_path / "r.mp4"),
                                                             "Climatizador", rotulo_de_ia=True, anotar=anotado,
                                                             corpo_da_skill="corpo.mp4")
    assert motivo == "" and como.endswith(edicao_video.COM_A_EDICAO_DO_CLAUDE)
    assert vistos == ["bruto.mp4"]
    assert pedidos == [("corpo.mp4", None, None, "Toque no produto", None, [], True)]
    assert anotado["refazer"]["da_skill"] is True and anotado["refazer"]["escolhas"]["legenda"] is False
    # O Editar ✏️ do rascunho (o corpo guardado como o original): a legenda pedida não entra, e o começo é da skill.
    pedidos.clear()
    motivo, como = edicao_video.refazer_para_postar("corpo.mp4", b"foto", str(tmp_path / "r2.mp4"),
                                                    anotado["refazer"], legenda=True)
    assert motivo == "" and como.endswith(edicao_video.COM_A_EDICAO_DO_CLAUDE)
    assert pedidos == [("corpo.mp4", None, None, "Toque no produto", None, [], True)]
    # Com a chamada já na voz, o Claude pede o vídeo sem a do robô, e o Editar ✏️ também a deixa de fora (23/12/2026).
    pedidos.clear()
    sem = {}
    edicao_video.editar_para_postar("bruto.mp4", b"foto", str(tmp_path / "r4.mp4"), "Climatizador", anotar=sem,
                                    corpo_da_skill="corpo.mp4", sem_a_chamada=True)
    edicao_video.refazer_para_postar("corpo.mp4", b"foto", str(tmp_path / "r5.mp4"), sem["refazer"])
    assert [pedido[:4] for pedido in pedidos] == [("corpo.mp4", None, None, "")] * 2
    # A miniatura que só entra depois da frase do começo do Claude (24/12/2026), também no Editar ✏️.
    depois = {}
    edicao_video.editar_para_postar("bruto.mp4", b"foto", str(tmp_path / "r6.mp4"), "Climatizador", anotar=depois,
                                    corpo_da_skill="corpo.mp4", miniatura_em=2.0)
    assert depois["refazer"]["escolhas"][edicao_video.MINIATURA_EM] == 2.0
    assert edicao_video.escolhas_certas({"miniatura_em": 2})["miniatura_em"] == 2.0
    for errado in (0, -1, 60, True, "2"):
        assert "miniatura_em" not in edicao_video.escolhas_certas({"miniatura_em": errado})
    # Sem o corpo, o de sempre: a frase do começo e a legenda da fala, no bruto.
    pedidos.clear()
    edicao_video.editar_para_postar("bruto.mp4", b"foto", str(tmp_path / "r3.mp4"), "Climatizador",
                                    rotulo_de_ia=True)
    assert pedidos[0][:4] == ("bruto.mp4", "Você precisa ver isso", None, "Toque no produto")


def test_nenhuma_palavrinha_fica_sozinha_na_linha():
    # As amostras de 24/12/2026: "GARANTA JÁ O / SEU" na chamada e "COM APARÊNCIA / DE" na legenda da fala.
    assert edicao_video._palavrinha_sozinha(["GARANTA JÁ O", "SEU"]) and not edicao_video._palavrinha_sozinha(["GARANTA JÁ", "O SEU"])
    assert not edicao_video._palavrinha_sozinha(["GARANTA"]) and not edicao_video._palavrinha_sozinha(["TOQUE NO", "PRODUTO"][1:])
    assert edicao_video._linhas_da_manchete("GARANTA JÁ O SEU".split(), len, 12, 2)[-1] != "SEU"
    tamanho, linhas = edicao_video.letra_e_linhas_da_legenda("com aparência de")
    assert linhas[-1] != "DE" and " ".join(linhas) == "COM APARÊNCIA DE"
    assert edicao_video._linhas_da_legenda("COM APARÊNCIA DE", lambda linha: len(linha) <= 13)[0] == ["COM", "APARÊNCIA DE"]


# --- A miniatura embaixo da coisa do criador (25/12/2026, 19h): em todo vídeo, também com os dois cantos de cima ocupados ---

# O texto do criador de um tênis que voltou dos não postados: "POV: ..." em duas linhas, no meio do alto, o vídeo todo.
POV_NO_MEIO_DO_ALTO = (19.0, 81.5, 14.0, 25.3, 0.0, 10.4)


def test_a_miniatura_desce_ate_embaixo_do_que_o_criador_pos_nos_dois_cantos(monkeypatch):
    direita, esquerda = edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA
    dos_dois = {"canto_ocupado": True, "outro_canto_ocupado": True, "por_cima": [POV_NO_MEIO_DO_ALTO]}
    assert edicao_video.miniatura_no_video(dos_dois) == edicao_video.miniatura_no_video(dos_dois, esquerda) == 0
    pedidas, cobre = [], []

    def ver(video, lugares, nome, o_que):
        pedidas.append((lugares, nome, o_que))
        return cobre[-1]
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", ver)
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda video, timeout=30: 12.0)
    for resposta, largura in ((([False, True, False], ""), edicao_video.LARGURA_DA_MINIATURA),
                              (([True, True, False], ""), edicao_video.MENOR_MINIATURA),
                              ((None, edicao_video.ALTO_SEM_A_IA), edicao_video.MENOR_MINIATURA)):
        cobre.append(resposta)
        assert edicao_video.miniatura_abaixo("v.mp4", dos_dois, direita, "Tênis") == [204, largura]
    # A pergunta vê o lugar dela no vídeo inteiro: embaixo do texto, com a folga, e acima dos ícones e da seta do app.
    lugares, nome, o_que = pedidas[0]
    assert (nome, o_que) == ("Tênis", edicao_video.A_FOTO_DO_ANUNCIO) and [lugar[:2] for lugar in lugares] == [(0, 4), (4, 8), (8, 12)]
    x1, y1, x2, y2 = lugares[0][2]
    assert (x1, x2) == (477, 657) and y1 == 354 and y1 > 25.3 * 12.8 and y2 < min(edicao_video.ALTO_DOS_ICONES, 691 - 40)
    # Do outro lado do painel, no mesmo lugar, do lado dela.
    cobre.append(([False] * 3, ""))
    edicao_video.miniatura_abaixo("v.mp4", dos_dois, esquerda)
    assert pedidas[-1][0][0][2][:2] == (63, 354)
    # Duas coisas empilhadas: embaixo da última. Baixa demais, ou sem saber onde a coisa dele está (P81), ela não vai.
    cobre.append(([False] * 3, ""))
    assert edicao_video.miniatura_abaixo("v.mp4", {"por_cima": [(20, 80, 17, 24), (20, 80, 11, 15)]}, direita)[0] == 188
    quantas = len(pedidas)
    for textos in ({"por_cima": [(20, 80, 12, 40)]}, {"canto_ocupado": True}):
        assert edicao_video.miniatura_abaixo("v.mp4", textos, direita) is None
    assert len(pedidas) == quantas


def test_os_textos_e_a_chamada_descem_junto_com_a_miniatura():
    # O kit de gloss de 27/12/2026: com o título do criador no alto o vídeo todo, a miniatura descia, e a chamada vermelha sumia.
    direita, desce = edicao_video.MINIATURA_A_DIREITA, 204
    titulo = [POV_NO_MEIO_DO_ALTO[:5] + (18.0,)]
    textos = [(None, None), ("Brilha sem grudar", edicao_video.VIDRO), ("Garanta o seu", edicao_video.FUNDO_DA_CHAMADA)]
    momentos = [{"inicio": 0.5, "fim": 3.0, "texto": "Abri a caixa agora", "forte": "agora", "livre": True}]
    fora = {}
    assert edicao_video._letreiros(textos, "alto", 18.0, direita, ["alto"], titulo, fora, momentos=momentos) == ([], [])
    assert fora == {"pelo_criador": 3, "pelo_produto": 0}
    no_alto, postos = edicao_video._letreiros(textos, "alto", 18.0, direita, ["alto"], momentos=momentos)
    abaixo, tambem = edicao_video._letreiros(textos, "alto", 18.0, direita, ["alto"], titulo, momentos=momentos, desce=desce)
    assert tambem == postos and "Garanta o seu" in postos and len(postos) == 3
    assert [(l[1], l[2], l[3], l[4] + desce) for l in no_alto] == [l[1:] for l in abaixo]
    # Ao lado dela, embaixo do texto dele e acima da seta.
    for _imagem, _inicio, _fim, _x, y in abaixo:
        assert y > POV_NO_MEIO_DO_ALTO[3] * 12.8 and y < edicao_video.caixa_das_setinhas(edicao_video.SUBIDA_COM_O_ROTULO_DE_IA)[1] - 60
    # O que chegaria à seta não entra.
    assert edicao_video._letreiros(textos, "alto", 18.0, direita, ["alto"], titulo, momentos=momentos, desce=480) == ([], [])
    # A conferência vê o lugar em que cada um vai entrar.
    deles = {"gancho": "Já sei o que dar de presente", "vantagem": "Brilha sem grudar", "chamada": "Garanta o seu", "manchetes": "vidro"}
    for lado in edicao_video.LADOS_DA_MINIATURA:
        de_antes, de_agora = edicao_video.caixas_do_alto(deles, lado), edicao_video.caixas_do_alto(dict(deles, desce=desce), lado)
        assert de_agora == [(x1, y1 + desce, x2, y2 + desce) for x1, y1, x2, y2 in de_antes]
        x1, y1, x2, y2 = edicao_video.caixa_do_alto(lado)
        assert edicao_video.caixa_do_alto(lado, desce) == (x1, y1 + desce, x2, y2 + desce)


def test_a_conferencia_dos_textos_do_momento_tambem_desce(monkeypatch):
    lugares = []
    monkeypatch.setattr(edicao_video.videos, "duracao", lambda *_a: 18.0)
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", lambda _v, vistos, *_a, **_k: (lugares.append(vistos) or [False] * len(vistos), ""))
    textos = {"gancho": "Já sei o que dar", "vantagem": "", "chamada": "Garanta o seu", "manchetes": "vidro",
              "momentos": [{"inicio": 5.0, "fim": 8.0, "texto": "Abri a caixa agora", "forte": "agora"}]}
    for desce in (0, 204):
        edicao_video.conferir_o_alto("v.mp4", dict(textos, desce=desce), na_cena=True)
    antes, agora = lugares
    assert len(antes) == len(agora) >= 2
    assert [(i, f, (x1, y1 + 204, x2, y2 + 204)) for i, f, (x1, y1, x2, y2) in antes] == agora


def test_as_escolhas_guardam_o_quanto_ela_desceu_e_o_centro_desce_junto():
    abaixo = edicao_video.MINIATURA_ABAIXO
    assert edicao_video.escolhas_certas({abaixo: [204, 120]})[abaixo] == [204, 120]
    for errado in (None, [204], [0, 180], [204, 60], [204, 400], ["204", 180], [204.5, 180], [True, 180]):
        assert abaixo not in edicao_video.escolhas_certas({abaixo: errado})
    x, y = edicao_video.centro_da_miniatura(120)
    assert edicao_video.centro_da_miniatura(120, desce=204) == (x, y + 204)


@pytest.mark.parametrize("estilo", ["", "normal"])
def test_com_o_titulo_do_criador_no_alto_a_normal_tambem_ganha_os_textos_curtos(monkeypatch, tmp_path, estilo):
    _versoes_de_mentira(monkeypatch)
    _textos_da_tela(monkeypatch, {"nome": "Kit de gloss", "gancho": "Já sei o que dar", "vantagem": "Brilha", "chamada": "Garanta o seu",
                                  "manchetes": "vidro", "legendas": [], "lugares": ["alto"], "canto_ocupado": True,
                                  "outro_canto_ocupado": True, "por_cima": [POV_NO_MEIO_DO_ALTO]})
    monkeypatch.setattr(estilos_da_edicao, "textos_da_normal", lambda *_a, **_k: [
        {"inicio": 3.0, "fim": 6.0, "texto": "Abri a caixa agora", "forte": "agora"}])
    vistos, recebidos = [], []
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", lambda _v, lugares, _n, o_que, **_k: (
        vistos.append((o_que, [lugar[2][1] for lugar in lugares])) or [False] * len(lugares), ""))

    def editar_2(*_a, escolhas=None, momentos=(), **_mais):
        recebidos.append((escolhas.get(edicao_video.MINIATURA_ABAIXO), [momento["texto"] for momento in momentos]))
        return "", {"textos": [], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    motivo, _como, _porque = edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "r.mp4"), "Kit de gloss",
                                                             escolhas=edicao_video.ESCOLHAS_PADRAO, estilo=estilo)
    assert motivo == "" and recebidos == [([204, edicao_video.LARGURA_DA_MINIATURA], ["Abri a caixa agora"])]
    # Primeiro a miniatura, e os textos conferidos já embaixo do título dele.
    assert vistos[0][0] == edicao_video.A_FOTO_DO_ANUNCIO
    assert vistos[1][0] == edicao_video.UM_TEXTO_NOSSO and min(vistos[1][1]) > POV_NO_MEIO_DO_ALTO[3] * 12.8


def test_no_que_vai_ao_ar_ela_vai_embaixo_do_texto_do_criador_e_o_editar_a_repete(monkeypatch, tmp_path):
    import json

    import registro_processos as rp
    _versoes_de_mentira(monkeypatch)
    dos_dois = {"nome": "Tênis casual", "vantagem": "Leve", "chamada": "Toque aqui", "lugares": ["meio"], "canto_ocupado": True,
                "outro_canto_ocupado": True, "por_cima": [POV_NO_MEIO_DO_ALTO]}
    _textos_da_tela(monkeypatch, dos_dois)
    perguntas, recebidos = [], []
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", lambda video, lugares, nome, o_que, **_k: perguntas.append(o_que)
                        or ([True, False, False] if o_que == edicao_video.A_FOTO_DO_ANUNCIO else [False] * len(lugares), ""))

    def editar_2(*_a, escolhas=None, **_mais):
        recebidos.append((_a[10], escolhas["miniatura"], escolhas.get(edicao_video.MINIATURA_ABAIXO)))
        return "", {"textos": [], "legendas": 0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    anotado, destino = {}, str(tmp_path / "rascunho.mp4")
    certa = (edicao_video.LARGURA_DA_MINIATURA, edicao_video.MINIATURA_A_DIREITA, [204, edicao_video.LARGURA_DA_MINIATURA])
    motivo, como, _porque = edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Tênis", anotar=anotado,
                                                            escolhas=edicao_video.ESCOLHAS_PADRAO)
    assert motivo == "" and recebidos == [certa] and perguntas.count(edicao_video.A_FOTO_DO_ANUNCIO) == 1
    assert edicao_video.SEM_A_MINIATURA not in como and edicao_video.COM_A_MINIATURA_MENOR not in como
    registro = rp.sequencia("shopee_video", edicao_video.PROCESSO_DO_CANTO, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [
        (edicao_video.MINIATURA_EMBAIXO_DO_CRIADOR,
         "desceu 16% da altura, com 180 px; em cima do produto ou de um rosto em 1 de 3 momento(s)")]
    # O Editar ✏️ a põe no mesmo lugar, sem perguntar de novo; sem ela no painel, nada vai.
    guardado = json.loads(json.dumps(anotado["refazer"]))
    perguntas.clear()
    assert edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado)[0] == "" and recebidos[-1] == certa
    edicao_video.refazer_para_postar("v.mp4", b"foto", destino, guardado, lado=edicao_video.SEM_MINIATURA)
    assert recebidos[-1][:2] == (0, edicao_video.SEM_MINIATURA) and perguntas == []
    # No corpo que o Claude editou, os cantos já foram conferidos nele: ela fica no canto, inteira, também por cima da reserva.
    monkeypatch.setattr(edicao_video, "letras_no_canto", lambda corpo, escolhas: 0.0)
    no_canto = (edicao_video.LARGURA_DA_MINIATURA, edicao_video.MINIATURA_A_DIREITA, None)
    edicao_video.editar_para_postar("v.mp4", b"foto", destino, "Tênis", corpo_da_skill="corpo.mp4",
                                    escolhas=edicao_video.ESCOLHAS_PADRAO)
    assert recebidos[-1] == no_canto
    edicao_video.refazer_para_postar("corpo.mp4", b"foto", destino, dict(guardado, da_skill=True))
    assert recebidos[-1] == no_canto

"""O desenho do comercial (desenho_do_comercial) e o recorte da foto (recorte_da_foto), em tamanho pequeno e sem o modelo do recorte."""
import json
import os

import cv2
import numpy as np
import pytest

import desenho_do_comercial as desenho
import recorte_da_foto as recorte

VERMELHO = (40, 40, 200)        # BGR


@pytest.fixture(scope="module")
def caixa(tmp_path_factory):
    """Uma caixa vermelha recortada, em pé, com a foto dela maior do que ela."""
    foto = np.zeros((400, 400, 4), np.uint8)
    foto[90:330, 60:340] = (*VERMELHO, 255)
    caminho = str(tmp_path_factory.mktemp("comercial") / "caixa.png")
    cv2.imwrite(caminho, foto)
    return caminho


def _plano(caixa, cenario="madeira", **campos):
    tomada = {"cenario": cenario, "parede": "#4f6d75", "lado": 1, "semente": 7, "comeca": 0, "fim": 2.0, "de": [-0.3, 0.55, 3.2],
              "ate": [0.3, 0.55, 2.8], "olha": [0, 0.09], "olha_ate": [0, 0.08], **campos}
    return {"foto": caixa, "inclinacao": 8, "duracao": 2.0, "escala": 0.12, "tomadas": [tomada]}


@pytest.mark.parametrize("cenario", sorted(desenho.CENARIOS))
def test_o_produto_fica_em_pe_na_bancada_com_a_cor_dele(caixa, cenario):
    quadro = desenho.Filme(_plano(caixa, cenario)).quadro(1.0)
    altura, largura = quadro.shape[:2]
    assert (largura, altura) == (round(desenho.LARGURA * 0.12), round(desenho.ALTURA * 0.12)) and quadro.dtype == np.uint8
    vermelho = (quadro[:, :, 0] > quadro[:, :, 1] * 2.2) & (quadro[:, :, 0] > 45)
    linhas, colunas = np.where(vermelho)
    # A caixa inteira aparece no meio da tela, com o pé logo acima da seta da edição (54%).
    assert abs(colunas.mean() / largura - 0.5) < 0.06 and 0.50 < linhas.max() / altura < 0.57 and vermelho.mean() > 0.10
    # Longe dela, a cena tem parede e bancada de cores diferentes.
    assert np.abs(quadro[4:14].reshape(-1, 3).mean(0) - quadro[-14:-4].reshape(-1, 3).mean(0)).max() > 8


@pytest.mark.parametrize("cenario", ["madeira", "cimento"])
def test_o_movel_fica_no_chao_que_vem_ate_a_camera(caixa, cenario):
    # Na bancada, a frente dela aparece embaixo do produto; no chão, é a mesma superfície até o pé da tela.
    perto = dict(de=[0, 0.45, 1.9], ate=[0, 0.45, 1.9], olha=[0, 0.30], olha_ate=[0, 0.30])
    filmes = [desenho.Filme(dict(_plano(caixa, cenario, **perto), no_chao=no_chao)) for no_chao in (False, True)]
    na_bancada, no_chao = (filme.cenario(filme.plano["tomadas"][0]) for filme in filmes)
    assert len(na_bancada.planos) == 3 and len(no_chao.planos) == 2 and no_chao.frente is None
    assert no_chao.parede.origem[2] < na_bancada.parede.origem[2]                    # a parede, mais longe: os pés de trás ficam no chão
    assert filmes[1].produto.volume.max() < filmes[0].produto.volume.max() * 0.4     # e a perna fina não entorta
    # O chão passa por baixo da câmera, e o que está atrás dela nunca aparece: em cima, só a parede.
    parede, quadro = no_chao.planos[0], filmes[1].quadro(1.0)
    no_chao.planos = (parede,)
    so_a_parede = filmes[1].quadro(1.0)
    alto, baixo = slice(0, len(quadro) // 8), slice(-len(quadro) // 8, None)
    assert np.abs(quadro[alto].astype(int) - so_a_parede[alto]).max() <= 2
    assert np.abs(quadro[baixo].astype(int) - so_a_parede[baixo]).mean() > 8


def test_a_sombra_da_perna_fina_e_uma_so_e_nao_um_pente(tmp_path):
    # Na cadeira (25/12/2026), cada fatia do volume fazia a sombra dela, e a da perna saía listrada no chão.
    foto = np.zeros((600, 600, 4), np.uint8)
    foto[60:200, 100:500], foto[200:560, 120:140], foto[200:560, 460:480] = ((60, 90, 150, 255),) * 3
    caminho = str(tmp_path / "banqueta.png")
    desenho.cv2.imwrite(caminho, foto)
    filme = desenho.Filme(dict(_plano(caminho, "cimento"), no_chao=True))
    cenario = filme.cenario(filme.plano["tomadas"][0])
    livre, _aberto = filme.produto.sombra(cenario.sol, cenario.tampo, *cenario.tampo.sol.shape[:2])
    # Em cada linha do chão, para o lado, o sol volta no máximo entre a sombra de uma perna e a da outra.
    for linha in (livre < 0.5).astype(np.int8):
        assert np.count_nonzero(np.diff(linha) == 1) <= 3


def test_a_camera_anda_e_o_sol_entra_em_cena(caixa):
    filme = desenho.Filme(_plano(caixa, luz={"chega": [0.2, 1.0]}))
    escuro, claro = (filme.quadro(t).astype(np.float32) for t in (0.0, 1.9))
    assert claro.mean() > escuro.mean() * 1.4 and np.abs(claro - escuro).max() > 60
    # A que sai, ao contrário.
    filme = desenho.Filme(_plano(caixa, luz={"vai": [0.2, 1.0]}))
    assert filme.quadro(1.9).mean() < filme.quadro(0.0).mean()


def test_o_mesmo_segundo_da_sempre_o_mesmo_quadro(caixa):
    # O vídeo sai em pedaços, cada um num processo: a emenda não pode aparecer.
    um, outro = (desenho.Filme(_plano(caixa)).quadro(0.7) for _ in range(2))
    assert np.array_equal(um, outro)


def test_a_poeira_da_luz_nunca_passa_na_frente_do_produto(caixa):
    # No chinelo preto de 25/12/2026, o grão claro na frente dele parecia uma mancha do produto.
    com, sem = desenho.Filme(_plano(caixa)), desenho.Filme(_plano(caixa))
    com.poeira = np.random.default_rng(1).uniform([-0.5, 0.0, 0.3], [0.5, 1.0, 0.6], (60, 3))       # entre a câmera e ele
    sem.poeira = sem.poeira + 99
    com, sem = com.quadro(1.0).astype(int), sem.quadro(1.0).astype(int)
    vermelho, mudou = (sem[:, :, 0] > sem[:, :, 1] * 2.2) & (sem[:, :, 0] > 45), np.abs(com - sem).max(2)
    assert vermelho.mean() > 0.10 and mudou[vermelho].max() <= 2 and mudou[~vermelho].max() > 8


def test_o_produto_faz_sombra_na_bancada(caixa):
    cenario = desenho.Filme(_plano(caixa)).cenario(_plano(caixa)["tomadas"][0])
    produto = desenho.Produto(caixa, 8)
    livre, perto = produto.sombra(cenario.sol, cenario.tampo, *cenario.tampo.sol.shape[:2])
    assert livre.min() < 0.2 and livre.max() > 0.95 and perto.min() < 0.5


@pytest.mark.parametrize("cenario", sorted(desenho.CENARIOS))
def test_o_deitado_na_mesa_aparece_de_cima_com_a_sombra_em_volta(caixa, cenario):
    plano = dict(_plano(caixa, cenario, de=[0, 0.1, 2.9], ate=[0, 0.1, 2.9], olha=[0, 0.1], olha_ate=[0, 0.1]), deitado=True)
    filme = desenho.Filme(plano)
    quadro = filme.quadro(1.0)
    vermelho = (quadro[:, :, 0] > quadro[:, :, 1] * 2.2) & (quadro[:, :, 0] > 45)
    linhas, colunas = np.where(vermelho)
    assert abs(colunas.mean() / quadro.shape[1] - 0.5) < 0.05 and vermelho.mean() > 0.10
    # Uma mesa só, atrás dele: a sombra cai perto, para o lado aonde o sol vai, e não há beira de bancada.
    do_cenario = filme.cenario(plano["tomadas"][0])
    assert len(do_cenario.planos) == 1 and do_cenario.distancia(filme.camera(plano["tomadas"][0], 0)) == pytest.approx(2.9, abs=0.02)
    mesa = do_cenario.planos[0]
    livre, perto = filme.produto.sombra_deitado(do_cenario.sol, mesa, *mesa.sol.shape[:2])
    altura, largura = livre.shape
    escuros = np.where(livre < 0.5)
    embaixo = np.where(perto < 0.35)
    assert 0.05 < (livre < 0.5).mean() < 0.35 and escuros[1].mean() > embaixo[1].mean() and escuros[0].mean() > embaixo[0].mean()
    # O volume do deitado é menor: de cima, ele quase não tem lado.
    assert filme.produto.volume.max() < desenho.Produto(caixa, 8).volume.max() * 0.6


def test_as_folhas_balancam_sem_sair_da_forma(caixa):
    # O vento só verga a folha um pouco: no fim do vídeo, ela ainda é a do começo.
    def sombra(nome, t):
        return (desenho.SOMBRAS[nome](300, t) < 128).astype(np.float32)
    for nome in ("palmeira", "ramos"):
        antes, depois = sombra(nome, 0.5), sombra(nome, 25.0)
        assert 0.4 < (antes * depois).sum() / antes.sum() and abs(depois.mean() / antes.mean() - 1) < 0.25


def test_a_luz_da_janela_nao_cobre_a_cena_inteira():
    # 25/12/2026, o 1º comercial feito no servidor: as frestas da persiana na tela toda, e o produto sumido entre as listras.
    for nome in ("janela", "persiana"):
        claro = desenho.SOMBRAS[nome](300, 1.0) > 128
        linhas, colunas = np.where(claro)
        assert colunas.max() - colunas.min() < 300 * 0.4 and linhas.max() - linhas.min() < 300 * 0.5 and claro.mean() > 0.06


def test_o_programa_da_os_quadros_e_o_video(caixa, tmp_path, monkeypatch):
    plano = tmp_path / "plano.json"
    plano.write_text(json.dumps(_plano(caixa)), encoding="utf-8")
    assert desenho.main([str(plano), str(tmp_path / "quadros"), "0.5", "1.5"]) == 0
    assert sorted(os.listdir(tmp_path / "quadros")) == ["q_00.50.png", "q_01.50.png"]
    pedido = []
    monkeypatch.setattr(desenho.base, "em_pedacos",
                        lambda quadros, plano, total, destino, partes, pedacos: pedido.append((total, destino, len(list(quadros(plano, 0, 2))))))
    assert desenho.main([str(plano), "video.mp4"]) == 0
    assert pedido == [(60, "video.mp4", 2)] and not desenho._prontas
    assert desenho.main([]) == 2


# --- O recorte ---

def _foto(fundo=250, caixa=(200, 250, 500, 620), lado=700):
    foto = np.full((lado, lado, 3), fundo, np.uint8)
    x1, y1, x2, y2 = caixa
    foto[y1:y2, x1:x2] = VERMELHO
    return foto


def test_so_a_foto_de_fundo_liso_e_claro_vai_ao_recorte(tmp_path):
    assert recorte.fundo_liso(_foto()) and not recorte.fundo_liso(_foto(120))
    assert not recorte.fundo_liso(_foto(caixa=(0, 0, 700, 300)))
    degrade = np.repeat(np.linspace(150, 255, 700)[None, :, None], 700, 0).repeat(3, 2).astype(np.uint8)
    assert not recorte.fundo_liso(degrade)
    caminho = str(tmp_path / "foto.png")
    cv2.imwrite(caminho, degrade)
    assert recorte.recortar(caminho, str(tmp_path / "saida.png")) == {"motivo": recorte.FUNDO}
    assert recorte.recortar(str(tmp_path / "nao_ha.png"), "saida.png") == {"erro": "a foto não abre"}


def _de_mentira(monkeypatch):
    """No lugar da rede do recorte (170 MB), o que não é claro na foto."""
    monkeypatch.setattr(recorte, "contorno", lambda foto: (foto.min(2) < 200).astype(np.float32))


def test_o_recorte_mede_o_produto_e_guarda_ele_sem_o_fundo(tmp_path, monkeypatch, capsys):
    _de_mentira(monkeypatch)
    monkeypatch.setattr(recorte, "NITIDEZ", "")     # a foto só ampliada: a rede dela tem o teste mais embaixo
    caminho, saida = str(tmp_path / "foto.png"), str(tmp_path / "saida.png")
    cv2.imwrite(caminho, _foto())
    assert recorte.main([caminho, saida]) == 0
    medido = json.loads(capsys.readouterr().out)
    assert medido["foto"] == [700, 700] and medido["pedacos"] == 1 and not medido["cortado"]
    assert (medido["largura"], medido["altura"]) == pytest.approx((0.427, 0.527), abs=0.003)
    assert (medido["esquerda"], medido["alto"]) == pytest.approx((200 / 700, 250 / 700), abs=0.003)
    assert medido["cores"][0][:3] == pytest.approx([200, 40, 40], abs=3)
    feito = cv2.imread(saida, cv2.IMREAD_UNCHANGED)
    assert feito.shape == (1400, 1400, 4) and feito[20, 20, 3] == 0 and feito[800, 700, 3] == 255
    # A cor do produto é a da foto, também na beirada: nenhum fio branco em volta.
    assert np.abs(feito[800, 700, :3].astype(int) - VERMELHO).max() < 8
    assert feito[510:1230, 402:410, :3].min(2).max() < 90


@pytest.mark.parametrize("caixa, motivo", [((340, 340, 370, 380), recorte.PEQUENO), ((200, 250, 500, 699), recorte.CORTADO)])
def test_o_recorte_diz_por_que_a_foto_nao_serve(tmp_path, monkeypatch, caixa, motivo):
    _de_mentira(monkeypatch)
    monkeypatch.setattr(recorte, "fundo_liso", lambda foto: True)
    cv2.imwrite(str(tmp_path / "foto.png"), _foto(caixa=caixa))
    assert recorte.recortar(str(tmp_path / "foto.png"), str(tmp_path / "saida.png")) == {"motivo": motivo}
    assert not os.path.exists(tmp_path / "saida.png")
    em_pedacos = recorte.medidas(np.float32(np.tile(np.kron([[1, 0]], np.ones((40, 20))), (1, 4))))
    assert em_pedacos["pedacos"] == 4 and recorte.por_que_nao_serve(dict(em_pedacos, cortado=False), _foto()) == recorte.SOLTO
    assert recorte.medidas(np.zeros((10, 10)))["area"] == 0


def test_a_rede_da_nitidez_vem_no_repositorio_e_nao_muda_a_cor():
    assert os.path.exists(recorte.NITIDEZ)
    foto = _foto(caixa=(20, 20, 70, 70), lado=90)
    grande = recorte.nitida(foto)
    assert grande.shape == (180, 180, 3) and np.abs(grande[90, 90] - VERMELHO).max() < 12 and np.abs(grande[8, 8] - 250).max() < 8


def test_sem_lugar_no_disco_o_modelo_nao_e_baixado(tmp_path, monkeypatch):
    monkeypatch.setattr(recorte, "PASTA_DO_MODELO", str(tmp_path / "recorte"))
    monkeypatch.setattr(recorte.shutil, "disk_usage", lambda pasta: type("Disco", (), {"free": 10}))
    assert not recorte.tem_o_modelo() and recorte.baixar_o_modelo() == "pouco lugar no disco"

    def pela_metade(_endereco, destino):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"x")
    monkeypatch.setattr(recorte.shutil, "disk_usage", lambda pasta: type("Disco", (), {"free": 10 ** 12}))
    monkeypatch.setattr(recorte.urllib.request, "urlretrieve", pela_metade)
    assert recorte.baixar_o_modelo() == "veio pela metade" and os.listdir(tmp_path / "recorte") == []

"""A contagem dos Vídeos em Destaque da página do produto (destaques_shopee_video): a leitura, a guarda e a escolha."""
from datetime import datetime, timedelta

import pytest

import assistente_shopee_video as assistente
import destaques_shopee_video as destaques
import postador_shopee_video as ps
from conftest import consultar, inserir
from fuso import fuso_horario

LARGURA, ALTURA, MARGEM, CARTAO, PASSO = 1080, 2520, 32, 403, 424


class PaginaDoProduto:
    """
    A página completa do produto com o carrossel de `quantos` vídeos (24/12/2026, no Motorola): as telas de cima, a dos
    Vídeos em Destaque e a loja. O dedo no carrossel o leva até onde ele vai; solto, ele não segue.
    """

    def __init__(self, quantos, textos=None, telas_antes=3, demora=0):
        self.quantos, self.textos, self.telas_antes, self.demora = quantos, textos or {}, telas_antes, demora
        self.tela, self.andou, self.arrastos, self.toques = 0, 0, 0, []

    def window_size(self):
        return LARGURA, ALTURA

    def click(self, x, y):
        self.toques.append((x, y))

    def swipe(self, *_pontos):
        self.tela += 1

    def swipe_points(self, pontos, _segundos):
        (de, y), ate = pontos[0], pontos[-1][0]
        assert 519 < y < 949, "o dedo fica na foto do cartão"
        fim = max(0, 2 * MARGEM + CARTAO + PASSO * (self.quantos - 1) - LARGURA)
        self.andou, self.arrastos = min(fim, self.andou + de - ate - 24), self.arrastos + 1

    def dump_hierarchy(self):
        nos = []
        if self.tela < self.telas_antes:
            nos.append(("Avaliações do Produto", "", (32, 900, 500, 950)))
        else:
            if self.quantos and self.demora <= 0:
                nos.append(("Vídeos em Destaque", "", (32, 451, 345, 493)))
                for n in range(self.quantos):
                    x1 = MARGEM + PASSO * n - self.andou
                    caixa = (max(0, x1), 519, min(LARGURA, x1 + CARTAO), 1235)
                    if caixa[0] < caixa[2]:
                        nos.append(("", "com.shopee.br:id/rn_vod_player_view_with_texture", caixa))
                        if self.textos.get(n) and caixa[2] - caixa[0] > 42:
                            nos.append((self.textos[n], "", (caixa[0] + 21, 1135, caixa[2] - 21, 1214)))
            self.demora -= 1
            nos.append(("Ver loja", "", (900, 1450, 1050, 1500)))
        return "<hierarchy>" + "".join(
            f'<node text="{texto}" resource-id="{ident}" class="android.view.ViewGroup" package="com.shopee.br" '
            f'bounds="[{x1},{y1}][{x2},{y2}]" />' for texto, ident, (x1, y1, x2, y2) in nos) + "</hierarchy>"


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(destaques.time, "sleep", lambda _s: None)


@pytest.mark.parametrize("quantos", [1, 2, 3, 4, 5, 6, 8, 12])
@pytest.mark.parametrize("com_texto", [True, False])
def test_conta_os_cartoes_arrastando_o_carrossel_sem_tocar_em_nada(quantos, com_texto):
    # Dois com a mesma legenda e o 1º sem nenhuma, como no Motorola: quem diz qual é cada um é a posição.
    textos = {n: "Gostei muito" if n in (2, 3) else f"Vídeo {n}" for n in range(1, quantos)} if com_texto else {}
    pagina = PaginaDoProduto(quantos, textos)
    tela = destaques.achar_o_carrossel(pagina)
    assert destaques.contar_no_carrossel(pagina, tela, ate=12) == quantos and not pagina.toques
    assert pagina.arrastos <= quantos
    # Na escolha, basta saber que passou de 5.
    pagina = PaginaDoProduto(quantos, textos)
    contados = destaques.contar_no_carrossel(pagina, destaques.achar_o_carrossel(pagina))
    assert contados == quantos if quantos <= 5 else contados > 5
    assert pagina.arrastos <= 4


def test_o_produto_sem_videos_a_loja_vista_antes_e_a_pagina_que_demora():
    assert destaques.achar_o_carrossel(PaginaDoProduto(0)) == ""
    # O carrossel que carrega depois da loja: o robô espera e lê de novo.
    pagina = PaginaDoProduto(3, demora=1)
    assert destaques.contar_no_carrossel(pagina, destaques.achar_o_carrossel(pagina)) == 3
    # A página que não chega nem à loja: não sabe.
    assert destaques.achar_o_carrossel(PaginaDoProduto(3, telas_antes=99)) is None


def test_na_verificacao_e_no_botao_de_comprar_nada_e_arrastado(monkeypatch):
    pagina = PaginaDoProduto(4)
    tela = destaques.achar_o_carrossel(pagina)
    monkeypatch.setattr(ps, "proibido_no_ponto", lambda _tela, _x, _y: True)
    assert destaques.contar_no_carrossel(pagina, tela) is None and not pagina.arrastos
    monkeypatch.setattr(ps, "eh_verificacao", lambda _tela: True)
    assert destaques.achar_o_carrossel(PaginaDoProduto(4)) is None


def test_o_quanto_andou_pela_legenda_e_pela_posicao():
    antes = [(32, ""), (456, "a"), (880, "b")]
    assert destaques.quanto_andou(antes, [(-300, ""), (124, "a"), (548, "b")], 424) == 332
    assert destaques.quanto_andou([(32, ""), (456, "")], [(-203, ""), (221, "")], 424) == 235
    assert destaques.quanto_andou([(32, ""), (456, "")], [(33, ""), (457, "")], 424) == -1


def test_a_contagem_vale_uma_semana_e_o_que_nao_deu_para_contar_um_dia():
    hoje = datetime(2026, 12, 24, 12, tzinfo=fuso_horario)
    destaques.anotar("v1", "11", 3, hoje)
    destaques.anotar("v2", "22", 6, hoje)
    destaques.anotar("v3", "33", None, hoje)
    destaques.anotar("v4", "", None, hoje)
    assert destaques.contagens(hoje) == {"11": 3, "22": 6} and destaques.quantos_tem(11, hoje) == 3
    assert [destaques.lugar(n) for n in (0, 5, 6, None)] == [0, 0, 2, 1]
    # O lugar na página que quase ninguém abre não vale nada; o de mais de 5 continua por último.
    assert [destaques.lugar(2, vendidos) for vendidos in (0, 9, 10, None)] == [1, 1, 0, 0] and destaques.lugar(6, 0) == 2
    fila = [(f"v{n}", f"link{n}") for n in range(1, 6)]
    assert destaques.por_contar(fila, hoje) == [("v5", "link5")]
    assert destaques.por_contar(fila, hoje + timedelta(days=2)) == [("v3", "link3"), ("v5", "link5")]
    assert [ident for ident, _link in destaques.por_contar(fila, hoje + timedelta(days=8))] == ["v1", "v2", "v3", "v5"]
    assert destaques.resumo(hoje) == {"contados": 2, "com_lugar": 1, "sem_nenhum": 0}
    # Outro vídeo do mesmo produto não conta de novo, e o que passou do prazo sai do banco.
    destaques.anotar("v6", "11", agora=hoje + timedelta(days=6), contado=False)
    assert destaques.por_contar([("v6", "x")], hoje + timedelta(days=6)) == []
    destaques.anotar("v7", "77", 0, hoje + timedelta(days=9))
    assert set(destaques._ler()[0]) == {"77"} and set(destaques._ler()[1]) == {"v6", "v7"}


def test_os_passos_do_rafael_dizem_quantos_videos_a_pagina_ja_tem():
    dica = assistente.dica_do_destaque
    assert dica(None) == dica({"destaques": None}) == assistente.DICA_DO_DESTAQUE
    assert "ainda não há nenhum" in dica({"destaques": 0}) and "há só 1 em" in dica({"destaques": 1})
    assert "são só 4 em" in dica({"destaques": 4}) and assistente.BOTAO_OUTRO not in dica({"destaques": 4})
    assert "mais de 5" in dica({"destaques": 6}) and assistente.BOTAO_OUTRO in dica({"destaques": 6})
    # O produto que já vendeu pelos vídeos dele não pede para trocar, com qualquer número.
    for escolha in ({"ja_vendeu": 304, "destaques": 6}, {"campeao": True}):
        assert "já vendeu pelos seus vídeos: poste" in dica(escolha) and assistente.BOTAO_OUTRO not in dica(escolha)
    linha = assistente.linha_da_escolha({"entre": 10, "valor": 3, "vendas": 200, "nota": 4.8, "destaques": 2})
    assert "porque o produto ainda tem lugar nos Vídeos em Destaque" in linha
    # Em 24/12/2026, às 18h33, a mochila de 0 vendidos ganhou a vez pelo lugar na página.
    linha = assistente.linha_da_escolha({"entre": 10, "valor": 31, "vendas": 0, "nota": 4.9, "destaques": 2})
    assert "por pagar e vender mais" in linha and "sem venda recente no anúncio, nota 4,9" in linha and "0 vendidos" not in linha


def test_o_envio_guarda_a_contagem_para_a_medicao():
    assistente.registrar("v1", "enviado", contagem=3)
    assistente.registrar("v2", "enviado", contagem=0)
    assistente.registrar("v3", "enviado", contagem=None)
    assert [consultar("SELECT destaques FROM shopee_video_enviados WHERE id_unico = ?", v)[0] for v in ("v1", "v2", "v3")] == [
        "3", "0", ""]

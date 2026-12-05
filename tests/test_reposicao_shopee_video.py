"""Os posts do robô da Shopee Vídeo que perderam o anúncio (P364 1): a conferência do dia e o aviso ao Rafael."""
from datetime import datetime

import pytest

import api_shopee
import reposicao_shopee_video as repo
import robo_shopee_video as robo
from conftest import consultar, inserir
from fuso import fuso_horario


def momento(texto):
    return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)


def _post(item, postado_em, anuncio, link_post, a_mais=None):
    ident = robo.criar("video:1", None)
    itens = [{"item": item, "a_mais": False}] + ([{"item": a_mais, "a_mais": True}] if a_mais else [])
    robo.atualizar(ident, estado="postado", postado_em=postado_em, titulo="Luz que muda a mesa", link=link_post,
                   produtos=[anuncio], anuncios=[anuncio], itens=itens, link_post=link_post)
    return ident


def _oferta(item, nome, nota, vendidos, preco=50.0, comissao=0.05):
    return {"itemId": item, "productName": nome, "productLink": f"https://shopee.com.br/product/9/{item}",
            "priceMin": preco, "ratingStar": nota, "sales": vendidos, "commissionRate": comissao,
            "sellerCommissionRate": comissao, "shopeeCommissionRate": 0.015}


@pytest.fixture
def api(monkeypatch):
    """A API de afiliado de mentira: o que cada item responde, consulta a consulta, e as ofertas da busca."""
    respostas = {"111": [True], "222": [False, False], "333": [None], "444": [False, True], "555": [False, False]}
    consultas, buscas = [], []

    async def produto_a_venda(loja, item):
        consultas.append(item)
        fila = respostas[item]
        return fila.pop(0) if len(fila) > 1 else fila[0]

    async def buscar_ofertas_shopee(termo, limite=10, sort_type=2, **_):
        buscas.append(termo)
        return [_oferta("222", "Luminária LED de mesa articulada", 4.9, 900),
                _oferta("901", "Luminária LED de mesa articulada recarregável", 4.2, 5000, comissao=0.12),
                _oferta("902", "Luminária LED de mesa articulada 3 cores", 4.8, 350, comissao=0.08),
                _oferta("903", "Luminária LED de mesa articulada sem fio", 4.7, 40, comissao=0.2)]

    monkeypatch.setattr(api_shopee, "produto_a_venda", produto_a_venda)
    monkeypatch.setattr(api_shopee, "buscar_ofertas_shopee", buscar_ofertas_shopee)
    monkeypatch.setattr(repo.time, "sleep", lambda segundos: None)
    return consultas, buscas


def test_post_que_perdeu_o_anuncio_vai_ao_privado_com_o_mesmo_produto_em_outra_loja(api):
    # Escolha do Rafael (04/12/2026, P364 1): uma vez por dia, os produtos do vídeo dos posts do robô dos últimos 30
    # dias são conferidos pela API; o que ela não acha em duas consultas seguidas vai ao privado do Rafael, com o
    # link do post e o mesmo produto em outra loja (nota 4,5 e 100 vendidos ou mais), e fica guardado para o robô
    # pôr num vídeo novo depois do curso.
    consultas, buscas = api
    _post("111", "2026-12-01 10:00:00", "Copo térmico inox 500 ml", "https://s.shopee.com.br/post-1")
    _post("222", "2026-11-20 15:00:00", "Luminária LED de mesa articulada", "https://s.shopee.com.br/post-2",
          a_mais="555")
    _post("333", "2026-11-25 09:00:00", "Garrafa de vidro 1 litro", "https://s.shopee.com.br/post-3")
    _post("444", "2026-11-28 18:00:00", "Tapete de banheiro que seca", "https://s.shopee.com.br/post-4")
    # O post de mais de 30 dias fica de fora.
    _post("555", "2026-10-20 10:00:00", "Kit de pincéis", "https://s.shopee.com.br/post-5")
    avisos = []
    agora = momento("2026-12-05 11:37")
    assert repo.conferir(agora, avisar=avisos.append) == 1
    # O 111 está à venda, o 333 ficou sem resposta (não conta como sumido) e o 444 voltou na 2ª consulta; o produto
    # a mais (555) e o post antigo não são conferidos.
    assert sorted(consultas) == ["111", "222", "222", "333", "444", "444"]
    assert buscas == ["Luminária LED de mesa articulada"]
    assert avisos == [
        repo.CABECALHO_DO_AVISO + "\n\nProduto: Luminária LED de mesa articulada\nPost: https://s.shopee.com.br/post-2\n"
        "O mesmo produto em outra loja (pelo nome do anúncio, nota 4,5 e 100 vendidos ou mais): "
        "Luminária LED de mesa articulada 3 cores\nhttps://shopee.com.br/product/9/902"]
    guardado = robo.db.ler_config(repo.CHAVE_DAS_REPOSICOES)
    assert list(guardado["sumidos"]) == ["222"] and guardado["sumidos"]["222"]["novo"]["item"] == "902"
    assert repo.ja_conferiu_hoje(agora) and not repo.ja_conferiu_hoje(momento("2026-12-06 08:00"))
    assert consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ?",
                     repo.PROCESSO_DA_CONFERENCIA) == (
        "com post sem o anúncio", "4 post(s), 3 anúncio(s) conferido(s), 1 sem resposta da API; 1 sem o anúncio, "
        "1 com o mesmo produto em outra loja", 1)
    # No dia seguinte, o sumido já avisado não volta ao privado nem é consultado de novo.
    consultas.clear()
    avisos.clear()
    assert repo.conferir(momento("2026-12-06 11:37"), avisar=avisos.append) == 0
    assert avisos == [] and "222" not in consultas


def test_sem_o_mesmo_produto_bom_em_outra_loja_o_aviso_diz(api, monkeypatch):
    async def sem_ofertas(termo, limite=10, sort_type=2, **_):
        return [_oferta("903", "Luminária LED de mesa articulada sem fio", 4.7, 40)]

    monkeypatch.setattr(api_shopee, "buscar_ofertas_shopee", sem_ofertas)
    _post("222", "2026-11-20 15:00:00", "Luminária LED de mesa articulada", "")
    avisos = []
    assert repo.conferir(momento("2026-12-05 11:37"), avisar=avisos.append) == 1
    assert avisos[0].endswith("Não achei o mesmo produto em outra loja com nota 4,5 e 100 vendidos ou mais.")
    assert "Post:" not in avisos[0]
    assert robo.db.ler_config(repo.CHAVE_DAS_REPOSICOES)["sumidos"]["222"]["novo"] is None


def test_sumidos_do_mesmo_dia_vao_juntos_e_a_memoria_esquece_os_velhos():
    # Os sumidos do dia vão juntos ao privado, em mensagens de até TAMANHO_DO_AVISO letras, sem uma enxurrada de avisos.
    novos = [(f"Produto número {n} com um nome comprido de anúncio", f"https://s.shopee.com.br/post-{n}", None)
             for n in range(40)]
    avisos = repo.avisos_dos_sumidos(novos)
    assert len(avisos) > 1 and all(len(aviso) <= repo.TAMANHO_DO_AVISO for aviso in avisos)
    assert all(aviso.startswith(repo.CABECALHO_DO_AVISO) for aviso in avisos)
    assert sum(aviso.count("Produto: ") for aviso in avisos) == 40
    assert repo.avisos_dos_sumidos([]) == []
    # A memória guarda cada sumido por DIAS_NA_MEMORIA dias.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    robo.db.salvar_config(repo.CHAVE_DAS_REPOSICOES, {"sumidos": {
        "1": {"visto_em": "2026-08-01 11:37:00"}, "2": {"visto_em": "2026-11-30 11:37:00"}}})
    assert repo.conferir(momento("2026-12-05 11:37"), avisar=lambda texto: None) == 0
    assert list(robo.db.ler_config(repo.CHAVE_DAS_REPOSICOES)["sumidos"]) == ["2"]

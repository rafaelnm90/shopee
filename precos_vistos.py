"""
Os preços que os robôs veem, para um post só dizer "o menor preço em N dias" quando for verdade: de cada busca de
ofertas da API de afiliado, o menor preço de cada produto em cada dia, por DIAS_GUARDADOS dias.

Quem grava é o api_shopee (anotar), em qualquer robô que busca ofertas; quem lê é o bot_mestre, nos Achadinhos (a oferta
no menor preço vem primeiro na escolha, a que já esteve mais barata vem por último, e a frase vai no post) e nas
respostas do Buscador da Central de Achadinhos. No banco (tabela precos_vistos), só o número do produto, o dia e o preço.
Aqui também fica a conta do preço que é de um acessório (preco_de_acessorio), a mesma em todos os robôs.
Decisão do Claude pela P449 1 (22/12/2026): DECISOES.md, Grupo Público e Achadinhos.
"""
import logging
from datetime import datetime, timedelta

import db
from fuso import fuso_horario

logger = logging.getLogger("Precos_Vistos")

DIAS_GUARDADOS = 30
# O preço só é "o menor em N dias" com história de verdade: visto em pelo menos DIAS_VISTOS dias antes de hoje, o 1º deles
# há DIAS_DE_HISTORIA dias ou mais, e hoje pelo menos QUEDA_MINIMA abaixo do menor de todos (uns centavos não são queda).
DIAS_VISTOS, DIAS_DE_HISTORIA, QUEDA_MINIMA = 3, 7, 0.03
# O que já esteve mais barato que hoje, além desta folga, perde a vez para os outros.
JA_FOI_MAIS_BARATO = 0.10
MENOR_PRECO, SEM_NOVIDADE, MAIS_CARO_QUE_ANTES = 2, 1, 0
# O anúncio em que o preço mais alto passa de tantas vezes o mais baixo: o mais baixo é de um acessório ou de outra peça (a
# meia no anúncio do sapato), e não do produto da foto. Decisão do Claude pela P449 1 (23/12/2026), da aula 309 do curso 25:
# DECISOES.md, Grupo Público e Achadinhos.
VEZES_DO_ACESSORIO = 3

_limpo_no_dia = None


def _criar_tabela(con):
    con.execute("CREATE TABLE IF NOT EXISTS precos_vistos (item TEXT, dia TEXT, preco REAL, PRIMARY KEY (item, dia)) "
                "WITHOUT ROWID")


def preco_de_entrada(oferta):
    """O preço mais baixo do anúncio (o priceMin; sem ele, o price), ou None: o que muda com a cor começa nele."""
    try:
        preco = float(str(oferta.get("priceMin") or oferta.get("price")).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return preco if preco > 0 else None


def preco_de_acessorio(oferta):
    """
    O menor preço do anúncio é de um acessório, e não do produto da foto? Nele, "a partir de R$ 9,90" engana, e "o mais
    barato" também: fica fora dos Achadinhos, do Mais Barato do Buscador, dos carrosséis e da troca de loja da Shopee Vídeo.
    """
    minimo = preco_de_entrada(oferta)
    try:
        maximo = float(str(oferta.get("priceMax")).replace(",", "."))
    except (TypeError, ValueError):
        return False
    return bool(minimo) and maximo > minimo * VEZES_DO_ACESSORIO


def anotar(ofertas, agora=None):
    """Guarda o preço de hoje de cada oferta (os nodes da API). Nunca atrapalha a busca: sem o banco, só um aviso."""
    global _limpo_no_dia
    agora = agora or datetime.now(fuso_horario)
    dia = agora.strftime("%Y-%m-%d")
    linhas = [(str(o["itemId"]), dia, preco_de_entrada(o)) for o in ofertas or () if o.get("itemId") and preco_de_entrada(o)]
    if not linhas:
        return
    try:
        with db.conexao() as con:
            _criar_tabela(con)
            con.executemany("INSERT INTO precos_vistos (item, dia, preco) VALUES (?, ?, ?) "
                            "ON CONFLICT (item, dia) DO UPDATE SET preco = MIN(preco, excluded.preco)", linhas)
            if _limpo_no_dia != dia:
                con.execute("DELETE FROM precos_vistos WHERE dia < ?",
                            ((agora - timedelta(days=DIAS_GUARDADOS)).strftime("%Y-%m-%d"),))
                _limpo_no_dia = dia
    except Exception as e:
        logger.warning(f"⚠️ [Preços] O preço visto não foi guardado: {type(e).__name__}")


def dos_dias_antes(itens, agora=None):
    """{item: (o menor preço, o 1º dia, em quantos dias foi visto)} dos dias antes de hoje; o nunca visto fica de fora."""
    itens = [str(item) for item in itens if item]
    if not itens:
        return {}
    hoje = (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d")
    try:
        with db.conexao() as con:
            _criar_tabela(con)
            return {item: (menor, primeiro, vistos) for item, menor, primeiro, vistos in con.execute(
                "SELECT item, MIN(preco), MIN(dia), COUNT(*) FROM precos_vistos WHERE dia < ? AND item IN "
                f"({','.join('?' * len(itens))}) GROUP BY item", (hoje, *itens))}
    except Exception as e:
        logger.warning(f"⚠️ [Preços] Os preços vistos não foram lidos: {type(e).__name__}")
        return {}


def dias_no_menor(oferta, visto, agora=None):
    """Em quantos dias o preço de agora é o menor que os robôs viram, ou 0 sem história bastante ou sem a queda."""
    preco = preco_de_entrada(oferta)
    if not (preco and visto):
        return 0
    menor, primeiro, vistos = visto
    dias = ((agora or datetime.now(fuso_horario)).date() - datetime.strptime(primeiro, "%Y-%m-%d").date()).days
    return dias if vistos >= DIAS_VISTOS and dias >= DIAS_DE_HISTORIA and preco <= menor * (1 - QUEDA_MINIMA) else 0


def situacao(oferta, visto, agora=None):
    """MENOR_PRECO, MAIS_CARO_QUE_ANTES (o desconto de um preço que subiu antes) ou SEM_NOVIDADE, para a ordem da escolha."""
    if dias_no_menor(oferta, visto, agora):
        return MENOR_PRECO
    preco = preco_de_entrada(oferta)
    return MAIS_CARO_QUE_ANTES if preco and visto and preco > visto[0] * (1 + JA_FOI_MAIS_BARATO) else SEM_NOVIDADE


def frase(oferta, agora=None):
    """A frase do post, "📉 O menor preço que vi em 14 dias", ou "" quando não dá para garantir."""
    dias = dias_no_menor(oferta, dos_dias_antes([oferta.get("itemId")], agora).get(str(oferta.get("itemId"))), agora)
    return f"📉 <b>O menor preço que vi em {dias} dias</b>" if dias else ""

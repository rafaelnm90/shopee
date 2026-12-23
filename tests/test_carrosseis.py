"""Carrosséis de casa no Instagram e no TikTok, a 1ª parte: o plano (tema, produtos, textos e links)."""
import json
import logging
from datetime import datetime

import pytest

import api_gemini
import api_shopee
import carrosseis
import registro_processos
from conftest import rodar, consultar
from fuso import fuso_horario

AGORA = datetime(2026, 12, 13, 15, 0, tzinfo=fuso_horario)


def _oferta(item, nome="Luminária de mesa", preco="50.00", nota=4.8, vendidos=500, comissao="0.08", loja=7):
    return {"itemId": item, "productName": nome, "priceMin": preco, "price": preco, "ratingStar": str(nota),
            "sales": vendidos, "commissionRate": comissao, "imageUrl": f"https://img.exemplo.com/{item}.jpg",
            "productLink": f"https://shopee.com.br/product/{loja}/{item}"}


def _ia(monkeypatch, *respostas):
    fila = list(respostas)
    pedidos = []

    async def gerar(prompt, imagens=None):
        pedidos.append(prompt)
        return fila.pop(0) if fila else None

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    return pedidos


TEMA = json.dumps({"tema": "Luminárias para um quarto aconchegante",
                   "buscas": ["luminária de mesa", "abajur", "fita de led", "luminária de parede", "luz noturna",
                              "cordão de luz", "abajur", "vela de led"]})


def _conjunto(numeros=(1, 2, 3, 4, 5, 6), hashtags=("#decoração", "#quarto", "#achadinhos"),
              titulo="Quarto aconchegante com produtos da Shopee", formula=2,
              pergunta="E você, qual dessas deixaria no seu quarto?"):
    dados = {"titulo": titulo, "formula": formula,
             "hashtags": list(hashtags) if isinstance(hashtags, tuple) else hashtags,
             "produtos": [{"numero": n, "nome": f"Luminária {n}", "frase": "Luz quente para relaxar"}
                          for n in numeros]}
    if pergunta is not None:
        dados["pergunta"] = pergunta
    return json.dumps(dados)


def _buscar(por_busca):
    async def buscar(busca, limite=10, sort_type=2, **_):
        return por_busca.get(busca, [])
    return buscar


def _converter(falha=False):
    async def converter(link, sub_id_nicho="geral", **_):
        if falha:
            return link
        return f"https://s.shopee.com.br/{'-'.join(sub_id_nicho)}-{link.rsplit('/', 1)[-1]}"
    return converter


def _por_busca():
    return {"luminária de mesa": [_oferta(1), _oferta(2, vendidos=50)], "abajur": [_oferta(3, preco="120.00")],
            "fita de led": [_oferta(4), _oferta(1)], "luminária de parede": [_oferta(5, vendidos=1500)],
            "luz noturna": [_oferta(6, nota=4.2), _oferta(7)], "cordão de luz": [_oferta(8)],
            "vela de led": [_oferta(9, comissao="0")]}


def test_candidato_so_aceita_o_anuncio_bom_e_soma_o_valor():
    assert carrosseis.candidato(_oferta(1, nota=4.4)) is None
    assert carrosseis.candidato(_oferta(1, vendidos=99)) is None
    assert carrosseis.candidato(_oferta(1, comissao="0")) is None
    assert carrosseis.candidato(dict(_oferta(1), productLink="")) is None
    assert carrosseis.candidato(dict(_oferta(1), priceMax="199.00")) is None      # o menor preço é de um acessório
    item = carrosseis.candidato(_oferta(1, preco="50.00", vendidos=1200, comissao="0.08"))
    assert item["chave"] == "prod_7_1" and item["por_venda"] == 4.0 and item["valor"] == 12.0   # peso 3
    assert carrosseis.candidato(_oferta(1, preco="50.00", vendidos=300, comissao="0.08"))["valor"] == 8.0


def test_ofertas_do_tema_sem_repetir_sem_os_recentes_e_do_maior_valor_para_o_menor():
    achados = rodar(carrosseis.ofertas_do_tema(list(_por_busca()), fora={"prod_7_8"}, buscar=_buscar(_por_busca())))
    chaves = [c["chave"] for c in achados]
    # O 2 (50 vendidos), o 6 (nota 4,2) e o 9 (sem comissão) ficam de fora; o 8 é de um carrossel recente;
    # o 1 aparece em duas buscas e entra uma vez, com a busca em que apareceu primeiro.
    assert sorted(chaves) == ["prod_7_1", "prod_7_3", "prod_7_4", "prod_7_5", "prod_7_7"]
    assert chaves[0] in ("prod_7_3", "prod_7_5")                     # 9,60 x 2 e 4,00 x 3: os de maior valor
    assert next(c for c in achados if c["chave"] == "prod_7_1")["busca"] == "luminária de mesa"


def test_escolher_o_tema_tira_as_buscas_repetidas_e_recusa_o_tema_ja_usado(monkeypatch):
    pedidos = _ia(monkeypatch, TEMA)
    tema = rodar(carrosseis.escolher_o_tema(recentes=["Organização da pia"], agora=AGORA))
    assert tema["tema"] == "Luminárias para um quarto aconchegante"
    assert tema["buscas"].count("abajur") == 1 and len(tema["buscas"]) == 7
    assert "Organização da pia" in pedidos[0] and "13/12/2026" in pedidos[0]
    _ia(monkeypatch, TEMA)
    assert rodar(carrosseis.escolher_o_tema(recentes=["luminárias para um quarto aconchegante"])) is None
    _ia(monkeypatch, json.dumps({"tema": "Cozinha", "buscas": ["panela", "faca"]}))
    assert rodar(carrosseis.escolher_o_tema(recentes=[])) is None   # poucas buscas
    _ia(monkeypatch, "sem json")
    assert rodar(carrosseis.escolher_o_tema(recentes=[])) is None


def test_conferir_e_escrever_confere_a_resposta_da_ia(monkeypatch):
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    _ia(monkeypatch, _conjunto(numeros=(8, 1, 2, 3, 4, 5)))
    conjunto = rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos))
    assert [p["chave"] for p in conjunto["produtos"]][:2] == ["prod_7_8", "prod_7_1"]
    assert conjunto["produtos"][0]["nome_curto"] == "Luminária 8" and conjunto["produtos"][0]["frase"]
    ruins = [_conjunto(numeros=(1, 2, 3, 4, 5)), _conjunto(numeros=(1, 1, 2, 3, 4, 5)),
             _conjunto(numeros=(1, 2, 3, 4, 5, 99)), _conjunto(hashtags=("#a",)),
             _conjunto(hashtags=("#a", "#b", "#c", "#d", "#e", "#f")), _conjunto(hashtags=("#casa", "quarto bonito", "#luz")),
             _conjunto(hashtags="#casa #quarto #luz"), _conjunto(hashtags=("#casa", "#Casa", "#luz"))]
    for resposta in ruins:
        _ia(monkeypatch, resposta)
        assert rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos)) is None, resposta
    _ia(monkeypatch, _conjunto())
    assert rodar(carrosseis.conferir_e_escrever("Luminárias", candidatos[:5])) is None    # poucos candidatos


def test_titulo_segue_uma_das_formulas_sem_repetir_a_do_carrossel_anterior(monkeypatch):
    # P401 1: o título numa das 4 fórmulas da aula 2 do curso 3, sem a do carrossel anterior (que nem vai à IA).
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    pov = _conjunto(titulo="POV: você montou a mesa de Natal com produtos da Shopee", formula=3)
    pedidos = _ia(monkeypatch, pov)
    conjunto = rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos, formula_anterior=1))
    assert conjunto["titulo"].startswith("POV:") and conjunto["formula"] == 3
    assert "Descobri" not in pedidos[0] and "POV:" in pedidos[0] and "R$ X" in pedidos[0]
    _ia(monkeypatch, pov)
    assert rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos, formula_anterior=3)) is None
    _ia(monkeypatch, _conjunto(titulo="POV: você montou a mesa de Natal", formula="3"))
    assert rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos))["formula"] == 3
    ruins = [_conjunto(titulo="Mesa de Natal que encanta", formula=1),             # fora da fórmula dita
             _conjunto(titulo="Descobri na Shopee a mesa de Natal", formula=None),
             _conjunto(titulo="Descobri na Shopee a mesa de Natal", formula=True),
             _conjunto(titulo="Descobri na Shopee a mesa de Natal", formula=5),
             _conjunto(titulo="Mesa de R$ 50 com produtos da Shopee", formula=2),  # preço fora da fórmula 4
             _conjunto(titulo="Quarto " * 9 + "com produtos da Shopee", formula=2)]  # passa de 60 letras
    for resposta in ruins:
        _ia(monkeypatch, resposta)
        assert rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos)) is None, resposta


def test_frase_de_cada_produto_pelo_beneficio_que_a_pessoa_sente(monkeypatch):
    # P402 1: a IA escreve a frase do slide pela memória, a emoção ou o momento que o produto cria, nunca pelo
    # nome técnico ou pelo material, com o exemplo da pergunta; a frase que ela der vai ao slide como veio.
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    resposta = json.loads(_conjunto())
    resposta["produtos"][0]["frase"] = "A ceia que todo mundo vai querer fotografar"
    pedidos = _ia(monkeypatch, json.dumps(resposta))
    conjunto = rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos))
    assert conjunto["produtos"][0]["frase"] == "A ceia que todo mundo vai querer fotografar"
    assert carrosseis.FRASE_DO_PRODUTO in pedidos[0]
    assert "benefício que a pessoa sente" in pedidos[0] and "nunca o nome técnico nem o material" in pedidos[0]
    assert "A ceia que todo mundo vai querer fotografar" in pedidos[0]
    assert "o que ele resolve ou como deixa o ambiente" not in pedidos[0]
    assert f"até {carrosseis.LIMITE_DA_FRASE} letras" in pedidos[0]


def test_titulo_por_menos_de_leva_o_preco_do_mais_caro_arredondado_para_cima(monkeypatch):
    # O "R$ X" da fórmula 4 vira o preço do mais caro dos 6 arredondado para cima, sempre acima dele, e o número
    # que a IA inventar dá lugar ao de verdade; o "gastando pouco" fica sem preço.
    caros = [carrosseis.candidato(_oferta(n, preco="57.90" if n == 3 else "20.00")) for n in range(1, 9)]
    _ia(monkeypatch, _conjunto(titulo="Mesa de Natal de revista por menos de R$ X", formula=4))
    assert rodar(carrosseis.conferir_e_escrever("Mesa", caros))["titulo"] == "Mesa de Natal de revista por menos de R$ 58"
    redondos = [carrosseis.candidato(_oferta(n, preco="58.00" if n == 3 else "20.00")) for n in range(1, 9)]
    _ia(monkeypatch, _conjunto(titulo="Mesa de Natal de revista por menos de R$ 30", formula=4))
    assert rodar(carrosseis.conferir_e_escrever("Mesa", redondos))["titulo"].endswith("por menos de R$ 59")
    _ia(monkeypatch, _conjunto(titulo="Mesa de Natal de revista gastando pouco", formula=4))
    assert rodar(carrosseis.conferir_e_escrever("Mesa", caros))["titulo"] == "Mesa de Natal de revista gastando pouco"
    assert carrosseis.valor_do_por_menos([{"preco": 9.99}, {"preco": 120.0}]) == 121


def test_planejar_guarda_a_formula_e_o_carrossel_seguinte_usa_outra(monkeypatch):
    por_busca = _por_busca()
    por_busca["luz noturna"].append(_oferta(10))
    assert carrosseis.formula_do_ultimo() is None
    _ia(monkeypatch, TEMA, _conjunto(titulo="POV: você deixou o quarto aconchegante", formula=3))
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(por_busca), converter=_converter()))
    assert plano["formula"] == 3 and carrosseis.formula_do_ultimo() == 3
    # O carrossel seguinte recebe a fórmula do anterior para ela ficar de fora.
    vistas = []

    async def conferir(tema, candidatos, formula_anterior=None):
        vistas.append(formula_anterior)
        return None

    monkeypatch.setattr(carrosseis, "conferir_e_escrever", conferir)
    _ia(monkeypatch, json.dumps(dict(json.loads(TEMA), tema="Organização da pia da cozinha")))
    assert rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(por_busca), converter=_converter())) is None
    assert vistas == [3]


def test_titulo_de_60_letras_cabe_na_capa_em_3_linhas_sem_cortar():
    largura = carrosseis.TAMANHO_DO_SLIDE[0] - 2 * carrosseis.MARGEM
    for titulo in ("Quarto aconchegante gastando pouco para quem mora de aluguel",
                   "POV: você montou a mesa de Natal com produtos da Shopee"):
        assert len(titulo) <= carrosseis.LIMITE_DO_TITULO
        fonte, linhas = carrosseis.texto_que_cabe(titulo, "forte", largura, 3, 104, 64)
        assert len(linhas) <= 3 and not linhas[-1].endswith("…") and fonte.size >= 80


def test_legenda_comeca_pelo_quero_e_lista_os_produtos_com_a_marca(monkeypatch):
    # P399 1: o pedido do QUERO entre setas abre a legenda (embaixo do post só aparecem as primeiras palavras), um
    # produto por linha com o 🔸, na ordem dos slides, e as hashtags no fim; a hashtag sem o # ganha o #. P404 1: a
    # pergunta curta da IA, que puxa comentário, fecha o texto, antes das hashtags.
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    pedidos = _ia(monkeypatch, _conjunto(numeros=(8, 1, 2, 3, 4, 5), hashtags=("#mesaposta", "natal", "#ceia"),
                                         pergunta="E você, qual desses levaria para a sua ceia?"))
    conjunto = rodar(carrosseis.conferir_e_escrever("Mesa posta de Natal", candidatos))
    linhas = conjunto["legenda"].split("\n")
    assert linhas[0] == "⬇️ Comenta QUERO que eu te mando os links no direct ⬇️" and linhas[1] == ""
    assert linhas[2:8] == ["🔸 Luminária 8", "🔸 Luminária 1", "🔸 Luminária 2", "🔸 Luminária 3",
                           "🔸 Luminária 4", "🔸 Luminária 5"]
    assert linhas[8] == "" and linhas[9] == "E você, qual desses levaria para a sua ceia?" and linhas[10] == ""
    assert linhas[11] == "#mesaposta #natal #ceia" and len(linhas) == 12
    assert conjunto["pergunta"] == linhas[9] and len(conjunto["legenda"]) <= carrosseis.LIMITE_DA_LEGENDA
    assert '"pergunta"' in pedidos[0] and "terminando com \"?\"" in pedidos[0]


@pytest.mark.parametrize("pergunta", [None, "", "Comenta QUERO", "E você? #achadinhos?", 7,
                                      "E você, " + "qual desses levaria " * 4 + "?"])
def test_sem_a_pergunta_da_ia_a_legenda_leva_a_padrao(monkeypatch, pergunta):
    # P404 1: a pergunta vai em toda legenda; a que falta, não é texto, não termina com "?", tem hashtag ou passa de
    # LIMITE_DA_PERGUNTA letras dá lugar à padrão, e o carrossel não se perde por ela.
    candidatos = [carrosseis.candidato(_oferta(n)) for n in range(1, 9)]
    _ia(monkeypatch, _conjunto(pergunta=pergunta))
    conjunto = rodar(carrosseis.conferir_e_escrever("Quarto aconchegante", candidatos))
    assert conjunto["pergunta"] == carrosseis.PERGUNTA_PADRAO
    assert conjunto["legenda"].split("\n\n")[2] == carrosseis.PERGUNTA_PADRAO
    assert len(carrosseis.PERGUNTA_PADRAO) <= carrosseis.LIMITE_DA_PERGUNTA


def test_a_capa_alterna_o_antes_e_depois_e_a_grade_e_a_vez_volta_sem_a_imagem(monkeypatch):
    # P404 1: o antes e depois num carrossel e a grade no seguinte, um e outro; o 1º é o antes e depois. Vale a capa
    # que o último teve de verdade: o que era a vez do antes e depois e saiu com a grade devolve a vez.
    assert carrosseis.capa_da_vez() == carrosseis.CAPA_ANTES_E_DEPOIS
    carrosseis.guardar_o_plano({"tema": "Banheiro", "capa": carrosseis.CAPA_ANTES_E_DEPOIS}, agora=AGORA)
    assert carrosseis.capa_da_vez() == carrosseis.CAPA_DA_GRADE
    carrosseis.guardar_o_plano({"tema": "Cozinha", "capa": carrosseis.CAPA_DA_GRADE}, agora=AGORA)
    assert carrosseis.capa_da_vez() == carrosseis.CAPA_ANTES_E_DEPOIS
    # A grade que entrou no lugar do antes e depois (sem a imagem) deixa a vez com o antes e depois de novo.
    carrosseis.guardar_o_plano({"tema": "Sala", "capa": carrosseis.CAPA_DA_GRADE}, agora=AGORA)
    assert carrosseis.capa_da_vez() == carrosseis.CAPA_ANTES_E_DEPOIS
    # O plano guarda a capa da vez, para os QUERO de cada tipo serem contados.
    _ia(monkeypatch, TEMA, _conjunto())
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(_por_busca()), converter=_converter()))
    assert plano["capa"] == carrosseis.CAPA_ANTES_E_DEPOIS
    assert json.loads(consultar("SELECT plano FROM carrosseis WHERE id = ?", plano["id"])[0])["capa"] == \
        carrosseis.CAPA_ANTES_E_DEPOIS
    assert carrosseis.capa_da_vez() == carrosseis.CAPA_DA_GRADE


def test_legenda_tira_as_ultimas_hashtags_ate_caber_e_desiste_abaixo_do_minimo():
    produtos = [{"nome_curto": "x" * carrosseis.LIMITE_DO_NOME} for _ in range(6)]
    longas = [f"#{letra * 25}" for letra in "abcde"]
    pergunta = "y" * (carrosseis.LIMITE_DA_PERGUNTA - 1) + "?"
    legenda = carrosseis.montar_a_legenda(produtos, longas, pergunta)
    assert legenda and len(legenda) <= carrosseis.LIMITE_DA_LEGENDA
    assert carrosseis._hashtags(legenda) == longas[:3]                  # as 2 últimas saíram para caber
    assert carrosseis.montar_a_legenda(produtos, [f"#{letra * 60}" for letra in "abc"], pergunta) is None


def test_planejar_guarda_o_plano_com_os_links_das_duas_redes_e_o_registro_so_tem_numeros(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    _ia(monkeypatch, TEMA, _conjunto(numeros=(1, 2, 3, 4, 5, 6)))
    por_busca = _por_busca()
    por_busca["luz noturna"].append(_oferta(10))
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(por_busca), converter=_converter()))
    assert plano["id"] and len(plano["produtos"]) == 6 and set(plano["links"]) == {"instagram", "tiktok"}
    assert all(link.startswith("https://s.shopee.com.br/carrossel-instagram-") for link in plano["links"]["instagram"])
    assert all("-tiktok-" in link for link in plano["links"]["tiktok"])
    salvo = consultar("SELECT tema, estado, plano FROM carrosseis")
    assert salvo[0] == plano["tema"] and salvo[1] == "planejado"
    assert json.loads(salvo[2])["links"] == plano["links"]
    # Os produtos deste carrossel não voltam nos próximos DIAS_SEM_REPETIR dias, e o tema entra nos recentes.
    assert {p["chave"] for p in plano["produtos"]} <= carrosseis.produtos_recentes(agora=AGORA)
    assert carrosseis.temas_recentes() == [plano["tema"]]
    linha = consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE robo = 'carrosseis' "
                      "ORDER BY rowid DESC")
    assert linha[0] == "planejado" and linha[2] == 1 and "Luminária" not in linha[1]
    resumo = carrosseis.resumo_do_plano(plano)
    assert "6 produto(s)" in resumo and "Luminária" not in resumo and "shopee" not in resumo
    assert "Luminária" not in caplog.text


@pytest.mark.parametrize("parte", ["tema", "conjunto", "links"])
def test_planejar_sem_alguma_parte_nao_guarda_nada_e_diz_o_porque(monkeypatch, parte):
    respostas = {"tema": ("sem json",), "conjunto": (TEMA, "sem json"), "links": (TEMA, _conjunto())}[parte]
    _ia(monkeypatch, *respostas)
    plano = rodar(carrosseis.planejar(agora=AGORA, buscar=_buscar(_por_busca()),
                                      converter=_converter(falha=parte == "links")))
    assert plano is None and consultar("SELECT COUNT(*) FROM carrosseis")[0] == 0
    resultado = consultar("SELECT resultado, ok FROM registro_processos WHERE robo = 'carrosseis' ORDER BY rowid DESC")
    assert resultado == ({"tema": "sem tema", "conjunto": "sem conjunto", "links": "sem links"}[parte], 0)
    assert carrosseis.resumo_do_plano(plano).startswith("❌")


def test_produto_de_carrossel_antigo_volta_depois_dos_dias_sem_repetir():
    plano = {"tema": "Banheiro", "produtos": [{"chave": "prod_1_2"}]}
    carrosseis.guardar_o_plano(plano, agora=datetime(2026, 11, 1, 10, 0, tzinfo=fuso_horario))
    carrosseis.guardar_o_plano(dict(plano, produtos=[{"chave": "prod_3_4"}]), agora=AGORA)
    assert carrosseis.produtos_recentes(agora=AGORA) == {"prod_3_4"}
    assert carrosseis.temas_recentes() == ["Banheiro", "Banheiro"]


def test_fica_desligado_ate_o_ok_e_a_etiqueta_aparece_no_relatorio_de_vendas():
    import vendas
    assert carrosseis.ligado() is False
    assert api_shopee.ETIQUETA_CARROSSEL == "carrossel"
    assert vendas.canal("carrossel-instagram") == "carrossel"
    assert "Carrosséis" in vendas.NOMES_DOS_CANAIS["carrossel"]


def test_linha_de_comando(monkeypatch, capsys):
    assert carrosseis.main([]) == 2

    async def sem_plano(**_):
        return None

    monkeypatch.setattr(carrosseis, "planejar", sem_plano)
    assert carrosseis.main(["plano"]) == 1 and "❌" in capsys.readouterr().out
    assert registro_processos  # o módulo anota pelo registro_processos (o checkup conta)


# --- A 2ª parte: os slides e a amostra no privado ---

def _foto_png(tamanho=(800, 800), fundo=(255, 255, 255), cor=(200, 120, 40)):
    from PIL import Image, ImageDraw
    foto = Image.new("RGB", tamanho, fundo)
    largura, altura = tamanho
    ImageDraw.Draw(foto).ellipse((largura * 0.3, altura * 0.3, largura * 0.7, altura * 0.7), fill=cor)
    return foto


def _plano_pronto(**mudancas):
    produtos = [{"chave": f"prod_7_{n}", "nome_curto": "Luminária de mesa touch" if n == 1 else f"Abajur {n}",
                 "frase": "O clima da vela, sem risco de fogo perto da cortina", "preco": 1234.5 if n == 1 else 49.9,
                 "foto": f"https://img.exemplo.com/{n}.jpg"} for n in range(1, 7)]
    plano = {"tema": "Luminárias para o quarto", "titulo": "6 luzes para um quarto aconchegante",
             "legenda": "Comenta QUERO #casa #quarto #luz", "produtos": produtos, "buscas": ["abajur"] * 6,
             "links": {"instagram": [f"https://s.shopee.com.br/ig{n}" for n in range(6)],
                       "tiktok": [f"https://s.shopee.com.br/tt{n}" for n in range(6)]}}
    plano.update(mudancas)
    return plano


def test_os_slides_saem_em_4_por_5_na_ordem_do_post(tmp_path):
    from PIL import Image
    fotos = [_foto_png(), _foto_png((800, 1000), fundo=(30, 30, 30)), _foto_png((1000, 700)), _foto_png(),
             _foto_png((900, 1125)), _foto_png()]
    caminhos = carrosseis.montar_slides(_plano_pronto(), fotos, str(tmp_path))
    # A capa, os 6 produtos e o do QUERO, nos nomes que o álbum e o celular vão usar na ordem.
    assert [p.rsplit("/", 1)[-1] for p in caminhos] == [f"slide_{n:02d}.jpg" for n in range(1, 9)]
    for caminho in caminhos:
        with Image.open(caminho) as slide:
            assert slide.size == carrosseis.TAMANHO_DO_SLIDE and slide.format == "JPEG"


def test_o_texto_do_slide_fica_escuro_na_foto_clara_e_branco_na_escura():
    clara = carrosseis.slide_do_produto(_plano_pronto()["produtos"][1], _foto_png((800, 1000)))
    escura = carrosseis.slide_do_produto(_plano_pronto()["produtos"][1], _foto_png((800, 1000), fundo=(20, 20, 20)))
    # O pixel mais escuro e o mais claro da faixa do nome dizem a cor das letras sobre o fundo.
    faixa = (carrosseis.MARGEM, carrosseis.MARGEM, carrosseis.MARGEM + 300, carrosseis.MARGEM + 60)
    assert clara.crop(faixa).convert("L").getextrema()[0] < 80
    assert escura.crop(faixa).convert("L").getextrema()[1] > 200


def test_a_foto_quadrada_entra_inteira_sobre_a_cor_da_borda_dela():
    foto = _foto_png(fundo=(250, 240, 230))
    assert carrosseis.cor_da_borda(foto) == (250, 240, 230)
    slide = carrosseis.slide_do_produto(_plano_pronto()["produtos"][1], foto)
    # O fundo do slide é a cor da borda da foto (nada desfocado nem cortado do produto).
    assert slide.getpixel((5, carrosseis.TAMANHO_DO_SLIDE[1] - 5)) == (250, 240, 230)


def test_texto_que_cabe_diminui_a_letra_e_corta_so_o_que_nao_cabe_de_jeito_nenhum():
    largura = 936
    fonte, linhas = carrosseis.texto_que_cabe("Luminária de mesa touch", "media", largura, 2, 64, 44)
    assert fonte.size == 64 and linhas == ["Luminária de mesa touch"]
    fonte, linhas = carrosseis.texto_que_cabe("palavra " * 40, "media", largura, 2, 64, 44)
    assert fonte.size == 44 and len(linhas) == 2 and linhas[-1].endswith("…")
    assert all(fonte.getlength(linha) <= largura for linha in linhas)
    assert carrosseis.preco_em_reais(1234.5) == "R$ 1.234,50" and carrosseis.preco_em_reais(19.99) == "R$ 19,99"


def test_as_fontes_da_inter_e_a_licenca_estao_na_midia():
    import os
    for arquivo in list(carrosseis.FONTES.values()) + ["Inter-OFL.txt"]:
        assert os.path.exists(os.path.join(carrosseis.PASTA, "midia", arquivo)), arquivo
    with open(os.path.join(carrosseis.PASTA, "midia", "Inter-OFL.txt"), encoding="utf-8") as licenca:
        assert "SIL Open Font License" in licenca.read()


def _png_em_bytes(**kwargs):
    import io
    saida = io.BytesIO()
    _foto_png(**kwargs).save(saida, "PNG")
    return saida.getvalue()


def test_amostra_manda_o_album_e_os_links_ao_privado_sem_guardar_o_plano(monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    _ia(monkeypatch, TEMA, _conjunto())
    albuns, textos = [], []

    def mandar_album(caminhos, legenda):
        import os
        albuns.append(([os.path.exists(c) for c in caminhos], legenda))
        return True

    amostra = rodar(carrosseis.fazer_a_amostra(agora=AGORA, buscar=_buscar(_por_busca()), converter=_converter(),
                                                baixar=lambda endereco: _png_em_bytes(),
                                                mandar_album=mandar_album, mandar_texto=textos.append))
    assert amostra["slides"] == 8 and amostra["id"] is None
    (existiam, legenda), = albuns
    assert existiam == [True] * 8 and legenda.startswith("🧪 Amostra do carrossel (nada foi postado)")
    assert "QUERO" in legenda and amostra["tema"] in legenda
    assert textos[0].count("https://s.shopee.com.br/carrossel-instagram-") == 6 and "P395 1" in textos[0]
    # Os slides vão também aos casos (cifrados no casos_robo.yml), para o Claude ver o que o Rafael recebeu.
    import os
    import casos_robo
    caso, = casos_robo.casos()
    assert caso.endswith("-carrossel")
    assert sorted(n for n in os.listdir(os.path.join(casos_robo.PASTA, caso)) if n.endswith(".jpg")) == [
        f"slide_{n:02d}.jpg" for n in range(1, 9)]
    # A amostra não guarda o plano: os produtos e o tema não ficam de fora dos próximos carrosséis.
    assert consultar("SELECT COUNT(*) FROM carrosseis")[0] == 0 and carrosseis.produtos_recentes(agora=AGORA) == set()
    linha = consultar("SELECT resultado, detalhe, ok FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                      carrosseis.PROCESSO_DA_AMOSTRA)
    assert linha == ("mandada", "8 slide(s)", 1)
    resumo = carrosseis.resumo_da_amostra(amostra)
    assert "8 slide(s)" in resumo and "Luminária" not in resumo and "shopee" not in resumo
    assert "Luminária" not in caplog.text


def test_amostra_sem_alguma_foto_nao_manda_nada(monkeypatch):
    _ia(monkeypatch, TEMA, _conjunto())
    chamadas = []
    fotos = iter([_png_em_bytes()] * 5 + [None])
    amostra = rodar(carrosseis.fazer_a_amostra(agora=AGORA, buscar=_buscar(_por_busca()), converter=_converter(),
                                                baixar=lambda endereco: next(fotos),
                                                mandar_album=lambda *a: chamadas.append(a),
                                                mandar_texto=chamadas.append))
    assert amostra is None and chamadas == []
    assert consultar("SELECT resultado, ok FROM registro_processos WHERE processo = ? ORDER BY rowid DESC",
                     carrosseis.PROCESSO_DA_AMOSTRA) == ("sem foto", 0)
    assert carrosseis.resumo_da_amostra(amostra).startswith("❌")


def test_amostra_pela_linha_de_comando(monkeypatch, capsys):
    async def amostra_pronta(**_):
        return dict(_plano_pronto(), slides=8, id=None)

    monkeypatch.setattr(carrosseis, "fazer_a_amostra", amostra_pronta)
    assert carrosseis.main(["amostra"]) == 0
    saida = capsys.readouterr().out
    assert "8 slide(s)" in saida and "Luminária" not in saida


def test_album_vai_ao_privado_com_a_legenda_so_na_primeira_foto(bm, monkeypatch, tmp_path):
    import io
    import avisar_rafael
    pedidos = []

    class Resposta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(pedido, timeout=None):
        pedidos.append(pedido)
        return Resposta(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(avisar_rafael.urllib.request, "urlopen", urlopen)
    caminhos = []
    for numero in range(3):
        caminho = tmp_path / f"s{numero}.jpg"
        caminho.write_bytes(f"JPEG {numero}".encode())
        caminhos.append(str(caminho))
    assert avisar_rafael.mandar_album(caminhos, "Amostra") is True
    pedido = pedidos[0]
    assert pedido.full_url.endswith("/sendMediaGroup")
    assert f'name="chat_id"\r\n\r\n{bm.ADMIN_ID}\r\n'.encode() in pedido.data
    corpo = pedido.data.decode("utf-8", "replace")
    media = json.loads(corpo.split('name="media"\r\n\r\n', 1)[1].split("\r\n", 1)[0])
    assert [m["media"] for m in media] == ["attach://foto0", "attach://foto1", "attach://foto2"]
    assert media[0]["caption"] == "Amostra" and all("caption" not in m for m in media[1:])
    assert all(f"JPEG {n}" in corpo for n in range(3))
    with pytest.raises(ValueError):
        avisar_rafael.mandar_album(caminhos[:1])


def test_as_hashtags_do_carrossel_sao_as_de_quem_compra():
    # Curso 25, aula 319: as que dizem que o perfil é de afiliado fazem a rede entregar menos.
    import carrosseis
    assert carrosseis.hashtags_da_ia(["#MesaPosta", "#achadinhos", "#AchadosDaShopee", "enxovaldecasanova"]) == [
        "#MesaPosta", "#enxovaldecasanova"]
    assert carrosseis.hashtags_da_ia(["#achadinhosshopee", "#shopee", "#afiliadashopee"]) is None
    assert carrosseis.hashtags_da_ia(["#mesaposta", "#natal"]) is None

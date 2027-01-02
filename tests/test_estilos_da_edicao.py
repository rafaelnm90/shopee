"""Os estilos da edição do servidor (estilos_da_edicao e desenho_dos_estilos): o plano, o som e o desenho."""
import json
import os
import random
import re
import shutil
import subprocess
from types import SimpleNamespace

import pytest

import edicao_video
import estilos_da_edicao as ee
import separacao_shopee_video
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


def test_o_numero_por_extenso_fica_com_a_palavra_dele():
    # Na amostra da penteadeira (22/12/2026), a legenda partia "estofada e três | gavetas organiza tudo".
    blocos = em_blocos("Essa penteadeira cômoda com banqueta estofada e três gavetas organiza tudo.", letras=24)
    assert blocos == ["Essa penteadeira cômoda", "com banqueta estofada", "e três gavetas", "organiza tudo."]
    blocos = em_blocos("ele é todo soltinho, tem bolso dos dois lados e não marca nada.", letras=24)
    assert blocos == ["ele é todo soltinho,", "tem bolso dos dois lados", "e não marca nada."]
    # O "de" é do nome dito antes: a amostra de 28/12/2026 partiu "ESSE CONJUNTO | DE TAÇAS DEIXA SUA MESA", com o DE sozinho na tela.
    blocos = em_blocos("Esse conjunto de taças deixa sua mesa muito mais bonita e caprichada.", letras=24)
    assert blocos == ["Esse conjunto de taças", "deixa sua mesa", "muito mais bonita", "e caprichada."]


# A fala do vídeo da piscina que o robô editou para o Rafael (27/12/2026, 19h19), com o tempo de cada palavra.
DA_PISCINA = [("Quer", 0.0, 0.28), ("viver", 0.28, 0.5), ("o", 0.5, 0.66), ("verão", 0.66, 0.88), ("sem", 0.88, 1.02), ("sair", 1.02, 1.26),
              ("de", 1.26, 1.46), ("casa?", 1.46, 1.72), ("Essa", 1.92, 2.04), ("piscina", 2.04, 2.34), ("de", 2.34, 2.62),
              ("5.200", 2.62, 3.16), ("litros", 3.16, 3.64), ("é", 3.64, 3.94), ("tudo", 3.94, 4.16), ("o", 4.16, 4.24),
              ("que", 4.24, 4.34), ("você", 4.34, 4.58), ("precisa.", 4.58, 5.02), ("Com", 5.22, 5.26), ("3", 5.26, 5.52),
              ("metros", 5.52, 5.8), ("de", 5.8, 6.06), ("largura,", 6.06, 6.44), ("estrutura", 6.66, 6.92), ("reforçada", 6.92, 7.46),
              ("e", 7.46, 7.64), ("material", 7.64, 7.96), ("super", 7.96, 8.36), ("durável,", 8.36, 8.74), ("é", 8.92, 9.14),
              ("perfeita", 9.14, 9.56), ("pra", 9.56, 9.7), ("família.", 9.7, 9.92)]


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_a_legenda_nao_separa_o_numero_nem_pisca_a_ultima_palavra(estilo):
    # O robô partiu "DE 5.200 | LITROS É TUDO" e "COM 3 METROS | DE LARGURA ESTRUTURA", com o METROS na tela por 0,25 s.
    ditas = [{"texto": texto, "t": t, "fim": fim} for texto, t, fim in DA_PISCINA]
    blocos = ee.blocos_da_fala(ditas, set(), ee.LETRAS_DO_BLOCO[estilo])
    assert [" ".join(p["texto"] for p in bloco) for bloco in blocos] == [
        "Quer viver o verão", "sem sair de casa?", "Essa piscina de 5.200 litros", "é tudo o que você precisa.", "Com 3 metros de largura,",
        "estrutura reforçada", "e material super durável,", "é perfeita pra família."]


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


def test_no_produto_de_crianca_so_entram_os_emojis_inocentes(monkeypatch):
    # Numa amostra de 22/12, a cueca infantil ganhou o rosto com calor, de língua para fora, em cima de "macio".
    pedidos = []

    def ia(video, pedido):
        pedidos.append(pedido)
        return {"fala": "produto", "emojis": [{"palavra": 0, "emoji": "calor"}, {"palavra": 1, "emoji": "apaixonado"},
                                              {"palavra": 2, "emoji": "urso"}, {"palavra": 3, "emoji": "fogo"}]}
    monkeypatch.setattr(ee, "_perguntar", ia)
    fala = palavras("macio fresquinho perfeito confortável")
    for nome in ("Kit Cueca Infantil Menino Malha Fria", "Body de Bebê Manga Curta", "Mochila Escolar Rosa", "Fralda G"):
        assert ee.marcas_da_ia("v.mp4", ee.ZOEIRA, nome, fala, 9.0)["emojis"] == [(2, "urso")], nome
        assert "urso" in pedidos[-1] and "apaixonado" not in pedidos[-1] and "fogo" not in pedidos[-1]
    # O produto de adulto fica com os outros, menos o do rosto com calor, que não existe mais na pasta.
    marcas = ee.marcas_da_ia("v.mp4", ee.ZOEIRA, "Kit Cueca Boxer Masculina", fala, 9.0)
    assert marcas["emojis"] == [(1, "apaixonado"), (2, "urso"), (3, "fogo")] and "calor" not in ee.EMOJIS
    assert len(ee.EMOJIS_DE_CRIANCA) >= 20


def test_o_texto_curto_do_produto_de_crianca_perde_so_o_emoji(monkeypatch):
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: {"musica": False, "textos": [
        {"inicio": 0.5, "texto": "Macio e fresquinho", "emoji": "apaixonado"},
        {"inicio": 3.0, "texto": "Hora de brincar", "emoji": "bola"}]})
    marcas = ee.marcas_da_ia("v.mp4", ee.ZOEIRA, "Pijama Infantil", [], 9.0)
    assert [(t["texto"], t["emoji"]) for t in marcas["textos"]] == [("Macio e fresquinho", ""), ("Hora de brincar", "bola")]


def test_o_texto_curto_com_a_marca_do_produto_nao_vai_para_a_tela(monkeypatch):
    # Numa amostra de 22/12, um dos textos do Dinâmico trouxe o nome da linha do kit: as marcas que a IA viu com os
    # textos da tela (edicao_video.marcas_do_produto) tiram o texto que traz uma delas.
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: {"musica": False, "textos": [
        {"inicio": 0.5, "texto": "Abra a caixa"}, {"inicio": 3.0, "texto": "Monte o kit Fada"},
        {"inicio": 6.0, "texto": "Fios fortes"}]})
    marcas = ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Kit Fada", [], 9.0, {"marcas": [["fada"]]})
    assert [texto["texto"] for texto in marcas["textos"]] == ["Abra a caixa", "Fios fortes"]
    assert len(ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Kit Fada", [], 9.0)["textos"]) == 3


def test_o_dinamico_abre_com_a_frase_do_comeco_e_nao_diz_o_que_serve_para_qualquer_um(monkeypatch):
    # Amostra de 23/12, um chinelo: "Estilo que marca", "Detalhes de qualidade", "Feito para durar" e "Flexivel e macio",
    # sem o acento, embora o robô já tivesse a frase do começo ("Meu pé cansou de chinelo duro").
    import edicao_video
    pedidos, revisar = [], []

    def ia(video, pedido):
        pedidos.append(pedido)
        return {"musica": False, "textos": [
            {"inicio": 0.0, "texto": "Estilo que marca", "forte": "Estilo", "emoji": "brilhos"},
            {"inicio": 3.0, "texto": "Flexivel e macio", "forte": "Flexivel"},
            {"inicio": 6.0, "texto": "Flexibilidade incrível"}, {"inicio": 8.0, "texto": "Feito para durar"},
            {"inicio": 10.0, "texto": "Corra e garanta"}, {"inicio": 12.0, "texto": "Dobra inteiro e volta"}]}

    def revisor(lugares):
        revisar.extend(maximo for _onde, _chave, maximo in lugares)
        for onde, chave, _maximo in lugares:
            onde[chave] = onde[chave].replace("Flexivel", "Flexível")

    monkeypatch.setattr(ee, "_perguntar", ia)
    monkeypatch.setattr(edicao_video, "revisar_lugares", revisor)
    frase = "Meu pé cansou de chinelo duro"
    marcas = ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Chinelo", [], 20.0, {"gancho": frase})
    assert [(t["texto"], t["forte"]) for t in marcas["textos"]] == [
        (frase, "chinelo"), ("Flexível e macio", "Flexível"), ("Dobra inteiro e volta", "")]
    assert f'O 1º texto é esta frase, e os outros seguem dela: "{frase}"' in pedidos[0]
    assert "Estilo que marca" in pedidos[0] and revisar == [ee.MAXIMO_DO_TEXTO_CURTO] * 3
    # A frase que não cabe no texto grande fica de fora, e a Zoeira conta a história dela.
    comprida = "Achei na Shopee o chinelo que dobra inteiro"
    assert len(comprida) > ee.LIMITE_DO_TEXTO_CURTO
    for estilo, gancho in ((ee.DINAMICO, comprida), (ee.ZOEIRA, frase), (ee.DINAMICO, "")):
        marcas = ee.marcas_da_ia("v.mp4", estilo, "Chinelo", [], 20.0, {"gancho": gancho})
        assert marcas["textos"][0]["texto"] == "Estilo que marca" and "O 1º texto é esta frase" not in pedidos[-1]


def test_o_texto_curto_que_ninguem_entende_sai(monkeypatch):
    # Exemplo de 27/12/2026, um kit de gloss na Zoeira: "Fechando o teste com cheiro".
    import edicao_video
    textos = [{"inicio": inicio, "texto": texto, "forte": ""} for inicio, texto in (
        (0.0, "Vai dar dó de dar"), (2.5, "Tirando o primeiro tesouro"), (5.0, "Fechando o teste com cheiro"), (8.0, "Agora quero um pra mim"))]
    monkeypatch.setattr(edicao_video, "revisar_lugares", lambda lugares: [2])
    assert [texto["texto"] for texto in ee._revisados(textos)] == [
        "Vai dar dó de dar", "Tirando o primeiro tesouro", "Agora quero um pra mim"]
    # A frase do começo, já escolhida, não sai por aqui; e a revisão que não respondeu não tira nada.
    monkeypatch.setattr(edicao_video, "revisar_lugares", lambda lugares: [0])
    assert len(ee._revisados(textos)) == 4
    monkeypatch.setattr(edicao_video, "revisar_lugares", lambda lugares: [])
    assert len(ee._revisados(textos)) == 4


def test_os_pedidos_a_ia_dizem_as_regras(monkeypatch):
    pedido = ee._pedido_sem_fala(ee.ZOEIRA, "Mop", 12.0, 6)
    assert "nome de marca" in pedido and "corpo" in pedido and "sem mandar comprar" in pedido and "preço" in pedido
    assert "0:Esse 1:aqui" in ee._pedido_com_fala(ee.DINAMICO, "Protetor", palavras(FALA), 9.0)


# --- O plano ---

def plano(estilo, texto=FALA, marcas=None, duracao=9.0, musica="/m/musica_calma.m4a", monkeypatch=None, **mais):
    legendas = [(0.0, duracao - 0.5, texto, [(p["t"], p["fim"]) for p in palavras(texto)])] if texto else []
    marcas = {"fala": "produto", "fortes": {4, 5, 6, 12, 16, 22}, "emojis": [(5, "sol"), (18, "gota")], "arremate": 16,
              "produto": [(0, 400, 700)], "rostos": [], **(marcas or {})}
    return ee.plano_do_video("v.mp4", estilo, "Protetor", mais.pop("textos", {"chamada": "Toca aqui"}), legendas, duracao, marcas,
                             musica=musica, cor=(30, 90, 210), letra=mais.pop("letra", ee.LETRAS[estilo][0]),
                             sorte=random.Random(3), **mais)


@pytest.fixture
def som_do_video(monkeypatch):
    """O som do vídeo, sem ffmpeg: um vídeo com voz a -24 LUFS e as pausas em silêncio."""
    estado = {"mudo": False, "fundo": 40.0, "irregular": False, "vazio": False}
    monkeypatch.setattr(videos, "mudo", lambda v: estado["mudo"])
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -24.0)
    monkeypatch.setattr(ee, "fundo_das_pausas", lambda v, p: estado["fundo"])
    monkeypatch.setattr(ee, "sem_nada_por_baixo", lambda v, p: estado["vazio"])
    monkeypatch.setattr(ee, "_voz_irregular", lambda v, p: estado["irregular"])
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, *a: [])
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


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("letra", [0, 1, 2])
def test_com_o_rotulo_de_ia_os_textos_sobem_com_a_seta(som_do_video, estilo, letra):
    # O vestido de 26/12/2026: com o Rótulo de IA, o cartão do app e a seta ficam mais altos, e "ELEGÂNCIA?", empurrado para baixo
    # pelo rosto da moça, encostou na plaquinha dela.
    da_seta = edicao_video.caixa_das_setinhas(edicao_video.SUBIDA_COM_O_ROTULO_DE_IA)[1]
    rosto = {"rostos": [(0.0, 9.0, 250, 440)], "produto": [(0, 400, 380)]}
    for texto in (FALA, "sabe aquele vestido que valoriza e transmite elegância? para a família toda usar é esse aí"):
        p = plano(estilo, texto, marcas=rosto, letra=ee.LETRAS[estilo][letra], textos={"chamada": "Toca aqui", "com_o_rotulo": True})
        assert ee.defeitos_do_plano(p) == [] and p["textos"]
        for bloco in p["textos"]:
            linha = bloco["linhas"][-1]
            frase = " ".join(w["texto"] for w in linha["palavras"])
            assert linha["y"] + ee._tinta(frase, p["letra"], linha["tam"])[1] <= da_seta - 6, frase
        assert all(emoji["y"] + emoji["tam"] / 2 <= da_seta for emoji in p["emojis"])
        # Sem o rótulo, a faixa de sempre, e o plano que já ficava embaixo continua lá.
        sem = plano(estilo, texto, marcas=rosto, letra=ee.LETRAS[estilo][letra])
        assert {tuple(bloco["faixa"]) for bloco in sem["textos"]} == {(ee.TOPO, ee.PE)}
        assert max(b["linhas"][-1]["y"] for b in p["textos"]) < max(b["linhas"][-1]["y"] for b in sem["textos"])


def _da_piscina(estilo, **textos):
    legendas = [(0.0, 9.93, " ".join(p for p, _t, _fim in DA_PISCINA), [(t, fim) for _p, t, fim in DA_PISCINA])]
    textos = {"chamada": "Garanta a sua piscina circular", **textos}
    marcas = {"fala": "produto", "fortes": {3, 11, 21, 25, 29, 31}, "emojis": [], "arremate": 29, "produto": [(0, 360, 640)], "rostos": []}
    return ee.plano_do_video("v.mp4", estilo, "Piscina", textos, legendas, 9.93, marcas, letra=ee.LETRAS[estilo][0], sorte=random.Random(3))


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_a_chamada_que_cairia_na_legenda_sai(som_do_video, estilo):
    """
    O vídeo da piscina (27/12/2026, 19h19): a miniatura desceu para baixo da foto que o criador pôs no canto, a chamada vermelha desceu
    com ela, e "REFORÇADA E MATERIAL SUPER DURÁVEL" ficou atrás dela até o fim do vídeo.
    """
    embaixo = _da_piscina(estilo, desce=188)
    assert embaixo["sem_a_chamada"] and embaixo["textos"]
    assert "kaching" not in [efeito["som"] for efeito in embaixo["som"]["efeitos"]]
    # No lugar de sempre, ela fica acima da legenda, e as duas se leem.
    no_alto = _da_piscina(estilo)
    assert "sem_a_chamada" not in no_alto and len(no_alto["textos"]) == len(embaixo["textos"])


def test_a_camera_nao_corta_a_foto_que_o_criador_deixou_no_canto(som_do_video):
    # O mesmo vídeo: a câmera que chega perto cortava o alto da foto dele, e ela passeava pela tela.
    foto = [(61.0, 93.0, 7.0, 24.0, 0.0, 9.7)]
    dinamico = _da_piscina(ee.DINAMICO, por_cima=foto)
    assert {(cena["de"], cena["ate"]) for cena in dinamico["cenas"]} == {(1.0, 1.0)} and dinamico["passagens"]
    zoeira = _da_piscina(ee.ZOEIRA, por_cima=foto)
    assert zoeira["camera"]["ate"] == 1.0 and zoeira["aproximacoes"] == []
    # Sem ela, com a coisa dele no meio da tela ou com a que passa depressa, a câmera chega perto como sempre.
    for coisas in ([], [(30.0, 70.0, 70.0, 80.0, 0.0, 9.7)], [(61.0, 93.0, 7.0, 24.0, 0.0, 2.0)]):
        assert any(cena["ate"] > 1.05 for cena in _da_piscina(ee.DINAMICO, por_cima=coisas)["cenas"]), coisas
        assert _da_piscina(ee.ZOEIRA, por_cima=coisas)["camera"]["ate"] > 1.0


def test_as_palavras_aparecem_quando_sao_ditas_e_todas(som_do_video):
    p = plano(ee.DINAMICO)
    na_tela = [(w["texto"], w["t"]) for t in p["textos"] for linha in t["linhas"] for w in linha["palavras"]]
    ditas = [(ee._limpa(w["texto"]).lower(), w["t"]) for w in palavras(FALA)]
    assert [w.lower() for w, _t in na_tela] == [w for w, _t in ditas]
    assert all(0 <= dita - tela <= ee.ADIANTA + 0.011 for (_w, tela), (_x, dita) in zip(na_tela, ditas))
    fins = [t["fim"] for t in p["textos"]]
    assert fins == sorted(fins) and fins[-1] <= 9.0


def _de_uma_fala(estilo, frase, passo, letra=0):
    """[(entrada, saída, palavras)] dos textos de uma fala, com uma palavra a cada passo segundos."""
    ditas = [{"texto": palavra, "t": round(i * passo, 2), "fim": round((i + 0.9) * passo, 2)}
             for i, palavra in enumerate(frase.split())]
    blocos = ee.blocos_da_fala(ditas, {i for i in range(len(ditas)) if i % 4 == 2}, ee.LETRAS_DO_BLOCO[estilo])
    textos, _lugares = ee.textos_no_lugar(blocos, estilo, ee.LETRAS[estilo][letra], {}, ditas[-1]["fim"] + 0.6)
    return [(min(p["t"] for linha in texto["linhas"] for p in linha["palavras"]), texto["fim"],
             [p["texto"] for linha in texto["linhas"] for p in linha["palavras"]]) for texto in textos]


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("passo", [0.12, 0.18, 0.3])
def test_um_texto_de_cada_vez_na_tela_tambem_na_fala_rapida(estilo, passo):
    # Pedido do Rafael (23/12/2026, 22h11: "Ficou legenda sobrelocada em cima de outra legenda"): na fala rápida, o
    # mínimo na tela segurava um bloco por cima do seguinte, por até 0,25 s.
    frase = ("olha só que coisa linda essa bolsa aqui é grande por dentro cabe tudo e ainda tem um bolso com zíper pra "
             "guardar o celular ela é de couro bem macio e a alça regula do jeito que você quiser")
    for letra in range(len(ee.LETRAS[estilo])):
        textos = _de_uma_fala(estilo, frase, passo, letra)
        assert [p.lower() for _de, _ate, palavras in textos for p in palavras] == frase.split()
        for (_de, ate, este), (de, _ate, seguinte) in zip(textos, textos[1:]):
            assert ate <= de + 0.001, (este, seguinte)
        # As palavras ditas depressa vão juntas: nenhum bloco passa rápido demais para ler.
        assert not [t for t in textos[:-1] if t[1] - t[0] < 0.35]


def _na_tela(estilo, letra, frase, fortes=()):
    """As linhas de uma frase no lugar delas: [(y do centro, tamanho, texto)]."""
    bloco = [{"texto": palavra, "t": round(i * 0.3, 2), "fim": round(i * 0.3 + 0.28, 2), "forte": i in fortes,
              "numero": i, "pausa": 1.0} for i, palavra in enumerate(frase.split())]
    textos, _lugares = ee.textos_no_lugar([bloco], estilo, letra, {}, 3.0)
    return [(linha["y"], linha["tam"], " ".join(p["texto"] for p in linha["palavras"])) for linha in textos[0]["linhas"]]


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("letra", [0, 1, 2])
def test_no_comercial_da_foto_os_textos_vao_no_alto_e_nao_no_produto(som_do_video, monkeypatch, estilo, letra):
    # Análise de 25/12/2026: no vídeo do chinelo, feito com a foto do anúncio, a legenda ia por cima dele do começo ao fim.
    cortes = [2.8, 5.3]
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, *a: cortes)
    p = plano(estilo, letra=ee.LETRAS[estilo][letra], textos={"da_foto": edicao_video.MINIATURA_A_DIREITA})
    assert ee.TOPO_NO_COMERCIAL >= edicao_video.FIM_DA_BARRA_DE_BUSCA and ee.defeitos_do_plano(p) == [] and p["emojis"] == []
    da_miniatura = edicao_video.CANTO_DA_MINIATURA[0] - edicao_video.LARGURA_DA_MINIATURA
    for texto in p["textos"]:
        linhas = texto["linhas"]
        # A miniatura vai em todo vídeo (pedido de 25/12/2026, 10h47), e o texto fica inteiro ao lado dela.
        for linha in linhas:
            meia = ee._largura(" ".join(w["texto"] for w in linha["palavras"]), p["letra"], linha["tam"]) / 2 \
                + linha["tam"] * ee.CONTORNO_POR_TAMANHO
            assert edicao_video.VISIVEL_NO_APP[0] <= linha["x"] - meia and linha["x"] + meia <= da_miniatura - 8
        frases = [" ".join(w["texto"] for w in linha["palavras"]) for linha in linhas]
        tintas = [[linha["y"] + v for v in ee._tinta(frase, p["letra"], linha["tam"])] for linha, frase in zip(linhas, frases)]
        # O acento da maiúscula não entra na barra de busca do app, nem a cedilha no produto.
        assert ee.TOPO_NO_COMERCIAL - 2 <= tintas[0][0] and tintas[-1][1] <= ee.PE_NO_COMERCIAL + 2 and len(linhas) <= 3, frases
    if estilo == ee.DINAMICO:
        # As cenas são as do comercial, que já tem a câmera dele: a do estilo quase não chega perto, e o alto continua livre.
        assert [cena["t"] for cena in p["cenas"]] == [0.0, *cortes]
        assert max(max(cena["de"], cena["ate"]) for cena in p["cenas"]) <= ee.PERTO_NO_COMERCIAL
        assert all(len(texto["linhas"]) <= 2 for texto in p["textos"])
    else:
        assert all(chegada["vezes"] <= ee.PERTO_NO_COMERCIAL for chegada in p["aproximacoes"])


def test_no_comercial_da_foto_todos_os_textos_vao_ao_lado_da_miniatura(som_do_video):
    p = plano(ee.DINAMICO, textos={"da_foto": edicao_video.MINIATURA_A_DIREITA, "chamada": "Toca aqui"})
    assert {tuple(texto["faixa"]) for texto in p["textos"]} == {(ee.TOPO_NO_COMERCIAL, ee.PE_NO_COMERCIAL)}
    assert all("x" in linha for texto in p["textos"] for linha in texto["linhas"]) and ee.defeitos_do_plano(p) == []
    do_outro_lado = plano(ee.DINAMICO, textos={"da_foto": edicao_video.MINIATURA_A_ESQUERDA})
    assert {linha["x"] for texto in do_outro_lado["textos"] for linha in texto["linhas"]} == {458}


def _quadro_de_teste(no_alto=False, no_meio=True):
    """Um quadro do vídeo com a parede lisa e, onde pedem, listras (o produto de perto) no alto ou no meio da tela."""
    from PIL import Image, ImageDraw
    quadro = Image.new("RGB", (240, 426), (200, 200, 200))
    desenho = ImageDraw.Draw(quadro)
    for vai, (de, ate) in ((no_alto, (40, 122)), (no_meio, (124, 214))):
        for x in range(0, 240, 6) if vai else ():
            desenho.line([(x, de), (x, ate)], fill=(20, 20, 20), width=2)
    return quadro


ALTO_LIVRE = {"lugares_nos_momentos": [[0.3, 3.3, ["alto_esquerda", "meio"]], [8.0, 11.0, ["alto_esquerda"]]]}
CURTOS = {"textos": [{"inicio": 0.5, "texto": "O visor é nítido"}]}


@pytest.mark.parametrize("quadro, textos, marcas, escolhas, medidos, lado", [
    ({}, {}, {}, {}, [], "direita"),
    ({"no_alto": True}, {}, {}, {}, [], ""),                                             # o alto também está cheio
    ({"no_meio": False}, {}, {}, {}, [], ""),                                            # o lugar de sempre está vazio
    ({}, {"lugares_nos_momentos": [[0.3, 3.3, ["meio"]]]}, {}, {}, [], ""),              # a IA viu o produto no alto
    ({}, {"lugares_nos_momentos": []}, {}, {}, [], ""),
    ({}, {"por_cima": [[10.0, 60.0, 12.0, 20.0, 0.0, 9.0]]}, {}, {}, [], ""),            # o título do criador no alto, em 9 dos 12 s
    ({}, {"por_cima": [[10.0, 60.0, 12.0, 20.0, 0.0, 3.0]]}, {}, {}, [], "direita"),
    # O rosto que a IA diz (o do relógio, por exemplo) só conta com o servidor achando algum.
    ({}, {}, {"rostos": [(0.0, 9.0, 150, 300)]}, {}, [], "direita"),
    ({}, {}, {"rostos": [(0.0, 9.0, 150, 300)]}, {}, [(2.0, 200, 160, 320, 300)], ""),
    ({}, {}, {"rostos": [(0.0, 9.0, 700, 900)]}, {}, [(2.0, 200, 700, 320, 900)], "direita"),
    ({}, {}, {"textos": []}, {}, [], ""),                                                # alguém fala: a legenda fica no meio
    ({}, {"ao_lado_dela": (60, 463)}, {}, {}, [], ""),
    ({}, {}, {}, {"miniatura": "esquerda"}, [], ""),
    ({}, {"lugares_nos_momentos": [[0.3, 3.3, ["alto_direita"]]]}, {}, {"miniatura": "esquerda"}, [], "esquerda"),
    ({}, {}, {}, {"miniatura": "sem"}, [], "")])
def test_o_texto_vai_no_alto_quando_o_produto_esta_no_lugar_dele(monkeypatch, quadro, textos, marcas, escolhas, medidos, lado):
    # Exemplo de 27/12/2026: "O visor é nítido" em cima do visor do relógio, com a parede vazia no alto da tela.
    monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos: [_quadro_de_teste(**quadro) for _ in tempos])
    monkeypatch.setattr(ee.rostos, "do_video", lambda video: medidos)
    onde = lambda: ee._no_alto("v.mp4", {**ALTO_LIVRE, **textos}, {**CURTOS, **marcas}, escolhas, 12.0)
    achado, ocupado = onde()
    assert achado == lado and (not ocupado or textos.get("por_cima"))
    monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos: [])
    assert onde() == ("", [])


def test_quem_decide_o_alto_e_a_conferencia_nos_quadros(monkeypatch):
    # O relógio e a mochila inteiros de 27/12/2026: a 1ª resposta da IA deu o alto por ocupado, os quadros o mostravam livre, e a
    # conferência só entrava depois de os textos já estarem em cima do produto.
    monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos: [_quadro_de_teste() for _ in tempos])
    monkeypatch.setattr(ee.rostos, "do_video", lambda video: [])
    livre, ocupado = [[0.3, 3.3, ["meio", "alto_esquerda"]]], [[0.3, 3.3, ["meio"]]]
    for primeira, nos_quadros, lado in ((ocupado, livre, "direita"), (livre, ocupado, ""), (livre, None, "direita"), ([], None, "")):
        escolhas = {"miniatura": "direita", edicao_video.ALTO_CONFERIDO: lambda lugares=nos_quadros: lugares}
        achado, _ocupado = ee._no_alto("v.mp4", {**ALTO_LIVRE, "lugares_nos_momentos": primeira}, CURTOS, escolhas, 12.0)
        assert achado == lado, (primeira, nos_quadros)


@pytest.mark.parametrize("letra", [0, 1, 2])
@pytest.mark.parametrize("frase, forte, linhas", [
    ("Tem bolsinho para guardar a paz", "paz", ["TEM BOLSINHO", "PARA GUARDAR A", "PAZ"]),
    ("Paz para guardar o material todo", "Paz", ["PAZ", "PARA GUARDAR", "O MATERIAL TODO"]),
    ("Minhas costas mereciam férias definitivas", "férias", ["MINHAS COSTAS MERECIAM", "FÉRIAS", "DEFINITIVAS"]),
    ("Achei mais um bolso", "bolso", ["ACHEI MAIS UM", "BOLSO"])])
def test_no_alto_a_frase_comprida_da_zoeira_fica_grande_o_bastante(som_do_video, letra, frase, forte, linhas):
    # Exemplo de 27/12/2026: "SAIU UM ESTOJO DO BOLSO" saiu numa linha só, com a letra pequena demais, em cima de "MÁGICO".
    p = plano(ee.ZOEIRA, texto="", letra=ee.LETRAS[ee.ZOEIRA][letra], duracao=12.0, textos={"no_alto": edicao_video.MINIATURA_A_DIREITA},
              marcas={"textos": [{"inicio": 0.5, "fim": 4.0, "texto": frase, "forte": forte, "emoji": ""}], "fala": "", "arremate": None})
    assert ee.defeitos_do_plano(p) == []
    achadas = [" ".join(w["texto"] for w in linha["palavras"]) for linha in p["textos"][0]["linhas"]]
    assert achadas == linhas and min(linha["tam"] for linha in p["textos"][0]["linhas"]) >= 32


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_no_tempo_em_que_ha_algo_no_alto_o_texto_fica_no_lugar_de_sempre(som_do_video, estilo):
    curtos = [{"inicio": 0.5, "fim": 4.0, "texto": "O visor é nítido", "forte": "nítido", "emoji": ""},
              {"inicio": 4.5, "fim": 8.0, "texto": "Conto todos os meus passos", "forte": "passos", "emoji": ""}]
    p = plano(estilo, texto="", duracao=12.0, textos={"no_alto": edicao_video.MINIATURA_A_DIREITA},
              marcas={"textos": curtos, "fala": "", "arremate": None, "alto_ocupado": [(5.0, 6.0)]})
    assert [texto["faixa"][0] for texto in p["textos"]] == [ee.TOPO_NO_COMERCIAL, ee.TOPO] and ee.defeitos_do_plano(p) == []
    assert "x" in p["textos"][0]["linhas"][0] and "x" not in p["textos"][1]["linhas"][0]
    assert p["textos"][1]["coluna"] == ee.LARGURA_DOS_TEXTOS and "coluna" not in p["textos"][0]
    assert ee._tempo_coberto([(1.0, 3.0), (2.0, 4.0), (6.0, 6.5)]) == 3.5 and ee._tempo_coberto([]) == 0


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("letra", [0, 1, 2])
def test_no_alto_os_textos_do_estilo_ficam_ao_lado_da_miniatura_e_a_camera_e_a_de_sempre(som_do_video, monkeypatch, estilo, letra):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, *a: [4.0, 8.0])
    curtos = [{"inicio": 0.5, "fim": 4.0, "texto": "O visor é nítido", "forte": "nítido", "emoji": "estrela"},
              {"inicio": 4.5, "fim": 8.0, "texto": "Conto meus passos", "forte": "passos", "emoji": ""}]
    p = plano(estilo, texto="", letra=ee.LETRAS[estilo][letra], duracao=12.0, textos={"no_alto": edicao_video.MINIATURA_A_DIREITA},
              marcas={"textos": curtos, "fala": "", "arremate": None})
    da_miniatura = edicao_video.CANTO_DA_MINIATURA[0] - edicao_video.LARGURA_DA_MINIATURA
    assert len(p["textos"]) == 2 and ee.defeitos_do_plano(p) == []
    for texto in p["textos"]:
        assert tuple(texto["faixa"]) == (ee.TOPO_NO_COMERCIAL, ee.PE_NO_COMERCIAL)
        for linha in texto["linhas"]:
            meia = ee._largura(" ".join(w["texto"] for w in linha["palavras"]), p["letra"], linha["tam"]) / 2 \
                + linha["tam"] * ee.CONTORNO_POR_TAMANHO
            assert edicao_video.VISIVEL_NO_APP[0] <= linha["x"] - meia and linha["x"] + meia <= da_miniatura - 8
    # A câmera continua a do estilo: só o comercial da foto tem a dele. E o emoji continua embaixo do texto, também no alto.
    vezes = [v for cena in p.get("cenas") or () for v in (cena["de"], cena["ate"])] + [c["vezes"] for c in p.get("aproximacoes") or ()]
    assert max(vezes) > ee.PERTO_NO_COMERCIAL
    if estilo == ee.ZOEIRA:
        assert [emoji["nome"] for emoji in p["emojis"]] == ["estrela"]
        assert ee.TOPO_NO_COMERCIAL < p["emojis"][0]["y"] < ee.PE_NO_COMERCIAL + ee.ABAIXO_DO_ALTO


def test_o_corpo_do_estilo_decide_o_lugar_dos_textos_pelos_quadros(som_do_video, monkeypatch, tmp_path):
    monkeypatch.setattr(videos, "duracao", lambda v: 12.0)
    monkeypatch.setattr(videos, "recorte_da_tela", lambda v: "")
    monkeypatch.setattr(ee, "porque_nao_serve", lambda *a: "")
    monkeypatch.setattr(edicao_video, "legendas_no_tempo", lambda v, legendas: (legendas, "", ""))
    monkeypatch.setattr(ee, "marcas_da_ia", lambda *a, **k: {
        "textos": [{"inicio": 0.5, "fim": 4.0, "texto": "O visor é nítido", "forte": "nítido", "emoji": ""}], "respondeu": True})
    monkeypatch.setattr(ee, "desenhar", lambda plano, destino: ee.SEM_O_DESENHO)
    for quadro, topo in (({}, ee.TOPO_NO_COMERCIAL), ({"no_alto": True}, ee.TOPO)):
        monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos, q=quadro: [_quadro_de_teste(**q) for _ in tempos])
        ee.corpo("v.mp4", ee.DINAMICO, "Relógio", dict(ALTO_LIVRE), str(tmp_path / "c.mp4"), {"miniatura": "direita"})
        assert [texto["faixa"][0] for texto in ee.ULTIMO["plano"]["textos"]] == [topo]


def test_o_lugar_dos_textos_ao_lado_da_miniatura_que_desceu():
    abaixo, direita, esquerda = edicao_video.MINIATURA_ABAIXO, edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA
    # Embaixo do texto que o criador pôs nos dois cantos, ela chega à altura dos nossos: sobra a coluna do outro lado.
    assert ee._ao_lado_dela({"miniatura": direita, abaixo: [204, 180]}) == (60, 463)
    assert ee._ao_lado_dela({"miniatura": direita, abaixo: [204, 120]}) == (60, 523)
    assert ee._ao_lado_dela({"miniatura": esquerda, abaixo: [204, 180]}) == (257, 660)
    # No canto de sempre, ou descida só um pouco, ela não chega neles.
    for escolhas in ({}, {"miniatura": direita}, {"miniatura": direita, abaixo: [20, 180]},
                     {"miniatura": edicao_video.SEM_MINIATURA, abaixo: [204, 180]}):
        assert ee._ao_lado_dela(escolhas) is None, escolhas


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("letra", [0, 1, 2])
def test_com_a_miniatura_embaixo_do_texto_do_criador_os_nossos_vao_ao_lado_dela(som_do_video, estilo, letra):
    # O gloss de 27/12/2026 ("POV: Não sei o que te dar de presente" no meio do alto): nos estilos, a miniatura ficava de fora.
    lado = {"ao_lado_dela": (60, 463), "por_cima": [[16.0, 82.0, 11.6, 25.2, 0.0, 9.0]]}
    p = plano(estilo, letra=ee.LETRAS[estilo][letra], textos=dict(lado, chamada="Toca aqui"))
    assert ee.defeitos_do_plano(p) == [] and p["textos"]
    for texto in p["textos"]:
        for linha in texto["linhas"]:
            meia = ee._largura(" ".join(w["texto"] for w in linha["palavras"]), p["letra"], linha["tam"]) / 2 \
                + linha["tam"] * ee.CONTORNO_POR_TAMANHO
            assert linha["x"] - meia >= edicao_video.VISIVEL_NO_APP[0] and linha["x"] + meia <= 477 and linha["tam"] >= 40, linha
        assert tuple(texto["faixa"]) == (ee.TOPO, ee.PE)
    assert all(emoji["x"] == p["textos"][0]["linhas"][0]["x"] for emoji in p["emojis"])


def test_nos_estilos_a_miniatura_tambem_desce_ate_embaixo_do_texto_do_criador(monkeypatch, tmp_path):
    recebidos, chamadas = [], []
    monkeypatch.setattr(videos, "mudo", lambda v: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -16.0)
    monkeypatch.setattr(videos, "duracao", lambda v, *a, **k: 12.0)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *a, **k: {
        "nome": "Gloss", "chamada": "Toca aqui", "vantagem": "Brilha", "gancho": "Achei o presente dela", "legendas": [], "musica": "calma",
        "canto_ocupado": True, "outro_canto_ocupado": True, "por_cima": [[19.0, 81.5, 14.0, 25.3, 0.0, 12.0]]})
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *a, **k: ({}, 0, 0))
    monkeypatch.setattr(edicao_video, "_o_que_cobrem", lambda video, lugares, nome, o_que, **_k: ([False] * len(lugares), ""))

    def corpo(video, estilo, nome, textos, destino, escolhas=None, musica="", cor=None):
        recebidos.append((escolhas["miniatura"], escolhas[edicao_video.MINIATURA_ABAIXO]))
        open(destino, "wb").write(b"corpo")
        return "", {}

    def editar_2(*resto, escolhas=None, **_mais):
        chamadas.append((resto[10], escolhas.get(edicao_video.MINIATURA_ABAIXO)))
        return "", {"textos": ["x"], "original": 12.0}
    monkeypatch.setattr(ee, "corpo", corpo)
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    motivo, como, _d = edicao_video.editar_para_postar("v.mp4", b"foto", str(tmp_path / "pronto.mp4"), "Gloss", estilo=ee.ZOEIRA)
    # Uma pergunta só diz o tamanho dela: vale para o estilo, que deixa o lado livre, e para a montagem.
    da_vez = [204, edicao_video.LARGURA_DA_MINIATURA]
    assert motivo == "" and "no estilo Zoeira" in como and edicao_video.SEM_A_MINIATURA not in como
    assert recebidos == [(edicao_video.MINIATURA_A_DIREITA, da_vez)] and chamadas == [(edicao_video.LARGURA_DA_MINIATURA, da_vez)]


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("da_foto", [{}, {"da_foto": edicao_video.MINIATURA_A_DIREITA}])
def test_nenhum_texto_curto_fica_junto_da_chamada_vermelha(som_do_video, monkeypatch, estilo, da_foto):
    # O ventilador de 26/12/2026: "VENTILA O AMBIENTE TODO" e "GARANTA O SEU NA VITRINE ABAIXO" na tela ao mesmo tempo.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [])
    ditos = [(0.0, "Olha que leve"), (3.1, "Dobra e guarda"), (7.0, "Vem com controle"), (9.4, "Ventila a sala toda"),
             (11.0, "Gira pra todo lado"), (14.0, "Cabe em qualquer canto"), (19.0, "Nem faz barulho")]
    curtos = [{"inicio": quando, "texto": texto, "forte": "", "emoji": "", "fim": quando + 3.0} for quando, texto in ditos]

    def na_tela(textos):
        p = ee.plano_do_video("v.mp4", estilo, "Ventilador", dict(textos, **da_foto), [], 24.0,
                              {"textos": [dict(c) for c in curtos], "produto": []}, letra=ee.LETRAS[estilo][0], sorte=random.Random(3))
        return p, [(min(w["t"] for linha in texto["linhas"] for w in linha["palavras"]), texto["fim"],
                    " ".join(w["texto"] for linha in texto["linhas"] for w in linha["palavras"]).lower()) for texto in p["textos"]]
    sem_ela = na_tela({})[1]
    assert len(sem_ela) == len(ditos)
    p, com_ela = na_tela({"chamada": "Garanta o seu na vitrine abaixo"})
    de, ate = ee.tempo_da_chamada({"chamada": "Garanta"}, 24.0)
    assert (de, ate) == (17.75, 21.25) and p["chamada"] == [17.75, 21.25]
    assert all(fim <= de or entra >= ate for entra, fim, _texto in com_ela) and ee.defeitos_do_plano(p) == []
    # O que ainda estaria na tela sai antes dela; o que entraria com ela fica de fora.
    assert [texto for *_tempo, texto in com_ela] == [texto.lower() for _quando, texto in ditos[:-1]]
    # A conta do plano pega os dois juntos, se um dia voltarem a ficar.
    com_defeito = json.loads(json.dumps(p))
    com_defeito["textos"][-1]["fim"] = 18.5
    assert ee.defeitos_do_plano(com_defeito) == [ee.DOIS_TEXTOS]


def test_o_texto_que_entraria_com_a_chamada_espera_ela_sair():
    # O jogo de jantar da amostra de 28/12/2026: a cena do último texto trocava 0,3 s antes do fim da chamada, e ele sumia.
    def curto(inicio, fim, texto="Montei o jogo completo"):
        return {"inicio": inicio, "texto": texto, "forte": "", "emoji": "", **({"fim": fim} if fim else {})}
    chamada = (11.98, 15.48)
    for fim, sai in ((17.9, 17.9), (None, 17.9)):
        ficam = ee._fora_da_chamada([curto(2.0, 5.0, "Um prato para cada"), curto(15.13, fim)], chamada, 17.9)
        assert [(t["inicio"], t.get("fim")) for t in ficam] == [(2.0, 5.0), (15.48, fim)] and sai - ficam[-1]["inicio"] > 2.4
    # A imagem dele já saiu, ou o seguinte vem antes de dar tempo de ler: ele não entra.
    assert ee._fora_da_chamada([curto(15.13, 16.2)], chamada, 17.9) == []
    ficam = ee._fora_da_chamada([curto(13.0, 14.9), curto(15.13, None), curto(16.0, 17.9, "Cabe na gaveta")], chamada, 17.9)
    assert [t["texto"] for t in ficam] == ["Cabe na gaveta"]


def test_nenhum_trecho_comprido_fica_sem_nada_para_ler(som_do_video, monkeypatch):
    # A mesma amostra: 5,3 s sem texto no meio do vídeo, nas cenas em que a IA não teve o que dizer.
    def curto(inicio, fim, texto):
        return {"inicio": inicio, "fim": fim, "texto": texto, "forte": "", "emoji": ""}
    curtos, enchem = [curto(0.0, 3.0, "Troquei tudo da mesa"), curto(3.2, 6.67, "Um prato para cada")], ["Vai do forno à mesa", "Jogo de jantar"]

    def vaos(textos, chamada, duracao):
        agora, achados = 0.0, []
        for de, ate in sorted([(t["inicio"], t["fim"]) for t in textos] + [chamada] * bool(chamada)) + [(duracao, duracao)]:
            assert de >= agora - 0.01, "dois textos juntos"
            achados.append(de - agora)
            agora = ate
        return max(achados)
    cheios = ee.sem_um_vao_comprido(curtos, enchem, (11.98, 15.48), 17.9)
    assert [(t["inicio"], t["fim"], t["texto"]) for t in cheios[2:]] == [(7.17, 10.37, "Vai do forno à mesa")]
    assert vaos(cheios, (11.98, 15.48), 17.9) <= ee.VAO_SEM_NADA
    # Um de cada, nunca o mesmo duas vezes, e nunca o que repete a ideia de outro texto do vídeo.
    cheios = ee.sem_um_vao_comprido(curtos, enchem, None, 40.0)
    assert [t["texto"] for t in cheios[2:]] == enchem
    assert ee.sem_um_vao_comprido(curtos, ["Um prato para cada um", "Troquei a mesa"], None, 40.0) == curtos
    assert ee.sem_um_vao_comprido(curtos, enchem, None, 10.0) == curtos and ee.sem_um_vao_comprido([], [], None, 9.0) == []
    # No plano, com a chamada vermelha: a vantagem entra no vão, e nada fica junto.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [])
    p = ee.plano_do_video("v.mp4", ee.DINAMICO, "Jogo de jantar", {"chamada": "Garanta o seu", "vantagem": enchem[0], "nome": enchem[1]}, [],
                          17.9, {"textos": curtos, "produto": []}, letra=ee.LETRAS[ee.DINAMICO][0], sorte=random.Random(3))
    ditos = [" ".join(w["texto"] for linha in t["linhas"] for w in linha["palavras"]).lower() for t in p["textos"]]
    assert ditos == ["troquei tudo da mesa", "um prato para cada", "vai do forno à mesa"] and ee.defeitos_do_plano(p) == []


def test_a_legenda_da_fala_segue_embaixo_da_chamada(som_do_video):
    # A fala é o que se ouve naquela hora: a legenda dela não para por causa da chamada, que fica no alto.
    com_ela, sem_ela = (plano(ee.DINAMICO, textos=textos) for textos in ({"chamada": "Toca aqui"}, {}))
    assert "chamada" not in com_ela and [t["fim"] for t in com_ela["textos"]] == [t["fim"] for t in sem_ela["textos"]]


@pytest.mark.parametrize("lado", [edicao_video.MINIATURA_A_DIREITA, edicao_video.MINIATURA_A_ESQUERDA])
def test_nem_a_palavra_mais_comprida_encosta_na_miniatura(som_do_video, lado):
    for letra in ee.LETRAS[ee.DINAMICO]:
        p = plano(ee.DINAMICO, "Superantiderrapante extraconfortavelmente impermeabilizado", {"fortes": {0}, "arremate": None},
                  letra=letra, textos={"da_foto": lado})
        assert len(p["textos"]) >= 2
        meia_dela = edicao_video.LARGURA_DA_MINIATURA / 2
        x = edicao_video.centro_da_miniatura(edicao_video.LARGURA_DA_MINIATURA, lado)[0]
        for texto in p["textos"]:
            for linha in texto["linhas"]:
                meia = ee._largura(" ".join(w["texto"] for w in linha["palavras"]), p["letra"], linha["tam"]) / 2 \
                    + linha["tam"] * ee.CONTORNO_POR_TAMANHO
                assert abs(linha["x"] - x) >= meia + meia_dela + 8, (letra["arquivo"], linha["tam"])


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
@pytest.mark.parametrize("frase, fortes", [("olha que móvel", {2}), ("para a família?", {2}), ("de bancada prático", {2}),
                                           ("o quarto com aparência", ()), ("a jogada é órgão", {3}),
                                           ("solução para você já", {3})])
def test_o_acento_de_uma_linha_nao_entra_na_de_cima(estilo, frase, fortes):
    # Olhar crítico de 23/12/2026: em "OLHA QUE / MÓVEL", o acento do "Ó" saía por cima da linha de cima.
    for letra in ee.LETRAS[estilo]:
        linhas = _na_tela(estilo, letra, frase, fortes)
        for (y1, tam1, texto1), (y2, tam2, texto2) in zip(linhas, linhas[1:]):
            pe, alto = y1 + ee._tinta(texto1, letra, tam1)[1], y2 + ee._tinta(texto2, letra, tam2)[0]
            assert alto >= pe - 0.5, (letra["arquivo"], texto1, texto2, pe, alto)
        # O bloco continua na faixa livre do app.
        assert linhas[0][0] - linhas[0][1] * 0.6 >= ee.TOPO and linhas[-1][0] + linhas[-1][1] * 0.5 <= ee.PE


def test_a_conta_do_plano_acha_o_defeito_antes_de_desenhar(som_do_video):
    # Pedido do Rafael (23/12/2026, 22h11): nenhum plano nosso tem defeito, e cada defeito é achado pelos números.
    import copy
    for estilo in (ee.ZOEIRA, ee.DINAMICO):
        for letra in ee.LETRAS[estilo]:
            bom = plano(estilo, letra=letra)
            assert ee.defeitos_do_plano(bom) == [], (estilo, letra["arquivo"])

            def com(muda):
                ruim = copy.deepcopy(bom)
                muda(ruim)
                return ee.defeitos_do_plano(ruim, onde)
            onde = []
            assert ee.DOIS_TEXTOS in com(lambda p: p["textos"][0].update(fim=p["textos"][0]["fim"] + 0.4))
            assert onde == []
            assert ee.FORA_DO_LUGAR in com(lambda p: p["textos"][1]["linhas"][-1].update(y=690))
            assert ee.FORA_DO_LUGAR in com(lambda p: p["textos"][1]["linhas"][0]["palavras"].append(
                {"texto": "comprida demais para caber", "t": 9.0, "forte": False}))
            # De que lado e quanto: em 01/01/2027, o registro dizia só "texto fora do lugar dele", e o porquê não deu para achar.
            assert re.fullmatch(r"o texto 2 de \d+ passa \d+ px abaixo", onde[0]) and onde[-1].endswith(" px dos lados"), onde
            assert com(lambda p: p["textos"][0].update(fim=0.05)) == [ee.RAPIDO]
            duas = next(i for i, t in enumerate(bom["textos"]) if len(t["linhas"]) > 1)
            assert ee.LINHA_NA_OUTRA in com(lambda p: p["textos"][duas]["linhas"][1].update(
                y=p["textos"][duas]["linhas"][0]["y"] + 20))
            meio = bom["textos"][duas]["linhas"][0]
            assert ee.EMOJI_NO_TEXTO in com(lambda p: p.update(emojis=[
                {"nome": "fogo", "t": bom["textos"][duas]["fim"] - 0.3, "fim": bom["textos"][duas]["fim"], "x": 360,
                 "y": meio["y"], "tam": 112}]))


def test_o_plano_com_defeito_vai_com_a_edicao_normal_e_conta_como_falha(som_do_video, monkeypatch, tmp_path):
    import db
    monkeypatch.setattr(ee, "porque_nao_serve", lambda *a: "")
    monkeypatch.setattr(ee, "marcas_da_ia", lambda *a, **k: {"textos": []})
    monkeypatch.setattr(ee, "plano_do_video", lambda *a, **k: {"com": "defeito"})
    monkeypatch.setattr(ee, "defeitos_do_plano", lambda p, onde: onde.append("o texto 2 de 3 passa 14 px acima") or [ee.DOIS_TEXTOS, ee.RAPIDO])
    monkeypatch.setattr(ee, "desenhar", lambda *a, **k: pytest.fail("não desenha o plano com defeito"))
    monkeypatch.setattr(edicao_video, "legendas_no_tempo", lambda v, legendas: (legendas, "", ""))
    porque, _plano = ee.corpo("v.mp4", ee.ZOEIRA, "Copo", {}, str(tmp_path / "s.mp4"))
    assert porque == f"{ee.DOIS_TEXTOS}, {ee.RAPIDO}"
    with db.conexao() as conexao:
        assert tuple(conexao.execute("SELECT resultado, ok, detalhe FROM registro_processos WHERE processo = ?", (ee.PROCESSO,)).fetchone()) \
            == (ee.NAO_SAIU, 0, f"{porque}; o texto 2 de 3 passa 14 px acima")


def test_o_acento_da_letra_de_quadrinho_nao_sai_cortado():
    import desenho_dos_estilos as desenho
    for letra in ee.LETRAS[ee.ZOEIRA] + ee.LETRAS[ee.DINAMICO]:
        for texto in ("ÓRGÃO", "ÊXITO", "AÇAÍ", "PRAÇA"):
            imagem = desenho.palavra(texto, 100, letra["arquivo"], letra.get("variacao", ""), (255, 255, 255),
                                     (255, 255, 255), (0, 0, 0), 8)[0]
            bordas = (imagem[0, :, 3], imagem[-1, :, 3], imagem[:, 0, 3], imagem[:, -1, 3])
            assert max(int(borda.max()) for borda in bordas) < 40, (letra["arquivo"], texto)


def test_a_frase_comprida_do_dinamico_vai_em_tres_linhas_com_a_letra_grande():
    # Amostra de 23/12/2026: "Acabamento caprichado em relevo" saiu em duas linhas, com a letra pequena.
    for letra in ee.LETRAS[ee.DINAMICO]:
        linhas = _na_tela(ee.DINAMICO, letra, "Acabamento caprichado em relevo", {3})
        assert len(linhas) <= 3 and min(tam for _y, tam, _t in linhas) >= 64, linhas
        assert len(_na_tela(ee.DINAMICO, letra, "Leveza que o pé quer", {0})) == 2


def test_a_palavra_forte_contrasta_com_o_produto():
    # A palavra azul sumia no frasco azul (22/12/2026).
    for _ in range(20):
        de_cima, de_baixo, contorno = ee._cores_da_palavra_forte((30, 90, 210), random.Random(_))
        assert de_baixo not in ((40, 130, 255),) and max(contorno) < 70
    # Nem a ponta de cima do degradê fica na cor dele: num kit rosa, a letra ia do rosa ao roxo e ficava fraca.
    for _ in range(20):
        assert ee._cores_da_palavra_forte((224, 74, 150), random.Random(_))[0] != (255, 126, 200)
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
    # Nem no tempo da chamada vermelha, que também é um texto na tela: antes dela ou, se couber, depois.
    blocos = [[{"t": 0.1, "fim": 1.0}], [{"t": 12.0, "fim": 13.0}]]
    assert ee._lugar_do_suspense(5.0, blocos, 15) == 5.0
    precisa = ee.NOTAS_DO_SUSPENSE[-1] + ee.FICA_DO_SUSPENSE + 0.25
    assert ee._lugar_do_suspense(5.0, blocos, 15, (5.5, 9.0)) == round(5.5 - precisa, 2)
    assert ee._lugar_do_suspense(8.0, blocos, 15, (5.5, 9.0)) == 9.0


def test_no_dinamico_cada_cena_tem_a_sua_passagem_e_a_troca_cai_no_corte_do_video(som_do_video, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, *a: [3.05])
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
    assert com["musica"]["de"] == videos.comeco_depois_da_abertura("musica_calma.m4a") and com["musica"]["ganho_db"] == ee.MUSICA_COM_VOZ
    assert com["original"]["ganho_db"] == 8.0 and len(com["musica"]["abaixar"]) == 1
    assert "musica" not in plano(ee.ZOEIRA, marcas={"musica": True})["som"]
    som_do_video["fundo"] = 6.0                              # a IA não ouviu, mas o fundo das pausas está cheio
    assert "musica" not in plano(ee.ZOEIRA, marcas={"musica": False})["som"]
    som_do_video["fundo"] = 40.0
    assert "musica" not in plano(ee.ZOEIRA, com_musica=False)["som"]                      # desligada no painel
    # A IA ouve música onde só há a voz (2 das amostras de 22/12/2026): o silêncio entre as palavras a desmente. A que o
    # robô pôs por baixo da narração, ele sabe que está lá.
    som_do_video["vazio"] = True
    assert "musica" in plano(ee.ZOEIRA, marcas={"musica": True})["som"]
    assert "musica" not in plano(ee.ZOEIRA, marcas={"musica": True, "musica_certa": True})["som"]


@pytest.mark.parametrize("pausas, vazio", [
    ((-50, -48), True),          # só a voz: entre as palavras, quase nada
    ((-50, -36), False),         # uma pausa só com som já é dúvida: vale a resposta da IA
    ((-34, -35), False),         # a música baixinha segura o som nas pausas
    ((-50,), False)])            # uma pausa só não diz nada
def test_o_silencio_entre_as_palavras_diz_que_nao_ha_musica(monkeypatch, pausas, vazio):
    palavras, volumes = [], []
    for i in range(len(pausas) + 1):
        palavras.append({"t": len(volumes) * 0.05, "fim": len(volumes) * 0.05 + 0.6})
        volumes += [-20.0] * 12
        if i < len(pausas):
            volumes += [-24.0, pausas[i], pausas[i], -25.0]
    monkeypatch.setattr(videos, "som_por_janela", lambda v, janela: volumes if janela == 0.05 else 1 / 0)
    assert ee.sem_nada_por_baixo("v.mp4", palavras) is vazio
    assert ee.sem_nada_por_baixo("v.mp4", []) is False


def test_a_conversa_de_fundo_nao_fica_no_som(som_do_video):
    textos = [{"inicio": 0.0, "texto": "Pé cansado", "forte": "cansado", "emoji": ""},
              {"inicio": 3.0, "texto": "Pé feliz", "forte": "feliz", "emoji": ""}]
    p = plano(ee.ZOEIRA, marcas={"fala": "conversa", "textos": textos, "suspense": None})
    assert "original" not in p["som"] and p["som"]["musica"]["ganho_db"] == 0.0 and not p["som"]["musica"]["abaixar"]
    na_tela = " ".join(w["texto"] for t in p["textos"] for linha in t["linhas"] for w in linha["palavras"])
    assert na_tela == "PÉ CANSADO PÉ FELIZ"


# --- A música baixinha na edição normal (P447 1) ---

def _editor_que_anota(monkeypatch, textos):
    """O editar_para_postar com a IA e o Editor 2 falsos; devolve o que o Editor 2 recebeu em cada edição."""
    recebidos = []
    monkeypatch.setattr(videos, "mudo", lambda v: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -16.0)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *a, **k: dict(
        {"nome": "Luminária", "chamada": "Toca aqui", "vantagem": "Dobra", "gancho": "Cansou?", "musica": "calma"},
        **textos))
    monkeypatch.setattr(edicao_video, "conferir_o_alto", lambda *a, **k: ({}, 0, 0))

    def editar_2(video, foto, destino, comeco, meio, fim, *resto, **mais):
        recebidos.append((os.path.basename(video), resto[2], os.path.exists(video)))
        return "", {"textos": [fim], "original": 6.0}
    monkeypatch.setattr(edicao_video, "editar_2", editar_2)
    return recebidos


def test_o_video_sem_musica_ganha_a_nossa_baixinha_na_edicao_normal(tmp_path, monkeypatch):
    # P447 1: "põe só o que falta: legenda, música baixa". Só quando a IA não ouve música nele e as pausas da fala estão quietas.
    video, destino, postas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    open(video, "wb").write(b"v")
    recebidos = _editor_que_anota(monkeypatch, {"tem_musica": False})
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [(0.0, 0.4, "Olha"), (0.5, 0.9, "isso")])

    def por_baixo(video, palavras, musica, destino):
        postas.append((len(palavras), os.path.basename(musica)))
        open(destino, "wb").write(b"com musica")
        return ""
    monkeypatch.setattr(ee, "musica_por_baixo", por_baixo)
    anotado = {}
    motivo, como, _d = edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.NORMAL,
                                                       anotar=anotado)
    assert motivo == "" and "no estilo" not in como and anotado["estilo"] == ee.NORMAL
    assert postas == [(2, "musica_calma.m4a")]
    # O som do vídeo já leva a música: o Editor 2 não põe outra, e o arquivo sai do disco depois.
    assert recebidos == [("pronto_com_musica.mp4", None, True)]
    assert not os.path.exists(str(tmp_path / "pronto_com_musica.mp4"))
    # Sem estilo (o rascunho do robô), também: é ela que abre o vídeo e segue nele. O Editar ✏️ a põe de novo, a mesma.
    anotado = {}
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", anotar=anotado)
    assert len(postas) == 2 and recebidos[-1][0] == "pronto_com_musica.mp4" and anotado["refazer"]["baixinha"] == "calma"
    edicao_video.refazer_para_postar(video, b"foto", destino, anotado["refazer"])
    assert postas[2:] == [(2, "musica_calma.m4a")] and recebidos[-1][0] == "pronto_com_musica.mp4"
    assert not os.path.exists(str(tmp_path / "pronto_com_musica.mp4"))
    # O rascunho de antes, que foi com o som dele, sai como saiu.
    edicao_video.refazer_para_postar(video, b"foto", destino, {k: v for k, v in anotado["refazer"].items() if k != "baixinha"})
    assert len(postas) == 3 and recebidos[-1][0] == "bruto.mp4"
    # A IA que ouve música onde só há a voz: o silêncio entre as palavras a desmente (22/12/2026).
    _editor_que_anota(monkeypatch, {"tem_musica": True})
    vistas = []
    monkeypatch.setattr(ee, "sem_nada_por_baixo", lambda v, palavras: vistas.append(palavras) or True)
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.NORMAL)
    assert len(postas) == 4 and vistas[0] == [{"t": 0.0, "fim": 0.4}, {"t": 0.5, "fim": 0.9}]


def test_o_video_que_ja_chega_com_musica_nao_ganha_outra_nem_no_normal_nem_nos_estilos(tmp_path, monkeypatch):
    # O narrado, com a nossa música por baixo da voz, e o separado, com a dele: a IA pode não ouvir uma música tão baixa,
    # e o robô diz que ela está lá (tem_musica). Basta uma das duas respostas da IA dizer que há música.
    video, destino, chamadas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    open(video, "wb").write(b"v")
    recebidos = _editor_que_anota(monkeypatch, {"tem_musica": False})
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [])
    monkeypatch.setattr(ee, "musica_por_baixo", lambda *a: chamadas.append(a) or ee.JA_HA_ALGO_TOCANDO)
    monkeypatch.setattr(ee, "sem_nada_por_baixo", lambda v, palavras: False)
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.NORMAL, tem_musica=True)
    assert chamadas == [] and recebidos[-1][0] == "bruto.mp4"
    monkeypatch.setattr(videos, "duracao", lambda v: 9.0)
    monkeypatch.setattr(videos, "medidas_na_tela", lambda v: (720, 1280))
    monkeypatch.setattr(edicao_video, "legendas_no_tempo", lambda v, legendas: (
        [(0.2, 5.0, "Olha só que coisa linda demais", [(0.2 + i * 0.8, 0.8 + i * 0.8) for i in range(6)])], "", ""))
    monkeypatch.setattr(ee, "_perguntar", lambda v, pedido: {"fala": "produto", "musica": False})
    monkeypatch.setattr(ee, "fundo_das_pausas", lambda v, palavras: 40.0)
    monkeypatch.setattr(ee, "_voz_irregular", lambda v, palavras: False)
    monkeypatch.setattr(ee, "desenhar", lambda plano, destino: ee.SEM_O_DESENHO)
    planos = []
    for tem in (True, False):
        textos = {"nome": "Luminária", "legendas": [(0.2, 5.0, "Olha só que coisa linda demais")], "tem_musica": tem}
        ee.corpo(video, ee.ZOEIRA, "Luminária", textos, destino, musica="/m/musica_calma.m4a")
        planos.append(ee.ULTIMO["plano"]["som"])
    assert "musica" not in planos[0] and "musica" in planos[1]


@pytest.mark.parametrize("textos, palavras, porque", [
    ({"tem_musica": True}, [], ""), ({}, [], ""), ({"tem_musica": False}, None, ""), ({"tem_musica": True}, None, ""),
    ({"tem_musica": False}, [(0.0, 0.4, "Olha")], ee.JA_HA_ALGO_TOCANDO)])
def test_a_musica_nao_entra_onde_ja_ha_uma_ou_sem_a_certeza(tmp_path, monkeypatch, textos, palavras, porque):
    # "Duas músicas em cima, não faz sentido" (Rafael, 21/12/2026): com a IA ouvindo música, sem a resposta dela, sem o
    # reconhecimento de voz ou com algo tocando nas pausas, o vídeo vai com o som dele.
    video, destino, chamadas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    open(video, "wb").write(b"v")
    recebidos = _editor_que_anota(monkeypatch, textos)
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: palavras)
    monkeypatch.setattr(ee, "musica_por_baixo", lambda *a: chamadas.append(a) or porque)
    motivo, _como, _d = edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.NORMAL)
    assert motivo == "" and recebidos == [("bruto.mp4", None, True)] and len(chamadas) == (1 if porque else 0)


@pytest.mark.parametrize("fala, batida, volume, sem_a_voz, ha", [
    (False, True, -14.0, None, True), (False, False, -14.0, None, False), (False, True, -30.0, None, False),
    (True, True, -14.0, (b"wav", -20.0, True), True), (True, True, -14.0, (b"wav", -20.0, False), False), (True, True, -14.0, None, False)])
def test_a_musica_que_a_ia_nao_ouviu_nao_ganha_a_nossa_por_cima(tmp_path, monkeypatch, fala, batida, volume, sem_a_voz, ha):
    # Em 25/12/2026, a IA disse que não havia música num vídeo com a dele bem alta: só a batida do som a desmente.
    video, destino, chamadas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    open(video, "wb").write(b"v")
    recebidos = _editor_que_anota(monkeypatch, {"tem_musica": False})
    monkeypatch.setattr(videos, "volume_do_som", lambda v: volume)
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [(0.0, 0.4, "Olha")] if fala else [])
    monkeypatch.setattr(videos, "tem_batida", lambda v: batida)
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda v: sem_a_voz)
    monkeypatch.setattr(ee, "musica_por_baixo", lambda *a: chamadas.append(a) or open(a[-1], "wb").close() or "")
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária")
    assert len(chamadas) == (0 if ha else 1) and recebidos[-1][0] == ("bruto.mp4" if ha else "pronto_com_musica.mp4")


@pytest.mark.parametrize("ouviu", [True, None])
def test_o_barulho_que_a_ia_tomou_por_musica_nao_deixa_o_video_sem_a_nossa(tmp_path, monkeypatch, ouviu):
    # Em 26/12/2026, 3 vídeos com o barulho da cena abriram em silêncio e foram sem música nenhuma: a IA dizia que havia.
    video, destino, chamadas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    open(video, "wb").write(b"v")
    recebidos = _editor_que_anota(monkeypatch, {} if ouviu is None else {"tem_musica": ouviu})
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [(0.0, 0.4, "Olha")])
    monkeypatch.setattr(ee, "musica_por_baixo", lambda *a: chamadas.append(a) or open(a[-1], "wb").close() or "")
    for so_barulho in (False, True):
        monkeypatch.setattr(separacao_shopee_video, "sem_musica", lambda v: so_barulho)
        edicao_video.editar_para_postar(video, b"foto", destino, "Luminária")
        assert len(chamadas) == so_barulho and recebidos[-1][0] == ("pronto_com_musica.mp4" if so_barulho else "bruto.mp4")
    # A que o robô pôs com a narração, por baixo da voz, está lá mesmo quando a medida não a acha.
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", tem_musica=True)
    assert len(chamadas) == 1 and recebidos[-1][0] == "bruto.mp4"


def test_no_rascunho_narrado_com_a_nossa_musica_outra_nao_entra_por_cima(tmp_path, monkeypatch):
    # Em 28/12/2026, o vídeo sem som narrado no rascunho do robô ia com duas músicas nossas: a introdução da primeira, baixinha por
    # baixo da voz, passava por silêncio, e quem chama a edição não dizia que ela estava lá.
    video, destino, chamadas = str(tmp_path / "bruto.mp4"), str(tmp_path / "pronto.mp4"), []
    musica, original = str(tmp_path / "musica_fofa.m4a"), str(tmp_path / "original.mp4")
    for caminho in (video, musica, original):
        with open(caminho, "wb") as arquivo:
            arquivo.write(b"v")
    recebidos = _editor_que_anota(monkeypatch, {"tem_musica": False})
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [(0.0, 0.4, "Olha")])
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda v: pytest.fail("separou à toa"))
    monkeypatch.setattr(ee, "musica_por_baixo", lambda *a: chamadas.append(a) or open(a[-1], "wb").close() or "")
    videos.lembrar_o_fundo(video, musica, 16.154, -14.0, True)
    edicao_video.editar_para_postar(video, b"foto", destino, "Luminária")
    assert chamadas == [] and recebidos[-1][0] == "bruto.mp4"
    # Por baixo da voz vai o som do próprio vídeo: o som de antes dela diz se é música ou só o barulho da cena.
    videos.lembrar_o_fundo(video, original, 0.0, -6.0, False)
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -20.0)
    for musica_nele in (True, False):
        monkeypatch.setattr(videos, "tem_batida", lambda v: musica_nele if v == original else 1 / 0)
        monkeypatch.setattr(videos, "so_barulho", lambda v: not musica_nele if v == original else 1 / 0)
        assert separacao_shopee_video.sem_musica(video) is not musica_nele
        edicao_video.editar_para_postar(video, b"foto", destino, "Luminária")
        assert len(chamadas) == (0 if musica_nele else 1)


@pytest.mark.parametrize("palavras, marcas, fundo", [
    ([{"t": 0.0, "fim": 0.4}], {"musica": False}, 5.0), ([{"t": 0.0, "fim": 0.4}], {"musica": True}, 5.0), ([], {"musica": True}, None)])
def test_o_barulho_por_baixo_da_fala_nao_segura_a_nossa_musica(monkeypatch, palavras, marcas, fundo):
    # O ventilador ligado enche as pausas da fala como uma música: a medida diz qual dos dois é.
    monkeypatch.setattr(videos, "mudo", lambda v: False)
    monkeypatch.setattr(videos, "volume_do_som", lambda v: -16.0)
    monkeypatch.setattr(ee, "fundo_das_pausas", lambda v, p: fundo)
    monkeypatch.setattr(ee, "sem_nada_por_baixo", lambda v, p: False)
    monkeypatch.setattr(ee, "_voz_irregular", lambda v, p: False)
    entrou = {}
    for so_barulho in (False, True):
        monkeypatch.setattr(separacao_shopee_video, "sem_musica", lambda v: so_barulho)
        som = ee.som_do_plano("v.mp4", marcas, palavras, True, "calma.m4a", [], 9.0)
        entrou[so_barulho] = "musica" in som
        assert som["ja_tem_musica"] is not so_barulho
    assert entrou == {False: False, True: True}
    assert "musica" not in ee.som_do_plano("v.mp4", dict(marcas, musica=True, musica_certa=True), palavras, True, "calma.m4a", [], 9.0)


def test_as_pausas_em_silencio_dizem_que_nao_ha_musica_sem_separar_o_video(monkeypatch):
    monkeypatch.setattr(videos, "mudo", lambda v: False)
    monkeypatch.setattr(videos, "palavras_faladas", lambda v: [(0.0, 0.4, "Olha")])
    monkeypatch.setattr(separacao_shopee_video, "so_a_musica", lambda v: pytest.fail("separou à toa"))
    for vazio, fundo in ((True, None), (False, 28.0)):
        monkeypatch.setattr(ee, "sem_nada_por_baixo", lambda v, p: vazio)
        monkeypatch.setattr(ee, "fundo_das_pausas", lambda v, p: fundo)
        textos = {"tem_musica": False}
        edicao_video._conferir_a_musica("v.mp4", textos)
        edicao_video._adiantar_as_medidas("v.mp4")()
        assert textos == {"tem_musica": False}


def test_a_musica_por_baixo_deixa_a_imagem_igual_e_o_som_no_volume(tmp_path):
    # Um vídeo de verdade, com um tom no lugar da fala e o resto quieto: a imagem sai igual, com o som junto da música.
    if not shutil.which("ffmpeg"):
        pytest.skip("sem ffmpeg")
    bruto, destino = str(tmp_path / "bruto.mp4"), str(tmp_path / "com.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=360x640:r=30:d=8", "-f", "lavfi",
                    "-i", "sine=frequency=300:sample_rate=48000:duration=8", "-af",
                    "volume='if(between(t,1,3),1,0.0005)':eval=frame", "-c:v", "libx264", "-preset", "ultrafast",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", bruto], check=True)
    musica = os.path.join(edicao_video.PASTA_DA_MIDIA, "musica_calma.m4a")
    falas = [(1.0, 2.0, "Olha"), (2.0, 3.0, "isso")]
    assert ee.musica_por_baixo(bruto, falas, musica, destino) == ""
    assert abs(videos.duracao(destino) - videos.duracao(bruto)) < 0.1 and videos.medidas_na_tela(destino) == (360, 640)

    def volume(inicio, fim, arquivo):
        saida = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(inicio), "-to", str(fim), "-i", arquivo, "-af",
                                "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(saida.split("mean_volume:")[1].split("dB")[0])
    # Na pausa, só a música, que antes não havia; na fala, a música fica por baixo dela.
    assert volume(4, 8, bruto) < -60 and volume(4, 8, destino) > -35
    assert volume(1, 3, destino) > volume(4, 8, destino) - 6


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


@pytest.mark.parametrize("lados, recorte", [(5, "346:640:6:0"), (0, "360:640:0:0"), (40, "")])
def test_a_borda_preta_fina_sai_e_a_faixa_larga_fica(tmp_path, lados, recorte):
    # Na amostra da garrafa (22/12/2026), a borda de uns 5 px que já vinha no vídeo aparecia e sumia com o zoom.
    if not shutil.which("ffmpeg"):
        pytest.skip("sem ffmpeg")
    import desenho_dos_estilos as desenho
    caminho = str(tmp_path / "borda.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=gray:s={360 - 2 * lados}x640:r=30:d=2",
                    "-vf", f"pad=360:640:{lados}:0:color=black", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                    caminho], check=True)
    achado = videos.recorte_da_tela(caminho)
    assert achado == recorte
    quadro = next(iter(desenho.quadros_do_video({"video": caminho, "recorte": achado}, 0, 1)))
    assert quadro.shape == (1920, 1080, 3)
    assert (quadro[600, :4].mean() > 100 and quadro[600, -4:].mean() > 100) == bool(recorte)


def test_a_imagem_que_comeca_depois_do_som_nao_corre_na_frente_da_fala(video, tmp_path):
    # 27/12/2026: os vídeos baixados das redes trazem a imagem uns décimos de segundo depois do som. O estilo contava os quadros do 1º dela,
    # e a boca andava na frente da voz.
    pytest.importorskip("cv2")
    import desenho_dos_estilos as desenho
    atrasado = str(tmp_path / "atrasado.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-itsoffset", "0.2", "-i", video, "-map", "1:v", "-map", "0:a", "-c", "copy",
                    atrasado], check=True)
    assert videos.atraso_da_imagem(video) == 0.0 and round(videos.atraso_da_imagem(atrasado), 2) == 0.2
    assert videos.atraso_da_imagem("sumiu.mp4") == 0.0

    def brilhos(arquivo, de, ate):
        return [round(float(quadro[900, 500].mean())) for quadro in desenho.quadros_do_video({"video": arquivo}, de, ate)]
    certos = brilhos(video, 0, 40)
    assert len(set(certos)) > 30                                        # cada quadro é mais claro que o de antes
    assert brilhos(atrasado, 0, 40) == [certos[0]] * 6 + certos[:34]    # 0,2 s, a 30 quadros por segundo, no 1º
    assert brilhos(atrasado, 20, 30) == certos[14:24]                   # e o pedaço do meio, desenhado à parte, no mesmo tempo


def test_o_video_sem_as_medidas_vai_como_veio(monkeypatch):
    monkeypatch.setattr(videos, "medidas_na_tela", lambda v: None)
    assert videos.recorte_da_tela("v.mp4") == ""
    monkeypatch.setattr(videos, "medidas_na_tela", lambda v: (720, 1280))

    def sem_ffmpeg(*a, **k):
        raise OSError("sem ffmpeg")
    monkeypatch.setattr(videos.subprocess, "run", sem_ffmpeg)
    assert videos.recorte_da_tela("v.mp4") == ""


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
    assert videos.medidas_na_tela(destino) == (1080, 1920) and abs(videos.duracao(destino) - videos.duracao(video)) < 0.1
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

    do_plano = {}

    def corpo(video, estilo, nome, textos, destino, escolhas=None, musica="", cor=None):
        chamadas["corpo"] = (estilo, nome, os.path.basename(musica))
        open(destino, "wb").write(b"corpo")
        return "", do_plano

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
    # A chamada que cairia em cima da legenda da fala não vai (a piscina, 27/12/2026: test_a_chamada_que_cairia_na_legenda_sai).
    do_plano["sem_a_chamada"] = True
    assert edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.ZOEIRA)[0] == ""
    assert not chamadas["editar_2"][3]
    # O vídeo que não serve para o estilo vai com a edição de sempre.
    monkeypatch.setattr(ee, "corpo", lambda *a, **k: ("o vídeo não é em pé", None))
    motivo, como, _detalhe = edicao_video.editar_para_postar(video, b"foto", destino, "Luminária", estilo=ee.ZOEIRA)
    assert motivo == "" and "no estilo" not in como and chamadas["editar_2"][0] == "bruto.mp4"


def test_um_erro_no_estilo_nunca_deixa_a_pessoa_sem_o_video(monkeypatch, tmp_path):
    monkeypatch.setattr(ee, "_corpo", lambda *a: 1 / 0)
    assert ee.corpo("v.mp4", ee.ZOEIRA, "Luminária", {}, str(tmp_path / "c.mp4")) == ("erro (ZeroDivisionError)", None)
    assert ee.corpo("v.mp4", ee.NORMAL, "Luminária", {}, str(tmp_path / "c.mp4"))[0] == "o estilo é o normal"


# --- As amostras ---

def test_as_amostras_rodam_no_modulo_que_a_edicao_usa(monkeypatch):
    # 22/12: rodadas como programa, as amostras eram uma 2ª cópia do módulo, e o que a edição anotava (ULTIMO) ficava na
    # outra: as 12 edições saíram no estilo e foram apagadas como se não tivessem saído.
    import runpy
    import sys
    monkeypatch.setattr(ee, "fazer_as_amostras", lambda quais="": 7)
    monkeypatch.setattr(sys, "argv", ["estilos_da_edicao.py", "amostras"])
    monkeypatch.setattr(ee.logging, "disable", lambda nivel: None)
    with pytest.raises(SystemExit) as saida:
        runpy.run_path(ee.__file__, run_name="__main__")
    assert saida.value.code == 7


def test_as_amostras_saem_como_o_video_pedido_na_hora(monkeypatch, tmp_path, capsys):
    # Cada estilo com e sem fala, com a pressa da IA, e, num sem fala, a narração por cima da nossa música: o Claude vê
    # o que a pessoa vai receber, e o log diz onde o tempo foi. Nas sem narração, também o mesmo vídeo com a edição de
    # sempre, para o antes e o depois.
    import api_gemini
    import casos_robo
    import narracao_shopee_video as narracao
    pasta, videos_da_fonte, edicoes = tmp_path / "caso", [], []
    pasta.mkdir()
    for nome in ("fala1", "fala2", "mudo1", "comtexto", "mudo2"):
        (tmp_path / f"{nome}.mp4").write_bytes(b"video")
        videos_da_fonte.append((nome, str(tmp_path / f"{nome}.mp4"), "https://s.shopee.com.br/x", ""))

    def narrar(video, nome, destino, sorteada=False):
        assert sorteada == narracao.COM_A_VOZ
        open(destino, "wb").write(b"narrado")
        return narracao.COM_A_VOZ

    def editar(video, foto, destino, produto="", estilo="", tem_musica=False, anotar=None):
        assert api_gemini._pressa.get() is not None
        if anotar is not None:
            anotar["refazer"] = {"textos": {"momentos": [{"texto": "Acende no toque"}]}}
        edicoes.append((os.path.basename(video), estilo, tem_musica))
        ee.ULTIMO.update(porque="", segundos=21.4, na_ia=6.2, plano={"duracao": 9})
        open(destino, "wb").write(b"editado")
        return "", "com legendas, no estilo", ""

    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(pasta))
    monkeypatch.setattr(narracao, "_candidatos", lambda: videos_da_fonte)
    monkeypatch.setattr(narracao, "_produto", lambda link: ("Luminária", b"foto", link))
    monkeypatch.setattr(narracao, "sem_fala", lambda video: "fala" not in video)
    monkeypatch.setattr(narracao, "com_a_nossa_musica", lambda video: True)
    monkeypatch.setattr(narracao, "narrar_para_postar", narrar)
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda video, nome: {"video": video})
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(ee, "porque_nao_serve", lambda video, textos, duracao: (
        "o vídeo já tem texto próprio na tela" if "comtexto" in video else ""))
    monkeypatch.setattr(ee.videos, "duracao", lambda video: 12.0)
    monkeypatch.setattr(ee.subprocess, "run", lambda *a, **k: None)
    assert ee.fazer_as_amostras() == 0
    assert edicoes == [("fala1.mp4", ee.ZOEIRA, False), ("fala1.mp4", "", False), ("fala2.mp4", ee.DINAMICO, False),
                       ("fala2.mp4", "", False), ("mudo1.mp4", ee.DINAMICO, False), ("mudo1.mp4", "", False),
                       ("4_zoeira_sem_fala_narrado.mp4", ee.ZOEIRA, True)]
    assert sorted(os.listdir(pasta)) == [
        "1.json", "1_sem_estilo.mp4", "1_zoeira_com_fala.mp4", "2.json", "2_dinamico_com_fala.mp4", "2_sem_estilo.mp4",
        "3.json", "3_dinamico_sem_fala.mp4", "3_sem_estilo.mp4", "4.json", "4_zoeira_sem_fala.mp4"]
    log = capsys.readouterr().out
    assert "Vídeo 4 (12 s) não serve: o vídeo já tem texto próprio na tela" in log
    assert "Amostra 4: Zoeira, sem fala, com a narração, vídeo de 12 s" in log
    assert "(o estilo 21 s, 6 s da IA): no estilo; 0 pedido(s) à IA" in log and "Luminária" not in log
    assert "Amostras nos casos: 4 de 4" in log
    # Só as pedidas: a que muda, sem gastar o servidor com as outras.
    edicoes.clear()
    assert ee.fazer_as_amostras("dinamico-sem-fala") == 0
    assert edicoes == [("mudo1.mp4", ee.DINAMICO, False), ("mudo1.mp4", "", False)]
    assert "Amostras nos casos: 1 de 1" in capsys.readouterr().out
    # A da edição normal, só quando pedida, com o que o Claude precisa para refazê-la sem a IA, e pedida pelo nome, como no
    # sorteio do modo assistente.
    edicoes.clear()
    assert ee.fazer_as_amostras("normal-sem-fala") == 0
    assert edicoes == [("mudo1.mp4", ee.NORMAL, False)] and (pasta / "1_foto.jpg").read_bytes() == b"foto"
    assert (pasta / "1_fonte.mp4").exists() and "Acende no toque" in (pasta / "1.json").read_text(encoding="utf-8")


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


def test_o_texto_que_so_descreve_a_imagem_sai_do_dinamico():
    # O chinelo de 24/12/2026, com uma cor em cada corte: "Azul vivo muito lindo", "Mostra a sola inteira".
    def texto(inicio, frase, verbo):
        return {"inicio": inicio, "texto": frase, "verbo": verbo, "forte": "", "emoji": ""}
    vindos = [texto(0, "Dobra e não racha", "Dobra"), texto(3, "Azul vivo muito lindo", ""), texto(6, "Seca logo depois", "seca"),
              texto(9, "Cabe na mochila", "Cabe"), texto(12, "Verde militar bem fosco", "é"), texto(15, "Fica pronto pra praia", "Fica"),
              texto(17, "Mostra sola resistente", "Mostra"), texto(18.5, "Alivia qualquer cansaço", "Alivia")]
    certos = ee._textos_curtos(vindos, 20.0)
    assert [t["texto"] for t in certos] == ["Dobra e não racha", "Seca logo depois", "Cabe na mochila", "Fica pronto pra praia"]
    assert all("verbo" not in t for t in certos)
    # Com quase todos sem verbo, o vídeo não fica vazio: vão todos, como na resposta sem o campo.
    assert len(ee._textos_curtos([texto(t, "Verde militar bem fosco", "") for t in (0, 3, 6, 9, 12)], 20.0)) == 5
    assert len(ee._textos_curtos([{"inicio": t, "texto": "Verde bem fosco"} for t in (0, 3, 6)], 20.0)) == 3
    pedido = ee._pedido_sem_fala(ee.DINAMICO, "Chinelo", 20.0, 6)
    assert '"verbo"' in pedido and '"verbo"' not in ee._pedido_sem_fala(ee.ZOEIRA, "Chinelo", 20.0, 6)
    # O texto que fica sozinho depois de um descartado sai da tela, sem esperar o seguinte.
    blocos = ee._tempos_dos_textos(certos, 20.0)
    na_tela, _lugares = ee.textos_no_lugar(blocos, ee.DINAMICO, ee.LETRAS[ee.DINAMICO][0], {}, 20.0)
    assert na_tela[0]["fim"] <= ee.O_CURTO_FICA + 0.1


def test_o_texto_do_video_sem_fala_acompanha_a_imagem(monkeypatch):
    # Na amostra de 24/12/2026, "O preto combina com tudo" ficou na tela 2 s depois de o chinelo azul entrar.
    def texto(inicio, frase, **mais):
        return {"inicio": inicio, "texto": frase, "forte": "", "emoji": "", **mais}
    cortes = [2.87, 6.6, 11.4, 19.83]
    certos = ee._na_troca([texto(0.0, "Cansou de chinelo duro"), texto(3.0, "Olha essa maciez toda", fim=6.4),
                           texto(9.0, "O preto combina com tudo"), texto(19.6, "Dobra inteiro com facilidade", fim=19.9),
                           texto(23.0, "A tira macia no pé")], cortes)
    assert [(t["inicio"], t.get("fim")) for t in certos] == [
        (0.0, 2.87),                    # sem o fim da IA, acaba no corte
        (2.87, 6.4),                    # perto da troca, começa nela; o fim é o da IA
        (9.0, 11.4),
        (19.83, 21.65),                 # o fim que não dá tempo de ler espera a leitura
        (23.0, None)]                   # sem corte depois, fica como antes
    blocos = ee._tempos_dos_textos(certos, 38.9)
    na_tela, _lugares = ee.textos_no_lugar(blocos, ee.DINAMICO, ee.LETRAS[ee.DINAMICO][0], {}, 38.9)
    assert [t["fim"] for t in na_tela][2] == 11.4 and na_tela[-1]["fim"] <= 23.0 + ee.O_CURTO_FICA + 0.1
    # A IA recebe as trocas medidas; o vídeo sem nenhuma, ou o tremido que dá dezenas delas, vai sem a linha.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: cortes)
    linha = ee.pedido_das_trocas("v.mp4", 38.9, "Use esses segundos.")
    assert linha == "As trocas de cena do vídeo, medidas: 2.9, 6.6, 11.4, 19.8 s. Use esses segundos."
    assert linha in ee._pedido_sem_fala(ee.DINAMICO, "Chinelo", 38.9, 8, trocas=linha)
    for muitas in ([], [float(t) for t in range(ee.MAXIMO_DE_TROCAS + 1)]):
        monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: muitas)
        assert ee.pedido_das_trocas("v.mp4", 38.9, "Use esses segundos.") == ""
    # O fim que a IA deu entra com o texto; o que vem antes do começo, não.
    vindos = ee._textos_curtos([{"inicio": 1, "fim": 4.2, "texto": "Cabe na mochila"},
                                {"inicio": 6, "fim": 5, "texto": "Seca logo depois"}], 20.0)
    assert [t.get("fim") for t in vindos] == [4.2, None]


@pytest.fixture
def conferencia(monkeypatch):
    """
    A IA que escreve e a que confere os textos com a imagem: o que ela responde ("resposta"; "depois", à conferência dos textos
    dos momentos, que sem ela ficam como vieram), o que recebeu e o que foi ao registro.
    """
    from PIL import Image
    feito = SimpleNamespace(anotados=[], pedidos=[], resposta={}, depois=None, tempos=[])

    def responde(pedido, imagens):
        feito.pedidos.append((pedido, imagens))
        return json.dumps(feito.depois if feito.depois is not None and "historinhas" not in pedido else feito.resposta)
    monkeypatch.setattr(ee.registro_processos, "registrar", lambda robo, processo, resultado, detalhe="", ok=True, **_:
                        feito.anotados.append((processo, resultado, detalhe)))
    monkeypatch.setattr(videos, "quadros_dos_tempos",
                        lambda video, tempos: feito.tempos.append(tempos) or [Image.new("RGB", (240, 426)) for _ in tempos])
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", responde)
    return feito


def _dos_momentos(conferencia):
    """O que o registro diz de cada historinha escrita, sem a conferência que vem depois dela."""
    return [detalhe for processo, _resultado, detalhe in conferencia.anotados if processo == ee.PROCESSO_DOS_MOMENTOS]


def _curto(inicio, frase, **mais):
    return {"inicio": inicio, "texto": frase, "forte": "", "emoji": "", **mais}


def test_o_texto_que_a_imagem_nao_mostra_da_lugar_a_outro(conferencia):
    # Na amostra de 24/12/2026, "Dobra inteiro e volta" entrou 13 s antes de alguém dobrar o chinelo. A IA vê os quadros do
    # momento de cada texto, diz qual não bate e escreve outro; o que não serve sai, e a frase do começo não é conferida.
    curtos = [_curto(0.0, "Achei o meu chinelo"), _curto(3.0, "O preto combina", fim=6.0), _curto(6.0, "Dobra inteiro e volta"),
              _curto(12.0, "Pisa macio na calçada"), _curto(16.0, "Cabe na mochila")]
    # As respostas valem pelo número, em qualquer ordem, e a que falta deixa o texto como veio.
    conferencia.resposta = {"textos": [
        {"numero": 3, "na_imagem": "a sola de perto", "combina": False, "outro": "Alivia o cansaço"},
        {"numero": "2", "na_imagem": "a tira marrom", "combina": False, "outro": "A tira marrom é larga", "forte": "larga"},
        {"numero": 1, "na_imagem": "o chinelo preto", "combina": True}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 20.0, fixo=True)
    assert [(t["inicio"], t["texto"], t["forte"], t.get("fim")) for t in prontos] == [
        (0.0, "Achei o meu chinelo", "", None), (3.0, "O preto combina", "", 6.0),
        (6.0, "A tira marrom é larga", "larga", None), (16.0, "Cabe na mochila", "", None)]
    # Dois quadros de cada texto conferido, um logo que ele entra, no tempo em que ele fica na tela (o "Dobra", até O_CURTO_FICA, e
    # não até o seguinte).
    assert [round(t, 2) for t in conferencia.tempos[0]] == [3.3, 4.8, 6.45, 8.7, 12.4, 14.4, 16.4, 18.4]
    pedido, imagens = conferencia.pedidos[0]
    assert '1. "O preto combina"' in pedido and "Achei o meu chinelo" not in pedido and len(imagens) == 4
    assert conferencia.anotados == [(ee.PROCESSO_DA_IMAGEM, ee.COM_A_IMAGEM, "1 trocado(s) e 1 tirado(s) de 4")]


def test_a_piada_lida_ao_pe_da_letra_fica(conferencia):
    # O exemplo da mochila de 27/12/2026: a historinha engraçada, escrita com as imagens na mão, voltou da conferência como "Estojo
    # solto", "Estojo na lateral", "Muitas divisórias" e "Mochila completa".
    curtos = [_curto(0.0, "Levei a casa inteira pra aula"), _curto(3.0, "Coube até o que não precisava"),
              _curto(6.0, "A preta é a cara da rica"), _curto(9.0, "Pronta pra guerra diária")]
    resposta = {"textos": [
        {"numero": 1, "na_imagem": "mochila azul com o estojo", "combina": False, "outro": "Estojo solto"},
        {"numero": 2, "na_imagem": "o estojo aberto", "combina": False, "outro": "Muitas divisórias"},
        {"numero": 3, "na_imagem": "mochila azul de costas", "combina": False, "outro": "A azul é a cara da rica"},
        {"numero": 4, "na_imagem": "mochila azul de frente", "combina": True}]}
    conferencia.resposta, diario = resposta, []
    prontos = ee._que_a_imagem_mostra("v.mp4", "Mochila", curtos, 12.0, das_imagens=True, diario=diario)
    # O que diz outra cor continua trocado.
    assert [t["texto"] for t in prontos] == ["Levei a casa inteira pra aula", "Coube até o que não precisava", "A azul é a cara da rica",
                                             "Pronta pra guerra diária"]
    assert conferencia.anotados[-1] == (ee.PROCESSO_DA_IMAGEM, ee.AO_PE_DA_LETRA, "3 recusado(s), 1 trocado(s) e 0 tirado(s) de 4")
    assert diario[0] == [1, 0.0, 3.0, "mochila azul com o estojo", "Levei a casa inteira pra aula",
                         f"{ee.NA_CONFERENCIA}: não combina, Estojo solto"] and diario[3][5] == f"{ee.NA_CONFERENCIA}: combina"
    # A recusa de textos que a IA escreveu sem as imagens vale como antes.
    assert [t["texto"] for t in ee._que_a_imagem_mostra("v.mp4", "Mochila", curtos, 12.0)][:2] == ["Estojo solto", "Muitas divisórias"]
    for item in resposta["textos"][1:3]:
        item["combina"] = True
    assert ee._que_a_imagem_mostra("v.mp4", "Mochila", curtos, 12.0, das_imagens=True)[0]["texto"] == "Levei a casa inteira pra aula"
    assert "Levei a casa inteira pra aula" in ee.PROMPT_DA_IMAGEM and "nunca uma etiqueta" in ee.PROMPT_DA_IMAGEM


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_a_linha_recusada_fica_quando_o_texto_novo_so_descreve(conferencia, estilo):
    # Da mochila de 27/12/2026: "Minhas costas mereciam férias definitivas" virou "Mostra o estojo da mochila".
    curtos = [_curto(0.0, "Minhas costas mereciam férias"), _curto(3.0, "Cabe minha vida inteira"), _curto(6.0, "A preta eu levo já"),
              _curto(9.0, "Pronta pra faculdade"), _curto(12.0, "Virou meu xodó")]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "o estojo da mochila azul", "combina": False, "outro": "Mostra o estojo da mochila"},
        {"numero": 3, "na_imagem": "a mochila azul", "combina": False, "outro": "Mostra a mochila azul"}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Mochila", curtos, 15.0, das_imagens=True, estilo=estilo)
    # O que diz outra cor sai do mesmo jeito.
    assert [t["texto"] for t in prontos] == ["Minhas costas mereciam férias", "Cabe minha vida inteira", "Pronta pra faculdade",
                                             "Virou meu xodó"]
    assert conferencia.anotados[-1][2] == "0 trocado(s) e 1 tirado(s) de 5, 1 fica(m)"


@pytest.mark.parametrize("estilo", [ee.ZOEIRA, ee.DINAMICO])
def test_a_conferencia_nao_troca_a_historinha_por_uma_narracao(conferencia, estilo):
    # O kit de gloss refeito com a IA de verdade em 28/12/2026: três linhas boas viraram o que a mão faz na tela.
    ditos = (("Esse rosa fica muito delicado", "o gloss rosa volta ao suporte", "Guardo o gloss na caixinha"),
             ("O marrom serve para tudo", "a mão gira o gloss marrom", "Mostro o gloss marrom claro"),
             ("Abro um diferente todo dia", "a mão abre o gloss marrom", "Abro o frasco com cuidado"),
             ("Misturo os tons na pele", "duas faixas de gloss na mão", None), ("Acertei no presente", "a caixa do kit", None),
             ("Comprei logo dois", "a caixa fechada", None), ("São três opções de cores", "os três tubos", None))
    curtos = [_curto(3.0 * k, texto) for k, (texto, _vista, _outro) in enumerate(ditos)]
    conferencia.resposta = {"textos": [{"numero": k, "na_imagem": vista, "combina": outro is None, "outro": outro or ""}
                                       for k, (_texto, vista, outro) in enumerate(ditos, 1)]}
    prontos = [t["texto"] for t in ee._que_a_imagem_mostra("v.mp4", "Kit de gloss", curtos, 21.0, das_imagens=True, estilo=estilo)]
    # A que conta um gesto que a imagem não mostra continua saindo, e o texto novo que só narra a mão nunca entra no lugar.
    assert prontos[0] == ditos[0][0] and prontos[1] == ditos[1][0] and not {outro for *_resto, outro in ditos} & set(prontos)
    assert ("Abro um diferente todo dia" in prontos) is (estilo == ee.ZOEIRA)


def test_a_cor_que_a_ia_viu_vale_mais_que_o_veredito_dela(conferencia):
    # A amostra das 15h11 de 24/12/2026: "O chinelo branco estiloso" em cima do chinelo preto, com a conferência ligada.
    curtos = [_curto(0.0, "Passos leves todo dia"), _curto(3.0, "O branco combina com tudo"), _curto(6.0, "O marrom é um charme"),
              _curto(9.0, "Esse azul eu quero"), _curto(12.0, "O cinza vai com jeans")]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "chinelo branco", "combina": True},
        {"numero": 2, "na_imagem": "chinelo preto com azul", "combina": True, "outro": "O preto combina com tudo", "forte": "preto"},
        {"numero": 3, "na_imagem": "chinelo caramelo", "combina": True},
        {"numero": 4, "na_imagem": "chinelo verde", "combina": False, "outro": "O chinelo verde estiloso"},
        {"numero": 5, "na_imagem": "chinelo verde", "combina": False, "outro": "O preto combina com tudo"}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 15.0)
    # O elogio que cabe em qualquer produto, o repetido e o de outra cor não entram.
    assert [t["texto"] for t in prontos] == ["Passos leves todo dia", "O preto combina com tudo", "O marrom é um charme"]
    for texto, na_imagem, outra in [("O branco", "tênis cinza claro", False), ("O preto", "bolsa azul-marinho", True),
                                    ("Creme sem peso", "pote rosa", False), ("Leve e macio", "chinelo preto", False),
                                    ("A versão preta", "", False)]:
        assert ee._outra_cor(texto, na_imagem) is outra


def test_o_comodo_que_a_ia_viu_vale_mais_que_o_veredito_dela(conferencia):
    # A cortina de 26/12/2026: "Quarto de hotel moderno" em cima da sala de jantar, com a conferência ligada.
    curtos = [_curto(0.0, "Parece suíte de hotel caro"), _curto(3.0, "Café da manhã na suíte"), _curto(6.0, "Quarto de hotel moderno"),
              _curto(9.0, "A sala ganhou outra cara")]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "cortina branca na sala de jantar", "combina": True},
        {"numero": 2, "na_imagem": "a mesa da sala de jantar", "combina": True, "outro": "Café da manhã na sala nova", "forte": "sala"},
        {"numero": 3, "na_imagem": "sala de jantar com a cortina", "combina": True, "outro": "O quarto ficou chique"},
        {"numero": 4, "na_imagem": "sala com cozinha aberta", "combina": True}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Cortina", curtos, 12.0)
    # A comparação fica; o cômodo errado dá lugar ao certo, e o que troca um erro por outro sai.
    assert [t["texto"] for t in prontos] == ["Parece suíte de hotel caro", "Café da manhã na sala nova", "A sala ganhou outra cara"]
    for texto, na_imagem, outro in [("O quarto fica escuro", "sala de jantar acesa", True), ("Meu quarto novo", "cama no quarto", False),
                                    ("Cabe na cozinha", "pia de cozinha e sala", False), ("Meu quarto novo", "cortina bege", False),
                                    ("Leve pra varanda", "banheiro branco", True), ("Tem cara de sala de hotel", "quarto de casal", False)]:
        assert ee._outro_comodo(texto, na_imagem) is outro, texto
    assert ee._porque_o_texto_sai("O quarto ficou outro", "ficou", "sala de jantar", ee.DINAMICO, []) == ee.DE_OUTRO_COMODO


def test_o_texto_que_diz_no_corpo_precisa_do_produto_no_corpo(conferencia):
    # O relógio de 27/12/2026: "Testei a pulseira no meu pulso" com ele ainda na mão, e a conferência da IA deixou passar.
    curtos = [_curto(0.0, "Abri a caixa hoje cedo"), _curto(3.0, "Testei a pulseira no meu pulso"), _curto(6.0, "Coube certinho no braço"),
              _curto(9.0, "Ficou leve no pulso")]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "a caixa preta fechada", "combina": True},
        {"numero": 2, "na_imagem": "a mão segura o relógio pela pulseira preta", "combina": True, "outro": "A pulseira dobra fácil",
         "forte": "dobra"},
        {"numero": 3, "na_imagem": "o relógio na mão, de lado", "combina": True, "outro": "Coube no meu braço"},
        {"numero": 4, "na_imagem": "o relógio preto no pulso de uma mulher", "combina": True}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Relógio Inteligente", curtos, 12.0)
    assert [t["texto"] for t in prontos] == ["Abri a caixa hoje cedo", "A pulseira dobra fácil", "Ficou leve no pulso"]
    for texto, na_imagem, fora in [("Ficou lindo no pé", "o chinelo na mão", True), ("Ficou lindo no pé", "a pessoa calça o chinelo", False),
                                   ("Vesti no corpo", "mulher com o vestido azul", False), ("Pus no pescoço", "", False),
                                   ("Um tapete no pé da cama", "o tapete no quarto", False),
                                   ("Cabe na palma da mão", "a mão segura", False), ("Caiu bem no corpo", "o vestido no cabide", True),
                                   ("Achei bem leve no braço", "a mulher segura o relógio pela pulseira", True),
                                   ("Achei leve no pé", "o chinelo no piso de madeira", True),
                                   ("Firme na cabeça", "a pessoa de capacete", False)]:
        assert ee._fora_do_corpo(texto, na_imagem) is fora, texto
    assert ee._porque_o_texto_sai("Testei no meu pulso", "testei", "a mão segura o relógio", ee.DINAMICO, []) == ee.FORA_DO_CORPO
    assert "no pulso" in ee.PROMPT_DA_IMAGEM and "no meu pulso" in ee.PROMPT_DOS_MOMENTOS


def test_sem_a_resposta_da_ia_os_textos_ficam_e_os_errados_nao_voltam(conferencia, monkeypatch):
    curtos = [_curto(0.0, "Pisa macio na calçada"), _curto(4.0, "Dobra inteiro e volta"), _curto(8.0, "Cabe na mochila")]
    for resposta in ({}, {"textos": "x"}, {"textos": [{"combina": False}]}, {"textos": [{"numero": 9, "combina": False}]}):
        conferencia.resposta = resposta
        assert ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 12.0) == curtos
        assert conferencia.anotados[-1] == (ee.PROCESSO_DA_IMAGEM, ee.SEM_A_CONFERENCIA, "sem a resposta da IA")
    # Sobrando menos de dois, nenhum vai para a tela: o robô usa os textos que ele já tem.
    conferencia.resposta = {"textos": [{"numero": n, "combina": n == 1} for n in (1, 2, 3)]}
    assert ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 12.0) == []
    monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos: [])
    assert ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 12.0) == curtos
    assert conferencia.anotados[-1] == (ee.PROCESSO_DA_IMAGEM, ee.SEM_A_CONFERENCIA, "sem os quadros")


def _momento(numero, vista, texto, verbo="", **mais):
    return {"numero": numero, "na_imagem": vista, "texto": texto, "verbo": verbo, "forte": "", "emoji": "", **mais}


def _resposta(*versoes):
    """
    A resposta da IA ao PROMPT_DOS_MOMENTOS: o que ela viu em cada imagem (igual nos três instantes, ou um de cada vez, numa tupla)
    e as versões da historinha, listas de _momento.
    """
    vistas = {linha["numero"]: linha["na_imagem"] for versao in versoes for linha in versao}
    vistas = {numero: (vista, "igual", "igual") if isinstance(vista, str) else vista for numero, vista in vistas.items()}
    return {"imagens": [{"numero": numero, **dict(zip("abc", vista))} for numero, vista in vistas.items()], "historinhas": [
        {"ideia": "...", "textos": [{k: v for k, v in linha.items() if k != "na_imagem"} for linha in versao]} for versao in versoes]}


def test_o_video_e_partido_nos_momentos_dele(monkeypatch):
    # O chinelo de 24/12/2026: uma cor em cada cena, uma passagem de 0,6 s e a cena comprida no fim.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [2.87, 6.6, 8.9, 11.4, 12.0, 16.0])
    momentos = ee.momentos_do_video("v.mp4", 24.0, ee.DINAMICO)
    assert momentos == [(0.0, 2.87), (2.87, 6.6), (6.6, 8.9), (8.9, 11.4), (12.0, 16.0), (16.0, 20.0), (20.0, 24.0)]
    # Com a frase abrindo o vídeo, o 1º momento começa depois dela, e o que sobra curto fica sem texto.
    assert ee.momentos_do_video("v.mp4", 24.0, ee.DINAMICO, ee.A_FRASE_ABRE)[0] == (2.87, 6.6)
    # O tempo da chamada vermelha fica sem texto: a historinha é contada antes e depois dela.
    com_ela = ee.momentos_do_video("v.mp4", 24.0, ee.DINAMICO, chamada=(16.05, 19.55))
    assert com_ela == [(0.0, 2.87), (2.87, 6.6), (6.6, 8.9), (8.9, 11.4), (12.0, 16.0), (19.55, 21.77), (21.77, 24.0)]
    # Nunca mais que MAXIMO_DE_MOMENTOS: os da cena única ficam mais compridos, e, no clipe, só os maiores.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [])
    momentos = ee.momentos_do_video("v.mp4", 60.0, ee.ZOEIRA)
    assert len(momentos) <= ee.MAXIMO_DE_MOMENTOS and momentos[0][0] == 0.0 and momentos[-1][1] == 60.0
    assert ee.momentos_do_video("v.mp4", 9.0, ee.DINAMICO, 0.5, (6.05, 9.05)) == [(0.5, 3.27), (3.27, 6.05)]
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [t * 1.5 for t in range(1, 20)])
    momentos = ee.momentos_do_video("v.mp4", 30.0, ee.DINAMICO)
    assert len(momentos) == ee.MAXIMO_DE_MOMENTOS and momentos == sorted(momentos)
    assert ee._pedido_das_rapidas("v.mp4", momentos, 30.0) == ""


def test_as_cenas_rapidas_seguidas_viram_um_momento_so(monkeypatch):
    # Os shorts de 23/12/2026: uma estampa por segundo. A linha vale para todas as que passam enquanto ela está na tela.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [1.8, 2.2, 2.7, 3.2, 4.13, 4.67, 6.83, 7.77, 8.67, 9.77, 10.63,
                                                                          11.4])
    momentos = ee.momentos_do_video("v.mp4", 12.1, ee.DINAMICO)
    assert momentos == [(0.0, 1.8), (1.8, 4.67), (4.67, 6.83), (6.83, 10.63), (10.63, 12.1)]
    assert "de número 2, 4, 5," in ee._pedido_das_rapidas("v.mp4", momentos, 12.1)
    # Na Zoeira, o momento é mais curto; a cena curtinha que sobra sozinha fica sem texto.
    assert ee.momentos_do_video("v.mp4", 12.1, ee.ZOEIRA)[:3] == [(0.0, 1.8), (1.8, 4.67), (4.67, 6.83)]
    # Também com a chamada vermelha no meio: as de antes dela seguem juntas, e as de depois também (a amostra de 27/12/2026, 6h40,
    # ficou com dois textos em 16 s).
    assert ee.momentos_do_video("v.mp4", 12.1, ee.DINAMICO, chamada=(7.0, 8.0)) == [
        (0.0, 1.8), (1.8, 4.67), (4.67, 6.83), (8.0, 11.4)]
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 3.8])
    assert ee.momentos_do_video("v.mp4", 6.0, ee.DINAMICO) == [(0.0, 3.0), (3.8, 6.0)]


def test_a_troca_de_cena_vale_pelo_comeco_da_cena_nova(monkeypatch):
    monkeypatch.setattr(ee.videos, "trocas_de_cena", lambda v, limiar: [(0.07, 0.07), (2.87, 2.93), (22.27, 22.8), (38.8, 38.87)])
    assert ee.cortes_do_video("v.mp4", 38.9) == [2.93, 22.8]


def test_o_texto_sai_da_imagem_do_momento_dele(conferencia, monkeypatch):
    # A amostra das 15h43 de 24/12/2026: "A sola mostra detalhes", com a palmilha na tela, e "A cor firme não sai".
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [float(t) for t in range(3, 30, 3)])
    conferencia.resposta = _resposta([
        _momento(1, "chinelo branco de cima", "Esse eu calço em pé", "calço", forte="calço"),
        _momento(2, "chinelo preto com azul", "O branco vai com tudo", "vai"),
        _momento(3, "chinelo caramelo", "O caramelo pede uma calça jeans", "pede", emoji="fogo"),
        _momento(4, "chinelo azul", "A cor firme não sai", "sai"),
        _momento(5, "a palmilha marrom", "A sola mostra detalhes", "mostra"),
        _momento(6, "chinelo verde", "Verde bem fosco", ""),
        _momento(7, "a mão dobra o chinelo", "Dobra inteiro na mão", "Dobra"),
        _momento(8, "a mão dobra o chinelo", "O chinelo dobra inteiro", "dobra"),
        _momento(9, "o par inteiro", "", ""),
        _momento(10, "o chinelo no pé", "Calçar sem abaixar", "Calçar")])
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Chinelo", 30.0, "Cansou de amarrar o tênis?", True, diario=diario)
    assert [(t["inicio"], t["fim"], t["texto"]) for t in textos] == [
        (0.5, 3.0, "Esse eu calço em pé"), (6.0, 9.0, "O caramelo pede uma calça jeans"), (18.0, 21.0, "Dobra inteiro na mão")]
    assert [linha[-1] for linha in diario] == ["", ee.DE_OUTRA_COR, "", ee.NAO_SERVE, ee.DESCREVE, ee.DESCREVE, "",
                                               ee.REPETE_A_IDEIA, ee.SEM_O_QUE_DIZER, ee.VERBO_SOLTO]
    pedido, imagens = conferencia.pedidos[0]
    assert len(imagens) == 10 and '"Cansou de amarrar o tênis?"' in pedido and "historinhas" in pedido
    assert conferencia.anotados[0] == (ee.PROCESSO_DOS_MOMENTOS, ee.DINAMICO,
                                       "3 texto(s) em 10 momento(s), da versão 1 de 1; 1 de outra cor, 1 não serve, 1 repete, "
                                       "1 sem o que dizer, 2 só descreve, 1 verbo solto")


def test_a_linha_so_entra_quando_a_imagem_ja_mostra_o_que_ela_diz(conferencia, monkeypatch):
    # O porta-joias de 25/12/2026: "Coloquei as correntes nos ganchinhos" ficou 3 s na tela com a caixa ainda vazia.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [4.0, 8.0, 12.0, 14.0])
    conferencia.resposta = _resposta([
        _momento(1, ("a caixa fechada", "a mão abre a caixa", "igual"), "Agora cabe tudo num lugar só", "cabe", desde="A"),
        _momento(2, ("a caixa vazia", "as correntes nos ganchos", "igual"), "Pendurei as três correntes ali", "Pendurei", desde="B"),
        _momento(3, ("os anéis", "igual", "a caixa na bolsa"), "Ela vai comigo na bolsa", "vai", desde="C"),
        _momento(4, ("a caixa rosa", "igual", "a caixa verde"), "Essa minha irmã já pediu", "pediu", desde="b"),
        _momento(5, ("a caixa rosa", "a caixa verde", "igual"), "A verde eu dei pra minha mãe", "dei", desde="A")])
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Porta-joias", 18.0, "Cansei de perder brinco", True, diario=diario)
    assert [(t["inicio"], t["fim"], t["texto"]) for t in textos] == [
        (0.5, 4.0, "Agora cabe tudo num lugar só"), (5.8, 8.0, "Pendurei as três correntes ali"),
        # O que só aparece no fim do momento, ou no meio de um curto, não entra adiantado: segue enquanto a cena seguinte passa, até o
        # texto dela.
        (11.28, 12.9, "Ela vai comigo na bolsa"), (12.9, 15.8, "Essa minha irmã já pediu"),
        # O texto que diz a cor espera a cor, mesmo com a IA dizendo que ela já está à vista.
        (15.8, 18.0, "A verde eu dei pra minha mãe")]
    assert [linha[-1] for linha in diario] == [""] * 5
    assert diario[1][3] == "A: a caixa vazia; B: as correntes nos ganchos; C: as correntes nos ganchos"
    assert _dos_momentos(conferencia)[0].endswith("; 4 espera(m) a imagem, 2 segue(m) na cena seguinte")
    # Os três instantes de cada momento, com a letra de cada um em cima do quadro.
    assert [round(t, 2) for t in conferencia.tempos[0][:6]] == [0.78, 2.08, 3.37, 4.32, 5.8, 7.28]
    pedido, imagens = conferencia.pedidos[0]
    assert '"desde"' in pedido and "A, B e C" in pedido and len(imagens) == 5


def test_a_linha_que_aparece_tarde_so_segue_quando_a_cena_seguinte_deixa(conferencia, monkeypatch):
    # A mochila de 27/12/2026: "Até o pompom veio junto" saía por só dar 0,4 s de leitura, e o vídeo ficava 4 s sem nada escrito.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [2.0, 4.0, 6.0, 8.0, 10.0])

    def textos(quinta="Achei mais um bolso", cor="mochila azul", chamada=None):
        conferencia.resposta = _resposta([
            _momento(1, "o estojo", "Tem bolsinho pra tudo", "tem"),
            _momento(2, ("mochila azul", "igual", "o pompom rosa"), "Até o pompom veio junto", "veio", desde="C"),
            _momento(3, (cor, "igual", "igual"), "", ""),
            _momento(4, ("a alça", "igual", "a etiqueta"), "Até etiqueta ela tem", "tem", desde="C"),
            _momento(5, "o bolso lateral", quinta, "achei")])
        diario = []
        prontos = ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 10.0, na_cena=True, frase="Chega de bolsa rasgada", diario=diario,
                                         chamada=chamada)
        return [(t["inicio"], t["fim"], t["texto"]) for t in prontos], diario
    # O pompom fica enquanto a cena sem texto passa; a etiqueta, com a cena seguinte já com o texto dela desde o começo, não.
    achados, diario = textos()
    assert achados == [(0.5, 2.0, "Tem bolsinho pra tudo"), (3.64, 6.0, "Até o pompom veio junto"), (8.0, 10.0, "Achei mais um bolso")]
    assert [linha[-1] for linha in diario[:5]] == ["", "", ee.SEM_O_QUE_DIZER, ee.APARECE_TARDE, ""]
    # Com a cena seguinte também sem texto, a etiqueta segue, até MOMENTO_LONGO.
    assert (7.64, 10.0, "Até etiqueta ela tem") in textos(quinta="")[0]
    # A chamada vermelha no meio não deixa.
    assert "Até o pompom veio junto" not in [texto for _de, _ate, texto in textos(chamada=(4.0, 4.6))[0]]


def test_o_que_nenhum_instante_mostra_nao_vai_para_a_tela(conferencia, monkeypatch):
    # O mesmo porta-joias: nos três instantes a caixa estava vazia, e a IA falou das correntes que só entram na cena seguinte. A que
    # ela mesma diz que não aparece sai, e a que passa é olhada de novo, já com a imagem de quando ela está na tela.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [4.0, 8.0])
    conferencia.resposta = _resposta([
        _momento(1, "a caixa fechada", "Essa vai comigo na bolsa", "vai"),
        _momento(2, "a caixa vazia", "Coloquei as correntes nela", "Coloquei"),
        _momento(3, "as correntes nos ganchos", "Agora acho tudo de primeira", "acho", desde="")])
    conferencia.depois = {"textos": [
        {"numero": 1, "na_imagem": "a caixa fechada", "combina": True},
        {"numero": 2, "na_imagem": "a caixa vazia", "combina": False, "outro": "Tem lugar pra cada anel", "forte": "lugar"}]}
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Porta-joias", 12.0, diario=diario)
    assert [(t["inicio"], t["texto"]) for t in textos] == [(0.0, "Essa vai comigo na bolsa"), (4.0, "Tem lugar pra cada anel")]
    # O diário das amostras traz as linhas da historinha e, depois, o que a conferência disse de cada texto.
    assert [linha[-1] for linha in diario] == ["", "", ee.NAO_APARECE, f"{ee.NA_CONFERENCIA}: combina",
                                               f"{ee.NA_CONFERENCIA}: não combina, Tem lugar pra cada anel"]
    assert conferencia.anotados[-1] == (ee.PROCESSO_DA_IMAGEM, ee.COM_A_IMAGEM, "1 trocado(s) e 0 tirado(s) de 2")
    # A frase que abre o vídeo já foi escolhida e não passa pela conferência.
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Porta-joias", 12.0, "Cansei de perder brinco")
    assert textos[0]["texto"] == "Cansei de perder brinco" and '"Cansei de perder brinco"' not in conferencia.pedidos[-1][0]


def test_a_edicao_normal_leva_a_historinha_sem_a_frase_do_comeco(conferencia, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0])
    revisados = []
    monkeypatch.setattr(ee, "_revisados", lambda curtos: revisados.append(len(curtos)) or curtos)
    conferencia.resposta = _resposta([_momento(1, "a caixa", "Chegou tudo na mesma caixa", "Chegou", forte="caixa"),
                                      _momento(2, "o frasco", "Esse eu passo antes", "passo"),
                                      _momento(3, "o kit", "Hoje eu nem saio do box", "saio")])
    textos = {"gancho": "Meu cabelo pediu socorro", "marcas": []}
    # Com a frase na cena de antes do vídeo, os textos começam logo; sem ela, depois da frase, que a edição já põe.
    assert ee.textos_da_normal("v.mp4", "Kit de cabelo", 12.0, textos, True) == [
        {"inicio": 0.5, "fim": 3.0, "texto": "Chegou tudo na mesma caixa", "forte": "caixa"},
        {"inicio": 3.0, "fim": 6.0, "texto": "Esse eu passo antes", "forte": ""},
        {"inicio": 6.0, "fim": 9.0, "texto": "Hoje eu nem saio do box", "forte": ""}]
    sem_a_cena = ee.textos_da_normal("v.mp4", "Kit de cabelo", 12.0, textos, False)
    assert sem_a_cena[0]["texto"] == "Chegou tudo na mesma caixa" and sem_a_cena[0]["inicio"] >= ee.A_FRASE_ABRE
    assert revisados == [3, 3] and conferencia.anotados[0][:2] == (ee.PROCESSO_DOS_MOMENTOS, ee.NORMAL)
    # Sem a resposta da IA, nenhum, e a edição fica com a vantagem.
    conferencia.resposta = {}
    assert ee.textos_da_normal("v.mp4", "Kit de cabelo", 12.0, textos, True) == []


def test_a_historinha_do_pedido_nao_vira_texto_do_video(conferencia, monkeypatch):
    # A IA copia o exemplo que recebe: "Dobra inteiro e volta" era um deles e saiu no vídeo do chinelo.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0])
    for estilo in (ee.ZOEIRA, ee.DINAMICO):
        exemplos = [texto for historinha in ee.EXEMPLO_DOS_MOMENTOS[estilo] for _vista, texto in historinha]
        assert all(len(texto) <= ee.LIMITE_DO_TEXTO_CURTO and not ee.promessas.promessa(texto) for texto in exemplos)
        conferencia.resposta = _resposta([_momento(1, "a bolsa", exemplos[1], "tem"), _momento(2, "a alça", "Cabe até o casaco", "Cabe"),
                                          _momento(3, "a bolsa", "Vai comigo pra todo lado", "Vai")])
        diario = []
        textos = ee.textos_dos_momentos("v.mp4", estilo, "Bolsa", 9.0, diario=diario)
        assert [t["texto"] for t in textos] == ["Cabe até o casaco", "Vai comigo pra todo lado"] and diario[0][-1] == ee.E_O_EXEMPLO
        assert exemplos[0] in [pedido for pedido, _imagens in conferencia.pedidos if "historinhas" in pedido][-1]


def test_das_duas_historinhas_fica_a_que_soa_como_gente_contando(conferencia, monkeypatch):
    # A amostra das 16h41 de 24/12/2026: com uma só, o Dinâmico do kit de cabelo saiu "A tampa abre fácil", "O borrifador espalha
    # bem" e "O kit completo resolve".
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0])
    etiquetas = [_momento("IMAGEM 1", "a caixa", "A tampa abre fácil", "abre"),
                 _momento("IMAGEM 2", "o frasco", "Veio um de brinde", "Veio"),
                 _momento("IMAGEM 3", "o shampoo", "Esse já mora no meu box", "mora"),
                 _momento("IMAGEM 4", "o kit", "O kit completo resolve", "resolve")]
    contada = [_momento(1, "a caixa", "Chegou tudo na mesma caixa", "Chegou", forte="caixa"),
               _momento(2, "o frasco", "Esse eu passo antes", "passo"), _momento(3, "o shampoo", "A qualidade surpreende", "surpreende"),
               _momento(4, "o kit", "Hoje eu nem saio do box", "saio")]
    conferencia.resposta = _resposta(etiquetas, contada)
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Kit de cabelo", 12.0, diario=diario)
    assert [(t["inicio"], t["texto"]) for t in textos] == [
        (0.0, "Chegou tudo na mesma caixa"), (3.0, "Esse eu passo antes"), (9.0, "Hoje eu nem saio do box")]
    assert textos[0]["forte"] == "caixa"
    assert [linha[-1] for linha in diario] == [f"{ee.OUTRA_VERSAO}: {porque}" for porque in (
        ee.E_ETIQUETA, ee.NAO_SERVE, ee.SERVIA, ee.E_ETIQUETA)] + ["", "", ee.E_ELOGIO, ""]
    assert _dos_momentos(conferencia)[-1] == "3 texto(s) em 4 momento(s), da versão 2 de 2; 1 elogio vazio"
    # Na resposta com um erro de escrita no meio, as linhas que se leem ainda valem.
    inteira = json.dumps(_resposta(contada, etiquetas), ensure_ascii=False)
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pedido, imagens: inteira.replace("Chegou tudo", 'Chegou "tudo"', 1))
    assert [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Kit de cabelo", 12.0)] == [
        "Esse eu passo antes", "Hoje eu nem saio do box"]


def test_o_texto_curto_da_tempo_de_ler_antes_de_sair(conferencia, monkeypatch):
    # O kit de gloss de 27/12/2026: "Esse marrom chegou cheio de MARRA" num momento de 1,4 s, antes da chamada vermelha, e a última
    # palavra apareceu e sumiu em 0,15 s.
    frase = "Esse marrom chegou cheio de marra"
    assert ee._comprido(frase, 1.4) and not ee._comprido(frase, 1.7) and not ee._comprido("O marrom chegou com marra", 1.4)
    assert [ee.letras_no_tempo(tempo) for tempo in (1.2, 1.4, 1.7, 2.1, 2.2, 5.0)] == [24, 28, 34, 34, 42, 42]
    # As palavras entram mais juntas no texto que sai cedo, também quando o seguinte só vem bem depois.
    for texto, sai in (("O marrom chegou com marra", 29.98), ("O marrom chegou com marra", 32.0)):
        bloco = ee._tempos_dos_textos([{"inicio": 28.58, "fim": sai, "texto": texto, "forte": "marra", "emoji": ""},
                                       {"inicio": 33.53, "texto": "Ficou comigo", "forte": "", "emoji": ""}], 36.2)[0]
        assert sai - bloco[-1]["t"] >= 0.6 and round(bloco[1]["t"] - bloco[0]["t"], 2) <= 0.24
    # O que a chamada cortaria sem tempo de ler fica de fora; o que ainda dá para ler sai antes dela.
    curtos = [{"inicio": 10.0, "fim": 14.0, "texto": texto, "forte": "", "emoji": ""} for texto in (frase, "O marrom chegou com marra")]
    assert [t["texto"] for t in ee._fora_da_chamada(curtos, (11.4, 15.0), 20.0)] == ["O marrom chegou com marra"]
    # A IA recebe quantas letras cabem no tempo de cada linha, para encurtar.
    pedidos = []
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 4.4])
    conferencia.resposta = _resposta([_momento(1, "a caixa", "Jurei que era só um presente", "Jurei"),
                                      _momento(2, "o marrom", frase, "chegou", forte="marra"),
                                      _momento(3, "o rosa", "O rosa quase roubou a cena de todos", "roubou", forte="cena")])
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: pedidos.append(pedido) or json.dumps(
        {"1": {"texto": "O marrom veio com marra", "verbo": "veio"},
         "2": {"texto": "O rosa quase roubou a cena toda", "verbo": "roubou"}}))
    textos = ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Kit de gloss", 5.9)
    # O do rosa voltou com 31 letras para 1,5 s: ainda não dá para ler.
    assert [t["texto"] for t in textos] == ["Jurei que era só um presente", "O marrom veio com marra"]
    assert len(pedidos) == 1 and f"1. {frase} (até 28 letras)" in pedidos[0] and "de todos (até 30 letras)" in pedidos[0]


def test_o_texto_trocado_pela_imagem_tambem_da_tempo_de_ler(conferencia):
    curtos = [_curto(0.0, "O preto combina com tudo", fim=3.0), _curto(3.0, "O azul na mão", fim=4.4), _curto(6.0, "Esse já é meu", fim=9.0)]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "azul", "combina": False, "outro": "O azul combina com quase tudo", "forte": "azul"},
        {"numero": 2, "na_imagem": "rosa", "combina": False, "outro": "O rosa combina com tudo que é meu", "forte": "rosa"},
        {"numero": 3, "na_imagem": "rosa", "combina": True}]}
    prontos = ee._que_a_imagem_mostra("v.mp4", "Chinelo", curtos, 12.0)
    # O 2º fica 1,4 s na tela: a troca de 33 letras não daria para ler, e ele sai.
    assert [t["texto"] for t in prontos] == ["O azul combina com quase tudo", "Esse já é meu"]
    pedido, _imagens = conferencia.pedidos[-1]
    assert '2. "O azul na mão" (até 28 letras)' in pedido and '3. "Esse já é meu" (até 34 letras)' in pedido


def test_o_que_so_narra_a_mao_perde_para_a_outra_historinha(conferencia, monkeypatch):
    # A mochila de um exemplo de 27/12/2026: "Encaixou o estojo", "Fechou o zíper", "Abriu tudo" e "Tirou o estojo" ganharam da outra
    # historinha, que tinha uma linha a menos.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0])
    narra = [_momento(1, "a mão com o estojo", "Encaixou o estojo", "Encaixou"), _momento(2, "o zíper", "Fechou o zíper", "Fechou"),
             _momento(3, "o estojo aberto", "Abriu tudo", "Abriu"), _momento(4, "a mochila", "Essa já é minha", "é")]
    conta = [_momento(1, "a mão com o estojo", "Já veio até com estojo", "veio"), _momento(2, "o zíper", "", ""),
             _momento(3, "o estojo aberto", "Cabe a vida inteira", "Cabe"), _momento(4, "a mochila", "Agora só falta estudar", "falta")]
    conferencia.resposta = _resposta(narra, conta)
    diario = []
    for estilo in (ee.ZOEIRA, ee.DINAMICO):
        textos = ee.textos_dos_momentos("v.mp4", estilo, "Mochila", 12.0, diario=diario)
        assert [t["texto"] for t in textos] == ["Já veio até com estojo", "Cabe a vida inteira", "Agora só falta estudar"], estilo
    assert [linha[-1] for linha in diario[:4]] == [f"{ee.OUTRA_VERSAO}: {porque}" for porque in (ee.SO_NARRA,) * 3 + (ee.SERVIA,)]
    # Sozinha, sem outra historinha, ela volta para o vídeo não ficar vazio, como a etiqueta.
    conferencia.resposta = _resposta(narra)
    assert [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 12.0)] == [
        "Encaixou o estojo", "Essa já é minha"]
    for texto in ("Peguei a garrafa", "Abri a caixa", "Puxou o zíper rosa", "Fechou o bolso da frente", "Pôs a tampa", "Tocou na pulseira"):
        assert ee.NARRA_A_MAO.match(texto), texto
    for texto in ("Apertou, saiu", "Fechou o look", "Encaixou na pia", "Abriu a caixa e me apaixonei", "Coube a garrafinha",
                  "Troquei o fundo do visor", "Virou meu xodó", "Colocou, ligou, pronto"):
        assert not ee.NARRA_A_MAO.match(texto), texto


def test_as_duas_historinhas_que_so_narram_a_mao_sao_trocadas(conferencia, monkeypatch):
    # A mesma mochila, refeita às 12h40: "Encaixei o estojo no bolso", "Fechei tudo bem certinho", "Tirei ele para ver melhor", "Olhei as
    # alças bem firmes", e a outra historinha era igual.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0, 12.0])
    narra = [_momento(1, "a mão encaixa o estojo na mochila", "Encaixei o estojo no bolso", "Encaixei"),
             _momento(2, "o forro de bolinhas", "Abri e adorei o forro", "adorei"),
             _momento(3, "a mão tira o estojo", "Tirei ele para ver melhor", "Tirei"),
             _momento(4, "a mão na alça", "Olhei as alças bem firmes", "Olhei"),
             _momento(5, "a mochila de frente", "Essa mora comigo", "mora")]
    igual = [_momento(1, "a mão encaixa o estojo na mochila", "Guardei o estojo no lugar", "Guardei"),
             _momento(2, "o forro de bolinhas", "Passei o zíper com cuidado", "Passei"),
             _momento(3, "a mão tira o estojo", "Retirei ele com facilidade", "Retirei"),
             _momento(4, "a mão na alça", "Conferi as alças acolchoadas", "Conferi"),
             _momento(5, "a mochila de frente", "Virei a mochila para trás", "Virei")]
    conferencia.resposta = _resposta(narra, igual)
    pedidos = []
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: pedidos.append(pedido) or json.dumps(
        {"1": {"texto": "Meu estojo ganhou garagem", "verbo": "ganhou", "forte": "garagem"},
         "2": {"texto": "Coloquei ele de volta", "verbo": "Coloquei", "forte": "volta"},
         "3": {"texto": "A alça abraça meu ombro", "verbo": "abraça", "forte": "abraço"}}))
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 15.0, diario=diario)
    assert [t["texto"] for t in textos] == ["Meu estojo ganhou garagem", "Abri e adorei o forro", "Coloquei ele de volta",
                                            "A alça abraça meu ombro", "Essa mora comigo"]
    assert [t["forte"] for t in textos][0::3] == ["garagem", "abraça"]
    assert len(pedidos) == 1 and "1. Encaixei o estojo no bolso (na cena: a mão encaixa o estojo na mochila; até" in pedidos[0]
    assert "Abri e adorei" not in pedidos[0].split("Assim, em outros")[0] and ee._O_QUE_O_TEXTO_DIZ[ee.ZOEIRA] in pedidos[0]
    assert _dos_momentos(conferencia)[-1].endswith("3 que não contava(m) nada, trocada(s)")
    # Sem a resposta, uma delas volta, até metade dos momentos ter texto: vídeo quase sem nada escrito perde mais.
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: "")
    assert len(ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 15.0)) == 3
    # Uma linha ou duas assim são de quem conta.
    conferencia.resposta = _resposta([dict(momento) for momento in narra[:3]] + [
        _momento(4, "a mão na alça", "A alça abraça meu ombro", "abraça"), narra[4]])
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: pytest.fail("não precisava perguntar"))
    assert "Tirei ele para ver melhor" in [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 15.0)]


def test_a_etiqueta_sem_verbo():
    for texto in ("Alça macia demais", "Costas bem protegidas", "Lateral espaçosa", "Alças reforçadas", "Bolso secreto", "A alça bem firme"):
        assert ee.SEM_VERBO.match(texto), texto
    for texto in ("Pronta pra aula", "Domingo, 8 da manhã, eu e o balde", "A alça ficou firme", "Achei bolso secreto", "Meu ombro aliviado",
                  "O bolso frontal guarda tudo", "Veio até com estojo", "Adorei o forro estampado", "Adeus, mochila pesada",
                  "Essa mora comigo", "Lavo na torneira e guardo"):
        assert not ee.SEM_VERBO.match(texto), texto


def test_a_mao_na_etiqueta_da_loja_fica_sem_texto(conferencia, monkeypatch):
    # A mochila de um exemplo de 27/12/2026: a mão virava a etiqueta da loja, e os textos diziam "Guardei documento atrás" e
    # "Veio com manual".
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0])
    linhas = [_momento(1, "a mochila de costas, com alças e etiqueta preta", "A alça abraça o ombro", "abraça"),
              _momento(2, "a mão guarda uma etiqueta cinza no bolso", "Guardei documento atrás", "Guardei"),
              _momento(3, "a mochila de frente", "Essa mora comigo", "mora")]
    conferencia.resposta = _resposta(linhas)
    diario = []
    assert [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Mochila", 9.0, diario=diario)] == [
        "A alça abraça o ombro", "Essa mora comigo"]
    assert diario[1][-1] == ee.DA_ETIQUETA_DA_LOJA
    # No produto que é a etiqueta, a mão com ela é a cena.
    linhas[1] = _momento(2, "a mão cola a etiqueta no pote", "Separei todos os temperos", "Separei")
    conferencia.resposta = _resposta(linhas)
    assert "Separei todos os temperos" in [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Kit de Etiquetas", 9.0)]


def test_a_ordem_nao_vai_para_a_tela_nem_no_lugar_do_que_a_conferencia_recusa(conferencia, monkeypatch):
    # Na mesma mochila, "Achei o pompom" virou "Toque no pompom", ao lado da seta com "Toque no produto".
    curtos = [_curto(0.0, "Já veio com estojo", fim=3.0), _curto(3.0, "Achei o pompom", fim=6.0), _curto(6.0, "Essa já é minha", fim=9.0)]
    conferencia.resposta = {"textos": [
        {"numero": 1, "na_imagem": "a mochila", "combina": True},
        {"numero": 2, "na_imagem": "a mão no pompom", "combina": False, "outro": "Toque no pompom", "forte": "pompom"},
        {"numero": 3, "na_imagem": "a mochila", "combina": True}]}
    # Os textos escritos sem as imagens na mão, que a conferência ainda troca.
    prontos = ee._que_a_imagem_mostra("v.mp4", "Mochila", [dict(curto) for curto in curtos], 12.0)
    assert [t["texto"] for t in prontos] == ["Já veio com estojo", "Essa já é minha"]
    assert "nem uma ordem" in conferencia.pedidos[-1][0]
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0])
    conferencia.resposta = _resposta([_momento(1, "a alça", "Guarde a garrafinha aqui", "Guarde"),
                                      _momento(2, "o bolso", "Já coube minha garrafa", "coube"),
                                      _momento(3, "a mochila", "Essa mora comigo", "mora")])
    diario = []
    assert [t["texto"] for t in ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Mochila", 9.0, diario=diario)] == [
        "Já coube minha garrafa", "Essa mora comigo"]
    assert diario[0][-1] == ee.E_ORDEM
    for texto in ("Toque macio", "Encaixe firme", "Leve e macio", "Olha isso", "Uso todo dia", "Lavo na torneira e guardo"):
        assert not ee.E_UMA_ORDEM.match(texto), texto


def test_a_etiqueta_so_volta_quando_quase_nada_sobra(conferencia, monkeypatch):
    # O vídeo sem texto nenhum por muito tempo perde mais que a etiqueta; na Zoeira ela não conta, a graça tem outra forma.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0])
    conferencia.resposta = _resposta([
        _momento(1, "a tampa", "A tampa abre fácil", "abre"), _momento(2, "a alça", "A alça ajusta bem", "ajusta"),
        _momento(3, "o pote", "O pote fecha bem", "fecha"), _momento(4, "o pote na bolsa", "Esse já mora na minha bolsa", "mora")])
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Pote", 12.0)
    assert [t["texto"] for t in textos] == ["A tampa abre fácil", "Esse já mora na minha bolsa"]
    assert _dos_momentos(conferencia)[-1] == "2 texto(s) em 4 momento(s), da versão 1 de 1; 2 etiqueta, 1 etiqueta de volta"
    assert len(ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Pote", 12.0)) == 4


def test_as_linhas_compridas_voltam_a_ia_para_ficarem_curtas(conferencia, monkeypatch):
    # O vídeo encurtado de 27/12/2026: momentos de 2 s, e quatro das cinco linhas compridas demais. Ele ficou quase sem texto.
    pedidos = []
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [2.0, 4.0, 6.0, 8.0])
    compridas = {1: "Abri a caixa e já quis levar as três", 2: "Passei a vermelha primeiro para testar",
                 3: "A rosa brilha na hora em que encosta", 4: "Esse tom combina com o meu dia a dia"}
    conferencia.resposta = _resposta(
        [_momento(n, "o gloss", texto, texto.split()[0], forte="caixa") for n, texto in compridas.items()]
        + [_momento(5, "os três juntos", "Agora divido com a minha irmã", "divido")], [_momento(5, "os três juntos", "Fiquei com os três", "Fiquei")])
    curtas = {"1": {"texto": "Abri a caixa e quis as três", "verbo": "Abri"}, "2": {"texto": "Testei a vermelha primeiro", "verbo": "Testei"},
              "3": {"texto": "A rosa que brilha na hora em que encosta nela", "verbo": "brilha"}, "4": "Esse tom é do meu dia"}
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: pedidos.append(pedido) or json.dumps(curtas))
    textos = ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Kit de gloss", 10.0)
    # Uma pergunta só, com todas; a que voltou comprida e a que veio fora do jeito continuam fora.
    assert len(pedidos) == 1 and all(f"{n}. {texto}" in pedidos[0] for n, texto in compridas.items()) and "até 34 letras" in pedidos[0]
    assert [(t["texto"], t["forte"]) for t in textos] == [
        ("Abri a caixa e quis as três", "caixa"), ("Testei a vermelha primeiro", "vermelha"), ("Agora divido com a minha irmã", "")]
    assert _dos_momentos(conferencia)[-1] == "3 texto(s) em 5 momento(s), da versão 1 de 2; 2 comprido demais, 2 encurtada(s)"
    # Sem a resposta, tudo como veio; com uma só comprida e o resto cheio, nem pergunta.
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: "")
    assert ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Kit de gloss", 10.0) == []
    pedidos.clear()
    monkeypatch.setattr(ee, "_so_texto", lambda pedido: pedidos.append(pedido) or "")
    conferencia.resposta = _resposta([_momento(1, "a caixa", compridas[1], "Abri"), _momento(2, "o vermelho", "Testei a vermelha primeiro", "Testei"),
                                      _momento(3, "a mão", "Risquei a mão inteira", "Risquei"), _momento(4, "a rosa", "Essa rosa ganhou de mim", "ganhou"),
                                      _momento(5, "os três", "Agora divido com a minha irmã", "divido")])
    assert len(ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Kit de gloss", 10.0)) == 4 and not pedidos


def test_o_pedido_so_de_texto_sem_a_ia_volta_vazio(monkeypatch):
    import api_gemini

    async def caiu(_pedido):
        raise RuntimeError("503")
    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", caiu)
    assert ee._so_texto("Encurte") == ""


def test_a_linha_comprida_ou_sem_o_fim_nao_vai_pela_metade(conferencia, monkeypatch):
    # A amostra das 17h02 de 24/12/2026: a que passava das 34 letras era cortada, e saiu "Pus tanta alça que pareço".
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 6.0, 9.0, 10.5])
    conferencia.resposta = _resposta([
        _momento(1, "a alça", "Pus tanta alça que pareço um cabide de loja antiga", "Pus"),
        _momento(2, "o fundo", "Parece que fiz compras para o ano inteiro", "Parece"),
        _momento(3, "o verso", "O verso esconde todos os meus", "esconde"), _momento(4, "a tampa", "Essa até o vizinho veio ver", "veio"),
        _momento(5, "o pote", "Esse já mora no armário da minha mãe", "mora")])
    diario = []
    textos = ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Pote", 13.0, diario=diario)
    assert [t["texto"] for t in textos] == ["Parece que fiz compras para o ano inteiro", "Essa até o vizinho veio ver",
                                            "Esse já mora no armário da minha mãe"]
    assert [linha[-1] for linha in diario] == [ee.COMPRIDO, "", ee.SEM_O_FIM, "", ""]
    # Na cena curta não dá tempo de ler a que passa do que o pedido diz.
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [3.0, 5.0, 8.0, 10.5])
    assert len(ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Pote", 13.0)) == 2
    # A comprida que ainda serve cabe em 3 linhas, com a letra grande.
    for estilo in (ee.ZOEIRA, ee.DINAMICO):
        for letra in ee.LETRAS[estilo]:
            linhas = _na_tela(estilo, letra, "Parece que fiz compras para o ano inteiro", {3})
            assert len(linhas) <= 3 and min(tam for _y, tam, _t in linhas) >= 52, (estilo, linhas)


@pytest.mark.parametrize("texto, etiqueta", [
    ("A tampa abre fácil", True), ("O shampoo limpa suave", True), ("Os bolsos ajudam muito", True), ("O kit completo resolve", True),
    ("O sachê rende muito", True), ("A salada da semana já está pronta", False), ("Agora acho a chave na hora", False),
    ("O estojo vem junto", False), ("A verde eu levo pra praia", False), ("Aqui em casa rende muito", False)])
def test_a_etiqueta_de_prateleira(texto, etiqueta):
    assert bool(ee.ETIQUETA.search(texto)) is etiqueta


def test_a_resposta_que_nao_se_le_vai_como_veio_para_a_amostra(conferencia, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [])
    monkeypatch.setattr(edicao_video, "_resposta_das_fotos", lambda pedido, imagens: "Não posso ajudar com isso.")
    diario = []
    assert ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Bolsa", 9.0, diario=diario) is None
    assert diario == [[0, 0.0, 0.0, "Não posso ajudar com isso.", "", ee.SEM_A_RESPOSTA]]


def test_a_frase_que_abre_o_video_e_o_1o_texto(conferencia, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [4.0, 8.0])
    conferencia.resposta = _resposta([_momento(1, "a mochila aberta", "Cabe o notebook dentro", "Cabe"),
                                      _momento(2, "o zíper", "Fecha sem travar nada", "Fecha")])
    textos = ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Mochila", 8.0, "Chega de mochila pequena")
    assert [(t["inicio"], t["texto"]) for t in textos] == [
        (0.0, "Chega de mochila pequena"), (2.4, "Cabe o notebook dentro"), (4.0, "Fecha sem travar nada")]
    assert textos[0]["forte"] == "mochila" and textos[0]["fim"] == ee.A_FRASE_ABRE
    # Na Zoeira, o texto não precisa de verbo; quase nenhum servindo, o robô usa os que já tem.
    conferencia.resposta = _resposta([_momento(1, "a mochila aberta", "Eu às 7 da manhã"), _momento(2, "o zíper", "Minha mochila antiga")])
    assert len(ee.textos_dos_momentos("v.mp4", ee.ZOEIRA, "Mochila", 8.0)) == 2
    conferencia.resposta = _resposta([_momento(1, "a mochila", "Mochila linda", "é"), _momento(2, "o zíper", "")])
    assert ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Mochila", 8.0, "Chega de mochila pequena") == []


def test_sem_as_imagens_valem_os_textos_que_a_ia_escreve_pelo_video(conferencia, monkeypatch):
    monkeypatch.setattr(ee, "cortes_do_video", lambda v, d, limiar=0.3: [])
    pelo_video = [_curto(0, "Esse eu levo na mala", verbo="levo"), _curto(5, "Dobra inteiro e volta", verbo="Dobra")]
    monkeypatch.setattr(ee, "_perguntar", lambda video, pedido: {"textos": pelo_video, "musica": True})
    monkeypatch.setattr(edicao_video, "revisar_lugares", lambda lugares: None)
    conferencia.resposta = {}
    assert ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Chinelo", 10.0) is None
    marcas = ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Chinelo", [], 10.0)
    assert [t["texto"] for t in marcas["textos"]] == ["Esse eu levo na mala", "Dobra inteiro e volta"] and marcas["musica"]
    conferencia.resposta = _resposta([_momento(1, "o chinelo na mala", "Vai na mala sem peso", "Vai"),
                                      _momento(2, "a mão dobra", "Enrola na palma da mão", "Enrola")])
    marcas = ee.marcas_da_ia("v.mp4", ee.DINAMICO, "Chinelo", [], 10.0)
    assert [t["texto"] for t in marcas["textos"]] == ["Vai na mala sem peso", "Enrola na palma da mão"]
    monkeypatch.setattr(videos, "quadros_dos_tempos", lambda video, tempos: [])
    assert ee.textos_dos_momentos("v.mp4", ee.DINAMICO, "Chinelo", 10.0) is None


def test_cada_imagem_leva_o_numero_dela():
    import io

    from PIL import Image
    quadro = Image.new("RGB", (240, 426), (200, 30, 30))
    imagens = [Image.open(io.BytesIO(ee._imagem_do_texto([quadro] * 2, numero))) for numero in (1, 11)]
    assert [imagem.size for imagem in imagens] == [(486, 472)] * 2
    escuros = [sum(ponto < 90 for ponto in imagem.convert("L").crop((0, 0, 486, 46)).tobytes()) for imagem in imagens]
    assert 200 < escuros[0] < escuros[1]                # o número está escrito na faixa branca, e o quadro começa embaixo dela
    vermelho, verde, _azul = imagens[0].getpixel((120, 60))
    assert vermelho > 150 > verde
    # Com as letras, cada quadro leva a dele no canto direito da faixa, em cima dele.
    com_letras = Image.open(io.BytesIO(ee._imagem_do_texto([quadro] * 3, 2, tuple(ee.INSTANTES)))).convert("L")
    sem_letras = Image.open(io.BytesIO(ee._imagem_do_texto([quadro] * 3, 2))).convert("L")
    for i in range(3):
        canto = (246 * i + 200, 0, 246 * i + 240, 46)
        escuros = [sum(ponto < 90 for ponto in folha.crop(canto).tobytes()) for folha in (com_letras, sem_letras)]
        assert escuros[0] > 60 and escuros[1] < 20, i


@pytest.mark.parametrize("texto, repete", [
    ("O pé pedia maciez", True), ("Um chinelo bem macio", True), ("O chinelo dobra inteiro", False), ("Passos leves todo dia", False)])
def test_o_texto_nao_repete_a_frase_que_abriu_o_video(texto, repete):
    # A amostra das 15h11 de 24/12/2026 abriu com a frase e, no texto seguinte, disse a mesma coisa.
    curtos = [_curto(0.0, texto), _curto(3.0, "Cabe na mochila"), _curto(6.0, "Vai do sofá ao mercado")]
    ficam = ee._sem_repetir_a_frase("Achei o chinelo macio que meu pé pedia", curtos)
    assert (curtos[0] not in ficam) is repete and ficam[-2:] == curtos[1:]

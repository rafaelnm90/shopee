"""
A lista do que procurar em cada aula, por plataforma de curso (o_que_ver_nos_cursos): nenhum quadro em branco, nenhum curso sem plataforma, e o
olho para o botão novo. Pedido do Rafael de 31/12/2026, às 16h24.
"""
import pathlib
import re

import cursos_robo
import o_que_ver_nos_cursos as oq


def test_cada_plataforma_responde_por_todo_item_da_lista():
    """O que apareceu numa plataforma é procurado em todas: o item novo obriga a dizer o que há nas outras."""
    for letra, dela in oq.PLATAFORMAS.items():
        assert list(dela["itens"]) == list(oq.ITENS), letra
        for item, (estado, onde) in dela["itens"].items():
            assert estado in (oq.TEM, oq.NAO_TEM, oq.A_VER) and len(onde) >= 8, (letra, item)


def test_todo_curso_do_mapa_tem_uma_plataforma_so():
    dos_cursos = [numero for dela in oq.PLATAFORMAS.values() for numero in dela["cursos"]]
    assert sorted(dos_cursos) == sorted(cursos_robo.TODOS_OS_CURSOS)
    assert oq.plataforma_do_curso(26) == "B" and oq.plataforma_do_curso("39") == "D" and oq.plataforma_do_curso(77) == ""


def test_os_rotulos_da_lista_estao_limpos_e_sem_nome_de_plataforma():
    for letra, dela in oq.PLATAFORMAS.items():
        assert [rotulo for rotulo in dela["rotulos"] if oq._limpo(rotulo) != rotulo and "N" not in rotulo] == [], letra
        assert len(set(dela["rotulos"])) == len(dela["rotulos"]), letra
    # O repositório é público: as plataformas são letras.
    texto = pathlib.Path(oq.__file__).read_text(encoding="utf-8").lower()
    assert not re.search(r"\.(?:com|br|la|pro)\b", texto)


def _no(texto="", descricao="", classe="Button", clicavel=True):
    return {"classe": classe, "texto": texto, "descricao": descricao, "clicavel": clicavel}


def test_o_rotulo_e_o_que_se_toca_sem_os_nomes_das_aulas():
    nos = [_no("Informações da aula"), _no("Materiais 12"), _no(descricao="Abrir  Menu", classe="View"), _no("Um texto", clicavel=False,
                                                                                                      classe="TextView"),
           _no("https://site.exemplo/a"), _no("Guia.pdf"), _no("R"), _no("12:30"), _no("3 Módulo Um 4 conteúdo(s)"),
           _no("Uma frase comprida demais para ser o nome de um botão do site"), _no("Aba", clicavel=False, classe="Tab")]
    assert oq.rotulos(nos, ["Módulo Um", "Aula"]) == {"informacoes da aula", "materiais N", "abrir menu", "aba"} - {"informacoes da aula"}
    assert "informacoes da aula" in oq.rotulos(nos, ["Módulo Um"])


def test_o_que_aparece_em_tres_aulas_avisa_uma_vez(bm):
    assert oq.algo_novo("D", "38:1", {"informacoes da aula", "quiz"}) == []
    assert oq.algo_novo("D", "38:1", {"quiz"}) == [] and oq.algo_novo("D", "38:2", {"quiz"}) == []
    # O mesmo rótulo noutra plataforma é outra conta.
    assert oq.algo_novo("C", "33:1", {"quiz"}) == []
    assert oq.algo_novo("D", "39:1", {"quiz", "proximo"}) == ["quiz"]
    assert oq.algo_novo("D", "39:2", {"quiz"}) == []


def test_os_rotulos_em_duvida_nao_enchem_o_banco(bm, monkeypatch):
    import db
    monkeypatch.setattr(oq, "EM_DUVIDA", 3)
    for aula in ("38:1", "38:2", "38:3"):
        oq.algo_novo("D", aula, {"quiz"})
    for n in range(6):
        oq.algo_novo("D", f"39:{n}", {f"nome de alguem {'abcdef'[n]}"})
    guardados = db.ler_config(oq.CHAVE, {})["D"]
    assert len(guardados) == 4 and sorted(map(str, guardados.values())) == ["['39:3']", "['39:4']", "['39:5']", "visto"]


def test_a_lista_sai_inteira_na_tela_e_diz_o_que_falta_ver():
    linhas = oq.tabela()
    assert len(linhas) == len(oq.ITENS) * (1 + len(oq.PLATAFORMAS))
    assert linhas[0].startswith("cursos: ") and "video: o vídeo da aula, do 0:00 ao fim" in linhas
    assert all(oq.PLATAFORMAS[letra]["itens"][item][0] == oq.A_VER for letra, item in oq.por_ver())

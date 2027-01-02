"""
As aulas dos outros dois cursos guardados no bot (cursos_guardados): as telas dos dois sites, copiadas das de verdade (casos do explorar
de 25/12/2026, só com os textos trocados), a lista das aulas, a página de cada uma, a gravação e a vez da noite.
"""
import contextlib
import json
import os
from xml.sax.saxutils import quoteattr

import pytest

import cursos_guardados
import cursos_plataforma_nova as nova
import cursos_robo
import registro_processos
from conftest import sem_deploy_no_meio

# O robô no meio do curso: com ele terminado (CURSO_EM_ANDAMENTO = False), estes testes continuam valendo (conftest).
pytestmark = pytest.mark.usefixtures("curso_em_andamento")

ALTO, PE = 267, 2394
LARGURA = 1080


def _no(classe, caixa, texto="", descricao="", clicavel=False, rid=""):
    return (classe, tuple(caixa), texto, descricao, clicavel, rid)


def _xml(nos):
    """A tela no formato do dump do uiautomator2: [(classe, caixa, texto, descrição, tocável, id)]."""
    linhas = [f'<node class="android.widget.{classe}" bounds="[{x1},{y1}][{x2},{y2}]" text={quoteattr(texto)} '
              f'content-desc={quoteattr(descricao)} clickable="{"true" if clicavel else "false"}" resource-id="{rid}" />'
              for classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid in nos]
    return "<hierarchy>" + "".join(linhas) + "</hierarchy>"


def _barra(endereco):
    return _no("EditText", (211, 120, 691, ALTO), endereco.removeprefix("https://"), clicavel=True, rid="com.android.chrome:id/url_bar")


def _tempo(segundos):
    horas, resto = divmod(segundos, 3600)
    return f"{horas}:{resto // 60:02d}:{resto % 60:02d}" if horas else f"{resto // 60:02d}:{resto % 60:02d}"


# --- As telas do 1º site (as abas, os ids lesson__...) ---
NOME_QUE_CABE_NA_LINHA = 30      # letras: o nome mais comprido fica sozinho na linha, com o "há 9 meses" na de baixo


def _dos_comentarios(comentarios, abertas, y):
    """
    Os comentários da aba deles, com as medidas da do Motorola (02/01/2027, às 4h39): ([os argumentos do por], onde o último acaba).
    comentarios: [(quem, quando, texto, as respostas dele)], com as respostas [(quem, quando, texto)] só à vista com o botão já tocado
    (abertas, os ids deles).
    """
    nos = []
    for vez, (quem, quando, texto, *resto) in enumerate(comentarios):
        respostas, botao = resto[0] if resto else (), f"headlessui-disclosure-button-v-0-{4 + 2 * vez}"
        if len(quem) > NOME_QUE_CABE_NA_LINHA:
            nos.append(("TextView", (168, y, 861, y + 47), quem))
            hora, y = 168, y + 65
        else:
            hora = 168 + 17 * len(quem) + 18 if quem else 189
            nos.append(("TextView", (168, y + 3, hora - 18, y + 50), quem))
        nos += [("TextView", (hora, y, hora + 168, y + 55), quando), ("TextView", (168, y + 58, 1039, y + 113), texto),
                ("Button", (147, y + 111, 343, y + 187), "Responder", "", True)]
        y += 187
        if respostas:
            rotulo = f"{len(respostas)} comentário{'s' if len(respostas) > 1 else ''}"
            nos.append(("Button", (147, y - 13, 430, y + 63), rotulo, "", True, botao))
            y += 63
        for de_quem, desde, resposta in respostas if botao in abertas else ():
            hora = 252 + 17 * len(de_quem) + 18
            nos += [("Image", (168, y + 18, 231, y + 84), "foto.png"), ("TextView", (252, y + 76, hora - 18, y + 123), de_quem),
                    ("TextView", (hora, y + 73, hora + 168, y + 128), desde), ("TextView", (252, y + 8, 1039, y + 65), "Produtor"),
                    ("TextView", (252, y + 131, 1039, y + 186), resposta), ("Button", (231, y + 184, 427, y + 260), "Responder", "", True)]
            y += 260
        y += 37
    return nos, y - 37


def _tela_das_abas(aula, tem_antes, tem_depois, posicao=0, descida=0, player=True, cheia=False, na_aba_das_aulas=False,
                   modulos=(), na_aba_dos_comentarios=False, abertas=()):
    """
    A página da aula do 1º site com `descida` px já rolados. aula: {"modulo", "nome", "segundos", "endereco", "textos", "anexos",
    "links"}; a sem "segundos" não tem o player. modulos: a lista da aba Aulas, [(nome, quantas aulas, os nomes delas quando ele está
    aberto)], copiada da do Motorola de 25/12/2026, às 21h39.
    """
    if cheia:
        return _xml([_no("WebView", (0, 0, 2400, 1080)),
                     _no("ToggleButton", (2280, 970, 2370, 1060), "Sair da Tela Cheia", clicavel=True)])
    nos = [_no("WebView", (0, ALTO, LARGURA, PE)), _no("View", (0, ALTO, LARGURA, PE), rid="lesson")]
    if not descida:
        nos += [_no("View", (0, 274, 118, 393), descricao="Voltar", clicavel=True),
                _no("Button", (963, 274, 1080, 393), descricao="Buscar", clicavel=True)]

    def por(classe, caixa, texto="", descricao="", clicavel=False, rid="", minimo=1):
        x1, y1, x2, y2 = caixa
        y1, y2 = max(ALTO, y1 - descida), min(PE, y2 - descida)
        if y2 - y1 >= minimo:
            nos.append(_no(classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid))
    com_video, meio = bool(aula.get("segundos")) and player, 876 if aula.get("segundos") else 393
    if com_video:
        falta = f"-{_tempo(aula['segundos'] - posicao)}" if posicao else _tempo(aula["segundos"])
        por("ToggleButton", (10, 776, 99, 862), "Play", clicavel=True)
        por("SeekBar", (107, 792, 236, 847), clicavel=True, rid="plyr-seek-2895")
        por("TextView", (91, 750, 162, 784), "00:00")
        por("View", (238, 789, 354, 849), falta)
        por("ToggleButton", (357, 776, 443, 862), "Mute", clicavel=True)
        por("SeekBar", (454, 792, 693, 847), clicavel=True, rid="plyr-volume-2895")
        por("ToggleButton", (981, 776, 1068, 862), "Entrar em Tela Cheia", clicavel=True)
        por("TextView", (0, ALTO, LARGURA, 876))
        por("ToggleButton", (475, 505, 603, 634), "Play", clicavel=True)
    if com_video and (tem_antes or tem_depois):
        # Os botões das vizinhas vêm com o player: a aula sem vídeo não os tem. Com um só (a 1ª e a última), a faixa fica do tamanho dele.
        por("View", (7 if tem_antes else 984, 526, 1071 if tem_depois else 97, 613), rid="lesson__navigate")
        if tem_antes:
            por("Button", (7, 526, 97, 613), clicavel=True)
        if tem_depois:
            por("Button", (984, 526, 1071, 613), clicavel=True)
    por("View", (42, meio + 28, 1039, meio + 236), rid="lesson__metadata", minimo=2)
    por("TextView", (42, meio + 28, 1039, meio + 84), aula["modulo"], minimo=2)
    por("TextView", (42, meio + 86, 1039, meio + 236), aula["nome"], minimo=2)
    por("View", (21, meio + 233, 168, meio + 362), descricao="Current page: Aulas" if na_aba_das_aulas else "Aulas", clicavel=True)
    fora_do_texto = na_aba_das_aulas or na_aba_dos_comentarios
    por("View", (165, meio + 233, 378, meio + 362), descricao="Conteúdo" if fora_do_texto else "Current page: Conteúdo", clicavel=True)
    if "comentarios" in aula:
        # A 3ª aba, que só alguns produtos têm: a conta, com as respostas, só aparece com ela aberta (a do Motorola de 31/12/2026, às 17h01).
        aberta = f"Current page: Comentários {sum(1 + len(c[3]) if len(c) > 3 else 1 for c in aula['comentarios'])}"
        por("View", (375, meio + 233, 708, meio + 362), descricao=aberta if na_aba_dos_comentarios else "Comentários", clicavel=True)
    por("TextView", (189, meio + 270, 417, meio + 317), "Current page: ")
    por("View", (952, meio + 233, 1039, meio + 362), rid="lesson__actions")
    por("Button", (952, meio + 254, 1039, meio + 341), clicavel=True, rid="headlessui-popover-button-v-1-2")
    y = meio + 391
    if na_aba_das_aulas:
        por("NavigationView", (0, y - 32, LARGURA, y + 2400), rid="lesson__tab__description")
        por("View", (42, y, 1039, y + 1), descricao="1. Uma aula da lista" if not modulos else "", clicavel=not modulos)
        for vez, (nome, total, abertas) in enumerate(modulos):
            por("Button", (0, y, LARGURA, y + 118), f"{nome} 0/{total}", clicavel=True, rid=f"headlessui-disclosure-button-v-1-{vez}")
            y += 115
            for da_lista in abertas:
                por("View", (0, y, LARGURA, y + 108), descricao=da_lista, clicavel=True)
                por("TextView", (112, y + 32, 945, y + 76), da_lista)
                por("CheckBox", (42, y + 27, 97, y + 82), clicavel=True)
                y += 105
    elif na_aba_dos_comentarios:
        por("TextView", (42, y, 147, y + 197), "R")
        por("EditText", (168, y, 1039, y + 99), clicavel=True)
        por("Button", (829, y + 115, 1039, y + 197), "Comentar", clicavel=True)
        for linha in _dos_comentarios(aula["comentarios"], abertas, meio + 637)[0]:
            por(*linha)
    else:
        por("View", (42, y - 32, 1039, y + 2400), rid="lesson__tab__content__description")
        for texto in aula.get("textos", ()):
            por("TextView", (42, y, 1039, y + 120), texto)
            y += 160
        for texto in aula.get("links", ()):
            por("View", (42, y, 931, y + 45), descricao=texto, clicavel=True)
            y += 100
        if aula.get("anexos"):
            por("TextView", (42, y, 1039, y + 66), "Anexos")
            y += 84
        for texto in aula.get("anexos", ()):
            por("Button", (42, y, 1039, y + 134), texto, clicavel=True)
            y += 150
    return _xml(nos + [_barra(aula["endereco"])])


# --- As telas do 1º site no visual antigo (o curso 40, casos de 31/12/2026, das 19h59 às 20h22): sem os ids, com o vídeo preso no alto ---
CABE_NA_LINHA_DO_INICIO = 25     # letras do nome do módulo: o mais comprido desce para a linha de baixo


def _tela_antiga(aula, posicao=0, descida=0, player=True, cheia=False, no_texto=False, modulos=(), tocando=False, sem_miniatura=(),
                 com_a_barra=None):
    """
    modulos: [(nome, quantas aulas, os nomes delas quando ele está aberto)], como no _tela_das_abas. sem_miniatura: os nomes das aulas
    que não são vídeo. com_a_barra: a do endereço à vista; sem dizer, só com a página no alto.
    """
    com_a_barra = not descida if com_a_barra is None else com_a_barra
    if cheia:
        return _xml([_no("WebView", (0, 0, 2400, 1080)), _no("View", (0, 0, 2400, 1080), rid="vimeo"),
                     _no("SeekBar", (110, 980, 1300, 1030), clicavel=True, rid="plyr-seek-1233")])
    alto = 120 if descida else ALTO      # com a página descida, a barra do Chrome some
    nos = [_no("WebView", (0, alto, LARGURA, PE)), _no("View", (0, alto, LARGURA, PE), rid="__nuxt")]

    def por(classe, caixa, texto="", descricao="", clicavel=False, rid="", desce=True):
        x1, y1, x2, y2 = caixa
        tanto = descida if desce else min(descida, 147)
        y1, y2 = max(alto, y1 - tanto), min(PE, y2 - tanto)
        if y2 - y1 >= 2:
            nos.append(_no(classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid))
    por("Button", (7, 288, 585, 414), "O curso", clicavel=True, desce=False)
    por("TextView", (816, 324, 924, 377), "9%", desce=False)
    por("Button", (942, 295, 1050, 414), clicavel=True, rid="options-menu", desce=False)
    if aula.get("segundos") and player:
        por("View", (0, 435, LARGURA, 1062), desce=False)
        por("View", (21, 456, 1060, 1041), rid="vimeo", desce=False)
        # Com o vídeo tocando, os botões do player saem do lugar na leitura da tela.
        fora = 150 if tocando else 0
        falta = f"-{_tempo(aula['segundos'] - posicao)}" if posicao or tocando else _tempo(aula["segundos"])
        por("ToggleButton", (31, 941 + fora, 120, 1028 + fora), "Pause" if tocando else "Play", clicavel=True, desce=False)
        por("SeekBar", (128, 957 + fora, 215, 1012 + fora), clicavel=True, rid="plyr-seek-1233", desce=False)
        por("TextView", (112, 912 + fora, 183, 949 + fora), "00:00", desce=False)
        por("View", (217, 954 + fora, 333, 1015 + fora), falta, desce=False)
        por("ToggleButton", (336, 941 + fora, 422, 1028 + fora), "Mute", clicavel=True, desce=False)
        por("ToggleButton", (960, 941 + fora, 1047, 1028 + fora), "Modo Tela Cheia", clicavel=True, desce=False)
    por("View", (42, 1112, 131, 1159), descricao="Início", clicavel=True)
    por("TextView", (42, 1112, 131, 1159), "Início")
    na_linha = len(aula["modulo"]) <= CABE_NA_LINHA_DO_INICIO
    por("TextView", (207, 1107, 661, 1164) if na_linha else (42, 1164, 682, 1227), aula["modulo"])
    por("TextView", (42, 1170 if na_linha else 1227, 682, 1387), aula["nome"])
    por("TextView", (63, 1427, 178, 1571), "Aulas")
    por("TextView", (236, 1427, 420, 1571), "Conteúdo")
    if no_texto:
        y = 1600
        for texto in aula.get("textos", ()):
            por("TextView", (42, y, 1039, y + 120), texto)
            y += 160
        if aula.get("anexos"):
            por("TextView", (84, y, 997, y + 50), "ANEXOS")
        for arquivo, tamanho in aula.get("anexos", ()):
            por("TextView", (84, y + 79, 252, y + 229), arquivo.rsplit(".", 1)[-1].upper())
            por("TextView", (294, y + 105, 929, y + 150), arquivo)
            por("TextView", (294, y + 152, 955, y + 208), tamanho)
            y += 180
        y += 80
        por("TextView", (399, y, 811, y + 58), "Copyright © 2023 O Site.")
        por("View", (105, y + 105, 685, y + 163), descricao="Meus Cursos", clicavel=True)
        por("TextView", (105, y + 180, 685, y + 238), "Ajuda & Suporte")
        por("TextView", (175, y + 260, 685, y + 310), "Mudar para painel do produtor")
        return _xml(nos + ([_barra(aula["endereco"])] if com_a_barra else []))
    por("TextView", (126, 1616, 546, 1668), "Ver todos os módulos")
    y = 1758
    for nome, total, abertas in modulos:
        por("TextView", (42, y, 708, y + 52), nome)
        por("TextView", (905, y + 2, 966, y + 49), f"0/{total}")
        y += 126
        for da_lista in abertas:
            por("CheckBox", (49, y + 68, 105, y + 126), clicavel=True)
            if da_lista not in sem_miniatura:
                por("Image", (126, y, 462, y + 191), "thumbnail")
            por("TextView", (483, y + 28, 1050, y + 160), da_lista)
            y += 252
        y += 10
    por("TextView", (399, y + 60, 811, y + 118), "Copyright © 2023 O Site.")
    por("View", (105, y + 165, 685, y + 223), descricao="Meus Cursos", clicavel=True)
    por("TextView", (105, y + 240, 685, y + 298), "Ajuda & Suporte")
    return _xml(nos + ([_barra(aula["endereco"])] if com_a_barra else []))


# --- As telas do 2º site (o quadro fechado do player e a barra de baixo) ---
BARRA_DO_OUTRO_SITE = [
    _no("View", (52, 2185, 1026, 2353)),
    _no("Button", (115, 2217, 228, 2322), descricao="Anterior", clicavel=True),
    _no("Button", (375, 2217, 443, 2322), descricao="Lista", clicavel=True),
    _no("Button", (614, 2217, 682, 2272), descricao="Marcar aula Boas-vindas como finalizada", clicavel=True),
    _no("TextView", (590, 2283, 706, 2317), "Concluir"),
    _no("Button", (850, 2217, 963, 2322), descricao="Próximo", clicavel=True)]


def _tela_do_quadro(aula, posicao=0, descida=0, player=True, barra=True, campo_em=None):
    """A página da aula do 2º site, com os comentários depois do texto. campo_em: a altura em que o campo do comentário fica."""
    nos = [_no("WebView", (0, ALTO if barra else 120, LARGURA, PE)), _no("Button", (0, ALTO, LARGURA, PE), descricao="Close menu",
                                                                       clicavel=True)]

    def por(classe, caixa, texto="", descricao="", clicavel=False, rid=""):
        x1, y1, x2, y2 = caixa
        y1, y2 = max(ALTO, y1 - descida), min(PE, y2 - descida)
        if y2 - y1 >= 1:
            nos.append(_no(classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid))
    por("View", (168, 267, 467, 456), descricao="logo", clicavel=True)
    por("Image", (168, 288, 467, 435), descricao="nome-do-dono")
    por("View", (42, 498, 262, 603), descricao="Voltar", clicavel=True)
    por("TextView", (126, 529, 220, 571), "Voltar")
    por("TextView", (42, 647, 380, 694), aula["modulo"])
    por("TextView", (42, 715, 1039, 792), aula["nome"])
    if aula.get("segundos") and player:
        por("View", (42, 831, 1039, 1395), "NOME_DO_ARQUIVO_V1.mp4", rid="site-player-embed")
    por("Button", (42, 1461, 97, 1516), clicavel=True)
    por("Button", (477, 1435, 800, 1542), "Concluir", clicavel=True)
    por("TextView", (829, 1464, 895, 1511), "+ 10")
    por("Button", (42, 1634, 404, 1742), "Informações da aula", clicavel=True)
    y = 1823
    for aba in aula.get("abas", ()):
        por("View", (42, y, 286, y + 92), aba, clicavel=True, rid=f"radix-:r3u:-trigger-{len(nos)}")
    y += 126 if aula.get("abas") else 0
    for texto in aula.get("textos", ()):
        por("TextView", (42, y, 1039, y + 100), texto)
        y += 140
    for texto in aula.get("links", ()):
        por("View", (42, y, 600, y + 45), descricao=texto, clicavel=True)
        y += 100
    comentarios = aula.get("comentarios", ())
    por("View", (42, y, 309, y + 56), "Comentários")
    por("TextView", (304, y, 341, y + 56), f" {len(comentarios)}")
    campo = campo_em or y + 105
    por("EditText", (210, campo, 1036, campo + 131), clicavel=True)
    y += 347
    for quem, quando, texto in comentarios:
        por("Button", (63, y, 189, y + 128), quem[0], clicavel=True)
        por("Button", (210, y + 2, 656, y + 50), quem, clicavel=True)
        por("TextView", (651, y + 2, 698, y + 50), " — ")
        por("TextView", (695, y + 2, 840, y + 50), quando)
        por("TextView", (210, y + 84, 1018, y + 296), texto)
        por("Button", (210, y + 325, 438, y + 401), "Gostei", clicavel=True)
        por("Button", (456, y + 325, 766, y + 401), "Responder", clicavel=True)
        por("TextView", (863, y + 336, 1018, y + 391), "1 Curtida")
        y += 462
    return _xml(nos + BARRA_DO_OUTRO_SITE + ([_barra(aula["endereco"])] if barra else []))


def _tela_do_produto(modulos, abertos, em_lista, descida=0, botao="Continuar assistindo"):
    """A página do produto do 2º site: a conta dos conteúdos, o botão que abre a aula e os módulos, em galeria ou em lista."""
    total = sum(len(aulas) for _nome, aulas in modulos)
    # A tela inteira, cujo meio cai na página, passa do pé dela: o módulo cortado no pé não é tocado.
    nos = [_no("FrameLayout", (0, 0, LARGURA, 2520)), _no("WebView", (0, ALTO, LARGURA, PE)),
           _no("Button", (0, ALTO, LARGURA, PE), descricao="Close menu", clicavel=True)]

    def por(classe, caixa, texto="", descricao="", clicavel=False, rid=""):
        x1, y1, x2, y2 = caixa
        y1, y2 = max(ALTO, y1 - descida), min(PE, y2 - descida)
        if y2 - y1 >= 1:
            nos.append(_no(classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid))
    por("Button", (42, 456, 147, 561), "Voltar", clicavel=True)
    por("TextView", (52, 668, 1026, 765), "O produto")
    por("TextView", (343, 1122, 609, 1170), f"2/{total} conteúdos" if botao != "Assistir" else f"{total} conteúdos")
    por("Button", (52, 1222, 1026, 1332), botao, clicavel=True)
    por("View", (52, 1495, 315, 1590), "Conteúdos", clicavel=True, rid="radix-:r1m:-trigger-content")
    por("View", (312, 1495, 485, 1590), "Sobre", clicavel=True, rid="radix-:r1m:-trigger-about")
    por("Button", (803, 1668, 913, 1779), descricao="Mostrar em lista", clicavel=True)
    por("Button", (918, 1668, 1026, 1779), descricao="Mostrar em galeria", clicavel=True)
    por("EditText", (52, 1815, 1026, 1926), clicavel=True, rid="club-search-v1-playlist")
    y = 2004
    for numero, (nome, aulas) in enumerate(modulos, 1):
        if not em_lista:
            por("View", (52, y, 514, y + 390), descricao=f"Módulo {len(aulas)} aulas Progresso do módulo {nome}", clicavel=True)
            y += 430
            continue
        por("Button", (52, y, 1026, y + 174), f"{numero} {nome} Progresso do módulo {nome}", clicavel=True)
        y += 172
        if numero in abertos:
            por("View", (52, y, 1026, y + 220 * len(aulas)), rid=f"sectionId_{numero}")
            for tempo, aula in aulas:
                por("View", (84, y + 34, 997, y + 183), descricao=f"{tempo} {aula}", clicavel=True)
                y += 220
        y += 51
    return _xml(nos + [_barra(PRODUTO)])


PRODUTO = "https://outro.exemplo/pt/club/x/products/1"
MODULOS_DO_PRODUTO = [("Comece por aqui", [("01:35", "Boas-vindas")]), ("Módulo dois", [("11:28", "Os cortes")]),
                      ("Extras", [("1:02:07", "Ao vivo"), ("16:39", "Os sons")])]
AULAS_DAS_ABAS = [
    {"modulo": "COMECE AQUI", "nome": "Aula um", "segundos": 348, "textos": ["O texto da aula um"],
     "links": ["https://exemplo.com/guia"], "endereco": "https://site.exemplo/curso-a/modulo-1/aula-1?club=1234"},
    {"modulo": "COMECE AQUI", "nome": "Aula dois", "segundos": 3198,
     "endereco": "https://site.exemplo/curso-a/modulo-1/aula-2?club=1234"},
    {"modulo": "OS DOCUMENTOS", "nome": "O guia", "textos": ["Baixe o guia"], "anexos": ["PDF Guia_do_curso.pdf 0.11 MB",
                                                                                      "ZIP programa.zip 1.20 MB"],
     "endereco": "https://site.exemplo/curso-a/modulo-2/aula-3?club=1234"}]
AULAS_DO_QUADRO = [
    {"modulo": "COMECE POR AQUI", "nome": "Boas-vindas", "segundos": 95,
     "endereco": "https://outro.exemplo/pt/club/x/products/1/content/a1",
     "comentarios": [("Pessoa Um", "4 meses", "esse método me ajudou"), ("Dono do Curso", "há 3 dias", "obrigado")]},
    {"modulo": "MÓDULO DOIS", "nome": "Os cortes", "segundos": 688, "endereco": "https://outro.exemplo/pt/club/x/products/1/content/a2",
     "abas": ["Descrição", "Materiais"], "textos": ["O que a aula ensina"], "links": ["CLIQUE AQUI"]}]


def _foto_do_player(caixa, em_pe, numero=True, meio=(150, 120, 40)):
    """A tela com o player da página: o vídeo deitado o enche; o em pé fica no meio, com o preto dos lados e o número da conta num deles."""
    from PIL import Image
    foto = Image.new("RGB", (1080, 2520), (24, 24, 24))
    x1, y1, x2, y2 = caixa
    foto.paste((0, 0, 0), (x1, y1, x2, y2))
    largura = (y2 - y1) * 9 // 16 if em_pe else x2 - x1
    centro = (x1 + x2) // 2
    foto.paste(meio, (centro - largura // 2, y1, centro + largura // 2, y2))
    if numero:
        foto.paste((60, 60, 60), (x1 + 60, y1 + 60, x1 + 290, y1 + 110))
    return foto


# O menu da engrenagem do player do quadro fechado, como o leitor o leu na foto do celular em 28/12/2026. No alto da imagem, o vídeo de uma
# aula de edição, que também pode ter a palavra Velocidade.
MENU_DO_QUADRO = {
    "configurações": [("Velocidade", (400, 600)), ("Configurações", (282, 1203)), ("Qualidade", (220, 1347)), ("Velocidade", (228, 1471)),
                      ("Adicionar Dividir Volume Juntar Excluir", (518, 2199)), ("04:14 / 07:15 o ER", (542, 2447))],
    "velocidade": [("xXx Q", (164, 401)), ("e Velocidade XxX", (540, 978)), ("0.50x", (166, 1118)), ("0.75x", (164, 1234)),
                   ("1.0x - Normal", (229, 1348)), ("1.25x", (162, 1465)), ("1.50x /", (540, 1580)), ("04:14 / 07:15 $o at", (542, 2447))]}


class Site:
    """
    O celular de mentira num dos dois sites: a aula aberta, onde o vídeo está, o quanto a página desceu e a tela cheia. O player chega
    `atraso` leituras depois da página, e o que nunca pode ser tocado fica em `proibidos`.
    """
    serial = "celular"

    def __init__(self, aulas, tela, aberta=0, atraso=0, barra=True, abre_em=0, vazios=()):
        # vazios: {a posição da 1ª aula depois dele: o nome do módulo sem aulas}, que o botão da seguinte não atravessa.
        self.vazios, self.na_aba, self.abertos_na_aba, self.a_mais = dict(vazios), False, set(), 0
        self.nos_comentarios, self.respostas_abertas, self.surdos = False, set(), set()     # surdos: os botões que não pegam o 1º toque
        self.sem_anterior = set()     # as aulas em que o botão da de antes não leva a nenhuma (a página que não chega a tempo)
        self.aulas, self.tela, self.atraso, self.barra, self.abre_em = aulas, tela, atraso, barra, abre_em
        self.toques, self.teclas, self.arrastos, self.abertas, self.proibidos = [], [], [], [], []
        self.posicoes = {}
        self.cheia = self.tocando = self.deitada = self.sem_sessao = False
        # O player do quadro fechado: as teclas que ele aceita com o foco nele, que só um toque no player dá (a aula nova o perde, e o som
        # segue ligado), e o vídeo dele, deitado ou em pé.
        self.aceita, self.foco, self.do_player, self.em_pe = {"KEYCODE_F", "KEYCODE_DPAD_LEFT"}, False, [], False
        self.barra_do_quadro = True      # o toque na ponta da barra do tempo dele leva ao começo
        self.velocidade, self.menu = 1, ""      # o menu da engrenagem, que só a foto mostra: "", "configurações" ou "velocidade"
        self.recarregada = 0
        self.no_produto, self.em_lista, self.modulos_abertos, self.toques_nos_modulos = False, False, {1}, []
        self.ir(aberta)

    def ir(self, indice):
        # abre_em: a altura em que o site abre a aula sem vídeo, às vezes já no nome dela.
        self.aberta, self.descida, self.leituras, self.no_produto = indice, 0, 0, False
        self.descida = 0 if self.aula.get("segundos") else self.abre_em
        self.abertas.append(indice)
        self.tocando, self.foco = bool(self.aula.get("segundos")), False
        self.abertos_na_aba = {self.aula["modulo"].capitalize()}      # a aba abre só com o módulo da aula aberto

    @property
    def aula(self):
        return self.aulas[self.aberta]

    @property
    def posicao(self):
        return self.posicoes.get(self.aberta, 0)

    def dump_hierarchy(self):
        self.leituras += 1
        chegou = self.leituras > self.atraso
        if self.no_produto:
            return _tela_do_produto(MODULOS_DO_PRODUTO, self.modulos_abertos, self.em_lista, self.descida)
        if self.tela is _tela_das_abas:
            return _tela_das_abas(self.aula, self.tem_vizinha(-1), self.tem_vizinha(1), self.posicao, self.descida, chegou,
                                  self.cheia, self.na_aba, self.modulos_da_aba(), self.nos_comentarios, self.respostas_abertas)
        if self.cheia:
            caixa = (0, 0, 2400, 1080) if self.deitada else (0, 120, 1080, 2520)
            return _xml([_no("WebView", caixa), _no("View", caixa, rid="site-player-embed")])
        return _tela_do_quadro(self.aula, self.posicao, self.descida, chegou, self.barra)

    def tem_vizinha(self, passo):
        """Há a aula de antes (-1) ou a seguinte (1), sem um módulo vazio no meio?"""
        if passo < 0 and self.aberta in self.sem_anterior:
            return False
        return 0 <= self.aberta + passo < len(self.aulas) and max(self.aberta, self.aberta + passo) not in self.vazios

    def modulos_da_aba(self):
        modulos = []
        for i, aula in enumerate(self.aulas):
            if i in self.vazios:
                modulos.append((self.vazios[i], 0, []))
            nome = aula["modulo"].capitalize()
            if not modulos or modulos[-1][0] != nome:
                daqui = [outra["nome"] for outra in self.aulas if outra["modulo"] == aula["modulo"]]
                modulos.append((nome, len(daqui), daqui if nome in self.abertos_na_aba else []))
        # a_mais: as aulas que o site conta no último módulo e não mostra.
        return modulos[:-1] + [(modulos[-1][0], modulos[-1][1] + self.a_mais, modulos[-1][2])]

    def click(self, x, y):
        self.toques.append((x, y))
        por_cima = [no for no in cursos_robo._nos(self.dump_hierarchy()) if nova._dentro((x, y), no["caixa"]) and no["clicavel"]]
        no = por_cima[-1] if por_cima else {"texto": "", "descricao": "", "id": "", "classe": "", "caixa": [0, 0, 0, 0]}
        rotulo = no["descricao"] or no["texto"]
        if cursos_guardados.proibido(no) or no["id"].startswith("headlessui-popover") or rotulo.startswith("ZIP"):
            self.proibidos.append(rotulo or no["id"])
        elif self.no_produto:
            if rotulo == "Continuar assistindo":
                self.ir(self.aberta)
            elif rotulo == "Mostrar em lista":
                self.em_lista = True
            elif "Progresso do módulo" in rotulo:
                numero = int(rotulo.split()[0])
                self.toques_nos_modulos.append(numero)
                self.modulos_abertos ^= {numero}      # tocado de novo, o módulo fecha
        elif self.tela is _tela_das_abas and rotulo in ("Aulas", "Conteúdo", "Comentários"):
            self.na_aba, self.nos_comentarios = rotulo == "Aulas", rotulo == "Comentários"
        elif self.nos_comentarios and no["id"].startswith("headlessui-disclosure-button"):
            if no["id"] in self.surdos:
                self.surdos.remove(no["id"])
            else:
                self.respostas_abertas ^= {no["id"]}      # tocado de novo, o botão as esconde
        elif no["id"].startswith("headlessui-disclosure-button"):
            nome = rotulo.rsplit(" ", 1)[0]
            self.abertos_na_aba ^= {nome}
        elif self.na_aba and rotulo in [aula["nome"] for aula in self.aulas]:
            self.ir(next(i for i, aula in enumerate(self.aulas) if aula["nome"] == rotulo))
        elif rotulo in ("Anterior", "Próximo") or (self.tela is _tela_das_abas and no["classe"] == "Button" and 520 <= y <= 620):
            passo = -1 if rotulo == "Anterior" or (not rotulo and x < 540) else 1
            if self.tem_vizinha(passo):
                self.ir(self.aberta + passo)
        elif rotulo == "Entrar em Tela Cheia":
            self.cheia = True
        elif no["id"].startswith("plyr-seek"):
            self.posicoes[self.aberta] = 0
        elif self.menu:
            linha = next((texto for texto, ponto in MENU_DO_QUADRO[self.menu] if ponto == (x, y)), "")
            self.velocidade = 1 if "Normal" in linha else self.velocidade
            self.menu = "velocidade" if self.menu == "configurações" and linha == "Velocidade" else ""
        elif cursos_guardados.quadro_fechado(self.dump_hierarchy()) and self._no_quadro(x, y) == "a engrenagem":
            self.menu = "configurações"
        elif cursos_guardados.quadro_fechado(self.dump_hierarchy()) and self._no_quadro(x, y):
            if self.barra_do_quadro and self._no_quadro(x, y) == "a ponta da barra" and not self.sem_sessao:
                self.posicoes[self.aberta] = 0
            else:
                # O toque no meio do player liga o som e dá o foco a ele; com o vídeo pausado, só mostra os botões.
                self.tocando = self.tocando or self.sem_sessao
            self.foco, self.sem_sessao = True, False

    def _no_quadro(self, x, y):
        """O lugar do toque no player do quadro fechado, na página ou em tela cheia."""
        x1, y1, x2, y2 = (0, 120, 1080, 2520) if self.cheia else (42, 831, 1039, 1395)
        if not (x1 <= x <= x2 and y1 <= y <= y2):
            return ""
        if abs(x2 - x - 169) <= 12 and abs(y2 - y - 74) <= 12:
            return "a engrenagem"
        return "a ponta da barra" if abs(x - x1 - 64) <= 12 and abs(y2 - y - 152) <= 12 else "o meio"

    def screenshot(self):
        foto = _foto_do_player([42, 831, 1039, 1395], self.em_pe)
        foto.linhas = MENU_DO_QUADRO.get(self.menu, [])
        return foto

    def swipe_points(self, pontos, tempo=None):
        self.arrastos.append(pontos)
        anda = pontos[0][1] - pontos[1][1]
        if anda < 0 and not self.barra:
            self.barra = True      # o 1º puxão para baixo traz a barra do Chrome de volta
        elif anda < 0 and not self.descida:
            self.recarregada += 1  # no alto, o Chrome recarrega a página
        else:
            self.descida = max(0, min(self.descida + anda, self.ate_onde_desce()))

    def ate_onde_desce(self):
        """Quanto a página desce: nos comentários, até 69 px depois do último, como no Motorola."""
        if not self.nos_comentarios:
            return 3000
        meio = 876 if self.aula.get("segundos") else 393
        return max(0, _dos_comentarios(self.aula["comentarios"], self.respostas_abertas, meio + 637)[1] + 69 - PE)

    def press(self, tecla):
        self.teclas.append(tecla)
        if tecla == "back" and self.cheia:
            self.cheia = False


class SiteAntigo(Site):
    """
    O 1º site no visual antigo: as setas das vizinhas não estão na leitura da tela; o vídeo da aula nova começa sozinho, e ele sai da tela
    quando a página desce muito; a aula sem vídeo abre na aba Conteúdo, sem as setas; e, tocada a linha de uma aula, a página fica na
    altura em que estava, sem a barra do endereço, que um puxão curto para baixo traz.
    """
    ALTURA_DA_LISTA, O_VIDEO_SAI = 12000, 4000

    def __init__(self, aulas, aberta=0, **outros):
        self.no_texto = False
        super().__init__(aulas, _tela_antiga, aberta, **outros)

    def ir(self, indice):
        super().ir(indice)
        self.no_texto, self.com_a_barra = not self.aula["segundos"], True
        self.abertos_na_aba = {aula["modulo"].capitalize() for aula in self.aulas}      # a lista vem com todos os módulos abertos

    def dump_hierarchy(self):
        self.leituras += 1
        com_o_player = self.leituras > self.atraso and self.descida < self.O_VIDEO_SAI
        return _tela_antiga(self.aula, self.posicao, self.descida, com_o_player, self.cheia, self.no_texto, self.modulos_da_aba(),
                            self.tocando, [aula["nome"] for aula in self.aulas if not aula["segundos"]], self.com_a_barra)

    def click(self, x, y):
        self.toques.append((x, y))
        xml = self.dump_hierarchy()
        nos = [no for no in cursos_robo._nos(xml) if nova._dentro((x, y), no["caixa"])]
        quadro = cursos_guardados.quadro_do_video(xml)
        if any(no["classe"] == "CheckBox" for no in nos):
            self.proibidos.append("a caixinha")
        elif quadro and nova._dentro((x, y), quadro):
            meio = (quadro[1] + quadro[3]) // 2 + 10
            passo = 0 if abs(y - meio) > 40 else 1 if x >= 1000 else -1 if x <= 80 else 0
            if any("Tela Cheia" in no["texto"] for no in nos):
                self.cheia = True
            elif any(no["id"].startswith("plyr-seek") for no in nos):
                self.posicoes[self.aberta] = 0
            elif passo and self.tem_vizinha(passo):
                self.ir(self.aberta + passo)
            else:
                self.tocando = not self.tocando      # sem a seta, o dedo toca o vídeo
        else:
            rotulo = next((no["texto"] for no in reversed(nos) if no["classe"] == "TextView"), "")
            if rotulo in ("Aulas", "Conteúdo"):
                self.no_texto = rotulo == "Conteúdo"
            elif rotulo in [aula["nome"] for aula in self.aulas]:
                descida, com_a_barra = self.descida, self.com_a_barra
                self.ir(next(i for i, aula in enumerate(self.aulas) if aula["nome"] == rotulo))
                # A página da aula sem vídeo, sem a lista, é curta: ela não fica tão descida.
                self.descida, self.com_a_barra = descida if self.aula["segundos"] else min(descida, 100), com_a_barra

    def swipe_points(self, pontos, tempo=None):
        self.arrastos.append(pontos)
        anda = pontos[0][1] - pontos[1][1]
        if anda < 0 and not self.descida:
            self.recarregada += 1
        self.descida = max(0, min(self.descida + anda, self.ALTURA_DA_LISTA))
        self.com_a_barra = anda < 0 or not self.descida


@pytest.fixture
def site(bm, monkeypatch, tmp_path):
    """O que o cursos_robo faz no celular (o endereço, a mídia, a tela deitada), trocado pelo site de mentira."""
    import celular_robo

    def escrever(d, endereco, pausa):
        d.escritos = getattr(d, "escritos", []) + [endereco]
        if endereco == PRODUTO:
            d.no_produto, d.descida = True, 0
            return True, "", ""
        achada = next((i for i, aula in enumerate(d.aulas) if aula["endereco"] == endereco), None)
        if achada is None:
            return False, "a barra não apareceu", ""
        d.ir(achada)
        return True, "", ""

    def pausar(d, pausa=None):
        d.tocando = False
        return True

    def saida(d, partes):
        if partes == ["input", "keyevent", cursos_robo.TECLAS_DA_MIDIA["tocar"]]:
            d.tocando = True
        elif partes == cursos_robo.DEITAR_A_TELA:
            d.deitada = True
        elif partes == cursos_robo.TRAVAR_EM_PE:
            d.deitada = False
        elif partes[:2] == ["input", "keyevent"]:
            d.do_player.append(partes[2])
            if d.foco and partes[2] in d.aceita:
                if partes[2] == "KEYCODE_F":
                    d.cheia = True
                elif partes[2] == "KEYCODE_DPAD_LEFT":
                    d.posicoes[d.aberta] = max(0, d.posicao - 10)
        return ""
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco", escrever)
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", pausar)
    monkeypatch.setattr(cursos_robo, "_saida", saida)
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: None if d.sem_sessao else {
        "estado": "tocando" if d.tocando else "pausado", "posicao": d.posicao,
        **({"velocidade": d.velocidade} if d.tocando and d.velocidade != 1 else {})})
    monkeypatch.setattr(cursos_robo, "linhas_da_foto", lambda foto: foto.linhas)
    monkeypatch.setattr(cursos_robo, "rotacao_da_tela", lambda d: 1 if d.deitada else 0)
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d: "")
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda d, destino: None)
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    return Site


def _nada(segundos):
    pass


# --- A leitura das telas ---
def test_a_aula_do_site_das_abas_e_lida_pelos_ids():
    xml = _tela_das_abas(AULAS_DAS_ABAS[1], True, True, posicao=248)
    assert cursos_guardados.aula_na_pagina(xml) == {"modulo": "COMECE AQUI", "nome": "Aula dois"}
    assert cursos_guardados.e_a_aula(xml, {"modulo": "Comece aqui", "nome": "Aula dois"})
    assert not cursos_guardados.e_a_aula(xml, {"modulo": "Outro", "nome": "Aula dois"})
    assert cursos_guardados.tem_video(xml) and cursos_guardados.pagina_de_aula(xml)
    # O que falta no player ("-49:10"), e a duração, quando o vídeo ainda não foi tocado ("05:48").
    assert cursos_guardados.tempo_no_player(xml) == (2950, True)
    assert cursos_guardados.tempo_no_player(_tela_das_abas(AULAS_DAS_ABAS[0], False, True)) == (348, False)
    assert cursos_guardados.quadro_do_video(xml) == [0, 267, 1080, 876]
    # A aula de antes à esquerda e a seguinte à direita, na faixa do player; na 1ª e na última, só um dos dois.
    assert cursos_guardados.botao_vizinho(xml) == (1027, 569) and cursos_guardados.botao_vizinho(xml, True) == (52, 569)
    primeira, ultima = _tela_das_abas(AULAS_DAS_ABAS[0], False, True), _tela_das_abas(AULAS_DAS_ABAS[1], True, False)
    assert cursos_guardados.botao_vizinho(primeira) == (1027, 569) and cursos_guardados.botao_vizinho(primeira, True) is None
    assert cursos_guardados.botao_vizinho(ultima, True) == (52, 569) and cursos_guardados.botao_vizinho(ultima) is None
    # A aula sem vídeo não tem nenhum dos dois.
    documento = _tela_das_abas(AULAS_DAS_ABAS[2], True, True)
    assert not cursos_guardados.tem_video(documento) and not cursos_guardados._com_as_vizinhas(documento)
    assert cursos_guardados.botao_vizinho(documento) is None and cursos_guardados.botao_vizinho(documento, True) is None
    # Os anexos: o PDF vem, e o compactado, que pode ser a skill do curso, nunca.
    assert [anexo[0] for anexo in cursos_guardados.anexos_na_tela(documento)] == ["PDF Guia_do_curso.pdf 0.11 MB"]


def test_o_tempo_do_player_por_cima_dos_dados_nao_vira_o_modulo():
    # 26/12/2026: com os controles à vista, a faixa deles desce até o quadro dos dados (o caso do curso 37, às 2h12), e o "00:00" virou o
    # módulo de três aulas do curso 32; o módulo virou o nome delas.
    xml = _xml([_no("WebView", (0, ALTO, LARGURA, PE)), _no("ToggleButton", (10, 925, 99, 1012), "Pause", clicavel=True),
                _no("SeekBar", (107, 941, 225, 994), clicavel=True, rid="plyr-seek-6473"), _no("TextView", (91, 897, 162, 933), "00:00"),
                _no("View", (228, 939, 354, 999), "-09:14"), _no("View", (7, 526, 1071, 613), rid="lesson__navigate"),
                _no("View", (42, 904, 1039, 1112), rid="lesson__metadata"), _no("TextView", (42, 904, 1039, 960), "OS CORTES"),
                _no("TextView", (42, 962, 1039, 1112), "Editando na prática")])
    assert cursos_guardados.aula_na_pagina(xml) == {"modulo": "OS CORTES", "nome": "Editando na prática"}


def test_so_o_link_do_texto_conta_e_nunca_a_aula_da_lista_nem_a_aba():
    aula = AULAS_DAS_ABAS[0]
    assert [texto for texto, _e, _p in cursos_guardados.links_na_tela(_tela_das_abas(aula, False, True))] == aula["links"]
    # Com a aba das aulas aberta, cada aula da lista é um link, e nenhum deles é do texto.
    assert cursos_guardados.links_na_tela(_tela_das_abas(aula, False, True, na_aba_das_aulas=True)) == []
    assert [texto for texto, _e, _p in cursos_guardados.links_na_tela(_tela_do_quadro(AULAS_DO_QUADRO[1], descida=600))] == ["CLIQUE AQUI"]


def test_a_aula_do_site_do_quadro_e_lida_embaixo_do_voltar():
    xml = _tela_do_quadro(AULAS_DO_QUADRO[1])
    assert cursos_guardados.aula_na_pagina(xml) == {"modulo": "MÓDULO DOIS", "nome": "Os cortes"}
    assert cursos_guardados.tem_video(xml) and cursos_guardados.tempo_no_player(xml) is None
    assert cursos_guardados.quadro_do_video(xml) == [42, 831, 1039, 1395]
    assert cursos_guardados.botao_vizinho(xml) == (906, 2269) and cursos_guardados.botao_vizinho(xml, True) == (171, 2269)
    # A aba que a leitura de hoje não abre é anotada; a do texto, não.
    assert cursos_guardados.outras_abas(xml) == ["Materiais"]
    assert cursos_guardados.conta_dos_comentarios(_tela_do_quadro(AULAS_DO_QUADRO[0])) == 2
    # Descida, a página ainda é a de uma aula, mas o nome dela não está à vista.
    descida = _tela_do_quadro(AULAS_DO_QUADRO[1], descida=1500)
    assert cursos_guardados.pagina_de_aula(descida) and cursos_guardados.aula_na_pagina(descida) is None
    # Fora da tela cheia, a página sem a barra do Chrome (o 2º site a esconde) não é a tela cheia.
    assert not cursos_guardados.em_tela_cheia(_tela_do_quadro(AULAS_DO_QUADRO[0], barra=False))


def test_o_nome_cortado_no_alto_da_pagina_descida_nao_diz_a_aula():
    # Com a página descida, o nome da aula fica na leitura da tela com 2 px de altura: ela não está no alto.
    aula = AULAS_DAS_ABAS[0]
    for descida in (0, 500, 640):
        assert cursos_guardados.aula_na_pagina(_tela_das_abas(aula, False, True, descida=descida)), descida
    assert cursos_guardados.aula_na_pagina(_tela_das_abas(aula, False, True, descida=843)) is None
    # E o nome à vista com o player cortado também não é o alto: a gravação sairia sem o vídeo.
    assert cursos_guardados.player_inteiro(_tela_das_abas(aula, False, True))
    assert not cursos_guardados.player_inteiro(_tela_das_abas(aula, False, True, descida=500))


def test_o_endereco_da_aula_sai_da_barra_sem_a_aba_das_aulas():
    aula = dict(AULAS_DAS_ABAS[0], endereco="https://site.exemplo/curso-a/modulo-1/aula-1/classes?club=1234")
    assert cursos_guardados.endereco_na_barra(_tela_das_abas(aula, False, True)) == AULAS_DAS_ABAS[0]["endereco"]
    assert cursos_guardados.endereco_na_barra(_tela_do_quadro(AULAS_DO_QUADRO[0], barra=False)) == ""


DIALOGO = [_no("WebView", (0, ALTO, LARGURA, PE)), _no("AlertDialog", (0, ALTO, LARGURA, PE), rid="headlessui-dialog-v-0-1"),
           _no("Button", (973, 295, 1050, 372), descricao="Fechar", clicavel=True),
           _no("TextView", (42, 600, 1039, 645), "Comece aqui"),
           _no("View", (42, 747, 409, 834), descricao="Acessar", clicavel=True), _no("TextView", (189, 765, 325, 813), "Acessar"),
           _no("View", (0, 1193, 1080, 1380), descricao="1. Comece aqui", clicavel=True),
           _no("CheckBox", (42, 1233, 97, 1288), clicavel=True, rid="v-0-6")]


def test_o_dialogo_do_curso_abre_pelo_botao_dele_e_a_caixinha_nunca_e_tocada():
    class Celular:
        toques = []

        def click(self, x, y):
            self.toques.append((x, y))
    xml, celular = _xml(DIALOGO), Celular()
    assert cursos_guardados._botao_que_abre(xml) == (225, 790)
    assert cursos_guardados._tocar(celular, xml, (225, 790)) and celular.toques == [(225, 790)]
    assert not cursos_guardados._tocar(celular, xml, (69, 1260))
    assert cursos_guardados._botao_que_abre(_tela_das_abas(AULAS_DAS_ABAS[0], False, True)) is None
    # A aula que já foi aberta uma vez muda o nome do botão.
    assert cursos_guardados._botao_que_abre(xml.replace("Acessar", "Retomar")) == (225, 790)


def test_o_que_nunca_e_tocado_e_a_barra_de_baixo_por_cima_do_campo():
    class Celular:
        toques = []

        def click(self, x, y):
            self.toques.append((x, y))
    # O campo do comentário por baixo da barra: o dedo pega o Próximo, que está por cima.
    xml, celular = _tela_do_quadro(AULAS_DO_QUADRO[0], campo_em=2200), Celular()
    assert cursos_guardados._tocar(celular, xml, cursos_guardados.botao_vizinho(xml))
    assert celular.toques == [(906, 2269)]
    for ponto in ((640, 1488), (648, 2244), (648, 2300), (900, 2210)):    # o Concluir, a marca da aula, o rótulo dela e o campo
        assert not cursos_guardados._tocar(celular, xml, ponto), ponto
    # A estrela do 1º site é um botão sem nome dentro do quadro das ações.
    das_abas = _tela_das_abas(AULAS_DAS_ABAS[0], False, True)
    assert not cursos_guardados._tocar(celular, das_abas, (995, 1173))
    assert not cursos_guardados._tocar(celular, das_abas, None) and not cursos_guardados._tocar(celular, "", (5, 5))
    assert len(celular.toques) == 1


# --- As entradas, só no banco ---
def _cifrar(chave, dados):
    from cryptography.fernet import Fernet
    return Fernet(chave).encrypt(json.dumps(dados).encode()).decode()


ENTRADAS = {"32": {"guardado": 2, "entradas": [AULAS_DAS_ABAS[1]["endereco"]], "aulas": 3},
            "38": {"guardado": 3, "entradas": [AULAS_DO_QUADRO[0]["endereco"]], "duracoes": {"Boas-vindas": 95, "Os cortes": 688}}}


def _com_as_entradas(entradas=None):
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    return cursos_guardados.guardar_as_entradas(_cifrar(chave, entradas or ENTRADAS), chave)


def test_as_entradas_cifradas_sao_conferidas_e_o_curso_que_nao_veio_fica(bm):
    from cryptography.fernet import Fernet
    assert _com_as_entradas() == {32: 1, 38: 1}
    assert _com_as_entradas({"32": {"guardado": 2, "entradas": [a["endereco"] for a in AULAS_DAS_ABAS[:2]]}}) == {32: 2}
    guardadas = cursos_guardados.entradas_dos_cursos()
    assert set(guardadas) == {"32", "38"} and len(guardadas["32"]["entradas"]) == 2 and guardadas["38"]["duracoes"]["Os cortes"] == 688
    chave = Fernet.generate_key()
    boa = ENTRADAS["32"]
    for errada, porque in (
            ({}, "nenhum curso"), ({"26": boa}, "vão de 32 a 40"), ({"32": dict(boa, entradas=[])}, "de 1 a"),
            ({"32": dict(boa, entradas=["http://site.exemplo/curso"])}, "de 1 a"), ({"32": dict(boa, guardado=0)}, "número dele"),
            ({"32": dict(boa, duracoes={"Aula": 0})}, "duração"), ({"32": dict(boa, aulas=-1)}, "conta de aulas"),
            ({"32": dict(boa, paginas=["site.exemplo"])}, "página para olhar")):
        with pytest.raises(cursos_guardados.EntradasRecusadas, match=porque):
            cursos_guardados.guardar_as_entradas(_cifrar(chave, errada), chave)
    with pytest.raises(cursos_guardados.EntradasRecusadas, match="não abre"):
        cursos_guardados.guardar_as_entradas(_cifrar(Fernet.generate_key(), ENTRADAS), chave)
    assert cursos_guardados.entradas_dos_cursos() == guardadas


def test_o_comando_das_entradas_do_workflow_diz_so_as_contagens(bm, monkeypatch, capsys):
    from cryptography.fernet import Fernet
    import registro_privado
    chave = Fernet.generate_key()
    monkeypatch.setattr(registro_privado, "chave", lambda: chave)
    assert cursos_robo.main(["aulas", "entradas", _cifrar(chave, ENTRADAS)]) == 0
    assert capsys.readouterr().out.strip() == "Entradas guardadas: curso 32: 1, curso 38: 1."
    assert cursos_robo.main(["aulas", "entradas", "lixo"]) == 2
    saida = capsys.readouterr().out
    assert "não abre com a chave" in saida and "exemplo" not in saida


# --- A lista das aulas ---
def test_a_lista_sai_de_andar_da_primeira_a_ultima_com_o_player_que_demora(site):
    # O player chega 2 leituras depois da página: sem a espera, a aula em vídeo ficaria como um texto.
    d = site(AULAS_DAS_ABAS, _tela_das_abas, atraso=2)
    d.posicoes[1] = 248
    aulas, porque, modulos = cursos_guardados.andar(d, 32, AULAS_DAS_ABAS[1]["endereco"], _nada)
    assert modulos == [("Comece aqui", 2), ("Os documentos", 1)]
    assert porque == "" and [(aula["nome"], aula["tipo"], aula.get("segundos")) for aula in aulas] == [
        ("Aula um", nova.VIDEO, 348), ("Aula dois", nova.VIDEO, 3198), ("O guia", nova.DOCUMENTO, None)]
    assert [aula["endereco"] for aula in aulas] == [aula["endereco"] for aula in AULAS_DAS_ABAS]
    # O vídeo que começa sozinho com a página fica pausado, e nada do que marca a aula é tocado.
    assert not d.tocando and d.proibidos == [] and d.recarregada == 0


def test_a_lista_do_site_do_quadro_traz_a_barra_do_endereco_e_as_duracoes_da_lista_dele(site):
    d = site(AULAS_DO_QUADRO, _tela_do_quadro, barra=False)
    aulas, porque, modulos = cursos_guardados.andar(d, 38, AULAS_DO_QUADRO[0]["endereco"], _nada, {"boas-vindas": 95, "os cortes": 688})
    assert modulos == []            # este site não tem a aba das aulas
    assert porque == "" and [aula["segundos"] for aula in aulas] == [95, 688]
    assert [aula["endereco"] for aula in aulas] == [aula["endereco"] for aula in AULAS_DO_QUADRO]
    assert "abas" not in aulas[0] and aulas[1]["abas"] == ["Materiais"]
    assert d.proibidos == [] and d.recarregada == 0


def test_a_lista_so_fica_guardada_com_a_conta_do_site_e_nenhuma_fica_de_fora(site):
    # No site sem a aba das aulas nem a página do produto, a conta é a que veio com as entradas.
    _com_as_entradas({"38": dict(ENTRADAS["38"], aulas=4)})
    lida, texto = cursos_guardados.preparar_a_lista(site(AULAS_DO_QUADRO, _tela_do_quadro), 38, _nada)
    assert not lida and texto == "a lista do curso 38 não bateu: 2 aula(s), e o site diz 4" and cursos_robo.lista_do_curso(38) == []
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    _com_as_entradas()
    lida, texto = cursos_guardados.preparar_a_lista(d, 32, _nada)
    assert lida and texto == "curso 32: 3 aula(s) (2 vídeo, 1 documento), 59 min de vídeo por gravar"
    # Relida, a lista mantém o check, e só conta os minutos do que falta gravar.
    cursos_robo.conferir_as_aulas(32, [1])
    lida, texto = cursos_guardados.preparar_a_lista(d, 32, _nada)
    assert cursos_robo.lista_do_curso(32)[0]["vista_em"] and "3 aula(s)" in texto and texto.endswith(", 53 min de vídeo por gravar")
    # Sem as entradas, a lista não sai, e o porquê diz o que falta.
    lida, texto = cursos_guardados.preparar_a_lista(d, 34, _nada)
    assert not lida and cursos_guardados.SEM_AS_ENTRADAS in texto


def _video(nome, segundos, **mais):
    aula = {"modulo": "M", "nome": nome, "tipo": nova.VIDEO, "segundos": segundos, "endereco": "https://site.exemplo/v?club=1"}
    return dict(aula, **mais)


def test_o_video_que_outro_produto_ja_tem_e_gravado_de_novo(bm):
    """31/12/2026, às 16h00: "As outras 7 parecem repetidas não, você vai assistir tudo, é para assistir tudo"."""
    _com_as_entradas({numero: ENTRADAS["32"] for numero in ("32", "33")})
    cursos_guardados.guardar_a_lista(32, [_video("Passo a passo", 6592), _video("Dica", 300)])
    cursos_robo.conferir_as_aulas(32, [1, 2])
    cursos_guardados.guardar_a_lista(33, [_video("Passo a passo", 6592), _video("Só daqui", 700)])
    assert cursos_guardados.aula_por_gravar() == (33, 1)
    # A marca de repetida que a regra de antes deixou na lista guardada não segura mais a aula.
    cursos_robo._mudar_o_curso(33, lambda curso: curso["lista"][0].update({nova.FORA: True}))
    assert cursos_guardados.aula_por_gravar() == (33, 1)


def test_duas_aulas_de_mesmo_nome_no_mesmo_modulo_ficam_cada_uma_com_as_suas_marcas(bm):
    """Lida a lista de novo, a que falta gravar não passa por gravada só porque a de mesmo nome já foi (01/01/2027)."""
    _com_as_entradas({"32": ENTRADAS["32"]})
    lidas = [_video("Recado", 300), _video("Outra", 60), _video("Recado", 90)]
    cursos_guardados.guardar_a_lista(32, lidas)
    cursos_robo.anotar_a_aula_gravada(32, 3)
    cursos_guardados.guardar_a_lista(32, lidas)
    assert [bool(aula.get("gravada_em")) for aula in cursos_robo.lista_do_curso(32)] == [False, False, True]
    assert cursos_guardados.aula_por_gravar() == (32, 1)


def test_a_pagina_do_produto_da_as_duracoes_e_a_conta_e_abre_a_aula_pelo_botao(site):
    d = site(AULAS_DO_QUADRO, _tela_do_quadro, aberta=1)
    duracoes, total = cursos_guardados.ler_as_duracoes(d, 38, PRODUTO, _nada)
    assert total == 4 and duracoes == {"boas-vindas": 95, "os cortes": 688, "ao vivo": 3727, "os sons": 999}
    # Cada módulo fechado é aberto uma vez, e o que já vem aberto (o 1º) não é tocado, porque o toque o fecharia.
    assert d.toques_nos_modulos == [2, 3] and d.proibidos == [] and d.recarregada == 0
    # Na página de uma aula, nada a ler; e a página do produto abre a aula pelo Continuar assistindo.
    assert cursos_guardados.ler_as_duracoes(d, 38, AULAS_DO_QUADRO[0]["endereco"], _nada) == ({}, None)
    assert cursos_guardados.abrir_o_endereco(d, 38, PRODUTO, _nada) == "" and d.aberta == 0 and not d.no_produto


def test_o_modulo_cortado_no_pe_da_pagina_espera_a_rolagem():
    fechados = cursos_guardados._modulos_por_abrir(_tela_do_produto(MODULOS_DO_PRODUTO, {1}, True), set())
    assert fechados == []                                       # o 2º começa a 7 px do pé da página
    fechados = cursos_guardados._modulos_por_abrir(_tela_do_produto(MODULOS_DO_PRODUTO, {1}, True, descida=600), set())
    assert [numero for numero, _ponto in fechados] == ["2", "3"]
    assert cursos_guardados._modulos_por_abrir(_tela_do_produto(MODULOS_DO_PRODUTO, {1}, True, descida=600), {"2", "3"}) == []


def test_a_lista_do_produto_confere_a_conta_da_pagina_dele(site, monkeypatch):
    d = site(AULAS_DO_QUADRO, _tela_do_quadro)
    _com_as_entradas({"38": {"guardado": 3, "entradas": [PRODUTO]}})
    lida, texto = cursos_guardados.preparar_a_lista(d, 38, _nada)
    assert not lida and texto == "a lista do curso 38 não bateu: 2 aula(s), e o site diz 4"
    # A que não bateu fica à parte e vai no pacote, para o Claude ver qual aula falta; a que bate a tira.
    a_parte = cursos_robo.mapa_para_o_claude()["cursos"]["38"]["lista_sem_bater"]["lista"]
    assert cursos_robo.lista_do_curso(38) == [] and [aula["nome"] for aula in a_parte] == ["Boas-vindas", "Os cortes"]
    monkeypatch.setattr(cursos_guardados, "conteudos_do_produto", lambda xml: 2)
    lida, texto = cursos_guardados.preparar_a_lista(d, 38, _nada)
    assert lida and [aula["segundos"] for aula in cursos_robo.lista_do_curso(38)] == [95, 688]
    assert texto == "curso 38: 2 aula(s) (2 vídeo), 13 min de vídeo por gravar, 1 com outra aba além do texto"
    assert "lista_sem_bater" not in cursos_robo.mapa_para_o_claude()["cursos"]["38"]


def test_as_entradas_de_um_produto_somam_as_aulas_sem_repetir(site):
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    _com_as_entradas({"32": dict(ENTRADAS["32"], entradas=[AULAS_DAS_ABAS[0]["endereco"], AULAS_DAS_ABAS[2]["endereco"]])})
    assert cursos_guardados.preparar_a_lista(d, 32, _nada)[0] and len(cursos_robo.lista_do_curso(32)) == 3


def test_a_aula_que_o_site_abre_descida_ate_o_nome_sobe_e_entra_na_lista(site):
    # 25/12/2026, às 23h51: a única aula do curso 35, um PDF, abriu com o nome no alto da tela e o módulo escondido, e a lista não saiu.
    d = site(AULAS_DAS_ABAS, _tela_das_abas, abre_em=212)
    d.ir(2)
    assert cursos_guardados.aula_na_pagina(d.dump_hierarchy()) is None and cursos_guardados._descida(d.dump_hierarchy())
    _com_as_entradas({"32": dict(ENTRADAS["32"], entradas=[AULAS_DAS_ABAS[2]["endereco"]])})
    lida, _texto_dela = cursos_guardados.preparar_a_lista(d, 32, _nada)
    assert lida and [aula["nome"] for aula in cursos_robo.lista_do_curso(32)] == [aula["nome"] for aula in AULAS_DAS_ABAS]
    assert d.recarregada == 0
    # Com o alto à vista, na tela cheia ou fora de uma aula, não há o que subir.
    for tela in (_tela_das_abas(AULAS_DAS_ABAS[0], False, True), _tela_das_abas(AULAS_DAS_ABAS[0], False, True, cheia=True),
                 _tela_do_quadro(AULAS_DO_QUADRO[0]), _tela_do_produto(MODULOS_DO_PRODUTO, {1}, True, 0)):
        assert not cursos_guardados._descida(tela)
    assert cursos_guardados._descida(_tela_do_quadro(AULAS_DO_QUADRO[0], descida=1500))


COM_O_VAZIO = AULAS_DAS_ABAS + [
    {"modulo": "O MÓDULO DO FIM", "nome": f"Do fim {vez}", "segundos": 60 + vez,
     "endereco": f"https://site.exemplo/curso-a/modulo-4/aula-{vez}?club=1234"} for vez in range(1, 4)]


def test_o_modulo_depois_do_vazio_entra_na_lista_pela_aba_das_aulas(site):
    # 26/12/2026, às 0h08: a lista do curso 37 parou na 25ª das 33 aulas, porque o botão da seguinte não passa por um módulo "0/0".
    d = site(COM_O_VAZIO, _tela_das_abas, aberta=1, vazios={3: "Ainda sem aulas"})
    _com_as_entradas({"32": dict(ENTRADAS["32"], aulas=0)})
    lida, _dela = cursos_guardados.preparar_a_lista(d, 32, _nada)
    assert lida and [aula["nome"] for aula in cursos_robo.lista_do_curso(32)] == [aula["nome"] for aula in COM_O_VAZIO]
    assert d.proibidos == [] and d.recarregada == 0
    # A entrada depois do vazio: os módulos de antes entram do mesmo jeito, e a lista fica na ordem da aba.
    d = site(COM_O_VAZIO, _tela_das_abas, vazios={3: "Ainda sem aulas"})
    aulas, porque, modulos = cursos_guardados.andar(d, 32, COM_O_VAZIO[4]["endereco"], _nada)
    assert porque == "" and [aula["nome"] for aula in aulas] == [aula["nome"] for aula in COM_O_VAZIO]
    assert modulos == [("Comece aqui", 2), ("Os documentos", 1), ("Ainda sem aulas", 0), ("O módulo do fim", 3)]


def _do_curso_antigo(vezes=(3, 5, 2), sem_video=(), compridos=()):
    aulas = []
    for m, quantas in enumerate(vezes, 1):
        modulo = f"Módulo {m}" + (" de nome comprido demais para a linha" if m in compridos else "")
        for a in range(1, quantas + 1):
            nome = f"Aula {m}.{a}"
            aulas.append({"modulo": modulo, "nome": nome, "segundos": None if nome in sem_video else 60 * m + a,
                          "endereco": f"https://site.exemplo.com/course/premium/1?mod={m}&lesson={a}&sec=9", "textos": [f"O texto da {nome}."]})
    return aulas


def test_a_aula_do_visual_antigo_e_lida_sem_os_ids():
    """31/12/2026, 19h59: a lista do curso 40 parou em "a página da aula não chegou", com a aula certa na tela."""
    aula = _do_curso_antigo()[1]
    modulos = [("Módulo 1", 3, ["Aula 1.1", "Aula 1.2", "Aula 1.3"]), ("Módulo 2", 5, [f"Aula 2.{n}" for n in range(1, 6)])]
    xml = _tela_antiga(aula, modulos=modulos)
    assert cursos_guardados.aula_na_pagina(xml) == {"modulo": "Módulo 1", "nome": "Aula 1.2"} and cursos_guardados.pagina_de_aula(xml)
    assert cursos_guardados.quadro_do_video(xml) == [0, 435, 1080, 1062] and cursos_guardados.tempo_no_player(xml) == (62, False)
    assert cursos_guardados.botao_vizinho(xml) == (1040, 758) and cursos_guardados.botao_vizinho(xml, para_tras=True) == (40, 758)
    # Com o vídeo tocando, a barra dele sai do lugar, e as setas continuam no mesmo.
    assert cursos_guardados.botao_vizinho(_tela_antiga(aula, modulos=modulos, tocando=True)) == (1040, 758)
    assert [(nome, total) for nome, total, _caixa in cursos_guardados.modulos_da_aba(xml)] == [("Módulo 1", 3)]
    assert [(modulo, nome) for modulo, nome, _ponto in cursos_guardados.aulas_da_aba(xml)] == [("Módulo 1", "Aula 1.1"), ("Módulo 1", "Aula 1.2")]
    # Com a lista descida, só conta o que está embaixo do vídeo preso no alto: o toque nas outras linhas seria dele.
    descida = _tela_antiga(aula, modulos=modulos, descida=1000)
    quadro = cursos_guardados.quadro_do_video(descida)
    linhas = cursos_guardados.aulas_da_aba(descida, "O de cima")
    assert quadro == [0, 288, 1080, 915] and linhas and all(ponto[1] > quadro[3] for _modulo, _nome, ponto in linhas)
    assert linhas[0][:2] == ("O de cima", "Aula 1.2") and ("Módulo 2", "Aula 2.1") in [linha[:2] for linha in linhas]
    # A página do visual novo e a tela cheia dele não são a do antigo.
    assert not cursos_guardados._do_antigo(cursos_guardados._nos(_tela_das_abas(AULAS_DAS_ABAS[0], False, True)))
    assert cursos_guardados.textos_da_pagina(_tela_antiga(aula, no_texto=True)) == ["Módulo 1", "Aula 1.2", "O texto da Aula 1.2."]
    assert cursos_guardados.links_na_tela(_tela_antiga(aula, no_texto=True)) == []


@pytest.mark.parametrize("sem_seta", [(), {3: "Vazio", 8: "Outro vazio"}])
def test_a_lista_do_visual_antigo_sai_das_setas_e_bate_com_a_conta(site, sem_seta):
    d = SiteAntigo(_do_curso_antigo(), aberta=1, vazios=sem_seta, atraso=1)
    _com_as_entradas({"40": {"guardado": 2, "entradas": [d.aulas[1]["endereco"]], "aulas": 0, "paginas": [], "duracoes": {}}})
    lida, detalhe = cursos_guardados.preparar_a_lista(d, 40, _nada)
    assert lida, detalhe
    lista = cursos_robo.lista_do_curso(40)
    assert [(a["modulo"], a["nome"], a["endereco"], a["segundos"]) for a in lista] == [
        (a["modulo"], a["nome"], a["endereco"], a["segundos"]) for a in d.aulas]
    assert not d.proibidos and not d.tocando


def test_a_lista_do_visual_antigo_vai_ate_o_pe_da_pagina(site):
    """
    31/12/2026, às 21h30: a lista do curso 40 não bateu (114 aulas andadas, e a conta em 23). Com a página descida, o vídeo sai da tela, e a
    lista deixava de ser reconhecida depois dos dois primeiros módulos; a aula que não é vídeo, que vem sem a miniatura e abre na outra aba,
    parava as setas; e a de um módulo de nome curto, que fica na linha do Início, tinha o próprio nome como o módulo.
    """
    aulas = _do_curso_antigo((3, 20, 7, 8, 2), sem_video=("Aula 3.7", "Aula 5.1", "Aula 5.2"), compridos=(1, 4))
    aulas[29]["anexos"] = [("A lista de sites.pdf", "0.03 MB")]
    d = SiteAntigo(aulas, aberta=1, vazios={30: "Vazio"}, atraso=1)
    _com_as_entradas({"40": {"guardado": 2, "entradas": [aulas[1]["endereco"]], "aulas": 0, "paginas": [], "duracoes": {}}})
    lida, detalhe = cursos_guardados.preparar_a_lista(d, 40, _nada)
    assert lida, detalhe
    lista = cursos_robo.lista_do_curso(40)
    assert [(a["modulo"], a["nome"], a["endereco"], a.get("segundos")) for a in lista] == [
        (a["modulo"], a["nome"], a["endereco"], a["segundos"]) for a in aulas]
    assert [a["nome"] for a in lista if a["tipo"] == cursos_guardados.DOCUMENTO] == ["Aula 3.7"]
    assert not d.proibidos and not d.tocando and d.recarregada == 0


def test_o_anexo_do_visual_antigo_sao_so_textos():
    """31/12/2026, às 22h04: a aula que é um PDF, no curso 40, tem o nome e o tamanho dele sem botão nenhum na leitura da tela."""
    aula = dict(_do_curso_antigo()[0], segundos=None, textos=[], anexos=[("A lista de sites.pdf", "0.03 MB"), ("O pacote.zip", "4.1 MB")])
    assert cursos_guardados.anexos_na_tela(_tela_antiga(aula, no_texto=True)) == [
        ("A lista de sites.pdf", True, (611, 1727), "A lista de sites.pdf 0.03 MB"), ("O pacote.zip", False, (611, 1907), "O pacote.zip 4.1 MB")]
    d = SiteAntigo([aula])
    assert cursos_guardados._tocar(d, d.dump_hierarchy(), (611, 1727)) and d.toques == [(611, 1727)]


@pytest.mark.parametrize("tela", ["antiga", "das abas"])
def test_a_aula_da_lista_que_nao_abre_recusa_a_leitura(site, monkeypatch, tela):
    """Sem a conta dos módulos, a lista sem a aula que não abriu valeria como inteira: o curso 40 não diz em lugar nenhum quantas tem."""
    aulas = _do_curso_antigo((2, 3), sem_video=("Aula 2.2",))
    d = SiteAntigo(aulas, aberta=0, atraso=1) if tela == "antiga" else site(aulas, _tela_das_abas)
    monkeypatch.setattr(type(d), "ir", lambda self, indice, ir=type(d).ir: ir(self, indice) if aulas[indice]["nome"] != "Aula 2.3" else None)
    _com_as_entradas({"40": {"guardado": 2, "entradas": [aulas[0]["endereco"]], "aulas": 0, "paginas": [], "duracoes": {}}})
    lida, detalhe = cursos_guardados.preparar_a_lista(d, 40, _nada)
    assert not lida and cursos_guardados.AULA_DA_LISTA_FECHADA in detalhe and not cursos_robo.lista_do_curso(40)
    parada = cursos_robo.mapa_das_aulas()["cursos"]["40"]["lista_sem_bater"]["lista"]
    assert [a["nome"] for a in parada] == ["Aula 1.1", "Aula 1.2", "Aula 2.1", "Aula 2.2"]


def _do_modulo(modulo, nomes):
    """As aulas de um módulo pelo nome: as que começam por V têm vídeo, e as outras são um documento."""
    return [{"modulo": modulo, "nome": nome, "endereco": f"https://site.exemplo/curso-b/{modulo[-1]}/{nome.replace(' ', '-')}?club=1",
             **({"segundos": 60} if nome.startswith("V") else {"textos": ["O texto"]})} for nome in nomes]


def test_a_aula_ja_lida_no_caminho_nao_encerra_a_lista(site):
    # 26/12/2026, às 2h07 e às 2h12: nos cursos 34 e 37, a volta à 1ª aula parou no meio, o módulo que faltava levou a uma aula já lida, e
    # a leitura acabou ali, sem os módulos de depois de um vazio e sem a conta da aba.
    aulas = [aula for letra in "ABCDEF" for aula in _do_modulo(f"MÓDULO {letra}", [f"V{letra}1", f"V{letra}2"])]
    d = site(aulas, _tela_das_abas, vazios={8: "Ainda sem aulas"})
    d.sem_anterior = {5}
    lidas, porque, modulos = cursos_guardados.andar(d, 34, aulas[6]["endereco"], _nada)
    assert porque == "" and [aula["nome"] for aula in lidas] == [aula["nome"] for aula in aulas]
    assert sum(total for _nome, total in modulos) == 12 and d.proibidos == [] and d.recarregada == 0


def test_a_aula_sem_video_no_meio_do_modulo_nao_esconde_as_outras(site):
    # A aula sem vídeo do 1º site não tem o botão da de antes nem o da seguinte: as outras do módulo dela saem da aba Aulas.
    aulas = (_do_modulo("MÓDULO A", ["V1", "Guia 1", "V2", "Guia 2", "V3"]) + _do_modulo("MÓDULO B", ["Guia 3", "Guia 4", "V4"])
             + _do_modulo("MÓDULO C", [f"Folha {vez}" for vez in range(1, 25)]) + _do_modulo("MÓDULO D", ["V5", "Guia 5"]))
    for entrada in (0, 2, 3, 7, 20, len(aulas) - 1):
        d = site(aulas, _tela_das_abas, vazios={5: "Ainda sem aulas"})
        lidas, porque, modulos = cursos_guardados.andar(d, 33, aulas[entrada]["endereco"], _nada)
        assert porque == "" and [aula["nome"] for aula in lidas] == [aula["nome"] for aula in aulas], entrada
        assert modulos == [("Módulo a", 5), ("Ainda sem aulas", 0), ("Módulo b", 3), ("Módulo c", 24), ("Módulo d", 2)]
        assert d.proibidos == [] and d.recarregada == 0


def test_a_volta_a_primeira_aula_espera_os_botoes_que_chegam_com_o_player(site):
    aulas = _do_modulo("MÓDULO A", ["V1", "V2", "V3", "V4"])
    d = site(aulas, _tela_das_abas, atraso=2)
    lidas, porque, _modulos = cursos_guardados.andar(d, 34, aulas[3]["endereco"], _nada)
    assert porque == "" and [aula["nome"] for aula in lidas] == ["V1", "V2", "V3", "V4"]
    assert d.abertas[-7:] == [3, 2, 1, 0, 1, 2, 3]        # até a 1ª e de volta, só pelos botões


def test_a_conta_da_aba_do_curso_vale_mais_que_a_que_veio_com_as_entradas(site, monkeypatch):
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    _com_as_entradas({"32": dict(ENTRADAS["32"], aulas=7)})       # contada errado de fora
    assert cursos_guardados.preparar_a_lista(d, 32, _nada)[0]
    # A aula que o site conta e não mostra continua barrando a lista.
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    d.a_mais = 1
    lida, porque = cursos_guardados.preparar_a_lista(d, 32, _nada)
    assert not lida and porque == "a lista do curso 32 não bateu: 3 aula(s), e o site diz 4"
    # Sem os botões das vizinhas, as aulas saem só da aba.
    monkeypatch.setattr(cursos_guardados, "_para_a_vizinha", lambda d, pausa, para_tras=False: "")
    assert cursos_guardados.preparar_a_lista(site(AULAS_DAS_ABAS, _tela_das_abas), 32, _nada)[0]


# --- O caminho até cada aula ---
def _com_a_lista(site, aulas, tela, numero, **outros):
    d = site(aulas, tela, **outros)
    cursos_guardados.guardar_a_lista(numero, [
        {"modulo": aula["modulo"], "nome": aula["nome"], "endereco": aula["endereco"],
         "tipo": nova.VIDEO if aula.get("segundos") else nova.DOCUMENTO if aula.get("anexos") else nova.PUBLICACAO,
         **({"segundos": aula["segundos"]} if aula.get("segundos") else {})} for aula in aulas])
    return d


def test_a_aula_seguinte_abre_pelo_botao_e_a_outra_pelo_endereco(site):
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32)
    assert cursos_guardados.ir_para_a_aula(d, 32, 2, _nada) == (True, "") and d.aberta == 1 and not hasattr(d, "escritos")
    assert cursos_guardados.ir_para_a_aula(d, 32, 1, _nada) == (True, "") and d.aberta == 0
    assert d.escritos == [AULAS_DAS_ABAS[0]["endereco"]]
    # A que já está na tela, com a página descida, volta ao alto antes, sem recarregar.
    d.descida = 500
    assert cursos_guardados.ir_para_a_aula(d, 32, 1, _nada) == (True, "") and d.descida == 0 and d.recarregada == 0
    assert cursos_guardados.ir_para_a_aula(d, 32, 9, _nada) == (False, cursos_robo.FORA_DA_LISTA)
    assert not d.tocando


def test_a_sessao_vencida_recebe_o_acesso_uma_vez_e_segue_na_aula_pedida(site, monkeypatch):
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32, aberta=2)
    _com_as_entradas()
    vencida, logins = [True], []
    ler = d.dump_hierarchy
    monkeypatch.setattr(d, "dump_hierarchy", lambda: _xml([_no("WebView", (0, ALTO, LARGURA, PE))]) if vencida[0] else ler(),
                        raising=False)
    monkeypatch.setattr(cursos_guardados, "_pede_login", lambda xml: vencida[0])

    escrever, sempre_pede, volta_a_outra = cursos_robo.escrever_o_endereco, [False], [False]

    def escrito(celular, endereco, pausa):
        vencida[0] = vencida[0] or sempre_pede[0]
        return escrever(celular, endereco, pausa)
    monkeypatch.setattr(cursos_robo, "escrever_o_endereco", escrito)

    def entrar(celular, numero, pausa):
        logins.append(numero)
        vencida[0] = len(logins) > passa[0]
        if volta_a_outra[0]:
            celular.ir(2)
        return not vencida[0], ""
    monkeypatch.setattr(cursos_guardados, "_entrar", entrar)
    passa = [1]
    # O próprio site volta à aula pedida: o endereço não é escrito de novo, porque o curso 37 pede o login a cada abertura (28/12/2026,
    # às 6h21).
    sempre_pede[0] = True
    assert cursos_guardados.ir_para_a_aula(d, 32, 1, _nada) == (True, "") and logins == [32] and len(d.escritos) == 1
    # O site que volta a outra página depois do login: aí, sim, o endereço vai de novo.
    sempre_pede[0], volta_a_outra[0], vencida[0] = False, True, True
    logins.clear()
    d.ir(2)
    assert cursos_guardados.ir_para_a_aula(d, 32, 1, _nada) == (True, "") and logins == [32] and len(d.escritos) == 3
    # O login que não passa para ali, sem insistir.
    passa[0], vencida[0] = 0, True
    logins.clear()
    d.ir(2)
    assert cursos_guardados.ir_para_a_aula(d, 32, 1, _nada) == (False, cursos_guardados.SEM_O_LOGIN) and logins == [32]


def test_o_login_usa_o_acesso_do_curso_guardado_de_cada_site(site, monkeypatch):
    _com_as_entradas()
    pedidos = []
    monkeypatch.setattr(cursos_robo, "entrar_no_curso",
                        lambda d, escrever, achar, pausa, numero=None: (pedidos.append(numero), (True, ""))[1])
    assert cursos_guardados._entrar(object(), 32, _nada)[0] and cursos_guardados._entrar(object(), 38, _nada)[0]
    assert pedidos == [2, 3]


# --- A página da aula ---
@pytest.fixture
def paginas(site, monkeypatch):
    """Os links e os downloads de mentira, anotados."""
    feito = {"links": [], "baixados": []}

    def abrir(d, pasta, achados, pausa, vigiar, memoria=False, e_a_aula=None):
        assert e_a_aula(d.dump_hierarchy())
        feito["links"] += achados
        return [{"texto": texto, "endereco": endereco, "telas": 1} for texto, endereco in achados], ""

    def trazer(d, pasta, numero, pausa):
        feito["baixados"].append(numero)
        with open(os.path.join(pasta, f"documento_{numero}.pdf"), "wb") as saida:
            saida.write(b"pdf")
        return f"documento_{numero}.pdf", 3, ""
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", abrir)
    monkeypatch.setattr(cursos_robo, "endereco_do_link", lambda d, ponto, pausa: "https://exemplo.com/pelo-menu")
    monkeypatch.setattr(cursos_robo, "trazer_o_baixado", trazer)
    monkeypatch.setattr(cursos_robo, "marcar_antes_de_baixar", lambda d: None)
    monkeypatch.setattr(cursos_robo, "app_da_frente", lambda d: cursos_robo.PACOTE_DO_CHROME)
    monkeypatch.setattr(nova, "_baixar_de_novo_se_pedir", lambda d, pausa: None)
    return feito


def _texto_guardado(pasta):
    with open(os.path.join(pasta, "texto.txt"), encoding="utf-8") as arquivo:
        return arquivo.read()


def test_a_aula_sem_video_fica_guardada_com_o_texto_e_so_o_anexo_que_pode_vir(site, paginas):
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 32, 3, _nada)
    assert info["tipo"] == cursos_robo.SEM_VIDEO and info["anexos"] == 1 and info["documento"]["nome"] == "documento_1.pdf"
    assert paginas["baixados"] == [1] and d.proibidos == []
    texto = _texto_guardado(pasta)
    assert "Baixe o guia" in texto and "Voltar" not in texto
    assert texto.endswith("\nAnexos da aula:\n- PDF Guia_do_curso.pdf 0.11 MB: documento_1.pdf\n") and texto.count("Anexos") == 1
    with open(os.path.join(pasta, "aula.json"), encoding="utf-8") as arquivo:
        assert json.load(arquivo)["aula"] == 3
    assert cursos_guardados.em_numeros(info).endswith("1 anexo(s), 0 de 0 comentário(s)")


def test_a_aba_dos_comentarios_do_site_das_abas_tambem_e_lida(site, paginas):
    # Em 31/12/2026, os produtos de dois cursos já vistos tinham uma 3ª aba, Comentários, que o robô nunca tinha aberto.
    comentarios = [("Pessoa Um", "há 2 dias", "Consegui a primeira venda com a dica da aula"),
                   ("Pessoa Dois da Silva", "há 5 meses", "Onde fica o link? https://exemplo.com/de-aluno"),
                   ("Pessoa Três", "há 1 ano", "Boa aula"), ("Pessoa Quatro", "há 1 ano", "Obrigado")]
    aulas = [{**aula, "comentarios": comentarios if i == 2 else []} for i, aula in enumerate(AULAS_DAS_ABAS)]
    d = _com_a_lista(site, aulas, _tela_das_abas, 33)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 33, 3, _nada)
    texto = _texto_guardado(pasta)
    assert info["comentarios"] == info["comentarios_no_site"] == 4 and info["anexos"] == 1
    assert "Comentário, há 2 dias\nConsegui a primeira venda com a dica da aula\nComentário, há 5 meses" in texto
    for fora in ("Pessoa", "Responder", "Comentar"):
        assert fora not in texto, fora
    assert texto.index("Baixe o guia") < texto.index("Consegui a primeira venda")
    # O endereço que um aluno escreveu não é um link da aula, nada proibido foi tocado e o Chrome não recarregou a página.
    assert not any("de-aluno" in endereco for _texto, endereco in paginas["links"])
    assert d.proibidos == [] and d.recarregada == 0 and not d.nos_comentarios


RESPONDIDOS = [
    ("", "há 9 meses", "Estou gostando", [("Dona do Curso", "há 9 meses", "Que bom que gostou")]),
    ("PESSOA DE NOME MUITO COMPRIDO MESMO", "há cerca de 1 ano", "Já comprei o meu", [("Dona do Curso", "há 9 meses", "Bom estudo")]),
    ("Pessoa Três", "há 9 meses", "Amei"),
    ("Pessoa Quatro", "há 9 meses", "Serve para quem começa agora?",
     [("Dona do Curso", "há 8 meses", "Serve sim"), ("Pessoa Cinco", "há 8 meses", "Eu comecei do zero")]),
    ("Pessoa Seis", "há 10 meses", "Faz duas semanas que posto todo dia", [("Dona do Curso", "há 9 meses", "Continue assim")])]


@pytest.mark.parametrize("com_video", (False, True))
def test_as_respostas_escondidas_embaixo_de_cada_comentario_sao_abertas_uma_vez(site, paginas, com_video):
    # Em 02/01/2027, à 1h31, a aula 5 do curso 34 dizia 17 comentários, e a leitura trouxe 9: as respostas ficam atrás do "1 comentário".
    onde = next(i for i, aula in enumerate(AULAS_DAS_ABAS) if bool(aula.get("segundos")) == com_video)
    aulas = [{**aula, "comentarios": RESPONDIDOS if i == onde else []} for i, aula in enumerate(AULAS_DAS_ABAS)]
    d = _com_a_lista(site, aulas, _tela_das_abas, 33)
    d.surdos = {"headlessui-disclosure-button-v-0-6"}      # este só abre no segundo toque
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 33, onde + 1, _nada)
    texto = _texto_guardado(pasta)
    assert info["comentarios"] == info["comentarios_no_site"] == 10
    assert "\n".join([
        "Comentário, há 9 meses", "Estou gostando", "Resposta, há 9 meses", "Produtor", "Que bom que gostou",
        "Comentário, há cerca de 1 ano", "Já comprei o meu", "Resposta, há 9 meses", "Produtor", "Bom estudo",
        "Comentário, há 9 meses", "Amei", "Comentário, há 9 meses", "Serve para quem começa agora?",
        "Resposta, há 8 meses", "Produtor", "Serve sim", "Resposta, há 8 meses", "Produtor", "Eu comecei do zero",
        "Comentário, há 10 meses", "Faz duas semanas que posto todo dia", "Resposta, há 9 meses", "Produtor", "Continue assim"]) in texto
    for fora in ("Pessoa", "PESSOA", "Dona do Curso", "Responder", "Comentar\n", "1 comentário"):
        assert fora not in texto, fora
    assert len(d.respostas_abertas) == 4 and d.proibidos == [] and d.recarregada == 0 and not d.nos_comentarios


def test_o_nome_cortado_no_pe_da_tela_nao_entra_no_texto():
    # O nome comprido à vista no pé da página, com o "há 9 meses" dele já fora dela: sem a hora, ele parecia mais uma linha do texto.
    aula = {**AULAS_DAS_ABAS[0], "comentarios": [comentario[:3] for comentario in (*RESPONDIDOS[2:], RESPONDIDOS[0], RESPONDIDOS[1])]}
    tela = next(tela for tela in (_tela_das_abas(aula, False, True, descida=d, na_aba_dos_comentarios=True) for d in range(0, 900, 5))
                if "PESSOA DE NOME" in tela and "cerca de 1 ano" not in tela)
    assert cursos_guardados.textos_da_pagina(tela, na_aba_dos_comentarios=True)[-2:] == ["Comentário, há 9 meses", "Estou gostando"]


def test_a_aba_dos_comentarios_vazia_so_diz_a_conta(site, paginas):
    aulas = [{**aula, "comentarios": []} for aula in AULAS_DAS_ABAS]
    d = _com_a_lista(site, aulas, _tela_das_abas, 33)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 33, 3, _nada)
    assert info["comentarios"] == info["comentarios_no_site"] == 0 and "Comentários" not in _texto_guardado(pasta)
    assert "Baixe o guia" in _texto_guardado(pasta) and d.proibidos == [] and not d.nos_comentarios
    # Sem a aba, como nos outros produtos do mesmo site, nada muda.
    assert cursos_guardados.aba_dos_comentarios(_tela_das_abas(AULAS_DAS_ABAS[2], True, False)) == (None, None)


def test_a_pagina_do_quadro_traz_o_texto_os_links_e_os_comentarios_sem_os_nomes(site, paginas):
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 38, 1, _nada, tipo=cursos_robo.PAGINA_DA_VIDEOAULA, aberta=True)
    texto = _texto_guardado(pasta)
    assert info["comentarios"] == info["comentarios_no_site"] == 2
    assert "Comentário, há 4 meses\nesse método me ajudou" in texto and "Comentário, há 3 dias\nobrigado" in texto
    for fora in ("Pessoa Um", "Dono do Curso", "Responder", "Gostei", "Curtida", "Concluir", "NOME_DO_ARQUIVO", "Próximo"):
        assert fora not in texto, fora
    assert d.proibidos == [] and d.toques == []
    d.ir(1)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 38, 2, _nada, aberta=True)
    assert paginas["links"] == [("CLIQUE AQUI", "https://exemplo.com/pelo-menu")] and info["links"] == info["links_abertos"] == 1
    assert "O que a aula ensina" in _texto_guardado(pasta)


def test_dois_clique_aqui_na_mesma_pagina_sao_dois_links(monkeypatch, tmp_path):
    # O nome repetido leva a outro endereço: antes, o segundo era tomado pelo primeiro, já lido.
    aula, segurados = dict(AULAS_DO_QUADRO[1], links=["CLIQUE AQUI", "CLIQUE AQUI", "A planilha"]), []
    enderecos = {}

    def pelo_menu(_d, ponto, _pausa):
        segurados.append(ponto)
        return enderecos.setdefault(ponto, f"https://exemplo.com/{len(enderecos) + 1}")
    monkeypatch.setattr(cursos_robo, "endereco_do_link", pelo_menu)
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda _d, _caminho: None)
    monkeypatch.setattr(cursos_guardados, "_rolar", lambda _d, _pausa, **_: None)

    class Celular:
        def dump_hierarchy(self):
            return _tela_do_quadro(aula, descida=600)
    _textos, links, _telas, _anexos, _ditos = cursos_guardados._ler_a_pagina(Celular(), str(tmp_path), _nada)
    assert links == [("CLIQUE AQUI", "https://exemplo.com/1"), ("CLIQUE AQUI", "https://exemplo.com/2"),
                     ("A planilha", "https://exemplo.com/3")] and len(segurados) == 3


def test_o_material_do_site_do_quadro_tem_o_download_na_ponta_da_linha():
    # Em 28/12/2026, a aula 4 do curso 38 ficou guardada sem o PDF dela: a aba Materiais mostra o nome, o tamanho embaixo e um botão sem
    # texto na ponta, e o robô só conhecia o botão com o nome do arquivo.
    def tela(nome, y=936, barra=2185):
        return _xml([_no("WebView", (0, ALTO, LARGURA, PE)), _no("View", (42, 781, 349, 873), "Materiais 1", clicavel=True),
                     _no("TextView", (147, y, 656, y + 47), nome), _no("TextView", (147, y + 52, 409, y + 100), "PDF - 431.91 KB"),
                     _no("Button", (931, y + 13, 1039, y + 89), descricao="Download", clicavel=True),
                     _no("Button", (115, barra + 32, 228, barra + 140), descricao="Anterior", clicavel=True),
                     _no("Button", (850, barra + 32, 963, barra + 140), descricao="Próximo", clicavel=True)])
    assert cursos_guardados.anexos_na_tela(tela("Material de Apoio - Aula 3.pdf")) == [
        ("Material de Apoio - Aula 3.pdf", True, (985, 987), "Material de Apoio - Aula 3.pdf (PDF - 431.91 KB)")]
    # O compactado só fica anotado, e o Download por baixo da barra do site espera a página andar.
    assert [vem for _nome, vem, _ponto, _texto in cursos_guardados.anexos_na_tela(tela("Presets.zip"))] == [False]
    assert cursos_guardados.anexos_na_tela(tela("Material.pdf", y=2150)) == []


def test_o_endereco_escrito_no_meio_da_frase_tambem_e_um_link(monkeypatch, tmp_path):
    # Nas aulas 16, 18, 20, 22 e 23 do curso 37 (28/12/2026), o guia vinha numa frase, sem ser um link, e não foi lido; na 28, uma linha
    # com dois endereços abriu só o primeiro. O que um aluno escreve nos comentários nunca é aberto.
    frases = ["Guia dos efeitos visuais: https://claude.ai/artifact/guia.", "https://claude.ai/artifact/outro https://exemplo.pro/pedidos",
              "Comentários", "olhem isto https://exemplo.pro/do-aluno"]
    assert cursos_guardados.enderecos_no_texto(frases) == [
        "https://claude.ai/artifact/guia", "https://claude.ai/artifact/outro", "https://exemplo.pro/pedidos"]
    aula = dict(AULAS_DO_QUADRO[1], links=["https://claude.ai/artifact/outro"], textos=frases[:2])
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda _d, _caminho: None)
    monkeypatch.setattr(cursos_guardados, "_rolar", lambda _d, _pausa, **_: None)

    class Celular:
        def dump_hierarchy(self):
            return _tela_do_quadro(aula, descida=600)
    _textos, links, _telas, _anexos, _ditos = cursos_guardados._ler_a_pagina(Celular(), str(tmp_path), _nada)
    assert [endereco for _texto, endereco in links] == ["https://claude.ai/artifact/outro", "https://claude.ai/artifact/guia",
                                                        "https://exemplo.pro/pedidos"]


def test_a_pagina_sem_texto_nem_anexo_nao_fica_guardada(site, paginas, tmp_path):
    vazia = dict(AULAS_DAS_ABAS[1], textos=[])
    d = _com_a_lista(site, [vazia], _tela_das_abas, 32)
    pasta, info = cursos_guardados.guardar_a_aula_sem_video(d, 32, 1, _nada, tipo=cursos_robo.PAGINA_DA_VIDEOAULA, aberta=True)
    assert pasta is None and info["problema"] == cursos_guardados.SEM_O_TEXTO
    guardadas = os.listdir(tmp_path / "aulas") if (tmp_path / "aulas").exists() else []
    assert guardadas == []


def test_a_pagina_vazia_nao_para_a_leitura_das_seguintes_no_explorar(monkeypatch):
    # Em 01/01/2027, doze páginas pedidas de uma vez pararam na 2ª, uma aula sem nada escrito: o passo que falha encerra os seguintes.
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *_a, **_k: casos.append(1))
    monkeypatch.setattr(cursos_guardados, "guardar_a_aula_sem_video", lambda *_a: (None, {"problema": cursos_guardados.SEM_O_TEXTO}))
    assert cursos_guardados._pagina_no_explorar(None, 33, 3, _nada) == (True, "página da aula 3 do curso 33: nada escrito nela além do nome")
    monkeypatch.setattr(cursos_guardados, "guardar_a_aula_sem_video", lambda *_a: (None, {"problema": "a aula não abriu (outra)"}))
    feito, porque = cursos_guardados._pagina_no_explorar(None, 33, 3, _nada)
    assert not feito and porque.endswith("não ficou guardada (a aula não abriu (outra))") and len(casos) == 1


# --- A gravação ---
def _gravador(monkeypatch, d, depois_do_play=True):
    """O gravar_a_aula de mentira: confere a aula antes e depois do play, como o de verdade, e anota o que recebeu."""
    anotado = {}

    def gravar(celular, alvo, destino, ir_para_a_aula, tocar, **opcoes):
        anotado.update(cheia=d.cheia, deitada=d.deitada, posicao=d.posicao, duracao=opcoes["duracao"], tipo=ir_para_a_aula(celular),
                       tocou=tocar(celular), certa=opcoes["na_aula_certa"](celular),
                       quadro=opcoes["caixa_do_video"](celular.dump_hierarchy()))
        return True, True, "o vídeo parou"
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", gravar)
    return anotado


def test_a_aula_e_gravada_do_comeco_em_tela_cheia_com_a_pagina_guardada_antes(site, paginas, monkeypatch):
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32)
    d.posicoes[0] = 200       # o site retoma de onde o Rafael parou
    anotado = _gravador(monkeypatch, d)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 32, 1, "x.mkv", _nada) == (True, True, "o vídeo parou")
    assert anotado["cheia"] and anotado["deitada"] and anotado["posicao"] == 0 and anotado["duracao"] == 348
    assert anotado["tipo"] == (cursos_robo.COM_VIDEO, "") and anotado["tocou"] and anotado["certa"]
    assert anotado["quadro"] == [0, 0, 2400, 1080]
    # A página (o texto e os links) ficou guardada antes do play, e a tela voltou em pé no fim.
    assert paginas["links"] == [("https://exemplo.com/guia", "https://exemplo.com/guia")]
    assert not d.cheia and not d.deitada and d.proibidos == [] and d.recarregada == 0
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert any(resultado == "página guardada" and "curso 32, aula 1" in detalhe for _m, _p, resultado, detalhe, _o in linhas)


def test_no_visual_antigo_a_aula_e_gravada_em_tela_cheia_com_o_texto_dela_guardado(site, paginas, monkeypatch):
    aulas = _do_curso_antigo()
    d = _com_a_lista(lambda daqui, tela: SiteAntigo(daqui, aberta=0), aulas, None, 40)
    d.posicoes[3] = 45       # a aula 4 já começada por ele
    anotado = _gravador(monkeypatch, d)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 40, 4, "x.mkv", _nada) == (True, True, "o vídeo parou")
    assert anotado["cheia"] and anotado["deitada"] and anotado["posicao"] == 0 and anotado["duracao"] == aulas[3]["segundos"]
    assert anotado["tocou"] and anotado["certa"] and anotado["quadro"] == [0, 0, 2400, 1080]
    assert not d.cheia and not d.deitada and d.proibidos == [] and d.recarregada == 0
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert any(resultado == "página guardada" and "curso 40, aula 4" in detalhe for _m, _p, resultado, detalhe, _o in linhas)


def test_no_site_do_quadro_a_aula_e_gravada_na_pagina_com_a_duracao_da_lista(site, paginas, monkeypatch):
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    d.sem_sessao, d.aceita, d.barra_do_quadro = True, set(), False       # o player que não aceita tecla nenhuma
    anotado = _gravador(monkeypatch, d)
    monkeypatch.setattr(cursos_guardados, "tocar_o_video", lambda celular, pausa: True)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)[1]
    assert not anotado["cheia"] and anotado["duracao"] == 95 and anotado["quadro"] == [42, 831, 1039, 1395]
    assert anotado["certa"] and d.teclas == [] and d.proibidos == []


def test_no_site_do_quadro_o_toque_liga_o_som_a_barra_volta_o_video_e_a_tecla_abre_a_tela_cheia(site, paginas, monkeypatch):
    """O teste de 26/12/2026, 0h20: o vídeo retomado aos 74 s de 95 s foi recusado, porque nada voltava ao começo."""
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    d.posicoes[0], d.sem_sessao = 74, True      # começa sozinho e mudo, sem a sessão de mídia, de onde parou
    anotado = _gravador(monkeypatch, d)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)[1]
    assert anotado["posicao"] == 0 and anotado["cheia"] and anotado["deitada"] and anotado["tocou"] and anotado["certa"]
    assert d.do_player == ["KEYCODE_F"] and d.toques.count((540, 1113)) == 1 and (106, 1243) in d.toques and d.proibidos == []


def test_com_o_som_ja_ligado_o_player_ganha_o_foco_antes_das_teclas(site, paginas, monkeypatch):
    # Em 28/12/2026, as aulas do curso 38 pararam em "não começou do início (em 32 s de 624 s)": o vídeo abria já com a sessão de mídia,
    # nada tocava no player, e as teclas do começo e da tela cheia iam para a página.
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    d.posicoes[0] = 32
    anotado = _gravador(monkeypatch, d)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)[1]
    assert anotado["posicao"] == 0 and anotado["cheia"] and anotado["deitada"] and d.do_player == ["KEYCODE_F"]
    assert d.toques == [(142, 1113), (106, 1243)] and d.proibidos == []


def test_o_video_em_pe_enche_a_tela_em_pe(site, paginas, monkeypatch):
    # As aulas do curso 38 são gravadas no celular: na página, o vídeo em pé tem 300 px de largura, e, deitado, uns 600.
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    d.em_pe = True
    anotado = _gravador(monkeypatch, d)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)[1]
    assert anotado["cheia"] and not anotado["deitada"] and anotado["quadro"] == [0, 120, 1080, 2520] and anotado["certa"]
    assert not d.cheia and d.teclas == ["back"]


def test_o_player_que_abre_a_aula_em_1_5x_volta_a_normal_antes_da_gravacao(site, paginas, monkeypatch):
    # 28/12/2026: o player do curso 38 abre cada aula em 1.50x, e a gravação saía com dois terços do tempo da aula.
    d = _com_a_lista(site, AULAS_DO_QUADRO, _tela_do_quadro, 38)
    d.velocidade, d.em_pe = 1.5, True
    velocidades, gravar = [], _gravador(monkeypatch, d)
    de_mentira = cursos_robo.gravar_a_aula
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", lambda *a, **o: velocidades.append(d.velocidade) or de_mentira(*a, **o))
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)[1]
    assert velocidades == [1] and gravar["posicao"] == 0 and gravar["cheia"] and d.menu == "" and d.proibidos == []
    assert d.toques[-3:] == [(911, 2446), (228, 1471), (229, 1348)]
    # Na velocidade normal, o menu nem abre.
    d.toques = []
    assert cursos_guardados.gravar_a_aula_da_vez(d, 38, 2, "x.mkv", _nada)[1] and (911, 2446) not in d.toques
    # Sem o menu na foto, nada mais é tocado, e a gravação confere a velocidade.
    d.velocidade, d.toques = 1.5, []
    monkeypatch.setattr(cursos_robo, "linhas_da_foto", lambda foto: [("Velocidade", (400, 600))])
    cursos_guardados.gravar_a_aula_da_vez(d, 38, 1, "x.mkv", _nada)
    assert d.toques[-1] == (911, 2446) and velocidades == [1, 1, 1.5]
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_guardados.PROCESSO_DA_TELA, "2000-01-01")
    assert [detalhe for _m, _p, resultado, detalhe, _o in linhas if resultado == "velocidade do vídeo"] == [
        "1.5x; a normal escolhida no player", "1.5x; a normal não achada no menu dele"]


def test_o_video_em_pe_e_conhecido_pelo_preto_dos_dois_lados(site):
    d = site(AULAS_DO_QUADRO, _tela_do_quadro)
    xml = d.dump_hierarchy()

    def em_pe(**foto):
        d.screenshot = lambda: _foto_do_player([42, 831, 1039, 1395], **foto)
        return cursos_guardados.video_em_pe(d, xml)
    assert em_pe(em_pe=True) is True and em_pe(em_pe=True, numero=False) is True and em_pe(em_pe=False) is False
    # O quadro preto do começo não diz nada, e a página sem o player também não.
    assert em_pe(em_pe=False, numero=False, meio=(0, 0, 0)) is None and em_pe(em_pe=True, meio=(4, 4, 4)) is None
    assert cursos_guardados.video_em_pe(d, _tela_do_quadro(AULAS_DO_QUADRO[0], player=False)) is None


def test_o_video_do_quadro_fechado_volta_ao_comeco_pela_barra_ou_pela_seta(site):
    # O que o player do curso 38 aceitou em 28/12/2026: o toque na ponta da barra (de 104 s ao 0:00, na página e em tela cheia) e a seta para
    # a esquerda, de 10 em 10 s. O 0, o Home e a tecla de mídia de voltar não mexeram nele.
    d = site(AULAS_DO_QUADRO, _tela_do_quadro)
    d.posicoes[0] = 35
    assert cursos_guardados.voltar_ao_comeco(d, _nada) and d.posicao == 0 and d.do_player == [] and d.toques == [(142, 1113), (106, 1243)]
    d.posicoes[0], d.cheia, d.toques = 35, True, []
    assert cursos_guardados.voltar_ao_comeco(d, _nada) and d.posicao == 0 and d.do_player == [] and d.toques == [(64, 2368)]
    # Sem a barra naquele lugar, a seta: quatro vezes, dos 35 s ao começo.
    d.posicoes[0], d.cheia, d.barra_do_quadro = 35, False, False
    assert cursos_guardados.voltar_ao_comeco(d, _nada) and d.posicao == 0 and d.do_player == [cursos_guardados.TECLA_DE_VOLTAR] * 4
    # O player que não aceita nada: a resposta é não, sem insistir.
    d.posicoes[0], d.aceita, d.do_player = 35, set(), []
    assert not cursos_guardados.voltar_ao_comeco(d, _nada) and len(d.do_player) == 1
    # Com o cursor num campo (o do comentário), nada: a tecla seria escrita nele.
    d.do_player, d.toques = [], []
    com_cursor = d.dump_hierarchy().replace('class="android.widget.EditText"', 'class="android.widget.EditText" focused="true"')
    assert cursos_robo.campo_em_foco(com_cursor) is False
    assert not cursos_guardados._ao_comeco_do_quadro(d, com_cursor, _nada) and d.do_player == [] and d.toques == []


def _que_trava(monkeypatch, d, soltam):
    """O vídeo preso no 1º quadro, que a sessão de mídia diz "carregando", até uma das coisas de soltam acontecer."""
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda celular: {
        "estado": ("tocando" if soltam(d) else "carregando") if d.tocando else "pausado", "posicao": d.posicao})


def test_o_video_preso_no_1o_quadro_tem_a_pagina_aberta_de_novo_antes_da_gravacao(site, paginas, monkeypatch):
    # 27/12/2026, a aula 4 do curso 32: o vídeo dizia "tocando" sem sair do 1º quadro, a gravação durou quase 2 h, e a página presa
    # seguiu aberta para a vez seguinte, que travou igual.
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32)
    anotado = _gravador(monkeypatch, d)
    abertas = len(d.abertas)
    _que_trava(monkeypatch, d, lambda celular: len(celular.abertas) > abertas)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 32, 1, "x.mkv", _nada) == (True, True, "o vídeo parou")
    assert len(d.abertas) == abertas + 1 and anotado["tocou"] and anotado["posicao"] == 0 and d.proibidos == []
    # O que nem assim anda não gasta a gravação: a vez segue para a aula seguinte, e esta volta depois.
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", lambda *a, **o: pytest.fail("gravou"))
    _que_trava(monkeypatch, d, lambda celular: False)
    assert cursos_guardados.gravar_a_aula_da_vez(d, 32, 1, "x.mkv", _nada) == (True, False, cursos_robo.NAO_ANDOU)
    assert cursos_robo.no_video_pela_metade(cursos_robo.NAO_ANDOU)


def test_o_video_que_trava_com_o_gravador_ligado_e_posto_de_novo_no_ponto_em_que_esta(site, monkeypatch):
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    toques = len(d.toques)
    _que_trava(monkeypatch, d, lambda celular: len(celular.toques) > toques)
    assert cursos_guardados.tocar_o_video(d, _nada) and len(d.toques) == toques + 1      # a ponta esquerda da barra do tempo
    # No meio da aula, ele nunca volta ao começo: só a pausa e o play.
    d.posicoes[0], toques = 200, len(d.toques)
    _que_trava(monkeypatch, d, lambda celular: False)
    assert not cursos_guardados.tocar_o_video(d, _nada) and len(d.toques) == toques and d.posicao == 200


def test_a_aula_sem_video_ou_de_outro_nome_nao_vai_ao_gravador(site, paginas, monkeypatch):
    d = _com_a_lista(site, AULAS_DAS_ABAS, _tela_das_abas, 32)
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", lambda *a, **o: pytest.fail("gravou"))
    assert cursos_guardados.gravar_a_aula_da_vez(d, 32, 3, "x.mkv", _nada) == (False, False, cursos_guardados.CONTEUDO_SEM_CAMINHO)
    cursos_robo._mudar_o_curso(32, lambda dados: dados["lista"][0].update(nome="Outra aula"))
    aberta, inteira, porque = cursos_guardados.gravar_a_aula_da_vez(d, 32, 1, "x.mkv", _nada)
    assert not aberta and not inteira and cursos_guardados.OUTRA_AULA in porque


def test_o_play_vem_pela_tecla_de_midia_e_sem_a_sessao_pelo_botao_da_pagina(site):
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    d.tocando = False
    assert cursos_guardados.tocar_o_video(d, _nada) and d.toques == []
    d.sem_sessao, d.tocando = True, False
    toque = d.click

    def clicar(x, y):
        toque(x, y)
        d.sem_sessao, d.tocando = False, True
    d.click = clicar
    assert cursos_guardados.tocar_o_video(d, _nada) and d.toques == [(539, 569)]


# --- A vez da noite ---
class Ajudante:
    def __init__(self):
        self.problema, self.guardadas, self.lidas = "", 0, []

    def ligar(self):
        pass

    def mandar(self, arquivo, posicao, numero, fim):
        self.lidas.append((posicao, numero))

    def acabar(self):
        pass


@pytest.fixture
def vez(bm, monkeypatch, tmp_path):
    """A vez da noite com os cursos de antes e os da plataforma nova acabados, e a gravação de mentira."""
    import celular_robo
    for nome, valor in (("menu_do_curso", lambda d, pausa=None: None), ("anotar_a_versao_do_chrome", lambda d, versao=None: None),
                        ("pausar_o_que_toca", lambda d, pausa=None: True), ("chrome_em_pe", lambda d, pausa: ""),
                        ("calar_o_celular", lambda d: (0, 15)), ("aula_por_gravar", lambda pular=(): None),
                        ("curso_sem_a_lista", lambda mapa=None: None), ("PASTA_DAS_GRAVACOES", str(tmp_path / "brutas")),
                        ("PASTA_DAS_AULAS", str(tmp_path / "aulas")), ("disco_usado", lambda caminho=None: 20),
                        ("_madrugada_agora", lambda: True), ("resto_da_madrugada", lambda config, agora=None: 4 * 60 * 60),
                        ("guardar_o_caso", lambda *args, **opcoes: None)):
        monkeypatch.setattr(cursos_robo, nome, valor)
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d: "")
    monkeypatch.setattr(celular_robo, "esconder_as_notificacoes", lambda d: "")
    monkeypatch.setattr(nova, "aula_por_gravar", lambda pular=(), mapa=None: None)
    monkeypatch.setattr(nova, "curso_sem_a_lista", lambda mapa=None, agora=None: None)
    monkeypatch.setattr(nova, "curso_sem_preparo", lambda mapa=None: "")
    sem_deploy_no_meio(monkeypatch)
    feitas = []

    def gravar(d, numero, indice, destino, pausa=None, **outros):
        feitas.append((numero, indice))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"aula")
        return True, True, "o vídeo parou"

    def guardar(d, numero, indice, pausa=None, vigiar=None):
        feitas.append((numero, indice, "página"))
        return str(tmp_path), {"telas": 2, "linhas": 5, "links": 1, "links_abertos": 0, "tipo": cursos_robo.SEM_VIDEO}
    monkeypatch.setattr(cursos_guardados, "gravar_a_aula_da_vez", gravar)
    monkeypatch.setattr(cursos_guardados, "guardar_a_publicacao", guardar)
    monkeypatch.setattr(cursos_guardados, "guardar_o_documento", guardar)

    class Celular:
        serial = "celular"

        def dump_hierarchy(self):
            return "<hierarchy/>"

    @contextlib.contextmanager
    def trava():
        yield True

    def rodar():
        return cursos_robo.noite(conectar=Celular, pausa=_nada, ajudante=Ajudante(), trava=trava, conectado=lambda: True,
                                 reconectar=lambda: (False, "fora"))
    rodar.feitas = feitas
    return rodar


def _aulas(*tipos):
    return [{"modulo": "M", "nome": f"Aula {i}", "tipo": tipo, "endereco": f"https://site.exemplo/c/m/{i}?club=1",
             **({"segundos": 60 + i} if tipo == nova.VIDEO else {})} for i, tipo in enumerate(tipos, 1)]


def test_a_vez_segue_nos_cursos_guardados_depois_dos_outros_e_le_a_lista_que_falta(vez, monkeypatch):
    _com_as_entradas()
    cursos_guardados.guardar_a_lista(32, _aulas(nova.DOCUMENTO, nova.VIDEO))
    lidas = []

    def preparar(d, numero, pausa):
        lidas.append(numero)
        cursos_guardados.guardar_a_lista(numero, _aulas(nova.VIDEO, nova.PUBLICACAO))
        return True, f"curso {numero}: 2 aula(s)"
    monkeypatch.setattr(cursos_guardados, "preparar_a_lista", preparar)
    assert cursos_robo._aula_da_plataforma_nova()
    resumo = vez()
    # O 32, e, dele, direto ao 38: os que o Claude ainda não mandou (33 a 37) não param a vez.
    assert vez.feitas == [(32, 1, "página"), (32, 2), (38, 1), (38, 2, "página")] and lidas == [38]
    assert "2 aula(s) gravada(s)" in resumo and "nenhuma aula por gravar" in resumo
    assert not cursos_robo._aula_da_plataforma_nova()


def test_sem_nada_por_gravar_o_dia_volta_ao_robo_sem_esperar_o_claude(vez, monkeypatch):
    # P332 1 ("Após finalizar o curso aí voltamos ao normal com o robo"): de 28 a 31/12/2026, o crédito do Claude acabou, e o celular ficou
    # parado com as aulas todas gravadas.
    monkeypatch.setattr(cursos_robo, "CURSO_O_DIA_TODO", True)
    _com_as_entradas({"32": ENTRADAS["32"]})
    cursos_guardados.guardar_a_lista(32, _aulas(nova.VIDEO, nova.VIDEO))
    # A aula que não abriu hoje fica para a vez seguinte: o dia continua sendo do curso.
    gravar = cursos_guardados.gravar_a_aula_da_vez
    monkeypatch.setattr(cursos_guardados, "gravar_a_aula_da_vez", lambda d, numero, indice, destino, pausa=None, **outros: (
        (True, False, cursos_robo.OUTRA_PAGINA) if indice == 2 else gravar(d, numero, indice, destino, pausa)))
    assert "1 aula(s) gravada(s)" in vez() and cursos_robo.curso_o_dia_todo() and not cursos_robo.aulas_acabaram()
    monkeypatch.setattr(cursos_guardados, "gravar_a_aula_da_vez", gravar)
    assert "nenhuma aula por gravar" in vez() and cursos_robo.aulas_acabaram() and not cursos_robo.curso_o_dia_todo()
    # A que o Claude manda refazer não tira o dia do robô: ela é gravada de madrugada.
    cursos_robo.conferir_as_aulas(32, [1], vistas=False)
    assert cursos_guardados.aula_por_gravar() == (32, 1) and not cursos_robo.curso_o_dia_todo() and cursos_robo.em_andamento()


def test_a_vez_nao_passa_na_frente_da_plataforma_nova(vez, monkeypatch):
    _com_as_entradas()
    cursos_guardados.guardar_a_lista(32, _aulas(nova.VIDEO))
    monkeypatch.setattr(nova, "curso_sem_preparo", lambda mapa=None: "o curso 27 sem o produto escolhido")
    assert not cursos_robo._aula_da_plataforma_nova()
    assert "o curso 27 sem o produto escolhido" in vez() and vez.feitas == []


def test_sem_as_entradas_nenhum_curso_guardado_entra_na_vez(vez):
    assert not cursos_robo._aula_da_plataforma_nova() and "nenhuma aula por gravar" in vez() and vez.feitas == []


def test_a_lista_que_falhou_espera_uma_hora(vez, monkeypatch):
    from datetime import timedelta
    _com_as_entradas({"32": ENTRADAS["32"]})
    monkeypatch.setattr(cursos_guardados, "preparar_a_lista", lambda d, numero, pausa: (False, "a lista não bateu"))
    assert cursos_guardados.curso_sem_a_lista() == 32
    assert "o curso 32 sem a lista das aulas" in vez()
    assert cursos_guardados.curso_sem_a_lista() is None and not cursos_robo._aula_da_plataforma_nova()
    assert cursos_guardados.curso_sem_a_lista(agora=cursos_robo._agora() + timedelta(seconds=nova.ESPERA_DA_LISTA + 60)) == 32


# --- O explorar e o mapa ---
def test_o_passo_do_explorar_cala_o_celular_e_diz_so_numeros(site, monkeypatch):
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado, passo: casos.append(passo))
    assert cursos_robo.toca_aula("curso", "guardado:gravar:32:1")
    assert cursos_robo._passo_do_curso(object(), ["guardado"], _nada) == (True, "nenhum curso guardado com as entradas")
    _com_as_entradas()
    d = site(AULAS_DAS_ABAS, _tela_das_abas)
    ok, texto = cursos_robo._passo_do_curso(d, ["guardado", "lista", "32"], _nada)
    assert ok and texto.startswith("curso 32: 3 aula(s)") and "Aula um" not in texto
    ok, texto = cursos_robo._passo_do_curso(d, ["guardado", "abrir", "32", "2"], _nada)
    assert ok and texto.startswith("aula 2 do curso 32 aberta: com vídeo, duração 3198 s") and casos == ["abrir a aula"]
    for partes in (["guardado", "lista", "26"], ["guardado", "lista"], ["guardado", "abrir", "32"], ["guardado", "x", "32"],
                   ["guardado", "lista", "a"]):
        assert not cursos_robo._passo_do_curso(d, partes, _nada)[0], partes
    assert "curso 32: 3 aula(s)" in cursos_guardados.resumo() and "curso 38: sem a lista" in cursos_guardados.resumo()


def test_a_pagina_so_para_olhar_abre_pelo_endereco_guardado_e_vai_aos_casos(site, monkeypatch):
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, resultado, passo: casos.append((motivo, passo)))
    _com_as_entradas({"38": {"guardado": 3, "entradas": [AULAS_DO_QUADRO[0]["endereco"]], "paginas": [PRODUTO]}})
    d = site(AULAS_DO_QUADRO, _tela_do_quadro)
    ok, texto = cursos_robo._passo_do_curso(d, ["guardado", "ver", "38", "1"], _nada)
    assert ok and texto == "página 1 do curso 38: aberta, com a tela nos casos" and casos == [("página aberta", "ver a página")]
    assert d.no_produto and d.toques == [] and not d.tocando
    assert cursos_robo._passo_do_curso(d, ["guardado", "ver", "38", "2"], _nada) == (False, "o curso 38 tem 1 página(s) para olhar")


def test_os_cursos_guardados_vao_ao_check_e_ao_mapa_sem_o_endereco(bm):
    cursos_guardados.guardar_a_lista(32, _aulas(nova.VIDEO, nova.DOCUMENTO))
    assert cursos_robo.conferir_as_aulas(32, [1]) and cursos_robo.lista_do_curso(32)[0]["vista_em"]
    assert "curso 32: " in cursos_robo.resumo_do_mapa() and "curso 33" not in cursos_robo.resumo_do_mapa()
    assert "exemplo" not in json.dumps(cursos_robo.mapa_para_o_claude(), ensure_ascii=False)

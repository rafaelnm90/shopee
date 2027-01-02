"""As aulas dos cursos da plataforma nova (cursos_plataforma_nova, P403 1 e P418 2): as telas, o mapa e a vez."""
import contextlib
from datetime import timedelta
import os
import re
from xml.sax.saxutils import quoteattr

import pytest

import cursos_plataforma_nova as nova
import cursos_robo
from conftest import sem_deploy_no_meio
import registro_processos

# O robô no meio do curso: com ele terminado (CURSO_EM_ANDAMENTO = False), estes testes continuam valendo (conftest).
pytestmark = pytest.mark.usefixtures("curso_em_andamento")

ALTO, PE = 267, 2394


def _xml(nos):
    """A tela no formato do dump do uiautomator2: [(classe, caixa, texto, descrição, tocável, id)]."""
    linhas = []
    for classe, (x1, y1, x2, y2), texto, descricao, clicavel, rid in nos:
        linhas.append(f'<node class="android.widget.{classe}" bounds="[{x1},{y1}][{x2},{y2}]" text={quoteattr(texto)} '
                      f'content-desc={quoteattr(descricao)} clickable="{"true" if clicavel else "false"}" '
                      f'resource-id="{rid}" />')
    return "<hierarchy>" + "".join(linhas) + "</hierarchy>"


def _no(classe, caixa, texto="", descricao="", clicavel=False, rid=""):
    return (classe, caixa, texto, descricao, clicavel, rid)


PAGINA = _no("WebView", (0, ALTO, 1080, PE))
BARRA = _no("EditText", (211, 120, 691, 267), "site.exemplo/m/curso01/p/aula0001", clicavel=True,
            rid="com.android.chrome:id/url_bar")

PLAYER_DEITADO = _xml([
    PAGINA, BARRA,
    _no("Button", (879, 309, 1039, 414), "A", clicavel=True),
    _no("Image", (0, 456, 1080, 1065), descricao="Aula de boas-vindas"),
    _no("ToggleButton", (42, 477, 147, 582), clicavel=True),
    _no("Button", (858, 498, 924, 561), descricao="Legendas", clicavel=True),
    _no("Button", (952, 498, 1018, 561), clicavel=True),
    _no("Button", (286, 710, 383, 807), clicavel=True),
    _no("Button", (475, 694, 603, 823), clicavel=True),
    _no("Button", (695, 710, 792, 807), clicavel=True),
    _no("TextView", (65, 915, 147, 960), "0:00"),
    _no("TextView", (186, 915, 294, 960), "1:22:21"),
    _no("ToggleButton", (931, 883, 1039, 991), clicavel=True),
    _no("SeekBar", (42, 999, 76, 1033), clicavel=True),
    _no("Image", (42, 655, 1080, 2394), "storyboard"),
    _no("TextView", (42, 1230, 1039, 1285), "Módulo um • Conteúdo 1"),
    _no("TextView", (42, 1282, 1039, 1453), "Aula de boas-vindas"),
    _no("TextView", (42, 1492, 1039, 1548), "Publicado em 21 out. 2026"),
    _no("Button", (42, 1587, 333, 1695), "Concluir", clicavel=True),
    _no("View", (42, 1776, 1039, 1884), descricao="Próximo conteúdo", clicavel=True),
    _no("Button", (42, 1965, 1039, 2146), "1 Módulo um 4 conteúdo(s) 0%", clicavel=True),
    _no("Image", (73, 2178, 370, 2359), descricao="Aula de boas-vindas.mp4"),
    _no("TextView", (406, 2185, 1008, 2241), "Aula de boas-vindas"),
    _no("Image", (406, 2259, 454, 2304)),
    _no("TextView", (464, 2259, 645, 2304), "1 hr 22 min"),
])

PLAYER_EM_PE = _xml([
    PAGINA, BARRA,
    _no("Button", (879, 309, 1039, 414), "A", clicavel=True),
    _no("Image", (94, 456, 984, 2394), descricao="Aula em pé"),
    _no("ToggleButton", (136, 477, 246, 582), clicavel=True),
    _no("Button", (286, 1387, 383, 1485), clicavel=True),
    _no("Button", (475, 1369, 603, 1500), clicavel=True),
    _no("Button", (695, 1387, 792, 1485), clicavel=True),
    _no("TextView", (162, 2264, 244, 2311), "0:00"),
    _no("TextView", (283, 2264, 351, 2311), "1:33"),
    _no("ToggleButton", (834, 2235, 942, 2343), clicavel=True),
    _no("SeekBar", (136, 2348, 173, 2385), clicavel=True),
    _no("Button", (879, 2193, 1039, 2353), descricao="Abrir conversa", clicavel=True),
])

LISTA_DO_CANAL = _xml([
    PAGINA, BARRA,
    _no("TextView", (42, 477, 1039, 534), "Módulo dois • Conteúdo 2"),
    _no("TextView", (42, 529, 1039, 702), "Aula em pé"),
    _no("Button", (42, 834, 333, 944), "Concluir", clicavel=True),
    _no("Button", (42, 1023, 456, 1133), "Crie um resumo", clicavel=True),
    _no("View", (42, 1338, 1039, 1437), descricao="Conteúdo anterior", clicavel=True),
    _no("Button", (42, 1516, 1039, 1763), "1 Módulo dois 2 conteúdo(s) 0%", clicavel=True),
    _no("Image", (189, 1849, 252, 1915)),
    _no("TextView", (406, 1821, 1008, 1876), "Texto do curso"),
    _no("Image", (406, 1894, 454, 1939)),
    _no("TextView", (464, 1894, 653, 1939), "Publicação"),
    _no("Image", (73, 2036, 370, 2214), descricao="Aula em pé.mp4"),
    _no("TextView", (406, 2044, 1008, 2099), "Aula em pé"),
    _no("Image", (406, 2117, 454, 2162)),
    _no("TextView", (464, 2117, 574, 2162), "01 min"),
])

INICIO = _xml([
    PAGINA,
    _no("Button", (952, 309, 1039, 393), descricao="Fechar banner de divulgação", clicavel=True),
    _no("Button", (42, 629, 1039, 726), "android logo Baixar agora!", clicavel=True),
    _no("Button", (879, 810, 1039, 918), "A", clicavel=True),
    _no("Image", (0, 957, 1080, 1592), descricao="capa.jpg"),
])

COMPRAS = _xml([
    PAGINA,
    _no("Button", (879, 309, 1039, 414), "Nome Completo da Conta", clicavel=True),
    _no("TextView", (42, 904, 1039, 981), "Todos os produtos"),
    _no("Button", (42, 1296, 509, 1679), descricao="Abrir: Curso Um", clicavel=True),
    _no("Button", (569, 1296, 1039, 1729), descricao="Abrir: [BÔNUS] Curso Dois", clicavel=True),
    _no("Button", (790, 2251, 1039, 2353), "Ajuda", clicavel=True),
])


# --- A leitura das telas ---

def test_o_titulo_de_duas_linhas_que_encosta_na_linha_do_conteudo_e_o_da_aula():
    # Em 19/12/2026, a última aula da mentoria não abriu duas vezes: o título de duas linhas começa 6 px acima do fim da
    # linha "Módulo • Conteúdo 4", a régua pulava o título e lia a data de publicação como o nome da aula.
    pagina = _xml([
        PAGINA, BARRA,
        _no("Image", (0, 456, 1080, 1023), descricao="Encontro da turma parte dois"),
        _no("TextView", (42, 1188, 1039, 1246), "Módulo um • Conteúdo 4"),
        _no("TextView", (42, 1240, 1039, 1414), "Encontro da turma parte dois"),
        _no("TextView", (42, 1450, 1039, 1506), "Publicado em 21 out. 2026"),
        _no("View", (42, 1734, 1039, 1834), descricao="Conteúdo anterior", clicavel=True),
    ])
    assert nova.conteudo_na_tela(pagina) == {"modulo": "Módulo um", "numero": 4,
                                             "titulo": "Encontro da turma parte dois"}
    assert nova.aula_na_tela(pagina, {"nome": "Encontro da turma parte dois", "modulo": "Módulo um"})


def test_o_player_deitado_tem_o_play_a_tela_cheia_e_a_duracao_pelo_lugar():
    assert nova.conteudo_na_tela(PLAYER_DEITADO) == {"modulo": "Módulo um", "numero": 1,
                                                       "titulo": "Aula de boas-vindas"}
    assert nova.caixa_do_video(PLAYER_DEITADO) == [0, 456, 1080, 1065]
    assert nova.video_deitado(nova.caixa_do_video(PLAYER_DEITADO))
    # O play é o maior botão sem nome do meio do vídeo, nunca o anterior nem o próximo.
    assert nova.botao_do_play(PLAYER_DEITADO) == (539, 758)
    assert nova.botao_da_tela_cheia(PLAYER_DEITADO) == (985, 937)
    assert nova.duracao_no_player(PLAYER_DEITADO) == 4941
    # O botão da barra do tempo vai até antes do começo dela, ainda dentro da caixa do vídeo.
    assert nova.barra_do_tempo(PLAYER_DEITADO) == ((59, 1016), 2)
    assert not nova.em_tela_cheia(PLAYER_DEITADO)
    assert nova.botao_do_perfil(PLAYER_DEITADO) == (959, 361)
    assert nova.endereco_na_barra(PLAYER_DEITADO) == "https://site.exemplo/m/curso01/p/aula0001"
    assert [m["conteudos"] for m in nova.modulos_na_tela(PLAYER_DEITADO)] == [4]
    aulas = nova.aulas_na_tela(PLAYER_DEITADO)
    assert [(a["nome"], a["segundos"], a["tipo"]) for a in aulas] == [("Aula de boas-vindas", 4920, nova.VIDEO)]


TELA_CHEIA = _xml([
    _no("FrameLayout", (115, 0, 2520, 1080)),
    _no("WebView", (115, 0, 2520, 1080)),
    _no("Image", (115, 0, 2520, 1080), descricao="Aula de boas-vindas"),
    _no("ToggleButton", (157, 49, 262, 160), clicavel=True),
    _no("Button", (1062, 490, 1162, 588), clicavel=True),
    _no("Button", (1251, 475, 1382, 603), clicavel=True),
    _no("Button", (1474, 490, 1571, 588), clicavel=True),
    _no("TextView", (180, 931, 262, 976), "0:00"),
    _no("TextView", (301, 931, 409, 976), "1:22:21"),
    _no("ToggleButton", (2372, 900, 2480, 1008), clicavel=True),
    _no("SeekBar", (157, 1015, 191, 1050), clicavel=True),
])


def test_na_tela_cheia_a_tela_deita_sem_a_barra_do_chrome_e_o_play_e_achado_nela():
    # Mapa de 19/12/2026: o Chrome deita a tela sozinho, e a aula é conferida pela imagem do vídeo.
    assert nova.em_tela_cheia(TELA_CHEIA)
    assert nova.botao_do_play(TELA_CHEIA) == (1316, 539)
    assert nova.duracao_no_player(TELA_CHEIA) == 4941
    assert nova.barra_do_tempo(TELA_CHEIA) == ((174, 1032), 117)
    assert nova.aula_na_tela(TELA_CHEIA, {"modulo": "Módulo um", "nome": "Aula de boas-vindas"})
    # O vídeo em pé, sem a barra, não é a tela cheia.
    assert not nova.em_tela_cheia(_xml([_no("WebView", (0, 0, 1080, 2400)),
                                        _no("Image", (94, 0, 984, 2400), descricao="Em pé")]))


# A aula retomada de onde parou abre sem a capa (a aula 98 do curso 25, em 21/12/2026, aberta aos 34:28): no lugar da
# imagem com o título, um elemento sem nome do tamanho do vídeo, com o player e os botões dele por cima.
PLAYER_RETOMADO = _xml([
    PAGINA, BARRA,
    _no("Button", (879, 309, 1039, 414), "A", clicavel=True),
    _no("View", (0, 456, 1080, 2394)),
    _no("View", (0, 456, 1080, 907)),
    _no("TextView", (0, 456, 1080, 907)),
    _no("View", (0, 456, 1080, 907)),
    _no("ToggleButton", (42, 477, 147, 582), clicavel=True),
    _no("Button", (858, 498, 924, 561), descricao="Legendas", clicavel=True),
    _no("Button", (952, 498, 1018, 561), clicavel=True),
    _no("Button", (286, 631, 383, 729), clicavel=True),
    _no("Button", (475, 616, 603, 747), clicavel=True),
    _no("Button", (695, 631, 792, 729), clicavel=True),
    _no("TextView", (65, 757, 162, 802), "34:28"),
    _no("TextView", (170, 752, 194, 805), "/"),
    _no("TextView", (202, 757, 309, 802), "1:27:13"),
    _no("ToggleButton", (931, 726, 1039, 834), clicavel=True),
    _no("SeekBar", (422, 841, 456, 876), clicavel=True),
    _no("Image", (42, 568, 1080, 2394), "storyboard"),
    _no("TextView", (238, 778, 317, 823), "0:00"),
    _no("TextView", (42, 1072, 1039, 1128), "Módulo um • Conteúdo 1"),
    _no("TextView", (42, 1124, 1039, 1300), "Aula retomada"),
    _no("Button", (42, 1429, 333, 1537), "Concluir", clicavel=True),
    _no("View", (42, 2049, 1039, 2157), descricao="Próximo conteúdo", clicavel=True),
])

TELA_CHEIA_RETOMADA = _xml([
    _no("FrameLayout", (115, 0, 2520, 1080)),
    _no("View", (115, 0, 2520, 1080)),
    _no("WebView", (115, 0, 2520, 1080)),
    _no("View", (115, 0, 2520, 1080)),
    _no("TextView", (115, 0, 2520, 1080)),
    _no("View", (115, 0, 2520, 1080)),
    _no("ToggleButton", (157, 49, 262, 160), clicavel=True),
    _no("Button", (2299, 70, 2364, 139), descricao="Legendas", clicavel=True),
    _no("Button", (2393, 70, 2459, 139), clicavel=True),
    _no("Button", (1062, 490, 1162, 588), clicavel=True),
    _no("Button", (1251, 475, 1382, 603), clicavel=True),
    _no("Button", (1474, 490, 1571, 588), clicavel=True),
    _no("TextView", (180, 931, 277, 976), "34:28"),
    _no("TextView", (317, 931, 424, 976), "1:27:13"),
    _no("ToggleButton", (2372, 900, 2480, 1008), clicavel=True),
    _no("SeekBar", (1060, 1015, 1094, 1050), clicavel=True),
    _no("Image", (157, 742, 2520, 1080), "storyboard"),
])

# O vídeo tocando na tela cheia, com os botões do player escondidos: só o vídeo.
TELA_CHEIA_SEM_OS_BOTOES = _xml([
    _no("FrameLayout", (115, 0, 2520, 1080)),
    _no("WebView", (115, 0, 2520, 1080)),
    _no("View", (115, 0, 2520, 1080)),
    _no("TextView", (115, 0, 2520, 1080)),
])


def test_a_aula_retomada_abre_sem_a_capa_e_o_player_e_achado_pela_barra_e_pelo_tempo():
    # Em 21/12/2026, a aula 98 do curso 25 parou três vezes em "a aula não começou a tocar": sem a capa, o player não
    # era achado, e a vez não ia à tela cheia nem tocava no play.
    assert nova.caixa_do_video(PLAYER_RETOMADO) == [0, 456, 1080, 907]
    assert nova.video_deitado(nova.caixa_do_video(PLAYER_RETOMADO))
    assert nova.botao_do_play(PLAYER_RETOMADO) == (539, 681)
    assert nova.botao_da_tela_cheia(PLAYER_RETOMADO) == (985, 780)
    assert nova.duracao_no_player(PLAYER_RETOMADO) == 5233
    assert nova.barra_do_tempo(PLAYER_RETOMADO) == ((439, 858), 2)
    assert nova.pagina_do_player(PLAYER_RETOMADO) and not nova.em_tela_cheia(PLAYER_RETOMADO)
    # Na tela cheia, o mesmo, com a tela deitada.
    assert nova.em_tela_cheia(TELA_CHEIA_RETOMADA)
    assert nova.botao_do_play(TELA_CHEIA_RETOMADA) == (1316, 539)
    assert nova.duracao_no_player(TELA_CHEIA_RETOMADA) == 5233
    assert nova.barra_do_tempo(TELA_CHEIA_RETOMADA) == ((1077, 1032), 117)
    # Sem a barra e o tempo (os botões escondidos pelo vídeo tocando), ou fora do player, nada é tomado pelo vídeo.
    assert nova.caixa_do_video(TELA_CHEIA_SEM_OS_BOTOES) is None
    assert nova.caixa_do_video(LISTA_DO_CANAL) is None
    # Com a capa, a caixa continua a dela.
    assert nova.caixa_do_video(PLAYER_DEITADO) == [0, 456, 1080, 1065]


def test_na_tela_cheia_sem_a_capa_a_aula_e_conferida_pela_duracao_exata():
    aula = {"modulo": "Módulo um", "nome": "Aula retomada", "segundos": 5233, "exata": True}
    assert nova.aula_na_tela(PLAYER_RETOMADO, aula)
    assert nova.aula_na_tela(TELA_CHEIA_RETOMADA, aula)
    # Outra duração, a da lista em minutos (sem a exata do player) ou nada na tela: não é a aula.
    assert not nova.aula_na_tela(TELA_CHEIA_RETOMADA, dict(aula, segundos=1560))
    assert not nova.aula_na_tela(TELA_CHEIA_RETOMADA, dict(aula, segundos=5220, exata=False))
    assert not nova.aula_na_tela(TELA_CHEIA_SEM_OS_BOTOES, aula)
    # Nada diz a aula só na tela cheia deitada sem a barra do Chrome, a capa, o "Conteúdo N" e o tempo do player.
    assert nova.nada_diz_a_aula(TELA_CHEIA_SEM_OS_BOTOES)
    assert not nova.nada_diz_a_aula(TELA_CHEIA_RETOMADA)
    assert not nova.nada_diz_a_aula(TELA_CHEIA)
    assert not nova.nada_diz_a_aula(PLAYER_RETOMADO)
    assert not nova.nada_diz_a_aula(_xml([_no("WebView", (0, 0, 1080, 2400))]))


class CelularDasTelas:
    """O celular de mentira que mostra as telas na ordem (a última fica)."""
    serial = "celular"

    def __init__(self, *telas):
        self.telas = list(telas)

    def dump_hierarchy(self):
        return self.telas.pop(0) if len(self.telas) > 1 else self.telas[0]


def test_a_vez_grava_a_aula_retomada_na_tela_cheia_sem_a_capa(bm, monkeypatch):
    _mapa_com_a_lista([("Módulo um", [("Aula retomada", 5220, nova.VIDEO)])])
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    monkeypatch.setattr(nova, "entrar_na_tela_cheia", lambda d, pausa: "")
    monkeypatch.setattr(nova, "sair_da_tela_cheia", lambda d, pausa: True)
    monkeypatch.setattr(nova, "_texto_do_video_antes_do_play", lambda *a: True)
    monkeypatch.setattr(nova, "do_comeco_antes_do_play", lambda d, pausa: True)
    conferencias = []

    def gravar(d, alvo, destino, ir_para_a_aula, tocar, **opcoes):
        conferencias.append(ir_para_a_aula(d))
        conferencias.append(opcoes["na_aula_certa"](d))
        return True, True, "o vídeo parou"
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", gravar)
    # A página em pé dá a duração exata; na tela cheia, ela confere a aula antes do play; depois dele, com os botões
    # escondidos, vale a conferência de antes.
    celular = CelularDasTelas(PLAYER_RETOMADO, TELA_CHEIA_RETOMADA, TELA_CHEIA_SEM_OS_BOTOES)
    assert nova.gravar_a_aula_da_vez(celular, 21, 1, "x.mkv", lambda s: None) == (True, True, "o vídeo parou")
    assert conferencias == [(cursos_robo.COM_VIDEO, ""), True]
    aula = cursos_robo.lista_do_curso(21)[0]
    assert aula["segundos"] == 5233 and aula["exata"]
    # Sem a conferência antes do play (a tela cheia com outra duração), a tela sem nada não vale.
    conferencias.clear()
    outra = TELA_CHEIA_RETOMADA.replace("1:27:13", "26:00")
    celular = CelularDasTelas(PLAYER_RETOMADO, outra, TELA_CHEIA_SEM_OS_BOTOES)
    nova.gravar_a_aula_da_vez(celular, 21, 1, "x.mkv", lambda s: None)
    assert conferencias == [(None, nova.OUTRA_AULA), False]


def test_a_duracao_que_a_pagina_nao_mostrou_e_lida_de_novo_com_o_video_aberto(bm, monkeypatch):
    # Em 27/12/2026, a aula 12 do curso 31 abriu sem o tempo do player e ficou com a duração da lista do site, 1 segundo, para um vídeo
    # de 2 h e 2 min.
    sem_o_tempo = PLAYER_RETOMADO.replace("1:27:13", "").replace("34:28", "")
    assert not nova.duracao_no_player(sem_o_tempo)
    _mapa_com_a_lista([("Módulo um", [("Aula retomada", 1, nova.VIDEO), ("Aula sem o tempo", 1, nova.VIDEO)])])
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    monkeypatch.setattr(nova, "entrar_na_tela_cheia", lambda d, pausa: "")
    monkeypatch.setattr(nova, "sair_da_tela_cheia", lambda d, pausa: True)
    monkeypatch.setattr(nova, "_texto_do_video_antes_do_play", lambda *a: True)
    monkeypatch.setattr(nova, "do_comeco_antes_do_play", lambda d, pausa: True)
    duracoes, esperas = [], []
    monkeypatch.setattr(cursos_robo, "gravar_a_aula",
                        lambda *a, duracao=None, **opcoes: duracoes.append(duracao) or (True, True, "o vídeo parou"))
    # O tempo aparece na 2ª leitura da tela cheia: vai à gravação e fica na lista.
    nova.gravar_a_aula_da_vez(CelularDasTelas(sem_o_tempo, sem_o_tempo, TELA_CHEIA_RETOMADA), 21, 1, "x.mkv", esperas.append)
    assert duracoes == [5233] and esperas == [nova.ESPERA_DA_DURACAO]
    aula = cursos_robo.lista_do_curso(21)[0]
    assert aula["segundos"] == 5233 and aula["exata"]
    # Sem ele em leitura nenhuma, vale a da lista (e a que o vídeo passar deixa de valer na gravação).
    duracoes.clear()
    nova.gravar_a_aula_da_vez(CelularDasTelas(sem_o_tempo), 21, 2, "x.mkv", lambda s: None)
    assert duracoes == [1] and not cursos_robo.lista_do_curso(21)[1].get("exata")


def test_a_aula_que_o_site_comecou_sozinho_volta_ao_comeco_antes_do_play(bm, monkeypatch):
    # 27/12/2026: a aula 117 acabou, o site abriu a 118 e a tocou por 7 s, e a gravação começou dali.
    assert nova.posicao_no_player(PLAYER_RETOMADO) == 34 * 60 + 28 and nova.posicao_no_player(TELA_CHEIA_SEM_OS_BOTOES) is None
    assert nova.posicao_no_player(PLAYER_DEITADO) == 0
    adiantada = PLAYER_RETOMADO.replace("34:28", "0:07")
    do_zero = PLAYER_RETOMADO.replace("34:28", "0:00")
    assert nova.posicao_no_player(adiantada) == 7 and nova.duracao_no_player(adiantada) == 5233
    passos, midia = [], [None]
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: passos.append("pausa") or True)
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: midia[0])
    monkeypatch.setattr(nova, "voltar_ao_comeco", lambda d, pausa: passos.append("volta") or True)
    for tela, sessao, volta in ((adiantada, None, True), (do_zero, None, False), (TELA_CHEIA_SEM_OS_BOTOES, None, False),
                                (TELA_CHEIA_SEM_OS_BOTOES, {"estado": "pausado", "posicao": 7}, True)):
        passos.clear()
        midia[0] = sessao
        assert nova.do_comeco_antes_do_play(CelularDasTelas(tela), lambda s: None)
        assert passos == ["pausa"] + ["volta"] * volta
    # Na vez, antes da tela cheia e do gravador.
    _mapa_com_a_lista([("Módulo um", [("Aula adiantada", 5220, nova.VIDEO)])])
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    monkeypatch.setattr(nova, "_texto_do_video_antes_do_play", lambda *a: True)
    monkeypatch.setattr(nova, "entrar_na_tela_cheia", lambda d, pausa: passos.append("tela cheia") or "")
    monkeypatch.setattr(nova, "sair_da_tela_cheia", lambda d, pausa: True)
    monkeypatch.setattr(cursos_robo, "gravar_a_aula", lambda *a, **opcoes: passos.append("gravador") or (True, True, "o vídeo parou"))
    passos.clear()
    nova.gravar_a_aula_da_vez(CelularDasTelas(adiantada), 21, 1, "x.mkv", lambda s: None)
    assert passos == ["pausa", "volta", "tela cheia", "gravador"]


class CelularDaTelaCheia(CelularDasTelas):
    """O celular de mentira das telas, com as teclas e os arrastos anotados."""

    def __init__(self, *telas):
        super().__init__(*telas)
        self.teclas, self.arrastos = [], []

    def press(self, tecla):
        self.teclas.append(tecla)

    def swipe_points(self, pontos, tempo=None):
        self.arrastos.append(pontos)


def test_a_aula_retomada_volta_ao_comeco_com_a_barra_que_volta_depois_da_pausa(monkeypatch):
    # Pausado o vídeo que tocava sem a capa, os botões do player (e com eles a caixa do vídeo) podem demorar a voltar.
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: {"estado": "pausado", "posicao": 0})
    celular = CelularDaTelaCheia(TELA_CHEIA_SEM_OS_BOTOES, TELA_CHEIA_RETOMADA)
    assert nova.voltar_ao_comeco(celular, lambda s: None)
    assert celular.arrastos == [[(1077, 1032), (117, 1032), (117, 1032)]]
    # Sem a barra em nenhuma das leituras, nada é arrastado.
    celular = CelularDaTelaCheia(TELA_CHEIA_SEM_OS_BOTOES)
    assert not nova.voltar_ao_comeco(celular, lambda s: None) and celular.arrastos == []


def test_a_tela_cheia_sem_a_capa_e_sem_os_botoes_sai_pela_tecla_voltar(monkeypatch):
    import celular_robo
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(cursos_robo, "_saida", lambda d, partes: "")
    monkeypatch.setattr(cursos_robo, "rotacao_da_tela", lambda d: 0)
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d: "")
    assert nova.tela_cheia_deitada(TELA_CHEIA_SEM_OS_BOTOES) and not nova.tela_cheia_deitada(PLAYER_RETOMADO)
    celular = CelularDaTelaCheia(TELA_CHEIA_SEM_OS_BOTOES, PLAYER_RETOMADO)
    assert nova.sair_da_tela_cheia(celular, lambda s: None) and celular.teclas == ["back"]
    # Fora da tela cheia, a tecla voltar sairia da página da aula: nada é apertado.
    celular = CelularDaTelaCheia(PLAYER_RETOMADO)
    assert nova.sair_da_tela_cheia(celular, lambda s: None) and celular.teclas == []


def test_o_concluir_nunca_e_um_ponto_livre():
    nos = cursos_robo._nos(PLAYER_DEITADO)
    concluir = next(no for no in nos if no["texto"] == "Concluir")
    assert nova.toque_proibido(concluir)
    assert not nova.ponto_livre(PLAYER_DEITADO, nova._centro(concluir["caixa"]))
    assert nova.ponto_livre(PLAYER_DEITADO, (539, 758))
    # Fora da página (a barra do Chrome), também não.
    assert not nova.ponto_livre(PLAYER_DEITADO, (400, 190))


def test_o_video_em_pe_nao_vai_a_tela_cheia_e_a_bolha_da_conversa_nunca_e_tocada():
    caixa = nova.caixa_do_video(PLAYER_EM_PE)
    assert caixa == [94, 456, 984, 2394] and not nova.video_deitado(caixa)
    assert nova.botao_do_play(PLAYER_EM_PE) == (539, 1434)
    # O botão da tela cheia fica embaixo da bolha da conversa (mapa de 19/12/2026): o lugar não é livre.
    assert nova.botao_da_tela_cheia(PLAYER_EM_PE) == (888, 2289)
    assert not nova.ponto_livre(PLAYER_EM_PE, (888, 2289))
    assert nova.duracao_no_player(PLAYER_EM_PE) == 93
    # Sem o título embaixo (o vídeo em pé o esconde), a aula é conferida pela imagem do vídeo.
    assert nova.aula_na_tela(PLAYER_EM_PE, {"modulo": "Módulo dois", "nome": "Aula em pé"})
    assert not nova.aula_na_tela(PLAYER_EM_PE, {"modulo": "Módulo dois", "nome": "Outra aula"})


def test_a_lista_le_a_publicacao_e_o_video_e_os_botoes_da_ia_sao_proibidos():
    aulas = nova.aulas_na_tela(LISTA_DO_CANAL)
    assert [(a["nome"], a["segundos"], a["tipo"]) for a in aulas] == [
        ("Texto do curso", None, nova.PUBLICACAO), ("Aula em pé", 60, nova.VIDEO)]
    resumo = next(no for no in cursos_robo._nos(LISTA_DO_CANAL) if no["texto"] == "Crie um resumo")
    assert nova.toque_proibido(resumo)
    # O título e o "Publicado em" embaixo do vídeo não viram uma aula da lista.
    assert all(a["nome"] != "Módulo dois • Conteúdo 2" for a in aulas)


def test_o_e_book_e_um_documento_pela_miniatura_e_pelo_rotulo():
    # Mapa de 19/12/2026: a miniatura do e-book ("... .pdf") acaba antes da linha do rótulo "Páginas".
    tela = _xml([PAGINA,
                 _no("View", (42, 820, 1039, 1128), descricao="1 Livro de exemplo", clicavel=True),
                 _no("Image", (157, 844, 454, 1023), descricao="Livro de exemplo.pdf"),
                 _no("TextView", (490, 841, 913, 1036), "Livro de exemplo"),
                 _no("TextView", (548, 1057, 679, 1104), "Páginas")])
    assert [(a["nome"], a["tipo"]) for a in nova.aulas_na_tela(tela)] == [("Livro de exemplo", nova.DOCUMENTO)]


def test_a_aula_com_duracao_e_video_mesmo_com_uma_imagem_do_professor_na_miniatura(bm):
    # 25/12/2026, às 16h49: a aula 8 do curso 26 ficou na lista como documento, porque a miniatura era um ".png", e a vez parou
    # sem achar o leitor de PDF numa página que era um vídeo.
    tela = _xml([PAGINA,
                 _no("View", (42, 820, 1039, 1128), descricao="1 Aula de exemplo", clicavel=True),
                 _no("Image", (157, 844, 454, 1023), descricao="Aula de exemplo.png"),
                 _no("TextView", (490, 841, 913, 1036), "Aula de exemplo"),
                 _no("TextView", (548, 1057, 679, 1104), "08 min")])
    assert [(a["nome"], a["segundos"], a["tipo"]) for a in nova.aulas_na_tela(tela)] == [("Aula de exemplo", 480, nova.VIDEO)]
    # A lista já guardada com o tipo errado vai pelo caminho do vídeo; o documento de verdade não tem duração.
    assert nova.tipo_da({"tipo": nova.DOCUMENTO, "segundos": 480}) == nova.VIDEO
    assert nova.tipo_da({"tipo": nova.DOCUMENTO, "segundos": 0}) == nova.DOCUMENTO == nova.tipo_da({"tipo": nova.DOCUMENTO})
    assert nova.tipo_da({"tipo": nova.PUBLICACAO, "segundos": None}) == nova.PUBLICACAO and nova.tipo_da(None) is None


def test_a_pagina_inicial_tem_o_perfil_abaixo_do_aviso_do_app_e_o_baixar_agora_e_proibido():
    assert nova.botao_do_perfil(INICIO) == (959, 864)
    baixar = next(no for no in cursos_robo._nos(INICIO) if "Baixar" in no["texto"])
    assert nova.toque_proibido(baixar)
    assert nova.conteudo_na_tela(INICIO) is None and nova.botao_do_play(INICIO) is None


# A janela do app por cima da página inicial, como no caso da 1ª aula da vez de 19/12/2026: a página some da leitura
# da tela, e só a janela fica, com o Baixar agora!, o "Não mostrar novamente" e o Close.
JANELA_DO_APP = _xml([
    PAGINA, BARRA,
    _no("View", (0, ALTO, 1080, PE)),
    _no("AlertDialog", (0, 973, 1080, 1687)),
    _no("TextView", (63, 1038, 1015, 1209), "Baixe o novo app para alunos!"),
    _no("Button", (63, 1387, 1015, 1508), "android logo Baixar agora!", clicavel=True),
    _no("Button", (63, 1527, 1015, 1624), "Não mostrar novamente", clicavel=True),
    _no("Button", (992, 1017, 1036, 1062), "Close", clicavel=True)])


def test_o_menu_que_a_janela_do_app_levou_junto_abre_de_novo_pelo_perfil(bm, monkeypatch):
    # 20/12/2026, às 00:33: depois do toque no perfil, a janela do app abriu por cima do menu, saiu pelo Close e levou
    # o menu junto; o Minhas compras não apareceu, e a lista do curso 25 não foi lida. O perfil é tocado de novo.
    menu = _xml([PAGINA, _no("Button", (600, 600, 1039, 700), "Minhas compras", clicavel=True)])

    class Site:
        def __init__(self):
            self.tela, self.toques, self.no_perfil = INICIO, [], 0

        def dump_hierarchy(self):
            return self.tela

        def click(self, x, y):
            self.toques.append((x, y))
            if self.tela == INICIO and (x, y) == nova.botao_do_perfil(INICIO):
                self.no_perfil += 1
                self.tela = JANELA_DO_APP if self.no_perfil == 1 else menu
            elif self.tela == JANELA_DO_APP and (x, y) == nova.fechar_da_janela_do_app(JANELA_DO_APP):
                self.tela = INICIO
            elif self.tela == menu:
                self.tela = COMPRAS
    monkeypatch.setattr(cursos_robo, "trazer_o_chrome", lambda d, pausa=None: "")
    monkeypatch.setattr(nova, "abrir_a_plataforma", lambda d, pausa: "")
    site = Site()
    assert nova.abrir_as_compras(site, lambda s: None) == ""
    assert site.no_perfil == 2 and site.tela == COMPRAS


def test_a_janela_do_app_sai_pelo_close_e_a_espera_segue(bm):
    assert nova.fechar_da_janela_do_app(JANELA_DO_APP) == (1014, 1039)
    assert nova.fechar_da_janela_do_app(INICIO) is None
    # Outra janela com um Close, sem o Baixar agora!, fica como está.
    outra = JANELA_DO_APP.replace("android logo Baixar agora!", "Continuar")
    assert nova.fechar_da_janela_do_app(outra) is None

    class Celular:
        def __init__(self):
            self.toques = []

        def dump_hierarchy(self):
            return INICIO if self.toques else JANELA_DO_APP

        def click(self, x, y):
            self.toques.append((x, y))
    celular = Celular()
    assert nova._esperar(celular, lambda s: None, nova._na_plataforma) == ("perfil", INICIO)
    assert celular.toques == [(1014, 1039)]
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_TELA, "2000-01-01")
    assert [resultado for _m, _p, resultado, _d, _o in linhas] == [nova.JANELA_DO_APP_FECHADA]


def test_a_janela_que_nao_sai_pelo_close_nao_e_tocada_sem_fim(bm):
    class Celular:
        def __init__(self):
            self.toques = []

        def dump_hierarchy(self):
            return JANELA_DO_APP

        def click(self, x, y):
            self.toques.append((x, y))
    celular = Celular()
    assert nova._esperar(celular, lambda s: None, nova._na_plataforma, espera=30) == (None, JANELA_DO_APP)
    assert len(celular.toques) == nova.FECHADAS_POR_ESPERA


def test_a_lista_de_compras_da_os_produtos_e_o_nome_da_conta_nao_e_o_perfil():
    assert [p["nome"] for p in nova.produtos_na_tela(COMPRAS)] == ["Curso Um", "[BÔNUS] Curso Dois"]
    assert nova.botao_do_perfil(COMPRAS) is None
    ajuda = next(no for no in cursos_robo._nos(COMPRAS) if no["texto"] == "Ajuda")
    assert nova.toque_proibido(ajuda)


@pytest.mark.parametrize("texto, segundos", [("1 hr 22 min", 4920), ("26 min", 1560), ("01 min", 60),
                                             ("2 hr", 7200), ("45 s", 45), ("43 seg", 43), ("Publicação", None),
                                             ("Páginas", None), ("", None)])
def test_a_duracao_da_lista(texto, segundos):
    assert nova.segundos_da_lista(texto) == segundos


# --- O mapa ---

def _escolher(numero, posicao, produtos=("Curso Um", "Curso Dois", "Curso Três")):
    nova.guardar_os_produtos(list(produtos))
    return nova.escolher_o_produto(numero, posicao)


def test_o_produto_e_escolhido_pela_posicao_e_o_log_so_tem_a_marca(bm):
    ok, texto = _escolher(21, 2)
    assert ok and nova.produto_do_curso(21) == "Curso Dois"
    assert "Curso" not in texto and nova.marca("Curso Dois") in texto
    assert _escolher(21, 9) == (False, "a lista de compras tem 3 produto(s)")
    assert nova.escolher_o_produto(7, 1)[0] is False


def test_outro_produto_tira_a_lista_de_antes(bm):
    _escolher(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "A", "segundos": 60, "tipo": nova.VIDEO}])
    assert cursos_robo.lista_do_curso(21)
    _escolher(21, 2)
    assert cursos_robo.lista_do_curso(21) == []


def test_a_vez_segue_a_ordem_dos_cursos_novos_e_para_no_que_nao_tem_preparo(bm):
    assert nova.aula_por_gravar() is None
    assert "21 sem o produto" in nova.curso_sem_preparo()
    _escolher(21, 1)
    assert "21 sem a lista" in nova.curso_sem_preparo()
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "A", "segundos": 60, "tipo": nova.VIDEO},
                              {"modulo": "M", "nome": "B", "segundos": 60, "tipo": nova.VIDEO}])
    assert nova.aula_por_gravar() == (21, 1)
    assert nova.aula_por_gravar(pular={(21, 1)}) == (21, 2)
    cursos_robo.anotar_a_aula_gravada(21, 1)
    cursos_robo.anotar_a_aula_gravada(21, 2)
    # O curso 21 todo gravado: a vez para no 22, sem o produto, e nenhum curso é pulado.
    assert nova.aula_por_gravar() is None
    assert "22 sem o produto" in nova.curso_sem_preparo()


def test_a_lista_relida_mantem_as_marcas_e_a_duracao_exata(bm):
    _escolher(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "A", "segundos": 4920, "tipo": nova.VIDEO}])
    nova.anotar_a_aula_aberta(21, 1, "https://site.exemplo/m/c/p/a", 4941)
    cursos_robo.anotar_a_aula_gravada(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "A", "segundos": 4920, "tipo": nova.VIDEO},
                              {"modulo": "M", "nome": "B", "segundos": 60, "tipo": nova.VIDEO}])
    aula = cursos_robo.lista_do_curso(21)[0]
    assert aula["segundos"] == 4941 and aula["exata"] and aula["gravada_em"]
    assert aula["endereco"] == "https://site.exemplo/m/c/p/a"
    assert nova.aula_por_gravar() == (21, 2)


def _da_edicao_nova(nomes, segundos=60):
    cursos_robo._mudar_o_curso(2, lambda curso: curso.update(
        lista=[{"modulo": "X", "nome": nome, "segundos": segundos, "vista_em": "2026-12-10 10:00:00"} for nome in nomes]))


def test_a_formacao_antiga_fica_sem_as_aulas_que_a_edicao_nova_ja_tem(bm):
    _da_edicao_nova(["Aula Igual"])
    _escolher(nova.CURSO_DA_FORMACAO_ANTIGA, 3)
    fora = nova.guardar_a_lista(nova.CURSO_DA_FORMACAO_ANTIGA, [
        {"modulo": "M", "nome": "aula igual", "segundos": 60, "tipo": nova.VIDEO},
        {"modulo": "M", "nome": "Aula Só Dela", "segundos": 60, "tipo": nova.VIDEO}])
    assert fora == 1
    for numero in nova.ORDEM[:nova.ORDEM.index(nova.CURSO_DA_FORMACAO_ANTIGA)]:
        _escolher(numero, 1)
        nova.guardar_a_lista(numero, [{"modulo": "M", "nome": "Feita", "segundos": 60, "tipo": nova.VIDEO}])
        cursos_robo.anotar_a_aula_gravada(numero, 1)
    assert nova.aula_por_gravar() == (nova.CURSO_DA_FORMACAO_ANTIGA, 2)


# 20/12/2026: a 1ª lista da formação antiga (354 aulas) não teve nenhuma de fora, porque os nomes dela vêm com a
# numeração ("AULA 05 - ") e com outra pontuação que os da edição nova.
EDICAO_NOVA = ["Quem é a sua mentora?", "O que é ser uma divulgadora de lojas online", "Divulgando Shopee na prática",
               "Como pegar seu link de afiliada"]
FORMACAO_ANTIGA = ["AULA 05 - Quem é a sua mentora", "AULA 06 - O que é ser uma divulgadora de lojas on-line",
                   "AULA 07 - Divulgando Temu na prática", "AULA 10 - Como pegar seus links de afiliada",
                   "AULA 11 - Como ter sucesso nessa formação"]


def test_os_nomes_das_duas_edicoes_sao_comparados_sem_a_numeracao_e_a_pontuacao(bm):
    _da_edicao_nova(EDICAO_NOVA)
    _escolher(nova.CURSO_DA_FORMACAO_ANTIGA, 3)
    fora = nova.guardar_a_lista(nova.CURSO_DA_FORMACAO_ANTIGA, [
        {"modulo": "M", "nome": nome, "segundos": 60, "tipo": nova.VIDEO} for nome in FORMACAO_ANTIGA])
    lista = cursos_robo.lista_do_curso(nova.CURSO_DA_FORMACAO_ANTIGA)
    # A mentora (a numeração e o "?"), o "on-line" e o plural ficam de fora; a da outra loja e a só dela, não.
    assert fora == 3
    assert [bool(aula.get(nova.FORA)) for aula in lista] == [True, True, False, True, False]
    assert nova._nome_para_comparar("AULA 03 - *IMPORANTE* Entre nos grupos") == "imporante entre nos grupos"


def test_duas_aulas_de_mesmo_nome_no_mesmo_modulo_ficam_cada_uma_com_as_suas_marcas(bm):
    """
    No curso 30, duas aulas do mesmo módulo têm o mesmo nome (240 e 47 segundos, em 01/01/2027). Lida a lista de novo, as duas ficavam com
    as marcas da última: a 1ª abriria no endereço da outra e nunca seria vista.
    """
    lidas = [{"modulo": "M", "nome": nome, "segundos": segundos, "tipo": nova.VIDEO} for nome, segundos in (("Recado", 240), ("Outra", 60), ("Recado", 0))]
    nova.guardar_a_lista(21, lidas)
    nova.anotar_a_aula_aberta(21, 1, "https://site/1", 243)
    nova.anotar_a_aula_aberta(21, 3, "https://site/3", 47)
    nova.guardar_a_lista(21, lidas + [{"modulo": "M", "nome": "Recado", "segundos": 120, "tipo": nova.VIDEO}])
    lista = cursos_robo.lista_do_curso(21)
    assert [(aula.get("endereco"), aula["segundos"], aula.get("exata")) for aula in lista] == [
        ("https://site/1", 243, True), (None, 60, None), ("https://site/3", 47, True), (None, 120, None)]


def test_a_lista_guardada_antes_e_remarcada_sem_ser_lida_de_novo(bm):
    _da_edicao_nova(EDICAO_NOVA)
    _escolher(nova.CURSO_DA_FORMACAO_ANTIGA, 3)
    # A lista como a comparação de antes a guardou: nenhuma de fora, e a 1ª já gravada.
    cursos_robo._mudar_o_curso(nova.CURSO_DA_FORMACAO_ANTIGA, lambda curso: curso.update(
        lista=[{"modulo": "M", "nome": nome, "segundos": 60, "tipo": nova.VIDEO} for nome in FORMACAO_ANTIGA]))
    cursos_robo.anotar_a_aula_gravada(nova.CURSO_DA_FORMACAO_ANTIGA, 1)
    assert nova.remarcar_as_de_fora() == (0, 3)
    lista = cursos_robo.lista_do_curso(nova.CURSO_DA_FORMACAO_ANTIGA)
    assert [bool(aula.get(nova.FORA)) for aula in lista] == [True, True, False, True, False]
    assert lista[0]["gravada_em"] and lista[0]["nome"] == FORMACAO_ANTIGA[0]
    # De novo, nada muda.
    assert nova.remarcar_as_de_fora() == (3, 3)
    for numero in nova.ORDEM[:nova.ORDEM.index(nova.CURSO_DA_FORMACAO_ANTIGA)]:
        _escolher(numero, 1)
        nova.guardar_a_lista(numero, [{"modulo": "M", "nome": "Feita", "segundos": 60, "tipo": nova.VIDEO}])
        cursos_robo.anotar_a_aula_gravada(numero, 1)
    assert nova.aula_por_gravar() == (nova.CURSO_DA_FORMACAO_ANTIGA, 3)


def test_sem_a_lista_da_formacao_antiga_nada_e_remarcado(bm):
    assert nova.remarcar_as_de_fora() == (None, None)


# P427 1 (20/12/2026): as Tutorias Semanais da formação antiga repetem aulas do curso 3, já vistas. Os nomes mudam na
# data e no "com" antes de quem dá a aula, e a lista da formação antiga vem em minutos redondos (nomes inventados).
CURSO_3 = [("Tutoria de Tráfego com Ana Lima - 13/08/2025", 5524), ("Tutoria de Copy com Bia Souza - 30/09/2025", 3290),
           ("Tutoria de Tráfego - Ana Lima - Formação Expert", 5706),
           ("Tutoria de Copy - Bia Souza - 31/07/2026", 2987)]
TUTORIAS_ANTIGAS = [("Tutoria de Tráfego Ana Lima 13082025", 5520), ("Tutoria de Copy Bia Souza 30092025", 3240),
                    ("Tutoria de Tráfego Ana Lima Formação Expert", 5700),
                    ("Tutoria de Copy Bia Souza 31072026", 5760), ("Tutoria de Copy Bia Souza 15072025", 5760)]


def test_as_aulas_que_repetem_o_curso_3_pelo_nome_e_pela_duracao_ficam_de_fora(bm):
    _de_antes(3, [(nome, segundos, True) for nome, segundos in CURSO_3])
    _escolher(nova.CURSO_DA_FORMACAO_ANTIGA, 3)
    fora = nova.guardar_a_lista(nova.CURSO_DA_FORMACAO_ANTIGA, [
        {"modulo": "Tutorias", "nome": nome, "segundos": segundos, "tipo": nova.VIDEO}
        for nome, segundos in TUTORIAS_ANTIGAS])
    lista = cursos_robo.lista_do_curso(nova.CURSO_DA_FORMACAO_ANTIGA)
    # As 3 de mesmo nome e mesma duração (até 1 min) ficam de fora; a de mesmo nome e 1 h 36 contra 50 min e a de outra
    # data são gravadas.
    assert fora == 3
    assert [aula.get(nova.FORA) for aula in lista] == [nova.NO_CURSO_DOS_ENCONTROS] * 3 + [None, None]
    assert nova._nome_para_o_curso_3("Tutoria de Tráfego com Ana Lima - 08/07/2025") == \
        nova._nome_para_o_curso_3("Tutoria de Tráfego Ana Lima 08072025") == "tutoria de trafego ana lima 8072025"
    # Em 26/12/2026, o curso 28 dizia "Dia 8", e o de antes, "Dia 08".
    assert nova._nome_para_o_curso_3("Dia 08") == nova._nome_para_o_curso_3("Dia 8") != nova._nome_para_o_curso_3("Dia 80")


def test_a_lista_guardada_antes_e_remarcada_tambem_pelo_curso_3(bm):
    _de_antes(3, [(nome, segundos, True) for nome, segundos in CURSO_3])
    _da_edicao_nova(EDICAO_NOVA)
    _escolher(nova.CURSO_DA_FORMACAO_ANTIGA, 3)
    # A lista guardada antes da P427 1: só as da edição nova de fora.
    antigas = [{"modulo": "M", "nome": nome, "segundos": 60, "tipo": nova.VIDEO} for nome in FORMACAO_ANTIGA]
    antigas += [{"modulo": "Tutorias", "nome": nome, "segundos": segundos, "tipo": nova.VIDEO}
                for nome, segundos in TUTORIAS_ANTIGAS]
    for aula in antigas[:4]:
        if aula["nome"] != FORMACAO_ANTIGA[2]:
            aula[nova.FORA] = nova.NA_EDICAO_NOVA
    cursos_robo._mudar_o_curso(nova.CURSO_DA_FORMACAO_ANTIGA, lambda curso: curso.update(lista=antigas))
    assert nova.remarcar_as_de_fora() == (3, 6)
    lista = cursos_robo.lista_do_curso(nova.CURSO_DA_FORMACAO_ANTIGA)
    assert [aula.get(nova.FORA) for aula in lista[5:]] == [nova.NO_CURSO_DOS_ENCONTROS] * 3 + [None, None]
    assert [aula.get(nova.FORA) for aula in lista[:5]] == [nova.NA_EDICAO_NOVA] * 2 + [None, nova.NA_EDICAO_NOVA, None]


# P432 (20/12/2026): os produtos da lista de compras que repetem cursos de antes entram na fila depois do curso guardado
# 1, menos os de criptomoedas, cada um pela marca do nome do produto e só com as aulas que o curso de antes não tem.
def test_os_produtos_que_repetem_os_de_antes_vem_depois_do_curso_guardado_1():
    assert nova.ORDEM[:6] == (21, 22, 23, 24, 25, 26)
    assert nova.ORDEM[6:] == tuple(nova.REPETEM_OS_DE_ANTES) == (27, 28, 29, 30, 31)
    # Os de Shopee Vídeo primeiro e o dos encontros ao vivo por último, como os cursos de antes (P293 1).
    assert [de_antes for _, de_antes in nova.REPETEM_OS_DE_ANTES.values()] == [4, 5, 2, 7, 3]
    assert all(len(marca) == 6 for marca, _ in nova.REPETEM_OS_DE_ANTES.values())
    assert nova.CURSOS_COM_AULAS_DE_FORA == (nova.CURSO_DA_FORMACAO_ANTIGA, 27, 28, 29, 30, 31)


def _repetidos(monkeypatch, nomes=("Curso Quatro", "Curso Cinco")):
    """Os cursos 27 e 28 repetem os cursos 4 e 5 de antes, pelas marcas de nomes inventados."""
    monkeypatch.setattr(nova, "REPETEM_OS_DE_ANTES", {27: (nova.marca(nomes[0]), 4), 28: (nova.marca(nomes[1]), 5)})


def test_o_produto_do_que_repete_e_achado_pela_marca_sem_o_celular(bm, monkeypatch):
    _repetidos(monkeypatch)
    assert nova.produto_do_curso(27) == ""
    nova.guardar_os_produtos(["Curso Um", "Cripto", "Curso Quatro"])
    # Achado pela marca, em qualquer posição da lista; o que não está na lista fica sem o produto, e a vez para nele.
    assert nova.produto_do_curso(27) == "Curso Quatro" and nova.produto_do_curso(28) == ""
    nova.guardar_os_produtos(["Curso Cinco", "Curso Quatro", "Curso Um"])
    assert nova.produto_do_curso(27) == "Curso Quatro" and nova.produto_do_curso(28) == "Curso Cinco"
    # A escolha pelo explorar vale mais que a marca.
    assert nova.escolher_o_produto(27, 3)[0]
    assert nova.produto_do_curso(27) == "Curso Um"
    # Os outros cursos novos seguem só com a escolha pelo explorar.
    assert nova.produto_do_curso(21) == ""


def _de_antes(numero, aulas):
    cursos_robo._mudar_o_curso(numero, lambda curso: curso.update(lista=[
        {"modulo": "M", "nome": nome, "segundos": segundos, "vista_em": "2026-12-10 10:00:00" if vista else None}
        for nome, segundos, vista in aulas]))


# Nomes inventados: o curso de antes e o mesmo produto na plataforma nova, com a numeração e a duração arredondada.
CURSO_4_DE_ANTES = [("Boas-vindas ao Faturando", 185, True), ("Como achar os produtos", 1510, True),
                    ("Aula ao vivo de março", 3600, True), ("Bônus: roteiros prontos", None, True),
                    ("Aula ainda não vista", 600, False)]
PRODUTO_REPETIDO = [("Aula 01 - Boas vindas ao Faturando", 180), ("Aula 02 - Como achar os produto", 1500),
                    ("Aula ao vivo de março", 5400), ("Bônus: roteiros prontos", 900), ("Aula ainda não vista", 600),
                    ("Aula nova de dezembro", 1200)]


def test_as_aulas_ja_vistas_no_curso_de_antes_ficam_de_fora_pelo_nome_e_pela_duracao(bm, monkeypatch):
    _repetidos(monkeypatch)
    _de_antes(4, CURSO_4_DE_ANTES)
    nova.guardar_os_produtos(["Curso Quatro"])
    fora = nova.guardar_a_lista(27, [{"modulo": "M", "nome": nome, "segundos": segundos, "tipo": nova.VIDEO}
                                     for nome, segundos in PRODUTO_REPETIDO])
    lista = cursos_robo.lista_do_curso(27)
    # De fora até a conferência no segundo: a de boas-vindas (a numeração, o hífen e a duração arredondada), a dos produtos (o plural)
    # e a dos roteiros (sem a duração no curso de antes, só pelo nome). Gravadas: a ao vivo com outra duração, a que o curso de antes
    # tinha sem o check e a nova.
    assert fora == 3
    assert [aula.get(nova.FORA) for aula in lista] == ["no curso 4"] * 2 + [None, "no curso 4", None, None]
    # O produto achado pela marca fica guardado no curso com a lista.
    assert nova.curso(27)["produto"] == "Curso Quatro"
    # Com os cursos de antes dele gravados, a vez chega à 1ª aula que não é de fora.
    for numero in nova.ORDEM[:nova.ORDEM.index(27)]:
        _escolher(numero, 1, produtos=("Curso Um", "Curso Quatro"))
        nova.guardar_a_lista(numero, [{"modulo": "M", "nome": "Feita", "segundos": 60, "tipo": nova.VIDEO}])
        cursos_robo.anotar_a_aula_gravada(numero, 1)
    assert nova.aula_por_gravar() == (27, 3)
    assert nova.aula_por_gravar(pular={(27, 3)}) == (27, 5)


def test_a_lista_do_que_repete_e_remarcada_quando_o_curso_de_antes_ganha_o_check(bm, monkeypatch):
    _repetidos(monkeypatch)
    _de_antes(4, CURSO_4_DE_ANTES)
    nova.guardar_os_produtos(["Curso Quatro"])
    nova.guardar_a_lista(27, [{"modulo": "M", "nome": nome, "segundos": segundos, "tipo": nova.VIDEO}
                              for nome, segundos in PRODUTO_REPETIDO])
    assert nova.remarcar_as_de_fora(27) == (3, 3)
    _de_antes(4, [(nome, segundos, True) for nome, segundos, _ in CURSO_4_DE_ANTES])
    assert nova.remarcar_as_de_fora(27) == (3, 4)
    assert cursos_robo.lista_do_curso(27)[4].get(nova.FORA) == "no curso 4"
    # O curso sem a lista não muda nada.
    assert nova.remarcar_as_de_fora(28) == (None, None)


# 31/12/2026, às 16h00: das 845 aulas que o Claude deu como iguais, só pelo nome e pelos minutos da lista, o Rafael perguntou "Você tem
# certeza sobre isso? Elas são realmente iguais? Confere pra mim". Cada vídeo é aberto, parado, e comparado no segundo.
IGUAIS_NO_SEGUNDO = [("Aula um", 4940, True), ("Aula dois", 1578, True), ("Aula três", 3300, True), ("Leia antes", None, True)]


def _produto_repetido_na_tela(monkeypatch, de_antes=IGUAIS_NO_SEGUNDO):
    """O produto 27 (MODULOS), que repete o curso 4, com a lista em minutos cheios, e o player dele na tela, na 1ª aula."""
    _repetidos(monkeypatch)
    _de_antes(4, de_antes)
    nova.guardar_os_produtos(["Curso Quatro"])
    fora = _guardar_o_repetido()
    return Plataforma(MODULOS), fora


def _guardar_o_repetido():
    return nova.guardar_a_lista(27, [{"modulo": modulo, "nome": nome, "segundos": segundos and segundos // 60 * 60, "tipo": tipo}
                                     for modulo, aulas in MODULOS for nome, segundos, tipo in aulas])


def _marcas(numero=27):
    return [aula.get(nova.FORA) for aula in cursos_robo.lista_do_curso(numero)]


def test_o_video_repetido_so_fica_de_fora_com_a_mesma_duracao_no_segundo(bm, monkeypatch):
    site, fora = _produto_repetido_na_tela(monkeypatch)
    # Pelos minutos da lista, as três parecem iguais. O texto, que não tem duração para comparar, é lido de novo.
    assert fora == 3 and _marcas() == ["no curso 4"] * 3 + [None, None]
    assert nova.repetida_por_conferir() == (27, 1)
    contas, parou = nova.conferir_as_repetidas(site, lambda s: None)
    # No player: 4941 contra 4940 s, 1560 contra 1578 e 3300 contra 3300. A 2ª não é a mesma aula, e vai ser gravada.
    assert parou == "" and contas == {27: {nova.IGUAL: 2, nova.DIFERENTE: 1}}
    assert _marcas() == ["no curso 4", None, "no curso 4", None, None]
    lista = cursos_robo.lista_do_curso(27)
    assert [aula["segundos"] for aula in lista[:3]] == [4941, 1560, 3300] and all(aula["exata"] for aula in lista[:3])
    assert nova.repetida_por_conferir() is None and nova.repetidas_em_numeros(27) == (2, 0)
    assert not site.proibidos
    # Nem a lista lida de novo, em minutos, nem a remarcação do começo da vez a põem de fora outra vez.
    assert _guardar_o_repetido() == 2 and nova.remarcar_as_de_fora(27) == (2, 2)
    assert _marcas() == ["no curso 4", None, "no curso 4", None, None]


def test_a_que_nao_abre_para_ser_conferida_e_gravada_na_terceira_vez(bm, monkeypatch):
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    abrir = nova.ir_para_a_aula
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (
        (False, "a página do player não abriu") if indice == 1 else abrir(d, numero, indice, pausa)))
    contas, parou = nova.conferir_as_repetidas(site, lambda s: None)
    # A que falhou não segura as outras, e volta na conferência seguinte.
    assert parou == "" and contas == {27: {"a página do player não abriu": 1, nova.IGUAL: 1, nova.DIFERENTE: 1}}
    assert _marcas()[0] == "no curso 4" and nova.repetida_por_conferir() == (27, 1)
    nova.conferir_as_repetidas(site, lambda s: None)
    assert _marcas()[0] == "no curso 4"
    nova.conferir_as_repetidas(site, lambda s: None)
    assert _marcas()[0] is None and nova.repetida_por_conferir() is None
    assert nova.remarcar_as_de_fora(27) == (1, 1)


def test_a_conferencia_para_com_o_site_fora_do_ar_e_quando_pedem_o_celular(bm, monkeypatch):
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    respostas = iter(["", "o robô pediu o celular"])
    contas, parou = nova.conferir_as_repetidas(site, lambda s: None, vigiar=lambda: next(respostas))
    assert parou == "o robô pediu o celular" and contas == {27: {nova.IGUAL: 1}} and nova.repetida_por_conferir() == (27, 2)
    # O player sem o tempo do vídeo também não confere nada.
    monkeypatch.setattr(nova, "duracao_no_player", lambda xml: None)
    monkeypatch.setattr(nova, "FALHAS_SEGUIDAS_AQUI", 2)
    contas, parou = nova.conferir_as_repetidas(site, lambda s: None)
    assert contas == {27: {nova.SEM_A_DURACAO: 2}} and parou == "a plataforma não abriu 2 aulas seguidas"
    assert _marcas()[:3] == ["no curso 4"] * 3


def test_a_mandada_refazer_nunca_fica_de_fora(bm, monkeypatch):
    _site, _fora = _produto_repetido_na_tela(monkeypatch)
    assert cursos_robo.conferir_as_aulas(27, [1], vistas=False) == 1
    assert _marcas()[:2] == [None, "no curso 4"] and nova.repetida_por_conferir() == (27, 2)
    assert nova.remarcar_as_de_fora(27) == (2, 2) and _marcas()[0] is None
    assert _guardar_o_repetido() == 2 and _marcas()[0] is None


def test_quantos_comentarios_a_pagina_diz_ter(bm, monkeypatch):
    def pagina(*textos):
        return _xml([PAGINA, BARRA] + [("TextView", (42, 1900 + 60 * i, 700, 1950 + 60 * i), texto, "", False, "")
                                       for i, texto in enumerate(textos)])
    assert nova.comentarios_a_vista(pagina("Anterior", "3 comentários")) == 3
    assert nova.comentarios_a_vista(pagina("1 comentário")) == 1
    assert nova.comentarios_a_vista(pagina("Nenhum comentário", "Mais recentes")) == 0
    assert nova.comentarios_a_vista(pagina("Anterior")) is None
    # Na conferência, o número fica na aula: diz quais páginas repetidas têm conversa para ler.
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    monkeypatch.setattr(nova, "comentarios_a_vista", lambda xml: 7)
    nova.conferir_a_repetida(site, 27, 1, lambda s: None)
    assert cursos_robo.lista_do_curso(27)[0]["comentarios"] == 7


def test_o_passo_do_explorar_confere_uma_aula_so_com_numeros(bm, monkeypatch):
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    ok, texto = nova.passo_no_explorar(site, ["conferir", "27", "2"], lambda s: None)
    assert ok and texto == ("aula 2 do curso 27: 1560 s no player, outra duração da aula já vista, ? comentário(s); "
                            "0 conferida(s) no curso, faltam 2")
    ok, texto = nova.passo_no_explorar(site, ["conferir", "27", "9"], lambda s: None)
    assert not ok and texto == "o curso 27 não tem a aula 9 na lista"


# 31/12/2026, às 16h24, a regra do Rafael: o que aparece num curso é procurado em todos. O robô aprendeu a ler os comentários em 25/12 e os
# anexos em 26/12: a página das aulas gravadas antes, e a das repetidas, é lida sem o vídeo.
def _curso_com_paginas_por_ler():
    _escolher(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": nome, "segundos": 60, "tipo": tipo} for nome, tipo in (
        ("Antes", nova.VIDEO), ("Depois", nova.VIDEO), ("Texto", nova.PUBLICACAO), ("Por gravar", nova.VIDEO))])
    quando = ("2026-12-24 10:00:00", "2026-12-27 10:00:00", "2026-12-24 11:00:00", None)
    cursos_robo._mudar_o_curso(21, lambda curso: [aula.update(gravada_em=hora) for aula, hora in zip(curso["lista"], quando) if hora])


def test_a_pagina_por_ler_e_a_da_gravada_antes_e_a_da_repetida(bm, monkeypatch):
    _curso_com_paginas_por_ler()
    assert nova.pagina_por_ler() == (21, 1) and nova.pagina_por_ler(pular={(21, 1)}) is None and nova.paginas_por_ler(21) == 1
    # A repetida, só depois de conferida no segundo: antes, ela ainda pode ir para a gravação.
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    assert nova.paginas_por_ler(27) == 0
    nova.conferir_as_repetidas(site, lambda s: None)
    assert nova.paginas_por_ler(27) == 2


def test_a_pagina_lida_nao_volta_a_cortada_volta_e_a_que_nao_abre_so_duas_vezes(bm, monkeypatch, tmp_path):
    _curso_com_paginas_por_ler()
    abre = [True]
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda *a: (abre[0], "" if abre[0] else "a página do player não abriu"))
    monkeypatch.setattr(nova, "guardar_o_texto_do_video", lambda *a, **k: (str(tmp_path), {}))
    # O robô pediu o celular no meio da página: ela não conta como lida nem como falha.
    paradas = iter(["", "o robô pediu o celular", "o robô pediu o celular"])
    contas, parou = nova.ler_as_paginas(None, lambda s: None, vigiar=lambda: next(paradas))
    assert parou == "o robô pediu o celular" and contas == {21: {nova.PAGINA_CORTADA: 1}} and nova.pagina_por_ler() == (21, 1)
    assert nova.ler_as_paginas(None, lambda s: None) == ({21: {nova.COM_ALGO_PARA_LER: 1}}, "") and nova.pagina_por_ler() is None
    # A lista relida não a manda ler de novo.
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "Antes", "segundos": 60, "tipo": nova.VIDEO}])
    assert nova.pagina_por_ler() is None
    cursos_robo._mudar_o_curso(21, lambda curso: curso["lista"][0].pop(nova.PAGINA_EM))
    abre[0] = False
    for falta in (1, 0):
        assert nova.ler_as_paginas(None, lambda s: None) == ({21: {"a página do player não abriu": 1}}, "")
        assert nova.paginas_por_ler(21) == falta


def test_o_botao_novo_da_plataforma_vai_aos_casos_sem_o_nome_no_registro(bm, monkeypatch, tmp_path):
    _escolher(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "Módulo do Curso", "nome": f"Aula número {n}", "segundos": 60, "tipo": nova.VIDEO}
                              for n in range(1, 6)])
    casos = []
    (tmp_path / "caso").mkdir()

    def guardar(d, motivo, *outros):
        casos.append((motivo, *outros))
        return str(tmp_path / "caso")
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", guardar)

    def pagina(*botoes):
        return _xml([PAGINA, BARRA] + [("Button", (42, 700 + 90 * i, 700, 780 + 90 * i), texto, "", True, "")
                                       for i, texto in enumerate(botoes)])
    comum = ("Concluir", "Legendas", "1 Módulo do Curso 5 conteúdo(s) 0%", "https://site.exemplo/abc")
    # O nome de quem comentou numa aula só não é do site; o botão que aparece em três aulas, sim.
    assert nova.ver_o_que_mudou(None, 21, 1, [pagina(*comum, "Fulana de Tal"), pagina("Transcrição")]) == 0
    assert nova.ver_o_que_mudou(None, 21, 2, [pagina(*comum, "Transcrição")]) == 0
    assert nova.ver_o_que_mudou(None, 21, 2, [pagina(*comum, "Transcrição")]) == 0      # a mesma aula, de novo
    com_o_botao = pagina(*comum, "Transcrição")
    assert casos == [] and nova.ver_o_que_mudou(None, 21, 3, [pagina(*comum), com_o_botao, pagina("Legendas")]) == 1
    assert casos == [("algo novo na plataforma B: transcricao", "algo novo", "ler a página da aula")]
    # No caso, a tela em que ele apareceu: a do celular, nessa hora, já é a do fim da página (02/01/2027, às 1h31).
    assert [(arquivo.name, arquivo.read_text(encoding="utf-8")) for arquivo in (tmp_path / "caso").iterdir()] == [
        ("tela_do_novo_01.xml", com_o_botao)]
    # Cada um avisa uma vez só, e a falha daqui nunca custa a aula.
    assert nova.ver_o_que_mudou(None, 21, 4, [pagina("Transcrição")]) == 0 and len(casos) == 1
    assert nova.ver_o_que_mudou(None, 21, 5, [None]) == 0
    assert [detalhe for _m, _p, _r, detalhe, _o in registro_processos.sequencia(
        cursos_robo.REGISTRO_DO_CURSO, nova.PROCESSO_DO_QUE_MUDOU, "2000-01-01")] == ["plataforma B: 1, curso 21, aula 3"]


def test_os_cursos_novos_vao_ao_check_e_ao_mapa_do_claude_sem_o_endereco(bm):
    assert cursos_robo.numeros_das_aulas("21:1-3;26:2") == {21: {1, 2, 3}, 26: {2}}
    _escolher(21, 1)
    nova.guardar_a_lista(21, [{"modulo": "M", "nome": "A", "segundos": 60, "tipo": nova.VIDEO}])
    nova.anotar_a_aula_aberta(21, 1, "https://site.exemplo/m/c/p/a", 61)
    mapa = cursos_robo.mapa_para_o_claude()
    assert 21 in mapa["ordem"] and mapa["cursos"]["21"]["produto"] == "Curso Um"
    assert "endereco" not in mapa["cursos"]["21"]["lista"][0]
    assert cursos_robo.conferir_as_aulas(21, [1]) == 1
    assert cursos_robo.lista_do_curso(21)[0]["vista_em"]


def test_o_passo_do_explorar_dos_cursos_novos_cala_o_celular():
    assert cursos_robo.toca_aula("curso", "nova:lista:21")
    assert cursos_robo.toca_aula("curso", "nova:gravar:21:1")


# --- O celular ---

def _duracao(segundos):
    if segundos is None:
        return "Publicação"
    horas, minutos = divmod(segundos // 60, 60)
    return f"{horas} hr {minutos} min" if horas else f"{minutos:02d} min"


class Plataforma:
    """
    A página do player da plataforma de mentira no Chrome: o vídeo, o título com o "Conteúdo N", o Concluir, o Próximo
    conteúdo e a lista dos módulos (o acordeão, um aberto por vez), que rola pela margem esquerda (o dump só mostra o
    que está na tela, cortado nas bordas, como o de verdade).
    """

    def __init__(self, modulos, aberta=(0, 0), varios=False):
        self.modulos, self.aberta, self.aberto = modulos, aberta, aberta[0]
        self.rolagem, self.toques, self.proibidos, self.dedos = 0, [], [], []
        self.seguidas = 0                       # quantas vezes o Próximo conteúdo foi tocado
        # O acordeão da plataforma de verdade deixa vários módulos abertos (varios); o outro fecha o de antes.
        self.varios, self.abertos, self.modulos_tocados = varios, {aberta[0]}, []

    def _aberto(self, i):
        return i in self.abertos if self.varios else i == self.aberto

    def _y_do_modulo(self, i):
        return next(y1 for _c, (_x1, y1, _x2, _y2), _t, _d, _k, acao in self._pagina() if acao == ("modulo", i))

    def _titulo(self):
        return self.modulos[self.aberta[0]][1][self.aberta[1]][0]

    def _seguinte(self):
        """Para onde o Próximo conteúdo leva: a aula seguinte ou, na última do módulo, a 1ª do módulo seguinte; None na última de todas."""
        todas = [(m, a) for m, (_nome, aulas) in enumerate(self.modulos) for a in range(len(aulas))]
        return next(iter(todas[todas.index(self.aberta) + 1:]), None)

    def _pagina(self):
        itens = [("Button", (879, 42, 1039, 147), "A", "", True, ("perfil",))]
        m, a = self.aberta
        titulo, segundos, _tipo = self.modulos[m][1][a]
        y = 189
        itens.append(("Image", (0, y, 1080, y + 609), "", titulo, False, None))
        itens.append(("Button", (475, y + 238, 603, y + 367), "", "", True, ("play",)))
        itens.append(("TextView", (65, y + 459, 147, y + 504), "0:00", "", False, None))
        itens.append(("TextView", (186, y + 459, 294, y + 504),
                      f"{(segundos or 0) // 3600}:{(segundos or 0) % 3600 // 60:02d}:{(segundos or 0) % 60:02d}",
                      "", False, None))
        y += 774
        itens.append(("TextView", (42, y, 1039, y + 55), f"{self.modulos[m][0]} • Conteúdo {a + 1}", "", False, None))
        itens.append(("TextView", (42, y + 52, 1039, y + 223), titulo, "", False, None))
        y += 357
        itens.append(("Button", (42, y, 333, y + 108), "Concluir", "", True, ("proibido",)))
        y += 189
        if self._seguinte():
            itens.append(("View", (42, y, 1039, y + 108), "", "Próximo conteúdo", True, ("proximo",)))
        y += 189
        for i, (nome, aulas) in enumerate(self.modulos):
            itens.append(("Button", (42, y, 1039, y + 181), f"{i + 1} {nome} {len(aulas)} conteúdo(s) 0%", "", True,
                          ("modulo", i)))
            y += 181
            if not self._aberto(i):
                continue
            for j, (nome_da_aula, segundos_da_aula, tipo) in enumerate(aulas):
                if tipo == nova.VIDEO:
                    itens.append(("Image", (73, y + 30, 370, y + 210), "", f"{nome_da_aula}.mp4", False, None))
                itens.append(("TextView", (406, y + 40, 1008, y + 95), nome_da_aula, "", False, ("aula", i, j)))
                itens.append(("Image", (406, y + 113, 454, y + 158), "", "", False, None))
                itens.append(("TextView", (464, y + 113, 645, y + 158), _duracao(segundos_da_aula), "", False,
                              ("aula", i, j)))
                y += 242
        self.altura = y + 300
        return itens

    def _na_tela(self):
        visiveis = []
        for classe, (x1, y1, x2, y2), texto, descricao, clicavel, acao in self._pagina():
            y1, y2 = y1 - self.rolagem + ALTO, y2 - self.rolagem + ALTO
            if y2 <= ALTO or y1 >= PE:
                continue
            visiveis.append((classe, (x1, max(y1, ALTO), x2, min(y2, PE)), texto, descricao, clicavel, acao))
        return visiveis

    def dump_hierarchy(self):
        return _xml([PAGINA, BARRA] + [(c, caixa, t, d, k, "") for c, caixa, t, d, k, _a in self._na_tela()])

    def click(self, x, y):
        self.toques.append((x, y))
        for _classe, (x1, y1, x2, y2), _t, _d, _k, acao in self._na_tela():
            if not acao or not (x1 <= x <= x2 and y1 <= y <= y2):
                continue
            if acao[0] == "proibido":
                self.proibidos.append((x, y))
            elif acao[0] == "modulo":
                # O Chrome segura na tela o botão tocado quando o módulo de cima fecha (a âncora da rolagem).
                antes = self._y_do_modulo(acao[1])
                self.modulos_tocados.append(acao[1])
                self.aberto = None if self.aberto == acao[1] else acao[1]
                self.abertos ^= {acao[1]}
                self.rolagem = max(0, self.rolagem + self._y_do_modulo(acao[1]) - antes)
            elif acao[0] == "aula":
                self.aberta, self.aberto, self.rolagem = (acao[1], acao[2]), acao[1], 0
                self.abertos.add(acao[1])
            elif acao[0] == "proximo":
                self.aberta, self.rolagem = self._seguinte(), 0
                self.aberto = self.aberta[0]
                self.abertos.add(self.aberto)
                self.seguidas += 1
            return

    def swipe_points(self, pontos, tempo=None):
        (x, de), ate = pontos[0], pontos[1][1]
        self.dedos.append(de)
        # O toque que começa no vídeo (a largura toda da página) é do player: a página não rola, como no de verdade.
        if any(classe == "Image" and x1 <= x <= x2 and y1 <= de <= y2 and x2 - x1 >= 1000
               for classe, (x1, y1, x2, y2), *_resto in self._na_tela()):
            return
        self._pagina()
        maximo = max(0, self.altura - (PE - ALTO))
        self.rolagem = min(max(0, self.rolagem + de - ate), maximo)


MODULOS = [("Começo", [("Aula um", 4941, nova.VIDEO), ("Aula dois", 1560, nova.VIDEO),
                       ("Aula três", 3300, nova.VIDEO)]),
           ("Depois", [("Leia antes", None, nova.PUBLICACAO), ("Aula cinco", 60, nova.VIDEO)])]


def test_a_lista_do_player_e_lida_inteira_abrindo_o_modulo_fechado():
    site = Plataforma(MODULOS)
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    assert porque == ""
    assert [(a["modulo"], a["nome"], a["tipo"]) for a in lista] == [
        ("Começo", "Aula um", nova.VIDEO), ("Começo", "Aula dois", nova.VIDEO), ("Começo", "Aula três", nova.VIDEO),
        ("Depois", "Leia antes", nova.PUBLICACAO), ("Depois", "Aula cinco", nova.VIDEO)]
    assert [a["segundos"] for a in lista] == [4920, 1560, 3300, None, 60]
    assert not site.proibidos


def test_a_subida_ao_alto_comeca_o_dedo_fora_do_video():
    # 20/12/2026, às 01:45, no curso 25: com o vídeo do player no ponto do dedo (y 309 a 918), o arrasto era do player,
    # a página parou longe do perfil, e o módulo 2 não abriu. O dedo começa logo abaixo do vídeo.
    site = Plataforma(MODULOS)
    site.rolagem = 147
    caixa = nova.caixa_do_video(site.dump_hierarchy())
    assert caixa[1] <= nova.ARRASTO_PARA_CIMA[0] <= caixa[3]
    assert not nova.botao_do_perfil(site.dump_hierarchy())
    assert nova.subir_ao_alto(site, lambda s: None)
    assert site.rolagem == 0 and site.dedos == [caixa[3] + nova.FOLGA_DO_VIDEO]


def test_o_dedo_fora_do_video_fica_onde_o_arrasto_anda_mais():
    xml = Plataforma(MODULOS).dump_hierarchy()
    alto, pe = nova._altura_util(xml)
    caixa = nova.caixa_do_video(xml)
    # Fora do vídeo, o de sempre.
    assert nova._dedo_fora_do_video(xml, *nova.ARRASTO_PARA_BAIXO) == nova.ARRASTO_PARA_BAIXO
    # No vídeo: abaixo dele, no mesmo rumo e no mesmo tanto.
    assert nova._dedo_fora_do_video(xml, 900, 1700) == (caixa[3] + 40, caixa[3] + 840)
    # O vídeo em pé até quase o pé da página: acima dele, com o fim dentro da página.
    em_pe = _xml([PAGINA, BARRA, _no("Image", (0, 700, 1080, pe - 10), descricao="Aula")])
    assert nova._dedo_fora_do_video(em_pe, 1900, 1100) == (660, alto)
    # Sem lugar fora do vídeo que ande o mínimo, o de sempre.
    tela_toda = _xml([PAGINA, BARRA, _no("Image", (0, ALTO + 10, 1080, PE - 50), descricao="Aula")])
    assert nova._dedo_fora_do_video(tela_toda, 900, 1700) == (900, 1700)


def test_a_lista_com_o_modulo_fechado_e_lida_mesmo_com_o_video_no_ponto_do_dedo():
    # A leitura vai ao fim da página, e a volta ao alto, para abrir o módulo 2, passa pelo vídeo no ponto do dedo.
    for rolagem in range(0, 800, 37):
        site = Plataforma(MODULOS)
        site.rolagem = rolagem
        lista, porque = nova.ler_a_lista(site, lambda s: None)
        assert porque == "" and len(lista) == 5, rolagem
        assert not site.proibidos


# A formação antiga de mentira: o 1º módulo aberto e os outros fechados, com as aulas que a de verdade tem nos 5
# primeiros módulos (12, 6, 28, 23 e 14).
FORMACAO = [(f"Módulo {m}", [(f"Aula {m}.{a}", 60, nova.VIDEO) for a in range(1, n + 1)])
            for m, n in enumerate((12, 6, 28, 23, 14), start=1)]


def _abrir_todos(site):
    site.abertos = set(range(len(site.modulos)))
    site._pagina()
    site.rolagem = max(0, site.altura - (PE - ALTO))


def test_a_subida_ao_alto_chega_ao_perfil_na_pagina_longa():
    # 20/12/2026, às 02:58: com os módulos 1, 2 e 3 abertos, as 20 subidas de antes não chegavam ao perfil, e o módulo
    # 4 não abriu. A subida vai até o perfil.
    site = Plataforma(FORMACAO, varios=True)
    _abrir_todos(site)
    assert site.rolagem > 20 * 800
    assert nova.subir_ao_alto(site, lambda s: None)
    assert nova.botao_do_perfil(site.dump_hierarchy()) and len(site.dedos) > 20


def test_a_subida_ao_alto_para_quando_a_pagina_nao_anda():
    class Parada(Plataforma):
        def swipe_points(self, pontos, tempo=None):
            self.dedos.append(pontos[0][1])
    site = Parada(FORMACAO, varios=True)
    site.rolagem = 3000
    assert not nova.subir_ao_alto(site, lambda s: None)
    assert len(site.dedos) == nova.SUBIDAS_SEM_ANDAR


# Quatro módulos do curso 25 começam por uma aula de mesmo nome.
COM_O_MESMO_NOME = [(f"Módulo {m}", [("Bem Vinda", 60 * m, nova.VIDEO), (f"Aula {m}.2", 300, nova.VIDEO)]) for m in range(1, 5)]


@pytest.mark.parametrize("varios", [False, True])
def test_a_aula_de_mesmo_nome_e_tocada_no_modulo_dela(varios):
    """31/12/2026, 18h55 e 19h07: a "Bem Vinda" do módulo aberto era tocada no lugar da pedida, e a conferência das repetidas parava."""
    for modulo in range(4):
        site = Plataforma(COM_O_MESMO_NOME, aberta=(0, 1), varios=varios)
        aula = {"modulo": f"Módulo {modulo + 1}", "nome": "Bem Vinda", "tipo": nova.VIDEO, "segundos": 60 * (modulo + 1)}
        assert nova._tocar_na_lista(site, aula, lambda s: None, modulo + 1) == (True, ""), modulo
        assert site.aberta == (modulo, 0) and not site.proibidos
    # Com todos os módulos abertos, também a que só aparece depois de o botão do módulo dela sair do alto da tela.
    if varios:
        site = Plataforma(COM_O_MESMO_NOME, varios=True)
        _abrir_todos(site)
        aula = {"modulo": "Módulo 3", "nome": "Bem Vinda", "tipo": nova.VIDEO}
        assert nova._tocar_na_lista(site, aula, lambda s: None, 3) == (True, "") and site.aberta == (2, 0)
        assert site.modulos_tocados == []


# O módulo vazio ("em breve") no meio do curso: tem número no site, e nenhuma aula dele entra na lista guardada.
COM_UM_VAZIO = COM_O_MESMO_NOME[:3] + [("Em breve", [])] + [("Módulo 30", [("Bem Vinda", 120, nova.VIDEO), ("Aula 30.2", 60, nova.VIDEO)])]


@pytest.mark.parametrize("varios", [False, True])
def test_a_aula_depois_de_um_modulo_vazio_e_achada_pelo_nome_do_modulo(varios):
    """1/01/2027, 4h: as 5 aulas do último módulo do curso 29 não abriam, porque a lista guardada não conta o módulo vazio de antes dele."""
    aula = {"modulo": "Módulo 30", "nome": "Bem Vinda", "tipo": nova.VIDEO, "segundos": 120}
    site = Plataforma(COM_UM_VAZIO, aberta=(0, 1), varios=varios)
    assert nova._tocar_na_lista(site, aula, lambda s: None, 4) == (True, "") and site.aberta == (4, 0)
    assert site.modulos_tocados == [4] and not site.proibidos
    # Com o módulo dela já aberto, nada é tocado além da aula.
    if varios:
        site = Plataforma(COM_UM_VAZIO, varios=True)
        _abrir_todos(site)
        assert nova._tocar_na_lista(site, aula, lambda s: None, 4) == (True, "") and site.aberta == (4, 0)
        assert site.modulos_tocados == []


def test_o_modulo_que_o_site_nao_mostra_nao_e_tocado():
    site = Plataforma(COM_O_MESMO_NOME, aberta=(0, 1))
    aula = {"modulo": "Módulo 9", "nome": "Bem Vinda", "tipo": nova.VIDEO}
    assert nova._tocar_na_lista(site, aula, lambda s: None, 3) == (False, nova.SEM_A_AULA_NA_LISTA)
    assert site.aberta == (0, 1) and site.modulos_tocados == []


def test_os_modulos_fechados_abrem_numa_descida_so():
    site = Plataforma(FORMACAO, varios=True)
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    assert porque == "" and len(lista) == 12 + 6 + 28 + 23 + 14
    # Cada aula no módulo dela, também as do meio do módulo de 28, lidas sem nenhum botão à vista.
    assert [(a["modulo"], a["nome"]) for a in lista] == [(m, nome) for m, aulas in FORMACAO for nome, _s, _t in aulas]
    # Cada módulo fechado tocado uma vez só, na descida, e nenhum aberto fechado.
    assert site.modulos_tocados == [1, 2, 3, 4] and site.abertos == {0, 1, 2, 3, 4}
    assert not site.proibidos


def test_a_formacao_de_34_modulos_e_lida_numa_descida_so():
    # 20/12/2026, às 04:21: com os 34 módulos abertos, a página passou de 90 mil px, e a volta ao alto não chegou. A
    # lista é lida numa descida só, sem voltar ao alto entre um módulo e outro.
    grande = [(f"Módulo {m}", [(f"Aula {m}.{a}", 60, nova.VIDEO) for a in range(1, 13)]) for m in range(1, 35)]
    site = Plataforma(grande, varios=True)
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    assert porque == "" and len(lista) == 34 * 12
    assert site.altura > 100000 and site.modulos_tocados == list(range(1, 34))
    # Uma subida curta e uma descida: o dedo da página toda, uma vez.
    assert len(site.dedos) < site.altura / 800 + 20


def test_o_modulo_com_aulas_a_mais_que_o_botao_diz_nao_vale():
    # A aula a mais num módulo é de outro (a descida pulou um botão): a lista não é guardada, nem depois da 2ª descida.
    class Contado(Plataforma):
        def _pagina(self):
            return [(c, caixa, t.replace("2 Módulo 2 6 conteúdo(s)", "2 Módulo 2 5 conteúdo(s)"), d, k, a)
                    for c, caixa, t, d, k, a in super()._pagina()]
    site = Contado(FORMACAO, varios=True)
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    # A lista lida volta junto, para ficar à parte (o Claude confere os nomes).
    assert porque == "o módulo 2 com 6 de 5 conteúdo(s) lido(s)" and len(lista) == 12 + 6 + 28 + 23 + 14


def test_a_lista_que_nao_bateu_deixa_o_modulo_a_vista_para_o_caso():
    # 20/12/2026: o módulo 20 da formação antiga ficou com 9 de 10 em duas descidas, e o caso só tinha a tela do fim da
    # página. Antes de desistir, a página volta ao módulo que não bateu e desce por ele, só rolando, com as telas no caso.
    import casos_robo

    class Contado(Plataforma):
        def _pagina(self):
            return [(c, caixa, t.replace("2 Módulo 2 6 conteúdo(s)", "2 Módulo 2 5 conteúdo(s)"), d, k, a)
                    for c, caixa, t, d, k, a in super()._pagina()]
    site = Contado(FORMACAO, varios=True)
    d = casos_robo.com_historico(site)
    _lista, porque = nova.ler_a_lista(d, lambda s: None)
    assert porque == "o módulo 2 com 6 de 5 conteúdo(s) lido(s)"
    acoes = list(d.acoes)
    primeira = next(i for i, acao in enumerate(acoes) if acao["acao"] == "lista: o módulo 2 à vista")
    # Do botão do módulo até o do seguinte, só telas anotadas no fim do caso: nenhum toque depois da descida.
    anotadas = acoes[primeira:]
    assert all(acao["acao"] == "lista: o módulo 2 à vista" and acao["ponto"] is None for acao in anotadas)
    assert "2 Módulo 2 5 conteúdo(s)" in anotadas[0]["tela"]
    assert "3 Módulo 3 28 conteúdo(s)" in anotadas[-1]["tela"]
    assert all(f"Aula 2.{a}" in "".join(acao["tela"] for acao in anotadas) for a in range(1, 7))
    assert len(anotadas) <= nova.TELAS_DO_MODULO_NO_CASO < casos_robo.ACOES_DO_CASO
    assert site.modulos_tocados == [1, 2, 3, 4] and not site.proibidos


def test_o_modulo_a_vista_para_o_caso_nao_muda_a_leitura_quando_falha():
    class Caida:
        def dump_hierarchy(self):
            raise ConnectionError("a ligação caiu")
    assert nova._mostrar_o_modulo_ao_caso(Caida(), lambda s: None, 2) is False


def test_as_aulas_de_mesmo_nome_no_modulo_contam_duas():
    # 20/12/2026: o módulo 20 da formação antiga ficou com 9 de 10, com cada nome contado uma vez só por módulo.
    repetida = [("Módulo 1", [("Abertura", 60, nova.VIDEO)] + [(f"Aula {a}", 60, nova.VIDEO) for a in range(1, 5)]),
                ("Módulo 2", [("Encontro ao vivo", 3600, nova.VIDEO), ("Encontro ao vivo", 5400, nova.VIDEO),
                              ("Material", None, nova.PUBLICACAO)] + [(f"Aula 2.{a}", 60, nova.VIDEO)
                                                                     for a in range(1, 8)])]
    site = Plataforma(repetida, varios=True)
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    assert porque == ""
    assert [(a["modulo"], a["nome"], a["segundos"]) for a in lista][5:7] == [
        ("Módulo 2", "Encontro ao vivo", 3600), ("Módulo 2", "Encontro ao vivo", 5400)]
    assert len(lista) == 5 + 10


def test_a_lista_que_nao_bateu_fica_a_parte_para_o_claude(bm, monkeypatch):
    nova.guardar_os_produtos(["Curso Um"])
    nova.escolher_o_produto(25, 1)
    lida = [{"modulo": "Começo", "nome": "Aula um", "segundos": 60, "tipo": nova.VIDEO}]
    monkeypatch.setattr(nova, "abrir_o_player", lambda d, numero, pausa: "")
    monkeypatch.setattr(nova, "ler_a_lista", lambda d, pausa: (lida, "o módulo 1 com 1 de 2 conteúdo(s) lido(s)"))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    ok, texto = nova.preparar_a_lista(object(), 25, lambda s: None)
    assert not ok and texto == "a lista do curso 25 não foi lida (o módulo 1 com 1 de 2 conteúdo(s) lido(s))"
    assert not cursos_robo.lista_do_curso(25)
    assert cursos_robo.mapa_das_aulas()["cursos"]["25"]["lista_sem_bater"]["lista"] == lida


def test_com_o_acordeao_de_um_por_vez_a_descida_le_cada_modulo_antes_de_abrir_o_seguinte():
    # No acordeão que fecha o de antes, cada módulo é lido na descida antes de o seguinte abrir.
    site = Plataforma(FORMACAO[:4])
    lista, porque = nova.ler_a_lista(site, lambda s: None)
    assert porque == "" and len(lista) == 12 + 6 + 28 + 23
    assert [(a["modulo"], a["nome"]) for a in lista] == [(m, nome) for m, aulas in FORMACAO[:4] for nome, _s, _t in aulas]
    assert site.modulos_tocados == [1, 2, 3]


def _mapa_com_a_lista(modulos=MODULOS):
    nova.guardar_os_produtos(["Curso Um"])
    nova.escolher_o_produto(21, 1)
    nova.guardar_a_lista(21, [{"modulo": modulo, "nome": nome, "segundos": segundos, "tipo": tipo}
                              for modulo, aulas in modulos for nome, segundos, tipo in aulas])


@pytest.mark.parametrize("alto_do_video, de_y, ate_y, esperado", [
    (351, 900, 1700, (311, 1111)),      # a página 103 px abaixo do alto: o dedo logo acima do vídeo
    (304, 900, 1700, (289, 1089)),      # menos lugar em cima: mais perto dele
    (275, 900, 1700, (2214, 2379)),     # sem lugar em cima: o arrasto curto embaixo dele, que abre lugar para o seguinte
    (351, 1900, 1100, (2315, 1515)),    # para baixo, sobra a tela toda por cima do vídeo
    (-900, 900, 1700, (1064, 1864)),    # o vídeo já quase todo fora da tela: como antes
])
def test_o_dedo_acha_lugar_com_o_video_em_pe(alto_do_video, de_y, ate_y, esperado):
    # 1/01/2027, 4h39: com o vídeo em pé, que ocupa 1924 dos 2127 px da página, a subida ao alto não achou lugar e parou.
    de, ate = max(alto_do_video, ALTO), min(alto_do_video + 1924, PE)
    tela = _xml([PAGINA, BARRA, _no("Image", (0, de, 1080, ate), descricao="Aula um"), _no("TextView", (186, ate - 153, 262, ate - 105), "6:04")])
    assert tuple(nova.caixa_do_video(tela))[1::2] == (de, ate)
    assert nova._dedo_fora_do_video(tela, de_y, ate_y) == esperado


def test_a_aula_de_outro_modulo_abre_pela_lista_e_a_seguinte_pelo_proximo(bm):
    _mapa_com_a_lista()
    site = Plataforma(MODULOS)
    assert nova.ir_para_a_aula(site, 21, 5, lambda s: None) == (True, "")
    assert site.aberta == (1, 1) and site.rolagem == 0
    site.aberta, site.aberto = (0, 0), 0
    assert nova.ir_para_a_aula(site, 21, 2, lambda s: None) == (True, "")
    assert site.aberta == (0, 1)
    assert not site.proibidos


def _curso_21(modulos, com_endereco=()):
    """O curso 21 com a lista guardada e o endereço só das aulas com_endereco (os números delas); o player na tela, na 1ª aula."""
    _mapa_com_a_lista(modulos)
    for numero in com_endereco:
        nova.anotar_a_aula_aberta(21, numero, f"https://app/m/curso/p/{numero}")
    return Plataforma(modulos)


JANELA_DA_IA = _xml([
    PAGINA, BARRA,
    _no("AlertDialog", (0, ALTO, 1080, PE)),
    _no("Button", (28, 303, 126, 400), "Fechar", clicavel=True),
    _no("TextView", (105, 886, 976, 1109), "Olá! Como posso ajudar?"),
    _no("Button", (105, 1345, 976, 1464), "Crie um resumo", clicavel=True),
    _no("Button", (105, 1464, 976, 1582), "Crie um mapa mental", clicavel=True),
    _no("EditText", (84, 2209, 871, 2285), clicavel=True)])


class PlataformaComBalao(Plataforma):
    """A página com o balão da IA por cima do Próximo conteúdo, do meio até a direita; o toque nele abre a janela da IA por cima de tudo."""
    def __init__(self, *opcoes, janela=False, **outras):
        super().__init__(*opcoes, **outras)
        self.janela, self.escritos = janela, 0

    def _balao(self):
        proximo = next((caixa for _c, caixa, _t, _d, _k, acao in self._na_tela() if acao == ("proximo",)), None)
        return (401, proximo[1] - 8, 1039, proximo[3] + 17) if proximo else None

    def dump_hierarchy(self):
        if self.janela:
            return JANELA_DA_IA
        balao = self._balao()
        por_cima = [_no("Button", balao, "Posso ajudar com esta aula?", clicavel=True),
                    _no("Button", (957, balao[1] + 10, 1019, balao[1] + 72), descricao="Dispensar", clicavel=True)] if balao else []
        return _xml([PAGINA, BARRA] + [(c, caixa, t, d, k, "") for c, caixa, t, d, k, _a in self._na_tela()] + por_cima)

    def click(self, x, y):
        balao = self._balao()
        if self.janela:
            self.escritos += (x, y) != (77, 351)
            self.janela = False
        elif balao and balao[0] <= x <= balao[2] and balao[1] <= y <= balao[3]:
            self.janela = True
        else:
            super().click(x, y)


def test_o_proximo_com_o_balao_da_ia_por_cima_e_tocado_ao_lado_dele(bm):
    # 1/01/2027, 4h16, no meio da conferência das repetidas: o toque no meio do Próximo caiu no balão, a janela da IA cobriu a aula, e
    # nenhuma outra abriu.
    _mapa_com_a_lista()
    site = PlataformaComBalao(MODULOS)
    assert nova.ir_para_a_aula(site, 21, 2, lambda s: None) == (True, "")
    assert site.aberta == (0, 1) and site.seguidas == 1 and not site.janela
    # Coberto de ponta a ponta, não há onde tocar; sem balão, é no meio.
    largura = _no("View", (42, 2025, 1039, 2136), descricao="Próximo conteúdo", clicavel=True)
    def ponto(*por_cima):
        tela = _xml([PAGINA, largura, *por_cima])
        return nova._ponto_descoberto(tela, next(no for no in cursos_robo._nos(tela) if no["clicavel"]))
    assert ponto() == (540, 2080)
    assert ponto(_no("Button", (401, 2017, 1039, 2153), "Posso ajudar?", clicavel=True)) == (192, 2080)
    assert ponto(_no("Button", (0, 2017, 1080, 2153), "Posso ajudar?", clicavel=True)) is None


def test_a_janela_da_ia_por_cima_da_aula_sai_pelo_fechar(bm):
    assert nova.fechar_da_janela_da_ia(JANELA_DA_IA) == (77, 351)
    assert nova.fechar_da_janela_do_app(JANELA_DA_IA) is None and nova.fechar_da_janela_da_ia(JANELA_DO_APP) is None
    assert nova.fechar_da_janela_da_ia(Plataforma(MODULOS).dump_hierarchy()) is None
    _mapa_com_a_lista()
    site = PlataformaComBalao(MODULOS, janela=True)
    assert nova.ir_para_a_aula(site, 21, 2, lambda s: None) == (True, "")
    assert site.aberta == (0, 1) and not site.escritos
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_TELA, "2000-01-01")
    assert [resultado for _m, _p, resultado, _d, _o in linhas] == [nova.JANELA_DA_IA_FECHADA]


def test_a_aula_pouco_depois_da_que_esta_na_tela_abre_andando_pelo_proximo(bm):
    # 01/01/2027, às 2h29: na conferência das repetidas, a aula depois de um documento era procurada na lista inteira do player, uns
    # 5 minutos cada uma. O Próximo conteúdo passa por ele, também de um módulo ao seguinte, em segundos.
    site = _curso_21(FORMACAO)
    site.aberta = (0, 10)
    assert nova.ir_para_a_aula(site, 21, 15, lambda s: None) == (True, "")
    assert site.aberta == (1, 2) and site.seguidas == 4 and site.rolagem == 0
    # Nada da lista foi tocado: nem o botão de um módulo, nem a linha de uma aula.
    assert site.modulos_tocados == [] and len(site.toques) == 4 and not site.proibidos


def test_sem_nenhuma_perto_na_tela_o_robo_parte_da_de_antes_com_endereco(bm, monkeypatch):
    site, abertas = _curso_21(FORMACAO, com_endereco=(3, 13, 14)), []
    monkeypatch.setattr(nova, "_pelo_endereco", lambda d, aula, pausa: abertas.append(aula["nome"]) or _aberta_pelo_endereco(d, aula, pausa))
    # A 17 não tem endereço: a mais perto de antes dela que tem é a 14, a três passos.
    assert nova.ir_para_a_aula(site, 21, 17, lambda s: None) == (True, "")
    assert abertas == ["Aula 2.2"] and site.aberta == (1, 4) and site.seguidas == 3 and site.modulos_tocados == []


def test_a_aula_longe_de_todas_as_conhecidas_ainda_abre_pela_lista(bm):
    site = _curso_21(FORMACAO)
    assert nova.ir_para_a_aula(site, 21, 2 + nova.AULAS_PELO_PROXIMO, lambda s: None) == (True, "")
    assert site.aberta == (0, 1 + nova.AULAS_PELO_PROXIMO) and site.seguidas == 0 and len(site.toques) == 1


def test_o_proximo_que_nao_leva_a_aula_deixa_para_a_lista(bm):
    # O Próximo conteúdo que pula uma aula da lista (a que a plataforma ainda não liberou) não serve, e a lista decide.
    class QuePula(Plataforma):
        def _seguinte(self):
            return (0, 3) if self.aberta == (0, 1) else super()._seguinte()
    site = _curso_21(FORMACAO)
    site = QuePula(FORMACAO)
    assert nova.ir_para_a_aula(site, 21, 3, lambda s: None) == (True, "")
    assert site.aberta == (0, 2) and site.seguidas == 2 and not site.proibidos


def test_o_endereco_das_aulas_do_meio_do_caminho_fica_guardado(bm, monkeypatch):
    # O documento que fica entre duas repetidas não é conferido, mas é guardado depois: com o endereço, ele abre direto na vez dele.
    site = _curso_21(MODULOS)
    monkeypatch.setattr(nova, "endereco_na_barra", lambda xml: f"https://app/m/curso/p/{site.aberta[0]}{site.aberta[1]}")
    assert nova.ir_para_a_aula(site, 21, 5, lambda s: None) == (True, "")
    assert [aula.get("endereco") for aula in cursos_robo.lista_do_curso(21)] == [
        None, "https://app/m/curso/p/01", "https://app/m/curso/p/02", "https://app/m/curso/p/10", None]


def test_o_play_e_tocado_uma_vez_e_o_video_que_ja_toca_segue_sem_toque(monkeypatch):
    site = Plataforma(MODULOS)
    estados = [None, {"estado": "tocando", "posicao": 0}]
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: estados[0] if len(site.toques) == 0 else estados[1])
    assert nova.tocar_pelo_play(site, lambda s: None)
    assert site.toques == [(539, 758)]
    monkeypatch.setattr(cursos_robo, "midia_do_chrome", lambda d: {"estado": "tocando", "posicao": 3})
    site.toques.clear()
    assert nova.tocar_pelo_play(site, lambda s: None) and site.toques == []


def test_a_publicacao_para_a_vez_sem_tocar_em_nada(bm):
    _mapa_com_a_lista()
    site = Plataforma(MODULOS)
    assert nova.gravar_a_aula_da_vez(site, 21, 4, "x.mkv", lambda s: None) == (False, False,
                                                                                nova.CONTEUDO_SEM_CAMINHO)
    assert site.toques == []


# --- A vez da noite ---

class Ajudante:
    def __init__(self):
        self.problema, self.guardadas, self.lidas = "", 0, []

    def ligar(self):
        pass

    def mandar(self, arquivo, posicao, numero, fim):
        self.lidas.append((posicao, numero))
        self.guardadas += 1

    def acabar(self):
        pass


@pytest.fixture
def vez_da_plataforma_nova(bm, monkeypatch, tmp_path):
    """A vez da noite com os cursos de antes todos gravados e o celular de mentira, só para os cursos novos."""
    import celular_robo
    monkeypatch.setattr(celular_robo, "deixar_a_tela_em_pe", lambda d: "")
    monkeypatch.setattr(celular_robo, "esconder_as_notificacoes", lambda d: "")
    monkeypatch.setattr(cursos_robo, "menu_do_curso", lambda d, pausa=None: None)
    monkeypatch.setattr(cursos_robo, "anotar_a_versao_do_chrome", lambda d, versao=None: None)
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(cursos_robo, "chrome_em_pe", lambda d, pausa: "")
    monkeypatch.setattr(cursos_robo, "calar_o_celular", lambda d: (0, 15))
    monkeypatch.setattr(cursos_robo, "aula_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "curso_sem_a_lista", lambda mapa=None: None)
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_GRAVACOES", str(tmp_path / "brutas"))
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    monkeypatch.setattr(cursos_robo, "_madrugada_agora", lambda: True)
    monkeypatch.setattr(cursos_robo, "resto_da_madrugada", lambda config, agora=None: 4 * 60 * 60)
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *args, **opcoes: None)
    gravadas = []

    def gravar(d, numero, indice, destino, pausa=None, **outros):
        lista = cursos_robo.lista_do_curso(numero)
        if lista[indice - 1]["tipo"] != nova.VIDEO:
            return False, False, nova.CONTEUDO_SEM_CAMINHO
        gravadas.append((numero, indice))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"aula")
        return True, True, "o vídeo parou"
    monkeypatch.setattr(nova, "gravar_a_aula_da_vez", gravar)
    sem_deploy_no_meio(monkeypatch)

    class Celular:
        serial = "celular"

        def dump_hierarchy(self):
            return "<hierarchy/>"

    @contextlib.contextmanager
    def trava():
        yield True

    def rodar(celular=None):
        ajudante = Ajudante()
        resumo = cursos_robo.noite(conectar=lambda: celular or Celular(), pausa=lambda s: None, ajudante=ajudante, trava=trava,
                                   conectado=lambda: True, reconectar=lambda: (False, "fora"))
        return resumo, ajudante
    rodar.gravadas = gravadas
    return rodar


def test_a_vez_grava_os_cursos_novos_depois_dos_de_antes_e_para_no_curso_sem_preparo(vez_da_plataforma_nova):
    _mapa_com_a_lista([("Começo", [("Aula um", 60, nova.VIDEO), ("Aula dois", 60, nova.VIDEO)])])
    resumo, ajudante = vez_da_plataforma_nova()
    assert vez_da_plataforma_nova.gravadas == [(21, 1), (21, 2)]
    assert ajudante.lidas == [(21, 1), (21, 2)]
    assert resumo.startswith("2 aula(s) gravada(s)") and "o curso 22 sem o produto escolhido" in resumo
    assert all(aula.get("gravada_em") for aula in cursos_robo.lista_do_curso(21))


def test_a_vez_guarda_a_publicacao_como_aula_sem_video_e_segue(vez_da_plataforma_nova, monkeypatch, tmp_path):
    _mapa_com_a_lista()
    cursos_robo.conferir_as_aulas(21, [1, 2, 3])
    guardadas = []

    def guardar(d, numero, indice, pausa=None, agora=None, vigiar=None):
        guardadas.append((numero, indice))
        return str(tmp_path), {"telas": 2, "linhas": 5, "links": 1, "links_abertos": 0, "tipo": cursos_robo.SEM_VIDEO}
    monkeypatch.setattr(nova, "guardar_a_publicacao", guardar)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert guardadas == [(21, 4)] and vez_da_plataforma_nova.gravadas == [(21, 5)]
    assert "1 sem vídeo guardada(s)" in resumo
    aula = cursos_robo.lista_do_curso(21)[3]
    assert aula["gravada_em"] and aula["sem_video"]


def test_a_vez_guarda_o_documento_com_o_pdf_e_segue_para_a_aula_seguinte(vez_da_plataforma_nova, monkeypatch,
                                                                          tmp_path):
    # 19/12/2026, às 22:19: a vez parou no 1º e-book (o documento, sem caminho). Com o caminho do PDF inteiro, ele é
    # guardado como as aulas sem vídeo, e a vez segue.
    _mapa_com_a_lista([("Livros", [("Livro um", None, nova.DOCUMENTO), ("Aula dois", 60, nova.VIDEO)])])
    guardados = []

    def guardar(d, numero, indice, pausa=None, agora=None, vigiar=None):
        guardados.append((numero, indice))
        return str(tmp_path), {"telas": 2, "linhas": 4, "links": 0, "links_abertos": 0, "tipo": cursos_robo.SEM_VIDEO,
                               "documento": {"nome": "documento_1.pdf", "bytes": 7245000, "aberto": ""}}
    monkeypatch.setattr(nova, "guardar_o_documento", guardar)
    assert nova.tem_caminho(21, 1)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert guardados == [(21, 1)] and vez_da_plataforma_nova.gravadas == [(21, 2)]
    assert "1 sem vídeo guardada(s)" in resumo
    aula = cursos_robo.lista_do_curso(21)[0]
    assert aula["gravada_em"] and aula["sem_video"]


@pytest.mark.parametrize("sem_abrir, gravadas, parou", [({1}, [2, 3], "nenhuma aula por gravar"), ({1, 2}, [], "fora")])
def test_a_aula_que_nao_abre_fica_para_a_vez_seguinte_e_nao_prende_as_outras(vez_da_plataforma_nova, monkeypatch, tmp_path, sem_abrir,
                                                                           gravadas, parou):
    # 01/01/2027, das 16h08 às 17h08: a mesma aula do curso 30 não abriu em 8 tentativas, com 27 esperando depois dela. Duas
    # seguidas que não abrem ainda param a vez (o site fora).
    _mapa_com_a_lista([("Livros", [(f"Aula {n}", None, nova.DOCUMENTO) for n in (1, 2, 3)])])
    tentadas = []

    def guardar(d, numero, indice, pausa=None, agora=None, vigiar=None):
        tentadas.append(indice)
        if indice in sem_abrir:
            return None, {"problema": "a aula não abriu (fora)"}
        return str(tmp_path), {"telas": 2, "linhas": 4, "links": 0, "links_abertos": 0, "tipo": cursos_robo.SEM_VIDEO}
    monkeypatch.setattr(nova, "guardar_o_documento", guardar)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert tentadas == [n for n in sorted(sem_abrir) for _vez in (1, 2)] + gravadas and parou in resumo
    lista = cursos_robo.lista_do_curso(21)
    assert [n for n, aula in enumerate(lista, 1) if aula.get("gravada_em")] == gravadas
    # A que não abriu continua por gravar, sem check nenhum: a vez seguinte começa por ela.
    assert nova.aula_por_gravar() == (21, 1) and not lista[0].get("vista_em")
    # E o dia ainda não volta ao robô: falta uma aula.
    assert not cursos_robo.estado_da_noite().get("aulas_acabaram_em")


def test_a_vez_para_no_conteudo_sem_caminho_e_nao_pula_a_aula(vez_da_plataforma_nova):
    _mapa_com_a_lista([("Livros", [("Livro um", None, nova.OUTRO), ("Aula dois", 60, nova.VIDEO)])])
    resumo, _ajudante = vez_da_plataforma_nova()
    assert vez_da_plataforma_nova.gravadas == []
    assert nova.CONTEUDO_SEM_CAMINHO in resumo
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert any("curso 21, aula 1" in (detalhe or "") for _m, _p, _r, detalhe, _o in linhas)
    assert nova.aula_por_gravar() == (21, 1)


def _registros_das_repetidas():
    return [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in registro_processos.sequencia(
        cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DAS_REPETIDAS, "2000-01-01")]


def _aberta_pelo_endereco(site, aula, _pausa):
    site.aberta = next((m, a) for m, (_modulo, aulas) in enumerate(site.modulos) for a, dela in enumerate(aulas)
                       if dela[0] == aula["nome"])
    site.rolagem = 0
    return True, ""


def test_a_vez_confere_as_repetidas_e_grava_a_que_nao_e_igual(vez_da_plataforma_nova, monkeypatch, tmp_path):
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    monkeypatch.setattr(nova, "ORDEM", (27,))
    paginas = []
    monkeypatch.setattr(nova, "_pelo_endereco", _aberta_pelo_endereco)
    monkeypatch.setattr(nova, "guardar_o_texto_do_video", lambda d, numero, indice, nome, pausa, vigiar=None: (
        paginas.append((indice, nome)) or (str(tmp_path) if indice == 1 else None, {})))
    monkeypatch.setattr(nova, "guardar_a_publicacao", lambda d, numero, indice, pausa=None, agora=None, vigiar=None: (
        str(tmp_path), {"telas": 2, "linhas": 5, "links": 0, "links_abertos": 0, "tipo": cursos_robo.SEM_VIDEO}))
    # O painel liga a vez também só para a conferência.
    assert cursos_robo._aula_da_plataforma_nova()
    resumo, _ajudante = vez_da_plataforma_nova(site)
    assert vez_da_plataforma_nova.gravadas == [(27, 2), (27, 5)]
    assert "2 aula(s) gravada(s)" in resumo and "1 sem vídeo guardada(s)" in resumo and "nenhuma aula por gravar" in resumo
    assert _registros_das_repetidas() == [
        ("conferidas", "curso 27: 2 com a mesma duração, 1 com outra (vão ser gravadas); faltam 0")]
    # Por último, com tudo gravado, a página de cada repetida: os comentários daqui são outros.
    assert paginas == [(1, "Aula um"), (3, "Aula três")]
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in registro_processos.sequencia(
        cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DAS_PAGINAS, "2000-01-01")] == [
        ("lidas", "curso 27: 1 com algo para ler, 1 sem nada embaixo do vídeo; faltam 0")]
    assert not cursos_robo._aula_da_plataforma_nova()


def test_a_conferencia_que_para_diz_o_porque_e_a_ligacao_que_cai_e_religada_uma_vez(vez_da_plataforma_nova, monkeypatch):
    site, _fora = _produto_repetido_na_tela(monkeypatch)
    monkeypatch.setattr(nova, "ORDEM", (27,))
    conferir, quedas = nova.conferir_as_repetidas, []

    def cair(d, pausa, vigiar=None, maximo=1):
        quedas.append(1)
        if len(quedas) % 2:
            raise ConnectionError("a ligação caiu")
        return conferir(d, pausa, vigiar, maximo)
    monkeypatch.setattr(nova, "conferir_as_repetidas", cair)
    monkeypatch.setattr(cursos_robo, "pedido_entre_as_aulas", lambda: len(quedas) >= 4)
    resumo, _ajudante = vez_da_plataforma_nova(site)
    # Duas voltas, cada uma com a queda e a ligação nova; na 2ª, o robô pede o celular entre as aulas.
    assert len(quedas) == 4 and cursos_robo.ENTRE_AS_AULAS in resumo and vez_da_plataforma_nova.gravadas == []
    assert [resultado for resultado, _d in _registros_das_repetidas()] == ["conferidas"]
    # A que cai de novo logo depois de religada para a vez.
    monkeypatch.setattr(cursos_robo, "pedido_entre_as_aulas", lambda: False)
    monkeypatch.setattr(nova, "conferir_as_repetidas", lambda *args: (_ for _ in ()).throw(ConnectionError("caiu")))
    resumo, _ajudante = vez_da_plataforma_nova(site)
    assert f"parou: {cursos_robo.LIGACAO_CAIU}" in resumo


def _curso_22_sem_a_lista():
    """O curso 21 todo gravado e o curso 22 com o produto escolhido, ainda sem a lista das aulas."""
    nova.guardar_os_produtos(["Curso Um", "Curso Dois"])
    nova.escolher_o_produto(21, 1)
    nova.escolher_o_produto(22, 2)
    nova.guardar_a_lista(21, [{"modulo": "Começo", "nome": "Aula um", "segundos": 60, "tipo": nova.VIDEO}])
    cursos_robo.conferir_as_aulas(21, [1])


def test_a_vez_le_a_lista_do_curso_seguinte_e_segue_nele(vez_da_plataforma_nova, monkeypatch):
    # Sem a lista do curso seguinte, a vez parava, e o explorar que a lê pediria o celular no meio de uma aula.
    _curso_22_sem_a_lista()
    assert nova.curso_sem_a_lista() == 22 and nova.aula_por_gravar() is None
    lidas = []

    def preparar(d, numero, pausa):
        lidas.append(numero)
        lista = [{"modulo": "Começo", "nome": "Aula um", "segundos": 60, "tipo": nova.VIDEO}]
        nova.guardar_a_lista(numero, lista)
        return True, nova.descrever_a_lista(numero, lista, 0)
    monkeypatch.setattr(nova, "preparar_a_lista", preparar)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert lidas == [22] and vez_da_plataforma_nova.gravadas == [(22, 1)]
    assert resumo.startswith("1 aula(s) gravada(s)")
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert [resultado for _m, _p, resultado, _d, _o in linhas][0] == cursos_robo.LISTA_LIDA


def test_a_lista_que_nao_foi_lida_para_a_vez_sem_tentar_de_novo(vez_da_plataforma_nova, monkeypatch):
    _curso_22_sem_a_lista()
    lidas = []

    def preparar(d, numero, pausa):
        lidas.append(numero)
        raise RuntimeError("a ligação caiu")
    monkeypatch.setattr(nova, "preparar_a_lista", preparar)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert lidas == [22] and vez_da_plataforma_nova.gravadas == []
    # Na espera, a vez segue para o curso seguinte, que aqui ainda não tem o produto escolhido.
    assert "o curso 23 sem o produto escolhido" in resumo
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert [(resultado, detalhe) for _m, _p, resultado, detalhe, _o in linhas] == [
        (cursos_robo.LISTA_NAO_LIDA, "a lista do curso 22 não foi lida (RuntimeError)")]
    # Uma hora de espera antes de outra vez tentar: o painel não liga uma vez a cada 15 min só para a lista.
    assert nova.curso_sem_a_lista() is None and not cursos_robo._aula_da_plataforma_nova()
    depois = cursos_robo._agora() + timedelta(seconds=nova.ESPERA_DA_LISTA + 60)
    assert nova.curso_sem_a_lista(agora=depois) == 22


def test_a_lista_cuja_ligacao_caiu_e_lida_de_novo_na_hora(vez_da_plataforma_nova, monkeypatch):
    # 20/12/2026, às 05:45: a ligação com a leitura da tela caiu no fim da descida da formação antiga, e a vez esperava
    # 1 h para começar tudo de novo. Ela religa e lê a lista de novo na hora.
    import http.client
    _curso_22_sem_a_lista()
    lidas = []

    def preparar(d, numero, pausa):
        lidas.append(numero)
        if len(lidas) == 1:
            raise http.client.RemoteDisconnected("caiu")
        lista = [{"modulo": "Começo", "nome": "Aula um", "segundos": 60, "tipo": nova.VIDEO}]
        nova.guardar_a_lista(numero, lista)
        return True, nova.descrever_a_lista(numero, lista, 0)
    monkeypatch.setattr(nova, "preparar_a_lista", preparar)
    resumo, _ajudante = vez_da_plataforma_nova()
    assert lidas == [22, 22] and vez_da_plataforma_nova.gravadas == [(22, 1)]
    linhas = registro_processos.sequencia(cursos_robo.REGISTRO_DO_CURSO, cursos_robo.PROCESSO_DA_AULA, "2000-01-01")
    assert [resultado for _m, _p, resultado, _d, _o in linhas][:2] == [cursos_robo.LISTA_NAO_LIDA,
                                                                       cursos_robo.LISTA_LIDA]
    assert "de novo, com a ligação nova" in linhas[0][3]


def test_o_painel_liga_a_vez_para_ler_a_lista_do_curso_seguinte(bm, monkeypatch):
    monkeypatch.setattr(cursos_robo, "aula_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "curso_sem_a_lista", lambda mapa=None: None)
    monkeypatch.setattr(cursos_robo, "video_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    monkeypatch.setattr(cursos_robo, "na_madrugada", lambda config, agora=None: True)
    _curso_22_sem_a_lista()
    assert nova.aula_por_gravar() is None and cursos_robo.pode_comecar_a_noite()


def test_a_aula_que_so_abre_depois_do_curso_acorda_a_madrugada_sozinha(bm, monkeypatch):
    """
    Pedido do Rafael (31/12/2026, 16h00): com o curso terminado, as aulas que a plataforma só solta em 23/01 são gravadas sozinhas na
    madrugada de 24/01, sem parar as postagens do dia.
    """
    from datetime import datetime
    import time_machine
    monkeypatch.setattr(cursos_robo, "CURSO_EM_ANDAMENTO", False)
    monkeypatch.setattr(cursos_robo, "aula_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "curso_sem_a_lista", lambda mapa=None: None)
    monkeypatch.setattr(cursos_robo, "video_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    bm.db.salvar_config("shopee_video", {"robo_inicio": 0, "robo_fim": 24})
    vista = {"modulo": "M", "nome": "Um", "segundos": 300, "tipo": nova.VIDEO, "gravada_em": "2026-12-30 10:00:00",
             "vista_em": "2026-12-30 12:00:00"}
    abre = {"modulo": "M", "nome": "Dois", "segundos": None, "tipo": nova.VIDEO, nova.PRESA_ATE: "2027-01-23 10:55:00"}
    bm.db.salvar_config(cursos_robo.CHAVE_DO_MAPA, {"cursos": {
        str(numero): {"produto": f"Curso {numero}", "lista": [vista, abre] if numero == 30 else [vista]} for numero in nova.ORDEM}})

    def em(momento):
        return time_machine.travel(datetime.strptime(momento, "%Y-%m-%d %H:%M").replace(tzinfo=bm.fuso_horario), tick=False)
    for momento, grava in (("2027-01-10 01:00", False), ("2027-01-23 23:30", False), ("2027-01-24 00:05", True), ("2027-01-24 03:50", False),
                           ("2027-01-24 15:00", False), ("2027-01-25 01:00", True), ("2027-02-01 01:00", False)):
        with em(momento):
            assert cursos_robo.pode_comecar_a_noite() is grava, momento
            assert not cursos_robo.curso_o_dia_todo()
    # Enquanto falta uma delas, o robô começa às 4h, como em todo curso; o resto do dia é dele, e nos outros dias, o dia todo.
    for momento, horario in (("2027-01-20 15:00", (0, 24)), ("2027-01-24 15:00", (4, 24))):
        with em(momento):
            assert cursos_robo.horario_do_robo(0, 24) == horario, momento
    # A do explorar do Claude, para ver o site, também só nessas madrugadas.
    with em("2027-01-24 01:00"):
        assert cursos_robo.em_andamento() and nova.aula_por_gravar() == (30, 2)
    # Gravada, a madrugada seguinte volta a ser do robô.
    cursos_robo._mudar_o_curso(30, lambda dados: dados["lista"][1].update(gravada_em="2027-01-24 02:10:00"))
    with em("2027-01-25 01:00"):
        assert not cursos_robo.pode_comecar_a_noite() and cursos_robo.horario_do_robo(0, 24) == (0, 24)
    # A que repete o vídeo de outro curso e também só abriu depois: a madrugada é dela até a conferência, e a igual no segundo não a segura.
    repete = {"modulo": "M", "nome": "Três", "segundos": 300, "tipo": nova.VIDEO, nova.PRESA_ATE: "2027-01-20 10:55:00", nova.FORA: "no curso 2"}
    cursos_robo._mudar_o_curso(30, lambda dados: dados["lista"].append(repete))
    with em("2027-01-25 01:00"):
        assert cursos_robo.pode_comecar_a_noite() and cursos_robo.horario_do_robo(0, 24) == (4, 24)
    cursos_robo._mudar_o_curso(30, lambda dados: dados["lista"][2].update(exata=300))
    with em("2027-01-26 01:00"):
        assert not cursos_robo.pode_comecar_a_noite() and cursos_robo.horario_do_robo(0, 24) == (0, 24)


def test_a_lista_do_curso_seguinte_espera_as_aulas_que_faltam_do_curso_da_vez(bm):
    _curso_22_sem_a_lista()
    nova.guardar_a_lista(21, [{"modulo": "Começo", "nome": "Aula um", "segundos": 60, "tipo": nova.VIDEO},
                              {"modulo": "Começo", "nome": "Aula dois", "segundos": 60, "tipo": nova.VIDEO}])
    assert nova.curso_sem_a_lista() is None and nova.aula_por_gravar() == (21, 2)
    # A aula pulada nesta vez (a que não abriu) não deixa a vez ir ao curso seguinte.
    assert nova.aula_por_gravar(pular={(21, 2)}) is None and nova.curso_sem_a_lista() is None


class EbookNaTela:
    """O produto sem o Assista, de mentira: a página dele, com um cartão do módulo, e a página Conteúdos do cartão."""

    def __init__(self, linhas=((1, "Livro um"), (2, "Livro dois")), atraso=0):
        # atraso: quantas leituras da página Conteúdos vêm antes de as linhas chegarem.
        self.tela, self.toques, self.linhas, self.atraso = "produto", [], linhas, atraso

    def dump_hierarchy(self):
        if self.tela == "produto":
            return _xml([PAGINA, BARRA, _no("Button", (879, 810, 1039, 918), "R", clicavel=True),
                         _no("TextView", (204, 1351, 874, 1427), nova.NENHUM_CONTEUDO),
                         _no("TextView", (42, 1726, 249, 1802), "Módulos"),
                         _no("View", (42, 1831, 561, 2300), descricao="Livros", clicavel=True),
                         _no("View", (42, 1831, 561, 2300), rid=nova.ID_DO_CARTAO)])
        nos = [PAGINA, BARRA, _no("Button", (879, 309, 1039, 414), "R", clicavel=True),
               _no("TextView", (42, 561, 309, 637), nova.TITULO_DOS_CONTEUDOS),
               _no("Spinner", (42, 673, 462, 784), "Livros", clicavel=True)]
        self.atraso -= 1
        for posicao, (numero, nome) in enumerate(self.linhas if self.atraso < 0 else ()):
            y = 820 + posicao * 330
            nos += [_no("View", (42, y, 1039, y + 308), descricao=f"{numero} {nome}", clicavel=True),
                    _no("TextView", (63, y + 121, 118, y + 189), str(numero)),
                    _no("Image", (157, y + 24, 454, y + 203), descricao=f"{nome}.pdf"),
                    _no("TextView", (490, y + 21, 913, y + 216), nome),
                    _no("TextView", (548, y + 237, 679, y + 284), "Páginas")]
        return _xml(nos)

    def click(self, x, y):
        self.toques.append((x, y))
        if self.tela == "produto" and 42 <= x <= 561 and 1831 <= y <= 2300:
            self.tela = "conteudos"

    def swipe_points(self, pontos, tempo=None):
        pass


def _livros_escolhidos(monkeypatch):
    nova.guardar_os_produtos(["Curso Um", "Curso Dois", "Livro"])
    nova.escolher_o_produto(23, 3)
    monkeypatch.setattr(nova, "abrir_as_compras", lambda d, pausa: "")
    monkeypatch.setattr(nova, "abrir_o_produto", lambda d, nome, pausa: "")


def test_o_produto_sem_o_assista_tem_a_lista_pelos_cartoes_dos_modulos(bm, monkeypatch):
    # Os e-books (mapa de 19/12/2026): sem o Assista, a lista vem do cartão do módulo, na página Conteúdos dele.
    _livros_escolhidos(monkeypatch)
    site = EbookNaTela()
    assert nova.so_com_os_cartoes(site.dump_hierarchy())
    ok, texto = nova.preparar_a_lista(site, 23, lambda s: None)
    assert ok and "2 aula(s)" in texto and "Livro" not in texto
    assert site.toques == [(301, 2065)]
    lista = cursos_robo.lista_do_curso(23)
    assert [(aula["modulo"], aula["nome"], aula["tipo"]) for aula in lista] == [
        ("Livros", "Livro um", nova.DOCUMENTO), ("Livros", "Livro dois", nova.DOCUMENTO)]


def test_as_aulas_do_modulo_que_chegam_depois_do_titulo_entram_na_lista(bm, monkeypatch):
    # 26/12/2026, às 2h19: a página Conteúdos do curso 28 foi lida só com o título, e a lista não saiu.
    _livros_escolhidos(monkeypatch)
    ok, texto = nova.preparar_a_lista(EbookNaTela(atraso=4), 23, lambda s: None)
    assert ok and "2 aula(s)" in texto
    # O módulo que segue vazio continua barrando a lista.
    ok, texto = nova.preparar_a_lista(EbookNaTela(linhas=()), 23, lambda s: None)
    assert not ok and nova.SEM_AULAS in texto


def test_o_aviso_sem_conteudo_que_some_com_o_assista_nao_e_o_produto_sem_o_assista(bm, monkeypatch):
    # A página que ainda carrega mostra o aviso e os cartões antes do Assista: só a que segue assim é a dos e-books.
    _livros_escolhidos(monkeypatch)
    carregando = EbookNaTela().dump_hierarchy()
    pronta = _xml([PAGINA, BARRA, _no("Button", (879, 810, 1039, 918), "R", clicavel=True),
                   _no("Button", (42, 1300, 1039, 1420), "Assista", clicavel=True)])

    class Celular:
        def __init__(self):
            self.leituras, self.toques = 0, []

        def dump_hierarchy(self):
            self.leituras += 1
            if self.toques:
                return PLAYER_DEITADO
            return carregando if self.leituras == 1 else pronta

        def click(self, x, y):
            self.toques.append((x, y))
    celular = Celular()
    assert nova.abrir_o_player(celular, 23, lambda s: None) == ""
    assert celular.toques == [(540, 1360)]


def test_a_lista_dos_cartoes_com_a_numeracao_pulada_nao_e_guardada(bm, monkeypatch):
    _livros_escolhidos(monkeypatch)
    ok, texto = nova.preparar_a_lista(EbookNaTela(((1, "Livro um"), (3, "Livro três"))), 23, lambda s: None)
    assert not ok and "a numeração das aulas pulou" in texto
    assert not cursos_robo.lista_do_curso(23)


def test_o_explorar_toca_o_e_book_e_guarda_a_tela_sem_nomes(bm, monkeypatch):
    _livros_escolhidos(monkeypatch)
    site = EbookNaTela()
    assert nova.preparar_a_lista(site, 23, lambda s: None)[0]
    site.tela, site.toques = "produto", []
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, *args, **opcoes: casos.append(motivo))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    ok, texto = nova.passo_no_explorar(site, ["ver", "23", "2"], lambda s: None)
    assert ok and texto == "aula 2 do curso 23 tocada; a tela de depois nos casos"
    # O cartão do módulo e, na página Conteúdos, o título da 2ª linha.
    assert site.toques == [(301, 2065), (701, 1268)] and casos == ["aula tocada"]


# O curso em que os cartões são só imagens (mapa de 25/12/2026): 22 módulos, um deles sem nenhuma aula e um comprido.
MODULOS_DO_26 = [(f"Módulo {letra}", [f"Aula {letra}{n}" for n in range(1, 1 + quantas)])
                 for letra, quantas in zip("ABCDEFGHIJKLMNOPQRSTUV", [1, 3, 0, 9, 2, 1, 1, 2, 3, 1, 1, 2, 14, 1, 2, 1, 1, 3, 1, 1, 2, 1])]


class CursoDosCartoes:
    """O site do curso 26, de mentira: a página do produto, a página Conteúdos com a escolha do módulo e a página da aula."""
    PASSO = 84                              # px de um módulo ao seguinte na lista da escolha
    CARTOES = ((1, 936), (12, 2206))        # (o módulo que o cartão abre, o alto dele na página do produto)

    def __init__(self, modulos=MODULOS_DO_26, demora=2, nome_parado=False):
        self.modulos, self.demora, self.nome_parado = modulos, demora, nome_parado
        self.tela, self.rolada, self.toques = "produto", 0, []
        self.modulo, self.lista, self.faltam, self.de_antes = 0, None, 0, 0
        self.aula, self.com_nome = None, False      # com_nome: os cartões dizem o nome do módulo
        self.presas = {}                            # {posição do módulo: a etiqueta das aulas dele ainda não liberadas}

    # --- a tela
    def _aulas(self):
        return self.modulos[self.de_antes if self.faltam else self.modulo][1]

    def _pagina(self):
        if self.tela == "produto":
            nos = [_no("Image", (0, 120, 1080, 697), descricao="CAPA.jpg")]
            for vez, (_modulo, y) in enumerate(self.CARTOES):
                nos += [_no("TextView", (42, y - 105, 532, y - 29), f"SEÇÃO {vez}")]
                nomes = (self.modulos[_modulo][0], self.modulos[_modulo + 1][0]) if self.com_nome else (
                    f"{vez} img.jpg", "ChatGPT Image 30 de jul. de 2026.png")
                for x, arquivo in zip((42, 577), nomes):
                    nos += [_no("View", (x, y, x + 519, y + 864), descricao=arquivo, clicavel=True),
                            _no("View", (x, y, x + 519, y + 864), rid=nova.ID_DO_CARTAO)]
            return nos, (663, 771), 3100
        if self.tela == "aula":
            modulo, numero = self.aula
            nos = [_no("Image", (0, 309, 1080, 918), descricao=self.modulos[modulo][1][numero]),
                   _no("TextView", (65, 768, 147, 813), "0:00"), _no("TextView", (186, 768, 294, 813), "4:56"),
                   _no("TextView", (42, 1083, 1039, 1138), f"{self.modulos[modulo][0]} • Conteúdo {numero + 1}"),
                   _no("TextView", (42, 1135, 1039, 1222), self.modulos[modulo][1][numero]),
                   _no("View", (42, 2251, 1039, 2359), descricao="Próximo conteúdo", clicavel=True)]
            return nos, (162, 267), 2700
        nos = [_no("TextView", (42, 1464, 309, 1542), nova.TITULO_DOS_CONTEUDOS),
               _no("Spinner", (42, 1579, 462, 1689), self.modulos[self.de_antes if self.nome_parado else self.modulo][0], clicavel=True)]
        etiqueta = self.presas.get(self.de_antes if self.faltam else self.modulo)
        for posicao, nome in enumerate(self._aulas()):
            y = 1726 + posicao * 300
            if etiqueta:
                nos += [_no("View", (42, y, 1039, y + 220), descricao=f"{posicao + 1} {etiqueta} {nome}.mp4 {nome}", clicavel=True),
                        _no("TextView", (65, y + 79, 123, y + 144), str(posicao + 1)),
                        _no("TextView", (238, y + 55, 441, y + 142), etiqueta),
                        _no("Image", (168, y + 24, 464, y + 202), descricao=f"{nome}.mp4"),
                        _no("TextView", (504, y + 79, 782, y + 144), nome)]
                continue
            nos += [_no("View", (42, y, 1039, y + 263), descricao=f"{posicao + 1} {nome}.mp4 {nome} 04 min", clicavel=True),
                    _no("TextView", (65, y + 100, 123, y + 165), str(posicao + 1)),
                    _no("Image", (168, y + 24, 464, y + 202), descricao=f"{nome}.mp4"),
                    _no("TextView", (504, y + 63, 782, y + 129), nome), _no("TextView", (559, y + 152, 677, y + 197), "04 min")]
        return nos, (162, 267), 1800 + 300 * len(self._aulas())

    def _caixa_da_lista(self):
        """A parte que rola: com a seta do alto fora do começo e com a do pé antes do fim."""
        fim = len(self.modulos) * self.PASSO + 40
        return (42, 563 if self.lista <= 0 else 626, 1029, 1571 if self.lista + 1008 >= fim else 1508)

    def dump_hierarchy(self):
        if self.lista is not None:
            x1, y1, x2, y2 = self._caixa_da_lista()
            nomes = "".join(
                f'<node class="android.widget.TextView" bounds="[136,{max(120, y)}][600,{min(PE, y + 56)}]" text={quoteattr(nome)} />'
                for i, (nome, _aulas) in enumerate(self.modulos) for y in [589 + i * self.PASSO - self.lista] if y + 56 > 120 and y < PE)
            return ('<hierarchy><node class="android.webkit.WebView" bounds="[0,120][1080,2394]" text="">'
                    '<node class="android.widget.ListView" clickable="true" bounds="[42,561][1031,1574]" text="">'
                    f'<node class="android.view.View" scrollable="true" bounds="[{x1},{y1}][{x2},{y2}]" text="">{nomes}</node></node></node>'
                    "</hierarchy>")
        self.faltam = max(0, self.faltam - 1)
        nos, (y1, y2), _altura = self._pagina()
        na_tela = [_no("WebView", (0, 120, 1080, PE)), _no("Button", (879, y1, 1039, y2), "R", clicavel=True)]
        for classe, (a, b, c, d), *resto in nos:
            b, d = max(120, b - self.rolada), min(PE, d - self.rolada)
            if d > b:
                na_tela.append((classe, (a, b, c, d), *resto))
        return _xml(na_tela)

    # --- o dedo
    def click(self, x, y):
        self.toques.append((x, y))
        if self.lista is not None:
            _x1, y1, _x2, y2 = self._caixa_da_lista()
            escolhido = (y - 589 + self.lista) // self.PASSO
            if y1 <= y <= y2 and 0 <= escolhido < len(self.modulos):
                self.de_antes, self.faltam, self.modulo, self.lista = self.modulo, self.demora, escolhido, None
                self.rolada = 0
            return
        y += self.rolada
        if self.tela == "produto":
            modulo = next((modulo for modulo, alto in self.CARTOES if alto <= y <= alto + 864), None)
            if modulo is not None:
                self.tela, self.modulo, self.rolada = "conteudos", modulo, 0
        elif self.tela == "aula" and 2251 <= y <= 2359:
            # O Próximo daqui não passa do fim do módulo.
            self.aula, self.rolada = (self.aula[0], min(self.aula[1] + 1, len(self.modulos[self.aula[0]][1]) - 1)), 0
        elif self.tela == "conteudos" and 1579 <= y <= 1689 and x <= 462:
            # A lista abre com o módulo de agora à vista.
            self.lista = max(0, min(self.modulo * self.PASSO - 400, len(self.modulos) * self.PASSO + 40 - 1008))
        elif self.tela == "conteudos" and y >= 1726 and (y - 1726) // 300 < len(self._aulas()):
            self.tela, self.aula, self.rolada = "aula", (self.modulo, (y - 1726) // 300), 0

    def swipe_points(self, pontos, tempo=None):
        anda = pontos[0][1] - pontos[-1][1]
        if self.lista is not None:
            self.lista = max(0, min(self.lista + anda, len(self.modulos) * self.PASSO + 40 - 1008))
        else:
            self.rolada = max(0, min(self.rolada + anda, max(0, self._pagina()[2] - PE)))

    def app_current(self):
        return {"package": "com.android.chrome"}


@pytest.fixture
def curso_dos_cartoes(bm, monkeypatch):
    """O curso 26 escolhido na lista de compras e o site dele aberto na página do produto."""
    nova.guardar_os_produtos(["Curso Um", "Método"])
    nova.escolher_o_produto(26, 2)
    site = CursoDosCartoes()

    def abrir(d, nome, pausa):
        site.tela, site.rolada, site.lista = "produto", 0, None
        return ""
    monkeypatch.setattr(nova, "abrir_as_compras", lambda d, pausa: "")
    monkeypatch.setattr(nova, "abrir_o_produto", abrir)
    return site


def test_o_curso_de_cartoes_so_com_imagem_tem_a_lista_pela_escolha_do_modulo(curso_dos_cartoes):
    # Em 25/12/2026, às 13h33, a página do curso 26 não tinha o Assista nem o nome dos módulos, e o celular ficou parado.
    ok, texto = nova.preparar_a_lista(curso_dos_cartoes, 26, lambda s: None)
    assert ok and "53 aula(s)" in texto and "Aula" not in texto and "Módulo" not in texto
    lista = cursos_robo.lista_do_curso(26)
    assert [(aula["modulo"], aula["nome"]) for aula in lista] == [(nome, aula) for nome, aulas in MODULOS_DO_26 for aula in aulas]
    assert {(aula["segundos"], aula["tipo"]) for aula in lista} == {(240, nova.VIDEO)} and nova.curso(26)["pela_escolha"] is True
    from conftest import consultar
    assert consultar("SELECT detalhe FROM registro_processos WHERE resultado = 'lista pela escolha do módulo'")[0] == \
        "22 módulo(s), 1 sem aula"


def test_os_cartoes_com_nome_em_fila_tambem_saem_da_escolha_do_modulo(curso_dos_cartoes, monkeypatch):
    # 26/12/2026: a página do curso 28 mostra dois cartões com o nome, numa fila que anda para o lado, e o 1º módulo dele é vazio: a lista
    # pelos cartões seria só a dos dois.
    curso_dos_cartoes.com_nome = True
    monkeypatch.setattr(nova, "abrir_o_player", lambda d, numero, pausa: nova.abrir_o_produto(d, "", pausa) or nova.SO_OS_CARTOES)
    ok, texto = nova.preparar_a_lista(curso_dos_cartoes, 26, lambda s: None)
    assert ok and "53 aula(s)" in texto and nova.curso(26)["pela_escolha"] is True


def test_as_aulas_do_modulo_de_antes_nao_entram_no_seguinte(curso_dos_cartoes):
    # O nome do módulo muda na hora, e as aulas dele chegam depois.
    curso_dos_cartoes.demora = 5
    assert nova.preparar_a_lista(curso_dos_cartoes, 26, lambda s: None)[0]
    assert len(cursos_robo.lista_do_curso(26)) == sum(len(aulas) for _nome, aulas in MODULOS_DO_26)


def test_o_modulo_que_nao_abre_nao_deixa_a_lista_pela_metade(curso_dos_cartoes, monkeypatch):
    curso_dos_cartoes.click = lambda x, y, tocar=curso_dos_cartoes.click: None if curso_dos_cartoes.lista is not None else tocar(x, y)
    ok, texto = nova.preparar_a_lista(curso_dos_cartoes, 26, lambda s: None)
    assert not ok and nova.SEM_O_MODULO in texto and not cursos_robo.lista_do_curso(26)


def test_a_aula_ainda_nao_liberada_entra_na_lista_com_a_hora_em_que_abre(curso_dos_cartoes, relogio):
    # Em 26/12/2026, às 4h32, o curso 30 soltava um dia do plano por dia: as linhas sem a duração pareciam módulos vazios, e, com a página
    # descida num deles, a escolha do módulo seguinte não abria.
    relogio("04:32")
    agora = cursos_robo._agora()
    curso_dos_cartoes.presas = {12: "Disponível em 2 dias", 21: "Disponível em 12h"}
    ok, texto = nova.preparar_a_lista(curso_dos_cartoes, 26, lambda s: None)
    assert ok and "53 aula(s)" in texto
    lista = cursos_robo.lista_do_curso(26)
    presas = [aula for aula in lista if aula.get(nova.PRESA_ATE)]
    assert {aula["modulo"] for aula in presas} == {MODULOS_DO_26[12][0], MODULOS_DO_26[21][0]}
    assert {(aula["segundos"], aula["tipo"]) for aula in presas} == {(None, nova.VIDEO)}
    # "Em 2 dias" pode ser quase três, e "em 12h", quase treze.
    for aula in presas:
        ate = agora + (timedelta(days=3) if aula["modulo"] == MODULOS_DO_26[12][0] else timedelta(hours=13))
        assert cursos_robo._texto(ate) <= aula[nova.PRESA_ATE] <= cursos_robo._texto(ate + timedelta(minutes=2)), aula
    ultima = f"{agora + timedelta(days=3):%d/%m}"
    assert f"{len(presas)} ainda não liberada(s) pela plataforma, {len(presas)} nova(s), a última até {ultima}" in texto


def test_a_etiqueta_diz_quando_a_aula_abre():
    agora = cursos_robo._agora()
    for etiqueta, espera in (("Disponível em 12h", timedelta(hours=13)), ("Disponível em 1 dia", timedelta(days=2)),
                             ("Disponível em 30 min", timedelta(minutes=31)), ("Disponível em 1 mês", timedelta(days=62)),
                             ("Disponível em breve", timedelta(days=1))):
        assert nova.quando_abre(etiqueta, agora) == cursos_robo._texto(agora + espera), etiqueta


def test_a_leitura_que_parou_no_meio_segue_dos_modulos_que_faltam(curso_dos_cartoes, monkeypatch):
    # Em 26/12/2026, a lista do curso 30 parou no 28º dos 55 módulos, com 20 minutos de leitura perdidos.
    site, abertos, de_verdade = curso_dos_cartoes, [], nova.por_o_modulo

    def por_o_modulo(d, nomes, indice, pausa, de_antes=()):
        abertos.append(indice)
        return "a escolha do módulo não abriu" if indice == 14 and abertos.count(14) <= nova.VEZES_DO_MODULO else de_verdade(
            d, nomes, indice, pausa, de_antes)
    monkeypatch.setattr(nova, "por_o_modulo", por_o_modulo)
    ok, texto = nova.preparar_a_lista(site, 26, lambda s: None)
    assert not ok and "o módulo 15" in texto and not cursos_robo.lista_do_curso(26)
    abertos.clear()
    abertos.extend([14] * nova.VEZES_DO_MODULO)
    ok, texto = nova.preparar_a_lista(site, 26, lambda s: None)
    assert ok and "53 aula(s)" in texto and min(abertos) == 14
    assert [(aula["modulo"], aula["nome"]) for aula in cursos_robo.lista_do_curso(26)] == [
        (nome, aula) for nome, aulas in MODULOS_DO_26 for aula in aulas]
    # A lista guardada leva a leitura pela metade; e a de ontem não vale mais.
    assert nova.PELA_METADE not in nova.curso(26)
    nova._guardar_o_modulo_lido(26, ["Módulo A"], 0, [])
    assert nova._modulos_ja_lidos(26, ["Módulo A"]) == {0: []} and nova._modulos_ja_lidos(26, ["Módulo B"]) == {}
    depois = cursos_robo._agora() + timedelta(seconds=nova.PELA_METADE_VALE + 60)
    assert nova._modulos_ja_lidos(26, ["Módulo A"], depois) == {}


def test_a_aula_ainda_nao_liberada_espera_sem_segurar_os_cursos_seguintes(bm):
    nova.guardar_os_produtos(["Curso Um", "Curso Dois"])
    nova.escolher_o_produto(21, 1)
    nova.escolher_o_produto(22, 2)
    ate = cursos_robo._texto(cursos_robo._agora() + timedelta(days=2))
    aulas = [{"modulo": "M", "nome": "Um", "segundos": 60, "tipo": nova.VIDEO},
             {"modulo": "M", "nome": "Dois", "segundos": None, "tipo": nova.VIDEO, nova.PRESA_ATE: ate}]
    nova.guardar_a_lista(21, aulas)
    assert nova.aula_por_gravar() == (21, 1)
    cursos_robo.conferir_as_aulas(21, [1])
    assert nova.aula_por_gravar() is None and nova.curso_sem_a_lista() == 22        # o curso seguinte, sem a lista
    nova.guardar_a_lista(22, aulas[:1])
    assert nova.aula_por_gravar() == (22, 1)
    # A hora dela chegou: ela volta à frente, na ordem dos cursos.
    aulas[1][nova.PRESA_ATE] = cursos_robo._texto(cursos_robo._agora() - timedelta(minutes=1))
    nova.guardar_a_lista(21, aulas)
    assert nova.aula_por_gravar() == (21, 2)


@pytest.mark.parametrize("modulo, aula", [("Módulo A", "Aula A1"), ("Módulo M", "Aula M14"), ("Módulo V", "Aula V1")])
def test_a_aula_do_curso_de_cartoes_abre_pela_escolha_e_a_seguinte_pelo_proximo(curso_dos_cartoes, modulo, aula):
    site = curso_dos_cartoes
    assert nova.preparar_a_lista(site, 26, lambda s: None)[0]
    lista = cursos_robo.lista_do_curso(26)
    indice = next(i for i, uma in enumerate(lista, 1) if (uma["modulo"], uma["nome"]) == (modulo, aula))
    assert nova.ir_para_a_aula(site, 26, indice, lambda s: None) == (True, "")
    assert nova.aula_na_tela(site.dump_hierarchy(), lista[indice - 1])
    if aula == "Aula A1":
        # A do módulo seguinte não vem pelo Próximo do site de mentira: a escolha a abre.
        assert nova.ir_para_a_aula(site, 26, 2, lambda s: None) == (True, "") and site.aula == (1, 0)
        site.toques.clear()
        assert nova.ir_para_a_aula(site, 26, 3, lambda s: None) == (True, "") and site.aula == (1, 1) and len(site.toques) == 1


def test_o_modulo_abre_com_o_nome_do_de_antes_na_leitura_da_tela(curso_dos_cartoes):
    # Em 25/12/2026, às 15h24, a tela mostrava o módulo tocado e as aulas dele, e a leitura ainda dizia o nome do de antes: a 2ª aula do
    # curso 26 não abriu.
    site = curso_dos_cartoes
    assert nova.preparar_a_lista(site, 26, lambda s: None)[0]
    site.nome_parado = True
    lista = cursos_robo.lista_do_curso(26)
    indice = next(i for i, uma in enumerate(lista, 1) if uma["nome"] == "Aula M14")
    assert nova.ir_para_a_aula(site, 26, indice, lambda s: None) == (True, "")
    assert nova.aula_na_tela(site.dump_hierarchy(), lista[indice - 1])


def test_o_curso_com_o_assista_e_cartoes_de_imagem_abre_pelo_assista(bm, monkeypatch):
    # O Assista vale mais que os cartões, mesmo quando ele chega depois deles na tela.
    _livros_escolhidos(monkeypatch)
    site, telas = CursoDosCartoes(), []

    def tela():
        telas.append(1)
        if site.toques:
            return PLAYER_DEITADO
        cartoes = site.dump_hierarchy()
        assista = _xml([_no("Button", (42, 1300, 1039, 1420), "Assista", clicavel=True)])
        return cartoes if len(telas) == 1 else cartoes.replace("</hierarchy>", assista.replace("<hierarchy>", ""))

    class Celular:
        dump_hierarchy = staticmethod(tela)
        click = staticmethod(lambda x, y: site.toques.append((x, y)))
    assert nova.abrir_o_player(Celular(), 23, lambda s: None) == "" and site.toques == [(540, 1360)]


class ProdutoQueCarrega:
    """A página de um produto, de mentira: o Assista só no alto dela, e só depois de `atraso` leituras, na abertura `na_abertura`."""

    def __init__(self, atraso=0, na_abertura=1, cartoes=False):
        # cartoes: no pé da página, a fila dos cartões dos módulos.
        self.atraso, self.na_abertura, self.aberturas, self.leituras, self.cartoes = atraso, na_abertura, 0, 0, cartoes
        self.descida, self.toques, self.arrastos = 0, [], 0

    def abrir(self, *_args):
        self.aberturas, self.leituras, self.descida = self.aberturas + 1, 0, 0
        return ""

    def dump_hierarchy(self):
        self.leituras += 1
        if self.toques:
            return PLAYER_DEITADO
        nos = [PAGINA, BARRA, _no("Button", (879, 663, 1039, 771), "R", clicavel=True),
               _no("TextView", (42, 1600 - self.descida, 249, 1676 - self.descida), "Módulos")]
        if self.leituras > self.atraso and self.aberturas == self.na_abertura and not self.descida:
            nos.append(_no("Button", (42, 1300, 1039, 1420), "Assista", clicavel=True))
        if self.cartoes and self.descida >= 500:
            for x1, x2, nome in ((42, 561, "Módulo um"), (577, 1080, "Módulo dois")):
                nos += [_no("View", (x1, 1200, x2, 2060), descricao=nome, clicavel=True), _no("View", (x1, 1200, x2, 2060), rid=nova.ID_DO_CARTAO)]
        return _xml(nos)

    def click(self, x, y):
        self.toques.append((x, y))

    def swipe_points(self, pontos, tempo=None):
        self.arrastos += 1
        self.descida = min(500, self.descida + 250)


@pytest.mark.parametrize("atraso, na_abertura, porque, aberturas", [(3, 1, "", 1), (0, 2, "", 2), (0, 9, nova.SEM_O_ASSISTA, 3)])
def test_o_assista_que_demora_nao_passa_com_a_rolagem(bm, monkeypatch, atraso, na_abertura, porque, aberturas):
    # 26/12/2026, às 2h43: a página do curso 30 foi rolada até o pé antes de o alto dela chegar, e a lista não saiu.
    _livros_escolhidos(monkeypatch)
    site = ProdutoQueCarrega(atraso, na_abertura)
    monkeypatch.setattr(nova, "abrir_o_produto", site.abrir)
    assert nova.abrir_o_player(site, 23, lambda s: None) == porque and site.aberturas == aberturas
    assert site.toques == ([] if porque else [(540, 1360)]) and (aberturas > 1 or not site.arrastos)
    # Sem o Assista em nenhuma, o caso que vem depois mostra o alto da página, e não o pé dela.
    assert not site.descida


def test_o_produto_sem_o_assista_e_sem_o_aviso_vai_pelos_cartoes_do_pe_da_pagina(bm, monkeypatch):
    # 26/12/2026, às 3h37: a página do curso 30 tem a capa, os grupos e, embaixo, a fila dos cartões, sem o Assista nem o aviso dos e-books.
    _livros_escolhidos(monkeypatch)
    site = ProdutoQueCarrega(na_abertura=9, cartoes=True)
    monkeypatch.setattr(nova, "abrir_o_produto", site.abrir)
    assert nova.abrir_o_player(site, 23, lambda s: None) == nova.SO_OS_CARTOES and not site.toques and not site.descida
    assert nova._ate_os_cartoes(site, lambda s: None) and site.descida == 500


def test_o_painel_nao_liga_a_vez_so_para_parar_no_conteudo_sem_caminho(bm, monkeypatch):
    monkeypatch.setattr(cursos_robo, "aula_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "curso_sem_a_lista", lambda mapa=None: None)
    monkeypatch.setattr(cursos_robo, "video_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    monkeypatch.setattr(cursos_robo, "na_madrugada", lambda config, agora=None: True)
    _mapa_com_a_lista([("Livros", [("Livro um", None, nova.OUTRO), ("Aula dois", 60, nova.VIDEO)])])
    assert nova.aula_por_gravar() == (21, 1) and not nova.tem_caminho(21, 1) and nova.tem_caminho(21, 2)
    assert not cursos_robo.pode_comecar_a_noite()


def test_o_explorar_diz_os_cursos_novos_so_em_numeros(bm):
    _mapa_com_a_lista()
    ok, texto = cursos_robo._passo_do_curso(None, ["nova"], lambda s: None)
    assert ok and "curso 21" in texto and "Curso Um" not in texto and "Aula" not in texto
    assert cursos_robo._passo_do_curso(None, ["nova", "escolher", "9", "1"], lambda s: None)[0] is False


def test_nenhum_nome_da_plataforma_no_codigo():
    # Os nomes da plataforma e do site ficam fora do repositório (DECISOES.md, Trabalho com o Claude).
    with open(os.path.join(os.path.dirname(nova.__file__), "cursos_plataforma_nova.py"), encoding="utf-8") as arquivo:
        texto = arquivo.read().casefold()
    assert not any(nome in texto for nome in ("hub" + "la", "milion" + "ária", "kiw" + "ify"))


def test_o_registro_usa_os_mesmos_nomes_do_curso_de_antes():
    # O checkup conta os processos pelo texto: os da plataforma nova são os mesmos do cursos_robo.
    assert nova.REGISTRO_DO_CURSO == cursos_robo.REGISTRO_DO_CURSO
    assert nova.PROCESSO_DA_TELA == cursos_robo.PROCESSO_DA_TELA


def test_o_painel_liga_a_vez_tambem_para_os_cursos_novos(bm, monkeypatch):
    # Com os cursos de antes todos gravados, o painel só ligava a vez com aula da plataforma de antes ou vídeo do
    # YouTube por gravar: a vez nunca chegaria aos cursos novos.
    monkeypatch.setattr(cursos_robo, "aula_por_gravar", lambda pular=(): None)
    monkeypatch.setattr(cursos_robo, "curso_sem_a_lista", lambda mapa=None: None)
    monkeypatch.setattr(cursos_robo, "disco_usado", lambda caminho=None: 20)
    monkeypatch.setattr(cursos_robo, "na_madrugada", lambda config, agora=None: True)
    assert not cursos_robo.pode_comecar_a_noite()
    _mapa_com_a_lista()
    assert cursos_robo.pode_comecar_a_noite()


class PublicacaoNaTela:
    """A página de uma publicação de mentira, que rola: o texto, o convite de um grupo e, no fim, a lista do módulo."""

    def __init__(self):
        self.rolagem, self.fotos = 0, []

    def dump_hierarchy(self):
        y = ALTO - self.rolagem
        nos = [PAGINA, BARRA, _no("TextView", (42, y + 210, 1039, y + 265), "Módulo dois • Conteúdo 1"),
               _no("TextView", (42, y + 262, 1039, y + 430), "Texto do curso"),
               _no("Button", (42, y + 567, 333, y + 672), "Concluir", clicavel=True),
               _no("TextView", (84, y + 1260, 963, y + 1830), "Um parágrafo da publicação."),
               _no("View", (84, y + 1910, 795, y + 1965), descricao="https://t.me/+convite", clicavel=True),
               _no("TextView", (84, y + 1910, 795, y + 1965), "https://t.me/+convite"),
               _no("TextView", (84, y + 2400, 963, y + 2600), "O fim do texto."),
               _no("Button", (42, y + 2900, 1039, y + 3080), "1 Módulo dois 2 conteúdo(s) 0%", clicavel=True)]
        return _xml([no for no in nos if no[1][3] > ALTO and no[1][1] < PE])

    def screenshot(self):
        class Foto:
            def convert(self, modo):
                return self

            def copy(self):
                return self

            def thumbnail(self, tamanho):
                pass

            def save(self, caminho, *args, **opcoes):
                open(caminho, "wb").close()
        self.fotos.append(self.rolagem)
        return Foto()

    def swipe_points(self, pontos, tempo=None):
        self.rolagem = min(self.rolagem + pontos[0][1] - pontos[1][1], 1600)


def test_a_publicacao_e_guardada_com_as_telas_o_texto_e_o_convite_so_anotado(bm, monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    _mapa_com_a_lista([("Módulo dois", [("Texto do curso", None, nova.PUBLICACAO), ("Aula", 60, nova.VIDEO)])])
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    site = PublicacaoNaTela()
    pasta, info = nova.guardar_a_publicacao(site, 21, 1, lambda s: None)
    assert pasta and info["tipo"] == cursos_robo.SEM_VIDEO and info["telas"] == len(site.fotos) >= 2
    texto = open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()
    assert "Um parágrafo da publicação." in texto and "O fim do texto." in texto and "Concluir" not in texto
    assert "https://t.me/+convite (convite de grupo: nunca aberto)" in texto
    assert json.load(open(os.path.join(pasta, "aula.json"), encoding="utf-8"))["links"] == 1


class PaginaComComentarios(PublicacaoNaTela):
    """
    A página da videoaula com os comentários dos alunos, como a do Motorola de 25/12/2026, às 17h12 (os casos do explorar), com
    nomes inventados: as respostas fechadas no "1 resposta", que continua com o mesmo rótulo depois de aberto, e o Ver mais,
    que traz os seguintes e some.
    """

    def __init__(self, mudos=False):
        super().__init__()
        self.abertas, self.todos, self.toques, self.mudos = set(), False, [], mudos
        # (quem, quando, o que disse, [as respostas]): o 1º à vista e, com o Ver mais, os outros.
        self.comentarios = [("Fulana de Tal", "há um mês", "Tenho receio de errar", [("Professora", "há 2 dias", "Exato!")]),
                            ("Beltrano", "há uma hora", "Muito bom", []),
                            ("Sicrana", "agora", "E o link?", [("Professora", "agora", "Está embaixo"), ("Fulana", "agora", "Achei")])]

    def _itens(self):
        y, itens = 900, [("TextView", (42, 700, 385, 776), f"{4 if not self.todos else 6} comentários"),
                         ("TextView", (661, 716, 897, 761), "Mais recentes"), ("TextView", (80, 830, 110, 870), "R"),
                         ("TextView", (175, 850, 400, 890), "0/1050 caracteres")]
        for quem, quando, disse, respostas in self.comentarios if self.todos else self.comentarios[:1]:
            itens += [("TextView", (80, y + 20, 110, y + 60), quem[0]), ("TextView", (175, y, 480, y + 52), quem),
                      ("TextView", (500, y + 2, 700, y + 49), quando), ("TextView", (175, y + 60, 1039, y + 160), disse),
                      ("Button", (175, y + 180, 480, y + 280), "Responder")]
            y += 300
            if respostas:
                rotulo = f"{len(respostas)} resposta" + ("s" if len(respostas) > 1 else "")
                itens.append(("Button", (175, y, 475, y + 97), rotulo))
                y += 130
                for dele, dela, dita in respostas if quem in self.abertas else ():
                    itens += [("Image", (273, y, 338, y + 68), ""), ("TextView", (367, y, 632, y + 52), dele),
                              ("TextView", (651, y + 2, 832, y + 49), dela), ("TextView", (367, y + 65, 1039, y + 133), dita),
                              ("Button", (367, y + 150, 669, y + 250), "Responder")]
                    y += 280
        if not self.todos:
            itens.append(("Button", (391, y + 60, 687, y + 157), "Ver mais"))
        return itens + [("Button", (42, y + 300, 1039, y + 480), "1 Módulo dois 2 conteúdo(s) 0%"),
                        ("Button", (42, y + 480, 1039, y + 2400), "2 Módulo três 9 conteúdo(s) 0%")]

    def _a_vista(self):
        return [(classe, (x1, y1 - self.rolagem, x2, y2 - self.rolagem), texto) for classe, (x1, y1, x2, y2), texto in self._itens()
                if y2 - self.rolagem > ALTO and y1 - self.rolagem < PE]

    def dump_hierarchy(self):
        return _xml([PAGINA, BARRA] + [_no(classe, caixa, texto, clicavel=classe == "Button")
                                       for classe, caixa, texto in self._a_vista()])

    def swipe_points(self, pontos, tempo=None):
        self.rolagem += pontos[0][1] - pontos[1][1]

    def click(self, x, y):
        tocado = next(texto for classe, (x1, y1, x2, y2), texto in self._a_vista()
                      if classe == "Button" and x1 <= x <= x2 and y1 <= y <= y2)
        self.toques.append(tocado)
        if self.mudos:
            return
        if tocado == "Ver mais":
            self.todos = True
            return
        # Quem tem as respostas no botão tocado: o último nome de comentário acima dele. Tocado de novo, ele as fecharia.
        quem = [texto for classe, (x1, _y1, _x2, y2), texto in self._a_vista()
                if x1 == 175 and y2 < y and texto in [c[0] for c in self.comentarios]][-1]
        assert quem not in self.abertas, "tocado de novo, o botão fecha as respostas"
        self.abertas.add(quem)


def test_os_comentarios_e_as_respostas_sao_lidos_todos_e_sem_os_nomes(bm, monkeypatch, tmp_path):
    # Regra do Rafael (25/12/2026, às 17h09): "vendo o curso vendo os comentários os links, vendo tudo q tem direito".
    site = PaginaComComentarios()
    textos, links, _telas, parou = nova._ler_a_pagina(site, str(tmp_path), lambda s: None)
    assert parou == nova.NA_LISTA_DOS_MODULOS and links == []
    assert site.toques == ["1 resposta", "Ver mais", "2 respostas"]          # nunca o Responder, e cada um uma vez
    assert nova.texto_embaixo_do_video(textos, "Aula")[1:] == [
        "Comentário, há um mês", "Tenho receio de errar", "Resposta, há 2 dias", "Exato!", "Comentário, há uma hora", "Muito bom",
        "Comentário, agora", "E o link?", "Resposta, agora", "Está embaixo", "Resposta, agora", "Achei"]
    assert nova.comentarios_lidos(textos)["comentarios"] == 6
    assert not any(nome in " ".join(textos) for nome in ("Fulana", "Beltrano", "Sicrana", "Professora"))


def test_o_botao_dos_comentarios_que_nao_abre_nao_segura_a_leitura(bm, tmp_path):
    site = PaginaComComentarios(mudos=True)
    textos, _links, _telas, parou = nova._ler_a_pagina(site, str(tmp_path), lambda s: None)
    assert parou == nova.NA_LISTA_DOS_MODULOS and site.toques == ["1 resposta"] * nova.TOQUES_SEM_EFEITO
    assert nova.comentarios_lidos(textos) == {"comentarios": 1, "comentarios_na_conta": 4}


CONTA_DAS_PAGINAS = (273, 957, 934, 1023)
BOTAO_DO_PDF = (952, 936, 1060, 1044)


class DocumentoNaTela:
    """
    A página do e-book de mentira, como a do mapa de 19/12/2026: o leitor de PDF do site, com o Anterior, o Próximo, a
    conta das páginas e o botão que baixa o PDF inteiro; o toque nele baixa o arquivo (o "(1)" do Chrome, com uma cópia
    de antes na pasta) e abre a janela "Abrir com" do Android, que sai pela tecla voltar.
    """
    BAIXADO = "/sdcard/Download/Livro de exemplo (1).pdf"
    DE_ANTES = "/sdcard/Download/Livro de exemplo.pdf"

    BAIXAR_DE_NOVO = (467, 1432, 1011, 1558)

    def __init__(self, ja_baixado=False):
        self.rolagem, self.fotos, self.toques, self.voltas, self.apagados = 0, [], [], 0, []
        self.baixado = self.abrir_com = self.janela = self.branca = False
        self.ja_baixado = ja_baixado

    def dump_hierarchy(self):
        if self.janela or (self.branca and not self.abrir_com):
            # A guia em branco que o botão abre, com a janela "Baixar o arquivo novamente?" do Chrome (23:54 de 19/12).
            nos = [_no("EditText", (211, 120, 691, 267), "about:blank", clicavel=True, rid="com.android.chrome:id/url_bar")]
            if self.janela:
                nos += [_no("TextView", (90, 1107, 990, 1192), "Baixar o arquivo novamente?",
                            rid="com.android.chrome:id/title"),
                        _no("Button", (215, 1432, 446, 1558), "Cancelar", clicavel=True,
                            rid="com.android.chrome:id/negative_button"),
                        _no("Button", self.BAIXAR_DE_NOVO, "Fazer o download novamente", clicavel=True,
                            rid="com.android.chrome:id/positive_button")]
            return _xml(nos)
        if self.abrir_com:
            return ('<hierarchy><node class="android.widget.TextView" package="android" bounds="[63,1780][1017,1850]" '
                    'text="Abrir com" content-desc="" clickable="false" resource-id="android:id/title" />'
                    '<node class="android.widget.Button" package="android" bounds="[600,2240][800,2330]" '
                    'text="Sempre" content-desc="" clickable="true" resource-id="android:id/button_always" />'
                    '</hierarchy>')
        y = ALTO - self.rolagem
        nos = [PAGINA, BARRA,
               _no("View", (0, y + 189, 1080, y + 798), rid="pdf-viewer"),
               _no("Button", (21, y + 669, 126, y + 777), clicavel=True),
               _no("Button", (147, y + 669, 252, y + 777), clicavel=True),
               _no("TextView", (273, y + 690, 934, y + 756), "1 / 104 página(s)"),
               _no("Button", (952, y + 669, 1060, y + 777), clicavel=True),
               _no("TextView", (42, y + 963, 1039, y + 1071), "Livros • Conteúdo 1"),
               _no("TextView", (42, y + 1068, 1039, y + 1239), "Livro de exemplo"),
               _no("Button", (42, y + 1372, 333, y + 1480), "Concluir", clicavel=True),
               _no("TextView", (84, y + 1611, 963, y + 2127), "A descrição do livro."),
               _no("TextView", (84, y + 2500, 963, y + 2600), "O fim da página.")]
        return _xml([no for no in nos if no[1][3] > ALTO and no[1][1] < PE])

    def app_current(self):
        return {"package": "android" if self.abrir_com else cursos_robo.PACOTE_DO_CHROME}

    def click(self, x, y):
        self.toques.append((x, y))
        if self.janela:
            x1, y1, x2, y2 = self.BAIXAR_DE_NOVO
            assert x1 <= x <= x2 and y1 <= y <= y2, "só o Baixar da janela"
            self.janela, self.baixado, self.abrir_com = False, True, True
            return
        x1, y1, x2, y2 = BOTAO_DO_PDF
        if x1 <= x <= x2 and y1 - self.rolagem <= y <= y2 - self.rolagem:
            if self.ja_baixado:
                self.janela = self.branca = True
            else:
                self.baixado = self.abrir_com = True

    def press(self, tecla):
        assert tecla == "back"
        self.voltas += 1
        if self.abrir_com:
            self.abrir_com = False
        else:
            self.janela = self.branca = False

    def shell(self, partes):
        class Saida:
            output = ""
        saida = Saida()
        if partes[0] == "find" and self.baixado and self.BAIXADO not in self.apagados:
            saida.output = f"1766200000 7245000 {self.BAIXADO}\n"
        elif partes[:2] == ["ls", "-1"]:
            saida.output = "".join(f"{os.path.basename(c)}\n" for c in (self.DE_ANTES, self.BAIXADO)
                                   if c not in self.apagados) + ".curso_antes_do_baixar\n"
        elif partes[0] == "rm":
            self.apagados += [parte for parte in partes[2:] if parte.endswith(".pdf")]
        return saida

    def pull(self, remoto, local):
        with open(local, "wb") as arquivo:
            arquivo.write(b"%PDF-1.7 livro")

    def screenshot(self):
        return PublicacaoNaTela.screenshot(self)

    def swipe_points(self, pontos, tempo=None):
        self.rolagem = min(self.rolagem + pontos[0][1] - pontos[1][1], 1200)


def test_o_leitor_de_pdf_da_pagina_e_o_botao_que_baixa_o_pdf_inteiro():
    site = DocumentoNaTela()
    leitor = nova.leitor_na_tela(site.dump_hierarchy())
    assert leitor == {"pagina": 1, "total": 104, "abrir": ((952 + 1060) // 2, (936 + 1044) // 2)}
    # Sem o leitor do site (a publicação), nada.
    assert nova.leitor_na_tela(PublicacaoNaTela().dump_hierarchy()) is None
    site.abrir_com = True
    assert nova.abrir_com_na_tela(site.dump_hierarchy()) and nova.leitor_na_tela(site.dump_hierarchy()) is None
    assert not nova.abrir_com_na_tela(PublicacaoNaTela().dump_hierarchy())


class FolhaDoDia(PublicacaoNaTela):
    """A página do documento que é uma imagem (a folha do dia do curso 30, 01/01/2027, às 16h08), com nomes inventados."""

    def __init__(self, leitor_depois_de=None):
        super().__init__()
        self.leituras, self.leitor_depois_de = 0, leitor_depois_de

    def dump_hierarchy(self):
        self.leituras += 1
        y = ALTO - self.rolagem
        alto = [_no("Image", (0, y + 189, 1080, y + 798), descricao="FOLHA_12.PNG.PNG")]
        if self.leitor_depois_de is not None and self.leituras > self.leitor_depois_de:
            alto = [_no("View", (0, y + 189, 1080, y + 798), rid="pdf-viewer"),
                    _no("TextView", (273, y + 690, 934, y + 756), "1 / 4 página(s)")]
        nos = [PAGINA, BARRA, *alto,
               _no("TextView", (42, y + 963, 1039, y + 1071), "Livros • Conteúdo 1"),
               _no("TextView", (42, y + 1068, 1039, y + 1239), "Folha do dia"),
               _no("Button", (42, y + 1372, 333, y + 1480), "Concluir", clicavel=True),
               _no("TextView", (84, y + 1911, 963, y + 2100), "Assistir às aulas do dia"),
               _no("TextView", (84, y + 2500, 963, y + 2600), "O fim da página.")]
        return _xml([no for no in nos if no[1][3] > ALTO and no[1][1] < PE])


def test_o_documento_que_e_uma_imagem_e_guardado_como_a_publicacao(bm, monkeypatch, tmp_path):
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    _mapa_com_a_lista([("Livros", [("Folha do dia", None, nova.DOCUMENTO)])])
    monkeypatch.setattr(nova, "abrir_o_player", lambda d, numero, pausa: "")
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    site = FolhaDoDia()
    pasta, info = nova.guardar_o_documento(site, 21, 1, lambda s: None)
    assert pasta and "documento" not in info and info["telas"] == len(site.fotos) >= 2
    texto = open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()
    assert "Assistir às aulas do dia" in texto and "O fim da página." in texto
    guardado = json.load(open(os.path.join(pasta, "aula.json"), encoding="utf-8"))
    assert guardado["tipo"] == cursos_robo.SEM_VIDEO and guardado["problema"] == ""


def test_o_pdf_que_demora_mais_que_a_imagem_de_capa_segue_como_pdf(bm, monkeypatch):
    _mapa_com_a_lista([("Livros", [("Folha do dia", None, nova.DOCUMENTO)])])
    monkeypatch.setattr(nova, "abrir_o_player", lambda d, numero, pausa: "")
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa: (True, ""))
    site = FolhaDoDia(leitor_depois_de=nova.LEITURAS_DA_IMAGEM)
    assert nova.abrir_o_documento(site, 21, 1, lambda s: None) == (True, "")
    assert nova.leitor_na_tela(site.dump_hierarchy()) and not nova.imagem_no_lugar_do_pdf(site.dump_hierarchy())
    # A página sem a imagem nem o leitor continua sem abrir, e a imagem pequena da lista não conta.
    assert nova.abrir_o_documento(PublicacaoNaTela(), 21, 1, lambda s: None) == (False, nova.SEM_O_LEITOR)
    assert not nova.imagem_no_lugar_do_pdf(_xml([_no("Image", (42, 900, 300, 1040), descricao="folha.png"), PAGINA]))


def test_o_documento_e_guardado_com_o_pdf_inteiro_e_a_janela_abrir_com_sai_sem_escolher(bm, monkeypatch, tmp_path):
    # Mapa de 19/12/2026: o botão sem nome no fim da linha da conta das páginas baixa o PDF inteiro e abre a janela
    # "Abrir com" do Android. O PDF vai à pasta da aula, sai do celular com a cópia de antes, e a janela sai pela tecla
    # voltar, sem tocar no "Sempre" nem no "Desta vez".
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    _mapa_com_a_lista([("Livros", [("Livro de exemplo", None, nova.DOCUMENTO)])])
    monkeypatch.setattr(nova, "abrir_o_documento", lambda d, numero, indice, pausa: (True, ""))
    monkeypatch.setattr(nova, "subir_ao_alto", lambda d, pausa: True)
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a, **k: casos.append(a))
    site = DocumentoNaTela()
    pasta, info = nova.guardar_o_documento(site, 21, 1, lambda s: None)
    assert pasta and not casos
    assert site.toques == [((952 + 1060) // 2, (936 + 1044) // 2)] and site.voltas == 1
    assert sorted(site.apagados) == sorted([site.BAIXADO, site.DE_ANTES])
    assert open(os.path.join(pasta, "documento_1.pdf"), "rb").read().startswith(b"%PDF")
    texto = open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()
    assert "A descrição do livro." in texto and "O fim da página." in texto and "Concluir" not in texto
    guardado = json.load(open(os.path.join(pasta, "aula.json"), encoding="utf-8"))
    assert guardado["paginas"] == 104 and guardado["documento"]["bytes"] == 7245000
    assert guardado["copias_apagadas"] == 1 and guardado["tipo"] == cursos_robo.SEM_VIDEO
    assert "documento de 7075 KB" in cursos_robo.descrever_a_aula_guardada(guardado)


def test_o_documento_ja_baixado_responde_a_janela_e_fecha_a_guia_em_branco(bm, monkeypatch, tmp_path):
    # 19/12/2026, às 23:47: com o PDF do mapa ainda na pasta Download, o botão abriu uma guia em branco com a janela
    # "Baixar o arquivo novamente?" ("Fazer o download novamente", no Chrome 158); sem a resposta, o PDF não veio. A
    # janela é respondida pelo Baixar dela, a "Abrir com" e a guia em branco saem pela tecla voltar.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path / "aulas"))
    _mapa_com_a_lista([("Livros", [("Livro de exemplo", None, nova.DOCUMENTO)])])
    monkeypatch.setattr(nova, "abrir_o_documento", lambda d, numero, indice, pausa: (True, ""))
    monkeypatch.setattr(nova, "subir_ao_alto", lambda d, pausa: True)
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a, **k: pytest.fail("sem caso"))
    site = DocumentoNaTela(ja_baixado=True)
    pasta, info = nova.guardar_o_documento(site, 21, 1, lambda s: None)
    assert pasta and info["documento"]["bytes"] == 7245000
    x1, y1, x2, y2 = DocumentoNaTela.BAIXAR_DE_NOVO
    assert site.toques == [((952 + 1060) // 2, (936 + 1044) // 2), ((x1 + x2) // 2, (y1 + y2) // 2)]
    assert site.voltas == 2 and not site.branca and not site.abrir_com
    assert sorted(site.apagados) == sorted([site.BAIXADO, site.DE_ANTES])


def test_o_documento_sem_o_pdf_no_celular_nao_e_guardado_e_vai_aos_casos(bm, monkeypatch, tmp_path):
    aulas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(aulas))
    _mapa_com_a_lista([("Livros", [("Livro de exemplo", None, nova.DOCUMENTO)])])
    monkeypatch.setattr(nova, "abrir_o_documento", lambda d, numero, indice, pausa: (True, ""))
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, motivo, *a, **k: casos.append(motivo))
    site = DocumentoNaTela()
    site.click = lambda x, y: site.toques.append((x, y))   # o toque que não baixa nada
    pasta, info = nova.guardar_o_documento(site, 21, 1, lambda s: None)
    assert pasta is None and info["problema"] == "o documento não apareceu no celular"
    assert casos == ["o documento não apareceu no celular"] and not os.listdir(aulas)


class PaginaComAnexos(DocumentoNaTela):
    """
    A página da videoaula com os anexos, como a do Motorola de 25/12/2026, às 23h39 (o caso do explorar), com nomes inventados: um
    cartão por arquivo, com o nome, o tamanho e o Baixar, que é só um texto, sem o toque na leitura da tela.
    """
    BAIXADO, DE_ANTES = "/sdcard/Download/Guia da aula.pdf", "/sdcard/Download/nenhum.pdf"
    ARQUIVOS = [("Guia da aula.pdf", "106 KB"), ("Modelos prontos.rar", "31,5 MB")]
    BOLHA = (879, 2250, 1039, 2394)         # a da conversa com o suporte, sempre no mesmo lugar da tela
    TOQUE = (943, 2095)

    def dump_hierarchy(self):
        if self.janela or self.abrir_com or self.branca:
            return super().dump_hierarchy()
        y = ALTO - self.rolagem
        nos = [PAGINA, BARRA, _no("View", (0, y + 189, 1080, y + 798), rid="detail-cover-box"),
               _no("TextView", (42, y + 963, 1000, y + 1018), "Módulo um • Conteúdo 3"),
               _no("TextView", (42, y + 1015, 1000, y + 1102), "Aula com anexo"),
               _no("Button", (42, y + 1236, 333, y + 1344), "Concluir", clicavel=True),
               _no("TextView", (42, y + 1440, 1039, y + 1516), "Anexos")]
        for vez, (nome, tamanho) in enumerate(self.ARQUIVOS):
            c = y + 1698 + 290 * vez
            nos += [_no("View", (42, c, 1039, c + 260)), _no("View", (84, c + 45, 191, c + 152)),
                    _no("TextView", (210, c + 45, 745, c + 152), nome), _no("TextView", (262, c + 173, 364, c + 213), tamanho),
                    _no("TextView", (892, c + 108, 994, c + 152), "Baixar")]
        nos += [_no("Button", self.BOLHA, "Abrir conversa", clicavel=True),
                _no("Button", (42, y + 2500, 1039, y + 2590), "Próximo conteúdo", clicavel=True)]
        return _xml([no for no in nos if no[1][3] > ALTO and no[1][1] < PE])

    def click(self, x, y):
        self.toques.append((x, y))
        assert self.toques == [self.TOQUE], "só o Baixar do que pode vir, uma vez, e nunca a bolha"
        self.baixado = self.abrir_com = True


def test_os_anexos_da_aula_sao_achados_pelo_cartao_de_cada_arquivo():
    site = PaginaComAnexos()
    # O 2º cartão, cortado no pé da tela, ainda sem o tamanho; com a página descida, inteiro.
    assert nova.anexos_na_tela(site.dump_hierarchy()) == [("Guia da aula.pdf", True, (943, 2095), "Guia da aula.pdf (106 KB)"),
                                                          ("Modelos prontos.rar", False, (943, 2385), "Modelos prontos.rar")]
    site.rolagem = 300
    assert nova.anexos_na_tela(site.dump_hierarchy())[1] == ("Modelos prontos.rar", False, (943, 2085), "Modelos prontos.rar (31,5 MB)")
    # O Baixar sem o nome de um arquivo no mesmo cartão (o do leitor, o do aviso do app) nunca é anexo.
    assert nova.anexos_na_tela(DocumentoNaTela().dump_hierarchy()) == []
    solto = _xml([PAGINA, BARRA, _no("TextView", (892, 900, 994, 944), "Baixar"), _no("TextView", (42, 2000, 700, 2050), "Guia.pdf")])
    assert nova.anexos_na_tela(solto) == []


def test_o_zip_vem_na_plataforma_nova_e_nunca_nos_outros_cursos_guardados():
    # A aula 82 do curso 26 (26/12/2026) traz o material dela num ZIP. Num dos cursos guardados, o ZIP pode ser a skill de edição, que a
    # licença proíbe de distribuir: ali ele segue só anotado.
    import cursos_guardados
    assert nova.ANEXO_QUE_VEM.fullmatch("Cópia do material da aula 1.zip") and not nova.ANEXO_QUE_VEM.fullmatch("Programa.apk")
    assert not cursos_guardados.ANEXO.fullmatch("ZIP programa.zip 1.20 MB")


def test_o_anexo_da_aula_vem_inteiro_com_os_links_dele_e_o_de_outro_tipo_so_e_anotado(bm, monkeypatch, tmp_path):
    # Regra do Rafael (25/12/2026, às 17h11): "Vc tem q ver tudo". A aula 34 do curso 26 manda baixar um PDF que ficava só escrito.
    import json
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    monkeypatch.setattr(cursos_robo, "links_do_documento",
                        lambda caminho: ["https://exemplo.com/guia", "http://d/quebrado"] if caminho.endswith("documento_1.pdf") else [])
    abertos = []
    monkeypatch.setattr(cursos_robo, "_abrir_os_links", lambda d, pasta, links, *a, **k: (abertos.extend(links) or [], ""))
    site = PaginaComAnexos()
    pasta, info = nova.guardar_o_texto_do_video(site, 26, 3, "Aula com anexo", lambda s: None)
    assert site.toques == [site.TOQUE] and site.voltas == 1 and site.apagados == [site.BAIXADO]
    assert open(os.path.join(pasta, "documento_1.pdf"), "rb").read().startswith(b"%PDF")
    texto = open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()
    assert "\nAnexos da aula:\n- Guia da aula.pdf (106 KB): documento_1.pdf\n" in texto
    assert f"- Modelos prontos.rar (31,5 MB): {nova.SO_ANOTADO}\n" in texto
    assert [endereco for _texto, endereco in abertos] == ["https://exemplo.com/guia"]
    guardado = json.load(open(os.path.join(pasta, "aula.json"), encoding="utf-8"))
    assert guardado["anexos"] == 2 and guardado["anexos_sem_vir"] == 1 and guardado["documento"]["nome"] == "documento_1.pdf"
    assert nova.anexos_em_palavras(info) == "2 anexo(s) (1 sem vir); " and nova.anexos_em_palavras({"anexos": 0}) == ""


def test_o_anexo_que_nao_vem_fica_com_o_porque_e_nao_perde_a_pagina(bm, monkeypatch, tmp_path):
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    site = PaginaComAnexos()
    site.click = lambda x, y: site.toques.append((x, y))   # o toque que não baixa nada
    pasta, info = nova.guardar_o_texto_do_video(site, 26, 3, "Aula com anexo", lambda s: None)
    assert site.toques == [site.TOQUE] and site.voltas == 0 and info["anexos_sem_vir"] == 2 and "documento" not in info
    texto = open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()
    assert "- Guia da aula.pdf (106 KB): o documento não apareceu no celular\n" in texto


def test_o_anexo_embaixo_da_bolha_da_conversa_e_baixado_na_tela_seguinte(bm, monkeypatch, tmp_path):
    # A bolha do suporte fica sempre no mesmo lugar da tela: o Baixar embaixo dela espera a página rolar, e o toque nunca cai na bolha.
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(tmp_path))
    site = PaginaComAnexos()
    site.BOLHA = (879, 2000, 1039, 2160)

    def rolar(d, pausa, xml=None, **outros):
        site.rolagem += 700
        site.TOQUE = (943, 2095 - 700)
    monkeypatch.setattr(nova, "_rolar", rolar)
    pasta, info = nova.guardar_o_texto_do_video(site, 26, 3, "Aula com anexo", lambda s: None)
    assert site.toques == [(943, 1395)] and info["anexos_sem_vir"] == 1 and os.path.exists(os.path.join(pasta, "documento_1.pdf"))
    # Com a bolha por cima até o fim da página, ele fica anotado como não tocado.
    site = PaginaComAnexos()
    site.BOLHA = (879, 270, 1039, 2394)
    monkeypatch.setattr(nova, "_rolar", lambda d, pausa, xml=None, **outros: None)
    pasta, info = nova.guardar_o_texto_do_video(site, 26, 3, "Aula com anexo", lambda s: None)
    assert site.toques == [] and nova.BAIXAR_NAO_TOCADO in open(os.path.join(pasta, "texto.txt"), encoding="utf-8").read()


def test_a_ligacao_que_cai_no_meio_da_leitura_nao_encerra_o_explorar(bm, monkeypatch):
    # 25/12/2026, às 23h45: a queda (RemoteDisconnected) na lista de um curso deixou as outras cinco sem ler.
    import http.client
    chamadas, esperas = [], []

    def passo(d, partes, pausa):
        chamadas.append(partes)
        if len(chamadas) in quedas:
            raise http.client.RemoteDisconnected("caiu")
        return True, "lida"
    monkeypatch.setattr(nova, "passo_no_explorar", passo)
    quedas = {1}
    assert cursos_robo._passo_do_curso(None, ["nova", "lista", "27"], esperas.append) == (True, "lida")
    assert chamadas == [["lista", "27"]] * 2 and esperas == [cursos_robo.ESPERA_DA_RELIGACAO]
    # A 2ª queda é de verdade, a gravação nunca é refeita daqui, e o erro do código não é uma queda.
    chamadas.clear()
    quedas = {1, 2}
    with pytest.raises(http.client.RemoteDisconnected):
        cursos_robo._passo_do_curso(None, ["nova", "lista", "27"], esperas.append)
    chamadas.clear()
    with pytest.raises(http.client.RemoteDisconnected):
        cursos_robo._passo_do_curso(None, ["nova", "gravar", "27", "1"], esperas.append)
    assert len(chamadas) == 1
    vezes = []
    with pytest.raises(ValueError):
        cursos_robo.com_a_ligacao_de_volta(lambda: vezes.append(1) or int("x"), esperas.append)
    assert vezes == [1]


def test_o_player_do_video_em_pe_sem_a_barra_do_chrome_e_reconhecido_pelo_tempo():
    # 19/12/2026, às 16:22: no canal de vídeos, o Assista levou a página ao player do vídeo em pé, sem a barra do
    # Chrome e sem o "Conteúdo N" à vista, e a espera do player não o reconhecia.
    tela = _xml([_no("WebView", (0, 0, 1080, 2394)),
                 _no("Image", (94, 309, 984, 2269), descricao="Aula em pé"),
                 _no("TextView", (162, 2117, 244, 2164), "0:00"),
                 _no("TextView", (283, 2117, 351, 2164), "1:33"),
                 _no("Button", (879, 2193, 1039, 2353), descricao="Abrir conversa", clicavel=True)])
    assert nova.pagina_do_player(tela) and nova.duracao_no_player(tela) == 93
    assert not nova.pagina_do_player(COMPRAS) and not nova.pagina_do_player(INICIO)
    assert nova.pagina_do_player(PLAYER_DEITADO) and nova.pagina_do_player(LISTA_DO_CANAL)


class PlataformaComTexto(Plataforma):
    """A página do player com um texto entre o Próximo conteúdo e a lista dos módulos, como nas aulas do texto pronto."""
    LINHAS = ("Publicado em 21 out. 2026", "Copie e mande para quem comentou:",
              "Oi! Obrigada por comentar, entra no meu grupo de ofertas", "https://t.me/+convite")

    def _pagina(self):
        itens = super()._pagina()
        if not self.LINHAS:
            return itens
        corte = next(i for i, item in enumerate(itens) if item[5] and item[5][0] == "modulo")
        y = itens[corte][1][1]
        descem = 700 * len(self.LINHAS)
        novos = [("TextView", (42, y + 700 * i, 1039, y + 700 * i + 60), linha, "", False, None)
                 for i, linha in enumerate(self.LINHAS)]
        self.altura += descem
        return itens[:corte] + novos + [(c, (x1, y1 + descem, x2, y2 + descem), *resto)
                                        for c, (x1, y1, x2, y2), *resto in itens[corte:]]


class PlataformaSemTexto(PlataformaComTexto):
    LINHAS = ()


def _com_as_fotos(site, monkeypatch):
    fotos = []
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda d, caminho: fotos.append(os.path.basename(caminho)))
    return fotos


def test_o_texto_embaixo_do_video_vai_ao_claude_e_a_pagina_volta_ao_player(bm, monkeypatch, tmp_path):
    # As aulas 25:138 e 25:140 (vistas em 22/12/2026) dizem "copy na descrição abaixo": o texto pronto fica embaixo do
    # vídeo, e a gravação da imagem não o mostrava.
    import json
    pastas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pastas))
    _mapa_com_a_lista()
    site = PlataformaComTexto(MODULOS)
    fotos = _com_as_fotos(site, monkeypatch)
    aula = cursos_robo.lista_do_curso(21)[0]
    assert nova._texto_do_video_antes_do_play(site, 21, 1, aula, lambda s: None) is True
    (pasta,) = os.listdir(pastas)
    texto = open(pastas / pasta / "texto.txt", encoding="utf-8").read()
    assert texto.startswith("Copie e mande para quem comentou:\nOi! Obrigada por comentar")
    # Nada do que toda página tem: o título, o módulo, a data, os botões e o tempo do player.
    assert not any(fixo in texto for fixo in ("Aula um", "Conteúdo 1", "Publicado", "Próximo", "Concluir", "0:00"))
    assert "https://t.me/+convite (convite de grupo: nunca aberto)" in texto and len(fotos) >= 2
    info = json.load(open(pastas / pasta / "aula.json", encoding="utf-8"))
    assert info["tipo"] == cursos_robo.PAGINA_DA_VIDEOAULA and (info["curso"], info["aula"]) == (21, 1)
    # De volta ao alto, na mesma aula, sem tocar em nada.
    assert site.rolagem == 0 and nova.aula_na_tela(site.dump_hierarchy(), aula) and site.toques == []


def test_o_explorar_le_so_a_pagina_da_aula_sem_gravar_o_video(bm, monkeypatch, tmp_path):
    # A aula já vista ganha os links e os comentários que o robô aprendeu a ler depois dela, sem o vídeo de novo.
    import json
    pastas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pastas))
    monkeypatch.setattr(cursos_robo, "pausar_o_que_toca", lambda d, pausa=None: True)
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda d, numero, indice, pausa=None: (True, ""))
    _mapa_com_a_lista()
    site = PlataformaComTexto(MODULOS)
    _com_as_fotos(site, monkeypatch)
    ok, texto = nova.passo_no_explorar(site, ["pagina", "21", "1"], lambda s: None)
    assert ok and texto.startswith("página da aula 1 do curso 21 guardada: 3 linha(s), 1 link(s), 0 aberto(s), 0 de 0 comentário(s)")
    (pasta,) = os.listdir(pastas)
    assert json.load(open(pastas / pasta / "aula.json", encoding="utf-8"))["tipo"] == cursos_robo.PAGINA_DA_VIDEOAULA
    assert site.toques == [] and nova.passo_no_explorar(site, ["pagina", "21", "99"], None)[0] is False


# A página da aula que manda ler um livro, como a do Motorola de 25/12/2026, às 16h08 (o caso do explorar), com nomes inventados:
# os links do texto só têm nome, e o endereço de cada um vem do menu do Chrome, com o dedo segurado nele.
AULA_COM_O_LIVRO = _xml([
    PAGINA, BARRA,
    _no("View", (244, 332, 325, 390), descricao="Tarefa: ler o livro", clicavel=True),
    _no("Button", (879, 309, 1039, 414), "A", clicavel=True),
    _no("TextView", (42, 1230, 800, 1285), "Módulo dois • Conteúdo 2"),
    _no("TextView", (42, 1282, 800, 1369), "Tarefa: ler o livro"),
    _no("Button", (42, 1503, 370, 1611), "Concluído", clicavel=True),
    _no("View", (84, 1600, 884, 1655), "Os links citados na aula"),
    _no("View", (84, 1700, 887, 1760), descricao="O livro: CLIQUE AQUI", clicavel=True),
    _no("View", (84, 1780, 887, 1840), descricao="CLIQUE AQUI", clicavel=True),
    _no("View", (84, 1860, 887, 1920), descricao="CLIQUE AQUI", clicavel=True),
    _no("View", (42, 1940, 1039, 2040), descricao="Próximo conteúdo", clicavel=True),
    _no("View", (84, 2364, 924, 2394), descricao="Cortado no pé da tela", clicavel=True),
    _no("Button", (879, 2193, 1039, 2353), descricao="Abrir conversa", clicavel=True),
])


def test_os_links_com_nome_sao_so_os_do_texto_da_aula():
    # Fora: o caminho no alto, o Próximo, o cortado no pé da tela e, com a lista dos módulos à vista, o que vem depois dela.
    assert nova.links_com_nome(AULA_COM_O_LIVRO) == [
        ("O livro: CLIQUE AQUI", (485, 1730)), ("CLIQUE AQUI", (485, 1810)), ("CLIQUE AQUI", (485, 1890))]
    assert nova.links_com_nome(PLAYER_DEITADO) == [] and nova.links_com_nome(COMPRAS) == []
    assert nova.aula_na_frente(AULA_COM_O_LIVRO) and nova.aula_na_frente(PLAYER_DEITADO)
    assert not nova.aula_na_frente(_xml([PAGINA, _no("TextView", (42, 1230, 800, 1285), "Uma loja de livros")]))


def test_o_link_que_quebra_em_duas_linhas_e_segurado_na_linha_dele():
    # 27/12/2026, aula 124 do curso 26: "Creme intensivo para pele: (CLIQUE / AQUI)". A caixa do link cobre as duas linhas, e o meio
    # dela caía no "intensivo": o Chrome selecionava a palavra, e dois links de uma aula ficaram sem o endereço.
    duas = (84, 1500, 900, 1618)
    pagina = _xml([PAGINA, BARRA, _no("Button", (879, 309, 1039, 414), "A", clicavel=True),
                   _no("TextView", (42, 1230, 800, 1285), "Módulo dois • Conteúdo 2"),
                   _no("TextView", (84, 1500, 640, 1559), "Um creme para a pele:"),
                   _no("View", duas, descricao="(CLIQUE AQUI)", clicavel=True),
                   _no("View", (84, 1700, 400, 1759), descricao="(CLIQUE AQUI)", clicavel=True),
                   _no("View", (42, 1940, 1039, 2040), descricao="Próximo conteúdo", clicavel=True)])
    (nome, (x, y)), uma_linha = nova.links_com_nome(pagina)
    assert nome == "(CLIQUE AQUI)" and 84 < x < 110 and 1559 < y < 1618          # o começo da 2ª linha, onde só há o link
    assert uma_linha == ("(CLIQUE AQUI)", (242, 1729))
    # O fim da 1ª linha fica de reserva, para quando o começo da última está embaixo de um botão.
    assert cursos_robo.pontos_do_link(duas)[1] == (888, 1529)
    assert cursos_robo.pontos_do_link((84, 1500, 884, 1677))[0] == (96, 1648)     # três linhas


def test_cada_link_com_nome_e_aberto_so_para_ver_e_o_que_ele_deu_vai_no_texto(bm, monkeypatch, tmp_path):
    # Pedido do Rafael (25/12/2026, às 16h13): "ela pede pra ler o livro , eu acredito q ela disponibilizou, pode ler o livro".
    # A leitura guardava só "O livro: CLIQUE AQUI", sem o endereço, e nada era aberto.
    import json
    enderecos = {1730: "https://livraria.exemplo/livro.pdf", 1810: "https://docs.google.com/forms/d/e/abc/viewform",
                 1890: "https://site.exemplo/m/curso01/p/aula0002"}
    segurados = []
    monkeypatch.setattr(cursos_robo, "endereco_do_link",
                        lambda d, ponto, pausa: segurados.append(ponto[1]) or enderecos[ponto[1]])
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda d, caminho: None)
    monkeypatch.setattr(nova, "_rolar", lambda d, pausa, xml=None: None)
    abertos = []

    def abrir(d, endereco, pasta, numero, pausa, vigiar, e_a_aula):
        # O robô volta à aula pela página desta plataforma, e não pelas abas da de antes.
        assert e_a_aula(AULA_COM_O_LIVRO) and not cursos_robo.pagina_da_aula_pronta(AULA_COM_O_LIVRO)
        abertos.append(endereco)
        return {"telas": 0, "linhas": 0, "voltou": True, "problema": "", "baixou": True,
                "documento": {"nome": "link_01.pdf", "bytes": 3 << 20}}
    monkeypatch.setattr(cursos_robo, "abrir_o_link", abrir)

    class Celular:
        def dump_hierarchy(self):
            return AULA_COM_O_LIVRO
    pasta = str(tmp_path)
    textos, links, _telas, _parou = nova._ler_a_pagina(Celular(), pasta, lambda s: None)
    # Na página que não anda, cada um é segurado uma vez só, também os de nome repetido.
    assert segurados == [1730, 1810, 1890]
    assert links == [("O livro: CLIQUE AQUI", "https://livraria.exemplo/livro.pdf"),
                     ("CLIQUE AQUI", "https://docs.google.com/forms/d/e/abc/viewform"),
                     ("CLIQUE AQUI", "https://site.exemplo/m/curso01/p/aula0002")]
    lidos, porque = nova._abrir_os_links_da_aula(Celular(), pasta, links, lambda s: None, None, 26, 3,
                                                 cursos_robo._agora())
    assert abertos == ["https://livraria.exemplo/livro.pdf"] and porque == ""
    nova._escrever_o_texto(pasta, textos, links, lidos)
    texto = open(tmp_path / "texto.txt", encoding="utf-8").read()
    assert "- O livro: CLIQUE AQUI: https://livraria.exemplo/livro.pdf; " in texto
    assert "viewform (formulário: nunca aberto)" in texto and "aula0002" + nova.OUTRA_AULA_DO_SITE in texto
    assert nova._numeros_dos_links(links, lidos) == {"links": 3, "links_abertos": 1, "links_ja_lidos": 0,
                                                     "links_sem_endereco": 0}
    assert json.load(open(tmp_path / "links.json", encoding="utf-8"))[0]["endereco"].endswith("livro.pdf")
    # Lido inteiro, ele não abre de novo na aula seguinte que o traz.
    lidos, _porque = nova._abrir_os_links_da_aula(Celular(), pasta, links, lambda s: None, None, 26, 4,
                                                  cursos_robo._agora())
    assert len(abertos) == 1 and lidos[0]["ja_lido"]["aula"] == 3


def test_o_texto_da_aula_diz_o_que_o_link_abriu_sem_a_chave_de_acesso_dele(tmp_path):
    inteiro = "https://arquivos.exemplo.com/pdf?id=861&access_token=chave-dois"
    aberto = {"texto": "O anexo", "endereco": cursos_robo.sem_a_chave_de_acesso(inteiro), "telas": 1, "linhas": 2}
    nova._escrever_o_texto(str(tmp_path), ["A aula"], [("O anexo", inteiro)], [aberto])
    texto = open(tmp_path / "texto.txt", encoding="utf-8").read()
    assert "- O anexo: https://arquivos.exemplo.com/pdf?id=861&access_token=…; " in texto and "chave-dois" not in texto


def test_o_clique_aqui_de_cada_tela_e_segurado_mesmo_sozinho_nela(monkeypatch, tmp_path):
    # O "clique aqui" da tela seguinte leva a outro endereço, e o que falhou numa tela tem outra vez na de baixo. Já o link com nome
    # próprio, que as duas telas mostram, é segurado uma vez só.
    def tela(y, *nomes):
        return _xml([PAGINA, BARRA, _no("Button", (879, 309, 1039, 414), "A", clicavel=True), _no("TextView", (84, y, 400, y + 40), f"Linha {y}"),
                     *[_no("View", (84, y + 60 * vez, 500, y + 60 * vez + 59), descricao=nome, clicavel=True)
                       for vez, nome in enumerate(nomes, 1)]])
    telas, segurados = [tela(1000, "Clique aqui", "A planilha da aula"), tela(1300, "A planilha da aula", "Clique aqui")], []
    enderecos = iter(["https://um.exemplo", "https://planilha.exemplo", "https://dois.exemplo"])
    monkeypatch.setattr(cursos_robo, "endereco_do_link", lambda d, ponto, pausa: segurados.append(ponto) or next(enderecos))
    monkeypatch.setattr(cursos_robo, "guardar_a_tela", lambda d, caminho: None)
    monkeypatch.setattr(nova, "_rolar", lambda d, pausa, xml=None: telas.pop(0) if len(telas) > 1 else None)

    class Celular:
        def dump_hierarchy(self):
            return telas[0]
    _textos, links, _telas, _parou = nova._ler_a_pagina(Celular(), str(tmp_path), lambda s: None)
    assert links == [("Clique aqui", "https://um.exemplo"), ("A planilha da aula", "https://planilha.exemplo"),
                     ("Clique aqui", "https://dois.exemplo")] and len(segurados) == 3


@pytest.mark.parametrize("endereco, porque", [
    ("https://t.me/+abc", " (convite de grupo: nunca aberto)"), ("https://wa.me/5511?text=oi", " (conversa do WhatsApp: nunca aberta)"),
    ("https://api.whatsapp.com/send?phone=1", " (conversa do WhatsApp: nunca aberta)"),
    ("https://forms.gle/abc", " (formulário: nunca aberto)"), ("https://docs.google.com/document/d/abc/edit", ""),
    ("https://painel.exemplo.com/join/affiliate/abc", " (cadastro de afiliado: nunca aberto)"), ("https://exemplo.com/affiliate", ""),
    ("https://affiliate.shopee.com.br/open_api", " (a página da conta de afiliado dele: nunca aberta)"),
    ("https://help.shopee.com.br/portal/webform/abc", " (formulário: nunca aberto)"),
    ("https://help.shopee.com.br/portal/10/article/1", ""), ("https://s.shopee.com.br/abc", ""),
    ("https://drive.google.com/file/d/abc/view", ""), ("", "")])
def test_so_fica_sem_abrir_o_que_pede_algo_a_conta_dele(endereco, porque):
    assert nova.porque_nao_abrir(endereco) == porque


def test_a_aula_sem_texto_embaixo_nao_deixa_nada_no_disco(bm, monkeypatch, tmp_path):
    pastas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pastas))
    _mapa_com_a_lista()
    site = PlataformaSemTexto(MODULOS)
    _com_as_fotos(site, monkeypatch)
    casos = []
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda d, *a, **k: casos.append((site.rolagem, a, k)))
    aula = cursos_robo.lista_do_curso(21)[0]
    assert nova._texto_do_video_antes_do_play(site, 21, 1, aula, lambda s: None) is True
    assert os.listdir(pastas) == [] and site.rolagem == 0
    # O registro diz o que foi lido, só com números, e onde a leitura parou.
    registro = registro_processos.sequencia(nova.REGISTRO_DO_CURSO, nova.PROCESSO_DA_AULA, "2000-01-01 00:00:00")
    assert re.fullmatch(r"curso 21, aula 1: \d+ tela\(s\), \d+ linha\(s\), até a lista dos módulos", registro[-1][3])
    assert registro[-1][2] == nova.SEM_TEXTO_EMBAIXO and casos == []


def test_a_aula_mandada_refazer_que_continua_sem_o_texto_guarda_a_pagina_inteira(bm, monkeypatch, tmp_path):
    # As regravações da 25:138 e da 25:140, em 22/12, vieram sem o texto que a professora diz estar embaixo do vídeo. A
    # tela do alto, guardada nos casos, só mostrava o player: agora vêm as fotos da descida e tudo o que foi lido.
    import json
    pastas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pastas))
    _mapa_com_a_lista()
    assert cursos_robo.conferir_as_aulas(21, [1], vistas=False) == 1
    site = PlataformaSemTexto(MODULOS)
    fotos = _com_as_fotos(site, monkeypatch)
    monkeypatch.setattr(cursos_robo, "guardar_o_caso", lambda *a, **k: pytest.fail("a página vem no pacote das aulas"))
    assert nova._texto_do_video_antes_do_play(site, 21, 1, cursos_robo.lista_do_curso(21)[0], lambda s: None) is True
    (pasta,) = os.listdir(pastas)
    info = json.load(open(pastas / pasta / "aula.json", encoding="utf-8"))
    assert info["sem_texto"] is True and info["parou"] == nova.NA_LISTA_DOS_MODULOS and fotos[0] == "tela_01.jpg"
    assert open(pastas / pasta / "texto.txt", encoding="utf-8").read().count("\n") >= info["lidas"] - 1 > 0
    registro = registro_processos.sequencia(nova.REGISTRO_DO_CURSO, nova.PROCESSO_DA_AULA, "2000-01-01 00:00:00")
    assert registro[-1][2] == nova.SEM_TEXTO_EMBAIXO and registro[-1][3].endswith("(a página guardada)")
    # Com o check, a marca sai: a aula vista não guarda mais nada.
    assert cursos_robo.conferir_as_aulas(21, [1]) == 1
    assert cursos_robo.MANDADA_REFAZER not in cursos_robo.lista_do_curso(21)[0]


def test_o_texto_que_nao_veio_nunca_custa_a_aula(bm, monkeypatch, tmp_path):
    # Um erro na leitura não impede a gravação; a página que saiu da aula é aberta de novo e, sem ela, a aula fica para
    # a tentativa seguinte.
    pastas = tmp_path / "aulas"
    monkeypatch.setattr(cursos_robo, "PASTA_DAS_AULAS", str(pastas))
    _mapa_com_a_lista()
    site = PlataformaComTexto(MODULOS)
    aula = cursos_robo.lista_do_curso(21)[0]
    abertas = []

    def leitura(d, pasta, pausa, anexos, **_outros):
        site.aberta = (0, 1)
        raise RuntimeError("quebrou")

    monkeypatch.setattr(nova, "_ler_a_pagina", leitura)
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda *a: abertas.append(a[1:3]) or (True, ""))
    assert nova._texto_do_video_antes_do_play(site, 21, 1, aula, lambda s: None) is True
    assert abertas == [(21, 1)] and os.listdir(pastas) == []
    monkeypatch.setattr(nova, "ir_para_a_aula", lambda *a: (abertas.append(a[1:3]) or len(abertas) == 2, "não abriu"))
    site.aberta = (0, 0)
    monkeypatch.setattr(nova, "entrar_na_tela_cheia", lambda *a: pytest.fail("não devia gravar"))
    assert nova.gravar_a_aula_da_vez(site, 21, 1, "x.mkv", lambda s: None) == (False, False,
                                                                              nova.SAIU_NA_LEITURA_DO_TEXTO)

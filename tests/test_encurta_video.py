"""O vídeo comprido em que ninguém fala, encurtado pelo servidor (encurta_video; a resposta do Rafael à P475, em 27/12/2026)."""
import json
import math
import os
import shutil
import subprocess

import pytest

import encurta_video as curto
import registro_processos
from conftest import consultar, inserir

SEM_FFMPEG = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
DURACAO = 46.35
TROCAS = [1.53, 2.57, 3.97, 5.17, 7.83, 11.07, 12.27, 14.83, 17.4, 27.33, 29.17, 38.27]     # as do relógio de 27/12
INTERVALOS = [(t, t) for t in TROCAS]


@pytest.fixture(autouse=True)
def _o_video(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(curto.videos, "cortes", lambda video, limiar: list(TROCAS))
    monkeypatch.setattr(curto.videos, "passagens", lambda video: [])
    monkeypatch.setattr(curto.videos, "duracao", lambda video: DURACAO)
    monkeypatch.setattr(curto.videos, "compasso", lambda video: (0.8572, 0.832))
    monkeypatch.setattr(curto.videos, "fim_da_musica", lambda video: 0.0)


def _responder(monkeypatch, resposta):
    pedidos = []

    def perguntar(video, momentos, duracao, pedido, instantes=None, partes=None):
        pedidos.append((momentos, pedido))
        return resposta if isinstance(resposta, (str, type(None))) else json.dumps(resposta)
    monkeypatch.setattr(curto.estilos_da_edicao, "perguntar_com_as_imagens", perguntar)
    return pedidos


def test_ligado_pela_resposta_do_rafael():
    # P479 1 (27/12/2026), com o som refeito: na P477, vistos os 3 exemplos, ele ouvia o corte na música.
    assert curto.LIGADO is True


# --- Os pedaços ---

def test_os_pedacos_seguem_as_cenas_e_cobrem_o_video():
    partes = curto.pedacos("relogio.mp4", DURACAO)
    assert len(partes) == 18 and all(curto.PEDACO[0] * 0.9 <= fim - inicio <= curto.PEDACO[1] for inicio, fim in partes)
    assert all(antes[1] <= depois[0] for antes, depois in zip(partes, partes[1:]))
    # Nenhum pedaço passa por cima de uma troca de cena de verdade: só as curtinhas seguidas ficam juntas.
    dentro = [t for t in TROCAS if any(inicio < t < fim for inicio, fim in partes)]
    assert dentro == [1.53, 3.97, 12.27]
    # A cena comprida (de 17,4 a 27,3 s) vira partes iguais.
    assert [round(fim - inicio, 2) for inicio, fim in partes if 17.4 < inicio < 27.3] == [2.42] * 4


def test_a_mistura_de_duas_cenas_nunca_sobra_na_ponta_de_um_pedaco(monkeypatch):
    # Num vídeo de chinelo (27/12/2026), duas cenas no mesmo lugar passavam sem o corte ser visto, e um pedaço acabava com as duas imagens.
    monkeypatch.setattr(curto.videos, "cortes", lambda video, limiar: [2.87, 6.6, 11.4, 19.83])
    monkeypatch.setattr(curto.videos, "passagens", lambda video: [(0.07, 0.07), (2.87, 2.93), (6.53, 6.73), (16.07, 16.13), (19.87, 19.93),
                                                                  (22.27, 22.8), (38.8, 38.87)])
    assert curto.trocas_de_cena("chinelo.mp4", 38.9) == [(2.87, 2.93), (6.53, 6.73), (11.4, 11.4), (16.07, 16.13), (19.83, 19.93),
                                                         (22.27, 22.8)]
    partes = curto.pedacos("chinelo.mp4", 38.9)
    for de, ate in ((16.07, 16.13), (22.27, 22.8)):
        assert not any(inicio < ate + 0.1 and fim > de - 0.1 for inicio, fim in partes)
    # Nem quando o pedaço cresce para o corte cair na batida.
    trocas = curto.trocas_de_cena("chinelo.mp4", 38.9)
    vizinhos = [parte for parte in partes if 19.9 < parte[0] < 23.5]
    prontos = curto.no_compasso(vizinhos, (0.61, 0.06), trocas, 38.9)
    assert len(prontos) == 2 and prontos[0][1] <= 22.15 and prontos[1][0] >= 22.92


def test_o_video_sem_troca_de_cena_e_o_muito_comprido(monkeypatch):
    monkeypatch.setattr(curto.videos, "cortes", lambda video, limiar: [])
    assert len(curto.pedacos("um_plano_so.mp4", 40.0)) == 13
    # Um vídeo de 3 min: pedaços maiores, para a IA ver ele todo.
    partes = curto.pedacos("tres_minutos.mp4", 180.0)
    assert len(partes) <= curto.MAIS_PEDACOS and partes[-1][1] > 179


# --- A escolha ---

def test_a_ia_escolhe_o_que_abre_o_meio_na_ordem_e_o_que_fecha(monkeypatch):
    partes = curto.pedacos("relogio.mp4", DURACAO)
    pedidos = _responder(monkeypatch, {"abre": 7, "meio": [13, 3, 5, 6, 8, 11, 7, 99, "x"], "fecha": 18, "passo_a_passo": False})
    escolhidos, porque = curto.escolher("relogio.mp4", "Relógio inteligente", DURACAO, partes)
    assert porque == "" and escolhidos == [partes[n - 1] for n in (7, 3, 5, 6, 8, 11, 13, 18)]
    assert "Relógio inteligente" in pedidos[0][1] and "46 segundos" in pedidos[0][1] and "{" in pedidos[0][1]


def test_o_video_curto_nao_para_na_mesma_cena(monkeypatch):
    # O exemplo das 6h30 de 27/12/2026: a lista de funções rola na tela do relógio por uns 10 s, sem corte nenhum, e o curto ficou
    # com quase 9 deles. Da fila ficam as duas pontas; as cenas diferentes em fila não contam.
    partes = curto.pedacos("relogio.mp4", DURACAO)
    da_lista = [n for n, (inicio, fim) in enumerate(partes, 1) if inicio >= 17.4 and fim <= 27.33]
    assert len(da_lista) == 4 and da_lista == list(range(da_lista[0], da_lista[0] + 4))
    primeiro, ultimo = da_lista[0], da_lista[-1]
    assert curto._sem_parar_na_cena([1, 3, 4, *da_lista, 18], partes) == [1, 3, 4, primeiro, ultimo, 18]
    assert curto._sem_parar_na_cena(da_lista[:2], partes) == da_lista[:2] and curto._sem_parar_na_cena([], partes) == []
    # A IA fica sabendo quais são da mesma cena, e a fila que ela mandar mesmo assim também sai.
    pedidos = _responder(monkeypatch, {"abre": 3, "meio": [4, 5, *da_lista, 14], "fecha": 18, "passo_a_passo": False})
    escolhidos, porque = curto.escolher("relogio.mp4", "Relógio inteligente", DURACAO, partes)
    assert porque == "" and escolhidos == [partes[n - 1] for n in (3, 4, 5, primeiro, ultimo, 14, 18)]
    assert "são da mesma cena, sem corte entre eles:" in pedidos[0][1] and f"{primeiro} a {ultimo};" in pedidos[0][1]
    assert curto._das_mesmas_cenas(partes[:2]) == ""


def test_os_pedacos_que_passam_do_tempo_saem_do_meio_os_vizinhos_antes(monkeypatch):
    partes = curto.pedacos("relogio.mp4", DURACAO)
    _responder(monkeypatch, {"abre": 1, "meio": list(range(2, 18)), "fecha": 18})
    escolhidos, porque = curto.escolher("relogio.mp4", "Relógio", DURACAO, partes)
    assert porque == "" and escolhidos[0] == partes[0] and escolhidos[-1] == partes[17]
    assert curto.ALVO[0] <= sum(fim - inicio for inicio, fim in escolhidos) <= curto.ALVO[1]


@pytest.mark.parametrize("resposta, porque", [
    (None, curto.SEM_A_IA), ("", curto.SEM_A_IA), ("não sei", curto.SEM_A_IA), ("{quebrado}", curto.SEM_A_IA), ([1, 2], curto.SEM_A_IA),
    ({"abre": 1, "meio": [2, 3, 4, 5, 6, 7, 8], "fecha": 9, "passo_a_passo": True}, curto.PASSO_A_PASSO),
    ({"abre": 1, "meio": [4], "fecha": 9}, curto.POUCOS), ({"abre": 0, "meio": "tudo", "fecha": 40}, curto.SEM_A_IA)])
def test_sem_uma_boa_escolha_o_video_fica_inteiro(monkeypatch, resposta, porque):
    _responder(monkeypatch, resposta)
    assert curto.escolher("relogio.mp4", "Relógio", DURACAO, curto.pedacos("relogio.mp4", DURACAO)) == ([], porque)


# --- A batida ---

def test_cada_corte_cai_na_batida_sem_mostrar_a_cena_seguinte():
    partes = curto.pedacos("relogio.mp4", DURACAO)
    escolhidos = [partes[n - 1] for n in (7, 3, 5, 6, 8, 11, 13, 15, 16, 18)]
    entre, primeira = 0.8572, 0.832
    prontos = curto.no_compasso(escolhidos, (entre, primeira), INTERVALOS, DURACAO)
    agora = 0.0
    for inicio, fim in prontos:
        agora += fim - inicio
        batidas = (agora - primeira) / entre
        assert abs(batidas - round(batidas)) < 0.02
    # O 1º pedaço (de 14,95 a 17,28 s) crescia até 17,5 s e mostrava 3 quadros da cena seguinte (a troca é aos 17,4 s).
    seguinte = [min(t for t in TROCAS if t > inicio + 0.2) for inicio, _fim in escolhidos[:2]]
    assert all(fim <= troca for (_inicio, fim), troca in zip(prontos, seguinte))
    assert all(fim - inicio >= curto.PEDACO[0] * 0.6 for inicio, fim in prontos)
    # Sem batida, ficam como vieram; na música rápida, uma batida sim e outra não.
    assert curto.no_compasso(escolhidos, None, INTERVALOS, DURACAO) == escolhidos
    rapida = curto.no_compasso([(0.0, 2.3)], (0.35, 0.1), [], 20.0)
    assert rapida == [(0.0, 2.2)]


def _na_musica(monkeypatch, fim, duracao=DURACAO, compasso=(0.8572, 0.832)):
    monkeypatch.setattr(curto.videos, "compasso", lambda video: compasso)
    monkeypatch.setattr(curto.videos, "fim_da_musica", lambda video: fim)
    partes = curto.pedacos("relogio.mp4", DURACAO)
    escolhidos = [partes[n - 1] for n in (7, 3, 5, 6, 8, 11, 13, 15, 16, 18)]
    prontos, de, some = curto.na_musica(escolhidos, "relogio.mp4", INTERVALOS, duracao)
    return escolhidos, prontos, de, some, sum(b - a for a, b in prontos)


def _nas_batidas(prontos, de, entre=0.8572, primeira=0.832):
    """Cada corte do curto cai numa batida da música, contada do segundo dela em que ele começa."""
    agora = de
    for inicio, fim in prontos:
        agora += fim - inicio
        assert abs((agora - primeira) / entre - round((agora - primeira) / entre)) < 0.03


# Nos exemplos da P477, a música tocava do começo e parava no meio, em menos de 1 s: era o corte que o Rafael ouvia.
def test_a_musica_que_acaba_sozinha_acaba_junto_com_o_curto(monkeypatch):
    _escolhidos, prontos, de, some, dura = _na_musica(monkeypatch, 45.9)
    assert some == curto.SUMICO_DO_FIM_DELA and abs(de + dura - 45.9) <= 0.8572 / 2 + 0.03 and de > curto.ABERTURA_MAIS_LONGA
    _nas_batidas(prontos, de)
    # Sem batida para seguir, os pedaços ficam como vieram, e o curto acaba no fim dela.
    escolhidos, prontos, de, some, dura = _na_musica(monkeypatch, 45.9, compasso=None)
    assert prontos == escolhidos and de + dura == pytest.approx(45.9, abs=0.01) and some == curto.SUMICO_DO_FIM_DELA


def test_a_musica_cortada_pelo_criador_some_aos_poucos(monkeypatch):
    escolhidos, prontos, de, some, dura = _na_musica(monkeypatch, 0.0)
    # Ela começa numa batida, logo depois do que a capa e a cena da frase tocam: a abertura leva o que vem antes, sem emenda.
    assert some == curto.SUMICO_DA_MUSICA >= 2 and curto.ABERTURA_MAIS_LONGA <= de < curto.ABERTURA_MAIS_LONGA + 0.8572
    _nas_batidas(prontos, de)
    # A que não sobra para a abertura toca do começo dela.
    assert _na_musica(monkeypatch, 0.0, duracao=dura + 2)[2] == 0.0
    assert _na_musica(monkeypatch, 0.0, compasso=None)[2] == curto.ABERTURA_MAIS_LONGA


# --- Quem fala ---

def test_o_video_com_alguem_falando_nunca_e_cortado(monkeypatch):
    monkeypatch.setattr(curto.videos, "mudo", lambda video: False)
    monkeypatch.setattr(curto.narracao, "sem_fala", lambda video: False)
    respostas = {"fala.mp4": True, "canto.mp4": False, "sem_a_ia.mp4": None}
    monkeypatch.setattr(curto.separacao, "alguem_fala", respostas.get)
    assert [curto.ninguem_fala(video) for video in respostas] == [curto.COM_FALA, "", curto.SEM_OUVIR]
    # Sem palavra nenhuma, ou mudo, nem pergunta à IA.
    monkeypatch.setattr(curto.separacao, "alguem_fala", lambda video: pytest.fail("não precisava da IA"))
    monkeypatch.setattr(curto.narracao, "sem_fala", lambda video: True)
    assert curto.ninguem_fala("mao.mp4") == ""
    monkeypatch.setattr(curto.videos, "mudo", lambda video: True)
    assert curto.ninguem_fala("mudo.mp4") == ""


def test_a_ia_diz_se_alguem_fala(monkeypatch):
    for resposta, esperado in (({"fala": True, "canto": True}, True), ({"fala": False, "canto": True}, False), ({}, None),
                               ({"fala": "sim"}, None)):
        monkeypatch.setattr(curto.separacao, "_resposta_da_ia", lambda video, pedido, r=resposta: r)
        assert curto.separacao.alguem_fala("x.mp4") is esperado


def test_o_registro_conta_o_encurtado_e_o_porque_do_inteiro(monkeypatch):
    monkeypatch.setattr(curto, "ninguem_fala", lambda video: "")
    monkeypatch.setattr(curto, "cortar", lambda video, escolhidos, destino, de, some: "")
    _responder(monkeypatch, {"abre": 7, "meio": [3, 5, 6, 8, 11, 13], "fecha": 18})
    usados = curto.encurtar("relogio.mp4", "Relógio", "curto.mp4")
    assert len(usados) == 8
    monkeypatch.setattr(curto, "ninguem_fala", lambda video: curto.COM_FALA)
    assert curto.encurtar("relogio.mp4", "Relógio", "curto.mp4") == []
    linhas = registro_processos.sequencia("shopee_video", curto.PROCESSO, "2000-01-01 00:00:00")
    assert [(linha[2], linha[3]) for linha in linhas] == [
        (curto.ENCURTADO, f"46 s em {sum(b - a for a, b in usados):.0f} s, 8 pedaços, na batida"), (curto.INTEIRO, curto.COM_FALA)]
    # E o que acaba no fim de verdade da música.
    monkeypatch.setattr(curto, "ninguem_fala", lambda video: "")
    monkeypatch.setattr(curto.videos, "fim_da_musica", lambda video: 46.0)
    assert curto.encurtar("relogio.mp4", "Relógio", "curto.mp4")
    assert registro_processos.sequencia("shopee_video", curto.PROCESSO, "2000-01-01 00:00:00")[-1][3].endswith(", até o fim da música")
    # O vídeo de até 30 s e o sem o nome do produto vão inteiros, sem gastar nada.
    monkeypatch.setattr(curto, "ninguem_fala", lambda video: pytest.fail("nem era para ouvir"))
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 30.0)
    assert curto.encurtar("curto.mp4", "Relógio", "x.mp4") == []
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 46.0)
    assert curto.encurtar("relogio.mp4", "", "x.mp4") == []


# --- O corte de verdade ---

@SEM_FFMPEG
def test_o_curto_leva_a_musica_inteira_desde_o_comeco(monkeypatch, tmp_path):
    monkeypatch.undo()
    comprido, destino = str(tmp_path / "comprido.mp4"), str(tmp_path / "curto.mp4")
    # Três cenas lisas de 3 s, e um som que sobe de volume: a emenda no meio da música apareceria.
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=90x160:d=3:r=30", "-f", "lavfi", "-i",
                    "color=green:s=90x160:d=3:r=30", "-f", "lavfi", "-i", "color=blue:s=90x160:d=3:r=30", "-f", "lavfi", "-i",
                    "aevalsrc='0.02*t*sin(440*2*PI*t)':d=9:s=44100", "-filter_complex", "[0][1][2]concat=n=3[v]", "-map", "[v]", "-map",
                    "3:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", comprido], check=True)
    volumes = {}
    for musica in (True, False):
        monkeypatch.setattr(curto.videos, "soa_como_musica", lambda video, m=musica: m)
        assert curto.cortar(comprido, [(6.2, 7.7), (0.2, 1.7)], destino, some=0.3) == ""
        assert abs(curto.videos.duracao(destino) - 3.0) < 0.15
        volumes[musica] = curto.videos.som_por_janela(destino, 0.5)
    com, sem = volumes[True], volumes[False]
    # Com música, o som é o do começo dela, subindo; no de barulho, cada pedaço leva o seu (o 1º, do fim do vídeo, é o mais alto).
    assert com[0] < com[2] < com[4] or com[0] < com[2] < com[3]
    assert sem[0] > sem[-2] + 6
    # A música começa no segundo pedido dela, sem emenda, e some no fim; a abertura sabe de onde ela veio.
    monkeypatch.setattr(curto.videos, "soa_como_musica", lambda video: True)
    assert curto.cortar(comprido, [(6.2, 7.7), (0.2, 1.7)], destino, 4.0, 1.0) == ""
    de_la = curto.videos.som_por_janela(destino, 0.5)
    assert de_la[0] == pytest.approx(com[0] + 20 * math.log10(4.25 / 0.25), abs=2.5) and de_la[5] < de_la[3] - 6
    assert curto.videos.musica_de_antes(destino) == (comprido, 4.0) and curto.videos.musica_de_antes(comprido) == ("", 0.0)
    assert sorted(nome for nome in os.listdir(tmp_path) if nome.endswith(".mp4") or nome.startswith("tmp")) == ["comprido.mp4", "curto.mp4"]


# --- As amostras ---

@SEM_FFMPEG
def test_o_link_vem_gravado_no_arquivo(monkeypatch, tmp_path):
    monkeypatch.undo()
    com, sem = str(tmp_path / "com.mp4"), str(tmp_path / "sem.mp4")
    for destino, texto in ((com, "https://s.shopee.com.br/abc"), (sem, "um texto qualquer")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=90x160:d=1:r=10", "-pix_fmt", "yuv420p",
                        "-metadata", f"comment={texto}", destino], check=True)
    assert [curto._link_no_arquivo(arquivo) for arquivo in (com, sem, "nao_ha.mp4")] == ["https://s.shopee.com.br/abc", "", ""]


def test_as_amostras_comecam_pelo_video_que_o_claude_mandou(monkeypatch, tmp_path):
    pasta = tmp_path / "mudancas"
    pasta.mkdir()
    for nome in ("mudanca_curto_1.mp4", "mudanca_outra.mp4"):
        (pasta / nome).write_bytes(b"video")
    da_fonte = tmp_path / "fonte.mp4"
    da_fonte.write_bytes(b"video")
    monkeypatch.setattr(curto.mudancas_rafael, "PASTA_DOS_VIDEOS", str(pasta))
    monkeypatch.setattr(curto, "_link_no_arquivo", lambda caminho: "https://s.shopee.com.br/x")
    monkeypatch.setattr(curto.narracao, "_candidatos", lambda: [
        ("1", str(da_fonte), "https://s.shopee.com.br/y", ""), ("2", str(tmp_path / "sumiu.mp4"), "https://s.shopee.com.br/z", "")])
    assert curto.compridos() == [(str(pasta / "mudanca_curto_1.mp4"), "https://s.shopee.com.br/x", DURACAO),
                                 (str(da_fonte), "https://s.shopee.com.br/y", DURACAO)]
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 20.0)
    assert curto.compridos() == []


def test_as_amostras_vao_aos_casos_com_o_inteiro_e_o_curto_no_mesmo_estilo(monkeypatch, tmp_path, capsys):
    import casos_robo
    arquivo, caso = tmp_path / "relogio.mp4", tmp_path / "caso"
    arquivo.write_bytes(b"video")
    caso.mkdir()
    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(caso))
    monkeypatch.setattr(curto, "compridos", lambda: [(str(arquivo), "https://s.shopee.com.br/x", 46.0), (str(arquivo), "https://y", 90.0)])
    monkeypatch.setattr(curto.narracao, "_produto", lambda link: ("Relógio Segredo", b"foto", "https://shopee.com.br/x"))

    def cortar(video, nome, destino):
        shutil.copy(video, destino)
        return [(1.0, 3.0), (5.0, 8.0)]
    monkeypatch.setattr(curto, "encurtar", cortar)
    editados = []

    def editar(entrada, foto, destino, nome, estilo="", anotar=None):
        editados.append((os.path.basename(entrada), estilo))
        shutil.copy(entrada, destino)
        return "", "editado", ""
    monkeypatch.setattr(curto.edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(curto.videos, "copia_leve", lambda origem, destino: bool(open(destino, "wb").write(b"leve")))
    os.makedirs(curto.PASTA_DOS_EXEMPLOS)
    open(os.path.join(curto.PASTA_DOS_EXEMPLOS, "3_inteiro.mp4"), "wb").close()
    assert curto.main(["amostras", "1"]) == 0
    assert editados == [("relogio.mp4", curto.ESTILOS_DAS_AMOSTRAS[0]), ("1_curto_sem_edicao.mp4", curto.ESTILOS_DAS_AMOSTRAS[0])]
    # Ao Claude vai a cópia leve de cada um; os editados inteiros ficam para o privado do Rafael, e os da amostra de antes saem.
    assert {"1_inteiro.mp4", "1_curto.mp4", "1_como_veio.mp4", "1_curto_sem_edicao.mp4", "1.json", "1_foto.jpg"} <= set(os.listdir(caso))
    assert (caso / "1_inteiro.mp4").read_bytes() == b"leve" and (caso / "1_curto.mp4").read_bytes() == b"leve"
    assert sorted(os.listdir(curto.PASTA_DOS_EXEMPLOS)) == ["1_curto.mp4", "1_curto_sem_edicao.mp4", "1_inteiro.mp4"]
    dito = capsys.readouterr().out
    assert "Amostras nos casos: 1 de 1" in dito and "Segredo" not in dito and "https" not in dito
    assert curto.main([]) == 2


def test_uma_amostra_so_e_refeita_e_as_outras_ficam(monkeypatch, tmp_path, capsys):
    import casos_robo
    caso, arquivo, editados = tmp_path / "caso", tmp_path / "v.mp4", []
    caso.mkdir()
    arquivo.write_bytes(b"veio")
    monkeypatch.setattr(casos_robo, "guardar", lambda *_a, **_k: str(caso))
    monkeypatch.setattr(curto, "compridos", lambda: [(str(arquivo), "https://a", 46.3), (str(arquivo), "https://b", 54.7),
                                                     (str(arquivo), "https://c", 36.2), (str(arquivo), "https://d", 36.1)])
    monkeypatch.setattr(curto.narracao, "_produto", lambda link: (f"Produto {link[-1]}", b"foto", link))

    def encurtar(_video, _nome, destino):
        open(destino, "wb").close()
        return [(0.0, 8.0), (10.0, 18.0)]
    monkeypatch.setattr(curto, "encurtar", encurtar)

    def editar(_video, _foto, destino, nome, estilo="", anotar=None):
        editados.append((nome, estilo, os.path.basename(destino)))
        open(destino, "wb").write(b"de agora")
        return "", "editado", ""
    monkeypatch.setattr(curto.edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(curto.videos, "duracao", lambda *_a: 20.0)
    monkeypatch.setattr(curto.videos, "copia_leve", lambda *_a: True)
    os.makedirs(curto.PASTA_DOS_EXEMPLOS)
    for nome in ("1_inteiro.mp4", "2_curto.mp4", "3_curto.mp4"):
        with open(os.path.join(curto.PASTA_DOS_EXEMPLOS, nome), "wb") as saida:
            saida.write(b"de antes")
    assert curto.main(["amostras", "3:36"]) == 0
    # A 3ª, no estilo dela, pelo vídeo de 36 s; a 1ª e a 2ª ficam como estavam.
    assert editados == [("Produto c", "zoeira", "3_inteiro.mp4"), ("Produto c", "zoeira", "3_curto.mp4")]
    vistos = {nome: open(os.path.join(curto.PASTA_DOS_EXEMPLOS, nome), "rb").read() for nome in os.listdir(curto.PASTA_DOS_EXEMPLOS)}
    assert vistos["1_inteiro.mp4"] == vistos["2_curto.mp4"] == b"de antes" and vistos["3_curto.mp4"] == b"de agora"
    assert "Amostra 3: zoeira" in capsys.readouterr().out and os.path.exists(caso / "3.json")
    # Só uma versão de cada: o encurtado de antes fica, sem a IA escolher os pedaços de novo.
    editados.clear()
    monkeypatch.setattr(curto, "encurtar", lambda *_a: pytest.fail("escolheu os pedaços de novo"))
    assert curto.main(["amostras", "2:55:inteiro,3:36:curto"]) == 0
    assert editados == [("Produto b", "normal", "2_inteiro.mp4"), ("Produto c", "zoeira", "3_curto.mp4")]
    assert "Amostras nos casos: 2 de 2" in capsys.readouterr().out


def test_a_amostra_que_nao_da_certo_nunca_passa_para_um_video_que_nao_foi_pedido(monkeypatch, tmp_path, capsys):
    # Em 27/12/2026, o de 39 s tinha alguém falando, e a vez dele foi para o vídeo seguinte, por cima do exemplo 1, já aprovado.
    import casos_robo
    caso, arquivo, editados = tmp_path / "caso", tmp_path / "v.mp4", []
    caso.mkdir()
    arquivo.write_bytes(b"veio")
    monkeypatch.setattr(casos_robo, "guardar", lambda *_a, **_k: str(caso))
    monkeypatch.setattr(curto, "compridos", lambda: [(str(arquivo), "https://a", 39.2), (str(arquivo), "https://b", 36.2),
                                                     (str(arquivo), "https://c", 38.8), (str(arquivo), "https://d", 46.3)])
    monkeypatch.setattr(curto.narracao, "_produto", lambda link: (f"Produto {link[-1]}", b"foto", link))
    monkeypatch.setattr(curto, "encurtar", lambda _video, nome, destino: [(0.0, 8.0), (10.0, 18.0)] if nome == "Produto c" else [])

    def editar(_video, _foto, destino, nome, estilo="", anotar=None):
        editados.append((nome, os.path.basename(destino)))
        open(destino, "wb").close()
        return "", "editado", ""
    monkeypatch.setattr(curto.edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(curto.videos, "duracao", lambda *_a: 20.0)
    monkeypatch.setattr(curto.videos, "copia_leve", lambda *_a: True)
    # O de 39 s que não serve dá a vez a outro do mesmo tamanho, com o mesmo número.
    assert curto.main(["amostras", "3:39"]) == 0
    assert editados == [("Produto c", "3_inteiro.mp4"), ("Produto c", "3_curto.mp4")]
    # Sem nenhum que sirva, nada é feito.
    editados.clear()
    monkeypatch.setattr(curto, "encurtar", lambda *_a: [])
    assert curto.main(["amostras", "3:39"]) == 1 and not editados
    assert "Amostras nos casos: 0 de 1" in capsys.readouterr().out


def test_so_as_amostras_aprovadas_pelo_claude_vao_ao_rafael(monkeypatch, capsys):
    pasta, mandados = curto.PASTA_DOS_EXEMPLOS, []
    monkeypatch.setattr(curto.avisar_rafael, "mandar_videos_lado_a_lado", lambda par, legenda: mandados.append((par, legenda)) or True)
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 49.6 if "inteiro" in video else 23.9)
    assert curto.main(["mandar", "1"]) == 1 and not mandados                            # nenhum exemplo ainda
    os.makedirs(pasta)
    for numero in (1, 2, 3):
        for sobra in ("inteiro", "curto"):
            with open(os.path.join(pasta, f"{numero}_{sobra}.mp4"), "wb") as saida:
                saida.write(b"mp4")

    # O que falta ou não é número não vira outro exemplo, o log diz que faltou, e a pasta fica para a próxima vez.
    assert curto.main(["mandar", "2,9,x"]) == 1 and len(mandados) == 1 and os.path.isdir(pasta)
    assert curto.main(["mandar"]) == 1 and len(mandados) == 1
    mandados.clear()
    capsys.readouterr()

    assert curto.main(["mandar", "1, 3"]) == 0
    assert [par for par, _legenda in mandados] == [
        [os.path.join(pasta, f"{numero}_inteiro.mp4"), os.path.join(pasta, f"{numero}_curto.mp4")] for numero in (1, 3)]
    assert "Exemplo 1 de 2" in mandados[0][1] and "Exemplo 2 de 2" in mandados[1][1]
    assert "com 50 segundos" in mandados[0][1] and "com 24 segundos" in mandados[0][1] and "Nada está ligado ainda" in mandados[0][1]
    assert capsys.readouterr().out.strip() == "Exemplos mandados: 2 de 2"
    # Mandados todos, os arquivos grandes saem do servidor.
    assert not os.path.exists(pasta)


# --- No lugar do comprido, nos vídeos que vão ao ar ---

def test_o_comprido_so_vai_encurtado_com_o_encurtador_ligado(monkeypatch):
    pedidos = []

    def encurtar(video, nome, destino):
        pedidos.append((video, nome, destino))
        return [(0.0, 3.0)]
    monkeypatch.setattr(curto, "encurtar", encurtar)
    monkeypatch.setattr(curto, "LIGADO", False)
    assert curto.para_postar("relogio.mp4", "Relógio", "curto.mp4") == "" and not pedidos
    monkeypatch.setattr(curto, "LIGADO", True)
    with curto.api_gemini.com_pressa(150) as pressa:
        assert curto.para_postar("relogio.mp4", "Relógio", "curto.mp4") == "curto.mp4"
        assert pressa.prazo == 150 + curto.PRAZO_A_MAIS_S
    assert pedidos == [("relogio.mp4", "Relógio", "curto.mp4")]
    # O que fica inteiro (com fala, sem a IA), o que já é curto e o que está sem o nome do produto.
    monkeypatch.setattr(curto, "encurtar", lambda *_a: [])
    assert curto.para_postar("relogio.mp4", "Relógio", "curto.mp4") == ""
    monkeypatch.setattr(curto, "encurtar", encurtar)
    assert curto.para_postar("relogio.mp4", "", "curto.mp4") == ""
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 28.0)
    assert curto.para_postar("chinelo.mp4", "Chinelo", "curto.mp4") == "" and len(pedidos) == 1


def test_o_erro_do_encurtador_nunca_tira_o_video_da_vez(monkeypatch):
    def quebra(*_a):
        raise ValueError("sem espaço")
    monkeypatch.setattr(curto, "LIGADO", True)
    monkeypatch.setattr(curto, "encurtar", quebra)
    assert curto.para_postar("relogio.mp4", "Relógio", "curto.mp4") == ""
    assert consultar("SELECT resultado, detalhe FROM registro_processos WHERE processo = ?", curto.PROCESSO) == (
        curto.INTEIRO, "erro: ValueError")


def _que_encurta(monkeypatch):
    def para_postar(video, _nome, destino):
        with open(destino, "wb") as arquivo:
            arquivo.write(b"curto")
        return destino
    monkeypatch.setattr(curto, "para_postar", para_postar)


@pytest.mark.parametrize("narrado", [False, True])
def test_no_modo_assistente_a_edicao_e_feita_em_cima_do_curto(monkeypatch, tmp_path, narrado):
    import assistente_shopee_video as assistente
    import postador_shopee_video as ps
    _que_encurta(monkeypatch)
    ouvidos, editados, anotado = [], [], {}

    def narrar(video, _nome, destino, **_k):
        with open(video, "rb") as arquivo:
            ouvidos.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"narrado")
        return curto.narracao.COM_A_VOZ if narrado else curto.narracao.SO_A_MUSICA

    def editar(video, *_a, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        return "", curto.edicao_video.COM_LEGENDAS, ""
    monkeypatch.setattr(ps, "baixar_foto", lambda _endereco: b"foto")
    monkeypatch.setattr(curto.narracao, "narrar_para_postar", narrar)
    monkeypatch.setattr(curto.edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(curto.videos, "duracao", lambda video: 21.0 if video.endswith("_curto.mp4") else DURACAO)
    original = tmp_path / "original.mp4"
    original.write_bytes(b"comprido")
    video, produtos = {"id": "viral:clone_1_1", "arquivo": str(original)}, [{"nome": "Relógio", "imagem": "https://cf.shopee.com.br/g"}]
    assert assistente._editar(video, produtos, str(tmp_path / "pronto.mp4"), narrar=True, anotar=anotado) == ""
    assert ouvidos == [b"curto"] and editados == [b"narrado" if narrado else b"curto"]
    assert anotado["encurtado"] == [round(DURACAO), 21]
    # Os passos dizem que ele foi encurtado, e a cópia de passagem sai do disco.
    assert f"Encurtei de {round(DURACAO)} para 21 segundos" in assistente.linha_de_onde_veio(video["id"], {"encurtado": anotado["encurtado"]})
    assert not (tmp_path / "pronto_curto.mp4").exists() and original.read_bytes() == b"comprido"


def test_no_rascunho_do_robo_o_editar_refaz_a_partir_do_curto(monkeypatch, tmp_path):
    import db
    import robo_shopee_video as robo
    _que_encurta(monkeypatch)
    editados = []

    def editar(video, _foto, destino, *_a, anotar=None, **_k):
        with open(video, "rb") as arquivo:
            editados.append(arquivo.read())
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado")
        anotar["refazer"] = {"textos": {}}
        return "", robo.edicao_video.COM_LEGENDAS, ""
    db.salvar_config(robo.CHAVE_CONFIG, {**robo.PADRAO, "edicao_ligada": True})
    monkeypatch.setattr(robo.ps, "anuncio_do_produto", lambda _video: {"foto": b"\xff\xd8\xfffoto", "nome": "Relógio", "preco": 9.9})
    monkeypatch.setattr(robo, "cupom_do_video", lambda *_a: "")
    monkeypatch.setattr(curto.narracao, "narrar_para_postar", lambda *_a: curto.narracao.SO_A_MUSICA)
    monkeypatch.setattr(robo.edicao_video, "editar_para_postar", editar)
    original, copia, edicao = tmp_path / "original.mp4", str(tmp_path / "copia.mp4"), {}
    original.write_bytes(b"comprido")
    robo.copiar_para_o_rascunho({"id": "viral:clone_1_1", "arquivo": str(original), "link": "https://s.shopee.com.br/x"}, "viral", copia,
                                edicao=edicao, narrar=True)
    assert editados == [b"curto"]
    with open(edicao["guardado"]["original"], "rb") as arquivo:
        assert arquivo.read() == b"curto"
    assert not (tmp_path / "copia_curto.mp4").exists() and original.exists()

"""O caderno da edição: o que o servidor recebeu e o que a IA respondeu em cada vídeo editado sozinho, para o Claude repetir a edição."""
import asyncio
import concurrent.futures
import contextvars
import importlib.util
import json
import os
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import api_gemini
import caderno_da_edicao as caderno
import db
import edicao_video
import olhar_canais
import videos
from conftest import inserir

ESCRITO, OUVIDO = '{"textos": ["um"]}', '{"fala": ["dois"]}'


@pytest.fixture(autouse=True)
def ligado(monkeypatch):
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    monkeypatch.setattr(caderno, "LIGADO", True)


@pytest.fixture
def ia(monkeypatch):
    """A IA de mentira por baixo dos dois pedidos: o texto responde ESCRITO, e o vídeo, OUVIDO; trocar os valores muda a resposta."""
    diz = {"texto": ESCRITO, "video": OUVIDO}

    async def texto(_conteudo, _quem):
        return diz["texto"]

    async def video(_caminho, _prompt, _imagens, _quem):
        return diz["video"]
    monkeypatch.setattr(api_gemini, "_texto_da_cascata", texto)
    monkeypatch.setattr(api_gemini, "_analise_do_video", video)
    # Na edição de verdade, quem pede é uma função do edicao_video, a mesma no servidor e no Claude.
    monkeypatch.setattr(api_gemini, "_quem_pediu", lambda: "edicao_video.um_pedido")
    return diz


def _pedir_os_dois():
    """Um pedido de cada tipo, o do vídeo noutra thread, como a edição faz."""
    escrito = asyncio.run(api_gemini.gerar_texto_gemini("?"))
    with concurrent.futures.ThreadPoolExecutor(1) as fio:
        ouvido = fio.submit(contextvars.copy_context().run, lambda: asyncio.run(api_gemini.analisar_video_gemini("v.mp4", "?"))).result()
    return escrito, ouvido


@pytest.fixture
def edicao(monkeypatch, ia, tmp_path):
    """O editar_para_postar de mentira: pergunta à IA, anota e responde feito (ou levanta erro). Traz (o vídeo, os pedidos, o que muda)."""
    pedidos, muda = [], {"feito": ("", "com o Editor 2", ""), "erro": None}

    def editar(video, foto, destino, produto="", anotar=None, **mais):
        pedidos.append({"video": video, "foto": foto, "destino": destino, "produto": produto, "respostas": _pedir_os_dois(), **mais})
        if anotar is not None:
            anotar.update(foto=foto, formula=True, refazer={"cena": "caixa", "musica": ""})
        if muda["erro"]:
            raise muda["erro"]
        return muda["feito"]
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    video = tmp_path / "entrada.mp4"
    video.write_bytes(b"o video")
    return str(video), pedidos, muda


def _dados(marca):
    with open(os.path.join(caderno.PASTA, marca, caderno.DADOS), encoding="utf-8") as arquivo:
        return json.load(arquivo)


def test_as_respostas_da_ia_so_sao_anotadas_para_quem_abriu_o_bloco(ia):
    assert _pedir_os_dois() == (ESCRITO, OUVIDO)
    with api_gemini.anotando() as respostas:
        assert _pedir_os_dois() == (ESCRITO, OUVIDO)
        ia["texto"] = None
        assert asyncio.run(api_gemini.gerar_texto_gemini("?")) is None
    _pedir_os_dois()
    assert [resposta["resposta"] for resposta in respostas] == [ESCRITO, OUVIDO, None]
    assert {resposta["quem"] for resposta in respostas} == {"edicao_video.um_pedido"}


def test_o_caderno_guarda_o_que_a_edicao_recebeu_o_que_a_ia_disse_e_o_que_saiu(edicao):
    video, pedidos, _muda = edicao
    db.salvar_config("shopee_video", {"capa_com_chamada": True, edicao_video.MUSICA_DA_VEZ: 4})
    videos.lembrar_a_fala(video, [(0.5, 0.9, "olha")])
    anotado = {}
    feito = caderno.editar("amigo", video, b"a foto", "saida.mp4", "Garrafa térmica", anotar=anotado, estilo="zoeira",
                           sortear_a_abertura=True, outras_fotos=[b"outra"])
    assert feito == ("", "com o Editor 2", "")
    assert pedidos == [{"video": video, "foto": b"a foto", "destino": "saida.mp4", "produto": "Garrafa térmica",
                        "respostas": (ESCRITO, OUVIDO), "estilo": "zoeira", "sortear_a_abertura": True, "outras_fotos": [b"outra"]}]
    marca, = caderno.novos(datetime.now() - timedelta(minutes=1), 9)
    assert marca.endswith("-amigo")
    pasta = Path(caderno.PASTA, marca)
    assert (pasta / caderno.VIDEO).read_bytes() == b"o video" and (pasta / caderno.FOTO).read_bytes() == b"a foto"
    dados = _dados(marca)
    assert dados["produto"] == "Garrafa térmica" and dados["argumentos"] == {"estilo": "zoeira", "sortear_a_abertura": True}
    assert [resposta["resposta"] for resposta in dados["respostas"]] == [ESCRITO, OUVIDO]
    assert dados["anotado"] == {"formula": True, "refazer": {"cena": "caixa", "musica": ""}} and dados["feito"] == list(feito)
    assert dados["fala"] == [[0.5, 0.9, "olha"]] and dados["por_baixo_da_voz"] == []
    assert dados["painel"]["capa"] is True and dados["painel"]["musica"] == 4 and dados["painel"]["escolhas"]["miniatura"]


def test_o_erro_da_edicao_fica_no_caderno_e_segue_para_quem_chamou(edicao):
    video, _pedidos, muda = edicao
    muda["erro"] = ValueError("a frase do criador")
    with pytest.raises(ValueError):
        caderno.editar("assistente", video, b"a foto", "saida.mp4", "Garrafa")
    marca, = caderno.novos(datetime.now() - timedelta(minutes=1), 9)
    assert _dados(marca)["feito"] == ["erro (ValueError)", "", ""] and len(_dados(marca)["respostas"]) == 2


def test_sem_conseguir_guardar_a_edicao_sai_do_mesmo_jeito(edicao, monkeypatch, tmp_path):
    video, _pedidos, _muda = edicao
    ocupado = tmp_path / "ocupado"
    ocupado.write_text("um arquivo no lugar da pasta")
    monkeypatch.setattr(caderno, "PASTA", str(ocupado))
    assert caderno.editar("assistente", video, b"a foto", "saida.mp4", "Garrafa") == ("", "com o Editor 2", "")
    assert caderno.novos(datetime.now() - timedelta(minutes=1), 9) == []


def test_o_video_grande_demais_fica_sem_caderno(edicao, monkeypatch):
    video, _pedidos, _muda = edicao
    monkeypatch.setattr(caderno, "MAIOR_VIDEO", 3)
    assert caderno.editar("assistente", video, b"a foto", "saida.mp4", "Garrafa")[1] == "com o Editor 2"
    assert not os.path.exists(caderno.PASTA)


def test_desligado_nada_e_guardado(edicao, monkeypatch):
    video, pedidos, _muda = edicao
    monkeypatch.setattr(caderno, "LIGADO", False)
    assert caderno.editar("assistente", video, b"a foto", "saida.mp4", "Garrafa", estilo="dinamico") == ("", "com o Editor 2", "")
    assert pedidos[0]["estilo"] == "dinamico" and not os.path.exists(caderno.PASTA)


def test_so_ficam_os_mais_novos_e_so_por_uns_dias(edicao):
    video, _pedidos, _muda = edicao
    agora = datetime(2026, 12, 28, 15, 0)

    def guardar(quando):
        return caderno.guardar("assistente", video, b"a foto", "Garrafa", {}, [], ("", "", ""), agora=quando)
    velho = guardar(agora - timedelta(days=caderno.DIAS, hours=1))
    assert velho in os.listdir(caderno.PASTA)
    feitos = [guardar(agora + timedelta(minutes=minuto)) for minuto in range(caderno.GUARDADOS + 2)]
    assert sorted(os.listdir(caderno.PASTA)) == feitos[2:]


def test_o_olhar_leva_os_cadernos_da_janela_ate_o_tamanho_do_pacote(edicao, monkeypatch, tmp_path):
    video, _pedidos, _muda = edicao
    agora = datetime(2026, 12, 28, 15, 0)
    marcas = [caderno.guardar("amigo", video, b"a foto", "Garrafa", {}, [], ("", "", ""), agora=agora - timedelta(minutes=minutos))
              for minutos in (200, 20, 10, 5)]
    pacote = tmp_path / "pacote"
    pacote.mkdir()
    assert olhar_canais._dos_cadernos(str(pacote), agora - timedelta(hours=1)) == [marcas[3], marcas[2], marcas[1]]
    assert (pacote / f"caderno_{marcas[1]}.jpg").read_bytes() == b"a foto"
    monkeypatch.setattr(olhar_canais, "TAMANHO_DOS_CADERNOS", len(b"o video") + 1)
    assert olhar_canais._dos_cadernos(str(pacote), agora - timedelta(hours=1)) == [marcas[3], marcas[2]]


def test_o_video_vai_como_a_edicao_o_recebeu_e_so_o_grande_numa_copia_leve(edicao, monkeypatch, tmp_path):
    # Na prova de 28/12/2026, com a cópia leve, o leitor viu um texto a mais no vídeo, e a miniatura da edição repetida mudou de lugar.
    video, _pedidos, _muda = edicao
    marca, larguras = caderno.guardar("amigo", video, b"a foto", "Garrafa", {}, [], ("", "", "")), []

    def copia_leve(_caminho, destino, largura):
        larguras.append(largura)
        return bool(Path(destino).write_bytes(b"leve"))
    monkeypatch.setattr(videos, "copia_leve", copia_leve)
    assert caderno.levar(marca, str(tmp_path)) == len(b"o video") and not larguras
    assert (tmp_path / f"caderno_{marca}.mp4").read_bytes() == b"o video"
    monkeypatch.setattr(caderno, "CABE_COMO_VEIO", 3)
    assert caderno.levar(marca, str(tmp_path)) == len(b"leve") and larguras == [caderno.LARGURA_DA_COPIA]
    # O que não saiu na cópia não é anunciado no pacote.
    monkeypatch.setattr(videos, "copia_leve", lambda *a, **k: False)
    assert caderno.levar(marca, str(tmp_path)) == 0
    assert olhar_canais._dos_cadernos(str(tmp_path), datetime.now() - timedelta(hours=1)) == []


# --- A edição repetida pelo Claude (.claude/scripts/repetir_edicao.py) ---

@pytest.fixture
def repetir(monkeypatch):
    """O programa do Claude; o que ele troca nos módulos do robô volta ao fim do teste."""
    import cena_da_frase
    import registro_processos
    for modulo, nome in ((api_gemini, "gerar_texto_gemini"), (api_gemini, "analisar_video_gemini"), (cena_da_frase, "escolher"),
                         (registro_processos, "registrar"), (edicao_video, "textos_da_tela")):
        monkeypatch.setattr(modulo, nome, getattr(modulo, nome))
    caminho = Path(__file__).resolve().parent.parent / ".claude" / "scripts" / "repetir_edicao.py"
    especificacao = importlib.util.spec_from_file_location("repetir_edicao", caminho)
    modulo = importlib.util.module_from_spec(especificacao)
    especificacao.loader.exec_module(modulo)
    return modulo


def _levado(edicao, tmp_path, **mais):
    """O caderno de uma edição, já no pacote aberto do Claude: o prefixo dos arquivos."""
    video, _pedidos, _muda = edicao
    caderno.editar("amigo", video, b"a foto", "saida.mp4", "Garrafa", anotar={}, **mais)
    marca, = caderno.novos(datetime.now() - timedelta(minutes=1), 9)
    assert caderno.levar(marca, str(tmp_path))
    return str(tmp_path / f"caderno_{marca}")


def test_o_claude_repete_a_edicao_com_as_mesmas_respostas_sem_chamar_a_ia(edicao, repetir, ia, monkeypatch, tmp_path):
    prefixo = _levado(edicao, tmp_path, estilo="zoeira", sortear_a_abertura=True)
    _video, pedidos, _muda = edicao
    ia.update(texto="a IA de verdade", video="a IA de verdade")
    formulas = []
    monkeypatch.setattr(edicao_video, "textos_da_tela", lambda *a, formula=None, **k: formulas.append(formula))
    no_servidor, agora, respostas, anotado = repetir.repetir(prefixo, str(tmp_path / "de_novo.mp4"))
    assert no_servidor == agora == ["", "com o Editor 2", ""]
    # O sorteio da fórmula da frase não se repete: vale o do servidor.
    assert pedidos[-1] == {"video": f"{prefixo}.mp4", "foto": b"a foto", "destino": str(tmp_path / "de_novo.mp4"), "produto": "Garrafa",
                           "respostas": (ESCRITO, OUVIDO), "estilo": "zoeira"}
    edicao_video.textos_da_tela("v.mp4")
    assert formulas == [True]
    assert not respostas.a_mais and not respostas.sobraram() and anotado["refazer"]["cena"] == "caixa"
    import cena_da_frase
    assert cena_da_frase.escolher({}) == "caixa"


def test_a_repeticao_sabe_da_nossa_musica_que_vai_por_baixo_da_narracao(edicao, repetir, tmp_path):
    # Sem isso, a abertura da repetição não seria a do servidor: o vídeo chega à edição com a voz e a música já juntas.
    musica = os.path.join(edicao_video.PASTA_DA_MIDIA, "musica_fofa.m4a")
    videos.lembrar_o_fundo(edicao[0], musica, 16.154, -14.0, True)
    prefixo = _levado(edicao, tmp_path)
    repetir.repetir(prefixo, str(tmp_path / "de_novo.mp4"))
    assert videos.fundo_da_voz(f"{prefixo}.mp4") == (musica, 16.154, -14.0, True)


def test_a_repeticao_toca_na_abertura_a_musica_do_proprio_video_que_ficou_por_baixo_da_narracao(edicao, repetir, monkeypatch, tmp_path):
    # 01/01/2027: a repetição de um vídeo narrado abria muda, porque só a nossa música ia no caderno, e não a do próprio vídeo.
    original = tmp_path / "original.mp4"
    original.write_bytes(b"o video antes da voz")
    larguras = []

    def copia_leve(caminho, destino, largura):
        larguras.append(largura)
        return bool(Path(destino).write_bytes(b"pequeno: " + Path(caminho).read_bytes()))
    monkeypatch.setattr(videos, "copia_leve", copia_leve)
    videos.lembrar_o_fundo(edicao[0], str(original), 0.0, -9.5, False)
    prefixo = _levado(edicao, tmp_path)
    original.unlink()                               # no servidor, ele já foi embora
    assert larguras == [caderno.LARGURA_DO_SOM_DE_BAIXO]
    repetir.repetir(prefixo, str(tmp_path / "de_novo.mp4"))
    arquivo, segundo, mudou, nossa = videos.fundo_da_voz(f"{prefixo}.mp4")
    assert Path(arquivo).read_bytes() == b"pequeno: o video antes da voz" and (segundo, mudou, nossa) == (0.0, -9.5, False)
    # A cópia que não saiu deixa o caderno como o do vídeo sem narração.
    monkeypatch.setattr(videos, "copia_leve", lambda *a, **k: False)
    original.write_bytes(b"o video antes da voz")
    assert caderno._por_baixo_da_voz(edicao[0], str(tmp_path)) == []


def test_a_repeticao_do_video_narrado_tem_a_legenda_do_texto_que_a_voz_leu(edicao, repetir, monkeypatch, tmp_path):
    # Sem isso, a repetição do vídeo narrado saía sem legenda (o do relógio, 01/01/2027): o texto só existia na memória do servidor.
    import narracao_shopee_video as narracao
    frases = [(0.4, 4.1, "Sabe aquele encontro?"), (5.2, 8.8, "Com esse visor você confere tudo.")]
    monkeypatch.setattr(narracao, "legendas_do_roteiro", lambda video: frases)
    prefixo = _levado(edicao, tmp_path)
    monkeypatch.setattr(narracao, "legendas_do_roteiro", lambda video: [])
    repetir.repetir(prefixo, str(tmp_path / "de_novo.mp4"))
    assert narracao.legendas_do_roteiro("v.mp4") == frases


def test_o_pedido_que_o_conserto_faz_a_mais_fica_sem_resposta_e_aparece(repetir):
    respostas = repetir.Respostas([{"quem": "a.um", "resposta": "1"}, {"quem": "a.dois", "resposta": None},
                                   {"quem": "a.um", "resposta": "2"}])
    assert [respostas.proxima("a.um"), respostas.proxima("a.um"), respostas.proxima("a.um")] == ["1", "2", None]
    assert respostas.proxima("b.novo") is None
    assert respostas.a_mais == ["a.um", "b.novo"] and respostas.sobraram() == ["a.dois"]


def test_noutro_estilo_a_edicao_se_repete_com_o_resto_igual(repetir):
    dados = {"argumentos": {"estilo": "zoeira", "tem_musica": True, "medir_a_abertura": True}}
    assert repetir.argumentos_da_edicao(dados) == {"estilo": "zoeira", "tem_musica": True}
    assert repetir.argumentos_da_edicao(dados, "dinamico") == {"estilo": "dinamico", "tem_musica": True}

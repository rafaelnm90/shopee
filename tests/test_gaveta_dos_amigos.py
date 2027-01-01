"""
A gaveta do grupo dos amigos (pedido do Rafael de 27/12/2026, 0h15): os vídeos prontos que o servidor deixa guardados de manhã cedo e
que o amigo recebe em segundos, só os bem editados, sem repetir o produto para a mesma pessoa.
"""
import os
from datetime import datetime, timedelta

import pytest

import assistente_shopee_video as asv
import db
import gaveta_dos_amigos as gaveta
from conftest import consultar, inserir, rodar
from fuso import fuso_horario
import test_amigos_shopee_video as do_grupo
from test_amigos_shopee_video import _grupo, _pedir, _pessoa, _sem_atender_na_hora
from test_assistente_shopee_video import AMIGO, TEXTOS, BotDoGrupo, _ofertas_da_fila, _rotulos

am = do_grupo.am                    # a fixture do grupo
BOM = {"na_tela": [[1.0, 4.0], [5.0, 8.0], [10.0, 13.0]], "refazer": {"cena": "luz"}, "estilo": "zoeira"}


@pytest.fixture(autouse=True)
def tabela_das_configuracoes():
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def _as(hora, dia=27):
    return datetime.strptime(f"2026-12-{dia} {hora}", "%Y-%m-%d %H:%M").replace(tzinfo=fuso_horario)


def _guardar(video_id, item, agora, conteudo=b"editado"):
    with open("pronto.mp4", "wb") as arquivo:
        arquivo.write(conteudo)
    gaveta.guardar({"video_id": video_id, "passos": f"🎬 {gaveta.QUEM}, a sua postagem do {item}", "estilo": "zoeira", "item": item,
                    "botoes": {"link": "https://s.shopee.com.br/x", "titulo": "Título", "comentario": "", "nome": ""},
                    "assinatura": "1:2"}, "pronto.mp4", agora)


# --- O que serve ---

def test_so_o_video_bem_editado_vai_para_a_gaveta():
    # Os dois vídeos de 26/12/2026: a garrafa ficou os últimos 3 s sem nada, e o liquidificador, com um texto só em 14 s.
    serve = gaveta.por_que_nao_serve
    assert serve(BOM, True, 14.0) == ""
    assert serve(BOM, False, 14.0) == gaveta.SEM_CONFERIR
    assert serve(dict(BOM, defeitos=["quadro preto no meio"]), True, 14.0) == gaveta.COM_DEFEITO
    assert serve(dict(BOM, refazer={}), True, 14.0) == gaveta.SEM_A_FRASE == serve({}, True, 14.0)
    assert serve(dict(BOM, na_tela=[[6.0, 9.0]]), True, 14.0) == gaveta.POUCO_TEXTO == serve(dict(BOM, na_tela=None), True, 14.0)
    # O relógio de 27/12: os 12 últimos segundos sem texto nenhum.
    assert serve(dict(BOM, na_tela=[[1, 4], [5, 8], [9, 12], [13, 16], [17, 20]]), True, 32.0) == gaveta.COM_VAO
    # A legenda da fala conta como texto; os trechos que se cruzam não contam duas vezes o vão.
    assert serve(dict(BOM, na_tela=[[0, 9], [2, 5], [8, 14]]), True, 14.0) == ""
    assert [gaveta.no_tempo(d) for d in (5, 7, 20, 32, 33, 0, None)] == [False, True, True, True, False, False, False]


# --- A gaveta ---

def test_a_gaveta_guarda_entrega_e_esquece():
    import registro_processos as rp
    _guardar("a", "11", _as("06:00"))
    _guardar("b", "22", _as("06:10"))
    prontos = gaveta.os_que_servem(agora=_as("12:00"))
    assert [envio["video_id"] for envio in prontos] == ["a", "b"] and gaveta.itens() == {"11", "22"}
    assert all(os.path.exists(gaveta.caminho(envio)) for envio in prontos) and len({envio["arquivo"] for envio in prontos}) == 2
    # Quem já recebeu o produto 11 fica com o outro.
    assert [envio["video_id"] for envio in gaveta.os_que_servem({"11"}, _as("12:00"))] == ["b"]
    arquivo = gaveta.caminho(prontos[0])
    gaveta.tirar("a")
    assert not os.path.exists(arquivo) and gaveta.itens() == {"22"}
    # O que perdeu o arquivo e o que passou da validade saem sozinhos.
    _guardar("c", "33", _as("06:20"))
    os.remove(gaveta.caminho(gaveta.ler()["prontos"][-1]))
    assert [envio["video_id"] for envio in gaveta.os_que_servem(agora=_as("12:00"))] == ["b"]
    assert gaveta.os_que_servem(agora=_as("06:10") + gaveta.VALIDADE) == [] and gaveta.ler()["prontos"] == []
    assert gaveta._idade({}, _as("12:00")) == gaveta.VALIDADE
    linhas = sorted((linha[2], linha[3]) for linha in rp.contagem("2000-01-01 00:00:00") if linha[1] == gaveta.PROCESSO)
    assert linhas == [("entregue", ""), ("guardado", "1 na gaveta"), ("guardado", "2 na gaveta"),
                      ("saiu da gaveta", gaveta.SEM_O_ARQUIVO), ("saiu da gaveta", gaveta.VELHO)]


def test_o_que_o_claude_viu_e_achou_ruim_sai_pela_marca(capsys):
    _guardar("a", "11", _as("06:00"))
    _guardar("b", "22", _as("06:10"))
    ruim = gaveta.ler()["prontos"][0]
    arquivo = gaveta.caminho(ruim)
    assert gaveta.main([f"tirar:{gaveta.marca(ruim)}"]) == 0
    assert gaveta.itens() == {"22"} and not os.path.exists(arquivo)
    assert consultar("SELECT resultado, detalhe FROM registro_processos ORDER BY id DESC LIMIT 1") == (gaveta.SAIU, gaveta.VISTO_E_TIRADO)
    dito = capsys.readouterr().out
    assert "1 na gaveta" in dito and "11" not in dito and "a, a sua" not in dito
    # A marca que não existe e o uso errado não mexem em nada.
    assert gaveta.main(["tirar:00000000"]) == 1 and gaveta.main([]) == 2 == gaveta.main(["guardar:x"]) == gaveta.main(["tirar:"])
    assert gaveta.itens() == {"22"}


def test_a_gaveta_so_enche_de_manha_cedo_e_poucas_vezes():
    hora = gaveta.hora_de_encher
    assert [hora(_as(h)) for h in ("05:09", "05:10", "08:59", "09:00", "21:00")] == [False, True, True, False, False]
    for _ in range(gaveta.TENTATIVAS_POR_DIA):
        assert hora(_as("06:00"))
        gaveta.contar_a_tentativa(_as("06:00"))
    assert not hora(_as("06:30")) and hora(_as("06:30", dia=28))
    gaveta.contar_a_tentativa(_as("06:30", dia=28))
    assert (gaveta.ler()["dia"], gaveta.ler()["tentativas"]) == ("2026-12-28", 1)
    # Cheia, não prepara mais.
    _guardar("a", "11", _as("06:00", dia=28))
    assert hora(_as("06:30", dia=28))
    _guardar("b", "22", _as("06:00", dia=28))
    assert not hora(_as("06:30", dia=28))


# --- O preparo e a entrega ---

@pytest.fixture
def fonte(monkeypatch):
    """Cinco vídeos na fonte, o 1º o que mais paga e o último abaixo do mínimo; a edição de mentira anota o que "anotado" tem."""
    import edicao_video
    import postador_shopee_video as ps
    import videos
    db.salvar_config("shopee_video", {"edicao_ligada": True})
    _ofertas_da_fila(monkeypatch, {nome: {"item": str(n), "preco": preco, "comissao": 10.0, "vendas": 5000, "nota": 4.9}
                                   for n, (nome, preco) in enumerate((("a", 90), ("b", 80), ("c", 70), ("d", 60), ("e", 5)), 1)})
    usados = {"anotado": dict(BOM), "pressa": []}

    async def gerar(arquivo, nome="", leves=False, **_k):
        return TEXTOS

    async def converter(link, etiqueta, avisar_falha=True):
        return link

    async def a_venda(loja, item):
        return item not in usados.get("fora", ())

    def editar(video, foto, destino, produto="", avisos=False, anotar=None, **opcoes):
        import api_gemini
        usados["opcoes"], usados["pressa"] = opcoes, [*usados["pressa"], api_gemini._pressa.get() is not None]
        anotar.update(usados["anotado"])
        with open(destino, "wb") as arquivo:
            arquivo.write(b"editado " + os.path.basename(video).encode())
        return "", edicao_video.COM_LEGENDAS, ""
    monkeypatch.setattr(asv, "gerar_textos", gerar)
    monkeypatch.setattr(asv.api_shopee, "converter_link_shopee", converter)
    monkeypatch.setattr(asv.api_shopee, "produto_a_venda", a_venda)
    monkeypatch.setattr(ps, "baixar_foto", lambda endereco: b"foto")
    monkeypatch.setattr(edicao_video, "editar_para_postar", editar)
    monkeypatch.setattr(videos, "duracao", lambda arquivo: 14.0)
    monkeypatch.setattr(asv.narracao, "narrar_para_postar", lambda *_a, **_k: "")
    monkeypatch.setattr(asv.separacao, "separar_para_postar", lambda *_a: "")
    return usados


def test_o_video_pronto_vai_ao_amigo_em_segundos_e_a_mais_ninguem(fonte):
    bot = BotDoGrupo()
    assert rodar(asv.preparar_para_a_gaveta(bot, 42, _as("06:00"))) == asv.NA_GAVETA
    # Os 3 que mais pagam ficam para o Rafael: a gaveta pega o 4º, sem pressa, com a fórmula da frase por sorteio.
    assert [envio["video_id"] for envio in gaveta.ler()["prontos"]] == ["d"] and bot.envios == []
    assert fonte["pressa"] == [False] and fonte["opcoes"]["sortear_a_abertura"] and "medir_a_abertura" not in fonte["opcoes"]
    assert consultar("SELECT status, item, amigo FROM shopee_video_enviados WHERE id_unico = 'd'") == ("na_gaveta", "4", gaveta.DONO)
    assert asv.enviados_aos_amigos(_as("06:30")) == (0, 0) and "d" not in {video["id"] for video in asv._proximos_videos()}
    # Quem toca recebe o que está pronto, com o nome dele e em resposta ao pedido.
    assert rodar(asv.entregar_da_gaveta(bot, AMIGO, _as("12:00"))) is True
    video, passos = bot.envios
    assert (video["chat"], video["responde_a"], passos["responde_a"]) == (-1001, 55, video["id"])
    assert passos["conteudo"].startswith("🎬 @ana_teste, a sua postagem") and gaveta.QUEM not in passos["conteudo"]
    assert "no estilo Zoeira" in video["conteudo"] and "📋 Copiar o título" in _rotulos(passos["botoes"])
    assert consultar("SELECT status, item, amigo FROM shopee_video_enviados WHERE id_unico = 'd'") == ("enviado", "4", "7")
    assert gaveta.ler()["prontos"] == [] and os.listdir(gaveta.PASTA) == [] and asv.itens_do_amigo(7) == {"4"}
    # Vazia, o pedido é feito na hora.
    assert rodar(asv.entregar_da_gaveta(bot, AMIGO, _as("12:05"))) is False and len(bot.envios) == 2


def test_o_video_fraco_da_gaveta_e_editado_com_a_nitidez_refeita(fonte, monkeypatch):
    # O da gaveta não tem hora: o fraco da fonte passa antes pela rede da nitidez (pedido do Rafael de 27/12/2026, 21h15).
    import nitidez_do_video
    pedidos = []

    def refazer(video, destino, ate):
        pedidos.append((os.path.basename(video), ate))
        with open(destino, "wb") as arquivo:
            arquivo.write(b"nitido")
        return destino
    monkeypatch.setattr(nitidez_do_video, "para_postar", refazer)
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:00"))) == asv.NA_GAVETA
    assert pedidos == [("d.mp4", asv.CALMA_DA_GAVETA)]
    pronto = os.path.join(gaveta.PASTA, os.listdir(gaveta.PASTA)[0])
    with open(pronto, "rb") as arquivo:
        assert arquivo.read().startswith(b"editado ") and b"_nitido.mp4" in open(pronto, "rb").read()


def test_a_edicao_fraca_fica_na_fonte_e_a_gaveta_nao_a_tenta_de_novo(fonte):
    fonte["anotado"] = dict(BOM, na_tela=[[6.0, 9.0]])
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:00"))) == asv.NAO_SERVE_PARA_A_GAVETA
    assert gaveta.ler()["prontos"] == [] and gaveta.de_fora() == {"d"} and "d" in {video["id"] for video in asv._proximos_videos()}
    # O seguinte é outro; o abaixo do mínimo nunca entra.
    fonte["anotado"] = dict(BOM)
    foram = [rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:10"))) for _ in range(4)]
    assert foram == [asv.NA_GAVETA] * 3 + [asv.NENHUM_PARA_O_AMIGO]
    assert [envio["video_id"] for envio in gaveta.ler()["prontos"]] == ["a", "b", "c"]


def test_o_video_comprido_demais_nem_e_editado_para_a_gaveta(fonte, monkeypatch):
    import videos
    monkeypatch.setattr(videos, "duracao", lambda arquivo: 46.0)
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:00"))) == asv.NENHUM_PARA_O_AMIGO
    assert "opcoes" not in fonte and gaveta.de_fora() == set()


def test_o_de_outro_produto_nao_gasta_a_edicao_da_gaveta(fonte, monkeypatch):
    # Em 1/01/2027, às 6h07, uma pipoqueira cinza, de marca, foi editada inteira para o anúncio da vermelha antes de a conferência a
    # barrar: uma das 4 edições do dia e umas dez perguntas à IA.
    conferidos, outros = [], {"d", "a"}

    async def conferir(video):
        conferidos.append((video["id"], len(fonte["pressa"])))
        return video["id"] not in outros
    monkeypatch.setattr(asv, "_o_produto_confere", conferir)
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:00"))) == asv.NA_GAVETA
    # Cada um é conferido uma vez, antes de qualquer edição, e só o que confere é editado.
    assert conferidos == [("d", 0), ("a", 0), ("b", 0)] and len(fonte["pressa"]) == 1
    assert [envio["video_id"] for envio in gaveta.ler()["prontos"]] == ["b"]
    assert consultar("SELECT status FROM shopee_video_enviados WHERE id_unico = 'd'") == (asv.STATUS_OUTRO_PRODUTO,)


def test_a_volta_da_gaveta_para_no_terceiro_de_outro_produto(fonte, monkeypatch):
    async def outro(video):
        return False
    monkeypatch.setattr(asv, "_o_produto_confere", outro)
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:00"))) == asv.OUTRO_PRODUTO
    assert consultar("SELECT COUNT(*) FROM shopee_video_enviados")[0] == asv.OUTROS_PRODUTOS_POR_VOLTA and fonte["pressa"] == []


def test_o_produto_da_festa_que_passou_nao_vai_para_a_gaveta(fonte, monkeypatch):
    # Em 28/12/2026, a gaveta guardou uns potes de Natal: contando só um quinto do valor, eles vinham logo depois dos 3 melhores, que
    # ficam para o Rafael, e antes deles na ordem do amigo.
    import robo_shopee_video as robo
    monkeypatch.setattr(robo, "so_da_festa_que_passou", lambda produtos, agora=None, so_guardadas=False: {"1"})
    ordem = [video["id"] for video in rodar(asv.na_ordem_do_amigo(agora=_as("06:00", 28)))]
    assert ordem[-1] == "a" and set(ordem) == {"a", "b", "c", "d", "e"}
    foram = [rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:10", 28))) for _ in range(4)]
    assert foram == [asv.NA_GAVETA] * 3 + [asv.NENHUM_PARA_O_AMIGO]
    assert "a" not in [envio["video_id"] for envio in gaveta.ler()["prontos"]]


def test_a_gaveta_espera_a_ia_sem_pressa(fonte, monkeypatch):
    # De 27 a 31/12/2026, a pergunta à IA que esperava a cota do minuto passava dos 40 s da escolha, e a gaveta ficava sem vídeo na volta.
    import time
    import registro_processos as rp
    import robo_shopee_video as robo

    def devagar(produtos, agora=None, so_guardadas=False):
        time.sleep(0 if so_guardadas else 0.3)
        return set()
    monkeypatch.setattr(robo, "so_da_festa_que_passou", devagar)
    monkeypatch.setattr(asv, "ESPERA_DOS_BONUS", 0.05)
    assert rodar(asv.preparar_para_a_gaveta(BotDoGrupo(), 42, _as("06:10", 28))) == asv.NA_GAVETA
    anotados = [linha[2:4] for linha in rp.sequencia("shopee_video", asv.PROCESSO_DA_ESCOLHA, "2000-01-01 00:00:00")]
    assert anotados and not any(asv.SEM_A_IA_A_TEMPO in detalhe or resultado == asv.O_MAIS_NOVO for resultado, detalhe in anotados)


def test_o_video_da_festa_sai_da_gaveta_quando_ela_passa():
    with open("pronto.mp4", "wb") as arquivo:
        arquivo.write(b"editado")
    for video_id, epoca in (("natal", "Natal"), ("escola", "Volta às Aulas"), ("comum", "")):
        gaveta.guardar({"video_id": video_id, "item": video_id, "epoca": epoca}, "pronto.mp4", _as("06:00", 24))
    assert len(gaveta.os_que_servem(agora=_as("12:00", 24))) == 3
    assert [envio["video_id"] for envio in gaveta.os_que_servem(agora=_as("08:00", 26))] == ["escola", "comum"]
    assert len(gaveta.ler()["prontos"]) == 2


def test_o_anuncio_que_saiu_da_shopee_sai_da_gaveta(fonte):
    _guardar("x", "77", _as("06:00"))
    _guardar("y", "88", _as("06:10"))
    fonte["fora"] = ("77",)
    bot = BotDoGrupo()
    assert rodar(asv.entregar_da_gaveta(bot, AMIGO, _as("12:00"))) is True
    assert "do 88" in bot.envios[1]["conteudo"] and gaveta.ler()["prontos"] == []


# --- No grupo ---

def test_o_toque_do_amigo_com_a_gaveta_cheia(am, bm, monkeypatch):
    # A mensagem diz que já está pronto, o vídeo vai sem esperar o cadeado do envio e não entra na conta do tempo dos feitos na hora.
    _grupo(am, liberados={"7": {"nome": "Ana"}})
    _sem_atender_na_hora(am, monkeypatch)
    entregues = []

    async def mandar(bot, amigo, arquivo, passos, estilo="", botoes=None):
        entregues.append((amigo["id"], amigo["responder_a"], passos))

    async def a_venda(loja, item):
        return None                 # sem a resposta da API, o vídeo vai assim mesmo

    async def na_hora(*_a, **_k):
        raise AssertionError("havia um vídeo pronto")
    monkeypatch.setattr(am.assistente, "_mandar_ao_amigo", mandar)
    monkeypatch.setattr(am.assistente.api_shopee, "produto_a_venda", a_venda)
    monkeypatch.setattr(am.assistente, "preparar_para_o_amigo", na_hora)
    _guardar("a", "11", datetime.now(fuso_horario))
    espera = _pedir(am, _pessoa(7, "Ana", "ana_teste"))
    assert espera["texto"] == am.ESPERA_DO_PRONTO.format(mencao="@ana_teste") and "1</b> de 2" in am.texto_do_painel(am.ler())

    async def com_o_envio_ocupado():
        async with am.painel._envio:
            await am.atender_a_fila()
    rodar(com_o_envio_ocupado())
    assert entregues == [(7, espera["id"], "🎬 @ana_teste, a sua postagem do 11")]
    assert am.ler()["fila"] == [] and am.ler()["preparos"] == []
    # O Rafael não recebe da gaveta: o dele é escolhido entre os que mais pagam e ganha a 2ª versão do Claude.
    _guardar("b", "22", datetime.now(fuso_horario))
    assert "(1º da fila)" in _pedir(am, _pessoa(bm.ADMIN_ID, "Rafael", "rafa_teste"))["texto"]


def test_o_video_pronto_que_nao_sai_da_lugar_ao_feito_na_hora(am, monkeypatch):
    _grupo(am, liberados={"7": {"nome": "Ana"}})
    _sem_atender_na_hora(am, monkeypatch)

    async def caiu(*_a, **_k):
        raise RuntimeError("rede")

    async def na_hora(*_a, **_k):
        return am.assistente.MANDADO_AO_AMIGO
    monkeypatch.setattr(am.assistente, "entregar_da_gaveta", caiu)
    monkeypatch.setattr(am.assistente, "preparar_para_o_amigo", na_hora)
    _pedir(am, _pessoa(7, "Ana"))
    rodar(am.atender_a_fila())
    assert am.ler()["fila"] == [] and len(am.ler()["preparos"]) == 1


def test_a_tarefa_enche_a_gaveta_so_com_o_grupo_parado(am, monkeypatch):
    voltas = []

    async def preparar(bot, admin_id, agora=None, fonte="autorais"):
        voltas.append(fonte)
        return am.assistente.NA_GAVETA
    monkeypatch.setattr(am.assistente, "preparar_para_a_gaveta", preparar)
    cedo = _as("06:00")
    _grupo(am)                                                       # ninguém liberado
    assert rodar(am.encher_a_gaveta(cedo)) == ""
    _grupo(am, liberados={"7": {"nome": "Ana"}}, ligado=False)
    assert rodar(am.encher_a_gaveta(cedo)) == ""
    _grupo(am, liberados={"7": {"nome": "Ana"}}, fila=[{"chave": "x", "id": 7}])
    assert rodar(am.encher_a_gaveta(cedo)) == ""
    _grupo(am, liberados={"7": {"nome": "Ana"}})
    assert rodar(am.encher_a_gaveta(cedo + timedelta(hours=6))) == ""

    async def com_o_envio_ocupado():
        async with am.painel._envio:
            return await am.encher_a_gaveta(cedo)
    assert rodar(com_o_envio_ocupado()) == "" and voltas == []
    assert rodar(am.encher_a_gaveta(cedo)) == am.assistente.NA_GAVETA and voltas == [am.painel.ler_config()["fonte"]]
    assert gaveta.ler()["tentativas"] == 1

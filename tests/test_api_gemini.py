"""IA: modelo sem cota ou inexistente sai da cascata por um tempo, em vez de gastar chamada a cada pedido."""
import time
from types import SimpleNamespace

import pytest

import api_gemini as ia
from conftest import rodar

COTA_DO_DIA = "429 RESOURCE_EXHAUSTED. {'details': [{'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier'}]}"
COTA_DO_MINUTO = "429 RESOURCE_EXHAUSTED. Please retry in 41.3s. {'retryDelay': '41s'}"
NAO_EXISTE = "404 NOT_FOUND. models/gemini-x is not found"


@pytest.fixture
def gemini(monkeypatch):
    """Cascata de 3 modelos com respostas falsas: erro (texto) ou o texto devolvido."""
    monkeypatch.setattr(ia, "MODELOS_CASCATA_GEMINI", ["a", "b", "c"])
    monkeypatch.setattr(ia, "_fora_ate", {})
    estado = SimpleNamespace(respostas={}, chamadas=[], conteudos=[], configs=[])

    def generate_content(model, contents, config=None):
        estado.chamadas.append(model)
        estado.conteudos.append(contents)
        estado.configs.append(config)
        resposta = estado.respostas.get(model, "ok")
        if resposta.startswith(("429", "404", "500")):
            raise RuntimeError(resposta)
        return SimpleNamespace(text=resposta)

    monkeypatch.setattr(ia, "client_genai", SimpleNamespace(models=SimpleNamespace(generate_content=generate_content)))
    return estado


def test_modelo_sem_cota_fica_de_fora_nas_proximas(gemini):
    gemini.respostas = {"a": COTA_DO_DIA, "b": NAO_EXISTE, "c": "texto do c"}
    assert rodar(ia.gerar_texto_gemini("p")) == "texto do c"
    assert rodar(ia.gerar_texto_gemini("p")) == "texto do c"
    assert gemini.chamadas == ["a", "b", "c", "c"]


def test_pausa_do_modelo_sem_cota_vale_para_os_outros_robos(gemini, monkeypatch):
    # Cada rodada do robô da Shopee Vídeo é um processo novo: sem a pausa no banco, ela gastava
    # de novo uma chamada no modelo sem cota (70 pausas em 24 h em 29/10).
    import time

    import db
    gemini.respostas = {"a": COTA_DO_DIA}
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    monkeypatch.setattr(ia, "_fora_ate", {})  # o processo seguinte começa sem a memória do anterior
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert gemini.chamadas == ["a", "b", "b"]
    assert db.ler_config(ia.CHAVE_DA_PAUSA)["a"] > time.time() + 60
    # A pausa vencida não segura o modelo, e a próxima gravação a tira do banco.
    db.salvar_config(ia.CHAVE_DA_PAUSA, {"a": time.time() - 1, "c": "torta"})
    gemini.respostas = {"b": NAO_EXISTE}
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert gemini.chamadas[3:] == ["a"]
    gemini.respostas = {"a": COTA_DO_MINUTO}
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert sorted(db.ler_config(ia.CHAVE_DA_PAUSA)) == ["a"]
    # Sem o banco, vale a memória do próprio robô, como antes.
    monkeypatch.setattr(ia.db, "ler_config", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(ia, "_fora_ate", {"a": time.time() + 60})
    assert ia._modelos_da_vez() == ["b", "c"]


def test_texto_com_imagem_manda_a_imagem_antes_do_pedido(gemini):
    # A IA do feed comenta vendo a tela do vídeo (P70): a imagem vai junto com o pedido.
    assert rodar(ia.gerar_texto_gemini("comente", imagens=[(b"\xff\xd8jpeg", "image/jpeg")])) == "ok"
    imagem, pedido = gemini.conteudos[-1]
    assert pedido == "comente" and imagem.inline_data.mime_type == "image/jpeg"
    assert imagem.inline_data.data == b"\xff\xd8jpeg"
    rodar(ia.gerar_texto_gemini("só texto"))
    assert gemini.conteudos[-1] == "só texto"


def test_erro_comum_nao_tira_da_cascata(gemini):
    gemini.respostas = {"a": "500 INTERNAL", "b": "texto do b"}
    rodar(ia.gerar_texto_gemini("p"))
    rodar(ia.gerar_texto_gemini("p"))
    assert gemini.chamadas == ["a", "b", "a", "b"]


class _RelogioDaIA:
    """O time do api_gemini com o monotonic de mentira, em marcas dadas (o do asyncio continua o de verdade)."""
    def __init__(self, marcas):
        self.marcas = iter(marcas)

    def monotonic(self):
        return next(self.marcas)

    def __getattr__(self, nome):
        return getattr(time, nome)


def test_cada_pedido_aos_modelos_tem_limite_de_tempo(video_no_gemini):
    # 12/11: sem limite, o modelo com problema no Google segurava o pedido até o Google desistir (o
    # título de 2 rascunhos levou 21 min). Cada pedido leva o limite; passado ele, vale o próximo modelo.
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "ok"
    assert [config.http_options.timeout for config in video_no_gemini.configs] == [ia.LIMITE_DA_RESPOSTA_S * 1000] * 2


def test_modelo_que_falha_depois_de_muito_tempo_fica_de_fora_um_tempo(gemini, monkeypatch):
    # O erro do servidor que vem depois de minutos (ou o limite de tempo) tira o modelo da cascata por
    # ESPERA_MODELO_LENTO_S, para todos os robôs, como o sem cota; o erro rápido continua sem tirar.
    import db
    gemini.respostas = {"a": "500 INTERNAL", "b": "texto do b"}
    monkeypatch.setattr(ia, "time", _RelogioDaIA([0.0, 300.0, 300.0, 310.0]))
    assert rodar(ia.gerar_texto_gemini("p")) == "texto do b"
    monkeypatch.setattr(ia, "time", time)
    assert rodar(ia.gerar_texto_gemini("p")) == "texto do b"
    assert gemini.chamadas == ["a", "b", "b"]
    volta = db.ler_config(ia.CHAVE_DA_PAUSA)["a"]
    assert time.time() + ia.ESPERA_MODELO_LENTO_S - 60 < volta <= time.time() + ia.ESPERA_MODELO_LENTO_S
    assert ia.tempo_fora_pela_demora(ia.DEMORA_QUE_TIRA_DA_VEZ_S - 1) is None
    assert ia.tempo_fora_pela_demora(ia.LIMITE_DA_RESPOSTA_S) == (ia.ESPERA_MODELO_LENTO_S, "lento")


def test_todos_de_fora_tenta_todos_mesmo_assim(gemini):
    gemini.respostas = {m: COTA_DO_MINUTO for m in "abc"}
    assert rodar(ia.gerar_texto_gemini("p")) is None
    gemini.respostas = {"a": COTA_DO_MINUTO, "b": "voltou", "c": COTA_DO_MINUTO}
    assert rodar(ia.gerar_texto_gemini("p")) == "voltou"
    assert gemini.chamadas == ["a", "b", "c", "a", "b"]


def test_prazos_de_cada_erro():
    segundos, motivo = ia.tempo_fora(COTA_DO_MINUTO)
    assert motivo == "cota do minuto" and 41 < segundos < 60
    segundos, motivo = ia.tempo_fora(COTA_DO_DIA)
    assert motivo == "cota do dia" and 0 < segundos <= 24 * 3600 + 300
    assert ia.tempo_fora(NAO_EXISTE)[0] == ia.ESPERA_MODELO_INEXISTENTE_S
    assert ia.tempo_fora("429 quota exceeded")[0] == ia.ESPERA_COTA_S
    assert ia.tempo_fora("500 INTERNAL") is None


def test_relatorio_dos_modelos_mostra_a_cascata_e_os_novos_so_com_nomes(monkeypatch):
    # O modelos_ia.yml mantém a cascata atualizada: o modelo que a chave não enxerga e o
    # modelo novo da chave que a cascata ainda não usa aparecem, com o motivo fixo do teste.
    monkeypatch.setattr(ia, "MODELOS_CASCATA_GEMINI", ["gemini-a", "gemini-velho"])
    monkeypatch.setattr(ia, "DESCONTINUADOS", ("gemini-saiu", "gemini-sumiu"))
    respostas = {"gemini-a": "responde", "gemini-velho": "modelo não encontrado", "gemini-novo": "responde",
                 "gemini-saiu": "responde"}
    linhas = ia.relatorio_dos_modelos(["gemini-a", "gemini-novo", "gemini-saiu"], testar=respostas.get)
    # O descontinuado que a chave ainda enxerga fica à parte, para não voltar à cascata como novo (P36).
    assert linhas == ["== Cascata (na ordem)", "gemini-a: na chave, responde",
                      "gemini-velho: fora da chave, modelo não encontrado",
                      "== Modelos de texto da chave fora da cascata", "gemini-novo: na chave, responde",
                      "== Descontinuados pelo Google que a chave ainda enxerga (não voltam)", "gemini-saiu"]


def test_modelos_da_chave_so_os_de_texto(monkeypatch):
    modelos = [SimpleNamespace(name=f"models/{nome}", supported_actions=acoes) for nome, acoes in (
        ("gemini-z-flash", ["generateContent"]), ("gemini-z-flash-image", ["generateContent"]),
        ("gemini-z-tts", ["generateContent"]), ("text-embedding-9", ["embedContent"]), ("gemini-a-pro", None),
        ("gemini-omni-9-flash", ["generateContent"]))]
    monkeypatch.setattr(ia, "client_genai", SimpleNamespace(models=SimpleNamespace(list=lambda: modelos)))
    assert ia.modelos_da_chave() == ["gemini-z-flash"]


def test_teste_do_modelo_diz_o_motivo_fixo(gemini):
    gemini.respostas.update(b=COTA_DO_DIA, c=NAO_EXISTE)
    assert [ia.testar_modelo(m) for m in "abc"] == ["responde", "cota do dia", "modelo não encontrado"]


def test_um_modelo_sem_resposta_nao_segura_o_teste_dos_outros(monkeypatch):
    # Em 28/12/2026, um pedido preso levou os 8 minutos do modelos_ia.yml, e o log saiu vazio: cada modelo tem o seu limite,
    # e eles vão uns ao lado dos outros.
    import threading
    juntos, limites = threading.Barrier(2, timeout=5), {}

    def gerar(model, contents, config):
        limites[model] = config.http_options.timeout
        if model in ("a", "b"):
            juntos.wait()   # só passa com os dois pedidos no ar ao mesmo tempo
        if model == "b":
            raise TimeoutError("The read operation timed out")
        return SimpleNamespace(text="ok")
    monkeypatch.setattr(ia, "client_genai", SimpleNamespace(models=SimpleNamespace(generate_content=gerar)))
    assert ia.testar_todos(["a", "b", "c"]) == {"a": "responde", "b": "erro TimeoutError", "c": "responde"}
    assert set(limites.values()) == {ia.LIMITE_DO_TESTE_S * 1000} and ia.LIMITE_DO_TESTE_S < 60


def test_cascata_sem_repetidos_e_so_modelos_de_texto():
    # A cascata é atualizada à mão pelo resultado do modelos_ia.yml: um nome repetido gastaria
    # duas chamadas na mesma cota, e um modelo de imagem ou voz nunca devolve o texto pedido.
    assert len(set(ia.MODELOS_CASCATA_GEMINI)) == len(ia.MODELOS_CASCATA_GEMINI)
    assert all(m.startswith("gemini") and not any(p in m for p in ia.FORA_DOS_ROBOS) for m in ia.MODELOS_CASCATA_GEMINI)


def test_descontinuado_nao_fica_na_cascata():
    # Escolha do Rafael (P36): todo modelo que o Google descontinuou sai da cascata, mesmo que
    # ainda responda redirecionado para o modelo novo.
    assert not set(ia.DESCONTINUADOS) & set(ia.MODELOS_CASCATA_GEMINI)
    assert {"gemini-3.7-flash", "gemini-3.5-flash", "gemini-3.1-flash-lite-preview"} <= set(ia.DESCONTINUADOS)
    # Página de descontinuação do Google, 09/11/2026: o 2.5 Flash vai para o 3.5 Flash-Lite e o
    # 2.5 Pro para o 3.8 Flash em 01/12/2026; o 2.5 Flash-Lite segue sem data.
    assert {"gemini-2.5-flash", "gemini-2.5-pro"} <= set(ia.DESCONTINUADOS)
    assert "gemini-2.5-flash-lite" in ia.MODELOS_CASCATA_GEMINI
    # Notas de versão do Google, 01/12/2026 (a rotina de 14/12): o 4 Argon foi descontinuado e vai para
    # o 4 Carbon, e a chave já o dá como "não encontrado".
    assert "gemini-4-argon" in ia.DESCONTINUADOS
    # Página de descontinuação do Google, na rotina de 21/12/2026: o 3.1 Flash-Lite foi descontinuado, com o fim
    # em 07/05/2027, e vai para o 3.5 Flash-Lite, que segue na cascata.
    assert "gemini-3.1-flash-lite" in ia.DESCONTINUADOS
    assert "gemini-3.5-flash-lite" in ia.MODELOS_CASCATA_GEMINI


def test_gemini_helium_primeiro_na_cascata_e_o_4_helium_fora():
    # Notas de versão e página de preços do Google, na rotina de 21/12/2026: o Gemini Helium (gemini-helium),
    # sucessor do 4 Hydrogen desde 18/12, tem cota grátis e o mesmo preço dele e responde na chave. O
    # gemini-4-helium, que a chave também mostra, não está em nenhuma página do Google (nem modelo, nem preço)
    # e fica de fora.
    assert ia.MODELOS_CASCATA_GEMINI[:2] == ["gemini-helium", "gemini-4-hydrogen"]
    assert "gemini-4-helium" not in ia.MODELOS_CASCATA_GEMINI


def test_gemini_4_hydrogen_na_cascata_e_o_carbon_fora():
    # Páginas de modelos e de preços do Google, 16/11/2026: o Gemini 4 Hydrogen (a geração nova do
    # 3.8 Flash) tem cota grátis e responde na chave; o 4 Carbon não tem cota grátis (a chave só
    # devolve "cota do dia") e fica de fora, como modelo pago, até o Rafael pedir.
    assert "gemini-4-hydrogen" in ia.MODELOS_CASCATA_GEMINI
    assert ia.MODELOS_CASCATA_GEMINI.index("gemini-4-hydrogen") < ia.MODELOS_CASCATA_GEMINI.index("gemini-3.8-flash")
    assert "gemini-4-carbon" not in ia.MODELOS_CASCATA_GEMINI


BLOQUEADO = "block_reason=<BlockedReason.PROHIBITED_CONTENT: 'PROHIBITED_CONTENT'>"


@pytest.fixture
def video_no_gemini(monkeypatch):
    """A análise de vídeo com o Google de mentira: o upload sai pronto e cada modelo responde a resposta dada."""
    monkeypatch.setattr(ia, "MODELOS_CASCATA_GEMINI", ["a", "b", "c"])
    monkeypatch.setattr(ia, "_fora_ate", {})
    monkeypatch.setattr(ia, "ULTIMO_ERRO_IA", None)
    estado = SimpleNamespace(respostas={}, conteudos=[], configs=[])
    arquivo = SimpleNamespace(name="files/1", state=SimpleNamespace(name="ACTIVE"))

    def generate_content(model, contents, config=None):
        estado.conteudos.append(contents)
        estado.configs.append(config)
        resposta = estado.respostas.get(model, "ok")
        if resposta.startswith(("429", "404", "500")):
            raise RuntimeError(resposta)
        if resposta == "bloqueado":
            return SimpleNamespace(text=None, prompt_feedback=BLOQUEADO, candidates=[])
        if resposta == "bloqueado com categoria":
            avaliacoes = [SimpleNamespace(category=SimpleNamespace(name="HARM_CATEGORY_SEXUALLY_EXPLICIT"),
                                          probability=SimpleNamespace(name="MEDIUM"), blocked=False),
                          SimpleNamespace(category="HarmCategory.HARM_CATEGORY_HATE_SPEECH",
                                          probability="HarmProbability.NEGLIGIBLE", blocked=False)]
            return SimpleNamespace(text=None, prompt_feedback=BLOQUEADO, candidates=[
                SimpleNamespace(finish_reason="STOP", safety_ratings=avaliacoes)])
        if resposta == "vazio":
            return SimpleNamespace(text=None, prompt_feedback=None,
                                   candidates=[SimpleNamespace(finish_reason="RECITATION", safety_ratings=None)])
        return SimpleNamespace(text=resposta)

    monkeypatch.setattr(ia, "client_genai", SimpleNamespace(
        models=SimpleNamespace(generate_content=generate_content),
        files=SimpleNamespace(upload=lambda file: arquivo, get=lambda name: arquivo, delete=lambda name: None)))
    return estado


def _niveis(caplog, trecho):
    return [registro.levelname for registro in caplog.records if trecho in registro.getMessage()]


def test_conteudo_recusado_e_aviso_nao_erro(video_no_gemini, caplog):
    # Um sem cota e os outros recusando o conteúdo: quem pediu põe o vídeo de lado.
    video_no_gemini.respostas = {"a": COTA_DO_DIA, "b": "bloqueado", "c": "bloqueado"}
    with caplog.at_level("WARNING", logger="API_Gemini"):
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert _niveis(caplog, "recusou o pedido pelo conteúdo") == ["WARNING"]
    assert not _niveis(caplog, "Falha crítica")
    assert ia.codigos_do_google(ia.ULTIMO_ERRO_IA) == {"PROHIBITED_CONTENT"}


def test_recusa_do_conteudo_com_outros_erros_tambem_e_aviso(video_no_gemini, caplog):
    # Checkup de 25/10: com a recusa num modelo e erro passageiro ou resposta vazia por outro
    # motivo nos outros, o robô já põe o vídeo de lado; o log continuava erro.
    video_no_gemini.respostas = {"a": "bloqueado", "b": "500 INTERNAL", "c": "vazio"}
    with caplog.at_level("WARNING", logger="API_Gemini"):
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert _niveis(caplog, "recusou o pedido pelo conteúdo") == ["WARNING"]
    assert not _niveis(caplog, "Falha crítica")


def test_falha_sem_recusa_do_conteudo_continua_erro(video_no_gemini, caplog):
    video_no_gemini.respostas = {"a": "500 INTERNAL", "b": "vazio", "c": COTA_DO_MINUTO}
    with caplog.at_level("WARNING", logger="API_Gemini"):
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert _niveis(caplog, "Falha crítica") == ["ERROR"]
    assert not _niveis(caplog, "recusou o pedido pelo conteúdo")
    video_no_gemini.respostas = {"a": "bloqueado", "b": "texto do b"}
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto do b"


def test_recusa_guarda_o_que_o_google_disse_para_o_aviso(video_no_gemini):
    # Escolha do Rafael (P29): o aviso diz o código e as categorias marcadas (nível médio ou
    # alto); o Google não dá o motivo detalhado.
    video_no_gemini.respostas = {"a": "bloqueado com categoria", "b": "bloqueado", "c": COTA_DO_DIA}
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert ia.ULTIMA_RECUSA == {"codigos": ["PROHIBITED_CONTENT"],
                                "categorias": [("HARM_CATEGORY_SEXUALLY_EXPLICIT", "MEDIUM")]}
    video_no_gemini.respostas = {"a": "texto"}
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto" and ia.ULTIMA_RECUSA is None


def test_video_com_fotos_rotuladas_manda_cada_rotulo_antes_da_foto(video_no_gemini):
    # Os produtos a mais (P59): a IA confere de uma vez várias fotos de anúncio com o vídeo,
    # e cada foto vai logo depois do número e do nome dela.
    imagens = [(b"\xff\xd8um", "image/jpeg", "Anúncio 1: Garrafa"), (b"\xff\xd8dois", "image/jpeg"),
               (b"\xff\xd8tres", "image/jpeg", "Anúncio 3: Caneca")]
    assert rodar(ia.analisar_video_gemini("v.mp4", "compare", imagens=imagens)) == "ok"
    video, rotulo_1, foto_1, foto_2, rotulo_3, foto_3, pedido = video_no_gemini.conteudos[-1]
    assert video.name == "files/1" and pedido == "compare"
    assert (rotulo_1, rotulo_3) == ("Anúncio 1: Garrafa", "Anúncio 3: Caneca")
    assert [foto.inline_data.data for foto in (foto_1, foto_2, foto_3)] == [b"\xff\xd8um", b"\xff\xd8dois", b"\xff\xd8tres"]


def test_analise_do_video_mede_o_envio_o_processamento_e_a_resposta(video_no_gemini, monkeypatch):
    # 10/11: o título de um rascunho levou 15 min, e não se sabia se foi o envio, o processamento
    # no Google ou a resposta dos modelos. TEMPOS_DA_IA soma o tempo de cada parte (e quantas
    # análises e quantos modelos foram pedidos) desde o último zerar_tempos_da_ia().
    video_no_gemini.respostas = {"a": "500 instável", "b": "ok"}
    marcas = iter([0.0, 30.0, 30.0, 630.0, 630.0, 640.0, 640.0, 700.0])

    class Relogio:
        """O time do api_gemini, com o monotonic de mentira (o do asyncio continua o de verdade)."""
        def monotonic(self):
            return next(marcas)

        def __getattr__(self, nome):
            return getattr(time, nome)
    monkeypatch.setattr(ia, "time", Relogio())
    ia.zerar_tempos_da_ia()
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "ok"
    assert ia.TEMPOS_DA_IA == {"analises": 1, "envio": 30.0, "processamento": 600.0, "resposta": 70.0, "modelos": 2}
    # 12/11: os 21 min de 2 títulos não diziam qual modelo segurou o pedido. O mais demorado fica anotado.
    assert ia.MAIS_LENTO == {"modelo": "b", "segundos": 60.0, "resultado": "respondeu"}
    ia.zerar_tempos_da_ia()
    assert ia.TEMPOS_DA_IA == {"analises": 0, "envio": 0.0, "processamento": 0.0, "resposta": 0.0, "modelos": 0}
    assert ia.MAIS_LENTO is None
    # O que falha devagar também conta, com o tipo do erro, e sai da cascata por um tempo.
    video_no_gemini.respostas = {"a": "500 instável", "b": "ok"}
    marcas = iter([0.0, 1.0, 1.0, 2.0, 2.0, 302.0, 302.0, 312.0])
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "ok"
    assert ia.MAIS_LENTO == {"modelo": "a", "segundos": 300.0, "resultado": "erro RuntimeError"}
    assert ia._modelos_da_vez() == ["b", "c"]


def test_a_cota_sem_prazo_diz_as_pistas_do_erro(monkeypatch):
    # Em 17/12/2026, os 13 modelos da chave deram só "cota": o teste passa a dizer se é o crédito pago que acabou
    # (que só volta pelo faturamento) ou a cota do plano grátis (que vira sozinha), em palavras fixas.
    erros = {"gemini-a": "429 RESOURCE_EXHAUSTED. Your prepayment credits are depleted. Check billing.",
             "gemini-b": "429 RESOURCE_EXHAUSTED. Quota exceeded for quota metric FreeTier of the project",
             "gemini-c": "429 RESOURCE_EXHAUSTED.",
             "gemini-d": "429 RESOURCE_EXHAUSTED. GenerateRequestsPerDayPerProjectPerModel-FreeTier"}

    def gerar(model, contents):
        raise RuntimeError(erros[model])
    monkeypatch.setattr(ia, "client_genai", SimpleNamespace(models=SimpleNamespace(generate_content=gerar)))
    assert ia.testar_modelo("gemini-a") == "cota (sem crédito pré-pago, sem crédito, faturamento)"
    assert ia.testar_modelo("gemini-b") == "cota (plano grátis, do projeto)"
    assert ia.testar_modelo("gemini-c") == "cota"
    assert ia.testar_modelo("gemini-d") == "cota do dia"


# --- As duas chaves (P415 2): a grátis primeiro, a paga só quando a grátis não responde ---

SEM_CREDITO_PRE_PAGO = "429 RESOURCE_EXHAUSTED. Your prepayment credits are depleted. Check billing."


def _cliente(respostas, chamadas, nome):
    """Um cliente do Google de mentira: cada modelo devolve a resposta dada (erro quando começa com o código)."""
    arquivo = SimpleNamespace(name=f"files/{nome}", state=SimpleNamespace(name="ACTIVE"))
    enviados, apagados = [], []

    def generate_content(model, contents, config=None):
        chamadas.append((nome, model))
        resposta = respostas.get(model, f"texto da {nome}")
        if resposta.startswith(("429", "404", "500")):
            raise RuntimeError(resposta)
        return SimpleNamespace(text=resposta)

    def upload(file):
        enviados.append(file)
        return arquivo

    cliente = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content),
                              files=SimpleNamespace(upload=upload, get=lambda name: arquivo,
                                                    delete=lambda name: apagados.append(name)))
    cliente.enviados, cliente.apagados = enviados, apagados
    return cliente


@pytest.fixture
def duas_chaves(monkeypatch):
    """A cascata de 3 modelos nas duas chaves: a grátis guardada pelo bot e a paga do .env."""
    monkeypatch.setattr(ia, "MODELOS_CASCATA_GEMINI", ["a", "b", "c"])
    estado = SimpleNamespace(gratis={}, paga={}, chamadas=[])
    estado.cliente_gratis = _cliente(estado.gratis, estado.chamadas, "gratis")
    estado.cliente_paga = _cliente(estado.paga, estado.chamadas, "paga")
    monkeypatch.setattr(ia, "_novo_cliente", lambda chave: estado.cliente_gratis)
    monkeypatch.setattr(ia, "client_genai", estado.cliente_paga)
    ia.guardar_chave_gratis("chave-gratis-de-teste")
    return estado


def test_a_gratis_vem_primeiro_e_a_paga_so_quando_nenhum_modelo_da_gratis_responde(duas_chaves):
    assert rodar(ia.gerar_texto_gemini("p")) == "texto da gratis"
    assert duas_chaves.chamadas == [("gratis", "a")]
    # A grátis no limite do dia em todos os modelos: a paga responde, e os da grátis ficam de fora até a virada.
    duas_chaves.gratis.update({m: COTA_DO_DIA for m in "abc"})
    duas_chaves.chamadas.clear()
    assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga"
    assert duas_chaves.chamadas == [("gratis", "a"), ("gratis", "b"), ("gratis", "c"), ("paga", "a")]
    duas_chaves.chamadas.clear()
    assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga" and duas_chaves.chamadas == [("paga", "a")]
    assert ia.uso_do_dia() == {ia.GRATIS: 1, ia.PAGA: 2}
    # A pausa de um modelo na grátis não vale para a paga (cada chave tem a cota dela).
    assert sorted(db_pausas()) == ["gratis/a", "gratis/b", "gratis/c"]


def _de_quem():
    import db
    (do_dia,) = db.ler_config(ia.CHAVE_DO_USO, {}).values()
    return do_dia[ia.QUEM]


def test_a_conta_diz_quem_pediu_a_ia_pelo_caminho_de_verdade_de_cada_pedido(duas_chaves):
    # Em 26/12/2026, a cota grátis do dia acabou às 11h26, e nenhum número dizia em quê ela foi gasta.
    import assistente_shopee_video
    import interacoes_shopee_video
    import separacao_shopee_video
    rodar(assistente_shopee_video.nomes_no_video(["Garrafa de vidro com tampa"]))   # pede direto
    rodar(interacoes_shopee_video.gerar_resposta("Que lindo!"))                     # pede pela _pedir
    separacao_shopee_video.porque_nao_separar("v.mp4")                              # o vídeo, analisado noutra thread
    separacao_shopee_video.porque_nao_separar("v.mp4")
    rodar(ia.gerar_texto_gemini("p"))                                               # daqui, que não é dos robôs
    de_quem = _de_quem()
    assert de_quem["assistente_shopee_video.nomes_no_video"] == 1
    assert de_quem["interacoes_shopee_video.gerar_resposta"] == 1
    assert de_quem["separacao_shopee_video.porque_nao_separar"] == 2
    assert de_quem[ia.DE_FORA] == 1 and sum(de_quem.values()) == ia.uso_do_dia()[ia.GRATIS] == 5


def test_quem_so_repassa_o_pedido_existe_no_codigo_e_nunca_fica_sem_nome(monkeypatch):
    import re
    from pathlib import Path
    codigo = "\n".join(p.read_text(encoding="utf-8") for p in Path(ia.PASTA_DOS_ROBOS).glob("*.py"))
    assert all(re.search(rf"def {nome}\(", codigo) for nome in ia.SO_REPASSAM)
    # Só gente que repassa no caminho: vale o nome da primeira, em vez de "outros".
    import edicao_video
    visto = []

    async def anotar(prompt, imagens=None):
        visto.append(ia._quem_pediu())
        return ""
    monkeypatch.setattr(ia, "gerar_texto_gemini", anotar)
    edicao_video._resposta_das_fotos("p", None)
    assert visto == ["edicao_video._resposta_das_fotos"]


def db_pausas():
    import db
    return db.ler_config(ia.CHAVE_DA_PAUSA, {})


def test_a_paga_sem_credito_fica_de_fora_e_os_robos_usam_a_reserva(duas_chaves):
    # "Se tiver crédito, ok, aí usa, senão aí não usa": sem o crédito pré-pago, a paga não é tentada de novo a cada
    # pedido (nem um modelo depois do outro), e a IA volta sozinha quando a pausa passa ou a grátis renova.
    duas_chaves.gratis.update({m: COTA_DO_DIA for m in "abc"})
    duas_chaves.paga.update({m: SEM_CREDITO_PRE_PAGO for m in "abc"})
    assert rodar(ia.gerar_texto_gemini("p")) is None
    assert [c for c in duas_chaves.chamadas if c[0] == "paga"] == [("paga", "a")]
    assert db_pausas()[f"{ia.SEM_CREDITO}:paga"] > time.time() + ia.ESPERA_SEM_CREDITO_S - 60
    duas_chaves.chamadas.clear()
    assert rodar(ia.gerar_texto_gemini("p")) is None
    assert all(chave == "gratis" for chave, _ in duas_chaves.chamadas)


def test_sem_a_gratis_e_sem_credito_nenhuma_chamada_ate_a_pausa_passar(gemini):
    # Hoje (só a chave do .env, sem crédito), cada pedido gastava uma chamada em cada um dos modelos.
    gemini.respostas = {m: SEM_CREDITO_PRE_PAGO for m in "abc"}
    assert rodar(ia.gerar_texto_gemini("p")) is None and gemini.chamadas == ["a"]
    assert rodar(ia.gerar_texto_gemini("p")) is None and gemini.chamadas == ["a"]
    ia._fora_ate.clear()
    import db
    db.salvar_config(ia.CHAVE_DA_PAUSA, {})
    gemini.respostas = {}
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"


def test_o_credito_zerado_e_a_cota_do_modelo_sao_coisas_diferentes():
    assert ia.sem_credito(SEM_CREDITO_PRE_PAGO)
    assert ia.sem_credito("402 Payment Required")
    assert not ia.sem_credito(COTA_DO_DIA) and not ia.sem_credito(COTA_DO_MINUTO)
    assert not ia.sem_credito("429 RESOURCE_EXHAUSTED. Quota exceeded for quota metric FreeTier. Check billing.")
    assert not ia.sem_credito("429 RESOURCE_EXHAUSTED.") and not ia.sem_credito(NAO_EXISTE)


def test_o_video_sobe_em_cada_chave_e_a_paga_so_depois_da_gratis(duas_chaves):
    duas_chaves.gratis.update({m: COTA_DO_DIA for m in "abc"})
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto da paga"
    assert duas_chaves.cliente_gratis.enviados == ["v.mp4"] and duas_chaves.cliente_paga.enviados == ["v.mp4"]
    assert duas_chaves.cliente_gratis.apagados == ["files/gratis"] and duas_chaves.cliente_paga.apagados == ["files/paga"]
    assert ia.TEMPOS_DA_IA["analises"] >= 1 and ia.uso_do_dia()[ia.PAGA] == 1


def test_a_recusa_pelo_conteudo_na_gratis_nao_gasta_a_paga(duas_chaves, monkeypatch):
    def recusar(model, contents, config=None):
        duas_chaves.chamadas.append(("gratis", model))
        return SimpleNamespace(text=None, prompt_feedback=BLOQUEADO, candidates=[])
    monkeypatch.setattr(duas_chaves.cliente_gratis.models, "generate_content", recusar)
    monkeypatch.setattr(ia, "ULTIMO_ERRO_IA", None)
    assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert duas_chaves.cliente_paga.enviados == [] and ia.ULTIMA_RECUSA["codigos"] == ["PROHIBITED_CONTENT"]


def test_o_relatorio_da_gratis_diz_so_a_data_e_os_motivos(duas_chaves):
    linhas = ia.relatorio_da_gratis(lambda modelo, chave: f"{chave}: responde")
    assert linhas[0].startswith("== Chave grátis") and "guardada em" in linhas[0]
    assert linhas[1:] == ["a: gratis: responde", "b: gratis: responde", "c: gratis: responde"]
    assert "chave-gratis-de-teste" not in "".join(linhas)
    ia.tirar_chave_gratis()
    assert ia.relatorio_da_gratis()[1] == "nenhuma guardada pelo bot"


# --- O trabalho de fundo, que pode esperar ---

def test_as_amostras_so_vao_a_chave_reserva_e_a_principal_fica_para_os_videos(duas_chaves, caplog):
    # Em 27/12/2026, as amostras do Claude gastaram, das 5h às 6h, o limite do dia do melhor modelo na chave principal.
    with ia.de_fundo(so_na=ia.PAGA) as conta:
        assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga" and rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto da paga"
        assert duas_chaves.chamadas == [("paga", "a"), ("paga", "a")] and duas_chaves.cliente_gratis.enviados == []
        # Com a reserva no limite do dia, ela não vai à principal, nem insiste nos modelos em pausa.
        duas_chaves.paga.update({m: COTA_DO_DIA for m in "abc"})
        duas_chaves.chamadas.clear()
        assert rodar(ia.gerar_texto_gemini("p")) is None and duas_chaves.chamadas == [("paga", "a"), ("paga", "b"), ("paga", "c")]
        assert rodar(ia.gerar_texto_gemini("p")) is None and rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
        assert len(duas_chaves.chamadas) == 3 and duas_chaves.cliente_paga.enviados == ["v.mp4"]
    assert (conta.respondidos, conta.sem_resposta) == (2, 3) and ia.ULTIMO_ERRO_IA == ia.SEM_COTA_NO_FUNDO
    assert "ERROR" not in _niveis(caplog, "[IA]")          # é o combinado, e não uma falha
    # Fora do bloco, a principal responde, como sempre.
    assert rodar(ia.gerar_texto_gemini("p")) == "texto da gratis"


def test_o_trabalho_de_fundo_usa_as_duas_chaves_quando_nao_escolhe_uma(duas_chaves):
    duas_chaves.gratis.update({m: COTA_DO_DIA for m in "abc"})
    with ia.de_fundo() as conta:
        assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga"
        duas_chaves.paga.update({m: COTA_DO_DIA for m in "abc"})
        assert rodar(ia.gerar_texto_gemini("p")) is None
    assert (conta.respondidos, conta.sem_resposta) == (1, 1)


@pytest.mark.parametrize("so_na", [None, ia.GRATIS])
def test_na_cota_do_minuto_o_trabalho_de_fundo_espera_ela_voltar(duas_chaves, monkeypatch, so_na):
    esperas = []

    def passa_o_tempo(segundos):
        esperas.append(segundos)
        monkeypatch.setattr(ia, "_fora_ate", {})
        ia.db.salvar_config(ia.CHAVE_DA_PAUSA, {})
        if len(esperas) in (1, 3):
            duas_chaves.gratis.clear()

    async def dorme(segundos):
        passa_o_tempo(segundos)

    def no_limite():
        duas_chaves.gratis.update({m: COTA_DO_MINUTO for m in "abc"})
        duas_chaves.paga.update({m: COTA_DO_DIA for m in "abc"})

    with ia.de_fundo(so_na=so_na) as conta:
        monkeypatch.setattr(ia.asyncio, "sleep", dorme)
        monkeypatch.setattr(ia.time, "sleep", passa_o_tempo)
        no_limite()
        assert rodar(ia.gerar_texto_gemini("p")) == "texto da gratis" and len(esperas) == 1
        no_limite()
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto da gratis" and len(esperas) == 3
        # A que não volta não prende o trabalho para sempre.
        no_limite()
        assert rodar(ia.gerar_texto_gemini("p")) is None and len(esperas) == 3 + ia.VOLTAS_DO_FUNDO - 1
    assert all(40 <= segundos <= ia.ESPERA_DO_FUNDO_S for segundos in esperas) and conta.sem_resposta == 1
    # Fora do bloco, ninguém espera: a outra chave ou o texto de reserva responde na hora.
    no_limite()
    assert rodar(ia.gerar_texto_gemini("p")) is None and len(esperas) == 3 + ia.VOLTAS_DO_FUNDO - 1


def test_a_conferencia_do_produto_vai_aos_modelos_bons_das_duas_chaves_antes_dos_leves(duas_chaves, monkeypatch):
    # Em 01/01/2027, à tarde, com a cota dos bons acabada na principal, os leves dela responderam à conferência do produto, e 7 vídeos de
    # outro produto em 29 passaram, com a cota dos bons da reserva inteira sem uso.
    monkeypatch.setattr(ia, "LEVES", frozenset({"c"}))
    duas_chaves.gratis.update({m: COTA_DO_DIA for m in "ab"})
    assert rodar(ia.gerar_texto_gemini("p")) == "texto da gratis" and duas_chaves.chamadas[-1] == ("gratis", "c")
    duas_chaves.chamadas.clear()
    with ia.com_os_melhores() as conta:
        assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga" and rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto da paga"
        assert duas_chaves.chamadas == [("paga", "a"), ("paga", "a")]
        # Com os bons das duas no limite do dia, o leve da principal responde, como antes.
        duas_chaves.paga.update({m: COTA_DO_DIA for m in "ab"})
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "texto da gratis"
        assert duas_chaves.chamadas[2:] == [("paga", "a"), ("paga", "b"), ("gratis", "c")]
    assert conta.modelos == ["a", "a", "c"]
    # As amostras só querem os bons: sem nenhum, ficam sem resposta.
    duas_chaves.chamadas.clear()
    with ia.com_os_melhores(so_eles=True) as conta:
        assert rodar(ia.gerar_texto_gemini("p")) is None and rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert (conta.modelos, duas_chaves.chamadas) == ([], [])
    # Com tudo de fora nas duas, a vez de sempre: a última chave tenta todos.
    duas_chaves.gratis.update(c=COTA_DO_DIA)
    duas_chaves.paga.update(c=COTA_DO_DIA)
    with ia.com_os_melhores():
        assert rodar(ia.gerar_texto_gemini("p")) is None and len(duas_chaves.chamadas) == 2
        assert rodar(ia.gerar_texto_gemini("p")) is None
    assert duas_chaves.chamadas[2:] == [("paga", "a"), ("paga", "b"), ("paga", "c")]


def test_os_leves_sao_os_do_fim_da_cascata():
    # Os que sobram no fim do dia ficam juntos no fim da cascata, e sempre há um bom na frente deles.
    leves = [modelo in ia.LEVES for modelo in ia.MODELOS_CASCATA_GEMINI]
    assert leves == sorted(leves) and 0 < sum(leves) < len(leves)


def test_com_uma_chave_so_o_trabalho_de_fundo_segue_nela(duas_chaves):
    ia.tirar_chave_gratis()
    for so_na in (None, ia.GRATIS, ia.PAGA):
        with ia.de_fundo(so_na=so_na) as conta:
            assert rodar(ia.gerar_texto_gemini("p")) == "texto da paga"
        assert (conta.respondidos, conta.sem_resposta) == (1, 0)


def test_as_amostras_do_claude_dizem_a_conta_e_nao_vao_a_principal(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path
    raiz = Path(ia.__file__).parent
    programa = """
import asyncio
from types import SimpleNamespace as N
import api_gemini as ia
def cliente(cota, nome):
    def responder(model, contents, config=None):
        if cota: raise RuntimeError("429 RESOURCE_EXHAUSTED PerDay")
        return N(text="texto da " + nome)
    return N(models=N(generate_content=responder))
ia._novo_cliente, ia.client_genai = lambda chave: cliente(False, "principal"), cliente(True, "reserva")
ia.guardar_chave_gratis("chave-de-teste")
async def pedir():
    return await asyncio.gather(ia.gerar_texto_gemini("p"), ia.gerar_texto_gemini("p"))
print("respostas:", asyncio.run(pedir()))
"""

    def rodar_a_tarefa(**ambiente):
        feito = subprocess.run([sys.executable, "-c", programa], cwd=tmp_path, capture_output=True, text=True, timeout=120,
                               env={**os.environ, "PYTHONPATH": str(raiz), "GEMINI_KEY": "x", **ambiente})
        assert feito.returncode == 0, feito.stderr[-600:]
        return feito.stdout
    das_amostras = rodar_a_tarefa(IA_SO_NA_RESERVA="1")
    assert "respostas: [None, None]" in das_amostras
    assert "IA, só na chave reserva: 0 pedido(s) respondido(s) e 2 sem resposta" in das_amostras
    dos_robos = rodar_a_tarefa()
    assert "respostas: ['texto da principal', 'texto da principal']" in dos_robos and "só na chave reserva" not in dos_robos
    # As amostras do video_ia.yml pedem isso; as do Flow, que gastam os créditos dele, não.
    fluxo = (raiz / ".github" / "workflows" / "video_ia.yml").read_text(encoding="utf-8")
    assert 'case "$ACAO" in *-amostra|*-amostras|*-sonda|fotos-dos-anuncios) export IA_SO_NA_RESERVA=1 ;; esac' in fluxo


# --- A pressa do vídeo pedido na hora (P447 1) ---

@pytest.fixture
def com_pressa(monkeypatch):
    monkeypatch.setattr(ia, "_lentos_com_pressa", {})


def test_com_pressa_cada_modelo_tem_menos_tempo_e_nunca_alem_do_prazo(video_no_gemini, com_pressa):
    # 22/12: a mesma edição levou de 15 s a 9 min, com um modelo lento segurando cada pergunta por até 4 min.
    with ia.com_pressa() as pressa:
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "ok"
        pressa.prazo = 20.5
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    limites = [config.http_options.timeout / 1000 for config in video_no_gemini.configs]
    assert limites[:2] == [ia.LIMITE_COM_PRESSA_S] * 2 and 19 < limites[2] <= 20.5
    assert limites[3] == ia.LIMITE_DA_RESPOSTA_S
    assert pressa.pedidos == 3 and pressa.resumo().startswith("3 pedido(s) à IA, 0 s somados")


def test_passado_o_prazo_o_pedido_nem_sai_e_o_titulo_ganha_mais_tempo(video_no_gemini, com_pressa):
    with ia.com_pressa(prazo=ia.MENOR_LIMITE_S - 1) as pressa:
        assert rodar(ia.gerar_texto_gemini("p")) is None
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
        assert ia.ULTIMO_ERRO_IA == ia.SEM_TEMPO and video_no_gemini.conteudos == []
        assert pressa.resumo().endswith(", 2 sem tempo")
        ia.mais_tempo()
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) == "ok"
        # O prazo que ainda está longe não encurta.
        pressa.prazo = 1000
        ia.mais_tempo()
        assert pressa.resta() > 900
    ia.mais_tempo()                          # sem pressa, nada muda
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"


def test_o_prazo_conta_so_a_espera_pela_ia_e_nao_o_trabalho_do_servidor(gemini, com_pressa, monkeypatch):
    # Na amostra de 24/12, a voz e a edição gastavam o prazo inteiro, e os pedidos do estilo (as palavras fortes, os
    # emojis) nem saíam. Dois pedidos ao mesmo tempo contam uma vez só.
    relogio = [1000.0]
    monkeypatch.setattr(ia.time, "monotonic", lambda: relogio[0])
    with ia.com_pressa(prazo=100) as pressa:
        relogio[0] += 500                   # o servidor trabalhando
        assert pressa.resta() == 100
        with pressa.pedindo():
            relogio[0] += 10
            assert pressa.resta() == 90
            with pressa.pedindo():
                relogio[0] += 5
            relogio[0] += 5
        relogio[0] += 300
        assert pressa.gasto() == 20 and pressa.resta() == 80
        assert not ia._sem_tempo()
        with ia._no_relogio_da_pressa():
            relogio[0] += 75
        assert ia._sem_tempo()
        ia.mais_tempo(60)
        assert pressa.resta() == 60
    with ia._no_relogio_da_pressa():
        pass                                # sem pressa, nada muda


def test_o_modelo_lento_vai_para_o_fim_da_fila_so_dos_pedidos_com_pressa(gemini, com_pressa, monkeypatch):
    import db
    with ia.com_pressa():
        monkeypatch.setattr(ia, "_anotar_a_pressa",
                            lambda modelo, chave, _gasto, original=ia._anotar_a_pressa: original(
                                modelo, chave, ia.LENTO_COM_PRESSA_S if modelo == "a" else 1))
        gemini.respostas = {"a": "500 DEADLINE_EXCEEDED"}
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"
        assert gemini.chamadas == ["a", "b", "b"]
        gemini.respostas = {"a": "ok", "b": "500 INTERNAL", "c": "500 INTERNAL"}
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"       # o lento continua na fila, por último
        assert gemini.chamadas[3:] == ["b", "c", "a"]
    # Os outros robôs, que podem esperar, seguem com a cascata de sempre.
    assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert gemini.chamadas[-1] == "a" and not db.ler_config(ia.CHAVE_DA_PAUSA, {})
    # Passado o tempo dele, volta ao lugar.
    ia._lentos_com_pressa["a"] = time.time() - 1
    with ia.com_pressa():
        assert rodar(ia.gerar_texto_gemini("p")) == "ok"
    assert gemini.chamadas[-1] == "a"


def test_com_pressa_o_video_sobe_uma_vez_so_e_sai_do_google_no_fim(duas_chaves, com_pressa, tmp_path):
    import asyncio
    video = tmp_path / "v.mp4"
    video.write_bytes(b"1")

    async def duas_juntas():
        return await asyncio.gather(ia.analisar_video_gemini(str(video), "p"), ia.analisar_video_gemini(str(video), "p"))
    with ia.com_pressa():
        assert rodar(duas_juntas()) == ["texto da gratis"] * 2
        assert rodar(ia.analisar_video_gemini(str(video), "outra")) == "texto da gratis"
        assert duas_chaves.cliente_gratis.enviados == [str(video)] and duas_chaves.cliente_gratis.apagados == []
        video.write_bytes(b"outro video no mesmo caminho")
        rodar(ia.analisar_video_gemini(str(video), "p"))
        assert duas_chaves.cliente_gratis.enviados == [str(video)] * 2
    fim = time.time() + 5
    while len(duas_chaves.cliente_gratis.apagados) < 2 and time.time() < fim:
        time.sleep(0.01)
    assert duas_chaves.cliente_gratis.apagados == ["files/gratis"] * 2 and duas_chaves.cliente_paga.enviados == []


def test_o_video_que_nao_acaba_de_processar_nao_passa_do_prazo(video_no_gemini, com_pressa, monkeypatch):
    preso = SimpleNamespace(name="files/2", state=SimpleNamespace(name="PROCESSING"))
    apagados = []
    monkeypatch.setattr(ia.client_genai, "files", SimpleNamespace(
        upload=lambda file: preso, get=lambda name: preso, delete=lambda name: apagados.append(name)))
    monkeypatch.setattr(ia.time, "sleep", lambda s: setattr(pressa, "prazo", 0))
    with ia.com_pressa() as pressa:
        assert rodar(ia.analisar_video_gemini("v.mp4", "p")) is None
    assert ia.SEM_TEMPO in ia.ULTIMO_ERRO_IA and apagados == ["files/2"] and video_no_gemini.conteudos == []

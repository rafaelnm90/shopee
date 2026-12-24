"""
narracao_shopee_video: a narração por voz de IA nos vídeos sem fala (as amostras da P353 1 e os vídeos que vão
ao ar, P355 1).
"""
import os
import wave

import pytest

import narracao_shopee_video as narracao
import registro_processos
from conftest import inserir


@pytest.fixture(autouse=True)
def tabela_de_configuracoes():
    # No servidor, quem cria é o bot_mestre ao subir; a vez da narração fica numa chave dela.
    inserir("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")


def test_a_fala_da_ia_fica_so_com_o_que_o_locutor_le():
    bruta = ('1. Gancho: Seu café esfria rápido? ☕\n2) Problema: — o calor vai embora!\n'
             '- Solução: "Essa garrafa segura o calor." #achadinhos\nChamada: Toque no produto aqui embaixo.')
    assert narracao.limpar_a_fala(bruta) == ("Seu café esfria rápido? o calor vai embora! Essa garrafa segura o "
                                             "calor. Toque no produto aqui embaixo.")
    assert narracao.limpar_a_fala(None) == ""
    # Uma das falas de 24/12/2026 veio com uma frase por linha, sem nenhum ponto, e virou uma frase só, de 73 palavras.
    assert narracao.limpar_a_fala("Quer animar a festa\nO som fraco não deixa,\nEssa caixa resolve!") == (
        "Quer animar a festa. O som fraco não deixa. Essa caixa resolve!")


def test_o_tamanho_da_fala_cabe_no_video():
    assert narracao.palavras_que_cabem(10) == 24
    assert narracao.palavras_que_cabem(2) == narracao.MINIMO_DE_PALAVRAS
    assert narracao.palavras_que_cabem(300) == narracao.MAXIMO_DE_PALAVRAS


def test_a_fala_um_pouco_longa_e_lida_mais_rapido_e_a_longa_demais_volta_para_a_ia():
    cabe = narracao.tempo_para_a_voz(10)
    assert narracao.velocidade_que_cabe(cabe - 1, 10) == 1.0
    rapida = narracao.velocidade_que_cabe(cabe * 1.1, 10)
    assert 1.0 < rapida <= narracao.VELOCIDADE_MAXIMA
    assert narracao.velocidade_que_cabe(cabe * 1.5, 10) is None


def test_as_vozes_de_mulher_e_de_homem_do_brasil():
    assert narracao.vozes_do_brasil(["pf_dora", "pm_alex", "af_heart"]) == [("mulher", "pf_dora"),
                                                                           ("homem", "pm_alex")]
    # Sem a voz da lista, a 1ª do Brasil do mesmo tipo; sem nenhuma do tipo, fica de fora.
    assert narracao.vozes_do_brasil(["pf_outra", "pm_santa"]) == [("mulher", "pf_outra"), ("homem", "pm_santa")]
    assert narracao.vozes_do_brasil(["pf_dora", "af_heart"]) == [("mulher", "pf_dora")]


def test_a_voz_vai_por_cima_do_som_do_video_baixinho():
    comando = narracao.comando_da_mistura("v.mp4", "f.wav", "s.mp4", 12.5, 3.0, -14.0, com_som=True)
    filtros = comando[comando.index("-filter_complex") + 1]
    assert "[0:a]volume=-14.0dB[fundo]" in filtros and "amix=inputs=2" in filtros
    assert "adelay=400|400,volume=3.0dB[voz]" in filtros
    assert comando[comando.index("-t") + 1] == "12.50"
    assert comando[comando.index("-c:v") + 1] == "copy" and comando[-1] == "s.mp4"


def test_no_video_mudo_a_musica_vai_baixinho_do_comeco_ao_fim():
    comando = narracao.comando_da_mistura("v.mp4", "f.wav", "s.mp4", 9, 0.0, -12.0, musica="m.m4a")
    # O laço da música vem antes da entrada dela.
    assert comando[comando.index("m.m4a") - 3:comando.index("m.m4a") + 1] == ["-stream_loop", "-1", "-i", "m.m4a"]
    assert "[2:a]volume=-12.0dB[fundo]" in comando[comando.index("-filter_complex") + 1]
    sozinha = narracao.comando_da_mistura("v.mp4", "f.wav", "s.mp4", 9, 0.0)
    assert "[voz]apad" in sozinha[sozinha.index("-filter_complex") + 1]


def test_o_ganho_leva_ao_volume_sem_subir_demais():
    assert narracao.ganho(None, -16) == 0.0
    assert narracao.ganho(-20.0, -16.0) == 4.0
    assert narracao.ganho(-70.0, -16.0) == narracao.SUBIDA_MAXIMA


def test_a_legenda_da_amostra_cabe_no_telegram():
    legenda = narracao.legenda_da_amostra(1, 3, "mulher", "palavra " * 400, "Garrafa térmica", "https://exemplo.test/p")
    assert len(legenda) <= narracao.LIMITE_DA_LEGENDA
    assert "Amostra 1 de 3" in legenda and "voz de mulher" in legenda and "P353" in legenda
    assert legenda.endswith("https://exemplo.test/p")


def test_o_pedido_a_ia_traz_as_regras_da_fala():
    pedido = narracao.PROMPT_DO_ROTEIRO
    for regra in ("Sem preço", "Sem marca", "de {minimo} a {palavras}", "{diretrizes}", "gancho", "problema", "solução",
                  "chamada", "uma amiga", "Nada de saúde", "símbolo", "Sem palavra de comercial", "Não diga que comprou",
                  '"mostra"', '"fala"'):
        assert regra in pedido


def test_a_voz_nao_promete_nao_fala_da_marca_e_nao_diz_que_comprou():
    # As três primeiras saíram na narração de uma amostra do servidor, em 24/12/2026.
    for frase, porque in (("Um chinelo com textura que massageia e garante bem-estar.", narracao.PROMETE_SAUDE),
                          ("Tem o símbolo da marca na lateral.", narracao.FALA_DA_MARCA),
                          ("E vai durar no uso diário.", narracao.PROMETE_DEMAIS),
                          ("Chega de dor nas costas!", narracao.PROMETE_SAUDE),
                          ("Relaxa os pés depois do trabalho.", narracao.PROMETE_SAUDE),
                          ("Não rasga nem com o uso.", narracao.PROMETE_DEMAIS),
                          ("Garanta já o seu.", narracao.PROMETE_DEMAIS),
                          ("Tudo isso por vinte reais.", narracao.FALA_DE_PRECO),
                          ("Eu comprei e uso todo dia.", narracao.DIZ_QUE_COMPROU),
                          ("Ele dobra sem deformar.", narracao.PROMETE_DEMAIS),
                          ("O solado não deixa o pé escorregar.", narracao.PROMETE_DEMAIS),
                          ("Ele proporciona conforto.", narracao.TOM_DE_COMERCIAL),
                          ("A palmilha tem ranhuras que firmam o passo.", narracao.SO_DESCREVE),
                          ("As tiras são largas e trazem detalhes modernos.", narracao.SO_DESCREVE)):
        assert narracao.por_que_a_voz_nao_diz(frase, "Chinelo slide") == porque, frase
    for frase in ("Sabe aquela gaveta em que você nunca acha nada?", "Logo de manhã, o café sai quentinho.",
                  "Dá pra arrumar tudo sem dor de cabeça.", "Durante a chuva, a roupa seca dentro de casa.",
                  "Não marca a roupa por baixo.", "Pra relaxar no sofá no fim do dia.", "Por fora, a casca é dura.",
                  "Cabe até o celular.", "Ele tem bolso, dá pra levar até o seu celular.", "Toque no produto aqui embaixo.",
                  "O chato é quando o chinelo aperta o pé ou escorrega no chão molhado."):
        assert narracao.por_que_a_voz_nao_diz(frase, "Chinelo slide") == "", frase
    # O que o produto faz, pelo nome dele, a voz pode dizer; a promessa por cima disso, não.
    assert narracao.por_que_a_voz_nao_diz("Ele massageia o pescoço.", "Massageador de pescoço") == ""
    assert narracao.por_que_a_voz_nao_diz("Ele massageia e alivia a dor.", "Massageador") == narracao.PROMETE_SAUDE
    assert narracao.por_que_a_voz_nao_diz("Ele dura muito.", "Capa durável") == narracao.PROMETE_DEMAIS


def test_a_frase_proibida_sai_e_a_fala_termina_na_chamada():
    fala = "Seu pé vive apertado? Ele massageia e garante bem-estar. A sola é macia. Garanta já o seu."
    assert narracao.sem_as_proibidas(fala, "Chinelo") == "Seu pé vive apertado? A sola é macia. Toque no produto aqui embaixo."
    certa = "Seu pé vive apertado? A sola é macia. Toque no produto aqui embaixo."
    assert narracao.sem_as_proibidas(certa, "Chinelo") == certa
    # A com tom de comercial só soa mal: ela não sai. E, sem nada a dizer além da chamada, não há fala.
    assert "praticidade" in narracao.sem_as_proibidas("Ele traz praticidade. Alivia o cansaço. Toque no produto.", "Chinelo")
    assert narracao.sem_as_proibidas("Garante bem-estar. Garanta já o seu.", "Chinelo") == ""
    assert narracao.sem_as_proibidas("", "Chinelo") == ""


def _com_respostas(monkeypatch, respostas):
    """A IA responde o que está em respostas, um por pedido; devolve os pedidos."""
    import api_gemini
    import assistente_shopee_video
    pedidos = []

    async def analisar(video, pedido, imagens=None):
        pedidos.append(pedido)
        return respostas[len(pedidos) - 1]

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(assistente_shopee_video, "ler_diretrizes", lambda: "as diretrizes")
    return pedidos


def _da_fala(monkeypatch):
    anotados = []
    monkeypatch.setattr(registro_processos, "registrar", lambda robo, processo, resultado, detalhe="", ok=True, **_:
                        anotados.append((processo, resultado, detalhe, ok)))
    return anotados


CONVERSA = ("Sabe quando você chega em casa e quer tirar o sapato na hora? O pé fica preso o dia todo. Esse aqui calça num "
            "segundo, sem abaixar. Toque no produto aqui embaixo.")
COMERCIAL = ("Seus pés vivem cansados? Ele massageia e garante bem-estar. Tem o símbolo da marca na lateral. Esse aqui calça num "
             "segundo, sem abaixar. Toque no produto aqui embaixo.")


def test_a_fala_com_promessa_e_pedida_de_novo_com_as_frases_erradas(monkeypatch):
    pedidos, anotados = _com_respostas(monkeypatch, [COMERCIAL, CONVERSA]), _da_fala(monkeypatch)
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30) == CONVERSA
    assert len(pedidos) == 2 and "não servem" not in pedidos[0]
    assert '- "Ele massageia e garante bem-estar." (promete saúde ou bem-estar)' in pedidos[1]
    assert '- "Tem o símbolo da marca na lateral." (fala da marca ou do símbolo dela)' in pedidos[1]
    assert "ficou curta" not in pedidos[1] and "calça num" not in pedidos[1].split("não servem")[1]
    # O registro só traz os porquês fixos, nunca a fala.
    assert anotados == [(narracao.PROCESSO_DA_FALA, narracao.FALA_REFEITA,
                         "fala da marca ou do símbolo dela, promete saúde ou bem-estar", True)]


def test_a_promessa_que_volta_sai_da_fala_e_a_fala_certa_nao_e_pedida_de_novo(monkeypatch):
    anotados = _da_fala(monkeypatch)
    pedidos = _com_respostas(monkeypatch, [COMERCIAL, None])
    fala = narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30)
    assert fala == ("Seus pés vivem cansados? Esse aqui calça num segundo, sem abaixar. Toque no produto aqui embaixo.")
    assert len(pedidos) == 2 and anotados[-1][1] == narracao.FALA_CORTADA and anotados[-1][3] is None
    pedidos = _com_respostas(monkeypatch, [CONVERSA])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30) == CONVERSA
    assert len(pedidos) == 1 and anotados[-1] == (narracao.PROCESSO_DA_FALA, narracao.FALA_CERTA, "", True)


def test_a_fala_mais_curta_do_video_tambem_passa_sem_a_promessa(monkeypatch, tmp_path):
    # A 1ª não coube no vídeo; a 2ª, mais curta, ainda trouxe uma promessa, que sai antes de a voz ler.
    anotados, lidas = _da_fala(monkeypatch), []

    def falar(kokoro, texto, voz, destino, velocidade=1.0):
        lidas.append(texto)
        return 60.0 if len(lidas) == 1 else 6.0

    monkeypatch.setattr(narracao, "falar", falar)
    _com_respostas(monkeypatch, [CONVERSA, COMERCIAL])
    fala, gravadas, porque = narracao._falas_que_cabem(None, [("mulher", "pf_dora")], "v.mp4", "Chinelo", 12.0, str(tmp_path))
    assert porque == "" and len(gravadas) == 1 and lidas == [CONVERSA, fala]
    assert "bem-estar" not in fala and fala.endswith("Toque no produto aqui embaixo.") and anotados[0][1] == narracao.FALA_CERTA


def test_entre_duas_falas_que_enchem_o_video_vai_a_de_menos_tom_de_comercial(monkeypatch):
    _da_fala(monkeypatch)
    pior = CONVERSA.replace("Esse aqui calça", "Com qualidade e praticidade, esse aqui calça").replace(
        "O pé fica preso o dia todo.", "O solado é largo e tem ranhuras.")
    pedidos = _com_respostas(monkeypatch, [pior, CONVERSA])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30) == CONVERSA and len(pedidos) == 2
    # Uma frase só que soa mal não pede outra fala: cada pedido à IA custa uns segundos.
    quase = CONVERSA.replace("Esse aqui calça", "Com praticidade, esse aqui calça")
    pedidos = _com_respostas(monkeypatch, [quase])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30) == quase and len(pedidos) == 1
    # A 2ª que vem curta demais não toma o lugar da 1ª só por não ter palavra de comercial.
    _com_respostas(monkeypatch, [pior, "O pé fica preso o dia todo. Toque no produto aqui embaixo."])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30) == pior


def test_o_wav_tem_a_duracao_do_som(tmp_path):
    destino = str(tmp_path / "voz.wav")
    assert narracao.gravar_wav([0.0] * 12000, 24000, destino) == 0.5
    with wave.open(destino) as arquivo:
        assert (arquivo.getframerate(), arquivo.getnframes(), arquivo.getsampwidth()) == (24000, 12000, 2)


def test_escolhe_so_videos_sem_fala_com_o_produto(monkeypatch, tmp_path):
    arquivos = []
    for nome in ("a", "b", "c", "d", "e"):
        caminho = tmp_path / f"{nome}.mp4"
        caminho.write_bytes(b"v")
        arquivos.append(str(caminho))
    imagem = tmp_path / "f.jpg"
    imagem.write_bytes(b"i")
    candidatos = [("1", arquivos[0], "l1", ""), ("2", arquivos[1], "l2", ""), ("3", str(imagem), "l3", ""),
                  ("4", arquivos[2], None, ""), ("5", arquivos[3], "l5", ""), ("6", arquivos[4], "l6", "")]
    monkeypatch.setattr(narracao, "_candidatos", lambda: candidatos)
    monkeypatch.setattr(narracao.videos, "duracao", lambda caminho: 3.0 if caminho == arquivos[1] else 15.0)
    monkeypatch.setattr(narracao, "_produto", lambda link: None if link == "l5" else ("Nome", b"foto", link))
    monkeypatch.setattr(narracao, "sem_fala", lambda caminho: caminho != arquivos[4])
    monkeypatch.setattr(narracao, "AMOSTRAS", 3)
    escolhidos = narracao.escolher_videos()
    # O curto, a imagem, o sem link, o sem produto e o com fala ficam de fora.
    assert [arquivo for arquivo, _duracao, _produto in escolhidos] == [arquivos[0]]


def test_a_fala_longa_demais_volta_para_a_ia_mais_curta(monkeypatch, tmp_path):
    pedidos = []

    def roteiro(video, nome, duracao, palavras, **_):
        pedidos.append(palavras)
        return " ".join(["palavra"] * (30 if len(pedidos) == 1 else 12))

    def falar(kokoro, texto, voz, destino, velocidade=1.0):
        open(destino, "wb").write(b"w")
        return len(texto.split()) * 0.5 / velocidade

    monkeypatch.setattr(narracao, "roteiro", roteiro)
    monkeypatch.setattr(narracao, "falar", falar)
    fala, gravadas, porque = narracao._falas_que_cabem(None, [("mulher", "pf_dora"), ("homem", "pm_alex")], "v.mp4",
                                                       "Nome", 10.0, str(tmp_path))
    assert len(pedidos) == 2 and pedidos[1] < pedidos[0] and porque == ""
    assert len(fala.split()) == 12
    assert [(rotulo, round(segundos, 1)) for rotulo, _wav, segundos, _v in gravadas] == [("mulher", 6.0),
                                                                                            ("homem", 6.0)]
    assert all(os.path.exists(wav) for _rotulo, wav, _segundos, _v in gravadas)


def test_a_fala_curta_demais_e_pedida_de_novo_com_a_conta_do_que_faltou(monkeypatch):
    # Na amostra de 23/12 (23h), a IA escreveu 46 palavras no pedido de "76 a 90", e a voz acabou aos 17 s de 40 s.
    import api_gemini
    import assistente_shopee_video
    pedidos, respostas = [], []

    async def analisar(video, pedido, imagens=None):
        pedidos.append(pedido)
        return respostas[len(pedidos) - 1]

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(assistente_shopee_video, "ler_diretrizes", lambda: "as diretrizes")
    palavras = narracao.palavras_que_cabem(38.9)
    chamada = ". " + narracao.CHAMADA_DA_VOZ
    respostas[:] = [" ".join(["curta"] * 41), " ".join(["inteira"] * 79)]
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 38.9, palavras) == " ".join(["inteira"] * 79) + chamada
    # O pedido diz quantas frases são (a da chamada é do servidor), e o 2º, quantas palavras vieram e quanto o vídeo
    # ficaria sem voz.
    assert "7 frases, de umas 12 palavras cada" in pedidos[0] and "ficou curta" not in pedidos[0]
    assert "ficou curta: são 46 palavras" in pedidos[1] and "uns 16 segundos sem voz" in pedidos[1]
    # A 2ª que vem mais curta (ou não vem) não toma o lugar da 1ª, e a do tamanho certo não é pedida de novo.
    pedidos.clear()
    respostas[:] = [" ".join(["curta"] * 46), None]
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 38.9, palavras) == " ".join(["curta"] * 46) + chamada
    pedidos.clear()
    respostas[:] = [" ".join(["certa"] * 80)]
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 38.9, palavras) == " ".join(["certa"] * 80) + chamada
    assert len(pedidos) == 1


def test_a_ia_separa_o_que_a_imagem_mostra_do_que_a_amiga_diz():
    # A voz lê só a "fala" de cada parte, com a chamada do servidor no fim, e nunca as chaves do JSON.
    resposta = ('```json\n{"cena": "Sabe aquela gaveta que você abre e já desiste?", "incomodo": "Tudo misturado", "partes": ['
                '{"mostra": "seis divisórias", "fala": "Cada coisa fica no seu canto."}, {"mostra": "encaixe"}, '
                '{"mostra": "a mão puxa", "fala": "Clique no produto e leve."}]}\n```')
    assert narracao.frases_da_resposta(resposta) == [
        "Sabe aquela gaveta que você abre e já desiste?", "Tudo misturado.", "Cada coisa fica no seu canto.",
        "Toque no produto aqui embaixo."]
    # O JSON pela metade não vira fala; o texto corrido, sim; e a decoração com "um toque na sala" não é a chamada.
    assert narracao.frases_da_resposta('{"cena": "Sabe aquela gaveta') == []
    assert narracao.frases_da_resposta("Que frio! Dá um toque na sala.") == [
        "Que frio!", "Dá um toque na sala.", "Toque no produto aqui embaixo."]
    assert narracao.frases_da_resposta(None) == [] and narracao.frases_da_resposta('{"partes": []}') == []


def test_a_fala_comprida_demais_perde_as_ultimas_frases_e_nunca_a_chamada():
    # Em 24/12/2026, a IA escreveu 117 palavras onde cabiam 90.
    frases = [f"Frase {numero} " + "palavra " * 9 + "fim." for numero in range(9)] + [narracao.CHAMADA_DA_VOZ]
    ficam = narracao._na_medida(frases, 90)
    assert ficam[:-1] == frases[:len(ficam) - 1] and ficam[-1] == narracao.CHAMADA_DA_VOZ
    # Cabem 99 (as 90 e a folga): 7 frases de 12 palavras e a chamada, de 5.
    assert len(ficam) == 8 and narracao.contar_palavras(" ".join(ficam)) == 7 * 12 + 5
    assert narracao._na_medida(frases[:3], 5) == frases[:3]


class _KokoroDeMentira:
    """Uma voz de mentira: 0,3 s de som por palavra, a 100 amostras por segundo."""

    def __init__(self, vozes=("pf_dora",)):
        self.vozes, self.lidas = list(vozes), []

    def get_voices(self):
        return self.vozes

    def create(self, texto, voice, speed, lang):
        self.lidas.append(texto)
        return [0.5] * int(len(texto.split()) * 30 / speed), 100


def test_a_voz_curta_se_espalha_ate_o_fim_do_video(monkeypatch, tmp_path):
    fala = "Cansado de chinelo pesado? Este aqui é leve e macio. Não escorrega em casa. Toque no produto aqui embaixo."
    kokoro = _KokoroDeMentira()
    segundos, tempos = narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), 20.0)
    assert kokoro.lidas == narracao.frases_da_fala(fala) and len(tempos) == 4
    pausas = [round(b[0] - a[1], 2) for a, b in zip(tempos, tempos[1:])]
    # As pausas do meio não passam do máximo, e a chamada acaba onde a voz pode acabar.
    assert pausas[:2] == [narracao.PAUSA_MAXIMA] * 2 and pausas[2] >= narracao.PAUSA_MAXIMA
    assert round(tempos[-1][1], 1) == round(narracao.tempo_para_a_voz(20.0), 1) == round(segundos, 1)
    # Com pouca sobra, a pausa é a que cabe; sem sobra para as pausas ou com uma frase só, fica a voz de antes.
    voz = sum(fim - comeco for comeco, fim in tempos)
    _segundos, tempos = narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), voz + 1.0 + 3.0)
    assert [round(b[0] - a[1], 1) for a, b in zip(tempos, tempos[1:])] == [1.0, 1.0, 1.0]
    assert narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), voz + 1.0) is None
    assert narracao.espalhar_a_voz(kokoro, "Uma frase só.", "pf_dora", str(tmp_path / "v.wav"), 20.0) is None


def test_a_legenda_da_voz_espalhada_vai_no_tempo_de_cada_frase(monkeypatch, tmp_path):
    video = _video_sem_fala(monkeypatch, tmp_path, duracao=20.0)
    destino = str(tmp_path / "narrado.mp4")
    fala = "Cansado de chinelo pesado? Este aqui é leve e macio. Toque no produto aqui embaixo."

    def misturar(video, wav, destino, duracao, mudo):
        open(destino, "wb").write(b"narrado")
        return True

    monkeypatch.setattr(narracao, "_kokoro", _KokoroDeMentira)
    monkeypatch.setattr(narracao, "roteiro", lambda *a, **k: fala)
    monkeypatch.setattr(narracao, "misturar_para_postar", misturar)
    assert narracao.narrar_para_postar(video, "Chinelo", destino) == narracao.COM_A_VOZ
    legendas = narracao.legendas_do_roteiro(destino)
    assert [frase for _i, _f, frase in legendas] == narracao.frases_da_fala(fala)
    assert legendas[0] == (0.4, 1.6, "Cansado de chinelo pesado?")
    assert legendas[1][0] == round(1.6 + narracao.PAUSA_MAXIMA, 2) and legendas[2][1] == 19.4
    assert _registros() == [(narracao.NARRADO, "15 palavra(s) em 4 s de fala, num vídeo de 20 s, velocidade 1.00, com "
                             "pausas até o fim do vídeo", 1)]


def test_sem_acao_conhecida_mostra_o_uso():
    assert narracao.main([]) == 2


# --- Nos vídeos que vão ao ar (P355 1) ---

def _registros():
    """[(resultado, detalhe, ok)] da narração no registro de processos."""
    return [(resultado, detalhe, ok) for robo, processo, resultado, detalhe, ok, _n
            in registro_processos.contagem("2000-01-01 00:00:00")
            if (robo, processo) == ("shopee_video", narracao.PROCESSO_DA_NARRACAO)]


def _video_sem_fala(monkeypatch, tmp_path, duracao=12.0, mudo=True, fala=False):
    """Um vídeo de mentira de `duracao` s, mudo ou com som, com ou sem fala (para o reconhecimento de voz)."""
    video = tmp_path / "v.mp4"
    video.write_bytes(b"v")
    monkeypatch.setattr(narracao.videos, "duracao", lambda caminho: duracao)
    monkeypatch.setattr(narracao.videos, "mudo", lambda caminho: mudo)
    monkeypatch.setattr(narracao, "sem_fala", lambda caminho: not fala)
    return str(video)


def test_a_vez_alterna_entre_a_voz_e_a_musica_comecando_pela_voz():
    assert [narracao.tirar_a_vez() for _ in range(3)] == [narracao.COM_A_VOZ, narracao.SO_A_MUSICA,
                                                         narracao.COM_A_VOZ]
    # A voz que falhou devolve a vez: o próximo vídeo sem fala vai com ela.
    narracao.devolver_a_vez()
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ


def test_na_vez_da_voz_o_video_narrado_fica_no_destino_e_o_seguinte_vai_so_com_a_musica(monkeypatch, tmp_path):
    video = _video_sem_fala(monkeypatch, tmp_path)
    destino = str(tmp_path / "narrado.mp4")
    pedidos = []

    def narrar(video, nome, duracao, mudo, destino, pasta):
        pedidos.append((nome, duracao, mudo, os.path.isdir(pasta)))
        open(destino, "wb").write(b"n")
        return "", "20 palavra(s) em 9 s de fala"

    monkeypatch.setattr(narracao, "_narrar", narrar)
    assert narracao.narrar_para_postar(video, "Organizador de gaveta", destino) == narracao.COM_A_VOZ
    assert os.path.exists(destino) and pedidos == [("Organizador de gaveta", 12.0, True, True)]
    # A pasta das partes da voz não fica no disco.
    assert not os.path.exists(str(tmp_path / "narrado_voz"))
    assert narracao.narrar_para_postar(video, "Organizador de gaveta", str(tmp_path / "outro.mp4")) == (
        narracao.SO_A_MUSICA)
    assert len(pedidos) == 1 and not os.path.exists(str(tmp_path / "outro.mp4"))
    assert sorted(_registros()) == [(narracao.NARRADO, "20 palavra(s) em 9 s de fala", 1),
                                    (narracao.NA_VEZ_DA_MUSICA, "", None)]


def test_o_texto_que_a_voz_leu_fica_guardado_para_a_legenda_do_video_narrado(monkeypatch, tmp_path):
    # Nas amostras de 22/12, a legenda do vídeo narrado saiu "trás" no lugar de "traz": a legenda é o próprio texto.
    video = _video_sem_fala(monkeypatch, tmp_path)
    destino = str(tmp_path / "narrado.mp4")

    class Kokoro:
        def get_voices(self):
            return ["pf_dora", "pm_alex"]

    def misturar(video, wav, destino, duracao, mudo):
        open(destino, "wb").write(b"narrado")
        return True

    monkeypatch.setattr(narracao, "_kokoro", Kokoro)
    monkeypatch.setattr(narracao, "_falas_que_cabem", lambda *a: (
        "Quer cuidar dos fios? Esse kit traz tudo!", [("mulher", "m.wav", 8.0, 1.0)], ""))
    monkeypatch.setattr(narracao, "misturar_para_postar", misturar)
    assert narracao.narrar_para_postar(video, "Kit", destino) == narracao.COM_A_VOZ
    legendas = narracao.legendas_do_roteiro(destino)
    assert [frase for _inicio, _fim, frase in legendas] == ["Quer cuidar dos fios?", "Esse kit traz tudo!"]
    # As frases uma depois da outra, da entrada da voz ao fim dela.
    assert legendas[0][0] == narracao.COMECO_DA_VOZ and legendas[0][1] == legendas[1][0]
    assert legendas[1][1] == narracao.COMECO_DA_VOZ + 8.0
    # O arquivo que muda não leva a fala de antes, e só os últimos ficam guardados.
    open(destino, "wb").write(b"outro video no mesmo lugar")
    assert narracao.legendas_do_roteiro(destino) == []
    for n in range(narracao.ROTEIROS_GUARDADOS + 3):
        arquivo = str(tmp_path / f"n{n}.mp4")
        open(arquivo, "wb").write(b"n")
        narracao.guardar_o_roteiro(arquivo, "Uma fala.", 2.0)
    assert len(narracao._roteiros) == narracao.ROTEIROS_GUARDADOS


def test_a_voz_que_falha_devolve_a_vez_e_o_video_vai_como_antes(monkeypatch, tmp_path):
    video = _video_sem_fala(monkeypatch, tmp_path, mudo=False)
    destino = str(tmp_path / "narrado.mp4")

    def narrar(video, nome, duracao, mudo, destino, pasta):
        open(destino, "wb").write(b"pela metade")
        return narracao.MISTURA_QUE_FALHOU, ""

    monkeypatch.setattr(narracao, "_narrar", narrar)
    assert narracao.narrar_para_postar(video, "Copo térmico", destino) == ""
    assert not os.path.exists(destino)
    assert _registros() == [(narracao.SEM_A_NARRACAO, narracao.MISTURA_QUE_FALHOU, 0)]
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ


def test_o_fundo_da_narracao_e_a_nossa_musica_no_mudo_e_no_baixo_demais(monkeypatch):
    # P447 1: quem edita o narrado sabe que a nossa música já está nele, e não põe outra.
    monkeypatch.setattr(narracao.videos, "mudo", lambda caminho: caminho == "mudo.mp4")
    monkeypatch.setattr(narracao.videos, "volume_do_som", lambda caminho: {"baixo.mp4": -45.0}.get(caminho, -16.0))
    assert narracao.com_a_nossa_musica("mudo.mp4") and narracao.com_a_nossa_musica("baixo.mp4")
    assert not narracao.com_a_nossa_musica("normal.mp4")


def test_a_narracao_sorteada_do_amigo_nao_mexe_na_vez_da_medicao(monkeypatch, tmp_path):
    # P447 1 (22/12/2026): o vídeo sem fala de um amigo do grupo vai com a voz em metade das vezes, por sorteio. A vez
    # da medição da P355 1, que é a dos vídeos do Rafael, não anda, nem quando a voz falha.
    video = _video_sem_fala(monkeypatch, tmp_path)
    destino = str(tmp_path / "narrado.mp4")
    sorteios = [narracao.COM_A_VOZ, narracao.SO_A_MUSICA, narracao.COM_A_VOZ]
    monkeypatch.setattr(narracao.random, "choice", lambda opcoes: sorteios.pop(0))
    resultados = [("", "10 palavra(s)"), (narracao.MISTURA_QUE_FALHOU, "")]

    def narrar(video, nome, duracao, mudo, destino, pasta):
        open(destino, "wb").write(b"n")
        return resultados.pop(0)

    monkeypatch.setattr(narracao, "_narrar", narrar)
    assert narracao.narrar_para_postar(video, "Copo", destino, sorteada=True) == narracao.COM_A_VOZ
    assert narracao.narrar_para_postar(video, "Copo", destino, sorteada=True) == narracao.SO_A_MUSICA
    assert narracao.narrar_para_postar(video, "Copo", destino, sorteada=True) == ""
    assert sorted(_registros(), key=str) == sorted([
        (narracao.NARRADO, "10 palavra(s)", 1), (narracao.NA_VEZ_DA_MUSICA, narracao.POR_SORTEIO, None),
        (narracao.SEM_A_NARRACAO, narracao.MISTURA_QUE_FALHOU, 0)], key=str)
    # A vez continua no começo: a voz.
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ


def test_o_erro_no_meio_da_voz_tambem_devolve_a_vez(monkeypatch, tmp_path):
    video = _video_sem_fala(monkeypatch, tmp_path)

    def narrar(*_args):
        raise RuntimeError("quebrou")

    monkeypatch.setattr(narracao, "_narrar", narrar)
    assert narracao.narrar_para_postar(video, "Copo", str(tmp_path / "n.mp4")) == ""
    assert _registros() == [(narracao.SEM_A_NARRACAO, "erro (RuntimeError)", 0)]
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ


def test_o_video_com_fala_fora_da_duracao_ou_sem_o_nome_fica_fora_da_medicao(monkeypatch, tmp_path):
    chamadas = []
    monkeypatch.setattr(narracao, "_narrar", lambda *args: chamadas.append(args) or ("", ""))
    destino = str(tmp_path / "n.mp4")
    com_fala = _video_sem_fala(monkeypatch, tmp_path, mudo=False, fala=True)
    assert narracao.narrar_para_postar(com_fala, "Copo", destino) == ""
    curto = _video_sem_fala(monkeypatch, tmp_path, duracao=narracao.DURACAO_MINIMA - 1)
    assert narracao.narrar_para_postar(curto, "Copo", destino) == ""
    longo = _video_sem_fala(monkeypatch, tmp_path, duracao=narracao.DURACAO_MAXIMA + 1)
    assert narracao.narrar_para_postar(longo, "Copo", destino) == ""
    sem_fala = _video_sem_fala(monkeypatch, tmp_path)
    assert narracao.narrar_para_postar(sem_fala, "", destino) == ""
    assert narracao.narrar_para_postar(str(tmp_path / "nao_existe.mp4"), "Copo", destino) == ""
    monkeypatch.setattr(narracao, "NARRACAO_NOS_POSTS", False)
    assert narracao.narrar_para_postar(sem_fala, "Copo", destino) == ""
    # Nada gasta a vez nem vai ao registro.
    assert chamadas == [] and _registros() == []
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ


def test_sem_o_kokoro_no_servidor_a_voz_nao_esta_instalada(monkeypatch, tmp_path):
    def sem_o_pacote():
        raise ImportError("kokoro_onnx")

    monkeypatch.setattr(narracao, "_kokoro", sem_o_pacote)
    assert narracao._narrar("v.mp4", "Copo", 12.0, True, str(tmp_path / "n.mp4"), str(tmp_path)) == (
        narracao.SEM_A_VOZ_NO_SERVIDOR, "")


class _Kokoro:
    def __init__(self, vozes):
        self.vozes = vozes

    def get_voices(self):
        return self.vozes


def test_so_a_voz_de_mulher_narra_o_video_que_vai_ao_ar(monkeypatch, tmp_path):
    vozes_pedidas = []

    def falas(kokoro, vozes, video, nome, duracao, pasta):
        vozes_pedidas.append(vozes)
        return "uma fala " * 6, [("mulher", "f.wav", 8.4, 1.05)], ""

    monkeypatch.setattr(narracao, "_falas_que_cabem", falas)
    monkeypatch.setattr(narracao, "misturar_para_postar", lambda *args: True)
    monkeypatch.setattr(narracao, "_kokoro", lambda: _Kokoro(["pf_dora", "pm_alex"]))
    porque, detalhe = narracao._narrar("v.mp4", "Copo", 12.0, True, str(tmp_path / "n.mp4"), str(tmp_path))
    assert vozes_pedidas == [[("mulher", "pf_dora")]]
    assert porque == "" and detalhe == "12 palavra(s) em 8 s de fala, num vídeo de 12 s, velocidade 1.05"
    # Sem uma voz de mulher do Brasil no modelo, a voz não está instalada.
    monkeypatch.setattr(narracao, "_kokoro", lambda: _Kokoro(["pm_alex"]))
    assert narracao._narrar("v.mp4", "Copo", 12.0, True, "n.mp4", str(tmp_path))[0] == narracao.SEM_A_VOZ_NO_SERVIDOR
    # A fala que não veio ou não coube e a mistura que falhou dão o porquê fixo.
    monkeypatch.setattr(narracao, "_kokoro", lambda: _Kokoro(["pf_dora"]))
    monkeypatch.setattr(narracao, "_falas_que_cabem", lambda *args: (None, [], narracao.FALA_QUE_NAO_CABE))
    assert narracao._narrar("v.mp4", "Copo", 12.0, True, "n.mp4", str(tmp_path)) == (narracao.FALA_QUE_NAO_CABE, "")
    monkeypatch.setattr(narracao, "_falas_que_cabem", falas)
    monkeypatch.setattr(narracao, "misturar_para_postar", lambda *args: False)
    assert narracao._narrar("v.mp4", "Copo", 12.0, True, "n.mp4", str(tmp_path)) == (narracao.MISTURA_QUE_FALHOU, "")


class _Feito:
    returncode = 0


def _mistura(monkeypatch, tmp_path, medidos):
    """Roda misturar_para_postar com o som medido de cada arquivo (medidos) e devolve (resultado, comando, músicas)."""
    import edicao_video
    comandos, musicas = [], []
    destino = str(tmp_path / "n.mp4")

    def rodar(comando, **_kwargs):
        comandos.append(comando)
        open(destino, "wb").write(b"n")
        return _Feito()

    def musicas_de_fundo(video, **kwargs):
        musicas.append(kwargs)
        return [("calma", "calma.m4a")]

    monkeypatch.setattr(narracao.subprocess, "run", rodar)
    monkeypatch.setattr(narracao.videos, "volume_do_som", lambda caminho: medidos.get(caminho))
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", musicas_de_fundo)
    return comandos, musicas, destino


def test_a_voz_vai_por_cima_do_fundo_de_como_o_video_iria_sem_ela(monkeypatch, tmp_path):
    # O vídeo com o som dele, sem fala: a voz por cima do som dele, baixinho.
    comandos, musicas, destino = _mistura(monkeypatch, tmp_path, {"v.mp4": -20.0, "f.wav": -22.0})
    assert narracao.misturar_para_postar("v.mp4", "f.wav", destino, 12.0, mudo=False)
    filtros = comandos[0][comandos[0].index("-filter_complex") + 1]
    assert "[0:a]volume=-10.0dB[fundo]" in filtros and "volume=6.0dB[voz]" in filtros and musicas == []
    # O mudo e o de som baixo demais vão com a música de fundo da vez, como iriam sem a voz (P55 e P237 1).
    for medidos, mudo in (({"calma.m4a": -16.0}, True), ({"v.mp4": -45.0, "calma.m4a": -16.0}, False)):
        comandos, musicas, destino = _mistura(monkeypatch, tmp_path, medidos)
        assert narracao.misturar_para_postar("v.mp4", "f.wav", destino, 12.0, mudo=mudo)
        assert "calma.m4a" in comandos[0] and musicas == [{"forcar": True}]
        assert "[2:a]volume=-14.0dB[fundo]" in comandos[0][comandos[0].index("-filter_complex") + 1]
    # O som que não dá para medir iria no volume cheio, por cima da voz: a mistura não sai.
    comandos, musicas, destino = _mistura(monkeypatch, tmp_path, {})
    assert not narracao.misturar_para_postar("v.mp4", "f.wav", destino, 12.0, mudo=False)
    assert comandos == []


# --- As vozes do Google para as edições do Claude (pedido do Rafael de 20/12/2026) ---

class _Parte:
    def __init__(self, dados):
        self.inline_data = type("D", (), {"data": dados})()


class _Resposta:
    def __init__(self, dados):
        conteudo = type("C", (), {"parts": [_Parte(dados)]})()
        self.candidates = [type("Cand", (), {"content": conteudo})()]


class _ClienteDaVoz:
    """O cliente de mentira da chave grátis: os modelos dados e 1 s de som (PCM de 16 bits) por fala."""

    def __init__(self, nomes, erro=None, erros=0):
        self.pedidos = []
        nomes_dos_modelos = [type("M", (), {"name": f"models/{nome}"})() for nome in nomes]
        cliente = self
        cliente.erros = erros

        class _Modelos:
            def list(self):
                return nomes_dos_modelos

            def generate_content(self, model, contents, config):
                cliente.pedidos.append((model, contents, config.speech_config.voice_config.prebuilt_voice_config.voice_name))
                if erro and (not erros or cliente.erros > 0):
                    cliente.erros -= 1
                    raise erro
                return _Resposta(b"\x00\x01" * narracao.TAXA_DO_GOOGLE)
        self.models = _Modelos()


def _cifrado(dados):
    from cryptography.fernet import Fernet
    chave = Fernet.generate_key()
    return narracao.cifrar_as_falas(dados, chave), chave


def test_as_falas_que_valem_tem_a_voz_do_google_e_o_texto_curto():
    falas = narracao.falas_validas({"falas": [
        {"nome": "F1 camisa!", "texto": " Olha essa estampa! ", "voz": "Kore", "jeito": "animada"},
        {"nome": "f2", "texto": "x" * (narracao.MAXIMO_DA_FALA + 1), "voz": "Kore"},
        {"nome": "f3", "texto": "Na preta", "voz": "Robô"},
        "não é fala"]})
    assert falas == [("f1camisa", "Olha essa estampa!", "Kore", "animada")]
    muitas = {"falas": [{"nome": f"f{i}", "texto": "oi", "voz": "Puck"} for i in range(10)]}
    assert len(narracao.falas_validas(muitas)) == narracao.MAXIMO_DE_FALAS


def test_as_vozes_do_google_gravam_pela_chave_gratis_e_nunca_pela_paga(monkeypatch, tmp_path):
    import json

    import api_gemini
    import casos_robo
    import registro_processos as rp

    class _Paga:
        def __getattr__(self, nome):
            raise AssertionError("a chave paga nunca é usada para a voz")
    monkeypatch.setattr(api_gemini, "client_genai", _Paga())
    pausas = []
    monkeypatch.setattr(narracao.time, "sleep", pausas.append)
    texto, chave = _cifrado({"falas": [{"nome": "f1", "texto": "Olha essa estampa!", "voz": "Kore", "jeito": "Fale animada"},
                                       {"nome": "f2", "texto": "Qual você leva?", "voz": "Puck"}]})
    # Sem a chave grátis, nada é gravado.
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: None)
    assert narracao.vozes_para_o_claude(texto, chave) == (0, "sem a chave grátis")
    # Com ela: o modelo de voz Flash, cada fala na voz pedida, os WAV e o vozes.json no caso.
    cliente = _ClienteDaVoz(["gemini-2.5-pro-preview-tts", "gemini-2.5-flash-preview-tts", "gemini-2.5-flash"])
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: cliente)
    pasta = tmp_path / "caso"
    pasta.mkdir()
    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(pasta))
    assert narracao.vozes_para_o_claude(texto, chave) == (2, "")
    assert cliente.pedidos == [("gemini-2.5-flash-preview-tts", "Fale animada: Olha essa estampa!", "Kore"),
                               ("gemini-2.5-flash-preview-tts", "Qual você leva?", "Puck")]
    with wave.open(str(pasta / "f1.wav")) as som:
        assert som.getframerate() == narracao.TAXA_DO_GOOGLE and som.getnframes() == narracao.TAXA_DO_GOOGLE
    info = json.loads((pasta / "vozes.json").read_text(encoding="utf-8"))
    assert info == {"modelo": "gemini-2.5-flash-preview-tts",
                    "falas": {"f1": {"voz": "Kore", "segundos": 1.0}, "f2": {"voz": "Puck", "segundos": 1.0}}}
    registro = rp.sequencia("shopee_video", narracao.PROCESSO_DAS_VOZES, "2000-01-01 00:00:00")
    assert [(r[2], r[3]) for r in registro] == [("gravadas", "2 de 2 fala(s)")]
    # Entre uma fala e a seguinte, a pausa do limite por minuto do plano grátis.
    assert pausas == [narracao.ESPERA_ENTRE_AS_FALAS]


def test_a_voz_do_google_com_a_cota_do_minuto_estourada_tenta_mais_uma_vez(monkeypatch, tmp_path):
    import api_gemini
    import casos_robo
    pausas = []
    monkeypatch.setattr(narracao.time, "sleep", pausas.append)
    texto, chave = _cifrado({"falas": [{"nome": "f1", "texto": "Olha", "voz": "Kore"}]})
    pasta = tmp_path / "caso"
    pasta.mkdir()
    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(pasta))
    uma_vez = _ClienteDaVoz(["gemini-2.5-flash-preview-tts"], erro=RuntimeError("429 RESOURCE_EXHAUSTED"), erros=1)
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: uma_vez)
    assert narracao.vozes_para_o_claude(texto, chave) == (1, "")
    assert len(uma_vez.pedidos) == 2 and pausas == [narracao.ESPERA_DA_COTA]
    # Outro erro não espera nem tenta de novo.
    pausas.clear()
    outro = _ClienteDaVoz(["gemini-2.5-flash-preview-tts"], erro=ValueError("sem o som"), erros=1)
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: outro)
    assert narracao.vozes_para_o_claude(texto, chave) == (0, "nenhuma fala gravada")
    assert len(outro.pedidos) == 1 and pausas == []


def test_as_vozes_do_google_sem_modelo_de_voz_sem_cota_ou_com_a_chave_errada(monkeypatch, tmp_path):
    import json

    import api_gemini
    import casos_robo
    texto, chave = _cifrado({"falas": [{"nome": "f1", "texto": "Olha", "voz": "Kore"}]})
    from cryptography.fernet import Fernet
    assert narracao.vozes_para_o_claude(texto, Fernet.generate_key()) == (0, "o pedido não abriu")
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: _ClienteDaVoz(["gemini-2.5-flash"]))
    assert narracao.vozes_para_o_claude(texto, chave) == (0, "a chave grátis não tem modelo de voz")
    pasta = tmp_path / "caso"
    pasta.mkdir()
    monkeypatch.setattr(casos_robo, "guardar", lambda *a, **k: str(pasta))
    monkeypatch.setattr(narracao.time, "sleep", lambda s: None)
    sem_cota = _ClienteDaVoz(["gemini-2.5-flash-preview-tts"], erro=RuntimeError("429 RESOURCE_EXHAUSTED"))
    monkeypatch.setattr(api_gemini, "cliente_da_gratis", lambda: sem_cota)
    assert narracao.vozes_para_o_claude(texto, chave) == (0, "nenhuma fala gravada")
    assert json.loads((pasta / "vozes.json").read_text(encoding="utf-8"))["falas"] == {"f1": {"voz": "Kore", "erro": "cota"}}


def test_cada_fala_segue_um_exemplo_sorteado_e_nunca_o_do_video_anterior(monkeypatch):
    # Com o mesmo exemplo em todo pedido, as quatro falas das amostras de 24/12/2026 começaram com "Sabe aquele".
    vezes = [narracao.exemplo_da_vez("Chinelo slide")[0] for _ in range(40)]
    assert len(set(vezes)) > 3 and all(um != outro for um, outro in zip(vezes, vezes[1:]))
    # O do mesmo produto do vídeo fica de fora: a IA copiaria.
    assert all("varal" not in narracao.exemplo_da_vez("Varal de Chão Dobrável")[0] for _ in range(30))
    assert narracao.por_que_a_voz_nao_diz("Secou tudo é só enrolar e guardar na gaveta", "Escorredor") == narracao.COPIA_O_EXEMPLO
    # Nenhuma frase dos exemplos tem o que a voz não diz, e todas seguem o pedido.
    for _produto, cena, incomodo, partes in narracao.EXEMPLOS_DA_VOZ:
        for frase in (cena, incomodo, *(fala for _mostra, fala in partes)):
            monkeypatch.setattr(narracao, "_frases_dos_exemplos", set)
            assert narracao.por_que_a_voz_nao_diz(frase) == "", frase
            assert 4 <= narracao.contar_palavras(frase) <= 16 and frase[-1] in ".?", frase
            monkeypatch.undo()
    # A 2ª fala do mesmo vídeo segue o exemplo da 1ª, e a vez da voz não muda com o sorteio.
    _da_fala(monkeypatch)
    pedidos = _com_respostas(monkeypatch, [COMERCIAL, CONVERSA])
    narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 12.0, 30)
    usados = [[exemplo[0] for exemplo in narracao.EXEMPLOS_DA_VOZ if exemplo[1] in pedido] for pedido in pedidos]
    assert len(usados[0]) == 1 and usados[0] == usados[1] and usados[0][0] in pedidos[0]
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ

"""
narracao_shopee_video: a narração por voz de IA nos vídeos sem fala (as amostras da P353 1 e os vídeos que vão
ao ar, P355 1).
"""
import os
import shutil
import subprocess
import wave

import pytest

import edicao_video
import narracao_shopee_video as narracao
import promessas
import registro_processos
import videos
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
    comando = narracao.comando_da_mistura("v.mp4", "f.wav", "s.mp4", 9, 0.0, -12.0, musica="midia/musica_fofa.m4a")
    filtros = comando[comando.index("-filter_complex") + 1]
    assert comando[comando.index("midia/musica_fofa.m4a") - 1] == "-i"
    # Da parte cheia dela em diante, em volta: da introdução, os primeiros 9 s iam uns 19 dB mais baixos (28/12/2026).
    comeca = videos.comeco_depois_da_abertura("midia/musica_fofa.m4a")
    assert comeca > videos.MUSICA_CHEIA["musica_fofa.m4a"]
    assert f"[2:a]atrim=start={comeca:g},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,volume=-12.0dB[fundo]" in filtros
    sozinha = narracao.comando_da_mistura("v.mp4", "f.wav", "s.mp4", 9, 0.0)
    assert "[voz]apad" in sozinha[sozinha.index("-filter_complex") + 1]


# --- O fundo sobe onde a voz para (a aula de som do curso de edição, 28/12/2026) ---

def test_o_fundo_sobe_nas_pausas_da_voz_sem_encostar_na_fala(monkeypatch):
    def voz(*partes):
        """Os volumes das janelas de 0,05 s da voz: cada parte (segundos, dB)."""
        return [volume for segundos, volume in partes for _ in range(round(segundos * 20))]
    # 2 s de fala, 1,5 s de pausa, 1 s de fala, uma pausa curta, 1 s de fala; ela entra aos 0,4 s de um vídeo de 9 s.
    monkeypatch.setattr(videos, "som_por_janela", lambda arquivo, janela: voz((2, -20.0), (1.5, -60.0), (1, -22.0), (0.5, -60.0), (1, -20.0)))
    assert videos.pausas_da_voz("v.wav", 0.8, 0.4, 9.0) == [(2.4, 3.9), (6.4, 9.0)]
    # A rampa cabe dentro da pausa; a que vai até o fim do vídeo não desce antes dele, e a de 0,5 s fica como está.
    r = narracao.RAMPA_DA_PAUSA
    dentro = [pytest.approx((2.4 + r, 3.9 - r)), pytest.approx((6.4 + r, 9.0 + r))]
    assert narracao.onde_o_fundo_sobe("v.wav", 9.0, 0.4) == dentro
    # A fala que só começa no meio do vídeo: antes dela, o fundo já vem alto.
    monkeypatch.setattr(videos, "som_por_janela", lambda arquivo, janela: voz((3, -70.0), (6, -20.0)))
    assert narracao.onde_o_fundo_sobe("v.wav", 9.0) == [pytest.approx((-r, 3.0 - r))]
    # O ruído baixo entre as palavras não é pausa, e o arquivo que não deu para medir fica sem a subida.
    monkeypatch.setattr(videos, "som_por_janela", lambda arquivo, janela: voz((4, -20.0), (1, -40.0), (4, -20.0)))
    assert narracao.onde_o_fundo_sobe("v.wav", 9.0) == []
    monkeypatch.setattr(videos, "som_por_janela", lambda arquivo, janela: [])
    assert narracao.onde_o_fundo_sobe("v.wav", 9.0) == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="sem o ffmpeg")
def test_o_som_do_fundo_fica_mais_alto_na_pausa_e_igual_debaixo_da_voz(tmp_path):
    def som(nome, expressao, segundos):
        destino = str(tmp_path / nome)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc={expressao}:s=24000:d={segundos}", destino], check=True)
        return destino
    # Uma voz de 1 s, uma pausa de 3 s e mais 1 s de voz, por cima de um som igual do começo ao fim.
    voz = som("voz.wav", "'0.3*sin(2*PI*300*t)*(lt(t,1)+gt(t,4))'", 5)
    video, destino = str(tmp_path / "video.mp4"), str(tmp_path / "pronto.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=90x160:r=10:d=6", "-f", "lavfi", "-i",
                    "aevalsrc=0.02*sin(2*PI*2000*t):s=24000:d=6", "-shortest", video], check=True)
    sobe = narracao.onde_o_fundo_sobe(voz, 6.0, narracao.COMECO_DA_VOZ)
    assert len(sobe) == 1                                # os 0,6 s do fim não chegam a uma pausa
    feito = narracao.comando_da_mistura(video, voz, destino, 6.0, 0.0, 0.0, com_som=True, sobe=sobe)
    assert not subprocess.run(feito, capture_output=True).returncode
    volumes = videos.som_por_janela(destino, janela=0.1)
    # No meio da pausa (2,9 s) e no fim do vídeo (5,7 s), só o fundo toca.
    assert volumes[29] - volumes[57] == pytest.approx(narracao.SOBE_NAS_PAUSAS, abs=0.6)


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
    for regra in ("Sem preço", "Sem marca", "{partes} partes", "{diretrizes}", "gancho", "problema", "solução", "chamada",
                  "uma amiga", "Nada de saúde", "símbolo", "Sem palavra de comercial", "Não diga que comprou", '"mostra"',
                  '"muda"', '"fala"', "{exemplo}", '"de" e "ate"'):
        assert regra in pedido


def test_a_voz_nao_promete_nao_fala_da_marca_e_nao_diz_que_comprou():
    # As três primeiras saíram na narração de uma amostra do servidor, em 24/12/2026.
    for frase, porque in (("Um chinelo com textura que massageia e garante bem-estar.", promessas.PROMETE_SAUDE),
                          ("Tem o símbolo da marca na lateral.", narracao.FALA_DA_MARCA),
                          ("E vai durar no uso diário.", promessas.PROMETE_DEMAIS),
                          ("Chega de dor nas costas!", promessas.PROMETE_SAUDE),
                          ("Relaxa os pés depois do trabalho.", promessas.PROMETE_SAUDE),
                          ("Não rasga nem com o uso.", promessas.PROMETE_DEMAIS),
                          ("Você caminha com segurança mesmo no piso úmido.", promessas.PROMETE_DEMAIS),
                          ("Tudo isso por vinte reais.", narracao.FALA_DE_PRECO),
                          ("Eu comprei e uso todo dia.", narracao.DIZ_QUE_COMPROU),
                          ("Uso direto quando vou na padaria.", narracao.DIZ_QUE_COMPROU),
                          ("Ele dobra sem deformar.", promessas.PROMETE_DEMAIS),
                          ("O solado não deixa o pé escorregar.", promessas.PROMETE_DEMAIS),
                          ("Ele proporciona conforto.", narracao.TOM_DE_COMERCIAL),
                          ("A palmilha tem ranhuras que firmam o passo.", narracao.SO_DESCREVE),
                          ("As tiras são largas e trazem detalhes modernos.", narracao.SO_DESCREVE),
                          ("Na parte de cima aparecem os botões.", narracao.SO_DESCREVE),
                          ("Tem cem mililitros de líquido rosado num frasco de vidro bem bonito.", narracao.SO_DESCREVE),
                          ("A lateral traz o nome escrito em destaque.", narracao.FALA_DA_MARCA),
                          ("Na frente ficam o ano e o nome gravados.", narracao.FALA_DA_MARCA),
                          ("Ajuda a evitar escorregões.", promessas.PROMETE_DEMAIS)):
        assert narracao.por_que_a_voz_nao_diz(frase, "Chinelo slide") == porque, frase
    for frase in ("Sabe aquela gaveta em que você nunca acha nada?", "Logo de manhã, o café sai quentinho.",
                  "Dá pra arrumar tudo sem dor de cabeça.", "Durante a chuva, a roupa seca dentro de casa.",
                  "Não marca a roupa por baixo.", "Pra relaxar no sofá no fim do dia.", "Por fora, a casca é dura.",
                  "Cabe até o celular.", "Ele tem bolso, dá pra levar até o seu celular.", "Toque no produto aqui embaixo.",
                  "Tem dia que a bolsa pesa mais que a gente.", "Tem espaço até pro carregador, você nem precisa de outra bolsa.",
                  "O chato é quando o chinelo aperta o pé ou escorrega no chão molhado."):
        assert narracao.por_que_a_voz_nao_diz(frase, "Chinelo slide") == "", frase
    # O que o produto faz, pelo nome dele, a voz pode dizer; a promessa por cima disso, não.
    assert narracao.por_que_a_voz_nao_diz("Ele massageia o pescoço.", "Massageador de pescoço") == ""
    assert narracao.por_que_a_voz_nao_diz("Ele massageia e alivia a dor.", "Massageador") == promessas.PROMETE_SAUDE
    assert narracao.por_que_a_voz_nao_diz("Ele dura muito.", "Capa durável") == promessas.PROMETE_DEMAIS


CENA, INCOMODO = "Sabe quando você chega e quer tirar o sapato na hora?", "O pé fica preso o dia todo."
BOAS = ["Esse aqui calça num segundo, sem abaixar.", "Molhou no quintal, é só sacudir.", "Vai com a bermuda e com o pijama.",
        "Dá pra levar na mochila da academia."]
CHAMADA = "Toque no produto aqui embaixo."
Parte = narracao.Parte


def _escrita(partes, cena=CENA, incomodo=INCOMODO):
    """A resposta da IA já lida: cada parte é a frase ou (frase, de, ate)."""
    return cena, incomodo, [Parte(*((parte,) if isinstance(parte, str) else parte)) for parte in partes]


def _montada(escrita, palavras, duracao=60.0):
    return narracao.texto_da_fala(narracao.montar_a_fala(escrita, "Chinelo", palavras, duracao))


def test_a_fala_e_montada_so_com_as_frases_que_servem_e_termina_na_chamada():
    partes = ["Ele massageia e garante bem-estar.", BOAS[0], "Tem o símbolo da marca na lateral.", "O solado é largo.", BOAS[1]]
    assert _montada(_escrita(partes), 40, 18.0) == " ".join((CENA, INCOMODO, BOAS[0], BOAS[1], CHAMADA))
    # A que só descreve vai quando faltam outras para encher o vídeo; a promessa e a marca, nunca.
    assert _montada(_escrita(partes), 70) == " ".join((CENA, INCOMODO, BOAS[0], "O solado é largo.", BOAS[1], CHAMADA))
    # A cena com promessa sai; e sem nenhuma parte que sirva, não há fala.
    assert _montada(_escrita(BOAS, cena="Vive com dor nos pés?"), 60).startswith(INCOMODO)
    assert _montada(_escrita(partes[:1]), 60) == "" == _montada(("", "", []), 60)


def test_a_fala_cabe_no_video_e_nao_repete_o_jeito_de_comecar():
    # Em 24/12/2026, a IA escreveu 117 palavras onde cabiam 90, e duas frases da mesma fala começaram com "Dá pra".
    partes = [f"{lugar} ele resolve num instante, sem ninguém ajudar." for lugar in
              ("Na cozinha", "No quarto", "Na sala", "No quintal", "No carro", "Na praia", "Na escola")]
    fala = _montada(_escrita(partes), 60)
    assert narracao.contar_palavras(fala) <= 66 and partes[0] in fala and partes[-1] not in fala and fala.endswith(CHAMADA)
    fala = _montada(_escrita([BOAS[3], "Dá pra lavar no tanque.", BOAS[0]]), 60)
    assert fala == " ".join((CENA, INCOMODO, BOAS[3], BOAS[0], CHAMADA))
    # No vídeo curto, sai o incômodo e, se nem assim cabe uma parte, a cena.
    assert _montada(_escrita(BOAS), 24, 11.0) == " ".join((CENA, BOAS[0], CHAMADA))
    assert _montada(_escrita(BOAS), 11, 7.0) == " ".join((BOAS[0], CHAMADA))


def test_cada_frase_e_dita_com_a_imagem_dela_na_tela():
    # Na amostra de 24/12/2026, a voz disse "essa cor marrom" com o chinelo azul na tela, e "essa escolha verde", com o marrom.
    branco, marrom = ("Esse branquinho vai com tudo.", 0, 5), ("Esse marrom esconde a poeira.", 6, 9)
    azul, verde = ("O azul combina com a sua calça.", 14, 19), ("E o verde alegra o dia de sol.", 20, 24)
    solta = ("Molhou no quintal, é só sacudir.", 8, 9)
    fala = narracao.montar_a_fala(_escrita([branco, marrom, solta, azul, verde]), "Chinelo", 90, 38.9)
    # O branco e o marrom já passaram quando a cena e o incômodo acabam; a que não aponta para a tela pode vir depois.
    assert [parte.fala for parte in fala] == [CENA, INCOMODO, solta[0], azul[0], verde[0], CHAMADA]
    assert [parte.de for parte in fala] == [None, None, 8, 14, 20, None]
    # A que aponta para o que ainda não apareceu também não é dita antes da hora: no fim do vídeo, ela não cabe mais.
    fala = narracao.montar_a_fala(_escrita([solta, ("O rosa, então, é um charme só.", 23, 24)]), "Chinelo", 60, 24.0)
    assert [parte.fala for parte in fala] == [CENA, INCOMODO, solta[0], CHAMADA]


def test_a_voz_espera_a_imagem_de_cada_frase():
    # A cena no começo, o incômodo logo depois, cada parte com a imagem dela na tela e a chamada no fim do vídeo.
    comecos = narracao._quando_comecam([4, 3, 2, 2, 2], [None, None, 9.0, 16.0, None], 30, [None, None, 10.0, 18.0, None])
    assert comecos[0] == 0 and comecos[1] >= 4.35 and 9 <= comecos[2] <= 10 and 14.8 <= comecos[3] <= 18 and comecos[4] == 28
    # A que demora não deixa mais que a ESPERA_MAXIMA de silêncio, ninguém fala por cima da chamada, e sem lugar para todas
    # não há o que espalhar.
    assert narracao._quando_comecam([4, 2, 2], [None, 20.0, None], 30)[1] == 4 + narracao.PAUSA_MAXIMA + narracao.ESPERA_MAXIMA
    assert narracao._quando_comecam([4, 5, 2], [None, 20.0, None], 13)[1:] == [5.65, 11]
    assert narracao._quando_comecam([4, 5, 2], [None, 20.0, None], 11) is None
    # Sem as horas, pausas iguais; e com elas o silêncio que sobra também se reparte: na amostra de 24/12/2026, 7 s dele
    # ficaram todos antes da chamada.
    assert narracao._quando_comecam([2, 2, 2], [None] * 3, 8) == [0.0, 3.0, 6]
    assert narracao._quando_comecam([4, 3, 3, 2], [None, None, 1.0, None], 18, [None, None, 2.0, None]) == [0.0, 6.0, 11.0, 16]


def test_o_segundo_que_a_ia_da_em_qualquer_formato():
    assert [narracao._segundo(v) for v in (12, 12.5, "12", "12s", "0:12", "1:02", "12,5")] == [12, 12.5, 12, 12, 12, 62, 12.5]
    assert [narracao._segundo(v) for v in (None, "", "logo no começo", [3], -1)] == [None] * 5


def _com_respostas(monkeypatch, respostas):
    """A IA responde o que está em respostas, um por pedido; devolve os pedidos."""
    import json

    import api_gemini
    import assistente_shopee_video
    pedidos = []

    async def analisar(video, pedido, imagens=None):
        pedidos.append(pedido)
        resposta = respostas[len(pedidos) - 1]
        return resposta if resposta is None or isinstance(resposta, str) else json.dumps(
            {"cena": CENA, "incomodo": INCOMODO, "partes": [{"mostra": "a imagem", "fala": fala} for fala in resposta]})

    monkeypatch.setattr(api_gemini, "analisar_video_gemini", analisar)
    monkeypatch.setattr(assistente_shopee_video, "ler_diretrizes", lambda: "as diretrizes")
    return pedidos


def _da_fala(monkeypatch, revisar=lambda lugares: None):
    """O que vai ao registro; revisar: a revisão da IA, aqui sem mexer em nada, como a conferência com a imagem e a ligação das frases."""
    anotados = []
    monkeypatch.setattr(edicao_video, "revisar_lugares", revisar)
    monkeypatch.setattr(narracao, "_com_a_imagem", lambda video, nome, escrita, duracao: escrita)
    monkeypatch.setattr(narracao, "ligar_a_fala", lambda fala, *_: fala)
    monkeypatch.setattr(registro_processos, "registrar", lambda robo, processo, resultado, detalhe="", ok=True, **_:
                        anotados.append((processo, resultado, detalhe, ok)))
    return anotados


RUINS = ["Ele massageia e garante bem-estar.", "Tem o símbolo da marca na lateral.", "O solado é largo."]


def test_a_fala_curta_e_pedida_de_novo_com_o_que_faltou_e_as_frases_erradas(monkeypatch):
    anotados = _da_fala(monkeypatch)
    pedidos = _com_respostas(monkeypatch, [[*RUINS, BOAS[0]], BOAS])
    fala = narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55)
    assert fala == " ".join((CENA, INCOMODO, *BOAS, CHAMADA)) and len(pedidos) == 2
    # O 1º pedido leva partes a mais do que cabem; o 2º, quantas palavras serviram e o porquê das outras.
    assert "5 partes, cada uma" in pedidos[0] and "ficou curta" not in pedidos[0]
    assert "a fala ficou curta: servem 30 palavras, e cabem 55." in pedidos[1]
    assert '- "Ele massageia e garante bem-estar." (promete saúde ou bem-estar)' in pedidos[1]
    assert '- "O solado é largo." (só descreve o que a imagem já mostra)' in pedidos[1] and BOAS[0] not in pedidos[1]
    # O registro só traz números e os porquês fixos, nunca a fala.
    assert anotados == [(narracao.PROCESSO_DA_FALA, narracao.FALA_REFEITA, "6 de 6 frases servem: fala da marca ou do símbolo "
                         "dela, promete saúde ou bem-estar, só descreve o que a imagem já mostra", True)]


def test_no_trecho_em_que_ninguem_fala_a_ia_conta_o_que_aparece_ali(monkeypatch):
    # Na amostra de 24/12/2026, a voz parou aos 26 s e só voltou na chamada, aos 39.
    import json

    def resposta(*partes):
        return json.dumps({"cena": CENA, "incomodo": INCOMODO,
                           "partes": [{"de": de, "ate": ate, "fala": fala} for fala, de, ate in partes]})

    _da_fala(monkeypatch)
    comeco = [(BOAS[0], 7, 11), (BOAS[1], 11, 14), (BOAS[2], 14, 18), ("Na escada, ele segura no degrau.", 18, 21)]
    fim = [("Dobra inteiro na mão, de tão molinho.", 26, 30), ("A sola vai do quintal pra rua.", 31, 35)]
    pedidos = _com_respostas(monkeypatch, [resposta(*comeco), resposta(("Outra frase do começo.", 8, 12), *fim)])
    fala = narracao.montar_a_fala(narracao.escrever_a_fala("v.mp4", "Chinelo", 38.9, 90), "Chinelo", 90, 38.9)
    # Da 2ª resposta entram só as partes do trecho calado, na hora delas; a do começo repetiria a 1ª.
    assert [parte.fala for parte in fala] == [CENA, INCOMODO, *(parte[0] for parte in (*comeco, *fim)), CHAMADA]
    assert len(pedidos) == 2 and "Ninguém fala do segundo " in pedidos[1] and " ao 36: conte" in pedidos[1]
    assert narracao.silencios(fala, 38.9) == []
    # A fala sem um silêncio longo não é pedida de novo.
    pedidos = _com_respostas(monkeypatch, [resposta(*comeco, *fim)])
    narracao.escrever_a_fala("v.mp4", "Chinelo", 38.9, 90)
    assert len(pedidos) == 1


def test_a_fala_passa_pela_revisao_antes_da_voz(monkeypatch):
    # A amostra de 24/12/2026: "Os fios caem no pente e parecem que nunca passam daquele tamanho".
    vistos = []

    def revisar(lugares):
        for frase, chave, maximo in lugares:
            vistos.append(frase[chave])
            assert maximo > len(frase[chave])
            frase[chave] = frase[chave].replace("parecem que", "parece que")
    _da_fala(monkeypatch, revisar)
    errada = "Eles parecem que nunca passam daquele tamanho."
    _com_respostas(monkeypatch, [[errada, *BOAS]])
    fala = narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55)
    assert "Eles parece que nunca passam daquele tamanho." in fala and errada not in fala
    assert vistos == [CENA, INCOMODO, errada, *BOAS]
    # Sem o incômodo, a revisão não recebe a frase vazia, e a hora de cada parte fica.
    partes = [narracao.Parte("Elas parecem que somem.", 3.0, 5.0)]
    assert narracao._revisada((CENA, "", partes)) == (CENA, "", [narracao.Parte("Elas parece que somem.", 3.0, 5.0)])
    assert vistos[-2:] == [CENA, "Elas parecem que somem."]


def test_a_voz_nao_fala_do_que_nao_esta_na_tela(monkeypatch):
    # A amostra das 15h11 de 24/12/2026: "Tem esse tônico para borrifar" com o shampoo e a máscara na tela.
    import estilos_da_edicao
    anotados, vistos, respostas = [], [], {}
    monkeypatch.setattr(registro_processos, "registrar", lambda robo, processo, resultado, detalhe="", ok=True, **_:
                        anotados.append((processo, resultado, detalhe)))
    monkeypatch.setattr(estilos_da_edicao, "ver_as_imagens",
                        lambda video, momentos, duracao, pedido: vistos.append((momentos, pedido)) or respostas.get("ia"))
    Parte = narracao.Parte
    tonico, mascara = Parte("Esse tônico você borrifa depois do banho.", 8, 12), Parte("Dá pra deixar no banho e enxaguar.", 12, 16)
    caixa, solta = Parte("Vem tudo na mesma caixa.", 16, 19), Parte("Cabe na prateleira do box.")
    ruim = Parte("O frasco grande dura meses.", 3, 6)
    escrita = (CENA, INCOMODO, [ruim, tonico, mascara, caixa, solta])
    respostas["ia"] = {"1": {"combina": False, "outra": "Ele cresce o cabelo."},
                       "2": {"combina": False, "so_ali": True, "outra": "O shampoo você deixa agir enquanto canta no banho."},
                       "3": {"combina": True, "so_ali": True}, "4": {"combina": True, "so_ali": False}}
    cena, incomodo, partes = narracao._com_a_imagem("v.mp4", "Kit", escrita, 20.0)
    # A nova que promete não entra; a sem hora e as que combinam ficam, e a hora de cada uma também.
    assert (cena, incomodo) == (CENA, INCOMODO) and partes == [
        Parte("O shampoo você deixa agir enquanto canta no banho.", 8, 12, True), mascara._replace(so_ali=True), caixa, solta]
    assert vistos[0][0] == [(3, 6), (8, 12), (12, 16), (16, 19)] and '2. "Esse tônico você borrifa' in vistos[0][1]
    assert "prateleira" not in vistos[0][1]
    assert anotados == [(narracao.PROCESSO_DA_IMAGEM, "conferida", "1 trocada(s) e 1 tirada(s) de 4")]
    for sem, porque in (({}, "sem a resposta da IA"), (None, "sem os quadros")):
        respostas["ia"] = sem
        assert narracao._com_a_imagem("v.mp4", "Kit", escrita, 20.0) == escrita
        assert anotados[-1] == (narracao.PROCESSO_DA_IMAGEM, "sem a conferência", porque)
    assert narracao._com_a_imagem("v.mp4", "Kit", (CENA, "", [solta]), 20.0) == (CENA, "", [solta]) and len(vistos) == 3


def test_a_parte_que_so_vale_com_aquilo_na_tela_nao_e_dita_depois():
    # O tônico saiu da tela aos 5 s, e a voz só chegaria nele aos 9.
    tonico = narracao.Parte("Esse você borrifa depois do banho.", 3, 5)
    seguinte = narracao.Parte("Depois é só deixar agir.", 9, 13)
    assert narracao._na_hora([CENA, INCOMODO], [tonico, seguinte], 60, 30.0) == [tonico, seguinte]
    assert narracao._na_hora([CENA, INCOMODO], [tonico._replace(so_ali=True), seguinte], 60, 30.0) == [seguinte]


def test_com_frases_que_bastam_a_ia_nao_e_chamada_de_novo(monkeypatch):
    anotados = _da_fala(monkeypatch)
    pedidos = _com_respostas(monkeypatch, [[*RUINS, *BOAS]])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55) == " ".join((CENA, INCOMODO, *BOAS, CHAMADA))
    assert len(pedidos) == 1 and anotados[-1][1] == narracao.FALA_ESCOLHIDA and anotados[-1][2].startswith("6 de 9 frases")
    pedidos = _com_respostas(monkeypatch, [BOAS])
    narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55)
    assert len(pedidos) == 1 and anotados[-1] == (narracao.PROCESSO_DA_FALA, narracao.FALA_CERTA, "6 de 6 frases servem", True)
    # A 2ª resposta pior não toma o lugar da 1ª, e a IA fora do ar não é chamada de novo.
    pedidos = _com_respostas(monkeypatch, [BOAS[:1], None])
    assert BOAS[0] in narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55) and len(pedidos) == 2
    pedidos = _com_respostas(monkeypatch, [None])
    assert narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55) == "" and len(pedidos) == 1


# --- A cena do começo leva ao que sobrou da fala (01/01/2027) ---

DOS_POTES = [narracao.Parte("Imagina guardar comida na geladeira e ficar tudo misturado."),
             narracao.Parte("O material liso facilita a limpeza no dia a dia.", 4, 9, True), narracao.Parte(CHAMADA)]
ESCRITA_DOS_POTES = (DOS_POTES[0].fala, "Você abre três potes até achar o arroz.", [DOS_POTES[1]])
SOZINHA = [narracao.Parte("O papel alumínio também encaixa direitinho na mesma caixa.", 2, 8), narracao.Parte(CHAMADA)]
BOA_CENA = "Sabe quando a gordura do pote não sai nem com esponja?"


def _ligando(monkeypatch, *respostas, fala=DOS_POTES, escrita=ESCRITA_DOS_POTES, nome="Kit 10 Marmitas"):
    """(a fala de ligar_a_fala, os pedidos à IA, o que foi ao registro, o diário), com a IA dando uma resposta por pedido."""
    import json

    import api_gemini
    pedidos, anotados, diario = [], [], []

    async def gerar(pedido, **_):
        pedidos.append(pedido)
        resposta = respostas[len(pedidos) - 1]
        if isinstance(resposta, Exception):
            raise resposta
        return resposta if resposta is None or isinstance(resposta, str) else json.dumps(resposta)

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    monkeypatch.setattr(narracao, "_revisada", lambda escrita: escrita)
    monkeypatch.setattr(registro_processos, "registrar", lambda robo, processo, resultado, detalhe="", ok=True, **_:
                        anotados.append((processo, resultado, detalhe, ok)))
    return narracao.ligar_a_fala(fala, escrita, nome, diario), pedidos, anotados, diario


def _cena(texto):
    return {"precisa": "achar a comida", "resolve": "lavar sem esforço", "liga": False, "cena": texto}


def test_a_cena_que_nao_leva_ao_resto_da_lugar_a_outra_antes_de_a_voz_ler(monkeypatch):
    # A narração de um vídeo de 01/01/2027: caiu a frase que ligava a geladeira bagunçada ao pote.
    fala, pedidos, anotados, diario = _ligando(monkeypatch, _cena(BOA_CENA))
    # A frase da imagem, já conferida com ela, não muda: nem o texto, nem a hora.
    assert fala == [narracao.Parte(BOA_CENA), *DOS_POTES[1:]] and narracao.texto_da_fala(fala).endswith(CHAMADA)
    assert anotados == [(narracao.PROCESSO_DA_LIGACAO, narracao.LIGADA, "", None)]
    assert diario == [(" ".join(parte.fala for parte in DOS_POTES[:2]), f"{BOA_CENA} {DOS_POTES[1].fala}", narracao.LIGADA)]
    assert "CENA: Imagina guardar comida na geladeira e ficar tudo misturado." in pedidos[0]
    assert "\n1. O material liso facilita a limpeza no dia a dia.\n" in pedidos[0] and "\n2." not in pedidos[0]
    assert CHAMADA not in pedidos[0] and "- uma frase só, com até 11 palavras" in pedidos[0] and len(pedidos) == 1
    # Com o incômodo também na fala, os dois dão lugar à cena nova, em até duas frases.
    inteira = [DOS_POTES[0], narracao.Parte(ESCRITA_DOS_POTES[1]), *DOS_POTES[1:]]
    fala, pedidos, *_ = _ligando(monkeypatch, _cena(BOA_CENA), fala=inteira)
    assert fala == [narracao.Parte(BOA_CENA), *DOS_POTES[1:]] and "uma ou duas frases, com até 19 palavras" in pedidos[0]


def test_a_fala_que_ja_se_liga_e_a_que_a_ia_nao_acerta_ficam_como_estavam(monkeypatch):
    for resposta, como, porque in (
            ({"liga": True}, narracao.JA_LIGAVA, ""), (None, narracao.FICOU_COMO_ESTAVA, "sem a resposta da IA"),
            (RuntimeError("fora"), narracao.FICOU_COMO_ESTAVA, "sem a resposta da IA"),
            ('{"liga": fal', narracao.FICOU_COMO_ESTAVA, "sem a resposta da IA"),
            ({"liga": "talvez"}, narracao.FICOU_COMO_ESTAVA, "sem a resposta da IA")):
        fala, pedidos, anotados, diario = _ligando(monkeypatch, resposta)
        assert fala == DOS_POTES and anotados == [(narracao.PROCESSO_DA_LIGACAO, como, porque, None)], resposta
        assert diario[0][2] == (porque or como) and len(pedidos) == 1
    # Sem frase nenhuma além da chamada, não há o que ligar.
    assert _ligando(monkeypatch, fala=[])[:3] == ([], [], [])


@pytest.mark.parametrize("cena, porque", [
    ("", "sem a frase nova"), (CHAMADA, "sem a frase nova"),
    ("Sabe quando o pote some justo na hora de guardar a comida que sobrou?", "passa de 11 palavras"),
    ("Sabe quando a comida daqui fica com essa cor marrom?", "aponta para a tela na hora errada"),
    ("O material velho junta gordura no pote.", "começa igual a outra frase"),
    ("Comprei e nunca mais sofri com a louça.", f"{narracao.NAO_SE_DIZ}: {narracao.DIZ_QUE_COMPROU}"),
    (narracao.EXEMPLOS_DA_LIGACAO[1][1], f"{narracao.NAO_SE_DIZ}: {narracao.COPIA_O_EXEMPLO}")])
def test_a_cena_que_nao_serve_e_pedida_mais_uma_vez_com_o_porque(monkeypatch, cena, porque):
    fala, pedidos, anotados, _diario = _ligando(monkeypatch, _cena(cena), _cena(BOA_CENA))
    assert fala[0].fala == BOA_CENA and anotados[0][1] == narracao.LIGADA
    assert "Você já respondeu uma vez" not in pedidos[0] and f"e ela não serve: {porque}. Escreva outra." in pedidos[1]
    # Errando de novo, fica a de antes, e o registro diz por quê.
    fala, pedidos, anotados, diario = _ligando(monkeypatch, _cena(cena), _cena(cena))
    assert fala == DOS_POTES and len(pedidos) == 2 and diario[0][2] == porque
    assert anotados == [(narracao.PROCESSO_DA_LIGACAO, narracao.FICOU_COMO_ESTAVA, porque, None)]


def test_a_frase_que_sobra_sozinha_se_entende_sem_as_outras(monkeypatch):
    dela = {"fala": SOZINHA, "escrita": ("", "", [SOZINHA[0]]), "nome": "Cortador de papel filme"}
    fala, pedidos, *_ = _ligando(monkeypatch, _cena("Cabe nesta caixa até o papel alumínio."),
                                 _cena("Até o papel alumínio encaixa direitinho na mesma caixa."), **dela)
    # "nesta" aponta para a tela, e a frase de antes não apontava; a outra serve, na mesma hora.
    assert fala == [narracao.Parte("Até o papel alumínio encaixa direitinho na mesma caixa.", 2, 8), SOZINHA[1]]
    assert "Nada é dito antes da frase 1" in pedidos[0] and "CENA:" not in pedidos[0] and "aponta para a tela" in pedidos[1]
    # A frase da imagem pode começar pelo produto, o que na cena não vale.
    fala = _ligando(monkeypatch, _cena("A caixa é de papel filme e de papel alumínio."), **dela)[0]
    assert fala[0].fala == "A caixa é de papel filme e de papel alumínio."


def test_a_cena_nova_passa_pela_revisao_e_so_fica_revisada_se_ainda_serve(monkeypatch):
    errada, certa = "Sabe quando a gordura do pote não saem nem com esponja?", BOA_CENA
    for revisada, fica in ((certa, certa), ("Comprei um pote novo.", errada)):
        import json

        import api_gemini

        async def gerar(pedido, **_):
            return json.dumps(_cena(errada))
        monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
        monkeypatch.setattr(narracao, "_revisada", lambda escrita, outra=revisada: (outra, "", []))
        monkeypatch.setattr(registro_processos, "registrar", lambda *_a, **_k: None)
        assert narracao.ligar_a_fala(DOS_POTES, ESCRITA_DOS_POTES, "Kit")[0].fala == fica


def test_a_prova_diz_as_soltas_que_a_ia_liga_e_as_boas_que_ela_deixa(monkeypatch, capsys):
    import json

    import api_gemini

    async def gerar(pedido, **_):
        if "processador" in pedido or "rolinho" in pedido:
            return '{"liga": true}'
        return json.dumps(_cena("Mesmo o papel alumínio cabe." if "papel filme" in pedido else "Quem nunca passou por isso?"))

    monkeypatch.setattr(api_gemini, "gerar_texto_gemini", gerar)
    monkeypatch.setattr(narracao, "_revisada", lambda escrita: escrita)
    monkeypatch.setattr(registro_processos, "registrar", lambda *_a, **_k: None)
    assert edicao_video.main(["textos-amostras", "fala"]) == 0
    log = capsys.readouterr().out
    assert "Amostra da ligação: 4 de 4 soltas ligadas e 2 de 3 boas como estavam" in log
    assert "Ligação (Mini processador de alho, boa): já ligava\n" in log
    assert "Ligação (Cortador de papel filme, solta): ligada: Mesmo o papel alumínio cabe.\n" in log
    assert "Ligação (Copo térmico com canudo, solta): ligada: Quem nunca passou por isso? A cor vermelha destaca bastante." in log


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


def test_a_fala_longa_demais_perde_frases_sem_outro_pedido_a_ia(monkeypatch, tmp_path):
    pedidos, diario = [], []

    def escrever(video, nome, duracao, palavras):
        pedidos.append(palavras)
        return _escrita(BOAS)

    def falar(kokoro, texto, voz, destino, velocidade=1.0):
        open(destino, "wb").write(b"w")
        return len(texto.split()) * 0.55 / velocidade

    monkeypatch.setattr(narracao, "escrever_a_fala", escrever)
    monkeypatch.setattr(narracao, "falar", falar)
    fala, gravadas, porque = narracao._falas_que_cabem(None, [("mulher", "pf_dora"), ("homem", "pm_alex")], "v.mp4",
                                                       "Chinelo", 16.0, str(tmp_path), None, diario)
    assert len(pedidos) == 1 and porque == ""
    assert narracao.texto_da_fala(fala) == " ".join((CENA, INCOMODO, BOAS[0], CHAMADA))
    # O diário do caderno: tudo o que a IA escreveu e, em cada tentativa, a fala que ficou.
    assert diario[0] == [CENA, INCOMODO, *BOAS] and len(diario) == 3
    assert diario[2][0] == " ".join((CENA, INCOMODO, BOAS[0])) and len(diario[1][0]) > len(diario[2][0])
    assert [rotulo for rotulo, _wav, _segundos, _v in gravadas] == ["mulher", "homem"]
    assert all(os.path.exists(wav) and segundos <= 15.0 for _rotulo, wav, segundos, _v in gravadas)


def test_a_ia_separa_o_que_a_imagem_mostra_do_que_a_amiga_diz():
    # A voz lê só a "fala" de cada parte, sem a chamada que a IA escreve mesmo assim, e nunca as chaves do JSON.
    resposta = ('```json\n{"cena": "Sabe aquela gaveta que você abre e já desiste?", "incomodo": "Tudo misturado", "partes": ['
                '{"de": 4, "ate": "9s", "mostra": "seis divisórias", "muda": "acha rápido", "fala": "Cada coisa no seu canto."}, '
                '{"mostra": "encaixe"}, {"mostra": "a mão puxa", "fala": "Clique no produto e leve."}]}\n```')
    assert narracao.frases_da_resposta(resposta) == (
        "Sabe aquela gaveta que você abre e já desiste?", "Tudo misturado.", [Parte("Cada coisa no seu canto.", 4, 9)])
    # O JSON pela metade não vira fala; o texto corrido, sim; e a decoração com "um toque na sala" não é a chamada.
    assert narracao.frases_da_resposta('{"cena": "Sabe aquela gaveta') == ("", "", [])
    assert narracao.frases_da_resposta("Que frio! A sala fica vazia. Dá um toque na sala. Toque no produto.") == (
        "Que frio!", "A sala fica vazia.", [Parte("Dá um toque na sala.")])
    assert narracao.frases_da_resposta(None) == ("", "", []) == narracao.frases_da_resposta('{"partes": "x"}')


class _KokoroDeMentira:
    """Uma voz de mentira: 0,3 s de som por palavra (por_palavra, em amostras), a 100 amostras por segundo."""

    def __init__(self, vozes=("pf_dora",), por_palavra=30):
        self.vozes, self.lidas, self.por_palavra = list(vozes), [], por_palavra

    def get_voices(self):
        return self.vozes

    def create(self, texto, voice, speed, lang):
        self.lidas.append(texto)
        return [0.5] * int(len(texto.split()) * self.por_palavra / speed), 100


def test_a_voz_curta_se_espalha_ate_o_fim_do_video(monkeypatch, tmp_path):
    frases = ["Cansado de chinelo pesado?", "Este aqui é leve e macio.", "Não escorrega em casa.", CHAMADA]
    fala = [Parte(frases[0]), Parte(" ".join(frases[1:3])), Parte(CHAMADA)]
    kokoro = _KokoroDeMentira()
    segundos, tempos = narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), 20.0)
    assert kokoro.lidas == frases and len(tempos) == 4
    pausas = [round(b[0] - a[1], 2) for a, b in zip(tempos, tempos[1:])]
    # As pausas do meio não passam do máximo, e a chamada acaba onde a voz pode acabar.
    assert pausas[:2] == [narracao.PAUSA_MAXIMA] * 2 and pausas[2] >= narracao.PAUSA_MAXIMA
    assert round(tempos[-1][1], 1) == round(narracao.tempo_para_a_voz(20.0), 1) == round(segundos, 1)
    # Com pouca sobra, a pausa é a que cabe; sem sobra para as pausas ou com uma frase só, fica a voz de antes.
    voz = sum(fim - comeco for comeco, fim in tempos)
    _segundos, tempos = narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), voz + 1.0 + 3.0)
    assert [round(b[0] - a[1], 1) for a, b in zip(tempos, tempos[1:])] == [1.0, 1.0, 1.0]
    assert narracao.espalhar_a_voz(kokoro, fala, "pf_dora", str(tmp_path / "v.wav"), voz + 1.0) is None
    assert narracao.espalhar_a_voz(kokoro, [Parte("Uma frase só.")], "pf_dora", str(tmp_path / "v.wav"), 20.0) is None
    # Com a hora da imagem, a frase espera por ela; e a fala que só passa um pouco é lida mais rápido, para caber.
    na_hora = [Parte(frases[0]), Parte(frases[1], 5.0, 9.0), Parte(CHAMADA)]
    _segundos, tempos = narracao.espalhar_a_voz(kokoro, na_hora, "pf_dora", str(tmp_path / "v.wav"), 20.0)
    assert round(tempos[1][0], 2) == round(5.0 - narracao.COMECO_DA_VOZ - narracao.ADIANTA, 2)
    _segundos, tempos = narracao.espalhar_a_voz(kokoro, na_hora, "pf_dora", str(tmp_path / "v.wav"), 5.9)
    assert tempos[-1][1] <= 4.95 and all(b[0] > a[1] for a, b in zip(tempos, tempos[1:]))


def test_a_voz_le_cada_frase_uma_vez_so_em_cada_velocidade(monkeypatch, tmp_path):
    # A voz é a parte mais demorada do vídeo pedido na hora: a conta de se ela cabe, a voz inteira e a espalhada pelo vídeo
    # usam a mesma leitura; a que não cabe é lida de novo uma vez, na velocidade em que ela cabe.
    frases = ["Cansado de chinelo pesado?", "Este aqui é leve e macio.", "E calça bem rapidinho.", CHAMADA]
    monkeypatch.setattr(narracao, "escrever_a_fala", lambda *a, **k: (frases[0], "", [Parte(" ".join(frases[1:3]))]))
    monkeypatch.setattr(narracao, "misturar_para_postar", lambda *a: True)
    for duracao, por_palavra, leituras in ((20.0, 30, 1), (9.0, 40, 2)):
        de_mentira = _KokoroDeMentira(por_palavra=por_palavra)
        monkeypatch.setattr(narracao, "_kokoro", lambda: narracao._UmaVezSo(de_mentira))
        porque, detalhe = narracao._narrar("v.mp4", "Chinelo", duracao, True, str(tmp_path / "n.mp4"), str(tmp_path))
        assert porque == "" and sorted(de_mentira.lidas) == sorted(frases * leituras), detalhe
    # A pausa entre as frases entra na voz inteira.
    kokoro = _KokoroDeMentira()
    um = narracao.falar(kokoro, frases[0], "pf_dora", str(tmp_path / "1.wav"))
    dois = narracao.falar(kokoro, " ".join(frases[1:3]), "pf_dora", str(tmp_path / "2.wav"))
    todas = narracao.falar(kokoro, " ".join(frases[:3]), "pf_dora", str(tmp_path / "3.wav"))
    assert round(todas - um - dois, 2) == narracao.PAUSA_DA_VOZ


def test_as_frases_sao_lidas_duas_por_vez_com_os_fonemas_um_de_cada_vez():
    # A biblioteca dos fonemas não aceita dois pedidos juntos, e a voz (o arquivo delas é um zip) é aberta uma vez, antes.
    import threading
    juntas, agora, trava, encontro = [], [0], threading.Lock(), threading.Barrier(narracao.FRASES_POR_VEZ)

    class Kokoro:
        def __init__(self):
            self.tokenizer, self.fonemas, self.pedidos = self, [], []

        def phonemize(self, frase, lang):
            assert threading.current_thread() is threading.main_thread()
            self.fonemas.append(frase)
            return f"/{frase}/"

        def get_voice_style(self, nome):
            return f"estilo de {nome}"

        def create(self, texto, voice, speed, lang, is_phonemes=False):
            self.pedidos.append((texto, voice, is_phonemes))
            if not is_phonemes:
                return [1.0] * 10, 100
            with trava:
                agora[0] += 1
                juntas.append(agora[0])
            encontro.wait(5)
            with trava:
                agora[0] -= 1
            return [0.5] * 20, 100

    kokoro = Kokoro()
    voz = narracao._UmaVezSo(kokoro)
    frases = ["um.", "dois.", "três.", "quatro.", "um."]
    sons = narracao._ler_as_frases(voz, frases, "pf_dora", 1.0)
    assert [len(som) for som, _taxa in sons] == [20] * 5 and max(juntas) == narracao.FRASES_POR_VEZ
    assert kokoro.fonemas == frases[:4]
    assert sorted(kokoro.pedidos) == sorted((f"/{frase}/", "estilo de pf_dora", True) for frase in frases[:4])
    # Lidas, elas não são lidas de novo; e a leitura junta que falha dá lugar à de uma por vez.
    narracao._ler_as_frases(voz, frases, "pf_dora", 1.0)
    assert len(kokoro.pedidos) == 4
    kokoro.get_voice_style = None
    assert [len(som) for som, _taxa in narracao._ler_as_frases(voz, frases[:2], "pf_dora", 1.1)] == [10, 10]


def test_a_legenda_da_voz_espalhada_vai_no_tempo_de_cada_frase(monkeypatch, tmp_path):
    video = _video_sem_fala(monkeypatch, tmp_path, duracao=20.0)
    destino = str(tmp_path / "narrado.mp4")
    fala = "Cansado de chinelo pesado? Este aqui é leve e macio. Toque no produto aqui embaixo."

    def misturar(video, wav, destino, duracao, mudo):
        open(destino, "wb").write(b"narrado")
        return True

    monkeypatch.setattr(narracao, "_kokoro", _KokoroDeMentira)
    monkeypatch.setattr(narracao, "escrever_a_fala", lambda *a, **k: ("Cansado de chinelo pesado?", "", [
        Parte("Este aqui é leve e macio.")]))
    monkeypatch.setattr(narracao, "misturar_para_postar", misturar)
    assert narracao.narrar_para_postar(video, "Chinelo", destino) == narracao.COM_A_VOZ
    legendas = narracao.legendas_do_roteiro(destino)
    assert [frase for _i, _f, frase in legendas] == narracao.frases_da_fala(fala)
    assert legendas[0] == (0.4, 1.6, "Cansado de chinelo pesado?")
    assert legendas[1][0] == round(1.6 + narracao.PAUSA_MAXIMA, 2) and legendas[2][1] == 19.4
    assert _registros() == [(narracao.NARRADO, "15 palavra(s) em 5 s de fala, num vídeo de 20 s, velocidade 1.00, com "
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
        [Parte("Quer cuidar dos fios?"), Parte("Esse kit traz tudo!")], [("mulher", "m.wav", 8.0, 1.0)], ""))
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
        narracao.guardar_o_roteiro(arquivo, "Uma fala.", 2.0, None, [[CENA, INCOMODO], (CENA, "", "já ligava")])
    assert len(narracao._roteiros) == narracao.ROTEIROS_GUARDADOS
    # O que a IA escreveu vai ao caderno da edição, para eu ver a frase que caiu; o vídeo que não foi narrado aqui não tem.
    assert narracao.escrita_do_roteiro(arquivo) == [[CENA, INCOMODO], (CENA, "", "já ligava")]
    assert narracao.escrita_do_roteiro(destino) == [] == narracao.escrita_do_roteiro("nao_existe.mp4")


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

    def falas(kokoro, vozes, video, nome, duracao, pasta, etapas=None, diario=None):
        vozes_pedidas.append(vozes)
        return [Parte("uma fala " * 6)], [("mulher", "f.wav", 8.4, 1.05)], ""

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
    monkeypatch.setattr(narracao.videos, "som_por_janela", lambda caminho, janela: [])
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
        assert "volume=-14.0dB" in comandos[0][comandos[0].index("-filter_complex") + 1].split("[2:a]")[1]
    # O som que não dá para medir iria no volume cheio, por cima da voz: a mistura não sai.
    comandos, musicas, destino = _mistura(monkeypatch, tmp_path, {})
    assert not narracao.misturar_para_postar("v.mp4", "f.wav", destino, 12.0, mudo=False)
    assert comandos == []


def test_a_edicao_fica_sabendo_o_que_toca_por_baixo_da_narracao(monkeypatch, tmp_path):
    video, musica = str(tmp_path / "v.mp4"), str(tmp_path / "musica_calma.m4a")
    for caminho in (video, musica):
        with open(caminho, "wb") as arquivo:
            arquivo.write(b"um som")
    sobe = [(3.0, 4.0)]
    monkeypatch.setattr(narracao, "onde_o_fundo_sobe", lambda voz, duracao, comeca: sobe if (voz, duracao, comeca) == (
        "f.wav", 12.0, narracao.COMECO_DA_VOZ) else 1 / 0)
    comandos, _musicas, destino = _mistura(monkeypatch, tmp_path, {video: -20.0, musica: -16.0, "f.wav": -16.0})
    import edicao_video
    monkeypatch.setattr(edicao_video, "musicas_de_fundo", lambda *a, **k: [("calma", musica)])
    # O mudo: a nossa, do ponto em que ela começa no vídeo, 14 dB mais baixa.
    assert narracao.misturar_para_postar(video, "f.wav", destino, 12.0, mudo=True)
    assert videos.fundo_da_voz(destino) == (musica, videos.comeco_depois_da_abertura(musica), -14.0, True)
    # O que tem o som dele: o próprio, 10 dB mais baixo.
    assert narracao.misturar_para_postar(video, "f.wav", destino, 12.0, mudo=False)
    assert videos.fundo_da_voz(destino) == (video, 0.0, -10.0, False)
    # Nos dois, o fundo sobe onde a voz para.
    assert all(videos.volume_nos_trechos(sobe, narracao.SOBE_NAS_PAUSAS, narracao.RAMPA_DA_PAUSA) in c[c.index("-filter_complex") + 1]
               for c in comandos)
    # Só a imagem mudou: o que se sabe do som anda com ela. Sem o arquivo no disco, não se sabe nada.
    outro = str(tmp_path / "outro.mp4")
    with open(outro, "wb") as arquivo:
        arquivo.write(b"a mesma voz, outra imagem")
    videos.mesmo_som(destino, outro)
    assert videos.fundo_da_voz(outro) == (video, 0.0, -10.0, False)
    os.remove(video)
    assert videos.fundo_da_voz(outro) is None and videos.fundo_da_voz(str(tmp_path / "nenhum.mp4")) is None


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
        assert all(len(parte) == 3 for parte in partes)
        for frase in (cena, incomodo, *(parte[-1] for parte in partes)):
            monkeypatch.setattr(narracao, "_frases_dos_exemplos", set)
            assert narracao.por_que_a_voz_nao_diz(frase) == "", frase
            assert 4 <= narracao.contar_palavras(frase) <= 16 and frase[-1] in ".?", frase
            monkeypatch.undo()
    # A 2ª fala do mesmo vídeo segue o exemplo da 1ª, e a vez da voz não muda com o sorteio.
    _da_fala(monkeypatch)
    pedidos = _com_respostas(monkeypatch, [RUINS, BOAS])
    narracao.roteiro_do_tamanho("v.mp4", "Chinelo", 24.0, 55)
    usados = [[exemplo[0] for exemplo in narracao.EXEMPLOS_DA_VOZ if exemplo[1] in pedido] for pedido in pedidos]
    assert len(usados[0]) == 1 and usados[0] == usados[1] and usados[0][0] in pedidos[0]
    assert narracao.tirar_a_vez() == narracao.COM_A_VOZ

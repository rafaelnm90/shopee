"""narracao_shopee_video: as amostras da narração por voz de IA nos vídeos sem fala (P353 1)."""
import os
import wave

import narracao_shopee_video as narracao


def test_a_fala_da_ia_fica_so_com_o_que_o_locutor_le():
    bruta = ('1. Gancho: Seu café esfria rápido? ☕\n2) Problema: — o calor vai embora!\n'
             '- Solução: "Essa garrafa segura o calor." #achadinhos\nChamada: Toque no produto aqui embaixo.')
    assert narracao.limpar_a_fala(bruta) == ("Seu café esfria rápido?, o calor vai embora! Essa garrafa segura o "
                                             "calor. Toque no produto aqui embaixo.")
    assert narracao.limpar_a_fala(None) == ""


def test_o_tamanho_da_fala_cabe_no_video():
    assert narracao.palavras_que_cabem(10) == 20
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
    for regra in ("Sem preço", "Sem marca", "Toque no produto aqui embaixo.", "{palavras} palavras",
                  "{diretrizes}", "gancho", "problema", "solução", "chamada"):
        assert regra in pedido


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

    def roteiro(video, nome, duracao, palavras):
        pedidos.append(palavras)
        return " ".join(["palavra"] * (30 if len(pedidos) == 1 else 12))

    def falar(kokoro, texto, voz, destino, velocidade=1.0):
        open(destino, "wb").write(b"w")
        return len(texto.split()) * 0.5 / velocidade

    monkeypatch.setattr(narracao, "roteiro", roteiro)
    monkeypatch.setattr(narracao, "falar", falar)
    fala, gravadas = narracao._falas_que_cabem(None, [("mulher", "pf_dora"), ("homem", "pm_alex")], "v.mp4", "Nome",
                                               10.0, str(tmp_path))
    assert len(pedidos) == 2 and pedidos[1] < pedidos[0]
    assert len(fala.split()) == 12
    assert [(rotulo, round(segundos, 1)) for rotulo, _wav, segundos, _v in gravadas] == [("mulher", 6.0),
                                                                                            ("homem", 6.0)]
    assert all(os.path.exists(wav) for _rotulo, wav, _segundos, _v in gravadas)


def test_sem_acao_conhecida_mostra_o_uso():
    assert narracao.main([]) == 2

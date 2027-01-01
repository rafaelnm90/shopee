import random

import visualizacoes_shopee_video as vsv


def _imagem(semente, tamanho=(358, 470)):
    from PIL import Image
    gerador = random.Random(semente)
    pequena = Image.new("L", (12, 12))
    pequena.putdata([gerador.randrange(256) for _ in range(144)])
    return pequena.resize(tamanho).convert("RGB")


def test_marca_e_a_mesma_para_a_mesma_capa_e_outra_para_outra():
    caixa = (0, 0, 358, 470)
    marca = vsv.marca_da_capa(_imagem(1), caixa)
    assert len(marca) == 16 and vsv.diferenca(marca, vsv.marca_da_capa(_imagem(1), caixa)) == 0
    assert vsv.diferenca(marca, vsv.marca_da_capa(_imagem(2), caixa)) > vsv.MARCA_PARECIDA
    # O número de visualizações embaixo e o selo Fixado em cima ficam fora da marca: o mesmo
    # vídeo com outro número tem a mesma marca.
    from PIL import ImageDraw
    com_numero = _imagem(1)
    desenho = ImageDraw.Draw(com_numero)
    desenho.rectangle((10, 440, 200, 465), fill="white")
    desenho.rectangle((10, 5, 120, 40), fill="white")
    assert vsv.marca_da_capa(com_numero, caixa) == marca
    # A mesma capa um pouco menor (outra tela) continua parecida.
    menor = _imagem(1, (300, 394))
    assert vsv.diferenca(marca, vsv.marca_da_capa(menor, (0, 0, 300, 394))) <= vsv.MARCA_PARECIDA
    # A capa que ainda não carregou (uma cor só) não tem marca.
    from PIL import Image
    assert vsv.marca_da_capa(Image.new("RGB", (358, 470), (90, 90, 90)), caixa) is None


def test_casar_fica_com_a_marca_mais_parecida_e_desempata_pelo_mais_novo():
    a, b = "0" * 16, "f" * 16
    quase_a = "0" * 15 + "3"
    quadros = [(quase_a, 10), (a, 20), (b, 30), (None, 40), (a, None)]
    procurados = [("novo", a), ("velho", a), ("outro", "0f" * 8)]
    assert vsv.casar(quadros, procurados) == {"novo": 10, "velho": 20}


def test_comparar_usa_a_leitura_mais_perto_de_cada_idade():
    videos = [
        {"postado_em": "2026-10-20 10:00:00", "chamada": "", "marca": "a",
         "vistas": [["2026-10-21 09:00:00", 100], ["2026-10-23 11:00:00", 300]]},
        {"postado_em": "2026-10-20 12:00:00", "chamada": "", "marca": "b",
         "vistas": [["2026-10-21 18:00:00", 120]]},
        {"postado_em": "2026-10-27 10:00:00", "chamada": "1", "marca": "c",
         "vistas": [["2026-10-28 08:00:00", 150], ["2026-10-29 08:00:00", 210]]},
        # Lido só com 2 dias e meio: fica fora da idade de 1 dia, entra na de 3.
        {"postado_em": "2026-10-27 12:00:00", "chamada": "1", "marca": "d",
         "vistas": [["2026-10-30 00:00:00", 400]]},
        # Antes da primeira marca (da medição): não conta como sem marca.
        {"postado_em": "2026-10-19 10:00:00", "chamada": "", "marca": "", "vistas": []},
        {"postado_em": "2026-10-28 10:00:00", "chamada": "1", "marca": "", "vistas": []},
    ]
    medicao = vsv.comparar(videos)
    assert medicao["sem_marca"] == 1
    assert medicao["sem"] == {"videos": 2, "lidos": 2, "idades": {1: (2, 110), 3: (1, 300)}}
    assert medicao["com"] == {"videos": 2, "lidos": 2, "idades": {1: (1, 150), 3: (1, 400)}}
    assert vsv.diferenca_em_porcento(medicao, 1) == 36 and vsv.diferenca_em_porcento(medicao, 3) == 33
    vazio = vsv.comparar([])
    assert vazio["sem_marca"] == 0 and vsv.diferenca_em_porcento(vazio, 1) is None
    # Ligada a capa (P77), só os vídeos postados depois entram: os dois grupos dos mesmos dias.
    depois = vsv.comparar(videos, desde="2026-10-27 00:00:00")
    assert (depois["sem"]["videos"], depois["com"]["videos"], depois["sem_marca"]) == (0, 2, 1)


def test_comparar_os_formatos_poe_cada_formato_do_video_de_ia_contra_os_outros():
    # Escolha do Rafael (21/11, P269 1): o checkup compara as visualizações dos formatos do vídeo de IA; a propaganda de
    # TV vem sempre primeiro, mesmo antes do 1º vídeo dela, e depois os outros formatos, dos que têm mais vídeos.
    videos = [
        {"postado_em": "2026-11-22 10:00:00", "formato": "propaganda_tv", "marca": "a",
         "vistas": [["2026-11-23 10:00:00", 300]]},
        {"postado_em": "2026-11-22 12:00:00", "formato": "vendedor", "marca": "b",
         "vistas": [["2026-11-23 12:00:00", 100]]},
        {"postado_em": "2026-11-23 10:00:00", "formato": "vendedor", "marca": "c",
         "vistas": [["2026-11-24 10:00:00", 200]]},
        {"postado_em": "2026-11-23 12:00:00", "formato": "unboxing", "marca": "d",
         "vistas": [["2026-11-24 12:00:00", 150]]},
    ]
    medicao = vsv.comparar_os_formatos(videos)
    assert [formato for formato, _ in medicao] == ["propaganda_tv", "vendedor", "unboxing"]
    tv, vendedor, unboxing = (comparacao for _, comparacao in medicao)
    assert tv["com"] == {"videos": 1, "lidos": 1, "idades": {1: (1, 300), 3: (0, None)}}
    assert tv["sem"] == {"videos": 3, "lidos": 3, "idades": {1: (3, 150), 3: (0, None)}}
    assert vsv.diferenca_em_porcento(tv, 1) == 100 and vsv.diferenca_em_porcento(tv, 3) is None
    assert vsv.diferenca_em_porcento(vendedor, 1) == -33 and vsv.diferenca_em_porcento(unboxing, 1) == -25
    # Sem vídeo de IA nenhum, só a propaganda, sem comparação.
    (formato, vazio), = vsv.comparar_os_formatos([])
    assert formato == vsv.FORMATO_DA_PROPAGANDA and vsv.diferenca_em_porcento(vazio, 1) is None


def test_comparar_a_foto_separa_os_de_1_5_s_dos_de_2_s_de_antes():
    # Escolha do Rafael (13/11, P221 1): a foto do começo de 1,5 s comparada com a de 2 s, como a capa com chamada.
    # Os de antes não anotavam o tempo da foto (foram com 2 s); o que foi sem a edição ("0", sem a foto) fica de fora.
    videos = [
        {"postado_em": "2026-11-10 10:00:00", "segundos_da_foto": "", "marca": "a",
         "vistas": [["2026-11-11 10:00:00", 200]]},
        {"postado_em": "2026-11-11 10:00:00", "segundos_da_foto": None, "marca": "b",
         "vistas": [["2026-11-12 10:00:00", 100]]},
        {"postado_em": "2026-11-14 10:00:00", "segundos_da_foto": "1.5", "marca": "c",
         "vistas": [["2026-11-15 10:00:00", 180]]},
        {"postado_em": "2026-11-14 12:00:00", "segundos_da_foto": "0", "marca": "d",
         "vistas": [["2026-11-15 12:00:00", 9999]]},
    ]
    medicao = vsv.comparar_a_foto(videos)
    assert medicao["com"] == {"videos": 1, "lidos": 1, "idades": {1: (1, 180), 3: (0, None)}}
    assert medicao["sem"] == {"videos": 2, "lidos": 2, "idades": {1: (2, 150.0), 3: (0, None)}}
    assert medicao["segundos"] == ["1,5"] and vsv.diferenca_em_porcento(medicao, 1) == 20
    vazio = vsv.comparar_a_foto([])
    assert vazio["segundos"] == [] and vsv.diferenca_em_porcento(vazio, 1) is None


def test_comparar_a_narracao_so_entre_os_videos_sem_fala():
    # Escolha do Rafael (03/12, P355 1): os vídeos sem fala com a narração por voz de IA contra os que foram sem ela,
    # na vez da música; o com fala e o de fora da medição (vazio) não entram.
    videos = [
        {"postado_em": "2026-12-10 10:00:00", "narracao": "voz", "marca": "a",
         "vistas": [["2026-12-11 10:00:00", 240]]},
        {"postado_em": "2026-12-10 12:00:00", "narracao": "musica", "marca": "b",
         "vistas": [["2026-12-11 12:00:00", 200]]},
        {"postado_em": "2026-12-10 14:00:00", "narracao": "", "marca": "c",
         "vistas": [["2026-12-11 14:00:00", 9999]]},
        {"postado_em": "2026-12-10 16:00:00", "narracao": None, "marca": "d",
         "vistas": [["2026-12-11 16:00:00", 9999]]},
    ]
    medicao = vsv.comparar_a_narracao(videos)
    assert medicao["com"] == {"videos": 1, "lidos": 1, "idades": {1: (1, 240), 3: (0, None)}}
    assert medicao["sem"] == {"videos": 1, "lidos": 1, "idades": {1: (1, 200), 3: (0, None)}}
    assert vsv.diferenca_em_porcento(medicao, 1) == 20
    assert vsv.diferenca_em_porcento(vsv.comparar_a_narracao([]), 1) is None


def test_a_hora_do_post_separa_a_manha_a_tarde_e_a_noite_e_conta_os_posts_por_dia():
    # A aula 1 da mentoria em grupo do curso 21 (20/12/2026): a hora e o número de posts por dia, só medindo.
    assert [vsv.periodo_do_post(f"2026-11-20 {hora}:30:00") for hora in ("00", "11", "12", "17", "18", "23")] == \
        ["manhã", "manhã", "tarde", "tarde", "noite", "noite"]
    assert vsv.periodo_do_post("") == "" and vsv.periodo_do_post(None) == ""
    videos = [{"postado_em": "2026-11-20 09:00:00", "marca": "a", "vistas": [["2026-11-21 09:00:00", 300]]},
              {"postado_em": "2026-11-20 15:00:00", "marca": "b", "vistas": [["2026-11-21 15:00:00", 100]]},
              {"postado_em": "2026-11-21 20:00:00", "marca": "c", "vistas": [["2026-11-22 20:00:00", 200]]}]
    horarios = dict(vsv.comparar_os_horarios(videos))
    assert list(horarios) == ["manhã", "tarde", "noite"]
    # A manhã (300) contra a mediana da tarde e da noite (150): +100%.
    assert vsv.diferenca_em_porcento(horarios["manhã"], 1) == 100
    assert horarios["tarde"]["com"]["videos"] == 1 and horarios["tarde"]["sem"]["videos"] == 2
    por_dia = vsv.posts_por_dia([v["postado_em"] for v in videos], dias=3)
    assert por_dia == {"dias": 3, "posts": 3, "media": 1.0, "minimo": 0, "maximo": 2, "dias_sem": 1}
    assert vsv.posts_por_dia([]) is None and vsv.posts_por_dia(["sem data"]) is None


def test_a_marca_do_video_pronto_e_a_da_capa_dele_na_grade(monkeypatch):
    # 22/12/2026 (P449 1): o vídeo que o Rafael posta à mão não passa pelo robô, que tira a marca do post na tela; a
    # dele sai do 1º quadro do arquivo, no recorte 3:4 que a grade do Perfil mostra.
    import io

    import edicao_video
    import videos
    capa = _imagem(7, (720, 1280))
    saida = io.BytesIO()
    capa.save(saida, format="PNG")
    pedidos = []
    monkeypatch.setattr(videos, "quadro_na_tela", lambda arquivo, segundos: pedidos.append((arquivo, segundos))
                        or saida.getvalue())
    marca = vsv.marca_do_video("pronto.mp4")
    cima, baixo = edicao_video.GRADE_NO_CELULAR
    na_grade = capa.crop((0, cima, 720, baixo)).resize((358, 477))         # como o celular mostra o quadro
    assert pedidos == [("pronto.mp4", 0)] and len(marca) == 16
    assert vsv.diferenca(marca, vsv.marca_da_capa(na_grade, (0, 0, 358, 477))) <= vsv.MARCA_PARECIDA
    monkeypatch.setattr(videos, "quadro_na_tela", lambda arquivo, segundos: None)
    assert vsv.marca_do_video("quebrado.mp4") == ""


def _marcas(n):
    """n marcas de capa bem diferentes umas das outras."""
    return [vsv.marca_da_capa(_imagem(100 + i, (358, 470)), (0, 0, 358, 470)) for i in range(n)]


def test_so_e_novo_o_video_com_um_conhecido_embaixo_dele():
    # P457 1: a grade vem do mais novo para o mais velho. O Rafael apagar um vídeo faz subir um antigo, que nunca tinha
    # sido lido: contado como novo, ele daria uma hora de post e um estilo errados.
    a, b, c, d, novo, fixado, antigo = _marcas(7)
    assert vsv.guardar_a_grade([], [], "2026-12-23 08:00:00") == {"videos": 0, "novos": 0, "dele": {}}
    assert vsv.guardar_a_grade([(a, 10, False), (b, 20, False), (c, 30, False)], [("ja-no-ar", b)],
                               "2026-12-23 08:00:00") == {"videos": 3, "novos": None, "dele": {"ja-no-ar": (20, "")}}
    # b saiu (apagado), um fixado de antes apareceu em cima, um novo entrou e um antigo subiu no pé.
    lida = vsv.guardar_a_grade([(fixado, 900, True), (novo, 5, False), (a, 11, False), (c, 31, False), (antigo, 50, False)],
                               [("mandado", novo), ("parecido", antigo)], "2026-12-24 08:00:00")
    assert lida == {"videos": 5, "novos": 1, "dele": {"mandado": (5, "2026-12-23 20:00:00")}}
    assert [(v["postado_em"], v["enviado"]) for v in vsv.videos_da_grade()] == [("2026-12-23 20:00:00", "mandado")]
    assert vsv.ultima_leitura_da_grade() == {"em": "2026-12-24 08:00:00", "videos": 5, "novos": 1, "dele": 1}
    # Com dias sem leitura no meio, a hora do post seria um chute: o vídeo conta como novo, sem entrar na comparação.
    lida = vsv.guardar_a_grade([(d, 1, False), (novo, 9, False)], [], "2026-12-27 08:00:00")
    assert lida["novos"] == 1 and len(vsv.videos_da_grade()) == 1
    # O que some da grade por mais de DIAS_DA_GRADE dias sai do banco.
    vsv.guardar_a_grade([(novo, 9, False)], [], "2027-02-26 08:00:00")
    assert vsv.videos_da_grade() == [] and vsv.ultima_leitura_da_grade()["videos"] == 1


def test_a_grade_na_ordem_diz_de_quem_e_cada_video():
    # 23/12/2026: os posts do robô ficam em umas 35 visualizações, e quem vendeu foram vídeos que o Rafael postou à mão.
    # A grade na ordem põe os dois lado a lado, também os de antes do robô, que não têm a hora do post.
    fixado, novo, do_robo, mesma_capa, antigo = _marcas(5)
    quadros = [(fixado, 3400, True), (novo, 12, False), (do_robo, 35, False), (mesma_capa, 40, False), (mesma_capa, 41, False),
               (antigo, 5200, False)]
    vsv.guardar_a_grade(quadros[2:], [], "2026-12-23 08:00:00")
    vsv.guardar_a_grade(quadros[:2] + quadros[2:4], [("viral:a", novo)], "2026-12-24 08:00:00")
    posts = [("2026-11-20 10:00:00", mesma_capa), ("2026-11-25 10:00:00", do_robo), ("2026-11-22 10:00:00", mesma_capa),
             ("", novo), ("2026-11-27 10:00:00", None)]
    grade = vsv.grade_na_ordem(posts)
    assert [(v["vistas"], v["de_quem"], v["postado_em"][:10], v["fixado"]) for v in grade] == [
        (3400, vsv.DE_OUTRO, "", True), (12, vsv.DO_ASSISTENTE, "2026-12-23", False), (35, vsv.DO_ROBO, "2026-11-25", False),
        # O que a leitura de 24/12 não alcançou fica no lugar em que estava, com o número da véspera.
        (41, vsv.DO_ROBO, "2026-11-22", False), (40, vsv.DO_ROBO, "2026-11-20", False), (5200, vsv.DE_OUTRO, "", False)]
    assert grade[-1]["em"] == "2026-12-23 08:00:00" and vsv.grade_na_ordem([])[2]["de_quem"] == vsv.DE_OUTRO


def test_a_tela_rolada_nao_conta_o_mesmo_video_duas_vezes():
    a, b, c = _marcas(3)
    quase = f"{int(a, 16) ^ 0b101:016x}"                               # a mesma capa, com 2 bits de ruído
    assert vsv.sem_repetir([(quase, 10, False), (b, 20, False), (None, 5, False), (c, None, False)],
                           [(a, 10, False)]) == [(b, 20, False)]
    assert vsv.sem_repetir([(quase, 11, False)], [(a, 10, False)]) == [(quase, 11, False)]


def test_as_visualizacoes_por_semana_e_por_estilo():
    def video(dia, estilo, com_1, com_3=None):
        vistas = [[f"2026-12-{dia + 1:02d} 10:00:00", com_1]] + ([[f"2026-12-{dia + 3:02d} 10:00:00", com_3]] if com_3 else [])
        return {"postado_em": f"2026-12-{dia:02d} 10:00:00", "estilo": estilo, "vistas": vistas}
    videos = [video(7, "zoeira", 30, 90), video(9, "zoeira", 50, 110), video(14, "normal", 10), video(15, "", 70)]
    assert vsv.medianas_por_semana(videos) == [("2026-12-07", 2, {1: (2, 40), 3: (2, 100)}),
                                               ("2026-12-14", 2, {1: (2, 40), 3: (0, None)})]
    assert vsv.medianas_por_estilo(videos) == [("zoeira", 2, {1: (2, 40), 3: (2, 100)}), ("normal", 1, {1: (1, 10), 3: (0, None)})]
    # Do mesmo jeito, pela abertura da frase, e pelo que ela mostra (01/01/2027).
    com_a_cena = [dict(video, cena=cena) for video, cena in zip(videos, ("onda", "vapor", "ziper", ""))]
    assert [(cena, quantos) for cena, quantos, _idades in vsv.medianas_por_estilo(com_a_cena, "cena")] == [("onda", 1), ("vapor", 1), ("ziper", 1)]
    assert vsv.medianas_por_estilo(com_a_cena, "cena", lambda cena: "produto" if cena == "ziper" else "lugar") == [
        ("lugar", 2, {1: (2, 40), 3: (2, 100)}), ("produto", 1, {1: (1, 10), 3: (0, None)})]

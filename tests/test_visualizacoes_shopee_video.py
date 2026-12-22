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

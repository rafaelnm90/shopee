"""
As visualizações dos vídeos da Shopee Vídeo na grade do Perfil: a medição da capa com chamada
(escolha do Rafael de 29/10/2026, P76: DECISOES.md, Shopee Vídeo).

A grade mostra o número de visualizações embaixo de cada vídeo, mas não diz qual vídeo é qual.
Logo depois de postar, o robô da Shopee Vídeo (robo_shopee_video) guarda a marca da capa do vídeo
novo, e uma vez por dia acha cada vídeo dele na grade pela marca e anota o número. Aqui ficam a
marca (um dHash de 64 bits do miolo do quadro na tela: só o desenho da capa, nunca a imagem), o
casamento dos quadros da grade com os vídeos e a comparação dos vídeos com e sem a chamada, que o
painel (Capa com Chamada 🏷️, no privado, com os números) e o checkup (só em %) mostram. Do mesmo jeito, o
checkup compara a foto do começo de 1,5 s com a de 2 s de antes (escolha do Rafael de 13/11/2026, P221 1).
A mesma marca, tirada da capa pequena de cada linha de curtida das Notificações (marca_da_miniatura), junta as
curtidas do mesmo vídeo: o vídeo que começa a viralizar vai para os fixados do Perfil (P263 1).
O checkup compara também as visualizações de cada formato do vídeo de IA com as dos outros vídeos de IA, como a
propaganda de TV (escolha do Rafael de 21/11/2026, P269 1: comparar_os_formatos), e as dos vídeos sem fala com a
narração por voz de IA com as dos sem ela (escolha do Rafael de 03/12/2026, P355 1: comparar_a_narracao).
A grade inteira também fica guardada, um dia depois do outro (P457 1: guardar_a_grade): cada vídeo do Perfil, também os
que o Rafael posta à mão, com as visualizações de cada leitura, só pela marca da capa e em números.
"""
import json
import statistics
from collections import Counter
from datetime import datetime, timedelta

import db

# A faixa do quadro, em fração da altura, que entra na marca: sem o selo "Fixado" e a
# sacolinha, em cima, e sem o número de visualizações, embaixo, que muda todo dia.
MIOLO_DO_QUADRO = (0.22, 0.78)
# A marca compara 8 linhas de 9 pontos do miolo, cada ponto com o vizinho da direita; diferença
# de até MARGEM_DA_MARCA (de 0 a 255) conta como igual, para o ruído da imagem não virar bit.
MARGEM_DA_MARCA = 3
# Até quantos bits diferentes (de 64) duas marcas são a mesma capa.
MARCA_PARECIDA = 10
# Miolo quase de uma cor só (o desvio abaixo disto): a capa ainda não carregou.
QUADRO_SEM_CAPA = 6
# A capa pequena das linhas das Notificações (P263 1) tem os cantos arredondados: a marca pula esta
# fração da beirada de cada lado.
MARGEM_DA_MINIATURA = 0.12
# As idades do vídeo (dias depois do post) em que os dois grupos são comparados, e a folga da
# leitura: a leitura do dia mais perto da idade, até FOLGA_DA_IDADE_HORAS antes ou depois.
IDADES_DA_COMPARACAO = (1, 3)
FOLGA_DA_IDADE_HORAS = 12
# O formato da propaganda de TV do vídeo de IA (P269 1), o mesmo de flow_shopee_video.ESTILO_DA_PROPAGANDA (conferido
# no teste), sem importar o flow aqui: a medição dos formatos o mostra sempre, mesmo antes do 1º vídeo dele.
FORMATO_DA_PROPAGANDA = "propaganda_tv"
FORMATO = "%Y-%m-%d %H:%M:%S"


def marca_da_capa(imagem, caixa):
    """
    A marca (16 dígitos hexadecimais) da capa do quadro da grade em caixa (x1, y1, x2, y2) do
    print da tela (imagem do PIL). None quando o miolo é quase de uma cor só (a capa ainda não
    carregou) ou pequeno demais.
    """
    x1, y1, x2, y2 = caixa
    cima, baixo = MIOLO_DO_QUADRO
    return _marca_do_recorte(imagem.crop((x1, y1 + int((y2 - y1) * cima), x2, y1 + int((y2 - y1) * baixo))))


def marca_do_video(arquivo):
    """
    A marca que a capa do vídeo pronto (arquivo) vai ter na grade do Perfil: a do 1º quadro dele, no recorte que a grade
    do celular mostra. O vídeo que o Rafael posta à mão não passa pelo robô, que tira a marca do post na tela. "" quando
    o quadro não sai.
    """
    import io

    from PIL import Image

    import edicao_video
    import videos
    try:
        with Image.open(io.BytesIO(videos.quadro_na_tela(arquivo, 0) or b"")) as quadro:
            cima, baixo = edicao_video.GRADE_NO_CELULAR
            return marca_da_capa(quadro.convert("RGB"), (0, cima, quadro.width, baixo)) or ""
    except Exception:
        return ""


def marca_da_miniatura(imagem, caixa):
    """
    A marca da capa pequena do vídeo numa linha das Notificações (o quadrado de cantos
    arredondados, em caixa), sem a beirada do arredondado: as linhas de curtida do mesmo vídeo
    ficam com marcas parecidas (P263 1). None quando a capa ainda não carregou.
    """
    x1, y1, x2, y2 = caixa
    margem_x, margem_y = int((x2 - x1) * MARGEM_DA_MINIATURA), int((y2 - y1) * MARGEM_DA_MINIATURA)
    return _marca_do_recorte(imagem.crop((x1 + margem_x, y1 + margem_y, x2 - margem_x, y2 - margem_y)))


def _marca_do_recorte(recorte):
    """O dHash de 64 bits do recorte (imagem do PIL), ou None quando ele é quase de uma cor só ou pequeno demais."""
    from PIL import Image, ImageStat
    miolo = recorte.convert("L")
    if min(miolo.size) < 9 or ImageStat.Stat(miolo).stddev[0] < QUADRO_SEM_CAPA:
        return None
    pontos = list(miolo.resize((9, 8), Image.BOX).tobytes())
    bits = 0
    for linha in range(8):
        for coluna in range(8):
            esquerda, direita = pontos[linha * 9 + coluna], pontos[linha * 9 + coluna + 1]
            bits = bits << 1 | (esquerda > direita + MARGEM_DA_MARCA)
    return f"{bits:016x}"


def diferenca(marca, outra):
    """Quantos bits as duas marcas têm diferentes (0: a mesma capa)."""
    return bin(int(marca, 16) ^ int(outra, 16)).count("1")


def casar(quadros, procurados):
    """
    Os vídeos achados na grade. quadros: [(marca, vistas)] na ordem da grade; procurados:
    [(ident, marca)] do mais novo para o mais velho. Cada quadro fica com o procurado ainda não
    achado de marca mais parecida (até MARCA_PARECIDA); no empate, o mais novo, e assim dois
    posts com a mesma foto de capa casam na ordem da grade. Devolve {ident: vistas}.
    """
    achados = {}
    for marca, vistas in quadros:
        if not marca or vistas is None:
            continue
        candidatos = [(diferenca(marca, outra), i, ident) for i, (ident, outra) in enumerate(procurados)
                      if outra and ident not in achados]
        if candidatos:
            distancia, _i, ident = min(candidatos)
            if distancia <= MARCA_PARECIDA:
                achados[ident] = vistas
    return achados


# --- A grade do Perfil, dia a dia (P457 1) ---

# Escolha do Rafael (23/12/2026, "P457 1"): uma vez por dia, com a Saúde do Vídeo, também com o robô pausado pelo curso, o
# robô lê o número de visualizações de cada vídeo da grade do Perfil. Só leitura. Cada vídeo fica numa linha, reconhecida
# pela marca da capa: quando apareceu, as visualizações de cada dia e, quando a capa é a de um vídeo que o modo assistente
# mandou ao Rafael, qual foi. É assim que se sabe o que ele postou sem o Postei ✅, o estilo que as pessoas mais veem e se
# os vídeos voltam a aparecer para mais gente. DECISOES.md, Shopee Vídeo.
DIAS_DA_GRADE = 60
LEITURAS_DA_GRADE = 30
# O vídeo que apareceu entre duas leituras foi ao ar no meio delas; com mais horas que isto entre as duas, a hora do post
# ficaria longe demais da verdade para a comparação por idade, e o vídeo fica sem ela.
HORAS_ENTRE_AS_LEITURAS = 36


def _criar_a_tabela_da_grade(con):
    con.execute("CREATE TABLE IF NOT EXISTS shopee_video_grade (id INTEGER PRIMARY KEY AUTOINCREMENT, marca TEXT, "
                "no_ar_em TEXT, primeira TEXT, ultima TEXT, vistas TEXT, enviado TEXT)")
    # O lugar na grade e o selo de fixado, na última leitura em que o vídeo apareceu (grade_na_ordem).
    existentes = {linha[1] for linha in con.execute("PRAGMA table_info(shopee_video_grade)")}
    # E a sacolinha da capa, a do vídeo com produto, com o dia em que ela sumiu.
    for coluna, tipo in (("posicao", "INTEGER"), ("fixado", "INTEGER"), ("produto", "INTEGER"), ("sem_produto_desde", "TEXT")):
        if coluna not in existentes:
            con.execute(f"ALTER TABLE shopee_video_grade ADD COLUMN {coluna} {tipo}")


def meio_do_intervalo(antes, depois):
    """O momento no meio de duas leituras ("" sem uma delas ou com mais de HORAS_ENTRE_AS_LEITURAS entre as duas)."""
    horas = _horas(depois, antes)
    if horas is None or not 0 <= horas <= HORAS_ENTRE_AS_LEITURAS:
        return ""
    return (datetime.strptime(antes, FORMATO) + timedelta(hours=horas / 2)).strftime(FORMATO)


def sem_repetir(quadros, vistos):
    """
    Os quadros [(marca, vistas, fixado, produto)] de uma tela da grade que ainda não estavam em vistos, os das telas de antes:
    depois da rolada, o mesmo vídeo volta com a capa parecida e o mesmo número. Sem a capa carregada ou sem o número, o
    quadro fica de fora. O produto pode faltar.
    """
    return [quadro for quadro in quadros if quadro[0] and quadro[1] is not None
            and not any(quadro[1] == outro[1] and diferenca(quadro[0], outro[0]) <= MARCA_PARECIDA for outro in vistos)]


def _mais_parecido(marca, candidatos):
    """O ident de [(ident, marca)] de marca mais parecida com esta, até MARCA_PARECIDA; None sem nenhum."""
    perto = [(diferenca(marca, outra), i, ident) for i, (ident, outra) in enumerate(candidatos) if outra]
    distancia, _i, ident = min(perto, default=(MARCA_PARECIDA + 1, 0, None))
    return ident if distancia <= MARCA_PARECIDA else None


def guardar_a_grade(quadros, enviados, momento):
    """
    A leitura do dia: quadros [(marca, vistas, fixado, produto)] na ordem da grade, sem repetidos (o produto pode faltar: se a capa
    tem a sacolinha); enviados [(id_unico, marca da
    capa)] dos vídeos mandados ao Rafael, do mais novo para o mais velho. Devolve {"videos", "novos", "dele"}: quantos
    vídeos, quantos foram ao ar desde a leitura de antes (None na 1ª, em que todos já estavam lá) e {id_unico: (vistas,
    no_ar_em)} dos que são vídeos mandados. Sem nada na tela, nada muda.

    A grade vem do mais novo para o mais velho, depois dos fixados: o vídeo que nunca foi visto só é novo com um
    conhecido embaixo dele. O do pé da leitura é um antigo que subiu (o Rafael apagou um vídeo, a tela mostrou uma linha
    a mais), e o fixado pode ser de qualquer dia: os dois ficam sem a hora do post. A capa só é comparada com as dos
    vídeos mandados na leitura em que o vídeo aparece, e nunca a do antigo que subiu, que seria outro vídeo parecido.
    """
    if not quadros:
        return {"videos": 0, "novos": 0, "dele": {}}
    with db.conexao() as con:
        _criar_a_tabela_da_grade(con)
        limite = (datetime.strptime(momento, FORMATO) - timedelta(days=DIAS_DA_GRADE)).strftime(FORMATO)
        con.execute("DELETE FROM shopee_video_grade WHERE ultima < ?", (limite,))
        linhas = con.execute("SELECT id, marca, vistas, enviado, no_ar_em FROM shopee_video_grade "
                             "ORDER BY primeira DESC, id").fetchall()
        anterior = con.execute("SELECT MAX(ultima) FROM shopee_video_grade").fetchone()[0]
        guardados = {ident: (json.loads(vistas or "[]"), enviado or "", no_ar or "")
                     for ident, _marca, vistas, enviado, no_ar in linhas}
        livres, conhecidos = [(ident, marca) for ident, marca, *_resto in linhas], []
        for marca, *_resto in quadros:
            conhecidos.append(_mais_parecido(marca, livres))
            livres = [par for par in livres if par[0] != conhecidos[-1]]
        ultimo_conhecido = max((i for i, ident in enumerate(conhecidos) if ident is not None), default=-1)
        ligados = {enviado for _vistas, enviado, _no_ar in guardados.values() if enviado}
        mandados = [(ident, marca) for ident, marca in enviados if ident not in ligados]
        novos, dele = 0, {}
        for i, ((marca, vistas, fixado, *resto), ident) in enumerate(zip(quadros, conhecidos)):
            leituras, enviado, no_ar = guardados.get(ident, ([], "", ""))
            if ident is None:
                novo = not fixado and i < ultimo_conhecido
                if novo:
                    novos, no_ar = novos + 1, meio_do_intervalo(anterior, momento)
                if novo or fixado or not anterior:
                    enviado = _mais_parecido(marca, mandados) or ""
                    mandados = [par for par in mandados if par[0] != enviado]
                ident = con.execute("INSERT INTO shopee_video_grade (marca, no_ar_em, primeira) VALUES (?, ?, ?)",
                                    (marca, no_ar, momento)).lastrowid
            con.execute("UPDATE shopee_video_grade SET ultima = ?, vistas = ?, enviado = ?, posicao = ?, fixado = ? "
                        "WHERE id = ?", (momento, json.dumps((leituras + [[momento, vistas]])[-LEITURAS_DA_GRADE:]),
                                         enviado, i, int(bool(fixado)), ident))
            if resto and resto[0] is not None:
                # O que tinha produto e perdeu guarda o dia; o que voltou a ter deixa de contar.
                con.execute("UPDATE shopee_video_grade SET sem_produto_desde = CASE WHEN ? THEN NULL WHEN produto = 1 THEN ? "
                            "ELSE sem_produto_desde END, produto = ? WHERE id = ?",
                            (int(bool(resto[0])), momento, int(bool(resto[0])), ident))
            if enviado:
                dele[enviado] = (vistas, no_ar)
    return {"videos": len(quadros), "novos": novos if anterior else None, "dele": dele}


def videos_da_grade(desde=""):
    """
    Os vídeos do Perfil que apareceram na grade depois da 1ª leitura, com a hora do post estimada (no_ar_em) de desde em
    diante: [{"postado_em", "marca", "vistas", "enviado"}], do mais velho para o mais novo.
    """
    with db.conexao() as con:
        _criar_a_tabela_da_grade(con)
        return [{"postado_em": no_ar, "marca": marca, "vistas": json.loads(vistas or "[]"), "enviado": enviado or ""}
                for no_ar, marca, vistas, enviado in con.execute(
                    "SELECT no_ar_em, marca, vistas, enviado FROM shopee_video_grade WHERE COALESCE(no_ar_em, '') != '' "
                    "AND no_ar_em >= ? ORDER BY no_ar_em, id", (desde,))]


# Quantos vídeos do Perfil têm produto e quantos não têm, na última leitura que foi até o fim da grade (mensagem do Rafael de
# 25/12/2026, 18h03: a Shopee tira o anúncio que acabou, e o vídeo fica sem nada para vender). A conta é pelo lugar de cada vídeo na
# grade, que o app dá: vale também para a capa que não carregou. Só números. DECISOES.md, Shopee Vídeo.
CHAVE_DOS_PRODUTOS = "shopee_video_com_produto"


def guardar_a_conta_dos_produtos(vistos, momento, fim=True):
    """
    vistos: {o lugar na grade: o quadro (robo_shopee_video.quadros_da_grade): "produto" (se a capa tem a sacolinha), "fixado" e
    "vistas"}; fim: a leitura chegou ao último vídeo? Sem nenhum, a conta de antes fica.
    """
    if not vistos:
        return
    com = sum(1 for quadro in vistos.values() if quadro["produto"])
    # O lugar mais alto diz quantos há: o que falta entre os lidos não apareceu inteiro em nenhuma tela.
    db.salvar_config(CHAVE_DOS_PRODUTOS, {
        "em": momento, "videos": max(vistos) + 1, "lidos": len(vistos), "com": com, "sem": len(vistos) - com,
        "fixados_sem": sum(1 for quadro in vistos.values() if quadro["fixado"] and not quadro["produto"]), "fim": bool(fim),
        "grade": [[lugar, vistos[lugar]["vistas"], int(vistos[lugar]["produto"])] for lugar in sorted(vistos)]})


def conta_dos_produtos():
    """
    {"em", "videos", "lidos", "com", "sem", "fixados_sem", "fim" (chegou ao último vídeo?) e "grade" ([o lugar, as visualizações, 1 com
    produto ou 0])} da última conta da grade; None sem nenhuma.
    """
    return db.ler_config(CHAVE_DOS_PRODUTOS, None) or None


def ultima_leitura_da_grade():
    """{"em", "videos", "novos", "dele"} da última leitura da grade guardada; None sem nenhuma."""
    with db.conexao() as con:
        _criar_a_tabela_da_grade(con)
        em = con.execute("SELECT MAX(ultima) FROM shopee_video_grade").fetchone()[0]
        if not em:
            return None
        videos, novos, dele = con.execute(
            "SELECT COUNT(*), SUM(primeira = ultima AND COALESCE(no_ar_em, '') != ''), SUM(COALESCE(enviado, '') != '') "
            "FROM shopee_video_grade WHERE ultima = ?", (em,)).fetchone()
    return {"em": em, "videos": videos, "novos": novos or 0, "dele": dele or 0}


DO_ROBO, DO_ASSISTENTE, DE_OUTRO = "robô", "mandado a ele", "à mão"


def grade_na_ordem(posts):
    """
    Todos os vídeos já lidos no Perfil, na ordem da grade (os fixados e, depois, do mais novo para o mais velho), para ver
    de uma vez os que o Rafael postou à mão ao lado dos do robô, também os de antes dele: [{"posicao", "vistas" (as da
    última leitura do vídeo), "em" (quando), "fixado", "de_quem", "postado_em" ("" sem saber), "produto" (None sem saber) e
    "sem_produto_desde" (o dia em que ele perdeu a sacolinha, ou "")}]. posts: [(postado_em, marca)] dos posts do robô.
    """
    with db.conexao() as con:
        _criar_a_tabela_da_grade(con)
        linhas = con.execute("SELECT marca, posicao, fixado, vistas, enviado, no_ar_em, ultima, produto, sem_produto_desde "
                             "FROM shopee_video_grade WHERE posicao IS NOT NULL ORDER BY posicao, ultima DESC").fetchall()
    # Os posts vão do mais novo para o mais velho, como a grade: com a mesma capa, casam nessa ordem.
    livres, grade = sorted(((quando, marca) for quando, marca in posts if quando and marca), reverse=True), []
    for marca, posicao, fixado, vistas, enviado, no_ar, ultima, produto, sem_desde in linhas:
        do_robo = _mais_parecido(marca, livres)
        livres = [par for par in livres if par[0] != do_robo]
        grade.append({"posicao": posicao, "vistas": (json.loads(vistas or "[]") or [[None, None]])[-1][1], "em": ultima,
                      "fixado": bool(fixado), "postado_em": do_robo or no_ar or "",
                      "produto": None if produto is None else bool(produto), "sem_produto_desde": sem_desde or "",
                      "de_quem": DO_ROBO if do_robo else DO_ASSISTENTE if enviado else DE_OUTRO})
    return grade


# Um post do robô com a capa de um vídeo que ele postou à mão engana uma vez; três, não.
POSTS_DE_ANTES = 3


def achar_o_postado(id_unico, marca, desde, posts):
    """
    O vídeo do Perfil com esta capa que o Rafael postou à mão de desde em diante, para os mandados de antes de a grade ser lida
    (24/12/2026), que não têm a marca guardada: {"vistas", "no_ar", "em"}, já ligado a id_unico; None sem nenhum. posts: [(postado_em,
    marca)] dos posts do robô, que dizem até onde a grade é de desde em diante: com POSTS_DE_ANTES de antes, o resto dela é mais velho.
    """
    if not marca:
        return None
    livres = sorted(((quando, outra) for quando, outra in posts if quando and outra), reverse=True)
    dele, de_antes = [], 0
    with db.conexao() as con:
        _criar_a_tabela_da_grade(con)
        linhas = con.execute("SELECT id, marca, vistas, enviado, no_ar_em, ultima FROM shopee_video_grade "
                             "WHERE posicao IS NOT NULL AND COALESCE(fixado, 0) = 0 ORDER BY posicao, ultima DESC").fetchall()
        for ident, outra, vistas, enviado, no_ar, ultima in linhas:
            do_robo = _mais_parecido(outra, livres)
            livres = [par for par in livres if par[0] != do_robo]
            de_antes += bool(do_robo and do_robo < desde)
            if de_antes == POSTS_DE_ANTES:
                break
            if not do_robo and not enviado:
                dele.append((ident, outra, {"vistas": (json.loads(vistas or "[]") or [[None, None]])[-1][1], "no_ar": no_ar or "",
                                            "em": ultima}))
        achado = _mais_parecido(marca, [(ident, outra) for ident, outra, _leitura in dele])
        if achado is None:
            return None
        con.execute("UPDATE shopee_video_grade SET enviado = ? WHERE id = ?", (id_unico, achado))
    return next(leitura for ident, _outra, leitura in dele if ident == achado)


def medianas_por_semana(videos):
    """
    Por semana do post (a segunda-feira, "AAAA-MM-DD"), os vídeos do Perfil e a mediana de visualizações em cada idade da
    comparação: [(semana, quantos, {dias: (lidos, mediana ou None)})], da mais velha para a mais nova.
    """
    semanas = {}
    for video in videos:
        dia = datetime.strptime(video["postado_em"], FORMATO)
        semanas.setdefault((dia - timedelta(days=dia.weekday())).strftime("%Y-%m-%d"), []).append(video)
    return [(semana, len(grupo), _medianas(grupo)) for semana, grupo in sorted(semanas.items())]


def _medianas(videos):
    """{dias: (quantos com a leitura, mediana ou None)} das visualizações dos vídeos em cada idade da comparação."""
    idades = {}
    for dias in IDADES_DA_COMPARACAO:
        numeros = [n for n in (vistas_com_a_idade(v["postado_em"], v.get("vistas"), dias) for v in videos) if n is not None]
        idades[dias] = (len(numeros), statistics.median(numeros) if numeros else None)
    return idades


def medianas_por_estilo(videos, campo="estilo", nome=str):
    """
    Por estilo da edição (ou por outro campo, com o nome que se dá a ele), os vídeos do modo assistente que foram ao ar e a mediana de
    visualizações em cada idade: [(estilo, quantos, {dias: (lidos, mediana ou None)})], do que tem mais vídeos para o que tem menos.
    videos: [{"postado_em", "estilo", "cena", "vistas"}].
    """
    estilos = {}
    for video in videos:
        if video.get(campo):
            estilos.setdefault(nome(video[campo]), []).append(video)
    return [(estilo, len(grupo), _medianas(grupo))
            for estilo, grupo in sorted(estilos.items(), key=lambda par: (-len(par[1]), par[0]))]


def diferencas_por_estilo(videos):
    """
    Cada estilo da edição contra os vídeos dos outros estilos, só em %, para o checkup: [(estilo, quantos, {dias: a diferença
    da mediana em % ou None sem as duas})], na ordem de medianas_por_estilo.
    """
    com_estilo, resultado = [v for v in videos if v.get("estilo")], []
    for estilo, quantos, idades in medianas_por_estilo(com_estilo):
        dos_outros = _medianas([v for v in com_estilo if v["estilo"] != estilo])
        resultado.append((estilo, quantos, {
            dias: round((dele - dos_outros[dias][1]) * 100 / dos_outros[dias][1])
            if dele is not None and dos_outros[dias][1] else None for dias, (_lidos, dele) in idades.items()}))
    return resultado


def _horas(depois, antes):
    try:
        return (datetime.strptime(depois, FORMATO) - datetime.strptime(antes, FORMATO)).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def vistas_com_a_idade(postado_em, leituras, dias):
    """As visualizações da leitura mais perto de `dias` dias depois do post (dentro da folga), ou None."""
    alvo, melhor = dias * 24, None
    for momento, numero in leituras or []:
        horas = _horas(momento, postado_em)
        if horas is None or abs(horas - alvo) > FOLGA_DA_IDADE_HORAS:
            continue
        if melhor is None or abs(horas - alvo) < melhor[0]:
            melhor = (abs(horas - alvo), numero)
    return melhor[1] if melhor else None


def comparar(videos, desde=None, grupo=None):
    """
    A comparação da capa com chamada. videos: os postados pelo robô, [{"postado_em",
    "chamada", "marca", "vistas"}]; desde: o momento em que o Rafael ligou a capa (só os de
    depois entram; com ela ligada, a chamada vai em todos, P100, e os sem são os que ficaram
    sem a vantagem da IA). grupo: a função que diz se o vídeo vai no grupo "com" (verdadeiro) ou no
    "sem"; sem ela, a chamada diz (comparar_a_foto usa a foto do começo).
    Devolve {"com": grupo, "sem": grupo, "sem_marca": n}: cada grupo é {"videos", "lidos",
    "idades": {dias: (quantos, mediana ou None)}}, e sem_marca conta os postados sem a marca da
    capa desde o primeiro que a teve (os de antes da medição nunca a tiveram).
    """
    if desde:
        videos = [v for v in videos if (v.get("postado_em") or "") >= desde]
    com_marca = [v for v in videos if v.get("marca")]
    inicio = min((v["postado_em"] or "" for v in com_marca), default=None)
    grupos = {"com": [], "sem": []}
    for video in com_marca:
        grupos["com" if (grupo(video) if grupo else video.get("chamada")) else "sem"].append(video)
    resultado = {"sem_marca": sum(1 for v in videos if not v.get("marca") and inicio
                                  and (v.get("postado_em") or "") >= inicio)}
    for nome, lista in grupos.items():
        resultado[nome] = {"videos": len(lista), "lidos": sum(1 for v in lista if v.get("vistas")),
                           "idades": _medianas(lista)}
    return resultado


def diferenca_em_porcento(medicao, dias):
    """Quanto a mediana com a chamada fica acima (+) ou abaixo (-) da sem, em %, com `dias` dias; None sem as duas."""
    com, sem = medicao["com"]["idades"][dias][1], medicao["sem"]["idades"][dias][1]
    if com is None or not sem:
        return None
    return round((com - sem) * 100 / sem)


def comparar_a_foto(videos):
    """
    A comparação da foto do começo (P221 1), como a da capa com chamada: no grupo "com", os vídeos que anotaram o
    tempo da foto (segundos_da_foto, os feitos depois da P221 1, com 1,5 s); no "sem", os de antes, que não o
    anotavam e foram com 2 s. O vídeo que foi sem a edição (segundos_da_foto "0", sem a foto) fica de fora.
    videos: [{"postado_em", "segundos_da_foto", "marca", "vistas"}]. Devolve o mesmo que comparar e, em
    "segundos", os tempos anotados nos do grupo "com", como se escrevem ("1,5"), do menor para o maior.
    """
    com_a_foto = [v for v in videos if (v.get("segundos_da_foto") or "") != "0"]
    medicao = comparar(com_a_foto, grupo=lambda video: bool(video.get("segundos_da_foto")))
    anotados = {v["segundos_da_foto"] for v in com_a_foto if v.get("segundos_da_foto")}
    medicao["segundos"] = [s.replace(".", ",") for s in sorted(anotados, key=_numero)]
    return medicao


def comparar_os_formatos(videos):
    """
    A medição dos formatos do vídeo de IA (P269 1): cada formato contra os outros vídeos de IA, como a da capa com
    chamada (comparar), com o formato no grupo "com" e os outros vídeos de IA no "sem". videos: [{"postado_em",
    "formato", "marca", "vistas"}], só os vídeos de IA postados. Devolve [(formato, a comparação)]: a propaganda de TV
    (FORMATO_DA_PROPAGANDA) primeiro, mesmo sem nenhum vídeo dela, e depois os outros formatos com vídeo, dos que têm
    mais vídeos com a marca da capa (os que entram na comparação) para os que têm menos.
    """
    contagem = Counter(v.get("formato") or "" for v in videos if v.get("marca"))
    presentes = {v.get("formato") or "" for v in videos} - {"", FORMATO_DA_PROPAGANDA}
    formatos = [FORMATO_DA_PROPAGANDA] + sorted(presentes, key=lambda f: (-contagem[f], f))
    return [(formato, comparar(videos, grupo=lambda video, f=formato: (video.get("formato") or "") == f))
            for formato in formatos]


def comparar_a_narracao(videos):
    """
    A medição da narração por voz de IA (P355 1), como a da capa com chamada (comparar): só os vídeos sem fala da
    medição, com a narração ("narracao" "voz") no grupo "com" e os que foram sem ela, na vez da música ("musica"), no
    "sem"; os vídeos com fala e os de fora da medição (vazio) ficam de fora. videos: [{"postado_em", "narracao",
    "marca", "vistas"}]. Devolve o mesmo que comparar.
    """
    sem_fala = [v for v in videos if v.get("narracao") in ("voz", "musica")]
    return comparar(sem_fala, grupo=lambda video: video.get("narracao") == "voz")


def comparar_o_pedido(videos):
    """
    A medição do pedido em JSON (P387 1), como a da capa com chamada (comparar): só os vídeos de IA da medição, com o
    pedido em JSON ("pedido" "json") no grupo "com" e os do jeito de hoje ("hoje") no "sem"; os vídeos de IA de antes
    dela (vazio) ficam de fora. videos: [{"postado_em", "pedido", "marca", "vistas"}]. Devolve o mesmo que comparar.
    """
    medidos = [v for v in videos if v.get("pedido") in ("json", "hoje")]
    return comparar(medidos, grupo=lambda video: video.get("pedido") == "json")


def comparar_a_abertura(videos):
    """
    A medição da frase do começo nas fórmulas (P390 1), como a da capa com chamada (comparar): só os vídeos da medição,
    com a frase na fórmula ("abertura" "formula") no grupo "com" e os com a frase de hoje ("hoje") no "sem"; os de
    fora dela (vazio: o de IA, a frase fora da fórmula ou que não apareceu, e os de antes) ficam de fora. videos:
    [{"postado_em", "abertura", "marca", "vistas"}]. Devolve o mesmo que comparar.
    """
    medidos = [v for v in videos if v.get("abertura") in ("formula", "hoje")]
    return comparar(medidos, grupo=lambda video: video.get("abertura") == "formula")


# A hora do post (pela aula 1 da mentoria em grupo do curso 21, vista em 20/12/2026: a postagem num horário fixo e no
# mesmo número por dia), só medindo, sem mudar o robô: as visualizações dos posts de cada parte do dia contra as dos
# outros, como a capa com chamada, e quantos posts o robô fez por dia nos dias até o último post.
PERIODOS_DO_DIA = (("manhã", 0, 12), ("tarde", 12, 18), ("noite", 18, 24))
DIAS_DOS_POSTS_POR_DIA = 30


def periodo_do_post(postado_em):
    """A parte do dia do post ("manhã", "tarde" ou "noite") pela hora de postado_em ("AAAA-MM-DD HH:MM:SS"); "" sem."""
    try:
        hora = datetime.strptime(postado_em, FORMATO).hour
    except (TypeError, ValueError):
        return ""
    return next((nome for nome, de, ate in PERIODOS_DO_DIA if de <= hora < ate), "")


def comparar_os_horarios(videos):
    """
    A medição da hora do post: cada parte do dia (PERIODOS_DO_DIA) contra os posts das outras, como a da capa com
    chamada (comparar), com a parte no grupo "com" e as outras no "sem". videos: [{"postado_em", "marca", "vistas"}].
    Devolve [(parte do dia, a comparação)], na ordem do dia.
    """
    return [(nome, comparar(videos, grupo=lambda video, p=nome: periodo_do_post(video.get("postado_em")) == p))
            for nome, _de, _ate in PERIODOS_DO_DIA]


def posts_por_dia(postados_em, dias=DIAS_DOS_POSTS_POR_DIA):
    """
    Quantos posts por dia nos `dias` dias que acabam no dia do último post (os dias sem post contam zero): {"dias",
    "posts", "media", "minimo", "maximo", "dias_sem"}, ou None sem post. postados_em: os "AAAA-MM-DD HH:MM:SS".
    """
    datas = []
    for texto in postados_em:
        try:
            datas.append(datetime.strptime(texto, FORMATO).date())
        except (TypeError, ValueError):
            continue
    if not datas:
        return None
    ultimo = max(datas)
    janela = [ultimo - timedelta(days=atras) for atras in range(dias)]
    contagem = Counter(data for data in datas if data in set(janela))
    por_dia = [contagem.get(dia, 0) for dia in janela]
    return {"dias": dias, "posts": sum(por_dia), "media": round(sum(por_dia) / dias, 1), "minimo": min(por_dia),
            "maximo": max(por_dia), "dias_sem": sum(1 for n in por_dia if not n)}


def _numero(texto):
    try:
        return float(texto)
    except ValueError:
        return 0.0

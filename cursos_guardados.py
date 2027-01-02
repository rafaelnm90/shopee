"""
As aulas dos outros dois cursos da lista dos guardados para depois (Acessos do Servidor 🔐), cada um num site, gravadas pelo celular
do robô como as dos cursos de antes e depois de todos eles. Os produtos desses dois sites entram no mesmo mapa das aulas
(cursos_robo.mapa_das_aulas), com os números de cursos_robo.CURSOS_GUARDADOS. De cada um, o Claude manda cifradas as entradas (o
endereço de uma aula de cada curso do produto, cursos_robo.yml com `entradas`), que ficam só no banco, e a lista das aulas sai de
andar por elas: da 1ª à última pelo botão da aula seguinte, com o módulo, o nome, o endereço, o tipo e a duração que o player diz
(andar). Cada aula abre depois pelo endereço dela.

Os dois sites (mapa de 25/12/2026, casos do explorar): num, a página da aula tem ids, os botões do player têm nome, e o texto e os
anexos ficam na aba Conteúdo; no outro, o player é um quadro fechado, sem botões na leitura da tela, com o Anterior e o Próximo numa
barra embaixo e os comentários dos alunos depois do texto; a duração de cada aula dele sai da página do produto (ler_as_duracoes). O
noite() do cursos_robo chama a vez daqui com as mesmas funções da plataforma nova (cursos_plataforma_nova), e os passos
curso:guardado:... do explorar fazem o preparo e o teste de dia.

Nunca tocados, em nenhuma tela (as regras dos sites dos cursos, DECISOES.md, Trabalho com o Claude): o Concluir e a caixinha que
marcam a aula como vista, o campo e o Responder dos comentários, a estrela, os produtos à venda e o arquivo compactado, que pode ser a
skill de edição do curso (a licença dela não deixa que venha ao servidor). Os nomes e os endereços ficam só no banco; o log diz só
números.
"""
import json
import os
import re
import shutil
import time

import cursos_plataforma_nova as nova
import cursos_robo
import db
import registro_processos

ORDEM = cursos_robo.CURSOS_GUARDADOS
REGISTRO_DO_CURSO = "curso"
PROCESSO_DA_TELA = "tela do celular"
PROCESSO_DA_AULA = "aula do curso"
VIDEO, DOCUMENTO, PUBLICACAO = nova.VIDEO, nova.DOCUMENTO, nova.PUBLICACAO
CONTEUDO_SEM_CAMINHO = nova.CONTEUDO_SEM_CAMINHO

# --- As entradas, só no banco ---
# {"32": {"guardado": o número do curso na lista dos guardados (de onde vem o login), "entradas": [endereço, ...], "aulas": quantas o
# site diz que o produto tem, "duracoes": {nome da aula: segundos}, "paginas": [endereço, ...]}}: as durações são do site cujo player não
# diz o tempo (sem elas, ler_as_duracoes as lê da página do produto), e as páginas, as que o Claude quer só olhar pelo explorar (ver). A
# lista das aulas só fica guardada com a conta do site.
CHAVE_DAS_ENTRADAS = "cursos_guardados_entradas"
ENDERECO = re.compile(r"https://[\w.-]+/[^\s]{8,400}")
MAXIMO_DE_ENTRADAS = 12
MAXIMO_DE_AULAS = 200


class EntradasRecusadas(ValueError):
    """As entradas que vieram cifradas não valem (a mensagem é fixa, sem o endereço nem o nome)."""


def entradas_dos_cursos():
    return db.ler_config(CHAVE_DAS_ENTRADAS, {}) or {}


def guardar_as_entradas(texto_cifrado, valor_chave=None):
    """
    As entradas que o Claude mandou cifradas com a chave do servidor, conferidas antes de gravar; os cursos que vieram trocam os de
    antes, e os outros ficam. Devolve {curso: quantas entradas}.
    """
    from cryptography.fernet import Fernet, InvalidToken
    import registro_privado
    try:
        dados = json.loads(Fernet(valor_chave or registro_privado.chave()).decrypt((texto_cifrado or "").strip().encode()))
    except (InvalidToken, ValueError):
        raise EntradasRecusadas("o texto não abre com a chave do servidor") from None
    if not isinstance(dados, dict) or not dados:
        raise EntradasRecusadas("nenhum curso no texto")
    novas = {}
    for numero, curso in dados.items():
        if not str(numero).isdigit() or int(numero) not in ORDEM or not isinstance(curso, dict):
            raise EntradasRecusadas(f"os cursos daqui vão de {ORDEM[0]} a {ORDEM[-1]}")
        entradas, guardado, duracoes = curso.get("entradas"), curso.get("guardado"), curso.get("duracoes") or {}
        aulas, paginas = curso.get("aulas") or 0, curso.get("paginas") or []
        if (not isinstance(entradas, list) or not 1 <= len(entradas) <= MAXIMO_DE_ENTRADAS
                or not all(isinstance(e, str) and ENDERECO.fullmatch(e) for e in entradas)):
            raise EntradasRecusadas(f"o curso {numero} precisa ter de 1 a {MAXIMO_DE_ENTRADAS} endereços")
        if not isinstance(guardado, int) or guardado < 1:
            raise EntradasRecusadas(f"o curso {numero} sem o número dele na lista dos guardados")
        if not isinstance(duracoes, dict) or not all(isinstance(s, int) and 0 < s < 6 * 3600 for s in duracoes.values()):
            raise EntradasRecusadas(f"o curso {numero} com uma duração que não vale")
        if not isinstance(aulas, int) or not 0 <= aulas <= MAXIMO_DE_AULAS:
            raise EntradasRecusadas(f"o curso {numero} com uma conta de aulas que não vale")
        if not isinstance(paginas, list) or not all(isinstance(e, str) and ENDERECO.fullmatch(e) for e in paginas[:MAXIMO_DE_ENTRADAS + 1]):
            raise EntradasRecusadas(f"o curso {numero} com uma página para olhar que não vale")
        novas[str(int(numero))] = {"entradas": entradas, "guardado": guardado, "duracoes": duracoes, "aulas": aulas, "paginas": paginas}
    db.atualizar_config(CHAVE_DAS_ENTRADAS, lambda guardadas: guardadas.update(novas))
    return {int(numero): len(curso["entradas"]) for numero, curso in novas.items()}


# --- A leitura das telas dos dois sites ---
ID_DOS_DADOS, ID_DA_NAVEGACAO, INICIO_DO_ID_DA_BARRA = "lesson__metadata", "lesson__navigate", "plyr-seek"
FIM_DO_ID_DO_QUADRO = "-player-embed"
VOLTAR, ANTERIOR, PROXIMO, LISTA = "Voltar", "Anterior", "Próximo", "Lista"
ID_DA_AULA, ID_DO_TEXTO = "lesson", "lesson__tab__content__description"
ALTURA_DO_NOME = 30         # px: com a página descida, o nome da aula fica na leitura da tela, cortado no alto
PARTE_A_VISTA = 0.95        # do player, para a página contar como no alto
TRECHO_DO_ID_DA_ABA, DESCRICAO = "-trigger-", "Descrição"
TITULO_DOS_COMENTARIOS = "Comentários"
ABA_COM_A_CONTA = re.compile(rf"(?:Current page: )?{TITULO_DOS_COMENTARIOS}(?: (?P<quantos>\d+))?")
# Embaixo de cada comentário dessa aba, o "1 comentário", quase da cor do fundo, esconde as respostas: em 02/01/2027, à 1h31, a aula 5 do
# curso 34 dizia 17, e só 9 foram lidos. Tocado, ele as abre logo embaixo, mais à direita; tocado de novo, as esconde.
BOTAO_DAS_RESPOSTAS = re.compile(r"\d+ comentários?")
FOLGA_DA_RESPOSTA = 60      # px embaixo do botão, para ver a resposta abrir: o último comentário da página tem 69
RECUO_DA_RESPOSTA = 220     # px: o nome e a hora da resposta começam em 252, e os do comentário, em 168 (em 189, sem o nome)
VEZES_NAS_RESPOSTAS = 2     # toques num botão que não abriu nada
TOCAR_O_VIDEO, ENTRAR_NA_TELA_CHEIA, SAIR_DA_TELA_CHEIA = "Play", ("Entrar em Tela Cheia", "Modo Tela Cheia"), "Sair da Tela Cheia"
ABA_DO_TEXTO, ANEXOS = "Conteúdo", "Anexos"
# O diálogo de um curso do 1º site (o cartão tocado) e a página do produto do 2º abrem a aula pelo botão deles. A página do produto diz
# quantos conteúdos ele tem ("10 conteúdos", ou "2/12 conteúdos" depois de começado) e mostra em lista os módulos, um botão cada, com as
# aulas do aberto logo embaixo, cada uma com a duração na frente do nome.
# No 1º site, o botão da janela do curso vira "Retomar" depois que a aula dela já foi aberta (26/12/2026, às 3h24, o curso 34).
INICIO_DO_ID_DO_DIALOGO, BOTOES_DO_DIALOGO = "headlessui-dialog", ("Acessar", "Retomar", "Play", "Continuar")
CONTA_DOS_CONTEUDOS, BOTOES_DO_PRODUTO = re.compile(r"(?:\d+/)?(?P<total>\d+) conteúdos?"), ("Assistir", "Continuar assistindo")
MOSTRAR_EM_LISTA = "Mostrar em lista"
MODULO_DA_LISTA = re.compile(r"(?P<numero>\d+) .+ Progresso do módulo .+")
AULA_DA_LISTA = re.compile(r"(?P<tempo>(?:\d+:)?\d{1,2}:\d{2}) (?P<nome>.+)")
INICIO_DO_ID_DA_SECAO = "sectionId_"
# A aba Aulas do 1º site: um botão por módulo, com as vistas e o total de aulas no fim do nome ("Os cortes 0/11"), e, embaixo do aberto, uma
# linha por aula, com a caixinha que a marca como vista na frente (nunca tocada).
ABA_DAS_AULAS, ID_DA_LISTA, TRECHO_DO_ID_DO_MODULO = "Aulas", "lesson__tab__description", "-disclosure-button-"
MODULO_DA_ABA = re.compile(r"(?P<nome>.+) \d+/(?P<total>\d+)")
# O visual antigo do 1º site (o curso 40, casos de 31/12/2026, das 19h59 às 20h22): a página da aula vem sem os ids lesson__... O "Início"
# leva de volta ao produto, com o módulo e o nome da aula logo embaixo dele; as abas e os módulos da lista são só textos; as setas das
# vizinhas, dos dois lados do vídeo, não aparecem na leitura da tela; e o vídeo fica preso no alto, por cima da lista que desce.
CAMINHO_DO_ANTIGO, TODOS_OS_MODULOS, TITULO_DOS_MODULOS, MINIATURA = "Início", "Ver todos os módulos", "Módulos", "thumbnail"
ID_DO_MENU_DO_ANTIGO, PARTE_DO_CURSO = "options-menu", re.compile(r"\d{1,3}%")
CONTA_DO_MODULO = re.compile(r"\d+/(?P<total>\d+)")
SETA_DO_ANTIGO = (40, 10)              # px: o meio da seta fica a 40 da borda da página e 10 abaixo do meio do vídeo
COLUNA_DAS_AULAS = (0.4, 0.6)          # da largura da página: onde começa o nome da aula na lista, à direita da miniatura dela
DESVIO_DA_CAIXINHA = 15                # px: a caixinha de vista fica no meio da altura do nome da aula, com ou sem a miniatura
FOLGA_DO_MODULO, VAO_DA_LISTA = 35, 160        # px: em volta do nome do módulo na linha dele, e dela até a caixinha da 1ª aula
ALTURA_DO_MODULO = 80       # px: o botão do módulo tem uns 118; cortado no alto ou no pé da página, ele espera a rolagem
ALTURA_DA_LINHA = 60        # px: a linha de uma aula, embaixo do módulo aberto, tem uns 108; menor, está cortada
TEMPO_DO_PLAYER = re.compile(r"(?P<resta>-)?(?:(?:\d+):)?\d{1,2}:\d{2}")
# O nome do anexo, com o tipo na frente e o tamanho no fim ("PDF Guia.pdf 0.11 MB"): só estes vêm ao servidor. O compactado nunca.
ANEXO = re.compile(r".+\.(?:pdf|docx?|xlsx?|pptx?|txt|csv|png|jpe?g)\s+[\d.,]+\s*[KMG]?B", re.I)
VAO_DO_TAMANHO = 20         # px: no visual antigo, do nome do anexo até o tamanho dele, na linha de baixo
# Na aba Materiais do 2º site (28/12/2026, a aula 4 do curso 38), o nome e o tamanho ("PDF - 431.91 KB") são dois textos, e o Download, um
# botão sem texto na ponta da linha deles.
BAIXAR_DO_QUADRO, MEIA_LINHA_DO_MATERIAL, TAMANHO_DO_MATERIAL = "Download", 60, re.compile(r"\w+ - [\d.,]+ [KMG]?B", re.I)
PROIBIDOS = ("Concluir", "Concluída", "Responder", "Gostei", "Comprar", "Comprar agora", "Seja um Afiliado", "Seja um afiliado")
PROIBIDOS_NO_COMECO = ("Marcar aula",)
CLASSES_PROIBIDAS = ("CheckBox", "EditText")
ID_DA_ESTRELA = "lesson__actions"


def _caixa_da_pagina(xml):
    """A caixa da página (o WebView) na tela; None sem ela."""
    return next((no["caixa"] for no in cursos_robo._nos(xml) if no["classe"] == "WebView"), None)


def _nos(xml):
    """Os nós com o meio na página, sem a barra do Chrome nem a do Android."""
    pagina = _caixa_da_pagina(xml)
    return [no for no in cursos_robo._nos(xml) if nova._dentro(cursos_robo._centro(no["caixa"]), pagina)] if pagina else []


def _texto(no):
    return " ".join(no["texto"].split())


def _rotulado(nos, *rotulos):
    """O maior nó que aceita toque com um desses rótulos no texto ou na descrição; None sem ele."""
    achados = [no for no in nos if no["clicavel"] and (_texto(no) in rotulos or no["descricao"].strip() in rotulos)]
    return max(achados, key=lambda no: (no["caixa"][2] - no["caixa"][0]) * (no["caixa"][3] - no["caixa"][1]), default=None)


def proibido(no):
    """O nó é um dos que nunca são tocados?"""
    rotulos = (_texto(no), no["descricao"].strip())
    return (no["classe"] in CLASSES_PROIBIDAS or no["id"] == ID_DA_ESTRELA or any(rotulo in PROIBIDOS for rotulo in rotulos)
            or any(rotulo.startswith(PROIBIDOS_NO_COMECO) for rotulo in rotulos))


def _tocar(d, xml, ponto):
    """
    O toque só dentro da página e fora de tudo o que nunca é tocado. True se tocou. Na leitura da tela, o de cima vem depois: a barra de
    baixo do 2º site passa por cima do campo dos comentários, e o que o dedo pega é o último botão naquele ponto.
    """
    nos = [no for no in _nos(xml) if nova._dentro(ponto, no["caixa"])] if ponto else []
    de_cima = max((lugar for lugar, no in enumerate(nos) if no["clicavel"] and not proibido(no)), default=-1)
    if not nos or any(no["id"] == ID_DA_ESTRELA for no in nos) or any(map(proibido, nos[de_cima + 1:])):
        return False
    d.click(*ponto)
    return True


def _do_antigo(nos):
    """
    A página é a de uma aula no visual antigo do 1º site, em qualquer altura dela? O que está sempre à vista é a faixa presa no alto, com o
    menu e quanto do curso já foi feito ("9%"): o vídeo, as abas e o Início saem da leitura da tela com a página descida (31/12/2026, às
    21h30, a lista do curso 40). A página inicial do curso tem a mesma faixa e o título Módulos.
    """
    menu = next((no["caixa"] for no in nos if no["id"] == ID_DO_MENU_DO_ANTIGO), None)
    textos = [no for no in nos if no["classe"] == "TextView"]
    return (bool(menu) and any(PARTE_DO_CURSO.fullmatch(_texto(no)) and menu[1] <= cursos_robo._centro(no["caixa"])[1] <= menu[3]
                               for no in textos)
            and not any(_texto(no) in (SAIR_DA_TELA_CHEIA, TITULO_DOS_MODULOS) for no in textos))


def _linhas_do_antigo(nos):
    """
    Os nomes das aulas à vista na lista do visual antigo (os nós), de cima para baixo: o texto na mesma altura da caixinha de vista da
    linha. A aula que não é vídeo não tem a miniatura.
    """
    pagina = next(no["caixa"] for no in nos if no["classe"] == "WebView")
    meios = [cursos_robo._centro(no["caixa"])[1] for no in nos if no["classe"] == "CheckBox"]
    return [no for no in nos if no["classe"] == "TextView" and _texto(no)
            and COLUNA_DAS_AULAS[0] <= (no["caixa"][0] - pagina[0]) / (pagina[2] - pagina[0]) <= COLUNA_DAS_AULAS[1]
            and any(abs(meio - cursos_robo._centro(no["caixa"])[1]) <= DESVIO_DA_CAIXINHA for meio in meios)]


def _livres_do_video(xml):
    """Os nós da página embaixo do vídeo: no visual antigo, a lista desce por baixo dele, e o toque ali seria do player."""
    quadro = quadro_do_video(xml)
    return [no for no in _nos(xml) if not quadro or no["caixa"][1] >= quadro[3]]


def quadro_do_video(xml):
    """A caixa [x1, y1, x2, y2] do vídeo: a página inteira na tela cheia, o player nos outros casos; None sem vídeo."""
    nos = _nos(xml)
    if em_tela_cheia(xml):
        return list(_caixa_da_pagina(xml))
    quadro = next((no for no in nos if no["id"].endswith(FIM_DO_ID_DO_QUADRO)), None)
    if quadro:
        return list(quadro["caixa"])
    if not any(no["id"].startswith(INICIO_DO_ID_DA_BARRA) for no in nos):
        return None
    # No outro site, o player é o texto vazio que ocupa o alto da página, por baixo da barra dos botões.
    pagina = _caixa_da_pagina(xml)
    if _do_antigo(nos):
        # Aqui é a caixa larga de 16 por 9; com o vídeo tocando, a barra e os botões dele saem do lugar na leitura da tela.
        largura = pagina[2] - pagina[0]
        return next((list(no["caixa"]) for no in nos if no["classe"] == "View" and no["caixa"][2] - no["caixa"][0] >= 0.9 * largura
                     and 0.5 <= (no["caixa"][3] - no["caixa"][1]) / (no["caixa"][2] - no["caixa"][0]) <= 0.62), None)
    vazios = [no["caixa"] for no in nos if no["classe"] == "TextView" and not no["texto"]
              and no["caixa"][2] - no["caixa"][0] >= 0.9 * (pagina[2] - pagina[0])]
    return list(max(vazios, key=lambda c: c[3] - c[1])) if vazios else None


def quadro_fechado(xml):
    """O player do 2º site, um quadro sem nada dentro na leitura da tela: nem a barra do tempo nem os botões aparecem."""
    return any(no["id"].endswith(FIM_DO_ID_DO_QUADRO) for no in _nos(xml))


def em_tela_cheia(xml):
    """
    O vídeo em tela cheia: a página sem a barra do Chrome, com o botão de sair dela, deitada ou, no vídeo em pé do site do quadro fechado,
    com o player do tamanho dela. Tocando, os botões do player somem da leitura da tela (fora da tela cheia, o celular fica em pé).
    """
    if cursos_robo.texto_da_barra(xml) is not None:
        return False
    pagina, nos = _caixa_da_pagina(xml), _nos(xml)
    return bool(pagina) and (pagina[2] - pagina[0] > pagina[3] - pagina[1] or bool(_rotulado(nos, SAIR_DA_TELA_CHEIA))
                             or any(no["id"].endswith(FIM_DO_ID_DO_QUADRO) and list(no["caixa"]) == list(pagina) for no in nos))


def _na_barra_de_baixo(nos):
    """Os botões da barra de baixo do 2º site (o Anterior, a Lista e o Próximo)."""
    return [no for no in nos if no["classe"] == "Button" and no["descricao"].strip() in (ANTERIOR, LISTA, PROXIMO)]


def pagina_de_aula(xml):
    """Uma aula de um dos dois sites na frente, em qualquer altura da página (para onde o robô volta depois de cada link)."""
    nos = _nos(xml)
    return any(no["id"] == ID_DA_AULA for no in nos) or bool(_na_barra_de_baixo(nos)) or _do_antigo(nos)


def aula_na_pagina(xml):
    """
    {"modulo", "nome"} da aula aberta, com a página no alto: no 1º site, os dois textos do quadro dos dados (no visual antigo, os dois
    depois do Início); no 2º, os dois textos logo embaixo do Voltar. None sem a página de uma aula ou com ela descida.
    """
    nos = _nos(xml)
    lugar = next((lugar for lugar, no in enumerate(nos) if no["id"] == ID_DOS_DADOS), None)
    if lugar is not None:
        dados = nos[lugar]
        # Com os controles do player à vista, o tempo do vídeo fica por cima do quadro dos dados (26/12/2026: "00:00" virou o módulo de
        # três aulas): os textos da aula são os de dentro do quadro na árvore, na mesma margem dele.
        textos = [no for no in nos[lugar + 1:] if no["classe"] == "TextView" and _texto(no)
                  and nova._dentro(cursos_robo._centro(no["caixa"]), dados["caixa"]) and abs(no["caixa"][0] - dados["caixa"][0]) <= 20]
        if len(textos) < 2 or textos[1]["caixa"][3] - textos[1]["caixa"][1] < ALTURA_DO_NOME:
            return None
        return {"modulo": _texto(textos[0]), "nome": _texto(textos[1])}
    inicio = _rotulado(nos, CAMINHO_DO_ANTIGO) if _do_antigo(nos) else None
    if inicio:
        # O módulo vem na linha do Início, à direita dele, ou, quando não cabe ali, na de baixo; o nome da aula, logo depois. Sem olhar à
        # direita, a aula de um módulo de nome curto ficava com o próprio nome como o módulo (31/12/2026, às 21h16).
        textos = [no for no in nos if no["classe"] == "TextView" and _texto(no)]
        ao_lado = [_texto(no) for no in textos if no["caixa"][0] > inicio["caixa"][2]
                   and no["caixa"][1] <= cursos_robo._centro(inicio["caixa"])[1] <= no["caixa"][3]]
        embaixo = [texto for _y, texto in sorted((no["caixa"][1], _texto(no)) for no in textos if no["caixa"][1] >= inicio["caixa"][3]
                                                 and abs(no["caixa"][0] - inicio["caixa"][0]) <= 5)]
        achados = ao_lado[:1] + embaixo
        return {"modulo": achados[0], "nome": achados[1]} if len(achados) >= 2 else None
    voltar = _rotulado(nos, VOLTAR)
    if not voltar or not _na_barra_de_baixo(nos):
        return None
    pe = voltar["caixa"][3]
    textos = sorted((no["caixa"][1], _texto(no)) for no in nos if no["classe"] == "TextView" and _texto(no)
                    and pe <= no["caixa"][1] and abs(no["caixa"][0] - voltar["caixa"][0]) <= 20)[:2]
    return {"modulo": textos[0][1], "nome": textos[1][1]} if len(textos) == 2 and textos[1][0] - pe <= 300 else None


def e_a_aula(xml, aula):
    """A aula na página é essa, pelo nome e pelo módulo (o site escreve o módulo em maiúsculas na página)?"""
    na_tela = aula_na_pagina(xml)
    return bool(na_tela and aula) and all(nova._normal(na_tela[chave]) == nova._normal(aula.get(chave)) for chave in ("modulo", "nome"))


def botao_vizinho(xml, para_tras=False):
    """O centro do botão da aula seguinte (ou da de antes); None sem ele."""
    nos = _nos(xml)
    faixa = next((no["caixa"] for no in nos if no["id"] == ID_DA_NAVEGACAO), None)
    if faixa:
        # Na 1ª e na última aula, a faixa fica do tamanho do único botão: o lado sai do meio da página.
        pagina = _caixa_da_pagina(xml)
        meio = (pagina[0] + pagina[2]) / 2
        botoes = [cursos_robo._centro(no["caixa"]) for no in nos if no["classe"] == "Button" and no["clicavel"]
                  and nova._dentro(cursos_robo._centro(no["caixa"]), faixa)]
        return next((ponto for ponto in botoes if (ponto[0] < meio) == para_tras), None)
    if _do_antigo(nos):
        # A seta não está na leitura da tela: o lugar dela sai do vídeo. Sem a vizinha, o toque é do player (_para_a_vizinha o pausa).
        quadro, pagina = quadro_do_video(xml), _caixa_da_pagina(xml)
        x, y = SETA_DO_ANTIGO
        return (pagina[0] + x if para_tras else pagina[2] - x, (quadro[1] + quadro[3]) // 2 + y) if quadro else None
    no = _rotulado(nos, ANTERIOR if para_tras else PROXIMO)
    return cursos_robo._centro(no["caixa"]) if no else None


def _com_as_vizinhas(xml):
    """A página já mostra os botões das aulas vizinhas (a faixa em cima do player do 1º site, a barra de baixo do 2º)?"""
    nos = _nos(xml)
    if _do_antigo(nos):
        return bool(quadro_do_video(xml))
    return any(no["id"] == ID_DA_NAVEGACAO for no in nos) or bool(_rotulado(nos, ANTERIOR) or _rotulado(nos, PROXIMO))


def anexos_na_tela(xml):
    """
    Os anexos da aula que vêm ao servidor, como os da plataforma nova: no 1º site, o texto do botão tem o nome do arquivo, o tipo e o
    tamanho; no visual antigo dele, são só dois textos, o nome e, embaixo, o tamanho, sem botão; no do quadro fechado, na aba Materiais,
    o botão Download fica na ponta da linha do nome, com o tamanho embaixo dele. O compactado nunca vem.
    """
    nos, achados = _nos(xml), []
    barra = min((no["caixa"][1] for no in _na_barra_de_baixo(nos)), default=None)
    botoes = [no["caixa"] for no in nos if no["classe"] == "Button"]

    def vem(nome):
        return bool(nova.ANEXO_QUE_VEM.fullmatch(nome)) and not nome.lower().endswith(".zip")
    for no in nos:
        ponto, nome = cursos_robo._centro(no["caixa"]), _texto(no)
        if no["classe"] == "TextView" and nova.ARQUIVO_ANEXO.fullmatch(nome) and not any(nova._dentro(ponto, caixa) for caixa in botoes):
            tamanho = next((_texto(outro) for outro in nos if nova.TAMANHO_DO_ANEXO.fullmatch(_texto(outro))
                            and abs(outro["caixa"][0] - no["caixa"][0]) <= 5 and 0 <= outro["caixa"][1] - no["caixa"][3] <= VAO_DO_TAMANHO), None)
            if tamanho:
                achados.append((nome, vem(nome), ponto, f"{nome} {tamanho}"))
        if no["classe"] != "Button":
            continue
        if ANEXO.fullmatch(_texto(no)):
            achados.append((_texto(no), True, ponto, _texto(no)))
        elif no["descricao"].strip() == BAIXAR_DO_QUADRO and (barra is None or ponto[1] < barra - 20):
            linha = [_texto(outro) for outro in nos if outro["classe"] == "TextView" and outro["caixa"][2] <= no["caixa"][0]
                     and abs(cursos_robo._centro(outro["caixa"])[1] - ponto[1]) <= MEIA_LINHA_DO_MATERIAL]
            nome = next((texto for texto in linha if nova.ARQUIVO_ANEXO.fullmatch(texto)), None)
            if nome:
                achados.append((nome, vem(nome), ponto,
                                " ".join([nome, *(f"({texto})" for texto in linha if TAMANHO_DO_MATERIAL.fullmatch(texto))])))
    return achados


def tem_video(xml):
    return any(no["id"].startswith(INICIO_DO_ID_DA_BARRA) or no["id"].endswith(FIM_DO_ID_DO_QUADRO) for no in _nos(xml))


def player_inteiro(xml):
    """O vídeo inteiro à vista (a altura dele nos dois sites é a da tela larga, 16 por 9)? A página descida corta o player no alto."""
    quadro = quadro_do_video(xml)
    return bool(quadro) and quadro[3] - quadro[1] >= PARTE_A_VISTA * (quadro[2] - quadro[0]) * 9 / 16


def outras_abas(xml):
    """As abas da aula no 2º site além da Descrição (os materiais): a leitura de hoje só abre a do texto."""
    return [_texto(no) or no["descricao"].strip() for no in _nos(xml)
            if TRECHO_DO_ID_DA_ABA in no["id"] and (_texto(no) or no["descricao"].strip()) != DESCRICAO]


def conta_dos_comentarios(xml):
    """Quantos comentários o 2º site diz que a aula tem, o número ao lado do título; None sem ele na tela."""
    nos = _nos(xml)
    titulo = next((no["caixa"] for no in nos if _texto(no) == TITULO_DOS_COMENTARIOS), None)
    if not titulo:
        return None
    return next((int(_texto(no)) for no in nos if _texto(no).isdigit() and abs(no["caixa"][1] - titulo[1]) <= 20
                 and 0 <= no["caixa"][0] - titulo[2] + 20 <= 60), None)


def tempo_no_player(xml):
    """
    (segundos, se é o que falta) do tempo que o player mostra: o vídeo ainda não tocado diz a duração ("05:48"), e o já começado, o
    que falta ("-49:10"). O "00:00" em cima da barra é o da ponta do dedo. None sem ele.
    """
    for no in _nos(xml):
        texto = _texto(no)
        if no["classe"] == "View" and TEMPO_DO_PLAYER.fullmatch(texto):
            return cursos_robo.segundos_do_tempo(texto.lstrip("-")), texto.startswith("-")
    return None


def duracao(d, xml):
    """A duração do vídeo aberto, em segundos: a que o player diz ou o que falta mais onde ele está; None sem as duas."""
    tempo = tempo_no_player(xml)
    if not tempo:
        return None
    segundos, falta = tempo
    if not falta:
        return segundos or None
    midia = cursos_robo.midia_do_chrome(d)
    return segundos + int(midia["posicao"]) if midia else None


def endereco_na_barra(xml):
    """O endereço da aula na barra do Chrome, com o https; "" sem ele."""
    texto = (cursos_robo.texto_da_barra(xml) or "").strip()
    texto = texto if texto.startswith("https://") else f"https://{texto}"
    # A aba das aulas aberta deixa o /classes no caminho: sem ele, o endereço abre no texto da aula.
    return texto.replace("/classes?", "?") if ENDERECO.fullmatch(texto) else ""


# --- O caminho até cada aula ---
OUTRA_AULA = nova.OUTRA_AULA
SEM_A_PAGINA = "a página da aula não chegou"
SEM_O_LOGIN = "o site pediu o login, e ele não passou"
AULA_DA_LISTA_FECHADA = "uma aula tocada na lista não abriu"
SEM_AS_ENTRADAS = "sem as entradas do curso (cursos_robo.yml, entradas)"
VEZES_NO_ENDERECO = 3
VEZES_DO_ENDERECO_NOVO = 4  # olhadas na barra, no visual antigo, até o endereço da aula da linha tocada aparecer
ESPERA_DO_PLAYER = 12       # s, pelo player e pela duração dele, que chegam depois da página
SEM_O_ALTO = "a página não voltou ao alto da aula"


# A aula sem vídeo do 1º site abre, às vezes, já descida até o nome dela, com o módulo escondido em cima (25/12/2026, às 23h51: a lista do
# curso 35 não foi lida, "a página da aula não chegou"). Depois de LEITURAS_DA_DESCIDA leituras seguidas assim, a página sobe, uma vez.
LEITURAS_DA_DESCIDA = 2


def _descida(xml):
    """A página de uma aula na frente, com o nome ou o texto dela à vista e o alto para cima, sem dar para dizer que aula é?"""
    nos = _nos(xml)
    if aula_na_pagina(xml) or em_tela_cheia(xml):
        return False
    do_1o_site = any(no["id"] in (ID_DOS_DADOS, ID_DO_TEXTO, ID_DA_LISTA) for no in nos)
    com_texto = any(_texto(no) for no in nos if no["classe"] == "TextView")
    do_2o_site = bool(_na_barra_de_baixo(nos)) and not _rotulado(nos, VOLTAR) and com_texto
    return do_1o_site or do_2o_site


def _subir_ate_o_nome(d, pausa):
    """A página da aula rolada até o nome dela aparecer ou até ela não andar mais: no alto, o Chrome a recarregaria."""
    antes = None
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        retrato = [(no["classe"], no["caixa"]) for no in _nos(xml)]
        if aula_na_pagina(xml) or retrato == antes:
            return
        antes = retrato
        _rolar(d, pausa, para_cima=True)


def _esperar(d, pausa, achou, espera=cursos_robo.ESPERA_DA_PAGINA * 2):
    """
    A tela lida de tempos em tempos até achou(tela) dar algo: (o que deu ou None, a última tela). A página da aula que abriu descida sobe
    (_descida).
    """
    xml, descidas = "", 0
    for _ in range(max(1, espera // cursos_robo.PASSO_DA_ESPERA)):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        xml = d.dump_hierarchy()
        achado = achou(xml)
        if achado:
            return achado, xml
        descidas = descidas + 1 if _descida(xml) else 0
        if descidas == LEITURAS_DA_DESCIDA:
            _subir_ate_o_nome(d, pausa)
    return None, xml


def _entrar(d, numero, pausa):
    """O login do site com o acesso do curso guardado dele (cursos_robo.entrar_no_curso)."""
    import postador_shopee_video as ps   # aqui dentro: o postador importa o cursos_robo
    guardado = (entradas_dos_cursos().get(str(numero)) or {}).get("guardado")
    return cursos_robo.entrar_no_curso(d, ps.escrever, ps.achar, pausa, numero=guardado)


def _pede_login(xml):
    return bool(cursos_robo.campos_do_login(xml) or cursos_robo.etapa_do_login(xml))


def conteudos_do_produto(xml):
    """Quantos conteúdos a página do produto diz que ele tem; None fora dela."""
    return next((int(CONTA_DOS_CONTEUDOS.fullmatch(_texto(no))["total"]) for no in _nos(xml)
                 if CONTA_DOS_CONTEUDOS.fullmatch(_texto(no))), None)


def _botao_que_abre(xml):
    """O centro do botão que abre a aula no diálogo do curso ou na página do produto; None sem os dois."""
    nos = _nos(xml)
    if any(no["id"].startswith(INICIO_DO_ID_DO_DIALOGO) for no in nos):
        no = _rotulado(nos, *BOTOES_DO_DIALOGO)
    else:
        no = _rotulado(nos, *BOTOES_DO_PRODUTO) if conteudos_do_produto(xml) else None
    return cursos_robo._centro(no["caixa"]) if no else None


def _na_pagina(d, numero, endereco, pausa, chegou):
    """
    O endereço aberto na guia da frente do Chrome até chegou(tela), com o que tocar pausado: a página de login recebe o acesso guardado,
    uma vez, e, se o site não voltar sozinho à página pedida, o endereço vai de novo. ("", a tela) ou (o porquê fixo, a última tela).
    """
    logado, porque, xml = False, SEM_A_PAGINA, ""
    for _ in range(VEZES_NO_ENDERECO):
        escrito, porque, _tela = cursos_robo.escrever_o_endereco(d, endereco, pausa)
        if not escrito:
            continue
        achado, xml = _esperar(d, pausa, lambda tela: _pede_login(tela) or chegou(tela))
        if achado and _pede_login(xml):
            if logado or not _entrar(d, numero, pausa)[0]:
                return SEM_O_LOGIN, xml
            logado = True
            # Depois do login, o próprio site volta à página pedida. Escrever o endereço de novo, no produto que não guarda a entrada (o
            # curso 37, em 28/12/2026, às 6h21), pedia o login outra vez, e a aula nunca abria.
            achado, xml = _esperar(d, pausa, lambda tela: endereco_na_barra(tela) == endereco and chegou(tela))
            if not achado:
                continue
        if achado:
            # O vídeo começa sozinho com a página: ele espera, mudo, a gravação.
            cursos_robo.pausar_o_que_toca(d, pausa)
            return "", xml
        porque = SEM_A_PAGINA
    return porque, xml


def abrir_o_endereco(d, numero, endereco, pausa):
    """
    O endereço aberto até a página de uma aula (_na_pagina): o diálogo do curso e a página do produto abrem a aula pelo botão deles. ""
    ou o porquê fixo.
    """
    porque, xml = _na_pagina(d, numero, endereco, pausa, lambda tela: aula_na_pagina(tela) or _botao_que_abre(tela))
    if porque or aula_na_pagina(xml):
        return porque
    _tocar(d, xml, _botao_que_abre(xml))
    achado, xml = _esperar(d, pausa, aula_na_pagina)
    if not achado:
        return SEM_A_PAGINA
    cursos_robo.pausar_o_que_toca(d, pausa)
    return ""


def _modulos_por_abrir(xml, abertos):
    """Os módulos fechados da lista do produto, inteiros à vista, [(número, centro)]: o aberto tem as aulas logo embaixo."""
    nos = _nos(xml)
    pe = (_caixa_da_pagina(xml) or (0, 0, 0, 0))[3]
    secoes = {no["id"].removeprefix(INICIO_DO_ID_DA_SECAO) for no in nos if no["id"].startswith(INICIO_DO_ID_DA_SECAO)}
    achados = [(MODULO_DA_LISTA.fullmatch(_texto(no)), no) for no in nos if no["classe"] == "Button"]
    return [(modulo["numero"], cursos_robo._centro(no["caixa"])) for modulo, no in achados
            if modulo and modulo["numero"] not in secoes | abertos and no["caixa"][3] <= pe - nova.FOLGA_DA_BORDA]


def ler_as_duracoes(d, numero, endereco, pausa):
    """
    A duração de cada aula do 2º site, lida da página do produto em lista, com cada módulo aberto uma vez: ({nome: segundos}, quantos
    conteúdos ele diz ter). ({}, None) quando o endereço não é o da página de um produto.
    """
    porque, xml = _na_pagina(d, numero, endereco, pausa, lambda tela: aula_na_pagina(tela) or _botao_que_abre(tela))
    total = conteudos_do_produto(xml)
    if porque or not total:
        return {}, None
    lista = _rotulado(_nos(xml), MOSTRAR_EM_LISTA)
    if lista and _tocar(d, xml, cursos_robo._centro(lista["caixa"])):
        pausa(cursos_robo.PASSO_DA_ESPERA)
    duracoes, abertos, antes = {}, set(), None
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        for no in _nos(xml):
            aula = AULA_DA_LISTA.fullmatch(" ".join(no["descricao"].split())) if no["classe"] == "View" and no["clicavel"] else None
            if aula:
                duracoes[nova._normal(aula["nome"])] = cursos_robo.segundos_do_tempo(aula["tempo"])
        fechados = _modulos_por_abrir(xml, abertos)
        if fechados:
            abertos.add(fechados[0][0])
            _tocar(d, xml, fechados[0][1])
            pausa(cursos_robo.PASSO_DA_ESPERA)
            continue
        retrato = _retrato(xml)
        if retrato == antes:
            break
        antes = retrato
        _rolar(d, pausa)
    return duracoes, total


def _para_a_vizinha(d, pausa, para_tras=False):
    """A aula seguinte (ou a de antes) pelo botão da página: a tela nova, ou "" quando a aula não mudou (a última, ou a 1ª)."""
    cursos_robo.anotar_o_sinal()
    xml = d.dump_hierarchy()
    if not _com_as_vizinhas(xml):
        # Os botões do 1º site chegam com o player, depois do nome da aula; a aula sem vídeo de lá nunca os tem.
        xml = _esperar(d, pausa, _com_as_vizinhas, ESPERA_DO_PLAYER)[1]
    antes = (aula_na_pagina(xml), endereco_na_barra(xml))
    if not _tocar(d, xml, botao_vizinho(xml, para_tras)):
        return ""

    def mudou(tela):
        agora = aula_na_pagina(tela)
        return agora and (agora, endereco_na_barra(tela)) != antes
    achado, xml = _esperar(d, pausa, mudou)
    # Também sem a aula nova: no visual antigo, o toque onde não há seta toca o vídeo da aula que está aberta.
    cursos_robo.pausar_o_que_toca(d, pausa)
    return xml if achado else ""


def _com_a_barra(d, pausa, xml):
    """A tela com a barra do endereço à vista: a página de um site a esconde, e um puxão curto para baixo a traz de volta."""
    if endereco_na_barra(xml) or em_tela_cheia(xml):
        return xml
    cursos_robo.arrastar_sem_embalo(d, nova.X_DO_ARRASTO, 1500, 1750, nova.TEMPO_DO_ARRASTO)
    pausa(1)
    return d.dump_hierarchy()


def _dados_da_aula(d, xml, duracoes, pausa):
    """
    A aula aberta como ela fica na lista: o módulo, o nome, o endereço, o tipo e a duração. O player chega depois da página, e a duração,
    depois dele: sem a espera, a aula em vídeo viraria um texto.
    """
    aula = aula_na_pagina(xml)
    da_lista = duracoes.get(nova._normal(aula["nome"]))
    com_o_player, tela = _esperar(d, pausa, tem_video, ESPERA_DO_PLAYER) if not tem_video(xml) else (True, xml)
    if com_o_player and not da_lista and not duracao(d, tela):
        tela = _esperar(d, pausa, lambda agora: duracao(d, agora), ESPERA_DO_PLAYER)[1]
    tela = _com_a_barra(d, pausa, tela)
    aula.update(endereco=endereco_na_barra(tela), tipo=VIDEO if com_o_player else DOCUMENTO if anexos_na_tela(tela) else PUBLICACAO)
    segundos = (duracao(d, tela) or da_lista) if com_o_player else None
    return dict(aula, **({"segundos": segundos} if segundos else {}), **({"abas": outras_abas(tela)} if outras_abas(tela) else {}))


def _modulos_do_antigo(xml):
    """Os módulos à vista na lista do visual antigo, como o modulos_da_aba os diz: o nome e a conta ("1/3") na mesma linha."""
    textos, pagina, achados = [no for no in _livres_do_video(xml) if no["classe"] == "TextView" and _texto(no)], _caixa_da_pagina(xml), []
    for conta in textos:
        total, meio = CONTA_DO_MODULO.fullmatch(_texto(conta)), cursos_robo._centro(conta["caixa"])[1]
        nome = next((no for no in textos if no["caixa"][2] <= conta["caixa"][0] and no["caixa"][1] <= meio <= no["caixa"][3]), None)
        if total and nome:
            achados.append((_texto(nome), int(total["total"]), [pagina[0], max(pagina[1], nome["caixa"][1] - FOLGA_DO_MODULO), pagina[2],
                                                               min(pagina[3], nome["caixa"][3] + FOLGA_DO_MODULO)]))
    return achados


def modulos_da_aba(xml):
    """Os módulos à vista na aba Aulas do 1º site, [(nome, quantas aulas ele tem, a caixa do botão)], na ordem da tela."""
    if _do_antigo(_nos(xml)):
        return _modulos_do_antigo(xml)
    achados = []
    for no in _nos(xml):
        modulo = MODULO_DA_ABA.fullmatch(_texto(no)) if no["classe"] == "Button" and TRECHO_DO_ID_DO_MODULO in no["id"] else None
        if modulo:
            achados.append((modulo["nome"], int(modulo["total"]), no["caixa"]))
    return achados


def aulas_da_aba(xml, de_cima=""):
    """
    As aulas à vista na aba Aulas do 1º site, [(o módulo, o nome da aula, o centro da linha)], de cima para baixo. Cada linha é do último
    botão de módulo em cima dela; as de antes do 1º botão à vista, do módulo de_cima, que a rolagem escondeu.
    """
    pagina, modulos, achadas = _caixa_da_pagina(xml) or (0, 0, 0, 0), modulos_da_aba(xml), []

    def do_modulo(y1):
        em_cima = [nome for nome, _total, caixa in modulos if caixa[3] - 10 <= y1]
        return em_cima[-1] if em_cima else de_cima
    if _do_antigo(_nos(xml)):
        # A cortada pelo vídeo ou pelo pé da página espera a rolagem: a leitura da tela pode dar só um pedaço da linha dela.
        quadro = quadro_do_video(xml)
        alto = quadro[3] if quadro else pagina[1]
        return [(do_modulo(no["caixa"][1]), _texto(no), cursos_robo._centro(no["caixa"])) for no in _linhas_do_antigo(_nos(xml))
                if no["caixa"][1] > alto and no["caixa"][3] < pagina[3]]
    for no in _nos(xml):
        x1, y1, x2, y2 = no["caixa"]
        linha = no["classe"] == "View" and no["clicavel"] and no["descricao"].strip() and x2 - x1 >= 0.9 * (pagina[2] - pagina[0])
        if linha and y2 - y1 >= ALTURA_DA_LINHA and y2 < pagina[3]:
            achadas.append((do_modulo(y1), " ".join(no["descricao"].split()), cursos_robo._centro(no["caixa"])))
    return achadas


def _modulo_aberto(xml, caixa):
    """Há a linha de uma aula, mesmo cortada, logo embaixo do botão (caixa) do módulo?"""
    if _do_antigo(_nos(xml)):
        return any(0 <= no["caixa"][1] - caixa[3] <= VAO_DA_LISTA for no in _nos(xml)
                   if no["classe"] == "CheckBox" or no["classe"] == "Image" and _texto(no) == MINIATURA)
    return any(no["classe"] == "View" and no["clicavel"] and no["descricao"].strip() and abs(no["caixa"][1] - caixa[3]) <= 10
               for no in _nos(xml))


def _o_de_cima(modulos, a_vista, ultimo):
    """O módulo que a rolagem escondeu logo acima do 1º botão à vista; sem nenhum à vista, o último da tela de antes."""
    if not a_vista:
        return ultimo
    lugar = modulos.index(a_vista[0][:2])
    return modulos[lugar - 1][0] if lugar else ""


def _aba(xml, nome):
    """A aba da página da aula no 1º site, pelo nome (no visual antigo, só um texto); None sem ela."""
    nos = _nos(xml)
    return _rotulado(nos, nome) or (next((no for no in nos if no["classe"] == "TextView" and _texto(no) == nome), None)
                                    if _do_antigo(nos) else None)


def _a_aula_tocada(d, numero, pausa, modulo, antes, antigo):
    """
    A página da aula da linha tocada na aba, com o nome dela à vista, ou "". antes: (a aula, o endereço) da página de onde o toque saiu. No
    visual antigo, o vídeo troca, e a página fica na altura em que estava, com o nome da aula nova lá em cima (31/12/2026, às 21h50): ela
    abre de novo pelo endereço novo da barra.
    """
    def chegou(tela):
        agora = aula_na_pagina(tela)
        return agora and nova._normal(agora["modulo"]) == nova._normal(modulo) and (agora, endereco_na_barra(tela)) != antes
    achada, xml = (None, "") if antigo else _esperar(d, pausa, chegou)
    for _ in range(VEZES_DO_ENDERECO_NOVO if antigo else 0):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        xml = _com_a_barra(d, pausa, d.dump_hierarchy())
        endereco = endereco_na_barra(xml)
        if not chegou(xml) and endereco not in ("", antes[1]):
            cursos_robo.pausar_o_que_toca(d, pausa)
            abrir_o_endereco(d, numero, endereco, pausa)
            xml = d.dump_hierarchy()
        achada = chegou(xml)
        if achada:
            break
    if achada:
        cursos_robo.pausar_o_que_toca(d, pausa)
    return xml if achada else ""


def abrir_a_aula_que_falta(d, numero, pausa, aulas, tocadas, linhas):
    """
    Pela aba Aulas do 1º site, a 1ª aula que falta em `aulas`, no 1º módulo que diz ter mais aulas do que as lidas dele: (a tela dela, [])
    ou, sem nenhuma por abrir, ("", os módulos do curso como a aba os mostra, [(nome, quantas aulas)]). A que não abriu, ("", None): sem
    ela e sem a conta dos módulos, a lista valeria como inteira. No 2º site, sem essa aba, ("", []).
    tocadas guarda as linhas já tocadas, para nenhuma voltar, e linhas, os nomes de cada módulo aberto, na ordem da tela.

    O botão da aula seguinte não passa por cima de um módulo vazio, e a aula sem vídeo nem o tem: em 26/12/2026, à 0h08, a lista do curso
    37 parou na 25ª das 33 aulas, antes de um módulo "0/0".
    """
    xml = d.dump_hierarchy()
    antes, aba = (aula_na_pagina(xml), endereco_na_barra(xml)), _aba(xml, ABA_DAS_AULAS)
    if not modulos_da_aba(xml) and not (aba and _tocar(d, xml, cursos_robo._centro(aba["caixa"]))
                                        and _esperar(d, pausa, modulos_da_aba, ESPERA_DO_PLAYER)[0]):
        return "", []
    lidas = [(nova._normal(aula["modulo"]), nova._normal(aula["nome"])) for aula in aulas]
    modulos, abertos, retrato_de_antes, de_cima = [], set(), None, ""
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        pe, a_vista = _caixa_da_pagina(xml)[3], modulos_da_aba(xml)
        modulos += [(nome, total) for nome, total, _caixa in a_vista if (nome, total) not in modulos]
        faltam = [nome for nome, total in modulos if total > sum(1 for modulo, _aula in lidas if modulo == nova._normal(nome))]
        a_tocar = None
        for modulo, nome, centro in aulas_da_aba(xml, _o_de_cima(modulos, a_vista, de_cima)):
            chave = (nova._normal(modulo), nova._normal(nome))
            daqui = linhas.setdefault(chave[0], [])
            daqui += [chave[1]] if chave[1] not in daqui else []
            if not a_tocar and modulo in faltam and chave not in lidas and chave not in tocadas:
                a_tocar = (chave, centro)
        de_cima = a_vista[-1][0] if a_vista else de_cima
        if a_tocar and _tocar(d, xml, a_tocar[1]):
            tocadas.add(a_tocar[0])
            tela = _a_aula_tocada(d, numero, pausa, a_tocar[0][0], antes, _do_antigo(_nos(xml)))
            return tela, [] if tela else None
        retrato = _retrato(xml)
        no_fim = retrato == retrato_de_antes
        # O botão sem lugar embaixo dele espera a rolagem: se o módulo já veio aberto (o da aula da página), o toque o fecharia.
        lugar = VAO_DA_LISTA if _do_antigo(_nos(xml)) else nova.FOLGA_DA_BORDA
        fechado = next(((nome, caixa) for nome, _total, caixa in a_vista if nome in faltam and nome not in abertos
                        and not _modulo_aberto(xml, caixa) and caixa[3] - caixa[1] >= ALTURA_DO_MODULO
                        and (caixa[3] <= pe - lugar or no_fim)), None)
        if fechado and _tocar(d, xml, cursos_robo._centro(fechado[1])):
            abertos.add(fechado[0])
            pausa(cursos_robo.PASSO_DA_ESPERA)
            continue
        if no_fim:
            break
        retrato_de_antes = retrato
        _rolar(d, pausa)
    return "", modulos


def _na_ordem_da_aba(aulas, modulos, linhas):
    """As aulas na ordem dos módulos da aba; dentro do módulo que ela mostrou inteiro, na ordem das linhas; no resto, na da leitura."""
    ordem = [nova._normal(nome) for nome, _total in modulos]
    nomes = {}
    for aula in aulas:
        nomes.setdefault(nova._normal(aula["modulo"]), []).append(nova._normal(aula["nome"]))

    def lugar(aula):
        modulo, nome = nova._normal(aula["modulo"]), nova._normal(aula["nome"])
        daqui = linhas.get(modulo) or []
        inteiro = all(outro in daqui for outro in nomes[modulo])
        return ordem.index(modulo) if modulo in ordem else len(ordem), daqui.index(nome) if inteiro else 0
    return sorted(aulas, key=lugar) if ordem else aulas


def _a_mesma(aula, outra):
    return all(aula[chave] == outra[chave] for chave in ("modulo", "nome", "endereco"))


def andar(d, numero, entrada, pausa, duracoes=None):
    """
    As aulas do curso da entrada, da 1ª à última: a página da entrada aberta, o botão da aula de antes até onde ele leva e o da seguinte,
    e, no 1º site, as aulas que os botões não alcançam pela aba Aulas (abrir_a_aula_que_falta), na ordem dela. duracoes: {nome normalizado:
    segundos}, do site cujo player não diz o tempo. ([aula], "", os módulos da aba, [(nome, quantas aulas)]) ou (as lidas até ali, o porquê
    fixo, []).
    """
    porque = abrir_o_endereco(d, numero, entrada, pausa)
    if porque:
        return [], porque, []
    for _ in range(MAXIMO_DE_AULAS):
        if not _para_a_vizinha(d, pausa, para_tras=True):
            break
    aulas, modulos, tocadas, linhas, comeco, xml = [], [], set(), {}, 0, d.dump_hierarchy()
    while xml and len(aulas) < MAXIMO_DE_AULAS:
        aula = _dados_da_aula(d, xml, duracoes or {}, pausa)
        ja_lida = next((lugar for lugar, outra in enumerate(aulas) if _a_mesma(aula, outra)), None)
        if ja_lida is None:
            aulas.append(aula)
            xml = _para_a_vizinha(d, pausa)
        else:
            # A já lida acaba só este pedaço do caminho, que vem logo antes dela: ainda pode faltar aula.
            if ja_lida < comeco:
                aulas[ja_lida:] = aulas[comeco:] + aulas[ja_lida:comeco]
            xml = ""
        if not xml:
            xml, modulos = abrir_a_aula_que_falta(d, numero, pausa, aulas, tocadas, linhas)
            comeco = len(aulas)
            if modulos is None:
                return aulas, AULA_DA_LISTA_FECHADA, []
    return _na_ordem_da_aba(aulas, modulos, linhas), "", modulos


# --- A lista das aulas no mapa ---
# Nenhuma aula daqui fica de fora, nem o vídeo que outro produto já tem com o mesmo nome e a mesma duração. O Rafael, em 31/12/2026, às 16h00,
# das 7 que o Claude ia só conferir pela página: "As outras 7 parecem repetidas não, você vai assistir tudo, é para assistir tudo"
# (DECISOES.md, Monitor, deploy e servidor).


def guardar_a_lista(numero, lista, agora=None):
    """
    A lista das aulas do curso no mapa, com as marcas das de antes (gravada, vista) pelo módulo e pelo nome. As de mesmo nome no mesmo
    módulo ficam cada uma com as suas, na ordem: com as da última, a que falta gravar passaria por gravada.
    """
    momento = cursos_robo._texto(cursos_robo._agora(agora))
    lista = [dict(aula) for aula in lista]

    def mudar(dados):
        marcas = {}
        for aula in dados.get("lista") or []:
            marcas.setdefault((nova._normal(aula.get("modulo")), nova._normal(aula.get("nome"))), []).append(aula)
        for aula in lista:
            iguais = marcas.get((nova._normal(aula["modulo"]), nova._normal(aula["nome"])))
            antes = iguais.pop(0) if iguais else {}
            aula.update({chave: antes[chave] for chave in ("gravada_em", "sem_video", "vista_em") if chave in antes})
        dados.update(lista=lista, lista_em=momento)
        dados.pop("lista_sem_bater", None)
    cursos_robo._mudar_o_curso(numero, mudar)


def descrever_a_lista(numero, lista):
    """A lista do curso só em números: as aulas, os tipos e os minutos de vídeo que faltam gravar."""
    tipos = ", ".join(f"{sum(1 for aula in lista if aula['tipo'] == tipo)} {tipo}" for tipo in (VIDEO, DOCUMENTO, PUBLICACAO)
                      if any(aula["tipo"] == tipo for aula in lista))
    minutos = sum(aula.get("segundos") or 0 for aula in lista if _por_gravar(aula)) // 60
    sem = sum(1 for aula in lista if aula["tipo"] == VIDEO and not aula.get("segundos"))
    sem_endereco = sum(1 for aula in lista if not aula.get("endereco"))
    abas = sum(1 for aula in lista if aula.get("abas"))
    return (f"curso {numero}: {len(lista)} aula(s) ({tipos}), {minutos} min de vídeo por gravar"
            + (f", {sem} vídeo(s) sem a duração" if sem else "") + (f", {sem_endereco} sem o endereço" if sem_endereco else "")
            + (f", {abas} com outra aba além do texto" if abas else ""))


def preparar_a_lista(d, numero, pausa):
    """
    A lista das aulas do curso lida pela vez, quando ela chega a ele, ou pelo explorar: cada entrada andada da 1ª à última aula. Só a
    inteira é guardada. (True, a lista em números) ou (False, o porquê fixo).
    """
    dados = entradas_dos_cursos().get(str(numero))
    if not dados:
        return False, f"a lista do curso {numero} não foi lida ({SEM_AS_ENTRADAS})"
    lista, esperadas, contas = [], dados.get("aulas") or 0, {}
    duracoes = {nova._normal(nome): segundos for nome, segundos in (dados.get("duracoes") or {}).items()}
    for vez, entrada in enumerate(dados["entradas"], 1):
        lidas, total = ({}, None) if duracoes else ler_as_duracoes(d, numero, entrada, pausa)
        esperadas = esperadas or total or 0
        aulas, porque, modulos = andar(d, numero, entrada, pausa, {**lidas, **duracoes})
        if porque or not aulas:
            if aulas:
                nova.guardar_a_lista_sem_bater(numero, lista + aulas)
            return False, f"a lista do curso {numero} não foi lida (a entrada {vez}: {porque or 'nenhuma aula'})"
        contas[tuple(modulos)] = sum(total for _nome, total in modulos)
        ja = {(aula["modulo"], aula["nome"]) for aula in lista}
        lista += [aula for aula in aulas if (aula["modulo"], aula["nome"]) not in ja]
    # A conta da aba do próprio curso vale mais que a que veio com as entradas.
    esperadas = sum(contas.values()) or esperadas
    if esperadas and len(lista) != esperadas:
        nova.guardar_a_lista_sem_bater(numero, lista)      # à parte, para o Claude ver qual aula falta (o mapa.json do pacote)
        return False, f"a lista do curso {numero} não bateu: {len(lista)} aula(s), e o site diz {esperadas}"
    guardar_a_lista(numero, lista)
    return True, descrever_a_lista(numero, cursos_robo.lista_do_curso(numero))


def tipo_da(aula):
    return (aula or {}).get("tipo")


def _por_gravar(aula):
    return not aula.get("gravada_em") and not aula.get("vista_em")


def _cursos_com_entradas():
    """Os cursos daqui que o Claude já mandou, na ordem: os outros ainda não entram na fila."""
    entradas = entradas_dos_cursos()
    return [numero for numero in ORDEM if str(numero) in entradas]


def aula_por_gravar(pular=(), mapa=None):
    """(curso, aula) da 1ª aula daqui por gravar, na ordem; para no curso da vez sem a lista. None sem nada."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in _cursos_com_entradas():
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not lista:
            return None
        for indice, aula in enumerate(lista, 1):
            if _por_gravar(aula) and (numero, indice) not in pular:
                return numero, indice
    return None


def curso_sem_a_lista(mapa=None, agora=None):
    """O curso da vez ainda sem a lista das aulas, que a própria vez lê; None sem ele ou na espera da leitura que falhou."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in _cursos_com_entradas():
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not lista:
            return None if nova._lista_na_espera(numero, agora) else numero
        if any(map(_por_gravar, lista)):
            return None
    return None


def curso_sem_preparo(mapa=None):
    """O porquê fixo de a vez parar aqui (o curso da vez sem a lista das aulas); "" sem isso."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in _cursos_com_entradas():
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not lista:
            return f"o curso {numero} sem a lista das aulas (curso:guardado:lista:{numero})"
        if any(map(_por_gravar, lista)):
            return ""
    return ""


anotar_a_lista_nao_lida = nova.anotar_a_lista_nao_lida


def tem_caminho(numero, indice, mapa=None):
    """A aula tem o caminho da gravação? Todas daqui têm."""
    lista = cursos_robo.lista_do_curso(numero, mapa or cursos_robo.mapa_das_aulas())
    return 0 < indice <= len(lista) and tipo_da(lista[indice - 1]) in (VIDEO, DOCUMENTO, PUBLICACAO)


def ir_para_a_aula(d, numero, indice, pausa):
    """
    A aula `indice` da lista aberta, com a página no alto e o vídeo pausado: a que já está na tela, a seguinte à da tela, pelo botão, ou
    pelo endereço dela. (True, "") ou (False, o porquê fixo).
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 1 <= indice <= len(lista):
        return False, cursos_robo.FORA_DA_LISTA
    aula, xml = lista[indice - 1], d.dump_hierarchy()
    if em_tela_cheia(xml):
        sair_da_tela_cheia(d, pausa)
        xml = d.dump_hierarchy()
    if not e_a_aula(xml, aula) and indice > 1 and e_a_aula(xml, lista[indice - 2]):
        xml = _para_a_vizinha(d, pausa) or xml
    if not e_a_aula(xml, aula):
        porque = abrir_o_endereco(d, numero, aula.get("endereco") or "", pausa)
        if porque:
            return False, porque
        xml = d.dump_hierarchy()
    if not e_a_aula(xml, aula):
        return False, OUTRA_AULA
    cursos_robo.pausar_o_que_toca(d, pausa)
    return (True, "") if _voltar_ao_alto(d, pausa, aula) else (False, SEM_O_ALTO)


# --- O texto, os links, os anexos e os comentários da página ---
TELAS_DA_PAGINA = 60        # a lista do curso 40, com mais de 120 aulas, tem umas 33
FIXO_DA_PAGINA = re.compile(r"Current page:.*|Aulas|Conteúdo|Anexos|Voltar|Lista|Concluir|Concluída|Anterior|Próximo|Descrição|logo"
                            r"|\+ \d+|Informações da aula|-?(?:\d+:)?\d{1,2}:\d{2}|\w|•|⏤|—|\d+ Curtidas?|\s*"
                            # No visual antigo, o caminho, o andamento e o pé do site.
                            rf"|{CAMINHO_DO_ANTIGO}|{TODOS_OS_MODULOS}|\d+%|Copyright ©.*|Meus Cursos|Ajuda & Suporte|Mudar para .*produtor", re.I)
QUANDO_COMENTOU = re.compile(r"(?:há )?(?:(?:cerca|mais|menos) de |quase )?(?:um|uma|\d+) (?:ano|mês|mes|semana|dia|hora|minuto|segundo)"
                             r"(?:s|es)?(?: atrás)?|agora", re.I)
DE_UM_COMENTARIO, DE_UMA_RESPOSTA = "Comentário, há", "Resposta, há"
MESMA_LINHA, VAO_ATE_A_HORA = 15, 30        # px: entre os meios do nome e do "há 2 dias", e do nome comprido até ele, na linha de baixo
CLASSES_SEM_TEXTO = ("Button", "ToggleButton", "Image", "ImageView", "EditText", "CheckBox", "SeekBar", "ProgressBar")
SEM_O_TEXTO = nova.SEM_O_TEXTO


def _nomes_dos_comentarios(nos):
    """
    {posição do nó: o que vai no lugar dele} na aba Comentários do site das abas: o "há 2 dias" diz se é um comentário ou uma resposta,
    que começa mais à direita, e o nome de quem escreveu sai (""). Na leitura da tela, o nome vem depois dos botões do comentário de cima
    e antes do "há 2 dias" dele: na mesma linha ou, o comprido, na de cima (e, no pé da tela, sem a hora à vista).
    """
    trocas, antes, depois_do_botao = {}, None, False
    for i, no in enumerate(nos):
        texto = _texto(no)
        if not texto or no["classe"] in CLASSES_SEM_TEXTO:
            depois_do_botao = depois_do_botao or bool(texto)
            continue
        if not QUANDO_COMENTOU.fullmatch(texto):
            if depois_do_botao:
                trocas[i] = ""
            antes = i
            continue
        x1, y1, _x2, _y2 = no["caixa"]
        nome = nos[antes]["caixa"] if antes is not None else None
        if nome and (nome[2] <= x1 + 5 and abs(nome[1] + nome[3] - y1 - no["caixa"][3]) <= 2 * MESMA_LINHA
                     or abs(nome[0] - x1) <= 5 and 0 <= y1 - nome[3] <= VAO_ATE_A_HORA):
            trocas[antes], x1 = "", nome[0]
        trocas[i] = f"{DE_UMA_RESPOSTA if x1 >= RECUO_DA_RESPOSTA else DE_UM_COMENTARIO} {texto.removeprefix('há ')}"
        antes, depois_do_botao = None, False
    return trocas


def textos_da_pagina(xml, na_aba_dos_comentarios=False):
    """
    Os textos da página na tela, na ordem: sem os botões (e, com eles, os nomes de quem comentou), sem o player e sem o que toda página
    tem. O "4 meses" de um comentário diz onde ele começa. Na aba Comentários, sem os nomes, que lá são textos (_nomes_dos_comentarios).
    """
    nos, player, aba = _nos(xml), quadro_do_video(xml), aba_dos_comentarios(xml)[0]
    trocas = _nomes_dos_comentarios(nos) if na_aba_dos_comentarios else {}
    # O nome da aba Comentários não é texto da página: no outro site, essa palavra separa o texto da aula dos comentários.
    fora = [caixa for caixa in (player, aba and aba["caixa"]) if caixa]
    textos, nos_comentarios = [], False
    for i, no in enumerate(nos):
        if no["classe"] in CLASSES_SEM_TEXTO or any(nova._dentro(cursos_robo._centro(no["caixa"]), caixa) for caixa in fora):
            continue
        for valor in (trocas.get(i, _texto(no)), " ".join(no["descricao"].split())):
            if QUANDO_COMENTOU.fullmatch(valor):
                valor = f"{DE_UM_COMENTARIO} {valor.removeprefix('há ')}"
            elif not valor or FIXO_DA_PAGINA.fullmatch(valor):
                continue
            nos_comentarios = nos_comentarios or valor == TITULO_DOS_COMENTARIOS
            if not textos or textos[-1] != valor:
                textos.append(valor)
    return textos


def links_na_tela(xml):
    """
    Os links à vista e livres para o dedo, [(texto, endereço escrito ou "", o ponto onde o dedo o segura)], sem o Voltar, as abas e a
    barra de baixo.
    """
    links, nos = [], _nos(xml)
    barra = min((no["caixa"][1] for no in _na_barra_de_baixo(nos)), default=None)
    # No site das abas, só os do texto: com a outra aba aberta, cada aula da lista também é um link.
    do_texto = next((no["caixa"] for no in nos if no["id"] == ID_DO_TEXTO), None)
    if do_texto is None and any(no["id"] == ID_DA_AULA for no in nos):
        return []
    for no in nos:
        texto, ponto = " ".join((no["descricao"] or no["texto"]).split()), cursos_robo.pontos_do_link(no["caixa"])[0]
        if do_texto and not nova._dentro(ponto, do_texto):
            continue
        if (no["classe"] != "View" or not no["clicavel"] or not texto or FIXO_DA_PAGINA.fullmatch(texto) or proibido(no)
                or TRECHO_DO_ID_DA_ABA in no["id"] or (barra is not None and ponto[1] >= barra - 20)):
            continue
        achado = nova.LINK.search(texto)
        links.append((texto, achado.group(0) if achado else "", ponto))
    return links


def enderecos_no_texto(textos):
    """
    Os endereços escritos no meio das frases da página, na ordem e sem a pontuação do fim, só até os comentários dos alunos: nas aulas
    16, 18, 20, 22 e 23 do curso 37 (28/12/2026), o "Guia dos efeitos: https://..." era só um texto, sem link nenhum, e o guia não foi
    lido; na 28, a linha com dois endereços era um link só, para o primeiro.
    """
    achados = []
    for texto in textos[:textos.index(TITULO_DOS_COMENTARIOS)] if TITULO_DOS_COMENTARIOS in textos else textos:
        for achado in nova.LINK.findall(texto):
            endereco = achado.rstrip(".,;:!?)]}\"'”»")
            if endereco not in achados:
                achados.append(endereco)
    return achados


def _ir_ao_texto(d, pausa):
    """No site das abas, a aba do texto aberta (a de Aulas mostra a lista)."""
    xml = d.dump_hierarchy()
    aba = _aba(xml, ABA_DO_TEXTO)
    if aba and _tocar(d, xml, cursos_robo._centro(aba["caixa"])):
        pausa(cursos_robo.PASSO_DA_ESPERA)


def aba_dos_comentarios(xml):
    """
    (a aba Comentários do site das abas, quantos ela diz que há) ou (None, None): só alguns produtos dele a têm, depois de Aulas e
    Conteúdo, e a conta só aparece com ela aberta ("Current page: Comentários 0", 31/12/2026).
    """
    nos = _nos(xml)
    if not any(no["id"] == ID_DA_AULA for no in nos):
        return None, None
    for no in nos:
        achado = ABA_COM_A_CONTA.fullmatch(" ".join((no["descricao"] or no["texto"]).split()))
        if achado and no["clicavel"]:
            return no, int(achado.group("quantos")) if achado.group("quantos") else None
    return None, None


def _abrir_as_respostas(d, xml, pausa, tocados, folga=FOLGA_DA_RESPOSTA):
    """
    As respostas dos comentários à vista, abertas uma a uma, só para ler: o "1 comentário" embaixo de cada um, pelo id dele (tocados,
    {id: vezes}), porque o toque seguinte as esconderia. O que não mudou nada na tela é tocado mais uma vez, e o botão perto demais do pé
    da página, onde não dá para ver isso, espera a rolagem (folga). Devolve a tela com elas abertas.
    """
    while True:
        pe = (_caixa_da_pagina(xml) or (0, 0, 0, 0))[3]
        botao = next((no for no in _nos(xml) if no["classe"] == "Button" and TRECHO_DO_ID_DO_MODULO in no["id"]
                      and tocados.get(no["id"], 0) < VEZES_NAS_RESPOSTAS and no["caixa"][3] + folga <= pe
                      and BOTAO_DAS_RESPOSTAS.fullmatch(_texto(no))), None)
        if not botao:
            return xml
        tocou = _tocar(d, xml, cursos_robo._centro(botao["caixa"]))
        pausa(1)
        depois = d.dump_hierarchy()
        abriu = not folga or _retrato(depois) != _retrato(xml)
        tocados[botao["id"]] = VEZES_NAS_RESPOSTAS if abriu or not tocou else tocados.get(botao["id"], 0) + 1
        xml = depois


def _retrato(xml):
    """O que a tela da página mostra, para saber se ela mudou."""
    return [(no["classe"], no["texto"], no["descricao"], no["caixa"]) for no in _nos(xml)]


def _ler_a_aba_dos_comentarios(d, pasta, pausa, lidas):
    """
    Os comentários do site das abas, com as respostas abertas, lidos antes do texto da aula, com a página no alto: (as linhas, quantos o
    site diz, as telas). Só lendo: o campo, o Comentar e o Responder nunca são tocados, e o nome de quem escreveu não fica. No fim, a
    página volta ao alto e à aba do texto. Sem a aba, ([], None, 0).
    """
    xml = d.dump_hierarchy()
    aba, _quantos = aba_dos_comentarios(xml)
    if not aba or not _tocar(d, xml, cursos_robo._centro(aba["caixa"])):
        return [], None, 0
    pausa(cursos_robo.PASSO_DA_ESPERA)
    textos, ditos, telas, antes, tocados = [], None, 0, None, {}
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        ditos = aba_dos_comentarios(xml)[1] if ditos is None else ditos
        if not ditos:
            break
        xml = _abrir_as_respostas(d, xml, pausa, tocados)
        retrato = _retrato(xml)
        if retrato == antes:
            # A página não anda mais: o botão do último comentário pode estar no pé dela, onde a resposta só aparece depois da rolagem.
            vezes = dict(tocados)
            _abrir_as_respostas(d, xml, pausa, tocados, folga=0)
            if tocados == vezes:
                break
            _rolar(d, pausa)
            continue
        antes, telas = retrato, telas + 1
        if lidas is not None:
            lidas.append(xml)
        cursos_robo.guardar_a_tela(d, os.path.join(pasta, f"comentarios_{telas:02d}.jpg"))
        textos = cursos_robo.juntar_os_textos(textos, textos_da_pagina(xml, na_aba_dos_comentarios=True))
        _rolar(d, pausa)
    for _ in range(telas):
        # Com as abas à vista, a página está no alto: puxada dali, o Chrome a recarregaria.
        if _rotulado(_nos(d.dump_hierarchy()), ABA_DO_TEXTO):
            break
        _rolar(d, pausa, para_cima=True)
    _ir_ao_texto(d, pausa)
    # Antes do 1º comentário fica o que é da página: o módulo e o nome da aula.
    primeiro = next((i for i, linha in enumerate(textos) if linha.startswith(DE_UM_COMENTARIO)), 0)
    return textos[primeiro:], ditos, telas


def _rolar(d, pausa, para_cima=False):
    """A página rolada pela margem esquerda, sem o embalo, com o dedo longe da barra de baixo e do player."""
    de_y, ate_y = (900, 1900) if para_cima else (1900, 900)
    cursos_robo.arrastar_sem_embalo(d, nova.X_DO_ARRASTO, de_y, ate_y, nova.TEMPO_DO_ARRASTO)
    pausa(1)


def _ler_a_pagina(d, pasta, pausa, lidas=None):
    """
    A página da aula lida do alto ao fim: uma foto de cada tela, o texto na ordem (com os comentários, sem os nomes), os links com o
    endereço (também o que só está escrito no texto, enderecos_no_texto), os anexos e quantos comentários o site diz. (textos,
    [(texto, endereço)], telas, anexos, a conta ou None). `lidas`, a lista de quem chama, recebe cada tela lida (nova.ver_o_que_mudou).
    """
    textos, links, anexos, antes = [], [], {}, None
    da_aba, ditos, telas_da_aba = _ler_a_aba_dos_comentarios(d, pasta, pausa, lidas)
    telas = 0
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        retrato = _retrato(xml)
        if retrato == antes:
            break
        antes = retrato
        telas += 1
        if lidas is not None:
            lidas.append(xml)
        ditos = conta_dos_comentarios(xml) if ditos is None else ditos
        cursos_robo.guardar_a_tela(d, os.path.join(pasta, f"tela_{telas:02d}.jpg"))
        textos = cursos_robo.juntar_os_textos(textos, textos_da_pagina(xml))
        a_vista = links_na_tela(xml)
        for texto, endereco, ponto in a_vista:
            # O "clique aqui" pode levar a outro endereço na linha de baixo ou na tela seguinte: sai pelo endereço, não pelo nome.
            repetido = sum(1 for outro, _end, _ponto in a_vista if outro == texto) > 1 or cursos_robo.NOME_DE_QUALQUER_LINK.fullmatch(texto)
            if not repetido and any(lido == texto for lido, _end in links):
                continue
            achado = (texto, endereco or cursos_robo.endereco_do_link(d, ponto, pausa))
            if achado not in links:
                links.append(achado)
        nova.trazer_os_anexos(d, xml, pasta, anexos, pausa, anexos_na_tela, _tocar, pagina_de_aula)
        _rolar(d, pausa)
    lidos = {cursos_robo.marca_do_link(endereco) for _texto_do_link, endereco in links}
    links += [(endereco, endereco) for endereco in enderecos_no_texto(textos) if cursos_robo.marca_do_link(endereco) not in lidos]
    # Os comentários depois do texto, com o título deles, como nos outros sites: o endereço que um aluno escreveu não é da aula.
    return textos + ([TITULO_DOS_COMENTARIOS, *da_aba] if da_aba else []), links, telas + telas_da_aba, list(anexos.values()), ditos


def _voltar_ao_alto(d, pausa, aula):
    """
    A página subida até o alto da aula: o nome dela à vista e, na aula em vídeo, o player inteiro. No alto, ela nunca é puxada para
    baixo, porque o Chrome a recarregaria. Sem isso, False (quem chama a abre de novo pelo endereço).
    """
    antes = None
    for _ in range(TELAS_DA_PAGINA):
        xml = d.dump_hierarchy()
        no_alto = e_a_aula(xml, aula)
        if no_alto and (tipo_da(aula) != VIDEO or player_inteiro(xml)):
            return True
        retrato = [(no["classe"], no["caixa"]) for no in _nos(xml)]
        if no_alto and retrato == antes:
            # A página não anda mais: o player dela é que é mais baixo que o de costume.
            return tem_video(xml)
        antes = retrato
        _rolar(d, pausa, para_cima=True)
    return False


def guardar_a_aula_sem_video(d, numero, indice, pausa=None, agora=None, vigiar=None, tipo=cursos_robo.SEM_VIDEO, aberta=False):
    """
    A página da aula guardada na pasta das aulas, como as dos cursos de antes: as telas, o texto com os comentários, os links abertos só
    para ver, os anexos e o aula.json de números. Também a página da aula em vídeo (tipo=PAGINA_DA_VIDEOAULA, já aberta). (pasta,
    aula.json) ou (None, {"problema": o porquê}): a pasta pela metade sai.
    """
    pausa = pausa or time.sleep
    if not aberta:
        abriu, porque = ir_para_a_aula(d, numero, indice, pausa)
        if not abriu:
            return None, {"problema": f"a aula não abriu ({porque})"}
    momento = cursos_robo._agora(agora)
    pasta = nova._pasta_da_aula(numero, indice, momento)
    try:
        _ir_ao_texto(d, pausa)
        lidas = []
        textos, links, telas, anexos, ditos = _ler_a_pagina(d, pasta, pausa, lidas)
        nova.ver_o_que_mudou(d, numero, indice, lidas, _nos)
        links += nova.links_dos_documentos(pasta, nova.nomes_dos_trazidos(anexos), links)
        abertos, porque = nova._abrir_os_links_da_aula(d, pasta, links, pausa, vigiar, numero, indice, momento, pagina_de_aula)
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    aula = cursos_robo.lista_do_curso(numero)[indice - 1]
    do_alto = {nova._normal(aula.get(chave)) for chave in ("modulo", "nome")}
    if porque or not (anexos or any(nova._normal(texto) not in do_alto for texto in textos)):
        # A página só com o nome da aula não diz nada que a lista já não diga.
        shutil.rmtree(pasta, ignore_errors=True)
        return None, {"problema": porque or SEM_O_TEXTO}
    nova._escrever_o_texto(pasta, textos or [SEM_O_TEXTO], links, abertos, anexos)
    info = {"curso": int(numero), "aula": int(indice), "gravada_em": cursos_robo._texto(momento), "tipo": tipo, "problema": "",
            "telas": telas, "linhas": len(textos), **nova._numeros_dos_links(links, abertos),
            "comentarios": sum(1 for linha in textos if linha.startswith((DE_UM_COMENTARIO, DE_UMA_RESPOSTA))),
            "comentarios_no_site": ditos or 0,
            **nova.numeros_dos_anexos(anexos)}
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    return pasta, info


guardar_a_publicacao = guardar_o_documento = guardar_a_aula_sem_video


def em_numeros(info):
    """A página guardada, só em números, para o registro e o log."""
    sem_vir = f" ({info['anexos_sem_vir']} sem vir)" if info["anexos_sem_vir"] else ""
    return (f"{info['telas']} tela(s), {info['linhas']} linha(s), {info['links']} link(s) ({info['links_abertos']} aberto(s)), "
            f"{info['anexos']} anexo(s){sem_vir}, {info['comentarios']} de {info['comentarios_no_site']} comentário(s)")


# --- O vídeo ---
# As teclas que o player do quadro fechado aceita, em foco: f, a tela cheia, e a seta para a esquerda, 10 s para trás. O 0, o Home e a tecla
# de mídia de voltar não mexem nele (28/12/2026).
TECLA_DA_TELA_CHEIA, TECLA_DE_VOLTAR = "KEYCODE_F", "KEYCODE_DPAD_LEFT"
VOLTAS_PELA_SETA = 150      # vezes, no máximo: a aula mais longa do site do quadro fechado tem uns 23 min
# A barra do tempo desse player não está na leitura da tela: a ponta em que o vídeo começa fica a estes px da esquerda e do pé dele, e o
# toque ali a pega mesmo com os botões escondidos (28/12/2026: de 74 s ao 0:00).
PONTA_DA_BARRA_DO_QUADRO = (64, 152)
# Leituras seguidas (2 s cada) do vídeo carregando, sem andar, até ele ser posto de novo no ponto em que está.
PRESO_AO_CARREGAR = 5


def tocar_o_video(d, pausa):
    """
    O vídeo tocando, conferido pela sessão de mídia do Chrome: o pausado volta pela tecla de mídia, sem toque na tela; o que ainda não
    tem sessão, pelo play da página (no site do quadro fechado, o meio dele); e o que fica carregando, sem andar, uma vez de novo
    (_destravar). True com ele tocando.
    """
    tocado, preso = False, 0
    for _ in range(cursos_robo.ESPERA_DO_PLAY // cursos_robo.PASSO_DA_ESPERA):
        midia = cursos_robo.midia_do_chrome(d)
        if midia and midia["estado"] == "tocando":
            return True
        preso = preso + 1 if midia and midia["estado"] == "carregando" else 0
        if preso == PRESO_AO_CARREGAR:
            _destravar(d, pausa)
        if not tocado and not cursos_robo._tocando_ou_carregando(midia):
            tocado = True
            if midia:
                cursos_robo._saida(d, ["input", "keyevent", cursos_robo.TECLAS_DA_MIDIA["tocar"]])
            else:
                xml = d.dump_hierarchy()
                play, quadro = _rotulado(_nos(xml), TOCAR_O_VIDEO), quadro_do_video(xml)
                _tocar(d, xml, cursos_robo._centro(play["caixa"] if play else quadro) if play or quadro else None)
        pausa(cursos_robo.PASSO_DA_ESPERA)
    return False


def _destravar(d, pausa):
    """O vídeo que não anda pausado e tocado de novo: no começo dele, pela ponta da barra (voltar_ao_comeco); no meio, onde está."""
    if _no_comeco(d):
        voltar_ao_comeco(d, pausa)
    else:
        cursos_robo.pausar_o_que_toca(d, pausa)
    cursos_robo._saida(d, ["input", "keyevent", cursos_robo.TECLAS_DA_MIDIA["tocar"]])


def _no_comeco(d):
    midia = cursos_robo.midia_do_chrome(d)
    return bool(midia) and midia["posicao"] <= cursos_robo.COMECO_DO_REINICIAR


# O lugar do player do quadro fechado em que o dedo não pega botão nenhum (os dele ficam no meio, no alto e embaixo): partes da largura e
# da altura.
LUGAR_DO_FOCO = (0.1, 0.5)


def por_o_player_em_foco(d, pausa):
    """
    No site do quadro fechado, as teclas só chegam ao player com ele em foco: um toque num lugar dele sem botão, que também liga o som, e o
    vídeo pausado de novo.

    Em 28/12/2026, no curso 38, a página abria o vídeo já com a sessão de mídia: nada tocava no player, o foco ficava no Próximo, e nem o
    começo nem a tela cheia pegavam (as aulas de vídeo em pé, na página, ficam com 300 px de largura).
    """
    xml = d.dump_hierarchy()
    if not quadro_fechado(xml) or em_tela_cheia(xml):
        return
    x1, y1, x2, y2 = quadro_do_video(xml)
    if _tocar(d, xml, (round(x1 + LUGAR_DO_FOCO[0] * (x2 - x1)), round(y1 + LUGAR_DO_FOCO[1] * (y2 - y1)))):
        pausa(1)
        cursos_robo.pausar_o_que_toca(d, pausa)


# O vídeo em pé dentro do player deitado da página tem o preto do player dos dois lados. Um dos lados pode ter o número da conta por cima.
PRETO, LADO_PRETO, LADO_COM_O_NUMERO, MEIO_COM_IMAGEM = 10, 0.995, 0.85, 0.3
ESPERA_SEM_OS_BOTOES = 4    # s tocando até os botões do player saírem de cima da imagem


def video_em_pe(d, xml):
    """O vídeo que toca é mais alto do que largo, pelos dois lados pretos do player na página; None sem dar para dizer."""
    caixa = quadro_do_video(xml)
    if not caixa:
        return None
    imagem = d.screenshot().convert("L").crop(tuple(caixa))
    largura, altura = imagem.size

    def pretos(de, ate):
        parte = imagem.crop((round(largura * de), round(altura * 0.05), round(largura * ate), round(altura * 0.95)))
        return sum(parte.histogram()[:PRETO + 1]) / (parte.width * parte.height)
    lados, meio = sorted((pretos(0.02, 0.25), pretos(0.75, 0.98))), pretos(0.4, 0.6)
    if meio > 1 - MEIO_COM_IMAGEM:
        return None
    return lados[1] >= LADO_PRETO and lados[0] >= LADO_COM_O_NUMERO


# O menu do player do quadro fechado, que só a foto da tela mostra: a engrenagem, a estes px da direita e do pé dele, abre as Configurações;
# a linha da Velocidade, a lista delas; e a de sempre é "1.0x - Normal". Tocada, o menu se fecha sozinho. O player abre cada aula em 1.50x,
# também depois de a normal ser escolhida noutra (28/12/2026).
ENGRENAGEM_DO_QUADRO = (169, 74)
CAMINHO_DA_NORMAL = ((re.compile(r"\bconfigura", re.I), re.compile(r"\bvelocidade\b", re.I)),
                     (re.compile(r"\bvelocidade\b", re.I), re.compile(r"\bnormal\b", re.I)))
ESPERA_DO_AVISO_DO_CHROME = 6   # s: o "Para sair da tela cheia" fica por cima da engrenagem logo depois de ela abrir


def _linha_do_menu(linhas, titulo, procurada):
    """O meio da 1ª linha procurada embaixo do título do menu; None sem os dois. O vídeo atrás dele também pode ter essas palavras."""
    alto = min((ponto[1] for texto, ponto in linhas if titulo.search(texto)), default=None)
    abaixo = [ponto for texto, ponto in linhas if alto is not None and ponto[1] > alto and procurada.search(texto)]
    return min(abaixo, key=lambda ponto: ponto[1], default=None)


def por_na_velocidade_normal(d, pausa):
    """
    No site do quadro fechado, com o vídeo pausado em tela cheia: a velocidade normal escolhida no menu do player, lido na foto da tela.
    True com a opção tocada; se ela pegou, a gravação confere pela sessão de mídia (cursos_robo.OUTRA_VELOCIDADE).
    """
    xml = d.dump_hierarchy()
    if not quadro_fechado(xml) or not em_tela_cheia(xml):
        return False
    pausa(ESPERA_DO_AVISO_DO_CHROME)
    _x1, _y1, x2, y2 = quadro_do_video(xml)
    ponto = (x2 - ENGRENAGEM_DO_QUADRO[0], y2 - ENGRENAGEM_DO_QUADRO[1])
    for titulo, procurada in CAMINHO_DA_NORMAL:
        if not _tocar(d, xml, ponto):
            return False
        pausa(cursos_robo.PASSO_DA_ESPERA)
        ponto = _linha_do_menu(cursos_robo.linhas_da_foto(d.screenshot()), titulo, procurada)
    if not _tocar(d, xml, ponto):
        return False
    pausa(cursos_robo.PASSO_DA_ESPERA)
    return True


def acertar_o_comeco(d, numero, aula, pausa, visto=None):
    """
    Antes de o gravador ligar, com o celular mudo: o vídeo toca uns segundos, prova que anda e volta ao começo, pausado. O que não anda
    tem a página aberta de novo pelo endereço, uma vez. True com o vídeo que anda. visto: recebe se o vídeo do site do quadro fechado é em
    pé ("em_pe", video_em_pe) e a "velocidade" dele, quando não é a normal.

    Em 27/12/2026, a aula 4 do curso 32 só mostrou de onde o site a retomava (23 min) com o gravador ligado; a volta ao começo religou o
    gravador no meio, e o vídeo ficou preso no 1º quadro, "tocando", por quase 2 h, duas vezes, porque a página presa seguiu aberta.
    """
    for vez in (1, 2):
        if tocar_o_video(d, pausa):
            fechado = quadro_fechado(d.dump_hierarchy())
            if fechado and visto is not None:
                pausa(ESPERA_SEM_OS_BOTOES)
                visto["velocidade"] = (cursos_robo.midia_do_chrome(d) or {}).get("velocidade")
                visto["em_pe"] = video_em_pe(d, d.dump_hierarchy())
            cursos_robo.pausar_o_que_toca(d, pausa)
            midia = cursos_robo.midia_do_chrome(d)
            if fechado or midia and midia["posicao"] > cursos_robo.COMECO_DO_REINICIAR:
                voltar_ao_comeco(d, pausa)
            return True
        if vez == 1 and (abrir_o_endereco(d, numero, aula.get("endereco") or "", pausa) or not _voltar_ao_alto(d, pausa, aula)):
            break
    return False


def _ao_comeco_do_quadro(d, xml, pausa):
    """
    No site do quadro fechado, com o player em foco e o vídeo pausado: o toque na ponta da barra do tempo, pelo lugar dela no player, e, sem
    ele, a seta para a esquerda, de 10 em 10 s. True com o vídeo no começo.
    """
    if not quadro_fechado(xml) or cursos_robo.campo_em_foco(xml) is not None:
        return False
    x1, _y1, _x2, y2 = quadro_do_video(xml)
    if _tocar(d, xml, (x1 + PONTA_DA_BARRA_DO_QUADRO[0], y2 - PONTA_DA_BARRA_DO_QUADRO[1])):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        cursos_robo.pausar_o_que_toca(d, pausa)
    antes = None
    for _ in range(VOLTAS_PELA_SETA):
        midia = cursos_robo.midia_do_chrome(d)
        if not midia or antes is not None and midia["posicao"] >= antes:
            return False
        if midia["posicao"] <= cursos_robo.COMECO_DO_REINICIAR:
            return True
        antes = midia["posicao"]
        cursos_robo._saida(d, ["input", "keyevent", TECLA_DE_VOLTAR])
        pausa(1)
    return False


def voltar_ao_comeco(d, pausa):
    """
    O vídeo que o site retoma de onde parou volta ao começo, pausado, pela ponta esquerda da barra do tempo (no site do quadro fechado,
    _ao_comeco_do_quadro). True com a sessão de mídia no começo.
    """
    if not cursos_robo.pausar_o_que_toca(d, pausa):
        return False
    por_o_player_em_foco(d, pausa)
    xml = d.dump_hierarchy()
    barra = next((no["caixa"] for no in _nos(xml) if no["id"].startswith(INICIO_DO_ID_DA_BARRA)), None)
    if not (_tocar(d, xml, (barra[0] + 1, (barra[1] + barra[3]) // 2)) if barra else _ao_comeco_do_quadro(d, xml, pausa)):
        return False
    pausa(cursos_robo.PASSO_DA_ESPERA)
    cursos_robo.pausar_o_que_toca(d, pausa)
    return _no_comeco(d)


def entrar_na_tela_cheia(d, pausa, em_pe=False):
    """
    Com o vídeo pausado: o botão da tela cheia do player tocado (no quadro fechado, a tecla f) e a tela deitada, menos no vídeo em pé
    (em_pe), que enche a tela em pé. "" com a tela cheia conferida; o porquê fixo sem ela, com a tela de volta em pé.
    """
    xml = d.dump_hierarchy()
    botao = _rotulado(_nos(xml), *ENTRAR_NA_TELA_CHEIA)
    if botao:
        if not _tocar(d, xml, cursos_robo._centro(botao["caixa"])):
            return cursos_robo.BOTAO_FORA_DO_LUGAR
    elif quadro_fechado(xml) and cursos_robo.campo_em_foco(xml) is None:
        cursos_robo._saida(d, ["input", "keyevent", TECLA_DA_TELA_CHEIA])
    else:
        return cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA
    pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
    if not em_pe:
        cursos_robo._saida(d, cursos_robo.DEITAR_A_TELA)
    for _ in range(cursos_robo.VEZES_DA_TELA_CHEIA):
        pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
        if em_tela_cheia(d.dump_hierarchy()) and (em_pe or cursos_robo.rotacao_da_tela(d) in cursos_robo.TELA_DEITADA):
            return ""
    sair_da_tela_cheia(d, pausa)
    return "o player não ficou em tela cheia"


def sair_da_tela_cheia(d, pausa):
    """O vídeo pausado, fora da tela cheia (a tecla voltar, só com ela conferida) e a tela em pé. True com a página de volta."""
    import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
    cursos_robo.pausar_o_que_toca(d, pausa)
    if em_tela_cheia(d.dump_hierarchy()):
        d.press("back")
        pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
    cursos_robo._saida(d, cursos_robo.TRAVAR_EM_PE)
    celular_robo.deixar_a_tela_em_pe(d)
    pausa(cursos_robo.ESPERA_DA_TELA_EM_PE)
    voltou = not em_tela_cheia(d.dump_hierarchy()) and cursos_robo.rotacao_da_tela(d) not in cursos_robo.TELA_DEITADA
    if not voltou:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, cursos_robo.TELA_CHEIA_SEM_SAIR,
                                     "a página do curso guardado", ok=False)
    return voltou


def _guardar_a_pagina_antes(d, numero, indice, aula, pausa, vigiar):
    """
    A página da aula em vídeo (o texto, os links, os anexos e os comentários) guardada antes do play: no fim do vídeo, o site pode abrir
    a aula seguinte sozinho. A que falha nunca custa a gravação. True com a aula de volta no alto da página.
    """
    qual = cursos_robo.qual_aula(numero, indice)
    try:
        pasta, info = guardar_a_aula_sem_video(d, numero, indice, pausa, vigiar=vigiar, tipo=cursos_robo.PAGINA_DA_VIDEOAULA,
                                               aberta=True)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página guardada" if pasta else nova.SEM_TEXTO_EMBAIXO,
                                     f"{qual}: {em_numeros(info) if pasta else info['problema']}", ok=True if pasta else None)
    except Exception as e:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página não guardada", f"{qual}: {type(e).__name__}", ok=None)
    return _voltar_ao_alto(d, pausa, aula) or ir_para_a_aula(d, numero, indice, pausa)[0]


def gravar_a_aula_da_vez(d, numero, indice, destino, pausa=None, vigiar=None, **outros):
    """
    A aula em vídeo gravada do começo ao fim, como as dos cursos de antes (cursos_robo.gravar_a_aula): aberta antes, muda e pausada, com
    a página dela guardada, a duração do player anotada, o vídeo em tela cheia no site em que o player tem o botão e na velocidade
    normal. (aberta, inteira, motivo fixo).
    """
    pausa = pausa or time.sleep
    lista = cursos_robo.lista_do_curso(numero)
    if not 1 <= indice <= len(lista):
        return False, False, cursos_robo.FORA_DA_LISTA
    aula = lista[indice - 1]
    if tipo_da(aula) != VIDEO:
        return False, False, CONTEUDO_SEM_CAMINHO
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    if not aberta:
        return False, False, f"a aula não abriu ({porque})"
    exata = duracao(d, d.dump_hierarchy())
    if exata:
        nova.anotar_a_aula_aberta(numero, indice, segundos=exata)
    if not _guardar_a_pagina_antes(d, numero, indice, aula, pausa, vigiar):
        return False, False, nova.SAIU_NA_LEITURA_DO_TEXTO
    cursos_robo.pausar_o_que_toca(d, pausa)   # a página aberta de novo começa a tocar sozinha
    # No site do quadro fechado, o player começa sozinho e mudo, sem a sessão de mídia: o toque nele liga o som.
    visto = {}
    if not acertar_o_comeco(d, numero, aula, pausa, visto):
        return True, False, cursos_robo.NAO_ANDOU
    porque = entrar_na_tela_cheia(d, pausa, bool(visto.get("em_pe"))) if cursos_robo.VIDEO_DEITADO else "desligada"
    cursos_robo._anotar_a_tela_cheia(not porque, porque)
    if visto.get("velocidade"):
        posta = not porque and por_na_velocidade_normal(d, pausa)
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, "velocidade do vídeo",
                                     f"{visto['velocidade']:g}x; a normal {'escolhida no player' if posta else 'não achada no menu dele'}",
                                     ok=True if posta else None)
    conferida = []

    def na_aula(celular, depois_do_play=False):
        # Na tela cheia, nada na página diz a aula: vale a conferência de antes dela, porque nada navega no meio.
        tela = celular.dump_hierarchy()
        if e_a_aula(tela, aula) or (em_tela_cheia(tela) and not depois_do_play):
            conferida.append(True)
            return True
        return depois_do_play and bool(conferida) and em_tela_cheia(tela)
    try:
        return cursos_robo.gravar_a_aula(
            d, getattr(d, "serial", ""), destino,
            lambda celular: (cursos_robo.COM_VIDEO, "") if na_aula(celular) else (None, OUTRA_AULA),
            lambda celular: tocar_o_video(celular, pausa), pausa=pausa, duracao=exata or aula.get("segundos"),
            na_aula_certa=lambda celular: na_aula(celular, depois_do_play=True),
            reiniciar=lambda celular: voltar_ao_comeco(celular, pausa), caixa_do_video=quadro_do_video, **outros)
    finally:
        if not porque:
            sair_da_tela_cheia(d, pausa)


# --- Os passos curso:guardado:... do explorar (o preparo e o teste de dia, com o celular mudo) ---
def resumo(mapa=None):
    """Os cursos daqui em números: as aulas da lista e as vistas."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    partes = []
    for numero in _cursos_com_entradas():
        lista = cursos_robo.lista_do_curso(numero, mapa)
        partes.append(f"curso {numero}: sem a lista das aulas" if not lista else
                      f"{descrever_a_lista(numero, lista)}; "
                      f"{sum(1 for aula in lista if aula.get('vista_em'))} vista(s)")
    return "; ".join(partes) or "nenhum curso guardado com as entradas"


def _ver_no_explorar(d, numero, indice, pausa):
    """curso:guardado:ver:N:K: a página K das que o Claude quer só olhar do curso, aberta pelo endereço, e a tela nos casos."""
    paginas = (entradas_dos_cursos().get(str(numero)) or {}).get("paginas") or []
    if not 1 <= indice <= len(paginas):
        return False, f"o curso {numero} tem {len(paginas)} página(s) para olhar"
    leituras = []

    def chegou(tela):
        leituras.append([no["caixa"] for no in _nos(tela)])
        return len(leituras) > 1 and leituras[-1] and leituras[-1] == leituras[-2]
    porque, _xml = _na_pagina(d, numero, paginas[indice - 1], pausa, chegou)
    cursos_robo.guardar_o_caso(d, porque or "página aberta", "curso guardado", passo="ver a página")
    return not porque, f"página {indice} do curso {numero}: {porque or 'aberta, com a tela nos casos'}"


def _abrir_no_explorar(d, numero, indice, pausa):
    """curso:guardado:abrir:N:K: a aula aberta como a vez abre, pausada, e a tela nos casos."""
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    cursos_robo.guardar_o_caso(d, "aula aberta" if aberta else porque, "curso guardado", passo="abrir a aula")
    if not aberta:
        return False, f"a aula {indice} do curso {numero} não abriu ({porque})"
    xml = d.dump_hierarchy()
    return True, (f"aula {indice} do curso {numero} aberta: {'com vídeo' if tem_video(xml) else 'sem vídeo'}, duração "
                  f"{duracao(d, xml) or '?'} s, {len(anexos_na_tela(xml))} anexo(s) à vista; "
                  f"{cursos_robo.descrever_a_midia(cursos_robo.midia_do_chrome(d))}")


def _pagina_no_explorar(d, numero, indice, pausa):
    """curso:guardado:pagina:N:K: só a página da aula guardada no pacote das aulas, sem o vídeo e sem o check."""
    pasta, info = guardar_a_aula_sem_video(d, numero, indice, pausa)
    if not pasta and info["problema"] == SEM_O_TEXTO:
        # A aula sem nada escrito não é erro, e as páginas seguintes do mesmo pedido são lidas (01/01/2027).
        return True, f"página da aula {indice} do curso {numero}: nada escrito nela além do nome"
    if not pasta:
        cursos_robo.guardar_o_caso(d, info["problema"], "curso guardado", passo="guardar a página")
        return False, f"a página da aula {indice} do curso {numero} não ficou guardada ({info['problema']})"
    return True, f"página da aula {indice} do curso {numero}: {em_numeros(info)}"


def _gravar_no_explorar(d, numero, indice, pausa):
    """curso:guardado:gravar:N:K, o teste de dia: a aula gravada como a vez grava, por até GRAVACAO_DO_TESTE s, e lida como a 0:0."""
    if cursos_robo._madrugada_agora() and not cursos_robo.curso_o_dia_todo():
        return False, "de madrugada, quem grava as aulas é a vez"
    os.makedirs(cursos_robo.PASTA_DAS_GRAVACOES, exist_ok=True)
    destino = os.path.join(cursos_robo.PASTA_DAS_GRAVACOES, f"{cursos_robo._agora():%Y%m%d-%H%M%S}.mkv")
    aberta, inteira, fim = gravar_a_aula_da_vez(d, numero, indice, destino, pausa, madrugada=lambda: True,
                                                maximo=nova.GRAVACAO_DO_TESTE)
    cursos_robo.calar_o_celular(d)
    if not aberta or not os.path.exists(destino) or not os.path.getsize(destino):
        cursos_robo.apagar_a_gravacao(destino)
        cursos_robo.guardar_o_caso(d, fim, "teste da gravação", passo="gravar a aula do curso guardado")
        return False, f"a gravação parou ({fim}) e saiu sem ser lida"
    _pasta, info = cursos_robo.guardar_a_aula(destino, 0, 0, fim)
    return not info.get("problema"), (
        f"aula {indice} do curso {numero} gravada {'inteira' if inteira else 'pela metade'} ({fim}): {info.get('segundos')} s, som "
        f"{info.get('som')} LUFS, {info.get('palavras')} palavra(s), {info.get('fotos')} foto(s) da tela"
        + (f"; problema: {info['problema']}" if info.get("problema") else ""))


def passo_no_explorar(d, partes, pausa):
    """
    O passo curso:guardado:... : sozinho, os cursos em números; lista:N, a lista das aulas do curso; abrir:N:K, pagina:N:K e
    gravar:N:K, uma aula; ver:N:K, uma página do site, só para olhar. No log, só números e palavras fixas.
    """
    if not partes:
        return True, resumo()
    acoes = {"abrir": _abrir_no_explorar, "pagina": _pagina_no_explorar, "gravar": _gravar_no_explorar, "ver": _ver_no_explorar}
    numeros = [int(parte) for parte in partes[1:] if parte.isdigit()]
    if len(numeros) != len(partes) - 1 or not numeros or numeros[0] not in ORDEM:
        return False, f"curso:guardado:PASSO:N, com N de {ORDEM[0]} a {ORDEM[-1]}"
    if partes[0] == "lista" and len(numeros) == 1:
        lida, texto = preparar_a_lista(d, numeros[0], pausa)
        if not lida:
            cursos_robo.guardar_o_caso(d, texto, "lista não lida", passo="ler a lista do curso guardado")
        return lida, texto
    if partes[0] in acoes and len(numeros) == 2:
        return acoes[partes[0]](d, *numeros, pausa)
    return False, "o passo do curso guardado é lista:N, abrir:N:K, pagina:N:K, gravar:N:K ou ver:N:K"

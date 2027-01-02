"""
As aulas dos cursos da plataforma nova, gravadas pelo celular do robô como as do curso de antes (P403 1 e P418 2: o
robô espera também estes cursos). Os cursos novos entram no mesmo mapa das aulas (cursos_robo.mapa_das_aulas), com os
números de cursos_robo.CURSOS_DA_PLATAFORMA_NOVA, e cada um guarda o nome do produto na lista de compras da plataforma
("Abrir: ..."), escolhido pela posição dele na lista (curso:nova:escolher:N:P) e só no banco. Aqui ficam a leitura das
telas da plataforma (a lista de compras, a página do player com o "Conteúdo N", os módulos e as aulas de cada um, com
a duração), o lugar dos botões do player, que não têm nome (o play e a tela cheia são achados pelo lugar dentro da
caixa do vídeo, com a tela conferida antes e depois, licoes_celular.md, lição 7), a abertura de cada aula e a vez que
a grava (gravar_a_aula_da_vez, pela gravação de sempre, cursos_robo.gravar_a_aula), com a publicação de texto e o
documento (o e-book, com o PDF inteiro) guardados como as aulas sem vídeo. O noite() do cursos_robo chama a
vez daqui depois das aulas da plataforma de antes e dos vídeos do YouTube; os passos curso:nova:... do explorar fazem
o preparo de dia (a lista de compras, a escolha dos produtos, a lista das aulas) e o teste.

Nunca tocados, em nenhuma tela (as regras dos sites dos cursos, DECISOES.md, Trabalho com o Claude): o Concluir, que
marca a aula como vista; o "Baixar agora!", que leva ao app da plataforma; e o Entrar dos grupos do Telegram, que
poria a conta num grupo. Os nomes dos cursos, das aulas e os endereços ficam só no banco; o log diz só números.
"""
import difflib
import hashlib
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

import cursos_robo
import db
import o_que_ver_nos_cursos
import registro_processos

# --- O mapa (os cursos novos no mapa das aulas de sempre) ---
ORDEM = cursos_robo.CURSOS_DA_PLATAFORMA_NOVA
# O registro do curso, com os nomes do cursos_robo (o checkup lê o robô e o processo pelo texto fixo de cada módulo).
REGISTRO_DO_CURSO = "curso"
PROCESSO_DA_TELA = "tela do celular"
PROCESSO_DA_AULA = "aula do curso"
# O login da plataforma é o do curso guardado 1 (Acessos do Servidor 🔐 → a lista dos cursos guardados para depois).
GUARDADO_DA_PLATAFORMA = 1
# A lista de compras lida pelo curso:nova:produtos (os nomes, na ordem da tela), só no banco.
CHAVE_DOS_PRODUTOS = "curso_plataforma_nova"
# A formação antiga (P403 1): a aula que a edição nova, o curso 2 da plataforma de antes, já visto inteiro, também tem fica na lista com a
# marca, e a vez não a grava, desde que seja o mesmo vídeo (repetida_por_conferir).
CURSO_DA_FORMACAO_ANTIGA = 25
CURSO_DA_EDICAO_NOVA = 2
FORA = "fora"
NA_EDICAO_NOVA = "na edição nova"
# Os produtos da lista de compras que repetem cursos da plataforma de antes, já vistos inteiros (P432): na fila depois
# do curso guardado 1, todos menos os 2 de criptomoedas, que ficam de fora, na ordem dos cursos de antes (P293 1: os de
# Shopee Vídeo primeiro e o dos encontros ao vivo por último). De cada um, a marca do nome do produto, pela qual ele é
# achado na lista de compras guardada, sem o celular (produto_do_curso), e o curso de antes com as mesmas aulas (o
# mesmo nome e os mesmos primeiros módulos, conferidos em 14/12/2026). O vídeo que o curso de antes tem igual, no segundo, não é
# gravado de novo (repetida_por_conferir). Decisão do Rafael (P432): DECISOES.md, Monitor, deploy e servidor.
REPETEM_OS_DE_ANTES = {27: ("e3027d", 4), 28: ("bb9ac2", 5), 29: ("996f60", 2), 30: ("9eaefb", 7),
                       31: ("52f2e2", 3)}
# Os cursos novos com aulas de fora, remarcadas no começo de cada vez (remarcar_as_de_fora).
CURSOS_COM_AULAS_DE_FORA = (CURSO_DA_FORMACAO_ANTIGA, *REPETEM_OS_DE_ANTES)

# Os rótulos da plataforma (mapa de 19/12/2026, casos do explorar).
MINHAS_COMPRAS = "Minhas compras"
PREFIXO_DO_PRODUTO = "Abrir: "
ASSISTA = "Assista"
PROXIMO_CONTEUDO = "Próximo conteúdo"
# Os botões da IA da plataforma (o resumo, o mapa mental, os insights) e a bolha da conversa com o suporte, que fica
# por cima do canto de baixo do player do vídeo em pé (mapa de 19/12/2026, o canal de vídeos), também nunca.
SUGESTOES_DA_IA = ("Crie um resumo", "Crie um mapa mental", "Gere os principais insights")
PROIBIDOS = ("Concluir", "Baixar agora!", "Entrar", "Abrir conversa", *SUGESTOES_DA_IA, "Ajuda", "Sair da conta")
# O botão do aviso do app no alto da página inicial vem com mais texto ("android logo Baixar agora!"): este pedaço basta.
PROIBIDOS_NO_MEIO = ("Baixar agora",)

# A linha de cima do título da aula no player: "Módulo • Conteúdo N".
CONTEUDO = re.compile(r"(?P<modulo>.+?)\s+•\s+Conteúdo\s+(?P<numero>\d+)")
# O botão de cada módulo (acordeão) na lista do player: "1 Nome do módulo 4 conteúdo(s) 0%".
MODULO = re.compile(r"(?P<ordem>\d+)\s+(?P<nome>.+?)\s+(?P<conteudos>\d+)\s+conteúdo\(s\)\s+(?P<feito>\d+)%")
# A duração de cada aula na lista: "1 hr 22 min", "26 min", "43 seg".
DURACAO_DA_LISTA = re.compile(r"(?:(?P<h>\d+)\s*hr)?\s*(?:(?P<m>\d+)\s*min)?\s*(?:(?P<s>\d+)\s*(?:s|seg|segundos?))?")
# O tempo no player: "0:00", "26:04", "1:22:21".
TEMPO_DO_PLAYER = re.compile(r"(?:(?P<h>\d+):)?(?P<m>\d{1,2}):(?P<s>\d{2})")
# A imagem de cada aula na lista traz o nome do arquivo: "Título da aula.mp4" (o .pdf seria um documento).
ARQUIVO_DA_AULA = re.compile(r"(?P<nome>.+)\.(?P<extensao>[A-Za-z0-9]{2,5})")
EXTENSOES_DE_VIDEO = ("mp4", "mov", "m4v", "webm", "mkv")
# O tipo de cada conteúdo da lista: pela extensão do arquivo da miniatura; sem ela, o vídeo pela duração e a publicação
# (um texto, como o 1º do canal de vídeos) pelo rótulo no lugar da duração; outro rótulo fica como "outro".
VIDEO, DOCUMENTO, PUBLICACAO, OUTRO = "vídeo", "documento", "publicação", "outro"
ROTULO_DA_PUBLICACAO = "Publicação"
# O e-book: a miniatura "Título.pdf" e o rótulo "Páginas" no lugar da duração (mapa de 19/12/2026).
ROTULO_DO_DOCUMENTO = "Páginas"
# A linha de cada conteúdo na lista: o título e, logo abaixo dele, um pouco à direita (depois do ícone), a duração ou o
# rótulo do tipo; à esquerda, a miniatura. O título fica na coluna da direita da lista (a partir desta parte da tela).
RECUO_DA_LINHA = (30, 120)
VAO_DA_LINHA = 40
COLUNA_DO_TITULO = 0.3
# O endereço de cada aula na barra do Chrome: o site, /m/<curso>/p/<aula> (só no banco, nunca no log).
CAMINHO_DA_AULA = re.compile(r"[\w.-]+/m/[\w-]+/p/[\w-]+")
# O play é o botão sem nome mais perto do meio da caixa do vídeo, até esta parte da largura dela; a tela cheia, o botão
# de ligar e desligar no canto de baixo à direita da caixa (a partir destas partes da largura e da altura).
PLAY_ATE = 0.2
TELA_CHEIA_A_PARTIR = (0.75, 0.6)
# A caixa do vídeo: a imagem mais alta da página com pelo menos estas partes da largura da tela, de largura e de altura
# (o vídeo deitado da mentoria ocupa a largura toda; o vídeo em pé do canal de vídeos, 82% dela e quase a altura toda).
# A imagem cortada no alto, com a página rolada, fica de fora pela altura. Essa imagem é a capa do vídeo, com o título
# da aula, e o vídeo que o site retoma de onde parou abre sem ela (a aula 98 do curso 25, em 21/12/2026, aberta aos
# 34:28 depois de a gravação ser cortada pelo robô): aí a caixa é a do player, do mesmo tamanho, com a barra do tempo e
# o tempo dentro dela (_caixa_sem_a_capa), em pé e na tela cheia.
LARGURA_DO_PLAYER = 0.6
ALTURA_DO_PLAYER = 0.25
STORYBOARD = "storyboard"
# Na tela cheia, o vídeo deitado ocupa a página inteira, sem a barra do Chrome (o Chrome deita a tela sozinho).
ALTURA_NA_TELA_CHEIA = 0.9
# O botão do perfil, no alto da página, à direita: a inicial do nome da conta (só o formato, nunca a letra). Na página
# inicial, o aviso do app empurra o cabeçalho para baixo (y 810 a 918 no mapa de 19/12/2026).
ALTO_DO_CABECALHO = 0.45
INICIAL = re.compile(r"[A-ZÀ-Ý]{1,2}")


def _normal(texto):
    """O texto para comparar nomes: sem acento, sem diferença de maiúscula e com os espaços juntados."""
    texto = unicodedata.normalize("NFKD", " ".join((texto or "").split())).casefold()
    return "".join(letra for letra in texto if not unicodedata.combining(letra))


def marca(nome):
    """6 letras que identificam um nome sem mostrá-lo (o log do explorar confere a escolha do produto por elas)."""
    return hashlib.sha1(_normal(nome).encode()).hexdigest()[:6]


def segundos_da_lista(texto):
    """Os segundos da duração da lista ("1 hr 22 min" dá 4920); None quando o texto não é uma duração."""
    texto = " ".join((texto or "").split())
    achado = DURACAO_DA_LISTA.fullmatch(texto)
    if not texto or not achado or not any(achado.groupdict().values()):
        return None
    h, m, s = (int(achado[parte] or 0) for parte in ("h", "m", "s"))
    return h * 3600 + m * 60 + s


def segundos_do_player(texto):
    """Os segundos do tempo do player ("1:22:21" dá 4941); None quando o texto não é um tempo."""
    achado = TEMPO_DO_PLAYER.fullmatch((texto or "").strip())
    if not achado:
        return None
    return int(achado["h"] or 0) * 3600 + int(achado["m"]) * 60 + int(achado["s"])


# --- A leitura das telas ---

def toque_proibido(no):
    """O nó é um dos botões que nunca são tocados (PROIBIDOS, PROIBIDOS_NO_MEIO), pelo texto ou pela descrição?"""
    textos = (no["texto"].strip(), no["descricao"].strip())
    return (any(rotulo in textos for rotulo in PROIBIDOS)
            or any(pedaco in texto for pedaco in PROIBIDOS_NO_MEIO for texto in textos))


def _centro(caixa):
    return cursos_robo._centro(caixa)


def _meio_y(no):
    return (no["caixa"][1] + no["caixa"][3]) / 2


def _dentro(ponto, caixa):
    x, y = ponto
    return caixa[0] <= x <= caixa[2] and caixa[1] <= y <= caixa[3]


def ponto_livre(xml, ponto):
    """O ponto cai dentro da página (o WebView) e fora de todo botão proibido (PROIBIDOS)?"""
    nos = cursos_robo._nos(xml)
    if any(toque_proibido(no) and _dentro(ponto, no["caixa"]) for no in nos):
        return False
    pagina = next((no["caixa"] for no in nos if no["classe"] == "WebView"), None)
    return bool(pagina) and _dentro(ponto, pagina)


def produtos_na_tela(xml):
    """Os produtos da lista de compras à vista, de cima para baixo: [{"nome", "centro"}] (o rótulo sem o "Abrir: ")."""
    produtos = []
    for no in cursos_robo._nos(xml):
        rotulo = (no["texto"] or no["descricao"]).strip()
        if rotulo.startswith(PREFIXO_DO_PRODUTO) and len(rotulo) > len(PREFIXO_DO_PRODUTO):
            nome = rotulo[len(PREFIXO_DO_PRODUTO):].strip()
            if nome not in [p["nome"] for p in produtos]:
                produtos.append({"nome": nome, "centro": _centro(no["caixa"])})
    return sorted(produtos, key=lambda p: (p["centro"][1], p["centro"][0]))


def conteudo_na_tela(xml):
    """
    A aula aberta no player: {"modulo", "numero", "titulo"}, pela linha "Módulo • Conteúdo N" e o título logo abaixo
    dela; None fora da página de uma aula. O título começa abaixo do meio da linha do conteúdo: o de duas linhas encosta
    nela uns pixels (6 px na última aula da mentoria, em 19/12/2026), e a régua pela borda de baixo pulava o título e
    lia a data de publicação no lugar dele.
    """
    nos = cursos_robo._nos(xml)
    for i, no in enumerate(nos):
        achado = CONTEUDO.fullmatch(" ".join(no["texto"].split()))
        if not achado:
            continue
        meio = (no["caixa"][1] + no["caixa"][3]) / 2
        abaixo = [outro for outro in nos[i + 1:] if outro["texto"].strip() and outro["caixa"][1] >= meio]
        titulo = abaixo[0]["texto"].strip() if abaixo else ""
        return {"modulo": achado["modulo"].strip(), "numero": int(achado["numero"]), "titulo": titulo}
    return None


def modulos_na_tela(xml):
    """Os botões dos módulos da lista do player à vista: [{"ordem", "nome", "conteudos", "centro", "caixa"}]."""
    modulos = []
    for no in cursos_robo._nos(xml):
        achado = MODULO.fullmatch(" ".join(no["texto"].split()))
        if achado and no["clicavel"]:
            modulos.append({"ordem": int(achado["ordem"]), "nome": achado["nome"].strip(),
                            "conteudos": int(achado["conteudos"]), "centro": _centro(no["caixa"]),
                            "caixa": no["caixa"]})
    return sorted(modulos, key=lambda m: m["centro"][1])


def _tipo_do_conteudo(nos, titulo, meta, segundos):
    """
    O tipo do conteúdo da linha: com a duração, é sempre vídeo; sem ela, pela extensão do arquivo da miniatura à esquerda do
    título ou pelo rótulo.
    """
    if segundos is not None:
        # A miniatura pode ser uma imagem que o professor pôs ("....png"), e não o quadro do vídeo com o nome dele.
        return VIDEO
    for no in nos:
        arquivo = ARQUIVO_DA_AULA.fullmatch(no["descricao"].strip())
        # A miniatura à esquerda do título, na altura dele (a do e-book acaba antes da linha do rótulo).
        if (no["classe"] == "Image" and arquivo and no["caixa"][2] <= titulo["caixa"][0] + 5
                and no["caixa"][1] <= titulo["caixa"][3] and no["caixa"][3] >= titulo["caixa"][1]):
            return VIDEO if arquivo["extensao"].lower() in EXTENSOES_DE_VIDEO else DOCUMENTO
    rotulo = meta["texto"].strip()
    return {ROTULO_DA_PUBLICACAO: PUBLICACAO, ROTULO_DO_DOCUMENTO: DOCUMENTO}.get(rotulo, OUTRO)


def aulas_na_tela(xml):
    """
    Os conteúdos (as aulas) da lista do player à vista, de cima para baixo: [{"nome", "segundos", "tipo", "rotulo",
    "centro", "caixa"}]. Cada um é o título na coluna da direita da lista e, logo abaixo dele, um pouco à direita, a
    duração ("1 hr 22 min") ou o rótulo do tipo ("Publicação"); o tipo vem da miniatura ("Título.mp4") ou do rótulo, e
    o centro é o do título (o toque que abre a aula).
    """
    nos = cursos_robo._nos(xml)
    largura = max((no["caixa"][2] for no in nos), default=0)
    textos = [no for no in nos if no["classe"] == "TextView" and no["texto"].strip()]
    aulas = []
    for titulo in textos:
        if titulo["caixa"][0] < COLUNA_DO_TITULO * largura:
            continue
        meta = next((no for no in textos if no is not titulo
                     and RECUO_DA_LINHA[0] <= no["caixa"][0] - titulo["caixa"][0] <= RECUO_DA_LINHA[1]
                     and 0 <= no["caixa"][1] - titulo["caixa"][3] <= VAO_DA_LINHA), None)
        if not meta:
            continue
        segundos = segundos_da_lista(meta["texto"])
        aulas.append({"nome": titulo["texto"].strip(), "segundos": segundos,
                      "tipo": _tipo_do_conteudo(nos, titulo, meta, segundos),
                      "rotulo": "" if segundos is not None else meta["texto"].strip(),
                      "centro": _centro(titulo["caixa"]), "caixa": titulo["caixa"]})
    return sorted(aulas, key=lambda a: a["centro"][1])


# O produto sem o Assista (os e-books, mapa de 19/12/2026): a página dele diz NENHUM_CONTEUDO no lugar do Assista e
# mostra os módulos em cartões (o nó com o id ID_DO_CARTAO, do tamanho do cartão tocável, que tem o nome do módulo na
# descrição); o cartão abre a página Conteúdos do módulo, com a lista numerada das aulas (cada linha tocável com a
# descrição "N título" e, embaixo do título, o rótulo do tipo, como no player: "Páginas" no documento).
NENHUM_CONTEUDO = "Nenhum conteúdo existente"
ID_DO_CARTAO = "publication-thumbnail"
TITULO_DOS_CONTEUDOS = "Conteúdos"
NUMERO_DA_LINHA = re.compile(r"(?P<numero>\d+)\s+\S")


def so_com_os_cartoes(xml):
    """A página do produto sem o Assista, com o NENHUM_CONTEUDO e os cartões dos módulos (os e-books)?"""
    nos = cursos_robo._nos(xml)
    return (not botao_com_texto(xml, ASSISTA) and bool(cartoes_na_tela(xml))
            and any(no["texto"].strip() == NENHUM_CONTEUDO for no in nos))


def cartoes_na_tela(xml):
    """Os cartões dos módulos da página do produto à vista, na ordem da página: [{"nome", "caixa"}]."""
    nos = cursos_robo._nos(xml)
    cartoes = []
    for marca in nos:
        if marca["id"] != ID_DO_CARTAO:
            continue
        dono = next((no for no in nos if no["clicavel"] and no["caixa"] == marca["caixa"] and no["descricao"].strip()),
                    None)
        if dono and dono["descricao"].strip() not in [cartao["nome"] for cartao in cartoes]:
            cartoes.append({"nome": dono["descricao"].strip(), "caixa": dono["caixa"]})
    return sorted(cartoes, key=lambda cartao: (cartao["caixa"][1], cartao["caixa"][0]))


def pagina_dos_conteudos(xml):
    """A página Conteúdos de um módulo (o título dela e a escolha do módulo) na tela?"""
    nos = cursos_robo._nos(xml)
    return (any(no["classe"] == "TextView" and no["texto"].strip() == TITULO_DOS_CONTEUDOS for no in nos)
            and any(no["classe"] == "Spinner" for no in nos))


def linhas_dos_conteudos(xml):
    """
    As aulas da página Conteúdos à vista, cada uma com o número da linha dela (a linha tocável "N título" em volta do
    título): [{"numero", "nome", "segundos", "tipo", "caixa"}], de cima para baixo; a aula sem o número fica de fora. A
    que a plataforma ainda não liberou vem com a etiqueta dela em "presa" (_aula_presa).
    """
    nos = cursos_robo._nos(xml)
    linhas = [(int(achado["numero"]), no["caixa"]) for no in nos
              for achado in [NUMERO_DA_LINHA.match(no["descricao"].strip())] if no["clicavel"] and achado]
    aulas = []
    for aula in aulas_na_tela(xml):
        numero = next((numero for numero, caixa in linhas if _dentro(aula["centro"], caixa)), None)
        if numero is not None:
            aulas.append(dict(aula, numero=numero))
    ainda_presas = [_aula_presa(nos, numero, caixa) for numero, caixa in linhas]
    aulas += [aula for aula in ainda_presas if aula]
    return sorted(aulas, key=lambda aula: aula["centro"][1])


# A aula que a plataforma ainda não liberou (mapa de 26/12/2026, o curso 30, que solta um dia do plano por dia depois da
# compra): a etiqueta "Disponível em 12h" ou "Disponível em 2 dias" por cima da miniatura, sem a duração nem o rótulo
# embaixo do título. Ela fica na lista com a hora em que abre (PRESA_ATE), e a vez só a grava depois dela.
ETIQUETA_DA_PRESA = "Disponível em"
TEMPO_DA_PRESA = re.compile(r"(?P<quantos>\d+)\s*(?P<unidade>[a-zê]+)", re.I)
UNIDADES_DA_PRESA = (("min", timedelta(minutes=1)), ("me", timedelta(days=31)), ("mê", timedelta(days=31)),
                     ("m", timedelta(minutes=1)), ("sem", timedelta(days=7)), ("d", timedelta(days=1)),
                     ("h", timedelta(hours=1)))
PRESA_ATE = "presa_ate"


def _aula_presa(nos, numero, linha):
    """A aula ainda não liberada da linha: como as de aulas_na_tela, com a etiqueta em "presa"; None na liberada."""
    dentro = [no for no in nos if no["texto"].strip() and no["classe"] == "TextView" and _dentro(_centro(no["caixa"]), linha)]
    etiqueta = next((no for no in dentro if no["texto"].strip().startswith(ETIQUETA_DA_PRESA)), None)
    titulos = [no for no in dentro if no is not etiqueta and no["texto"].strip() != str(numero)]
    if not etiqueta or not titulos:
        return None
    titulo = max(titulos, key=lambda no: no["caixa"][0])
    arquivos = [ARQUIVO_DA_AULA.fullmatch(no["descricao"].strip()) for no in nos
                if no["classe"] == "Image" and _dentro(_centro(no["caixa"]), linha)]
    extensoes = {arquivo["extensao"].lower() for arquivo in arquivos if arquivo}
    tipo = VIDEO if extensoes & set(EXTENSOES_DE_VIDEO) else DOCUMENTO if "pdf" in extensoes else PUBLICACAO
    return {"numero": numero, "nome": titulo["texto"].strip(), "segundos": None, "tipo": tipo, "rotulo": "",
            "centro": _centro(titulo["caixa"]), "caixa": titulo["caixa"], "presa": etiqueta["texto"].strip()}


def quando_abre(etiqueta, agora=None):
    """
    A hora em que a aula presa já abriu com certeza: a etiqueta arredonda para baixo ("em 1 dia" pode ser quase dois).
    Sem o tempo na etiqueta, um dia.
    """
    achado = TEMPO_DA_PRESA.search(etiqueta.removeprefix(ETIQUETA_DA_PRESA))
    passo = next((tempo for comeco, tempo in UNIDADES_DA_PRESA if achado and achado["unidade"].casefold().startswith(comeco)),
                 timedelta(days=1))
    return cursos_robo._texto(cursos_robo._agora(agora) + (int(achado["quantos"]) + 1 if achado else 1) * passo)


def presa(aula, agora=None):
    """A plataforma ainda não liberou a aula da lista?"""
    return bool(aula.get(PRESA_ATE)) and cursos_robo._texto(cursos_robo._agora(agora)) < aula[PRESA_ATE]


def _para_a_lista(modulo, aula):
    """A aula lida da página Conteúdos como ela fica na lista do curso."""
    guardada = {"modulo": modulo, "nome": aula["nome"], "segundos": aula["segundos"], "tipo": aula["tipo"]}
    return dict(guardada, **({PRESA_ATE: quando_abre(aula["presa"])} if aula.get("presa") else {}))


# O curso em que os cartões são só imagens (mapa de 25/12/2026, o curso 26): a página do produto não tem o Assista nem o NENHUM_CONTEUDO,
# só fileiras de cartões que rolam para o lado, cada um com o nome do arquivo da imagem ("01.jpg") no lugar do nome do módulo, e o mesmo
# módulo em mais de uma. Qualquer cartão abre a página Conteúdos de um módulo, e a escolha dela (o Spinner com o nome do módulo aberto)
# abre por cima a lista de todos os módulos do curso, na ordem (34 no curso 26). O cabeçalho do site fica parado no alto dessas páginas.
IMAGEM_NO_NOME = re.compile(r".+\.(?:jpe?g|png|webp|gif)", re.I)


def cartoes_so_com_imagem(xml):
    """Os cartões à vista têm só o nome do arquivo da imagem, sem o do módulo?"""
    nomes = [cartao["nome"] for cartao in cartoes_na_tela(xml)]
    return bool(nomes) and all(IMAGEM_NO_NOME.fullmatch(nome) for nome in nomes)


def pede_a_escolha(xml):
    """
    A lista do produto em cartões sai da escolha do módulo: os cartões só com imagem ou mais de um, numa fila que anda para o lado, em que
    a página só mostra os dois primeiros (o curso 28, 26/12/2026). O e-book, de um cartão só, é lido por ele.
    """
    return cartoes_so_com_imagem(xml) or len(cartoes_na_tela(xml)) > 1


def _ate_os_cartoes(d, pausa):
    """A página do produto rolada até os cartões dos módulos: True quando a lista dele sai da escolha do módulo (pede_a_escolha)."""
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        if cartoes_na_tela(xml):
            return pede_a_escolha(xml)
        _rolar(d, pausa, xml=xml)
    return False


def modulo_da_escolha(xml):
    """A escolha do módulo da página Conteúdos, inteira à vista: (o nome do módulo aberto, o centro dela); None sem ela."""
    if not pagina_dos_conteudos(xml):
        return None
    escolha = next((no for no in cursos_robo._nos(xml) if no["classe"] == "Spinner"), None)
    return (escolha["texto"].strip(), _centro(escolha["caixa"])) if escolha and _linha_inteira(xml, escolha["caixa"]) else None


def lista_da_escolha(xml):
    """
    A lista dos módulos que a escolha abre por cima da página: (a caixa da parte que rola, [(o nome, o centro, ou None no que está
    escondido por ela)] de cima para baixo); (None, []) com ela fechada. A parte que rola encolhe com as setas do alto e do pé.
    """
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return None, []
    lista = next((no for no in raiz.iter("node") if (no.get("class") or "").endswith("ListView") and no.get("clickable") == "true"), None)
    if lista is None:
        return None, []
    caixa = cursos_robo._caixa_do_elemento(next((no for no in lista.iter("node") if no.get("scrollable") == "true"), lista))
    nomes = sorted(((no["caixa"], no["texto"].strip()) for no in map(cursos_robo._no, lista.iter("node"))
                    if no and no["classe"] == "TextView" and no["texto"].strip()), key=lambda item: item[0][1])
    return caixa, [(nome, _centro(dela) if caixa[1] <= dela[1] and dela[3] <= caixa[3] else None) for dela, nome in nomes]


def _imagem_do_video(xml):
    """O nó da imagem do vídeo do player (caixa_do_video), ou None."""
    nos = cursos_robo._nos(xml)
    largura = max((no["caixa"][2] for no in nos), default=0)
    candidatas = [no for no in nos if no["classe"] == "Image" and no["texto"].strip() != STORYBOARD and largura
                  and no["caixa"][2] - no["caixa"][0] >= LARGURA_DO_PLAYER * largura
                  and no["caixa"][3] - no["caixa"][1] >= ALTURA_DO_PLAYER * largura]
    return min(candidatas, key=lambda no: no["caixa"][1]) if candidatas else None


def _caixa_sem_a_capa(xml):
    """
    A caixa do player do vídeo aberto sem a capa (o retomado de onde parou): o menor elemento sem nome do tamanho do
    player com a barra do tempo (o SeekBar) e o tempo do player dentro dele; None sem eles (os botões do player
    escondidos, com o vídeo tocando, ou fora do player).
    """
    nos = cursos_robo._nos(xml)
    largura = max((no["caixa"][2] for no in nos), default=0)
    barras = [_centro(no["caixa"]) for no in nos if no["classe"] == "SeekBar"]
    tempos = [_centro(no["caixa"]) for no in nos if segundos_do_player(no["texto"]) is not None]
    candidatas = [no for no in nos if no["classe"] in ("View", "TextView") and not no["texto"].strip()
                  and not no["descricao"].strip() and largura
                  and no["caixa"][2] - no["caixa"][0] >= LARGURA_DO_PLAYER * largura
                  and no["caixa"][3] - no["caixa"][1] >= ALTURA_DO_PLAYER * largura
                  and any(_dentro(ponto, no["caixa"]) for ponto in barras)
                  and any(_dentro(ponto, no["caixa"]) for ponto in tempos)]
    if not candidatas:
        return None
    caixa = min(candidatas, key=lambda no: (no["caixa"][2] - no["caixa"][0]) * (no["caixa"][3] - no["caixa"][1]))
    return list(caixa["caixa"])


def caixa_do_video(xml):
    """
    A caixa [x1, y1, x2, y2] do vídeo do player: a imagem grande mais alta da página (a capa) ou, sem ela, a do player
    (_caixa_sem_a_capa); None sem as duas.
    """
    imagem = _imagem_do_video(xml)
    return list(imagem["caixa"]) if imagem else _caixa_sem_a_capa(xml)


def video_deitado(caixa):
    """O vídeo é mais largo que alto (só ele vai à tela cheia deitada; o vídeo em pé já ocupa a tela em pé)?"""
    return bool(caixa) and caixa[2] - caixa[0] > caixa[3] - caixa[1]


def botao_do_play(xml):
    """
    O centro do play do player: o botão sem nome mais perto do meio da caixa do vídeo (o maior dos três do meio, entre
    o anterior e o próximo); None sem a caixa ou sem um botão perto do meio dela.
    """
    caixa = caixa_do_video(xml)
    if not caixa:
        return None
    meio = _centro(caixa)
    largura = caixa[2] - caixa[0]
    botoes = [no for no in cursos_robo._nos(xml) if no["classe"] == "Button" and no["clicavel"]
              and not no["texto"].strip() and not no["descricao"].strip() and _dentro(_centro(no["caixa"]), caixa)]
    perto = [no for no in botoes
             if abs(_centro(no["caixa"])[0] - meio[0]) <= PLAY_ATE * largura
             and abs(_centro(no["caixa"])[1] - meio[1]) <= PLAY_ATE * largura]
    if not perto:
        return None
    return _centro(min(perto, key=lambda no: (abs(_centro(no["caixa"])[0] - meio[0])
                                               + abs(_centro(no["caixa"])[1] - meio[1])))["caixa"])


def botao_da_tela_cheia(xml):
    """
    O centro do botão de tela cheia do player: o de ligar e desligar (ToggleButton) no canto de baixo à direita da
    caixa do vídeo; None sem ele.
    """
    caixa = caixa_do_video(xml)
    if not caixa:
        return None
    x1, y1, x2, y2 = caixa
    canto_x = x1 + TELA_CHEIA_A_PARTIR[0] * (x2 - x1)
    canto_y = y1 + TELA_CHEIA_A_PARTIR[1] * (y2 - y1)
    botoes = [no for no in cursos_robo._nos(xml) if no["classe"] == "ToggleButton" and no["clicavel"]
              and _dentro(_centro(no["caixa"]), caixa)
              and _centro(no["caixa"])[0] >= canto_x and _centro(no["caixa"])[1] >= canto_y]
    if not botoes:
        return None
    return _centro(max(botoes, key=lambda no: sum(_centro(no["caixa"])))["caixa"])


# O botão da barra do tempo vai até aqui dentro da caixa do vídeo, à esquerda do começo da barra (o player segura o
# botão no começo dela).
DENTRO_DA_CAIXA = 2


def barra_do_tempo(xml):
    """
    A barra do tempo do player (o SeekBar): (o centro do botão de arrastar, até onde arrastá-lo para o começo: a
    esquerda da caixa do vídeo, onde a barra já acabou); None sem ela.
    """
    caixa = caixa_do_video(xml)
    for no in cursos_robo._nos(xml):
        if no["classe"] == "SeekBar" and no["clicavel"] and caixa and _dentro(_centro(no["caixa"]), caixa):
            return _centro(no["caixa"]), caixa[0] + DENTRO_DA_CAIXA
    return None


def em_tela_cheia(xml):
    """O vídeo em tela cheia: sem a barra do Chrome e com o vídeo deitado na página inteira (mapa de 19/12/2026)."""
    if cursos_robo.texto_da_barra(xml) is not None:
        return False
    caixa = caixa_do_video(xml)
    pagina = next((no["caixa"] for no in cursos_robo._nos(xml) if no["classe"] == "WebView"), None)
    return (bool(caixa and pagina) and video_deitado(caixa)
            and caixa[3] - caixa[1] >= ALTURA_NA_TELA_CHEIA * (pagina[3] - pagina[1]))


def _tempos_do_player(xml):
    """Os tempos dentro da caixa do vídeo, em segundos, cada um com o lugar dele: (segundos, caixa)."""
    caixa = caixa_do_video(xml)
    if not caixa:
        return []
    tempos = [(segundos_do_player(no["texto"]), no["caixa"]) for no in cursos_robo._nos(xml)
              if _dentro(_centro(no["caixa"]), caixa)]
    return [(segundos, onde) for segundos, onde in tempos if segundos is not None]


def duracao_no_player(xml):
    """A duração do vídeo que o player mostra (o tempo maior dentro da caixa do vídeo), em segundos; None sem ela."""
    return max((segundos for segundos, _onde in _tempos_do_player(xml)), default=None)


def posicao_no_player(xml):
    """
    Em que segundo o vídeo está, pelo relógio do player: o tempo logo à esquerda da duração ("0:07 / 1:43"). None sem os
    dois. O da miniatura da barra do tempo, que fica escondido na árvore, não conta: ele está à direita.
    """
    tempos = _tempos_do_player(xml)
    if not tempos:
        return None
    _duracao, (esquerda, alto, _direita, pe) = max(tempos, key=lambda tempo: tempo[0])
    antes = [(onde[2], segundos) for segundos, onde in tempos if onde[2] <= esquerda and alto <= _centro(onde)[1] <= pe]
    return max(antes)[1] if antes else None


def endereco_na_barra(xml):
    """O endereço da aula aberta, pela barra do Chrome (/m/<curso>/p/<aula>), com o https; "" fora de uma aula."""
    caminho = cursos_robo._sem_o_https(cursos_robo.texto_da_barra(xml) or "")
    return f"https://{caminho}" if CAMINHO_DA_AULA.fullmatch(caminho) else ""


def botao_com_texto(xml, rotulo):
    """O centro do elemento tocável com esse texto ou descrição exatos (nunca um proibido); None sem ele."""
    for no in cursos_robo._nos(xml):
        if no["clicavel"] and rotulo in (no["texto"].strip(), no["descricao"].strip()) and not toque_proibido(no):
            return _centro(no["caixa"])
    return None


def _no_do_perfil(xml):
    """O nó do botão do perfil da conta, no alto da página, à direita (a inicial do nome); None sem ele."""
    nos = cursos_robo._nos(xml)
    largura = max((no["caixa"][2] for no in nos), default=0)
    altura = max((no["caixa"][3] for no in nos), default=0)
    for no in nos:
        if (no["classe"] == "Button" and no["clicavel"] and INICIAL.fullmatch(no["texto"].strip())
                and no["caixa"][3] <= ALTO_DO_CABECALHO * altura and no["caixa"][0] >= largura * 0.6):
            return no
    return None


def botao_do_perfil(xml):
    """O centro do botão do perfil da conta; None sem ele."""
    no = _no_do_perfil(xml)
    return _centro(no["caixa"]) if no else None


def pagina_do_player(xml):
    """
    A página do player na tela: o "Conteúdo N" embaixo do vídeo ou a caixa do vídeo com o tempo dele. No vídeo em pé,
    o Assista leva a página até o player, o Chrome esconde a barra de endereço e o "Conteúdo N" fica abaixo da tela
    (o caso de 19/12/2026, às 16:22, no canal de vídeos).
    """
    return bool(conteudo_na_tela(xml) or (caixa_do_video(xml) and duracao_no_player(xml) is not None))


def aula_na_tela(xml, aula):
    """
    A página do player é a da aula? Pelo título embaixo do vídeo (com o módulo, quando a aula o tem), pelo endereço
    guardado dela na barra do Chrome ou, com o vídeo em pé ou a tela cheia que esconde o título, pela imagem do vídeo,
    que leva o título da aula na descrição. O vídeo retomado de onde parou abre sem essa imagem: aí, pela duração do
    player, igual à exata da aula, a que o player mostrou quando ela abriu (anotar_a_aula_aberta).
    """
    conteudo = conteudo_na_tela(xml)
    if conteudo:
        return (_normal(conteudo["titulo"]) == _normal(aula.get("nome"))
                and (not aula.get("modulo") or _normal(conteudo["modulo"]) == _normal(aula["modulo"])))
    if aula.get("endereco") and endereco_na_barra(xml) == aula["endereco"]:
        return True
    imagem = _imagem_do_video(xml)
    if imagem:
        return _normal(imagem["descricao"]) == _normal(aula.get("nome"))
    return bool(aula.get("exata") and aula.get("segundos")) and duracao_no_player(xml) == aula["segundos"]


def tela_cheia_deitada(xml):
    """
    A página na tela cheia deitada, pelo Chrome: sem a barra dele e com a página mais larga que alta. Fora da tela
    cheia do vídeo, a tela fica em pé (P301 2), e o Chrome só a deita na tela cheia.
    """
    pagina = next((no["caixa"] for no in cursos_robo._nos(xml) if no["classe"] == "WebView"), None)
    return (bool(pagina) and pagina[2] - pagina[0] > pagina[3] - pagina[1]
            and cursos_robo.texto_da_barra(xml) is None)


def nada_diz_a_aula(xml):
    """
    A tela cheia deitada em que nada diz qual é a aula: sem a barra do Chrome, sem o "Conteúdo N", sem a imagem do
    vídeo (a aula retomada de onde parou) e sem o tempo do player (os botões dele escondidos pelo vídeo tocando).
    """
    return (tela_cheia_deitada(xml) and not conteudo_na_tela(xml) and not _imagem_do_video(xml)
            and duracao_no_player(xml) is None)


# --- O mapa dos cursos novos ---

def produtos_guardados():
    """Os nomes da lista de compras, na ordem da tela, lidos pelo curso:nova:produtos; [] antes dele."""
    return list((db.ler_config(CHAVE_DOS_PRODUTOS, {}) or {}).get("produtos") or [])


def guardar_os_produtos(nomes, agora=None):
    """A lista de compras lida (os nomes, na ordem), no lugar da de antes."""
    momento = cursos_robo._texto(cursos_robo._agora(agora))
    db.atualizar_config(CHAVE_DOS_PRODUTOS, lambda valor: valor.update(produtos=list(nomes), lidos_em=momento))


def curso(numero, mapa=None):
    """O curso novo no mapa das aulas ({} antes da escolha do produto)."""
    return (mapa or cursos_robo.mapa_das_aulas())["cursos"].get(str(numero)) or {}


def produto_do_curso(numero, mapa=None):
    """
    O nome do produto do curso novo na lista de compras; "" antes da escolha. O curso que repete um de antes (P432),
    sem a escolha pelo explorar, fica com o produto da marca dele na lista de compras guardada (REPETEM_OS_DE_ANTES).
    """
    nome = curso(numero, mapa).get("produto") or ""
    if nome or numero not in REPETEM_OS_DE_ANTES:
        return nome
    marca_do_produto = REPETEM_OS_DE_ANTES[numero][0]
    return next((produto for produto in produtos_guardados() if marca(produto) == marca_do_produto), "")


def escolher_o_produto(numero, posicao):
    """
    O curso novo `numero` é o produto da `posicao` (de 1 em diante) na lista de compras lida. Com outro produto no
    lugar, a lista das aulas de antes sai (ela era a do outro). (ok, o que dizer no log, só números e a marca).
    """
    if numero not in ORDEM:
        return False, f"o curso novo vai de {ORDEM[0]} a {ORDEM[-1]}"
    produtos = produtos_guardados()
    if not produtos:
        return False, "a lista de compras ainda não foi lida (curso:nova:produtos)"
    if not 1 <= posicao <= len(produtos):
        return False, f"a lista de compras tem {len(produtos)} produto(s)"
    nome = produtos[posicao - 1]

    def mudar(dados):
        if dados.get("produto") and dados["produto"] != nome:
            for chave in ("lista", "lista_em", "lista_sem_bater"):
                dados.pop(chave, None)
        dados["produto"] = nome
    cursos_robo._mudar_o_curso(numero, mudar)
    return True, f"curso {numero}: o produto {posicao} da lista (marca {marca(nome)})"


def aula_por_gravar(pular=(), mapa=None):
    """
    (curso, aula) da 1ª aula dos cursos novos ainda não gravada nem vista, na ordem (P403 1) e na ordem da lista de
    cada curso; as de fora (a formação antiga sem as aulas da edição nova), as que a plataforma ainda não liberou e as de
    `pular` ficam de lado. O curso da vez sem o produto escolhido ou sem a lista das aulas para a vez (curso_sem_preparo);
    só o da lista que falhou há pouco espera sem segurar os seguintes (_lista_na_espera). None sem nada.
    """
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in ORDEM:
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not produto_do_curso(numero, mapa):
            return None
        if not lista:
            if _lista_na_espera(numero):
                continue
            return None
        for indice, aula in enumerate(lista, 1):
            if _por_gravar(aula) and (numero, indice) not in pular:
                return numero, indice
    return None


def _por_gravar(aula):
    """A aula da lista ainda não gravada nem vista, que não é de fora e que a plataforma já liberou?"""
    return not (aula.get("gravada_em") or aula.get("vista_em") or aula.get(FORA) or presa(aula))


def tipo_da(aula):
    """
    O tipo da aula guardada na lista. O documento com duração é um vídeo de miniatura própria: em 25/12/2026, às 16h49, a aula
    8 do curso 26 estava como documento, a página dela era um vídeo, e a vez parou sem achar o leitor de PDF.
    """
    tipo = (aula or {}).get("tipo")
    return VIDEO if tipo == DOCUMENTO and aula.get("segundos") else tipo


def tem_caminho(numero, indice, mapa=None):
    """A aula do curso novo tem o caminho da gravação (o vídeo, a publicação ou o documento)? O "outro" ainda não tem."""
    lista = cursos_robo.lista_do_curso(numero, mapa or cursos_robo.mapa_das_aulas())
    return 0 < indice <= len(lista) and lista[indice - 1].get("tipo") in (VIDEO, PUBLICACAO, DOCUMENTO)


def curso_sem_preparo(mapa=None):
    """O porquê fixo de a vez parar nos cursos novos (o curso sem o produto ou sem a lista); "" sem isso."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in ORDEM:
        if not produto_do_curso(numero, mapa):
            return f"o curso {numero} sem o produto escolhido (curso:nova:escolher)"
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not lista and not _lista_na_espera(numero):
            return f"o curso {numero} sem a lista das aulas (curso:nova:lista:{numero})"
        if any(map(_por_gravar, lista)):
            return ""
    return ""


# A lista que a vez não conseguiu ler espera ESPERA_DA_LISTA antes de outra tentativa: sem isso, o painel ligaria uma
# vez a cada 15 min só para a lista que não abre, com um caso guardado em cada uma. Na espera, os cursos seguintes não
# param: em 26/12/2026, a lista do curso 30 falhou no 28º dos 55 módulos, e nove cursos vinham depois dele.
ESPERA_DA_LISTA = 60 * 60


def curso_sem_a_lista(mapa=None, agora=None):
    """
    O curso novo da vez com o produto escolhido e ainda sem a lista das aulas (os de antes dele todos gravados): a
    própria vez a lê (preparar_a_lista). None sem ele ou na espera depois de uma leitura que falhou (ESPERA_DA_LISTA).
    """
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in ORDEM:
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not produto_do_curso(numero, mapa):
            return None
        if not lista:
            if _lista_na_espera(numero, agora):
                continue
            return numero
        if any(map(_por_gravar, lista)):
            return None
    return None


def _lista_na_espera(numero, agora=None):
    """A lista do curso falhou na vez há menos de ESPERA_DA_LISTA?"""
    falhou = ((db.ler_config(CHAVE_DOS_PRODUTOS, {}) or {}).get("lista_nao_lida_em") or {}).get(str(numero))
    if not falhou:
        return False
    try:
        quando = datetime.strptime(falhou, "%Y-%m-%d %H:%M:%S").replace(tzinfo=cursos_robo.fuso_horario)
    except ValueError:
        return False
    return (cursos_robo._agora(agora) - quando).total_seconds() < ESPERA_DA_LISTA


def anotar_a_lista_nao_lida(numero, agora=None):
    """A hora da leitura da lista que falhou na vez, para a espera (ESPERA_DA_LISTA)."""
    momento = cursos_robo._texto(cursos_robo._agora(agora))
    db.atualizar_config(CHAVE_DOS_PRODUTOS,
                        lambda valor: valor.setdefault("lista_nao_lida_em", {}).update({str(numero): momento}))


# Os nomes das aulas das duas edições são comparados sem a numeração da formação antiga ("AULA 05 - ") e sem a
# pontuação, e o nome quase igual (o erro de digitação, o plural, o "on-line" e o "online") conta como o mesmo: em
# 20/12/2026, a 1ª lista da formação antiga (354 aulas) não teve nenhuma de fora, só pela numeração e pela pontuação.
_NUMERO_DA_AULA_NO_NOME = re.compile(r"^(aula|video|parte)\s*\d+\s*[-–—:.)]*\s*")
_FORA_DO_NOME_COMPARADO = re.compile(r"[^0-9a-z ]+")
PARECIDO_NA_EDICAO_NOVA = 0.95


def _nome_para_comparar(texto):
    """O nome da aula para comparar as duas edições: o _normal, sem a numeração da aula na frente e sem a pontuação."""
    texto = _NUMERO_DA_AULA_NO_NOME.sub("", _normal(texto))
    return " ".join(_FORA_DO_NOME_COMPARADO.sub(" ", texto).split())


# A aula que já foi vista noutro curso fica de fora da gravação: na formação antiga, as da edição nova dela (P403 1) e as dos encontros ao vivo
# do curso 3 (P427 1); nos produtos que repetem um curso de antes, as dele (P432). O nome tem de ser o mesmo, ou quase, e a duração decide. A
# da lista da plataforma vem em minutos cheios (até MESMA_DURACAO s de diferença), e a do curso 30, lida pela escolha do módulo, nem vem: isso
# não prova que a aula é a mesma. Em 31/12/2026, às 16h00, o Rafael perguntou das 845 que o Claude deu como iguais: "Você tem certeza sobre isso?
# Elas são realmente iguais? Confere pra mim", e 8 delas já tinham mais de 1 minuto de diferença. Por isso cada vídeo de fora é aberto uma vez,
# parado, só para a duração exata do player (conferir_as_repetidas): ou ela bate com a da aula vista, até IGUAL_NO_PLAYER s, ou a aula é
# gravada inteira. O texto e o documento, sem duração para comparar, nunca ficam de fora. Pedido do Rafael: DECISOES.md, Monitor, deploy e servidor.
CURSO_DOS_ENCONTROS = 3
NO_CURSO_DOS_ENCONTROS = "no curso 3"
MESMA_DURACAO = 60
IGUAL_NO_PLAYER = 2
_DIGITOS_SEPARADOS = re.compile(r"(?<=\d) (?=\d)")
_ZERO_NA_FRENTE = re.compile(r"\b0+(?=\d)")


def _nome_para_o_curso_3(texto):
    """
    O nome para comparar com o curso 3: o _nome_para_comparar sem o "com" solto, com a data junta (08072025) e sem o zero
    na frente do número ("Dia 08" e "Dia 8").
    """
    palavras = [palavra for palavra in _nome_para_comparar(texto).split() if palavra != "com"]
    return _ZERO_NA_FRENTE.sub("", _DIGITOS_SEPARADOS.sub("", " ".join(palavras)))


NO_CURSO = "no curso {}"


def _aulas_vistas_do_curso(numero, mapa):
    """{nome para comparar: [segundos de cada aula vista do curso com esse nome, None na que não tem]}."""
    vistas = {}
    for aula in cursos_robo.lista_do_curso(numero, mapa):
        nome = _nome_para_o_curso_3(aula.get("nome"))
        if nome and aula.get("vista_em"):
            vistas.setdefault(nome, []).append(aula.get("segundos") or None)
    return vistas


def _vistas_noutro_curso(numero, mapa):
    """
    [(o que a marca FORA diz, {nome: [segundos]} das aulas vistas)] dos cursos de antes que o curso novo pode repetir; [] sem eles.
    """
    if numero == CURSO_DA_FORMACAO_ANTIGA:
        de_antes = ((NA_EDICAO_NOVA, CURSO_DA_EDICAO_NOVA), (NO_CURSO_DOS_ENCONTROS, CURSO_DOS_ENCONTROS))
    elif numero in REPETEM_OS_DE_ANTES:
        outro = REPETEM_OS_DE_ANTES[numero][1]
        de_antes = ((NO_CURSO.format(outro), outro),)
    else:
        return []
    return [(de_onde, _aulas_vistas_do_curso(outro, mapa)) for de_onde, outro in de_antes]


def _ja_vista_no_de_antes(aula, vistas):
    """
    O vídeo já foi visto no curso de antes, pelo nome e pela duração? Com a duração exata do player, só a igual no segundo; com a da
    lista, em minutos cheios ou sem ela, a que parece igual fica de fora só até ser conferida (repetida_por_conferir).
    """
    nome = _nome_para_o_curso_3(aula.get("nome"))
    if not nome or tipo_da(aula) != VIDEO:
        return False
    iguais = [nome] if nome in vistas else difflib.get_close_matches(nome, list(vistas), n=3,
                                                                       cutoff=PARECIDO_NA_EDICAO_NOVA)
    duracoes, segundos = [outra for igual in iguais for outra in vistas[igual]], aula.get("segundos")
    if aula.get("exata"):
        return any(outra and abs(segundos - outra) <= IGUAL_NO_PLAYER for outra in duracoes)
    return any(not segundos or not outra or abs(segundos - outra) <= MESMA_DURACAO for outra in duracoes)


def _marcar_as_de_fora(numero, lista, mapa):
    """
    A marca FORA nas aulas da lista do curso novo já vistas noutro curso (_vistas_noutro_curso). Nunca na que foi mandada gravar
    (o refazer do Claude) nem na que não abriu para ser conferida em VEZES_DA_CONFERENCIA vezes: as duas são gravadas. Devolve quantas.
    """
    de_antes, fora = _vistas_noutro_curso(numero, mapa), 0
    for aula in lista:
        gravar = aula.get(cursos_robo.MANDADA_REFAZER) or (aula.get(SEM_CONFERIR) or 0) >= VEZES_DA_CONFERENCIA
        de_onde = "" if gravar else next((onde for onde, vistas in de_antes if _ja_vista_no_de_antes(aula, vistas)), "")
        if de_onde:
            aula[FORA] = de_onde
            fora += 1
        else:
            aula.pop(FORA, None)
    return fora


def remarcar_as_de_fora(numero=CURSO_DA_FORMACAO_ANTIGA):
    """
    A marca FORA da lista já guardada do curso com aulas de fora (CURSOS_COM_AULAS_DE_FORA: a formação antiga e os
    produtos que repetem um curso de antes), refeita pela comparação de agora (a vez chama no começo): a lista guardada
    antes de a comparação mudar, ou de o curso de antes ganhar o check de mais aulas, fica certa sem ser lida de novo.
    Só grava quando alguma marca muda. (antes, depois): quantas estavam e quantas ficaram de fora; (None, None) sem a
    lista.
    """
    mapa = cursos_robo.mapa_das_aulas()
    lista = cursos_robo.lista_do_curso(numero, mapa)
    if not lista:
        return None, None
    antes = sum(1 for aula in lista if aula.get(FORA))
    nova = [dict(aula) for aula in lista]
    depois = _marcar_as_de_fora(numero, nova, mapa)
    if [aula.get(FORA) for aula in nova] != [aula.get(FORA) for aula in lista]:
        marcas = [aula.get(FORA) for aula in nova]

        def mudar(dados):
            guardada = dados.get("lista") or []
            if len(guardada) != len(marcas):
                return
            for aula, marca_de_fora in zip(guardada, marcas):
                if marca_de_fora:
                    aula[FORA] = marca_de_fora
                else:
                    aula.pop(FORA, None)
        cursos_robo._mudar_o_curso(numero, mudar)
    return antes, depois


# --- A conferência das repetidas ---
# O que fica na aula que não abriu para ser conferida: quantas vezes. Na VEZES_DA_CONFERENCIA, ela sai das de fora e é gravada.
SEM_CONFERIR = "sem_conferir"
VEZES_DA_CONFERENCIA = 3
# Quantas em cada volta da vez, uns 5 min: entre uma volta e outra, a vez vê se o código mudou e se há aula para gravar.
REPETIDAS_POR_VOLTA = 30
FALHAS_SEGUIDAS_AQUI = 3
IGUAL, DIFERENTE = "a mesma duração", "outra duração"
SEM_A_DURACAO = "o player não mostrou a duração"
NAO_ABRIU_AS_SEGUIDAS = "a plataforma não abriu {} aulas seguidas"


def _por_conferir(aula):
    """O vídeo de fora que ainda não teve a duração exata lida no player, e que a plataforma já liberou?"""
    return bool(aula.get(FORA) and tipo_da(aula) == VIDEO and not presa(aula)
                and not (aula.get("exata") or aula.get("vista_em") or aula.get("gravada_em")))


def repetida_por_conferir(pular=(), mapa=None):
    """(curso, aula) do 1º vídeo de fora por conferir, na ordem dos cursos e da lista de cada um; None sem nenhum."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in CURSOS_COM_AULAS_DE_FORA:
        for indice, aula in enumerate(cursos_robo.lista_do_curso(numero, mapa), 1):
            if _por_conferir(aula) and (numero, indice) not in pular:
                return numero, indice
    return None


def _remarcar_a_aula(numero, indice):
    """A marca FORA de uma aula só, refeita com o que se sabe dela agora. True quando ela continua de fora."""
    mapa = cursos_robo.mapa_das_aulas()
    aula = dict(cursos_robo.lista_do_curso(numero, mapa)[indice - 1])
    _marcar_as_de_fora(numero, [aula], mapa)

    def marcar(guardada):
        guardada.pop(FORA, None)
        if aula.get(FORA):
            guardada[FORA] = aula[FORA]
    cursos_robo._mudar_o_curso(numero, lambda dados: cursos_robo._a_aula(dados, indice, marcar))
    return bool(aula.get(FORA))


def conferir_a_repetida(d, numero, indice, pausa):
    """
    O vídeo de fora aberto uma vez, sem tocar, para a duração exata do player, que fica na lista com o endereço, e a marca dele refeita com
    ela. (IGUAL, ""), continua de fora; (DIFERENTE, ""), vai para a fila da gravação; ("", o porquê fixo), não foi conferido.
    """
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    exata = None
    if aberta:
        xml = d.dump_hierarchy()
        exata = duracao_no_player(xml)
        anotar_a_aula_aberta(numero, indice, endereco_na_barra(xml), exata, comentarios_a_vista(xml))
        exata = exata or _duracao_lida_de_novo(d, numero, indice, pausa)
        porque = "" if exata else SEM_A_DURACAO
    if not exata:
        def contar(aula):
            aula[SEM_CONFERIR] = (aula.get(SEM_CONFERIR) or 0) + 1
        cursos_robo._mudar_o_curso(numero, lambda dados: cursos_robo._a_aula(dados, indice, contar))
    de_fora = _remarcar_a_aula(numero, indice)
    return ("", porque) if not exata else (IGUAL if de_fora else DIFERENTE, "")


def _uma_depois_da_outra(d, pausa, vigiar, maximo, da_vez, fazer):
    """
    Até `maximo` aulas abertas em seguida, sem tocar o vídeo: da_vez(pular) diz qual e fazer(d, numero, indice, pausa) devolve (o resultado,
    "") ou ("", o porquê fixo de não ter dado). A que falhou fica para a volta seguinte, e FALHAS_SEGUIDAS_AQUI param (o site fora do ar).
    vigiar() diz o porquê de parar no meio. Devolve ({curso: {resultado ou porquê: quantas}}, o porquê fixo de parar ou "").
    """
    contas, pular, seguidas = {}, set(), 0
    for _ in range(maximo):
        parar = vigiar() if vigiar else ""
        if parar:
            return contas, parar
        aula = da_vez(pular)
        if not aula:
            break
        numero, indice = aula
        resultado, porque = fazer(d, numero, indice, pausa)
        do_curso = contas.setdefault(numero, {})
        do_curso[resultado or porque] = do_curso.get(resultado or porque, 0) + 1
        seguidas = 0 if resultado else seguidas + 1
        if not resultado:
            pular.add((numero, indice))
        if seguidas >= FALHAS_SEGUIDAS_AQUI:
            return contas, NAO_ABRIU_AS_SEGUIDAS.format(seguidas)
    return contas, ""


def conferir_as_repetidas(d, pausa, vigiar=None, maximo=REPETIDAS_POR_VOLTA):
    """Até `maximo` vídeos de fora conferidos no segundo (conferir_a_repetida), como o _uma_depois_da_outra diz."""
    return _uma_depois_da_outra(d, pausa, vigiar, maximo, repetida_por_conferir, conferir_a_repetida)


def repetidas_em_numeros(numero, mapa=None):
    """(vídeos de fora já conferidos no segundo, vídeos de fora por conferir) do curso novo."""
    lista = cursos_robo.lista_do_curso(numero, mapa or cursos_robo.mapa_das_aulas())
    return (sum(1 for aula in lista if aula.get(FORA) and aula.get("exata")), sum(1 for aula in lista if _por_conferir(aula)))


# --- As páginas que faltam ler ---
# O robô aprendeu a ler a página aos poucos: os comentários com as respostas em 25/12 e os anexos em 26/12/2026. As aulas gravadas antes
# ficaram sem isso, e a repetida de outro curso nunca teve a página daqui lida, com os comentários de outros alunos. Regra do Rafael
# (31/12/2026, 16h24; DECISOES.md, Trabalho com o Claude): o que aparece num curso é procurado em todos. Com tudo gravado, a página de cada
# uma é lida sem o vídeo, e a que tem algo embaixo dele vai ao Claude no pacote das aulas.
PAGINA_INTEIRA_DESDE = "2026-12-26 03:15:00"
PAGINA_EM, SEM_PAGINA = "pagina_em", "sem_pagina"
VEZES_DA_PAGINA = 2
PAGINAS_POR_VOLTA = 10
COM_ALGO_PARA_LER, SEM_NADA_EMBAIXO = "com algo para ler", "sem nada embaixo do vídeo"
PAGINA_CORTADA = "a leitura parou no meio"

# O que cada aula já tinha e passa para a lista lida de novo.
MARCAS_DA_AULA = ("gravada_em", "sem_video", "vista_em", "endereco", "exata", "comentarios", SEM_CONFERIR, cursos_robo.MANDADA_REFAZER,
                  PAGINA_EM, SEM_PAGINA)


def _pagina_por_ler(aula):
    """A página da videoaula ainda precisa ser lida? A repetida, conferida no segundo, e a gravada antes de PAGINA_INTEIRA_DESDE."""
    if tipo_da(aula) != VIDEO or aula.get(PAGINA_EM) or presa(aula) or (aula.get(SEM_PAGINA) or 0) >= VEZES_DA_PAGINA:
        return False
    gravada = aula.get("gravada_em") or ""
    return gravada < PAGINA_INTEIRA_DESDE if gravada else bool(aula.get(FORA) and aula.get("exata"))


def pagina_por_ler(pular=(), mapa=None):
    """(curso, aula) da 1ª videoaula com a página por ler, na ordem dos cursos e da lista de cada um; None sem nenhuma."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    for numero in ORDEM:
        for indice, aula in enumerate(cursos_robo.lista_do_curso(numero, mapa), 1):
            if _pagina_por_ler(aula) and (numero, indice) not in pular:
                return numero, indice
    return None


def ler_as_paginas(d, pausa, vigiar=None, maximo=PAGINAS_POR_VOLTA):
    """
    Até `maximo` páginas lidas sem o vídeo, uma depois da outra: o texto, os links abertos só para ver, os anexos e os comentários com as
    respostas (guardar_o_texto_do_video). A cortada no meio (o robô pediu o celular) é lida de novo na volta seguinte.
    """
    def ler(celular, numero, indice, esperar):
        aula = cursos_robo.lista_do_curso(numero)[indice - 1]
        aberta, porque = ir_para_a_aula(celular, numero, indice, esperar)
        pasta = None
        if aberta:
            pasta, _info = guardar_o_texto_do_video(celular, numero, indice, aula.get("nome"), esperar, vigiar=vigiar)
            porque = PAGINA_CORTADA if vigiar and vigiar() else ""

        def marcar(guardada):
            if not porque:
                guardada[PAGINA_EM] = cursos_robo._texto(cursos_robo._agora())
            elif porque != PAGINA_CORTADA:
                guardada[SEM_PAGINA] = (guardada.get(SEM_PAGINA) or 0) + 1
        cursos_robo._mudar_o_curso(numero, lambda dados: cursos_robo._a_aula(dados, indice, marcar))
        return ("", porque) if porque else (COM_ALGO_PARA_LER if pasta else SEM_NADA_EMBAIXO, "")
    return _uma_depois_da_outra(d, pausa, vigiar, maximo, pagina_por_ler, ler)


def paginas_por_ler(numero, mapa=None):
    """Quantas páginas do curso novo faltam ler."""
    return sum(1 for aula in cursos_robo.lista_do_curso(numero, mapa or cursos_robo.mapa_das_aulas()) if _pagina_por_ler(aula))


def _com_as_marcas_de_antes(lista, de_antes):
    """
    Passa às aulas da lista, no lugar, as marcas que elas tinham na de antes (MARCAS_DA_AULA), pelo módulo e pelo nome. Duas de mesmo nome
    no mesmo módulo (os cursos 25, 29 e 30 têm) ficam cada uma com as suas, na ordem: com as da última, a 1ª abriria no endereço da outra.
    """
    antes = {}
    for aula in de_antes:
        antes.setdefault((_normal(aula.get("modulo")), _normal(aula.get("nome"))), []).append(aula)
    for aula in lista:
        iguais = antes.get((_normal(aula.get("modulo")), _normal(aula.get("nome"))))
        a_de_antes = iguais.pop(0) if iguais else {}
        aula.update({chave: a_de_antes[chave] for chave in MARCAS_DA_AULA if chave in a_de_antes})
        if a_de_antes.get("exata") and a_de_antes.get("segundos"):
            # A duração exata do player (a da lista vem em minutos) vale mais que a lida de novo.
            aula["segundos"] = a_de_antes["segundos"]


def guardar_a_lista(numero, lista, agora=None, pela_escolha=False):
    """
    A lista das aulas do curso novo, lida do player ([{"modulo", "nome", "segundos", "tipo"}], na ordem), no mapa: as
    marcas de cada aula (gravada, vista, o endereço e a duração exata do player) passam para a lista nova pelo módulo e
    pelo nome. Os vídeos já vistos noutro curso ficam com a marca FORA (_marcar_as_de_fora), e o produto que repete um curso de antes
    fica guardado no curso, achado pela marca. pela_escolha: a lista veio da escolha do módulo (ler_a_lista_pela_escolha), e as aulas
    abrem por ela. Devolve quantas ficaram de fora.
    """
    momento = cursos_robo._texto(cursos_robo._agora(agora))
    lista = [dict(aula) for aula in lista]
    mapa = cursos_robo.mapa_das_aulas()
    # As marcas antes da comparação: o vídeo já conferido no segundo é comparado pela duração exata, e não pelos minutos da lista.
    _com_as_marcas_de_antes(lista, cursos_robo.lista_do_curso(numero, mapa))
    fora = _marcar_as_de_fora(numero, lista, mapa)
    produto = produto_do_curso(numero, mapa)

    def mudar(dados):
        if produto and not dados.get("produto"):
            dados["produto"] = produto
        # De novo, com o que está no banco agora: a vez pode ter gravado uma aula no meio da leitura.
        _com_as_marcas_de_antes(lista, dados.get("lista") or [])
        dados.update(lista=lista, lista_em=momento, pela_escolha=bool(pela_escolha))
        dados.pop("lista_sem_bater", None)
        dados.pop(PELA_METADE, None)
    cursos_robo._mudar_o_curso(numero, mudar)
    return fora


def guardar_a_lista_sem_bater(numero, lista, agora=None):
    """A lista que não bateu com os conteúdos de cada módulo fica à parte, só para o Claude conferir."""
    momento = cursos_robo._texto(cursos_robo._agora(agora))
    cursos_robo._mudar_o_curso(numero, lambda dados: dados.update(lista_sem_bater={"lista": lista,
                                                                                   "lida_em": momento}))


def anotar_a_aula_aberta(numero, indice, endereco="", segundos=None, comentarios=None):
    """
    O endereço da aula e a duração exata do player, guardados na aula da lista quando ela abre; e, na conferência das repetidas, quantos
    comentários a página diz ter (comentarios_a_vista).
    """
    def marcar(aula):
        if endereco:
            aula["endereco"] = endereco
        if segundos:
            aula.update(segundos=int(segundos), exata=True)
        if comentarios is not None:
            aula["comentarios"] = comentarios
    cursos_robo._mudar_o_curso(numero, lambda dados: cursos_robo._a_aula(dados, indice, marcar))


def descrever_a_lista(numero, lista, fora=0):
    """A lista em números para o log: os módulos, as aulas, os vídeos e os documentos, e a duração."""
    modulos = len({aula.get("modulo") for aula in lista})
    videos = sum(1 for aula in lista if tipo_da(aula) == VIDEO)
    segundos = sum(aula.get("segundos") or 0 for aula in lista)
    return (f"curso {numero}: {modulos} módulo(s), {len(lista)} aula(s) ({videos} vídeo(s), "
            f"{len(lista) - videos} documento(s)), {segundos // 3600} h {segundos % 3600 // 60} min"
            + (f"; {fora} aula(s) de fora (já vistas noutro curso)" if fora else "") + _as_presas_em_numeros(lista))


def _as_presas_em_numeros(lista):
    """As aulas que a plataforma ainda não liberou, para o log: quantas são novas e até quando; vazio sem elas."""
    presas = [aula for aula in lista if presa(aula)]
    novas = sorted(aula[PRESA_ATE] for aula in presas if not aula.get(FORA))
    if not presas:
        return ""
    return f"; {len(presas)} ainda não liberada(s) pela plataforma, {len(novas)} nova(s)" + (
        f", a última até {novas[-1][8:10]}/{novas[-1][5:7]}" if novas else "")


# --- Os toques no celular ---
# Cada toque é num rótulo exato ou num lugar lido na tela, conferido antes (ponto_livre: dentro da página e fora de
# todo botão proibido), e o que vem depois é esperado pela tela, nunca pelo tempo só.
ESPERA_DA_PAGINA = 20
ESPERA_DO_MENU = 10
# Os toques no botão do perfil até o menu com o Minhas compras ficar à vista (a janela do app pode levar o menu junto).
VEZES_DO_MENU = 2
# A lista de compras rola até este tanto de vezes atrás do produto.
ROLAGENS_DAS_COMPRAS = 8
VEZES_DO_PRODUTO = 2                # a página do produto aberta sem o Assista à vista
# O dedo que rola a página: na margem esquerda dela (fora das linhas da lista e da bolha da conversa), sem embalo
# (cursos_robo.arrastar_sem_embalo).
X_DO_ARRASTO = 30
ARRASTO_PARA_BAIXO = (1900, 1100)
ARRASTO_PARA_CIMA = (900, 1700)
TEMPO_DO_ARRASTO = 0.6
# O vídeo do player ocupa a largura toda da página, margem incluída, e o toque que começa nele é do player: a página
# não rola. O dedo começa então logo abaixo do vídeo (ou logo acima, onde o arrasto anda mais), com esta folga da
# borda dele (20/12/2026, às 01:45, no curso 25: a subida ao alto parou com o vídeo no ponto do dedo, longe do perfil,
# e o módulo 2 não abriu).
FOLGA_DO_VIDEO = 40
# O vídeo em pé enche quase a tela toda: com a página uns 100 px abaixo do alto, sobram 80 px em cima dele e 120 embaixo (1/01/2027, 4h39,
# aula 177 do curso 25: a subida não achou lugar para o dedo, foi por cima do vídeo e não andou). Sem lugar com a folga de sempre, o dedo
# começa mais perto do vídeo e da borda da página (FOLGA_CURTA), e o arrasto curto já serve: ele abre lugar para o seguinte.
FOLGA_CURTA = 15
# O arrasto mais curto que ainda anda a página; sem lugar para ele, fica o de sempre.
ARRASTO_MINIMO, ARRASTO_COM_FOLGA = 60, 200
# A procura de uma aula ou de um módulo na lista do player para depois destas voltas (a mentoria em grupo, com 4 aulas,
# coube em 3 telas).
VOLTAS_DA_LISTA = 150
# A subida ao alto vai até o perfil, e para antes só quando a página não anda mais (a tela igual depois de
# SUBIDAS_SEM_ANDAR arrastos seguidos). A formação antiga tem 34 módulos, e, com eles abertos, a página passa de 90 mil
# px (20/12/2026: às 02:58, as 20 subidas de antes não chegavam ao perfil com 3 módulos abertos, e, às 04:21, nem 120
# com os 34).
SUBIDAS_ATE_O_ALTO = 300
SUBIDAS_SEM_ANDAR = 2
# A lista é lida numa descida só, com os módulos fechados abertos no caminho (_descer_lendo): até estes passos, uns 130
# arrastos e um toque por módulo na formação antiga. O que ficar faltando é lido em mais uma descida, até
# DESCIDAS_DA_LISTA ao todo.
PASSOS_DA_DESCIDA = 400
DESCIDAS_DA_LISTA = 2
# A lista que não bateu nas duas descidas: antes de desistir, a página sobe do fim até o botão do módulo que não bateu e
# desce por ele, só rolando, com cada tela anotada no caso (até estas telas, menos que as ações que o caso guarda), para
# o Claude ver as linhas dele (20/12/2026: o módulo 20 da formação antiga com 9 de 10 conteúdos em duas descidas, e o
# caso só tinha a tela do fim da página).
TELAS_DO_MODULO_NO_CASO = 6
# A linha só é tocada inteira à vista, com esta folga das bordas da página (a barra do Chrome no alto, a do Android
# embaixo).
FOLGA_DA_BORDA = 60

SEM_A_PLATAFORMA = "a página da plataforma não abriu"
SEM_AS_COMPRAS = "a lista de compras não abriu"
SEM_O_PRODUTO = "o produto não apareceu na lista de compras"
SEM_O_ASSISTA = "a página do produto não mostrou o Assista"
SO_OS_CARTOES = "o produto sem o Assista, com os módulos em cartões"
SEM_O_PLAYER = "a página do player não abriu"
SEM_A_AULA_NA_LISTA = "a aula não apareceu na lista do player"
SEM_OS_CONTEUDOS = "nenhum cartão abriu a página Conteúdos"
SEM_A_ESCOLHA = "a escolha do módulo não abriu"
SEM_O_MODULO = "o módulo não ficou aberto pela escolha"
OUTRA_AULA = "a página aberta não é a da aula da vez"
LISTA_PELA_METADE = "a lista não chegou ao fim"
CONTEUDO_SEM_CAMINHO = "o conteúdo da vez não é um vídeo, e o caminho desse tipo ainda não foi feito"
SEM_O_PRODUTO_ESCOLHIDO = "o curso sem o produto escolhido"


# A janela do app da plataforma por cima da página inicial (vista em 19/12/2026, quando a 1ª aula da vez não abriu por
# ela): um AlertDialog com o Baixar agora! (nunca tocado), o "Não mostrar novamente" e o Close, que esconde a página da
# leitura da tela. Ela sai pelo Close, como o Fechar das propagandas de app nas páginas dos links, até
# FECHADAS_POR_ESPERA vezes em cada espera.
# A janela da IA do site sai do mesmo jeito, sem nada tocado nem escrito nela. Ela abre quando um toque cai no balão que a IA põe, de vez
# em quando, por cima do Próximo conteúdo (1/01/2027, 4h16: a aula seguinte à conferida não abriu, nem nenhuma das outras, com ela na tela).
ROTULOS_DO_CLOSE = ("Close", "Fechar")
FECHADAS_POR_ESPERA = 2
JANELA_DO_APP_FECHADA, JANELA_DA_IA_FECHADA = "janela do app fechada", "janela da IA fechada"


def _fechar_da_janela(xml, e_dela):
    """O ponto do Close da janela (o AlertDialog) por cima da página que tem um texto em que e_dela(texto) vale; None sem ela."""
    nos = cursos_robo._nos(xml)
    for janela in nos:
        if janela["classe"] != "AlertDialog":
            continue
        dentro = [no for no in nos if no is not janela and _dentro(_centro(no["caixa"]), janela["caixa"])]
        if not any(e_dela((no["texto"] or no["descricao"]).strip()) for no in dentro):
            continue
        for no in dentro:
            if no["classe"] == "Button" and (no["texto"] or no["descricao"]).strip() in ROTULOS_DO_CLOSE:
                return _centro(no["caixa"])
    return None


def fechar_da_janela_do_app(xml):
    """O ponto do Close da janela do app por cima da página (o AlertDialog com o Baixar agora!); None sem ela."""
    return _fechar_da_janela(xml, lambda texto: any(pedaco in texto for pedaco in PROIBIDOS_NO_MEIO))


def fechar_da_janela_da_ia(xml):
    """O ponto do Fechar da janela da IA do site por cima da aula (o AlertDialog com as SUGESTOES_DA_IA); None sem ela."""
    return _fechar_da_janela(xml, lambda texto: texto in SUGESTOES_DA_IA)


def _tirar_a_janela(d, xml):
    """A janela do app ou a da IA por cima da página fechada pelo Close dela, com o registro. True se havia uma e foi tocada."""
    for achar, fechada in ((fechar_da_janela_do_app, JANELA_DO_APP_FECHADA), (fechar_da_janela_da_ia, JANELA_DA_IA_FECHADA)):
        if _tocar(d, xml, achar(xml)):
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, fechada, "pelo Close, por cima da página da plataforma nova",
                                         ok=True)
            return True
    return False


def _esperar(d, pausa, achou, espera=ESPERA_DA_PAGINA):
    """
    A tela lida de tempos em tempos até achou(tela) dar algo; (o que deu ou None, a última tela). A janela do app ou a da IA que
    tampa a página sai pelo Close no meio da espera (_tirar_a_janela).
    """
    xml, fechadas = "", 0
    for _ in range(max(1, espera // cursos_robo.PASSO_DA_ESPERA)):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        xml = d.dump_hierarchy()
        if fechadas < FECHADAS_POR_ESPERA and _tirar_a_janela(d, xml):
            fechadas += 1
            continue
        achado = achou(xml)
        if achado:
            return achado, xml
    return None, xml


def _tocar(d, xml, ponto):
    """O toque só num ponto livre (ponto_livre). True se tocou."""
    if not ponto or not ponto_livre(xml, ponto):
        return False
    d.click(*ponto)
    return True


def _dedo_fora_do_video(xml, de_y, ate_y):
    """
    (de_y, ate_y) do arrasto da página com o dedo começando fora do vídeo do player: o de sempre, sem o vídeo no ponto
    do dedo; com ele, o dedo logo abaixo do vídeo ou logo acima, onde o arrasto anda mais, no mesmo rumo e no máximo o
    mesmo tanto, dentro da página (o dedo pode passar por cima do vídeo: a rolagem é de quem recebeu o toque). Com o vídeo em pé, que
    quase não deixa lugar, mais perto dele e da borda (FOLGA_CURTA).
    """
    caixa = caixa_do_video(xml)
    if not caixa or not caixa[1] <= de_y <= caixa[3]:
        return de_y, ate_y
    alto, pe = _altura_util(xml)
    de_perto = FOLGA_DA_BORDA - FOLGA_CURTA
    melhor = (de_y, de_y)
    for do_video, de_cima, de_baixo in ((FOLGA_DO_VIDEO, alto, pe), (FOLGA_DO_VIDEO, alto - de_perto, pe + de_perto),
                                        (FOLGA_CURTA, alto - de_perto, pe + de_perto)):
        for comeco in (caixa[3] + do_video, caixa[1] - do_video):
            if not de_cima <= comeco <= de_baixo:
                continue
            fim = min(max(comeco + ate_y - de_y, de_cima), de_baixo)
            if abs(fim - comeco) > abs(melhor[1] - melhor[0]):
                melhor = (comeco, fim)
        if abs(melhor[1] - melhor[0]) >= ARRASTO_COM_FOLGA:
            break
    return melhor if abs(melhor[1] - melhor[0]) >= ARRASTO_MINIMO else (de_y, ate_y)


def _rolar(d, pausa, para_cima=False, xml=None):
    """
    A página rolada um tanto, pela margem esquerda (sem tocar em nada dela), com o dedo começando fora do vídeo do
    player (_dedo_fora_do_video). xml é a tela de agora; sem ela, a tela é lida aqui.
    """
    de_y, ate_y = ARRASTO_PARA_CIMA if para_cima else ARRASTO_PARA_BAIXO
    de_y, ate_y = _dedo_fora_do_video(d.dump_hierarchy() if xml is None else xml, de_y, ate_y)
    cursos_robo.arrastar_sem_embalo(d, X_DO_ARRASTO, de_y, ate_y, TEMPO_DO_ARRASTO)
    pausa(1)


def _entrar(d, pausa):
    """O login da plataforma com o acesso do curso guardado 1 (cursos_robo.entrar_no_curso)."""
    import postador_shopee_video as ps   # aqui dentro: o postador importa o cursos_robo
    return cursos_robo.entrar_no_curso(d, ps.escrever, ps.achar, pausa, numero=GUARDADO_DA_PLATAFORMA)


def _na_plataforma(xml):
    """A página da plataforma com o botão do perfil, ou a de login: "perfil", "login" ou ""."""
    if botao_do_perfil(xml):
        return "perfil"
    return "login" if cursos_robo.campos_do_login(xml) or cursos_robo.etapa_do_login(xml) else ""


def abrir_a_plataforma(d, pausa):
    """
    O link do curso guardado 1 (a página inicial da plataforma) aberto na guia da frente, escrito na barra de endereço
    (o link por fora abriria uma guia nova a cada vez: o Chrome chegou a 19 guias no mapa de 19/12/2026); sem a barra,
    pelo link por fora. "" com o link aberto; o porquê fixo sem ele.
    """
    curso_guardado, total = cursos_robo.curso_guardado(GUARDADO_DA_PLATAFORMA)
    link = curso_guardado.get("link")
    if not link:
        return f"não há o curso {GUARDADO_DA_PLATAFORMA} na lista dos guardados ({total} guardado(s))"
    escrito, _porque, _tela = cursos_robo.escrever_o_endereco(d, link, pausa)
    if escrito:
        return ""
    aberto, porque = cursos_robo.abrir_o_curso(d, GUARDADO_DA_PLATAFORMA)
    return "" if aberto else porque


def abrir_as_compras(d, pausa):
    """
    A lista de compras da plataforma na tela: o link do curso guardado 1 aberto no Chrome (com o login, quando o site
    pede), o botão do perfil e o Minhas compras. "" com a lista na tela; o porquê fixo sem ela.
    """
    if cursos_robo.trazer_o_chrome(d, pausa) == cursos_robo.CHROME_DEITADO:
        return cursos_robo.CHROME_DEITADO
    logado = False
    for _ in range(2):
        porque = abrir_a_plataforma(d, pausa)
        if porque:
            return porque
        onde, xml = _esperar(d, pausa, _na_plataforma)
        if onde == "perfil":
            break
        if onde != "login" or logado:
            return cursos_robo.SEM_O_LOGIN if logado else SEM_A_PLATAFORMA
        entrou, porque = _entrar(d, pausa)
        if not entrou:
            # O código de 6 números do aparelho novo fica com o Rafael (cursos_robo.PEDIU_O_CODIGO).
            return porque
        logado = True
    else:
        return SEM_A_PLATAFORMA
    ponto = None
    for _ in range(VEZES_DO_MENU):
        if not _tocar(d, xml, botao_do_perfil(xml)):
            return SEM_AS_COMPRAS
        ponto, xml = _esperar(d, pausa, lambda tela: botao_com_texto(tela, MINHAS_COMPRAS), espera=ESPERA_DO_MENU)
        if ponto:
            break
        # A janela do app (baixe o app) que abre por cima do menu sai pelo Close no meio da espera e leva o menu junto
        # (20/12/2026, às 00:33, a lista do curso 25 não abriu): o perfil é tocado de novo, na página de agora.
        xml = d.dump_hierarchy()
    if not _tocar(d, xml, ponto):
        return SEM_AS_COMPRAS
    achados, _xml = _esperar(d, pausa, produtos_na_tela)
    return "" if achados else SEM_AS_COMPRAS


def _altura_util(xml):
    """(o alto, o pé) da parte da página que se vê: o WebView, sem a folga das bordas."""
    pagina = next((no["caixa"] for no in cursos_robo._nos(xml) if no["classe"] == "WebView"), (0, 0, 0, 0))
    return pagina[1] + FOLGA_DA_BORDA, pagina[3] - FOLGA_DA_BORDA


def ler_os_produtos(d, pausa):
    """Os nomes da lista de compras, na ordem da tela, rolando até o fim dela ([] sem a lista na tela)."""
    nomes, iguais = [], 0
    for _ in range(ROLAGENS_DAS_COMPRAS * 2):
        xml = d.dump_hierarchy()
        novos = [p["nome"] for p in produtos_na_tela(xml) if p["nome"] not in nomes]
        nomes.extend(novos)
        iguais = 0 if novos else iguais + 1
        if iguais >= 2:
            break
        _rolar(d, pausa, xml=xml)
    return nomes


def abrir_o_produto(d, nome, pausa):
    """
    O produto (o nome exato) aberto na lista de compras, já na tela: rolada até ele ficar inteiro à vista e fora da
    bolha de ajuda. "" com a página do produto aberta (o Assista ou os módulos); o porquê fixo sem ela.
    """
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        alto, pe = _altura_util(xml)
        alvo = next((no for no in cursos_robo._nos(xml)
                     if _normal(no["descricao"]) == _normal(PREFIXO_DO_PRODUTO + nome) and no["clicavel"]), None)
        if alvo and alto <= alvo["caixa"][1] and alvo["caixa"][3] <= pe and _tocar(d, xml, _centro(alvo["caixa"])):
            achado, _xml = _esperar(d, pausa, lambda tela: not produtos_na_tela(tela))
            return "" if achado else SEM_O_PRODUTO
        _rolar(d, pausa, xml=xml)
    return SEM_O_PRODUTO


def abrir_o_player(d, numero, pausa):
    """
    A página do player do curso novo: a lista de compras, o produto do curso e o Assista. "" com o player na tela (a
    aula que o site escolher); o porquê fixo sem ele. O Assista que não apareceu ganha a página do produto aberta de novo,
    até VEZES_DO_PRODUTO vezes; a que ainda assim só tem os cartões dos módulos (o curso 30) é SO_OS_CARTOES, com o alto
    dela na tela.
    """
    nome = produto_do_curso(numero)
    if not nome:
        return SEM_O_PRODUTO_ESCOLHIDO
    porque, com_cartoes = "", False
    for _ in range(VEZES_DO_PRODUTO):
        porque = abrir_as_compras(d, pausa) or abrir_o_produto(d, nome, pausa) or _tocar_no_assista(d, pausa)
        if porque != SEM_O_ASSISTA:
            return porque
        com_cartoes = bool(cartoes_na_tela(d.dump_hierarchy()))     # no pé da página, aonde a procura chegou
    # O caso de quem chamou guarda a tela de agora: o alto da página diz mais que o pé dela.
    if not (abrir_as_compras(d, pausa) or abrir_o_produto(d, nome, pausa)):
        _esperar(d, pausa, lambda tela: _produto_na_tela(tela) or cartoes_na_tela(tela), espera=ESPERA_DO_MENU)
        porque = SO_OS_CARTOES if com_cartoes else porque
    return porque


def _produto_na_tela(xml):
    """O que diz como o produto abre: o Assista, ou os cartões dos módulos de quem não o tem."""
    return bool(botao_com_texto(xml, ASSISTA)) or so_com_os_cartoes(xml) or cartoes_so_com_imagem(xml)


def _tocar_no_assista(d, pausa):
    """O Assista da página do produto na tela, procurado do alto ao fim dela, e o player que ele abre: "" ou o porquê fixo."""
    # O alto da página chega por partes: rolada cedo demais, ela passa do Assista (26/12/2026, às 2h43, o curso 30).
    _esperar(d, pausa, _produto_na_tela)
    antes = None
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        if so_com_os_cartoes(xml):
            # Só a página que segue assim na leitura seguinte: a que ainda carrega pode mostrar o aviso antes do Assista.
            pausa(cursos_robo.PASSO_DA_ESPERA)
            xml = d.dump_hierarchy()
            if so_com_os_cartoes(xml):
                return SO_OS_CARTOES
        ponto = botao_com_texto(xml, ASSISTA)
        if not ponto and cartoes_so_com_imagem(xml):
            pausa(cursos_robo.PASSO_DA_ESPERA)
            xml = d.dump_hierarchy()
            ponto = botao_com_texto(xml, ASSISTA)
            if not ponto and cartoes_so_com_imagem(xml):
                return SO_OS_CARTOES
        alto, pe = _altura_util(xml)
        if ponto and alto <= ponto[1] <= pe and _tocar(d, xml, ponto):
            achado, _xml = _esperar(d, pausa, pagina_do_player)
            return "" if achado else SEM_O_PLAYER
        if _retrato(xml) == antes:
            break
        antes = _retrato(xml)
        _rolar(d, pausa, xml=xml)
    return SEM_O_ASSISTA


def subir_ao_alto(d, pausa):
    """
    A página do player rolada até o alto (o botão do perfil à vista), sem nunca passar dele. True no alto; False quando
    a página para de andar antes dele (a tela igual depois de SUBIDAS_SEM_ANDAR arrastos seguidos).
    """
    antes, parada = None, 0
    for _ in range(SUBIDAS_ATE_O_ALTO):
        xml = d.dump_hierarchy()
        if botao_do_perfil(xml):
            return True
        retrato = _retrato(xml)
        parada = parada + 1 if retrato == antes else 0
        if parada >= SUBIDAS_SEM_ANDAR:
            return False
        antes = retrato
        _rolar(d, pausa, para_cima=True, xml=xml)
    return bool(botao_do_perfil(d.dump_hierarchy()))


def _itens_da_tela(xml):
    """Os botões dos módulos e as aulas à vista, de cima para baixo: [("m", módulo) ou ("a", aula)]."""
    itens = [(m["centro"][1], 0, ("m", m)) for m in modulos_na_tela(xml)]
    itens += [(a["centro"][1], 1, ("a", a)) for a in aulas_na_tela(xml)]
    return [item for _y, _vez, item in sorted(itens, key=lambda item: (item[0], item[1]))]


def _retrato(xml):
    """Os textos da página à vista, com o lugar de cada um: a página que não mudou com a rolagem chegou ao fim."""
    return tuple((no["texto"], no["descricao"], no["caixa"]) for no in cursos_robo._nos(xml)
                 if no["texto"] or no["descricao"])


def _abrir_o_modulo(d, pausa, ordem):
    """O botão do módulo fechado tocado (o acordeão abre as aulas dele embaixo), achado rolando do alto. True se tocou."""
    if not subir_ao_alto(d, pausa):
        return False
    for _ in range(VOLTAS_DA_LISTA):
        xml = d.dump_hierarchy()
        alto, pe = _altura_util(xml)
        modulo = next((m for m in modulos_na_tela(xml) if m["ordem"] == ordem), None)
        if modulo and alto <= modulo["caixa"][1] and modulo["caixa"][3] <= pe:
            if not _tocar(d, xml, modulo["centro"]):
                return False
            pausa(cursos_robo.PASSO_DA_ESPERA)
            return True
        _rolar(d, pausa, xml=xml)
    return False


def _juntar_as_aulas(lidas, novas):
    """
    As aulas de um módulo lidas até aqui com as da tela nova, na ordem: a maior ponta das lidas que começa a tela nova
    fica uma vez só (a rolagem deixa parte da tela de antes à vista), e o resto vem depois. A comparação é pelo nome
    normalizado, e duas aulas de mesmo nome uma depois da outra contam duas (20/12/2026: o módulo 20 da formação antiga
    ficou com 9 de 10 em duas descidas, com cada nome contado uma vez só).
    """
    nomes_lidos = [_normal(aula["nome"]) for aula in lidas]
    nomes_novos = [_normal(aula["nome"]) for aula in novas]
    for tamanho in range(min(len(lidas), len(novas)), 0, -1):
        if nomes_lidos[-tamanho:] == nomes_novos[:tamanho]:
            return lidas + novas[tamanho:]
    return lidas + novas


def _com_o_modulo(itens, passados, ultimo):
    """
    Cada aula à vista (_itens_da_tela) com a ordem do módulo dela, o do botão logo acima: a de antes do 1º botão à vista é do módulo de
    antes dele, e, sem botão à vista, do módulo da última linha da tela de antes, `ultimo` (o maior botão já visto não serve: os botões dos
    módulos fechados de baixo descem quando um módulo abre). passados, os módulos com o botão já visto na descida, ganha os da tela.
    ([(ordem ou None, aula)], a ordem do módulo da última linha).
    """
    primeiro = next((item["ordem"] for tipo, item in itens if tipo == "m"), None)
    atual = ultimo if primeiro is None else max((ordem for ordem in passados if ordem < primeiro), default=None)
    aulas = []
    for tipo, item in itens:
        if tipo == "m":
            atual = item["ordem"]
            passados.add(atual)
        else:
            aulas.append((atual, item))
    return aulas, atual


def _descer_lendo(d, pausa, vistos, por_modulo, completos=frozenset()):
    """
    Uma descida da lista, do alto ao fim da página: cada botão de módulo à vista anotado em vistos ({ordem: nome e
    conteúdos}) e cada aula no módulo dela (_com_o_modulo), na ordem, juntando as telas pelo _juntar_as_aulas (por_modulo, as aulas
    lidas de cada módulo). O módulo fechado (o botão do seguinte
    logo embaixo do dele, ou o fim da página) e ainda com aulas faltando é aberto pelo botão dele, inteiro à vista e no
    lugar livre, uma vez por descida, e a descida segue dali: o acordeão da plataforma deixa vários abertos, e nada de
    voltar ao alto entre um módulo e outro. Os módulos de completos (já certos numa descida de antes) não são lidos de
    novo. True no fim da página (a tela que a rolagem não mudou).
    """
    passados, tocados, antes, ultimo = set(), set(), None, None
    for _ in range(PASSOS_DA_DESCIDA):
        xml = d.dump_hierarchy()
        retrato = _retrato(xml)
        no_fim = retrato == antes
        itens = _itens_da_tela(xml)
        vistos.update({item["ordem"]: {"nome": item["nome"], "conteudos": item["conteudos"]} for tipo, item in itens if tipo == "m"})
        das_aulas, ultimo = _com_o_modulo(itens, passados, ultimo)
        na_tela = {}
        for ordem, aula in das_aulas:
            if ordem is not None:
                na_tela.setdefault(ordem, []).append(aula)
        for ordem, aulas in na_tela.items():
            if ordem not in completos:
                por_modulo[ordem] = _juntar_as_aulas(por_modulo.get(ordem, []), aulas)
        alto, pe = _altura_util(xml)
        fechado = None
        for i, (tipo, item) in enumerate(itens):
            if (tipo != "m" or item["ordem"] in tocados
                    or len(por_modulo.get(item["ordem"], [])) >= item["conteudos"]):
                continue
            seguinte = itens[i + 1][0] if i + 1 < len(itens) else None
            if ((seguinte == "m" or (seguinte is None and no_fim))
                    and alto <= item["caixa"][1] and item["caixa"][3] <= pe):
                fechado = item
                break
        if fechado:
            tocados.add(fechado["ordem"])
            if _tocar(d, xml, fechado["centro"]):
                pausa(cursos_robo.PASSO_DA_ESPERA)
                antes = None
                continue
        if no_fim:
            return True
        antes = retrato
        _rolar(d, pausa, xml=xml)
    return False


def _mostrar_o_modulo_ao_caso(d, pausa, ordem):
    """
    O módulo que não bateu à vista para o caso da lista: a página sobe do fim até o botão dele e desce por ele, tela a
    tela, até o botão do seguinte inteiro à vista (ou o fim da página), com cada tela anotada entre as ações do caso
    (casos_robo.anotar_tela; os arrastos da lista não entram nelas). Só rola, nada é tocado, e o que falhar aqui não
    muda a leitura. True quando o botão dele ficou à vista.
    """
    import casos_robo
    try:
        antes = None
        for _ in range(VOLTAS_DA_LISTA):
            xml = d.dump_hierarchy()
            if any(modulo["ordem"] == ordem for modulo in modulos_na_tela(xml)):
                break
            retrato = _retrato(xml)
            if retrato == antes:
                return False
            antes = retrato
            _rolar(d, pausa, para_cima=True, xml=xml)
        else:
            return False
        antes = None
        for _ in range(TELAS_DO_MODULO_NO_CASO):
            casos_robo.anotar_tela(d, f"lista: o módulo {ordem} à vista")
            _alto, pe = _altura_util(xml)
            retrato = _retrato(xml)
            if retrato == antes or any(modulo["ordem"] == ordem + 1 and modulo["caixa"][3] <= pe
                                       for modulo in modulos_na_tela(xml)):
                break
            antes = retrato
            _rolar(d, pausa, xml=xml)
            xml = d.dump_hierarchy()
        return True
    except Exception as e:
        print(f"módulo à vista para o caso: não deu ({type(e).__name__})")
        return False


def ler_a_lista(d, pausa):
    """
    Na página do player, a lista do curso: os módulos (os botões do acordeão, com quantos conteúdos cada um tem) e os
    conteúdos de cada um, na ordem, lidos numa descida só do alto ao fim da página, com os módulos fechados abertos no
    caminho (_descer_lendo). O módulo que não bateu (o aberto que fechou, a aula que não carregou a tempo) é lido do
    zero em mais uma descida, até DESCIDAS_DA_LISTA. A lista só vale quando cada módulo tem lidos os conteúdos que diz
    ter, nem a menos nem a mais. (a lista [{"modulo", "nome", "segundos", "tipo"}] e "" ou, sem bater, a lista lida e o
    porquê fixo, para ficar à parte; [] e o porquê sem ler a lista).
    """
    vistos, por_modulo, completos = {}, {}, set()

    def lida():
        return [{"modulo": vistos[ordem]["nome"], "nome": aula["nome"], "segundos": aula["segundos"],
                 "tipo": aula["tipo"]} for ordem in sorted(vistos) for aula in por_modulo.get(ordem, [])]
    for descida in range(DESCIDAS_DA_LISTA):
        if not subir_ao_alto(d, pausa):
            return [], "a página do player não voltou ao alto"
        if not _descer_lendo(d, pausa, vistos, por_modulo, completos):
            return [], LISTA_PELA_METADE
        errados = [ordem for ordem in sorted(vistos) if len(por_modulo.get(ordem, [])) != vistos[ordem]["conteudos"]]
        if not errados:
            break
        if descida + 1 == DESCIDAS_DA_LISTA:
            # Lido de novo e ainda sem bater (aulas a menos, ou a mais, de outro módulo): a lista não vale, e o módulo
            # fica à vista para o caso.
            ordem = errados[0]
            _mostrar_o_modulo_ao_caso(d, pausa, ordem)
            return lida(), f"o módulo {ordem} com {len(por_modulo.get(ordem, []))} de " \
                           f"{vistos[ordem]['conteudos']} conteúdo(s) lido(s)"
        # O módulo que não bateu é lido do zero na descida seguinte, e só ele: o certo não é juntado de novo.
        completos = {ordem for ordem in vistos if ordem not in errados}
        for ordem in errados:
            por_modulo.pop(ordem, None)
    lista = lida()
    if not lista:
        return [], "nenhuma aula na lista"
    return lista, ""


def _cartoes_do_produto(d, pausa):
    """Os nomes dos cartões dos módulos da página do produto, na ordem, rolando do alto até o fim dela."""
    if not subir_ao_alto(d, pausa):
        return []
    nomes, antes = [], None
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        for cartao in cartoes_na_tela(xml):
            if cartao["nome"] not in nomes:
                nomes.append(cartao["nome"])
        retrato = _retrato(xml)
        if retrato == antes:
            break
        antes = retrato
        _rolar(d, pausa, xml=xml)
    return nomes


def _abrir_o_cartao(d, pausa, nome):
    """O cartão do módulo (o nome exato) tocado inteiro à vista, rolando do alto; True com a página Conteúdos dele."""
    if not subir_ao_alto(d, pausa):
        return False
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        cartao = next((c for c in cartoes_na_tela(xml) if c["nome"] == nome and _linha_inteira(xml, c["caixa"])), None)
        if cartao:
            if not _tocar(d, xml, _centro(cartao["caixa"])):
                return False
            achado, _xml = _esperar(d, pausa, pagina_dos_conteudos)
            return bool(achado)
        _rolar(d, pausa, xml=xml)
    return False


SEM_AULAS = "nenhuma aula na página Conteúdos"
ESPERA_DAS_LINHAS = 30              # s: as aulas do módulo chegam depois do título da página dele


def _ler_os_conteudos(d, pausa):
    """
    A página Conteúdos de um módulo lida do alto ao fim (a rolagem que não muda a tela): as aulas na ordem dos números
    das linhas, só com a numeração seguida de 1 ao fim. (as aulas ou [], o porquê fixo).
    """
    por_numero, antes = {}, None
    # Lida logo que o título apareceu, a página parecia vazia (26/12/2026, às 2h19, o curso 28).
    _esperar(d, pausa, linhas_dos_conteudos, espera=ESPERA_DAS_LINHAS)
    for _ in range(VOLTAS_DA_LISTA):
        xml = d.dump_hierarchy()
        for aula in linhas_dos_conteudos(xml):
            por_numero.setdefault(aula["numero"], aula)
        retrato = _retrato(xml)
        if retrato == antes:
            break
        antes = retrato
        _rolar(d, pausa, xml=xml)
    else:
        return [], LISTA_PELA_METADE
    if not por_numero:
        return [], SEM_AULAS
    if sorted(por_numero) != list(range(1, len(por_numero) + 1)):
        return [], f"a numeração das aulas pulou ({len(por_numero)} lida(s) até a {max(por_numero)})"
    return [por_numero[numero] for numero in sorted(por_numero)], ""


def ler_a_lista_dos_cartoes(d, numero, pausa):
    """
    A lista do produto sem o Assista (os e-books, so_com_os_cartoes), com a página do produto na tela: os cartões dos
    módulos, na ordem, cada um aberto (do 2º em diante, pela lista de compras e o produto de novo, como a vez abre) e a
    página Conteúdos dele lida do alto ao fim. (a lista [{"modulo", "nome", "segundos", "tipo"}] ou [], o porquê fixo).
    """
    nomes = _cartoes_do_produto(d, pausa)
    if not nomes:
        return [], "o produto sem os cartões dos módulos"
    lista = []
    for indice, nome in enumerate(nomes, 1):
        if indice > 1:
            porque = abrir_as_compras(d, pausa) or abrir_o_produto(d, produto_do_curso(numero), pausa)
            if porque:
                return [], porque
        if not _abrir_o_cartao(d, pausa, nome):
            return [], f"o cartão do módulo {indice} não abriu"
        aulas, porque = _ler_os_conteudos(d, pausa)
        if not aulas:
            return [], f"o módulo {indice}: {porque}"
        lista += [_para_a_lista(nome, aula) for aula in aulas]
    return lista, ""


# --- O curso pela escolha do módulo (os cartões só com imagem) ---
ROLAGENS_DA_ESCOLHA = 30
MARGEM_DA_ESCOLHA = 60              # px: o dedo começa e acaba dentro da parte que rola
ESPERA_DO_MODULO = 15               # s: as aulas do módulo escolhido no lugar das do de antes
VEZES_DO_MODULO = 2


def _abrir_os_conteudos(d, pausa):
    """Da página do produto, a página Conteúdos pelo 1º cartão inteiro à vista, seja de que módulo for. True com ela na tela."""
    for _ in range(ROLAGENS_DAS_COMPRAS):
        xml = d.dump_hierarchy()
        cartao = next((c for c in cartoes_na_tela(xml) if _linha_inteira(xml, c["caixa"])), None)
        if cartao and _tocar(d, xml, _centro(cartao["caixa"])):
            return bool(_esperar(d, pausa, pagina_dos_conteudos)[0])
        _rolar(d, pausa, xml=xml)
    return False


def _abrir_a_escolha(d, pausa):
    """A lista dos módulos aberta por cima da página Conteúdos (a que já está aberta fica): True com ela na tela."""
    for _ in range(VOLTAS_DA_LISTA):
        xml = d.dump_hierarchy()
        if lista_da_escolha(xml)[1]:
            return True
        aberto = modulo_da_escolha(xml)
        if aberto:
            _tocar(d, xml, aberto[1])
            return bool(_esperar(d, pausa, lambda tela: lista_da_escolha(tela)[1], espera=ESPERA_DO_MENU)[0])
        if not pagina_dos_conteudos(xml) and not linhas_dos_conteudos(xml):
            return False
        # Nas aulas de um módulo comprido: a escolha fica no alto delas, e aparece antes de a página chegar ao alto.
        _rolar(d, pausa, para_cima=True, xml=xml)
    return False


def _rolar_a_escolha(d, pausa, caixa, para_cima=False):
    """A lista dos módulos rolada por dentro dela."""
    de_y, ate_y = caixa[3] - MARGEM_DA_ESCOLHA, caixa[1] + MARGEM_DA_ESCOLHA
    if para_cima:
        de_y, ate_y = ate_y, de_y
    cursos_robo.arrastar_sem_embalo(d, (caixa[0] + caixa[2]) // 2, de_y, ate_y, TEMPO_DO_ARRASTO)
    pausa(1)


def modulos_da_escolha(d, pausa):
    """Os nomes de todos os módulos do curso, na ordem, lidos na lista da escolha, do alto ao fim dela; ela fica aberta. [] sem ela."""
    if not _abrir_a_escolha(d, pausa):
        return []
    lidos = []
    for para_cima in (True, False):
        # Aberta, ela mostra o módulo de agora, que pode ser do meio do curso: primeiro, até o alto; depois, lendo até o fim.
        antes = None
        for _ in range(ROLAGENS_DA_ESCOLHA):
            caixa, vistos = lista_da_escolha(d.dump_hierarchy())
            if not vistos or vistos == antes:
                break
            antes = vistos
            if not para_cima:
                lidos = _juntar_as_aulas(lidos, [{"nome": nome} for nome, _centro_dele in vistos])
            _rolar_a_escolha(d, pausa, caixa, para_cima)
    return [modulo["nome"] for modulo in lidos]


def _onde_na_escolha(nomes, vistos):
    """A posição, entre os nomes do curso, do 1º módulo à vista na lista; None quando os vistos não são um trecho deles."""
    iguais = [_normal(nome) for nome, _centro_dele in vistos]
    return next((inicio for inicio in range(len(nomes) - len(iguais) + 1)
                 if [_normal(nome) for nome in nomes[inicio:inicio + len(iguais)]] == iguais), None)


def por_o_modulo(d, nomes, indice, pausa, de_antes=()):
    """
    O módulo `indice` (de 0 em diante) dos nomes do curso na página Conteúdos, tocado na lista da escolha. de_antes: os nomes das aulas
    do módulo que está aberto. "" com ele aberto e as aulas dele no lugar das de antes; o porquê fixo sem ele.
    """
    if not _abrir_a_escolha(d, pausa):
        return SEM_A_ESCOLHA
    for _ in range(ROLAGENS_DA_ESCOLHA):
        xml = d.dump_hierarchy()
        caixa, vistos = lista_da_escolha(xml)
        onde = _onde_na_escolha(nomes, vistos) if vistos else None
        if onde is None:
            return SEM_O_MODULO
        ponto = vistos[indice - onde][1] if onde <= indice < onde + len(vistos) else None
        if ponto:
            if not _tocar(d, xml, ponto):
                return SEM_O_MODULO
            break
        inteiros = [onde + posicao for posicao, (_nome, centro) in enumerate(vistos) if centro]
        _rolar_a_escolha(d, pausa, caixa, para_cima=bool(inteiros) and indice < inteiros[0])
    else:
        return SEM_O_MODULO

    def outras_aulas(tela):
        return any(aula["nome"] not in de_antes for aula in linhas_dos_conteudos(tela))

    def aberto(tela):
        # O nome da escolha às vezes fica o do módulo de antes na leitura da tela, com o novo escrito nela e as aulas dele embaixo.
        escolhido = modulo_da_escolha(tela)
        return bool(escolhido) and (_normal(escolhido[0]) == _normal(nomes[indice]) or bool(de_antes) and outras_aulas(tela))
    if not _esperar(d, pausa, aberto)[0]:
        return SEM_O_MODULO
    # Quando é o nome que muda antes, as aulas valem quando não são mais as do módulo de antes.
    _esperar(d, pausa, outras_aulas, espera=ESPERA_DO_MODULO)
    pausa(cursos_robo.PASSO_DA_ESPERA)
    return ""


# O curso de muitos módulos (o 30 tem 55) leva perto de meia hora na escolha: cada módulo lido fica guardado no curso, e a leitura que parou
# no meio segue dali, por até PELA_METADE_VALE segundos, com os mesmos módulos na escolha.
PELA_METADE = "lista_pela_metade"
PELA_METADE_VALE = 12 * 60 * 60


def _modulos_ja_lidos(numero, nomes, agora=None):
    """{a posição do módulo: as aulas dele}, da leitura do curso que parou no meio; {} sem ela."""
    metade = (cursos_robo.mapa_das_aulas()["cursos"].get(str(numero)) or {}).get(PELA_METADE) or {}
    limite = cursos_robo._texto(cursos_robo._agora(agora) - timedelta(seconds=PELA_METADE_VALE))
    if metade.get("nomes") != nomes or (metade.get("lida_em") or "") < limite:
        return {}
    return {int(indice): aulas for indice, aulas in metade["modulos"].items()}


def _guardar_o_modulo_lido(numero, nomes, indice, aulas):
    momento = cursos_robo._texto(cursos_robo._agora())

    def mudar(dados):
        metade = dados.get(PELA_METADE) or {}
        modulos = metade["modulos"] if metade.get("nomes") == nomes else {}
        dados[PELA_METADE] = {"nomes": nomes, "modulos": dict(modulos, **{str(indice): aulas}), "lida_em": momento}
    cursos_robo._mudar_o_curso(numero, mudar)


def ler_a_lista_pela_escolha(d, numero, pausa):
    """
    A lista do curso em que os cartões são só imagens, com a página do produto na tela: a página Conteúdos aberta por um cartão e, módulo
    por módulo da escolha dela, as aulas de cada um, do alto ao fim, menos os que uma leitura que parou no meio já leu. O módulo sem
    nenhuma aula em VEZES_DO_MODULO leituras fica de fora, contado no registro. (a lista [{"modulo", "nome", "segundos", "tipo"}] ou [],
    o porquê fixo).
    """
    if not _abrir_os_conteudos(d, pausa):
        return [], SEM_OS_CONTEUDOS
    de_antes = [aula["nome"] for aula in linhas_dos_conteudos(d.dump_hierarchy())]
    nomes = modulos_da_escolha(d, pausa)
    if not nomes:
        return [], SEM_A_ESCOLHA
    lista, vazios, ja_lidos = [], 0, _modulos_ja_lidos(numero, nomes)
    for indice, nome in enumerate(nomes):
        if indice in ja_lidos:
            vazios += not ja_lidos[indice]
            lista += ja_lidos[indice]
            continue
        for _vez in range(VEZES_DO_MODULO):
            porque = por_o_modulo(d, nomes, indice, pausa, de_antes)
            aulas, porque = ([], porque) if porque else _ler_os_conteudos(d, pausa)
            if aulas:
                break
        if not aulas and porque != SEM_AULAS:
            return [], f"o módulo {indice + 1}: {porque}"
        vazios += not aulas
        de_antes = [aula["nome"] for aula in aulas]
        aulas = [_para_a_lista(nome, aula) for aula in aulas]
        _guardar_o_modulo_lido(numero, nomes, indice, aulas)
        lista += aulas
    registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, "lista pela escolha do módulo",
                                 f"{len(nomes)} módulo(s), {vazios} sem aula"
                                 + (f", {len(ja_lidos)} de uma leitura que parou no meio" if ja_lidos else ""), ok=bool(lista))
    return lista, "" if lista else SEM_AULAS


def _pela_escolha(d, numero, aula, pausa):
    """
    Do produto aberto (SO_OS_CARTOES) à linha da aula tocada: a página Conteúdos por um cartão, o módulo dela pela escolha e a linha.
    (True, "") com a linha tocada: quem chama espera a página dela.
    """
    nomes = list(dict.fromkeys(uma.get("modulo") for uma in cursos_robo.lista_do_curso(numero)))
    if not _abrir_os_conteudos(d, pausa):
        return False, SEM_OS_CONTEUDOS
    de_antes = [uma["nome"] for uma in linhas_dos_conteudos(d.dump_hierarchy())]
    todos = modulos_da_escolha(d, pausa)
    indice = next((posicao for posicao, nome in enumerate(todos) if _normal(nome) == _normal(aula.get("modulo"))), None)
    if indice is None or aula.get("modulo") not in nomes:
        return False, SEM_O_MODULO
    porque = por_o_modulo(d, todos, indice, pausa, de_antes)
    if porque:
        return False, porque
    return (True, "") if _tocar_na_linha_dos_conteudos(d, pausa, aula["nome"], do_alto=False) else (False, SEM_A_AULA_NA_LISTA)


def _linha_inteira(xml, caixa):
    """A linha (a caixa) está inteira na parte da página que se vê, abaixo do cabeçalho do site que fica parado no alto dela?"""
    alto, pe = _altura_util(xml)
    perfil = _no_do_perfil(xml)
    return max(alto, perfil["caixa"][3] if perfil else 0) <= caixa[1] and caixa[3] <= pe


def _a_ordem_no_site(aula, ordem, nomes):
    """
    A ordem do módulo da aula na lista do site, pelo nome do botão dele entre os já vistos ({ordem: nome}): a da lista guardada (`ordem`)
    não conta o módulo vazio, que no site também tem número (1/01/2027: o módulo 30 do curso 29 é o 31º de lá, e as 5 aulas dele não
    abriam nem para gravar). None sem o botão dele à vista ainda.
    """
    nome = _normal(aula.get("modulo") or "")
    return min((la for la, visto in nomes.items() if la >= ordem and _normal(visto) == nome), default=None)


def _tocar_na_lista(d, aula, pausa, ordem_do_modulo=None):
    """
    A aula aberta pelo toque no título dela na lista do player: a página rolada do alto até a linha inteira à vista; sem
    ela até o fim, o módulo dela aberto (o acordeão fechado) e a lista de novo. (True, "") com a página da aula.
    A linha de mesmo nome num outro módulo não é a dela: no curso 25, quatro módulos começam por uma "Bem Vinda", e o toque na 1ª à vista
    abria a errada (31/12/2026, na conferência das repetidas). O módulo é o do nome dela no site
    (_a_ordem_no_site), da ordem dele na lista guardada, ordem_do_modulo, em diante.
    """
    nomes, com_aulas, dela = {}, set(), None
    for vez in range(2):
        if not subir_ao_alto(d, pausa):
            return False, "a página do player não voltou ao alto"
        antes, passados, ultimo = None, set(), None
        for _ in range(VOLTAS_DA_LISTA):
            xml = d.dump_hierarchy()
            itens = _itens_da_tela(xml)
            nomes.update({item["ordem"]: item["nome"] for tipo, item in itens if tipo == "m"})
            if ordem_do_modulo:
                dela = _a_ordem_no_site(aula, ordem_do_modulo, nomes)
            das_aulas, ultimo = _com_o_modulo(itens, passados, ultimo)
            com_aulas.update(ordem for ordem, _item in das_aulas)
            linha = next((item for ordem, item in das_aulas
                          if _normal(item["nome"]) == _normal(aula["nome"]) and _linha_inteira(xml, item["caixa"])
                          and (ordem is None or ordem_do_modulo is None or ordem == dela)), None)
            if linha:
                if not _tocar(d, xml, linha["centro"]):
                    return False, "a linha da aula fora do lugar livre"
                achado, _xml = _esperar(d, pausa, lambda tela: aula_na_tela(tela, aula))
                return (True, "") if achado else (False, OUTRA_AULA)
            retrato = _retrato(xml)
            if retrato == antes:
                break
            antes = retrato
            _rolar(d, pausa, xml=xml)
        # O módulo que já mostrou aulas está aberto: o toque nele o fecharia.
        if vez or not dela or (dela not in com_aulas and not _abrir_o_modulo(d, pausa, dela)):
            break
    return False, SEM_A_AULA_NA_LISTA


# Onde o Próximo conteúdo é tocado, em partes da largura dele: o meio e, com outro botão por cima do meio (o balão da IA), ao lado dele.
PARTES_DO_PROXIMO = (0.5, 0.15, 0.3, 0.7, 0.85)


def _ponto_descoberto(xml, no):
    """O ponto do botão (PARTES_DO_PROXIMO) livre e sem outro botão por cima, o que vem depois dele na árvore; None sem nenhum."""
    nos = cursos_robo._nos(xml)
    por_cima = [outro["caixa"] for outro in nos[nos.index(no) + 1:] if outro["clicavel"]]
    x1, _y1, x2, _y2 = no["caixa"]
    for parte in PARTES_DO_PROXIMO:
        ponto = (round(x1 + (x2 - x1) * parte), _centro(no["caixa"])[1])
        if ponto_livre(xml, ponto) and not any(_dentro(ponto, caixa) for caixa in por_cima):
            return ponto
    return None


def _pelo_proximo(d, aula, pausa):
    """
    A aula aberta pelo Próximo conteúdo da aula de antes, na tela: a página rolada até ele inteiro à vista, e o toque fora do balão da
    IA que às vezes fica por cima dele (_ponto_descoberto). (True, "") com a página da aula; (False, o porquê) sem ela.
    """
    antes = None
    for _ in range(VOLTAS_DA_LISTA):
        xml = d.dump_hierarchy()
        proximo = next((no for no in cursos_robo._nos(xml) if no["clicavel"]
                        and PROXIMO_CONTEUDO in (no["texto"].strip(), no["descricao"].strip())), None)
        if proximo and _linha_inteira(xml, proximo["caixa"]):
            if not _tocar(d, xml, _ponto_descoberto(xml, proximo)):
                return False, "o Próximo conteúdo fora do lugar livre"
            achado, _xml = _esperar(d, pausa, lambda tela: aula_na_tela(tela, aula))
            return (True, "") if achado else (False, OUTRA_AULA)
        retrato = _retrato(xml)
        if retrato == antes:
            break
        antes = retrato
        _rolar(d, pausa, xml=xml)
    return False, "sem o Próximo conteúdo na página"


def _pelo_endereco(d, aula, pausa):
    """A aula aberta pelo endereço guardado dela, escrito na barra do Chrome (com o login, se o site pedir)."""
    for vez in range(2):
        escrito, porque, _tela = cursos_robo.escrever_o_endereco(d, aula["endereco"], pausa)
        if not escrito:
            return False, porque
        achado, xml = _esperar(d, pausa, lambda tela: aula_na_tela(tela, aula) or _na_plataforma(tela) == "login")
        if achado and aula_na_tela(xml, aula):
            return True, ""
        if vez or _na_plataforma(xml) != "login":
            return False, OUTRA_AULA if achado else SEM_O_PLAYER
        entrou, porque = _entrar(d, pausa)
        if not entrou:
            return False, porque
    return False, SEM_O_PLAYER


def _do_curso(xml, lista):
    """A página do player na tela é de uma aula deste curso?"""
    return any(aula_na_tela(xml, aula) for aula in lista)


# Até quantas aulas antes da pedida o robô anda pelo Próximo conteúdo, uma a uma, no lugar de procurá-la na lista do player. Na conferência
# das repetidas (01/01/2027, às 2h29), a que vinha depois de um documento ou de uma aula já gravada era procurada na lista inteira, de 354
# aulas, uns 5 minutos cada uma; o Próximo conteúdo leva uns 10 segundos por aula.
AULAS_PELO_PROXIMO = 6


def _de_antes(lista, indice, serve):
    """O número da aula mais perto, entre as AULAS_PELO_PROXIMO de antes da `indice`, que serve(aula); None sem nenhuma."""
    return next((antes for antes in range(indice - 1, max(0, indice - 1 - AULAS_PELO_PROXIMO), -1) if serve(lista[antes - 1])), None)


def _andar_ate_a_aula(d, numero, de, ate, pausa):
    """
    Da aula `de` da lista, já na tela, até a `ate`, uma a uma pelo Próximo conteúdo, cada uma conferida pela página dela. O endereço das que
    ficam no meio (o documento, a publicação) é guardado de passagem, para a vez delas. (True, "") com a `ate` na tela; (False, o porquê).
    """
    lista = cursos_robo.lista_do_curso(numero)
    for indice in range(de + 1, ate + 1):
        aberta, porque = _pelo_proximo(d, lista[indice - 1], pausa)
        if not aberta:
            return False, porque
        if indice < ate and not lista[indice - 1].get("endereco"):
            anotar_a_aula_aberta(numero, indice, endereco_na_barra(d.dump_hierarchy()))
    return True, ""


def ir_para_a_aula(d, numero, indice, pausa):
    """
    A aula `indice` (de 1 em diante) da lista do curso novo aberta no player, com o celular mudo (quem chama o cala):
    a que já está na tela; pelo Próximo conteúdo da aula de antes na tela; pelo endereço guardado dela; pelo Próximo
    conteúdo, uma a uma, desde uma das AULAS_PELO_PROXIMO de antes dela, a que está na tela ou a de endereço guardado; ou
    pela lista do player do curso, aberto antes pela lista de compras e o Assista quando a tela não é a de uma aula dele
    (no curso em que os cartões são só imagens, pela escolha do módulo da página Conteúdos). (True,
    "") com ela na tela e a página no alto (o vídeo à vista); (False, o porquê fixo) sem ela.
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 1 <= indice <= len(lista):
        return False, cursos_robo.FORA_DA_LISTA
    aula = lista[indice - 1]
    xml = d.dump_hierarchy()
    if em_tela_cheia(xml):
        # A tela cheia que sobrou de uma vez que caiu no meio do vídeo: sem ela, a página volta, com a lista.
        sair_da_tela_cheia(d, pausa)
        xml = d.dump_hierarchy()
    if _tirar_a_janela(d, xml):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        xml = d.dump_hierarchy()
    aberta, porque = aula_na_tela(xml, aula), ""
    na_tela = None if aberta else _de_antes(lista, indice, lambda de_antes: aula_na_tela(xml, de_antes))
    if na_tela == indice - 1:
        aberta, porque = _pelo_proximo(d, aula, pausa)
    if not aberta and aula.get("endereco"):
        aberta, porque = _pelo_endereco(d, aula, pausa)
    if not aberta and na_tela and na_tela < indice - 1:
        aberta, porque = _andar_ate_a_aula(d, numero, na_tela, indice, pausa)
    if not aberta:
        antes = _de_antes(lista, indice, lambda de_antes: de_antes.get("endereco"))
        if antes and _pelo_endereco(d, lista[antes - 1], pausa)[0]:
            aberta, porque = _andar_ate_a_aula(d, numero, antes, indice, pausa)
    if not aberta and curso(numero).get("pela_escolha"):
        porque = abrir_o_player(d, numero, pausa)
        if porque != SO_OS_CARTOES:
            return False, porque or OUTRA_AULA
        tocada, porque = _pela_escolha(d, numero, aula, pausa)
        if not tocada:
            return False, porque
        aberta, porque = bool(_esperar(d, pausa, lambda tela: aula_na_tela(tela, aula))[0]), OUTRA_AULA
    elif not aberta:
        if not _do_curso(d.dump_hierarchy(), lista):
            porque = abrir_o_player(d, numero, pausa)
            if porque:
                return False, porque
        ordem = next((ordem for ordem, nome in enumerate(dict.fromkeys(a.get("modulo") for a in lista), 1)
                      if nome == aula.get("modulo")), None)
        aberta, porque = _tocar_na_lista(d, aula, pausa, ordem)
    if not aberta:
        return False, porque
    subir_ao_alto(d, pausa)
    return True, ""


def tocar_pelo_play(d, pausa):
    """
    O vídeo da aula tocando, conferido pela sessão de mídia do Chrome: o que já toca segue sem toque; o outro, pelo play
    do player (o botão sem nome no meio do vídeo), tocado uma vez só. True com o vídeo tocando.
    """
    tocado = False
    for _ in range(cursos_robo.ESPERA_DO_PLAY // cursos_robo.PASSO_DA_ESPERA):
        midia = cursos_robo.midia_do_chrome(d)
        if midia and midia["estado"] == "tocando":
            return True
        if not tocado and not cursos_robo._tocando_ou_carregando(midia):
            xml = d.dump_hierarchy()
            if not _tocar(d, xml, botao_do_play(xml)):
                return False
            tocado = True
        pausa(cursos_robo.PASSO_DA_ESPERA)
    return False


VEZES_DA_BARRA = 3


def voltar_ao_comeco(d, pausa):
    """
    O vídeo que abriu adiantado (o site guarda onde cada aula parou) volta ao começo, pausado: o botão da barra do tempo
    arrastado até antes do começo dela (barra_do_tempo). True com a sessão de mídia do Chrome no começo e o vídeo parado.
    """
    if not cursos_robo.pausar_o_que_toca(d, pausa):
        return False
    # Sem a capa (a aula retomada), a caixa do vídeo vem da barra do tempo, que volta com os botões do player depois da
    # pausa: a tela é lida de novo até VEZES_DA_BARRA vezes.
    xml, barra = "", None
    for vez in range(VEZES_DA_BARRA):
        if vez:
            pausa(cursos_robo.PASSO_DA_ESPERA)
        xml = d.dump_hierarchy()
        barra = barra_do_tempo(xml)
        if barra:
            break
    if not barra or not ponto_livre(xml, barra[0]):
        return False
    (x, y), alvo = barra
    d.swipe_points([(x, y), (alvo, y), (alvo, y)], 0.6)
    pausa(cursos_robo.PASSO_DA_ESPERA)
    midia = cursos_robo.midia_do_chrome(d)
    return bool(midia) and midia["estado"] != "tocando" and midia["posicao"] <= cursos_robo.COMECO_DO_REINICIAR


def do_comeco_antes_do_play(d, pausa):
    """
    O vídeo que abriu adiantado volta ao começo antes do play (voltar_ao_comeco), pelo relógio do player ou, sem ele, pela
    sessão de mídia. Quando a aula de antes acaba, o site abre a seguinte e a toca sozinho ("Próximo em N segundos"): em
    27/12/2026, a aula 118 do curso 26 foi gravada a partir do segundo 7, que a conferência de depois do play deixa passar
    (cursos_robo.COMECO_TOLERADO). True com o vídeo parado no começo.
    Pedido do Rafael: DECISOES.md, Trabalho com o Claude.
    """
    cursos_robo.pausar_o_que_toca(d, pausa)
    posicao = posicao_no_player(d.dump_hierarchy())
    if posicao is None:
        posicao = (cursos_robo.midia_do_chrome(d) or {}).get("posicao") or 0
    return posicao <= cursos_robo.COMECO_DO_REINICIAR or voltar_ao_comeco(d, pausa)


# --- O vídeo deitado em tela cheia (P336 1) ---
# Mapa de 19/12/2026: o toque no botão da tela cheia, com o vídeo pausado no começo, deita a tela sozinho (o Chrome gira
# para o vídeo deitado), sem a barra do Chrome, e a tecla voltar sai dela, de volta à página da aula, em pé. A tela
# cheia entra antes de o gravador ligar (cada gravação tem um tamanho só), e o play é tocado já nela. O vídeo em pé (o
# do canal de vídeos) já ocupa a tela em pé e fica como está. Sem a tela cheia, a aula grava em pé, e o registro diz
# por quê.
VIDEO_EM_PE = "o vídeo é em pé e ocupa a tela em pé"


def entrar_na_tela_cheia(d, pausa):
    """
    Com o vídeo pausado na página em pé: o botão da tela cheia tocado e a tela deitada. "" com a tela cheia conferida;
    o porquê fixo sem ela, com a tela de volta em pé quando algo foi tocado.
    """
    cursos_robo.pausar_o_que_toca(d, pausa)
    xml = d.dump_hierarchy()
    if not video_deitado(caixa_do_video(xml)):
        return VIDEO_EM_PE
    ponto = botao_da_tela_cheia(xml)
    if not ponto:
        return cursos_robo.SEM_O_BOTAO_DA_TELA_CHEIA
    if not _tocar(d, xml, ponto):
        return cursos_robo.BOTAO_FORA_DO_LUGAR
    pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
    cursos_robo._saida(d, cursos_robo.DEITAR_A_TELA)
    for _ in range(cursos_robo.VEZES_DA_TELA_CHEIA):
        pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
        if em_tela_cheia(d.dump_hierarchy()):
            return ""
    sair_da_tela_cheia(d, pausa)
    return "o player não ficou em tela cheia"


def sair_da_tela_cheia(d, pausa):
    """
    O vídeo pausado, fora da tela cheia (a tecla voltar, só com a tela cheia conferida: fora dela, a tecla sairia da
    página da aula) e a tela de volta em pé (P301 2). True com a barra do Chrome de volta e a tela em pé; o que não
    voltou vai ao registro.
    """
    import celular_robo   # aqui dentro: o celular_robo traz o adb, que o explorar já carrega
    cursos_robo.pausar_o_que_toca(d, pausa)
    tela = d.dump_hierarchy()
    # Sem a capa (a aula retomada) e com os botões do player escondidos, a tela cheia é conferida pelo Chrome deitado.
    if em_tela_cheia(tela) or tela_cheia_deitada(tela):
        d.press("back")
        pausa(cursos_robo.ESPERA_DA_TELA_CHEIA)
    cursos_robo._saida(d, cursos_robo.TRAVAR_EM_PE)
    celular_robo.deixar_a_tela_em_pe(d)
    pausa(cursos_robo.ESPERA_DA_TELA_EM_PE)
    cheia, deitada = em_tela_cheia(d.dump_hierarchy()), cursos_robo.rotacao_da_tela(d) in cursos_robo.TELA_DEITADA
    if cheia or deitada:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_TELA, cursos_robo.TELA_CHEIA_SEM_SAIR,
                                     "o player continuou em tela cheia" if cheia else "a tela continuou deitada",
                                     ok=False)
    return not (cheia or deitada)


# O player que, ao abrir a página, ainda não mostrava o tempo do vídeo: em 27/12/2026, a aula 12 do curso 31 ficou só com a duração da
# lista do site, 1 segundo, e a gravação parou aos 10 min de 2 h e 2 min. Com o vídeo aberto e parado, o tempo já está na tela.
VEZES_DA_DURACAO, ESPERA_DA_DURACAO = 3, 2


def _duracao_lida_de_novo(d, numero, indice, pausa):
    """A duração exata do vídeo já aberto, antes do play, para a aula que abriu sem ela, guardada na lista; None sem ela."""
    for vez in range(VEZES_DA_DURACAO):
        if vez:
            pausa(ESPERA_DA_DURACAO)
        exata = duracao_no_player(d.dump_hierarchy())
        if exata:
            anotar_a_aula_aberta(numero, indice, segundos=exata)
            return exata
    return None


def gravar_a_aula_da_vez(d, numero, indice, destino, pausa=None, vigiar=None, **outros):
    """
    A aula `indice` do curso novo gravada do começo ao fim, como as do curso de antes (cursos_robo.gravar_a_aula): aberta
    antes, com o celular mudo e o gravador desligado (o vídeo da plataforma não começa sozinho: mapa de 19/12/2026),
    com o endereço dela e a duração exata do player guardados na lista; o vídeo conferido pela página (aula_na_tela),
    tocado pelo play e, aberto adiantado, voltado ao começo pela barra do tempo. Na tela cheia do vídeo retomado de
    onde parou, sem a capa, a aula é conferida pela duração exata antes do play e, depois dele, com os botões do player
    escondidos e nada na tela que diga a aula (nada_diz_a_aula), vale a conferência de antes. A publicação vai por
    guardar_a_publicacao e o documento por guardar_o_documento (o noite() os manda para lá), e o conteúdo de outro tipo
    para a vez, até o caminho dele existir (CONTEUDO_SEM_CAMINHO). vigiar() diz o porquê de parar a leitura dos links da
    página. Devolve (aberta, inteira, motivo fixo), como gravar_a_aula; outros vai a ela (madrugada, maximo).
    """
    import time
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
    xml = d.dump_hierarchy()
    exata = duracao_no_player(xml)
    anotar_a_aula_aberta(numero, indice, endereco_na_barra(xml), exata)
    aula = cursos_robo.lista_do_curso(numero)[indice - 1]
    if not _texto_do_video_antes_do_play(d, numero, indice, aula, pausa, vigiar):
        return False, False, SAIU_NA_LEITURA_DO_TEXTO
    do_comeco_antes_do_play(d, pausa)
    deitada = False
    if cursos_robo.VIDEO_DEITADO:
        porque = entrar_na_tela_cheia(d, pausa)
        deitada = not porque
        if porque != VIDEO_EM_PE:
            cursos_robo._anotar_a_tela_cheia(deitada, porque)
    exata = exata or _duracao_lida_de_novo(d, numero, indice, pausa)
    conferida = []

    def na_aula(celular, depois_do_play=False):
        # Depois do play, na tela cheia em que nada diz a aula (a retomada, sem a capa, com os botões do player
        # escondidos pelo vídeo tocando), vale a conferência de antes do play, na mesma tela cheia: nada navega no meio.
        tela = celular.dump_hierarchy()
        if aula_na_tela(tela, aula):
            conferida.append(True)
            return True
        return depois_do_play and bool(conferida) and nada_diz_a_aula(tela)
    try:
        return cursos_robo.gravar_a_aula(
            d, getattr(d, "serial", ""), destino,
            lambda celular: (cursos_robo.COM_VIDEO, "") if na_aula(celular) else (None, OUTRA_AULA),
            lambda celular: tocar_pelo_play(celular, pausa), pausa=pausa, duracao=exata or aula.get("segundos"),
            na_aula_certa=lambda celular: na_aula(celular, depois_do_play=True),
            reiniciar=lambda celular: voltar_ao_comeco(celular, pausa), caixa_do_video=caixa_do_video, **outros)
    finally:
        if deitada:
            # A tela de volta em pé antes de tudo o que vem depois do vídeo (a aula seguinte, a Shopee).
            sair_da_tela_cheia(d, pausa)


# --- Os passos curso:nova:... do explorar (o preparo de dia e o teste, com o celular mudo) ---
GRAVACAO_DO_TESTE = cursos_robo.GRAVACAO_DO_TESTE


def resumo(mapa=None):
    """Os cursos novos em números: o produto escolhido (pela marca), as aulas da lista, as gravadas e as vistas."""
    mapa = mapa or cursos_robo.mapa_das_aulas()
    partes = [f"{len(produtos_guardados())} produto(s) na lista de compras lida"]
    for numero in ORDEM:
        nome = produto_do_curso(numero, mapa)
        lista = cursos_robo.lista_do_curso(numero, mapa)
        if not nome:
            partes.append(f"curso {numero}: sem o produto escolhido")
            continue
        if not lista:
            partes.append(f"curso {numero} (marca {marca(nome)}): sem a lista das aulas")
            continue
        gravadas = sum(1 for aula in lista if aula.get("gravada_em") and not aula.get("vista_em"))
        vistas = sum(1 for aula in lista if aula.get("vista_em"))
        fora = sum(1 for aula in lista if aula.get(FORA))
        partes.append(f"curso {numero} (marca {marca(nome)}): {vistas} de {len(lista)} vista(s), {gravadas} "
                      f"esperando a conferência"
                      + (f", {fora} de fora ({repetidas_em_numeros(numero, mapa)[0]} igual(is) no segundo)" if fora else ""))
    return "; ".join(partes)


def _produtos_no_explorar(d, pausa):
    """O passo curso:nova:produtos: a lista de compras lida inteira e guardada (o log diz quantos e as marcas)."""
    porque = abrir_as_compras(d, pausa)
    if porque:
        cursos_robo.guardar_o_caso(d, porque, "plataforma nova", passo="abrir a lista de compras")
        return False, f"a lista de compras não abriu ({porque})"
    nomes = ler_os_produtos(d, pausa)
    if not nomes:
        return False, "nenhum produto na lista de compras"
    guardar_os_produtos(nomes)
    return True, (f"{len(nomes)} produto(s) guardado(s): "
                  + ", ".join(f"{posicao} {marca(nome)}" for posicao, nome in enumerate(nomes, 1)))


def preparar_a_lista(d, numero, pausa):
    """
    A lista das aulas do curso novo lida do player e guardada, pela vez (quando ela chega ao curso) ou pelo explorar: o
    player aberto pela lista de compras e o Assista, o que tocar pausado, e a lista só inteira (a que não bate com os
    conteúdos dos módulos não é guardada). (True, a lista em números) ou (False, o porquê fixo).
    """
    porque = abrir_o_player(d, numero, pausa)
    pela_escolha = porque == SO_OS_CARTOES and _ate_os_cartoes(d, pausa)
    if pela_escolha:
        lista, porque = ler_a_lista_pela_escolha(d, numero, pausa)
    elif porque == SO_OS_CARTOES:
        lista, porque = ler_a_lista_dos_cartoes(d, numero, pausa)
    elif porque:
        return False, f"o player do curso {numero} não abriu ({porque})"
    else:
        cursos_robo.pausar_o_que_toca(d, pausa)
        lista, porque = ler_a_lista(d, pausa)
        cursos_robo.pausar_o_que_toca(d, pausa)
    if porque or not lista:
        if lista:
            # A lista lida que não bateu fica à parte, para o Claude ver os nomes de cada módulo (o mapa.json do pacote).
            guardar_a_lista_sem_bater(numero, lista)
        return False, f"a lista do curso {numero} não foi lida ({porque})"
    fora = guardar_a_lista(numero, lista, pela_escolha=pela_escolha)
    return True, descrever_a_lista(numero, lista, fora)


def _lista_no_explorar(d, numero, pausa):
    """
    O passo curso:nova:lista:N: o player do curso N aberto (a lista de compras, o produto e o Assista), o que tocar
    pausado, e a lista lida do player e guardada, só inteira (a que não bate fica à parte, para o Claude conferir).
    """
    import casos_robo
    d = casos_robo.com_historico(d)
    ok, texto = preparar_a_lista(d, numero, pausa)
    if not ok:
        cursos_robo.guardar_o_caso(d, texto, "lista não lida", passo="ler a lista da plataforma nova")
    return ok, texto


def _abrir_no_explorar(d, numero, indice, pausa):
    """
    O passo curso:nova:abrir:N:K: a aula K do curso N aberta como a vez abre (ir_para_a_aula), o que tocar pausado, e
    a tela guardada para o Claude (casos). O log diz o que a página mostra, em palavras fixas e números.
    """
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    cursos_robo.pausar_o_que_toca(d, pausa)
    cursos_robo.guardar_o_caso(d, "aula aberta" if aberta else porque, "plataforma nova", passo="abrir a aula")
    if not aberta:
        return False, f"a aula {indice} do curso {numero} não abriu ({porque})"
    xml = d.dump_hierarchy()
    exata = duracao_no_player(xml)
    anotar_a_aula_aberta(numero, indice, endereco_na_barra(xml), exata)
    caixa = caixa_do_video(xml)
    return True, (f"aula {indice} do curso {numero} aberta: "
                  f"{'o vídeo deitado' if video_deitado(caixa) else 'o vídeo em pé' if caixa else 'sem o vídeo'}, "
                  f"{'o play à vista' if botao_do_play(xml) else 'sem o play à vista'}, "
                  f"{'a tela cheia à vista' if botao_da_tela_cheia(xml) else 'sem a tela cheia à vista'}, "
                  f"duração {exata if exata is not None else '?'} s; "
                  f"{cursos_robo.descrever_a_midia(cursos_robo.midia_do_chrome(d))}")


def _gravar_no_explorar(d, numero, indice, pausa):
    """
    O passo curso:nova:gravar:N:K, o teste de dia: a aula K do curso N gravada como a vez grava, no máximo
    GRAVACAO_DO_TESTE s, e guardada como a aula 0 do curso 0 (vai ao Claude pelo cursos_robo.yml exportar). O som vai
    só ao servidor, e o celular fica mudo antes e depois. O log diz só números e palavras fixas.
    """
    import os
    if cursos_robo._madrugada_agora():
        return False, "de madrugada, quem grava as aulas é a vez"
    os.makedirs(cursos_robo.PASTA_DAS_GRAVACOES, exist_ok=True)
    destino = os.path.join(cursos_robo.PASTA_DAS_GRAVACOES, f"{cursos_robo._agora():%Y%m%d-%H%M%S}.mkv")
    aberta, inteira, fim = gravar_a_aula_da_vez(d, numero, indice, destino, pausa, madrugada=lambda: True,
                                                maximo=GRAVACAO_DO_TESTE)
    cursos_robo.calar_o_celular(d)
    tocou = aberta and fim not in cursos_robo.PARADAS_DA_AULA + (cursos_robo.NAO_TOCOU, OUTRA_AULA,
                                                                  CONTEUDO_SEM_CAMINHO)
    if not tocou or not os.path.exists(destino) or not os.path.getsize(destino):
        cursos_robo.apagar_a_gravacao(destino)
        if fim not in cursos_robo.PARADAS_DA_AULA:
            cursos_robo.guardar_o_caso(d, fim, "teste da gravação", passo="gravar a aula da plataforma nova")
        return False, f"a gravação parou ({fim}) e saiu sem ser lida"
    _pasta, info = cursos_robo.guardar_a_aula(destino, 0, 0, fim)
    return not info.get("problema"), (
        f"aula {indice} do curso {numero} gravada {'inteira' if inteira else 'pela metade'} ({fim}): "
        f"{info.get('segundos')} s, som {info.get('som')} LUFS, {info.get('palavras')} palavra(s), "
        f"{info.get('fotos')} foto(s) da tela em {info.get('folhas')} folha(s), "
        f"{'recortadas no vídeo da aula' if info.get('recortada') else 'na tela inteira'}, "
        f"{'o vídeo deitado em tela cheia' if info.get('deitada') else 'o vídeo em pé'}, "
        f"{info.get('problema') or 'sem problema'}; para ler: cursos_robo.yml exportar")


def _tocar_na_linha_dos_conteudos(d, pausa, nome, do_alto=True):
    """Na página Conteúdos, a linha da aula (o nome) tocada inteira à vista, rolando do alto (ou de onde está); True se tocou."""
    if do_alto and not subir_ao_alto(d, pausa):
        return False
    for _ in range(VOLTAS_DA_LISTA):
        xml = d.dump_hierarchy()
        linha = next((aula for aula in linhas_dos_conteudos(xml)
                      if _normal(aula["nome"]) == _normal(nome) and _linha_inteira(xml, aula["caixa"])), None)
        if linha:
            return _tocar(d, xml, linha["centro"])
        _rolar(d, pausa, xml=xml)
    return False


# Depois do toque na linha da aula sem caminho, a tela que ela abriu é guardada passado este tanto, em segundos.
ESPERA_DEPOIS_DO_TOQUE = 10


def _tocar_pelos_cartoes(d, numero, aula, pausa):
    """No produto sem o Assista, a linha da aula tocada: pela escolha do módulo ou, nos e-books, pelo cartão dele. True se tocou."""
    if curso(numero).get("pela_escolha"):
        return _pela_escolha(d, numero, aula, pausa)[0]
    return _abrir_o_cartao(d, pausa, aula["modulo"]) and _tocar_na_linha_dos_conteudos(d, pausa, aula["nome"])


def _ver_no_explorar(d, numero, indice, pausa):
    """
    O passo curso:nova:ver:N:K, para o Claude mapear a aula ainda sem o caminho da gravação (assim foi mapeado o e-book):
    a aula K do curso N tocada na lista dela, na página Conteúdos do cartão do módulo, com o celular mudo, e a tela de
    depois guardada nos casos. Nada mais é tocado. No produto com o Assista, é o curso:nova:abrir.
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 0 < indice <= len(lista):
        return False, f"o curso {numero} não tem a aula {indice} na lista"
    porque = abrir_o_player(d, numero, pausa)
    if not porque:
        return _abrir_no_explorar(d, numero, indice, pausa)
    if porque != SO_OS_CARTOES:
        return False, f"o produto do curso {numero} não abriu ({porque})"
    aula = lista[indice - 1]
    tocada = _tocar_pelos_cartoes(d, numero, aula, pausa)
    if tocada:
        pausa(ESPERA_DEPOIS_DO_TOQUE)
    cursos_robo.pausar_o_que_toca(d, pausa)
    cursos_robo.guardar_o_caso(d, "aula tocada" if tocada else "a linha da aula não foi tocada", "plataforma nova",
                               passo="ver a aula")
    if not tocada:
        return False, f"a aula {indice} do curso {numero} não foi tocada na página Conteúdos"
    return True, f"aula {indice} do curso {numero} tocada; a tela de depois nos casos"


def _pagina_no_explorar(d, numero, indice, pausa):
    """
    O passo curso:nova:pagina:N:K: só a página da videoaula K do curso N, sem gravar o vídeo de novo: o texto, o que cada link
    abre e os comentários com as respostas, no pacote das aulas. É como a aula já vista ganha o que o robô aprendeu a ler depois
    dela (a regra do Rafael de 25/12/2026, às 17h09: ver tudo de cada aula).
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 0 < indice <= len(lista):
        return False, f"o curso {numero} não tem a aula {indice} na lista"
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    cursos_robo.pausar_o_que_toca(d, pausa)
    if not aberta:
        return False, f"a aula {indice} do curso {numero} não abriu ({porque})"
    _pasta, info = guardar_o_texto_do_video(d, numero, indice, lista[indice - 1].get("nome"), pausa, guardar_sempre=True)
    return True, (f"página da aula {indice} do curso {numero} guardada: {info['linhas']} linha(s), {info['links']} link(s), "
                  f"{info['links_abertos']} aberto(s), {anexos_em_palavras(info)}{info['comentarios']} de "
                  f"{info['comentarios_na_conta']} comentário(s), "
                  f"até {info['parou']}; para ler: cursos_robo.yml exportar")


def _conferir_no_explorar(d, numero, indice, pausa):
    """
    O passo curso:nova:conferir:N:K: a aula K do curso N conferida como a vez confere as repetidas (conferir_a_repetida), para o Claude ver
    o caminho num vídeo só. O log diz só números.
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 0 < indice <= len(lista):
        return False, f"o curso {numero} não tem a aula {indice} na lista"
    resultado, porque = conferir_a_repetida(d, numero, indice, pausa)
    if not resultado:
        return False, f"a aula {indice} do curso {numero} não foi conferida ({porque})"
    aula = cursos_robo.lista_do_curso(numero)[indice - 1]
    iguais, faltam = repetidas_em_numeros(numero)
    return True, (f"aula {indice} do curso {numero}: {aula['segundos']} s no player, {resultado} da aula já vista, "
                  f"{aula.get('comentarios', '?')} comentário(s); {iguais} conferida(s) no curso, faltam {faltam}")


AJUDA_DOS_PASSOS = ("curso:nova diz os cursos novos em números; curso:nova:produtos lê a lista de compras; "
                    "curso:nova:escolher:N:P põe no curso N o produto P da lista; curso:nova:lista:N lê a lista das "
                    "aulas do curso N; curso:nova:abrir:N:K abre a aula K; curso:nova:gravar:N:K grava de dia a aula K; "
                    "curso:nova:ver:N:K toca a aula K sem caminho e guarda a tela; curso:nova:pagina:N:K lê só a página "
                    "da aula K, sem o vídeo; curso:nova:conferir:N:K compara no segundo a aula K, repetida de outro curso")


def passo_no_explorar(d, partes, pausa):
    """O passo curso:nova:... do explorar (cursos_robo.curso_no_explorar), já com o Chrome da frente em pé."""
    if not partes:
        return True, resumo()
    acao, numeros = partes[0], partes[1:]
    if not all(parte.isdigit() for parte in numeros):
        return False, AJUDA_DOS_PASSOS
    numeros = [int(parte) for parte in numeros]
    if acao == "produtos" and not numeros:
        return _produtos_no_explorar(d, pausa)
    if numeros and numeros[0] not in ORDEM:
        return False, f"o curso novo vai de {ORDEM[0]} a {ORDEM[-1]}"
    if acao == "escolher" and len(numeros) == 2:
        return escolher_o_produto(numeros[0], numeros[1])
    if acao == "lista" and len(numeros) == 1:
        return _lista_no_explorar(d, numeros[0], pausa)
    if acao == "abrir" and len(numeros) == 2:
        return _abrir_no_explorar(d, numeros[0], numeros[1], pausa)
    if acao == "gravar" and len(numeros) == 2:
        return _gravar_no_explorar(d, numeros[0], numeros[1], pausa)
    if acao == "ver" and len(numeros) == 2:
        return _ver_no_explorar(d, numeros[0], numeros[1], pausa)
    if acao == "pagina" and len(numeros) == 2:
        return _pagina_no_explorar(d, numeros[0], numeros[1], pausa)
    if acao == "conferir" and len(numeros) == 2:
        return _conferir_no_explorar(d, numeros[0], numeros[1], pausa)
    return False, AJUDA_DOS_PASSOS


# --- A publicação (o conteúdo de texto), guardada como as aulas sem vídeo de antes ---
# Mapa de 19/12/2026: a publicação do canal de vídeos tem o título, o "Publicado em", o Concluir e os botões da IA da
# plataforma e, embaixo, o texto, com os links (um deles, o convite de um canal do Telegram). Ela é guardada como as
# aulas sem vídeo (cursos_robo.guardar_a_aula_sem_video): as telas da página, do alto até a lista dos módulos, o texto
# na ordem e o aula.json só de números. Os links ficam só anotados no texto: o convite de grupo nunca é aberto (as
# regras dos sites dos cursos), e a leitura das páginas dos outros links da plataforma nova ainda não foi feita.
TELAS_DA_PUBLICACAO = 40
SEM_O_TEXTO = "a página da publicação não mostrou texto"
LINK = re.compile(r"https?://\S+")
# Os links do texto da aula, também os que só têm nome ("... CLIQUE AQUI"), que levam ao que ela pede: o livro, a planilha,
# o site. A leitura só via o endereço escrito por extenso, e nenhum era aberto. Pedido do Rafael, vendo no celular a aula que
# manda ler um livro (25/12/2026, às 16h13): "ela pede pra ler o livro , eu acredito q ela disponibilizou, pode ler o livro"
# (DECISOES.md, Trabalho com o Claude). Cada um é aberto como na plataforma de antes, só para ver (cursos_robo.abrir_o_link),
# antes do play. Nunca são abertos os que pedem algo à conta dele (cursos_robo.NUNCA_ABERTOS: o convite de grupo, a conversa
# do WhatsApp, o formulário e o cadastro de afiliado) nem outra aula da própria plataforma.
OUTRA_AULA_DO_SITE = " (outra aula da plataforma: não aberta)"
CLASSES_SEM_TEXTO = ("Button", "ToggleButton", "Image", "EditText")


def _nos_da_pagina(xml):
    """Os nós da página (o WebView), sem a barra do Chrome nem a do Android."""
    pagina = next((no["caixa"] for no in cursos_robo._nos(xml) if no["classe"] == "WebView"), None)
    if not pagina:
        return []
    return [no for no in cursos_robo._nos(xml) if _dentro(_centro(no["caixa"]), pagina)]


# Os comentários dos alunos, depois do Próximo conteúdo: a conta ("4 comentários"), a ordem, o campo para escrever (nunca
# tocado) e cada um com o Responder (nunca tocado) e, quando há, o "1 resposta", que abre as respostas embaixo dele e continua
# com o mesmo rótulo; o "Ver mais", logo antes da lista dos módulos, traz os seguintes e some no fim. Mapa de 25/12/2026, às
# 17h12, na aula 2 do curso 26: a conta dizia 4, e a leitura só via o 1º. Regra do Rafael, no mesmo dia: "vendo os comentários os
# links, vendo tudo q tem direito" (DECISOES.md, Trabalho com o Claude). Só para ler, e sem os nomes.
CONTA_DOS_COMENTARIOS = re.compile(r"(?P<total>\d+) comentários?")
SEM_COMENTARIOS = "Nenhum comentário"
ROTULO_DAS_RESPOSTAS = re.compile(r"\d+ respostas?")
VER_MAIS_COMENTARIOS = "Ver mais"
QUANDO_COMENTOU = re.compile(r"há (?:um|uma|\d+|poucos|alguns) .+|agora(?: mesmo)?", re.I)
DE_UM_COMENTARIO, DE_UMA_RESPOSTA = "Comentário,", "Resposta,"
FIXO_DOS_COMENTARIOS = re.compile(r"Mais (?:recentes|antigos|relevantes)|\d+/\d+ caracteres|Nenhum comentário|\w")
RECUO_DA_RESPOSTA = 250             # px: a resposta começa mais à direita que o comentário (273 contra 42 e 175)
LUGAR_DAS_RESPOSTAS = 260           # px embaixo do botão, para ver se elas já estão abertas
TOQUES_NOS_COMENTARIOS, TOQUES_SEM_EFEITO = 60, 2
ESPERA_DOS_COMENTARIOS = 3          # s


def _nomes_dos_comentarios(nos):
    """
    {posição do nó: o que vai no lugar dele} na linha de cima de cada comentário: o nome e a letra do retrato saem (""), e o
    "há um mês" diz se é um comentário ou uma resposta.
    """
    trocas = {}
    for i, no in enumerate(nos):
        quando = no["texto"].strip()
        if no["classe"] != "TextView" or not QUANDO_COMENTOU.fullmatch(quando):
            continue
        nomes = [(outro["caixa"][2], j) for j, outro in enumerate(nos) if outro["classe"] == "TextView" and outro["texto"].strip()
                 and abs(_meio_y(outro) - _meio_y(no)) <= 15 and outro["caixa"][2] <= no["caixa"][0] + 5]
        if not nomes:
            continue
        nome = max(nomes)[1]
        trocas[nome] = ""
        trocas[i] = f"{DE_UMA_RESPOSTA if nos[nome]['caixa'][0] >= RECUO_DA_RESPOSTA else DE_UM_COMENTARIO} {quando}"
        for j, outro in enumerate(nos):
            if (len(outro["texto"].strip()) == 1 and outro["caixa"][2] <= nos[nome]["caixa"][0]
                    and abs(_meio_y(outro) - _meio_y(no)) <= 80):
                trocas[j] = ""
    return trocas


def botao_dos_comentarios(xml):
    """
    O centro do botão seguinte dos comentários à vista: as respostas ainda fechadas, de cima para baixo, e, sem nenhuma, o Ver
    mais. None sem eles. As respostas estão abertas quando o que vem logo embaixo do botão começa recuado; o botão perto do pé
    da tela, sem lugar para ver isso, espera a página rolar.
    """
    nos = _nos_da_pagina(xml)
    pe = max((no["caixa"][3] for no in nos), default=0)
    fim = min((m["caixa"][1] for m in modulos_na_tela(xml)), default=pe)
    botoes = [no for no in nos if no["classe"] == "Button" and no["caixa"][3] <= fim]
    for botao in botoes:
        _x1, _y1, _x2, y2 = botao["caixa"]
        if not ROTULO_DAS_RESPOSTAS.fullmatch(botao["texto"].strip()) or fim == pe and y2 + LUGAR_DAS_RESPOSTAS > pe:
            continue
        embaixo = [no["caixa"] for no in nos if no["classe"] in ("TextView", "Image") and y2 <= no["caixa"][1] < fim]
        alto = min((caixa[1] for caixa in embaixo), default=pe)
        abertas = (alto <= y2 + LUGAR_DAS_RESPOSTAS
                   and min(caixa[0] for caixa in embaixo if caixa[1] <= alto + 80) >= RECUO_DA_RESPOSTA)
        if not abertas:
            return _centro(botao["caixa"])
    return next((_centro(no["caixa"]) for no in botoes if no["texto"].strip() == VER_MAIS_COMENTARIOS), None)


def comentarios_a_vista(xml):
    """Quantos comentários a página diz ter, quando a conta deles está na tela (0 no "Nenhum comentário"); None sem ela à vista."""
    for no in _nos_da_pagina(xml):
        texto = " ".join(no["texto"].split())
        conta = CONTA_DOS_COMENTARIOS.fullmatch(texto)
        if conta or texto == SEM_COMENTARIOS:
            return int(conta["total"]) if conta else 0
    return None


def comentarios_lidos(textos):
    """{"comentarios": quantos lidos, com as respostas, "comentarios_na_conta": o que a página diz que há} nas linhas da página."""
    conta = next((achado for achado in map(CONTA_DOS_COMENTARIOS.fullmatch, textos) if achado), None)
    return {"comentarios": sum(1 for linha in textos if linha.startswith((DE_UM_COMENTARIO, DE_UMA_RESPOSTA))),
            "comentarios_na_conta": int(conta["total"]) if conta else 0}


def textos_da_publicacao(xml):
    """
    Os textos da publicação na tela, na ordem da página, até a lista dos módulos: sem os botões (o Concluir, a IA da
    plataforma, a bolha da conversa), sem os nomes de quem comentou e sem a mesma linha duas vezes seguidas (o texto e a
    descrição do link).
    """
    nos = _nos_da_pagina(xml)
    fim = min((m["caixa"][1] for m in modulos_na_tela(xml)), default=None)
    textos, trocas = [], _nomes_dos_comentarios(nos)
    for i, no in enumerate(nos):
        if no["classe"] in CLASSES_SEM_TEXTO or toque_proibido(no) or (fim is not None and no["caixa"][1] >= fim):
            continue
        for valor in (trocas.get(i, no["texto"]), "" if i in trocas else no["descricao"]):
            valor = " ".join(valor.split())
            if valor and (not textos or textos[-1] != valor):
                textos.append(valor)
    return textos


def links_da_publicacao(xml):
    """Os endereços que a publicação mostra (o texto ou a descrição do link), na ordem."""
    links = []
    for no in _nos_da_pagina(xml):
        for valor in (no["texto"], no["descricao"]):
            for achado in LINK.findall(valor or ""):
                if achado not in links:
                    links.append(achado)
    return links


def links_com_nome(xml):
    """
    Os links do texto da aula à vista e livres para o dedo, [(texto, o ponto onde o dedo o segura)], na ordem da página: o nó
    clicável com a descrição, como na plataforma de antes, abaixo do cabeçalho e até a lista dos módulos. Ficam de fora o caminho
    no alto da página, o Anterior e o Próximo, o que tem o endereço por extenso (links_da_publicacao) e o cortado no pé da tela.
    """
    nos = _nos_da_pagina(xml)
    perfil = _no_do_perfil(xml)
    comeco = perfil["caixa"][3] if perfil else 0
    fim = min((m["caixa"][1] for m in modulos_na_tela(xml)), default=max((no["caixa"][3] for no in nos), default=0))
    links = []
    for no in nos:
        texto = " ".join(no["descricao"].split())
        if not cursos_robo._e_link(no) or LINK.search(texto) or FIXO_DA_PAGINA.fullmatch(texto):
            continue
        livre = next((ponto for ponto in cursos_robo.pontos_do_link(no["caixa"])
                      if comeco < ponto[1] < fim - FOLGA_DA_BORDA and ponto_livre(xml, ponto)), None)
        if livre:
            links.append((texto, livre))
    return links


def aula_na_frente(xml):
    """
    Uma aula da plataforma na frente, em qualquer altura da página: o player, o Próximo conteúdo, a lista dos módulos ou o
    endereço de uma aula na barra do Chrome (para onde o robô volta depois de cada link).
    """
    return bool(pagina_do_player(xml) or modulos_na_tela(xml) or botao_com_texto(xml, PROXIMO_CONTEUDO)
                or endereco_na_barra(xml))


def porque_nao_abrir(endereco):
    """O porquê de o link ficar só anotado (cursos_robo.NUNCA_ABERTOS, a outra aula do site), ou ""."""
    if CAMINHO_DA_AULA.fullmatch(cursos_robo._sem_o_https(endereco or "")):
        return OUTRA_AULA_DO_SITE
    porque = cursos_robo.nunca_aberto(endereco)
    return f" ({porque})" if porque else ""


def _abrir_os_links_da_aula(d, pasta, links, pausa, vigiar, numero, indice, momento, na_aula=aula_na_frente):
    """
    Cada link da aula aberto, só para ver (cursos_robo._abrir_os_links), com o que cada um deu no links.json e a memória dos
    já lidos; os que nunca se abrem ficam de fora. na_aula(tela): a página da aula na frente, para onde o robô volta depois de cada
    um (a dos outros sites vem do cursos_guardados). (os abertos, o porquê de parar no meio ou "").
    """
    import json
    import os
    a_abrir = [(texto, endereco) for texto, endereco in links if not porque_nao_abrir(endereco)]
    abertos, porque = cursos_robo._abrir_os_links(d, pasta, a_abrir, pausa, vigiar or (lambda: ""), memoria=True,
                                                  e_a_aula=na_aula)
    if abertos:
        with open(os.path.join(pasta, "links.json"), "w", encoding="utf-8") as saida:
            json.dump(abertos, saida, ensure_ascii=False, indent=1)
        cursos_robo.guardar_os_links_lidos(pasta, numero, indice, momento)
    return abertos, porque


def _numeros_dos_links(links, abertos):
    """Os links da aula em números, para o aula.json e o registro."""
    return {"links": len(links),
            "links_abertos": sum(1 for item in abertos if item.get("telas") or (item.get("documento") or {}).get("nome")),
            "links_ja_lidos": sum(1 for item in abertos if item.get("ja_lido")),
            "links_sem_endereco": sum(1 for _texto, endereco in links if not endereco)}


# --- Os anexos da aula ---
# Mapa de 25/12/2026, na aula 34 do curso 26: embaixo dos botões da IA da plataforma, o título "Anexos" e um cartão por arquivo, com o
# nome, o tamanho e o Baixar, que a leitura da tela dá só como um texto. O arquivo vem inteiro à pasta da aula (documento_N), como o
# e-book, e os links de dentro dele são abertos como os da página (a regra do Rafael: ver tudo de cada aula). O ZIP também vem (a aula
# 82 traz o material dela num), e só o Claude o abre, na máquina dele; os outros dois cursos guardados têm a própria lista, sem ele
# (cursos_guardados.anexos_na_tela). O de outro tipo fica só anotado no texto.txt.
ROTULO_DO_BAIXAR = "Baixar"
ARQUIVO_ANEXO = re.compile(r".+\.[a-z][a-z0-9]{1,4}", re.I)
ANEXO_QUE_VEM = re.compile(r".+\.(?:pdf|docx?|xlsx?|pptx?|txt|csv|png|jpe?g|webp|zip)", re.I)
TAMANHO_DO_ANEXO = re.compile(r"[\d.,]+\s*[KMG]?B", re.I)
ALTURA_DO_CARTAO = 500              # px: em volta do Baixar, o nó mais alto que isso já não é o cartão de um arquivo
SO_ANOTADO = "só anotado (este tipo de arquivo não vem)"
BAIXAR_NAO_TOCADO = "o Baixar não foi tocado"


def anexos_na_tela(xml):
    """
    Os anexos à vista, [(o nome do arquivo, ele vem à pasta da aula?, o centro do Baixar, "nome (tamanho)")]: o cartão de cada um é o menor
    nó em volta do Baixar que tem o nome de um arquivo. O cartão cortado no pé da tela vem sem o tamanho.
    """
    nos, achados = _nos_da_pagina(xml), []
    for baixar in nos:
        if " ".join(baixar["texto"].split()) != ROTULO_DO_BAIXAR:
            continue
        ponto = _centro(baixar["caixa"])
        cartoes = [no["caixa"] for no in nos if _dentro(ponto, no["caixa"]) and no["caixa"][3] - no["caixa"][1] <= ALTURA_DO_CARTAO]
        for caixa in sorted(cartoes, key=lambda c: (c[2] - c[0]) * (c[3] - c[1])):
            textos = [" ".join(no["texto"].split()) for no in nos if _dentro(_centro(no["caixa"]), caixa)]
            nome = next((texto for texto in textos if ARQUIVO_ANEXO.fullmatch(texto)), None)
            if nome:
                tamanho = next((f" ({texto})" for texto in textos if TAMANHO_DO_ANEXO.fullmatch(texto)), "")
                achados.append((nome, bool(ANEXO_QUE_VEM.fullmatch(nome)), ponto, nome + tamanho))
                break
    return achados


def trazer_os_anexos(d, xml, pasta, vistos, pausa, achar, tocar, na_aula, primeiro=1):
    """
    Cada anexo à vista, pelo botão dele, trazido à pasta da aula (documento_N) e tirado do celular, com a página da aula de volta na
    frente. vistos: {o nome do arquivo: {"texto", "nome", "bytes", "problema"}}, na ordem da página; o que não foi tocado (a bolha da
    conversa por cima dele) é tentado de novo na tela seguinte. achar(xml): [(o nome do arquivo, ele vem?, o centro do botão, o texto com o
    tamanho)]; tocar(d, xml, ponto) e na_aula(xml): os do site. primeiro: o número do 1º documento_N (na página do e-book, o documento_1 é
    o próprio livro).
    """
    tentados = set()
    while True:
        a_vista = achar(xml)
        for arquivo, _vem, _ponto, texto in a_vista:
            if len(texto) > len(vistos.get(arquivo, {}).get("texto", texto)):
                vistos[arquivo]["texto"] = texto
        falta = next((item for item in a_vista if item[0] not in tentados
                      and (item[0] not in vistos or vistos[item[0]]["problema"] == BAIXAR_NAO_TOCADO)), None)
        if not falta:
            return
        arquivo, vem, ponto, texto = falta
        tentados.add(arquivo)
        anexo = vistos.setdefault(arquivo, {"texto": texto, "nome": "", "bytes": 0, "problema": BAIXAR_NAO_TOCADO})
        if not vem:
            anexo["problema"] = SO_ANOTADO
            continue
        cursos_robo.marcar_antes_de_baixar(d)
        if not tocar(d, xml, ponto):
            continue
        _baixar_de_novo_se_pedir(d, pausa)
        nome, tamanho, porque = cursos_robo.trazer_o_baixado(d, pasta, primeiro + list(vistos).index(arquivo), pausa)
        anexo.update(nome=nome or "", bytes=tamanho, problema=porque)
        _voltar_ao_documento(d, pausa, lambda tela: bool(achar(tela)) or na_aula(tela))
        xml = d.dump_hierarchy()


def nomes_dos_trazidos(anexos):
    """Os documento_N dos anexos que vieram à pasta da aula."""
    return [anexo["nome"] for anexo in anexos if anexo["nome"]]


def links_dos_documentos(pasta, nomes, links):
    """Os links de dentro dos documentos trazidos à pasta (nomes), só os de site e os que a página ainda não tem: [(texto, endereço)]."""
    import os
    ja, novos = {endereco for _texto, endereco in links}, []
    for nome in nomes:
        for endereco in cursos_robo.links_do_documento(os.path.join(pasta, nome)):
            if cursos_robo.endereco_de_site(endereco) and endereco not in ja:
                ja.add(endereco)
                novos.append((f"{cursos_robo.ROTULO_DO_LINK_DO_DOCUMENTO} {len(novos) + 1}", endereco))
    return novos


def numeros_dos_anexos(anexos):
    """Os anexos em números, para o aula.json: quantos, quantos não vieram e o 1º que veio, no lugar do documento da aula."""
    trazido = next((anexo for anexo in anexos if anexo["nome"]), None)
    numeros = {"anexos": len(anexos), "anexos_sem_vir": len(anexos) - len(nomes_dos_trazidos(anexos))}
    if trazido:
        numeros["documento"] = {"nome": trazido["nome"], "bytes": trazido["bytes"], "aberto": ""}
    return numeros


def anexos_em_palavras(info):
    """Os anexos do aula.json para o registro e o log, com o "; " do fim; "" sem nenhum."""
    if not info.get("anexos"):
        return ""
    sem_vir = f" ({info['anexos_sem_vir']} sem vir)" if info["anexos_sem_vir"] else ""
    return f"{info['anexos']} anexo(s){sem_vir}; "


def guardar_a_publicacao(d, numero, indice, pausa=None, agora=None, vigiar=None):
    """
    A publicação `indice` do curso novo aberta (ir_para_a_aula) e guardada na pasta das aulas, como as aulas sem vídeo:
    uma foto de cada tela (tela_NN.jpg), do alto até a lista dos módulos, o texto na ordem (texto.txt), o que cada link
    abriu (link_NN.txt) e o aula.json só de números. (pasta, aula.json) ou (None, {"problema": o porquê}): a pasta pela
    metade sai.
    """
    import json
    import os
    import shutil
    import time
    pausa = pausa or time.sleep
    aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
    if not aberta:
        return None, {"problema": f"a aula não abriu ({porque})"}
    momento = cursos_robo._agora(agora)
    pasta = _pasta_da_aula(numero, indice, momento)
    anexos, lidas = [], []
    try:
        textos, links, telas, _parou = _ler_a_pagina(d, pasta, pausa, anexos, lidas=lidas)
        ver_o_que_mudou(d, numero, indice, lidas)
        links += links_dos_documentos(pasta, nomes_dos_trazidos(anexos), links)
        abertos, porque = _abrir_os_links_da_aula(d, pasta, links if textos else [], pausa, vigiar, numero, indice, momento)
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    if not textos or porque:
        shutil.rmtree(pasta, ignore_errors=True)
        return None, {"problema": porque or SEM_O_TEXTO}
    _escrever_o_texto(pasta, textos, links, abertos, anexos)
    info = {"curso": int(numero), "aula": int(indice), "gravada_em": cursos_robo._texto(momento),
            "tipo": cursos_robo.SEM_VIDEO, "problema": "", "telas": telas, "linhas": len(textos),
            **_numeros_dos_links(links, abertos), **numeros_dos_anexos(anexos), **comentarios_lidos(textos)}
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    return pasta, info


# --- O texto embaixo do vídeo ---
# Há aulas em vídeo com texto embaixo, como o texto pronto que a professora manda copiar ("copy na descrição abaixo", a
# 25:138 e a 25:140, vistas em 22/12/2026), que a gravação da imagem não mostra. Ele é lido antes do play: no fim do
# vídeo, o player pula sozinho para a aula seguinte. Vai ao Claude como a página das videoaulas de antes
# (cursos_robo.PAGINA_DA_VIDEOAULA), só quando há mesmo um texto.
SAIU_NA_LEITURA_DO_TEXTO = "a página saiu da aula na leitura do texto embaixo do vídeo"
SEM_TEXTO_EMBAIXO = "sem texto embaixo do vídeo"
NA_LISTA_DOS_MODULOS, NO_FIM_DA_PAGINA, NO_LIMITE_DE_TELAS = "a lista dos módulos", "o fim da página", "o limite de telas"
FIXO_DA_PAGINA = re.compile(r"Publicado em .*|[<‹\s]*(?:Anterior|Conteúdo anterior)|Próximo conteúdo[>›\s]*|storyboard"
                            r"|(?:\d+:)?\d{1,2}:\d{2}(?:\s*/\s*(?:\d+:)?\d{1,2}:\d{2})?|/", re.I)
LETRAS_DO_TEXTO = 30


def texto_embaixo_do_video(textos, nome):
    """As linhas da página da videoaula sem o que toda página tem: o título, o módulo, a data, os botões e o tempo."""
    return [linha for linha in textos if not FIXO_DA_PAGINA.fullmatch(linha) and not CONTEUDO.fullmatch(linha)
            and not FIXO_DOS_COMENTARIOS.fullmatch(linha) and _normal(linha) != _normal(nome)]


def guardar_o_texto_do_video(d, numero, indice, nome, pausa=None, agora=None, guardar_sempre=False, vigiar=None):
    """
    O texto embaixo do vídeo da aula já aberta, guardado na pasta das aulas (texto.txt, o que cada link abriu e uma foto
    de cada tela). (pasta, aula.json) ou, quando a página não tem texto além do que toda página tem, (None, o que foi
    lido): só números e onde a leitura parou, para o registro. Com guardar_sempre, a página sem texto também fica, com
    tudo o que foi lido nela e "sem_texto" no aula.json. O pedido do celular no meio dos links (vigiar) deixa os que faltam
    para a vez seguinte da aula, que lê a página de novo: a gravação para logo no começo dela.
    """
    import json
    import os
    import shutil
    import time
    pausa = pausa or time.sleep
    momento = cursos_robo._agora(agora)
    pasta, anexos, lidas = _pasta_da_aula(numero, indice, momento), [], []
    try:
        textos, links, telas, parou = _ler_a_pagina(d, pasta, pausa, anexos, lidas=lidas)
        ver_o_que_mudou(d, numero, indice, lidas)
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    da_pagina, textos = textos, texto_embaixo_do_video(textos, nome)
    lido = {"telas": telas, "lidas": len(da_pagina), "parou": parou}
    comentarios = comentarios_lidos(textos)
    links += links_dos_documentos(pasta, nomes_dos_trazidos(anexos), links)
    sem_texto = (sum(len(linha) for linha in textos) < LETRAS_DO_TEXTO and not links and not anexos
                 and not comentarios["comentarios"])
    if sem_texto and not guardar_sempre:
        shutil.rmtree(pasta, ignore_errors=True)
        return None, lido
    textos = da_pagina if sem_texto else textos
    abertos, _porque = _abrir_os_links_da_aula(d, pasta, links, pausa, vigiar, numero, indice, momento)
    _escrever_o_texto(pasta, textos, links, abertos, anexos)
    info = {"curso": int(numero), "aula": int(indice), "gravada_em": cursos_robo._texto(momento),
            "tipo": cursos_robo.PAGINA_DA_VIDEOAULA, "problema": "", "sem_texto": sem_texto, "linhas": len(textos),
            **_numeros_dos_links(links, abertos), **numeros_dos_anexos(anexos), **comentarios, **lido}
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    return pasta, info


def _texto_do_video_antes_do_play(d, numero, indice, aula, pausa, vigiar=None):
    """
    Lê o texto embaixo do vídeo, com os links dele, e deixa a página de volta no player. True para seguir à gravação: o texto
    que não veio nunca custa a aula; False só quando a página não voltou à aula, nem abrindo de novo.
    """
    qual = cursos_robo.qual_aula(numero, indice)
    try:
        # A aula que o Claude mandou refazer deixa a página inteira mesmo sem texto, as fotos e tudo o que foi lido: é
        # como ele vê se o texto que a aula diz ter embaixo do vídeo existe (a 25:138 e a 25:140, em 22/12/2026).
        pasta, info = guardar_o_texto_do_video(d, numero, indice, aula.get("nome"), pausa,
                                               guardar_sempre=bool(aula.get(cursos_robo.MANDADA_REFAZER)), vigiar=vigiar)
        if pasta and not info["sem_texto"]:
            lidos = f" ({info['links_abertos']} aberto(s), {info['links_ja_lidos']} já lido(s))" if info["links"] else ""
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página guardada",
                                         f"{qual}: {info['linhas']} linha(s) e {info['links']} link(s) embaixo do vídeo"
                                         f"{lidos}; {anexos_em_palavras(info)}{info['comentarios']} de "
                                         f"{info['comentarios_na_conta']} comentário(s)", ok=True)
        else:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, SEM_TEXTO_EMBAIXO,
                                         f"{qual}: {info['telas']} tela(s), {info['lidas']} linha(s), até "
                                         f"{info['parou']}" + (" (a página guardada)" if pasta else ""), ok=None)
    except Exception as e:
        registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DA_AULA, "página não guardada",
                                     f"{qual}: {type(e).__name__}", ok=None)
    subir_ao_alto(d, pausa)
    return aula_na_tela(d.dump_hierarchy(), aula) or ir_para_a_aula(d, numero, indice, pausa)[0]


def _pasta_da_aula(numero, indice, momento):
    """A pasta da aula guardada, com o momento, o curso e a aula no nome (a mesma das aulas de antes)."""
    import os
    pasta = os.path.join(cursos_robo.PASTA_DAS_AULAS, f"{momento:%Y%m%d-%H%M%S}-c{int(numero):02d}-a{int(indice):03d}")
    os.makedirs(pasta, exist_ok=True)
    return pasta


# O registro de quando a plataforma mostra um botão ou uma aba que ela nunca tinha mostrado (o_que_ver_nos_cursos).
PROCESSO_DO_QUE_MUDOU = "algo novo na plataforma"


def _guardar_as_telas_do_novo(pasta, novos, telas):
    """
    No caso, a forma da 1ª tela em que cada rótulo novo apareceu: [(a tela, os rótulos dela)]. A tela do celular na hora do caso é a
    última da página, quase sempre sem ele (02/01/2027, às 1h31: o botão dos comentários da aula 5 do curso 34, com a tela já no fim).
    """
    import os
    faltam, guardadas = set(novos), 0
    for xml, rotulos in telas:
        if pasta and faltam & rotulos:
            faltam -= rotulos
            guardadas += 1
            with open(os.path.join(pasta, f"tela_do_novo_{guardadas:02d}.xml"), "w", encoding="utf-8") as saida:
                saida.write(xml)


def ver_o_que_mudou(d, numero, indice, telas, nos_da_pagina=None):
    """
    Os botões e as abas que a plataforma passou a mostrar, nas telas lidas da página desta aula (o_que_ver_nos_cursos.algo_novo). As
    telas em que apareceram vão aos casos com os rótulos, para o Claude ver o que são, e o registro diz só a letra da plataforma e
    quantos. A falha aqui nunca custa a aula. Devolve quantos são novos.
    """
    try:
        lista = cursos_robo.lista_do_curso(numero)
        nomes = {aula.get(chave) or "" for aula in lista for chave in ("modulo", "nome")}
        por_tela = [o_que_ver_nos_cursos.rotulos((nos_da_pagina or _nos_da_pagina)(xml), nomes) for xml in telas]
        letra = o_que_ver_nos_cursos.plataforma_do_curso(numero)
        novos = o_que_ver_nos_cursos.algo_novo(letra, f"{numero}:{indice}", set().union(*por_tela))
        if novos:
            registro_processos.registrar(REGISTRO_DO_CURSO, PROCESSO_DO_QUE_MUDOU, "botão ou aba",
                                         f"plataforma {letra}: {len(novos)}, {cursos_robo.qual_aula(numero, indice)}", ok=None)
            pasta = cursos_robo.guardar_o_caso(d, f"algo novo na plataforma {letra}: {'; '.join(novos)}", "algo novo",
                                               "ler a página da aula")
            _guardar_as_telas_do_novo(pasta, novos, zip(telas, por_tela))
        return len(novos)
    except Exception as e:
        print(f"o que mudou na plataforma: não foi visto ({type(e).__name__})")
        return 0


def _ler_a_pagina(d, pasta, pausa, anexos=None, primeiro=1, lidas=None):
    """
    A página da aula lida do lugar em que está até a lista dos módulos ou o fim (a rolagem que não muda a tela): uma
    foto de cada tela (tela_NN.jpg) e o texto na ordem, com os links, [(texto, endereço)]: o escrito por extenso e o que só
    tem nome, com o endereço pelo menu do Chrome, com o dedo segurado nele, como na plataforma de antes ("" quando o menu não
    abre). As respostas e o Ver mais dos comentários são abertos no caminho (botao_dos_comentarios), e os anexos vêm à pasta, na lista
    `anexos` de quem chama, a partir do documento_`primeiro` (trazer_os_anexos). `lidas`, a lista de quem chama, recebe cada tela lida
    (ver_o_que_mudou). (textos, links, telas, onde a leitura parou).
    """
    import os
    vistos = {}
    textos, links, telas, antes, parou, toques = [], [], 0, None, NO_LIMITE_DE_TELAS, 0
    ate_aqui, abriu, tocada, abertos, sem_efeito = [], False, None, 0, 0
    for _ in range(TELAS_DA_PUBLICACAO + TOQUES_NOS_COMENTARIOS):
        xml = d.dump_hierarchy()
        if lidas is not None:
            lidas.append(xml)
        # A tela em que um comentário abriu é lida de novo no mesmo lugar: o texto dela entra no lugar do de antes.
        ate_aqui = ate_aqui if abriu else textos
        textos = cursos_robo.juntar_os_textos(ate_aqui, textos_da_publicacao(xml))
        links += [(link, link) for link in links_da_publicacao(xml) if (link, link) not in links]
        telas += 1
        cursos_robo.guardar_a_tela(d, os.path.join(pasta, f"tela_{telas:02d}.jpg"))
        retrato = _retrato(xml)
        # Na tela que não andou, os links já foram segurados.
        com_nome = links_com_nome(xml) if retrato != antes else []
        for texto, ponto in com_nome:
            # O mesmo nome pode levar a outros endereços: o repetido na tela é segurado de novo, e sai pelo endereço. O "clique
            # aqui" sozinho na tela também: ele pode ser outro que o da tela de antes.
            unico = abriu or (sum(1 for outro, _ponto in com_nome if outro == texto) == 1
                              and not cursos_robo.NOME_DE_QUALQUER_LINK.fullmatch(texto))
            if toques >= cursos_robo.TOQUES_LONGOS_POR_AULA or (unico and any(lido == texto for lido, _end in links)):
                continue
            toques += 1
            achado = (texto, cursos_robo.endereco_do_link(d, ponto, pausa))
            if achado not in links:
                links.append(achado)
        trazer_os_anexos(d, xml, pasta, vistos, pausa, anexos_na_tela, _tocar, aula_na_frente, primeiro)
        # O toque que não muda a tela conta como sem efeito: com TOQUES_SEM_EFEITO, a leitura segue sem abrir mais nada.
        sem_efeito = sem_efeito + 1 if abriu and retrato == tocada else 0 if abriu else sem_efeito
        ponto = botao_dos_comentarios(xml) if abertos < TOQUES_NOS_COMENTARIOS and sem_efeito < TOQUES_SEM_EFEITO else None
        abriu = bool(ponto) and _tocar(d, xml, ponto)
        if abriu:
            abertos, tocada = abertos + 1, retrato
            pausa(ESPERA_DOS_COMENTARIOS)
            continue
        if modulos_na_tela(xml) or retrato == antes:
            # A lista dos módulos é o fim do texto da publicação; a página que não andou, o fim da página.
            parou = NA_LISTA_DOS_MODULOS if modulos_na_tela(xml) else NO_FIM_DA_PAGINA
            break
        antes = retrato
        _rolar(d, pausa, xml=xml)
    if anexos is not None:
        anexos += vistos.values()
    return textos, links, telas, parou


def _escrever_o_texto(pasta, textos, links, abertos=(), anexos=()):
    """O texto.txt da aula: as linhas na ordem, os anexos e os links, com o que cada um abriu ou o porquê de não ser aberto."""
    import os
    with open(os.path.join(pasta, "texto.txt"), "w", encoding="utf-8") as saida:
        saida.write("\n".join(textos) + "\n")
        if anexos:
            saida.write("\nAnexos da aula:\n")
        for anexo in anexos:
            saida.write(f"- {anexo['texto']}: {anexo['nome'] or anexo['problema']}\n")
        if links:
            saida.write("\nLinks da página (as telas de cada um em link_NN_tela_MM.jpg, os textos em link_NN.txt):\n")
        for texto, endereco in links:
            guardado = cursos_robo.sem_a_chave_de_acesso(endereco)
            item = next((item for item in abertos if item["endereco"] == guardado), None)
            deu = f"; {cursos_robo.resumo_do_link(item)}" if item else porque_nao_abrir(endereco)
            nome = "" if texto == endereco else f"{texto}: "
            saida.write(f"- {nome}{guardado or '(sem o endereço)'}{deu}\n")


# --- O documento (o e-book, "Páginas" na lista), guardado com o PDF inteiro ---
# Mapa de 19/12/2026, no 1º e-book: a página do documento mostra o leitor de PDF do site (o nó ID_DO_LEITOR), com o
# Anterior, o Próximo, a conta "1 / 104 página(s)" e, no fim da mesma linha, um botão sem nome. Ele não é o da tela
# cheia: o Chrome baixa o PDF inteiro (6,91 MB, do armazenamento do site) e pede ao Android um app para abri-lo, a janela
# "Abrir com", que sai pela tecla voltar, sem escolher nada (nunca o "Desta vez" nem o "Sempre"). O PDF vai inteiro à
# pasta da aula, como o documento das aulas sem vídeo de antes (documento_1.pdf), e sai do celular, com as cópias de
# antes do mesmo arquivo (o "nome (1).pdf" do Chrome); a página, o título e a descrição, como a publicação. O leitor
# página a página não serve: a página nele tem uns 370 px de largura, e as letras do e-book não dão para ler.
ID_DO_LEITOR = "pdf-viewer"
PAGINAS_DO_LEITOR = re.compile(r"(?P<pagina>\d+)\s*/\s*(?P<total>\d+)\s*página", re.I)
ROTULO_DO_ABRIR_COM = "Abrir com"
PACOTE_DO_ANDROID = "android"
VOLTAS_DO_DOCUMENTO = 4
SEM_O_LEITOR = "a página do documento sem o leitor de PDF do site"
BOTAO_DO_LEITOR_NAO_TOCADO = "o botão que baixa o PDF não foi tocado"
DOCUMENTO_NAO_VOLTOU = "a página do documento não voltou depois do PDF baixado"
# O "(1)" que o Chrome põe no nome do arquivo que já foi baixado antes.
COPIA_NO_NOME = re.compile(r"\s*\(\d+\)(?=\.[^.]+$)")
# O botão do leitor abre uma guia em branco (about:blank), e é nela que o Chrome baixa o PDF ou, com o arquivo já na
# pasta Download, pergunta "Baixar o arquivo novamente?" (19/12/2026, às 23:54: sem a resposta, o PDF não veio e a vez
# parou). Depois do toque, a janela ou o começo do download são esperados até LEITURAS_DEPOIS_DO_TOQUE leituras; a
# janela é respondida pelo Baixar dela, como nos links (cursos_robo._responder_o_baixar_de_novo), e a guia em branco
# que sobra sai pela tecla voltar.
LEITURAS_DEPOIS_DO_TOQUE = 6
GUIA_EM_BRANCO = "about:blank"
# A folha do dia do curso 30 (01/01/2027, às 16h08: a vez parou nela por uma hora) está na lista como documento, e a página
# dela mostra uma imagem do professor ("….png") no lugar do leitor de PDF, inteira e com o texto embaixo. Ela é guardada como
# a publicação, com a foto de cada tela. O leitor de um PDF pode demorar mais que a imagem de capa: ela só vale em
# LEITURAS_DA_IMAGEM leituras seguidas sem ele.
EXTENSOES_DE_IMAGEM = ("png", "jpg", "jpeg", "webp", "gif")
LEITURAS_DA_IMAGEM = 3


def leitor_na_tela(xml):
    """
    O leitor de PDF do site na página: {"pagina", "total", "abrir": o centro do botão sem nome no fim da linha da conta
    das páginas (o que baixa o PDF inteiro), ou None}; None sem o leitor ou sem a conta.
    """
    nos = cursos_robo._nos(xml)
    if not any(no["id"] == ID_DO_LEITOR for no in nos):
        return None
    conta = next((no for no in nos if PAGINAS_DO_LEITOR.search(no["texto"] or "")), None)
    if not conta:
        return None
    achado = PAGINAS_DO_LEITOR.search(conta["texto"])
    _x1, y1, x2, y2 = conta["caixa"]
    meio = (y1 + y2) // 2
    botoes = [no for no in nos if no["clicavel"] and no["classe"] == "Button" and not no["texto"] and not no["descricao"]
              and no["caixa"][1] <= meio <= no["caixa"][3] and no["caixa"][0] >= x2]
    abrir = max(botoes, key=lambda no: no["caixa"][0], default=None)
    return {"pagina": int(achado["pagina"]), "total": int(achado["total"]),
            "abrir": _centro(abrir["caixa"]) if abrir else None}


def imagem_no_lugar_do_pdf(xml):
    """O nó da imagem que o professor pôs no lugar do PDF, larga e sem o leitor do site na página, ou None."""
    nos = cursos_robo._nos(xml)
    largura = max((no["caixa"][2] for no in nos), default=0)
    if any(no["id"] == ID_DO_LEITOR for no in nos):
        return None
    for no in nos:
        arquivo = ARQUIVO_DA_AULA.fullmatch(no["descricao"].strip())
        if (no["classe"] == "Image" and arquivo and arquivo["extensao"].lower() in EXTENSOES_DE_IMAGEM
                and no["caixa"][2] - no["caixa"][0] >= LARGURA_DO_PLAYER * largura):
            return no
    return None


def abrir_com_na_tela(xml):
    """A janela "Abrir com" do Android (a escolha do app para o PDF que o Chrome baixou) na tela?"""
    import xml.etree.ElementTree as ET
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return False
    return any(no.get("package") == PACOTE_DO_ANDROID and " ".join((no.get("text") or "").split()) == ROTULO_DO_ABRIR_COM
               for no in raiz.iter("node"))


def _voltar_ao_documento(d, pausa, na_pagina=leitor_na_tela):
    """
    Depois do PDF baixado, a página do documento (ou a da aula do anexo: na_pagina) de volta na frente: a janela "Abrir com" do
    Android sai pela tecla voltar, sem escolher nada; a "Abrir PDF?" do Chrome é respondida como o Rafael escolheu (P346 2) e a guia do
    PDF que ele abre sai pela tecla voltar, como na aula sem vídeo de antes. Até VOLTAS_DO_DOCUMENTO voltas. True com ela na tela.
    """
    for _ in range(VOLTAS_DO_DOCUMENTO):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        xml, frente = d.dump_hierarchy(), cursos_robo.app_da_frente(d)
        tampada = abrir_com_na_tela(xml) or cursos_robo.janela_do_abrir_pdf(xml) or cursos_robo.documento_aberto_na_frente(xml)
        if frente == cursos_robo.PACOTE_DO_CHROME and na_pagina(xml) and not tampada:
            return True
        if frente == cursos_robo.PACOTE_DO_CHROME and cursos_robo.janela_do_abrir_pdf(xml):
            cursos_robo._responder_o_abrir_pdf(d, xml, pausa)
        elif (abrir_com_na_tela(xml) or cursos_robo.documento_aberto_na_frente(xml)
              or cursos_robo.texto_da_barra(xml) == GUIA_EM_BRANCO
              or (frente and frente != cursos_robo.PACOTE_DO_CHROME)):
            d.press("back")
    return bool(na_pagina(d.dump_hierarchy()))


def _apagar_as_copias_de_antes(d):
    """
    As cópias de antes do PDF que acabou de chegar (o mesmo nome, com ou sem o "(1)" do Chrome) saem da pasta Download:
    o que o mapa da tela ou uma vez que caiu deixou no celular. O que acabou de chegar fica para o trazer_o_baixado,
    que o apaga depois de trazido. Devolve quantas saíram (só o número vai ao aula.json).
    """
    import os
    novos = cursos_robo.baixados_depois_da_marca(d)
    if not novos:
        return 0
    novo = os.path.basename(novos[0][0])
    base = COPIA_NO_NOME.sub("", novo)
    apagadas = 0
    for linha in cursos_robo._saida(d, ["ls", "-1", cursos_robo.PASTA_DOS_BAIXADOS]).splitlines():
        nome = linha.strip()
        if nome and nome != novo and not nome.startswith(".") and COPIA_NO_NOME.sub("", nome) == base:
            caminho = f"{cursos_robo.PASTA_DOS_BAIXADOS}/{nome}"
            cursos_robo._saida(d, ["rm", "-f", caminho])
            cursos_robo._saida(d, ["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d",
                                   "file://" + caminho])
            apagadas += 1
    return apagadas


def _baixar_de_novo_se_pedir(d, pausa):
    """
    Depois do toque no botão do leitor: o PDF já baixado antes (um mapa da tela, uma vez que caiu) faz o Chrome
    perguntar, na guia em branco, se baixa de novo, e a janela é respondida pelo Baixar dela; o download que começa sem
    a janela encerra a espera. "baixar", "voltar" (a janela que não parou, fechada sem escolher nada) ou "".
    """
    for _ in range(LEITURAS_DEPOIS_DO_TOQUE):
        pausa(cursos_robo.PASSO_DA_ESPERA)
        tela = d.dump_hierarchy()
        if cursos_robo.janela_do_baixar_de_novo(tela):
            return cursos_robo._responder_o_baixar_de_novo(d, tela, pausa)[1]
        if cursos_robo.baixando_depois_da_marca(d):
            return ""
    return ""


def abrir_o_documento(d, numero, indice, pausa):
    """
    O documento `indice` do curso novo aberto na página dele, com o leitor à vista (ou a imagem no lugar dele,
    imagem_no_lugar_do_pdf): o que já está na tela; no produto
    sem o Assista (os e-books), pelo cartão do módulo e a linha na página Conteúdos, como o curso:nova:ver; no produto
    com ele, pela lista do player, como as outras aulas. (True, "") ou (False, o porquê fixo).
    """
    lista = cursos_robo.lista_do_curso(numero)
    if not 1 <= indice <= len(lista):
        return False, cursos_robo.FORA_DA_LISTA
    aula = lista[indice - 1]
    xml = d.dump_hierarchy()
    if aula_na_tela(xml, aula) and leitor_na_tela(xml):
        return True, ""
    porque = abrir_o_player(d, numero, pausa)
    if not porque:
        aberta, porque = ir_para_a_aula(d, numero, indice, pausa)
        if not aberta:
            return False, porque
    elif porque != SO_OS_CARTOES:
        return False, porque
    elif not _tocar_pelos_cartoes(d, numero, aula, pausa):
        return False, "a linha do documento não foi tocada na página Conteúdos"
    so_a_imagem = 0

    def o_documento(tela):
        nonlocal so_a_imagem
        so_a_imagem = so_a_imagem + 1 if imagem_no_lugar_do_pdf(tela) else 0
        return leitor_na_tela(tela) or so_a_imagem >= LEITURAS_DA_IMAGEM
    achado, xml = _esperar(d, pausa, o_documento)
    if not achado:
        return False, SEM_O_LEITOR
    if not aula_na_tela(xml, aula):
        return False, OUTRA_AULA
    return True, ""


def guardar_o_documento(d, numero, indice, pausa=None, agora=None, vigiar=None):
    """
    O documento `indice` do curso novo (o e-book) guardado na pasta das aulas, como as aulas sem vídeo: o PDF inteiro
    (documento_1.pdf), pelo botão do leitor do site; as telas, o texto e os links da página, como a publicação, e os links
    de dentro do PDF; e o aula.json só de números, com as páginas do leitor. (pasta, aula.json) ou (None, {"problema": o
    porquê}): a pasta pela metade sai. O documento que é uma imagem na página, sem o leitor, é guardado como a publicação.
    """
    import json
    import os
    import shutil
    import time
    pausa = pausa or time.sleep
    aberta, porque = abrir_o_documento(d, numero, indice, pausa)
    if not aberta:
        return None, {"problema": f"a aula não abriu ({porque})"}
    xml = d.dump_hierarchy()
    leitor = leitor_na_tela(xml)
    if not leitor and imagem_no_lugar_do_pdf(xml):
        return guardar_a_publicacao(d, numero, indice, pausa, agora, vigiar)
    momento = cursos_robo._agora(agora)
    pasta = _pasta_da_aula(numero, indice, momento)
    copias, anexos = [], []
    try:
        cursos_robo.marcar_antes_de_baixar(d)
        if not leitor or not _tocar(d, xml, leitor["abrir"]):
            shutil.rmtree(pasta, ignore_errors=True)
            cursos_robo.guardar_o_caso(d, BOTAO_DO_LEITOR_NAO_TOCADO, "plataforma nova", passo="guardar o documento")
            return None, {"problema": BOTAO_DO_LEITOR_NAO_TOCADO}
        _baixar_de_novo_se_pedir(d, pausa)
        nome, tamanho, porque = cursos_robo.trazer_o_baixado(
            d, pasta, 1, pausa, antes_de_apagar=lambda: copias.append(_apagar_as_copias_de_antes(d)))
        voltou = _voltar_ao_documento(d, pausa)
        if not nome and porque != cursos_robo.GRANDE_DEMAIS:
            shutil.rmtree(pasta, ignore_errors=True)
            cursos_robo.guardar_o_caso(d, porque, "plataforma nova", passo="guardar o documento")
            return None, {"problema": porque}
        if not voltou:
            shutil.rmtree(pasta, ignore_errors=True)
            cursos_robo.guardar_o_caso(d, DOCUMENTO_NAO_VOLTOU, "plataforma nova", passo="guardar o documento")
            return None, {"problema": DOCUMENTO_NAO_VOLTOU}
        subir_ao_alto(d, pausa)
        lidas = []
        textos, links, telas, _parou = _ler_a_pagina(d, pasta, pausa, anexos, primeiro=2, lidas=lidas)
        ver_o_que_mudou(d, numero, indice, lidas)
        links += links_dos_documentos(pasta, ([nome] if nome else []) + nomes_dos_trazidos(anexos), links)
        abertos, parada = _abrir_os_links_da_aula(d, pasta, links, pausa, vigiar, numero, indice, momento)
    except Exception:
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    if parada:
        shutil.rmtree(pasta, ignore_errors=True)
        return None, {"problema": parada}
    _escrever_o_texto(pasta, textos or [SEM_O_TEXTO], links, abertos, anexos)
    info = {"curso": int(numero), "aula": int(indice), "gravada_em": cursos_robo._texto(momento),
            "tipo": cursos_robo.SEM_VIDEO, "problema": "", "telas": telas, "linhas": len(textos),
            **_numeros_dos_links(links, abertos), **numeros_dos_anexos(anexos), **comentarios_lidos(textos),
            # O PDF grande demais para o pacote fica só anotado, como na aula sem vídeo de antes: a aula não volta à
            # fila a cada vez, e o Claude vê o tamanho no registro.
            "documento": ({"nome": nome, "bytes": tamanho, "aberto": ""} if nome
                          else {"nome": "", "bytes": tamanho, "grande_demais": True, "aberto": ""}),
            "paginas": leitor["total"], "copias_apagadas": sum(copias)}
    with open(os.path.join(pasta, "aula.json"), "w", encoding="utf-8") as saida:
        json.dump(info, saida, ensure_ascii=False, indent=1)
    return pasta, info

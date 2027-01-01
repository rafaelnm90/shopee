"""
Os cliques nos links de afiliado do Rafael, do Relatório de cliques do site do afiliado: a hora de cada um, a etiqueta do link
e de onde a pessoa veio. A API de afiliado e o app só dizem quem comprou.

Uma vez por semana, o robô abre o relatório no Chrome do Motorola, toca no Exportar e traz o arquivo dos últimos 7 dias (ler),
sem mexer em mais nada do site. Do arquivo ficam só contagens por dia, hora, etiqueta e origem (tabela cliques_do_site,
DIAS_GUARDADOS dias) e por país (tabela cliques_por_pais: o programa que abre o link para montar a prévia também conta como
clique, e é de fora do Brasil), e ele sai do celular e do servidor logo depois. O relatório cifrado das vendas as mostra ao lado
dos pedidos (texto), para a análise de segunda. Os dias de antes da 1ª leitura vêm pelo período escolhido no calendário do
relatório (escolher_o_periodo), a pedido do Claude no explorar, uma semana por arquivo: é o que o site exporta de uma vez.

No celular, as páginas dos relatórios abrem o app da Shopee no lugar do site, a não ser com o Para computador do menu do Chrome
ligado (ligar_o_modo_computador), que vale para a guia do robô.

No registro e no log, só contagens e motivos fixos. Usado por: robo_shopee_video (a vez de cada semana),
postador_shopee_video (o passo cliques do explorar) e vendas (o relatório). Decisão: DECISOES.md, Shopee Vídeo.
"""
import csv
import logging
import os
import re
import shutil
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta

import db
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger("Cliques_do_Site")

CHAVE = "cliques_do_site"
FORMATO = "%Y-%m-%d %H:%M:%S"
PROCESSO = "cliques do site: leitura"
SEGUNDA = 0
DIAS_DO_RELATORIO = 7                 # "Limite por exportação de dados é de no máximo 7 dias" (o aviso do site, 25/12/2026)
DIAS_GUARDADOS = 180
SEMANAS_NA_TABELA, DIAS_NA_TABELA = 9, 60

RELATORIO, EXPORTADOS, PAGINA_QUE_FICA_NO_CHROME = "report/click_report", "export_management", "payment_setting"
EXPORTAR, PESQUISAR = "exportar", "pesquisar"
UMA_DATA = re.compile(r"\d{2}/\d{2}/\d{4}")
# Na Gestão de exportação (mapeada em 24/12/2026), cada arquivo é um cartão: o nome com a data e a hora do Exportar, a situação
# embaixo e o ícone de baixar no fim da linha.
ARQUIVO = re.compile(r"WebsiteClickReport(\d{12})\.csv")
PRONTO, ICONE_DE_BAIXAR = "gerado", "icon: download"
AVISO_DO_CHROME = "message_banner"    # o "Download concluído", que fica por cima do campo do período e segura o toque nele
NO_MESMO_CARTAO = 60                  # px
ESPERA_DA_PAGINA, ESPERA_DO_ARQUIVO, PASSO = 32, 90, 4   # s
FOLGA_DO_RELOGIO = timedelta(minutes=3)
PEDE_O_LOGIN = ("faça login", "entrar com o google", "continuar com o google", "log in")

SEM_A_PAGINA = "o relatório de cliques não abriu no Chrome"
SEM_O_LOGIN = "o site do afiliado pediu o login"
SEM_O_ARQUIVO = "o arquivo do Exportar não ficou pronto"
SEM_AS_COLUNAS = "o arquivo dos cliques veio com outras colunas"
SEM_O_PERIODO = "o período não entrou no relatório de cliques"
# Os arquivos que este programa já trouxe: numa leitura logo depois da outra, o da primeira ainda parece o de agora.
_JA_TRAZIDOS = set()

DATA_E_HORA = re.compile(r"(?:(\d{4})-(\d{2})-(\d{2})|(\d{2})/(\d{2})/(\d{4}))[ T](\d{2}):\d{2}")
DA_SHOPEE_VIDEO = "shopeevideo"
SHOPEE_VIDEO = "Shopee Vídeo"


class SemOsCliques(Exception):
    """A leitura parou: o motivo é um texto fixo do código."""


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _normal(texto):
    return " ".join(str(texto or "").split()).casefold()


# --- A vez de cada semana ---

def pendente(agora=None):
    """
    Está na hora de ler? Nenhuma tentativa hoje, e a última leitura há uma semana ou mais; na segunda, o dia da análise das vendas,
    há 3 dias ou mais.
    """
    agora, estado = _agora(agora), db.ler_config(CHAVE, {}) or {}
    if (estado.get("tentado_em") or "")[:10] == agora.strftime("%Y-%m-%d"):
        return False
    dias = 3 if agora.weekday() == SEGUNDA else DIAS_DO_RELATORIO
    return (estado.get("lido_em") or "")[:10] <= (agora - timedelta(days=dias)).strftime("%Y-%m-%d")


# --- O site, no Chrome do Motorola ---

def _tela(d):
    import postador_shopee_video as ps   # aqui dentro: o postador importa este módulo
    return ps.elementos(d.dump_hierarchy())


def _com(lista, texto):
    return next((el for el in lista if _normal(el["texto"]) == texto or _normal(el["descricao"]) == texto), None)


def _tocar(d, el):
    x1, y1, x2, y2 = el["caixa"]
    d.click((x1 + x2) // 2, (y1 + y2) // 2)


def _esperar(d, pausa, achar, segundos):
    """O que o achar(lista) encontra na tela, relida até `segundos`; None se não vier. Para no login do site."""
    for _ in range(max(1, segundos // PASSO)):
        pausa(PASSO)
        lista = _tela(d)
        achado = achar(lista)
        if achado:
            return achado
        if any(_normal(el["texto"]).startswith(PEDE_O_LOGIN) for el in lista if el["pacote"] != "com.shopee.br"):
            raise SemOsCliques(SEM_O_LOGIN)
    return None


def _abrir(d, pagina):
    import postador_shopee_video as ps
    ps.abrir_o_site_do_afiliado(d, pagina)


def ligar_o_modo_computador(d, pausa):
    """
    O Para computador do menu do Chrome ligado na guia do robô, numa página do site que não abre o app; o que já estava ligado
    fica como está.
    """
    _abrir(d, PAGINA_QUE_FICA_NO_CHROME)
    pausa(8)
    menu = next((el for el in _tela(d) if el["id"] == "menu_button"), None)
    if not menu:
        raise SemOsCliques(SEM_A_PAGINA)
    _tocar(d, menu)
    pausa(2)
    lista = _tela(d)
    linha = next((el for el in lista if el["id"] == "request_desktop_site_id"), None)
    if not linha:
        d.press("back")
        raise SemOsCliques(SEM_A_PAGINA)
    alto, baixo = linha["caixa"][1], linha["caixa"][3]
    if any(el["id"] == "checkbox" and el["marcado"] and alto <= el["caixa"][1] < baixo for el in lista):
        d.press("back")
    else:
        _tocar(d, linha)
    pausa(10)


def exportados(lista):
    """Os arquivos da Gestão de exportação: [{"em": a data e a hora dele, "pronto", "icone": o elemento de baixar ou None}]."""
    def do_cartao(y, texto):
        perto = [(abs((el["caixa"][1] + el["caixa"][3]) // 2 - y), numero) for numero, el in enumerate(lista)
                 if texto in (_normal(el["texto"]), _normal(el["descricao"]))]
        distancia, numero = min(perto, default=(None, None))
        return lista[numero] if perto and distancia <= NO_MESMO_CARTAO else None

    arquivos = {}
    for el in lista:
        nome = ARQUIVO.search(el["texto"] or el["descricao"] or "")
        if nome and nome.group(1) not in arquivos:
            y = (el["caixa"][1] + el["caixa"][3]) // 2
            arquivos[nome.group(1)] = {"em": datetime.strptime(nome.group(1), "%Y%m%d%H%M").replace(tzinfo=fuso_horario),
                                       "pronto": bool(do_cartao(y, PRONTO)), "icone": do_cartao(y, ICONE_DE_BAIXAR)}
    return list(arquivos.values())


def _chrome_pronto(d, pausa):
    """O Chrome na frente, em pé e com a página à vista da leitura da tela (o Menu de acessibilidade, P333 1)."""
    import celular_robo
    import cursos_robo
    cursos_robo.trazer_o_chrome(d, pausa)
    if not cursos_robo.menu_do_curso(d, pausa):   # sem curso por gravar, quem liga é daqui, e desliga no fim
        celular_robo.ligar_o_menu(d)
        celular_robo.leitura_sem_desligar_os_servicos(d)
        pausa(3)


def _tirar_o_aviso(d, pausa):
    """O aviso do Chrome no alto da tela, se há um, arrastado para cima até sair."""
    for _ in range(2):
        aviso = next((el for el in _tela(d) if el["id"] == AVISO_DO_CHROME), None)
        if not aviso:
            return
        x1, y1, x2, y2 = aviso["caixa"]
        d.swipe((x1 + x2) // 2, (y1 + y2) // 2, (x1 + x2) // 2, max(1, y1 - (y2 - y1)), 0.2)
        pausa(2)


def _datas(lista):
    """Os campos do período do relatório, o do começo e o do fim."""
    return sorted((el for el in lista if el["classe"] == "EditText" and UMA_DATA.fullmatch(el["texto"].strip())),
                  key=lambda el: el["caixa"][0])


def partes_do_periodo(periodo):
    """O período (dd/mm/aaaa, dd/mm/aaaa) em pedaços do tamanho que o site exporta, do mais novo ao mais velho."""
    de, ate = (datetime.strptime(data, "%d/%m/%Y") for data in periodo)
    partes = []
    while ate >= de:
        comeco = max(de, ate - timedelta(days=DIAS_DO_RELATORIO - 1))
        partes.append((comeco.strftime("%d/%m/%Y"), ate.strftime("%d/%m/%Y")))
        ate = comeco - timedelta(days=1)
    return partes


def _dias_do_periodo(periodo):
    """Os dias do período ("AAAA-MM-DD")."""
    de, ate = (datetime.strptime(data, "%d/%m/%Y") for data in periodo)
    return {(de + timedelta(days=n)).strftime("%Y-%m-%d") for n in range((ate - de).days + 1)}


def _teclas_ate(marcado, dia, so_as_setas=False):
    """As teclas que levam o dia marcado no calendário do site até outro: os meses, o dia 1º e os dias; ou só as setas, dia a dia."""
    if so_as_setas:
        dias = (dia - marcado).days
        return ["KEYCODE_DPAD_RIGHT" if dias > 0 else "KEYCODE_DPAD_LEFT"] * abs(dias)
    meses = (dia.year - marcado.year) * 12 + dia.month - marcado.month
    return (["KEYCODE_PAGE_DOWN" if meses > 0 else "KEYCODE_PAGE_UP"] * abs(meses) + ["KEYCODE_MOVE_HOME"]
            + ["KEYCODE_DPAD_RIGHT"] * (dia.day - 1))


def escolher_o_periodo(d, pausa, periodo, so_as_setas=False):
    """
    O período do relatório (as duas datas, dd/mm/aaaa) e o Pesquisar. Só o filtro da página muda, até ela ser aberta de novo. O toque
    num dos campos abre o calendário do site por cima deles, com o teclado nos dias, e não no campo: o que se digita não entra. As
    teclas andam pelo dia marcado, a partir do começo que está valendo, e o Enter escolhe o começo e, depois, o fim. O calendário não
    aparece na leitura da tela: quem diz que deu certo são os dois campos.
    """
    _tirar_o_aviso(d, pausa)
    campos = _datas(_tela(d))
    if len(campos) != 2:
        raise SemOsCliques(SEM_O_PERIODO)
    marcado = datetime.strptime(campos[0]["texto"].strip(), "%d/%m/%Y")
    _tocar(d, campos[0])
    pausa(3)
    for data in periodo:
        dia = datetime.strptime(data, "%d/%m/%Y")
        d.shell(["input", "keyevent"] + _teclas_ate(marcado, dia, so_as_setas) + ["KEYCODE_ENTER"])
        marcado = dia
        pausa(2)
    lista = _tela(d)
    botao = _com(lista, PESQUISAR)
    if not botao or [campo["texto"].strip() for campo in _datas(lista)] != list(periodo):
        raise SemOsCliques(SEM_O_PERIODO)
    _tocar(d, botao)
    pausa(8)


def baixar(d, pasta, agora=None, pausa=None, periodo=()):
    """
    O relatório dos últimos 7 dias, ou o do período (dd/mm/aaaa, dd/mm/aaaa: até DIAS_DO_RELATORIO dias), exportado agora e trazido do
    celular para a pasta. O caminho do arquivo; SemOsCliques com o motivo quando para.
    """
    import cursos_robo
    pausa, comeco = pausa or time.sleep, _agora(agora)
    _chrome_pronto(d, pausa)
    _abrir(d, RELATORIO)
    botao = _esperar(d, pausa, lambda lista: _com(lista, EXPORTAR), ESPERA_DA_PAGINA)
    if not botao:
        ligar_o_modo_computador(d, pausa)
        _abrir(d, RELATORIO)
        botao = _esperar(d, pausa, lambda lista: _com(lista, EXPORTAR), ESPERA_DA_PAGINA)
    if not botao:
        raise SemOsCliques(SEM_A_PAGINA)
    if periodo:
        try:
            escolher_o_periodo(d, pausa, periodo)
        except SemOsCliques:
            # O navegador pode ficar com o Page Up e o Home para ele: de novo, com a página aberta do zero, só pelas setas.
            _abrir(d, RELATORIO)
            botao = _esperar(d, pausa, lambda lista: _com(lista, EXPORTAR), ESPERA_DA_PAGINA)
            if not botao:
                raise SemOsCliques(SEM_A_PAGINA) from None
            escolher_o_periodo(d, pausa, periodo, so_as_setas=True)
        comeco = _agora(agora)
    for _ in range(60 // PASSO):           # o nome do arquivo só vai até o minuto: dois no mesmo minuto seriam o mesmo nome
        if _agora(agora).replace(second=0, microsecond=0) not in _JA_TRAZIDOS:
            break
        pausa(PASSO)
    _tocar(d, botao)

    def o_de_agora(lista):
        return next((arquivo for arquivo in exportados(lista) if arquivo["em"] >= comeco - FOLGA_DO_RELOGIO
                     and arquivo["em"] not in _JA_TRAZIDOS and arquivo["pronto"] and arquivo["icone"]), None)
    arquivo = _esperar(d, pausa, o_de_agora, ESPERA_DO_ARQUIVO // 2)
    if not arquivo:
        _abrir(d, EXPORTADOS)
        arquivo = _esperar(d, pausa, o_de_agora, ESPERA_DO_ARQUIVO // 2)
    if not arquivo:
        raise SemOsCliques(SEM_O_ARQUIVO)
    _JA_TRAZIDOS.add(arquivo["em"])
    cursos_robo.marcar_antes_de_baixar(d)
    _tocar(d, arquivo["icone"])
    nome, _tamanho, porque = cursos_robo.trazer_o_baixado(d, pasta, pausa=pausa)
    if not nome:
        raise SemOsCliques(porque)
    return os.path.join(pasta, nome)


# --- O arquivo e as contagens ---

def _as_linhas(caminho):
    """
    (as linhas de clique do arquivo do site, {coluna: o lugar dela}). A coluna da hora é a que tem data e hora nas linhas; as da
    etiqueta, a da origem e a do país (a única que pode faltar: None), pelo nome delas.
    """
    with open(caminho, encoding="utf-8-sig", errors="replace", newline="") as f:
        linhas = [linha for linha in csv.reader(f) if any(celula.strip() for celula in linha)]
    if not linhas:
        raise SemOsCliques(SEM_AS_COLUNAS)
    nomes = [_normal(nome) for nome in linhas[0]]
    colunas = {"etiqueta": [n for n, nome in enumerate(nomes) if nome.startswith("sub")],
               "origem": next((n for n, nome in enumerate(nomes) if nome.startswith("refer")), None),
               "pais": next((n for n, nome in enumerate(nomes) if nome.startswith("regi")), None),
               "hora": next((n for n in range(len(nomes)) if len(linhas) > 1 and n < len(linhas[1])
                             and DATA_E_HORA.search(linhas[1][n])), None)}
    if not colunas["etiqueta"] or colunas["origem"] is None or (len(linhas) > 1 and colunas["hora"] is None):
        raise SemOsCliques(SEM_AS_COLUNAS)
    return linhas[1:], colunas


def _os_cliques(caminho):
    """(dia "AAAA-MM-DD", hora, etiqueta, origem, país) de cada clique do arquivo; o país vazio quando o arquivo não diz."""
    from vendas import etiqueta_do_utm
    linhas, colunas = _as_linhas(caminho)
    for linha in linhas:
        cheia = len(linha) > max(colunas["hora"], colunas["origem"], *colunas["etiqueta"])
        achada = DATA_E_HORA.search(linha[colunas["hora"]]) if cheia else None
        if achada:
            ano, mes, dia, dia_2, mes_2, ano_2, hora = achada.groups()
            pais = linha[colunas["pais"]] if colunas["pais"] is not None and len(linha) > colunas["pais"] else ""
            yield (f"{ano or ano_2}-{mes or mes_2}-{dia or dia_2}", int(hora),
                   etiqueta_do_utm("-".join(linha[n] for n in colunas["etiqueta"]))[:80], linha[colunas["origem"]].strip()[:40],
                   pais.strip()[:40])


def contar(caminho):
    """{(dia "AAAA-MM-DD", hora, etiqueta, origem): cliques} do arquivo do site."""
    return Counter(clique[:4] for clique in _os_cliques(caminho))


def contar_os_paises(caminho):
    """{(dia, etiqueta, origem, país): cliques} do arquivo do site, sem o clique cujo país ele não diz."""
    return Counter((dia, etiqueta, origem, pais) for dia, _hora, etiqueta, origem, pais in _os_cliques(caminho) if pais)


def _tabela(conexao):
    conexao.execute("CREATE TABLE IF NOT EXISTS cliques_do_site (dia TEXT, hora INTEGER, etiqueta TEXT, origem TEXT, "
                    "cliques INTEGER, PRIMARY KEY (dia, hora, etiqueta, origem))")
    conexao.execute("CREATE TABLE IF NOT EXISTS cliques_por_pais (dia TEXT, etiqueta TEXT, origem TEXT, pais TEXT, "
                    "cliques INTEGER, PRIMARY KEY (dia, etiqueta, origem, pais))")


def guardar(contagens, agora=None, paises=None):
    """As contagens de cada dia do arquivo no lugar das que o dia já tinha; o que passa de DIAS_GUARDADOS dias sai."""
    dias = sorted({dia for dia, _, _, _ in contagens})
    with db.conexao() as conexao:
        _tabela(conexao)
        for tabela, dela in (("cliques_do_site", contagens), ("cliques_por_pais", paises or {})):
            if dias:
                conexao.execute(f"DELETE FROM {tabela} WHERE dia BETWEEN ? AND ?", (dias[0], dias[-1]))
            conexao.execute(f"DELETE FROM {tabela} WHERE dia < ?",
                            ((_agora(agora) - timedelta(days=DIAS_GUARDADOS)).strftime("%Y-%m-%d"),))
            conexao.executemany(f"INSERT INTO {tabela} VALUES (?, ?, ?, ?, ?)", [(*chave, cliques) for chave, cliques in dela.items()])
    db.atualizar_config(CHAVE, lambda dados: dados.update(lido_em=_agora(agora).strftime(FORMATO)))


def ler(d, agora=None, tentativa_do_dia=True, pausa=None, copiar_para="", periodo=()):
    """
    A leitura inteira: exporta, traz, conta e apaga o arquivo. Devolve quantos cliques. A tentativa conta como a do dia mesmo quando
    para; a do passo do explorar (tentativa_do_dia=False) só quando lê. copiar_para: uma pasta que fica com uma cópia do arquivo (o
    caso do explorar, para o Claude ver as colunas). periodo: os dias de antes (escolher_o_periodo), no lugar dos últimos 7, um arquivo
    por semana (partes_do_periodo): cada um fica guardado logo que chega, e a leitura que para no meio não perde os de antes.
    """
    import celular_robo
    import cursos_robo
    if tentativa_do_dia:
        db.atualizar_config(CHAVE, lambda dados: dados.update(tentado_em=_agora(agora).strftime(FORMATO)))
    pasta, total, dias = tempfile.mkdtemp(prefix="cliques_"), 0, set()
    try:
        for parte in partes_do_periodo(periodo) if periodo else [()]:
            caminho = baixar(d, pasta, agora, pausa, parte)
            if copiar_para:
                shutil.copy(caminho, os.path.join(copiar_para, "cliques.csv"))
            contagens = contar(caminho)
            if parte and not {chave[0] for chave in contagens} <= _dias_do_periodo(parte):
                raise SemOsCliques(SEM_O_PERIODO)
            guardar(contagens, agora, contar_os_paises(caminho))
            total += sum(contagens.values())
            dias |= {chave[0] for chave in contagens}
    except SemOsCliques as e:
        registro_processos.registrar("shopee_video", PROCESSO, "parou", str(e), ok=False, agora=agora)
        raise
    except Exception as e:
        registro_processos.registrar("shopee_video", PROCESSO, f"erro ({type(e).__name__})", ok=False, agora=agora)
        raise
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
        if not cursos_robo.CURSO_EM_ANDAMENTO:
            celular_robo.desligar_o_menu(d)
    registro_processos.registrar("shopee_video", PROCESSO, "lida" if total else "sem clique no arquivo",
                                 f"{total} clique(s) em {len(dias)} dia(s)", ok=True if total else None, agora=agora)
    return total


# --- O relatório para o Claude ---

def lugar(etiqueta, origem):
    """De onde veio o clique, como o relatório das vendas separa os canais: a Shopee Vídeo não põe etiqueta no link."""
    from vendas import canal
    if etiqueta:
        return canal(etiqueta)
    return SHOPEE_VIDEO if _normal(origem).startswith(DA_SHOPEE_VIDEO) else f"sem etiqueta ({origem or 'sem origem'})"


def _guardados():
    try:
        with db.conexao() as conexao:
            _tabela(conexao)
            return conexao.execute("SELECT dia, hora, etiqueta, origem, cliques FROM cliques_do_site").fetchall()
    except Exception as e:
        logger.warning(f"⚠️ [Cliques do site] Não li as contagens: {type(e).__name__}")
        return []


def _guardados_por_pais():
    try:
        with db.conexao() as conexao:
            _tabela(conexao)
            return conexao.execute("SELECT dia, etiqueta, origem, pais, cliques FROM cliques_por_pais").fetchall()
    except Exception as e:
        logger.warning(f"⚠️ [Cliques do site] Não li os países: {type(e).__name__}")
        return []


def _do_brasil(pais):
    return _normal(pais).startswith("bra") or _normal(pais) == "br"


def _por_pais():
    """
    De que país vem o clique de cada lugar: o programa que abre o link para montar a prévia dele (o do WhatsApp, o do Telegram, o de
    outro afiliado) também conta como clique, e quase sempre é de fora do Brasil. Quem compra é o do Brasil.
    """
    from vendas import NOMES_DOS_CANAIS, _tabela as em_tabela
    linhas, lugares = _guardados_por_pais(), {}
    if not linhas:
        return []
    for _dia, etiqueta, origem, pais, cliques in linhas:
        lugares.setdefault(lugar(etiqueta, origem), Counter())["Brasil" if _do_brasil(pais) else pais] += cliques
    dias = sorted({linha[0] for linha in linhas})
    tabela = []
    for nome, conta in sorted(lugares.items(), key=lambda par: -sum(par[1].values())):
        todos, de_fora = sum(conta.values()), [(pais, cliques) for pais, cliques in conta.most_common() if pais != "Brasil"]
        tabela.append((NOMES_DOS_CANAIS.get(nome, nome), todos, conta["Brasil"], f"{(todos - conta['Brasil']) * 100 / todos:.0f}%",
                       ", ".join(f"{pais} {cliques}" for pais, cliques in de_fora)[:120] or "-"))
    semanas, dos_lugares = _lugares_por_semana([(dia, 0, etiqueta, origem, cliques if _do_brasil(pais) else 0)
                                                for dia, etiqueta, origem, pais, cliques in linhas])
    return ["", "### De que país vem o clique", "",
            f"De {dias[0][8:]}/{dias[0][5:7]} a {dias[-1][8:]}/{dias[-1][5:7]}, nos {len(dias)} dias lidos com o país. O programa que abre o "
            "link para montar a prévia também conta como clique, quase sempre de fora.", "",
            *em_tabela(("lugar", "cliques", "do Brasil", "de fora", "de onde são os de fora"), tabela),
            "", "Só os do Brasil, por dia em cada semana (de segunda):", "", *em_tabela(("lugar", *semanas), dos_lugares)]


def _a_cada_100(pedidos, cliques):
    return f"{pedidos * 100 / cliques:.1f}".replace(".", ",") if cliques else "-"


def _por_clique(comissao, cliques):
    """Quanto rendeu cada clique: a comissão dos pedidos dos mesmos dias. O anúncio pago só vale se o clique dele custar menos."""
    return f"R$ {comissao / cliques:.3f}".replace(".", ",") if cliques else "-"


def _pelo_video(pedido):
    from vendas import ORIGEM_DO_VIDEO
    return any(item.get("tipo") == ORIGEM_DO_VIDEO for item in pedido.get("itens") or [])


def _por_semana(linhas, pedidos):
    """
    Os cliques e os pedidos de cada semana (de segunda), só dos dias lidos, da Shopee Vídeo e dos links com etiqueta: menos vendas
    com os mesmos cliques é outra coisa que menos gente clicando. E quanto rendeu cada clique (_por_clique).
    """
    from vendas import _semana_de, _vale
    semanas, lidos = {}, {linha[0] for linha in linhas}
    for dia, _hora, etiqueta, origem, cliques in linhas:
        semanas.setdefault(_semana_de(dia), ([0, 0, 0.0], [0, 0, 0.0]))[0 if lugar(etiqueta, origem) == SHOPEE_VIDEO else 1][0] += cliques
    for pedido in pedidos.values():
        if pedido.get("data") in lidos and _vale(pedido) and (_pelo_video(pedido) or pedido.get("etiqueta")):
            conta = semanas[_semana_de(pedido["data"])][0 if _pelo_video(pedido) else 1]
            conta[1] += 1
            conta[2] += float(pedido.get("comissao_total") or 0)
    return [(f"{semana[8:]}/{semana[5:7]}", sum(_semana_de(dia) == semana for dia in lidos),
             *(celula for cliques, vendidos, comissao in contas
               for celula in (cliques, vendidos, _a_cada_100(vendidos, cliques), _por_clique(comissao, cliques))))
            for semana, contas in sorted(semanas.items())]


def _lugares_por_semana(linhas):
    """
    (as semanas, [(o lugar, os cliques por dia lido de cada semana)]), das últimas SEMANAS_NA_TABELA: qual link parou de ser clicado, e
    desde quando. Por dia, porque a semana do começo e a de agora têm menos dias lidos. O lugar com menos de um clique por dia em todas
    fica de fora.
    """
    from vendas import NOMES_DOS_CANAIS, _semana_de
    dias, lugares = {}, {}
    for dia, _hora, etiqueta, origem, cliques in linhas:
        semana = _semana_de(dia)
        dias.setdefault(semana, set()).add(dia)
        lugares.setdefault(lugar(etiqueta, origem), Counter())[semana] += cliques
    semanas = sorted(dias)[-SEMANAS_NA_TABELA:]
    medias = [(NOMES_DOS_CANAIS.get(nome, nome), [conta[semana] / len(dias[semana]) for semana in semanas])
              for nome, conta in lugares.items()]
    medias = sorted((par for par in medias if max(par[1]) >= 1), key=lambda par: -sum(par[1]))
    return ([f"{semana[8:]}/{semana[5:7]}" for semana in semanas],
            [(nome, *(f"{media:.0f}" if media >= 10 or not media else f"{media:.1f}".replace(".", ",") for media in dele))
             for nome, dele in medias])


def texto(pedidos, agora=None):
    """
    Os cliques em Markdown: por lugar nos últimos 7 dias lidos e nos 7 de antes, com os pedidos dos mesmos dias, semana a semana (os da
    Shopee Vídeo, os dos canais e os de cada lugar), por hora e por dia. Vai só no relatório cifrado das vendas.
    """
    from vendas import NOMES_DOS_CANAIS, _tabela as em_tabela, _vale, canal
    titulo, linhas = "## Cliques (relatório do site do afiliado)", _guardados()
    if not linhas:
        return f"{titulo}\n\nNenhuma leitura ainda.\n"
    ultimo = datetime.strptime(max(linha[0] for linha in linhas), "%Y-%m-%d")
    comeco, antes = ((ultimo - timedelta(days=dias)).strftime("%Y-%m-%d") for dias in (6, 13))
    fim = ultimo.strftime("%Y-%m-%d")
    lugares, horas, por_dia = {}, {}, {}
    for dia, hora, etiqueta, origem, cliques in linhas:
        nome = lugar(etiqueta, origem)
        conta = lugares.setdefault(nome, [0, 0, 0, 0.0])
        if dia >= comeco:
            conta[0] += cliques
        elif dia >= antes:
            conta[1] += cliques
        for conta_dele in (horas.setdefault(hora, [0, 0]), por_dia.setdefault(dia, [0, 0])):
            conta_dele[0 if nome == SHOPEE_VIDEO else 1] += cliques
    sem_lugar = 0
    for pedido in pedidos.values():
        if comeco <= (pedido.get("data") or "") <= fim and _vale(pedido):
            nome = SHOPEE_VIDEO if _pelo_video(pedido) else canal(pedido.get("etiqueta") or "")
            if nome in lugares:
                lugares[nome][2] += 1
                lugares[nome][3] += float(pedido.get("comissao_total") or 0)
            else:
                sem_lugar += 1
    na_ordem = sorted(lugares.items(), key=lambda x: (-x[1][0], -x[1][1], x[0]))
    da_shopee, dos_canais = (sum(conta[n] for conta in horas.values()) for n in (0, 1))
    partes = [titulo, "", f"De {comeco[8:]}/{comeco[5:7]} a {fim[8:]}/{fim[5:7]}, ao lado dos 7 dias de antes. O clique de um dia "
              f"pode virar compra em outro. Pedidos desses dias de um lugar sem clique: {sem_lugar}.", ""]
    partes += em_tabela(("lugar", "cliques", "nos 7 de antes", "pedidos", "pedidos a cada 100 cliques", "comissão por clique"),
                        [(NOMES_DOS_CANAIS.get(nome, nome), agora_, antes_, vendas_, _a_cada_100(vendas_, agora_),
                          _por_clique(valor, agora_))
                         for nome, (agora_, antes_, vendas_, valor) in na_ordem])
    partes += ["", "### Por semana (de segunda), só os dias lidos", ""]
    partes += em_tabela(("semana", "dias lidos", "cliques na Shopee Vídeo", "pedidos", "a cada 100 cliques", "por clique",
                         "cliques nos canais", "pedidos", "a cada 100 cliques", "por clique"), _por_semana(linhas, pedidos))
    semanas, dos_lugares = _lugares_por_semana(linhas)
    partes += ["", "### Por lugar, os cliques por dia em cada semana (de segunda)", ""]
    partes += em_tabela(("lugar", *semanas), dos_lugares)
    partes += _por_pais()
    partes += ["", f"### Por hora do clique, em todos os dias lidos ({len(por_dia)})", ""]
    partes += em_tabela(("hora", "Shopee Vídeo", "%", "canais", "%"),
                        [(f"{hora:02d}h", sv, f"{sv * 100 / da_shopee:.0f}%" if da_shopee else "-", canais,
                          f"{canais * 100 / dos_canais:.0f}%" if dos_canais else "-")
                         for hora, (sv, canais) in sorted(horas.items())])
    partes += ["", "### Por dia", ""]
    partes += em_tabela(("dia", "Shopee Vídeo", "canais"), [(f"{dia[8:]}/{dia[5:7]}", *conta)
                                                         for dia, conta in sorted(por_dia.items())[-DIAS_NA_TABELA:]])
    return "\n".join(partes) + "\n"

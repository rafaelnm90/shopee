"""
O código de 6 números que um site de curso manda por e-mail depois da senha, lido pelo robô no Gmail do celular dele.

O Rafael liberou em 25/12/2026: "vc pode acessar o aplicativo do gmail no celular e vc mesmo ver o código q eles mandam". Só o e-mail
do código, o que chegou depois do login. As outras linhas da caixa de entrada não são abertas, nada dela vai ao registro nem ao log, e
a tela do Gmail nunca vira caso (casos_robo). O código sai daqui direto para o campo do site.

1. A notificação do Gmail no próprio celular (só as dele), sem sair da página do curso.
2. Sem ela, o aplicativo: a linha mais nova da caixa de entrada que fala de um código e, sem o número na linha, esse e-mail aberto.
3. Sem ela na caixa de entrada, a busca do próprio Gmail (BUSCA): o e-mail pode ter ido para outra aba ou para o spam.
4. Sem o e-mail, o robô toca uma vez no "receber novamente" do site e lê de novo (cursos_robo).

O e-mail que não aparece diz por quê só com contagens (_o_que_se_viu): quantas linhas o robô leu, há quanto tempo chegou a mais nova,
quantas são de depois do login, quantas falam de um código, se a conta do Gmail é a do login e se o celular sincroniza sozinho.

Usado por: cursos_robo (o login). DECISOES.md, Trabalho com o Claude.
"""
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

from fuso import fuso_horario

PACOTE_DO_GMAIL = "com.google.android.gm"
ESPERA_DA_NOTIFICACAO = 30                  # s
ESPERA_DO_EMAIL = 90                        # s, com o aplicativo aberto
PASSO = 3
VOLTAS_NA_CAIXA = 10                        # leituras da caixa de entrada antes da busca
BUSCA = "in:anywhere%scodigo%snewer_than:1d"        # %s é o espaço no teclado do adb
# O pedido de busca do Android, sem depender do campo na tela: no Motorola, o robô não achou o campo (25/12/2026, 19h58).
BUSCA_PELO_ANDROID = ["am", "start", "-a", "android.intent.action.SEARCH", "-p", PACOTE_DO_GMAIL, "--es", "query",
                      BUSCA.replace("%s", " ")]
# O Gmail aberto pela 1ª vez mostra as novidades antes da caixa de entrada.
BOAS_VINDAS = ("entendi", "acessar o gmail", "ir para o gmail", "agora não")
FOLGA = timedelta(minutes=1)                # o relógio do celular e o do servidor
VALIDADE = timedelta(minutes=15)            # o código vence, e o e-mail mais velho que isto é o de outro login
FALA_DE_CODIGO = re.compile(r"c[óo]digo", re.IGNORECASE)
SEIS_NUMEROS = re.compile(r"(?<![\d.,/:-])\d{6}(?![\d/:-]|[.,]\d)")
PELA_NOTIFICACAO, PELO_APLICATIVO = "pela notificação do Gmail", "pelo aplicativo do Gmail"
GMAIL_NAO_ABRIU, SEM_O_EMAIL, SEM_O_NUMERO = ("o Gmail não abriu a caixa de entrada", "o e-mail do código não chegou",
                                              "o e-mail do código abriu sem o número")


def codigo_no_texto(texto):
    """Os 6 números que vêm depois da palavra código no texto; "" sem eles."""
    fala = FALA_DE_CODIGO.search(texto or "")
    achado = SEIS_NUMEROS.search(texto, fala.end()) if fala else None
    return achado.group(0) if achado else ""


def _da_notificacao(d, desde):
    """O código na notificação do Gmail que chegou depois de desde; "" sem ela."""
    saida = getattr(d.shell(["dumpsys", "notification", "--noredact", "--package", PACOTE_DO_GMAIL]), "output", "") or ""
    for aviso in saida.split("NotificationRecord(")[1:]:
        chegou = re.search(r"mCreationTimeMs=(\d+)", aviso)
        if f"pkg={PACOTE_DO_GMAIL}" not in aviso or not chegou or int(chegou.group(1)) / 1000 < (desde - FOLGA).timestamp():
            continue
        # Só o que a notificação mostra: o resto do registro tem outros números.
        escrito = re.findall(r"android\.(?:title|text|bigText|textLines|subText)=(.*?)(?=\n\s*android\.|\n\s*\}|\Z)", aviso, re.DOTALL)
        codigo = codigo_no_texto(" ".join(escrito))
        if codigo:
            return codigo
    return ""


def _caixa(no):
    lados = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", no.get("bounds", ""))
    return tuple(map(int, lados.groups())) if lados else None


def _escrito(no):
    """O que o nó e os de dentro dele mostram, numa linha só."""
    return " ".join(dito for dentro in no.iter("node") for dito in (dentro.get("text"), dentro.get("content-desc")) if dito)


def _nos_do_gmail(xml):
    try:
        raiz = ET.fromstring(xml or "")
    except ET.ParseError:
        return []
    return [no for no in raiz.iter("node") if no.get("package") == PACOTE_DO_GMAIL]


def _linhas(xml, desde, agora):
    """
    [(o que a linha diz, o centro dela, chegou depois de desde?, fala de um código?)] da caixa de entrada. A linha de hoje traz a hora
    (16:32); a de outro dia, a data (24 de dez.).
    """
    linhas = []
    for no in _nos_do_gmail(xml):
        caixa, escrito = _caixa(no), _escrito(no)
        horas = re.findall(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", escrito)
        if (no.get("clickable") != "true" or not caixa or not 60 <= caixa[3] - caixa[1] <= 600
                or not (horas or re.search(r"\d{1,2} de [a-z]{3}|\d{1,2}/\d{1,2}", escrito))):
            continue
        chegou = agora.replace(hour=int(horas[-1][0]) % 24, minute=int(horas[-1][1]) % 60, second=59, microsecond=0) if horas else None
        linhas.append((escrito, ((caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2),
                       bool(chegou) and desde - FOLGA <= chegou <= agora + FOLGA * 2, bool(FALA_DE_CODIGO.search(escrito))))
    return linhas


def linha_do_codigo(xml, desde, agora):
    """(o que a linha diz, o centro dela) do e-mail mais novo da caixa que fala de um código e chegou depois de desde; None sem ele."""
    return next(((escrito, centro) for escrito, centro, nova, fala in _linhas(xml, desde, agora) if nova and fala), None)


def _a_conta(xml, login):
    """A conta aberta no Gmail é a do login? "sim", "não" ou "não deu para ver": o endereço nunca sai daqui."""
    ditos = [(no.get("content-desc") or no.get("text") or "").lower() for no in _nos_do_gmail(xml)]
    contas = [dito for dito in ditos if "@" in dito and "conta" in dito]
    if not login or not contas:
        return "não deu para ver"
    return "sim" if any(login.lower() in conta for conta in contas) else "não"


def _a_mais_nova(linhas, agora):
    """Há quanto tempo chegou o e-mail mais novo da tela, sem dizer qual é: a caixa parada no tempo é a que não sincroniza."""
    horas = [re.findall(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", escrito) for escrito, *_resto in linhas]
    minutos = [(agora - agora.replace(hour=int(h[-1][0]) % 24, minute=int(h[-1][1]) % 60)).total_seconds() / 60 for h in horas if h]
    if not minutos:
        return "de outro dia"
    menor = max(0, round(min(minutos)))
    return f"há {menor} min" if menor < 120 else f"há {menor // 60} h"


def _o_que_se_viu(xml, desde, agora, login):
    """O que a leitura da caixa mostrou, só em contagens, para o registro dizer por que o e-mail não apareceu."""
    linhas = _linhas(xml, desde, agora)
    return (f"{len(linhas)} linha(s) lida(s)" + (f", a mais nova {_a_mais_nova(linhas, agora)}" if linhas else "")
            + f", {sum(1 for linha in linhas if linha[2])} de depois do login, "
            f"{sum(1 for linha in linhas if linha[3])} com a palavra código; a conta do Gmail é a do login: {_a_conta(xml, login)}")


def _sincroniza_sozinho(d):
    """O celular traz os e-mails sozinho? "sim", "não" ou "não deu para ver" (a sincronização automática do Android)."""
    dito = re.search(r"auto sync: *(?:u0=)?(true|false)", getattr(d.shell(["dumpsys", "content"]), "output", "") or "", re.IGNORECASE)
    return {"true": "sim", "false": "não"}[dito.group(1).lower()] if dito else "não deu para ver"


def _procurar(d, pausa):
    """
    A busca do próprio Gmail pelo e-mail do código, também nas outras abas e no spam: a caixa de entrada abre só na aba Principal.
    Pelo campo da busca na tela (o texto ou o nome dele no aplicativo) ou, sem ele, pelo pedido de busca do Android.
    """
    for no in _nos_do_gmail(d.dump_hierarchy()):
        caixa, dito = _caixa(no), (no.get("text") or no.get("content-desc") or no.get("hint") or "").lower()
        if caixa and (dito.startswith("pesquisar") or "search_bar" in (no.get("resource-id") or "")):
            d.click((caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2)
            pausa(PASSO)
            d.shell(["input", "text", BUSCA])
            d.press("enter")
            pausa(PASSO)
            return
    d.shell(BUSCA_PELO_ANDROID)
    pausa(PASSO)


def _passar_das_boas_vindas(d, xml):
    """A tela de novidades do Gmail aberto pela 1ª vez sai pelo botão dela (BOAS_VINDAS)."""
    for no in _nos_do_gmail(xml):
        caixa = _caixa(no)
        if caixa and (no.get("text") or no.get("content-desc") or "").strip().lower() in BOAS_VINDAS:
            d.click((caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2)
            return


def _do_aplicativo(d, desde, pausa, agora, login):
    """(o código, o porquê) pela caixa de entrada do Gmail e, sem ele nela, pela busca do próprio Gmail."""
    # Aberto do começo: a busca ou o e-mail de uma vez de antes não fica na frente da caixa de entrada.
    d.app_start(PACOTE_DO_GMAIL, stop=True)
    abriu, procurou, na_caixa, na_busca = False, False, "", ""
    for volta in range(ESPERA_DO_EMAIL // PASSO):
        pausa(PASSO)
        tela = d.dump_hierarchy()
        abriu = abriu or bool(_nos_do_gmail(tela))
        linha = linha_do_codigo(tela, desde, agora())
        if linha and codigo_no_texto(linha[0]):
            return codigo_no_texto(linha[0]), ""
        if linha:
            d.click(*linha[1])
            pausa(PASSO)
            codigo = next((achado for achado in (_no_email_aberto(d, pausa) for _ in range(3)) if achado), "")
            d.press("back")
            return codigo, "" if codigo else SEM_O_NUMERO
        if procurou:
            na_busca = f"; na busca, {_o_que_se_viu(tela, desde, agora(), login)}"
        else:
            na_caixa = _o_que_se_viu(tela, desde, agora(), login)
            _passar_das_boas_vindas(d, tela)
        if abriu and volta % 5 == 4 and (procurou or volta < VOLTAS_NA_CAIXA - 1):
            # A lista puxada para baixo busca o que chegou.
            largura, altura = d.window_size()
            d.swipe(largura // 2, altura * 2 // 5, largura // 2, altura * 4 // 5, 0.3)
        elif abriu and not procurou and volta >= VOLTAS_NA_CAIXA - 1:
            _procurar(d, pausa)
            procurou = True
    return "", (f"{SEM_O_EMAIL} ({na_caixa}{na_busca}; o celular sincroniza sozinho: {_sincroniza_sozinho(d)})" if abriu
                else GMAIL_NAO_ABRIU)


def _no_email_aberto(d, pausa):
    codigo = codigo_no_texto(" ".join(dito for no in _nos_do_gmail(d.dump_hierarchy())
                                      for dito in (no.get("text"), no.get("content-desc")) if dito))
    if not codigo:
        pausa(PASSO)
    return codigo


def ler(d, desde, pausa=time.sleep, agora=lambda: datetime.now(fuso_horario), login=""):
    """
    (o código, por onde veio) do e-mail que chegou depois de desde (a hora do login), ou ("", o porquê). Quem chama traz a página do
    curso de volta para a frente. login: o e-mail do login, só para dizer se a conta aberta no Gmail é a dele.
    """
    desde = max(desde, agora() - VALIDADE)
    for _ in range(ESPERA_DA_NOTIFICACAO // PASSO):
        codigo = _da_notificacao(d, desde)
        if codigo:
            return codigo, PELA_NOTIFICACAO
        pausa(PASSO)
    codigo, porque = _do_aplicativo(d, desde, pausa, agora, login)
    return codigo, PELO_APLICATIVO if codigo else porque

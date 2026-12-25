"""
O código de 6 números que um site de curso manda por e-mail depois da senha, lido pelo robô no Gmail do celular dele.

O Rafael liberou em 25/12/2026: "vc pode acessar o aplicativo do gmail no celular e vc mesmo ver o código q eles mandam". Só o e-mail
do código, o que chegou depois do login. As outras linhas da caixa de entrada não são abertas, nada dela vai ao registro nem ao log, e
a tela do Gmail nunca vira caso (casos_robo). O código sai daqui direto para o campo do site.

1. A notificação do Gmail no próprio celular (só as dele), sem sair da página do curso.
2. Sem ela, o aplicativo: a linha mais nova da caixa de entrada que fala de um código e, sem o número na linha, esse e-mail aberto.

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


def linha_do_codigo(xml, desde, agora):
    """
    (o que a linha diz, o centro dela) do e-mail mais novo da caixa de entrada que fala de um código e chegou depois de desde; None sem
    ele. A linha de hoje traz a hora (16:32); a de outro dia, a data.
    """
    for no in _nos_do_gmail(xml):
        caixa, escrito = _caixa(no), _escrito(no)
        if no.get("clickable") != "true" or not caixa or not 60 <= caixa[3] - caixa[1] <= 600 or not FALA_DE_CODIGO.search(escrito):
            continue
        horas = re.findall(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)", escrito)
        if not horas:
            continue
        chegou = agora.replace(hour=int(horas[-1][0]) % 24, minute=int(horas[-1][1]) % 60, second=59, microsecond=0)
        if desde - FOLGA <= chegou <= agora + FOLGA * 2:
            return escrito, ((caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2)
    return None


def _do_aplicativo(d, desde, pausa, agora):
    """(o código, o porquê) pela caixa de entrada do Gmail, aberta e deixada como estava."""
    d.app_start(PACOTE_DO_GMAIL)
    abriu = False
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
        if abriu and volta % 5 == 4:
            # A caixa de entrada puxada para baixo busca o que chegou.
            largura, altura = d.window_size()
            d.swipe(largura // 2, altura * 2 // 5, largura // 2, altura * 4 // 5, 0.3)
    return "", SEM_O_EMAIL if abriu else GMAIL_NAO_ABRIU


def _no_email_aberto(d, pausa):
    codigo = codigo_no_texto(" ".join(dito for no in _nos_do_gmail(d.dump_hierarchy())
                                      for dito in (no.get("text"), no.get("content-desc")) if dito))
    if not codigo:
        pausa(PASSO)
    return codigo


def ler(d, desde, pausa=time.sleep, agora=lambda: datetime.now(fuso_horario)):
    """
    (o código, por onde veio) do e-mail que chegou depois de desde (a hora do login), ou ("", o porquê). Quem chama traz a página do
    curso de volta para a frente.
    """
    desde = max(desde, agora() - VALIDADE)
    for _ in range(ESPERA_DA_NOTIFICACAO // PASSO):
        codigo = _da_notificacao(d, desde)
        if codigo:
            return codigo, PELA_NOTIFICACAO
        pausa(PASSO)
    codigo, porque = _do_aplicativo(d, desde, pausa, agora)
    return codigo, PELO_APLICATIVO if codigo else porque

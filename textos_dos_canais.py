"""
O que nenhum texto dos canais do Rafael diz: promessa de venda, de ganho ou de prazo, engajamento que ninguém mediu, elogio
que não é verdade ("conteúdo premium", "editado a dedo", "parceiro VIP"), alguém de fora que não existe ("Gente, descobri o
canal...") e "pede o link nos comentários", quando o link vai junto ou na mensagem de baixo.

Em 22/12/2026, a IA das rotinas escrevia "o engajamento está absurdo" (com umas 12 visualizações por post), "vai gerar
vendas automáticas todos os dias" e "economizei demais". Usado pelas rotinas e pelos convites do bot_mestre e pelos
convites nos grupos dos outros (convites_nos_grupos).
Decisão do Claude pela P449 1: DECISOES.md, Canal principal.
"""
import re

REGRA_SEM_PROMESSA = (
    " Não prometa vendas, ganhos nem prazo, e não fale de engajamento, visualizações ou crescimento que este pedido não diz.")
REGRA_DO_CONVITE = (
    " O link vai numa mensagem logo abaixo desta: nunca diga para pedir o link, comentar, chamar no privado ou olhar a bio "
    "ou a descrição. Quem fala é o próprio canal: nunca escreva como uma pessoa que achou, descobriu, comprou ou economizou."
    + REGRA_SEM_PROMESSA)
# O comentário só é outro lugar quando a pessoa é mandada a ele ("comenta aí", "nos comentários"): com a palavra solta, a regra de antes
# recusava também o convite que só falava dele ("o título e o comentário", 28/12/2026).
LINK_NOUTRO_LUGAR = re.compile(
    r"\bpe[çcd]\w*\s+(?:o|seu|teu|esse)\s+link|\bcoment(?:a|e|em|ar|ando)\b|\bnos\s+(?:\S+\s+)?coment|"
    r"\bn[oa]\s+(?:primeiro|1[ºo°]|meu|nosso|seu)\s+coment|\blink\b[^.!?]{0,30}\bno\s+coment|"
    r"\b(?:deix|fa[çz])\w*\s+(?:um|o|seu|teu)\s+(?:seu\s+)?coment|"
    r"\b(?:n[oa]|meu|teu|seu)\s+(?:privado|pv)\b|\bdirect\b|\bdm\b|\binbox\b|\bbio\b|descri[çc][ãa]o", re.IGNORECASE)
# O elogio de quem não existe: o canal do Rafael falando dele mesmo como se fosse alguém de fora ("Gente, descobri o canal...").
EXPERIENCIA_INVENTADA = re.compile(
    r"\b(?:descobri|achei|encontrei|conheci|viciei|t[ôo] viciad[oa]|estou viciad[oa]|amei|adorei|testei|comprei|economizei|garanti)\b|"
    r"\bacabei de (?:achar|descobrir|encontrar|conhecer|entrar|comprar)\b", re.IGNORECASE)
PROMESSA = re.compile(
    r"engajament|visualiza[çc]|para de crescer|vend\w* (?:muito )?(?:autom[áa]tic|garantid|cert)|vendas? todos os dias|"
    r"renda extra|dinheiro f[áa]cil|ganh\w+ dinheiro|fi[cq]\w+ ric|\blucr|\bfatur|"
    r"\b(?:explod|maximiz|multipliqu|multiplic|turbin|dobr|tripl)\w*\s+(?:\S+\s+){0,2}(?:comiss|vend|ganh)", re.IGNORECASE)
ELOGIO_FALSO = re.compile(r"\bpremium\b|\ba dedo\b|\bparceir\w+ vip\b|\bcanal vip\b", re.IGNORECASE)
# O aviso que fala de outro canal dele: quem o lê está noutro lugar ("Aqui no Vídeos Virais...", no Grupo Público).
REGRA_DE_OUTRO_LUGAR = (
    " Quem lê este aviso está noutro grupo: chame o canal pelo nome e nunca escreva \"aqui\", \"por aqui\" nem \"neste canal\".")
COMO_SE_FOSSE_AQUI = re.compile(r"\baqui\b(?!\s*(?:embaixo|abaixo|👇))|\bn(?:este|esse) (?:canal|grupo)\b", re.IGNORECASE)


def sem_marcacao(texto):
    """
    O texto sem a marcação que a IA às vezes escreve (**negrito**, *itálico*, __sublinhado__, `código` e o # de título): o canal a mostraria
    crua, como no aviso da pausa de 26/12/2026 ("**POSTS PAUSADOS!**"). A hashtag fica.
    """
    texto = re.sub(r"\*\*|__|`", "", texto or "")
    texto = re.sub(r"(?<![\w*])\*(\S(?:[^*\n]*\S)?)\*(?![\w*])", r"\1", texto)
    return re.sub(r"(?m)^#{1,4}[ \t]+", "", texto).strip()


def erra(texto):
    """O convite promete o que não é garantido, elogia o que não é, inventa quem elogie ou manda procurar o link noutro lugar?"""
    return next((achado for regra in (LINK_NOUTRO_LUGAR, PROMESSA, ELOGIO_FALSO, EXPERIENCIA_INVENTADA)
                 if (achado := regra.search(texto))), None)


async def conferido(gerar, prompt, errado, reserva):
    """
    O texto da IA (gerar) sem o que errado(texto) acha: o errado é pedido de novo, uma vez; se vier igual, a frase
    errada sai e, sem sobrar nada, vai a reserva. Sem a resposta da IA, vai a reserva.
    """
    texto = ""
    for _ in range(2):
        texto = await gerar(prompt) or ""
        if texto and not errado(texto):
            return texto
    frases = [frase for frase in re.split(r"(?<=[.!?…])\s+", texto) if not errado(frase)]
    return " ".join(frases) if len(re.findall(r"\w+", " ".join(frases))) >= 5 else reserva

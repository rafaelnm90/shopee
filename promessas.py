"""
O que nenhum texto nosso dos vídeos da Shopee Vídeo promete, porque quem assiste não tem como conferir: saúde e bem-estar
("massageia", "alivia o cansaço", "meu pé não cansa") e que o produto dura, não estraga, não machuca ou não escorrega.

Usado pela frase do começo, pela vantagem e pela frase da capa (edicao_video), pelos textos da Zoeira e do Dinâmico
(estilos_da_edicao), pela narração por voz de IA (narracao_shopee_video) e pela chamada dos Achadinhos (bot_mestre). Os
pedidos à IA já proíbem, e mesmo assim, nas amostras de 24/12/2026, a frase do começo disse "Meu pé não cansa o dia todo", e
a voz, que o chinelo "massageia e garante bem-estar". A regra da Shopee está no diretrizes_shopee_video.md: do produto de
saúde, só o que ele comprovadamente faz, e nada que o vídeo não mostra. Decisão do Claude pela P449 1 (24/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import re

PROMETE_SAUDE = "promete saúde ou bem-estar"
PROMETE_DEMAIS = "promete o que o vídeo não mostra"

_CORPO = r"(?:o|os|a|as|seu|sua|seus|suas) (?:corpo|p[ée]s?|m[úu]scul\w+|costas|pernas?|ombros?|pesco[çc]o|coluna|mente|pele)"
_PROMESSAS = (
    (PROMETE_SAUDE, re.compile(
        r"\balivi\w*|\bcura(?:r|m)?\b|\bemagre\w*|\bdor(?:es)?\b(?! de cabe[çc]a)|\bbem[- ]estar\b|\bcircula[çc][ãa]o\b(?! d[eo] ar)"
        r"|\bansiedade\b|\bins[ôo]nia\b|\bterap[êe]utic\w*|\bmedicinal\b|\brejuvenesc\w*|\b(?:rugas?|celulites?|estrias?|acnes?)\b"
        r"|\bn[ãa]o (?:\w+ ){0,2}cansa[mr]?\b|\bsem cansa(?:r|[çc]o)\b"
        r"|\bmassag\w*|\bpostura\b|\bortop[ée]dic\w*|\brelaxa(?:r|m|ndo)? " + _CORPO, re.I)),
    (PROMETE_DEMAIS, re.compile(
        r"\bgarant(?!a [oa]s? s|a j[áa]|ir [oa]s? s)\w*|\bdurar[áa]?\b"
        r"|\bduram? (?:mais|muito|bastante|demais|anos?|meses|horas|o dia|a vida|para|pra|por)\b"
        r"|\bdur[áa]ve(?:l|is)\b|\bdurabilidade\b|\bduradour\w*|\b(?:pra|para) sempre\b|\b(?:a|uma) vida (?:toda|inteira)\b"
        r"|\baguentam? (?:o tranco|tudo|qualquer|pancadas?|anos)\b"
        r"|\bpor (?:muitos |v[áa]rios )?anos\b|\bn[ãa]o (?:vai )?(?:quebra|rasga|estraga|enferruja|desbota|deforma|machuca"
        r"|mancha|encolhe|aperta)r?\b|\bn[ãa]o (?:vai )?marca[mr]? " + _CORPO + r"\b"
        r"|\bsem (?:\w+ ){0,4}(?:quebrar|rasgar|estragar|enferrujar|desbotar|deformar|machucar)\b(?! a cabe[çc]a)"
        r"|\b(?:sem|n[ãa]o|nem|evit\w+|nada de|chega de|adeus) (?:\w+ ){0,6}escorreg\w*"
        r"|\b(?:sem|evit\w+|nada de|chega de|adeus) (?:\w+ ){0,4}(?:quedas?|tombos?|acidentes?|cair)\b"
        r"|\b(?:com|mais|total|d[áa]) seguran[çc]a\b|(?<!de )\bseguran[çc]a (?:para|pra|ao|n[oa])\b"
        r"|\b(?:e|mais|bem|super|muito|t[ãa]o) segur[oa]s?\b"
        r"|\b(?:anda|pisa|caminha)\w* (?:\w+ ){0,4}(?:molhad|[úu]mid|escorregadi)\w*"
        r"|\b(?:sem|nem) (?:uma|nenhuma) gota\b|\bzero (?:[óo]leo|gordura)\b"
        r"|\b(?:mesmo|nem|at[ée] (?:em|n[oa]s?|com)) (?:\w+ ){0,6}(?:molhad|[úu]mid)\w*", re.I)),
)
# O que o produto faz, quando o nome dele diz: o "massageador de pescoço" pode dizer que massageia, e a "calcinha sem
# marcar", que não marca o corpo; que alivia a dor, não.
_O_QUE_ELE_FAZ = re.compile(r"\b(massag|relax|postur|ortop[ée]d)|\b(?:n[ãa]o|sem) (manch|marc|apert|encolh)", re.I)


def _faz(texto):
    return {(achado.group(1) or achado.group(2)).lower().replace("é", "e") for achado in _O_QUE_ELE_FAZ.finditer(texto or "")}


def promessa(texto, nome=""):
    """O porquê fixo (PROMETE_SAUDE ou PROMETE_DEMAIS) do texto que promete; "" quando ele serve. nome: o do produto."""
    pode = _faz(nome)
    for porque, padrao in _PROMESSAS:
        if any(not _faz(achado.group()) & pode for achado in padrao.finditer(texto or "")):
            return porque
    return ""

"""
O que nenhum texto nosso dos vídeos da Shopee Vídeo promete, porque quem assiste não tem como conferir: saúde e bem-estar
("massageia", "alivia o cansaço", "meu pé não cansa"), resultado no corpo de quem usa ("meu cabelo parou de cair", "clareia a
pele") e que o produto dura, não estraga, não machuca ou não escorrega.

Usado pela frase do começo, pela vantagem e pela frase da capa (edicao_video), pelos textos da Zoeira e do Dinâmico
(estilos_da_edicao), pela narração por voz de IA (narracao_shopee_video) e pela chamada dos Achadinhos (bot_mestre). Os
pedidos à IA já proíbem, e mesmo assim, nas amostras de 24/12/2026, a frase do começo disse "Meu pé não cansa o dia todo", e
a voz, que o chinelo "massageia e garante bem-estar"; na das 15h11, o kit de cabelo abriu com "Meu cabelo parou de cair no
banho", com "Kit para crescer cabelo" na capa. A regra da Shopee está no diretrizes_shopee_video.md: do produto de
saúde, só o que ele comprovadamente faz, e nada que o vídeo não mostra. Decisão do Claude pela P449 1 (24/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import re

PROMETE_SAUDE = "promete saúde ou bem-estar"
PROMETE_NO_CORPO = "promete resultado no corpo"
PROMETE_DEMAIS = "promete o que o vídeo não mostra"

_CORPO = (r"(?:o|os|a|as|(?:a |o )?(?:seu|sua|meu|minha)s?) (?:corpo|p[ée]s?|m[úu]scul\w+|costas|pernas?|ombros?|pesco[çc]o|coluna"
          r"|mente|pele)")
_PELOS = r"(?:cabelos?|fios?|barba|unhas?|c[íi]lios|sobrancelhas?)"
_SEM_O_FIO = r"(?:cabelos?|barba|unhas?|c[íi]lios|sobrancelhas?)"          # o "fio mais longo" é o do aparelho
_FORMAS = r"(?:(?:o|os|a|as|no|na|ao|seu|sua|meu|minha) )?(?:corpo|busto|bumbum|cintura|barriga|seios?|silhueta|quadril|gl[úu]teos?)"
_PROMESSAS = (
    (PROMETE_SAUDE, re.compile(
        r"\balivi\w*|\bcura(?:r|m)?\b|\bemagre\w*|\bdor(?:es)?\b(?! de cabe[çc]a)|\bbem[- ]estar\b|\bcircula[çc][ãa]o\b(?! d[eo] ar)"
        r"|\bansiedade\b|\bins[ôo]nia\b|\bterap[êe]utic\w*|\bmedicinal\b|\brejuvenesc\w*|\b(?:rugas?|celulites?|estrias?|acnes?)\b"
        r"|\bn[ãa]o (?:\w+ ){0,2}cansa[mr]?\b|\bsem cansa(?:r|[çc]o)\b"
        r"|\bmassag\w*|\bpostura\b|\bortop[ée]dic\w*|\brelaxa(?:r|m|ndo)? " + _CORPO, re.I)),
    (PROMETE_NO_CORPO, re.compile(
        r"\bpar(?:a|am|ou|aram|ar) de cair\b|\bqueda (?:capilar|(?:de|do|dos|da) " + _PELOS + r")\b|\bantiqueda\b"
        r"|\bcabelos? (?:\w+ ){0,4}(?:cair|cai|caem|caindo|caiu|ca[íi]am?)\b(?! (?:\w+ )?(?:rosto|olhos?|cara|testa|ombros?)\b)"
        r"|\bfios? (?:\w+ ){0,3}(?:cair|cai|caem|caindo) (?:\w+ )?(?:pente|escova|banho|ralo|travesseiro)\b"
        r"|\bcresc\w+ (?:\w+ ){0,3}" + _PELOS + r"\b|\b" + _PELOS + r" (?:\w+ ){0,4}cresc\w+|\bcrescimento capilar\b"
        r"|\bfortalec\w+ (?:\w+ ){0,3}" + _PELOS + r"\b|\b" + _SEM_O_FIO + r" (?:\w+ ){0,2}(?:fortes?|fortalecid\w+|saud[áa]ve(?:l|is))\b"
        r"|\b" + _SEM_O_FIO + r" (?:\w+ ){0,3}mais (?:\w+ e )?(?:chei|gross|volumos|encorpad|comprid|long)[oa]s?\b"
        r"|\b(?:pele|rosto) (?:\w+ ){0,3}(?:sem (?:manchas?|marcas?|poros)|mais (?:\w+ e )?(?:firme|jovem|nov[oa]|clar[oa]|uniforme|fin[oa]))\b"
        r"|\bclare(?:ia|iam|ar|ou|ando) (?:\w+ ){0,2}(?:pele|manchas?|axilas?|virilha|dentes?|rosto)\b"
        r"|\bdentes (?:mais )?branc\w+|\bmanchas? (?:da|na|do|no) (?:pele|rosto)\b"
        r"|\b(?:espinhas?|cravos?|olheiras?|melasma)\b(?! da [íi]ndia)"
        r"|\bperd\w+ (?:\w+ ){0,2}(?:peso|barriga|medidas|quilos?)\b|\bsec\w+ (?:a )?barriga\b"
        r"|\bqueim\w+ (?:\w+ ){0,2}(?:gordur\w+|calorias?)\b|\bbarriga (?:chapada|negativa|sequinha)\b"
        r"|\b(?:firm|model|mold|afin|empin|levant)(?:a|am|ou|aram|ar) (?:bem )?" + _FORMAS + r"\b"
        r"|\bimunidade\b|\bcolesterol\b|\bdiabet\w*|\bpress[ãa]o alta\b|\bdetox\b", re.I)),
    (PROMETE_DEMAIS, re.compile(
        r"\bgarant(?!a [oa]s? s|a j[áa]|ir [oa]s? s)\w*|\bdurar[áa]?\b"
        r"|\bduram? (?:mais|muito|bastante|demais|anos?|meses|horas|o dia|a vida|para|pra|por)\b"
        r"|\bdur[áa]ve(?:l|is)\b|\bdurabilidade\b|\bduradour\w*|\b(?:pra|para) sempre\b|\b(?:a|uma) vida (?:toda|inteira)\b"
        r"|\baguentam? (?:o tranco|tudo|qualquer|pancadas?|anos|at[ée] (?!\d))"
        r"|\bpor (?:muitos |v[áa]rios )?anos\b|\bn[ãa]o (?:vai )?(?:quebra|rasga|estraga|enferruja|desbota|deforma|machuca"
        r"|mancha|encolhe|aperta)[mr]?\b|\b(?:n[ãa]o (?:vai )?|nem |nunca (?:mais )?|nada |nenhum\w* (?:\w+ )?)marc(?:a|am|ar|ou) "
        + _CORPO + r"\b|\b(?:sem|nem|nunca|nada|nenhum\w*) (?:\w+ ){0,2}(?:machuc|apert)(?:a|am|ar|ou)\b(?! (?:\w+ )?bot)"
        r"|\bsem (?:\w+ ){0,4}(?:quebrar|rasgar|estragar|enferrujar|desbotar|deformar|machucar)\b(?! a cabe[çc]a)"
        r"|\b(?:sem|n[ãa]o|nem|evit\w+|nada de|chega de|adeus) (?:\w+ ){0,6}escorreg\w*"
        r"|\b(?:sem|evit\w+|nada de|chega de|adeus) (?:\w+ ){0,4}(?:quedas?|tombos?|acidentes?|cair)\b"
        r"|\b(?:com|mais|total|d[áa]) seguran[çc]a\b|(?<!de )\bseguran[çc]a (?:para|pra|ao|n[oa])\b"
        r"|\b(?:e|mais|bem|super|muito|t[ãa]o) segur[oa]s?\b"
        r"|\b(?:anda|pisa|caminha)\w* (?:\w+ ){0,4}(?:molhad|[úu]mid|escorregadi)\w*"
        r"|\b(?:sem|nem) (?:uma|nenhuma) gota\b|\bzero (?:[óo]leo|gordura)\b"
        r"|\bcor(?:es)? firmes?\b|\bcor(?:es)? (?:\w+ ){0,3}n[ãa]o (?:sai|saem|some|somem|solta|soltam)\b(?! d[ae] )"
        r"|\bn[ãa]o solta (?:a )?(?:cor|tinta)\b"
        r"|\bsola (?:\w+ ){0,2}gruda\w*|\bgrud\w+ no ch[ãa]o\b"
        r"|\b(?:mesmo|nem|at[ée] (?:em|n[oa]s?|com)) (?:\w+ ){0,6}(?:molhad|[úu]mid)\w*", re.I)),
)
# O que o produto faz, quando o nome dele diz: o "massageador de pescoço" pode dizer que massageia, a "calcinha sem marcar",
# que não marca o corpo, o "removedor de cravos", que tira o cravo, e a "cinta modeladora", que modela; que alivia a dor ou que
# faz o cabelo crescer, nunca.
_O_QUE_ELE_FAZ = re.compile(r"\b(massag|relax|postur|ortop[ée]d|crav|espinh|olheir|model(?=a))"
                            r"|\b(?:n[ãa]o|sem) (manch|marc|apert|encolh)", re.I)


def _faz(texto):
    return {(achado.group(1) or achado.group(2)).lower().replace("é", "e") for achado in _O_QUE_ELE_FAZ.finditer(texto or "")}


def promessa(texto, nome=""):
    """O porquê fixo (PROMETE_SAUDE, PROMETE_NO_CORPO ou PROMETE_DEMAIS) do texto que promete; "" quando serve. nome: o do produto."""
    pode = _faz(nome)
    for porque, padrao in _PROMESSAS:
        if any(not _faz(achado.group()) & pode for achado in padrao.finditer(texto or "")):
            return porque
    return ""

"""
O que nenhum texto nosso dos vídeos da Shopee Vídeo promete, porque quem assiste não tem como conferir: saúde e bem-estar
("massageia", "alivia o cansaço", "meu pé não cansa"), resultado no corpo de quem usa ("meu cabelo parou de cair", "clareia a
pele"), resultado com prazo ("em 7 dias", "já no primeiro uso") e que o produto dura, não estraga, não machuca ou não escorrega
(promessa); nem faz graça de enganar alguém, como o dono do imóvel (ENGANA_ALGUEM). E o que ele só pode afirmar com prova, no nome do anúncio, na fala ou na imagem do vídeo: que o tecido estica, que é
impermeável, que é de couro, que é resistente, e a queixa que diz que o nosso não tem o defeito ("Chega de relógio que descarrega
rápido") (sem_prova).

Usado pela frase do começo, pela vantagem e pela frase da capa (edicao_video), pelos textos da Zoeira e do Dinâmico
(estilos_da_edicao), pela narração por voz de IA (narracao_shopee_video) e pela chamada dos Achadinhos (bot_mestre). Os
pedidos à IA já proíbem, e mesmo assim, nas amostras de 24/12/2026, a frase do começo disse "Meu pé não cansa o dia todo", e
a voz, que o chinelo "massageia e garante bem-estar"; na das 15h11, o kit de cabelo abriu com "Meu cabelo parou de cair no
banho", com "Kit para crescer cabelo" na capa. A regra da Shopee está no diretrizes_shopee_video.md: do produto de
saúde, só o que ele comprovadamente faz, e nada que o vídeo não mostra. Decisão do Claude pela P449 1 (24/12/2026):
DECISOES.md, Shopee Vídeo.
"""
import re
import unicodedata

PROMETE_SAUDE = "promete saúde ou bem-estar"
PROMETE_NO_CORPO = "promete resultado no corpo"
PROMETE_DEMAIS = "promete o que o vídeo não mostra"
PROMETE_COM_PRAZO = "promete resultado com prazo"
# A Zoeira do piso de 27/12/2026, na Fábrica, disse "Decidi enganar o proprietário do imóvel". "Parece madeira, engana todo mundo" serve.
ENGANA_ALGUEM = "faz graça de enganar alguém"
AFIRMA_SEM_PROVA = "afirma o que ninguém mostra nem diz"           # sem_prova

_CORPO = (r"(?:o|os|a|as|(?:a |o )?(?:seu|sua|meu|minha)s?) (?:corpo|p[ée]s?|m[úu]scul\w+|costas|pernas?|ombros?|pesco[çc]o|coluna"
          r"|mente|pele)")
_PELOS = r"(?:cabelos?|fios?|barba|unhas?|c[íi]lios|sobrancelhas?)"
_SEM_O_FIO = r"(?:cabelos?|barba|unhas?|c[íi]lios|sobrancelhas?)"          # o "fio mais longo" é o do aparelho
# "Chega de relógio que trava", "Cansada de sandália que machuca", "Eu: meu relógio vive descarregando": a queixa do produto dos outros
# promete que o nosso não tem o defeito (o relógio dos exemplos de 27/12/2026).
_QUEIXA = (r"(?:\b(?:chega|cans(?:ad[oa]s?|ei|ou)|basta|nada|par[ea]|parei) d[eoa]s? (?:\w+ ){1,6}que (?:\w+ ){0,3}"
           r"|\b(?:nunca mais|adeus|sem|nenhum\w*) (?:\w+ ){1,5}que (?:\w+ ){0,3}|^eu: (?:\w+ ){1,7}"
           # A pergunta que abre o vídeo: "Seu relógio descarrega rápido? Olha isso" diz que este não descarrega.
           r"|^(?:[oa]s? )?(?:seu|sua)s? (?=[^?]*\?)(?:[\w-]+ ){1,6})")
_FORMAS = r"(?:(?:o|os|a|as|no|na|ao|seu|sua|meu|minha) )?(?:corpo|busto|bumbum|cintura|barriga|seios?|silhueta|quadril|gl[úu]teos?)"
_PROMESSAS = (
    (PROMETE_SAUDE, re.compile(
        r"\bal[íi]vi\w*|\bcura(?:r|m)?\b|\bemagre\w*|\bdor(?:es)?\b(?! de cabe[çc]a)|\bbem[- ]estar\b|\bcircula[çc][ãa]o\b(?! d[eo] ar)"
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
        r"|\bimunidade\b|\bcolesterol\b|\bdiabet\w*|\bpress[ãa]o alta\b|\bdetox\b"
        # O óleo labial da amostra das 5h43 de 27/12/2026: "Pare de sofrer com a boca descamando", "Meus lábios não ressecam mais".
        r"|\b(?:boca|l[áa]bios?|pele|rosto) (?:\w+ ){0,4}(?:ressec|descam|descasc|rach)\w*|\b(?:boca|l[áa]bios?|pele) (?:\w+ ){0,2}secas?\b"
        r"|\b(?:m[ãa]os?|p[ée]s?|calcanhar(?:es)?|cotovelos?|cabelos?|couro cabeludo) (?:\w+ ){0,4}(?:ressec|descam|rachad)\w*"
        r"|\b(?:ressec|descam|rachad)\w* (?:\w+ ){0,2}(?:[dn]?[oa]s?) (?:boca|l[áa]bios?|pele|m[ãa]os?|p[ée]s?|calcanhar(?:es)?|cabelos?)\b",
        re.I)),
    (PROMETE_DEMAIS, re.compile(
        r"\bgarant(?!a [oa]s? s|a j[áa]|ir [oa]s? s)\w*|\bdurar[áa]?\b"
        r"|\bduram? (?:mais|muito|bastante|demais|anos?|meses|semanas?|dias|horas|o dia|a (?:vida|semana)|para|pra|por)\b"
        r"|\bdur[áa]ve(?:l|is)\b|\bdurabilidade\b|\bduradour\w*|\b(?:pra|para) sempre\b|"
        # "Cabe a vida inteira", na mochila de 27/12/2026, é exagero do tamanho dela, e não promessa.
        r"(?<!cabe )(?<!coube )(?<!levo )(?<!leva )(?<!levei )(?<!guardo )(?<!guarda )(?<!carrego )\b(?:a|uma) vida (?:toda|inteira)\b"
        r"|\baguentam? (?:o tranco|o uso|o dia a dia|o corre|a rotina|tudo|qualquer|pancadas?|anos|at[ée] (?!\d))"
        # O relógio de 27/12/2026: "O material resiste ao uso diário".
        r"|\bresist\w* (?:bem |muito )?(?:ao|aos|[àa]) (?:uso|dia|tempo|anos|rotina|corre)\w*"
        r"|" + _QUEIXA + r"(?:machuc|apert|cans|incomod|pinic)\w*"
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
        # O perfume de 26/12/2026 abriu com "Achei o perfume que fixa o dia todo".
        r"|\bfixa(?:m|r|ndo)? (?:\w+ ){0,2}(?:o dia|a noite|por horas|\w+ horas|na pele)\b"
        r"|\b(?:perfumes?|fragr[âa]ncias?|cheir\w+|col[ôo]nias?|aromas?|batom|maquiagem|esmalte) (?:\w+ ){0,3}fixam?\b"
        r"|\b(?:alta|boa|[óo]tima|muita|mais) fixa[çc][ãa]o\b"
        r"|\b(?:cheir\w+|perfum\w+|exala\w*|fragr[âa]ncias?|batom|maquiagem|esmalte) (?:\w+ ){0,5}"
        r"(?:o dia (?:todo|inteiro)|a noite (?:toda|inteira)|por horas|\w+ horas|n[ãa]o sai)\b"
        r"|\bhidrat\w+ (?:\w+ ){0,4}(?:o dia (?:todo|inteiro)|a noite (?:toda|inteira)|por horas|\w+ horas)\b"
        r"|\bsem (?:\w+ ){0,2}(?:derrubar|derramar|sujar|molhar) (?:\w+ )?nada\b"
        r"|\bsola (?:\w+ ){0,2}gruda\w*|\bgrud\w+ no ch[ãa]o\b"
        r"|\b(?:mesmo|nem|at[ée] (?:em|n[oa]s?|com)) (?:\w+ ){0,6}(?:molhad|[úu]mid)\w*", re.I)),
    # A palavra de tempo e de resultado é o que mais dá vídeo restrito nas lojas de vídeo (aula 137 do curso 26, 27/12/2026).
    (PROMETE_COM_PRAZO, re.compile(
        r"\bem (?:apenas |s[óo] |at[ée] |menos de |poucos |poucas )?(?:\d{1,3}|uma?|dois|duas|tr[êe]s|quatro|cinco|seis|sete|oito|dez"
        r"|quinze|vinte|trinta|poucos|poucas) (?:dias?|semanas?|m[êe]s(?:es)?|usos?|aplica[çc](?:[ãa]o|[õo]es)|lavage(?:m|ns))\b"
        r"(?! d[eao] (?:praia|viagem|f[ée]rias|folga|chuva|sol|festa|calor))"
        r"|\b(?:n[oa]|desde [oa]) (?:1[ªº]|primeir[oa]) (?:(?:uso|aplica[çc][ãa]o|lavagem)\b|(?:semana|dia)\b(?! d[eao]))"
        r"|\bresultados? (?:\w+ ){0,2}(?:r[áa]pid|imediat|vis[íi]ve|na hora)\w*", re.I)),
    (ENGANA_ALGUEM, re.compile(
        r"\b(?:engan|enrol|ludibri|mint|ment|tapei)\w* (?:\w+ ){0,2}(?:propriet[áa]ri|don[oa]s? d|locador|senhori|imobili[áa]ri|s[íi]ndic"
        r"|marido|espos[oa]|mulher|namorad|chefe|patr[ãa]o|patroa|sogr|vizinh|fiscal|pol[íi]ci|cliente|visita)\w*"
        r"|\bpass\w* a perna\b|\bcalote\w*|\bsoneg\w*|\btrapac\w*|\bfalsific\w*", re.I)),
)
# "Manchas", sozinha, é a do sofá na escova de limpar e a da pele no creme.
_DE_PASSAR_NA_PELE = re.compile(r"\b(?:cremes?|s[ée]rum|clareador\w*|sabonetes?|hidratantes?|faciai?s?|corpora(?:l|is)|axilas?"
                                r"|[íi]ntim[oa]s?|pele|rosto|esfoliantes?|protetor(?:es)? solar(?:es)?)\b", re.I)
_MANCHA = re.compile(r"\bmanch\w+", re.I)
# O que o produto faz, quando o nome dele diz: o "massageador de pescoço" pode dizer que massageia, a "calcinha sem marcar",
# que não marca o corpo, o "removedor de cravos", que tira o cravo, e a "cinta modeladora", que modela; que alivia a dor ou que
# faz o cabelo crescer, nunca.
_O_QUE_ELE_FAZ = re.compile(r"\b(massag|relax|postur|ortop[ée]d|crav|espinh|olheir|model(?=a))"
                            r"|\b(?:n[ãa]o|sem) (manch|marc|apert|encolh)", re.I)


# O que a IA costuma afirmar do produto sem ninguém ter dito nem mostrado: (o que a frase afirma, o que o nome do anúncio ou a fala do
# vídeo precisa dizer, o que a imagem precisa mostrar). O vestido de tecido fluido de 26/12/2026 abriu com "o vestido com fenda que estica".
_NUNCA = r"(?!)"
_PEDE_PROVA = tuple(tuple(re.compile(padrao, re.I) for padrao in padroes) for padroes in (
    (r"\bestic(?:a|am|ar|ando)\b|\b(?:tecido|super|bem|muito) el[áa]stic[oa]s?\b|\belasticidade\b|\bstretch\b",
     r"estic|el[áa]st|stretch|lycra|suplex|canelad|ribana|malha", r"estic|pux|el[áa]st"),
    (r"\bimperme[áa]ve(?:l|is)\b|\b[àa] prova d\W?e? ?[áa]gua\b|\bn[ãa]o (?:deixa )?(?:passa\w*|entra\w*) [áa]gua\b"
     r"|\bn[ãa]o molha por dentro\b",
     r"imperme|prova d|repele|resistente [àa] [áa]gua", r"\b[áa]gua\b|molh"),
    (r"\b(?:n[ãa]o|sem) (?:\w+ ){0,2}transpar\w+", r"transpar|forr", r"transpar"),
    (r"\bsec(?:a|am|agem) (?:\w+ ){0,2}r[áa]pid\w*", r"\bsec|\bdry|tactel|microfibra", _NUNCA),
    (r"\b(?:n[ãa]o|sem) amassa\w*|\bdispensa (?:o )?ferro\b|\bn[ãa]o precisa (?:de |passar )?ferro\b",
     r"amass|ferro|r[íi]gid", r"amass|r[íi]gid"),
    # O tecido que não cria bolinha com o uso: "Toque acetinado que não faz bolinha", num lençol dobrado (amostra de 28/12/2026).
    (r"\b(?:n[ãa]o|nunca|sem|nem) (?:\w+ ){0,2}bolinhas?\b", r"bolinha|pilling", _NUNCA),
    # O kit que não é kit: "Ganhei este kit de presente", com um blush só (amostra de 28/12/2026).
    (r"\b(?:kits?|combos?|conjuntos?)\b|\bjogos? (?:complet|inteir)[oa]s?\b",
     r"\b(?:kits?|combos?|conjuntos?|jogos?|pares|sets?|trio|dupla|dois|duas|tr[êe]s|quatro|cinco|seis)\b"
     r"|\b(?:[2-9]|[1-9]\d{1,2}) ?(?!(?:ml|cm|mm|kg|gr?|mg|mah|gb|hz|litros?|gramas?|watts?|volts?|polegadas?|metros?|andares|camadas"
     r"|bocas|velocidades|divis\w*|anos|meses|horas?|em)\b)(?:x\b|[a-zç]{2,})", _NUNCA),
    # A garrafa virada um segundo não prova que ela não vaza na bolsa: "Não vaza nada dentro da bolsa" (26/12/2026); nem o pote vazio na
    # mão: "Trava firme e nada vaza" (01/01/2027).
    (r"\b(?:n[ãa]o|nunca|nada|sem|nem) (?:\w+ ){0,2}vaz(?:a|am|ar|amentos?)\b|" + _QUEIXA + r"vaz(?:a|am|ando)\b",
     r"vaz|veda|herm[ée]tic|imperme", _NUNCA),
    # A bateria do relógio e o defeito que o dos outros teria: "Chega de relógio que descarrega rápido" (27/12/2026).
    (_QUEIXA + r"descarreg\w*|\b(?:n[ãa]o|nunca|sem) (?:\w+ )?descarreg\w*|\b(?:chega|cansad[oa]) d[eoa] (?:\w+ ){0,5}bateria\b",
     r"bateria|carreg|power|autonomia|mah\b|\bdias\b", _NUNCA),
    # A função que ninguém mostrou: "Ouço som sem o celular", com o relógio só mostrando o controle da música (27/12/2026).
    (r"\bsem (?:(?:usar|precisar d[eo]) )?(?:(?:o|a|meu|seu) )?(?:celular|telefone|internet|wi-?fi)\b(?! (?:na m[ãa]o|no bolso|por perto))"
     r"|\bn[ãa]o precis\w* (?:d[eo] )?(?:celular|telefone|internet|wi-?fi)\b",
     r"\bchip\b|\b[45]g\b|e-?sim\b|offline|sem (?:celular|internet|wi-?fi)|aut[ôo]nom|mem[óo]ria|mp3", _NUNCA),
    (_QUEIXA + r"(?:(?:trav|quebr|arrebent|rasg|fur|solt|descol|desmont|entort|desfi|empen|estrag|enferruj|desbot|encolh|deform|falh"
     r"|engui[çc]|pif)\w*|par(?:a|am) de funcionar|(?:n[ãa]o|nem) (?:dur|funcion|aguent|prest)\w*|dur(?:a|am) pouco)"
     r"|\b(?:n[ãa]o|nunca|sem) (?:\w+ )?(?:arrebent\w+|descol\w+|desmont\w+|entort\w+|desfi(?:a|am|ar)|empen\w+)\b",
     r"trav|quebr|arrebent|rasg|\bfur|solt|descol|entort|desfi|empen|deform|enferruj|desbot|encolh|resist|refor[çc]|inquebr|inox"
     r"|dur[áa]ve", _NUNCA),
    (r"\b(?:gelad|quent|fri|fres[cq]|temperatura)\w* (?:\w+ ){0,4}"
     r"(?:o dia (?:todo|inteiro)|a noite (?:toda|inteira)|por horas|\w+ horas)\b",
     r"\bhoras?\b|\d ?h\b|dia (?:todo|inteiro)", _NUNCA),
))
# As palavras do material e do que se compra por causa delas: só com a mesma palavra no nome do anúncio, na fala ou no que a imagem mostra.
_SO_COM_A_PALAVRA = re.compile(r"\b(leg[íi]tim|hipoal|antial|antibac|antimof|antiodor|uv|algod|linho|couro|inox|viscose|bambu"
                               r"|silicon|refor[çc](?=ad)|(?<!quem )resist(?=em?\b|ent|[êe]nc))\w*", re.I)


def _sem_acento(texto):
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()


def sem_prova(texto, dito="", visto="", a_imagem_confere=False):
    """
    AFIRMA_SEM_PROVA quando o texto afirma do produto o que nem o nome do anúncio nem a fala do vídeo (dito) dizem, nem a imagem (visto, o
    que a IA vê nele) mostra; "" quando serve. a_imagem_confere: a frase ainda passa pelos quadros do vídeo na hora dela, e aqui só não
    vai a que imagem nenhuma prova (que seca rápido, que fica gelado o dia todo, o material).
    """
    provas = _sem_acento(f"{dito} {visto}")
    if any(_sem_acento(achado.group(1)) not in provas for achado in _SO_COM_A_PALAVRA.finditer(texto or "")):
        return AFIRMA_SEM_PROVA
    return AFIRMA_SEM_PROVA if any(
        afirma.search(texto or "") and not no_dito.search(dito or "") and not no_visto.search(visto or "")
        for afirma, no_dito, no_visto in _PEDE_PROVA if not a_imagem_confere or no_visto.pattern == _NUNCA) else ""


def _faz(texto):
    return {(achado.group(1) or achado.group(2)).lower().replace("é", "e") for achado in _O_QUE_ELE_FAZ.finditer(texto or "")}


def promessa(texto, nome=""):
    """O porquê fixo (o de cada linha de _PROMESSAS) do texto que promete; "" quando serve. nome: o do produto."""
    pode = _faz(nome)
    for porque, padrao in _PROMESSAS:
        if any(not _faz(achado.group()) & pode for achado in padrao.finditer(texto or "")):
            return porque
    return PROMETE_NO_CORPO if _MANCHA.search(texto or "") and _DE_PASSAR_NA_PELE.search(nome or "") else ""

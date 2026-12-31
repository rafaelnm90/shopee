"""
As datas do comércio do ano que têm produtos próprios (a Volta às Aulas, a Páscoa, o Natal), e o que as pessoas procuram em cada uma, e
o clima de cada estação, que também muda o que se procura: o ventilador no verão, o cobertor no inverno.

A escolha do vídeo dá preferência ao produto da próxima data (robo_shopee_video, P310 1 e P460 2). Com as PALAVRAS de cada uma, a
conta do Espião procura vídeos desses produtos nos grupos (videos_da_epoca), e um achadinho por dia é um deles (bot_mestre). E a
hashtag de uma data longe não vai no título (assistente_shopee_video, fora_da_hora).

As datas de promoção geral (a Black Friday, o 11.11, o Dia do Consumidor) ficam de fora: nelas, todo produto vende.
A estação entra nos mesmos lugares, com menos peso do que a data. Decisões: DECISOES.md, Shopee Vídeo.
"""
import re
import unicodedata
from datetime import date, datetime, timedelta

from fuso import fuso_horario

# A preferência da escolha começa DIAS_DA_EPOCA dias antes da data e acaba PARA_ANTES_DA_EPOCA dias antes dela (22/12, no Natal):
# mais perto, quem compra já recebe depois, e a data seguinte entra no lugar. Escolha do Rafael (26/11 e 23/12/2026, P310 1 e P460 2).
DIAS_DA_EPOCA = 30
PARA_ANTES_DA_EPOCA = 3
# A procura começa antes da preferência, para os vídeos já estarem na fila no 1º dia dela.
DIAS_DA_BUSCA = 40
# As festas de um dia: o produto que só serve para elas não vende depois. A mochila e a roupa junina seguem vendendo por semanas.
FESTAS_DE_UM_DIA = {"Ano Novo", "Carnaval", "Páscoa", "Halloween", "Natal"}
DIAS_DEPOIS_DA_FESTA = 15
# De cada data, (o que procurar na Shopee, o que procurar nas legendas dos grupos): na legenda, a palavra que as pessoas escrevem.
PALAVRAS = {
    "Ano Novo": (("vestido branco", "vestido branco"), ("conjunto branco feminino", "conjunto branco"),
                 ("camisa branca masculina", "camisa branca"), ("jogo de taças", "taças"), ("decoração ano novo", "ano novo")),
    "Volta às Aulas": (("mochila escolar", "mochila"), ("estojo escolar", "estojo"), ("lancheira térmica", "lancheira"),
                       ("caderno inteligente", "caderno"), ("canetas coloridas", "canetas"), ("lápis de cor", "lápis de cor"),
                       ("garrafa infantil", "garrafinha"), ("kit material escolar", "material escolar"),
                       ("tênis infantil escolar", "tênis infantil"), ("etiquetas escolares", "etiquetas")),
    "Carnaval": (("fantasia carnaval", "fantasia"), ("glitter corporal", "glitter"), ("tiara carnaval", "tiara"),
                 ("pochete", "pochete"), ("body feminino", "body"), ("acessórios carnaval", "carnaval")),
    "Dia da Mulher": (("kit presente feminino", "presente"), ("necessaire feminina", "necessaire"), ("kit maquiagem", "maquiagem"),
                      ("colar feminino", "colar"), ("bolsa feminina", "bolsa feminina")),
    "Páscoa": (("forma ovo de páscoa", "ovo de páscoa"), ("coelho de páscoa", "coelho"), ("cesta de páscoa", "páscoa"),
               ("embalagem ovo de páscoa", "embalagem"), ("decoração páscoa", "decoração")),
    "Dia das Mães": (("presente dia das mães", "dia das mães"), ("robe feminino", "robe"), ("porta joias", "porta joias"),
                     ("caneca mãe", "caneca"), ("kit presente feminino", "presente")),
    "Dia dos Namorados": (("presente namorados", "namorados"), ("pijama casal", "casal"), ("caneca casal", "caneca"),
                          ("luminária romântica", "luminária"), ("kit presente namorado", "presente")),
    "Festa Junina": (("vestido junino", "junino"), ("camisa xadrez", "xadrez"), ("chapéu de palha", "chapéu de palha"),
                     ("decoração festa junina", "festa junina")),
    "Dia dos Pais": (("presente dia dos pais", "dia dos pais"), ("kit churrasco", "churrasco"),
                     ("carteira masculina", "carteira masculina"), ("relógio masculino", "relógio masculino"),
                     ("barbeador elétrico", "barbeador"), ("kit ferramentas", "ferramentas")),
    "Dia das Crianças": (("brinquedo infantil", "brinquedo"), ("boneca", "boneca"), ("carrinho controle remoto", "carrinho"),
                         ("blocos de montar", "blocos de montar"), ("brinquedo educativo", "educativo"), ("massinha", "massinha")),
    "Halloween": (("fantasia halloween", "fantasia"), ("decoração halloween", "halloween"), ("máscara halloween", "máscara"),
                  ("abóbora halloween", "abóbora")),
    "Natal": (("pisca pisca natal", "pisca"), ("árvore de natal", "árvore de natal"), ("enfeite de natal", "natal"),
              ("guirlanda natal", "guirlanda"), ("papai noel", "papai noel"), ("toalha de mesa natal", "toalha de mesa")),
}
# O clima, pedido do Rafael (30/12/2026): "vender agasalho antes do frio" e "sunga antes do calor". O outono já vende o frio, e a
# primavera, o calor. O dia em que cada estação começa varia um pouco de um ano para o outro. De cada uma, o que ela pede e o que é do
# clima contrário, para a pergunta à IA de cada produto (robo_shopee_video.PROMPT_DO_CLIMA).
COMECO_DAS_ESTACOES = (((3, 20), "Outono"), ((6, 21), "Inverno"), ((9, 22), "Primavera"), ((12, 21), "Verão"))
_DO_CALOR = "a sunga, o biquíni, a piscina, a boia, a roupa de praia, o ventilador"
_DO_FRIO = "o cobertor, o edredom, o aquecedor, o agasalho, a touca, a meia térmica"
NO_CLIMA = {
    "Verão": ("o calor (a praia, a piscina, a sunga, o biquíni, a roupa leve, o chinelo, os óculos de sol, o ventilador, a bebida "
              "gelada, os mosquitos, a chuva)", _DO_FRIO),
    "Outono": ("o outono e o frio que vem aí (a jaqueta, o moletom, a bota, a manta, o cobertor, o aquecedor, a bebida quente)", _DO_CALOR),
    "Inverno": ("o frio (o agasalho, o cobertor, o edredom, o aquecedor, a touca, a meia térmica, a pantufa, a bebida quente, o ar seco)",
                _DO_CALOR),
    "Primavera": ("a primavera e o calor que vem aí (as flores, o jardim, a roupa leve, a sunga, o biquíni, a piscina, o ventilador, os "
                  "óculos de sol)", _DO_FRIO)}
# E as palavras de cada estação, como as das datas.
PALAVRAS_DO_CLIMA = {
    "Verão": (("ventilador", "ventilador"), ("climatizador de ar", "climatizador"), ("sunga", "sunga"), ("biquíni", "biquíni"),
              ("saída de praia", "saída de praia"), ("piscina inflável", "piscina"), ("boia de piscina", "boia"),
              ("cooler térmico", "cooler"), ("garrafa térmica", "garrafa térmica"), ("óculos de sol", "óculos de sol"),
              ("chapéu de praia", "chapéu"), ("cadeira de praia", "cadeira de praia"), ("chinelo", "chinelo"),
              ("vestido de verão", "vestido leve"), ("raquete elétrica mosquito", "mosquito"), ("guarda chuva", "guarda-chuva")),
    "Outono": (("jaqueta feminina", "jaqueta"), ("jaqueta masculina", "jaqueta masculina"), ("casaco feminino", "casaco"),
               ("moletom", "moletom"), ("cardigan", "cardigan"), ("bota feminina", "bota"), ("pijama de frio", "pijama"),
               ("manta para sofá", "manta"), ("cobertor", "cobertor"), ("meia térmica", "meia térmica"), ("aquecedor", "aquecedor"),
               ("tapete felpudo", "felpudo"), ("chaleira elétrica", "chaleira")),
    "Inverno": (("cobertor", "cobertor"), ("edredom", "edredom"), ("lençol térmico", "lençol térmico"), ("aquecedor", "aquecedor"),
                ("casaco feminino", "casaco"), ("jaqueta masculina", "jaqueta"), ("moletom", "moletom"), ("blusa térmica", "térmica"),
                ("meia térmica", "meia térmica"), ("pantufa", "pantufa"), ("touca", "touca"), ("luva de inverno", "luvas"),
                ("pijama de frio", "pijama"), ("umidificador de ar", "umidificador"), ("chaleira elétrica", "chaleira")),
    "Primavera": (("vestido floral", "floral"), ("vaso de planta", "vaso"), ("kit jardinagem", "jardinagem"),
                  ("mangueira de jardim", "mangueira"), ("sunga", "sunga"), ("biquíni", "biquíni"), ("ventilador", "ventilador"),
                  ("climatizador de ar", "climatizador"), ("piscina inflável", "piscina"), ("óculos de sol", "óculos de sol"),
                  ("sandália feminina", "sandália"), ("garrafa térmica", "garrafa térmica"), ("cooler térmico", "cooler"),
                  ("chinelo", "chinelo")),
}
# Como cada data aparece numa hashtag, sem acento e sem espaço: em 26/12/2026, um vídeo foi com #diadasmaes.
NAS_HASHTAGS = {
    "Ano Novo": r"anonovo|reveillon|viradadoano", "Volta às Aulas": r"voltaas?aulas?", "Carnaval": r"carnaval",
    "Dia da Mulher": r"dia(?:internacional)?das?mulher", "Páscoa": r"pascoa", "Dia das Mães": r"dias?das?mae",
    "Dia dos Namorados": r"dias?dos?namorad", "Festa Junina": r"festas?junina|saojoao|arraia", "Dia dos Pais": r"dias?dos?pa(?:i|is)$",
    "Dia das Crianças": r"dias?das?crianca", "Halloween": r"halloween|diadasbruxas", "Natal": r"natal(?!i[ae]|idade)|natalin[oa]|papainoel"}
DIAS_ANTES_NA_HASHTAG = 45
# E como as festas de um dia aparecem num texto corrido, sem acento.
NOS_TEXTOS = {"Ano Novo": r"\bano novo\b|\breveillon\b|\bvirada do ano\b", "Carnaval": r"\bcarnaval\b", "Páscoa": r"\bpascoa\b",
              "Halloween": r"\bhalloween\b|\bdia das bruxas\b", "Natal": r"\bnatal\b|\bnatalin[oa]s?\b|\bpapai noel\b"}


def _hoje(agora=None):
    agora = agora or datetime.now(fuso_horario)
    return agora.date() if isinstance(agora, datetime) else agora


def _pascoa(ano):
    """O domingo de Páscoa do ano, pelo cálculo do calendário gregoriano."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    dias = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * dias) // 451
    mes, dia = divmod(h + dias - 7 * m + 114, 31)
    return date(ano, mes, dia + 1)


def _domingo_do_mes(ano, mes, qual):
    """O qual-ésimo domingo do mês (o Dia das Mães e o Dia dos Pais)."""
    primeiro = date(ano, mes, 1)
    return primeiro + timedelta(days=(6 - primeiro.weekday()) % 7 + 7 * (qual - 1))


def datas_do_comercio(ano):
    """As datas do comércio do ano que têm produtos próprios, [(data, nome)], da primeira para a última (P310 1)."""
    pascoa, fevereiro = _pascoa(ano), date(ano, 2, 1)
    return sorted([(date(ano, 1, 1), "Ano Novo"),
                   (fevereiro + timedelta(days=(7 - fevereiro.weekday()) % 7), "Volta às Aulas"),
                   (pascoa - timedelta(days=47), "Carnaval"),
                   (date(ano, 3, 8), "Dia da Mulher"),
                   (pascoa, "Páscoa"),
                   (_domingo_do_mes(ano, 5, 2), "Dia das Mães"),
                   (date(ano, 6, 12), "Dia dos Namorados"),
                   (date(ano, 6, 24), "Festa Junina"),
                   (_domingo_do_mes(ano, 8, 2), "Dia dos Pais"),
                   (date(ano, 10, 12), "Dia das Crianças"),
                   (date(ano, 10, 31), "Halloween"),
                   (date(ano, 12, 25), "Natal")])


def _entre(hoje, de, ate):
    """[(data, nome)] das datas do comércio de de a ate dias depois de hoje."""
    return [(data, nome) for data, nome in datas_do_comercio(hoje.year) + datas_do_comercio(hoje.year + 1)
            if de <= (data - hoje).days <= ate]


def proxima_epoca(agora=None):
    """(data, nome) da próxima data do comércio, de PARA_ANTES_DA_EPOCA a DIAS_DA_EPOCA dias, ou None (P310 1 e P460 2)."""
    return next(iter(_entre(_hoje(agora), PARA_ANTES_DA_EPOCA, DIAS_DA_EPOCA)), None)


def epocas_da_busca(agora=None):
    """[(data, nome)] das datas de que já vale procurar vídeos, de PARA_ANTES_DA_EPOCA a DIAS_DA_BUSCA dias, a mais perto antes."""
    return _entre(_hoje(agora), PARA_ANTES_DA_EPOCA, DIAS_DA_BUSCA)


def estacao(agora=None):
    """(o último dia dela, o nome) da estação de agora no Brasil: em janeiro, (19/03, "Verão")."""
    hoje = _hoje(agora)
    comecos = [(date(ano, *dia), nome) for ano in range(hoje.year - 1, hoje.year + 2) for dia, nome in COMECO_DAS_ESTACOES]
    seguinte = next(posicao for posicao, (comeco, _nome) in enumerate(comecos) if comeco > hoje)
    return comecos[seguinte][0] - timedelta(days=1), comecos[seguinte - 1][1]


def ate_quando(data, nome):
    """O último dia em que o produto da data ou da estação ainda vale: o da estação vende até o fim dela (estacao)."""
    return data if nome in NO_CLIMA else data - timedelta(days=PARA_ANTES_DA_EPOCA)


def festas_que_passaram(agora=None):
    """[(data, nome)] das festas de um dia que já passaram (o dia dela conta), há até DIAS_DEPOIS_DA_FESTA dias."""
    hoje = _hoje(agora)
    return [(data, nome) for data, nome in datas_do_comercio(hoje.year - 1) + datas_do_comercio(hoje.year)
            if nome in FESTAS_DE_UM_DIA and 0 <= (hoje - data).days <= DIAS_DEPOIS_DA_FESTA]


def fora_da_hora(hashtag, agora=None):
    """A hashtag (sem acento) fala de uma data do comércio que não é hoje nem nos próximos DIAS_ANTES_NA_HASHTAG dias?"""
    limpa = re.sub(r"[^a-z]", "", hashtag)
    dela = {nome for nome, padrao in NAS_HASHTAGS.items() if re.search(padrao, limpa)}
    return bool(dela) and not dela & {nome for _data, nome in _entre(_hoje(agora), 0, DIAS_ANTES_NA_HASHTAG)}


def festa_fora_da_hora(texto, agora=None):
    """
    A festa de um dia de que o texto (sem as hashtags) fala e que já passou ou ainda está longe, ou "": os potes com "Feliz Natal" escrito,
    com o anúncio que só diz "Pote de Vidro", quase foram ao grupo dos amigos em 28/12/2026. O dia dela já conta como passado.
    """
    limpo = unicodedata.normalize("NFKD", (texto or "").split("#")[0]).encode("ascii", "ignore").decode().lower()
    perto = {nome for _data, nome in _entre(_hoje(agora), 1, DIAS_ANTES_NA_HASHTAG)}
    return next((nome for nome, padrao in NOS_TEXTOS.items() if nome not in perto and re.search(padrao, limpo)), "")


def _palavras(nome):
    return PALAVRAS.get(nome) or PALAVRAS_DO_CLIMA.get(nome) or ()


def na_shopee(nome):
    """O que procurar na Shopee para a data ou a estação, na ordem de PALAVRAS e PALAVRAS_DO_CLIMA."""
    return [busca for busca, _legenda in _palavras(nome)]


def nas_legendas(nome):
    """O que procurar nas legendas dos grupos para a data ou a estação, sem repetir."""
    return list(dict.fromkeys(legenda for _busca, legenda in _palavras(nome)))

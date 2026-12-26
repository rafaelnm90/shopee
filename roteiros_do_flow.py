"""
Os roteiros da propaganda de TV que o robô pede ao Google Flow, para um vídeo de IA não sair igual ao outro.

Desde a P269 3, todo vídeo de IA do robô é uma propaganda de 8 s, e todas tinham os mesmos três momentos: o produto surge, alguém usa e
o produto sozinho no fim. O Rafael reparou (25/12/2026, 12h45): "não quero que mude o que a gente estava fazendo com o prompt daquele
vídeo, mas ele pode ser utilizado junto, aleatorizado entre esse prompt e o outro". O roteiro de sempre (DE_SEMPRE) fica com o pedido
que tinha, letra por letra, e os outros entram ao lado dele, sorteados: cada um tem os planos dele, a luz que a IA escolhe entre três
sorteadas, uma voz do locutor e uma trilha. As regras do produto, da pessoa e da fala são as mesmas em todos.

O pedido ao Flow guarda 1.000 letras, e as frases de sempre (a câmera de cinema, o locutor, a trilha, as regras) enchiam mais de 700: aos
planos sobrava pouco, e os vídeos se pareciam também por isso. Nos roteiros novos, a IA escreve só os planos, e o servidor põe o resto,
curto (prompt).

O do Reel que ele mandou (STORYBOARD, uma imagem só com as cenas: storyboard_do_flow) está no sorteio com os outros desde a P471 1
(25/12/2026), depois da amostra do vestido; STORYBOARD_NO_SORTEIO o tira.

E o do espelho (ESPELHO), só na roupa, no calçado e na bolsa que a pessoa leva no corpo: ela se filma no espelho, com o celular na frente do
rosto, como quem mostra a compra para uma amiga (no_que_se_veste). Fora do sorteio até a amostra ser vista (ESPELHO_NO_SORTEIO).

Só dados e sorteio: nada aqui fala com a IA, com o celular ou com o banco.

Usado por: flow_shopee_video (o pedido e o aviso), robo_shopee_video (o sorteio, uma vez por vídeo) e painel_shopee_video (a tela do
Vídeo de IA ✨). DECISOES.md, Shopee Vídeo.
"""
import random
import re

DE_SEMPRE, STORYBOARD = "de_sempre", "storyboard"
STORYBOARD_NO_SORTEIO = True

# "nome": como o aviso e o rascunho o chamam; "foto": os planos no vídeo que sai da foto do anúncio (só o produto); "pessoa": no que sai
# da imagem da pessoa com o produto, que é o primeiro quadro; "ingles": o que o pedido ao Flow diz do jeito dele.
ROTEIROS = {
    DE_SEMPRE: {"nome": "o de sempre: o produto surge, alguém usa e ele sozinho no fim"},
    "de_perto": {
        "nome": "de perto para longe",
        "foto": "começa bem de perto num detalhe do produto (o tecido, a costura, o acabamento, o brilho), e a câmera recua devagar até "
                "mostrar ele inteiro, no lugar onde se usa; depois, outro detalhe de perto; e, no fim, ele inteiro de novo",
        "pessoa": "da imagem, a câmera chega devagar até um detalhe do produto bem de perto; num corte, outro detalhe dele, com a pessoa "
                  "usando; e a câmera recua até mostrar os dois inteiros",
        "ingles": "Extreme close-ups of the product, then a slow pull back that reveals it whole"},
    "sem_corte": {
        "nome": "um plano só, sem corte",
        "foto": "um plano só, sem nenhum corte: a câmera anda devagar em volta do produto, no lugar onde se usa, com a luz correndo por "
                "ele, e termina de frente, com ele inteiro no meio do quadro",
        "pessoa": "um plano só, sem nenhum corte: a câmera anda devagar em volta da pessoa usando o produto e termina mais perto dele",
        "ingles": "One continuous take, no cuts, slow camera orbit"},
    "o_dia_passa": {
        "nome": "o dia passando em volta do produto",
        "foto": "o produto parado no lugar onde se usa, sempre no mesmo quadro, e o dia passando em volta dele: a luz da manhã entra pela "
                "janela, vira o dourado do fim da tarde e acaba na luz quente da noite; no meio, um detalhe dele de perto",
        "pessoa": "a mesma pessoa e o mesmo lugar em dois momentos: de manhã, começando a usar o produto, e no fim da tarde, ainda com "
                  "ele, com a luz dourada",
        "ingles": "Time passes in the same spot, from soft morning light to golden late-afternoon light"},
    "tres_lugares": {
        "nome": "o mesmo produto em três lugares",
        "foto": "o produto parado no meio do quadro, sempre do mesmo tamanho, e o lugar trocando em volta dele a cada corte: três lugares "
                "da casa ou da rua em que ele faz sentido, com ele idêntico nos três",
        "pessoa": "a mesma pessoa, com a mesma roupa e o produto, em três lugares em que ele faz sentido, um corte para cada um, sempre no "
                  "mesmo enquadramento",
        "ingles": "Match cuts: same framing and size while the place around changes three times"},
    "vida_real": {
        "nome": "um pedacinho do dia a dia",
        "foto": "um momento de verdade, como quem usa o produto todo dia: as mãos chegam nele e o usam num gesto só, com a câmera "
                "acompanhando o gesto de perto; depois, o lugar pronto, com ele em uso; e, no fim, ele inteiro",
        "pessoa": "um momento de verdade do dia da pessoa: ela usa o produto num gesto só, como faz todo dia, com a câmera na mão "
                  "acompanhando de perto; depois, ela segue o dia, satisfeita, com ele",
        "ingles": "Documentary-style everyday moment, natural handheld camera following one simple gesture"},
}
# O do espelho é o jeito que o professor da aula 78 do curso 26 (26/12/2026) mais usa para roupa: o produto inteiro, no corpo, e o celular
# tapando o rosto, onde a IA de vídeo mais erra (a boca, os olhos). A imagem é a de um vídeo de celular, e não a de um comercial, e a voz é
# a de quem aparece. Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
ESPELHO = "espelho"
ESPELHO_NO_SORTEIO = False
UMA_VEZ_EM = 2                          # dos vídeos em que ele serve
DE_VESTIR = {
    ESPELHO: {
        "nome": "se filmando no espelho",
        "pessoa": "um plano só, sem nenhum corte, com a câmera do celular da pessoa quase parada: ela se filma no espelho de corpo "
                  "inteiro, com o celular na frente do rosto o tempo todo, vira devagar de lado para mostrar o caimento do produto, volta "
                  "de frente e dá um passo para mais perto do espelho",
        "ingles": "One continuous take, a real mirror video filmed by the person on a smartphone"},
}
LUZES_DO_ESPELHO = ("manha", "tarde", "clara")
VOZES_DE = {"mulher": ("mulher_calma", "mulher_animada"), "homem": ("homem_grave", "homem_jovem")}
# (como o aviso diz, o que vai no pedido, em inglês). O dia que passa já traz a luz dele.
LUZES = {
    "manha": ("luz da manhã", "soft morning sunlight"),
    "tarde": ("fim de tarde dourado", "golden late-afternoon sun, long shadows"),
    "noite": ("noite aconchegante", "cozy evening, warm lamps"),
    "clara": ("tudo claro", "bright airy daylight, light tones"),
    "contraste": ("fundo escuro e luz de lado", "dramatic side light, dark elegant background"),
}
VOZES = {
    "homem_grave": ("homem de voz grave", "deep warm male voice"),
    "mulher_calma": ("mulher de voz calma", "warm calm female voice"),
    "mulher_animada": ("mulher animada", "young cheerful female voice"),
    "homem_jovem": ("homem jovem", "young relaxed male voice"),
}
TRILHAS = {
    "violao": ("violão", "soft acoustic guitar"),
    "piano": ("piano", "gentle warm piano"),
    "pop": ("pop leve", "light upbeat modern pop"),
    "bossa": ("bossa nova", "mellow bossa nova guitar"),
    "batida": ("batida calma", "smooth minimal electronic beat"),
    "cordas": ("cordas de cinema", "warm cinematic strings"),
}
COM_A_LUZ_DELE = ("o_dia_passa",)
# Quantos vídeos seguidos não repetem cada parte, quantas luzes vão à IA e quantos sorteios o banco guarda.
SEM_REPETIR = {"roteiro": 3, "luz": 2, "voz": 1, "trilha": 2}
LUZES_PARA_A_IA, LEMBRADOS = 3, 12

# O trecho do pedido de sempre que conta os planos (PEDIDO_DA_PROPAGANDA, em flow_shopee_video): os dos outros entram no lugar dele.
PLANOS_DE_SEMPRE = (
    "Os planos: a revelação do produto (por exemplo, a luz acendendo sobre ele num fundo escuro); o "
    "produto em uso num lugar bonito e real do Brasil (se aparecer alguém, só de passagem, de lado ou de costas, ou só "
    "as mãos, sem falar e sem olhar para a câmera); e, no fim, o produto sozinho no centro do quadro, como o plano "
    "final de um comercial.")
# O número de planos e os cortes são os do roteiro: o "plano só, sem corte" não pode ler antes que são 2 ou 3 com cortes.
OS_CORTES = re.compile(r"(?:o produto em )?2 ou 3 planos de cinema ligados por cortes limpos, ")
QUEM_PASSA = " Se aparecer alguém, só de passagem, de lado ou de costas, ou só as mãos, sem falar e sem olhar para a câmera."
FIM_DO_ROTEIRO = "os planos e o fim são os do roteiro abaixo"
RESPONDA = "Responda só com um JSON"
DO_PROMPT = (
    "- prompt: em inglês, até 60 palavras, só os planos do roteiro deste comercial, na ordem, com o que se vê e o movimento da câmera em "
    "cada um; {o_que_se_ve}. Sem a fala do locutor e sem dizer nada de voz, de música, da duração, do formato ou da qualidade da imagem: "
    "o robô acrescenta.\n")
NA_FOTO = "o produto da foto, idêntico (mesma forma, cor, material, tamanho, quantidade e detalhes) e bem à vista em todos"
NA_IMAGEM = "a pessoa da imagem e o produto, idêntico ao da foto do anúncio (mesma forma, cor, material e detalhes), bem à vista em todos"
DA_FALA = (
    "- fala: tudo o que o locutor fala, em português do Brasil, como vai sair no vídeo: 2 frases curtas com até {palavras} palavras ao "
    "todo, a vantagem que se vê no produto e o slogan com a chamada para comprar (por exemplo: \"Na medida certa, onde você quiser. "
    "Garanta a sua.\").\n")
DA_LUZ = "- luz: a que mais combina com o produto e com o lugar, só a palavra, entre estas: {luzes}.\n"
# O pedido de sempre manda a IA escrever a dicção clara no prompt; nos novos, ela já vai no LOCUTOR.
DA_DICCAO = re.compile(r", e o prompt \(e a continuação, quando tem\) pede em inglês a dicção clara: [^.]*\.")

# O fim do pedido ao Flow nos roteiros novos: o mesmo que as frases de sempre dizem (flow.PLANOS_DO_PRODUTO, flow.BOCA_FECHADA), curto.
O_PRODUTO = "Exactly the product from the photo in every shot, never floating in the air"
NO_CORPO = "The same person wears the exact item from the photo in every shot, same cut, print and color, never on a hanger"
BOCA_FECHADA, NINGUEM_FALA = "The person keeps lips closed, no one speaks on camera", "No one speaks on camera"
COMERCIAL = "Premium photorealistic TV commercial, cinema camera, shallow depth of field"
DE_CELULAR = "Photorealistic smartphone video, natural light, real home, no studio look"
CELULAR_NO_ROSTO = "The phone covers the face the whole time, no one speaks on camera"
LOCUTOR = "Off-screen Brazilian announcer, {voz}, unhurried, clear diction, done by second 6: \"{fala}\""
QUEM_SE_FILMA = "Voice-over in Brazilian Portuguese, {voz}, like telling a friend, unhurried, clear diction, done by second 6: \"{fala}\""
# O começo do pedido à IA descreve o comercial de TV; no espelho, é um vídeo de celular.
CARA_DE_TV = re.compile(r"com cara de propaganda de TV de verdade.*?travelling\)\. ", re.S)
CARA_DE_CELULAR = ("com cara de vídeo de celular de verdade, gravado em casa pela própria pessoa no espelho, e não de comercial nem de "
                   "vídeo feito por IA. ")
SEM_TEXTO = "No text, no subtitles, no logo"


def _sorteada(opcoes, usadas, sorteio):
    return sorteio.choice([opcao for opcao in opcoes if opcao not in usadas] or list(opcoes))


def sortear(ultimas=(), sorteio=random, roteiro=""):
    """
    O roteiro do próximo vídeo de IA, sem repetir os últimos: {"roteiro"} no DE_SEMPRE, com o pedido que ele sempre teve, e, nos outros,
    também "voz", "trilha" e as "luzes" de que a IA escolhe uma (com_a_luz). ultimas: os dos vídeos já gerados, o mais novo no fim.
    roteiro: esse, sem o sorteio dele (as amostras).
    """
    def usadas(parte):
        return [variacao.get(parte) for variacao in list(ultimas)[-SEM_REPETIR[parte]:]]
    opcoes = [*ROTEIROS, *([STORYBOARD] if STORYBOARD_NO_SORTEIO else [])]
    variacao = {"roteiro": roteiro or _sorteada(opcoes, usadas("roteiro"), sorteio)}
    if not muda(variacao):
        return variacao
    if variacao["roteiro"] not in COM_A_LUZ_DELE:
        luzes = [luz for luz in LUZES if luz not in usadas("luz")]
        variacao["luzes"] = sorteio.sample(luzes, min(LUZES_PARA_A_IA, len(luzes)))
    return dict(variacao, voz=_sorteada(VOZES, usadas("voz"), sorteio), trilha=_sorteada(TRILHAS, usadas("trilha"), sorteio))


def no_que_se_veste(variacao, ultimas=(), sexo="", sorteio=random):
    """
    O roteiro do vídeo em que a pessoa leva o produto no corpo: em 1 de cada UMA_VEZ_EM, o do espelho, na voz de quem aparece (sexo:
    "mulher" ou "homem"), nunca perto de outro igual; nos outros, a variacao já sorteada. Com ESPELHO_NO_SORTEIO desligado, sempre ela.
    """
    perto = [ultima.get("roteiro") for ultima in list(ultimas)[-SEM_REPETIR["roteiro"]:]]
    if not ESPELHO_NO_SORTEIO or ESPELHO in perto or sorteio.randrange(UMA_VEZ_EM):
        return variacao
    return do_espelho(ultimas, sexo, sorteio)


def do_espelho(ultimas=(), sexo="", sorteio=random):
    """A variação do espelho: a luz de casa, a voz de quem aparece e a trilha, sem repetir as dos últimos quando dá."""
    def outra(opcoes, parte):
        return _sorteada(opcoes, [ultima.get(parte) for ultima in list(ultimas)[-SEM_REPETIR[parte]:]], sorteio)
    return {"roteiro": ESPELHO, "luz": outra(LUZES_DO_ESPELHO, "luz"), "voz": outra(VOZES_DE.get(sexo) or tuple(VOZES), "voz"),
            "trilha": outra(tuple(TRILHAS), "trilha")}


def no_espelho(variacao):
    return (variacao or {}).get("roteiro") == ESPELHO


def _roteiro(variacao):
    """Os textos do roteiro da variação; {} no que não tem (o storyboard, um nome que saiu daqui)."""
    chave = (variacao or {}).get("roteiro")
    return ROTEIROS.get(chave) or DE_VESTIR.get(chave) or {}


def muda(variacao):
    """O roteiro sorteado muda o pedido? O de sempre e o do storyboard, que tem o pedido dele, não."""
    return bool(_roteiro(variacao)) and variacao["roteiro"] != DE_SEMPRE


def com_a_luz(variacao, escolhida):
    """O sorteio com a luz que a IA escolheu entre as "luzes" dele; sem uma delas na resposta, a primeira."""
    if not (variacao or {}).get("luzes"):
        return variacao
    escolhida = str(escolhida or "").strip().lower()
    luz = escolhida if escolhida in variacao["luzes"] else variacao["luzes"][0]
    return {**{campo: valor for campo, valor in variacao.items() if campo != "luzes"}, "luz": luz}


def _com_as_linhas(pedido, o_que_se_ve, palavras, luzes=()):
    """O pedido à IA com as linhas do prompt e da fala dos roteiros novos (e, com as luzes, a da luz) no lugar das de sempre."""
    novas = DO_PROMPT.format(o_que_se_ve=o_que_se_ve)
    pedido = OS_CORTES.sub("", pedido, count=1)
    if luzes:
        novas += DA_LUZ.format(luzes=", ".join(f'"{luz}" ({LUZES[luz][0]})' for luz in luzes))
        pedido = pedido.replace('"cena": "..."}}', '"luz": "...", "cena": "..."}}', 1)
    pedido = DA_DICCAO.sub(".", re.sub(r"- prompt: [^\n]*\n", lambda _: novas, pedido, count=1))
    return re.sub(r"- fala: [^\n]*\n", lambda _: DA_FALA.format(palavras=palavras), pedido, count=1)


def no_pedido_da_foto(pedido, variacao, palavras):
    """O pedido à IA da propaganda que sai da foto do anúncio, com o roteiro sorteado; no de sempre, fica como é."""
    if not muda(variacao) or no_espelho(variacao):          # o espelho é só da imagem da pessoa
        return pedido
    planos = f"Os planos deste comercial: {_roteiro(variacao)['foto']}.{QUEM_PASSA}"
    return _com_as_linhas(pedido.replace(PLANOS_DE_SEMPRE, planos), NA_FOTO, palavras, variacao.get("luzes") or ())


def no_pedido_da_pessoa(pedido, variacao, palavras):
    """O pedido à IA da propaganda que sai da imagem da pessoa com o produto, com o roteiro sorteado; no de sempre, fica como é."""
    if not muda(variacao):
        return pedido
    roteiro = f"O roteiro deste comercial: {_roteiro(variacao)['pessoa']}. "
    if no_espelho(variacao):
        pedido = CARA_DE_TV.sub(CARA_DE_CELULAR, pedido, count=1)
    pedido = pedido.replace("{fim}", FIM_DO_ROTEIRO).replace(RESPONDA, roteiro + RESPONDA, 1)
    return _com_as_linhas(pedido, NA_IMAGEM, palavras)


def prompt(planos, fala, variacao, com_pessoa=False, no_corpo=False, letras=1000):
    """
    O pedido ao Flow num dos roteiros novos: os planos que a IA escreveu e, sempre inteiro, o que o servidor põe no fim: o jeito do
    roteiro, a luz, as regras do produto e da boca fechada, a fala na voz sorteada e a trilha. O que passar das letras sai dos planos.
    """
    luz, espelho = LUZES.get(variacao.get("luz")), no_espelho(variacao)
    fim = ". ".join(parte for parte in (
        _roteiro(variacao)["ingles"], f"Light: {luz[1]}" if luz else "", DE_CELULAR if espelho else COMERCIAL,
        NO_CORPO if no_corpo else O_PRODUTO, CELULAR_NO_ROSTO if espelho else BOCA_FECHADA if com_pessoa else NINGUEM_FALA,
        (QUEM_SE_FILMA if espelho else LOCUTOR).format(voz=VOZES[variacao["voz"]][1], fala=fala),
        f"Music: {TRILHAS[variacao['trilha']][1]}", SEM_TEXTO) if parte) + "."
    # A fala só vai uma vez, no lugar dela, e nenhum texto entre aspas aparece escrito no vídeo.
    planos = " ".join(re.sub(r"[\"“][^\"”]*[\"”]", "", str(planos or "")).split())
    livres = max(0, letras - len(fim) - 2)
    if len(planos) > livres:
        planos = planos[:livres].rsplit(" ", 1)[0]
    planos = planos.rstrip(" .,;:")
    return (f"{planos}. {fim}" if planos else fim)[:letras]


def luz_da_imagem(variacao):
    """A luz do vídeo, em inglês, para a imagem da pessoa com o produto, que é o primeiro quadro; "" sem ela."""
    luz = LUZES.get((variacao or {}).get("luz"))
    return f", {luz[1]}" if luz else ""


def nomes():
    """Os roteiros do sorteio, fora o de sempre, como a tela do Vídeo de IA ✨ os diz."""
    return [roteiro["nome"] for chave, roteiro in ROTEIROS.items() if chave != DE_SEMPRE] \
        + ([f"{DE_VESTIR[ESPELHO]['nome']} (roupa, calçado e bolsa)"] if ESPELHO_NO_SORTEIO else []) \
        + (["o do Reel, com as cenas numa imagem só"] if STORYBOARD_NO_SORTEIO else [])


def linha(variacao):
    """A linha do roteiro no aviso e no rascunho; "" no vídeo sem sorteio."""
    variacao = variacao or {}
    if variacao.get("roteiro") == STORYBOARD:
        return "🎬 Roteiro: o do Reel, com as cenas numa imagem só"
    if not _roteiro(variacao):
        return ""
    partes = [de[variacao[parte]][0] for parte, de in (("luz", LUZES), ("voz", VOZES), ("trilha", TRILHAS)) if variacao.get(parte) in de]
    return f"🎬 Roteiro: {_roteiro(variacao)['nome']}" + (f" ({', '.join(partes)})" if partes else "")

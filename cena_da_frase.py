"""
A cena da frase do começo dos vídeos que o servidor edita sozinho, sem o Claude (P463 1, 24/12/2026).

Depois da capa, uns 2 segundos com a frase sozinha na tela, em letra dourada com serifa, e, atrás dela, o 1º quadro do
vídeo escondido, que se revela quando ela acaba: a luz acende, a cortina na cor do produto abre, a imagem desembaça, o
holofote acha o produto, a lâmina de luz corta a tela, a caixa de presente se abre ou, nos livros e cadernos, a capa dura vira
e, nas mochilas, bolsas e estojos, o zíper corre no tecido na cor do produto (desenho_da_cena.CENAS). A música vai
abafada e abre no mesmo instante, com o som da coisa. O vídeo começa logo depois, inteiro, e a miniatura entra com ele. O
padrão que o Rafael aprovou em três vídeos do Claude: DECISOES.md, Trabalho com o Claude.

O vídeo fecha com a mesma cena de trás para a frente (o fecho: a cortina fecha, o zíper corre de volta, a luz apaga), e, com a tela
fechada, a chamada para tocar no produto, na mesma letra.

Vale nos três estilos (Normal, Zoeira e Dinâmico). Quem usa é o edicao_video, que põe a cena entre a capa e o vídeo
(videos.com_foto_e_miniatura, cena). Sem a frase, com o texto do próprio criador na tela, sem o tempo que a Shopee Vídeo
aceita ou com um 1º quadro escuro ou liso, o vídeo vai como antes, com a frase no lugar dela. O desenho sai num processo à
parte (desenho_da_cena.py). Aqui ficam a escolha da cena, a frase em partes, o som e o registro.
"""
import json
import logging
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
from collections import OrderedDict

import db
import registro_processos
import videos

logger = logging.getLogger(__name__)

LIGADA = True
CHAVE = "cena_da_frase"                 # as cenas dos últimos vídeos, da mais velha para a mais nova: a seguinte é outra
USADAS_GUARDADAS, DA_IA = 12, 3         # quantas ficam guardadas, e até quantas a IA dá para cada vídeo
PROCESSO = "edição do vídeo: cena da frase"
LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO = "luz", "cortina", "embacado", "holofote", "corte", "caixa", "livro"
ZIPER = "ziper"
CENAS = (LUZ, CORTINA, EMBACADO, HOLOFOTE, CORTE, CAIXA, LIVRO, ZIPER)
NOMES = {LUZ: "a luz que acende", CORTINA: "a cortina que abre", EMBACADO: "a imagem que desembaça",
         HOLOFOTE: "o holofote", CORTE: "a lâmina de luz", CAIXA: "a caixa que se abre", LIVRO: "a capa de livro que vira",
         ZIPER: "o zíper que corre"}
SEM_A_CENA = "sem a cena"

# O que a IA lê para escolher, no pedido dos textos da tela (edicao_video.prompt_dos_textos, com as chaves dobradas do
# format).
NO_PROMPT = ("- \"cenas\": como a imagem se revela quando a frase do começo acaba: as que combinam com o que a frase diz e com "
             "o produto, da que mais combina para a que menos, até três, e uma só quando só ela faz sentido: \"cortina\" (uma cortina de teatro na cor do produto: roupa, calçado, bolsa, beleza, o que se exibe), "
             "\"luz\" (a luz acende: eletrônico, cozinha, o que acende, mostra ou surpreende), \"embacado\" (o vidro embaçado fica "
             "nítido: limpeza, banho, bebida, o que era confuso e fica claro), \"holofote\" (a roda de luz acha o produto no "
             "escuro: um objeto só, um detalhe, um achado), \"corte\" (uma lâmina de luz corta a tela em duas: o que corta, "
             "abre, separa ou acaba com um problema), \"caixa\" (uma caixa de presente com um lacre dourado se abre: kit, jogo, "
             "brinquedo, presente, o que chega em casa, uma surpresa), \"livro\" (uma capa dura vira e as folhas passam: só para "
             "livro, caderno, agenda, álbum ou Bíblia) ou \"ziper\" (o tecido na cor do produto, com um zíper dourado que corre e "
             "abre a tela: só para o que fecha com zíper: mochila, bolsa, estojo, mala, necessaire, jaqueta);\n"
             "- \"produto_em\": onde está o centro do produto no 1º quadro do vídeo: {{\"x\": de 0 a 100, \"y\": de 0 a 100}} "
             "(x: 0 é a esquerda; y: 0 é o alto), ou null se ele não aparece nesse quadro;\n")
# O que tem capa e folhas: só nele a capa dura vira (LIVRO), escolhida pela IA ou pelas palavras.
_DE_FOLHEAR = r"\b(?:livros?|livrinhos?|livret\w+|cadernos?|caderninhos?|cadernetas?|agendas?|planners?|fichários?|bíblias?|gibis?|" \
              r"mangás?|álbum|álbuns)\b"
# O que fecha com zíper: só nele o tecido se abre (ZIPER).
_DE_ZIPER = r"\b(?:mochil(?:a|as|inha|ão)|bolsas?(?! de (?:água|gelo))|estojos?|(?<!porta-)malas?|maletas?|n[eé]cessaires?|pochetes?|" \
            r"lancheiras?|jaquetas?|corta-?vento|barracas?|z[ií]per)\b"
# Sem a escolha da IA, pelo nome do produto e pela frase.
_PELAS_PALAVRAS = (
    (LIVRO, _DE_FOLHEAR),
    (ZIPER, _DE_ZIPER),
    (CORTE, r"\b(?:cort\w+|faca|facas|tesoura|serra|lâmina|fatiador|ralador|abridor|aparador|barbeador|nunca mais|chega de|adeus)\b"),
    (CORTINA, r"\b(?:vestido|blusa|camis\w+|calça|saia|short|bermuda|conjunto|macacão|biqu[ií]ni|maiô|tênis|sand[aá]lia|rasteirinha|"
              r"chinelo|sapato|bota|bolsa|mochila|colar|brinco|rel[oó]gio|óculos|batom|perfume|maquiagem|esmalte|cílios)\b"),
    (EMBACADO, r"\b(?:limp\w+|mop|rodo|esponja|sab[ãa]o|detergente|banho|banheiro|chuveiro|toalha|garrafa|copo|squeeze|espelho|vidro|"
               r"janela|box|desembaç\w+|umidificador|climatizador|ventilador)\b"),
    (LUZ, r"\b(?:lumin[aá]ria|l[aâ]mpada|led|abajur|lanterna|pisca\w*|refletor|fritadeira|air ?fryer|forno|panela|cafeteira|mixer|"
          r"liquidificador|caixa de som|fone|carregador|smart\w*|árvore|natal)\b"),
    (CAIXA, r"\b(?:kit|jogo|presente\w*|brinquedo\w*|bonec[ao]|pel[uú]cia|quebra-cabeça|estojo|cesta|surpresa)\b"),
)

# --- A frase em partes ---

_ABERTURAS_FIXAS = ((r"^achei na shopee[,:]?\s+", "Achei na Shopee"), (r"^pov\s*[:,-]?\s+", "POV"))
_ARTIGOS = {"o", "a", "os", "as", "um", "uma", "esse", "essa", "este", "esta", "meu", "minha", "seu", "sua", "no", "na", "do", "da"}
_LIGACOES = {"de", "que", "e", "com", "pra", "para", "por", "em", "no", "na", "do", "da", "dos", "das", "nos", "nas", "sem", "ao", "à", "pro"}
LETRAS_IDEAIS_DA_FORTE, MAXIMO_DA_FORTE = 12, 20
LETRAS_DE_UMA_LINHA = 25


def _letras(palavras):
    return len(" ".join(palavras))


def _nota_do_corte(meio, forte):
    """Quanto o corte da frase em meio e parte forte é bom: a parte forte curta e inteira, e o meio que pede por ela."""
    letras = _letras(forte)
    nota = -abs(letras - LETRAS_IDEAIS_DA_FORTE) * (0.55 if letras > LETRAS_IDEAIS_DA_FORTE else 0.8)
    comeca = forte[0].lower()
    # "sem esfregar" é forte já no "sem"; as outras palavras de ligação no começo da parte dourada a enfraquecem.
    nota -= 5 if comeca in ("que", "e") else 0 if comeca == "sem" else 2.5 if comeca in _LIGACOES | {"mais"} \
        else 1.5 if comeca in _ARTIGOS else 0
    if meio:
        acaba = meio[-1].lower()
        nota -= 9 if len(meio) == 1 and len(meio[0]) <= 3 else 0
        # "e" e "que" podem fechar a linha de cima, pedindo a de baixo; "de", "pra" e "com" vão com o que vem depois.
        nota -= 5 if acaba in _ARTIGOS else 4 if acaba in _LIGACOES - {"e", "que"} | {"mais", "muito", "super"} else 0
        nota -= 3 if acaba in ("não", "nunca") else 0
        nota += 1.5 if acaba == "que" else 0
        nota -= max(0, _letras(meio) - 2 * LETRAS_DE_UMA_LINHA) * 2
    else:
        nota += 2 if letras <= 18 else -1.5     # a frase curta vai inteira em dourado
    return nota


def _em_linhas(palavras):
    """O meio em até 2 linhas parecidas, sem acabar a de cima num artigo nem numa palavra de ligação."""
    if not palavras or _letras(palavras) <= LETRAS_DE_UMA_LINHA:
        return [" ".join(palavras)] if palavras else []
    cortes = range(1, len(palavras))
    k = min(cortes, key=lambda i: abs(_letras(palavras[:i]) - _letras(palavras[i:]))
            + (6 if palavras[i - 1].lower() in _ARTIGOS | _LIGACOES else 0))
    return [" ".join(palavras[:k]), " ".join(palavras[k:])]


def partes_da_frase(frase):
    """
    {"cima", "linhas", "forte"} da frase do começo: "Achei na Shopee" (ou "POV") pequeno em cima, o meio em até 2 linhas e a
    parte forte, as últimas palavras, grande e dourada. None com a frase vazia.
    """
    resto, cima = " ".join(str(frase or "").split()), ""
    for padrao, rotulo in _ABERTURAS_FIXAS:
        achado = re.match(padrao, resto, re.I)
        if achado and resto[achado.end():]:
            cima, resto = rotulo, resto[achado.end():]
            break
    palavras = resto.split()
    if not palavras:
        return None
    # A parte forte sempre no fim, onde a imagem se revela.
    cortes = [k for k in range(len(palavras)) if _letras(palavras[k:]) <= MAXIMO_DA_FORTE] or [len(palavras) - 1]
    k = max(cortes, key=lambda i: (_nota_do_corte(palavras[:i], palavras[i:]), -i))
    return {"cima": cima, "linhas": _em_linhas(palavras[:k]), "forte": " ".join(palavras[k:])}


# --- A escolha e o tempo ---

# Quanto a frase fica antes de a imagem se revelar: a do molde e, na mais comprida, mais um pouco para dar tempo de ler.
FICA, FICA_NO_MAXIMO, LETRAS_NO_MOLDE, POR_LETRA = 1.45, 2.05, 40, 0.025
# As do desenho_da_cena.
REVELACAO = {LUZ: 0.30, CORTINA: 0.62, EMBACADO: 0.50, HOLOFOTE: 0.50, CORTE: 0.66, CAIXA: 0.90, LIVRO: 1.10, ZIPER: 1.00}
SOBRA = 0.05
SEM_FRASE, TEXTO_DO_CRIADOR = "a IA não deu a frase do começo", "o vídeo já tem o texto do criador"
LONGO_DEMAIS = "passaria do tempo que a Shopee Vídeo aceita"
QUADRO_RUIM = "o 1º quadro é escuro ou liso demais"
SEM_O_DESENHO, DESENHO_LENTO = "o desenho não saiu", "o desenho passou do tempo"
FALHAS = (SEM_O_DESENHO, DESENHO_LENTO)
LIMITE_DO_DESENHO = 90                  # s, com o servidor ocupado; o normal são uns 10


def tempos(frase, cena):
    """(o segundo em que a imagem se revela, a duração da cena)."""
    revela = min(FICA_NO_MAXIMO, FICA + max(0, len(frase) - LETRAS_NO_MOLDE) * POR_LETRA)
    # Em quadros inteiros, para o vídeo entrar no quadro seguinte ao último da cena.
    duracao = round((revela + REVELACAO[cena] + SOBRA) * videos.QUADROS_POR_SEGUNDO) / videos.QUADROS_POR_SEGUNDO
    return round(revela, 3), round(duracao, 3)


def por_que_nao(textos, duracao, segundos_da_capa):
    """O porquê fixo de o vídeo ir sem a cena, só pelos textos e pelo tempo dele; "" quando ela cabe."""
    import edicao_video
    if edicao_video.lugar_dos_textos(textos) == edicao_video.SEM_LUGAR or (textos or {}).get("texto_no_video"):
        return TEXTO_DO_CRIADOR
    frase = (textos or {}).get("gancho") or ""
    if not partes_da_frase(frase):
        return SEM_FRASE
    mais_longa = max(tempos(frase, cena)[1] for cena in CENAS if cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena]("", frase))
    if not duracao or segundos_da_capa + mais_longa + duracao > videos.TEMPO_NA_SHOPEE_VIDEO[1]:
        return LONGO_DEMAIS
    return ""


# O holofote só serve com o produto num lugar em que a luz o ilumina inteiro, embaixo da frase e longe do que o app cobre
# (px de 720x1280); sem saber onde ele está, a luz achava a mão da pessoa (amostra de 24/12/2026).
ONDE_A_LUZ_ALCANCA = ((90, 630), (580, 900))


def produto_no_comeco(bruto):
    """[x, y] do produto no 1º quadro (de 0 a 100, do quadro do vídeo), da resposta da IA; None sem ela."""
    try:
        x, y = float(bruto["x"]), float(bruto["y"])
    except (KeyError, TypeError, ValueError):
        return None
    return [round(x, 1), round(y, 1)] if 0 <= x <= 100 and 0 <= y <= 100 else None


def a_luz_alcanca(onde):
    """O holofote ilumina o produto neste ponto (px de 720x1280)?"""
    return bool(onde) and all(de <= ponto <= ate for ponto, (de, ate) in zip(onde, ONDE_A_LUZ_ALCANCA))


def de_folhear(nome, frase):
    """O produto tem capa e folhas (livro, caderno, agenda), pelo nome ou pela frase?"""
    return bool(re.search(_DE_FOLHEAR, f"{nome or ''} {frase or ''}", re.I))


def de_ziper(nome, frase):
    """
    O produto fecha com zíper (mochila, bolsa, estojo, mala, jaqueta)? Pelo nome dele; a frase só vale sem o nome: o batom que
    "cabe na bolsa" não abre com zíper.
    """
    return bool(re.search(_DE_ZIPER, nome or frase or "", re.I))


# As cenas que só servem num tipo de produto, com a pergunta que diz se é ele.
SO_NO_PRODUTO = {LIVRO: de_folhear, ZIPER: de_ziper}


def pelas_palavras(nome, frase):
    """A cena que combina pelas palavras do produto e da frase; "" sem nenhuma."""
    texto = f"{nome or ''} {frase or ''}"
    return next((cena for cena, padrao in _PELAS_PALAVRAS if re.search(padrao, texto, re.I)
                 and (cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena](nome, frase))), "")


# O texto do próprio criador no 1º quadro, atrás da frase: com a luz ou o embaçado, ele aparece embaixo dela (o "Forninho" atrás
# do "no forno novo", numa amostra de 24/12/2026). A cortina, a caixa, o livro e o zíper tapam o quadro inteiro até a frase acabar.
LUGAR_DA_FRASE, NO_COMECO = (24.0, 64.0), 0.6          # % da altura do vídeo e s


def do_criador_no_comeco(textos):
    """O criador pôs um texto no 1º quadro, no lugar da frase? (por_cima, da IA e do leitor: texto_do_criador)"""
    return any(len(caixa) >= 6 and caixa[4] <= NO_COMECO and min(caixa[3], LUGAR_DA_FRASE[1]) > max(caixa[2], LUGAR_DA_FRASE[0])
               for caixa in (textos or {}).get("por_cima") or ())


def da_resposta(dados):
    """As cenas que a IA deu (NO_PROMPT), sem repetir e só as que existem, até DA_IA."""
    dadas = (dados or {}).get("cenas")
    cenas = [cena for cena in (dadas if isinstance(dadas, list) else [dadas]) if isinstance(cena, str) and cena in CENAS]
    return list(dict.fromkeys(cenas))[:DA_IA]


def escolher(textos, nome="", sorte=random, onde=None):
    """
    A cena do vídeo: das que a IA disse que combinam (textos["cenas"]), a feita do próprio produto (SO_NO_PRODUTO) ou a que está há
    mais tempo sem aparecer; sem elas, a das palavras dele ou uma sorteada; e nunca a do vídeo anterior. onde: o produto no 1º
    quadro (px); sem ele num lugar que a luz alcança, o holofote fica de fora. O livro e o zíper só vão no que tem capa e folhas ou
    fecha com zíper. Com o texto do criador atrás da frase (do_criador_no_comeco), só as que tapam o quadro inteiro: a cortina, a
    caixa, o livro e o zíper.
    """
    podem = (CORTINA, CAIXA, LIVRO, ZIPER) if do_criador_no_comeco(textos) else CENAS
    frase = (textos or {}).get("gancho")
    outras = [cena for cena in podem if (cena != HOLOFOTE or a_luz_alcanca(onde))
              and (cena not in SO_NO_PRODUTO or SO_NO_PRODUTO[cena](nome, frase))]
    sorte.shuffle(outras)
    da_ia = [cena for cena in (textos or {}).get("cenas") or () if cena in outras]
    grupos = [[cena for cena in da_ia if cena in SO_NO_PRODUTO], da_ia,
              [cena for cena in (pelas_palavras(nome, frase),) if cena in outras], outras]

    def andar(dados):
        usadas = list(dados.get("usadas") or [])
        # Há quantos vídeos cada uma apareceu; a que nunca apareceu vem antes, e, no empate, vale a ordem da IA.
        ha_quanto = {cena: vezes for vezes, cena in reversed(list(enumerate(reversed(usadas))))}
        for grupo in grupos:
            livres = [cena for cena in grupo if ha_quanto.get(cena) != 0]
            if livres:
                cena = max(livres, key=lambda c: ha_quanto.get(c, USADAS_GUARDADAS))
                break
        dados["usadas"] = (usadas + [cena])[-USADAS_GUARDADAS:]
        return cena
    try:
        return db.atualizar_config(CHAVE, andar)
    except Exception as e:
        logger.warning(f"⚠️ [Cena da frase] As últimas cenas não foram lidas: {type(e).__name__}")
        return next(grupo for grupo in grupos if grupo)[0]


def quadro_serve(png):
    """O 1º quadro mostra alguma coisa? (nem preto, nem de uma cor só: o vídeo que abre com um fade)"""
    import io

    from PIL import Image, ImageStat
    try:
        imagem = Image.open(io.BytesIO(png or b"")).convert("L").crop((72, 128, 648, 1152))
    except Exception:
        return False
    medida = ImageStat.Stat(imagem)
    return medida.mean[0] >= 22 and medida.stddev[0] >= 9


# --- O som ---

PASTA_DOS_SONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "estilos", "sons")
# O som da revelação de cada cena: (o arquivo, quanto antes dela ele começa, o volume). Fica uns 6 dB abaixo da música.
SONS = {LUZ: ("clique", 0.01, 0.62), CORTINA: ("pano", 0.16, 0.50), EMBACADO: ("sopro", 0.10, 0.42),
        HOLOFOTE: ("sopro", 0.10, 0.42), CORTE: ("lamina", 0.0, 0.60), CAIXA: ("caixa", 0.0, 0.46), LIVRO: ("livro", 0.0, 0.44),
        ZIPER: ("ziper", 0.0, 0.42)}
FIM_NA_BATIDA = 0.03                    # s: a do próprio vídeo acaba na batida em que ele continua
# Sem a cena, a foto do começo leva só a música, e o vídeo entra com este som.
SEM_CENA, SOM_DO_VIDEO_ENTRANDO, ABRE_ANTES_DO_VIDEO = "", ("sopro", 0.10, 0.30), 0.10


def _comando_do_som(cena, revela, duracao, destino, base=None):
    """
    O ffmpeg do som da cena, já no volume em que ele vai: só o som da revelação ou, com a base ({"arquivo", "de", "ganho_db",
    "ate_db", "passa"}), a música por baixo, abafada até a revelação. ate_db: o volume com que ela segue no vídeo; passa: os
    segundos em que ela segue vídeo adentro, por cima do começo baixinho da música dele (videos.emenda_da_musica).
    """
    nome, antes, volume = SONS.get(cena, SOM_DO_VIDEO_ENTRANDO)
    atraso = round(max(0.0, revela - antes) * 1000)
    preparo = "aresample=44100,aformat=channel_layouts=stereo"
    entradas = ["-i", os.path.join(PASTA_DOS_SONS, f"{nome}.flac")]
    filtros, vozes = [f"[0:a]{preparo},volume={volume},adelay={atraso}|{atraso}[efeito]"], "[efeito]"
    inteiro = duracao + (float(base.get("passa", 0.0)) if base else 0.0)
    if base:
        entradas += ["-i", base["arquivo"]]
        segue = float(base.get("ate_db", base["ganho_db"])) - float(base["ganho_db"])
        filtro = (f"[1:a]{preparo},atrim=start={max(0.0, base['de']):.3f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,"
                  f"atrim=0:{inteiro:.3f},asetpts=PTS-STARTPTS,volume={base['ganho_db']:.2f}dB,afade=t=in:d=0.12")
        if "passa" in base:
            filtro += f",afade=t=out:st={inteiro - FIM_NA_BATIDA:.3f}:d={FIM_NA_BATIDA}"
        elif abs(segue) > 0.5:
            filtro += (f",volume=eval=frame:volume='pow(10\\,{segue:.2f}*min(1\\,max(0\\,(t-{revela:.3f})/"
                       f"{max(0.1, duracao - revela):.3f}))/20)'")
        filtros += [filtro + "[musica]", videos.abafar_ate(revela, "[musica]", "[base]")]
        vozes += "[base]"
    filtros.append(f"{vozes}amix=inputs={2 if base else 1}:normalize=0:duration=longest,apad=whole_dur={inteiro:.3f},"
                   f"atrim=0:{inteiro:.3f},alimiter=limit={videos.PICO_DO_SOM}:level=disabled[som]")
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", ";".join(filtros), "-map", "[som]", "-ar", "44100",
            "-c:a", "pcm_s16le", destino])


def fazer_o_som(cena, revela, duracao, destino, base=None):
    """O som da cena (_comando_do_som) em destino; False quando não saiu, e ela vai muda."""
    return any(_rodar(_comando_do_som(cena, revela, duracao, destino, tentativa), destino)
               for tentativa in ([base, None] if base else [None]))


def _rodar(comando, destino):
    """O comando do ffmpeg deixou o arquivo em destino?"""
    try:
        return not subprocess.run(comando, capture_output=True, timeout=60).returncode and os.path.exists(destino)
    except (OSError, subprocess.SubprocessError):
        return False


def som_da_foto(segundos, pasta, base):
    """
    O som da foto do começo no vídeo que vai sem a cena: a música da base, que abre quando o vídeo entra (_comando_do_som).
    Devolve o arquivo, na pasta, ou None sem a base ou sem o som.
    """
    destino = os.path.join(pasta, "foto.wav")
    if not base or not fazer_o_som(SEM_CENA, segundos - ABRE_ANTES_DO_VIDEO, segundos, destino, base):
        return None
    return destino


# --- O fecho ---

# O vídeo da mochila de que o Rafael gostou (25/12/2026, 0h29) fecha como abre: o zíper corre de volta e, no tecido, a chamada na
# letra da frase. Vai depois do vídeo inteiro, sem cobrir nada dele, e a chamada em vermelho dos últimos segundos fica (P442 1).
# Decisão do Claude pela P449 1: DECISOES.md, Shopee Vídeo.
FECHO_LIGADO = True
PROCESSO_DO_FECHO = "edição do vídeo: fecho da cena"
FRASE_DO_FECHO = {"cima": "Gostou?", "linhas": ["Toca no produto"], "forte": "aqui embaixo"}
# Sem saber onde o produto está no último quadro, o holofote dá lugar à luz que apaga.
NO_FECHO = {HOLOFOTE: LUZ}
RITMO_DO_FECHO, LER_O_FECHO = 0.8, 1.6          # quanto da revelação a tela leva para fechar, e os s da chamada na tela
FIM_RUIM = "o último quadro é escuro ou liso demais"
SOME_NO_FIM = 0.7                       # s: a música vai embora com o vídeo


def tempos_do_fecho(cena):
    """(a cena que fecha, em quantos segundos a tela fecha, a duração do fecho)."""
    cena = NO_FECHO.get(cena, cena)
    fecha = round(REVELACAO[cena] * RITMO_DO_FECHO, 3)
    return cena, fecha, round(round((fecha + LER_O_FECHO) * videos.QUADROS_POR_SEGUNDO) / videos.QUADROS_POR_SEGUNDO, 3)


def _comando_do_som_do_fecho(cena, duracao, destino, base=None):
    """
    O ffmpeg do som do fecho: o da cena e, com a base ({"arquivo", "de", "ganho_db", "antes", "anda"}), a música que segue por
    ele: a do arquivo de `de` em diante, em volta, `anda` segundos adiante. Ela começa `antes` segundos antes do fecho, subindo
    enquanto a do vídeo desce.
    """
    nome, _antes, volume = SONS[cena]
    antes = float(base["antes"]) if base else 0.0
    inteiro, preparo = antes + duracao, "aresample=44100,aformat=channel_layouts=stereo"
    entradas = ["-i", os.path.join(PASTA_DOS_SONS, f"{nome}.flac")]
    filtros = [f"[0:a]{preparo},volume={volume},adelay={round(antes * 1000)}|{round(antes * 1000)}[efeito]"]
    if base:
        entradas += ["-i", base["arquivo"]]
        anda = max(0.0, float(base.get("anda", 0.0)))
        filtros.append(f"[1:a]{preparo},atrim=start={max(0.0, base['de']):.3f},asetpts=PTS-STARTPTS,aloop=loop=-1:size=2000000000,"
                       f"atrim={anda:.3f}:{anda + inteiro:.3f},asetpts=PTS-STARTPTS,volume={base['ganho_db']:.2f}dB,"
                       f"afade=t=in:d={max(0.02, antes):.3f},afade=t=out:st={inteiro - SOME_NO_FIM:.3f}:d={SOME_NO_FIM}[musica]")
    filtros.append(f"[efeito]{'[musica]' if base else ''}amix=inputs={2 if base else 1}:normalize=0:duration=longest,"
                   f"apad=whole_dur={inteiro:.3f},atrim=0:{inteiro:.3f},afade=t=out:st={inteiro - 0.1:.3f}:d=0.1,"
                   f"alimiter=limit={videos.PICO_DO_SOM}:level=disabled[som]")
    return (["ffmpeg", "-v", "error", "-y"] + entradas + ["-filter_complex", ";".join(filtros), "-map", "[som]", "-ar", "44100",
            "-c:a", "pcm_s16le", destino])


def fazer_o_fecho(quadro, cena, pasta, cor=None, base=None):
    """
    O fecho pronto na pasta, para o videos.com_foto_e_miniatura: {"video", "som", "segundos", "antes", "cena"}, ou o porquê fixo
    (texto) de ele não sair. quadro: o último quadro do vídeo na tela (PNG); cena: a do começo dele; base: a música que segue
    (_comando_do_som_do_fecho).
    """
    if not quadro_serve(quadro):
        return FIM_RUIM
    cena, fecha, duracao = tempos_do_fecho(cena)
    caminho = os.path.join(pasta, "fecho_quadro.png")
    with open(caminho, "wb") as arquivo:
        arquivo.write(quadro)
    video, som = os.path.join(pasta, "fecho.mp4"), os.path.join(pasta, "fecho.wav")
    porque = desenhar({"quadro": caminho, "cena": cena, "cor": list(cor) if cor else None, "frase": FRASE_DO_FECHO, "fecho": True,
                       "revela": fecha, "duracao": duracao}, video)
    if porque:
        return porque
    for tentativa in ([base, None] if base else [None]):
        if _rodar(_comando_do_som_do_fecho(cena, duracao, som, tentativa), som):
            return {"video": video, "som": som, "segundos": duracao, "cena": cena,
                    "antes": float(tentativa["antes"]) if tentativa else 0.0}
    return {"video": video, "som": None, "segundos": duracao, "cena": cena, "antes": 0.0}


def registrar_o_fecho(fecho):
    """O registro do fecho que saiu, ou do porquê (texto fixo) de o vídeo acabar sem ele."""
    if isinstance(fecho, dict):
        registro_processos.registrar("shopee_video", PROCESSO_DO_FECHO, NOMES[fecho["cena"]], f"{fecho['segundos']:.1f} s", ok=True)
    else:
        registro_processos.registrar("shopee_video", PROCESSO_DO_FECHO, "sem o fecho", fecho, ok=False if fecho in FALHAS else None)


# --- A cena ---

def desenhar(plano, destino, espera=LIMITE_DO_DESENHO):
    """A cena do plano, sem som, em destino, num processo à parte (desenho_da_cena.py). Devolve "" ou o porquê fixo."""
    programa = os.path.join(os.path.dirname(os.path.abspath(__file__)), "desenho_da_cena.py")
    caminho = destino + ".json"
    with open(caminho, "w", encoding="utf-8") as arquivo:
        json.dump(plano, arquivo, ensure_ascii=False)
    try:
        feito = subprocess.run(["nice", "-n", "5", sys.executable, programa, caminho, destino], capture_output=True, timeout=espera)
    except subprocess.TimeoutExpired:
        return DESENHO_LENTO
    except OSError:
        return SEM_O_DESENHO
    finally:
        os.remove(caminho)
    if feito.returncode or not os.path.exists(destino):
        erro = (feito.stderr or b"").decode("utf-8", "replace").strip().splitlines()
        logger.warning(f"⚠️ [Cena da frase] O desenho falhou: {(erro or ['sem motivo'])[-1][:200]}")
        return SEM_O_DESENHO
    return ""


def fazer(quadro, frase, cena, pasta, cor=None, centro=None, base=None, da_foto=0.0):
    """
    A cena pronta na pasta, para o videos.com_foto_e_miniatura: {"video", "som", "segundos", "revela", "cena", "frase"}, ou o
    porquê fixo (texto) de ela não sair. quadro: o 1º quadro do vídeo na tela (PNG); cor: a do produto (RGB); centro: onde o
    produto está (px de 720x1280); base: a música da cena (_comando_do_som); da_foto: os segundos da foto do começo, que o som
    da cena cobre também, antes dela ("desde_a_foto").
    """
    if not quadro_serve(quadro):
        return QUADRO_RUIM
    revela, duracao = tempos(frase, cena)
    caminho = os.path.join(pasta, "cena_quadro.png")
    with open(caminho, "wb") as arquivo:
        arquivo.write(quadro)
    video, som = os.path.join(pasta, "cena.mp4"), os.path.join(pasta, "cena.wav")
    porque = desenhar({"quadro": caminho, "cena": cena, "cor": list(cor) if cor else None, "centro": list(centro) if centro else None,
                       "frase": partes_da_frase(frase), "revela": revela, "duracao": duracao}, video)
    if porque:
        return porque
    feito = fazer_o_som(cena, da_foto + revela, da_foto + duracao, som, base)
    return {"video": video, "som": som if feito else None, "segundos": duracao, "revela": revela, "cena": cena, "frase": frase,
            "desde_a_foto": bool(feito and da_foto)}


def registrar(cena):
    """O registro da cena que saiu, ou do porquê (texto fixo) de o vídeo ir sem ela."""
    if isinstance(cena, dict):
        registro_processos.registrar("shopee_video", PROCESSO, NOMES[cena["cena"]], f"{cena['segundos']:.1f} s", ok=True)
    else:
        registro_processos.registrar("shopee_video", PROCESSO, SEM_A_CENA, cena, ok=False if cena in FALHAS else None)


# Quantos segundos a cena e o fecho puseram em cada vídeo pronto, para a conferência dele (olhar_critico) não os tomar por
# defeito.
VIDEOS_LEMBRADOS = 20
_com_a_cena = OrderedDict()
_trava = threading.Lock()


def lembrar(video, segundos, do_fecho=0.0):
    marca = videos.marca_do_arquivo(video)
    if marca is None:
        return
    with _trava:
        _com_a_cena[marca] = (segundos, do_fecho)
        while len(_com_a_cena) > VIDEOS_LEMBRADOS:
            _com_a_cena.popitem(last=False)


def _lembrados(video):
    marca = videos.marca_do_arquivo(video)
    with _trava:
        return _com_a_cena.get(marca, (0.0, 0.0)) if marca is not None else (0.0, 0.0)


def segundos_no(video):
    """Quantos segundos a cena pôs neste vídeo pronto; 0 no que foi sem ela."""
    return _lembrados(video)[0]


def do_fecho_no(video):
    """Quantos segundos o fecho pôs no fim deste vídeo pronto; 0 no que foi sem ele."""
    return _lembrados(video)[1]


def pasta_da_cena(destino):
    """Uma pasta temporária ao lado do destino, para a cena de um vídeo."""
    return tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(destino)))

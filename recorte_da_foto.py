"""
O produto da foto do anúncio sem o fundo, para o comercial feito com ela (comercial_da_foto.py). Programa à parte, com prioridade
baixa: a rede do recorte fica fora da memória dos robôs, e um erro aqui não derruba nenhum deles.

O recorte é da ISNet (o modelo livre do rembg, em ONNX, de 170 MB), que o servidor baixa do GitHub uma vez. A foto sai com o dobro
do tamanho e um pouco mais nítida (a rede pequena do Real-ESRGAN, em midia/comercial, misturada à própria foto: sozinha, ela alisa
o tecido e a camurça), porque o comercial a mostra de perto. A cor e as letras do produto são as da foto.

    python3 recorte_da_foto.py FOTO SAIDA.png       grava o produto com transparência e imprime as medidas dele, em JSON; a foto que
                                                    não serve volta só com o "motivo"
    python3 recorte_da_foto.py FOTO SAIDA.png --qualquer-fundo      a foto que o Rafael mandou: o fundo pode ser outro
    python3 recorte_da_foto.py cortar FOTO SAIDA.jpg Y1,X1,Y2,X2    só o pedaço da foto com o produto (de 0 a 1000): o do print e o da
                                                    foto com letras em volta; imprime a caixa cortada, já com a folga
    python3 recorte_da_foto.py instalar             baixa o modelo, se falta, e o testa
"""
import json
import os
import shutil
import sys
import urllib.request

import cv2
import numpy as np

PASTA_DO_MODELO = os.path.join(os.path.expanduser("~"), "shopee_video", "recorte")
MODELO, TAMANHO_DO_MODELO = "isnet-general-use.onnx", 178648008
ENDERECO_DO_MODELO = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/"
LIVRE_PARA_BAIXAR = 1024 ** 3
NITIDEZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "midia", "comercial", "nitidez.onnx")
LADO_DA_REDE = 1024
VEZES, PARTE_DA_REDE = 2, 0.45          # o tamanho da foto que sai, e quanto dela é da rede da nitidez
PEDACO, FOLGA = 256, 16                 # px: a foto passa por ela em pedaços, com uma beirada a mais para não marcar a emenda

# O fundo liso: quase toda a beirada da foto numa cor só, clara.
BEIRADA, PARTE_LISA, DIFERENCA, CLARO = 0.03, 0.93, 14, 205
# O produto que serve: quanto da foto ele ocupa, o menor lado dela (px) e em quantos pedaços soltos ele pode vir.
AREA_MINIMA, LADO_MENOR, PEDACOS = 0.05, 600, 2
LADO_DO_PRINT, FOLGA_DO_PRINT = 350, 0.04       # o pedaço cortado de um print pode ser menor (px), com esta folga em volta do produto
# A foto corta o produto quando ele chega à beira dela já com esta parte do tamanho que tem logo depois (as duas distâncias, em partes
# da foto). A curva que só encosta chega fininha e cresce depressa.
SEM_CURVA, NA_BEIRA, LOGO_DEPOIS = 0.6, 0.004, 0.02
FUNDO, PEQUENO, CORTADO, SOLTO = "o fundo da foto não é liso", "produto pequeno na foto", "produto cortado na foto", "produto em pedaços"


def _sessao(modelo):
    import onnxruntime
    jeito = onnxruntime.SessionOptions()
    jeito.intra_op_num_threads = 3      # o servidor tem 4 núcleos, e um fica para os robôs
    return onnxruntime.InferenceSession(modelo, jeito, providers=["CPUExecutionProvider"])


def caminho_do_modelo():
    return os.path.join(PASTA_DO_MODELO, MODELO)


def tem_o_modelo():
    caminho = caminho_do_modelo()
    return os.path.exists(caminho) and os.path.getsize(caminho) == TAMANHO_DO_MODELO


def baixar_o_modelo():
    """O modelo em PASTA_DO_MODELO, só se falta. Devolve "" ou por que ele não veio."""
    if tem_o_modelo():
        return ""
    os.makedirs(PASTA_DO_MODELO, exist_ok=True)
    if shutil.disk_usage(PASTA_DO_MODELO).free < LIVRE_PARA_BAIXAR:
        return "pouco lugar no disco"
    parcial = caminho_do_modelo() + ".baixando"
    try:
        urllib.request.urlretrieve(ENDERECO_DO_MODELO + MODELO, parcial)
    except Exception as erro:
        return type(erro).__name__
    if os.path.getsize(parcial) != TAMANHO_DO_MODELO:
        os.remove(parcial)
        return "veio pela metade"
    os.replace(parcial, caminho_do_modelo())
    return ""


def fundo_liso(foto):
    """A beirada da foto (BGR) é de uma cor só, e clara? O produto que encosta num lado não a deixa lisa."""
    altura, largura = foto.shape[:2]
    grossa = max(2, round(BEIRADA * min(altura, largura)))
    beirada = np.concatenate([foto[:grossa].reshape(-1, 3), foto[-grossa:].reshape(-1, 3), foto[:, :grossa].reshape(-1, 3),
                              foto[:, -grossa:].reshape(-1, 3)]).astype(np.int16)
    meio = np.median(beirada, 0)
    return bool(meio.min() >= CLARO and (np.abs(beirada - meio).max(1) <= DIFERENCA).mean() >= PARTE_LISA)


def contorno(foto):
    """Quanto de cada ponto da foto (BGR) é do produto, de 0 a 1."""
    rede, (altura, largura) = _sessao(caminho_do_modelo()), foto.shape[:2]
    entrada = cv2.resize(foto, (LADO_DA_REDE, LADO_DA_REDE), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255 - 0.5
    saida = rede.run(None, {rede.get_inputs()[0].name: np.ascontiguousarray(entrada.transpose(2, 0, 1)[None])})[0][0, 0]
    saida = (saida - saida.min()) / (saida.max() - saida.min() + 1e-6)
    return cv2.resize(saida, (largura, altura), interpolation=cv2.INTER_LINEAR)


def nitida(foto):
    """A foto com VEZES o tamanho, com a nitidez da rede em PARTE_DA_REDE dela; sem a rede, só a foto ampliada."""
    altura, largura = foto.shape[:2]
    grande = cv2.resize(foto, (largura * VEZES, altura * VEZES), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    if not os.path.exists(NITIDEZ):
        return grande
    rede, saida = _sessao(NITIDEZ), np.zeros((altura * 4, largura * 4, 3), np.float32)
    com_beirada = cv2.copyMakeBorder(foto, FOLGA, FOLGA, FOLGA, FOLGA, cv2.BORDER_REFLECT)
    for y in range(0, altura, PEDACO):
        for x in range(0, largura, PEDACO):
            a, b = min(PEDACO, altura - y), min(PEDACO, largura - x)
            entrada = com_beirada[y:y + a + 2 * FOLGA, x:x + b + 2 * FOLGA, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255
            feito = rede.run(None, {"x": np.ascontiguousarray(entrada)})[0][0].transpose(1, 2, 0)[:, :, ::-1]
            saida[y * 4:(y + a) * 4, x * 4:(x + b) * 4] = feito[FOLGA * 4:(FOLGA + a) * 4, FOLGA * 4:(FOLGA + b) * 4]
    saida = cv2.resize(np.clip(saida, 0, 1) * 255, (largura * VEZES, altura * VEZES), interpolation=cv2.INTER_AREA)
    return saida * PARTE_DA_REDE + grande * (1 - PARTE_DA_REDE)


def sem_o_fundo_na_beirada(foto, alfa):
    """A foto com a cor de dentro do produto puxada para a beirada dele: a luz do fundo branco não vira um fio claro em volta."""
    dentro = cv2.erode((alfa > 0.97).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2).astype(np.float32)
    peso = cv2.GaussianBlur(dentro, (0, 0), 4)[..., None] + 1e-4
    puxada = cv2.GaussianBlur(foto * dentro[..., None], (0, 0), 4) / peso
    da_foto = np.clip((cv2.GaussianBlur(dentro, (0, 0), 1.2)[..., None] - 0.2) / 0.7, 0, 1)
    return foto * da_foto + puxada * (1 - da_foto)


def cortado(dentro):
    """A beira da foto corta o produto (os pontos dele, sim ou não)? O que só encosta nela está inteiro."""
    for de_fora_para_dentro in (dentro, dentro[:, ::-1], dentro.T, dentro[::-1].T):
        lado = de_fora_para_dentro.shape[1]
        na_beira, depois = (de_fora_para_dentro[:, :max(1, round(parte * lado))].any(1).mean() for parte in (NA_BEIRA, LOGO_DEPOIS))
        if na_beira and na_beira >= SEM_CURVA * depois:
            return True
    return False


def medidas(alfa):
    """O tamanho e o lugar do produto na foto, em partes dela, se a beira dela o corta e de quantos pedaços soltos ele é."""
    dentro = (alfa > 0.5).astype(np.uint8)
    altura, largura = dentro.shape
    if not dentro.any():
        return {"area": 0.0, "largura": 0.0, "altura": 0.0, "esquerda": 0.0, "alto": 0.0, "cortado": False, "pedacos": 0}
    linhas, colunas = np.where(dentro)
    quantos, _marcas, dados, _centros = cv2.connectedComponentsWithStats(dentro, connectivity=8)
    return {"area": round(float(dentro.mean()), 4), "largura": round((int(colunas.max()) - int(colunas.min())) / largura, 4),
            "altura": round((int(linhas.max()) - int(linhas.min())) / altura, 4),
            "esquerda": round(int(colunas.min()) / largura, 4), "alto": round(int(linhas.min()) / altura, 4),
            "cortado": bool(cortado(dentro)),
            "pedacos": int(sum(1 for k in range(1, quantos) if dados[k, cv2.CC_STAT_AREA] > 0.004 * dentro.size))}


def por_que_nao_serve(do_produto, foto, lado_menor=LADO_MENOR):
    """Por que o recorte não dá um comercial, pelas medidas dele; "" quando dá."""
    if do_produto["area"] < AREA_MINIMA or min(foto.shape[:2]) < lado_menor:
        return PEQUENO
    if do_produto["cortado"]:
        return CORTADO
    return "" if do_produto["pedacos"] <= PEDACOS else SOLTO


def cores(foto, alfa):
    """As cores do produto, da que mais aparece para a que menos: [[r, g, b, a parte dele], ...]."""
    pontos = foto[alfa > 0.9]
    if not len(pontos):
        return []
    pontos = np.float32(pontos[::max(1, len(pontos) // 20000)])
    fim = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(1)
    _erro, grupo, centros = cv2.kmeans(pontos, min(4, len(pontos)), None, fim, 2, cv2.KMEANS_PP_CENTERS)
    partes = np.bincount(grupo.ravel(), minlength=len(centros)) / len(pontos)
    return [[*(int(v) for v in centros[k][::-1].round()), round(float(partes[k]), 3)] for k in np.argsort(-partes)]


def cortar(caminho, saida, caixa):
    """
    Só o pedaço da foto da caixa [y1, x1, y2, x2] (de 0 a 1000), com uma folga em volta, em saida. Devolve a caixa cortada, na mesma
    medida, ou None quando não há o que cortar.
    """
    foto = cv2.imread(caminho, cv2.IMREAD_COLOR)
    if foto is None:
        return None
    altura, largura = foto.shape[:2]
    y1, x1, y2, x2 = (min(1000, max(0, valor)) / 1000 for valor in caixa)
    folga = FOLGA_DO_PRINT * max(y2 - y1, x2 - x1)
    linhas = slice(max(0, int((y1 - folga) * altura)), min(altura, int((y2 + folga) * altura)))
    colunas = slice(max(0, int((x1 - folga) * largura)), min(largura, int((x2 + folga) * largura)))
    pedaco = foto[linhas, colunas]
    if min(pedaco.shape[:2]) < 50 or not cv2.imwrite(saida, pedaco, [cv2.IMWRITE_JPEG_QUALITY, 97]):
        return None
    return [round(valor * 1000 / lado, 1) for valor, lado in ((linhas.start, altura), (colunas.start, largura), (linhas.stop, altura),
                                                              (colunas.stop, largura))]


def recortar(caminho, saida, qualquer_fundo=False):
    """
    O produto da foto em saida (PNG com transparência), com VEZES o tamanho dela. Devolve as medidas e as cores dele, ou só o "motivo"
    quando a foto não serve: no meio de um cenário, por exemplo, o recorte deixa pedaço de fora. qualquer_fundo: a foto que o Rafael
    mandou, que ele escolheu, vai de qualquer jeito, e a prova diz se o recorte ficou bom.
    """
    foto = cv2.imread(caminho, cv2.IMREAD_COLOR)
    if foto is None:
        return {"erro": "a foto não abre"}
    if not qualquer_fundo and not fundo_liso(foto):
        return {"motivo": FUNDO}
    alfa = contorno(foto)
    do_produto = medidas(alfa)
    motivo = por_que_nao_serve(do_produto, foto, LADO_DO_PRINT if qualquer_fundo else LADO_MENOR)
    if motivo:
        return {"motivo": motivo}
    feito = dict(do_produto, foto=[foto.shape[1], foto.shape[0]], cores=cores(foto, alfa))
    grande = nitida(foto)
    alfa = cv2.resize(alfa, (grande.shape[1], grande.shape[0]), interpolation=cv2.INTER_CUBIC)
    p = np.clip((alfa - 0.35) / 0.57, 0, 1)
    alfa = p * p * (3 - 2 * p)
    grande = np.clip(sem_o_fundo_na_beirada(grande, alfa), 0, 255)
    cv2.imwrite(saida, np.dstack([grande, alfa * 255]).round().astype(np.uint8))
    return feito


def instalar():
    motivo = baixar_o_modelo()
    if motivo:
        print(f"Modelo do recorte: não veio ({motivo})")
        return 1
    foto = np.full((300, 300, 3), 250, np.uint8)
    cv2.circle(foto, (150, 160), 80, (60, 90, 170), -1, cv2.LINE_AA)
    print(f"Modelo do recorte: pronto; o teste achou um produto de {medidas(contorno(foto))['area'] * 100:.0f}% da foto")
    return 0


def main(argumentos):
    if argumentos == ["instalar"]:
        return instalar()
    if len(argumentos) == 4 and argumentos[0] == "cortar":
        cortada = cortar(argumentos[1], argumentos[2], [float(valor) for valor in argumentos[3].split(",")])
        print(json.dumps({"caixa": cortada}))
        return 0 if cortada else 1
    if len(argumentos) not in (2, 3) or argumentos[2:] not in ([], ["--qualquer-fundo"]):
        print(__doc__)
        return 2
    print(json.dumps(recortar(argumentos[0], argumentos[1], bool(argumentos[2:]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

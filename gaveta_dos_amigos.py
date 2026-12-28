"""
A gaveta do grupo dos amigos: os vídeos prontos que esperam o próximo toque no Quero um vídeo 🎬. O servidor os prepara de manhã cedo
(JANELA), logo depois que a cota grátis da IA do dia se renova, sem a pressa do pedido na hora, e só guarda o que saiu bem editado
(por_que_nao_serve): o produto conferido com a foto do anúncio, a frase do começo e algo para ler do começo ao fim. O amigo que toca
recebe o vídeo em segundos, e a edição não gasta o Claude. Sem nenhum que sirva para ele, o vídeo é preparado na hora, como antes.

Cada vídeo guardado fica na chave CHAVE do banco (os passos, com QUEM no lugar da menção de quem vai pedir, os botões e o produto) e na
PASTA do servidor. Ele sai da fonte de todos (assistente_shopee_video.STATUS_NA_GAVETA) e vale por VALIDADE. A gaveta só enche de novo
no dia seguinte, com no máximo TENTATIVAS_POR_DIA edições por dia.

Quem usa: o assistente_shopee_video (preparar_para_a_gaveta guarda, e preparar_para_o_amigo entrega), o amigos_shopee_video (a tarefa
que enche a gaveta e a mensagem de quem vai receber um vídeo pronto) e o olhar_canais (o Claude vê cada um inteiro). O que ele acha ruim
sai pela marca, antes de ir a alguém (avisar.yml, acao=gaveta). O registro anota só rótulos, nunca o produto.

Pedido do Rafael de 27/12/2026 (0h15): "Se pudesse ser igual, ficaria legal, né? Desde que não gaste muito o meu Claude, que não demore
muito pra sair depois que a pessoa vem e clica". DECISOES.md, Shopee Vídeo.
"""
import hashlib
import logging
import os
import shutil
import sys
from datetime import datetime, timedelta

import db
import epocas
import registro_processos
from fuso import fuso_horario

logger = logging.getLogger(__name__)

# {"prontos": [envio], "dia": "AAAA-MM-DD", "tentativas": n, "fora": [ids dos que a gaveta olhou e não quis]}. De cada envio:
# "video_id", "arquivo" (o nome dele na PASTA), "passos", "botoes", "estilo", "item", "assinatura", "epoca" (a data do comércio com que o
# produto combinava) e "guardado_em".
CHAVE = "gaveta_dos_amigos"
PASTA = os.path.expanduser("~/shopee_video/gaveta")
TAMANHO = 2
# A cota grátis da IA se renova às 5h: de manhã cedo ela está inteira, e o grupo, parado.
JANELA = ("05:10", "09:00")
TENTATIVAS_POR_DIA = 4
VALIDADE = timedelta(days=7)
# Quem "pede" o vídeo da gaveta enquanto ele é preparado, e o lugar da menção de quem o recebe depois.
DONO, QUEM = "gaveta", "{quem_pediu}"
FORA_GUARDADOS = 60

# O que o vídeo da gaveta precisa ter (por_que_nao_serve). O comprido fica para o pedido na hora: sem cortes, ele cansa.
DURACAO_MINIMA, DURACAO_MAXIMA = 7.0, 32.0          # s
SEGUNDOS_POR_TEXTO = 7.0                            # um texto ou trecho de legenda a cada tanto, no máximo
VAO_SEM_TEXTO = 7.5                                 # s seguidos sem nada para ler
SEM_CONFERIR, COM_DEFEITO = "o produto não foi conferido com o vídeo", "o vídeo pronto tem defeito"
SEM_A_FRASE, POUCO_TEXTO, COM_VAO = "sem a frase do começo", "pouco texto na tela", "tempo demais sem nada para ler"

# O registro, só com rótulos fixos (o checkup conta).
REGISTRO = "shopee_video"
PROCESSO = "grupo dos amigos: gaveta"
GUARDADO, ENTREGUE, NAO_SERVE, SAIU = "guardado", "entregue", "não serve", "saiu da gaveta"
SEM_O_ANUNCIO, VELHO, SEM_O_ARQUIVO = "o anúncio saiu da Shopee", "passou da validade", "o arquivo sumiu"
FORA_DE_EPOCA = "a festa dele já passou"
VISTO_E_TIRADO = "o Claude viu e tirou"


def _agora(agora=None):
    return agora or datetime.now(fuso_horario)


def _padrao():
    return {"prontos": [], "dia": "", "tentativas": 0, "fora": []}


def ler():
    return {**_padrao(), **(db.ler_config(CHAVE, {}) or {})}


def _alterar(alterar):
    def com_padrao(dados):
        for chave, valor in _padrao().items():
            dados.setdefault(chave, valor)
        return alterar(dados)
    return db.atualizar_config(CHAVE, com_padrao, {})


def caminho(envio):
    return os.path.join(PASTA, envio.get("arquivo") or "")


def marca(envio):
    """As 8 primeiras letras do nome do arquivo: é por ela que o Claude, que viu o vídeo no olhar, o tira."""
    return (envio.get("arquivo") or "")[:8]


def _idade(envio, agora):
    try:
        quando = datetime.fromisoformat(envio.get("guardado_em") or "")
    except ValueError:
        return VALIDADE
    return _agora(agora) - (quando if quando.tzinfo else quando.replace(tzinfo=fuso_horario))


# --- O que serve ---

def no_tempo(duracao):
    """O vídeo tem o tempo dos da gaveta? O comprido demais nem é editado para ela."""
    return DURACAO_MINIMA <= (duracao or 0.0) <= DURACAO_MAXIMA


def _maior_vao(na_tela, duracao):
    """O tempo mais comprido do vídeo, em segundos, sem nenhum texto nem legenda na tela."""
    vao, ate = 0.0, 0.0
    for inicio, fim in sorted(na_tela):
        vao, ate = max(vao, inicio - ate), max(ate, fim)
    return max(vao, duracao - ate)


def por_que_nao_serve(anotado, conferido, duracao):
    """
    O porquê fixo de o vídeo recém-editado não ir à gaveta; "" quando ele serve. anotado: o que a edição anotou
    (edicao_video.editar_para_postar: "na_tela", o tempo de cada texto e legenda, e "refazer"; o assistente põe os "defeitos" do vídeo
    pronto); conferido: a IA disse que o produto do link é o do vídeo.
    """
    if not conferido:
        return SEM_CONFERIR
    if anotado.get("defeitos"):
        return COM_DEFEITO
    if not (anotado.get("refazer") or {}).get("cena"):
        return SEM_A_FRASE
    na_tela = [(float(inicio), float(fim)) for inicio, fim in anotado.get("na_tela") or ()]
    if len(na_tela) < max(2, duracao / SEGUNDOS_POR_TEXTO):
        return POUCO_TEXTO
    return COM_VAO if _maior_vao(na_tela, duracao) > VAO_SEM_TEXTO else ""


# --- A gaveta ---

def itens():
    """Os produtos (itemId) dos vídeos guardados: a gaveta não tem dois do mesmo."""
    return {envio["item"] for envio in ler()["prontos"] if envio.get("item")}


def de_fora():
    """Os vídeos que a gaveta já olhou e não quis: ficam para os pedidos na hora."""
    return set(ler()["fora"])


def deixar_de_fora(video_id, porque):
    """O vídeo editado que não serve para a gaveta: ele continua na fonte, e a gaveta não o tenta de novo."""
    _alterar(lambda dados: dados.update(fora=[*dados["fora"], video_id][-FORA_GUARDADOS:]))
    registro_processos.registrar(REGISTRO, PROCESSO, NAO_SERVE, porque, ok=None)


def guardar(envio, arquivo, agora=None):
    """Copia o vídeo pronto para a PASTA e põe o envio na gaveta; levanta o erro do disco para quem chama."""
    os.makedirs(PASTA, exist_ok=True)
    nome = hashlib.sha1(str(envio["video_id"]).encode()).hexdigest()[:16] + ".mp4"
    shutil.copyfile(arquivo, os.path.join(PASTA, nome))
    pronto = dict(envio, arquivo=nome, guardado_em=_agora(agora).isoformat())

    def alterar(dados):
        dados["prontos"] = [outro for outro in dados["prontos"] if outro.get("video_id") != envio["video_id"]] + [pronto]
        return len(dados["prontos"])
    quantos = _alterar(alterar)
    registro_processos.registrar(REGISTRO, PROCESSO, GUARDADO, f"{quantos} na gaveta", ok=True)


def tirar(video_id, porque=""):
    """Tira o vídeo da gaveta e do disco; porque: o de quem sai sem ter ido a ninguém, para o registro."""
    def alterar(dados):
        saem = [envio for envio in dados["prontos"] if envio.get("video_id") == video_id]
        dados["prontos"] = [envio for envio in dados["prontos"] if envio.get("video_id") != video_id]
        return saem
    for envio in _alterar(alterar) or ():
        try:
            os.remove(caminho(envio))
        except OSError:
            pass
        registro_processos.registrar(REGISTRO, PROCESSO, SAIU if porque else ENTREGUE, porque, ok=None if porque else True)


def os_que_servem(recebidos=(), agora=None):
    """
    Os vídeos prontos para quem já recebeu os produtos recebidos (itemId), do mais velho para o mais novo; saem o vencido e o da festa
    que passou enquanto ele esperava.
    """
    servem, passaram = [], {nome for _data, nome in epocas.festas_que_passaram(agora)}
    for envio in ler()["prontos"]:
        if _idade(envio, agora) >= VALIDADE:
            tirar(envio.get("video_id"), VELHO)
        elif envio.get("epoca") in passaram:
            tirar(envio.get("video_id"), FORA_DE_EPOCA)
        elif not os.path.exists(caminho(envio)):
            tirar(envio.get("video_id"), SEM_O_ARQUIVO)
        elif envio.get("item") not in recebidos:
            servem.append(envio)
    return servem


# --- A hora de encher ---

def hora_de_encher(agora=None):
    """Falta vídeo na gaveta, e ainda cabe uma edição para ela nesta manhã?"""
    momento, dados = _agora(agora), ler()
    if not JANELA[0] <= momento.strftime("%H:%M") < JANELA[1]:
        return False
    feitas = dados["tentativas"] if dados["dia"] == momento.strftime("%Y-%m-%d") else 0
    return feitas < TENTATIVAS_POR_DIA and len(os_que_servem(agora=agora)) < TAMANHO


def contar_a_tentativa(agora=None):
    """Mais uma edição do dia para a gaveta, contada antes de começar: a que um deploy corta no meio também conta."""
    dia = _agora(agora).strftime("%Y-%m-%d")

    def alterar(dados):
        dados["tentativas"] = (dados["tentativas"] if dados["dia"] == dia else 0) + 1
        dados["dia"] = dia
    _alterar(alterar)


def main(argumentos):
    """tirar MARCA: o vídeo que o Claude viu no olhar e achou ruim sai da gaveta. No log, só os números."""
    acao, _, alvo = (argumentos[0] if len(argumentos) == 1 else "").partition(":")
    if acao != "tirar" or not alvo:
        print("uso: gaveta_dos_amigos.py tirar:MARCA")
        return 2
    achados = [envio for envio in ler()["prontos"] if marca(envio) == alvo.strip().lower()]
    for envio in achados:
        tirar(envio.get("video_id"), VISTO_E_TIRADO)
    print(f"{'✅ Tirado' if achados else '❌ Nenhum vídeo com essa marca'}; {len(ler()['prontos'])} na gaveta")
    return 0 if achados else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

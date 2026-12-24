#!/usr/bin/env python3
"""
Os artigos da Central de Ajuda do Afiliado Shopee que o Claude ainda não leu, para a rotina das Diretrizes da Shopee
Vídeo (toda segunda): a regra nova quase sempre chega num artigo novo, e não na página das diretrizes, que é a que a
rotina compara. A busca da Central não tem data, e o número do artigo cresce com o tempo: o que não está na lista dos
lidos (artigos_da_central.txt, ao lado) é novo ou nunca foi visto.

    python3 -I .claude/scripts/artigos_da_central.py            # mostra os que faltam ler, do mais novo para o mais velho
    python3 -I .claude/scripts/artigos_da_central.py --lidos    # e os põe na lista dos lidos (depois de ler cada um)

Só lê a Central, sem login. Um artigo abre com a API dela (CLAUDE.md, Regras da Shopee).
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

BUSCA = "https://help.shopee.com.br/api/inhouse/hc/mobile/v1/articles/search"
PORTAL_DO_AFILIADO = 10
LIDOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artigos_da_central.txt")
PAGINAS = 5
POR_PAGINA = 10
# A busca só responde por palavra: estas cobrem os assuntos dos robôs e do afiliado.
PALAVRAS = (
    "vídeo", "Shopee Video", "live", "comissão", "afiliado", "punição", "pontos", "relevância do produto",
    "inteligência artificial", "saúde", "cupom", "link", "banimento", "diretrizes", "direitos autorais", "marca",
    "contrafeito", "conta suspensa", "pagamento", "comissão extra", "campanha", "criador", "TikTok", "Instagram",
    "WhatsApp Telegram grupo", "anúncios", "YouTube", "Meta", "ranking", "nível de afiliado", "saque", "nota fiscal",
    "vitrine", "comentário", "denunciar", "reutilização vídeo", "bebida", "suplemento", "cosmético", "música")


def buscar(palavra):
    """{número: título} dos artigos que a busca da Central dá para a palavra; vazio quando ela não responde."""
    achados = {}
    for pagina in range(1, PAGINAS + 1):
        pedido = ["curl", "-sS", "-m", "30", "-G", BUSCA]
        for chave, valor in (("keyword", palavra), ("frontend_id", PORTAL_DO_AFILIADO), ("page", pagina),
                             ("size", POR_PAGINA)):
            pedido += ["--data-urlencode", f"{chave}={valor}"]
        try:
            resposta = json.loads(subprocess.run(pedido, capture_output=True, text=True, timeout=40).stdout)
        except (OSError, ValueError, subprocess.SubprocessError):
            break
        artigos = (resposta.get("data") or resposta).get("hits") or []
        for artigo in artigos:
            titulo = re.sub("<[^>]+>", "", (artigo.get("highlight") or {}).get("title") or "")
            achados[int(artigo["id"])] = " ".join(titulo.split())
        if len(artigos) < POR_PAGINA:
            break
    return achados


def ler_os_lidos(caminho=LIDOS):
    """{número: título} da lista dos lidos: uma linha por artigo, "número título"."""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            linhas = [linha.split(None, 1) for linha in arquivo if linha.strip()]
    except OSError:
        return {}
    return {int(linha[0]): (linha[1].strip() if len(linha) > 1 else "") for linha in linhas}


def guardar_os_lidos(lidos, caminho=LIDOS):
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.writelines(f"{numero} {lidos[numero]}\n" for numero in sorted(lidos))


def main(argumentos):
    achados = {}
    with ThreadPoolExecutor(4) as varios:
        for resposta in varios.map(buscar, PALAVRAS):
            achados.update({numero: titulo or achados.get(numero, "") for numero, titulo in resposta.items()})
    if not achados:
        print("A busca da Central não respondeu.")
        return 1
    lidos = ler_os_lidos()
    novos = {numero: titulo for numero, titulo in achados.items() if numero not in lidos}
    print(f"{len(achados)} artigos na busca, {len(novos)} por ler")
    for numero in sorted(novos, reverse=True):
        print(f"{numero} {novos[numero]}")
    if argumentos == ["--lidos"]:
        guardar_os_lidos({**lidos, **achados})
        print("Postos na lista dos lidos.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

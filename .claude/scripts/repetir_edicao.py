#!/usr/bin/env python3
"""
A edição de um vídeo que o servidor fez sozinho, repetida aqui: o mesmo vídeo, a mesma foto e as mesmas respostas da IA (o caderno dela:
caderno_da_edicao), com o código desta pasta. O erro visto no vídeo que saiu acontece de novo na frente do Claude, e o conserto é
conferido no próprio vídeo, sem gastar a IA e sem mexer em nada do servidor. Pedido do Rafael (27/12/2026, 19h29 e 19h35, os erros dos
vídeos da Fábrica viram conserto no robô): DECISOES.md, Trabalho com o Claude. Ferramenta do Claude, fora dos robôs.

    python3 .claude/scripts/repetir_edicao.py PASTA_DO_OLHAR/caderno_MARCA SAIDA.mp4 [--estilo normal|zoeira|dinamico]

A pasta é a do pacote aberto do olhar_canais.yml. Mostra o que saiu no servidor e o que saiu agora, os pedidos à IA que o conserto fez a
mais (sem resposta guardada: contam como a IA sem responder) e os que deixou de fazer, e as folhas do vídeo inteiro. --estilo: a mesma
edição noutro estilo; as respostas de um estilo não servem no outro, e os textos dele ficam de fora.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
os.environ.setdefault("GEMINI_API_KEY", "x")        # os módulos do robô as pedem ao abrir; aqui ninguém chama a IA nem o Telegram
os.environ.setdefault("BOT_TOKEN", "1:a")


class Respostas:
    """As respostas guardadas, devolvidas a quem fez cada pedido, na ordem em que chegaram a ele."""

    def __init__(self, guardadas):
        self.por_quem, self.a_mais = {}, []
        for resposta in guardadas:
            self.por_quem.setdefault(resposta["quem"], []).append(resposta["resposta"])

    def proxima(self, quem):
        fila = self.por_quem.get(quem) or []
        if fila:
            return fila.pop(0)
        self.a_mais.append(quem)
        return None

    def sobraram(self):
        return [quem for quem, fila in self.por_quem.items() for _ in fila]


def ler(prefixo):
    """(dados, foto, vídeo) do caderno."""
    with open(f"{prefixo}.json", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    foto = b""
    if os.path.isfile(f"{prefixo}.jpg"):
        with open(f"{prefixo}.jpg", "rb") as arquivo:
            foto = arquivo.read()
    return dados, foto, os.path.abspath(f"{prefixo}.mp4")


def preparar(dados, video, respostas):
    """O banco novo desta pasta e os módulos do robô como estavam na edição do servidor: o painel, as respostas, a fala e a abertura."""
    import api_gemini
    import caderno_da_edicao
    import cena_da_frase
    import db
    import edicao_video
    import narracao_shopee_video
    import registro_processos
    import videos
    painel, anotado = dados.get("painel") or {}, dados.get("anotado") or {}
    with db.conexao() as conexao:
        conexao.execute("CREATE TABLE IF NOT EXISTS configuracoes (chave TEXT PRIMARY KEY, valor TEXT)")
    db.salvar_config("shopee_video", {"edicao_ligada": True, edicao_video.CHAVE_DA_CAPA: bool(painel.get("capa", True)),
                                      "edicao_escolhas": painel.get("escolhas") or {},
                                      edicao_video.MUSICA_DA_VEZ: painel.get("musica") or 0})
    registro_processos.registrar = lambda *a, **k: print("  registro:", " | ".join(str(parte) for parte in a[1:4] if parte), flush=True)

    async def guardada(*_pedido, **_mais):
        return respostas.proxima(api_gemini._quem_pediu())
    api_gemini.gerar_texto_gemini = api_gemini.analisar_video_gemini = guardada
    if dados.get("fala") is not None:
        videos.lembrar_a_fala(video, [tuple(palavra) for palavra in dados["fala"]])
    if dados.get("por_baixo_da_voz"):
        # A nossa música, pelo nome dela, ou a do próprio vídeo, na cópia que veio com o caderno.
        musica, segundo, mudou = dados["por_baixo_da_voz"]
        dele = f"{video[:-len('.mp4')]}.{caderno_da_edicao.SOM_DE_BAIXO}"
        videos.lembrar_o_fundo(video, os.path.join(edicao_video.PASTA_DA_MIDIA, musica) if musica else dele, segundo, mudou, bool(musica))
    # A legenda do vídeo narrado é o texto que a nossa voz leu, que o servidor só tem na memória dele.
    roteiro = [tuple(frase) for frase in dados.get("roteiro") or []]
    if roteiro:
        narracao_shopee_video.legendas_do_roteiro = lambda _video: roteiro
    cena = (anotado.get("refazer") or {}).get("cena")
    if cena in cena_da_frase.CENAS:
        cena_da_frase.escolher = lambda *a, **k: cena
    formula, textos_da_tela = anotado.get("formula"), edicao_video.textos_da_tela
    if formula is not None:
        edicao_video.textos_da_tela = lambda *a, **k: textos_da_tela(*a, **dict(k, formula=formula))


def argumentos_da_edicao(dados, estilo=None):
    """Os argumentos do editar_para_postar no servidor; a vez e o sorteio da fórmula da frase ficam de fora, já decididos (preparar)."""
    argumentos = {chave: valor for chave, valor in (dados.get("argumentos") or {}).items()
                  if chave not in ("medir_a_abertura", "sortear_a_abertura")}
    return dict(argumentos, estilo=estilo) if estilo is not None else argumentos


def repetir(prefixo, saida, estilo=None):
    """A edição de novo, em saida. Devolve (o que saiu no servidor, o que saiu agora, as respostas, o que foi anotado)."""
    import edicao_video
    dados, foto, video = ler(prefixo)
    respostas, anotado = Respostas(dados.get("respostas") or []), {}
    preparar(dados, video, respostas)
    feito = edicao_video.editar_para_postar(video, foto, saida, dados.get("produto") or "", anotar=anotado,
                                            **argumentos_da_edicao(dados, estilo))
    return dados.get("feito"), list(feito), respostas, anotado


def folhas(video, prefixo):
    """As folhas do vídeo inteiro, com o que o app corta e tapa, as mesmas do como_ele_ve.py."""
    caminho = os.path.join(RAIZ, ".claude", "scripts", "como_ele_ve.py")
    modulo = importlib.util.module_from_spec(importlib.util.spec_from_file_location("como_ele_ve", caminho))
    modulo.__spec__.loader.exec_module(modulo)
    return modulo.folhas(video, prefixo)


def main():
    leitor = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    leitor.add_argument("caderno")
    leitor.add_argument("saida")
    leitor.add_argument("--estilo", choices=("normal", "zoeira", "dinamico"))
    pedido = leitor.parse_args()
    caderno, saida = os.path.abspath(pedido.caderno.removesuffix(".json")), os.path.abspath(pedido.saida)
    comeco = time.time()
    with tempfile.TemporaryDirectory(prefix="repetir_") as pasta:
        os.chdir(pasta)         # o banco desta edição nasce e some com a pasta
        no_servidor, agora, respostas, anotado = repetir(caderno, saida, pedido.estilo)
        os.chdir(RAIZ)
    print(f"No servidor: {no_servidor}\nAgora: {agora} ({time.time() - comeco:.0f} s)")
    print(f"Pedidos à IA sem resposta guardada: {respostas.a_mais or 'nenhum'}")
    print(f"Respostas que sobraram: {respostas.sobraram() or 'nenhuma'}")
    with open(f"{os.path.splitext(saida)[0]}.json", "w", encoding="utf-8") as arquivo:
        json.dump(anotado, arquivo, ensure_ascii=False, default=str)
    if agora[0]:
        return 1
    for folha in folhas(saida, os.path.splitext(saida)[0]):
        print(folha)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except subprocess.CalledProcessError as erro:
        sys.exit(f"❌ {erro}")

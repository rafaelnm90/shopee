"""
Os vídeos do robô da Shopee Vídeo que vão ao Canal Afiliados (o canal principal) depois
de postados: o robô (robo_shopee_video, que roda à parte do bot) deixa aqui o pedido,
com uma cópia do vídeo, o link do post e os links dos produtos, e o bot_mestre, que
cuida da fila do canal, põe o vídeo na fila no padrão do canal
(levar_videos_do_robo_ao_canal). Os pedidos ficam na chave canal_afiliados_do_robo de
configuracoes, gravada sem um processo apagar o que o outro gravou (db.atualizar_config).
A cópia que sobra sai na faxina do disco do bot_mestre (faxina), e o checkup cobra o
pedido que demora a entrar na fila (parados).
Decisões do Rafael (28/10, P62 a P64): DECISOES.md, Canal principal.

Contra o loop (pedido do Rafael, 30/10): o Espião traz o canal para a fila do Viral, e o
robô e o modo assistente pegam os vídeos do Viral. Eles deixam de fora o que veio do canal
(CANAL) e o arquivo que o robô já levou ao canal (ja_foi_ao_canal, pela marca guardada no
pedido), venha de onde vier. O vídeo vai só ao canal; o que chega aos outros grupos (o
Viral, pelo Espião) segue os painéis de cada robô (pedido do Rafael de 28/11: DECISOES.md,
Canal principal).
"""
import os
import shutil
import time
from datetime import datetime, timedelta

import db
import videos
from fuso import fuso_horario

CHAVE = "canal_afiliados_do_robo"
# O Canal Afiliados (@shopee_video_afiliado), pelo id com que o Espião guarda a origem do que
# pega dele (chat_origem da fila do Viral).
CANAL = "-1003909405581"
# As marcas (SHA-256) dos arquivos que o robô levou ao canal: o mesmo vídeo que volta por outro
# caminho (o canal espelhado num grupo que o Espião vigia) é reconhecido pelo arquivo. Ficam as
# MARCAS_GUARDADAS mais novas.
MARCAS_GUARDADAS = 500
# A cópia do vídeo fica aqui até ir ao ar: a fila do canal a apaga depois do post, e a do
# rascunho o robô apaga sozinho depois de usada.
PASTA = os.path.expanduser("~/shopee_video/canal")
# A cópia que saiu da fila sem ir ao ar (o Rafael a excluiu, ou o envio deu erro) sai na
# faxina do disco do bot_mestre depois deste prazo: antes dele, a cópia pode estar entre o
# robô copiar o vídeo e guardar o pedido.
HORAS_PROTEGIDAS = 24
# Campos da chave que nenhum código lê nem grava (a espera do Grupo Público): a faxina os tira, para
# nada ficar parado no banco.
CAMPOS_SEM_USO = ("publico", "publico_ultimo_envio")


def pedir(ident, arquivo, link_post, links, produto="", agora=None, numeros=None, preco=None):
    """
    Guarda o pedido do rascunho ident, com uma cópia do vídeo. O mesmo rascunho pedido de
    novo troca o pedido, não dobra. numeros: a (nota, vendidos) de cada link dos produtos, na
    ordem deles, ou None no que a API não deu (P326 2). preco: o "a partir de" do produto do
    vídeo, nos dias do cupom do vídeo com valor e mínimo (P338 1). Devolve o caminho da cópia.
    """
    os.makedirs(PASTA, exist_ok=True)
    copia = os.path.join(PASTA, f"{ident}.mp4")
    shutil.copyfile(arquivo, copia)
    marca = videos.calcular_hash_video(copia)
    pedido = {"id": ident, "arquivo": copia, "link_post": link_post, "links": list(links or []),
              "numeros": [list(n) if n else None for n in numeros or []],
              "produto": produto or "", "tentativas": 0, "preco": preco,
              "pedido_em": (agora or datetime.now(fuso_horario)).strftime("%Y-%m-%d %H:%M:%S")}

    def trocar(dados):
        dados["pedidos"] = [p for p in dados.get("pedidos", []) if p.get("id") != ident] + [pedido]
        marcas = dados.get("marcas", [])
        if marca and marca not in marcas:
            dados["marcas"] = (marcas + [marca])[-MARCAS_GUARDADAS:]
    db.atualizar_config(CHAVE, trocar)
    return copia


def ja_foi_ao_canal(arquivo):
    """True se o arquivo é o de um vídeo que o robô levou ao canal (pela marca do pedido)."""
    marcas = db.ler_config(CHAVE, {}).get("marcas", [])
    return bool(marcas) and videos.calcular_hash_video(arquivo) in marcas


def pendentes():
    """Os pedidos que ainda não entraram na fila do canal, do mais velho para o mais novo."""
    return list(db.ler_config(CHAVE, {}).get("pedidos", []))


def atualizar(ident, **campos):
    """Muda campos do pedido (o número reservado, as tentativas)."""
    def mudar(dados):
        for pedido in dados.get("pedidos", []):
            if pedido.get("id") == ident:
                pedido.update(campos)
    db.atualizar_config(CHAVE, mudar)


def concluir(ident):
    """Tira o pedido da lista: entrou na fila do canal ou ficou de fora de vez."""
    def tirar(dados):
        dados["pedidos"] = [p for p in dados.get("pedidos", []) if p.get("id") != ident]
    db.atualizar_config(CHAVE, tirar)


def parados(minutos, agora=None):
    """Quantos pedidos esperam há mais de `minutos` para entrar na fila do canal (o checkup cobra)."""
    limite = ((agora or datetime.now(fuso_horario)) - timedelta(minutes=minutos)).strftime("%Y-%m-%d %H:%M:%S")
    return sum(1 for pedido in pendentes() if (pedido.get("pedido_em") or "") <= limite)


def faxina():
    """
    Apaga da PASTA as cópias que nem um pedido nem um vídeo pendente da fila do canal usam mais,
    passadas HORAS_PROTEGIDAS, e tira da chave os CAMPOS_SEM_USO. Devolve (quantas, bytes).
    """
    if any(campo in db.ler_config(CHAVE, {}) for campo in CAMPOS_SEM_USO):
        db.atualizar_config(CHAVE, lambda dados: [dados.pop(campo, None) for campo in CAMPOS_SEM_USO])
    if not os.path.isdir(PASTA):
        return 0, 0
    em_uso = {os.path.abspath(pedido["arquivo"]) for pedido in pendentes() if pedido.get("arquivo")}
    with db.conexao() as conexao:
        em_uso |= {os.path.abspath(caminho) for (caminho,) in conexao.execute(
            "SELECT caminho_video FROM fila_postagens WHERE status = 'PENDENTE' AND caminho_video IS NOT NULL")}
    limite = time.time() - HORAS_PROTEGIDAS * 3600
    removidos = liberados = 0
    for nome in os.listdir(PASTA):
        caminho = os.path.abspath(os.path.join(PASTA, nome))
        try:
            if caminho in em_uso or os.path.getmtime(caminho) > limite:
                continue
            tamanho = os.path.getsize(caminho)
            os.remove(caminho)
        except OSError:
            continue
        removidos += 1
        liberados += tamanho
    return removidos, liberados

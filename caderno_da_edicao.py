"""
O caderno da edição: cada vídeo que o servidor edita sozinho fica guardado uns dias como a edição o recebeu, com a foto do anúncio, o que a
IA respondeu e o que saiu. Com ele, o Claude repete no ambiente dele a mesma edição, vê o erro acontecer, conserta o robô e confere o
conserto no próprio vídeo que saiu errado, sem gastar a IA. Pedido do Rafael (27/12/2026, 19h29 e 19h35, os erros dos vídeos da Fábrica
viram conserto no robô): DECISOES.md, Trabalho com o Claude.

Quem usa: o modo assistente, o grupo dos amigos e a gaveta dele (assistente_shopee_video) e os rascunhos do robô (robo_shopee_video), que
editam por aqui (editar); o olhar_canais, que leva os cadernos novos cifrados ao Claude (novos, levar); e o
.claude/scripts/repetir_edicao.py, que repete a edição de um deles. Guarda os GUARDADOS mais novos, por até DIAS dias, e nada daqui vai
a log, a canal ou ao banco. Uma falha ao guardar nunca atrapalha a edição.
"""
import json
import logging
import os
import re
import shutil
from datetime import datetime, timedelta

import db
import narracao_shopee_video
import videos

logger = logging.getLogger(__name__)

LIGADO = True
PASTA = os.path.expanduser("~/shopee_video/cadernos")
GUARDADOS, DIAS = 12, 3
MAIOR_VIDEO = 60 * 1024 * 1024      # bytes; o maior fica sem caderno
DADOS, FOTO, VIDEO = "dados.json", "foto.jpg", "video.mp4"
# O som do próprio vídeo que ficou por baixo da nossa narração, numa cópia pequena dele: a abertura toca a música dele, e sem ela a edição
# repetida pelo Claude abria muda (visto em 01/01/2027).
SOM_DE_BAIXO, LARGURA_DO_SOM_DE_BAIXO = "som_de_baixo.mp4", 160
FORMATO_DA_MARCA = "%Y%m%d-%H%M%S"
# O vídeo vai ao Claude como a edição o recebeu, para a repetição sair igual (numa cópia mais leve, o leitor de texto vê outra coisa, e a
# miniatura muda de lugar). Só o maior que isto, em bytes, vai numa cópia leve, porque o pacote do olhar tem limite de tamanho.
CABE_COMO_VEIO, LARGURA_DA_COPIA = 10 * 1024 * 1024, 720


def editar(de_quem, video, foto, destino, produto="", **mais):
    """
    O edicao_video.editar_para_postar, com os mesmos argumentos e a mesma resposta, e o caderno do vídeo guardado. de_quem: uma palavra só
    ("assistente", "amigo", "rascunho"), que vai no nome dele. O erro no meio da edição também fica no caderno e segue para quem chamou.
    """
    import edicao_video
    if not LIGADO:
        return edicao_video.editar_para_postar(video, foto, destino, produto, **mais)
    import api_gemini    # aqui dentro: o Claude abre o pacote do olhar sem a chave da IA
    painel = _do_painel()
    with api_gemini.anotando() as respostas:
        try:
            feito = edicao_video.editar_para_postar(video, foto, destino, produto, **mais)
        except Exception as e:
            guardar(de_quem, video, foto, produto, mais, respostas, (f"erro ({type(e).__name__})", "", ""), painel)
            raise
    guardar(de_quem, video, foto, produto, mais, respostas, feito, painel)
    return feito


def _do_painel():
    """O que a edição lê do banco, como estava antes dela: os itens do painel, a capa com a frase e a música da vez no rodízio."""
    import edicao_video
    try:
        return {"escolhas": edicao_video.escolhas_do_painel(), "capa": edicao_video.capa_ligada(),
                "musica": (db.ler_config("shopee_video", {}) or {}).get(edicao_video.MUSICA_DA_VEZ)}
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] O caderno da edição vai sem o painel: {type(e).__name__}")
        return {}


def _sem_os_bytes(dados):
    """O dict sem os valores em bytes, como a foto do anúncio, que fica no arquivo dela."""
    return {chave: valor for chave, valor in (dados or {}).items() if not isinstance(valor, (bytes, bytearray))}


def _por_baixo_da_voz(video, pasta):
    """
    [o nome, o segundo em que ela começa, quantos dB mudou] da música por baixo da narração (videos.fundo_da_voz): a nossa, pelo nome do
    arquivo dela, ou a do próprio vídeo, sem nome e com a cópia dele na pasta (SOM_DE_BAIXO); [] no que não foi narrado.
    """
    arquivo, segundo, mudou, nossa = videos.fundo_da_voz(video) or ("", 0.0, 0.0, False)
    if nossa:
        return [os.path.basename(arquivo), segundo, mudou]
    copiado = arquivo and videos.copia_leve(arquivo, os.path.join(pasta, SOM_DE_BAIXO), largura=LARGURA_DO_SOM_DE_BAIXO)
    return ["", segundo, mudou] if copiado else []


def guardar(de_quem, video, foto, produto, argumentos, respostas, feito, painel=None, agora=None):
    """
    O caderno de uma edição, numa pasta própria (a marca dela: a hora e de quem foi): o vídeo como a edição o recebeu, a foto do anúncio
    e o dados.json. Devolve a marca, ou "" quando não guardou.
    """
    pasta = ""
    try:
        if os.path.getsize(video) > MAIOR_VIDEO:
            return ""
        marca = f"{agora or datetime.now():{FORMATO_DA_MARCA}}-{de_quem}"
        pasta = os.path.join(PASTA, marca)
        os.makedirs(pasta, exist_ok=True)
        shutil.copyfile(video, os.path.join(pasta, VIDEO))
        if foto:
            with open(os.path.join(pasta, FOTO), "wb") as arquivo:
                arquivo.write(foto)
        dados = {
            "produto": produto, "de_quem": de_quem,
            # A 2ª foto dos produtos a mais não vem: a miniatura só troca de imagem com ela.
            "argumentos": {chave: valor for chave, valor in argumentos.items() if chave not in ("anotar", "outras_fotos")},
            "anotado": _sem_os_bytes(argumentos.get("anotar")), "respostas": list(respostas), "feito": list(feito),
            "fala": videos.fala_lembrada(video), "por_baixo_da_voz": _por_baixo_da_voz(video, pasta),
            "roteiro": narracao_shopee_video.legendas_do_roteiro(video),
            "fala_escrita": narracao_shopee_video.escrita_do_roteiro(video), "painel": painel or {},
        }
        with open(os.path.join(pasta, DADOS), "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, default=str)
        _faxina(agora)
        return marca
    except Exception as e:
        logger.warning(f"⚠️ [Shopee Vídeo] O caderno da edição não foi guardado: {type(e).__name__}")
        if pasta:
            shutil.rmtree(pasta, ignore_errors=True)
        return ""


def _guardados():
    """As marcas dos cadernos inteiros, os mais novos antes."""
    try:
        marcas = os.listdir(PASTA)
    except OSError:
        return []
    return sorted((marca for marca in marcas if re.match(r"\d{8}-\d{6}-", marca) and os.path.isfile(os.path.join(PASTA, marca, DADOS))),
                  reverse=True)


def _faxina(agora=None):
    """Fora os cadernos além dos GUARDADOS mais novos e os de mais de DIAS dias."""
    limite = f"{(agora or datetime.now()) - timedelta(days=DIAS):{FORMATO_DA_MARCA}}"
    for posicao, marca in enumerate(_guardados()):
        if posicao >= GUARDADOS or marca < limite:
            shutil.rmtree(os.path.join(PASTA, marca), ignore_errors=True)


def novos(desde, quantos):
    """As marcas dos cadernos de desde (datetime) em diante, os mais novos antes, no máximo quantos."""
    return [marca for marca in _guardados() if marca >= f"{desde:{FORMATO_DA_MARCA}}"][:quantos]


def levar(marca, destino):
    """
    O caderno copiado em destino, com o nome dele na frente de cada arquivo (caderno_MARCA.json, .jpg, .som_de_baixo.mp4 e .mp4, este numa
    cópia leve quando é grande): o tamanho do vídeo que foi, em bytes, ou 0 quando ele não foi.
    """
    pasta, nome = os.path.join(PASTA, marca), os.path.join(destino, f"caderno_{marca}")
    try:
        shutil.copyfile(os.path.join(pasta, DADOS), f"{nome}.json")
        if os.path.isfile(os.path.join(pasta, FOTO)):
            shutil.copyfile(os.path.join(pasta, FOTO), f"{nome}.jpg")
        if os.path.isfile(os.path.join(pasta, SOM_DE_BAIXO)):
            shutil.copyfile(os.path.join(pasta, SOM_DE_BAIXO), f"{nome}.{SOM_DE_BAIXO}")
        video = os.path.join(pasta, VIDEO)
        if os.path.getsize(video) <= CABE_COMO_VEIO:
            shutil.copyfile(video, f"{nome}.mp4")
        elif not videos.copia_leve(video, f"{nome}.mp4", largura=LARGURA_DA_COPIA):
            return 0
        return os.path.getsize(f"{nome}.mp4")
    except OSError as e:
        logger.warning(f"⚠️ [Olhar] Um caderno da edição não foi no pacote: {type(e).__name__}")
        return 0

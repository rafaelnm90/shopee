#!/usr/bin/env python3
"""
O vídeo que o Claude fez e que serve para postar, no privado do Rafael já com o link do produto, os textos e os botões.

Em 25/12/2026, às 20h54, e em 26/12, à 0h34, o Rafael gostou de um vídeo que o Claude tinha mandado só para mostrar e precisou pedir
o resto: "Qual o link e textos para postar?" e "eu gostaria do link para postar o vídeo no Shopee vídeo com o link". Daqui em diante, o
que serve para postar chega como os vídeos do modo assistente: o vídeo, os passos com o preço e a comissão de hoje, os botões de
copiar e o Postei ✅, e entra nas mesmas contas (o produto não volta em 7 dias, as vendas e as visualizações do estilo).
DECISOES.md, Trabalho com o Claude.

O caminho:
- o vídeo pronto vai antes à pasta das mudanças do servidor, no pacote dos editados (os mudanca_*.mp4 do edicao_claude.receber);
- o Claude cifra o JSON (rotinas.py cifrar) e manda pelo avisar.yml (acao=video-para-postar);
- o servidor confere o anúncio de hoje pela API de afiliado e manda. Sem o anúncio, o vídeo ou um dos textos, nada vai.

    python3 video_para_postar.py mandar TEXTO_CIFRADO     # no servidor (avisar.yml)

O JSON: {"video": "mudanca_x.mp4", "link": "o do produto" (ou "anuncio", o começo do nome do anúncio de um produto dos campeões ou das
Ofertas Exclusivas, que o servidor acha sozinho), "titulo", "comentario", "nome" (o do cartão do vídeo), "porque" (a escolha do
produto) e, opcionais, "feito_por_ia" e "narrado" (os dois pedem o Rótulo de IA), "com_memes", "abertura" (o nome dela,
cena_da_frase.CENAS) e "nota"}. O log diz só se foi.
"""
import asyncio
import json
import os
import sys
from datetime import datetime

import assistente_shopee_video as assistente
import espera_do_claude
import mudancas_rafael
import registro_processos
import videos
from fuso import fuso_horario

PROCESSO = "vídeo do Claude para postar"
MANDADO = "mandado com o link e os textos"
SEM_O_VIDEO, SEM_OS_TEXTOS = "o vídeo não está na pasta do servidor", "falta o título, o comentário ou o nome no vídeo"
FORA_DO_TAMANHO, SEM_O_PRODUTO = "o título ou o nome passa do tamanho do app", "a API não deu o produto do link"
# Os textos que o Rafael cola: sem um deles, ele teria de pedir de novo.
OS_TEXTOS = ("titulo", "comentario", "nome")


def o_que_falta(dados, arquivo):
    """O porquê fixo de o vídeo não poder ir ao Rafael; "" com tudo certo."""
    if not str(dados.get("video") or "").startswith("mudanca_") or not os.path.isfile(arquivo):
        return SEM_O_VIDEO
    if not all(str(dados.get(campo) or "").strip() for campo in OS_TEXTOS):
        return SEM_OS_TEXTOS
    if assistente.tamanho_no_app(dados["titulo"]) > assistente.TITULO_MAX or len(dados["nome"]) > assistente.LETRAS_DO_NOME_NO_VIDEO[1]:
        return FORA_DO_TAMANHO
    return ""


async def mandar(bot, admin_id, dados, agora=None):
    """Manda o vídeo com os passos ao privado do Rafael e o anota entre os do modo assistente. Devolve a frase fixa do que aconteceu."""
    import painel_video_do_produto
    agora = agora or datetime.now(fuso_horario)
    arquivo = os.path.join(mudancas_rafael.PASTA_DOS_VIDEOS, os.path.basename(str(dados.get("video") or "")))
    porque = o_que_falta(dados, arquivo)
    produto = None if porque else (await painel_video_do_produto.o_que_o_claude_pediu(
        {"link": dados.get("link"), "nome": dados.get("anuncio") or ""}))[0]
    if porque or not produto:
        return porque or SEM_O_PRODUTO
    ident = f"{assistente.DO_CLAUDE}:{agora:%Y%m%d%H%M%S}"
    textos = {"titulo": dados["titulo"], "comentario": dados["comentario"], "feito_por_ia": bool(dados.get("feito_por_ia"))}
    nomes, narrado = {produto["nome"]: dados["nome"]}, bool(dados.get("narrado"))
    escolha = {**{campo: produto.get(campo) for campo in ("valor", "vendas", "nota")}, "pedido": True,
               "do_claude": str(dados.get("porque") or "ele paga bem").strip().rstrip(".")}
    passos = assistente.montar_mensagem(textos, [produto], produto["link"], nomes=nomes, narrado=narrado, escolha=escolha,
                                        conferencia=assistente.CONFERIDO, id_unico=ident)
    envio = {"tipo": espera_do_claude.DO_RAFAEL, "video_id": ident, "passos": passos, "do_claude": True,
             "com_memes": bool(dados.get("com_memes")), "abertura": str(dados.get("abertura") or ""),
             "botoes": assistente.o_que_os_botoes_levam(textos, [produto], produto["link"], nomes),
             "registro": {"item": produto["item"], "assinatura": await asyncio.to_thread(videos.assinatura_do_video, arquivo)},
             "para_voltar": assistente.para_voltar(textos, [produto], produto["link"], nomes, narrado)}
    await assistente.entregar_o_envio(bot, admin_id, envio, arquivo, agora=agora, aviso=assistente.nota_do_claude(dados.get("nota")))
    os.remove(arquivo)
    return MANDADO


async def _pelo_bot(dados):
    from aiogram import Bot
    from dotenv import load_dotenv

    import avisar_rafael
    load_dotenv(os.path.join(avisar_rafael.PASTA, ".env"))
    bot = Bot(token=os.environ["TELEGRAM_TOKEN"])
    try:
        return await mandar(bot, avisar_rafael.admin_id(), dados)
    finally:
        await bot.session.close()


def main(argumentos):
    if len(argumentos) != 2 or argumentos[0] != "mandar":
        print("uso: video_para_postar.py mandar TEXTO_CIFRADO (rotinas.py cifrar)")
        return 2
    from cryptography.fernet import Fernet, InvalidToken

    import registro_privado
    try:
        dados = json.loads(Fernet(registro_privado.chave()).decrypt(argumentos[1].strip().encode()))
    except (InvalidToken, ValueError) as erro:
        print(f"❌ Falhou: o texto cifrado não abriu ({type(erro).__name__})")
        return 1
    try:
        resultado = asyncio.run(_pelo_bot(dados))
    except Exception as erro:
        registro_processos.registrar("shopee_video", PROCESSO, "erro", type(erro).__name__, ok=False)
        print(f"❌ Falhou: {type(erro).__name__}")
        return 1
    foi = resultado == MANDADO
    registro_processos.registrar("shopee_video", PROCESSO, resultado, ok=foi or None)
    print(("✅ " if foi else "❌ Falhou: ") + resultado)
    return 0 if foi else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

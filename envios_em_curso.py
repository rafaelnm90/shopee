"""
Os envios ao Telegram que ainda estão a caminho quando o systemd para o robô (deploy ou reinício).

O aiogram fecha a conexão assim que o polling para. Com um vídeo subindo, o Telegram às vezes já o tinha recebido inteiro: o post saía no
canal, o robô via um erro de rede, e a fila mandava o mesmo vídeo de novo dali a pouco. Foi assim que, em 25/12/2026, um vídeo saiu duas
vezes no Acervo Viral, às 06:26 (a hora de um deploy) e às 06:36. O robô espera os envios em curso, e o que o código grava logo depois
deles, antes de fechar a conexão.

Usado por: bot_mestre e downloader_bot (o middleware da sessão e o dp.shutdown). Decisão do Claude pela P449 1:
DECISOES.md, Monitor, deploy e servidor.
"""
import asyncio
import time

ESPERA_MAXIMA = 60                          # s: o systemd mata o robô aos 90
SOSSEGO = 2                                 # s sem nenhum envio: o código que mandou já gravou que foi
# Os métodos da Bot API que deixam uma mensagem na conversa.
DE_ENVIO = ("Send", "Copy", "Forward")


class EnviosEmCurso:
    """O middleware da sessão do bot que conta os envios a caminho, e a espera por eles na parada."""

    def __init__(self):
        self.quantos = 0

    async def __call__(self, make_request, bot, method):
        if not type(method).__name__.startswith(DE_ENVIO):
            return await make_request(bot, method)
        self.quantos += 1
        try:
            return await make_request(bot, method)
        finally:
            self.quantos -= 1

    async def esperar(self, maximo=ESPERA_MAXIMA, sossego=SOSSEGO, relogio=time.monotonic, dormir=asyncio.sleep):
        """
        Espera até não haver envio a caminho por `sossego` segundos seguidos, no máximo `maximo`. Devolve (quantos havia no começo, os
        segundos da espera, quantos ficaram para trás); sem nenhum no começo, sai na hora.
        """
        havia, comeco, quieto_desde = self.quantos, relogio(), None
        if not havia:
            return 0, 0, 0
        while relogio() - comeco < maximo:
            if self.quantos:
                quieto_desde = None
            elif quieto_desde is None:
                quieto_desde = relogio()
            elif relogio() - quieto_desde >= sossego:
                break
            await dormir(0.2)
        return havia, relogio() - comeco, self.quantos


def em_palavras(havia, segundos, ficaram):
    """(o resultado, o detalhe) da espera para o registro de processos: só números."""
    return ("esperou os envios" if not ficaram else "saiu com envio a caminho"), f"{havia} envio(s), {segundos:.0f} s"

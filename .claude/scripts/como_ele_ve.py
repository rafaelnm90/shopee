#!/usr/bin/env python3
"""
O vídeo como o Rafael vai ver (pedido dele, 23/12/2026, 22h11: "vc vai abrir o vídeo e assistir o vídeo seu com olhar
crítico"; DECISOES.md, Trabalho com o Claude).

O Claude edita só o corpo do vídeo: a capa, a miniatura, a seta e a chamada vermelha vão por cima dele no servidor
(espera_do_claude). Na air fryer de 23/12, o corpo visto sozinho parecia certo, e o vídeo pronto saiu com um texto em
cima do outro. Este programa monta aqui o vídeo pronto, com o que o robô vai pôr por cima (o por_cima do dados.json do
pacote), e faz as folhas para assistir do começo ao fim, em tamanho que dá para ler. É esse vídeo que se confere antes
de devolver, nunca o corpo sozinho. Ferramenta do Claude, fora dos robôs.

    python3 .claude/scripts/como_ele_ve.py CORPO.mp4 PASTA_DO_VIDEO SAIDA.mp4 [--sem-a-chamada] [--miniatura-em 2.0]
        [--capa "Frase"] [--cor preto] [--som-da-capa]

PASTA_DO_VIDEO: a do vídeo no pacote aberto, com o dados.json e a foto.jpg. --sem-a-chamada: sem a caixa vermelha (o
mesmo do opcoes.json que volta com o editado). --miniatura-em: a miniatura só entra nesse segundo do corpo (o miniatura_em
do opcoes.json), com a frase do começo de ponta a ponta; a miniatura vai em todo vídeo (pedido do Rafael, 25/12/2026), e com
letras no canto dela o programa avisa. --som-da-capa: o som do corpo já traz, no começo, os 1,5 s da
capa (o som_da_capa do opcoes.json); sem ele, a capa vai em silêncio. --capa e --cor: a frase da capa e a cor do produto, quando o
dados.json não traz o por_cima (o vídeo de IA do robô, cujos textos o servidor só escreve depois).

As folhas mostram também o que o app da Shopee faz com ele no celular do Rafael (edicao_video.VISIVEL_NO_APP): as tiras escuras dos
lados são cortadas; o alto, a caixa clara e a coluna vermelha da direita ficam embaixo da barra de busca, do cartão do produto e dos
ícones (a foto do perfil, o coração, os comentários). Nada escrito passa ali.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.environ.setdefault("GEMINI_API_KEY", "x")        # os módulos do robô a pedem ao abrir; aqui ninguém chama a IA
os.environ.setdefault("BOT_TOKEN", "1:a")

QUADROS_POR_SEGUNDO, LARGURA, COLUNAS, LINHAS = 6, 360, 6, 2


def o_que_vai_por_cima(dados, capa="", sem_a_chamada=False, miniatura_em=0.0, cor="", som_da_capa=False):
    """O "refazer" do edicao_video para este vídeo, como o espera_do_claude o usa no servidor."""
    guardado = dict(dados.get("por_cima") or {})
    if not guardado:
        guardado = {"textos": {"capa": capa, "gancho": "", "nome": capa, "vantagem": "", "chamada": "", "manchetes": 1,
                               "lugares": {}},
                    "frase": capa, "avisos": False, "segundos_da_foto": 1.5, "escolhas": {"moldura": False}}
        if cor:
            guardado["textos"]["cor"] = cor
    guardado.update(da_skill=True, musica="")
    if sem_a_chamada:
        guardado["textos"] = dict(guardado.get("textos") or {}, chamada="")
    if miniatura_em:
        guardado["escolhas"] = dict(guardado.get("escolhas") or {}, miniatura_em=miniatura_em)
    if som_da_capa:
        guardado["som_da_capa"] = True
    return guardado


def o_que_o_app_tapa():
    """O filtro do ffmpeg que escurece o que o app corta dos lados e pinta o lugar da barra de busca, do cartão do produto e dos ícones."""
    import edicao_video
    vezes = LARGURA / edicao_video.TELA[0]
    esquerda, direita = (round(x * vezes) for x in edicao_video.VISIVEL_NO_APP)
    x1, y1, x2, y2 = (round(medida * vezes) for medida in edicao_video.CARTAO_DO_PRODUTO)
    icones, alto = round(edicao_video.COLUNA_DOS_ICONES * vezes), round(edicao_video.ALTO_DOS_ICONES * vezes)
    caixas = ((0, 0, esquerda, "ih", "black@0.65"), (direita, 0, LARGURA - direita, "ih", "black@0.65"),
              (esquerda, 0, direita - esquerda, round(edicao_video.FIM_DA_BARRA_DE_BUSCA * vezes), "white@0.4"),
              (x1, y1, x2 - x1, y2 - y1, "white@0.5"), (icones, alto, direita - icones, "ih", "red@0.35"))
    return ",".join(f"drawbox=x={x}:y={y}:w={largura}:h={altura}:color={cor}:t=fill" for x, y, largura, altura, cor in caixas)


def folhas(video, prefixo):
    """As folhas do vídeo inteiro, 12 quadros em cada uma, com o segundo de cada quadro e o que o app corta e tapa."""
    for velha in glob.glob(f"{glob.escape(prefixo)}_ver_*.jpg"):
        os.remove(velha)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf",
                    f"fps={QUADROS_POR_SEGUNDO},scale={LARGURA}:-2,{o_que_o_app_tapa()},drawtext=text='%{{pts\\:flt}}':x=6:y=6:fontsize=24:"
                    f"fontcolor=yellow:box=1:boxcolor=black,tile={COLUNAS}x{LINHAS}:padding=6", "-q:v", "3",
                    f"{prefixo}_ver_%02d.jpg"], check=True)
    return sorted(glob.glob(f"{glob.escape(prefixo)}_ver_*.jpg"))


def volume(video):
    """(LUFS, pico em dBFS) do vídeo pronto, em texto; vazios sem som."""
    dito = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", video, "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    achados = [re.findall(padrao, dito) for padrao in (r"I:\s+(-?[\d.]+) LUFS", r"Peak:\s+(-?[\d.]+) dBFS")]
    return tuple(lista[-1] if lista else "" for lista in achados)


def main():
    leitor = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    leitor.add_argument("corpo")
    leitor.add_argument("pasta")
    leitor.add_argument("saida")
    leitor.add_argument("--sem-a-chamada", action="store_true")
    leitor.add_argument("--miniatura-em", type=float, default=0.0)
    leitor.add_argument("--som-da-capa", action="store_true")
    leitor.add_argument("--capa", default="")
    leitor.add_argument("--cor", default="")
    pedido = leitor.parse_args()
    import edicao_video
    import videos
    with open(os.path.join(pedido.pasta, "dados.json"), encoding="utf-8") as arquivo:
        dados = json.load(arquivo)
    with open(os.path.join(pedido.pasta, "foto.jpg"), "rb") as arquivo:
        foto = arquivo.read()
    guardado = o_que_vai_por_cima(dados, pedido.capa, pedido.sem_a_chamada, pedido.miniatura_em, pedido.cor,
                                  pedido.som_da_capa)
    if pedido.cor in edicao_video.SEM_COR and not guardado.get("cor_da_capa"):
        # O produto sem cor: a capa na cor viva da foto, como o servidor a faz.
        guardado["cor_da_capa"] = list(edicao_video.cor_da_faixa(foto, *edicao_video.cores_da_capa(guardado["textos"], foto)))
    motivo, como = edicao_video.refazer_para_postar(pedido.corpo, foto, pedido.saida, guardado)
    if motivo:
        print(f"❌ Não saiu com o que o robô põe por cima: {motivo}. No servidor, iria a edição normal.")
        return 1
    alto, pico = volume(pedido.saida)
    print(f"✅ {como}; {videos.duracao(pedido.saida):.1f} s; {alto or 'sem som'} LUFS, pico {pico or '-'} dBFS.")
    print(f"A chamada do robô: {(guardado.get('textos') or {}).get('chamada') or 'nenhuma'}")
    canto, porque, detalhe = edicao_video.canto_no_corpo(pedido.corpo, edicao_video.escolhas_certas(guardado.get("escolhas")))
    if canto != edicao_video.MINIATURA_A_DIREITA or detalhe:
        print(f"⚠️ A miniatura: {porque} ({detalhe}). Se são os textos da edição, eles dão lugar a ela: refazer com o canto dela "
              "livre. Se são as letras impressas no produto, letras_do_produto no opcoes.json.")
    for folha in folhas(pedido.saida, os.path.splitext(pedido.saida)[0]):
        print(folha)
    print("Assistir a todas as folhas, do começo ao fim, antes de devolver.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
O vídeo da fonte feito por IA (Veo, Sora, Kling, Gemini...), que pede o Rótulo de conteúdo gerado por IA na tela final do app
(P8).

A IA que escreve o título já diz se o vídeo é claramente feito por IA, mas os de agora parecem filmados, e em 23/12/2026 ela
deixou passar uma serra mármore de IA com o disco trocado. Aqui, a marca que as ferramentas gravam dentro do arquivo: a
credencial C2PA, com o tipo da origem, e o rótulo AIGC das ferramentas da China. Ela não erra, mas some quando o vídeo passa por
um editor. Perguntar à IA por quadros do vídeo não serviu: nos 14 vídeos de teste, ela deu 8 de 10 a um relógio filmado e 0 a
uma planta com a credencial no arquivo.

Usado por: assistente_shopee_video (os textos de cada vídeo, também os do robô). No registro, só rótulos. Decisão do Claude pela
P449 1: DECISOES.md, Shopee Vídeo.
"""
import json
import os
import re
import sys

import videos

AMOSTRAS = 200
# O tipo da origem que o manifesto C2PA diz quando a imagem é gerada por IA.
CREDENCIAL, ORIGEM_DE_IA = b"c2pa", (b"trainedAlgorithmicMedia", b"compositeWithTrainedAlgorithmicMedia")
ROTULO_AIGC = re.compile(rb'"?AIGC"?\s*[:=]?\s*\{[^{}]{0,400}?"?Label"?\s*:\s*"?[12]')
OUTRAS = (b"AIGC", b"synthid", b"SynthID", b"OpenAI", b"Sora", b"Google", b"Gemini", b"Veo", b"Kling", b"kling", b"Hailuo", b"MiniMax",
          b"Runway", b"Pika", b"Luma", b"CapCut", b"capcut", b"Lavf", b"InShot", b"TikTok", b"bytedance", b"jumb")


def marca_no_arquivo(caminho):
    """A marca de IA que a ferramenta gravou no arquivo ("c2pa", "aigc"); "" sem nenhuma ou sem o arquivo."""
    try:
        with open(caminho, "rb") as arquivo:
            dados = arquivo.read()
    except OSError:
        return ""
    if CREDENCIAL in dados and any(origem in dados for origem in ORIGEM_DE_IA):
        return "c2pa"
    return "aigc" if ROTULO_AIGC.search(dados) else ""


def amostras():
    """
    No servidor: a marca de IA dos próximos vídeos da fonte do robô, com o que mais o arquivo diz da ferramenta, e uma folha de
    quadros dos marcados e de alguns dos outros, num caso do Claude (casos_robo). O log só tem números.
    """
    import subprocess

    import casos_robo
    import narracao_shopee_video as narracao
    pasta = casos_robo.guardar(None, "feito-por-ia", "amostra", "os vídeos feitos por IA, para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    feitas, folhas = [], 0
    for ident, arquivo, _link, _legenda in narracao._candidatos():
        if len(feitas) >= AMOSTRAS:
            break
        if not arquivo or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        marca, numero = marca_no_arquivo(arquivo), len(feitas) + 1
        with open(arquivo, "rb") as aberto:
            dados = aberto.read()
        perto = re.search(rb"claim_generator[\x00-\x7f]{0,160}|AIGC[\x20-\x7e]{0,200}", dados)
        try:
            tags = json.loads(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", arquivo],
                capture_output=True, text=True, timeout=30).stdout or "{}")
        except (OSError, ValueError, subprocess.SubprocessError):
            tags = {}
        feitas.append({"numero": numero, "id": str(ident), "marca": marca, "outras": [o.decode() for o in OUTRAS if o in dados],
                       "perto": re.sub(r"[^\x20-\x7e]", ".", perto.group(0).decode("latin-1")) if perto else "",
                       "tags": [tags.get("format", {}).get("tags", {}), *(s.get("tags", {}) for s in tags.get("streams", []))]})
        if marca or folhas < 40:
            folhas += 1
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", arquivo, "-vf",
                            f"fps={4 / max(videos.duracao(arquivo), 1):.4f},scale=150:-2,tile=4x1", "-frames:v", "1",
                            os.path.join(pasta, f"ia_{numero:03d}{'_' + marca if marca else ''}.jpg")], timeout=120)
    with open(os.path.join(pasta, "ia.json"), "w", encoding="utf-8") as saida:
        json.dump(feitas, saida, ensure_ascii=False, indent=1)
    print(f"Feito por IA: {len(feitas)} vídeo(s) da fila; com a marca no arquivo: "
          f"{sum(a['marca'] == 'c2pa' for a in feitas)} C2PA e {sum(a['marca'] == 'aigc' for a in feitas)} AIGC")
    return 0 if feitas else 1


if __name__ == "__main__":
    import logging
    logging.disable(logging.CRITICAL)
    sys.exit(amostras() if sys.argv[1:2] == ["amostras"] else print(__doc__) or 2)

"""
O que faz um vídeo e não pode ficar aberto no repositório, que é público: as telas do celular do Rafael, as gravações da voz
e o telas.py, que diz que apps há nele. Vão em dois arquivos, a voz e as telas, cifrados com a chave das cópias privadas
(REGISTRO_ADMINS_CHAVE). Usado só pelo Claude, à mão:

    python3 motor/pacote.py VIDEO guardar     escreve VIDEO/voz.cifrado e VIDEO/telas.cifrado, só o que mudou
    python3 motor/pacote.py VIDEO abrir       devolve cada arquivo ao lugar dele

As telas vão em WebP e a voz em FLAC, os dois sem perder nada, e voltam como eram (PNG e WAV).
"""
import base64
import glob
import io
import os
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

from cryptography.fernet import Fernet
from PIL import Image

PACOTES = {"voz.cifrado": ("vozes/*/vozes.json", "vozes/*/*.wav"), "telas.cifrado": ("telas.py", "telas/*.png")}


def _cifra():
    return Fernet(os.environ["REGISTRO_ADMINS_CHAVE"].strip().encode("ascii"))


def _som(dados, formato):
    """O mesmo som noutro arquivo sem perda: o WAV num FLAC, e de volta."""
    return subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-map_metadata", "-1", "-f", formato, "-"], input=dados,
                          capture_output=True, check=True).stdout


def _leve(caminho):
    with open(caminho, "rb") as f:
        dados = f.read()
    if caminho.endswith(".png"):
        leve = io.BytesIO()
        Image.open(io.BytesIO(dados)).convert("RGB").save(leve, "WEBP", lossless=True, quality=80, method=4)
        return leve.getvalue()
    return _som(dados, "flac") if caminho.endswith(".wav") else dados


def _aberto(arquivo):
    """O que está no pacote: {nome: dados}; vazio quando ele ainda não existe."""
    if not os.path.exists(arquivo):
        return {}
    with open(arquivo, "rb") as f:
        z = zipfile.ZipFile(io.BytesIO(_cifra().decrypt(base64.urlsafe_b64encode(f.read()))))
    return {nome: z.read(nome) for nome in z.namelist()}


def guardar(video):
    for pacote, moldes in PACOTES.items():
        caminhos = sorted(c for m in moldes for c in glob.glob(os.path.join(video, m)))
        with ThreadPoolExecutor(4) as grupo:
            agora = dict(zip([os.path.relpath(c, video) for c in caminhos], grupo.map(_leve, caminhos)))
        arquivo = os.path.join(video, pacote)
        if not agora or agora == _aberto(arquivo):
            print(pacote, "igual" if agora else "sem nada para guardar")
            continue
        saida = io.BytesIO()
        with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
            for nome, dados in agora.items():
                z.writestr(nome, dados)
        # o Fernet escreve em texto; em bytes, o arquivo fica um quarto menor
        with open(arquivo, "wb") as f:
            f.write(base64.urlsafe_b64decode(_cifra().encrypt(saida.getvalue())))
        print(pacote, len(agora), "arquivos,", round(os.path.getsize(arquivo) / 1e6, 1), "MB")


def abrir(video):
    for pacote in PACOTES:
        abertos = _aberto(os.path.join(video, pacote))
        for nome, dados in abertos.items():
            destino = os.path.join(video, nome)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            if nome.endswith(".png"):
                Image.open(io.BytesIO(dados)).save(destino)
                continue
            with open(destino, "wb") as f:
                f.write(_som(dados, "wav") if nome.endswith(".wav") else dados)
        print(pacote, len(abertos), "arquivos abertos")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("guardar", "abrir"):
        sys.exit(__doc__)
    (guardar if sys.argv[2] == "guardar" else abrir)(sys.argv[1])

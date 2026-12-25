"""
O que faz os vídeos da letra e não pode ficar aberto no repositório, que é público: as telas do celular do Rafael, as
gravações da voz e o telas.py, que diz que apps há nele. Vai tudo num arquivo só, cifrado com a chave das cópias
privadas (REGISTRO_ADMINS_CHAVE). Usado só pelo Claude, à mão:

    python3 pacote.py guardar PASTA     junta da pasta e escreve o material.cifrado
    python3 pacote.py abrir [PASTA]     devolve cada arquivo ao lugar (sem a pasta, ao lado das cenas)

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

AQUI = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(AQUI, "material.cifrado")
O_QUE_VAI = ("telas.py", "cenas/telas/*.png", "vozes*/*/vozes.json", "vozes*/*/*.wav")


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


def guardar(pasta):
    caminhos = sorted(c for m in O_QUE_VAI for c in glob.glob(os.path.join(pasta, m)))
    nomes, saida = [os.path.relpath(c, pasta) for c in caminhos], io.BytesIO()
    with ThreadPoolExecutor(4) as grupo, zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dados in zip(nomes, grupo.map(_leve, caminhos)):
            z.writestr(nome, dados)
    # o Fernet escreve em texto; em bytes, o arquivo fica um quarto menor
    with open(ARQUIVO, "wb") as f:
        f.write(base64.urlsafe_b64decode(_cifra().encrypt(saida.getvalue())))
    return nomes


def abrir(pasta):
    with open(ARQUIVO, "rb") as f:
        z = zipfile.ZipFile(io.BytesIO(_cifra().decrypt(base64.urlsafe_b64encode(f.read()))))
    for nome in z.namelist():
        dados, destino = z.read(nome), os.path.join(pasta, nome)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        if nome.endswith(".png"):
            Image.open(io.BytesIO(dados)).save(destino)
            continue
        with open(destino, "wb") as f:
            f.write(_som(dados, "wav") if nome.endswith(".wav") else dados)
    return z.namelist()


if __name__ == "__main__":
    if sys.argv[1:2] == ["guardar"] and len(sys.argv) == 3:
        print(len(guardar(sys.argv[2])), "arquivos,", round(os.path.getsize(ARQUIVO) / 1e6, 1), "MB")
    elif sys.argv[1:2] == ["abrir"] and len(sys.argv) < 4:
        print(len(abrir(sys.argv[2] if len(sys.argv) == 3 else AQUI)), "arquivos abertos")
    else:
        sys.exit(__doc__)

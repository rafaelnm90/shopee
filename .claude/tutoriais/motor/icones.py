"""
icones.py NOME... : põe em motor/ic/ os desenhos do Noto (o conjunto de emojis do Google, licença Apache 2.0) que uma cena
pede e ainda não estão lá. O pacote (@iconify-json/noto, do npm) fica guardado em PASTA_DO_PACOTE.
"""
import glob
import json
import os
import subprocess
import sys
import tarfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PACOTE, PASTA_DO_PACOTE = "@iconify-json/noto@1.2.10", os.path.join(os.path.expanduser("~"), ".cache", "noto")


def desenhos():
    """Todos os desenhos do pacote, baixado só na primeira vez."""
    os.makedirs(PASTA_DO_PACOTE, exist_ok=True)
    if not glob.glob(os.path.join(PASTA_DO_PACOTE, "*.tgz")):
        subprocess.run(["npm", "pack", PACOTE, "--silent"], cwd=PASTA_DO_PACOTE, check=True, stdout=subprocess.DEVNULL)
    with tarfile.open(glob.glob(os.path.join(PASTA_DO_PACOTE, "*.tgz"))[0]) as t:
        return json.load(t.extractfile("package/icons.json"))


def main(nomes):
    todos = desenhos()
    for nome in nomes:
        icone = todos["icons"].get(nome)
        if not icone:
            perto = [n for n in todos["icons"] if nome.split("-")[0] in n][:12]
            print("sem", nome, "— parecidos:", ", ".join(perto) or "nenhum")
            continue
        w, h = icone.get("width") or todos.get("width") or 128, icone.get("height") or todos.get("height") or 128
        with open(os.path.join(AQUI, "ic", nome + ".svg"), "w", encoding="utf-8") as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                    f'viewBox="0 0 {w} {h}">{icone["body"]}</svg>')
    print(len(os.listdir(os.path.join(AQUI, "ic"))), "desenhos")


if __name__ == "__main__":
    main(sys.argv[1:]) if len(sys.argv) > 1 else sys.exit(__doc__)

"""folha.py PASTA SAIDA COLUNAS LARGURA: as fotos da pasta numa folha, com o instante em cada uma."""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont
pasta, saida, col, larg = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
fs = sorted(glob.glob(os.path.join(pasta, "*.png")))
alt = larg * 9 // 16; lin = -(-len(fs) // col)
f = Image.new("RGB", (col * (larg + 6), lin * (alt + 6)), "#888")
fonte = ImageFont.load_default(20)
for i, c in enumerate(fs):
    im = Image.open(c).convert("RGB").resize((larg, alt), Image.LANCZOS); d = ImageDraw.Draw(im); t = os.path.basename(c)[:-4].lstrip("0") or "0"
    d.rectangle((0, 0, 78, 24), fill="black"); d.text((4, 1), t, fill="white", font=fonte); f.paste(im, ((i % col) * (larg + 6), (i // col) * (alt + 6)))
f.save(saida, quality=88); print(saida, f.size, len(fs), "fotos")

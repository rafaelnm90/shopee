"""olhar_grande.py VIDEO PASTA: 3 quadros de cada frase, grandes (640 px), 12 por folha, com a frase e o instante. É a última
olhada antes de mandar: a folha pequena do assistir.sh esconde uma palavra repetida ou cortada."""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
video, pasta = sys.argv[1:3]
os.makedirs(pasta, exist_ok=True)
T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cenas/tempo.json'), encoding='utf-8'))
fr = T['frases']; nomes = list(fr)
inst = []
for i, k in enumerate(nomes):
    f = fr[k]; prox = fr[nomes[i + 1]]['de'] if i + 1 < len(nomes) else T['duracao']
    d = f['ate'] - f['de']
    inst += [(k, f['de'] + d * .3), (k, f['de'] + d * .75), (k, min(f['ate'] + (prox - f['ate']) * .5, prox - .1))]
def tira(x):
    n, (k, t) = x
    s = f'{pasta}/q{n:03d}.jpg'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', video, '-vf', 'scale=640:-2:flags=area', '-frames:v', '1', '-q:v', '2', s], check=True)
    return s, k, t
with ThreadPoolExecutor(4) as p: r = list(p.map(tira, enumerate(inst)))
f = ImageFont.load_default(20)
for a in range(0, len(r), 12):
    g = Image.new('RGB', (3 * 644, 4 * 364), '#888')
    for i, (s, k, t) in enumerate(r[a:a + 12]):
        im = Image.open(s); d = ImageDraw.Draw(im); d.rectangle((560, 0, 640, 24), fill='black'); d.text((564, 1), f'{k} {t:.1f}', fill='white', font=f)
        g.paste(im, ((i % 3) * 644, (i // 3) * 364))
    g.save(f'{pasta}/folha_{a // 12 + 1}.jpg', quality=88)
for s, _, _ in r: os.remove(s)
print(len(r), 'quadros', sorted(os.listdir(pasta)))

#!/bin/bash
# pronto.sh VIDEO [mudou | tudo | de-ate,...] : a conferência, os quadros que mudaram, o som e o VIDEO/saida/pronto.mp4.
# O arquivo só troca de nome depois de inteiro: quem o abre no meio do caminho ainda vê o de antes, nunca um pela metade.
set -e
cd "$(dirname "$0")/.."
v="${1%/}"; quais="${2:-mudou}"; [ "$quais" = tudo ] && quais=""
mkdir -p "$v/saida"
node motor/conferir.js "$v"
node motor/render.js "$v" "$v/saida/mudo.mp4" $quais
python3 motor/mistura.py "$v" "$v/som.wav"
ffmpeg -v error -y -i "$v/saida/mudo.mp4" -i "$v/som.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart "$v/saida/pronto.parte.mp4"
mv "$v/saida/pronto.parte.mp4" "$v/saida/pronto.mp4"
echo "$v pronto: $(ffprobe -v error -show_entries format=duration -of csv=p=0 "$v/saida/pronto.mp4") s"

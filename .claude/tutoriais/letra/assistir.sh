#!/bin/bash
# assistir.sh VIDEO PASTA [quadros por segundo] : o vídeo inteiro em folhas de 6 x 6, com o instante em cada quadro
v="$1"; p="$2"; q="${3:-2}"; rm -rf "$p"; mkdir -p "$p"
ffmpeg -v error -y -i "$v" -vf "fps=$q:round=near,scale=320:180:flags=area,drawtext=text='%{pts\:flt}':x=3:y=3:fontsize=15:fontcolor=white:box=1:boxcolor=black@0.75:boxborderw=2,tile=6x6:padding=3:margin=2:color=gray" -q:v 3 "$p/f_%02d.jpg"
ls "$p" | wc -l

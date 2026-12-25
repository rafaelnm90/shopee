# As cenas do vídeo "Como aumentar a letra do celular"

O 1º tutorial do YouTube (DECISOES.md, Tutoriais do celular no YouTube), nas duas versões que o Rafael compara: a calma
(`calmo`) e a dinâmica (`dinamico`), com a mesma voz e os mesmos passos. Serve de molde para os próximos. Usado só pelo
Claude, no ambiente dele: nenhum robô lê esta pasta.

Para refazer, aqui nesta pasta:

```bash
python3 pacote.py abrir                      # as telas e a voz, com a REGISTRO_ADMINS_CHAVE
python3 tempo.py                             # voz.wav e cenas/tempo.json, o tempo de cada palavra
mkdir -p saida
(cd cenas && node render.js dinamico.html ../saida/dinamico_mudo.mp4)      # uns 4 min; com 67-71, só esse pedaço
python3 mistura.py dinamico divertida saida/dinamico.wav                   # na calma: calmo aconchegante
ffmpeg -i saida/dinamico_mudo.mp4 -i saida/dinamico.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart saida/dinamico.mp4
./assistir.sh saida/dinamico.mp4 saida/folhas 1.5           # o vídeo inteiro, em quadros pequenos
python3 olhar_grande.py saida/dinamico.mp4 saida/grandes    # 3 quadros grandes de cada frase
```

- `roteiro.py`: as frases e a pausa depois de cada uma. Mudou a frase, a voz tem de ser gravada de novo
  (`tutorial_celular.py`).
- `cenas/`: cada quadro é uma página, calculada só pelo instante (`base.js` tem o celular, a mão, a lupa e as contas do
  tempo). O texto e a frase das cenas ficam no `calmo.js` e no `dinamico.js`.
- `edicao/`: o corte das frases, o volume e os sons, feitos do zero.
- `material.cifrado`: as telas do celular e as gravações da voz. Abertas, nunca vão ao repositório (o `.gitignore` barra).

## De onde vêm as peças

| Arquivo | O que é | Licença |
|---|---|---|
| `cenas/fonte.woff2` | a letra Atkinson Hyperlegible Next, feita para quem enxerga pouco | SIL Open Font License 1.1 (`cenas/fonte.OFL.txt`) |
| `cenas/ic/*.svg` e `cenas/mao.png` | os emojis Noto, do Google (a mão, com uma borda branca) | Apache License 2.0 (`midia/estilos/APACHE-2.0.txt`) |
| as músicas | as do robô (`midia/musica_*.m4a`) | nossas |

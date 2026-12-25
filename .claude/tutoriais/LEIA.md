# Os tutoriais do celular: como cada vídeo é feito

Vídeos para o YouTube que ensinam quem tem dificuldade com o celular (DECISOES.md, Tutoriais do celular no YouTube). O
próximo assunto sai do `ASSUNTOS.md`, e nada vai ao YouTube antes do OK do Rafael. Usado só pelo Claude, no ambiente dele:
nenhum robô lê esta pasta.

- `motor/`: o que todos os vídeos usam (o celular desenhado, a mão, a lupa, a legenda, as passagens, os sons, a mistura) e, no
  `pecas.js`, o que se repete de um para o outro (a ligação chegando, o painel do alto, os lugares dos cartões do resumo, o "Te
  ajudou?", o comentário e a despedida).
- `tela-apaga/`, `nao-toca/` e os próximos: uma pasta por vídeo, só com o que é dele (o roteiro, as cenas e os tempos).
- `letra/`: o 1º vídeo, de antes do motor, com as peças dele junto (o `LEIA.md` de lá diz como refazer).

## Do assunto ao vídeo

Aqui nesta pasta, com `V` = a pasta do vídeo (o `celular.sh` roda na raiz do repositório):

1. `V/roteiro.py`: as frases, a pausa depois de cada uma (2 s depois de cada "Toque em", T1) e a música. Quatro passos, a
   1ª frase é o problema da pessoa, o passo 1 entra em uns 20 s, e os passos se repetem no fim.
2. A voz: `.claude/tutoriais/motor/celular.sh vozes .claude/tutoriais/V`. Só a chave grátis, poucos pedidos por dia: o roteiro
   lido em voz alta antes.
3. As telas: os passos do `tutorial_celular.py` num arquivo e `.claude/tutoriais/motor/celular.sh passos ARQUIVO PASTA`, das
   4h em diante (a vez que pega uma aula comprida não toca em nada e se repete sozinha, até 3 vezes). O que aparece na tela é
   dele: os avisos do alto e os apps saem antes de virar `V/telas/*.png` (`motor/telas.py`), e a tela com dado pessoal é
   desenhada (`Fone.desenho`). As cenas feitas antes da foto mudam de medida com ela (T22).
4. `python3 motor/tempo.py V`: corta a voz e escreve o `V/tempo.json`, o tempo de cada palavra. Sem a voz, ele estima, e as
   cenas já podem ser feitas.
5. `V/cenas.js`: uma `cena(...)` por frase, no tempo das palavras (`diz('d3', 'luz')`). Para ver um instante:
   `node motor/fotos.js V ver/a d3:luz+.3 'e2$' && python3 -I motor/folha.py ver/a ver/a.jpg 5 512`. Emoji que falta:
   `python3 motor/icones.py NOME`.
6. `node motor/conferir.js V`, em 3 s: a letra que sai da tela, a que passa da borda do cartão, uma por cima da outra e o
   desenho encostado nela (T16). O que ele aponta se olha na foto daquele segundo; a mão que passa rápido pode.
7. O rascunho, em 1 min: `RASCUNHO=1 node motor/render.js V V/saida/rascunho.mp4`, e o vídeo inteiro em folhas:
   `motor/assistir.sh V/saida/rascunho.mp4 ver/r 2`.
8. O pronto, em uns 3 min (com os segundos no fim, `40-46,90-95`, só esses pedaços):

```bash
node motor/render.js V V/saida/mudo.mp4 && python3 motor/mistura.py V V/som.wav
ffmpeg -v error -y -i V/saida/mudo.mp4 -i V/som.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart V/saida/pronto.mp4
```

9. Visto inteiro (as folhas pequenas e 3 quadros grandes de cada frase, T9, contando quanto tempo cada texto fica, T21), com o
   som medido, ele vai ao Rafael na conversa.
10. `python3 motor/pacote.py V guardar`, a lição nova no `licoes_edicao.md` (T…) e o assunto marcado no `ASSUNTOS.md`.

O `voz.cifrado` e o `telas.cifrado` de cada vídeo têm a voz e as telas (`python3 motor/pacote.py V abrir` as devolve). Abertas,
nunca vão ao repositório: o `.gitignore` barra. E os `.cifrado` ficam só no ramo: pesam, e saem antes de qualquer merge.

## De onde vêm as peças

| Arquivo | O que é | Licença |
|---|---|---|
| `motor/fonte.woff2` | a letra Atkinson Hyperlegible Next, feita para quem enxerga pouco | SIL Open Font License 1.1 (`motor/fonte.OFL.txt`) |
| `motor/zero-*.woff2` | só o zero dela, sem o risco no meio (`motor/zero_liso.py`), com outro nome, como a licença pede | a mesma |
| `motor/ic/*.svg` e `motor/mao.png` | os emojis Noto, do Google (a mão, com uma borda branca) | Apache License 2.0 (`midia/estilos/APACHE-2.0.txt`) |
| os desenhos dos botões do celular (`ICONE`, no `motor/pecas.js`) | os Material Icons, do Google | Apache License 2.0 (a mesma) |
| as músicas | as do robô (`midia/musica_*.m4a`) | nossas |
| os sons | feitos do zero (`motor/efeitos.py`, `motor/toque.py`) | nossos |

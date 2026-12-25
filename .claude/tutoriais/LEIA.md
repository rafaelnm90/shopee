# Os tutoriais do celular: como cada vídeo é feito

Vídeos para o YouTube que ensinam quem tem dificuldade com o celular (DECISOES.md, Tutoriais do celular no YouTube). O
próximo assunto sai do `ASSUNTOS.md`, o que os vídeos prontos já ensinaram fica no `ANALISE.md` (ler antes de escrever o
roteiro), e nada vai ao YouTube antes do OK do Rafael. Usado só pelo Claude, no ambiente dele: nenhum robô lê esta pasta.

- `motor/`: o que todos os vídeos usam (o celular desenhado, a mão, a lupa, a legenda, as passagens, os sons, a mistura) e, no
  `pecas.js`, o que se repete de um para o outro (a ligação chegando, o painel do alto, a página do som, a do Samsung, os cartões
  do resumo, o "Te ajudou?", o comentário e a despedida).
- `tela-apaga/`, `nao-toca/`, `som-baixo/` e os próximos: uma pasta por vídeo, só com o que é dele (o roteiro, as cenas e os tempos).
- `letra/`: o 1º vídeo, de antes do motor, com as peças dele junto (o `LEIA.md` de lá diz como refazer).

## Do assunto ao vídeo

Aqui nesta pasta, com `V` = a pasta do vídeo (o `celular.sh` roda na raiz do repositório):

1. `V/roteiro.py`: as frases, a pausa depois de cada uma (2 s depois de cada "Toque em", T1) e a música. Quatro passos, a
   1ª frase é o problema da pessoa, o passo 1 entra em uns 20 s, e os passos se repetem no fim, num fecho de uns 27 s.
2. A voz: `.claude/tutoriais/motor/celular.sh vozes .claude/tutoriais/V`. Só a chave grátis, poucos pedidos por dia: o roteiro
   lido em voz alta antes. Chegada a voz, o passo 4 mostra o ritmo e a melodia de cada pedido: o grave e reto se grava de novo
   (com o nome dele no fim do comando, só ele), e a gravação que não serve vai para `V/vozes/fora/` (T26).
3. As telas: os passos do `tutorial_celular.py` num arquivo e `.claude/tutoriais/motor/celular.sh passos ARQUIVO PASTA`, das
   4h em diante (a vez que pega uma aula comprida não toca em nada e se repete sozinha, até 3 vezes). O que aparece na tela é
   dele: os avisos do alto e os apps saem antes de virar `V/telas/*.png` (`motor/telas.py`), e a tela com dado pessoal é
   desenhada (`Fone.desenho`). As cenas feitas antes da foto mudam de medida com ela (T22).
4. `python3 motor/tempo.py V`: corta a voz e escreve o `V/tempo.json`, o tempo de cada palavra. Sem a voz, ele estima, e as
   cenas já podem ser feitas. O pedido um pouco mais lento que os outros se acerta com o `RITMO` do roteiro.
5. `V/cenas.js`: uma `cena(...)` por frase, no tempo das palavras (`diz('d3', 'luz')`). Para ver um instante:
   `node motor/fotos.js V ver/a d3:luz+.3 'e2$' && python3 -I motor/folha.py ver/a ver/a.jpg 5 512`. Emoji que falta:
   `python3 motor/icones.py NOME`.
6. `node motor/conferir.js V`, em 5 s: a letra que sai da tela, também quando ela cresce (T29), a que passa da borda do cartão,
   uma por cima da outra e o desenho encostado nela (T16), o texto que some antes de dar para ler (T21), o que se lê no 1º
   segundo (T24) e o quadro que muda conforme o de antes, que daria uma piscada (T31). O que ele aponta se olha na foto daquele
   segundo; a mão que passa rápido pode.
7. O rascunho, em 1 min: `RASCUNHO=1 node motor/render.js V V/saida/rascunho.mp4`, e o vídeo inteiro em folhas:
   `motor/assistir.sh V/saida/rascunho.mp4 ver/r 2`. O `python3 motor/analise.py V V/saida/rascunho.mp4` diz os segundos
   vazios ou parados (T25).
8. O pronto: `motor/pronto.sh V`, em uns 4 min na 1ª vez. Ele confere, desenha os quadros, põe o som e escreve o
   `V/saida/pronto.mp4`. Depois de um conserto, o mesmo comando compara cada pedaço de 5 s com a página de agora e refaz só o que
   mudou, uns 20 s mais 7 s por pedaço (T30); com `tudo` no fim, refaz tudo.
9. Visto inteiro (as folhas pequenas e 3 quadros grandes de cada frase, T9, contando quanto tempo cada texto fica, T21), com o
   som medido, ele vai ao Rafael na conversa, junto com a capa (a função `capa` do `cenas.js`: `node motor/capa.js V
   V/saida/capa.jpg`) e com o `V/publicar.md`: o título, com as palavras que mais gente procura, a descrição com os passos e a
   hora de cada um, o comentário fixado e as etiquetas.
10. `python3 motor/pacote.py V guardar`, os números e o que se viu no `ANALISE.md` (o bom, o que melhorar e o que corrigir), a
    lição nova no `licoes_edicao.md` (T…) e o assunto marcado no `ASSUNTOS.md`.

## Quando o canal for liberado

Até o Rafael dizer que o canal está pronto, cada vídeo é teste e só aparece na conversa. Liberado, tudo do canal é do Claude (pedido
dele de 25/12/2026, 11:25): a capa, o título, a descrição, a postagem, a resposta a cada comentário e a análise dos vídeos postados
(quem clicou, até onde assistiu e o que perguntou), que volta para o `ANALISE.md` e para a ordem do `ASSUNTOS.md`.

- **Só o Rafael pode fazer:** criar o canal, confirmar o telefone dele em youtube.com/verify (sem isso, o YouTube não aceita capa
  própria: support.google.com/youtube/answer/72431) e ligar o canal a esta conversa.
- **O aviso de conteúdo feito por IA:** o YouTube o pede no que parece real (uma pessoa, um lugar, um acontecimento) e o dispensa no
  desenho e na IA que só ajuda a produzir (blog.youtube/intl/pt-br/news-and-events/conteudo-alterado). A narração por voz de IA não
  aparece em nenhuma das duas listas. Conferir a página no dia da 1ª postagem e, na dúvida, marcar.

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

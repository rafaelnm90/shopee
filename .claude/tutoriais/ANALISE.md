# O que os vídeos prontos ensinam

Pedido do Rafael de 25/12/2026 (DECISOES.md, Tutoriais do celular no YouTube): analisar cada vídeo pronto para aprender com ele
mesmo, e separar o que melhorar, o que corrigir e o que está bom e não se mexe. Ler antes do roteiro de cada vídeo novo. Com o
vídeo pronto e visto inteiro, a coluna dele entra na tabela dos números (`python3 motor/analise.py V`), e o que se viu, numa das
três listas. O como fazer de cada lição (T1 em diante) fica no `licoes_edicao.md`.

## Está bom: não mexer

O Rafael viu os três primeiros e gostou do jeito; e a calma, o direto ao ponto e a repetição são o que o público do assunto mais
elogia nos vídeos dos outros (`ASSUNTOS.md`).

- O problema da pessoa em letra enorme, com o celular mostrando o defeito, desde o 1º quadro.
- O "Calma, isso tem jeito!" e os quatro passos apresentados com a tartaruga, "bem devagar".
- Uma cor e um número gigante para cada passo, que depois vira a etiqueta do canto.
- As telas de verdade do celular, com o botão da vez crescido, o resto escurecido e a mão que toca.
- O papel amarelo "Procure...", antes da lista em que a pessoa vai procurar.
- A legenda com a palavra da vez em amarelo.
- A palavra difícil trocada ou explicada ("tempo limite da tela" = o tempo que ela fica acesa).
- O nome que o botão tem no Samsung, dito no passo em que ele muda, e o "Não achou?" com o outro nome.
- Uma historinha só, que volta no fim: a avó e a neta, a filha que liga.
- O resultado crescendo junto com o dedo na régua, e o Antes e o Agora lado a lado.
- O resumo em quatro cartões, o "Te ajudou? Mande para..." e a tartaruga dando tchau.
- A voz calma, com uns 2 s para a pessoa fazer cada toque, e a música baixinha.

Do vídeo 5, à espera da opinião dele: o culpado que vira personagem (a Lanterna Xereta, com os olhinhos) do passo 2 ao fim, e o carimbo
de MENTIRA! em cima da propaganda.

## Melhorar

| O que se viu | Onde | Como fica, do vídeo 4 em diante |
|---|---|---|
| No 1º segundo não dava para ler o problema inteiro | os três: "Letra", "A tela" e "Ligaram para você," | A pergunta inteira já no 1º quadro; a palavra só bate quando a voz a diz (T24) |
| Momentos com quase nada na tela, de 1 a 2 s | os três: de 4% a 6% do tempo | O que a voz diz já entra escrito com a frase, e a peça que falta entra junto (T25) |
| O fecho comprido, com o vídeo já resolvido | 1 (38 s) e 2 (43 s) | Uns 27 s, com um cartão curto para cada passo |
| O caminho da engrenagem igualzinho em todos | os três | Os dois toques numa frase só; o resto do tempo vai para o que é novo no assunto |
| Quem assiste só olha | os três | Onde dá, a pessoa faz junto: no 4, ela aumenta o som com o próprio vídeo tocando |
| A voz muda de ritmo e de melodia de um pedido para o outro | o 4, na 1ª gravação | Medida antes das cenas; a sem melodia é gravada de novo (T26) |
| Metade da tela guardando lugar para a segunda coisa, até 3 s | o rascunho do 5 | A 1ª peça entra no meio e abre lugar quando a 2ª chega (T32) |
| Os 2 s da pausa do passo com a tela parada | o rascunho do 5 | O dedo mostra o mesmo toque na outra marca, ou o "Procure" do toque seguinte já entra (T34) |

## Corrigir

| O defeito | Onde | O que evita agora |
|---|---|---|
| A mão tampava o nome do botão na hora do toque | "Configurar" nos três, e, no 1, "Grande" e "Enorme" | O dedo vem do lado, e o nome fica à vista (T27) |
| Palavra que some antes de dar para ler | 1: "cima" e "achou?"; 2: "demais?", "para cima", "achou?" e "de usar?"; 3: "Deixe apagado!", "Me liga?" e "Voltou a tocar!" | O `conferir.js` aponta o texto com menos de 1,5 s (T21) |
| A segunda tela do Samsung com 1 s | 2 e o rascunho do 4 | A pausa da frase cresce até ela ficar 1,5 s |
| Uma piscada de um quadro na emenda de dois pedaços | os corrigidos, antes de saírem | O `conferir.js` desenha cada instante vindo de dois lugares (T31) |
| A palavra que chega à borda quando cresce | 4: "volume!" e "De novo!" | O `conferir.js` mede até onde ela vai (T29) |
| Música, mão ou etiqueta por cima de uma palavra | o rascunho do 4 | O `conferir.js` aponta; o resto, só vendo o vídeo inteiro |
| O aviso com meio segundo na tela | o rascunho do 5: "Arraste de baixo para cima" | O dedo toca na última palavra da frase, e a pausa inteira fica para ler (T33) |
| O anel da luz cortado na borda do celular, e a etiqueta encostada na do passo | 5, já pronto, vistos só nos quadros grandes | A luz cabe na tela com a folga do pulso (T37), e o 5 saiu corrigido |
| O ✅ do fim com 0,3 s | 5, já pronto | O que fecha a cena chega na última palavra, e não depois dela |

## Os números

Medidos pelo `motor/analise.py` no arquivo pronto. "Vazia" é o tempo com menos de um quarto da tela ocupado; o fecho vai da
frase `f1` até o fim.

| | 1. A letra | 2. A tela apaga | 3. Não toca | 4. O som baixo | 5. A propaganda |
|---|---|---|---|---|---|
| Duração | 163 s | 150 s | 179 s | 153 s | 167 s |
| O passo 1 começa aos | 25 s | 22 s | 20 s | 20 s | 16 s |
| O fecho | 38 s (23%) | 43 s (29%) | 34 s (19%) | 26 s (17%) | 27 s (16%) |
| Letras por segundo | 8,9 | 8,7 | 8,2 | 8,7 | 8,2 |
| Frases, e a mais comprida | 30, 9,5 s | 28, 9,3 s | 30, 8,9 s | 28, 9,7 s | 27, 10,0 s |
| Tela ocupada, vazia | 58%, 5% → 60%, 4% | 68%, 6% → 70%, 4% | 67%, 4% → 68%, 2% | 70%, 2% | 70%, 1% |
| Lê-se no 1º segundo | Letra → Letra pequena demais? | A tela → A tela apaga rápido demais? | Ligaram para você, → Ligaram para você, e o celular não tocou? | Som baixo demais? | Propaganda pulando na tela? |

A seta separa o vídeo como foi mostrado primeiro e a versão corrigida de 25/12. Os 4% vazios do vídeo 2 são de propósito: é a tela
que apaga no meio da receita, só com os olhos no escuro.

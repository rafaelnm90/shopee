# Lições da edição com a skill

O que a revisão de cada vídeo editado com a skill de edição do curso ensinou (regra do Rafael de 19/12/2026,
DECISOES.md, Trabalho com o Claude): depois do render, o vídeo é visto inteiro, nos quadros e no som medido, o que não
ficou bom é corrigido na hora, e o erro vira uma lição aqui, lida antes de cada edição seguinte. Só técnica e números:
nada da skill (os arquivos dela não vêm ao repositório, pela licença), nenhum produto, link ou nome.

Cada lição: o que deu errado, como foi corrigido e a regra para as próximas.

## Vídeo que já passou pela edição do robô

1. **A legenda da skill repete a do robô.** No teste de 19/12 (o vídeo do Editor 2, com a legenda e a seta), a
   legenda palavra por palavra da skill diria as mesmas palavras logo abaixo. Ficou de fora. **Regra:** num vídeo que
   já tem a legenda do robô, nada de legenda padrão da skill. Só as palavras grandes (ênfases), a câmera e os sons.
2. **As palavras grandes caíram em cima da legenda do robô.** Sem rosto de frente, a skill tomou como queixo umas
   detecções soltas (9% das amostras) e pôs as ênfases a 60% da altura, onde fica a legenda do robô. **Regra:** sem
   pessoa de frente, conferir nos quadros onde cada ênfase caiu antes do render final e fixar a altura pela âncora.
   Com pouco espaço, a palavra grande encolhe (ficou a 50%): usar uma palavra só, sem as pequenas, nesse trecho. O
   lugar do texto nos vídeos da Shopee está na lição 10.

## Vídeo de IA do Flow (bruto)

6. **O texto fica 6% abaixo da âncora.** A âncora do queixo é o ponto de cima: a legenda e a ênfase começam uns
   115 px (6% de 1920) abaixo dela, e a ênfase pede uns 200 px. Com a âncora a 106 px do limite, a palavra grande
   saiu a 50%. **Regra:** escolher a âncora pelo lugar do texto (o topo dele menos 115 px), não pelo lugar da âncora,
   e conferir na conferência da skill a altura que sobrou para cada ênfase.
7. **A âncora muda por trecho.** A legenda e a ênfase pedem âncoras diferentes (a ênfase é mais alta). **Regra:**
   uma amostra da âncora logo antes e logo depois do fim de cada ênfase; a conferência da skill usa a âncora mais
   baixa de todo o tempo de uma ênfase, então a troca vem depois do fim dela. Conferir também em cada plano onde
   está o produto, e o texto o cobre o mínimo possível.
8. **Letra fina some no fundo claro.** O par de letras com a linha pequena fina (peso 300) quase sumiu no tapete
   claro. Com o par de linha pequena maior (serifa itálica de 84 px), ficou legível. **Regra:** em fundo claro ou
   cheio de textura, o par com a linha pequena grossa ou grande.
9. **Os cortes e os movimentos já vêm no vídeo.** O vídeo do Flow tem os cortes dele (3,0 s e 4,96 s) e um
   movimento de câmera (de 2,3 s a 2,9 s, descendo até o produto). **Regra:** medir os cortes (a diferença entre os
   quadros) antes do plano, pôr os reenquadres da skill nos cortes do próprio vídeo, e nunca brigar com o movimento
   que o vídeo já faz.
10. **O cartão do produto do app tampa a faixa de baixo.** Nas amostras de 19/12, o texto da skill ficou de 66% a 77%
    da altura. No app da Shopee, o cartão do produto (a foto, o preço e o Comprar) cobre essa faixa, de 68% a 86% da
    altura, e com o Rótulo de IA de 65% a 82%: o texto ficaria tampado (vídeo do Rafael das 12:49). A legenda do
    robô fica logo acima do cartão, à direita da seta. **Regra:** a skill não muda (a altura dela é a certa para
    outros vídeos, pedido do Rafael); só nos vídeos da Shopee, o texto dela vai para onde o app deixa livre: acima
    da seta, de uns 40% a 50% da altura (a âncora do queixo em 690 px na legenda e em 600 px na ênfase, em 1920),
    longe do cartão, da seta (à esquerda, de 51% a 62% com o rótulo), da coluna dos ícones (à direita, a partir de
    uns 50%), da miniatura (no alto, à direita) e da barra de busca (até 11%). Os lugares do app estão medidos no
    `edicao_video.py` (`VISIVEL_NO_APP`, `FIM_DA_BARRA_DE_BUSCA`, `COMECO_DO_CARTAO_DO_PRODUTO`, `CAIXA_DAS_SETINHAS`,
    `COLUNA_DOS_ICONES`); ler antes de pôr qualquer texto num vídeo da Shopee.
25. **O corte da skill encurtou o vídeo de IA.** Na bermuda de 20/12 (19:4x), o corte das pausas tomou a música entre
    as frases do locutor por pausa e deixou o vídeo de 8 s com 4,7 s. **Regra:** no vídeo de IA, nada é cortado: o
    corte com `--maxgap 99`, e a transcrição do bruto copiada para a do cortado, que é o mesmo vídeo.
26. **A fala anotada pelo Flow não era a do vídeo.** O que o Flow anotou do pedido dizia uma frase, e o locutor falou
    outra. **Regra:** a legenda sai sempre do som do vídeo, pelas duas transcrições, nunca da fala anotada.
27. **A manchete no lugar da lição 13 cairia no queixo.** Com a pessoa no meio do quadro, o rosto ia de 9% a 28% da
    altura no 1º 1,5 s, e o painel a 69% da largura tocaria o queixo no começo. Medido o rosto a cada 0,3 s pelo
    detector, a manchete foi para o meio, logo abaixo do queixo mais baixo (de 30% a 40%), e a legenda desceu para
    44% só no tempo dela (a âncora em 730 px), com uns 40 px livres de cada lado. **Regra:** medir o rosto em todo o
    tempo da manchete antes de escolher o lugar, deixar uns 40 px livres do queixo e da legenda, e descer a âncora da
    legenda só nesse tempo, se faltar lugar.
28. **A palavra grande em maiúsculas não tem onde encaixar as pequenas.** "PARA O SEU / TREINO": em maiúsculas, a 1ª
    letra já é alta, e as pequenas de antes ficam sem lugar (a conferência da skill avisa). Com a fala acabando no
    corte das 6,0 s e o produto ocupando a tela depois, a palavra grande ficaria só 0,3 s. Ficou sem ênfase: a manchete
    é o texto grande do começo, e o fim leva a legenda e um pulso da câmera na palavra. **Regra:** sem tempo de fala
    para a palavra grande ser lida antes de um corte para o produto, nada de ênfase ali.
29. **A última palavra da legenda sumia logo.** A legenda começa a sumir 0,14 s antes do fim dela: com o fim no fim da
    fala, "treino" ficou inteira só 0,08 s. **Regra:** o fim da última legenda uns 0,35 s depois do começo da última
    palavra (medido pelo som), até o corte seguinte, e conferir os quadros dessa palavra.

## Som

3. **Os efeitos sonoros saíram altos demais.** Com a voz em −14 LUFS e uma música por baixo, os volumes de partida
   deram a mediana a −5,5 dB da voz, contra o alvo de −8 a −10, e 2 dos 6 fora da faixa. Corrigido baixando uns 4 dB e
   refazendo só o som. **Regra:** começar com o whoosh curto em 0,14, o clique suave em 0,5 e o pop em 0,16, e medir
   depois do render. Deu −11 dB de mediana, os 6 na faixa. No vídeo do Flow com o locutor, os mesmos volumes deram
   −12,4 dB, abaixo do alvo; com o whoosh curto em 0,2 (uns 3 dB a mais), −9,3 dB. Com o som do Flow como veio (lição
   12), o whoosh das passagens em 0,2 deu −7,8 dB de mediana, e em 0,175, −9,0 dB. A medida depois do render é que
   decide: o mesmo volume soa diferente em cada vídeo.

12. **O tratamento de voz da skill subiu a música do vídeo do Flow.** O som do Flow já vem misturado, o locutor com
   a música. Passado pelo tratamento de voz da skill, a música das pausas subiu uns 12 dB e a fala só uns 5 dB, e a
   troca de música que o Flow faz no corte das 5 s ficou alta e estranha (o tênis, 19/12; o Rafael não gostou, no
   vídeo das 13:10). Corrigido trocando a entrada de voz da skill pelo som original do Flow, em mono, com um ganho
   fixo até o volume de antes e só um limitador nos picos acima de −1,5 dBFS, e refazendo só o som. **Regra:** no
   vídeo do Flow, e em qualquer som já misturado, nada de tratamento de voz: o som como veio, só o volume. Passar a
   mono antes de medir (a mistura dos dois lados baixa uns 3 dB) e conferir a mediana dos efeitos depois (−8 a −10 dB).

39. **Sem voz, a régua dos efeitos é a música.** No vídeo da impressora, sem fala, os whooshes no volume de partida
    (0,3) deram -14 dB da música e sumiriam. Com 0,63, ficaram de -4 a -6 dB da música, e o impacto do "3D", em 0,21,
    a -1 dB. A música em 1,04 deu -15,5 LUFS no arquivo (o alvo é -16). **Regra:** sem voz, medir cada efeito contra a
    música no mesmo momento: os das passagens de -4 a -6 dB e o impacto perto de 0 dB.

## Manchete do começo

Pedido do Rafael de 19/12 (P420 1): uma manchete no começo do vídeo, dizendo do que ele trata, em letras bonitas. Com
o OK dele (P423 1), ela vai aos vídeos de IA do robô no vidro escuro: o nome do produto em letra grossa e a vantagem
em itálico, sem marca.
Desde a P463 1 (24/12), a letra é sempre a dourada com serifa, e o que muda com o produto é a abertura do vídeo (lição
61, no fim).

13. **A manchete encostou na legenda e, depois do corte, no rosto.** Nas 1ªs fotos da amostra do climatizador, o
    painel da manchete tocava a legenda da skill logo abaixo, e, depois do 1º corte de câmera (o close), ficaria em
    cima do rosto. Corrigido com o painel menor, de 31% a 40% da altura, centrado a 69% da largura, e com a saída
    antes do 1º corte (os cortes medidos em 2,5 s e 5,0 s, e a manchete de 0 a 2,0 s, ou de 1,5 a 3,5 s depois da capa
    do robô). **Regra:** a manchete fica no lugar livre entre a miniatura (no alto, à direita, até uns 26%) e a
    legenda (a partir de uns 42%, lição 10), medido em cada vídeo, longe do rosto e do produto em todos os quadros do
    tempo dela, e sai antes do 1º corte. Ela ocupa o lugar da 1ª ênfase: duas palavras grandes ao mesmo tempo disputam
    o olhar.
14. **O vidro claro sumiu na parede clara.** Com o painel de vidro claro, as letras brancas quase sumiram na parede
    creme do vídeo. Corrigido escurecendo o fundo do vidro (de 62% a 74% de um quase preto). **Regra:** em fundo
    claro, letra branca só sobre vidro escuro, ou o cartão claro com letra escura. Conferir o contraste nos quadros.
15. **A letra de mão não se lê pequena.** A linha de baixo numa letra de mão (cursiva) ficou ilegível no tamanho do
    celular. Corrigido com uma serifa itálica, que guarda o ar elegante. **Regra:** letra de mão só bem grande, ou
    nada. A linha pequena vai em serifa itálica ou em maiúsculas largas com espaço entre as letras.
16. **O vidro vazio passou do 1º corte.** Na bermuda do teste de 20/12, o 1º corte do vídeo do Flow vem em 1,5 s, e o
    vidro leva 0,38 s para sair: com a manchete até 1,45 s, o painel vazio ficava depois do corte, em cima da bermuda
    no close. Corrigido com uma saída rápida de 0,1 s por fora do vidro (`saidaRapida`, no `Cenas.tsx` do próprio
    vídeo, sem mudar a skill) e a manchete até 1,38 s, legível de 0,3 a 1,3 s. **Regra:** medir o 1º corte antes de
    pôr a manchete; com ele antes de 2,5 s, a saída rápida e o fim da manchete uns 0,12 s antes do corte. Conferir os
    quadros logo antes e logo depois do corte.

## Estilo, música e narração de cada vídeo

Pedidos do Rafael de 20/12 (DECISOES.md, Trabalho com o Claude): cada vídeo com um estilo próprio, que combina com ele
e com a paleta de cores dele, nunca o mesmo do vídeo anterior; música de fundo grátis em todos; narração com roteiro em
alguns dos vídeos sem fala, variando.

17. **O 1º vídeo pelo bot saiu no mesmo estilo dos vídeos de IA.** O vídeo foi no vidro escuro com a letra de
    impacto e a serifa itálica, o mesmo da manchete dos vídeos de IA, e o Rafael pediu um estilo para cada vídeo. Refeito
    com etiquetas de roupa: a tarja na cor da estampa (#C8302A, tirada pelo `paleta.py`: o vermelho do produto, não o
    tom de pele que ele sugere) com a letra branca e borda branca por dentro, e a tarja preta (a cor do produto escuro)
    com maiúsculas espaçadas, as duas um pouco inclinadas, entrando com um carimbo e saindo para o lado. **Regra:** antes
    de montar, rodar o `paleta.py` e escolher o estilo pelo produto e pelas cores dele, diferente do último da lista
    abaixo; a cor de destaque é a do produto, nunca a da pele.
18. **Sem a nivelação desligada, o limitador sobe o volume.** O `alimiter` do ffmpeg vem com o nivelamento ligado: a
    mistura saiu 1 dB mais alta e com o pico em 0 dBFS. **Regra:** `alimiter=limit=0.79:level=disabled` e medir o pico
    depois (ficou em -2 dBFS).
19. **O abaixamento automático da música engoliu demais.** O `sidechaincompress` baixou a música 18 dB sob a voz. Trocado
    por uma curva exata, pelos tempos das falas: -9 dB só durante cada fala, com rampas de 0,15 s. **Regra:** com a
    narração, a música em -18 LUFS e -9 dB sob a voz (a voz ficou 14,7 dB acima dela); sem fala, a música em -16 LUFS.
    Os sons das etiquetas uns 5 dB abaixo da música no momento deles (o pop em 0,38 + 6 dB).
20. **A narração com palavra difícil de pronunciar.** "Vem grandona" saiu "vem em grandona" na voz grátis. **Regra:**
    frases curtas e fáceis, conferidas pela transcrição da voz gerada e do vídeo final, antes de mandar.
24. **A voz do Google vem numa fala só, e o vídeo tem um texto por momento.** As 3 vozes das camisetas vieram cada uma
    com as 4 frases seguidas, em 9 a 10 s, e o vídeo tem 13,7 s, com cada texto no seu momento. Cortadas nos vales do
    som entre as frases, pelos tempos das palavras ouvidas (numa delas não havia silêncio entre a 1ª e a 2ª: o corte
    foi no ponto mais baixo do som entre as duas), e cada frase posta no começo do seu texto, a última adiantada para
    acabar 0,3 s antes do fim. Com a voz em -14 LUFS e a música em -18 LUFS, abaixada 9 dB só durante as frases, a voz
    ficou 12 a 15 dB acima da música em cada frase. **Regra:** pedir a voz numa fala só, com a pontuação marcando as
    pausas; cortar nos vales, pôr cada frase com o seu texto e conferir pela transcrição de cada voz posta e do vídeo
    final que nenhuma palavra perdeu o começo ou o fim. A transcrição sem a frase de dica ouve "mais" como "mas", como
    se fala no Brasil: com a dica, as 3 ouviram "mais". O tom mediano de cada voz (medido, já que o Claude não escuta)
    diz ao Rafael qual é a mais aguda e qual a mais grave.

Estilos já usados (o próximo vídeo usa outro):
- 20/12, 1º vídeo pelo bot (1ª versão): vidro escuro, letra de impacto e serifa itálica, branco e creme.
- 20/12, 1º vídeo pelo bot (2ª versão): etiquetas de roupa na cor da estampa e no preto, inclinadas, com carimbo.
- 20/12, amostra do vídeo de IA do robô (a bermuda): esporte, duas faixas inclinadas no preto e no cinza do produto,
  com a condensada em itálico grosso (a Barlow Condensed, só no projeto do vídeo).
- 21/12, exemplo do dinâmico (a bermuda): uma cena nova a cada frase do locutor, o chicote com borrão, o zoom que
  atravessa a cena, o clarão com tremida, a luz quente, a luz de cinema sutil, a legenda grande em 2 cores (a Poppins
  ExtraBold, branca e no degradê amarelo-laranja, com a sombra suave) e as etiquetas apontando o produto na foto de estúdio.
- 21/12, exemplo do humor (a bermuda): o programa de humor da TV, a faixa branca do meme, o zoom em degraus, a
  letra de quadrinho amarela com contorno preto (a Bangers) e os cartões de raios coloridos.
- 21/12, vídeo do Rafael pelo grupo (a impressora): o dinâmico na Inter ExtraBold, branca e no degradê laranja de
  filamento quente, cinco cenas tiradas da mesma tomada (o close das carinhas, as fileiras, a diagonal), o chicote, o
  zoom que atravessa, a luz quente e o clarão no "3D".
- 21/12, Quero um vídeo do Rafael (a rasteirinha): boutique delicada, nas cores das caixas rosa do vídeo, o cartão
  creme com borda rosa e a letra ameixa (a Inter ExtraBold), e a manchete e a palavra forte na serifa itálica rosa
  (a Playfair Display, OFL).
- 21/12, a mesma rasteirinha na zoeira (só a amostra na conversa, para o Rafael comparar): o meme de internet, a
  Anton branca com contorno preto, o zoom em 3 degraus no laço no tan tan taaan, os emojis do Google (os olhos, o
  apaixonado e a unha) e a caixa registradora no fim, com a música divertida.
- 21/12, vídeo de um amigo pelo grupo, no Dinâmico (o livro interativo): seis cenas, uma por página, cada uma em câmera
  lenta (0,66 a 0,83 vez) para a página caber no tempo da fala, o chicote, o zoom que atravessa, a luz que passa, o
  clarão com tremida no "Nossa!", a letra redonda (a Fredoka Bold, OFL) branca com a palavra forte no degradê de bala
  (rosa ao lilás) e o contorno roxo escuro, e a música "fofa" baixinha sob a voz dela.
- 21/12, vídeo de um amigo pelo grupo, na Zoeira (o massageador de pés de madeira): sem o som do vídeo, o meme da Anton
  branca com contorno preto, palavra por palavra com um pulinho, o arranhão de disco na abertura, o boing no "10
  ROLINHOS", o zoom em 3 degraus nos relevos no tan tan taaan, o tum-dum-tsss no arremate, a caixa registradora no
  fim, os emojis do Google (o tonto, as mãos juntas, a madeira, os olhos, o aliviado, o pé, os brilhos e as sacolas) e a
  música divertida.
- 21/12, modo assistente, no Dinâmico (o protetor solar, sorteado entre o Normal e o Dinâmico, depois da Zoeira):
  sete cenas da mesma tomada (o frasco no rio, o close no número do fator com a tremida e o clarão, a água atrás
  com a faixa de luz, o braço espalhando o creme em câmera lenta), o chicote, o zoom que atravessa e a luz quente, a
  letra de verão (a Luckiest Guy, OFL) branca com a palavra forte no degradê dourado do sol e o contorno azul-marinho
  do frasco, e a música tropical baixinha sob a voz (16 dB abaixo dela).

Vozes do Google já usadas (a de cada vídeo é sorteada entre as 30, sem padrão, tirando só a do vídeo anterior,
pedido de 20/12):
- 20/12, camisetas: Callirrhoe (tom mediano 237 Hz), Laomedeia (203 Hz) e Achird (178 Hz), as 3 mandadas para o
  Rafael escolher.
- 21/12, rasteirinha: Charon (sorteada entre as 27 que sobravam).

## O modo de cada vídeo: humor, sem meme, o dinâmico ou o pacote

Escolha do Rafael de 20/12 (P435 1, DECISOES.md, Trabalho com o Claude): o modo de cada vídeo editado para postar é
sorteado, sem padrão, entre o humor sem o pacote de memes (o exemplo de 21/12), o estilo de antes, sem meme, o dinâmico
(P437 1, 21/12, o kit mais abaixo) e, depois que ele comprar o pacote e o puser no Drive, os memes do pacote. Até a
compra, o sorteio é entre os três primeiros.

30. **O congelado sem som ficou mudo quase 1 s.** No exemplo, depois do arranhão de disco e do pop do texto, o quadro
    parado ficou de 6,5 s a 7,5 s sem nenhum som (-45 a -180 dB a cada 0,2 s). Corrigido com o boing quando o círculo
    fecha e a subida do riser até o cartão seguinte. **Regra:** medir o som a cada 0,2 s em cada parte do vídeo; nenhum
    congelado ou cartão fica mudo mais de 0,3 s.
31. **O riser grátis tem 10 s, e só os 4 primeiros soam.** O som sobe até 3,0 s, fica no alto até 3,75 s e acaba em
    4,1 s; depois é silêncio. O trecho de 9 s a 10 s não tinha som. **Regra:** medir o som de cada efeito antes de
    cortar um pedaço; do riser, usar de 2,2 s a 3,1 s, a subida até o alto.
32. **Os grilos e os sons longos cobriam o resto.** Os grilos em -6 LU da voz ficaram em -10 dB, alto demais para o
    "silêncio constrangedor", e o whoosh longo (5,5 s) e o impacto (2,6 s) passavam por baixo da fala seguinte.
    **Regra:** os grilos 12 LU abaixo da voz; o whoosh longo cortado em 0,9 s e os impactos em 1,0 a 1,2 s, com o fim
    sumindo.

O kit do humor (todo grátis, nada de terceiros sem licença):
- Os efeitos: o zoom em 3 degraus no rosto, um em cada nota do "tan tan taaan", com o quadro na faixa branca do meme
  "EU NO...:"; o congelado com o arranhão de disco e o círculo vermelho desenhado aos poucos no detalhe do produto; os
  óculos pixelados caindo nos olhos medidos quadro a quadro (o Haar do OpenCV); o "tum-dum-tsss" depois da piada; a
  caixa registradora na chamada do fim, com a seta do robô.
- Os cartões de meme: o fundo de raios girando em duas cores, o emoji grande entrando com um pulo e a frase curta
  embaixo. Os emojis são os do Google (Noto, licença Apache 2.0), do pacote `@iconify-json/noto` do npm (`npm pack`),
  desenhados em PNG de 720 px pelo Chromium. As letras: Bangers e Anton (OFL) e Luckiest Guy (Apache), do repositório
  google/fonts (raw.githubusercontent.com).
- Os sons: os de comédia feitos do zero pelo `.claude/scripts/gerar_sons_de_humor.py` (o "tan tan taaan", o arranhão
  de disco, o boing, os apitos, os grilos, o "tum-dum-tsss" e a caixa registradora) e os da biblioteca grátis da skill
  (whoosh, pop, impactos e riser).
- O que nunca entra: humilhar alguém (item 10 das diretrizes) ou um grupo (item 8), pessoa ou desenho deitado, dormindo
  ou comendo (item 15: o cartão do sofá do exemplo não vai a um post), marca, e texto no cartão do produto do app (68%
  a 86% da altura). O produto fica na tela na maior parte do vídeo (no exemplo, uns 11 s de 16 s), e a piada é de quem
  se reconhece nela ("EU NO 1º DIA DE ACADEMIA"), nunca de quem compra.
- Os memes do pacote: nenhum descartado (Rafael, 01/01/2027), também filme, TV, famoso, desenho e jogo; sem limite de
  duração. O número de cada um usado vai na ficha do vídeo, e o que der problema sai, só ele. Com criança, arma,
  tragédia, política, sexo, ofensa a um grupo ou palavrão pesado, o meme ganha antes uma edição que o torne permitido
  (pedido dele, 18h53): cortar a parte ruim, tirar o palavrão do meio, deixar a criança fora do quadro, usar só a imagem,
  sem o som, ou só o som, sem a imagem. Só o que não tem jeito nenhum fica de fora, e nenhum pelo nome do arquivo: ver e
  ouvir antes. Trecho de TV, filme ou série, com cautela (19h31): no máximo 1 vídeo por dia, nunca em dois seguidos nem
  num produto que é campeão de venda. Com os pontos da Saúde em 6 ou mais (a faixa da suspensão), nenhum meme do pacote até os pontos zerarem.
  O humor sem o pacote segue.

43. **O som do vídeo do amigo era conversa de fundo, e a comparação da piada era uma marca.** No massageador (21/12), a
    fala do vídeo não tinha nada com o produto e trazia uma frase que podia soar como piada com o corpo de alguém. O som
    saiu inteiro, e a zoeira ficou na música e nos sons de comédia. A piada dos relevos nasceu como "pisar na pecinha"
    de uma marca de brinquedo de montar e virou "PARECE PISAR EM BRINQUEDO...". **Regra:** fala sem relação com o
    produto não vira legenda nem fica no som; na zoeira, nenhuma marca, nem numa comparação. Sem voz, cada som de
    comédia é medido contra a mediana da música (janelas de 0,3 s): os da piada de -2 a -3,5 dB, o pop em -10 dB, e a
    mistura em -16 LUFS.

A 2ª versão do vídeo pedido na hora (P447 1, 22/12), só no Enviar 1 Agora 📤 (no Quero um vídeo 🎬 do grupo, vai só a edição
do robô desde 27/12, e o Claude o vê para ensinar o robô): o vídeo já foi num estilo sorteado, e a do Claude vai depois, com `segunda_versao` e
`estilo_da_primeira` (normal, zoeira ou dinamico) no `dados.json`: ela sai noutro estilo, para a pessoa escolher entre
duas edições diferentes, e com o jeito próprio do vídeo, que a do servidor não tem.

O tom escolhido no grupo dos amigos (pedido do Rafael de 20/12, 22:3x): quem manda um vídeo no grupo escolhe o tom nos
botões, e ele vem no `dados.json` como `tom`. Com o tom, ele manda no lugar do sorteio: `normal` é o estilo de antes, sem meme;
`zoeira` é o humor sem o pacote (o kit acima); `dinamico` é o estilo dinâmico (o kit abaixo); `pack` são os memes do
pacote (o botão só aparece com o `pack_pode` verdadeiro, P436 3; no caso raro de os memes pararem entre o toque e a
edição, o `dados.json` chega com `pack` e o `pack_pode` falso: o tom Zoeira, com o porquê no `avisos.json`, que vai na
legenda); `aleatorio` é o sorteio de sempre, com o pacote só quando o `pack_pode` do vídeo diz que pode. Sem `tom` (o
robô, o modo assistente e o privado do Rafael), o sorteio.

As escolhas do painel do grupo dos amigos (P440 1, 21/12): o `dados.json` traz também `escolhas`, com `legenda`
(false: nenhuma legenda da fala ou da narração; os textos do estilo, como a manchete e os memes, ficam), `narracao`
(true: uma narração na voz do Google, pelo `vozes-para-o-claude`, como nos vídeos sem fala), `musica` (false: nenhuma
música de fundo) e `fala_original` (`cortar`: o som do vídeo sai inteiro, e ficam a música, a narração e os efeitos
que estiverem ligados). Com tudo desligado e a fala cortada, o vídeo sai só com os efeitos. Sem `escolhas`, o de
sempre.

## O estilo dinâmico (cinematográfico)

Escolha do Rafael de 21/12 (P437 1, DECISOES.md, Trabalho com o Claude), pelo vídeo de uma propaganda feita por IA que
ele mandou: uma cena nova a cada frase, com passagens animadas, de jeito cinematográfico. Entra no sorteio e é o botão
Dinâmico 🎥 do grupo dos amigos.

O kit do dinâmico (todo grátis):
- Os planos do vídeo medidos antes (a diferença entre os quadros, lição 9). Cada frase da fala (pelos tempos das
  palavras ouvidas) ganha um plano, e o mesmo plano volta com outro recorte (de perto, só o produto) quando faltam
  planos. A câmera lenta mistura só quadros do mesmo plano, nunca dois planos.
- As passagens nas trocas: o chicote para o lado e para cima, com borrão na direção do movimento (3 quadros a 24 por
  segundo); o zoom que atravessa a cena, com o borrão de zoom e um clarão curto no meio (4 quadros); o clarão com
  tremida na pausa antes de uma palavra forte; e a luz quente que passa da direita para a esquerda numa troca suave.
- Em cada plano, o empurrão lento (até 1,10 vez), a luz de cinema sutil (contraste um pouco maior, sombras um pouco frias
  e altas um pouco quentes) e, num close, uma faixa de luz que passa pelo produto.
- A legenda grande da fala, palavra por palavra, no tempo de cada palavra: a Poppins ExtraBold (OFL), branca com a palavra
  forte no degradê amarelo-laranja, a sombra suave, cada palavra entrando maior e desfocada até o tamanho dela em 0,2 s,
  no lugar livre do app (lição 10), de 100 a 130 px.
- Na foto de estúdio do produto, uma etiqueta de cada vez (a caixa escura com a barra laranja, no alto à esquerda, longe
  da miniatura), com a linha até o detalhe que a imagem mostra, seguindo a volta lenta da foto.
- Os sons: um whoosh curto em cada passagem, o impacto no clarão e na revelação final, o riser baixinho antes dela e o pop
  de cada etiqueta (a biblioteca grátis da skill), e, depois da fala, a música "energia" do robô (-16 LUFS).

33. **Os efeitos das passagens sumiam sob a voz do Flow.** Com o whoosh curto em 0,175 (o volume da lição 3), as passagens
    do exemplo deram -15,9 dB da voz (a voz do Flow em -16,8 LUFS, medida em janelas de 0,3 s). Subido para 0,366, -9,5
    dB; os impactos em 0,10 e 0,07, de -8 a -6 dB; o riser em 0,04, bem abaixo da fala. **Regra:** no dinâmico, cada
    passagem com o seu som, medido depois da mistura, de -8 a -10 dB da voz; o mesmo volume soa diferente em cada vídeo.
34. **A foto do anúncio trazia uma promessa.** A foto da bermuda tinha "-7 °C", um frescor que a imagem não prova. Ficou
    de fora, e as cenas saíram só do vídeo. **Regra:** foto do anúncio com número, promessa ou marca não vira cena.

38. **A marca da impressora no alto do close.** No close das carinhas, o bico da impressora, com a marca, entrava no
    alto do quadro. O centro do recorte desceu (de 1120 para 1180 px na saída). **Regra:** em cada recorte de perto do
    dinâmico, olhar o alto e os lados do quadro e mover o recorte quando aparece uma marca.
41. **A voz do vídeo do amigo variava 23 dB.** No livro (21/12), a pessoa falava longe do celular: o "Nossa!" ficou em
    -8 dB e a frase do produto ("aperta um botão e entende que é aquela página") em -30 dB, a cada 0,3 s. Com os
    whooshes no volume da lição 33 (0,30), eles ficaram 2 dB acima da voz. Corrigido com um compressor leve na voz
    (`acompressor`, limiar de -26 dB, 2,5 para 1, ataque de 10 ms, soltura de 200 ms e 7 dB de ganho): a variação da
    mistura caiu de 11,7 para 5,7 LU, e os whooshes desceram a 0,15, 9 dB abaixo da voz. **Regra:** medir a voz a cada
    0,3 s antes da mistura; com a parte baixa mais de 12 dB abaixo da alta, o compressor leve vem antes, e os efeitos
    são medidos contra a voz já comprimida.

## Vídeo sem fala do Rafael (o editor pelo bot)

21. **O vídeo veio sem som nenhum e pequeno (464x832).** O preparo da skill extrai o som e parou sem ele. **Regra:** sem
    trilha de som, uma trilha muda antes do preparo (`anullsrc`); vídeo pequeno, ampliado com lanczos e um realce leve
    (`unsharp=5:5:0.55`) até 1080 de largura antes do preparo. Sem fala, nada de fala limpa nem legenda: a edição é a
    do vídeo sem pessoa, com a câmera viva (só o empurrão lento e um pulso na entrada de cada texto, o vídeo já se mexe),
    textos curtos só com o que a imagem mostra, sem marca e sem promessa, um de cada vez no lugar livre de cada momento,
    fora do cartão do produto do app. Sem voz, o acabamento da skill não normaliza pela voz: a mistura vai com ganho fixo.
22. **O texto do alto encostou no produto quando a câmera chegou perto.** O painel logo abaixo da barra de busca (11% a
    21% da altura) tocou a estampa no close. **Regra:** escolher o lugar de cada texto pelos quadros de todo o tempo dele
    e conferir o 1º e o último quadro.

## Vídeo da fonte com a capa, a seta e a chamada do robô por cima

O vídeo do modo assistente e o do Quero um vídeo (P434 1) voltam ao servidor, que põe por cima a capa do robô nos
primeiros 1,5 s, a seta a partir de 2,5 s, a miniatura no alto à direita e a chamada do fim (`espera_do_claude`).

35. **O lugar da lição 10 cobria o laço.** Na rasteirinha, o detalhe do produto (o laço) ficava de 40% a 60% da altura
    em quase todos os quadros, bem onde vai o texto da skill nos vídeos da Shopee. A legenda subiu para 28% a 41%, em
    cima da palmilha, e o laço ficou à vista (de quebra, a marca na palmilha ficou coberta). **Regra:** com o detalhe
    do produto na faixa de 40% a 50%, o texto vai logo acima dele, ainda abaixo da miniatura (25%), conferido nos
    quadros de todo o tempo de cada texto.
36. **A chamada do robô entra aos 2/3 do vídeo.** Por cima do corpo da skill, o servidor põe a chamada do fim de 2/3
    da duração mais 0,3 s até 0,2 s antes do fim (`horarios_dos_textos`, com as 3 partes), no alto ou no meio, onde o
    robô achou lugar. Na rasteirinha de 8,4 s, a narração passaria da entrada dela. O vídeo foi a 0,88 da velocidade
    (9,6 s), a chamada passou para 6,7 s e a última legenda acabou em 6,27 s. A última frase ("toca no produto") ficou
    sem legenda: a seta e a chamada do robô já dizem isso. **Regra:** calcular a entrada da chamada (2/3 da duração
    mais 0,3 s) e acabar a última legenda uns 0,3 s antes. ~~A manchete vai de 1,5 s em diante, porque a capa cobre o
    começo~~ (errado: a capa vem antes do vídeo, e a legenda segue com a chamada na tela; lição 47), e a frase dela é
    a `frase_do_comeco` do `dados.json`, a da medição da P390 1.
37. **O vídeo tinha a trilha de som, mas muda.** O bruto da rasteirinha trazia uma trilha de som em -70 LUFS:
    silêncio. **Regra:** medir o volume antes de decidir. Trilha abaixo de -60 LUFS é vídeo sem som: a narração (pela
    vez do `dados.json`, a `narracao`) e a música de fundo.

## Conferências

4. **A "borda escura" da conferência veio do original.** A varredura apontou 25 quadros (0,7 a 1,5 s) com a borda
   direita escura: era a faixa escura da própria capa do robô, que já estava no vídeo. **Regra:** antes de corrigir
   uma borda, comparar com o mesmo trecho do original.
11. **A amostra sem a edição de hoje abriu com faixas pretas.** Sem a edição do robô para tirar a capa, a abertura
   saiu com a foto solta no meio e faixas pretas em cima e embaixo, diferente das outras amostras, e a diferença podia
   parecer coisa da skill. Corrigido montando a capa pela mesma função do robô (`_capa_da_vez`, a da grade e a do vídeo
   aberto), com a frase curta do produto, sem marca. **Regra:** toda amostra abre com a capa do robô, tirada da edição
   de hoje ou montada pela função dele, para a única diferença ser o trabalho da skill.

## Ambiente do Claude

5. **O render não carregava as letras do Google.** O navegador do Remotion sai sem o proxy deste ambiente e recusava
   o certificado (a renderização parou por tempo esgotado). Corrigido usando o Chromium já instalado com o proxy do
   ambiente, ajustado só na instalação de teste. **Regra:** num ambiente novo, configurar o navegador e o proxy antes
   do 1º render.

40. **Dois vídeos juntos demoram.** O Rafael perguntou por que demorava (21/12, 00:3x): o pacote tinha 2 vídeos, um
    deles com a voz por gravar no servidor. Com a voz pedida logo no começo (uns 5 min de ida e volta) e o outro vídeo
    feito nesse tempo, cada um voltou sozinho, assim que ficou pronto: a impressora 11 min depois de aberto o pacote e
    a rasteirinha 14 min depois. O desenho quadro a quadro em Python levou uns 40 s para 10 s de vídeo. **Regra:**
    pedir as vozes primeiro, mandar cada vídeo assim que fica pronto (um `receber` por vídeo) e não esperar o último.
42. **O vídeo de 15 s saiu com 47 MB.** No livro (21/12), o render com `-crf 18` deu 25 Mbps, perto do limite de 48 MB e
    pesado para o amigo baixar no celular. Com `-crf 20 -maxrate 16M -bufsize 32M`, 32 MB, sem perda que se veja nos
    quadros. **Regra:** os vídeos dos amigos e do Rafael saem com esses três; o de 15 s fica perto de 30 MB.
44. **O aviso do pedido do amigo ficou 1 h 17 na fila.** Em 21/12, os avisos do #849 das 09:28, 09:29 e 09:36 chegaram
    durante um turno longo (o conserto do curso) e só foram lidos às 10:45. Os dois vídeos que esperam o Claude foram
    editados, mas o do pedido de um amigo no Quero um vídeo 🎬 (09:29), que espera só 30 min (P434 1), foi só com a
    edição normal, sem a 2ª versão (P438 1). **Regra:** num turno longo, chamar o `ReadNotifications` a ~~cada meia
    hora~~ cada 5 min (21/12, a edição mais rápida, DECISOES.md), e antes de qualquer conserto demorado.
45. **A edição montada do zero levava de 12 a 27 min por vídeo.** Em 21/12, o Rafael pediu o vídeo em uns 10 min.
    Com os moldes do Claude (um para cada tom e um para o som, só no ambiente dele, nas tarefas "Moldes de edição do
    Claude, parte N"), o vídeo vira um plano em dados, e o render em 4 partes ao mesmo tempo leva uns 30 s para 15 s
    de vídeo. Os moldes saíram iguais, quadro a quadro e no som, às três edições aprovadas de 21/12. **Regra:** cada
    vídeo sai do molde do tom dele; o estilo novo aprovado ganha o molde dele antes de entrar nos pedidos (pedido de
    21/12), conferido contra a edição aprovada, numa parte nova das tarefas.
46. **Os testes no primeiro plano seguraram o aviso por 6 min.** Em 21/12, às 14:54, o aviso de um vídeo do modo
    assistente chegou enquanto a suíte de testes rodava 6 min no primeiro plano; com o molde, a edição levou uns 7 min
    (o plano, os quadros de prova, o vídeo em 32 s e o som) e o vídeo voltou ao servidor 13 min depois do aviso.
    **Regra:** nos turnos com vídeos para chegar, a suíte de testes e outros comandos longos rodam em segundo plano,
    com as notificações lidas no meio; ~~no vídeo do modo assistente, a chamada do robô entra aos 2/3 da duração mais
    0,3 s, e a legenda acaba antes dela (lição 36), mesmo com a fala até o fim~~ (corrigido pela lição 47).

47. **A legenda ficou comida pela miniatura e pegou só parte da fala.** No protetor solar de 21/12 (o Dinâmico, que
    o Rafael mostrou às 15:43), o alto das letras ficou a uns 27% da altura, colado na miniatura do robô (que vai até
    uns 26%, com a moldura), e o fim da linha parecia comido por ela. E a legenda pegou só o meio da fala: a capa do
    robô não cobre o começo do vídeo da skill, ela vem antes dele (o vídeo final tem 1,5 s a mais), e o "esse aqui é
    o melhor protetor solar..." do começo passou sem legenda, com a manchete no lugar dela; a fala depois da entrada
    da chamada ("como ele é super fluido...") também ficou sem legenda. O cortador de filme do mesmo dia saiu com o
    mesmo começo. **Regra:** (1) o 0 s do vídeo da skill é o 1,5 s do vídeo final, e toda a fala, do 0 s ao fim,
    ganha legenda, também com a chamada do robô na tela; (2) a faixa de cima, até uns 26% (a miniatura à direita e a
    caixa da chamada à esquerda, de 12% a 23%), é do robô: o alto das letras fica abaixo de 555 px no vídeo de 1920
    (uns 60 px abaixo da miniatura); (3) a manchete e a legenda aparecem juntas, cada uma na sua faixa (a manchete
    de 29% a 38%, a legenda logo abaixo, até uns 50% no lado da seta e até 66% no outro), nunca uma no lugar da
    outra; (4) a chamada entra aos 2/3 do vídeo final mais 0,3 s, que no tempo da skill é 2/3 da duração dela menos
    0,2 s, sempre no alto, onde a legenda não vai.

48. **O aviso de um vídeo ficou 12 min na fila enquanto eu preparava outro.** O aviso do vestido (21/12, 15:40) chegou
    no meio da edição do cortador, e eu só li as notificações quando ele acabou: o vídeo saiu 19 min depois de pronto
    para editar. **Regra:** com vídeos para chegar, ler as notificações a cada passo da edição (depois da prova,
    depois do render, depois do envio), e não só entre um vídeo e outro.

49. **Voz de homem numa moça que falava para a câmera.** No vestido de 21/12, sorteei a voz da narração entre as 30 do
    Google sem olhar quem aparece (saiu a Umbriel, de homem), e a narração foi por cima da boca da moça, que falava
    outra coisa: a leitura labial não batia (o Rafael mostrou às 16:11). **Regra (P446 1):** (1) antes da voz, ver o
    vídeo: quem aparece, se fala para a câmera e o que diz (a transcrição do bruto); (2) com alguém falando em
    português, a voz dela fica, com a legenda e a música baixa, e não há narração; (3) na narração, a voz é do gênero
    de quem aparece: de mulher, Achernar, Aoede, Autonoe, Callirrhoe, Despina, Erinome, Gacrux, Kore, Laomedeia, Leda,
    Pulcherrima, Sulafat, Vindemiatrix e Zephyr; de homem, Achird, Algenib, Algieba, Alnilam, Charon, Enceladus,
    Fenrir, Iapetus, Orus, Puck, Rasalgethi, Sadachbia, Sadaltager, Schedar, Umbriel e Zubenelgenubi; (4) com a voz
    gravada na mão, conferir o tom dela (a mediana da frequência: a de homem fica até uns 155 Hz, a de mulher, de uns
    165 Hz para cima) antes de montar; (5) na dublagem (a voz tirada pela própria pessoa), cada frase só enquanto a
    boca mexe e, fora disso, a imagem no detalhe do produto.

50. **O vídeo em pedaços congelava do 2º pedaço em diante.** Na 1ª versão dos estilos feitos pelo servidor (22/12), cada
    pedaço lido do meio do vídeo começava com o 1º quadro dele repetido por vários segundos: o ffmpeg enche o tempo que
    falta antes do pedaço. Os quadros de prova estavam certos (lidos de outro jeito), e só o vídeo final visto inteiro
    mostrou. **Regra:** o pedaço cortado volta ao tempo zero (`setpts=PTS-STARTPTS`), e o vídeo pronto é visto do começo
    ao fim, nunca só as provas.
51. **A palavra forte na cor do produto sumia em cima dele.** O texto fica quase sempre por cima do produto: o azul num
    frasco azul não se lia. **Regra:** a palavra forte vai numa cor longe da do produto, e a cor dele só no contorno
    escuro.
52. **A música tocava só a introdução.** As 11 músicas do robô começam baixinhas (uns 10 dB abaixo) e só ficam cheias
    entre 5 e 23 s: num vídeo de 10 a 15 s, só a introdução tocava. **Regra:** a música começa no compasso em que ela
    fica cheia (`videos.MUSICA_CHEIA`).
53. **A legenda dizia o que estava na imagem, não o que a voz falou.** Nas amostras de 22/12, "flores lindas" saiu
    "lavandas lindas" (o produto na tela era uma lavanda), e noutro vídeo faltou a 1ª frase inteira; num narrado,
    "traz" saiu "trás". **Regra:** a legenda pronta é comparada, palavra por palavra e desde a 1ª frase, com a
    transcrição do som; o que não bate é ouvido de novo (o servidor faz o mesmo: `edicao_video._conferir_com_o_som`).
    No vídeo narrado, a legenda é o próprio texto da narração, nunca o que foi ouvido de volta.
    No vídeo cortado em cima da fala, a palavra que falta no começo nunca é completada: a legenda começa onde a voz
    começa.
54. **A marca do kit na capa.** A ordem de nunca pôr a marca estava no pedido, e a capa saiu com ela mesmo assim.
    **Regra:** antes de escrever, listar as marcas e as linhas que aparecem no nome do anúncio, na embalagem e no
    vídeo, e conferir cada texto com a lista: a capa, a frase, a vantagem, os textos do estilo e a chamada
    (`edicao_video._sem_marca_nos_textos`). A legenda da fala continua dizendo o que a pessoa diz.
55. **O emoji de duplo sentido num produto de criança.** Na amostra de 22/12, a cueca infantil ganhou o rosto com calor,
    de língua para fora, em cima de "macio". **Regra:** esse emoji nunca entra, em vídeo nenhum; no produto de bebê ou de
    criança, só os inocentes (o bebê, o urso, a estrela, o sol, a bola, o certo...), a mesma lista do servidor
    (`estilos_da_edicao.EMOJIS_DE_CRIANCA`), e nenhuma piada com a peça ou com o corpo.
56. **A passagem por cima da que o vídeo já tem duplicava os títulos.** Na caixa térmica de 22/12 (o vídeo da loja, com os
    títulos dela no alto, a narração e a música), a passagem de luz caiu onde a fonte já dissolvia uma cena na outra, e os
    títulos apareceram em dobro por uns quadros. **Regra:** as passagens só nos cortes secos da fonte (o `select` de cena do
    ffmpeg), nunca em cima da dissolução dela, e o zoom fica igual dos dois lados. No vídeo com os títulos do criador no
    alto, eles ficam inteiros (o zoom até 1,07, com o centro perto deles), e a legenda da fala vai no vão entre o título e o
    produto (de 31% a 40% da altura), nunca em cima de nenhum dos dois. Do pedido à entrega, 4 minutos.
57. **O vídeo do pack que o Rafael comprou é o mesmo que milhares de alunos postam.** A dona do pack pede, antes de postar,
    a música trocada, um gancho próprio e pequenos cortes, porque a Shopee pode tomar o vídeo igual por duplicado
    (23/12). **Regra:** no pedido com `trocar_a_musica` no `dados.json`, a música dele nunca fica: sem fala, entra a nossa
    ou uma narração nossa; com alguém falando, a voz fica e a nossa música vai por baixo no lugar da dele, quando der para
    separar. O gancho é sempre outro que o do vídeo, e cada um leva cortes ou zooms de verdade, também no Normal.
58. **A IA que fez o vídeo trocou uma peça do produto.** Na serra mármore do pack (23/12), o corpo é o do anúncio, mas o
    disco do vídeo é o de dentes, de madeira, e o do anúncio, o de cortar piso: a conferência do servidor olha o produto
    inteiro e aceitou. **Regra:** no vídeo feito por IA, comparar com a foto do anúncio também as peças que mudam o uso (o
    disco, a lâmina, o bico, o plugue), e dizer a diferença a quem pediu, no `avisos.json`, junto do Rótulo de IA. Nesse
    dia, dois avisos de vídeo chegaram no meio de uma hora de testes, e o primeiro passou do prazo: nos turnos longos, um
    vigia em segundo plano olha o PR de avisos de minuto em minuto e me interrompe.
    No mesmo vídeo, a legenda "Olha essa potência" ficou embaixo da seta do robô, que entra com 1,0 s do nosso tempo.
    **Regra:** a folha da prova dos moldes desenha em vermelho o que o robô põe por cima (a miniatura, a seta e a
    chamada), e nenhum texto nosso cruza um desses retângulos.

59. **A air fryer saiu com um texto em cima do outro, e eu tinha aprovado (23/12, 21h49).** A frase do começo e a legenda
    da fala entravam juntas no meio da tela, por cima do visor; a piada ("Cadê a batata?") entrava embaixo da fala; e a chamada
    vermelha do robô dizia "garante já a sua" no mesmo segundo em que a voz dizia "garanta a sua". O Rafael viu na hora:
    "Ficou legenda sobrelocada em cima de outra legenda". **Regra:** um texto nosso de cada vez. A frase do começo vai sozinha,
    com a música, no alto, ao lado da miniatura, e a voz começa depois dela (o vídeo segura o 1º quadro uns 2 s, com a câmera
    chegando); no vídeo com voz, a graça é um emoji, um som ou o zoom, nunca um segundo texto; a legenda da fala vai numa linha
    só, a palavra forte em outra cor, com uns 40 px (em 1920) entre ela e a plaquinha da seta; o emoji, do lado da linha, com a
    folga medida; o bloco sai 0,2 s ou mais depois da última palavra dele, sem passar por cima do seguinte; e a chamada do robô
    fica de fora quando a voz já a faz (o `opcoes.json` com `sem_a_chamada`).
60. **Só vale o vídeo como o Rafael o recebe.** Naquele dia, olhei o meu corpo numa folha pequena, com 2 quadros por segundo,
    antes de o robô pôr a capa, a seta e a chamada, e depois vi o final em 5 quadros e o dei como certo. **Regra:** com o corpo
    pronto, o `.claude/scripts/como_ele_ve.py` monta o vídeo final (o `por_cima` do `dados.json`), e eu assisto a todas as
    folhas, 6 quadros por segundo, procurando o defeito, e não a confirmação: dois textos juntos; letra encostando em outra, na
    miniatura, na seta ou na borda; acento comido; texto por cima do detalhe do produto; palavra rápida demais; chamada
    repetida; peça do robô que ele desligou no painel; e o fim torto (a fonte que já começa a mudar de cena: cortar antes e
    segurar o último quadro bom). A fala do vídeo pronto é transcrita de novo e conferida com os tempos da legenda. Os moldes
    recusam sozinhos os textos que se encostam (`nucleo.validar`), e o que mudou no último minuto é visto de novo inteiro.
61. **A frase do começo com a cara da legenda da fala (24/12, 1h24).** Em letra grossa, branca e no mesmo lugar, o Rafael
    confundia uma com a outra. O cartão claro e as seis letras novas por cima do mesmo vídeo não resolveram ("Ainda não"): o
    que ele aprovou foi o vídeo refeito do zero, com a imagem contando a frase. **Regra (P463 1):**
    - a letra: "ACHEI NA SHOPEE" pequeno e espaçado, um fio dourado, o meio inclinado e branco e a parte forte grande,
      dourada, em serifa, com um brilho que passa. Uma linha entra depois da outra, em 1 s, e a frase inteira fica 1 s parada;
    - a abertura mostra o que a parte forte diz, e no quadro em que ela acaba a coisa acontece: a air fryer que "deixa ver
      tudo" acende, o vestido que "rouba a cena" sai de trás da cortina. Uma ideia por produto, nunca a do vídeo anterior
      (a garrafa que desembaça, o organizador que arruma a bagunça, o tênis que sai da sombra, o cheiro que vira fumaça). No
      cortador de filme ("não embola"), a tela veio coberta pelo próprio filme, com a frase impressa nele, e a lâmina cortou
      os dois: a frase que vai embora com a cena é ainda melhor do que a que só some;
    - a música vai abafada até ali e abre no mesmo quadro, com o som da coisa (o clique da luz, o pano da cortina);
    - a frase fica sozinha: a voz e a legenda esperam por ela, e a miniatura também (`miniatura_em` no `opcoes.json`);
    - depois, a câmera chega no que a voz diz, e só entram traços e ícones finos dourados, no vazio ao lado do produto;
    - o fim volta ao começo (a luz apaga, a cortina fecha), para o vídeo emendar quando repete.
    O que quase passou: no escuro, o visor aceso precisa do brilho próprio, senão some; o brilho no tecido multiplica a cor da
    peça (somar branco faz mancha) e fica só nela; a sombra da cortina some junto com a largura dela, senão corta seco no
    último quadro; o ícone nunca encosta na manga nem na mão; e a foto do anúncio com faixas brancas dos lados estraga a capa.
    E, antes de escolher o enquadramento, olhar onde cai a seta do robô (de 54% a 65% da altura, à esquerda): no cortador, ela
    cobria o começo do corte, e a cena subiu 17% para o corte ficar inteiro acima dela, com a legenda na mesa vazia. A cena
    curta para a fala ganha câmera lenta com o movimento calculado (`tempos`, no molde), sem o fantasma da mistura de quadros.
    O molde é o `elegante.py`, com os planos da air fryer, do vestido e do cortador.
    Das amostras das aberturas do robô (24/12, 3h), que valem também aqui: a luz do holofote precisa do lugar do produto, com
    a frase longe dele (sem isso, ela iluminou a mão); o fio ou a costura que passa por trás das letras se apaga ali; o
    tecido só parece tecido com dobras largas e desiguais (as finas e iguais, em marrom, viram ripa de madeira); e o texto da
    tela nunca descreve o que a pessoa já está vendo ("Azul vivo muito lindo"): diz o que aquilo muda para ela.
62. **A voz falava do marrom com o azul na tela, e prometia (24/12, 4h).** Nos vídeos que o robô narra sozinho, a voz disse
    "essa cor marrom" com o chinelo azul na tela, "massageia e garante bem-estar" e "caminha com segurança". **Regra**, também
    nas narrações que eu escrevo:
    - antes de escrever, a lista do que aparece, de que segundo a que segundo: cada frase entra na hora do que ela diz, e a
      que aponta para a tela (uma cor, "aqui", "essa tira") nunca sai com outra coisa na tela;
    - a fala é de uma amiga mostrando um achado: a cena que a pessoa vive, o que incomoda e, de cada coisa, o que muda para
      ela, e não o que a imagem já mostra ("cada coisa fica no seu canto", e não "tem seis divisórias");
    - nunca que dura, não estraga, não machuca, não cansa, não escorrega ou é seguro, nem quando o nome do anúncio diz
      (`promessas.py`), nem "comprei" ou "uso": quem fala é uma voz de IA;
    - o silêncio se reparte entre as frases, e nenhum trecho passa de uns 5 s sem ninguém falar;
    - para conferir, as folhas com o segundo escrito em cada quadro ao lado da fala transcrita com os tempos, frase por
      frase; e a legenda também: uma palavra que o som não confirmou apareceu sozinha 8 s antes da hora.
63. **O chinelo de "Cansado de amarrar tênis pra sair?" (24/12, 16h08).** A abertura mostra o incômodo da frase e o desfaz: um laço
    de cadarço atravessa a tela no escuro, as pontas são puxadas, o nó cede com um estalo no fim da frase, e a luz acende no
    chinelo (`cadarco`, no `elegante.py`). Vale para outras frases de incômodo: a coisa que atrapalha tampa o produto e vai
    embora sozinha. Do resto do vídeo:
    - muitas cores: cada uma dita no corte dela, com a palavra na cor, e, antes, uma sequência rápida de quatro delas em
      "combinar com tudo". O corte de cada uma cai uns 0,05 s antes da palavra;
    - a voz não descreve: "esse você calça em pé, com a mão cheia de sacola", "nada daquela borracha lisa", "dobra inteiro e
      volta", com a dobra e a volta no tempo das palavras (o trecho partido em três velocidades);
    - o que eu só vi nas folhas: "VAI" e "PRODUTO" ficaram menos de 0,2 s na tela, como última palavra do bloco (o molde agora
      recusa: `nucleo.palavras_que_piscam`; a palavra curta vai para o bloco de antes ou de depois), e um fantasma da cena de
      antes no começo de um corte: a troca do bruto era em fusão. Antes de escolher o corte perto de uma troca, ver os quadros
      com contraste (`eq=contrast=1.6`).
64. **Texto certo na hora certa ainda pode ser fraco (24/12, 16h30).** Nas amostras do robô, a IA que escreve olhando a imagem do
    momento acertou a cor e a hora, mas escreveu "Lave com ele", "Segurar firme" e "Hidrate a mecha". **Regra**, para os textos do
    robô e para os meus: a linha é uma frase que se diz em voz alta ("O notebook entra e sobra espaço"), e as linhas, em
    sequência, contam uma historinha; o momento em que não há nada para dizer fica sem texto. Pedir à IA duas historinhas
    inteiras e ficar com a melhor deu textos bem melhores do que pedir três opções de cada linha: soltas, elas não se continuam
    ("Tem ciclo até para o tênis", "O cesto de inox é gigante", "Minha manta cinza cabe inteira").
65. **A mochila de "você leva tudo arrumado pra aula" (24/12, 17h55).** A abertura é uma parte do próprio produto: o tecido da
    mochila com o zíper na cor dele; a frase fica em cima do tecido, o cursor corre no fim dela, a tela se abre no vídeo, e,
    no último texto, o zíper fecha ("Fechou o zíper, partiu aula!"). O vídeo começa e termina com a mesma peça (`ziper`, no
    `elegante.py`). **Regra**: o que abre e fecha no produto (o zíper da bolsa e do casaco, a tampa, a gaveta, a porta) abre e
    fecha o vídeo. Do resto do vídeo, que só tem música:
    - os textos dizem o que a mão está fazendo, no instante em que ela faz, na parede vazia do alto, à esquerda da
      miniatura: "O estojo já vem junto", "Cada lápis no seu elástico", "Vira a folha e cabe mais";
    - o que eu só vi nas folhas: o "fantasma" da mão em quatro trechos. A câmera lenta inventa os quadros do meio; no trecho
      em velocidade normal, o tempo do corpo e o do bruto têm de cair, os dois, em múltiplos de 1/30 s, e nenhum é inventado;
    - o traço dourado preso à imagem acaba no corte: um quadro a mais, e ele fica solto na cena seguinte;
    - uns 7% de cada lado da tela somem em alguns celulares: texto só entre x 75 e x 1005 (de 1080);
    - o texto do fim não encosta na miniatura, que volta para o canto dela nessa hora.
66. **O vídeo começava mudo (24/12, 18h30).** Medindo o começo dos vídeos prontos, os 1,5 s da capa iam em silêncio total em todos
    os que têm som próprio, também nos meus: o corpo só começa depois dela. **Regra**: o som do corpo sai com 1,5 s a mais no
    começo, a mesma música do vídeo, abafada como na frase, desde o primeiro instante, e o `opcoes.json` leva `som_da_capa`;
    conferir com o `como_ele_ve.py --som-da-capa` (o vídeo pronto começa com som, e a legenda continua no tempo da fala).
    Medir o que não se ouve: eu vejo o vídeo pelas folhas, e o silêncio não aparece nelas.
67. **O buraco depois da capa (24/12, 18h47).** Com o som na capa, a mochila ficou com a música alta por 1,5 s, 1 s quase
    muda e a música de volta: a do vídeo começava baixinha (o fim da frase de antes). **Regra**: medir o volume de 0,25 em
    0,25 s nos 5 primeiros segundos do vídeo pronto; a música que começa baixinha tem o começo trocado pelo trecho parecido de
    mais adiante, até a primeira batida (no meu molde, `capa.py musica`; no robô, `videos.emenda_da_musica`). E o fade de
    entrada com 0 segundo vira 1 s no ffmpeg: usar 0,002.
68. **O livro com a legenda do criador no pé da tela (24/12, 20h, e o borrão que o Rafael viu às 20h39).** A abertura é a capa dura
    do próprio livro, na cor dele, com a frase em dourado e uma moeda em relevo, que é o assunto: a capa vira, três folhas passam
    e o vídeo aparece atrás delas; no fim, as folhas voltam, a capa fecha, e a chamada fica nela (`livro`, no `elegante.py`). O
    erro: a legenda do criador, no pé da tela, fica embaixo do cartão do produto do app, e eu a apaguei para pôr a nossa ao lado
    da seta, refazendo o pedaço do livro que ela cobria. Parado, ficou perfeito; com o livro mexendo rápido, virou um borrão
    escuro. Eu vi umas manchas nas folhas e deixei passar, porque "o cartão do app cobre". Ele viu no Telegram e parou o vídeo
    bem ali. Troquei o apagado por um rodapé de couro, e ele preferiu o livro inteiro, apagado como na primeira vez, sem a
    mancha: "pode continuar apagando igual vc fez da primeira vez ficou melhor". **Regras**:
    - a legenda do criador que atrapalha pode sair, com o que ficava embaixo refeito, e dá para melhorar o que se tira. A mancha
      vinha de três coisas: a máscara das letras incompleta (o miolo do "o" e do "a", o halo da compressão), a máscara de um
      quadro usada no vizinho em que a legenda já tinha saído, e o pedaço de outro quadro posto torto. A ferramenta nova
      (`apaga_legenda.py`) faz a máscara de cada bloco da legenda, só nos quadros em que ele aparece; põe o que outros quadros
      mostram ali, só onde eles concordam entre si e combinam com o que está em volta; o quadro que anda rápido e as bordas vão a
      uma rede própria para isso (LaMa, livre); e o tom é acertado no fim, sem degrau;
    - o que deu o acabamento, na 3ª versão, foi o vizinho inteiro no lugar do remendo: para as letras miúdas impressas e a ponta
      do dedo, um quadro só, já limpo, alinhado pelo que se vê em volta da legenda (`findTransformECC`, só com o livro ou só com
      a mão no alinhamento), fica firme onde vários pedaços de quadros diferentes embaralham. O fundo liso (a parede e a risca
      dela) é refeito pelo que está logo abaixo da legenda, porque anda diferente do produto. A beirada do que mexe por cima (o
      dedo) vai até onde ela aparece entre as duas linhas da legenda. E o pedaço que um quadro tem e os vizinhos não é defeito;
    - quando nem assim fica limpo, o rodapé no material da abertura (`rodape`), do alto da legenda dele até o pé, ainda serve;
    - a mancha vista na folha é defeito, mesmo num lugar que o app cobre: o Rafael vê o vídeo inteiro no Telegram, antes de postar;
    - a folha de 0,17 em 0,17 s não mostra o que dura três quadros: em todo trecho em que algo foi tirado ou refeito, ver quadro a
      quadro as partes em que a imagem mexe rápido;
    - quando a voz lê uma frase que está escrita no produto, um contorno dourado se desenha em volta dela e anda com a mão
      (`contorno`), no lugar de um texto por cima repetindo a frase;
    - quem fala rápido enche a legenda de blocos de menos de meio segundo, e o molde os recusa: juntar dois curtos num só ou
      passar uma palavra para o bloco do lado, com a última palavra de cada um 0,22 s ou mais na tela;
    - a palavra em que o reconhecimento de voz fica em dúvida está escrita na legenda do próprio criador: conferir nela.

69. **O contorno dourado se desenhava em silêncio (24/12, 23h01).** O Rafael pediu um som baixo que imitasse o risco, e foram três
    versões. A 1ª, um chiado de feltro feito do zero: ele gostou, mas queria um lápis. A 2ª, um lápis de verdade escrevendo, em
    risquinhos curtos: "parece q está escrevendo e não fazendo um traço igual foi no vídeo". A 3ª, o mesmo lápis em dois traços
    longos, um para cada lado comprido da linha: "agora ficou muito bom". **Regras**:
    - antes de escolher o som, dizer o gesto em voz alta: a linha se **traça** (um som contínuo), a palavra se **escreve** (risquinhos,
      uns 12 por segundo, cada um sumindo antes do seguinte), o carimbo **bate**, a folha **vira**;
    - o traço longo sai de pedacinhos de 36 ms da gravação, emendados, os agudos quando a linha corre e os surdos nas curvas;
    - o som de uma coisa conhecida sai de uma gravação de verdade, quando há uma livre: os pacotes `@fastmotion/sfx` (320 efeitos,
      CC0) e `game-sound-effects` (909, CC0) do npm têm lápis, giz, papel, caixa, moeda e porta; o feito do zero fica para o resto;
    - o som segue o que se vê: começa com a linha, fica mais forte quando ela corre, anda de um lado ao outro com ela e acaba junto;
    - embaixo da fala, uns 10 dB abaixo dela no trecho, na faixa em que a voz tem pouco som (de 2 a 7 kHz), e a fala transcrita de
      novo tem de sair igual, palavra por palavra.

70. **A abertura com uma música e o vídeo com outra (25/12, 1h54).** Na amostra do porta-joias, uma das nossas tocava na capa e na
    frase, sumia, e a do vídeo entrava depois de um buraco: "dá um choque de quebra de ritmo". **Regras**:
    - uma música só, da capa ao fim. A do vídeo em que ninguém fala abre no trecho dela igual ao da emenda
      (`videos.emenda_da_musica`); a do vídeo com fala sai de baixo da voz (`separacao_shopee_video.so_a_musica`); a nossa, posta no
      vídeo sem música, começa já na capa;
    - o vídeo com fala e sem música que leva só o som da cena na abertura está certo; outra música ali, não;
    - no "tem música?" da IA não se confia sozinho: ela disse que não num vídeo com a música bem alta. A batida do som responde
      (`videos.tem_batida`);
    - antes de mandar, comparar o som dos primeiros segundos com o do vídeo de origem e o das 11 músicas, e olhar o volume de 0,1 em
      0,1 s na hora em que o produto aparece: nenhum buraco ali.

71. **O produto sem vídeo nenhum virou um comercial, com a foto do anúncio (25/12, 3h36).** O tênis de uma loja das Ofertas
    Exclusivas não aparecia em vídeo nos grupos, e o Rafael mostrou um Reel de sapato numa pedra, com sol e sombra de planta: "tipo de
    anúncio, né? ... ficou uma pegada boa, que eu gosto". O servidor faz isso sozinho (`comercial_da_foto.py`); para um caso que pede
    mais cuidado, o motor é o mesmo (`desenho_do_comercial.py`, com o plano em JSON), e a edição vai por cima. **Regras**:
    - o produto é a foto do anúncio, recortada, e nunca é redesenhado: a letra e a costura mudadas viram punição. Só a luz da cena passa
      por cima dele;
    - serve a foto de fundo liso, com o produto inteiro, em pé e visto quase de frente. A montagem, a modelo, o produto deitado visto de
      cima e o logo solto do vendedor não servem, e nenhum enquadramento salva;
    - as tomadas do Reel: o produto chegando, dois detalhes de perto, outro cenário e ele inteiro de novo, cada corte na batida (com a
      música elegante, um a cada 4 batidas), e o sol entrando na hora em que a música abre;
    - o texto de cada tomada diz o que a imagem está mostrando ("OLHA ESSA COSTURA DUPLA", com a costura na tela) e só o que a foto e o
      anúncio provam: "camurça" saiu, porque o anúncio diz sintético;
    - de perto, a sola fica acima da seta, com o texto ao lado dela; de longe, o texto vai no alto, do lado da parede vazia. A miniatura
      sai (`"miniatura": "sem"`): o vídeo já é a foto;
    - o que denuncia a montagem: a sombra fraca embaixo do pé (ela é escura onde ele encosta e some em poucos centímetros), o fio branco
      do fundo em volta do recorte, o vento que entorta a folha e a bancada com o veio de pé. Olhar os quatro de perto antes de mandar;
    - a luz desenhada não pode disputar com o produto: no 1º que o servidor fez sozinho, as frestas da persiana cobriam a parede, a
      bancada e o tênis de listras, e o olho não achava o tênis. A luz de janela fica do tamanho da janela, com o produto quase todo
      numa luz só;
    - o arquivo pede o Rótulo de IA: a cena em volta é feita por computador.
72. **A 1ª análise de vários vídeos juntos (25/12, 4h52).** O Rafael pediu que cada vídeo feito ou editado seja analisado para o
    próximo sair melhor. Lado a lado, inteiros, os oito mais novos mostraram o que se repete. **Regras**:
    - o texto entra no quadro em que a coisa já aparece, e nunca antes: "Coloquei as correntes nos ganchinhos" ficou 3 s na tela com a
      caixa vazia. Marcar no plano o segundo em que a mão termina a ação, e pôr o texto dali em diante;
    - a miniatura não fica em cima do nome do produto: no livro, ela cobriu o título o vídeo inteiro. Olhar o canto dela em todas as
      cenas e, quando cobre, descer ou afastar o produto no quadro, ou pôr a miniatura só depois (`miniatura_em`): ela vai em todo
      vídeo (lição 74);
    - trecho parado de mais de 4 s pede um acontecimento (um contorno, um texto, uma aproximação): o livro ficou uns 9 s igual;
    - o que deu certo e vale repetir: a abertura feita do próprio produto (só ela; o fim, não: lição 74), o texto exato do que a mão
      mostra na hora em que mostra, e o contorno que acompanha a frase lida.
73. **O texto por cima do produto que não sai do lugar (25/12, 8h).** O 1º comercial feito pelo botão Vídeo de um Produto, o de um
    chinelo de banho, tinha a legenda em cima dele do começo ao fim e a miniatura com a mesma foto ao lado. No vídeo de gente usando, a
    mão e o produto se mexem, e a legenda passa; na foto do anúncio, ele fica parado embaixo do texto. **Regras**:
    - no comercial feito com a foto, nenhum texto por cima do produto: a miniatura no canto de cima e o texto ao lado dela, a partir de
      228 px (de 1920), depois da barra de busca do app, que vai até 210, e o produto inteiro começa embaixo dos dois, de uns 510 px. O
      servidor já faz assim (`estilos_da_edicao._no_alto_do_comercial`);
    - quando a tela não tem lugar para os dois, a câmera desce o produto: refazer o quadro custa menos do que espremer a letra;
    - o acento da maiúscula sobe uns 20 px acima da letra: medir a tinta, e não a caixa do texto;
    - a abertura do chinelo de banho foi o vidro do box embaçado, que três passadas de mão limpam: ela pode sair do lugar em que o
      produto é usado, e não só do material dele;
    - o efeito se mede contra a música no pedaço dele, e não no vídeo inteiro: o vidro sumia embaixo dela com o mesmo número que servia
      no silêncio. O vidro limpo ficou 7 dB abaixo da música, o embaçar, 6, o vento, 11, e o lápis, 10;
    - o traço que ainda não começou deixa um ponto na tela quando a ponta dele é redonda: começar com o traço todo fora.
74. **O texto cortado que eu não vi, porque não abri o que ele recebeu (25/12, 10h25).** A 2ª versão do chinelo chegou ao Rafael com a
    foto pequena do canto por cima do fim de todos os textos, e com o vidro embaçando de novo no fim: "Vc revisou esse vídeo? acredito q
    não. Pq o texto ficou cortado". Eu tinha visto o vídeo inteiro, sem a foto, no meu computador. O pacote foi fechado com uma cópia
    antiga do código, que não conhecia a opção de deixá-la de fora e a jogou fora calada. Tirei a foto, e ele: "Mas cadê a miniatura? É
    importante ter a miniatura no vídeo tbm". **Regras**:
    - a miniatura vai em todo vídeo, e quem se arruma são os textos: ela ocupa de 715 a 985 px da esquerda e de 225 a 495 px do alto (de
      1080 por 1920), e o texto fica à esquerda dela, em duas linhas, de 96 a uns 690 px. O produto começa embaixo dos dois;
    - o app corta 70 px de cada lado: o texto que começava em 58 saía sem a primeira letra. As folhas do `como_ele_ve.py` escurecem essas
      tiras e clareiam a busca e o cartão do produto: nada escrito passa ali;
    - o defeito se resolve no lugar dele: a foto tapava o texto, então muda o texto de lugar, e não se tira a foto;
    - a pasta de onde sai o pacote fica em dia com a main antes de cifrar, e o `cifrar` lista as opções de cada vídeo: conferir que estão
      todas. A opção que ele não conhece não passa mais;
    - devolvido o vídeo, abrir o que **chegou no privado dele** (o `olhar` do `olhar_canais.yml`), do começo ao fim, antes de dizer que
      está pronto. O meu arquivo e o dele são dois vídeos diferentes;
    - a abertura não volta no fim: "eu gosto da animação de entrada apenas para a entrada". O vídeo acaba no produto inteiro, com a
      chamada junto dele e a seta (`"gostou?"`, `"tá aqui embaixo"`), e a música some nos últimos 0,7 s;
    - a camada com o nome "fim" é guardada, no molde, para a cena de abertura: o texto da chamada leva outro nome, e o quadro de prova
      mostra se ele apareceu;
    - ampliar três pontos do vídeo pronto (o produto, as beiras, o vão entre as peças): a 6 quadros por segundo, uma manchinha passa. Aqui
      eram os grãos de poeira da luz na frente do chinelo preto, que saíram do desenho;
    - a seta do robô fica de 98 a 342 px da esquerda e de 1037 a 1235 px do alto (de 1080 por 1920): no enquadramento de perto, a
      etiqueta e o detalhe que o texto cita ficam fora desse retângulo.
75. **A base desenhada de novo para caber os textos (25/12, 15h15).** O vídeo das 16h11 era o comercial que o servidor fez de madrugada
    com a foto de um tênis, antes da regra do canto da miniatura: o produto ficava no meio da tela, embaixo dos textos. Como a base é
    desenho nosso, refiz só ela com o enquadramento novo (uns 7 minutos, enquanto eu fazia o plano, a abertura e o som), e nada precisou
    ser espremido. **Regras**:
    - no vídeo com `comercial_` no nome, olhar antes de tudo onde o produto cai na tela: se ele passa dos 500 px do alto, desenhar a
      base de novo, em vez de encolher os textos;
    - a abertura mostra o momento que a pessoa vive com aquele produto: a tampa da caixa que sobe, o papel de seda que sai para os lados
      e o tênis atrás dele, no mesmo instante em que a música abre;
    - as trocas de cena caem no tempo da música, uma a cada compasso, e cada texto só entra na cena que mostra o que ele diz (a costura
      no detalhe da costura, o solado no detalhe do solado);
    - o texto claro com sombra serve para a parede escura, e o escuro, para a clara: escolher pelo quadro, e não pelo molde.
76. **O vídeo de antes que volta (25/12, 17h40).** Ao juntar os vídeos que o Rafael ainda não tinha postado, três dos sete tinham o que
    ele já havia pedido para mudar: o fim com a animação da abertura (a mochila e o livro) e os textos embaixo da miniatura (o chinelo).
    E, no livro refeito, a miniatura sumiu: as letras da própria capa, nos dois cantos, foram tomadas por textos da edição. **Regras**:
    - vídeo guardado que volta a ele passa antes pelo `estilo_do_rafael.md` de hoje, e não pelo do dia em que foi feito;
    - para tirar a animação do fim: sair o `fecha` do plano, a última cena seguir mais devagar e a chamada entrar ao lado da miniatura;
    - o molde de hoje recusa o plano de antes (a busca do app no alto, os lados que ele corta): descer e encolher só as linhas apontadas;
    - no produto coberto de letras (livro, caixa, cartaz), `letras_do_produto` no `opcoes.json`, e a miniatura fica no canto dela.
77. **A legenda embaixo dos ícones do app (25/12, 17h57).** O Rafael abriu o vídeo do livro no app, e o fim da legenda passava por baixo da
    foto do perfil. O molde a centrava perto do meio da tela, até x 1010 (de 1080 por 1920). Eu conferia o que o app corta dos lados, a
    barra de busca e o cartão do produto, mas não a coluna dos ícones, que vai da foto do perfil (y 1072, com o Rótulo de IA) para baixo, a
    partir de x 880. **Regras**:
    - ao lado da seta, a legenda cabe de x 360 a 858. A que não cabe numa letra boa vai em duas linhas, a de baixo no pé de sempre;
    - nada mais da edição entra na coluna: contorno, etiqueta, ícone, balão. O molde a tem como zona proibida e recusa o plano;
    - as folhas do `como_ele_ve.py` pintam a coluna de vermelho: olhar cada legenda contra ela;
    - o texto por cima da seta (acima de y 1050) não tem os ícones, e vai até a borda que o app mostra.
78. **O rosto embaixo da barra de busca, e a abertura que nasce do gesto da peça (25/12, 18h35).** O vídeo do homem de terno vinha com a
    cabeça encostada no alto, atrás da busca do app. Desci a imagem 200 px e continuei a parede para cima, repetindo a média das primeiras
    linhas com um grão leve: em parede de ripas, cortina e porta, que são verticais, a emenda não aparece. A abertura foi o próprio paletó
    fechado: a frase no forro de cetim, dentro da gola, o botão que passa pela casa e as duas abas que giram para os lados (uns 7 min para
    desenhar, porque o tecido, a sombra e a dobra saem de contas simples). **Regras**:
    - pessoa com o rosto acima de y 210 (de 1920): conferir se o alto é liso ou de linhas verticais e descer a imagem até o cabelo ficar
      embaixo da busca; o que sai embaixo fica atrás do cartão do produto;
    - procurar a abertura no gesto que a pessoa faz com o produto (abotoar, abrir o zíper, amarrar, virar a página), antes de um efeito;
    - o avesso e a sombra vendem o desenho: avesso escuro, com um fio de brilho no meio da dobra, e nunca uma cor viva e chapada;
    - em roupa clara, a faixa de luz bem fraca (0,09), porque o branco estoura;
    - gravação a 24 quadros: passar a 30 pelo movimento calculado, com o quadro mais perto onde a mão é rápida, sem fantasma.

79. **A regra nova não chegou ao caso antigo (25/12, 19h02).** Às 10h47, o Rafael pediu a miniatura em todo vídeo, e a regra entrou nas
    edições do Claude. Às 19h, um tênis dos não postados saiu do robô sem ela: o "POV: ..." do criador ocupava os dois cantos de cima, e a
    regra de outubro ainda a tirava. Agora ela desce para logo embaixo do texto dele, menor quando o produto está ali. **Regra:** quando
    ele pede uma coisa "em todo vídeo", procurar no código cada lugar que a tira, e não só o que deu o defeito do dia.
80. **O vídeo de IA editado por cima (25/12, 20h52).** O vestido branco da amostra do Flow ganhou a abertura feita do próprio pano: uma
    malha de pontos com molas, peso e vento, a frase bordada nela em dourado e, atrás, a sombra da mulher andando, tirada de outra cena do
    vídeo. O vento solta o pano, que voa com a frase, e a praia aparece. Uns 35 min com o molde novo (`linho`). Dois defeitos saíram na
    conferência: um quadro com a aproximação da cena errada em cada corte, e um rasgo na barra do vestido, do cálculo dos quadros de 24
    para 30. **Regras**:
    - o corte da câmera do plano começa uns 6 milésimos antes do corte da imagem; no mesmo instante, o 1º quadro sai com a câmera de antes;
    - com pano, cabelo ou mão rápida, nada de quadro calculado: o quadro de verdade mais perto (a repetição de um em cinco não se nota);
    - no vídeo de IA, a seta e o cartão do app sobem 60 px (de 1920), por causa do Rótulo de IA: `rotulo_de_ia` no plano, e a legenda da
      fala em até duas linhas, com a de baixo no máximo em y 1150;
    - no tecido claro, a frase dourada vai no ouro fundo, com a beirada clara do relevo; o ouro claro de sempre some nele;
    - o som do Flow quase não tem música (só um toque no fim): separar a voz e pôr a nossa da capa ao fim, no compasso dos cortes (o
      tempo dela mudado em até 10%), com o ambiente da cena, como o mar, bem baixo;
    - a parte da música que ainda está no começo dela sobe uns 5 dB na capa e na frase (`antes_db`), ou os primeiros 3 s ficam baixos.
81. **A abertura aprovada virou do robô (26/12, 1h45).** O Rafael quis postar o vestido do tecido ao vento, e a abertura entrou nas que o
    robô usa sozinho nas roupas leves (`desenho_do_tecido.py`). Na 1ª prova, a folha de quadros parecia perfeita; no tamanho real, a
    beirada das letras saía serrilhada, e os fios do pano sumiam de uma vez quando ele se soltava. **Regras**:
    - além da folha, ver um pedaço de cada texto no tamanho real (um corte de 900x400, sem reduzir): serrilhado e borrão somem na folha;
    - o `cv2.remap` só anda de 1/32 em 1/32 de casa: com uma malha de poucos pontos, aumentá-la antes pelo `cv2.resize`;
    - o borrado do que voa sai de um desenho só, puxado no rumo em que cada ponto anda; a média de 5 desenhos deixava degraus na beirada;
    - o que muda de um jeito de desenhar para outro (o pano preso e o solto) passa aos poucos, com um quadro de cada lado comparado;
    - o movimento caro de calcular se faz uma vez e vai pronto num arquivo; o servidor só desenha.
82. **Vi o vídeo inteiro, mas sem o app por cima (26/12, 8h).** Dos dez vídeos do robô que conferi de madrugada, dois narrados foram ao Rafael
    com a 2ª linha da legenda embaixo do cartão do produto: as folhas mostravam o vídeo limpo, e eu olhei só ele. No vestido refeito, a
    seta subiu com o cartão, a legenda ficou, e "ELEGÂNCIA?" encostou na plaquinha. **Regras**:
    - conferir sempre com o que o app tapa desenhado (`edicao_video.o_que_o_app_tapa`): o cartão a 68% da altura, ou a 65% com o Rótulo de
      IA, que vai em todo vídeo narrado ou feito por IA;
    - o que divide o mesmo pedaço da tela (a seta, a legenda, a moldura) sobe e desce junto: mudou um, procurar os outros;
    - procurar na palavra mais comprida e na que tem "g", "ç" ou acento: é nela que o encosto aparece primeiro;
    - achado um defeito, voltar aos que já foram antes dele: o mesmo erro costuma estar em mais de um.
83. **A onda na areia (26/12, 10h).** O vídeo do chinelo na praia abre com a frase escrita na areia molhada; a 2ª onda cobre a tela, leva a
    frase e, ao recuar, mostra o par por baixo da água. A abertura entrou nas do robô (`desenho_da_onda.py`). **Regras**:
    - produto que se vê de cima (chinelo, toalha, canga): a câmera de cima, o par recortado com uns 60% da largura, embaixo dos textos, e a
      aproximação girando a cena uns 75°, para o alto continuar livre;
    - areia com grãos de um tamanho só e uma ondulação bem larga por baixo; ruído de vários tamanhos somados vira reboco;
    - a água convence por três coisas: a cor que muda com a fundura (clara na beirada, azul atrás), a espuma em renda, cheia na frente e
      rala atrás, e a sombra da beirada no chão; e o chão que ela molhou fica mais escuro;
    - o que nunca para na tela, como a água, pode ser desenhado em 720x1280 e aumentado; a areia, a frase e o produto ficam no tamanho do
      vídeo. A cena passou de 29 s para 7 s, sem diferença no tamanho real.

84. **A frase do começo puxa a história inteira (26/12, 11h30).** A cortina refeita saiu com "O quarto fica bem escuro" em cima de uma sala
    de jantar acesa: a frase que escolhi ("A luz da rua não me acorda mais") levou a IA para o quarto. Na 2ª, "Parece suíte de hotel" e
    "Quarto de hotel moderno", ainda sem quarto na imagem. Na 3ª, com "a cortina que veste a sala", as linhas seguiram a sala. **Regras:**
    - a frase do começo diz o que a imagem mostra, também o lugar: os textos curtos vêm todos dela;
    - antes de mandar refazer, perguntar que história essa frase começa;
    - o servidor agora compara o cômodo que o texto diz com o que a IA vê, como faz com a cor (`_outro_comodo`).

85. **A viseira do capacete (26/12, 11h).** O vídeo de um capacete, feito com a foto do anúncio, abre por dentro da viseira escura, com a
    estrada da noite, e ela sobe para o produto na luz. A mesma abertura foi para o robô (`desenho_da_viseira.py`). **O que aprendi:**
    - um plano por ideia, em pergunta e resposta ("Sol na cara? abaixa a escura", "Caiu a noite? troca pela clara"), com a luz da cena
      mudando do dia para a noite no plano da noite: a imagem conta o que o texto diz;
    - o anel dourado na peça de que o texto fala, dentro do que o app mostra (até x 990 de 1080);
    - a peça que importa fica longe da seta: o produto foi para a direita porque a viseira clara está embaixo, à esquerda;
    - a frase fica acima do ponto de onde as luzes vêm: em cima dele, elas passam por dentro das letras;
    - a cor de 0 a 255 multiplicada de novo por 255 vira quadrado branco: as luzes se somam em 0 a 1.

86. **A lousa de escola (26/12, 12h).** A frase escrita a giz e o apagador que passa três vezes, para a Volta às Aulas
    (`desenho_da_lousa.py`). **O que aprendi:**
    - o giz é a mesma letra de sempre, com o grão da lousa: onde a lousa é áspera, ele falha; falha demais vira pedra, e a frase some;
    - escrever é uma linha de cada vez, da esquerda para a direita, com o tempo pelo tamanho de cada uma;
    - o que revela passa primeiro no alto, depois no meio, onde está o produto, e por último embaixo: o olho segue a mão;
    - os desenhos em volta ficam fora da seta, dos ícones e do cartão, e mais fracos que a frase.

87. **A porta de casa e o pé de chinelo que some (26/12, 13h).** A porta de entrada, com a frase nela, que se abre para o que é da casa
    (`desenho_da_porta.py`), e um vídeo de humor feito só com a foto do produto. **O que aprendi:**
    - porta, tampa e capa: girar um plano de verdade, com a câmera andando para a frente; a folha sai da tela sozinha, sem truque no fim;
    - o que faz parecer real é a luz: a ponta da folha acesa, a claridade que vaza pela fresta e a casa que chega clara e assenta;
    - a claridade nunca apaga o produto branco: clarear pelo que falta para o branco (`desenho_dos_estilos.mais_claro`), e não multiplicar,
      que o chinelo ficava uma mancha sem desenho por 0,3 s (na viseira, nos fogos e na luz também); conferir toda abertura com um branco;
    - a peça que se mexe antes (a maçaneta, 0,3 s) avisa o olho do que vem, e o som dela também;
    - o humor sem ator: o próprio produto faz a graça (um pé puxado duas vezes some) e a figurinha entra no lugar que ele deixou vazio;
    - com dois produtos iguais na cena, fazer um quadro com os dois e um com cada um: o recorte e a sombra do que se mexe saem daí;
    - o texto escuro no alto pede o chão claro: subir a luz do céu da cena clareia a sombra da janela sem lavar o produto.

88. **O vídeo que o criador fez por IA troca detalhes do produto (26/12, 16h).** A Shopee pune em um minuto. O tênis de 26/12: a pessoa calça o
    par, segura um terceiro na mão, e a caixa do lado tem mais um par; na língua, o nome no lugar do desenho da marca; na etiqueta do
    lado, uma palavra só no lugar de duas. A conferência viu, eu disse que era o mesmo, e a conta ficou 7 dias sem postar.
    - sinais de vídeo de IA: mais peças do que mãos e pés, objeto que muda entre um corte e outro, letra que troca ou embaralha, pele e
      quarto lisos demais, a mão que atravessa o produto;
    - nele, conferir de perto a marca, as letras, a etiqueta, a costura e a quantidade de peças: um detalhe trocado já é outro produto
      para a Shopee, mesmo com a cor e a forma iguais;
    - a dúvida da conferência por causa de letra, marca ou símbolo vale sempre: o "e_o_mesmo" é só para o engano claro (a luz, o ângulo,
      a variação de cor que está no anúncio), e os quadros comparados com a foto desempatam;
    - nunca dizer ao Rafael que a punição é falso positivo antes de olhar os quadros ao lado da foto do anúncio.

89. **A frase do começo em duas falas (26/12, 17h).** Dos anúncios que ficam meses no ar, mostrados na aula 78 do curso 26: "EU: não tenho
    um tênis branco que combina com tudo / SHOPEE:", e o tênis aparece. Na abertura, a frase sozinha é a pergunta, e a imagem que se
    revela, a resposta. O robô já faz (`cena_da_frase.em_duas_falas`), e serve nas edições do Claude:
    - a 1ª fala é a queixa ou a falta de quem ainda não tem o produto, com um pouco de graça, sem dizer o nome da solução;
    - "A Shopee:" entra sozinha, embaixo, uns 0,6 s antes de a imagem se revelar, na mesma letra branca do "Eu:"; o dourado fica na parte
      forte da queixa;
    - o "Eu:" vai na mesma linha do começo da frase: miúdo em cima, como o "Achei na Shopee", ninguém o lê;
    - o 1º quadro do vídeo tem de mostrar o produto inteiro, porque ele é a resposta: com uma mão ou uma sala vazia, a piada não fecha.

90. **As nuvens do amanhecer (27/12, 0h).** Para o que é macio ou de dormir: a frase dourada no céu do amanhecer, a câmera entra na nuvem, a
    tela fica branca, e o vídeo aparece quando a névoa se abre. Foi para o robô (`desenho_das_nuvens.py`). **O que aprendi:**
    - nuvem feita só de manchas parece pedra: o que a faz macia é o vinco redondo entre um gomo e outro e a luz de um lado só, dourada no
      alto e lilás embaixo, com o pé sumindo na névoa;
    - a nuvem é macia: desenhada na metade do tamanho e aumentada, ninguém vê a diferença, e a cena sai umas 6 vezes mais rápida. O que
      tem letra, o céu com a frase e o vídeo, fica no tamanho inteiro;
    - a tela branca dura 0,15 s: mais que isso parece defeito;
    - o vídeo aparece primeiro no meio, onde o produto está, e as beiradas da névoa somem por último;
    - o alto de cada banco precisa de folga em cima: sem ela, a nuvem saía cortada reta.

91. **O mostrador do relógio, e o vídeo comprido sem fala (27/12, 0h50).** O vídeo tinha 46 s de mão mexendo no produto, e a versão do robô,
    inteira, ficou parada e sem texto no fim. A minha ficou com 23 s: a frase dourada num mostrador, o ponteiro de luz corre e revela o vídeo, e
    cada cena ganha um texto só dela. **O que aprendi:**
    - o que segura a pessoa no vídeo sem fala é a troca de cena: uma por assunto, de 2 a 3,5 s, cada uma com o seu texto. Duas cenas seguidas do
      mesmo menu cansam, e uma basta;
    - o bruto comprido não cabe na memória do desenho: antes, separar só os pedaços usados;
    - no pedaço separado, um quadro do bruto para cada quadro do vídeo, sem inventar quadro no meio: na velocidade quebrada, o dedo saía rasgado;
    - o zoom também empurra a imagem: com o ponto fixo mais alto, o produto desce e sai de baixo do texto;
    - o número que conta na tela (passos, minutos) anda no mesmo tempo da imagem que o mostra;
    - quando o bruto acaba com a câmera balançando, o fim vai num quadro parado, com a câmera chegando devagar e um brilho passando por ele;
    - um desenho de cada vez: dois ao mesmo tempo fazem a prova estourar o tempo.

92. **A folhinha da semana, e as três cores que saem de uma foto só (27/12, 3h).** O produto sem vídeo, com as três cores empilhadas na foto do
    anúncio. A abertura: na parede, embaixo da frase dourada, o calendário de arrancar; os dias da semana saem um a um, o sábado fica, e a folha
    dele se levanta: atrás está o vídeo. Serve ao que é da folga (chinelo, bermuda, cooler, rede, churrasco). Depois, o deck de madeira no sol,
    com a sombra da palmeira andando por cima do chão e do produto. **O que aprendi:**
    - a foto com as cores empilhadas dá uma camada para cada cor: a da frente está inteira, e as de trás saem **de trás dela**, na batida ("Nessa
      cor, nessa... e nessa!"). Nesse caminho, o pedaço que falta delas nunca aparece;
    - o recorte tira a parte do produto que é da cor do fundo (a lingueta cinza clara): olhar o recorte em cima de uma cor forte antes de usar, e
      devolver o pedaço à mão, com a cor da própria foto;
    - o papel que voa precisa de 9 passos bem juntos no borrão: com 3, apareciam três folhas fantasmas;
    - na abertura em que o vídeo aparece dentro de uma janela, ele cobre a janela inteira o tempo todo; menor que ela, a beira do quadro estica;
    - o alto livre para o texto e a miniatura limita o zoom: de perto, o produto cabe do pé do texto até o cartão do app, e quem mostra o resto é
      a câmera andando de lado;
    - a caixa do produto é medida antes de desenhar, contra o que o app mostra (x de 70 a 1010; com o Rótulo de IA, o cartão do produto entra em
      y 1245; a seta, x até 345 e y de 975 a 1180). Na 1ª versão, a ponta do chinelo saía da tela, e o cartão tapava a sola do da frente: os três
      foram para 86% do tamanho, e os de trás, um pouco mais para a esquerda que na foto.

93. **A letra em cima do produto, e a piada lida ao pé da letra (27/12, 11h45).** Assistindo inteiros aos exemplos do vídeo encurtado que o
    servidor edita sozinho. **O que aprendi:**
    - "O visor é nítido" em cima do visor esconde o que a frase mostra. Antes de desenhar, olhar onde o produto fica **o vídeo todo**: no meio,
      com o alto livre, os textos vão ao lado da miniatura, um pouco menores. O servidor mede isso pelo desenho de cada lugar (a parede lisa dá
      uns 2, e o produto de perto, de 5 para cima), depois de a IA dizer que o alto está livre;
    - a conferência que olha cada frase com a imagem não entende piada: "Levei a casa inteira pra aula" virou "Estojo solto". Quando ela recusa
      quase tudo, o defeito é dela, e não da historinha. O que ela pega bem é a cor, o cômodo e a parte do produto;
    - "Garanta o seu..." pede o produto, nunca uma função dele ("toque inteligente");
    - no vídeo encurtado, cada corte precisa do seu texto: 4 s só com a imagem, no meio de um vídeo de 17 s, parece esquecimento.

94. **A resposta que chega tarde não serve, e o texto que narra a mão não vende (27/12, 12h40).** No relógio e na mochila inteiros, a 1ª
    resposta da IA dizia que o alto da tela estava ocupado, a conferência nos quadros dizia que estava livre, e o texto foi para cima do
    produto porque o lugar já tinha sido escolhido quando ela chegou. E, das duas historinhas da mochila, ganhou "Encaixou o estojo",
    "Fechou o zíper", "Abriu tudo", por uma linha a mais. **Regra:** a conferência entra antes da decisão que ela confere, e a história
    se escolhe pelo que ela conta, nunca só pela conta de linhas. Texto que diz o que o olho já viu é o mesmo que nenhum.

95. **O corte se ouve antes de se ver (27/12, 17h).** Os três vídeos compridos encurtados tinham os cortes na batida e a música deles por
    baixo, e o Rafael ficou com os inteiros: "o áudio fica notável q teve corte, tipo música q foi cortada". A música que acaba no meio de
    uma frase denuncia o corte, mesmo com a imagem certa. Medido depois, trecho por trecho contra a música inteira, havia um 2º corte: no
    relógio, ela recomeçava do zero quando o vídeo entrava, 80 ms fora da batida, porque a abertura só conhecia os 17 s do curto. **Regra:**
    no vídeo montado com pedaços, a música é uma só, da capa ao fim: a abertura toca o que vem logo antes do pedaço do corpo na música
    inteira, e o fim dela é o fim de verdade ou some aos poucos, em 2,5 s. Antes de mandar, conferir de que segundo da música vem cada
    trecho do pronto (a diferença tem de ser uma só do começo ao fim) e os 3 últimos segundos, de 0,25 em 0,25 s: a queda seca é o corte.

96. **O texto apagado se vê andando, não parado (27/12, 18h33).** O título de um criador saiu das fotos conferidas uma a uma, mas o Rafael
    viu na hora: "ainda ficou bem marcado". Preencher letra por letra deixa um borrão com a forma delas, que não treme como o resto da
    imagem, e uma mancha onde uma beirada passa por trás de um emoji. A linha reta de uma beirada à outra do buraco, no rumo em que os dois
    lados mais se parecem, resolveu os objetos retos, e nenhum jeito resolveu a mão e o tubo andando. **Regra:** conferir o apagado no
    tamanho real, com o vídeo andando, nos momentos de mais movimento; onde sobra marca, não apagar: cobrir com um vidro escuro nosso, no
    lugar e do tamanho do título, com os nossos textos dentro dele.

97. **A foto que o criador colou no canto sai da tela, sem apagar nada (27/12, 19h20).** O criador tinha posto a foto do anúncio no canto de
    cima. No robô, ela empurrou a nossa miniatura e a chamada para baixo, a chamada tampou a legenda, e o zoom cortou a foto dele. Na minha
    1ª versão, a imagem subiu até a foto sair da tela, e o pé que faltou foi preenchido com a cor da última linha, borrada e escurecendo. O
    Rafael recusou: "Essa foi a melhor saída? Essa parte de baixo embaçada ficou muito ruim" (20h49). Refeita, a imagem foi aproximada até
    o que fica embaixo da foto encher a tela, e nada precisou ser completado. **Regra:** coisa do criador numa faixa de cima (até uns 25% da
    altura) em que o produto não está: cortar essa faixa e aproximar a imagem (1.920 dividido pelas linhas que sobram), escolhendo de que
    lado cortar em cada cena. Nunca completar a tela com faixa borrada, escura ou espelhada. Na cena em que o produto tem de aparecer de
    ponta a ponta (a medida dele), só o chão pode ser esticado, aos poucos, a partir da base do produto, e nunca o próprio produto. O que foi
    desenhado por cima (o círculo, a linha da medida) muda de lugar junto com a imagem: conferir cada um nos quadros. A fala vem antes da
    imagem: com a voz por cima, as cenas podem mudar de ordem para mostrar o que ela diz (o encaixe do cano em "estrutura reforçada", a
    piscina de ponta a ponta em "3 metros"), e a cena em que a IA errou a mão da pessoa fica de fora.

98. **A solução que resolve um defeito não pode criar outro que se vê mais (27/12, 20h49).** A faixa do pé parecia escondida pelo cartão do
    produto e pela legenda do app, e eu a deixei por isso. No Telegram, no salvo na galeria e embaixo do cartão, ela aparece o vídeo inteiro.
    **Regra:** olhar o pronto também sem o desenho do app por cima, de longe, como quem abre no celular: se o olho vai para a emenda, ela não
    serve, mesmo que o app a cubra. Antes de escolher, comparar pelo menos três saídas lado a lado, na mesma cena.

99. **A nitidez se confere de perto antes de mandar (27/12, 21h15).** O vídeo aproximado da lição 97 foi com a imagem mole, e o Rafael
    perguntou se compensava usar. A origem era fraca (720p, muito comprimida), a aproximação aumentou o defeito, e o arquivo final ainda
    saía comprimido demais. Refeito o contorno com a rede livre da nitidez, ficou bom. **Regra:** ao abrir o pacote, medir o bruto
    (`python3 nitidez_do_video.py medir BRUTO`): com 3,5 px ou mais, refazer (`python3 nitidez_do_video.py BRUTO SAIDA.mp4`, de 3 a 5 min no
    ambiente do Claude) enquanto o plano é escrito, e editar em cima do refeito. Não aproximar um vídeo fraco sem isso. O que se aprendeu da
    rede: ela só afia a beirada que chega fina, então o quadro entra nela tanto menor quanto mais borrado é (a 60% do tamanho quase não
    mudou, a 36% ficou definido); na água, na trama do tecido e na letra miúda ela alisa ou risca, e ali fica o original. Comparar recortes
    no tamanho real, o de antes ao lado do novo, em pelo menos três cenas, e o vídeo andando, por causa do tremor. Quando um quadro é refeito
    e os vizinhos não, a imagem pulsa: medir a força do desenho fino de quadro em quadro, e o quadro refeito leva o mesmo que os vizinhos
    onde o movimento é rápido (28/12, 3h36: a pulsação caiu de 13% para 8%, a mesma de antes).

100. **O reconhecimento de voz esconde a palavra cortada (27/12, 22h).** O vídeo de origem parava em "é perfeita pra famí", a transcrição
    escreveu "família", e a legenda saiu inteira por cima de uma palavra pela metade. O Rafael ouviu na hora. **Regra:** a transcrição não
    prova que a fala está inteira. Medir os últimos 0,2 s do som do bruto: a palavra dita até o fim some aos poucos, e a cortada fica alta
    até o último instante; a palavra que acaba depois do fim do arquivo ou vem com pouca certeza também é sinal. Cortada, a frase sai da voz
    e da legenda, na pausa de antes dela (com 50 ms sumindo), a música abre ali, e o que ela dizia vai escrito na tela, ao lado da
    miniatura. O texto novo pede a conferência de sempre: longe do produto e das outras letras.

23. **Os quadros de prova pela API do Node não abriam o navegador.** O `stills.mjs` não lê o `remotion.config.ts`: sem o
    caminho do navegador, ele tenta baixar o Chrome (sem rede para isso), e, com o caminho, as letras do Google não
    carregaram em 30 s. A linha de comando (`npx remotion still` e `render`, com `--timeout=120000`) funciona com o
    proxy. **Regra:** quadros de prova pela linha de comando ou tirados do render inteiro.

101. **Vídeo cheio de defeitos não se conserta: pula (27/12, 22h36).** O da piscina voltou quatro vezes. A foto do criador saiu, a faixa ficou
    feia; a faixa saiu, a imagem ficou mole; a imagem ficou nítida, a última palavra estava cortada. O Rafael concluiu que não usaria esse
    vídeo, e tinha razão: eram três defeitos da origem, e as horas de conserto dariam uns três vídeos novos. **Regra:** ao abrir o bruto,
    antes de escrever o plano, contar os defeitos que já vêm nele (a nitidez, da lição 99; o fim da fala, da lição 100; foto, título ou marca
    de outra pessoa por cima). Um só, consertar. Dois ou mais, devolver com o porquê no `avisos.json` e pedir outro, a não ser que o Rafael
    tenha escolhido aquele vídeo.
102. **A caixinha no lugar do título do criador (P480, 28/12).** O título parado some atrás de uma caixinha escura, que fica do começo ao fim
    com as nossas frases e a miniatura. O que ela ensinou:
    - vazia, ela parece defeito: cada frase sai com a cena dela, e o vão até a seguinte leva a vantagem ou o nome do produto, que servem
      em qualquer cena. A frase que ficava até a seguinte dizia "os três" com um só na mão;
    - o texto vai no meio do lugar livre, e não encostado na borda;
    - conferir o vídeo nos três estilos, e não só no que mudou: o conserto da edição Normal pôs os textos dela em cima dos da Zoeira, e só
      apareceu porque a Zoeira foi vista de novo, inteira;
    - aumentar a imagem até o título sair foi comparado antes: cortava o produto dos lados, e as frases caíam em cima dele.
103. **O pé da letra dourada (28/12).** Na frase do começo dos vídeos do Claude, o "j", o "p", o "g" e o "ç" saíam com o pé cortado reto: o
    dourado (um degradê com `background-clip: text`) só pinta dentro da caixa da linha, e o pé passa dela. Dois vídeos do estoque já
    prontos tinham isso ("pediu folga", "parece uma nuvem") e foram refeitos. Conserto no molde: a caixa com `padding-bottom` de 0,24 em e a
    margem negativa igual. **Regra:** a frase do começo é vista no tamanho real, com o pé das letras, e não só na folha de quadros. A do
    robô, desenhada letra por letra, não tem esse defeito.
104. **O kit de teclado, e a abertura digitada (28/12).** Um campeão sem vídeo nos grupos, feito da foto do anúncio: a frase digitada no
    escuro, com cada letra na tecla dela, e o Enter que acende tudo. O que ele ensinou:
    - o mesmo produto com a luz apagada e com ela acesa rende duas cenas diferentes, e as duas são verdade: o LED e as cores estão na foto;
    - a mesa do cenário tem de sobrar nos quatro lados na câmera mais aberta: ela acabava 100 px antes do pé da tela, e o que faltava saía
      riscado. Conferir as beiras no plano mais aberto, sem o desenho do app por cima;
    - para mostrar só as letras já digitadas, desenhar o pedaço da frase até ali: cortando por coluna, a ponta da letra inclinada seguinte
      aparecia antes da hora;
    - o som que acompanha uma frase de tamanho variável é contado do fim para trás, e o que sobra no começo dele sai. No ffmpeg, depois de
      cortar e adiar o som, contar os tempos de novo (`asetpts=N/SR/TB`): sem isso, o silêncio da frente some, e tudo toca antes da hora.
105. **O kit em peças separadas, e a lista que se risca (28/12).** A foto do anúncio trazia quatro peças soltas num fundo branco (tênis,
    boné, óculos e relógio). Não havia cena para mostrar um kit assim, e saiu uma: a folha de um caderno com a lista escrita à mão, cada
    peça que cai nela na batida da música, e um lápis vermelho que marca o item uma batida depois. O que ele ensinou:
    - a história se entende sem som e sem ler tudo: a lista promete, cada queda cumpre um pedaço, e "um kit só!" fecha a conta;
    - a peça que espera não some atrás da que cai: as quedas ficam mais altas, e a de baixo continua à vista;
    - o que é escrito na cena também foge da miniatura e da seta: "um kit" acabava a 8 px da miniatura, e a plaquinha cobria o calcanhar
      do tênis. Conferir com o que o robô põe por cima, e não só na cena limpa;
    - recortar cada peça da foto pede olho em três lugares: a sombra do chão embaixo do sapato, o vão da alça que fica branco, e a haste
      fina que o recorte come;
    - a abertura saiu da própria cena: o caderno fechado, com a frase na capa, que vira e mostra a folha. A do robô é a mesma, com o vídeo
      no lugar da folha.
106. **O móvel que chega coberto, e a piada contada pela sombra (28/12).** O vídeo de um kit de duas cadeiras, com uma foto só do anúncio:
    um lençol claro cobre a tela com a frase ("a cadeira nova chegou e já tem dono"), e, atrás dele, a sombra da cadeira com duas orelhas
    já conta quem é o dono. Puxado para cima, ele mostra o gato sentado. O que ele ensinou:
    - a sombra prepara a piada antes de a imagem chegar: vale para tudo o que se descobre (o móvel, a caixa, a cortina). Ela precisa ser lida
      de longe: o gato vai 16% maior na sombra, para as orelhas passarem do encosto, e com menos borrado do que uma pessoa andando;
    - o pano que sai depressa pede mais cópias no borrado (27, e não 9): com poucas, a barra dele vira uma escadinha;
    - a mesma figurinha duas vezes no mesmo quadro parece erro de cópia. "Aí ele chamou visita" só ficou engraçado com a segunda de outra
      cor: o gato cinza virou laranja, com o pelo pintado e o branco da barriga, dos olhos e da borda como eram;
    - o bicho sentado pede três camadas: o encosto e o assento atrás dele, e o pé e o braço da frente por cima. Sem isso, ele flutua;
    - o detalhe do produto (o linho claro, o caramelo de trás, o braço forrado) vai em cenas curtas, uma por batida, e sem o bicho: a piada
      segura quem vê, e o detalhe vende.
107. **A estrelinha de quatro pontas no canto de baixo é a marca da IA do Google (28/12).** Meio transparente, no canto da direita, parada o
    vídeo todo: o vídeo é de IA, mesmo que pareça filmado e que a resposta da IA diga que não. No meu vídeo: o Rótulo de IA ligado, os
    textos acima da altura que o cartão do app ganha com ele, e cada detalhe do produto conferido com a foto do anúncio. Ela não se apaga,
    nem com corte: tirar a marca é esconder que o vídeo é de IA. O robô já a acha sozinho (`estrela_da_ia.py`).
108. **As cinco amostras que o robô editou sozinho em 28/12, vistas inteiras.** Vale também para os meus:
    - o texto que a cena pede e que cairia junto da chamada vermelha espera ela sair, se a imagem dele ainda está ali. Sumir com ele deixa
      o fim do vídeo mudo, justamente onde a pessoa decide;
    - mais de 4 segundos sem nada para ler é um buraco no vídeo sem fala. Sem uma frase da cena, entra a vantagem ou o nome do produto;
    - "kit", "conjunto" e "combo" só com o anúncio dizendo. O vídeo mostra duas caixinhas na mão, mas quem compra recebe uma;
    - a legenda não separa o "de" do nome dele: "ESSE CONJUNTO DE TAÇAS", e não "DE TAÇAS" abrindo a linha seguinte;
    - o título do criador pode ser branco numa parede clara. Olhar o alto do bruto ampliado antes de dizer que ele não tem título;
    - o produto de festa que passou não se edita: potes de Natal em 28/12 não vendem a ninguém.
    - o texto diz o que a pessoa ganha ou sente, e não o que a mão faz: "O marrom serve para tudo", e não "Mostro o gloss marrom claro". Quem vê
      já está vendo a mão.
109. **A abertura também nasce do jeito da frase, e não só do produto (28/12).** "Achei na Shopee" é uma busca; "Eu: ..." e "A Shopee:" já são
    uma conversa. Desenhar isso, e não um efeito qualquer, faz a pessoa entender em meio segundo e esperar o que vem:
    - os três pontinhos valem mais que a resposta escrita: todo mundo conhece e espera por eles, e a resposta é o próprio produto;
    - o nome de quem fala sai da frase e vira o nome do balão: menos letra para ler, e a frase fica maior;
    - o balão é mais estreito que a tela: a frase é dividida de novo nele, senão a letra encolhe;
    - o vídeo pronto, com a seta por cima, mostrou o que a cena sozinha não mostrava: o balão da resposta encostava nela. Subir a conversa
      resolveu;
    - nada com a cara de um aplicativo de verdade: balão, risquinho e pontinhos nossos, na cor do produto.
110. **O espelho de camarim, a abertura do que é de beleza (28/12).** As lâmpadas acendem de baixo para cima, a imagem aparece no vidro, e a
    câmera entra nele. O que ela ensinou:
    - a luz que só multiplica a cor da moldura a deixa neon: a cor clareia pouco, e a luz quente soma por cima dela;
    - o espelho cresce um pouco mais que o tamanho da tela, porque os cantos redondos do vidro também precisam sair dela;
    - as lâmpadas são contadas da revelação para trás, e não do começo: a frase comprida só atrasa a primeira, e cada estalinho continua na
      hora da luz dele;
    - o vidro é mais estreito que a tela: a frase é escrita na largura dele, com folga para a moldura;
    - a frase da prova passa pelas mesmas regras das de verdade: "A boca hidratada o dia inteiro" promete duração, e o robô a tirou.
111. **A nossa música começa cheia e respira nas pausas (28/12).** A aula de som do curso de edição: a música baixa sob a fala e sobe onde a
    voz para. O que a medida mostrou no robô:
    - as nossas músicas têm uma introdução de 2 a 19 dB mais baixa: o vídeo começa depois dela, e a abertura toca o trecho logo antes, já cheio;
    - num volume só por baixo da voz, os 2 segundos entre uma frase e outra soam como silêncio: o fundo sobe 6 dB na pausa de 0,8 s ou mais,
      com 0,3 s para subir e 0,3 s para baixar, os dois dentro dela;
    - a pausa se mede no arquivo só da voz, e não nas palavras que o reconhecimento de voz ouviu: a que ele perde não pode ganhar a música alta;
    - a música quase muda passa por silêncio nas contas seguintes, e outra entra por cima. Quem pôs a música diz que ela está lá.
112. **O meme é o comentário do editor (31/12, o curso de memes).** Ele responde ao que o vídeo acabou de dizer ou de mostrar, e nunca entra
    solto para "ficar engraçado". Antes de pôr um, escrever numa palavra o que ele faz ali:
    - reação (o susto, o alívio), associação (parece com), contraponto (o contrário do que foi dito), passagem de um assunto ao outro ou
      cobertura de um corte. Sem nenhuma delas, ele fica de fora;
    - entra logo depois do gatilho, dura de 0,8 a 1,5 s, e a imagem volta ao produto. Quando taparia o produto, vai só o som dele;
    - um por ideia, com espaço entre um e outro: dois seguidos viram bagunça, e a pessoa esquece o que está à venda;
    - a música baixa quando o som do meme entra e volta depois dele;
    - o mesmo personagem voltando mais adiante no vídeo vira uma piada só dele, e quem assiste espera por ela;
    - guardar cada figurinha com o "quando" dela (o susto, a dúvida, o "quero já"), e procurar as que faltam pela situação.
113. **O cartão, o título e a voz falam a mesma língua (31/12).** Quem viu o vídeo procura no cartão o nome que ouviu e leu:
    - o anúncio às vezes chama o produto de dois jeitos ("Primer" e "Spray fixador"): vale o do título, que já foi conferido com a imagem;
    - a cena que abre a voz é do dia de quem compra (a criança em casa sem ter o que fazer), e não a brincadeira de dentro do brinquedo.
114. **O que o criador escreveu no pé da tela também conta (31/12).** Um vídeo de malas trazia "Feito por IA" embaixo, o tempo todo, e o
    robô e a IA que olha o vídeo não viram. Ao abrir um bruto:
    - ler todo texto dele, também o pequeno e o do pé da tela, antes de editar: ele diz se o vídeo é de IA, de quem é e o que não pode ser
      tapado;
    - o vídeo que se diz feito por IA vai com o Rótulo de IA e tem cada detalhe do produto comparado com a foto do anúncio;
    - a frase da abertura diz uma coisa, e a primeira fala, outra: quando as duas são iguais, a tela repete a mesma frase em 2 segundos.
115. **O fim do vídeo e a piada que se lê (01/01/2027).** Três defeitos vistos ao refazer os nove vídeos do estoque:
    - o último texto sumia 0,4 s antes do fim, e o vídeo acabava vazio: ele dura até o último quadro, com a conta feita pelo tamanho do vídeo,
      nunca com um número fixo;
    - a piada que só existia no som (o despertador que toca) não dizia nada a quem vê sem som: o que o som conta aparece escrito junto;
    - a primeira letra deitada que tem rabo, como o "j", sai da margem e some na beirada do app: a linha que começa com ela entra um pouco
      mais para dentro.
116. **O que entra por cima do produto (01/01/2027).** No vídeo do climatizador, feito com a foto do anúncio:
    - um bicho recortado por cima do produto ganhou uma linha clara em volta, só onde ele passava do contorno do produto: a cor da beirada vinha
      misturada com o branco da foto. Fora do produto, a cor é só a do que entra, sem o branco, e a beirada é olhada em tamanho real antes do fim;
    - três fitas presas numa diagonal subiam juntas com o vento e viravam uma linha só por três quadros: cada uma começa um pouco depois da outra;
    - o que a foto não mostra, a cena mostra: a fita que voa é o vento, a água que sobe é o tanque, e o produto de rodinha sai de um cômodo e
      para no outro.
117. **A abertura tem de ter a ver com o vídeo, e cada vídeo é analisado antes de ir (01/01/2027).** A papete abriu com um paletó e depois com
    um cadarço, só porque a frase falava de amarrar, e ele não viu o que aquilo tinha a ver com um chinelo:
    - antes de escolher, perguntar o que a abertura tem a ver com este produto, com o lugar onde ele é usado ou com o que a frase diz, vista
      sem ler nada. Quando nenhuma das prontas tem, criar outra, sem limite de quantas: ela nasce no código do robô, e o vídeo do Claude usa a
      mesma (o `do_robo` do molde);
    - o desenho do produto é refeito na cor e no feitio de cada um (a tira em V ou a faixa larga), nunca com a marca. O modelo que o desenho não
      mostra fica com outra abertura;
    - a prova sai com os desenhos do app por cima (a busca, os ícones, o cartão) antes do vídeo inteiro: a busca tapava a tira do chinelo;
    - atrás da frase, o fundo fica calmo e um pouco mais escuro: os fios de luz da água passavam por cima das letras;
    - o som da abertura é medido à parte do resto: a música dela saía 7 LU mais alta, e a média do vídeo inteiro escondia;
    - a ficha de seis perguntas é respondida com o vídeo pronto na frente, e o pacote não fecha sem ela.
118. **A abertura é ouvida no alto-falante do celular (01/01/2027).** A música abafada da capa e da frase é só grave, e o alto-falante de um celular
    quase não toca abaixo de uns 400 Hz. Cinco dos 13 vídeos do estoque começavam quase mudos nele, com o volume inteiro dizendo que estava tudo certo:
    - medir a abertura duas vezes, no som inteiro (no máximo 3 LU acima do resto) e só no que o celular toca (de 6 LU abaixo a 2 acima);
    - a abertura que cai no comecinho da música, antes de ela encher, começa compassos inteiros mais adiante; a que já está na parte cheia
      só sobe de volume;
    - refeito só o som, a imagem é comparada com a de antes: num deles, a miniatura tinha entrado meio segundo depois.
119. **O painel de vidro em cima de um vídeo do produto (01/01/2027).** O primeiro foi num carregador de carro, com a voz de quem gravou:
    - ele diz o que a voz não diz (a carga, a luz), com fatos que estão no nome do anúncio; repetir a fala deixa a tela com a mesma coisa duas vezes;
    - ele entra quando a imagem deixa aquele canto livre: no começo, tapava a ponta do cabo que a voz estava mostrando;
    - os sons dele ficam uns 9 dB abaixo da voz, e o som do próprio vídeo segue por baixo, sem corte;
    - os últimos 3 quadros da origem já eram a mistura com a cena seguinte: o fim da origem é olhado quadro a quadro.

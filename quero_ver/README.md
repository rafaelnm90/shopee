# Quero Ver

A lista de filmes e séries que o Rafael quer assistir, com o streaming de cada um, os catálogos para achar mais e um
sorteio para quando ele não sabe o que ver. É um projeto à parte dos robôs da Shopee: nada daqui usa nada de lá.

O mesmo código (`publico/`) abre de dois jeitos:

| | Instalado no celular | Dentro do Claude |
|---|---|---|
| Onde fica | num Worker da Cloudflare, aberto pelo Chrome e instalado na tela inicial | um artifact privado |
| De onde vêm os dados | TMDB, com trailer e o onde assistir do JustWatch | o Claude pesquisa na internet, só quando se pede |
| As capas | as originais, do TMDB | as originais que foram junto com o app; nas outras, uma desenhada |
| Onde a lista fica guardada | no celular e no banco D1 da Cloudflare, atrás de uma senha | no banco do artifact, na conta do Claude |
| Sem internet | abre e deixa mexer na lista; manda depois sozinho | não abre |
| Outra pessoa | tem o app dela: o mesmo, noutro endereço, com a lista e a senha dela | não |

## Decisões do Rafael

- 24/12/2026: o app cadastra filmes e séries, preenche as informações e diz em que streaming cada um está; mostra a lista
  inteira; tem um botão de aleatório; e, se der, traz os catálogos dos streamings para achar títulos e pôr na lista.
- 24/12/2026: "qndo eu resetar o celular esse aplicativo pelo Chrome fica salvo as informações?" Por isso a lista fica
  também na internet: no celular novo ou resetado, a senha traz tudo de volta.
- 24/12/2026: "Mas toda vez q for montar catálogo demora esse tempo? Aí não fica legal". Por isso, dentro do Claude, o que
  ele já achou aparece na hora em qualquer filtro em que sirva, e só um toque da pessoa pede outra pesquisa.
- 24/12/2026: "a capa não é a capa original, teria como melhorar esses pontos?" Dentro do Claude a página não mostra imagem
  de outro site; por isso as capas originais vão junto com o app, na pasta `capas/`.
- 24/12/2026: "Eu estava pensando em algo mais ou menos assim", com o vídeo de um app de locadora. Por isso o visual:
  parede azul, letreiro de neon, caixinhas com lombada e etiqueta em prateleiras de madeira, a posição embaixo de cada
  prateleira, a "Você também pode gostar" e o recado do rodapé.
- 25/12/2026: "Se no sorteio for selecionado o matrix 2 e eu não assisti o 1 o sorteio deve me indicar o 1 e não o 2, pois
  tenho q ver na ordem". Por isso o sorteio indica o primeiro da sequência ainda por ver, mesmo o que não passa nos filtros,
  com o Já vi este para quem já viu. ~~Vale também para o que não está na lista~~ (mudou em 26/12/2026, abaixo).
- 25/12/2026: "Qndo eu flclocar abrir no streaming está abrindo em outro site e não no link do filme no streaming em si".
  Por isso o Abrir vai à página do título dentro do streaming e, sem ela, à busca ou à entrada dele, nunca a outro site.
- 25/12/2026, em dois vídeos do Abrir: um filme do NetMovies caiu na busca do JustWatch, e um da HBO Max, na tela inicial, com
  o filme para achar à mão ("Mais um erro"). Por isso todo streaming do Brasil tem o próprio endereço no app, o que não tem
  fica sem o Abrir, e, quando só dá para chegar à tela inicial, o nome do título vai copiado, para colar na busca de lá. E,
  com a chave dos links diretos nos ajustes, o servidor acha a página de quase todo título.
- 25/12/2026: "não tem lupa para pesquisar o filme e série dentro de casa streaming nem no aplicativo como um todo
  pesquisando em todos os streamings". Por isso há duas: a da tela inicial procura em todos, e a dos catálogos, no streaming
  escolhido, com o que está nos outros logo embaixo.
- 25/12/2026: "Pode colocar na Cloudflare, na conta grátis separada", depois de perguntar se o app não ocuparia o espaço de
  outro projeto dele. Cada conta da Cloudflare tem os próprios limites, então um não encosta no outro.
- 25/12/2026: "poder aleatorizar também, além dos selecionados, [...] filmes ou séries de um aplicativo inteiro. Sendo que
  eu posso escolher o gênero do filme ou série, se eu quero ver apenas filme ou apenas série, e o ano de lançamento [...] e
  em qual aplicativo". Por isso o sorteio tem o Dos streamings, que tira do catálogo inteiro: sem escolher uma nota, sai
  qualquer título, e não só os bem avaliados. Só não sai o que já está na lista ou em Já vi.
- 25/12/2026: "Se tiver como fazer episódio por episódio de série, seria bom, porque quando eu aleatorizar uma série e eu já
  assisti alguns episódios, então ele vai começar a partir do próximo episódio e não do começo da série." Por isso a ficha da
  série tem a lista dos episódios, a começada fica na prateleira Assistindo e o sorteio diz de qual continuar. O próximo é o
  que vem depois do último visto: quem pulou um episódio não volta a ele. A série em dia, à espera de episódio novo, fica
  fora do sorteio, e a que ele viu inteira e não vai ter mais episódios vai sozinha para Já vi.
- 25/12/2026: "a partir do momento que eu assisti o filme por completo, ou pelo menos 80% do filme, ele marca automaticamente
  no aplicativo que foi assistido. E a mesma coisa para a série", "não sei se tem como". Nenhum streaming conta a outro
  aplicativo o que está tocando nele. Por isso o app guarda a hora do toque no Abrir e, quando ele volta depois de 80% do
  tempo do filme ou do episódio, pergunta se viu até o fim, e um toque marca. Sozinho ele não marca: quem abriu e não viu
  perderia o título da lista sem notar.
- 25/12/2026: "Para a pergunta aberta eu vou de 1", o aviso no celular quando o filme acaba, com o Vi e o Ainda não no próprio
  aviso, e o botão Vou ver na TV, para o que ele não abre pelo celular. Por isso o servidor sabe a que horas acaba o que ele foi
  ver e pergunta nessa hora, mesmo com o app fechado. O Vi marca na abertura seguinte do app; na série, quem responde Vi é
  perguntado de novo no fim do episódio seguinte. Só o primeiro aviso toca, e nenhum toca até as 7 da manhã. O Ainda não de
  antes do fim, na pergunta do app, deixa o aviso para o fim; responder no app, marcar à mão ou cancelar na ficha o desfaz.
  Com o ajudante, o botão é outro, o Vamos assistir (27/12).
- 25/12/2026, num vídeo da tela dos streamings: "quando clico em outro stream, ele sai, tá vendo? Não gostaria que ele
  saísse", e devia ter "um botão pra sair". Por isso os streamings ficam numa lista só, com todos e com busca pelo nome, que
  continua aberta enquanto ele acende quantos quiser e só sai pelo Fechar a lista, pela seta ou pelo voltar do celular.
- 25/12/2026: "Abrem sim", dos links da Cidade de Deus na Pluto TV e da Duna no Mercado Play, os dois de graça e fora do que o
  TMDB sabe. Por isso o onde assistir mostra também os lugares grátis que só a API dos links conhece. O TMDB continua mandando
  nos que ele conhece, porque é conferido todo dia, e achar um lugar desses não conta como "Chegou": ele já estava lá.
- 25/12/2026: "O Harry Potter já saiu 2 episódios é vc qm não atualizou? Ou a base?" e "como vc vai fazer para sempre atualizar
  independente de qual série e filme". Por isso nada é acertado título por título: a regra é uma para a lista inteira.
  ~~Ao abrir, a cada volta ao app e quando a internet volta, ele confere tudo o que ainda não conferiu no dia, e o que não está em
  lugar nenhum, de 3 em 3 horas~~ (mudou em 01/01/2027, abaixo). A ficha aberta é conferida na hora e diz quando foi, e a série com
  episódio marcado para hoje, a cada abertura do app. E no dia da estreia ele não espera a base: conta os episódios pela data deles
  e usa o streaming da emissora da série, ou o anotado no lançamento do filme.
- 25/12/2026: "não teria como fazer um aplicativo no estilo do trakt vip para ele monitorar e marcar sozinho os filmes e episódios de
  séries q eu assisti não?" E, sabendo do que dava: "Pode fazer o ajudante sozinho, mas eu vou ver na grande maioria pela tv e não
  celular" e "Eu gostaria q fosse de todos os modelos", Fire TV Stick, LG, Samsung e Google TV, que é a dele. Por isso o ajudante, um
  aplicativo pequeno de Android que vê pela rede de casa o que a TV mostra: ele conta ao servidor, que marca sozinho e deixa o Desfazer no
  aviso. O toque no Vamos assistir diz o que é; ~~sem ele, o que passa espera a pessoa dizer que era ela (26/12)~~ (mudou em 27/12/2026,
  abaixo). A TV que não chega ao streaming, ou que ninguém achou, deixa a pergunta com o celular, como antes. O que passa no próprio
  celular também segue com a pergunta: o Google barra a instalação do aplicativo que lê o que toca nos outros.
- 25/12/2026, com o aviso de um episódio de 11 minutos na tela: "e os outros em alguns eu assisto mais de um episódio em seguida.
  Vc vai conseguir automatizar pra ver os que eu vi ou não?" Por isso o app conta umas 4 horas de episódios seguidos (22 de 11
  minutos, cinco de 50), a ficha avisa que eles também contam e a pergunta sobre muitos mostra os números, para ele tocar até
  qual viu. Com o ajudante, cada um é marcado na hora dele, e a série é seguida até onde ele for.
  A LG dele diz o aplicativo, mas não o episódio, e o app imagina que é o seguinte dele. Quando é outro, o É outro episódio, na
  ficha, pergunta em qual ele está e quanto já passou, e o que tinha sido marcado por engano dali em diante volta a não visto.
- 25/12/2026, com a ficha do Harry Potter: "essa série lançou 2 EP hj, eu assisti tudo e marquei assisti tudo, porém ao
  assistir tudo já desmarcou como visto já e saiu da lista, mas e quando aparecer os episódios novo?" Por isso só vai para Já vi
  a série que acabou. A que ainda pode ter episódio, vista até onde vai pelo Já vi tudo ou um por um, fica na lista, na
  prateleira Esperando episódio novo, com a data do próximo na capa, e volta sozinha para Assistindo no dia em que ele sai.
  E, nesse dia, o celular avisa mesmo com o app fechado: a partir das 10h ou, na série da HBO, às 22h, quando ela solta o da
  semana. O aviso só diz o streaming se o episódio chega nele no mesmo dia; senão, diz que saiu lá fora e aqui pode demorar.
- 25/12/2026: "estou longe da minha tv com Google tv e sim estou perto de uma tv com firetv", "mais tarde vou estar perto de uma
  LG antiga" e, com a Depuração ADB já ligada nela, "Tá ativado mas ainda não acha". Por isso o ajudante guarda quantas TVs a
  pessoa ligar e olha todas de uma vez: vale a que está no que ela foi ver, e o que outra pessoa vê noutra TV não conta. A
  procura pergunta na rede e, como há TV que não responde, bate na porta dela em cada endereço da casa; se nem assim, a pessoa
  digita o endereço que a TV mostra.
- 26/12/2026: "marca como concluído depois q assistir 80% do episódio né? Oq acha se marcar após finalizar o episódio?" e "o
  importante é que, se eu assistir vários episódios de uma vez, todos eles vão estar marcados como visto". Por isso o ajudante
  marca quando o episódio ou o filme acaba. Os 80% valem só para quem sai do streaming, desliga a TV ou vai ver outra coisa sem
  esperar os créditos. Na TV que não diz em que ponto está, os episódios emendados contam 5% menos que o tempo deles, porque o
  streaming pula os créditos e a abertura; sem isso, o último de uma maratona ficaria de fora.
- 26/12/2026: "se caso eu vi 1, o 2, pulei o 3 e fui pro 4? Ele vai marcar somente o 1, o 2 e o 4, ou não?" Na TV que diz o
  episódio, sim. Na que não diz, vale a ordem deles, e o aviso que fica no celular lembra: "Se for outro episódio, toque aqui". O
  toque abre a ficha, onde está o É outro episódio.
- 26/12/2026: "Se eu não estiver assistindo TV, mas uma outra pessoa aqui em casa estiver assistindo e o meu celular estiver logado
  na mesma rede do Wi-Fi, ele vai falar que eu assisti?" e "guardasse a informação do que foi assistido, porque pode ser que no
  final de eu assistir tudo eu marque, depois de acabar de ver todos os episódios, que era eu". Por isso ~~sem o Vamos assistir, nada
  vai para a lista sem ele dizer que era ele~~ (mudou em 27/12/2026, abaixo: só na dúvida). O que espera a resposta fica guardado por
  14 dias, com a pergunta no aviso do celular e no app: Sou eu, enquanto está passando, ou Era eu, no fim, que marca tudo de uma vez. O
  Não sou eu cala a pergunta enquanto a TV continuar naquilo. De madrugada, até as 8h, o celular não toca por nada disso: pode ser outra
  pessoa vendo, e ele, dormindo.
- 26/12/2026: "Do tipo na hora q desconectar ele conecta sozinho dnovo e continua pegando de onde parou?" e "será q seria
  interessante tirar esse limite de 4 horas?" Por isso a conta não tem mais fim: segue enquanto a TV estiver no streaming. Quando a
  TV volta a ele, em até 40 minutos ele segue direto; depois disso, continua sozinho de onde parou, mas pergunta se é ele que
  voltou a ver. E, na TV que não diz o que toca, depois de 4 horas sem nenhum sinal dele, pergunta se ainda é ele, porque ele pode
  ter dormido: o que passar daí em diante espera a resposta.
- 26/12/2026: "comecei a assistir e nem abri o aplicativo, mas eu gostaria que marcasse que eu assisti. Depois de assistir durante 5 horas
  3 filmes, como que marcaria?" ~~Na TV que diz o nome, cada filme da lista vira um "Era você?"~~ (mudou em 27/12/2026, abaixo: cada um
  vai para Já vi). Na que só diz o streaming, como a LG dele, fica guardado, por 7 dias, de quando a quando ela ficou nele, e o app
  pergunta "O que você viu?", com o que está na lista e passa ali. O YouTube não entra nisso: nele se vê de tudo.
- 26/12/2026, com um vídeo de 15 sorteios seguidos: "Esse aleatórizar está aleatorizando mesmo? Está caindo sempre os mesmos". A
  continuação era quase sempre descartada, e o Harry Potter, o Matrix e o Senhor dos Anéis dele quase não saíam. Por isso o
  sorteio é entre o que pode aparecer, com a mesma chance para cada um: a sequência inteira conta como um. Ninguém volta antes de
  todos passarem, os últimos a sair esperam mais um pouco, e o que já saiu fica lembrado no celular, também de um dia para o
  outro. O filme que ainda vai estrear espera na lista, fora do sorteio.
- 26/12/2026, com o print da ficha do Threat Matrix: "Uma coisa vc coloca as sinopses mas algumas estão em inglês, teria como
  entregar eles traduzidos?" O TMDB não deixa uma IA trabalhar com os textos dele, nem para traduzir. Por isso, sem a sinopse do
  Brasil, vale a de Portugal; sem ela, o app procura o artigo da Wikipédia, e a IA grátis da conta dele na Cloudflare escreve um
  resumo em português, com o crédito embaixo.
- 26/12/2026: "categorizar alguns programas que eu quero assistir, por exemplo, desenho. Às vezes eu quero aleatorizar somente
  desenho para assistir, ou apenas séries de sitcom", mas "eu gostaria de deixar na lista geral, e aí eu puder colocar esses mesmos
  programas dentro de tópicos específicos, se caso eu quiser". Por isso os tópicos ficam à parte: a lista geral não muda, um título
  entra em quantos ele quiser, e só entra quando ele põe. O app só ajuda a escolher: na hora de pôr, mostra primeiro o que parece ser
  dele, pelo nome do tópico e pelos gêneros, e, na página do tópico, diz quando chega na lista outro que parece ser de lá. Cada tópico
  tem o próprio Sortear.
- 26/12/2026: "e aí eu gostaria de ver tudo misturado, ou seja ele sorteia um, acabou o episódio ele sorteia outro, e por aí em
  diante, porém invés de eu ficar colocando [manualmente] o episódio pra tocar ele faz sozinho, teria como?" Por isso cada tópico tem
  o Sorteio automático na TV: o app sorteia uma fila com os próximos episódios das séries dele, cada uma de onde ele parou, e, quando
  um acaba, o ajudante abre o seguinte na TV. É na Google TV e na Fire TV: a LG e a Samsung só dizem o aplicativo aberto, e, sem saber
  se ele está em pausa, o seguinte poderia cortar o episódio. A TV nunca é tomada dele: se ele puser outra coisa no meio, o sorteio
  acaba; se sair do episódio, ele espera, com o Continuar no aviso; e, com 4 horas sem nenhum toque, pergunta se ele ainda está vendo.
  O episódio que ele pula não conta como visto.
- 26/12/2026: "Em todos os celulares dentro do app ajudante vai ficar mostrando xiaomi? Ou app reconhece o Cel sozinho?" e "Eu
  gostaria de renomear as [TVs] q vão ficar ligado ou não, pq ele vai ficar procurando ou não?" Por isso, na tela do ajudante, cada TV
  tem o nome que ele quiser e uma chave. A que está com a chave desligada ele não procura nem olha, e, se era nela que ele via algo,
  para de contar. O aviso dos celulares da Xiaomi só aparece nos dela, e some quando ele diz que já fez os ajustes.
- 26/12/2026: "Poderia colocar para que o aplicativo tivesse um autoreconhecimento de atualização e ele mesmo atualiza
  automaticamente [quando] eu abro ele? Como se fosse um aplicativo abrindo pela Playstore". O Quero Ver já se troca pela versão
  nova quando é aberto. O ajudante também, da versão 5 em diante, e, com a tela fechada, procura uma de 6 em 6 horas, mas nunca
  se troca enquanto ele está vendo algo. O Android pede para isso uma permissão, uma vez só, com um botão na tela do ajudante; o
  de antes do 12, e o celular que fizer questão, ainda pede um toque a cada versão.
- 26/12/2026: "Eu liguei a TV e liguei ao aplicativo da HBO, mas não estou assistindo nada [e] já apareceu falando que eu estou
  assistindo". Abrir o streaming não é ver algo nele. Na TV que só diz o streaming, a pergunta sobre o que ele tinha parado ali só
  vem depois de uns 12 minutos, o tempo de escolher, e diz só o que a TV disse: "A TV está na HBO Max. É você que voltou a ver…?".
  E a Fire TV que já contou o que tocava num aplicativo e se cala está no menu dele: esse tempo não conta.
- 26/12/2026: "Aqui ele está falando [que] não reconhece, sendo que eu tô assistindo tv ao vivo dentro do claro tv+" e "[quando] eu
  for ver filme dentro do streaming de filme da claro tv+ ele deveria reconhecer [...] para saber em [qual] episódio eu estou". O
  aplicativo se reconhece também pela marca que leva no código. Do canal ao vivo, a TV não conta nem o canal nem o programa: no
  Claro tv+ e na Pluto TV, o app para de perguntar o que ele viu depois de ouvir duas vezes seguidas que não foi nada da lista, até
  ele dizer que vai ver algo neles. O filme e a série, na Fire TV, o ajudante lê: pelo som, se o aplicativo toca ou está em pausa;
  e, com os controles do vídeo na tela, o nome, o episódio e o ponto. O nome some com eles: dali em diante, vale o tempo em que o
  aplicativo toca. Um cartaz do catálogo ou um horário da grade dos canais não valem.
- 26/12/2026: "para ele pegar o filme ou a série de forma automática, o aplicativo do ajudante [tem que] estar aberto?" Não: fechado,
  ele acorda sozinho de 15 em 15 minutos e, da versão 21 em diante, de 5 em 5 no Wi-Fi de uma TV dele, com alguma demora quando o
  celular está quieto. Mas há celulares, como os da Xiaomi, que fecham à força o aplicativo que não conhecem e apagam a hora marcada.
  Aberto de novo, ele a marca outra vez, e, se ficou parado por mais de 45 minutos além dela, diz por quanto tempo e que ajuste falta
  no celular. Com o celular desligado, não conta.
- 26/12/2026, com o print do sorteio no Dragon Ball Super: Beerus: "em anime tem muito isso, temos séries na qual tem uma série
  segunda que seria continuação da outra [...] e além [também] filmes, que são continuações das séries, teria como colocar isso?
  Se tiver filmes e séries colocar a ordem correta?" e, com o Duna, "sempre [que] tiver filme, série, desenho misturado de uma
  franquia, [você] deve considerar todas as modalidades para colocar nas ordens". A ordem é a da estreia, a que os guias
  recomendam, com a série até o episódio que já tinha saído. As franquias que o nome não junta estão numa tabela, montada com
  esses guias; as outras o app acha sozinho, pelo nome, pela coleção do TMDB e pelos atores que repetem o papel. O que uma da tabela
  ganhar depois de escrita também entra sozinho: continua o nome de um deles e é da mesma produtora ou do mesmo canal. O que é só um
  complemento aparece na ficha como opcional e não segura ninguém. Quem não quer seguir a ordem tem o Pular este e o Ver o que
  saiu mesmo assim, com a volta na ficha.
- 26/12/2026, com o vídeo da ficha da série nova do Harry Potter: "[Por que] nessa série do Harry Potter não ficou na sequência dos
  Harry Potter?". A série conta a história dos livros de novo, e entra na ordem, depois dos oito filmes, com o aviso de que dá para
  ver sem os outros e o botão de não esperar por eles. Quem conta a mesma história sem ligação nenhuma, como o Duna de 1984, os três
  Homens-Aranha do cinema ou a Família Addams e a Wandinha, aparece na mesma ficha, em Outras versões, sem número e sem segurar
  ninguém no sorteio. O app as acha sozinho, pelo nome e pelos personagens, seja quem for que os faça; as de outro nome, e as
  famílias compridas, estão na tabela.
- 26/12/2026, com o vídeo do desenho do Scooby-Doo: "Tem muito mais desenho e filmes nessa sequência". A franquia vai inteira, dos
  desenhos aos filmes para a TV, sem os discos que só repetem episódios. O Pôr na lista os que faltam põe a franquia de uma vez, com
  o Desfazer.
- 26/12/2026, sobre as franquias em que cada um é uma história inteira: "eu gostaria [que] tivesse sequência" e "não só do Scooby
  doo, todos que caírem nesse limbo de não ser opcional". O sorteio segue a ordem da estreia em todas elas (Scooby-Doo, South Park,
  007, Doraemon...), como nas histórias que continuam. Só não seguram ninguém o que é opcional e as Outras versões. A ficha diz quando
  dá para ver um sem os outros, e o Ver sem esperar os outros o tira da fila.
- 26/12/2026: "isso tem [que] ser dinâmico e [quando] colocar pra aleatorizar dentro da minha lista tem [que] considerar apenas o
  da minha lista, se falar dos streamings tem [que] colocar dos [que] estão nos streamings" e "se eu colocar na lista um filme
  [que] não tem [nos] streamings (como por exemplo um filme [que] está no cinema) ele tem [que] considerar apenas os [que] eu
  consigo ver nos streamings". Por isso só sai, e só passa na frente na ordem, o que está na lista (ou no streaming escolhido) e
  num streaming dele. O que vem antes e está fora é dito, com um botão que o põe na lista. No filtro Onde ver, o Em qualquer lugar
  sorteia também o que só se aluga ou ainda está no cinema.
- 26/12/2026, com o print da tela do ajudante: "Deveria mostrar [que] está ativa e o [que] está sendo visto". Por isso o cartão de
  cada TV começa por aí: TV ativa agora, com o streaming, e embaixo o nome do que está passando e quanto já foi. O nome é o que a TV
  conta ou, na que só diz o streaming, como a LG, o que ele disse que ia ver. Sem nenhum dos dois, o cartão pede para ele dizer ou, na
  LG, para o ajudante ler: no toque em Ler o nome na tela da TV, tira fotos da tela dela até achar o nome (desde 27/12/2026, ele também
  lê sem o toque, abaixo). O que é só um palpite do
  ajudante vem como pergunta, nunca como o que está passando. No app, enquanto a TV está num streaming sem dizer o quê, o alto da lista
  pergunta "O que você está vendo?", com o que está na lista e passa ali, e a conta começa do ponto em que ele disser que está.
- 26/12/2026, sobre os ajustes do celular na tela do ajudante: "eu tinha ativado algumas coisas e assim [que] foi ativado eles
  sumiram". Por isso eles ficam sempre à vista, cada um com o que já está feito ou o que falta, e o toque leva ao lugar dele no celular.
- 26/12/2026: "Ele me perguntou se era eu que tava assistindo [...] e eu falei que sim. Só que ele falou que eu já devia estar no
  episódio 3. Aí eu botei que era eu, e ele já marcou o episódio 2 como visto. Porém, eu estou vendo o episódio 2 agora." Na TV que só
  diz o streaming, o episódio é um palpite. Por isso o Sou eu, ali, não marca nenhum: o app pergunta em qual ele está e quanto já
  passou, com o palpite já escolhido, e só conta daí em diante. A pergunta diz apenas onde ele ficou da última vez. Os 12 minutos de
  escolher não entram na conta, e o tempo do streaming aberto que ninguém confirmou não soma no palpite do dia seguinte. O Outra coisa
  abre a lista do que ele pode estar vendo, e a resposta vale só para agora: o que passou noutro dia continua esperando a dele.
- 27/12/2026, com o print da ficha dos Simpsons, que só tinha a série e os dois filmes: "teve muito mais [sequência] que esses 3. Teve
  muito curtas". Por isso a ordem de toda franquia leva também os curtas e os especiais, cada um no lugar dele. A capa diz Curta quando
  ele tem menos de 40 minutos. O curta é opcional: aparece na ficha, e não segura ninguém no sorteio. Ficam de fora os discos que só
  repetem episódios, os documentários, as propagandas e os curtas de cinema antigos um a um, que são centenas.
- 27/12/2026, com o print da HBO Max e o da ficha: "O filme tem 1h e 14 min mas no aplicativo fala [que] tem 1 minuto". A duração é a
  da ficha principal do TMDB. A tradução para o Brasil tem outra, digitada à parte, e em cerca de um filme em cada quarenta ela está
  errada. O que já está na lista se corrige sozinho na abertura seguinte do app.
- 27/12/2026, com o print da ficha de um desenho que conta a história de novo: "esse [...] aqui não está na lista de ordens para
  assistir". Nas franquias em que cada um é uma história inteira, o que conta de novo é mais um da ordem, com o número dele e o aviso
  de que dá para ver sem os outros. As Outras versões ficam para a mesma história contada à parte, como a de outros atores.
- 27/12/2026, num vídeo da prateleira Assistindo em que um toque na plaquinha marcou um episódio: "aqui não deveria ter essa opção [...]
  porque eu posso clicar sem querer. Eu acho que deveria ter, no caso, qual seria a próxima". Por isso, na lista, a plaquinha só diz qual
  é o próximo episódio, e o toque abre a ficha. Marcar o que viu é lá dentro.
- 27/12/2026, em dois vídeos com títulos de um desenho que estavam fora da ordem dele: "esses dois daqui [estão] fora, devia estar
  dentro". Por isso entra na ordem da franquia tudo o que tem os personagens dela, por mais curto que seja. O que só fala dela fica de
  fora: "pelo visto é um documentário, então ele realmente não tem que estar na sequência não".
- 27/12/2026, no mesmo vídeo, sobre sinopses que continuavam em inglês: "Não tá traduzida, né, era pra estar" e "tem que tomar cuidado
  disso também". Nenhum texto em inglês aparece mais sozinho: enquanto procura, a ficha diz que está procurando, ~~e, sem uma em português,
  o inglês só abre no "Ler em inglês"~~ (mudou no mesmo dia, abaixo). As que faltam na lista são procuradas sem ele abrir a ficha, e em
  mais lugares (abaixo, em "A sinopse em português"). O DVD que só junta episódios de uma série, que quase nunca tem artigo, diz isso no
  lugar da sinopse.
- 27/12/2026, com o print da ficha de um curta que só tinha o "Ler em inglês": "Quando não tiver sinopse nem nada em português, é só você
  mesmo traduzir para o português" e "se tem inglês pode ter em português". Por isso o app não mostra mais nenhum texto em outra língua,
  nem no toque. O nome e a sinopse que o TMDB não tem em português são os escritos para o app, com outras palavras e outras fontes, porque
  o TMDB não deixa uma IA trabalhar com os textos dele: na lista, na ficha, na ordem e na busca, que acha pelos dois nomes. O nome original
  continua embaixo do título, e é por ele que se procura nos streamings. Sem história nenhuma, a ficha diz o que se sabe do título, numa
  frase: o que ele é, de quando e de quem. O que for estreando ou entrando na lista e continuar sem português é escrito depois.
  Os nomes do elenco e da direção também vêm em letras que se leem: o TMDB mandava em japonês os de quase todo anime.
- 27/12/2026, num vídeo do Sortear: "deveria ter um item que eu aciono em algum canto e fala: não, pode ir episódio aleatório, porque
  esses sitcoms geralmente, como os desenhos, não têm sequência". E, logo depois: "não quer dizer que sempre vou querer isso. Eu tenho
  que declarar que eu quero". Por isso o Sortear continua o mesmo, um título de cada vez, com a série no próximo episódio dela, e o
  Episódio aleatório é uma chave que começa sempre desligada, ali e no Sorteio automático na TV. Com ela ligada, só saem séries, sem
  esperar as que vêm antes, e de cada uma um episódio que ele ainda não viu, de qualquer temporada. O que ele vê assim conta como visto
  e não muda o próximo da série: quem segue nela continua de onde parou.
- 27/12/2026, noutro vídeo do Sortear: "eu assisto um episódio dele, aí em vez de ir [para o] segundo episódio ele aleatoriza de novo"
  e cai "em outra série", "dentro do mesmo aplicativo" ou "de outro", "e aí vai tocando, só que os episódios vão indo de forma
  automática, para não ter que colocar [na TV] de forma manual", "sempre na ordem". A TV já fazia isso a partir do tópico, com um botão
  chamado Misturar na TV, e ele não o reconheceu. Por isso o nome é Sorteio automático na TV, com o que ele faz escrito embaixo, e ~~o
  botão~~ (virou uma chave em 01/01/2027, abaixo) fica também no Sortear: a TV começa pela série que saiu ali. Vale para um tópico e para
  a lista inteira, da qual entram 15 séries ao acaso de cada vez, porque os endereços dos episódios de cada uma gastam uma consulta da
  cota dos links. Com o Episódio aleatório desligado, a série que vem depois de outra na franquia espera por ela, como no resto do sorteio.
- 27/12/2026, com dois sorteios em Os meus que saíram noutro streaming: "eu não tenho o Prime marcado, mas no sorteio ele me deu a do
  Prime [...] Não era pra vir". Dos streamings, no sorteio e nos Catálogos, só vem o que está neles por assinatura ou de graça. O TMDB
  juntava a isso o que ali só se aluga e outro streaming assina: as lojas dele ficam de fora do pedido (`LOJAS`, no `tmdb.js`), e o
  sorteado é conferido pela ficha antes de sair.
- 27/12/2026, com o print de uma ficha sem o episódio que o ajudante tinha acabado de marcar: "finalizou o episódio 1, estamos no 2. O
  ajudante identificou que passou por 2, mas mesmo assim não foi marcado automático no aplicativo". O que passou na TV aparece visto no
  app, sempre. O que o app sabe sozinho, como a ficha nova, só passa à frente da versão que ele tinha: a lista deste celular pode ainda
  não saber do que o ajudante marcou.
- 27/12/2026: "eu desliguei a televisão [...] a ideia é que o aplicativo identifique que foi desligado e que então foi parado de assistir
  o episódio 2". A TV desligada quase nunca avisa, só deixa de responder. Por isso, na primeira vez sem resposta, o ajudante olha de novo
  em 15 segundos, e na segunda diz que ela foi desligada e em que ponto ele parou. Esse ponto fica no app: a ficha manda continuar dali, e
  a prateleira Assistindo mostra também o filme que ficou no meio. O alto da lista só diz "Na TV" enquanto passa alguma coisa nela.
- 27/12/2026, num vídeo da prateleira Na ordem: "os que eu já vi [...] eles continuam aqui na ordem, lógico, tem que estar na lista [...]
  dar uma diferenciada", "em uma cor diferente, [como] verde". Por isso, no app inteiro, o verde é do que ele já viu: na ordem, a fita e o
  botão, que diz Visto no lugar de Na lista. O toque nele abre a ficha: tirar da lista ali apagaria que ele viu.
- 27/12/2026, num vídeo com os Pokémon que a busca acha e a prateleira Na ordem não mostrava: "o tanto [de] Pokémon que eu tenho [...] que
  não apareceu lá. Por que não?". A conta dos animes só aceita quem começa pelo nome original da primeira série, e lá muitos não começam.
  A franquia está inteira na tabela, com as minisséries, os especiais e os curtas, e o anime novo de uma saga da tabela segue a linha
  dela. Fica de fora o que não conta uma história: competição, programa de brindes, documentário e disco de episódios. Nos outros animes,
  o curta, o especial que pouca gente viu e a pré-estreia no cinema também entram, como opcionais, quando a produtora, o canal ou a coleção
  é a mesma: só o nome não basta, porque há quem tenha o nome parecido sem ser da história. Os que nem isso liga estão nas tabelas do
  `anime.js`. Conferido nos 2.000 mais votados do TMDB, que ganharam 123 títulos.
- 27/12/2026, num vídeo do Sortear com a TV ligada: "eu tenho que ficar clicando [...]. Eu quero fazer assim: ah, sorteei um negócio [...]
  se eu quiser assistir, eu clicar: vamos assistir então. Senão, eu clico para sortear o outro [...]. Aí já passa para a TV e já coloca lá,
  já identifica que eu estou vendo, conta o tempo". Por isso, com o ajudante, o que saiu tem dois botões grandes, lado a lado, Vamos
  assistir e Sortear outro, e o resto vem menor, embaixo. O Vamos assistir, que fica também na ficha, abre o episódio ou o filme na TV,
  no endereço que já começa a tocar ou, quando não há um, na página do título, e aí diz que falta o play. A TV que não deixa o celular
  abrir nada espera o controle. Dali em diante, ele conta e marca sozinho. O Sortear outro e o Abrir no celular desistem da TV, se ela
  ainda não começou, e a que já está num streaming minutos depois do toque não é tomada de quem a pôs ali.
- 27/12/2026, com um recado sobre uma TV que estava longe dali e outro que dizia "Na TV" sem nada passando: "todas as TVs [...] nem sempre
  vão [ser] da mesma casa. [...] você não tem que falar sobre as que não achou, você tem que falar sobre as que achou e avisar quando não
  achar nenhuma". Por isso cada recado usa o nome da TV que respondeu, e a falta de todas é dita uma vez só, com o que fazer. Até começar,
  ninguém diz que um episódio está na TV, e quem volta ao app não lê o que ela fazia antes: espera a resposta. Quando a série que saiu não
  pode passar no Sorteio automático, a tela diz isso, e por quê, ~~antes de a TV começar por outra~~ (desde 01/01/2027, só saem as que
  podem).
- 27/12/2026: "Eu quero as coisas acontecendo de forma automática, sem eu ter que ficar clicando [...]. Eu só quero ver o programa, não
  quero ficar marcando nada." Por isso o que a TV diz pelo nome, e está na lista, conta como dele e é marcado quando acaba, sem toque nem
  pergunta. Se era outra pessoa, um toque desfaz tudo o que foi marcado naquela vez, e ninguém conta aquilo enquanto a TV continuar nele:
  o Não sou eu, no aviso fixo e no app, ou o Não era eu, no aviso da marca. De madrugada, esses avisos esperam a manhã. Só pergunta o que
  pode ser outra coisa: o vídeo de outro tempo, que pode ser outro título de mesmo nome, e, na TV que só diz o streaming, a volta a ele.
- 27/12/2026, na mesma mensagem: o Vamos assistir vale também na LG, que abre o streaming e, se o aplicativo dele deixar, já no
  episódio. Como ela não conta o que passa, o ajudante fotografa a tela dela sozinho, ~~só depois do toque e só até o vídeo começar~~
  (mudou no mesmo dia, abaixo): a foto diz se falta escolher o perfil ou dar o play, e o tempo só conta com o vídeo na tela. A foto não
  fica guardada, só o que estava escrito nela, e a chave de cada TV, na tela do ajudante, desliga isso também. E o toque acorda a Google TV
  e a Fire TV desligadas, mas só quando nenhuma outra TV dele pode estar ali: ninguém quer a da sala acesa por quem está no quarto. Duas
  casas podem ter o Wi-Fi com os mesmos endereços, e aí a TV da outra casa parece só desligada: por isso ele aprende quais já responderam
  juntas. No Sorteio automático, o toque que a acorda é o que começa ou continua; entre um episódio e outro, ninguém acende a TV.
- 27/12/2026, quando a TV só apareceu depois de o celular trocar de Wi-Fi: "em uma casa pode ter mais de uma rede. E seria interessante
  adicionar junto ao nome a rede na qual foi conectada", e "cada TV vai estar numa rede diferente, numa casa diferente, até numa cidade
  diferente". Por isso o nome do Wi-Fi fica embaixo do nome de cada TV, ~~e quem o diz é ela, para o celular não ter de pedir a permissão
  de localização. Na que não sabe dizer, ele escreve~~ (mudou em 01/01/2027, abaixo). As que não foram achadas ficam embaixo, em Suas
  outras TVs, só com o nome e o Wi-Fi, sem erro nenhum. Quando não acha nenhuma, o ajudante tenta também as do outro Wi-Fi da casa, porque
  às vezes de um se chega ao outro, e, se o celular acabou de sair do Wi-Fi de uma, o recado diz para qual passar.
- 27/12/2026, ainda sobre não ter de marcar nada: na LG também não precisa de toque. Com ela num streaming e o celular no mesmo Wi-Fi, o
  ajudante fotografa a tela de tempo em tempo e, quando lê o nome de algo da lista que falta ver, conta e marca sozinho. O nome só aparece
  no começo do vídeo, na pausa e entre um episódio e o outro. Por isso, até saber o que é, vai uma foto a cada 10 segundos, cada vez menos
  depois de meia hora; sabendo, uma por minuto, que diz se está em pausa ou se ele foi para outra coisa. Do título cuja página estava na
  tela logo antes, o vídeo também é ele. O que não está na lista, ou já foi visto, não conta, e o app não pergunta o que era. No YouTube e
  na TV ao vivo, nenhuma foto. Elas não ficam guardadas: só o que está escrito nas telas do aplicativo, sem a legenda do que alguém vê.
  Quando é outra pessoa vendo, o Não sou eu, no aviso, para tudo enquanto a TV continuar ali, e a chave da TV desliga de vez.
- 27/12/2026, com a Fire TV "no Wi-Fi XXX" e dormindo depois do toque: "Ele deveria mostrar o nome do wifi". Ela esconde o nome em alguns
  dos lugares em que o Android o escreve. Por isso ele é procurado em todos, o "XXX" nunca passa por nome, e, sem achar, a pessoa pode
  escrevê-lo. E o toque que a acorda a leva antes à tela inicial, também quando ela já está ligada sem tocar nada: é essa tecla que acende
  a TV em que o Fire TV Stick está encaixado e a passa para ele.
- 27/12/2026, sobre os tópicos da ficha, que ficavam lado a lado: "do jeito que fica, parece que está nos dois. Eu queria que fosse uma
  lista [...]: fica no começo já escrito 'sem tópico', aí eu clico, abre ali a lista dos tópicos que tem, e vou clicando nos quais eu
  quero". Por isso a ficha tem um botão só, que diz em quais tópicos o título está, ou Sem tópico. A lista abre embaixo dele e fica
  aberta enquanto ele marca.
- 27/12/2026, com o cartão do Fire TV dizendo "TV desligada" enquanto ele via a antena: "a tv não está desligada, só não está sendo usado
  o fire tv dele [...], o fire tv está ligado na tv e funcionando". E, logo depois: "pode colocar a bolinha de verde pra amarelo quando
  estiver sem uso porém conectado, e quando tiver conectado e em uso aí mantém esse verde", com "ocioso ou em espera" no lugar de "sem
  uso". O Fire TV é um aparelho encaixado na TV e, dormindo, não sabe se ela está desligada ou em outra entrada. Por isso, dele só se diz
  que está conectado, em espera, com o sinal amarelo, o mesmo de qualquer TV parada na tela inicial ou na de descanso. O verde é da que
  está em uso. Quando é o Fire TV que falta para começar, o recado manda apertar a casinha do controle dele, e não ligar a TV.
- 27/12/2026, sobre as outras cores da bolinha: "a tv desligada pode deixar em vermelho. A que não responde deixa na cor que você
  colocou aí", que é o cinza. O vermelho é da que diz que está desligada e da que ele via e parou de responder. O cinza é das outras
  TVs, que podem estar desligadas ou em outra casa: delas só se mostra em que Wi-Fi estão, com a bolinha na frente.
- 27/12/2026, num vídeo, na estante, com Para ver, Esperando e Já vi no alto: "tá legal, mas faltou o Assistindo também, né? Por
  exemplo, assistindo 3." Por isso a estante, e a página de cada tópico, tem a parte **Assistindo**, com o que ela tem no alto da tela
  inicial: o próximo episódio de cada série, ou o ponto em que ela parou. O que está nela continua também em Para ver.
- 27/12/2026: "Depois me manda o link para a minha namorada baixar e colocar no celular dela". Por isso o app serve a mais de uma pessoa,
  cada uma com a lista, a senha, os streamings e o ajudante só dela, noutro endereço: uma não vê nem mexe na lista da outra. As chaves
  são as dele, e nem aparecem nos ajustes de quem foi convidado. Quem abre o app pelo navegador vê na tela inicial o convite para
  instalar, com um botão que abre a janela do próprio celular. Quem preferir a mesma lista para os dois usa o endereço e a senha dele.
- 28/12/2026, com a LG: "ele pede para selecionar o usuário [...]. Na hora que eu seleciono, ele vai cair na página inicial do aplicativo
  e pronto, e aí não entra no episódio que eu quero". E, ao cancelar e tocar de novo: "volta aqui escolher o usuário de novo e fica nessa".
  Por isso, quando a foto mostra a página inicial, ele pede o episódio de novo na mesma hora, com o aplicativo aberto como está: primeiro
  do mesmo jeito, que pode ter se perdido na escolha do perfil, e depois dos outros, até um servir. O que serviu fica guardado, o que não
  serviu não se repete, e cancelar não perde nada: o toque seguinte continua dali. O perfil se escolhe uma vez só: o aplicativo já aberto
  só é fechado antes se estiver num vídeo, e, na dúvida, uma foto da tela diz. Se só a página da série abrir, ele leva até ela e pede o
  play. Enquanto isso, o celular diz o que está tentando e que é só esperar; e, se nada servir, diz isso, e a pessoa põe com o controle.
- 28/12/2026, num vídeo do Sorteio automático na Google TV, parada logo no começo do episódio: "eu pausei, eu estou em 42 segundos e não
  em 7 minutos" e "eu gostaria que ele visse mesmo se o episódio acabou ou não [...] independente se eu pausei ou não". Por isso o
  seguinte só abre quando o episódio acaba de verdade. Na TV que não conta em que ponto está, nem se toca, o relógio não passa a ele nem
  marca nada no sorteio: na hora em que o episódio devia acabar, o celular pergunta, uma vez, e o Próximo marca e segue. A que volta
  sozinha à tela inicial no fim, e conta isso, passa sem toque nenhum. No título solto, o relógio continua marcando, com o Desfazer, e o
  app diz que é por ele.
- No mesmo vídeo: "tem que ser em tempo real" e "eu queria [...] que você conseguisse ver da TV, para você visualizar melhor em qual
  minutagem que eu estou mesmo, se eu pausei ou não". Por isso, da versão 15 do ajudante em diante, a Google TV conta o aplicativo, o
  minuto e a pausa pela depuração dela, que a pessoa liga uma vez, com os passos do botão Ver em tempo real, e o celular a olha de 20 em
  20 segundos. O tempo do episódio passa a ser o do vídeo: o da ficha, em lugar de graça, tem uma folga para os comerciais, e o app dizia
  29 minutos do que tem 24. Nos comerciais a conta espera. A pausa nunca é o fim, por mais perto dele que seja, e o sorteio espera por ela
  até 4 horas; o episódio que acaba antes do tempo da ficha, ou passa dele, vale pelo que a TV mostra.
- Também nele: "às vezes até ter um controle [da] TV por aqui também [...] via uma notificação no topo e eu pausar, dar play, ou entrar
  aqui dentro também [...] e tudo mais". Por isso o Pausar e o Dar play ficam nas notificações do celular e no cartão de cada TV, no
  ajudante, nas quatro marcas, e os botões do sorteio automático (Pular, Próximo ou Continuar, e Encerrar), nos mesmos dois lugares. Na
  TV que não conta se está em pausa, vale o que a pessoa mandou por ali, e ele avisa que não fica sabendo do play dado pelo controle
  dela. Ao lado do Pausar, o Parar do aviso confundiria: ele se chama Encerrar.
- 30/12/2026, com a Claro tv+ aberta na Google TV: "ele fala [que] não conhece". Desde uma atualização do Google, muitas dessas TVs dão
  sempre o nome do serviço do controle no lugar do aplicativo que está na tela. O cartão diz isso, e não que falta conhecer um aplicativo.
  Com a leitura em tempo real ligada, ele diz o aplicativo de verdade, também nos canais ao vivo, com o nome do canal, se a TV o der.
- 01/01/2027: "Não abriu no filme pq?", num filme grátis do Mercado Play que caiu na tela inicial de lá. A API dos links não sabia a
  página dele no Brasil, e em outros países sabia: o código do título é o mesmo em todos. Por isso a página que falta aqui sai da de
  outro país, a que mais deles dão, com o endereço daqui. Ela só completa o Abrir: dizer que o título está no streaming continua com o
  TMDB e com o que a API diz do Brasil.
- Da mesma pergunta: no Claro tv+, que essa API não cobre, o Abrir caía sempre na tela inicial. Por isso o servidor acha a página pela busca
  do próprio site. O Claro tem uma página para cada canal que passa o filme, e ela vence: vale a do canal que vem para todos ou no pacote
  da TV, depois a dos vendidos à parte e, por último, a da loja, que é de alugar. Dos que ele quer ver, o servidor cuida com o app fechado e
  troca a página quando ela vence. Sem nenhuma, o Abrir vai à busca do Claro com o nome escrito, que também vai copiado.
- 01/01/2027: "Está escrito Apple e não tem apple", no Onde assistir de um filme. As lojas vinham só citadas numa frase, embaixo dos
  streamings. Por isso cada uma tem a própria linha, com o logo e o Abrir; a que também passa o filme por assinatura diz as duas coisas
  na mesma linha. Primeiro vem o que ele assina ou é de graça, depois a assinatura que ele não tem e, por último, a loja. O Abrir só
  acende ~~no melhor desses jeitos~~ (mudou no mesmo dia, abaixo), e se cair na página do filme.
- 01/01/2027, num vídeo em que a página do Claro tv+ abre no aplicativo sem o botão de assistir: lá, o filme é do canal HBO, que a Claro
  vende à parte, e o TMDB põe na assinatura do Claro também o que é de um canal desses e o que só se aluga. Por isso o servidor guarda, com
  a página, o que ela pede. A linha do Claro diz "Só com o canal HBO no plano", depois do que ele assina e sem acender o Abrir, e o que lá
  só se aluga vai com as lojas. Nenhum dos dois conta como dele: nem no sorteio da lista, nem nos filtros dela, nem na TV. No sorteio dos
  streamings, o que só está no Claro é perguntado a ele antes de sair: o que não dá para ver lá dá a vez a outro e, sem outro, sai com o
  porquê escrito. Entre os streamings dele, o resultado aponta para o que tem a página do título. O catálogo do Claro avisa que boa parte
  dele é de canais à parte ou só se aluga.
- 01/01/2027, ainda da pergunta de 25/12, "como vc vai fazer para sempre atualizar": o app só conferia enquanto estava na tela. Com uns
  400 títulos e aberturas de um minuto, mais da metade da lista ficou quatro dias sem conferência. Por isso quem confere tudo, todo dia, é
  o servidor, com o app fechado: das 3h em diante, a ficha inteira de um título por minuto, também a dos já vistos. O app fica com o que
  passar um dia e meio sem a dele e, de 3 em 3 horas, com o que acabou de estrear e ainda não se sabe onde está. Os episódios continuam
  com a conferência das dez, que é quem avisa deles.
- Da mesma conferência: a partir das 10h, um aviso só diz o que da lista chegou aos streamings dele, e o toque abre a ficha. Não é notícia
  o que ele já podia ver noutro streaming dele, o que já viu, nem o título do Claro que pede um canal à parte ou que ainda não se sabe se
  vem no plano. Da série que ainda não tinha episódio nenhum, quem avisa é o primeiro que sai.
- 01/01/2027: "separar os aplicativos que eu tenho dos que eu não tenho assinado (…) maior destaque para os que eu tenho de assinatura".
  Eles apareciam misturados. Por isso, em toda tela, os dele vêm na frente e acesos, e os outros, separados e apagados. No Onde assistir, o
  que ele tem, ou é de graça, fica num quadro maior, com o botão da TV logo embaixo, e o resto, menor, em "Fora da sua assinatura": ali vão
  também as lojas e o que no Claro pede um canal à parte, e nenhum Abrir acende. Sem nada que ele tenha, a ficha diz isso. Nos catálogos e
  no sorteio, uma divisa separa as placas dos dois. Nas caixinhas e na busca, só a etiqueta do que ele assina é colorida. Nos ajustes, o que
  ele acende ou apaga só muda de lugar na vez seguinte: quem errou o toque desfaz ali mesmo. Quem ainda não disse o que assina vê todos
  iguais.
- Na mesma mensagem: "botões igual do controle mesmo, uma setinha [...] do play, 2 traços do pause, um para passar para frente, um para
  voltar para trás". Por isso, da versão 17 do ajudante em diante, o cartão da TV e as notificações do celular têm as três teclas em
  desenho, com a do meio em destaque. O voltar e o avançar andam o que o aplicativo da TV andaria com o controle dela, e os toques seguidos
  vão juntos. Na Google TV que não diz nem em que aplicativo está, a do meio é uma só para pausar e tocar. Elas vão do celular direto à TV:
  uma resposta do servidor que falta não as tira do cartão, e só a segunda seguida diz que a internet caiu.
- 01/01/2027, num vídeo da ordem de uma série: "lançaram no cinema (…) alguns episódios da série (…). Não faz sentido". O TMDB guarda como
  filme cada temporada, e cada punhado de episódios, que os cinemas passam antes da TV. Em qualquer franquia, esse filme sai da ordem: o
  nome dele diz a temporada, ou é o dela, pouco antes de ela chegar à TV. O que não passa na série, como um especial ou um final feito para
  o cinema, fica. Na fita de quem ainda vai estrear, a ordem diz o mês, no lugar de "sem streaming".
- 01/01/2027, com a Fire TV mostrando o nome do Wi-Fi dela e as outras duas pedindo para ele escrever: "não está sendo colocado o nome do
  wifi [...] de forma automática". A Google TV e a LG dele não contam em qual estão. Por isso, da versão 18 do ajudante em diante, quando a
  TV não diz, quem diz é o celular, no momento em que ela responde. O Android trata esse nome como localização: o ajudante pede a permissão
  uma vez, nos Ajustes do celular, diz para que é e só lê o nome. Vale primeiro o que a TV conta, depois o que ele escreveu e, por último, o
  do celular. Com todas já com nome, ele não pede nada. E a Google TV com o Ver em tempo real ligado conta o dela sem permissão nenhuma.
- 01/01/2027, com o print do Sortear: "essa parte do sorteio automático, eu gostaria de ficar mais fácil o ativar e desativar [...] e
  gostaria de deixar pré desativado". Ele era um botão azul, que parecia já ligado. Por isso é uma chave, como a do Episódio aleatório, no
  Sortear e na página de cada tópico, e ela está sempre desligada quando o app abre. Ligada, o caminho é o mesmo, Sortear e Vamos assistir:
  só saem as séries que a TV pode passar, e dali em diante ela segue sozinha. O Escolher as séries mostra quais entram e por que as outras
  não. Desligar no meio, na chave, no recado ou na ficha, não corta o que ele está vendo: o episódio conta até o fim, e nenhum outro abre
  depois dele. O Encerrar do aviso do ajudante continua acabando com tudo.
- 01/01/2027, num vídeo em que o ajudante não achava um Fire TV novo: "Pq não reconhece?". A Depuração ADB dele estava desligada, e a tela
  só dizia isso em letra pequena, no fim do texto. Por isso, da versão 19 do ajudante em diante, ele reconhece também o Fire TV que está
  assim e diz o que falta, com os passos numerados e os nomes dos menus em destaque. Enquanto a pessoa os segue, ele olha a TV a cada
  poucos segundos e, quando a opção é ligada, continua sozinho. Os passos do Ver em tempo real, da Google TV, são iguais. Sem nenhuma TV
  nova, a tela pergunta se ela é um Fire TV. Depois de um não na tela da TV, quem tenta de novo é a pessoa.
- 01/01/2027, num vídeo com as três teclas do cartão da TV e as notificações do celular abertas: "eu gostaria que tivesse esse símbolo
  assim, aqui na notificação, e ficasse sempre em cima, fixado, para eu poder dar pause ou não". Por isso, da versão 21 do ajudante em
  diante, elas ficam no lugar que o Android guarda, no alto de todas, para quem está tocando algo. Quem as esconde com o dedo as tem de
  volta quando acende a tela. Aparecem com qualquer TV dele em uso, também no que não é da lista, com o nome do que passa, onde e, na TV
  que conta, a barra; no que ele vê da lista, com a imagem do título. Com o Vamos assistir ou o ajudante aberto, é na hora; na TV que ele
  liga sem passar por aqui, em uns 5 minutos. Saem quando a TV desliga. Ela pode estar com outra pessoa: ali mesmo há o Não sou eu, que
  para a conta, e o Tirar daqui, que só tira as teclas, e um botão no cartão da TV as põe de volta. No celular da Xiaomi, as setas são as
  de trocar de música do próprio Android: pelo que contam os donos deles, as que o aplicativo desenha não aparecem ali ao lado do play.
- 02/01/2027, com o print do cartão de uma TV em que outra pessoa via algo: "a tv está ligada e assistindo isso mas não sou eu, como
  proceder?" Não havia nada a fazer, porque aquilo não estava na lista dele, mas o cartão não dizia. Por isso ele diz sempre se o que passa
  na TV conta e, quando não conta, o porquê: não está na lista, já foi visto ou é outra a TV que se acompanha. No que conta como dele sem
  ele ter dito nada, o Não sou eu está ali mesmo, e na dúvida também as outras respostas. Isso vale para o que entra na TV depois do que
  ele disse que ia ver: o controle pode ter mudado de mão. Depois do Não sou eu, o cartão diz que não conta mais, e o Sou eu desfaz o
  toque errado, com o que tinha sido marcado.
- 02/01/2027: "tem como fazer uma programação de time para desligar incluindo desligar a tv?" Por isso, da versão 21 do ajudante em diante,
  o cartão de cada TV ligada tem o timer: de 15 minutos a 2 horas, agora ou, na que conta o que passa, no fim do episódio ou do filme. No
  Sorteio automático, esse vira o último. Quem a desliga é o celular, pelo Wi-Fi da casa: ele fica acordado até a hora, com um aviso em que
  dá para pedir mais 15 minutos ou desistir, e pede três vezes à que não atende. Enquanto o timer corre, nenhum aviso do ajudante toca: quem
  o programou pode ter dormido. O que passava conta até ali. O Fire TV é um aparelho encaixado na TV, e ela só apaga junto com o HDMI-CEC
  ligado nos dois: a tela diz isso e como se liga.
- 02/01/2027: "na aba de pesquisa eu gostaria de pesquisar, por exemplo, anos 90, e aí aparecer apenas filmes dos anos 90, etc". A lupa só
  achava os que têm "anos 90" no nome. Por isso ela entende a época, o gênero, o tipo e o streaming, juntos ou não: "1994", "comédias dos
  anos 80", "séries de terror na Netflix", "melhores filmes de 2010 para cá". Sem dizer o tipo, são filmes, e as séries estão num toque,
  como os que têm aquilo no nome. Na frente vêm os da lista dele; depois, os dos streamings dele, à parte os que só o Claro tem, e os dos
  outros. O texto só é lido assim quando toda palavra tem um sentido destes: "Anos Incríveis" continua sendo um nome, e o filme que se chama
  só "1917" ou "Fantasia" aparece antes dos outros. Dentro do Claude, a lupa continua só pelo nome.
- Na mesma mensagem: "uma faixa no qual mostra os filmes top 10 das plataformas de cada plataforma. Pode fazer o mesmo para série tbm". Por
  isso a tela inicial tem a prateleira Top 10: um streaming por vez, os dele na frente, com Filmes e Séries num toque e o número na capa. A
  ordem é a que o próprio streaming publica, pela API dos links. De quem ela não traz a lista, são os mais em alta nele pelo TMDB, e a
  prateleira diz que não é a oficial.
- 02/01/2027, sobre o controle da TV no alto das notificações: "no tocador não teria como colocar o nome do programa e o software que
  está sendo visto não?" O streaming já estava lá, no fim da linha, onde o celular corta a comprida, e faltava no sorteio automático. Por
  isso ele vem na frente: "HBO Max · TV da sala" e, no sorteio, "HBO Max · Depois: …". Da TV que não diz em que aplicativo está, é o que
  ela recebeu para abrir.
- 02/01/2027, da lista de doze melhorias que ele pediu para aprovar ou não: "Aprovo todos do 1 até o 12". As que já estão no app:
  - a prateleira Assistindo tem o Continuar, com o episódio da vez ou o ponto do filme: num toque, sem passar pela ficha, ele abre na TV,
    como no Vamos assistir, e o Cancelar, no rodapé, desfaz o toque sem querer. Sem o ajudante, abre no streaming do celular. Com a TV já
    nele, a plaquinha diz isso;
  - a etiqueta FILME ou SÉRIE fica na beirada de cima da capa, com mais da metade para fora: dentro dela, tampava o nome do título;
  - o letreiro da tela inicial é pequeno, para caber mais prateleira na primeira tela. O das outras e o da entrada continuam grandes;
  - do que o título trata e o trailer ficam no alto da ficha: o gênero, o começo da história, com o Ler tudo, e o botão do trailer em cima
    da imagem, que diz quando só sabe buscar por ele;
  - o que vai sair do streaming tem o último dia na capa ("Até 28/02", numa fita rosa) e na linha dele no Onde assistir, a partir de dois
    meses antes, e no sorteio. No último mês, ele aparece também na prateleira Saindo do ar da tela inicial, o primeiro a sair na frente.
    O aviso no celular vem uma vez com dias de sobra (uma semana no filme, um mês na série) e outra no último dia, e junta os que houver.
    O título que continua noutro streaming da pessoa não sai: ele só conta como de saída quando acaba em todos;
  - os filtros do Sortear ficam num botão só, que diz quais estão valendo ("Filmes · Anos 90 · Só nos meus streamings") e acende quando
    algum deixa títulos de fora. O toque abre a folha com todos, que conta quantos sobram a cada escolha e tem o Tirar os filtros;
  - na ficha, cada streaming diz se o título é "Dublado" ou "Só legendado", quando a API dos links sabe; no que já foi feito em português,
    nada. O Sortear ganha o filtro "Só dublados", em que os feitos em português também entram. Numa franquia, vale o som do que ele manda
    ver antes: a continuação dublada de um só legendado não sai. Na lista, ele diz quantos ficam de fora por não se saber; no catálogo,
    pergunta na hora pelo que saiu, no máximo quatro vezes por sorteio. Do que só está no Claro tv+, no NetMovies ou no YouTube, que a API
    não cobre, não dá para saber;
  - a lupa entende o nome de quem faz os filmes. "Jim Carrey" ou "Tarantino" traz os trabalhos dele: primeiro os da lista e os dos
    streamings da pessoa, e no fim os que não estão em nenhum. Com uma ou duas letras erradas, também serve, e "filmes do Tarantino" e
    "séries com Wagner Moura" já dizem o tipo. A visita de um ou dois episódios, a entrevista e a cena de arquivo não contam como
    trabalho. O texto que é mais nome de título, como "Elvis", traz os títulos, com as pessoas de mesmo nome a um toque; o que vem do
    Compartilhar é sempre o nome de um título;
  - do que vai para Já vi, o app pergunta se ele gostou: num recado da tela inicial e, quando quem marcou foi o ajudante, no aviso do
    celular. É só do último que ele viu, por três dias, e a resposta ou o X encerram: marcar vários de uma vez não vira um questionário.
    O Gostei e o Não gostei ficam também na ficha do que ele viu ou começou. As sugestões saem primeiro do que ele gostou e fogem do que
    se parece com o que não gostou. O sorteio não muda: quem escolheu o que está na lista foi ele;
  - da versão 22 do ajudante em diante, o cartão de cada TV abre o controle remoto inteiro dela, para quando o de verdade some: ligar e
    desligar, as setas em volta do OK, voltar, início, o volume e as teclas do vídeo, numa tela só. Com o dedo parado, as setas e o volume
    se repetem, e os botões de volume do celular mexem no da TV. O Fire TV não tem volume, que é da TV em que ele está: aí quem mexe é o
    infravermelho do celular, como no controle do próprio Fire TV. A marca da TV, o Fire TV às vezes sabe; quando não, a pessoa toca nas da
    lista até o volume subir, e a que valeu fica guardada. A LG desligada só volta pelo botão dela, e por isso não tem o controle.
- No mesmo dia: "e como faria no caso do programa q foi visto mas q não era eu q estava vendo a tv cadastrada". O Não sou eu, no cartão e
  nas notificações, resolve o que está passando, e o Não era eu, o que já foi marcado. Para a TV que mais gente usa, da versão 22 do
  ajudante em diante, os ajustes de cada uma têm a chave Perguntar antes de marcar, desligada de início. Com ela, o que passa ali só vai
  para Já vi depois de ele dizer que era ele, na hora ou no fim. O que ele mesmo põe pelo Vamos assistir continua marcando sozinho, com os
  episódios seguintes, e o Sou eu vale até o título mudar. Quem toca em Não sou eu fica sabendo dela no cartão.

## Onde fica cada coisa

- `servidor/index.js`: o Worker. Guarda a lista, confere a senha e pergunta ao TMDB e à API dos links diretos com as chaves,
  que nunca vão ao celular.
- `servidor/avisos.js`: os avisos no celular. Guarda o que cada aparelho foi ver e a que horas acaba, e o relógio do Worker, que
  bate a cada minuto, manda a pergunta. Sabe também que celulares querem ouvir dos episódios novos e do que chegou.
- `servidor/episodios_novos.js`: a conferência diária das séries que ainda podem ter episódio, uma a cada batida do relógio, a
  partir das 10h de Brasília, e de novo às 22h a que solta à noite o do dia: o que saiu entra na lista, e, se não havia mais nada
  dela para ver, o celular avisa.
- `servidor/conferencia.js`: a conferência diária da lista inteira, um título a cada batida, a partir das 3h: a ficha nova, em que
  streamings ele está hoje e, às 10h, o aviso do que chegou aos da pessoa.
- `servidor/saidas.js`: até quando cada título da lista fica no que a pessoa assina, e se lá ele está em português, pela API dos links: um a
  cada batida, do meio-dia em diante. Depois das dez, o aviso do que está para sair.
- `servidor/cota.js`: a conta das perguntas feitas à API dos links, por dia, e se sobram poucas no mês.
- `servidor/claro.js`: a página de um título no Claro tv+ e o que ele pede à parte lá, pela busca do site. O que foi achado fica na tabela
  `do_claro` até vencer, e o relógio o põe nos títulos da lista, um por minuto.
- `servidor/lista.js`: um título da lista mexido pelo próprio servidor, sem passar por cima do que a pessoa fez nele.
- `servidor/ajudante.js`: o ajudante que olha as TVs, pelo lado de quem sabe das coisas: o que a pessoa foi ver, o que responder
  a cada olhada e os avisos que ele mostra.
- `servidor/entrega.js`: pôr na TV o que ela mandou abrir, no Vamos assistir e na mistura: o endereço que espera uma TV, quando ele vai a
  ela, se ela acorda para o receber e como se sabe que já chegou a ele.
- `servidor/lg.js`: a LG. Quando fotografar a tela dela e o que as fotos juntas dizem: o que passa, se o vídeo começou, se está em pausa e
  se a pessoa saiu dele. E, no Vamos assistir, os pedidos que o ajudante faz a ela e os jeitos de mandar o endereço a cada aplicativo, um
  depois do outro, com o que já serviu.
- `servidor/mistura.js`: o Sorteio automático na TV, que no código é a mistura: a fila que o app sorteou, a hora de abrir o seguinte e o
  que fazer quando a pessoa sai no meio. O `vendo.js`, que ela e o ajudante dividem, guarda e encerra o que está sendo visto.
- `servidor/tv.js`, `contagem.js` e `marcas.js`: as três partes dele. O que uma TV conta, e em que streaming e título ela está (fica
  guardado no banco, em `tv-contou` e `tv-cru`, nos `segredos`, para aprender como cada aplicativo dela fala); quanto do que a
  pessoa foi ver já passou; e o que ele marca na lista, com o Desfazer.
- `servidor/como_esta.js`: como está, em palavras, o que ele acompanha e cada TV: o aviso que fica no celular, a ficha do título e o
  cartão de cada TV na tela dele.
- `servidor/controle.js`: as teclas do controle da TV, no aviso e no cartão, o que vale na que não conta se está em pausa, e o botão Ver
  em tempo real, com os passos para a pessoa ligar a depuração da Google TV e o que dizer conforme o que acontecer.
- `servidor/no_alto.js`: o controle da TV no alto das notificações do celular, da versão 21 do ajudante em diante: de que TV ele é, o que
  mostra, se a pessoa o tirou dali e de quanto em quanto tempo olhar só por causa dele.
- `servidor/infravermelho.js`: o volume da TV em que um Fire TV está encaixado: os toques do infravermelho de cada marca, com a fonte dos
  códigos, e qual delas a TV parece ser. Marca nova entra aqui, sem outra versão do ajudante.
- `servidor/desligar.js`: o timer que desliga a TV, também da 21 em diante: as opções no cartão dela, quando mandar o celular desligá-la e o
  que dizer antes e depois. O de cada TV fica na gaveta `desligar` dos `segredos`.
- `servidor/a_fundo.js`: o aplicativo da Fire TV, ou da Google TV com a depuração ligada, que não conta o que toca. O que o ajudante deve
  ler nele e o que se tira disso; no que conta o ponto, mas não de quanto é o vídeo, a tela em pausa o diz. As leituras ficam na tabela
  `leituras`, para aprender como cada aplicativo se mostra, com o que ela respondeu quando se quis abrir um episódio nela: na linha
  `abrir em <site>`, o aplicativo que o abriu ou os endereços que o do streaming abre. E, na linha `depuração de <TV>`, o que a Google TV
  disse quando a pessoa ligou a leitura: a marca, o modelo e os aplicativos que tem, ou por que não deu. Na `desligar de <TV>`, o que ela
  respondeu ao timer.
- `servidor/foto.js`: a TV que nunca conta o que toca, como a LG. O nome sai de uma foto da tela dela: a IA copia o que está escrito, e
  este código, com o que o `a_fundo.js` sabe de nomes e tempos na tela, acha o título da lista e o ponto. Na foto que o servidor pede
  sozinho, ele diz também em que parte do streaming a TV está: o perfil, o menu, a página de um título ou o vídeo. A foto não fica
  guardada; o que estava escrito nela, sim, nas `leituras`, menos a legenda.
- `servidor/achar.js`, `quem_via.js` e `perguntas.js`: o que passa na TV sem ela ter avisado. Que título da lista é aquele, e se é com
  certeza ele, que já conta como dela, ou se é preciso perguntar; o que fica guardado até ela dizer que era ela, com o ponto em que parou
  em cada um; e as perguntas e o Não sou eu, no aviso do celular, no cartão da TV e no app, com o que cada resposta faz. As horas que ela
  lê saem do `brasilia.js`.
- `servidor/top10.js`: o Top 10 que cada streaming publica, pela API dos links, com o nome e a capa do TMDB. Fica guardado por quase um dia.
- `servidor/sinopses.js`: a sinopse em português do título que o TMDB só tem em inglês. Pede à IA da Cloudflare, confere o que ela
  escreveu e guarda, com o endereço do artigo.
- `servidor/ia.js`: o pedido à IA da Cloudflare, o mesmo para a sinopse e para a foto da TV.
- `servidor/arquivos.js`: entrega os arquivos de `publico/`, que vão dentro do Worker, e diz de que sites a página pode puxar algo.
- `publico/app.js`: o arranque, a escolha entre os dois jeitos de abrir e as rotas.
- `publico/js/`:
  - `nucleo.js`: a lista na memória e o que acontece quando se mexe nela. As telas só falam com ele.
  - `guarda.js`: onde a lista fica (celular e internet, ou banco do artifact). Na ordem de cada título, quem também está na lista vai
    só como um número, e volta inteiro.
  - `tmdb.js` e `claude.js`: de onde vêm os dados. Os dois entregam o título no mesmo formato. O que o TMDB não tem em português e só tem
    em outro alfabeto, como os filmes do Doraemon, vai com o nome em inglês.
  - `ficha_nova.js`: a ficha que chega por cima da que estava na lista, sem perder o que é da pessoa, e se o título chegou a um streaming
    dela. É a mesma conta no app e no servidor.
  - `em_portugues.js`: os nomes e as sinopses escritos para o app, dos títulos que o TMDB só tem em outra língua. O
    `ferramentas/em_portugues.mjs` diz quais da lista ainda faltam e põe os novos na tabela do fim do arquivo, cada um no lugar.
  - `wikipedia.js`: a sinopse em português dos outros, por este lado: acha o artigo do título e separa o trecho que vai à IA. O `nucleo.js`
    as procura para a lista inteira, uma por vez, e o `coletanea.js` diz o que é o DVD que só junta episódios e, de quem não tem sinopse
    nenhuma, a frase com o que se sabe.
  - `servicos.js` e `paginas.js`: os streamings, como é a página de um título em cada um e as que já foram conferidas.
    As que faltam, o `nucleo.js` procura: pelo Claude ou, no app instalado, pelo Wikidata e, o que ele não tem, pelos links
    diretos.
  - `saga.js`: a ordem de assistir de uma história contada em filmes, séries e desenhos. Primeiro pela tabela do `franquias.js`, que
    conhece o que estreia até o dia do `TABELA_ATE`: o que uma franquia ganhar depois entra pelo nome e pela produtora, menos nas que
    têm outras versões, em que os dois não dizem de qual delas é o novo. Escrito na tabela, ele vai para o lugar certo, com a marca certa;
    para os animes, pelo nome original, que começa sempre igual (`anime.js`); para o resto, pelo nome, pela coleção e pelo elenco:
    os mesmos atores nos mesmos papéis continuam a história, e os mesmos personagens com outros atores a contam de novo. O
    `item_tmdb.js` lê o que o TMDB responde, para os três, e o `ordem_na_tela.js` faz as duas prateleiras da ficha, Na ordem e Outras
    versões.
  - `filtros_do_sorteio.js`: o botão dos filtros do Sortear e a folha que ele abre.
  - `por_streaming.js`: o que só a API dos links sabe do título em cada streaming: até quando ele fica lá e se há português.
  - `filtros.js`: filtro, ordem, gosto e sorteio, o que falta ver antes de um título, e o que as pesquisas do Claude já acharam
    para cada escolha.
  - `gosto.js`: do que a pessoa gostou: quando perguntar e de que títulos saem as sugestões.
  - `topicos.js` e `topicos_na_tela.js`: os grupos que a pessoa faz dentro da lista. O nome fica em cada título e, para o vazio não
    sumir, nos ajustes; a fila deles aparece na tela inicial, na estante, no sorteio e na ficha.
  - `busca.js`: a lupa, a mesma na tela inicial e nos catálogos. Dentro do Claude, a procura vem em duas partes: os nomes na
    frente e o onde depois; o que a pessoa pôs na lista antes do onde chegar, o `nucleo.js` pergunta depois.
  - `recorte.js` e `recorte_na_tela.js`: a lupa quando o texto é um pedaço do catálogo, e não um nome. O primeiro lê a época, o gênero, o
    tipo e o streaming; o segundo os procura, com um grupo para cada lugar.
  - `pessoas.js`: a lupa quando o texto é o nome de quem faz os filmes: de quem ele é, também com uma letra errada, e quais são os
    trabalhos dele. Quem os mostra é o `recorte_na_tela.js`.
  - `tela_*.js`, `ficha.js`, `porta.js`: as telas. A inicial (`tela_lista.js`) junta a lupa, as prateleiras, o Top 10 de cada streaming
    (`top10_na_tela.js`) e as sugestões (`sugestoes.js`); a lista inteira, com os filtros, é a estante (`tela_estante.js`).
  - `pecas.js`, `capa.js`, `streamings.js`, `trilho.js` e `por_cima.js`: o que as telas dividem, como o letreiro, a prateleira, a
    caixinha, a fila dos streamings e a lista que se abre por cima da tela para escolher.
  - `episodios.js` e `ficha_episodios.js`: os episódios de cada série, qual é o próximo e a parte deles na ficha.
  - `vendo.js`, `pergunta.js` e `o_que_viu.js`: o que a pessoa foi ver e a que horas acaba; a pergunta de quando ela volta, e a do
    que passou na TV; e as telas onde ela conta o que viu num streaming que ficou aberto, o que está vendo nele e em que ponto está.
  - `continuar.js`: a caixinha do que ela está assistindo, com o Continuar.
  - `na_tv.js` e `abrir_na_tv.js`: o que está na TV, nas telas do app: como vai a conta, a pergunta de se é ela, com o que cada resposta
    faz, e o botão de quem vai ver nela, que com o ajudante é o Vamos assistir. O segundo acha o que ela abre: o streaming e o endereço.
  - `mistura.js` e `mistura_na_tela.js`: o Sorteio automático na TV, que no código é a mistura: que séries a TV pode passar uma atrás da
    outra, por que as outras ficam de fora, e o sorteio da fila, com o endereço de cada episódio. O segundo tem a chave que o liga e
    desliga, a mesma em toda tela, e a tela das séries que entram.
  - `episodio_aleatorio.js`: o episódio que sai no sorteio com a chave ligada, e onde ele abre.
  - `instalar.js`: o convite para pôr o app na tela do celular, com o botão que o Chrome deixa ou, no iPhone, onde tocar.
  - `avisos.js`: os avisos no celular, por este lado: ligar, desligar, contar ao servidor o que ela foi ver e usar as respostas.
  - `ajudante.js`: o ajudante, por este lado: ligar, chamar no Vamos assistir, mostrar como vai e levar as respostas dela.
  - `versao_nova.js`: a página aberta que passa sozinha para a versão que acabou de sair, sem esperar fechar e abrir.
  - `originais.js`: as capas originais da versão do Claude, e o nome do Brasil para a obra que veio com o de Portugal.
- `publico/sw.js`: o funcionamento sem internet, e quem mostra o aviso e recebe o toque nele com o app fechado.
- `ajudante/`: o aplicativo de Android, em Java, sem o Android Studio: o `montar.sh` o monta em segundos. Só olha as TVs, conta ao
  servidor e mostra os avisos que vêm prontos de lá, para quase nada exigir uma versão nova dele. Quando há uma, a
  `Atualizacao.java` a busca no servidor e pede ao Android que a ponha no lugar da antiga. Quem acha as TVs da casa é a `Procura.java`: ela
  pergunta na rede, bate na porta delas em cada endereço e reconhece o Fire TV que ainda está com a depuração desligada, para a tela dizer
  como ligar. O que cada procura viu fica, só em números, na gaveta `tv-procuras`, nos `segredos`. Cada marca de TV é uma classe em `tv/`,
  que diz o que ela conta: todas, o aplicativo da frente; a LG, também se ele toca, e a foto da tela; a Google TV e a Fire TV, também o
  título, a pausa e o ponto, nos streamings que os dizem. E, de hora em hora, em qual Wi-Fi está; da que não diz, como a Samsung, vale o do
  celular, que o Android conta a quem tem a permissão de localização (`Wifi.java`). A `Android.java` é o que essas duas têm em comum: a TV
  vista pela depuração da rede, na porta 5555, só com os comandos que já vêm nela. A Google TV só fala por ela depois que a pessoa a liga;
  antes disso, e quando ela não atende, valem o controle e o Cast.
  Nos streamings que não dizem o título, a `AFundo.java` lê nas duas o som, as partes do aplicativo e o que está escrito na tela dele.
  Todas recebem o pausar e o play e se desligam na hora do timer, cada uma do seu jeito. Essas duas também acordam e abrem um episódio
  pelo endereço dele: a Google TV o recebe pelo controle; na Fire TV, o ajudante pergunta que aplicativos o abrem, sem os navegadores, e
  manda abrir nele. Na LG, ele faz os pedidos que o servidor escreve, de uma lista curta que ele mesmo confere. Na tela do ajudante
  (`Tela.java`), cada TV é um `Cartao.java`, que mostra o que o servidor manda, e o `Cartoes.java` os separa, as de perto e as outras. O
  `Olheiro.java` é o serviço que olha as TVs com ela fechada, enquanto há o que acompanhar ou o controle no alto das notificações, que é o
  do `Controle.java`: para o Android, um tocador de música, com as teclas da TV. O controle remoto inteiro é o `ControleRemoto.java`: a
  conversa com a TV fica aberta enquanto ele está à vista (`tv/Toques.java`), para cada toque chegar na hora, e o volume da TV em que um
  Fire TV está vai pelo `Volume.java`, o infravermelho do celular. O `quero_ver_ajudante.yml`, no GitHub, confere a Google
  TV com uma TV e um celular emulados, e a Fire TV com a depuração de um Android emulado; a LG e a Samsung, só com TVs de mentira escritas
  pelo protocolo delas. O `quero_ver_menus_da_tv.yml` anda pelos menus de TVs emuladas, em português, e confere cada nome que os passos do
  Ver em tempo real dizem. Em `pronto/` fica a versão assinada, a que vai para os celulares.
- `ferramentas/`: o carimbo da versão, o pacote da Cloudflare (`empacotar.mjs`), a versão nova do ajudante (`ajudante.mjs`), a
  pasta da versão do Claude e os ícones.

## Mexer e conferir

```bash
npm test                             # tudo, em menos de um minuto; sem internet e sem chave
npm run ver                          # abre em http://localhost:8787, com um TMDB de mentira
npm run carimbar                     # depois de mexer em publico/: sem isso o celular segue na versão antiga
node ferramentas/para_o_claude.mjs PASTA   # a pasta para publicar a versão do Claude
```

No `npm run ver`, a chave do TMDB é `chave-de-mentira-para-o-teste`, e a dos links diretos, `chave-de-mentira-dos-links-diretos`.

## Atualizar a versão do Claude

É o artifact "Quero Ver", privado, na conta do Rafael. Montar a pasta com o `para_o_claude.mjs`, publicar por cima só os
arquivos que mudaram e manter as permissões dele: `db` (a lista), `sample` com `webSearch` (a pesquisa) e `ui` com
`claims: "all"` (sem a barra do Claude em cima do app). O banco não muda com a página: a lista de quem já usa continua lá,
então os campos guardados (`publico/js/titulo.js`) nunca mudam de nome.

A pasta `capas/` fica só no artifact, porque o repositório é público e os cartazes têm dono. Para pôr outra capa: o arquivo
(o cartaz do TMDB em português, no tamanho `w342`) e, no `capas/lista.json`, uma linha assim, com o nome do Brasil na frente:

```json
{"tipo": "filme", "nomes": ["Duna", "Dune"], "ano": 2021, "arquivo": "filme-dune-2021.jpg"}
```

## De onde tirar dado novo

O site do TMDB (`www.themoviedb.org`) fecha as páginas dele aos robôs de IA, e o da HBO Max recusa a leitura automática
(vistos em 25/12/2026). Então capa, nome e ano novos saem da API oficial do TMDB, com a chave do Rafael, e nunca das páginas
do site; e o fim do endereço de um título, no `paginas.js`, da pesquisa na web ou do próprio endereço, copiado por alguém.
Nesse dia, o `paginas.js` tinha 226 páginas, 213 delas da HBO Max.

Os links diretos vêm da [Streaming Availability API](https://docs.movieofthenight.com/), do Movie of the Night, que sabe a página de cada
título na HBO Max, Netflix, Prime Video, Disney+, Globoplay, Crunchyroll, Mercado Play, Pluto TV e outros do Brasil, e onde ele está de
graça. Sem dizer o país na pergunta, a mesma consulta traz todos, e a página que falta no Brasil sai deles: o código do título é igual em
todo lugar na HBO Max, Netflix, Prime Video, Disney+, Apple TV, Paramount+, Plex e Mercado Play, e cada país tem o seu só na Pluto TV
(conferido em 01/01/2027, nas respostas inteiras da documentação). A resposta mais pesada, a de um filme que está em 68 países, tem 600 KB e
gasta 3 ms do processador do Worker, 7 na primeira vez, dos 10 do plano grátis. A dos episódios seria grande demais assim, e continua só com
o Brasil. Do título que o TMDB não acha no Brasil, vale também a assinatura que ela diz: nos 37 títulos já perguntados em 25/12/2026, as 39
que ela disse eram as mesmas do TMDB. O plano grátis dá mil consultas por mês, sem cobrar o que passar, e deixa guardar as respostas: por
isso o servidor pergunta uma vez por título, só dos que a pessoa quer ver ou abre, e guarda por um mês (na tabela `links`), ou até o dia em
que um lugar grátis dela sai. Quem diz quando um título chega a um streaming é o TMDB, que não gasta consulta. Dela só se pergunta de novo
antes o que ninguém mais sabe: em 7 dias, a página que falta (4, no que acabou de estrear) e se continua lá o que o TMDB não acha no Brasil.
Os endereços dos episódios ficam no navegador por 7 dias ou, da série que acabou, por um mês. Com os 407 títulos da lista em 27/12/2026,
isso dá umas 500 consultas por mês, contra umas 2.000 de quando o título que não está em lugar nenhum era perguntado a cada 4 dias; com mais
de 500 títulos guardados, os prazos crescem com eles. Com as consultas do mês acabadas, vale o que já está guardado. Na HBO Max, a tabela e
o Wikidata sozinhos sabem a página de 143 dos 1.873 filmes e de 102 das 1.769 séries (contados em 25/12/2026).

A mesma resposta diz o último dia do título em cada streaming (`expiresOn`) e as línguas do som e da legenda. Na HBO Max, a data vem até
meses antes, às 23h59 de Brasília; a Crunchyroll diz o ano 9998, que é nunca; e a Pluto TV e o Globoplay não dizem nada (datas de 490
títulos, lidas em 02/01/2027). Como ela muda quando o streaming renova, o servidor pergunta de novo, uma vez por mês, pelos títulos da lista
que estão no que a pessoa assina (uns 120 dos 418 daquele dia) e, toda semana, pelos que saem no mês. Cada pergunta
feita à API, de qualquer parte do app, entra na conta do dia (`servidor/cota.js`). Com 800 nos últimos 30 dias, o servidor só pergunta
pelos que saem no mês, o Top 10 mostra a lista que já tem, e o Só dublados some do sorteio dos streamings: o resto fica para o Abrir e a TV.

O Top 10 sai da mesma API: uma consulta por streaming traz a lista dos filmes e a das séries, na ordem que ele publica. No Brasil, pela
[lista dela](https://docs.movieofthenight.com/guide/countries-and-services), publicam a Netflix, o Prime Video, a HBO Max, o Disney+, a
Apple TV, a Crunchyroll, o Globoplay e o Paramount+; o Claro tv+ e o NetMovies ela não cobre. Algum dos dez pode não vir, quando a API não o
reconhece. Cada lista só é pedida quando alguém olha, no máximo uma vez a cada 20 horas: olhando todo dia, são umas 110 consultas por mês
nos três que o Rafael assina e umas 290 nos oito. A resposta tem uns 380 KB e gasta 1 ms do processador, 5 na primeira vez.

As páginas do Claro tv+ saem da busca do site dele, que responde a qualquer visitante. O `robots.txt` de lá não fecha nada aos robôs e pede
5 segundos entre um pedido e outro, e os termos de uso não falam deles (vistos em 01/01/2027). São dois pedidos por título, o da busca e o
das fichas do que ela achou, e, no filme, mais um, para o prazo das versões dele. Só o endereço e o que ele pede ficam guardados, por um mês
ou até a página vencer; a que não existe, por uma semana. O relógio cuida de um título por minuto e, sem nada a fazer, olha a lista de novo
em 15. Fora dela, só se pergunta pelo título que a pessoa abriu ou que saiu no sorteio, um de cada vez. De vez em quando o site recusa um
pedido do Worker (403), que sai de um endereço dividido com os Workers dos outros, e aceita o seguinte: o relógio volta em 5 minutos, e em 5
a mais a cada recusa seguida. O porquê fica na gaveta `claro`, nos `segredos`. A busca pede os parâmetros também num cabeçalho, o
`x-querystring`, mostra o nome às vezes em inglês e às vezes chama um filme de série; o nome certo, o tipo, o ano e os canais estão nas
fichas, e o prazo, nos detalhes delas. Dos 18 títulos de uma lista de verdade, ela achou 16, e os outros
dois, que lá têm outro nome ou não aparecem na busca, são pedidos pelo número (`PELO_NUMERO`). O site aponta o aplicativo do Claro no
Android como o dono desses endereços (`/.well-known/assetlinks.json`), e, no celular com ele, o endereço abre a página do título.

O que cada título pede está nos canais da ficha. Vem para todos o que é `isFree`, o canal Claro Video. Dos que passam na TV (`hasLive`), HBO,
Telecine, Premiere e Combate são [vendidos à parte](https://www.claro.com.br/now/), e os outros contam como do pacote, que muda de plano
para plano. Os que só existem no site, como Looke, Darkflix, Universal+ e Belas Artes A La Carte, também se pagam à parte, e, sem canal
nenhum, só há a loja. De 14 títulos ao acaso dos que o TMDB põe na assinatura do Claro, 2 vinham no plano, 7 eram de um canal à parte, 3 só
se alugavam, e 2 a busca não achou (01/01/2027). Por isso o sorteio dos streamings espera a resposta de até 3 títulos, uns 2 segundos cada
um, e o que o site não respondeu sai como o TMDB diz. A ordem da franquia é perguntada ao mesmo tempo, e quem não dá para ver lá dá a vez a
outro sem esperar por ela. A tabela `no_claro`, a de antes de se guardar o que cada um pede, ficou no banco sem uso.

A sinopse em português: os [termos do TMDB](https://themoviedb.org/api-terms-of-use) guardam para ele as traduções e o uso dos
textos dele com IA. Então nenhum texto do TMDB vai à IA, nem o nome do título: só o trecho de um artigo da Wikipédia, que o
celular acha pelo Wikidata e que é CC BY-SA, com o crédito e a licença na ficha. O Wikidata acha a obra pelo número dela no TMDB ou
no IMDb e, sem eles, pelo nome, com uma prova: a obra de mesmo nome e mesmo ano ou, no título que adapta um livro ou quadrinhos, a
de mesmo nome e mesmo autor. Os artigos são lidos em sete línguas, o português primeiro. Da história vai só o começo, para o final não
chegar nem à IA. Quem escreve é o Gemma, na [Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/), que
gasta de 3 a 6 neurons por sinopse. A conta grátis tem 10 mil por dia, e passar deles só dá erro. Medido em 26/12/2026: entre os
títulos que estão nos streamings do Brasil, faltava a sinopse daqui em 39 de 180 séries antigas dos Estados Unidos, em 17 de 480
séries e em 3 de 480 filmes populares. De cada 4, 3 têm a de Portugal ou um artigo. Medido em 27/12/2026 numa lista de verdade, com
desenhos antigos e DVDs: dos 81 títulos sem sinopse, 23 têm um artigo em alguma das sete línguas (11 pelo número), 26 são coletâneas
de episódios e 32 ficam sem.

O Gemma foi escolhido com textos de obras inventadas para o teste. Em 16 trechos em inglês, cheios de parentes e de nomes que não
dizem se é homem ou mulher, um terceiro modelo não achou erro nas 16 sinopses dele, e achou em 7 das do Qwen 3.8, que recusou 5 com
história. O Mistral recusou 3 de 7. Pedir que ele confira a própria resposta não melhorou, e deixá-lo pensar antes levou até um
minuto. O ponto fraco é a frase invertida em português, em que ele ainda troca quem fez o quê. Com trechos inventados em francês,
espanhol, italiano, alemão e japonês, as sinopses saíram certas e em português (27/12/2026). Falta ver como se sai com os
artigos de verdade, que só o celular lê: o que ele escreveu está na tabela `sinopses` do banco.

Antes do Gemma vem o que já está escrito no `em_portugues.js`: em 27/12/2026, 730 títulos, os das franquias da tabela que o TMDB só tem
em outra língua e outros avulsos. Cada nome é o usado no Brasil, quando existe, ou uma tradução fiel. O que é igual nas duas línguas
fica como está. Cada sinopse foi escrita com o que outras páginas contam da obra, sem o final e sem frase que envelheça.

Na foto da tela da TV, os termos do TMDB valem do mesmo jeito: o Gemma só copia o que está escrito nela, sem saber de nada da lista.
Em 10 telas desenhadas para o teste, com títulos inventados, copiou tudo certo nas 10, em 0,5 a 1,8 segundo e de 3 a 5 neurons cada
(27/12/2026). Na LG de verdade, com a HBO Max (27/12/2026), a foto não veio preta. Em pausa, ele leu o nome, o episódio, o que já passou e
o que falta; com o vídeo tocando, sem os controles, não há nada escrito; e na entrada ficam o cartaz de um título e o Assistir agora, que
não são o vídeo. O que ele leu em cada aplicativo, ou o porquê de não ter foto, está na tabela `leituras`. As fotos de um dia param em
1.400, para a cota grátis dar também para as sinopses.

Na LG, cada aplicativo recebe o endereço num campo que ele mesmo escolhe, e só a Netflix e o YouTube são conhecidos: o
[guia da LG](https://res.cloudinary.com/dcsdn4mzr/image/upload/v1720500015/webOS-TV/assets/Dev%20Guide/webOS_TV_Deep_Linking_Development_Guide_v2.3_zlu4op.pdf)
deixa isso com o streaming, e nenhum outro diz como faz. A própria TV conta em que campos cada aplicativo o recebe (`deeplinkingParams`,
no `listApps`), mas não como ele deve vir escrito. Por isso o `lg.js` o manda de vários jeitos, um por vez, primeiro o endereço que abre
tocando e, no meio, o da página, e a foto da tela diz qual serviu: fica na gaveta `lg`, nos `segredos`. O que a TV respondeu a cada um
está nas `leituras`, nas linhas `abrir em <aplicativo>, <endereço> <jeito>`. Na HBO Max de verdade, o endereço do vídeo inteiro abriu o
aplicativo, passou pela escolha do perfil e parou na página inicial (28/12/2026). O campo dela é o `contentTarget`.

A Google TV dizia o aplicativo da tela pelo mesmo caminho do controle remoto. Desde a versão 7.1 do serviço dele, ela dá sempre o nome do
próprio serviço ([relato no Home Assistant](https://github.com/home-assistant/core/issues/199498), visto aqui em 28/12/2026), e o Cast só
fala dos aplicativos que deixam: numa TV de verdade, só o YouTube apareceu. Resta a depuração, que conta tudo o que o Android sabe do
aplicativo da frente: o nome dele e a sessão de mídia, com o título, se toca ou está em pausa e o ponto, mas não de quanto é o vídeo. O
tocador que chegou ao fim fica "parado", com o ponto no último segundo, e é assim que se sabe que acabou. Quase todas abrem a porta com a
Depuração USB ligada; umas poucas só têm a depuração por Wi-Fi, com um código, que o ajudante ainda não sabe usar. O item que se aperta 7
vezes é o Build do SO do Android TV: no da versão, que fica perto dele, abre uma brincadeira do Android. Uma marca pode trocar os nomes
dos menus, e por isso os passos do botão trazem os outros. O que cada aplicativo conta nela está na gaveta `tv-cru`, nos `segredos`.

O Fire TV com a depuração desligada ainda atende na porta 8009, a do DIAL, também dormindo, e diz quais aplicativos tem: 200 para o que
conhece e 404 para os outros ([Amazon](https://developer.amazon.com/docs/fire-tv/dial-integration.html)). O ajudante pergunta pelo
`FireTVRemote`, o que recebe o controle do celular ([pyfiretvremote](https://pypi.org/project/pyfiretvremote/)), sempre com um GET: um POST o
abriria na tela. Até 01/01/2027, isso só foi visto com TVs de mentira: o `fireTvs` da gaveta `tv-procuras` diz quantos de verdade
responderam assim. Os que vêm com o Vega OS, que não é um Android, não têm essa opção, e não há como ler o que passa neles.

Na semana da estreia de uma série, o TMDB pode ainda não saber dela no Brasil: a do Harry Potter apareceu sem streaming no dia
em que entrou na HBO Max. Por isso vale o streaming da emissora (`EMISSORAS`, no `tmdb.js`), com um aviso na ficha, até o TMDB
responder ou a semana passar. A que solta um episódio por semana continua assim enquanto a primeira temporada não acaba, por até
60 dias: senão, o Harry Potter perderia a HBO Max na véspera do terceiro episódio. Das 41 séries que as emissoras da tabela
estrearam nas três semanas até 25/12/2026, o TMDB sabia de 26 no Brasil, e todas estavam no streaming da emissora. As outras 15
eram quase todas séries locais, já em vários países e não aqui: com 10 países ou mais na resposta, a emissora não conta. E, das
15 que seguiam na primeira temporada depois da semana da estreia, o TMDB sabia de 11 no Brasil, também todas na emissora;
caladas, só duas, com mais de 60 dias.

Com o filme é igual: em 25/12/2026, um que estreava nesse dia na Netflix ainda não tinha streaming em país nenhum, mas as datas
de lançamento já traziam "Netflix" anotado. Então vale o nome anotado na data do Brasil, na semana dela ou enquanto o TMDB não
souber de quase país nenhum; e, na semana da estreia do filme, o anotado nos outros países, quando dois ou mais dizem o mesmo
(`anotadosNoLancamento`, no `tmdb.js`). De 491 filmes que saíram em casa nos três meses até esse dia, a anotação do Brasil
acertou 110 de 111 em que dava para conferir. A dos outros países errou 5 de 32, e nesses o TMDB já respondia por mais de 20.

E o TMDB só passa um episódio de "próximo" a "último que saiu" no dia seguinte: às 18h30 de 25/12/2026, de 301 séries (as mais
populares e as que estão no ar), 109 tinham episódio com a data do dia, e nenhum estava virado. O Rafael viu isso no Harry
Potter, com dois no ar e nenhum no app. Por isso, no dia, o app lê a temporada e conta pela data de cada episódio
(`pelasDatas`, no `tmdb.js`), com um "estreia hoje" ao lado: o TMDB não diz a hora em que o streaming os solta.

A HBO é a única que espera a noite (`NOITE_DA_HBO`): os da semana do Harry Potter saem às 22h, e os do The Pitt saíram às 22h ou
às 23h. Até lá, a capa e a ficha dizem "hoje à noite" (`quandoSai`, no `pecas.js`). A temporada que estreia conta pela data,
porque pode vir a qualquer hora: a do Harry Potter veio de madrugada, no Natal.

O episódio que sai lá fora nem sempre chega aqui no mesmo dia. O aviso promete o streaming quando ele é o da emissora
(`EMISSORAS` e `COM_STREAMING`, no `tmdb.js`) ou quando é anime, que a Crunchyroll solta junto com o Japão. Das 56 séries do Hulu
que estrearam de outubro de 2025 a dezembro de 2026, o TMDB acha 29 no Brasil, e 28 delas no Disney+; das 14 da TV Globo, acha
11, todas no Globoplay. O Hulu não vale para a semana da estreia, porque metade do que ele solta não vem para cá.

## Publicar na Cloudflare

Fica numa conta grátis só dele. O Claude publica pelo ambiente "Quero Ver (app de filmes)": é nele que estão a chave da
conta, que o proxy põe nos pedidos sem ninguém ver, e o endereço do app, na lista dos sites liberados.

- `npm run publicar` manda o servidor com os arquivos dentro, uma vez para cada pessoa: o app dele e o de quem ele convidou. O banco D1
  de cada um é criado sozinho na primeira vez, e o número dele, que o wrangler escreve no `wrangler.jsonc`, não precisa ir para o
  repositório.
- Mais uma pessoa é outra entrada no `env` do `wrangler.jsonc`: um nome curto, que vira o começo do endereço, o `BANCO` só dela e o
  `COMUM` de quem a convidou. A primeira publicação leva um `CONVITE` sorteado na hora, e o link dele vai só para ela. O plano grátis
  da conta se divide entre todos, com cinco relógios (um por app), como as mil consultas dos links por mês.
- O relógio dos avisos e dos episódios novos (`triggers`, no `wrangler.jsonc`) vai junto. Cada celular liga os avisos uma vez, e
  quem entrega é o serviço do navegador dele (no Chrome, o do Google), que recebe a mensagem cifrada, sem saber do filme. A chave
  com que o app se apresenta a esse serviço nasce sozinha no banco; sem ela, todo celular teria de ligar os avisos de novo.
- O ajudante vai junto, o de `ajudante/pronto/`, e chega sozinho aos celulares que já o têm: só publicar uma versão dele com o
  `quero_ver_ajudante.yml` verde no GitHub. Quem ainda não o tem o baixa pelo app. Mudou o `ajudante/`? O `node
  ferramentas/ajudante.mjs` monta a versão seguinte e a assina com a chave que fica no banco do app (`ajudante-chave`, nos
  `segredos`). O celular só aceita a versão nova com a mesma assinatura: sem essa chave, todos teriam de tirar o ajudante e pôr
  outro.
- A regra do Google para aplicativos de fora da Play Store: em 2027, instalar um deles num celular com os serviços do Google passa
  a exigir que quem o fez esteja registrado (a [verificação de desenvolvedor](https://developer.android.com/developer-verification/guides/faq),
  vista em 26/12/2026; no Brasil, até lá, só vale para as lojas participantes). Há uma conta grátis para até 50 aparelhos. O
  registro do ajudante é na conta do Google do Rafael: só com o sim dele, quando estiver perto.
- O convite: antes de alguém criar a senha, o app não tem dono. Por isso cada Worker tem o segredo `CONVITE` (32 letras e
  números, de 0 a 9 e de a a f, por `wrangler deploy --secrets-file`), e a senha só nasce pelo link `/#convite-<segredo>`.
  Depois dela, o convite não abre mais nada, e o celular novo entra só com a senha.
- A chave do TMDB e a dos links diretos são grátis e entram pela própria tela do app dele: a primeira, na primeira vez ou nos
  ajustes; a outra, nos ajustes. Nunca no código. Quem foi convidado as usa sem ver.

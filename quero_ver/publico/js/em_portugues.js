/**
 * O nome e a sinopse em português do que o TMDB só tem em outra língua, escritos um a um para este app (README.md, Decisões do Rafael).
 * Enchem só o que falta: quando o TMDB tem o dele, vale o dele. Não são a tradução do texto dele, que os termos da API não deixam passar
 * por uma IA: cada sinopse conta o título em palavras próprias, a partir de outras fontes.
 *
 * Na tabela, embaixo, cada título é uma entrada, na ordem do número dele no TMDB, com `f` de filme ou `s` de série: `f1 Nome | Sinopse`. Um
 * dos dois pode faltar, e a linha que começa com espaços continua a de cima. O `= Outro` depois do nome é o que o TMDB diz em português por
 * engano.
 */

import { normalizar } from "./base.js";

const ENTRADA = /^\S+(?: (?<nome>[^|=]+?))?(?: = (?<engano>[^|]+?))?(?: \| (?<sinopse>.+))?$/;

/** Quem digita um nome quer o que o TMDB acha por ele; os daqui só entram com quase o nome todo digitado, e poucos. */
const QUASE_TODO = 0.7;
const MAIS_PELO_NOME = 5;

let tabela = null;
/** As entradas da tabela pelo id que cada título tem no app: o texto ou, depois da primeira pergunta por ele, o que o texto diz. */
const entradas = () => (tabela ??= new Map(TABELA.trim().split(/\n(?! )/).map((entrada) => {
  const [numero] = entrada.split(" ", 1);
  return [`${numero[0] === "f" ? "filme" : "serie"}-${numero.slice(1)}`, entrada];
})));

/**
 * {nome, engano, sinopse} de um título que está na tabela. Só é lida a entrada de quem alguém pergunta: o servidor confere um título por
 * vez, num processo que costuma começar do zero, e ler as centenas que há gastaria metade do processador que o plano grátis lhe dá.
 */
function daTabela(id) {
  const entrada = entradas().get(id);
  if (typeof entrada !== "string") return entrada;
  const { groups } = entrada.replace(/\s+/g, " ").match(ENTRADA);
  tabela.set(id, groups);
  return groups;
}

/** O nome daqui, se o TMDB só o chama pelo original. Quem vem antes na ordem fica guardado sem o original: nele, vale sempre. */
function nomeDaqui({ id, titulo, original }) {
  const { nome, engano } = daTabela(id) || {};
  return nome && nome !== titulo && [original || titulo, engano].includes(titulo) ? nome : null;
}

/** Este título, vindo do TMDB ou da lista guardada, com o que falta dele em português: o nome, a sinopse e o nome dos que vêm antes. */
export function emPortugues(t) {
  const nome = nomeDaqui(t);
  const sinopse = (!t.sinopse || t.sinopseEmIngles) && daTabela(t.id)?.sinopse;
  const antes = t.sequencia?.antes.some(nomeDaqui) && t.sequencia.antes.map((f) => ({ ...f, titulo: nomeDaqui(f) || f.titulo }));
  if (!nome && !sinopse && !antes) return t;
  const { sinopseEmIngles, sinopseEmPortugues, semSinopseEm, ...resto } = t;
  return { ...(sinopse ? { ...resto, sinopse } : t), ...(nome && { titulo: nome }), ...(antes && { sequencia: { ...t.sequencia, antes } }) };
}

/** Se um nome tem uma palavra de outro alfabeto, que quem lê português não lê. Uma letra só no meio das outras é erro de quem digitou. */
export function naoSeLe(nome) {
  // Quase todo nome só tem as letras e os sinais de sempre: aí não é preciso olhar o alfabeto de cada uma.
  if (/^[\0-\u024f\u2000-\u206f]*$/.test(nome)) return false;
  const letras = nome.match(/\p{L}/gu) || [];
  const deFora = letras.filter((letra) => !/\p{Script=Latin}/u.test(letra));
  return deFora.length > letras.length / 2 || /((?!\p{Script=Latin})\p{L}){2}/u.test(nome);
}

/** O nome para procurar o título fora do app: o daqui pode ser só deste app, e aí quem o conhece é pelo original. */
export function nomeLaFora({ id, titulo, original }) {
  return original && titulo === daTabela(id)?.nome && !naoSeLe(original) ? original : titulo;
}

/** Os ids dos que têm um nome daqui parecido com o digitado, que o TMDB não acha por ele: todas as palavras, e quase o nome todo. */
export function achadosPeloNome(digitado) {
  const palavras = normalizar(digitado).split(" ").filter(Boolean);
  const achados = [];
  for (const id of entradas().keys()) {
    const { nome } = daTabela(id);
    const dele = normalizar(nome || "").split(" ");
    const quanto = palavras.join("").length / dele.join("").length;
    if (nome && quanto >= QUASE_TODO && palavras.every((p) => dele.some((d) => d.startsWith(p)))) achados.push([quanto, id]);
  }
  return achados.sort(([a], [b]) => b - a).slice(0, MAIS_PELO_NOME).map(([, id]) => id);
}

const TABELA = `
s588 Histórias de My Little Pony
s1010 Os Flintstones: A Hora da Comédia | Pedrita e Bam-Bam, já adolescentes, dividem o programa com Fred, Barney e as famílias, em
  histórias curtas, piadas e números musicais.
s1071 Riquinho, Scooby-Doo e Scooby-Loo | Um programa com dois desenhos: num, o Salsicha, o Scooby e o sobrinho Scooby-Loo fogem de monstros
  em histórias curtas; no outro, o Riquinho, o menino mais rico do mundo, vive aventuras com os amigos e o cachorro Dólar.
f2186 Dentro da Floresta
s2747 Prison Break: Prova de Inocência | Amber McCall tenta provar que o amigo L.J. Burrows não cometeu o crime de que o acusam, e quem
  armou tudo não quer que ela consiga. Episódios de 2 minutos, feitos para celular.
s2844 A Rocha Encantada: A Série Animada
s3357 Law & Order: O Júri | A série acompanha um julgamento do começo ao fim, dos dois lados: a promotora Tracey Kibre prepara o caso, a
  defesa também, e se vê até o que os jurados conversam a portas fechadas.
s3411 RoboCop: A Série Animada | O policial-robô patrulha a Detroit do futuro ao lado da parceira Anne Lewis, contra bandidos, máquinas
  descontroladas e o Dr. McNamara, que tem inveja do sucesso dele.
s4377 Highlander: O Corvo | A imortal Amanda, ladra há mais de mil anos, muda de vida depois que uma policial morre para salvá-la e passa a
  agir ao lado do parceiro dela, Nick Wolfe, que não confia nela nem um pouco.
s5715 Os Pistoleiros Solitários
s6575 Os Muppets Esta Noite | Os Muppets agora fazem um programa ao vivo na televisão, e a cada episódio um convidado famoso sofre com a
  bagunça dos bastidores. É a volta de O Show dos Muppets, nos anos 90.
s10085 Transformers: Cybertron
s10157 | Darkseid entra em cena, e a equipe ganha um herói novo, o Nuclear. É a temporada de 1984 dos Super Amigos.
s10158 | Oito aventuras de 1979 em que os Super Amigos enfrentam de Lex Luthor a Frankenstein, passando por um gênio da lâmpada.
s10159 | Histórias curtas com Superman, Batman, Mulher-Maravilha e Aquaman, que ganham a companhia dos Supergêmeos e de outros heróis
  convidados. É a temporada de 1977 dos Super Amigos.
s12947 Os Flintstones: O Show da Comédia | Vários desenhos num programa só: Pedrita, Bam-Bam e os amigos, os vizinhos Frankenstones, o
  Capitão Caverna, e o Fred e o Barney trabalhando de policiais.
s12978 Scooby-Doo, Scooby-Loo e Yabba-Doo | Desenhos curtos da turma: num, o Salsicha, o Scooby e o Scooby-Loo se metem com fantasmas e
  bandidos; no outro, no Velho Oeste, o Scooby-Loo e o tio Yabba-Doo ajudam o atrapalhado delegado Dusty a pôr ordem na cidade.
f13158 Aqua Teen Hunger Force Dois-Pontos O Filme para Cinemas
f13194 Highlander: Em Busca da Vingança
f13246 O Natal do Garfield | O Jon leva o Garfield e o Odie para passar o Natal na fazenda da família. O Garfield reclama de tudo, até ficar
  amigo da avó do Jon.
f13247 O Natal da Família Muppet
f14307 Garfield na Cidade | A caminho do veterinário, o Garfield cai do carro do Jon e se perde na cidade grande. Entre gangues de gatos de
  rua, ele acaba encontrando a própria família.
s15126 O Show do King Kong | O gorila gigante é amigo do menino Bobby Bond e ajuda a família dele a enfrentar monstros, robôs e um cientista
  maluco. Desenho de 1966.
s15185 As Garotas de Gotham | Arlequina, Hera Venenosa, Mulher-Gato e Batgirl são as donas da história em episódios de 2 minutos feitos para
  a internet, no traço do desenho do Batman dos anos 90.
f15718 A Aventura de Halloween do Garfield
f16486 O Espírito do Natal: Jesus contra Frosty | Quatro meninos põem uma cartola num boneco de neve, e ele ganha vida, só que assassino.
  Curta de recortes de papel feito na faculdade em 1992, de onde veio South Park.
f16487 O Espírito do Natal: Jesus contra Papai Noel | Quem é o verdadeiro dono do Natal? Jesus e o Papai Noel resolvem isso na briga, no
  meio da rua, diante de Stan, Kyle, Cartman e Kenny. O curta de 1995 que levou à série.
s17486 Scrubs: Os Internos | A interna Sunny leva uma câmera para o hospital e faz um diário em vídeo com os colegas e os médicos do Sacred
  Heart. Episódios de 4 minutos.
s18109 | Novos moradores chegam ao condomínio mais agitado de Los Angeles, e na primeira noite a dona aparece morta na piscina. Todos ali
  tinham algum motivo. Continuação da série dos anos 90.
s19553 Transformers: Vitória | Série japonesa de 1989: Star Saber, o novo líder dos Autobots, protege a Terra dos Decepticons de
  Deathsaurus, que quer energia para despertar a sua fortaleza.
f19789 My Little Pony: O Desfile da Princesa
f21767 O Natal dos Esquilos | Alvin dá a sua gaita preferida a um menino doente e não conta a ninguém. Só que ele precisa dela para tocar na
  noite de Natal, e agora tem de juntar dinheiro para comprar outra, escondido do Dave e dos irmãos.
f24926 O Ursinho Pooh e o Aniversário do Ió | O Ió está mais triste do que de costume: é aniversário dele, e ninguém se lembrou. O Pooh e o
  Leitão correm atrás de presentes.
f25400 My Little Pony: O Filme (1986) | Uma bruxa e as duas filhas soltam sobre Ponyland o Smooze, uma lama roxa que cobre tudo e deixa todo
  mundo mal-humorado. Só as pôneis borboletas, sumidas há muito tempo, podem detê-lo.
f25565 Transformers: O Início
f26540 Contos de Natal do Pernalonga
s26927 O Show do Pernalonga e do Piu-Piu | O programa das manhãs de sábado que, de 1986 a 2000, reuniu na TV americana os curtas clássicos
  do Pernalonga, do Piu-Piu, do Patolino e da turma toda.
f26988 A Turma do Pateta: Um Natal Bem Pateta | O Bafo sonha com um Natal sossegado na neve, longe do vizinho Pateta. O Pateta, claro, vai
  atrás, com todo o carinho e nenhum cuidado.
f27190 O Natal dos Muppets: Cartas para o Papai Noel
f29131 Aí Vem o Garfield | A carrocinha leva o Odie, e o Garfield, que vive maltratando o cachorro, percebe que a casa ficou sem graça. É o
  primeiro especial de TV do gato.
s29540 Zoids: Novo Século Zero | No planeta Zi, os Zoids, robôs gigantes em forma de animais, já não servem para a guerra: disputam batalhas
  como esporte. O sucateiro Bit Cloud é o único que o Liger Zero aceita como piloto, e entra para a equipe Blitz.
f31113 Está na Hora de Trocar a Lucy, Charlie Brown | Cansado de perder por causa da pior jogadora do time, Charlie Brown troca a Lucy com a
  equipe da Patty Pimentinha. Aí começa o arrependimento.
f33868 O Último Caso do Inspetor Bugiganga
f34003 Tartarugas Ninja para Sempre | As Tartarugas de 2003 encontram as de 1987, bem mais brincalhonas, e as duas turmas precisam impedir
  um Destruidor que quer acabar com todas as Tartarugas de todos os mundos.
s34599 Doctor Who: O Grito dos Shalka | Animação em seis partes, com Richard E. Grant na voz do Doutor. Ele chega a um vilarejo inglês onde
  ninguém ousa fazer barulho: debaixo da terra vivem os Shalka, alienígenas que controlam as pessoas pelo grito.
f36197 Digimon Data Squad: Poder Supremo! Modo Burst Ativado! = Digimon Savers: Kyuukyoku Power! Burst Mode Hatsudou!!
f36198 | Numa viagem de trem pelo deserto, Takuya e os amigos vão parar numa ilha que flutua entre dimensões, onde os Digimon humanos e os
  Digimon feras estão em guerra. O grupo se separa, cada parte fica com um lado, e alguém se aproveita da briga.
f36199 Digimon Tamers: O Trem Digimon Desgovernado = Digimon Tamers: Runaway Locomon
f36200 Digimon Tamers: A Batalha dos Aventureiros = Digimon Tamers: Battle of Adventurers
f36201 Digimon Adventure 02: A Vingança de Diaboromon = Digimon Adventure 02: Revenge of Diaboromon
f36540 O Ursinho Pooh e a Árvore de Mel | Com fome, o Pooh tenta de tudo para tirar o mel de uma colmeia no alto da árvore. Depois, come
  tanto na casa do Coelho que fica entalado na porta. É o primeiro curta do ursinho na Disney.
f37297 Garfield e a Vida Nova do Jon | Cansado de levar fora, o Jon se matricula num curso para quem não sabe conversar com ninguém. Lá ele
  conhece uma moça, e o Garfield teme pelo sossego da casa.
s39797 Torchwood: Rede de Mentiras | História animada em dez partes curtas, paralela à quarta temporada: depois que atiram no irmão dela,
  que vivia atrás de conspirações, Holly segue as pistas que ele deixou e chega a um segredo da Torchwood.
s39905 Toy Story: Petiscos | Cenas de até 1 minuto com o Woody, o Buzz e os outros brinquedos do Andy, feitas em 1996 para os intervalos das
  manhãs de sábado na TV americana.
f40375 É um Adeus, Charlie Brown?
f40481 O Snoopy Vai se Casar, Charlie Brown
f40482 Um Dia Você a Encontrará, Charlie Brown
f40483 Você é um Bom Esportista, Charlie Brown | Charlie Brown entra numa corrida de motocross e enfrenta a Patty Pimentinha e o misterioso
  Maravilha Mascarado, que tem focinho e rabo.
f40706 A Hora de Jimmy e Timmy | Jimmy Neutron vai parar no mundo do Timmy Turner, e o Timmy, no do Jimmy. Um acha que os padrinhos mágicos
  são só tecnologia; o outro faz um estrago com as invenções do gênio.
f40707 A Hora de Jimmy e Timmy 2: Guerra de Nerds | Jimmy e Timmy querem ir ao baile com a mesma menina, a Cindy, enquanto os vilões dos
  dois mundos se juntam contra eles.
f40708 A Hora de Jimmy e Timmy 3: Os Implicantes | Sem vilões à altura, Jimmy e Timmy inventam um só para eles e se arrependem: ele é bom
  demais no que faz.
f42180 Tsubasa Chronicle: A Princesa do País das Gaiolas = Tsubasa Chronicle: Tori Kago no Kuni no Himegimi
s43168 Naruto: Rock Lee e Seus Amigos Ninjas = Naruto SD: Rock Lee No Seishun Full Power Ninden
f44728 One Piece: A Maldição da Espada Sagrada = One Piece: The Curse of the Sacred Sword
f44729 One Piece: O Barão Omatsuri e a Ilha Secreta = One Piece: Omatsuri Danshaku to Himitsu no Shima
f44730 One Piece: O Gigante Mecânico do Castelo Karakuri = One Piece The Movie: Karakurijou no Mecha Kyohei
f44840 O Dia de Ação de Graças do Garfield | O Jon convida a veterinária Liz para o jantar de Ação de Graças e não sabe nem assar o peru.
  Pior: ela pôs o Garfield de dieta.
f45731 John Denver e os Muppets: Um Natal Juntos | O cantor John Denver e os Muppets dividem o palco num especial de Natal de 1979, com
  canções, esquetes e a história do nascimento de Jesus.
f45932 Macross 7: A Galáxia Me Chama! | Atrás de um som misterioso, Basara cai num planeta coberto de neve e é mal recebido. Só o menino
  Pedro reconhece nele o cantor da banda Fire Bomber. Nas montanhas, ele encontra Emilia, uma giganta que canta longe de todo mundo.
f46521 Tintim e o Mistério do Tosão de Ouro
f46690 Tintim e as Laranjas Azuis
f46963 O Grinch contra o Gato de Cartola | O Grinch acorda gentil, mas o espelho o convence a voltar a ser mau, e o Gato de Cartola, que só
  queria fazer um piquenique, vira a vítima do dia.
f48740 O Coiote em Queda Livre | O Coiote amarra um elástico nos pés e pula da ponte bem na hora em que o Papa-Léguas passa. O resto é
  gravidade. Curta em computação gráfica.
f48741 Medo de Voar
f48919 O Quebra-Nozes do Scooby-Doo | É Natal, e a turma ajuda as crianças de um lar a montar a peça O Quebra-Nozes. O Sr. Nickleby quer
  fechar o lugar, e, no meio dos ensaios, aparece o Fantasma do Natal Nunca. É um episódio de Os Novos Mistérios de Scooby-Doo.
f49245 O Natal do Zé Colmeia e Seus Amigos | Zé Colmeia e Catatau fogem do Parque Jellystone para a cidade grande e ajudam uma menina rica
  que vai passar o Natal sozinha. A turma toda da Hanna-Barbera vai atrás deles.
s49530 Dexter: Os Primeiros Cortes | Animação em episódios de 2 minutos sobre os primeiros anos do Dexter, quando ele ainda aprendia a
  escolher as vítimas, a se livrar delas e a não deixar rastro.
f50219 O Frangolino e o Puma | O Pete Puma entra no galinheiro atrás de uma galinha, e o Frangolino se oferece para ensinar o bobo a caçar.
f50406 A Páscoa do Pernalonga
f51330 Você é um Bom Homem, Charlie Brown | Versão em desenho do musical de teatro: um dia comum na vida do Charlie Brown, com canções da
  turma inteira.
f52207 A Noite do Grinch | Numa noite de vento azedo, o Grinch desce a montanha com uma carroça cheia de sustos para assombrar os Quem, e só
  um menino fica no caminho dele.
f52952 O Time do Charlie Brown
f52956 É um Mistério, Charlie Brown | O ninho do Woodstock sumiu, e o Snoopy, de cachimbo e boné de Sherlock Holmes, sai pela vizinhança
  interrogando todo mundo.
f54920 É Hora de Treinar, Charlie Brown | O time de beisebol do Charlie Brown vai ganhar uniformes novos, mas só se vencer o primeiro jogo
  da temporada.
f55289 Rugrats: Os Anjinhos Cresceram | Uma máquina do tempo de brincadeira leva os bebês dez anos adiante: Tommy, Chuckie e os outros já
  são pré-adolescentes, e o colar de signo da Angelica some na véspera de um show.
f55423 Sr. Incrível e Seus Amigos | Um desenho de super-herói barato, no estilo dos anos 60, com o Sr. Incrível, o Gelado e um coelho
  falante. O mais divertido é ouvir os dois heróis comentando como ficou ruim.
f55444 Que Pesadelo, Charlie Brown!
f55692 Scrat Racha o Mundo | Na hora de enterrar a noz, o Scrat abre uma rachadura que vai até o centro da Terra e acaba separando os
  continentes. Curta de A Era do Gelo.
f56127 Macross: Flash Back 2012 | No ano de 2012, a cantora Lynn Minmay se despede da Terra com um show, e a nave Megaroad-01 parte levando
  gente para outros mundos. Um musical que junta cenas da série e do filme de Macross a cenas novas.
s56933 | Histórias de poucos minutos, contadas como num livro, em que o Pooh e os amigos aprendem a dividir, a esperar a vez e a ajudar uns
  aos outros.
f57242 Alvin e os Esquilos: Festa de Ação de Graças | Especial de Ação de Graças em que os esquilos e as Esquiletes se enrolam com a peça da
  escola.
f57505 My Little Pony: A Aventura da Estrela dos Desejos | Um dragão solitário leva embora a estrela que realiza os desejos da festa de
  inverno, e as pôneis partem para trazê-la de volta.
f57524 Alvin e os Esquilos: Travessuras de Halloween | No Halloween, Alvin quer entrar num clube de monstros da escola, e as provas para ser
  aceito começam a passar da conta.
f58866 Kelly e o Clube dos Sonhos | Com medalhões mágicos, a Kelly, irmã caçula da Barbie, e duas amigas entram em sonhos de contos de
  fadas: um reino de princesas e um mundo de fadas.
f60823 O Coiote sobre Rodas | O Coiote compra da ACME um patinete elétrico rápido demais para alcançar o Papa-Léguas. Frear é que são elas.
  Curta em computação gráfica.
f60897 | A avó do Linus vem visitar a família e já avisou: desta vez, ele vai ter de largar o cobertor. A turma tenta ajudar, cada um do seu
  jeito.
s61326 Mais Uma Vez, Dick | O ator Ryan Hansen, no papel dele mesmo, resolve fazer uma série sobre o Dick, seu personagem em Veronica Mars,
  e corre atrás dos antigos colegas de elenco para convencê-los a participar.
s61513 LEGO Star Wars: As Crônicas de Yoda | Yoda e os jovens Jedi contra a nova arma dos Sith, um clone feito com a Força, em especiais
  contados com peças de LEGO e muita piada.
s61918 | A versão mexicana de Gossip Girl: numa Acapulco de mansões, iates e festas, um blog anônimo espalha os segredos dos jovens ricos
  bem na volta de Sofía López-Haro.
s61967 Mais um Verão Americano: O Primeiro Dia de Acampamento
s62576 | Loki usa pedras mágicas para dar poder a um exército de vilões, e Nick Fury chama o Homem-Aranha, o Homem de Ferro, o Hulk, o Thor
  e o Capitão América para dar conta de todos.
f62911 O Halloween do Pernalonga
s63266 Liga da Justiça: Crônicas de Deuses e Monstros | Três histórias curtas de um mundo em que Superman, Batman e Mulher-Maravilha são
  outras pessoas, e bem mais violentas. Vêm antes do filme Deuses e Monstros.
f63516 Scrat Apaixonado | O esquilo Scrat fica dividido entre a noz de sempre e a Scratita. Curta de A Era do Gelo.
f64148 | O Garfield sonha acordado que é um agente secreto e corre o mundo atrás da Banana de Bombaim, com o Odie de ajudante.
f64152 Garfield: As 9 Vidas | As nove vidas do Garfield, uma por uma, da idade das cavernas ao futuro, cada uma desenhada num estilo
  diferente.
f64154 Garfield em Hollywood | O Garfield, o Odie e o Jon entram num concurso de talentos para bichos na TV e vão a Hollywood atrás do
  prêmio e da fama.
f64168 Garfield, Detetive Particular | Num dia de chuva, o Garfield se imagina num filme policial em preto e branco: ele é o detetive Sam
  Spayed, e uma viúva o contrata para descobrir quem matou o marido dela.
f64169 Garfield no Mato | O Jon leva o Garfield e o Odie para acampar. Sem televisão e sem lasanha já seria ruim; aí o rádio avisa que uma
  pantera fugiu na região.
f64170 | O Jon compra uma viagem barata demais para uma ilha tropical, e o hotel é o que se podia esperar. Do outro lado da ilha, um povo
  que adora carros dos anos 50 tem um problema com o vulcão.
f65215 Stewie Griffin: A História Nunca Contada
f65288 Galactica: A Conquista da Terra | A Galactica enfim encontra a Terra, a de 1980, e descobre que ela não teria como se defender dos
  Cylons. Filme montado com episódios de Galactica 1980.
s65316 Buffy, a Caça-Vampiros: 8ª Temporada em Quadrinhos | A história continua de onde a série de TV parou, em quadrinhos animados: a Buffy
  comanda um exército de caça-vampiros pelo mundo, e agora quem as vê como ameaça é o governo.
s65491 Vikings: O Diário de Athelstan | O monge Athelstan escreve em segredo o que viveu entre os vikings: a captura, a amizade com Ragnar e
  a dúvida entre dois deuses. Episódios de 4 minutos.
f65584 Aquaman (2006) | Arthur Curry leva a vida entre mergulhos e encrencas numa cidade de praia da Flórida, até descobrir que nasceu em
  Atlântida e que alguém quer levá-lo de volta à força. Piloto de uma série que não foi adiante.
s65763 Novos Looney Tunes
s66287 DC Super Amigos
f67166 | O Mickey precisa de dinheiro para levar a Minnie ao Havaí e aceita um emprego com um cientista maluco. O cérebro dele vai parar num
  monstro, e o do monstro, nele.
s67316 Transformers: A Guerra dos Combiners | A guerra entre Autobots e Decepticons acabou, mas os Combiners, gigantes formados por vários
  robôs, continuam destruindo mundos. Windblade perdeu tudo por causa deles e parte para a vingança.
s68312 Legend of the Galactic Heroes: Histórias Paralelas | O que veio antes da série: a subida do jovem Reinhard e do amigo Kircheis no
  exército do Império, e o começo da carreira de Yang Wen-li, do lado da Aliança. São várias histórias, cada uma contada em alguns
  episódios.
s68350 | As pixies do mundo das Winx têm uma cidade só delas, com um poder diferente para cada talento. Os elfos, cheios de inveja, vivem
  tentando pôr as mãos nele.
s68415 | Versão cômica de RWBY, com as personagens em miniatura: esquetes sem ligação com a história, em que até os vilões têm problema de
  dia a dia.
s69088 Agentes da S.H.I.E.L.D.: Slingshot
s69353 | Stella, a passarinha cor-de-rosa, vive na Ilha Dourada com as amigas. Uma delas, a Gale, virou rainha dos porcos e quer o ovo de
  ouro só para ela.
s70933 | Episódios curtos, quase sem fala, com os três passarinhos azuis do filme: eles só querem se divertir, e os filhotes sempre aparecem
  para estragar o plano.
f71430 A Corrida de Meia-Noite de Boog e Elliot
f72185 O Ursinho Pooh e o Tigrão Também | Cansado dos pulos do Tigrão, o Coelho inventa um plano para acabar com eles. Depois, o Tigrão sobe
  numa árvore com o Guru e descobre que não sabe descer.
f72717 Os Muppets na Disney World | Em visita à família do Caco, num pântano da Flórida, os Muppets descobrem que o parque da Disney fica
  ali ao lado e entram sem pagar. Um segurança sai atrás deles.
s72895 Arrow: Corrida pelo Sangue | A polícia guardou uma amostra do sangue do Arqueiro, que pode revelar quem ele é. Felicity manda Roy
  Harper buscá-la antes do exame. História em seis partes de 2 minutos.
s73132 Mais um Verão Americano: Dez Anos Depois
f73362 Tron: O Dia Seguinte
f73450 Patolino para Presidente | O Patolino quer uma lei que deixe caçar só coelhos, nunca patos, e o Pernalonga explica a ele como
  funciona um governo. Baseado num livro de Chuck Jones.
s73481 | Continuação de Betty, a Feia: Betty agora é a presidente da Ecomoda, casada com Armando e mãe da pequena Camila, e tenta salvar ao
  mesmo tempo a empresa em crise e o casamento.
s74556 The Flash: As Crônicas do Cisco | Sozinho de madrugada nos Laboratórios S.T.A.R., Cisco melhora o uniforme do Flash quando toca o
  alarme de meta-humano. Alguém já está lá dentro, e quer uma arma feita por ele. Quatro partes de 2 minutos.
f74617 Mazinger Z contra o Grande General das Trevas | Um profeta anuncia o fim da humanidade, e logo monstros de um império escondido
  debaixo da terra atacam as grandes cidades. Koji e o Mazinger Z enfrentam um exército muito mais forte do que eles. O filme liga a série
  Mazinger Z à seguinte, Great Mazinger.
f74621 Great Mazinger contra Getter Robo | Um disco voador aparece no Japão, e as equipes dos dois robôs, que são rivais, correm para chegar
  primeiro. Dele sai Gilgilgan, um monstro que come metal e fica mais forte a cada refeição: só lutando juntos eles têm chance.
f74622 Great Mazinger contra Getter Robo G: O Grande Choque nos Céus | Novos invasores do espaço atacam a base da equipe Getter, que passa a
  lutar com um robô novo, o Getter Robo G. Ele e o Great Mazinger enfrentam Pikadron, um monstro feito de luz que engole a energia de cada
  golpe.
f74623 Grendizer, Getter Robo G e Great Mazinger: A Batalha contra o Monstro Marinho | Um monstro pré-histórico que se alimenta de petróleo
  sai do mar e vai para Tóquio. Os três super-robôs se juntam para detê-lo, e o atrapalhado Boss Borot resolve ajudar.
f75224 Tintim e Eu | Em 1971, o jovem jornalista Numa Sadoul gravou horas de conversa com Hergé, o criador do Tintim. O documentário usa
  essas fitas para mostrar como a vida e as crises do desenhista entraram nas aventuras do repórter.
s75911 Transformers: Energon | Dez anos depois de Armada, Autobots e Decepticons voltam a brigar pelo Energon, com um inimigo novo na
  disputa e robôs que se juntam dois a dois.
s77362 Homem de Ferro: Extremis
f77982 Os Feiticeiros de Waverly Place: Escola de Magia | De castigo, Alex vai passar o verão com o irmão Justin na escola de magia, que é o
  sonho dele e o pesadelo dela. Lá, um professor está de olho nos poderes dos dois.
f78491 John Denver e os Muppets nas Montanhas | John Denver leva os Muppets para acampar nas Montanhas Rochosas. A Miss Piggy esperava outro
  tipo de hotel. Especial de TV de 1983, com muita música ao ar livre.
f79082 One Piece 3D: A Corrida Atrás do Chapéu de Palha = One Piece 3D: Mugiwara Chase
f79158 LEGO Star Wars: A Recompensa Bombad
s79897 Grey's Anatomy: Equipe B
f80357 O Ursinho Pooh e o Natal Também
s80550 Os Conners | Depois de uma perda repentina, a família de Roseanne segue em frente na mesma casa de Lanford: Dan, Jackie, Darlene,
  Becky e D.J. às voltas com contas, filhos, namoros e muita ironia.
s80616 | Dez invenções do Wallace em filmes de 2 minutos, do aspirador que caça comida ao boneco de neve automático. O Gromit, como sempre,
  é quem paga o pato.
f81233 LEGO Star Wars: Em Busca do R2-D2
f81234 LEGO Star Wars: A Vingança do Bloco
f81310 O Ursinho Pooh e o Dia de Ventania | Um vento forte vira o Bosque dos Cem Acres de cabeça para baixo, o Tigrão aparece pela primeira
  vez, e uma enchente leva o Leitão embora. Ganhou o Oscar de curta de animação.
f82386 Ranma 1/2: A Equipe de Ranma contra a Fênix Lendária = Ranma 1/2: Team Ranma vs. the Legendary Phoenix | Kuno compra um ovo de fênix,
  certo de que o poder dele vai ajudá-lo a vencer Ranma. O ovo choca em cima da cabeça de Kuno, e a ave, que não sai mais dali e não para de
  crescer, escolhe Ranma como inimigo.
s82491 Star Trek: Viagens Curtas | Histórias soltas de uns 15 minutos em volta de Star Trek: Discovery e Picard: um náufrago sozinho com o
  computador de uma nave, o primeiro dia de Spock na Enterprise e até duas em animação.
s82679 Shaun, o Carneiro: Campeonato de Carneiros
f83674 Mais uma Noite com o Sapo Cantor | O sapo que canta e dança só quando ninguém mais está olhando atravessa a história, da idade das
  cavernas em diante, e enlouquece cada dono que acha que vai ficar rico com ele.
f83762 O Frajola Virou Pai | O Frajola rouba um ovo para o lanche, mas dele sai um passarinho que o toma por mãe e não larga mais do pé
  dele.
f83787 Do Coelho à Eternidade | O pirata Eufrazino quer um tesouro só para ele, e o Pernalonga está no meio do caminho. Homenagem de Chuck
  Jones ao colega Friz Freleng, o criador do Eufrazino.
f84599 O Patolino Exorcista | Paródia de O Exorcista: o Patolino abre uma firma de caçar fantasmas, e a primeira cliente é uma pata linda,
  possuída por espíritos.
f84600 A Noite do Pato-Vivo | De tanto ler gibi de terror, o Patolino sonha que é o cantor de uma boate onde todos os clientes são monstros.
f85311 Grendizer contra Great Mazinger | O general Barendos, do império de Vega, sequestra Koji Kabuto para descobrir onde está guardado o
  Great Mazinger e rouba o robô. Agora é com ele que o Grendizer, de Duke Fleed, tem de lutar.
s85521 Transformers: Academia dos Robôs de Resgate | Cinco robôs novatos aprendem a ser heróis de resgate numa escola na Terra, com o
  Optimus Prime de olho nas notas.
s85536 Star Wars: Galáxia de Aventuras
s87212 Alien: Isolation, A Série | Quinze anos depois do primeiro Alien, Amanda Ripley procura a mãe e vai parar numa estação espacial em
  ruínas, com uma criatura à solta nos corredores. A história é a do jogo Alien: Isolation.
s90039 As Aventuras de Tintim (1959) | A série do estúdio belga Belvision, em episódios de poucos minutos, que leva à televisão vários
  álbuns de Hergé, como os da viagem à Lua, com bastante liberdade.
s90762 The Office (Índia) | A versão indiana da série: na filial de uma empresa de papel, Jagdeep Chadda se acha o melhor chefe do mundo, e
  uma equipe de documentário registra o contrário.
s93169 | Uma facção alienígena leva o Stitch para as montanhas da China, onde ele escapa e faz amizade com a menina Ai. O lado destruidor
  dele volta a dar trabalho, e muita gente quer pôr as mãos no experimento 626.
s93202 RWBY: O Mundo de Remnant | Aulas curtas, com narração e desenhos simples, que explicam como funciona o mundo da série: a poeira, os
  reinos, os monstros, a aura e a história antiga.
s96420 Pokémon: Asas do Crepúsculo
s98840 Shaun, o Carneiro: Curtas da Fazenda | Piadas de 1 minuto, sem fala nenhuma, com o Shaun, o cão Bitzer e as ovelhas da Fazenda Mossy
  Bottom.
f98857 Scrat Racha o Mundo, Parte 2 | Depois de separar os continentes, o Scrat segue atrás da noz no meio do mar. Curta de A Era do Gelo.
f102168 O Pernalonga no Espaço | O Marvin, o Marciano, leva o Pernalonga para o espaço: quer dar o coelho de presente ao seu bicho de
  estimação, o abominável Hugo.
s102318 A Rocha Encantada: Rock On!
s102567 Pretty Little Liars: Indonésia | A versão indonésia de Maldosas: um ano depois do sumiço de Alissa, a líder do grupo, quatro amigas
  começam a receber mensagens de alguém que assina A e sabe tudo sobre elas.
s102628 As Aventuras de Tintim (1957) | A primeira série animada do Tintim, em preto e branco e com pouco movimento, quase uma história em
  quadrinhos filmada.
f102747 Mazinkaiser SKL
f102973 Uma Celebração de Charlie Brown
s103212 LEGO Marvel Super Heroes, Guardiões da Galáxia: A Ameaça de Thanos | Os Guardiões precisam levar aos Vingadores uma pedra de poder
  enorme, e Thanos, Ronan e Nebula estão atrás dela.
s103213 LEGO Marvel Super Heroes, Pantera Negra: Confusão em Wakanda | Thanos se junta a Killmonger e Ulysses Klaue para roubar o vibranium
  de Wakanda, e o Pantera Negra e os Vingadores se põem no caminho.
s103462 Scooby-Doo: Casos Misteriosos | Mistérios de uns 2 minutos em stop motion, feitos com os bonecos da turma para o canal do Scooby-Doo
  no YouTube. Em cada caso, fãs convidados ajudam a achar o culpado.
f103782 Snoopy: O Musical
s103848 Em Casa com o Olaf | Vinhetas de menos de 1 minuto com o boneco de neve de Frozen, feitas em 2020 pelos animadores, cada um na sua
  casa.
f103977 | Num teatro, o Patolino canta como é dura a vida de quem é caçado, e o Hortelino está na plateia, de espingarda. A voz é uma
  gravação antiga de Mel Blanc, o dublador original.
f104934 Os Muppets Vão ao Cinema
s105106 Star Wars: Blips | Cenas de um minuto com BB-8, R2-D2, Chewbacca e os porgs, quase sem fala, feitas na época de Os Últimos Jedi.
s105313 | Versão cômica e bem mais maluca da turma de Ponyville: em episódios curtos, Twilight, Pinkie Pie, Rarity, Rainbow Dash, Applejack
  e Fluttershy resolvem, ou pioram, os problemas do dia a dia, entre um cupcake e outro.
f105357 O Gato Félix Salva o Natal
s105696 Scooby-Doo: Nos Bastidores | Curtas que o Cartoon Network fez como se a turma fosse de verdade: como os cinco se conheceram e a
  história de cada um, contadas em tom de documentário.
f106333 Os Thornberrys: A Origem do Donnie | A Eliza quer saber de onde veio o Donnie, o menino selvagem que vive com a família, e volta à
  floresta de Bornéu, onde ele cresceu entre orangotangos.
f110247 O Caranguejo das Pinças de Ouro | Uma lata de caranguejo leva o repórter Tintim a um navio de contrabandistas, onde ele conhece o
  Capitão Haddock. É a primeira aventura do personagem no cinema, de 1947, feita com bonecos em stop motion.
s113729 LEGO Jurassic World: Problema em Dobro | Owen e Claire cuidam do parque da Ilha Nublar enquanto dois vilões se juntam para roubar os
  dinossauros. Vem depois da série A Lenda da Ilha Nublar.
f113736 Eu Acho que Vi um Gatinho
f114671 Os Muppets em Hollywood | Para festejar o primeiro filme deles, os Muppets dão uma festa de gala em Los Angeles, com Dick Van Dyke e
  Rita Moreno de anfitriões e um monte de gente famosa.
s115642 Gossip Girl: Indonésia | A versão indonésia de Gossip Girl: em Jacarta, um blog anônimo vigia a vida dos estudantes de uma escola de
  elite e conta tudo o que eles queriam esconder.
f115994 O Teatro Clássico dos Muppets | Os Muppets apresentam seis contos à moda deles, entre eles Os Três Porquinhos, O Rei Midas e A Roupa
  Nova do Rei.
f117314 É uma Aventura, Charlie Brown
s117657 Os Surpreendentes X-Men
f118249 Shrek: A Noite do Terror | Os amigos do Shrek saem das covas dançando, numa paródia do clipe Thriller, de Michael Jackson. Curta de
  6 minutos.
f118254 O Espanta Tubarões: A Boate do Oscar | Depois do filme, a festa no lava-baleias segue até tarde, e cada personagem mostra o seu
  passo de dança. Curta de 4 minutos.
f119812 Alvin e os Esquilos: Batmunk | De máscara e capa, o Batmunk protege a cidade de um palhaço criminoso. É a paródia que os esquilos
  fazem do Batman, num DVD com outros episódios que brincam com filmes famosos.
f120115 A Origem do Stitch | O Stitch acha o computador secreto do Jumba e descobre com que criaturas foi feito, e para quê. Curta de 5
  minutos que liga os filmes à série.
s120126 Angry Birds: Bolhas e Confusão | Episódios curtos para crianças pequenas, com os passarinhos brincando no meio das bolhas de sabão e
  aprendendo a lidar com o medo e com os amigos.
s123802 Scooby-Doo na Europa | Série francesa de episódios curtos: a turma visita os países da União Europeia e mostra às crianças a
  bandeira, os costumes e um pouco da história de cada um.
s124033 Scooby-Doo: Missão Meio Ambiente | Série francesa de episódios de uns 6 minutos em que a turma da Mistério S/A explica às crianças
  os problemas do planeta, como o plástico, a poluição e o desmatamento, e o que dá para fazer contra eles.
s124868 Star Wars: Bolinhas em Ação | Os personagens de Star Wars viram bolinhas que rolam, num traço infantil e sem diálogo, em histórias
  de 2 minutos.
f125445 O Lorax: Serenata | Um dos bichinhos da floresta quer conquistar uma fêmea cantando, e a concorrência é grande. Curta de 3 minutos.
f125448 O Lorax: Carroça à Solta | Dois ursinhos da floresta pegam escondidos a carroça de um viajante para dar uma volta. Parar é outra
  história. Curta de 3 minutos.
f125453 O Lorax: Forças da Natureza | O Lorax recruta os bichos da floresta para assustar o jovem que veio cortar as árvores e fazê-lo ir
  embora de uma vez. Curta de 2 minutos.
f125513 | Lina e Gourry chegam a uma cidade famosa pelos pratos de polvo, mas quem come passa a falar só a língua dos polvos. A maldição
  tira de Lina quase todos os feitiços, e os polvos têm um plano: soltar um demônio preso há muitos anos.
s126382 Scooby-Doo: O Guia do Medroso | Série francesa de episódios curtos: a turma roda o mundo na Máquina do Mistério, com os dois maiores
  medrosos do planeta, o Scooby e o Salsicha, servindo de guias.
s128822 The Office (Polônia) | A versão polonesa da série, numa empresa de água mineral do interior: o chefe tem certeza de que todos gostam
  dele, e as câmeras mostram outra coisa.
s129035 The Walking Dead: Origens
s129387 Doctor Who: Dreamland | Animação em seis partes: em 1958, no deserto de Nevada, o Décimo Doutor acha um aparelho alienígena numa
  lanchonete e vai parar na Área 51, entre militares, homens de preto e uma guerra que não é da Terra.
f130140 Candy Candy: O Filme | Candy cresceu num orfanato, o Lar da Pony, e nunca esqueceu o menino que a consolou numa colina. Um dia ela é
  mandada para a mansão da família Leagan, onde os dois filhos fazem de tudo para humilhá-la. O filme conta de novo o começo da história.
f130758 Angry Birds: Natal em Pé de Guerra | Curta de Natal dos Angry Birds: nem na época das festas os pássaros e os porcos conseguem uma
  trégua.
s132846 Spartacus: Sangue e Areia em Quadrinhos | Quatro histórias em quadrinhos animados sobre os gladiadores da arena de Cápua, ligadas à
  primeira temporada da série.
s135937 Descendentes: Escola de Segredos | Uma câmera escondida mostra o que os alunos de Auradon Prep não contam a ninguém, pouco antes da
  chegada dos filhos dos vilões. Episódios de 1 minuto.
s136429 Star Wars: Galáxia de Criaturas | O droide SF-R3 vai de planeta em planeta para estudar os bichos da galáxia, um por episódio.
s137570 Elite Histórias Breves: Samuel Omar
s137571 Elite Histórias Breves: Patrick
s137654 RWBY: Contos de Fadas | As histórias que se contam para as crianças no mundo de Remnant, uma por episódio, cada uma num estilo de
  desenho. Várias ajudam a entender os segredos da série.
f138615 Scooby-Doo! Mistério em Movimento | Coletânea de episódios do Scooby-Doo de épocas diferentes, com a turma e a Máquina do Mistério
  indo de um caso a outro.
s139480 Angry Birds: Histórias do Estilingue | O que acontece nas fases do jogo quando ninguém está jogando: episódios curtos com os
  bastidores da briga entre pássaros e porcos.
f140692 Gritos no Museu | O Frajola persegue o Piu-Piu pelas salas de um museu, entre armaduras, múmias e esqueletos de dinossauro.
f140974 Boa Noite, Sr. Pé
f141891 Você Está no Super Bowl, Charlie Brown! | Charlie Brown e Linus entram num concurso de chutes que vale uma viagem ao Super Bowl e se
  encantam pela mesma menina, que chuta melhor que os dois. Enquanto isso, o time de passarinhos do Woodstock vai longe.
f141933 Ela Patina Bem, Charlie Brown | A Patty Pimentinha treina para uma competição de patinação no gelo com um técnico exigente, o
  Snoopy. Na hora da apresentação, a música falha.
f143874 Os Padrinhos Mágicos: Acabaram as Aulas! O Musical | No primeiro dia de férias, Timmy pede que as crianças mandem no mundo. Por trás
  da ideia estão os Pixies, que há anos planejam tomar o Mundo das Fadas. Tudo cantado.
f146747 Carrotblanca | Paródia de Casablanca com a turma toda: o Pernalonga é o dono do bar, o Patolino toca piano, e a Penélope, a gatinha
  que vive fugindo do Pepe Le Gambá, é o grande amor que volta.
f149827 O Que Nós Aprendemos, Charlie Brown? | Na volta da viagem à França, a turma passa pela Normandia e pelos campos de batalha das duas
  guerras mundiais, e o Linus conta o que aconteceu ali. Especial em homenagem aos soldados.
f154023 O Pernalonga no Mundo da Lua | O Marvin, o Marciano, leva a Terra a julgamento, e o Pernalonga vai ao espaço ser o advogado dela.
  Com trechos de curtas clássicos.
s156249 O Barco: A Minissérie
s156332 A Escolha Perfeita: Bumper em Berlim | Uma música do Bumper Allen, esquecida nos Estados Unidos, vira sucesso na Alemanha. Ele larga
  tudo e se muda para Berlim atrás da fama de cantor.
f159482 A Pantera Cor-de-Rosa nos Jogos de Inverno | A Pantera disputa as provas dos Jogos de Inverno contra o homenzinho de sempre, que
  trapaceia em todas. Não adianta muito. Especial de 1980.
f161189 Alvin e os Esquilos: O Dia dos Namorados | A escola prepara o baile do Dia dos Namorados, e nem os esquilos nem as Esquiletes têm
  coragem de fazer o convite. Alvin tenta vencer a timidez e acaba se achando um super-herói.
f161773 O Coiote e o Papa-Léguas: O Mágico de Ai | No meio de uma briga de bruxos, um livro de magia cai do céu bem no Coiote. Com feitiços
  na mão, ele tem certeza de que agora pega o Papa-Léguas.
f182532 | Antes das lendas, Hércules é só um rapaz que quer ser notado pelo pai, Zeus. Na academia do centauro Quíron, ele conhece Iolaus e
  Jasão, e tem a primeira grande aventura.
f197225 O Gaguinho e o Conflito de G-G-Gerações | O Gaguinho é um pai careta, e a filha adolescente só quer saber de rock. Quando ela vai ao
  show dos ídolos, ele vai atrás.
f197231 Pernalonga em Las Vegas | O Pernalonga erra o caminho das férias, entra no cassino do Eufrazino e não para de ganhar. O dono faz de
  tudo para pegar o dinheiro de volta.
f197232 O Frangolino e o Duelo de Galos | Um galo novo e cheio de estilo chega ao terreiro, e as galinhas só têm olhos para ele. O
  Frangolino resolve provar quem é que manda ali.
f197233 Duck Dodgers e o Ataque dos Drones | Paródia de Star Wars: para vencer um robô marciano, o Duck Dodgers do Patolino manda um
  exército de cópias dele mesmo. O problema passa a ser como se livrar delas.
s197443 Star Wars: Amiguinhos da Galáxia | Uma droide babá cuida dos bebês da galáxia, um ewok, um wookiee e outros filhotes que dão
  trabalho, em episódios de 2 minutos.
f197727 O Pequeno Bip-Bip
f197740 O Coiote e o Papa-Léguas: Carruagens de Pelo | O Coiote testa mais uma coleção de engenhocas da ACME para pegar o Papa-Léguas. Curta
  de Chuck Jones, o criador dos dois.
f197746 A Invasão dos Ladrões de Coelhos | Um a um, os amigos do Pernalonga são trocados por cópias mal desenhadas, que só sabem sorrir.
  Paródia de Os Invasores de Corpos.
f197748 Pernalonga: Erros de Gravação | Os bastidores do especial de 51 anos e meio do Pernalonga: falhas de gravação, ciúme no camarim e um
  Hortelino que leva a caçada a sério demais.
f197749 O Pernalonga no Cinema | Construíram um cinema enorme bem em cima da toca do Pernalonga. Ele sai no meio da sala, e o lanterninha
  Hortelino quer saber do ingresso.
f197754 O Ursinho Pooh Descobre as Estações | O Pooh e os amigos vão percebendo o que muda no bosque em cada estação do ano. Curta
  educativo, de 9 minutos.
f197764 O Coiote e o Papa-Léguas: Sopa ou Turbo | O Coiote testa mais uma leva de invenções para pegar o Papa-Léguas. Desta vez, ele chega
  mais perto do que nunca.
f197765 O Retrato do Coelho Quando Jovem | Depois de um tombo, o Pernalonga se lembra de quando era pequeno e conheceu o Hortelino, que
  também era criança e já andava de espingarda atrás dele.
f201300 Beavis e Butt-Head: Beisebol com Sapo | Sem nada para fazer, Beavis e Butt-Head resolvem jogar beisebol, e a bola é um sapo. É o
  primeiro curta da dupla, de 1992.
s201842 | A Marinette e o Adrien contam, em episódios de 3 minutos com cenas da série, o que pensam um do outro, dos amigos, dos vilões e da
  vida de super-herói.
s202282 Rick and Morty: O Anime
f203101 High School of the Dead: À Deriva entre os Mortos | O grupo foge de barco para uma ilha deserta, sem nenhum zumbi, e resolve
  aproveitar a praia. À noite, a fumaça da fogueira, feita com hortênsias venenosas, faz todo mundo ver o que não existe. Um episódio de
  humor, para adultos.
s204247 Angry Birds: A Oficina | Numa oficina dividida por pássaros e porcos, cada um testa a engenhoca ou a moda do momento, e quase nunca
  dá certo.
s206892 Spirit e Seus Amigos | Episódios de 4 minutos com o cavalo selvagem Spirit e os cavalos da turma da Lucky.
s208071 | Althea grava entrevistas com os sobreviventes que encontra na estrada. Cada episódio curto é uma dessas fitas, com a história de
  uma pessoa.
f211231 Jonny Quest Contra os Insetos Cibernéticos | O clima do planeta enlouquece, e o Dr. Quest é chamado para descobrir por quê. Quem
  está por trás é o Dr. Zin, que, do esconderijo dele no espaço, prepara um exército de insetos assassinos. Jonny, Jessie, Hadji e Race
  partem com o doutor para detê-lo.
s211752 As Enroladas Aventuras da Rapunzel: Curtas | Rapunzel, José Bezerra, Pascal e Maximus em nove histórias curtas e quase sem ligação
  com a série.
f211805 O Dia do Slowking | Um dia inteiro na vida do Slowking do segundo filme, do nascer do sol às estrelas, na caverna dele, de frente
  para o mar. Tem só 3 minutos e quase nenhuma história: é ver as horas passarem.
f214163 Coragem: A Galinha do Espaço | Uma galinha alienígena pousa no meio do nada e põe uns ovos muito estranhos na casa da Muriel e do
  Eustácio. Só o Coragem percebe o perigo. Foi indicado ao Oscar e deu origem à série.
f215391 Doctor Who: Dimensões no Tempo | Especial de caridade de 1993: a vilã Rani prende as encarnações do Doutor num laço do tempo, no
  bairro da novela inglesa EastEnders. Reúne cinco Doutores, muitas companheiras deles e gente das duas séries.
f216651 A Aventura do Pikachu na Ilha | Na praia, um Wynaut exausto pede ajuda: a turma do Meowth tomou o lugar onde os Pokémon pequenos
  brincavam. Pikachu e os amigos treinam os pequenos para que eles mesmos o recuperem.
f222148 O Exterminador do Futuro: A Salvação, a Série em Machinima
s222153 Psych: As Grandes Aventuras dos Pequenos Shawn e Gus | Desenho em episódios curtos com Shawn e Gus ainda crianças, já se metendo em
  mistérios da vizinhança que ninguém pediu para eles resolverem.
f223356 Doctor Who: A Busca Infinita
s224784 Farscape: A Guerra dos Pacificadores | Dois episódios longos que encerram a série: a guerra entre os Pacificadores e os Scarrans
  começa, e os dois lados querem o que está na cabeça de John Crichton, o segredo de transformar buracos de minhoca em arma.
s226340 Fear the Walking Dead: Perigo no Submarino | No dia em que o mundo acaba, a tripulação do submarino USS Pennsylvania está debaixo
  d'água, e os mortos estão lá dentro com ela.
s226749 Os Bibliotecários: O Próximo Capítulo
f230652 Piratas do Caribe, Contos do Código: Noivas em Apuros | Vestidas de noiva, Scarlett e Giselle descobrem que estão à espera do mesmo
  noivo, um tal Jack Sparrow, e que vão ser leiloadas. Curta de 10 minutos que se passa antes do primeiro filme.
s232215 Pokémon: Trilha para o Cume | Ava muda de escola e demora a fazer amigos, até descobrir o clube de Pokémon, cheio de gente
  apaixonada pelo jogo de cartas. São quatro episódios curtos, de 2023, os primeiros feitos sobre as cartas.
s233436 The Walking Dead: O Facão Vermelho | De quem era o facão de cabo vermelho que Rick carrega? Seis episódios curtos seguem a arma de
  mão em mão, desde o começo do apocalipse.
s233621 Scooby-Doo e os Mistérios da Natureza | Série francesa de episódios de uns 4 minutos em que a turma investiga fenômenos e lugares
  incríveis de verdade, como o lago Natron, na Tanzânia, e a lenda do Kraken, nos mares da Noruega.
s234560 | Curtas de Natal em stop motion com o Mickey, a Minnie, o Donald, a Margarida, o Pateta e o Pluto, às voltas com presentes, neve e
  enfeites.
s234950 Fear the Walking Dead: A Passagem | Em 16 cenas curtas, uma mulher que se vira muito bem sozinha ajuda uma desconhecida ferida, que
  promete em troca um caminho seguro para o México.
s237302 | Frankie, Draculaura e as amigas viajam pelo mundo para ajudar monstros em apuros, num esquadrão montado por elas.
s238486 Contos da TARDIS | Antigos companheiros do Doutor se reencontram dentro de uma TARDIS feita de lembranças e recordam as aventuras
  que viveram, cada uma remontada como um filme. Série feita para os 60 anos de Doctor Who.
s239207 Teen Wolf: Em Busca da Cura | O Stiles acha na internet um especialista em lobisomens, e ele e o Scott vão atrás do homem para saber
  se dá para voltar a ser só humano. História em seis partes curtas.
f240000 Lady Gaga e os Muppets: Especial de Fim de Ano | A cantora recebe os Muppets e convidados como Elton John num especial de TV de
  2013, com números musicais e muita piada.
f240159 | O pintinho Phil quer mostrar os seus passos de dança e apaga as luzes para começar o show. Curta de 4 minutos de Hop: Rebelde sem
  Páscoa.
s240459 Spartacus: A Casa de Ashur
f246202 Os Cinco (ou Quase) Doutores | Comédia em que Peter Davison, Colin Baker e Sylvester McCoy, os Doutores dos anos 80, fazem de tudo
  para entrar no especial de 50 anos da série, mesmo sem convite.
s247806 Monster High: Os Curtas | Clawdeen, Draculaura, Frankie e as outras alunas da escola dos monstros em episódios de 5 minutos, com
  aula, amizade e encrenca.
f248043 | Akari sonha que já é uma gondoleira formada e cuida sozinha da Aria Company, e acorda sem saber se vai dar conta. Para acalmá-la,
  Alicia conta como foi o começo dela. Passa-se antes da última temporada.
f248931 Star Wars: Droids, O Grande Heep | C-3PO e R2-D2 viajam ao encontro do novo dono, o explorador Mungo Baobab, e caem nas garras do
  Grande Heep, um robô gigante que se alimenta de outros droides.
s249278 Star Trek: Viagens Muito Curtas | Cinco piadas de poucos minutos no traço do desenho de Jornada nas Estrelas dos anos 70, com
  personagens de várias séries. Feitas para os 50 anos daquele desenho.
f249424 Mewtwo: Prólogo do Despertar | Virgil, de um grupo de resgate, encontra um homem que diz ter sido salvo por um Pokémon que ninguém
  conhece, o Mewtwo, e que ele pode estar ferido. Virgil sobe a montanha para ajudá-lo, mas um caçador também está atrás dele. É o começo da
  história do filme do Genesect.
f252875 O Primeiro Banho do Steve | O macaco Steve está imundo, e o Flint inventa um jeito de dar banho nele. O Steve discorda. Curta de Tá
  Chovendo Hambúrguer 2.
f252878 O Ataque do Urso de Goma de 15 Metros | Uma bala em forma de urso fica do tamanho de um prédio e ataca a cidade. Paródia dos filmes
  de monstro antigos, com a turma de Tá Chovendo Hambúrguer.
f252882 Os Escoteiros do Earl | O policial Earl leva um grupo de escoteiros para o mato e quer ensinar a eles sobrevivência do jeito dele,
  na marra. Curta de Tá Chovendo Hambúrguer 2.
f252884 Super Manny | O cinegrafista Manny, que sabe fazer de tudo, vira super-herói por alguns minutos. Curta de Tá Chovendo Hambúrguer 2.
s253124 | No último verão de acampamento, os amigos Salsicha e Daphne encontram um filhote de dogue alemão perdido, que talvez tenha visto
  um assassinato sobrenatural. Com a Velma, que só acredita na ciência, e o Fred, que acabou de chegar, eles investigam o caso, e os
  segredos de cada um correm perigo. Série com atores de verdade.
f255518 A Vida de Larry | O desenho que Seth MacFarlane fez na faculdade: Larry, um homem de meia-idade sem muito juízo, e Steve, o cachorro
  inteligente dele. Daí nasceria Uma Família da Pesada.
s255529 The Originals: O Despertar | Nova Orleans, 1914: Kol Mikaelson se junta a duas bruxas para criar uma arma capaz de parar o próprio
  irmão, Klaus. História em quatro partes curtas.
f256346 Quase em Casa | Os Boov procuram um planeta para morar e descobrem, um pouso desastrado depois do outro, que nenhum serve. Curta de
  Cada Um na Sua Casa.
f256439 My Little Pony: O Arco-Íris Fugitivo
s256699 | O Scooby e o Salsicha vão ao Japão atrás de comida boa e, sem querer, soltam centenas de monstros do folclore de lá. Para prender
  todos de novo, eles contam com a Yume, uma garota mágica, e o Takumi, que inventa de tudo. É o primeiro anime da turma.
f257192 My Little Pony: Os Amigos Nunca Estão Longe | Sky Wishes e Star Catcher se conhecem na Ilha das Borboletas e queriam que aquele dia
  nunca acabasse.
f260670 O Especial de Páscoa do Patolino | Três histórias curtas: o Patolino e o Frajola brigam por um ovo de ouro; o Patolino protege do
  Ligeirinho uma fábrica de coelhos de chocolate; e chega a hora de voar para o norte, sem a menor vontade.
f262938 Scooby-Doo! 13 Contos Assustadores: Corra pela Sua Vida! | Coletânea com o especial Scooby-Doo! e o Espantalho Sinistro e episódios
  das várias séries em que correr é a única saída.
f263322 Scooby-Doo! 13 Contos Assustadores ao Redor do Mundo, Volume 1
f266228 Eu, Tintim | Documentário sobre o Tintim e o criador dele, o belga Hergé. Entrevistas com o autor, cinejornais da época e trechos
  animados das aventuras mostram como o repórter de topete atravessou o século 20.
f268199 As Meninas Superpoderosas: Ensopado de Pancada | O desenho que o criador da série, Craig McCracken, fez na faculdade em 1992: três
  meninas com superpoderes acabam com a festa de uma gangue de amebas.
f268266 Mazinkaiser: A Batalha Mortal contra o General das Trevas
f268843 O Ursinho Pooh: Frankenpooh | O Leitão conta uma história de cientista maluco, e nela o monstro é o Pooh, enorme e com muita fome de
  mel. Episódios de Halloween para crianças pequenas.
f268998 As Férias de Inverno do Pikachu 2 | Mais duas histórias de inverno. Numa, a turma brinca no gelo, e a Chikorita, com ciúme, estraga
  a festa e foge. Na outra, o Stantler do Papai Noel fica doente na véspera do Natal, e os Pokémon saem atrás da frutinha que pode curá-lo.
f270432 Foi o Meu Melhor Aniversário, Charlie Brown! | Andando de patins, o Linus conhece a Mimi, uma menina que canta ópera, e a convida
  para a festa de aniversário dele. Agora só falta saber se ela vem.
f272438 Scooby-Doo! e os Robôs | Três episódios de séries diferentes do Scooby-Doo, todos com uma máquina fora de controle correndo atrás da
  turma.
f272698 Rugrats, Contos do Berço: João e o Pé de Feijão | A babá Taffy conta a história do pé de feijão, e os Anjinhos entram nela: Tommy,
  Chuckie e Phil são três Joões em vez de um, diante de um castelo de gigante.
f274284 Rocket Power: A Ilha dos Menehune | Nas férias no Havaí, o Sam acha uma estatueta antiga, e a viagem passa a dar toda errada.
  Enquanto isso, o pai de Otto e Reggie se encanta por uma prima do Tito.
f276109 Alvin e os Esquilos Através das Décadas | Especial musical apresentado por Will Smith, que conta a carreira dos esquilos desde os
  anos 50 com canções, convidados e histórias dos bastidores.
f276111 Alvin e os Esquilos: O Esquilo da Páscoa | Especial de Páscoa em que Alvin, Simon e Theodore se metem na história do Coelho da
  Páscoa.
f276303 My Little Pony: Um Aniversário Encantado | É o aniversário da Kimono, e as pôneis montam para ela uma pulseira com um pingente de
  cada amiga.
f276306 My Little Pony: Dançando nas Nuvens
f276311 My Little Pony: Fuga de Catrina | A feiticeira gata Catrina depende de uma poção para ter poder e quer as pôneis como escravas para
  prepará-la. A Megan e as amigas vão salvar a bebê Moondancer.
f276646 Larry e Steve | O cachorro Steve fala, e só o atrapalhado Larry consegue entendê-lo. Uma ida às compras com os dois vira um
  desastre. Curta de Seth MacFarlane, anterior a Uma Família da Pesada.
f276970 O Pernalonga à Solta | Especial de TV com três curtas de Chuck Jones: o Pernalonga relembra a infância, depois vai parar no espaço
  com o Marvin, o Marciano, e o Coiote segue atrás do Papa-Léguas.
f279687 Futurama: A Aventura Perdida | A Mamãe compra o Expresso Planetário e, com ele, quase toda a Terra, e a turma tenta impedi-la com
  uma ajudinha do Professor. A história vem do videogame da série, de 2003.
s279891 ZOMBIES: A Série Reanimada, os Curtas | Zed, Addison e os amigos de Seabrook em desenho animado, em histórias curtas de escola,
  monstros e música.
f280507 2112: O Nascimento do Doraemon | Numa fábrica de robôs do ano 2112, um acidente solta um parafuso da cabeça do Doraemon. Na escola
  ele é o mais atrapalhado da turma, mas ganha uma amiga, Noramyako. O curta conta como ele perdeu as orelhas e achou uma família.
f281979 | Em 2059, o Doutor chega à primeira base humana em Marte no dia em que ele sabe que todos ali vão morrer. Algo na água começa a
  mudar a tripulação, e ele tem de escolher entre ir embora e mexer na história.
f282519 Os Flintstones: O Último Dia do Fred | Por causa de um exame trocado, Fred acha que só tem mais um dia de vida e resolve aproveitar
  cada minuto.
f282758 | Vestida de noiva, no meio do próprio casamento, Donna Noble aparece de repente dentro da TARDIS. O Doutor tenta levá-la de volta à
  igreja, mas há Papais Noéis robôs atrás dela e um segredo tão velho quanto a Terra.
f282963 | Um ônibus de Londres atravessa um buraco no espaço e vai parar num planeta deserto, com o Doutor, alguns passageiros e uma ladra
  elegante, Lady Christina. No horizonte, uma tempestade vem na direção deles, e não é de areia.
s283086 Dexter: O Defensor das Trevas | Um desenhista de quadrinhos, criador de um herói inspirado no Açougueiro de Bay Harbor, aparece
  morto, e Dexter investiga quem matou o seu maior fã. História animada em três partes.
s283746 Os Novos Jovens Titãs | Robin, Estelar, Ravena, Mutano e Ciborgue em miniatura, em piadas de 1 minuto. Foi o ensaio para Os Jovens
  Titãs em Ação!.
f284521 Scooby-Doo Encontra os Harlem Globetrotters | A turma divide o mistério com os Harlem Globetrotters, o time de basquete famoso pelos
  truques e pelas brincadeiras com a bola. São dois episódios de Os Novos Filmes do Scooby-Doo, um deles numa ilha assombrada.
f284548 As Histórias Mais Assustadoras do Scooby-Doo | Uma seleção de episódios antigos, de Scooby-Doo, Cadê Você? e O Show do Scooby-Doo,
  escolhidos entre os mais assustadores.
f288446 Scooby-Doo! e as Criaturas do Safári | Três episódios de séries diferentes do Scooby-Doo em que o perigo é selvagem: a turma dá de
  cara com feras que não estão em zoológico nenhum.
s290011 My Little Pony: Equestria Girls, os Curtas de Verão | Curtas e clipes com as férias das meninas da Escola Canterlot: praia, trabalho
  de verão, música e um pouco de magia fora de hora.
f290996 My Little Pony: Um Lugar Muito Pônei | Três histórias curtas: Lily Lightly vai embora de Unicórnia por se achar diferente, duas
  amigas sonham em voar, e Ponyville prepara uma festa surpresa cor-de-rosa para a Pinkie Pie.
s291424 LEGO Ninjago: Lendas
s293550 Gomorra: As Origens | Nápoles, 1977: Pietro Savastano ainda é um garoto pobre de Secondigliano que sonha com outra vida, e o
  primeiro passo no crime vem com o contrabando. É a juventude do chefão de Gomorra.
f295421 Scooby-Doo! e os Zumbis | Três episódios de O Que Há de Novo, Scooby-Doo? com mortos que voltam para assombrar os vivos: um
  gladiador na Itália, um fantasma em São Francisco e o faroleiro de um farol.
s295480 Transformers: Cybermundo | Autobots e Decepticons vão parar num mundo desconhecido, cheio de perigos para os dois lados, e a guerra
  deles continua lá. Série feita para o YouTube.
s296764 Virou Desenho! Com Phineas e Ferb | Phineas e Ferb transformam gente famosa em desenho animado e levam cada convidado para uma
  aventura, em episódios curtos.
f296850 | O explorador Jean-Michel Cousteau tenta apresentar um documentário sério sobre os recifes de coral, mas a Dory, o Marlin e o Nemo
  não param de se meter na frente da câmera.
f298015 A Noite do Scooby-Vivo | Especial de Halloween do Cartoon Network, de 2001: a turma recebe convidados famosos, como Gary Coleman e
  David Cross, e brinca com os clichês do próprio desenho.
s300355 Star Trek: Pequenos Exploradores | Três amigos de 8 anos treinam para ser exploradores da Frota Estelar, em aventuras de 4 minutos
  para crianças pequenas.
s301959 Pokémon: Novidades dos Flippos | Programa holandês do canal Fox Kids, de 2001 e 2002, sobre a febre dos flippos, as fichinhas de
  Pokémon que vinham nos pacotes de batata frita. Não é desenho: tem apresentadores e até um Dr. Flippo.
s304530 Fortnite x Os Simpsons
s305839 O Melhor de Os Novos Filmes do Scooby-Doo | Uma seleção de episódios de Os Novos Filmes do Scooby-Doo, a série em que a turma
  resolve cada mistério ao lado de um convidado famoso.
s312258 Diários de um Vampiro: Uma Verdade Sombria | Jason Harris grava em vídeo a busca pelo assassino da irmã. As pistas levam a Mystic
  Falls e a um certo Stefan Salvatore, que ele jura ser um vampiro. História em quatro partes curtas.
s313336 Samurai X: Reflexão | Anos depois da série, Kaoru espera em casa por Kenshin, que vive viajando para ajudar os outros e pagar pelo
  que fez, e relembra a vida que tiveram. O filho dos dois cresce com raiva do pai. Em 2 episódios.
s313973 | O que se vê de dentro de um armário de escola: em 11 curtas com atores, os alunos novos de Sunnyside e Shadyside abrem as portas e
  mostram segredos, amizades e confusões.
f315287 Scooby-Doo! e o Parque de Diversões Assombrado | Coletânea de episódios do Scooby-Doo em parques e circos: entre uma atração e
  outra, alguém faz de tudo para espantar os visitantes.
f315288 Scooby-Doo! e a Casa Mal-Assombrada | Coletânea de episódios do Scooby-Doo em casas mal-assombradas: porta que range, passagem
  secreta e alguém de máscara querendo todo mundo longe dali.
f315508 As Aventuras Mais Arrepiantes do Scooby-Doo | Quatro episódios de Scooby-Doo, Cadê Você?, a primeira série da turma, com castelo
  assombrado, navio fantasma e uma herança que só fica com quem passar a noite numa mansão.
f315511 Salsicha e Scooby Atrás das Pistas, Vol. 2 | Do quinto ao oitavo episódio da série em que o Salsicha herda a fortuna e a mansão do
  tio Albert. Com o Scooby, ele protege a fórmula secreta do tio e foge dos capangas do Dr. Phibes.
f315620 | Na noite de Natal, uma nave com mais de 4 mil pessoas está para cair, com Amy e Rory em lua de mel lá dentro. Só o avarento Kazran
  Sardick pode salvá-la, e ele não quer. O Doutor resolve então mudar o passado dele.
f315697 My Little Pony: Saudações de Unicórnia | Curta de 9 minutos em Unicórnia, a terra das unicórnias, onde a pequena Rarity aprende com
  a Cheerilee o que faz uma Princesa do Arco-Íris.
f315945 Sailor Moon SuperS: O Primeiro Amor da Ami
f316272 Scooby-Doo! e os Piratas | Coletânea de episódios do Scooby-Doo com piratas fantasmas, navios assombrados e tesouro escondido.
f317182 | Clara acorda com o Papai Noel no telhado, e o Doutor a leva a uma base no Polo Norte onde criaturas grudam no rosto das pessoas e
  as fazem sonhar. O difícil é saber quem já acordou.
s317885 Samurai X: Confiança e Traição | No fim da era dos samurais, o jovem Kenshin é o assassino mais temido da revolução. Até que Tomoe,
  uma mulher calada, passa a viver ao lado dele. Em 4 episódios, a história da cicatriz em cruz, de antes da série.
s320884 Tom e Jerry: Curtas Especiais | Dois curtas de 2021 com o gato e o rato de sempre, feitos no estilo dos clássicos da dupla.
s323849 Garfinho Pergunta | Garfinho, o brinquedo feito de talher descartável, quer entender o mundo: o que é dinheiro? O que é um amigo? O
  que é o tempo? Cada episódio curto tem uma pergunta e respostas bem duvidosas.
s324645 | Tommy Egan volta a Nova York, e o caminho dele cruza de novo com o de Tariq St. Patrick, agora do mesmo lado. A série junta os
  personagens de Ghost e de Force.
s325418 Os Vindicadores 2 | Antes da aventura com Rick e Morty, os heróis Supernova, Vance Maximus e companhia ainda salvavam galáxias
  juntos, e já não se aguentavam. Dez episódios de poucos minutos.
f326148 A Volta do Doraemon | Doraemon tem de voltar para o futuro, e Nobita quer mostrar ao amigo que consegue se virar sozinho, até contra
  o valentão Gian. No 1º de abril, uma brincadeira cruel faz Nobita usar o presente que Doraemon deixou.
f326904 Dorami e os Doraemons: Os Sete Mistérios da Escola de Robôs | Dorami está para se formar na Escola de Robôs quando uma força
  misteriosa leva o diretor e o irmão dela, o Doraemon. Ela chama os Doraemons, os amigos dele de vários países, para enfrentar os robôs que
  tomaram a escola.
f326908 Os Doraemons: O Desafio Misterioso do Ladrão Dorapan | Os Doraemons recebem o que parece uma carta do diretor da escola, mas é o
  desafio de Dorapan, um gato-robô francês, ladrão e cavalheiro. Por trás dele há um cientista que quer mandar em todos os robôs.
s327756 My Little Pony: Equestria Girls, os Curtas de Rainbow Rocks | Curtas e clipes que mostram como as meninas da Escola Canterlot
  montaram a banda e como cada uma escolheu o seu instrumento, antes do filme Rainbow Rocks.
s327773 My Little Pony: Equestria Girls, os Curtas dos Jogos da Amizade | Curtas que se passam antes do filme Jogos da Amizade: Sunset
  estuda a magia das amigas enquanto a escola se prepara para enfrentar a Academia Crystal.
f328407 Metalocalypse: Réquiem da Doomstar, uma Ópera Klok
s330509 Angry Birds: Histórias do Estilingue no Espaço | A briga entre pássaros e porcos vai para o espaço, em episódios curtos da mesma
  turma de Histórias do Estilingue.
s333423 LEGO Marvel Super Heroes: Os Vingadores Reunidos! | Ultron assume o controle da armadura do Homem de Ferro, e os Vingadores correm
  para salvar o amigo. História em cinco partes curtas.
s333424 LEGO Marvel, Homem-Aranha: Venom à Solta | Venom foge com uma tecnologia roubada, e o Homem-Aranha ganha a ajuda da Aranha-Fantasma.
  No meio do caminho, há um passeio da escola para salvar.
s333425 LEGO Marvel, Vingadores: Loki em Treinamento | Loki jura que mudou e quer ser um Vingador. O Homem de Ferro aceita treiná-lo, o
  resto da equipe desconfia, e Thanos chega à Terra à procura dele.
s333427 LEGO Marvel, Vingadores: Confusão no Tempo | Thanos rouba o túnel quântico, e os Vingadores correm pelo tempo para impedir que ele
  mude a história.
s336714 Os Simpsons: Os Primeiros Curtas | Os 48 curtas em que a família nasceu, entre 1987 e 1989, dentro do programa de humor de Tracey
  Ullman. O traço ainda é torto, e cada um dura cerca de um minuto, mas Homer, Marge, Bart, Lisa e Maggie já estão todos lá.
s337307 The Walking Dead: Histórias da Internet | Histórias curtas feitas para a internet, com sobreviventes dos primeiros dias do
  apocalipse: a mãe que vira a zumbi da bicicleta, um homem preso num depósito, um casal que chega a um hospital.
f338379 Slam Dunk: O Filme = Slam Dunk: The Movie
f340128 Scooby-Doo! e os Esqueletos | Três episódios de séries diferentes do Scooby-Doo em que a turma foge de esqueletos que não ficam
  quietos na tumba.
s340618 Shaun, o Carneiro: Bagunça na Fazenda | Oito episódios curtos com o Shaun, o cão Bitzer e o rebanho da Fazenda Mossy Bottom.
f340898 Beavis e Butt-Head: Paz, Amor e Compreensão | Beavis e Butt-Head vão ver um show de caminhões gigantes, desses que esmagam tudo o
  que está na frente. Um dos primeiros curtas da dupla, de 1992.
s341768 Ninjago: Decodificado | Episódios curtos que voltam à história dos ninjas de LEGO, com um tema por vez: os inimigos, as armas, os
  dragões e os segredos.
f342010 O Catatau Selvagem | Cansado das regras do parque, o Catatau resolve voltar a ser um urso de verdade, de quatro patas e aos
  rosnados. Também de John Kricfalusi, o criador de Ren & Stimpy.
s343916 Pokémon: Pesquisa! Pika Pika! | Programa dos 30 anos do Pokémon. Os rapazes do grupo Naniwa Danshi e a dupla de humoristas Rainbow
  fazem o papel de pesquisadores e reveem episódios antigos do desenho, para contar curiosidades dos Pokémon.
f353062 O Especial de Mistério do Pernalonga | O Gaguinho apresenta, em clima de Hitchcock, a história de um assalto a banco em que todas as
  pistas apontam para o Pernalonga. Com trechos de curtas clássicos.
f355142 DC Super Amigos: A Casa do Coringa | O Coringa monta uma casa cheia de brincadeiras perigosas, e o Batman e os outros heróis
  precisam dar conta delas. Desenho de 17 minutos para crianças pequenas.
f357677 Os Smurfs: Especial de Primavera | Gargamel odeia a primavera e descobre um jeito de fazer a Mãe Natureza dormir. Sem ela, o frio
  não acaba, e os Smurfs precisam acordá-la.
f358148 Os Jogos Smurfímpicos | Os Smurfs organizam as próprias olimpíadas, e o Desastrado sonha com uma medalha. Só que Gargamel está atrás
  de um medalhão mágico que faz a terra tremer.
f359874 My Little Pony: Starsong e os Sapatos Mágicos | Starsong adora dançar, mas a Pinkie Pie perdeu os sapatos de dança dela, e as amigas
  procuram por toda parte.
f359878 My Little Pony: O Resgate no Castelo da Meia-Noite | O monstro Tirac rapta pôneis para puxar a sua carruagem e espalhar a noite pelo
  mundo. As que escaparam buscam a ajuda de uma menina, a Megan. É o primeiro desenho das pôneis, de 1984.
f364982 One Piece: Os Casos do Chefe Luffy do Chapéu de Palha | E se o bando vivesse no Japão antigo? Luffy é o chefe de polícia de uma
  cidade cheia de gente conhecida e corre atrás do bandido Buggy, que está de olho numa moça misteriosa, Vivi. Um especial à parte da
  história.
f367548 | Uma moça ganha o trabalho de dentista do dragão gigante que protege o país dela: livrar os dentes dele das cáries. Curta de 8
  minutos que deu origem ao especial de 2017.
f367956 O Reencontro dos Esquilos | No aniversário, Alvin, Simon e Theodore começam a pensar na mãe que nunca conheceram e partem atrás
  dela.
f370082 Divertida Mente: Docinhos para a Cabeça | Raiva, Medo, Alegria, Nojinho e Tristeza numa coleção de cenas curtas e soltas, na sala de
  controle da cabeça da Riley.
f371759 | No Natal de 5343, River Song precisa de um médico para o marido e não reconhece o Doutor, de rosto novo. O marido é o rei
  Hydroflax, que tem o diamante mais valioso do universo dentro da cabeça.
f375634 Equestria Girls: Hamsters à Solta | Os hamsters do abrigo de animais fogem das gaiolas, e Fluttershy precisa juntar todos de novo. A
  resposta está na música.
f377110 Scooby-Doo! 13 Contos Assustadores: Surfe Assombrado | Coletânea com o especial Scooby-Doo! e o Monstro da Praia e episódios das
  várias séries com sol, mar e criaturas que saem da água.
f377129 Scooby-Doo! 13 Contos Assustadores: Robôs à Solta | Coletânea com o especial A Ameaça do Mecachorro e episódios das várias séries do
  Scooby-Doo em que o perigo é um robô ou uma máquina.
f378096 Date A Live II: O Festival das Estrelas da Kurumi | É o dia do festival das estrelas, e Shido dá de cara com Kurumi, a mais perigosa
  dos Espíritos. Dessa vez ela só quer um encontro: um planetário, as barracas da festa e até um casamento de mentirinha.
f381372 Coragem: A Névoa | Eustácio desenterra um amuleto, e uma névoa fantasmagórica cerca a casa para levá-lo de volta. Coragem precisa
  salvar a Muriel. Especial de Halloween em computação gráfica.
f385920 Animaniacs: Que Raiva! | Yakko, Wakko e Dot passam uma viagem de carro inteira se provocando, para desespero do Dr. Scratchansniff.
  Curta musical de 5 minutos, feito para o cinema.
f386024 O Que Há de Novo, Scooby-Doo? Vol. 7: Fantasmas na Estrada | Quatro episódios da série com a turma viajando na Máquina do Mistério.
  Muda o lugar, muda o fantasma, e o Scooby continua correndo na frente.
f388978 Urusei Yatsura: O Noivo da Nagisa | A família Fujinami abre uma casa de chá numa ilha, e a turma descobre que o lugar é assombrado
  pelo antigo dono e por Nagisa, de casamento prometido com Ryunosuke. Só que Ryunosuke é uma menina.
f388979 Urusei Yatsura: Conquiste o Coração | Ran compra balas que fazem aparecer um coração em cima de quem as come: quem pega o coração
  ganha o amor da pessoa. Lum come uma, e a turma da escola sai correndo atrás do coração dela.
f392608 O Que Há de Novo, Scooby-Doo? Vol. 1: O Macaco Espacial | Quatro episódios da série num DVD. No que dá nome ao volume, um ovo
  misterioso choca na base da NASA, na Flórida, às vésperas do lançamento de um ônibus espacial, e o macaco alienígena que sai dele quer
  impedir a viagem.
f392609 O Que Há de Novo, Scooby-Doo? Vol. 2: Que Safári! | Coletânea de episódios da série. No que dá nome ao volume, a turma vai à África
  para a Daphne gravar os bichos num safári, mas eles estão sumindo, e no lugar deles aparecem feras saídas de um pesadelo.
f392614 O Que Há de Novo, Scooby-Doo? Vol. 3: Luzes! Câmera! Confusão! | Episódios da série, na coletânea lançada no Reino Unido e na
  Austrália. No que dá nome ao volume, o Fantasma sem Rosto espanta os dublês de um filme em Hollywood, e a turma se oferece para ficar no
  lugar deles.
f392616 O Que Há de Novo, Scooby-Doo? Vol. 4: A Múmia Assusta Mais | Episódios da série, na coletânea lançada no Reino Unido e na Austrália.
  No que dá nome ao volume, a turma ajuda numa escavação no Egito, e uma múmia enfeitiça quem ela pega.
f392618 O Que Há de Novo, Scooby-Doo? Vol. 5: Esporte Assombrado | Quatro episódios da série com o esporte no meio do mistério: nem na
  arquibancada o Salsicha e o Scooby têm sossego.
f392621 O Que Há de Novo, Scooby-Doo? Vol. 6: Receita para o Desastre | Episódios da série, na coletânea lançada no Reino Unido e na
  Austrália. No que dá nome ao volume, o Salsicha ganha uma visita à fábrica dos Biscoitos Scooby, e o sonho acaba quando aparece um monstro
  feito da massa deles.
f392622 O Que Há de Novo, Scooby-Doo? Vol. 7: Prontos para Assustar | Episódios da série, na coletânea lançada no Reino Unido e na
  Austrália. No que dá nome ao volume, a turma vai a Paris para o desfile da prima da Daphne, que é levada por uma gárgula gigante.
f392626 O Que Há de Novo, Scooby-Doo? Vol. 9: O Farol Assustador | Episódios da série, na coletânea lançada no Reino Unido e na Austrália.
  No que dá nome ao volume, a turma visita o tio do Fred na beira do lago Michigan, e o fantasma de um faroleiro põe os navios em perigo.
f394253 Capitão Harlock: O Mistério da Nave Arcadia | Sozinha na escola durante as férias, a pequena Mayu toca ocarina, e a música chega à
  Arcadia, a nave do Capitão Harlock, que muda de rumo sozinha e vai para a Terra. Por que ela atende a menina? Versão maior de um episódio
  da série de 1978.
f395885 Barbie: Vamos Acampar | A Barbie leva as irmãs Skipper, Stacie e Chelsea para acampar, e nada sai como o planejado: tem gambá, tem
  chuva e tem trailer apertado. Curta de 6 minutos.
f397081 Arnold Foge da Igreja | O sermão não acaba nunca, e o Arnold escapa do banco pela imaginação. Curta de 1988 em massinha, a primeira
  aparição do menino de cabeça de bola.
f397086 A Valsa do Arnold | Na sala de aula, o Arnold olha para o nada, ao som de uma bandinha de escola que mal acerta as notas. Curta de
  1990 em massinha, anterior a Ei Arnold!.
f404561 O Pernalonga no Mundo dos Esportes | Na festa que vai premiar o atleta do ano, o Pernalonga, o Patolino e os outros mostram os seus
  melhores momentos no esporte, com trechos de curtas clássicos.
f407482 Diancie: A Princesa do Domínio dos Diamantes | Diancie, a princesa dos diamantes, está à procura do Xerneas quando ouve um Pokémon
  pedindo socorro e vai ajudar. Os Carbink, os guardas dela, percebem que a princesa sumiu e saem atrás, e os quatro acabam numa enrascada.
  É o começo da história do filme da Diancie.
f408992 Angry Birds: Filhote Cedo Madruga | Os filhotes acordam cedo atrás de uma minhoca, e ela não facilita nem um pouco.
f410714 Doctor Who: A Noite do Doutor | No meio da Guerra do Tempo, o Oitavo Doutor tenta salvar a piloto de uma nave que cai. No planeta
  Karn, uma irmandade lhe oferece uma escolha: seguir como é ou virar o guerreiro de que a guerra precisa. É a volta de Paul McGann ao
  papel.
f411354 O Que Fazemos nas Sombras: Entrevistas com Alguns Vampiros | O curta de 2005 que deu origem ao filme: três vampiros que dividem uma
  casa na Nova Zelândia explicam a uma equipe de documentário como é não poder sair de dia.
f414103 Scooby-Doo! e os Fantasmas | Três episódios de séries diferentes do Scooby-Doo só com fantasmas. Ou com gente fantasiada de
  fantasma, que é o que a Velma acha.
f414105 Scooby-Doo! e os Monstros Marinhos | Três episódios de séries diferentes do Scooby-Doo com criaturas que saem da água. O Salsicha e
  o Scooby, claro, preferiam ter ficado na areia.
f414119 O Que Há de Novo, Scooby-Doo? Vol. 3: Sustos e Pistas de Halloween | Quatro episódios da série escolhidos para o Halloween: muita
  fantasia, muito doce e monstros demais para o gosto do Salsicha e do Scooby.
f414775 Escove os Dentes, Charlie Brown | Filme educativo de 5 minutos: Charlie Brown aprende com os amigos o jeito certo de escovar os
  dentes.
f414796 Use o Fio Dental, Charlie Brown | Filme educativo de 6 minutos: a Lucy explica ao Charlie Brown por que só a escova não basta e como
  se usa o fio dental.
f415288 | Um homem usa um robô de trabalho para destruir Tóquio e aparecer na internet. A polícia manda o robô dela, o Patlabor, com um
  piloto novato. Um curta com uma equipe nova.
f417321 O Mestre: Um Curta de LEGO Ninjago | O Mestre Wu quer gravar uma entrada triunfal, mas uma galinha insiste em roubar a cena. Com a
  voz de Jackie Chan.
f419786 Doctor Who: Colisão no Tempo | A TARDIS do Décimo Doutor bate em outra TARDIS: a dele mesmo, no passado, com o Quinto Doutor dentro.
  Os dois têm poucos minutos para desfazer o nó. Curta feito para uma campanha de caridade.
f420411 O Ursinho Pooh: Sustinhos | Histórias de Halloween do Bosque dos Cem Acres, com sustos do tamanho de criança pequena.
f421150 Doctor Who: O Último Dia | Pela câmera do capacete de um soldado, o começo do último dia da Guerra do Tempo em Arcádia, a cidade
  mais protegida de Gallifrey. É o prólogo de O Dia do Doutor.
f422907 | Às vésperas da Páscoa, os bebês Looney Tunes ouvem da Vovó a história do Coelho da Páscoa e saem para procurá-lo por conta
  própria.
f423336 O Projeto Scooby-Doo | Paródia de A Bruxa de Blair: a turma some numa floresta durante um caso, e o que sobrou foram as fitas que
  ela gravou. Especial de Halloween do Cartoon Network, de 1999, com os desenhos em cenários de verdade.
f423590 | Yuu descobre que os pais vão se separar e trocar de par com outro casal. Andando pela cidade, ele vê Miki jogando tênis e passa o
  resto do dia atrás dela. É o que aconteceu antes da série, do ponto de vista dele.
f424873 Pets: O Salsicha | Curta musical de 4 minutos com o Buddy, o cachorro-salsicha da turma de Pets.
f424889 A Televisão do Norman | O porquinho-da-índia Norman passa o dia nos dutos de ar do prédio, espiando a vida dos moradores como quem
  troca de canal.
f427004 | Os moradores do Instituto da Vida Marinha dão entrevista e contam o que acham da Dory. Curta de 2 minutos de Procurando Dory.
f431335 Scooby-Doo! e as Criaturas da Neve | Três episódios gelados, de séries diferentes do Scooby-Doo: onde tem neve, tem um monstro
  escondido nela.
f439191 Assassination Classroom: A Viagem da Escola | A turma 3-E vai a Kyoto em viagem da escola e combina com um atirador profissional um
  plano para matar o professor Koro-sensei. No meio do passeio, valentões de outro colégio sequestram colegas de Nagisa. Feito antes da
  série.
f441002 Tintim na América
f441108 Os Charutos do Faraó
f441120 O Lótus Azul
f441122 O Ídolo Roubado
f441124 A Ilha Negra | Tintim leva um tiro dos homens de um avião sem matrícula e segue a pista deles até a Escócia. Lá, numa ilha com um
  castelo em ruínas, os pescadores juram que vive uma fera. Da série As Aventuras de Tintim, de 1991.
f441125 O Cetro de Ottokar | Uma pasta esquecida num banco de praça leva Tintim à Sildávia, onde há um plano para roubar o cetro do rei. Sem
  ele na festa nacional, o rei perde a coroa. Da série As Aventuras de Tintim, de 1991.
f441127 O Caranguejo das Pinças de Ouro | Uma lata de caranguejo leva Tintim a um navio que esconde um contrabando de ópio. Preso a bordo,
  ele conhece o capitão, que bebe demais e não sabe de nada: Haddock, que vai virar o melhor amigo dele. Os dois fogem juntos e vão parar no
  deserto. Da série As Aventuras de Tintim, de 1991.
f441135 A Estrela Misteriosa | Um meteorito cai no mar do Ártico com um metal que ninguém conhece. Tintim e o Capitão Haddock embarcam na
  expedição que quer chegar primeiro a ele, e um navio rival faz de tudo para passar na frente. Da série As Aventuras de Tintim, de 1991.
f441288 O Segredo do Licorne | Tintim compra a miniatura de um navio antigo para dar ao Capitão Haddock, e de repente todo mundo quer ficar
  com ela. No mastro está escondida a primeira pista do tesouro de um pirata. Da série As Aventuras de Tintim, de 1991; continua em O
  Tesouro de Rackham, o Terrível.
f441291 O Tesouro de Rackham, o Terrível | Tintim e o Capitão Haddock partem de navio atrás do tesouro do pirata. Vai junto um inventor
  distraído e meio surdo, o Professor Girassol, com um submarino em forma de tubarão. Da série As Aventuras de Tintim, de 1991, e
  continuação de O Segredo do Licorne.
f441294 As 7 Bolas de Cristal | Os sete exploradores que abriram a tumba de um rei inca caem, um a um, num sono do qual ninguém os acorda,
  sempre com cacos de cristal por perto. Tintim investiga a maldição, e o Professor Girassol desaparece. Da série As Aventuras de Tintim, de
  1991; a história termina em O Templo do Sol.
f441298 O Templo do Sol
f441317 Tintim no País do Ouro Negro
f441319 Rumo à Lua | O Professor Girassol chama Tintim e o Capitão Haddock à Sildávia, onde constrói em segredo um foguete atômico para
  levar gente à Lua. Espiões querem o projeto antes da partida. Da série As Aventuras de Tintim, de 1991; continua em Explorando a Lua.
f441331 Explorando a Lua | O foguete do Professor Girassol parte para a Lua com Tintim, Milu, o Capitão Haddock e dois passageiros que
  ninguém esperava, Dupond e Dupont. O oxigênio é pouco, e alguém da equipe trabalha para o inimigo. Da série As Aventuras de Tintim, de
  1991, e continuação de Rumo à Lua.
f441332 Perdidos no Mar | O emir Ben Kalish Ezab perde o trono e manda o filho, o endiabrado Abdallah, para o castelo do Capitão Haddock.
  Tintim e o capitão vão ao Mar Vermelho investigar e descobrem uma rede que trafica armas e pessoas. Da série As Aventuras de Tintim, de
  1991.
f441333 Tintim no Tibete
f441336 As Joias da Castafiore | O Capitão Haddock torce o pé e fica preso em casa justo quando a cantora de ópera Bianca Castafiore se
  convida para uma temporada no castelo, com a imprensa atrás. Aí a esmeralda dela some, e todo mundo vira suspeito. Da série As Aventuras
  de Tintim, de 1991.
f441337 Voo 714 para Sydney | A caminho de um congresso em Sydney, Tintim, o Capitão Haddock e o Professor Girassol aceitam uma carona no
  jato do milionário Carreidas. O avião é sequestrado e pousa numa ilha com um vulcão, onde os espera um velho inimigo. Da série As
  Aventuras de Tintim, de 1991.
f441339 Tintim e os Pícaros
f441348 O Que Há de Novo, Scooby-Doo? Vol. 10: Histórias Monstruosas | O décimo e último volume da coletânea, com mais episódios da série:
  monstros novos, armadilhas do Fred que quase nunca dão certo e alguém de máscara no final.
f448450 Gunter, a Babá | Gunter, o porco que dança de colante brilhante, toma conta dos 25 leitõezinhos da Rosita por uma noite.
f449124 Amor à Primeira Vista
f449621 O Almoço do Dante | O cachorro Dante corre atrás de um osso que parece fácil demais. Curta de 2 minutos que apresentou Viva: A Vida
  é uma Festa.
f449655 O Treinador do Eddie | Eddie, o amigo rico do Buster Moon, leva a vida na preguiça da piscina, até ganhar um treinador decidido a
  mudar tudo.
f450104 Equestria Girls: O Piano da Rarity | Rarity quer um piano de cauda na banda, com tudo o que um palco pede. Só falta quem carregue o
  piano.
f450113 Equestria Girls: Amizade Através dos Tempos | Clipe em que as meninas cantam a amizade em vários estilos, cada um com o som e a
  roupa de uma época.
f450255 Equestria Girls: A Ciência da Magia | Sunset Shimmer monta um laboratório para descobrir por que as amigas ganham orelhas de pônei
  quando tocam. Nenhuma experiência sai como ela esperava.
f450256 Equestria Girls: Pinkie Espiã | Pinkie Pie e Rainbow Dash entram escondidas na Academia Crystal para ver o que o time rival prepara.
  Discrição não é o forte da Pinkie.
f451981 Rocket Power: Corrida na Nova Zelândia | Otto, Reggie, Twister e Sam vão à Nova Zelândia para um torneio de esportes radicais. O
  rival deles é filho do homem que venceu o pai dos Rocket, anos antes, na mesma prova.
f452256 Himouto! Umaru-chan: Mais uma Vez! | Aluna perfeita na rua e preguiçosa em casa, Umaru apronta em mais algumas historinhas com o
  irmão mais velho: um travesseiro gigante, uma febre de mentira para faltar à aula e o Halloween. Episódio extra da primeira temporada.
f452361 Rocket Power: O Grande Dia | O pai de Otto e Reggie marca o casamento com a Noelani, e a data cai bem no dia em que inaugura a pista
  que os dois esperavam. É o final da série.
f455859 Como o Pernalonga Conquistou o Oeste | Em tom de documentário sério, o ator Denver Pyle conta como o Pernalonga e o Patolino foram
  os verdadeiros pioneiros do Velho Oeste, com trechos de curtas clássicos dos dois.
f455861 O Louco Mundo da TV do Pernalonga | O Pernalonga vira o chefe de uma emissora de televisão em crise e tenta achar o programa que
  salve a audiência. Com trechos de curtas clássicos.
f455863 A Dieta de Ação de Graças do Pernalonga | O Dr. Pernalonga atende quem tem medo de exagerar na ceia, e o remédio que ele receita é
  sempre o mesmo: desenho animado. Especial de TV com trechos de curtas clássicos.
f456679 Pokémon Mystery Dungeon: Exploradores do Tempo e da Escuridão | Um menino acorda transformado em Piplup num mundo onde só há
  Pokémon. Ele conhece um Chimchar, e os dois formam uma equipe de exploradores. Quando o Grovyle rouba uma das Engrenagens do Tempo, o
  tempo para naquele lugar, e a dupla vai atrás dele.
f458388 O Que Há de Novo, Scooby-Doo? Vol. 8: Zoinks! Câmera! Ação! | Quatro episódios da série: a turma passa por Hollywood, cruza com a
  banda Simple Plan, fica presa num videogame e enfrenta um mistério no Dia dos Namorados.
f459926 Digimon Adventure 3D: Grande Prêmio Digimon! | Agumon, Gabumon, Piyomon e outros Digimon disputam uma corrida em naves velozes, com
  um locutor narrando tudo. Curta de 7 minutos em computação gráfica, feito para um parque de diversões do Japão.
f460789 O Poderoso Chefinho: A Caça ao Tesouro de Tim pelo Tempo
f461833 LEGO Batman: O Cavaleiro da Mangueira | Curta de 2 minutos com o Batman de LEGO, feito para os extras de LEGO Batman: O Filme.
f461834 O Batman Não Está Tão a Fim de Você | A Arlequina apresenta um programa de entrevistas, e o Coringa vai se queixar de que o Batman
  não dá valor à relação dos dois. Curta de LEGO Batman: O Filme.
f461836 Cozinhando com o Alfred | O mordomo Alfred tenta ensinar uma receita, e o Batman não para de se meter na cozinha. Curta de LEGO
  Batman: O Filme.
f461838 Sons de Cinema: Como Se Faz? | Um minuto para mostrar, com muita cara de pau, de onde saem os sons de um filme de ação. Curta de
  LEGO Batman: O Filme.
f462387 One Piece 3D: A Montanha-Russa de Armadilhas! = One Piece 3D: Mugiwara Chase
f464154 | O hipnotizador Jango chega a uma ilha no meio de um festival de dança. Com a Marinha atrás dele e do bando de Luffy, ele hipnotiza
  a ilha inteira, e ninguém consegue parar de dançar. Curta de comédia.
f464198 | O bando de Luffy enfrenta um time de vilões, com o palhaço Buggy na frente, numa disputa de pênaltis em que vale tudo. Curta de
  comédia.
f464305 | O bando de Luffy joga beisebol contra os piratas homens-peixe, com Buggy e Mr. 2 narrando a partida. Zoro fatia a bola com as
  espadas, e o nariz de Usopp também não ajuda. Curta de comédia.
f465752 The Loud House: O Último Pedaço | Sobrou um pedaço de pizza, e há 11 irmãos na casa. O Lincoln e as irmãs brigam por ele sem
  piedade. Curta de 2 minutos.
f472897 Urusei Yatsura: O Guardião Elétrico | Mendo contrata um ninja só para ele, Shingo, que cresceu na selva e tem talentos fora do
  comum. O rapaz se apaixona pela irmã de Mendo, Ryoko, e ela aproveita para aprontar.
f472911 Urusei Yatsura: Uivando para a Lua | Lum erra a receita dos bolinhos que faz para um passeio com Ataru à luz da lua, e ele vira
  lobo. Ela precisa fazê-lo tomar o antídoto a tempo, ou ele fica assim para sempre.
f480856 O Especial de Ação de Graças do Patolino | O Patolino quer convencer o dono do estúdio a fazer a continuação de Duck Dodgers e conta
  a história inteira para ele, cena por cena.
f480976 Girls und Panzer: Esta É a Verdadeira Batalha de Anzio! | A luta de tanques entre as escolas Ooarai e Anzio, que a série só mostrou
  de passagem, contada do começo ao fim. A comandante Anchovy guarda uma arma secreta, e o time de Miho manda uma espiã descobrir qual é.
f495151 | No Polo Sul, o Décimo Segundo Doutor, que não quer mudar de corpo outra vez, encontra o Primeiro, que também não quer. Com um
  capitão tirado da Primeira Guerra, os dois vão atrás de quem congelou o tempo. É a despedida de Peter Capaldi.
f495686 O Que Há de Novo, Scooby-Doo? Vol. 4: Um Natal de Arrepiar | Quatro episódios da série, com o especial de Natal na frente: a turma
  fica presa numa cidadezinha onde ninguém comemora a data, por medo de um Boneco de Neve sem Cabeça que ataca as casas mais antigas.
f500376 Girls und Panzer: A Guerra da Arisu! | Depois do filme, Arisu, a pequena gênia dos tanques que pulou várias séries, quer saber como
  é ser uma aluna comum e pensa em mudar para a escola de Miho. Os times de lá disputam quem a recebe melhor.
f504276 A Vaca e o Frango: Proibido Fumar | O Bum de Fora aparece para convencer o Frango a fumar, e a Vaca vira a Supervaca para salvar o
  irmão. É o curta de 1995 que deu origem à série.
f504309 O Festival de Verão do Pikachu | Os Pokémon preparam um festival de verão na praia, mas falta a estrela da festa, a Azumarill.
  Pikachu, Plusle e Minun saem para buscá-la. É um dos curtas feitos para passar nos aviões de uma companhia aérea do Japão.
f504327 A Grande Aventura Misteriosa do Pikachu | Pikachu se perde num mundo estranho e encontra um Unown que também se perdeu do seu grupo.
  Ele resolve ajudar o pequeno a voltar para junto dos outros.
f511301 O Natal do Scooby-Doo | A turma fica presa pela neve numa cidadezinha onde ninguém comemora o Natal, por causa de um Boneco de Neve
  sem Cabeça que ataca as casas mais antigas. É o especial de Natal da série O Que Há de Novo, Scooby-Doo?.
f520862 Doctor Who: Clara e a TARDIS | A TARDIS não vai com a cara da Clara e esconde o quarto dela. A discussão entre as duas só piora a
  noite.
f521494 Transformers: O Retorno dos Titãs | Um robô do tamanho de uma cidade desperta em Cybertron, e só outro Titã pode pará-lo. Windblade
  junta velhos heróis para achar um. Continuação de A Guerra dos Combiners.
f527429 My Little Pony: Equestria Girls, Noite Mágica de Cinema | Três especiais num só: as meninas gravam um clipe de dança para um
  concurso, visitam as filmagens de um filme de aventura e enfrentam um espelho mágico que faz gente desaparecer.
f527939 Um Dia na Vida do Guarda Smith | O guarda do Parque Jellystone leva as tarefas do dia a sério demais. É uma versão esquisita do
  personagem, feita por John Kricfalusi, o criador de Ren & Stimpy.
f535401 Transformers: O Poder dos Primes | Megatronus, um dos primeiros Primes, quer reunir relíquias capazes de destruir todos os outros
  robôs, e o Optimus Primal precisa decidir em quem confiar. Fecha a trilogia Prime Wars.
f536552 O Caso Girassol
f536883 O Coiote e o Papa-Léguas: Dor num Instante | O Coiote compra da ACME um aparelho de teletransporte para chegar antes do Papa-Léguas,
  mas nunca aparece onde queria. Curta em computação gráfica.
f537218 My Little Pony: Pinkie Pie e a Festa das Joaninhas | Curta de 9 minutos em que a Pinkie Pie e as amigas caem na festa com as
  joaninhas.
f539172 | Usagi e Chibiusa ouvem umas meninas discutindo qual das Sailors é a mais inteligente, a mais elegante, a mais forte. Usagi jura
  que é ela em tudo. Curta que relembra cada heroína com cenas da série.
f546355 Scooby-Doo! e Amigos | Coletânea de episódios do Scooby-Doo em que a turma faz amigos pelo caminho, e todos acabam correndo do mesmo
  monstro.
f553346 Doctor Who: Enquanto Isso, na TARDIS, Parte 1 | Amy acabou de entrar na TARDIS e quer saber tudo: onde está, quem é o Doutor, por
  que uma cabine de polícia. Cena a mais da quinta temporada, logo depois do primeiro episódio.
f553351 Doctor Who: Enquanto Isso, na TARDIS, Parte 2 | Amy descobre que não foi a primeira a viajar com o Doutor e quer ver quem veio antes
  dela. Cena a mais da quinta temporada.
f562711 O Que Há de Novo, Scooby-Doo? Vol. 9: A Rota do Susto | Mais episódios da série com a Máquina do Mistério na estrada: a cada parada,
  uma cidade nova e um motivo novo para o Salsicha e o Scooby saírem correndo.
f562726 O Que Há de Novo, Scooby-Doo? Vol. 6: Matinê dos Monstros | Quatro episódios da série com cara de sessão de filme de terror antigo:
  em cada um, um monstro diferente para a turma da Mistério S/A desmascarar.
f567767 Lupin III: Lupin Ainda Está em Chamas? | Mister X, um inimigo que todos davam por morto, convida Lupin para uma corrida de carros e
  prende Fujiko. Com ele está Mamo, que quer usar uma máquina do tempo para acabar com o ladrão. Especial dos 50 anos do mangá, a partir do
  primeiro episódio da série.
f567929 A Festa de Fim de Ano do Emmet | Emmet quer levar a alegria das festas para a sua cidade destruída, e quase ninguém está no clima.
  Curta de Uma Aventura LEGO.
f568701 | Curta de 2 minutos com a Soozie, a yeti pequenininha e cheia de energia de Pé Pequeno.
f568901 Doctor Who: Os Cinco Doutores | Alguém arranca do tempo as várias encarnações do Doutor e as joga na Zona da Morte, em Gallifrey,
  com velhos amigos e velhos inimigos. Para escapar, elas precisam chegar à tumba de Rassilon. É o especial de 20 anos da série.
f571278 Scooby-Doo: Os Mistérios Originais | Os cinco primeiros episódios de Scooby-Doo, Cadê Você?, a série de 1969 em que tudo começou, a
  partir do cavaleiro negro que anda sozinho pelo museu.
f580312 Grinch: Dia de Cão no Inverno | Curta de 4 minutos com o Max, o cachorro do Grinch, aprontando na neve.
f582103 | Numa noite de lua cheia, os vampiros da família Mukami entram na mansão dos Sakamaki atrás de Yui e do sangue dela, e Ayato sai em
  sua defesa. Especial de 11 minutos.
f588204 Alien: Sozinha
f588207 Alien: Contenção | Quatro sobreviventes acordam numa cápsula de fuga, e ninguém sabe dizer direito o que aconteceu na nave. Um deles
  pode ter trazido a infecção junto.
f588209 Alien: Colheita | A tripulação de uma nave de coleta avariada tem poucos minutos para chegar à cápsula de fuga, com um alienígena a
  bordo.
f588210 Alien: Turno da Noite | Numa colônia distante, um caminhoneiro espacial que tinha sumido aparece passando mal, e o amigo o leva a um
  armazém na hora de fechar. A noite vai ser longa para a funcionária.
f588216 Alien: Espécime | Uma botânica faz o turno da noite na estufa de uma colônia, só com um cachorro, quando o alarme tranca as portas.
  Uma das amostras trouxe mais do que terra.
f606057 Peanuts no Espaço: Os Segredos da Apollo 10
f608893 Mr. Bean na Delegacia | Mr. Bean vai parar numa delegacia e, claro, não consegue ficar quieto. Esquete de 6 minutos.
f609115 Mr. Bean no Enterro | Mr. Bean chega atrasado a um enterro, senta no meio da família e faz tudo o que não se deve fazer. Especial de
  caridade de 2015.
f612632 | Sunset Shimmer e Pinkie Pie vão a um grande festival de música, brigam e são postas para fora. No dia seguinte, Sunset acorda, e é
  o mesmo dia de novo.
f613251 Pokémon Mystery Dungeon: Equipe Go-Getters, Fora do Portão!
f619432 | Os ninjas da Vila da Folha disputam uma gincana que vale uma semana de folga. Todo mundo puxa o Naruto para a próxima prova, e
  tudo o que ele quer é achar um banheiro. Curta de comédia.
f624993 Super Gidget | A Gidget, a cadelinha branca e peluda, se imagina uma super-heroína que corre para salvar o Max.
f625760 Scooby-Doo! 13 Contos Assustadores: Campo dos Gritos | Coletânea com o especial Gol de Fantasma e episódios das várias séries do
  Scooby-Doo em que o mistério acontece no meio do esporte.
f630322 | Os dinossauros já vivem soltos entre nós, e uma família acampada num parque da Califórnia recebe a visita de alguns deles bem na
  hora do jantar.
f631195 Urusei Yatsura: Sherbet em Fúria | Em Netuno, Oyuki cria pássaros que fazem sorvete, e Ran leva um deles para ganhar dinheiro na
  Terra. Cansado de trabalhar no calor do verão, o pássaro foge e destrói a moto nova de Benten, e Ran tem de achá-lo antes dela.
f631218 Urusei Yatsura: A Cabra e o Queijo | O pai de Mendo tira fotos da turma ao lado da estátua de uma cabra e desperta uma maldição da
  família: o fantasma dela vem comer as fotos, e quem aparece nelas morre. É correr para quebrar a maldição antes disso.
f631219 Urusei Yatsura: O Terrível Sarampo das Donzelas | Ataru pega uma doença de outro planeta que deixa os olhos enormes e brilhantes,
  como os das heroínas de mangá romântico. Em vez de ficar em casa, ele sai atrás das meninas e espalha a doença pela cidade.
f638440 O Pequeno Scooby-Doo, Vol. 2: O Fantasma da Televisão | Edição francesa com episódios de O Pequeno Scooby-Doo, em que a turma ainda
  é criança. No que dá nome ao volume, o mistério da vez é um fantasma que tem a ver com a televisão.
f638443 O Pequeno Scooby-Doo, Vol. 1: O Ladrão de Bicicletas | Edição francesa com episódios de O Pequeno Scooby-Doo, em que a turma ainda é
  criança. No que dá nome ao volume, uma bicicleta desaparece, e a Agência de Detetives Scooby-Doo vai atrás do ladrão.
f646767 | Um super-herói mascarado voa por Nova York, e a culpa é do Doutor: quando menino, ele engoliu uma pedra que não era de comer.
  Agora os dois enfrentam cérebros alienígenas que querem o lugar das pessoas mais poderosas do mundo.
f655025 Os Flintstones nos Anos Dourados: Diga Não | Ainda criança, a Wilma faz amizade com uma turma mais velha que oferece drogas a ela, e
  precisa aprender a dizer não. Especial educativo de 1988.
f655731 Code Geass: Rebelião Negra, Edição Especial | A primeira temporada de Code Geass resumida num filme de 2 horas, do ponto de vista de
  Lelouch: o príncipe exilado que ganha o poder de dar ordens que ninguém desobedece e, com a máscara de Zero, começa uma revolta contra o
  Império da Britannia.
f655797 American Dad: A Nova CIA | O agente Stan Smith apresenta, num vídeo institucional de 3 minutos, como é trabalhar na CIA. Curta de
  divulgação da estreia da série.
f655921 O Conto de Natal do Alvin | A versão dos esquilos para Um Conto de Natal: Alvin só pensa nos presentes que vai ganhar, e, de noite,
  três fantasmas vêm ter uma conversa com ele.
f657273 Angry Birds: Ao Vivo | Curta de 3 minutos, da época do segundo filme, com os Angry Birds numa transmissão ao vivo pela internet.
f665578 O Carnaval Fantasma do Pikachu | Num piquenique, Pikachu e os amigos dão com um festival diferente, cheio de Pokémon fantasmas, como
  o Gastly, o Gengar e o Banette.
f665579 O Clube de Exploração do Pikachu | Pikachu, Piplup, Turtwig e os amigos saem para nadar num rio, mas um vento forte separa a turma.
  Cada grupo entra por um lado da mesma caverna, e começa a exploração.
f665580 A Grande Aventura no Gelo do Pikachu | É dia de praia para Pikachu e os amigos, até que uma nevasca cobre tudo de gelo e separa a
  turma. Enquanto um procura o outro, aparece no caminho um castelo de gelo.
f665581 A Grande Busca Brilhante do Pikachu | Pikachu e Piplup trombam com uma Pichu e uma Smoochum e, na confusão, some uma joia. A turma
  sai à procura dela, com o Meowth e os amigos dele atrás do mesmo tesouro.
f665584 A História da Ponte de Verão do Pikachu | Numa cidade com uma grande ponte levadiça, Oshawott e Tepig comem as frutas que a Gothita
  e o Darumaka tinham juntado. A turma atravessa a ponte para buscar outras na floresta, com o Meowth querendo roubá-las, até que a ponte se
  ergue.
f675304 Dragon Ball Z: Especial de Férias de Verão | Goku e Gohan, de smoking, apresentam um programa que relembra os filmes de Dragon Ball
  e de Dragon Ball Z feitos até ali. O especial passou na TV do Japão em 1992, para divulgar o sétimo filme do Dragon Ball Z.
f687215 | O Mickey e a Minnie recordam as férias, que quase nunca saem como o planejado. Curta de 10 minutos.
f687936 One Piece: Ilha Gloriosa | O caminho do bando até o começo do filme One Piece: Z. No mar, Luffy e os amigos enfrentam um monstro
  marinho com cara de cavalo e esperam Sanji transformá-lo em jantar. Curta de 11 minutos.
f689535 Os Jetsons: Dia de Pai e Filho | George Jetson tira o dia para ficar com o filho Elroy, do jeito torto dele. Curta de John
  Kricfalusi, o criador de Ren & Stimpy.
f689537 O Catatau e o Homem | Curta de 7 minutos com o Catatau, o amigo do Zé Colmeia, no papel principal.
f697885 Pokémon Mystery Dungeon: Exploradores do Céu, Além do Tempo e da Escuridão | Continua a história de Exploradores do Tempo e da
  Escuridão. Piplup e Chimchar, agora uma equipe mais forte, juntam-se ao Grovyle e partem para uma terra escondida, para impedir que o
  tempo seja destruído.
f697932 Os Padrinhos Mágicos: Abracatástrofe! | Para comemorar um ano com os padrinhos, Timmy ganha um bolinho mágico que dá um desejo sem
  regra nenhuma. O bolinho cai nas mãos erradas: as do professor Crocker.
f698940 Naruto x UT | As lutas de Naruto e Sasuke, desde a infância, lembradas ao som de uma música até os dois se enfrentarem de novo.
  Curta de 6 minutos que uma loja do Japão dava a quem comprava as camisetas do Naruto.
f699249 Naruto: A Encruzilhada | Durante a missão de achar um homem desaparecido, Sakura é levada por ninjas desconhecidos. Com Kakashi
  preso numa armadilha, Naruto e Sasuke têm de deixar a rivalidade de lado para salvá-la. Em computação gráfica, com a turma ainda criança.
f699254 Naruto: Madara contra Hashirama | Os dois ninjas que fundaram a Vila da Folha viram inimigos. Madara volta com a Raposa de Nove
  Caudas para enfrentar Hashirama, numa luta que muda até a paisagem. Curta de 10 minutos.
f701087 As Incríveis Aventuras do Inspetor Bugiganga | Três casos do Inspetor Bugiganga reunidos num vídeo de 1986: o detetive cheio de
  engenhocas não percebe nada, e quem atrapalha os planos do Dr. Garra é a sobrinha Penny, com o cachorro Crânio.
f704882 Predadores: Momentos da Captura | Em quadrinhos animados, o que cada um dos personagens de Predadores fazia na Terra no instante em
  que foi levado para o planeta de caça.
f704935 Predadores: Crucificado | Como o Predador que aparece amarrado a um totem, no filme, foi vencido pelos da própria espécie.
  Quadrinhos animados de 2 minutos.
f708335 Aqua Teen Hunger Force: Oitenta Minutos de um Filme Totalmente Diferente
f719465 Jonny Quest: O Tempo Está Acabando | Curta de 3 minutos com a turma de Jonny Quest, feito para o Cartoon Network em 2001.
f722812 Trolls: Tiny Diamond Volta às Aulas | O caçula Tiny Diamond, que nasceu ontem e já se acha adulto, vai para a escola e tenta mandar
  na turma. Curta de 4 minutos.
f735364 O Poderoso Chefinho: Pegue Aquele Bebê! | Você é candidato a uma vaga na Baby Corp, e o Chefinho aplica o teste: em cada missão,
  quem assiste escolhe o que fazer, até descobrir que cargo combina com você. Especial interativo.
f749128 A Floresta Malvada: Uma História de Halloween dos Descendentes | Na noite de Halloween, Mal, Evie, Carlos e Jay entram numa floresta
  assustadora e dão de cara com um cavaleiro sem cabeça. Animação de 5 minutos com bonecos.
f753515 Sonic: A Volta ao Mundo em 80 Segundos | O Sonic conta, num curta de 2 minutos, a volta relâmpago que deu pelo mundo. Feito para os
  extras de Sonic: O Filme.
f760048 One Piece: Episódio de Alabasta, o Prólogo | Os 15 minutos que a TV do Japão pôs antes do filme de Alabasta: em Whisky Peak, um
  lugar cheio de caçadores de recompensas, o bando de Luffy conhece a princesa Vivi e vira alvo da organização Baroque Works.
f760775 Jimmy Neutron: O Menino-Foguete Fujão | De castigo por causa de uma invenção, Jimmy Neutron foge de casa no próprio foguete e
  descobre que o espaço é bem menos divertido do que parecia. O curta que deu origem ao filme e à série.
f761432 Ninjago: Entra o Ninja | Curta de 2 minutos dos ninjas de LEGO que brinca com os filmes de kung fu.
f769922 Detetive Conan: A Viagem Escolar Escarlate | De volta ao próprio corpo por uns dias, Shinichi vai com Ran e a turma na viagem da
  escola a Kyoto. Lá, começa a morrer gente ligada a um filme sobre um tengu, um monstro das lendas. Dois episódios da série reunidos num
  filme.
f773935 Spirit, Cavalgando Livre: Aventura a Cavalo | Ladrões de cavalos levaram a égua da Maricela, e a Lucky e as amigas vão atrás deles.
  Especial interativo, em que quem assiste escolhe o caminho.
f774658 As Histórias Mais Assustadoras do Scooby-Doo | Uma hora e meia de episódios antigos, de Scooby-Doo, Cadê Você? e O Show do
  Scooby-Doo, escolhidos entre os mais assustadores.
f779813 One Piece Gold: Episódio 0 | A caminho de Gran Tesoro, a cidade dos cassinos, o bando de Luffy faz um churrasco no navio e inventa
  uma competição. Curta que vem antes do One Piece Gold: O Filme.
f791427 As Férias de Inverno do Pikachu | Duas histórias de neve. Na véspera do Natal, os treinadores saem e deixam os Pokémon cuidando da
  casa, e a bagunça acaba com a árvore e com as luzes da festa. Na outra, a turma passa o dia brincando de trenó na montanha.
f791437 As Férias de Inverno do Pichu e do Pikachu 2001 | Três histórias de inverno. Uma bola de neve espalha os presentes de um Delibird, e
  a turma tem de achar todos antes do Natal; um boneco de neve com a cara do Snorlax ganha vida; e, na cidade grande, o mais novo dos irmãos
  Pichu sai voando com uns balões.
f801735 Cinema em Família: Chapeuzinho das Cavernas | Em sombras na parede, a Eep vira a Chapeuzinho Vermelho: atravessa a selva para levar
  um pão à caverna da avó, com criaturas famintas à espreita. Curta de Os Croods 2.
f801876 Querido Diário: As Primeiras Pegadinhas do Mundo | Um acidente bobo mostra a Eep e Dawn como é engraçado assustar os outros, e as
  duas inventam a pegadinha, com as famílias de vítimas. Curta de Os Croods 2.
f803975 Ei Arnold!: O Piloto | Sem querer, Arnold derruba o valentão Harold com uma bola de beisebol, e ele promete a surra para dali a 24
  horas. O curta de 1996 que abriu caminho para a série.
f805001 Doctor Who: O Grande Detetive | Na Londres vitoriana, Madame Vastra, Jenny e Strax levam casos estranhos ao Doutor, que jura que se
  aposentou. É o prólogo do especial de Natal de 2012.
f810007 Equestria Girls: Dia Perfeito para se Divertir | Clipe em que as meninas passam o dia entre os brinquedos e as barracas da festa da
  escola.
f828899 Metalocalypse: O Exército da Doomstar
f831978 Os Smurfs: Especial de Halloween | Na véspera de Halloween, o Smurf mais preguiçoso da vila sai atrás de folhas vermelhas e adormece
  no bosque, bem quando Gargamel e a bruxa Hogatha estão por perto.
f836586 | O Marty ouve boatos sobre o morcego que acabou de chegar ao zoológico e decide proteger os amigos dele. Especial de Halloween com
  o Alex, o Marty, a Glória e o Melman ainda filhotes.
f854456 Bob's Burgers: Meu Bumbum Está com Febre | No show de talentos da escola, Tina, Gene e Louise cantam uma música sobre o próprio
  bumbum, e o Sr. Frond tenta de tudo para desligar o som. Curta que passou nos cinemas antes do filme.
f860716 O Clube das Winx: A Fênix das Sombras | Lorde Darkar, a Fênix das Sombras, volta para dominar o mundo da magia, e as Winx ganham a
  ajuda das pixies. Especial que reconta a segunda temporada.
f878357 Minions e Monstros | Os Minions entram num jogo de RPG de mesa e se imaginam heróis de espada e escudo contra os monstros.
f880871 O Melhor de Os Novos Filmes do Scooby-Doo | Quinze episódios de Os Novos Filmes do Scooby-Doo, em quatro discos. Em cada um, a turma
  resolve o mistério com a ajuda de um convidado famoso.
f893181 Beavis e Butt-Head no Dia de Ação de Graças | O apresentador Kurt Loder tenta comandar a cobertura do desfile de Ação de Graças em
  Nova York, e a MTV inventou de chamar Beavis e Butt-Head para ajudar.
f911928 | Especial de Natal da Turma da Mônica, de 2010, com a Mônica, o Cebolinha, a Magali e o Cascão às voltas com a noite mais esperada
  do ano.
f916556 Equestria Girls: Balance o Rabo | Clipe da banda das meninas: cada uma imagina um tema diferente para a festa da escola, e no fim
  todas dividem o mesmo palco.
f916691 Equestria Girls: Na Amizade e nos Jogos Vale Tudo | Rarity costura um uniforme atrás do outro para a equipe da escola nos Jogos da
  Amizade, e as amigas viram modelos.
f916706 Equestria Girls: Dia de Pôr a Faixa | A Escola Canterlot se enfeita para os Jogos da Amizade, e pendurar uma simples faixa dá mais
  trabalho do que parecia.
f916805 Equestria Girls: Pinkie na Batida | De tanto batucar em tudo o que vê, Pinkie Pie quase enlouquece as amigas, até alguém ter a ideia
  de sentá-la numa bateria.
f916829 Equestria Girls: Duelo de Guitarras | Rainbow Dash e Trixie querem a mesma guitarra numa loja de música e decidem quem fica com ela
  num duelo.
f916833 Equestria Girls: O Baixo da Applejack | O baixo da Applejack foi vendido por engano, e os irmãos Flim e Flam só devolvem se ela
  tocar melhor que eles.
f924848 Sherlock: Feliz Regresso | Sherlock foi dado como morto há dois anos, mas casos impossíveis vêm sendo resolvidos pelo mundo, cada
  vez mais perto de Londres. Só o Anderson acredita que é ele. Prólogo da terceira temporada.
f925539 O Grande Momento do Bidoof | Um Bidoof desastrado não se encaixa em lugar nenhum, até entrar para o time de alguém. Mas só o chamam
  para tirar árvores e pedras do caminho. Quando o resto do time fica fora de combate num grande torneio, sobra para ele.
f927824 Mr. Bean Faz uma Prova | Mr. Bean se senta para uma prova importante com tudo o que precisa, menos as respostas. Esquete de 9
  minutos.
f927830 Mr. Bean Vai a uma Estreia | Mr. Bean está na fila de convidados de uma estreia de gala e quer causar boa impressão. Esquete de 6
  minutos.
f931633 Sing: Volte para Casa | Curta de Natal de 2 minutos com a turma de Sing, sobre a vontade de estar em casa nas festas.
f938608 Timão e Pumba: Stand by Me | O Timão canta Stand by Me numa boa, enquanto o Pumba sofre um acidente atrás do outro logo ali do lado.
  Curta de 3 minutos.
f939263 Uma Ondulação no Tempo | Numa batalha contra um Cubone, o choque do Pikachu acerta sem querer um Celebi, e ele e Ash vão parar no
  futuro. Lá, os dois seguem o Celebi por um lugar abandonado, onde os Pokémon são estátuas cobertas de cristal.
f945322 Somente para os Olhos do Gunter | O porco Gunter se imagina num filme de espião, com direito a missão secreta, charme e muita dança.
f948713 The Last Kingdom: Sete Reis Devem Morrer
f951147 Scooby-Doo no Dia dos Namorados | Coletânea de episódios do Scooby-Doo para o Dia dos Namorados: histórias em que o amor está no ar,
  e um monstro também.
f962406 Os Padrinhos Mágicos: Ídolo das Fadas | Cansados dos pedidos do Timmy, Cosmo e Wanda se demitem, e um concurso de canto no Mundo das
  Fadas vai escolher quem fica com o lugar deles. O gênio Norm está de olho na vaga.
f963806 Detetive Conan: Amor na Polícia, a Véspera do Casamento | A história de Sato e Takagi, os dois policiais que demoraram anos para se
  acertar, contada com cenas de vários episódios da série. Feita para lembrar tudo antes do filme Detetive Conan: A Noiva de Halloween.
f979296 Sonic e o Drone do Ferro-Velho | Sonic, Tails e Knuckles acham no ferro-velho um drone do Dr. Robotnik que se remontou sozinho, quer
  dominar o mundo e escreve poesia. Curta ligado a Sonic 2: O Filme.
f981424 Os Caras Malvados: O Rubi Marasquino | O Sr. Lobo e o Sr. Cobra leem no jornal sobre uma joia valiosíssima e bem protegida. A turma
  decide roubá-la debaixo do nariz da chefe de polícia. Curta de 4 minutos.
f995329 Torvill e Bean
f1014345 Os Padrinhos Mágicos: Bebê a Bordo | Timmy deseja que Cosmo e Wanda tenham um bebê, o primeiro do Mundo das Fadas em milhares de
  anos. Nasce o Poof, e logo aparece quem queira o poder dele.
f1017204 Naruto: O Dia em que Naruto Virou Hokage | É o dia da posse de Naruto como Hokage, e ele perde a hora. Em casa, Boruto e Himawari
  brigam por causa de um bicho de pelúcia, e a confusão pode fazer o pai perder a própria festa. Curta de 11 minutos.
f1018814 O Minion Pós-Moderno | Sem querer, um Minion estraga uma obra de arte e vira a nova sensação das galerias. Quando o crítico se
  encanta por outro artista, ele faz de tudo para voltar aos holofotes.
f1025294 O Scooby-Doo na Cidade com os Harlem Globetrotters | Extra de DVD com 9 minutos: dois jogadores de verdade dos Harlem Globetrotters
  mostram truques com a bola, entre cenas do desenho em que o time ajuda a turma do Scooby.
f1051942 One Piece: A Queda de Luffy! A Aventura no Umbigo do Mar | O bando de Luffy acha um buraco no meio do oceano, com uma ilha no fundo
  e um tesouro que realiza desejos. Só que ele é guardado por monstros do mar, que acordaram quando um pirata tentou roubá-lo anos antes.
f1053546 Ben 10: Ladrões de Trailer | Dois ladrões tentam levar o trailer da família enquanto o vovô Max está fora. Azar deles: o Ben está
  lá dentro e vira o Quatro Braços.
f1053683 Ben 10: Hora do Lanche | O lanche do Ben fica preso na máquina, e ele vira o Massa Cinzenta para entrar lá e buscar.
f1053687 Ben 10: Lições de Sobrevivência | A fogueira apagou, e o vovô Max manda o Ben acendê-la de novo sem usar o Omnitrix. A tentação de
  virar o Chama é grande.
f1053703 Ben 10: Guerra do Rádio | Ben e Gwen não aguentam mais a música do vovô Max na viagem, e o Ben resolve dar um jeito no rádio.
f1053705 Ben 10: Uma Noite no Trailer | Curta de 2 minutos da série, com o Ben, a Gwen e o vovô Max na estrada.
f1053706 Ben 10: Bom Faro | Um ladrão arranca a bolsa de uma senhora, e o Ben vira o Besta para correr atrás dele. A perseguição é mais
  difícil do que parecia.
f1053707 Ben 10: Que Comecem os Jogos | Curta de 2 minutos da série, com o Ben, a Gwen e o vovô Max em mais uma parada da viagem.
f1053739 Ben 10: Cuidado, Frágil | Curta de 2 minutos da série, com o Ben, a Gwen e o vovô Max em mais uma parada da viagem.
f1053741 Ben 10: Destruição Alienígena, o Curta | Curta de 2 minutos ligado ao filme Ben 10: Destruição Alienígena.
f1053745 Ben 10: Confusão na Estrada | Curta de 3 minutos com o Ben, a Gwen e o vovô Max de volta à estrada.
f1083060 LEGO Piratas do Caribe: As Lorotas do Capitão Jack | O capitão Jack Sparrow conta as suas façanhas de um jeito que ninguém
  acredita, em histórias curtas com peças de LEGO.
f1093017 A Jornada de um Sonho | Um menino sonha com o mundo dos Pokémon e vive nele uma aventura com o pai. O curta foi feito na China,
  para o dia do Pokémon.
f1106225 Uma Noite com a Turma do Scooby-Doo | Extra de 7 minutos do DVD de Aloha, Scooby-Doo!, com a turma toda da Mistério S/A.
f1106299 A Aranha Interior: Uma História do Aranhaverso
f1108794 | A nova aventura do coala Buster Moon e da sua trupe de cantores, depois de Sing 2.
f1109206 | O terceiro filme do Max, do Duke e dos outros bichos que aprontam quando os donos saem de casa.
f1142667 | Curta de 2 minutos, de 1980, dos desenhos de Mauricio de Sousa.
f1143894 Jornada nas Estrelas: A Jaula | O primeiro piloto da série, que a emissora recusou: a Enterprise do capitão Christopher Pike atende
  um pedido de socorro e cai na armadilha de seres que criam ilusões. Só Spock ficou para a série.
f1147403 | Especial em que Ladybug e Cat Noir deixam Paris para uma aventura no Rio de Janeiro.
f1147406 | Especial em que Ladybug e Cat Noir deixam Paris para uma aventura em Dakar, no Senegal.
f1151609 Steven Universo: O Piloto | Steven ganha uma relíquia que volta no tempo e a usa para o que mais importa: responder à altura uma
  provocação do Lars. É a primeira versão do desenho, com outro traço.
f1154625 Scooby-Doo contra Coragem: A Maratona do Susto | Programa especial do Cartoon Network, do Halloween de 2000: o Scooby-Doo e o
  Coragem, o Cão Covarde, disputam qual dos dois é o cachorro mais assustador, e o público escolhe o vencedor.
f1156621 | As quatro Tartarugas do desenho de 2023 voltam, agora conhecidas na cidade e com um novo inimigo à vista: o Destruidor.
f1157160 Hora de Aventura: A Varinha | Finn e Jake acham uma varinha mágica que sai do controle e precisam até do Rei Gelado para dar um
  jeito nela. Curta de 2 minutos.
f1164940 | A continuação do filme animado de 2023, em que Marinette e Adrien, a Ladybug e o Cat Noir, defendem Paris sem saber quem é o
  outro.
f1166052 As Histórias Mais Assustadoras do Scooby-Doo | Uma hora e meia de episódios antigos, de Scooby-Doo, Cadê Você? e O Show do
  Scooby-Doo, escolhidos entre os mais assustadores.
f1171423 LEGO Jurassic Park: A Versão Não Oficial
f1187493 LEGO Jurassic World: O Resgate da Blue | O vulcão da Ilha Nublar entra em erupção, e Owen e Claire correm para tirar a velociraptor
  Blue de lá. Curta de 3 minutos feito com peças de LEGO.
f1199446 Detetive Pikachu e o Mistério do Pudim Desaparecido | Pikachu está gravando a sua rotina da manhã quando Tim aparece procurando o
  pudim, que sumiu da geladeira. Os dois veem de novo o que foi gravado para descobrir quem o pegou.
f1200761 Doctor Who: A Meditação do Doutor | Na Idade Média, o Doutor deveria meditar antes de encontrar um velho inimigo. Em vez disso,
  manda cavar um poço, conta histórias e enrola o quanto pode. É o prólogo da nona temporada.
f1204864 Doctor Who: Especial de Caridade de 2023 | O Décimo Quarto Doutor cai sem querer no planeta Skaro no dia em que Davros apresenta a
  sua nova criação, os Daleks, e acaba dando uns palpites.
f1205983 Frozen 4 | O quarto filme de Frozen, que a Disney já anunciou como a continuação do terceiro.
f1206880 Doctor Who, A Noite e o Doutor: Noite Ruim | Amy acorda de madrugada com o telefone da TARDIS e encontra o Doutor chegando de uma
  festa, com um peixinho dourado que talvez seja alguém importante.
f1206885 Doctor Who, A Noite e o Doutor: Boa Noite | Sem sono, Amy pergunta ao Doutor o que ele faz enquanto ela dorme e conta que se lembra
  de duas vidas diferentes. Ele a leva então a uma noite triste da infância dela.
f1206891 Doctor Who, A Noite e o Doutor: A Primeira Noite | O Doutor busca River Song na prisão para o primeiro passeio dos dois, e a noite
  se complica quando aparecem outras versões dela.
f1206898 Doctor Who, A Noite e o Doutor: A Última Noite | River Song entra na TARDIS em momentos diferentes da vida, todos na mesma noite, e
  o Doutor tenta impedir que uma encontre a outra.
f1206935 Doctor Who: Prólogo de Vamos Matar Hitler | Amy deixa um recado no telefone da TARDIS, pedindo notícias da filha. O Doutor escuta e
  não tem coragem de atender.
f1206946 Doctor Who: A Vida dos Pond | Cinco cenas do dia a dia de Amy e Rory entre uma visita e outra do Doutor, com telefonemas fora de
  hora e um Ood dentro de casa. Vem logo antes da sétima temporada.
f1206977 Doctor Who: Ela Disse, Ele Disse | Clara e o Doutor falam, cada um na sua vez, do segredo que enxergam no outro. É o prólogo de O
  Nome do Doutor.
f1206983 Doctor Who: Deuses da Chuva | O Doutor queria um jantar tranquilo com River Song, mas os dois pousam num planeta em que os deuses
  da chuva pedem um sacrifício.
f1207417 No Mundo da Lua | Vetor, o vilão do primeiro Meu Malvado Favorito, continua preso na Lua e tenta de tudo para voltar para casa.
f1212859 Doctor Who: Bom como Ouro | No meio do revezamento da tocha olímpica, um corredor entra na TARDIS, e um Anjo Lamentador vem atrás
  dele. A história foi escrita por crianças, vencedoras de um concurso da BBC.
f1213188 LEGO Ninjago: Time dos Sonhos | Os ninjas se juntam aos heróis de LEGO DREAMZzz para enfrentar o Rei dos Pesadelos. É o encontro
  das duas séries.
f1223722 Jonny Quest: O Teste de 1995 | Teste de câmera, de pouco mais de um minuto, para um filme de Jonny Quest com atores de verdade,
  escrito por Fred Dekker. O filme acabou não saindo.
f1230477 Given, o filme: Hiiragi Mix = Given Movie: Hiiragi Mix
f1237982 South Park: O Piloto que Não Foi ao Ar | A primeira versão do primeiro episódio, feita toda com recortes de papel: extraterrestres
  põem uma sonda no Cartman e levam o irmãozinho do Kyle.
f1239022 A Volta para Casa | O Ano-Novo chinês está chegando, e as pessoas e os seus Pokémon atravessam a cidade para chegar em casa a tempo
  da festa com a família.
f1258031 | O terceiro filme animado de Ladybug e Cat Noir para o cinema.
f1271927 A Era do Gelo: A Última Aventura do Scrat | Na despedida do estúdio que o criou, o Scrat finalmente fica sozinho com a noz. Cena de
  menos de um minuto.
f1280608 A Morte do Demônio: A Ira | Mais um filme da série de terror A Morte do Demônio, em que ler o livro errado em voz alta nunca acaba
  bem.
f1287324 | Futaro vai ao Havaí em lua de mel, e as cinco irmãs Nakano vão junto. Nem a viagem nem a volta para casa saem como o planejado.
  Continua The Quintessential Quintuplets: O Filme.
f1288438 | Godzilla e Kong, que já aprenderam a lutar do mesmo lado, encaram uma ameaça que vem do espaço. Depois de Godzilla e Kong: O Novo
  Império.
f1291201 As Meninas Superpoderosas: Fuzzy Confusão | Furioso por perder um concurso de geleias, o caipira cor-de-rosa Fuzzy Confusão cria
  uma arma que transforma tudo em carne e ataca a cidade. É o primeiro curta das Meninas para a TV, de 1995.
f1291206 | Um gorila foge do zoológico, e Johnny Bravo diz que é super-herói para impressionar a moça que cuida dos bichos. Agora ele
  precisa capturar o gorila. É o primeiro curta do personagem, de 1995, e dele nasceu a série.
f1291210 Dino: Fora de Casa | O Dino leva a culpa pelo que um gato apronta e passa a noite tentando pôr o bicho para fora. Curta de 1995 com
  o dinossauro dos Flintstones.
f1296148 Doctor Who: Uma Amiga do Futuro | Escondidos de um Dalek num corredor, o Doutor e a novata Bill Potts têm dois minutos para
  conversar. É a primeira aparição da Bill.
f1308681 Dan Da Dan: Primeiro Encontro
f1325594 Fim de Jogo, de Novo e de Novo | Os Minions acham, na casa do Gru, um controle de videogame que comanda quem estiver por perto e
  começam a controlar uns aos outros.
f1325595 O Aniversário do Benny | Benny fica preso no mesmo dia, o do aniversário dele, e a festa dos Minions sai diferente, e pior, a cada
  volta.
f1329745 Os Padrinhos Mágicos: O Desejo Secreto do Timmy | O Mundo das Fadas descobre que Timmy fez, escondido, um desejo que mudou a vida
  de todo mundo, e leva o menino a julgamento.
f1330300 As Meninas Superpoderosas: Aula de Crime | A gangue das amebas quer ser perigosa, mas não acerta um crime sequer. As Meninas, com
  pena, resolvem ensinar como se faz. Curta de 1996, anterior à série.
f1356435 Em Busca da Lua | Pikachu vê um Lunala passar voando e descobre que é dia do Festival da Lua. Ele vai atrás para ver a lua mais de
  perto e, no caminho, encontra outros Pokémon com a mesma ideia.
f1359126 Os Irmãos Pichu em Pânico na Festa | O Meowth dá uma festa, e os irmãos Pichu não foram convidados. Eles e os amigos saem atrás de
  um convite, e tudo dá errado no caminho. O desenho só existe dentro de um jogo do GameCube, o Pokémon Channel, dividido em cinco partes.
f1375246 Avatar: Batalha de Dobras | Versão em miniatura e cômica de Avatar: a turma compete para ver qual dobra é a melhor, e o Sokka entra
  na disputa mesmo sem dobrar nada.
f1385922 Avatar: Romance na Escola | Versão em miniatura e cômica de Avatar: numa escola, Katara procura um par para o baile, e os
  candidatos não param de brigar.
f1385924 Avatar: Duelo no Pântano | Versão em miniatura e cômica de Avatar: os dobradores do pântano entram em cena, e o Sokka acha que
  finalmente vai se dar bem no amor.
f1389764 | Azrael, o substituto que o próprio Bruce Wayne escolheu, passou de todos os limites com a capa do Batman. Recuperado, Bruce
  decide tomá-la de volta. É o fim da trilogia A Queda do Morcego.
f1397163 | Num mundo em que Zeon ganhou a guerra, a estudante Amate conhece Nyaan, uma refugiada, e acaba no comando de um Gundam, em duelos
  proibidos de robôs ao lado do misterioso Shuji. O filme junta partes da série de 2025, com cenas só dele.
f1406673 O Clube das Winx: A Vingança das Trix | As bruxas Trix descobrem que Bloom guarda o poder do dragão e fazem de tudo para tirá-lo
  dela. Especial que reconta a primeira temporada.
f1406675 O Clube das Winx: A Batalha de Magix | Com o poder que roubaram da Bloom, as Trix lançam um exército de monstros contra Magix, e as
  escolas de magia se juntam para defender a cidade. Especial que reconta a primeira temporada.
f1417421 | A turma dos Caras Malvados precisa chegar na hora a uma entrevista com a justiça para provar que mudou de vida. O caminho não
  ajuda. Curta de 5 minutos, entre o primeiro e o segundo filme.
f1428221 Os Fantasmas se Divertem 3 | O terceiro filme do fantasma Beetlejuice.
f1434936 Continuação de Alien: Romulus | A continuação de Alien: Romulus, o filme de 2024.
f1469064 Diário de Pokécologia
f1471626 Alien: Covenant, Prólogo: Phobos | Antes da viagem, a tripulação da Covenant passa por um teste secreto que mede como cada um reage
  ao medo.
f1490213 Demon Slayer: Kimetsu no Yaiba - A Batalha Decisiva do Distrito do Entretenimento | Tanjiro, Nezuko, Zenitsu e Inosuke lutam ao
  lado de Tengen Uzui, o Hashira do Som, contra a Lua Superior que se esconde num bairro de casas noturnas. A parte final desse arco da
  série, num filme de 2 horas.
f1493566 Pokémon: Pikachu e Amigos | Não é um filme: é uma coleção americana de DVDs com episódios da série Pokémon, de temporadas
  diferentes. Cada disco é dedicado a um Pokémon.
f1495506 Bob Esponja: Pedido na Mesa | O Bob Esponja se encanta com a campainha do balcão do Siri Cascudo e não para mais de tocar. Quem
  sofre é o Lula Molusco. Curta de 3 minutos, sem falas.
f1504349 | A continuação do filme com atores da menina havaiana Lilo e do Stitch, o alienígena azul que ela adotou achando que era um
  cachorro.
f1509671 Novo filme de Jogos Mortais | O próximo filme da série Jogos Mortais.
f1510501 Garfield: Fora de Casa 2 | A continuação de Garfield: Fora de Casa, o desenho de 2024.
f1511675 Kingdom 5: O Choque das Almas | Vários reinos se unem para acabar com Qin de uma vez, e o jovem comandante Shin ajuda a defender o
  desfiladeiro que protege a capital. É a maior batalha da série até aqui.
f1517479 My Little Pony: Tudo Cor-de-Rosa | O aniversário da Pinkie Pie está chegando, e as amigas preparam uma festa surpresa com tudo na
  cor preferida dela.
f1520491 Ganância Americana: James McGill | Um episódio de mentira de um programa policial de verdade, narrado por Stacy Keach, conta a
  ascensão e a queda do advogado Jimmy McGill, o Saul Goodman, com depoimentos de quem o conheceu.
f1525907 LEGO Ninjago, Lendas: A Jornada Monstruosa de Kai | Depois da Fusão dos mundos, Kai fica perdido na Terra dos Monstros e precisa
  passar por criaturas cada vez mais estranhas para voltar para casa.
f1529650 Krypto Salva o Dia! Confusão no Natal | O Krypto mexe num presente que não devia, e a bagunça estraga a festa de Metrópolis
  inteira.
f1529651 Krypto Salva o Dia! Catástrofe no Litoral
f1529804 Os Simpsons na Balenciaga = The Simpsons | No aniversário da Marge, o Homer pede à grife Balenciaga a peça mais barata que ela
  tiver. O estilista gosta tanto da carta que leva Springfield inteira para a passarela, em Paris. O curta foi feito para o desfile da marca
  em 2021.
f1533611 | A Chorona, o fantasma da mãe que procura os filhos, volta em mais um filme do universo de Invocação do Mal.
f1543542 Valiente: Uma História de Tracker
f1554353 | A família mais famosa da televisão dá de cara com o próprio futuro, e ele não é nada bonito. É o segundo filme dos Simpsons para
  o cinema, vinte anos depois do primeiro.
f1571826 ZOMBIES 5: Segredos do Mar | O quinto filme da série musical da Disney sobre humanos e monstros que aprendem a viver juntos.
f1575968 LEGO Jurassic World: Problema em Dobro | Owen e Claire cuidam do parque da Ilha Nublar enquanto dois vilões se juntam para roubar
  os dinossauros. Vem depois da série A Lenda da Ilha Nublar.
f1577603 Breaking Bad: Garotas e Armas | De onde saiu o revólver que Jesse Pinkman passa a carregar? Cena a mais da série, de 9 minutos, com
  a resposta.
f1591771 | O terceiro filme da coelha policial Judy Hopps e da raposa Nick Wilde.
f1610597 Predadores: Os Escolhidos | Quadrinhos animados de 5 minutos, feitos para o disco de Predadores, sobre as pessoas escolhidas para
  virar caça.
f1615938 A Assombração do Hotel Transilvânia | Coisas estranhas acontecem no hotel, e desta vez não são obra dos hóspedes. O Drácula e a
  turma procuram um fantasma de verdade.
f1617393 Ninjago: O Voo do Dragão Ninja | Curta de 2 minutos com os ninjas de LEGO voando nos seus dragões.
f1617397 Ninjago: Os Novos Mestres do Spinjitzu | Curta de 2 minutos: os ninjas de LEGO mostram ao Sensei Wu o que já aprenderam do
  Spinjitzu.
f1620281 Doctor Who: O Fim do Tempo | O Mestre volta, com fome e mais perigoso do que nunca, e uma profecia diz que o Décimo Doutor vai
  morrer quando ouvir quatro batidas. É a despedida de David Tennant, com o velho Wilfred ao lado dele.
f1624795 Doctor Who: Resolução | Na virada do ano, dois arqueólogos ingleses acordam sem querer uma criatura enterrada ali há mais de mil
  anos. A Doutora a reconhece na hora: é um Dalek.
f1632514 Doctor Who: A Invasão do Natal | O Doutor acabou de mudar de corpo e não acorda. É Natal em Londres, uma nave dos Sycorax aparece
  no céu, e a Rose precisa se virar sem ele.
f1643814 O Planeta dos Sofás | Paródia de Planeta dos Macacos feita para a abertura do episódio 600 de Os Simpsons: na hora de sentar na
  sala, a família vai parar num planeta dominado por sofás. Também saiu em realidade virtual.
f1646437 A Lenda do Tesouro Perdido 3 | O terceiro filme do caçador de tesouros Benjamin Gates.
f1647287 | O terceiro filme animado da navegadora Moana.
f1650066 Pânico 8 | O oitavo filme da série Pânico, do assassino Ghostface.
f1661864 Scooby-Doo Encontra os Harlem Globetrotters | A turma divide o mistério com os Harlem Globetrotters, o time de basquete famoso
  pelos truques e pelas brincadeiras com a bola. São dois episódios de Os Novos Filmes do Scooby-Doo, um deles numa ilha assombrada.
f1662511 Temporada de Patolino | Temporada de coelho ou temporada de pato? A velha discussão do Patolino com o Pernalonga sobre quem é a
  caça volta num curta novo, feito para o cinema.
f1668834 | O terceiro filme de Will, Simon, Jay e Neil, os amigos sem noção da série inglesa The Inbetweeners.
f1670091 Scooby-Doo e o Ampliphantom | Especial de 51 minutos em que a turma do Scooby-Doo corre atrás do Ampliphantom, e também foge dele.
f1677413 Hoopa, o Pokémon Travesso | Baraz parte para o deserto, e a irmã dele, Meray, lembra de quando os dois eram crianças e tentavam
  ensinar bons modos ao Hoopa, um Pokémon que usava os seus aros mágicos para pregar peças em todo mundo. É o começo da história do filme do
  Hoopa.
f1714034 Continuação de Jurassic World: Recomeço | A continuação de Jurassic World: Recomeço, o filme de 2025.
f1716513 Extreme Makeover: Edição Homer
f1716956 | A continuação de O Grinch.
f1720486 | A Lilo traz para casa uma gata, a Scratch, e pede ao Stitch que tome conta dela. A gata, porém, está de olho no Pudge, o peixe
  preferido da menina.
f1725854 Alien: Covenant, Mensagens da Tripulação | Os recados que os tripulantes da Covenant gravaram para quem ficou na Terra, antes de
  partir para colonizar um planeta distante.
f1726847 Star Wars: A História do Wookiee Fiel | Han Solo e Chewbacca somem atrás de um talismã, e Luke recebe a ajuda de um caçador de
  recompensas. É o desenho que passou dentro do especial de TV de 1978, com a primeira aparição de Boba Fett.
f1730963 Prólogo de Jurassic World: Domínio | Cinco minutos que ficaram fora do filme: primeiro, a vida dos dinossauros há 65 milhões de
  anos; depois, nos dias de hoje, um T-Rex que invade um cinema ao ar livre.
f1753376 Continuação de As Aventuras de Tintim | A continuação de As Aventuras de Tintim, o filme de 2011 dirigido por Steven Spielberg.
f1760194 Transformers: O Despertar de Optimus Prime | Morto em Transformers: O Filme, de 1986, Optimus Prime acorda no além de Cybertron e
  vê as batalhas que ainda esperam por ele. É a despedida de Peter Cullen, a voz original do personagem.
f1767987 Krypto Salva o Dia! Perdido no Espaço | Curta de 5 minutos com o supercão do Superman, desta vez longe da Terra.
f1773459 A História Mais Assustadora: O Halloween do Mickey | Na noite de Halloween, o Mickey conta aos sobrinhos do Donald histórias de
  terror cada vez mais assustadoras, com a turma toda no elenco.
f1786298 Krypto Salva o Dia! O Amigo Robô | Curta de 5 minutos com o supercão do Superman, desta vez na companhia de um robô.
f1788735 Uma Família da Pesada: Feliz Halloween
f1794619 Bob's Burgers: O Forte de Natal | Uma nevasca recorde cai perto do Natal, e Tina, Gene e Louise querem erguer o maior forte de neve
  de todos. Só que a Tina começa a tossir.
f1795094 My Little Pony: Os Segredos de Starlight | Um portal leva as pôneis a Starlight Ridge, uma terra cheia de brilho onde vivem os
  auroricórnios. Eles são simpáticos, mas escondem alguma coisa. É o especial que encerra a série Deixe Sua Marca.
f1812063 The Office: Especial de Natal | Tempos depois das filmagens, as câmeras voltam ao escritório inglês: David Brent tenta viver da
  fama que ganhou, e Tim e Dawn ainda têm um assunto para resolver. É o final da versão original.
f1819616 Krypto Salva o Dia! Histórias de Filhote | Curta de 5 minutos com o supercão do Superman, com lembranças do tempo em que ele era
  filhote.
f1827764 Uma Família da Pesada: Peter Noel | O Peter perde para o Cleveland o posto de Papai Noel da cidade e resolve estragar a festa.
  Enquanto isso, Brian, Stewie e Chris saem cantando de porta em porta.
f1856125 Um Natal Muito Sonic | Curta de Natal de 2 minutos com o Sonic.
f1858859 LEGO Marvel, Vingadores: Galactus Está com Fome | Curta de 3 minutos: Galactus, o devorador de mundos, escolhe a Terra como próxima
  refeição, e os heróis de LEGO não estão de acordo.
f1866031 Sing: Batalha de Dança de Natal
f1889863 The Office: Ameaça, Meia-Noite | O filme que Michael Scott levou anos para fazer com o pessoal do escritório, enfim completo: o
  agente Michael Scarn volta à ativa para deter o vilão Goldenface.
`;

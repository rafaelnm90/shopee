/**
 * As franquias que misturam filmes, séries e desenhos, com os números do TMDB: quem é de cada uma e de quem cada um precisa. A ordem é a
 * da estreia, a que os guias recomendam, e a conta dela fica no saga.js, que acha sozinho as que não estão aqui. Só a tabela sabe quem é
 * da mesma história com outro nome, quem é um complemento e quem conta tudo de novo.
 *
 * Cada linha é uma franquia. `s1396` é uma série, `f559969` um filme, e `c10` uma coleção de filmes do TMDB, com os que ela ainda vai
 * ganhar. `~`: os outros não precisam dele. `!`: ele não precisa dos outros. `=`: ele conta a história de novo, e a tela avisa. `^`: a
 * ordem dele é a de outra linha, e aqui ele só aparece. Os parênteses juntam os que têm uma história só deles: as marcas da frente são
 * do grupo com os de fora, e dentro dele um precisa do outro. Quem está sozinho numa linha não tem ordem com ninguém, por mais que o nome
 * se pareça. No fim do nome da linha:
 *  - `*`: cada um costuma ser uma história inteira. A ordem vale como nas outras, também para o que conta de novo (`=`), e a ficha diz
 *    que dá para ver um sem os outros;
 *  - `=`: é a mesma história, e cada um dela, com o grupo ou a coleção dele, é uma versão. Quem tem a ordem dele noutra linha está nesta
 *    com o `^`, e na ficha dele as outras versões ficam embaixo da ordem dele.
 */

const FRANQUIAS = `
  Duna: c726871 s90228 ~!=f841 ~!=(s19566 s9156)
  Star Wars: c10 ~(f330459 s83867) ~f348350 ~(f12180 s4194 ~(s60554 s114461) ~s105971 ~(s203085 s251091 s288055) ~s289219) ~(s82856 s115036
    ~s114461 f1228710) ~s92830 ~s79093 ~s114479 ~s202879 ~s114478 ~f1417668 ~s3122 ~s25 ~!s202998 ~!c302331
  X-Men: c748 c453993 ~c448150 ~f340102 ~s67195 ~s69629 ~^s84958
  X-Men, o desenho: s4574 s138502
  Demolidor e os Defensores: s61889 s38472 s62126 s62127 s62285 s67178 s202555 f1439930
  Marvel: f1726 f1724 f10138 f10195 f1771 f24428 f68721 f76338 f100402 f118340 f99861 f102899 f271110 f284052 f283995 f315635 f284053 f284054
    f299536 f363088 f299537 f299534 s85271 s88396 s84958 f429617 f497698 f566525 f524434 ~s88329 f634649 ~s92749 f453395 s92782 f616037
    ~s92783 f505642 ~f774752 f640146 f447365 ~s114472 f609681 ~(s88329 s122226) ~s138501 ^f533535 f822119 f986056 ~s114471 f617126
    ~s198178 f969681 ~s213375 f1003596 f1003598 ~s91363 ~!s232125 ~!f894205 ~s241388 ~s138505 ~!s138503 ~(s1403 ~s69088) ~s61550
    ~!s68716 ~!s67466 ~!s66190 ~!s88987 ~^s202555 ~^c748
  Os Vingadores, o desenho de 2010: s33623
  Os Vingadores, o desenho de 2013: s59427
  Esquadrão Suicida: f297761 ~f495764 f436969 s110492
  Superman e o DCU: ~^f436969 ~^s110492 ~s219543 c1540907 f1081003 ~s95350 ~f1400940
  Liga da Justiça: f49521 f209112 ~^f297761 c468552 f141052 ~!f791373 c573693 ~c724848 ~^f495764 ~^f436969 ~f436270 f298618 ~f565770
  Batman de Matt Reeves: f414906 s194764 f806704
  Arrow e Flash: s1412 s60735 ~s62688 ~s62643 ~s89247
  Batman, Superman e Liga da Justiça, os desenhos: s2098 f14919 s4303 s4625 ~f15805 ~(s513 f16234) ~s1487 ~s4508 s1618 ~f21683 s84200
    ~f408648 ~f537059
  Liga da Justiça, os desenhos de 2013 a 2020: f183011 f217993 f251519 f297556 f321528 f366924 f379291 f408220 f408647 ~f487242 ~f539517
    f487670 f487672 f537056 ~f537055 f618344 ~f791348
  Liga da Justiça, os desenhos de 2020 a 2024: f618354 f736069 c785583 f887357 f1003580 f1003581 c1178688
  Liga da Justiça, A Legião do Mal: f76589
  Superman e Batman, os desenhos: c290933
  Jovens Titãs: s604 f16237
  Jovens Titãs em Ação*: s45140 c689974

  Breaking Bad: s1396 ~s60059 f559969
  Game of Thrones: s1399 ~s94997 ~s224372
  O Senhor dos Anéis: c119 ~c121938 ~!s84773 ~f839033 ~f1090869 ~!=f123 ~!=c141290
  Harry Potter: c1241 ~c435259 =s224377
  Matrix: c2344 ~f55931
  The Walking Dead, o resumo: s129035
  The Walking Dead: s1402 ~s62286 ~s94305 ~s136248 ~s194583 ~s211684 ~s206586
  Diários de um Vampiro: s18165 s46896 s79460
  Dexter: s1405 s131927 ~s219937 s259909
  The Witcher: s71912 ~f666243 ~s106541 ~f1203329
  The Boys: s76479 ~s152483 s205715 ~s259878
  Stranger Things: s66732 ~s224263
  O Conto da Aia: s69478 s287527
  Yellowstone: s73586 ~(s118357 s157744) ~s290856 ~s299167 ~!s225891
  Power: s54650 s97890 ~s124394 ~s119845
  Filhos da Anarquia: s1409 s76231
  Peaky Blinders: s60574 f875828
  Downton Abbey: s33907 c925006
  Luther: s1426 f722149
  Sherlock: s19885 f379170
  Vikings: s44217 ~s116135
  The Last Kingdom: s63333 f948713
  Spartacus: s46296 s240459
  Outlander: s56570 ~s207484
  Bridgerton: s91239 ~s196454
  Lobo Adolescente: s34524 f877703
  Buffy: s95 ~s2426
  Sobrenatural: s1622 ~s128113
  Era Uma Vez: s39272 ~s57754
  Jack Ryan: s73375 f1380291
  24 Horas: s1973 ~s66789
  Prison Break: s2288 f176241
  Heroes: s1639 s60858
  Arquivo X: s4087 c19387 ~s4330 ~s5715
  Twin Peaks: s1920 f1923
  Firefly: s1437 f16320
  Battlestar Galactica: s71365 s1972 ~f69315 ~f105077 ~s877 ~f257368
  Stargate: f2164 s4629 s2290 c44215 s5148 ~s72925
  Farscape: s4271 s224784
  Star Trek de 2009: c115575
  Jornada nas Estrelas, a série clássica: s253 ~s1992 c151
  Jornada nas Estrelas, a nova geração: ~^s253 ~^c151 s655 c115570 ~!s580 ~!s1855 ~!s314 s85949
  Star Trek de hoje: s67198 ~s103516 ~s223530 ~f1114894 ~s82491 ~!s85948
  Star Trek Prodigy: ^s1855 s106393
  Doctor Who: ~!s121 ~(s57243 ~s424 ~s203 ~s64073 ~f313106) ~(s239770 ~s259886)
  O Guardião e os Bibliotecários: c85890 s61599 s226749
  Highlander: f8009 ~s4414
  Hércules e Xena*: s4615 s4616
  La Casa de Papel: s71446 ~(s146176 s308014)
  Narcos: s63351 ~s80968
  Kingdom: s70593 f845222
  Invasão Zumbi: c619537 ~f389868
  Gomorra: s61068 f599845 ~s293550
  Suburra: f356296 s73671 s235350
  Família Soprano: s1398 f524369
  Deadwood: s1406 f538225
  Entourage: s1940 f188222
  Ray Donovan: s1423 f800425
  Justified: s1436 s201304
  Leverage: s7482 s106502
  Monk: s1695 f1100795
  Psych: s1447 c718934
  Veronica Mars: s1432 f177494
  Suits: s37680 ~s85950 ~s259453
  The Good Wife: s1435 ~s69158 ~s226285
  Law & Order: ~!s549 s2734 ~!s4601 ~s106158
  NCIS: ~!s4376 s4614 ~!s17610 ~!s61387 ~!s124271 ~!s243006 ~s247732
  Elite: s76669 ~(s126531 s126526 s126528 s126525) ~!s137569 ~!s137570 ~!s137571
  Grey's Anatomy: s1416 ~s3172 ~s76773
  Maldosas: s31917 ~s46958 ~s79863
  Barrados no Baile: s2025 ~s4349 ~s5917 ~s89235
  Gossip Girl: s1395 ~s95249
  The L Word: s3475 s89630
  Sex and the City: s105 c50457 s116450
  Gilmore Girls: s4586 s68799
  Friends: s1668 ~s1466
  Big Bang: ~(s1418 s287620) ~(s71728 s243875)
  How I Met Your Mother: ~s1100 ~s124010
  Frasier: s141 s3452 s195241
  Três é Demais: s4313 s63623
  De Volta aos Anos 70: s52 ~s135959
  Roseanne: s2706 s80550
  Malcolm: s2004 s279471
  Scrubs: s4556 s295778
  The Office*: s2316 s253941
  Todo Mundo Odeia o Chris: s252 s207318
  Mr. Bean*: s4327 c103372 ~!s2530
  The Inbetweeners: s7317 c279959
  Mais um Verão Americano: f2171 s61967 s73132
  O Que Fazemos nas Sombras*: f246741 s83631
  Esquadrão de Polícia*: s6024 c37139
  Betty, a Feia: s16286 ~s73481 s230424

  Karatê Kid de 2010: f38575
  Karatê Kid: f1885 f8856 f10495 ~f11231 s77169 ~^f38575 f1011477
  Rocky e Creed: c1575 c553717
  007*: c645 ~!=f12208
  Alien: c8091 ~c135416 ~c1434946 ~s157239
  Predador: c399 ~f1376434
  O Exterminador do Futuro: f218 f280 ~(f296 f534) ~f87101 ~f290859 ~s433 ~s239287
  Jurassic Park: c328 ~(s93741 s237512)
  Godzilla e Kong: c535313 c1767969 c1539140 ~s117678 ~s202411
  John Wick: c404609 ~s72710 ~f541671
  Velozes e Furiosos: c9485 ~s95594
  Bourne: c31562 ~s83949
  Onze Homens e um Segredo: c304 ~f402900
  Jogos Vorazes: c131635 c1701563
  Blade Runner: c422837 ~f475946 ~s84553 ~s171802
  Tron: c63043 ~s34356
  Willow: f847 s111837
  A Lenda do Tesouro Perdido: c52984 s137437
  Sem Limites: f51876 s62687
  Minority Report: f180 s63175
  Fargo*: f275 s60622
  O Barco: f387 s83936
  A Hora do Pesadelo: c8581 ~s4346 ^f6466
  Ted: c266672 ~s201834
  Legalmente Loira: c86024 ~s254420
  A Escolha Perfeita: c306031 ~s156332
  Para Todos os Garotos: c569738 ~s195670
  Com Amor, Simon: f449176 ~s97186
  Transformers, os filmes: c8650 ~f424783 ~f667538
  Sonic: c720879 ~s158300
  Resident Evil, as animações: c133352 ~s110642
  Homens de Preto: c86055 ~s1153 ~f479455
  Os Fantasmas se Divertem: c945475 ~s4288
  O Máskara: f854 ~s9957 ~f10214
  Ace Ventura: c3167 ~s2831

  Invocação do Mal: c313086 ~c402074 ~c968052 ~c1533646
  Halloween: f948 ~(f11281 ~(f11357 f11361 f10987) ~(f11675 f11442)) ~!f10676 ~!=(c126209) ~(f424139 f610253 f616820)
  O Exorcista: f9552 ~f11586 ~f11587 ~f11026 ~f12700 ~f807172 ~f1297467 ~s67135
  Uma Noite Alucinante: c1960 ~s62264
  Brinquedo Assassino: c10455 s90462
  Uma Noite de Crime: c256322 ~s80213
  It, A Coisa: c477962 ~s200875

  Meu Papai é Noel: c53159 s155631
  Nós Somos os Campeões: c10709 s114621
  High School Musical: c87253 ~f60405 ~s85801
  Hannah Montana: s4610 f18126
  Os Feiticeiros de Waverly Place: s3498 c413935 s245026
  Lizzie McGuire: s4575 f18736
  Zack e Cody: s4605 s15079 f60803
  As Visões da Raven: s4602 ~s119 s72027
  O Mundo é dos Jovens: s1777 ~s46028
  iCarly: s5371 ~(s31251 s45666) s119243
  Zoey 101: s1778 f1073170
  Drake e Josh: s2038 c1800171
  Big Time Rush: s31356 f95754
  Os Thundermans: s58981 c1762706 s254653
  Henry Danger: s61852 ~s99583 f926670
  Violetta: s61720 f360365

  Avatar, A Lenda de Aang: s246 ~(s33880 s284833) ~f980431
  Avatar, A Lenda de Aang com atores: s82452
  O Último Mestre do Ar: f10196
  Caçadores de Trolls: s68267 s84154 s105797 f730840
  Castlevania: s71024 s123548
  Mestres do Universo: s96658 s234721
  Transformers, o desenho de 1984: s4269 f1857
  Transformers Prime: s32910 f268092 ~s63090
  Transformers, War for Cybertron: s100617 s117682 s128255
  Tartarugas Ninja de 2003: s2284 f34003
  O Despertar das Tartarugas Ninja: s81026 f765172
  As Tartarugas Ninja, Caos Mutante: c1156855 ~s231394
  Miraculous: s65334 ~c822306
  Miraculous, o filme que conta de novo: c1241422
  Ninjago: s38693 s212989 ~f425104 ~f274862
  My Little Pony: s33765 ~c343297 ~f335360 ~s72499 ~s86673 f597316 s158691
  Ben 10: s4686 ~f15403 ~f16000 s6040 ~f25642 s31109 ~f96826 s46922
  Ben 10 de 2016: s68295 f724475
  Scooby-Doo*: s926 s1068 s2150 s1072 s6005 f36972 s1071 s12978 s230 s64016 s1069 f560066 f24787 s418 f13350 f37211 f13351 c762458 f17681 f20410
    f15601 c86860 s652 f30074 f21956 f12902 f24615 f20558 s593 f13355 f13354 f12903 f16390 c633815 f32916 s18123 f45752 f67900 f284908 f81900
    f245881 f119321 f151535 f286387 f210769 f203696 f314387 f258893 f297102 f284995 f340884 f302960 f347688 s103464 s64228 f370086 f392536
    f409122 f427564 f461054 f484862 f489939 f533592 s88367 f385103 f721656 f682254 f843906 f833516 f1015724 =s126725 f1146348 s256699 s253124
  Tom e Jerry*: s7842 s14705 s4274 f22582 f14787 f21078 f42246 f60293 s676 f24696 f43956 c739616 f134623 f199753 s47480 f287233 ~f307650
    f343977 f455411 f587807 s127445 f892153 f1018403 ~s217288 f1497970
  Looney Tunes*: ~f50406 ~f62911 ~f455859 f20007 ~f455863 ~f26540 ~f260670 ~f276970 ~f353062 ~f480856 f41394 ~f455861 f26730 f80607 s26927
    f23521 ~f404561 ~f154023 s10126 s9867 c722961 f89473 ~!(s670 f422907) s216 f10715 ~!s1977 f13248 s32605 f349045 s65763 s102321 f952217
    ~!s203687 f870360
  Tiny Toon*: s1830 c1666064 s155779
  Garfield*: ~c1346407 s4606 c86115 c373918 s18352 c1510620
  Os Flintstones*: s1996 ~f48872 f42515 f26542 f98634 f99306 ~f268979 ~f282519 s12947 ~f442375 ~f550185 s4167 f36868 ~f655025 f72557 f342708
    ~f48873 c351684 f48874 f75915 f308447 ~s109086
  Os Jetsons*: s2362 ^f36868 f17009 f444510
  Zé Colmeia*: s30773 f33037 f531754 s14698 s12266 f45851 ~f49245 s13349 f108862 f174405 f269735 s12454 s10442 f62434 f41515 ~!s128071
  Manda-Chuva*: s4232 f264364 c1150976
  Jonny Quest*: s962 s14675 c1742752 s1168
  Super Amigos*: s936 s10159 s10610 s10158 s10157 s10156
  Pica-Pau*: s9980 c1239686
  Popeye*: ~f67713 ~f99899 s8392 s15520 f11335 s10425 f59777
  O Gato Félix*: s101512 f36523 s11187 f105357
  A Pantera Cor-de-Rosa, os desenhos*: s114772 ~f159482 s12479 s14693 s5559
  Snoopy*: ~f13187 ~f52952 ~f13353 ~f51528 ~f34228 ~f52955 f15374 ~f55443 f15242 ~f31732 ~f54912 ~f13479 ~f28550 ~f31726 ~f40489 f31718
    ~f40484 ~f55444 ~f52446 f31112 ~f68917 ~f37490 f102973 ~f40375 f117314 ~f149827 s6670 ~f117333 ~f40481 f51330 ~f51940 f103782 s12152
    ~f133131 ~f69770 ~f23998 ~f270432 ~f28069 ~f37556 ~f31113 f24251 ~f54909 f60897 ~s66514 f227973 s91249 s110948 ~f881211 ~f949580
    ~f949581 ~f975490 ~f1128604 ~f1128606 s226745 f1484453 ~f1698575 ~f1780407
  Asterix*: c94039 s122781
  Alvin e os Esquilos*: ~f21767 s2160 ~f161189 ~f367956 f21793 ~f57242 f3126 f48246 c167613 ~f119812 s64572
  Gasparzinho*: s6755 ~f392410 ~f46163 c8819 s8627 f5833 f31170 s31527
  Inspetor Bugiganga*: s4035 ~f701087 ~f431230 c237445 f33868 ~s16173 f64633 s62508
  Os Smurfs*: f53566 s5687 ~f357677 ~f49240 ~f613736 ~f217333 c134897 ~f79443 ~f220845 f137116 s123591 f936108
  Ursinho Pooh*: ~f36540 ~f81310 ~f72185 f250480 ~f24926 s2005 ~f80357 ~f268843 ~f420411 ~f71145 f14903 ~f357684 ~f76669 f261339 f15655
    ~!s973 f13706 f13691 f16394 f13682 f14885 s3527 ~f275604 ~f236833 f51162 ~!s55358 f420814 ~!s228674 ~!s229023
  Barbie*: f15167 f15015 f15016 f15165 c411859 f15906 f21705 f13002 f13283 c447622 f13004 f13459 f16418 f23566 c422361 f44874 f57737 f73456
    f77499 s61838 f129533 f168903 f227200 f255718 f285733 f316322 f355111 f377897 ~c530783 f415749 f417047 f434757 f476631 s89092 ~s211638
    f738215 f812456 f850818 s199175 f1012801 ~f1034470 ~f1165223 f1093349 s233064 f1170657 f1425816 f1760311
  Barbie, o filme com atores: f346698
  Mickey*: s2330 f15400 s2467 f21448 f22643 f21385 f13378 ~!s3934 s46879 ~!s70823 ~!s139612 s109930 ~!s127633 f864388 f864390 ~c1320586
    ~f1037929 ~f1139979 ~f1166714 ~!s234560 ~f1389038 ~!s232869 ~f1715686
  Winx: s1848 f80797 f74658 ~f433641 ~f1406673 ~f1406675 ~f860716 f290841 ~s69919
  Monster High: s41974 ~f183443 c224026
  Ilha dos Desafios: s6618 s8616 s19123 s33507 s75868 ~!s67082 ~!s88069 s224285
  Os Muppets*: s4459 f11176 ~f104934 f14900 f11899 ~!s565 ~f13247 f10437 f10874 s6575 f13352 f20910 c256377 s62815 ~!s77410 s92824 ~s194573
    f1548113
  A Rocha Encantada: s2957 ~!s2844 ~s102318 s104002 ~f1566269 ~f1801852
  ALF: s4658 ~s11042 ~s10421 f10960
  Hora de Aventura: s15260 s94810 ~s131378 ~s256694
  Steven Universo: s61175 f537061 s94280
  Apenas um Show: s31132 f354857 ~s256695
  Ursos Sem Curso: s63401 f677638 ~!s117030
  O Incrível Mundo de Gumball: s37606 s291904
  As Meninas Superpoderosas*: s607 f59387 f212970 f942766 f287018 =s12406 =s66149
  Big Mouth: s74204 ~s94252
  Os Simpsons*: ~s336714 s456 c1554359 ~f116440 ~f1643814 ~f673595 ~f825597 ~f846214 ~f1529804 ~f877183 ~f962659 ~f1015602 ~f1058732 ~f1121116
    ~f1284004 ~f1358947 f1399914 ~s304530 f1716513 ~f1725116 ~f1729723
  Futurama: s615 c13800
  South Park*: s2190 f9473 c913392 c993732 f1190012 f1219926 f1290938
  Bob's Burgers*: s32726 f504827
  Beavis e Butt-Head*: s13943 c939227 s203489
  Aqua Teen*: s251 c823573
  Metalocalypse: s653 c1112141
  Os Irmãos Aventura: s2418 f828898
  Rick e Morty*: s60625 =s202282
  Festa da Salsicha: f223702 s213249
  Bob Esponja*: s387 c275402 s99588 s126824 f831815 f1104845 ~f1088812 ~f1354627
  Invasor Zim: s3793 f472983
  A Vida Moderna de Rocko*: s657 f439059
  Ei Arnold!: s537 c725600
  Rugrats*: s3022 c57129 s130 ~f55289 =s124920
  Os Thornberrys: s2408 ~f106333 f14317 ^f20694
  Os Padrinhos Mágicos*: s4630 s247246 ~c765177
  Jimmy Neutron: f12589 s2129
  The Loud House*: s68073 c1280862 s93260 f1216512
  Patrulha Canina*: s57532 c893731 ~f552095 ~f624620 ~f743439
  Shaun, o Carneiro*: s3902 c899158 ~f374252 ~f785545
  Wallace e Gromit: c529 f533 f929204
  Kim Possible: s2345 c761546
  Phineas e Ferb: s1877 f71689 f594328 ~s67549 ~f284019 ~f392216
  Hora do Recreio*: s1546 c421084
  DuckTales*: s720 f10837
  Tico e Teco*: s1615 f420821 ~!s96715
  Pateta*: s2235 c410261
  Aladdin: c86027 s2745
  Hércules: c978459 ~s2567
  A Pequena Sereia: c33085 ~s2675
  Enrolados: c1268789 ~f82881 s70047
  A Nova Onda do Imperador: c178117 ~s4623
  O Rei Leão: c94032 ~(f359983 s64752) ~s4429
  O Rei Leão de 2019: c762512
  Tarzan: c106768 ~s2395
  Lilo e Stitch: c97461 s2355
  Lilo e Stitch com atores: c1504372
  Atlantis: c100965
  Toy Story: c10194 ~f213121 ~f256835 ~s323849 ~!f718789 ~!(f16187 s3744) ~f77887 ~f82424 ~f130925
  Monstros S.A.: c137696 ~s90461
  Carros: c87118 ~s114502
  Up: f14160 ~s114501
  Divertida Mente: c1022790 ~s255868
  Zootopia: c1084247 ~s114463
  Operação Big Hero: f177572 ~s68665 ~s114466
  Como Treinar o Seu Dragão: c89137 ~(s44305 s78173) ~f638507 ~s136322
  Como Treinar o Seu Dragão com atores: c1458864
  Kung Fu Panda: c77816 ~s39898 ~s82747 ~s129959
  Madagascar: c14740 ~s7869 ~f270946 ~s61751 ~s109330
  Shrek: c2150 ~f13394 ~f48466 ~(c94602 ~s61886)
  Trolls: c489724 ~s76205 ~s113378 ~c1184152
  O Poderoso Chefinho: c519457 ~s77606 ~s197429 ~f1045944
  Os Croods: c464577 ~s64783 ~s132559
  Meu Malvado Favorito: c86066 ~c544669
  Os Caras Malvados: c1231053 ~s302540 ~f1046032 ~f1329336
  Megamente: f38055 ~f1239251 ~s157432
  Capitão Cueca: c732397 ~s80805
  Hotel Transilvânia: c185103 ~s72442 ~s256322
  A Era do Gelo: c8354 ~s158307
  Tá Chovendo Hambúrguer: c177467 ~s70967

  Cidade de Deus: f598 s223397
  Cidade dos Homens: s3317 f7343
  Tropa de Elite: c119581
  Irmandade: s94696 f1426964
  Carcereiros: s74175 f631360
  Sob Pressão: f417587 s73010
  Os Normais*: s15166 c646622
  A Grande Família*: s16183 f56049
  Sai de Baixo*: s20724 f573660
  Vai Que Cola*: s64503 c1045393
  Os Caras de Pau*: s38882 f228184
  Meu Passado Me Condena*: s65486 c403001
  Os Homens São de Marte: c1045378 ~s80108
  Ó Paí, Ó: c1203106 s218090
  Turma da Mônica: c809460 s157485
  Turma da Mônica, os desenhos*: s67431 f244461 f352302 f329794 ~f444644 f51137 c53721
  Castelo Rá-Tim-Bum*: s35254 f82142
  Detetives do Prédio Azul*: s71171 c666935
  Carrossel: s46150 ~s95509 c915536

  Homem-Aranha=: s1482 s4552 s2640 c225941 s3973 s1269 s888 s10079 c556 s1664 s3854 c125574 s34391 s72705 ^c531241 c573436 ^s138503 s220102
  Batman=: f125249 (s2287 f2661 ~c626517) s31749 c120794 ^(s2098 f14919 s4625 f15805 s513 f16234 f21683) (s2022 f20077) (c263 ~f13851) s15804
    c1737864 f69735 c248534 s41676 ^f209112 ^c334996 f242643 s60708 c356688 f382322 f324849 f471474 c1313822 f581997 s79588 f732450 ^c785583
    ^(f414906 f806704) f1003579 f870358 s125909 c1560779
  Superman=: (f41800 s12662) (f1924 f8536 ~(f9531 f11411) ~f1452) s4515 ^s4303 s4604 f19323 f13640 ^c290933 f56590 f103269 ^f49521 f166076
    ^(f487670 f487672) f618355 ^f618354 s95057 f886396 s125928 ^c1540907
  Liga da Justiça=: ^(s1618 s84200) f14011 f30061 ^f76589 ^(c256287 c702342) f323027 s68837 ^(f141052 f791373) ^c1178688
  Jovens Titãs=: ^(s604 f16237) ^(s45140 c689974) ^c466894 s75450
  Super Amigos=: ^(s936 s10159 s10610 s10158 s10157 s10156) ^(s1618 s84200)
  Mulher-Maravilha=: s4331 f15359 ^c468552 ^f537055
  Flash=: s236 ^s60735 ^f298618
  X-Men=: ^(s4574 s138502) ^(c748 c453993) s668 s6549 s43146 s38247
  Os Vingadores=: ^c86311 c286904 f14613 ^s33623 ^s59427
  Quarteto Fantástico=: s1651 f22059 s2901 c9744 s132 f166424 ^f617126
  Hulk=: (s648 c114431) s6332 f1927 ^f1724 f30675 s40044
  Homem de Ferro=: s3097 f13647 ^c131292 s7330 s45418
  Capitão América=: c197476 f13995 ^c131295
  Demolidor=: f9480 ^(s61889 s202555)
  O Justiceiro=: f8867 f7220 f13056 ^(s67178 f1439930)
  Tartarugas Ninja=: s160 c1582 s3909 ^(s2284 f34003) f1273 s51817 c401562 ^(s81026 f765172) ^(c1156855 s231394)
  Transformers=: ^(s4269 f1857) (s958 s932) ^(c8650 f424783 f667538) s10548 ^(s32910 f268092 s63090) s38881 ^(s100617 s117682 s128255) s157747
    f698687
  Mestres do Universo=: (s931 ~f19386 ~s14755) f11649 s3035 ^(s96658 s234721) s96659 f454639
  She-Ra=: ^s14755 s79732
  Sonic=: s44 s2404 f16355 s10926 s62211 ^c720879 s115577
  Resident Evil=: c17255 ^(c133352 s110642) f460458 s108296 f1423191
  Tomb Raider=: c2467 f338970 s117830
  Hitman=: f1620 f249070
  Godzilla=: c374509 c374511 (f929 s11100) !c374512 ^(c535313 c1767969 c1539140) f315011 c535790 s111177 c1474814
  Os Caça-Fantasmas=: (c2980 ~(s2286 s4793)) f43074
  RoboCop=: (c5547 ~s3411 ~s5191 ~s12066) f97020
  O Garoto do Futuro=: c43066 ^(s34524 f877703)
  Jornada nas Estrelas=: ^(s253 s1992 c151) ^c115575
  Avatar, A Lenda de Aang=: ^(s246 f980431) ^f10196 ^s82452
  Ben 10=: ^(s4686 s6040 s31109 s46922) ^(s68295 f724475)
  DuckTales=: ^(s720 f10837) s72350
  O Clube das Winx=: ^(s1848 f80797 f74658 f290841) s97175 s286822
  Monster High=: ^(s41974 c224026) c1741642 s131532 c1040152
  Turma da Mônica=: ^(s67431 f244461 f352302 f329794 f51137 c53721) ^(c809460 s157485) f1056437
  O Auto da Compadecida=: s91630 c1219938
  A Pantera Cor-de-Rosa=: ^(s114772 s12479 s14693 s5559) c937 c130440
  Miraculous=: ^s65334 ^c1241422
  Aladdin=: ^(c86027 s2745) f420817
  A Pequena Sereia=: ^(c33085 s2675) f447277
  O Rei Leão=: ^c94032 ^c762512
  Lilo e Stitch=: ^(c97461 s2355) ^c1504372
  Como Treinar o Seu Dragão=: ^c89137 ^c1458864
  A Família Addams=: s14009 c11716 s12925 f11508 c750822 s119051
  Sabrina=: (f15674 s605 ~f33271 ~f32874) s733 s79242
  Um Maluco no Pedaço=: (s1892 ~f738362) s107365
  Charmed=: s1981 s79611
  La Casa de Papel=: ^s71446 s112836
  Sherlock Holmes=: s799 c102322 ^(s19885 f379170) s1415
  Spartacus=: f967 ^(s46296 s240459)
  Fronteiras do Universo=: f2268 s68507
  Os Instrumentos Mortais=: f123553 s63210
  Expresso do Amanhã=: f110415 s79680
  O Barco=: ^(f387 s83936) s156249
  Psicose=: c119674 f11252 s46786
  A Hora do Pesadelo=: ^c8581 f23437
  Hannibal=: (c9743 ~f1248 ~s103302) f11454 s40008
  Pânico=: c2602 s62823
  Buffy=: f10206 ^s95
  It, A Coisa=: s19614 ^c477962
`;

/** O lugar na ordem de quem o TMDB data errado: o filme que abriu a série aparece lá como se tivesse saído depois dela. */
export const LUGAR_CERTO = {
  "filme-15969": "1994-02-01", // O Retorno de Jafar.
  "filme-359983": "2015-11-22", // A Guarda do Leão: Um Novo Rugido.
};

const TIPO = { s: "serie", f: "filme", c: "colecao" };

/**
 * Uma linha da tabela, lida: cada um que ela cita é {id, visita, versao, vaga}. A `versao` só têm os que contam a história de novo, um
 * número para cada vez que ela é contada, e a `vaga` diz quem precisa dele e de quem ele precisa: {livre, sozinho, grupos: [{id, livre,
 * sozinho}]}. A coleção é um grupo dela mesma. Com `versoes`, cada um de fora dos parênteses é uma versão da história: ninguém precisa
 * dele, e ele não precisa dos outros.
 */
function ler(texto, { versoes }) {
  const [grupos, citados] = [[], []];
  let quantos = 0;
  for (const [tudo, marcas, abre, letra, numero] of texto.matchAll(/\)|([~!=^]*)(?:(\()|([cfs])(\d+))/g)) {
    if (tudo === ")") {
      grupos.pop();
      continue;
    }
    const [id, deFora, tem] = [++quantos, !grupos.length, (marca) => marcas.includes(marca)];
    const cadaUm = versoes && deFora;
    const [livre, sozinho] = [tem("~") || cadaUm, tem("!") || cadaUm];
    const versao = tem("=") || cadaUm ? id : grupos.at(-1)?.versao;
    const visita = tem("^") || Boolean(grupos.at(-1)?.visita);
    if (abre) {
      grupos.push({ id, livre, sozinho, versao, visita });
      continue;
    }
    const vaga = letra === "c" ? { livre: false, sozinho: tem("!"), grupos: [...grupos, { id, livre, sozinho: cadaUm }] } : { livre, sozinho, grupos: [...grupos] };
    citados.push({ id: `${TIPO[letra]}-${numero}`, visita, versao, vaga });
  }
  return citados;
}

/** As linhas, na ordem da tabela: {chave, nome, inteiras, versoes, citados}. O que é comprido segue embaixo, mais para dentro. */
export const franquias = [...FRANQUIAS.matchAll(/^ {2}(\S[^:*=\n]*)([*=]?):([^:\n]*(?:\n {4}[^:\n]*)*)/gm)].map(([, nome, marca, texto], i) => {
  const cadaUm = { inteiras: marca === "*", versoes: marca === "=" };
  return { chave: `franquia-${i}`, nome, ...cadaUm, citados: ler(texto, cadaUm) };
});

/** A primeira das `linhas` em que está cada título e cada coleção, entre os que `serve` aceita. */
const primeiraDe = (linhas, serve) => {
  const linhaDe = new Map(linhas.toReversed().flatMap((linha) => linha.citados.filter(serve).map((c) => [c.id, linha])));
  return (id, colecao) => linhaDe.get(id) || linhaDe.get(`colecao-${colecao}`) || null;
};

/** A franquia de um título ("serie-1396"), pelo número dele ou pelo da coleção: a linha em que ele não está de visita. Null, não tem. */
export const franquiaDe = primeiraDe(franquias, (c) => !c.visita);
/** A linha das outras versões da história de um título que tem a ordem dele noutra. Null, não há outras. */
export const versoesDe = primeiraDe(franquias.filter(({ versoes }) => versoes), (c) => c.visita);

const estaNo = (grupo, vaga) => vaga.grupos.some(({ id }) => id === grupo.id);

/**
 * Se `este` precisa de `outro`: nenhum dos dois é de uma história à parte em que o outro não está, `outro` não é livre e `este` não se
 * basta.
 */
export const precisaDe = (este, outro) => este.vagas.some((minha) => !minha.sozinho && outro.vagas.some((dele) => !dele.livre
  && dele.grupos.every((g) => !g.livre || estaNo(g, minha)) && minha.grupos.every((g) => !g.sozinho || estaNo(g, dele))));

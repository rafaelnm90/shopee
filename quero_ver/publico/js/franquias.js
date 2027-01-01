/**
 * As franquias que misturam filmes, séries e desenhos, com os números do TMDB: quem é de cada uma e de quem cada um precisa. A ordem é a
 * da estreia, a que os guias recomendam, e a conta dela fica no saga.js, que acha sozinho as que não estão aqui e o que as daqui ganham
 * depois. Só a tabela sabe quem é da mesma história com outro nome, quem é um complemento e quem conta tudo de novo.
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
    ~s114461 f1228710) ~s92830 ~s79093 ~s114479 ~s202879 ~s114478 ~f1417668 ~s3122 ~s25 ~!s202998 ~!c302331 ~f1726847 ~f74849 ~f248931
    ~s289324 ~!c1004630 ~!s61513 ~!s63722 ~!s66837 ~!s83558 ~!s66487 ~!s253760 ~!s289411 ~!f1731694 ~!s71412 ~!s85536 ~!s3478 ~!s105106
    ~!s124868 ~!s136429 ~!s197443 ~!s135211
  X-Men: c748 c453993 ~c448150 ~f340102 ~s67195 ~s69629 ~^s84958 ~f558144
  X-Men, o desenho: s4574 s138502
  Demolidor e os Defensores: s61889 s38472 s62126 s62127 s62285 s67178 s202555 f1439930
  Marvel: f1726 f1724 f10138 f10195 f1771 f24428 f68721 f76338 f100402 f118340 f99861 f102899 f271110 f284052 f283995 f315635 f284053
    f284054 f299536 f363088 f299537 f299534 s85271 s88396 s84958 f429617 f497698 f566525 f524434 ~s88329 f634649 ~s92749 f453395 s92782
    f616037 ~s92783 f505642 ~f774752 f640146 f447365 ~s114472 f609681 ~(s88329 s122226) ~s138501 ^f533535 f822119 f986056 ~s114471 f617126
    ~s198178 f969681 ~s213375 f1003596 f1003598 ~s91363 ~!s232125 ~!f894205 ~s241388 ~s138505 ~!s138503 ~(s1403 ~s69088) ~s61550 ~!s68716
    ~!s67466 ~!s66190 ~!s88987 ~^s202555 ~^c748 ~f76122 ~f76535 ~f119569 ~f211387 ~f253980 ~c729425 ~f758025
  Os Vingadores, o desenho de 2010: s33623
  Os Vingadores, o desenho de 2013: s59427
  Homem-Aranha no Aranhaverso: c573436 ~f583055 ~f1106299
  Spidey: s127635 ~f1564058 ~f1750432
  Homem de Ferro e seus Amigos Incríveis: s274388 ~s294895
  Marvel Rising: s83043 c627234
  LEGO Marvel*: f763861 c752937 f509080 f528222 ~s305165 ~s62576 ~s333423 ~s103212 ~s103213 ~s333424 ~s112851 ~s333425 ~s333427 ~f1858859
  Esquadrão Suicida: f297761 ~f495764 f436969 s110492
  Superman e o DCU: ~^f436969 ~^s110492 ~s219543 c1540907 f1081003 ~s95350 ~f1400940 ~!c1529652 ~!s320096
  Liga da Justiça: f49521 f209112 ~^f297761 c468552 f141052 ~!f791373 c573693 ~c724848 ~^f495764 ~^f436969 ~f436270 f298618 ~f565770
  Batman de Matt Reeves: f414906 s194764 f806704
  Arrow e Flash: s1412 s60735 ~s62688 ~s62643 ~s89247 ~s62125 ~f539626 ~s72895 ~s74556
  Batman, Superman e Liga da Justiça, os desenhos: s2098 f14919 s4303 s4625 ~f15805 ~(s513 f16234) ~s1487 ~s4508 s1618 ~f21683 s84200
    ~f408648 ~f537059 ~f264170 ~f269246 ~s15185
  Liga da Justiça, os desenhos de 2013 a 2020: f183011 f217993 f251519 f297556 f321528 f366924 f379291 f408220 f408647 ~f487242 ~f539517
    f487670 f487672 f537056 ~f537055 f618344 ~f791348
  Liga da Justiça, os desenhos de 2020 a 2024: f618354 f736069 c785583 f887357 f1003580 f1003581 c1178688
  Liga da Justiça, A Legião do Mal: f76589
  Superman e Batman, os desenhos: c290933
  DC Showcase*: f38180 f41988 f46718 f43641 f76420 f618346 f637663 f618352 f618350 ^f618353 f791343 f791344 f791346 ^f791348
  Jovens Titãs: s604 f16237 ~s283746
  Jovens Titãs em Ação*: s45140 c689974 f834404 f913205

  Breaking Bad: s1396 ~s60059 f559969 ~f675519 ~f1577603 ~f1520491 ~s158704 ~s90746
  Game of Thrones: s1399 ~s94997 ~s224372 ~f492606
  O Senhor dos Anéis: c119 ~c121938 ~!s84773 ~f839033 ~f1090869 ~!=f123 ~!=c141290
  Harry Potter: c1241 ~c435259 =s224377
  Matrix: c2344 ~f55931
  The Walking Dead, o resumo: s129035
  The Walking Dead: s1402 ~s62286 ~s94305 ~s136248 ~s194583 ~s211684 ~s206586 ~s337307 ~s233436 ~s234950 ~s208071 ~s226340
  Diários de um Vampiro: s18165 s46896 s79460 ~s255529 ~s312258
  Dexter: s1405 s131927 ~s219937 s259909 ~s49530 ~s283086
  The Witcher: s71912 ~f666243 ~s106541 ~f1203329 ~f1571470
  The Boys: s76479 ~s152483 s205715 ~s259878
  Stranger Things: s66732 ~s224263
  O Conto da Aia: s69478 s287527
  The Chosen: s85077 ~f1192396 ~!s292323 ~f1822888 f1487395
  Yellowstone: s73586 ~(s118357 s157744) ~s290856 ~s299167 ~!s225891
  Power: s54650 s97890 ~s124394 ~s119845 ~s324645
  Filhos da Anarquia: s1409 s76231
  Peaky Blinders: s60574 f875828
  Downton Abbey: s33907 c925006
  Luther: s1426 f722149
  Sherlock: s19885 f379170 ~f924848
  Vikings: s44217 ~s116135 ~s65491
  The Last Kingdom: s63333 f948713
  Spartacus: s46296 s240459 ~s132846
  Outlander: s56570 ~s207484
  Bridgerton: s91239 ~s196454
  Lobo Adolescente: s34524 f877703 ~s239207
  RWBY: s50137 ~s93202 ~s68415 ~s137654 ~s195966 ~^c1150569
  Buffy: s95 ~s2426 ~s65316
  Sobrenatural: s1622 ~s128113 ~=s32871
  Era Uma Vez: s39272 ~s57754
  Jack Ryan: s73375 f1380291
  24 Horas: s1973 ~s66789
  Prison Break: s2288 f176241 ~s2747
  Heroes: s1639 s60858
  Arquivo X: s4087 c19387 ~s4330 ~s5715
  Twin Peaks: s1920 f1923 ~f284457
  Firefly: s1437 f16320
  Battlestar Galactica: s71365 s1972 ~f69315 ~f105077 ~s877 ~f257368
  Galactica de 1978: s501 ~=c284151 ~s4621
  Stargate: f2164 s4629 s2290 c44215 s5148 ~s72925
  Farscape: s4271 s224784
  Star Trek de 2009: c115575
  Jornada nas Estrelas, a série clássica: s253 ~s1992 c151 ~f1143894
  Jornada nas Estrelas, a nova geração: ~^s253 ~^c151 s655 c115570 ~!s580 ~!s1855 ~!s314 s85949
  Star Trek de hoje: s67198 ~s103516 ~s223530 ~f1114894 ~s82491 ~!s85948 ~!s249278 ~!s300355
  Star Trek Prodigy: ^s1855 s106393
  Doctor Who: ~!(s121 ~f568901 ~s238486) ~f15691 ~(s57243 ~s424 ~s203 ~s64073 ~f313106 ~f410714 ~f421150 ~f215391 ~f419786 ~f553346 ~f553351
    ~f1206935 ~f1212859 ~f1206946 ~f805001 ~f1206880 ~f1206885 ~f1206891 ~f1206898 ~f1206977 ~f1206983 ~f520862 ~f246202 ~f1200761 ~f1296148
    ~f1204864 ~f282758 ~f335209 ~f317190 ~f282963 ~f281979 ~f315620 ~f315623 ~f282848 ~f317182 ~f371759 ~f646767 ~f495151 ~f1624795
    ~f1632514 ~f1620281 ~f223356 ~s129387 ~s39797) ~(s239770 ~s259886) ~!s34599
  O Guardião e os Bibliotecários: c85890 s61599 s226749
  Highlander: f8009 ~f8010 ~f8011 ~(s4414 ~s4377 f12211 f13360) ~f13194 ~s12304
  Hércules e Xena*: f37404 f75826 f75822 f75834 ~f70811 s4615 s4616 ~f53346 ~(f182532 s5999)
  La Casa de Papel: s71446 ~(s146176 s308014)
  Narcos: s63351 ~s80968
  Kingdom: s70593 f845222
  Invasão Zumbi: c619537 ~f389868
  Gomorra: s61068 f599845 ~s293550 ~!=f8882
  Suburra: f356296 s73671 s235350
  Família Soprano: s1398 f524369
  Deadwood: s1406 f538225
  Entourage: s1940 f188222
  Ray Donovan: s1423 f800425
  Justified: s1436 s201304
  Leverage: s7482 s106502
  Monk: s1695 f1100795
  Psych: s1447 c718934 ~s222153
  Veronica Mars: s1432 f177494 ~s61326
  Suits: s37680 ~s85950 ~s259453
  The Good Wife: s1435 ~s69158 ~s226285
  Law & Order: ~!s549 s2734 ~!s4601 ~s106158 ~!s3357 ~!s32632 ~!s7098 ~!s228026 ~!s72496
  Chicago: ~!s44006 ~!s58841 ~!s62650 ~!s67993
  FBI: s80748 ~!s94372 ~!s121658
  NCIS: ~!s4376 s4614 ~!s17610 ~!s61387 ~!s124271 ~!s243006 ~s247732 ~!s319800 ~!s157950
  Elite: s76669 ~(s126531 s126526 s126528 s126525) ~!s137569 ~!s137570 ~!s137571
  Grey's Anatomy: s1416 ~s3172 ~s76773 ~s79897
  Maldosas: s31917 ~s46958 ~s79863 ~!s110531
  Barrados no Baile: s2025 ~(s4349 s18109) ~s5917 ~s89235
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
  Scrubs: s4556 s295778 ~s17486
  The Office*: s2316 s253941 ~f1889863
  Todo Mundo Odeia o Chris: s252 s207318
  Mr. Bean*: s4327 c103372 ~!s2530 ~f608893 ~f927830 ~f927824 ~f995329 ~f609115
  The Inbetweeners: s7317 c279959
  Mais um Verão Americano: f2171 s61967 s73132
  O Que Fazemos nas Sombras*: f246741 s83631 ~f411354 ~s80475
  Esquadrão de Polícia*: s6024 c37139
  Betty, a Feia: s16286 ~s73481 s230424

  Karatê Kid de 2010: f38575
  Karatê Kid: f1885 f8856 f10495 ~f11231 s77169 ~^f38575 f1011477 ~!s10200
  Rocky e Creed: c1575 c553717
  007*: c645 ~!=f12208
  Alien: c8091 ~c135416 ~c1434946 ~s157239 ~f588207 ~f588210 ~f588209 ~f588204 ~f588216 ~f1471626 ~f1725854 ~s87212
  Predador: c399 ~f1376434 ~f704935 ~f704882 ~f1610597
  O Exterminador do Futuro: f218 f280 ~(f296 f534) ~f87101 ~f290859 ~s433 ~s239287 ~f222148
  Jurassic Park: c328 ~f630322 ~(s93741 ~f1036956 s237512) ~!f419566 ~!f1187493 ~!s99127 ~!s93895 ~!s113729 ~!f1171423 ~f1730963 ~!f584088
    ~!f1575968
  Godzilla e Kong: c535313 c1767969 c1539140 ~s117678 ~s202411
  John Wick: c404609 ~s72710 ~f541671
  Velozes e Furiosos: c9485 ~s95594 ~f77959 ~f253835
  Bourne: c31562 ~s83949
  Onze Homens e um Segredo: c304 ~f402900
  Jogos Vorazes: c131635 c1701563
  Blade Runner: c422837 ~f475946 ~s84553 ~s171802 ~f473072 ~f475759
  Tron: c63043 ~s34356 ~f73362
  Kill Bill: c2883 ~f1588237
  Piratas do Caribe: c295 ~f230652 ~!f1083060
  Willow: f847 s111837
  A Lenda do Tesouro Perdido: c52984 s137437
  Sem Limites: f51876 s62687
  Minority Report: f180 s63175
  Fargo*: f275 s60622
  O Barco: f387 s83936
  A Hora do Pesadelo: c8581 ~s4346 ^f6466
  Ted: c266672 ~s201834 ~s291074
  Legalmente Loira: c86024 ~s254420
  A Escolha Perfeita: c306031 ~s156332
  Para Todos os Garotos: c569738 ~s195670
  Com Amor, Simon: f449176 ~s97186
  Transformers, os filmes: c8650 ~f424783 ~f667538 ~f25565
  Sonic: c720879 ~s158300 ~f753515 ~f979296 ~f1856125
  Resident Evil, as animações: c133352 ~s110642
  Homens de Preto: c86055 ~s1153 ~f479455
  Os Fantasmas se Divertem: c945475 ~s4288
  O Máskara: f854 ~s9957 ~f10214
  Ace Ventura: c3167 ~s2831

  Invocação do Mal: c313086 ~c402074 ~c968052 ~c1533646
  Halloween: f948 ~(f11281 ~(f11357 f11361 f10987) ~(f11675 f11442)) ~!f10676 ~!=(c126209) ~(f424139 f610253 f616820)
  O Exorcista: f9552 ~f11586 ~f11587 ~f11026 ~f12700 ~f807172 ~f1297467 ~s67135
  Uma Noite Alucinante: c1960 ~s62264 ~f2186
  Brinquedo Assassino: c10455 s90462
  Uma Noite de Crime: c256322 ~s80213
  Jogos Mortais: c656 ~f246355
  It, A Coisa: c477962 ~s200875

  Meu Papai é Noel: c53159 s155631
  Nós Somos os Campeões: c10709 s114621
  High School Musical: c87253 ~f60405 ~s85801
  Descendentes: c466463 ~s135937 ~s65016 ~f551298 ~f749128 ~f805411 ~s317374
  Camp Rock: c148055 ~s324637
  ZOMBIES: c683698 ~s111974 ~s203884 ~s204136 ~s313973 ~s279891
  Hannah Montana: s4610 f18126
  Os Feiticeiros de Waverly Place: s3498 c413935 s245026
  Lizzie McGuire: s4575 f18736
  Zack e Cody: s4605 s15079 f60803
  As Visões da Raven: s4602 ~s119 s72027 ~f872701
  O Mundo é dos Jovens: s1777 ~s46028
  iCarly: s5371 ~(s31251 ~s45666 s286183) s119243
  Zoey 101: s1778 f1073170
  Drake e Josh: s2038 c1800171
  Big Time Rush: s31356 f95754
  Os Thundermans: s58981 c1762706 s254653
  Henry Danger: s61852 ~s99583 f926670 ~s76534
  Violetta: s61720 f360365

  Avatar, A Lenda de Aang: s246 ~(s33880 s284833) ~f980431 ~f1375246 ~f1385922 ~f1385924
  Avatar, A Lenda de Aang com atores: s82452
  O Último Mestre do Ar: f10196
  Caçadores de Trolls: s68267 s84154 s105797 f730840
  Castlevania: s71024 s123548
  Mestres do Universo: s96658 s234721
  Transformers, o desenho de 1984: s4269 f1857 ~(s19237 s11841 s19553)
  Transformers, Prime Wars: s67316 f521494 f535401
  Transformers Prime: s32910 f268092 ~s63090
  Transformers, War for Cybertron: s100617 s117682 s128255
  Tartarugas Ninja de 2003: s2284 f34003
  O Despertar das Tartarugas Ninja: s81026 f765172
  As Tartarugas Ninja, Caos Mutante: c1156855 ~s231394 ~f1488195
  Miraculous: s65334 ~c822306 ~s201842 ~s135531
  Miraculous, o filme que conta de novo: c1241422
  Ninjago: s38693 s212989 ~f425104 ~f274862 ~c1618511 ~f761432 ~f417321 ~f1213188 ~f1525907 ~s291424 ~s341768
  Uma Aventura LEGO: c325470 ~(f324849 ~f461834 ~f461833 ~f461836 ~f461838) ~^f274862 ~f567929
  My Little Pony: s33765 ~c343297 ~f335360 ~s72499 ~s86673 f597316 s158691 ~f916829 ~f375634 ~f916805 ~f450104 ~f916833 ~f916556 ~f810007
    ~f450113 ~f450255 ~f450256 ~f916691 ~f916706 ~f564638 ~f612087 ~s105313 ~s202905 ~s327756 ~s327773 ~s290011 ~f1795094
  My Little Pony, os dos anos 80*: ~f359878 ~f276311 f25400 s345 ~!s588
  My Little Pony, os dos anos 2000*: ~f276303 ~f276306 ~f257192 f25396 f19789 ~f537218 f256439 ~f315697 f290996 ~f1517479 ~f359874 f57505
  Ben 10: s4686 ~f15403 ~f16000 s6040 ~f25642 s31109 ~f96826 s46922 ~f402200 ~f1053546 ~f1053683 ~f1053687 ~f1053703 ~f1053705 ~f1053706
    ~f1053707 ~f1053739 ~f1053745 ~f1053741
  Ben 10 de 2016: s68295 f724475 ~f834802 ~f828397 ~f882878
  Scooby-Doo*: s926 s1068 s2150 s1072 s6005 f36972 s1071 s12978 s230 s64016 s1069 f560066 f24787 s418 f13350 f37211 f13351 c762458 f17681
    f20410 f15601 c86860 s652 f30074 f21956 f12902 f24615 f20558 s593 f13355 f13354 f12903 f16390 c633815 f32916 s18123 f45752 f67900
    f284908 f81900 f245881 f119321 f151535 f286387 f210769 f203696 f314387 f258893 f297102 f284995 f340884 f302960 f347688 s103464 s64228
    f370086 f392536 f409122 f427564 f461054 f484862 f489939 f533592 s88367 f385103 f721656 f682254 f843906 f833516 f1015724 =s126725
    f1146348 s256699 s253124 ~f423336 ~f1154625 ~f298015
  Tom e Jerry*: s7842 s14705 s4274 f22582 f14787 f21078 f42246 f60293 s676 f24696 f43956 c739616 f134623 f199753 s47480 f287233 ~f307650
    f343977 f455411 f587807 s127445 f892153 f1018403 ~s217288 f1497970 ~f69115 ~s11040 ~s320884
  Looney Tunes*: ~f50406 ~f62911 ~f455859 f20007 ~f455863 ~f26540 ~f260670 ~f276970 ~f353062 ~f480856 f41394 ~f455861 f26730 f80607 s26927
    f23521 ~f404561 ~f154023 s10126 s9867 c722961 f89473 ~!(s670 f422907) s216 f10715 ~!s1977 f13248 s32605 f349045 s65763 s102321 f952217
    ~!s203687 f870360 f1204680 ~f84599 ~f84600 ~f83674 ~f140695 ~f197231 ~f103977 ~f536883 ~f1662511 ~f197749 ~f146747 ~f197740 ~f83787
    ~f50219 ~f83762 ~f197748 ~f197746 ~f197727 ~f161773 ~f140692 ~f197233 ~f197232 ~f73450 ~f197225 ~f48740 ~f48741 ~f60823 ~f113736
    ~f197764 ~f102168 ~f197765
  Tiny Toon*: s1830 c1666064 s155779
  Animaniacs*: s82 ~f385920 s2228 s4190 f73901 s107124
  Garfield*: ~c1346407 s4606 c86115 c373918 s18352 c1510620
  Os Flintstones*: s1996 ~f48872 f42515 f26542 f98634 f99306 ~f268979 ~f282519 s12947 ~f442375 ~f550185 s4167 f36868 ~f655025 f72557 f342708
    ~f48873 c351684 f48874 f75915 f308447 ~s109086 ~f1291210 s2451 s1010 s956
  Os Jetsons*: s2362 ^f36868 f17009 f444510 ~f689535 f249246
  Zé Colmeia*: s30773 f33037 f531754 s14698 s12266 f45851 ~f49245 s13349 f108862 f174405 f269735 s12454 s10442 f62434 f41515 ~!s128071
    ~f527939 ~f342010 ~f689537 f182217
  Manda-Chuva*: s4232 f264364 c1150976
  Jonny Quest*: s962 s14675 c1742752 s1168 ~f1223722 ~f719465 ~^f343977
  Super Amigos*: s936 s10159 s10610 s10158 s10157 s10156
  Pica-Pau*: s9980 c1239686 s111489
  Popeye*: ~f67713 ~f99899 s8392 s15520 f11335 s10425 f59777
  O Gato Félix*: s101512 f36523 s11187 f105357
  A Pantera Cor-de-Rosa, os desenhos*: s114772 ~f159482 s12479 s14693 s5559
  Snoopy*: ~f13187 ~f52952 ~f13353 ~f51528 ~f34228 ~f52955 f15374 ~f55443 f15242 ~f31732 ~f54912 ~f13479 ~f28550 ~f31726 ~f40489 f31718
    ~f40484 ~f55444 ~f52446 f31112 ~f68917 ~f37490 f102973 ~f40375 f117314 ~f149827 s6670 ~f117333 ~f40481 f51330 ~f51940 f103782 s12152
    ~f133131 ~f69770 ~f23998 ~f270432 ~f28069 ~f37556 ~f31113 f24251 ~f54909 f60897 ~s66514 f227973 s91249 s110948 ~f881211 ~f949580
    ~f949581 ~f975490 ~f1128604 ~f1128606 s226745 f1484453 ~f1698575 ~f1780407 ~f52956 ~f40483 ~f141933 ~f40482 ~f141891 ~f54920 ~f414775
    ~f414796 ~f606057
  Tintim*: f110247 s102628 s90039 c561263 ~f582820 f241001 f241004 s1570 c1767122
  Tintim, a série de 1991 em filmes*: c1661679
  Asterix*: c94039 s122781
  Alvin e os Esquilos*: ~f21767 s2160 ~f161189 ~f367956 f21793 ~f57242 f3126 f48246 c167613 ~f119812 s64572 ~f276109 ~f655921 ~f57524
    ~f276111
  Gasparzinho*: s6755 ~f392410 ~f46163 c8819 s8627 f5833 f31170 s31527
  Inspetor Bugiganga*: s4035 ~f701087 ~f431230 c237445 f33868 ~s16173 f64633 s62508
  Os Smurfs*: f53566 s5687 ~f357677 ~f49240 ~f613736 ~f217333 c134897 ~f79443 ~f220845 f137116 s123591 f936108 ~f358180 ~f831978 ~f49045
    ~f358148
  Ursinho Pooh*: ~f36540 ~f81310 ~f72185 f250480 ~f24926 s2005 ~f80357 ~f268843 ~f420411 ~f71145 f14903 ~f357684 ~f76669 f261339 f15655
    ~!s973 f13706 f13691 f16394 f13682 f14885 s3527 ~f275604 ~f236833 f51162 ~!s55358 f420814 ~!s228674 ~!s229023 ~f197754 ~!s56933
  Barbie*: f15167 f15015 f15016 f15165 c411859 f15906 f21705 f13002 f13283 c447622 f13004 f13459 f16418 f23566 c422361 f44874 f57737 f73456
    f77499 s61838 f129533 f168903 f227200 f255718 f285733 f316322 f355111 f377897 ~c530783 f415749 f417047 f434757 f476631 s89092 ~s211638
    f738215 f812456 f850818 s199175 f1012801 ~f1034470 ~f1165223 f1093349 s233064 f1170657 f1425816 f1760311 f361380 ~f58866 ~f395885
    ~f1645248 ~!s289483 ~!s335643
  Barbie, o filme com atores: f346698
  Mickey*: s2330 f15400 s2467 f21448 f22643 f21385 f13378 ~!s3934 s46879 ~!s70823 ~!s139612 s109930 ~!s127633 f864388 f864390 ~c1320586
    ~f1037929 ~f1139979 ~f1166714 ~!s234560 ~f1389038 ~!s232869 ~f1715686 ~f14813 ~f25831 ~f67166 ~f687215 ~f1139087 ~f234567 ~!s41997
    ~f1843049 ~f1773459 ~!f1722167
  Winx: s1848 f80797 f74658 ~f433641 ~f1406673 ~f1406675 ~f860716 f290841 ~s69919 ~s68350
  Monster High: s41974 ~f183443 c224026
  Ilha dos Desafios: s6618 s8616 s19123 s33507 s75868 ~!s67082 ~!s88069 s224285
  Os Muppets*: s4459 f11176 ~f104934 f14900 f11899 ~!s565 ~f13247 f10437 f10874 s6575 f13352 f20910 c256377 s62815 ~!s77410 s92824 ~s194573
    f1548113 f10208 ~f114671 ~f45731 ~f78491 ~f72717 ~f115994 ~f15909 ~f27190 ~f240000 ~f826914
  A Rocha Encantada: s2957 ~!s2844 ~s102318 s104002 ~f1566269 ~f1801852
  ALF: s4658 ~s11042 ~s10421 f10960
  Hora de Aventura: s15260 s94810 ~s131378 ~s256694 ~f355460 ~f1157160
  Steven Universo: s61175 f537061 s94280 ~f1151609
  Apenas um Show: s31132 f354857 ~s256695
  Ursos Sem Curso: s63401 f677638 ~!s117030
  O Incrível Mundo de Gumball: s37606 s291904 ~s133529
  O Laboratório de Dexter*: s4229 f56828 ~f391690
  Johnny Bravo*: ~f1291206 s2405 ~f1239031 f284483
  Du, Dudu e Edu*: s606 ~f568024 ~f935326 ~f637016 f50300
  A Vaca e o Frango*: ~f504276 s3611 ~s177
  Coragem, o Cão Covarde*: ~f214163 s2085 ~f381372 ~^f843906
  Billy e Mandy*: ~f783113 s897 ~s4246 c1266169 ~f925946
  KND*: s2660 c1451107
  As Meninas Superpoderosas*: s607 f59387 f212970 f942766 f287018 =s12406 =s66149 ~f268199 ~f1291201 ~f1330300
  Pokémon*: s60572 f10228 ~f33376 ~f791427 f12599 ~f36756 ~f268998 ~f211805 f10991 ~f36753 ~f791437 f12600 ~f293245 f36897 f295613 f33875
    ~f211814 s13230 ~f1359126 f36218 ~f351802 f34065 ~f504309 f34067 ~f665578 f137773 f16808 ~f216651 ~f613251 f25961 ~f665579 ~f456679
    f47292 ~f665580 ~f697885 f39057 ~f665581 f50087 ~f504327 f88557 f115223 ~f665584 ~f272087 f150213 ~f249424 f227679 ~f377909 s61295
    ~f407482 f303903 ~f332485 ~f1677413 f350499 ~f389621 f382190 s67882 =f436931 f494407 f447404 =f571891 s96420 s104518 f662708 s132636
    ~f925539 s207567 ~f939263 s199966 ~f1093017 s220150 s232215 s232214 ~f1199446 s221301 ~f1239022 ~f1356435 ~f1430394 ~f1469064 ~s343916
    s296540 f1759192
  Big Mouth: s74204 ~s94252
  Os Simpsons*: ~s336714 s456 c1554359 ~f116440 ~f1643814 ~f673595 ~f825597 ~f846214 ~f1529804 ~f877183 ~f962659 ~f1015602 ~f1058732
    ~f1121116 ~f1284004 ~f1358947 f1399914 ~s304530 f1716513 ~f1725116 ~f1729723
  Uma Família da Pesada*: ~f255518 ~f276646 s1434 f65215 ~s15632 ~f1788735 ~f1827764
  American Dad: s1433 ~f655797
  Futurama: s615 c13800 ~f279687
  South Park*: s2190 f9473 c913392 c993732 f1190012 f1219926 f1290938 ~f16486 ~f16487 ~f1237982
  Bob's Burgers*: s32726 f504827 ~f854456 ~f1794619
  Beavis e Butt-Head*: s13943 c939227 s203489 ~f201300 ~f340898 ~f893181
  Aqua Teen*: s251 c823573
  Metalocalypse: s653 c1112141
  Os Irmãos Aventura: s2418 f828898
  Rick e Morty*: s60625 =s202282 ~s325418
  Festa da Salsicha: f223702 s213249
  Bob Esponja*: s387 c275402 s99588 s126824 f831815 f1104845 ~f1088812 ~f1354627 ~f1495506 ~f1589799 ~f1723884 ~f298016 ~f1608833
  Invasor Zim: s3793 f472983
  A Vida Moderna de Rocko*: s657 f439059
  Ei Arnold!: s537 c725600 ~f397081 ~f397086 ~f803975
  Rugrats*: s3022 c57129 s130 ~f55289 =s124920 ~f309194 ~f272698
  Rocket Power*: s2009 c1470228
  Os Thornberrys: s2408 ~f106333 f14317 ^f20694
  Os Padrinhos Mágicos*: s4630 s247246 ~c765177 ~c555167 ~(c721375 ~s129565)
  Jimmy Neutron: f12589 s2129 ~f760775 ~^c555167 ~s18848
  The Loud House*: s68073 c1280862 s93260 f1216512 ~f1015720 ~f465752 ~(c1298826 s211779 f1478406 f1673194)
  Patrulha Canina*: s57532 c893731 ~f552095 ~f624620 ~f743439 ~f991833 ~f1507275 ~f1543542 ~f1627824 ~s214875
  Shaun, o Carneiro*: s3902 c899158 ~f374252 ~f785545 ~s82679 ~s98840 ~s100605 ~s19889 ~s340618
  Wallace e Gromit: c529 f533 f929204 ~s80616
  Kim Possible: s2345 c761546 ~!=f520720
  Phineas e Ferb: s1877 f71689 f594328 ~s67549 ~f284019 ~f392216 ~s317375 ~s296764
  Hora do Recreio*: s1546 c421084
  DuckTales*: s720 f10837
  Tico e Teco*: s1615 f420821 ~!s96715 ~!s82707
  Pateta*: s2235 c410261 ~f105325 ~s129902 ~f26988
  Aladdin: c86027 s2745
  Hércules: c978459 ~s2567
  A Pequena Sereia: c33085 ~s2675
  Enrolados: c1268789 ~f82881 s70047 ~s211752
  Frozen: c386382 ~f326359 ~f460793 ~f741074 ~s103848 ~s134297 ~!f431562 ~!f1549292
  Moana: c1241984 ~f444341
  A Nova Onda do Imperador: c178117 ~s4623
  O Rei Leão: c94032 ~(f359983 s64752) ~s4429 ~f938608
  O Rei Leão de 2019: c762512
  Tarzan: c106768 ~s2395
  Lilo e Stitch: c97461 s2355 ~f120115 ~s20757 ~s93169 ~f1720486
  Lilo e Stitch com atores: c1504372
  Atlantis: c100965
  Tinker Bell: c315595 ~f86130 ~f269437
  Toy Story: c10194 ~f213121 ~f256835 ~s323849 ~!f718789 ~!(f16187 s3744) ~f77887 ~f82424 ~f130925 ~f594530 ~s39905
  Monstros S.A.: c137696 ~s90461 ~f13931 ~f258152
  Procurando Nemo: c137697 ~f296850 ~f427004
  Os Incríveis: c468222 ~f13932 ~f55423 ~f546728
  Carros: c87118 ~s114502 ~f13934 ~f56553 ~f140967 ~f39030 ~f24328 ~f171536 ~f148605 ~f148607 ~f148608 ~f148606 ~f141528 ~f230767 ~f296137
    ~f286189 ~f483396 ~f296159 ~c270252
  Ratatouille: f2062 ~f13061
  WALL-E: f10681 ~f13413
  Up: f14160 ~s114501 ~f24589 ~f72962 ~f1076364
  Valente: f62177 ~f141423
  Divertida Mente: c1022790 ~s255868 ~f370082 ~f355338
  Viva, A Vida é uma Festa: c1451578 ~f449621
  Soul: f508442 ~f811367
  Luca: f508943 ~f876716
  Zootopia: c1084247 ~s114463
  Operação Big Hero: f177572 ~s68665 ~s114466
  Como Treinar o Seu Dragão: c89137 ~(s44305 s78173) ~f638507 ~s136322 ~f47626 ~f79379 ~f91417 ~f298115
  Como Treinar o Seu Dragão com atores: c1458864
  Dragões, Equipe de Resgate: s94045 ~c759368 s138955
  Kung Fu Panda: c77816 ~s39898 ~s82747 ~s129959 ~f15854 ~f50393 ~f81003 ~f381693
  Madagascar: c14740 ~s7869 ~f270946 ~s61751 ~(s109330 ~f836586 ~f904039) ~f10258 ~f25472 ~f161143 ~s71867
  Shrek: c2150 ~f13394 ~f48466 ~(c94602 ~s61886 ~f83201 ~f462650) ~f26840 ~f25523 ~f58508 ~f51256 ~f118249 ~f82530
  O Espanta Tubarões: f10555 ~f118254
  Os Sem-Floresta: f7518 ~f85693
  Spirit: c806483 ~s71680 ~s101400 ~s92204 ~f653904 ~f773935 ~s206892
  Monstros vs. Alienígenas: f15512 ~f24884 ~f53985 ~f118248 ~s60789
  Trolls: c489724 ~s76205 ~s113378 ~c1184152 ~f722812
  Turbo: f77950 ~s63157
  Cada Um na Sua Casa: f228161 ~f256346 ~s67242 ~f490156
  O Poderoso Chefinho: c519457 ~s77606 ~s197429 ~f1045944 ~f460789 ~f735364
  Os Croods: c464577 ~s64783 ~s132559 ~f801876 ~f801735
  Abominável: f431580 ~s157433
  Meu Malvado Favorito: c86066 ~c544669 ~f54559 ~f54551 ~f54553 ~f229405 ~f229407 ~f229408 ~f375186 ~f366142 ~f366141 ~f366143 ~f403052
    ~f484809 ~f553903 ~f579524 ~f624995 ~f764079 ~f878357 ~f1207417 ~f1321909 ~f1325595 ~f1018814 ~f1325594
  Hop: f50359 ~f240159
  O Lorax: f73723 ~f125445 ~f125448 ~f125453
  Pets: c427084 ~f424873 ~f424889 ~f624993
  Sing: c544670 ~f448450 ~f449124 ~f449655 ~f931633 ~f945322 ~f1371727 ~f1866031
  O Grinch: f360920 ~f580312
  Os Caras Malvados: c1231053 ~s302540 ~f1046032 ~f1329336 ~f981424 ~f1417421
  Megamente: f38055 ~f1239251 ~s157432 ~f57718
  Capitão Cueca: c732397 ~s80805 ~s105398
  Hotel Transilvânia: c185103 ~s72442 ~s256322 ~f140974 ~f459159 ~f813258
  O Bicho Vai Pegar: c66761 ~f71430 ~s231821
  Angry Birds: c531315 ~s46848 ~s69353 ~s70933 ~!s154647 ~!s228103 ~f408992 ~f657273 ~f130758 ~!s204247 ~!s139480 ~!s120126 ~!s330509
  A Era do Gelo: c8354 ~s158307 ~f17963 ~f46247 ~f21044 ~f55692 ~f98857 ~f79218 ~f367326 ~f387893 ~f421725 ~f1271927 ~f63516
  Robôs: f9928 ~f121678
  Tá Chovendo Hambúrguer: c177467 ~s70967 ~f252884 ~f252875 ~f252882 ~f252878
  Cegonhas: f332210 ~f438143
  Pé Pequeno: f446894 ~f568701

  Cidade de Deus: f598 s223397
  Cidade dos Homens: s3317 f7343 ~f391056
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
  Turma da Mônica, os desenhos*: s67431 f244461 f352302 f329794 ~f444644 f51137 c53721 f122214 f306792 ~f292485 ~f386031 ~f413200 ~c1316566
    ~f1142667 ~f1142666 ~f444205 ~f911928 ~f1883150 f723805
  Castelo Rá-Tim-Bum*: s35254 f82142
  Detetives do Prédio Azul*: s71171 c666935 ~s137560 ~f1026372 ~f1122033
  Malhação: s14424 ~s126675 ~s228187 ~s112468 ~s318678 ~s339771
  Carrossel: s46150 ~s95509 c915536

  Homem-Aranha=: s1482 s4552 s2640 c225941 s3973 s1269 s888 s10079 c556 s1664 s3854 c125574 s34391 s72705 ^c531241 ^c573436 ^s138503 s220102
  Batman=: f125249 (s2287 f2661 ~c626517) s31749 c120794 ^(s2098 f14919 s4625 f15805 s513 f16234 f21683) (s2022 f20077) (c263 ~f13851)
    s15804 c1737864 f69735 c248534 s41676 ^f209112 ^c334996 f242643 s60708 c356688 f382322 ^f324849 f471474 c1313822 f581997 s79588 f732450
    ^c785583 ^(f414906 f806704) f1003579 f870358 s125909 c1560779
  Superman=: (f41800 s12662) (f1924 f8536 ~(f9531 f11411) ~f1452) s4515 ^s4303 s4604 f19323 f13640 ^c290933 f56590 f103269 ^f49521 f166076
    ^(f487670 f487672) f618355 ^f618354 s95057 f886396 s125928 ^c1540907
  Liga da Justiça=: ^(s1618 s84200) f14011 f30061 ^f76589 ^(c256287 c702342) (f323027 ~s63266) s68837 ^(f141052 f791373) ^c1178688 f251768
    c1150569
  Jovens Titãs=: ^(s604 f16237) ^(s45140 c689974) ^c466894 s75450
  Super Amigos=: ^(s936 s10159 s10610 s10158 s10157 s10156) ^(s1618 s84200) f355142 s66287
  Mulher-Maravilha=: f161620 s4331 f15359 ^c468552 ^f537055
  Aquaman=: s10724 f65584 ^c573693 s98137
  Esquadrão Suicida=: ^(f297761 f436969 s110492) s229926
  Flash=: s236 ^s60735 ^f298618
  X-Men=: ^(s4574 s138502) ^(c748 c453993) s668 s6549 s43146 s38247 s225656 s117657
  Os Vingadores=: s2164 ^c86311 c286904 f14613 ^s33623 ^s59427 s1300 s70801 s91278 c747874 f372631 f257346
  Quarteto Fantástico=: s1651 f22059 s2901 c9744 s132 f166424 ^f617126
  Hulk=: (s648 c114431) s6332 f1927 ^f1724 f30675 s40044
  Homem de Ferro=: s3097 f13647 ^c131292 s7330 s45418 f169934 s77362 ^(s274388 s294895)
  Capitão América=: c197476 f13995 ^c131295
  Demolidor=: f9480 ^(s61889 s202555)
  O Justiceiro=: f8867 f7220 f13056 ^(s67178 f1439930)
  Tartarugas Ninja=: s160 c1582 s3909 ^(s2284 f34003) f1273 s29955 (s51817 ~!f366861) c401562 ^(s81026 f765172) ^(c1156855 s231394)
  Transformers=: ^(s4269 f1857 s19237 s11841 s19553) (s958 s932) s20469 (s982 s75911 s10085) ^(c8650 f424783 f667538) s10548 ^(s32910 f268092 s63090) (s38881 ~s85521) ^(s100617 s117682 s128255)
    ^(s67316 f521494 f535401) s157747 f698687 f1760194 s83002 s125574 s295480
  Mestres do Universo=: (s931 ~f19386 ~s14755) f11649 s3035 ^(s96658 s234721) s96659 f454639 s331349
  She-Ra=: ^s14755 s79732
  Sonic=: (s44 ~f87442) s2404 f16355 s10926 s62211 ^c720879 s115577
  Resident Evil=: c17255 ^(c133352 s110642) f460458 s108296 f1423191
  Tomb Raider=: c2467 f338970 s117830
  Hitman=: f1620 f249070
  Godzilla=: c374509 c374511 (f929 s11100) !c374512 ^(c535313 c1767969 c1539140) f315011 c535790 s111177 c1474814
  King Kong=: c135495 s15126 c135498 (s12620 c1061845) f254 s66248 ^(c535313 c1767969 c1539140)
  Os Caça-Fantasmas=: (c2980 ~(s2286 s4793)) f43074
  RoboCop=: (c5547 ~s3411 ~s5191 ~s12066) f97020
  O Garoto do Futuro=: (c43066 ~s10823) ^(s34524 f877703 s239207)
  Jornada nas Estrelas=: ^(s253 s1992 c151) ^c115575
  Avatar, A Lenda de Aang=: ^(s246 f980431) ^f10196 ^s82452
  Ben 10=: ^(s4686 s6040 s31109 s46922) ^(s68295 f724475)
  DuckTales=: ^(s720 f10837) s72350
  O Clube das Winx=: ^(s1848 f80797 f74658 f290841) s97175 s286822
  Monster High=: ^(s41974 c224026) (c1741642 ~s237302) (s131532 ~s247806) c1040152
  Turma da Mônica=: ^(s67431 f244461 f352302 f329794 f51137 c53721) ^(c809460 s157485) f1056437 s95184 s241818 f1505419
  O Auto da Compadecida=: s91630 c1219938
  A Pantera Cor-de-Rosa=: ^(s114772 s12479 s14693 s5559) c937 c130440
  Asterix=: ^(c94039 s122781) c2396
  Tintim=: ^(f110247 s102628 s90039 c561263 f241001 f241004 s1570 c1767122) ^c1661679
  O Grinch=: ^f360920 (f13377 ~f52207 ~f46963) c1738568
  O Lorax=: ^f73723 f38060
  Miraculous=: ^s65334 ^c1241422
  Aladdin=: ^(c86027 s2745) f420817
  A Pequena Sereia=: ^(c33085 s2675) f447277
  Moana=: ^c1241984 f1108427
  O Rei Leão=: ^c94032 ^c762512
  Lilo e Stitch=: ^(c97461 s2355) ^c1504372
  Como Treinar o Seu Dragão=: ^c89137 ^c1458864 ^(s94045 c759368 s138955)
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
  Battlestar Galactica=: ^(s501 c284151 s4621) ^(s71365 s1972 s877 f69315 f105077 f257368)
  Kingdom, o da China=: s46437 c982641
  Maldosas=: ^(s31917 s46958 s79863 s110531) s64000 s102567
  Gossip Girl=: ^(s1395 s95249) s61918 s115642
  The Office=: (s2996 f1812063) ^(s2316 s253941 f1889863) s90762 s128822 s256480
  Suits=: ^(s37680 s85950 s259453) s77548 s83334
  The Inbetweeners=: ^(s7317 c279959) s38952
  The Good Wife=: ^(s1435 s69158 s226285) s66781
  Skins=: s900 s34390
  Bourne=: s25397 ^(c31562 s83949)
  Onze Homens e um Segredo=: f299 ^(c304 f402900)
  Brinquedo Assassino=: ^(c10455 s90462) f533642
  Uma Noite Alucinante=: ^(c1960 s62264 f2186) c1826734
  High School Musical=: ^(c87253 f60405 s85801) f36151 f347701 f321187
  My Little Pony=: ^(f359878 f276311 f25400 s345 s588) ^(f276303 f276306 f257192 f25396 f19789 f256439 f290996 f57505)
  A Grande Família=: s220934 ^(s16183 f56049)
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

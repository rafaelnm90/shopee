# Lições do celular

O que cada passo no celular do robô ensinou (pedido do Rafael de 19/12/2026, DECISOES.md, Trabalho com o Claude): o
erro, o app que se atualizou, o botão que mudou de lugar ou de nome, a coisa que apareceu ou sumiu da tela e também o
acerto que vale repetir. Lido antes de mapear uma tela pelo explorar e antes de mexer no código que toca no celular
(robô da Shopee Vídeo, Flow, gravação do curso). Cada caso analisado (casos_robo.yml) que ensina algo vira uma lição
aqui, na mesma mudança que o corrige.

Só técnica, rótulos fixos e números: nada da conta, nenhum produto, link, nome ou texto de aula.

Cada lição: o que aconteceu, como foi resolvido e a regra para as próximas.

## App que se atualizou

1. **O Chrome 158 escondeu a página da leitura da tela.** Depois da atualização, a leitura da tela só via a página com
   um serviço de acessibilidade ligado (P333 1). Resolvido ligando o Menu de acessibilidade pelo adb durante o curso.
   **Regra:** a versão de cada app vai ao registro quando muda (o Chrome na vez do curso; a Shopee e o Flow em cada
   rodada do robô, "celular: versão dos apps"); a falha que começa logo depois de uma atualização é procurada primeiro
   nela.

## Botão que mudou de lugar ou de nome

2. **O mesmo botão tem nomes diferentes em cada celular.** No Motorola, o "Desfixar" da Shopee aparece como
   "Desafixar" (P263 1). **Regra:** tocar pelo texto exato, com os nomes conhecidos de cada celular
   (`interacoes_shopee_video.rotulo_na_tela`), e nunca por um ponto fixo da tela; o nome novo entra na lista dele.
3. **O cartão do produto sobe com o Rótulo de IA.** Com o rótulo ligado, o app põe a linha "Identificado como conteúdo
   gerado por IA" embaixo e o cartão sobe 40 px no vídeo de 720x1280 (03/11). **Regra:** medir o que o app põe por
   cima do vídeo com e sem o rótulo, e a seta, a moldura e a legenda sobem juntas.

## Coisa nova ou tirada da tela

4. **Uma janela nova por cima da página.** O Chrome passou a perguntar "Abrir PDF?" depois do Baixar (P346 2) e
   "Baixar o arquivo novamente?" no link que já tinha baixado (11/12 e 18/12). **Regra:** a janela nova é reconhecida pelo
   texto exato e respondida só pelo botão que não muda nada (o Continuar, o Baixar com a janela parada) ou pela tecla
   voltar; nunca um botão de comprar, pagar ou concluir.
5. **O site pôs coisas novas no meio da lista.** O site do curso pôs aulas novas no meio da lista, e o número das
   seguintes mudou (12/12). **Regra:** marcar cada item pelo que ele é (o nome, o módulo), nunca só pela posição, e
   reler a lista antes de seguir.
6. **A página ficou em branco depois de horas parada.** O Chrome abriu na página de Nova guia, sem a barra de endereço
   (30/11). **Regra:** conferir onde o app está antes de cada passo (a tela da frente), e não supor que ele ficou
   onde estava.
9. **A Shopee passou a confirmar o Salvar do produto da vitrine.** Na vez da vitrine de 19/12, às 08:07, o Salvar do
   formulário Editar Informações do Produto abriu a janela "Salvar Informações do Produto" (as mudanças valem para
   todos os produtos relacionados), com o Cancelar e o Salvar dela. O robô esperava a lista dos produtos, que não
   voltou, e a vez parou. Resolvido tocando no Salvar da janela, o da mesma linha do Cancelar
   (`vitrine_shopee_video.salvar_da_janela`); o Salvar da barra de baixo continua na leitura da tela, atrás da janela,
   e nunca é o tocado. **Regra:** depois de um botão que salva ou envia, conferir se veio uma janela de confirmação
   antes de esperar a tela seguinte; com dois botões do mesmo nome na tela, o certo é o de dentro da janela, achado
   pelo outro botão dela.

10. **A plataforma nova tem botões sem nome e uma bolha por cima do player.** No mapa de 19/12, o play e a tela cheia
   do player da plataforma nova não têm nome, e a bolha da conversa com o suporte fica por cima do canto de baixo do
   vídeo em pé, bem em cima do botão da tela cheia. Resolvido achando o play e a tela cheia pelo lugar dentro da caixa
   do vídeo e conferindo o ponto contra todo botão proibido da tela, não só contra o alvo
   (`cursos_plataforma_nova.ponto_livre`). **Regra:** o toque pelo lugar confere que nenhum outro botão (a bolha, a
   ajuda, um aviso) está naquele ponto; o vídeo em pé já ocupa a tela e não vai à tela cheia.
11. **Na tela cheia, o Chrome deita a tela sozinho.** O toque na tela cheia do vídeo deitado da plataforma nova girou a
   tela para deitada, sem a barra do Chrome, e a tecla voltar saiu dela, de volta à página da aula, em pé (19/12).
   **Regra:** a tela cheia entra antes de o gravador ligar (cada gravação tem um tamanho só), e a tecla voltar só com
   a tela cheia conferida (sem a barra do Chrome e com o vídeo na página inteira): fora dela, a tecla sairia da aula.
12. **O mesmo aviso com mais texto.** O botão do aviso do app no alto da página inicial vem como "android logo Baixar
   agora!", não só "Baixar agora!" (19/12). **Regra:** o que nunca pode ser tocado é reconhecido também por um pedaço
   do rótulo, quando o pedaço não aparece em nada que o robô precisa tocar.
15. **No vídeo em pé, o Chrome esconde a barra de endereço.** Depois do Assista do canal de vídeos, a página do player
   veio sem a barra do Chrome, e a espera, que pedia o endereço na barra, não viu o player (19/12, a lista do curso 22
   não foi lida). **Regra:** a página é reconhecida pelo que está nela (o tempo do vídeo dentro da caixa dele), nunca
   só pela barra do Chrome, que some e volta com a rolagem e com o vídeo.
16. **Uma janela do app por cima da página inicial.** Às 16:32 de 19/12, a 1ª aula da vez não abriu: alguns segundos
   depois de a página inicial carregar, a plataforma abriu uma janela pedindo para baixar o app dela, e a leitura da
   tela passou a ver só a janela (o Baixar agora!, o "Não mostrar novamente" e o Close). A aula seguinte abriu, e a
   que não abriu volta na vez seguinte. **Regra:** as esperas da plataforma nova fecham essa janela pelo Close, nunca
   pelo Baixar agora!, e só a janela que tem o Baixar agora! (`fechar_da_janela_do_app`).
17. **O produto sem o Assista.** No mapa de 19/12, os e-books da plataforma nova não têm o Assista: a página do
   produto diz "Nenhum conteúdo existente" e mostra os módulos em cartões, e o cartão abre a página Conteúdos, com as
   aulas numeradas. A página de um curso com o Assista também mostra os cartões, mais embaixo. **Regra:** a página é
   reconhecida pelo conjunto (sem o Assista, com o aviso e os cartões), nunca por um sinal só, e a lista lida sem a
   contagem do site é conferida pela numeração das linhas, de 1 ao fim.
20. **O botão sem nome que parecia a tela cheia baixa o PDF inteiro.** No 1º e-book da plataforma nova (19/12, às 23:05),
   a página do documento mostra o leitor de PDF do site, com o Anterior, o Próximo, a conta "1 / 104 página(s)" e, no
   fim da linha, um botão com o desenho da tela cheia. Tocado, ele não pôs o leitor em tela cheia: o Chrome baixou o PDF
   inteiro (6,91 MB) e o Android abriu a janela "Abrir com" (o Files do Google ou o leitor do Drive, com o "Desta vez" e
   o "Sempre"). A tecla voltar fechou a janela sem escolher nada, e a página ficou no e-book, com o aviso "Download
   concluído" do Chrome. O leitor da página não serve para ler: a página nele tem uns 370 px de largura. **Regra:** o
   botão sem nome é conferido pelo log do Android (o pedido de abrir um arquivo, com o tipo dele) e pela tela de depois,
   nunca pelo desenho; o e-book vai inteiro ao servidor pelo PDF baixado (`guardar_o_documento`), e a janela de escolher
   o app sai sempre pela tecla voltar, nunca pelo "Sempre", que mudaria o app padrão do celular. O PDF que o mapa deixou
   na pasta Download sai junto do próximo baixado do mesmo nome (`_apagar_as_copias_de_antes`).

## Erro no caminho

13. **O produto fora da tela não foi achado.** No mapa de 19/12, o tocar no produto do canal de vídeos não achou nada:
   ele estava abaixo da parte da lista de compras que se via. **Regra:** rolar até o item ficar inteiro à vista, longe
   das bordas e dos botões que flutuam por cima (a Ajuda), antes de tocar.
14. **O rótulo curto achou outra coisa.** Com a página do player rolada, o tocar no botão do perfil pelo texto (uma
   letra só) caiu em outro ponto da tela e o menu não abriu (19/12). **Regra:** rótulo curto nunca sozinho: o botão do
   perfil é achado pelo formato e pelo lugar (no cabeçalho, à direita), e a página é aberta de novo pelo endereço
   quando o cabeçalho não está à vista.

18. **O gravador ligou antes da barra de endereço.** Na gravação do 1º vídeo do YouTube que as aulas recomendam (19/12,
   às 10:55), o gravador ligou antes de o endereço ser escrito, e os primeiros 17 s mostraram o app que estava na
   frente e as sugestões que o Chrome abre com a barra em edição. Resolvido escrevendo o endereço com o gravador
   desligado e o celular mudo, e esperando o player já gravando (`escrever_o_video`, o `antes_do_gravador` do
   `gravar_a_aula`). **Regra:** o gravador só liga com a aula ou o vídeo na frente; a barra em edição, outro app ou
   uma tela da conta ficam antes dele.
19. **O título de duas linhas encostou na linha de cima.** Às 19:59 e às 20:01 de 19/12, a última aula da mentoria
   abriu certinha, mas o robô a deu como outra aula: o título dela, em duas linhas, começa 6 px acima do fim da linha
   "Módulo • Conteúdo N", e a régua (até 5 px) pulou o título e leu a data de publicação no lugar dele. Resolvido
   lendo o título a partir do meio da linha de cima (`conteudo_na_tela`). **Regra:** a ordem das linhas de uma página
   vai pelo meio de cada caixa, nunca pelas bordas com uma folga fixa: o texto que quebra em mais linhas muda as
   bordas uns pixels.
21. **O Baixar da janela "Baixar o arquivo novamente?" mudou de nome.** Às 23:47 de 19/12, a 1ª vez com o caminho do
   e-book não trouxe o PDF: o botão do leitor abre uma guia em branco (about:blank), e, com o PDF do mapa ainda na
   pasta Download, o Chrome 158 perguntou "Baixar o arquivo novamente?", com o botão "Fazer o download novamente", que
   o robô não reconhecia (esperava "Baixar" ou "Fazer download"). A janela ficou sem resposta, e o PDF não veio.
   Resolvido com o rótulo novo na lista (`ROTULOS_DO_BAIXAR_DE_NOVO`), a espera da janela depois do toque
   (`_baixar_de_novo_se_pedir`) e a guia em branco fechada pela tecla voltar (`_voltar_ao_documento`). **Regra:** o
   botão de uma janela do Chrome é reconhecido pelo id dele (o positivo) e pela lista de rótulos, e o rótulo novo que
   aparecer vai para a lista na hora, com o print da janela no caso; uma tela nova depois do toque é guardada antes de
   a vez seguir (o explorar, com um caso 2 s e outro 8 s depois do toque).

22. **A janela do app levou o menu do perfil junto.** Às 00:33 de 20/12, a lista do curso 25 não foi lida: depois do
   toque no perfil, a janela "baixe o app" da plataforma abriu por cima do menu, a espera a fechou pelo Close e o menu
   sumiu com ela, e o Minhas compras nunca apareceu. Resolvido tocando no perfil de novo, na página de agora, até
   `VEZES_DO_MENU` vezes (`abrir_as_compras`). **Regra:** depois de fechar uma janela que tampava a página, o passo que
   ela interrompeu é refeito do começo, com a tela lida de novo; nunca se conta que o menu ou a folha que estava aberta
   continua lá.

23. **O vídeo do player prendeu o dedo que subia a página.** Às 01:45 de 20/12, a lista do curso 25 parou em "o módulo
   2 não abriu": para subir a página, o dedo encostava em y 900 da margem esquerda, e o vídeo do player, que ocupa a
   largura toda, estava ali (y 309 a 918). O toque que começa no vídeo é do player, e a página parou de rolar longe do
   perfil. Resolvido com o dedo começando logo abaixo do vídeo, ou logo acima, onde o arrasto anda mais
   (`_dedo_fora_do_video`). **Regra:** o ponto onde o dedo encosta decide quem recebe o arrasto; antes de rolar,
   conferir na tela de agora que ele não cai num vídeo, num mapa ou numa caixa que rola por dentro.

24. **Os módulos abertos esticaram a página além da subida.** Às 02:58 de 20/12, já com o dedo fora do vídeo, a lista
   do curso 25 abriu os módulos 2 e 3 e parou no 4: o acordeão da plataforma deixa vários módulos abertos (o 1 seguiu
   aberto), a página passou de 14 mil px, e as 20 subidas não chegavam ao perfil. Resolvido com a subida que vai até o
   perfil e só para antes quando a página não anda mais, e com os módulos fechados abertos todos numa descida só (a
   abertura em lote foi trocada pela leitura na própria descida, lição 25). **Regra:** um limite fixo de arrastos vale
   para a página de hoje, não para a de amanhã; a rolagem para pelo alvo ou pela página que não anda, e o que muda o
   tamanho da página (abrir, carregar mais) entra na conta do tempo.

25. **A formação antiga tem 34 módulos, não 14.** Às 04:21 de 20/12, com os 34 módulos abertos numa descida, a volta ao
   alto (120 subidas) parou no módulo 9 de uma página de mais de 100 mil px. Resolvido lendo a lista numa descida só:
   cada módulo fechado é aberto quando aparece, e as aulas dele são lidas logo abaixo do botão, sem voltar ao alto
   (`_descer_lendo`). No 1º teste, a aula de uma tela sem botão ia para o maior botão já visto, que era de um módulo de
   baixo, ainda fechado (os botões de baixo descem quando um módulo abre): ela é do módulo da última linha da tela de
   antes. E a lista só vale com o número exato de aulas de cada módulo, nem a menos nem a mais. **Regra:** numa página
   que cresce enquanto é lida, ler na mesma descida em que se abre; e o tamanho de um curso vem do caso guardado, nunca
   de um palpite num comentário (o "mais de 14 módulos" estava errado).

26. **A ligação caiu no fim da descida mais longa.** Às 05:45 de 20/12, a descida nova passou pelos 34 módulos em 10
   min (das 05:31 às 05:42) e, 3 min depois, a ligação com a leitura da tela caiu (RemoteDisconnected, com o adb também
   fora na hora do caso). A vez dava a lista como não lida e esperava 1 h para começar tudo de novo. Resolvido com a
   lista lida de novo na hora, com a ligação nova, depois de 30 s (`TENTATIVAS_DA_LISTA`), como as aulas já faziam.
   **Regra:** o passo longo (a lista inteira, uma aula longa) ganha uma 2ª tentativa na hora quando a ligação cai; a
   espera longa fica só para o erro que se repete.

27. **Duas aulas de mesmo nome viraram uma.** Às 07:36 de 20/12, a 2ª tentativa na hora leu a lista inteira dos 34
   módulos (das 07:05 às 07:36, sem a ligação cair), e só o módulo 20 não bateu: 9 de 10, nas duas descidas. A leitura
   contava cada nome uma vez só por módulo. Resolvido juntando as telas pela ordem das linhas, como uma emenda (a ponta
   já lida que começa a tela nova fica uma vez só), e a 2ª descida lê de novo só o módulo que não bateu; a lista que
   não bate fica à parte, com os nomes, para o Claude conferir no mapa do pacote. **Regra:** contar pelo lugar de cada
   linha, nunca pelo nome; o nome se repete em cursos grandes (os encontros ao vivo, os materiais).

28. **O caso da lista que não bateu mostrava só o fim da página.** Nas duas descidas de 20/12, o módulo 20 ficou com 9
   de 10, e o caso guardava a tela do fim da página (o módulo 34) e as últimas ações; os arrastos da lista (o
   `swipe_points` do arrasto sem embalo) nem entram nas ações do caso, que só anotam o toque, a tecla, o `swipe` e o
   `anotar_tela`. Resolvido com a página de volta ao módulo que não bateu, só rolando, e cada tela dele anotada no caso
   (`_mostrar_o_modulo_ao_caso`, até 6 telas, menos que as 8 ações que o caso guarda). **Regra:** o caso de uma falha
   tem de mostrar o lugar da falha; quando ela é descoberta longe dele, voltar lá antes de guardar, sem tocar em nada.
29. **A lista da vitrine voltou descida depois do Salvar.** Às 08:19 de 20/12, a categoria do produto foi salva (o
   Salvar do formulário e o da janela de confirmação funcionaram), e o app voltou ao Gerenciamento de Produtos com a
   lista descida no cartão editado. O robô reconhece a aba Produtos pelo "Adicionar Produto", que fica no alto da
   lista, fora da tela; tocou duas vezes na aba já aberta, que não sobe a lista, e a vez parou com "o Gerenciamento de
   Produtos da vitrine não abriu na aba pedida". Resolvido subindo a lista até o alto antes do toque na aba
   (`_ir_a_aba`). **Regra:** a marca que diz a tela pode estar fora da vista por uma rolagem: antes de dizer que a
   tela não abriu, levar a lista ao lugar da marca, só rolando.
30. **O vídeo acabou, e o Chrome seguiu dizendo que ele tocava.** Às 08:26 de 21/12, a aula 91 do curso 25 (64 s)
   gravou 678 s: no fim do vídeo, a plataforma nova emendou o conteúdo seguinte ("Próximo em 1 segundo"), ele não
   carregou ("A conexão ficou instável. Não conseguimos carregar o vídeo"), e a sessão de mídia ficou "tocando", parada
   em 64 s, até o limite da duração mais 10 min. A aula ficou inteira, mas o celular ficou 10 min à toa (como a aula 21
   do curso 7, em 10/12). Resolvido contando como fim o vídeo "tocando" que não anda a menos de 2 s do fim da duração
   da lista por 15 s (`OlhoNaAula._preso_no_fim`, `NO_FIM_DA_SESSAO`). **Regra:** o estado da sessão de mídia sozinho
   não diz que o vídeo anda; a posição tem de andar, e a parada no fim é o fim.
31. **O vídeo retomado de onde parou abre sem a capa.** Às 08:32 de 21/12, o robô pediu o celular no meio da aula 98
   do curso 25 (87 min), e o site guardou o vídeo em 34:28. Na volta, a página abriu sem a imagem de capa do vídeo
   (a que leva o título da aula na descrição), e a vez achava o player só por ela: sem a caixa do vídeo, ela não foi à
   tela cheia nem achou o play, e parou três vezes em "a aula não começou a tocar" (09:02, 09:17 e 09:32). O explorar
   das 09:37 mostrou, em pé e na tela cheia, no lugar da capa, um elemento sem nome do tamanho do vídeo, com o player
   por cima (o play, o tempo "34:28 / 1:27:13", a barra do tempo e o botão da tela cheia); e, sem nenhum play desde
   que a página abriu, nenhuma sessão de mídia, e as teclas de mídia não tocam nada. Resolvido achando o player também
   pela barra do tempo e pelo tempo dentro dele (`_caixa_sem_a_capa`) e, na tela cheia, conferindo a aula pela duração
   exata do player (`aula_na_tela`, `nada_diz_a_aula`), com a barra do tempo lida de novo depois da pausa e a saída da tela cheia pelo Chrome deitado (`VEZES_DA_BARRA`, `tela_cheia_deitada`). **Regra:** a marca que diz o lugar de uma coisa (a capa) pode
   faltar num estado que o mapa não viu (o vídeo retomado); achar o lugar também pelo que sempre está nele (os
   controles do player), e mapear o estado novo antes de mudar o código.

32. **A lista puxada já no alto se atualiza, e a rodinha tampa o botão.** Às 08:26 de 22/12, a vez da vitrine parou com
   "não achei Adicionar por Link de Importação na tela": para saber que a lista estava no alto, o robô a arrastava para
   baixo mais uma vez e via que nada mudava, e esse arrasto faz o app atualizar a lista. A rodinha (uma imagem sem nome,
   104 x 105 px, no meio da largura) ficou em cima do Adicionar Produto, e o toque caiu nela. Resolvido subindo só até a
   1ª linha da lista aparecer (`no_alto_da_lista`), esperando a rodinha sair e tocando de novo quando a folha não abre
   (`atualizando`, `_abrir_o_adicionar`). **Regra:** o alto de uma lista é reconhecido pelo que fica nele, nunca por
   mais um arrasto; e, antes de tocar no alto de uma lista, conferir que nada está por cima do botão.
33. **O vídeo que parou sozinho no meio da aula (23/12).** A aula 317 do curso 25, de 2 h 04, parou aos 5932 s sem ninguém
   tocar no celular e sem deploy na hora, e a gravação de 1 h 39 foi descartada para começar do zero. Resolvido com a
   gravação ligada: a tecla de mídia e, na vez seguinte, o play do player mandam o vídeo seguir do ponto em que parou
   (`cursos_robo.RETOMADAS_DO_VIDEO`, o registro "vídeo parado no meio, mandado tocar de novo"). **Regra:** o que
   para sozinho no meio de um trabalho longo é retomado do ponto em que parou antes de ser jogado fora.
34. **A gravação de 4 h perdida duas vezes na mesma manhã (24/12).** A aula 328 do curso 25 dura 4 h 08 s. Às 5h15, o
   gravador parou no limite fixo de 4 h, 10 s antes do fim, e a gravação inteira foi descartada; e, às 6h37, a
   atualização automática do Ubuntu reiniciou a unidade da gravação com 38 min gravados (na véspera, às 6h43, também).
   Resolvido com o limite do gravador pela duração da aula na lista mais 30 min (`FOLGA_DO_LIMITE`), com o gravador que
   para nos últimos 20 s valendo como a aula inteira, e com as unidades da gravação, do robô e do ajudante fora do
   reinício do Ubuntu (`servicos_linux/needrestart_shopee.conf`). **Regra:** todo limite fixo de tempo é comparado com o
   maior trabalho da lista antes de ele começar; e o trabalho longo do servidor fica fora do que o reinicia sozinho (a
   atualização do Ubuntu, das 6h às 7h, e o deploy), porque a unidade temporária que morre não volta.
35. **Contar o que está num carrossel (24/12).** A página do produto mostra os Vídeos em Destaque num carrossel: a leitura
   da tela só traz os cartões à vista, cortados na borda, alguns sem texto nenhum e às vezes dois com a mesma legenda.
   Resolvido pela posição: cada arrasto anda menos que um cartão, com o dedo parado no fim, e a posição diz quanto ele
   andou e qual cartão é o último (`destaques_shopee_video.contar_no_carrossel`). O cartão cortado na esquerda conta pela
   direita dele. **Regra:** em lista que rola para o lado, o arrasto é menor que um item; assim, a posição sozinha
   identifica cada um, sem depender do texto. E a parte da página que carrega por último é esperada antes de dizer que
   ela não existe.
36. **O site do afiliado no Chrome (24/12, das 20h15 às 20h41).** Entrar pelo Google deu certo de primeira, e o caminho deixou
   cinco lições. A página de login da Shopee não aparece na leitura da tela (só o boneco do VLibras): o Ok do idioma e o
   "Entrar com Google" saíram pelo ponto, com a foto vista antes. O tocar "Google" caiu no menu ⋮, que se chama
   "Personalizar e controlar o Google Chrome": **Regra:** com um rótulo curto, usar o texto inteiro do botão. Arrastar
   devagar para o lado, numa página, seleciona o texto e abre a pesquisa do Google. O voltar sai da página, não só da
   janela que abriu. O endereço do painel inicial leva à loja de aplicativos, mas o do cadastro (`payment_setting`) e o do
   relatório de cliques (`report/click_report`) abrem direto. Resolvido com o passo `afiliado:PÁGINA`, que abre sempre na
   guia do robô (cada olhada pela barra de endereço deixava uma guia a mais) e em que o Editar, o Salvar e o Sacar são
   recusados.
   À noite, das 21h48 às 22h09, a página dos relatórios pulou para dentro do app da Shopee três vezes, logo ao abrir, e o menu
   do Chrome não estava mais na tela. O cadastro não pula: com ele aberto, o ⋮ e o "Para computador", o site inteiro passou à
   versão de computador, os relatórios abriram e a tabela veio com todas as colunas. **Regra:** no site que pula para o app,
   pedir a versão de computador numa página que não pula, e só depois ir à que se quer. A versão de computador fica ligada na
   guia: às 23h37, o relatório abriu direto, e um toque a mais no "Para computador" a teria desligado. **Regra:** antes de tocar
   numa chave, ler se ela já está ligada. O Exportar leva à Gestão de exportação, com os arquivos de todos os dias, o mais novo
   em cima, e o de baixar é um ícone no fim da linha: achar o arquivo pela hora no nome, nunca pelo lugar na lista.
37. **Ver, pensar e tocar em exploradas seguidas (24/12).** Nove exploradas curtas, uma atrás da outra, cada uma com a foto da
   tela vista antes da seguinte, abriram o site em 13 min, sem nenhum toque às cegas. O preço: a vez do curso ficou 11 min
   parada depois da última, até a volta do agendador. Agora ela volta sozinha 5 min depois
   (`cursos_robo.ESPERA_DEPOIS_DO_EXPLORAR`).

38. **Uma leitura fora do lugar jogou fora 42 minutos de aula (25/12).** Às 5h35, a gravação da aula 348 do curso 25 parou em 2523 s de
   3493 s. O caso guardado mostra o vídeo tocando, em 2528 s, na hora da nossa própria pausa: ele não tinha parado nem voltado. A
   sessão de mídia do Android guarda a posição de quando o vídeo começou a tocar, e a de agora sai da conta com o relógio do celular
   (`/proc/uptime`); na leitura em que o relógio não vem, a posição volta ao começo, e isso valia como "outro vídeo começou" na
   mesma hora. Resolvido: o relógio é pedido de novo, a leitura sem ele não conta (`sem_hora`), e a volta só vale em duas olhadas
   seguidas (`LEITURAS_DA_VOLTA`). E a parada antes do fim diz agora por que parou e onde o vídeo está. **Regra:** uma leitura só do
   celular nunca joga fora um trabalho longo; o que faz parar é visto duas vezes.

39. **O calendário do site não lê o que se digita: ele anda pelas teclas (25/12).** Três tentativas de escrever as datas no período do
   relatório de cliques falharam (8h47, 9h27 e 10h29), cada uma por um motivo que eu supus. A foto da 3ª mostrou o que acontecia:
   com o calendário aberto por cima, o teclado está nos **dias**, e não no campo. O "ir para o fim" que eu mandava marcou o dia 31,
   e os números não foram a lugar nenhum. Resolvido: o dia marcado anda por teclas (Page Up e Page Down mudam o mês, Home vai ao dia
   1º, a seta para a direita soma um dia), a partir do começo que está valendo, e o Enter escolhe o começo e depois o fim
   (`cliques_do_site.escolher_o_periodo`). Assim qualquer período entra, também o que não acaba ontem. **Regra:** a janela que se abre
   por cima não aparece na leitura da tela: olhar a **foto** dela logo na 1ª falha, antes de tentar outro palpite; e conferir os valores
   na página antes de seguir (foi o que impediu um relatório errado de ser guardado).

40. **"O app mudou" era só um produto esgotado (25/12).** O 1º ensaio do caminho, pelo Motorola, às 10h28, acusou que a página do produto
   tinha mudado. A foto do caso mostrou o cartão de um kit de Natal com "Esgotado" em cima e uma lista de parecidos embaixo: sem
   estoque, a Shopee não abre mais a página do produto. Resolvido: a tela do esgotado é reconhecida (`postador_shopee_video.esgotado`), o
   vídeo dele fica de lado na hora, como o de loja de férias, sem gastar a edição, e o ensaio tenta outro produto, até 4, antes de
   dizer que a tela mudou. **Regra:** antes de acusar uma tela nova, ver se ela não é a de um caso que acontece na loja (esgotado,
   férias, anúncio que mudou de nome), e testar o caminho com mais de um produto.

41. **O site que não faz o que foi pedido quase sempre diz por quê, na tela (25/12).** Com as datas certas no relatório de cliques, o
   Exportar de 54 dias e o de 24 não criaram arquivo nenhum, e o programa só sabia dizer "o arquivo não ficou pronto". Uma foto da
   tela em cada passo mostrou a janela do site: "Limite por exportação de dados é de no máximo 7 dias". Na semana seguinte da
   leitura, o "Download concluído" do Chrome, no alto da tela, cobria o campo da data, e o toque caía nele. Resolvido: o período longo
   vai em pedaços de 7 dias, um arquivo cada (`cliques_do_site.partes_do_periodo`), e o aviso do Chrome sai arrastado para cima antes
   de mexer na página (`_tirar_o_aviso`). Dois arquivos pedidos no mesmo minuto saem com o mesmo nome: o segundo espera o minuto
   virar. **Regra:** o botão tocado que não dá em nada pede a foto da tela **logo depois do toque**, e
   não a da página em que o programa desistiu.

42. **O curso em que os cartões são só imagens (25/12).** Às 13h33, a lista de um curso da plataforma nova não foi lida, e o celular ficou
   parado: a página do produto não tinha o Assista, nem o aviso dos e-books, nem o nome dos módulos, só fileiras de imagens que rolam para o
   lado, com o nome do arquivo no lugar do nome. Em vez de ler as imagens, a olhada no que um cartão abre resolveu: a página Conteúdos de
   qualquer módulo tem a escolha com **todos** os módulos do curso, na ordem. Resolvido: um cartão qualquer é aberto, e a lista sai módulo
   por módulo pela escolha (`cursos_plataforma_nova.ler_a_lista_pela_escolha`); a aula abre pelo mesmo caminho. Três cuidados: nessas
   páginas o cabeçalho do site fica parado no alto (o que está atrás dele não é tocado); a lista da escolha encolhe com as setas do alto e
   do pé, e a opção embaixo delas não é tocada; e o nome do módulo muda antes das aulas, que só valem quando não são mais as do módulo de
   antes. **Regra:** a página sem o que o programa procura quase sempre leva a outra que tem; antes de decifrar a difícil, abrir um item dela
   e olhar a seguinte. E o arrasto lento do explorar em cima de um cartão ou de um texto vira toque longo: começar o dedo num vão da página.
43. **A leitura da tela com o nome de antes (25/12).** Às 15h24, a 2ª aula do curso dos cartões não abriu: o módulo tocado estava
   escrito na escolha, com as aulas dele embaixo, e a leitura da tela ainda dizia o nome do módulo anterior, por mais de 20 s. O robô
   só aceitava o nome novo. Agora ele aceita também as aulas, que já eram outras (`por_o_modulo`). **Regra:** para saber se a página
   trocou, conferir por duas coisas diferentes dela, e não só pelo rótulo do botão que acabou de ser tocado.
44. **O campo que o teclado esconde some da leitura (25/12).** Às 15h17, o login de um site novo parou logo depois do e-mail: o
   teclado cobriu o campo da senha, e a leitura da tela não traz o que está embaixo dele. O robô entendeu que a página tinha mudado.
   Agora, com o cursor no e-mail e a senha fora da leitura, ele aperta o Tab, confere que o cursor caiu num campo de senha e só então
   escreve; e a tela em que um login para vai aos casos. **Regra:** antes de dizer que a página mudou, lembrar do teclado aberto: o
   que ele cobre não aparece na leitura, e o Tab leva ao campo seguinte sem precisar vê-lo.
45. **O toque pelo lugar da foto de antes (25/12).** Às 16h12, no login de outro site, toquei no lugar em que o "Entrar com senha" estava
   na foto da tela de 10 minutos antes. O voltar que eu dei para fechar o teclado, já fechado, tinha voltado uma página, e o toque caiu no
   "Entrar com Apple". Nada foi escrito, mas a tela era outra. Antes disso, o mesmo tipo de passo cortou uma aula que tinha voltado a
   gravar. **Regras:** toque pelo lugar só logo depois de uma foto da mesma tela, na mesma leva de passos; a tecla voltar só com o
   teclado aberto na leitura da tela; e, em página de login, nunca pelo lugar: o caminho vai no código, pelo texto do botão, com teste.
46. **O link que só tem nome (25/12).** Embaixo das aulas da plataforma nova há links como "... CLIQUE AQUI". A leitura da tela traz o
   nome, e não o endereço: ele só vem do menu que o Chrome abre com o dedo segurado no link ("Copiar endereço do link"). A leitura
   procurava "https://" no texto e contava 0 links, e ninguém reclamava. **Regra:** contar como link o que a página trata como link (o
   nó que se toca, com a descrição), e não o que parece um endereço; o "0 links" numa página com "clique aqui" é defeito.

47. **O "login feito" que ainda não era (25/12).** Às 16h33, o login de um site disse "feito" e a página era outra: o pedido de um código
   de 6 números, mandado por e-mail, com 15 minutos de validade. O robô só olhava se o campo da senha tinha saído da tela. Agora, depois
   da senha, ele espera a tela do código por uns segundos e, com ela, lê o número no Gmail do próprio celular, só o e-mail dele
   (`codigo_do_email`), e o escreve. **Regra:** o fim de um login é a página que ele abre, e não a senha que saiu da tela; e a página que
   pede um código é reconhecida pela frase que diz para onde ele foi, porque a palavra "código" sozinha aparece em qualquer curso.

48. **A lista que disse documento e era vídeo (25/12).** Às 16h49, a gravação parou numa aula que a lista dava como documento: a página
   era um vídeo de 8 min, com uma imagem de capa feita pelo professor. O robô decidia o tipo pelo nome do arquivo da miniatura (".png"
   não é de vídeo) antes de olhar a duração, que estava ao lado. Agora a duração decide primeiro (`cursos_plataforma_nova.tipo_da`).
   **Regra:** entre duas pistas do mesmo item, decidir pela que só um dos tipos pode ter (documento não tem duração), e não pela que o
   dono da página pode trocar.

49. **O campo com só uma beirada à vista (25/12).** Às 17h08, no login de um site, a leitura da tela dava o campo da senha com 37 px de
   altura: o resto estava embaixo da faixa de senhas do teclado. O toque no meio dessa beirada não pôs o cursor nele, e o robô parou, sem
   escrever nada (certo). Agora, na 2ª vez, ele usa a tecla Tab, que passa ao campo seguinte e o traz à vista, e escreve só com o cursor
   conferido nele. **Regra:** campo cortado pelo teclado não se toca: vai-se a ele pelo Tab.

50. **O "4 comentários" de que só 1 era lido (25/12).** Embaixo de uma aula, a página dizia 4 comentários, e o robô guardava 1, sem reclamar:
   as respostas ficam fechadas no "1 resposta", que continua com esse nome depois de aberto (tocado de novo, fecha), e os seguintes, num
   "Ver mais" no fim da lista. Agora ele abre os dois e anota "X de Y". **Regra:** quando a página diz quantos há, a leitura confere a conta
   e anota os dois números; e o botão que não muda de nome é conferido pelo que apareceu embaixo dele, nunca pelo nome.

51. **O que a tela já mostra pronto (25/12).** Para contar os vídeos do Perfil sem produto, a primeira ideia foi abrir os 446, um a um,
   em pedaços de 10 min. Antes de escrever o código, abri quatro e olhei o print da grade: a capa do vídeo com produto tem uma sacolinha
   no canto, e a árvore da tela a traz como um desenho sem texto, junto do número do lugar de cada vídeo. A conta inteira sai numa rolada
   de uns 5 min. **Regra:** antes de um caminho longo, ver o print da tela de onde ele sai; o que é desenho, sem texto, só aparece na
   árvore crua (`ET.fromstring`), porque `elementos` deixa de fora o que não tem texto, descrição, id nem toque.

52. **O e-mail que chegou e não estava na caixa de entrada (25/12).** Às 16h33 e às 17h15, o robô esperou 2 min pelo código de um site no
   Gmail e disse só "o e-mail do código não chegou". O Gmail abre na aba Principal, e o e-mail pode ter ido para outra aba ou para o spam;
   ou a conta do Gmail pode ser outra. Agora, depois de 30 s, ele procura pela busca do próprio Gmail, em todas as abas, e, sem achar, diz
   quantas linhas leu, quantas são de depois do login, quantas falam de um código e se a conta é a do login, tudo em números. **Regra:**
   "não achei" sem dizer onde se procurou e o que havia lá não ensina nada; e a caixa de entrada não é a conta inteira.

53. **O meio do botão que estava embaixo de outra coisa (25/12).** Às 18h46, para fechar o menu de um site, o passo tocou no meio do
   "Close menu", que ocupa a tela inteira por trás dele. O meio caía em cima de um item do menu, e o site abriu a comunidade dos alunos.
   Os toques seguintes, pelo lugar, foram parar nela, e a volta inteira se perdeu. **Regra:** nó que cobre a tela toda não se toca no
   meio: toca-se na parte dele que ninguém cobre; e, melhor que fechar o menu, é não o abrir quando a página de trás já é a certa.

54. **A conta que parou no meio e pareceu inteira (25/12).** A leitura da grade do Perfil parava na 60ª tela, e eu disse ao Rafael que ele
   tinha 435 vídeos. Ele respondeu: "mas eu tenho mais de 1000 vídeos postados". Um limite de roladas, posto para a leitura diária não
   demorar, virou o tamanho do Perfil na minha conta. Agora ela desce até a tela parar de mudar, esperando a página seguinte carregar, e
   diz quando não chegou ao último. **Regra:** número só vale com a certeza de que a leitura chegou ao fim; com limite, ela diz "até
   aqui", e eu também.

55. **O código que o site diz que mandou, e não chega (25/12).** Às 19h58, o Gmail do Motorola tinha 5 e-mails e nenhum depois do login, e
   a busca não achou o campo dela na tela. Agora o robô procura também pelo pedido de busca do Android, toca uma vez no "receber
   novamente" do site e diz há quanto tempo chegou o e-mail mais novo e se o celular sincroniza sozinho. **Regra:** o que não chegou pede
   a 2ª tentativa pelo próprio site, e o registro diz se a caixa está parada ou só não recebeu aquele. Às 21h28, com a busca pelo Android, o
   código foi lido na 1ª vez e o login passou.

56. **O arrasto que virou toque longo (25/12).** Às 21h31, para rolar a lista de cursos de um site, o passo foi o `arrastar`, que segura
   o dedo na tela enquanto anda. Em cima de uma imagem, o Chrome entendeu um toque longo e abriu o menu dela (baixar, copiar,
   compartilhar); em cima de um texto, selecionou a página. Nada foi tocado no menu, e as 7 telas saíram iguais. **Regra:** em página de
   site, rolar é com o `rolar`, que é rápido; o `arrastar` fica para puxar uma barra ou um mapa, a partir de um ponto sem imagem, link
   nem texto. E a volta que tira várias fotos da mesma tela confere a 2ª antes de seguir.
57. **O nome estava ao lado, e a leitura pegou o cupom (25/12, 22h40).** O robô lia o nome do produto dos vídeos fixados na barra
   embaixo do vídeo; no app, a barra só tem o cupom e o "Ver Produtos (N)", e o nome fica no painel de cima, que não tem descrição, só
   o id. O teste passava, porque a tela de mentira foi escrita como eu imaginava, e não copiada do app. **Regra:** leitura nova de uma
   tela é escrita e testada com a árvore de verdade dela na mão (um caso), com o id, a descrição e a classe de cada nó; e o que ela
   lê é conferido com algo que já se sabe (aqui, os nomes nas vendas), com a tela guardada quando não bate.
58. **As 58 telas guardadas antes do celular (25/12, 23h).** A leitura de dois sites novos passou nos testes e, rodada nas telas de
   verdade guardadas nos casos, errou em três: na 1ª e na última aula, a faixa dos botões encolhe até o tamanho do único que sobra, e o
   "seguinte" virava o "de antes"; com a outra aba aberta, cada aula da lista contava como um link do texto; e uma aba da aula também.
   **Regra:** antes de levar uma leitura nova ao celular, rodá-la em todas as telas guardadas daquele site e conferir a tabela linha por
   linha; o teste escrito por mim só tem o que eu lembrei de pôr nele.
59. **A página que já abre descida (25/12, 23h51).** A aula com um PDF e sem vídeo abriu com o nome dela no alto da tela e o módulo
   escondido em cima, e o robô, que confere os dois, esperou 40 s e disse que a página não chegou. **Regra:** antes de dizer que uma
   página não chegou, ver se ela está na frente com o alto para cima e subir até o nome, só enquanto ele não aparece (puxar a página já
   no alto a recarrega).
60. **O Baixar que é só um texto, e a bolha que passa por cima (25/12, 23h40).** O cartão do anexo não tem botão na leitura da tela: o
   Baixar é um texto dentro de um cartão com o nome do arquivo e o tamanho, e o toque no meio dele vale. A bolha da conversa com o
   suporte fica sempre no mesmo lugar da tela e, conforme a rolagem, cai em cima dele. **Regra:** achar o cartão pelo nome do arquivo,
   nunca tocar com a bolha por cima e tentar de novo na tela seguinte.
61. **A ligação que cai no meio de uma leitura longa (25/12, 23h45).** A queda da leitura da tela na 1ª das seis listas encerrou o
   explorar inteiro. **Regra:** o que só lê ou abre uma página é feito de novo, do começo, 30 s depois, uma vez; a gravação, nunca.
62. **O módulo vazio que corta o caminho (26/12, 0h08).** Num site de curso, o botão da aula seguinte some na aula antes de um módulo
   "0/0", como se fosse a última: a lista parou na 25ª das 33. Quem mostrou foi a conta das aulas. **Regra:** a lista feita de andar só
   vale conferida com a conta do próprio site, e o que falta é aberto pela lista dele, com o toque na linha da aula, longe da caixinha
   que a marca como vista.
63. **O botão que ainda não chegou não é o fim da lista** (26/12, às 2h07 e às 2h12, os cursos 34 e 37). A volta até a 1ª aula parou no
    meio porque a tela era lida logo que o nome da aula mudava, e a faixa dos botões, que vem com o player, só chegava depois; e, nesse
    site, a aula sem vídeo nunca tem os botões. Quando a aba levou de volta a uma aula já lida, a leitura acabou ali. **Regra:** antes de
    dizer que o botão não existe, esperar por ele; a aula já lida acaba só aquele pedaço do caminho; e o que falta sai da lista do site,
    aula por aula, comparando os nomes lidos com os dela. A lista que não bate fica à parte, no pacote, para dizer qual aula falta.
64. **O que está por cima na tela não é do mesmo quadro** (26/12, a mesma leitura). Com os controles do player à vista, o tempo do vídeo
    ("00:00") cai em cima do quadro com o módulo e o nome da aula: ele virou o módulo, e o módulo, o nome, em 5 das 29 telas guardadas, e
    a lista do curso 32 foi aceita assim. **Regra:** os textos de um quadro são os de dentro dele na árvore, na margem dele, e não os que
    só caem no mesmo lugar da tela; e toda lista lida ganha uma olhada nos nomes, além da conta das aulas.
65. **A página que abriu ainda não é a página pronta** (26/12, às 2h19 e às 2h43, os cursos 28 e 30). O título de um módulo chega antes das
    aulas dele, e o alto da página de um produto, depois dos cartões do pé: lidas logo, uma parecia vazia, e a outra foi rolada para longe
    do botão que faltava. **Regra:** esperar pelo que se procura (a linha, o botão), e não só pelo título; se ele não vier, abrir a página
    de novo antes de desistir; e o caso guarda o alto dela.
66. **O botão muda de nome depois da 1ª vez** (26/12, às 3h24, o curso 34). "Assistir" vira "Continuar assistindo" num site, e "Acessar"
    vira "Retomar" no outro, porque a aula já foi aberta. **Regra:** ao mapear uma página, abri-la duas vezes e guardar os dois nomes.
67. **O mesmo site monta a mesma página de vários jeitos** (26/12, às 3h32 e às 3h37, os cursos 28 e 30). A página do produto pode ter o
    botão que abre as aulas, o aviso com um cartão só, ou a capa, os grupos e uma fila de cartões que anda para o lado, em que só os dois
    primeiros aparecem: a lista por eles sairia com 2 módulos de 8. **Regra:** contar quantos cartões cabem na tela não diz quantos há;
    com mais de um, a lista sai da escolha do módulo, que mostra todos, e o módulo vazio é contado e pulado.
68. **A aula que o site ainda não liberou é outra linha** (26/12, às 4h32, o curso 30). O produto solta um dia do plano por dia depois da
    compra, e a linha da aula presa tem a etiqueta "Disponível em 2 dias" por cima da miniatura, sem a duração nem o tipo embaixo do
    título. A leitura não a reconhecia: 3 módulos pareceram vazios, e, com a página descida num deles, o botão da escolha não foi achado.
    **Regra:** módulo vazio no fim de um curso pede uma olhada na foto antes de valer; a aula presa entra na lista com a hora em que abre,
    e a vez segue para as outras até lá.
69. **A leitura longa guarda o que já leu** (a mesma, 55 módulos). A falha no 28º jogou fora 20 minutos do celular, e nove cursos ficariam
    esperando por ela. **Regra:** tarefa de mais de uns 10 minutos anota cada pedaço pronto e segue de onde parou; e a lista que falhou
    espera a vez dela sem segurar os cursos seguintes.
70. **O recurso que entrou e o robô disse que não** (26/12, 15h11, Motorola). O Enviar mandou o recurso, mas o app mostrou só um aviso rápido
    e ficou na tela do texto, sem o "Apelo em Progresso". O robô pediu ao Rafael para recorrer à mão, e o print dele já dizia "Em andamento".
    **Regra:** depois de um toque que manda algo, a falta da tela esperada não é falha: antes de dizer que não foi, ler onde o resultado fica
    guardado (a lista, o Perfil, o pedido), e só então avisar. E o aviso que some em 3 segundos só a foto vê: o caso guarda as de logo
    depois do toque.
71. **A punição recusada volta para a lista com outra data** (26/12, 17h06, Motorola). No Status da Apelação, o recurso recusado diz
    "Recusado", e a Data de Punição passa a ser a da recusa (com o recurso "Em andamento" ou "Bem-sucedido", ela não muda). O robô, que
    conhecia a punição pela data, viu a de antes sumir e anunciou um recurso aceito. **Regra:** a chave de uma coisa do app nunca é só um
    texto que o app pode trocar: antes de dizer que ela sumiu, procurar a mesma pelo que não muda (o vídeo, a hora do post). E a boa notícia
    só sai com a prova dela na tela (o status, os pontos que caíram), nunca pela falta de alguma coisa.

72. **O Chrome se atualizou sozinho no meio de uma aula** (26/12, 17h31, Motorola). Passou da versão 158 para a 159 e fechou, com a aula
    aos 14 minutos. O robô a apagou e a gravou de novo do começo, e a página seguiu legível com a versão nova. O explorar que esperava essa
    aula acabar desistiu aos 28 minutos, porque ela tinha recomeçado. **Regra:** a queda perto de uma mudança de versão (o registro anota as
    duas) não é defeito do site nem do código: a aula volta inteira, e nada é mudado por causa dela. E antes de mandar o explorar esperar
    uma aula, ver no diagnóstico quando ela começou mesmo.
73. **O app trocou o jeito de escrever a hora, e ninguém percebeu** (26/12, Notificações da Shopee, Motorola). A hora de ontem passou de
    "Ontem 21:40" para "Ontem, 21:40", e a data ganhou o ano. O robô não entendia a de ontem: a linha onde ele parou na véspera não era
    achada de manhã, e as curtidas do dia anterior ficavam sem hora. Nada caía nem ia para o registro de erros. **Regra:** a hora, a data
    e o número que vêm da tela são lidos sem a pontuação, e, quando uma tela é aberta para outra coisa, os leitores dela rodam na árvore
    de verdade guardada no caso (a lição 57): foi assim que esta apareceu.
74. **A lista tem fim, e a aba guarda o lugar** (26/12, 21h36, Notificações da Shopee, Motorola). Eu contava com meses de avisos, e a lista
    acaba nos 30 dias. E, quando se sai para o Eu e se volta, ela continua onde foi deixada; só o toque no filtro ("Lives, Vídeos e
    Prêmios") a leva de volta ao alto, e é por ele que o robô entra. **Regra:** antes de prometer um dado antigo do app, ver até onde a
    lista vai; e toda leitura de lista começa por um toque que a leva ao começo, nunca por onde a tela parou.
75. **O meio da caixa não é o meio do link** (27/12, 3h27, aula 124 do curso 26, Motorola). O link do fim da frase quebrou em duas linhas,
    "(CLIQUE" em cima e "AQUI)" embaixo. A caixa dele na leitura da tela cobre as duas linhas inteiras, e o meio dela cai na frase: o dedo
    segurado selecionou uma palavra, abriu o Copiar | Selecionar tudo, e dois links da aula ficaram sem o endereço. O registro só dizia
    "o menu do link não abriu". **Regra:** o que tem mais de uma linha é tocado no começo da última linha ou no fim da primeira
    (`cursos_robo.pontos_do_link`). E o nome "clique aqui" não diz qual é o link: sai pelo endereço, nunca pelo nome já lido.
76. **O app volta onde parou, e a janela tem dois voltares** (27/12, 4h10 a 4h35, Editar Perfil da Shopee, Motorola). A 1ª olhada acabou
    com o app aberto no Perfil, e a seguinte, que começava pelo Eu, parou no 1º passo, porque o abrir só traz o app para a frente. E, com o
    teclado aberto, o 1º voltar fecha só ele: a janela do nome continuou por cima, o toque seguinte a fechou, e o voltar de depois saiu da
    página. **Regra:** o explorar que sai do começo do app acaba com o `fechar`; e, na janela com o teclado, são dois voltares, com o caso
    guardado logo depois para conferir em que tela se está.
77. **O botão que confirma pode não ter nome nenhum** (27/12, 6h25, a foto do perfil na Shopee, Motorola). Depois do toque na foto, o app
    a mostra inteira num fundo preto, com um ✓ no canto de cima à direita: sem texto nem descrição, só o id (`done_button`). O robô, que
    só confirma num botão conhecido, parou sem tocar em nada e guardou a tela. **Regra:** a tela que ninguém viu ainda é para parar com
    o caso, nunca para tentar; na volta, o botão sem nome entra pelo id, conferido com a árvore de verdade.
78. **O título da tela não é o botão, e o arquivo é do app até a foto subir** (27/12, 13h04, a foto do perfil na Shopee, Motorola). A tela do
    corte se chama "Cortar", e o robô, que procurava essa palavra num botão, tocou no título oito vezes; o ✓ certo ficava no canto, sem
    nome (`action`). Quatro minutos depois, o ✓ tocado à mão também não saiu do lugar: o registro do app dizia que o arquivo não existia
    mais, porque o robô o tira da galeria quando desiste. **Regra:** o título (`title_text`) nunca é procurado como botão; o que o app
    ainda vai ler fica no celular até a tela mostrar o resultado e mais uns segundos; e, quando um toque certo não faz nada, o registro
    do app no caso diz o porquê antes de se tentar de novo.
79. **A lista do site também erra: a aula de 1 segundo tinha 2 horas.** Em 27/12/2026, a lista da plataforma nova dizia "1 segundo"
    para uma aula ao vivo de 2 h e 2 min, e a página abriu sem o relógio do vídeo, que só apareceu com ele em tela cheia. A gravação
    parou aos 10 min, dada como inteira, e só quem abriu a 1ª foto ("0:00 / 2:02:20") viu. **Regra:** o número que vem da lista é
    conferido com o que a tela mostra, lido de novo quando ela demora; o que o próprio vídeo já passou deixa de valer, e a gravação
    segue até o fim dele; e, de cada aula, a 1ª foto diz se ela começou do zero e quanto ela tem.
80. **A sessão vencida pode cair numa porta que ninguém viu** (27/12, 16h32, o site do curso guardado 2, Chrome 159, Motorola). A aula que
    abria direto passou a levar a uma página "Acessar área de membros", sem campo nenhum, só com o botão "Fazer login com" e o nome da
    própria plataforma; o e-mail e a senha vêm depois dele. O robô esperou a aula quatro vezes e parou. **Regra:** a página sem campos e
    com um botão de login é uma etapa do login, e não uma página que não chegou; e o botão só é tocado quando o nome dele é o do site da
    barra de endereço, nunca o do Google ou da Apple.
81. **O vídeo que diz "tocando" e não anda** (27/12, 17h32 e 19h44, a 1ª videoaula do site do curso guardado 2, Chrome 159, Motorola). A
    aula de 1 h 50 foi gravada duas vezes por quase 2 h, e as duas foram embora: a sessão de mídia dizia "tocando, em 0 s", com a
    velocidade 0, e a tela mostrava o 1º quadro parado. O site só disse de onde retomava o vídeo (23 min) com o gravador já ligado; a volta
    ao começo religou o gravador no meio, o player travou, e a página travada seguiu aberta para a vez seguinte. Quatro testes no celular
    acharam isso: a mesma página, sem o gravador, continuava presa; aberta de novo, tocou, foi ao começo e andou. **Regra:** "tocando" só
    vale com a velocidade da sessão acima de 0; o começo do vídeo é acertado antes de o gravador ligar, com o celular mudo e o vídeo
    andando; e a página de um vídeo que não anda é aberta de novo, nunca reaproveitada. Para ver uma gravação longa sem parar nada, o
    `cursos_robo.yml` com `espiar`: 46 MB em 30 min já diziam que a imagem não mudava.
82. **Depois de um ✓ pode vir outra tela com outro ✓** (27/12, 22h22, a foto do perfil na Shopee, app 3.88, Motorola). Passado o corte, o
    app abriu um editor com filtros, que nenhum teste tinha: o ✓ dele também não tem nome, só o id (`save_button`), ao lado de um desfazer
    e de um refazer, e o robô parou certo. Foram três idas ao celular, uma por tela, cada uma entre duas aulas. **Regra:** num caminho novo,
    contar com mais telas do que se vê: o robô segue pelos ids já vistos, para na que não conhece com o caso, e o teste ganha a tela com a
    árvore de verdade; o filtro que já vem escolhido (o Original) fica como está.

83. **A escolha da conta já aberta (28/12, 5h48).** Os produtos de uma plataforma podem ser de áreas de membros diferentes, cada uma com a
    própria porta: a sessão feita numa não vale na outra, e a página da aula vem preta, só com as abas. O botão da porta leva então a "Escolha
    uma conta", com a conta que já entrou e o "Usar outra conta", sem campo nenhum, e o robô parou ali. **Regra:** a conta com o e-mail do
    acesso guardado é tocada, e ela entra sem a senha; sem ela, "Usar outra conta". O Google tem uma tela com o mesmo nome: a barra de
    endereço diz de quem ela é, e num login de fora o robô não toca em nada.
84. **O curso que mudou depois de lido, e o produto que pede o login a cada abertura (28/12, 6h20).** A lista de um curso guardada em 25/12
    tinha 33 aulas; três dias depois, o site dizia 30, em outros módulos, e o endereço da 1ª aula abria uma página preta, só com as abas.
    Parecia problema do login, e o robô ainda somava outro: depois de entrar, ele escrevia o endereço de novo, e esse produto pede o login a
    cada endereço escrito, sem fim. **Regra:** depois do login, o próprio site volta à página pedida, e o robô segue dela; o endereço só vai
    de novo quando o site parou em outra. A página só com as abas é uma aula que saiu do curso: a aba Aulas diz quantas ele tem agora, e a
    lista é lida de novo. No fim de um curso, a lista é conferida outra vez, porque ele pode ter ganhado aula nova no meio.
85. **O player que não mostra nada à leitura da tela (28/12, 9h50 a 11h08, o site do curso guardado 3, Chrome 159, Motorola).** Quatro idas
    ao celular para entender um quadro fechado. (1) As teclas só chegam ao player com ele em foco: a página abre o vídeo tocando mudo, já com
    a sessão de mídia, ninguém toca nele, e o foco fica no Próximo da página; um toque num lugar do player sem botão (10% da largura, meio da
    altura) dá o foco e liga o som. (2) Com o foco, a tecla f abre a tela cheia, e a seta para a esquerda volta 10 s; o 0, o Home e a tecla de
    mídia de voltar não fazem nada. (3) A barra do tempo não está na árvore, mas fica sempre a 64 px da esquerda e a 152 px do pé do player, na
    página e em tela cheia, e o toque nessa ponta leva ao 0:00 mesmo com os botões escondidos. (4) O site começa o vídeo do zero e só depois o
    leva ao ponto em que a aula tinha parado. **Regra:** o que prova a aula inteira é o tempo gravado, igual ao do site, e não só a primeira
    e a última posição; e num player fechado, testar cada tecla lendo a posição pela sessão de mídia antes e depois, com o player em foco.
86. **A aula que saía mais curta tocava em 1,5x (28/12, 12h, o mesmo player).** A aula 6 do curso 38 saiu com 15 min 38 s de 22 min 56 s, e
    a primeira explicação (um pedaço pulado) estava errada: 307 palavras em 66 s de fala na aula 1 são uma vez e meia o ritmo de quem fala. O
    menu da engrenagem, a 169 px da direita e a 74 px do pé do player, mostrou "Velocidade 1.50x"; em tela cheia ele aparece inteiro, e a
    lista dela tem "1.0x - Normal". Tocada, o menu se fecha sozinho, mas a aula seguinte volta a 1.50x. Nada disso está na leitura da tela: o
    robô lê a foto. **Regra:** gravação mais curta que a aula pede primeiro a conta (gravado × 1,25, 1,5 e 2) e as palavras por segundo da
    fala; e a sessão de mídia do Chrome diz a velocidade, que a gravação confere a cada olhada.
87. **A página que parou no meio e passou por lida inteira (28/12, 12h49, um guia embaixo de uma aula).** Eram 41 cartões, e a leitura
    parou no 2º: a rolagem pelo meio da tela não mudou nada em duas leituras seguidas, e tela parada valia como fim da página, sem nada no
    registro. Só a lista do próprio guia, com os 41 nomes no alto, mostrou a falta. **Regra:** a página só acaba depois de o dedo tentar de
    novo noutro lugar (pela beirada, fora das caixas que rolam por dentro, e por meia tela, que não pula nada), o registro diz quando ela
    tinha parado, e quem lê confere o fim do texto com o que o começo dela promete (quantos itens, quantas etapas).
88. **O "igual" que só tinha olhado o nome e os minutos (31/12, 16h00, a pergunta do Rafael: "Elas são realmente iguais?").** A lista de
    uma plataforma mostra a duração da aula em minutos cheios, e uma das páginas dela nem mostra: 841 aulas foram dadas como repetidas
    assim, e 8 já tinham mais de um minuto de diferença. A página do vídeo mostra os segundos com ele parado, sem tocar em nada.
    **Regra:** dizer que duas coisas são a mesma pede uma prova que só a mesma passa (os segundos do player, o arquivo, a imagem). O que a
    lista arredonda serve para escolher o que abrir, e a resposta diz como foi conferido.
89. **O curso comprado que não estava na lista (31/12, 18h05).** No primeiro site, os cursos tinham vindo da tela Turmas: sete. O pé da
    página inicial tem um carrossel com os 13 cartões dele, e dois eram cursos que ninguém tinha aberto. O carrossel gira sozinho: o mesmo
    número de toques no Próximo parou em cartões diferentes, e o toque no lugar do cartão visto um minuto antes abriu outro. Na lista de
    compras do outro site foi igual: as capas chegaram em outra ordem, a página parou em outra altura, e o toque caiu no cartão de cima.
    **Regra:** procurar os cursos em todos os lugares do site (a página inicial, Turmas, as compras), até o primeiro cartão voltar, e contar
    quantos são pelo nome de cada um; o cartão só é tocado pelo lugar lido na tela logo antes, pelo nome ou pela busca, e nunca por um
    lugar decorado de outra vez.
90. **O começo sem fala que ninguém provou (31/12, a pergunta do Rafael sobre o som da aula inteira).** Uma aula ao vivo, já vista, tinha a
    primeira fala só no minuto 12: a anotação dizia "espera da live", e a gravação já não existia para conferir. **Regra:** todo pedaço de 1
    minuto ou mais sem fala é explicado com o que se vê e se ouve nele (a espera, uma música, o professor esperando um site abrir) antes de
    a gravação ser apagada, e a gravação mede o som do primeiro ao último segundo.
91. **O campo embaixo da faixa do teclado (31/12, 18h59).** Na página de login do 2º site, que não sobe com o teclado, o meio do campo da senha
    fica em cima do Traduzir da faixa do teclado, bem no meio da tela. O toque foi ao teclado, abriu o aviso do tradutor (Cancelar e OK), e o
    login parou com a página tampada. **Lição:** com o teclado aberto, a leitura da tela traz também as teclas (o pacote do teclado): o que fica
    abaixo da 1ª delas não é tocado. O robô vai ao campo pelo Tab ou fecha o teclado antes, e o aviso que o teclado abrir sai pela tecla voltar,
    nunca pelo OK, que manda ao tradutor o que foi digitado.
92. **O nome que se repete na lista (31/12, 18h55 e 19h07).** Quatro módulos de um curso começam por uma aula "Bem Vinda", e o robô tocava na
    1ª linha com esse nome à vista, a do módulo aberto: a página que abria não era a da aula pedida, e três dessas seguidas paravam a
    conferência inteira. **Regra:** o que é achado pelo nome numa lista com grupos leva também o grupo (o botão logo acima da linha), e o nome
    só basta quando ele aparece uma vez na lista toda.
93. **O mesmo site com dois visuais (31/12, das 19h59 às 20h22).** Um curso do 2º site abriu na aula certa, e a leitura disse "a página da aula
    não chegou": ele usa o visual antigo, sem os ids da página de hoje. O que muda: o módulo e o nome ficam embaixo do "Início"; as abas e os
    módulos são só textos; as setas das aulas vizinhas não existem na leitura da tela (o toque vai pelo lugar, medido a partir do vídeo); e o
    vídeo fica preso no alto, por cima da lista que desce, então só se toca no que está embaixo dele. Com o vídeo tocando, os botões do player
    aparecem na leitura uns 150 px fora do lugar: pausar antes de tocar em qualquer um. **Regra:** antes de pôr um curso novo na fila, ler a
    lista dele pelo explorar uma vez: a página pode ser outra, mesmo num site já conhecido.
94. **A página conhecida só no alto (31/12, das 21h16 às 21h50).** O leitor do visual antigo foi escrito com as fotos do alto da página, e a
    lista de 114 aulas saiu recusada: com a página descida, o vídeo saía da leitura da tela, e era por ele que o robô sabia em que site
    estava. Vieram juntos mais três enganos: o nome curto do módulo fica na linha do "Início", e não na de baixo (a aula ficava com o próprio
    nome como o módulo); a aula que não é vídeo vem sem a miniatura, sem as setas, com outra aba aberta e com o anexo sem botão; e, tocada uma
    linha da lista, o vídeo troca, mas a página fica onde estava, com o nome da aula nova lá em cima. **Regra:** antes de escrever o leitor de
    uma página, fotografar o alto, o meio e o pé dela, e uma página de cada tipo (curta, comprida, com vídeo e sem). O que identifica a página
    tem de estar na tela em qualquer altura dela (aqui, a faixa presa no alto, com o menu e a porcentagem do curso). E a leitura que falha no
    meio nunca vale como inteira: ela diz o que faltou.
95. **O vídeo que toca uma vez só (31/12, das 20h12 às 23h33).** Três gravações de um tutorial do TikTok saíram mudas, com a tela parada no fim:
    a página toca o vídeo sozinha, uma vez, mudo até o toque no aviso de som, e para, com um botão de repetir que é só desenho. O registro do
    Chrome, guardado no caso, mostrou a hora em que o som parou: antes de o gravador ligar. **Regra:** o que começa sozinho é aberto só com o
    gravador já ligado (o endereço escrito antes, o Enter depois), e, na gravação que sai muda, a hora do som no registro do aplicativo vem
    antes de qualquer outro palpite.
96. **O endereço do anexo leva uma chave de acesso (01/01/2027, 0h32, curso 9).** No 1º site, o PDF da aula abre por um endereço com
    `access_token` e `api_key`, que dizem de quem é a conta, e ele ia inteiro para o texto da aula no pacote. **Regra:** o Chrome abre o
    endereço inteiro, mas os arquivos e a marca do link ficam sem a chave (`sem_a_chave_de_acesso`). Como ela muda a cada entrada, sem
    isso o mesmo anexo também seria lido de novo.
97. **O som inteiro com um minuto sem texto (01/01/2027, 1h18, curso 9).** Uma aula de 3 min 46 s saiu com o som inteiro e com a fala
    escrita só até 1:22 e de 2:22 em diante: o reconhecimento de voz pulou duas janelas de 30 s seguidas, com a professora falando. A
    legenda que ela pôs no próprio vídeo mostrou a falta. **Regra:** o vão de 20 s ou mais é ouvido de novo, sozinho
    (`videos.fala_em_trechos`); ao ler uma aula, o vão que sobra é conferido nas telas antes do check.
98. **O caminho longo entre duas aulas vizinhas (01/01/2027, 2h29).** Na conferência das repetidas, a aula que vem depois de um documento
    era procurada na lista inteira do player, de 354 aulas, uns 5 minutos por vez, com ela a um toque de distância. Os horários das
    gravações mostraram que o Próximo conteúdo passa também de um módulo ao seguinte, no mesmo tempo. **Regra:** antes de rolar uma lista,
    ver se a aula está a poucos passos de outra já conhecida, a da tela ou a de endereço guardado (`AULAS_PELO_PROXIMO`); e medir o ritmo
    de uma volta longa nos primeiros minutos, pelos números guardados, e não pela estimativa.
99. **O módulo vazio conta no site, e a lista guardada não o tem (01/01/2027, 4h).** As 5 aulas do último módulo de um curso da plataforma
    nova não abriam pela lista do player: o robô contava a ordem dos módulos pelas aulas guardadas, e um módulo "em breve", sem nenhuma
    aula, empurrava o número do último. Ele abria o módulo vazio, não achava a aula e desistia, depois de uns 5 minutos de rolagem. Nem a
    gravação as abriria. **Regra:** achar a coisa na tela pelo nome dela, e usar a ordem só para separar duas de mesmo nome
    (`_a_ordem_no_site`); o teste com uma lista de mentira leva também o item vazio no meio.
100. **Um balão que aparece às vezes pode cobrir o botão certo (01/01/2027, 4h16).** Na outra plataforma dos cursos, a IA do site põe, em umas 4 das
    280 aulas abertas naquela madrugada, um balão por cima do Próximo conteúdo, logo acima da bolha da conversa. O robô tocou no meio do botão, o
    toque caiu no balão, e a janela da IA cobriu a página: aquela aula não abriu, nem a seguinte, com a janela na tela. **O jeito:** antes do toque,
    olhar se algum botão que vem depois na árvore cobre o ponto e, se cobre, tocar no mesmo botão ao lado dele. A janela que ainda assim abrir sai
    pelo Fechar, sem tocar nem escrever nada nela, no começo de cada aula e em toda espera.
101. **O vídeo em pé não deixa lugar para o dedo (01/01/2027, 4h39).** O arrasto que começa em cima do player é do player, e a página não anda; por
    isso o dedo começa fora dele. Com o vídeo em pé, que ocupa 1924 dos 2127 px da página, e a página uns 100 px abaixo do alto, sobravam 80 px em
    cima e 120 embaixo: as folgas de sempre (40 px do vídeo, 60 px da borda) recusavam os dois, o arrasto ia por cima do vídeo, e a subida parava.
    **Regra:** uma folga é preferência, não condição: sem lugar com ela, usar a menor que ainda serve, e o arrasto curto que abre lugar para o
    seguinte vale mais que o comprido que não anda.
102. **Vídeo sem voz não é gravação que falhou.** Em 1/01/2027, um tutorial do TikTok saiu a -67 LUFS, sem nenhuma palavra, e a vez o
    recusou como mudo duas vezes, parando nele a cada uma. A página tocava só uma música bem baixa, sem a voz de quem aparecia falando. A
    prova foi feita fora do celular: uma fala gravada, baixada ao mesmo volume, foi ouvida inteira pelo reconhecimento, e até a -69.
    Antes de culpar o volume do celular ou o gravador, abaixar uma fala conhecida ao mesmo nível e ver se ela é ouvida. O vídeo
    recomendado com o som da página ligado e sem voz fica guardado e é lido pelas legendas da tela (`cursos_robo.sem_voz_na_pagina`).
103. **O zero pode não ser um número (01/01/2027, 8h02).** Na Saúde do Vídeo, com a conta sem ponto nenhum no trimestre novo, a Shopee troca o
    número por um traço, com uma frase embaixo que diz que ele apareceria ali. O robô esperava um número, não o achava e dava a página por
    pela metade. **Regra:** o campo que um dia zera, some ou troca de texto sozinho (os pontos no 1º dia do trimestre, um contador vazio, uma
    lista sem nada) precisa da tela desse dia na leitura. Antes de a data chegar, perguntar o que a tela mostra quando não há nada a mostrar,
    e, sem saber, deixar o caso com a tela guardado, como o que trouxe esta (`pontos_de_penalidade`, `SEM_PONTOS`).
104. **A ligação que acaba não para o que está rodando no servidor (01/01/2027, 9h25).** O explorar passou dos 45 min da ligação do GitHub, e o log
    acabou em erro, sem dizer nada das listas de dois cursos. Elas tinham sido lidas e guardadas: o programa seguiu sozinho até o último passo, com
    o celular ocupado, e a leitura seguinte repetiu as duas. **Regra:** antes de repetir um passo comprido que acabou por tempo, ver no mapa a hora
    em que cada coisa foi guardada (`lista_em`), e se o celular ainda está com ele. Desde então, a ligação espera 90 min, e cada passo aparece no
    log na hora em que acaba.

105. **O que se mexe sozinho engana quem espera a tela parar (01/01/2027, 12h35).** Num documento do Google com guias, uma dica com um
    desenho animado fica por cima da página. O robô lê esse documento pela foto e só para quando a foto sai igual à anterior: com a dica se
    mexendo, ela nunca saía, e a leitura foi às 200 telas do limite, 17 minutos parada na 2ª página. **Regra:** esperar a tela parar só serve
    com um limite curto, e o que dá para ler por fora do celular se lê por fora: do documento do Google, o robô guarda as 3 primeiras telas,
    e o Claude lê o documento inteiro, com todas as guias, pelo endereço.
106. **O link quebrado não dá erro: o Chrome abre a Nova guia (01/01/2027, 13h50).** Na página de duas aulas havia um link escrito errado, sem site
    nenhum no endereço. O Chrome não mostrou página de erro: ficou na Nova guia, e o robô leu seis telas de atalhos e notícias como se fossem
    a página do link. **Regra:** o endereço é conferido antes de abrir, e o que não leva a um site fica só anotado. A Nova guia na frente
    depois de abrir um link quer dizer que ele não levou a lugar nenhum, e nada dela é lido nem guardado (`nova_guia_na_frente`).

107. **A mesma aula não prende o celular (01/01/2027, 16h08).** Na lista, a folha do dia do curso 30 tem o rótulo de documento, e a página dela
    mostra uma imagem do professor no lugar do leitor de PDF. O robô esperou o leitor, desistiu duas vezes, parou e começou de novo pela
    mesma aula, por uma hora, com 27 esperando depois dela. **Regra:** o rótulo da lista diz o tipo do arquivo, e não como a página o mostra:
    sem o leitor, a imagem larga da página é o documento, guardada com a foto de cada tela (`imagem_no_lugar_do_pdf`). E a aula que não abre
    duas vezes seguidas fica para a vez seguinte, com as outras andando (`AULAS_DEIXADAS`): só duas aulas diferentes sem abrir, uma depois
    da outra, param a vez, porque aí é o site.

108. **O link da aula abre com as contas do Rafael já entradas (01/01/2027, 15h20).** O texto de uma aula levava ao site do afiliado da Shopee, e o
    robô o abriu como qualquer página: no Chrome do Motorola ele já abre na conta do Rafael, com o que é só dele à vista. As cópias foram
    apagadas no mesmo dia. **Regra:** "só para ver" não vale para uma página da conta dele. O link que leva a uma delas fica só anotado
    (`NUNCA_ABERTOS`), e a barra de endereço é conferida depois de abrir, porque o link curto só diz aonde vai depois de chegar.

109. **O botão que quase não se vê (02/01/2027, 1h31).** Num site de curso, as respostas de cada comentário ficam atrás de um "1 comentário"
    escrito quase na cor do fundo: na foto ele mal aparece, e a leitura trouxe 9 dos 17 que a página dizia ter. Quem o achou foi o olho do
    robô para o rótulo fora da lista da plataforma. **Regra:** a conta que o site mostra é comparada com o que foi lido, e a diferença diz
    que há algo escondido, antes de a aula ganhar o check. O botão que abre e fecha é tocado uma vez, pelo id dele, com a tela de depois
    provando que abriu, e o do pé da página espera a rolagem, porque ali não dá para ver.
110. **A página que some da leitura e continua na foto (02/01/2027, 8h56).** No mesmo site, com as respostas abertas, os comentários passaram de duas
    telas, e dali em diante a leitura veio vazia, com a foto certa: 10 comentários à vista, 6 lidos. A caixa de fora da página tem a altura de uma
    tela, e os comentários passam dela: quando a rolagem tira a caixa da tela, o Android dá como invisível tudo o que está dentro. O texto das aulas,
    que acaba antes disso, veio inteiro. **Regra:** página vazia na leitura depois de uma rolagem, com a foto cheia, não é o fim da página: o resto se
    lê nas fotos. E a lista só carrega 10 comentários no celular: os outros, só com o site no modo computador, que se testa com a gravação parada,
    porque ele pode valer para o site inteiro.

## O que deu certo e vale repetir

7. **O toque pelo texto exato aguenta o botão que mudou de lugar.** Os toques pelo rótulo seguiram funcionando quando
   o app mudou o desenho das telas. **Regra:** rótulo exato primeiro; ponto fixo da tela só quando não há texto, e
   com a tela conferida antes e depois do toque (o caso guarda as duas).
8. **Só gerar com o custo conferido na tela.** No Flow, o Gerar só é tocado com "0 créditos de IA" ou o modelo e o
   saldo conferidos na tela. **Regra:** todo botão que gasta (crédito, dinheiro) só com o valor lido na tela logo
   antes, e o print vai ao caso.

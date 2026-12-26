# Robô da Shopee Vídeo no celular guardado (roteiro)

Desde 22/10/2026 há dois robôs, cada um com o seu botão de pausar: o **modo
assistente** (`assistente_shopee_video.py`: prepara a postagem e o Rafael posta pelo
celular) e o **robô automático** (`robo_shopee_video.py`: prepara rascunhos sozinho no
celular guardado e posta os que o Rafael aprova no bot). Este roteiro diz o que já se
sabe do app, o que falta mapear e como o robô trabalha. As decisões ficam no
`DECISOES.md`, área Shopee Vídeo.

## Robô automático (22/10/2026)

- **Rodada:** o bot_mestre chama `robo_shopee_video.py --rodada` a cada 15 min, num
  processo à parte. Cada rodada faz no máximo uma coisa: treino (1ª rodada de segunda),
  apagar um recusado, postar um aprovado cuja hora chegou ou preparar um rascunho (plano
  do dia: Rascunhos por Dia 📦 sorteado e espalhado pelo Horário do Robô 🕗). Pausado,
  fora do horário, com o celular desconectado ou com a tela dele aberta, não toca em nada.
  O explorar e o robô pegam a mesma trava (`celular_robo.trava()`): nunca os dois juntos.
- **Celular desconectado:** antes de cada rodada, `celular_robo.reconectar_sozinho()` tenta
  a porta guardada e, se não der, procura a porta nova da Depuração por Wi-Fi (portas
  32768 a 60999 do IP do celular na rede privada) e conecta. Sem conseguir (depuração
  desligada, celular fora do Tailscale), a Postagem pausa sozinha e o assistente assume;
  Retomar Postagem ▶️ procura de novo antes de retomar.
- **Pareamento vencido (31/10/2026):** sem a opção **Desativar o tempo limite da
  autorização adb** (Opções do desenvolvedor), o Android corta o pareamento 7 dias depois
  de feito: a porta abre, e o adb responde "failed to connect to ENDEREÇO" (sem motivo) ou
  "failed to authenticate". Só parear de novo resolve. A opção fica **sempre ligada**
  (pedido do Rafael); o robô a lê de hora em hora (`settings get global
  adb_allowed_connection_time`: 0 é ligada) e o `alertas.py` avisa se ela desligar.
- **Conta suspensa pela Shopee (mapeado no Motorola em 23/10/2026):** com a conta de
  Shopee Vídeo suspensa, tocar em **Postar vídeo** não abre nada (a tela fica no Perfil).
  O aviso fica em **Notificações** (aba de baixo, `title` "Notificações") → filtro
  **"Lives, Vídeos e ..."** (na fileira de filtros, ~540,947): um texto "Sua conta foi
  banida temporariamente até DD-MM-AAAA HH:MM:SS ... Você não poderá publicar ... em
  Shopee Vídeo durante o período de suspensão". O robô (`ler_suspensao`) só toca na aba
  e no filtro e rola a lista 2 vezes; não abre a notificação. Ele olha quando a
  Biblioteca não aparece depois do Postar vídeo (`abrir_galeria`) e antes de postar um
  aprovado. Até o fim (chave `robo_suspenso_ate` de `shopee_video`, mais 15 min), nada
  toca no celular, e o assistente espera junto.
- **Saúde do Vídeo (mapeada no Motorola em 24/10/2026, com o vídeo do Rafael):** Perfil em
  Shopee Vídeo → **Centro do criador** (`ReactActivity_`, a tela "Live e Vídeo", aba Vídeo) →
  o quadro **Saúde do Vídeo** (o nome não aceita toque; o robô toca no "Melhoria Necessária"
  da mesma linha, ~805,1357). Abre uma página web (`WebPageActivity_`): "Banido
  Temporariamente" com "Seu acesso para postar vídeos foi banido até DD/MM/AAAA HH:MM:SS",
  "Ponto de Penalidade" e o número (escala de 0 a 15), Diretrizes da Comunidade (Aprender) e
  **Vídeos de Violação** (últimos 30 dias): cada punição em três textos, o tipo ("Produto
  Irrelevante", "Contrafeito", "Violação de Propriedade Intelectual"), "Data de Punição:
  DD/MM/AAAA HH:MM:SS" e "Status da Apelação: Não Recorrido" (ou "Bem-sucedido"...). Tocar no
  tipo abre a tela **Removido** (`ReactActivity_`): o título (com ".." no lugar dos emojis),
  "Postado em: HH:MM:SS AAAA-MM-DD.", a explicação da Shopee e **Apelar aqui.** (abre o
  **Recurso**: no alto, o link "Diretrizes da Comunidade da Shopee Vídeo" (nunca tocado);
  "Razão para apelar *", o contador 0/200, o campo ("Deixe-nos saber seu motivo...") e
  **Enviar**, que sobe acima do teclado; depois do Enviar, a tela **Apelo em Progresso** (em
  26/12, o app ficou na tela do texto, com o recurso já mandado: quem confirma é a lista), e
  um voltar leva à lista, com o status "Em andamento". Vídeo do Rafael de 30/11/2026: desde
  então o robô recorre sozinho por ali, `tentar_o_recurso`). A punição com o recurso
  recusado abre a **Apelação inválida** (o título, "Postado em: AAAA-MM-DD HH:MM:SS", o "Link
  do vídeo original >>", que abre a página Status do Vídeo, sem o Excluir, e os produtos com
  "Status da Apelação: Inválido"). O voltar da Removido volta para a lista no mesmo ponto da rolagem.
- **Apagar o vídeo removido (vídeo do Rafael de 30/11/2026, P183 2):** Perfil em Shopee
  Vídeo → aba Vídeos: o vídeo removido pela Shopee fica na grade com "Removido por violar as
  diretrizes da comunidade" no lugar da capa (o antigo fica lá embaixo: rolar com calma).
  Aberto, mostra a faixa "Removido por violar as diretrizes da comunidade" no alto, "Este
  vídeo foi removido por violar as Diretrizes da Comunidade.", a legenda cortada embaixo
  ("... Veja mais") e, na coluna da direita, **Excluir** (a lixeira), que abre "Excluir
  vídeo?" com Cancelar e **Confirmar**. O robô só toca em Excluir e Confirmar, conferido
  pela legenda (`apagar_os_recusados`). Falta ver: o que a tela mostra logo depois do
  Confirmar (no vídeo, o Rafael tocou em Cancelar). Falta ver:
  se a punição antiga (05/10) ainda tem o Apelar aqui (o celular desconectou no meio).
  Recurso aceito (Rafael, 24/10/2026): a punição some da lista (ou fica "Bem-sucedido"),
  os pontos baixam e, abaixo de 6, o bloqueio some da Saúde antes do prazo; o aviso
  "banida até" continua nas Notificações, por isso o robô confere sempre na Saúde.
  O Centro do criador e a Saúde carregam pela rede: o robô relê a tela por até 24 s.
  **Desde 04/11/2026 (vídeo do Rafael, no celular dele):** o Centro do criador abre como
  **Creator Center**, sem o quadro Saúde do Vídeo. No alto, debaixo do nome, ficam "Ao vivo:
  Exce… >" e "Vídeo: Pro… >" (a situação de cada um). O **"Vídeo: …"** abre a **Account
  Health**, com as abas **Live** e **Vídeo** (abre na Vídeo). A aba Vídeo tem o mesmo de antes:
  o "Banido Temporariamente", "Status da Saúde do Vídeo" com o "Ponto de Penalidade" e o
  número, as Diretrizes e os **Vídeos de Violação**. A aba Live tem os pontos das lives
  ("Status de Saúde da Live", "Lives com Violação"), que não contam. A página mostra os
  títulos antes do número e da lista: o robô espera o número, e sem ele não conclui nada
  da página (nem a suspensão acabada, nem a punição tirada, nem os pontos), e para com o
  caso guardado. O robô aceita as duas telas (o app do Motorola pode atualizar depois).
  Se a Saúde não abre antes de postar, o teste é o Postar vídeo: abrindo a Biblioteca,
  a conta não está bloqueada e o aviso antigo não vale (em 23/10 a Saúde não abriu uma
  vez, e o aviso antigo sozinho teria pausado o robô até 26/10).
- **Mapa:** os caminhos ficam nas listas `CAMINHO_PERFIL`, `CAMINHO_POSTAR` e
  `CAMINHO_PRODUTO` do `robo_shopee_video.py` (o que tocar, a espera e o que tem de
  aparecer depois). O treino confere cada passo contra elas; quando a Shopee mudar uma
  tela, remapear com o explorar e mudar ali.
- **Comentários dos vídeos (mapeado no Motorola em 24/10/2026, com o vídeo do Rafael):**
  Notificações → filtro **Lives, Vídeos e …**: cada linha é um quadro com um texto (o aviso;
  o de comentário traz o nome da pessoa, "comentou no seu vídeo:" e o comentário entre
  aspas) e a hora embaixo. Tocar no texto abre o vídeo (`HomeActivity_`) e, às vezes, uns
  8 s depois, o painel de comentários por cima; outras vezes só o vídeo (na 2ª vez que a
  mesma notificação foi aberta), e o robô toca no balão da coluna da direita. O
  **painel de comentários** (`ReactTransparentActivity_`) tem o cartão do produto no
  alto (nome, preço, "com cupom"), **"# Comentários"** (no vídeo sem nenhum comentário, o
  painel abre com "0 Comentário" e já com o campo "Adicionar um comentário..." em foco e o
  teclado aberto: o robô escreve direto, sem tocar no "add a comment"), e cada comentário com a foto (x≈84;
  a resposta fica recuada, x≈178), o nome (e o selo **"Criador"** quando é o Rafael), o
  texto, o coração (desc "… comment like", x≈1014), a data ("há # …" ou "# de …"),
  **Responder** e "Curtido pelo criador". O primeiro da lista é a legenda do vídeo, com o
  selo Criador. Embaixo, os emojis rápidos e o campo "add a comment" com o botão de enviar
  ao lado (x≈1007). O toque em **Responder** abre o teclado e o campo vira "… a …" (a
  resposta àquela pessoa); o voltar fecha o teclado e o segundo voltar sai da resposta.
  A caixa de escrever é outra janela por cima do painel (outra `ReactTransparentActivity_`),
  e a leitura da tela traz só ela. Depois do enviar, o texto fica no campo, com três
  pontinhos no lugar do enviar, até a Shopee aceitar; aceito, a caixa fecha sozinha e o
  comentário entra na lista. Em 22/11/2026, à 01:24, o envio passou de 12 s, e a rolagem
  com ele no meio fechou a caixa: o comentário não saiu (o robô espera o texto sair do
  campo, `_esperar_o_envio`).
- **Feed Live e Vídeo (mapeado no Motorola em 24/10/2026):** a aba de baixo **Live e
  Vídeo** abre o player em tela cheia, com as abas Vídeos, Lives e **Para você** no alto;
  o rolar passa ao seguinte. **Live:** ids `live_room_in_video_feed_…`,
  `tv_audience_viewer_num` (espectadores), `tv_send_message` (Diga alguma coisa) e o
  "Compre Agora" do produto (proibido). **Vídeo:** player `rn_vod_player_view_…`, o cartão
  do produto com "Comprar com cupom" (proibido), o nome do criador e a legenda embaixo e, na
  coluna da direita (x≈1002), a foto ("… profile avatar icon"), o **coração** (~1645, desc
  "like …" sem curtir e "unlike …" curtido, com o número), o **balão de comentários**
  (~1806, com o número), compartilhar ("… video share icon", ~1982) e mais. O nome do
  criador fica no "video caption user" e a legenda no "video caption …". Em 06/11/2026
  (19:31), com uma live tocando no Para você, a leitura da tela veio só com as barras do
  Android (nada do app), com a aba Para você na tela: o robô lê de novo (`_reler_sem_o_app`).
- **Aba Lives (mapeada no Motorola em 21/11/2026, P266):** a live toca no próprio feed, uma por
  vez (as views vêm do pacote `com.shopee.br.dfpluginshopee7`; o id sem o pacote é o mesmo).
  Quem apresenta em `tv_anchor_name` (o nome) e `tv_audience_viewer_num`, com o `btn_follow`
  (Seguir) ao lado; à esquerda, o cartão do produto com o **Compre Agora**
  (`tv_show_product_buy_new`, proibido); as mensagens de quem assiste em `tv_message`
  ("nome: texto"), a fixada em `rtv_pin` e o aviso "… acabou de comprar" com o **Ver**
  (`highlight_btn_view`, nunca tocado). Embaixo: a sacolinha com o número de produtos
  (`tv_product_num`, nunca tocada), o **Diga alguma coisa...** (`tv_send_message`), o mais
  (`iv_more`), o compartilhar (`iv_share`) e o coração (`iv_like`). O toque no Diga alguma
  coisa abre uma janela com o campo `et_input_message` (com o cursor) e o enviar
  `confrim_btn` (assim mesmo), com o teclado; com a janela aberta, a leitura da tela traz só
  ela. O compartilhar abre a folha "Compartilhe com amigos e família!" com o **Copiar link**
  (e WhatsApp, Messenger, Twitter, Facebook, Feed, Copiar, SMS e Email). O rolar do meio da
  tela cai na lista das mensagens e às vezes só rola as mensagens, deixando a mesma live: a
  próxima live vem com o arrasto pelo meio do vídeo, acima delas (`ps.proxima_live`). Ainda
  não visto: a tela logo depois do enviar (se a janela fecha sozinha) e a mensagem do robô
  entre as da live.
- **Rascunhos:** tabela `shopee_video_rascunhos` (estados preparando → rascunho →
  aprovado → postado, ou recusado → apagado; pulado quando o problema é do vídeo). O
  vídeo e o print ficam em `~/shopee_video/rascunhos` (ID.mp4 e ID.png). Na galeria do
  celular, o vídeo de cada rascunho tem nome próprio (`robo_shopee_video_ID.mp4`), para
  ser o mais novo, e sai de lá depois de postado ou apagado.
- **Mapeado no Motorola (22/10/2026, à noite, 13 rodadas do explorar, sem verificação):**
  - **curtir:** o link abre a página curta (`ReactActivity_`); o toque no nome abre a
    página completa, com o coração (`buttonItemLike`; curtido: `buttonItemLiked`). Testado
    com o nome que tem selo ou número antes (`nome_na_pagina`);
  - **sair da tela final sem salvar:** o voltar abre o aviso "Se você voltar, ... serão
    ..." (`content`), com Cancelar (`buttonDefaultNegative`) e o confirmar
    (`buttonDefaultPositive`). Confirmar volta para a edição do vídeo; um segundo voltar
    no aviso só fecha o aviso. Num **rascunho aberto**, confirmar e voltar de novo leva
    à lista, e **o rascunho continua salvo** (o robô pode abrir um rascunho para
    conferir e desistir sem perder nada);
  - **Perfil em Shopee Vídeo:** o 1º quadro da grade é "Rascunhos: N", que **só aparece
    com algum rascunho salvo**; depois vêm os vídeos **Fixados** (rótulo "Fixado" no
    canto) e só então o mais novo. A grade carrega pela rede depois do Postar vídeo: o
    robô espera até 18 s o quadro aparecer (24/10/2026, a postagem parou sem esperar);
  - **grade do Perfil, os números (mapeada no Motorola em 29/10/2026):** 3 quadros por
    linha, de ~359x476 (centros em x 179, 540 e 901; a 1ª linha em y ~1443, a 2ª em ~1921;
    a 3ª fica cortada pela beirada). Cada vídeo é um quadro com a descrição "... video N";
    dentro dele, o número de visualizações embaixo (um texto, ~92% da altura do quadro: "123"
    ou, nos maiores, com letra, como "1,2 mil") e, nos fixados, o texto "Fixado" em cima à
    esquerda (~9% da altura). A grade não diz qual vídeo é qual: o robô reconhece os dele
    pela marca da capa (`visualizacoes_shopee_video`), guardada no post, e lê os números uma
    vez por dia, rolando a grade (medição da capa com chamada, P76). **A sacolinha (25/12/2026):** a capa do vídeo com
    produto tem um desenho de ~63x63 no canto de cima, à direita, sem texto nem descrição; a do sem produto, não. O N da
    descrição é o lugar do vídeo na grade inteira, a partir do 0, também nos fixados;
  - **lista de rascunhos:** o texto de aviso no alto, os quadros (o 1º em ~179,658, com a
    data embaixo) e Selecionar (~933,173). Em Selecionar, o alto vira Cancelar e embaixo
    aparece **"Excluir (N)"** (~539,2312); o toque no quadro o marca. Excluir abre
    **"Excluir vídeos selecionados?"** com Cancelar (~329,1312) e **Confirmar**
    (~751,1312). Depois de confirmar, a lista fica vazia e o quadro some do Perfil. O
    robô só confirma com "Excluir (1)";
  - **o próprio vídeo aberto pela grade (25/12/2026):** o toque na capa abre o player; rolar passa ao vídeo seguinte da
    grade, e o voltar volta a ela no mesmo lugar. O cartão do produto é o `product tip panel`, a barra dele tem a
    descrição "click video product icon" (o vídeo sem produto não tem nenhum dos dois), o balão, "click video
    comment_icon", com o número dentro, e o aviso de IA é o texto "Identificado como conteúdo gerado por IA.". No lugar do
    compartilhar fica o **Promover** (proibido);
  - **link do post:** o vídeo no Perfil abre o player (`NativePlayerActivity`); o ícone de
    compartilhar fica na coluna da direita (~1001,1985, sem texto, só a descrição) e abre
    a folha com os apps e, embaixo, **Promover** (nunca tocado), **Copiar link** (~360,2251),
    Salvar e Fixar; no vídeo fixado, no lugar do Fixar, o Motorola mostra **"Desafixar"**
    (~840,2251; caso de 21/11/2026), e a gravação do Rafael, "Desfixar": o robô aceita os dois
    nomes (e o "Afixar", par do "Desafixar"). O título da folha é "Link copiado". O robô lê
    o link copiado (testado com o passo `copiado`: um
    link curto da Shopee, sem nunca mostrá-lo no log). O ícone tem a descrição "... video
    share icon" e só vale no player (o Perfil tem um compartilhar do perfil, no alto).
  - **voltar da edição de um vídeo novo** (23/10/2026, ao descartar a postagem de teste):
    depois do aviso de sair da tela final, a edição (`SSZMultipleEditActivity`) pergunta
    "Deseja sair da página de edição?", com Salvar Rascunho (`tv_save`), **Descartar**
    (`tv_no_save`) e Cancelar (`tv_cancel`). O robô descarta; depois, mais dois voltar
    chegam ao Perfil.
  - **voltar que sai da Shopee** (23/10/2026, o Rafael via o Telegram na frente no
    Motorola): um voltar a mais sai do app e mostra o que estava embaixo. O robô confere o
    pacote dos elementos da tela antes de cada voltar; fora da Shopee, traz a Shopee de volta
    (`app_start`, sem fechar o app) e nunca aperta voltar no outro app.
  - **conferir o título na legenda** (23/10/2026, passo `legenda`): a leitura pela acessibilidade
    (o retrato da tela e o `get_text`) devolve cada emoji de fora do plano básico (💡, 👗) como ".."
    (138 caracteres na tela contra 137 no título); os simples (✨) passam. A bio e as legendas
    postadas à mão no Perfil também aparecem com "..". A cópia do campo (Ctrl+A e Ctrl+C) trouxe o
    texto certo, com os emojis, escrito pelo `set_text` ou colado (`colar`): o app guarda o emoji, só
    a leitura troca. O robô escreve pelo `set_text` do campo em foco e confere pela cópia, com a
    edição da legenda aberta; sem a cópia, para. Na tela final, o Ctrl+A abre a edição do texto e
    tira o Postar e o Rascunhos da tela (o voltar fecha): ao reabrir um rascunho, o robô só lê pela
    acessibilidade e aceita ".." no lugar do emoji.
  - **link de vídeo, o Ver Produtos** (23/10/2026, explorar com `video:link-de-video`): o
    link abre o player do vídeo (`HomeActivity_`, aba Live e Vídeo) com **"Ver Produtos
    (N)"** e, ao lado, um cartão com **"Comprar com cupom"** (proibido, como todo texto que
    começa com "comprar" ou "compre"). Vídeo apagado: a página "… do Vídeo" com **"Este
    vídeo foi removido"**. Vídeo que a Shopee ainda não liberou (02/11/2026,
    `ReactActivity_`): só a busca no alto e **"Vídeo em Análise"** ("em breve estará
    disponível ao público"), sem o player nem o Ver Produtos (`video_em_analise`). O toque
    em Ver Produtos abre por cima (`ReactTransparentActivity_`) os cupons da loja, os
    **cartões dos produtos que o criador vinculou** (nome, preço, avaliação e o Comprar com
    cupom), **"Ver Mais (N)"** e **"Você Também Pode Gostar"** (recomendações da Shopee, que
    não são do vídeo). O toque no nome abre a página do produto (`HalfPdpActivity`), com o
    coração (`buttonItemLike`/`buttonItemLiked`) e o nome no id
    **`labelProductPageProductName`**; o voltar volta à lista. A foto do anúncio fica no
    quadro **`imageProduct`** (ou **`viewPDPVideoPlayer`**, quando o 1º item é um vídeo),
    com os botões `buttonActionBar...` por cima, no alto; logo embaixo do quadro vêm "N
    Variações Disponíveis" e o contador da oferta (02/11/2026): o recorte da foto da página
    para no fim do quadro. O selo da loja (Full, Oficial, Indicado) antes do nome é uma
    imagem dentro do texto e chega como um **"0" colado na 1ª palavra** ("0Tênis ...",
    29/10/2026, na lista do Ver Produtos); o robô tira esse "0" ao ler e comparar nomes
    (`sem_o_selo_colado`), também ao achar os nomes dos cartões da lista (sem isso, o nome
    parecia um número e a lista ficava vazia), e a busca pela foto conta os cartões que
    vieram assim ("N com o selo colado"). **Vídeo com um produto só** (24/10/2026): o player
    não mostra o "Ver Produtos (N)"; no lugar dele, embaixo do cartão, fica a **barra dos
    produtos** (descrição terminada em "video product icon") com o desconto e o nome. O
    toque na barra abre a mesma lista, com "Ver Produtos (1)", o cartão do produto do
    criador e o "Você Também Pode Gostar" logo abaixo (sem o "Ver Mais").
  - **mais de um produto na tela final** (23/10/2026): com um produto anexado, a tela mostra
    **"Adicionar Mais"** (`tv_add_more`), que abre a mesma lista (o anexado aparece como
    "Adicionado"; cada item mostra a taxa de comissão); Adicionar → "Editar nome do produto" →
    Feito, e a tela final mostra os produtos lado a lado (`rv_product`, um `tv_product_title`
    e um X `iv_close` cada). O X tira o produto do post: o robô toca nele na hora de postar, no
    produto que o Rafael marcou no Tirar Produto ➖ (P123); falta ver se ele abre uma janela de
    confirmar (o robô confirma só a que fala em remover o produto). Sem legenda escrita, o voltar da tela final vai direto à edição,
    sem o aviso de sair.
  - **o produto que não fica depois do Feito** (30/10/2026 às 06:17; 31/10/2026 às 09:15 e
    09:35): com a legenda já escrita (em foco e com o texto marcado pela cópia), o Feito às vezes
    voltava à tela final com a edição da legenda aberta por cima (`rl_overlay`, a tela escurecida,
    sem o OK) e a linha dos produtos vazia ("Toque para adicionar produtos"). O robô anexa os
    produtos antes de escrever a legenda e confere o 1º na fileira depois do Feito; sem ele, anota
    como a tela voltou (a linha dos produtos, a edição da legenda por cima, a legenda em foco),
    fecha a edição com um toque no rótulo "Adicionar produto" (`tv_add_product_title`, que não é
    botão) e anexa de novo, uma vez. Sem a legenda escrita, o voltar da tela final vai à edição do
    vídeo sem aviso: depois do voltar da lista, o robô espera a tela final aparecer antes de outro.
  - **o robô com link de vídeo:** abre o vídeo, toca em Ver Produtos e, em cada produto
    vinculado (até 6, nunca os recomendados), lê o nome na página, a IA compara a foto da página
    (o recorte entre a barra de cima e a linha do preço, a do coração) com o vídeo 2 vezes, e o
    confirmado é curtido; o mesmo modelo em outra cor entra, com a foto na miniatura (01/11/2026). Anexa todos os confirmados (o 1º pelo Adicionar produto,
    os outros pelo Adicionar Mais) e confere a tela final um a um. Nenhum confirmado, ou vídeo
    removido: o vídeo fica de lado. Os do "Ver Mais" entram como os outros (P66, 05/11/2026): com
    os cartões da tela já abertos, o robô toca no "Ver Mais (N)" e lê os que aparecem, arrastando
    a lista devagar (de 70% a 45% da altura da tela, sem embalo) até o "Esconder", sem nunca passar
    dele nem do "Você Também Pode Gostar"; cada cartão é reconhecido pelo nome, porque a lista
    pode voltar da página do produto aberta ou fechada (o robô toca no Ver Mais de novo). Sem
    nada conhecido da lista na tela (o título, o Ver Mais, o fim dela ou um cartão já visto), ele
    para ali com os que já conferiu. O descurtir do fim acha cada curtido pelo cartão do mesmo
    jeito. Falta ver no Motorola como a lista volta da página do produto (o registro "ver
    produtos: ver mais" conta os cartões abertos, quantos o botão escondia, os toques e os arrastos).
  - **link de vídeo sem o Ver Produtos** (23/10/2026: 3 vídeos pulados assim no dia): o robô
    olha de novo depois de mais 8 s e, se ainda não há, diz qual tela viu, em texto fixo que
    o `investigar_robo.yml` mostra: o link não abriu o player (`rn_vod_player_view_with_surface`),
    o player tem o cartão de um produto (com o botão de comprar) sem o Ver Produtos, ou nem
    isso. O cartão de um produto só ainda não foi mapeado no celular.
- **Busca pela foto (o Rafael mostrou em vídeo em 28/10/2026; mapeada no Motorola na mesma noite):** é
  como ele acha o mesmo produto em outras lojas, para os espaços livres até 6 (P59, P66) e a
  troca de loja (P57). O caminho, como ele faz no celular dele:
  1. a foto: ele abre o produto do post, passa para a 2ª foto do anúncio (a 1ª costuma ser
     vídeo) e tira print. O robô usa a foto do anúncio que a API de afiliado dá: o passo
     `foto` do explorar a põe na galeria, como a mais nova, e o `foto:apagar` tira (o
     `video:apagar` tira o vídeo do teste que o passo `video` pôs);
  2. Eu → Criadores & Afiliados → a barra **"Pesquisar produtos e lojas"**, no alto da área
     de afiliado (aba Oferta), tem uma **câmera** à direita, antes do ícone de chat;
  3. a câmera abre com "Clique no botão para buscar" (o botão de tirar foto, que o robô não
     usa) e, embaixo, **"Pesquisar na galeria"** (com "Ver tudo"): o toque na foto faz a busca;
  4. abre por cima **"Resultados da busca por imagem"** (X para fechar). No alto, os
     **recortes** que o app achou na foto (cada parte da foto, um produto) e uma câmera para
     outra foto: o recorte escolhido muda os resultados, e às vezes é preciso passar de um a
     outro até chegar ao produto. Embaixo dos recortes, as ordens **Comissão (%)**,
     **Vendas Populares**, **Preço** (com setas) e uma quarta, cortada na borda
     ("Comissão…"). Trocar de recorte desfaz a ordem;
  5. cada resultado (grade de 2 colunas): o selo da loja (Oficial, Indicado, Full), o nome em
     2 linhas, o selo **COMISSÃO EXTRA** quando tem, o preço, a nota com "N vendas" (na ordem
     Vendas Populares, "N vendas/mês") e "Taxa de comissão N%" (cortada quando não cabe), com
     um ícone vermelho de compartilhar (nunca tocar);
  6. o toque no resultado abre a **página de afiliado** do produto: foto, preço, **COMISSÃO
     EXTRA N%** (quando tem), o nome com a seta ">", "N Afiliados promoveram", a nota e "N
     Vendido", "Aprenda Com Outros Criadores", a loja ("Comissão de até N%", Visitar) e, na
     barra de baixo, Chat, **Favoritar** e **Compartilhe para Ganhar** (nunca tocar: o
     explorar recusa, como o Compre Agora);
  7. o toque no nome abre a página completa do produto (a mesma do curtir, com o coração e o
     "Compre com cupom", que nunca se toca); o coração curte ("Adicionado aos Meus Favoritos
     com sucesso!") e o voltar volta aos resultados.
  - **Como o Rafael escolhe:** na ordem Comissão (%) vêm os de comissão alta, mas muito caros;
    por isso ele prefere **Vendas Populares** e, ali, pega os que têm **COMISSÃO EXTRA**, que
    vendem mais. No robô (escolhas dele em 28/10, P67 e P68): só o mesmo item (mesma marca,
    modelo e cor, conferido pela IA); ordena por Vendas Populares e, entre os primeiros (uns
    20), fica com os que pagam mais reais por venda, até 20% mais caros que o do post (P58).
  - **No Motorola (28/10/2026, 5 explorações, sem Verificação, nada curtido):** tudo é a mesma
    `ReactActivity_`, com ids `AN_…`:
    - área de afiliado: a câmera da barra é `AN_ImageSearchIconEntry_IcCameraOutline_Img`
      (~896,189), ao lado do chat `AN_ChatEntry_IcChatMulti_Img` (~1014,189);
    - câmera: "Clique no botão para buscar", o botão de tirar foto (~541,1570; nunca tocar:
      tiraria foto com a câmera do Motorola), "Pesquisar na galeria" e "Ver tudo" (~982,1842),
      e a faixa da galeria com a foto mais nova em 1º (~158,2037). O X (~63,169) fecha a câmera
      e volta à área de afiliado; dali, o voltar volta à aba Eu;
    - resultados: título "Resultados da busca por imagem" e o X
      `AN_component_IcCloseShape_Img` (~1018,274), que volta à câmera. Os recortes são
      `AN_CandidateImg_Uri_Img` (a foto do anúncio deu um só), seguidos da câmera
      (~236,415) para outra foto. As ordens: "Comissão (%)" (~137,578), "Vendas Populares"
      (~420,578; a escolhida ganha `AN_FilterItem_SelectionTick_Img`), "Preço" (~651,578,
      com `AN_FilterItem_Image_Img`) e uma quarta que começa com "Comissão da" (~938,578);
    - cada resultado (2 colunas): a foto, o selo da loja `AN_component_Source_Img`, o selo de
      Comissão Extra como imagem (`AN_Labels_Content_Img`, sem texto), o nome em texto, "R$"
      e o preço em textos separados, as estrelas (`imagefullFilledStar_undefined`), "N
      vendas" e **"Taxa de comissão N,N%" em texto inteiro** (o corte é só na tela), com o
      compartilhar `AN_CommRate_ShareIconWithBg_Img` ao lado (nunca tocar). O `rolar:baixo`
      rola os resultados; aparece `AN_ScrollToTopIcon_ToTopIcon_Img`;
    - o toque no resultado (no nome ou no preço) abre a página de afiliado do produto: fotos
      `AN_ProductImages_Image_Img`, a faixa de preço "R$#-R$#", o selo de Comissão Extra
      (imagem) e a porcentagem "N,N%" em texto, o nome com a seta
      `AN_component_RightArrow_Img_2` (abre a página completa), "N Afiliados promoveram", a
      nota, "Aprenda Com Outros Criadores" e a loja `AN_ShopHeader_Image_Img`. No alto, o
      voltar `AN_FullScreenTitleBar_CircleBack_Img_1` e o compartilhar
      `AN_FullScreenTitleBar_CircleShare_Img` (nunca tocar); embaixo, o chat
      `AN_ChatButton_IcChatSingleOrange_Img` (nunca), o **Favoritar**
      `AN_LikeButton_IcLikeSolidIconLike_Img` (~405,2309) e o Compartilhe para Ganhar
      (~810,2325; o explorar recusa). O voltar volta aos resultados, na mesma ordem e rolagem.
  - **No Motorola (29/10/2026, 4 explorações, sem Verificação, nada salvo):**
    - na ordem **Vendas Populares** (o toque em "Vendas Populares" marca a ordem), os
      cartões vêm logo abaixo das ordens; cada `rolar:baixo` sobe uns 1.150 px (um pouco mais
      que uma linha da grade, que tem uns 936 px), e o alto (o título e o X) fica parado. O
      robô lê só o cartão inteiro (o nome, o preço e a taxa de comissão na tela);
    - uma foto que o app não reconhece dá **"Nenhum produto encontrado"**, com "Tirar uma nova
      foto", "Pesquisar por texto" e **"Você também pode gostar"** (recomendações, não a
      busca), sem os recortes; na ordem Vendas Populares, essa tela mostra cartões sem o
      aviso, que são as recomendações: o robô não ordena nem lê nada e segue sem os produtos a
      mais;
    - o **Adicionar Produto** (Minhas Curtidas → Mais Recente) mostra uns 6 produtos por tela,
      cada um com o Adicionar à direita (~924); o já anexado fica como "Adicionado", e o
      próximo "Adicionar" é o do produto seguinte;
    - a **tela final com 6 produtos** mostra só o 1º inteiro e o começo do 2º: a fileira
      `rv_product` rola para o lado, e a ordem é a do anexar. Sem legenda escrita, o voltar da
      tela final vai para a edição do vídeo (`SSZMultipleEditActivity`) sem aviso.
  - **O robô (P59, 29/10/2026), nos vídeos de link de produto:** a foto do anúncio do produto
    do rascunho na galeria → Eu → Criadores & Afiliados → a câmera → a foto mais nova →
    Vendas Populares → os primeiros 20 cartões → o X e o voltar até a aba Eu; a foto sai da
    galeria. Cada cartão é achado na API pelo nome e pelo preço, a IA confere com o vídeo os
    do preço parecido, e os confirmados são curtidos pela **página completa** (o link curto de
    cada um, como o do link: o Favoritar da página de afiliado não é usado) e anexados do que
    paga mais para o que paga menos. A tela final é conferida produto a produto, rolando a
    fileira devagar (uns 40% da largura por vez, sem embalo) até o fim e voltando ao começo.
  - **O "Ver Mais (N)" do Ver Produtos** (gravação do Rafael de 01/11/2026, num vídeo dele com
    "Ver Produtos (6)"): a lista mostra 2 cartões de cara e, logo abaixo, "Ver Mais (N)" com os
    outros N; o toque abre os outros na mesma lista (sem tela nova), e depois do último aparece
    "Esconder", antes do "Você Também Pode Gostar". No vídeo da fonte explorado em 23/10/2026
    também eram 2 cartões e o Ver Mais logo abaixo. Nas gravações dele de 01/11/2026 de vídeos
    com 1 e 2 produtos (Live e Vídeo → aba Vídeos), o "Ver Produtos (N)" fica na própria barra
    de baixo, junto do desconto, e a lista não tem o Ver Mais. Nas lives, a sacolinha com número
    e o cartão do alto são o carrinho da live, outra tela, que o robô não usa.
  - **No robô desde 05/11/2026** (P154 3): o Ver Mais (P66, acima, em "o robô com link de vídeo") e a
    troca de loja dos vídeos de vários produtos (P57): depois da lista do Ver Produtos, cada produto
    confirmado ganha a busca da troca do link de produto (pela API, sem o celular), o da outra loja
    confirmado pela IA é curtido pela página completa dele (o link curto), e o post vai do que paga
    mais por venda para o que paga menos. A troca só começa nos primeiros 10 min do rascunho
    (MINUTOS_PARA_OS_ESPACOS). Depois, os espaços que sobram até 6 (P66) recebem o mesmo item do 1º
    produto do post, de outras lojas, pela busca pela foto acima, com as travas dos produtos a mais
    (o painel, a punição, os pontos e os 10 min).

## Onde paramos

- **Android virtual:** Redroid (Android 13) em Docker no servidor (`android_virtual.py`).
  Em 05/10/2026 foi apagado (apps e login, ação `apagar` do `android.yml`) e ficou
  desligado. O Docker, a imagem e as ferramentas continuam no servidor.
- **App da Shopee:** vem do celular do Rafael pelo SAI (backup `.apks`) e entra pelo
  botão "Enviar app" da tela (`tela_android.py`). Os sites de APK e a Play Store
  recusam o servidor.
- **Tela no navegador:** `tela_android.py` funciona. Ela é aberta pelo `android.yml`
  (ação `tela`); o botão do painel saiu no modo assistente.
- **Exploração:** `postador_shopee_video.py --explorar` (ação `explorar` do
  `android.yml`) toca na tela e descreve cada uma sem os dados da conta. Nunca toca
  em Postar.
- **O que já se sabe do app:**
  - a aba **Eu** é nativa: o robô lê e toca nela sem problema;
  - **Criadores & Afiliados** abre uma página web (WebView). Ali apareceu a página
    "**Verificação**" de segurança, com erro ao carregar;
  - abrir o app pelo **ícone** funciona. O comando direto (monkey) não abriu depois de
    o app ser fechado à força;
  - uns 20 s depois de abrir, o app foi sozinho para a Verificação;
  - a Verificação começou depois de várias explorações em meia hora, com o app
    fechado e reaberto muitas vezes.
  - travamento (Motorola, 24/10/2026): o Android mostra "Shopee não está respondendo",
    com `@aerr_close` (Fechar app) e `@aerr_wait` (Aguardar). Travada, a tela da Shopee
    (`HomeActivity_`) fica sem nenhum elemento e cada leitura demora cerca de 1 min. O
    robô toca em Aguardar 3 vezes e, se não voltar, em Fechar app e reabre (P15).
  - página presa carregando (Motorola, madrugada de 02/11/2026, das 03:47 às 07:23): o
    esqueleto (barras cinzas e o ícone da sacola, `ReactActivity_`, nenhum texto nem
    descrição nos nós do app) ficou na frente depois do link de um produto, e o voltar não
    o tirava; abrir um link no app ainda funcionava por cima dele. O robô abre a página
    inicial pelo link (`LINK_DA_PAGINA_INICIAL`) depois de 3 voltar sem sair dele, uma vez,
    sem fechar o app (P15). O passo `pagina-inicial` do explorar confere o que o link abre.
    Na mesma madrugada, a curtida não aparecia em Minhas Curtidas, o produto anexado não
    ficava depois do Feito e a figurinha não voltava para a capa: o app ou a Shopee
    estavam lentos (em 18/10, o mesmo esqueleto às 04:27 era uma Verificação pendente).
  - loja de férias (24/10/2026): a página do produto mostra "Esse vendedor está de
    férias." por alguns segundos, embaixo, por cima do Compre Agora. O produto curtido
    entra em Meus Favoritos, mas não aparece no Adicionar Produto do vídeo. O robô lê o
    aviso ao abrir a página e pula o vídeo.
- **No celular de verdade (17 e 18/10/2026), o caminho até Rascunhos:**
  1. abrir → **Eu** → **Criadores & Afiliados** (quase sempre tela nativa; às vezes abre
     como página web) → aba **Conta** → **Perfil em Shopee Vídeo** → **Postar vídeo**
     (embaixo, à direita);
  2. a câmera da Shopee abre (abas Vídeo e Modelos, Efeito, Adicionar Música) →
     **Biblioteca** → Galeria (abas Tudo, Vídeo e Foto) → marcar o vídeo (o círculo no
     canto da miniatura, `@ll_check`) → **Próximo (1)** (depois de marcar, ele sobe para o
     alto: `@tv_pick_top_next`, ~919,2103; o `@tv_pick_next` some). No alto da Galeria,
     à direita, fica **Rascunhos** (`@ll_draft`, ~914,193): a lista dos rascunhos;
  3. na primeira vez aparece a janela **Dicas de Upload** → **Ok** → **Próximo**; nas
     outras, a prévia do vídeo → **Próximo** no alto (`@tv_pick_top_next`);
  4. edição do vídeo (`SSZMultipleEditActivity`; à direita Filtro, **Efeitos** e **Realçar**,
     os textos em `@tv_content`; embaixo Cortar, Texto, Captions e Figurinha) → **Próximo**
     (`@tv_compress`). Antes do Próximo, em todos os vídeos (pedido do Rafael, 31/10/2026):
     **Realçar** (o ligado e o desligado ficam só no desenho do botão; toda edição nova
     começa desligada, e o app avisa num toast "Realce ativado"/"desativado") e **Efeitos**
     (`SSZMultipleEffectActivity`: ✕ `@iv_close`, ✓ `@iv_done`; na aba Transição, o **Giro**
     primeiro; na primeira vez num celular o toque só baixa o efeito; posto, aparece o
     **Desfazer** `@ll_undo`) → ✓. O **Captions** abre, na primeira vez, o "Aviso" dos
     termos de uso do serviço (Cancelar `@tv_cancel`, Concordar `@tv_discard`): só com o OK
     do Rafael (P112; aceito uma vez no Motorola em 01/11/2026, num vídeo de teste). Depois, a
     tela do Captions (`SSZCaptionsEditActivity`: ✕ `@iv_close`, ✓ `@iv_done`, a lista
     `@rv_captions` com a hora `@tv_time` e o texto `@tv_content` de cada legenda, e embaixo
     Highlight, Caption Style e Reset) gera as legendas sozinha em poucos segundos; num vídeo
     só com música saiu uma palavra só ("muzik" e, na vez seguinte, "música"). O ✓ volta à
     edição com as legendas; o ✕ pergunta "Confirm discard all captions?" (Cancel
     `@tv_cancel`, Discard `@tv_discard`). O robô não usa o Captions: as legendas da fala são nossas, na edição (P118). O voltar na edição abre "Deseja sair da página de edição?" (Salvar
     Rascunho `@tv_save`, Descartar `@tv_no_save`, Cancelar `@tv_cancel`);
  5. tela final (`PublishVideoActivity`): **Adicionar legenda** (onde vai o título),
     Selecionar Capa, Hashtag, **Adicionar produto** (abre a lista com busca, abas
     **Minhas Curtidas** e **Todos** (em 24/10/2026, no Motorola, vieram também **Minha
     Loja**, antes de Minhas Curtidas, e **Afiliados**, no fim; o app abre em Minhas
     Curtidas → Mais Recente), ordem Relevância/Mais Recente/Em Destaque/Preço e,
     em cada produto, taxa de comissão, preço e **Adicionar**; o voltar devolve a tela
     final sem perder o vídeo), as chaves Permitir a reutilização, Salvar no dispositivo,
     Rótulo de IA e Compartilhar automaticamente, e embaixo **Rascunhos** e **Postar**.
     O Rótulo de conteúdo gerado por IA tem a explicação embaixo do nome e a chave à
     direita, na mesma linha; o robô acha a chave pela linha do nome e confere depois do
     toque. No Motorola (31/10/2026), as chaves dessa tela são desenhos (`View`, ids
     `allow_reuse_toggle`, `save_device_toggle` e `ai_generated_toggle`) com `clickable` e
     `checked` sempre falsos: ligada, a trilha é verde e a bolinha branca fica à direita;
     desligada, tudo cinza. O robô acha a do rótulo pelo id e lê ligada ou desligada pela
     cor no print (`chave_colorida`); a Permitir a reutilização abre ligada, as outras duas
     desligadas. Desde a P408 1 (17/12/2026), o robô desliga a Permitir a reutilização em
     todo post (`desligar_a_reutilizacao`: pelo id `allow_reuse_toggle` ou, sem ele, pela
     chave à direita da linha do nome) e confere pela cor que ela ficou desligada, antes do
     print e do Rascunhos e de novo antes do Postar; sem essa certeza, nada é salvo nem
     postado.
     Com produto anexado, as linhas podem ficar abaixo da tela (24/10/2026, de madrugada, o
     rascunho parou sem achar a do rótulo): o robô rola até 3 vezes atrás de cada uma e
     depois volta ao alto; sem achar, o motivo diz se a linha do nome estava e quantas
     chaves viu;
  6. **Rascunhos** salva (barra de progresso "carregando, aguarde") e volta para a aba
     Live e Vídeo, sem pedir confirmação.

  **Selecionar Capa (mapeado no Motorola em 30/10/2026, à noite, num vídeo de teste):** desde a
  P125 (02/11/2026), o robô não põe mais a figurinha: a capa com a frase abre o vídeo, e o app usa
  o 1º quadro como capa da grade. O mapa fica para consulta.
  1. na tela final, **Selecionar Capa** (`@tv_select_cover`, ~173,597) abre **Selecione sua
     capa** (`SSZMediaCoverEditActivity`): a capa no meio (`@player_container`, de 0,267 a
     1080,1969; o quadro do vídeo vai de 61,267 a 1018,1969), a fileira de quadros embaixo
     (`@iv_thumbnail`, em y ~2116; o 1º, o do começo, vem marcado), **Adicionar Texto**
     (`@fl_add_text`, ~280,2313) e **Adicionar figurinha** (`@fl_add_sticker`, ~799,2313); no
     alto, **X** (`@cancel_btn`, ~79,194) e **✓** (`@save_btn`, ~1001,194). O Rafael escolhe
     a capa por último, depois do título e dos produtos: o vídeo precisa terminar de processar;
  2. **Adicionar figurinha** abre as abas (em y ~1306): a 1ª, só um ícone (`@image`, ~65,1306),
     é a da **foto**; depois vêm Texto, outras e Shopee. Sem foto usada antes, a aba da foto
     mostra **Enviar** (`@btn_upload`, ~540,1918); depois do 1º uso, mostra a lista
     (`@local_sticker_frame_layout`) com o **+** em 1º (~146,1507) e as fotos já usadas
     ("toque e segure para excluir");
  3. **Enviar** (ou o **+**) abre **Fotos** (`SSZMediaAlbumSingleChoiceActivity`), com a mais
     nova em 1º (`@iv_picture`, ~133,403);
  4. a foto abre no recorte (`SSZMediaStickerCropActivity`), com a foto inteira marcada e o
     **Remover fundo** desligado (`@cb_full`) → **Próximo** (`@tv_next_full`, ~937,2268);
  5. de volta à capa, a figurinha entra no meio da capa (~540,1118) com 540 px de altura (a
     caixa: 304x540 numa imagem 9:16, 539x540 numa quadrada; a imagem ocupa uns 88,6% dela);
  6. dois dedos (o passo `aumentar`) aumentam a figurinha em volta do meio deles, só até 3
     vezes o tamanho com que ela entrou (mais que isso, nada muda): a capa inteira (9:16) para
     em 84% da largura; uma imagem 2:3 ou mais larga cobre a largura toda, e em cima e embaixo
     sobra o quadro do vídeo;
  7. o **X** com alguma mudança pergunta **Descartar Alterações na Capa?** (`@tv_cancel`
     Cancelar, `@tv_discard` Confirmar); o voltar também a abre, e o voltar nela só a fecha
     (o robô confirma: `descartar_a_capa`); depois, a saída da tela final é a de sempre
     (voltar, voltar, `@tv_no_save`);
  8. **teste de 31/10/2026** (09:50 a 09:56, com o miolo 2:3): a aba da foto (`@image`, a 1ª da
     `@tab_layout`) mostrou a lista das já usadas, com o **+** no 1º quadro; o **✓** (`@save_btn`)
     voltou à tela final com a capa nova na miniatura. Os dois dedos de 200 a 900 px deixaram a
     figurinha **um terço maior** que o desenho (a faixa de ~178 px de alto no print, contra ~138
     no desenho): a imagem passou da largura do quadro e a faixa desceu até o número de
     visualizações; o app não segue os dedos à risca.
  9. **o rascunho salvo não guarda a figurinha da capa** (01/11/2026): o post das 14:55, de um
     rascunho em que a figurinha ficou, foi à grade do Perfil com o 1º quadro do vídeo, e
     continuava assim 2 horas depois (a grade vista pelo explorar, passo `caso`). Na tela final
     do rascunho reaberto, a miniatura da capa é o `@iv_video_preview` (~173,456, com o
     Selecionar Capa por cima, embaixo dela). Na grade, o selo **Fixado** é laranja: a faixa
     conta só quando vai de um lado ao outro do quadro (`faixa_da_capa`).
  10. **com a moldura laranja** (P115 e P119, 01/11/2026): só a capa com a frase (a figurinha)
     tem a moldura, em volta da foto toda; o 1º quadro do vídeo, embaixo da figurinha, é a foto
     grande sem moldura (P119). A faixa e a borda de baixo da moldura formam um retângulo laranja
     só, de um lado ao outro da figurinha (com a faixa, os cantos de baixo da moldura ficam retos),
     e as bordas finas da moldura não contam como faixa (`ALTURA_MINIMA_DA_FAIXA`, 2% da altura da
     caixa; a figurinha recém-posta fica em uns 3%). No print (JPEG), as letras partem as linhas
     da faixa: a medida fica, em cada linha, com o pedaço de mais laranja (`_laranja_do_pedaco`) e
     junta os pedaços da mesma faixa (`_juntar_os_pedacos`).
  11. **o laranja da foto embaixo da figurinha** (01/11/2026, 22:44): o 1º quadro do vídeo é a
     foto do anúncio, e uma etiqueta laranja da loja nela tinha mais linhas que a faixa da
     figurinha recém-posta: a medida pegou a etiqueta, os dois dedos foram feitos nela, longe da
     figurinha, e o app não mudou nada.

  **Teste completo (18/10/2026)**, da tela final em diante:
  1. legenda: `tocar:@et_caption` → `titulo` (o título da IA; no log, só o tamanho) →
     **OK** no alto à direita (`@tv_right`, ~1012,178), que fecha o teclado;
  2. `tocar:@ll_add_product_symbol` (Adicionar produto, ~728,738) → a lista
     (`ReactActivity_`) → **Minhas Curtidas** → **Mais Recente**;
  3. **Adicionar** do produto do vídeo (coluna x=924; o do 1º produto em ~924,977). A
     bolinha de dicas da Motorola (`com.motorola.mototour`, em ~1001,1024) pode ficar
     em cima e pegar o toque: fecha em **Agora não** (~538,1718), e o toque se repete.
     Neste teste o toque foi pela posição e pegou o produto errado: o vestido estava em
     1º, mas o "Agora não" da bolinha fica na altura do 4º produto (uma Fibra de cabelo)
     e quase certamente caiu na lista; a janela seguinte veio com o preço da Fibra. O
     Rafael publicou o rascunho e viu. Agora é o passo `produto`: acha o produto do vídeo
     pelo nome (o da API, pelo link), toca no Adicionar dele fora da bolinha e confere o
     nome na janela que abre; sem achar ou com outro produto, para e avisa no privado;
  4. abre a janela **Editar nome do produto** (`ReactTransparentActivity_`) → **Feito**
     (~540,2315), sem mudar o nome (desde 21/11/2026, o nome da IA no campo e a lista de
     cupons olhada antes do Feito: P265 1, abaixo);
  5. de volta à tela final, o produto aparece com "Sem Cupom" e o botão "Adicionar Mais"
     (~888,731) → `print` (a tela no privado do Rafael) → `tocar:@tv_drafts_box`
     (Rascunhos, ~112,2308). **Postar** (`btn_post`, ~631,2303) só pelo passo `postar`,
     depois do OK do Rafael no `print:postar`.

  **Segundo teste completo (18/10/2026, à tarde)**, com as conferências: `video:novo` →
  `ia` (confirmou) → `link` → curtir → … → `produto` (achou pelo nome, o 1º de Mais
  Recente; a janela conferiu) → Feito → `conferir` → `comentario` → `print` → o Rafael
  liberou → Rascunhos (a conferência da tela final passou e o app voltou para Live e
  Vídeo). Nenhuma verificação da Shopee nas 11 rodadas. Escolha do Rafael para esse
  rascunho: o robô publica, com o OK dele (Galeria → Rascunhos → abrir → tela final →
  `conferir; print:postar` → OK → `postar` → achar o link do post).

  **Publicar um rascunho (18/10/2026, mapeado e feito):** Eu → Criadores & Afiliados →
  Conta → Perfil em Shopee Vídeo (`ReactActivity_`): o 1º quadro da grade Vídeos é
  **"Rascunhos: N"** (`tocar:Rascunhos`) → a lista (rascunhos lado a lado, ~179,658 e
  ~540,658, data embaixo; "Selecionar" no alto, ~933,173) → o rascunho abre na edição
  (`SSZDraftMultipleEditActivity`) → `tocar:@tv_compress` → a tela final com produto e
  legenda guardados → `conferir; print:postar` → OK do Rafael → `postar` → o app volta
  para Live e Vídeo. O post saiu às 20:20 e foi removido em 1 min por propriedade
  intelectual (vídeo copiado; a fonte do painel está fora dos Autorais, escolha do
  Rafael mantê-la). Falta mapear: o link do post (Perfil → o vídeo → compartilhar →
  copiar link) e apagar um rascunho (Selecionar na lista). O rascunho só-vídeo antigo
  ainda está na lista. **Rascunho com vários produtos (30/10/2026):** às 07:10, com o
  celular lento, um rascunho de 3 produtos reaberto para postar mostrou a tela final sem a
  linha dos produtos (nem "Adicionar produto"); às 08:12 o mesmo rascunho abriu com a linha
  e os produtos na hora (`rv_product`, 2 nomes à vista): os produtos ficam salvos no
  rascunho, a linha só demora. A conferência espera até 15 s por ela. No rascunho novo
  (06/11/2026, 16:26), a tela final ainda não mostrava o "Adicionar produto"
  (`ll_add_product_symbol`) 12 s depois do Próximo da edição: o caminho também espera até
  15 s por ele, e pelo "Adicionar Mais", antes do toque (`DEMORAM_A_APARECER`).

  **Retomada (quinta, 22/10/2026, 15h):** o robô automático foi montado (seção Robô
  automático, no alto). O celular estava desconectado nessa hora (a porta da Depuração
  por Wi-Fi mudou): o mapeamento que falta espera o Rafael reconectar.

  **Teste de 19/10/2026 (08:15):** parou na curtida. O link de produto abre a página
  curta (ReactActivity_: foto, preço, nome com a seta ">", Compre Agora, "Escolhas
  Populares para Você"), sem o coração; tocar no nome do produto abre a página completa
  (passo `curtir`).

  Ainda não testado: link que, em vez da página do produto, abre um **vídeo com o
  produto anexado** (alguns links são assim). Quando aparecer, mapear onde fica o
  produto do vídeo para curtir.

  Permissões que o Rafael deu com a mão, uma vez: câmera ("Durante o uso do app") no
  primeiro Postar vídeo, e fotos e mídia na primeira Biblioteca. O vídeo do passo `video`
  sai da Fonte dos Vídeos do painel. Verificação (CAPTCHA): na 1ª rodada (20 s depois de
  abrir o app) e na 16ª (18/10, 04:27, ao tocar em Criadores & Afiliados, que abriu como
  página web); nas 14 rodadas entre elas, com uns 15 min de espera, nenhuma.
- **Por que parou:** o Rafael não quer arriscar a conta principal. A Shopee vê que é
  servidor de nuvem e Android virtual.

## O caminho da postagem (tutorial do Rafael)

1. Abrir o link do post e, em "Ver Produtos", curtir só os produtos que o criador
   vinculou (nunca os de "Você Também Pode Gostar").
2. Eu → Criadores e Afiliados → Perfil em Shopee Vídeo → Postar vídeo → o vídeo na
   galeria → Próximo. Na edição, o Giro em todos os vídeos (31/10/2026); o Realçar fica desligado desde 07/11/2026 (P177 2).
3. Adicionar Produto → Minhas Curtidas → Mais Recente: os curtidos agora ficam em
   cima (curtiu 2, são os 2 primeiros). Entre eles, o de menor preço primeiro; no
   empate, o de maior comissão. O app pode mostrar o nome de outro jeito que a API (em
   24/10/2026, o curtido estava em 1º sem nenhuma palavra do nome da API): o robô pega
   entre os curtidos agora no topo o de nome parecido (80% das palavras), depois o nome
   igual mais embaixo e, em última chance, o 1º se a IA conferir a foto dele com o vídeo
   (escolha do Rafael, P18); a janela, a tela final e o postar conferem o nome da lista. Na
   janela, hoje "Editar informações do produto" (gravações do Rafael de 21/11/2026, P265 1):
   o campo **Nome do produto** (o EditText dela) começa vazio, com o nome do anúncio em
   cinza (vazio, vai esse), e aceita de 10 a 255 letras (com menos, "N caracteres a mais
   necessários" embaixo), e só alguns emojis (🪑 e 🪞 passaram; com ✨, 🌙 ou as carinhas, "Emoji
   não permitido" no mesmo lugar, e o Feito não fecha a janela: os rascunhos de 22/11 às 10:05 e às
   10:25; com o aviso, o robô tenta outro emoji e, depois, sem emoji, P280 2); o robô toca nele,
   escreve o nome da IA, fecha o teclado pelo
   voltar (só com o teclado na tela: sem ele, o voltar fecha a janela) e confere o campo.
   Embaixo, "Adicionar cupom" e o **Selecionar Cupom**, que abre a tela **Adicionar
   Cupom**: sem cupom (o de hoje para afiliados), ela só mostra "Criar e adicionar cupom ao
   seu vídeo para obter mais visualizações e pedidos" e o botão **Adicionar Cupom**, que
   cria cupom e nunca se toca; o voltar leva de volta à janela, com o nome escrito. A lista
   que não carrega mostra no meio "Erro de Carregamento", "Por favor, tente novamente mais
   tarde." e o botão Atualizar (22/11 às 11:25): o robô volta sem cupom, sem tocar nele. Na
   tela final, o cartão do produto mostra o nome escrito, com "Sem Cupom". Falta ver a
   lista com um cupom (o robô guarda a tela num caso na 1ª vez). Depois, **Feito**. O produto que já estava curtido de
   outro dia fica mais embaixo: o curtir o descurte e curte de novo (pedido do Rafael,
   24/10/2026), e ele sobe ao 1º lugar. O anexar espera a lista carregar e rola até 8
   vezes, parando no fim da lista (para o toque de descurtir que não pegou); o registro
   anota "já estava curtido" no curtir e, no anexar que não acha, quantas vezes rolou.
4. Título no campo da legenda; as chaves da última tela como vêm.
5. Postar. Curtir e comentar nunca é automático (diretriz 9.1.1).

Caminho alternativo, ainda não testado: a aba **Live e Vídeo** tem um ícone de
postar no alto da tela, com telas nativas, que o robô lê melhor que a WebView.

## Meus Cupons (o cupom do dia, mapeado em 26/11/2026, só lendo)

O caminho: **Eu** → **Minha carteira** → **Cupons** (com o número de cupons ao lado) abre a
tela **Meus Cupons**; o Início também tem o atalho **Cupons**. No alto, as abas **Todos (N)**,
**Loja**, **Compra Digital**, **Parceiro** e outras, que rolam para o lado. Cada cartão diz o
tipo (o selo **Vídeo** e "EXCLUSIVO PARA VÍDEO" nos que só valem na compra feita pelo vídeo,
como o "Cupom de Frete Grátis" "Sem valor mínimo"), a quantidade (x4) e a validade ("Válido
em: N horas" no lote que ainda não começou, "Válido até DD/MM/AAAA" e "Termina em: N horas").
Em 26/11, eram 2 lotes de 4 do frete grátis exclusivo para vídeo: um até 29/11 e outro que
começava 10 h depois. **Nunca se toca** em **Usar**, **Usar depois**, **Inserir código**,
**Ganhe mais cupons** nem **Histórico**: a tela só é lida (os quatro primeiros estão nos
`TEXTOS_PROIBIDOS`).

Na leitura da tela, cada cartão é o `sectionVoucherCard_N` (N, o número do cupom), e os
pedaços vêm soltos ao lado dele: o título em `labelVoucherDiscountMainHeader_N` ("Cupom de
Frete Grátis", "R$N de desconto"), a regra em `labelVoucherDiscountSubHeader_N` ("Sem valor
mínimo", "Compras acima de R$N"), o "Válido em: N horas" em `labelVoucherStart_N`; o selo
("EXCLUSIVO PARA VÍDEO", "TODAS AS LOJAS"), o "Termina em" e o "Válido até" vêm sem id e são do
cartão em que estão, pela caixa (`ps.cartoes_de_cupom`). O app arredonda para baixo o tempo
que falta (o mesmo lote estava em "Válido em: 10 horas" às 13:06 e em "8 horas" às 15:16: o
começo fica entre as 23:16 e as 00:06). Uma rolada (`ps.rolar`) anda uns 3
cartões; a lista de 26/11 tinha 41. O que o robô faz (P313 1): uma vez por dia, depois da Saúde
do Vídeo, lê a lista até o fim e guarda a janela de cada lote do frete grátis exclusivo para
vídeo e sem valor mínimo; enquanto um vale, a chamada do vídeo e o comentário de depois do
post falam dele (`robo_shopee_video.cupom_do_video`).

As **Condições** de cada cupom (mapeadas em 04/12/2026, só lendo): ao lado da validade, cada
cartão tem o texto **Condições** (a leitura da tela o dá como não clicável, mas o toque nele
funciona), que abre a página **Detalhes do Cupom**: o cartão no alto e, numa rolagem, as seções
**Período de validade**, **Recompensa**, **Condições** (os itens, numerados ou com marcador),
**Pagamento**, **Logística**, **Dispositivo** e **Termos de uso do cupom**, com o botão **Usar
Cupom** embaixo, fora da rolagem, que **nunca se toca** (nos `TEXTOS_PROIBIDOS`), nem o "Saiba
mais" dos itens. A tecla voltar devolve a Meus Cupons na mesma altura da lista. Num cupom de
todas as lojas de 04/12, as Condições tinham 3 itens: um sobre o crédito, "Este cupom é limitado
e apenas usuários selecionados poderão utilizá-lo" e o aviso geral "Somente para produtos
selecionados, alguns produtos são proibidos de promoções devido a regulamentações em seu país ou
por serem produtos exclusivos para membros". O que o robô faz (P360 1): na leitura do dia, abre
as Condições de cada cupom do vídeo com valor e mínimo e, com restrição de produtos, lojas ou
categorias, os textos falam do cupom sem o preço com ele (`robo_shopee_video._condicoes_na_tela`,
`ps.restricao_do_cupom`).

Nas lives, a própria live mostra o cupom dela ("R$ N OFF ... para Lives"), com o botão de
pegar (`btn_claim_state`), que também nunca se toca.

## Mais Vendidos (a lista da semana pela Shopee Vídeo, mapeada em 28/11/2026, só lendo)

O caminho: **Eu** → **Criadores & Afiliados** → a aba **Oferta** (embaixo; a área abre na
última aba usada) → **Mais Vendidos**, um pouco abaixo do alto da página (com a página rolada,
ele fica mais acima). A página abre com as abas **Tendência** e **Mais Vendidos** e, logo
abaixo delas, a linha dos filtros: o período (**Mensal**, o que ela mostra primeiro), **Todas
categorias**, o canal (**Todos canais**) e **Todas Faixas de Preço(R$)**. O toque no rótulo do
período ou do canal abre, embaixo, à esquerda, a lista das opções (**Diário**, **Semanal** e
**Mensal**; **Todos**, **Shopee Live**, **Shopee Vídeo** e **Mídia Social**), e o toque numa
opção a escolhe; a página volta aos filtros de antes cada vez que abre. Cada produto ocupa
uns 370 px: a posição à esquerda (com o "Top" nos 3 primeiros), o nome em até 2 linhas, os
vendidos ("18,7mil Itens Vendidos"), o preço "a partir de" ("R$10,90") e a nota ("4.8") na
linha de baixo, a taxa de comissão e, embaixo à direita, o **coração**
(`AN_component_IcLikeActiveIcLike_Img`) e o **compartilhar** (`AN_component_IcShare_Img`),
que **nunca se tocam** (os dois estão nos `IDS_PROIBIDOS`), como o próprio produto. O que o
robô faz (P324 1 e P325 1): uma vez por dia, depois da Saúde do Vídeo e de Meus Cupons, põe o
canal Shopee Vídeo e o período Semanal e lê a lista rolando, até os 100 primeiros ou o fim
dela (`robo_shopee_video.ler_os_mais_vendidos`, `ps.itens_dos_mais_vendidos`); o produto
dela conta 50% a mais na escolha. O passo `mais-vendidos` do explorar faz a mesma leitura.

Campanhas de Afiliados (mapeado em 04/12/2026, P356 1; lida uma vez por dia desde a P359 1): Eu → Criadores &
Afiliados → Oferta → Campanhas abre a página "Campanhas de Afiliados", com as abas Todos e Registrado e um cartão por
campanha (a situação, como Ativa, à esquerda do título; embaixo, o começo e o fim, "06/02/2026 11:30" e
" ~ 31/12/2026 23:59"; o Ver detalhes à direita; o selo Novo no canto de cima do cartão), e no fim "Nenhuma campanha
encontrada". O toque no título abre os detalhes, que variam: uma lista de produtos (com Filtro, Popular, Mais Recente),
uma página de promoção com o Quero dos cupons ou uma página "Campaign Detail" com as imagens de links (o formulário de
fora fica numa delas). Nenhuma das 4 de 04/12 tinha botão de inscrição no app; o robô só toca no texto exato
(`ps.BOTOES_DE_INSCRICAO`) e só nas confirmações conhecidas. O passo `campanhas` do explorar faz a mesma leitura.

## Vitrine do Afiliado (mapeada em 17/12/2026, P406 1)

O caminho: **Eu** → **Criadores & Afiliados** → a aba **Conta** (embaixo) → **Vitrine do Afiliado**. A página da
vitrine mostra o perfil (embaixo do nome, o **total de vídeos** do Perfil, "1261 Shopee Vídeo"), a busca, as abas **Produtos** e **Categoria** (as categorias em grade, "emoji + nome" e "N
Itens"), a **Prévia** no alto e, embaixo, o botão **Gerenciamento de Produtos**, que abre na última aba usada. Ali:

- aba **Produtos**: o **+ Adicionar Produto** no alto e um cartão por produto (a foto, o nome, que vem com o "0" do selo
  da loja colado, o preço, a nota, os vendidos e a taxa de comissão) com 4 botões quadrados embaixo, sem texto: a
  **lixeira**, o **esconder**, o **lápis** e o **subir ao topo**, da esquerda para a direita; no fim, "Sem mais";
- aba **Categoria**: o **+ Criar Categoria** (Nome do Grupo, até 20 letras, a Lista de Produtos e o Criar) e um cartão
  por categoria (o nome, as fotos e "N Itens", com os mesmos 4 botões);
- o **Adicionar Produto** abre uma folha com **Selecionar Produto**, **Adicionar por Link de Importação** e Cancelar.
  O link abre a folha "URL dos Produtos" (o campo diz "Apenas links de produtos podem ser importados com sucesso",
  até 1000 letras) e o **Adicionar à Vitrine**, que fica embaixo do teclado até ele fechar (a tecla voltar fecha o
  teclado; com ele fechado, fecha a folha sem adicionar). O Adicionar à Vitrine abre, por cima da lista, a folha
  **Editar Nome do Produto** (visto em 17/12, às 18:35): o campo com o nome do anúncio, o preço, a nota, os vendidos e
  a taxa, o voltar e o X no alto e **outro Adicionar à Vitrine** embaixo, e só esse 2º toque põe o produto na vitrine
  (o robô escreve o nome curto nesse campo antes dele);
- o **lápis** abre "Editar Informações do Produto": a foto, **Nome do Produto** (até 100 letras), a linha
  **Categoria** (as categorias do produto, ou o convite para escolher), **URL do Link** (um link curto de afiliado que o
  app faz sozinho), **Exibir** (ligado) e **Salvar** embaixo; o **Excluir** fica no alto, à direita. O **Salvar**
  fica cinza e não responde até uma mudança no formulário (17/12, às 19:20); a tecla voltar sai sem salvar, sem
  perguntar. O produto importado entra no **alto** da lista;
- a linha **Categoria** abre **Escolher o Grupo**: uma linha por categoria com a caixa de marcar à esquerda (a marcada
  tem a imagem do visto dentro da caixa; a vazia, um quadrado que aceita toque; o "checked" do Android não muda), o
  **Adicionar Novo** no alto, à direita, e o **Confirmar** embaixo, que só vale depois de uma mudança; a tecla voltar
  volta ao formulário;
- o **Adicionar Novo** abre a janela **Novo Nome do Grupo** (o campo "Insira o nome do grupo", **Cancelar** e
  **Confirmar**), que **não fecha com a tecla voltar**: sai pelo Cancelar (o voltar do robô toca nele).

A leitura da tela devolve cada emoji das categorias como ".." (".. Pet Shop"). Numa das aberturas de 17/12, a tela
inteira do app desceu uns 50 px (a barra de cima mais alta): o lugar de cada botão sai sempre da leitura da tela. O que
o robô faz (P406 1): uma vez por dia, depois das leituras da Saúde do Vídeo (no curso, com a Saúde da manhã), lê as
categorias, importa pelo link cada produto que entra, escreve o nome curto e marca as categorias da IA no formulário,
Salvar, e tira pela lixeira o que sumiu da Shopee (`robo_shopee_video.atualizar_a_vitrine`, `vitrine_shopee_video.py`).
Nunca o **Compartilhe para Ganhar** (o caminho do vídeo do Rafael), nem o **Selecionar Produto**. O passo `vitrine:N` do
explorar faz a vez com até N produtos.

## A página do afiliado inteira (mapeada em 24/12/2026, pedido do Rafael das 11h20)

O caminho: **Eu** → **Criadores & Afiliados**, com as abas **Oferta**, **Conversão**, **Renda** e **Conta** embaixo. Tudo
visto só lendo, entre duas aulas do curso, em 10 min (os passos do explorar, com o `entre-aulas` na frente):

- **Oferta:** no alto, **Sua Performance** do dia anterior (Cliques, Pedidos e Comissão Estimada; o toque abre a Insights);
  embaixo, **Campanhas**, **Minhas Amostras**, **Ofertas Exclusivas**, **Meus favoritos** e **Aumento de Comissão**; um
  carrossel de avisos da Shopee (vale ler: em 24/12, o da nota fiscal de 2027); **Lojas Populares** e **Mais Vendidos**; e a
  lista **Recomendação**, por categoria, com os filtros **Amostra Reembolsável** e **Comissão da Marca**;
- **Insights** (o toque no Sua Performance): as abas **Todos**, **Shopee Video** e **Mídia Sociais**, o período (**Ontem**,
  **Últimos 7 dias**, **Últimos 30 dias**, Personalizado), as **Métricas Principais** (Cliques, Pedidos, Itens vendidos,
  Vendas, Comissão Est. e Compradores, cada uma com a mudança em %), a **Tendência de Vendas** por hora, a **Performance do
  Produto**, o **Detalhamento da Comissão** e o **Verificar Convites**, com os convites dos vendedores. A API de afiliado não dá
  os cliques: só esta tela;
- **Ofertas Exclusivas:** um cartão por loja que convidou a conta, com a nota, os seguidores, o selo **Comissão Extra**, 4
  produtos com a taxa de cada um ("Comissão 16,5%", já com o 1,5% da Shopee), **Ativa** e a validade; os filtros são
  **Ordenar por**, **Status** e **Salvo**, e o relógio no alto abre o histórico. O **Salvar** de cada cartão não é tocado;
- **Aumento de Comissão:** "Total Substituído", o Histórico e as abas **Meus favoritos**, **Shopee Lives** e **Minha
  Coleção**; sem produto para trocar, diz para voltar em um dia;
- **Minhas Amostras:** as Amostras Reembolsáveis, por situação (Solicitadas, Critérios Pendentes, Reembolsadas);
- **Lojas Populares:** a loja, a nota e a "Comissão de até", com os filtros Categoria, Tipo de Loja e Avaliação da Loja;
- **Conversão:** os pedidos por situação (Não pago, Pendente, Concluído, Cancelado); **Renda:** as Comissões Validadas por dia
  e o Histórico de Pagamento (na 1ª abertura, uma janela explica o pagamento: sai rolando ou pelo Entendido);
- **Conta:** Minhas Amostras, **Vitrine do Afiliado** (acima), Perfil em Shopee Vídeo, Link de Conversão, Indique um Amigo e
  Central de Ajuda. O **Indique um Amigo** (visto em 24/12, às 23:27) mostra só o link e o código de indicação da conta, cada um com
  o copiar ao lado, e o **Indique Agora** embaixo, que abre o compartilhar e não é tocado.

O **site do afiliado** (affiliate.shopee.com.br, no Chrome do Motorola, 24/12) tem o que o app não tem: o Relatório de cliques, o
de vendas e a situação do cadastro. No celular, os relatórios abrem o app; com o **Para computador** do menu do Chrome, abrem no
site. O **Exportar** (1034,585) leva à **Gestão de exportação**, com um cartão por arquivo (o nome com a data e a hora, "Gerado" e o
ícone de baixar), e o robô faz esse caminho uma vez por semana (`cliques_do_site.py`).

Os **Vídeos em Destaque** da página do produto (`destaque:3`) foram contados no Motorola na mesma passada: uns 60 s por
produto, com a lista chegando ao fim nos três (P461 1).

## Para voltar

1. **Conta:** testar com um **perfil reserva**, nunca com a conta principal, até
   provar que funciona por semanas sem verificação nem bloqueio.
2. **Ligar:** `android.yml` → `preparar` (liga do zero). Mandar a Shopee pelo SAI na
   `tela`, entrar com o perfil reserva e resolver a verificação na mão.
3. **Explorar devagar:**
   - uma rodada por vez, com poucos toques;
   - espera de vários segundos entre toques, e tempos que variam;
   - não fechar e reabrir o app em seguida;
   - no celular, só das 8h às 22h de Brasília (escolha do Rafael em 18/10/2026, depois
     que a verificação das 04:27 expirou com ele dormindo); o `explorar` recusa fora disso;
   - a verificação para a exploração na hora (o `explorar` não toca nela), e o Rafael
     resolve com a mão; no celular de verdade a exploração continua depois (escolha
     dele em 17/10/2026).
4. **Mapear até Rascunhos:** Postar vídeo → galeria (o vídeo entra pelo passo
   `video` do explorar) → Próximo → Adicionar Produto → legenda. O primeiro teste
   termina em Rascunhos.
   - Teste completo (escolha do Rafael em 18/10/2026): `video` escolhe e guarda o
     vídeo do teste; `link` abre o produto dele para curtir; `titulo` escreve o título
     da IA na legenda; o produto sai de "Minhas Curtidas"; `print` manda a tela no
     privado do Rafael antes de tocar em Rascunhos; `produto` toca em Adicionar só no
     produto do vídeo, achado pelo nome na lista.
   - Conferências do produto (escolha do Rafael em 18/10/2026, depois de um ponto de
     punição da Shopee pelo produto errado): `ia` (a IA confere se o produto do link é o
     do vídeo), `produto` (pelo nome, na lista e na janela "Editar nome do produto") e
     `conferir` (na tela final, o único produto anexado é o do vídeo; o toque em
     Rascunhos confere sozinho). Qualquer uma que não bate para a rodada e avisa no
     privado.
   - O `link` abre o link do vídeo como veio (o app segue o link curto sozinho), como
     o Rafael faz com o link do modo assistente. Aberto pelo endereço final do produto
     (/product/loja/item), o app ficou preso no esqueleto da página, carregando
     (3 rodadas em 18/10/2026; foto do Rafael).
   - O link de vídeo de outro afiliado abre a página de entrada da Shopee: busca da
     categoria em cima, o produto do vídeo no alto (bloco do preço em 540,1271) e
     "Escolhas Populares para Você" embaixo. Tocar no bloco do produto abre a página
     do produto. Nela, o coração de curtir é `buttonItemLike` (ponta direita da linha
     do preço, ~1028,1233); embaixo ficam `buttonProductChatNow`,
     `buttonProductAddCart` e `buttonProductBuyNow`, que o explorar recusa tocar.
   - Curtir (7ª rodada de 18/10/2026): `tocar:@buttonItemLike`; depois do toque o id vira
     `buttonItemLiked` e aparece "Adicionado aos Meus Favoritos com sucesso!". Se o
     produto já está curtido, `@buttonItemLike` não existe e o passo falha sem
     descurtir. O vídeo do teste fica o mesmo em todos os passos; `video:novo` troca.
   - Descurtir (pedido do Rafael, 24/10/2026): na mesma página, tocar em
     `buttonItemLiked` volta o id para `buttonItemLike`. No fim de cada rascunho, o robô
     descurte assim os produtos que curtiu para ele (pelo link ou pelo Ver Produtos).
   - Meus favoritos de afiliado (o Rafael ensinou em vídeo, 25/10/2026): aba **Eu** →
     **Criadores & Afiliados** (no bloco "Mais atividades") → área de afiliado (abas Oferta,
     Conversão e Conta embaixo) → **Meus favoritos** (o coração, ~746,722). É a lista
     `AN_MyLikesListPage`, a mesma do Minhas Curtidas do Adicionar Produto (em 07/11/2026,
     Meus favoritos tinha 3 produtos e o Minhas Curtidas do Adicionar Produto, dezenas de
     produtos já descurtidos, sem o curtido 4 min antes: a lista do Adicionar Produto guarda
     os descurtidos e pode demorar a mostrar o curtido agora). O título diz
     quantos há ("Meus favoritos(1000)", até 1000), com os filtros Ordenar e Melhor Oferta e,
     às vezes, um aviso com **Substituir Tudo** (nunca tocar). Cada produto tem uma caixa de
     marcar à esquerda (`AN_Checkbox_CheckedIconUnCheckIcon_Img`, ~84) e os ícones de mais e
     compartilhar à direita. Na barra de baixo: a mesma caixa (~63,2323), o "Selecionado
     N/50" (até 50 de cada vez), o **Like** (~675,2323), que tira os marcados ("Removido das
     Minhas Curtidas com sucesso!"), e o **Compartilhar** (nunca tocar). A rotina das 4h marca
     (pela caixa de baixo; sem ela, um por um, rolando), toca em Like e repete até a lista
     acabar. Falta ver no celular se a caixa de baixo marca tudo de uma vez: o robô confere
     pelo "Selecionado N/50".
     O produto que saiu da loja fica na lista com o selo **Inválido** embaixo da foto (e a
     linha dos filtros tem um filtro Inválido, que não é selo); marcado, o Like não o tira, e
     ele continua marcado ("Selecionado 1/1", Motorola, 04:48 de 29/10/2026). Cada produto tem
     também o ícone de mais (`AN_component_OfferCard_Control_Icon_Img_more_N`), ainda não
     mapeado. Sobrando só inválidos, a rotina das 4h dá a lista por acabada.
   - Meus Favoritos de comprador (aba **Eu** → **Meus Favoritos**, Motorola, 24/10 e 02/11/2026):
     a tela **Visualização do Comprador** (React, `labelActionBarTitle`), outra lista, a do
     coração da página do produto. No alto, o carrinho com o número (nunca tocar) e o
     **Editar**; os filtros Todos, Status, Desconto e Categoria; cada produto com o "...", o
     **Similares** e o carrinho (nunca tocar). No Editar, o alto mostra **Feito**, os carrinhos
     somem, cada produto ganha uma caixa de marcar, e a barra de baixo tem a caixa de marcar tudo
     (~58,2326), o "Selecionado N/50" e o **Remover dos Favoritos** (~842,2326), que pergunta
     "Você deseja remover os itens selecionados dos Meus Favoritos?" (Não / **Sim**,
     `buttonDefaultPositive`; com a pergunta aberta, a leitura da tela só traz ela). O app guarda
     a edição aberta: o voltar sai da página, e ela abre de novo na edição. Desde a P137 (02/11),
     a limpeza das 4h tira tudo daqui depois da lista de afiliado. Falta ver a lista vazia: o robô
     a reconhece pela falta do Editar e da seleção.
   - Vídeos em Destaque na página completa do produto (Motorola, 24/12/2026, P461 1): uns 4 arrastos abaixo do nome,
     depois das avaliações e antes da loja (**Ver loja** e Da Mesma Loja): o título com uma seta para a direita (que abre
     outra tela, ainda não vista) e um `HorizontalScrollView` com um cartão de 403 px por vídeo, a cada 424 px, cada um
     com o player `rn_vod_player_view_with_texture` e, embaixo, a legenda (a do post ou a avaliação de quem comprou),
     que falta em alguns. Só os cartões à vista vêm na leitura. O robô conta arrastando para o lado, sem tocar em nada.
   - Página do produto presa no esqueleto (ícone de presente e barras cinzas, ids
     `ll_head_root` e `iv_head_image`), até abrindo à mão: era a verificação das 04:27
     de 18/10/2026, que expirou sem resposta. Forçar a parada da Shopee faz a
     verificação aparecer de novo; resolvida pelo Rafael, a página volta ao normal.
5. **Postar só com o OK do Rafael** (escolha dele em 18/10/2026): o robô pronto manda o
   print da tela final no privado e só toca em Postar depois da aprovação dele, pelo
   menos nas primeiras semanas; antes disso, as conferências `ia`, `produto` e `conferir`.
   Depois de postar, manda no privado o link do post, o comentário pronto e o aviso
   para curtir e comentar à mão (pedido dele em 18/10/2026). Falta mapear onde o app dá
   o link do post (compartilhar → copiar link); o comentário já sai no teste (passo
   `comentario`).
   Como aprovar (ideia e escolhas do Rafael em 18/10/2026): o robô deixa cada vídeo em
   Rascunhos e manda no privado o vídeo, o título, o link do produto anexado e o print
   da tela final, com Aprovar e Recusar. Aprovou: o robô abre o rascunho, confere a
   tela final de novo e posta. Recusou: apaga o rascunho. Falta mapear abrir e apagar
   um rascunho (Perfil em Shopee Vídeo → Rascunhos).
6. **Ritmo do robô pronto:**
   - poucos vídeos por dia no começo (1 ou 2);
   - faixa de horário e quantidade sorteada por dia, como no painel;
   - nenhum toque rápido demais;
   - o app fica aberto entre um vídeo e outro, sem sair e entrar direto.
7. **Conteúdo:** as mesmas regras do modo assistente: vídeo dos Autorais, só os
   produtos do criador, título pelo prompt do Gem, diretrizes sempre, vídeo com
   violação não sai.

## Plano do celular de verdade (em preparação desde 05/10/2026)

O robô continua no servidor, mas toca num celular de verdade do Rafael, guardado em
casa, em vez do Android virtual. A ligação é por uma rede privada (Tailscale), sem
porta aberta na internet. Para a Shopee, quem posta é um celular de verdade, na
internet de casa, com localização e sensores reais: nada é disfarçado.

```
Servidor (prepara vídeo, título, produtos)
        │  rede privada (Tailscale)
        ▼
Celular guardado (perfil pessoal do Rafael, carregador, Wi-Fi)
```

| Fase | Quem | O quê | Situação |
|---|---|---|---|
| 0 | Rafael | Celular só para isso: no carregador e no Wi-Fi, sem economia de bateria para a Shopee; Shopee pela Play Store com o **perfil pessoal** do Rafael (sem perfil reserva: escolha dele em 09/10/2026); modo desenvolvedor com "depuração sem fio" (no Motorola, "Depuração por Wi-Fi"), "Manter ativado" (sempre ligado: no carregador, a tela não apaga, e o robô só toca no app com ela acesa; 01/11/2026) e "Desativar o tempo limite da autorização adb" (sempre ligada: sem ela, o pareamento vence em 7 dias; 31/10/2026); app Tailscale com VPN sempre ativa | feita em 17/10/2026 (Motorola) |
| 1a | Rafael | Conta no Tailscale e uma chave de acesso (auth key) salva no GitHub como segredo `TAILSCALE_AUTHKEY`; nunca colar a chave na conversa. A chave do servidor não expira (Disable key expiry em Machines → shopee-servidor) | feita em 05/10/2026 |
| 1b | Claude | `android.yml` → `tailscale`: o servidor entra na rede privada (sem mexer no DNS nem nas rotas), com o nome `shopee-servidor` | feita em 05/10/2026: conectado |
| 1c | Claude + Rafael | Parear o adb com o celular pelo bot (Shopee Vídeo 🎬 → Celular do Robô 📱, `celular_robo.py`): o código vai só no privado e o bot apaga a mensagem; Reconectar quando a porta muda. O explorar aceita o celular (`android.yml` → `explorar-celular`) | feita em 17/10/2026: pareado e conectado (moto g(100)). Depois de um reset, o Rafael refaz as fases 0 e 1c pelo botão Passo a Passo 📖 do Celular do Robô 📱 |
| 2 | Claude | Explorar devagar até Rascunhos, com as regras de "Para voltar" | caminho mapeado até Rascunhos em 18/10/2026 (16 rodadas; o 1º rascunho só com o vídeo, sem título nem produto). Duas verificações (1ª e 16ª rodadas; a da 16ª, às 04:27, expirou com o Rafael dormindo); o Rafael escolheu continuar e resolve cada uma com a mão, com rodadas só das 8h às 22h. Teste completo feito em 18/10/2026: produto curtido pelo link, título da IA na legenda, produto por Minhas Curtidas → Mais Recente, print no privado e Rascunhos. O Rafael publicou o rascunho e viu o produto errado (o toque que fechou a bolinha da Motorola caiu no 4º produto); o passo `produto` acha o produto pelo nome e confere na janela antes do Feito. Falta repetir o teste com o passo `produto` e testar o link que abre um vídeo com produto anexado |
| 3 | os dois | Um rascunho por dia que o Rafael confere; depois 1 ou 2 postagens reais por dia, na janela e com quantidade variada; observar 2 a 4 semanas | a fazer |
| 4 | os dois | Só com semanas sem verificação nem bloqueio: pensar em aumentar o volume | a fazer |

Riscos que continuam: robô vai contra os termos da Shopee, e o ritmo calmo diminui o
risco, mas não zera. O modo desenvolvedor ligado é um sinal que alguns apps olham,
e não vamos escondê-lo. O robô posta na conta pessoal do Rafael, a principal de
afiliado: um bloqueio por automação atinge essa conta e as comissões dela. Por isso o
ritmo calmo, o teste em Rascunhos e a parada a cada verificação (o Rafael resolve com a
mão) valem desde o primeiro dia. Na 1ª rodada no celular (17/10/2026), a Shopee pediu a
verificação 20 s depois de o robô abrir o app, como no Android virtual. Se a depuração sem fio
ficar instável, a troca é um computador velho ligado em casa, com o celular no cabo
USB; o resto do plano não muda.

## Google Flow (P229, mapeado em 15/11/2026)

O app de vídeo por IA do Google, no Motorola, com a conta Pro do Rafael (pacote
`com.google.android.apps.labs.whisk`). Mapeado pelo explorar, sem gerar nada. O
`flow_shopee_video.py` segue este caminho.

- Abre pelo ícone "Flow" da tela inicial. O início tem os atalhos Editar vídeo, Editar
  foto, Usar avatar e Animar foto (este abre direto o seletor de fotos do Android) e a
  lista Projetos, com o botão Novo. O Novo cria um projeto vazio com o nome do dia e da
  hora ("nov. 15, 08:23 AM") e já o abre ("Ainda não há recursos."). A lista põe o projeto
  mais novo no alto, e cada linha tem o seu Mais opções à direita. O do robô o Rafael
  renomeou para **Shopee Video** (15/11/2026), e é o único que o robô usa: ele rola a lista
  até o fim para achá-lo e, sem ele em lugar nenhum, cria um e o renomeia (no máximo um por
  dia, pedido do Rafael).
- O alto do projeto aberto: o título (o nome), o Voltar e o Mais opções. O Mais opções abre
  Renomear, Grade: Grande, Ver lixeira e Excluir projeto (o robô só toca no Renomear). O
  Renomear troca o título por um campo com o nome, já em foco e com o teclado, e põe dois
  botões sem nome ao lado: o ✓ (confirma) e, à direita, o ✕ (mapeado em 15/11/2026). O
  voltar fecha o teclado e, de novo, volta ao início sem mudar o nome.
- No projeto: Pesquisar, Criar e Enviar embaixo. O Criar abre o pedido com o teclado:
  os modos Imagem, Vídeo e Agente, a caixa "O que você quer fazer?", o + (Adicionar
  mídia), o botão do modelo ("Omni 1.2 Flash", o formato e "x1") e o Gerar (a seta).
- O + abre Capturar, Imagens e Biblioteca. Imagens abre o seletor de fotos do Android
  (sem pedir permissão): a foto mais nova vem primeiro em Recentes ("Item Foto criado
  em ..."); tocada, ela fica marcada e o Adicionar (1) embaixo a põe no pedido, como uma
  miniatura acima da caixa do pedido (e o Flow a guarda no projeto).
- O botão do modelo abre as opções, com o custo em cima ("A geração vai usar N créditos
  de IA"): 16:9 ou 9:16, 360p ou 720p, x1 a x4, a duração (8 s) e a lista dos modelos,
  cada um com o custo de um vídeo de 8 s em 720p: Omni 1.2 Flash 24 (o marcado), Omni
  1.1 Flash 12 e Veo 3.1 - Lite 10. O Gerar fica à vista com as opções abertas. O Flow
  abre no último modelo usado, e as opções mudam com o modelo: o Veo 3.1 - Lite não tem a
  escolha da resolução (só 16:9 ou 9:16 e x1 a x4, visto em 15/11). O robô escolhe primeiro
  o modelo e depois as opções dele.
- O voltar com a lista dos modelos aberta fecha o pedido inteiro, de volta ao projeto.
- O saldo (visto na gravação do Rafael de 14/11/2026 e conferido no celular do robô pelo
  explorar em 19/11/2026): no início, a foto da conta fica no alto, à direita das
  Notificações (uma ImageView cuja descrição começa com "Perfil", seguida do nome da conta).
  Ela abre a tela **Conta** ("Conta" no alto, com o Voltar): a conta (nome, e-mail e o selo
  PRO, com a foto dela de novo, mais abaixo), a caixa "N créditos do Google Flow" (na
  descrição de uma View; os 1.000 do mês e os 50 do dia, que não acumulam e são gastos
  primeiro) com o botão Ver atividade (abre a página de atividade do Google One), e mais
  abaixo Criar avatar, as chaves da Marca-d'água visível e do Ajude a deixar o Flow ainda
  melhor, Discord, YouTube, Central de Ajuda do Flow, Enviar feedback sobre o app, Denunciar
  uma questão jurídica e Aviso de privacidade. O voltar volta ao início. O robô só lê o
  número antes de cada Gerar (`ler_o_saldo`) e volta; nunca toca em nada da conta. O
  explorar com `abrir:flow` abre o Flow onde ele estava (no vídeo aberto da última vez):
  para chegar ao início, Fechar e Voltar.
- O modo Imagem (mapeado em 18/11/2026 para a P253 1, sem gerar nada): no pedido, o Imagem fica à esquerda do
  Vídeo e do Agente; marcado, o botão do modelo mostra "Nano Banana 2.1" e "x1", e as opções dele mostram
  **"A geração vai usar 0 créditos de IA"** (a imagem não gasta crédito do plano), os formatos 16:9, 4:3, 1:1,
  3:4 e 9:16 (o 9:16 marcado), de x1 a x4 e a lista dos modelos. O voltar com as opções abertas fecha o pedido,
  de volta ao projeto, como no Vídeo. O modo fica marcado para o pedido seguinte; o robô toca no Vídeo antes de
  montar o pedido do vídeo (`montar_o_pedido`), então o Imagem deixado marcado não atrapalha.
- A imagem gerada (mapeada no celular do robô em 19/11/2026, com uma imagem de teste que não gastou crédito; o Gerar
  do explorar só vale com "0 créditos de IA" na tela, `gerar_com_custo`): o pedido fecha e a imagem aparece no
  projeto como o 1º quadro da grade, com o "Gerando…", e fica pronta em menos de 1 min (o quadro passa a ter o nome
  que o Flow dá, com ", 1 item"). Aberta: Fechar e Mais opções no alto, o título com o nome, o modelo e o tamanho
  ("…\n.. Nano Banana 2.1\n768p", sem toque), a imagem ("1 de 1") e, embaixo, Editar e Animar (o robô não toca nos
  dois). Mais opções → Baixar abre a janela **"Baixar imagem"**: 1K "Tamanho original" (marcado), 2K "Aumentar a
  resolução", o 4K desligado (só com um plano maior, ao lado do "Assine um plano com IA do Google") e o Baixar. O
  robô baixa no 1K, sem custo, e procura o arquivo de imagem (.png, .jpg, .jpeg ou .webp) mais novo que a marca do
  Baixar, nas pastas do vídeo (`gerar_a_imagem`, `baixar_a_imagem`); nunca toca no 2K, no 4K nem no plano. As fotos
  dos 10 personagens (P250 1 e P258 1) saem por esse caminho (`fotos_dos_personagens`, `video_ia.yml` personagens).
- A foto de referência no modo Imagem (mapeada em 19/11/2026, com imagens de teste sem crédito): o + abre o mesmo menu
  do vídeo (Capturar, Imagens e Biblioteca) e o Imagens, o seletor de fotos do Android, que deixa marcar mais de uma
  ("Adicionar (2)"); mas o pedido do modo Imagem fica só com a 1ª marcada: uma miniatura acima da caixa, um quadro
  cinza por uns segundos enquanto ela sobe e depois a foto. Com ela, as opções do modelo continuam com "0 créditos de
  IA". A foto entra no projeto como um quadro, e a imagem gerada vem como o 1º quadro da grade. Por isso, a imagem de
  teste do personagem com o produto (P253 1) vai com uma foto só, que o servidor monta com os dois lado a lado
  (`foto_do_personagem_com_o_produto`, `imagem_de_teste`). O voltar no seletor fecha sem pôr nada no pedido.
- Depois do Gerar (mapeado no 1º vídeo do teste, 15/11/2026): o pedido fecha e o vídeo
  novo aparece no projeto como o 1º quadro da grade, com "1% Gerando…" (e um Reutilizar
  comando dentro). O do Veo 3.1 - Lite ficou pronto em menos de 1 min: o quadro passa a
  ter o título que o Flow dá ao vídeo, com ", 1 item" no fim (as fotos que entraram nos
  pedidos também viram quadros do projeto). Os filtros Tudo, Imagens e Vídeos ficam no alto.
- O vídeo aberto: Fechar e Mais opções no alto, o título com o nome, o modelo e a
  resolução ("…\nVeo 3.1 - Lite\n720p"), o player ("Vídeo tocando, 1 de 1" e a duração),
  Pausar, a barra do tempo, Desativar som (o vídeo vem com som) e, embaixo, Editar e
  Estender.
- O player que não carrega (visto em 16/11/2026, aberto logo depois de o vídeo ficar
  pronto): o título com o modelo aparece, mas o player diz "1 de 1" e "Falha ao carregar o
  vídeo", sem o Pausar nem a barra do tempo. O robô espera um pouco, fecha e abre de novo
  (até 3 vezes, `abrir_o_video_novo`).
- Mais opções do vídeo aberto: Gostei, Não gostei, Renomear, Reutilizar comando,
  Favorito, **Baixar**, Enviar, Compartilhar, Compartilhar no YouTube e Enviar feedback.
  O teste usa só o Baixar; o arquivo vai para uma das pastas de mídia do celular
  (Download, Movies, DCIM ou Pictures), e o robô procura o .mp4 mais novo que a marca que
  ele cria antes do toque. O Baixar abre a janela "Baixar vídeo" (vista no 1º Baixar de
  verdade, 15/11/2026): "720p Tamanho original" já marcado, "1080p Aumentar a resolução" e
  o 4K apagado, com "Assine um plano com IA do Google". No plano Pro do Rafael, o 1080p fica
  livre e sem custo na tela: o robô marca o 1080p, confere que ficou marcado e toca no botão
  da janela, que com o 1080p marcado vira "Aumentar resolução e baixar" (visto em 15/11); sem
  o 1080p, ou com plano ou crédito na linha dele, baixa no tamanho original.
  Nunca toca no 4K nem no plano. O 1080p é aumentado na hora do Baixar e pode levar uns
  minutos (o robô espera até 5 min).
- O Estender (embaixo do vídeo aberto) abre "Qual é a próxima etapa?" com "Estender 8s" e a
  duração na barra (6 s 18 créditos, 8 s 24, 10 s 30, no Omni 1.2 Flash, visto no celular do
  Rafael em 15/11). O vídeo estendido fica junto do original no mesmo quadro do projeto
  ("…, 2 itens"); aberto, o player diz "1 de 2" e mostra à direita uma miniatura por versão,
  e o título muda com a versão (o modelo de cada uma). O robô escolhe a versão pela
  miniatura e confere o título antes de baixar.
- O painel do Estender (mapeado pelo explorar em 16/11/2026, sem gerar): o Voltar no alto, o
  vídeo em cima ("1 de 1"), a fita dos quadros com uma alça em cada ponta (o trecho que
  continua; o robô não mexe), a caixa "Qual é a próxima etapa?" já em foco, com o teclado, o +
  (Adicionar mídia), o botão "Estender 8s" e o Gerar (a seta), desligado com a caixa vazia. O
  voltar fecha o teclado e, de novo, o painel, sem gerar. A amostra de 16 s (P246 1) escreve a
  continuação, confere a caixa, o "Estender 8s" e o "1 de 1" e só então toca no Gerar; não
  toca no "Estender 8s".
- O Estender gerando (visto na 1ª amostra de 16 s, 17/11/2026): logo depois do Gerar, o vídeo
  aberto mostra "Gerando..." com a porcentagem no lugar do player, a coluna das versões com a
  original e a nova, e o Estender apagado; no projeto, o mesmo quadro mostra a porcentagem e,
  pronto, o ícone de várias versões (a continuação ficou pronta em pouco mais de 1 min). Fechado
  à força logo depois do Gerar, antes de mostrar a continuação, o Flow a perdeu: o vídeo ficou
  com uma versão só e nada sendo gerado (visto no 1º vídeo de 16 s da produção, 17/11/2026); o
  robô só sai do vídeo com o "Gerando..." à vista (`continuacao_na_tela`) e mais 10 s. Na
  espera no projeto, a porcentagem no quadro conta como a continuação sendo gerada, com ou sem
  o "Gerando..." escrito (`porcentagem_no_projeto`; a barra do player não conta). O
  Baixar da versão estendida trouxe os 16 s juntos (a original e a continuação), no tamanho
  original: o 1080p não estava livre nessa janela. O robô continua conferindo a duração do
  arquivo e, curto, junta a original.

## O que não se faz

Disfarçar o Android para a Shopee não se faz: localização falsa, dados de sensor
falsos, imitar um aparelho real ou esconder o emulador. É driblar o antifraude dela;
a diretriz 9.2 proíbe, e o castigo tende a ser o banimento definitivo. Se o Android
virtual não passar honestamente, a alternativa é um **celular de verdade** do Rafael,
ligado em casa, que já tem localização e sensores reais (anotado no `DECISOES.md`).

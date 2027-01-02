#!/usr/bin/env python3
"""
Robô da Shopee Vídeo: opera o app da Shopee no Android virtual (android_virtual.py)
como uma pessoa, tocando na tela, para postar os vídeos dos Autorais com os
produtos vinculados. A Shopee Vídeo só aceita postagem pelo app.

Por enquanto ele só explora: faz os passos pedidos e descreve cada tela (botões,
campos e onde ficam), para ensinar o caminho da postagem que o Rafael mostrou
no tutorial. Roda à mão pelo workflow android.yml (ação explorar) ou no servidor:

    python3 postador_shopee_video.py --explorar "abrir; tocar:Eu; tocar:Criadores"
    python3 postador_shopee_video.py --explorar --celular "tela"   # no celular guardado

Com --celular, explora no celular de verdade do Rafael (celular_robo.py), pareado pelo
bot; sem ele, no Android virtual. No celular, só dentro do Horário do Robô 🕗 do painel
(padrão: das 8h às 22h de Brasília): a verificação da Shopee precisa do Rafael acordado
para resolver. Com o robô automático (robo_shopee_video.py) tocando no celular, nem começa.

Passos, separados por ponto e vírgula:
    abrir            abre o app da Shopee (fechar: fecha); abrir:flow abre o Google Flow
    afiliado:PÁGINA  abre no Chrome uma página do site do afiliado, em que a conta do Google do Rafael já entrou
                     (ex.: afiliado:report/click_report), só para olhar: o que edita, salva ou saca é recusado
    cliques          lê o relatório de cliques desse site, como o robô uma vez por semana (cliques:arquivo guarda uma
                     cópia num caso; cliques:dd/mm/aaaa-dd/mm/aaaa lê os dias desse período, até ontem)
    grade            lê a grade do Perfil até o fim, só rolando: as visualizações de cada vídeo e quantos têm produto (a
                     sacolinha no canto da capa) e quantos não têm
    perfil:N         abre N vídeos do Perfil, ao acaso, só olhando, e guarda num caso os prints de cada um dentro do app
    avisos:DESDE     lê as Notificações para trás, só rolando, até a data (AAAA-MM-DD), e guarda num caso os avisos da
                     Shopee (o resultado dos recursos, as punições) e os comentários; avisos:DESDE:A_PARTIR_DE vai
                     depressa até a 2ª data e lê dali para trás
    treino           faz o caminho do robô até a tela final, sem salvar nem postar, e guarda num caso a tela que a
                     Shopee mudou (sem contar como o treino da semana nem avisar o Rafael)
    respostas        faz o caminho do robô até a hora de responder o comentário mais velho que chegou desde a última leitura,
                     sem escrever nem enviar nada, e guarda num caso o painel dos comentários
    tocar:TEXTO      toca no botão com esse texto ou descrição (tocar:@id pelo id); no Google Flow, o
                     Gerar só com "0 créditos de IA" na tela (a imagem do modo Imagem, que não gasta)
    tocar-se:TEXTO   o mesmo toque, só quando o texto está na tela (a janela que às vezes aparece); sem ele, a sequência segue
    xy:X,Y           toca nesse ponto da tela
    toque:X,Y        o mesmo toque, com quatro fotos da tela logo depois dele, num caso (os botões de um player somem em uns 3 s)
    tecla:0          uma tecla do player de vídeo aberto no Chrome (0, inicio, esquerda ou f), com as mesmas quatro fotos
    voltar, inicio   as teclas do Android
    rolar:baixo      arrasta a tela (rolar:cima)
    arrastar:X1,Y1,X2,Y2  arrasta de um ponto ao outro (mover um texto na tela de edição)
    aumentar:X,Y,DE,ATE   dois dedos na linha do ponto X,Y, afastando um do outro de DE a ATE
                     px (aumentar o que está ali; ATE menor que DE diminui)
    esperar:N        espera N segundos
    escrever:TEXTO   escreve no campo que está com o cursor
    video            põe na galeria o vídeo do teste (video:novo escolhe outro na fonte;
                     video:link-de-video, um cujo link abre um vídeo, o Ver Produtos);
                     video:editado, ele editado como o do robô (a foto do anúncio no começo, a
                     miniatura e a seta, sem os textos da IA), para o 1º quadro, que o app usa
                     como capa, ficar como o dos posts; video:apagar tira da galeria o vídeo do teste
    foto             põe na galeria a foto do anúncio do produto do vídeo do teste (a da API de
                     afiliado), a mais nova da galeria, para a busca pela foto (a câmera da
                     busca de Criadores & Afiliados); foto:apagar a tira
    link             abre no app o produto (ou o vídeo) do vídeo do teste
    curtir           na página que o link abriu, toca no nome do produto (abre a página
                     completa) e curte; já curtido, segue sem tocar no coração
    titulo           escreve no campo com o cursor o título da IA para o vídeo do teste
    comentario       manda no privado do Rafael o comentário da IA (o da mesma resposta do
                     titulo), numa mensagem só dele, depois do lembrete de curtir e comentar
    ia               a IA assiste ao vídeo do teste duas vezes e diz se o produto do link é o
                     do vídeo; segue só se as duas confirmarem
    produto          na lista de Adicionar Produto, toca em Adicionar só no produto do vídeo
                     do teste, achado pelo nome, e confere o nome na janela que abre
    conferir         confere na tela final que o produto anexado é o do vídeo (o toque em
                     Rascunhos faz essa conferência antes, sozinho)
    postar           toca em Postar na tela final, com o produto conferido de novo na hora
    print            manda um print da tela no privado do Rafael (nunca no log); print:postar
                     avisa que é a tela antes de postar
    legenda          compara a legenda da tela final com o título do passo titulo (só
                     tamanhos e códigos de caractere no log, nunca o texto), lida de três
                     jeitos: pela cópia do campo, pela acessibilidade e pelo retrato da tela;
                     legenda:TEXTO compara com o texto dado
    colar:TEXTO      troca o texto do campo com o cursor pelo texto, colando (Ctrl+V)
    copiado          diz se o que está copiado no celular é um link da Shopee e o tamanho
                     dele (o link nunca vai para o log): é como o robô pega o link do post
    caso             guarda o print e a forma da tela como um caso do casos_robo, cifrado, para
                     o Claude ver a imagem da tela (casos_robo.yml exportar), nunca no log;
                     caso:TEXTO diz o que é
    curso:primeira:N com uma aula de um curso aberta no Chrome, guarda o endereço dela no banco
                     como o do curso N (a posição na lista de Turmas, cursos_robo); curso
                     mostra, de cada curso, quantas aulas da lista foram vistas e quantas
                     esperam a conferência (só números no log); curso:abrir:N abre o curso N
                     pelo endereço (a aula em que o site parou), e curso:proximo, a seguinte à
                     aberta, e dizem se a aula tem vídeo, o estado dele e se o play está na
                     tela (com o celular mudo também de dia, como no midia:tocar);
                     curso:lista:N lê da aba Módulos a lista das aulas do curso N, na ordem, e
                     a guarda no mapa (os nomes só no banco; no log, só quantos módulos, aulas
                     e minutos); curso:tocar:N:K abre a aula K dessa lista pelo toque no nome
                     dela e guarda a tela como um caso; curso:gravar:N[:K] grava a aula K (sem
                     o K, a 1ª) como a noite grava, por até 10 min (o teste de dia)
    tela             só descreve a tela

ia, produto e conferir param a exploração quando o produto não bate, e avisam o Rafael
no privado, com o nome do produto (nunca no log): um produto errado no post rende ponto
de punição na Shopee.

O vídeo do teste sai da "Fonte dos Vídeos 🎞️" do painel da Shopee Vídeo, escolhido
como no modo assistente (o mais novo com arquivo e link ainda não mandado), e fica
guardado (chave CHAVE_TESTE): video, link e titulo usam sempre o mesmo, para o produto
curtido ser o do vídeo do rascunho. Só video:novo troca.

Nunca toca nos botões de comprar da página do produto (Compre agora, carrinho, chat), por
texto, id ou ponto. Em "Postar", só pelo passo postar: tocar e xy recusam, e o Claude só
dispara o postar depois do OK do Rafael no print da tela final. Nunca mexe
na Verificação (CAPTCHA) da Shopee: se ela aparece, antes ou depois de um passo, a
exploração para ali, e quem resolve é o Rafael, com a mão no celular ou pela tela do
celular, cujo link vai no privado dele (tela_android.py). Enquanto essa tela está
aberta, o explorar no celular nem começa.

Imprime a forma da tela, não o conteúdo, porque o log do Actions é público e a
tela mostra a conta do Rafael: palavra que não é de botão vira "…" e número
vira "#". Também nunca imprime os links.
Decisão do Rafael: DECISOES.md, Shopee Vídeo.
"""
import asyncio
import io
import json
import logging
import os
import re
import sys
import tempfile
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta

import android_virtual as av
import api_gemini
import apelacoes_shopee_video as apelacoes
import assistente_shopee_video as assistente
import avisar_rafael
import casos_robo
import celular_robo
import cliques_do_site
import cursos_robo
import db
import legendas
import registro_processos
import links_shopee
import replicas
import videos
from api_shopee import eh_video, link_para_converter, produto_do_link, tipo_de_link
from fuso import fuso_horario

PACOTE = av.PACOTE_SHOPEE
# Os apps que o passo abrir do explorar abre: a Shopee (abrir) e o Google Flow do teste da P229
# (abrir:flow), do jeito que ele está, para mapear as telas sem depender da tela inicial do celular.
# O Chrome abre como estava (a última aba): é onde o celular toca as aulas do curso que o robô grava (P288 3).
APPS_DO_EXPLORAR = {"": PACOTE, "flow": "com.google.android.apps.labs.whisk", "chrome": "com.android.chrome"}
PACOTE_SISTEMA = "com.android.systemui"
GALERIA = "/sdcard/DCIM/Camera"
CHAVE_PAINEL = "shopee_video"  # a mesma chave do painel_shopee_video
CHAVE_TESTE = "celular_robo_teste"
# Horas de Brasília (início, fim) em que uma rodada no celular pode começar, enquanto o
# Rafael não muda o Horário do Robô 🕗 no painel (chaves robo_inicio e robo_fim).
# Decisão do Rafael: DECISOES.md, Shopee Vídeo.
HORARIO_DAS_RODADAS = (8, 22)
LEGENDA_PRINT = "🤖 Robô da Shopee Vídeo: a tela antes de salvar o rascunho."
LEGENDA_PRINT_POSTAR = ("🤖 Robô da Shopee Vídeo: a tela antes de postar. Confira o vídeo, o título "
                        "e o produto: só posto com o seu OK.")
AVISO_SEM_PRODUTO = "🤖 Robô da Shopee Vídeo: nenhum produto foi adicionado ao vídeo."
# O começo do motivo do produto do vídeo que a lista de Minhas Curtidas não mostra, nem pela foto do
# 1º dela: o robô deixa esse vídeo voltar mais tarde (P216 1).
MOTIVO_FORA_DE_MINHAS_CURTIDAS = "o produto do vídeo não está na lista, nem pela foto do 1º"
# A lista de Minhas Curtidas sem nenhum produto na última chance (P18): o curtido agora que ainda não chegou à
# lista; com outros produtos nela, é o próprio anúncio que não entra (P225 1).
MOTIVO_DA_LISTA_VAZIA = "a lista não tem produto para conferir"
AVISO_COMENTARIO = ("💬 Robô da Shopee Vídeo: o comentário deste vídeo vem na próxima mensagem. Depois de "
                    "postar, curta o vídeo e comente com aquele texto (toque nele, copie e cole).")
# O vídeo com o produto do link que não é o do vídeo fica de lado, e o robô passa ao próximo (os
# horários e o Preparar 1 Agora, P133): o aviso não diz que parou, porque ele segue.
AVISO_IA = "🤖 Robô da Shopee Vídeo: a IA viu que o produto do link não é o produto do vídeo. Este vídeo fica de lado."
# O começo do motivo da conferência que viu outro produto: o robô procura o do vídeo (P158 2).
MOTIVO_OUTRO_PRODUTO = "a IA viu outro produto no vídeo"
# O produto com o logo de uma marca que o anúncio não diz (replicas.suspeita): como o de outro produto, o vídeo fica de lado, e outro
# anúncio não resolve, porque o que o vídeo mostra é a cópia.
MOTIVO_DE_REPLICA = "o produto tem o logo de uma marca que o anúncio não diz"
# O produto do link que não é o do vídeo: a IA diz qual é o do vídeo em palavras de busca, e o
# robô o procura na Shopee. Só a busca: o achado passa pela mesma conferência dupla com a foto do
# anúncio (ia_confere_produto). Escolha do Rafael (06/11, P158 2): DECISOES.md, Shopee Vídeo.
PROMPT_QUAL_PRODUTO = """Você ajuda um afiliado da Shopee a achar o produto que um vídeo mostra.
Assista ao vídeo inteiro e diga qual é o produto principal dele como alguém o buscaria na Shopee \
para achar exatamente esse produto: de 3 a 8 palavras em português, com o tipo do produto e o que o \
diferencia (formato, material, cor, desenho, a medida escrita), sem palavras de propaganda. Escreva \
a marca só se ela aparece no vídeo. Se o vídeo não mostra um produto claro, deixe a busca vazia.
Responda só com um JSON: {"busca": "as palavras de busca"}"""
PALAVRAS_NA_BUSCA = 12
AVISO_TELA_FINAL = ("🤖 Robô da Shopee Vídeo: na tela final, o produto anexado não é o do vídeo "
                    "(ou há produto a mais ou a menos). Não salvei nem postei; confira o celular.")
# O conhecimento da IA para numa data, e o modelo lançado depois dela parece "não existir": num
# vídeo de 13/11, a IA deixou de lado o celular de uma marca conhecida porque o modelo "ainda não
# foi lançado", e o vídeo mostrava o mesmo modelo do anúncio, com o nome escrito na tela; num de
# 15/11, porque o desenho do aparelho era "um conceito diferente dos modelos tradicionais" da
# marca, e era o modelo novo do anúncio. Vai em todos os pedidos que conferem o produto: a IA
# compara só o que o vídeo e o anúncio mostram, e a réplica fica com o Rafael na aprovação. Escolha
# dele (13/11, P217 1): DECISOES.md, Shopee Vídeo.
SO_O_QUE_SE_VE = ("Não use o que você sabe sobre lançamentos, datas, quais modelos existem ou como é o desenho dos "
                  "produtos de uma marca: o seu conhecimento para numa data e pode estar desatualizado, e um modelo "
                  "que você não conhece, ou com um desenho diferente do que você conhece da marca (que pareça um "
                  "conceito ou uma versão que não existe), pode ter sido lançado depois dela. Isso nunca é motivo "
                  "para dizer que não confere: compare só o que o vídeo e o anúncio mostram.")
PROMPT_PRODUTO_DO_VIDEO = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
O link que vai junto com o vídeo leva a este produto: "{nome}".
Assista ao vídeo inteiro e diga se o produto mostrado no vídeo é esse produto (o mesmo produto, \
ou pelo menos o mesmo tipo de produto: vídeo de vestido infantil com link de vestido infantil confere; \
vídeo de vestido com link de fibra de cabelo não confere). """ + SO_O_QUE_SE_VE + """
Responda só com um JSON: {{"confere": true ou false, "motivo": "uma frase curta"}}"""
# O anúncio que vende o produto em várias cores mostra as opções juntas na foto (lado a lado ou
# empilhadas) e vale pela cor do vídeo, não pelas outras que aparecem com ela: com a cor do vídeo
# entre as da foto, é a mesma cor (o comprador escolhe a cor no anúncio); só com outras cores,
# continua outra cor (P142 1). Vai em todos os pedidos à IA que conferem a cor. Num vídeo de
# 12/11, a IA deu como outra cor o anúncio vinculado pela criadora, vendido em várias cores com
# as do vídeo entre elas, e o vídeo foi pulado. Escolha do Rafael (12/11, P209 1): DECISOES.md,
# Shopee Vídeo.
VARIAS_CORES_NA_FOTO = ("Na foto com o produto em várias cores (as opções do anúncio, lado a lado ou empilhadas), "
                        "vale a cor do vídeo: se a cor do produto no vídeo (ou as cores, quando o vídeo mostra mais de "
                        "uma) está entre as da foto, é a mesma cor, e não outra cor nem variação; se não está, é outra "
                        "cor.")
# A IA que faz ou edita vídeos muda detalhes do produto sem ninguém pedir, e a Shopee dá como Produto Irrelevante também o
# vídeo com um detalhe pequeno trocado. A lista é a da Central de Ajuda do Afiliado ("Cuidados na geração de vídeos com
# Inteligência Artificial - Relevância do produto", lida em 23/12/2026). A luz e a câmera ficam de fora: mudam o jeito de
# ver o produto, e não ele. Vai em toda conferência com a foto do anúncio, também nas do Flow. Decisão do Claude pela
# P449 1 (23/12/2026): DECISOES.md, Shopee Vídeo.
DETALHES_QUE_A_IA_MUDA = (
    "A IA que faz ou edita vídeos muda detalhes do produto sem ninguém pedir, e a Shopee pune também por um detalhe "
    "pequeno. Confira um por um, no que aparece: o tom da cor; a estampa e os desenhos; o lugar do logotipo e das "
    "letras; o formato e a proporção de cada parte (alças, cabos, pés, tampas); os botões, os zíperes e as outras "
    "peças, quantas são e onde ficam; as costuras e o acabamento; a textura e o material. Um desses trocado já é "
    "outro produto. O que muda só pela luz, pelo ângulo, pelo foco ou pela qualidade da filmagem não conta, nem o "
    "que não aparece.")
# Com a foto do anúncio (a da API de afiliado), a IA compara o item, não só o tipo: a
# Shopee pune o "produto irrelevante" (24/10/2026) quando o anexado não é o do vídeo, e
# outra cor não confirma. Pedidos do Rafael (P13 e P19): DECISOES.md, Shopee Vídeo.
# A peça que muda o uso: a serra mármore de 23/12, num vídeo feito por IA, tinha o disco de dentes, de madeira, e o
# anúncio, o de cortar piso. Decisão do Claude pela P449 1 (23/12/2026): DECISOES.md, Shopee Vídeo.
PROMPT_PRODUTO_COM_FOTO = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
A imagem que vai junto com o vídeo é a foto do anúncio do produto do link: "{nome}".
A Shopee pune quando o produto anexado não é o produto mostrado no vídeo.
Assista ao vídeo inteiro, compare com a foto e diga se o vídeo mostra o mesmo produto do anúncio: \
o mesmo item, da mesma cor e estampa da foto. \
Outro produto do mesmo tipo com outro formato ou modelo, o mesmo produto em outra cor ou estampa, o mesmo \
corpo com outra peça que muda o que ele faz (o disco de uma serra, a lâmina, o bico: a IA que faz vídeos troca \
essas peças), só um acessório dele, ou um vídeo em que o produto da foto não aparece, não confere. """ \
    + DETALHES_QUE_A_IA_MUDA + " " \
    + VARIAS_CORES_NA_FOTO + " " \
    + SO_O_QUE_SE_VE + " " \
    + replicas.NO_PEDIDO + """
Responda só com um JSON: {{"confere": true ou false, "motivo": "uma frase curta, com o detalhe que mudou, se algum", \
"mudou": null quando confere; senão, uma destas palavras: "cor", "estampa", "modelo", "peça", "detalhe", "acessório", \
"não aparece" ou "outro produto", """ + replicas.NO_JSON + """}}"""
# O pedido da conferência em teste, com a foto do anúncio e o quadro do vídeo lado a lado: a amostra (amostras_da_conferencia) mostra o que
# a IA responde a ele ao lado do que está valendo, nos mesmos vídeos. None sem teste.
CONFERENCIA_EM_TESTE = """Você confere um vídeo de afiliado antes de ele ir para a Shopee Vídeo. A Shopee pune quando o produto do vídeo \
não é o mesmo item do anúncio: o de outro modelo, de outra cor ou com uma peça trocada não é o mesmo item.
Cada imagem põe lado a lado, à esquerda, a foto do anúncio "{nome}" e, à direita, um quadro do vídeo. Faça o jogo dos erros só com o \
produto, nunca com a pessoa, o cenário ou as letras postas por cima do vídeo:
- "partes": primeiro olhe o produto do anúncio e escolha de 4 a 8 partes que o definem (o formato do corpo, as faixas e os frisos, a \
tampa, a alça ou o cabo, os pés ou as rodas, os botões e as telas, a cor de cada parte, a estampa, o logotipo e as letras). De cada uma, \
"anuncio": como ela é à esquerda; "video": como ela é à direita, olhando de novo e descrevendo só o que se vê; e "igual": true, false ou \
null (não se vê bem num dos dois, ou só muda pela luz, pelo ângulo, pelo foco, pelo uso ou pela arrumação).
- "contagens": o que se repete no produto e dá para contar nos dois (botões, ventosas, anéis, gavetas, furos, faixas, peças).
- "outro_produto": true quando uma parte ou uma contagem mostra que não é o mesmo item; senão, false.
Quando o anúncio mostra mais de uma cor ou estampa, compare com a mais parecida: a cor que não está entre elas é diferente. Quando o nome \
ou a foto diz que há mais de um tamanho, a contagem de um deles é do mesmo item. No kit de peças do mesmo tipo, o vídeo de uma delas também.
Responda só com um JSON: {{"partes": [{{"parte": "...", "anuncio": "...", "video": "...", "igual": true}}], "contagens": [{{"o_que": \
"botões", "anuncio": 2, "video": 2}}], "outro_produto": false, "porque": "uma frase curta"}}"""
QUADROS_EM_TESTE, LARGURA_EM_TESTE = 8, 720
# O que mudou em cada recusa, para o checkup contar (só a palavra fixa): em 26/12/2026, a conferência recusou mais da metade dos
# vídeos do dia, e não havia como saber se pela cor, pelo modelo ou por engano da IA.
PROCESSO_DO_QUE_MUDOU = "conferência da IA: o que mudou"
O_QUE_MUDOU = ("cor", "estampa", "modelo", "peça", "detalhe", "acessório", "não aparece", "outro produto")
# A 2ª conferência são os quadros do vídeo ao lado da foto do anúncio: em 01/01/2027, em 36 vídeos da fonte, uns 12 de outro produto, a IA
# assistindo ao vídeo viu 4 deles, e comparando os quadros com a foto, os 12. O que ela acha diferente passa pela segunda olhada, que separa
# o que é do produto do que é da luz, do ângulo e da arrumação (apelacoes.comparar e segunda_olhada). DECISOES.md, Shopee Vídeo.
PROCESSO_DOS_QUADROS = "conferência da IA: quadros × foto"
# O anúncio de outra loja, na troca de loja e nos produtos a mais, vale quando é o mesmo
# produto do vídeo, mesmo com outra foto de capa (cada loja usa a sua): a capa do anúncio do
# post vai junto só para mostrar à IA qual é o produto do post. O Rafael confere no álbum das
# capas, onde a foto diferente vem marcada. Escolha dele (30/10, P102): DECISOES.md, Shopee Vídeo.
ROTULO_DA_CAPA = "Foto de capa do anúncio do post"
A_CAPA_PODE_SER_OUTRA = "A foto de capa pode ser outra (cada loja usa a sua): o que conta é o produto."
# Outra capacidade, tamanho ou medida é outro modelo: os números do nome e os escritos na foto
# contam (o Rafael recusou, em 31/10, uma air fryer de 12 L anexada como a de 17 L do vídeo).
# Pedido dele: DECISOES.md, Shopee Vídeo.
OUTRA_MEDIDA = ("com outra capacidade, tamanho ou medida (compare os números do nome e os escritos nas fotos, como "
                "litros, centímetros e polegadas: 12L e 17L são modelos diferentes)")
# Outro sabor, fragrância ou composição, e o kit com itens que o vídeo não mostra, são outro
# produto: a Política de Relevância de Produto da Shopee Vídeo (enviada pelo Rafael em vídeo em
# 31/10) dá como irrelevante o chocolate ao leite no lugar do amargo e o perfume floral no
# lugar do amadeirado da mesma marca, e pede que todos os itens de um kit apareçam no vídeo.
# DECISOES.md, Shopee Vídeo.
OUTRA_VERSAO = ("com outro sabor, fragrância ou composição (compare o nome do anúncio com o que o vídeo mostra e "
                "fala: chocolate ao leite e amargo, perfume floral e amadeirado são produtos diferentes), um kit "
                "com itens que não aparecem no vídeo")
# O que se vê do produto conta mais que o nome do anúncio: a mesma marca, o mesmo painel (os
# botões e as telas) e o mesmo desenho. O Rafael recusou, em 31/10, uma air fryer de outra
# marca, com muito mais botões e outro desenho, que a IA tinha dado como a mesma. A IA
# descreve o produto do vídeo e o que difere em cada anúncio antes de decidir. Pedido dele:
# DECISOES.md, Shopee Vídeo.
DETALHES_QUE_SE_VEEM = ("Compare os detalhes do produto que se veem no vídeo e em cada foto (não o fundo nem a "
                        "arrumação da foto): a marca ou o logotipo, o painel e os controles (quantos botões, telas e "
                        "botões giratórios, e onde ficam), o formato e o desenho do corpo (alças, tampas, janelas, "
                        "pés, cantos) e as cores. Basta um desses diferente para não ser o mesmo produto, mesmo que o "
                        "nome do anúncio pareça o mesmo.")
# Nos produtos a mais, a cor diferente não tira o anúncio: o mesmo produto em outra cor ou
# estampa é uma variação (outra_cor), que vai com a foto dele na miniatura (pedido do Rafael de
# 02/11). Com o "basta um diferente" valendo também para a cor, a IA recusava a mesma garrafa em
# outras cores, e a foto com as cores do anúncio lado a lado não é um kit (vídeo do Rafael das
# 21:58 de 02/11). Na troca do produto do post, a cor continua tendo de ser a mesma
# (DETALHES_QUE_SE_VEEM). DECISOES.md, Shopee Vídeo.
DETALHES_DOS_PRODUTOS_A_MAIS = (
    "Compare os detalhes do produto que se veem no vídeo e em cada foto (não o fundo nem a arrumação da foto): a "
    "marca ou o logotipo, o painel e os controles (quantos botões, telas e botões giratórios, e onde ficam) e o "
    "formato e o desenho do corpo (alças, tampas, janelas, pés, cantos). Basta um desses diferente para não ser o "
    "mesmo produto, mesmo que o nome do anúncio pareça o mesmo. A cor não entra nessa conta: o mesmo produto, com o "
    "mesmo formato e desenho, só que em outra cor ou estampa (também a cor da tampa ou de outra peça), é uma "
    "variação. A foto que mostra o produto em várias cores (as opções do anúncio) não é um kit: quem diz se é kit é "
    "o nome do anúncio.")
# Loja que vende imitação usa a foto da marca: num rascunho de 02/11 (o vídeo de uns fones de
# marca), a IA deu como o mesmo item um anúncio a mais com a foto da marca e só o número do
# modelo no nome, e o Rafael recusou o rascunho. Com a marca no produto do vídeo, o nome do
# anúncio tem de trazer o nome da marca, e o preço vai junto ao nome dos produtos a mais (o da
# marca muito mais barato é imitação). Pedido dele: DECISOES.md, Shopee Vídeo.
IMITACAO = ("Loja que vende imitação usa a foto da marca: quando o produto do vídeo é de uma marca (o logotipo ou "
            "o nome dela aparece no vídeo, na capa do post ou no nome do produto do vídeo), o anúncio de outra loja "
            "só é o mesmo produto se o nome dele traz o nome da marca; o número ou o nome genérico do modelo (como "
            "\"Pro 2\") não basta. Com a foto da marca e o nome sem ela, ou por muito menos que o preço do anúncio "
            "do post (quando o preço vai junto ao nome), é imitação: não é o mesmo produto.")
PROMPT_PRODUTO_COM_CAPA = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
Junto com o vídeo vão duas imagens, cada uma logo depois do seu nome: a foto de capa do anúncio do post (o produto \
do vídeo) e a foto do anúncio de outra loja que vai ser anexado: "{nome}".
A Shopee pune quando o produto anexado não é o produto mostrado no vídeo.
Assista ao vídeo inteiro e diga se ele mostra o mesmo produto do anúncio de outra loja: o mesmo item, da mesma \
marca e modelo, da mesma cor e estampa. {capa_pode_ser_outra} Outro produto do mesmo tipo com outro formato ou \
modelo, {outra_medida}, {outra_versao}, o mesmo produto em outra cor ou estampa, só um acessório dele, ou um \
vídeo em que o produto não aparece, não confere. Na dúvida, não. {detalhes} """ + VARIAS_CORES_NA_FOTO + """ \
{imitacao} """ + SO_O_QUE_SE_VE + """
Responda só com um JSON, nesta ordem: {{"produto_do_video": "a marca, o painel e o desenho do produto do vídeo", \
"diferencas": "o que o produto do anúncio de outra loja tem de diferente, ou nada", "confere": true ou false, \
"motivo": "uma frase curta"}}"""
# A última chance do anexar (P18): o recorte do 1º da lista de Minhas Curtidas (a foto
# pequena, o nome e o preço) com o vídeo. Mesma régua da foto do anúncio, com a mesma cor
# (P19). Escolhas do Rafael: DECISOES.md, Shopee Vídeo.
PROMPT_ITEM_DA_LISTA = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
A imagem que vai junto com o vídeo é o produto que vai ser anexado a ele, recortado da lista de \
produtos curtidos (a foto pequena, o nome e o preço).
A Shopee pune quando o produto anexado não é o produto mostrado no vídeo.
Assista ao vídeo inteiro, compare com a imagem e diga se o vídeo mostra o mesmo produto: o mesmo \
item, da mesma cor e estampa. Outro produto do mesmo tipo, outro modelo, o mesmo produto em outra \
cor, só um acessório dele, ou um vídeo em que o produto da imagem não aparece, não confere. \
""" + VARIAS_CORES_NA_FOTO + " " + SO_O_QUE_SE_VE + """
Responda só com um JSON: {"confere": true ou false, "motivo": "uma frase curta"}"""
# Os produtos a mais (P59): as fotos dos anúncios achados pela busca pela foto, de uma vez,
# com o vídeo e a capa do anúncio do post. A mesma régua da foto do anúncio: o mesmo item, da
# mesma marca e modelo (P67); a foto de capa pode ser outra (P102). O mesmo modelo em outra cor
# ou estampa volta à parte, como variação (outra_cor): ele só vai no post com a foto dele na
# miniatura que troca, como no Ver Produtos (pedido do Rafael, 02/11, no vídeo do fone de
# outra cor que a IA recusou). Escolhas do Rafael: DECISOES.md, Shopee Vídeo.
PROMPT_ITENS_IGUAIS = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
O produto do vídeo é "{nome}". Junto com o vídeo vão, primeiro, a foto de capa do anúncio do post (o produto do \
vídeo) e, depois, as fotos de anúncios de outras lojas, cada uma logo depois do número, do nome e do preço do \
anúncio.
A Shopee pune quando o produto anexado não é o produto mostrado no vídeo.
Assista ao vídeo inteiro, compare com cada foto e diga quais anúncios são o mesmo produto do vídeo: o mesmo item, \
da mesma marca e modelo, da mesma cor e estampa. {capa_pode_ser_outra} O mesmo item, da mesma marca e modelo, só \
que em outra cor ou estampa, é uma variação: ponha o número dele em "outra_cor", e não em "iguais". Outro \
produto do mesmo tipo, de outra marca, com outro formato ou modelo, {outra_medida}, {outra_versao}, outra \
quantidade no kit, só um acessório dele, ou um anúncio cujo produto não aparece no vídeo, não é o mesmo produto \
nem variação. Na dúvida, não é. {detalhes} """ + VARIAS_CORES_NA_FOTO + """ {imitacao} """ + SO_O_QUE_SE_VE + """
Responda só com um JSON, nesta ordem: {{"produto_do_video": "a marca, o painel e o desenho do produto do vídeo", \
"diferencas": "para cada anúncio, o número e o que o produto dele tem de diferente do produto do vídeo", \
"iguais": [os números dos anúncios que são o mesmo produto, da mesma cor], "outra_cor": [os números dos \
anúncios do mesmo produto em outra cor ou estampa], "motivo": "uma frase curta"}}"""
# Os produtos que a criadora vinculou ao vídeo (Ver Produtos): a IA vê a foto da página de cada
# um no app. O mesmo modelo em outra cor ou estampa entra como variação, e a foto dele vai na
# miniatura que troca (P103); outro produto fica de fora. Pedido do Rafael (01/11, depois de um
# produto de outra cor num post de Ver Produtos): DECISOES.md, Shopee Vídeo.
PROMPT_PRODUTO_DO_CRIADOR = """Você confere um vídeo de afiliado da Shopee antes de ele ir para a Shopee Vídeo.
A imagem que vai junto com o vídeo é a página, no app, de um produto que a criadora do vídeo vinculou a ele: \
"{nome}". A foto do produto fica no alto da imagem.
A Shopee pune quando o produto anexado não é o produto mostrado no vídeo.
Assista ao vídeo inteiro, compare com a foto e diga se o vídeo mostra esse produto: o mesmo item, da mesma marca e \
modelo. O mesmo modelo em outra cor ou estampa é uma variação: confere, com "outra_cor": true. Outro produto do \
mesmo tipo, de outra marca, com outro formato ou modelo, {outra_medida}, {outra_versao}, só um acessório dele, ou \
um produto que não aparece no vídeo, não confere. Na dúvida, não confere.
Compare os detalhes do produto que se veem no vídeo e na foto, não o fundo nem a arrumação da foto: a marca ou o \
logotipo, o painel e os controles, e o formato e o desenho do corpo. """ + VARIAS_CORES_NA_FOTO + " " \
    + SO_O_QUE_SE_VE + " " + replicas.NO_PEDIDO + """
Responda só com um JSON: {{"confere": true ou false, "outra_cor": true ou false, "motivo": "uma frase curta", """ \
    + replicas.NO_JSON + """}}"""
# Na página do produto (HalfPdpActivity), a foto do anúncio fica no quadro dela (imageProduct, ou
# o player viewPDPVideoPlayer quando o 1º item do anúncio é um vídeo), abaixo da barra de cima da
# página (os botões buttonActionBar..., por cima da foto). Embaixo do quadro vêm as "N Variações
# Disponíveis", o contador da oferta e a linha do preço, a do coração (buttonItemLike), que ficam
# de fora (Motorola, 02/11/2026). Sem o quadro, o recorte para um pouco acima da linha do preço;
# mais baixo que ALTURA_MINIMA_DA_FOTO, vai o print inteiro.
QUADRO_DA_FOTO = ("imageProduct", "viewPDPVideoPlayer")
FOLGA_DA_FOTO_DA_PAGINA = 20
ALTURA_MINIMA_DA_FOTO = 300
LINHA_DO_PRECO = ("buttonItemLike", "buttonItemLiked", "labelSoldCount")
# O aviso da página do produto de loja de férias (loja_de_ferias).
AVISO_DE_FERIAS = "está de férias"
# O link do produto sem estoque abre, no lugar da página, um cartão pequeno dele com "Esgotado" em cima da foto e uma lista de
# parecidos embaixo (esgotado; visto no app em 25/12/2026, no ensaio do caminho).
AVISO_DE_ESGOTADO = "esgotado"
PRODUTO_ESGOTADO = "o produto do link está esgotado: nada tocado"
# A foto do anúncio tem até isto de tamanho (bytes); maior que isso, a conferência segue só pelo nome.
TAMANHO_MAXIMO_DA_FOTO = 5 * 1024 * 1024
AVISO_JANELA_ERRADA = ("🤖 Robô da Shopee Vídeo: a janela de editar o nome aberta no celular é de outro "
                       "produto, não do produto do vídeo. Parei sem tocar em Feito; confira o celular.")
# Quantas vezes o passo produto rola a lista de Minhas Curtidas atrás do produto do vídeo
# (para antes, no fim da lista). O já curtido de outro dia o curtir descurte e curte de novo,
# para ficar em 1º; a rolagem funda cobre o toque que não pegou.
ROLAGENS_DO_PRODUTO = 8
# Segundos que a lista de Minhas Curtidas tem para carregar antes da busca do produto.
ESPERA_DA_LISTA = 9
# O curtido agora pode demorar minutos a chegar a Minhas Curtidas do Adicionar Produto: no
# Motorola, em 07/11/2026, o produto curtido às 13:15 não estava nela às 13:19 (o 1º era o
# curtido antes dele), e estava em Meus favoritos, de Criadores & Afiliados. Sem ele no topo,
# o produto do vídeo espera cada uma destas pausas (segundos) e lê a lista de novo, trocando a
# ordem (Relevância e de volta a Mais Recente), antes de rolar a lista e da última chance.
ESPERAS_PARA_REABRIR_A_LISTA = (0, 30, 60)
ORDEM_PARA_REABRIR, ORDEM_DA_LISTA = "Relevância", "Mais Recente"
# A lista do Adicionar Produto que o app não carrega: a tela "Erro de Carregamento", com o botão
# Atualizar do próprio app. Em 13/11/2026, às 17:57, a 3ª leitura de novo da lista caiu nela, e a última
# chance ficou sem o 1º da lista para a IA conferir (o registro dizia "0 na lista"). O robô toca no
# Atualizar, como uma pessoa, até VEZES_DO_ATUALIZAR vezes, e o registro diz se a lista voltou.
ERRO_DE_CARREGAMENTO, BOTAO_ATUALIZAR = "Erro de Carregamento", "Atualizar"
VEZES_DO_ATUALIZAR = 2
PROCESSO_DO_ANEXAR = "anexar o produto"
ERRO_NA_LISTA = "Erro de Carregamento na lista"
# Quantas vezes o passo curtir rola a página completa do produto atrás do coração.
ROLAGENS_DO_CORACAO = 2
# Quantas vezes a IA confere o produto do link com o vídeo: ela já recusou um vídeo que
# tinha aceitado antes, então só segue com todas as respostas confirmando.
VEZES_DA_IA = 2
SEGUNDOS_DA_PAGINA = 8
# Nome cortado na lista só vale como o mesmo produto a partir deste tamanho.
TAMANHO_MINIMO_DO_NOME = 15
# Os curtidos agora ficam em cima em Minhas Curtidas → Mais Recente, e o app pode mostrar o
# nome de outro jeito que a API (24/10/2026: o curtido estava em 1º, com 0% das palavras do
# nome da API): no topo, vale o nome com esta parte das palavras. Escolha do Rafael (P18).
PARECIDO_NO_TOPO = 80
# Elemento de outro app até este tamanho (px) é coisa flutuante, como a bolinha da Motorola.
LADO_MAXIMO_FLUTUANTE = 400
NOME_NA_GALERIA = "autoral_shopee_video.mp4"
# A foto do anúncio na galeria, para a busca pela foto que o Rafael mostrou em vídeo
# (28/10/2026): a extensão sai dos bytes, porque a galeria do Android reconhece a foto por ela.
# O nome começa assim e leva a hora: com o mesmo nome toda vez, a galeria e o app ficavam com
# a imagem da busca anterior e buscavam por ela (29/10: óculos de sol na de um liquidificador).
NOME_DA_FOTO = "busca_pela_foto"
EXTENSOES_DA_FOTO = (("jpg", b"\xff\xd8\xff"), ("png", b"\x89PNG"))
SEGUNDOS_DEPOIS_DO_PASSO = 3
# O arrasto devagar, como um dedo: rápido demais, o app toma por um toque ou um deslize, e a
# fileira dos produtos da tela final rola sem embalo (produtos_na_fileira).
SEGUNDOS_DO_ARRASTO = 1.0
# Os passos do gesto de dois dedos (uns 5 ms cada): devagar como os dedos de uma pessoa.
PASSOS_DOS_DEDOS = 100
MAXIMO_ESPERA = 60
MAXIMO_LINHAS = 150
# Quantos vídeos da fonte, ainda não usados, o video:link-de-video olha (cada um segue o
# link pela rede).
CANDIDATOS_DE_VIDEO = 60
# Teclas do Android para selecionar tudo, copiar e colar no campo em foco (Ctrl+A, C, V).
CTRL = 0x1000
TECLA_A, TECLA_C, TECLA_V = 29, 31, 50

# Palavras que aparecem nos botões e menus do app. Só elas saem no log como estão;
# o resto (nome da conta, nome de produto, comentário) vira "…".
PALAVRAS_DA_TELA = frozenset("""
    a o as os e ou de da do das dos em no na nos nas ao à com sem por para até um uma
    eu início inicio oficiais live lives vídeo vídeos video videos notificações para você
    criadores criador afiliados afiliado perfil shopee shopeevi postar próximo próxima
    adicionar adicionado produto produtos minha minhas meu meus loja todos todas curtidas
    curtir curtido favoritos rascunho rascunhos ver mais menos selecionar selecione capa
    hashtag legenda galeria biblioteca álbum álbuns recentes recente permitir cancelar ok
    fechar pular agora não sim relevância destaque preço pesquisar pesquisa buscar taxa
    comissão comprar cupom salvar dispositivo rótulo conteúdo gerado ia compartilhar
    automaticamente reutilização permitir efeitos efeito filtros filtro música texto
    captions figurinha figurinhas cortar voltar concluir confirmar continuar enviar seguir
    seguindo seguidores comentário comentários comentar vitrine amostras link conversão
    indique amigo central ajuda vivo editar gerenciar evento centro câmera camera gravar
    carregar fotos foto mencionados oferta melhor frete grátis entrar sair conta
    configurações acesso acessar arquivos mídia permissão durante uso app apenas desta vez
    sempre nunca atualizar atualização depois tarde entendi anterior aplicar pronto feito
    publicar publicado sucesso falhou tentar novamente salvo salva duração segundos
    minutos máximo mínimo escolha toque aqui novo nova criar categoria categorias também
    pode gostar opções detalhes sobre pedido pedidos pagar avaliar compras carteira
    histórico serviços financeiros atividades visto recentemente suporte moedas cupons
    ganhos comissões relatório upload duet costurar adesivos clipes tudo caminho envio
    postagem postagens publicação publicações modelo modelos ir lojas tela telas
    post next done cancel save draft drafts gallery album photos videos add product products
    excluir excluído excluídos apagar apagado deletar remover descartar copiar copiado
    fixado fixados fixar desafixar alterações deseja certeza perder perdido perdidas isso
    este esta esse essa será serão editado edição editando manter selecionado
    selecionados item itens tem mil parado parada erro achei consegui ficou título titulo lista
    nenhum nenhuma celular desconectado pausado horário rodada aprovado recusado pulado
    preparando mostrou mudou marcou apareceu abriu
    share like liked comment comments more button icon options copy delete pin pinned
    verificação verificar segurança arraste arrastar deslize deslizar controle deslizante
    quebra-cabeça peça complete completar tente atualizar erro carregando aguarde rede
    conexão internet ops algo deu errado página encontrada negado bloqueado suspeita
    atividade incomum robô humano captcha verify slide puzzle
    está estão disponível disponíveis indisponível removido removida foi foram existe
    encontrado encontrados vinculado vinculados vinculou ainda há possui sendo
    exibido exibidos ocultado privado expirou expirado
    saúde violação violações violou infração infrações penalidade penalidades pontos punição
    punições irrelevante contrafeito propriedade intelectual direitos autorais diretrizes
    comunidade política políticas regras aviso avisos status apelação apelações apelar
    apelada apelado recorrido recorrida recurso recursos razão motivo bem-sucedido
    malsucedido rejeitado rejeitada aprovada análise revisão pendente decisão retorno
    aprender postado postada últimos dias banida banido temporariamente suspensão suspensa
    período reincidência identificado identificada correspondente apresentado evidências
    orientamos gerou ação seu sua deixe-nos saber poderá desempenho data
    responder respondeu respondendo resposta respostas comentou curtiu curtiram seguiu
    adicione escreva digite diga alguma coisa mencionou marcou hoje ontem dia horas hora
    minuto tradução traduzir ocultar mostrar fixo espectadores assistindo assistir ao vivo
    avatar user reply replies send close input add header item list view author follow
    following likes heart filled outline unlike unliked active inactive selected unselected
    state on off count number profile creator title description desc caption name
""".split())
NUMERO = re.compile(r"[\d.,%R$()+x×/:#-]*\d[\d.,%R$()+x×/:#-]*")
PONTUACAO = ".,:;!?()[]{}\"'«»“”‘’-–—/|+*·•"
# Id que é nome de código (buttonActionBarBack, tv_drafts_box) vai para o log; o resto
# vira "…": o app também usa como id o endereço da imagem do produto, e o log é público.
ID_DE_CODIGO = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


# Nas páginas do Chrome (o curso, P288 3), os nomes dos módulos e das aulas são do Rafael e não vão ao
# log público: lá só ficam as palavras de navegação do site; o resto vira "…".
PALAVRAS_DO_CHROME = frozenset("""
entrar sair meu perfil notificações continuar assistindo próximo próxima anterior voltar
módulo aula aulas assistir concluir concluída concluído
""".split())


def mascarar(texto, palavras=PALAVRAS_DA_TELA):
    """Forma do texto: palavras de botão e símbolos soltos (&, emoji) ficam, números viram # e o resto vira …"""
    partes = []
    for palavra in (texto or "").split():
        if palavra.strip(PONTUACAO).casefold() in palavras or not any(c.isalnum() for c in palavra):
            partes.append(palavra)
        elif NUMERO.fullmatch(palavra):
            partes.append(re.sub(r"\d+", "#", palavra))
        elif not partes or partes[-1] != "…":
            partes.append("…")
    return " ".join(partes)


def _limites(no):
    """(x1, y1, x2, y2) do elemento; None se ele não tem tamanho."""
    achado = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", no.get("bounds", ""))
    if not achado:
        return None
    x1, y1, x2, y2 = map(int, achado.groups())
    return (x1, y1, x2, y2) if x2 > x1 and y2 > y1 else None


def elementos(xml):
    """
    Elementos visíveis da tela que interessam: com texto, descrição, id ou que aceitam
    toque. As barras do Android (relógio, bateria, voltar) ficam de fora: só enchem o log.
    """
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return []
    achados = []
    for no in raiz.iter("node"):
        caixa = _limites(no)
        if not caixa or no.get("visible-to-user", "true") != "true" or no.get("package") == PACOTE_SISTEMA:
            continue
        texto, descricao = no.get("text", ""), no.get("content-desc", "")
        ident = no.get("resource-id", "").split(":id/")[-1]
        clicavel = no.get("clickable") == "true"
        if texto or descricao or ident or clicavel:
            achados.append({"texto": texto, "descricao": descricao, "id": ident, "clicavel": clicavel,
                            "classe": no.get("class", "").rsplit(".", 1)[-1], "caixa": caixa,
                            "marcado": no.get("checked") == "true", "pacote": no.get("package", ""),
                            "foco": no.get("focused") == "true", "senha": no.get("password") == "true"})
    return achados


def descrever(xml):
    """Linhas da tela para o log: centro, tipo, id, texto e descrição mascarados."""
    linhas = []
    for el in elementos(xml)[:MAXIMO_LINHAS]:
        x1, y1, x2, y2 = el["caixa"]
        partes = [f"({(x1 + x2) // 2},{(y1 + y2) // 2})", el["classe"] or "?"]
        palavras = PALAVRAS_DO_CHROME if el["pacote"] == cursos_robo.PACOTE_DO_CHROME else PALAVRAS_DA_TELA
        if el["id"]:
            partes.append(f"id={el['id'] if ID_DE_CODIGO.fullmatch(el['id']) else '…'}")
        if el.get("senha"):
            # O campo de senha (o login do curso, P288 3): nem os pontinhos, que dariam o tamanho dela.
            partes.append("[senha]")
        elif el["texto"]:
            partes.append(f'"{mascarar(el["texto"], palavras)}"')
        if el["descricao"]:
            partes.append(f'desc="{mascarar(el["descricao"], palavras)}"')
        if el["clicavel"]:
            partes.append("[toque]")
        if el["marcado"]:
            partes.append("[ligado]")
        linhas.append("  " + " ".join(partes))
    sobra = len(elementos(xml)) - MAXIMO_LINHAS
    if sobra > 0:
        linhas.append(f"  (+{sobra} elementos)")
    return linhas


def _normal(texto):
    return " ".join((texto or "").split()).casefold()


def achar(xml, alvo):
    """
    Centro do elemento com esse texto ou descrição: primeiro igual, depois começando
    assim, depois contendo. "@id" procura pelo id. None se não achou.
    """
    lista = elementos(xml)
    if alvo.startswith("@"):
        candidatos = [el for el in lista if el["id"] == alvo[1:]]
    else:
        procurado = _normal(alvo)
        candidatos = []
        for criterio in (str.__eq__, str.startswith, str.__contains__):
            candidatos = [el for el in lista
                          if any(criterio(_normal(el[campo]), procurado) for campo in ("texto", "descricao")
                                 if el[campo])]
            if candidatos:
                break
    if not candidatos:
        return None
    x1, y1, x2, y2 = candidatos[0]["caixa"]
    return (x1 + x2) // 2, (y1 + y2) // 2


def eh_verificacao(xml):
    """
    A Shopee está pedindo a Verificação (CAPTCHA) nesta tela? A página de um site no Chrome não conta: em 13/12/2026,
    às 18:35, a página de login de um curso guardado, com o aviso "protegido pelo reCAPTCHA" no rodapé, parou o explorar
    e mandou ao Rafael o aviso da Verificação da Shopee, sem nada para resolver.
    """
    return any("captcha" in f"{el['id']} {el['texto']}".casefold() or _normal(el["texto"]) == "verificação"
               for el in elementos(xml) if el["pacote"] != cursos_robo.PACOTE_DO_CHROME)


AVISO_VERIFICACAO = "\n== verificação na tela: parado; o Rafael resolve com a mão no celular"


# Botões que tocar e xy nunca tocam: o que publica o vídeo (só o passo postar chega nele) e
# os de comprar (Compre agora, carrinho e chat na página do produto; "Comprar com cupom"
# no player de um vídeo, visto no Motorola em 23/10/2026): todo texto que começa com
# "comprar" ou "compre". "Postar vídeo" não entra: só abre a câmera. Também o "Compartilhe
# para Ganhar" da página de afiliado do produto, a que abre da busca pela foto (vídeo do
# Rafael de 28/10/2026), no lugar do Compre Agora: no compartilhar, o robô só toca no Copiar link (o do
# post e o dos vídeos que ele comenta) e no Fixar e no Desfixar do próprio vídeo (P263 1). E o Promover,
# ao lado deles na folha do compartilhar do próprio vídeo, que pode cobrar (visto no Motorola em 20/11/2026).
# E os botões de Meus Cupons (Usar, Usar depois, Inserir código e Ganhe mais cupons) e o Usar Cupom dos detalhes de
# um cupom: a lista do cupom do dia e as Condições só são lidas (P313 1 e P360 1). Postar: DECISOES.md, Shopee Vídeo.
# O Adicionar Cupom da tela dos cupons cria um cupom (P265 1): o robô só escolhe um cupom que já está na lista.
TEXTOS_PROIBIDOS = frozenset({"postar", "compre agora", "comprar agora", "adicionar ao carrinho",
                              "compartilhe para ganhar", "promover", "adicionar cupom",
                              "usar", "usar depois", "inserir código", "ganhe mais cupons", "usar cupom"})
COMECOS_PROIBIDOS = ("comprar", "compre")
# Na lista dos mais vendidos da área de afiliado (P324 1), o coração e o compartilhar de cada produto também.
IDS_PROIBIDOS = frozenset({"btn_post", "buttonProductBuyNow", "buttonProductAddCart", "buttonProductChatNow",
                           "AN_component_IcLikeActiveIcLike_Img", "AN_component_IcShare_Img"})
RECUSA = "recusado: a exploração nunca toca em Postar nem nos botões de comprar (nem no Compartilhe para Ganhar)"
# No Google Flow, o explorar só toca no Gerar com "0 créditos de IA" na tela (a imagem do modo Imagem, que
# não gasta nada; P253 1): o que gasta crédito (o vídeo) só o robô gera, com tudo conferido antes.
RECUSA_DO_GERAR = "recusado: no Google Flow, o explorar só toca no Gerar com 0 créditos de IA na tela"


def texto_proibido(texto):
    """O texto é de um botão que o robô nunca toca (Postar ou de comprar)?"""
    normal = _normal(texto)
    return normal in TEXTOS_PROIBIDOS or any(normal == c or normal.startswith(c + " ") for c in COMECOS_PROIBIDOS)


def eh_alvo_proibido(alvo):
    """O alvo de um tocar (texto ou @id) é um dos botões proibidos?"""
    if alvo.startswith("@"):
        return alvo[1:] in IDS_PROIBIDOS
    return texto_proibido(alvo)


def proibido_no_ponto(xml, x, y):
    """Algum botão proibido cobre esse ponto da tela? Vale para o toque por texto e por xy."""
    for el in elementos(xml):
        x1, y1, x2, y2 = el["caixa"]
        if x1 <= x <= x2 and y1 <= y <= y2 and (
                el["id"] in IDS_PROIBIDOS or any(texto_proibido(el[campo]) for campo in ("texto", "descricao"))):
            return True
    return False


def gerar_com_custo(xml, x, y):
    """O toque cai no Gerar do Google Flow sem "0 créditos de IA" na tela (RECUSA_DO_GERAR)?"""
    import flow_shopee_video as flow
    no_gerar = any(el["pacote"] == APPS_DO_EXPLORAR["flow"] and el["descricao"] == "Gerar"
                   and el["caixa"][0] <= x <= el["caixa"][2] and el["caixa"][1] <= y <= el["caixa"][3]
                   for el in elementos(xml))
    return no_gerar and flow.custo_na_tela(xml) != 0


# O site do afiliado, no Chrome do Motorola, onde o Claude entrou pelo Google em 24/12/2026: só para olhar (a situação do
# cadastro e os relatórios que o app não tem). O que muda a conta ou o dinheiro nunca é tocado. Decisão do Rafael:
# DECISOES.md, Trabalho com o Claude.
SITE_DO_AFILIADO = "https://affiliate.shopee.com.br/"
PAGINA_DO_AFILIADO = re.compile(r"[a-z0-9_]{0,40}(/[a-z0-9_]{1,40}){0,3}")
MUDA_A_CONTA = frozenset({"editar", "salvar", "enviar", "alterar", "excluir", "remover", "sacar", "solicitar saque",
                          "solicitar pagamento", "vincular", "desvincular", "enviar para análise"})
RECUSA_DO_AFILIADO = "recusado: num site, o explorar só olha; o que edita, salva, envia ou saca nunca é tocado"


def abrir_o_site_do_afiliado(d, pagina):
    """A página do site do afiliado no Chrome, na guia do robô. (deu certo, o que dizer no log)."""
    pagina = (pagina or "").strip().strip("/")
    if not PAGINA_DO_AFILIADO.fullmatch(pagina):
        return False, "afiliado pede só o caminho da página (ex.: afiliado:report/click_report)"
    d.shell(["am", "start", "-a", "android.intent.action.VIEW", "-d", SITE_DO_AFILIADO + pagina,
             "-p", cursos_robo.PACOTE_DO_CHROME, "--es", "com.android.browser.application_id", cursos_robo.ABA_DO_ROBO])
    return True, "site do afiliado aberto no Chrome"


def muda_a_conta(xml, x, y):
    """O toque cai, numa página do Chrome, num botão que edita, salva, envia ou saca (MUDA_A_CONTA)?"""
    return any(el["pacote"] == cursos_robo.PACOTE_DO_CHROME
               and el["caixa"][0] <= x <= el["caixa"][2] and el["caixa"][1] <= y <= el["caixa"][3]
               and any(_normal(el[campo]) in MUDA_A_CONTA for campo in ("texto", "descricao") if el[campo])
               for el in elementos(xml))


def video_da_fonte(de_video=False):
    """
    {"id", "arquivo", "link", "nome"} do vídeo que o modo assistente mandaria agora,
    da fonte escolhida no painel; None sem nenhum. Com de_video=True, o mais novo cujo
    link abre um vídeo (Ver Produtos), fora o vídeo do teste de agora, para mapear esse
    caminho no celular.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    fonte = (db.ler_config(CHAVE_PAINEL, {}) or {}).get("fonte", assistente.FONTE_PADRAO)
    if not de_video:
        video = assistente.proximo_video(fonte)
        return dict(video, arquivo=os.path.abspath(video["arquivo"])) if video else None
    anterior = (db.ler_config(CHAVE_TESTE, {}) or {}).get("id")
    for id_unico, arquivo, link, legenda in assistente.candidatos_nao_usados(fonte)[:CANDIDATOS_DE_VIDEO]:
        # O de agora fica de fora: video:link-de-video de novo passa para o seguinte.
        if id_unico == anterior or not (link and arquivo and os.path.exists(arquivo)):
            continue
        if eh_video(asyncio.run(link_para_converter(link))):
            return {"id": id_unico, "arquivo": os.path.abspath(arquivo), "link": link,
                    "nome": legendas.nome_da_legenda(legenda)}
    return None


def video_do_teste(novo=False, de_video=False):
    """
    O vídeo do teste no celular: com novo=True (passo video:novo), escolhe na fonte e
    guarda; sem, devolve o guardado, enquanto o arquivo existir. None sem nenhum.
    de_video=True (passo video:link-de-video) escolhe um cujo link abre um vídeo.
    """
    guardado = db.ler_config(CHAVE_TESTE, {}) or {}
    if not novo and guardado.get("arquivo") and os.path.exists(guardado["arquivo"]):
        return guardado
    video = video_da_fonte(de_video)
    if video:
        db.salvar_config(CHAVE_TESTE, video)
    return video


# O campo de escrever é o EditText em foco. Com o teclado aberto, a janela dele também tem um nó em foco, e o
# d(focused=True) sem a classe pode achá-lo antes do campo: o set_text do uiautomator2 toca no meio dele (a tecla
# "g" do teclado do Motorola) e não escreve nada. Foi o que parou os comentários de 25/11/2026, às 04:22 e às 08:03
# ("gg" no campo e nada do texto); o nome do produto já escrevia só no EditText desde 24/11.
CLASSE_DO_CAMPO = "android.widget.EditText"


def editavel_em_foco(d):
    """O campo de escrever em foco (o EditText), nunca o nó em foco da janela do teclado."""
    return d(focused=True, className=CLASSE_DO_CAMPO)


def escrever(d, texto):
    """
    Escreve no campo com o cursor pela acessibilidade do Android (o set_text do EditText em
    foco, editavel_em_foco): o texto entra inteiro, com os emojis, no lugar do que havia no
    campo. Sem campo em foco, cai no send_keys.
    """
    campo = editavel_em_foco(d)
    if campo.exists:
        campo.set_text(texto)
    else:
        d.send_keys(texto)


def escrever_titulo(d, video):
    """Escreve o título da IA (prompt do Gem e diretrizes) no campo com o cursor. (ok, o que dizer no log)."""
    textos = asyncio.run(assistente.textos_do_video(video["arquivo"], video.get("nome") or ""))
    if textos and textos["violacao"]:
        return False, "a IA viu violação das diretrizes: título não escrito"
    if not textos or not textos["titulo"]:
        return False, "a IA não devolveu título"
    escrever(d, textos["titulo"])
    # O título fica guardado para a aprovação do rascunho mostrar o texto que está na
    # legenda, e o comentário (da mesma resposta da IA) para o passo comentario.
    db.salvar_config(CHAVE_TESTE, dict(video, titulo=textos["titulo"], comentario=textos.get("comentario") or ""))
    return True, f"título com {len(textos['titulo'])} caracteres"


def mandar_comentario(video):
    """
    Manda no privado do Rafael o lembrete de curtir e comentar à mão depois de postar
    (curtir e comentar nunca são automáticos, diretriz 9.1.1) e, numa mensagem só dele,
    o comentário da IA: emendado no lembrete, ficava difícil de copiar. O texto não vai
    para o log.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    comentario = (video.get("comentario") or "").strip()
    if not comentario:
        return False, "nenhum comentário guardado: o passo titulo vem antes"
    if not (avisar_rafael.mandar_texto(AVISO_COMENTARIO) and avisar_rafael.mandar_texto(comentario)):
        return False, "o Telegram recusou o comentário"
    return True, f"comentário com {len(comentario)} caracteres mandado no privado"


def _centro(el):
    x1, y1, x2, y2 = el["caixa"]
    return (x1 + x2) // 2, (y1 + y2) // 2


def _dentro(ponto, caixa):
    x1, y1, x2, y2 = caixa
    return x1 <= ponto[0] <= x2 and y1 <= ponto[1] <= y2


# O selo da loja (Full, Oficial, Indicado) antes do nome é uma imagem dentro do texto; na
# lista do Ver Produtos (29/10/2026) ela chega como um "0" colado na 1ª palavra ("0Tênis ..."),
# que nenhum anúncio da API tem: a busca pelo nome não achava o anúncio.
SELO_COLADO = re.compile(r"^\s*0+(?=[^\W\d_])")


def sem_o_selo_colado(texto):
    """O nome sem o "0" do selo da loja colado na 1ª palavra (o resto fica como está)."""
    return SELO_COLADO.sub("", texto or "")


def tem_o_selo_colado(texto):
    """O nome da tela veio com o "0" do selo da loja colado na 1ª palavra?"""
    return bool(SELO_COLADO.match(texto or ""))


def _nome_normal(texto):
    """
    O nome de produto para comparar: sem o "0" do selo da loja colado, sem caixa, com a
    mesma codificação dos acentos (NFKC) e com os sinais (colchete, traço, barra,
    reticências, emoji) como espaço. Um sinal a mais ou a menos não faz outro produto, e a
    palavra colada num sinal ("【oferta】kit") precisa contar como as palavras dela.
    """
    texto = unicodedata.normalize("NFKC", sem_o_selo_colado(texto)).casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in texto).split())


def mesmo_produto(texto, nome):
    """
    O texto da tela é o nome desse produto? Igual, ou um começa com o outro, porque a
    lista pode cortar o nome com reticências; o pedaço cortado precisa ser grande o
    bastante para não confundir dois produtos parecidos.
    """
    a, b = (_nome_normal(t) for t in (texto, nome))
    if not a or not b:
        return False
    curto, longo = sorted((a, b), key=len)
    return a == b or (len(curto) >= TAMANHO_MINIMO_DO_NOME and longo.startswith(curto))


def nome_na_pagina(texto, nome):
    """
    O texto da tela é o nome desse produto? O app pode pôr um pedaço curto antes do nome
    (o selo "Oficial", um número), na página do produto e nas listas: vale o nome
    começando numa das primeiras palavras, com a mesma régua de mesmo_produto. Usado em
    todo lugar em que o robô confere o nome na tela (página, Minhas Curtidas, janela de
    editar e tela final), para os quatro aceitarem o mesmo nome.
    """
    palavras = _nome_normal(texto).split()
    return any(mesmo_produto(" ".join(palavras[i:]), nome) for i in range(min(len(palavras), 4)))


def parecido_na_tela(xml, nome):
    """
    Quando o nome não é achado: o quanto o texto mais parecido da tela lembra o nome do
    produto, em números (o nome não sai daqui): (% das palavras do nome que estão nele,
    quantas palavras vêm antes do nome nele, ou -1 se o nome não começa em nenhuma).
    Diz se o produto estava na lista com outro nome ou se não estava.
    """
    return parecido_entre([el["texto"] for el in elementos(xml)], nome)


def parecido_entre(textos, nome):
    """O parecido_na_tela de uma lista de textos (ex.: os nomes anexados na tela final)."""
    return mais_parecido(textos, nome)[:2]


def mais_parecido(textos, nome):
    """
    O texto que mais lembra o nome do produto: (% das palavras do nome que estão nele,
    quantas palavras vêm antes do nome nele ou -1, o texto; "" quando nenhum serve).
    """
    # Palavras de 3 letras ou mais: "de", "a" e "e" estão em quase todo nome.
    alvo = {p for p in _nome_normal(nome).split() if len(p) >= 3}
    melhor = (0, -1, "")
    for texto in textos:
        normal = _nome_normal(texto)
        if len(normal) < TAMANHO_MINIMO_DO_NOME or not alvo:
            continue
        palavras = normal.split()
        comum = len(alvo & set(palavras)) * 100 // len(alvo)
        antes = next((i for i in range(len(palavras)) if mesmo_produto(" ".join(palavras[i:]), nome)), -1)
        melhor = max(melhor, (comum, antes, texto), key=lambda m: m[:2])
    return melhor


def diferenca_do_nome(texto, nome):
    """
    Onde o texto parecido difere do nome, só em números (o nome não sai daqui): as
    posições (1, 2...) das palavras do nome que faltam nele e quantas palavras dele não
    estão no nome. Diz se a diferença é um selo no começo, um corte no fim ou outro produto.
    """
    nome_palavras = _nome_normal(nome).split()
    palavras = _nome_normal(texto).split()
    faltam = [i + 1 for i, p in enumerate(nome_palavras) if p not in palavras]
    sobram = sum(1 for p in palavras if p not in nome_palavras)
    return faltam, sobram


def adicionar_do_produto(xml, nome):
    """
    O botão Adicionar do produto com esse nome na lista de Adicionar Produto; None se
    ele não está na tela. O botão certo é o único Adicionar dentro do menor bloco de
    toque que contém o nome: com mais de um, o bloco é a lista e o robô não adivinha.
    """
    lista = elementos(xml)
    botoes = [el for el in lista if _normal(el["texto"]) == "adicionar"]
    for el in lista:
        if nome_na_pagina(el["texto"], nome):
            botao = _adicionar_do_bloco(lista, botoes, el)
            if botao:
                return botao
    return None


def _adicionar_do_bloco(lista, botoes, el):
    """O único Adicionar do menor bloco de toque com esse texto; None se não há ou há mais de um."""
    return _bloco_do_adicionar(lista, botoes, el)[1]


def _bloco_do_adicionar(lista, botoes, el):
    """(o menor bloco de toque com esse texto, o único Adicionar dele); (None, None) sem ele."""
    blocos = sorted((b for b in lista if b["clicavel"] and _dentro(_centro(el), b["caixa"])),
                    key=lambda b: (b["caixa"][2] - b["caixa"][0]) * (b["caixa"][3] - b["caixa"][1]))
    for bloco in blocos:
        dentro = [bt for bt in botoes if _dentro(_centro(bt), bloco["caixa"])]
        if len(dentro) == 1:
            return bloco, dentro[0]
        if dentro:
            break
    return None, None


def produtos_da_lista(xml):
    """
    Os produtos na tela de Adicionar Produto, de cima para baixo: {"nome", "bloco", "botao"}.
    O nome é o primeiro texto do tamanho de um nome no bloco que tem um Adicionar só (o de
    baixo, "Taxa de comissão", é do mesmo produto); o já anexado ("Adicionado") fica de fora.
    """
    lista = elementos(xml)
    botoes = [el for el in lista if _normal(el["texto"]) == "adicionar"]
    produtos = []
    for el in sorted(lista, key=lambda el: el["caixa"][1]):
        if len(el["texto"].strip()) < TAMANHO_MINIMO_DO_NOME:
            continue
        bloco, botao = _bloco_do_adicionar(lista, botoes, el)
        if botao and all(p["bloco"]["caixa"] != bloco["caixa"] for p in produtos):
            produtos.append({"nome": el["texto"], "bloco": bloco, "botao": botao})
    return produtos


def nomes_da_lista(xml):
    """Os nomes dos produtos na tela de Adicionar Produto, de cima para baixo."""
    return [p["nome"] for p in produtos_da_lista(xml)]


def no_topo_pelo_nome(primeiros, nome):
    """
    Entre os primeiros da lista (os curtidos agora), o que tem o nome do produto: igual,
    cortado ou com PARECIDO_NO_TOPO% das palavras ou mais; o mais parecido, ou None.
    """
    candidatos = [(100 if nome_na_pagina(p["nome"], nome) else parecido_entre([p["nome"]], nome)[0], i)
                  for i, p in enumerate(primeiros)]
    comum, i = max(candidatos, key=lambda c: (c[0], -c[1]), default=(0, -1))
    return primeiros[i] if comum >= PARECIDO_NO_TOPO else None


def ponto_livre(botao, xml):
    """
    Ponto do botão que nenhum outro app cobre: a bolinha de dicas da Motorola fica em
    cima do Adicionar do 1º produto e pega o toque. O centro ou, coberto, as pontas;
    None se o botão todo está coberto. Só conta o que flutua (pequeno), não uma tela inteira.
    """
    x1, y1, x2, y2 = botao["caixa"]
    meio = (y1 + y2) // 2
    cobertas = [el["caixa"] for el in elementos(xml)
                if el["pacote"] and el["pacote"] != botao["pacote"]
                and el["caixa"][2] - el["caixa"][0] <= LADO_MAXIMO_FLUTUANTE
                and el["caixa"][3] - el["caixa"][1] <= LADO_MAXIMO_FLUTUANTE]
    for x in ((x1 + x2) // 2, x1 + (x2 - x1) // 5, x2 - (x2 - x1) // 5):
        if not any(_dentro((x, meio), caixa) for caixa in cobertas):
            return x, meio
    return None


def nome_do_produto(video):
    """
    Nome do produto do vídeo pela API de afiliado, a partir do link; "" quando o link não
    diz. Num link de vídeo (Ver Produtos), o nome vem da página do produto no celular e fica
    em video["produto"].
    """
    if (video or {}).get("produto"):
        return video["produto"]
    if not (video or {}).get("link"):
        return ""
    produtos, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
    return produtos[0]["nome"] if produtos else ""


def adicionar_produto(d, video, anexados=None, no_topo=1, rolar_a_lista=True, ultima_chance=True, avisar=True):
    """
    Anexa o produto do vídeo pela lista de Minhas Curtidas → Mais Recente, onde os curtidos
    agora ficam em cima (curtiu 2, são os 2 primeiros: no_topo). Escolha do Rafael (P18),
    nesta ordem:
    1. entre os no_topo primeiros, o que tem o nome do produto (igual, cortado ou com
       PARECIDO_NO_TOPO% das palavras): o app pode mostrar o nome de outro jeito que a API; sem
       ele, o topo de novo, com a lista lida outra vez depois de cada pausa de
       ESPERAS_PARA_REABRIR_A_LISTA (o curtido agora pode demorar a chegar à lista);
    2. o nome do produto mais embaixo, rolando a lista (o curtido de outro dia cujo
       descurtir não pegou fica lá); com a lista limpa (rolar_a_lista=False: a limpeza
       anterior deu certo), só o que está na tela, sem rolar (P27);
    3. última chance: o 1º da lista, se a IA conferir o recorte dele (foto, nome e preço)
       com o vídeo: o mesmo item, da mesma cor.
    Toca no Adicionar num ponto que a bolinha da Motorola não cobre e confere a janela
    "Editar nome do produto" pelo nome que a lista mostra. anexados (lista) recebe esse nome,
    que a tela final e o postar conferem. Sem achar: não segue e avisa no privado; o nome
    não vai para o log. Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    O produto a mais (P59) vai sem a última chance (ultima_chance=False: o 1º da lista pode
    ser outro produto a mais) e sem o aviso (avisar=False): o que não anexa só fica de fora.
    """
    nome = nome_do_produto(video)
    if not nome:
        avisar_rafael.mandar_texto(f"{AVISO_SEM_PRODUTO}\n\nO link do vídeo não diz qual é o produto.")
        return False, "o link não diz o produto do vídeo: nada adicionado (aviso no privado)"
    if janela_de_editar_aberta(elementos(d.dump_hierarchy())):
        # Um toque de antes (como o que fecha a bolinha da Motorola) já abriu um produto.
        ok, motivo = conferir_janela(d, nome, None)
        if ok and anexados is not None:
            anexados.append(nome)
        return ok, motivo
    esperar_a_lista(d)
    tela = atualizar_a_lista(d, d.dump_hierarchy())
    na_lista = produtos_da_lista(tela)
    topo = na_lista[:max(no_topo, 1)]
    escolhido = no_topo_pelo_nome(topo, nome)
    if escolhido:
        return _tocar_em_adicionar(d, tela, escolhido["botao"], escolhido["nome"], "no topo, pelo nome", anexados)
    # O curtido agora que ainda não chegou ao topo: a lista é lida de novo, depois de cada pausa.
    # O produto a mais (sem a última chance) não espera: o que não anexa só fica de fora.
    for vez, espera in enumerate(ESPERAS_PARA_REABRIR_A_LISTA if ultima_chance else (), 1):
        nova = reabrir_a_lista(d, espera)
        if not nova:
            break
        tela = nova
        na_lista = produtos_da_lista(tela)
        topo = na_lista[:max(no_topo, 1)]
        escolhido = no_topo_pelo_nome(topo, nome)
        registro_processos.registrar("shopee_video", "anexar o produto", "lista lida de novo",
                                     f"{vez}ª vez, {espera} s depois: "
                                     + ("o produto no topo" if escolhido else "ainda fora do topo")
                                     + ("; com o Erro de Carregamento" if com_erro_de_carregamento(tela) else ""),
                                     ok=None)
        if escolhido:
            return _tocar_em_adicionar(d, tela, escolhido["botao"], escolhido["nome"],
                                       f"no topo, pelo nome, com a lista lida de novo ({vez}ª vez)", anexados)
    melhor, anterior, rolagens, acabou = (0, -1, ""), None, 0, False
    primeiro = topo[0]["nome"] if topo else ""
    maximo = ROLAGENS_DO_PRODUTO if rolar_a_lista else 0
    for rolagem in range(maximo + 1):
        if rolagem:
            tela = d.dump_hierarchy()
        botao = adicionar_do_produto(tela, nome)
        if botao:
            return _tocar_em_adicionar(d, tela, botao, nome, f"pelo nome; {rolagens} rolada(s)", anexados)
        melhor = max(melhor, mais_parecido([el["texto"] for el in elementos(tela)], nome), key=lambda m: m[:2])
        textos = textos_longos(tela)
        if textos == anterior:
            # Rolou e a lista não mudou: chegou ao fim, o produto não está nela.
            acabou = True
            break
        anterior = textos
        if rolagem < maximo:
            rolar(d)
            rolagens += 1
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    # Para a próxima vez dar para saber a causa: o produto estava com outro nome, mais
    # embaixo do que o robô rolou, ou não estava (a lista acabou). O 1º da lista é o
    # curtido por último: parecido com o nome, é o produto com o nome mostrado de outro
    # jeito; diferente, o produto curtido não entrou na lista.
    # O registro guarda até 240 caracteres: o detalhe fica curto ("%" = das palavras do nome).
    # Quantos produtos a lista mostrou: com a lista limpa e o produto curtido agora, só ele
    # devia estar nela; vários, de antes, é a lista desatualizada (30/10/2026, às 05:40).
    comum, antes, texto = melhor
    diferenca = ""
    if texto and comum < 100:
        faltam, sobram = diferenca_do_nome(texto, nome)
        posicoes = ", ".join(f"{i}ª" for i in faltam[:3]) + ("…" if len(faltam) > 3 else "")
        diferenca = (f" (faltam a {posicoes}" if faltam else " (nenhuma falta") + f"; {sobram} a mais)"
    topo_txt = f"; o 1º da lista tem {parecido_entre([primeiro], nome)[0]}%" if primeiro else ""
    registro_processos.registrar("shopee_video", "anexar o produto", "nome não achado em Minhas Curtidas",
                                 f"{len(na_lista)} na lista; o mais parecido tem {comum}%" + diferenca
                                 + (f" e o nome começa depois de {antes} palavra(s)" if antes > 0 else "")
                                 + topo_txt
                                 + f"; {rolagens} rolada(s)" + ("; a lista acabou" if acabou else "")
                                 + ("" if rolar_a_lista else "; lista limpa")
                                 + ("; com o Erro de Carregamento" if com_erro_de_carregamento(tela) else ""), ok=None)
    if not ultima_chance:
        return False, "o produto a mais não está na lista: nada adicionado"
    ok, motivo = _pelo_primeiro_com_a_ia(d, video, rolagens, anexados)
    if ok:
        return ok, motivo
    registro_processos.registrar("shopee_video", "anexar o produto", "não anexado",
                                 "nem pelo nome nem pela foto do 1º da lista", ok=False)
    if avisar:
        avisar_rafael.mandar_texto(aviso_fora_de_minhas_curtidas(nome))
    # O começo escrito por inteiro (MOTIVO_FORA_DE_MINHAS_CURTIDAS): o investigar_robo lê no código a forma
    # dos motivos que pode mostrar no log público.
    return False, f"o produto do vídeo não está na lista, nem pela foto do 1º ({motivo}): nada adicionado (aviso no privado)"


def aviso_fora_de_minhas_curtidas(nome):
    """O aviso no privado do produto do vídeo que não entrou em Minhas Curtidas, nem pela foto do 1º da lista."""
    return (f"{AVISO_SEM_PRODUTO}\n\nO produto do vídeo não está em Minhas Curtidas, e a foto do 1º da lista não "
            f"confere com o vídeo: {nome}")


# Os sinais do nome do produto que o registro do anexar mostra, em rótulos fixos (o checkup é
# público; o nome nunca vai): os 2 produtos que o app não deixou na tela final depois do Feito em
# 07/11 (às 06:09 e às 16:46, sem aviso) tinham dois-pontos no nome; o anexado e o que não ficou
# dizem os sinais, para o checkup comparar.
SINAIS_DO_NOME = ((":", "dois-pontos"), ("'’", "apóstrofo"), ('"“”', "aspas"), ("/", "barra"), ("+", "sinal de mais"))
LETRAS_DO_NOME_LONGO = 100


def forma_do_nome(nome):
    """Os sinais do nome do produto (SINAIS_DO_NOME e o nome longo), como "; o nome com dois-pontos"; "" sem nenhum."""
    nome = str(nome or "")
    sinais = [rotulo for letras, rotulo in SINAIS_DO_NOME if any(letra in nome for letra in letras)]
    if len(nome) > LETRAS_DO_NOME_LONGO:
        sinais.append(f"mais de {LETRAS_DO_NOME_LONGO} letras")
    return f"; o nome com {', '.join(sinais)}" if sinais else ""


def _tocar_em_adicionar(d, tela, botao, nome_na_janela, como, anexados):
    """Toca no Adicionar fora da bolinha da Motorola e confere a janela pelo nome que ela deve mostrar."""
    ponto = ponto_livre(botao, tela)
    if not ponto:
        return False, "o Adicionar do produto está coberto por outro app: nada tocado"
    x, y = ponto
    if proibido_no_ponto(tela, x, y):
        return False, RECUSA
    d.click(x, y)
    ok, motivo = conferir_janela(d, nome_na_janela, ponto)
    if ok:
        registro_processos.registrar("shopee_video", "anexar o produto", "anexado", como + forma_do_nome(nome_na_janela),
                                     ok=True)
        if anexados is not None:
            anexados.append(nome_na_janela)
    return ok, motivo


def _pelo_primeiro_com_a_ia(d, video, rolagens, anexados):
    """
    A última chance do anexar (P18): volta ao alto da lista, recorta o 1º (foto, nome e
    preço) e a IA o compara com o vídeo; confirmado, ele é anexado. Devolve (ok, motivo).
    """
    for _ in range(rolagens):
        rolar(d, para_cima=True)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    tela = atualizar_a_lista(d, d.dump_hierarchy())
    primeiros = produtos_da_lista(tela)
    if not primeiros:
        return False, MOTIVO_DA_LISTA_VAZIA
    primeiro = primeiros[0]
    imagem = recorte_da_tela(d, primeiro["bloco"]["caixa"])
    if not imagem:
        return False, "sem o recorte do 1º da lista"
    ok, motivo = ia_confere_item(video, imagem)
    registro_processos.registrar("shopee_video", "conferência da IA (produto × vídeo)",
                                 "confere" if ok else "não confere", "o 1º da lista, pela foto", ok=ok)
    if not ok:
        return False, motivo
    return _tocar_em_adicionar(d, tela, primeiro["botao"], primeiro["nome"], "o 1º da lista, pela IA", anexados)


def foto_da_pagina_do_produto(d, xml):
    """
    A foto do produto na página dele no app (JPEG, bytes): o recorte do quadro da foto abaixo da
    barra de cima (sem o texto das variações nem o contador da oferta, que vêm embaixo dele), ou,
    sem o quadro, até a linha do preço, ou o print inteiro quando a página não mostra onde ela
    fica. É o anúncio exato que a criadora vinculou ao vídeo, para a IA conferir o item e a cor, e
    a foto que vai na miniatura quando ele é de outra cor. None quando o print não vem.
    """
    lista = elementos(xml)
    quadro = [el["caixa"][3] for el in lista if (el["id"] or "") in QUADRO_DA_FOTO]
    preco = [el["caixa"][1] for el in lista if (el["id"] or "") in LINHA_DO_PRECO]
    fim_da_foto = min(quadro) if quadro else min(preco) - FOLGA_DA_FOTO_DA_PAGINA if preco else None
    barra = [el["caixa"][3] for el in lista if (el["id"] or "").startswith("buttonActionBar")
             and (fim_da_foto is None or el["caixa"][3] < fim_da_foto)]
    try:
        imagem = d.screenshot()
        largura, altura = imagem.size
        cima = max(barra, default=0)
        baixo = altura if fim_da_foto is None else fim_da_foto
        caixa = (0, cima, largura, baixo) if baixo - cima >= ALTURA_MINIMA_DA_FOTO else (0, 0, largura, altura)
        saida = io.BytesIO()
        imagem.crop(caixa).convert("RGB").save(saida, format="JPEG", quality=88)
        return saida.getvalue()
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] A foto da página do produto não veio: {type(e).__name__}")
        return None


def ia_confere_do_criador(video, nome, foto, vistos=None):
    """
    Um produto que a criadora vinculou ao vídeo (Ver Produtos), pela foto da página dele no app
    (foto, bytes), VEZES_DA_IA vezes: (confere, outra cor, o que a IA disse). Confere só o
    confirmado em todas; é de outra cor quando alguma vez ela viu o mesmo modelo em outra cor ou
    estampa (a foto dele vai na miniatura). Sem o vídeo, sem a foto ou sem resposta, não confere.
    vistos (lista) recebe o que ela disse em cada vez. Pedido do Rafael (01/11): DECISOES.md,
    Shopee Vídeo.
    """
    if not (video or {}).get("arquivo") or not foto:
        return False, False, "sem o vídeo ou sem a foto da página do produto"
    prompt = PROMPT_PRODUTO_DO_CRIADOR.format(nome=nome, outra_medida=OUTRA_MEDIDA, outra_versao=OUTRA_VERSAO)
    outra_cor, motivo = False, ""
    for vez in range(1, VEZES_DA_IA + 1):
        dados = _json_da_ia(asyncio.run(api_gemini.analisar_video_gemini(
            video["arquivo"], prompt, imagens=[(foto, tipo_da_foto(foto))])))
        if not isinstance(dados, dict):
            return False, False, f"a IA não respondeu à conferência pela foto da página ({vez}ª vez)"
        motivo = str(dados.get("motivo") or "").strip()
        if vistos is not None:
            vistos.append(motivo)
        if dados.get("confere") is not True:
            return False, False, f"a IA viu outro produto no vídeo ({vez}ª vez)"
        if asyncio.run(replicas.suspeita(dados, nome, "", "produto do criador")):
            return False, False, MOTIVO_DE_REPLICA
        outra_cor = outra_cor or dados.get("outra_cor") is True
    return True, outra_cor, motivo


def recorte_da_tela(d, caixa):
    """A parte da tela dentro da caixa, em PNG (bytes); None quando o print não vem."""
    try:
        saida = io.BytesIO()
        d.screenshot().crop(caixa).save(saida, format="PNG")
        return saida.getvalue()
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] O recorte do produto não veio: {type(e).__name__}")
        return None


def ia_confere_item(video, imagem):
    """
    A IA compara o vídeo com o recorte do produto da lista, VEZES_DA_IA vezes; só confirma
    o mesmo item, da mesma cor. O que a IA diz não sai daqui (pode ter o nome do produto).
    """
    if not (video or {}).get("arquivo"):
        return False, "sem o arquivo do vídeo para a conferência pela foto"
    for vez in range(1, VEZES_DA_IA + 1):
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video["arquivo"], PROMPT_ITEM_DA_LISTA,
                                                                 imagens=[(imagem, "image/png")]))
        dados = _json_da_ia(resposta)
        if not isinstance(dados, dict):
            return False, f"a conferência pela foto não respondeu ({vez}ª vez)"
        if dados.get("confere") is not True:
            return False, f"a foto do 1º da lista não é o produto do vídeo ({vez}ª vez)"
    return True, f"a foto do 1º da lista confere com o vídeo {VEZES_DA_IA} vezes"


def tipo_da_foto(dados):
    """O tipo da foto (image/jpeg, image/png, image/webp) pela assinatura dos bytes; jpeg na dúvida."""
    return {"png": "image/png", "webp": "image/webp"}.get(extensao_da_foto(dados or b""), "image/jpeg")


def em_reais(preco):
    """O preço no jeito brasileiro (R$ 1.299,90), para a IA; "" sem um preço maior que zero."""
    try:
        valor = float(preco)
    except (TypeError, ValueError):
        return ""
    if not valor > 0:
        return ""
    return "R$ " + f"{valor:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _com_o_preco(rotulo, preco):
    """O rótulo da foto com o preço do anúncio entre parênteses, quando há (a regra da IMITACAO)."""
    reais = em_reais(preco)
    return f"{rotulo} ({reais})" if reais else rotulo


def ia_confere_iguais(video, nome, anuncios, capa=None, recusas=None, precos=(), preco_do_post=None,
                      outra_cor=None):
    """
    Quais anúncios de outras lojas são o mesmo item do vídeo (os produtos a mais, P59): a foto
    de capa pode ser outra (P102). anuncios = [(nome, foto em bytes)], capa = os bytes da capa
    do anúncio do post, que vai junto como o produto do post (a busca pela foto parte dela).
    precos (na ordem dos anuncios) e preco_do_post vão junto ao nome de cada foto: a imitação
    com a foto da marca costuma custar muito menos (IMITACAO).
    A IA vê o vídeo com a capa e todas as fotos de uma vez, cada uma depois do seu nome,
    VEZES_DA_IA vezes; fica só o confirmado em todas. Devolve (as posições confirmadas, em
    ordem, o que a IA disse da última vez), ou ([], o motivo fixo) quando falta o que
    conferir ou ela não responde.
    recusas (dict) recebe quantos ficaram de fora ("outro produto"), só para o registro
    (pedido do Rafael de 30/10, o que dificulta achar a causa vira registro). outra_cor (set)
    recebe as posições confirmadas que são o mesmo produto em outra cor ou estampa: a IA as
    deu como variação em alguma das vezes (pedido do Rafael de 02/11).
    """
    if not (video or {}).get("arquivo") or not anuncios:
        return [], "sem o vídeo ou sem anúncio para conferir"
    if not capa:
        return [], "sem a foto de capa do anúncio do post"
    precos = list(precos or ()) + [None] * len(anuncios)
    imagens = [(capa, tipo_da_foto(capa), _com_o_preco(ROTULO_DA_CAPA, preco_do_post))] + [
        (foto, tipo_da_foto(foto), _com_o_preco(f"Anúncio {i}: {nome_do_anuncio}", precos[i - 1]))
        for i, (nome_do_anuncio, foto) in enumerate(anuncios, 1)]
    prompt = PROMPT_ITENS_IGUAIS.format(nome=nome, capa_pode_ser_outra=A_CAPA_PODE_SER_OUTRA,
                                        outra_medida=OUTRA_MEDIDA, outra_versao=OUTRA_VERSAO,
                                        detalhes=DETALHES_DOS_PRODUTOS_A_MAIS, imitacao=IMITACAO)
    confirmados, de_outra_cor, motivo = set(range(1, len(anuncios) + 1)), set(), ""
    for vez in range(1, VEZES_DA_IA + 1):
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video["arquivo"], prompt, imagens=imagens))
        dados = _json_da_ia(resposta)
        if not isinstance(dados, dict) or not isinstance(dados.get("iguais"), list):
            return [], f"a IA não respondeu à conferência dos produtos a mais ({vez}ª vez)"
        iguais, variacoes = _numeros(dados["iguais"]), _numeros(dados.get("outra_cor"))
        # O dado como variação em alguma das vezes fica como variação: só vai com a foto na miniatura.
        confirmados &= iguais | variacoes
        de_outra_cor |= variacoes
        motivo = str(dados.get("motivo") or "").strip()
        if not confirmados:
            break
    if recusas is not None:
        recusas["outro produto"] = len(anuncios) - len(confirmados)
    if outra_cor is not None:
        outra_cor.update(numero - 1 for numero in confirmados & de_outra_cor)
    return sorted(numero - 1 for numero in confirmados), motivo


def _numeros(lista):
    """Os números inteiros de uma lista da resposta da IA; o que não é número fica de fora."""
    numeros = set()
    for numero in lista if isinstance(lista, list) else []:
        try:
            numeros.add(int(numero))
        except (TypeError, ValueError):
            continue
    return numeros


def _json_da_ia(resposta):
    """O JSON da resposta da IA (o primeiro {...}); None quando não há ou não abre."""
    achado = re.search(r"\{.*\}", resposta or "", re.S)
    try:
        return json.loads(achado.group(0)) if achado else None
    except ValueError:
        return None


def reabrir_a_lista(d, espera):
    """
    Lê Minhas Curtidas de novo depois de `espera` segundos: toca em Relevância e de volta em Mais
    Recente, e a lista vem outra vez. Devolve a tela com a lista nova, ou "" sem as duas ordens na
    tela (nada tocado nem esperado).
    """
    tela = d.dump_hierarchy()
    if not (achar(tela, ORDEM_PARA_REABRIR) and achar(tela, ORDEM_DA_LISTA)):
        return ""
    time.sleep(espera)
    for alvo in (ORDEM_PARA_REABRIR, ORDEM_DA_LISTA):
        tela = d.dump_hierarchy()
        ponto = achar(tela, alvo)
        if not ponto:
            return ""
        x, y = ponto
        if proibido_no_ponto(tela, x, y):
            return ""
        d.click(x, y)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    esperar_a_lista(d)
    return atualizar_a_lista(d, d.dump_hierarchy())


def com_erro_de_carregamento(xml):
    """A tela mostra o "Erro de Carregamento" do app (a lista do Adicionar Produto ou a dos cupons que não carregou)?"""
    return any(_normal(el["texto"]) == _normal(ERRO_DE_CARREGAMENTO) for el in elementos(xml))


def atualizar_a_lista(d, tela):
    """
    Na tela "Erro de Carregamento" (com_erro_de_carregamento), toca no Atualizar do app e espera a lista, até
    VEZES_DO_ATUALIZAR vezes, e anota se ela voltou. Devolve a tela de depois; sem o erro, a mesma tela.
    """
    vezes = 0
    while com_erro_de_carregamento(tela) and vezes < VEZES_DO_ATUALIZAR:
        ponto = achar(tela, BOTAO_ATUALIZAR)
        if not ponto:
            break
        x, y = ponto
        if proibido_no_ponto(tela, x, y):
            break
        d.click(x, y)
        vezes += 1
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        esperar_a_lista(d)
        tela = d.dump_hierarchy()
    if vezes:
        registro_processos.registrar("shopee_video", PROCESSO_DO_ANEXAR, ERRO_NA_LISTA,
                                     f"Atualizar tocado {vezes}x: "
                                     + ("continuou com o erro" if com_erro_de_carregamento(tela) else "a lista voltou"),
                                     ok=None)
    return tela


def esperar_a_lista(d):
    """A lista de Minhas Curtidas carrega pela rede: espera algum Adicionar aparecer."""
    for _ in range(ESPERA_DA_LISTA // 3):
        if any(_normal(el["texto"]) == "adicionar" for el in elementos(d.dump_hierarchy())):
            return
        time.sleep(3)


def textos_longos(xml):
    """Os textos do tamanho de um nome de produto: dizem se a lista mudou depois de rolar."""
    return frozenset(el["texto"] for el in elementos(xml) if len(el["texto"].strip()) >= TAMANHO_MINIMO_DO_NOME)


def janela_de_editar_aberta(lista):
    """A janela "Editar nome do produto" (a do Feito) está na tela?"""
    return any(_normal(el["texto"]) == "feito" for el in lista)


# --- O nome e o cupom do produto na janela do Adicionar (P265 1) ---
# A janela "Editar informações do produto" (ReactTransparentActivity_) que o Adicionar abre, como o Rafael gravou em
# 21/11: o campo Nome do produto (o EditText dela) começa vazio, com o nome do anúncio em cinza, e vazio vai o nome do
# anúncio; escrito, aceita de 10 a 255 letras (com menos, "N caracteres a mais necessários" logo embaixo). Mais
# abaixo, "Adicionar cupom" e o Selecionar Cupom, que abre a tela "Adicionar Cupom": sem cupom (o de hoje para
# afiliados), ela só convida a criar um ("Criar e adicionar cupom ao seu vídeo...") e mostra o botão Adicionar Cupom,
# que cria cupom e nunca se toca (TEXTOS_PROIBIDOS). O voltar dela leva de volta à janela, com o nome escrito.
ROTULO_DO_NOME = "nome do produto"
AVISO_DO_NOME_CURTO = "caracteres a mais necess"
# O nome com emoji o app recusa, com o aviso no mesmo lugar do de nome curto, e o Feito não fecha a janela (os
# rascunhos de 22/11 às 10:05 e às 10:25).
AVISO_DE_EMOJI = "emoji não permitido"
SELECIONAR_CUPOM = "selecionar cupom"
TITULO_DOS_CUPONS = "adicionar cupom"
SEM_CUPOM_PARA_ESCOLHER = "criar e adicionar cupom"


def campo_do_nome(lista):
    """O campo Nome do produto da janela do Adicionar (o EditText da Shopee logo abaixo do rótulo); None sem ele."""
    rotulo = next((el for el in lista if _normal(el["texto"]) == ROTULO_DO_NOME), None)
    campos = [el for el in lista if el["classe"] == "EditText" and el["pacote"] == PACOTE
              and (rotulo is None or el["caixa"][1] >= rotulo["caixa"][1])]
    return min(campos, key=lambda el: el["caixa"][1]) if campos else None


def nome_curto_na_janela(lista):
    """A janela avisa que o nome escrito tem menos letras que o mínimo do app ("N caracteres a mais necessários")?"""
    return any(AVISO_DO_NOME_CURTO in _normal(el["texto"]) for el in lista)


def emoji_no_nome_na_janela(lista):
    """A janela avisa que o nome escrito tem emoji, que o app não aceita ("Emoji não permitido")?"""
    return any(AVISO_DE_EMOJI in _normal(el["texto"]) for el in lista)


def mesmo_nome(na_tela, nome):
    """O campo mostra esse nome? Sem caixa, sem os sinais e os emojis (_nome_normal), igual e não vazio."""
    a, b = _nome_normal(na_tela), _nome_normal(nome)
    return bool(a) and a == b


def selecionar_cupom(lista):
    """O Selecionar Cupom da janela do produto, ou None."""
    return next((el for el in lista if _normal(el["texto"]) == SELECIONAR_CUPOM), None)


def na_lista_de_cupons(lista):
    """A tela é a dos cupons: o título Adicionar Cupom, sem o Feito nem o Nome do produto da janela do produto."""
    return (any(_normal(el["texto"]) == TITULO_DOS_CUPONS for el in lista) and not janela_de_editar_aberta(lista)
            and not any(_normal(el["texto"]) == ROTULO_DO_NOME for el in lista))


def sem_cupom_para_escolher(lista):
    """A tela dos cupons só convida a criar um (nenhum cupom na lista)?"""
    return any(SEM_CUPOM_PARA_ESCOLHER in _normal(el["texto"]) for el in lista)


# --- Meus Cupons: o cupom do dia exclusivo para vídeo (P313 1) ---
# A tela Meus Cupons (Eu → Minha carteira → Cupons), mapeada no Motorola em 26/11/2026, só lendo, na aba Todos: cada
# cupom é um cartão (sectionVoucherCard_N, com N o número do cupom), com o selo no alto ("EXCLUSIVO PARA VÍDEO" no que
# só vale na compra feita pelo vídeo; "TODAS AS LOJAS" nos outros), o título (labelVoucherDiscountMainHeader_N:
# "Cupom de Frete Grátis", "R$N de desconto"), a regra (labelVoucherDiscountSubHeader_N: "Sem valor mínimo",
# "Compras acima de R$N") e, embaixo, a validade: "Válido em: N horas" no lote que ainda não começou
# (labelVoucherStart_N), "Termina em: N horas" e "Válido até DD/MM/AAAA" no que já vale. Os pedaços vêm soltos na
# leitura da tela, ao lado do cartão: o que não tem o número no id é do cartão em que está, pela caixa. A tela só é
# lida: Usar, Usar depois, Inserir código e Ganhe mais cupons nunca se tocam (TEXTOS_PROIBIDOS), e o Histórico do
# alto também não.
TITULO_DE_MEUS_CUPONS = "meus cupons"
CARTAO_DO_CUPOM = "sectionVoucherCard_"
PEDACOS_DO_CUPOM = (("labelVoucherDiscountMainHeader_", "titulo"), ("labelVoucherDiscountSubHeader_", "regra"),
                    ("labelVoucherStart_", "validade"))
SELO_DO_VIDEO = "exclusivo para vídeo"
TITULO_DO_FRETE_GRATIS = "cupom de frete grátis"
SEM_VALOR_MINIMO = "sem valor mínimo"
VALIDADE_DO_CUPOM = re.compile(r"(?:(válido em|termina em):\s*(\d+)\s*(minuto|hora|dia)s?"
                               r"|válido até\s*(\d{1,2})/(\d{1,2})/(\d{4}))")
# O app arredonda para baixo o tempo que falta (em 26/11, o mesmo lote dizia "Válido em: 10 horas" às 13:06 e "8 horas"
# às 15:16): o lote que não começou conta a partir de uma unidade a mais, e o que termina, só até o tempo dito. Do lote
# que não começou, o fim ainda não aparece: ele conta por DURACAO_SEM_O_FIM depois do começo, até a leitura do dia
# seguinte dizer o fim.
DURACAO_SEM_O_FIM = timedelta(hours=12)
UNIDADES_DA_VALIDADE = {"minuto": timedelta(minutes=1), "hora": timedelta(hours=1), "dia": timedelta(days=1)}


def na_tela_de_meus_cupons(lista):
    """A tela é a Meus Cupons (o título dela no alto)."""
    return any(_normal(el["texto"]) == TITULO_DE_MEUS_CUPONS for el in lista)


def cartoes_de_cupom(lista):
    """
    Os cartões de cupom na tela, {N: {"selo", "titulo", "regra", "validade"}} (N, o número do cupom; os textos em
    minúsculas, como o _normal), só com os pedaços que aparecem: o cartão cortado na borda da tela vem pela metade, e a
    leitura depois de rolar completa.
    """
    caixas = {el["id"][len(CARTAO_DO_CUPOM):]: el["caixa"] for el in lista if el["id"].startswith(CARTAO_DO_CUPOM)}
    cartoes = {numero: {} for numero in caixas}
    for el in lista:
        texto = _normal(el["texto"])
        if not texto:
            continue
        do_id = next(((campo, el["id"][len(prefixo):]) for prefixo, campo in PEDACOS_DO_CUPOM
                      if el["id"].startswith(prefixo)), None)
        if do_id:
            campo, numero = do_id
        else:
            numero = next((n for n, caixa in caixas.items() if _dentro(_centro(el), caixa)), None)
            campo = "selo" if texto == SELO_DO_VIDEO else "validade" if VALIDADE_DO_CUPOM.fullmatch(texto) else None
        if campo and numero in cartoes:
            cartoes[numero].setdefault(campo, texto)
    return cartoes


# O cupom exclusivo para vídeo com valor e mínimo (P338 1): o título diz o desconto ("R$20 de desconto") e a regra, a
# compra mínima ("Compras acima de R$129"). O de porcentagem e o de desconto sem valor mínimo não são este.
DESCONTO_EM_REAIS = re.compile(r"r\$\s*(\d[\d.]*(?:,\d{1,2})?)\s*de desconto")
COMPRA_MINIMA = re.compile(r"compras acima de\s*r\$\s*(\d[\d.]*(?:,\d{1,2})?)")


def _reais_do_texto(numero):
    """O número em reais escrito no jeito brasileiro ("1.299,90") como float."""
    return float(numero.replace(".", "").replace(",", "."))


def desconto_e_minimo(cartao):
    """
    (desconto, compra mínima), em reais, do cartão do cupom com valor e mínimo (cartoes_de_cupom); None no de outro
    tipo (o frete grátis, o de porcentagem, o desconto sem valor mínimo).
    """
    desconto = DESCONTO_EM_REAIS.fullmatch(_normal(cartao.get("titulo") or ""))
    minimo = COMPRA_MINIMA.fullmatch(_normal(cartao.get("regra") or ""))
    if not desconto or not minimo:
        return None
    valores = _reais_do_texto(desconto.group(1)), _reais_do_texto(minimo.group(1))
    return valores if valores[0] > 0 and valores[1] > valores[0] else None


def janela_do_cupom(validade, lido_em):
    """
    (de, até), em datetime, em que o cupom vale, pela validade do cartão (cartoes_de_cupom) lida em lido_em: "válido
    em: N horas" começa daqui a N horas e mais uma e conta por DURACAO_SEM_O_FIM; "termina em: N horas" vale de agora
    até daqui a N horas; "válido até DD/MM/AAAA", de agora até o fim desse dia. None com a validade que o robô não
    conhece.
    """
    achado = VALIDADE_DO_CUPOM.fullmatch(_normal(validade))
    if not achado:
        return None
    tipo, quantos, unidade, dia, mes, ano = achado.groups()
    if tipo:
        tempo = int(quantos) * UNIDADES_DA_VALIDADE[unidade]
        if tipo == "termina em":
            return lido_em, lido_em + tempo
        comeco = lido_em + tempo + UNIDADES_DA_VALIDADE[unidade]
        return comeco, comeco + DURACAO_SEM_O_FIM
    try:
        fim = lido_em.replace(year=int(ano), month=int(mes), day=int(dia), hour=23, minute=59, second=59,
                              microsecond=0)
    except ValueError:
        return None
    return (lido_em, fim) if fim >= lido_em else None


# --- As Condições do cupom do vídeo com valor e mínimo (P360 1) ---
# Ao lado da validade, cada cartão de Meus Cupons tem o texto "Condições", que a leitura da tela dá como não clicável,
# mas cujo toque abre a página Detalhes do Cupom (mapeada no Motorola em 04/12/2026, só lendo): o cartão no alto e,
# numa rolagem, as seções Período de validade, Recompensa, Condições (os itens, numerados ou com marcador),
# Pagamento, Logística, Dispositivo e Termos de uso do cupom, com o botão Usar Cupom embaixo, que nunca se toca
# (TEXTOS_PROIBIDOS), nem o "Saiba mais" dos itens. A tecla voltar devolve a Meus Cupons na mesma altura da lista.
# Um item das Condições que limita os produtos, as lojas ou as categorias (RESTRICOES_DO_CUPOM: "produtos
# selecionados", "exceto a categoria...", "apenas para os produtos da campanha...") deixa o cupom restrito, e os
# textos falam dele sem o preço; "apenas usuários selecionados" fala de quem pode usar, não dos produtos. O aviso geral
# que a Shopee põe nos cupons ("Somente para produtos selecionados, alguns produtos são proibidos de promoções devido
# a regulamentações em seu país ou por serem produtos exclusivos para membros"; pela Central de Ajuda, todo cupom
# vale para o app todo, podendo haver restrições para determinados itens) fica à parte (AVISO_GERAL_DO_CUPOM) e não
# tira o preço (AVISO_GERAL_RESTRINGE: é o aviso de todo cupom). Escolhas do Rafael (04/12/2026, P360 1 e P361 1):
# DECISOES.md, Shopee Vídeo.
TITULO_DOS_DETALHES_DO_CUPOM = "detalhes do cupom"
ROTULO_DAS_CONDICOES = "condições"
SECOES_DOS_DETALHES_DO_CUPOM = ("período de validade", "recompensa", "condições", "pagamento", "logística",
                                "dispositivo", "termos de uso do cupom")
# O texto Condições do cartão inteiro na tela (32 px no Motorola): o cortado na borda da lista não se toca.
ALTURA_DAS_CONDICOES = 28
MARCADOR_DO_ITEM = re.compile(r"(?:\d{1,2}[.)]|[•·\-–])")
_NOMES_DA_RESTRICAO = r"(?:produtos?|itens|item|lojas?|categorias?|marcas?|vendedor(?:es)?)"
RESTRICOES_DO_CUPOM = tuple(re.compile(padrao) for padrao in (
    # "produtos selecionados", "lojas participantes", "categorias específicas", "itens elegíveis"
    rf"\b{_NOMES_DA_RESTRICAO}\s+(?:selecionad|participant|específic|determinad|elegív)",
    # "exceto a categoria...", "não é válido para os produtos...", "excluídos", com um produto, uma loja ou uma
    # categoria na mesma frase, antes ou depois
    rf"(?:\bexceto\b|\bexceç|excluíd|\bexclusão\b|não\s+(?:se\s+aplica|é\s+válid|são\s+válid|valem?\b|válid))"
    rf".*\b{_NOMES_DA_RESTRICAO}\b",
    rf"\b{_NOMES_DA_RESTRICAO}\b.*(?:\bexceto\b|excluíd"
    rf"|não\s+(?:se\s+aplica|é\s+válid|são\s+válid|valem?\b|participa))",
    # "apenas para os produtos da campanha", "somente na loja X"
    rf"\b(?:apenas|somente|só|exclusivamente)\s+(?:(?:para|em|n[oa]s?)\s+)?(?:(?:os|as|o|a)\s+)?{_NOMES_DA_RESTRICAO}"
    rf"\s+(?:d[aeo]s?\b|selecionad|participant|específic|indicad|listad)",
    # "válido para a categoria Casa", "válido na loja X"
    r"\bválid[oa]s?\s+(?:apenas\s+|somente\s+|só\s+)?(?:para|em|n[oa]s?)\s+(?:(?:os|as|o|a)\s+)?"
    r"(?:categorias?|lojas?|marcas?)\b",
))
AVISO_GERAL_DO_CUPOM = re.compile(r"(?:somente|apenas)\s+para\s+produtos\s+selecionados,?\s*alguns\s+produtos\s+são\s+"
                                  r"proibidos\s+de\s+promoç[^.]*\.?(?:\s*saiba\s+mais)?")
AVISO_GERAL_RESTRINGE = False


def ponto_das_condicoes(lista, numero):
    """
    O centro do texto Condições do cartão N de Meus Cupons (dentro da caixa do cartão e inteiro na tela); None sem ele.
    """
    caixa = next((el["caixa"] for el in lista if el["id"] == CARTAO_DO_CUPOM + numero), None)
    if not caixa:
        return None
    return next((_centro(el) for el in lista
                 if _normal(el["texto"]) == ROTULO_DAS_CONDICOES and _dentro(_centro(el), caixa)
                 and el["caixa"][3] - el["caixa"][1] >= ALTURA_DAS_CONDICOES), None)


def na_tela_dos_detalhes_do_cupom(lista):
    """A tela é a Detalhes do Cupom (o título dela no alto), a que o toque nas Condições de um cartão abre."""
    return any(_normal(el["texto"]) == TITULO_DOS_DETALHES_DO_CUPOM for el in lista)


def textos_dos_detalhes_do_cupom(lista):
    """
    Os textos da tela dos detalhes do cupom na ordem de leitura (de cima para baixo e da esquerda para a direita), em
    minúsculas, sem os vazios e sem os botões proibidos (o Usar Cupom, fora da rolagem).
    """
    textos = sorted((el["caixa"][1], el["caixa"][0], _normal(el["texto"])) for el in lista
                    if _normal(el["texto"]) and not texto_proibido(el["texto"]))
    return [texto for _, _, texto in textos]


def condicoes_do_cupom(textos):
    """
    Os itens da seção Condições, pelos textos dos detalhes do cupom (textos_dos_detalhes_do_cupom, os de cada tela
    juntados ao rolar), sem os números e os marcadores, e se a seção acabou (a seção seguinte aparece). ([], False) sem
    a seção.
    """
    itens, dentro = [], False
    for texto in textos:
        if texto in SECOES_DOS_DETALHES_DO_CUPOM:
            if dentro:
                return itens, True
            dentro = texto == ROTULO_DAS_CONDICOES
        elif dentro and not MARCADOR_DO_ITEM.fullmatch(texto):
            itens.append(texto)
    return itens, False


def restricao_do_cupom(itens):
    """
    O que as Condições (condicoes_do_cupom) dizem dos produtos: "restrito" com um item que limita os produtos, as
    lojas ou as categorias (RESTRICOES_DO_CUPOM); "aviso geral" só com o aviso geral da Shopee (AVISO_GERAL_DO_CUPOM);
    "" sem restrição.
    """
    aviso = False
    for item in itens:
        sem_o_aviso = AVISO_GERAL_DO_CUPOM.sub(" ", _normal(item))
        aviso = aviso or sem_o_aviso != _normal(item)
        if any(padrao.search(sem_o_aviso) for padrao in RESTRICOES_DO_CUPOM):
            return "restrito"
    return "aviso geral" if aviso else ""


def cupom_restrito(restricao):
    """O cupom com essa restrição (restricao_do_cupom) tira o preço com ele dos textos (P360 1)?"""
    return restricao == "restrito" or (restricao == "aviso geral" and AVISO_GERAL_RESTRINGE)


# A IA falou do cupom do vídeo no texto que escreveu (a chamada do vídeo e os comentários, do robô e do modo
# assistente)? O registro conta se ela usou o cupom pedido (P313 1 e P314 1).
PALAVRAS_DO_CUPOM = ("cupom", "frete")


def fala_do_cupom(texto):
    """O texto fala do cupom do vídeo (uma das PALAVRAS_DO_CUPOM)?"""
    normal = str(texto or "").casefold()
    return any(palavra in normal for palavra in PALAVRAS_DO_CUPOM)


# --- A lista dos mais vendidos da Shopee Vídeo (P324 1 e P325 1) ---
# A página MAIS VENDIDOS da área de afiliado (Eu → Criadores & Afiliados → Oferta → Mais Vendidos; no Motorola, em
# 28/11/2026): as abas Tendência e Mais Vendidos no alto; embaixo delas, a linha dos filtros (o período, "Mensal" ao
# abrir, com Diário, Semanal e Mensal; as categorias; o canal, "Todos canais" ao abrir, com Todos, Shopee Live, Shopee
# Vídeo e Mídia Social; e a faixa de preço), cada um com a lista de opções que abre embaixo dele; e os produtos, cada um
# com a posição ("Top" e o número nos 3 primeiros), a foto, o nome, os vendidos ("18,7mil Itens Vendidos"), o preço, a
# nota, a taxa de comissão e o coração e o compartilhar, que o robô nunca toca (IDS_PROIBIDOS). A cada vez que abre, a
# página volta aos filtros de quando abre.
ABAS_DOS_MAIS_VENDIDOS = ("tendência", "mais vendidos")
PERIODOS_DOS_MAIS_VENDIDOS = ("diário", "semanal", "mensal")
CANAIS_DOS_MAIS_VENDIDOS = ("todos canais", "todos", "shopee live", "shopee vídeo", "mídia social")
# A linha dos filtros fica até esta altura abaixo das abas; a lista de opções de um filtro abre mais embaixo, à
# esquerda da tela.
ALTURA_DA_LINHA_DOS_FILTROS = 150
OPCAO_DO_FILTRO_ATE_X = 300
# A foto e a posição de cada produto ficam à esquerda do nome.
COLUNA_DA_POSICAO = 380
VENDIDOS_DO_ITEM = re.compile(r"([\d.,]+)\s*(mil|mi)?\+?\s*itens vendidos")
PRECO_DO_ITEM = re.compile(r"r\$\s*([\d.]+(?:,\d+)?)")
NOTA_DO_ITEM = re.compile(r"\d[.,]\d")


def na_pagina_dos_mais_vendidos(lista):
    """A tela é a página dos mais vendidos da área de afiliado (as abas Tendência e Mais Vendidos)?"""
    textos = {_normal(el["texto"]) for el in lista}
    return all(aba in textos for aba in ABAS_DOS_MAIS_VENDIDOS)


def _linha_dos_filtros(lista):
    """Os elementos da linha dos filtros (logo abaixo das abas), ou [] sem as abas na tela."""
    abas = [el for el in lista if _normal(el["texto"]) in ABAS_DOS_MAIS_VENDIDOS]
    if not abas:
        return []
    embaixo = max(el["caixa"][3] for el in abas)
    return [el for el in lista if embaixo <= el["caixa"][1] <= embaixo + ALTURA_DA_LINHA_DOS_FILTROS and el["texto"]]


def aba_dos_mais_vendidos(lista, nome):
    """O centro da aba (Tendência ou Mais Vendidos) da página; None sem ela. Com a página rolada, o título repete o nome no alto."""
    abas = [el for el in lista if _normal(el["texto"]) == _normal(nome) and _normal(nome) in ABAS_DOS_MAIS_VENDIDOS]
    return _centro(max(abas, key=lambda el: el["caixa"][1])) if abas else None


def filtro_dos_mais_vendidos(lista, opcoes):
    """O rótulo do filtro (um das opcoes, em minúsculas) que a linha dos filtros mostra agora, ou ""."""
    return next((_normal(el["texto"]) for el in _linha_dos_filtros(lista) if _normal(el["texto"]) in opcoes), "")


def rotulo_do_filtro(lista, opcoes):
    """O centro do rótulo do filtro (o das opcoes) na linha dos filtros, para abrir a lista de opções dele; None sem."""
    rotulo = next((el for el in _linha_dos_filtros(lista) if _normal(el["texto"]) in opcoes), None)
    return _centro(rotulo) if rotulo else None


def opcao_do_filtro(lista, texto):
    """O centro da opção com esse texto na lista de opções aberta embaixo da linha dos filtros; None sem ela."""
    linha = _linha_dos_filtros(lista)
    if not linha:
        return None
    embaixo = max(el["caixa"][3] for el in linha)
    opcao = next((el for el in lista if _normal(el["texto"]) == _normal(texto) and el["caixa"][1] > embaixo
                  and el["caixa"][0] < OPCAO_DO_FILTRO_ATE_X), None)
    return _centro(opcao) if opcao else None


def itens_dos_mais_vendidos(lista):
    """
    Os produtos inteiros da lista na tela, {posição: {"nome", "vendidos", "preco", "nota"}}: o nome como na tela, os
    vendidos em unidades (18,7mil dá 18700), o preço e a nota em número (a nota 0 sem ela). O produto cortado na borda
    de baixo (sem o preço) fica para a leitura depois de rolar; a lista de opções aberta por cima não entra.
    """
    textos = [el for el in lista if el["texto"]]
    itens = {}
    for vendidos_el in textos:
        achado = VENDIDOS_DO_ITEM.search(_normal(vendidos_el["texto"]))
        if not achado:
            continue
        numero = _numero_da_tela(achado.group(1))
        if numero is None:
            continue
        vendidos = int(round(numero * {"mil": 1000, "mi": 1_000_000}.get(achado.group(2), 1)))
        vx1, vy1, _, vy2 = vendidos_el["caixa"]
        # O nome: o texto logo acima dos vendidos, na mesma coluna.
        acima = [el for el in textos if el["caixa"][3] <= vy1 + 5 and vy1 - el["caixa"][3] < 120
                 and abs(el["caixa"][0] - vx1) < 100 and el is not vendidos_el]
        if not acima:
            continue
        nome_el = max(acima, key=lambda el: el["caixa"][3])
        nx1, ny1, _, ny2 = nome_el["caixa"]
        posicao = next((int(el["texto"].strip()) for el in textos if el["texto"].strip().isdigit()
                        and el["caixa"][2] <= COLUNA_DA_POSICAO
                        and ny1 - 20 <= (el["caixa"][1] + el["caixa"][3]) // 2 <= ny2 + 20), None)
        preco_el = next((el for el in textos if PRECO_DO_ITEM.match(_normal(el["texto"]))
                         and vy2 <= el["caixa"][1] <= vy2 + 100 and abs(el["caixa"][0] - nx1) < 60), None)
        if posicao is None or preco_el is None:
            continue
        preco = _numero_da_tela(PRECO_DO_ITEM.match(_normal(preco_el["texto"])).group(1))
        nota_el = next((el for el in textos if NOTA_DO_ITEM.fullmatch(el["texto"].strip())
                        and abs(el["caixa"][1] - preco_el["caixa"][1]) <= 20
                        and el["caixa"][0] > preco_el["caixa"][0]), None)
        # A nota vem com ponto ("4.8"); a vírgula também vale.
        nota = float(nota_el["texto"].strip().replace(",", ".")) if nota_el else None
        if preco is None:
            continue
        itens[posicao] = {"nome": nome_el["texto"].strip(), "vendidos": vendidos, "preco": preco, "nota": nota or 0}
    return itens



# --- As campanhas de afiliados (P359 1) ---
# A página Campanhas de Afiliados (Eu → Criadores & Afiliados → Oferta → Campanhas) tem as abas Todos e Registrado e um
# cartão por campanha: a situação (Ativa) à esquerda do título, embaixo o começo e o fim ("06/02/2026 11:30" e
# " ~ 31/12/2026 23:59") e o Ver detalhes à direita, com o selo Novo no canto de cima do cartão. Mapeado em 04/12/2026.
TITULO_DAS_CAMPANHAS = "campanhas de afiliados"
ABAS_DAS_CAMPANHAS = ("todos", "registrado")
DATA_DA_CAMPANHA = re.compile(r"(\d{2}/\d{2}/\d{4})(?:\s+(\d{2}:\d{2}))?")
# O título fica logo acima da linha das datas e do Ver detalhes; o selo Novo, acima do título.
TITULO_ACIMA_DAS_DATAS = 150
NOVO_ACIMA_DO_TITULO = 320
COLUNA_DA_SITUACAO = 140
# O botão de inscrição dentro do app: a Central do Afiliado (artigo 140834) diz "registre-se", mas nenhum apareceu
# ainda na tela. Só um destes textos exatos conta; o que leva a um formulário de fora (o link de uma imagem, o
# "clique aqui para participar") nunca é tocado.
BOTOES_DE_INSCRICAO = frozenset({"registre-se", "registrar", "registrar-se", "inscrever-se", "inscreva-se",
                                 "inscrever"})


def na_pagina_das_campanhas(lista):
    """A tela é a lista das campanhas de afiliados (o título e as abas Todos e Registrado)?"""
    textos = {_normal(el["texto"]) for el in lista}
    return TITULO_DAS_CAMPANHAS in textos and all(aba in textos for aba in ABAS_DAS_CAMPANHAS)


def aba_das_campanhas(lista, nome):
    """O centro da aba (Todos ou Registrado) da página das campanhas; None sem ela."""
    aba = next((el for el in lista if _normal(el["texto"]) == _normal(nome)), None)
    return _centro(aba) if aba else None


def botao_de_inscricao(lista, caixa=None):
    """O centro do botão de inscrição (BOTOES_DE_INSCRICAO, o texto exato) na tela ou dentro da caixa; None sem ele."""
    for el in lista:
        if _normal(el["texto"] or el["descricao"]) not in BOTOES_DE_INSCRICAO:
            continue
        ponto = _centro(el)
        if caixa is None or _dentro(ponto, caixa):
            return ponto
    return None


def campanhas_na_tela(lista):
    """
    As campanhas inteiras na tela, de cima para baixo: [{"titulo", "situacao", "inicio", "fim", "novo", "ponto",
    "inscricao"}], com o começo e o fim como na tela ("06/02/2026 11:30"), o ponto no meio do título (o toque que
    abre os detalhes, mapeado em 04/12) e o do botão de inscrição no cartão (None sem ele). O cartão cortado na
    borda (sem o título ou sem o Ver detalhes) fica para depois de rolar.
    """
    textos = [el for el in lista if el["texto"].strip()]
    detalhes = sorted((el for el in textos if _normal(el["texto"]) == "ver detalhes"), key=lambda el: el["caixa"][1])
    campanhas, de_cima = [], 0
    for ver in detalhes:
        vx1, vy1, vx2, vy2 = ver["caixa"]
        meio = (vy1 + vy2) // 2
        datas = sorted((el for el in textos if el["caixa"][1] <= meio <= el["caixa"][3] and el["caixa"][2] <= vx1
                        and DATA_DA_CAMPANHA.search(el["texto"])), key=lambda el: el["caixa"][0])
        acima = [el for el in textos if de_cima <= el["caixa"][1] and el["caixa"][3] <= vy1 + 5
                 and vy1 - el["caixa"][3] < TITULO_ACIMA_DAS_DATAS and el["caixa"][0] >= COLUNA_DA_SITUACAO
                 and not DATA_DA_CAMPANHA.search(el["texto"])]
        if not acima or not datas:
            de_cima = vy2
            continue
        titulo = max(acima, key=lambda el: el["caixa"][3])
        tx1, ty1, tx2, ty2 = titulo["caixa"]
        situacao = next((el["texto"].strip() for el in textos if el["caixa"][2] <= COLUNA_DA_SITUACAO + 5
                         and el["caixa"][1] <= (ty1 + ty2) // 2 <= el["caixa"][3]), "")
        novo = any(_normal(el["texto"]) == "novo" and ty1 - NOVO_ACIMA_DO_TITULO <= el["caixa"][1] < ty1
                   and el["caixa"][1] >= de_cima for el in textos)
        achadas = [DATA_DA_CAMPANHA.search(el["texto"]) for el in datas]
        inicio = " ".join(p for p in achadas[0].groups() if p)
        fim = " ".join(p for p in achadas[-1].groups() if p) if len(achadas) > 1 else ""
        cartao = (0, ty1 - 30, 10_000, vy2 + 30)
        campanhas.append({"titulo": titulo["texto"].strip(), "situacao": situacao, "inicio": inicio, "fim": fim,
                          "novo": novo, "ponto": _centro(titulo), "inscricao": botao_de_inscricao(lista, cartao)})
        de_cima = vy2
    return campanhas


def pede_dados(lista):
    """Depois do toque na inscrição, a tela pede algo para escrever (um campo de texto): o robô nunca escreve."""
    return any(el["classe"] == "EditText" for el in lista)


def conferir_janela(d, nome, ponto):
    """
    A janela "Editar nome do produto" mostra o produto do vídeo? Depois do Adicionar
    (ponto = onde tocou) ou quando ela já estava aberta no começo do passo (ponto None).
    """
    if ponto:
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    lista = elementos(d.dump_hierarchy())
    if not janela_de_editar_aberta(lista):
        return False, f"Adicionar tocado em {ponto}, mas a janela de editar o nome não abriu"
    if not any(nome_na_pagina(el["texto"], nome) for el in lista):
        avisar_rafael.mandar_texto(f"{AVISO_JANELA_ERRADA}\n\nO produto do vídeo é: {nome}")
        return False, "a janela de editar o nome é de outro produto: Feito não tocado (aviso no privado)"
    if not ponto:
        return True, "a janela do produto do vídeo já estava aberta; nada tocado"
    return True, f"produto do vídeo achado pelo nome; Adicionar tocado em {ponto}; a janela confere"


def foto_do_produto(video):
    """
    A foto do anúncio do produto do link (bytes), pela API de afiliado; None quando não dá
    (link de vídeo com Ver Produtos, a API fora, a foto não baixou): aí a conferência segue
    só pelo nome, como antes.
    """
    return anuncio_do_produto(video).get("foto")


def anuncio_do_produto(video):
    """
    {"foto" (bytes ou None), "nome"} do anúncio do produto do link, pela API de afiliado; {}
    quando o link é de vídeo (Ver Produtos) ou a API não diz o produto.
    """
    if (video or {}).get("produto") or not (video or {}).get("link"):
        return {}
    try:
        produtos, _ = asyncio.run(assistente.produtos_do_link(video["link"]))
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] A foto do anúncio não veio: {type(e).__name__}")
        return {}
    if not produtos:
        return {}
    try:
        foto = baixar_foto(produtos[0].get("imagem"))
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] A foto do anúncio não veio: {type(e).__name__}")
        foto = None
    return {"foto": foto, "nome": produtos[0]["nome"]}


def baixar_foto(endereco):
    """A foto do anúncio (bytes) do endereço que a API de afiliado deu; None sem endereço ou grande demais."""
    if not endereco:
        return None
    with urllib.request.urlopen(endereco, timeout=20) as resposta:
        dados = resposta.read(TAMANHO_MAXIMO_DA_FOTO + 1)
    return dados if 0 < len(dados) <= TAMANHO_MAXIMO_DA_FOTO else None


def ia_confere_produto(video, vistos=None, avisar=True, capa=None):
    """
    A IA assiste ao vídeo com o nome do produto do link e diz se é o mesmo produto:
    pega o link errado que vem da fonte antes de qualquer toque. Confere VEZES_DA_IA
    vezes: a 1ª assistindo ao vídeo, e a 2ª, com a foto do anúncio, pelos quadros dele ao
    lado dela (_de_outro_pelos_quadros), sempre com os modelos bons antes dos leves
    (api_gemini.com_os_melhores). Sem confirmação nas duas (não confere, não respondeu ou o
    link não diz o produto), a exploração para.
    vistos (lista): recebe o que a IA disse em cada vez, para o Rafael ver no rascunho.
    avisar=False: o produto recusado não vira aviso no privado (nos produtos do Ver
    Produtos, o recusado só fica de fora). Com capa (os bytes da foto de capa do anúncio
    do post, na troca de loja), ela vai junto como o produto do post, e o anúncio confere
    sendo o mesmo produto, mesmo com outra foto (P102); sem a foto dele, não confere.
    Decisões do Rafael: DECISOES.md, Shopee Vídeo.
    """
    with api_gemini.com_os_melhores() as quem:
        return _confere_o_produto(video, vistos, avisar, capa, quem)


def _de_outro_pelos_quadros(video, nome, foto):
    """
    O que os quadros do vídeo mostram de outro produto, ao lado da foto do anúncio: [(detalhe, porquê)]; [] sem nada de outro; None sem a
    resposta da IA. A comparação fica em video["comparacao"], com o link dela, para ninguém a pedir de novo
    (assistente._quadros_e_foto_comparados).
    """
    try:
        quadros = apelacoes.quadros_do_video(video["arquivo"], editado=False)
        comparacao = asyncio.run(apelacoes.comparar(quadros, foto, nome)) if quadros else {}
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] Os quadros não foram comparados com a foto do anúncio: {type(e).__name__}")
        comparacao = {}
    if not comparacao:
        return None
    video["comparacao"] = {"link": video.get("link"), **comparacao}
    diferentes = comparacao.get("diferentes")
    return asyncio.run(apelacoes.segunda_olhada(quadros, foto, nome, diferentes)) if diferentes else []


def _confere_o_produto(video, vistos, avisar, capa, quem):
    """A conferência de ia_confere_produto; quem: os modelos da IA que vão respondendo (api_gemini.com_os_melhores)."""
    nome = nome_do_produto(video)
    if not nome:
        avisar_rafael.mandar_texto(f"{AVISO_IA}\n\nO link do vídeo não diz qual é o produto.")
        return False, "o link não diz o produto do vídeo: a IA não tem o que conferir (aviso no privado)"
    foto = foto_do_produto(video)
    if capa is not None:
        if not foto:
            return False, "sem a foto do anúncio para comparar com a capa do post"
        return _confere_com_a_capa(video, nome, foto, capa, vistos)
    prompt = (PROMPT_PRODUTO_COM_FOTO if foto else PROMPT_PRODUTO_DO_VIDEO).format(nome=nome)
    for vez in range(1, VEZES_DA_IA + 1):
        # O vídeo de IA do dia sai da própria foto do anúncio e tem a conferência dele, no Flow (flow_shopee_video.conferir_a_producao).
        if vez > 1 and foto and not video.get("video_ia"):
            de_outro = _de_outro_pelos_quadros(video, nome, foto)
            registro_processos.registrar("shopee_video", PROCESSO_DOS_QUADROS,
                                         "outro produto" if de_outro else "sem resposta da IA" if de_outro is None else "nada de outro",
                                         "com modelo leve" if api_gemini.LEVES.intersection(quem.modelos) else "só modelos bons", ok=None)
            if de_outro:
                viu = "pelos quadros: " + "; ".join(f"{detalhe} ({porque})" if porque else detalhe for detalhe, porque in de_outro)
                if avisar:
                    avisar_rafael.mandar_texto(f"{AVISO_IA}\n\nProduto do link: {nome}\nO que a IA viu, {viu}")
                if vistos is not None:
                    vistos.append(viu)
                return False, f"{MOTIVO_OUTRO_PRODUTO} (pelos quadros" + ("; aviso no privado)" if avisar else ")")
            if de_outro is not None:
                break
        com_foto = {"imagens": [(foto, "image/jpeg")]} if foto else {}
        resposta = asyncio.run(api_gemini.analisar_video_gemini(video["arquivo"], prompt, **com_foto))
        achado = re.search(r"\{.*\}", resposta or "", re.S)
        try:
            dados = json.loads(achado.group(0)) if achado else None
        except ValueError:
            dados = None
        if not isinstance(dados, dict):
            return False, f"a IA não respondeu à conferência ({vez}ª vez): parado"
        if dados.get("confere") is not True:
            registro_processos.registrar("shopee_video", PROCESSO_DO_QUE_MUDOU,
                                         dados.get("mudou") if dados.get("mudou") in O_QUE_MUDOU else "não disse", f"{vez}ª vez", ok=None)
            if avisar:
                avisar_rafael.mandar_texto(f"{AVISO_IA}\n\nProduto do link: {nome}\nO que a IA viu: "
                                           f"{str(dados.get('motivo') or '').strip()}")
            if vistos is not None:
                # O que a IA viu quando recusou: o rascunho pulado guarda, para o caso do checkup.
                vistos.append(str(dados.get("motivo") or "").strip())
            return False, f"{MOTIVO_OUTRO_PRODUTO} ({vez}ª vez" + ("; aviso no privado)" if avisar else ")")
        if foto and asyncio.run(replicas.suspeita(dados, nome, item_do_link(video.get("link") or ""), "vídeo da fonte")):
            if vistos is not None:
                vistos.append(f"no produto, a marca {str(dados['marca']).strip()}, que o anúncio não diz")
            return False, MOTIVO_DE_REPLICA
        if vistos is not None:
            vistos.append(str(dados.get("motivo") or "").strip())
    registro_processos.registrar("shopee_video", "conferência da IA (produto × vídeo)", "confere",
                                 "com a foto do anúncio" if foto else "só pelo nome", ok=True)
    return True, (f"a IA confere {VEZES_DA_IA} vezes" + (" com a foto do anúncio" if foto else "")
                  + ": o produto do link é o do vídeo")


def item_do_link(link):
    """O número do item (itemId) do produto do link; "" quando o link não leva a um produto."""
    try:
        destino = asyncio.run(link_para_converter(link))
    except Exception:
        return ""
    achado = re.search(r"/product/\d+/(\d+)", produto_do_link(destino) or "")
    return achado.group(1) if achado else ""


def ia_diz_o_produto_do_video(video):
    """
    As palavras de busca do produto que o vídeo mostra, pela IA (até PALAVRAS_NA_BUSCA); "" quando
    ela não diz. Para o robô procurar o produto do vídeo quando o do link é outro (P158 2).
    """
    dados = _json_da_ia(asyncio.run(api_gemini.analisar_video_gemini(video["arquivo"], PROMPT_QUAL_PRODUTO)))
    busca = str(dados.get("busca") or "") if isinstance(dados, dict) else ""
    return " ".join(busca.split()[:PALAVRAS_NA_BUSCA])


def _confere_com_a_capa(video, nome, foto, capa, vistos):
    """
    A conferência do anúncio de outra loja (a troca de loja, P33): o mesmo produto do vídeo,
    com a capa do anúncio do post junto como o produto do post, VEZES_DA_IA vezes. A foto de
    capa pode ser outra (P102).
    """
    imagens = [(capa, tipo_da_foto(capa), ROTULO_DA_CAPA), (foto, tipo_da_foto(foto), f"Anúncio de outra loja: {nome}")]
    prompt = PROMPT_PRODUTO_COM_CAPA.format(nome=nome, capa_pode_ser_outra=A_CAPA_PODE_SER_OUTRA,
                                             outra_medida=OUTRA_MEDIDA, outra_versao=OUTRA_VERSAO,
                                             detalhes=DETALHES_QUE_SE_VEEM, imitacao=IMITACAO)
    for vez in range(1, VEZES_DA_IA + 1):
        dados = _json_da_ia(asyncio.run(api_gemini.analisar_video_gemini(video["arquivo"], prompt, imagens=imagens)))
        if not isinstance(dados, dict):
            return False, f"a IA não respondeu à conferência ({vez}ª vez): parado"
        if dados.get("confere") is not True:
            return False, f"a IA viu outro produto no anúncio de outra loja ({vez}ª vez)"
        if vistos is not None:
            vistos.append(str(dados.get("motivo") or "").strip())
    registro_processos.registrar("shopee_video", "conferência da IA (produto × vídeo)", "confere",
                                 "com a foto do anúncio e a capa do post", ok=True)
    return True, f"a IA confere {VEZES_DA_IA} vezes o produto, com a capa do post junto"


def limpar_aviso_rapido(d):
    """Esquece o último aviso rápido (toast) do Android, antes de abrir uma página."""
    try:
        d.clear_toast()
    except Exception:
        pass


def loja_de_ferias(d, xml):
    """
    A página do produto avisa que a loja está de férias ("Esse vendedor está de férias.",
    visto no app em 24/10/2026)? Produto de loja de férias não vende, e o Adicionar Produto
    do vídeo não o mostra, mesmo curtido. O aviso some em segundos: vale o que está na
    tela e o último aviso rápido do Android.
    """
    textos = [el["texto"] for el in elementos(xml)]
    try:
        textos.append(d.last_toast or "")
    except Exception:
        pass
    return any(AVISO_DE_FERIAS in _normal(texto) for texto in textos)


def tem_coracao(lista):
    """O coração da página completa do produto está na tela (curtido ou não)?"""
    return any(el["id"] in ("buttonItemLike", "buttonItemLiked") for el in lista)


def esgotado(xml):
    """
    O link abriu a tela do produto sem estoque (AVISO_DE_ESGOTADO), no lugar da página dele? Nela não há coração nem Compre
    Agora, e os produtos embaixo são outros: nada ali é tocado.
    """
    lista = elementos(xml)
    if tem_coracao(lista) or any("compre agora" in _normal(el["texto"]) for el in lista):
        return False
    return any(_normal(el["texto"]).strip() == AVISO_DE_ESGOTADO for el in lista)


def abrir_pagina_completa(d, video):
    """
    A página completa do produto do vídeo, a que tem o coração. O link abre uma página
    curta (foto, preço, nome com a seta ">" e Compre Agora), sem o coração: o robô toca no
    nome do produto, achado pelo nome da API, e rola se o coração ficar mais embaixo.
    No produto sem estoque (esgotado), nada é tocado. Devolve (ok, o que dizer no log, a tela).
    """
    tela = d.dump_hierarchy()
    if tem_coracao(elementos(tela)):
        return True, "a página completa do produto já estava aberta", tela
    if esgotado(tela):
        return False, PRODUTO_ESGOTADO, tela
    nome = nome_do_produto(video)
    if not nome:
        return False, "o link não diz o produto do vídeo: não sei em que nome tocar", tela
    alvo = next((el for el in elementos(tela) if nome_na_pagina(el["texto"], nome)), None)
    if not alvo:
        return False, "o nome do produto do vídeo não está na página: nada tocado", tela
    x, y = _centro(alvo)
    if proibido_no_ponto(tela, x, y):
        return False, RECUSA, tela
    d.click(x, y)
    time.sleep(SEGUNDOS_DA_PAGINA)
    for rolagem in range(ROLAGENS_DO_CORACAO + 1):
        tela = d.dump_hierarchy()
        if tem_coracao(elementos(tela)):
            return True, "nome tocado: a página completa do produto abriu", tela
        if rolagem < ROLAGENS_DO_CORACAO:
            rolar(d)
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    return False, "o coração não está na página do produto: nada curtido", tela


def curtir(d, video):
    """
    Curte o produto do vídeo na página completa dele (abrir_pagina_completa). Já curtido
    (buttonItemLiked) de outro dia: descurte e curte de novo, para ele subir ao 1º lugar
    de Minhas Curtidas. Sem achar o nome ou o coração, para sem curtir nada.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    ok, resultado, tela = abrir_pagina_completa(d, video)
    if not ok:
        return False, resultado
    return curtir_na_pagina(d, tela)


def tocar_no_coracao(d, lista, ident):
    """Toca no coração (buttonItemLike ou buttonItemLiked) e devolve a tela de depois."""
    coracao = next(el for el in lista if el["id"] == ident)
    d.click(*_centro(coracao))
    time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    return elementos(d.dump_hierarchy())


def curtido(lista):
    return any(el["id"] == "buttonItemLiked" for el in lista)


# O coração pode demorar a trocar depois do toque (24/10, 18:32: "toquei no coração, mas
# o produto não ficou curtido"): o robô relê a tela algumas vezes antes de decidir que o
# toque não pegou, e só então toca de novo (tocar antes desfaria um toque que pegou tarde).
VEZES_DO_CORACAO = 3
SEGUNDOS_DO_CORACAO = 2


def esperar_o_coracao(d, lista, curtido_esperado):
    """Relê a tela até o coração ficar como o esperado (ou sumir), por VEZES_DO_CORACAO vezes."""
    for _ in range(VEZES_DO_CORACAO):
        if curtido(lista) == curtido_esperado or not tem_coracao(lista):
            return lista
        time.sleep(SEGUNDOS_DO_CORACAO)
        lista = elementos(d.dump_hierarchy())
    return lista


# O curtido de outro dia cujo descurtir não pegou: ele fica mais embaixo em Minhas Curtidas.
CURTIDO_DE_ANTES = "o produto já estava curtido e o toque para descurtir não pegou: segui"


def curtir_na_pagina(d, tela):
    """
    Curte o produto da página que está aberta, com o coração já na tela. Já curtido de
    outro dia, ele fica mais embaixo em Minhas Curtidas → Mais Recente: o robô descurte e
    curte de novo, e o produto sobe ao 1º lugar. Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    lista = elementos(tela)
    if not tem_coracao(lista):
        return False, "o coração não está na página do produto: nada curtido"
    if curtido(lista):
        lista = esperar_o_coracao(d, tocar_no_coracao(d, lista, "buttonItemLiked"), False)
        if curtido(lista):
            # O toque não descurtiu: o produto segue curtido, só mais embaixo na lista (o
            # anexar rola atrás dele).
            registro_processos.registrar("shopee_video", "curtir o produto", "já estava curtido",
                                         "o toque para descurtir não pegou", ok=True)
            return True, CURTIDO_DE_ANTES
        if not tem_coracao(lista):
            return False, "descurti o produto para ele subir na lista, mas o coração sumiu da tela"
        for _ in range(2):
            lista = esperar_o_coracao(d, tocar_no_coracao(d, lista, "buttonItemLike"), True)
            if curtido(lista) or not tem_coracao(lista):
                break
        if not curtido(lista):
            registro_processos.registrar("shopee_video", "curtir o produto", "descurtido e não curtido de novo", ok=False)
            return False, "descurti o produto para ele subir na lista, mas ele não ficou curtido de novo"
        registro_processos.registrar("shopee_video", "curtir o produto", "já estava curtido",
                                     "descurtido e curtido de novo", ok=True)
        return True, "o produto já estava curtido: descurti e curti de novo, para ele ficar em 1º na lista"
    for vez in range(2):
        lista = esperar_o_coracao(d, tocar_no_coracao(d, lista, "buttonItemLike"), True)
        if curtido(lista) or not tem_coracao(lista):
            break
    if not curtido(lista):
        registro_processos.registrar("shopee_video", "curtir o produto", "não ficou curtido", ok=False)
        return False, "toquei no coração, mas o produto não ficou curtido"
    registro_processos.registrar("shopee_video", "curtir o produto", "curtido agora",
                                 "no 2º toque" if vez else "", ok=True)
    return True, "produto curtido"


def descurtir(d, video):
    """
    Descurte o produto do vídeo na página completa dele, aberta pelo link como no curtir:
    o fim de cada rascunho, deu certo ou não, tira a curtida que o robô deu.
    Pedido do Rafael: DECISOES.md, Shopee Vídeo.
    """
    ok, resultado, tela = abrir_pagina_completa(d, video)
    if not ok:
        # O que não descurtiu fica no registro, como o resto do descurtir (vídeo do Rafael das 20:17
        # de 02/11: 3 curtidas tinham ficado para trás, sem rastro).
        registro_processos.registrar("shopee_video", "descurtir no fim do rascunho", "a página do produto não abriu",
                                     ok=False)
        return False, resultado
    return descurtir_na_pagina(d, tela)


def descurtir_na_pagina(d, tela):
    """Descurte o produto da página que está aberta (2 toques no máximo, conferindo cada um)."""
    lista = elementos(tela)
    if not tem_coracao(lista):
        registro_processos.registrar("shopee_video", "descurtir no fim do rascunho", "o coração não está na página",
                                     ok=False)
        return False, "o coração não está na página do produto: nada descurtido"
    if not curtido(lista):
        return True, "o produto já não estava curtido"
    for _ in range(2):
        lista = esperar_o_coracao(d, tocar_no_coracao(d, lista, "buttonItemLiked"), False)
        if not curtido(lista) or not tem_coracao(lista):
            break
    if curtido(lista) or not tem_coracao(lista):
        registro_processos.registrar("shopee_video", "descurtir no fim do rascunho", "não descurtiu", ok=False)
        return False, "toquei no coração, mas o produto continuou curtido"
    registro_processos.registrar("shopee_video", "descurtir no fim do rascunho", "descurtido", ok=True)
    return True, "produto descurtido"


def nomes_dos_produtos(video):
    """
    Os produtos que vão no post: os do Ver Produtos que a IA confirmou (video["produtos"])
    ou o do link.
    """
    if (video or {}).get("produtos"):
        return list(video["produtos"])
    nome = nome_do_produto(video)
    return [nome] if nome else []


ROTULO_DE_IA = "Rótulo de conteúdo gerado por IA"
# Quantas vezes o robô rola a tela final atrás da linha do Rótulo de IA.
ROLAGENS_DO_ROTULO = 3
# No app de hoje, as chaves da tela final (Permitir reutilização, Salvar no dispositivo e o
# Rótulo de IA) são desenhos (View) que o XML não diz se estão ligados nem que aceitam toque:
# quem diz é a cor no print da tela, com a trilha colorida (verde) ligada e cinza desligada.
CHAVE_DO_ROTULO = "ai_generated_toggle"
# Parte colorida da chave no print para ela contar como ligada: ligada, a trilha verde passa
# de 40% do quadro da chave (o resto é a bolinha branca e o fundo); desligada, nada é colorido.
COLORIDO_DA_CHAVE_LIGADA = 0.2


def tem_rotulo_de_ia(lista):
    return any(_normal(el["texto"]).startswith(_normal(ROTULO_DE_IA)) for el in lista)


def chave_do_rotulo_de_ia(lista):
    """
    A chave do Rótulo de conteúdo gerado por IA na tela final: na mesma linha do nome, à
    direita (a frase que explica fica embaixo do nome, e as chaves de Salvar no dispositivo
    e de Compartilhar ficam nas linhas de cima e de baixo). None sem a linha na tela.
    """
    nome = next((el for el in lista if _normal(el["texto"]).startswith(_normal(ROTULO_DE_IA))), None)
    return _chave_da_linha(lista, nome) if nome else None


def _chave_da_linha(lista, nome):
    """A chave à direita da linha desse nome (com a explicação que vier embaixo dele); None sem ela."""
    _x0, topo, _x1, base = nome["caixa"]
    direita = 0.7 * max(el["caixa"][2] for el in lista)
    candidatas = [el for el in lista if el is not nome and (el["clicavel"] or _e_chave(el))
                  and _centro(el)[0] >= direita and topo - 40 <= _centro(el)[1] <= base + 120]
    centro = (topo + base) / 2
    # A chave de verdade é a desenhada ou a de classe Switch; sem elas, o que aceita toque mais
    # perto do nome.
    return min(candidatas, key=lambda el: (not _e_chave(el), abs(_centro(el)[1] - centro)), default=None)


def _e_chave(el):
    """A chave liga e desliga: a de classe Switch ou a desenhada do app de hoje (id ..._toggle)."""
    return "switch" in el["classe"].lower() or el["id"] == CHAVE_DO_ROTULO or el["id"].endswith("_toggle")


def chave_colorida(imagem):
    """
    Se a chave do recorte do print está ligada: boa parte dela colorida (a trilha verde).
    Desligada, ela é toda cinza e branca.
    """
    from PIL import ImageChops
    _matiz, saturacao, brilho = imagem.convert("RGB").convert("HSV").split()
    colorido = ImageChops.multiply(saturacao.point(lambda v: 255 if v > 90 else 0),
                                   brilho.point(lambda v: 255 if v > 90 else 0))
    pontos = imagem.width * imagem.height
    return bool(pontos) and colorido.histogram()[255] / pontos >= COLORIDO_DA_CHAVE_LIGADA


def chave_ligada(d, chave):
    """
    Se a chave está ligada: a de classe Switch diz no XML; a desenhada, pela cor no print da
    tela. None quando o print não vem.
    """
    if "switch" in chave["classe"].lower():
        return chave["marcado"]
    try:
        return chave_colorida(d.screenshot().crop(chave["caixa"]))
    except Exception as e:
        logging.getLogger(__name__).warning(f"⚠️ [Shopee Vídeo] O print da chave da tela final não veio: {type(e).__name__}")
        return None


def ajustar_rotulo_de_ia(d, ligado):
    """
    Deixa o Rótulo de conteúdo gerado por IA como a IA decidiu: ligado só no vídeo
    claramente feito por IA; senão, desligado, como o app abre. Toca na chave e confere que
    ela mudou. Sem achar a chave: para se era para ligar (não vai sem o rótulo); se era para
    ficar desligado, segue como o app abre. Escolha do Rafael: DECISOES.md, Shopee Vídeo.
    """
    estado = "ligado" if ligado else "desligado"
    # A linha fica embaixo dos produtos anexados: sem ela na tela, rola até achar e, no
    # fim, volta ao alto, como estava (o print do rascunho mostra a legenda e o produto).
    rolagens = 0
    try:
        for rolagem in range(ROLAGENS_DO_ROTULO + 1):
            tela = d.dump_hierarchy()
            lista = elementos(tela)
            chave = chave_do_rotulo_de_ia(lista)
            if chave or not ligado or rolagem == ROLAGENS_DO_ROTULO:
                break
            rolar(d)
            rolagens += 1
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        if not chave:
            if ligado:
                chaves = sum(1 for el in lista if _e_chave(el))
                linha = "a linha do nome está, mas a chave não" if tem_rotulo_de_ia(lista) else "nem a linha do nome"
                return False, (f"o Rótulo de IA não está na tela final ({linha}; {chaves} chave(s) na tela; "
                               f"{rolagens} rolada(s)): nada salvo")
            return True, "o Rótulo de IA não está na tela: fica como o app abre (desligado)"
        agora = chave_ligada(d, chave)
        if agora is None:
            if ligado:
                return False, "o print da tela não veio para ver se o Rótulo de IA está ligado: nada salvo"
            return True, "o print da tela não veio para ver o Rótulo de IA: fica como o app abre (desligado)"
        if agora == ligado:
            return True, f"Rótulo de IA já {estado}"
        x, y = _centro(chave)
        if proibido_no_ponto(tela, x, y):
            return False, RECUSA
        d.click(x, y)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        depois = chave_do_rotulo_de_ia(elementos(d.dump_hierarchy()))
        if not depois or chave_ligada(d, depois) != ligado:
            return False, f"toquei no Rótulo de IA, mas ele não ficou {estado}"
        return True, f"Rótulo de IA {estado}"
    finally:
        for _ in range(rolagens):
            rolar(d, para_cima=True)
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)


# A chave Permitir a reutilização da tela final, que o app abre ligada: ligada, outras pessoas podem
# reutilizar o vídeo do Rafael. O robô a desliga em todo post e confere pela cor no print que ela
# ficou desligada antes de salvar o rascunho e antes do Postar; sem essa certeza, nada é salvo nem
# postado (P408 1). Escolha do Rafael: DECISOES.md, Shopee Vídeo.
NOME_DA_REUTILIZACAO = "Permitir a reutilização"
LINHA_DA_REUTILIZACAO = "tv_allow_reuse"
CHAVE_DA_REUTILIZACAO = "allow_reuse_toggle"


def _e_nome_da_reutilizacao(el):
    return el["id"] == LINHA_DA_REUTILIZACAO or _normal(el["texto"]).startswith(_normal(NOME_DA_REUTILIZACAO))


def chave_da_reutilizacao(lista):
    """
    A chave Permitir a reutilização da tela final: a desenhada, pelo id dela, ou, sem o id, a chave
    à direita da linha do nome, como a do Rótulo de IA. None sem ela na tela.
    """
    pelo_id = next((el for el in lista if el["id"] == CHAVE_DA_REUTILIZACAO), None)
    if pelo_id:
        return pelo_id
    nome = next((el for el in lista if _e_nome_da_reutilizacao(el)), None)
    return _chave_da_linha(lista, nome) if nome else None


def desligar_a_reutilizacao(d):
    """
    Deixa a chave Permitir a reutilização desligada (o app abre com ela ligada): toca nela e confere
    pela cor no print que ficou desligada. Sem a chave na tela, sem o print ou com ela ligada depois
    do toque, devolve (False, motivo) e nada é salvo nem postado. A linha fica em cima da do Rótulo
    de IA, que pode ficar embaixo dos produtos anexados: rola até achar e, no fim, volta ao alto,
    como estava. Escolha do Rafael (P408 1): DECISOES.md, Shopee Vídeo.
    """
    rolagens = 0
    try:
        for rolagem in range(ROLAGENS_DO_ROTULO + 1):
            tela = d.dump_hierarchy()
            lista = elementos(tela)
            chave = chave_da_reutilizacao(lista)
            if chave or rolagem == ROLAGENS_DO_ROTULO:
                break
            rolar(d)
            rolagens += 1
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        if not chave:
            chaves = sum(1 for el in lista if _e_chave(el))
            linha = ("a linha do nome está, mas a chave não" if any(_e_nome_da_reutilizacao(el) for el in lista)
                     else "nem a linha do nome")
            return False, (f"a chave Permitir a reutilização não está na tela final ({linha}; {chaves} chave(s) "
                           f"na tela; {rolagens} rolada(s)): nada salvo nem postado")
        agora = chave_ligada(d, chave)
        if agora is None:
            return False, "o print da tela não veio para ver se a Permitir a reutilização está desligada: nada salvo nem postado"
        if not agora:
            return True, "Permitir a reutilização já desligada"
        x, y = _centro(chave)
        if proibido_no_ponto(tela, x, y):
            return False, RECUSA
        d.click(x, y)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        depois = chave_da_reutilizacao(elementos(d.dump_hierarchy()))
        if not depois or chave_ligada(d, depois) is not False:
            return False, "toquei na Permitir a reutilização, mas ela não ficou desligada: nada salvo nem postado"
        return True, "Permitir a reutilização desligada"
    finally:
        for _ in range(rolagens):
            rolar(d, para_cima=True)
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)


# A tela final mostra os produtos anexados lado a lado, na ordem do anexar, numa fileira que
# rola para o lado (rv_product): no Motorola (29/10/2026, com 6 anexados), cabem o 1º inteiro
# e o começo do 2º (um produto a cada uns 590 px), e os outros só aparecem rolando a fileira.
# Para conferir todos, o dedo arrasta devagar, uns 40% da largura por vez: sem embalo, nenhum
# produto passa entre uma olhada e a seguinte.
FILEIRA_DOS_PRODUTOS = "rv_product"
ROLAGENS_DA_FILEIRA = 12
ARRASTO_DA_FILEIRA = (70, 30)


def produtos_na_fileira(xml):
    """Os nomes dos produtos que a tela final mostra agora, da esquerda para a direita, com a posição de cada um."""
    return [(el["caixa"][0], el["texto"]) for el in sorted(
        (el for el in elementos(xml) if el["id"] == "tv_product_title"), key=lambda el: el["caixa"][0])]


def vistas_da_fileira(d):
    """
    O que a fileira dos produtos da tela final mostra, do começo ao fim: [[os nomes da 1ª
    olhada, da esquerda para a direita], [os da 2ª], ...]. Rola devagar até a fileira parar e
    volta ao começo, para o print mostrar o 1º produto.
    """
    xml = d.dump_hierarchy()
    fileira = next((el for el in elementos(xml) if el["id"] == FILEIRA_DOS_PRODUTOS), None)
    vista = produtos_na_fileira(xml)
    vistas = [[nome for _, nome in vista]]
    if not fileira:
        return vistas
    x1, y1, x2, y2 = fileira["caixa"]
    meio = (y1 + y2) // 2
    de, ate = (x1 + (x2 - x1) * pct // 100 for pct in ARRASTO_DA_FILEIRA)
    for _ in range(ROLAGENS_DA_FILEIRA):
        d.swipe(de, meio, ate, meio, SEGUNDOS_DO_ARRASTO)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO / 2)
        agora = produtos_na_fileira(d.dump_hierarchy())
        if agora == vista:
            break
        vista = agora
        vistas.append([nome for _, nome in agora])
    # A volta não lê nada: vai depressa até a fileira parar no começo.
    for _ in range(ROLAGENS_DA_FILEIRA):
        d.swipe(x1 + (x2 - x1) * 15 // 100, meio, x1 + (x2 - x1) * 85 // 100, meio, 0.3)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO / 2)
        agora = produtos_na_fileira(d.dump_hierarchy())
        if agora == vista:
            break
        vista = agora
    return vistas


def _mesmos_em_ordem(textos, nomes):
    """Cada texto da tela é o nome na mesma posição (o app pode cortar ou pôr um selo antes)?"""
    return len(textos) == len(nomes) and all(nome_na_pagina(texto, nome) for texto, nome in zip(textos, nomes))


def _fileira_confere(vistas, nomes):
    """
    As olhadas da fileira, na ordem da rolagem, mostram os nomes um a um, na ordem do anexar,
    do 1º ao último, sem outro produto no meio e sem pular nenhum? Cada olhada começa no mesmo
    produto da anterior ou depois dele, e no máximo no seguinte ao último que a anterior
    mostrou. posicoes guarda onde cada olhada pode começar (mais de uma quando dois nomes se
    parecem, como o mesmo item de lojas diferentes).
    """
    vistas = [vista for vista in vistas if vista]
    if not vistas or not _mesmos_em_ordem(vistas[0], nomes[:len(vistas[0])]):
        return False
    posicoes = {0}
    for antes, vista in zip(vistas, vistas[1:]):
        posicoes = {q for q in range(len(nomes) - len(vista) + 1)
                    if any(p <= q <= p + len(antes) for p in posicoes)
                    and _mesmos_em_ordem(vista, nomes[q:q + len(vista)])}
    return any(q + len(vistas[-1]) == len(nomes) for q in posicoes)


def _juntar_vistas(vistas):
    """As olhadas da fileira numa lista só, sem contar duas vezes o que aparece em duas seguidas."""
    juntos = []
    for vista in vistas:
        repetidos = max(k for k in range(min(len(juntos), len(vista)) + 1) if juntos[len(juntos) - k:] == vista[:k])
        juntos += vista[repetidos:]
    return juntos


# A tela final que acaba de abrir (o rascunho reaberto para postar, ou logo depois do Feito)
# pode mostrar a fileira dos produtos só alguns segundos depois: no Motorola, em 30/10, o
# rascunho aprovado com 3 produtos abriu sem o painel deles, e a conferência parou o post. Sem
# nenhum produto na primeira leitura, ela relê a tela por até este tempo, em segundos.
ESPERA_DA_FILEIRA = 15


def _tela_com_a_fileira(d):
    """A tela final, relida por até ESPERA_DA_FILEIRA s enquanto a fileira não mostra produto."""
    xml = d.dump_hierarchy()
    for _ in range(ESPERA_DA_FILEIRA // 3):
        if produtos_na_fileira(xml):
            break
        time.sleep(3)
        xml = d.dump_hierarchy()
    return xml


def linha_dos_produtos(xml):
    """
    Como está a linha dos produtos na tela final, em texto fixo para o registro: com
    produtos, vazia ("Toque para adicionar produtos") ou nem a linha na tela. Separa o
    produto que não ficou anexado da tela que não carregou a linha (no rascunho reaberto
    para postar, em 30/10/2026, a linha nem apareceu).
    """
    ids = {el["id"] for el in elementos(xml)}
    if FILEIRA_DOS_PRODUTOS in ids or "tv_product_title" in ids:
        return "a linha dos produtos com produto"
    if "tv_add_product_tip" in ids:
        return "a linha dos produtos vazia"
    if "add_product_panel_view" in ids or "tv_add_product_title" in ids:
        return "a linha dos produtos sem produto"
    return "sem a linha dos produtos na tela"


def como_esta_a_tela_final(xml):
    """
    Como está a tela final, em rótulos fixos para o registro (o checkup é público): a linha dos
    produtos, a edição da legenda aberta por cima (rl_overlay, a tela escurecida) e a legenda em
    foco. Diz como a tela voltou do Feito quando o produto não ficou (Motorola, 31/10/2026: a
    edição da legenda aberta, a legenda em foco e a linha vazia).
    """
    lista = elementos(xml)
    partes = [linha_dos_produtos(xml)]
    if any(el["id"] == "rl_overlay" for el in lista):
        partes.append("a edição da legenda aberta por cima")
    if any(el["id"] == "et_caption" and el.get("foco") for el in lista):
        partes.append("a legenda em foco")
    return "; ".join(partes)


def conferir_tela_final(d, video):
    """
    Na tela final, antes de Rascunhos (e, no robô pronto, de Postar): os produtos anexados
    têm de ser os do vídeo, um para um (o do link, os do Ver Produtos que a IA confirmou e os
    produtos a mais da P59). Diferente, a mais, a menos ou nenhum: não segue e avisa. Com mais
    produtos do que a tela mostra, rola a fileira devagar até o fim, confere cada um na ordem
    do anexar e volta ao começo.
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    nomes = nomes_dos_produtos(video)
    xml = _tela_com_a_fileira(d) if nomes else d.dump_hierarchy()
    anexados = [nome for _, nome in produtos_na_fileira(xml)]
    if anexados and len(anexados) < len(nomes):
        vistas = vistas_da_fileira(d)
        if _fileira_confere(vistas, nomes):
            return True, (f"tela final confere: os {len(nomes)} produtos anexados são os do vídeo, na ordem do "
                          "anexar (rolando a fileira)")
        anexados = _juntar_vistas(vistas)
    sobrando = list(anexados)
    for nome in nomes:
        par = next((anexado for anexado in sobrando if nome_na_pagina(anexado, nome)), None)
        if par is None:
            break
        sobrando.remove(par)
    else:
        if nomes and not sobrando:
            return True, (f"tela final confere: os {len(nomes)} produtos anexados são os do vídeo" if len(nomes) > 1
                          else "tela final confere: o produto anexado é o do vídeo")
    # Só números no registro (o nome não sai daqui): quantos anexados e o quanto o anexado
    # mais parecido lembra o nome de cada produto do vídeo, para a próxima vez dar para
    # saber se o nome veio cortado, se é outro produto ou se não havia nenhum na tela.
    partes = []
    for nome in nomes:
        comum, antes = parecido_entre(anexados, nome)
        partes.append(f"{comum}% das palavras" + (f", o nome começa depois de {antes} palavra(s)" if antes > 0 else ""))
    parecidos = "; ".join(partes)
    registro_processos.registrar("shopee_video", "conferir a tela final", "produto não confere",
                                 f"{len(anexados)} anexado(s) na tela; {len(nomes)} do vídeo"
                                 + (f"; o mais parecido com cada um: {parecidos}" if nomes and anexados
                                    else f"; {linha_dos_produtos(xml)}"), ok=False)
    avisar_rafael.mandar_texto(f"{AVISO_TELA_FINAL}\n\nProduto(s) do vídeo: {'; '.join(nomes) or 'o link não diz'}")
    return False, (f"tela final com {len(anexados)} produto(s) anexado(s) que não confere(m) com o(s) "
                   f"{len(nomes)} do vídeo: nada salvo (aviso no privado)")


# --- Tirar um produto da tela final (P123) ---
# Cada produto da fileira da tela final é um cartão (um filho da rv_product) com o nome
# (tv_product_title) e um X (iv_close) que o tira do post. O robô só toca no X de dentro do
# cartão do produto certo, achado pelo texto exato da tela. A janela que o X pode abrir para
# confirmar ainda não foi vista: só um destes botões, e só com "produto" na tela, a confirma.
X_DO_PRODUTO = "iv_close"
CONFIRMAR_TIRAR = ("Remover", "Excluir", "Confirmar", "Sim", "OK")
PERGUNTA_DE_TIRAR = ("remov", "exclu", "retir", "tirar", "apag")


def _nos_com_id(no, ident):
    return [filho for filho in no.iter("node") if filho.get("resource-id", "").split(":id/")[-1] == ident]


def _cartoes(no):
    """Os pedaços da árvore com o nome de um produto só (os cartões), descendo pelos que têm mais de um."""
    cartoes = []
    for filho in no.findall("node"):
        titulos = [t for t in _nos_com_id(filho, "tv_product_title")
                   if _limites(t) and t.get("visible-to-user", "true") == "true"]
        if len(titulos) == 1:
            cartoes.append((filho, titulos[0]))
        elif titulos:
            cartoes += _cartoes(filho)
    return cartoes


def cartoes_da_fileira(xml):
    """
    Os cartões que a fileira dos produtos da tela final mostra agora, da esquerda para a direita:
    [(nome, caixa do X)], com o X de dentro do cartão do nome, ou None quando a tela não o mostra
    (o cartão cortado na beira da fileira). O X de fora do cartão não conta: não dá para saber
    de quem é.
    """
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError:
        return []
    fileira = next((no for no in raiz.iter("node")
                    if no.get("resource-id", "").split(":id/")[-1] == FILEIRA_DOS_PRODUTOS), None)
    if fileira is None or not _limites(fileira):
        return []
    x1, _, x2, _ = _limites(fileira)
    cartoes = []
    for cartao, titulo in _cartoes(fileira):
        caixa = next((_limites(no) for no in _nos_com_id(cartao, X_DO_PRODUTO)
                      if _limites(no) and no.get("visible-to-user", "true") == "true"), None)
        if caixa and not x1 <= (caixa[0] + caixa[2]) // 2 <= x2:
            caixa = None
        cartoes.append((_limites(titulo)[0], titulo.get("text", ""), caixa))
    return [(nome, caixa) for _, nome, caixa in sorted(cartoes, key=lambda cartao: cartao[0])]


def fileira_no_comeco(d):
    """Arrasta a fileira dos produtos para a direita, depressa, até ela parar no 1º produto."""
    xml = d.dump_hierarchy()
    fileira = next((el for el in elementos(xml) if el["id"] == FILEIRA_DOS_PRODUTOS), None)
    if not fileira:
        return
    x1, y1, x2, y2 = fileira["caixa"]
    meio, vista = (y1 + y2) // 2, produtos_na_fileira(xml)
    for _ in range(ROLAGENS_DA_FILEIRA):
        d.swipe(x1 + (x2 - x1) * 15 // 100, meio, x1 + (x2 - x1) * 85 // 100, meio, 0.3)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO / 2)
        agora = produtos_na_fileira(d.dump_hierarchy())
        if agora == vista:
            return
        vista = agora


def _x_do_cartao(d, nome):
    """
    A caixa do X do cartão com esse nome exato: olha a fileira do começo e, sem o X dele na tela,
    rola devagar (como a conferência) até ele aparecer ou a fileira parar. None se não achou.
    """
    fileira_no_comeco(d)
    xml = d.dump_hierarchy()
    fileira = next((el for el in elementos(xml) if el["id"] == FILEIRA_DOS_PRODUTOS), None)
    for _ in range(ROLAGENS_DA_FILEIRA + 1):
        cartoes = cartoes_da_fileira(xml)
        caixa = next((caixa for texto, caixa in cartoes if texto == nome and caixa), None)
        if caixa or not fileira:
            return caixa
        x1, y1, x2, y2 = fileira["caixa"]
        de, ate = (x1 + (x2 - x1) * pct // 100 for pct in ARRASTO_DA_FILEIRA)
        d.swipe(de, (y1 + y2) // 2, ate, (y1 + y2) // 2, SEGUNDOS_DO_ARRASTO)
        time.sleep(SEGUNDOS_DEPOIS_DO_PASSO / 2)
        depois = d.dump_hierarchy()
        if cartoes_da_fileira(depois) == cartoes:
            return None
        xml = depois
    return None


def _confirmar_se_perguntar(d):
    """
    A janela que o X abriu, se abriu: só com a pergunta de tirar o produto na tela (um texto com
    "produto" e uma PERGUNTA_DE_TIRAR, fora os nomes) e um dos CONFIRMAR_TIRAR. Diz se tocou.
    """
    lista = elementos(d.dump_hierarchy())
    if not any("produto" in _normal(el["texto"]) and any(p in _normal(el["texto"]) for p in PERGUNTA_DE_TIRAR)
               for el in lista if el["id"] != "tv_product_title"):
        return False
    botao = next((el for el in lista if el["clicavel"] and el["texto"] in CONFIRMAR_TIRAR), None)
    if not botao:
        return False
    d.click(*_centro(botao))
    time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    return True


def tirar_da_fileira(d, nomes, indice):
    """
    Tira da tela final o produto da posição indice (0 = o 1º) pelo X do cartão dele. nomes: os
    produtos que a fileira tem agora, na ordem do anexar. A fileira é lida do começo ao fim e
    tem de ser a dos nomes; o cartão é achado pelo texto exato da tela, que não pode se repetir
    (dois iguais: não dá para saber qual X tocar). Depois do X (e da confirmação, se a janela
    perguntar), a fileira tem de ser a mesma sem ele. Devolve (True, detalhe) ou (False, motivo),
    em texto fixo: o nome não sai daqui.
    """
    fileira_no_comeco(d)
    textos = _juntar_vistas(vistas_da_fileira(d))
    if len(textos) != len(nomes):
        return False, f"a fileira mostra {len(textos)} produto(s), e o rascunho tem {len(nomes)}"
    if not _mesmos_em_ordem(textos, nomes):
        return False, "a fileira não tem os produtos do rascunho, na ordem do anexar"
    alvo = textos[indice]
    if textos.count(alvo) > 1:
        return False, "dois produtos com o mesmo nome na fileira: não dá para saber qual X tocar"
    caixa = _x_do_cartao(d, alvo)
    if not caixa:
        return False, "não achei o X do produto na fileira"
    d.click((caixa[0] + caixa[2]) // 2, (caixa[1] + caixa[3]) // 2)
    time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
    confirmou = _confirmar_se_perguntar(d)
    fileira_no_comeco(d)
    depois = _juntar_vistas(vistas_da_fileira(d))
    if depois != textos[:indice] + textos[indice + 1:]:
        return False, (f"toquei no X do produto{' e confirmei' if confirmou else ''}, mas a fileira ficou com "
                       f"{len(depois)} produto(s), e não com os {len(textos) - 1} que ficam")
    return True, f"o {indice + 1}º produto saiu da fileira{' (com a confirmação)' if confirmou else ''}"


# --- Link de vídeo: o Ver Produtos (mapeado no Motorola em 23/10/2026) ---
# O link abre o player do vídeo (Live e Vídeo) com "Ver Produtos (N)"; o toque abre, por
# cima, a lista com os produtos que o criador vinculou ao vídeo e, depois de "Ver Mais" e
# "Você Também Pode Gostar", recomendações da Shopee, que não são do vídeo. O toque no nome
# de um produto abre a página dele (HalfPdpActivity), com o coração e o nome no id
# labelProductPageProductName. Vídeo apagado: "Este vídeo foi removido".
# O "Ver Mais (N)" (gravação do Rafael de 01/11/2026): a lista mostra 2 cartões de cara e o botão
# com os outros N; o toque abre os outros na mesma lista, e depois do último vem "Esconder",
# antes do "Você Também Pode Gostar". Os de baixo aparecem arrastando a lista devagar, de 70% a
# 45% da altura da tela (ARRASTO_DA_LISTA): sem embalo, o fim da lista do criador nunca passa
# entre uma olhada e a seguinte, e as recomendações ficam de fora.
FIM_DOS_VINCULADOS = ("ver mais", "esconder", "você também pode gostar")
FIM_DA_LISTA_DO_CRIADOR = ("esconder", "você também pode gostar")
ARRASTO_DA_LISTA = (70, 45)


def video_removido(xml):
    """O link abriu o aviso de vídeo removido?"""
    return any(_normal(el["texto"]).startswith("este vídeo foi removido") for el in elementos(xml))


def video_em_analise(xml):
    """
    O link abriu o aviso de vídeo em análise ("Vídeo em Análise" e "em breve estará disponível
    ao público"; Motorola, 02/11/2026)? O vídeo existe, mas a Shopee ainda não o liberou: a
    tela não tem o player nem o Ver Produtos.
    """
    return any(_normal(el["texto"]).startswith(("vídeo em análise", "video em análise")) for el in elementos(xml))


def _texto_de_nome(texto):
    """
    Texto que pode ser o nome do produto num cartão (não preço, desconto, nota nem botão).
    O "0" do selo da loja colado na 1ª palavra não faz do nome um número.
    """
    normal = _normal(sem_o_selo_colado(texto))
    return bool(normal) and not (normal.startswith("r$") or normal[0].isdigit() or normal[0] in "-+#"
                                 or texto_proibido(normal) or normal == "apenas vídeo")


def cartoes_vinculados(xml):
    """
    Os produtos que o criador vinculou ao vídeo que a lista do Ver Produtos mostra agora, de
    cima para baixo: [(o nome do cartão, onde tocar para abrir o produto)]. O nome é o texto
    mais longo de cada cartão abaixo do título e acima de "Ver Mais", de "Esconder" e de "Você
    Também Pode Gostar". Ponto sobre um botão de comprar fica de fora.
    """
    lista = elementos(xml)
    topo = max((el["caixa"][3] for el in lista if _normal(el["texto"]).startswith("ver produtos")), default=0)
    fim = min((el["caixa"][1] for el in lista if _normal(el["texto"]).startswith(FIM_DOS_VINCULADOS)), default=10 ** 6)
    cartoes = sorted((el for el in lista if el["clicavel"] and el["caixa"][1] >= topo and el["caixa"][3] <= fim
                      and el["caixa"][2] - el["caixa"][0] >= 800 and 150 <= el["caixa"][3] - el["caixa"][1] <= 500),
                     key=lambda el: el["caixa"][1])
    achados = []
    for cartao in cartoes:
        nomes = [el for el in lista if el["texto"] and _texto_de_nome(el["texto"]) and el is not cartao
                 and _dentro(_centro(el), cartao["caixa"])]
        if not nomes:
            continue
        nome = max(nomes, key=lambda el: len(el["texto"]))
        x, y = _centro(nome)
        if not proibido_no_ponto(xml, x, y):
            achados.append((sem_o_selo_colado(nome["texto"]).strip(), (x, y)))
    return achados


def produtos_vinculados(xml):
    """Onde tocar para abrir cada produto que o criador vinculou (cartoes_vinculados), de cima para baixo."""
    return [ponto for _nome, ponto in cartoes_vinculados(xml)]


def ver_mais_da_lista(xml):
    """O centro do "Ver Mais (N)" da lista do Ver Produtos, que abre os outros produtos do criador; None sem ele."""
    botao = next((el for el in elementos(xml) if _normal(el["texto"]).startswith("ver mais")), None)
    return _centro(botao) if botao else None


def quantos_no_ver_mais(xml):
    """Quantos produtos o "Ver Mais (N)" da lista do Ver Produtos esconde (o N); 0 sem o botão ou sem o número."""
    for el in elementos(xml):
        achado = re.match(r"ver mais\s*\((\d+)\)", _normal(el["texto"]))
        if achado:
            return int(achado.group(1))
    return 0


def lista_do_criador_na_tela(xml):
    """
    A tela mostra um ponto conhecido da lista do Ver Produtos: o título "Ver Produtos (N)", o "Ver
    Mais", o "Esconder" ou o "Você Também Pode Gostar"? Sem nenhum deles (nem um cartão já visto),
    os cartões da tela podem ser recomendações.
    """
    return any(_normal(el["texto"]).startswith(("ver produtos",) + FIM_DOS_VINCULADOS) for el in elementos(xml))


def fim_da_lista_do_criador(xml):
    """A lista do Ver Produtos mostra o fim dos produtos do criador ("Esconder" ou "Você Também Pode Gostar")?"""
    return any(_normal(el["texto"]).startswith(FIM_DA_LISTA_DO_CRIADOR) for el in elementos(xml))


def rolar_a_lista_devagar(d):
    """Arrasta a lista do Ver Produtos para cima devagar, um quarto da tela (ARRASTO_DA_LISTA), sem embalo."""
    largura, altura = d.window_size()
    de, ate = (altura * pct // 100 for pct in ARRASTO_DA_LISTA)
    d.swipe(largura // 2, de, largura // 2, ate, SEGUNDOS_DO_ARRASTO)


def barra_dos_produtos(xml):
    """
    A barra dos produtos embaixo do vídeo (descrição terminada em "video product icon").
    No vídeo com um produto só ela mostra o desconto e o nome, sem o "Ver Produtos (N)", e
    o toque nela abre a mesma lista do Ver Produtos, com o produto do criador em cima e o
    "Você Também Pode Gostar" embaixo (Motorola, 24/10/2026). O centro dela, ou None.
    """
    barra = next((el for el in elementos(xml) if el["clicavel"]
                  and _normal(el["descricao"]).endswith("video product icon")), None)
    return _centro(barra) if barra else None


def nome_na_pagina_do_produto(xml):
    """O nome do produto na página dele (labelProductPageProductName), sem o "0" do selo colado; "" sem ele."""
    return next((sem_o_selo_colado(el["texto"]).strip() for el in elementos(xml)
                 if el["id"] == "labelProductPageProductName"), "")


def toca_em_rascunhos(xml, x, y):
    """O ponto cai no botão Rascunhos da tela final (tv_drafts_box)?"""
    return any(el["id"] == "tv_drafts_box" and _dentro((x, y), el["caixa"]) for el in elementos(xml))


def postar(d, video):
    """
    Toca em Postar uma vez, só na tela final e com o produto conferido de novo na hora.
    É o único caminho até esse botão: tocar e xy recusam. O Claude só dispara este passo
    depois do OK do Rafael no print da tela final (print:postar).
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    botoes = [el for el in elementos(d.dump_hierarchy()) if el["id"] == "btn_post"]
    if len(botoes) != 1:
        return False, "Postar não está na tela: nada postado"
    ok, resultado = conferir_tela_final(d, video)
    if not ok:
        return False, resultado
    # Todo post vai com a Permitir a reutilização desligada e conferida (P408 1).
    ok, resultado = desligar_a_reutilizacao(d)
    if not ok:
        return False, resultado
    botoes = [el for el in elementos(d.dump_hierarchy()) if el["id"] == "btn_post"]
    if len(botoes) != 1:
        return False, "Postar não está na tela: nada postado"
    d.click(*_centro(botoes[0]))
    return True, "Postar tocado, com a tela final conferida"


def rolar(d, para_cima=False):
    """Arrasta a tela no meio, de baixo para cima (o conteúdo desce) ou o contrário."""
    largura, altura = d.window_size()
    de, ate = (0.3, 0.75) if para_cima else (0.75, 0.3)
    d.swipe(largura // 2, int(altura * de), largura // 2, int(altura * ate), 0.4)


# Na aba Lives, a parte de baixo da tela é a lista das mensagens da live, que rola sozinha com o arrasto do rolar e
# deixa a mesma live na tela (Motorola, 21/11/2026): a próxima live vem com o arrasto no meio do vídeo, acima dela.
ARRASTO_DA_LIVE = (0.45, 0.1)


def proxima_live(d):
    """Arrasta a live para cima pelo meio do vídeo, acima das mensagens: a próxima live entra na tela."""
    largura, altura = d.window_size()
    de, ate = ARRASTO_DA_LIVE
    d.swipe(largura // 2, int(altura * de), largura // 2, int(altura * ate), 0.4)


def mandar_print(d, legenda=LEGENDA_PRINT):
    """Print da tela no privado do Rafael. O arquivo sai do servidor logo depois."""
    descritor, caminho = tempfile.mkstemp(suffix=".png")
    os.close(descritor)
    try:
        d.screenshot(caminho)
        return avisar_rafael.mandar_foto(caminho, legenda)
    finally:
        if os.path.exists(caminho):
            os.remove(caminho)


def abrir_link(d, link):
    """
    Abre no app da Shopee o link do vídeo como veio, como o Rafael abre o link que o modo
    assistente manda: o app segue o link curto sozinho até o produto. Pelo endereço final
    do produto (/product/loja/item), o app fica preso no esqueleto da página, carregando.
    Devolve o tipo de página a que o link leva, para o log.
    """
    d.shell(["am", "start", "-a", "android.intent.action.VIEW", "-d", link, "-p", PACOTE])
    return tipo_de_link(asyncio.run(link_para_converter(link)))


# A página inicial da Shopee pelo link, aberta no app como o abrir_link: o robô a abre por cima
# da página que ficou presa carregando, que o voltar não tira (pagina_carregando). O app não é
# fechado (P15: DECISOES.md, Shopee Vídeo).
LINK_DA_PAGINA_INICIAL = "https://shopee.com.br/"
# A página presa carregando é o esqueleto (as barras cinzas e o ícone da sacola no lugar do
# conteúdo): pelo menos este tanto de nós do app, nenhum com texto ou descrição.
NOS_DO_ESQUELETO = 20


def abrir_pagina_inicial(d):
    """Abre no app da Shopee a página inicial pelo link, por cima da página em que ele estiver."""
    d.shell(["am", "start", "-a", "android.intent.action.VIEW", "-d", LINK_DA_PAGINA_INICIAL, "-p", PACOTE])


def pagina_carregando(xml):
    """
    A página do app presa carregando: o esqueleto, sem nenhum texto nem descrição nos nós do
    app (NOS_DO_ESQUELETO ou mais). Ela não sai com o voltar.
    """
    nos = [no for no in re.findall(r"<node [^>]*>", xml or "") if f'package="{PACOTE}"' in no]
    return len(nos) >= NOS_DO_ESQUELETO and not any(re.search(r'\s(?:text|content-desc)="[^"]+"', no)
                                                     for no in nos)


def por_na_galeria(d, arquivo, nome=NOME_NA_GALERIA):
    """Copia o vídeo para a câmera do Android e avisa a galeria. True se ele apareceu nela."""
    destino = f"{GALERIA}/{nome}"
    d.shell(["mkdir", "-p", GALERIA])
    d.push(arquivo, destino)
    d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + destino])
    time.sleep(3)
    lista = d.shell(["content", "query", "--uri", "content://media/external/video/media",
                     "--projection", "_display_name"])
    return nome in getattr(lista, "output", "")


def por_editado_na_galeria(d, video):
    """
    Põe na galeria, no lugar do vídeo do teste, ele editado como o do robô (edicao_video.editar:
    a foto do anúncio nos primeiros segundos, a miniatura e a seta, sem os textos da IA): o 1º
    quadro, que o app usa como capa, fica como o dos posts. (ok, o que dizer no log)
    """
    import edicao_video   # aqui dentro: o edicao_video importa este módulo
    foto = anuncio_do_produto(video).get("foto")
    if not foto:
        return False, "sem a foto do anúncio: o link não diz o produto (link de vídeo) ou a API não deu a foto"
    descritor, destino = tempfile.mkstemp(suffix=".mp4")
    os.close(descritor)
    try:
        motivo = edicao_video.editar(video["arquivo"], foto, destino)
        if motivo:
            return False, f"a edição não saiu: {motivo}"
        return ((True, "vídeo editado na galeria") if por_na_galeria(d, destino)
                else (False, "o vídeo não apareceu na galeria"))
    finally:
        if os.path.exists(destino):
            os.remove(destino)


def extensao_da_foto(dados):
    """jpg, png ou webp pela assinatura dos bytes; None para o que não é foto."""
    for extensao, assinatura in EXTENSOES_DA_FOTO:
        if dados.startswith(assinatura):
            return extensao
    return "webp" if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP" else None


def nome_novo_da_foto():
    """Um nome que a galeria nunca viu para a foto da busca: NOME_DA_FOTO e a hora."""
    return f"{NOME_DA_FOTO}_{time.time_ns()}"


def por_foto_na_galeria(d, dados, nome=None):
    """
    Copia a foto para a câmera do Android e avisa a galeria: a mais nova é a que a busca
    pela foto mostra primeiro em "Pesquisar na galeria". O nome é novo a cada vez
    (nome_novo_da_foto, quando não vem). O nome do arquivo na galeria, para tirar depois;
    "" se ela não apareceu na galeria.
    """
    extensao = extensao_da_foto(dados or b"")
    if not extensao:
        return ""
    arquivo_na_galeria = f"{nome or nome_novo_da_foto()}.{extensao}"
    destino = f"{GALERIA}/{arquivo_na_galeria}"
    with tempfile.NamedTemporaryFile(suffix="." + extensao, delete=False) as arquivo:
        arquivo.write(dados)
    try:
        d.shell(["mkdir", "-p", GALERIA])
        d.push(arquivo.name, destino)
    finally:
        os.remove(arquivo.name)
    d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + destino])
    time.sleep(3)
    lista = d.shell(["content", "query", "--uri", "content://media/external/images/media",
                     "--projection", "_display_name"])
    return arquivo_na_galeria if arquivo_na_galeria in getattr(lista, "output", "") else ""


def arrastar(d, x1, y1, x2, y2):
    """
    Arrasta de um ponto ao outro (mover um texto na tela de edição). O dedo sai da tela no fim
    do arrasto: nenhum dos dois pontos pode ser um botão proibido. (ok, o que dizer no log)
    """
    tela = d.dump_hierarchy()
    if proibido_no_ponto(tela, x1, y1) or proibido_no_ponto(tela, x2, y2):
        return False, RECUSA
    d.drag(x1, y1, x2, y2, SEGUNDOS_DO_ARRASTO)
    return True, f"arrastado de ({x1},{y1}) a ({x2},{y2})"


def dois_dedos(d, x, y, de, ate):
    """
    Dois dedos na linha do ponto x,y, afastando um do outro de `de` a `ate` px (ate menor que de
    aproxima): aumenta ou diminui o que está em volta desse ponto. Os dois
    dedos tocam no começo e saem no fim: nenhum dos quatro pontos pode ser um botão proibido.
    (ok, o que dizer no log)
    """
    dedos = [(x - de // 2, y), (x + de // 2, y), (x - ate // 2, y), (x + ate // 2, y)]
    tela = d.dump_hierarchy()
    if any(proibido_no_ponto(tela, px, py) for px, py in dedos):
        return False, RECUSA
    d(packageName=PACOTE).gesture(*dedos, steps=PASSOS_DOS_DEDOS)
    return True, f"dois dedos de {de} a {ate} px em ({x},{y})"


def tirar_foto_da_galeria(d, arquivo=""):
    """
    Tira da câmera do Android as fotos da busca (todas as que começam por NOME_DA_FOTO,
    também a que uma busca interrompida deixou) e avisa a galeria da usada agora e das de
    nome antigo, sem a hora.
    """
    d.shell(["find", GALERIA, "-maxdepth", "1", "-name", f"{NOME_DA_FOTO}*", "-delete"])
    nomes = ([arquivo] if arquivo else []) + [f"{NOME_DA_FOTO}.{extensao}" for extensao in ("jpg", "png", "webp")]
    for nome in nomes:
        d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d",
                 f"file://{GALERIA}/{nome}"])


# --- Busca pela foto (mapeada no Motorola em 28 e 29/10/2026; o caminho está no roteiro) ---
# Na câmera da busca, a faixa da galeria fica embaixo de "Pesquisar na galeria", com a foto
# mais nova em 1º; o botão de tirar foto fica acima dela e nunca é tocado.
PESQUISAR_NA_GALERIA = "Pesquisar na galeria"
# Cada resultado é um cartão, em 2 colunas: o nome, "R$" e o preço em textos separados, as
# estrelas, "N vendas" e "Taxa de comissão N,N%" em texto inteiro; o selo de Comissão Extra
# é uma imagem. Todo cartão tem a taxa: o nome fica uns 240 px acima dela e o preço uns 115
# (de y, no Motorola). Os de "Você também pode gostar" são recomendações, não resultados.
TAXA_DO_CARTAO = re.compile(r"taxa de comiss[aã]o\s*(\d+(?:[.,]\d+)?)\s*%", re.I)
PRECO_DO_CARTAO = re.compile(r"\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?")
SELO_DE_COMISSAO_EXTRA = "AN_Labels_Content_Img"
MEIO_DA_TELA = 540
NOME_ACIMA_DA_TAXA = (330, 160)
PRECO_ACIMA_DA_TAXA = (160, 80)
SELO_ACIMA_DA_TAXA = (210, 130)
MESMA_LINHA = 60
FIM_DOS_RESULTADOS = "você também pode gostar"
SEM_RESULTADOS = re.compile(r"^nenhum\b.*\bencontrad[oa]s?$")


def _numero_da_tela(texto):
    """O número como o app escreve, com o ponto no milhar e a vírgula nos centavos ("1.299,90", "12,5"); None quando não é número."""
    try:
        return float(texto.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def primeira_foto_da_galeria(xml):
    """O centro da foto mais nova da faixa da galeria da busca pela foto; None sem ela."""
    lista = elementos(xml)
    titulo = next((el for el in lista if _normal(el["texto"]) == _normal(PESQUISAR_NA_GALERIA)), None)
    if not titulo:
        return None
    fotos = [el for el in lista if el["clicavel"] and el["classe"] == "ImageView"
             and el["caixa"][1] >= titulo["caixa"][3]]
    return _centro(min(fotos, key=lambda el: el["caixa"][0])) if fotos else None


def sem_resultados_da_busca(xml):
    """A busca pela foto disse que não achou nada ("Nenhum produto encontrado")?"""
    return any(SEM_RESULTADOS.match(_normal(el["texto"])) for el in elementos(xml))


def fim_dos_resultados(xml):
    """As recomendações ("Você também pode gostar") começaram na tela: os resultados acabaram."""
    return any(_normal(el["texto"]) == FIM_DOS_RESULTADOS for el in elementos(xml))


def cartoes_da_busca(xml):
    """
    Os resultados da busca pela foto inteiros na tela, de cima para baixo e, na mesma linha,
    da esquerda para a direita: [{"nome", "selo", "preco", "comissao", "extra"}] (o nome sem
    o "0" do selo da loja colado, selo = ele veio com esse "0", comissão em %, extra = o selo
    de Comissão Extra). O cartão cortado na borda (sem o nome, o preço ou a
    taxa) fica de fora: a rolagem seguinte o traz inteiro. Os de "Você também pode gostar",
    que vêm depois dos resultados, também ficam de fora.
    """
    lista = elementos(xml)
    fim = min((el["caixa"][1] for el in lista if _normal(el["texto"]) == FIM_DOS_RESULTADOS), default=None)
    cartoes = []
    for taxa in lista:
        achado = TAXA_DO_CARTAO.search(taxa["texto"])
        if not achado:
            continue
        x, y = _centro(taxa)
        if fim is not None and y > fim:
            continue

        def acima(faixa):
            longe, perto = faixa
            return [el for el in lista if (_centro(el)[0] < MEIO_DA_TELA) == (x < MEIO_DA_TELA)
                    and y - longe <= _centro(el)[1] <= y - perto]

        nomes = [el["texto"].strip() for el in acima(NOME_ACIMA_DA_TAXA)
                 if el["texto"].strip() and el["texto"].strip() != "R$"
                 and not PRECO_DO_CARTAO.fullmatch(el["texto"].strip())]
        precos = [_numero_da_tela(el["texto"].strip()) for el in acima(PRECO_ACIMA_DA_TAXA)
                  if PRECO_DO_CARTAO.fullmatch(el["texto"].strip())]
        if not nomes or not precos or not precos[0]:
            continue
        # selo: o nome veio com o "0" do selo da loja colado (só a contagem vai ao registro).
        cartoes.append((y, x, {"nome": sem_o_selo_colado(nomes[0]).strip(), "selo": tem_o_selo_colado(nomes[0]),
                               "preco": precos[0], "comissao": _numero_da_tela(achado.group(1)),
                               "extra": any(el["id"] == SELO_DE_COMISSAO_EXTRA for el in acima(SELO_ACIMA_DA_TAXA))}))
    # A mesma linha da grade: as taxas dos dois cartões ficam a poucos px uma da outra.
    linhas = []
    for y, x, cartao in sorted(cartoes, key=lambda c: c[0]):
        if linhas and y - linhas[-1][0] < MESMA_LINHA:
            linhas[-1][1].append((x, cartao))
        else:
            linhas.append((y, [(x, cartao)]))
    return [cartao for _, linha in linhas for _, cartao in sorted(linha, key=lambda par: par[0])]


def texto_copiado(d):
    """O que está copiado no celular; "" se nada ou se o Android não deixou ler."""
    try:
        return (d.clipboard or "").strip()
    except Exception:
        return ""


def legenda_na_tela(xml):
    """O texto do campo da legenda (@et_caption) no retrato da tela; "" sem ele."""
    return next((el["texto"] for el in elementos(xml) if el["id"] == "et_caption"), "")


def legenda_lida(d):
    """
    O texto do campo da legenda pela acessibilidade do Android (get_text do uiautomator2;
    sem o campo, o retrato da tela). Essa leitura devolve cada emoji de fora do plano
    básico (💡, 👗) como ".." (no Motorola, em 23/10/2026, até a bio e as legendas postadas
    à mão vieram assim): serve para achar o campo, não para conferir esses emojis.
    """
    campo = d(resourceId=f"{PACOTE}:id/et_caption")
    if campo.exists:
        return campo.get_text() or ""
    return legenda_na_tela(d.dump_hierarchy())


def legenda_copiada(d):
    """
    O texto do campo da legenda em foco pela área de transferência: Ctrl+A e Ctrl+C no
    campo e lê o copiado, que vem como o app guardou, com os emojis. A área é limpa antes,
    para um copiado antigo nunca passar pelo texto do campo. "" quando o campo não está
    em foco, o app não copiou ou o Android não deixou ler.

    Só com a edição da legenda aberta (depois de tocar no campo): na tela final, o Ctrl+A
    abre a edição do texto e tira o Postar e o Rascunhos da tela (Motorola, 23/10/2026).
    """
    try:
        d.set_clipboard("")
        d.press(TECLA_A, CTRL)
        d.press(TECLA_C, CTRL)
    except Exception:
        return ""
    time.sleep(1)
    return texto_copiado(d)


def legenda_do_campo(d):
    """A legenda do campo pela cópia (com os emojis); sem a cópia, pela acessibilidade. Só na edição da legenda."""
    return legenda_copiada(d) or legenda_lida(d)


def como_o_android_le(texto):
    """O texto como a leitura pela acessibilidade o devolve: cada emoji de fora do plano básico vira ".."."""
    return "".join(".." if ord(c) > 0xFFFF else c for c in texto or "")


def colar(d, texto):
    """Troca o texto do campo em foco pelo texto, pela área de transferência (Ctrl+A e Ctrl+V), como quem cola."""
    d.set_clipboard(texto)
    d.press(TECLA_A, CTRL)
    d.press(TECLA_V, CTRL)


def _o_que_conta(texto):
    """
    O texto da legenda sem o que o app pode mudar sem mudar o título: espaços e quebras
    de linha, caracteres invisíveis (largura zero) e o seletor de variação dos emojis.
    """
    texto = unicodedata.normalize("NFC", texto or "")
    return "".join(c for c in texto if not c.isspace() and unicodedata.category(c) not in ("Cf", "Mn", "Cc"))


def mesma_legenda(na_tela, titulo):
    """A legenda da tela é o título guardado? O campo pode cortar o fim."""
    a, b = _o_que_conta(na_tela), _o_que_conta(titulo)
    return bool(a and b) and (a == b or (len(a) >= 25 and b.startswith(a.rstrip(".…"))))


def comparar_legenda(na_tela, titulo):
    """
    Onde a legenda da tela e o título diferem, só com tamanhos e códigos de caractere: o
    log do explorar é público e nunca leva o texto.
    """
    if mesma_legenda(na_tela, titulo):
        return f"a legenda é o título ({len(na_tela)} caracteres na tela, {len(titulo)} no título)"
    a, b = na_tela or "", titulo or ""
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    def codigo(texto):
        return f"U+{ord(texto[i]):04X}" if i < len(texto) else "fim"
    return (f"a legenda NÃO é o título: {len(a)} caracteres na tela, {len(b)} no título; a 1ª diferença "
            f"está no caractere {i + 1} (na tela {codigo(a)}, no título {codigo(b)})")


def link_copiado(d):
    """O link da Shopee que está copiado no celular (Copiar link do post); "" sem ele."""
    return links_shopee.primeiro_link(texto_copiado(d), links_shopee.PADRAO_LINK_QUALQUER) or ""


INSTANTES_DO_TOQUE = (0.2, 0.9, 1.6, 2.6)     # s depois do toque


def fotos_do_toque(d):
    """As telas de INSTANTES_DO_TOQUE, lado a lado numa imagem só, para o Claude ver o que o toque mostra e some logo."""
    from PIL import Image
    comeco, fotos = time.monotonic(), []
    for instante in INSTANTES_DO_TOQUE:
        time.sleep(max(0, instante - (time.monotonic() - comeco)))
        foto = d.screenshot().convert("RGB")
        fotos.append(foto.resize((foto.width * 2 // 3, foto.height * 2 // 3)))
    folha = Image.new("RGB", (sum(foto.width for foto in fotos), max(foto.height for foto in fotos)))
    for vez, foto in enumerate(fotos):
        folha.paste(foto, (sum(outra.width for outra in fotos[:vez]), 0))
    return folha


def _com_as_fotos(d, frase):
    """As fotos de logo depois do que acabou de ser feito, num caso; o resultado do passo."""
    folha = fotos_do_toque(d)
    pasta = casos_robo.guardar(d, "explorar", "toque", "as telas logo depois do toque", passo="explorar")
    if not pasta:
        return False, f"{frase}, sem as fotos guardadas"
    folha.save(os.path.join(pasta, "toque.jpg"), quality=85)
    return True, frase


# As teclas que os players de vídeo dos sites costumam aceitar com o player em foco: 0 e inicio voltam ao começo, esquerda volta uns
# segundos e f abre a tela cheia. O player do quadro fechado de um dos cursos não mostra botão nenhum à leitura da tela.
TECLAS_DO_PLAYER = {"0": "KEYCODE_0", "inicio": "KEYCODE_MOVE_HOME", "esquerda": "KEYCODE_DPAD_LEFT", "f": "KEYCODE_F"}


def tecla_no_player(d, argumento):
    """O passo tecla:0 do explorar: uma das TECLAS_DO_PLAYER e as fotos. Só no Chrome e sem um campo de texto em foco, que a escreveria."""
    tecla = TECLAS_DO_PLAYER.get(argumento.lower())
    if not tecla:
        return False, "tecla pede uma destas: " + ", ".join(TECLAS_DO_PLAYER)
    if not chrome_na_frente(d):
        return False, "o Chrome não está na frente"
    if cursos_robo.campo_em_foco(d.dump_hierarchy()) is not None:
        return False, "um campo de texto está em foco"
    cursos_robo._saida(d, ["input", "keyevent", tecla])
    return _com_as_fotos(d, f"tecla {argumento.lower()} apertada")


# O toque no aviso que nem sempre aparece: em 31/12/2026, a página de um tutorial do TikTok abriu uma vez com a janela do "Continuar na web" e
# outra sem ela, e o tocar que não acha para a sequência inteira.
TOCAR_SE_HOUVER = "tocar-se"


def separar_passos(texto):
    """Lista de (nome, argumento). Passo desconhecido vira ValueError antes de tocar em qualquer coisa."""
    conhecidos = {"abrir", "fechar", "tocar", TOCAR_SE_HOUVER, "xy", "toque", "tecla", "voltar", "inicio", "rolar", "arrastar", "aumentar", "esperar",
                  "escrever", "pagina-inicial",
                  "link", "video", "foto", "titulo", "comentario", "ia", "curtir", "produto", "conferir",
                  "postar", "print", "copiado", "legenda", "colar", "caso", "tela", "gravar", "entrar", "volume",
                  "midia", "curso", "mais-vendidos", "campanhas", "exclusivas", "saude", "ajudante", "vitrine", "destaque",
                  "grade", "fixar", "fixados", "perfil", "afiliado", "cliques", "treino", "avisos",
                  "respostas", "perfil-novo"}
    passos = []
    for pedaco in (texto or "").split(";"):
        pedaco = pedaco.strip()
        if not pedaco:
            continue
        nome, _, argumento = pedaco.partition(":")
        nome = nome.strip().lower()
        if nome not in conhecidos:
            raise ValueError(f"passo desconhecido: {nome}")
        passos.append((nome, argumento.strip()))
    return passos


def gravar_no_explorar(d, argumento):
    """
    O passo gravar:SEGUNDOS do explorar (P288 3): o servidor grava a tela e o som do celular
    (cursos_robo), guarda num caso as folhas de quadros e a fala, que vão cifradas ao Claude
    (casos_robo.yml exportar), apaga a gravação e diz no log só os números. Com o celular mudo, o som da aula ou do
    tutorial sobe só com o gravador ligado (cursos_robo.gravar_com_o_celular_mudo).
    """
    try:
        segundos = int(argumento or cursos_robo.PADRAO_NO_EXPLORAR)
    except ValueError:
        return False, "gravar pede os segundos (ex.: gravar:20)"
    if not 0 < segundos <= cursos_robo.MAXIMO_NO_EXPLORAR:
        return False, f"gravar vai de 1 a {cursos_robo.MAXIMO_NO_EXPLORAR} s"
    alvo = getattr(d, "serial", None)
    if not alvo:
        return False, "sem o endereço do celular"
    with tempfile.TemporaryDirectory() as pasta:
        arquivo = os.path.join(pasta, "gravacao.mkv")
        mudo = (cursos_robo.volume_de_midia(d) or (None,))[0] == 0
        ok, motivo = (cursos_robo.gravar_com_o_celular_mudo(d, segundos, arquivo) if mudo
                      else cursos_robo.gravar(alvo, segundos, arquivo))
        if not ok:
            return False, motivo
        medidos = cursos_robo.numeros(arquivo)
        caso = casos_robo.guardar(d, "explorar", "gravacao", "gravação do explorar", passo="explorar")
        folhas, palavras = cursos_robo.para_o_claude(arquivo, caso) if caso else (None, None)
    linha = cursos_robo.linha_dos_numeros(medidos, folhas, palavras)
    problema = cursos_robo.problema(medidos, palavras)
    if problema:
        return False, f"{problema} ({linha})"
    if not caso:
        return False, f"gravado, mas o caso não foi guardado ({linha})"
    return True, f"gravado e guardado para o Claude, casos_robo.yml exportar ({linha})"


def mais_vendidos_no_explorar(d):
    """
    O passo mais-vendidos do explorar (P324 1): a lista dos mais vendidos da semana pela Shopee Vídeo lida como a rodada
    do robô lê uma vez por dia (robo_shopee_video.ler_os_mais_vendidos), para conferir de dia sem esperar por ela. A
    lista lida fica no banco e vale na escolha como a do robô; a que não sai não gasta a tentativa do dia do robô. No
    log, só os números e os motivos fixos do código.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    try:
        lidos = robo.ler_os_mais_vendidos(d, tentativa_do_dia=False)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    if not lidos:
        return False, "a página abriu, mas nenhum produto da lista foi lido"
    itens, em_alta = robo.lista_dos_mais_vendidos(), robo.lista_da_tendencia()
    posicoes = [item.get("posicao") or 0 for item in itens]
    so_nela = [item for item in em_alta if not robo.na_lista_dos_mais_vendidos(item["nome"], item["preco"], itens)]
    return True, (f"lista lida: {lidos} produto(s), do {min(posicoes)}º ao {max(posicoes)}º; com o preço: "
                  f"{sum(1 for item in itens if item.get('preco'))}; com os vendidos: "
                  f"{sum(1 for item in itens if item.get('vendidos'))}; com a nota: "
                  f"{sum(1 for item in itens if item.get('nota'))} ({robo.CANAL_DA_LISTA}, {robo.PERIODO_DA_LISTA}); "
                  f"tendência: {len(em_alta)} produto(s), {len(so_nela)} fora da outra lista")



def vitrine_no_explorar(d, argumento=""):
    """
    O passo vitrine do explorar (P406 1): a vez da vitrine do afiliado como a rodada do robô faz uma vez por dia
    (robo_shopee_video.atualizar_a_vitrine), com até N produtos (vitrine:N; sem o N, 1), para conferir de dia sem
    esperar por ela. Não gasta a vez do dia do robô; a tela de cada passo fica nos casos nas primeiras vezes. O
    vitrine:total só lê o total de vídeos do Perfil, que fica na mesma página. No log, só os números e os motivos fixos do
    código.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    if argumento == "total":
        try:
            total = robo.anotar_o_total_de_videos(d)
        except robo.Verificacao:
            return False, "a Verificação da Shopee na tela"
        except robo.Parada as e:
            return False, str(e)
        return total is not None, f"{total} vídeo(s) no Perfil" if total is not None else "a página da vitrine não disse o total"
    try:
        limite = int(argumento or 1)
    except ValueError:
        limite = 0
    if not 1 <= limite <= robo.vv.POR_VEZ:
        return False, f"vitrine:N, com N de 1 a {robo.vv.POR_VEZ}"
    try:
        robo.atualizar_a_vitrine(d, limite=limite, tentativa_do_dia=False)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        casos_robo.guardar(d, "vitrine", "parou", e.motivo, passo=robo.PROCESSO_DA_VITRINE)
        return False, f"{(robo.vv.ler().get('ultima_vez') or {}).get('resumo') or e} (a tela ficou nos casos)"
    return True, f"vitrine: {(robo.vv.ler().get('ultima_vez') or {}).get('resumo') or 'sem resumo'}"


def campanhas_no_explorar(d):
    """
    O passo campanhas do explorar (P359 1): a lista das campanhas de afiliados lida como a rodada do robô lê uma vez
    por dia (robo_shopee_video.ler_as_campanhas), para conferir de dia sem esperar por ela. A campanha nova vai ao
    privado do Rafael como na rodada; a leitura que não sai não gasta a tentativa do dia do robô. No log, só os
    números e os motivos fixos do código.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    try:
        lidas, avisadas, inscritas = robo.ler_as_campanhas(d, tentativa_do_dia=False)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    if not lidas:
        return False, "a página abriu, mas nenhuma campanha foi lida"
    return True, f"lista lida: {lidas} campanha(s); {avisadas} nova(s) avisada(s); {inscritas} inscrita(s)"


def exclusivas_no_explorar(d):
    """
    O passo exclusivas do explorar: as lojas das Ofertas Exclusivas lidas como o robô lê de 3 em 3 dias
    (robo_shopee_video.ler_as_exclusivas), para conferir de dia. No log, só os números e os motivos fixos do código.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    try:
        lidas = robo.ler_as_exclusivas(d, tentativa_do_dia=False)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    return bool(lidas), f"{lidas} loja(s) lida(s)"


def perfil_novo_no_explorar(d, argumento=""):
    """
    O passo perfil-novo do explorar: a foto, o nome e a bio do Perfil do Rafael trocados pelo pedido cifrado que está no banco
    (perfil_da_shopee.trocar), um de cada vez e conferidos na página; perfil-novo:foto,nome troca só esses. O pedido vem dele (P467 1 e a
    mensagem de 26/12/2026, às 22h52). No log, só os itens e os motivos fixos do código.
    """
    import perfil_da_shopee            # os dois importam este módulo: só aqui, na hora do passo
    import robo_shopee_video as robo
    quais = [item.strip() for item in argumento.split(",") if item.strip()] or list(perfil_da_shopee.ITENS)
    if not set(quais) <= set(perfil_da_shopee.ITENS):
        return False, "perfil-novo troca só " + ", ".join(perfil_da_shopee.ITENS)
    try:
        feitos = perfil_da_shopee.trocar(d, quais)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    return True, "; ".join(f"{item}: {como}" for item, como in feitos.items())


def saude_no_explorar(d):
    """
    O passo saude do explorar: a Saúde do Vídeo lida na hora, como na leitura do dia (robo_shopee_video.ler_saude), com o recurso de cada
    punição nova enviado e o aviso no privado do Rafael. Para a punição que chega depois da leitura da manhã, com o robô pausado pelo
    curso: a de 26/12/2026 só seria vista no dia seguinte. A leitura certa entra no histórico das tentativas, para o resumo das 22h
    dizer que a parada da manhã já foi resolvida. No log, só os números.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    try:
        novas, total, pontos = robo.ler_saude(d)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    robo.registrar_tentativa("saude", "saúde lida")
    return True, f"Saúde lida: {novas} punição(ões) nova(s), {total} na lista, {pontos} ponto(s)"


def treino_no_explorar(d):
    """
    O passo treino do explorar: o caminho do robô até a tela final, sem salvar nem postar (robo_shopee_video.ensaiar), para ver
    antes da volta dele, depois de semanas parado pelo curso, se a Shopee mudou alguma tela. No log, só textos fixos do código.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    try:
        return robo.ensaiar(d)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"


def respostas_no_explorar(d):
    """
    O passo respostas do explorar: o caminho do robô até a hora de responder um comentário, sem escrever nem enviar nada
    (robo_shopee_video.ensaiar_a_resposta), para ver antes da volta dele se o app mudou. No log, só números e textos fixos.
    """
    import robo_shopee_video as robo
    try:
        return robo.ensaiar_a_resposta(d)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"


DO_PERIODO = re.compile(r"\d{2}/\d{2}/\d{4}-\d{2}/\d{2}/\d{4}")


def cliques_no_explorar(d, argumento=""):
    """
    O passo cliques do explorar: o relatório de cliques do site do afiliado lido como o robô lê uma vez por semana
    (cliques_do_site.ler). Com cliques:arquivo, uma cópia do arquivo vai num caso, para o Claude ver as colunas; com cliques:DE-ATÉ
    (dd/mm/aaaa), os dias desse período, no lugar dos últimos 7. No log, só quantos cliques e os motivos fixos do código; a tela em
    que ela parou vai num caso.
    """
    periodo = tuple(argumento.split("-")) if DO_PERIODO.fullmatch(argumento) else ()
    if argumento not in ("", "arquivo") and not periodo:
        return False, "cliques, cliques:arquivo (uma cópia do arquivo num caso) ou cliques:dd/mm/aaaa-dd/mm/aaaa"
    pasta = casos_robo.guardar(d, "explorar", "tela", "cliques do site", passo="cliques") if argumento == "arquivo" else ""

    def esperar(segundos):
        cursos_robo.anotar_o_sinal()   # a leitura passa do tempo que o sinal do celular vale
        time.sleep(segundos)
    try:
        lidos = cliques_do_site.ler(d, tentativa_do_dia=False, pausa=esperar, copiar_para=pasta or "", periodo=periodo)
    except cliques_do_site.SemOsCliques as e:
        casos_robo.guardar(d, "explorar", "parou", str(e), passo="cliques")
        return False, str(e)
    return bool(lidos), f"{lidos} clique(s) lido(s)"


def _conta_do_perfil(produtos):
    """A conta dos vídeos com e sem produto numa frase, só com números; diz quando a leitura não chegou ao último vídeo."""
    return (f"{produtos['com']} com produto e {produtos['sem']} sem, dos {produtos['videos']} "
            + ("do Perfil" if produtos.get("fim") else "mais novos (não chegou ao último)") + f" ({produtos['fixados_sem']} fixado(s) sem)")


def grade_no_explorar(d, argumento=""):
    """
    O passo grade do explorar: a grade do Perfil lida até o fim, com as visualizações de cada vídeo, como o robô lê uma vez por
    semana fora do curso (robo_shopee_video.anotar_visualizacoes), para comparar os vídeos de agora com os de meses atrás.
    grade:contar: só a conta, do primeiro ao último vídeo, com as capas dos mais vistos num caso (contar_os_videos). Só rola; no
    log, só números.
    """
    import robo_shopee_video as robo   # o robô importa este módulo: só aqui, na hora do passo
    import visualizacoes_shopee_video as visualizacoes
    if argumento not in ("", "contar"):
        return False, "grade ou grade:contar"
    try:
        if argumento:
            return True, _conta_do_perfil(robo.contar_os_videos(d))
        robo.anotar_visualizacoes(d, inteira=True)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    lida, produtos = visualizacoes.ultima_leitura_da_grade(), visualizacoes.conta_dos_produtos()
    conta = f"; {_conta_do_perfil(produtos)}" if produtos else ""
    return bool(lida), f"{lida['videos'] if lida else 0} vídeo(s) lido(s) na grade{conta}"


def fixar_no_explorar(d, argumento=""):
    """
    O passo fixar:LUGAR[:vendas|:vistas] do explorar: põe nos fixados do Perfil o vídeo desse lugar da grade (o da última conta,
    grade:contar), que o Claude escolheu pela regra do Rafael (robo_shopee_video.fixar_o_escolhido). No log, só o que fez.
    """
    import robo_shopee_video as robo
    lugar, _, porque = argumento.partition(":")
    porque = porque or "vendas"
    if not lugar.isdigit() or porque not in robo.PORQUE_DO_ESCOLHIDO:
        return False, "fixar:LUGAR ou fixar:LUGAR:vistas"
    try:
        return True, robo.fixar_o_escolhido(d, int(lugar), porque)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)


def fixados_no_explorar(d):
    """
    O passo fixados do explorar: abre, só olhando, os fixados do Perfil postados à mão de que o robô ainda não sabe o produto
    (robo_shopee_video.conhecer_os_fixados) e diz quantos vendem pelos vídeos. No log, só os números.
    """
    import robo_shopee_video as robo
    try:
        posts = robo.vendidos_dos_posts()
        fixados, marcas = robo.anotar_os_fixados(d)
        abertos = robo.conhecer_os_fixados(d, fixados, marcas, posts)
        vendidos, do_robo = robo._vendidos_dos_fixados(marcas, posts)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    return True, (f"{len(fixados)} fixado(s): {len(do_robo)} do robô, {abertos} aberto(s) agora, "
                  f"{sum(1 for v in vendidos if v)} com venda pelos vídeos em {robo.DIAS_DAS_VENDAS_DOS_FIXADOS} dias")


MAXIMO_DO_PERFIL = 6


def perfil_no_explorar(d, argumento=""):
    """
    O passo perfil:N: abre N vídeos do Perfil ao acaso, só olhando, e guarda num caso os prints de cada um dentro do app
    (robo_shopee_video.olhar_videos_do_perfil). No log, só os números.
    """
    import robo_shopee_video as robo
    quantos = int(argumento) if argumento.isdigit() else 0 if argumento else robo.VIDEOS_PARA_OLHAR
    if not 1 <= quantos <= MAXIMO_DO_PERFIL:
        return False, f"perfil:N, com N de 1 a {MAXIMO_DO_PERFIL}"
    try:
        olhados = robo.olhar_videos_do_perfil(d, quantos)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    return True, (f"{len(olhados)} vídeo(s) aberto(s): {sum(v['produto'] for v in olhados)} com produto, "
                  f"{sum(v['rotulo_de_ia'] for v in olhados)} com o Rótulo de IA")


def avisos_no_explorar(d, argumento=""):
    """
    O passo avisos:DESDE[:A_PARTIR_DE] do explorar: as Notificações da Shopee lidas para trás, só rolando, e os avisos e os
    comentários num caso (robo_shopee_video.ler_os_avisos_antigos). No log, só os números.
    """
    import robo_shopee_video as robo
    desde, _, a_partir_de = argumento.partition(":")
    data = re.compile(r"20\d\d-\d\d-\d\d")
    if not data.fullmatch(desde) or a_partir_de and not data.fullmatch(a_partir_de):
        return False, "avisos:AAAA-MM-DD ou avisos:AAAA-MM-DD:AAAA-MM-DD"
    comeco = cursos_robo.agora_em_texto()

    def continuar():
        cursos_robo.anotar_o_sinal()
        return not cursos_robo.pediram_o_celular(comeco, menos_de="explorar")
    try:
        lido = robo.ler_os_avisos_antigos(d, desde, a_partir_de, continuar)
    except robo.Verificacao:
        return False, "a Verificação da Shopee na tela"
    except robo.Parada as e:
        return False, str(e)
    return robo.guardar_os_avisos_antigos(lido), (
        f"{lido['linhas']} linha(s) lida(s), até {lido['ate'][:10] or '?'}; {len(lido['avisos'])} aviso(s) da Shopee e "
        f"{len(lido['comentarios'])} comentário(s) no caso; {lido['saltos']} salto(s); parou por: {lido['fim']}")


# O passo destaque:N do explorar conta, na hora, os Vídeos em Destaque de até N produtos dos próximos vídeos da fonte, como o
# robô faz nas folgas (robo_shopee_video.contar_os_destaques), e guarda cada contagem, que a escolha do vídeo olha. A última
# tela de cada um vai aos casos. Resposta do Rafael (24/12/2026, P461 1): DECISOES.md, Shopee Vídeo.
MAXIMO_DE_DESTAQUES = 8


def destaque_no_explorar(d, argumento=""):
    """O passo destaque:N (P461 1), só olhando: a página de até N produtos, sem curtir. No log, só os números."""
    import robo_shopee_video as robo
    quantos = int(argumento) if argumento.isdigit() else 0 if argumento else robo.DESTAQUES_POR_RODADA
    if not 1 <= quantos <= MAXIMO_DE_DESTAQUES:
        return False, f"destaque:N, com N de 1 a {MAXIMO_DE_DESTAQUES}"

    def guardar_a_tela(numero, resultado):
        cursos_robo.anotar_o_sinal()
        casos_robo.guardar(d, "explorar", "tela", f"produto {numero}: {resultado}", passo="destaque")
    return True, robo.contar_os_destaques(d, robo.ler_config(), limite=quantos, depois_de_cada=guardar_a_tela)


def app_do_abrir(argumento):
    """O app do passo abrir ou entrar: "curso:N" (o curso N da lista dos guardados para depois) conta como o curso."""
    return argumento.lower().split(":", 1)[0].strip()


def _passo_do_curso_guardado(d, nome, argumento):
    """
    abrir:curso e entrar:curso (o curso que o robô grava) ou abrir:curso:N e entrar:curso:N, o curso N da lista dos
    cursos guardados para depois (pedido de 13/12/2026, às 16:16: o Claude conhece os cursos guardados antes de
    eles entrarem na fila). O log diz só o número, nunca o link, o nome ou o login.
    """
    resto = argumento.split(":", 1)[1].strip() if ":" in argumento else ""
    if resto and not resto.isdigit():
        return False, f"{nome}:curso:N pede o número do curso na lista dos guardados (1, 2...)"
    if nome == "abrir":
        return cursos_robo.abrir_o_curso(d, int(resto)) if resto else cursos_robo.abrir_o_curso(d)
    if resto:
        return cursos_robo.entrar_no_curso(d, escrever, achar, numero=int(resto))
    return cursos_robo.entrar_no_curso(d, escrever, achar)


def fazer_passo(d, nome, argumento):
    """Faz um passo. Devolve (deu certo, o que dizer no log)."""
    if nome in ("abrir", "entrar") and app_do_abrir(argumento) == "curso":
        return _passo_do_curso_guardado(d, nome, argumento)
    if nome == "entrar":
        return False, "entrar só entra no curso (entrar:curso ou entrar:curso:N)"
    if nome == "abrir":
        pacote = APPS_DO_EXPLORAR.get(argumento.lower())
        if not pacote:
            return False, ("abrir abre a Shopee (abrir), o Google Flow (abrir:flow), o Chrome (abrir:chrome) "
                           "ou o curso (abrir:curso, ou abrir:curso:N, o N da lista dos guardados)")
        d.app_start(pacote, wait=True)
        if pacote != cursos_robo.PACOTE_DO_CHROME:
            return True, "app aberto"
        # O Chrome sempre em pé, como na noite do curso (cursos_robo.chrome_em_pe).
        em_pe = cursos_robo.chrome_em_pe(d, time.sleep)
        return em_pe != cursos_robo.CHROME_DEITADO, (f"app aberto ({em_pe})" if em_pe else "app aberto")
    if nome == "afiliado":
        return abrir_o_site_do_afiliado(d, argumento)
    if nome == "fechar":
        d.app_stop(PACOTE)
        return True, "app fechado"
    if nome == "pagina-inicial":
        abrir_pagina_inicial(d)
        time.sleep(SEGUNDOS_DA_PAGINA)
        return True, "página inicial aberta pelo link"
    if nome in ("tocar", TOCAR_SE_HOUVER):
        if eh_alvo_proibido(argumento):
            return False, RECUSA
        tela = d.dump_hierarchy()
        ponto = achar(tela, argumento)
        if not ponto:
            return (True, "não está na tela: segue") if nome == TOCAR_SE_HOUVER else (False, "não achei na tela")
        x, y = ponto
        if proibido_no_ponto(tela, x, y):
            return False, RECUSA
        if gerar_com_custo(tela, x, y):
            return False, RECUSA_DO_GERAR
        if muda_a_conta(tela, x, y):
            return False, RECUSA_DO_AFILIADO
        if toca_em_rascunhos(tela, x, y):
            ok, resultado = conferir_tela_final(d, db.ler_config(CHAVE_TESTE, {}))
            if not ok:
                return False, resultado
        d.click(x, y)
        return True, f"tocado em {ponto}"
    if nome in ("xy", "toque"):
        x, y = (int(n) for n in argumento.split(","))
        tela = d.dump_hierarchy()
        if proibido_no_ponto(tela, x, y):
            return False, RECUSA
        if gerar_com_custo(tela, x, y):
            return False, RECUSA_DO_GERAR
        if muda_a_conta(tela, x, y):
            return False, RECUSA_DO_AFILIADO
        if toca_em_rascunhos(tela, x, y):
            ok, resultado = conferir_tela_final(d, db.ler_config(CHAVE_TESTE, {}))
            if not ok:
                return False, resultado
        d.click(x, y)
        return _com_as_fotos(d, f"tocado em ({x},{y})") if nome == "toque" else (True, f"tocado em ({x},{y})")
    if nome == "tecla":
        return tecla_no_player(d, argumento)
    if nome in ("voltar", "inicio"):
        d.press("back" if nome == "voltar" else "home")
        return True, "tecla apertada"
    if nome == "rolar":
        rolar(d, para_cima=argumento == "cima")
        return True, "rolado"
    if nome == "arrastar":
        try:
            x1, y1, x2, y2 = (int(n) for n in argumento.split(","))
        except ValueError:
            return False, "arrastar pede X1,Y1,X2,Y2"
        return arrastar(d, x1, y1, x2, y2)
    if nome == "aumentar":
        try:
            x, y, de, ate = (int(n) for n in argumento.split(","))
        except ValueError:
            return False, "aumentar pede X,Y,DE,ATE"
        return dois_dedos(d, x, y, de, ate)
    if nome == "gravar":
        return gravar_no_explorar(d, argumento)
    if nome == "volume":
        return cursos_robo.volume_no_explorar(d, argumento)
    if nome == "midia":
        return cursos_robo.midia_no_explorar(d, argumento)
    if nome == "curso":
        return cursos_robo.curso_no_explorar(d, argumento)
    if nome == "mais-vendidos":
        return mais_vendidos_no_explorar(d)
    if nome == "campanhas":
        return campanhas_no_explorar(d)
    if nome == "exclusivas":
        return exclusivas_no_explorar(d)
    if nome == "perfil-novo":
        return perfil_novo_no_explorar(d, argumento)
    if nome == "saude":
        return saude_no_explorar(d)
    if nome == "treino":
        return treino_no_explorar(d)
    if nome == "respostas":
        return respostas_no_explorar(d)
    if nome == "cliques":
        return cliques_no_explorar(d, argumento)
    if nome == "grade":
        return grade_no_explorar(d, argumento)
    if nome == "fixar":
        return fixar_no_explorar(d, argumento)
    if nome == "fixados":
        return fixados_no_explorar(d)
    if nome == "perfil":
        return perfil_no_explorar(d, argumento)
    if nome == "avisos":
        return avisos_no_explorar(d, argumento)
    if nome == "vitrine":
        return vitrine_no_explorar(d, argumento)
    if nome == "destaque":
        return destaque_no_explorar(d, argumento)
    if nome == "ajudante":
        # O ajudante do celular (P383 1): ajudante:instalar e ajudante:testar (celular_robo).
        if argumento == "testar":
            return celular_robo.testar_o_ajudante()
        if argumento in ("", "instalar"):
            return instalar_o_ajudante_no_explorar(d)
        return False, "ajudante pede instalar ou testar"
    if nome == "caso":
        pasta = casos_robo.guardar(d, "explorar", "tela", argumento or "tela do explorar", passo="explorar")
        return (True, "tela guardada para o Claude (casos_robo.yml exportar)") if pasta else (
            False, "a tela não foi guardada")
    if nome == "esperar":
        time.sleep(min(float(argumento or 1), MAXIMO_ESPERA))
        return True, "esperado"
    if nome == "escrever":
        escrever(d, argumento)
        return True, "escrito"
    if nome == "foto" and argumento == "apagar":
        tirar_foto_da_galeria(d)
        return True, "foto da busca tirada da galeria"
    if nome == "video" and argumento == "apagar":
        caminho = f"{GALERIA}/{NOME_NA_GALERIA}"
        d.shell(["rm", "-f", caminho])
        d.shell(["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", "file://" + caminho])
        return True, "vídeo do teste tirado da galeria"
    if nome == "foto":
        video = video_do_teste()
        if not video:
            return False, "nenhum vídeo da fonte do painel com arquivo e link"
        foto = anuncio_do_produto(video).get("foto")
        if not foto:
            return False, "sem a foto do anúncio: o link não diz o produto (link de vídeo) ou a API não deu a foto"
        return ((True, "foto do anúncio na galeria") if por_foto_na_galeria(d, foto)
                else (False, "a foto do anúncio não apareceu na galeria"))
    if nome in ("link", "video", "titulo", "comentario", "ia", "curtir", "produto", "conferir", "postar"):
        escolher = nome == "video" and argumento in ("novo", "link-de-video")
        video = video_do_teste(novo=escolher, de_video=escolher and argumento == "link-de-video")
        if not video:
            return False, "nenhum vídeo da fonte do painel com arquivo e link"
        if nome == "link":
            return True, f"aberto: {abrir_link(d, video['link'])}"
        if nome == "titulo":
            return escrever_titulo(d, video)
        if nome == "comentario":
            return mandar_comentario(video)
        if nome == "ia":
            return ia_confere_produto(video)
        if nome == "curtir":
            return curtir(d, video)
        if nome == "produto":
            return adicionar_produto(d, video)
        if nome == "conferir":
            return conferir_tela_final(d, video)
        if nome == "postar":
            return postar(d, video)
        if argumento == "editado":
            return por_editado_na_galeria(d, video)
        return ((True, "vídeo na galeria") if por_na_galeria(d, video["arquivo"])
                else (False, "o vídeo não apareceu na galeria"))
    if nome == "legenda":
        # Sem argumento, compara com o título guardado pelo passo titulo; com ele, com o texto dado.
        titulo = argumento or (db.ler_config(CHAVE_TESTE, {}) or {}).get("titulo") or ""
        tela = d.dump_hierarchy()
        contador = next((el["texto"] for el in elementos(tela) if el["id"] == "tv_content_num"), "")
        emojis = sum(ord(c) > 0xFFFF for c in titulo)
        return True, (f"pela cópia: {comparar_legenda(legenda_copiada(d), titulo)} | pela acessibilidade: "
                      f"{comparar_legenda(legenda_lida(d), titulo)} | pelo retrato da tela: "
                      f"{comparar_legenda(legenda_na_tela(tela), titulo)}") + (
            f"; contador do app: {contador}" if re.fullmatch(r"[\d/ ]+", contador or "") else "") + (
            f"; {emojis} emoji(s) de fora do plano básico no título")
    if nome == "colar":
        colar(d, argumento)
        return True, "colado"
    if nome == "copiado":
        texto, link = texto_copiado(d), link_copiado(d)
        if link:
            return True, f"link da Shopee copiado ({len(link)} caracteres, num texto de {len(texto)})"
        return False, ("nada copiado, ou o Android não deixou ler" if not texto
                       else f"o copiado ({len(texto)} caracteres) não tem link da Shopee")
    if nome == "print":
        legenda = LEGENDA_PRINT_POSTAR if argumento == "postar" else LEGENDA_PRINT
        return ((True, "print mandado no privado") if mandar_print(d, legenda)
                else (False, "o Telegram recusou o print"))
    return True, "só a tela"


def conectar(celular=False):
    """
    O Android pelo uiautomator2, que lê a tela mesmo com vídeo tocando (o uiautomator do
    adb trava): o celular guardado (celular=True) ou o Android virtual.
    """
    import uiautomator2
    if celular:
        return uiautomator2.connect(celular_robo.endereco())
    av.android_ligado()
    return uiautomator2.connect(av.ENDERECO_ADB)


def horario_das_rodadas():
    """
    (início, fim) das rodadas no celular, em horas de Brasília: o Horário do Robô 🕗 do painel, sem a madrugada do
    curso enquanto ele não termina (P296 1, cursos_robo.horario_do_robo).
    """
    config = db.ler_config(CHAVE_PAINEL, {}) or {}
    return cursos_robo.horario_do_robo(config.get("robo_inicio", HORARIO_DAS_RODADAS[0]),
                                       config.get("robo_fim", HORARIO_DAS_RODADAS[1]))


def no_horario_das_rodadas(agora=None):
    inicio, fim = horario_das_rodadas()
    return inicio <= (agora or datetime.now(fuso_horario)).hour < fim


# Quanto o explorar no celular espera o robô automático soltar o celular, olhando a trava a
# cada PAUSA_DA_ESPERA: um rascunho leva até a rodada inteira, e o explorar que desiste na
# hora quase nunca acha o celular livre num dia de rascunhos seguidos. Cabe no tempo do
# comando do android.yml (25 min), com o explorar depois.
ESPERA_DO_CELULAR = 15 * 60
PAUSA_DA_ESPERA = 15


# De madrugada, fora do Horário do Robô, o explorar mexe só no Chrome do curso (P294 1, 22/11/2026), enquanto o
# curso não termina (cursos_robo.em_andamento) e até as 3h45 (cursos_robo.na_madrugada): o 1º passo abre o
# curso ou o Chrome, só estes passos valem, e os que mexem no que está na tela conferem antes que o Chrome está na
# frente. A Shopee continua sem ser aberta de madrugada, como desde 18/10, e o celular fica mudo enquanto isso.
PASSOS_DA_MADRUGADA = {"abrir", "entrar", "gravar", "volume", "midia", "caso", "esperar", "tela", "xy", "toque", "tecla", "tocar",
                       TOCAR_SE_HOUVER, "rolar", "arrastar", "aumentar", "voltar", "inicio", "curso"}
APPS_DA_MADRUGADA = {"curso", "chrome"}
MEXEM_NA_TELA = {"entrar", "xy", "toque", "tecla", "tocar", TOCAR_SE_HOUVER, "rolar", "arrastar", "aumentar", "voltar"}


def recusa_da_madrugada(passos, agora=None):
    """
    Fora do Horário do Robô: por que o explorar não pode mexer no celular agora (P294 1). None quando pode, na
    madrugada do curso, com o 1º passo abrindo o curso ou o Chrome e só os passos dele.
    """
    if not cursos_robo.em_andamento(agora):
        return "sem curso por gravar"
    if not cursos_robo.na_madrugada(db.ler_config(CHAVE_PAINEL, {}) or {}, agora):
        return "fora da madrugada do curso (até as 3h45)"
    if not passos or passos[0][0] != "abrir" or app_do_abrir(passos[0][1]) not in APPS_DA_MADRUGADA:
        return "de madrugada, o 1º passo abre o curso ou o Chrome (abrir:curso ou abrir:chrome)"
    for nome, argumento in passos:
        if nome not in PASSOS_DA_MADRUGADA or (nome == "abrir" and app_do_abrir(argumento) not in APPS_DA_MADRUGADA):
            return f"de madrugada, só os passos do Chrome do curso (o passo {nome} não)"
    return None


# A janela que a instalação do ajudante do celular pode deixar na frente: o instalador de pacotes ou o Play Protect.
APPS_DA_INSTALACAO = ("com.android.packageinstaller", "com.google.android.packageinstaller", "com.android.vending",
                      "com.google.android.gms")


def instalar_o_ajudante_no_explorar(d):
    """
    O passo ajudante:instalar (P383 1): o servidor instala o ajudante, com o vigia do aviso do Play Protect. Sem
    instalar, a tela vai aos casos (o Claude vê a janela que apareceu), e a janela da instalação que ficou na frente
    sai pela tecla voltar, sem escolher nada nela, para não tampar a aula do curso.
    """
    ok, frase = celular_robo.instalar_o_ajudante(vigia=lambda: tocar_no_play_protect(d))
    if not ok and d is not None:
        casos_robo.guardar(d, "explorar", "tela", f"ajudante do celular: {frase}", passo="explorar")
        if cursos_robo.app_da_frente(d) in APPS_DA_INSTALACAO:
            d.press("back")
            frase += "; a janela da instalação saiu pela tecla voltar"
    return ok, frase


def tocar_no_play_protect(d):
    """
    Na instalação do ajudante do celular (P383 1), o aviso do Play Protect: toca no 1º dos BOTOES_DO_PLAY_PROTECT
    que está na tela, pelo texto exato ("Instalar mesmo assim" antes de "Mais detalhes"), e em nada mais. Devolve
    quantos toques deu (0 ou 1).
    """
    try:
        lista = elementos(d.dump_hierarchy())
    except Exception:
        return 0
    for botao in celular_robo.BOTOES_DO_PLAY_PROTECT:
        for el in lista:
            if (el["texto"] or "").strip() == botao:
                x1, y1, x2, y2 = el["caixa"]
                d.click((x1 + x2) // 2, (y1 + y2) // 2)
                return 1
    return 0


def mexe_na_tela(nome, argumento):
    """
    O passo mexe no app que está na frente (o vídeo do Chrome também: midia:pausar e midia:tocar; e a aula aberta
    pela barra ou pelo Próximo: curso:abrir:N e curso:proximo)?
    """
    return nome in MEXEM_NA_TELA or (nome == "midia" and bool(argumento)) or (
        nome == "curso" and cursos_robo.toca_aula(nome, argumento))


def chrome_na_frente(d):
    return cursos_robo.app_da_frente(d) == cursos_robo.PACOTE_DO_CHROME


def _passos_ou_nada(texto):
    try:
        return separar_passos(texto)
    except ValueError:
        return []


def _recusar_fora_do_horario(recusa):
    inicio, fim = horario_das_rodadas()
    print(f"celular: fora do horário das rodadas ({inicio}h às {fim}h de Brasília): {recusa}; nada foi tocado")
    return None


def explorar(texto, d=None, celular=False):
    """
    Faz os passos e descreve a tela depois de cada um. Para no primeiro que falhar
    e na Verificação da Shopee. True se todos deram certo, False se um falhou ou a
    verificação apareceu e None se nem começou (passo desconhecido, Android desligado ou
    o robô automático no celular por mais que ESPERA_DO_CELULAR).

    O log do Actions é público: nele só entram as linhas do próprio explorar (a forma
    da tela, estados e números). O log dos módulos que ele usa fica calado, porque a
    IA registra os endereços que chama, com o código da sessão de envio do vídeo.
    """
    logging.disable(logging.CRITICAL)
    try:
        if celular and d is None and _pede_entre_as_aulas(texto):
            return _explorar_entre_as_aulas(texto.split(";", 1)[1] if ";" in texto else "")
        if celular and d is None:
            # A gravação do curso solta o celular, como para o robô. O explorar que não vai mexer no celular (fora do
            # Horário do Robô, sem ser só o Chrome do curso) não para a aula. A vez da gravação só atende o pedido
            # feito depois do começo da aula dela (pediram_o_celular), e o painel liga a vez seguinte logo depois da
            # que parou pelo código novo do deploy: com a gravação no ar, o pedido vai de novo a cada volta da espera.
            # Em 13/12/2026, às 17:28, o explorar começou no intervalo entre as duas vezes, não pediu, e esperou os
            # 15 min com a aula da vez nova gravando.
            ja_pediu = False
            tentativas = ESPERA_DO_CELULAR // PAUSA_DA_ESPERA + 1
            for tentativa in range(tentativas):
                if cursos_robo.gravando():
                    recusa = None if no_horario_das_rodadas() else recusa_da_madrugada(_passos_ou_nada(texto))
                    if recusa:
                        return _recusar_fora_do_horario(recusa)
                    if ja_pediu:
                        cursos_robo.pedir_o_celular("explorar")
                    else:
                        cursos_robo.liberar_para_o_robo("explorar")
                        ja_pediu = True
                with celular_robo.trava() as livre:
                    if livre:
                        return _explorar(texto, d, celular)
                if tentativa == 0:
                    print(f"celular: o robô automático está tocando no celular; esperando ele soltar "
                          f"(até {ESPERA_DO_CELULAR // 60} min)")
                if tentativa < tentativas - 1:
                    time.sleep(PAUSA_DA_ESPERA)
            print("celular: o robô automático continua tocando no celular; nada foi tocado")
            return None
        return _explorar(texto, d, celular)
    finally:
        logging.disable(logging.NOTSET)


# O passo entre-aulas, antes dos outros: o explorar espera a aula que grava acabar inteira, até ESPERA_ENTRE_AULAS s, e a
# vez do curso só volta depois dele (cursos_robo.pedir_entre_as_aulas). Sem ele, o explorar pede o celular na hora, e a
# aula é gravada de novo. O job do GitHub dá 45 min ao servidor: a espera deixa tempo para os passos.
PASSO_ENTRE_AULAS = "entre-aulas"
ESPERA_ENTRE_AULAS = 28 * 60


def _pede_entre_as_aulas(texto):
    return str(texto or "").split(";", 1)[0].strip().lower() == PASSO_ENTRE_AULAS


def _explorar_entre_as_aulas(passos):
    """Os passos na folga entre uma aula e outra, sem cortar nenhuma; None quando a aula não acabou a tempo."""
    recusa = None if no_horario_das_rodadas() else recusa_da_madrugada(_passos_ou_nada(passos))
    if recusa:
        return _recusar_fora_do_horario(recusa)
    return cursos_robo.entre_as_aulas(lambda: _explorar(passos, None, True), ESPERA_ENTRE_AULAS, PAUSA_DA_ESPERA)


def menu_do_explorar(d, passos):
    """
    O Menu de acessibilidade (P333 1) no explorar do celular: ligado nos passos do Chrome do curso, como na noite (sem
    ele, o Chrome 158 não mostra a página à leitura da tela), e desligado nos outros, antes da Shopee. Só o estado vai
    ao log.
    """
    do_curso = any(nome in ("curso", "afiliado", "cliques") or (nome == "abrir" and app_do_abrir(argumento) in APPS_DA_MADRUGADA)
                   for nome, argumento in passos)
    feito = cursos_robo.menu_do_curso(d) if do_curso else celular_robo.desligar_o_menu(d)
    if feito and feito != celular_robo.MENU_JA_LIGADO:
        print(f"acessibilidade: {feito}")
    return feito


def tela_em_pe(d, pausa=None):
    """
    A tela do celular sempre em pé (P301 2, 26/11/2026; DECISOES.md, Trabalho com o Claude): o explorar no celular a
    põe em pé antes dos passos, como a rodada do robô e a noite do curso. Só o estado vai ao log.
    """
    feito = celular_robo.deixar_a_tela_em_pe(d)
    if feito == celular_robo.POSTA_EM_PE:
        print("tela: posta em pé (rotação automática desligada, P301 2)")
        # Posta em pé, o app leva um instante para desenhar a tela de novo.
        (pausa or time.sleep)(2)
    elif feito == celular_robo.NAO_FICOU_EM_PE:
        print("tela: não ficou em pé (a rotação do celular não mudou)")
    # As notificações nunca descem por cima da tela (P344): só o estado vai ao log.
    escondidas = celular_robo.esconder_as_notificacoes(d)
    if escondidas in (celular_robo.ESCONDIDAS, celular_robo.NAO_FICARAM_ESCONDIDAS):
        print(f"tela: {escondidas} (por cima da tela, P344)")
    return feito


def _explorar(texto, d, celular):
    print("== Explorando o app da Shopee")
    try:
        passos = separar_passos(texto)
    except ValueError as e:
        print(f"passos: {e}")
        return None
    if not passos:
        passos = [("tela", "")]
    da_madrugada, menu = False, False
    if d is None:
        if celular and not celular_robo.conectado():
            print("celular: desconectado; conecte pelo bot (Shopee Vídeo 🎬 → Celular do Robô 📱)")
            return None
        if celular and not no_horario_das_rodadas():
            recusa = recusa_da_madrugada(passos)
            if recusa:
                return _recusar_fora_do_horario(recusa)
            da_madrugada = True
        if celular and av.tela_aberta():
            # O Rafael pode estar mexendo no celular pela tela: o robô não toca junto.
            print("celular: a tela do celular está aberta no privado do Rafael; nada foi tocado")
            return None
        if not celular and not av.android_ligado():
            print("android: desligado; rode o preparar antes")
            return None
        d = conectar(celular)
        if celular:
            tela_em_pe(d)
            menu = True
    if eh_verificacao(_tela(d)):
        return parar_na_verificacao(celular)
    # O vídeo de uma aula pode tocar: de madrugada e nos passos que abrem ou tocam uma aula, o celular fica mudo.
    if not da_madrugada and not any(cursos_robo.toca_aula(nome, argumento) for nome, argumento in passos):
        if menu:
            menu_do_explorar(d, passos)
        return _fazer_os_passos(d, passos, celular)
    print("celular: madrugada do curso (P294 1): só o Chrome do curso, com o celular mudo" if da_madrugada
          else "celular: aula do curso, com o celular mudo")
    try:
        mudo = cursos_robo.calar_o_celular(d)
    except Exception as e:
        mudo, motivo = None, type(e).__name__
    else:
        motivo = "sem o volume do Android"
    if not mudo or mudo[0] != 0:
        print(f"volume: o celular não ficou mudo ({motivo}); nada foi tocado")
        return False
    if menu:
        # O Menu de acessibilidade só com o celular já mudo: o explorar que para antes não muda nada (P333 1).
        menu_do_explorar(d, passos)
    try:
        return _fazer_os_passos(d, passos, celular, da_madrugada=da_madrugada)
    finally:
        try:
            voltou = cursos_robo.devolver_o_volume(d)
        except Exception:
            voltou = False
        print("volume: de volta ao de antes, com nada tocando" if voltou else
              "volume: ficou mudo (algo toca ou o Android não respondeu); a próxima rodada do robô devolve")


def _fazer_os_passos(d, passos, celular, da_madrugada=False):
    # No celular, o explorar cede o celular ao robô da Shopee Vídeo, como a gravação do curso: o sinal renovado a cada
    # passo diz que ele está com o celular, a rodada do robô (ou o botão do painel) o pede (liberar_para_o_robo), e o
    # explorar para antes do passo seguinte, sem tocar em mais nada. Em 24/11/2026, os explorar seguidos das 10:20 às
    # 10:46 seguraram um post aprovado por 34 min. O robô nunca para por causa do Claude (pedido do Rafael de
    # 22/11/2026: DECISOES.md, Trabalho com o Claude).
    inicio = cursos_robo.agora_em_texto()
    try:
        return _os_passos(d, passos, celular, da_madrugada, inicio)
    finally:
        if celular:
            cursos_robo.soltar_o_sinal()


def _os_passos(d, passos, celular, da_madrugada, inicio):
    for numero, (nome, argumento) in enumerate(passos, 1):
        if celular and cursos_robo.pediram_o_celular(inicio, menos_de="explorar"):
            print(f"\n== passo {numero}: {nome} → o robô pediu o celular: o explorar parou aqui, sem tocar em nada")
            return False
        if celular:
            cursos_robo.anotar_o_sinal()
        if da_madrugada and mexe_na_tela(nome, argumento) and not chrome_na_frente(d):
            print(f"\n== passo {numero}: {nome} → o Chrome não está na frente: de madrugada, nada mais é tocado")
            return False
        try:
            ok, resultado = fazer_passo(d, nome, argumento)
        except Exception as e:
            ok, resultado = False, f"erro: {type(e).__name__}"
        print(f"\n== passo {numero}: {nome}{':' + argumento if argumento else ''} → {resultado}")
        if nome != "esperar":
            time.sleep(SEGUNDOS_DEPOIS_DO_PASSO)
        tela = ""
        try:
            atual = d.app_current()
            print(f"app: {atual.get('package', '?')} | tela: {atual.get('activity', '?').rsplit('.', 1)[-1]}")
            tela = d.dump_hierarchy()
            print("\n".join(descrever(tela)) or "  (tela sem elementos)")
        except Exception as e:
            print(f"tela: não deu para ler ({type(e).__name__})")
        if eh_verificacao(tela):
            return parar_na_verificacao(celular)
        if not ok:
            return False
    return True


def parar_na_verificacao(celular):
    """
    Para a exploração na verificação. No celular, manda no privado do Rafael o link da
    tela do celular, para ele resolver de onde estiver. Devolve False (a rodada parou).
    Decisão do Rafael: DECISOES.md, Shopee Vídeo.
    """
    print(AVISO_VERIFICACAO)
    if celular:
        av.abrir_tela(celular=True, verificacao=True)
    return False


def _tela(d):
    """A tela de agora; vazia se não deu para ler (o primeiro passo mostra o erro)."""
    try:
        return d.dump_hierarchy()
    except Exception:
        return ""


def codigo_de_saida(resultado):
    """
    Botão que não está na tela é resposta da exploração, não erro: o workflow só fica
    vermelho (e o GitHub manda e-mail ao Rafael) quando a exploração nem começou.
    """
    return 1 if resultado is None else 0


# As amostras da conferência do produto (video_ia.yml, "conferencia-amostras"): antes de mudar o pedido dela, o Claude vê
# o que a IA responde nos próximos vídeos da fonte, também com o código de um ramo.
AMOSTRAS_DA_CONFERENCIA = 10


def _para_a_amostra(maximo):
    """(arquivo, foto do anúncio, nome, de onde) dos cadernos guardados (caderno_da_edicao) e de até maximo próximos vídeos da fonte."""
    import caderno_da_edicao as caderno        # a edição importa o assistente, que o postador importa
    for marca in caderno.novos(datetime.min, caderno.GUARDADOS):
        pasta = os.path.join(caderno.PASTA, marca)
        try:
            with open(os.path.join(pasta, caderno.DADOS), encoding="utf-8") as dados, open(os.path.join(pasta, caderno.FOTO), "rb") as foto:
                yield os.path.join(pasta, caderno.VIDEO), foto.read(), json.load(dados).get("produto") or "", marca
        except (OSError, ValueError):
            continue
    fonte = (db.ler_config("shopee_video", {}) or {}).get("fonte") or assistente.FONTE_PADRAO
    for _id, arquivo, link, _legenda in assistente.candidatos_nao_usados(fonte):
        if maximo <= 0:
            return
        if not arquivo or not link or not os.path.exists(arquivo) or not arquivo.lower().endswith(".mp4"):
            continue
        anuncio = anuncio_do_produto({"arquivo": arquivo, "link": link})
        if anuncio.get("foto"):
            maximo -= 1
            yield arquivo, anuncio["foto"], anuncio.get("nome") or "", "fonte"


async def _as_respostas(arquivo, foto, nome):
    """
    O que os modelos bons da IA respondem, uma vez cada: ao pedido de hoje, com o vídeo; à comparação dos quadros com a foto do anúncio
    (apelacoes.comparar), com a segunda olhada do que ela achou diferente; e ao pedido em teste, com a foto e o quadro lado a lado.
    """
    async def com_quem(pedido):
        with api_gemini.com_os_melhores(so_eles=True) as conta:
            return await pedido(), conta.modelos

    async def hoje():
        return _json_da_ia(await api_gemini.analisar_video_gemini(arquivo, PROMPT_PRODUTO_COM_FOTO.format(nome=nome),
                                                                  imagens=[(foto, "image/jpeg")]))

    async def comparar():
        quadros = await asyncio.to_thread(apelacoes.quadros_do_video, arquivo, editado=False)
        comparacao = await apelacoes.comparar(quadros, foto, nome) if quadros else {}
        if not comparacao:
            return None
        diferentes = comparacao.get("diferentes") or []
        return {**comparacao, "segunda": await apelacoes.segunda_olhada(quadros, foto, nome, diferentes) if diferentes else []}

    async def em_teste():
        quadros = await asyncio.to_thread(apelacoes.quadros_do_video, arquivo, QUADROS_EM_TESTE, LARGURA_EM_TESTE, False)
        if not quadros or not CONFERENCIA_EM_TESTE:
            return None
        pares = [apelacoes.lado_a_lado(foto, quadros[n]) for n in (1, 3, 5, 7) if n < len(quadros)]
        return _json_da_ia(await api_gemini.gerar_texto_gemini(CONFERENCIA_EM_TESTE.format(nome=nome),
                                                               imagens=[(par, "image/jpeg") for par in pares]))
    nomes = ("hoje", "comparacao", "em_teste")
    return {qual: {"resposta": resposta, "modelos": modelos} for qual, (resposta, modelos) in
            zip(nomes, await asyncio.gather(*(com_quem(pedido) for pedido in (hoje, comparar, em_teste))))}


def amostras_da_conferencia(maximo=AMOSTRAS_DA_CONFERENCIA):
    """
    No servidor: o que os modelos bons da IA respondem à conferência do produto, pelo pedido de hoje, pela comparação dos quadros com a foto
    do anúncio e pelo pedido em teste (CONFERENCIA_EM_TESTE), uma vez cada, nos cadernos guardados e nos próximos vídeos da fonte do robô,
    num caso do Claude (casos_robo) com uma folha de quadros de cada vídeo e a foto do anúncio. Nada muda na fila nem vai a ninguém, e o
    log só tem números. Cada vídeo é guardado logo que acaba: com o servidor cheio, eles levam minutos, e o que passa do tempo da ação
    ainda deixa os de antes.
    """
    pasta = casos_robo.guardar(None, "conferencia", "amostra", "a conferência do produto, para o Claude ver")
    if not pasta:
        print("O caso não abriu")
        return 1
    feitas = []
    for arquivo, foto, nome, de_onde in _para_a_amostra(maximo):
        numero = len(feitas) + 1
        feitas.append({"produto": nome, "de_onde": de_onde, **asyncio.run(_as_respostas(arquivo, foto, nome))})
        videos.folha_de_quadros(arquivo, os.path.join(pasta, f"video_{numero}.jpg"), quantos=8, largura=300)
        with open(os.path.join(pasta, f"anuncio_{numero}.jpg"), "wb") as saida:
            saida.write(foto)
        with open(os.path.join(pasta, "conferencia.json"), "w", encoding="utf-8") as saida:
            json.dump(feitas, saida, ensure_ascii=False, indent=1)

    def conta(qual, recusa):
        respostas = [amostra[qual]["resposta"] for amostra in feitas]
        return f"{sum(bool(recusa(r)) for r in respostas if r)} de outro produto e {sum(not r for r in respostas)} sem resposta"
    quem = Counter(modelo for amostra in feitas for qual in ("hoje", "comparacao", "em_teste") for modelo in amostra[qual]["modelos"])
    print(f"Conferência de {len(feitas)} vídeo(s): hoje, {conta('hoje', lambda r: r.get('confere') is not True)}; pelos quadros, "
          f"{conta('comparacao', lambda r: r.get('segunda'))}; em teste, {conta('em_teste', lambda r: r.get('outro_produto') is not False)}; "
          f"os modelos: {', '.join(f'{modelo} {vezes}' for modelo, vezes in quem.most_common())}")
    return 0 if feitas else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["conferencia-amostras"]:
        logging.disable(logging.CRITICAL)
        # Os outros módulos importam este pelo nome: as amostras rodam nele, e não numa 2ª cópia.
        import postador_shopee_video
        quantos = "".join(sys.argv[2:3])
        sys.exit(postador_shopee_video.amostras_da_conferencia(int(quantos) if quantos.isdigit() else AMOSTRAS_DA_CONFERENCIA))
    if len(sys.argv) >= 2 and sys.argv[1] == "--explorar":
        no_celular = sys.argv[2:3] == ["--celular"]
        passos = " ".join(sys.argv[3:] if no_celular else sys.argv[2:])
        sys.exit(codigo_de_saida(explorar(passos, celular=no_celular)))
    print(__doc__)

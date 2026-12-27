# Lições dos recursos da Shopee Vídeo

O que cada recurso de uma punição ensinou (pedido do Rafael de 26/12/2026, DECISOES.md, Trabalho com o Claude: "é um
aprendizado constante"): o texto que foi, o que a Shopee respondeu e o que muda no próximo. Lido antes de mexer no pedido
que escreve o texto (`apelacoes_shopee_video.py`, `PROMPT`) e a cada resposta nova.

Só regras, resultados e o jeito do texto: nenhum produto, marca, título, link ou texto inteiro (eles ficam no banco e no
relatório cifrado das vendas, "# As punições").

## O que a Shopee diz

- A equipe dela lê o vídeo e o texto. O recurso **com a justificativa insuficiente ou repetido sem informação nova** pode
  ser recusado sem análise (artigo 163016). As dicas dela: claro, objetivo, com argumentos concretos, sem repetir o pedido
  de antes (191300). A resposta sai em 1 a 3 dias (185963); a de 30/11, aceita, saiu em 34 minutos, e a de 26/12, em 1h10.
- Produto Irrelevante é o vídeo que **não mostra exatamente o produto anexado**: outro produto, um parecido, um link sem
  relação ou a variação que ninguém diz (194521). O forte é o mesmo produto, marca, modelo, cor, tamanho, material e
  variação, com a quantidade clara no kit (191825).
- Ela olha o produto mostrado **e também o citado na fala, na legenda e na descrição** do post (e-mail dela de
  26/06/2026). Com mais da metade dos produtos do vídeo irrelevantes, 1 ponto; com menos, só os links saem (14/04/2026).
- No vídeo feito por IA, um detalhe pequeno trocado (cor, logo, estampa, costura, peça) já conta como outro produto
  (224504).
- O resultado chega em **Notificações → Lives, Vídeos e Prêmios**, com a data e a hora em que o recurso foi enviado (não as
  do post): "O recurso para o vídeo em "..." foi analisado. O vídeo não pode ser restaurado porque viola as Diretrizes da
  Comunidade", ou "O vídeo que você apelou em "..." foi restaurado". **O porquê não vem em lugar nenhum**: nem ali, nem na
  Saúde do Vídeo, nem por e-mail. A lista guarda só 30 dias (lida inteira em 26/12, com o passo `avisos:DESDE` do explorar,
  `postador_shopee_video.py`): os recursos de abril a agosto não têm mais como ser conferidos.

## Como o texto sai

1. **Diz onde olhar.** Começa pelo segundo do vídeo em que o produto aparece de perto. Quem lê tem o vídeo aberto e pouco
   tempo.
2. **Diz o que é igual, detalhe por detalhe.** A cor, o desenho, a sola, as peças, a quantidade do kit: o que se confere
   com a foto do anúncio ao lado.
3. **Explica o que é e para que serve** quando o nome do produto pode enganar quem lê. Dois dos três recursos aceitos com
   o texto conhecido fizeram isso.
4. **Diz que nenhum outro produto aparece**, quando é verdade e cabe: é a própria regra da punição.
5. **Fecha com o porquê da regra**, quando nada difere e cabe: quem compra pelo link recebe o que viu no vídeo.
6. **Só o que se vê.** Fora: que o vídeo foi conferido antes do post, a certeza de quem posta, que foi engano ou falso
   positivo, o pedido de revisão, o olá e o obrigado. Nada disso prova alguma coisa, e o campo só tem 200 letras.
7. **O que não bate fica fora do texto e vai ao Rafael**, no aviso do recurso. Com um detalhe trocado de verdade, a chance
   é pequena com qualquer texto, e o melhor é o vídeo não ter ido.
8. **Um parágrafo só, com frases curtas e no tom de gente.**

Os argumentos que o Rafael pedia à outra IA (mensagem dele de 26/12, 18h59) são os de cima: o produto do vídeo é o do link, a
oferta não induz ninguém ao erro, até 200 letras, tom breve e humano, sem pedir a revisão. Só um ficou de fora: dizer que o
vídeo não violou as diretrizes. É o que a pessoa da Shopee está julgando, e as letras valem mais com um detalhe.

## Cada recurso e o que ensinou

| Punição | Resposta | O que o texto dizia | O que ensinou |
|---|---|---|---|
| 05/10, produto | aceito | o produto certo, sem outro no vídeo | dizer que só ele aparece |
| 06/10, contrafeito | aceito | o texto não ficou guardado | sem lição |
| 23/10, produto | aceito | o que o produto é, para um nome que confunde | explicar o produto vale mais que "é o mesmo" |
| 25/10, produto e propriedade intelectual | recusados | os textos não ficaram guardados | sem lição |
| 03/11, produto | recusado | "exatamente" o do anúncio, para que serve e o pedido de revisão | dizer que é igual não prova |
| 30/11, produto | aceito | do que o kit é composto e para que serve | as peças do kit, uma por uma |
| 26/12, produto | recusado | "mesmo item", e metade sobre a conferência de antes do post | nada que se confira; e o vídeo, feito por IA, tinha a etiqueta trocada |

Os cinco textos que o Rafael escrevia com outra IA, de fevereiro a agosto de 2026 (a mensagem dele de 26/12), ainda sem
a resposta de cada um:

| Texto | O que serve | O que sai |
|---|---|---|
| abril, um kit | só as peças do link, sem item a mais | "houve um engano", o pedido de revisão e o por favor |
| abril, um móvel | o produto em uso e sem outro em destaque: nada sobra | faltou um detalhe para conferir |
| maio, uma roupa | sem outro produto | "falso positivo" e "correspondência perfeita" |
| agosto, um item de cama | só ele aparece no vídeo | o pedido para reativar |
| camisola (data incerta) | o nome do produto | o olá, o pedido, o obrigado e o "aguardo": quase metade |

## A cada resposta da Shopee

1. O registro mostra "punição: resultado do recurso" (aceito ou recusado, a regra e quantas horas levou), e a recusa deixa
   a tela dela num caso ("punição: tela do recurso recusado").
2. Ler o texto e o resultado no relatório cifrado das vendas, com o vídeo aberto ao lado da foto do anúncio: o recusado
   tinha mesmo uma diferença? Ou o texto não provou o que dava para provar?
3. Uma linha na tabela, e a regra nova, se houver, no pedido à IA, com o teste. A IA já recebe sozinha os 2 últimos
   aceitos e os 2 últimos recusados da mesma regra.

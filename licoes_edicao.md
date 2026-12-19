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
   detecções soltas (9% das amostras) e pôs as ênfases a 60% da altura, onde fica a legenda do robô. Corrigido
   descendo a âncora para que elas ficassem logo abaixo, na faixa livre de 66% a 77% da altura (acima da área do
   cartão do produto do app). **Regra:** sem pessoa de frente, conferir nos quadros onde cada ênfase caiu antes do
   render final e fixar a altura na faixa livre. Com pouco espaço, a palavra grande encolhe (ficou a 50%): usar uma
   palavra só, sem as pequenas, nesse trecho.

## Som

3. **Os efeitos sonoros saíram altos demais.** Com a voz em −14 LUFS e uma música por baixo, os volumes de partida
   deram a mediana a −5,5 dB da voz, contra o alvo de −8 a −10, e 2 dos 6 fora da faixa. Corrigido baixando uns
   4 dB e refazendo só o som. **Regra:** começar com o whoosh curto em 0,14, o clique suave em 0,5 e o pop em 0,16, e
   medir depois do render. Deu −11 dB de mediana, os 6 na faixa.

## Conferências

4. **A "borda escura" da conferência veio do original.** A varredura apontou 25 quadros (0,7 a 1,5 s) com a borda
   direita escura: era a faixa escura da própria capa do robô, que já estava no vídeo. **Regra:** antes de corrigir
   uma borda, comparar com o mesmo trecho do original.

## Ambiente do Claude

5. **O render não carregava as letras do Google.** O navegador do Remotion sai sem o proxy deste ambiente e recusava
   o certificado (a renderização parou por tempo esgotado). Corrigido usando o Chromium já instalado com o proxy do
   ambiente, ajustado só na instalação de teste. **Regra:** num ambiente novo, configurar o navegador e o proxy antes
   do 1º render.

# PR só de avisos: nunca fazer merge

Este PR existe só para o GitHub acordar a conversa do Claude na hora em que um vídeo de IA fica esperando a edição dele (P426 1, DECISOES.md, Trabalho com o Claude).

- O servidor dispara o `edicao_claude.yml` com a ação `chamar`, pela chave do GitHub que o Rafael criou.
- O workflow leva o vídeo cifrado ao ramo de ida e deixa um comentário automático aqui, só com a contagem.
- O comentário acorda a conversa do Claude, que está inscrita neste PR.

O PR fica entre dois ramos só dele (`avisos-claude` → `avisos-claude-base`), longe da `main`. Nada daqui vai ao ar, e o CI não roda nele.

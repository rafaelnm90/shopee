#!/bin/bash
# O celular e a voz dos tutoriais, pelo GitHub Actions (daqui não há acesso ao servidor). Da raiz do repositório:
#
#   .claude/tutoriais/motor/celular.sh passos ARQUIVO PASTA   os passos do arquivo no Motorola (tutorial_celular.py), entre
#                                                             uma aula do curso e outra, das 4h em diante; a filmagem, as
#                                                             fotos e o passos.json vão, abertos, à PASTA
#   .claude/tutoriais/motor/celular.sh vozes VIDEO [PEDIDO...]  as falas do roteiro (todas ou só esses pedidos) na voz do
#                                                             canal, só pela chave grátis, vão a VIDEO/vozes/
#
# O servidor roda o código do ramo de agora: mudou o tutorial_celular.py, git push antes. O pacote dos casos é o mesmo da
# conversa da Shopee: aqui só abrem os do tutorial, e só eles saem do servidor (tutorial-apagar). O apagar do
# casos_robo.yml é só dela.
set -euo pipefail
REPO=rafaelnm90/shopee; RAMO=$(git branch --show-current); AQUI=$(dirname "$0"); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
hora() { TZ=America/Sao_Paulo date +%H:%M:%S; }
corpo() { python3 -c 'import json,sys; print(json.dumps({"ref": sys.argv[1], "inputs": dict(p.split("=", 1) for p in sys.argv[2:])}))' "$@" > "$T/corpo.json"; }
ultimo() { gh api "repos/$REPO/actions/workflows/$1/runs?branch=$2&per_page=1" --jq '.workflow_runs[0].id // 0'; }
dispara() { # WORKFLOW RAMO, com o corpo.json pronto → o número da rodada
  local antes id; antes=$(ultimo "$1" "$2"); gh api -X POST "repos/$REPO/actions/workflows/$1/dispatches" --input "$T/corpo.json"
  for _ in $(seq 1 20); do sleep 3; id=$(ultimo "$1" "$2"); [ "$id" != "$antes" ] && { echo "$id"; return; }; done
  echo "a rodada do $1 não apareceu" >&2; return 1
}
espera() { # RODADA → espera acabar; falha quando ela falhou
  local s=; for _ in $(seq 1 200); do s=$(gh api "repos/$REPO/actions/runs/$1" --jq '.status+" "+(.conclusion//"")' || true)
    case "$s" in completed*) break;; esac; sleep 15; done
  echo "rodada $1: $s ($(hora))"; [ "$s" = "completed success" ]
}
registro() { # RODADA → o que o servidor disse (só passos e números)
  local j; j=$(gh api "repos/$REPO/actions/runs/$1/jobs" --jq '.jobs[] | select(.name=="tutorial") | .id')
  gh api "repos/$REPO/actions/jobs/$j/logs" | cut -d' ' -f2- | sed -n '/O_QUE:/,/Post job cleanup/p' | grep -v "PASSOS\|O_QUE\|endgroup" | cut -c1-220 || true
}
traz() { # PASTA → os casos do tutorial, abertos, e o servidor limpo
  corpo main acao=exportar; espera "$(dispara casos_robo.yml main)"
  git fetch -q origin +refs/heads/casos-robo:refs/tutorial/casos-robo; git show refs/tutorial/casos-robo:casos.zip.cifrado > "$T/casos.cifrado"
  mkdir -p "$T/abertos" "$1"; python3 casos_robo.py ler "$T/casos.cifrado" "$T/abertos" > /dev/null
  local meus=() outros=0 c
  for c in "$T"/abertos/*/; do c=$(basename "$c"); case "$c" in *-tutorial*) meus+=("$c"); cp -r "$T/abertos/$c" "$1/";; *) outros=$((outros + 1));; esac; done
  echo "do tutorial: ${#meus[@]}; da conversa da Shopee: $outros"
  [ "${#meus[@]}" = 0 ] || { corpo "$RAMO" acao=tutorial-apagar "passos=$(printf '%s\n' "${meus[@]}")"; dispara android.yml "$RAMO" > /dev/null; }
  ls -d "$1"/*/
}
case "${1:-}" in
  passos) corpo "$RAMO" acao=tutorial "passos=$(cat "$2")"; DESTINO=$3;;
  vozes) python3 "$AQUI/voz.py" "$2" "$T/falas.json" "${@:3}"; python3 narracao_shopee_video.py cifrar-falas "$T/falas.json" > "$T/falas.cifrado"
    corpo "$RAMO" acao=tutorial-vozes "passos=$(cat "$T/falas.cifrado")"; DESTINO=$2/vozes;;
  *) sed -n '2,12p' "$0"; exit 1;;
esac
for vez in 1 2 3; do   # uma aula do curso passa de 28 min: a vez que não achou o celular livre não tocou em nada, e outra segue a espera
  R=$(dispara android.yml "$RAMO"); echo "rodada $R ($(hora))"; CERTO=0; espera "$R" || CERTO=1
  registro "$R" | tee "$T/registro"; grep -q "nada foi tocado" "$T/registro" || break
  [ "$vez" != 3 ] || exit 1
done
traz "$DESTINO"; exit $CERTO

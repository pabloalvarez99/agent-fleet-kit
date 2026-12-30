#!/usr/bin/env bash
# prueba vigia-pr: qué CI es roja, cuál sigue en curso y cuál está verde. El gh falso aplica con jq el filtro real.
# Un estado externo (StatusContext: Vercel, CircleCI) no trae status ni conclusion, solo state; y un check cancelado no es verde.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
export HOME=$T PR_DUENOS=$T/duenos.tsv PATH=$T/bin:$H:$PATH FLOTA_REPO=acme/app FLOTA_REPO_WS=acme/tools FLOTA_CWD=$T; mkdir -p "$T/bin"
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
printf '#!/bin/sh\ncase "$1 $2" in "agent list") echo "{\\"result\\":{\\"agents\\":[]}}" ;; *) exit 1 ;; esac\n' >"$T/bin/herdr"
printf '#!/bin/sh\nexit 0\n' >"$T/bin/carga-ok"
cat >"$T/bin/gh" <<'G'
#!/usr/bin/env bash
case "$*" in
  "pr list"*) while [ $# -gt 0 ] && [ "$1" != -q ]; do shift; done; jq -r "$2" "$HOME/prs.json" ;;
  "api repos/"*) : ;;
esac
G
chmod +x "$T/bin/"*
job() { jq -nc --arg n "$1" --arg s "$2" --arg c "$3" --arg t "${4:-2026-01-01T00:00:00Z}" '{__typename:"CheckRun",workflowName:"ci",name:$n,status:$s,conclusion:$c,startedAt:$t}'; }
externo() { jq -nc --arg s "$1" '{__typename:"StatusContext",context:"deploy",state:$s,startedAt:"2026-01-01T00:00:00Z"}'; }
# lanza de verdad el vigía en seco con un PR que tiene esos checks: «app / segundo repo».
que() { jq -sc '[{number:7,headRefOid:"aaaaaaa1",isDraft:false,mergeable:"MERGEABLE",statusCheckRollup:.}]' <<<"$(printf '%s\n' "$@")" >"$T/prs.json"
  local o a b; o=$(VIGIA_CUPO=9 "$H/vigia-pr" --seco 2>/dev/null)
  a=$(sed -nE 's/^lanza ([a-z]+)-7-.*/\1/p' <<<"$o"); b=$(sed -nE 's/^lanza ([a-z]+)-ws7-.*/\1/p' <<<"$o"); echo "${a:-nada} ${b:-nada}"; }
ok=$(job build COMPLETED SUCCESS)
eq "todo verde: pide el verify" "$(que "$ok" "$(externo SUCCESS)")" "verify verify"
eq "un job rojo: se arregla" "$(que "$ok" "$(job test COMPLETED FAILURE)")" "arregla arregla"
eq "un job en curso: espera" "$(que "$ok" "$(job test IN_PROGRESS '')")" "nada nada"
eq "un estado externo en rojo: se arregla" "$(que "$ok" "$(externo FAILURE)")" "arregla arregla"
eq "un estado externo con error: se arregla" "$(que "$ok" "$(externo ERROR)")" "arregla arregla"
eq "un estado externo pendiente: espera" "$(que "$ok" "$(externo PENDING)")" "nada nada"
eq "un job cancelado no es verde" "$(que "$ok" "$(job test COMPLETED CANCELLED)")" "arregla arregla"
eq "un job que se pasó de tiempo no es verde" "$(que "$ok" "$(job test COMPLETED TIMED_OUT)")" "arregla arregla"
eq "cancelado y reemplazado por otro verde: verify" "$(que "$(job test COMPLETED CANCELLED)" "$(job test COMPLETED SUCCESS 2026-01-01T00:05:00Z)")" "verify verify"
eq "un rojo no se tapa con otro check del mismo nombre" "$(que "$(job test COMPLETED FAILURE)" "$(job test COMPLETED SUCCESS 2026-01-01T00:05:00Z)")" "arregla arregla"
eq "omitido y neutral son verdes" "$(que "$ok" "$(job a COMPLETED SKIPPED)" "$(job b COMPLETED NEUTRAL)")" "verify verify"
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

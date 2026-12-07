#!/usr/bin/env bash
# ci-state: ¿terminó verde la CI de ese head? Solo cuentan las corridas que frenan una fusión; un 502 de GitHub se reintenta.
# gh falso (GH): responde cada ruta de la API desde un archivo.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
cat >"$T/gh" <<'G'
#!/usr/bin/env bash
# gh api --paginate <ruta>: corridas → runs.json, jobs de una corrida → jobs-<id>.json, workflows → workflows.json
[ -e "$D/error" ] && { echo "HTTP 404: Not Found" >&2; exit 1; }
[ -e "$D/falla" ] && { n=$(cat "$D/falla"); echo $((n - 1)) >"$D/falla"; [ "$n" -gt 0 ] && { echo "HTTP 502: Bad Gateway" >&2; exit 1; }; }
case "$3" in
  *"/actions/runs?head_sha="*) cat "$D/runs.json" ;;
  *"/actions/runs/"*"/jobs"*) id=${3#*/actions/runs/}; cat "$D/jobs-${id%%/*}.json" ;;
  *"/actions/workflows"*) cat "$D/workflows.json" ;;
  *) echo "ruta inesperada: $3" >&2; exit 1 ;;
esac
G
chmod +x "$T/gh"; export GH=$T/gh D=$T CI_STATE_RETRY_WAIT_S=0
# run <id> <workflow> <número> <evento> <status> <conclusion|''> <nombre>; job <nombre> <conclusion>
run() { printf '{"id":%s,"workflow_id":%s,"run_number":%s,"event":"%s","status":"%s","conclusion":%s,"name":"%s","path":".github/workflows/%s.yml"}' \
  "$1" "$2" "$3" "$4" "$5" "$([ -n "$6" ] && echo "\"$6\"" || echo null)" "$7" "$7"; }
runs() { local IFS=,; echo "{\"workflow_runs\":[$*]}" >"$T/runs.json"; }
job() { printf '{"name":"%s","status":"completed","conclusion":"%s"}' "$1" "$2"; }
jobs() { local id=$1; shift; local IFS=,; echo "{\"jobs\":[$*]}" >"$T/jobs-$id.json"; }
estado() { "$H/ci-state" acme/app "$SHA" >"$T/out" 2>"$T/err"; echo $?; }
echo '{"total_count":1}' >"$T/workflows.json"

runs "$(run 1 10 1 pull_request completed success ci)"; jobs 1 "$(job build success)" "$(job lint skipped)"
eq "todo verde: sale 0" "$(estado) $(tail -1 "$T/out")" "0 FINISHED GREEN: 2 job(s) in 1 run(s) on aaaaaaaa"
eq "una línea por job: estado, corrida y nombre" "$(head -1 "$T/out")" "$(printf 'SUCCESS\t1\tbuild')"
runs "$(run 1 10 1 pull_request completed failure ci)"; jobs 1 "$(job build failure)" "$(job lint success)"
eq "un job rojo: sale 1 y dice cuál" "$(estado) $(tail -1 "$T/out")" "1 NOT FINISHED GREEN: run 1 (ci) FAILURE; build=FAILURE"
runs "$(run 1 10 1 pull_request in_progress '' ci)"; jobs 1 "$(job build success)"
eq "una corrida en curso: sale 1" "$(estado) $(tail -1 "$T/out")" "1 NOT FINISHED GREEN: run 1 (ci) IN_PROGRESS"
runs "$(run 1 10 1 pull_request completed failure ci)" "$(run 2 10 2 pull_request completed success ci)"; jobs 2 "$(job build success)"
eq "por workflow y evento cuenta solo la corrida más nueva" "$(estado)" 0
runs "$(run 2 10 2 pull_request completed success ci)" "$(run 3 11 1 schedule completed failure nightly)"
eq "una corrida de schedule no frena la fusión" "$(estado) $(grep -c $'^IGNORED\t3\tnightly (schedule, FAILURE)' "$T/out")" "0 1"
runs "$(run 2 10 2 pull_request completed failure ci)"; jobs 2 "$(job build success)" "$(job 'ux review (advisory)' failure)"
eq "un job «advisory» en rojo no frena" "$(estado) $(grep -c $'^IGNORED\t2\tux review (advisory) (FAILURE, advisory)' "$T/out")" "0 1"
runs "$(run 2 10 2 pull_request completed success ci)"; jobs 2 "$(job build success)"
echo 1 >"$T/falla"; eq "un 502 de GitHub se reintenta" "$(estado)" 0; rm -f "$T/falla"
touch "$T/error"; eq "otro error de GitHub: sale 2" "$(estado) $(grep -c 'cannot read acme/app aaaaaaaa' "$T/err")" "2 1"; rm "$T/error"
echo '{"workflow_runs":[]}' >"$T/runs.json"
eq "sin corridas en este head: sale 1" "$(estado) $(tail -1 "$T/out")" "1 NOT FINISHED GREEN: no Actions run on aaaaaaaa"
echo '{"total_count":0}' >"$T/workflows.json"
eq "repo sin workflows: nada que esperar, sale 0" "$(estado) $(grep -c '^NO CI CONFIGURED' "$T/out")" "0 1"
eq "sha corto: uso y sale 64" "$("$H/ci-state" acme/app abc >/dev/null 2>&1; echo $?)" 64
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

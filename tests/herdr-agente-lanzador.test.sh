#!/usr/bin/env bash
# herdr-agente + herdr-pendientes: con la carga alta el lanzamiento queda en cola y sale al tiro (sin espera.*),
# herdr-pendientes lo abre al bajar la carga (verify primero, 2 por vuelta), los fix-/flota-/prod- del repo de la flota y
# los verificadores con cupo no esperan, los nombres caben en herdr (≤ 32, minúsculas) y cada sesión corre en
# ag-<nombre>.scope. Todo falso: herdr, carga-ok, systemctl, cuota, rol-de, pr-dueno, brief-lint y sleep.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
mkdir -p "$T/bin" "$T/agentes" "$T/.config/herdr-agente"
touch "$T/.config/herdr-agente/sin-herramientas"
cat >"$T/bin/herdr" <<'HERDR_FALSO'
#!/usr/bin/env bash
case "$1 $2" in
  "tab create") echo "$*" >>"$HOME/tabs"; echo '{"result":{"root_pane":{"pane_id":"p"},"tab":{"tab_id":"t"}}}' ;;
  "pane run") echo "$4" >>"$HOME/pane-runs" ;;
  "agent start") touch "$HOME/agentes/$3" ;;
  "agent get") [ -e "$HOME/agentes/$3" ] && echo '{"result":{"agent":{"agent_status":"working"}}}' || exit 1 ;;
  "agent read") echo "bypass permissions on" ;;
  "agent list") jq -n --rawfile l "$HOME/lista" '{result: {agents: [$l | split("\n")[] | select(. != "") | {name: ., agent_status: "working"}]}}' ;;
esac
HERDR_FALSO
printf '#!/bin/sh\n[ -s "$HOME/carga" ] || exit 0; cat "$HOME/carga"; exit 1\n' >"$T/bin/carga-ok"
cat >"$T/bin/systemctl" <<'SYSTEMCTL_FALSO'
#!/bin/sh
echo "$*" >>"$HOME/systemctl"
# La edad del scope sale de $HOME/edad, en segundos. Un «0» fijo lo hacía nacer con la máquina, y en una recién
# encendida (un runner de CI) ningún scope llegaba a los 10 min.
case "$*" in
  *list-units*) cat "$HOME/scopes" ;;
  *show*) echo $(( ($(cut -d. -f1 /proc/uptime) - $(cat "$HOME/edad")) * 1000000 )) ;;
esac
SYSTEMCTL_FALSO
printf '#!/bin/sh\nexit 1\n' >"$T/bin/rol-de"
for s in pr-dueno brief-lint sleep cuota; do printf '#!/bin/sh\nexit 0\n' >"$T/bin/$s"; done
chmod +x "$T/bin/"*
git init -q "$T/ws" && git -C "$T/ws" remote add origin git@github.com:x/flota-tools.git
git init -q "$T/app" && git -C "$T/app" remote add origin git@github.com:x/app.git
for b in a b c d e; do echo brief >"$T/brief-$b.md"; done
: >"$T/lista"; : >"$T/scopes"
export HOME=$T PATH=$T/bin:/usr/bin:/bin HERDR_CUOTA=$T/bin/cuota HERDR_SIN_COLA_REMOTO=flota-tools FLOTA_INBOX=$T/INBOX.md
pd=$T/.cache/herdr-agente/pendientes; inbox=$FLOTA_INBOX
# lanza <nombre> <cwd> <brief> [opciones…] → «rc pestañas-abiertas salida»
lanza() {
  local antes; antes=$(cat "$T/tabs" 2>/dev/null | wc -l)
  "$H/herdr-agente" "$1" "$2" "$T/brief-$3.md" --nota "unidad $3" "${@:4}" >"$T/out" 2>"$T/err"; local rc=$?
  echo "$rc $(( $(cat "$T/tabs" 2>/dev/null | wc -l) - antes )) $(cat "$T/out")"
}
pendientes() { ls "$pd" 2>/dev/null | grep '\.json$' | sed 's/\.json$//' | sort | tr '\n' ' '; }

echo "carga 1 min 40 ≥ 32" >"$T/carga"
eq "carga alta: queda pendiente, sin pestaña y sin esperar" "$(lanza Ajuste-Diseno-Panel "$T/app" a)" "0 0 ajuste-diseno-panel - pendiente"
eq "sin espera.* huérfano" "$(ls "$T/.cache/herdr-carga" 2>/dev/null | grep -c espera)" 0
eq "el pendiente guarda el lanzamiento entero" "$(jq -c '[.motivo, .args]' "$pd/ajuste-diseno-panel.json")" "[\"carga 1 min 40 ≥ 32\",[\"ajuste-diseno-panel\",\"$T/app\",\"$T/brief-a.md\",\"--nota\",\"unidad a\"]]"
eq "mismo brief y nota: no se duplica" "$(lanza ajuste-diseno-panel-otro "$T/app" a)" "0 0 ajuste-diseno-panel - pendiente"
# Dos esperas de espera-ci piden el mismo x-e1 con otra nota; el segundo pisaba al primero y los dos daban rc 0.
eq "mismo nombre con otro brief: el segundo sale 1 y no pisa" "$(lanza ajuste-diseno-panel "$T/app" b | cut -d' ' -f1-2) $(grep -c 'ya hay un pendiente con ese nombre' "$T/err")" "1 0 1"
eq "el pendiente conserva el primer lanzamiento" "$(jq -r '.args[2]' "$pd/ajuste-diseno-panel.json")" "$T/brief-a.md"
eq "fix- del repo de la flota no espera" "$(lanza fix-algo "$T/ws" b | cut -d' ' -f1-2)" "0 1"
eq "fix- de la app espera" "$(lanza fix-app "$T/app" c)" "0 0 fix-app - pendiente"
eq "verificador con cupo no espera" "$(lanza verify-1-aaa "$T/app" d | cut -d' ' -f1-2)" "0 1"
printf 'verify-%s\n' 1 2 3 4 >"$T/lista"
eq "verificador sin cupo: pendiente" "$(lanza verify-2-bbb "$T/app" e)" "0 0 verify-2-bbb - pendiente"
eq "quedan tres pendientes" "$(pendientes)" "ajuste-diseno-panel fix-app verify-2-bbb "

# herdr-pendientes: con carga no lanza; al bajar, verify primero y 2 por vuelta; aviso único a los 45 min.
jq '.epoch -= 3000' "$pd/ajuste-diseno-panel.json" >"$T/x" && mv "$T/x" "$pd/ajuste-diseno-panel.json"
"$H/herdr-pendientes"; "$H/herdr-pendientes"
eq "con carga no lanza" "$(pendientes)" "ajuste-diseno-panel fix-app verify-2-bbb "
eq "45 min: avisa una sola vez" "$(grep -c 'ajuste-diseno-panel lleva 50 min en la cola' "$inbox")" 1
: >"$T/carga"; antes=$(wc -l <"$T/tabs")
"$H/herdr-pendientes"
eq "carga normal: lanza 2, verify primero y después el más viejo" "$(tail -n +$((antes + 1)) "$T/tabs" | grep -oE 'label [^ ]+' | tr '\n' ' ')" "label verify-2-bbb label ajuste-diseno-panel "
eq "briefs.tsv guarda el nombre pedido también al salir de la cola" "$(awk -F'\t' '$1 == "ajuste-diseno-panel" {print $5}' "$T/.cache/herdr-agente/briefs.tsv")" "Ajuste-Diseno-Panel"
eq "el tercero espera la próxima vuelta" "$(pendientes)" "fix-app "
rm "$T/brief-c.md"; "$H/herdr-pendientes"
eq "un pendiente que no arranca sale de la cola con aviso" "$(pendientes)$(grep -c 'fix-app no arrancó desde la cola' "$inbox")" "1"

# Nombres: minúsculas, . → -, ≤ 32 con el sufijo de relevo; el nombre pedido queda en briefs.tsv.
largo=Ajuste-Diseno.Panel-Con-Nombre-Muy-Largo-e10
lanza "$largo" "$T/app" b --nota nombre >/dev/null
n=$(tail -1 "$T/tabs" | grep -oE 'label [^ ]+' | cut -d' ' -f2)
eq "nombre largo: cabe en herdr y conserva -e10" "$([[ $n =~ ^[a-z][a-z0-9_-]{0,31}$ && $n == *-e10 ]] && echo si)" si
eq "briefs.tsv registra el nombre pedido" "$(awk -F'\t' -v n="$n" '$1 == n {print $2 "|" $5}' "$T/.cache/herdr-agente/briefs.tsv")" "$T/brief-b.md|$largo"
eq "la sesión corre en su scope" "$(grep -c "^systemctl --user stop ag-$n.scope 2>/dev/null; busctl --user call .* StartTransientUnit 'ssa(sv)a(sa(sv))' ag-$n.scope fail 2 PIDs au 1 \\$\\$ " "$T/pane-runs")" 1
eq "el scope va antes de arrancar claude" "$(grep -e "StartTransientUnit .* ag-$n.scope" -e "HERDR_AGENTE_NOMBRE=$n " "$T/pane-runs" | cut -c1-5 | tr '\n' ' ')" "syste unset "

# Scopes: herdr-pendientes detiene los ag-*.scope sin agente y con más de 10 min; nunca si la lista de herdr viene vacía.
printf 'ag-verify-1.scope loaded active running x\nag-muerto.scope loaded active running x\n' >"$T/scopes"
echo 60 >"$T/edad"; : >"$T/systemctl"; "$H/herdr-pendientes"
eq "un scope de un minuto no se detiene" "$(grep -c 'stop' "$T/systemctl")" 0
echo 3600 >"$T/edad"; : >"$T/systemctl"; "$H/herdr-pendientes"
eq "detiene solo el scope sin agente" "$(grep -o 'stop .*' "$T/systemctl" | tr '\n' ' ')" "stop ag-muerto.scope "
: >"$T/lista"; : >"$T/systemctl"; "$H/herdr-pendientes"
eq "lista de herdr vacía: no detiene nada" "$(grep -c 'stop' "$T/systemctl")" 0

[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

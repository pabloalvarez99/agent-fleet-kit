#!/usr/bin/env bash
# herdr-agente: freno del cupo semanal (2026-12-06). Con la cuota falsa en frenar un ajuste de diseño no arranca y
# un P0 sí; en parar solo el orquestador y prod-*. Todo falso: herdr, el medidor de cupo, rol-de, carga-ok, pr-dueno, brief-lint y sleep.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
mkdir -p "$T/bin" "$T/wt" "$T/agentes" "$T/.config/herdr-agente"
touch "$T/.config/herdr-agente/sin-herramientas"
cat >"$T/bin/herdr" <<'HERDR_FALSO'
#!/usr/bin/env bash
case "$1 $2" in
  "tab create") echo "$*" >>"$HOME/tabs"; echo '{"result":{"root_pane":{"pane_id":"p"},"tab":{"tab_id":"t"}}}' ;;
  "agent start") touch "$HOME/agentes/$3" ;;
  "agent get") [ -e "$HOME/agentes/$3" ] && echo '{"result":{"agent":{"agent_status":"working"}}}' || exit 1 ;;
  "agent read") echo "bypass permissions on" ;;
esac
HERDR_FALSO
# Cuota falsa: la línea de un medidor real con el estado de $T/cupo; sale 3 fuera de normal, 2 si el archivo dice «sin».
cat >"$T/bin/cuota-falsa" <<'CUOTA_FALSA'
#!/usr/bin/env bash
e=$(cat "$HOME/cupo"); echo "$e" >>"$HOME/cuota-llamadas"
[ "$e" = sin ] && { echo "sin medición (api, sonda y heartbeat vacíos)"; exit 2; }
echo "2026-12-06 13:41 semanal=71.6% 5h=sin-ventana% ritmo=3.01%/h llega100=2026-12-06T23:07 reinicio=2026-12-07T20:00 limite=normal estado=$e fuente=api"
[ "$e" = normal ] || exit 3
CUOTA_FALSA
printf '#!/bin/sh\nexit 1\n' >"$T/bin/rol-de"
for s in carga-ok pr-dueno brief-lint sleep; do printf '#!/bin/sh\nexit 0\n' >"$T/bin/$s"; done
chmod +x "$T/bin/"*
echo brief >"$T/brief.md"
export HOME=$T PATH=$T/bin:/usr/bin:/bin HERDR_CUOTA=$T/bin/cuota-falsa FLOTA_INBOX=$T/INBOX.md
inbox=$FLOTA_INBOX; rech=$T/.cache/herdr-agente/cuota-rechazos.log
# lanza <estado de la cuota> <nombre> [opciones…] → «rc pestañas-abiertas». Nota propia por lanzamiento: el mismo brief y
# nota con otro agente trabajando es un duplicado y herdr-agente lo aborta.
lanza() {
  echo "$1" >"$T/cupo"; local antes; antes=$(cat "$T/tabs" 2>/dev/null | wc -l); shift
  "$H/herdr-agente" "$1" "$T/wt" "$T/brief.md" --nota "unidad $1" "${@:2}" >"$T/out" 2>"$T/err"; local rc=$?
  echo "$rc $(( $(cat "$T/tabs" 2>/dev/null | wc -l) - antes ))"
}

eq "frenar: un ajuste de diseño no arranca (75, sin pestaña)" "$(lanza frenar ajuste-diseno-panel-1)" "75 0"
eq "frenar: el rechazo explica qué pasa" "$(grep -c '^CUPO ajuste-diseno-panel-1: cupo semanal en frenar' "$T/err")" 1
eq "frenar: el rechazo queda en el registro" "$(grep -c ' ajuste-diseno-panel-1 rechazado en frenar: .*estado=frenar' "$rech")" 1
eq "frenar: un P0 sí arranca" "$(lanza frenar fix-cuota-algo --p0)" "0 1"
eq "frenar: un fix sin --p0 no arranca" "$(lanza frenar fix-otra-cosa)" "75 0"
eq "frenar: verify de la fila del tren arranca" "$(lanza frenar verify-4161-efbd9a1)" "0 1"
eq "frenar: prod-* arranca" "$(lanza frenar prod-piso-rotacion)" "0 1"
eq "frenar: un relevo del orquestador arranca" "$(lanza frenar orq-relevo)" "0 1"
eq "frenar: el orquestador arranca" "$(lanza frenar orq-central)" "0 1"
eq "frenar: una reanudación arranca (cierra lo abierto)" "$(lanza frenar arregla-ws9-abc --reanudar sid-1 --nota sigue)" "0 1"
eq "frenar: avisa en la bandeja una sola vez" "$(grep -c 'herdr-agente: cupo semanal en frenar' "$inbox")" 1
eq "parar: un P0 no arranca" "$(lanza parar fix-p0-tarde --p0)" "75 0"
eq "parar: un verify no arranca" "$(lanza parar verify-4162-0549ab0)" "75 0"
eq "parar: prod-* arranca" "$(lanza parar prod-deploy-x)" "0 1"
eq "parar: el orquestador arranca (su reserva)" "$(lanza parar orq-central-2)" "0 1"
eq "parar: otro aviso, uno solo" "$(grep -c 'herdr-agente: cupo semanal en parar' "$inbox")" 1
lanza parar ajuste-diseno-panel-2 >/dev/null
eq "parar: el segundo rechazo no repite el aviso" "$(grep -c 'herdr-agente: cupo semanal en' "$inbox")" 2
eq "normal: un ajuste de diseño arranca" "$(lanza normal ajuste-diseno-panel-3)" "0 1"
eq "sin medición: abre igual" "$(lanza sin ajuste-diseno-panel-4)" "0 1"
eq "el uso muestra --p0" "$("$H/herdr-agente" 2>&1 | grep -c -- '--p0')" 1
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

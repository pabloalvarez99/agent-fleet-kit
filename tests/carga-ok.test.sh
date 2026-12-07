#!/usr/bin/env bash
# carga-ok: la compuerta abre con la máquina tranquila y cierra, diciendo por qué, con carga, calor o demasiados agentes.
# Todo falso: herdr, /proc/loadavg (CARGA_LOADAVG) y el sensor de temperatura (CARGA_TEMP).
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
mkdir -p "$T/bin" "$T/conf"
printf '#!/bin/sh\ncat "$HOME/agentes.json"\n' >"$T/bin/herdr"; chmod +x "$T/bin/herdr"
echo '{"result":{"agents":[{"name":"a","agent_status":"working"},{"name":"b","agent_status":"idle"}]}}' >"$T/agentes.json"
export HOME=$T PATH=$T/bin:/usr/bin:/bin HERDR_AGENTE_CONF=$T/conf CARGA_LOADAVG=$T/load CARGA_TEMP=$T/temp CARGA_CPUS=8
# compuerta <carga 1 min> <carga 5 min> <milésimas de °C> → «rc motivo»
compuerta() { echo "$1 $2 0.00 1/100 1" >"$T/load"; echo "$3" >"$T/temp"; local m; m=$("$H/carga-ok"); echo "$? $m"; }
eq "tranquila: abre" "$(compuerta 2.10 3.00 60000)" "0 "
eq "carga de 1 min ≥ núcleos: cierra" "$(compuerta 8.50 3.00 60000)" "1 carga 1 min 8.50 ≥ 8"
eq "carga sostenida de 5 min: cierra" "$(compuerta 2.00 9.20 60000)" "1 carga 5 min 9.20 ≥ 8"
eq "calor: cierra" "$(compuerta 2.00 3.00 81000)" "1 temperatura 81 °C ≥ 80"
eq "RESUME_C mueve el umbral" "$(RESUME_C=90 compuerta 2.00 3.00 81000)" "0 "
eq "AGENTES_MAX cuenta solo los que trabajan" "$(AGENTES_MAX=1 compuerta 2.00 3.00 60000)" "1 1 agentes trabajando ≥ 1"
eq "CARGA_OFF=1 apaga la compuerta" "$(CARGA_OFF=1 compuerta 30.00 30.00 99000)" "0 "
touch "$T/conf/carga.off"; eq "carga.off apaga la compuerta" "$(compuerta 30.00 30.00 99000)" "0 "; rm "$T/conf/carga.off"
# Modo de carga sostenida: mira solo la carga de 5 min contra el tope del archivo y la memoria disponible.
echo 55 >"$T/conf/carga.limites"
eq "carga.limites: un pico de 1 min no cierra" "$(CARGA_MEM_MIN_GB=0 compuerta 70.00 20.00 99000)" "0 "
eq "carga.limites: la carga de 5 min sobre el tope cierra" "$(CARGA_MEM_MIN_GB=0 compuerta 10.00 56.00 60000)" "1 carga 5 min 56.00 ≥ 55"
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

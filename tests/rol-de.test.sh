#!/usr/bin/env bash
# rol-de: la tabla de roles decide el modelo y el esfuerzo de cada agente por su nombre; gana la primera fila que calza.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
export HERDR_AGENTE_CONF=$T
eq "sin tabla: el orquestador va en el modelo grande" "$("$H/rol-de" orquestador-1)" "claude-opus-5-5 high"
eq "sin tabla ni modelo fijo: vale lo que pida quien lanza" "$("$H/rol-de" arregla-12-abc)" ""
echo "claude-sonnet-5-5 medium" >"$T/modelo-fijo"
eq "sin tabla: los demás usan modelo-fijo" "$("$H/rol-de" arregla-12-abc)" "claude-sonnet-5-5 medium"
eq "sin tabla: obs-* queda libre" "$("$H/rol-de" obs-ci)" ""
printf '%s\t%s\t%s\n' '# patrón' modelo esfuerzo 'orq*' claude-opus-5-5 high 'vigia-*' claude-haiku-5-5 low \
  'cierre-*' script cierre-sesiones 'verify-*' claude-opus-5-5 xhigh 'verify-99-*' claude-haiku-5-5 low >"$T/roles.tsv"
eq "con tabla: calza por patrón" "$("$H/rol-de" vigia-flota)" "claude-haiku-5-5 low"
eq "con tabla: gana la primera fila que calza" "$("$H/rol-de" verify-99-abc)" "claude-opus-5-5 xhigh"
eq "con tabla: un rol puede ser un script, sin modelo" "$("$H/rol-de" cierre-diario)" "script cierre-sesiones"
eq "con tabla: sin fila no hay salida (modelo-fijo ya no cuenta)" "$("$H/rol-de" arregla-12-abc)" ""
eq "sin nombre: sale ≠0" "$("$H/rol-de" >/dev/null 2>&1; echo $?)" 1
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

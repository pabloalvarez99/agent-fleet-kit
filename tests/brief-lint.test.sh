#!/usr/bin/env bash
# brief-lint: un brief es corto y apunta a notas; lo común a todos los agentes no se copia en cada brief.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
lint() { "$H/brief-lint" "$@" >"$T/out" 2>&1; echo $?; }
printf '%s\n' '# Arregla el PR' 'Contexto: cb l runbooks/ci -s rojo' 'Deja la CI verde y reporta el head.' >"$T/bueno.md"
eq "brief corto con puntero a notas: pasa sin avisos" "$(lint "$T/bueno.md")$(cat "$T/out")" 0
printf '%s\n' '# Arregla el PR' 'Deja la CI verde.' >"$T/sin-puntero.md"
eq "sin puntero a notas: avisa" "$(lint "$T/sin-puntero.md") $(grep -c 'sin puntero a cb' "$T/out")" "1 1"
printf '%s\n' '# Arregla el PR' 'cb l runbooks/ci -s rojo' 'Nunca imprimas secretos y trabaja sin subagentes.' >"$T/copia.md"
eq "copia una regla común: avisa con su línea" "$(lint "$T/copia.md") $(grep -c 'copia.md:3: copia una regla común' "$T/out")" "1 1"
{ echo 'cb l runbooks/ci -s rojo'; seq 1 30; } >"$T/largo.md"
eq "largo: avisa con el tope" "$(lint "$T/largo.md") $(grep -c '31 líneas (tope 25)' "$T/out")" "1 1"
eq "el tope se puede mover" "$(BRIEF_TOPE_LINEAS=40 lint "$T/largo.md")" 0
eq "un brief que no existe: avisa" "$(lint "$T/nada.md") $(grep -c 'no existe' "$T/out")" "1 1"
eq "sin argumentos: uso y sale 2" "$(lint)" 2
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

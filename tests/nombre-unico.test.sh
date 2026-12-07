#!/usr/bin/env bash
# nombre-unico: un nombre de verificador no se repite; los demás pasan tal cual.
set -u
B=$(cd "$(dirname "$0")/../bin" && pwd)
S=$(mktemp -d "${TMPDIR:-/tmp}/nombre-unico-test.XXXXXX"); trap 'rm -rf "$S"' EXIT
export NOMBRE_UNICO_LOG=$S/nombres.log NOMBRE_UNICO_ACTIVOS=$S/activos.tsv
fails=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: got «$2», want «$3»"; fails=$((fails + 1)); fi; }
nu() { "$B/nombre-unico" "$1"; }

check "un verificador nuevo sale con su nombre" "$(nu verify-ws473-bea173e)" verify-ws473-bea173e
check "el mismo nombre otra vez (vigia-pr tras el panel autor) sale con sufijo" "$(nu verify-ws473-bea173e)" verify-ws473-bea173e-2
check "… y la tercera vez, -3" "$(nu verify-ws473-bea173e)" verify-ws473-bea173e-3
printf 'abc123\trevisa-3700-1234567\n' >"$S/activos.tsv"
check "un nombre que ya está en activos.tsv cuenta como usado" "$(nu revisa-3700-1234567)" revisa-3700-1234567-2
check "un nombre que no es de verificador sale tal cual, aunque se repita" "$(nu arregla-473-bea173e; nu arregla-473-bea173e | tail -1)" "arregla-473-bea173e
arregla-473-bea173e"
for i in 1 2 3 4 5 6; do nu verifica-otro-9 >>"$S/par.out" & done; wait
check "seis lanzamientos a la vez: seis nombres distintos" "$(sort -u "$S/par.out" | wc -l)" 6
# Con un log de más de 64 KB y el nombre en la primera línea, «cut | grep -q» daba SIGPIPE y repetía el nombre.
export NOMBRE_UNICO_LOG=$S/grande.log
{ printf 'x\tverify-ws999-aaaaaaa\n'; for i in $(seq 1 20000); do printf 'x\trelleno-%05d-bbbbbbbbbbbbbbbbbbbb\n' "$i"; done; } >"$NOMBRE_UNICO_LOG"
check "log de más de 64 KB con el nombre al principio: sale con sufijo" "$(nu verify-ws999-aaaaaaa)" verify-ws999-aaaaaaa-2
check "… y la siguiente, -3" "$(nu verify-ws999-aaaaaaa)" verify-ws999-aaaaaaa-3
check "sin nombre: sale ≠0" "$("$B/nombre-unico" >/dev/null 2>&1; echo $?)" 1

echo; echo "$fails failed"
exit $((fails > 0))

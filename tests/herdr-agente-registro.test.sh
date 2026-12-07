#!/usr/bin/env bash
# herdr-agente: N lanzamientos a la vez no se pisan el registro activos.tsv (12-06: dos lanzamientos compartían el
# temporal fijo activos.tsv.tmp, uno fallaba con «mv: No such file» y una fila se perdía). Todo falso: herdr, rol-de,
# carga-ok, pr-dueno, brief-lint y sleep. El herdr falso retiene a cada lanzamiento en su primer «agent get» (justo antes
# del registro) hasta que llegan los N, para que los N escriban el registro en el mismo instante.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0; N=${N_LANZAMIENTOS:-12}
trap 'rm -rf "${T:?}"' EXIT
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
mkdir -p "$T/bin" "$T/wt" "$T/barrera" "$T/agentes" "$T/.cache/herdr-agente" "$T/.config/herdr-agente"
touch "$T/.config/herdr-agente/sin-herramientas"
cat >"$T/bin/herdr" <<'HERDR_FALSO'
#!/usr/bin/env bash
case "$1 $2" in
  "tab create") echo '{"result":{"root_pane":{"pane_id":"p"},"tab":{"tab_id":"t"}}}' ;;
  "agent start") touch "$HOME/agentes/$3" ;;
  "agent get")
    if [ -e "$HOME/agentes/$3" ]; then echo '{"result":{"agent":{"agent_status":"working"}}}'; exit 0; fi
    touch "$HOME/barrera/$3"
    for _ in $(seq 1 1000); do [ "$(ls "$HOME/barrera" | wc -l)" -ge "$N_LANZAMIENTOS" ] && break; /usr/bin/sleep 0.01; done
    exit 1 ;;
  "agent read") echo "bypass permissions on" ;;
esac
HERDR_FALSO
printf '#!/bin/sh\nexit 1\n' >"$T/bin/rol-de"
for s in carga-ok pr-dueno brief-lint sleep; do printf '#!/bin/sh\nexit 0\n' >"$T/bin/$s"; done
chmod +x "$T/bin/"*
echo brief >"$T/brief.md"
# El registro ya está lleno: el recorte a 300 filas sigue y deja las N nuevas al final.
for i in $(seq 1 300); do printf 'viejo%s\tsesion-vieja-%s\n' "$i" "$i"; done >"$T/.cache/herdr-agente/activos.tsv"
export HOME=$T PATH=$T/bin:/usr/bin:/bin N_LANZAMIENTOS=$N
for i in $(seq 1 "$N"); do
  "$H/herdr-agente" "lanza-$i" "$T/wt" "$T/brief.md" --nota "nota $i" >"$T/out.$i" 2>"$T/err.$i" & echo $! >"$T/pid.$i"
done
rcs=0; for i in $(seq 1 "$N"); do wait "$(cat "$T/pid.$i")" || rcs=$((rcs+1)); done
reg=$T/.cache/herdr-agente/activos.tsv
eq "los $N lanzamientos salen 0" "$rcs" 0
eq "ningún lanzamiento escribe en stderr" "$(cat "$T"/err.* | sort | uniq -c | head -3)" ""
eq "cada lanzamiento queda una vez en el registro" "$(cut -f2 "$reg" | grep -c '^lanza-')" "$N"
eq "nombres distintos en el registro" "$(cut -f2 "$reg" | grep '^lanza-' | sort -u | wc -l)" "$N"
eq "el recorte deja 300 filas" "$(wc -l <"$reg")" 300
eq "briefs.tsv tiene una fila por lanzamiento (mismo candado)" "$(cut -f1 "${reg%/*}/briefs.tsv" | grep '^lanza-' | sort -u | wc -l)" "$N"
eq "sin temporales sueltos" "$(ls "${reg%/*}" | grep -v -e '^activos\.tsv$' -e '^activos\.tsv\.lock$' -e '^briefs\.tsv$' | head -3)" ""
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

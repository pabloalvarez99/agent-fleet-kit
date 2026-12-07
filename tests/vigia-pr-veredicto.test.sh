#!/usr/bin/env bash
# prueba vigia-pr: veredicto es solo la primera línea «VERIFY <tipo> <sha>» de un comentario (la regla del tren).
# Un comentario que cita «VERIFY CHANGES» y el head en la misma frase no cuenta: con eso un PR se relanzaba
# como arregla cada 3 h y nunca llegaba al verify (2026-12-03). Todo falso: herdr, gh y carga-ok.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
export HOME=$T PR_DUENOS=$T/duenos.tsv PATH=$T/bin:$H:$PATH FLOTA_REPO=acme/app FLOTA_REPO_WS=acme/tools FLOTA_CWD=$T; mkdir -p "$T/bin"
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
printf '#!/bin/sh\ncase "$1 $2" in "agent list") echo "{\\"result\\":{\\"agents\\":[]}}" ;; *) exit 1 ;; esac\n' >"$T/bin/herdr"
printf '#!/bin/sh\nexit 0\n' >"$T/bin/carga-ok"
# gh falso: aplica el filtro -q de verdad (jq) sobre los comentarios de c<repo>-<pr>.json.
cat >"$T/bin/gh" <<'G'
#!/usr/bin/env bash
case "$*" in
  *"pr list -R acme/app"*) printf '%s\t%s\t0\t0\t5\tMERGEABLE\n' 201 aaaaaaa1 202 bbbbbbb2 ;;
  *"pr list -R acme/tools"*) printf '%s\t%s\t0\t0\n' 1 1111111a 2 2222222b 3 3333333c 4 4444444d ;;
  "api repos/acme/"*)
    r=${2#repos/acme/}; repo=${r%%/*}; pr=${r#*/issues/}; pr=${pr%/comments}
    while [ $# -gt 0 ] && [ "$1" != -q ]; do shift; done
    jq -r "$2" "$HOME/c$repo-$pr.json" ;;
esac
G
chmod +x "$T/bin/"*
comentarios() { local f=$T/c$1.json; shift; jq -n '[$ARGS.positional[]|{body:.}]' --args "$@" >"$f"; }
# ws#1: el caso real del 2026-12-03 (comentario del arreglo, sin veredicto sobre el head).
comentarios tools-1 "VERIFY CHANGES 0000000f" "Arreglo tras VERIFY CHANGES (0000000). Head nuevo: **1111111a**, rebasado."
# ws#2: veredicto real con cambios, con CRLF como lo manda la web.
comentarios tools-2 $'VERIFY CHANGES 2222222b\r\n\r\nverifier: v'
# ws#3: aprobado; después alguien cita el veredicto anterior al inicio de otra línea.
comentarios tools-3 "VERIFY APPROVED 3333333c" $'Nota\nVERIFY CHANGES 3333333c era el anterior'
# ws#4: sin comentarios.
comentarios tools-4
comentarios app-201 "Arreglo del VERIFY CHANGES 01490ad8 en aaaaaaa1: recaptura."
comentarios app-202 "VERIFY ISSUES bbbbbbb2"
out=$(VIGIA_CUPO=9 "$H/vigia-pr" --seco)
lanzados() { grep -oE '^lanza [a-z]+-(ws)?[0-9]+' <<<"$out" | cut -d' ' -f2 | sort | tr '\n' ' '; }
eq "cada PR recibe la sesión que le toca" "$(lanzados)" "arregla-202 arregla-ws2 verify-201 verify-ws1 verify-ws4 "
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

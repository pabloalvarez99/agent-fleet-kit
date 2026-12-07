#!/usr/bin/env bash
# prueba vigia-pr + pr-dueno: dueña es cualquier sesión viva (también «done»), el registro cubre nombres sin número de PR,
# un dueño registrado muerto no bloquea, y herdr-agente anota solo con «Tu PR: #N». Todo falso: herdr, gh y carga-ok.
set -u; H=$(cd "$(dirname "$0")/../bin" && pwd); T=$(mktemp -d); f=0
trap 'rm -rf "${T:?}"' EXIT
export HOME=$T PR_DUENOS=$T/duenos.tsv PATH=$T/bin:$H:$PATH FLOTA_REPO=acme/app FLOTA_CWD=$T; mkdir -p "$T/bin"
eq() { [ "$2" = "$3" ] && echo "ok   $1" || { echo "FAIL $1: got «$2», want «$3»"; f=$((f+1)); }; }
# herdr falso: agentes vivos con su estado en $T/agentes (nombre estado).
cat >"$T/bin/herdr" <<'H'
#!/usr/bin/env bash
case "$1 $2" in
  "agent list") jq -Rn '{result:{agents:[inputs|split(" ")|{name:.[0],agent_status:.[1]}]}}' <"$HOME/agentes" ;;
  "agent get") grep -q "^$3 " "$HOME/agentes" ;;
  *) exit 1 ;;
esac
H
# gh falso: 4 PR con CI roja; sin segundo repo.
cat >"$T/bin/gh" <<'G'
#!/usr/bin/env bash
case "$*" in *"pr list -R acme/app"*) printf '%s\t%s\t1\t0\t5\tMERGEABLE\n' 101 aaaaaaa1 102 bbbbbbb2 103 ccccccc3 104 ddddddd4 ;; esac
G
printf '#!/bin/sh\nexit 0\n' >"$T/bin/carga-ok"; chmod +x "$T/bin/"*
# 101: arregla-101-x en «done» (antes no contaba) · 102: dueño registrado vivo sin número en el nombre
# 103: dueño registrado que ya no existe · 104: nadie
printf '%s\n' "arregla-101-zzz done" "integra-sitio done" "otra working" "lote-2 done" >"$T/agentes"
pr-dueno 102 integra-sitio >/dev/null; pr-dueno 103 sesion-muerta >/dev/null; pr-dueno 101 lote-1 >/dev/null
out=$(VIGIA_CUPO=9 "$H/vigia-pr" --seco)
eq "101: el relevo lote-2 hereda a lote-1" "$(grep -c '#101 tiene dueño registrado vivo (lote-2)' <<<"$out")" 1
pr-dueno 101 nadie-101 >/dev/null; out1=$(VIGIA_CUPO=9 "$H/vigia-pr" --seco 2>/dev/null)
eq "101 con sesión done (sin registro vivo) no se lanza" "$(grep -c '^lanza arregla-101' <<<"$out1")" 0
eq "102 dueño registrado vivo" "$(grep -c 'arregla-102-bbbbbbb: #102 tiene dueño registrado vivo (integra-sitio)' <<<"$out")" 1
eq "103 dueño muerto → se lanza" "$(grep -c '^lanza arregla-103' <<<"$out")" 1
eq "104 sin dueño → se lanza" "$(grep -c '^lanza arregla-104' <<<"$out")" 1
eq "la nota lleva Tu PR" "$(grep -c 'Tu PR: #104 ' <<<"$out")" 1
out=$(VIGIA_CUPO=1 "$H/vigia-pr" --seco)
eq "seco no gasta cupo ni marca" "$(grep -c '^lanza' <<<"$out")" 2
# pr-dueno
eq "quien" "$(pr-dueno --quien 102)" integra-sitio
pr-dueno 102 relevo >/dev/null; eq "la última anotación manda" "$(pr-dueno --quien 102)" relevo
eq "una fila por PR" "$(grep -c '^102' "$PR_DUENOS")" 1
pr-dueno --de-nota verify-9-a "Tu PR: #9 de x, head y" >/dev/null; eq "de-nota" "$(pr-dueno --quien 9)" verify-9-a
pr-dueno --de-nota arregla-ws7-b "Tu PR: ws#7 de z" >/dev/null; eq "de-nota ws" "$(pr-dueno --quien ws7)" arregla-ws7-b
eq "de-nota sin marca no anota" "$(pr-dueno --de-nota x "PR #55 suelto"; pr-dueno --quien 55 || echo nadie)" nadie
eq "PR inválido sale 2" "$(pr-dueno 'x;rm' s 2>/dev/null; echo $?)" 2
# Una opción mal escrita no es una sesión (2026-12-06: «pr-dueno <pr> --ver» anotó «--ver» como dueño).
antes=$(md5sum <"$PR_DUENOS")
eq "sesión con guion inicial sale 2" "$(pr-dueno 4101 --ver 2>/dev/null; echo $?)" 2
eq "de-nota con guion inicial sale 2" "$(pr-dueno --de-nota -x "Tu PR: #4101" 2>/dev/null; echo $?)" 2
eq "guion inicial no escribe" "$(md5sum <"$PR_DUENOS")" "$antes"
eq "guion en medio sigue valiendo" "$(pr-dueno 4101 pagos-p2b-e1 >/dev/null; pr-dueno --quien 4101)" pagos-p2b-e1
eq "sin sesión ni HERDR_AGENTE_NOMBRE falla" "$(env -u HERDR_AGENTE_NOMBRE pr-dueno 77 >/dev/null 2>&1; echo $?)" 1
eq "con HERDR_AGENTE_NOMBRE" "$(HERDR_AGENTE_NOMBRE=abre-pr pr-dueno 77 >/dev/null; pr-dueno --quien 77)" abre-pr
# no pisa (2026-12-04): dueño «working» → sale 3 sin anotar; idle/done/inexistente se reemplaza.
printf '%s\n' "trabaja-1 working" "quieta-1 idle" "hecha-1 done" >>"$T/agentes"
pr-dueno 201 trabaja-1 >/dev/null; err=$(pr-dueno 201 intrusa 2>&1 >/dev/null; echo "rc=$?")
eq "dueño working: sale 3" "${err##*rc=}" 3
eq "dueño working: mensaje claro" "$(grep -c 'ya tiene dueño trabajando (trabaja-1' <<<"$err")" 1
eq "dueño working: no se pisa" "$(pr-dueno --quien 201)" trabaja-1
eq "la misma sesión se reanota" "$(pr-dueno 201 trabaja-1 >/dev/null; echo $?)" 0
pr-dueno 202 quieta-1 >/dev/null; pr-dueno 202 relevo-202 >/dev/null; eq "dueño idle se reemplaza" "$(pr-dueno --quien 202)" relevo-202
pr-dueno 203 hecha-1 >/dev/null; pr-dueno 203 relevo-203 >/dev/null; eq "dueño done se reemplaza" "$(pr-dueno --quien 203)" relevo-203
pr-dueno 204 ya-no-existe >/dev/null; pr-dueno 204 relevo-204 >/dev/null; eq "dueño inexistente se reemplaza" "$(pr-dueno --quien 204)" relevo-204
pr-dueno 201 forzada --forzar >/dev/null; eq "--forzar pisa" "$(pr-dueno --quien 201)" forzada
pr-dueno 205 trabaja-1 >/dev/null; PR_DUENO_FORZAR=1 pr-dueno 205 forzada-env >/dev/null; eq "PR_DUENO_FORZAR=1 pisa" "$(pr-dueno --quien 205)" forzada-env
pr-dueno 206 trabaja-1 >/dev/null; err=$(pr-dueno --de-nota verify-206 "Tu PR: #206 de x" 2>&1 >/dev/null; echo "rc=$?")
eq "de-nota sobre dueño working no falla" "${err##*rc=}" 0
eq "de-nota avisa en stderr" "$(grep -c 'aviso: #206 era de trabaja-1' <<<"$err")" 1
eq "de-nota anota igual" "$(pr-dueno --quien 206)" verify-206
mkdir -p "$T/caido"; printf '#!/bin/sh\nexit 1\n' >"$T/caido/herdr"; chmod +x "$T/caido/herdr"
eq "herdr caído no bloquea" "$(pr-dueno 201 trabaja-1 --forzar >/dev/null; PATH=$T/caido:$PATH pr-dueno 201 otra-sin-herdr >/dev/null 2>&1; echo $?)" 0
[ $f = 0 ] && echo "TODO OK" || { echo "$f FALLAS"; exit 1; }

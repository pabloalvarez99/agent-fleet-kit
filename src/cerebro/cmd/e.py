"""cb e: sobrescribir una nota de estado (≤40 líneas) y hacer commit solo de ella."""
import sys
from datetime import date

from cerebro.comun import cabecera, commit, destino, leer_cuerpo, opcion, rel, validar

ORDEN = 90
AYUDA = "cb e RUTA < cuerpo      sobrescribir un estado (…/estado, ≤40 líneas) y commit"


def main(args):
    resumen = opcion(args, "-r", None)
    if len(args) != 1:
        sys.exit("uso: cb e RUTA/estado [-r RESUMEN] < cuerpo  (sobrescribe; ≤40 líneas)")
    ruta = args[0].removesuffix(".md")
    p = destino(ruta)
    d, tipo, esq = validar(ruta, None)
    if tipo != "estado":
        sys.exit(f"rechazado: «{ruta}» no es un estado (…/proyectos/<p>/estado o transversal/<área>/estado)")
    cuerpo = leer_cuerpo()
    tope = esq.get("estado_max_lineas", 40)
    if (n := len(cuerpo.splitlines())) > tope:
        sys.exit(f"rechazado: estado de {n} líneas (máx {tope}); lo histórico va a bitacora/<AAAA-MM>/")
    if not cuerpo:
        sys.exit("rechazado: estado vacío")
    titulo = f"Estado {d.empresa or 'transversal'}/{d.proyecto or ruta.split('/')[1]}"
    primera = next((l.strip(" #-*") for l in cuerpo.splitlines() if l.strip(" #-*")), titulo)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(cabecera(titulo, d, tipo, resumen or primera, date.today().isoformat()) + f"# {titulo}\n\n{cuerpo}\n")
    commit(p)
    print(f"estado {rel(p)} ({n} líneas)")

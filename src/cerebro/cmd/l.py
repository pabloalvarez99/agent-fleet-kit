"""cb l: leer una nota por nombre aproximado, entera o una sección."""
import re
import sys

from cerebro.comun import opcion, plano, rel, resolver

ORDEN = 30
AYUDA = "cb l NOTA [-s SECCIÓN] [-n 60]   leer una nota por nombre aproximado; sin -s y si es larga, su índice de secciones"


def indice_secciones(titulos, tope=30):
    """Títulos únicos (repetidos juntos con ×N), los últimos `tope`; avisa cuántos omite."""
    cuenta = {}
    for _, l in titulos:
        t = l.lstrip("# ")
        cuenta[t] = cuenta.get(t, 0) + 1
    unicos = list(cuenta.items())
    omitidos = max(0, len(unicos) - tope)
    vistos = " | ".join(t + (f" ×{n}" if n > 1 else "") for t, n in unicos[omitidos:])
    cab = f"secciones ({len(titulos)} títulos, {len(unicos)} distintos" + (f"; solo los últimos {tope}" if omitidos else "") + "): "
    return cab + vistos


def de_bitacora(nombre):
    """«AAAA-MM-DD-tema» sin nota propia → (archivo del día, su sección `## HH:MM tema — …`). Las notas viejas ganan."""
    from cerebro import bitacora
    from cerebro.comun import VAULT, notas
    if not bitacora.BARE.match(nombre.rsplit("/", 1)[-1].removesuffix(".md")):
        return None
    directo = VAULT / (nombre.removesuffix(".md") + ".md")
    if directo.is_file() or ("/" not in nombre and any(p.stem == nombre.removesuffix(".md") for p in notas(True))):
        return None
    hits = bitacora.buscar(VAULT, nombre)
    if len(hits) > 1:
        sys.exit("varias bitácoras con esa sección:\n" + "\n".join(f"  cb l {rel(p)} -s '{s[3:]}'" for p, s in hits))
    return hits[0] if hits else None


def main(args):
    seccion = opcion(args, "-s", None)
    maximo = int(opcion(args, "-n", 60))
    if not args:
        sys.exit("uso: cb l NOTA [-s SECCIÓN]")
    nombre = " ".join(args)
    p = None
    if not seccion and (hit := de_bitacora(nombre)):
        p, seccion = hit
    p = p or resolver(nombre)
    lineas = p.read_text(errors="ignore").splitlines()
    titulos = [(i, l) for i, l in enumerate(lineas) if re.match(r"#{1,4} ", l)]
    print(f"== {rel(p)} ({len(lineas)} líneas)")
    if seccion:
        q = plano(seccion)
        hit = next(((i, l) for i, l in titulos if q in plano(l)), None)
        if not hit:
            sys.exit(indice_secciones(titulos))
        nivel = len(hit[1]) - len(hit[1].lstrip("#"))
        fin = next((i for i, l in titulos if i > hit[0] and len(l) - len(l.lstrip("#")) <= nivel), len(lineas))
        lineas = lineas[hit[0] : fin]
    elif len(lineas) > maximo and len(titulos) > 2:
        print(indice_secciones(titulos))
    print("\n".join(lineas[:maximo]))
    if len(lineas) > maximo:
        print(f"… {len(lineas) - maximo} líneas más (-n {maximo * 2} o -s SECCIÓN)")

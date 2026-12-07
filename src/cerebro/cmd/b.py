"""cb b: buscar notas del vault por términos (índice db/vault.sqlite; sin índice, recorre las notas)."""
import sys

from cerebro.comun import VAULT, VAULT_DB, bandera, corta, imprimir_json, notas, opcion, plano, rel

ORDEN = 10
AYUDA = "cb b TEMA… [-n 8] [-a]  buscar en el vault (índice db/vault.sqlite): ruta, aciertos, mejor línea (-a incluye archivo/)"
JSON = ("cerebro",)


def indice_al_dia():
    """Conexión al índice (db/vault.sqlite) ya actualizada por mtime; None si no se puede (cb b cae al recorrido)."""
    try:
        from cerebro import indice
        con = indice.abrir(VAULT_DB)
        indice.actualizar(con, VAULT)
        return con
    except Exception as e:  # el índice nunca deja a un agente sin búsqueda
        print(f"(aviso: índice no disponible: {e}; búsqueda lenta)", file=sys.stderr)
        return None


def mejor_linea(texto, terms, bajo=None):
    lineas = texto.splitlines()
    planas = bajo.splitlines() if bajo is not None else []
    if len(planas) != len(lineas):
        planas = [plano(x) for x in lineas]
    mejor, puntos = "", -1
    for linea, lp in zip(lineas, planas):
        k = sum(t in lp for t in terms)
        if k > puntos and linea.strip(" -#>|"):
            mejor, puntos = linea, k
    return mejor


def recorrer(terms, archivo):
    """Búsqueda sin índice: lee cada nota. Solo de respaldo."""
    filas = []
    for p in notas(archivo):
        texto = p.read_text(errors="ignore")
        bajo, nombre = plano(texto), plano(rel(p))
        cuentas = [bajo.count(t) + 5 * nombre.count(t) for t in terms]
        if any(cuentas):
            filas.append((all(cuentas), sum(cuentas), rel(p), texto))
    filas.sort(key=lambda f: (f[0], f[1], f[2]), reverse=True)
    return filas


def main(args):
    n = int(opcion(args, "-n", 8))
    archivo = bandera(args, "-a")
    como_json = bandera(args, "--json")
    terms = [plano(t) for t in args if t.strip()]
    if not terms:
        sys.exit("uso: cb b TEMA…")
    con = indice_al_dia()
    if con:
        from cerebro.indice import contar_notas, texto_de
        top, total = contar_notas(con, terms, archivo, n)
        top = [(a, t, r, *texto_de(con, i)) for a, t, r, i in top]
    else:
        filas = recorrer(terms, archivo)
        top, total = [(*f, None) for f in filas[:n]], len(filas)
    if como_json:
        imprimir_json({"total": total, "notas": [{"ruta": r, "puntos": t, "todos": a, "linea": corta(mejor_linea(x, terms, b).strip())}
                                                 for a, t, r, x, b in top]})
        return
    if not top:
        print("sin resultados en el vault; prueba: cb q " + " ".join(args))
    for todos, puntos, ruta, texto, bajo in top:
        print(f"{ruta} [{puntos}{'' if todos else ' parcial'}]\n  {corta(mejor_linea(texto, terms, bajo).strip())}")
    if total > n:
        print(f"… {total - n} más (-n {n * 2})")

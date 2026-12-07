"""cb q: fragmentos del vault y docs de repos que responden una pregunta, filtrados por la empresa del cwd."""
import os
import sys

from cerebro.comun import SECRETO_OMITIDO, VAULT, VAULT_DB, bandera, corta, imprimir_json, opcion

ORDEN = 20
AYUDA = "cb q PREGUNTA… [-n 5] [--todas]   ≤5 fragmentos (ruta:líneas + 3 líneas) del vault y docs de repos; tu empresa (cwd) + transversal"
JSON = ("cerebro",)


def main(args):
    n = int(opcion(args, "-n", 5))
    todas = bandera(args, "--todas")
    archivo = bandera(args, "-a")
    como_json = bandera(args, "--json")
    pregunta = " ".join(args).strip()
    if not pregunta:
        sys.exit("uso: cb q PREGUNTA… [-n 5] [--todas] [-a] [--json]")
    from cerebro import esquema, indice
    from cerebro.exclusion import texto_con_secreto
    con = indice.abrir(VAULT_DB)
    indice.actualizar(con, VAULT)
    donde = None if todas else esquema.empresa_de_cwd(esquema.cargar(VAULT), os.getcwd())
    empresas = {donde[0], "transversal"} if donde else None
    frags = indice.preguntar(con, pregunta, n, empresas, archivo)
    if como_json:
        imprimir_json({"empresas": sorted(empresas) if empresas else "todas", "fragmentos": [
            {"ruta": f.ruta, "lineas": [f.l0, f.l1], "titulo": f.titulo, "texto": [corta(l) for l in f.lineas if not texto_con_secreto(l)]}
            for f in frags]})
        return
    if empresas and len(frags) < n:
        print(f"(solo {donde[0]} + transversal; para cruzar empresas: --todas)")
    if not frags:
        print("sin resultados; prueba: cb b " + " ".join(indice.terminos(pregunta)[:3]))
    for f in frags:
        print(f"{f.ruta}:{f.l0}-{f.l1}" + (f"  § {corta(f.titulo, 60)}" if f.titulo else ""))
        for linea in f.lineas:
            print("  " + (SECRETO_OMITIDO if texto_con_secreto(linea) else corta(linea.strip())))

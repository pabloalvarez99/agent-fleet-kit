"""cb lec: registrar una lección (suma a una parecida o la crea) o listar las que más se repiten."""
import os
import sys
from datetime import date

from cerebro.comun import SECRETO_OMITIDO, VAULT, bandera, candado, commit, corta, imprimir_json, opcion, plano

ORDEN = 200
AYUDA = """cb lec ["regla"] [-p PROYECTO|transversal] [--porque T] [--evidencia T] [--nueva] [--dry] [--json]   suma a una parecida o la crea;
                        sin regla: las 15 más repetidas (cwd + transversal) · --todas [--veces N] · -s TEXTO busca"""
JSON = ()


def alcance_de(esq, nombre):
    """-p → «transversal» o «empresa/proyecto»; sin -p sale del cwd (como cb ctx --auto) y, si no hay proyecto, transversal."""
    from cerebro import esquema
    if nombre is None:
        aqui = esquema.empresa_de_cwd(esq, os.getcwd())
        return f"{aqui[0]}/{aqui[1]}" if aqui and aqui[1] else "transversal"
    q = plano(nombre.strip("/"))
    if q == "transversal" or q.startswith("transversal/"):
        return "transversal"
    emp, _, proy = q.partition("/")
    if proy and proy in esq["empresas"].get(emp, {}).get("proyectos", []):
        return q
    duenos = [e for e, d in esq["empresas"].items() if q in d.get("proyectos", [])]
    if len(duenos) == 1:
        return f"{duenos[0]}/{q}"
    sys.exit("cb lec: -p desconocido; válidos: transversal, " + ", ".join(
        f"{e}/{p}" for e, d in esq["empresas"].items() for p in d.get("proyectos", [])))


def visibles(esq, todas_empresas=False):
    """Lecciones que puede ver este cwd: su empresa + transversal (aislamiento, igual que cb ctx); sin empresa, todas."""
    from cerebro import esquema, lecciones
    aqui = esquema.empresa_de_cwd(esq, os.getcwd())
    return lecciones.alcances(esq, None if todas_empresas or not aqui else aqui[0])


def linea(l, sim=None):
    from cerebro.exclusion import texto_con_secreto
    donde = "transversal" if l.alcance == "transversal" else l.alcance.split("/")[1]
    s = f"{l.veces}× {donde} · {l.slug} — {l.regla}" + (f" ({sim:.2f})" if sim is not None else "")
    return SECRETO_OMITIDO if texto_con_secreto(s) else corta(s)


def listar(ls, como_json, sims=None):
    if como_json:
        return imprimir_json([{**l.json(), **({"sim": round(s, 3)} if sims else {})} for l, s in zip(ls, sims or [None] * len(ls))])
    if not ls:
        print("sin lecciones (crea una: cb lec \"regla\" --porque … --evidencia …)")
    for l, s in zip(ls, sims or [None] * len(ls)):
        print(linea(l, s))


def main(args):
    from cerebro import esquema, lecciones
    from cerebro.exclusion import texto_con_secreto
    como_json, dry, nueva, todas = bandera(args, "--json"), bandera(args, "--dry"), bandera(args, "--nueva"), bandera(args, "--todas")
    p, porque, evidencia = opcion(args, "-p", None), opcion(args, "--porque", ""), opcion(args, "--evidencia", "")
    buscar, minimo = opcion(args, "-s", None), int(opcion(args, "--veces", 0))
    if any(a.startswith("-") for a in args):
        sys.exit(f"uso: {AYUDA.splitlines()[0].split('   ')[0]} (opción desconocida: {[a for a in args if a.startswith('-')][0]})")
    esq = esquema.cargar(VAULT)
    regla = " ".join(" ".join(args).split())

    if not regla:
        if buscar is not None:
            ls = lecciones.todas(VAULT, visibles(esq))
            hits = [(s, l) for s, l in lecciones.parecidas(buscar, ls) if s > 0][:15]
            return listar([l for _, l in hits], como_json, [s for s, _ in hits])
        if todas:
            ls = [l for l in lecciones.todas(VAULT, visibles(esq)) if l.veces >= minimo]
            return listar(lecciones.mas_repetidas(ls, len(ls)), como_json)
        a = alcance_de(esq, p)
        lista = ["transversal"] + ([a] if a != "transversal" else [])
        return listar(lecciones.mas_repetidas(lecciones.todas(VAULT, lista), 15), como_json)

    if any(texto_con_secreto(t) for t in (regla, porque, evidencia)):
        sys.exit("rechazado: el texto parece tener un secreto; deja solo su nombre")
    a = alcance_de(esq, p)
    hoy = date.today().isoformat()
    c = lecciones.carpeta(VAULT, a)
    with candado(c):  # buscar la parecida y escribir sin que otro cb lec cree la misma o pise la suma
        return registrar(lecciones, regla, porque, evidencia, a, hoy, c, nueva, dry, como_json)


def registrar(lecciones, regla, porque, evidencia, a, hoy, c, nueva, dry, como_json):
    mejor = None if nueva else next(iter(lecciones.parecidas(regla, lecciones.todas(VAULT, [a]))), None)
    if mejor and mejor[0] >= lecciones.UMBRAL:
        sim, l = mejor
        texto, veces = lecciones.texto_sumado(l.path.read_text(), evidencia or f"«{regla}»", hoy)
        if not dry:
            l.path.write_text(texto)
            commit(l.path)
        if como_json:
            return imprimir_json({"accion": "sumada", "ruta": l.ruta, "veces": veces, "sim": round(sim, 3), "regla": l.regla, "dry": dry})
        print(f"{'sumaría' if dry else 'sumada'} {l.ruta} (veces {veces})")
        if dry:
            print(f"  ≈ {corta(l.regla, 140)} (sim {sim:.2f} ≥ {lecciones.UMBRAL})")
        return
    destino = lecciones.ruta_libre(c, lecciones.slug(regla))
    ruta = str(destino.relative_to(VAULT))[:-3]
    if not dry:
        c.mkdir(parents=True, exist_ok=True)
        destino.write_text(lecciones.texto_nuevo(regla, porque, evidencia, a, hoy))
        commit(destino)
    if como_json:
        return imprimir_json({"accion": "creada", "ruta": ruta, "veces": 1, "sim": round(mejor[0], 3) if mejor else None, "dry": dry})
    print(f"{'crearía' if dry else 'creada'} {ruta}")

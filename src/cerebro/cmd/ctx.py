"""cb ctx: paquete de arranque de sesión (ficha + estado + 3 decisiones + 5 lecciones + runbooks), ≤1000 tokens. Lo usa bin/cb-ctx-hook."""
import os
import sys

from cerebro.comun import SECRETO_OMITIDO, VAULT, bandera, imprimir_json, opcion, plano

ORDEN = 60
AYUDA = """cb ctx [DESTINO] [--auto] [--max-tokens 1000] [--json] [--todas]   paquete de arranque: ficha + estado + 3 decisiones +
                        5 lecciones + runbooks del proyecto del cwd (o DESTINO), ≤1000 tokens; solo tu empresa + transversal"""
JSON = ("--auto",)


def destino_ctx(esq, nombre):
    """«empresa/proyecto», «empresa», «proyecto» o alias → (empresa, proyecto|None); sale con la lista si no calza."""
    q = plano(nombre.strip("/"))
    emp, _, proy = q.partition("/")
    if emp in esq["empresas"] and (not proy or proy in esq["empresas"][emp].get("proyectos", [])):
        return emp, proy or None
    duenos = [e for e, d in esq["empresas"].items() if q in d.get("proyectos", [])]
    if len(duenos) == 1:
        return duenos[0], q
    sys.exit("cb ctx: destino desconocido; válidos: " + ", ".join(
        [e for e in esq["empresas"]] + [f"{e}/{p}" for e, d in esq["empresas"].items() for p in d.get("proyectos", [])]))


def main(args):
    from cerebro import contexto as ctxm, esquema
    from cerebro.exclusion import texto_con_secreto
    maximo = int(opcion(args, "--max-tokens", 1000))
    auto, como_json, todas = bandera(args, "--auto"), bandera(args, "--json"), bandera(args, "--todas")
    esq = esquema.cargar(VAULT)
    aqui = esquema.empresa_de_cwd(esq, os.getcwd())
    if args:
        emp, proy = destino_ctx(esq, args[0])
        if aqui and emp != aqui[0] and not todas:
            sys.exit(f"cb ctx: {emp} es otra empresa que la de este cwd ({aqui[0]}); para cruzar empresas: --todas")
    elif auto or aqui:
        emp, proy = aqui if aqui else (None, None)
    else:
        emp, proy = None, None
    limpiar = lambda l: SECRETO_OMITIDO if texto_con_secreto(l) else l
    paq = ctxm.armar(VAULT, emp, proy or None, maximo, limpiar, todas)
    if como_json:
        imprimir_json(paq.json())
    else:
        print(paq.texto())

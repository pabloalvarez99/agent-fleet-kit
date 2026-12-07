"""cb p: ficha de un proyecto, empresa o área transversal; sin nombre, la lista."""
import sys

from cerebro.comun import VAULT, plano
from cerebro.cmd import l

ORDEN = 40
AYUDA = "cb p [PROYECTO]         ficha de empresas/<e>/proyectos/<p> (o de una empresa o área transversal); sin nombre, la lista"


def fichas():
    """nombre → carpeta con ficha.md: «empresa/proyecto», «empresa» y «transversal/área»."""
    out = {f"{f.parts[-4]}/{f.parts[-2]}": f.parent for f in VAULT.glob("empresas/*/proyectos/*/ficha.md")}
    out.update({f.parts[-2]: f.parent for f in VAULT.glob("empresas/*/ficha.md")})
    out.update({f"transversal/{f.parts[-2]}": f.parent for f in VAULT.glob("transversal/*/ficha.md")})
    return out


def main(args):
    todas = fichas()
    if not args:
        print("\n".join(sorted(todas)))
        return
    q = plano(args[0])
    candidatos = [k for k in todas if plano(k) == q or plano(k).endswith("/" + q)] or [k for k in todas if q in plano(k)]
    if len(candidatos) != 1:
        sys.exit("proyectos: " + ", ".join(sorted(todas)))
    l.main([str((todas[candidatos[0]] / "ficha.md").relative_to(VAULT))] + args[1:])

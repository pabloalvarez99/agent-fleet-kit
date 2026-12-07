"""Bitácora diaria (2026-11-16): un archivo por día y carpeta, una sección por sesión.

`cb g …/bitacora/AAAA-MM/AAAA-MM-DD-tema "Título"` agrega `## HH:MM tema — Título` a `…/bitacora/AAAA-MM/AAAA-MM-DD.md`
(frontmatter `destilada: false` hasta que una rutina nocturna lo destila a estado y lecciones). `cb l AAAA-MM-DD-tema` lleva a esa sección. Las notas
viejas con nombre `AAAA-MM-DD-tema.md` no se mueven: si existe la nota, cb g y cb l la usan como antes. Solo stdlib.
"""
import re
from pathlib import Path

DIA_TEMA = re.compile(r"^(?P<base>(?:.*/)?bitacora/\d{4}-\d{2})/(?P<dia>\d{4}-\d{2}-\d{2})-(?P<tema>[^/]+)$")
BARE = re.compile(r"^(?P<dia>\d{4}-\d{2}-\d{2})-(?P<tema>[^/]+)$")
RUNBOOK_FECHADO = re.compile(r"^(?P<empresa>empresas/[^/]+)/proyectos/[^/]+/runbooks/(?P<dia>\d{4}-\d{2}-\d{2})-(?P<tema>[^/]+)$")


def de_runbook_fechado(ruta: str) -> str | None:
    """Un runbook no lleva fecha: «empresas/<e>/proyectos/<p>/runbooks/AAAA-MM-DD-tema» es el reporte de una sesión y va a
    «empresas/<e>/bitacora/AAAA-MM/AAAA-MM-DD-tema». En 4 días se juntaron 84 reportes por PR en runbooks/ (2026-11-16)."""
    m = RUNBOOK_FECHADO.match(ruta.strip("/"))
    return f"{m['empresa']}/bitacora/{m['dia'][:7]}/{m['dia']}-{m['tema']}" if m else None


def partir(ruta: str) -> tuple[str, str, str] | None:
    """«…/bitacora/AAAA-MM/AAAA-MM-DD-tema» → (ruta del día sin .md, día, tema); None si no es de bitácora."""
    m = DIA_TEMA.match(ruta.strip("/"))
    if not m or m.group("base").rsplit("/", 1)[1] != m.group("dia")[:7]:
        return None
    return f"{m.group('base')}/{m.group('dia')}", m.group("dia"), m.group("tema")


def titulo_seccion(hhmm: str, tema: str, titulo: str) -> str:
    return f"## {hhmm} {tema} — {titulo}"


def es_seccion(linea: str, tema: str) -> bool:
    return re.match(rf"## \d{{2}}:\d{{2}} {re.escape(tema)} — ", linea) is not None


def tiene_seccion(texto: str, tema: str) -> bool:
    return any(es_seccion(l, tema) for l in texto.splitlines())


def cabecera_dia(cabecera: str) -> str:
    """Frontmatter de cb g + `destilada: false` antes del cierre."""
    return cabecera[: cabecera.rindex("---\n")] + "destilada: false\n---\n"


def sin_destilar(texto: str) -> str:
    """Una sección nueva vuelve a dejar el día pendiente de destilar."""
    return re.sub(r"^destilada: *\S+$", "destilada: false", texto, count=1, flags=re.M)


def buscar(vault: Path, nombre: str) -> list[tuple[Path, str]]:
    """«AAAA-MM-DD-tema» o «…/bitacora/AAAA-MM/AAAA-MM-DD-tema» → [(archivo del día, título de la sección)]."""
    nombre = nombre.removesuffix(".md").strip("/")
    if (p := partir(nombre)):
        dias = [vault / (p[0] + ".md")]
        dia, tema = p[1], p[2]
    elif (m := BARE.match(nombre)):
        dia, tema = m.group("dia"), m.group("tema")
        dias = sorted(vault.glob(f"**/bitacora/{dia[:7]}/{dia}.md"))
    else:
        return []
    out = []
    for d in dias:
        if d.is_file():
            out += [(d, l) for l in d.read_text(errors="replace").splitlines() if es_seccion(l, tema)][:1]
    return out

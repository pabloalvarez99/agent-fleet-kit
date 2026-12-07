"""Paquete de contexto de un proyecto para el inicio de sesión (2026-11-13).

`cb ctx` arma, dentro de un tope de tokens: ficha del proyecto (y de su empresa) + estado.md + 3 decisiones recientes
+ 5 lecciones con más `veces` (≤300 tokens) + rutas de runbooks. Aislamiento por defecto: solo la empresa pedida y transversal/; ninguna línea que nombre rutas
de otra empresa sale (filtro `ajeno`). Solo stdlib; no toca el índice FTS, así queda en ~30 ms.
"""
import re
from dataclasses import dataclass, field
from pathlib import Path

from cerebro import esquema

# Tokens estimados = caracteres / 3 (más conservador que el chars/3,5 de la línea base: el tope se cumple de verdad).
CHARS_POR_TOKEN = 3
ANCHO = 150
FECHA = re.compile(r"(\d{4}-\d{2}-\d{2})")
SOLO_ENLACE = re.compile(r"^\s*-\s*\[\[[^\]]+\]\]\s*$")


def tokens(texto: str) -> int:
    return -(-len(texto) // CHARS_POR_TOKEN)


@dataclass
class Seccion:
    nombre: str
    ruta: str | None
    lineas: list[str] = field(default_factory=list)


@dataclass
class Paquete:
    empresa: str | None
    proyecto: str | None
    secciones: list[Seccion]
    recortado: bool = False

    def texto(self) -> str:
        return "\n".join(l for s in self.secciones for l in _render(s))

    def json(self) -> dict:
        return {"empresa": self.empresa, "proyecto": self.proyecto, "tokens": tokens(self.texto()), "recortado": self.recortado,
                "secciones": [{"nombre": s.nombre, "ruta": s.ruta, "lineas": s.lineas} for s in self.secciones]}


def _render(s: Seccion) -> list[str]:
    cab = f"## {s.nombre}" + (f" ({s.ruta})" if s.ruta else "")
    return [cab, *s.lineas] if s.nombre else list(s.lineas)


def _corta(s: str, n: int = ANCHO) -> str:
    s = s.rstrip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _cuerpo(texto: str) -> list[str]:
    """Líneas útiles de una nota: sin frontmatter, sin vacías, sin listas de puros [[enlaces]] ni duplicadas."""
    if texto.startswith("---\n") and (fin := texto.find("\n---", 4)) >= 0:
        texto = texto[fin + 4:]
    vistas, out = set(), []
    for linea in texto.splitlines():
        if not linea.strip() or SOLO_ENLACE.match(linea) or linea in vistas:
            continue
        vistas.add(linea)
        out.append(_corta(re.sub(r"^#+ ", "### ", linea)))  # títulos de la nota bajo el ## de la sección
    return out


def marcas_ajenas(esq: dict, empresa: str | None) -> list[str]:
    """Cadenas que delatan a otra empresa: su carpeta del vault y sus cwd (~/… y ruta absoluta)."""
    if empresa is None:
        return []
    home = str(Path.home())
    marcas = []
    for otra in esq["empresas"]:
        if otra == empresa:
            continue
        marcas.append(f"empresas/{otra}")
        for prefijo, destino in esq.get("cwd", {}).items():
            if destino.split("/")[0] == otra:
                marcas += [prefijo, prefijo.replace("~", home, 1)]
    return marcas


def ajeno(linea: str, marcas: list[str]) -> bool:
    return any(m in linea for m in marcas)


def _decisiones(vault: Path, empresa: str, proyecto: str | None, n: int) -> list[Path]:
    """Las n más recientes (fecha del nombre o del frontmatter; si no, mtime) del proyecto, la empresa y transversal."""
    carpetas = [vault / "transversal" / "decisiones"]
    if proyecto:
        carpetas.append(vault / "empresas" / empresa / "proyectos" / proyecto / "decisiones")
    notas = [p for c in carpetas if c.is_dir() for p in c.rglob("*.md")]

    def clave(p: Path):
        m = FECHA.search(p.name)
        return (m.group(1) if m else "0000-00-00", p.stat().st_mtime)

    return sorted(notas, key=clave, reverse=True)[:n]


def _resumen(texto: str) -> str:
    fm = esquema.frontmatter(texto)
    if fm.get("resumen"):
        return fm["resumen"]
    for linea in _cuerpo(texto):
        if not linea.startswith("### "):
            return linea
    return ""


def _titulo(texto: str, p: Path) -> str:
    fm = esquema.frontmatter(texto)
    if fm.get("título") or fm.get("titulo"):
        return fm.get("título") or fm["titulo"]
    for linea in _cuerpo(texto):
        if linea.startswith("### "):
            return linea[4:]
    return p.stem


def armar(vault: Path, empresa: str | None, proyecto: str | None, max_tokens: int = 1000,
          limpiar=lambda l: l, todas: bool = False) -> Paquete:
    """Arma el paquete. `limpiar` reemplaza líneas con secretos (lo pasa cb). Sin empresa: portada corta."""
    esq = esquema.cargar(vault)
    rel = lambda p: str(p.relative_to(vault))
    if empresa is None:
        return _recortar(Paquete(None, None, [_portada(esq)]), max_tokens)
    marcas = [] if todas else marcas_ajenas(esq, empresa)
    filtra = lambda ls: [limpiar(l) for l in ls if not ajeno(l, marcas)]
    nombre = esq["empresas"][empresa]["nombre"]
    cab = f"# Contexto: {nombre}" + (f" / {proyecto}" if proyecto else "") + \
          (" (todas las empresas)" if todas else f" (solo {empresa} + transversal; otra empresa: --todas)")
    secciones = [Seccion("", None, [cab])]
    base_e = vault / "empresas" / empresa
    base_p = base_e / "proyectos" / proyecto if proyecto else None
    for nom, p, tope in (("Ficha", base_p / "ficha.md" if base_p else None, 22), ("Empresa", base_e / "ficha.md", 8),
                         ("Estado", base_p / "estado.md" if base_p else None, 40)):
        if p and p.is_file():
            secciones.append(Seccion(nom, rel(p), filtra(_cuerpo(p.read_text(errors="replace")))[:tope]))
    decs = []
    for p in _decisiones(vault, empresa, proyecto, 12):  # se salta las que nombran a otra empresa; quedan 3
        t = p.read_text(errors="replace")
        par = [_corta(f"- {_titulo(t, p)} — {rel(p)}"), _corta("  " + _resumen(t))]
        if len(decs) < 6 and not any(ajeno(l, marcas) for l in par):
            decs += [limpiar(l) for l in par]
    if decs:
        secciones.append(Seccion("Decisiones recientes", None, decs))
    if (lecs := _lecciones(vault, empresa, proyecto, marcas, limpiar)):
        secciones.append(Seccion("Lecciones (más repetidas; todas: cb lec)", None, lecs))
    if base_p and (rb := base_p / "runbooks").is_dir():
        todos = sorted(rb.rglob("*.md"))
        fechados = [p for p in todos if re.match(r"\d{4}-\d{2}-\d{2}-", p.name)]
        # Primero los runbooks de verdad (sin fecha); después los reportes fechados que quedaron ahí, del más nuevo al más viejo.
        rutas = filtra([f"- {rel(p)}" for p in [p for p in todos if p not in fechados] + fechados[::-1]])
        if rutas:
            secciones.append(Seccion("Runbooks", None, rutas[:12]))
    secciones.append(Seccion("", None, ["Más: cb q \"pregunta\" (≤5 fragmentos) · cb l <nota> -s <sección> · cb p <proyecto> · "
                                        "cb lec \"regla\" (tras un error o corrección)"]))
    return _recortar(Paquete(empresa, proyecto, secciones), max_tokens)


def _lecciones(vault: Path, empresa: str, proyecto: str | None, marcas: list[str], limpiar, n: int = 5,
               max_tokens: int = 300) -> list[str]:
    """Las n lecciones con más `veces` del proyecto + transversal, una línea cada una, ≤max_tokens en total."""
    from cerebro import lecciones
    alcances = ["transversal"] + ([f"{empresa}/{proyecto}"] if proyecto else [])
    lineas = []
    for l in lecciones.mas_repetidas(lecciones.todas(vault, alcances), n):
        linea = _corta(f"- {l.veces}× {l.regla} ({l.slug})", 140)
        if ajeno(linea, marcas) or tokens("\n".join(lineas + [linea])) > max_tokens:
            continue
        lineas.append(limpiar(linea))
    return lineas


def _portada(esq: dict) -> Seccion:
    lineas = ["# Cerebro (sin empresa para este cwd)", "Empresas y proyectos: " + " · ".join(
        f"{e}/{p}" for e, d in esq["empresas"].items() for p in d.get("proyectos", []))]
    lineas += ["Contexto de uno: cb ctx <empresa/proyecto> · buscar: cb q \"pregunta\" · leer: cb l <nota> -s <sección> · portada: cb"]
    return Seccion("", None, lineas)


def _recortar(paq: Paquete, max_tokens: int) -> Paquete:
    """Quita líneas desde el final de las secciones más largas hasta caber; la cabecera y el pie no se tocan."""
    while tokens(paq.texto()) > max_tokens:
        candidatas = [s for s in paq.secciones if s.nombre and s.lineas]
        if not candidatas:
            # Ni la portada cabe: recorte duro de texto.
            ultima = paq.secciones[-1]
            if not ultima.lineas:
                break
            ultima.lineas.pop()
            paq.recortado = True
            continue
        mayor = max(candidatas, key=lambda s: len("\n".join(s.lineas)))
        mayor.lineas.pop()
        if not mayor.lineas:
            paq.secciones.remove(mayor)
        paq.recortado = True
    return paq

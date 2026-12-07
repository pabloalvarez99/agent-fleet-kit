"""Lecciones (2026-11-16): reglas cortas que suben `veces` cada vez que se repiten.

Viven en transversal/lecciones/<slug>.md y empresas/<e>/proyectos/<p>/lecciones/<slug>.md (tipo «leccion» en
vault/ESQUEMA.toml). `cb lec` las escribe y `cb ctx` muestra las que más se repiten. Parecidas = BM25 normalizado
entre reglas (el porqué agrega ruido: baja el margen del juego de 0,08 a 0,015), sin LLM; el umbral sale del juego de prueba de tests/cb/test_lec.py. Solo stdlib.
"""
import math
import re
from dataclasses import dataclass
from pathlib import Path

from cerebro import esquema

# Similitud mínima (0..1) para sumar a una lección existente en vez de crear otra. Ajustado con tests/cb/test_lec.py
# (JUEGO_PARAFRASIS / JUEGO_DISTINTAS): ahí está el margen entre la paráfrasis más floja y la distinta más parecida.
UMBRAL = 0.34
K1, B = 1.2, 0.75
STOP = set("""a al algo ante antes asi aun cada como con contra cual cuando de del desde donde dos e el ella en entre era es esa
ese eso esta este esto estos fue ha hay la las le les lo los mas me mi muy nada ni no nos o otra otro para pero poco por porque
que se sea ser si sin sino sobre solo su sus tal tambien te tiene todo tras tu un una uno unos y ya yo the to of and or in is it
siempre nunca cosa hacer hace haz usa usar""".split())


@dataclass
class Leccion:
    path: Path
    ruta: str          # relativa al vault, sin .md
    regla: str
    porque: str
    veces: int
    creada: str
    ultima: str
    estructura: str
    alcance: str       # «transversal» o «empresa/proyecto»

    @property
    def slug(self) -> str:
        return self.path.stem

    def json(self) -> dict:
        return {"ruta": self.ruta, "regla": self.regla, "veces": self.veces, "creada": self.creada, "ultima": self.ultima,
                "estructura": self.estructura or None, "alcance": self.alcance}


def carpeta(vault: Path, alcance: str) -> Path:
    if alcance == "transversal":
        return vault / "transversal" / "lecciones"
    emp, _, proy = alcance.partition("/")
    return vault / "empresas" / emp / "proyectos" / proy / "lecciones"


def alcances(esq: dict, empresa: str | None = None) -> list[str]:
    """transversal + los proyectos de `empresa` (o de todas si es None)."""
    return ["transversal"] + [f"{e}/{p}" for e, d in esq["empresas"].items() if empresa in (None, e) for p in d.get("proyectos", [])]


def leer(path: Path, vault: Path, alcance: str) -> Leccion:
    texto = path.read_text(errors="replace")
    fm = esquema.frontmatter(texto)
    cuerpo = texto[texto.find("\n---", 4) + 4:] if texto.startswith("---\n") else texto
    regla = fm.get("título") or next((l[2:].strip() for l in cuerpo.splitlines() if l.startswith("# ")), path.stem)
    m = re.search(r"^Por qué: (.+)$", cuerpo, re.M)
    try:
        veces = int(fm.get("veces", "1"))
    except ValueError:
        veces = 1
    return Leccion(path, str(path.relative_to(vault))[:-3], regla, m.group(1).strip() if m else "", veces,
                   fm.get("creada", ""), fm.get("ultima", ""), fm.get("estructura", ""), alcance)


def todas(vault: Path, lista: list[str]) -> list[Leccion]:
    out = []
    for a in lista:
        c = carpeta(vault, a)
        if c.is_dir():
            out += [leer(p, vault, a) for p in sorted(c.glob("*.md"))]
    return out


def mas_repetidas(ls: list[Leccion], n: int) -> list[Leccion]:
    return sorted(ls, key=lambda l: (l.veces, l.ultima), reverse=True)[:n]


# --- parecidas (BM25) ---

def terminos(texto: str) -> list[str]:
    """Minúsculas sin tildes, sin palabras vacías, raíz = primeras 5 letras (alcanza para plurales y conjugaciones)."""
    from cerebro.comun import plano
    return [w[:5] for w in re.findall(r"[a-z0-9]+", plano(texto)) if len(w) > 1 and w not in STOP]


def _bm25(q: list[str], d: list[str], df: dict, n: int, prom: float) -> float:
    tf = {}
    for t in d:
        tf[t] = tf.get(t, 0) + 1
    s = 0.0
    for t in set(q):
        if t in tf:
            idf = math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
            s += idf * tf[t] * (K1 + 1) / (tf[t] + K1 * (1 - B + B * len(d) / prom))
    return s


def similitudes(consulta: str, docs: list[str]) -> list[float]:
    """Similitud 0..1 de `consulta` con cada doc: BM25 en ambos sentidos, cada uno dividido por su máximo (el texto contra
    sí mismo), y promediado. Simétrica, así una regla corta y una larga que dicen lo mismo puntúan igual que al revés."""
    q = terminos(consulta)
    ds = [terminos(d) for d in docs]
    corpus = ds + [q]
    n = len(corpus)
    prom = sum(map(len, corpus)) / n or 1
    df = {}
    for d in corpus:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    qq = _bm25(q, q, df, n, prom) or 1
    out = []
    for d in ds:
        dd = _bm25(d, d, df, n, prom) or 1
        out.append((_bm25(q, d, df, n, prom) / qq + _bm25(d, q, df, n, prom) / dd) / 2)
    return out


def parecidas(consulta: str, ls: list[Leccion]) -> list[tuple[float, Leccion]]:
    """Lecciones ordenadas por similitud, mayor primero."""
    sims = similitudes(consulta, [l.regla for l in ls])
    return sorted(zip(sims, ls), key=lambda x: -x[0])


# --- escritura ---

def slug(regla: str) -> str:
    from cerebro.comun import plano
    palabras = list(dict.fromkeys(w for w in re.findall(r"[a-z0-9]+", plano(regla)) if w not in STOP))
    s = ""
    for w in palabras:
        if len(s) + len(w) + 1 > 60:
            break
        s = f"{s}-{w}" if s else w
    return s or "leccion"


def ruta_libre(c: Path, base: str) -> Path:
    p, i = c / f"{base}.md", 2
    while p.exists():
        p, i = c / f"{base}-{i}.md", i + 1
    return p


def linea_evidencia(evidencia: str, hoy: str) -> str:
    e = " ".join(evidencia.split())
    return f"- {e}" if re.match(r"\d{4}-\d{2}-\d{2}\b", e) else f"- {hoy}: {e}"


def texto_nuevo(regla: str, porque: str, evidencia: str, alcance: str, hoy: str) -> str:
    from cerebro.comun import corta
    emp, _, proy = alcance.partition("/") if alcance != "transversal" else ("transversal", "", "")
    campos = [("título", regla), ("fecha", hoy), ("fuente", "agente"), ("empresa", emp), ("proyecto", proy), ("tipo", "leccion"),
              ("vigente", "sí"), ("resumen", corta(porque or regla, 140)), ("veces", 1), ("creada", hoy), ("ultima", hoy)]
    cab = "---\n" + "".join(f"{k}: {v}\n" for k, v in campos) + "---\n"
    cuerpo = f"# {regla}\n\n" + (f"Por qué: {porque}\n\n" if porque else "")
    return cab + cuerpo + "## Evidencia\n" + linea_evidencia(evidencia or "creada", hoy) + "\n"


def texto_sumado(texto: str, evidencia: str, hoy: str) -> tuple[str, int]:
    """Sube `veces`, fija `ultima` y agrega la evidencia al final. Devuelve (texto, veces nueva)."""
    fin = texto.find("\n---", 4)
    cab, resto = texto[:fin], texto[fin:]
    m = re.search(r"^veces: *(\d+)", cab, re.M)
    veces = (int(m.group(1)) if m else 1) + 1
    cab = re.sub(r"^veces:.*$", f"veces: {veces}", cab, flags=re.M) if m else cab + f"\nveces: {veces}"
    cab = re.sub(r"^ultima:.*$", f"ultima: {hoy}", cab, flags=re.M) if re.search(r"^ultima:", cab, re.M) else cab + f"\nultima: {hoy}"
    resto = resto.rstrip("\n") + "\n"
    if "\n## Evidencia" not in resto:
        resto += "\n## Evidencia\n"
    return cab + resto + linea_evidencia(evidencia, hoy) + "\n", veces

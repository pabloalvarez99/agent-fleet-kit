"""Índice del vault y de los docs de repos. Solo stdlib.

Una base propia (db/vault.sqlite, WAL), fuera de git: si se borra, la próxima consulta la arma de nuevo.
- docs: una fila por nota o doc de repo, con el texto original y su versión `plano` (minúsculas, sin tildes).
  `cb b` cuenta subcadenas en SQL sobre `plano`: mismo puntaje que antes, sin leer 2300 archivos.
- trozos + trozos_fts: cada doc partido por título y en ventanas de ≤12 líneas. `cb q` los ordena con bm25.
Se actualiza solo, por mtime, al consultar: el vault en cada consulta (stat ~10 ms), los repos cada REPOS_CADA s.
"""
import os
import re
import sqlite3
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path

HOME = Path.home()
FUERA = {".obsidian", ".git", "plantillas"}
ARCHIVO = {"archivo"}
VENTANA = 12
MAX_BYTES = 5 * 2**20  # una nota más grande entra al índice sin texto
REPOS_CADA = 300
VERSION = "5"

# Docs de repos: de cada carpeta de [cwd] en ESQUEMA.toml se indexan README*, AGENTS.md, CLAUDE.md de la raíz y docs/**.
RAIZ_DOCS = ("README.md", "README.es.md", "AGENTS.md", "CLAUDE.md")

VACIAS = set(
    "a al algo como con cual cuales cuando de del donde el ella en entre era es esa ese eso esta este esto hay la las le "
    "lo los mas me mi no o para pero por porque que quien se si sin sobre su sus tan te un una uno unos y ya "
    "the of to and is in for on how what why which with qué cómo cuál dónde cuándo por qué hace hacer".split()
)

ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS docs(
  id INTEGER PRIMARY KEY, ruta TEXT UNIQUE, fuente TEXT, mtime REAL, size INTEGER,
  empresa TEXT, proyecto TEXT, archivo INTEGER, nombre_plano TEXT, plano TEXT, texto TEXT);
CREATE TABLE IF NOT EXISTS trozos(id INTEGER PRIMARY KEY, doc INTEGER, l0 INTEGER, l1 INTEGER, ruta TEXT, titulo TEXT, texto TEXT);
CREATE INDEX IF NOT EXISTS trozos_doc ON trozos(doc);
CREATE VIRTUAL TABLE IF NOT EXISTS trozos_voc USING fts5vocab(trozos_fts, 'row');
CREATE VIRTUAL TABLE IF NOT EXISTS trozos_fts USING fts5(
  ruta, titulo, texto, content='trozos', content_rowid='id', tokenize='unicode61 remove_diacritics 2', prefix='3 5');
"""


def plano(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


@dataclass(frozen=True)
class Doc:
    ruta: str          # vault: relativa sin .md; repo: ~/… con extensión
    fuente: str        # vault | repo
    path: Path
    empresa: str       # una de [empresas] | transversal | personal | archivo
    proyecto: str
    archivo: bool


def _empresa_vault(partes) -> tuple[str, str]:
    if partes[0] in ARCHIVO:
        return "archivo", ""
    if partes[0] == "empresas" and len(partes) > 2:
        proy = partes[3] if len(partes) > 4 and partes[2] == "proyectos" else ""
        return partes[1], proy
    if partes[0] == "personal":
        return "personal", ""
    return "transversal", ""


def docs_vault(vault: Path):
    """(Doc, stat) de cada nota. scandir: un stat por archivo y sin Path intermedios (el recorrido corre en cada consulta)."""
    base = len(str(vault)) + 1
    vivo = os.path.join(str(vault), "vivo")  # archivos generados (tableros): no son notas
    pila = [str(vault)]
    while pila:
        with os.scandir(pila.pop()) as it:
            for e in it:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in FUERA and e.path != vivo:
                        pila.append(e.path)
                elif e.name.endswith(".md"):
                    rel = e.path[base:-3]
                    partes = rel.split(os.sep)
                    emp, proy = _empresa_vault(partes)
                    yield Doc(rel, "vault", Path(e.path), emp, proy, partes[0] in ARCHIVO), e.stat()


def repos_de(vault: Path):
    """(raíz, empresa, proyecto) de cada carpeta de [cwd] en ESQUEMA.toml: los repos cuyos docs se indexan."""
    from cerebro import esquema
    for prefijo, destino in esquema.cargar(vault).get("cwd", {}).items():
        emp, _, proy = destino.partition("/")
        yield Path(prefijo.replace("~", str(HOME), 1)), emp, proy


def docs_repos(repos):
    from cerebro.exclusion import es_secreto
    for raiz, emp, proy in repos:
        if not raiz.is_dir():
            continue
        cands = [raiz / n for n in RAIZ_DOCS]
        if (raiz / "docs").is_dir():
            for r, dirs, archivos in os.walk(raiz / "docs"):
                dirs[:] = [d for d in dirs if d not in {"node_modules", ".git"}]
                cands += [Path(r) / a for a in archivos if a.endswith((".md", ".mdx"))]
        for p in cands:
            if p.is_file() and not es_secreto(str(p)):
                ruta = "~/" + str(p.relative_to(HOME)) if p.is_relative_to(HOME) else str(p)
                yield Doc(ruta, "repo", p, emp, proy, False), p.stat()


def trocear(texto: str) -> list[tuple[int, int, str, str]]:
    """(línea inicial 1-based, línea final, título de sección, texto). Sin frontmatter; ventanas de ≤VENTANA líneas."""
    lineas = texto.splitlines()
    i = 0
    if lineas[:1] == ["---"]:
        for j in range(1, min(len(lineas), 40)):
            if lineas[j] == "---":
                i = j + 1
                break
    trozos, titulo, cuerpo, l0 = [], "", [], i + 1
    tema = next((l.lstrip("# ").strip() for l in lineas[i:i + 15] if l.startswith("# ")), "")

    def cerrar(fin):
        if any(c.strip() for c in cuerpo):
            completo = titulo if not tema or titulo == tema else f"{tema} · {titulo}"
            trozos.append((l0, fin, completo, "\n".join(cuerpo)))

    cerca = False
    for n in range(i, len(lineas)):
        linea = lineas[n]
        if linea.startswith("```"):
            cerca = not cerca
        if linea.startswith("#") and not cerca:
            cerrar(n)
            titulo, cuerpo, l0 = linea.lstrip("# ").strip(), [], n + 2
            continue
        if not cuerpo:
            l0 = n + 1
        cuerpo.append(linea)
        if len(cuerpo) >= VENTANA:
            cerrar(n + 1)
            cuerpo = []
    cerrar(len(lineas))
    return trozos


def abrir(db: Path, solo_lectura=False) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db, timeout=3, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(ESQUEMA)
    if (v := con.execute("SELECT v FROM meta WHERE k='version'").fetchone()) and v[0] != VERSION:
        con.executescript("DELETE FROM trozos; DELETE FROM docs; DELETE FROM meta; INSERT INTO trozos_fts(trozos_fts) VALUES('rebuild');")
    con.execute("INSERT OR REPLACE INTO meta VALUES('version', ?)", (VERSION,))
    return con


def _meta(con, k, defecto=None):
    r = con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return r[0] if r else defecto


def _borrar(con, doc_id):
    for tid, ruta, titulo, texto in con.execute("SELECT id, ruta, titulo, texto FROM trozos WHERE doc=?", (doc_id,)).fetchall():
        con.execute("INSERT INTO trozos_fts(trozos_fts, rowid, ruta, titulo, texto) VALUES('delete', ?, ?, ?, ?)", (tid, ruta, titulo, texto))
    con.execute("DELETE FROM trozos WHERE doc=?", (doc_id,))
    con.execute("DELETE FROM docs WHERE id=?", (doc_id,))


def _insertar(con, d: Doc, st):
    texto = d.path.read_text(errors="ignore") if st.st_size <= MAX_BYTES else ""
    cur = con.execute(
        "INSERT INTO docs(ruta, fuente, mtime, size, empresa, proyecto, archivo, nombre_plano, plano, texto) VALUES(?,?,?,?,?,?,?,?,?,?)",
        (d.ruta, d.fuente, st.st_mtime, st.st_size, d.empresa, d.proyecto, int(d.archivo), plano(d.ruta), plano(texto), texto),
    )
    ruta_fts = d.ruta.replace("/", " ").replace("-", " ")
    for l0, l1, titulo, cuerpo in trocear(texto):
        t = con.execute("INSERT INTO trozos(doc, l0, l1, ruta, titulo, texto) VALUES(?,?,?,?,?,?)", (cur.lastrowid, l0, l1, ruta_fts, titulo, cuerpo))
        con.execute("INSERT INTO trozos_fts(rowid, ruta, titulo, texto) VALUES(?,?,?,?)", (t.lastrowid, ruta_fts, titulo, cuerpo))


def actualizar(con, vault: Path, repos=None, forzar_repos=False) -> int:
    """Pone el índice al día por mtime/tamaño. Devuelve cuántos docs cambiaron. Si otro proceso escribe, no espera: usa lo que hay."""
    ahora = time.time()
    fuentes = ["vault"]
    if forzar_repos or ahora - float(_meta(con, "repos_ts", 0)) > REPOS_CADA:
        fuentes.append("repo")
    vistos = {d.ruta: (d, st) for d, st in docs_vault(vault)}
    if "repo" in fuentes:
        vistos.update((d.ruta, (d, st)) for d, st in docs_repos(repos_de(vault) if repos is None else repos))
    previos = {r: (i, m, s) for i, r, m, s in con.execute(
        f"SELECT id, ruta, mtime, size FROM docs WHERE fuente IN ({','.join('?' * len(fuentes))})", fuentes)}
    cambios = []
    for ruta, (d, st) in vistos.items():
        p = previos.get(ruta)
        if not p or p[1] != st.st_mtime or p[2] != st.st_size:
            cambios.append((d, st, p))
    borrados = [p[0] for r, p in previos.items() if r not in vistos]
    if not cambios and not borrados and "repo" not in fuentes:
        return 0
    try:
        con.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError:
        return 0
    try:
        for doc_id in borrados:
            _borrar(con, doc_id)
        for d, st, p in cambios:
            if p:
                _borrar(con, p[0])
            _insertar(con, d, st)
        if "repo" in fuentes:
            con.execute("INSERT OR REPLACE INTO meta VALUES('repos_ts', ?)", (str(ahora),))
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise
    return len(cambios) + len(borrados)


def contar_notas(con, terms: list[str], archivo: bool, n: int):
    """Puntaje de `cb b` (igual al de antes): por término, apariciones en el texto + 5× en la ruta, sin tildes.
    Devuelve (top n [(todos, total, ruta, id)], cuántas notas coinciden). Solo vault; el texto se pide con texto_de.
    Las notas con todos los términos van primero: si hay ≥n, solo esas se puntúan (contar con replace() es lo caro)."""
    puntos = " + ".join(
        "(length(plano) - length(replace(plano, ?1, ''))) / length(?1) + 5 * ((length(nombre_plano) - length(replace(nombre_plano, ?1, ''))) / length(?1))"
        .replace("?1", f"?{i + 2}") for i in range(len(terms)))
    tiene = [f"(instr(plano, ?{i + 2}) > 0 OR instr(nombre_plano, ?{i + 2}) > 0)" for i in range(len(terms))]
    base = "FROM docs WHERE fuente='vault' AND (archivo=0 OR ?1)"
    args = [int(archivo), *terms]
    alguno = con.execute(f"SELECT count(*) {base} AND ({' OR '.join(tiene)})", args).fetchone()[0]
    filas = [(True, total, ruta, i) for ruta, i, total in
             con.execute(f"SELECT ruta, id, {puntos} AS p {base} AND {' AND '.join(tiene)} ORDER BY p DESC, ruta DESC LIMIT ?{len(terms) + 2}", args + [n])]
    if len(filas) < n:
        resto = con.execute(f"SELECT ruta, id, {puntos} AS p {base} AND ({' OR '.join(tiene)}) AND NOT ({' AND '.join(tiene)}) "
                            f"ORDER BY p DESC, ruta DESC LIMIT ?{len(terms) + 2}", args + [n - len(filas)])
        filas += [(False, total, ruta, i) for ruta, i, total in resto]
    return filas, alguno


def texto_de(con, doc_id) -> tuple[str, str]:
    """(texto, plano) de un doc: plano ya está guardado, así la mejor línea no normaliza tildes línea por línea."""
    return con.execute("SELECT texto, plano FROM docs WHERE id=?", (doc_id,)).fetchone()


@dataclass(frozen=True)
class Fragmento:
    ruta: str
    l0: int
    l1: int
    titulo: str
    lineas: list[str]
    empresa: str


def terminos(pregunta: str) -> list[str]:
    """Palabras útiles de la pregunta, sin tildes ni vacías. Las compuestas (wip-gate, ci-state) quedan con espacio: frase."""
    vistos = []
    for palabra in plano(pregunta).split():
        sub = re.findall(r"[a-z0-9]+", palabra)
        if not sub:
            continue
        t = " ".join(sub)
        if len(sub) == 1 and (len(t) < 2 or t in VACIAS):
            continue
        if t not in vistos:
            vistos.append(t)
    return vistos


def _consulta(toks):
    return " OR ".join(f'"{t}"*' if len(t) >= PREFIJO_MIN and " " not in t else f'"{t}"' for t in toks)


# bm25 es negativo (más negativo = mejor). Lo curado (decisiones, runbooks, ADR, fichas, estados) es la respuesta vigente
# y pesa más; la bitácora es historia y pesa menos. Lo demás (docs, diseño, reportes) queda en 1.
PESO_CURADO = 1.5
PESO_BITACORA = 0.6
CURADO = "'*/decisiones/*' OR d.ruta GLOB '*/runbooks/*' OR d.ruta GLOB '*/adr/*' OR d.ruta GLOB '*/ficha' OR d.ruta GLOB '*/estado'"
PREFIJO_MIN = 7
CANDIDATOS = 400


def preguntar(con, pregunta: str, n=5, empresas: set[str] | None = None, archivo=False) -> list[Fragmento]:
    """≤n fragmentos (uno por doc) ordenados por bm25 (ruta ×4, título ×3, texto ×1). empresas=None: todas."""
    toks = terminos(pregunta)
    if not toks:
        return []
    filtro, params = "", [PESO_CURADO, PESO_BITACORA, _consulta(toks)]
    if empresas is not None:
        filtro += f" AND d.empresa IN ({','.join('?' * len(empresas))})"
        params += sorted(empresas)
    if not archivo:
        filtro += " AND d.archivo = 0"
    sql = (f"SELECT d.ruta, t.l0, t.l1, t.titulo, t.texto, d.empresa, d.fuente, bm25(trozos_fts, 4.0, 3.0, 1.0) * (CASE WHEN d.ruta GLOB {CURADO} THEN ? WHEN d.ruta LIKE '%/bitacora/%' THEN ? ELSE 1.0 END) AS r "
           f"FROM trozos_fts JOIN trozos t ON t.id = trozos_fts.rowid JOIN docs d ON d.id = t.doc "
           f"WHERE trozos_fts MATCH ? {filtro} ORDER BY r LIMIT {CANDIDATOS}")
    filas = con.execute(sql, params)
    salida, vistos = [], set()
    for ruta, l0, l1, titulo, texto, emp, _, _ in filas:
        if ruta in vistos or texto in vistos:  # el vault guarda copias de docs de repos: no gastar dos puestos en lo mismo
            continue
        vistos.update((ruta, texto))
        salida.append(Fragmento(ruta, l0, l1, titulo, mejores_lineas(texto, toks), emp))
        if len(salida) >= n:
            break
    return salida


def mejores_lineas(texto: str, toks: list[str], k=3) -> list[str]:
    lineas = [(i, l) for i, l in enumerate(texto.splitlines()) if l.strip(" -#>|")]
    puntos = [(sum(t.replace(" ", "-") in plano(l) or t in plano(l) for t in toks), -i, l) for i, l in lineas]
    elegidas = sorted(sorted(puntos, reverse=True)[:k], key=lambda p: -p[1])
    return [l for _, _, l in elegidas]

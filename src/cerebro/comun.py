"""Lo que comparten los subcomandos de cb (src/cerebro/cmd/*.py). Solo stdlib liviana: cb arranca en ≤100 ms.

Agregar un subcomando = agregar src/cerebro/cmd/<nombre>.py con AYUDA y main(args); la ayuda se arma sola.
"""
import os
import sys
import time
import unicodedata
from pathlib import Path

RAIZ = Path(os.environ.get("CEREBRO_RAIZ", Path.home() / "cerebro"))
VAULT = RAIZ / "vault"
VAULT_DB = Path(os.environ.get("CEREBRO_INDICE", RAIZ / "db" / "vault.sqlite"))
ANCHO = 150
FUERA = {".obsidian", ".git", "plantillas"}
VIVO = "vivo"  # vault/vivo: archivos generados (tableros); fuera de git, del índice y de cb doctor
ARCHIVO = {"archivo"}
SECRETO_OMITIDO = "(línea omitida: parece un secreto)"


def plano(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def corta(s, n=ANCHO):
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def notas(archivo=False):
    for p in VAULT.rglob("*.md"):
        partes = p.relative_to(VAULT).parts
        if FUERA.intersection(partes) or partes[0] == VIVO or (not archivo and partes[0] in ARCHIVO):
            continue
        yield p


def rel(p):
    return str(p.relative_to(VAULT))[:-3]


def opcion(args, flag, defecto):
    if flag in args:
        i = args.index(flag)
        v = args[i + 1] if i + 1 < len(args) else defecto
        del args[i : i + 2]
        return v
    return defecto


def bandera(args, flag):
    if flag in args:
        args.remove(flag)
        return True
    return False


def imprimir_json(dato):
    import json
    print(json.dumps(dato, ensure_ascii=False))


def resolver(nombre, base=VAULT):
    """Nombre aproximado de nota → Path; sale con las candidatas si hay varias o ninguna."""
    directo = base / (nombre if nombre.endswith(".md") else nombre + ".md")
    if directo.is_file():
        return directo
    q = plano(nombre.removesuffix(".md"))
    cands = [p for p in notas(True) if base in p.parents]
    exactos = [p for p in cands if plano(p.stem) == q or plano(rel(p)).endswith(q)]
    parecidos = exactos or [p for p in cands if q in plano(rel(p))]
    if len(parecidos) == 1:
        return parecidos[0]
    if not parecidos:
        sys.exit(f"no hay nota «{nombre}»; prueba: cb b {nombre}")
    vivos = [p for p in parecidos if not ARCHIVO.intersection(p.parts)]
    if len(vivos) == 1:
        return vivos[0]
    sys.exit("varias notas:\n" + "\n".join("  " + rel(p) for p in parecidos[:12]))


# --- escritura (cb g, cb e) ---

def validar(ruta, tipo_pedido):
    from cerebro import esquema
    esq = esquema.cargar(VAULT)
    try:
        d = esquema.clasificar(esq, ruta)
        return d, esquema.resolver_tipo(esq, d, tipo_pedido), esq
    except esquema.FueraDeEsquema as e:
        sys.exit(f"rechazado: {e}")


def cabecera(titulo, d, tipo, resumen, hoy):
    campos = [("título", titulo), ("fecha", hoy), ("fuente", "agente")]
    if not d.legado:
        campos += [("empresa", d.empresa or "transversal"), ("proyecto", d.proyecto or ""), ("tipo", tipo), ("vigente", "sí"),
                   ("resumen", corta(resumen, 140))]
    elif tipo != "doc":
        campos.append(("tipo", tipo))
    return "---\n" + "".join(f"{k}: {v}\n" for k, v in campos) + "---\n"


def _git(*args, intentos=40):
    """git en RAIZ; reintenta mientras otro proceso tenga .git/index.lock (varios agentes hacen cb g a la vez)."""
    import subprocess
    for i in range(intentos):
        r = subprocess.run(["git", "-C", str(RAIZ), *args], capture_output=True, text=True)
        if r.returncode == 0 or "index.lock" not in r.stderr:
            return r
        time.sleep(min(0.05 * (i + 1), 0.5))
    return r


def commit(p):
    """Commit solo de `p` (pathspec): nunca se lleva lo que otro agente dejó en el staging."""
    r = _git("add", "--", str(p))
    if r.returncode:
        sys.stderr.write(r.stderr)
        return
    r = _git("commit", "-qm", f"nota: {rel(p)}", "--", str(p))
    if r.returncode:
        sys.stderr.write(r.stderr)


def leer_cuerpo(titulo=""):
    from cerebro.exclusion import texto_con_secreto
    cuerpo = sys.stdin.read().strip()
    if texto_con_secreto(cuerpo) or texto_con_secreto(titulo):
        sys.exit("rechazado: el texto parece tener un secreto; deja solo su nombre")
    return cuerpo


def destino(ruta):
    p = VAULT / (ruta + ".md")
    if VAULT.resolve() not in p.resolve().parents:
        sys.exit("ruta fuera del vault")
    return p


def candado(p):
    """Exclusión entre procesos para leer, modificar, escribir y hacer commit de `p`: la bitácora del día y las lecciones
    tienen muchos escritores y, sin esto, dos `cb` a la vez pierden una escritura (tests/test_bitacora_concurrente.py)."""
    import fcntl
    import hashlib
    from contextlib import contextmanager

    @contextmanager
    def _cerrojo():
        d = RAIZ / "db" / "candados"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / (hashlib.sha1(str(Path(p).resolve()).encode()).hexdigest()[:16] + ".lock"), "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield
    return _cerrojo()

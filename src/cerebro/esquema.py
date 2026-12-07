"""Esquema del vault (vault/ESQUEMA.toml): qué carpetas y tipos acepta `cb g`. Solo stdlib; carga en ~1 ms."""
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

MES = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class FueraDeEsquema(ValueError):
    pass


@dataclass(frozen=True)
class Destino:
    """Lo que el esquema dice de una ruta. `tipo_fijo`: la carpeta decide el tipo y -t no puede contradecirlo."""
    tipo: str
    tipo_fijo: bool
    empresa: str | None = None
    proyecto: str | None = None
    legado: bool = False


def cargar(vault: Path) -> dict:
    with (vault / "ESQUEMA.toml").open("rb") as f:
        return tomllib.load(f)


def _mes(partes, i, ruta):
    if len(partes) <= i + 1 or not MES.match(partes[i]):
        raise FueraDeEsquema(f"«{ruta}»: la bitácora va en bitacora/<AAAA-MM>/<nombre>")


def clasificar(esq: dict, ruta: str) -> Destino:
    """Ruta relativa al vault, sin .md. Lanza FueraDeEsquema con el porqué y el arreglo."""
    partes = [p for p in ruta.strip("/").split("/") if p]
    if not partes or any(p in (".", "..") or p.startswith(".") for p in partes):
        raise FueraDeEsquema(f"«{ruta}»: ruta inválida")
    raiz = partes[0]
    if raiz == "empresas":
        return _empresa(esq, partes, ruta)
    if raiz == "transversal":
        return _transversal(esq, partes, ruta)
    if raiz in esq.get("raices", {}) and len(partes) >= 2:
        return Destino(esq["raices"][raiz], False)
    if raiz in esq.get("transicion", {}).get("legado", []):
        return Destino("doc", False, legado=True)
    raise FueraDeEsquema(
        f"«{ruta}»: carpeta «{raiz}» fuera del esquema. Usa empresas/<empresa>/proyectos/<proyecto>/<decisiones|runbooks|docs>/…, "
        f"empresas/<empresa>/bitacora/<AAAA-MM>/… o transversal/<{'|'.join(esq['transversal'])}>/… (ver vault/ESQUEMA.toml)")


def _empresa(esq, partes, ruta):
    empresas = esq["empresas"]
    if len(partes) < 2 or partes[1] not in empresas:
        raise FueraDeEsquema(f"«{ruta}»: empresa desconocida; válidas: {', '.join(empresas)}")
    emp, resto = partes[1], partes[2:]
    if resto == ["ficha"]:
        return Destino("ficha", True, emp)
    if not resto:
        raise FueraDeEsquema(f"«{ruta}»: falta el nombre de la nota")
    if resto[0] == "proyectos":
        proyectos = empresas[emp]["proyectos"]
        if len(resto) < 2 or resto[1] not in proyectos:
            raise FueraDeEsquema(f"«{ruta}»: proyecto desconocido en {emp}; válidos: {', '.join(proyectos)}")
        p, cola = resto[1], resto[2:]
        if cola in (["ficha"], ["estado"]):
            return Destino(cola[0], True, emp, p)
        subs = esq["subcarpetas_proyecto"]
        if len(cola) >= 2 and cola[0] in subs:
            return Destino(subs[cola[0]], True, emp, p)
        raise FueraDeEsquema(f"«{ruta}»: en un proyecto van ficha, estado o {'|'.join(subs)}/<nombre>")
    subs = esq["subcarpetas_empresa"]
    if resto[0] in subs and len(resto) >= 2:
        if resto[0] == "bitacora":
            _mes(resto, 1, ruta)
        return Destino(subs[resto[0]], True, emp)
    raise FueraDeEsquema(f"«{ruta}»: en una empresa van ficha, proyectos/…, {'|'.join(subs)}/…")


def _transversal(esq, partes, ruta):
    areas = esq["transversal"]
    if len(partes) < 3 or partes[1] not in areas:
        raise FueraDeEsquema(f"«{ruta}»: transversal/<{'|'.join(areas)}>/<nombre>")
    area, cola = partes[1], partes[2:]
    if area == "bitacora":
        _mes(partes, 2, ruta)
        return Destino("bitacora", True)
    if cola in (["ficha"], ["estado"]):
        return Destino(cola[0], True)
    if cola[0] == "runbooks" and len(cola) >= 2:
        return Destino("runbook", True)
    return Destino(areas[area], areas[area] in ("decision", "leccion"))


def resolver_tipo(esq: dict, destino: Destino, pedido: str | None) -> str:
    tipos = esq["tipos"]
    if pedido is None:
        return destino.tipo
    if pedido not in tipos:
        raise FueraDeEsquema(f"tipo «{pedido}» desconocido; válidos: {', '.join(tipos)}")
    if destino.tipo_fijo and pedido != destino.tipo:
        raise FueraDeEsquema(f"esa carpeta es de tipo «{destino.tipo}», no «{pedido}»")
    return pedido


def frontmatter(texto: str) -> dict:
    if not texto.startswith("---\n"):
        return {}
    fin = texto.find("\n---", 4)
    if fin < 0:
        return {}
    campos = {}
    for linea in texto[4:fin].splitlines():
        k, sep, v = linea.partition(":")
        if sep and not k.startswith(" "):
            campos[k.strip()] = v.strip()
    return campos


def revisar(esq: dict, notas: dict[str, str]) -> dict[str, list[str]]:
    """notas: ruta (sin .md) → texto. Devuelve problemas por clase; legado se cuenta aparte, no es error."""
    out = {"fuera": [], "legado": [], "tipo": [], "estado_largo": []}
    tipos = set(esq["tipos"])
    for ruta, texto in notas.items():
        try:
            d = clasificar(esq, ruta)
        except FueraDeEsquema:
            if "/" in ruta:
                out["fuera"].append(ruta)
            continue  # notas sueltas en la raíz (Home, README…) no se validan
        if d.legado:
            out["legado"].append(ruta)
            continue
        t = frontmatter(texto).get("tipo")
        if t and (t not in tipos or (d.tipo_fijo and t != d.tipo)):
            out["tipo"].append(f"{ruta} (tipo: {t})")
        if d.tipo == "estado" and texto.count("\n") > esq.get("estado_max_lineas", 40) + 10:
            out["estado_largo"].append(ruta)
    return out


def empresa_de_cwd(esq: dict, cwd: str) -> tuple[str, str] | None:
    """(empresa, proyecto) del [cwd] de ESQUEMA.toml; gana el prefijo más largo. None si el cwd no es de ninguna."""
    home = str(Path.home())
    mejor = None
    for prefijo, destino in esq.get("cwd", {}).items():
        p = prefijo.replace("~", home, 1).rstrip("/")
        if (cwd == p or cwd.startswith(p + "/")) and (mejor is None or len(p) > len(mejor[0])):
            mejor = (p, destino)
    if not mejor:
        return None
    emp, _, proy = mejor[1].partition("/")
    return emp, proy

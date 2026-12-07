"""cb doctor: salud del vault (enlaces rotos, duplicados, secretos); --esquema revisa ESQUEMA.toml."""
import re
import sys
from pathlib import Path

from cerebro.comun import VAULT, notas, plano, rel

ORDEN = 100
AYUDA = "cb doctor [--esquema]   enlaces rotos, duplicados, secretos; --esquema: notas fuera del esquema o con tipo inválido"


def doctor_esquema():
    from cerebro import esquema
    esq = esquema.cargar(VAULT)
    todas = {rel(p): p.read_text(errors="ignore") for p in notas(True)}
    r = esquema.revisar(esq, todas)
    total = len(todas)
    ok = total - sum(len(v) for v in r.values())
    print(f"esquema: notas {total} · en esquema {ok} · legado {len(r['legado'])} · fuera {len(r['fuera'])} · "
          f"tipo inválido {len(r['tipo'])} · estado largo {len(r['estado_largo'])}")
    raices = sorted({x.split("/")[0] for x in r["legado"]})
    if raices:
        print(f"  raíces legado ({len(raices)}; por migrar): {' '.join(raices[:20])}{' …' if len(raices) > 20 else ''}")
    for clase in ("fuera", "tipo", "estado_largo"):
        for x in r[clase][:15]:
            print(f"  {clase}: {x}")
    return 1 if r["fuera"] or r["tipo"] or r["estado_largo"] else 0


def main(args):
    if "--esquema" in args:
        sys.exit(doctor_esquema())
    from cerebro.exclusion import texto_con_secreto
    todas = list(notas(True))
    destinos = [p for p in VAULT.rglob("*") if ".git" not in p.parts and p.relative_to(VAULT).parts[0] != "vivo"]
    nombres = {plano(p.stem) for p in destinos} | {plano(str(p.relative_to(VAULT)).removesuffix(".md")) for p in destinos}
    rotos = []
    for p in todas:
        texto = re.sub(r"```.*?```|`[^`]*`", "", p.read_text(errors="ignore"), flags=re.S)
        for link in re.findall(r"\[\[([^\]|#]+)", texto):
            if plano(link.strip()) not in nombres and plano(Path(link.strip()).name) not in nombres:
                rotos.append(f"{rel(p)} → {link}")
    vistos, dup = {}, []
    for p in todas:
        k = plano(rel(p))
        if k in vistos:
            dup.append(f"{vistos[k]} = {rel(p)}")
        vistos[k] = rel(p)
    secretos = [rel(p) for p in todas if texto_con_secreto(p.read_text(errors="ignore"))]
    print(f"notas {len(todas)} · enlaces rotos {len(rotos)} · duplicados {len(dup)} · con secreto {len(secretos)}")
    for titulo, lista in (("rotos", rotos), ("duplicados", dup), ("secretos (solo ruta)", secretos)):
        for x in lista[:15]:
            print(f"  {titulo}: {x}")

"""cb g: guardar una nota nueva (o agregar al final con -a) y hacer commit solo de ella."""
import sys
from datetime import date, datetime

from cerebro.comun import bandera, cabecera, candado, commit, destino, leer_cuerpo, opcion, rel, validar

ORDEN = 80
AYUDA = """cb g RUTA "título" [-a] [-t TIPO] [-r RESUMEN] < cuerpo   guardar nota (vault/RUTA.md) y commit; -a agrega al final.
                        Ruta según vault/ESQUEMA.toml; …/bitacora/AAAA-MM/AAAA-MM-DD-tema va como sección al archivo del día."""


def a_bitacora(dia, titulo, agregar, resumen):
    """Sección `## HH:MM tema — Título` en el archivo del día. Sin -a, un tema que ya está en el día se rechaza."""
    from cerebro import bitacora
    ruta_dia, fecha, tema = dia
    p = destino(ruta_dia)
    d, tipo, _ = validar(ruta_dia, None)
    cuerpo = leer_cuerpo(titulo)
    seccion = bitacora.titulo_seccion(datetime.now().strftime("%H:%M"), tema, titulo)
    with candado(p):  # muchos agentes cierran a la vez sobre el mismo archivo del día
        if p.exists():
            texto = p.read_text()
            if bitacora.tiene_seccion(texto, tema) and not agregar:
                sys.exit(f"ya existe {rel(p)} § {tema}; usa -a para agregar otra sección")
            p.write_text(bitacora.sin_destilar(texto).rstrip("\n") + f"\n\n{seccion}\n\n{cuerpo}\n")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            cab = bitacora.cabecera_dia(cabecera(f"Bitácora {fecha}", d, tipo, resumen or f"bitácora del {fecha}", date.today().isoformat()))
            p.write_text(cab + f"# Bitácora {fecha}\n\n{seccion}\n\n{cuerpo}\n")
        commit(p)
    print(f"guardada {rel(p)} § {tema} (cb l {fecha}-{tema})")


def main(args):
    from cerebro import bitacora
    agregar = bandera(args, "-a")
    tipo_pedido = opcion(args, "-t", None)
    resumen = opcion(args, "-r", None)
    if len(args) < 2:
        sys.exit('uso: cb g CARPETA/nombre "título" [-a] [-t TIPO] [-r RESUMEN] < cuerpo')
    ruta, titulo = args[0].removesuffix(".md"), args[1]
    p = destino(ruta)
    rb = bitacora.de_runbook_fechado(ruta)  # un runbook fechado va a la bitácora aunque exista (los viejos se migran aparte)
    if (rb or not p.exists()) and (dia := bitacora.partir(rb or ruta)):
        return a_bitacora(dia, titulo, agregar, resumen)
    d, tipo, _ = validar(ruta, tipo_pedido)
    cuerpo = leer_cuerpo(titulo)
    hoy = date.today().isoformat()
    with candado(p):
        if p.exists():
            if agregar and tipo == "estado":
                sys.exit(f"rechazado: {rel(p)} es un estado (≤40 líneas); sobrescríbelo con cb e, o agrega a …/hoy o a la bitácora")
            if not agregar:
                sys.exit(f"ya existe {rel(p)}; usa -a para agregar al final" + (" (o cb e para un estado)" if tipo == "estado" else ""))
            with p.open("a") as f:
                f.write(f"\n\n## {hoy} — {titulo}\n\n{cuerpo}\n")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            primera = next((l.strip(" #-*") for l in cuerpo.splitlines() if l.strip(" #-*")), titulo)
            p.write_text(cabecera(titulo, d, tipo, resumen or primera, hoy) + f"# {titulo}\n\n{cuerpo}\n")
        commit(p)
    print(f"guardada {rel(p)}")

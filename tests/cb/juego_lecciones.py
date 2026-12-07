"""Juego de prueba del umbral de cb lec (tests/cb/test_lec.py). Ajusta UMBRAL en src/cerebro/lecciones.py con:
    python3 tests/cb/juego_lecciones.py
que imprime la paráfrasis más floja y la distinta más parecida; el umbral va entre ambas.
"""
import sys
from pathlib import Path

# Lecciones ya guardadas (regla, porqué), como las escribe un agente al cerrar su sesión.
BASE = [
    ("Espera la CI con espera-ci y FIN-SESIÓN, nunca con sleep ni --watch",
     "un sleep o --watch gasta tokens mientras la sesión no hace nada"),
    ("Haz commit por pathspec y reintenta ante index.lock",
     "otros agentes hacen cb g en el mismo repo y git add -A se lleva su trabajo"),
    ("Corre Playwright, Gradle y docker con heavy",
     "sin heavy se pisan los stacks y la máquina se queda sin memoria"),
    ("No imprimas valores de secretos en pantalla, solo nombres o conteos",
     "lo que sale en pantalla queda en el transcript y en los logs"),
    ("Da VERIFY solo cuando todos los jobs obligatorios del head terminaron",
     "un VERIFY con jobs pendientes aprobó PR que después quedaron rojos"),
    ("Mide en 390 px antes de dar por buena una pantalla móvil",
     "los guardias usan teléfonos angostos y el layout se rompe"),
    ("Lanza los agentes en paneles herdr, nunca como subagentes",
     "los subagentes no dejan pantalla que lea el orquestador y un hook los niega"),
    ("Reproduce el fallo en origin/main antes de arreglarlo",
     "varios arreglos atacaron un hueco que ya no existía"),
    ("Mantén cada PR en un propósito, menos de 25 archivos y 400 líneas",
     "los PR grandes se quedan semanas sin revisar"),
    ("Escribe reportes, notas y commits en español",
     "el dueño lee en español y las marcas de máquina quedan tal cual"),
    ("Usa cb q antes de grep para orientarte",
     "grep sobre el vault gasta más tokens y no filtra secretos"),
    ("Cierra con una nota cb g de no más de 20 líneas",
     "el orquestador lee la nota para saber qué cambió y qué falta"),
]

# (texto nuevo, índice en BASE de la lección a la que debe sumar)
JUEGO_PARAFRASIS = [
    ("No esperes la CI con sleep: usa espera-ci y termina con FIN-SESIÓN", 0),
    ("Esperar CI: espera-ci --sha y FIN-SESIÓN en vez de --watch", 0),
    ("Commitea con pathspec y reintenta si aparece index.lock", 1),
    ("Nunca git add -A: commit por pathspec, reintentando ante index.lock", 1),
    ("Playwright y Gradle siempre van con heavy", 2),
    ("Usa heavy para docker y Gradle", 2),
    ("Jamás muestres el valor de un secreto; nombra la clave o cuenta cuántas hay", 3),
    ("VERIFY solo con todos los jobs obligatorios terminados en ese head", 4),
    ("Prueba las pantallas móviles a 390 px", 5),
    ("Delegar es un panel herdr; no uses subagentes", 6),
    ("Antes de arreglar, demuestra el fallo sobre origin/main", 7),
    ("PR chicos: un solo propósito, ≤25 archivos y ≤400 líneas", 8),
    ("Los commits y reportes van en español", 9),
    ("Oriéntate con cb q en vez de grep", 10),
]

# Reglas que no dicen lo mismo que ninguna de BASE: deben crear una lección nueva.
JUEGO_DISTINTAS = [
    "Revisa la temperatura de la máquina antes de lanzar más runners",
    "No reactives los runners de las máquinas retiradas",
    "Usa Opus para revisar pagos y producción",
    "Borra los emuladores Android al terminar la prueba en la máquina de emuladores",
    "Pide el RUT con dígito verificador en el registro de guardias",
    "Lee ordenes-vigentes antes de decidir una prioridad",
    "No toques el escritorio del banco de pruebas",
    "Guarda los mutantes en un mktemp del scratchpad",
    "Los timers en vivo se prueban primero en dry",
    "El estado de un proyecto se reescribe con cb e, no se agrega",
    "Comprueba que el APK firmado instala en el emulador de referencia",
    "Revisa los recibos de pago contra la base de datos del servidor",
    # Casi iguales: mismo tema que una de BASE, otra regla.
    "No abras PR nuevos salvo fix/* y train/*",
    "Los secretos viven en su propia carpeta, fuera del vault",
    "Pasa cada brief por brief-lint antes de lanzarlo",
    "Cierra solo tus pestañas de herdr",
    "Corre las pruebas Android de a una, en las máquinas con emulador",
    "La CI no corre en el computador de la casa: usa los de la oficina",
    "Escribe la nota con cb g en la carpeta del proyecto, no en la raíz",
    "Rompe 2 o 3 condiciones al verificar SOS y aislamiento",
]


def puntajes():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from cerebro.lecciones import similitudes
    docs = [r for r, _ in BASE]
    para = []
    for texto, i in JUEGO_PARAFRASIS:
        s = similitudes(texto, docs)
        para.append((s[i], max(range(len(s)), key=s.__getitem__) == i, texto))
    dist = [(max(similitudes(t, docs)), t) for t in JUEGO_DISTINTAS]
    return para, dist


if __name__ == "__main__":
    para, dist = puntajes()
    for s, ok, t in sorted(para):
        print(f"para {s:.3f} {'ok ' if ok else 'MAL'} {t}")
    for s, t in sorted(dist):
        print(f"dist {s:.3f} {t}")
    print(f"paráfrasis más floja {min(p[0] for p in para):.3f} · distinta más parecida {max(d[0] for d in dist):.3f}")

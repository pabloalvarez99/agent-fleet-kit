"""cb r: notas del vault cambiadas hace poco (por mtime)."""
import time

from cerebro.comun import notas, rel

ORDEN = 70
AYUDA = "cb r [N]                notas cambiadas hace poco"


def main(args):
    n = int(args[0]) if args else 10
    ps = sorted(notas(), key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    for p in ps:
        print(f"{time.strftime('%m-%d %H:%M', time.localtime(p.stat().st_mtime))} {rel(p)}")

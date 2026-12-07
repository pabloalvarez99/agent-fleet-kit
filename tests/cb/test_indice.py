"""Índice del vault: troceo por título y ventana, incremental por mtime y aislamiento por empresa. La CLI se prueba en test_cli.py."""
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cerebro import indice  # noqa: E402


def nota(vault, ruta, cuerpo):
    p = vault / (ruta + ".md")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(cuerpo)
    return p


class Trocear(unittest.TestCase):
    def test_salta_frontmatter_y_numera_lineas_reales(self):
        texto = "---\ntítulo: x\n---\n# Tema\n\nuno\n## Sección\ndos\n```\n# no es título\n```\n"
        trozos = indice.trocear(texto)
        lineas = texto.splitlines()
        for l0, l1, titulo, cuerpo in trozos:
            self.assertEqual(cuerpo.splitlines(), lineas[l0 - 1:l1])
        self.assertEqual([t[2] for t in trozos], ["Tema", "Tema · Sección"])
        self.assertIn("# no es título", trozos[-1][3])

    def test_ventanas_de_doce(self):
        texto = "# T\n" + "\n".join(f"l{i}" for i in range(30))
        self.assertTrue(all(l1 - l0 + 1 <= indice.VENTANA for l0, l1, _, _ in indice.trocear(texto)))


class Incremental(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cb-indice-"))
        self.vault = self.tmp / "vault"
        nota(self.vault, "transversal/decisiones/a", "# A\nalfa beta\n")
        nota(self.vault, "empresas/acme/proyectos/app/decisiones/b", "# B\nbeta gamma\n")
        self.con = indice.abrir(self.tmp / "i.sqlite")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def rutas(self, *terms):
        return [f[2] for f in indice.contar_notas(self.con, list(terms), False, 10)[0]]

    def test_alta_cambio_baja_y_nada_si_no_cambia(self):
        self.assertEqual(indice.actualizar(self.con, self.vault, repos=[]), 2)
        self.assertEqual(indice.actualizar(self.con, self.vault, repos=[]), 0)
        p = nota(self.vault, "transversal/decisiones/c", "# C\ndelta\n")
        self.assertEqual(indice.actualizar(self.con, self.vault, repos=[]), 1)
        self.assertEqual(self.rutas("delta"), ["transversal/decisiones/c"])
        p.write_text("# C\nepsilon, ya sin la otra palabra\n")
        os.utime(p, (time.time() + 5, time.time() + 5))
        indice.actualizar(self.con, self.vault, repos=[])
        self.assertEqual(self.rutas("delta"), [])
        self.assertEqual([f.ruta for f in indice.preguntar(self.con, "epsilon")], ["transversal/decisiones/c"])
        p.unlink()
        indice.actualizar(self.con, self.vault, repos=[])
        self.assertEqual(self.rutas("epsilon"), [])
        self.assertEqual(indice.preguntar(self.con, "epsilon"), [])
        self.assertEqual(self.con.execute("SELECT count(*) FROM trozos_fts WHERE trozos_fts MATCH 'epsilon'").fetchone()[0], 0)

    def test_aislamiento_por_empresa(self):
        nota(self.vault, "empresas/globex/proyectos/mercado/estado", "# Estado\nbeta en mercado\n")
        indice.actualizar(self.con, self.vault, repos=[])
        sc = {f.ruta for f in indice.preguntar(self.con, "beta", empresas={"globex", "transversal"})}
        self.assertEqual(sc, {"transversal/decisiones/a", "empresas/globex/proyectos/mercado/estado"})
        todas = {f.ruta for f in indice.preguntar(self.con, "beta")}
        self.assertIn("empresas/acme/proyectos/app/decisiones/b", todas)


if __name__ == "__main__":
    unittest.main()

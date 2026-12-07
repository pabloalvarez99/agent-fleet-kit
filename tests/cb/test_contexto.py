"""cb ctx: aislamiento por empresa. El tope de tokens, el hook y los tiempos se prueban en test_cli.py."""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CB = ROOT / "bin" / "cb"


def ctx(cwd, *args, env=None):
    return subprocess.run([str(CB), "ctx", *args], cwd=cwd, capture_output=True, text=True, env=env)


class Aislamiento(unittest.TestCase):
    """Rompe el aislamiento de 3 formas en un vault de prueba: ninguna ruta de la otra empresa debe salir."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        raiz = self.tmp / "cerebro"
        self.vault = raiz / "vault"
        self.app, self.merc = self.tmp / "repo-app", self.tmp / "repo-mercado"
        for d in (self.app, self.merc):
            d.mkdir()
        esq = (ROOT / "conf" / "vault.example" / "ESQUEMA.toml").read_text()
        esq = re.sub(r"\[cwd\]\n(?:.+\n)+", f'[cwd]\n"{self.app}" = "acme/app"\n"{self.merc}" = "globex/mercado"\n', esq)
        def nota(ruta, texto):
            p = self.vault / ruta
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texto)
        nota("ESQUEMA.toml", esq)
        # 1. Ficha propia que enlaza a la otra empresa.
        nota("empresas/acme/proyectos/app/ficha.md",
             "---\ntipo: ficha\n---\n# App\nLínea propia.\n- ver [[empresas/globex/proyectos/mercado/ficha]]\n"
             f"- repo vecino {self.merc}/README.md\n")
        nota("empresas/acme/proyectos/app/estado.md", "# Estado\n- todo bien\n- copiar de empresas/globex/x\n")
        nota("empresas/acme/proyectos/app/runbooks/prod.md", "# Prod\n")
        # 2. Decisión transversal cuyo título y resumen nombran a la otra empresa.
        nota("transversal/decisiones/2026-11-13-cruce.md",
             "---\ntítulo: mover empresas/globex/proyectos/mercado\n---\n# x\nresumen con empresas/globex dentro\n")
        nota("transversal/decisiones/2026-11-12-limpia.md", "# Limpia\nsin nada ajeno\n")
        # 3. Notas de la otra empresa (no deben aparecer nunca sin --todas).
        nota("empresas/globex/proyectos/mercado/ficha.md", "# Mercado\nsecreto comercial de mercado\n")
        nota("empresas/globex/proyectos/mercado/decisiones/2026-11-14-precio.md", "# Precio mercado\nnúmero\n")
        self.env = {**os.environ, "CEREBRO_RAIZ": str(raiz)}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_sin_rutas_ajenas(self):
        r = ctx(self.app, "--auto", env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Línea propia.", r.stdout)
        self.assertIn("todo bien", r.stdout)
        self.assertIn("Limpia", r.stdout)
        self.assertIn("runbooks/prod.md", r.stdout)
        for ajeno in ("empresas/globex", str(self.merc), "secreto comercial", "Precio mercado"):
            self.assertNotIn(ajeno, r.stdout)

    def test_destino_ajeno_rechazado_y_todas_lo_abre(self):
        self.assertNotEqual(ctx(self.app, "mercado", env=self.env).returncode, 0)
        r = ctx(self.app, "mercado", "--todas", env=self.env)
        self.assertIn("secreto comercial", r.stdout)

    def test_otro_lado_tampoco_ve_acme(self):
        r = ctx(self.merc, "--auto", env=self.env)
        self.assertIn("Precio mercado", r.stdout)
        for ajeno in ("empresas/acme", "Línea propia", "todo bien", str(self.app)):
            self.assertNotIn(ajeno, r.stdout)


if __name__ == "__main__":
    unittest.main()

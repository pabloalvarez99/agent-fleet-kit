"""cb lec, lecciones en cb ctx y bitácora diaria de cb g / cb l (2026-11-16)."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_contrato import CB, vault_minimo  # noqa: E402
import juego_lecciones as juego  # noqa: E402
from cerebro import lecciones  # noqa: E402


class Umbral(unittest.TestCase):
    """El juego de prueba: cada paráfrasis suma a su lección (y es la más parecida); cada distinta crea una nueva."""

    def test_parafrasis_suman_a_la_misma(self):
        para, _ = juego.puntajes()
        self.assertGreaterEqual(len(para), 10)
        for s, top1, texto in para:
            with self.subTest(texto):
                self.assertTrue(top1, "otra lección le gana a la correcta")
                self.assertGreaterEqual(s, lecciones.UMBRAL)

    def test_distintas_crean_nueva(self):
        _, dist = juego.puntajes()
        self.assertGreaterEqual(len(dist), 10)
        for s, texto in dist:
            with self.subTest(texto):
                self.assertLess(s, lecciones.UMBRAL)


class ConVault(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cb-lec-"))
        self.env = vault_minimo(self.tmp)
        self.vault = self.tmp / "vault"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def cb(self, *args, entrada=None, cwd=None):
        r = subprocess.run([sys.executable, str(CB), *args], cwd=cwd or self.tmp, env=self.env, capture_output=True, text=True,
                           input=entrada)
        return r

    def ok(self, *args, **kw):
        r = self.cb(*args, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def git_limpio(self):
        return subprocess.run(["git", "-C", str(self.tmp), "status", "--porcelain"], capture_output=True, text=True).stdout


class Lec(ConVault):
    def test_crea_y_suma(self):
        out = self.ok("lec", "Espera la CI con espera-ci y FIN-SESIÓN, nunca con sleep", "--porque", "gasta tokens",
                      "--evidencia", "2026-11-10: PR 3100")
        self.assertRegex(out, r"^creada transversal/lecciones/[a-z0-9-]+\n$")
        ruta = out.split()[1]
        out = self.ok("lec", "No esperes la CI con sleep: usa espera-ci", "--evidencia", "sesión arregla-3135")
        self.assertEqual(out, f"sumada {ruta} (veces 2)\n")
        texto = (self.vault / (ruta + ".md")).read_text()
        self.assertIn("veces: 2\n", texto)
        self.assertIn("Por qué: gasta tokens", texto)
        self.assertIn("- 2026-11-10: PR 3100\n", texto)
        self.assertRegex(texto, r"\n- \d{4}-\d{2}-\d{2}: sesión arregla-3135\n$")
        self.assertEqual(self.git_limpio(), "", "cb lec deja su archivo commiteado")

    def test_distinta_crea_otra_y_nueva_fuerza(self):
        self.ok("lec", "Corre Playwright y Gradle con heavy")
        self.assertTrue(self.ok("lec", "No toques el escritorio del banco de pruebas").startswith("creada "))
        self.assertTrue(self.ok("lec", "Corre Playwright y Gradle con heavy", "--nueva").startswith("creada "))
        self.assertEqual(len(list((self.vault / "transversal" / "lecciones").glob("*.md"))), 3)

    def test_dry_no_escribe(self):
        self.ok("lec", "Corre Playwright y Gradle con heavy")
        antes = sorted(p.read_text() for p in self.vault.rglob("lecciones/*.md"))
        self.assertTrue(self.ok("lec", "Usa heavy para Gradle", "--dry").startswith("sumaría "))
        self.assertTrue(self.ok("lec", "Algo totalmente distinto sobre RUT", "--dry").startswith("crearía "))
        self.assertEqual(antes, sorted(p.read_text() for p in self.vault.rglob("lecciones/*.md")))

    def test_alcance_por_proyecto_no_mezcla(self):
        self.ok("lec", "Mide en 390 px las pantallas móviles", "-p", "app")
        out = self.ok("lec", "Mide en 390 px las pantallas móviles", "-p", "transversal")
        self.assertTrue(out.startswith("creada transversal/"), "busca parecidas solo en su alcance")
        self.assertTrue((self.vault / "empresas/acme/proyectos/app/lecciones").is_dir())
        out = self.ok("lec", "Mide las pantallas móviles a 390 px", "-p", "acme/app")
        self.assertTrue(out.startswith("sumada empresas/acme/proyectos/app/lecciones/"), out)
        self.assertNotEqual(self.cb("lec", "x", "-p", "nada").returncode, 0)

    def test_listar_ordena_por_veces_y_aisla_empresas(self):
        self.ok("lec", "Corre Playwright y Gradle con heavy")
        for _ in range(2):
            self.ok("lec", "Espera la CI con espera-ci, nunca con sleep")
        self.ok("lec", "Publica el mercado solo con mercado-cd", "-p", "mercado")
        lineas = self.ok("lec").splitlines()
        self.assertEqual(len(lineas), 2, "sin cwd de proyecto: solo transversal")
        self.assertTrue(lineas[0].startswith("2× transversal · "))
        todas = json.loads(self.ok("lec", "--todas", "--json"))
        self.assertEqual(len(todas), 3, "sin empresa en el cwd, --todas ve todo")
        self.assertEqual([l["veces"] for l in json.loads(self.ok("lec", "--todas", "--veces", "2", "--json"))], [2])
        hits = self.ok("lec", "-s", "sleep ci").splitlines()
        self.assertIn("espera-ci", hits[0])

    def test_rechaza_secretos(self):
        r = self.cb("lec", "Usa la clave ghp_" + "a" * 36)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((self.vault / "transversal" / "lecciones").exists())

    def test_esquema_acepta_lecciones(self):
        self.ok("lec", "Corre Playwright y Gradle con heavy", "-p", "app")
        r = subprocess.run([sys.executable, str(CB), "doctor", "--esquema"], cwd=self.tmp, env=self.env, capture_output=True, text=True)
        self.assertNotIn("lecciones", r.stdout + r.stderr)

    def test_ctx_muestra_5_mas_repetidas(self):
        for i, regla in enumerate(["Corre Playwright y Gradle con heavy", "Espera la CI con espera-ci, nunca con sleep",
                                   "Haz commit por pathspec y reintenta ante index.lock", "Mide en 390 px las pantallas móviles",
                                   "Lanza agentes en paneles herdr, nunca subagentes", "No toques el escritorio del banco de pruebas"]):
            for _ in range(i + 1):
                self.ok("lec", regla, "-p", "app" if i % 2 else "transversal")
        self.ok("lec", "Publica el mercado solo con mercado-cd", "-p", "mercado")
        paq = json.loads(self.ok("ctx", "acme/app", "--json"))
        sec = next(s for s in paq["secciones"] if s["nombre"].startswith("Lecciones"))
        self.assertEqual(len(sec["lineas"]), 5)
        self.assertTrue(sec["lineas"][0].startswith("- 6× No toques"))
        self.assertFalse(any("mercado" in l for l in sec["lineas"]))
        self.assertLessEqual(len("\n".join(sec["lineas"])) / 3, 300)


class Bitacora(ConVault):
    RUTA = "empresas/acme/bitacora/2026-11/2026-11-16-"

    def test_secciones_en_archivo_del_dia(self):
        self.ok("g", self.RUTA + "uno", "Primera", entrada="cuerpo uno")
        self.ok("g", self.RUTA + "dos", "Segunda", entrada="cuerpo dos")
        dia = self.vault / "empresas/acme/bitacora/2026-11/2026-11-16.md"
        texto = dia.read_text()
        self.assertEqual(list(dia.parent.iterdir()), [dia], "un solo archivo por día")
        self.assertIn("destilada: false\n", texto)
        self.assertRegex(texto, r"\n## \d{2}:\d{2} uno — Primera\n\ncuerpo uno\n")
        self.assertRegex(texto, r"\n## \d{2}:\d{2} dos — Segunda\n\ncuerpo dos\n$")
        self.assertEqual(self.git_limpio(), "")

    def test_cb_l_lleva_a_la_seccion(self):
        self.ok("g", self.RUTA + "uno", "Primera", entrada="cuerpo uno")
        self.ok("g", self.RUTA + "dos", "Segunda", entrada="cuerpo dos")
        for nombre in ("2026-11-16-uno", self.RUTA + "uno"):
            out = self.ok("l", nombre)
            self.assertIn("uno — Primera", out)
            self.assertIn("cuerpo uno", out)
            self.assertNotIn("cuerpo dos", out)

    def test_tema_repetido_pide_a_y_reabre_destilada(self):
        self.ok("g", self.RUTA + "uno", "Primera", entrada="x")
        self.assertNotEqual(self.cb("g", self.RUTA + "uno", "Otra vez", entrada="y").returncode, 0)
        dia = self.vault / "empresas/acme/bitacora/2026-11/2026-11-16.md"
        dia.write_text(dia.read_text().replace("destilada: false", "destilada: true"))
        self.ok("g", self.RUTA + "uno", "Otra vez", "-a", entrada="y")
        self.assertIn("destilada: false", dia.read_text())

    def test_nota_vieja_se_respeta(self):
        vieja = self.vault / (self.RUTA + "vieja.md")
        vieja.parent.mkdir(parents=True)
        vieja.write_text("---\ntipo: bitacora\n---\n# Vieja\n\nantes\n")
        self.ok("g", self.RUTA + "vieja", "Más", "-a", entrada="después")
        self.assertIn("después", vieja.read_text())
        self.assertFalse((vieja.parent / "2026-11-16.md").exists())
        self.assertIn("antes", self.ok("l", "2026-11-16-vieja"))

    def test_mes_y_dia_deben_calzar(self):
        r = self.cb("g", "transversal/bitacora/2026-10/2026-11-16-x", "T", entrada="z")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.vault / "transversal/bitacora/2026-10/2026-11-16-x.md").exists(), "mes distinto: nota suelta, como antes")


if __name__ == "__main__":
    unittest.main()

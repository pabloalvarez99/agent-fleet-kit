"""Esquema del vault: cb g rechaza carpeta/tipo inventados, acepta los 9 tipos, cb e y doctor --esquema."""
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from cerebro import esquema  # noqa: E402

CB = ROOT / "bin" / "cb"
ESQ = esquema.cargar(ROOT / "conf" / "vault.example")

# Una ruta válida por cada uno de los 9 tipos.
POR_TIPO = {
    "ficha": "empresas/acme/proyectos/app/ficha",
    "estado": "empresas/globex/proyectos/mercado/estado",
    "decision": "empresas/acme/proyectos/app/decisiones/2026-11-13-x",
    "runbook": "transversal/infra/runbooks/reinicio",
    "doc": "empresas/globex/proyectos/mercado/docs/arquitectura",
    "bitacora": "empresas/acme/bitacora/2026-11/verify-123",
    "persona": "empresas/acme/personas/ana",
    "cliente": "empresas/globex/clientes/initech",
    "leccion": "empresas/acme/proyectos/app/lecciones/corre-heavy",
}

INVENTADAS = [
    "99-cosas/nota",                                   # raíz nueva
    "empresas/otra/ficha",                             # empresa inventada
    "empresas/acme/proyectos/mercado/estado",     # proyecto de la otra empresa
    "empresas/acme/proyectos/app/varios/x",       # subcarpeta inventada
    "empresas/acme/bitacora/noviembre/x",         # mes mal escrito
    "transversal/bitacora/x",                          # bitácora sin mes
    "transversal/cosas/x",                             # área inventada
    "empresas/acme/proyectos/app/decisiones",     # carpeta sin nombre de nota
]


class Clasificar(unittest.TestCase):
    def test_acepta_los_9_tipos(self):
        self.assertEqual(set(POR_TIPO), set(ESQ["tipos"]))
        for tipo, ruta in POR_TIPO.items():
            self.assertEqual(esquema.clasificar(ESQ, ruta).tipo, tipo, ruta)

    def test_rechaza_carpetas_inventadas(self):
        for ruta in INVENTADAS:
            with self.assertRaises(esquema.FueraDeEsquema, msg=ruta):
                esquema.clasificar(ESQ, ruta)

    def test_tipo_inventado_o_contradictorio(self):
        d = esquema.clasificar(ESQ, "transversal/infra/notas-red")
        self.assertEqual(esquema.resolver_tipo(ESQ, d, "runbook"), "runbook")
        with self.assertRaises(esquema.FueraDeEsquema):
            esquema.resolver_tipo(ESQ, d, "memo")
        fijo = esquema.clasificar(ESQ, POR_TIPO["decision"])
        with self.assertRaises(esquema.FueraDeEsquema):
            esquema.resolver_tipo(ESQ, fijo, "doc")


class CliG(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "vault").mkdir()
        shutil.copy(ROOT / "conf" / "vault.example" / "ESQUEMA.toml", self.raiz / "vault")
        subprocess.run(["git", "init", "-q", str(self.raiz)], check=True)
        for k, v in (("user.email", "t@t"), ("user.name", "t")):
            subprocess.run(["git", "-C", str(self.raiz), "config", k, v], check=True)
        self.env = {**os.environ, "CEREBRO_RAIZ": str(self.raiz)}

    def tearDown(self):
        self.tmp.cleanup()

    def cb(self, *args, cuerpo="cuerpo de prueba"):
        return subprocess.run([sys.executable, str(CB), *args], input=cuerpo, text=True, capture_output=True, env=self.env)

    def nota(self, ruta):
        return (self.raiz / "vault" / (ruta + ".md")).read_text()

    def test_g_rechaza_inventadas_sin_escribir(self):
        for ruta in INVENTADAS:
            r = self.cb("g", ruta, "T")
            self.assertNotEqual(r.returncode, 0, ruta)
            self.assertIn("rechazado", r.stderr, ruta)
        self.assertEqual([p.name for p in (self.raiz / "vault").rglob("*.md")], [])

    def test_g_rechaza_tipo_inventado(self):
        r = self.cb("g", "transversal/infra/x", "T", "-t", "memo")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("tipo «memo» desconocido", r.stderr)

    def test_g_acepta_9_tipos_con_frontmatter(self):
        for tipo, ruta in POR_TIPO.items():
            r = self.cb("g", ruta, f"Nota {tipo}")
            self.assertEqual(r.returncode, 0, r.stderr)
            fm = esquema.frontmatter(self.nota(ruta))
            self.assertEqual(fm["tipo"], tipo)
            self.assertEqual(fm["vigente"], "sí")
            self.assertEqual(fm["resumen"], "cuerpo de prueba")
        fm = esquema.frontmatter(self.nota(POR_TIPO["decision"]))
        self.assertEqual((fm["empresa"], fm["proyecto"]), ("acme", "app"))
        log = subprocess.run(["git", "-C", str(self.raiz), "log", "--oneline"], capture_output=True, text=True).stdout
        self.assertEqual(len(log.splitlines()), len(POR_TIPO))

    def test_g_no_agrega_a_un_estado(self):
        ruta = POR_TIPO["estado"]
        self.assertEqual(self.cb("e", ruta, cuerpo="v1").returncode, 0)
        r = self.cb("g", ruta, "x", "-a")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cb e", r.stderr)

    def test_g_agrega_y_no_pisa(self):
        ruta = POR_TIPO["doc"]
        self.assertEqual(self.cb("g", ruta, "A").returncode, 0)
        self.assertNotEqual(self.cb("g", ruta, "B").returncode, 0)
        self.assertEqual(self.cb("g", ruta, "B", "-a", cuerpo="segunda").returncode, 0)
        self.assertIn("segunda", self.nota(ruta))

    def test_g_sigue_rechazando_secretos(self):
        r = self.cb("g", POR_TIPO["doc"], "T", cuerpo="clave sk-ant-api03-" + "a" * 90)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("secreto", r.stderr)

    def test_e_sobrescribe_y_tope_40(self):
        ruta = POR_TIPO["estado"]
        self.assertEqual(self.cb("e", ruta, cuerpo="v1").returncode, 0)
        self.assertEqual(self.cb("e", ruta, cuerpo="v2\nlínea").returncode, 0)
        texto = self.nota(ruta)
        self.assertIn("v2", texto)
        self.assertNotIn("v1", texto)
        self.assertEqual(esquema.frontmatter(texto)["tipo"], "estado")
        largo = self.cb("e", ruta, cuerpo="\n".join(f"l{i}" for i in range(41)))
        self.assertIn("41 líneas", largo.stderr)
        self.assertNotEqual(self.cb("e", POR_TIPO["decision"], cuerpo="x").returncode, 0)

    def test_doctor_esquema(self):
        self.cb("g", POR_TIPO["decision"], "ok")
        malo = self.raiz / "vault" / "inventada" / "x.md"
        malo.parent.mkdir()
        malo.write_text("---\ntipo: doc\n---\n")
        tipo_malo = self.raiz / "vault" / "transversal" / "decisiones" / "y.md"
        tipo_malo.parent.mkdir(parents=True)
        tipo_malo.write_text("---\ntipo: runbook\n---\n")
        r = self.cb("doctor", "--esquema")
        self.assertEqual(r.returncode, 1)
        self.assertIn("fuera: inventada/x", r.stdout)
        self.assertIn("tipo: transversal/decisiones/y (tipo: runbook)", r.stdout)

    @unittest.skipUnless(os.environ.get("CB_TIEMPOS"), "los tiempos se miden con la máquina tranquila: CB_TIEMPOS=1")
    def test_g_bajo_100_ms(self):
        t = []
        for i in range(5):
            t0 = time.perf_counter()
            self.assertEqual(self.cb("g", f"transversal/cerebro/rapida-{i}", "T").returncode, 0)
            t.append(time.perf_counter() - t0)
        self.assertLess(sorted(t)[2], 0.100, t)  # mediana, con git add + commit incluidos


if __name__ == "__main__":
    unittest.main()

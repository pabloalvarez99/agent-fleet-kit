"""Contrato de los subcomandos de cb: un archivo por subcomando en src/cerebro/cmd/.

Todo módulo: AYUDA de 1-2 líneas ≤150 caracteres que empieza con «cb <nombre>», main(args), `cb X --help` sale 0;
si declara JSON (argumentos de ejemplo), `cb X *JSON --json` imprime JSON válido. Además: cb solo importa el
módulo que usa y `cb g` commitea solo su nota. Los tiempos se miden en test_cli.py.
"""
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CB = ROOT / "bin" / "cb"
CMD = ROOT / "src" / "cerebro" / "cmd"
sys.path.insert(0, str(ROOT / "src"))
NOMBRES = sorted(p.stem for p in CMD.glob("*.py") if not p.stem.startswith("_"))


def vault_minimo(raiz):
    """Vault de prueba: el ESQUEMA.toml de ejemplo, db/ fuera de git y una ficha transversal, en un repo git propio."""
    (raiz / "vault" / "transversal" / "cerebro").mkdir(parents=True)
    shutil.copy(ROOT / "conf" / "vault.example" / "ESQUEMA.toml", raiz / "vault" / "ESQUEMA.toml")
    (raiz / ".gitignore").write_text("db/\n")
    (raiz / "vault" / "Home.md").write_text("# Home\n")
    (raiz / "vault" / "transversal" / "cerebro" / "ficha.md").write_text("# Cerebro\n\nmemoria de la flota para agentes\n")
    for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(raiz), *c], check=True)
    return {**os.environ, "CEREBRO_RAIZ": str(raiz), "CEREBRO_INDICE": str(raiz / "indice.sqlite")}


class Contrato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cb-contrato-"))
        cls.env = vault_minimo(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def cb(self, *args, **kw):
        return subprocess.run([sys.executable, str(CB), *args], cwd=self.tmp, env=self.env, capture_output=True, text=True, **kw)

    def test_hay_subcomandos(self):
        self.assertGreaterEqual(len(NOMBRES), 13)

    def test_cada_modulo_cumple(self):
        for nombre in NOMBRES:
            with self.subTest(nombre):
                m = importlib.import_module(f"cerebro.cmd.{nombre}")
                self.assertTrue(callable(m.main))
                base = getattr(m, "ALIAS_DE", nombre)
                if base != nombre:
                    self.assertIn(base, NOMBRES, "ALIAS_DE apunta a un módulo que no existe")
                lineas = m.AYUDA.splitlines()
                self.assertTrue(1 <= len(lineas) <= 2, "AYUDA: 1 línea (2 si de verdad no cabe)")
                self.assertTrue(lineas[0].startswith(f"cb {base} ") or lineas[0] == f"cb {base}", lineas[0])
                for l in lineas:
                    self.assertLessEqual(len(l), 150, l)
                r = self.cb(nombre, "--help")
                self.assertEqual((r.returncode, r.stdout.strip()), (0, m.AYUDA.strip()), r.stderr)

    def test_json_declarado_es_json(self):
        for nombre in NOMBRES:
            m = importlib.import_module(f"cerebro.cmd.{nombre}")
            if getattr(m, "JSON", None) is None or hasattr(m, "ALIAS_DE"):
                continue
            with self.subTest(nombre):
                r = self.cb(nombre, *m.JSON, "--json")
                self.assertEqual(r.returncode, 0, r.stderr)
                json.loads(r.stdout)

    def test_ayuda_general_se_arma_sola(self):
        r = self.cb("--help")
        self.assertEqual(r.returncode, 0)
        for nombre in NOMBRES:
            m = importlib.import_module(f"cerebro.cmd.{nombre}")
            self.assertEqual(r.stdout.count(m.AYUDA), 1, nombre)  # los alias comparten la línea de su base

    def test_desconocido_sale_1_con_la_ayuda(self):
        r = self.cb("no-existe")
        self.assertEqual(r.returncode, 1)
        self.assertIn("cb b TEMA", r.stderr)

    def test_solo_importa_el_modulo_que_usa(self):
        codigo = ("import runpy, sys, atexit\n"
                  "atexit.register(lambda: print(sorted(m for m in sys.modules if m.startswith('cerebro.cmd.')), file=sys.stderr))\n"
                  f"sys.argv = ['cb', 'r', '0']\nrunpy.run_path({str(CB)!r}, run_name='__main__')\n")
        r = subprocess.run([sys.executable, "-c", codigo], cwd=self.tmp, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.stderr.strip().splitlines()[-1], "['cerebro.cmd.r']", r.stderr)


class CommitPorRuta(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cb-commit-"))
        self.env = vault_minimo(self.tmp)
        ajeno = self.tmp / "ajeno.txt"
        ajeno.write_text("staging de otro agente\n")
        subprocess.run(["git", "-C", str(self.tmp), "add", "ajeno.txt"], check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.tmp), *args], capture_output=True, text=True, check=True).stdout

    def guardar(self, ruta):
        return subprocess.run([sys.executable, str(CB), "g", ruta, "Prueba"], input="cuerpo\n", cwd=self.tmp, env=self.env,
                              capture_output=True, text=True)

    def test_no_se_lleva_el_staging_ajeno(self):
        r = self.guardar("transversal/cerebro/2026-11-16-prueba")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD").split(),
                         ["vault/transversal/cerebro/2026-11-16-prueba.md"])
        self.assertEqual(self.git("diff", "--cached", "--name-only").split(), ["ajeno.txt"])

    def test_reintenta_con_index_lock(self):
        lock = self.tmp / ".git" / "index.lock"
        lock.write_text("")
        threading.Timer(0.4, lock.unlink).start()
        r = self.guardar("transversal/cerebro/2026-11-16-con-lock")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("2026-11-16-con-lock.md", self.git("show", "--name-only", "--format=", "HEAD"))
        self.assertEqual(self.git("diff", "--cached", "--name-only").split(), ["ajeno.txt"])


if __name__ == "__main__":
    unittest.main()

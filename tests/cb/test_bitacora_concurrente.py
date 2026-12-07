"""La bitácora del día es un solo archivo con muchos escritores: dos `cb g` a la vez no pueden perder secciones."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_contrato import CB, vault_minimo  # noqa: E402

N = 20
RUTA = "empresas/acme/bitacora/2026-11/2026-11-16-"


class BitacoraConcurrente(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cb-bitacora-"))
        self.env = vault_minimo(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def g(self, i):
        return subprocess.run([sys.executable, str(CB), "g", f"{RUTA}tema{i}", f"Sesión {i}"], cwd=self.tmp,
                              env=self.env, input=f"cuerpo {i}\n", capture_output=True, text=True)

    def test_n_escritores_a_la_vez_no_pierden_secciones(self):
        with ThreadPoolExecutor(N) as ex:
            rs = list(ex.map(self.g, range(N)))
        self.assertEqual([r.returncode for r in rs], [0] * N, [r.stderr for r in rs if r.returncode])
        texto = (self.tmp / "vault" / "empresas/acme/bitacora/2026-11/2026-11-16.md").read_text()
        faltan = [i for i in range(N) if f"cuerpo {i}\n" not in texto]
        self.assertEqual(faltan, [], f"secciones perdidas: {faltan}")
        self.assertEqual(texto.count("# Bitácora 2026-11-16\n"), 1)
        sucio = subprocess.run(["git", "-C", str(self.tmp), "status", "--porcelain", "vault"], capture_output=True, text=True).stdout
        self.assertEqual(sucio, "", "todo lo escrito quedó en git")

    def lec(self, i):
        return subprocess.run([sys.executable, str(CB), "lec", "Verifica el head antes de fusionar", "-p", "transversal",
                               "--evidencia", f"evidencia {i}"], cwd=self.tmp, env=self.env, capture_output=True, text=True)

    def test_n_cb_lec_a_la_vez_dan_una_leccion_con_todas_las_veces(self):
        with ThreadPoolExecutor(N) as ex:
            rs = list(ex.map(self.lec, range(N)))
        self.assertEqual([r.returncode for r in rs], [0] * N, [r.stderr for r in rs if r.returncode])
        ls = list((self.tmp / "vault" / "transversal" / "lecciones").glob("*.md"))
        self.assertEqual(len(ls), 1, [p.name for p in ls])
        texto = ls[0].read_text()
        self.assertIn(f"veces: {N}\n", texto)
        faltan = [i for i in range(N) if not re.search(rf"evidencia {i}\b", texto)]
        self.assertEqual(faltan, [], f"evidencias perdidas: {faltan}")


if __name__ == "__main__":
    unittest.main()

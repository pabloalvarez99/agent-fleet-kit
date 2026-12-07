"""Un runbook no lleva fecha: `cb g …/runbooks/AAAA-MM-DD-tema` es el reporte de una sesión y va a la bitácora del día;
`cb ctx` muestra primero los runbooks de verdad (sin fecha)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_contrato import CB, vault_minimo  # noqa: E402

RB = "empresas/acme/proyectos/app/runbooks"


class RunbookFechado(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cb-runbook-"))
        self.env = vault_minimo(self.tmp)
        self.vault = self.tmp / "vault"

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def cb(self, *args, entrada=""):
        r = subprocess.run([sys.executable, str(CB), *args], cwd=self.tmp, env=self.env, input=entrada, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_runbook_fechado_va_a_la_bitacora_del_dia(self):
        out = self.cb("g", f"{RB}/2026-11-16-pr3140-arregla", "PR 3140 arreglado", entrada="causa y commit")
        self.assertFalse((self.vault / RB / "2026-11-16-pr3140-arregla.md").exists())
        dia = self.vault / "empresas/acme/bitacora/2026-11/2026-11-16.md"
        self.assertIn("pr3140-arregla — PR 3140 arreglado\n\ncausa y commit", dia.read_text())
        self.assertIn("bitacora/2026-11/2026-11-16", out)
        self.assertIn("causa y commit", self.cb("l", "2026-11-16-pr3140-arregla"))

    def test_runbook_sin_fecha_sigue_siendo_runbook(self):
        self.cb("g", f"{RB}/desplegar-prod", "Cómo desplegar a prod", entrada="pasos")
        self.assertTrue((self.vault / RB / "desplegar-prod.md").exists())

    def test_runbook_fechado_viejo_tambien_va_a_la_bitacora(self):
        # Una rutina nocturna pasa los viejos a la bitácora: si cb g les agregara, el texto quedaría en el runbook (2026-11-16).
        viejo = self.vault / RB / "2026-11-13-pr2988-verde.md"
        viejo.parent.mkdir(parents=True)
        viejo.write_text("---\ntipo: runbook\n---\n# Viejo\n\nantes\n")
        self.cb("g", f"{RB}/2026-11-13-pr2988-verde", "Otra vuelta", "-a", entrada="después")
        self.assertNotIn("después", viejo.read_text())
        self.assertIn("pr2988-verde — Otra vuelta\n\ndespués", (self.vault / "empresas/acme/bitacora/2026-11/2026-11-13.md").read_text())

    def test_ctx_muestra_primero_los_runbooks_sin_fecha(self):
        (self.vault / RB).mkdir(parents=True)
        (self.vault / "empresas/acme/proyectos/app/ficha.md").write_text("# App\n\nficha\n")
        for n in ("2026-11-13-pr2975-arregla", "2026-11-16-pr3140-specs", "prod", "prueba-prod"):
            (self.vault / RB / f"{n}.md").write_text(f"# {n}\n")
        texto = self.cb("ctx", "acme/app")
        rb = [l for l in texto.splitlines() if l.startswith(f"- {RB}/")]
        self.assertEqual(rb[:2], [f"- {RB}/prod.md", f"- {RB}/prueba-prod.md"], texto)
        self.assertLess(texto.index("2026-11-16-pr3140"), texto.index("2026-11-13-pr2975"), "fechados: el más nuevo primero")


if __name__ == "__main__":
    unittest.main()

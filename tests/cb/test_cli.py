"""La CLI de punta a punta sobre un vault de prueba: buscar, preguntar, leer, fichas, recientes, paquete de arranque y hook.

Escrita para el kit. En la flota estas comprobaciones corren contra el vault real, que no se publica.
"""
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_contrato import CB, ROOT, vault_minimo  # noqa: E402

HOOK = ROOT / "bin" / "cb-ctx-hook"
TOKEN = "ghp_" + "a" * 36
NOTAS = {
    "empresas/acme/proyectos/app/ficha": "# App\n\nApp de turnos para guardias.\n\n## Despliegue\n\nSale por el pipeline.\n\n## Contacto\n\nequipo app\n",
    "empresas/acme/proyectos/app/estado": "# Estado\n\n" + "".join(f"- pendiente {i} de la app\n" for i in range(30)),
    "empresas/acme/proyectos/app/decisiones/2026-11-20-un-solo-backend": "# Un solo backend\n\nHay un solo backend porque dos duplicaban la autenticación.\n",
    "empresas/globex/proyectos/mercado/ficha": "# Mercado\n\nEstudio de precios.\n",
    "empresas/globex/proyectos/mercado/decisiones/2026-11-21-precios": "# Precios\n\nEl backend de precios se consulta una vez al día.\n",
    "transversal/decisiones/2026-11-19-esperas": "# Esperas por evento\n\nLa CI se espera con espera-ci, nunca con sleep.\n",
    "transversal/infra/accesos": f"# Accesos\n\nEl token de acceso va en el gestor de secretos.\ntoken de acceso {TOKEN}\n",
    "transversal/infra/red": "# Red\n\nver [[nota-que-no-existe]]\n",
    "archivo/viejo": "# Viejo\n\nbackend antiguo, retirado\n",
}
DOCS = {
    "repo-app/README.md": "# App\n\nEl backend corre en el puerto 8080.\n",
    "repo-app/docs/arquitectura.md": "# Arquitectura\n\nEl backend guarda los turnos en Postgres.\n",
    "repo-app/docs/credenciales.md": "# Credenciales\n\nbackend con su clave\n",
    "repo-mercado/README.md": "# Mercado\n\nScraper de precios con backend propio.\n",
}


class Cli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cb-cli-"))
        cls.env = {**vault_minimo(cls.tmp), "HOME": str(cls.tmp)}
        cls.vault = cls.tmp / "vault"
        cls.app, cls.merc = cls.tmp / "repo-app", cls.tmp / "repo-mercado"
        esq = cls.vault / "ESQUEMA.toml"
        esq.write_text(re.sub(r"\[cwd\]\n(?:.+\n)+", f'[cwd]\n"{cls.app}" = "acme/app"\n"{cls.merc}" = "globex/mercado"\n', esq.read_text()))
        for ruta, texto in [(f"vault/{r}.md", t) for r, t in NOTAS.items()] + list(DOCS.items()):
            p = cls.tmp / ruta
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(texto)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def cb(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(CB), *args], cwd=cwd or self.tmp, env=self.env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)

    def ok(self, *args, cwd=None):
        r = self.cb(*args, cwd=cwd)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def q(self, cwd, *args):
        return json.loads(self.ok("q", *args, "--json", cwd=cwd))


class Buscar(Cli):
    def test_b_ordena_por_aciertos_y_deja_fuera_el_archivo(self):
        r = json.loads(self.ok("b", "backend", "--json"))
        rutas = [n["ruta"] for n in r["notas"]]
        self.assertEqual(rutas[0], "empresas/acme/proyectos/app/decisiones/2026-11-20-un-solo-backend", "el nombre pesa 5 veces")
        self.assertEqual(r["total"], 2)
        self.assertNotIn("archivo/viejo", rutas)
        self.assertIn("archivo/viejo", [n["ruta"] for n in json.loads(self.ok("b", "backend", "-a", "--json"))["notas"]])
        self.assertIn("Hay un solo backend", self.ok("b", "backend", "duplicaban"))

    def test_b_sin_resultados_propone_cb_q(self):
        self.assertIn("cb q", self.ok("b", "palabraquenoexiste"))

    def test_q_desde_un_repo_solo_ve_su_empresa_y_lo_transversal(self):
        r = self.q(self.app, "backend", "turnos")
        self.assertEqual(r["empresas"], ["acme", "transversal"])
        rutas = [f["ruta"] for f in r["fragmentos"]]
        self.assertTrue(any(x.endswith("repo-app/docs/arquitectura.md") for x in rutas), rutas)
        self.assertFalse(any("globex" in x or "repo-mercado" in x for x in rutas), rutas)
        otro = self.q(self.merc, "backend", "precios")
        self.assertEqual(otro["empresas"], ["globex", "transversal"])
        self.assertFalse(any("acme" in f["ruta"] or "repo-app" in f["ruta"] for f in otro["fragmentos"]))

    def test_q_todas_cruza_empresas_y_sin_cwd_de_empresa_ve_todo(self):
        for r in (self.q(self.app, "backend", "--todas"), self.q(self.tmp, "backend")):
            self.assertEqual(r["empresas"], "todas")
            rutas = " ".join(f["ruta"] for f in r["fragmentos"])
            self.assertIn("acme", rutas)
            self.assertIn("globex", rutas)

    def test_q_no_indexa_un_doc_con_nombre_de_secreto(self):
        rutas = [f["ruta"] for f in self.q(self.app, "backend", "clave", "-n", "20", "--todas")["fragmentos"]]
        self.assertFalse(any("credenciales" in x for x in rutas), rutas)

    def test_q_omite_la_linea_que_parece_un_secreto(self):
        out = self.ok("q", "token", "acceso")
        self.assertIn("transversal/infra/accesos", out)
        self.assertIn("(línea omitida: parece un secreto)", out)
        self.assertNotIn(TOKEN, out)
        self.assertNotIn(TOKEN, self.ok("q", "token", "acceso", "--json"))

    def test_q_ve_una_nota_recien_guardada(self):
        r = subprocess.run([sys.executable, str(CB), "g", "transversal/infra/zanahoria", "Zanahoria"], input="la zanahoria se riega los lunes\n",
                           cwd=self.tmp, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.q(self.tmp, "zanahoria", "lunes")["fragmentos"][0]["ruta"], "transversal/infra/zanahoria")


class Leer(Cli):
    def test_l_resuelve_un_nombre_aproximado(self):
        self.assertTrue(self.ok("l", "un-solo-backend").startswith("== empresas/acme/proyectos/app/decisiones/2026-11-20-un-solo-backend (3 líneas)"))

    def test_l_con_varias_candidatas_las_lista(self):
        r = self.cb("l", "ficha")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("varias notas", r.stderr)
        self.assertIn("empresas/globex/proyectos/mercado/ficha", r.stderr)

    def test_l_seccion(self):
        out = self.ok("l", "app/ficha", "-s", "despliegue")
        self.assertIn("Sale por el pipeline.", out)
        self.assertNotIn("equipo app", out)
        self.assertNotIn("App de turnos", out)

    def test_l_seccion_que_no_existe_lista_las_que_hay(self):
        r = self.cb("l", "app/ficha", "-s", "presupuesto")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Despliegue | Contacto", r.stderr)

    def test_p_lista_y_ficha(self):
        self.assertEqual(self.ok("p").split(), ["acme/app", "globex/mercado", "transversal/cerebro"])
        self.assertIn("Estudio de precios.", self.ok("p", "mercado"))
        self.assertNotEqual(self.cb("p", "no-existe").returncode, 0)

    def test_r_la_mas_reciente_primero(self):
        p = self.vault / "transversal" / "infra" / "red.md"
        os.utime(p, (time.time() + 60, time.time() + 60))
        lineas = self.ok("r", "3").splitlines()
        self.assertEqual(len(lineas), 3)
        self.assertTrue(lineas[0].endswith(" transversal/infra/red"), lineas)

    def test_doctor_cuenta_enlaces_rotos_y_notas_con_secreto(self):
        out = self.ok("doctor")
        self.assertRegex(out, r"enlaces rotos 1 · duplicados 0 · con secreto 1")
        self.assertIn("rotos: transversal/infra/red → nota-que-no-existe", out)
        self.assertIn("secretos (solo ruta): transversal/infra/accesos", out)
        self.assertNotIn(TOKEN, out)

    def test_sin_vault_dice_que_falta(self):
        r = subprocess.run([sys.executable, str(CB)], env={**self.env, "CEREBRO_RAIZ": str(self.tmp / "no-existe")}, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 1)
        self.assertIn("conf/vault.example", r.stderr)


class Arranque(Cli):
    def test_ctx_auto_cabe_en_el_tope_y_es_de_la_empresa_del_cwd(self):
        d = json.loads(self.ok("ctx", "--auto", "--json", cwd=self.app))
        self.assertEqual((d["empresa"], d["proyecto"]), ("acme", "app"))
        self.assertLessEqual(d["tokens"], 1000)
        self.assertEqual([s["nombre"] for s in d["secciones"] if s["nombre"]], ["Ficha", "Estado", "Decisiones recientes"])
        texto = self.ok("ctx", "--auto", cwd=self.app)
        self.assertNotIn("globex", texto)
        self.assertNotIn(TOKEN, texto)

    def test_ctx_con_tope_chico_recorta(self):
        d = json.loads(self.ok("ctx", "--auto", "--json", "--max-tokens", "150", cwd=self.app))
        self.assertLessEqual(d["tokens"], 150)
        self.assertTrue(d["recortado"])

    def test_ctx_sin_empresa_da_la_portada(self):
        d = json.loads(self.ok("ctx", "--auto", "--json"))
        self.assertIsNone(d["empresa"])
        self.assertLessEqual(d["tokens"], 300)
        self.assertIn("acme/app · acme/gerencia · globex/mercado · globex/cotizador", self.ok("ctx", "--auto"))

    def hook(self, entrada, **env):
        return subprocess.run([str(HOOK)], input=entrada, capture_output=True, text=True, env={**self.env, **env}, cwd=self.tmp)

    def test_hook_usa_el_cwd_del_json(self):
        r = self.hook(json.dumps({"cwd": str(self.merc), "hook_event_name": "SessionStart"}))
        self.assertEqual(r.returncode, 0)
        self.assertIn("# Contexto: Globex / mercado", r.stdout)

    def test_hook_sale_0_aunque_falle(self):
        for entrada in ("basura", "", json.dumps({"cwd": "/no/existe"})):
            self.assertEqual(self.hook(entrada).returncode, 0, entrada)
        r = self.hook(json.dumps({"cwd": str(self.app)}), CEREBRO_RAIZ="/no/existe")
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_hook_se_apaga_con_un_archivo(self):
        apagado = self.tmp / ".cache" / "cb-ctx-hook.off"
        apagado.parent.mkdir(exist_ok=True)
        apagado.touch()
        try:
            self.assertEqual(self.hook(json.dumps({"cwd": str(self.app)})).stdout, "")
        finally:
            apagado.unlink()


@unittest.skipUnless(os.environ.get("CB_TIEMPOS"), "los tiempos se miden con la máquina tranquila: CB_TIEMPOS=1")
class Tiempos(Cli):
    def mediana_ms(self, *args, cwd=None, n=9):
        ts = []
        for _ in range(n):
            a = time.perf_counter()
            subprocess.run([str(CB), *args], cwd=cwd or self.tmp, env=self.env, capture_output=True, stdin=subprocess.DEVNULL)
            ts.append((time.perf_counter() - a) * 1000)
        return statistics.median(ts)

    def test_arranque_100_ms(self):
        self.assertLessEqual(self.mediana_ms("r", "--help"), 100)

    def test_ctx_auto_bajo_300_ms(self):
        self.assertLess(self.mediana_ms("ctx", "--auto", cwd=self.app), 300)

    def test_buscar_y_preguntar_con_el_indice_tibio_bajo_300_ms(self):
        self.ok("q", "backend")
        for args in (["b", "backend", "precios"], ["q", "por qué hay un solo backend"]):
            self.assertLess(self.mediana_ms(*args), 300, args)


if __name__ == "__main__":
    unittest.main()

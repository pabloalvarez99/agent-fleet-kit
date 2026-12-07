"""Filtro de secretos: por carpeta, por nombre de archivo y por contenido."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from cerebro.exclusion import es_secreto, texto_con_secreto  # noqa: E402

H = "/home/ana"


class EsSecreto(unittest.TestCase):
    def test_nombres_y_carpetas_de_secretos(self):
        for p in [
            f"{H}/flota/secrets/anthropic-api.env",
            f"{H}/flota/secrets/ca-interna/ca.crt",
            f"{H}/flota/orch/state/prod.env",
            f"{H}/proyecto/.env",
            f"{H}/proyecto/.env.production",
            f"{H}/proyecto/prod.env.bak",
            f"{H}/flota/CREDENCIALES-prod.md",
            f"{H}/notas/credenciales.txt",
            f"{H}/flota/ACCESOS.md",
            f"{H}/.ssh/id_ed25519",
            f"{H}/.ssh/config",
            f"{H}/.gnupg/pubring.kbx",
            f"{H}/certs/server.pem",
            f"{H}/certs/tls.key",
            f"{H}/.claude/.credentials.json",
            f"{H}/.aws/credentials",
            f"{H}/.git-credentials",
            f"{H}/.gam/oauth2.txt",
            f"{H}/.gam/oauth2service.json",
            f"{H}/.gam/client_secrets.json",
            f"{H}/.netrc",
            f"{H}/.pgpass",
            f"{H}/.npmrc",
            f"{H}/.config/gh/hosts.yml",
            f"{H}/.docker/config.json",
            f"{H}/.kube/config",
            f"{H}/.local/share/com.vercel.cli/auth.json",
        ]:
            with self.subTest(p=p):
                self.assertTrue(es_secreto(p))

    def test_archivos_comunes_quedan(self):
        for p in [
            f"{H}/flota/orch/README.md",
            f"{H}/src/app/web/src/environment.ts",
            f"{H}/src/app/server/src/envelope.py",
            f"{H}/flota/orch/bin/plan",
            f"{H}/memoria/vault/Home.md",
            f"{H}/.config/hypr/hyprland.conf",
            f"{H}/proyecto/keyboard.md",
        ]:
            with self.subTest(p=p):
                self.assertFalse(es_secreto(p))


class TextoConSecreto(unittest.TestCase):
    def test_tokens_conocidos(self):
        for t in [
            "x = 'sk-ant-api03-" + "A" * 40 + "'",
            "token: ghp_" + "a" * 36,
            "github_pat_" + "B" * 50,
            "AKIA" + "ABCDEFGHIJKLMNOP",
            "-----BEGIN OPENSSH PRIVATE KEY-----\nabc",
            "-----BEGIN RSA PRIVATE KEY-----",
            "xoxb-1234567890-abcdefghij",
            "postgres://app:clave@db:5432/app",
        ]:
            with self.subTest(t=t[:20]):
                self.assertTrue(texto_con_secreto(t))

    def test_texto_comun(self):
        for t in ["hola mundo", "usa sk-ant-... del archivo", "postgres://localhost:5432/app", "ghp_ corto"]:
            with self.subTest(t=t):
                self.assertFalse(texto_con_secreto(t))


if __name__ == "__main__":
    unittest.main()

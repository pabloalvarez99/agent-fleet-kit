"""Secretos por carpeta, nombre y contenido: lo que no se indexa ni se guarda en una nota (2026-10-28)."""
import fnmatch
import re

# Carpetas que no se recorren.
CARPETAS = {"secrets", ".ssh", ".gnupg", ".password-store"}

# Nombres de archivo (sin distinguir mayúsculas).
NOMBRES = [
    "*.env", ".env", ".env.*", "*.env.*",
    "*credencial*", "*credential*", "accesos*",
    "*secret*", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore",
    "id_rsa*", "id_ed25519*", "id_ecdsa*", "oauth2*.txt", "oauth2service.json",
    ".netrc", ".pgpass", ".npmrc", ".pypirc", "rclone.conf",
]

# Rutas completas con nombres genéricos que guardan credenciales.
RUTAS = ["*/.config/gh/hosts.yml", "*/.docker/config.json", "*/.kube/config", "*/com.vercel.cli/auth.json"]

_NOMBRES = re.compile("|".join(fnmatch.translate(n) for n in NOMBRES))
_RUTAS = re.compile("|".join(fnmatch.translate(r) for r in RUTAS))

TOKENS = re.compile(
    r"sk-ant-[A-Za-z0-9_-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|xox[abpors]-[A-Za-z0-9-]{10,}"
    r"|[a-z][a-z0-9+.-]*://[^\s:/@]+:[^\s@/]+@"
)


def es_secreto(path: str) -> bool:
    partes = path.split("/")
    if CARPETAS.intersection(partes[:-1]):
        return True
    nombre = partes[-1].lower()
    return _NOMBRES.match(nombre) is not None or _RUTAS.match(path) is not None


def texto_con_secreto(texto: str) -> bool:
    return TOKENS.search(texto) is not None

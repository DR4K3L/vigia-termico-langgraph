"""Carga de llaves y parámetros desde .env (nunca en el código)."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[2]
load_dotenv(RAIZ / ".env")

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
MODO = os.getenv("VIGIA_MODO", "mcp")           # "mcp" (servicios reales) o "local"
DB_CHECKPOINTS = os.getenv("VIGIA_DB", str(RAIZ / "data" / "checkpoints.sqlite"))
MAX_MENSAJES = int(os.getenv("VIGIA_MAX_MENSAJES", "8"))
RECURSION_LIMIT = int(os.getenv("VIGIA_RECURSION_LIMIT", "12"))


def requerir(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(f"Falta {nombre} en .env (ver .env.example)")
    return valor

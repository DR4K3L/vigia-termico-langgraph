"""Seis herramientas con esquema de entrada (Pydantic) y docstrings claros.

El modelo elige leyendo nombre y descripción: por eso cada docstring dice
cuándo usarla y cuándo NO. Ninguna herramienta corta ni energiza circuitos.
"""
from __future__ import annotations

import csv
import json
from datetime import datetime

import requests
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from . import config, detector
from .mcp_cliente import ServicioNoDisponible, llamar
from .politica import redactar

DATOS = config.RAIZ / "data"
CIRCUITO = Field(..., pattern=r"^C(0[1-9]|1[0-9]|20)$", description="Circuito C01–C20")


# ---------- 1. Herramienta propia: detector determinista (nivel 1) ----------
class DetectarArgs(BaseModel):
    circuito: str = CIRCUITO
    lecturas: list[dict] = Field(..., min_length=5, max_length=5,
                                 description="5 lecturas con temperatura_C, corriente_A, carga_pct")


@tool(args_schema=DetectarArgs)
def detectar_estado(circuito: str, lecturas: list[dict]) -> str:
    """ÚSAME para clasificar una ventana de 5 lecturas de un circuito en NORMAL, RIESGO,
    ALARMA, VERIFICAR_SENSOR o SIN_DATOS. NO me uses para adivinar un estado sin lecturas."""
    try:
        return json.dumps(detector.detectar_estado(circuito, lecturas), ensure_ascii=False)
    except detector.LecturaInvalida as e:
        return f"LECTURA_RECHAZADA: {e}"


# ---------- 2. Lecturas históricas en Google Sheets vía MCP (nivel 1) ----------
class LecturasArgs(BaseModel):
    circuito: str = CIRCUITO
    desde: str = Field(..., description="Fecha-hora ISO, p. ej. 2026-10-14T00:00")
    hasta: str = Field(..., description="Fecha-hora ISO, posterior a 'desde'")


@tool(args_schema=LecturasArgs)
def leer_lecturas(circuito: str, desde: str, hasta: str) -> str:
    """ÚSAME para obtener promedio, máximo y alarmas por hora de UN circuito en un rango de
    fechas (hoja lecturas_oro). NO me uses para el clima ni para procedimientos."""
    try:
        d, h = datetime.fromisoformat(desde), datetime.fromisoformat(hasta)
    except ValueError:
        return "ARGUMENTO_INVALIDO: fecha con formato no ISO"
    if d >= h:
        return "ARGUMENTO_INVALIDO: 'desde' debe ser anterior a 'hasta'"
    if config.MODO == "local":
        with open(DATOS / "lecturas_oro_muestra.csv", encoding="utf-8") as f:
            filas = [r for r in csv.DictReader(f) if r["circuito"] == circuito
                     and desde <= r["hora"] <= hasta]
        return redactar(json.dumps(filas[:48], ensure_ascii=False)) or "SIN_FILAS"
    try:
        crudo = llamar("sheets_buscar", hoja="lecturas_oro", circuito=circuito, desde=desde, hasta=hasta)
        # Zapier devuelve hasta 500 filas del circuito; se recortan para no saturar al modelo
        return redactar(crudo[:4000])
    except ServicioNoDisponible as e:
        return f"ERROR_SERVICIO: {e}. Responde que no tienes ese dato."


# ---------- 3. Clima ambiente en Fresnillo, Open-Meteo HTTP (nivel 1) ----------
@tool
def clima_fresnillo() -> str:
    """ÚSAME para conocer la temperatura y humedad ambiente actuales en Fresnillo, como
    contexto de una alarma. NO me uses para la temperatura de un circuito."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {"latitude": 23.17, "longitude": -102.87,
              "current": "temperature_2m,relative_humidity_2m"}
    for intento in range(3):
        try:
            r = requests.get(url, params=params, timeout=8)
            r.raise_for_status()
            actual = r.json()["current"]
            return json.dumps({"temperatura_ambiente_C": actual["temperature_2m"],
                               "humedad_pct": actual["relative_humidity_2m"],
                               "hora": actual["time"], "fuente": "Open-Meteo"})
        except (requests.RequestException, KeyError, ValueError):
            continue
    return "ERROR_SERVICIO: Open-Meteo no respondió. El clima es contexto: continúa sin él."


# ---------- 4. Base de conocimiento local (nivel 1) ----------
class ProcArgs(BaseModel):
    tema: str = Field(..., min_length=3, max_length=80, description="p. ej. 'umbral', 'sensor'")


@tool(args_schema=ProcArgs)
def buscar_procedimiento(tema: str) -> str:
    """ÚSAME para citar una regla K01–K12 (umbral, regla del árbol, verificar sensor,
    autonomía). Devuelve la regla y su fuente. NO inventes reglas que no devuelva."""
    reglas = json.loads((DATOS / "base_conocimiento.json").read_text(encoding="utf-8"))
    t = tema.lower()
    hallados = [r for r in reglas if t in r["regla"].lower() or t in r["tema"].lower()]
    return json.dumps(hallados[:3], ensure_ascii=False) if hallados else "No tengo ese dato en las fuentes cargadas."


# ---------- 5. Borrador de orden en Google Sheets vía MCP (nivel 2) ----------
class BorradorArgs(BaseModel):
    circuito: str = CIRCUITO
    prioridad: str = Field(..., description="alta, media o baja")
    resumen: str = Field(..., min_length=10, max_length=600, description="Evidencia y acción sugerida")


@tool(args_schema=BorradorArgs)
def guardar_borrador_orden(circuito: str, prioridad: str, resumen: str) -> str:
    """ÚSAME solo cuando el estado sea ALARMA o RIESGO, para guardar un BORRADOR de orden de
    inspección (pendiente_aprobacion). No envía nada. Devuelve el id_orden."""
    id_orden = f"OT-{circuito}-{datetime.now():%Y%m%d%H%M}"
    valores = {"id_orden": id_orden, "circuito": circuito, "prioridad": prioridad.lower(),
               "resumen": resumen, "estado": "pendiente_aprobacion",
               "creada": datetime.now().isoformat(timespec="minutes")}
    if config.MODO == "local":
        ruta = DATOS / "ordenes_local.csv"
        nuevo = not ruta.exists()
        with open(ruta, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(valores))
            if nuevo:
                w.writeheader()
            w.writerow(valores)
        return f"BORRADOR_GUARDADO id_orden={id_orden}"
    try:
        llamar("sheets_agregar", hoja="ordenes", valores=json.dumps(valores, ensure_ascii=False), **valores)
        return f"BORRADOR_GUARDADO id_orden={id_orden}"
    except ServicioNoDisponible as e:
        return f"ERROR_SERVICIO: no se guardó el borrador ({e})."


# ---------- 6. Envío de la orden por Gmail vía MCP (nivel 3, irreversible) ----------
class EnviarArgs(BaseModel):
    id_orden: str = Field(..., pattern=r"^OT-C(0[1-9]|1[0-9]|20)-\d{12}$")
    destinatario: str = Field(..., description="Correo de mantenimiento registrado")


@tool(args_schema=EnviarArgs)
def enviar_orden_mantenimiento(id_orden: str, destinatario: str) -> str:
    """ÚSAME solo para enviar a mantenimiento una orden YA guardada como borrador. Siempre
    espera la aprobación del supervisor. NO la uses para avisos generales."""
    asunto = f"[Vigía Térmico] Orden de inspección {id_orden}"
    cuerpo = f"Se aprobó la orden {id_orden}. Consulte el detalle en la hoja 'ordenes'."
    if config.MODO == "local":
        with open(DATOS / "bandeja_salida.txt", "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M} | {destinatario} | {asunto}\n")
        return f"ORDEN_ENVIADA {id_orden}"
    try:
        # reintentos=1: un reintento podría duplicar un correo ya enviado
        llamar("gmail_enviar", reintentos=1, destinatario=destinatario, asunto=asunto, cuerpo=cuerpo)
        return f"ORDEN_ENVIADA {id_orden}"
    except ServicioNoDisponible as e:
        return f"ERROR_SERVICIO: la orden NO se envió ({e}). Avisa al supervisor."


HERRAMIENTAS = [detectar_estado, leer_lecturas, clima_fresnillo, buscar_procedimiento,
                guardar_borrador_orden, enviar_orden_mantenimiento]
POR_NOMBRE = {h.name: h for h in HERRAMIENTAS}

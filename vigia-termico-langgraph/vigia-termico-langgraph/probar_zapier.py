"""Prueba REAL de las acciones de Zapier que usa el agente (sin modelo).

  python probar_zapier.py            # agrega una fila de prueba en 'ordenes' y busca lecturas del C07
  python probar_zapier.py --correo   # además envía un correo de prueba al correo de MANTENIMIENTO_PERMITIDOS
Borra después la fila OT-C99-... de la pestaña 'ordenes'.
"""
import sys
from datetime import datetime

sys.path.insert(0, "src")
from vigia.mcp_cliente import ServicioNoDisponible, llamar  # noqa: E402
from vigia.politica import destinatario_mantenimiento  # noqa: E402

pruebas = [
    ("sheets_agregar", dict(hoja="ordenes", id_orden=f"OT-C99-{datetime.now():%Y%m%d%H%M}", circuito="C99",
                            prioridad="baja", resumen="Fila de PRUEBA de probar_zapier.py; bórrala.",
                            estado="prueba", creada=datetime.now().isoformat(timespec="minutes"))),
    ("sheets_buscar", dict(hoja="lecturas_oro", circuito="C07", desde="", hasta="")),
]
if "--correo" in sys.argv:
    pruebas.append(("gmail_enviar", dict(destinatario=destinatario_mantenimiento(),
                                         asunto="[Vigía Térmico] Prueba de conexión",
                                         cuerpo="Correo de prueba enviado por probar_zapier.py.")))

for alias, valores in pruebas:
    print(f"\n=== {alias} ===")
    try:
        r = llamar(alias, reintentos=1, **valores)
        print("OK ·", r[:700])
    except ServicioNoDisponible as e:
        print("FALLÓ ·", str(e)[:900])

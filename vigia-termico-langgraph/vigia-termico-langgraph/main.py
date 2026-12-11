"""Punto de entrada de Vigía Térmico (LangGraph).

  python main.py grafo                          # imprime el grafo (Mermaid) desde el código
  python main.py chat                           # conversación con el supervisor
  python main.py evento data/ventanas_prueba.json [--nuevo]   # ventanas de 5 lecturas; --nuevo = hilos limpios
"""
import json
import sys
from datetime import datetime

sys.path.insert(0, "src")

from langgraph.errors import GraphRecursionError  # noqa: E402
from langgraph.types import Command  # noqa: E402

from vigia import config  # noqa: E402
from vigia.grafo import construir_agente  # noqa: E402
from vigia.politica import AUDITORIA  # noqa: E402


def cfg(hilo: str, tipo: str, caso: str = "manual") -> dict:
    """Config de ejecución: memoria por hilo + etiquetas/metadatos para LangSmith."""
    return {"configurable": {"thread_id": hilo},
            "recursion_limit": config.RECURSION_LIMIT,
            "tags": ["vigia-termico", f"tipo:{tipo}", f"caso:{caso}"],
            "metadata": {"circuito_o_hilo": hilo, "version": "v2", "modo": config.MODO}}


def texto(m) -> str:
    """Gemini 3 devuelve una lista de bloques (texto + firma); se muestra solo el texto."""
    c = m.content
    if isinstance(c, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c).strip()
    return str(c)


def mostrar(salida: dict) -> None:
    for m in salida.get("messages", [])[-6:]:
        for tc in getattr(m, "tool_calls", []) or []:
            print(f"  🔧 herramienta llamada: {tc['name']}({tc['args']})")
        if m.type == "tool":
            print(f"  📥 resultado: {texto(m)[:400]}")
    if salida.get("messages"):
        print(f"Vigía> {texto(salida['messages'][-1])}")


def ejecutar(agente, entrada, c: dict) -> dict:
    try:
        salida = agente.invoke(entrada, c)
        while "__interrupt__" in salida:                 # puerta humana (nivel 3)
            pend = salida["__interrupt__"][0].value["pendientes"]
            print(f"⏸ PAUSADO: {json.dumps(pend, ensure_ascii=False)}")
            decision = input("¿aprobar o rechazar? ").strip().lower()
            salida = agente.invoke(Command(resume=decision), c)
        return salida
    except GraphRecursionError:
        agente.update_state(c, {"bloqueado": True})      # falla contenida: espera a una persona
        print("⛔ Tope de pasos alcanzado: el hilo queda BLOQUEADO para revisión humana.")
        return {}


def main() -> None:
    modo = sys.argv[1] if len(sys.argv) > 1 else "chat"
    agente = construir_agente()
    if modo == "grafo":
        texto = agente.get_graph().draw_mermaid()
        (config.RAIZ / "docs" / "grafo.mmd").write_text(texto, encoding="utf-8")
        print(texto)
    elif modo == "chat":
        print("Vigía Térmico · escribe 'salir' para terminar")
        while (texto := input("Supervisor> ").strip()) != "salir":
            mostrar(ejecutar(agente, {"messages": [("user", texto)], "rol": "supervisor"},
                             cfg("supervisor", "chat")))
    elif modo == "evento":
        sufijo = f"-{datetime.now():%H%M%S}" if "--nuevo" in sys.argv else ""   # hilo limpio para evidencias
        for v in json.loads(open(sys.argv[2], encoding="utf-8").read()):
            print(f"\n=== {v['caso']} · {v['circuito']} ===")
            salida = ejecutar(agente, {"circuito": v["circuito"], "lecturas": v["lecturas"],
                                       "rol": "supervisor", "consultas_turno": 0},
                              cfg(v["circuito"] + sufijo, "evento", v["caso"]))
            print(f"Estado: {salida.get('estado_termico')} · {salida.get('evidencia')}")
            mostrar(salida)
    print(f"\nBitácora de política: {len(AUDITORIA)} veredictos")
    for a in AUDITORIA[-10:]:
        print(f"  {a['veredicto']:8} {a['herramienta']:28} {a['motivo']}")


if __name__ == "__main__":
    main()

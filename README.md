[README.md](https://github.com/user-attachments/files/36241772/README.md)
# Vigía Térmico · agente LangGraph (Unidad 4)

Agente que supervisa la temperatura de 20 circuitos de tableros eléctricos (datos sintéticos),
clasifica cada ventana de 5 lecturas **sin IA**, explica con Gemini y redacta una orden de
inspección que **solo se envía con aprobación del supervisor** (`interrupt`).
Versión en código del proyecto de la Unidad 3 (n8n).

## Requisitos
- Python 3.11 o superior
- Llave gratuita de Gemini (Google AI Studio) y de Groq (respaldo)
- Cuenta de Zapier con el servidor **Zapier MCP** y las acciones de Google Sheets y Gmail habilitadas
- Cuenta gratuita de LangSmith (trazas)

## Instalación (probada en carpeta limpia)
```bash
git clone <URL-del-repositorio> vigia-termico-langgraph
cd vigia-termico-langgraph
python -m venv .venv
# Windows: .venv\Scripts\activate     Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pip freeze > requirements.lock          # versiones exactas que funcionaron
cp .env.example .env                    # Windows: copy .env.example .env
```
Edita `.env` con tus llaves. **Nunca subas el `.env`** (ya está en `.gitignore`).

## Comprobar sin red ni llaves
```bash
pytest -q                                  # 20 pruebas: detector y política
python evaluacion/detector_ventanas.py     # P1–P6 sin modelo
python evaluacion/antes_despues_politica.py   # ataque con y sin guardrail
```

## Ejecutar
```bash
python -m vigia.mcp_cliente --listar       # (desde src/) verifica las herramientas MCP habilitadas
python main.py grafo                       # imprime el grafo desde el código (docs/grafo.mmd)
python main.py chat                        # conversación con el supervisor
python main.py evento data/ventanas_prueba.json   # modo ambiental: 6 ventanas
```
Sin servicios reales: `VIGIA_MODO=local` usa `data/lecturas_oro_muestra.csv`, guarda órdenes en
`data/ordenes_local.csv` y "envía" a `data/bandeja_salida.txt`.

## Evaluación en LangSmith (antes y después del guardrail)
```bash
python evaluacion/correr_eval_langsmith.py --version v1    # sin nodo guardado
python evaluacion/correr_eval_langsmith.py --version v2    # con decidir()
```
Caso E2 (falla de Gemini): `VIGIA_FORZAR_FALLA_GEMINI=1 python main.py chat`.

## Estructura
```
main.py                  CLI: grafo | chat | evento
mcp_servers.json         cliente MCP (nombres de variables, sin secretos) y lista blanca
src/vigia/estado.py      definición del estado (TypedDict)
src/vigia/grafo.py       nodos, aristas, interrupt, checkpointer SQLite y store
src/vigia/herramientas.py  6 herramientas con esquema Pydantic
src/vigia/detector.py    herramienta propia: detector determinista
src/vigia/politica.py    guardrails: decidir(), redactar(), AUDITORIA
src/vigia/mcp_cliente.py Zapier MCP (Google Sheets y Gmail) con reintentos
evaluacion/              9 casos, evaluación LangSmith, antes/después
tests/                   pytest del detector y de la política
data/                    datos sintéticos y base de conocimiento K01–K12
```

## Seguridad
- Llaves solo en `.env` (cargadas con `python-dotenv`); `.env` excluido en `.gitignore`.
- Ninguna herramienta corta, energiza ni toca protecciones.
- El envío por correo (nivel 3) pasa siempre por `interrupt()` y por la lista blanca de destinatarios.

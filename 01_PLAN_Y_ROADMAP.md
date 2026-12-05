# Plan y roadmap — modelo v15 (4 de diciembre de 2026)

| Fase | Resultado | Estado |
|---|---|---|
| Arquitectura y contraste | `ARQUITECTURA_v15.md` | ✅ |
| Scripts v15 | `sql/00–14`, cargas, verificación y pruebas | ✅ |
| Generadores de CSV | adaptados a v15 | ✅ |
| Zip de catálogos v15 | carga directa y análisis de campo (`ANALISIS_CATALOGOS_v15.md`) | ✅ |
| Datos ficticios 2000–2026 | consistentes entre módulos; 22 consultas de ejemplo (`sql/32`) | ✅ |
| Datos a escala | 1,000,000 de derechohabientes de 1 a 99 años, 45.5 millones de filas, coherencia clínica, plantilla `datos/plantilla.py` | ✅ |
| Dos cargas | básica (5,000, versionada, fila por fila con todo activo, `sql/21`) y masiva (1,000,000, `sql/22` + `sql/14`); ambas exigen las 81 reglas de disparadores, cardinalidad y coherencia (`sql/13_revision.sql`) antes del COMMIT | ✅ |
| Relacional actualizado | base 1:1 con el relacional del 4 de diciembre: 54 tablas, sin las de teléfonos y contactos (`REPORTE_RELACIONAL_v15.md`) | ✅ |
| Ramas | `main` (pruebas, carga básica, sin zip) y `proyecto-completo` (zip y el millón) | ✅ |
| Automatización | `construir.py` | ✅ |
| Servidor en Docker | rama `docker-main`: `compose.yaml`, `Dockerfile`, `docker/iniciar.sh`; `docker compose up -d --wait` construye y verifica la base, y cualquier cliente se conecta | ✅ |
| Revisión | `ARQUITECTURA_v15.md` §5 | ⏳ |
| Conexión desde cualquier cliente | `construir.py` muestra los datos de conexión; pasos en `EJECUCION.md`. Probado con `psql`; falta con los clientes gráficos | 🟡 |
| Diccionario de datos | | pendiente |
| Interfaz y conexión | | pendiente |
| CRUD | | pendiente |
| Integración, ensayo (9 dic) y entrega (10 dic) | | pendiente |

El plan de la etapa v13 está en el historial de git.

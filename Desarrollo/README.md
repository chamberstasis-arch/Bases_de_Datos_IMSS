# Desarrollo

Documentos y artefactos de trabajo generados a partir de prompts. Está en `.gitignore`: **solo existe en este
equipo**.

| Archivo | Contenido |
|---|---|
| [01_analisis_relaciones_y_redundancia.md](01_analisis_relaciones_y_redundancia.md) | Relaciones unarias y binarias, circuitos, redundancia y propuestas |
| [02_reunion_y_logica_de_correccion.md](02_reunion_y_logica_de_correccion.md) | Reunión del 7 de diciembre, lógica de corrección y reglas de negocio. **Vale sobre el 01** |
| [03_responsabilidad_de_tablas_y_atributos.md](03_responsabilidad_de_tablas_y_atributos.md) | Atributos sin sentido, responsabilidad de cada tabla y modelo reducido |
| [04_guia_relacional_v16.md](04_guia_relacional_v16.md) | **Guía del modelo v16**: todas las tablas y atributos, cambios, notas médicas, circuitos, migración y decisiones por confirmar. Vale sobre `01`–`03` |
| [diagrama/IMSS_relacional_v16.drawio](diagrama/IMSS_relacional_v16.drawio) | Relacional v16 propuesto (página 1) y restricciones, cálculos y circuitos (página 2) |
| [diagrama/observaciones_revision_v16.md](diagrama/observaciones_revision_v16.md) | Respuestas a la revisión del equipo, recorrido del paciente, lo que se revirtió, inconsistencias y fuentes |
| [diagrama/justificacion_atributos_v16.md](diagrama/justificacion_atributos_v16.md) | Por qué existe cada atributo, quién lo registra y por qué se llama así |
| [diagrama/modelo_v16.py](diagrama/modelo_v16.py) | Fuente del diagrama v16 y de la sección 6 de la guía: se edita ahí y se vuelve a generar. Comprueba que ninguna línea pase sobre una tabla ni se encime |
| [diagrama/IMSS_relacional_actualizado.drawio](diagrama/IMSS_relacional_actualizado.drawio) | Relacional de hoy (sin las propuestas) |
| [IMSS_relacional_v15.drawio](IMSS_relacional_v15.drawio) | Copia que dejó el usuario: versión anterior, de 60 tablas |

Los documentos nuevos siguen la numeración (`02_…`, `03_…`) y se agregan a esta tabla.

## Cambios del diagrama respecto a `modelo/IMSS_relacional_v15.drawio`

- Página 1: `cita.tipo` y `medico_trata.rol` son `VARCHAR(20)`, como en el SQL.
- Página 2: se quitaron las menciones a `telefono_*`, `contacto_patron`, `consultorio.unidad_medica_id` y
  `solicitud_estudio.fecha_hora_entrega`; el orden de creación lista las 53 tablas actuales.
- Las demás páginas quedan igual.

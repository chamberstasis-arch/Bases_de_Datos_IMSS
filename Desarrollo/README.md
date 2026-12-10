# Desarrollo

Documentos y artefactos de trabajo generados a partir de prompts. Está en `.gitignore`: **solo existe en este
equipo**.

| Archivo | Contenido |
|---|---|
| [01_analisis_relaciones_y_redundancia.md](01_analisis_relaciones_y_redundancia.md) | Relaciones unarias y binarias, circuitos, redundancia y propuestas |
| [02_reunion_y_logica_de_correccion.md](02_reunion_y_logica_de_correccion.md) | Reunión del 7 de diciembre, lógica de corrección y reglas de negocio. **Vale sobre el 01** |
| [03_responsabilidad_de_tablas_y_atributos.md](03_responsabilidad_de_tablas_y_atributos.md) | Atributos sin sentido, responsabilidad de cada tabla y modelo reducido |
| [04_guia_relacional_v16.md](04_guia_relacional_v16.md) | **Guía del modelo v16**: todas las tablas y atributos, cambios, notas médicas, circuitos, migración y decisiones por confirmar. Vale sobre `01`–`03` |
| [05_guia_relacional_v17.md](05_guia_relacional_v17.md) | **Guía del modelo v17**: cambios respecto a v16 (empleado en un consultorio con turno, urgencia dentro de la cita, estatus calculado de la solicitud), tablas, orden y conteos. Vale sobre la `04` en lo que cambia |
| [10_guia_relacional_v19.md](10_guia_relacional_v19.md) | **Guía del modelo v19** (el vigente): v18 más la cita en que se realiza cada estudio. Lo que sigue abierto con el profesor |
| [11_pendientes_y_entrada_de_datos.md](11_pendientes_y_entrada_de_datos.md) | **Pendientes de datos por sección** para repartir al equipo, dónde entra cada dato y qué lo valida (`sql/34_pendientes.sql`) |
| [06_guia_relacional_v18.md](06_guia_relacional_v18.md) | **Guía del modelo v18**: seis tablas usan su código como llave primaria. Vale sobre la `05` en lo que cambia |
| [07_reporte_llaves_primarias_v18.md](07_reporte_llaves_primarias_v18.md) | **Reporte** del cambio a v18: qué códigos pueden ser llave, hallazgos, comprobaciones y pendientes |
| [08_catalogos_v18_y_reglas_de_afiliacion.md](08_catalogos_v18_y_reglas_de_afiliacion.md) | **Catálogos v18** (zip CSV como única fuente) y **reglas de afiliación del IMSS**: modalidad del registro patronal, giro del patrón, puesto, seguro facultativo y continuación voluntaria |
| [09_reunion_08_dic.md](09_reunion_08_dic.md) | Reunión del 8 de diciembre: puntos, pendientes y la propuesta de la cita en que se realiza un estudio (implementada en la rama `propuesta-cita-estudios`) |
| [diagrama/propuesta_cita_estudios.drawio](diagrama/propuesta_cita_estudios.drawio) | Fragmento para enseñar la propuesta (se genera con `diagrama/propuesta_cita_estudios.py`) |
| [diagrama/IMSS_relacional_v19.drawio](diagrama/IMSS_relacional_v19.drawio) | Relacional v19 vigente (página 1) y restricciones, cálculos y circuitos (página 2). Se copia a `modelo/` |
| [diagrama/modelo_v19.py](diagrama/modelo_v19.py) | Fuente del diagrama v19 y de las tablas de su guía |
| [diagrama/IMSS_relacional_v18.drawio](diagrama/IMSS_relacional_v18.drawio) | Relacional v18 (sin la cita de realización del estudio) |
| [diagrama/modelo_v18.py](diagrama/modelo_v18.py) | Fuente del diagrama v18 y de su guía |
| [diagrama/IMSS_relacional_v17.drawio](diagrama/IMSS_relacional_v17.drawio) | Relacional v17 (página 1) y restricciones, cálculos y circuitos (página 2). Se copia a `modelo/` |
| [diagrama/modelo_v17.py](diagrama/modelo_v17.py) | Fuente del diagrama v17 y de las secciones 5 a 7 de su guía |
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

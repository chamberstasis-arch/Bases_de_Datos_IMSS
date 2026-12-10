# Desarrollo

Documentos de trabajo y notas del modelo vigente (v20). Lo que forma parte del proyecto formal está fuera de esta
carpeta: `datos/`, `sql/`, `modelo/` y `docs/`.

Las versiones anteriores quedaron en el historial de git. El último commit que las tiene es `6f46c72`. Son:

- las guías v16 a v19;
- los diagramas v15 a v19 y sus generadores;
- los análisis y la reunión del 7 de diciembre;
- las observaciones de la revisión y la justificación de atributos del v16;
- el reporte de llaves primarias;
- los catálogos v18;
- la propuesta de la cita de estudios;
- `temp.pdf` y la lista de archivos del zip v18.

Para consultarlas: `git show 6f46c72:Desarrollo/<archivo>`.

| Archivo | Contenido |
|---|---|
| [04_clinica_diagnosticos_medicamentos/](04_clinica_diagnosticos_medicamentos/) | **Entrega del punto 4 (clínica)**: los catálogos de `datos/reglas/` (medicamentos con la posología del CNIS 2025, medicamentos y estudios por diagnóstico, urgencias, especialidad, edad y sexo de los diagnósticos, padecimientos con fuente), el parche de código y el LEEME con fuentes y cambios. La tabla `medicamento` gana `dosis_maxima_dia`, `uso` y `riesgo_embarazo` |
| [13_revision_clinica.md](13_revision_clinica.md) | **Revisión clínica** de las reglas del generador contra el CNIS 2025 y la ENSANUT Continua 2023, con la evidencia de cada hallazgo; [13_revision_clinica.csv](13_revision_clinica.csv) es la misma revisión, una fila por hallazgo |
| [12_guia_relacional_v20.md](12_guia_relacional_v20.md) | **Guía del modelo v20** (el vigente): todas las tablas, el tipo del estudio en lugar de su área, el diagrama dibujado con líneas pegadas a las filas y lo que sigue abierto con el profesor |
| [11_pendientes_y_entrada_de_datos.md](11_pendientes_y_entrada_de_datos.md) | **Pendientes de datos por sección** para repartir al equipo, dónde entra cada dato y qué lo valida (`sql/34_pendientes.sql`) |
| [09_reunion_08_dic.md](09_reunion_08_dic.md) | Reunión del 8 de diciembre: puntos, pendientes, la cita en que se realiza un estudio y el tipo del estudio |
| [diagrama/IMSS_relacional_v20.drawio](diagrama/IMSS_relacional_v20.drawio) | Relacional v20 (página 1) y restricciones, cálculos y circuitos (página 2). Líneas pegadas a las filas, ortogonales y con cardinalidad. Se copia a `modelo/` |
| [diagrama/modelo_v20.py](diagrama/modelo_v20.py) | Fuente del diagrama v20 y de las tablas de su guía; prevé el camino que dibuja draw.io |

Los documentos nuevos siguen la numeración (`13_…`) y se agregan a esta tabla. Los catálogos ya no se trabajan aquí:
su fuente es `datos/fuentes/` y su documentación, [`docs/catalogos.md`](../docs/catalogos.md).

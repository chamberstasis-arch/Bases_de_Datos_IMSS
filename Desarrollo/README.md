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
- `temp.pdf` y la lista de archivos de los catálogos v18.

Para consultarlas: `git show 6f46c72:Desarrollo/<archivo>`.

| Archivo | Contenido |
|---|---|
| [nuevos-alcances/plan_por_etapas.md](nuevos-alcances/plan_por_etapas.md) | **Plan por etapas** (el que manda): alcance del parche (§0), ruta completa en fases A–K (§9), cambios de modelo (§10), consistencia (§12), casos extremos fijos (§13) y las revisiones del 10 y 11 de diciembre (§14 y §15) |
| [nuevos-alcances/plan_aleatorizacion.md](nuevos-alcances/plan_aleatorizacion.md) | **Plan de aleatorización hasta el límite**, tabla por tabla: qué se mete, casos raros con piso, qué se cancela por regla y cómo se acepta; hogares completos (pareja × 0–10 hijos × padres). Su medidor es [medir_distribucion.py](nuevos-alcances/medir_distribucion.py), la línea base [linea_base_masiva.txt](nuevos-alcances/linea_base_masiva.txt) y los márgenes [margenes.csv](nuevos-alcances/margenes.csv) |
| [13_revision_clinica.md](13_revision_clinica.md) | **Revisión clínica** de las reglas del generador contra el CNIS 2025 y la ENSANUT Continua 2023, con la evidencia de cada hallazgo; [13_revision_clinica.csv](13_revision_clinica.csv) es la misma revisión, una fila por hallazgo. Al final, qué quedó corregido tras integrar las reglas nuevas (con [13_verificacion_clinica.sql](13_verificacion_clinica.sql), que se puede volver a correr) |
| [12_guia_relacional_v20.md](12_guia_relacional_v20.md) | **Guía del modelo v20** (el vigente): todas las tablas, el tipo del estudio en lugar de su área, el diagrama dibujado con líneas pegadas a las filas y lo que sigue abierto con el profesor |
| [11_pendientes_y_entrada_de_datos.md](11_pendientes_y_entrada_de_datos.md) | **Pendientes de datos por sección** para repartir al equipo, dónde entra cada dato y qué lo valida (`sql/34_pendientes.sql`) |
| [09_reunion_08_dic.md](09_reunion_08_dic.md) | Reunión del 8 de diciembre: puntos, pendientes, la cita en que se realiza un estudio y el tipo del estudio |
| [diagrama/IMSS_relacional_v20.drawio](diagrama/IMSS_relacional_v20.drawio) | Relacional v20 (página 1) y restricciones, cálculos y circuitos (página 2). Líneas pegadas a las filas, ortogonales y con cardinalidad. Se copia a `modelo/` |
| [diagrama/modelo_v20.py](diagrama/modelo_v20.py) | Fuente del diagrama v20 y de las tablas de su guía; prevé el camino que dibuja draw.io |

Los documentos nuevos siguen la numeración (`13_…`) y se agregan a esta tabla. Los catálogos ya no se trabajan aquí:
su fuente es `datos/fuentes/` y su documentación, [`docs/catalogos.md`](../docs/catalogos.md).

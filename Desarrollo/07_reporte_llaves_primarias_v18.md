# Reporte: códigos como llave primaria (v17 → v18)

8 de diciembre de 2026. Rama `rafufus`, **sin commit**. El detalle del modelo está en la
[guía v18](06_guia_relacional_v18.md).

## 1. Qué columnas podían ser llave primaria

Sin contar `derechohabiente`. Criterio: el código es obligatorio, único y no depende de otro dato.

### Se cambiaron (se eliminó el ID numérico)

| Tabla | Llave nueva |
|---|---|
| `tipo_unidad_medica` | `clave` |
| `modalidad` | `clave` |
| `empleado` | `matricula` |
| `receta` | `folio` |
| `solicitud_estudio` | `folio` |
| `incapacidad` | `serie_folio` |

### No se cambiaron

| Columna | Motivo |
|---|---|
| `empleado.cedula_profesional`, `cedula_especialidad` | Admiten nulos; además se pidió que la cédula no fuera llave |
| `unidad_medica.numero_unidad` | El prefijo depende del estado |
| `registro_patronal.numero_registro` | Los 3 primeros caracteres dependen de `subdelegacion_id`. Las posiciones 9 y 10 parecen ser la modalidad (inferencia, sin confirmar) |
| `consultorio.numero`, `cama.numero` | Solo identifican junto con `area_unidad_id` |
| `patron.rfc`, `empleado.curp` | Se forman con otros datos |

## 2. Hallazgos que no se corrigieron

| Hallazgo | Detalle |
|---|---|
| `registro_patronal.fraccion` determina `clase` | Dependencia transitiva: no cumple 3FN |
| Nombres de `UDDX` y `UCMA` en `tipo_unidad_medica` | Parecen cruzados: `UDDX` dice «Control Metabólico Ambulatorio» y `UCMA` «Detección y Diagnóstico de Cáncer de Mama». Falta confirmarlo con la fuente |
| Conteos del `README.md` | Decía 31,198 filas de catálogo; eran 31,164 desde que se quitó la tabla `bloque`. Este sí se corrigió |

## 3. Qué se modificó

- **SQL:** estructura, disparadores, vistas, revisión, pruebas y consultas.
- **Generadores:** catálogos del zip, datos ficticios, SQL puro y análisis de catálogos. CSV y cargas básicas regenerados.
- **Modelo:** `diagrama/modelo_v18.py` e `IMSS_relacional_v18.drawio` (copia en `modelo/`). Los de v17 se conservan.
- **Documentación:** `README.md`, `docs/` y esta carpeta.
- **Disparador de incapacidad:** al cambiar `serie_folio` con un `UPDATE`, la fila se habría comparado consigo misma y se
  habría rechazado por traslape. Ahora excluye el folio anterior (`fn_incapacidad_validar`).

## 4. Comprobaciones

| Comprobación | Resultado |
|---|---|
| Base contra el diagrama v18 | Coinciden: 36 tablas, 260 columnas, 47 llaves foráneas |
| Pruebas de reglas, carga básica | 103 de 103 |
| CSV nuevos contra los de v17 | Solo cambian los ID sustituidos por su código |
| Ejemplos de `docs/insertar-datos.md` | Pasan las secciones 1 a 4 (sin cancelación ni nota adicional), 6, 7 (sin cancelación) y 10. **No se probaron** las secciones 5, 8, 9, 11 y 12 |
| Cambio de `serie_folio` con `UPDATE` | Se acepta |
| Base de Docker (`localhost:5433`) | Reconstruida en v18 con la carga básica |

## 5. Pendiente

La verificación con un millón de derechohabientes **se detuvo antes de terminar**. Alcanzó a cargar y a pasar la
verificación de datos; se cortó durante las pruebas de reglas, y no llegó a la cobertura.

Por eso dos archivos siguen en v17:

- `sql/22_carga_masiva.sql`: todavía nombra las columnas anteriores.
- `datos/csv_masiva.sha256`: huella de los CSV anteriores.

Para actualizarlos (unos 20 minutos o más), en Linux o dentro de un contenedor:

```bash
python3 construir.py --temporal --carga masiva --actualizar-huella
```

Además:

- El tiempo de la carga masiva que cita `docs/guia-avanzada.md` es el medido con v17.
- El E-R sigue sin actualizarse (ya estaba pendiente).

## 6. A tener en cuenta

- Sin `ON UPDATE CASCADE`: una matrícula, clave o folio que ya usa otra tabla no se puede corregir.
- No hay script para migrar en sitio una base v17: se reconstruye.
- Respaldo de la base anterior, fuera del repositorio: `C:\Users\rdoji\desktop\respaldo_imss_v17.dump`
  (formato de `pg_restore`).
- `Bases_de_Datos_IMSS/` y `sql/20_windows.sql` ya estaban sin seguimiento en git y no se tocaron.

# Reglas de los datos ficticios

Cada CSV es la **única fuente** de una regla: el generador (`datos/generar_datos_inventados.py`) lo usa para producir
los datos y de él sale `sql/12_reglas_datos.sql`, con el que `public.fn_revisar_clinica()` revisa la base. Para cambiar
un criterio se edita el CSV, no el código.

| Archivo | Qué decide |
|---|---|
| `alergias.csv` | medicamentos que no se recetan según la alergia |
| `medicamentos.csv` | edad mínima, frecuencia, diagnóstico que lo justifica y familia que no se combina |
| `padecimientos.csv` | padecimientos crónicos: sus claves CIE-10, edades y qué tan comunes son |
| `diagnosticos_edad.csv` | edades en que se admite un diagnóstico |
| `excluyentes.csv` | diagnósticos que no conviven; la misma clave dos veces significa «una sola vez» |
| `gravedad.csv` | qué puede causar la muerte, qué es ambulatorio y qué no incapacita |
| `signos_vitales.csv` | presión y frecuencia cardiaca normales de los menores |
| `resultados.csv` | estudios cuyo resultado depende del paciente o del diagnóstico |
| `textos.csv` | indicaciones que exigen cierta edad o padecimiento |
| `areas.csv` | edad y sexo de cada área de especialidad |
| `puestos.csv` | puestos propios de algunas modalidades |
| `cp_estados.csv` | primeros dos dígitos del código postal de cada estado |
| `crecimiento.csv`, `obesidad.csv` | talla por edad e IMC de cada grado de obesidad |
| `parametros.csv` | umbrales sueltos |

- Se escriben con **nombres y claves** (medicamento, área, estado, CIE-10), nunca con IDs: así no dependen de las
  llaves ni de las columnas del modelo.
- `patron`, `texto` y `presentacion` son expresiones regulares; `;` separa varios valores.
- Después de editar: `python3 datos/reglas.py` (lo hace `construir.py`). Regenerar los datos requiere el zip de
  catálogos.

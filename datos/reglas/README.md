# Reglas de los datos ficticios

Cada CSV es la **única fuente** de una regla: el generador (`datos/generar_datos_inventados.py`) lo usa para producir
los datos y de él sale `sql/12_reglas_datos.sql`, con el que `public.fn_revisar_clinica()` revisa la base (y, en las
reglas de afiliación y registro patronal, también los disparadores de `sql/11_reglas.sql`). Para cambiar
un criterio se edita el CSV, no el código.

| Archivo | Qué decide |
|---|---|
| `medicamentos.csv` | edad mínima, frecuencia, diagnóstico que lo justifica y familia que no se combina |
| `padecimientos.csv` | padecimientos crónicos: sus claves CIE-10, edades y qué tan comunes son |
| `diagnosticos_edad.csv` | edades en que se admite un diagnóstico |
| `excluyentes.csv` | diagnósticos que no conviven; la misma clave dos veces significa «una sola vez» |
| `gravedad.csv` | qué puede causar la muerte, qué es ambulatorio y qué no incapacita |
| `signos_vitales.csv` | presión y frecuencia cardiaca normales de los menores |
| `resultados.csv` | estudios cuyo resultado depende del paciente o del diagnóstico |
| `textos.csv` | indicaciones que exigen cierta edad o padecimiento |
| `areas.csv` | edad y sexo de cada área de especialidad |
| `estudios.csv` | estudios de un solo sexo o de ciertas edades (perfil prenatal, mastografía, antígeno prostático…); la Beta-hCG aplica a ambos sexos (en hombres, marcador del tumor de testículo). La cobertura exime los renglones de un estudio cuyo rango de sexo o edad queda fuera del estudio |
| `puestos.csv` | puesto de trabajo de cada afiliación: el propio de su modalidad (estudiante, pensionado o ninguno) o, si es un empleo, uno general o uno de la actividad del patrón. `actividad` es el inicio de la fracción del registro (Catálogo de Actividades del RACERF, art. 196): un dígito es la división económica, dos el grupo y tres la fracción |
| `modalidad_registro.csv` | modalidad del registro patronal (dígitos 9 y 10 de su número) que admite cada modalidad de afiliación; los del IMSS (33) admiten también 40 y PE |
| `registros.csv` | qué patrones pueden tener registros de cada modalidad, por su razón social o su RFC (instituciones educativas: 32; IMSS: 33; gobierno: 38) |
| `triage.csv` | rango de Glasgow de cada color de triage (los de `triage_niveles.csv` del zip; rojo, naranja y amarillo no se traslapan, pero el 15 cabe en amarillo, verde y azul: el Glasgow no distingue esos tres) |
| `turnos.csv` | horas (de `hora_inicio` inclusive a `hora_fin` exclusive; el nocturno cruza la medianoche) en que atiende un médico de cada turno de `empleado.turno`; la consulta de medicina familiar y de especialidad y las urgencias caen dentro del turno de su médico |
| `cp_estados.csv` | primeros dos dígitos del código postal de cada estado |
| `crecimiento.csv`, `obesidad.csv` | talla por edad e IMC de cada grado de obesidad |
| `parametros.csv` | umbrales sueltos (entre ellos, las 52 semanas en 5 años de la continuación voluntaria, LSS art. 218, y `consulta_ultimo_dia_semana`: la consulta de medicina familiar y de especialidad es de lunes a viernes; las urgencias, todos los días) |

- Se escriben con **nombres y claves** (medicamento, área, estado, CIE-10), nunca con IDs: así no dependen de las
  llaves ni de las columnas del modelo.
- `patron`, `texto` y `presentacion` son expresiones regulares; `;` separa varios valores.
- Después de editar: `python3 datos/reglas.py` (lo hace `construir.py`). Regenerar los datos requiere el zip de
  catálogos.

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
| `signos_vitales.csv` | presión, frecuencia cardiaca y frecuencia respiratoria normales de los menores (AHA-PALS 2020; desde los 12 años, presión menor a 120/80 como pide la AAP 2017) |
| `triage_colores.csv` | rangos de signos y de Glasgow que definen cada color del triage (los del catálogo `triage_niveles.csv` del zip, contrastados con la GPC de triage de 2013) |
| `triage_gravedad.csv` | probabilidad de cada color según la gravedad del padecimiento; calibrada para que el reparto se parezca al de tres urgencias del IMSS (HGZ 89, 2016; HGR 1 Querétaro, 2020; HGZ 11 Xalapa, 2023) |
| `resultados.csv` | estudios cuyo resultado depende del paciente o del diagnóstico. `marcador`: diagnósticos en que el parámetro es marcador de tumor y puede salir alto sin embarazo (Beta-hCG en el tumor de testículo, C62; guía de la EAU, sección 5.3) |
| `metodos.csv` | método con que se procesa cada estudio de laboratorio (antes se sorteaba de una lista general). `fuente` es el documento del IMSS o la norma que lo respalda (anexos técnicos de Tabasco 2025 y Guerrero 2024, NOM-006-SSA2-2013, Revista Médica del IMSS); vacía, el método habitual del estudio, sin validar con el laboratorio |
| `textos.csv` | indicaciones que exigen cierta edad o padecimiento |
| `areas.csv` | edad y sexo de cada área de especialidad |
| `estudios.csv` | estudios de un solo sexo o de ciertas edades (perfil prenatal, mastografía, antígeno prostático…); la Beta-hCG aplica a ambos sexos (en hombres, marcador del tumor de testículo). Los renglones de un estudio cuyo rango de sexo o edad queda fuera del estudio (los 7 de hombres y niños del Perfil Prenatal en el zip v18) no se cargan: `comun.renglones_fuera_del_estudio` |
| `puestos.csv` | puesto de trabajo de cada afiliación: el propio de su modalidad (estudiante, pensionado o ninguno) o, si es un empleo, uno general o uno de la actividad del patrón. `actividad` es el inicio de la fracción del registro (Catálogo de Actividades del RACERF, art. 196): un dígito es la división económica, dos el grupo y tres la fracción |
| `modalidad_registro.csv` | modalidad del registro patronal (dígitos 9 y 10 de su número) que admite cada modalidad de afiliación; los del IMSS (33) admiten también 40 y PE |
| `registros.csv` | qué patrones pueden tener registros de cada modalidad, por su razón social o su RFC (instituciones educativas: 32; IMSS: 33; gobierno: 38) |
| `cp_estados.csv` | primeros dos dígitos del código postal de cada estado |
| `crecimiento.csv` | talla por edad: mediana de la OMS (patrones 2006 hasta los 5 años, referencia 2007 de 5 a 19) |
| `obesidad.csv` | IMC de cada grado de obesidad en adultos (NOM-008-SSA3-2017, Apéndice A); los rangos dejan margen para la variación de cada medición |
| `imc_menores.csv` | IMC para la edad de la OMS 2007 (5 a 19 años): un menor con obesidad queda arriba de +2 DE y uno sin ella entre -1 y +1 DE |
| `parametros.csv` | umbrales sueltos (entre ellos, las 52 semanas en 5 años de la continuación voluntaria, LSS art. 218) |

- Se escriben con **nombres y claves** (medicamento, área, estado, CIE-10), nunca con IDs: así no dependen de las
  llaves ni de las columnas del modelo.
- `patron`, `texto` y `presentacion` son expresiones regulares; `;` separa varios valores.
- Después de editar: `python3 datos/reglas.py` (lo hace `construir.py`). Regenerar los datos requiere el zip de
  catálogos.

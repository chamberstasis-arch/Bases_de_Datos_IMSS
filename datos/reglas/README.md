# Reglas de los datos ficticios

Cada CSV es la **única fuente** de una regla: el generador (`datos/generar_datos_inventados.py`) lo usa para producir
los datos y de él sale `sql/12_reglas_datos.sql`, con el que `public.fn_revisar_clinica()` revisa la base (y, en las
reglas de afiliación y registro patronal, también los disparadores de `sql/11_reglas.sql`). Para cambiar
un criterio se edita el CSV, no el código.

| Archivo | Qué decide |
|---|---|
| `medicamentos.csv` | posología de cada presentación según el Cuadro Básico (CNIS 2025): dosis (adulto y niño), frecuencia, días, dosis máxima, uso (ambulatorio o solo en urgencias), riesgo en el embarazo, edad mínima, diagnóstico que lo justifica o lo contraindica y familia que no se combina. Las primeras filas son reglas generales (AINE, quinolonas, insulina, formas sólidas) que se suman a la de cada presentación. La dosis máxima, el uso y el riesgo en el embarazo ya no se guardan en la tabla `medicamento` (M6): viven solo aquí, y llegan a la base como la vista de apoyo `regla_medicamentos` |
| `tratamiento_base.csv` | esquemas de cada padecimiento crónico (de 0 a 3 medicamentos, con su peso): cada paciente tiene uno fijo por padecimiento y lo repite en sus controles. Cada medicamento es una expresión regular sobre el nombre, con `@` y otra sobre la presentación; solo los 187 del catálogo |
| `medicamentos_coadyuvantes.csv` | medicamentos que acompañan a otros por regla (gastroprotector con AINE en mayores de 60, paracetamol en infección con fiebre, ácido fólico y hierro en el embarazo…): diagnóstico, medicamento que ya lleva la receta, edad, sexo, medicamento que se agrega y probabilidad |
| `medicamentos_nivel.csv` | nivel de cada uno de los 187 (1, o 2 para segundo y tercer nivel y «sin nivel»), de `Desarrollo/nuevos-alcances/preparacion/medicamentos_nivel_187.csv`: el generador surte en la UMF del paciente solo recetas con puros medicamentos de nivel 1 |
| `medicamentos_diagnostico.csv` | medicamentos de cada diagnóstico: por clave CIE-10 (manda el prefijo más largo: 5, 3 o 1 caracteres; sin medicamento = sin receta) o, si la clave no tiene lista, por categoría |
| `medicamentos_urgencias.csv` | lo que se aplica en urgencias: para cualquier diagnóstico (sin categoría) o inyectables por categoría |
| `estudios_diagnostico.csv` | estudios de cada diagnóstico, igual que los medicamentos: por clave o por categoría |
| `especialidad_diagnostico.csv` | áreas de especialidad que atienden cada categoría, en consulta y en hospital (la primera es la preferida) |
| `padecimientos.csv` | padecimientos crónicos: sus claves CIE-10, edades, qué tan comunes son y de dónde sale cada valor |
| `diagnosticos_edad.csv` | edades en que se admite un diagnóstico |
| `diagnosticos_sexo.csv` | diagnósticos de un solo sexo, por el inicio de la clave o por el texto |
| `excluyentes.csv` | diagnósticos que no conviven; la misma clave dos veces significa «una sola vez» |
| `gravedad.csv` | qué puede causar la muerte, qué es ambulatorio y qué no incapacita |
| `signos_vitales.csv` | presión, frecuencia cardiaca y frecuencia respiratoria normales de los menores (AHA-PALS 2020; desde los 12 años, presión menor a 120/80 como pide la AAP 2017) |
| `triage_colores.csv` | rangos de signos y de Glasgow que definen cada color del triage (los del catálogo `triage_niveles.csv` del zip, contrastados con la GPC de triage de 2013). El Glasgow no se traslapa en rojo, naranja y amarillo; el 15 cabe en amarillo, verde y azul, que el Glasgow no distingue. La revisión «Triage con un Glasgow que no corresponde a su color» usa estas mismas filas |
| `triage_gravedad.csv` | probabilidad de cada color según la gravedad del padecimiento; calibrada para que el reparto se parezca al de tres urgencias del IMSS (HGZ 89, 2016; HGR 1 Querétaro, 2020; HGZ 11 Xalapa, 2023) |
| `resultados.csv` | estudios cuyo resultado depende del paciente o del diagnóstico. `marcador`: diagnósticos en que el parámetro es marcador de tumor y puede salir alto sin embarazo (Beta-hCG en el tumor de testículo, C62; guía de la EAU, sección 5.3) |
| `metodos.csv` | método con que se procesa cada estudio de laboratorio (antes se sorteaba de una lista general). `fuente` es el documento del IMSS o la norma que lo respalda (anexos técnicos de Tabasco 2025 y Guerrero 2024, NOM-006-SSA2-2013, Revista Médica del IMSS); vacía, el método habitual del estudio, sin validar con el laboratorio |
| `textos.csv` | indicaciones que exigen cierta edad o padecimiento |
| `areas.csv` | edad y sexo de cada área de especialidad |
| `estudios.csv` | estudios de un solo sexo o de ciertas edades (perfil prenatal, mastografía, antígeno prostático…); la Beta-hCG aplica a ambos sexos (en hombres, marcador del tumor de testículo). Los renglones de un estudio cuyo rango de sexo o edad queda fuera del estudio (los 7 de hombres y niños del Perfil Prenatal de los catálogos v18) no se cargan: `comun.renglones_fuera_del_estudio` |
| `puestos.csv` | puesto de trabajo de cada afiliación: el propio de su modalidad (estudiante, pensionado o ninguno) o, si es un empleo, uno general o uno de la actividad del patrón. `actividad` es el inicio de la fracción del registro (Catálogo de Actividades del RACERF, art. 196): un dígito es la división económica, dos el grupo y tres la fracción |
| `modalidad_registro.csv` | modalidad del registro patronal (dígitos 9 y 10 de su número) que admite cada modalidad de afiliación; los del IMSS (33) admiten también 40 y PE |
| `registros.csv` | qué patrones pueden tener registros de cada modalidad, por su razón social o su RFC (instituciones educativas: 32; IMSS: 33; gobierno: 38) |
| `turnos.csv` | horas (de `hora_inicio` inclusive a `hora_fin` exclusive; el nocturno cruza la medianoche) en que atiende un médico de cada turno de `empleado.turno`; la consulta de medicina familiar y de especialidad y las urgencias caen dentro del turno de su médico |
| `cp_estados.csv` | primeros dos dígitos del código postal de cada estado |
| `crecimiento.csv` | talla por edad: mediana de la OMS (patrones 2006 hasta los 5 años, referencia 2007 de 5 a 19) |
| `obesidad.csv` | IMC de cada grado de obesidad en adultos (NOM-008-SSA3-2017, Apéndice A); los rangos dejan margen para la variación de cada medición |
| `imc_menores.csv` | IMC para la edad de la OMS 2007 (5 a 19 años): un menor con obesidad queda arriba de +2 DE y uno sin ella entre -1 y +1 DE |
| `parametros.csv` | umbrales sueltos (entre ellos, las 52 semanas en 5 años de la continuación voluntaria, LSS art. 218, y `consulta_ultimo_dia_semana`: la consulta de medicina familiar y de especialidad es de lunes a viernes; las urgencias, todos los días) |

- Se escriben con **nombres y claves** (medicamento, área, estado, CIE-10), nunca con IDs: así no dependen de las
  llaves ni de las columnas del modelo.
- `patron`, `texto` y `presentacion` son expresiones regulares; `;` separa varios valores.
- Después de editar: `python3 datos/reglas.py` (lo hace `construir.py`). Regenerar los datos requiere el zip de
  catálogos.

# LEEME: fuentes y cambios (punto 4: clínica, diagnósticos, medicamentos y estudios)

## Estado

- Los archivos de esta carpeta son catálogos listos para `datos/reglas/`. Usan el mismo formato del repositorio y
  se escriben con **nombres y claves CIE-10, nunca con IDs**.
- Están integrados en la rama **`rama-edy`** del repositorio, sobre `main` (c28afb9, modelo v20), junto con el código
  que los usa, la carga básica regenerada y la tabla `medicamento` con tres columnas nuevas (ver abajo).
- Construcción completa con `construir.py --temporal --carga basica`:
  - la base coincide con el diagrama v20 (36 tablas, 266 columnas);
  - carga y verificación correctas;
  - **166 de 166** pruebas de reglas;
  - la revisión clínica sin violaciones.
- Para usarlo: `git switch rama-edy` y `python3 construir.py --temporal`. `cambios_codigo.patch` es el mismo cambio
  de código, por si se prefiere aplicarlo a mano sobre `main` (`git apply cambios_codigo.patch`).

## Qué pidió el punto 4 y dónde quedó

| Lo pedido | Archivo |
|---|---|
| Medicamentos por clave y por categoría (`MEDICAMENTOS_POR_CLAVE`, `MEDICAMENTOS_POR_CATEGORIA`) | `medicamentos_diagnostico.csv` |
| Estudios por clave y por categoría (`ESTUDIOS_POR_CLAVE`, `ESTUDIOS_POR_CATEGORIA`) | `estudios_diagnostico.csv` |
| Urgencias (`URGENCIAS_MEDICAMENTOS`, `URGENCIAS_INYECTABLES`) | `medicamentos_urgencias.csv` |
| `medicamentos.csv`: solo 10 reglas para 187 medicamentos; faltaba la posología | `medicamentos.csv`: una fila por cada una de las 187 presentaciones, con la posología del CNIS 2025 |
| `diagnosticos_edad.csv`: solo 74 de 1,004 diagnósticos | `diagnosticos_edad.csv`: 102 reglas (28 nuevas) |
| Reglas de sexo como expresiones en `plantilla.py` | `diagnosticos_sexo.csv` (nuevo) |
| `padecimientos.csv` sin fuente (sugerida: ENSANUT) | `padecimientos.csv` con columna `fuente`; DM2, HTA y dislipidemia con ENSANUT 2023 |
| `AREA_ESPECIALIDAD` / `AREA_HOSPITAL` | `especialidad_diagnostico.csv` |

Las ocho listas salieron de `datos/plantilla.py` y ahora se editan en CSV, como pide la convención de
`datos/reglas/README.md`: «para cambiar un criterio se edita el CSV, no el código».

## Cambios por archivo

### `medicamentos.csv` (posología del Cuadro Básico)

Tiene columnas nuevas, además de las de antes (`patron`, `presentacion`, `edad_min`, `frecuencias`,
`requiere_dx`, `familia`):

| Columna | Qué es |
|---|---|
| `excluye_dx` | diagnósticos que lo contraindican (CIE-10, expresión regular) |
| `dosis` / `dosis_nino` | dosis por toma en adulto / en menores de 12 años (varias separadas por `;`) |
| `dias` | duraciones admitidas |
| `uso` | `ambulatorio` o `urgencias` (solo se aplica en la atención; no va en la receta de una consulta) |
| `dosis_maxima_dia` | dosis máxima diaria según el CNIS |
| `riesgo_embarazo` | categoría de riesgo en el embarazo (A, B, C, D, X) |
| `fuente` | de dónde sale la fila |

- **Las primeras 4 filas son reglas generales** y se suman a la de cada presentación:
  - AINE contraindicados en infarto, EVC hemorrágico, dengue, úlcera o sangrado digestivo, enfermedad renal crónica
    y embarazo;
  - quinolonas desde los 18 años;
  - insulina solo con diabetes;
  - formas sólidas desde los 6 años.
- **Las otras 187 filas son una por presentación del catálogo**, con su nombre exacto. Las vocales acentuadas se
  escriben como `[áÁ]`, porque en un servidor sin locale (`construir.py --temporal`) `lower()` no baja «Á» ni «Ó»
  («Ácido fólico», «Óxido de zinc»).
- Correcciones que se notan en los datos (carga básica de `main` → carga básica de `rama-edy`):

  | Problema | Antes | Después |
  |---|---|---|
  | Fármacos de urgencias (soluciones, propofol, midazolam, morfina…) recetados para casa de 3 a 30 días | 1,845 renglones | 15 (metilprednisolona en pulsos de 3 días, que es correcto) |
  | Ketorolaco por más de 5 días (CNIS: máximo 4) | 101 | 0 |
  | Antibiótico en faringitis viral, bronquitis, bronquiolitis o dengue | 138 | 0 |
  | AINE con un diagnóstico que lo contraindica | 22 | 0 |
  | Fluticasona/salmeterol con la dosis «1 sobre disuelto en agua» | 206 | 0 |

- Con la columna `dias`, la duración ya no es al azar: antibióticos de 7 a 10 días, analgésicos de 3 a 5 y
  crónicos de 30.

### Tabla `medicamento` (tres columnas nuevas)

| Columna | Tipo | Regla |
|---|---|---|
| `dosis_maxima_dia` | `VARCHAR(60) NOT NULL` | dosis máxima al día según el CNIS 2025 |
| `uso` | `VARCHAR(12) NOT NULL` | `CHECK (uso IN ('ambulatorio', 'urgencias'))` |
| `riesgo_embarazo` | `CHAR(1) NOT NULL` | `CHECK (riesgo_embarazo IN ('A', 'B', 'C', 'D', 'X'))` |

- El zip de catálogos no trae estas columnas. `datos/preparar_datos_zip.py` las toma de la fila propia de cada
  presentación en `datos/reglas/medicamentos.csv`, igual que el estudio toma su `tipo` de su área.
- Si un medicamento del zip no tiene exactamente una fila con su posología, la preparación se detiene con un error.
- Cambió en el modelo v20 (`Desarrollo/diagrama/modelo_v20.py`, de donde salen el `.drawio` y la guía
  `12_guia_relacional_v20.md`), en `sql/06_farmacia.sql` y en los documentos generados (`docs/esquema-relacional.md`,
  `docs/analisis-catalogos.md`).
- Dos valores del CNIS se ajustaron a la categoría de una letra:
  - indometacina: «B/D» (B hasta la semana 30 y D después), se toma la mayor, D;
  - ivermectina: «no se recomienda», se registra C.

### `medicamentos_diagnostico.csv`

Tiene una fila por medicamento de cada clave CIE-10. Manda el prefijo más largo (5, 3 o 1 caracteres), y una clave
sin medicamento significa «sin receta». Si la clave no tiene lista, se usa la de su categoría. Claves agregadas o
corregidas:

| Diagnóstico | Antes (lista de la categoría) | Ahora |
|---|---|---|
| Tuberculosis (A15, A18) | antibióticos al azar | sin receta: lo trata el programa (los antifímicos no están en el catálogo) |
| Sífilis (A51, A53) | antibióticos al azar | bencilpenicilina benzatínica |
| Dengue, chikungunya, zika (A90–A92) | incluía AINE y antibióticos | paracetamol y sales de rehidratación |
| Varicela, sarampión, parotiditis; herpes zóster | lista genérica | sintomático; aciclovir en el zóster |
| Influenza (J10, J11) | lista respiratoria | oseltamivir |
| Faringitis y amigdalitis | J02/J03 siempre con antibiótico | J02.0, J03.0, J02.8 y J03.8 con antibiótico; J02.9 y J03.9 sintomático (GPC IMSS-073-08) |
| Bronquitis aguda (J20) | con amoxicilina/clavulánico | sin antibiótico (GPC IMSS-062-08) |
| Bronquiolitis (J21), neumonía viral (J12) | lista respiratoria | sintomático |
| Impétigo (L01) | incluía ketoconazol | dicloxacilina |
| Parálisis de Bell, Parkinson, glaucoma, catarata, insomnio | lista genérica | prednisona; levodopa/carbidopa; timolol; lubricante; sin fármaco |
| EVC hemorrágico (I60–I62) | antiagregante y ketorolaco | sin antiagregantes ni AINE |
| EVC isquémico, infarto (I63, I21) | lista genérica | antiagregante, estatina, betabloqueador |
| Pancreatitis, úlcera, sangrado digestivo | lista genérica | analgesia y antiemético; inhibidor de bomba |
| Glomerulonefritis (N00) | lista genitourinaria | furosemida y antihipertensivo |
| Hipertensión del embarazo y preeclampsia (O10–O15) | sin antihipertensivo | metildopa, nifedipino, hidralazina |
| Anemia de la enfermedad renal (D63.8) | lista de sangre | eritropoyetina y hierro |

Además, el respaldo por categoría se limpió:
- tamsulosina solo para N40;
- metotrexato solo para M05, M06 y L40;
- eritropoyetina solo para N18 y D63.8;
- la categoría respiratoria ya no trae antibióticos de respaldo.

### `medicamentos_urgencias.csv`

- Lo que se aplica en urgencias:
  - con la categoría vacía, para cualquier diagnóstico;
  - con categoría, los inyectables de esa categoría.
- Se quitaron dos combinaciones sin sentido:
  - furosemida IV en infecciones urinarias;
  - oxitocina para cualquier diagnóstico del embarazo.

### `estudios_diagnostico.csv`

Mismo esquema que los medicamentos. Cambios:
- **Oftalmología:** sin glucosa ni HbA1c de respaldo; solo en la retinopatía (H36).
- **Factores Z:** el respaldo ya no pide mastografía, antígeno prostático ni perfil prenatal para cualquier Z. Esos
  estudios van por su clave (Z12.x, Z34, Z35).
- **Control prenatal (Z34, Z35, O):** se quitó la Beta-hCG.
- **Prueba de embarazo:**
  - confirmación de embarazo (Z32);
  - antes de iniciar un anticonceptivo (Z30);
  - amenorrea (N91) y sangrado uterino anormal (N92);
  - respaldo genitourinario (la regla de sexo y edad de `estudios.csv` ya filtra a los hombres).
- **Tuberculosis:** baciloscopía y radiografía de tórax.
- **Sífilis:** VDRL y VIH.
- **Dengue:** biometría y pruebas de función hepática.

### `especialidad_diagnostico.csv`

Se agregaron las especialidades que existen en el catálogo de áreas (zip v18) y no se usaban:

| Categoría | Especialidades agregadas |
|---|---|
| Genitourinario | Urología |
| Endocrinas | Endocrinología |
| Sistema nervioso | Neurología (y Neurocirugía en hospital) |
| Trastornos mentales | Psiquiatría y Psicología Clínica |
| Neoplasias | Oncología Médica y Oncología Quirúrgica |
| Digestivo | Gastroenterología |
| Oído | Otorrinolaringología |
| Infecciosas | Infectología |
| Sangre | Hematología |
| Osteomuscular | Reumatología |
| Respiratorio (hospital) | Neumología |

La primera área de cada categoría es la preferida.

### `diagnosticos_edad.csv` (28 reglas nuevas)

Estos diagnósticos se generaban a edades imposibles:

| Diagnóstico | Antes | Ahora |
|---|---|---|
| Polineuropatía alcohólica (G62.1) | desde 0 años | 18+ |
| Consumo de tabaco, cannabis o varias sustancias (F17.2, F12.1, F19.1) | desde 0 años | 12+ |
| Deterioro cognitivo leve (F06.7) | desde 0 años | 50+ |
| Glaucoma de ángulo abierto (H40.1) | desde 0 años | 40+ |
| Estenosis aórtica degenerativa (I35.0) | desde 0 años | 60+ |
| Enfermedad arterial periférica (I70.2, I73.9) | desde 0 años | 40+ |
| EPOC (J44), osteoartrosis (M15–M17) | desde 0 años | 40+ |
| Úlceras varicosa y por presión, hígado graso, mastopatía, cistocele, anemia renal, cortipatía por ruido… | desde 0 años | edades propias |
| Diagnósticos «de la infancia», «infantil» o «pediátrica» (F91.9, F80.9, G40.0, L20.8, D50.9, H66.0, H10.1) | hasta 75–90 años | 0 a 15 años |
| «Hipertensión sistólica aislada del adulto mayor» | desde 22 años | 60+ |
| Posoperatorios (tiroidectomía, RTUP, cirugía de catarata…) | desde 0 años | edad propia de la cirugía |

### `diagnosticos_sexo.csv` (nuevo)

- Las cuatro expresiones de `plantilla.py` (`_SOLO_MUJER`, `_SOLO_HOMBRE`, `_TEXTO_MUJER`, `_TEXTO_HOMBRE`) pasan
  a este CSV.
- Se agregaron dos reglas:
  - mastalgia cíclica (N64.4) solo en mujeres;
  - hemofilias A y B (D66, D67) solo en hombres, porque están ligadas al cromosoma X.
- La revisión ahora detecta un diagnóstico de un solo sexo en una persona del otro. Antes no se revisaba.

### `padecimientos.csv`

- La columna nueva `fuente` dice de dónde sale cada fila.
- Diabetes tipo 2, hipertensión y dislipidemia tienen ahora la prevalencia de diagnóstico médico previo de la
  ENSANUT Continua 2023 (cuadro 6.10.1):
  - diabetes 40–59: 16 % → 13.5 %;
  - hipertensión 60+: 42 % → 40 %.
- **Los otros 22 padecimientos quedan marcados «sin fuente oficial; pendiente».**
  - La ENSANUT no los mide.
  - No se inventó un valor: se dejó el del generador y se dice que no tiene fuente.
- **Obesidad y cardiopatía isquémica se dejaron igual, con la razón:**
  - la ENSANUT mide la obesidad (38.9 % en adultos), no el diagnóstico registrado;
  - la ENSANUT agrupa toda la enfermedad cardiovascular.

## Qué se cambió en el proyecto (rama `rama-edy`)

- **`datos/plantilla.py`:**
  - se quitaron las listas por ID y las expresiones de sexo;
  - `regla_diagnostico()` lee `diagnosticos_sexo.csv`.
- **`datos/generar_datos_inventados.py`:**
  - `preparar_listas()` traduce los CSV nuevos de nombres a IDs;
  - la receta usa la dosis, la frecuencia y los días de `medicamentos.csv`;
  - descarta lo contraindicado (`excluye_dx`) y no pone en la receta de una consulta lo que es solo de urgencias;
  - si un CSV nombra un medicamento, estudio o área que no está en el catálogo, se detiene con un error claro.
- **`datos/preparar_datos_zip.py`, `sql/06_farmacia.sql`, modelo v20:** las tres columnas nuevas de `medicamento`.
- **`datos/csv_basica/`:** regenerada con el generador nuevo.
- **`sql/13_revision.sql`: tres revisiones nuevas en `fn_revisar_clinica()`:**
  - «Medicamento recetado con un diagnóstico que lo contraindica»;
  - «Medicamento con una dosis o una duración fuera de su posología»;
  - «Diagnóstico de un solo sexo en una persona del otro».
- **`datos/reglas/README.md`:** describe los archivos nuevos.
- **No se tocaron archivos de otros puntos:**
  - punto 3: `estudios.csv`, `plantillas_gabinete.csv`;
  - punto 5: signos vitales, crecimiento, obesidad, triage.

## Pendientes (no se pudieron resolver con fuentes oficiales)

1. **Medicamentos que no están en el Cuadro Básico IMSS 2019** del zip:
   - cefalexina, ivermectina, dapagliflozina, sitagliptina, eritropoyetina, complejo B y otros;
   - glimepirida, linagliptina y empagliflozina sí están en el CNIS 2025;
   - ver `09_reunion_08_dic.md` § 2.6;
   - decidir si se quedan en el catálogo es del equipo del zip.
2. **Antifímicos:** no hay en el catálogo de medicamentos, así que la tuberculosis queda sin receta.
3. **Cáncer de testículo:** faltan AFP y DHL en el catálogo de estudios.
4. **Prevalencias sin fuente:** 22 padecimientos de `padecimientos.csv`. Posible fuente: Anuarios de Morbilidad de
   la DGE.
5. **Diagnósticos sin lista propia:** siguen usando la lista de su categoría, ya depurada. Completar las 1,004
   claves una por una sería otro trabajo.
6. **Dosis por peso:** no se calculan; el generador no maneja el peso al recetar. En niños se usa `dosis_nino`.

## Fuentes

- **Compendio Nacional de Insumos para la Salud (CNIS) 2025**, DOF 26/04/2025. Posología, dosis máximas y riesgo
  en el embarazo. https://dof.gob.mx/2025/SALUD/SALUD_260425.pdf
  - Actualizaciones:
    - 10/03/2026: https://www.dof.gob.mx/nota_detalle.php?codigo=5781836&fecha=10%2F03%2F2026
    - 11/06/2026: https://dof.gob.mx/nota_detalle.php?codigo=5790296&fecha=11%2F06%2F2026
    - 19/08/2026: https://dof.gob.mx/nota_detalle.php?codigo=5796643&fecha=19%2F08%2F2026
- **ENSANUT Continua 2023**, informe de resultados nacionales (INSP, 2024), cuadros 6.10.1, 7.2.1, 8.1.1 y 9.1.11.
  No hay una ENSANUT con datos de 2026 publicada.
  https://ensanut.insp.mx/encuestas/ensanutcontinua2023/doctos/informes/ensanut_23_112024.pdf
- **IMSS. GPC IMSS-062-08**, *Bronquitis aguda*. https://www.imss.gob.mx/sites/all/statics/guiasclinicas/062GRR.pdf
- **IMSS. GPC IMSS-073-08**, *Faringoamigdalitis aguda*.
  https://dcs.uqroo.mx/paginas/guiasclinicas/gpc/docs/IMSS-073-08-RR.pdf
- **Miranda-Novales MG.** Rev Mex Pediatr 2025 (uso de antibióticos en infecciones respiratorias).
  https://www.medigraphic.com/pdfs/pediat/sp-2025/sp253a.pdf
- **Catálogo de áreas médicas y de medicamentos del zip v18** (`Catalogos_BD_IMSS_v18`).
- **Revisión detallada con la evidencia de cada hallazgo:** `Desarrollo/13_revision_clinica.md` y
  `13_revision_clinica.csv` (148 hallazgos).

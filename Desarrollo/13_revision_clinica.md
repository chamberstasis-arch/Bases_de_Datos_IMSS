# Revisión clínica de las reglas del generador

Fecha: 10 de diciembre de 2026. Alcance: lo que usa el generador (`datos/plantilla.py`, `datos/reglas/*.csv` y
`datos/generar_datos_inventados.py`), revisado contra los datos que produjo en la base (carga básica, 5,000
derechohabientes, 21,286 renglones de receta) y contra fuentes oficiales. **Solo es reporte: no se cambió nada.**

> Esta revisión la hizo un asistente con las fuentes citadas al final; no la hizo personal de salud. Antes de
> darla por buena conviene que la lea alguien del área clínica.

## Fuentes y su vigencia

| Tema | Fuente | Vigencia |
|---|---|---|
| Posología, edades y riesgo en el embarazo | Compendio Nacional de Insumos para la Salud (CNIS), versión 2025, DOF 26/04/2025 | Vigente; tiene actualizaciones en 2025 y 2026 (la última que se encontró es del 19/08/2026) que agregan insumos, pero no se revisaron una por una |
| Prevalencia de padecimientos crónicos | ENSANUT Continua 2023, informe de resultados nacionales (cuadros 6.10.1, 7.2.1, 8.1.1 y 9.1.11) | Es el informe nacional completo más reciente que se encontró; **no hay datos levantados en 2026**. De la ronda 2024 solo aparecieron artículos sueltos |
| Tratamiento por diagnóstico | GPC IMSS-062-08 (infección respiratoria aguda), IMSS-073-08 (faringoamigdalitis) y Miranda-Novales, Rev Mex Pediatr 2025 | Guías de 2008 actualizadas en 2016; el artículo es de 2025 |
| Resto de los criterios clínicos (dengue, sífilis, parálisis de Bell, EVC hemorrágico, preeclampsia) | Criterio clínico general | **Falta citar la GPC de cada uno** |

## Resumen

| # | Punto revisado | Estado | Lo más grave |
|---|---|---|---|
| 1 | Medicamentos y estudios por diagnóstico | Bien por clave CIE-10; **mal por categoría** | La lista de respaldo por categoría receta cualquier fármaco del grupo: tuberculosis con albendazol, sífilis sin penicilina, catarata con timolol |
| 2 | Urgencias | **Mal** | Propofol, midazolam, morfina y soluciones IV salen en recetas «cada 12 horas por 30 días» |
| 3 | Posología (`medicamentos.csv`) | **Mal** | La frecuencia se sortea; el 18 % de las recetas de 30 fármacos revisados rebasa la dosis máxima del CNIS |
| 4 | Edad y sexo de los diagnósticos | Regular | Polineuropatía alcohólica a los 0 años, «epilepsia benigna de la infancia» a los 90, mastalgia en hombres |
| 5 | Frecuencia de crónicos (`padecimientos.csv`) | **Bien** en diabetes, hipertensión y colesterol | Diabetes en jóvenes (15-39 años) al doble de la ENSANUT; obesidad por debajo |
| 6 | Especialidad por categoría | Incompleta | Faltan Urología, Endocrinología, Neurología, Psiquiatría, Oncología, Gastroenterología y ORL |

---

## 1. Medicamentos y estudios por diagnóstico

### Lo que está bien

`MEDICAMENTOS_POR_CLAVE` y `ESTUDIOS_POR_CLAVE` (`plantilla.py:284` y `:302`) cubren unas 60 claves y son
razonables: diabetes 2 (metformina, sulfonilureas, iDPP-4, iSGLT2, insulinas), hipertensión, dislipidemia, asma,
EPOC, cardiopatía isquémica, insuficiencia cardiaca, epilepsia, depresión, hipotiroidismo, gota, artritis
reumatoide, control prenatal (ácido fólico y hierro). Los estudios también: HbA1c, perfil de lípidos y
microalbuminuria en diabetes; espirometría en asma y EPOC; EEG en epilepsia; perfil prenatal en el embarazo.

### Problema 1.1: la lista por categoría receta sin relación con el diagnóstico (grave)

Cuando la clave no está en `MEDICAMENTOS_POR_CLAVE`, el generador toma `MEDICAMENTOS_POR_CATEGORIA`
(`plantilla.py:261`), y ahí cualquier fármaco del grupo sirve para cualquier diagnóstico del grupo. En la base:

| Diagnóstico | Lo que recetó el generador | Lo esperado |
|---|---|---|
| A15 Tuberculosis | albendazol, oseltamivir, fluconazol, amoxicilina | antifímicos (HRZE); **no están en el catálogo** |
| A51/A53 Sífilis | albendazol, aciclovir, oseltamivir | bencilpenicilina benzatínica (sí está en el catálogo, id 27) |
| A90/A91 Dengue | amoxicilina, aciclovir, albendazol, ivermectina | solo paracetamol e hidratación; sin antibióticos |
| B01 Varicela, B05 Sarampión, B26 Parotiditis | imipenem, meropenem, cefotaxima, albendazol | sintomático (aciclovir en casos seleccionados) |
| J10/J11 Influenza | amoxicilina, ceftriaxona; **nunca oseltamivir** | oseltamivir (el CNIS lo indica para influenza A y B) |
| G51 Parálisis de Bell | levodopa, fenitoína, valproato | prednisona |
| G20 Parkinson | fenitoína, levetiracetam; **nunca levodopa** | levodopa/carbidopa |
| F51 Insomnio | haloperidol, risperidona | — |
| H25 Catarata | timolol | el CNIS indica el timolol para glaucoma e hipertensión ocular |
| H40.2 Glaucoma de ángulo cerrado | tamsulosina, ácido acetilsalicílico | — |
| I61 EVC hemorrágico | **ácido acetilsalicílico y ketorolaco** | antiagregantes y AINE contraindicados |
| I21 Infarto | diclofenaco, warfarina, nifedipino | AINE contraindicado tras un infarto |
| K85 Pancreatitis | mesalazina, loperamida, senósidos, psyllium | — |
| N00 Glomerulonefritis | tamsulosina, nitrofurantoína | — |
| O10-O14 Hipertensión en el embarazo y preeclampsia | ácido fólico y hierro; **ningún antihipertensivo** | metildopa (el CNIS la indica para hipertensión en el embarazo), nifedipino, hidralazina; sulfato de magnesio en preeclampsia grave |

**Sugerencia:** agregar claves a `MEDICAMENTOS_POR_CLAVE` para estos diagnósticos, y que lo que no tenga clave
reciba solo sintomáticos (paracetamol o nada) en vez de la lista completa de la categoría.

### Problema 1.2: la clave de 3 caracteres no distingue viral de bacteriano

`por_clave` busca el prefijo más largo (`plantilla.py:314`), pero las listas usan 3 caracteres. Por eso
**J02.9 «Faringitis aguda viral»** recibe amoxicilina, azitromicina y penicilina benzatínica, igual que la
estreptocócica (J02.0). Pasa lo mismo con **J20 bronquitis aguda** (amoxicilina/clavulánico) y con
**J21 bronquiolitis** (amoxicilina, dextrometorfano, beclometasona). Las guías del IMSS y la revisión de 2025
piden no dar antibiótico en faringitis no estreptocócica, bronquitis aguda ni bronquiolitis.

**Sugerencia:** claves de 5 caracteres para J02.0 y J03.0 (con antibiótico) y J02.9, J03.9 (sintomático); quitar
el antibiótico de J20 y J21.

### Problema 1.3: listas por categoría con fármacos fuera de lugar

- `Enfermedades del sistema genitourinario` incluye **tamsulosina**, que acabó recetada a niños de 6 a 11 años.
- `Enfermedades de la piel` y la clave L01 (impétigo) incluyen **ketoconazol crema**, un antifúngico.
- `Neoplasias` incluye metotrexato para cualquier cáncer.
- `Enfermedades de la sangre` incluye eritropoyetina para cualquier anemia; salió en menores de 2 años.

### Problema 1.4: estudios por categoría

- `Enfermedades del ojo` pide **glucosa y HbA1c** para cualquier padecimiento ocular (conjuntivitis, orzuelo).
- `Factores que influyen` mezcla mastografía, APE y perfil prenatal para cualquier código Z (curaciones, retiro
  de puntos); los filtros de sexo y edad evitan lo imposible, pero no lo absurdo.
- Z34/Z35 y los códigos O piden Beta-hCG y prueba de embarazo cuando el embarazo ya está confirmado.
- C62 (cáncer de testículo) no pide AFP ni DHL; **no están en el catálogo de estudios**.

## 2. Urgencias

`URGENCIAS_MEDICAMENTOS` y `URGENCIAS_INYECTABLES` (`plantilla.py:322` y `:324`) tienen fármacos adecuados para
urgencias, pero **se escriben en la receta como si fueran tratamiento de casa**:

| Fármaco | Lo que se generó | CNIS 2025 |
|---|---|---|
| Propofol (anestésico) | 1 ampolleta cada 8-24 h, 5 a 30 días | inducción y mantenimiento en infusión, en quirófano |
| Midazolam, diazepam IV | cada 8-24 h hasta 30 días | dosis única o premedicación |
| Morfina | cada 8-24 h hasta 30 días | 5-20 mg cada 4 h según respuesta |
| Cloruro de sodio, Hartmann, glucosa 5 % | «1 ampolleta» (son bolsas de 500 a 1,000 mL) hasta 30 días | — |
| Oxitocina, sulfato de magnesio, epinefrina, atropina | cada 8-24 h, 5 a 30 días | según respuesta, en el momento |
| Ketorolaco inyectable | 3 a 7 días | **no exceder 4 días** (niños: 2 días) |

**Sugerencia:** que lo de urgencias se registre como aplicado en la atención (dosis única, 1 día), no como receta
para surtir; o que la receta de urgencias excluya anestésicos y soluciones.

## 3. Posología (`datos/reglas/medicamentos.csv`)

El CSV tiene 10 reglas. Para el resto, `frecuencia_y_dias` (`generar_datos_inventados.py:1707`) **sortea** la
frecuencia entre «cada 8, 12 o 24 horas, por la noche, en ayunas», y `dosis` (`:1677`) entre ½, 1 o 2 tabletas.
Así salen combinaciones que el CNIS 2025 no admite.

### 3.1 Dosis diaria por encima del máximo

Se calculó la dosis diaria de cada renglón (unidades × tomas × concentración) en 30 fármacos con máximo claro en
el CNIS. **957 de 5,417 renglones (18 %) lo rebasan.**

| Fármaco | Máximo diario (CNIS 2025) | % de recetas que lo rebasan | Máximo generado |
|---|---|---|---|
| Diclofenaco 100 mg LP | 200 mg (cada 24 h) | 49 % | 800 mg |
| Loratadina 10 mg | 10 mg | 46 % | 60 mg |
| Montelukast 10 mg | 10 mg | 42 % | 60 mg |
| Dapagliflozina 10 mg | 10 mg | 41 % | 60 mg |
| Pantoprazol 40 mg | 40 mg | 40 % | 240 mg |
| Linagliptina 5 mg | 5 mg | 37 % | 30 mg |
| Clopidogrel 75 mg | 75 mg | 35 % | 300 mg |
| Ibuprofeno 400 mg | 1,200 mg | 34 % | 3,200 mg |
| Ezetimiba 10 mg | 10 mg | 34 % | 60 mg |
| Tamsulosina 0.4 mg | 0.4 mg | 33 % | 1.2 mg |
| Sitagliptina 100 mg | 100 mg | 31 % | 600 mg |
| Acenocumarol 4 mg | 8 mg (mantenimiento) | 22 % | 24 mg |
| Alopurinol 300 mg | 800 mg | 19 % | 1,800 mg |
| Naproxeno | 1,500 mg | 16 % | 4,000 mg |
| Warfarina 5 mg | 10 mg (mantenimiento) | 16 % | 30 mg |
| Metformina 850 mg | 2,550 mg | 2 % | 5,100 mg |

Los anticoagulantes (warfarina y acenocumarol) a dosis triple son el caso más delicado.

### 3.2 Frecuencia y duración que no corresponden

| Fármaco | Lo que se generó | CNIS 2025 |
|---|---|---|
| Bencilpenicilina benzatínica | cada 6-12 h, 5 a 14 días | **dosis única**; no repetir antes de 21 días |
| Albendazol | cada 8-24 h hasta 30 días | dosis única o 3 días |
| Ivermectina | cada 8-24 h hasta 30 días | dosis única (repetible a los 7 días) |
| Azitromicina | 7 a 30 días | 500 mg cada 24 h (esquemas de 3 a 5 días) |
| Oseltamivir | 5 a 30 días | 5 días |
| Insulina glargina | cada 8 o 12 h | una vez al día |
| Eritropoyetina | cada 8-24 h | 1 a 3 veces por semana |
| Isosorbida sublingual 5 mg | cada 8-24 h, 5 a 30 días | en la crisis: repetir cada 5-15 min, máximo 3 dosis |
| Losartán, telmisartán, amlodipino, estatinas, iSGLT2, iDPP-4, IBP | cada 8 h, «en ayunas» o «por la noche» al azar | una vez al día |

### 3.3 Error de código

**Fluticasona/salmeterol polvo para inhalación** sale con la dosis «1 sobre disuelto en agua» (197 renglones).
`dosis()` revisa `'polvo'` antes que `'inhalación'` (`generar_datos_inventados.py:1687`). Lo correcto (CNIS):
1 inhalación cada 12 horas.

### 3.4 Edades mínimas que faltan (CNIS 2025)

La regla general del CSV (tabletas desde los 6 años) no basta. Se encontró en la base:

| Fármaco | Edad mínima (CNIS) | Recetas por debajo |
|---|---|---|
| Dextrometorfano jarabe | 6 años | 45 en menores de 6 (20 en menores de 2) |
| Loratadina jarabe | 2 años | 28 en menores de 2 |
| Beclometasona aerosol | 6 años | 64 en menores de 6 |
| Hidróxido de aluminio y magnesio | 6 años | 67 en menores de 6 |
| Timolol oftálmico | 12 años | 12 en menores de 12 |
| Tramadol | 14 años (el CSV dice 12) | recetas a los 12 y 13 años |
| Tamsulosina | uso en adultos | 4 recetas a niños de 6 a 11 años |
| Butilhioscina tableta | 12 años | permitida desde los 6 por la regla general |
| Loperamida | 8 años | permitida desde los 6 por la regla general |

Las dosis pediátricas (½ tableta o 2.5 a 7.5 mL) se sortean sin peso ni edad. El CNIS da casi todas por kg, así
que en este modelo solo se pueden aproximar por grupo de edad.

### 3.5 Riesgo en el embarazo

El CNIS marca la categoría de riesgo de cada fármaco (por ejemplo: X para atorvastatina, warfarina, ibuprofeno y
albendazol; D para IECA, ARA-II y metformina). El generador no la usa. No se midió cuántas recetas caen en
embarazadas porque la base no marca el periodo del embarazo; queda pendiente.

## 4. Edad y sexo de los diagnósticos

`diagnosticos_edad.csv` tiene 74 reglas, y `_rango_edad` (`plantilla.py:398`) completa otras por prefijo. Todo lo
demás va de 0 a 120 años. Edades y sexos encontrados en la base que no son plausibles:

**Edad mínima demasiado baja**

| Diagnóstico | Edad más baja generada | Mínimo razonable |
|---|---|---|
| G62.1 Polineuropatía alcohólica | 0 | adulto |
| F19.1 Consumo de sustancias / F17.2 Tabaquismo / F12.1 Cannabis | 0 / 2 / 3 | 12-15 |
| F06.7 Deterioro cognitivo leve | 5 | adulto mayor |
| H83.3 Cortipatía por ruido industrial | 2 | edad laboral (15+) |
| H40.1 Glaucoma primario de ángulo abierto | 0 | 40+ (el congénito es Q15) |
| I35.0 Estenosis aórtica **degenerativa** | 16 | 60+ |
| I10 Hipertensión sistólica aislada **del adulto mayor** | 22 | 60+ |
| J44 EPOC | 25 | 40+ (el propio `padecimientos.csv` dice 45) |
| M15-M17 Osteoartrosis | 25 | 40 (el propio `padecimientos.csv` dice 40) |
| I70.2 / I73.9 Enfermedad arterial periférica | 15-16 | 40+ |
| L97 Úlcera varicosa, L89 úlcera por presión | 0-1 | adulto o paciente encamado |
| K76.0 Hígado graso | 0 | 5+ |
| N60.1 Mastopatía fibroquística | 9 | 15+ |
| N81.1 Cistocele | 13 | adulta, posparto |
| S72 Fractura de cadera o fémur | 0 | la de cadera es sobre todo de mayores de 60 |
| Z98.8 Posoperatorio de tiroidectomía, quiste pilonidal o artroscopía | 0 | adolescente o adulto |
| Z51.1 Quimioterapia | 0 | inconsistente con los cánceres (C), que piden 30+ |
| D63.8 Anemia en enfermedad renal crónica | 3 | inconsistente con N18 (25+) |

**Dice «infantil» o «pediátrico» y sale en adultos**

F91.9 «Trastorno de la conducta en la infancia» (27 a 89 años), F80.9 «del lenguaje en la infancia» (hasta 71),
G40.0 «Epilepsia focal benigna de la infancia» (21 a 90), L20.8 «Eccema flexural infantil» (hasta 75),
D50.9 «Anemia ferropénica infantil» (hasta 75), H66.0 «Otitis media… pediátrica» (13 a 77),
H10.1 «Conjuntivitis vernal pediátrica» (hasta 46). **Sugerencia:** una regla por texto en `diagnosticos_edad.csv`
(`infancia|infantil|pediátric` → 0 a 15).

**Sexo**

- N64.4 «Mastalgia cíclica» sale en hombres: `_TEXTO_MUJER` busca «mama», y el texto no lo contiene.
- D66 Hemofilia A y D67 Hemofilia B salen en mujeres; son ligadas al X, casi exclusivas de hombres.
- Las reglas de sexo (`_SOLO_MUJER`, `_SOLO_HOMBRE`, `plantilla.py:385`) son expresiones en el código y no un CSV.
  Contradice la regla del propio `datos/reglas/README.md` («para cambiar un criterio se edita el CSV»).

## 5. Frecuencia de padecimientos crónicos (`padecimientos.csv`)

Comparación contra la ENSANUT Continua 2023, cuadro 6.10.1 (diagnóstico médico previo, adultos de 20 años o más).
Los grupos de edad no coinciden exactamente: la ENSANUT usa 20-39 y el CSV usa 15-39.

| Padecimiento | Grupo | CSV | ENSANUT 2023 | Valoración |
|---|---|---|---|---|
| Diabetes tipo 2 | 15/20-39 | 3 % | 1.7 % | **alta, casi el doble** |
| | 40-59 | 16 % | 13.5 % | algo alta |
| | 60+ | 27 % | 27.6 % | bien |
| Hipertensión | 15/20-39 | 5 % | 5.4 % | bien |
| | 40-59 | 22 % | 19.9 % | bien |
| | 60+ | 42 % | 40.0 % | bien |
| Hipercolesterolemia* | 20-39 | 6 % | 6.9 % | bien |
| | 40-59 | 18 % | 19.2 % | bien |
| | 60+ | 22 % | 24.4 % | bien |
| Enfermedad cardiovascular** | 20-39 / 40-59 / 60+ | 0 / 2.5 / 11 % | 2.7 / 5.0 / 7.3 % | razonable |

\* La ENSANUT reporta 17.9 / 36.9 / 38.9 % entre quienes **se hicieron la prueba**; aquí está recalculado sobre
toda la población del grupo, que es lo comparable con el CSV.
\** Suma de cardiopatía isquémica e insuficiencia cardiaca del CSV.

**Obesidad** (ENSANUT 2023, medida, no diagnosticada): 38.9 % en adultos (cuadro 9.1.11), 16.7 % de 12 a 19
años (8.1.1) y de 12.7 % a 23.9 % de 5 a 11 años según la localidad (7.2.1). El CSV usa 8 % en menores de 15 y
18-24 % en adultos. Es razonable si representa obesidad **diagnosticada** en el expediente, pero conviene
escribirlo en el CSV.

**Sin fuente nacional en la ENSANUT:** asma, EPOC, epilepsia, hipotiroidismo, artritis reumatoide, migraña,
psoriasis, gota, hiperplasia prostática, cirrosis y fibrilación auricular. La ENSANUT 2023 mide «sintomatología
depresiva» (14.9 % de adultos), no el diagnóstico de depresión, y su «enfermedad renal» (20.7 %) incluye
cálculos e infecciones, así que no sirve para la enfermedad renal crónica (N18). Para esas filas hace falta otra
fuente (Anuarios de morbilidad de la DGE o estudios publicados); quedan pendientes.

**Sugerencia:** agregar al CSV una columna `fuente` con la referencia de cada fila.

## 6. Especialidad que atiende cada categoría

`AREA_ESPECIALIDAD` y `AREA_HOSPITAL` (`plantilla.py:366` y `:372`) solo usan 9 de las especialidades del
catálogo. Lo que no está en la tabla va a Medicina Interna (12), y a Pediatría (14) en menores de 16.

| Categoría | Hoy | Falta en el catálogo de áreas |
|---|---|---|
| Genitourinario | Nefrología, Ginecología, Medicina Interna | **Urología (35)**: hiperplasia prostática, litiasis, prostatitis |
| Endocrinas | Medicina Interna | **Endocrinología (28)** |
| Sistema nervioso | Medicina Interna (no está en la tabla) | **Neurología (23)** |
| Trastornos mentales | Medicina Interna (no está en la tabla) | **Psiquiatría (38)**, Psicología (39) |
| Neoplasias | Cirugía General, Medicina Interna | **Oncología Médica (20)** y Quirúrgica (21) |
| Digestivo | Medicina Interna (no está en la tabla) | **Gastroenterología (27)** |
| Oído | Medicina Interna (no está en la tabla) | **Otorrinolaringología (34)** |
| Infecciosas | Medicina Interna (no está en la tabla) | Infectología (31) |
| Sangre | Medicina Interna (no está en la tabla) | Hematología (30) |
| Osteomuscular | Traumatología, Medicina Interna | Reumatología (29) para M05/M06/M32 |

Hay que confirmar que cada unidad tenga el área antes de elegirla; el generador ya lo filtra con `ops`.

---

## Pendientes

1. Citar la GPC específica de dengue, sífilis, parálisis de Bell, EVC hemorrágico y preeclampsia.
2. Fuente de prevalencia para las filas de `padecimientos.csv` que la ENSANUT no cubre.
3. Revisar que las presentaciones del catálogo (`medicamento.csv`) existan en el CNIS 2025 y sus actualizaciones
   de 2026. Algunas no se encontraron igual: ketorolaco en tableta, dextrometorfano 300 mg/100 mL (el CNIS trae
   200 mg/100 mL) y beclometasona 250 µg (el CNIS trae 50 µg). Es un indicio, no está verificado a fondo.
4. Recetas en embarazadas con fármacos de riesgo D o X.
5. Validación por personal de salud.

## Referencias

- Consejo de Salubridad General. *Compendio Nacional de Insumos para la Salud, versión 2025*. DOF, 26/04/2025.
  https://dof.gob.mx/2025/SALUD/SALUD_260425.pdf
- Actualizaciones del CNIS en el DOF: 10/03/2026 (https://www.dof.gob.mx/nota_detalle.php?codigo=5781836&fecha=10%2F03%2F2026),
  11/06/2026 (https://dof.gob.mx/nota_detalle.php?codigo=5790296&fecha=11%2F06%2F2026),
  19/08/2026 (https://dof.gob.mx/nota_detalle.php?codigo=5796643&fecha=19%2F08%2F2026).
- INSP. *Encuesta Nacional de Salud y Nutrición Continua 2023. Resultados nacionales*.
  https://ensanut.insp.mx/encuestas/ensanutcontinua2023/doctos/informes/ensanut_23_112024.pdf
- IMSS. GPC IMSS-062-08, *Infección aguda de vías respiratorias superiores en pacientes de 3 meses a 18 años*.
  https://www.imss.gob.mx/sites/all/statics/guiasclinicas/062GRR.pdf
- IMSS. GPC IMSS-073-08, *Faringoamigdalitis aguda*. https://dcs.uqroo.mx/paginas/guiasclinicas/gpc/docs/IMSS-073-08-RR.pdf
- Miranda-Novales MG. Rev Mex Pediatr 2025. https://www.medigraphic.com/pdfs/pediat/sp-2025/sp253a.pdf

## Cómo se obtuvieron las cifras

Consultas sobre la base construida con la carga básica (`docker compose up`): `detalle_receta` unido a
`medicamento`, `receta`, `nota_medica`, `expediente` y `derechohabiente`, con la edad calculada a la fecha de la
nota o de la receta. La dosis diaria se calculó como unidades por toma (½, 1 o 2) × tomas por día (24 / horas;
1 para «cada 24 horas», «por la noche» y «en ayunas») × concentración de la presentación. Las fichas del CNIS se
extrajeron del PDF del DOF.

## Después de integrar las reglas (10 de diciembre de 2026)

Se construyó la base con la carga básica sobre PostgreSQL 18.7 y se contó cada «Mal» de esta revisión con consultas
(`13_verificacion_clinica.sql`, que se puede volver a correr). Las reglas nuevas ya hacen su efecto en lo que cierra la
base; lo que sigue mal depende del generador y se retoma en su rehechura (fase 5 de la integración).

| Hallazgo | Resultado en la carga básica | Estado |
|---|---|---|
| 2. Fármacos de urgencias en recetas para casa | 40 de 187 medicamentos tienen `uso = 'urgencias'`; sus 1,857 renglones están todos en citas de urgencia, de 1 a 3 días | Corregido |
| 3. Dosis diaria sobre el máximo del CNIS | De 11,957 renglones con tope en mg o g, 0 lo rebasan. Los topes por kg (valproato, enoxaparina) no se evalúan sin peso del paciente | Corregido |
| 3. Frecuencia o duración fuera de la posología | La revisión «dosis o duración fuera de su posología» y la de frecuencia dan 0 | Corregido |
| 4. Diagnósticos fuera de edad o de sexo | Las revisiones de edad y de sexo dan 0. Los diagnósticos «infantiles» vistos en adultos son parálisis cerebral infantil (G80.9, 33 a 82 años), que es de por vida y es correcto | Corregido |
| 1. EVC hemorrágico e infarto con AINE o ácido acetilsalicílico | 0 recetas con lo contraindicado | Corregido |
| 1. Tuberculosis (A15) | 16 renglones, ninguno antifímico: el catálogo de medicamentos no los trae | Pendiente: entran con los medicamentos que piden los diagnósticos del catálogo (fase 3) |
| 1. Dengue (A90, A91) y varicela, sarampión, parotiditis (B01, B05, B26) | 9 de 43 renglones del dengue con antibiótico o AINE; 2 de 41 de B01, B05, B26 con carbapenémico (75 en el millón) | Corregido el 10 de diciembre: solo su propia lista (`SOLO_SU_LISTA`), sin los de urgencias ni los de su categoría; `sql/35` lo exige. La erradicación de *H. pylori* (K25, K26, K29.5) también: el esquema completo o ningún antibiótico |
| 6. Especialidades | Las consultas de especialidad siguen en 9 de las 41 áreas de consulta externa y hospitalización. `especialidad_diagnostico.csv` ya nombra Urología, Endocrinología, Neurología, Psiquiatría, Oncología, Gastroenterología y Otorrinolaringología, pero el generador solo crea consultorios en sus 9 áreas | Pendiente: fase 5 |

Las 123 verificaciones de consistencia dan 0 violaciones, y las 172 pruebas de reglas pasan (6 más que antes: tres
`CHECK` de `medicamento` y tres revisiones clínicas nuevas).

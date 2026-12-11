# Preparación de datos para H2 y H3 (11 de diciembre)

Archivos listos para los pasos H2 y H3 de `plan_por_etapas.md` (§10.2, §10.5 y §16). **No se ejecutó ninguna ruta, no se usó Postgres ni el generador, y no se tocó nada fuera de esta carpeta**: sin `sql/`, `datos/` ni el generador. Nada está en `datos/`: cuando se ejecute H3, la depuración tomará estos archivos como fuente (`datos/fuentes/`) y los registrará en `inventario.csv`.

| Archivo | Qué trae | Filas |
|---|---|---|
| `medicamento_via.csv` | vía principal de cada sustancia con presentación inyectable o parenteral vigente | 449 |
| `vias_por_forma.csv` | cómo se deduce la vía de cada forma no inyectable y cuántas claves caen en cada forma y vía | 35 (2334 claves) |
| `claves_17.csv` | clave buscada para los 17 medicamentos del proyecto que el zip no empareja | 17 |
| `medicamentos_nivel_187.csv` | nivel (1 o 2) de cada uno de los 187 | 187 |

Los cuatro CSV son UTF-8, con coma, comillas solo donde hacen falta y fin de línea `\n`. Se generaron con scripts en la carpeta temporal de la sesión (no se guardaron en el repositorio); el zip se descomprimió fuera del repositorio.

## 1. Universo

Filtro de D7 sobre `medicamento_catalogo_completo.csv`: `en_cnis_2025 = S` y grupo distinto de 22 (vacunas, toxoides, inmunoglobulinas y antitoxinas, tal como lo define el plan). Resultado: **2,334 claves, 1,051 sustancias, 1,872 claves sin envase**, las mismas cifras del plan.

- **Inyectables y parenterales:** 933 claves de 449 sustancias. El plan hablaba de 856 claves y 429 sustancias; la diferencia es de criterio. Con la palabra «inyectable» (sin contar «agua inyectable», que es excipiente de las soluciones de diálisis) salen 867 claves y 430 sustancias, y otras 66 claves son parenterales aunque su texto dice «frasco ámpula», «pluma precargada», «jeringa prellenada» o «cartucho» sin esa palabra (vincristina, adalimumab, factores de coagulación, selladores de fibrina…). Se incluyeron todas: sin vía no se puede cargar una clave parenteral. 48 de ellas ya son medicamentos del proyecto (el plan decía 48).
- **No inyectables:** 1401 claves; todas tienen forma y vía (0 sin vía).

## 2. `medicamento_via.csv` (inyectables)

Columnas: `sustancia` (tal como está en el zip), `via`, `confianza` (`alta` o `revisar`), `nota`. Vías usadas, de las que ya admite la CHECK de `sql/06_farmacia.sql` más las de D14: intravenosa 268, subcutanea 94, intramuscular 74, inhalada 3, oftalmica 3, intratecal 3, topica 2, subdermica 2. Confianza: **368 alta** y **81 revisar**.

**Criterio.** Si admite dos vías, la primera de su ficha del CNIS. Para eso se leyeron las fichas del Cuadro Básico del IMSS (`imss.gob.mx/profesionales-salud/cuadros-basicos`, PDF de cada grupo): se descargaron los grupos 1 (Analgesia), 2 (Anestesia), 3 (Cardiología), 4 (Dermatología), 5 (Endocrinología), 6 (Infecciosas), 7 (Inmunoalérgicas), 8 (Gastroenterología) y 17 (Otorrinolaringología). Con ellos hay ficha para 180 claves de 158 sustancias. **El sitio del IMSS empezó a devolver una página de bloqueo (Incapsula) después de esos nueve PDF y no se insistió ni se buscó rodearlo**; faltan, por eso, los grupos de Hematología, Oncología, Nefrología, Neurología, Ginecología, Psiquiatría, Reumatología, Neumología, Oftalmología, Soluciones y Cuidados paliativos. Para esas sustancias la vía es la habitual en farmacología y la nota dice «ficha del IMSS no consultada».

**Cómo se lee `confianza`.**
- `alta`: la ficha del IMSS la confirma, o es una sustancia de una sola vía en la práctica (insulinas, anticuerpos y quimioterapia intravenosa, factores de coagulación, soluciones, penicilinas benzatínicas…), o coincide con el catálogo de hoy.
- `revisar`: admite dos o más vías y no se leyó la ficha, la ficha dice otra cosa que lo asignado, el catálogo de hoy usa otra vía para esa sustancia, la vía ideal no existe en la CHECK, o la columna `sustancia` del zip está mal (ver más abajo).

**Dos hallazgos que importan a la depuración:**
1. **La columna `sustancia` del zip está mal en 94 claves (48 nombres)**, una parte con la sustancia de la clave vecina. Entre las parenterales (49 claves): `CEFIXIMA` agrupa cefotaxima, ceftazidima y cefepima; `CEFTOLOZANO / TAZOBACTAM` es ceftriaxona y cefuroxima; `MARAVIROC` es meropenem; `ENTECAVIR` es eritromicina y ertapenem; `TALIDOMIDA` es teicoplanina; `VALGANCICLOVIR` es vancomicina; `IMIPENEM Y CILASTATINA` incluye kanamicina. Entre las no parenterales, por ejemplo `ATAZANAVIR` es azitromicina, `RIBAVIRINA` es rifaximina y `TIPRANAVIR` es tobramicina. Si la depuración arma `nombre` con la columna `sustancia`, esos medicamentos llevarían nombres equivocados. La heurística para contarlas (ninguna palabra de la sustancia aparece en la descripción) puede fallar en algún caso, pero los ejemplos se comprobaron a mano.
2. **18 claves de inmunoglobulinas (5 sustancias) y 2 de BCG quedaron dentro** porque no están en el grupo 22 (anti-D, antilinfocitos T, IGIV y subcutánea; BCG inmunoterapéutico y «cultivo BCG»). El plan define el filtro por grupo y se respetó; la instrucción de esta tarea habla de excluir inmunoglobulinas, así que **hay que decidir**: se dejaron con vía y marcadas en la nota para quitarlas con una línea si se prefiere.

**Vía ideal que la CHECK no tiene** (se asignó la vía permitida más cercana y se marcó `revisar`; la nota dice cuál sería la ideal). D14 pide siete vías nuevas y bastan; si se prefiere más exactitud habría que agregar éstas:

| Vía ideal | Sustancias | Claves | Se asignó |
|---|---|---|---|
| intravítrea | aflibercept, faricimab, ranibizumab | 6 | oftalmica |
| epidural o infiltración | bupivacaína, ropivacaína, lidocaína (con y sin epinefrina), prilocaína con felipresina | 12 | intratecal (bupivacaína) y subcutanea (las demás; como la lidocaína de hoy, id 174) |
| intravesical | BCG inmunoterapéutico (y una clave de hialuronato de Nefrología, no inyectable) | 1 | topica |
| intraarticular | hialuronato de sodio (jeringa) | 1 | subcutanea |
| intralesional | factor de crecimiento epidérmico (Heberprot) | 2 | subcutanea |
| intratraqueal | surfactantes (fosfolípidos porcinos y beractant) | 3 | inhalada |
| intradérmica | colágena-polivinilpirrolidona y «cultivo BCG» | 3 | subdermica |
| tópica (sellador) | concentrados de proteínas coagulables (sellador de fibrina) | 12 | topica |

**Conflictos con los 187 de hoy** (la ficha del IMSS pone otra vía primero que la del catálogo; se dejó la del catálogo para no tener dos vías de la misma sustancia, y quedan marcados): atropina (ficha: intramuscular; catálogo: intravenosa), diazepam y midazolam (intramuscular / intravenosa), metoclopramida y metilprednisolona (intramuscular / intravenosa), epinefrina (subcutánea / intravenosa). En cambio, **la ficha de las cefalosporinas inyectables dice intramuscular primero** y el catálogo pone intravenosa en cefotaxima, ceftriaxona y ceftazidima; se asignó intramuscular a las claves de `CEFIXIMA` y `CEFTOLOZANO / TAZOBACTAM` por la regla de «la primera de la ficha» y se marcó. Como la depuración conserva los textos de los 187, estas diferencias solo tocan las claves nuevas de esas sustancias.

**Claves mixtas** (el texto junta tableta e inyectable en la misma clave): furosemida 010.000.2308.00, tropisetrón 010.000.5456.00/.01/.02, busulfán 010.000.6307.00, biperideno 040.000.2653.00 y citrato de cafeína 010.000.6083.00/.01 (inyectable y solución oral). Se tomó la parte inyectable; la depuración debe cuidar que la presentación corta diga la forma que corresponde.

## 3. `vias_por_forma.csv` (no inyectables)

La forma se toma de la primera palabra de forma farmacéutica que aparece en la descripción de la clave (en el envase si la descripción no trae ninguna), con las más específicas primero: «tableta sublingual» antes que «tableta», «óvulo» y «tableta vaginal» antes que «tableta», «solución oftálmica», «ótica» y «nasal» antes que «solución». Cada forma tiene su vía en el archivo; `via_nueva = S` marca las que la CHECK de hoy no admite.

| Vía | Claves no inyectables | Claves parenterales | Total |
|---|---|---|---|
| oral | 1140 | 0 | 1140 |
| intravenosa | 0 | 514 | 514 |
| subcutanea | 0 | 261 | 261 |
| intramuscular | 0 | 128 | 128 |
| oftalmica | 63 | 6 | 69 |
| topica | 56 | 13 | 69 |
| inhalada | 50 | 4 | 54 |
| intraperitoneal (nueva) | 25 | 0 | 25 |
| transdermica (nueva) | 22 | 0 | 22 |
| rectal | 16 | 0 | 16 |
| subdermica (nueva) | 9 | 3 | 12 |
| vaginal (nueva) | 7 | 0 | 7 |
| nasal (nueva) | 6 | 0 | 6 |
| intratecal (nueva) | 0 | 4 | 4 |
| intrauterina (nueva) | 3 | 0 | 3 |
| sublingual | 3 | 0 | 3 |
| otica | 1 | 0 | 1 |
| **Total** | 1401 | 933 | 2334 |

**Lista final de vías nuevas para la CHECK de `ck_medicamento_via`:** `transdermica`, `vaginal`, `nasal`, `subdermica`, `intraperitoneal`, `intratecal`, `intrauterina`. Son exactamente las siete de D14, y todas se usan (parches 22; óvulos, tabletas y crema vaginal 7; nasales 6; implantes y rellenos dérmicos 12; diálisis peritoneal 25; intratecales 4; sistemas intrauterinos 3). No hace falta ninguna más para que la depuración no falle; las vías «ideales» de la tabla de arriba son opcionales. **Ninguna forma quedó sin vía.**

Casos de la deducción que conviene saber:
- Texto que no dice la forma y se resolvió por la sustancia o el envase (69 claves, con su criterio en `vias_por_forma.csv`): gotas y soluciones orales («solución» sola), polvos de inhalador, cartucho de nicotina, anestésicos inhalados, diálisis peritoneal con icodextrina, sistemas intrauterinos («dispositivo con polvo»), la esketamina (la descripción dice «inhalación» pero es un dispensador nasal), claves cuyo texto está dañado o incompleto y se leyeron del envase (por ejemplo la ribavirina con texto de rifaximina) y dos cápsulas con polvo para inhalación (tobramicina y glicopirronio), que **no** son orales.
- Marcado para revisar: tabletas bucales de fentanilo (5 claves; «bucal» no está en la CHECK, se pusieron `oral`), implantes de gentamicina-colágeno (4; se colocan en el sitio quirúrgico, se pusieron `subdermica`), el implante intraocular de dexametasona (`oftalmica`, no `subdermica`), el lubricante viscoelástico (010.596.0145.00, cirugía ocular) y el hialuronato de Nefrología (010.000.0403.00, se instila en la vejiga; `topica`).

## 4. `claves_17.csv`

Los 17 son los que el zip no empareja. Se buscó cada uno por sustancia y presentación, incluso entre claves que el zip ya liga a otro medicamento y entre las que ya no están en el CNIS. **6 tienen clave** (exacta en concentración y forma) y **11 no**:

| Medicamento | Resultado |
|---|---|
| 6 Naproxeno, Tableta 500 mg | sin clave: el zip y el Cuadro Básico solo traen naproxeno en tableta de 250 mg (010.000.3407.00) y suspensión (010.000.3419.00); la tableta de 500 mg no existe como clave |
| 9 Ketorolaco trometamina, Tableta 10 mg | sin clave: el Grupo 1 del Cuadro Básico del IMSS (feb 2026) trae ketorolaco solo inyectable de 30 mg; no hay tableta |
| 17 Tramadol, Cápsula 50 mg | sin clave: el Grupo 1 del Cuadro Básico del IMSS (feb 2026) trae tramadol inyectable, tableta de liberación prolongada y con paracetamol; no hay cápsula de 50 mg |
| 22 Amoxicilina, Suspensión oral 250 mg/5 mL | sin clave: la única suspensión de amoxicilina es 010.000.2127.00 y es de 500 mg/5 mL, no de 250 mg/5 mL |
| 24 Amoxicilina / Ácido clavulánico, Suspensión oral 250 mg / 62.5 mg / 5 mL | sin clave: las suspensiones de amoxicilina con clavulanato son de 125/31.25 mg (010.000.2129.00) y de 600/42.9 mg (010.000.6300.00) por 5 mL, no de 250/62.5 |
| 32 Cefuroxima, Tableta 500 mg | sin clave: la cefuroxima del Cuadro Básico (Grupo 6, feb 2026) es solo inyectable (010.000.5264.xx); no hay tableta |
| 37 Claritromicina, Tableta 500 mg | 010.000.6280.00: tableta de 500 mg; el zip no trae el nivel (clave nueva, «sin nivel») |
| 39 Ciprofloxacino, Tableta 250 mg | 010.000.4255.00: cápsula o tableta de 250 mg |
| 48 Metronidazol, Gel tópico 0.75% (tubo 30 g) | sin clave: el metronidazol del Cuadro Básico (Grupo 6, feb 2026) es tableta, suspensión, inyectable y óvulo; no hay gel tópico |
| 61 Ketoconazol, Crema 2% | sin clave: el ketoconazol del Cuadro Básico (Grupo 6, feb 2026) es solo tableta de 200 mg; no hay crema |
| 129 Sales de rehidratación oral, Polvo para solución oral 20.5 g | 010.000.3622.00: polvo para solución oral, sobre de 20.5 g (fórmula de osmolaridad baja); la 010.000.3623.00 es el sobre de 27.9 g |
| 137 Fluticasona / Salmeterol, Polvo para inhalación 250 mcg / 50 mcg | sin clave: los polvos de salmeterol con fluticasona son de 50/100 µg (010.000.0442.00) y 50/500 µg (010.000.0447.00); no hay el de 250/50 |
| 162 Ácido fólico, Tableta 5 mg | 010.000.1706.00: tableta de 5 mg (la 010.000.1706.01 es el envase de 92); clave del CByC 2011 que el CNIS 2025 ya no trae (Nutriología) |
| 163 Ácido fólico, Tableta 0.4 mg | 010.000.1711.00: tableta de 0.4 mg; clave del CByC 2011 que el CNIS 2025 ya no trae (Nutriología) |
| 165 Complejo B (Tiamina, Piridoxina, Cianocobalamina), Tableta | 010.000.2714.00: tableta, comprimido o cápsula de tiamina 100 mg, piridoxina 5 mg y cianocobalamina 50 µg; clave del CByC 2011 que el CNIS 2025 ya no trae (Nutriología) |
| 183 Hidrocortisona, Crema 1% | sin clave: la única crema de hidrocortisona es el 17-butirato a 1 mg/g (0.1 %, 010.000.0813.00), no al 1 % |
| 186 Ciprofloxacino, Solución ótica 3 mg/mL (frasco gotero 10 mL) | sin clave: el ciprofloxacino del Cuadro Básico es cápsula o tableta, suspensión oral, inyectable y solución oftálmica (010.000.2174.00); no hay solución ótica |

Para los de «sin clave» se confirmó contra el Cuadro Básico del IMSS (PDF de los grupos 1, 4, 6 y 17, actualización de febrero de 2026): ketorolaco (solo inyectable), tramadol (sin cápsula), cefuroxima (solo inyectable), ketoconazol (solo tableta), metronidazol (sin gel), hidrocortisona (solo butirato 0.1 %), ciprofloxacino (sin solución ótica). Las suspensiones de amoxicilina se confirmaron en el grupo 6; naproxeno 500 mg y fluticasona con salmeterol 250/50 solo contra el zip (los grupos 13 y 20 no se descargaron). Búsquedas generales en internet no dieron ninguna clave nueva. Las claves de ácido fólico y complejo B son del CByC 2011 y ya no están en el CNIS 2025 (`en_cnis_2025 = N`, Nutriología): existen, pero fuera del filtro de D7.

## 5. `medicamentos_nivel_187.csv`

Nivel 1 para los de primer nivel y 2 para «2 y 3» y «sin nivel» (§10.2). Resultado: **98 de nivel 1 y 89 de nivel 2**. De los 170 emparejados por el zip: 86 de nivel 1 y 84 de nivel 2, entre ellos 7 que el zip marca «sin nivel» (el CNIS ya no separa niveles). Cada medicamento toma el menor nivel de sus claves; ningún medicamento tiene claves de niveles distintos, así que la regla no decidió nada.
De los 17: 6 con clave toman el nivel de su clave (claritromicina 500 mg, «sin nivel», vale 2). Los 11 sin clave toman **el menor nivel de las claves de la misma sustancia**, o 2 si no hay ninguna; todos están marcados `revisar` en `claves_17.csv`, porque no tienen respaldo oficial: ketorolaco tableta, tramadol cápsula, cefuroxima tableta y fluticasona-salmeterol 250/50 salen con **2** (la sustancia solo está en formas de 2 y 3 o «sin nivel»), y naproxeno 500 mg, las dos suspensiones de amoxicilina, metronidazol gel, ketoconazol crema, hidrocortisona crema 1 % y ciprofloxacino ótico salen con **1**. Si se prefiere que lo que no está en el Cuadro Básico no se recete en primer nivel, hay que pasar esos siete a 2.

## 6. Lista de lo marcado «revisar»

**`medicamento_via.csv` (81 sustancias):**

| Sustancia | Vía | Por qué |
|---|---|---|
| ABATACEPT | intravenosa | las dos claves son frasco ámpula (intravenosa) y jeringa (subcutánea); ficha no leída |
| ACETILCISTEÍNA | inhalada | se instila en la tráquea o se inhala; ficha no leída |
| ÁCIDO FOLÍNICO | intravenosa | intravenosa o intramuscular; ficha no leída |
| AFLIBERCEPT | oftalmica | se inyecta en el ojo (intravítrea), que la CHECK no tiene; «oftalmica» es lo más cercano |
| AGUA INYECTABLE | intravenosa | diluyente; no es un medicamento con vía propia (se mezcla con otro para cualquier vía parenteral) |
| ATROPINA | intravenosa | la ficha del IMSS pone intramuscular primero; el catálogo de hoy usa intravenosa (id 173): decidir cuál |
| AZACITIDINA | subcutanea | se aplica subcutánea o intravenosa; ficha no leída |
| BCG INMUNOTERAPÉUTICO | topica | se instila en la vejiga (intravesical), que la CHECK no tiene; «topica» es lo más cercano |
| BELIMUMAB | intravenosa | intravenosa; existe presentación subcutánea; ficha no leída |
| BERACTANT | inhalada | se instila en la tráquea o se inhala; ficha no leída |
| BLEOMICINA | intravenosa | admite intramuscular, intravenosa, subcutánea e intrapleural; ficha no leída |
| BORTEZOMIB | intravenosa | intravenosa o subcutánea; ficha no leída |
| BUPIVACAÍNA | intratecal | ficha: epidural primero; la CHECK no tiene epidural, intratecal es la más cercana (neuroaxial) |
| BUSULFÁN | intravenosa | la clave junta tableta e inyectable; para la parte inyectable |
| BUTILHIOSCINA-METAMIZOL | intramuscular | ficha del IMSS lee «intravenosa» primero |
| CALCITONINA | subcutanea | subcutánea o intramuscular; ficha no leída |
| CARBETOCINA | intravenosa | intravenosa o intramuscular; ficha no leída |
| CEFIXIMA | intramuscular | la columna sustancia del zip está mal: son cefalosporinas inyectables (cefotaxima, ceftazidima, cefepima, etc.); ficha: intramuscular e intravenosa, la primera es intramuscular, pero el catálogo de hoy pone intravenosa a cefotaxima, ceftriaxona y ceftazidima |
| CEFTOLOZANO / TAZOBACTAM | intramuscular | la columna sustancia del zip está mal: son ceftriaxona y cefuroxima inyectables; ficha: intramuscular e intravenosa, la primera es intramuscular; el catálogo de hoy pone intravenosa a ceftriaxona |
| CEREBROLYSIN | intravenosa | intravenosa o intramuscular; ficha no leída |
| CERLIPONASA ALFA | intratecal | vía neuroaxial (nusinersen e intratecal; cerliponasa es intraventricular); ficha no leída |
| CITARABINA | intravenosa | también subcutánea e intratecal; ficha no leída |
| CITRATO DE CAFEÍNA | intravenosa | la clave trae solución inyectable y solución oral; se toma la inyectable (ver mixtas) |
| CLONAZEPAM | intravenosa | la ampolleta se da intramuscular o intravenosa; ficha no leída (el catálogo de hoy solo tiene clonazepam oral) |
| CLORFENAMINA | intramuscular | intramuscular, intravenosa o subcutánea; ficha no leída |
| CLORODIAZEPÓXIDO | intramuscular | intramuscular o intravenosa; ficha no leída |
| CLOROPIRAMINA | intramuscular | intramuscular o intravenosa; ficha no leída |
| CONCENTRADO DE PROTEÍNAS HUMANAS COAGULABLES | topica | sellador de fibrina: se aplica sobre la herida, no se inyecta |
| CORTICOTROPINA | intramuscular | intramuscular o subcutánea; ficha no leída |
| CULTIVO BCG | subdermica | BCG de 30 mg: parece la vacuna (intradérmica) y quedó fuera del grupo 22; ideal intradérmica; decidir si se excluye como vacuna |
| DARBEPOETINA ALFA | subcutanea | subcutánea o intravenosa; ficha no leída |
| DIAZEPAM | intravenosa | la ficha del IMSS pone intramuscular primero; el catálogo de hoy usa intravenosa (id 157): decidir cuál |
| DIMENHIDRINATO | intramuscular | intramuscular o intravenosa; ficha no leída |
| DOXICICLINA | intravenosa | solución de 20 mg en ampolleta de 5 mL, sin la palabra «inyectable»; podría ser de uso intrapleural; ficha no leída |
| EPINEFRINA | intravenosa | la ficha del IMSS pone subcutánea primero; el catálogo de hoy usa intravenosa (id 172): decidir cuál |
| ERGOMETRINA | intramuscular | intramuscular o intravenosa; ficha no leída |
| ERITROPOYETINA THETA O EPOETINA THETA | subcutanea | subcutánea o intravenosa; ficha no leída |
| FACTOR DE CRECIMIENTO EPIDÉRMICO HUMANO RECOMBINANTE (FCEhr) | subcutanea | ficha: intralesional (alrededor de la úlcera del pie diabético), que la CHECK no tiene |
| FARICIMAB | oftalmica | se inyecta en el ojo (intravítrea), que la CHECK no tiene; «oftalmica» es lo más cercano |
| FENTANILO | intravenosa | la lectura de la ficha dio «local» (error de lectura); ampolleta de uso intravenoso o epidural |
| FILGRASTIM | subcutanea | subcutánea o intravenosa; ficha no leída |
| FITOMENADIONA | intramuscular | intramuscular, intravenosa o subcutánea; ficha no leída |
| FLUNITRAZEPAM | intravenosa | intravenosa o intramuscular; ficha no leída |
| FOSFOLÍPIDOS DE PULMÓN PORCINO | inhalada | se instila en la tráquea o se inhala; ficha no leída |
| GLUCAGON | subcutanea | subcutánea, intramuscular o intravenosa; ficha no leída |
| GONADOTROFINAS POSTMENOPÁUSICAS HUMANAS | intramuscular | intramuscular o subcutánea; ficha no leída |
| HIALURONATO DE SODIO | subcutanea | jeringa prellenada de uso intraarticular, que la CHECK no tiene; ninguna vía de la CHECK la describe |
| HIDRALAZINA | intravenosa | la ficha lee intramuscular; uso habitual intravenoso en urgencia hipertensiva |
| HIERRO DEXTRÁN | intramuscular | intramuscular o intravenosa; ficha no leída |
| INSULINA ASPÁRTICA Y/O ASPARTA | subcutanea | la lectura dio intravenosa en una clave (uso hospitalario de la insulina rápida); la vía principal es subcutánea |
| INTERFERÓN | subcutanea | interferón alfa: subcutánea, intramuscular o intravenosa; ficha no leída |
| INTERFERÓN (BETA) | subcutanea | subcutánea o intramuscular según el producto; ficha no leída |
| L-ASPARAGINASA | intramuscular | intramuscular o intravenosa; ficha no leída |
| LEUPRORELINA | intramuscular | intramuscular o subcutánea según presentación; ficha no leída |
| LEVOMEPROMAZINA | intramuscular | intramuscular o intravenosa; ficha no leída |
| LIDOCAÍNA | subcutanea | ficha: infiltración (y la ampolleta antiarrítmica es intravenosa); el catálogo de hoy usa subcutánea para la lidocaína (id 174) |
| LIDOCAÍNA, EPINEFRINA | subcutanea | ficha: infiltración; vía ideal infiltración, que la CHECK no tiene |
| MECLORETAMINA | intravenosa | también se usa por vía intracavitaria; ficha no leída |
| METILPREDNISOLONA | intravenosa | la ficha del IMSS pone intramuscular primero; el catálogo de hoy usa intravenosa (id 112): decidir cuál |
| METOCLOPRAMIDA | intravenosa | la ficha del IMSS pone intramuscular primero; el catálogo de hoy usa intravenosa (id 121): decidir cuál |
| METOTREXATO | intravenosa | intramuscular, intravenosa o intratecal; ficha no leída (el catálogo de hoy solo tiene el oral, id 185) |
| METOXI-POLIETILENGLICOL ERITROPOYETINA BETA | subcutanea | subcutánea o intravenosa; ficha no leída |
| MIDAZOLAM | intravenosa | la ficha del IMSS pone intramuscular primero; el catálogo de hoy usa intravenosa (id 158): decidir cuál |
| NALBUFINA | intramuscular | intramuscular, intravenosa o subcutánea; ficha no leída |
| NUSINERSEN | intratecal | vía neuroaxial (nusinersen e intratecal; cerliponasa es intraventricular); ficha no leída |
| OCTREOTIDA | subcutanea | la ficha dice intramuscular o subcutánea según presentación (la suspensión de liberación prolongada es intramuscular) |
| ORCIPRENALINA | intravenosa | intravenosa, intramuscular o subcutánea; ficha no leída |
| PEGASPARGASA | intramuscular | intramuscular o intravenosa; ficha no leída |
| PERFENAZINA | intramuscular | ficha no leída |
| POLIDOCANOL | intravenosa | escleroterapia: inyección intravenosa en la várice; la ficha dice «local» |
| PRILOCAÍNA, FELIPRESINA | subcutanea | cartucho dental, infiltración; ninguna vía de la CHECK la describe |
| r-L-ASPARAGINASA | intramuscular | intramuscular o intravenosa; ficha no leída |
| RANIBIZUMAB | oftalmica | se inyecta en el ojo (intravítrea), que la CHECK no tiene; «oftalmica» es lo más cercano |
| RANITIDINA | intravenosa | intravenosa o intramuscular; ficha no leída |
| ROPIVACAINA | subcutanea | ficha: infiltración y epidural; ninguna está en la CHECK |
| SOMATROPINA | subcutanea | la lectura dio intramuscular en algunas claves; la hormona de crecimiento se aplica subcutánea |
| TALIDOMIDA | intramuscular | la columna sustancia del zip está mal: las dos claves son teicoplanina inyectable; ficha: intramuscular e intravenosa |
| TERBUTALINA | subcutanea | subcutánea o intravenosa; ficha no leída |
| TOCILIZUMAB | intravenosa | las cuatro claves mezclan frasco ámpula (intravenosa) y jeringa o pluma (subcutánea); ficha no leída |
| TREPROSTINIL | subcutanea | subcutánea o intravenosa en infusión; ficha no leída |
| UROFOLITROPINA | subcutanea | subcutánea o intramuscular; ficha no leída |

**`vias_por_forma.csv`:** tableta bucal (5), implante (gentamicina-colágeno, 4), implante intraocular, lubricante viscoelástico, hialuronato 010.000.0403.00 (ver §3).

**`claves_17.csv`:** las 11 filas «sin clave» (nivel por sustancia).

**Decisiones que quedan para el usuario:** (1) si se quitan las 18 claves de inmunoglobulinas y las 2 de BCG, o se dejan; (2) si se agregan vías ideales a D14 o se aceptan las más cercanas; (3) cuál vía manda cuando la ficha y el catálogo de hoy difieren (atropina, diazepam, midazolam, metoclopramida, metilprednisolona, epinefrina, cefalosporinas); (4) si lo que no está en el Cuadro Básico (11 de los 17) pasa a nivel 2; (5) completar las fichas de los grupos faltantes cuando el sitio del IMSS vuelva a responder, para pasar a `alta` o corregir las sustancias de doble vía; (6) arreglar la columna `sustancia` del zip antes de armar `nombre`.

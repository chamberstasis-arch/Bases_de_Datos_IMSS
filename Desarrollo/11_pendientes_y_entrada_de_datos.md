# Pendientes de datos y cómo entran

Lo que sigue abierto porque falta una fuente: **no se inventa**. Los números salen de `sql/34_pendientes.sql` y del
contraste con fuentes oficiales de [`docs/catalogos.md`](../docs/catalogos.md) (consultadas el 10 de diciembre de
2026). El modelo (v20) no necesita cambios para recibir estos datos.

## Cómo entra un dato nuevo

| Qué | Dónde se edita | Cómo se aplica | Qué lo valida |
|---|---|---|---|
| Un catálogo oficial (unidades, patrones, registros, estudios, medicamentos…) | una entrega nueva `datos/fuentes/Parte-N.zip` (gana la de número mayor) o `datos/fuentes/complementos/` | `python3 datos/depurar_catalogos.py` y luego `python3 construir.py --temporal` | el depurador (reglas con nombre, bitácora y validación); los CHECK, FK y disparadores al cargar; `sql/30` y `sql/35` |
| Un medicamento nuevo | `datos/fuentes/complementos/medicamentos_nuevos.csv`, con su posología y su fuente | igual | igual, y `datos/reglas/medicamentos.csv` para su edad, frecuencia y diagnóstico |
| Una regla de los datos (puestos, registros, edades, medicamentos por diagnóstico…) | `datos/reglas/*.csv` (con **nombres y claves**, nunca IDs) | `construir.py` (corre `datos/reglas.py`) | la revisión comprueba que cada regla apunte a algo del catálogo |
| Fechas, volumen y probabilidades | constantes de `datos/generar_datos_inventados.py` (`INICIO`, `HOY`, `HORIZONTE`, `ESCALA_CITAS`…) | `construir.py` | todas las verificaciones y `sql/35_validacion_datos.sql` |

Para ver el estado sobre la base ya cargada: `psql -d imss -f sql/34_pendientes.sql` (cada renglón pasa de
`pendiente` a `ok` cuando entra el dato).

## 1. Unidades médicas frente al Informe de Gestión del IMSS

| Nivel | Catálogo | Oficial | Faltan |
|---|---:|---:|---:|
| Primer nivel (UMF) | 1,182 | 1,262 | 80 |
| Segundo nivel | 264 | 282 | 18 |
| Tercer nivel | 30 | 33 | 3 |

Fuente: [IMSS, Informe de Gestión Gubernamental 2018-2024](https://imss.gob.mx/sites/all/statics/pdf/transparencia/rendicion/IGG-IMSS-2018-2024.pdf).
No se agregan unidades inventadas: hace falta el directorio oficial de unidades (la página del IMSS bloquea a los
clientes automáticos). Entra por una `Parte-N.zip` nueva.

## 2. Medicamentos: antifímicos y niveles A y B

- **Antifímicos** (isoniazida, rifampicina, pirazinamida, etambutol): no están en el catálogo, así que las consultas
  de tuberculosis (A15–A19) van sin receta (el generador no les receta nada, `SOLO_SU_LISTA`, y `sql/35` lo
  exige).
- **Nivel A** (≈ 40): los que piden los diagnósticos del catálogo, entre ellos los antifímicos.
- **Nivel B** (≈ 690 claves del [CNIS 2025](https://dof.gob.mx/2025/SALUD/SALUD_260425.pdf), DOF 26-04-2025).

Cada medicamento nuevo necesita su posología con fuente: `datos/fuentes/complementos/medicamentos_nuevos.csv` está
listo y vacío. Al entrar los antifímicos, hay que llenar sus renglones en `datos/reglas/medicamentos_diagnostico.csv`,
quitar la tuberculosis de `SOLO_SU_LISTA` y quitar de `sql/35` la regla «Receta en una cita de tuberculosis».

## 3. Modalidad 34

Personas trabajadoras del hogar. La LSS (art. 12 fr. IV y arts. 239-A a 239-C, DOF 16-11-2022) las incluye en el
régimen obligatorio, pero el número «34» no aparece ni en la LSS ni en el RACERF. Está apartada (3 registros
patronales y 3 patrones, regla `modalidad_34_sin_confirmar` en `datos/catalogos/apartados/`) hasta tener una fuente.

## 4. Recetas que el generador todavía arma mal

Hallados con `Desarrollo/13_verificacion_clinica.sql` y una consulta directa sobre el millón (corrida del 10 de
diciembre de 2026). No rompen ninguna regla de la base; se corrigen en el generador y se vuelve a correr el millón.

- **Parotiditis (B26.9) con carbapenémico en urgencias:** 75 renglones (meropenem o imipenem). Es viral y no lleva
  antibiótico. Sale del respaldo por categoría de urgencias. Al corregirlo, agregar B26 a la regla 15 de `sql/35`
  (hoy cubre dengue, chikungunya, varicela, sarampión, rubéola y mano-pie-boca).
- **Erradicación de *H. pylori* incompleta (K25, K26, K29.5):** de 2,103 recetas con claritromicina, solo 328 traen
  el esquema completo (claritromicina, amoxicilina y un inhibidor de la bomba de protones, 14 días). El generador
  elige al azar de la lista del diagnóstico; para esta ruta debe recetar siempre los tres juntos.

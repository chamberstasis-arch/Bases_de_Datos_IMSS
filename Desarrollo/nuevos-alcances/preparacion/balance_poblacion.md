# Balance de población (paso C1)

11 de diciembre de 2026. Script: `balance_poblacion.py` (esta carpeta). Cuotas: `../margenes.csv`, sin cambios. Plan:
`plan_por_etapas.md` §9 (C1), §14.2 (G1) y §16 (Q3); `plan_aleatorizacion.md` §4.1 y §4.3.

## 1. Respuesta corta

Con las cuotas de hoy y los supuestos centrales **se cumplen los cuatro criterios**, pero solo porque hay personas vivas sin
vínculo vigente («bajas») que diluyen a los niños:

| Criterio | Meta | Resultado | Holgura |
|---|---|---|---|
| 0 a 14 años | 20 a 25 % | **23.7 %** | 1.3 puntos |
| 60 años y más | 12 a 18 % | **12.8 %** | 0.8 puntos (el más justo) |
| 90 años y más | 0.6 % o menos | **0.16 %** | amplia |
| HEST contra estudiantes de familias | hacen falta ≤ 100 % de los HEST | **82 %** | 18 puntos |

Tres hallazgos que importan más que la tabla:

1. **Sobre las personas con vínculo vigente, 0–14 años es 28.3 %, fuera de la meta.** Entra en 20–25 % porque el 17 % de
   las personas vivas (lo que mide hoy la masiva) no tiene afiliación ni registro de beneficiario vigente, y casi todas
   son adultas. Si la meta se leyera solo sobre vigentes, habría que mover unos 50 puntos de cuota (el ajuste de la
   búsqueda llegó a poner clases en 0 %), lo que no es un ajuste mínimo. **Propongo fijar el criterio sobre personas
   vivas y agregar a `margenes.csv` una cuota de bajas** (§5).
2. **Los pisos de hogar del millón no se alcanzan en tres casos** (9 y 10 hijos por las 16 celdas de 30, y el domicilio
   propio de UCIV). Se arreglan con cambios de décimas de punto (§6). El 18 % sin hijos de 25 a 54 no se toca.
3. **El plan trae tres cifras estimadas que salen distintas** (§7): ~43 % sin hijos con pensionados (sale 40.7 %),
   HINC en 1 % de los hijos de 16 o más (sale 10.6 %) y «7 de cada 10» titulares de 25 a 54 (sale 59 % de los hogares).

## 2. Cómo se calculó

Todo es esperanza matemática por titular y luego se escala a N; no hay azar ni semilla. Un sorteo de 20,000 hogares con las
mismas reglas coincide con el cálculo (0–14: 29.6 % contra 29.4 %; HEST por hogar: 0.311 contra 0.308).

1. **Titulares**: pensionados 13.1 %; entre los demás, las modalidades de `margenes.csv` (32 al 30 %, 40 al 1.4767 %, etc.).
   Admiten beneficiarios las modalidades con `permite_beneficiarios = true` del catálogo (todas menos 32 y 40) y los
   pensionados. Son el **72.6 %** de los titulares y forman los hogares; los pensionados son el 18 % de ellos, como dice §4.1.
2. **Hogares**: hijos vigentes y ascendientes según la edad del titular (D13); pareja con CONY 45 %, CONC 20 %, UCIV 1.5 %.
3. **Edad de cada beneficiario**, a partir de la del titular:
   - hijo: edad del progenitor al nacer (madre 26.5 ± 5.8, padre 29.5 ± 6.5) y que siga vigente: HIJO si tiene menos de 16;
     HEST de 16 a 25 solo si estudia; HINC a cualquier edad (1 % de los nacidos);
   - madre o padre: edad del progenitor al nacer el titular y que siga vivo (Gompertz, mediana de vida de 78 años);
   - pareja: edad del titular − 1 ± 4.5 años, mínimo 18, viva.
4. **Estudiantes 32 (D10)**: el 70 % son HEST de esos hogares, la misma persona con dos registros, así que se cuenta una
   sola vez (N = titulares + beneficiarios − HEST con registro 32 + bajas). El 30 % son titulares sueltos de 16 a 30 años.
5. **Bajas**: personas vivas sin vínculo vigente, como parte de N, con la pirámide que tienen hoy (1 % de 0 a 14, 27 % de 15
   a 24, 68 % de 25 a 59, 4 % de 60 y más).
6. **Qué se mide**: personas vivas por CURP (sin `fecha_defuncion`). El medidor de hoy contó a los fallecidos con la edad que
   tendrían, y por eso G1 daba 90 y más en 2 %; con vivos, la masiva de hoy tiene **0–14: 12.9 %, 60 y más: 17.4 %, 90 y más:
   0.87 %** y 17 % de bajas (3,276 de 19,302; medido una vez en `datos/csv_masiva`).

### Supuestos (todos son parámetros del script; ninguno viene de una fuente verificada)

| Supuesto | Valor central | Dónde está en el script |
|---|---|---|
| Edades de los cotizantes (18–24 / 25–34 / 35–44 / 45–54 / 55–64) | 14 / 30 / 25 / 17 / 14 % (72 % tiene 25 a 54) | `activos_bandas` |
| Edades de los pensionados | 55–59: 4 %, 60–64: 20 %, 65–69: 27 %, 70–74: 22 %, 75–79: 14 %, 80–84: 8 %, 85–89: 4.5 %, 90–94: 0.5 % | `pe_bandas` |
| Qué parte de los de 16 a 25 estudia | 47 % (90 % a los 16, 70 % a los 18, 35 % a los 22, 8 % a los 25) | `estudia_16_25`, `forma_estudia` |
| Bajas | 17 % de las personas vivas | `bajas_pct`, `bajas_bandas` |
| Titulares hombres / HINC al nacer / edad de padres al nacer | 58 % / 1 % / madre 26.5, padre 29.5 | `titular_hombre`, `p_hinc`, `madre_al_nacer`, `padre_al_nacer` |

## 3. Resultados por N

Todo es proporcional a N, salvo el redondeo; los pisos del millón se miran en §6.

| Concepto | N = 5,000 | N = 20,000 | N = 1,000,000 |
|---|---:|---:|---:|
| Titulares vigentes | 1,729 | 6,917 | 345,869 |
| **Hogares** (titulares que admiten beneficiarios) | 1,256 | 5,025 | 251,262 |
| — con al menos un hijo vigente | 744 | 2,978 | 148,883 |
| — sin hijos vigentes | 512 | 2,048 | 102,380 |
| Estudiantes 32 (familias + sueltos) | 451 | 1,803 | 90,168 |
| Continuación voluntaria (40) | 22 | 89 | 4,438 |
| **Beneficiarios vigentes** | 2,736 | 10,945 | 547,249 |
| CONY | 565 | 2,261 | 113,068 |
| CONC | 251 | 1,005 | 50,252 |
| UCIV | 19 | 75 | 3,769 |
| HIJO (menor de 16) | 1,232 | 4,928 | 246,385 |
| HEST (16 a 25, estudia) | 386 | 1,546 | 77,283 |
| HINC | 58 | 232 | 11,622 |
| MADR | 136 | 543 | 27,169 |
| PADR | 89 | 354 | 17,700 |
| Personas vigentes | 4,150 | 16,600 | 830,000 |
| Bajas | 850 | 3,400 | 170,000 |
| **0 a 14 años** | 1,183 (23.7 %) | 4,732 (23.7 %) | 236,584 (23.7 %) |
| **60 años y más** | 640 (12.8 %) | 2,560 (12.8 %) | 127,978 (12.8 %) |
| **90 años y más** | 8 (0.16 %) | 31 (0.16 %) | 1,550 (0.16 %) |

(60 y más: la tabla del script separa 60–89 y 90+; aquí van sumados.) Beneficiarios por hogar: 2.18; hijos vigentes por hogar:
1.33; personas por hogar (titular y beneficiarios): 3.2.

**Por edad del titular**

| Edad del titular | Parte de los hogares | Hijos por hogar | Sin hijos (cuota) | Hogares sin hijos, N = 1,000,000 |
|---|---:|---:|---:|---:|
| menor de 25 | 11.5 % | 0.39 | 70 % | 20,183 de 28,834 |
| 25 a 54 | 59.0 % | 2.00 | **18 %** | 26,692 de 148,287 |
| 55 a 64 | 15.8 % | 0.62 | 60 % | 23,825 de 39,708 |
| 65 y más | 13.7 % | 0.09 | 92 % | 31,680 de 34,435 |
| Todos los hogares | 100 % | 1.33 | 40.7 % | 102,380 de 251,262 |
| — pensionados | 18.0 % | | 84.3 % | 38,204 de 45,309 |
| — cotizantes | 82.0 % | | 31.2 % | 64,175 de 205,954 |
| Todos los titulares (con 32 y 40, que no admiten) | | | 57.0 % | 196,986 de 345,869 |

Con ascendientes (madre, padre o ambos): 13.6 % de los hogares, así que sin ascendientes 86.4 %.

### De dónde sale cada grupo de edad (puntos de las personas vivas)

| Origen | 0 a 14 | 60 y más | 90 y más |
|---|---:|---:|---:|
| Hijos | 23.5 | — | — |
| Pensionados | — | 4.3 | 0.02 |
| Parejas | — | 3.4 | 0.02 |
| Madres y padres | — | 2.9 | 0.12 |
| Cotizantes de 60 a 64 | — | 1.4 | — |
| Bajas | 0.2 | 0.7 | — |

El 90 y más viene sobre todo de madres y padres, no de los pensionados (0.12 de 0.16 puntos). Lo mantiene bajo que los titulares
de 65 y más casi nunca tengan ascendientes (98 % ninguno, D13).

## 4. HEST contra estudiantes (D10)

| N | HEST disponibles | Estudiantes 32 que deben salir de familias (70 %) | Sueltos (30 %) | Uso de los HEST |
|---:|---:|---:|---:|---:|
| 5,000 | 386 | 316 | 135 | 82 % |
| 20,000 | 1,546 | 1,262 | 541 | 82 % |
| 1,000,000 | 77,283 | 63,118 | 27,050 | 82 % |

**Alcanzan, pero dependen de cuántos de 16 a 25 estudien.** Con el 70 % vigente:

| Estudia (16 a 25) | 30 % | 35 % | 40 % | 47 % | 55 % | 70 % |
|---|---:|---:|---:|---:|---:|---:|
| Uso de los HEST | **103 %** | 95 % | 89 % | 82 % | 76 % | 71 % |
| Parte máxima de la 32 que puede salir de familias | 68 % | 74 % | 79 % | 86 % | 92 % | 98 % |

Con menos del 32 % que estudie, **no alcanzan** (hay más estudiantes de familia que HEST). Con menos de 40 % ya es «justo»
(más del 90 % de los HEST tendría que tener también registro 32). Si estudiar baja de 35 %, el 70/30 habría que bajarlo a 65/35.

## 5. Sensibilidad

Un supuesto a la vez, sobre personas vivas:

| Escenario | 0–14 | 60 y más | 90 y más | HEST usados | Cumple todo |
|---|---:|---:|---:|---:|---:|
| **Supuestos centrales** | 23.7 % | 12.8 % | 0.16 % | 82 % | sí |
| Estudia 30 % | 24.8 % | 12.8 % | 0.16 % | 103 % | **no** (HEST) |
| Estudia 40 % | 24.1 % | 12.8 % | 0.16 % | 89 % | sí |
| Estudia 70 % | 22.8 % | 12.8 % | 0.16 % | 71 % | sí |
| Bajas 0 % | 28.3 % | 14.6 % | 0.19 % | 82 % | **no** (0–14) |
| Bajas 5 % | 26.9 % | 14.1 % | 0.18 % | 82 % | **no** (0–14) |
| Bajas 20 % | 22.8 % | 12.5 % | 0.15 % | 82 % | sí |
| Cotizantes jóvenes (20 % menores de 25) | 24.7 % | **11.8 %** | 0.14 % | 97 % | **no** (60+) |
| Cotizantes mayores (23 % de 55 a 64) | 21.3 % | 14.6 % | 0.18 % | 69 % | sí |
| Padres 2 años más jóvenes al nacer el hijo | 22.2 % | 12.6 % | 0.13 % | 72 % | sí |
| Padres 2 años mayores al nacer el hijo | **25.1 %** | 13.0 % | 0.19 % | 94 % | **no** (0–14) |
| Pensionados sin 80 y más | 23.6 % | 12.6 % | 0.11 % | 80 % | sí |
| Pensionados con más de 90 | 23.7 % | 13.2 % | 0.31 % | 84 % | sí |
| Pesimista (bajas 17 %, estudia 30 %, cotizantes mayores) | 22.6 % | 14.6 % | 0.18 % | 86 % | sí |
| Optimista (bajas 5 %, estudia 70 %, cotizantes jóvenes) | **27.3 %** | 12.9 % | 0.16 % | 84 % | **no** (0–14) |

**Ventana donde se cumple todo** (los demás supuestos en su valor central):

| Supuesto | Valor central | Cumple entre |
|---|---:|---:|
| Bajas | 17 % | **12.5 % y 24.5 %** |
| Parte de los de 16 a 25 que estudia | 47 % | **32 % o más** |

Lo que más mueve la pirámide son las bajas (cada punto de bajas mueve 0–14 en 0.27 puntos). Tres cosas más: el 60 y más
es el criterio más pegado al límite y se rompe con una pirámide de cotizantes joven; 0–14 se rompe si los padres tienen hijos
más tarde; el 90 y más no se acerca a su límite ni con pensionados muy viejos.

## 6. Pisos del millón que dependen de la población

Con las cuotas de hoy y 17 % de bajas (N = 1,000,000):

| Piso | La cuota da | Piso efectivo | Resultado |
|---|---:|---:|---|
| 5 hijos (fila: 2,000) | 6,130 | 2,000 | ok |
| 6 hijos (fila: 1,000) | 2,966 | 1,000 | ok |
| 7 hijos (fila: 600) | 1,483 | 600 | ok |
| 8 hijos (fila: 400) | 741 | **480** | ok |
| 9 hijos (fila: 250) | 445 | **480** | **FALTA** |
| 10 hijos (fila: 150) | 297 | **480** | **FALTA** |
| Pareja del mismo sexo (piso 2,000) | 3,342 | 2,000 | ok |
| Domicilio propio CONY / HIJO / HEST / HINC | 5,653 / 12,319 / 11,592 / 349 | 2,000 / 1,000 / 3,000 / 100 | ok |
| Domicilio propio UCIV | 188 | 200 | **FALTA** |

El piso efectivo de 8, 9 y 10 hijos es de 480 y no el de su fila: son las 16 celdas (4 parejas × 4 ascendientes) con 30
titulares cada una; cada fila de hijos tiene que dar al menos 16 × 30. Para 9 y 10 hijos las cuotas de 25 a 54 (0.3 % y
0.2 %) no alcanzan.

### Ajuste mínimo (calculado con 20 % de bajas, el extremo de la ventana, para que valga en toda ella)

| Cuota (`margenes.csv`) | Hoy | Propuesta |
|---|---:|---:|
| hijos vigentes 9 (titular 25 a 54) | 0.3 % | **0.4 %** |
| hijos vigentes 10 (titular 25 a 54) | 0.2 % | **0.4 %** |
| hijos vigentes 3 (titular 25 a 54), para compensar | 15 % | **14.7 %** |
| domicilio propio UCIV | 5 % | **7 %** |

Con eso todos los pisos se alcanzan (570 hogares para 9 y para 10 hijos contra 480; UCIV 253 contra 200), y la pirámide
casi no se mueve: 0–14 23.8 %, 60 y más 12.8 %, 90 y más 0.15 %, HEST 81 %. **El 18 % sin hijos de 25 a 54 queda igual.**
Alternativa a lo de UCIV: bajar su piso de 200 a 150, en vez de subir la cuota; es una cuota de poco peso (3,769 parejas).

Coherencia entre cuotas de hogar, que sí cabe: con hijos y sin pareja (23 %) está dentro de lo que permiten los márgenes (0 a
33.5 %), los monoparentales de verdad (10 %) caben en él, y sin hijos y sin pareja (10.5 %) cabe en los hogares sin hijos (40.7 %).

## 7. Propuesta

**Cuotas que cambian en `margenes.csv`** (no las toqué; son las cuatro de §6) y **una que se agrega**:

| Tabla | Variable | Cuota | Para qué |
|---|---|---:|---|
| derechohabiente | personas vivas sin vínculo vigente (bajas) | 17 %, con rango 12.5 a 24.5 % | Da sentido a la meta de 0–14 y de 60+; hoy 17 % |

**Qué decidir antes de D3:**

1. **Sobre quién se miden 0–14, 60 y más y 90 y más.** Recomiendo personas vivas por CURP, sin fallecidos, con bajas
   incluidas, y que el medidor lo cuente así. Sobre vigentes la cifra de 0–14 es 28.3 % y no se arregla con un ajuste
   pequeño. Si se prefiere vigentes, el cambio sería de fondo: la búsqueda del ajuste necesitó mover 50.5 puntos de cuota (con tope de
   8 por clase) y dejó en 0 % las clases de 2 y 3 hijos de los menores de 25 y la de 4 hijos de 25 a 54.
2. **D3 debe dejar entre 12.5 y 24.5 % de bajas.** Hoy la masiva tiene 17 %. Con menos de 12.5 % la meta de 0–14 se rompe, y
   rehacer las cuotas de hijos para compensarlo sale caro: con 10 % de bajas hay que mover 9 puntos de cuota (en los grupos
   de menos de 25 y de 25 a 54); con 5 %, 14.5 puntos y la clase de 4 hijos queda en 0 %. No lo recomiendo; es mejor
   asegurar las bajas.
3. **Pirámide de cotizantes y edad de los padres al nacer.** La que supuse (72 % de 25 a 54, 14 % menores de 25, 14 % de 55 a
   64) cumple; con 20 % menores de 25 el 60 y más baja a 11.8 %. Padres 2 años mayores al nacer el hijo suben 0–14 a 25.1 %.
   Conviene que D3 sortee con esas medias o mida lo que genera.
4. **HEST.** Mantener 70/30 si D3 hace que estudie al menos 40 % de los de 16 a 25; si no, hay que bajar la parte de familias
   (65 % con 35 % de estudio; 68 % es el máximo con 30 %).

**Cifras del plan que conviene corregir** (no las toqué): `plan_aleatorizacion.md` §4.1 dice ~43 % sin hijos contando
pensionados (sale 40.7 %) y ~87 % sin ascendientes (86.4 %); «1.29 hijos por hogar» sale 1.33; el piso de HINC de §4.1
(«1 % de los hijos de 16 o más») no es compatible con las cuotas, porque la cuota de 1 hijo de los titulares de 65 y más
(7 %, «casi siempre HINC») ya da unos 2,400 HINC en el millón, que son 10.6 % de los hijos vigentes de 16 o más.

## 8. Límites del cálculo

- Las cuotas por edad del titular son iguales dentro de cada grupo (25 a 54), pero un titular de 26 años no puede tener 10
  hijos vigentes. El script no lo impide: lo hace D3 al sortear (edad mínima del titular según el número de hijos).
- El número de hijos de un hogar y sus edades se tratan por separado: se calcula la edad de un hijo vigente cualquiera, no la
  de cada hermano. Sirve para los porcentajes, no para pisos de edades (gemelos, B19).
- No se modela la muerte de los hijos ni de las parejas antes de los de 90 años más allá del Gompertz.
- Los supuestos de edades de cotizantes, pensionados y estudio son criterio, sin fuente. La sensibilidad y las ventanas son lo
  que dice cuánto importan.
- Los pisos dependen de las bajas: con más bajas hay menos titulares por persona. Por eso la propuesta de §6 se calculó con 20 %.

## 9. Cómo correrlo

```
nice python3 Desarrollo/nuevos-alcances/preparacion/balance_poblacion.py                 # lo de este documento (≈15 s)
nice python3 ... --n 20000 --sin-sensibilidad                                            # solo una N, sin lo lento
nice python3 ... --param estudia_16_25=0.35 bajas_pct=0.12                               # cambia supuestos
nice python3 ... --param "base_criterio='vigentes'"                                      # criterios sobre vigentes
nice python3 ... --simular 20000                                                         # contrasta con un sorteo de 20,000 hogares
```

Un solo proceso; no usa Postgres ni escribe archivos. Lee `margenes.csv` y `datos/catalogos/afiliacion/modalidad.csv`
(solo para saber qué modalidades admiten beneficiarios).

# Pausa del 11 de diciembre, 02:28: el usuario cambia de plan de Claude

Último commit de main: 161d78c Diagramas al día con el modelo: farmacia, surtido, fecha_vencimiento, sin cantidad

## Hecho y junto en main

- Modelo completo:
  - M1 receta_id e incapacidad_id;
  - M6 medicamento sin 3 columnas;
  - D11 modalidad 17 sin servicio médico;
  - M4 sin tipo_registro;
  - M2 farmacia;
  - M7 surtido;
  - M8 fecha_vencimiento;
  - D1 un titular a la vez;
  - D4 32 y 33 sin incapacidad;
  - M5 catálogo ampliado (1,864 presentaciones, 15 vías nuevas).
- Contenido:
  - recetas de 1 a 8 por capas, con plazo y surtidos parciales;
  - triage, notas y signos vitales;
  - citas por perfil, con X11, X13, X16 y X17;
  - población: hogares por edad del titular con X1 y X2, modalidades, edades de 0 a 105 sin topes;
  - D5 (domicilio por parentesco, con D5.1–D5.4 en sql/36), zonas por UMF (C1), hospital de zona (C2), casos X3–X10.
- Los diagramas de modelo/ coinciden con sql/, para que construir.py no falle.
- La chica (500) carga completa en 0: sql/35 y sql/36 en 0; sql/31 da 195 OK y 7 sin caso por el tamaño.

## En curso al pausar (cada agente deja su nota en esta carpeta)

| Agente | Qué hacía | Dónde |
|---|---|---|
| 1, sesión «Vamos a ejecutar el plan…» | Mediana de 20,000: generar en datos/csv_etapas/mediana, medir con medir_resultados.py, cargar en imss_mediana | main |
| 2, sesión «Prepara datos para H2 y H3…» | Reglas para 40–60 medicamentos nuevos de nivel 1 | rama paquete-recetas, ../imss-recetas |
| 3, sesión «Balance de población C1» | Hospital (§4.11, H9, X12) e incapacidad (§4.12, H10, X6, X15, X18) | rama paquete-poblacion, ../imss-poblacion |

## Al volver, en orden

1. Los agentes 2 y 3 terminan su paquete y hacen commit en su rama.
2. El agente 1 junta las dos ramas en main y carga la chica.
3. El agente 1 genera la mediana de 20,000, la mide (resultados_despues.txt) y la carga en imss_mediana.
4. Se corrigen las cuotas que salgan «NO cumple».
5. Se regenera la básica (5,000), se escribe resultados.md (antes / después / meta) y se hace commit.

## Pendiente fuera de esta ruta

- Ajustar las cifras fijas de sql/31, sql/33 y sql/36 a la básica nueva.
- El millón (lo corre el usuario).
- Estudios (M3, fase K).
- Documentación.
- Los planes de Desarrollo/nuevos-alcances/ siguen sin commit.

## Mediana preliminar (agente 1, antes de la pausa): qué corregir al volver

Generar 20,000 toma 15 s. Hay 32 filas «NO cumple» en resultados_despues_preliminar.txt, y la carga en imss_mediana falló:
«El derechohabiente 2664 no tiene derecho a servicio médico el 2027-01-28» (cita 14104).

| Para | Qué corregir | Medido | Meta |
|---|---|---|---|
| Agente 1 | Citas programadas después de que termina el derecho (fin de vigencia de la 32, HIJO que cumple 16, HEST que cumple 25): solo dentro de la cobertura | La carga falla | Carga en 0 |
| Agente 3 | Zonas por UMF: casi nadie vive en la zona de su UMF | 23.7 % | ≥ 95 % |
| Agente 3 | Colonia más repetida («Centro») | 9.8 % | ≤ 5 % |
| Agente 3 | Celdas de hogar: forzar al menos 1 titular por celda en la mediana (baraja con piso) | 105 de 176 | 176 de 176 |
| Agente 3 | Hijos de titulares menores de 25 (0 hijos) y de 65 y más (1 hijo) | 82 % / 13 % | 70 % / 7 % |
| Agente 3 | Pareja: CONY, CONC, sin pareja | 39 / 17 / 43 % | 45 / 20 / 33.5 % |
| Agente 3 | Pensionados y modalidad 40 (la 13 se queda baja: solo hay registros en 6 estados, Q10) | 15.4 % / 0.29 % | 13.1 % / 1.48 % |
| Agente 2 | Recetas que vencen con piezas sin surtir (casi todas son recetas nunca surtidas) | 10.1 % | ~1 % |
| Agente 2 | Renglones surtidos en partes | 2.7 % | 5 a 10 % |
| Agente 2 | Pirámide de medicamentos: 2 y 7 | 28.4 / 1.5 % | 25 / 2.5 % |
| Agente 3 (ya en curso) | Hospital: vía urgencias, mortalidad, estancia; incapacidad: ramos EG y RT | 96 %, 0.5 %, 3.1 días; 78 / 19 % | 55 %, 4 %, 4.4; 88 / 9 % |

Sin cambio:
- **Pirámide de edades.** 0 a 14 años da 27.5 % sobre los vigentes; el balance predijo 28 % ahí y 23.7 % sobre las personas vivas, que es como se decidió medir. 60 y más da 16 %, dentro del rango del plan (12 a 18 %): el medidor compara contra 12 ± 2.
- **Desviaciones chicas** en domicilio propio y ascendientes: son ruido de muestra.
- **Empleado** (enfermería y médicos): fuera de este parche (§4.13).

## Segunda pausa (02:45)

- **main:** desde la primera pausa entraron, entre otros:
  - 910673a: citas programadas solo con derecho ese día;
  - 23e102d: merge de paquete-recetas, que trae los 69 medicamentos nuevos con regla y los ajustes de surtido;
  - 5a4c9e3: merge de paquete-poblacion, que trae los ajustes de población, hospital e incapacidad.
- **Agente 1:** medía la mediana con todo junto (resultados_despues.txt). Lo que llevaba está en su nota.
- **Segunda ronda, cada rama sale de paquete-poblacion 3ee55ff:**
  - ronda2-incapacidad (agente 2, ../imss-incapacidad): X6, X15 y X18 hechos (ebd8dd9). Falta el punto 4: toda maternidad con su embarazo en el expediente.
  - ronda2-poblacion (agente 3, ../imss-poblacion): zonas al 95 %, 176 celdas, hijos de 65 y más, con hijos y sin pareja, X5, X7 y X8.
- **Al volver:**
  1. Los agentes 2 y 3 terminan y cierran su rama.
  2. El agente 1 junta las dos ramas en main (910673a ya corrige las citas sin derecho), regenera y mide la mediana y regenera la básica.
  3. El agente 2 escribe resultados.md.

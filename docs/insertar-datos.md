# Guía de inserción con SQL

Cómo dar de alta, con sentencias `INSERT` y `UPDATE`, a un paciente, sus citas, recetas, estudios, urgencias,
hospitalizaciones e incapacidades. Es SQL puro: funciona en `psql`, DBeaver, pgAdmin o cualquier cliente.

Para saber qué valida y qué completa cada disparador, ver [disparadores](disparadores.md). El modelo completo está en
el [esquema relacional](esquema-relacional.md).

## 0. Antes de empezar

- **No escribas los `*_id`.** Esas llaves son `SERIAL`: la base pone el número. Para usar después la fila recién
  creada, búscala por un dato propio, como la CURP. Así lo hacen todos los ejemplos.
- **Cuatro llaves son un código que sí escribes tú:** `empleado.matricula`, `modalidad.clave`,
  `tipo_unidad_medica.clave` y `solicitud_estudio.folio`. `receta` e `incapacidad` tienen su ID (`receta_id`,
  `incapacidad_id`) y además un folio (`receta.folio`, `incapacidad.serie_folio`) que escribes tú y no se repite.
- **La base completa sola lo que el negocio exige siempre.** No lo insertes tú:

  | Al hacer… | La base crea o cambia… |
  |---|---|
  | dar de alta un derechohabiente | su expediente |
  | pasar una cita a `en_atencion` | su nota médica, pendiente de diagnóstico |
  | registrar el egreso de urgencias | la cita pasa a `atendida` |
  | ingresar a hospital desde urgencias | la urgencia se cierra con destino hospitalización |
  | realizar el primer estudio | la solicitud se admite |
  | surtir piezas | la receta queda surtida |
  | asignar una cama nueva | se cierra la anterior |
  | registrar el egreso hospitalario | se liberan la cama y los médicos |
  | registrar una defunción | se dan de baja su afiliación, beneficiarios y adscripción |

- **Si algo no cumple una regla, la base lo rechaza con un mensaje que lo explica.** Por ejemplo: `ERROR: La cita
  12 está cancelada: no puede emitir receta`. Corrige el dato y repite la sentencia.
- **Cada sentencia suelta es su propia transacción.** Para que varias entren juntas o ninguna, enciérralas en
  `BEGIN; … COMMIT;`. Algunas revisiones de la cita se hacen al `COMMIT`: así los pasos de una transacción pueden ir
  en cualquier orden.
- **No uses `SET imss.carga`.** Es solo para las cargas de datos ficticios, y apaga lo automático.
- **Valores de lista.** Van en minúsculas y sin acentos, tal como aparecen aquí: `'programada'`, `'en_atencion'`,
  `'matutino'`…
- **Fechas.** Usa el formato `'2026-12-15'` o `TIMESTAMP '2026-12-15 09:00'`. `LOCALTIMESTAMP` es la fecha y hora
  actuales. Una cita no puede estar en atención ni atendida con fecha futura.

Los ejemplos siguen a una persona inventada, con CURP `PELJ900101HDFRPN07`, que vive en la Ciudad de México.
Ejecútalos en orden.

## 1. Encontrar las llaves que piden las inserciones

Algunas columnas piden la llave de un catálogo o de un empleado. Estas consultas lo encuentran; cambia los valores marcados con
`← cámbialo`.

```sql
-- Un consultorio de medicina familiar con médicos, en el estado del paciente
SELECT k.consultorio_id, u.nombre AS unidad, k.numero
  FROM consultorio k
  JOIN area_unidad a USING (area_unidad_id)
  JOIN area_medica m USING (area_medica_id)
  JOIN unidad_medica u USING (unidad_medica_id)
 WHERE m.categoria = 'medicina_familiar' AND u.estado = 'Ciudad de México'        -- ← cámbialo
   AND EXISTS (SELECT 1 FROM empleado e WHERE e.consultorio_id = k.consultorio_id AND e.puesto = 'medico')
 ORDER BY 1;

-- Los médicos de un consultorio, con su turno (el de mayor matrícula es el titular más reciente de la plaza)
SELECT matricula, nombres, primer_apellido, turno
  FROM empleado WHERE consultorio_id = 25 AND puesto = 'medico' ORDER BY turno, matricula DESC;   -- ← cámbialo

-- Registros patronales vigentes con su modalidad (posiciones 9 y 10 del número) y el giro del patrón (fracción).
-- La afiliación lleva la modalidad de su registro: 10 en una empresa, 32 (estudiantes) en una institución
-- educativa, 38 en un gobierno; los del IMSS (33) admiten 33, 40 y PE.
SELECT r.registro_patronal_id, r.numero_registro, fn_modalidad_registro(r.numero_registro) AS modalidad, r.fraccion,
       p.razon_social
  FROM registro_patronal r JOIN patron p USING (patron_id)
 WHERE r.estatus = 'vigente' ORDER BY 1 LIMIT 20;
SELECT modalidad, registro FROM regla_modalidad_registro ORDER BY 1;      -- qué registro admite cada modalidad
-- Puestos admitidos: los de la modalidad (32 Estudiante, PE Pensionado, 33 y 40 sin puesto) o, en un empleo,
-- los generales (actividad vacía) y los de la actividad del patrón (inicio de su fracción)
SELECT modalidad, actividad, puesto FROM regla_puestos ORDER BY 1, 2, 3;

-- Áreas de una unidad (urgencias, especialidades, laboratorio…) y su categoría
SELECT a.area_unidad_id, m.nombre, m.categoria
  FROM area_unidad a JOIN area_medica m USING (area_medica_id)
 WHERE a.unidad_medica_id = 186 ORDER BY m.categoria, m.nombre;                    -- ← cámbialo

-- Personal de una unidad por puesto, con su consultorio, área y turno
SELECT matricula, puesto, turno, consultorio_id, area_unidad_id
  FROM v_empleado WHERE unidad_medica_id = 186 ORDER BY puesto, matricula;     -- ← cámbialo

-- Medicamentos, estudios y camas libres
SELECT medicamento_id, nombre, presentacion FROM medicamento WHERE nombre ILIKE '%paracetamol%';
SELECT estudio_id, nombre, tipo FROM v_estudio WHERE nombre ILIKE '%biometr%';
SELECT c.cama_id, c.numero, a.area_unidad_id
  FROM v_cama c JOIN area_unidad a USING (area_unidad_id)
 WHERE NOT c.ocupada AND c.censable AND c.estatus = 'disponible' AND a.unidad_medica_id = 186;   -- ← cámbialo
```

## 2. Paciente titular: persona, afiliación y adscripción

Una persona nueva necesita tres cosas:
- sus datos en `derechohabiente`;
- su derecho a servicio: una afiliación propia, o ser beneficiario de alguien (§3);
- el consultorio y turno donde se atiende (`adscripcion`).

```sql
BEGIN;

INSERT INTO derechohabiente (nss, agregado_medico, tipo_registro, curp, nombres, primer_apellido, segundo_apellido,
                             sexo, fecha_nacimiento, lugar_nacimiento, fecha_alta, tipo_sangre,
                             calle, numero_exterior, colonia, codigo_postal, ciudad, municipio, estado,
                             telefono, correo_electronico)
VALUES ('12345678903', '1M1990OR', 'asegurado', 'PELJ900101HDFRPN07', 'Juan', 'Pérez', 'López', 'H',
        '1990-01-01', 'Ciudad de México', CURRENT_DATE, 'O+',
        'Av. Reforma', '10', 'Juárez', '06600', 'Ciudad de México', 'Cuauhtémoc', 'Ciudad de México',
        '5512345678', 'juan.perez@example.com');
-- automático: se abre su expediente

INSERT INTO afiliacion (derechohabiente_id, registro_patronal_id, modalidad_clave, puesto_trabajo, fecha_alta)
SELECT d.derechohabiente_id, r.registro_patronal_id, '10',                         -- ← registro de una empresa y modalidad
       'Auxiliar administrativo', CURRENT_DATE                                     -- ← puesto general o de su actividad
  FROM derechohabiente d,
       (SELECT min(registro_patronal_id) AS registro_patronal_id FROM registro_patronal
         WHERE estatus = 'vigente' AND fn_modalidad_registro(numero_registro) = '10') r
 WHERE d.curp = 'PELJ900101HDFRPN07';

INSERT INTO adscripcion (derechohabiente_id, consultorio_id, turno, fecha_inicio)
SELECT d.derechohabiente_id, 25, 'matutino', CURRENT_DATE                          -- ← consultorio de §1
  FROM derechohabiente d WHERE d.curp = 'PELJ900101HDFRPN07';

COMMIT;
```

Lo que debe cumplirse:

| Dato | Regla |
|---|---|
| `curp` | formato oficial, con su dígito verificador; las posiciones 5 a 10 son la fecha de nacimiento (AAMMDD) y la 11 el sexo. Una persona puede tener hasta dos registros, uno como asegurado y otro como beneficiario (ver §3) |
| `nss` | 11 dígitos; el último es el verificador (algoritmo de Luhn). Quien cotiza tiene el suyo; un beneficiario lleva el de su titular |
| `tipo_registro` | `asegurado` (quien cotiza, con su NSS) o `beneficiario` (familiar, con el NSS de su titular). No cambia después del alta |
| `agregado_medico` | número de la persona dentro del NSS (1, 2…), sexo (`M` hombre, `F` mujer), año de nacimiento y tipo de asegurado: `OR` ordinario, `ES` estudiante, `PE` pensionado, `FA` familiar, `VO` voluntario. En un registro de beneficiario va su parentesco: `CONY`, `HIJO`…, y lo captura quien da de alta el registro (§3); la base lo valida. Ejemplo: `1M1990OR` |
| `sexo` | `H` o `M`, el mismo que dice la CURP |
| nombre y domicilio | `nombres`, `primer_apellido`, `calle`, `numero_exterior`, `colonia`, `municipio` y `estado` no van en blanco |
| `codigo_postal` | 5 dígitos, del estado del domicilio (la Ciudad de México va de 01 a 16): lo exige un disparador |
| `telefono` | 10 dígitos |
| afiliación | desde los 15 años, en un registro patronal vigente, con la modalidad de su registro y un puesto admitido (ver §1). El seguro facultativo (32) lleva fin de vigencia y no se traslapa con otra afiliación propia; la continuación voluntaria (40) va después de una baja con 52 semanas cotizadas en los cinco años previos y no junto con un empleo (LSS art. 218) |
| adscripción | un consultorio de medicina familiar de su estado. Turno `matutino` o `vespertino`; una sola vigente |

## 3. Beneficiario de un titular

El familiar también es un `derechohabiente`, con el NSS de su titular. Además se registra el vínculo en
`beneficiario` y su propia adscripción.

```sql
BEGIN;

INSERT INTO derechohabiente (nss, agregado_medico, tipo_registro, curp, nombres, primer_apellido, segundo_apellido,
                             sexo, fecha_nacimiento, fecha_alta, calle, numero_exterior, colonia, codigo_postal,
                             municipio, estado)
VALUES ('12345678903', '2F1992CONY', 'beneficiario', 'GAMA920315MDFRRN02', 'Ana', 'García', 'Martínez', 'M',
        '1992-03-15', CURRENT_DATE, 'Av. Reforma', '10', 'Juárez', '06600', 'Cuauhtémoc', 'Ciudad de México');

INSERT INTO beneficiario (titular_id, familiar_id, parentesco)                     -- fecha_alta: hoy, si se omite
SELECT t.derechohabiente_id, f.derechohabiente_id, 'CONY'
  FROM derechohabiente t, derechohabiente f
 WHERE t.curp = 'PELJ900101HDFRPN07' AND t.tipo_registro = 'asegurado'
   AND f.curp = 'GAMA920315MDFRRN02' AND f.tipo_registro = 'beneficiario';
-- el registro de Ana ya trae el NSS de su titular y su agregado: la base los valida, no los calcula

INSERT INTO adscripcion (derechohabiente_id, consultorio_id, turno, fecha_inicio)
SELECT derechohabiente_id, 25, 'matutino', CURRENT_DATE FROM derechohabiente WHERE curp = 'GAMA920315MDFRRN02';

COMMIT;
```

**Parentescos:**
- `CONY`, `CONC`, `UCIV`: pareja mayor de edad al darse de alta; una sola vigente por titular.
- `HIJO`: menor de 16 años.
- `HEST`: hijo estudiante, de 16 a 25 años.
- `HINC`: hijo mayor de 16 que no puede mantenerse por una enfermedad crónica o una discapacidad (LSS art. 84 fr. VI), sin límite de edad.
- `HINC`: hijo incapacitado.
- `PADR` y `MADR`: padre o madre, con el sexo que corresponda.

Los hijos deben ser al menos 12 años menores que el titular. Primero va la afiliación del titular, porque se revisa
que su modalidad admita beneficiarios.

**Historial y agregado médico.** `beneficiario` guarda un registro por alta: al cambiar de titular o de parentesco
(un `HIJO` que cumple 16 y pasa a `HEST`), se da de baja el registro vigente (`fecha_baja`) y se inserta uno nuevo.
La misma pareja de titular y familiar puede repetirse, pero solo una vez sin baja. El agregado médico vive solo en
`derechohabiente`, y es un campo capturado (R12): quien da de alta un registro de beneficiario escribe en el registro del
familiar el NSS del titular y el agregado (número libre en ese NSS, sexo, año de nacimiento y parentesco del registro de
fecha de alta más reciente). La base ya no los recalcula: valida el formato, el sexo y el año al insertar, y la revisión en
bloque señala el NSS o el parentesco que no coinciden con el titular. El historial es el de `beneficiario`.

**Si el familiar ya es asegurado.** Una persona puede tener dos registros: el suyo como asegurado y otro como
beneficiario, con el NSS de su titular y su parentesco en el agregado médico. Cada registro tiene su expediente.
- El segundo registro lleva los mismos datos personales que el primero; si no, se rechaza.
- Una corrección posterior en uno se copia sola al otro.
- No se permite un tercer registro.
- Con dos registros, la CURP ya no basta para encontrar uno: agrega el tipo de registro, por ejemplo
  `WHERE curp = '…' AND tipo_registro = 'beneficiario'`.

## 4. Cita de medicina familiar

### Programar una cita

El médico es el del consultorio y turno de la adscripción del paciente.

```sql
INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_matricula, fecha_hora, motivo, estatus)
SELECT a.derechohabiente_id, k.area_unidad_id,
       (SELECT m.matricula FROM empleado m
         WHERE m.consultorio_id = a.consultorio_id AND m.turno = a.turno AND m.puesto = 'medico'
         ORDER BY m.matricula DESC LIMIT 1),
       TIMESTAMP '2026-12-15 09:00', 'Tos y fiebre', 'programada'                 -- ← cámbialo
  FROM adscripcion a
  JOIN consultorio k USING (consultorio_id)
  JOIN derechohabiente d USING (derechohabiente_id)
 WHERE d.curp = 'PELJ900101HDFRPN07' AND a.fecha_fin IS NULL;
```

Lo que se revisa:
- el paciente tiene derecho a servicio ese día;
- lo atiende un médico de la misma unidad;
- ni el paciente ni el médico tienen otra cita a esa hora;
- la cita cae entre el nacimiento y la defunción del paciente.

Para seguir el ejemplo hoy mismo y atender la cita enseguida, usa una hora que ya pasó:
`date_trunc('minute', LOCALTIMESTAMP) - INTERVAL '30 minutes'` en lugar de `TIMESTAMP '2026-12-15 09:00'`.

### Atender la cita

La cita debe haber llegado: su `fecha_hora` no puede ser futura. En los ejemplos, «la cita» es la más reciente del
paciente.

```sql
-- 1. Empieza la atención. Automático: nota médica del médico de la cita, «Pendiente de diagnóstico»
UPDATE cita SET estatus = 'en_atencion'
 WHERE cita_id = (SELECT max(c.cita_id) FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
                   WHERE d.curp = 'PELJ900101HDFRPN07');

-- 2. Signos vitales (cero o más tomas por cita)
INSERT INTO signos_vitales (cita_id, fecha_hora, peso, talla, presion_sistolica, presion_diastolica, temperatura,
                            frecuencia_cardiaca, frecuencia_respiratoria, glucosa, saturacion_oxigeno)
SELECT max(c.cita_id), LOCALTIMESTAMP(0), 78.5, 1.75, 120, 80, 38.2, 88, 18, 95, 97
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';
-- imc se calcula solo

-- 3. El médico completa la nota
UPDATE nota_medica SET diagnostico = 'J00 Rinofaringitis aguda [resfriado común]',
                       sintomas = 'Tos y fiebre de dos días', recomendaciones = 'Reposo e hidratación'
 WHERE cita_id = (SELECT max(c.cita_id) FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
                   WHERE d.curp = 'PELJ900101HDFRPN07');

-- 4. Termina la atención
UPDATE cita SET estatus = 'atendida'
 WHERE cita_id = (SELECT max(c.cita_id) FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
                   WHERE d.curp = 'PELJ900101HDFRPN07');
```

La nota sale sola, sin que la insertes, y queda en el expediente del paciente. Es `historia_clinica` si es su
primera nota, y `evolucion` si ya tenía. Una cita no queda `atendida` mientras su nota diga «Pendiente de
diagnóstico».

### Cancelar o registrar inasistencia

Solo una cita `programada` pasa a `cancelada` o `no_asistio`. El estatus solo avanza:
`programada → en_atencion → atendida`.

```sql
UPDATE cita SET estatus = 'cancelada' WHERE cita_id = 123;                         -- ← cámbialo
```

### Una nota adicional (por ejemplo, de interconsulta)

```sql
INSERT INTO nota_medica (cita_id, empleado_matricula, tipo, fecha_hora, sintomas, diagnostico)
VALUES (123, 'F0000456', 'evolucion', LOCALTIMESTAMP(0), '…', 'J00 Rinofaringitis aguda');   -- ← cita y médico
-- expediente_id se toma solo del paciente de la cita
```

En una consulta, la nota es del mismo día y la firma el médico de la cita. Una nota no se borra: se corrige con otra.

## 5. Consulta de especialidad

Es igual a la §4, pero en un área de especialidad de un hospital del estado del paciente. El médico debe ser de esa
unidad.

```sql
INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_matricula, fecha_hora, motivo, estatus)
SELECT d.derechohabiente_id, 812, 'F0004321', TIMESTAMP '2026-12-20 10:00', 'Dolor de rodilla', 'programada'
  FROM derechohabiente d WHERE d.curp = 'PELJ900101HDFRPN07';                   -- ← área y médico de §1
```

## 6. Receta

Se expide en una cita en atención o atendida, y no antes de la cita. Toda receta lleva al menos un medicamento:
insértalos en la misma transacción.

```sql
BEGIN;

INSERT INTO receta (cita_id, folio, fecha_expedicion)
SELECT max(c.cita_id), 'R-000123', LOCALTIMESTAMP(0)                               -- folio único
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';

INSERT INTO detalle_receta (receta_id, medicamento_id, dosis, frecuencia, duracion_dias, cantidad, cantidad_surtida)
VALUES ((SELECT receta_id FROM receta WHERE folio = 'R-000123'), 1, '500 mg', 'cada 8 horas', 3, 1, 0);                       -- ← medicamento de §1

COMMIT;

-- En farmacia: al surtir piezas, la receta queda surtida (automático)
UPDATE detalle_receta SET cantidad_surtida = cantidad
 WHERE receta_id = (SELECT receta_id FROM receta WHERE folio = 'R-000123');
```

`cantidad_surtida` va de 0 a `cantidad`, y un medicamento no se repite en la misma receta.

## 7. Laboratorio y gabinete

```sql
BEGIN;

-- La orden, en una cita en atención o atendida
INSERT INTO solicitud_estudio (cita_id, folio, fecha_orden, diagnostico_presuntivo)
SELECT max(c.cita_id), 'S-000123', CURRENT_DATE, 'J00 Rinofaringitis aguda'
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';

-- Los estudios pedidos (al menos uno; ninguno se repite)
INSERT INTO detalle_solicitud (solicitud_estudio_folio, estudio_id)
VALUES ('S-000123', 10);                                                          -- ← estudio de §1

COMMIT;
```

**Agendar.** Con la solicitud se da una cita en el área de laboratorio (o de gabinete) de la unidad. Esa cita no lleva
médico ni nota médica, y en ella se pueden hacer varios estudios de la misma solicitud. Cada estudio apunta a su cita
con `detalle_solicitud.cita_id`; la cita no guarda qué estudios lleva. En urgencias, los estudios se pueden realizar
en la misma urgencia que los pidió (`cita_id` = la cita de la solicitud).

```sql
BEGIN;
INSERT INTO cita (derechohabiente_id, area_unidad_id, fecha_hora, motivo, estatus)
SELECT d.derechohabiente_id, 1234, CURRENT_DATE + 3 + TIME '07:30', 'Toma de muestras', 'programada'   -- ← área de laboratorio de §1
  FROM derechohabiente d WHERE d.curp = 'PELJ900101HDFRPN07';
UPDATE detalle_solicitud SET cita_id = (SELECT max(cita_id) FROM cita WHERE motivo = 'Toma de muestras')
 WHERE solicitud_estudio_folio = 'S-000123';
COMMIT;
-- el día de la cita, al llegar el paciente:
UPDATE cita SET estatus = 'atendida' WHERE cita_id = (SELECT max(cita_id) FROM cita WHERE motivo = 'Toma de muestras');
```

La cita de realización es del mismo paciente, no anterior a la orden, y del tipo del estudio (un estudio de gabinete no
se agenda en el laboratorio). Mientras todos los estudios tienen cita y la solicitud no se admite, su estatus es
`agendada`.

**Proceso del estudio.** Cada estudio avanza en tres pasos, y cada paso exige el anterior:
- se **realiza**: con quién y a qué hora;
- se **libera**: quién valida el resultado y a qué hora;
- se **entrega**.

Lo realizan y liberan un laboratorista, un técnico radiólogo o un químico, los dos de la unidad de la cita (ver
§1, personal por puesto). Se realiza en su cita, ya en atención o atendida, y no antes de la hora de esa cita: la
hora real puede ser posterior a la agendada.

```sql
-- Realizar. Automático: si la solicitud no estaba admitida, se admite a esa hora
UPDATE detalle_solicitud SET empleado_realiza_matricula = 'F0000789', fecha_hora_realizacion = LOCALTIMESTAMP(0),   -- ← técnico
                             metodo = 'Espectrofotometría'
 WHERE solicitud_estudio_folio = 'S-000123';

-- Resultados de laboratorio: un renglón por cada parámetro del estudio que corresponda al sexo y a la edad del
-- paciente (aquí solo la hemoglobina; repite con los demás parámetros antes de liberar)
INSERT INTO resultado (detalle_solicitud_id, parametro_id, valor_numerico)
SELECT ds.detalle_solicitud_id, p.parametro_id, 14.2                               -- ← valor
  FROM detalle_solicitud ds
  JOIN solicitud_estudio s ON s.folio = ds.solicitud_estudio_folio
  JOIN cita c ON c.cita_id = s.cita_id JOIN derechohabiente h USING (derechohabiente_id)
  JOIN detalle_estudio de ON de.estudio_id = ds.estudio_id
  JOIN parametro p ON p.parametro_id = de.parametro_id
 WHERE s.folio = 'S-000123' AND p.nombre = 'Hemoglobina'                           -- ← parámetro
   AND fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden);

-- Liberar y entregar
UPDATE detalle_solicitud SET empleado_libera_matricula = 'F0000790', fecha_hora_liberacion = LOCALTIMESTAMP(0),   -- ← técnico
                             fecha_hora_entrega = LOCALTIMESTAMP(0)
 WHERE solicitud_estudio_folio = 'S-000123';
```

- **Resultados completos.** Antes de liberar un estudio de laboratorio, registra todos sus parámetros. Para ver
  cuáles le tocan al paciente:

  ```sql
  SELECT p.parametro_id, p.nombre, p.unidad_medida
    FROM detalle_solicitud ds JOIN solicitud_estudio s ON s.folio = ds.solicitud_estudio_folio
    JOIN cita c ON c.cita_id = s.cita_id JOIN derechohabiente h USING (derechohabiente_id)
    JOIN detalle_estudio de ON de.estudio_id = ds.estudio_id JOIN parametro p ON p.parametro_id = de.parametro_id
   WHERE s.folio = 'S-000123'
     AND fn_parametro_aplica(p.sexo, p.edad_min, p.edad_max, h.sexo, h.fecha_nacimiento, s.fecha_orden);
  ```

- **Gabinete.** Un estudio de gabinete (rayos X, ultrasonido…) se libera con `interpretacion`, y si tiene imagen,
  con `archivo`. Uno de laboratorio no los lleva.
- **Cancelar una solicitud.** Se cancela llenando `fecha_hora_cancelacion`. Solo se permite si aún no se admite y
  la fecha no es anterior a la orden. La `S-000123` ya se admitió, así que el ejemplo es otra solicitud, que sigue
  necesitando al menos un estudio:

  ```sql
  UPDATE solicitud_estudio SET fecha_hora_cancelacion = LOCALTIMESTAMP(0) WHERE folio = 'S-000124';   -- ← sin admitir
  ```

- **Estatus de la solicitud.** No se escribe: se consulta con
  `SELECT folio, estatus FROM v_solicitud_estudio WHERE folio = 'S-000123';`.

## 8. Urgencia

Una urgencia es una cita en un área de urgencias de un hospital. No se programa: entra directamente
`en_atencion`, con hora que ya pasó.

```sql
-- Llega el paciente. Automático: nota médica de tipo «inicial»
INSERT INTO cita (derechohabiente_id, area_unidad_id, empleado_matricula, fecha_hora, motivo, estatus)
SELECT d.derechohabiente_id, 700, 'F0005555', date_trunc('minute', LOCALTIMESTAMP) - INTERVAL '2 hours',   -- ← área y médico
       'Dolor torácico', 'en_atencion'
  FROM derechohabiente d WHERE d.curp = 'PELJ900101HDFRPN07';

-- Triage (cero o más), solo en citas de urgencias
INSERT INTO triage (cita_id, fecha_hora_inicio, fecha_hora_fin, color, apertura_ocular, respuesta_verbal, respuesta_motora)
SELECT max(c.cita_id), max(c.fecha_hora), max(c.fecha_hora) + INTERVAL '10 minutes', 'amarillo', 4, 5, 6
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';

-- El médico completa la nota inicial
UPDATE nota_medica SET diagnostico = 'R07.4 Dolor en el pecho, no especificado'
 WHERE cita_id = (SELECT max(c.cita_id) FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
                   WHERE d.curp = 'PELJ900101HDFRPN07');

-- Egreso de urgencias: egreso y destino juntos. Automático: la cita queda atendida
UPDATE cita SET fecha_hora_egreso_urgencias = LOCALTIMESTAMP(0), destino_urgencias = 'alta_domicilio'
 WHERE cita_id = (SELECT max(c.cita_id) FROM cita c JOIN derechohabiente d USING (derechohabiente_id)
                   WHERE d.curp = 'PELJ900101HDFRPN07');
```

- **Valores.** `color` puede ser `rojo`, `naranja`, `amarillo`, `verde` o `azul`. `destino_urgencias`:
  `alta_domicilio`, `hospitalizacion`, `traslado`, `alta_voluntaria` o `defuncion`.
- **Fechas.** El egreso no es anterior a la cita, ni a sus triages, ni a sus notas.
- **Notas.** Las de urgencias las firma un médico de la misma unidad.
- **Defunción.** Un destino `defuncion` registra la fecha de defunción en la persona (ver §11).

## 9. Hospitalización

Si el paciente de urgencias se interna, no registres su egreso de urgencias: el ingreso lo cierra solo. Antes de
ingresarlo, completa el diagnóstico de su nota. Es decir, se parte de una urgencia como la de §8, sin su último paso.
Si ya la habías cerrado, registra otra urgencia.

```sql
BEGIN;

-- Ingreso. Automático: la urgencia se cierra con destino hospitalización y la cita queda atendida
INSERT INTO ingreso (cita_id, fecha_hora_ingreso, via_procedencia, diagnostico_ingreso)
SELECT max(c.cita_id), LOCALTIMESTAMP(0), 'urgencias', 'I21.9 Infarto agudo del miocardio, sin otra especificación'
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';

-- Cama (censable, disponible, de la misma unidad) y médico tratante (de la misma unidad)
INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio)
SELECT max(i.ingreso_id), 300, max(i.fecha_hora_ingreso)                          -- ← cama de §1
  FROM ingreso i JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
 WHERE d.curp = 'PELJ900101HDFRPN07';
INSERT INTO medico_trata (ingreso_id, empleado_matricula, rol, fecha_hora_inicio)
SELECT max(i.ingreso_id), 'F0005555', 'tratante', max(i.fecha_hora_ingreso)            -- ← médico
  FROM ingreso i JOIN cita c USING (cita_id) JOIN derechohabiente d USING (derechohabiente_id)
 WHERE d.curp = 'PELJ900101HDFRPN07';

COMMIT;

-- Cambio de cama. Automático: la anterior se cierra a la misma hora
INSERT INTO asigna (ingreso_id, cama_id, fecha_hora_inicio, motivo_cambio)
VALUES (77, 301, LOCALTIMESTAMP(0), 'Cambio de cama');                             -- ← ingreso y cama

-- Egreso. Automático: se liberan la cama y los médicos
INSERT INTO egreso (ingreso_id, fecha_hora_egreso, tipo_egreso, diagnostico_egreso, condicion_clinica, indicaciones,
                    persona_recibe)
VALUES (77, LOCALTIMESTAMP(0), 'mejoria', 'I21.9 Infarto agudo del miocardio', 'estable', 'Dieta baja en sal',
        'El propio paciente');
```

- **Vía de procedencia.** Puede ser `urgencias`, `consulta_externa`, `traslado` o `programado`. Por `urgencias`
  solo si la cita es de urgencias.
- **Tipo de egreso.** `curacion`, `mejoria`, `traslado`, `alta_voluntaria`, `fuga` o `defuncion`. Con
  `defuncion`, `condicion_clinica` va vacía; en los demás casos es obligatoria.
- **Estancia.** Un paciente no tiene dos ingresos sin egreso.
- **Camas.** Las camas cubren la estancia sin huecos, del ingreso al egreso.

## 10. Incapacidad

Solo para un asegurado con empleo vigente al iniciar; un pensionado no recibe incapacidad. Se expide en una cita en
atención o atendida.

```sql
INSERT INTO incapacidad (cita_id, serie_folio, ramo_seguro, tipo, fecha_expedicion, fecha_inicio, dias_autorizados)
SELECT max(c.cita_id), 'INC-000123', 'EG', 'INI', CURRENT_DATE, CURRENT_DATE, 3
  FROM cita c JOIN derechohabiente d USING (derechohabiente_id) WHERE d.curp = 'PELJ900101HDFRPN07';
-- fecha_fin se calcula sola
```

- **Ramo de seguro.** `EG` enfermedad general, `RT` riesgo de trabajo o `MAT` maternidad.
- **Tipo.** `INI` inicial, `SUB` subsecuente o `REC` recaída:
  - la subsecuente empieza al día siguiente de que termina otra de su ramo;
  - la recaída necesita una anterior de su ramo.
- **Traslapes.** Las incapacidades de una persona no se traslapan.
- **Una por cita.** Una cita expide una sola incapacidad, salvo en hospitalización.

## 11. Otros cambios frecuentes

```sql
-- Cambio de consultorio o de turno: basta la adscripción nueva. Automático: la vigente se cierra el día anterior.
-- La nueva empieza después de que empezó la vigente (si la vigente es de hoy, la nueva empieza mañana o después)
INSERT INTO adscripcion (derechohabiente_id, consultorio_id, turno, fecha_inicio)
SELECT derechohabiente_id, 26, 'vespertino', CURRENT_DATE + 1                       -- ← consultorio y fecha
  FROM derechohabiente WHERE curp = 'PELJ900101HDFRPN07';

-- Baja laboral (el derecho a servicio sigue ocho semanas: LSS, art. 109)
UPDATE afiliacion SET fecha_baja = CURRENT_DATE
 WHERE derechohabiente_id = (SELECT derechohabiente_id FROM derechohabiente WHERE curp = 'PELJ900101HDFRPN07')
   AND fecha_baja IS NULL;

-- Defunción registrada directamente. Automático: se borran sus citas programadas posteriores y se dan de baja su
-- afiliación, sus vínculos de beneficiario y su adscripción
UPDATE derechohabiente SET fecha_defuncion = CURRENT_DATE WHERE curp = 'PELJ900101HDFRPN07';
```

La defunción se rechaza si la persona ya tiene atenciones o incapacidades posteriores a esa fecha.

Dos efectos que la revisión en bloque (§12) señala:
- **Incapacidades.** Una incapacidad necesita un empleo vigente al iniciar. Si la baja de la afiliación es el mismo
  día en que empieza una incapacidad, la incapacidad queda sin empleo: da la baja después.
- **Beneficiarios.** Con la defunción del titular, sus beneficiarios pierden el derecho ese día; con su baja
  laboral, ocho semanas después. Cancela sus citas posteriores, o regístrales su propia afiliación.

## 12. Comprobar que todo quedó consistente

Los disparadores revisan cada fila al escribirla. Las reglas sobre el conjunto las revisan funciones en bloque;
todas deben dar 0:
- toda receta con medicamentos;
- toda urgencia con triage;
- estancias sin huecos de cama;
- la coherencia clínica.

```sql
SELECT * FROM fn_revisar_reglas()       WHERE violaciones > 0;
SELECT * FROM fn_revisar_cardinalidad() WHERE violaciones > 0;
SELECT * FROM fn_revisar_coherencia()   WHERE violaciones > 0;
SELECT * FROM fn_revisar_clinica()      WHERE violaciones > 0;
```

**Fecha de corte.** Con los datos ficticios, la fecha de corte es la de la última cita ya ocurrida (2 de diciembre
de 2026). Si capturas una cita atendida posterior, la fecha de corte avanza. Entonces las citas ficticias que siguen
`programada` entre ambas fechas aparecen en «Cita programada en el pasado…»: márcalas como atendidas, canceladas o
`no_asistio`.

## 13. Errores frecuentes

| Mensaje (resumido) | Qué falta |
|---|---|
| `no tiene derecho a servicio médico el …` | una afiliación vigente ese día, o el vínculo de beneficiario con un titular afiliado |
| `El médico … trabaja en otra unidad médica` | elegir un médico cuyo consultorio esté en la unidad de la cita (`v_empleado.unidad_medica_id`) |
| `Una cita futura no puede estar en atención…` | la `fecha_hora` de la cita aún no llega |
| `…quedó atendida con su nota médica sin diagnóstico` | actualizar `nota_medica.diagnostico` antes de dar la cita por atendida |
| `La cita … no puede emitir receta` (o estudio, ingreso, incapacidad) | la cita debe estar en atención o atendida |
| `no es de un área de urgencias: no lleva triage` (o egreso) | el triage y el egreso de urgencias solo van en citas de áreas de urgencias |
| `violates check constraint "ck_cita_egreso_con_destino"` | `fecha_hora_egreso_urgencias` y `destino_urgencias` van juntos |
| `violates check constraint "ck_solicitud_estudio_cancelacion"` | una solicitud admitida ya no se cancela |
| `El agregado médico … no corresponde` | revisar sexo (`M`/`F`) y año de nacimiento en el agregado |
| `violates unique constraint` | folio, NSS con agregado o número ya usados; o un segundo registro del mismo tipo para la misma CURP (`uq_derechohabiente_curp_tipo_registro`) |
| `La CURP … ya está registrada con otros datos personales` | el segundo registro de una persona debe traer su mismo nombre, sexo, nacimiento y tipo de sangre |

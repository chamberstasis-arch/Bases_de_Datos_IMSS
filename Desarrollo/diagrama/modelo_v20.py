#!/usr/bin/env python3
"""Modelo relacional v20 y generador de su diagrama.

Fuente única de Desarrollo/diagrama/IMSS_relacional_v20.drawio (se copia a modelo/, contra el que construir.py compara
la base) y de las tablas de columnas de Desarrollo/12_guia_relacional_v20.md. Parte de v19 (v18 más la cita en que se
realiza cada estudio, detalle_solicitud.cita_id) y de la respuesta al profesor sobre estudio.area_medica_id; en verde,
solo lo que cambia en v20: el estudio guarda su tipo (laboratorio o gabinete) y ya no un área, y (11 de diciembre)
receta e incapacidad vuelven a tener ID (M1). El medicamento queda como en v19 (M6). Las restricciones nuevas (PR del equipo, 10 de diciembre) no son columnas: van
en «Restricciones» y «Cambios» de cada tabla. Si cambia el modelo, se
cambia aquí y se vuelve a generar:

    python3 Desarrollo/diagrama/modelo_v20.py

No usa la base ni el contenedor. Los módulos solo agrupan en el diagrama: en la base todas las tablas van en un
solo esquema (public).
"""
import collections
import os
import re
from html import escape

AQUI = os.path.dirname(os.path.abspath(__file__))
DRAWIO = os.path.join(AQUI, 'IMSS_relacional_v20.drawio')
GUIA = os.path.join(os.path.dirname(AQUI), '12_guia_relacional_v20.md')

# --------------------------------------------------------------------------------------------- módulos
MODULOS = {  # clave: (título, color de v15, columnas de tablas dentro del recuadro)
    'afiliacion': ('Afiliación', '#FFF2CC', [['patron', 'modalidad'], ['registro_patronal', 'afiliacion']]),
    'organizacion': ('Organización y unidades médicas', '#E1FBFC', [
        ['subdelegacion', 'organo_desconcentrado'], ['unidad_medica', 'tipo_unidad_medica'],
        ['area_unidad', 'area_medica'], ['consultorio']]),
    'personal': ('Personal', '#D4F1F0', [['empleado', 'especialidad']]),
    'derechohabiencia': ('Derechohabiencia', '#E1D5E7', [['beneficiario', 'adscripcion'], ['derechohabiente']]),
    'consulta': ('Consulta y urgencias', '#F8CECC', [['cita', 'triage']]),
    'expediente': ('Expediente clínico', '#E8F0D8', [['expediente'], ['nota_medica', 'signos_vitales']]),
    'laboratorio': ('Laboratorio y gabinete', '#FFE6CC', [
        ['solicitud_estudio', 'detalle_solicitud'], ['estudio', 'resultado'], ['detalle_estudio', 'parametro']]),
    'farmacia': ('Farmacia', '#D5E8D4', [['medicamento', 'farmacia'], ['receta', 'detalle_receta', 'surtido']]),
    'incapacidad': ('Incapacidades', '#EDE5D3', [['incapacidad']]),
    'hospitalizacion': ('Hospitalización', '#FADBE7', [['ingreso', 'egreso'], ['medico_trata', 'asigna', 'cama']]),
}
# Mismo acomodo que v19 (módulos y tablas en el mismo lugar), para no reaprender el dibujo
FILAS = [['afiliacion', 'organizacion'],
         ['derechohabiencia', 'consulta', 'personal', 'laboratorio'],
         ['expediente', 'farmacia', 'incapacidad', 'hospitalizacion']]

TEL = "telefono ~ '^[0-9]{10}$'"
CORREO = "correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\\.[^@[:space:]]+$'"
CP = "codigo_postal ~ '^[0-9]{5}$'"
CURP = "curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'"
NOTA = 'Restricciones nuevas: '          # marca los textos de restricciones nuevas; en v20 se juntan en «Cambios»

# --------------------------------------------------------------------------------------------- tablas
# Columna: (nombre, tipo, marcas, nota). Marcas: PK, FK:tabla, NN, UQ, GEN, NUEVO (nuevo, movido o renombrado).
# Tabla: módulo, responsabilidad (una frase), columnas, restricciones, cambios respecto a hoy.
T = collections.OrderedDict()


def tabla(nombre, modulo, responsabilidad, columnas, reglas=(), cambios=()):
    T[nombre] = dict(modulo=modulo, resp=responsabilidad, cols=columnas, reglas=list(reglas), cambios=list(cambios))


# ---- Organización
tabla('organo_desconcentrado', 'organizacion', 'De quién depende una unidad médica: una delegación (OOAD) o una UMAE', [
    ('organo_id', 'SERIAL', 'PK', ''),
    ('tipo', 'VARCHAR(4)', 'NN NUEVO', "'OOAD' o 'UMAE'; sustituye a las tablas ooad y umae"),
    ('nombre', 'VARCHAR(120)', 'NN UQ', ''),
    ('nombre_director', 'VARCHAR(120)', 'NUEVO', 'viene de ooad.nombre_director y umae.director'),
    ('telefono', 'VARCHAR(15)', 'NUEVO', 'viene de ooad y umae'),
    ('estado', 'VARCHAR(40)', 'NUEVO', 'solo OOAD: entidad que atiende (antes ooad.estado_ubicacion)'),
    ('especialidad_principal', 'VARCHAR(80)', 'NUEVO', 'solo UMAE (antes umae.especialidad_principal)'),
], ["tipo IN ('OOAD', 'UMAE')", "(tipo = 'OOAD') = (estado IS NOT NULL)",
    "tipo = 'UMAE' OR especialidad_principal IS NULL", TEL],
   ['Absorbe `ooad` y `umae`: sin el nombre repetido ni el domicilio de la UMAE (es el de su unidad médica), a '
    'cada subtipo le quedaba una columna.'])

tabla('subdelegacion', 'organizacion', 'Oficina de trámites de una delegación', [
    ('subdelegacion_id', 'SERIAL', 'PK', ''),
    ('ooad_id', 'INTEGER', 'FK:organo_desconcentrado NN', 'apunta a un órgano de tipo OOAD'),
    ('nombre', 'VARCHAR(120)', 'NN', ''),
    ('municipio', 'VARCHAR(80)', 'NN', ''),
    ('telefono', 'VARCHAR(15)', '', ''),
], [TEL], ['`ooad_id` apunta a `organo_desconcentrado`. Que sea un OOAD lo cuida la aplicación.'])

tabla('tipo_unidad_medica', 'organizacion', 'Clase de unidad médica y su nivel de atención', [
    ('clave', 'VARCHAR(10)', 'PK NUEVO', 'sustituye a tipo_unidad_medica_id'),
    ('nombre', 'VARCHAR(80)', 'NN', ''),
    ('nivel_atencion', 'SMALLINT', 'NN', '1, 2 o 3'),
], ['nivel_atencion IN (1, 2, 3)'], ['Sin cambios: 36 clases con datos propios.'])

tabla('unidad_medica', 'organizacion', 'Un lugar del IMSS que atiende pacientes', [
    ('unidad_medica_id', 'SERIAL', 'PK', ''),
    ('tipo_unidad_medica_clave', 'VARCHAR(10)', 'FK:tipo_unidad_medica NN NUEVO', 'antes tipo_unidad_medica_id'),
    ('organo_id', 'INTEGER', 'FK:organo_desconcentrado NN', ''),
    ('numero_unidad', 'VARCHAR(10)', 'NN UQ', ''),
    ('nombre', 'VARCHAR(120)', 'NN', ''),
    ('hora_apertura', 'TIME', '', ''),
    ('hora_cierre', 'TIME', '', ''),
    ('calle', 'VARCHAR(120)', 'NN', ''),
    ('numero_exterior', 'VARCHAR(10)', 'NN NUEVO', 'antes «numero»'),
    ('colonia', 'VARCHAR(80)', 'NN', ''),
    ('codigo_postal', 'CHAR(5)', 'NN', ''),
    ('ciudad', 'VARCHAR(80)', '', ''),
    ('municipio', 'VARCHAR(80)', 'NN', ''),
    ('estado', 'VARCHAR(40)', 'NN', ''),
    ('telefono', 'VARCHAR(15)', '', ''),
], ['hora_cierre IS NULL OR hora_cierre > hora_apertura', CP, TEL],
   ['`numero` se renombra `numero_exterior`, como en `derechohabiente`: junto a `numero_unidad` se confundía.'])

tabla('area_medica', 'organizacion', 'Tipo de servicio (Medicina Familiar, Urgencias, Laboratorio…)', [
    ('area_medica_id', 'SERIAL', 'PK', ''),
    ('nombre', 'VARCHAR(80)', 'NN UQ', ''),
    ('descripcion', 'TEXT', '', ''),
    ('categoria', 'VARCHAR(20)', 'NN', "lista con 'medicina_familiar' nuevo"),
    ('admite_camas', 'BOOLEAN', 'NN', 'dato del servicio; no genera disparador'),
], ["categoria IN ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion', 'laboratorio', "
    "'gabinete', 'farmacia', 'administrativa')"],
   ["`categoria` gana el valor `'medicina_familiar'` (el área «Medicina Familiar» deja `'consulta_externa'`). "
    'Así el tipo de cita sale del área y `cita.tipo` se quita.'])

tabla('area_unidad', 'organizacion', 'Un servicio instalado en una unidad médica', [
    ('area_unidad_id', 'SERIAL', 'PK', ''),
    ('unidad_medica_id', 'INTEGER', 'FK:unidad_medica NN', ''),
    ('area_medica_id', 'INTEGER', 'FK:area_medica NN', ''),
    ('piso_ala', 'VARCHAR(40)', '', ''),
    ('estatus', 'VARCHAR(15)', 'NN', ''),
], ["estatus IN ('activa', 'inactiva', 'en_remodelacion')",
    'UNIQUE NULLS NOT DISTINCT (unidad_medica_id, area_medica_id, piso_ala)'], ['Sin cambios.'])

tabla('consultorio', 'organizacion', 'Cuarto de consulta o de trabajo dentro de un servicio', [
    ('consultorio_id', 'SERIAL', 'PK', ''),
    ('area_unidad_id', 'INTEGER', 'FK:area_unidad NN', ''),
    ('numero', 'VARCHAR(10)', 'NN', ''),
], ['UNIQUE (area_unidad_id, numero)'],
   ['Lo usan `adscripcion` (el consultorio de la persona) y `empleado` (donde trabaja): con el turno, dicen qué '
    'médico atiende a cada derechohabiente. También son consultorios los cuartos de trabajo de los servicios sin '
    'consulta (laboratorio, gabinete, farmacia, oficinas): así todo empleado tiene área y unidad.'])

# ---- Personal
tabla('especialidad', 'personal', 'Especialidad médica', [
    ('especialidad_id', 'SERIAL', 'PK', ''),
    ('nombre', 'VARCHAR(80)', 'NN UQ', ''),
], [], ['Sin cambios: 75 valores, demasiados para un CHECK.'])

tabla('empleado', 'personal', 'Persona que trabaja en el IMSS', [
    ('matricula', 'VARCHAR(12)', 'PK NUEVO', 'sustituye a empleado_id'),
    ('consultorio_id', 'INTEGER', 'FK:consultorio NUEVO', 'donde está adscrito; su área y su unidad son las del consultorio'),
    ('especialidad_id', 'INTEGER', 'FK:especialidad', ''),
    ('curp', 'CHAR(18)', 'NN UQ', ''),
    ('nombres', 'VARCHAR(80)', 'NN', ''),
    ('primer_apellido', 'VARCHAR(60)', 'NN', ''),
    ('segundo_apellido', 'VARCHAR(60)', '', ''),
    ('puesto', 'VARCHAR(40)', 'NN', ''),
    ('tipo_contrato', 'VARCHAR(20)', 'NN', ''),
    ('turno', 'VARCHAR(10)', 'NN NUEVO', 'los de adscripcion.turno, más el nocturno (urgencias y hospital)'),
    ('cedula_profesional', 'VARCHAR(10)', 'UQ', ''),
    ('cedula_especialidad', 'VARCHAR(10)', 'UQ', ''),
    ('telefono', 'VARCHAR(15)', '', ''),
    ('correo_electronico', 'VARCHAR(100)', '', ''),
], [CURP, "puesto IN ('medico', 'enfermeria', 'laboratorista', 'tecnico_radiologo', 'quimico', 'farmaceutico', "
          "'asistente_medica', 'trabajo_social', 'administrativo')",
    "tipo_contrato IN ('base', 'confianza', 'eventual', 'sustituto', 'residente')",
    "turno IN ('matutino', 'vespertino', 'nocturno')",
    "puesto <> 'medico' OR cedula_profesional IS NOT NULL",
    'especialidad_id IS NULL OR cedula_especialidad IS NOT NULL', TEL, CORREO,
    'right(curp, 1) = fn_curp_digito(curp)', "btrim(nombres) <> '' AND btrim(primer_apellido) <> ''"],
   [NOTA + 'el dígito verificador de la CURP y nombre no vacío.',
    '`area_unidad_id` se cambia por `consultorio_id`: el empleado está adscrito a un consultorio y su área es la del '
    'consultorio. Así no queda el triángulo empleado–consultorio–área.',
    '`turno` vuelve, con CHECK. El médico familiar de un derechohabiente es el del consultorio y turno de su '
    'adscripción vigente.',
    'Sin UNIQUE (consultorio_id, turno): la tabla guarda también al personal que ya dejó la plaza (no tiene fecha de '
    'baja), así que en un consultorio y turno hay varios médicos a lo largo de los años.'])

# ---- Derechohabiencia
tabla('derechohabiente', 'derechohabiencia', 'Persona con derecho a atención médica', [
    ('derechohabiente_id', 'SERIAL', 'PK', ''),
    ('nss', 'CHAR(11)', 'NN NUEVO', 'el beneficiario lleva el NSS de su titular'),
    ('agregado_medico', 'VARCHAR(10)', 'NN NUEVO', 'solo aquí; en un registro de beneficiario se recalcula con cada '
                                                   'registro nuevo en beneficiario'),
    ('curp', 'CHAR(18)', 'NN NUEVO', 'sin UNIQUE de la columna: hasta dos registros por persona, uno de cada clase (el índice único usa la clase del agregado médico)'),
    ('nombres', 'VARCHAR(80)', 'NN', ''),
    ('primer_apellido', 'VARCHAR(60)', 'NN', ''),
    ('segundo_apellido', 'VARCHAR(60)', '', ''),
    ('sexo', 'CHAR(1)', 'NN', ''),
    ('fecha_nacimiento', 'DATE', 'NN', ''),
    ('lugar_nacimiento', 'VARCHAR(40)', '', ''),
    ('fecha_alta', 'DATE', 'NN NUEVO', 'alta en el IMSS (antes registro_beneficiario.fecha_alta)'),
    ('fecha_defuncion', 'DATE', 'NUEVO', 'faltaba'),
    ('tipo_sangre', 'VARCHAR(3)', 'NUEVO', 'viene de expediente'),
    ('calle', 'VARCHAR(120)', 'NN', ''),
    ('numero_exterior', 'VARCHAR(10)', 'NN', ''),
    ('numero_interior', 'VARCHAR(10)', '', ''),
    ('colonia', 'VARCHAR(80)', 'NN', ''),
    ('codigo_postal', 'CHAR(5)', 'NN', ''),
    ('ciudad', 'VARCHAR(80)', '', ''),
    ('municipio', 'VARCHAR(80)', 'NN', ''),
    ('estado', 'VARCHAR(40)', 'NN', ''),
    ('telefono', 'VARCHAR(15)', '', ''),
    ('correo_electronico', 'VARCHAR(100)', '', ''),
], ['UNIQUE (nss, agregado_medico)',
    'UNIQUE (curp, fn_es_asegurado(agregado_medico))  (índice con expresión: a lo más un registro de asegurado y uno de beneficiario por persona)',
    "nss ~ '^[0-9]{11}$'", CURP, "sexo IN ('H', 'M')",
    'fecha_nacimiento <= CURRENT_DATE', 'fecha_alta >= fecha_nacimiento',
    'fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento',
    "tipo_sangre IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')", CP, TEL, CORREO,
    'right(nss, 1) = fn_nss_digito(nss)  (Luhn)', 'right(curp, 1) = fn_curp_digito(curp)',
    "substr(curp, 5, 6) = to_char(fecha_nacimiento, 'YYMMDD') AND substr(curp, 11, 1) = sexo",
    "(substr(curp, 17, 1) ~ '[0-9]') = (fecha_nacimiento < DATE '2000-01-01')  (la posición 17 es dígito antes del 2000 y letra desde el 2000)",
    "btrim(nombres) <> '' AND btrim(primer_apellido) <> '' AND btrim(calle) <> '' AND btrim(numero_exterior) <> '' "
    "AND btrim(colonia) <> '' AND btrim(municipio) <> '' AND btrim(estado) <> ''"],
   [NOTA + 'los dígitos verificadores del NSS (Luhn) y de la CURP, la CURP con la fecha de nacimiento, el siglo '
    '(posición 17) y el sexo de la persona, y nombre y domicilio no vacíos.',
    'Absorbe `asegurado` (NSS) y el subtipo vacío `beneficiario`.',
    'Se quitan `identificado` y `senas_particulares` (el paciente sin identificar queda fuera del alcance) y `estatus` '
    '(la vigencia se calcula). Recibe `tipo_sangre` de `expediente`.',
    'Todo lo que era obligatorio «si está identificado» vuelve a ser `NOT NULL`.',
    'v17: `curp` deja de ser UNIQUE. Una persona física puede tener dos registros, uno como asegurado (su NSS) y otro '
    'como beneficiario (el NSS de su titular), cada uno con su expediente: hasta dos expedientes. Un índice único '
    'sobre la CURP y el tipo de registro (el final del agregado médico) impide un tercero. Los datos personales de '
    'los dos registros coinciden (disparador), y las reglas de una persona (citas a la misma hora, un ingreso '
    'abierto, incapacidades sin traslape) se revisan por CURP.'])

tabla('beneficiario', 'derechohabiencia', 'Quién es beneficiario de quién y con qué parentesco, con historial', [
    ('beneficiario_id', 'SERIAL', 'PK', ''),
    ('titular_id', 'INTEGER', 'FK:derechohabiente NN NUEVO', 'quien da el derecho (antes asegurado_id)'),
    ('familiar_id', 'INTEGER', 'FK:derechohabiente NN NUEVO', 'quien lo recibe (antes beneficiario_id)'),
    ('parentesco', 'VARCHAR(4)', 'NN', ''),
    ('fecha_alta', 'DATE', 'NN NUEVO', 'alta del registro; el más reciente da NSS y agregado al familiar'),
    ('fecha_baja', 'DATE', 'NUEVO', 'fin del vínculo (antes fecha_fin_vigencia)'),
], ['UNIQUE (titular_id, familiar_id) WHERE fecha_baja IS NULL  (índice parcial: un registro vigente por pareja)',
    'titular_id <> familiar_id', 'fecha_baja IS NULL OR fecha_baja >= fecha_alta',
    "parentesco IN ('CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR')",
    "EXCLUDE USING gist (titular_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('CONY', 'CONC', 'UCIV'))",
    "EXCLUDE USING gist (titular_id WITH =, parentesco WITH =, daterange(fecha_alta, fecha_baja) WITH &&) WHERE (parentesco IN ('PADR', 'MADR'))",
    'EXCLUDE USING gist (familiar_id WITH =, daterange(fecha_alta, fecha_baja) WITH &&)'],
   [NOTA + 'a lo más una pareja, un padre y una madre a la vez por titular, también en el historial (exclusión de periodos que se traslapan).',
    'Es `registro_beneficiario` renombrada; sus dos llaves van a `derechohabiente`.',
    '`fecha_alta` pasa a `derechohabiente`.'])

tabla('adscripcion', 'derechohabiencia', 'Consultorio y turno asignados a la persona, con historial', [
    ('adscripcion_id', 'SERIAL', 'PK', ''),
    ('derechohabiente_id', 'INTEGER', 'FK:derechohabiente NN', ''),
    ('consultorio_id', 'INTEGER', 'FK:consultorio NN', ''),
    ('turno', 'VARCHAR(10)', 'NN', ''),
    ('fecha_inicio', 'DATE', 'NN', ''),
    ('fecha_fin', 'DATE', '', ''),
], ["turno IN ('matutino', 'vespertino')", 'fecha_fin IS NULL OR fecha_fin >= fecha_inicio',
    'UNIQUE (derechohabiente_id) WHERE fecha_fin IS NULL  (índice parcial: una adscripción vigente)'],
   ['Sin cambios. El turno del derechohabiente vive aquí (con historial), con su CHECK.'])

# ---- Afiliación
tabla('patron', 'afiliacion', 'Quien paga cuotas por sus trabajadores', [
    ('patron_id', 'SERIAL', 'PK', ''),
    ('rfc', 'VARCHAR(13)', 'NN UQ', ''),
    ('razon_social', 'VARCHAR(150)', 'NN', ''),
    ('calle', 'VARCHAR(120)', 'NN', ''),
    ('numero_exterior', 'VARCHAR(10)', 'NN NUEVO', 'antes «numero»'),
    ('colonia', 'VARCHAR(80)', 'NN', ''),
    ('codigo_postal', 'CHAR(5)', 'NN', ''),
    ('ciudad', 'VARCHAR(80)', '', ''),
    ('municipio', 'VARCHAR(80)', 'NN', ''),
    ('estado', 'VARCHAR(40)', 'NN', ''),
    ('telefono', 'VARCHAR(15)', '', ''),
    ('correo_electronico', 'VARCHAR(100)', '', ''),
], ["rfc ~ '^[A-ZÑ&]{3,4}[0-9]{6}[A-Z0-9]{3}$'", CP, TEL, CORREO],
   ['`numero` se renombra `numero_exterior`, como en `derechohabiente`.'])

tabla('registro_patronal', 'afiliacion', 'Alta de un patrón ante una subdelegación', [
    ('registro_patronal_id', 'SERIAL', 'PK', ''),
    ('patron_id', 'INTEGER', 'FK:patron NN', ''),
    ('subdelegacion_id', 'INTEGER', 'FK:subdelegacion NN', ''),
    ('numero_registro', 'CHAR(11)', 'NN UQ', ''),
    ('clase', 'SMALLINT', 'NN', 'clase de riesgo'),
    ('fraccion', 'VARCHAR(5)', 'NN', ''),
    ('prima', 'NUMERIC(7,5)', 'NN', ''),
    ('estatus', 'VARCHAR(12)', 'NN NUEVO', 'antes «estado»'),
], ['clase BETWEEN 1 AND 5', 'prima BETWEEN 0.00500 AND 0.15000', "estatus IN ('vigente', 'suspendido', 'baja')"],
   ['`estado` se renombra `estatus`: en las demás tablas «estado» es la entidad federativa.'])

tabla('modalidad', 'afiliacion', 'Tipo de aseguramiento (10, 13, 40…)', [
    ('clave', 'VARCHAR(5)', 'PK NUEVO', 'sustituye a modalidad_id'),
    ('regimen', 'VARCHAR(20)', 'NN', ''),
    ('descripcion', 'TEXT', '', ''),
    ('permite_beneficiarios', 'BOOLEAN', 'NN', 'dato de la ley; no genera disparador'),
], ["regimen IN ('obligatorio', 'voluntario')"], ['Sin cambios.'])

tabla('afiliacion', 'afiliacion', 'Relación laboral (o voluntaria) que da el derecho', [
    ('afiliacion_id', 'SERIAL', 'PK', ''),
    ('derechohabiente_id', 'INTEGER', 'FK:derechohabiente NN NUEVO', 'antes asegurado_id'),
    ('registro_patronal_id', 'INTEGER', 'FK:registro_patronal NN', ''),
    ('modalidad_clave', 'VARCHAR(5)', 'FK:modalidad NN NUEVO', 'antes modalidad_id'),
    ('puesto_trabajo', 'VARCHAR(80)', '', ''),
    ('fecha_alta', 'DATE', 'NN NUEVO', 'aviso de alta; antes fecha_inicio_vigencia'),
    ('fecha_fin_vigencia', 'DATE', '', 'cuotas pagadas hasta (voluntarios)'),
    ('fecha_baja', 'DATE', '', 'aviso de baja'),
], ['fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= fecha_alta',
    'fecha_baja IS NULL OR fecha_baja >= fecha_alta',
    'UNIQUE (derechohabiente_id, registro_patronal_id) WHERE fecha_baja IS NULL  (índice parcial)'],
   ['`asegurado_id` pasa a `derechohabiente_id`: asegurado es quien tiene afiliaciones.',
    '`fecha_inicio_vigencia` se renombra `fecha_alta`: el patrón presenta avisos de alta y de baja.'])

# ---- Consulta
tabla('cita', 'consulta', 'Una atención a una persona en un servicio', [
    ('cita_id', 'SERIAL', 'PK', ''),
    ('derechohabiente_id', 'INTEGER', 'FK:derechohabiente NN', 'de quién es la atención'),
    ('area_unidad_id', 'INTEGER', 'FK:area_unidad NN', 'servicio donde se atiende'),
    ('empleado_matricula', 'VARCHAR(12)', 'FK:empleado NUEVO', 'médico que atiende; vacío en las citas de laboratorio y gabinete'),
    ('fecha_hora', 'TIMESTAMP', 'NN', ''),
    ('motivo', 'TEXT', '', ''),
    ('estatus', 'VARCHAR(12)', 'NN', ''),
    ('fecha_hora_egreso_urgencias', 'TIMESTAMP', 'NUEVO', 'solo urgencias: salida del servicio (antes urgencia)'),
    ('destino_urgencias', 'VARCHAR(20)', 'NUEVO', 'solo urgencias: a dónde salió (antes urgencia.destino)'),
], ["estatus IN ('programada', 'en_atencion', 'atendida', 'cancelada', 'no_asistio')",
    "destino_urgencias IN ('alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria', 'defuncion')",
    '(fecha_hora_egreso_urgencias IS NULL) = (destino_urgencias IS NULL)',
    'fecha_hora_egreso_urgencias IS NULL OR fecha_hora_egreso_urgencias >= fecha_hora',
    "fecha_hora_egreso_urgencias IS NULL OR estatus = 'atendida'",
    'egreso y destino solo en citas de urgencias (disparador: el tipo sale del área)'],
   ['Absorbe la tabla `urgencia`: `fecha_hora_egreso_urgencias` y `destino_urgencias`, opcionales, con CHECK (van '
    'juntos, el egreso no es anterior a la cita y solo una cita atendida tiene egreso). Que solo las citas de '
    'urgencias los lleven lo cuida un disparador.'])

tabla('triage', 'consulta', 'Clasificación de gravedad al llegar a urgencias', [
    ('triage_id', 'SERIAL', 'PK', ''),
    ('cita_id', 'INTEGER', 'FK:cita NN NUEVO', 'antes apuntaba a urgencia; 0..N por cita de urgencias'),
    ('fecha_hora_inicio', 'TIMESTAMP', 'NN', ''),
    ('fecha_hora_fin', 'TIMESTAMP', '', ''),
    ('color', 'VARCHAR(8)', 'NN', ''),
    ('apertura_ocular', 'SMALLINT', '', 'Glasgow'),
    ('respuesta_verbal', 'SMALLINT', '', 'Glasgow'),
    ('respuesta_motora', 'SMALLINT', '', 'Glasgow'),
], ["color IN ('rojo', 'naranja', 'amarillo', 'verde', 'azul')", 'apertura_ocular BETWEEN 1 AND 4',
    'respuesta_verbal BETWEEN 1 AND 5', 'respuesta_motora BETWEEN 1 AND 6',
    'fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio',
    'num_nulls(apertura_ocular, respuesta_verbal, respuesta_motora) IN (0, 3)  (Glasgow completo o sin Glasgow)'],
   [NOTA + 'la escala de Glasgow va completa o no va.',
    '`cita_id` apunta a `cita` (ya no existe `urgencia`). Que la cita sea de urgencias lo cuida un disparador.'])

# ---- Expediente clínico
tabla('expediente', 'expediente', 'Carpeta clínica de una persona: se abre una vez y se conserva', [
    ('expediente_id', 'SERIAL', 'PK', ''),
    ('derechohabiente_id', 'INTEGER', 'FK:derechohabiente NN UQ', 'uno por persona'),
    ('fecha_apertura', 'DATE', 'NN', ''),
], ['fecha_apertura <= CURRENT_DATE'],
   ['Se queda, como aprobó el profesor: ligado al derechohabiente y con su fecha de apertura. Pierde `tipo_sangre` '
    '(pasa a `derechohabiente`) y las alergias y padecimientos (fuera del alcance).',
    'Su responsabilidad es guardar las notas médicas del paciente (reglas de negocio y NOM-004): cada nota lo '
    'referencia con `expediente_id`.'])

tabla('nota_medica', 'expediente', 'Lo que el médico escribe de una atención', [
    ('nota_medica_id', 'SERIAL', 'PK', ''),
    ('cita_id', 'INTEGER', 'FK:cita NN NUEVO', 'antes en nota_consulta y nota_urgencia'),
    ('expediente_id', 'INTEGER', 'FK:expediente NN', 'el expediente que la guarda'),
    ('empleado_matricula', 'VARCHAR(12)', 'FK:empleado NN NUEVO', 'quien la elabora y firma'),
    ('tipo', 'VARCHAR(20)', 'NN NUEVO', 'antes tipo_nota_id'),
    ('fecha_hora', 'TIMESTAMP', 'NN', ''),
    ('sintomas', 'TEXT', '', ''),
    ('diagnostico', 'TEXT', 'NN', ''),
    ('pronostico', 'TEXT', '', ''),
    ('recomendaciones', 'TEXT', '', ''),
], ["tipo IN ('historia_clinica', 'inicial', 'evolucion', 'interconsulta', 'referencia_traslado', "
    "'contrarreferencia', 'control_prenatal', 'control_nino_sano', 'control_cronico', 'salud_trabajo', "
    "'choque_reanimacion', 'observacion', 'egreso')", "btrim(diagnostico) <> ''"],
   [NOTA + 'diagnóstico no vacío.',
    'Una sola tabla de notas: absorbe `nota_consulta` y `nota_urgencia` y se pega a la cita.',
    'Conserva `expediente_id`: el expediente guarda las notas del paciente, y la nota es el resultado de su cita '
    '(`cita_id`). Las dos deben ser de la misma persona (circuito justificado; lo exige un disparador).',
    '`empleado_id` se conserva: la NOM-004 (5.10) pide en toda nota el nombre de quien la elabora, y la de '
    'interconsulta la escribe el médico consultado, no el de la cita.',
    '`tipo_nota` pasa a la columna `tipo`: 13 valores, porque «de urgencias» sale de la cita.'])

tabla('signos_vitales', 'expediente', 'Una toma de signos vitales y somatometría durante una atención', [
    ('signos_vitales_id', 'SERIAL', 'PK NUEVO', ''),
    ('cita_id', 'INTEGER', 'FK:cita NN NUEVO', ''),
    ('fecha_hora', 'TIMESTAMP', 'NN NUEVO', ''),
    ('peso', 'NUMERIC(5,2)', 'NUEVO', 'kg'),
    ('talla', 'NUMERIC(3,2)', 'NUEVO', 'm'),
    ('presion_sistolica', 'SMALLINT', 'NUEVO', 'mmHg; antes presion_arterial «120/80»'),
    ('presion_diastolica', 'SMALLINT', 'NUEVO', 'mmHg'),
    ('temperatura', 'NUMERIC(4,1)', 'NUEVO', '°C'),
    ('frecuencia_cardiaca', 'SMALLINT', 'NUEVO', 'lpm'),
    ('frecuencia_respiratoria', 'SMALLINT', 'NUEVO', 'rpm; faltaba (NOM-004 6.1.2)'),
    ('glucosa', 'SMALLINT', 'NUEVO', 'mg/dL'),
    ('saturacion_oxigeno', 'SMALLINT', 'NUEVO', '%'),
    ('imc', 'NUMERIC(5,2)', 'GEN NUEVO', 'peso / talla²'),
], ['peso > 0 AND peso <= 400', 'talla BETWEEN 0.30 AND 2.50', 'presion_sistolica BETWEEN 50 AND 300',
    'presion_diastolica BETWEEN 20 AND 200', 'presion_diastolica < presion_sistolica',
    'temperatura BETWEEN 30 AND 45', 'frecuencia_cardiaca BETWEEN 20 AND 250',
    'frecuencia_respiratoria BETWEEN 4 AND 80', 'glucosa BETWEEN 10 AND 1000',
    'saturacion_oxigeno BETWEEN 0 AND 100', '(presion_sistolica IS NULL) = (presion_diastolica IS NULL)',
    'num_nonnulls(peso, talla, presion_sistolica, presion_diastolica, temperatura, frecuencia_cardiaca, '
    'frecuencia_respiratoria, glucosa, saturacion_oxigeno) > 0  (al menos una medida)',
    'imc GENERATED ALWAYS AS (CASE WHEN talla > 0 THEN round(peso / (talla * talla), 2) END) STORED'],
   [NOTA + 'la presión se toma completa y cada toma lleva al menos una medida.',
    'Tabla nueva: el único lugar de los signos vitales. No es un catálogo: cada fila es una medición, con su hora. '
    'Junta los 7 que estaban repetidos en `triage` y `nota_consulta`; cada triage o nota deja su propia toma.',
    'Gana `frecuencia_respiratoria`, que pide la NOM-004 y no estaba.'])

# ---- Farmacia
tabla('medicamento', 'farmacia', 'Medicamento del cuadro básico', [
    ('medicamento_id', 'SERIAL', 'PK', ''),
    ('nombre', 'VARCHAR(120)', 'NN', ''),
    ('presentacion', 'VARCHAR(80)', 'NN', ''),
    ('via_administracion', 'VARCHAR(20)', 'NN', ''),
], ['UNIQUE (nombre, presentacion)',
    "via_administracion IN ('oral', 'intravenosa', 'intramuscular', 'subcutanea', 'topica', 'inhalada', "
    "'oftalmica', 'otica', 'rectal', 'sublingual', 'transdermica', 'vaginal', 'nasal', 'subdermica', 'intraperitoneal', "
    "'intratecal', 'intrauterina', 'intravitrea', 'epidural', 'intravesical', 'intraarticular', 'intralesional', "
    "'intratraqueal', 'intradermica', 'bucal')"],
   ['M6 (10 de diciembre): v20 había añadido `dosis_maxima_dia`, `uso` y `riesgo_embarazo`; se quitaron antes de usarse '
    '(ninguna regla de la base las leía). Siguen en `datos/reglas/medicamentos.csv`, de donde el generador toma la '
    'dosis, el riesgo en el embarazo y si el medicamento es solo de urgencias.'])

tabla('farmacia', 'farmacia', 'Farmacia de una unidad médica: su área de categoría farmacia', [
    ('farmacia_id', 'SERIAL', 'PK NUEVO', ''),
    ('area_unidad_id', 'INTEGER', 'FK:area_unidad NN UQ NUEVO', 'el área de farmacia de la unidad; una farmacia por área'),
    ('nombre', 'VARCHAR(80)', 'NN NUEVO', ''),
], ["btrim(nombre) <> ''"],
   ['M2 (11 de diciembre): tabla nueva. Antes la farmacia de una receta se deducía de la unidad de la cita; con los surtidos '
    'en varias partes y en otra unidad (M7) hay que decir en cuál se entregó.'])

tabla('receta', 'farmacia', 'Prescripción emitida en una atención', [
    ('receta_id', 'SERIAL', 'PK NUEVO', 'vuelve a ser la llave (M1); antes lo era el folio'),
    ('folio', 'VARCHAR(20)', 'NN UQ NUEVO', 'el que se imprime en el documento'),
    ('cita_id', 'INTEGER', 'FK:cita NN', ''),
    ('fecha_expedicion', 'TIMESTAMP', 'NN', ''),
    ('fecha_vencimiento', 'DATE', 'NN NUEVO', 'M8: hasta cuándo se puede surtir (por partes si hace falta)'),
], ['fecha_expedicion::date <= CURRENT_DATE', 'fecha_vencimiento >= fecha_expedicion::date'],
   ['Se quitan `farmacia_id` (siempre la farmacia de la unidad de la cita: 10,264 de 10,264), `horas_limite` '
    '(siempre 72: política) y `fecha_hora_limite` (salía de ella).'])

tabla('detalle_receta', 'farmacia', 'Un medicamento recetado', [
    ('detalle_receta_id', 'SERIAL', 'PK', ''),
    ('receta_id', 'INTEGER', 'FK:receta NN NUEVO', 'M1: apunta al ID de la receta, no a su folio'),
    ('medicamento_id', 'INTEGER', 'FK:medicamento NN', ''),
    ('dosis', 'VARCHAR(40)', 'NN', ''),
    ('frecuencia', 'VARCHAR(40)', 'NN', ''),
    ('duracion_dias', 'SMALLINT', 'NN', ''),
    ('cantidad', 'SMALLINT', 'NN', ''),
], ['UNIQUE (receta_id, medicamento_id)', 'duracion_dias > 0', 'cantidad > 0', 'FK receta ON DELETE CASCADE',
    "btrim(dosis) <> '' AND btrim(frecuencia) <> ''"], [NOTA + 'dosis y frecuencia no vacías.'])

tabla('surtido', 'farmacia', 'Entrega de piezas de un medicamento recetado: cuánto, en qué farmacia y cuándo', [
    ('surtido_id', 'SERIAL', 'PK NUEVO', ''),
    ('detalle_receta_id', 'INTEGER', 'FK:detalle_receta NN NUEVO', ''),
    ('farmacia_id', 'INTEGER', 'FK:farmacia NN NUEVO', 'la farmacia que entregó'),
    ('fecha_hora', 'TIMESTAMP', 'NN NUEVO', ''),
    ('cantidad', 'SMALLINT', 'NN NUEVO', 'piezas entregadas en esa vez'),
], ['fecha_hora::date <= CURRENT_DATE', 'cantidad > 0'],
   ['M7 (11 de diciembre): tabla nueva. Un renglón puede surtirse en varias partes; lo entregado es la suma de sus surtidos. '
    'Sustituye a `receta.fecha_surtido` y `detalle_receta.cantidad_surtida`. Sin borrado en cascada: un surtido es una constancia.'])

# ---- Laboratorio y gabinete
tabla('estudio', 'laboratorio', 'Estudio de laboratorio o gabinete que se puede pedir', [
    ('estudio_id', 'SERIAL', 'PK', ''),
    ('tipo', 'VARCHAR(12)', 'NN NUEVO', 'laboratorio o gabinete'),
    ('nombre', 'VARCHAR(120)', 'NN UQ', ''),
    ('preparacion', 'TEXT', '', 'qué hace el paciente antes (ayuno…); antes «indicaciones»'),
], ["tipo IN ('laboratorio', 'gabinete')"],
   ['Vuelve `tipo` y se quita `area_medica_id` (reunión del 8 de diciembre, «este no va aquí»): el estudio no es de un '
    'área, lo pueden pedir y hacer varias. El área que lo pide sale de la cita de la solicitud, y la que lo realiza, de '
    'la cita de realización (`detalle_solicitud.cita_id`).'])

tabla('parametro', 'laboratorio', 'Valor que se mide y su rango de referencia', [
    ('parametro_id', 'SERIAL', 'PK', ''),
    ('nombre', 'VARCHAR(80)', 'NN', ''),
    ('unidad_medida', 'VARCHAR(20)', '', ''),
    ('sexo', 'CHAR(1)', 'NN', "H, M o A (ambos)"),
    ('edad_min', 'SMALLINT', 'NN', ''),
    ('edad_max', 'SMALLINT', '', ''),
    ('valor_ref_min', 'NUMERIC(10,3)', '', ''),
    ('valor_ref_max', 'NUMERIC(10,3)', '', ''),
    ('valor_ref_texto', 'VARCHAR(80)', '', ''),
], ['UNIQUE (nombre, sexo, edad_min)', "sexo IN ('H', 'M', 'A')", 'edad_min >= 0',
    'edad_max IS NULL OR edad_max >= edad_min',
    'valor_ref_min IS NULL OR valor_ref_max IS NULL OR valor_ref_min <= valor_ref_max',
    'num_nonnulls(valor_ref_min, valor_ref_max, valor_ref_texto) > 0  (algún valor de referencia)'],
   ['Sin cambios (simplificación que ya hizo el equipo).', NOTA + 'cada parámetro lleva algún valor de referencia.'])

tabla('detalle_estudio', 'laboratorio', 'Qué parámetros lleva un estudio', [
    ('detalle_estudio_id', 'SERIAL', 'PK', ''),
    ('estudio_id', 'INTEGER', 'FK:estudio NN', ''),
    ('parametro_id', 'INTEGER', 'FK:parametro NN', ''),
], ['UNIQUE (estudio_id, parametro_id)', 'FK estudio ON DELETE CASCADE'],
   ['Sin bloque_id: se eliminó la tabla bloque (la sección del informe es formato de entrega, no dato del modelo).'])

tabla('solicitud_estudio', 'laboratorio', 'Orden de estudios emitida en una atención', [
    ('folio', 'VARCHAR(20)', 'PK NUEVO', 'sustituye a solicitud_estudio_id'),
    ('cita_id', 'INTEGER', 'FK:cita NN', ''),
    ('fecha_orden', 'DATE', 'NN', ''),
    ('diagnostico_presuntivo', 'TEXT', 'NN', 'sospecha que motiva el estudio'),
    ('fecha_hora_admision', 'TIMESTAMP', '', 'primera admisión: la hora del primer estudio que se realiza; la llegada de cada cita es su estatus'),
    ('fecha_hora_cancelacion', 'TIMESTAMP', 'NUEVO', 'cuándo se canceló; el estatus se calcula (v_solicitud_estudio)'),
], ['fecha_hora_cancelacion IS NULL OR fecha_hora_admision IS NULL  (no se cancela una solicitud admitida)',
    'fecha_hora_cancelacion IS NULL OR fecha_hora_cancelacion::date >= fecha_orden', "btrim(diagnostico_presuntivo) <> ''"],
   [NOTA + 'diagnóstico presuntivo no vacío.',
    '`estatus` se cambia por `fecha_hora_cancelacion`: el estatus sale de la cancelación, la admisión y el avance de '
    'sus estudios, y se calcula en `v_solicitud_estudio`. Lo único que no se podía calcular era la cancelación.'])

tabla('detalle_solicitud', 'laboratorio', 'Un estudio pedido, quién lo hizo y su avance', [
    ('detalle_solicitud_id', 'SERIAL', 'PK', ''),
    ('solicitud_estudio_folio', 'VARCHAR(20)', 'FK:solicitud_estudio NN NUEVO', 'antes solicitud_estudio_id'),
    ('estudio_id', 'INTEGER', 'FK:estudio NN', ''),
    ('cita_id', 'INTEGER', 'FK:cita NUEVO', 'cita en que se realiza (vacía mientras no se agenda)'),
    ('empleado_realiza_matricula', 'VARCHAR(12)', 'FK:empleado NUEVO', 'antes empleado_realiza_id'),
    ('empleado_libera_matricula', 'VARCHAR(12)', 'FK:empleado NUEVO', 'antes empleado_libera_id'),
    ('metodo', 'VARCHAR(80)', '', ''),
    ('fecha_hora_realizacion', 'TIMESTAMP', '', ''),
    ('fecha_hora_liberacion', 'TIMESTAMP', 'NUEVO', 'antes «fecha_hora_validacion»'),
    ('fecha_hora_entrega', 'TIMESTAMP', '', ''),
    ('interpretacion', 'TEXT', 'NUEVO', 'informe de gabinete; lo escribe quien libera'),
    ('archivo', 'VARCHAR(255)', 'NUEVO', 'ruta de la imagen (DICOM) o del informe (PDF)'),
], ['UNIQUE (solicitud_estudio_folio, estudio_id)',
    'fecha_hora_realizacion IS NULL OR cita_id IS NOT NULL  (un estudio realizado tiene cita)',
    '(empleado_realiza_matricula IS NULL) = (fecha_hora_realizacion IS NULL)',
    '(empleado_libera_matricula IS NULL) = (fecha_hora_liberacion IS NULL)',
    '(fecha_hora_liberacion IS NULL OR (fecha_hora_realizacion IS NOT NULL AND fecha_hora_liberacion >= '
    'fecha_hora_realizacion)) AND (fecha_hora_entrega IS NULL OR (fecha_hora_liberacion IS NOT NULL AND '
    'fecha_hora_entrega >= fecha_hora_liberacion))'],
   ['Absorbe `detalle_gabinete` (interpretación y archivo) y elimina `detalle_laboratorio`, que solo tenía la llave.',
    'Se quita `area_unidad_id`: es el área del estudio en la unidad de la cita (6,365 de 6,365).',
    'Nuevo `UNIQUE (solicitud_estudio_folio, estudio_id)`: ningún estudio se repite en una orden.',
    '`fecha_hora_validacion` se renombra `fecha_hora_liberacion`, para que case con `empleado_libera_id`.'])

tabla('resultado', 'laboratorio', 'Valor obtenido de un parámetro en un estudio pedido', [
    ('resultado_id', 'SERIAL', 'PK', ''),
    ('detalle_solicitud_id', 'INTEGER', 'FK:detalle_solicitud NN', ''),
    ('parametro_id', 'INTEGER', 'FK:parametro NN NUEVO', 'antes detalle_estudio_id'),
    ('valor_numerico', 'NUMERIC(10,3)', '', ''),
    ('valor_texto', 'VARCHAR(80)', '', ''),
], ['UNIQUE (detalle_solicitud_id, parametro_id)', 'valor_numerico IS NOT NULL OR valor_texto IS NOT NULL'],
   ['Apunta a `detalle_solicitud` (ya no a `detalle_laboratorio`) y a `parametro` (ya no a `detalle_estudio`): '
    'el estudio se guardaba dos veces y formaba un cuadrado.'])

# ---- Hospitalización (sin revisar aún por el profesor: cambios mínimos)
tabla('ingreso', 'hospitalizacion', 'Entrada de una persona a hospitalización', [
    ('ingreso_id', 'SERIAL', 'PK', ''),
    ('cita_id', 'INTEGER', 'FK:cita NN', 'atención que lo origina'),
    ('fecha_hora_ingreso', 'TIMESTAMP', 'NN', ''),
    ('via_procedencia', 'VARCHAR(20)', 'NN', ''),
    ('diagnostico_ingreso', 'TEXT', 'NN', ''),
], ["via_procedencia IN ('urgencias', 'consulta_externa', 'traslado', 'programado')", "btrim(diagnostico_ingreso) <> ''"],
   [NOTA + 'diagnóstico de ingreso no vacío.',
    'Se quita `motivo_ingreso`: igual a `cita.motivo` en 704 de 704.'])

tabla('egreso', 'hospitalizacion', 'Salida de hospitalización', [
    ('egreso_id', 'SERIAL', 'PK', ''),
    ('ingreso_id', 'INTEGER', 'FK:ingreso NN UQ', ''),
    ('fecha_hora_egreso', 'TIMESTAMP', 'NN NUEVO', 'antes «fecha_hora»'),
    ('tipo_egreso', 'VARCHAR(20)', 'NN', ''),
    ('diagnostico_egreso', 'TEXT', 'NN', ''),
    ('condicion_clinica', 'VARCHAR(20)', '', 'vacía si fue defunción'),
    ('indicaciones', 'TEXT', '', ''),
    ('persona_recibe', 'VARCHAR(120)', '', ''),
], ["tipo_egreso IN ('curacion', 'mejoria', 'traslado', 'alta_voluntaria', 'fuga', 'defuncion')",
    "condicion_clinica IN ('mejorado', 'estable', 'delicado', 'grave')",
    "(tipo_egreso = 'defuncion') = (condicion_clinica IS NULL)", "btrim(diagnostico_egreso) <> ''"],
   [NOTA + 'diagnóstico de egreso no vacío.',
    "La defunción queda solo en `tipo_egreso`: `condicion_clinica` pierde `'fallecido'` y queda vacía.",
    '`fecha_hora` se renombra `fecha_hora_egreso`, como `ingreso.fecha_hora_ingreso`.'])

tabla('cama', 'hospitalizacion', 'Cama de un servicio', [
    ('cama_id', 'SERIAL', 'PK', ''),
    ('area_unidad_id', 'INTEGER', 'FK:area_unidad NN', ''),
    ('numero', 'VARCHAR(10)', 'NN', ''),
    ('censable', 'BOOLEAN', 'NN', ''),
    ('estatus', 'VARCHAR(15)', 'NN NUEVO', 'antes «estado_operativo»; ocupada se calcula'),
], ['UNIQUE (area_unidad_id, numero)', "estatus IN ('disponible', 'mantenimiento', 'bloqueada')"],
   ["Se quita `ubicacion` (siempre «Sala 1»; ya existe `area_unidad.piso_ala`) y el valor `'ocupada'` (sale de "
    '`asigna`). `estado_operativo` se renombra `estatus`.'])

tabla('asigna', 'hospitalizacion', 'Qué cama ocupó un ingreso y cuándo', [
    ('asigna_id', 'SERIAL', 'PK', ''),
    ('ingreso_id', 'INTEGER', 'FK:ingreso NN', ''),
    ('cama_id', 'INTEGER', 'FK:cama NN', ''),
    ('fecha_hora_inicio', 'TIMESTAMP', 'NN', ''),
    ('fecha_hora_fin', 'TIMESTAMP', '', ''),
    ('motivo_cambio', 'VARCHAR(120)', '', ''),
], ['fecha_hora_fin IS NULL OR fecha_hora_fin > fecha_hora_inicio',
    'EXCLUDE USING gist (cama_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&)',
    'UNIQUE (cama_id) WHERE fecha_hora_fin IS NULL', 'UNIQUE (ingreso_id) WHERE fecha_hora_fin IS NULL'],
   ['Sin cambios.'])

tabla('medico_trata', 'hospitalizacion', 'Médicos que atienden un ingreso y en qué papel', [
    ('medico_trata_id', 'SERIAL', 'PK', ''),
    ('ingreso_id', 'INTEGER', 'FK:ingreso NN', ''),
    ('empleado_matricula', 'VARCHAR(12)', 'FK:empleado NN NUEVO', 'antes empleado_id'),
    ('rol', 'VARCHAR(20)', 'NN', ''),
    ('fecha_hora_inicio', 'TIMESTAMP', 'NN', ''),
    ('fecha_hora_fin', 'TIMESTAMP', '', ''),
], ["rol IN ('tratante', 'residente', 'interconsultante')",
    'fecha_hora_fin IS NULL OR fecha_hora_fin >= fecha_hora_inicio',
    "EXCLUDE USING gist (ingreso_id WITH =, tsrange(fecha_hora_inicio, fecha_hora_fin) WITH &&) WHERE (rol = 'tratante')"],
   [NOTA + 'un solo médico tratante a la vez en cada ingreso (exclusión, como las camas de `asigna`).'])

# ---- Incapacidades
tabla('incapacidad', 'incapacidad', 'Días de reposo autorizados en una atención', [
    ('incapacidad_id', 'SERIAL', 'PK NUEVO', 'vuelve a ser la llave (M1); antes lo era la serie y folio'),
    ('serie_folio', 'VARCHAR(20)', 'NN UQ NUEVO', 'el que se imprime en el certificado'),
    ('cita_id', 'INTEGER', 'FK:cita NN', ''),
    ('ramo_seguro', 'VARCHAR(3)', 'NN NUEVO', 'antes ramo_seguro_id'),
    ('tipo', 'VARCHAR(3)', 'NN NUEVO', 'antes tipo_incapacidad_id'),
    ('fecha_expedicion', 'DATE', 'NN', ''),
    ('fecha_inicio', 'DATE', 'NN', ''),
    ('dias_autorizados', 'SMALLINT', 'NN', ''),
    ('fecha_fin', 'DATE', 'GEN', 'fecha_inicio + dias - 1'),
], ["ramo_seguro IN ('EG', 'RT', 'MAT')", "tipo IN ('INI', 'SUB', 'REC')", 'fecha_expedicion <= CURRENT_DATE',
    'dias_autorizados > 0', 'fecha_fin GENERATED ALWAYS AS (fecha_inicio + dias_autorizados - 1) STORED',
    "ramo_seguro <> 'MAT' OR tipo <> 'REC'  (la maternidad no tiene recaída)"],
   [NOTA + 'la maternidad no tiene recaída, y solo la recibe una mujer (disparador).',
    '`ramo_seguro` y `tipo_incapacidad` pasan a columnas con CHECK (3 valores cada una).',
    'Se quitan `incapacidad_inicial_id` (flujo del negocio) y `empleado_autoriza_id` (es el médico de la cita: '
    '1,000 de 1,000).',
    '`cubre_empleo` se quita: los empleos amparados son las afiliaciones vigentes al inicio (1,000 de 1,000).',
    'v17: se quitan `documento_identificacion` y `numero_identificacion`: la identificación que mostró la persona no '
    'es responsabilidad del certificado de incapacidad (la persona ya está identificada por su registro).'])

# v20: en verde solo lo que cambia respecto a v19; las demás, «Sin cambios»
CAMBIAN_V20 = {
    'estudio': ({'tipo'}, 'Vuelve `tipo` (laboratorio o gabinete) y se quita `area_medica_id` (reunión del 8 de diciembre, '
                          '«este no va aquí»): el estudio no pertenece a un área. El área que lo pide sale de la cita de '
                          'la solicitud, y la que lo realiza, de su cita de realización. Se va una llave foránea y, con '
                          'ella, dos circuitos.'),
    'derechohabiente': (set(),
                        'M4 (11 de diciembre): se quita `tipo_registro`. Era redundante: el final del agregado médico ya dice si '
                        'el registro es de asegurado (OR, ES, PE, FA, VO) o de beneficiario (el parentesco). La UNIQUE (curp, '
                        'tipo_registro) pasa a un índice único sobre la CURP y esa clase (`fn_es_asegurado(agregado_medico)`), '
                        'así que sigue habiendo a lo más dos registros por persona, uno de cada clase.'),
    'farmacia': ({'farmacia_id', 'area_unidad_id', 'nombre'}, 'M2 (11 de diciembre): tabla nueva; la farmacia de una unidad es su área de categoría farmacia.'),
    'surtido': ({'surtido_id', 'detalle_receta_id', 'farmacia_id', 'fecha_hora', 'cantidad'},
                'M7 (11 de diciembre): tabla nueva con cada entrega de piezas de un renglón de receta (cuánto, dónde y cuándo).'),
    'medicamento': (set(), 'M5 (11 de diciembre): la CHECK de `via_administracion` admite 15 vías más para el catálogo ampliado '
                           '(D14 y la vía que dice la ficha del IMSS). Las columnas no cambian.'),
    'receta': ({'receta_id', 'folio', 'fecha_vencimiento'},
               'M1 (11 de diciembre): `receta_id` (SERIAL) vuelve a ser la llave y el `folio` pasa a UNIQUE NOT NULL. El '
               'folio identifica al documento y es lo que se muestra; el ID es la llave para ligar tablas, y evita que el '
               'detalle repita un texto de hasta 20 caracteres en cada renglón. M7 y M8: se quita `fecha_surtido` (cada entrega es un '
               '`surtido`) y se agrega `fecha_vencimiento`, el plazo para surtirla.'),
    'detalle_receta': ({'receta_id'}, 'M1: `receta_id` (INTEGER) sustituye a `receta_folio` como llave foránea de `receta`. M7: se '
                                      'quita `cantidad_surtida` (lo entregado es la suma de los surtidos).'),
    'beneficiario': (set(), 'D1 (11 de diciembre): un familiar tiene un titular a la vez, también en el historial: exclusión de '
                            'periodos que se traslapan sobre `familiar_id`.'),
    'incapacidad': ({'incapacidad_id', 'serie_folio'},
                    'M1 (11 de diciembre): `incapacidad_id` (SERIAL) vuelve a ser la llave y `serie_folio` pasa a UNIQUE NOT '
                    'NULL. Nadie la referencia, pero los disparadores y las vistas comparaban por folio; el folio se '
                    'muestra, el ID liga.'),
    'detalle_solicitud': (set(), 'Sin cambios respecto a v19: `cita_id` es de v19 (la cita de laboratorio o gabinete en '
                                 'que se realiza el estudio, o la misma urgencia que lo pidió).'),
}
for _t, _info in T.items():
    _verdes, _nota = CAMBIAN_V20.get(_t, (set(), 'Sin cambios respecto a v19.'))
    _info['cols'] = [(n, ti, ' '.join(m for m in mk.split() if m != 'NUEVO' or n in _verdes), no)
                     for n, ti, mk, no in _info['cols']]
    nuevas = [c[len(NOTA):] for c in _info['cambios'] if c.startswith(NOTA)]
    _info['cambios'] = [_nota] + (['Restricciones nuevas (PR del equipo, 10 de diciembre): ' + ' '.join(nuevas)] if nuevas else [])


# --------------------------------------------------------------------------------------------- análisis
def fks(t):
    for c in T[t]['cols']:
        for m in c[2].split():
            if m.startswith('FK:'):
                yield c[0], m[3:]


def marcas(c):
    return c[2].split()


def revisar():
    errores = []
    en_layout = [n for m in MODULOS.values() for col in m[2] for n in col]
    if sorted(en_layout) != sorted(T):
        errores.append(f'acomodo: {set(T) ^ set(en_layout)}')
    for t, info in T.items():
        if MODULOS[info['modulo']] and t not in [n for col in MODULOS[info['modulo']][2] for n in col]:
            errores.append(f'{t} no está en su módulo')
        for _, d in fks(t):
            if d not in T:
                errores.append(f'{t} → {d} no existe')
    if errores:
        raise SystemExit('\n'.join(errores))


def circuitos(largo=8):
    aristas = [(t, d) for t in T for _, d in fks(t)]
    padre = {t: t for t in T}

    def raiz(x):
        while padre[x] != x:
            x = padre[x]
        return x

    independientes = 0
    for a, b in aristas:
        if raiz(a) == raiz(b):
            independientes += 1
        else:
            padre[raiz(a)] = raiz(b)
    dobles = [k for k, v in collections.Counter(tuple(sorted(a)) for a in aristas).items() if v > 1]
    vecinos = collections.defaultdict(set)
    for a, b in aristas:
        vecinos[a].add(b)
        vecinos[b].add(a)
    hallados = set()

    def buscar(camino):
        for x in vecinos[camino[-1]]:
            if x == camino[0] and len(camino) >= 3:
                hallados.add(min(tuple(camino), tuple(camino[:1] + camino[:0:-1])))
            elif x > camino[0] and x not in camino and len(camino) < largo:
                buscar(camino + [x])

    for t in sorted(vecinos):
        buscar([t])
    # solo circuitos sin atajo (ningún par no consecutivo unido por una llave)
    propios = [c for c in hallados
               if not any(c[j] in vecinos[c[i]] for i in range(len(c)) for j in range(i + 2, len(c))
                          if not (i == 0 and j == len(c) - 1))]
    return len(aristas), independientes, dobles, sorted(propios, key=lambda c: (len(c), c))


def orden_creacion():
    hecho, orden = set(), []
    while len(orden) < len(T):
        for t in T:
            if t not in hecho and all(d in hecho or d == t for _, d in fks(t)):
                hecho.add(t)
                orden.append(t)
    return orden


# --------------------------------------------------------------------------------------------- draw.io
TITULO, FILA, W_K, W_N, W_T = 40, 20, 50, 175, 185
ANCHO = W_K + W_N + W_T
VERDE = '#2E7D32'


def restricciones(t):
    """Marcas de restricción de cada columna, sacadas de las reglas de la tabla:
    CK = la columna está en un CHECK · U1, U2… = forma parte de un UNIQUE de varias columnas (mismo número, mismo
    UNIQUE) · UQ* = UNIQUE parcial o con expresión (índice; la condición está en la página 2) · EX = exclusión."""
    cols = [c[0] for c in T[t]['cols']]
    salida, grupo = collections.defaultdict(list), 0

    def nombradas(texto):
        return [c for c in cols if re.search(rf'\b{c}\b', texto)]
    for r in T[t]['reglas']:
        if r.startswith('UNIQUE'):
            dentro = re.match(r'UNIQUE (?:NULLS NOT DISTINCT )?\((.*?)\)(?: WHERE|  \(|$)', r).group(1)
            if ' WHERE ' in r or '~' in dentro or '(' in dentro:
                for c in nombradas(dentro):
                    salida[c].append('UQ*')
            else:
                grupo += 1
                for c in nombradas(dentro):
                    salida[c].append(f'U{grupo}')
        elif r.startswith('EXCLUDE'):
            for c in nombradas(r):
                if 'EX' not in salida[c]:                      # dos exclusiones pueden nombrar la misma columna
                    salida[c].append('EX')
        elif not r.startswith('FK') and 'GENERATED' not in r:
            for c in nombradas(r):
                if 'CK' not in salida[c]:
                    salida[c].append('CK')
    return salida


def texto_tipo(c, extra_r=()):
    m = marcas(c)
    extra = [x for x in ('NN', 'UQ', 'GEN') if x in m and not ('PK' in m and x == 'NN')] + list(extra_r)
    return c[1] + ('  ' + ' '.join(extra) if extra else '')


def texto_llave(c):
    m = marcas(c)
    return ' '.join(x for x in ('PK', 'FK') if x in m or (x == 'FK' and any(y.startswith('FK:') for y in m)))


ENTRE_COLUMNAS, ENTRE_MODULOS, ENTRE_FILAS, MARGEN = 150, 170, 260, 60
# Color de cada línea: el del módulo de la tabla que lleva la llave foránea (más oscuro que el fondo del módulo)
COLOR_LINEA = {'afiliacion': '#B58900', 'organizacion': '#00838F', 'personal': '#1565C0', 'derechohabiencia': '#6A1B9A',
               'consulta': '#C62828', 'expediente': '#827717', 'laboratorio': '#E65100', 'farmacia': '#2E7D32',
               'incapacidad': '#6D4C41', 'hospitalizacion': '#AD1457'}


class Lienzo:
    def __init__(self):
        self.celdas, self.pos, self.cajas = [], {}, {}

    def colocar(self):
        y = 0
        for fila in FILAS:
            x, alto = 0, 0
            for m in fila:
                w, h = self.modulo(m, x, y)
                self.cajas[m] = (x, y, w, h)
                x += w + ENTRE_MODULOS
                alto = max(alto, h)
            y += alto + ENTRE_FILAS

    def modulo(self, m, x0, y0):
        titulo, color, columnas = MODULOS[m]
        x, alto = x0 + MARGEN, 0
        for col in columnas:
            y = y0 + 90
            for t in col:
                h = TITULO + FILA * len(T[t]['cols'])
                self.pos[t] = (x, y, ANCHO, h)
                y += h + 60
            alto = max(alto, y - y0 + 10)
            x += ANCHO + ENTRE_COLUMNAS
        w = x - ENTRE_COLUMNAS - x0 + MARGEN
        self.celdas.append(('modulo', m, x0, y0, w, alto, titulo, color))
        return w, alto


SEPARACION = 30      # lo que se aleja del borde el tramo vertical cuando una línea sale y llega por el mismo lado (draw.io)


def trazo(L, t, d, i, j, ls, lt):
    """Camino que dibuja draw.io para una línea ortogonal sin puntos fijos, de la fila i de la tabla t (lado ls: 1 =
    derecho) a la fila j de la tabla d (lado lt). Si los lados se miran, es una Z con el tramo vertical a la mitad del
    hueco; si son el mismo lado, un corchete. Sin ayuda de puntos draw.io no esquiva tablas: por eso se elige el lado."""
    (ax, ay, aw, _), (bx, by, bw, _) = L.pos[t], L.pos[d]
    ya, yb = ay + TITULO + FILA * i + FILA / 2, by + TITULO + FILA * j + FILA / 2
    xs, xt = ax + aw if ls else ax, bx + bw if lt else bx
    if (ls, lt) == (1, 0) and xs < xt or (ls, lt) == (0, 1) and xt < xs:
        xm = (xs + xt) / 2
    elif ls == lt:
        xm = max(xs, xt) + SEPARACION if ls else min(xs, xt) - SEPARACION
    else:
        return None
    pts = [(xs, ya), (xm, ya), (xm, yb), (xt, yb)]
    return [p for k, p in enumerate(pts) if k == 0 or p != pts[k - 1]]


def tablas_cruzadas(L, pts):
    n = 0
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        for x, y, w, h in L.pos.values():
            if min(x1, x2) < x + w - 1 and max(x1, x2) > x + 1 and min(y1, y2) < y + h - 1 and max(y1, y2) > y + 1:
                n += 1
    return n


def celdas(p, q):
    """Tramo recto en celdas de 10 px, para saber si otra línea ya pasó por ahí."""
    if p[1] == q[1]:
        return {('h', round(p[1]), k) for k in range(int(min(p[0], q[0])) // 10, int(max(p[0], q[0])) // 10)}
    return {('v', round(p[0]), k) for k in range(int(min(p[1], q[1])) // 10, int(max(p[1], q[1])) // 10)}


def ruta_libre(L, t, d, i, j, ls, lt, usados):
    """Camino ortogonal de la fila i de t (lado ls) a la fila j de d (lado lt) que no pasa sobre ninguna tabla, para las
    líneas que sin puntos de ayuda sí lo harían. Busca el camino más corto y con pocas vueltas sobre una rejilla de
    pasillos (junto a cada tabla y entre filas de módulos); lo que ya usó otra línea pesa, para no encimarse.
    Devuelve (puntos intermedios para <Array as="points">, costo), o None si no hay camino."""
    import heapq
    M = 7                                                    # holgura alrededor de cada tabla
    cajas = [(x - M, y - M, x + w + M, y + h + M) for x, y, w, h in L.pos.values()]
    (ax, ay, aw, _), (bx, by, bw, _) = L.pos[t], L.pos[d]
    ya, yb = ay + TITULO + FILA * i + FILA / 2, by + TITULO + FILA * j + FILA / 2
    xs, xt = ax + aw if ls else ax, bx + bw if lt else bx
    x1, x2 = xs + (28 if ls else -28), xt + (28 if lt else -28)
    X, Y = {x1, x2}, {ya, yb}
    for x, y, w, h in L.pos.values():
        X |= {x - 28, x - 56, x + w + 28, x + w + 56}
        Y |= {y - 26, y + h + 26}
    filas = [(min(L.cajas[m][1] for m in f), max(L.cajas[m][1] + L.cajas[m][3] for m in f)) for f in FILAS]
    for (_, fin), (ini, _) in zip(filas, filas[1:]):         # pasillos entre filas de módulos
        Y |= {(fin + ini) / 2 + k for k in (-60, -30, 0, 30, 60)}
    Y |= {filas[0][0] - 40, filas[-1][1] + 40}
    X, Y = sorted(X), sorted(Y)

    def libre(x, y):
        return not any(a < x < c and b < y < e for a, b, c, e in cajas)

    def corta(horizontal, fijo, lo, hi):                     # ¿el tramo pasa sobre alguna tabla?
        if horizontal:
            return any(b < fijo < e and lo < c and hi > a for a, b, c, e in cajas)
        return any(a < fijo < c and lo < e and hi > b for a, b, c, e in cajas)

    marcos = [(x, y, x + w, y + h) for x, y, w, h in L.cajas.values()]

    def sobre_borde(horizontal, fijo, lo, hi):               # ¿el tramo corre pegado al borde de un recuadro de módulo?
        if horizontal:
            return any(lo < c and hi > a and (abs(fijo - b) < 22 or abs(fijo - e) < 22) for a, b, c, e in marcos)
        return any(lo < e and hi > b and (abs(fijo - a) < 22 or abs(fijo - c) < 22) for a, b, c, e in marcos)

    inicio, meta = (x1, ya), (x2, yb)
    if not (libre(*inicio) and libre(*meta)):
        return None
    mejor, previo, cola, n = {(inicio, None): 0}, {}, [(0, 0, inicio, None)], 0
    final = None
    while cola:
        c, _, nodo, dire = heapq.heappop(cola)
        if c > mejor.get((nodo, dire), 1e18):
            continue
        if nodo == meta:
            final = (nodo, dire)
            break
        ix, iy = X.index(nodo[0]), Y.index(nodo[1])
        for dx, dy, nd in ((1, 0, 'h'), (-1, 0, 'h'), (0, 1, 'v'), (0, -1, 'v')):
            jx, jy = ix + dx, iy + dy
            if not (0 <= jx < len(X) and 0 <= jy < len(Y)):
                continue
            nuevo = (X[jx], Y[jy])
            if not libre(*nuevo):
                continue
            if nd == 'h' and corta(True, nodo[1], min(nodo[0], nuevo[0]), max(nodo[0], nuevo[0])):
                continue
            if nd == 'v' and corta(False, nodo[0], min(nodo[1], nuevo[1]), max(nodo[1], nuevo[1])):
                continue
            borde = sobre_borde(nd == 'h', nodo[1] if nd == 'h' else nodo[0],
                                min(nodo[nd == 'v'], nuevo[nd == 'v']), max(nodo[nd == 'v'], nuevo[nd == 'v']))
            cc = c + abs(nuevo[0] - nodo[0]) + abs(nuevo[1] - nodo[1]) + (90 if dire not in (None, nd) else 0) \
                + 25 * len(celdas(nodo, nuevo) & usados) + (500 if borde else 0)
            if cc < mejor.get((nuevo, nd), 1e18):
                mejor[(nuevo, nd)] = cc
                previo[(nuevo, nd)] = (nodo, dire)
                n += 1
                heapq.heappush(cola, (cc, n, nuevo, nd))
    if final is None:
        return None
    camino, k = [], final
    while k is not None:
        camino.append(k[0])
        k = previo.get(k)
    camino.reverse()
    pts = [(xs, ya)] + camino + [(xt, yb)]                  # sale horizontal de su fila y llega horizontal a la suya
    sin = [pts[0]]
    for k in range(1, len(pts) - 1):                        # sin puntos en línea recta
        (a, b), (c, e), (f, g) = sin[-1], pts[k], pts[k + 1]
        if not ((a == c == f) or (b == e == g)):
            sin.append(pts[k])
    sin.append(pts[-1])
    largo = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(sin, sin[1:]))
    return [(round(x), round(y)) for x, y in sin[1:-1]], largo + 90 * (len(sin) - 2), sin


def aristas(L):
    """Una línea por llave foránea: sale de la fila de la FK de la tabla que la lleva y llega a la fila de la llave
    primaria de la tabla que referencia. De los lados posibles se toma el que no atraviesa tablas y es más corto.
    Casi todas van sin puntos fijos: el camino lo traza draw.io y sigue a las tablas cuando se mueven. Si ningún lado
    evita las tablas (draw.io no esquiva solo), la línea lleva los puntos mínimos para rodearlas (`puntos`)."""
    salida = []
    for t in T:
        for col, d in fks(t):
            i = [c[0] for c in T[t]['cols']].index(col)
            j = next(k for k, c in enumerate(T[d]['cols']) if 'PK' in marcas(c))
            mejor = None
            for ls, lt in ((1, 0), (0, 1), (1, 1), (0, 0)):
                r = trazo(L, t, d, i, j, ls, lt)
                if r is None:
                    continue
                cruza = tablas_cruzadas(L, r)
                costo = cruza * 3000 + sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(r, r[1:]))
                if mejor is None or costo < mejor[0]:
                    mejor = (costo, ls, lt, cruza)
            _, ls, lt, cruza = mejor
            m = marcas(T[t]['cols'][i])
            unica = 'UQ' in m or ('PK' in m and sum('PK' in marcas(c) for c in T[t]['cols']) == 1)
            obligatoria = 'NN' in m or 'PK' in m
            salida.append(dict(t=t, col=col, d=d, i=i, j=j, ls=ls, lt=lt, unica=unica, obligatoria=obligatoria,
                               cruza=cruza, puntos=None,
                               rotulo=f"{'1' if obligatoria else '0..1'} : {'0..1' if unica else '0..N'}"))
    usados = set()
    for e in sorted((e for e in salida if e['cruza']), key=lambda e: (e['t'], e['col'])):
        mejor = None
        for ls, lt in ((1, 0), (0, 1), (1, 1), (0, 0)):
            r = ruta_libre(L, e['t'], e['d'], e['i'], e['j'], ls, lt, usados)
            if r is not None and (mejor is None or r[1] < mejor[1][1]):
                mejor = ((ls, lt), r)
        if mejor is None:
            print(f"AVISO: sin camino libre para {e['t']}.{e['col']} -> {e['d']}")
            continue
        (e['ls'], e['lt']), (e['puntos'], _, completo) = mejor
        for p, q in zip(completo, completo[1:]):
            usados |= celdas(p, q)
    return salida


def verificar_acomodo():
    """Tablas dentro de su recuadro y sin encimarse, y recuadros sin encimarse. Devuelve cuántos problemas hay."""
    L = Lienzo()
    L.colocar()
    malos = 0
    for t, (x, y, w, h) in L.pos.items():
        mx, my, mw, mh = L.cajas[T[t]['modulo']]
        if not (mx <= x and x + w <= mx + mw and my <= y and y + h <= my + mh):
            malos += 1
    cajas = [('m', k, v) for k, v in L.cajas.items()] + [('t', k, v) for k, v in L.pos.items()]   # hay módulos y tablas que se llaman igual
    for k, (ta, a, (x1, y1, w1, h1)) in enumerate(cajas):
        for tb, b, (x2, y2, w2, h2) in cajas[k + 1:]:
            if ta != tb:
                continue                          # una tabla contra su recuadro no cuenta
            if x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1:
                malos += 1
    return malos


def a_drawio():
    L = Lienzo()
    L.colocar()
    n_col = sum(len(t['cols']) for t in T.values())
    n_fk, n_circ, _, _ = circuitos()
    lineas = aristas(L)
    n_lineas, con_puntos = len(lineas), sum(1 for e in lineas if e['puntos'])
    out = ['<mxfile host="app.diagrams.net" pages="2">',
           '  <diagram name="1. Relacional v20 (módulos)" id="rel-imss-v20">',
           '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
           'pageScale="1" pageWidth="1169" pageHeight="827" math="0" shadow="0">',
           '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />']

    def cel(id_, valor, estilo, x, y, w, h, padre='1', extra=''):
        out.append(f'        <mxCell id="{id_}" parent="{padre}" style="{estilo}" value="{escape(valor)}" vertex="1"{extra}>'
                   f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" /></mxCell>')

    for _, m, x, y, w, h, titulo, color in L.celdas:
        cel(f'mod_{m}', titulo, f'rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={color};strokeColor=#9E9E9E;'
            'strokeWidth=2;verticalAlign=top;align=left;spacingLeft=24;spacingTop=12;fontSize=30;fontStyle=1;'
            'fontColor=#333333;movable=0;resizable=0;rotatable=0;deletable=0;editable=0;locked=1;connectable=0;',
            x, y, w, h)
    ancho = max(c[0] + c[2] for c in L.cajas.values())
    cel('titulo', 'IMSS v20 — Diagrama relacional por módulos',
        'text;html=1;fontSize=44;fontStyle=1;align=left;verticalAlign=middle;', 0, -470, 2400, 80)
    ley = ('<b>Notación</b> (igual que v15)<br>PK = llave primaria (subrayada) · FK = llave foránea · PK FK = la PK '
           'también es FK<br>NN = NOT NULL · UQ = UNIQUE · GEN = columna generada (STORED) · CK = está en un CHECK<br>'
           'U1, U2… = forma parte de un UNIQUE de varias columnas (mismo número, mismo UNIQUE) · UQ* = UNIQUE '
           'parcial o con expresión (índice) · EX = exclusión (sin traslapes). El detalle de cada una, en la página 2<br>'
           '<b>Líneas</b>: una por llave foránea. Sale de la fila de la FK y llega a la fila de la llave primaria que '
           'referencia; están pegadas a esas filas, así que al mover una tabla la línea la sigue. Son ortogonales; '
           f'{n_lineas - con_puntos} no llevan puntos fijos (para cambiar su camino se arrastra el segmento) y {con_puntos} '
           'llevan unos pocos, los justos para rodear las tablas que draw.io atravesaría. Su color es el del módulo de '
           'la tabla que lleva la FK.<br>'
           '<b>Cardinalidad</b> (texto sobre la línea, «tabla referenciada : tabla con la FK»): 1 = exactamente una '
           '(FK NOT NULL) · 0..1 = a lo más una · 0..N = cero o muchas. En los extremos, pata de gallo: ‖ = exactamente '
           'uno · o| = cero o uno · o&lt; = cero o muchos. Una PK que es FK, o una FK UNIQUE, es 1:1 (0..1 en la hija)<br><br>'
           f'<font color="{VERDE}"><b>Verde</b></font> = columna que cambia en v20 (el estudio guarda su tipo, no un '
           'área; receta e incapacidad vuelven a tener ID).<br>'
           '<b>Los módulos solo agrupan el dibujo</b>: en la base todas las tablas van en un solo esquema '
           '(<i>public</i>), sin prefijos.<br><br>'
           f'<b>Resumen</b>: {len(T)} tablas · {n_col} columnas · {n_fk} llaves foráneas · {n_circ} circuitos, '
           'todos justificados (página 2). v18: 36 · 262 · 47 · 12 · v19: 36 · 263 · 48 · 13.')
    cel('leyenda', ley, 'rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#666666;align=left;'
        'verticalAlign=top;spacingLeft=16;spacingTop=12;fontSize=16;', 0, -370, 2000, 300)

    # líneas: debajo de las tablas (se escriben antes), pegadas a las filas de las tablas
    for e in lineas:
        t, col, d = e['t'], e['col'], e['d']
        ini = 'ERzeroToOne' if e['unica'] else 'ERzeroToMany'
        fin = 'ERmandOne' if e['obligatoria'] else 'ERzeroToOne'
        estilo = (f'edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;'
                  f'strokeColor={COLOR_LINEA[T[t]["modulo"]]};strokeWidth=1.6;startArrow={ini};endArrow={fin};'
                  f'startFill=0;endFill=0;startSize=14;endSize=14;exitX={e["ls"]};exitY=0.5;exitDx=0;exitDy=0;'
                  f'entryX={e["lt"]};entryY=0.5;entryDx=0;entryDy=0;fontSize=11;fontColor=#333333;'
                  'labelBackgroundColor=#FFFFFF;')
        out.append(f'        <mxCell id="fk_{t}__{col}" edge="1" parent="1" source="r_{t}_{e["i"]}" '
                   f'target="r_{d}_{e["j"]}" style="{estilo}" value="{e["rotulo"]}">'
                   + ('<mxGeometry relative="1" as="geometry"><Array as="points">'
                      + ''.join(f'<mxPoint x="{x}" y="{y}" />' for x, y in e['puntos']) + '</Array></mxGeometry>'
                      if e['puntos'] else '<mxGeometry relative="1" as="geometry" />') + '</mxCell>')

    for t, info in T.items():
        x, y, w, h = L.pos[t]
        cel(f't_{t}', t, 'shape=table;startSize=40;container=1;collapsible=0;childLayout=tableLayout;fixedRows=1;'
            'rowLines=0;fontStyle=1;align=center;resizeLast=1;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;'
            'swimlaneFillColor=#FFFFFF;fontSize=14;fontFamily=Arial;', x, y, w, h)
        npk = sum('PK' in marcas(c) for c in info['cols'])
        marcas_r = restricciones(t)
        for i, c in enumerate(info['cols']):
            m = marcas(c)
            rid = f'r_{t}_{i}'
            borde = 1 if i == npk - 1 else 0
            cel(rid, '', 'shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor=none;'
                'collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;top=0;left=0;right=0;'
                f'bottom={borde};html=1;strokeColor=#6C8EBF;', 0, TITULO + i * FILA, w, FILA, padre=f't_{t}')
            base = ('shape=partialRectangle;connectable=0;fillColor=none;top=0;left=0;bottom=0;right=0;overflow=hidden;'
                    'whiteSpace=wrap;html=1;fontSize=11;fontFamily=Arial;')
            estilo_n = 'fontStyle=5;' if 'PK' in m else ('fontStyle=1;' if texto_llave(c) else '')
            color = f'fontColor={VERDE};' if 'NUEVO' in m else ''
            cel(f'{rid}k', texto_llave(c), base + 'fontStyle=1;align=center;fontColor=#1F4E79;', 0, 0, W_K, FILA, padre=rid)
            cel(f'{rid}n', c[0], base + 'align=left;spacingLeft=4;' + estilo_n + color, W_K, 0, W_N, FILA, padre=rid)
            cel(f'{rid}t', texto_tipo(c, marcas_r[c[0]]), base + 'align=left;spacingLeft=4;fontColor=#555555;', W_K + W_N, 0, W_T, FILA,
                padre=rid)
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>']
    out += pagina_reglas()
    out.append('</mxfile>')
    return '\n'.join(out) + '\n'


CIRCUITOS_JUSTIFICADOS = [  # (tablas del circuito, por qué se conserva)
    ('beneficiario ⇉ derechohabiente (dos llaves)', 'Dos papeles: titular y familiar. Es la solución del profesor.'),
    ('detalle_solicitud ⇉ empleado (dos llaves)', 'Dos papeles: quien realiza y quien libera (distintos en 2,687).'),
    ('cita → empleado → consultorio → area_unidad ← cita', 'Dónde fue la atención contra el consultorio donde está '
                                                           'adscrito hoy el médico (urgencias, interconsultas).'),
    ('nota_medica → empleado ← cita ← nota_medica', 'Quien escribe la nota contra quien atendió la cita: la NOM-004 '
                                                     'pide el autor de cada nota y la interconsulta la firma otro médico.'),
    ('nota_medica → expediente → derechohabiente ← cita ← nota_medica',
     'El expediente guarda las notas del paciente y la nota es el resultado de una cita: las dos llaves son del '
     'mismo paciente (lo exige un disparador).'),
    ('resultado → parametro ← detalle_estudio → estudio ← detalle_solicitud',
     'Medición contra catálogo: el estudio ya no se guarda dos veces.'),
    ('detalle_solicitud → empleado ← cita ← solicitud_estudio',
     'Personal de laboratorio contra el médico que ordenó.'),
    ('detalle_solicitud → cita ← solicitud_estudio ← detalle_solicitud',
     'Dos papeles: la cita que pide el estudio y la que lo realiza (de laboratorio o gabinete). Ninguna se deduce de '
     'la otra; en urgencias pueden ser la misma.'),
    ('medico_trata → empleado ← cita ← ingreso', 'Médicos del internamiento contra el de la cita (distintos en 637 de 704).'),
    ('asigna → cama → area_unidad ← cita ← ingreso', 'Dónde está la cama contra dónde se originó el ingreso.'),
    ('adscripcion → consultorio → area_unidad ← cita → derechohabiente', 'Consultorio asignado contra dónde se atendió.'),
    ('surtido → farmacia → area_unidad ← cita ← receta ← detalle_receta ← surtido',
     'Dónde se entregó contra dónde se recetó: el surtido puede ser en la farmacia de otra unidad (la UMF del paciente) y '
     'en partes, así que la farmacia no se deduce de la cita.'),
    ('afiliacion → registro_patronal → subdelegacion → organo_desconcentrado ← unidad_medica ← area_unidad ← cita '
     '→ derechohabiente', 'Trámite (dónde cotiza) contra atención (dónde se atiende).'),
]


def pagina_reglas():
    caja = ('rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={};strokeColor=#9E9E9E;align=left;verticalAlign=top;'
            'spacingLeft=18;spacingRight=14;spacingTop=12;fontSize=14;fontFamily=Arial;')
    cajas = []
    conv = ('<b><font style="font-size:20px">Convenciones</font></b><br><br>'
            '• Un solo esquema (<i>public</i>): los módulos solo agrupan el dibujo. Sin prefijos en el SQL; los nombres '
            'de tablas, restricciones e índices no se repiten en toda la base.<br>'
            '• El módulo de cada tabla queda en su COMMENT ON TABLE, para que el generador de diagramas pueda '
            'agruparlas.<br>'
            '• snake_case y singular. Llaves sustitutas SERIAL, salvo seis tablas cuya llave es su propio código (clave, '
            'matrícula o folio); quien las referencia lleva ese código. Restricciones: pk_, fk_, uq_, ck_, ix_ + tabla.<br>'
            '• Toda FK lleva índice. ON DELETE RESTRICT, salvo CASCADE en detalle_receta y detalle_estudio.<br>'
            '• Relaciones binarias. Sin relaciones de una tabla consigo misma. Listas fijas cortas como CHECK, no '
            'catálogo.<br>'
            '• La base cuida llaves, UNIQUE, NOT NULL, formatos, listas, coherencia dentro de la fila e imposibles '
            'físicos con CHECK. Las reglas entre filas y tablas (políticas del IMSS) las cuidan disparadores al capturar '
            '(docs/disparadores.md) y una revisión en bloque al cargar (sql/13_revision.sql).')
    cajas.append(('#FFFFFF', conv, 12))
    afil = ('<b><font style="font-size:20px">Reglas de afiliación (disparadores, catálogos v18)</font></b><br><br>'
            '• Modalidad del registro patronal: posiciones 9 y 10 de numero_registro (letra y 2 dígitos del municipio, '
            '5 del consecutivo, 2 de la modalidad y el verificador). La afiliación lleva esa modalidad; los registros '
            'del IMSS (33) admiten también 40 y PE.<br>'
            '• Patrón y modalidad: instituciones educativas solo 32 (seguro facultativo de sus estudiantes), el IMSS '
            '33, gobiernos 38, empresas las demás. Se reconoce por razón social o RFC (datos/reglas/registros.csv).<br>'
            '• Puesto de trabajo: el de la modalidad (Estudiante, Pensionado, ninguno) o, en un empleo, uno general o '
            'del giro del patrón: inicio de la fracción, Catálogo de Actividades del RACERF art. 196 '
            '(datos/reglas/puestos.csv).<br>'
            '• Seguro facultativo: con fin de vigencia y sin otra afiliación propia a la vez.<br>'
            '• Continuación voluntaria (40): tras una baja con 52 semanas cotizadas en los 5 años previos (LSS art. '
            '218), sin empleo ni pensión a la vez.<br>'
            '• Registro patronal: la fracción (3 dígitos) fija la clase de riesgo; un prefijo de municipio es de una '
            'sola subdelegación.<br>'
            '• Domicilios: el código postal es del estado (derechohabiente, patrón, unidad médica).')
    cajas.append(('#FFFFFF', afil, 10))
    der = ('<b><font style="font-size:20px">Se calcula, no se guarda</font></b><br><br>'
           '<b>Columnas generadas (misma fila):</b><br>• signos_vitales.imc · incapacidad.fecha_fin<br>'
           '<b>Vistas:</b><br>• tipo de cita: urgencias → urgencia; medicina_familiar → medicina_familiar; otra → '
           'especialidad (categoría del área)<br>• edad y vigencia del derechohabiente (afiliación vigente, o la '
           'de su titular)<br>• cama ocupada: asignación sin fecha_hora_fin<br>• empleos que ampara una incapacidad: '
           'afiliaciones vigentes al inicio<br>• contenido del expediente: sus notas, y los signos de las citas de la '
           'persona<br>• tipo de la solicitud: el de sus estudios (laboratorio, gabinete o ambos)<br>• Glasgow total: suma de '
           'sus tres componentes<br>• estatus de la solicitud de estudios: cancelación, admisión y avance de sus '
           'estudios<br>• área y unidad de un empleado: las de su consultorio')
    cajas.append(('#FFFFFF', der, 12))
    circ = '<b><font style="font-size:20px">Circuitos que quedan y por qué</font></b><br><br>' + '<br>'.join(
        f'• <b>{escape(c)}</b>: {escape(p)}' for c, p in CIRCUITOS_JUSTIFICADOS)
    cajas.append(('#FFFFFF', circ, 18))
    for m, (titulo, color, _) in MODULOS.items():
        lineas = []
        for t, info in T.items():
            if info['modulo'] != m:
                continue
            reglas = [r for r in info['reglas']]
            unicos = [c[0] for c in info['cols'] if 'UQ' in marcas(c)]
            if unicos:
                reglas.insert(0, 'UNIQUE: ' + ', '.join(unicos))
            if reglas:
                lineas.append(f'<b>{t}</b><br>' + '<br>'.join('• ' + escape(r) for r in reglas))
        cajas.append((color, f'<b><font style="font-size:20px">{escape(titulo)}</font></b><br><br>' + '<br>'.join(lineas),
                      sum(1 + len(T[t]['reglas']) for t in T if T[t]['modulo'] == m) + 2))
    out = ['  <diagram name="2. Constraints y checks v20" id="constraints-v20">',
           '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
           'pageScale="1" pageWidth="827" pageHeight="1169" math="0" shadow="0">',
           '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />',
           f'        <mxCell id="t2" parent="1" style="text;html=1;fontSize=36;fontStyle=1;align=left;verticalAlign=middle;" '
           f'value="IMSS v20 — Restricciones, cálculos y circuitos" vertex="1"><mxGeometry y="20" width="1600" height="70" '
           'as="geometry" /></mxCell>']
    alturas = [120, 120, 120]
    for k, (color, html, lineas) in enumerate(cajas):
        col = alturas.index(min(alturas))
        renglones = sum(max(1, -(-len(re.sub('<[^>]+>', '', seg)) // 105)) for seg in html.split('<br>'))
        h = 40 + renglones * 19
        out.append(f'        <mxCell id="k{k}" parent="1" style="{caja.format(color)}" value="{escape(html)}" vertex="1">'
                   f'<mxGeometry x="{col * 1060}" y="{alturas[col]}" width="1000" height="{h}" as="geometry" /></mxCell>')
        alturas[col] += h + 40
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>']
    return out


# --------------------------------------------------------------------------------------------- guía (markdown)
def md_tablas():
    out = []
    for m in dict.fromkeys(info['modulo'] for info in T.values()):   # en el orden en que se crean
        titulo = MODULOS[m][0]
        nombres = [t for t in T if T[t]['modulo'] == m]
        out += [f'### {titulo}', '']
        for t in nombres:
            info = T[t]
            out += [f'#### `{t}`', '', f'**Responsabilidad:** {info["resp"]}.', '',
                    '| Columna | Tipo | Llave | Nulo | Nota |', '|---|---|---|---|---|']
            for c in info['cols']:
                mk = marcas(c)
                llave = ' '.join(['PK'] * ('PK' in mk) + [f'FK → `{x[3:]}`' for x in mk if x.startswith('FK:')]
                                 + ['UQ'] * ('UQ' in mk))
                nulo = 'no' if ('NN' in mk or 'PK' in mk) else ('generada' if 'GEN' in mk else 'sí')
                nombre = f'**`{c[0]}`**' if 'NUEVO' in mk else f'`{c[0]}`'
                out.append(f'| {nombre} | {c[1]} | {llave} | {nulo} | {c[3]} |')
            reglas = [r for r in info['reglas'] if not r.startswith('FK ')]
            if reglas:
                out += ['', 'Restricciones: ' + ' · '.join(f'`{r}`' for r in reglas)]
            out += ['', 'Cambios: ' + ' '.join(info['cambios']), '']
    return '\n'.join(out).rstrip() + '\n'


def guia():
    if not os.path.exists(GUIA):
        return
    texto = open(GUIA, encoding='utf-8').read()
    n_fk, n_circ, dobles, cortos = circuitos()
    bloques = {
        'TABLAS': md_tablas(),
        'ORDEN': '\n'.join(f'{i}. `{t}`' for i, t in enumerate(orden_creacion(), 1)) + '\n',
        'CONTEO': (f'| | Tablas | Columnas | Llaves foráneas | Circuitos |\n|---|---|---|---|---|\n'
                   f'| v17 | 36 | 266 | 47 | 12 |\n'
                   f'| v18 | 36 | 262 | 47 | 12 |\n'
                   f'| v19 | 36 | 263 | 48 | 13 |\n'
                   f'| **v20** | **{len(T)}** | **{sum(len(t["cols"]) for t in T.values())}** | **{n_fk}** | '
                   f'**{n_circ}** |\n'),
    }
    for clave, contenido in bloques.items():
        texto = re.sub(rf'(<!-- {clave} -->\n).*?(<!-- /{clave} -->)', lambda m: m[1] + contenido + m[2], texto,
                       flags=re.S)
    open(GUIA, 'w', encoding='utf-8').write(texto)


def main():
    revisar()
    n_fk, n_circ, dobles, cortos = circuitos()
    if n_circ != len(CIRCUITOS_JUSTIFICADOS):
        raise SystemExit(f'Hay {n_circ} circuitos y {len(CIRCUITOS_JUSTIFICADOS)} justificaciones')
    with open(DRAWIO, 'w', encoding='utf-8') as f:
        f.write(a_drawio())
    guia()
    print(f'{len(T)} tablas, {sum(len(t["cols"]) for t in T.values())} columnas, {n_fk} llaves, {n_circ} circuitos')
    print(f'acomodo: {verificar_acomodo()} problemas (tablas fuera de su recuadro o encimadas)')
    print('dobles:', dobles)
    for c in cortos:
        print(f'  {len(c)}: ' + ' – '.join(c))


if __name__ == '__main__':
    main()

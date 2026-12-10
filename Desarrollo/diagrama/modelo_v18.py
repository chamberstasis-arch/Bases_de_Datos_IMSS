#!/usr/bin/env python3
"""Modelo relacional v18 y generador de su diagrama.

Fuente única de Desarrollo/diagrama/IMSS_relacional_v18.drawio (se copia a modelo/, contra el que construir.py compara
la base) y de las tablas de columnas de Desarrollo/06_guia_relacional_v18.md. Parte de v17; en verde, solo lo que
cambia en v18: seis tablas dejan su ID numérico y usan su propio código como llave primaria. Si cambia el modelo, se
cambia aquí y se vuelve a generar:

    python3 Desarrollo/diagrama/modelo_v18.py

No usa la base ni el contenedor. Los módulos solo agrupan en el diagrama: en la base todas las tablas van en un
solo esquema (public).
"""
import collections
import os
import re
from html import escape

AQUI = os.path.dirname(os.path.abspath(__file__))
DRAWIO = os.path.join(AQUI, 'IMSS_relacional_v18.drawio')
GUIA = os.path.join(os.path.dirname(AQUI), '06_guia_relacional_v18.md')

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
    'farmacia': ('Farmacia', '#D5E8D4', [['medicamento'], ['receta', 'detalle_receta']]),
    'incapacidad': ('Incapacidades', '#EDE5D3', [['incapacidad']]),
    'hospitalizacion': ('Hospitalización', '#FADBE7', [['ingreso', 'egreso'], ['medico_trata', 'asigna', 'cama']]),
}
FILAS = [['afiliacion', 'organizacion'],
         ['derechohabiencia', 'consulta', 'personal', 'laboratorio'],
         ['expediente', 'farmacia', 'incapacidad', 'hospitalizacion']]

TEL = "telefono ~ '^[0-9]{10}$'"
CORREO = "correo_electronico ~ '^[^@[:space:]]+@[^@[:space:]]+\\.[^@[:space:]]+$'"
CP = "codigo_postal ~ '^[0-9]{5}$'"
CURP = "curp ~ '^[A-Z]{4}[0-9]{6}[HM][A-Z]{5}[A-Z0-9][0-9]$'"
NOTA = 'Restricciones agregadas el 9 de diciembre: '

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
    ('tipo_registro', 'VARCHAR(12)', 'NN NUEVO', 'asegurado o beneficiario; no cambia'),
    ('curp', 'CHAR(18)', 'NN NUEVO', 'sin UNIQUE: hasta dos registros por persona, uno de cada tipo_registro'),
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
    'UNIQUE (curp, tipo_registro)  (a lo más un registro de asegurado y uno de beneficiario por persona)',
    "nss ~ '^[0-9]{11}$'", "tipo_registro IN ('asegurado', 'beneficiario')", CURP, "sexo IN ('H', 'M')",
    'fecha_nacimiento <= CURRENT_DATE', 'fecha_alta >= fecha_nacimiento',
    'fecha_defuncion IS NULL OR fecha_defuncion >= fecha_nacimiento',
    "tipo_sangre IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')", CP, TEL, CORREO,
    'right(nss, 1) = fn_nss_digito(nss)  (Luhn)', 'right(curp, 1) = fn_curp_digito(curp)',
    "substr(curp, 5, 6) = to_char(fecha_nacimiento, 'YYMMDD') AND substr(curp, 11, 1) = sexo",
    "btrim(nombres) <> '' AND btrim(primer_apellido) <> '' AND btrim(calle) <> '' AND btrim(numero_exterior) <> '' "
    "AND btrim(colonia) <> '' AND btrim(municipio) <> '' AND btrim(estado) <> ''"],
   [NOTA + 'los dígitos verificadores del NSS (Luhn) y de la CURP, la CURP con la fecha de nacimiento y el sexo '
    'de la persona, y nombre y domicilio no vacíos.',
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
    "UNIQUE (titular_id) WHERE fecha_baja IS NULL AND parentesco IN ('CONY', 'CONC', 'UCIV')  (índice parcial: una pareja vigente)",
    "UNIQUE (titular_id, parentesco) WHERE fecha_baja IS NULL AND parentesco IN ('PADR', 'MADR')  (índice parcial: un padre y una madre vigentes)"],
   [NOTA + 'a lo más una pareja, un padre y una madre vigentes por titular.',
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
    ('empleado_matricula', 'VARCHAR(12)', 'FK:empleado NUEVO', 'médico que atiende'),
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
    "'oftalmica', 'otica', 'rectal', 'sublingual')"], ['Sin cambios.'])

tabla('receta', 'farmacia', 'Prescripción emitida en una atención', [
    ('folio', 'VARCHAR(20)', 'PK NUEVO', 'sustituye a receta_id'),
    ('cita_id', 'INTEGER', 'FK:cita NN', ''),
    ('fecha_expedicion', 'TIMESTAMP', 'NN', ''),
    ('fecha_surtido', 'TIMESTAMP', '', ''),
], ['fecha_expedicion::date <= CURRENT_DATE', 'fecha_surtido IS NULL OR fecha_surtido >= fecha_expedicion'],
   ['Se quitan `farmacia_id` (siempre la farmacia de la unidad de la cita: 10,264 de 10,264), `horas_limite` '
    '(siempre 72: política) y `fecha_hora_limite` (salía de ella).'])

tabla('detalle_receta', 'farmacia', 'Un medicamento recetado y cuánto se surtió', [
    ('detalle_receta_id', 'SERIAL', 'PK', ''),
    ('receta_folio', 'VARCHAR(20)', 'FK:receta NN NUEVO', 'antes receta_id'),
    ('medicamento_id', 'INTEGER', 'FK:medicamento NN', ''),
    ('dosis', 'VARCHAR(40)', 'NN', ''),
    ('frecuencia', 'VARCHAR(40)', 'NN', ''),
    ('duracion_dias', 'SMALLINT', 'NN', ''),
    ('cantidad', 'SMALLINT', 'NN', ''),
    ('cantidad_surtida', 'SMALLINT', 'NN', ''),
], ['UNIQUE (receta_folio, medicamento_id)', 'duracion_dias > 0', 'cantidad > 0',
    'cantidad_surtida BETWEEN 0 AND cantidad', 'FK receta ON DELETE CASCADE',
    "btrim(dosis) <> '' AND btrim(frecuencia) <> ''"], [NOTA + 'dosis y frecuencia no vacías.'])

# ---- Laboratorio y gabinete
tabla('estudio', 'laboratorio', 'Estudio de laboratorio o gabinete que se puede pedir', [
    ('estudio_id', 'SERIAL', 'PK', ''),
    ('tipo', 'VARCHAR(12)', 'NN NUEVO', 'laboratorio o gabinete'),
    ('nombre', 'VARCHAR(120)', 'NN UQ', ''),
    ('preparacion', 'TEXT', 'NUEVO', 'qué hace el paciente antes (ayuno…); antes «indicaciones»'),
], ["tipo IN ('laboratorio', 'gabinete')"],
   ['Vuelve `tipo` y se quita `area_medica_id` (reunión del 8 de diciembre): el estudio no es de un área. El área que '
    'lo pide sale de la cita de la solicitud, y la que lo realiza, de su cita de realización.',
    '`indicaciones` se renombra `preparacion`: en `egreso` «indicaciones» son órdenes médicas.'])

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
    ('fecha_hora_admision', 'TIMESTAMP', '', 'llegada del paciente al laboratorio'),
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
    ('serie_folio', 'VARCHAR(20)', 'PK NUEVO', 'sustituye a incapacidad_id'),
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

# v18: en verde solo lo que cambia respecto a v17 (columnas cuyo nombre o llave cambian); las demás, «Sin cambios»
CAMBIAN_V18 = {
    'tipo_unidad_medica': ({'clave'}, '`clave` es la llave primaria; se quita `tipo_unidad_medica_id`.'),
    'modalidad': ({'clave'}, '`clave` es la llave primaria; se quita `modalidad_id`.'),
    'empleado': ({'matricula'}, '`matricula` es la llave primaria; se quita `empleado_id`. Las cédulas no pueden '
                                'serlo: admiten nulos.'),
    'receta': ({'folio'}, '`folio` es la llave primaria; se quita `receta_id`.'),
    'solicitud_estudio': ({'folio'}, '`folio` es la llave primaria; se quita `solicitud_estudio_id`.'),
    'incapacidad': ({'serie_folio'}, '`serie_folio` es la llave primaria; se quita `incapacidad_id`.'),
    'unidad_medica': ({'tipo_unidad_medica_clave'}, 'Referencia al tipo por su clave.'),
    'afiliacion': ({'modalidad_clave'}, 'Referencia a la modalidad por su clave.'),
    'cita': ({'empleado_matricula'}, 'Referencia al médico por su matrícula.'),
    'nota_medica': ({'empleado_matricula'}, 'Referencia al médico por su matrícula.'),
    'medico_trata': ({'empleado_matricula'}, 'Referencia al médico por su matrícula.'),
    'detalle_receta': ({'receta_folio'}, 'Referencia a la receta por su folio.'),
    'detalle_solicitud': ({'solicitud_estudio_folio', 'empleado_realiza_matricula', 'empleado_libera_matricula', 'cita_id'},
                          'Referencia a la solicitud por su folio y al personal por su matrícula. Nueva `cita_id` '
                          '(reunión del 8 de diciembre): la cita de laboratorio o gabinete en que se realiza el '
                          'estudio, o la misma urgencia que lo pidió.'),
    'estudio': ({'tipo'}, 'Vuelve `tipo` (laboratorio o gabinete) y se quita `area_medica_id` (reunión del 8 de '
                'diciembre): el área que pide sale de la cita de la solicitud, y la que realiza, de la cita de '
                'realización.'),
    'derechohabiente': ({'tipo_registro'}, '`tipo_registro` (asegurado o beneficiario) dice de qué tipo es cada '
                        'registro y reemplaza el índice sobre el final del agregado médico: UNIQUE (curp, '
                        'tipo_registro). El agregado médico vive solo aquí: en un registro de beneficiario, el NSS y el '
                        'agregado se recalculan (disparador) con cada registro nuevo en `beneficiario`.'),
    'beneficiario': ({'fecha_alta'}, 'Vuelve `fecha_alta` y la tabla guarda el historial: un registro por alta; la '
                     'misma pareja se repite, pero solo una vez sin baja. No lleva agregado médico: vive solo en '
                     '`derechohabiente`, sin duplicarlo.'),
}
for _t, _info in T.items():
    _verdes, _nota = CAMBIAN_V18.get(_t, (set(), 'Sin cambios respecto a v17.'))
    _info['cols'] = [(n, ti, ' '.join(m for m in mk.split() if m != 'NUEVO' or n in _verdes), no)
                     for n, ti, mk, no in _info['cols']]
    _info['cambios'] = [_nota]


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
            if ' WHERE ' in r or '~' in dentro:
                for c in nombradas(dentro):
                    salida[c].append('UQ*')
            else:
                grupo += 1
                for c in nombradas(dentro):
                    salida[c].append(f'U{grupo}')
        elif r.startswith('EXCLUDE'):
            for c in nombradas(r):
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
CARRIL = 11          # separación entre líneas paralelas


class Lienzo:
    def __init__(self):
        self.celdas, self.pos, self.filas, self.fila_de, self.cajas = [], {}, [], {}, {}

    def colocar(self):
        y = 0
        for r, fila in enumerate(FILAS):
            x, alto = 0, 0
            for m in fila:
                w, h = self.modulo(m, x, y)
                self.cajas[m] = (x, y, w, h)
                for t in T:
                    if T[t]['modulo'] == m:
                        self.fila_de[t] = r
                x += w + ENTRE_MODULOS
                alto = max(alto, h)
            self.filas.append((y, y + alto, [self.cajas[m] for m in fila]))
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


def rutas(L):
    """Trazo ortogonal de cada llave foránea, pensado para leerse:
    - sale de la fila de la FK y entra a la tabla referenciada por un punto propio (no todas al mismo renglón);
    - cada línea tiene su propio carril en los huecos entre columnas y en los pasillos entre filas de módulos;
    - en un mismo hueco las líneas se anidan (la de recorrido más corto va más cerca de la tabla), así no se cruzan;
    - nunca pasa por encima de una tabla; si el camino directo choca, rodea por el pasillo entre filas."""
    pos = L.pos

    def borde(t, lado):
        x, _, w, _ = pos[t]
        return x if lado == 0 else x + w

    def fuera(t, lado, d):
        return borde(t, lado) + (d if lado == 1 else -d)

    def centro(t):
        _, y, _, h = pos[t]
        return y + TITULO + (h - TITULO) / 2

    def choques(puntos, origen, destino):
        n = 0
        for k, ((x1, y1), (x2, y2)) in enumerate(zip(puntos, puntos[1:])):
            libre = {origen} if k == 0 else ({destino} if k == len(puntos) - 2 else set())
            for t, (x, y, w, h) in pos.items():
                if t not in libre and min(x1, x2) < x + w + 6 and max(x1, x2) > x - 6 \
                        and min(y1, y2) < y + h + 6 and max(y1, y2) > y - 6:
                    n += 1
        return n

    def pasillo(s):
        return (L.filas[s][1] + L.filas[s + 1][0]) / 2

    def cruce(r, x_obj):
        cajas = sorted(L.filas[r][2])
        xs = [cajas[0][0] - ENTRE_MODULOS / 2] + [(a[0] + a[2] + b[0]) / 2 for a, b in zip(cajas, cajas[1:])] \
            + [cajas[-1][0] + cajas[-1][2] + ENTRE_MODULOS / 2]
        return min(xs, key=lambda c: abs(c - x_obj))

    def pasillos(ra, rb):
        if ra == rb:
            return [[s] for s in (ra - 1, ra) if 0 <= s < len(L.filas) - 1]
        return [list(range(ra - 1, rb - 1, -1))] if rb < ra else [list(range(ra, rb))]

    def trazos(e, ye):
        """Opciones de recorrido con carriles provisionales (a la mitad del hueco)."""
        t, d, ya = e['t'], e['d'], e['ya']
        opciones = []
        for ls in (0, 1):
            sx, pa = fuera(t, ls, 40), (borde(t, ls), ya)
            for lt in (0, 1):
                tx, pb = fuera(d, lt, 40), (borde(d, lt), ye)
                if (tx < pa[0]) if ls == 0 else (tx > pa[0]):
                    opciones.append(dict(tipo='destino', ls=ls, lt=lt, puntos=[pa, (tx, ya), (tx, ye), pb]))
                if (sx < pb[0]) if lt == 0 else (sx > pb[0]):
                    opciones.append(dict(tipo='origen', ls=ls, lt=lt, puntos=[pa, (sx, ya), (sx, ye), pb]))
                for ruta in pasillos(L.fila_de[t], L.fila_de[d]):
                    pts, y_prev = [pa, (sx, ya)], None
                    for n, s in enumerate(ruta):
                        yp = pasillo(s)
                        if n == 0:
                            pts.append((sx, yp))
                        else:
                            xc = cruce(max(s, ruta[n - 1]), tx)
                            pts += [(xc, y_prev), (xc, yp)]
                        y_prev = yp
                    pts += [(tx, y_prev), (tx, ye), pb]
                    opciones.append(dict(tipo='pasillo', ls=ls, lt=lt, ruta=ruta, puntos=pts))
        return opciones

    def costo(e, o):
        pts = o['puntos']
        largo = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(pts, pts[1:]))
        return choques(pts, e['t'], e['d']) * 100000 + largo + 60 * (len(pts) - 2)

    aristas = []
    for t in T:
        for col, d in fks(t):
            i = [c[0] for c in T[t]['cols']].index(col)
            aristas.append(dict(t=t, col=col, d=d, ya=pos[t][1] + TITULO + FILA * i + FILA / 2))

    # 1) recorrido y lados, con la entrada provisional al centro; 2) puntos de entrada propios; 3) se repite el
    # recorrido con la entrada real, por si el camino cambia.
    entrada = {id(e): centro(e['d']) for e in aristas}
    for _ in range(2):
        for e in aristas:
            e.update(min(trazos(e, entrada[id(e)]), key=lambda o: costo(e, o)))
        grupos = collections.defaultdict(list)
        for e in aristas:
            grupos[(e['d'], e['lt'])].append(e)
        for (d, lt), es in grupos.items():
            # llega de arriba la que entra arriba: se ordena por la altura desde la que se acerca
            es.sort(key=lambda e: (e['puntos'][-3][1] if e['tipo'] != 'origen' else e['ya'], e['ya']))
            # no entrar a la altura por la que otra línea cruza ese mismo hueco (se encimarían)
            lo, hi = sorted((borde(d, lt), fuera(d, lt, ENTRE_COLUMNAS / 2)))
            ocupadas = set()
            for e2 in aristas:
                a, b = sorted((e2['puntos'][0][0], e2['puntos'][1][0]))
                if min(b, hi) - max(a, lo) > 0:
                    ocupadas.add(round(e2['ya']))
            libres = [f for f in range(len(T[d]['cols']))
                      if round(pos[d][1] + TITULO + FILA * f + FILA / 2) not in ocupadas] or list(range(len(T[d]['cols'])))
            n, k = len(libres), len(es)
            filas, ult = [], -1
            for j in range(k):
                f = max(ult + 1, min(n - 1, int((j + 0.5) * n / k)))
                filas.append(min(f, n - 1))
                ult = filas[-1]
            for e, f in zip(es, filas):
                entrada[id(e)] = pos[d][1] + TITULO + FILA * libres[f] + FILA / 2

    # 4) carriles: en cada hueco, la línea de tramo vertical más corto va más cerca de su tabla
    canales = collections.defaultdict(list)
    for e in aristas:
        p = e['puntos']
        if e['tipo'] == 'destino':
            canales[('h', e['lt'], borde(e['d'], e['lt']))].append((abs(p[1][1] - p[2][1]), id(e), e, 1))
        elif e['tipo'] == 'origen':
            canales[('h', e['ls'], borde(e['t'], e['ls']))].append((abs(p[1][1] - p[2][1]), id(e), e, 1))
        else:
            canales[('h', e['ls'], borde(e['t'], e['ls']))].append((abs(p[1][1] - p[2][1]), id(e), e, 1))
            canales[('h', e['lt'], borde(e['d'], e['lt']))].append((abs(p[-3][1] - p[-2][1]), id(e), e, len(p) - 3))
            for k in range(3, len(p) - 4, 2):
                canales[('c', p[k][0])].append((abs(p[k][1] - p[k + 1][1]), id(e), e, k))
            for k in range(2, len(p) - 3, 2):
                canales[('p', p[k][1])].append((abs(p[k][0] - p[k + 1][0]), id(e), e, k))
    nuevos = {id(e): [list(q) for q in e['puntos']] for e in aristas}
    for clave, usos in canales.items():
        usos.sort(key=lambda u: (u[0], u[1]))
        for rango, (_, ide, e, k) in enumerate(usos):
            pts = nuevos[ide]
            if clave[0] == 'h':
                lado, x0 = clave[1], clave[2]
                x = x0 + (16 + CARRIL * rango) * (1 if lado == 1 else -1)
                pts[k][0] = pts[k + 1][0] = x
            elif clave[0] == 'c':
                x = clave[1] - CARRIL * (len(usos) - 1) / 2 + CARRIL * rango
                pts[k][0] = pts[k + 1][0] = x
            else:
                y = clave[1] - CARRIL * (len(usos) - 1) / 2 + CARRIL * rango
                pts[k][1] = pts[k + 1][1] = y
    salida = []
    for e in aristas:
        pts = nuevos[id(e)]
        pts[1][1] = e['ya']                       # sale a la altura de su FK
        pts[-1][1] = pts[-2][1] = entrada[id(e)]  # entra por su propio punto
        salida.append((e['t'], e['col'], e['d'], e['ls'], e['lt'], [tuple(q) for q in pts[1:-1]],
                       e['ya'], entrada[id(e)]))
    return salida


def verificar_trazo():
    """Cuenta líneas que pasan sobre una tabla y tramos de dos líneas encimados (mismo eje, mismo tramo)."""
    L = Lienzo()
    L.colocar()
    sobre, segmentos = 0, []
    for t, _, d, sx, tx, puntos, ya, yb in rutas(L):
        ax, ay, aw, ah = L.pos[t]
        bx, by, bw, bh = L.pos[d]
        todo = [(ax + aw * sx, ya)] + list(puntos) + [(bx + bw * tx, yb)]
        for k, (p, q) in enumerate(zip(todo, todo[1:])):
            libre = {t} if k == 0 else ({d} if k == len(todo) - 2 else set())
            for n, (x, y, w, h) in L.pos.items():
                if n not in libre and min(p[0], q[0]) < x + w and max(p[0], q[0]) > x \
                        and min(p[1], q[1]) < y + h and max(p[1], q[1]) > y:
                    sobre += 1
            segmentos.append((t, d, p, q))
    encimados = 0
    for i, (t1, d1, p1, q1) in enumerate(segmentos):
        for t2, d2, p2, q2 in segmentos[i + 1:]:
            if (t1, d1) == (t2, d2):
                continue
            for eje in (0, 1):
                otro = 1 - eje
                if p1[eje] == q1[eje] == p2[eje] == q2[eje]:
                    a1, b1 = sorted((p1[otro], q1[otro]))
                    a2, b2 = sorted((p2[otro], q2[otro]))
                    if min(b1, b2) - max(a1, a2) > 1:
                        encimados += 1
    return sobre, encimados


def a_drawio():
    L = Lienzo()
    L.colocar()
    n_col = sum(len(t['cols']) for t in T.values())
    n_fk, n_circ, _, _ = circuitos()
    out = ['<mxfile host="app.diagrams.net" pages="2">',
           '  <diagram name="1. Relacional v18 (módulos)" id="rel-imss-v18">',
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
    cel('titulo', 'IMSS v18 — Diagrama relacional por módulos',
        'text;html=1;fontSize=44;fontStyle=1;align=left;verticalAlign=middle;', 0, -330, 2400, 80)
    ley = ('<b>Notación</b> (igual que v15)<br>PK = llave primaria (subrayada) · FK = llave foránea · PK FK = la PK '
           'también es FK<br>NN = NOT NULL · UQ = UNIQUE · GEN = columna generada (STORED) · CK = está en un CHECK<br>'
           'U1, U2… = forma parte de un UNIQUE de varias columnas (mismo número, mismo UNIQUE) · UQ* = UNIQUE '
           'parcial o con expresión (índice) · EX = exclusión (sin traslapes). El detalle de cada una, en la página 2<br>'
           '<b>Pata de gallo</b> (lado de la tabla hija, donde está la FK): ‖ = exactamente uno (FK NOT NULL) · '
           'o| = cero o uno (FK opcional) · o&lt; = cero o muchos · o| en la hija = 1:1<br><br>'
           f'<font color="{VERDE}"><b>Verde</b></font> = columna que cambia en v18 (nueva llave primaria o renombrada).<br>'
           '<b>Los módulos solo agrupan el dibujo</b>: en la base todas las tablas van en un solo esquema '
           '(<i>public</i>), sin prefijos.<br><br>'
           f'<b>Resumen</b>: {len(T)} tablas · {n_col} columnas · {n_fk} llaves foráneas · {n_circ} circuitos, '
           'todos justificados (página 2). v17: 36 · 266 · 47 · 12.')
    cel('leyenda', ley, 'rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#666666;align=left;'
        'verticalAlign=top;spacingLeft=16;spacingTop=12;fontSize=16;', 0, -230, 1500, 200)

    # aristas: debajo de las tablas (se escriben antes), con puntos fijos como en v15
    for k, (t, col, d, sx, tx, puntos, ya, yb) in enumerate(rutas(L)):
        ax, ay, aw, ah = L.pos[t]
        bx, by, bw, bh = L.pos[d]
        m = marcas(next(c for c in T[t]['cols'] if c[0] == col))
        unica = 'UQ' in m or ('PK' in m and sum('PK' in marcas(c) for c in T[t]['cols']) == 1)
        ini = 'ERzeroToOne' if unica else 'ERzeroToMany'
        fin = 'ERmandOne' if 'NN' in m or 'PK' in m else 'ERzeroToOne'
        estilo = (f'html=1;rounded=0;edgeStyle=none;strokeColor=#444444;strokeWidth=1.2;startArrow={ini};'
                  f'endArrow={fin};startFill=0;endFill=0;startSize=10;endSize=10;exitX={sx};'
                  f'exitY={(ya - ay) / ah:.4f};exitDx=0;exitDy=0;exitPerimeter=0;entryX={tx};'
                  f'entryY={(yb - by) / bh:.4f};entryDx=0;entryDy=0;entryPerimeter=0;jumpStyle=arc;jumpSize=8;')
        out.append(f'        <mxCell id="fk{k}" edge="1" parent="1" source="t_{t}" target="t_{d}" style="{estilo}" '
                   f'value=""><mxGeometry relative="1" as="geometry"><Array as="points">'
                   + ''.join(f'<mxPoint x="{x:.0f}" y="{y:.0f}" />' for x, y in puntos)
                   + '</Array></mxGeometry></mxCell>')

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
           'persona<br>• tipo de estudio y de solicitud: categoría del área del estudio<br>• Glasgow total: suma de '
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
    out = ['  <diagram name="2. Constraints y checks v18" id="constraints-v18">',
           '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
           'pageScale="1" pageWidth="827" pageHeight="1169" math="0" shadow="0">',
           '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />',
           f'        <mxCell id="t2" parent="1" style="text;html=1;fontSize=36;fontStyle=1;align=left;verticalAlign=middle;" '
           f'value="IMSS v18 — Restricciones, cálculos y circuitos" vertex="1"><mxGeometry y="20" width="1600" height="70" '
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
                   f'| v17 | {len(T)} | 266 | {n_fk} | {n_circ} |\n'
                   f'| **v18** | **{len(T)}** | **{sum(len(t["cols"]) for t in T.values())}** | **{n_fk}** | '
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
    sobre, encimados = verificar_trazo()
    print(f'trazo: {sobre} tramos sobre tablas, {encimados} tramos encimados')
    print('dobles:', dobles)
    for c in cortos:
        print(f'  {len(c)}: ' + ' – '.join(c))


if __name__ == '__main__':
    main()

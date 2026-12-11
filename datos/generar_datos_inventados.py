#!/usr/bin/env python3
"""Genera datos FICTICIOS para las tablas que los catálogos depurados no cubren: derechohabientes con su historia de 2000
a la fecha de corte (afiliaciones, citas, urgencias, hospitalizaciones, recetas, estudios, expediente, notas médicas
e incapacidades). Dos cargas con las mismas reglas y la misma plantilla:
  · básica:  5,000 derechohabientes (5,420 registros, unas 275 mil filas). Se versiona en git y se carga fila por fila con todo activo.
  · masiva:  1,000,000 (unos 38 millones de filas, 3.6 GB de CSV). Se carga como pg_restore (sql/14_carga_masiva.sql).

Todo es reproducible (semilla fija por estado) y reconocible como inventado:
  CURP con entidad 'XX' (no existe) · NSS de la subdelegación '00' · las llaves de cada tabla son enteras y consecutivas
  teléfonos que inician con '000' (10 dígitos) · correos con los dominios reservados example.com/.net/.org
Las reglas clínicas y de negocio están en datos/reglas/*.csv (ver datos/reglas.py); los valores, en la plantilla
datos/plantilla.py (nombres por generación, apellidos, puestos, padecimientos, textos
clínicos), de los catálogos de apoyo de datos/catalogos (direcciones, síntomas, diagnósticos, triage) y de
datos/plantillas_gabinete.csv (método e interpretación de cada estudio de gabinete).

Reglas (las cargas no confirman nada sin fn_exigir_reglas() y sql/30_verificacion.sql las vuelve a revisar):
  · Edad de 1 a 99 años: todos nacieron entre 1928 y un año antes del corte.
  · Población por estado proporcional a sus unidades de medicina familiar; cada persona se atiende en su estado.
  · Personal por plazas: cada consultorio, laboratorio o puesto tiene una sucesión de titulares a lo largo de los
    años, con una edad (la de su CURP) entre 27 y 65 mientras la ocupan. Cada hecho lo firma quien ocupaba la plaza.
  · Trayectorias: empleos con cambios y huecos, jubilación (pensión), hijos que nacen, a los 16 pasan a estudiantes
    y a veces se vuelven asegurados; parejas que se registran y a veces se separan. Cada parentesco en su rango:
    HIJO hasta la víspera de los 16, HEST de los 16 a los 25 o HINC desde los 16 sin límite (nunca dos registros
    vigentes a la vez).
  · Afiliación según el registro patronal (posiciones 9 y 10 de su número): empleos (10) en registros de empresas,
    con un puesto general o del giro del patrón (datos/reglas/puestos.csv); estudiantes (32, seguro facultativo) en
    una institución educativa de su estado, con fin de vigencia y sin otra afiliación; pensionados (PE), Seguro de
    Salud para la Familia (33) y continuación voluntaria (40, con 52 semanas en los 5 años previos a la baja) en un
    registro del IMSS; trabajadores del gobierno (38) donde hay registros de esa modalidad.
  · Derecho a servicio: solo hay citas en días con afiliación vigente, propia o como beneficiario de un asegurado
    vigente; ni médico ni paciente tienen dos citas a la vez.
  · Horario: cada consulta o urgencia cae en las horas del turno de su médico (datos/reglas/turnos.csv) y la consulta
    de medicina familiar y de especialidad, en día hábil (datos/catalogos/reglas/calendario_laboral.csv); las
    urgencias atienden todos los días y la Atención Médica Continua, de 8 a 14 h en fin de semana y festivo.
  · Defunciones planeadas (no de titulares con beneficiarios a su cargo): cierran afiliación, registro y
    adscripción; algunas ocurren en urgencias o en el hospital; nunca hay citas posteriores. La baja por pérdida
    del derecho también cierra adscripción y registros (como beneficiario y como titular).
  · Cardinalidades: un expediente por derechohabiente; toda cita atendida con su nota, toda urgencia con triage,
    toda receta con medicamentos, toda solicitud con estudios y todo estudio liberado con sus resultados; toda
    estancia con médico tratante y cubierta por camas del ingreso al egreso; quien atiende es de la misma unidad.
  · Coherencia clínica: el diagnóstico de cada cita es acorde a sexo y edad; el motivo y los síntomas son del mismo
    sistema; la receta, los estudios, la especialidad y el área de hospitalización corresponden al diagnóstico;
    los padecimientos crónicos de cada persona generan sus consultas de control. La receta no repite principio
    activo; la talla de cada persona crece y luego se mantiene, y el peso concuerda con su obesidad.
    Edad, frecuencia y diagnóstico de cada medicamento, signos vitales por edad, causas de muerte, grupo sanguíneo y prueba de embarazo siguen datos/reglas.
  · Incapacidades en series: inicial, subsecuentes y recaída (solo de riesgo de trabajo). La subsecuente empieza al
    día siguiente de que termina la anterior, en otra cita (una cita expide a lo más una incapacidad).
  · Beneficiarios: una fila por titular y familiar, con el parentesco más reciente; quien no cotiza lleva el NSS de
    su titular. Quien cotiza y además es (o fue) beneficiario tiene dos registros con la misma CURP, cada uno con su
    expediente; cada cita va al registro que le daba el derecho ese día. El agregado médico distingue a cada persona dentro de un NSS: número, sexo (M/F), año de nacimiento
    y tipo de asegurado o parentesco.
  · Laboratorio: cada resultado usa el renglón del parámetro que corresponde al sexo y la edad del paciente.
Antes de escribir los CSV, validar_estado() revisa en los datos de cada estado las reglas de ese estado.

Cada estado se genera en un proceso aparte con IDs locales; al final se renumeran en un solo juego de CSV, con IDs
consecutivos desde 1 en cada tabla (sin huecos) y un expediente por derechohabiente (expediente_id = derechohabiente_id).
Salida:  básica → datos/csv_basica/*.csv y sql/21_carga_basica.sql
         masiva → datos/csv_masiva/*.csv y sql/22_carga_masiva.sql
Uso:     python3 datos/generar_datos_inventados.py --carga basica|masiva [--derechohabientes N] [--procesos N]
         --salida CARPETA: los CSV y su script (carga.sql) van a esa carpeta y no se toca ni datos/csv_* ni sql/ (pruebas);
         en ese caso el proceso es uno solo, salvo que se pida otro número
"""
import argparse
import bisect
import csv
import math
import multiprocessing
import os
import random
import re
import shutil
import sys
import time
import unicodedata
import zlib
from collections import defaultdict
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plantilla as P  # noqa: E402
import reglas as RG  # noqa: E402
from comun import RAIZ, aplica_parametro, catalogo, cp, entero, renglones_fuera_del_estudio, texto  # noqa: E402

SEMILLA = 20261204
HOY = date(2026, 12, 2)                 # fecha de corte de los datos
AHORA = datetime(2026, 12, 2)
INICIO = date(2026, 1, 1)               # primeros datos clínicos (citas, recetas, estudios…): de enero de 2026
INICIO_VIDA = date(2000, 1, 1)          # las defunciones y las afiliaciones conservan su historia anterior
HORIZONTE = (date(2027, 2, 28) - HOY).days    # días hacia adelante con citas programadas: hasta febrero de 2027
ESTABLE = 240                           # días después del corte sin vencimientos (el estatus guardado sigue valiendo)
FIN_ABIERTO = HOY + timedelta(days=HORIZONTE + 1)
NAC_MIN = date(1921, 12, 3)             # edades de 0 a 105 años al corte (D6)
NAC_MAX = date(2026, 11, 25)            # hay recién nacidos de días (D6)
PRIMERA_AFILIACION = date(1943, 1, 19)  # el IMSS empezó a operar el 19 de enero de 1943 (G5): ninguna afiliación antes
# Dos cargas con las mismas reglas; solo cambian el volumen y la forma de insertar (ver escribir_sql)
CARGAS = {
    'basica': dict(derechohabientes=5_000, carpeta='csv_basica', script='21_carga_basica.sql'),
    'masiva': dict(derechohabientes=1_000_000, carpeta='csv_masiva', script='22_carga_masiva.sql'),
}
# Horas del día en que atiende cada turno (datos/reglas/turnos.csv; el nocturno cruza la medianoche) y el último día de
# la semana con consulta de medicina familiar y de especialidad (5 = viernes; las urgencias atienden todos los días)
HORAS_TURNO = {x['turno']: [h % 24 for h in range(x['hora_inicio'], x['hora_fin'] + (24 if x['hora_fin'] <= x['hora_inicio'] else 0))]
               for x in RG.leer('turnos')}
# Calendario laboral (datos/catalogos/reglas/calendario_laboral.csv): la consulta externa y los estudios con cita solo
# en día hábil (sin sábados, domingos ni festivos de la LFT; Jueves y Viernes Santo sí cuentan); urgencias, hospitalización
# y la Atención Médica Continua (de 8 a 14 h en fin de semana y festivo) atienden todos los días
HABIL = {date.fromisoformat(x['fecha']): x['es_dia_habil'] == 'si' for x in RG.leer('calendario_laboral')}


def es_habil(d):
    return HABIL.get(d, d.isoweekday() <= 5)


PERSONAS_POR_UMF = 6_000               # básica: derechohabientes (de toda la historia) por UMF elegida; la masiva usa todas
PERSONAS_POR_CONSULTORIO = 1_500
PERSONAS_POR_HOSPITAL = 14_000
PISO_UMF = 0.3                          # masiva: peso mínimo de una UMF, como fracción del promedio de su estado
N_ALTA = 12                             # hospitales de alta especialidad (UMAE) con pacientes
ESCALA_CITAS = 1.9                      # multiplica las tasas anuales de consulta por edad (≈ 5 citas por persona de
                                        # enero de 2026 a febrero de 2027, con los estudios)
# peso de cada una de las demás modalidades (margenes.csv); la 13 (campo) pesa doble en los estados que tienen sus registros
CAMPO_X = 6                              # en los estados con registros del campo (13), las otras modalidades pesan 6 veces más
PESO_OTRA_MOD = {'13': 6.6, '36': 0.9, '14': 0.13, '30': 0.13, '42': 0.2, '43': 0.13, '44': 0.07, '35': 0.04, '17': 0.02}
P_OTRAS_MOD = 4.3                       # % de titulares en las demás modalidades con registros (campo, cañeros, …)
P_HIJO_INCAPACITADO = 0.05              # de los hijos de 16 o más que no estudian, los que siguen de beneficiarios por
                                        # una incapacidad (HINC)
P_ERRADICACION = 0.3                    # de las recetas de úlcera o gastritis crónica (K25, K26, K29.5), las que
                                        # erradican H. pylori: siempre el esquema completo
P_PISO_RECETA = True                      # R5: cada presentación recetable se receta al menos una vez en cada estado (si hay un caso apto)
P_RECETA_SIN_SURTIR = 0.007              # de las recetas, las que el paciente nunca recoge (vencen sin surtirse)
P_DESABASTO = 0.15                      # de los renglones, los que caen en una semana de desabasto de su medicamento en la unidad
P_COMPLEMENTO = 0.998                    # de los surtidos parciales por desabasto, los que se completan dentro del plazo
P_SURTE_EN_SU_UMF = 0.08                # de las recetas con puros medicamentos de nivel 1, las que se surten en la UMF del paciente
P_COMUN = 0.62                          # de las consultas sin padecimiento crónico, niño sano ni prenatal, las que salen de los diagnósticos más frecuentes
P_TRIAGE_SIN_GLASGOW = 0.05             # de los triages amarillo, verde y azul, los que no llevan Glasgow (ck_triage_glasgow_completo lo permite)
PLAZO_RECETA, PLAZO_MAXIMO = 15, 30     # días naturales para surtir una receta (IMSS: receta-vale); en antibióticos, su duración
P_FIN_DE_SEMANA = 0.5                   # de las citas que caen en día inhábil, las que son consulta aguda (el resto pasa a día hábil)
P_CONTINUACION_VIGENTE = 0.8            # de las continuaciones voluntarias (40), las que siguen vigentes al corte
P_INCAPACIDAD = 0.08                    # probabilidad de que una cita atendida de un asegurado abra una incapacidad
CARPETA = PARTES = None                 # las fija main() según la carga
# diagnósticos que solo llevan los medicamentos de su propia lista (datos/reglas/medicamentos_diagnostico.csv), sin los
# de urgencias ni los de su categoría: dengue, chikungunya y zika, las exantemáticas y la parotiditis (virales: sin
# antibióticos ni AINE), y la tuberculosis (sus antifímicos están en el catálogo ampliado pero sin regla, y lo que no tiene regla no se receta: sin receta)
SOLO_SU_LISTA = re.compile(r'A1[5-9]|A9[0-2]|B0[156]|B08\.4|B26')

VALIDAR_DOMICILIO = (('calle', 120, True), ('colonia', 80, True), ('codigo_postal', 5, True), ('ciudad', 80, False),
                     ('municipio', 80, True), ('estado', 40, True))
# área médica con consultorio -> especialidad de su médico (None: médico general)
CONSULTA_AREAS = {1: 'Medicina Familiar', 3: None, 8: None, 9: 'Medicina de Urgencias', 12: 'Medicina Interna',
                  14: 'Pediatría', 16: 'Ginecología y Obstetricia', 17: 'Traumatología y Ortopedia',
                  18: 'Cardiología', 25: 'Nefrología', 26: 'Neumología', 32: 'Dermatología', 33: 'Oftalmología'}
AREAS_HOSPITAL = (12, 13, 14, 16, 17, 18)
PENSIONADOS_ID = 45             # modalidad_id de los pensionados, que no tienen número oficial (clave interna 'PE')
# sigla de cada tipo_unidad_medica_id, en el orden del catálogo (tipo_unidad_medica ya solo tiene el nombre)
SIGLAS_UNIDAD = ('BS CCSM CEXT HCARD HESP HGO HGOMF HGO_UMAE HGP HGPMF HGP_UMAE HGR HGRMF HGS HGSMF HGZ HGZMF HG_UMAE '
                 'HINF HONCO HORTO HPED HPSIQ HPSIQMF HTO LRCE UCMA UDDX UMAA UMF UMF/UMAA UMFH UMFR').split()
# nombre de un área de especialidad que no es el de su especialidad
ESPECIALIDAD_DEL_AREA = {'Pediatría Médica': 'Pediatría', 'Oncología Quirúrgica': 'Cirugía Oncológica',
                         'Cirugía Cardiovascular y Torácica': 'Cirugía Cardiotorácica',
                         'Otorrinolaringología': 'Otorrinolaringología y Cirugía de Cabeza y Cuello',
                         'Angiología y Cirugía Vascular': 'Angiología, Cirugía Vascular y Endovascular',
                         'Medicina Física y Rehabilitación': 'Medicina de Rehabilitación'}
# quién libera los estudios de cada área (la regla admite laboratorista, técnico radiólogo o químico)
CAMAS_POR_ENFERMERA, ENF_BASE_X, NO_CLINICO_X = 2, 19, 4.2     # plantilla: médicos ~18 %, enfermería ~27 % de los empleados
LIBERA = {45: ('quimico', 2), 47: ('laboratorista', 1), 48: ('quimico', 1), 51: ('quimico', 1),
          46: ('tecnico_radiologo', 2), 50: ('tecnico_radiologo', 1), 52: ('tecnico_radiologo', 1),
          53: ('tecnico_radiologo', 1), 54: ('tecnico_radiologo', 1), 61: ('tecnico_radiologo', 1), 62: ('tecnico_radiologo', 2)}
# Gabinete de alta especialidad: además del técnico, su médico (Medicina Nuclear y Hemodinamia, R6)
ESPECIALISTA_GABINETE = {61: 'Medicina Nuclear e Imagenología Molecular', 62: 'Cardiología Intervencionista'}
# Triage: los rangos que definen cada color y el color según la gravedad están en datos/reglas (triage_colores.csv,
# triage_gravedad.csv); se leen en G.triage y G.color_por_gravedad.
COLORES = ['rojo', 'naranja', 'amarillo', 'verde', 'azul']

MEDICAMENTO = re.compile(r'(?i)medicamento|tratamiento indicado|apego estricto al tratamiento')
DOMICILIO = 'calle numero_exterior numero_interior colonia codigo_postal ciudad municipio estado'
PLAN = [  # tabla, columnas, generada por estado (True) o una sola vez (False); en orden de carga
    ('consultorio', 'consultorio_id area_unidad_id numero', False),
    ('empleado', 'empleado_id consultorio_id especialidad_id matricula_interna curp nombres primer_apellido segundo_apellido '
                 'puesto tipo_contrato turno cedula_profesional cedula_especialidad telefono correo_electronico', False),
    ('derechohabiente', 'derechohabiente_id nss agregado_medico curp nombres primer_apellido segundo_apellido sexo '
                        'fecha_nacimiento lugar_nacimiento fecha_alta fecha_defuncion tipo_sangre ' + DOMICILIO +
                        ' telefono correo_electronico', True),
    ('beneficiario', 'beneficiario_id titular_id familiar_id parentesco fecha_alta fecha_baja', True),
    ('adscripcion', 'adscripcion_id derechohabiente_id consultorio_id turno fecha_inicio fecha_fin', True),
    ('afiliacion', 'afiliacion_id derechohabiente_id registro_patronal_id modalidad_id puesto_trabajo '
                   'fecha_alta fecha_fin_vigencia fecha_baja', True),
    ('cita', 'cita_id derechohabiente_id area_unidad_id empleado_id fecha_hora motivo estatus fecha_hora_egreso_urgencias '
             'destino_urgencias', True),
    ('triage', 'triage_id cita_id fecha_hora_inicio fecha_hora_fin color apertura_ocular respuesta_verbal '
               'respuesta_motora', True),
    ('receta', 'receta_id cita_id folio_interno fecha_expedicion fecha_vencimiento', True),
    ('detalle_receta', 'detalle_receta_id receta_id medicamento_id dosis frecuencia duracion_dias cantidad', True),
    ('surtido', 'surtido_id detalle_receta_id farmacia_id fecha_hora cantidad', True),
    ('solicitud_estudio', 'solicitud_estudio_id cita_id folio_interno fecha_orden diagnostico_presuntivo fecha_hora_admision '
                          'fecha_hora_cancelacion', True),
    ('detalle_solicitud', 'detalle_solicitud_id solicitud_estudio_id estudio_id cita_id empleado_realiza_id empleado_libera_id '
                          'metodo fecha_hora_realizacion fecha_hora_liberacion fecha_hora_entrega interpretacion '
                          'archivo', True),
    ('resultado', 'resultado_id detalle_solicitud_id parametro_id valor_numerico valor_texto', True),
    ('cama', 'cama_id area_unidad_id numero censable estatus', True),
    ('ingreso', 'ingreso_id cita_id fecha_hora_ingreso via_procedencia diagnostico_ingreso', True),
    ('asigna', 'asigna_id ingreso_id cama_id fecha_hora_inicio fecha_hora_fin motivo_cambio', True),
    ('medico_trata', 'medico_trata_id ingreso_id empleado_id rol fecha_hora_inicio fecha_hora_fin', True),
    ('egreso', 'egreso_id ingreso_id fecha_hora_egreso tipo_egreso diagnostico_egreso condicion_clinica '
               'indicaciones persona_recibe', True),
    ('expediente', 'expediente_id derechohabiente_id fecha_apertura', True),
    ('nota_medica', 'nota_medica_id cita_id expediente_id empleado_id tipo fecha_hora sintomas diagnostico pronostico '
                    'recomendaciones', True),
    ('signos_vitales', 'signos_vitales_id cita_id fecha_hora peso talla presion_sistolica presion_diastolica '
                       'temperatura frecuencia_cardiaca frecuencia_respiratoria glucosa saturacion_oxigeno', True),
    ('incapacidad', 'incapacidad_id cita_id serie_folio_interna ramo_seguro tipo fecha_expedicion fecha_inicio dias_autorizados',
     True),
]
# Toda llave de la base es un entero «tabla_id». PLAN lleva además la matrícula y los folios, que ya no son columnas:
# se quedan en las filas internas (columnas *_interna) y publicar() no las escribe (el folio de una receta, solicitud o incapacidad es su ID).
NO_SE_ESCRIBE = {'empleado': {'matricula_interna'}, 'receta': {'folio_interno'}, 'solicitud_estudio': {'folio_interno'},
                'incapacidad': {'serie_folio_interna'}}


def modalidad_oficial(n):
    """modalidad_id de la base (el número del IMSS; pensionados = 45) a partir del consecutivo interno."""
    clave = next(c for c, i in G.modalidad.items() if i == n)
    return PENSIONADOS_ID if clave == 'PE' else int(clave)


CODIGOS = {'modalidad_id': modalidad_oficial}   # columna -> (consecutivo interno -> valor en la base)


def publicar(tabla, columnas):
    """(columnas del CSV, función que convierte una fila interna en la fila que se carga)."""
    quedan = [(i, c) for i, c in enumerate(columnas) if c not in NO_SE_ESCRIBE.get(tabla, ())]
    cambia = [(k, CODIGOS[c]) for k, (_, c) in enumerate(quedan) if c in CODIGOS]

    def fila(x):
        y = [x[i] for i, _ in quedan]
        for k, codigo in cambia:
            if y[k] not in (None, ''):
                y[k] = codigo(int(y[k]))
        return y
    return [c for _, c in quedan], fila


# Columnas con IDs generados por estado: al unir se les suma lo que ocupan los estados anteriores.
DESPLAZA = {
    'derechohabiente': {'derechohabiente_id': 'P'},
    'beneficiario': {'beneficiario_id': 'beneficiario', 'titular_id': 'P', 'familiar_id': 'P'},
    'adscripcion': {'adscripcion_id': 'adscripcion', 'derechohabiente_id': 'P'},
    'afiliacion': {'afiliacion_id': 'afiliacion', 'derechohabiente_id': 'P'},
    'cita': {'cita_id': 'cita', 'derechohabiente_id': 'P'},
    'triage': {'triage_id': 'triage', 'cita_id': 'cita'},
    'receta': {'receta_id': 'receta', 'cita_id': 'cita'},
    'detalle_receta': {'detalle_receta_id': 'detalle_receta', 'receta_id': 'receta'},
    'surtido': {'surtido_id': 'surtido', 'detalle_receta_id': 'detalle_receta'},
    'solicitud_estudio': {'solicitud_estudio_id': 'solicitud_estudio', 'cita_id': 'cita'},
    'detalle_solicitud': {'detalle_solicitud_id': 'detalle_solicitud', 'solicitud_estudio_id': 'solicitud_estudio',
                          'cita_id': 'cita'},
    'resultado': {'resultado_id': 'resultado', 'detalle_solicitud_id': 'detalle_solicitud'},
    'cama': {'cama_id': 'cama'},
    'ingreso': {'ingreso_id': 'ingreso', 'cita_id': 'cita'},
    'asigna': {'asigna_id': 'asigna', 'ingreso_id': 'ingreso', 'cama_id': 'cama'},
    'medico_trata': {'medico_trata_id': 'medico_trata', 'ingreso_id': 'ingreso'},
    'egreso': {'egreso_id': 'egreso', 'ingreso_id': 'ingreso'},
    'expediente': {'expediente_id': 'P', 'derechohabiente_id': 'P'},
    'nota_medica': {'nota_medica_id': 'nota_medica', 'cita_id': 'cita', 'expediente_id': 'P'},
    'signos_vitales': {'signos_vitales_id': 'signos_vitales', 'cita_id': 'cita'},
    'incapacidad': {'incapacidad_id': 'incapacidad', 'cita_id': 'cita'},
}
ENTIDADES = sorted({e for cols in DESPLAZA.values() for e in cols.values()} - {'P'})   # = nombre de su tabla
# secuencias que hay que avanzar después de insertar con IDs explícitos
IDENTIDADES = [(t, c.split()[0]) for t, c, _ in PLAN]

R = random.Random(SEMILLA)              # cada proceso lo reemplaza por el generador de su estado
# Segundo generador por estado, solo para el correo y las fechas de realización y validación de estudios: así R
# sigue la misma secuencia y el resto de los datos no cambia.
R2 = random.Random(SEMILLA)


# ---------------------------------------------------------------------------------------------- recetas: cantidad y farmacias
def tomas_por_dia(frecuencia):
    """Tomas al día de una frecuencia («cada 8 horas» → 3; «cada 7 días» → 1/7); None si es una dosis única."""
    f = frecuencia.lower()
    if 'dosis única' in f or 'dolor torácico' in f:
        return None
    m = re.search(r'cada (\d+) horas', f)
    if m:
        return 24 / int(m.group(1))
    m = re.search(r'cada (\d+) días', f)
    if m:
        return 1 / int(m.group(1))
    if 'tres veces por semana' in f:
        return 3 / 7
    if 'por semana' in f:
        return 1 / 7
    if 'evacuación' in f:
        return 3
    return 1


def piezas_por_toma(dosis):
    """(piezas por toma, unidad): «2 tabletas» → (2, 'tableta'); «1/2 tableta» → (0.5, 'tableta'); «10 mL» → (10, 'ml')."""
    m = re.match(r'(\d+)/(\d+)', dosis)
    n = int(m.group(1)) / int(m.group(2)) if m else None
    if n is None:
        m = re.match(r'(\d+(?:\.\d+)?)', dosis)
        n = float(m.group(1)) if m else 1
    d = dosis.lower()
    for clave, unidad in (('ml', 'ml'), ('gota', 'gota'), ('disparo', 'disparo'), ('inhalaci', 'disparo'), ('nebuliz', 'nebulizacion'),
                          (' ui', 'ui'), ('capa', 'aplicacion'), ('sobre', 'sobre'), ('ampolleta', 'ampolleta'),
                          ('supositorio', 'supositorio'), ('bolsa', 'bolsa')):
        if clave in d:
            return (1 if clave == 'capa' else n), unidad
    if 'mg' in d:
        return 1, 'tableta'
    return n, 'tableta'


# piezas (o mL, gotas, disparos, UI, aplicaciones) que trae un envase de cada unidad
ENVASE = {'tableta': 30, 'ml': 120, 'gota': 200, 'disparo': 200, 'nebulizacion': 15, 'ui': 1000, 'aplicacion': 60,
          'sobre': 1, 'ampolleta': 1, 'supositorio': 6, 'bolsa': 1}


def cantidad_envases(dosis, frecuencia, dias):
    """Cantidad = dosis × tomas al día × días ÷ lo que trae la presentación, hacia arriba (mínimo 1, máximo 20)."""
    por_toma, unidad = piezas_por_toma(dosis)
    tomas = tomas_por_dia(frecuencia)
    total = por_toma * (1 if tomas is None else max(tomas * dias, 1))
    return max(1, min(20, math.ceil(total / ENVASE[unidad] - 1e-9)))


def cargar_farmacias():
    """unidad_medica_id -> (farmacia_id, apertura, cierre, solo entre semana) de datos/fuentes/farmacia.csv."""
    r = {}
    with open(os.path.join(RAIZ, 'datos', 'fuentes', 'farmacia.csv'), newline='', encoding='utf-8') as f:
        for x in csv.DictReader(f):
            if x['estatus'] == 'activa':
                r[int(x['unidad_medica_id'])] = (int(x['farmacia_id']), datetime.strptime(x['hora_apertura'], '%H:%M:%S').time(),
                                                 datetime.strptime(x['hora_cierre'], '%H:%M:%S').time(),
                                                 x['dias'] != 'lunes a domingo')
    return r


def en_horario(farmacia, t, azar):
    """La primera fecha y hora desde t en que la farmacia atiende (su horario y, si es entre semana, día hábil)."""
    _, abre, cierra, entre_semana = farmacia
    for _ in range(14):
        d = t.date()
        if entre_semana and not HABIL.get(d, d.weekday() < 5):
            t = datetime.combine(d + timedelta(days=1), abre)
            continue
        if t.time() < abre:
            t = datetime.combine(d, abre) + timedelta(minutes=azar.randrange(0, 90))
        if t.time() >= cierra or t.time() < abre:
            t = datetime.combine(d + timedelta(days=1), abre)
            continue
        return t.replace(second=0, microsecond=0)
    return None


def semana_sin_abasto(farmacia_id, m, t):
    """Desabasto por unidad, medicamento y semana (determinista: no depende del orden de las recetas)."""
    iso = t.isocalendar()
    return zlib.crc32(f'{farmacia_id}|{m}|{iso[0]}|{iso[1]}'.encode()) % 1000 < P_DESABASTO * 1000



class G:
    """Catálogos y organización compartidos: se arman una vez y los procesos de cada estado los heredan."""


# ---------------------------------------------------------------------------------------------- utilidades
def plano(s):
    s = s.upper().replace('Ñ', 'X')
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()


def vocal(s):
    return next((c for c in s[1:] if c in 'AEIOU'), 'X')


def consonante(s):
    return next((c for c in s[1:] if c.isalpha() and c not in 'AEIOU'), 'X')


PARTICULAS = {'DE', 'DEL', 'LA', 'LAS', 'LOS', 'Y', 'MC', 'MAC', 'VAN', 'VON', 'DA', 'DI'}
ALTISONANTES = set("""BACA BAKA BUEI BUEY CACA CACO CAGA CAGO CAKA CAKO COGE COGI COJA COJE COJI COJO COLA CULO FALO
FETO GETA GUEI GUEY JETA JOTO KACA KACO KAGA KAGO KAKA KAKO KOGE KOGI KOJA KOJE KOJI KOJO KOLA KULO LILO LOCA LOCO
LOKA LOKO MAME MAMO MEAR MEAS MEON MIAR MION MOCO MOKO MULA MULO NACA NACO PEDA PEDO PENE PIPI PITO POPO PUTA PUTO
QULO RATA ROBA ROBE ROBO RUIN SENO TETA VACA VAGA VAGO VAKA VUEI VUEY WUEI WUEY""".split())
DICC_CURP = '0123456789ABCDEFGHIJKLMNÑOPQRSTUVWXYZ'


def _palabra(s):
    partes = [x for x in plano(s).replace('.', ' ').split() if x not in PARTICULAS]
    return partes[0] if partes else plano(s).split()[0]


def curp_base(nombres, ap1, ap2, nac, sexo):
    """Los 16 primeros caracteres de la CURP (sin homoclave ni dígito), con las reglas de RENAPO."""
    ns = [x for x in plano(nombres).split() if x not in PARTICULAS]
    n = ns[1] if len(ns) > 1 and ns[0] in ('MARIA', 'MA', 'JOSE', 'J') else ns[0]
    a = _palabra(ap1)
    b = _palabra(ap2) if ap2 else 'X'
    inicial = a[0] + vocal(a) + b[0] + n[0]
    if inicial in ALTISONANTES:
        inicial = inicial[0] + 'X' + inicial[2:]
    return f'{inicial}{nac:%y%m%d}{sexo}XX{consonante(a)}{consonante(b)}{consonante(n)}'


def curp_completa(base, nacimiento_anio, usados, rnd):
    """Agrega la homoclave (RENAPO: un dígito si nació antes del 2000, una letra desde el 2000; única) y el dígito
    verificador. Si se agotan las de su siglo falla: otra de la otra clase violaría ck_derechohabiente_curp_siglo."""
    opciones = '0123456789' if nacimiento_anio < 2000 else 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    inicio = rnd.randrange(len(opciones))
    for k in range(len(opciones)):
        c17 = base + opciones[(inicio + k) % len(opciones)]
        if c17 not in usados:
            usados.add(c17)
            suma = sum(DICC_CURP.index(ch) * (18 - i) for i, ch in enumerate(c17))
            return c17 + str((10 - suma % 10) % 10)
    raise RuntimeError(f'Sin homoclave libre para {base}')


def digito_luhn(n10):
    total = 0
    for i, ch in enumerate(n10):
        d = int(ch) * (2 if i % 2 else 1)
        total += d // 10 + d % 10
    return str((10 - total % 10) % 10)


def telefono():
    return f'000{R.randrange(10**7):07d}'


def correo(nombres, apellido, sufijo, dominio):
    """nombre.apellido + sufijo en un dominio reservado para ejemplos (no puede ser la dirección de nadie)."""
    def limpio(x):
        x = unicodedata.normalize('NFKD', x.split()[0].lower()).encode('ascii', 'ignore').decode()
        return re.sub('[^a-z]', '', x) or 'x'
    return f'{limpio(nombres)}.{limpio(apellido)}{sufijo}@{dominio}'


def fecha_entre(a, b):
    if b <= a:
        return a
    return a + timedelta(days=R.randrange((b - a).days + 1))


def anios(f, n):
    try:
        return f.replace(year=f.year + n)
    except ValueError:
        return f.replace(year=f.year + n, day=28)


def edad(nac, en=HOY):
    return en.year - nac.year - ((en.month, en.day) < (nac.month, nac.day))


def nacimiento_con_edad(lo, hi):
    return min(max(fecha_entre(anios(HOY, -hi - 1) + timedelta(days=1), anios(HOY, -lo)), NAC_MIN), NAC_MAX)


def acotar_nacimiento(f):
    return min(max(f, NAC_MIN), NAC_MAX)


MEDIA_CITAS = {'sano': 0.8, 'agudo': 3, 'cronico': 8, 'multimorbido': 22, 'frecuentador': 24, 'embarazo': 9}   # citas al año por perfil
DISPERSION = 4                          # forma de la gamma de la binomial negativa: a menor valor, más cola
CARGA_MES = {1: 1.3, 2: 1.2, 3: 1.0, 4: 0.95, 5: 0.9, 6: 0.9, 7: 0.85, 8: 0.9, 9: 0.9, 10: 1.0, 11: 1.15, 12: 1.3}   # consulta por mes


def fecha_estacional(a, b):
    """Un día de [a, b] con más peso en invierno (las consultas respiratorias y el frío)."""
    d = fecha_entre(a, b)
    for _ in range(5):
        if R.random() < CARGA_MES[d.month] / 1.3:
            break
        d = fecha_entre(a, b)
    return d


def poisson(lam):
    limite, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= R.random()
        if p <= limite:
            return k
        k += 1


def unir(intervalos):
    """Une intervalos [ini, fin] (fechas inclusivas) que se tocan o se enciman."""
    salida = []
    for a, b in sorted(x for x in intervalos if x[0] <= x[1]):
        if salida and a <= salida[-1][1] + timedelta(days=1):
            salida[-1][1] = max(salida[-1][1], b)
        else:
            salida.append([a, b])
    return salida


def cruzar(xs, ys):
    salida = []
    for a, b in xs:
        for c, d in ys:
            if max(a, c) <= min(b, d):
                salida.append([max(a, c), min(b, d)])
    return unir(salida)


def fuera_de_ventana(f):
    """¿La fecha cae en los días posteriores al corte en que no debe vencer nada?"""
    return f is not None and HOY <= f <= HOY + timedelta(days=ESTABLE)


def elegir(lista, acumulados):
    return lista[bisect.bisect(acumulados, R.random() * acumulados[-1])]


def acumular(pesos):
    total, salida = 0, []
    for w in pesos:
        total += w
        salida.append(total)
    return salida


def quien(pl, d):
    return next(eid for ini, fin, eid in pl if ini <= d and (fin is None or d <= fin))


def nombre_para(sexo, nac):
    """Nombre de pila según la generación: más tradicionales antes de 1965, más actuales después de 2000."""
    actual = min(0.85, max(0.0, (nac.year - 1978) / 32))      # los nombres «de moda» llegan con los nacidos en los 90
    if sexo == 'H':
        trad, act, primero, segundo = G.n_h_trad, G.n_h_act, P.PRIMERO_COMPUESTO_H, P.SEGUNDO_H
        compuesto = 0.3 - 0.18 * actual
    else:
        trad, act, primero, segundo = G.n_m_trad, G.n_m_act, P.PRIMERO_COMPUESTO_M, P.SEGUNDO_M
        compuesto = 0.4 - 0.25 * actual
    if R.random() < compuesto:
        a = R.choice(primero)
        b = R.choice(segundo)
        return f'{a} {b}' if b != a else a
    lista, acum = act if R.random() < actual else trad
    return elegir(lista, acum)


def apellido():
    return elegir(P.APELLIDOS, G.ap_acum)


# ---------------------------------------------------------------------------------------------- preparación
def clave_de_id(v):
    """Clave interna de una modalidad ('10', 'PE'…) a partir de su modalidad_id (número o texto)."""
    return 'PE' if entero(v) == PENSIONADOS_ID else str(entero(v))


def preparar(n_total, cobertura=False):
    """Catálogos depurados, unidades activas, personal, farmacias y población objetivo por estado.
    Con cobertura (la carga masiva), todo servicio de toda unidad tiene su cuarto de trabajo y su personal, y entre
    todos cubren las especialidades del catálogo: ningún dato de catálogo queda sin usar (sql/33_cobertura.sql)."""
    def h(n):
        return catalogo(n)

    def apoyo(n):
        return catalogo(n)

    G.n_h_trad = (P.HOMBRES_TRADICIONALES, acumular(P.pesos_por_rango(P.HOMBRES_TRADICIONALES)))
    G.n_h_act = (P.HOMBRES_ACTUALES, acumular(P.pesos_por_rango(P.HOMBRES_ACTUALES, s=0.5)))
    G.n_m_trad = (P.MUJERES_TRADICIONALES, acumular(P.pesos_por_rango(P.MUJERES_TRADICIONALES)))
    G.n_m_act = (P.MUJERES_ACTUALES, acumular(P.pesos_por_rango(P.MUJERES_ACTUALES, s=0.5)))
    G.ap_acum = acumular(P.pesos_por_rango(P.APELLIDOS, s=1.0, desfase=6))

    # por dentro, el tipo de unidad se sigue llamando por su sigla y la modalidad por su clave
    G.tipos = {SIGLAS_UNIDAD[entero(r['tipo_unidad_medica_id']) - 1]: entero(r['nivel_atencion'])
               for r in h('tipo_unidad_medica')}
    G.unidades = {entero(r['unidad_medica_id']): dict(r, sigla=SIGLAS_UNIDAD[entero(r['tipo_unidad_medica_id']) - 1])
                  for r in h('unidad_medica')}
    G.areas = defaultdict(dict)                                 # unidad -> {area_medica: area_unidad}
    for r in h('area_unidad'):
        G.areas[entero(r['unidad_medica_id'])][entero(r['area_medica_id'])] = entero(r['area_unidad_id'])
    organos = h('organo_desconcentrado')
    umaes = {entero(r['organo_desconcentrado_id']) for r in organos if r['tipo'] == 'UMAE'}
    G.estado_ooad = {entero(r['organo_desconcentrado_id']): texto(r['estado']) for r in organos if r['tipo'] == 'OOAD'}
    ooad_de_sub = {entero(r['subdelegacion_id']): entero(r['organo_desconcentrado_id']) for r in h('subdelegacion')}
    G.especialidad = {texto(r['nombre']): entero(r['especialidad_id']) for r in h('especialidad')}
    # M5: el catálogo trae unas 1,800 presentaciones y solo se recetan las que tienen su posología en datos/reglas/medicamentos.csv
    propias = [x for x in RG.leer('medicamentos') if x['dosis_maxima_dia']]
    G.med = {entero(r['medicamento_id']): (texto(r['nombre']), texto(r['presentacion']), texto(r['via_administracion']))
             for r in h('medicamento')
             if any(re.search(x['patron'], texto(r['nombre']).lower())
                    and (not x['presentacion'] or re.search(x['presentacion'], texto(r['presentacion']).lower())) for x in propias)}
    G.area_info = {entero(r['area_medica_id']): (texto(r['nombre']), texto(r['categoria']).lower())
                   for r in h('area_medica')}
    # consultorio en toda área de especialidad (consulta externa y hospitalización) cuyo nombre es el de una especialidad
    for a, (nombre_a, cat_a) in sorted(G.area_info.items()):
        esp_a = ESPECIALIDAD_DEL_AREA.get(nombre_a, nombre_a)
        if a not in CONSULTA_AREAS and cat_a in ('consulta_externa', 'hospitalizacion') and esp_a in G.especialidad:
            CONSULTA_AREAS[a] = esp_a
    # Estudios (K3, plan §18). El generador elige con los nombres de sus reglas («pedidos», los 74 de antes) y cada pedido se
    # reparte en las claves oficiales de equivalencia_estudio.csv: estudio viejo -> lista de estudio_id nuevos (un perfil son
    # varios renglones de detalle_solicitud). Sin ese archivo, cada estudio del catálogo es su propio pedido.
    def opcional(n):
        try:
            return h(n)
        except FileNotFoundError:
            return None
    est = {entero(r['estudio_id']): r for r in h('estudio')}
    area_de = {entero(r['estudio_id']): entero(r['area_medica_id']) for r in h('estudio_area')}
    lab_, gab_ = opcional('estudio_laboratorio'), opcional('estudio_gabinete')
    if lab_ is not None and gab_ is not None:
        clase_de = {**{entero(r['estudio_id']): 'laboratorio' for r in lab_}, **{entero(r['estudio_id']): 'gabinete' for r in gab_}}
    else:                                                       # catálogo anterior: estudio.tipo
        clase_de = {i: texto(r['tipo']) for i, r in est.items()}
    G.est_nuevo = {i: {'clave': texto(r.get('clave')), 'nivel': entero(r.get('nivel_atencion_minimo')) or 1,
                       'area': area_de.get(i), 'clase': clase_de[i]} for i, r in est.items()}
    filas_eq = opcional('equivalencia_estudio')
    G.equiv, viejo = {}, {}                                     # pedido -> [estudio_id nuevos]; nombre de las reglas -> pedido
    if filas_eq is None:
        G.equiv = {i: [i] for i in est}
        viejo = {texto(r['nombre']): i for i, r in est.items()}
    else:
        c_viejo, c_nuevos = list(filas_eq[0])[0], 'estudio_ids'
        c_nombre = 'nombre_proyecto' if 'nombre_proyecto' in filas_eq[0] else 'nombre'
        for r in filas_eq:
            G.equiv[entero(r[c_viejo])] = [int(x) for x in re.findall(r'\d+', r[c_nuevos] or '')]
            if texto(r.get(c_nombre)):
                viejo[texto(r[c_nombre])] = entero(r[c_viejo])
        for i, r in est.items():                                # una clave o nombre nuevo también se puede pedir: pedido -i
            G.equiv[-i] = [i]
            viejo.setdefault(texto(r['nombre']), -i)
            if texto(r.get('clave')):
                viejo.setdefault(texto(r['clave']), -i)
    G.pedido_por = viejo
    for i, nuevos in G.equiv.items():                           # áreas que faltan: las del primer estudio con área
        for n in nuevos:
            if G.est_nuevo[n]['area'] is None:
                G.est_nuevo[n]['area'] = next((G.est_nuevo[m]['area'] for m in nuevos if G.est_nuevo[m]['area']), None)
    G.estudios = {i: (G.est_nuevo[ns[0]]['area'], G.area_info[G.est_nuevo[ns[0]]['area']][1])
                  for i, ns in G.equiv.items() if ns and G.est_nuevo[ns[0]]['area'] in G.area_info}
    # el catálogo ya trae un renglón por rango de referencia (por sexo o edad)
    parametros = {entero(r['parametro_id']): dict(r, parametro_id=entero(r['parametro_id']), edad_min=entero(r['edad_min']),
                                                   edad_max=entero(r['edad_max']))
                  for r in h('parametro')}
    G.renglones = defaultdict(list)                             # estudio -> [(detalle_estudio_id, parametro)]
    fuera = set(renglones_fuera_del_estudio(h('estudio'), h('parametro'), h('detalle_estudio')))
    for r in sorted((r for r in h('detalle_estudio') if r['detalle_estudio_id'] not in fuera),
                    key=lambda x: entero(x['detalle_estudio_id'])):
        G.renglones[entero(r['estudio_id'])].append((entero(r['detalle_estudio_id']), parametros[entero(r['parametro_id'])]))
    def nuevos_de(valor, archivo):
        """Los estudio_id nuevos de un nombre de las reglas o de una clave."""
        if valor not in G.pedido_por:
            raise SystemExit(f'✗ {archivo} nombra un estudio que no está en el catálogo: {valor}')
        return G.equiv[G.pedido_por[valor]]
    # textos de cada estudio de gabinete (datos/plantillas_gabinete.csv, por clave del estudio o, si no la trae, por nombre)
    G.plantillas = {}
    with open(os.path.join(RAIZ, 'datos', 'plantillas_gabinete.csv'), newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            for n in nuevos_de(texto(r.get('clave')) or r['estudio'], 'datos/plantillas_gabinete.csv'):
                G.plantillas[n] = r
    # estudios de un solo sexo o de ciertas edades (datos/reglas/estudios.csv): pedido -> (sexo o None, edad mín., máx.)
    # la regla es de cada estudio del catálogo; un pedido (que puede ser un perfil de varias claves) la lleva si todas
    # sus claves la tienen
    por_nuevo = {n: (x['sexo'], x['edad_min'], x['edad_max']) for x in RG.leer('estudios')
                 for n in nuevos_de(x['estudio'], 'datos/reglas/estudios.csv')}
    G.regla_nuevo = por_nuevo                                    # estudio_id nuevo -> (sexo, edad mín., máx.)
    G.estudio_regla = {p: por_nuevo[ns[0]] for p, ns in G.equiv.items()
                       if ns and all(n in por_nuevo and por_nuevo[n] == por_nuevo[ns[0]] for n in ns)}
    # método de cada estudio de laboratorio (datos/reglas/metodos.csv, por clave o por nombre del estudio)
    G.metodo = {n: x['metodo'] for x in RG.leer('metodos') for n in nuevos_de(x['estudio'], 'datos/reglas/metodos.csv')}
    sin_metodo = sorted({n for ns in G.equiv.values() for n in ns
                         if G.est_nuevo[n]['clase'] == 'laboratorio' and G.renglones.get(n) and n not in G.metodo})
    if sin_metodo:
        raise SystemExit(f'✗ estudios de laboratorio con parámetros y sin método en datos/reglas/metodos.csv: {sin_metodo}')
    # la modalidad se lleva por dentro con un consecutivo; publicar() escribe su modalidad_id
    modalidades = h('modalidad')
    G.modalidad = {clave_de_id(r['modalidad_id']): k for k, r in enumerate(modalidades, 1)}
    G.obligatorias = {G.modalidad[clave_de_id(r['modalidad_id'])] for r in modalidades if texto(r['regimen']) == 'obligatorio'}
    # sin servicio médico (continuación voluntaria, 40, y reversión de cuotas, 17: D11) y sin beneficiarios (la 40 y el
    # seguro facultativo, 32), según el catálogo; el generador trata esas modalidades aparte
    with open(os.path.join(RG.CATALOGO, 'modalidad.csv'), newline='', encoding='utf-8') as f:
        G.sin_servicio = {G.modalidad[clave_de_id(x['modalidad_id'])] for x in csv.DictReader(f) if x['servicio_medico'] == 'false'}
    # sin subsidio, y por eso sin incapacidad: pensionados, continuación voluntaria, facultativo y Seguro de Salud para la Familia (D4)
    G.sin_incapacidad = {G.modalidad[c] for c in ('PE', '40', '32', '33')}
    sin_benef = {clave_de_id(r['modalidad_id']) for r in modalidades if texto(r['permite_beneficiarios']) == 'false'}
    assert G.sin_servicio == {G.modalidad['40'], G.modalidad['17']} and sin_benef == {'32', '40'}, (G.sin_servicio, sin_benef)

    # domicilios: calle, colonia, CP y municipio del catálogo; el número se sortea por hogar
    G.dir_estado, G.dir_muni = defaultdict(list), defaultdict(list)
    vistos = set()
    rango_cp = {x['estado']: (x['cp_min'], x['cp_max']) for x in RG.leer('cp_estados')}
    for r in apoyo('direccion'):
        valores = {k: (cp(r[k]) if k == 'codigo_postal' else texto(r[k])) for k, _, _ in VALIDAR_DOMICILIO}
        if any(len(valores[k] or '') > n or (obligatorio and not valores[k]) for k, n, obligatorio in VALIDAR_DOMICILIO):
            continue
        if valores['codigo_postal'] in ('99999', '00000'):         # código postal de relleno en el catálogo
            continue
        lo, hi = rango_cp.get(valores['estado'], (0, 99))
        if not lo <= int(valores['codigo_postal'][:2]) <= hi:      # el catálogo trae códigos de otro estado
            continue
        d = tuple(valores[k] for k, _, _ in VALIDAR_DOMICILIO)
        if d in vistos:
            continue
        vistos.add(d)
        G.dir_estado[d[5]].append(d)
        G.dir_muni[(d[5], plano(d[4]))].append(d)

    # síntomas y diagnósticos con sus reglas de sexo y edad
    G.sint = []                                                 # (descripción, sistema, gravedad, sexo, lo, hi)
    G.sint_idx = defaultdict(list)                              # (sistema, gravedad) -> [i]
    for s in apoyo('sintoma'):
        desc, sis, grav = texto(s['descripcion']), texto(s['sistema_organo']), texto(s['gravedad_tipica'])
        sexo, (lo, hi) = P.regla_sintoma(desc, sis)
        G.sint_idx[(sis, grav)].append(len(G.sint))
        G.sint.append((desc, sis, grav, sexo, lo, hi))
    G.dx = []                                                   # (texto, categoría corta, clave, sexo, lo, hi)
    G.dx_cat = defaultdict(list)
    for d in apoyo('diagnostico'):
        clave, desc, cat = texto(d['clave_cie10']), texto(d['descripcion']), P.categoria_corta(texto(d['categoria']))
        if cat is None:
            raise SystemExit(f'Categoría de diagnóstico sin regla en plantilla.py: {d["categoria"]}')
        sexo, (lo, hi) = P.regla_diagnostico(clave, desc)
        G.dx_cat[cat].append(len(G.dx))
        G.dx.append((f'{clave} {desc}', cat, clave, sexo, lo, hi, desc))

    def con_prefijo(prefijos):
        return [i for i, d in enumerate(G.dx) if d[2].startswith(prefijos)]

    G.padec = []                                                # (nombre, dx de control, dx de urgencia, ...)
    G.padec_prefijos = []
    for x in RG.leer('padecimientos'):
        nombre, prefijos, sexo = x['padecimiento'], tuple(x['claves'].split(';')), x['sexo']
        emin, inicio = x['edad_min'], (x['inicio_min'], x['inicio_max'])
        probs = (x['p_menor_15'], x['p_15_39'], x['p_40_59'], x['p_60_mas'])
        G.padec_prefijos.append(prefijos)
        todos = con_prefijo(prefijos)
        if not todos:
            raise SystemExit(f'El catálogo de diagnósticos no tiene {prefijos} ({nombre})')
        control = [i for i in todos if re.search(r'(?i)control|estable|seguimiento|crónic|sin |primaria|grado|leve', G.dx[i][6])] or todos
        G.padec.append((nombre, control, todos, emin, inicio, probs, sexo))
    G.dx_nino_sano = con_prefijo(('Z00.1',))
    G.dx_prenatal = con_prefijo(('Z34', 'Z35'))
    G.dx_trauma = G.dx_cat['Traumatismos']
    nino_sano = [i for i, s in enumerate(G.sint) if 'niño sano' in s[0]]
    G.sint_nino_sano = nino_sano[0] if nino_sano else None
    G.cat_pesos = {ctx: {g: (list(p), acumular(p.values())) for g, p in grupos.items()}
                   for ctx, grupos in P.PESOS_CATEGORIA.items()}
    preparar_reglas(h, con_prefijo)
    preparar_listas(h)

    # ------------------------------------------------------------------ unidades y población por estado
    def nivel(u):
        return G.tipos[G.unidades[u]['sigla']]

    def clave_u(u):
        return G.unidades[u]['sigla']

    G.nivel = {u: nivel(u) for u in G.unidades}
    G.estado_u = {u: texto(G.unidades[u]['estado']) for u in G.unidades}
    umf_e, hosp_e, umae_e = defaultdict(list), defaultdict(list), defaultdict(list)
    for u in sorted(G.unidades):
        a, e = G.areas[u], G.estado_u[u]
        if clave_u(u) == 'UMF' and 1 in a:
            umf_e[e].append(u)
        if G.nivel[u] == 2 and all(x in a for x in (9, 12, 45)):
            hosp_e[e].append(u)
        if entero(G.unidades[u]['organo_desconcentrado_id']) in umaes and any(x in a for x in AREAS_HOSPITAL):
            umae_e[e].append(u)
    estados = sorted(e for e in umf_e if hosp_e.get(e))
    pesos = {e: len(umf_e[e]) for e in estados}               # IMSS: más UMF donde hay más derechohabientes
    exactos = {e: n_total * pesos[e] / sum(pesos.values()) for e in estados}
    objetivo = {e: int(exactos[e]) for e in estados}
    for e in sorted(estados, key=lambda x: -(exactos[x] - objetivo[x]))[:n_total - sum(objetivo.values())]:
        objetivo[e] += 1
    G.estados = [e for e in estados if objetivo[e] > 0]
    G.objetivo = objetivo
    G.umf_estado, G.hgz_estado, G.alta_estado, G.cons_mf = {}, {}, defaultdict(list), {}
    G.pob_hospital = {}
    for e in G.estados:
        if cobertura:
            # masiva: todas las UMF del estado reciben pacientes, en proporción a su capacidad (número de áreas en
            # area_unidad, de 7 a 17), con un piso del 30 % del promedio del estado. Las UMF con AMC pesan lo que pesan
            # en el catálogo; con el millón toda AMC tiene citas (sql/33), con 20,000 alguna UMF chica puede quedar vacía
            elegidas = sorted(umf_e[e])
            capacidad = [len(G.areas[u]) for u in elegidas]
            piso = PISO_UMF * sum(capacidad) / len(capacidad)
            pesos_u = [max(c, piso) for c in capacidad]
        else:
            n = min(len(umf_e[e]), max(1, round(objetivo[e] / PERSONAS_POR_UMF)))
            elegidas = R.sample(umf_e[e], n)
            pesos_u = [R.uniform(0.5, 1.5) for _ in elegidas]
        G.umf_estado[e] = (elegidas, acumular(pesos_u))
        for u, w in zip(elegidas, pesos_u):
            G.cons_mf[u] = max(2, math.ceil(objetivo[e] * w / sum(pesos_u) / PERSONAS_POR_CONSULTORIO))
        n = min(len(hosp_e[e]), max(1, round(objetivo[e] / PERSONAS_POR_HOSPITAL)))
        G.hgz_estado[e] = R.sample(hosp_e[e], n)
        for u in G.hgz_estado[e]:
            G.pob_hospital[u] = objetivo[e] / n
    candidatas = [u for e in G.estados for u in umae_e[e]]
    for u in R.sample(candidatas, min(N_ALTA, len(candidatas))):
        G.alta_estado[G.estado_u[u]].append(u)
        G.pob_hospital[u] = objetivo[G.estado_u[u]] / 2
    G.especialidades = {}                                       # hospital -> áreas de consulta de especialidad

    # Unidad de referencia fija de cada UMF para el servicio que no tiene (se calcula aquí y no se guarda en ninguna tabla):
    # AMC: la propia UMF o el hospital de su estado más cercano (mismo municipio y OOAD primero); laboratorio: la propia
    # UMF o la UMF con laboratorio más cercana y, si no hay (Colima), ese hospital; imagenología, igual: la propia UMF,
    # la UMF más cercana que la tiene o, si no hay, el hospital más cercano que la tiene.
    def cercana(u, candidatas):
        m, o, e = G.unidades[u]['municipio'], G.unidades[u]['organo_desconcentrado_id'], G.estado_u[u]
        return min((x for x in candidatas if x != u and G.estado_u[x] == e),
                   key=lambda x: (G.unidades[x]['municipio'] != m, G.unidades[x]['organo_desconcentrado_id'] != o, x), default=None)

    G.ref = {}
    refs_umf = defaultdict(list)                                # estado -> UMF de laboratorio que sirven de referencia
    for e in G.estados:
        hosp = G.hgz_estado[e] + G.alta_estado.get(e, [])
        con_lab = [x for x in umf_e[e] if 45 in G.areas[x]]
        con_img = [x for x in umf_e[e] if 46 in G.areas[x]]
        for u in G.umf_estado[e][0]:
            lab = u if 45 in G.areas[u] else cercana(u, con_lab) or cercana(u, [x for x in hosp if 45 in G.areas[x]])
            img = u if 46 in G.areas[u] else cercana(u, con_img) or cercana(u, [x for x in hosp if 46 in G.areas[x]])
            G.ref[(u, 'amc')] = u if 8 in G.areas[u] else cercana(u, [x for x in G.hgz_estado[e] if 9 in G.areas[x]])
            G.ref[(u, 'lab')] = lab
            G.ref[(u, 'img')] = img
            G.ref[(u, 'urg')] = cercana(u, [x for x in G.hgz_estado[e] if 9 in G.areas[x]])
            # C2: hospital de zona fijo por UMF (el más cercano); el desvío va al siguiente más cercano
            G.ref[(u, 'urg2')] = (cercana(u, [x for x in G.hgz_estado[e] if 9 in G.areas[x] and x != G.ref[(u, 'urg')]])
                                  or G.ref[(u, 'urg')])
            for x in (lab, img):
                if x not in G.hgz_estado[e] and x not in G.alta_estado.get(e, []) and x != u and x not in refs_umf[e]:
                    refs_umf[e].append(x)
        for x in refs_umf[e]:
            G.cons_mf.setdefault(x, 2)

    # ------------------------------------------------------------------ personal por plazas
    filas = defaultdict(list)
    curps_empleado = set()
    G.turno_de = {}                                             # empleado -> su turno
    G.identidad = {}                                            # empleado -> (sexo, nacimiento, nombre, apellidos, CURP)

    def empleado(u, area, puesto, esp, cedula, nac, cons, turno, contrato=None):
        eid = len(filas['empleado']) + 1
        sexo = R.choice('HM')
        nom, a1, a2 = nombre_para(sexo, nac), apellido(), apellido()
        ced = f'0{eid:07d}' if cedula else None
        ced_esp = f'1{eid:07d}' if cedula and esp else None
        curp = curp_completa(curp_base(nom, a1, a2, nac, sexo), nac.year, curps_empleado, R)
        contrato = contrato or R.choices(['base', 'confianza', 'eventual', 'sustituto'], [78, 10, 7, 5])[0]
        tel = telefono() if R.random() < 0.6 else None
        if turno is None:                                       # sin R: el resto de los datos no cambia
            turno = (('matutino', 'vespertino', 'nocturno')[eid % 3] if u not in G.cons_mf and puesto == 'enfermeria'
                     else ('matutino', 'vespertino')[eid % 2] if puesto == 'enfermeria' else 'matutino')
        G.turno_de[eid] = turno
        G.identidad[eid] = (sexo, nac, nom, a1, a2, curp)
        filas['empleado'].append((eid, cons, G.especialidad[esp] if esp else None, f'F{eid:07d}', curp,
                                  nom, a1, a2, puesto, contrato, turno, ced, ced_esp, tel,
                                  correo(nom, a1, eid, 'example.org')))
        return eid

    numero = defaultdict(int)                                   # unidad -> último número de consultorio
    cuartos = {}                                                # (unidad, área) -> cuarto de trabajo

    def nuevo_consultorio(u, area):
        numero[u] += 1
        cid = len(filas['consultorio']) + 1
        filas['consultorio'].append((cid, G.areas[u][area], str(numero[u])))
        return cid

    def cuarto(u, area):
        """El cuarto de trabajo del personal de un servicio sin consultorio propio (laboratorio, farmacia, oficinas…)."""
        if area not in G.areas[u]:
            return None
        if (u, area) not in cuartos:
            cuartos[(u, area)] = nuevo_consultorio(u, area)
        return cuartos[(u, area)]

    def plaza(u, area, puesto, esp=None, cedula=True, cons=None, turno=None, contrato=None):
        """Sucesión de titulares desde antes de 2000 hasta después del corte; edad de 27 a 65 mientras la ocupan.
        Todos los titulares quedan en el mismo consultorio (o cuarto de trabajo) y turno."""
        if cons is None:
            cons = cuarto(u, area)
        titulares, t = [], date(1998, 1, 1) - timedelta(days=R.randrange(3650))
        while True:
            e0 = R.randint(27, 45)
            dur = min(R.randint(6, 22), 65 - e0)
            nac = anios(t, -e0) - timedelta(days=R.randrange(1, 365))
            hasta = anios(t, dur)
            eid = empleado(u, area, puesto, esp, cedula, nac, cons, turno, contrato)
            if hasta >= FIN_ABIERTO:
                titulares.append((t, None, eid))
                return titulares
            titulares.append((t, hasta, eid))
            t = hasta + timedelta(days=1)

    def apoyo(u, area, cid, turno, j):
        """El personal que atiende con cada médico (plantilla real: médicos 18 %, enfermería 27 %): una enfermera en su
        consultorio y su turno (dos en tres de cada diez), una asistente médica y uno o dos administrativos del área (admisión y archivo) que
        comparten el cuarto de trabajo del servicio."""
        for _ in range(1 + cid % 2):                            # una o dos enfermeras por consultorio (1.5 en promedio)
            plaza(u, area, 'enfermeria', cons=cid, turno=turno, cedula=R.random() < 0.5)
        plaza(u, area, 'asistente_medica', cons=cid, turno=turno, cedula=False)
        for _ in range(1 + cid % 2):
            plaza(u, area, 'administrativo', cedula=False)

    G.consultorios = defaultdict(list)                          # (unidad, área) -> [(consultorio, plaza)]
    G.vespertino = {}                                           # consultorio de medicina familiar -> plaza vespertina
    G.plazas_medico = defaultdict(list)                         # unidad -> [plaza de médico]
    G.liberadores = defaultdict(list)                           # (unidad, área) -> [plaza]
    _ = {}
    activas = []
    for e in G.estados:
        for u in G.umf_estado[e][0] + refs_umf[e] + G.hgz_estado[e] + G.alta_estado.get(e, []):
            if u not in activas:
                activas.append(u)
    G.activas = set(activas)
    for u in activas:
        es_umf = u in G.cons_mf
        pob = G.pob_hospital.get(u, 0)
        for area, esp in CONSULTA_AREAS.items():
            if area not in G.areas[u] or (area == 1 and not es_umf) or (es_umf and area not in (1, 3, 8)):
                continue
            n = (G.cons_mf[u] if area == 1 else max(1, G.cons_mf.get(u, 4) // 4) if area == 3
                 else max(3, round(pob / 8000)) if area == 9 else max(1, round(pob / 30000)))
            for j in range(n):
                cid = nuevo_consultorio(u, area)
                # urgencias trabaja las 24 horas: sus consultorios se reparten en los tres turnos
                turno = ('matutino', 'vespertino', 'nocturno')[j % 3] if area == 9 else 'matutino'
                pl = plaza(u, area, 'medico', esp, cons=cid, turno=turno)
                G.consultorios[(u, area)].append((cid, pl))
                G.plazas_medico[u].append(pl)
                apoyo(u, area, cid, turno, j)
                if area == 1:                                   # medicina familiar: otro médico en el turno vespertino
                    G.vespertino[cid] = plaza(u, area, 'medico', esp, cons=cid, turno='vespertino')
                    G.plazas_medico[u].append(G.vespertino[cid])
                    apoyo(u, area, cid, 'vespertino', j)
        G.especialidades[u] = sorted({a for (x, a) in G.consultorios if x == u and a not in (1, 3, 8, 9)})
        extra = 1 + int(pob // 60000)
        for area, (puesto, cuantos) in LIBERA.items():
            if area in G.areas[u]:
                G.liberadores[(u, area)] = [plaza(u, area, puesto) for _ in range(cuantos * extra)]
        for area, esp in ESPECIALISTA_GABINETE.items():
            if area in G.areas[u] and esp in G.especialidad:
                plaza(u, area, 'medico', esp)
        if 46 in G.areas[u] and not es_umf:
            plaza(u, 46, 'medico', 'Imagenología Diagnóstica y Terapéutica')
        if 47 in G.areas[u]:
            plaza(u, 47, 'medico', 'Anatomía Patológica')
        # hospitalización: una enfermera por cada 8 camas censables en cada turno (las camas, unas 1 por 2,000 personas
        # atendidas, se reparten entre las áreas de internamiento de la unidad), en el cuarto de trabajo del área
        areas_hosp = [a for a in AREAS_HOSPITAL if a in G.areas[u]]
        if areas_hosp and not es_umf:
            por_turno = -(-max(8, round(pob / 2000)) // CAMAS_POR_ENFERMERA)
            for turno_h in ('matutino', 'vespertino', 'nocturno'):
                for k_h in range(por_turno):
                    plaza(u, areas_hosp[k_h % len(areas_hosp)], 'enfermeria', cedula=R.random() < 0.5, turno=turno_h)
        base = next(a for a in (1, 9, 8, *CONSULTA_AREAS, *sorted(G.areas[u])) if a in G.areas[u])
        for _ in range(2 * extra + (G.cons_mf.get(u, 0) * ENF_BASE_X // 3)):
            plaza(u, base, 'enfermeria', cedula=R.random() < 0.5)
        plaza(u, 58 if 58 in G.areas[u] else base, 'asistente_medica', cedula=False)
        plaza(u, 55 if 55 in G.areas[u] else base, 'farmaceutico', cedula=False)
        for k_nc in range(int(len(G.plazas_medico[u]) * NO_CLINICO_X)):       # personal no clínico por unidad, en proporción a sus médicos
            plaza(u, 56 if 56 in G.areas[u] else base, ('administrativo', 'asistente_medica', 'trabajo_social')[k_nc % 3], cedula=False)
        if not es_umf:
            plaza(u, 5 if 5 in G.areas[u] else base, 'trabajo_social', cedula=False)
            plaza(u, 56 if 56 in G.areas[u] else base, 'administrativo', cedula=False)

    # X20: personal en el límite. Un médico residente de urgencias y un laboratorista, los dos en turno nocturno, que además
    # son derechohabientes (la población toma su identidad: misma CURP, nombre, sexo y nacimiento)
    G.x20 = []
    for e in sorted(G.estados, key=lambda e_: -G.objetivo[e_]):      # el estado más poblado que tenga hospital de zona
        hosp = [x for x in G.hgz_estado[e] if 9 in G.areas[x] and 47 in G.areas[x]]
        if hosp:
            u = hosp[0]
            residente = plaza(u, 9, 'medico', CONSULTA_AREAS[9], cons=nuevo_consultorio(u, 9), turno='nocturno', contrato='residente')
            laboratorista = plaza(u, 47, 'laboratorista', turno='nocturno')
            G.x20 = [(e, plan[-1][2]) for plan in (residente, laboratorista)]
            break

    validar_personal(filas)

    # ------------------------------------------------------------------ cuadro básico de cada unidad
    G.farmacia_de, G.surtido = {}, {}
    no_iv = sorted(m for m in G.med if G.med[m][2] != 'intravenosa')
    for u in sorted(x for x in G.unidades if 55 in G.areas[x] and (x in G.activas or G.nivel[x] >= 2)):
        fid = len(G.farmacia_de) + 1                            # solo en memoria: qué medicamentos hay en cada unidad
        G.farmacia_de[u] = fid
        base = sorted(G.med) if G.nivel[u] >= 2 else no_iv
        G.surtido[fid] = set(m for m in base if R.random() > (0.04 if G.nivel[u] >= 2 else 0.08))

    # ------------------------------------------------------------------ registros patronales por estado
    # La modalidad de un registro está en las posiciones 9 y 10 de su número: 10 empresas, 32 instituciones educativas
    # (sus estudiantes), 33 el IMSS (pensionados, Seguro de Salud para la Familia, continuación voluntaria), 38 gobierno.
    # reg_vigente[modalidad del registro][estado] -> registros vigentes; reg_todos, cualquiera (empleos ya terminados)
    G.reg_vigente, G.reg_todos = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
    G.fraccion, G.reg_clave, G.estado_reg = {}, {}, {}          # registro -> fracción, modalidad de su número, estado
    for r in h('registro_patronal'):
        e = G.estado_ooad[ooad_de_sub[entero(r['subdelegacion_id'])]]
        rid, mod_reg = entero(r['registro_patronal_id']), texto(r['numero_registro'])[8:10]
        G.fraccion[rid] = texto(r['fraccion']).zfill(3)
        G.reg_clave[rid] = mod_reg
        G.estado_reg[rid] = e
        G.reg_todos[mod_reg][e].append(rid)
        if texto(r['estatus']) == 'vigente':
            G.reg_vigente[mod_reg][e].append(rid)
    G.mod_registro = {(G.modalidad[clave_de_id(x['modalidad'])], x['registro']) for x in RG.leer('modalidad_registro')}
    # las demás modalidades con registros (campo, cañeros, reversión de cuotas, incorporación voluntaria de patrones,
    # gobiernos, ejidatarios e independientes): pocos titulares, en un registro de su modalidad
    G.otras_mod = sorted(c for c in G.modalidad if c not in ('10', '32', '33', '38', '40', 'PE')
                         and (G.modalidad[c], c) in G.mod_registro and G.reg_vigente[c])
    G.reg_de_estado = defaultdict(set)                          # estado -> sus registros (masiva: todos con afiliación)
    for c, por_estado in G.reg_todos.items():
        for e, lista in por_estado.items():
            G.reg_de_estado[e].update(lista)
    G.cobertura = cobertura

    # ------------------------------------------------------------------ cobertura: todo servicio con personal
    if cobertura:
        usadas = {f[2] for f in filas['empleado'] if f[2]}
        pendientes = [n for n, i in sorted(G.especialidad.items(), key=lambda x: x[1]) if i not in usadas]
        por_categoria = {'laboratorio': ('laboratorista', 'quimico'), 'gabinete': ('tecnico_radiologo',),
                         'farmacia': ('farmaceutico',), 'administrativa': ('administrativo', 'asistente_medica')}
        for u in sorted(G.unidades):
            for area in sorted(G.areas[u]):
                if (u, area) in cuartos or G.consultorios.get((u, area)):
                    continue
                nombre, categoria = G.area_info.get(area, ('', ''))
                if categoria in por_categoria:
                    opciones = por_categoria[categoria]
                    puesto_ = opciones[(u + area) % len(opciones)]
                    plaza(u, area, puesto_, cedula=puesto_ in ('laboratorista', 'quimico', 'tecnico_radiologo'))
                    continue
                if nombre in G.especialidad:
                    esp = nombre
                elif pendientes:
                    esp = pendientes.pop(0)
                else:
                    esp = None
                if esp in pendientes:
                    pendientes.remove(esp)
                plaza(u, area, 'medico', esp)
        validar_personal(filas)
    return filas


def validar_personal(filas):
    """Lo que exige la base del personal: matrícula y CURP únicas, y cédula para cada médico."""
    for columna in (3, 4):
        assert len({f[columna] for f in filas['empleado']}) == len(filas['empleado'])
    assert all(f[11] for f in filas['empleado'] if f[8] == 'medico')


def preparar_reglas(h, con_prefijo):
    """Lo de datos/reglas traducido a los IDs del catálogo."""
    nombres = {m: x[0].lower() for m, x in G.med.items()}
    # principios activos de cada medicamento y su familia: en una receta no se repiten
    G.activos = {m: set(n.split(' / ')) for m, n in nombres.items()}
    G.med_edad, G.med_frecuencia, G.med_dx, G.med_excluye = {}, {}, {}, {}
    G.med_dosis, G.med_dosis_nino, G.med_dias, G.med_urgencias = {}, {}, {}, set()
    G.med_riesgo = {}
    for x in RG.leer('medicamentos'):
        for m, n in nombres.items():
            if not re.search(x['patron'], n) or (x['presentacion'] and not re.search(x['presentacion'], G.med[m][1].lower())):
                continue
            if x['familia']:
                G.activos[m].add(x['familia'])
            if x['edad_min']:
                G.med_edad[m] = max(G.med_edad.get(m, 0), x['edad_min'])
            if x['frecuencias']:
                G.med_frecuencia[m] = x['frecuencias'].split(';')
            if x['requiere_dx']:
                G.med_dx[m] = x['requiere_dx']
            if x['excluye_dx']:
                G.med_excluye.setdefault(m, []).append(x['excluye_dx'])
            if x['riesgo_embarazo']:
                G.med_riesgo[m] = x['riesgo_embarazo']
            if x['dosis']:
                G.med_dosis[m] = x['dosis'].split(';')
            if x['dosis_nino']:
                G.med_dosis_nino[m] = x['dosis_nino'].split(';')
            if x['dias']:
                G.med_dias[m] = [int(d) for d in x['dias'].split(';')]
            if x['uso'] == 'urgencias':
                G.med_urgencias.add(m)

    obesidad = {x['grado']: ((x['imc_min'], x['imc_max']), x['peso']) for x in RG.leer('obesidad')}
    G.dx_obesidad = []                                          # (diagnóstico, rango de IMC, peso en el sorteo)
    for i in con_prefijo(('E66',)):
        grado = re.search(r'grado (I+)\b', G.dx[i][6])
        G.dx_obesidad.append((i, *obesidad[grado and grado.group(1)]))
    G.crecimiento = defaultdict(list)                           # sexo -> [(edad, talla en cm)]
    for x in RG.leer('crecimiento'):
        G.crecimiento[x['sexo']].append((x['edad'], x['talla_cm']))

    gravedad = {x['regla']: re.compile(x['patron']) for x in RG.leer('gravedad')}
    G.re_ambulatorio, G.re_sin_incapacidad = gravedad['ambulatorio'], gravedad['sin_incapacidad']
    G.dx_mortales = [i for i, d in enumerate(G.dx) if gravedad['causa_muerte'].match(d[2])]
    # diagnósticos que no conviven en una persona (o que, si la pareja es la misma clave, ocurren una sola vez)
    G.excluyentes = [(x['clave_a'], x['clave_b']) for x in RG.leer('excluyentes')]
    G.dx_con_exclusion = set(con_prefijo(tuple({c for par in G.excluyentes for c in par})))
    G.padec_de_dx = {i: k for k, prefijos in enumerate(G.padec_prefijos) for i in con_prefijo(prefijos)}

    G.edad_dx = {d[0]: (d[4], d[5]) for d in G.dx}
    G.signos = RG.leer('signos_vitales')
    # triage: valor determinante de cada color (un signo puede tener un rango bajo y uno alto) y color según gravedad
    clave = {'saturacion': 'sat', 'frecuencia_cardiaca': 'fc', 'presion_sistolica': 'pas', 'temperatura': 'temp',
             'glucosa': 'glu'}
    G.triage = {c: defaultdict(list) for c in COLORES}
    for x in RG.leer('triage_colores'):
        if x['signo'] == 'glasgow':
            G.triage[x['color']]['glasgow'] = (x['minimo'], x['maximo'])
        else:
            G.triage[x['color']][clave[x['signo']]].append((x['minimo'], x['maximo']))
    G.color_por_gravedad = {x['gravedad']: [x[c] for c in COLORES] for x in RG.leer('triage_gravedad')}
    # IMC para la edad de la OMS (5 a 19 años): sexo -> {edad: fila}
    G.imc_menores = defaultdict(dict)
    for x in RG.leer('imc_menores'):
        G.imc_menores[x['sexo']][x['edad']] = x
    G.resultado_regla = {x['parametro']: (x['regla'], x['patron'], x['marcador']) for x in RG.leer('resultados')}
    G.textos = RG.leer('textos')
    # puestos: los propios de una modalidad (None = sin puesto) o, en un empleo, generales y de la actividad del patrón
    # (inicio de la fracción de su registro)
    G.puestos_mod, G.puestos_act, G.puestos_gen = defaultdict(list), [], []
    for x in RG.leer('puestos'):
        if x['modalidad']:
            G.puestos_mod[G.modalidad[clave_de_id(x['modalidad'])]].append(x['puesto'])
        elif x['actividad']:
            G.puestos_act.append((x['actividad'], x['puesto']))
        else:
            G.puestos_gen.append(x['puesto'])
    area_id = {texto(r['nombre']): entero(r['area_medica_id']) for r in h('area_medica')}
    G.area_regla = {area_id[x['area']]: (x['edad_min'], x['edad_max'], x['sexo']) for x in RG.leer('areas')}
    G.intervalo_hermanos = RG.parametro('intervalo_hermanos_dias') + 30

    # tratamiento de base de cada padecimiento crónico, coadyuvantes y nivel de cada medicamento (datos/reglas)
    def candidatos(token):
        nombre_re, _, pres_re = token.partition('@')
        r = [m for m, x in G.med.items() if re.search(nombre_re, x[0].lower()) and (not pres_re or re.search(pres_re, x[1].lower()))
             and x[2] != 'intravenosa' and m not in G.med_urgencias]
        if not r:
            raise SystemExit(f'datos/reglas: ningún medicamento de los 187 coincide con «{token}»')
        return r
    por_nombre = {x[0]: i for i, x in enumerate(G.padec)}
    G.trat_base = defaultdict(list)                             # padecimiento -> [(esquema: lista de listas de candidatos, peso)]
    for x in RG.leer('tratamiento_base'):
        k = por_nombre[x['padecimiento']]
        esquema = [candidatos(t) for t in x['esquema'].split(';')] if x['esquema'] else []
        for a in range(len(esquema)):
            for b in range(a + 1, len(esquema)):
                if any(G.activos[i] & G.activos[j] for i in esquema[a] for j in esquema[b]):
                    raise SystemExit(f'tratamiento_base: «{x["esquema"]}» junta dos de la misma familia o principio activo')
        G.trat_base[k].append((esquema, x['peso']))
    G.coadyuvantes = [dict(x, medicamentos=candidatos(x['medicamento']), prob=x['prob']) for x in RG.leer('medicamentos_coadyuvantes')]
    nivel = {(x['nombre'].lower(), x['presentacion'].lower()): x['nivel'] for x in RG.leer('medicamentos_nivel')}
    G.med_nivel = {m: nivel[(x[0].lower(), x[1].lower())] for m, x in G.med.items()}
    G.frecuentes = []                                           # diagnósticos más comunes: (índices de G.dx, regla)
    for x in RG.leer('diagnosticos_frecuentes'):
        idx = con_prefijo(tuple(x['claves'].split(';')))
        if not idx:
            raise SystemExit(f'diagnosticos_frecuentes: el catálogo no tiene {x["claves"]}')
        G.frecuentes.append((idx, x, {int(m) for m in x['meses'].split(';')} if x['meses'] else set()))


def preparar_listas(h):
    """Medicamentos, estudios y especialidad por diagnóstico (datos/reglas), de nombres a los IDs del catálogo."""
    med_id = {(G.med[m][0], G.med[m][1]): m for m in G.med}
    est_id = G.pedido_por
    area_id = {texto(r['nombre']): entero(r['area_medica_id']) for r in h('area_medica')}

    def buscar_en(ids, llave, archivo):
        if llave not in ids:
            raise SystemExit(f'datos/reglas/{archivo}.csv nombra algo que no está en el catálogo: {llave}')
        return ids[llave]

    def tabla(nombre, buscar, columna):
        clave, cat = defaultdict(list), defaultdict(list)
        for x in RG.leer(nombre):
            destino = clave[x['clave']] if x['clave'] else cat[x['categoria']]
            if x[columna]:
                destino.append(buscar(x))
        return dict(clave), dict(cat)

    def med(x):
        return buscar_en(med_id, (texto(x['medicamento']), texto(x['presentacion'])), 'medicamentos_diagnostico o urgencias')

    G.med_clave, G.med_cat = tabla('medicamentos_diagnostico', med, 'medicamento')
    G.est_clave, G.est_cat = tabla('estudios_diagnostico', lambda x: buscar_en(est_id, texto(x['estudio']), 'estudios_diagnostico'), 'estudio')
    G.est_clave_piso, _ = tabla('estudios_diagnostico_piso', lambda x: buscar_en(est_id, texto(x['estudio']), 'estudios_diagnostico_piso'), 'estudio')
    G.med_urg, G.med_iny = [], defaultdict(list)
    for x in RG.leer('medicamentos_urgencias'):
        m = med(x)
        if x['categoria']:
            G.med_iny[x['categoria']].append(m)
        elif G.med[m][2] != 'intravenosa':
            G.med_urg.append(m)
    G.area_esp, G.area_hos = defaultdict(list), defaultdict(list)
    for x in RG.leer('especialidad_diagnostico'):
        (G.area_esp if x['ambito'] == 'consulta' else G.area_hos)[x['categoria']].append(buscar_en(area_id, x['area'], 'especialidad_diagnostico'))


def excluido(claves, nueva):
    """¿La clave CIE-10 `nueva` choca con alguna de las que la persona ya tiene?"""
    return any(nueva.startswith(a) and any(c.startswith(b) for c in claves)
               for x, y in G.excluyentes for a, b in ((x, y), (y, x)))


def signos_de(e):
    """Rangos normales para la edad (None en adultos)."""
    return next((s for s in G.signos if s['edad_min'] <= e <= s['edad_max']), None)


def rango_referencia(par):
    """(mínimo, máximo) de referencia de un parámetro, o None. Es el único lugar que lee los rangos del catálogo."""
    if par['valor_ref_min'] is None or par['valor_ref_max'] is None:
        return None
    return float(par['valor_ref_min']), float(par['valor_ref_max'])


def en_estado(d, e):
    return d.get(e) or [x for v in d.values() for x in v]


# ---------------------------------------------------------------------------------------------- un estado
# ---- Población: hogares, edades y modalidades (plan de aleatorización §4.1 y §4.3; Desarrollo/nuevos-alcances/margenes.csv)
# Hijos vigentes (0 a 10) y ascendientes (ninguno, solo MADR, solo PADR, ambos) según la edad del titular (D13)
HIJOS_POR_EDAD = {'menor de 25': {0: 68, 1: 23, 2: 7.5, 3: 1.5},
                  '25 a 54': {0: 12.5, 1: 25, 2: 30.5, 3: 16, 4: 7.5, 5: 4, 6: 2, 7: 1, 8: 0.5, 9: 0.4, 10: 0.4},
                  '55 a 64': {0: 58, 1: 26.5, 2: 10.5, 3: 3.7, 4: 1, 5: 0.3},
                  '65 y más': {0: 92.7, 1: 6.3, 2: 1}}
ASC_POR_EDAD = {'menor de 25': (86, 6, 3, 5), '25 a 54': (84, 7.5, 3.5, 5), '55 a 64': (91, 5, 2, 2), '65 y más': (98, 1.5, 0.5, 0)}
P_PAREJA = {True: 66, False: 97}         # % con pareja vigente, según tenga o no hijos vigentes (23 % con hijos y sin pareja)
TIPO_PAREJA = (('CONY', 'CONC', 'UCIV'), (45, 20, 0.9))
P_MISMO_SEXO = 2                             # % de las parejas
P_EXPAREJA = 5                               # % de los hogares con pareja que antes tuvieron otra (B2)
P_EXHIJOS = 80                               # % de los titulares de 45 o más con hijos que ya no son beneficiarios
P_HEST_CON_32 = 58                           # % de los HEST con Seguro Facultativo propio (70 % de los estudiantes son de familias)
BANDAS_EDAD = {'OR': ((18, 24, 14), (25, 34, 30), (35, 44, 25), (45, 54, 17), (55, 64, 14)),
               'PE': ((55, 59, 4), (60, 64, 20), (65, 69, 27), (70, 74, 22), (75, 79, 14), (80, 84, 8), (85, 89, 4.5), (90, 94, 0.5)),
               'ES': ((16, 19, 30), (20, 24, 50), (25, 30, 20)),
               'FA': ((25, 70, 1),), 'VO': ((25, 64, 1),), 'OM': ((22, 64, 1),)}
PESOS_CALIDAD = {'OR': 53.3, 'ES': 7.8, 'PE': 15.8, 'FA': 0.69, 'VO': 1.3}      # titulares; el resto, P_OTRAS_MOD (campo, cañeros…)
ESTUDIA = (0.90, 0.85, 0.70, 0.55, 0.48, 0.42, 0.35, 0.25, 0.15, 0.08)          # de los de 16 a 25 años, quién estudia
P_HINC = 0.01                                # de los hijos de 16 o más, los incapacitados de por vida
A_GOMPERTZ, B_GOMPERTZ = 4.0e-5, 0.095
MICROORGANISMOS = ('Escherichia coli', 'Staphylococcus aureus', 'Klebsiella pneumoniae', 'Pseudomonas aeruginosa', 'Proteus mirabilis',
                  'Enterococcus faecalis', 'Streptococcus pneumoniae', 'Staphylococcus epidermidis')


def supervivencia(x):
    return math.exp(-(A_GOMPERTZ / B_GOMPERTZ) * (math.exp(B_GOMPERTZ * x) - 1))


def _normal(media, sd, lo, hi):
    return {x: math.exp(-0.5 * ((x - media) / sd) ** 2) for x in range(lo, hi + 1)}


EDAD_AL_NACER = {'M': _normal(26.5, 5.8, 17, 45), 'H': _normal(29.5, 6.5, 17, 60)}
_CACHE_HIJOS = {}


def grupo_titular(e):
    return 'menor de 25' if e < 25 else '25 a 54' if e < 55 else '55 a 64' if e < 65 else '65 y más'


def min_edad_para_hijos(k):
    """Edad mínima de un titular para tener k hijos vigentes (el primero a los 18, uno cada ~10 meses)."""
    return 0 if k == 0 else 17 + k


def pesos_hijo(e, sexo):
    """(edades, tipos, pesos) del hijo vigente de un titular de e años: HIJO (menos de 16), HEST (16 a 25, si estudia) o
    HINC (incapacitado, a cualquier edad desde los 16)."""
    if (e, sexo) not in _CACHE_HIJOS:
        edades, tipos, pesos = [], [], []
        for c in range(0, e - 16):
            f = EDAD_AL_NACER[sexo].get(e - c, 0) * (8.0 if c >= 15 else 2.5 if c >= 12 else 1)     # los hijos de 12 o más pesan más: baja la parte de 0 a 14 años
            if not f:
                continue
            if e >= 65:
                if c >= 16:                                     # a esa edad, casi solo un hijo incapacitado de por vida
                    edades.append(c), tipos.append('HINC'), pesos.append(f)
            elif c < 16:
                edades.append(c), tipos.append('HIJO'), pesos.append(f * (1 - P_HINC))
            else:
                if c <= 25:
                    edades.append(c), tipos.append('HEST'), pesos.append(f * (1 - P_HINC) * ESTUDIA[c - 16])
                edades.append(c), tipos.append('HINC'), pesos.append(f * P_HINC)
        _CACHE_HIJOS[(e, sexo)] = (edades, tipos, pesos)
    return _CACHE_HIJOS[(e, sexo)]


def generar_estado(k):
    """Toda la historia de la población de un estado, con IDs locales (1, 2, …). Escribe sus CSV parciales."""
    global R, R2
    estado = G.estados[k]
    R = random.Random(f'{SEMILLA}:{estado}')
    R2 = random.Random(f'{SEMILLA}:{estado}:v15')
    objetivo = G.objetivo[estado]
    filas = defaultdict(list)
    areas = G.areas
    umfs, umf_acum = G.umf_estado[estado]
    hospitales, altas = G.hgz_estado[estado], G.alta_estado.get(estado, [])
    otros_estados = [x for x in G.estados if x != estado]
    cache_dx, cache_sint, cache_med, cache_est = {}, {}, {}, {}

    # ------------------------------------------------------------------ reglas clínicas
    def apto_dx(i, sexo, e):
        return (G.dx[i][3] is None or G.dx[i][3] == sexo) and G.dx[i][4] <= e <= G.dx[i][5]

    def dx_de(cat, sexo, e):
        clave = (cat, sexo, min(e, 100))
        r = cache_dx.get(clave)
        if r is None:
            r = cache_dx[clave] = [i for i in G.dx_cat[cat]
                                   if (G.dx[i][3] is None or G.dx[i][3] == sexo) and G.dx[i][4] <= e <= G.dx[i][5]]
        return r

    def sintomas_de(sistemas, gravedades, sexo, e):
        clave = (sistemas, gravedades, sexo, min(e, 100))
        r = cache_sint.get(clave)
        if r is None:
            r = cache_sint[clave] = [i for s in sistemas for g in gravedades for i in G.sint_idx[(s, g)]
                                     if (G.sint[i][3] is None or G.sint[i][3] == sexo) and G.sint[i][4] <= e <= G.sint[i][5]]
        return r

    def compatible(info, i):
        return i not in G.dx_con_exclusion or not excluido(info['claves'], G.dx[i][2])

    def registrar_dx(info, i, d):
        """Anota el diagnóstico en la historia: si es de un padecimiento crónico, queda en su expediente."""
        info['claves'].add(G.dx[i][2])
        k = G.padec_de_dx.get(i)
        if k is not None and all(x[0] != k for x in info['cronicos']):
            info['cronicos'].append((k, d))

    def clinica(info, d, contexto):
        """Diagnóstico, motivo y síntomas de una atención, acordes a sexo, edad y padecimientos del paciente."""
        e, s = edad(info['nac'], d), info['sexo']
        dx, plan = None, None
        if contexto == 'consulta':
            activos = [x for x in info['cronicos'] if x[1] <= d]
            k_ = R.choice(activos)[0] if activos else None
            ops = activos and [i for i in G.padec[k_][1] if apto_dx(i, s, e) and compatible(info, i)]
            if ops and R.random() < 0.45:                       # el crónico repite su diagnóstico en cada control
                fijo = info.setdefault('dx_control', {}).get(k_)
                dx, plan = (fijo if fijo in ops else R.choice(ops)), 'cronico'
                info['dx_control'][k_] = dx
            elif e < 6 and G.dx_nino_sano and R.random() < 0.35:
                dx, plan = G.dx_nino_sano[0], 'nino'
            elif s == 'M' and 18 <= e <= 40 and G.dx_prenatal and R.random() < 0.06:
                dx, plan = R.choice(G.dx_prenatal), 'prenatal'
            elif R.random() < P_COMUN:                          # cola larga: unos pocos diagnósticos se llevan buena parte
                pesos = [(0 if (x['edad_min'] is not None and e < x['edad_min']) or (x['edad_max'] is not None and e > x['edad_max'])
                          or (x['sexo'] and x['sexo'] != s) else x['peso'] * (x['factor_meses'] if d.month in meses else 1), idx)
                         for idx, x, meses in G.frecuentes]
                if sum(w for w, _ in pesos):
                    cand = [i for i in R.choices([i for _, i in pesos], [w for w, _ in pesos])[0] if apto_dx(i, s, e) and compatible(info, i)]
                    if cand:
                        dx = R.choice(cand)
        elif info['cronicos'] and R.random() < 0.25:
            activos = [x for x in info['cronicos'] if x[1] <= d]
            ops = activos and [i for i in G.padec[R.choice(activos)[0]][2] if apto_dx(i, s, e) and compatible(info, i)]
            if ops:
                dx = R.choice(ops)                              # descompensación de su padecimiento
        if dx is None:
            cats, acum = G.cat_pesos[contexto]['nino' if e < 15 else 'adulto' if e < 60 else 'mayor']
            for _ in range(8):
                ops = [i for i in dx_de(elegir(cats, acum), s, e) if compatible(info, i)]
                if ops:
                    dx = R.choice(ops)
                    break
            else:
                dx = R.choice(dx_de('Síntomas y signos', s, e) or G.dx_cat['Síntomas y signos'])
        registrar_dx(info, dx, d)
        return con_sintomas(dx, info, d, contexto, plan)

    def con_sintomas(dx, info, d, contexto, plan=None):
        e, s = edad(info['nac'], d), info['sexo']
        texto_dx, cat = G.dx[dx][0], G.dx[dx][1]
        gravedades = ('Leve', 'Moderada') if contexto == 'consulta' else ('Moderada', 'Grave')
        sistemas = tuple(P.SISTEMAS_POR_CATEGORIA[cat])
        ops = (sintomas_de(sistemas, gravedades, s, e) or sintomas_de(sistemas, ('Leve', 'Moderada', 'Grave'), s, e)
               or sintomas_de(('General y Constitucional',), gravedades, s, e))
        elegidos = R.sample(ops, min(len(ops), 3))
        sint = [G.sint[i][0] for i in elegidos]
        grav = G.sint[elegidos[0]][2] if elegidos else 'Leve'
        if plan == 'nino' and G.sint_nino_sano is not None:
            motivo, grav = G.sint[G.sint_nino_sano][0], 'Leve'
        elif plan in ('cronico', 'prenatal') or cat == 'Factores que influyen':
            motivo, grav = f'Control: {G.dx[dx][6]}', 'Leve'
        else:
            motivo = sint[0] if sint else G.dx[dx][6]
        return dict(dx=texto_dx, cat=cat, motivo=motivo, sint=sint, plan=plan, grav=grav)

    def texto_sintomas(c):
        if c['plan'] in ('cronico', 'prenatal', 'nino') or c['cat'] == 'Factores que influyen':
            return R.choice(P.CONTROL_FRASES)
        s = [P.DURACION_EN_SINTOMA.sub('', x) for x in (c['sint'] or [c['motivo']])]
        a, b, c3 = (s + s + s)[:3]
        fijo = re.search(r'recurrente|Asintomático', ' '.join(s))
        frases = [f for f in P.SINTOMAS_FRASES if not (fijo and '{d}' in f) and (len(s) >= 2 or '{b}' not in f)
                  and (len(s) >= 3 or '{c}' not in f)]
        f = R.choice(frases or ['{A}.'])
        minus = (lambda x: x[0].lower() + x[1:] if x[:2] != x[:2].upper() else x)
        return f.format(a=minus(a), b=minus(b), c=minus(c3), A=a, d=R.choice(P.DURACIONES))

    def procede(frase, p, e, dx):
        """¿La indicación corresponde a la edad, al diagnóstico o a lo que padece la persona? (datos/reglas/textos.csv)"""
        for x in G.textos:
            if not re.search(x['texto'], frase):
                continue
            if x['edad_max'] is not None and e > x['edad_max']:
                return False
            if x['requiere_dx'] and not (re.match(x['requiere_dx'], dx) or any(      # lo que la persona padece es lo
                    re.match(x['requiere_dx'], c2['dx']) for c2 in citas_de[p]       # que consta en sus notas
                    if c2['estado'] in ('atendida', 'en_atencion'))):
                return False
        return True

    def recomendaciones(c, e):
        cat, plan = c['cat'], c['plan']
        grupo = ('prenatal' if plan == 'prenatal' or cat == 'Embarazo' else 'nino' if e < 10
                 else 'cronico' if plan == 'cronico' or cat in ('Enfermedades endocrinas', 'Enfermedades del sistema circulatorio')
                 else 'trauma' if cat in ('Traumatismos', 'Enfermedades del sistema osteomuscular')
                 else 'mental' if cat == 'Trastornos mentales' else 'general')
        ops = [x for x in P.RECOMENDACIONES[grupo] + P.RECOMENDACIONES['general'][:4] if procede(x, c['p'], e, c['dx'])]
        lleva = c['id'] in con_receta
        if not lleva:                                           # sin receta, la nota no indica medicamentos
            ops = [x for x in ops if not MEDICAMENTO.search(x)] or ['Acudir a urgencias si hay datos de alarma']
        frases = R.sample(ops, min(len(ops), R.choice([1, 2, 2, 3])))
        if lleva and R.random() < 0.35 and not any(MEDICAMENTO.search(x) for x in frases):
            frases.append('Tomar los medicamentos en horario')
        return '. '.join(frases) + '.'

    def pronostico(grav):
        ops, pesos = P.PRONOSTICOS[grav]
        return R.choices(ops, pesos)[0]

    # ------------------------------------------------------------------ hogares y personas
    personas = {}
    afil = defaultdict(list)                                    # asegurado -> [fila de afiliación]
    calidad = {}                                                # asegurado -> tipo (OR, ES, PE, FA, VO): sale de la modalidad
    pend = set(G.reg_de_estado[estado]) if G.cobertura else set()   # masiva: registros del estado aún sin afiliación
    # las demás modalidades (campo, cañeros, ejidos, gobiernos…) dependen de un centro de trabajo: solo se usan donde el
    # estado tiene registros vigentes de esa modalidad; nadie cotiza en un ingenio o un ejido de otro estado
    otras_aqui = [c for c in G.otras_mod if G.reg_vigente[c].get(estado)]
    con_40 = False                                              # ya hay en el estado una continuación voluntaria vigente
    registros = []
    reg_de = defaultdict(list)                                  # beneficiario -> [fila]
    titulares = set()
    modalidad = G.modalidad

    siguiente = [0]
    blindar = [False]                                           # los hogares de las celdas forzadas no pierden a nadie por defunción

    def persona(sexo, nac, ap1, ap2, hogar, rol):
        if len(personas) >= objetivo:
            return None
        siguiente[0] += 1
        pid = siguiente[0]
        nac = acotar_nacimiento(nac)
        personas[pid] = dict(id=pid, sexo=sexo, nac=nac, nom=nombre_para(sexo, nac), ap1=ap1, ap2=ap2, hogar=hogar,
                             rol=rol, muerte=None, cronicos=[], claves=set(), fijo=bool(blindar[0]))
        return pid

    def afiliar(p, registro, mod, inicio, fin=None, baja=None):
        """Afiliación con la modalidad que admite su registro (regla_modalidad_registro) y el puesto que le corresponde:
        el propio de la modalidad o, en un empleo, uno de la actividad del patrón o uno general."""
        assert (mod, G.reg_clave[registro]) in G.mod_registro, (mod, registro)
        propios = G.puestos_mod.get(mod)
        if propios:
            puesto = R.choice(propios)
        else:
            propios_act = [x for pre, x in G.puestos_act if G.fraccion[registro].startswith(pre)]
            puesto = R.choice(propios_act if propios_act and R.random() < 0.65 else G.puestos_gen)
        afil[p].append([0, p, registro, mod, puesto, inicio, fin, baja])
        pend.discard(registro)

    def tomar(lista):
        """Un registro de la lista; en la masiva, primero uno del estado que aún no tiene ninguna afiliación."""
        faltan = [x for x in lista if x in pend] if pend else None
        return R.choice(faltan or lista)

    def calidad_forzada():
        """Masiva: mientras quede un registro del estado sin afiliación, el siguiente titular es de su modalidad (los
        de empleo, 10, y los del IMSS, 33, se cubren con los empleos, pensionados y SSFAM; el 40, con la continuación
        voluntaria de un titular cuyo último empleo terminó). Devuelve (calidad, registro) o None."""
        for r in sorted(pend):
            c = G.reg_clave[r]
            if c == '32':
                return 'ES', r
            if c == '38':
                return 'VO', r
            if c == '40':
                return 'OR', r                                  # con su último empleo ya terminado: continuación
            if c in G.otras_mod:
                return 'OM', r
        return None

    def del_registro(clave, vigentes=True):
        """Registros patronales de una modalidad (posiciones 9 y 10 del número) en el estado, o en todo el país si el
        estado no tiene."""
        return en_estado((G.reg_vigente if vigentes else G.reg_todos)[clave], estado)

    def semanas_cotizadas(p, baja):
        """Semanas con alguna afiliación propia de régimen obligatorio (sin la de pensionado) en los cinco años antes
        de la baja (LSS art. 218, continuación voluntaria); los días con dos empleos cuentan una vez."""
        desde = anios(baja, -RG.parametro('continuacion_anios'))
        tramos = sorted([max(a[5], desde), min(a[7] or baja, baja)] for a in afil[p]
                        if a[3] in G.obligatorias and a[3] != modalidad['PE'])
        dias, hasta = 0, desde
        for a, b in tramos:
            a = max(a, hasta)
            if b > a:
                dias += (b - a).days
                hasta = b
        return dias // 7

    def trabajar(p, desde, hasta=None):
        """Historial de empleos (modalidad 10, en registros de empresas) de desde a hasta (o al corte): cambios, huecos y
        a veces sin empleo al final."""
        t, abiertos = desde, set()
        diez = modalidad['10']
        while t < (hasta or HOY):
            fin = t + timedelta(days=int(R.expovariate(1 / 2600)) + 180)
            if hasta and fin >= hasta:
                fin = hasta
            if fin >= HOY and (blindar[0] or R.random() < 0.93):                # empleo vigente: registro vigente, sin repetir
                r = tomar([x for x in del_registro('10') if x not in abiertos] or del_registro('10'))
                abiertos.add(r)
                afiliar(p, r, diez, t)
                otros = [x for x in del_registro('10') if x not in abiertos]
                if otros and R.random() < 0.05:                 # dos empleos a la vez
                    r2 = R.choice(otros)
                    abiertos.add(r2)
                    afiliar(p, r2, diez, fecha_entre(t, HOY - timedelta(days=30)))
                return
            fin = min(fin, HOY - timedelta(days=R.randrange(30, 400)))
            if fin <= t:
                if blindar[0]:                                  # el titular de una celda de hogar termina con empleo vigente
                    afiliar(p, tomar(del_registro('10')), diez, t)
                return
            afiliar(p, tomar(del_registro('10', vigentes=False)), diez, t, baja=fin)
            if hasta and fin >= hasta:
                return
            t = fin + timedelta(days=0 if blindar[0] or R.random() < 0.55 else R.randrange(30, 720))

    def registrar(titular, b, clave_p, alta, fin=None):
        alta = max(alta, min(a[5] for a in afil[titular]))      # desde que el titular está afiliado
        if alta > HOY or (fin is not None and fin < alta):
            return False
        fila = [0, titular, b, clave_p, alta, fin]
        registros.append(fila)
        reg_de[b].append(fila)
        titulares.add(titular)
        return True

    # municipios del estado sin ninguna UMF con pacientes: ahí vive quien no tiene una UMF en su municipio
    con_umf = {plano(texto(G.unidades[x]['municipio']) or '') for x in umfs}
    sin_umf = [d for d in G.dir_estado.get(estado, []) if plano(d[4]) not in con_umf]

    zona = {}

    def numero_cp(x):
        try:
            return int(str(x).strip())
        except ValueError:
            return 0

    def calcular_zonas():
        """Zonas por UMF (C1), con la misma definición que el medidor: cada dirección del catálogo pertenece a la unidad con
        medicina familiar de su municipio con el código postal más cercano (empate: menor código y menor ID); con un piso
        de 5 direcciones por zona, que se completa con las más cercanas de las zonas vecinas. Luego, los domicilios válidos
        de cada zona."""
        def sa(x):
            return unicodedata.normalize('NFD', x or '').encode('ascii', 'ignore').decode().lower().strip()
        cat = os.path.join(RAIZ, 'datos', 'catalogos')
        def leer(*ruta):
            with open(os.path.join(cat, *ruta), encoding='utf-8', newline='') as f:
                return list(csv.DictReader(f))
        mf = {r['area_medica_id'] for r in leer('organizacion', 'area_medica.csv') if r['categoria'] == 'medicina_familiar'}
        con_mf = {r['unidad_medica_id'] for r in leer('organizacion', 'area_unidad.csv') if r['area_medica_id'] in mf}
        por_mun = defaultdict(list)
        for r in leer('organizacion', 'unidad_medica.csv'):
            if r['unidad_medica_id'] in con_mf and r['codigo_postal'].isdigit() and sa(r['estado']) == sa(estado):
                por_mun[sa(r['municipio'])].append((int(r['codigo_postal']), int(r['unidad_medica_id'])))
        dirs_mun = defaultdict(list)
        for r in leer('geografia', 'direccion.csv'):
            if sa(r['estado']) == sa(estado) and sa(r['municipio']) in por_mun and len(por_mun[sa(r['municipio'])]) > 1 \
                    and r['codigo_postal'].isdigit():
                dirs_mun[sa(r['municipio'])].append((int(r['codigo_postal']), r))
        clave_zona = defaultdict(set)                           # llave de domicilio -> unidades de su zona
        for m, us in por_mun.items():
            if len(us) < 2:
                continue
            us = sorted(us, key=lambda x: x[1])
            nz = {u: [] for _, u in us}
            for cp_, r in dirs_mun[m]:
                nz[min(us, key=lambda x: (abs(x[0] - cp_), x[0], x[1]))[1]].append((cp_, r))
            for cp_u, u in us:
                falta = 5 - len(nz[u])
                if falta <= 0:
                    continue
                cand = sorted(((abs(cp_ - cp_u), cp_, r['direccion_id'], v) for v in nz if v != u and len(nz[v]) > 5
                               for cp_, r in nz[v]))
                for _, cp_, did, v in cand:
                    if falta <= 0 or len(nz[v]) <= 5:
                        continue
                    par = next((x for x in nz[v] if x[1]['direccion_id'] == did), None)
                    if par is None:
                        continue
                    nz[v].remove(par)
                    nz[u].append(par)
                    falta -= 1
            for u in nz:
                for cp_, r in nz[u]:
                    clave_zona[(r['calle'], r['colonia'], r['codigo_postal'], sa(r['municipio']), sa(r['estado']))].add(u)
        zona['_con_zona'] = set(u for v in clave_zona.values() for u in v)
        for d in G.dir_estado.get(estado, []):
            for u in clave_zona.get((d[0], d[1], d[2], sa(d[4]), sa(d[5])), ()):
                zona.setdefault(u, []).append(d)

    def domicilio(u):
        """Domicilio dentro de la zona de su UMF (C1); si la zona no tiene direcciones, en el municipio de su UMF o, si no
        hubiera, en un municipio del mismo estado sin UMF. Nunca en otro estado (regla de sql/13)."""
        if not zona:
            calcular_zonas()
        ops = (zona.get(u) or G.dir_muni.get((estado, plano(texto(G.unidades[u]['municipio']) or '')))
               or sin_umf or G.dir_estado.get(estado))
        calle, colonia, cpostal, ciudad, municipio, est = R.choice(ops)
        for _ in range(6):                                      # «Centro» solo con su peso real
            if colonia.strip().lower() != 'centro' or R.random() < 0.25:
                break
            calle, colonia, cpostal, ciudad, municipio, est = R.choice(ops)
        numero = 'S/N' if R.random() < 0.03 else str(min(int(R.expovariate(1 / 350)) + 1, 9999))
        interior = (R.choice(['A', 'B', 'C', '1', '2', '3', '4', '101', '102', '201', '202', '301']) if R.random() < 0.12
                    else R.choice(['Depto ', 'Int. ', 'Casa ', 'Lote ']) + str(R.randrange(1, 40)) if R.random() < 0.05 else None)
        return (calle, numero, interior, colonia, cpostal, ciudad, municipio, est)

    def borrar(p):
        del personas[p]
        afil.pop(p, None)

    # ---- casos mínimos (solo con --casos-minimos, para las pruebas chicas): dos familias fijas que con pocas personas
    # no saldrían solas; pasan por las mismas reglas que todas las demás
    def hogar_nuevo():
        u = elegir(umfs, umf_acum)
        return dict(periodos=[[u, R.choice(G.consultorios[(u, 1)]), 'matutino' if R.random() < 0.6 else 'vespertino', None]],
                    dir=domicilio(u))

    def fecha_de_edad(e):
        """Nacimiento de quien hoy tiene e años cumplidos."""
        return acotar_nacimiento(anios(HOY, -e) - timedelta(days=R.randrange(0, 364)))

    def ascendiente(t, nac, ap1, ap2, sx, hogar):
        """Padre ('P') o madre ('M') vivo del titular: su edad sale de la que tenía al nacer el titular y de que siga vivo."""
        mu, sd, lo, hi = (26.5, 5.8, 17, 45) if sx == 'M' else (29.5, 6.5, 17, 60)
        e_t = edad(nac)
        for _ in range(40):
            g_ = min(max(round(R.gauss(mu, sd)), lo), hi)
            if e_t + g_ <= 103 and R.random() < supervivencia(e_t + g_) / supervivencia(g_):
                break
        else:
            return
        x = e_t + g_
        padre = persona('H' if sx == 'P' else 'M', fecha_de_edad(x), ap1 if sx == 'P' else ap2, apellido(), hogar, 'padre')
        if padre and not registrar(t, padre, 'PADR' if sx == 'P' else 'MADR',
                                   fecha_entre(max(anios(nac, 18), PRIMERA_AFILIACION), HOY - timedelta(days=60))):
            borrar(padre)

    por_municipio = defaultdict(list)
    for x in umfs:
        por_municipio[plano(texto(G.unidades[x]['municipio']) or '')].append(x)

    def vive_aparte(x, pct, hogar):
        """D5: con probabilidad pct %, la persona x vive en otro domicilio del mismo estado (60 % en el municipio del hogar,
        40 % en otro) y se adscribe a la UMF de su domicilio. Padres, madres y concubinos nunca (viven con su titular)."""
        if x is None or R.random() * 100 >= pct:
            return
        u = hogar['periodos'][-1][0]
        mismos = por_municipio[plano(texto(G.unidades[u]['municipio']) or '')]
        u2 = R.choice(mismos) if R.random() < 0.6 else elegir(umfs, umf_acum)
        personas[x]['hogar'] = dict(periodos=[[u2, R.choice(G.consultorios[(u2, 1)]), R.choice(['matutino', 'vespertino']), None]],
                                    dir=domicilio(u2))

    def armar_hogar(t, nac, sexo, ap1, ap2, hogar, n_hijos, pareja, asc, fijos=None):
        """Pareja vigente (tipo, mismo sexo), n_hijos hijos vigentes (HIJO, HEST o HINC; fijos = [(edad, tipo)] los fuerza),
        ascendientes ('', 'M', 'P', 'MP') y, en los hogares con pareja y en los mayores, una pareja anterior (B2) o hijos
        que ya no son beneficiarios. Nunca un familiar con dos titulares a la vez."""
        e_t = edad(nac)
        par = None
        if pareja:
            tipo, igual = pareja
            e_p = min(max(18, round(R.gauss(e_t - 1, 4.5))), 95)
            par = persona(sexo if igual else ('M' if sexo == 'H' else 'H'), fecha_de_edad(e_p), apellido(), apellido(), hogar, 'pareja')
            if par:
                np_ = personas[par]['nac']
                desde = max(anios(nac, 19), anios(np_, 19), PRIMERA_AFILIACION)
                if R.random() * 100 < P_EXPAREJA and desde + timedelta(days=1500) < HOY:     # B2: antes tuvo otra pareja
                    antes = persona('M' if sexo == 'H' else 'H', fecha_de_edad(min(max(18, e_t + R.randint(-5, 5)), 95)),
                                    apellido(), apellido(), hogar, 'pareja')
                    if antes:
                        ini1 = max(desde, anios(personas[antes]['nac'], 19))
                        fin1 = ini1 + timedelta(days=R.randrange(700, 1400))
                        if fin1 < HOY - timedelta(days=800) and registrar(t, antes, R.choice(['CONY', 'CONC']), ini1, fin1):
                            desde = fin1 + timedelta(days=1)
                        else:
                            borrar(antes)
                if desde < HOY - timedelta(days=60) and registrar(t, par, tipo, fecha_entre(desde, HOY - timedelta(days=60))):
                    vive_aparte(par, {'CONY': 5, 'UCIV': 5}.get(tipo, 0), hogar)
                    if R.random() < 0.03 and edad(np_) <= 64:
                        calidad[par] = 'OR'
                        trabajar(par, max(anios(np_, R.randint(18, 26)), PRIMERA_AFILIACION))
                else:
                    borrar(par)
                    par = None
        if sexo == 'H':
            ap_hijo = (ap1, personas[par]['ap1'] if par and not pareja[1] else None)
        else:
            ap_hijo = (personas[par]['ap1'], ap1) if par and not pareja[1] else (ap1, ap2)
        nacidos, edades_ = [], list(fijos or [])
        pe_, pt_, pw_ = pesos_hijo(e_t, sexo)
        for j in range(n_hijos):
            for _ in range(60):
                c, tipo_h = edades_[j] if fijos else (lambda i_: (pe_[i_], pt_[i_]))(R.choices(range(len(pw_)), pw_)[0])
                nh = fecha_de_edad(c)
                if fuera_de_ventana(anios(nh, 16)) or fuera_de_ventana(anios(nh, 25)):
                    nh += timedelta(days=300)               # que no cumpla 16 o 25 justo después del corte
                if nh <= NAC_MAX and nh >= anios(nac, 17) and all(abs((nh - x).days) >= G.intervalo_hermanos for x in nacidos):
                    break
            else:
                continue
            nacidos.append(nh)
            hijo = persona(R.choice('HM'), nh, ap_hijo[0], ap_hijo[1] or apellido(), hogar, 'hijo')
            if hijo is None:
                break
            nh = personas[hijo]['nac']
            # HIJO es «menor de 16»: vence la víspera de cumplirlos; ese día empieza, si sigue estudiando, HEST
            if not registrar(t, hijo, 'HIJO', nh, anios(nh, 16) - timedelta(days=1)):
                borrar(hijo)
                continue
            vive_aparte(hijo, {'HIJO': 5, 'HEST': 15, 'HINC': 3}[tipo_h], hogar)
            if tipo_h == 'HEST' and anios(nh, 16) <= HOY < anios(nh, 25):
                registrar(t, hijo, 'HEST', anios(nh, 16), anios(nh, 25))
                if R.random() * 100 < P_HEST_CON_32 and del_registro('32'):     # B14: estudiante con Seguro Facultativo propio
                    calidad[hijo] = 'ES'
                    afiliar(hijo, tomar(del_registro('32')), modalidad['32'],
                            fecha_entre(max(anios(nh, 16), date(2010, 1, 1)), HOY - timedelta(days=30)), fin=date(2027, 7, 31))
                elif edad(nh) >= 18 and R.random() < 0.05:
                    calidad[hijo] = 'OR'
                    trabajar(hijo, max(anios(nh, R.randint(18, 25)), PRIMERA_AFILIACION))
            elif tipo_h == 'HINC' and anios(nh, 16) <= HOY:
                registrar(t, hijo, 'HINC', anios(nh, 16))
        # hijos que ya no son beneficiarios: dejaron de estudiar o pasaron de los 25 (algunos ya cotizan)
        if e_t >= 44 and R.random() * 100 < P_EXHIJOS and not fijos:
            for _ in range(R.choices([1, 2, 3, 4], [30, 35, 25, 10])[0]):
                nh = fecha_de_edad(R.randint(26, max(26, min(e_t - 18, 50))))     # mayores de 25: ya no son beneficiarios
                if fuera_de_ventana(anios(nh, 25)) or nh < anios(nac, 17) or nh > NAC_MAX or any(
                        abs((nh - x).days) < G.intervalo_hermanos for x in nacidos):
                    continue
                nacidos.append(nh)
                ex = persona(R.choice('HM'), nh, ap_hijo[0], ap_hijo[1] or apellido(), hogar, 'hijo')
                if ex is None:
                    break
                nh = personas[ex]['nac']
                fin_h = anios(nh, 16) - timedelta(days=1)
                if edad(nh) >= 16 and R.random() < 0.4:
                    fin_h = anios(nh, 16) - timedelta(days=1)
                if not registrar(t, ex, 'HIJO', nh, fin_h):
                    borrar(ex)
                    continue
                if edad(nh) >= 17 and R.random() < 0.4:
                    registrar(t, ex, 'HEST', anios(nh, 16), min(anios(nh, 25), anios(nh, R.randint(17, 25))))
                if edad(nh) >= 20 and R.random() < 0.04:
                    calidad[ex] = 'OR'
                    trabajar(ex, max(anios(nh, R.randint(18, 25)), PRIMERA_AFILIACION))
        for sx in asc:
            ascendiente(t, nac, ap1, ap2, sx, hogar)

    def caso_X(tag):
        """X1 y X2: el hogar que lo tiene todo: pareja, 10 hijos vigentes (HIJO, HEST y HINC), padre y madre.
        X1, con matrimonio; X2, con concubinato de la titular con otra mujer."""
        hogar = hogar_nuevo()
        sexo = 'H' if tag == 'X1' else 'M'
        nac = nacimiento_con_edad(52, 52)
        ap1, ap2 = apellido(), apellido()
        t = persona(sexo, nac, ap1, ap2, hogar, 'titular')
        calidad[t] = 'OR'
        trabajar(t, max(anios(nac, 22), PRIMERA_AFILIACION))
        if not afil[t]:
            afiliar(t, tomar(del_registro('10')), modalidad['10'], anios(nac, 22))
        fijos = [(0, 'HIJO'), (2, 'HIJO'), (4, 'HIJO'), (7, 'HIJO'), (10, 'HIJO'), (13, 'HIJO'), (17, 'HEST'), (19, 'HEST'),
                 (22, 'HEST'), (28, 'HINC')]
        armar_hogar(t, nac, sexo, ap1, ap2, hogar, 10, ('CONY', False) if tag == 'X1' else ('CONC', True), 'MP', fijos)

    def caso_titular(tag, calid, edad_, **kw):
        """Un titular de empleo (modalidad 10) o pensionado (PE) para los casos fijos."""
        hogar = kw.pop('hogar', None) or hogar_nuevo()
        sexo = kw.pop('sexo', None) or R.choice('HM')
        nac = nacimiento_con_edad(edad_, edad_)
        ap1, ap2 = kw.pop('ap1', None) or apellido(), kw.pop('ap2', 0)
        ap2 = apellido() if ap2 == 0 else ap2
        t = persona(sexo, nac, ap1, ap2, hogar, 'titular')
        calidad[t] = calid
        if calid == 'PE':
            retiro = min(anios(nac, 62), HOY - timedelta(days=30))
            trabajar(t, max(anios(nac, 20), PRIMERA_AFILIACION), retiro)
            afiliar(t, tomar(del_registro('33')), modalidad['PE'], retiro)
        else:
            trabajar(t, max(anios(nac, 22), PRIMERA_AFILIACION))
            if not afil[t]:
                afiliar(t, tomar(del_registro('10')), modalidad['10'], anios(nac, 22))
        return t, nac, sexo, ap1, ap2, hogar

    def caso_X3():
        """Pensionado de 68 años con concubina, hijo HINC de 42, madre de 92 y padre fallecido (baja por defunción)."""
        t, nac, sexo, ap1, ap2, hogar = caso_titular('X3', 'PE', 68, sexo='H')
        armar_hogar(t, nac, sexo, ap1, ap2, hogar, 1, ('CONC', False), '', [(42, 'HINC')])
        madre = persona('M', fecha_de_edad(92), ap2, apellido(), hogar, 'padre')
        if madre and not registrar(t, madre, 'MADR', fecha_entre(date(2005, 1, 1), date(2012, 12, 31))):
            borrar(madre)
        padre = persona('H', fecha_de_edad(95), ap1, apellido(), hogar, 'padre')
        if padre:
            muerte = fecha_entre(date(2016, 1, 1), date(2024, 6, 30))
            personas[padre]['muerte'] = muerte
            if not registrar(t, padre, 'PADR', fecha_entre(date(2005, 1, 1), date(2012, 12, 31)), muerte):
                borrar(padre)

    def caso_X4():
        """Unión civil del mismo sexo con familia: titular mujer, pareja mujer (UCIV), un HIJO, un HEST, padre y madre."""
        t, nac, sexo, ap1, ap2, hogar = caso_titular('X4', 'OR', 45, sexo='M')
        armar_hogar(t, nac, sexo, ap1, ap2, hogar, 2, ('UCIV', True), 'MP', [(6, 'HIJO'), (19, 'HEST')])

    def caso_X9():
        """Cuatro UMF en su vida: tres mudanzas (una a otro municipio) y un cambio de turno."""
        if len(umfs) < 4:
            return                                              # el estado no tiene cuatro UMF
        u1 = elegir(umfs, umf_acum)
        muni = plano(texto(G.unidades[u1]['municipio']) or '')
        distintas = [x for x in umfs if x != u1]
        otro_muni = [x for x in distintas if plano(texto(G.unidades[x]['municipio']) or '') != muni]
        u2 = R.choice(distintas)
        u3 = R.choice(otro_muni or [x for x in distintas if x != u2] or distintas)
        u4 = R.choice([x for x in distintas if x not in (u2, u3)] or distintas)
        us = [u1, u2, u3, u4]
        fechas = [None, date(2011, 3, 1), date(2016, 8, 15), date(2021, 5, 3)]
        turnos = ['matutino', 'matutino', 'vespertino', 'vespertino']      # el cambio de turno, con la tercera mudanza
        hogar = dict(periodos=[[u, R.choice(G.consultorios[(u, 1)]), tn, f] for u, tn, f in zip(us, turnos, fechas)],
                     dir=domicilio(u4))
        caso_titular('X9', 'OR', 41, hogar=hogar)

    def caso_X10():
        """Datos personales en el límite: un solo apellido, nombre compuesto con Ñ y diéresis, nacido el 29 de febrero, sin
        grupo sanguíneo, sin teléfono ni correo; y un homónimo exacto con otra CURP."""
        hogar = hogar_nuevo()
        for nac in (date(1996, 2, 29), date(1990, 5, 5)):
            t = persona('M', nac, 'Muñoz', None, hogar if nac.year == 1996 else hogar_nuevo(), 'titular')
            personas[t]['nom'] = 'Begoña Argüello'
            personas[t]['x10'] = nac.year == 1996
            calidad[t] = 'OR'
            trabajar(t, max(anios(nac, 22), PRIMERA_AFILIACION))
            if not afil[t]:
                afiliar(t, tomar(del_registro('10')), modalidad['10'], anios(nac, 22))

    def caso_X20():
        """Un empleado que también es derechohabiente: asegurado con empleo vigente (modalidad 10), con la identidad exacta
        de su plaza (la del residente nocturno y la del laboratorista nocturno)."""
        for e_, eid in G.x20:
            if e_ != estado:
                continue
            sexo, nac, nom, a1, a2, curp = G.identidad[eid]
            t = persona(sexo, nac, a1, a2, hogar_nuevo(), 'titular')
            if not t:
                continue
            personas[t].update(nom=nom, nac=nac, curp_fija=curp)
            calidad[t] = 'OR'
            trabajar(t, max(anios(nac, 22), PRIMERA_AFILIACION))
            if not afil[t]:
                afiliar(t, tomar(del_registro('10')), modalidad['10'], anios(nac, 22))

    def caso_X6():
        """Recién nacido (D6): madre asegurada de 28 años con empleo vigente; el bebé nace el 29 de agosto de 2026 y se registra
        como HIJO cinco días después. Su embarazo, el parto, la incapacidad y los controles se arman en casos_x6()."""
        t, nac, sexo, ap1, ap2, hogar = caso_titular('X6', 'OR', 28, sexo='M')
        afiliar(t, tomar(del_registro('10')), modalidad['10'], date(2024, 1, 15))      # empleo vigente durante todo el embarazo
        nh = date(2026, 8, 29)
        hijo = persona(R.choice('HM'), nh, ap1, ap2, hogar, 'hijo')
        if hijo and registrar(t, hijo, 'HIJO', nh + timedelta(days=5), anios(nh, 16) - timedelta(days=1)):
            personas[t]['x6'], personas[hijo]['x6'] = 'madre', 'bebe'
            personas[t]['x6_hijo'] = hijo

    def caso_X5():
        """Tres generaciones: abuela pensionada con sus padres (de más de 85) como beneficiarios; su hijo fue HEST y se dio de
        baja a los 25; ahora es asegurado y tiene esposa y 3 hijos."""
        t, nac, sexo, ap1, ap2, hogar = caso_titular('X5', 'PE', 68, sexo='M')
        armar_hogar(t, nac, sexo, ap1, ap2, hogar, 0, None, 'MP')
        otros = [personas[r[2]]['nac'] for r in registros if r[1] == t and r[3] in ('HIJO', 'HEST', 'HINC')]
        for _ in range(60):                                     # lejos de los hijos que ya tiene (ex beneficiarios)
            nh = fecha_de_edad(44)
            if all(abs((nh - x).days) >= G.intervalo_hermanos for x in otros):
                break
        else:
            return
        hijo = persona('H', nh, apellido(), ap1, hogar, 'hijo')
        if not hijo:
            return
        nh = personas[hijo]['nac']
        if any(abs((nh - x).days) < G.intervalo_hermanos - 30 for x in otros):
            return
        registrar(t, hijo, 'HIJO', nh, anios(nh, 16) - timedelta(days=1))
        registrar(t, hijo, 'HEST', anios(nh, 16), anios(nh, 25))
        calidad[hijo] = 'OR'
        trabajar(hijo, max(anios(nh, 22), PRIMERA_AFILIACION))
        if not afil[hijo]:
            afiliar(hijo, tomar(del_registro('10')), modalidad['10'], anios(nh, 22))
        armar_hogar(hijo, nh, 'H', personas[hijo]['ap1'], ap1, hogar, 3, ('CONY', False), '')

    def caso_X7():
        """Titular que fallece con su familia: todos sus beneficiarios con baja el día de la defunción; la viuda se pensiona
        (PE) y registra a los hijos menores al día siguiente."""
        muerte = date(2026, 3, 10)
        hogar = hogar_nuevo()
        nac = nacimiento_con_edad(55, 55)
        ap1, ap2 = apellido(), apellido()
        t = persona('H', nac, ap1, ap2, hogar, 'titular')
        calidad[t] = 'OR'
        trabajar(t, max(anios(nac, 22), PRIMERA_AFILIACION))
        if not afil[t]:
            afiliar(t, tomar(del_registro('10')), modalidad['10'], anios(nac, 22))
        personas[t]['muerte'] = muerte
        viuda = persona('M', fecha_de_edad(52), apellido(), apellido(), hogar, 'pareja')
        if not viuda:
            return
        registrar(t, viuda, 'CONY', date(2000, 6, 1), muerte)
        calidad[viuda] = 'PE'
        afiliar(viuda, tomar(del_registro('33')), modalidad['PE'], muerte + timedelta(days=1))
        for c_ in (8, 12):
            nh = fecha_de_edad(c_)
            hijo = persona(R.choice('HM'), nh, ap1, personas[viuda]['ap1'], hogar, 'hijo')
            if hijo:
                nh = personas[hijo]['nac']
                registrar(t, hijo, 'HIJO', nh, muerte)
                registrar(viuda, hijo, 'HIJO', muerte + timedelta(days=1), anios(nh, 16) - timedelta(days=1))

    def caso_X8():
        """Trayectoria máxima: estudiante (32), once empleos con rotación (10), campo (13), continuación voluntaria (40),
        regreso a un empleo y pensión (PE): 16 afiliaciones."""
        t, nac, sexo, ap1, ap2, hogar = caso_titular('X8', 'OR', 63)
        for a_ in list(afil[t]):
            afil[t].remove(a_)
        calidad[t] = 'PE'
        dia = anios(nac, 18)
        afiliar(t, tomar(del_registro('32')), modalidad['32'], dia, fin=dia + timedelta(days=1400), baja=dia + timedelta(days=1400))
        dia += timedelta(days=1500)
        for k_ in range(11):
            fin = dia + timedelta(days=R.randrange(500, 900))
            afiliar(t, tomar(del_registro('10', vigentes=False)), modalidad['10'], dia, baja=fin)
            dia = fin + timedelta(days=R.randrange(20, 200))
        if G.reg_clave and del_registro('13', vigentes=False):
            fin = dia + timedelta(days=700)
            afiliar(t, tomar(del_registro('13', vigentes=False)), modalidad['13'], dia, baja=fin)
            dia = fin + timedelta(days=30)
        fin = dia + timedelta(days=900)
        afiliar(t, tomar(del_registro('10', vigentes=False)), modalidad['10'], dia, baja=fin)
        dia = fin + timedelta(days=1)
        fin = dia + timedelta(days=500)
        afiliar(t, tomar(del_registro('40', vigentes=False)), modalidad['40'], dia, baja=fin)
        dia = fin + timedelta(days=60)
        afiliar(t, tomar(del_registro('10', vigentes=False)), modalidad['10'], dia, baja=dia + timedelta(days=500))
        afiliar(t, tomar(del_registro('33')), modalidad['PE'], max(anios(nac, 62), dia + timedelta(days=560)))

    def caso_modalidad_17():
        """Titular de la modalidad 17 (reversión de cuotas) con su esposa y un hijo vigentes."""
        hogar = hogar_nuevo()
        nac = nacimiento_con_edad(35, 50)
        ap1 = apellido()
        t = persona('H', nac, ap1, apellido(), hogar, 'titular')
        afiliar(t, tomar(del_registro('17')), modalidad['17'], fecha_entre(date(2015, 1, 1), date(2024, 12, 31)))
        calidad[t] = tipo_de('17')
        union = fecha_entre(max(anios(nac, 22), date(2005, 1, 1)), HOY - timedelta(days=400))
        pareja = persona('M', max(anios(nac, R.randint(-4, 2)), NAC_MIN), apellido(), apellido(), hogar, 'pareja')
        registrar(t, pareja, 'CONY', union)
        nh = fecha_entre(HOY - timedelta(days=11 * 365), HOY - timedelta(days=2 * 365))
        hijo = persona(R.choice('HM'), nh, ap1, personas[pareja]['ap1'], hogar, 'hijo')
        registrar(t, hijo, 'HIJO', nh, anios(nh, 16) - timedelta(days=1))

    def caso_cambio_de_titular():
        """Una pareja donde los dos cotizan y su hijo: se registra con el padre y, el mismo día que termina ese
        registro, empieza el de la madre (el hijo cambia de titular sin traslape)."""
        hogar = hogar_nuevo()
        nac = nacimiento_con_edad(32, 45)
        ap1 = apellido()
        t = persona('H', nac, ap1, apellido(), hogar, 'titular')
        calidad[t] = 'OR'
        afiliar(t, tomar(del_registro('10')), modalidad['10'], max(anios(nac, 22), date(1990, 1, 1)))
        np_ = max(anios(nac, R.randint(-4, 2)), NAC_MIN)
        pareja = persona('M', np_, apellido(), apellido(), hogar, 'pareja')
        registrar(t, pareja, 'CONY', fecha_entre(max(anios(nac, 22), date(2005, 1, 1)), HOY - timedelta(days=1500)))
        calidad[pareja] = 'OR'
        afiliar(pareja, tomar(del_registro('10')), modalidad['10'], max(anios(np_, 22), date(1990, 1, 1)))
        nh = fecha_entre(HOY - timedelta(days=11 * 365), HOY - timedelta(days=3 * 365))
        hijo = persona(R.choice('HM'), nh, ap1, personas[pareja]['ap1'], hogar, 'hijo')
        cambio = nh + timedelta(days=(HOY - nh).days // 2)
        registrar(t, hijo, 'HIJO', nh, cambio)
        registrar(pareja, hijo, 'HIJO', cambio, anios(nh, 16) - timedelta(days=1))

    pendientes_x = []
    celdas_pend = []
    if objetivo >= 300 and not G.pequena:                       # una celda de hogar por titular, repartidas entre los estados
        todas = [(pa, k_, a_) for pa in (None, 'CONY', 'CONC', 'UCIV') for k_ in range(11) for a_ in ('', 'M', 'P', 'MP')]
        grandes = [e_ for e_ in sorted(G.estados, key=lambda e_: -G.objetivo[e_]) if G.objetivo[e_] >= 300]
        if estado in grandes:
            celdas_pend = [c_ for i_, c_ in enumerate(todas) if grandes[i_ % len(grandes)] == estado]
    for caso in G.casos_estado.get(estado, ()):
        if caso == 'X12':
            continue                                            # lo toma la hospitalización
        if caso[0] == 'X':
            pendientes_x.append(caso)                           # después de las primeras familias: las pruebas de sql/31 toman al primer titular
        else:
            {'17': caso_modalidad_17, 'D2': caso_cambio_de_titular}[caso]()

    primero = G.pequena                                         # cargas chicas: el primer titular de cada estado, sin pareja y ordinario (sql/31 lo toma)
    while len(personas) < objetivo or celdas_pend:
        if celdas_pend and len(personas) >= 25:
            pa, k_, a_ = celdas_pend.pop()
            blindar[0] = True
            t_, nac_, sx_, a1_, a2_, h_ = caso_titular('celda', 'OR', 48)
            edades_h = [1, 2, 4, 5, 7, 8, 10, 11, 13, 14][:k_]       # todos menores de 16: ninguno se va a su propia modalidad 32
            armar_hogar(t_, nac_, sx_, a1_, a2_, h_, k_, (pa, False) if pa else None, a_,
                        [(c_, 'HIJO' if c_ < 16 else 'HEST') for c_ in edades_h] or None)
            blindar[0] = False
            continue
        if pendientes_x and len(personas) >= min(20, max(0, objetivo - 40)):
            caso = pendientes_x.pop()
            if objetivo - len(personas) >= 24:                  # en una carga muy chica no caben todos
                {'X1': lambda: caso_X('X1'), 'X2': lambda: caso_X('X2'), 'X3': caso_X3, 'X4': caso_X4, 'X5': caso_X5, 'X7': caso_X7, 'X8': caso_X8, 'X9': caso_X9,
                 'X10': caso_X10, 'X6': caso_X6, 'X20': caso_X20}[caso]()
            continue
        u = elegir(umfs, umf_acum)
        i = R.randrange(len(G.consultorios[(u, 1)]))
        hogar = dict(periodos=[[u, G.consultorios[(u, 1)][i], 'matutino' if R.random() < 0.6 else 'vespertino', None]],
                     dir=domicilio(u))
        otras = [x for x in umfs if x != u]
        if R.random() < 0.15:                                   # se mudó: antes estaba en otra UMF (o consultorio) de su estado
            u2 = R.choice(otras) if otras else u
            hogar['periodos'][0][3] = fecha_entre(date(2003, 1, 1), date(2024, 12, 31))
            hogar['periodos'].insert(0, [u2, R.choice(G.consultorios[(u2, 1)]), R.choice(['matutino', 'vespertino']), None])
        forzado = calidad_forzada() if pend else None
        calid = forzado[0] if forzado else R.choices(['OR', 'ES', 'PE', 'FA', 'VO', 'OM'], [*(PESOS_CALIDAD if not G.pequena else dict(PESOS_CALIDAD, FA=4, VO=4)).values(), P_OTRAS_MOD * (CAMPO_X if '13' in otras_aqui else 1)])[0]
        if calid == 'VO' and not G.reg_vigente['38'].get(estado):
            calid = 'OR'                                        # incorporación voluntaria: solo donde hay registros 38
        if calid == 'OM' and not forzado and not otras_aqui:
            calid = 'OR'                                        # otras modalidades: solo donde hay registros suyos
        if primero and not forzado:
            calid = 'OR'
        banda = R.choices(BANDAS_EDAD[calid], [b[2] for b in BANDAS_EDAD[calid]])[0]
        sexo, nac = R.choice('HM'), nacimiento_con_edad(banda[0], banda[1])
        ap1, ap2 = apellido(), apellido()
        t = persona(sexo, nac, ap1, ap2, hogar, 'titular')
        calidad[t] = calid
        if calid == 'OR':
            inicio = min(max(anios(nac, R.randint(17, 25)), PRIMERA_AFILIACION), HOY - timedelta(days=R.randrange(60, 400)))
            # masiva, registro 40 sin afiliación: el último empleo terminó hace más de 400 días (continuación voluntaria)
            hasta = HOY - timedelta(days=R.randrange(420, 900)) if forzado and G.reg_clave[forzado[1]] == '40' else None
            trabajar(t, inicio, hasta)
            if not afil[t]:                                     # recién contratado: su primer empleo sigue vigente
                afiliar(t, tomar(del_registro('10')), modalidad['10'], inicio)
            ultima = max(a[7] or HOY for a in afil[t])
            falta_40 = any(x in pend for x in del_registro('40'))  # masiva: registro 40 del estado sin afiliación
            # el primero de cada estado que puede, la toma y sigue en ella: el caso existe aun en la básica
            if (not primero and ultima < HOY - timedelta(days=400) and (falta_40 or not con_40 or R.random() < (0.15 if G.pequena else 1.0))
                    and semanas_cotizadas(t, ultima) >= RG.parametro('continuacion_semanas_minimas')):
                # sin empleo: continuación voluntaria (modalidad 40, LSS art. 218: 52 semanas en los cinco años previos
                # a la baja) en un registro del IMSS; cotiza para la pensión pero no da servicio médico ni admite
                # beneficiarios; la mitad sigue pagándola al corte (si no tiene beneficiarios: ver abajo)
                inicio_40 = ultima + timedelta(days=1)
                baja_40 = (None if not con_40 or R.random() < P_CONTINUACION_VIGENTE else
                           min(inicio_40 + timedelta(days=R.randrange(180, 2200)), HOY - timedelta(days=30)))
                con_40 = True
                afiliar(t, tomar(del_registro('40')), modalidad['40'], inicio_40, baja=baja_40)
                calidad[t] = 'VO'
                if baja_40 is None:
                    continue                                    # sigue en la continuación, que no admite beneficiarios
        elif calid == 'PE':
            retiro = min(anios(nac, R.randint(60, 65)), HOY - timedelta(days=30))
            trabajar(t, max(anios(nac, R.randint(17, 25)), PRIMERA_AFILIACION), retiro)
            afiliar(t, tomar(del_registro('33')), modalidad['PE'], retiro)
        elif calid == 'ES':
            # seguro facultativo: en el registro de una institución educativa pública de su estado, hasta el fin del
            # ciclo escolar y sin otra afiliación propia
            afiliar(t, tomar(del_registro('32')), modalidad['32'],
                    fecha_entre(max(anios(nac, 15), date(2010, 1, 1)), HOY - timedelta(days=60)), fin=date(2027, 7, 31))
            continue                                            # el seguro facultativo no admite beneficiarios
        elif calid == 'FA':
            afiliar(t, tomar(del_registro('33')), modalidad['33'],
                    fecha_entre(max(anios(nac, 18), date(2001, 1, 1)), date(2025, 6, 30)))
        elif calid == 'VO':
            # incorporación voluntaria de trabajadores del gobierno (38), en el registro de la dependencia
            afiliar(t, tomar(del_registro('38')), modalidad['38'],
                    fecha_entre(max(anios(nac, 18), date(2000, 1, 1)), date(2025, 6, 30)))
        else:
            # otra modalidad con registros (G.otras_mod): en un registro vigente de esa modalidad del estado; el
            # puesto, el de la modalidad o el de la actividad del patrón (afiliar). En un registro ya dado de baja, la
            # afiliación terminó y sigue en otro registro vigente de la misma modalidad del estado o, si no hay, en un
            # empleo (modalidad 10).
            r = forzado[1] if forzado else None
            clave = G.reg_clave[r] if r else R.choices(otras_aqui, [PESO_OTRA_MOD.get(c, 0.1) for c in otras_aqui])[0]
            alta = fecha_entre(max(anios(nac, 18), date(2000, 1, 1)), date(2023, 12, 31))
            if r is not None and r not in G.reg_vigente[clave].get(estado, ()):
                baja = fecha_entre(alta + timedelta(days=180), HOY - timedelta(days=400))
                afiliar(t, r, modalidad[clave], alta, baja=baja)
                alta, r = baja + timedelta(days=R.randrange(1, 200)), None
                if not G.reg_vigente[clave].get(estado):
                    clave = '10'
            afiliar(t, r or tomar(del_registro(clave)), modalidad[clave], alta)
            calidad[t] = tipo_de(clave)
        if not afil[t]:
            borrar(t)
            continue
        # hogar: hijos vigentes, pareja y ascendientes según la edad del titular (D13)
        e_t = edad(nac)
        cuotas = HIJOS_POR_EDAD[grupo_titular(e_t)]
        n_hijos = R.choices(list(cuotas), list(cuotas.values()))[0]
        while n_hijos and e_t < min_edad_para_hijos(n_hijos):
            n_hijos -= 1
        pareja = None
        if e_t >= 19 and not primero and R.random() * 100 < P_PAREJA[n_hijos > 0]:
            pareja = (R.choices(*TIPO_PAREJA)[0], R.random() * 100 < P_MISMO_SEXO)
        asc = R.choices(['', 'M', 'P', 'MP'], ASC_POR_EDAD[grupo_titular(e_t)])[0]
        armar_hogar(t, nac, sexo, ap1, ap2, hogar, n_hijos, pareja, asc)
        primero = False

    # renumerar personas (se borraron algunas) conservando el orden
    nuevo = {p: i for i, p in enumerate(sorted(personas), 1)}
    personas = {nuevo[p]: dict(v, id=nuevo[p]) for p, v in personas.items()}
    afil = defaultdict(list, {nuevo[p]: v for p, v in afil.items() if p in nuevo})
    for p, lista in afil.items():
        for f in lista:
            f[1] = p
    registros = [r for r in registros if r[1] in nuevo and r[2] in nuevo]
    for r in registros:
        r[1], r[2] = nuevo[r[1]], nuevo[r[2]]
    reg_de, reg_titular = defaultdict(list), defaultdict(list)  # beneficiario / asegurado -> [fila]
    for r in registros:
        reg_de[r[2]].append(r)
        reg_titular[r[1]].append(r)
    calidad = {nuevo[p]: c for p, c in calidad.items() if p in nuevo}
    titulares = {nuevo[p] for p in titulares if p in nuevo}
    assert len(personas) == objetivo, (estado, len(personas), objetivo)
    # la continuación voluntaria (40) no admite beneficiarios: sigue vigente al corte solo si el titular no tiene
    # beneficiarios registrados después de entrar a ella; si los tiene, termina antes del corte
    for p, lista in afil.items():
        for a in lista:
            if a[3] == G.modalidad['40'] and a[7] is None and any(r[5] is None or r[5] > a[5] for r in reg_titular[p]):
                a[7] = min(a[5] + timedelta(days=R.randrange(180, 2200)), HOY - timedelta(days=30))

    # ------------------------------------------------------------------ defunciones planeadas
    for p, info in personas.items():
        if p in titulares:
            continue                                            # nadie deja beneficiarios sin titular
        anio = info['nac'].year
        prob = 0.7 if anio < 1937 else 0.5 if anio < 1946 else 0.25 if anio < 1957 else 0.08 if anio < 1967 else 0.012
        if info['muerte'] is not None or info.get('fijo'):
            continue                                            # defunción fija de un caso extremo
        if info['rol'] != 'padre' and anio < 1971 and R.random() < 0.15:    # defunciones recientes, para que haya egresos por defunción
            desde = max(date(2026, 2, 1), info['nac'] + timedelta(days=365 * 55), *(r[4] + timedelta(days=30) for r in reg_de[p]),
                        *(a[5] + timedelta(days=30) for a in afil[p]))     # después de su último registro o afiliación
            if desde < HOY - timedelta(days=5):
                info['muerte'] = fecha_entre(desde, HOY - timedelta(days=5))
            continue
        if info['rol'] in ('padre', 'pareja'):
            prob = 0.05                                         # su derecho se mantiene mientras viven
        if R.random() >= prob:
            continue
        desde = max(INICIO_VIDA, anios(info['nac'], 70 if anio < 1957 else 1), *(r[4] + timedelta(days=30) for r in reg_de[p]),
                    *(a[5] + timedelta(days=30) for a in afil[p]))
        if desde < HOY - timedelta(days=30):
            info['muerte'] = fecha_entre(desde, HOY - timedelta(days=5))
    for p, info in personas.items():                            # la defunción cierra afiliación y registros
        d = info['muerte']
        if d is None:
            continue
        for a in afil[p]:
            if a[7] is None or a[7] > d:
                a[7] = d
        for r in reg_de[p]:
            if r[5] is None or r[5] > d:
                r[5] = d

    # ------------------------------------------------------------------ padecimientos crónicos
    for p, info in personas.items():
        tope = info['muerte'] or HOY
        e = edad(info['nac'], tope)
        g = 0 if e < 15 else 1 if e < 40 else 2 if e < 60 else 3
        for idx, (_, _, _, emin, (i0, i1), probs, sexo) in enumerate(G.padec):
            if e < emin or (sexo and sexo != info['sexo']) or R.random() >= probs[g]:
                continue
            if any(excluido(info['claves'], c) for c in G.padec_prefijos[idx]):
                continue
            info['claves'].update(G.padec_prefijos[idx])
            inicio = anios(info['nac'], min(max(R.randint(i0, i1), emin), e))
            info['cronicos'].append((idx, min(inicio + timedelta(days=R.randrange(365)), tope)))

    # ------------------------------------------------------------------ cobertura (días con derecho)
    def propios(p):
        return unir([[a[5], min(a[7] - timedelta(days=1) if a[7] else FIN_ABIERTO, a[6] or FIN_ABIERTO)]
                     for a in afil.get(p, []) if a[3] not in G.sin_servicio])

    cob_propia = {p: propios(p) for p in personas}
    cobertura = {}
    for p, info in personas.items():
        tramos = list(cob_propia[p])
        for r in reg_de[p]:
            tramos += cruzar([[r[4], r[5] or FIN_ABIERTO]], cob_propia[r[1]])
        tope = info['muerte'] - timedelta(days=1) if info['muerte'] else FIN_ABIERTO
        cobertura[p] = cruzar(unir(tramos), [[info['nac'], tope]])
    inicios_cob = {p: [a for a, _ in c] for p, c in cobertura.items()}

    def cubierto(p, d):
        tramos = cobertura[p]
        i = bisect.bisect_right(inicios_cob[p], d) - 1
        return i >= 0 and d <= tramos[i][1]

    def vigentes(p, dia):
        return [a for a in afil.get(p, []) if a[5] <= dia and (a[7] is None or a[7] > dia) and (a[6] is None or a[6] >= dia)
                and a[3] not in G.sin_servicio]

    # ------------------------------------------------------------------ adscripción
    adscripciones = defaultdict(list)
    for p, info in personas.items():
        entrada = [r[4] for r in reg_de[p]] + [a[5] for a in afil.get(p, [])]
        desde, hasta = (cobertura[p][0][0] if cobertura[p] else min(entrada)), info['muerte']
        periodos = info['hogar']['periodos']
        for k2, (u, (cons, _), turno, cambio) in enumerate(periodos):
            fin_periodo = periodos[k2 + 1][3] - timedelta(days=1) if k2 + 1 < len(periodos) else None
            ini = max(desde, cambio or desde)
            fin = min(x for x in (fin_periodo, hasta) if x) if (fin_periodo or hasta) else None
            if fin is not None and fin < ini:
                continue
            adscripciones[p].append([0, p, cons, turno, ini, fin])

    def adscrito(p, d):
        """UMF y (consultorio, plaza del médico de su turno) de p ese día."""
        periodos = personas[p]['hogar']['periodos']
        u, (cid, pl), turno, _ = next((x for x in reversed(periodos) if x[3] is None or d >= x[3]), periodos[0])
        return u, (cid, G.vespertino[cid] if turno == 'vespertino' else pl)

    # ------------------------------------------------------------------ citas
    citas, agenda = [], set()
    dia_consulta = set()                                        # (persona, día) con consulta: una al día
    primera_mf = {}                                             # persona -> su primera consulta atendida de medicina familiar
    episodios = defaultdict(list)                               # asegurado -> [[inicio, fin, ramo]]

    def agendar(p, medico, d, todo_el_dia=False, hora=None, hasta=20):
        """La primera hora libre de médico y paciente dentro del turno del médico (las consultas, de 8 a 20 h; la
        Atención Médica Continua en día inhábil, de 8 a 14 h)."""
        horas = [h for h in HORAS_TURNO[G.turno_de[medico]] if todo_el_dia or 8 <= h < hasta]
        if hora not in horas:                                   # más carga a primera hora de la jornada
            hora = R.choices(horas, [max(0.8, 3 - 0.2 * (h - 8)) if 8 <= h <= 20 else 1 for h in horas])[0]
        t = datetime(d.year, d.month, d.day, hora, R.choice([0, 15, 30, 45]))
        while t.date() == d and t.hour in horas:
            if (medico, t) not in agenda and (p, t) not in agenda:
                agenda.add((medico, t))
                agenda.add((p, t))
                return t
            t += timedelta(minutes=15)
        return None

    citas_p = defaultdict(list)                                 # persona -> sus citas, en el orden en que se crean

    def con_embarazo(p, d):
        """¿Tiene la persona, antes del día d, una consulta atendida con diagnóstico de embarazo o control prenatal?"""
        return any(c['estado'] == 'atendida' and d - timedelta(days=280) <= c['fh'].date() < d and c.get('dx')
                   and re.match(r'O(09|[1-7]\d|8[0-4])|Z3[2-6]', c['dx']) for c in citas_p[p])

    def nueva_cita(p, u, area, cons, medico, fh, tipo, estado_c, clin):
        c = dict(p=p, u=u, area=area, cons=cons, medico=medico, fh=fh, tipo=tipo, estado=estado_c, **clin)
        if tipo in ('medicina_familiar', 'especialidad'):
            dia_consulta.add((p, fh.date()))
        if tipo == 'medicina_familiar' and estado_c == 'atendida':
            primera_mf[p] = min(primera_mf.get(p, fh), fh)
        citas.append(c)
        citas_p[p].append(c)
        return c

    def medico_de(u, area, d, hora=None):
        """Consultorio y médico que atiende ese día; con hora, uno de un turno que atienda a esa hora (si lo hay)."""
        def del_turno(plazas, pl_de):
            return [x for x in plazas if hora in HORAS_TURNO[G.turno_de[pl_de(x)[0][2]]]] if hora is not None else plazas
        if G.consultorios.get((u, area)):
            opciones = G.consultorios[(u, area)]
            cid, pl = R.choice(del_turno(opciones, lambda x: x[1]) or opciones)
            return cid, quien(pl, d)
        return None, quien(R.choice(del_turno(G.plazas_medico[u], lambda x: x) or G.plazas_medico[u]), d)

    def dia_habil(d, ini, fin):
        """d si es día hábil; si no, otro día al azar de [ini, fin] (así los días pesan lo mismo: mover el fin de semana
        y los festivos al día anterior o al siguiente los duplicaría); None si no lo encuentra."""
        for _ in range(8):
            if es_habil(d):
                return d
            d = fecha_entre(ini, fin)
        return None

    def permitida(area, sexo, e):
        regla = G.area_regla.get(area)
        return regla is None or (regla[0] <= e <= regla[1] and regla[2] in (None, sexo))

    def consulta(p, d):
        """Medicina familiar en su UMF o, a veces, especialidad en un hospital de su estado (según el diagnóstico)."""
        info = personas[p]
        e = edad(info['nac'], d)
        clin = clinica(info, d, 'consulta')
        if R.random() < 0.18 and clin['plan'] != 'nino' and p in primera_mf and primera_mf[p].date() < d:
            zona_h = G.ref.get((adscrito(p, d)[0], 'urg'))
            if altas and R.random() < 0.15:
                u2 = R.choice(altas)
            elif zona_h and zona_h in G.especialidades:         # C2: hospital de zona de su UMF; 5 % al siguiente más cercano
                u2 = G.ref[(adscrito(p, d)[0], 'urg2')] if R.random() < 0.05 else zona_h
            else:
                u2 = R.choice(hospitales)
            ops = [a for a in G.especialidades[u2] if permitida(a, info['sexo'], e)]
            if ops:
                prefer = [a for a in ((14,) if e < 16 else G.area_esp.get(clin['cat'], (12,))) if a in ops]
                area = prefer[0] if prefer and R.random() < 0.8 else R.choice(ops)
                return ('especialidad', u2, area, *medico_de(u2, area, d), clin)
        u, (cid, pl) = adscrito(p, d)
        return ('medicina_familiar', u, 1, cid, quien(pl, d), clin)

    def urgencia_en(p, d, todo_el_dia=True, hora=None, clin=None):
        u0, _ = adscrito(p, d)
        u = (G.ref[(u0, 'urg2')] if R.random() < 0.04 else G.ref[(u0, 'urg')]) if G.ref.get((u0, 'urg')) else R.choice(hospitales)
        area = 10 if edad(personas[p]['nac'], d) < 15 and 10 in areas[u] else 9
        if hora is None and todo_el_dia:                        # de noche y, sobre todo, en fin de semana
            hora = R.choices(range(24), [(1.0 if 8 <= h < 22 else 0.6) * (2.2 if d.weekday() >= 5 and (h >= 22 or h < 6) else 1)
                                         for h in range(24)])[0]
        cid, medico = medico_de(u, area, d, hora)
        fh = agendar(p, medico, d, todo_el_dia, hora)
        if fh:
            return nueva_cita(p, u, area, cid, medico, fh, 'urgencia', 'atendida', clin or clinica(personas[p], d, 'urgencia'))
        return None

    def consulta_de_fin_de_semana(p, d):
        """Un padecimiento agudo en día inhábil (los controles siguen entre semana): en la Atención Médica Continua de su
        UMF, de 8 a 14 h, o, si no la tiene, en urgencias de su hospital de referencia."""
        info = personas[p]
        for _ in range(8):
            clin = clinica(info, d, 'consulta')
            if clin['plan'] is None and clin['cat'] != 'Factores que influyen':
                break
        else:
            return None
        u0, _ = adscrito(p, d)
        ua = G.ref[(u0, 'amc')]
        if ua is None:
            return None
        if ua == u0 and G.consultorios.get((ua, 8)):
            cid, medico = medico_de(ua, 8, d)
            fh = agendar(p, medico, d, hasta=14)
            c = fh and nueva_cita(p, ua, 8, cid, medico, fh, 'urgencia', 'atendida', clin)
            if c:
                c['amc'] = True
            return c
        u = ua
        area = 10 if edad(info['nac'], d) < 15 and 10 in areas[u] else 9
        cid, medico = medico_de(u, area, d, 8)
        fh = agendar(p, medico, d, True, R.randrange(8, 14))
        return fh and nueva_cita(p, u, area, cid, medico, fh, 'urgencia', 'atendida', clin)

    def incapacitar(c):
        p, d = c['p'], c['fh'].date()
        if calidad.get(p) not in ('OR', 'VO') or not 18 <= edad(personas[p]['nac'], d) <= 65 or not vigentes(p, d):
            return
        if all(a[3] in G.sin_incapacidad for a in vigentes(p, d)):
            return                                              # D4: solo con un empleo vigente
        if personas[p].get('x6') == 'madre':
            return                                              # su maternidad se arma después, en casos_x6()

        def choca(ini, dias, propio=None):
            fin = ini + timedelta(days=dias - 1)
            return any(x is not propio and x[0] <= fin and ini <= x[1] for x in episodios[p])

        previo = max((x for x in episodios[p] if x[1] < d), key=lambda x: x[1], default=None)
        recaida = previo and previo[2] == 'RT' and 15 <= (d - previo[1]).days <= 180 and R.random() < 0.2
        if not recaida and R.random() > P_INCAPACIDAD:
            return
        obligatoria = any(a[3] in G.obligatorias for a in vigentes(p, d))
        if recaida:
            tipo, ramo = 'REC', 'RT'                            # reagudización de un riesgo de trabajo dado de alta
        elif personas[p]['sexo'] == 'M' and edad(personas[p]['nac'], d) <= 45 and con_embarazo(p, d) and R.random() < 0.7:
            tipo, ramo = 'INI', 'MAT'
        elif obligatoria and R.random() < 0.058:
            tipo, ramo = 'INI', 'RT'                            # riesgo de trabajo: solo régimen obligatorio
        else:
            tipo, ramo = 'INI', 'EG'
        if ramo == 'EG' and G.re_sin_incapacidad.match(c['dx']):
            return
        # días con cola larga: lognormal (EG: mediana 4; RT: mediana 14); maternidad: 84 días, 42 antes y 42 después del parto
        dias = (42 if ramo == 'MAT' else min(120, max(7, round(R.lognormvariate(2.6, 0.7)))) if ramo == 'RT'
                else min(90, max(1, round(R.lognormvariate(1.4, 0.9)))))
        # inicio el mismo día casi siempre; a veces posterior (hasta 3 días) o retroactivo (hasta 3 días)
        desfase = R.choices([0, -1, -2, -3, 1, 2, 3], [90, 3, 2, 1, 2, 1, 1])[0]
        if desfase and not vigentes(p, d + timedelta(days=desfase)):
            desfase = 0
        ini = d + timedelta(days=desfase)
        if choca(ini, dias) or (personas[p]['muerte'] and d + timedelta(days=dias) >= personas[p]['muerte']):
            return
        e = edad(personas[p]['nac'], d)
        if ramo == 'RT':                                        # el diagnóstico es la lesión del accidente
            c.update(con_sintomas(R.choice(dx_de('Traumatismos', personas[p]['sexo'], e) or G.dx_trauma), personas[p], d,
                                  'consulta'))
            c['plan'] = 'trabajo'
        elif ramo == 'MAT' and G.dx_prenatal:
            c.update(con_sintomas(R.choice(G.dx_prenatal), personas[p], d, 'consulta', 'prenatal'))
        c['incap'] = (tipo, ramo, ini, dias)
        inicial = previo[3] if recaida else c                   # la recaída continúa la serie de su riesgo de trabajo
        if recaida:
            c['inicial'] = inicial
        episodio = [ini, ini + timedelta(days=dias - 1), ramo, inicial]
        episodios[p].append(episodio)
        seguir = ramo == 'MAT'                                  # maternidad: la segunda mitad (42 días) es la subsecuente
        while seguir or (ramo != 'MAT' and R.random() < 0.3):
            seguir = False               # subsecuente: seguimiento al día siguiente del fin
            dia = episodio[1] + timedelta(days=1)
            dias = 42 if ramo == 'MAT' else R.randrange(7, 31) if ramo == 'RT' else R.choice([3, 5, 7, 14, 14, 21, 30])
            lo, hi = G.edad_dx[c['dx']]
            if (dia >= HOY or dia <= d or not es_habil(dia) or (p, dia) in dia_consulta or not cubierto(p, dia) or not vigentes(p, dia)
                    or choca(dia, dias, episodio)
                    or not lo <= edad(personas[p]['nac'], dia) <= hi
                    or (personas[p]['muerte'] and dia + timedelta(days=dias) >= personas[p]['muerte'] - timedelta(days=15))):
                break
            u, (cid, pl) = adscrito(p, dia)
            medico = quien(pl, dia)
            fh = agendar(p, medico, dia, hora=R.randrange(8, 12))
            if fh is None:
                break
            clin = dict(c, motivo='Seguimiento de incapacidad temporal')
            clin = {k2: clin[k2] for k2 in ('dx', 'cat', 'motivo', 'sint', 'plan', 'grav')}
            s = nueva_cita(p, u, 1, cid, medico, fh, 'medicina_familiar', 'atendida', clin)
            s['incap'] = ('SUB', ramo, dia, dias)
            s['inicial'] = inicial
            episodio[1] = dia + timedelta(days=dias - 1)

    def causa_de_muerte(info, d):
        e = edad(info['nac'], d)
        ops = [i for i in G.dx_mortales if apto_dx(i, info['sexo'], e) and compatible(info, i)]
        propios = [i for i in ops if any(x[0] == G.padec_de_dx.get(i) for x in info['cronicos'])]
        dx = R.choice(propios if propios and R.random() < 0.6 else ops)
        registrar_dx(info, dx, d)
        return con_sintomas(dx, info, d, 'urgencia')

    def tasa(e, sexo):
        """Consultas al año por edad (antes de ESCALA_CITAS)."""
        return (8 if e < 1 else 4 if e < 5 else 1.5 if e < 15 else (2.2 if sexo == 'M' else 1.4) if e < 45
                else 3 if e < 65 else 4.5)

    terminal = {}                                               # persona -> 'urgencia' | 'hospital'
    for p, info in personas.items():
        d_muerte = info['muerte']
        tope = HOY - timedelta(days=1)
        if d_muerte:
            tope = min(tope, d_muerte - timedelta(days=1))
            if R.random() < 0.95 and d_muerte - timedelta(days=15) >= INICIO and cubierto(p, d_muerte - timedelta(days=14)):
                terminal[p] = R.choice(['urgencia', 'hospital', 'hospital', 'hospital'])
                tope = d_muerte - timedelta(days=15)            # nada más en sus últimas dos semanas
        # perfil oculto: decide cuántas citas tiene (binomial negativa: gamma-Poisson); el 20 % que más consulta genera la mayoría
        ncr = len(info['cronicos'])
        perfil = ('multimorbido' if ncr >= 3 else 'cronico' if ncr >= 1 else
                  'embarazo' if info['sexo'] == 'M' and 18 <= edad(info['nac'], HOY) <= 40 and R.random() < 0.04 else
                  R.choices(['sano', 'agudo', 'frecuentador'], [60, 36, 4])[0])
        info['perfil'] = perfil
        dias = []                                               # (día, inicio y fin de su año), para atenderlos en orden
        for a, b in cobertura[p]:
            a, b = max(a, INICIO, info['nac'] + timedelta(days=1)), min(b, tope)
            for anio in range(a.year, b.year + 1) if a <= b else ():
                ini, fin = max(a, date(anio, 1, 1)), min(b, date(anio, 12, 31))
                medio = ini + (fin - ini) / 2
                e_ = edad(info['nac'], medio)
                media = MEDIA_CITAS[perfil] * (min(2.5, max(0.5, tasa(e_, info['sexo']) / 3)) if perfil in ('sano', 'agudo') else 1)
                n = poisson(R.gammavariate(DISPERSION, media / DISPERSION) * ((fin - ini).days + 1) / 365.25)
                dias += [(fecha_estacional(ini, fin), ini, fin) for _ in range(n)]
        for d, ini, fin in sorted(dias):
            if R.random() < 0.15:
                c = urgencia_en(p, d)
            elif not es_habil(d) and R.random() < P_FIN_DE_SEMANA:
                c = consulta_de_fin_de_semana(p, d)
            else:
                d = dia_habil(d, ini, fin)
                if d is None or (p, d) in dia_consulta:           # ya tiene consulta ese día
                    continue
                tipo, u, area, cid, medico, clin = consulta(p, d)
                fh = agendar(p, medico, d)
                c = fh and nueva_cita(p, u, area, cid, medico, fh, tipo,
                                      R.choices(['atendida', 'cancelada', 'no_asistio'], [72, 9, 19])[0], clin)
            if c and c['estado'] == 'atendida':
                incapacitar(c)
        if p in terminal:                                       # último episodio: urgencias o urgencias + hospital
            llegada = d_muerte - timedelta(days=1 if terminal[p] == 'urgencia' else R.randrange(2, 13))
            c = None
            if cubierto(p, llegada):
                clin = causa_de_muerte(info, llegada)
                c = (urgencia_en(p, llegada, hora=R.randrange(16, 23), clin=clin) if terminal[p] == 'urgencia'
                     else urgencia_en(p, llegada, clin=clin))
            if c:
                c['terminal'] = terminal[p]
            else:
                del terminal[p]
        if not d_muerte and cubierto(p, HOY) and R.random() < 0.22:  # una cita programada a futuro
            d = dia_habil(fecha_entre(HOY, HOY + timedelta(days=HORIZONTE)), HOY, HOY + timedelta(days=HORIZONTE))
            if d is not None and cubierto(p, d):                # con derecho ese día: la 32 vence, el HIJO cumple 16, el HEST 25…
                tipo, u, area, cid, medico, clin = consulta(p, d)
                fh = agendar(p, medico, d)
                if fh:
                    nueva_cita(p, u, area, cid, medico, fh, tipo, 'programada', clin)
    def disponible(p, d):
        """Día hábil en que la persona tiene derecho, empleo vigente con subsidio (D4) y ninguna otra consulta."""
        v = vigentes(p, d)
        return (es_habil(d) and d < HOY and cubierto(p, d) and v and any(a[3] not in G.sin_incapacidad for a in v)
                and (p, d) not in dia_consulta)

    def planear(p, d0, largos):
        """[(inicio, días)] de una serie sin huecos: cada subsecuente empieza el día siguiente al fin de la anterior, que se
        alarga hasta que ese día sea hábil. None si algún inicio no se puede."""
        plan, ini = [], d0
        for k_, dias in enumerate(largos):
            if k_ < len(largos) - 1:
                while not es_habil(ini + timedelta(days=dias)):
                    dias += 1
            if not disponible(p, ini) or any(x[0] <= ini + timedelta(days=dias - 1) and ini <= x[1] for x in episodios[p]):
                return None
            plan.append((ini, dias))
            ini += timedelta(days=dias)
        return plan

    def serie(p, ramo, plan, clin, tipo0='INI', inicial=None):
        """Las citas de una serie de incapacidad: la primera expide la inicial (o la recaída) y las demás, subsecuentes."""
        citas_s = []
        for k_, (ini, dias) in enumerate(plan):
            u, (cid, pl) = adscrito(p, ini)
            medico = quien(pl, ini)
            fh = agendar(p, medico, ini, hora=R.randrange(8, 12))
            if fh is None:
                return citas_s
            c = nueva_cita(p, u, 1, cid, medico, fh, 'medicina_familiar', 'atendida',
                           clin if k_ == 0 else dict(clin, motivo='Seguimiento de incapacidad temporal'))
            c['incap'] = (tipo0 if k_ == 0 else 'SUB', ramo, ini, dias)
            if k_ == 0 and tipo0 == 'REC':
                c['inicial'] = inicial
            elif k_ > 0:
                c['inicial'] = citas_s[0]
            citas_s.append(c)
            episodios[p].append([ini, ini + timedelta(days=dias - 1), ramo, citas_s[0] if tipo0 == 'INI' else inicial])
        return citas_s

    def casos_incapacidad(p15):
        """X15: incapacidad por enfermedad general con subsecuentes en el paciente de X11. X18: la serie de riesgo de trabajo más
        larga (inicial, 10 subsecuentes, alta y recaída meses después)."""
        info = personas[p15]
        for mes in range(6, 10):
            plan = planear(p15, date(2026, mes, 14), [7, 14, 21])
            if plan:
                for _ in range(20):
                    clin = clinica(info, plan[0][0], 'consulta')
                    if clin['plan'] is None and not G.re_sin_incapacidad.match(clin['dx']) and clin['cat'] != 'Factores que influyen':
                        break
                serie(p15, 'EG', plan, clin)
                break
        for x in sorted(personas):
            i = personas[x]
            if x == p15 or i['muerte'] or calidad.get(x) != 'OR' or i.get('x6') or not 25 <= edad(i['nac'], date(2026, 1, 12)) <= 55:
                continue
            if not any(a[3] in G.obligatorias for a in vigentes(x, date(2026, 1, 12))):
                continue
            plan = planear(x, date(2026, 1, 12), [14] + [10] * 10)
            if not plan:
                continue
            fin = plan[-1][0] + timedelta(days=plan[-1][1] - 1)
            rec = planear(x, plan[-1][0] + timedelta(days=plan[-1][1] + 100), [21])
            if not rec:
                continue
            e = edad(i['nac'], plan[0][0])
            dx = [d for d in (dx_de('Traumatismos', i['sexo'], e) or G.dx_trauma) if all(
                G.edad_dx[G.dx[d][0]][0] <= edad(i['nac'], f) <= G.edad_dx[G.dx[d][0]][1] for f in (plan[0][0], rec[0][0]))]
            if not dx:
                continue
            clin = con_sintomas(R.choice(dx), i, plan[0][0], 'consulta')
            clin['plan'] = 'trabajo'
            cs = serie(x, 'RT', plan, clin)
            if len(cs) == len(plan):
                serie(x, 'RT', rec, clin, 'REC', cs[0])
                break

    def casos_x6():
        """X6: la cadena del embarazo de la madre del bebé registrado: control prenatal (6 consultas con su diagnóstico),
        parto en el hospital (urgencias con ingreso), incapacidad por maternidad de 84 días (42 + 42) que empieza en la última
        consulta prenatal y sigue en la revisión posparto, y los controles del niño sano del bebé."""
        madres = [x for x, i in personas.items() if i.get('x6') == 'madre']
        if not madres:
            return
        m = madres[0]
        info, bebe = personas[m], personas[m]['x6_hijo']
        d0 = date(2026, 7, 20)                                  # lunes: 42 días antes del parto y de la revisión posparto
        parto = d0 + timedelta(days=40)
        prenatales = []
        for k_ in (105, 84, 63, 42, 21):                        # el primer día disponible desde cada fecha objetivo
            d = d0 - timedelta(days=k_)
            while d < d0 - timedelta(days=k_ - 5) and not disponible(m, d):
                d += timedelta(days=1)
            prenatales.append(d)
        dx_pre = [i for i in G.dx_prenatal if apto_dx(i, 'M', edad(info['nac'], d0))]
        dx_pos = [i for i, d in enumerate(G.dx) if d[2].startswith('Z39.2')]
        dx_parto = [i for i, d in enumerate(G.dx) if d[2].startswith('O80')]
        if not (dx_pre and dx_pos and dx_parto) or not all(disponible(m, d) for d in prenatales + [d0, d0 + timedelta(days=42)]):
            return
        for d in prenatales:                                    # 5 consultas de control prenatal antes de la incapacidad
            dx = R.choice(dx_pre)
            registrar_dx(info, dx, d)
            u, (cid, pl) = adscrito(m, d)
            medico = quien(pl, d)
            fh = agendar(m, medico, d, hora=R.randrange(8, 12))
            if fh:
                nueva_cita(m, u, 1, cid, medico, fh, 'medicina_familiar', 'atendida', con_sintomas(dx, info, d, 'consulta', 'prenatal'))
        dx = R.choice(dx_pre)
        registrar_dx(info, dx, d0)
        serie(m, 'MAT', [(d0, 42), (d0 + timedelta(days=42), 42)], con_sintomas(dx, info, d0, 'consulta', 'prenatal'))
        for c in citas_de_p[m] + [c for c in citas if c['p'] == m]:
            if c['fh'].date() == d0 + timedelta(days=42) and c.get('incap'):
                dxp = dx_pos[0]
                registrar_dx(info, dxp, c['fh'].date())
                c.update({k2: v for k2, v in con_sintomas(dxp, info, c['fh'].date(), 'consulta').items() if k2 in ('dx', 'cat', 'sint', 'grav')})
                c['plan'] = None
        dxp = dx_parto[0]                                       # el parto: urgencias que termina en hospitalización
        registrar_dx(info, dxp, parto)
        c = urgencia_en(m, parto, hora=R.randrange(2, 7), clin=con_sintomas(dxp, info, parto, 'urgencia'))
        if c:
            c['x6'] = 'parto'
        for d in (date(2026, 10, 5), date(2026, 11, 9)):        # control del niño sano
            while not es_habil(d):
                d += timedelta(days=1)
            if cubierto(bebe, d) and G.dx_nino_sano:
                u, (cid, pl) = adscrito(bebe, d)
                medico = quien(pl, d)
                fh = agendar(bebe, medico, d, hora=R.randrange(8, 12))
                if fh:
                    registrar_dx(personas[bebe], G.dx_nino_sano[0], d)
                    nueva_cita(bebe, u, 1, cid, medico, fh, 'medicina_familiar', 'atendida',
                               con_sintomas(G.dx_nino_sano[0], personas[bebe], d, 'consulta', 'nino'))

    def casos_fijos():
        """X11 (el paciente con 5 crónicos y todos los estatus y tipos de cita), X13 (sus recetas extremas), X16 (urgencia
        extrema hasta la defunción) y X17 (azul sin Glasgow, triage en curso al corte, defunción en urgencias)."""
        if k != 0:
            return
        vivos = [x for x, i in personas.items() if not i['muerte'] and calidad.get(x) == 'OR' and edad(i['nac'], HOY) >= 18
                 and cubierto(x, date(2026, 1, 15)) and cubierto(x, HOY - timedelta(days=1))]
        if vivos:
            p = min(vivos, key=lambda x: (abs(edad(personas[x]['nac'], HOY) - 58), x))
            info = personas[p]
            por_nombre = {x[0]: i for i, x in enumerate(G.padec)}
            idxs = [por_nombre[n] for n in ('Diabetes mellitus tipo 2', 'Hipertensión arterial sistémica', 'Dislipidemia',
                                            'Enfermedad renal crónica', 'Cardiopatía isquémica')]
            info['cronicos'] = [(i, date(2025, 1, 1)) for i in idxs]
            for i in idxs:
                info['claves'].update(G.padec_prefijos[i])

            def habil(d):
                while not es_habil(d):
                    d += timedelta(days=1)
                return d
            e = edad(info['nac'], date(2026, 6, 1))
            for m in range(1, 12):                              # controles mensuales
                d = habil(date(2026, m, 8))
                k_ = idxs[m % 5]
                ops = [i for i in G.padec[k_][1] if apto_dx(i, info['sexo'], edad(info['nac'], d))]
                if not ops or (p, d) in dia_consulta:
                    continue
                dx = info.setdefault('dx_control', {}).setdefault(k_, ops[0])
                registrar_dx(info, dx, d)
                u, (cid, pl) = adscrito(p, d)
                medico = quien(pl, d)
                fh = agendar(p, medico, d)
                c = fh and nueva_cita(p, u, 1, cid, medico, fh, 'medicina_familiar', 'atendida', con_sintomas(dx, info, d, 'consulta', 'cronico'))
                if c and m in (2, 3):
                    c['x13'] = 'ocho' if m == 2 else 'vence'
                if c and m == 4:
                    c['x14'] = True                             # X14: dos solicitudes en esta cita
            d = habil(date(2026, 4, 20))                        # interconsulta de especialidad
            u2 = R.choice(hospitales)
            ops = [a for a in G.especialidades[u2] if permitida(a, info['sexo'], e)]
            if ops:
                cid, medico = medico_de(u2, ops[0], d)
                fh = agendar(p, medico, d)
                if fh:
                    nueva_cita(p, u2, ops[0], cid, medico, fh, 'especialidad', 'atendida', clinica(info, d, 'consulta'))
            for n_, color in enumerate(COLORES):                # una urgencia de cada color
                c = urgencia_en(p, date(2026, 5 + n_, 14), clin=clinica(info, date(2026, 5 + n_, 14), 'urgencia'))
                if c:
                    c['color_forzado'] = color
                    if color == 'azul':
                        c['x17'] = 'sin_glasgow'
            d = date(2026, 10, 3)                               # Atención Médica Continua en sábado
            consulta_de_fin_de_semana(p, d) or urgencia_en(p, d, clin=clinica(info, d, 'urgencia'))
            for estado_c, d in (('cancelada', habil(date(2026, 10, 12))), ('no_asistio', habil(date(2026, 10, 19))),
                                ('programada', habil(HOY + timedelta(days=10)))):
                while (p, d) in dia_consulta:                   # una consulta al día: si ya tiene otra, el caso pasa al siguiente día hábil
                    d = habil(d + timedelta(days=1))
                tipo, u, area, cid, medico, clin = consulta(p, d)
                fh = agendar(p, medico, d)
                if fh:
                    nueva_cita(p, u, area, cid, medico, fh, tipo, estado_c, clin)
            d = HOY - timedelta(days=1)                         # en atención al corte (triage en curso)
            c = urgencia_en(p, d, hora=23, clin=clinica(info, d, 'urgencia'))
            if c:
                c['x17'] = 'en_curso'
        if vivos:
            casos_incapacidad(p)
        for q in sorted(terminal):                              # X16: la defunción tras hospitalización que ya existe
            if terminal[q] == 'hospital':
                for c in citas_de_p[q]:
                    if c.get('terminal'):
                        c['x16'] = True
                break

    citas_de_p = defaultdict(list)
    for c in citas:
        citas_de_p[c['p']].append(c)
    casos_fijos()
    casos_x6()

    def casos_x12():
        """X12: una urgencia con hospitalización de 18 a 30 días (3 camas y los 3 roles de médico) y, de 3 a 20 días después
        del egreso, una segunda urgencia con ingreso de la misma persona (reingreso antes de 30 días)."""
        if 'X12' not in G.casos_estado.get(estado, ()):
            return
        con_cama = set(hospitales) | set(altas)
        for c1 in sorted((c for c in citas if c['tipo'] == 'urgencia' and c['estado'] == 'atendida' and c['u'] in con_cama
                          and not c.get('amc') and not c.get('terminal') and not c.get('x6') and not c.get('x16')
                          and datetime(2026, 1, 15) <= c['fh'] <= AHORA - timedelta(days=100)
                          and not personas[c['p']]['muerte']), key=lambda c: (c['fh'], c['p'])):
            q = c1['p']
            dias = R.uniform(18, 30)
            fin = c1['fh'] + timedelta(days=dias)
            if any(x is not c1 and c1['fh'] < x['fh'] <= fin + timedelta(days=70) for x in citas_de_p[q]):
                continue
            c2 = urgencia_en(q, (fin + timedelta(days=R.randrange(3, 21))).date())
            if c2:
                c1['x12'], c2['x12'] = dias, 'reingreso'
                citas_de_p[q].append(c2)
                return

    casos_x12()
    agenda = None

    citas.sort(key=lambda c: (c['fh'], c['p']))
    citas_de = defaultdict(list)
    for i, c in enumerate(citas, 1):
        c['id'] = i
        citas_de[c['p']].append(c)

    # ------------------------------------------------------------------ urgencias y triage
    def glasgow(lo, hi):
        total, partes = R.randint(lo, hi), [4, 5, 6]
        while sum(partes) > total:
            k3 = R.choice([i for i in range(3) if partes[i] > 1])
            partes[k3] -= 1
        return tuple(partes)

    def rango(rs, decimales=0):
        a, b = R.choice(rs)
        return round(R.uniform(a, b), decimales) if decimales else R.randint(int(a), int(b))

    # ------------------------------------------------------------------ complexión (la misma en todas las visitas)
    # Obesidad: un solo grado por persona; sus diagnósticos E66 y su peso lo respetan.
    obesidad = {i for i, x in enumerate(G.padec) if x[0] == 'Obesidad'}
    for p, info in personas.items():
        info['factor_talla'] = 1 + 0.035 * min(max(R.gauss(0, 1), -2), 2)
        info['pos_imc'] = R.random()                            # lugar de la persona dentro de su rango de IMC
        info['imc_adulto'], info['obeso'] = (19, 29.5), False
        con_e66 = [c for c in citas_de[p] if c['dx'].startswith('E66')]
        cronico = any(i in obesidad for i, _ in info['cronicos'])
        if not (cronico or con_e66):
            continue
        ops = [x for x in G.dx_obesidad if not (cronico and G.dx[x[0]][2] == 'E66.9')]
        grado, rango_imc, _ = R.choices(ops, [x[2] for x in ops])[0]
        info['imc_adulto'], info['obeso'] = rango_imc, True
        # de niño, el peso sube un año antes de que la obesidad se diagnostique (inicio del padecimiento o primera E66)
        inicios = [d for i, d in info['cronicos'] if i in obesidad] + [c['fh'].date() for c in con_e66]
        info['obeso_desde'] = (min(inicios) - info['nac']).days / 365.25 - 1
        for c in con_e66:
            c['dx'] = G.dx[grado][0]
            if c['motivo'].startswith('Control: '):
                c['motivo'] = f'Control: {G.dx[grado][6]}'

    def imc_menor(info, t):
        """Rango de IMC de un menor según la OMS (imc_menores.csv): con obesidad (desde un año antes de diagnosticarla),
        de +2 DE (más un margen para la variación de cada medición) a +3 DE; sin ella, de -1 DE a +1 DE. Entre dos
        cumpleaños se interpola."""
        tabla = G.imc_menores[info['sexo']]
        a = min(int(t), max(tabla) - 1)
        f = min(max(t - a, 0.0), 1.0)
        fila = {k: tabla[a][k] + (tabla[a + 1][k] - tabla[a][k]) * f
                for k in ('imc_menos1de', 'imc_mas1de', 'imc_mas2de', 'imc_mas3de')}
        if info['obeso'] and t >= info['obeso_desde']:
            return fila['imc_mas2de'] + 0.7, fila['imc_mas3de']
        return fila['imc_menos1de'], fila['imc_mas1de']

    def tallas(p, cuando):
        """Peso y talla: crecen con la edad; ya adulto, la talla no cambia (salvo un poco en la vejez)."""
        info = personas[p]
        t = (cuando - info['nac']).days / 365.25
        puntos = G.crecimiento[info['sexo']]
        cm = puntos[-1][1] - min(4.0, max(0.0, t - 65) * 0.2)
        for (a, x), (b, y) in zip(puntos, puntos[1:]):
            if t < b:
                cm = x + (y - x) * max(0.0, t - a) / (b - a)
                break
        talla = round(cm * info['factor_talla'] / 100, 2)
        adulto = min(max((t - 12) / 8, 0), 1)                   # 0 hasta los 12 años, 1 desde los 20
        menor = imc_menor(info, t) if t >= 5 else (15, 19)       # la obesidad se diagnostica desde los 6 años
        lo, hi = (m + (a - m) * adulto for m, a in zip(menor, info['imc_adulto']))
        imc = lo + (hi - lo) * info['pos_imc'] + R.uniform(-0.6, 0.6)
        return round(imc * talla ** 2, 2), talla

    def respiracion(e, grave=False):
        s = signos_de(e)                                        # menores: signos_vitales.csv; adultos: 12 a 20
        lo, hi = (s['fr_min'], s['fr_max']) if s else (12, 20)
        return R.randint(hi, hi + 14) if grave and R.random() < 0.5 else R.randint(lo, hi)

    def registrar_signos(cita_id, cuando, v):
        filas['signos_vitales'].append((len(filas['signos_vitales']) + 1, cita_id, cuando, v['peso'], v['talla'], v['pas'],
                                        v['pad'], v['temp'], v['fc'], v['fr'], v['glu'], v['sat']))

    def glasgow_dx(color, cie):
        """Glasgow del color (triage_colores.csv) y del diagnóstico: bajo en trauma craneal, EVC e intoxicación."""
        lo, hi = G.triage[color]['glasgow']
        neuro = bool(re.match(r'S0[0-9]|I6[0-9]|T3[6-9]|T[45][0-9]|G4[0-9]|R40', cie))
        if color in ('amarillo', 'verde', 'azul') and R.random() < P_TRIAGE_SIN_GLASGOW:
            return (None, None, None)
        if color in ('verde', 'azul') or neuro:                 # verde y azul, 15; con lesión neurológica, todo el rango del color
            return glasgow(lo, hi)
        total = R.choices(range(lo, hi + 1), [1 + 3 * (t - lo) for t in range(lo, hi + 1)])[0]   # sin lesión neurológica, hacia lo alto
        return glasgow(total, total)

    def por_dx(v, cie, e, urgencia, diabetico=False):
        """Colas ligadas al diagnóstico: crisis hipertensiva, fiebre, hipo e hiperglucemia, desaturación."""
        r = R.random()
        if re.match(r'I1[0-6]', cie) and e >= 18 and r < (0.15 if urgencia else 0.02):
            v['pas'] = R.randint(180, 240)
            v['pad'] = min(200, max(R.randint(110, 140), 30), v['pas'] - 30)
        if (diabetico or re.match(r'E1[0-4]', cie)) and v.get('glu') is not None:
            q = R.random()
            if q < 0.03:
                v['glu'] = R.randint(38, 53)
            elif q < 0.09:
                v['glu'] = R.randint(250, 400) if q < 0.065 else R.randint(401, 650)
        if re.match(r'J|A0|B3|N39|H66|R50', cie) and R.random() < (0.25 if urgencia else 0.08):
            v['temp'] = round(R.uniform(40.0, 40.9) if R.random() < 0.06 else R.uniform(38.2, 39.9), 1)
            v['fc'] = max(v['fc'], min(250, R.randint(95, 125)))
        if re.match(r'J1[2-8]|J44|J96', cie) and v.get('sat') is not None and R.random() < (0.6 if urgencia else 0.15):
            v['sat'] = R.randint(70, 84) if R.random() < 0.4 else R.randint(85, 92)
        return v

    def vitales_triage(p, cuando, color, cie=''):
        """Uno o dos signos en el rango que define el color (triage_niveles.csv); el resto, normales."""
        normal, propio = G.triage['azul'], G.triage[color]
        clave_ = R.sample(['sat', 'fc', 'pas', 'temp', 'glu'], 1 if color in ('azul', 'verde') else 2)
        v = {k3: (propio if k3 in clave_ else normal)[k3] for k3 in ('sat', 'fc', 'pas', 'temp', 'glu')}
        pas, fc = rango(v['pas']), rango(v['fc'])
        peso, talla = tallas(p, cuando)
        pad = min(200, max(30, pas - R.randint(30, 60)))                   # 200: el tope de la base
        e = edad(personas[p]['nac'], cuando)
        s = signos_de(e)
        if s and e < 12:                                        # los rangos del triage son de adulto: se escalan
            pas = max(50, round(pas * (s['sistolica_min'] + s['sistolica_max']) / 240))   # 50: el mínimo de la base
            fc = min(250, round(fc * (s['fc_min'] + s['fc_max']) / 160))
            pad = round(pas * R.uniform(0.55, 0.7))
        return dict(peso=peso, talla=talla, pas=pas, pad=pad, temp=rango(v['temp'], 1), fc=fc,
                    fr=respiracion(e, color in ('rojo', 'naranja')), glu=rango(v['glu']), sat=rango(v['sat']),
                    glasgow=glasgow_dx(color, cie))

    diabeticos = {i for i, x in enumerate(G.padec) if x[0].startswith('Diabetes')}

    def vitales(p, cuando, cronico=False, c=None):
        peso, talla = tallas(p, cuando)
        s = signos_de(edad(personas[p]['nac'], cuando))
        if s:
            pas = R.randint(s['sistolica_min'], s['sistolica_max'])
            pad = R.randint(s['diastolica_min'], min(s['diastolica_max'], pas - 15))
            fc = R.randint(s['fc_min'], s['fc_max'])
        else:
            pas = R.randrange(95, 150 if cronico else 135)
            pad, fc = R.randrange(60, min(pas - 20, 95)), R.randrange(60, 95)
        cie = c['dx'].split(' ', 1)[0] if c else ''
        diabetico = any(k in diabeticos and d <= cuando for k, d in personas[p]['cronicos']) or bool(re.match(r'E1[0-4]', cie))
        embarazo = bool(c and c['plan'] == 'prenatal') or bool(re.match(r'O|Z3[45]', cie))
        respiratorio = bool(re.match(r'J|R0[5-9]', cie))
        v = dict(peso=peso, talla=talla, pas=pas, pad=pad, fr=respiracion(edad(personas[p]['nac'], cuando)),
                 temp=round(R.uniform(36.0, 37.4), 1), fc=fc,
                 glu=(R.randrange(90, 220) if cronico and R.random() < 0.5 else R.randrange(70, 125)) if diabetico or embarazo else None,
                 sat=R.randrange(94, 101) if respiratorio else None)
        v = por_dx(v, cie, edad(personas[p]['nac'], cuando), False, diabetico)
        if s:                                                   # en consulta, un menor queda dentro de lo normal para su edad:
            v['pas'] = min(max(v['pas'], s['sistolica_min']), s['sistolica_max'])      # las colas extremas son de urgencias
            v['pad'] = min(max(v['pad'], s['diastolica_min']), s['diastolica_max'])
            v['fc'] = min(max(v['fc'], s['fc_min']), s['fc_max'])
        return v

    hosp_candidatas, forzadas = [], set()
    for c in citas:
        if c['tipo'] != 'urgencia':
            continue
        p = c['p']
        color = R.choices(COLORES, G.color_por_gravedad[c['grav']])[0]
        ambulatorio = bool(G.re_ambulatorio.match(c['dx']))
        if ambulatorio and color in ('rojo', 'naranja'):
            color = R.choice(['amarillo', 'verde'])
        if c.get('amc'):                                        # la AMC de una UMF no hospitaliza
            color = R.choice(['verde', 'verde', 'azul'])
        destino = R.choices(['alta_domicilio', 'hospitalizacion', 'traslado', 'alta_voluntaria'],
                            [38, 49, 11, 2] if color in ('rojo', 'naranja') else
                            [78, 0 if ambulatorio or c.get('amc') else 16, 4, 2])[0]
        egreso = c['fh'] + timedelta(hours=R.randrange(2, 11) if not c.get('amc') else R.randrange(1, 3))
        if c.get('terminal') == 'urgencia':                     # fallece en urgencias al día siguiente de llegar
            color, destino = 'rojo', 'defuncion'
            egreso = datetime.combine(personas[p]['muerte'], datetime.min.time()) + timedelta(hours=R.randrange(0, 8))
        elif c.get('terminal') == 'hospital':
            color, destino = R.choice(['rojo', 'naranja']), 'hospitalizacion'
            forzadas.add(c['id'])
        elif egreso > AHORA:                                    # sigue en urgencias a la fecha de corte
            c['estado'], egreso, destino = 'en_atencion', None, None
        if c.get('color_forzado'):
            color = c['color_forzado']
        if c.get('x12'):                                        # X12: la urgencia que interna y la del reingreso
            color, destino = 'amarillo', 'hospitalizacion'
            egreso = c['fh'] + timedelta(hours=6)
        if c.get('x6'):                                         # X6: el parto se atiende en el hospital y la madre se hospitaliza
            color, destino = 'amarillo', 'hospitalizacion'
            egreso = c['fh'] + timedelta(hours=6)
        if c.get('x16'):                                        # X16: rojo, observación de más de 24 h, hospitalización y defunción
            color, egreso = 'rojo', c['fh'] + timedelta(hours=27)
        c['egreso_urg'], c['destino'], c['color'] = egreso, destino, color
        niveles = [color]
        if color in ('amarillo', 'verde') and R.random() < 0.1:  # reclasificación: empeora
            niveles.append('naranja' if color == 'amarillo' else 'amarillo')
        for n, col in enumerate(niveles):
            ini = c['fh'] + timedelta(minutes=5 + n * 40)
            v = por_dx(vitales_triage(p, c['fh'].date(), col, c['dx'].split(' ', 1)[0]), c['dx'].split(' ', 1)[0],
                       edad(personas[p]['nac'], c['fh'].date()), True)
            if c.get('x16'):
                v['glasgow'] = (1, 1, 1)                        # Glasgow 3
            elif c.get('x17') == 'sin_glasgow':
                v['glasgow'] = (None, None, None)
            duracion = int(min(180, max(2, R.lognormvariate(1.9, 0.7))))        # mediana de 7 minutos, cola de hasta 3 horas
            en_curso = c['estado'] == 'en_atencion' and n == len(niveles) - 1 and (c.get('x17') == 'en_curso' or R.random() < 0.5)
            filas['triage'].append((len(filas['triage']) + 1, c['id'], ini, None if en_curso else ini + timedelta(minutes=duracion),
                                    col, *v['glasgow']))
            registrar_signos(c['id'], ini, v)
        if destino == 'hospitalizacion':
            hosp_candidatas.append((c, egreso))
    hospitales_con_cama = set(hospitales) | set(altas)
    for c in citas:
        if (c['tipo'] == 'especialidad' and c['estado'] == 'atendida' and c['u'] in hospitales_con_cama
                and not G.re_ambulatorio.match(c['dx']) and R.random() < 0.45):
            hosp_candidatas.append((c, c['fh'] + timedelta(hours=3)))

    # ------------------------------------------------------------------ hospitalización
    camas = defaultdict(list)                                   # area_unidad -> [[cama, fin de su último uso]]
    numero_cama = defaultdict(int)

    def nueva_cama(au, censable):
        cid = len(filas['cama']) + 1
        numero_cama[au] += 1
        n = numero_cama[au]
        filas['cama'].append([cid, au, f'C-{n:03d}', censable, 'disponible'])
        return cid

    def ocupar(au, ini, fin, excluir=None):
        """Las camas se ocupan en orden de llegada: una cama sirve si su último uso ya terminó."""
        for par in camas[au]:
            if par[0] != excluir and par[1] is not None and par[1] <= ini:
                par[1] = fin
                return par[0]
        cid = nueva_cama(au, True)
        camas[au].append([cid, fin])
        return cid

    def asignar(iid, cama, ini, fin, motivo=None):
        filas['asigna'].append((len(filas['asigna']) + 1, iid, cama, ini, fin, motivo))

    for u in hospitales:                                        # camas de urgencias, no censables
        for _ in range(2 + int(G.pob_hospital.get(u, 0) // 20000)):
            nueva_cama(areas[u][9], False)

    ocupado_paciente = defaultdict(list)

    def libre(intervalos, ini, fin):
        f = fin or datetime.max
        return all(f <= a or ini >= (b or datetime.max) for a, b in intervalos)

    for c, ingreso in sorted(hosp_candidatas, key=lambda x: (x[1], x[0]['id'])):
        u, p = c['u'], c['p']
        x12 = False
        e = edad(personas[p]['nac'], ingreso.date())
        ops = [a for a in AREAS_HOSPITAL if a in areas[u] and permitida(a, personas[p]['sexo'], e)]
        if e < 16 and 14 in ops:
            ops = [14]
        if c['id'] in forzadas:                                 # termina en defunción
            fin = datetime.combine(personas[p]['muerte'], datetime.min.time()) + timedelta(hours=R.randrange(1, 23))
        else:
            # estancia lognormal por diagnóstico: promedio de 4 a 5 días y cola de más de 60 (sepsis, EVC y neumonía, más largas)
            largo = 1.8 if re.match(r'A4[01]|I6[0-4]|J1[2-8]|K65|N17', c['dx']) else 1.0
            dias_e = min(90.0, max(0.5, R.lognormvariate(1.0, 0.95) * largo))
            if c.get('x12') and c['x12'] != 'reingreso':
                dias_e, x12 = c['x12'], True                        # X12: estancia larga, 3 o más camas y los 3 roles de médico
            fin = ingreso + timedelta(days=dias_e)
            if fin >= AHORA:
                fin = None
            muere = personas[p]['muerte']
            if (not ops or ingreso >= AHORA or (muere and (fin or AHORA).date() >= muere) or not libre(ocupado_paciente[p], ingreso, fin)
                    or any(x is not c and ingreso <= x['fh'] <= (fin or AHORA) for x in citas_de[p])):
                if c.get('destino') == 'hospitalizacion':       # no se pudo internar: se va a su casa
                    c['destino'] = 'alta_domicilio'
                continue
        if not ops:
            ops = [a for a in AREAS_HOSPITAL if a in areas[u]]
        prefer = [a for a in G.area_hos.get(c['cat'], (12,)) if a in ops]
        area_h = prefer[0] if prefer and R.random() < 0.8 else R.choice(ops)
        ocupado_paciente[p].append((ingreso, fin))
        iid = len(filas['ingreso']) + 1
        if c['tipo'] == 'urgencia':
            via = 'urgencias'
        else:                                                   # traslado: llega referido de otra unidad
            via = R.choices(['programado', 'consulta_externa', 'traslado'], [60, 29, 11])[0]
        filas['ingreso'].append((iid, c['id'], ingreso, via, c['dx']))
        au = areas[u][area_h]
        n_camas = 1 + min(5, int((fin - ingreso).days // 4)) if fin and R.random() < 0.8 else 1   # cambios de cama según la estancia
        if x12:
            n_camas = max(n_camas, 3)
        if fin and n_camas > 1:
            cortes = [ingreso] + [(ingreso + (fin - ingreso) * k3 / n_camas).replace(second=0, microsecond=0)
                                  for k3 in range(1, n_camas)] + [fin]
            previa = None
            for k3 in range(n_camas):
                cama = ocupar(au, cortes[k3], cortes[k3 + 1], excluir=previa)
                asignar(iid, cama, cortes[k3], cortes[k3 + 1], R.choice(P.MOTIVOS_CAMBIO_CAMA) if k3 < n_camas - 1 else None)
                previa = cama
        else:
            asignar(iid, ocupar(au, ingreso, fin), ingreso, fin)
        equipo = R.sample(G.plazas_medico[u], min(len(G.plazas_medico[u]), 3 if x12 else R.randrange(1, 4)))
        for k3, pl in enumerate(equipo):
            rol = ['tratante', 'residente', 'interconsultante'][k3] if x12 else (
                'tratante' if k3 == 0 else R.choice(['residente', 'interconsultante']))
            filas['medico_trata'].append((len(filas['medico_trata']) + 1, iid, quien(pl, ingreso.date()), rol, ingreso, fin))
        if fin:
            if c['id'] in forzadas:
                tipo, condicion, indicaciones, recibe = 'defuncion', None, None, 'Familiar responsable (ficticio)'
            elif R.random() < 0.015:
                tipo, condicion, indicaciones, recibe = 'fuga', R.choice(['estable', 'delicado']), None, None
            else:
                tipo = R.choices(['curacion', 'mejoria', 'alta_voluntaria', 'traslado'], [35, 52, 8, 5])[0]
                condicion = (R.choice(['delicado', 'grave']) if tipo == 'traslado'
                             else R.choices(['estable', 'delicado', 'grave'], [60, 28, 12])[0] if tipo == 'alta_voluntaria'
                             else R.choice(['mejorado', 'estable']))
                indicaciones = '; '.join(R.sample([x for x in P.INDICACIONES_EGRESO if procede(x, p, e, c['dx'])],
                                                  R.randrange(1, 4)))
                recibe = 'El propio paciente' if e >= 18 and R.random() < 0.5 else 'Familiar responsable (ficticio)'
            filas['egreso'].append((len(filas['egreso']) + 1, iid, fin, tipo, c['dx'], condicion, indicaciones, recibe))

    ocupadas = {a[2] for a in filas['asigna'] if a[4] is None}
    for fila in filas['cama']:
        if fila[0] not in ocupadas:                             # una cama ocupada está disponible: tiene paciente
            fila[4] = R.choices(['disponible', 'mantenimiento', 'bloqueada'], [94, 4, 2])[0]

    for c in citas:                                             # ya con su estado y destino definitivos
        urg = c['tipo'] == 'urgencia'
        filas['cita'].append((c['id'], c['p'], areas[c['u']][c['area']], c['medico'], c['fh'], c['motivo'], c['estado'],
                              c['egreso_urg'] if urg else None, c['destino'] if urg else None))

    def muerte_dt(p):
        return datetime.combine(personas[p]['muerte'], datetime.min.time()) if personas[p]['muerte'] else datetime.max

    sangre = {p: R.choices(*P.TIPOS_SANGRE)[0] for p in personas}
    sin_sangre0 = {p for p in sorted(personas) if R2.random() < 0.2 or personas[p].get('x10')}   # sin grupo sanguíneo registrado

    # ------------------------------------------------------------------ farmacia
    def medicamentos(cie, cat, e, fid, urgente):
        clave = (cie, cat, e < 12, fid, urgente)
        r = cache_med.get(clave)
        if r is None:
            surt = G.surtido[fid]
            propios = P.por_clave(G.med_clave, cie)
            solo = bool(SOLO_SU_LISTA.match(cie))
            lista = (list(propios or []) if solo else
                     list(dict.fromkeys((propios if propios is not None else G.med_cat.get(cat, []))
                                        + (G.med_urg + G.med_iny.get(cat, []) if urgente else []))))
            # los inyectables intravenosos solo se aplican en urgencias
            base = [m for m in lista if m in G.med and m in surt
                    and (urgente or (G.med[m][2] != 'intravenosa' and m not in G.med_urgencias))]
            if e < 12:
                ped = [m for m in base if re.search(r'(?i)suspensi|soluci[oó]n oral|jarabe|supositorio|nebulizar|crema|ótica|oftálmica', G.med[m][1])]
                base = ped or base
            r = cache_med[clave] = base if (base or propios == [] or solo) else sorted(m for m in surt if G.med[m][2] == 'oral')
        return r

    def dosis(m, e):
        if e < 12 and m in G.med_dosis_nino:                    # posología de datos/reglas/medicamentos.csv
            return R.choice(G.med_dosis_nino[m])
        if m in G.med_dosis:
            return R.choice(G.med_dosis[m])
        nombre, pres = G.med[m][0].lower(), G.med[m][1].lower()
        if 'insulina' in nombre:
            return f'{R.randrange(6, 41)} UI'
        if 'enoxaparina' in nombre:
            return '40 mg'
        if re.search(r'tableta|comprimido|gragea', pres):
            return '1/2 tableta' if e < 12 else R.choices(['1 tableta', '2 tabletas', '1/2 tableta'], [85, 8, 7])[0]
        if 'cápsula' in pres:
            return '1 cápsula'
        if 'polvo' in pres:
            return '1 sobre disuelto en agua'
        if re.search(r'suspensión oral|solución oral|jarabe', pres):
            return f'{R.choice(["2.5", "5", "7.5"])} mL' if e < 12 else R.choice(['10 mL', '15 mL', '5 mL'])
        if 'nebulizar' in pres:
            return '1 nebulización'
        if re.search(r'aerosol|inhalación', pres):
            return R.choice(['2 disparos', '1 disparo', '2 inhalaciones'])
        if 'oftálmica' in pres:
            return '1 gota en cada ojo'
        if 'ótica' in pres:
            return '3 gotas en el oído afectado'
        if re.search(r'crema|gel|pasta', pres):
            return 'Capa delgada en la zona afectada'
        if 'supositorio' in pres:
            return '1 supositorio'
        if 'polvo' in pres:
            return '1 sobre disuelto en agua'
        return '1 ampolleta'

    def frecuencia_y_dias(m, cronico):
        nombre = G.med[m][0].lower()
        if m in G.med_frecuencia:
            dias = G.med_dias.get(m, [7, 14, 30])
            return R.choice(G.med_frecuencia[m]), (max(dias) if cronico else R.choice(dias))
        if cronico:
            return R.choice(['cada 24 horas', 'cada 12 horas', 'cada 24 horas', 'por la noche', 'en ayunas']), 30
        if re.search(r'cilina|cef|micina|floxacino|metronidazol|sulfametoxazol|nitrofurant|doxiciclina|clindamicina', nombre):
            return R.choice(['cada 8 horas', 'cada 12 horas', 'cada 6 horas']), R.choice([5, 7, 7, 10, 14])
        if re.search(r'paracetamol|ibuprofeno|naproxeno|diclofenaco|ketorolaco|metamizol|tramadol', nombre):
            return R.choice(['cada 8 horas', 'cada 6 horas', 'cada 12 horas en caso de dolor']), R.choice([3, 5, 5, 7])
        return R.choice(['cada 8 horas', 'cada 12 horas', 'cada 24 horas', 'por la noche']), R.choice([5, 7, 10, 14, 30])

    # ------------------------------------------------------------------ recetas, renglones y surtidos (plan de aleatorización §4.9, M7 y M8)
    farm = cargar_farmacias()                                   # unidad -> (farmacia_id, apertura, cierre, solo entre semana)
    esquema_de, dosis_de = {}, {}
    antibiotico = re.compile(r'cilina|cef|micina|floxacino|metronidazol|sulfametoxazol|nitrofurant|doxiciclina|clindamicina|vancomicina|meropenem|imipenem')

    def esquema(p, k):
        """Tratamiento de base del paciente p para el padecimiento k: se sortea una vez y se repite en cada control."""
        if (p, k) not in esquema_de:
            opciones = G.trat_base.get(k)
            esquema_de[(p, k)] = [] if not opciones else [
                R.choice(cands) for cands in R.choices([o[0] for o in opciones], [o[1] for o in opciones])[0]]
        return esquema_de[(p, k)]

    excl_global = {}

    def apto(m, e, claves):
        """Edad, diagnóstico que lo justifica y diagnósticos que lo contraindican (el de la cita y los crónicos del paciente)."""
        if e < G.med_edad.get(m, 0):
            return False
        if m in G.med_dx and not any(re.match(G.med_dx[m], x) for x in claves):
            return False
        if m not in excl_global:                                # antibióticos y AINE: nunca en dengue ni exantemáticas (y los antibióticos, en TB)
            excl_global[m] = RG._excluye(G.med[m][0])
        if excl_global[m] and any(re.match(excl_global[m], y) for y in claves):
            return False
        return not any(re.match(x, y) for x in G.med_excluye.get(m, ()) for y in claves)

    def compatible(m, lista):
        return not any(G.activos[m] & G.activos[x] for x in lista)

    piso_pend = set(G.med) if P_PISO_RECETA else set()           # R5: presentaciones recetables que aún no salen en este estado

    def apto_piso(m, c, e, sexo, claves, urgente):
        """Nivel de la unidad, y embarazo: un medicamento D o X no va a una mujer en edad fértil ni con diagnóstico de embarazo."""
        if G.med_nivel[m] != '1' and G.nivel[c['u']] < 2:
            return False
        riesgo = G.med_riesgo.get(m)
        if riesgo in ('D', 'X') and (any(re.match(r'O|Z3[2-6]', x) for x in claves) or (riesgo == 'X' and sexo == 'M' and 12 <= e <= 54)):
            return False
        return True

    cache_piso = {}

    def piso_de(cie, urgente):
        """Presentaciones que la regla (requiere_dx) liga a este diagnóstico aunque no estén en medicamentos_diagnostico, y, en
        urgencias, las intravenosas sin diagnóstico propio."""
        r = cache_piso.get((cie, urgente))
        if r is None:
            r = cache_piso[(cie, urgente)] = sorted(
                m for m in G.med if (m in G.med_dx and re.match(G.med_dx[m], cie))
                or (urgente and m not in G.med_dx and G.med[m][2] == 'intravenosa'))
        return r

    conocidos = defaultdict(list)                               # persona -> [(día, padecimiento)] de sus citas atendidas
    for x in citas:
        if x['estado'] == 'atendida':
            cx = x['dx'].split(' ', 1)[0]
            for kp, pref in enumerate(G.padec_prefijos):             # (no usar k: es el estado de esta función)
                if cx.startswith(pref):
                    conocidos[x['p']].append((x['fh'].date(), kp))

    for c in citas:
        if c['estado'] != 'atendida' or c['u'] not in G.farmacia_de or c['u'] not in farm or c.get('destino') == 'defuncion' \
                or (R.random() > 0.57 and not c.get('x13')):
            continue
        p, u = c['p'], c['u']
        fid = G.farmacia_de[u]
        exp = c['fh'] + timedelta(minutes=R.randrange(15, 45))
        e = edad(personas[p]['nac'], exp.date())
        cie = c['dx'].split(' ', 1)[0]
        urgente = c['tipo'] == 'urgencia'
        cronico = c['plan'] == 'cronico'
        color = c.get('color')
        # el tratamiento de base solo de lo ya diagnosticado: una nota de ese día o anterior lleva el padecimiento (NOM-004)
        activos = [k for k, d in sorted(personas[p]['cronicos'])
                   if d <= exp.date() and any(dia < exp.date() and kk == k for dia, kk in conocidos[p])]
        claves = [cie] + [x for k in activos for x in G.padec_prefijos[k]]
        en_stock = G.surtido[fid]

        def disponible(m):
            return m in en_stock and (urgente or (G.med[m][2] != 'intravenosa' and m not in G.med_urgencias))
        ops = [m for m in medicamentos(cie, c['cat'], e, fid, urgente) if apto(m, e, claves)]
        erradicar = None
        if re.match(r'K2[56]|K29\.5', cie):
            # úlcera o gastritis crónica: o se erradica H. pylori con el esquema completo (inhibidor de la bomba de
            # protones, amoxicilina y claritromicina, en la misma receta) o no lleva antibiótico
            nombre_de = {m: G.med[m][0].lower() for m in ops}
            amox = [m for m in ops if nombre_de[m] == 'amoxicilina']
            clari = [m for m in ops if nombre_de[m] == 'claritromicina']
            ibp = [m for m in ops if nombre_de[m] in ('omeprazol', 'pantoprazol')]
            if amox and clari and ibp and R.random() < P_ERRADICACION:
                erradicar = [R.choice(ibp), R.choice(amox), R.choice(clari)]
            ops = [m for m in ops if m not in amox and m not in clari]

        # 1. tratamiento de base: el esquema fijo del paciente (control crónico) más el de sus otros padecimientos
        # (multimórbido); en una alta grave de urgencias con crónicos, el de todos sus padecimientos
        k_cita = next((k for k, pref in enumerate(G.padec_prefijos) if cie.startswith(pref)), None)
        grave_urg = bool(urgente and activos and (color in ('amarillo', 'naranja', 'rojo') or c['grav'] == 'Grave'))
        propio, otros = [], []
        if (cronico and not erradicar) or grave_urg:
            if cronico and k_cita is not None:
                propio = esquema(p, k_cita)
            for kp in activos:
                if kp != k_cita:
                    otros += esquema(p, kp)
        fijos = []
        for m in propio + otros:
            if disponible(m) and apto(m, e, claves) and compatible(m, fijos):
                fijos.append(m)

        # 2. cuántos medicamentos: la pirámide de cada situación
        if urgente:
            if grave_urg:
                tabla = ([4, 5, 6, 7, 8], [15, 25, 28, 20, 12])
            elif color in ('amarillo', 'naranja', 'rojo'):
                tabla = ([2, 3, 4, 5], [20, 40, 28, 12])
            else:
                tabla = ([1, 2, 3], [65, 27, 8])
        elif cronico:
            n_cr = max(1, len(activos))
            tabla = ([1, 2, 3, 4], [27, 40, 24, 9]) if n_cr == 1 else ([2, 3, 4, 5], [10, 40, 32, 18]) if n_cr == 2 \
                else ([4, 5, 6, 7, 8], [18, 27, 25, 19, 11])
        elif c['plan'] in ('prenatal', 'nino') or c['cat'] == 'Factores que influyen':
            tabla = ([1, 2, 3], [65, 30, 5])
        else:
            tabla = {'Leve': ([1, 2, 3], [70, 25, 5]), 'Moderada': ([1, 2, 3, 4], [34, 34, 23, 9])}.get(c['grav'], ([2, 3, 4, 5], [25, 40, 25, 10]))
        n_meta = 8 if c.get('x13') == 'ocho' else R.choices(*tabla)[0]
        if cronico and not erradicar and not c.get('x13'):
            fijos = fijos[:max(n_meta, len([m for m in propio if m in fijos]))]   # en un control van el suyo y los que caben

        # 3. núcleo (el diagnóstico de la cita): en un control con su tratamiento de base solo si se intensifica; en una alta grave de
        # urgencias con crónicos van de 1 a 3 del núcleo y el resto es el tratamiento de base
        if erradicar:
            recetados = list(erradicar)
        else:
            cupo = max(0, n_meta - len(fijos)) if (fijos and cronico) else min(3, max(1, n_meta - len(fijos))) if grave_urg else n_meta
            nuc = []
            for m in R.sample(ops, len(ops)):
                if len(nuc) >= cupo:
                    break
                if compatible(m, nuc + fijos):
                    nuc.append(m)
            recetados = (nuc + fijos[:max(0, n_meta - len(nuc))]) if grave_urg else (fijos + nuc)

        # 4. coadyuvantes por regla (0 a 2), sin pasar de 8 en total
        if not erradicar:
            agregados = []
            for x in G.coadyuvantes:
                if len(agregados) >= 2 or len(recetados) + len(agregados) >= 8:
                    break
                if x['dx'] and not re.match(x['dx'], cie):
                    continue
                if x['con_medicamento'] and not any(re.search(x['con_medicamento'], G.med[m][0].lower()) for m in recetados):
                    continue
                if (x['edad_min'] is not None and e < x['edad_min']) or (x['edad_max'] is not None and e > x['edad_max']):
                    continue
                if x['sexo'] and x['sexo'] != personas[p]['sexo']:
                    continue
                if R.random() >= x['prob']:
                    continue
                cand = [m for m in x['medicamentos'] if disponible(m) and apto(m, e, claves) and compatible(m, recetados + agregados)]
                if cand:
                    agregados.append(R.choice(cand))
            recetados += agregados
            if c.get('x13') == 'ocho':                          # X13: la receta de 8 (tope de la pirámide)
                for m in sorted(en_stock):
                    if len(recetados) >= 8:
                        break
                    if G.med[m][2] == 'oral' and disponible(m) and apto(m, e, claves) and compatible(m, recetados):
                        recetados.append(m)
        if piso_pend and not erradicar and not c.get('x13') and len(recetados) < 8 and P.por_clave(G.med_clave, cie) != []:   # sin lista vacía (sin receta)
            # R5: piso de cobertura: una presentación que aún no sale en el estado y que es de un diagnóstico de esta cita
            lista = [m for m in piso_de(cie, urgente) if m in piso_pend and m not in ops] + ops   # + lo que su regla liga a este diagnóstico
            puestos = 0
            for m in lista:
                if m in piso_pend and disponible(m) and apto(m, e, claves) and compatible(m, recetados) \
                        and (m not in G.med_dx or re.match(G.med_dx[m], cie)) \
                        and apto_piso(m, c, e, personas[p]['sexo'], claves, urgente):
                    recetados.append(m)
                    puestos += 1
                    if puestos == 3 or len(recetados) >= 8:
                        break
        recetados = recetados[:8]
        piso_pend.difference_update(recetados)
        if not recetados:                                       # control sin fármacos (p. ej. niño sano): sin receta
            continue

        # 5. la receta y sus renglones: cantidad = dosis × tomas al día × días ÷ lo que trae la presentación
        rid = len(filas['receta']) + 1
        renglones, duraciones_antibiotico = [], []
        base = set(propio) | set(otros)
        for m in recetados:
            if m in base:                                       # el mismo esquema, con la misma dosis y frecuencia, en cada control
                if (p, m) not in dosis_de:
                    dosis_de[(p, m)] = (dosis(m, e), frecuencia_y_dias(m, True)[0])
                dosis_txt, frec = dosis_de[(p, m)]
                dur = frecuencia_y_dias(m, True)[1]
            else:
                frec, dur = frecuencia_y_dias(m, cronico)
                dosis_txt = dosis(m, e)
            if erradicar:                                       # el mismo curso: antibióticos 10 días, el inhibidor 14
                dur = 14 if 14 in G.med_dias.get(m, ()) else max(G.med_dias.get(m, [10]))
            if antibiotico.search(G.med[m][0].lower()):
                duraciones_antibiotico.append(dur)
            cant_m = cantidad_envases(dosis_txt, frec, dur)
            if c.get('x13') and not renglones:                  # X13: el primer renglón se surte en tres partes o queda a medias
                cant_m = 6 if c['x13'] == 'ocho' else 4
            renglones.append((len(filas['detalle_receta']) + 1, m, cant_m))
            filas['detalle_receta'].append((renglones[-1][0], rid, m, dosis_txt, frec, dur, renglones[-1][2]))
        plazo = min(PLAZO_MAXIMO, max(5, max(duraciones_antibiotico))) if duraciones_antibiotico else PLAZO_RECETA
        vence = exp.date() + timedelta(days=plazo)
        filas['receta'].append((rid, c['id'], '', exp, vence))

        # 6. surtidos: casi siempre completos y en la farmacia de la unidad; algunos en la UMF del paciente (si todo es de
        # nivel 1); un 8 % de los renglones, parciales por desabasto (unidad, medicamento y semana) con su complemento
        # dentro del plazo; algunas recetas vencen con piezas sin surtir
        destino = farm[u]
        if all(G.med_nivel[m] == '1' for m in recetados) and R.random() < P_SURTE_EN_SU_UMF:
            u2 = adscrito(p, exp.date())[0]
            if u2 != u and u2 in farm and u2 in G.farmacia_de and all(m in G.surtido[G.farmacia_de[u2]] for m in recetados):
                destino = farm[u2]
        if R.random() < P_RECETA_SIN_SURTIR and not c.get('x13'):
            continue
        limite = min(AHORA, muerte_dt(p), datetime(vence.year, vence.month, vence.day, 23, 59))
        t0 = en_horario(destino, exp + timedelta(minutes=R.randrange(10, 2800)), R)
        if t0 is None or t0 > limite:
            continue
        for did, m, cant in renglones:
            if c.get('x13') and did == renglones[0][0]:
                if c['x13'] == 'ocho':                          # tres partes por desabasto, dentro del plazo
                    ts = [t0]
                    for _ in range(2):
                        ts.append(en_horario(destino, ts[-1] + timedelta(days=3), R) or ts[-1])
                    for q, t_ in zip((cant // 3, cant // 3, cant - 2 * (cant // 3)), ts):
                        if t_ <= limite:
                            filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t_, q))
                else:                                           # vence con piezas sin surtir
                    filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t0, cant // 2))
                continue
            if semana_sin_abasto(destino[0], m, t0):
                primera = R.randrange(1, cant) if cant > 1 else 0
                if primera:
                    filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t0, primera))
                if R.random() < P_COMPLEMENTO:
                    t2 = en_horario(destino, t0 + timedelta(days=R.randrange(2, 6), hours=R.randrange(0, 6)), R)
                    entregado = False
                    for _ in range(4):
                        if t2 is None or t2 > limite:
                            break
                        if not semana_sin_abasto(destino[0], m, t2):
                            filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t2, cant - primera))
                            entregado = True
                            break
                        t2 = en_horario(destino, t2 + timedelta(days=2), R)
                    if not entregado:                                       # el medicamento llega: se entrega en cuanto abre
                        t3 = en_horario(destino, t0 + timedelta(days=1), R)
                        if t3 is not None and t3 <= limite and R.random() < 0.98:
                            filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t3, cant - primera))
            else:
                filas['surtido'].append((len(filas['surtido']) + 1, did, destino[0], t0, cant))

    # ------------------------------------------------------------------ estudios
    def unidad_de(u, n, urgente, referir=False):
        """Unidad donde se hace el estudio n (estudio_id nuevo) pedido en u: la misma en urgencias y en un hospital; desde una
        UMF, ella misma si tiene el área del estudio o, si no, su unidad de referencia (laboratorio o imagenología).
        Debe ser de un nivel de atención >= estudio.nivel_atencion_minimo (H10); si no lo es, None."""
        e = G.est_nuevo[n]
        candidatas = [u] if urgente or (u, 'lab') not in G.ref or e['area'] in G.areas[u] else []
        if not urgente and (u, 'lab') in G.ref:
            candidatas.append(G.ref[(u, 'lab' if e['clase'] == 'laboratorio' else 'img')])
        sirve = next((x for x in candidatas if x is not None and G.tipos[G.unidades[x]['sigla']] >= e['nivel']), None)
        if sirve is None and referir and not urgente:         # referencia a un hospital o UMAE del estado del nivel que pide
            sirve = next((x for x in sorted(hospitales + altas) if e['area'] in G.areas[x] and (x, e['area']) in G.liberadores
                          and G.tipos[G.unidades[x]['sigla']] >= e['nivel']), None)
        return sirve

    def apto_est(i, sexo, e, u, urgente, referir=False):
        """¿Se puede pedir el pedido i a una persona de ese sexo y edad en la unidad u? (unidad de nivel suficiente, con el área
        y con quién libere; regla de sexo y edad)"""
        reglas = [G.regla_nuevo[n] for n in G.equiv[i] if n in G.regla_nuevo]       # la de cada clave del pedido
        lugares = [(unidad_de(u, n, urgente, referir), G.est_nuevo[n]['area']) for n in G.equiv[i]]
        return (all(ur is not None and area in areas[ur] and (ur, area) in G.liberadores for ur, area in lugares)
                and all((r_[0] is None or r_[0] == sexo) and r_[1] <= e <= r_[2] for r_ in reglas)
                # un estudio de laboratorio lleva al menos un parámetro que aplique a esa persona (sexo y edad del parámetro)
                and all(any(aplica_parametro(par_, sexo, e) for _, par_ in G.renglones[n]) for n in G.equiv[i] if G.renglones.get(n)))

    def estudios_para(cie, cat, sexo, e, u, urgente):
        clave = (cie, cat, sexo, min(e, 100), u, urgente)
        r = cache_est.get(clave)
        if r is None:
            def apto(i):
                return apto_est(i, sexo, e, u, urgente)
            propios = P.por_clave(G.est_clave, cie)
            r = ([i for i in (propios if propios is not None else G.est_cat.get(cat, [])) if i in G.estudios and apto(i)]
                 or ([] if propios == [] else [i for i in (1, 9, 27) if i in G.estudios and apto(i)]))
            cache_est[clave] = r
        return r

    # La cita en que se realiza cada estudio: en urgencias, la misma urgencia; si no, una cita de laboratorio o gabinete
    # por cada área que hace estudios de la solicitud, sin médico ni nota. Va fuera de `citas` (que lleva lo clínico).
    ocupado = {(c['p'], c['fh']) for c in citas}                # una persona no tiene dos citas a la misma hora
    egreso_de = {e[1]: e[2] for e in filas['egreso']}
    paciente_de = {c['id']: c['p'] for c in citas}
    internado = defaultdict(list)                               # persona -> [(ingreso, egreso)]
    for x in filas['ingreso']:
        internado[paciente_de[x[1]]].append((x[2], egreso_de.get(x[0], datetime.max)))

    def puede_ir(p, cuando):
        """Con derecho ese día y sin estar hospitalizado en la hora que dura la cita."""
        return cubierto(p, cuando.date()) and not any(a <= cuando + timedelta(hours=1) and cuando <= b
                                                      for a, b in internado[p])

    def cita_estudios(p, u, area_e, cuando, estado_c, clase_):
        while (p, cuando) in ocupado:
            cuando += timedelta(minutes=5)
        ocupado.add((p, cuando))
        cid = len(filas['cita']) + 1
        filas['cita'].append((cid, p, areas[u][area_e], None, cuando, f'Realización de estudios de {clase_}', estado_c,
                              None, None))
        return cid, cuando

    # estudios cuyo resultado es el grupo sanguíneo o el Rh: a quien se le entregan, su tipo de sangre ya se conoce
    ids_sangre = {n for n, renglones in G.renglones.items()
                  if any(G.resultado_regla.get(texto(par['nombre']), (None,))[0] in ('grupo_sanguineo', 'factor_rh') for _, par in renglones)}
    # X14: en la cita marcada, dos solicitudes: una de 12 estudios de laboratorio con todos los estados (entregado, liberado sin
    # entregar, realizado sin liberar y pendiente) y otra cancelada
    trabajos = [(c, 'x14a' if c.get('x14') else None, None) for c in citas] + [(c, 'x14b', None) for c in citas if c.get('x14')]
    cola_piso = {}
    if G.cobertura:
        # Piso de la masiva (sql/33): cada estudio se pide al menos 3 veces, y cada renglón de parámetro recibe un resultado. Cada
        # estado cubre los estudios que le tocan (id módulo número de estados), con pacientes de su sexo y edad, en una unidad
        # del nivel que pide, prefiriendo una cita con un diagnóstico de los suyos (estudios_diagnostico.csv).
        dx_de_pedido = defaultdict(set)
        for tabla_dx in (G.est_clave, G.est_clave_piso):
            for clave_dx, lista in tabla_dx.items():
                for i_ in lista:
                    dx_de_pedido[i_].add(clave_dx)
        barajadas = [c for c in citas if c['estado'] == 'atendida' and c.get('destino') != 'defuncion' and c['tipo'] != 'urgencia'
                     and c['fh'].date() <= HOY - timedelta(days=45) and muerte_dt(c['p']) > c['fh'] + timedelta(days=30)]
        R.shuffle(barajadas)
        for n_ in sorted(G.est_nuevo):
            pid = -n_ if -n_ in G.equiv else n_
            # el estado que lo cubre: de los que tienen una unidad del nivel que pide con el área, el de su turno
            donde = [e_ for e_ in G.estados if any(G.tipos[G.unidades[x]['sigla']] >= G.est_nuevo[n_]['nivel']
                                                   and G.est_nuevo[n_]['area'] in G.areas[x] for x in G.hgz_estado[e_] + G.alta_estado.get(e_, []))]
            if not donde or donde[n_ % len(donde)] != estado or G.equiv.get(pid) != [n_] or not barajadas:
                continue
            candidatas, inicio = [], R.randrange(len(barajadas))
            for paso in range(min(len(barajadas), 6000)):
                c_ = barajadas[(inicio + paso) % len(barajadas)]
                sx_, ed_ = personas[c_['p']]['sexo'], edad(personas[c_['p']]['nac'], c_['fh'].date())
                if apto_est(pid, sx_, ed_, c_['u'], False, True):
                    candidatas.append((c_, sx_, ed_))
                    if len(candidatas) >= 60:
                        break
            candidatas.sort(key=lambda x: not any(x[0]['dx'].startswith(d_) for d_ in dx_de_pedido.get(pid, ())))   # primero los de su diagnóstico
            elegidas = []
            for _, par_ in G.renglones.get(n_, ()):               # cada renglón de parámetro, con alguien a quien aplique
                if not any(aplica_parametro(par_, x[1], x[2]) for x in elegidas):
                    x = next((x for x in candidatas if x not in elegidas and aplica_parametro(par_, x[1], x[2])), None)
                    if x:
                        elegidas.append(x)
            while len(elegidas) < 3:                              # hasta tres, alternando el sexo
                resto = [x for x in candidatas if x not in elegidas]
                if not resto:
                    break
                previo = elegidas[-1][1] if elegidas else None
                elegidas.append(next((x for x in resto if x[1] != previo), resto[0]))
            cola_piso[pid] = [x for x in candidatas if x not in elegidas]      # reemplazos, por si una cita no sirve
            trabajos += [(x[0], 'piso', pid) for x in elegidas]
    for c, modo, forzado in trabajos:
        if not modo and (c['estado'] != 'atendida' or c.get('destino') == 'defuncion' or R.random() > (0.28 if c['tipo'] == 'urgencia' else 0.16)):
            continue
        u, p = c['u'], c['p']
        urgente = c['tipo'] == 'urgencia'
        sexo_p, edad_p = personas[p]['sexo'], edad(personas[p]['nac'], c['fh'].date())
        posibles = estudios_para(c['dx'].split(' ', 1)[0], c['cat'], sexo_p, edad_p, u, urgente)
        if modo == 'piso':
            posibles = [forzado]
        elif modo:
            posibles = list({G.equiv[i][0]: i for i in sorted(G.equiv) if len(G.equiv[i]) == 1 and G.est_nuevo[G.equiv[i][0]]['clase'] == 'laboratorio'
                             and apto_est(i, sexo_p, edad_p, u, urgente)}.values())     # una sola vez cada estudio
        if not posibles:
            continue
        clase_ = (G.est_nuevo[G.equiv[forzado][0]]['clase'] if modo == 'piso' else 'laboratorio' if modo else G.estudios[R.choice(posibles)][1])     # cada solicitud es de un solo tipo
        posibles = [i for i in posibles if G.estudios[i][1] == clase_]
        elegidos = ([forzado] if modo == 'piso' else
                    R.sample(posibles, min(len(posibles), 12 if modo == 'x14a' else 2 if modo else R.choices([1, 2, 3], [50, 32, 18])[0])))
        # cada pedido se reparte en sus claves oficiales (un perfil son varios renglones); una clave no se repite en la orden
        claves_orden = list(dict.fromkeys(n for i in elegidos for n in G.equiv[i]))
        if personas[p].get('x10'):                              # sin tipo de sangre a propósito: no se le piden grupo ni Rh
            claves_orden = [n for n in claves_orden if n not in ids_sangre]
            if not claves_orden:
                continue
        sid = len(filas['solicitud_estudio']) + 1
        orden = c['fh'] + timedelta(minutes=15)
        if urgente:
            cita_lab = orden + timedelta(minutes=20)
        else:
            d = orden + timedelta(days=R.randrange(1, 21))
            while not es_habil(d.date()):                       # los estudios con cita, solo en día hábil
                d += timedelta(days=1)
            cita_lab = d.replace(hour=R.randrange(8, 12), minute=R.choice([0, 20, 40]))
        admision = cita_lab + timedelta(minutes=R.randrange(0, 25))
        entrega = admision + timedelta(hours=R.randrange(2, 6) if urgente else R.randrange(20, 74))
        if modo == 'x14b' or (not modo and (R.random() < 0.04 or entrega > muerte_dt(p))) or (modo == 'piso' and entrega > muerte_dt(p)):
            estado_s, admision, entrega = 'cancelada', None, None
        elif modo == 'x14a' and entrega > AHORA:
            estado_s = 'en_proceso'
        elif entrega <= AHORA:
            estado_s = 'completada'
        elif admision <= AHORA:
            estado_s, entrega = R.choice(['recibida', 'en_proceso']), None
        else:
            estado_s, admision, entrega = 'solicitada', None, None
        if modo == 'piso' and (estado_s != 'completada' or not puede_ir(p, cita_lab)):
            resto = cola_piso[forzado]                          # no sirvió esta cita: otra candidata del mismo sexo y de la misma etapa
            mismo = next((x for x in resto if x[1] == sexo_p and (x[2] >= 18) == (edad_p >= 18)), None)
            siguiente = mismo or (resto[0] if resto else None)
            if siguiente:
                resto.remove(siguiente)
                trabajos.append((siguiente[0], 'piso', forzado))
            continue
        if not modo and not urgente and estado_s != 'cancelada' and not puede_ir(p, cita_lab):
            estado_s, admision, entrega = 'cancelada', None, None
        if estado_s == 'recibida' and not urgente and cita_lab < AHORA - timedelta(days=1):
            estado_s = 'en_proceso'                             # una cita de estudios no sigue abierta días después
        cancelacion = orden + timedelta(hours=1) if estado_s == 'cancelada' else None    # el estatus se calcula
        filas['solicitud_estudio'].append((sid, c['id'], '', orden.date(), c['dx'], admision, cancelacion))
        cita_area = {}                                          # área -> (cita, hora agendada)
        if estado_s != 'cancelada':
            estado_c = {'completada': 'atendida', 'en_proceso': 'atendida', 'recibida': 'en_atencion'}.get(estado_s, 'programada')
            for k3, (ur, area_e) in enumerate(dict.fromkeys((unidad_de(u, n, urgente, modo == 'piso'), G.est_nuevo[n]['area']) for n in claves_orden)):
                cita_area[(ur, area_e)] = ((c['id'], c['fh']) if urgente
                                           else cita_estudios(p, ur, area_e, cita_lab + timedelta(minutes=5 * k3), estado_c, clase_))
        for k_det, i in enumerate(claves_orden):                # i: estudio_id nuevo
            did = len(filas['detalle_solicitud']) + 1
            area_e = G.est_nuevo[i]['area']
            ur = unidad_de(u, i, urgente, modo == 'piso')
            cid_e, fh_e = cita_area.get((ur, area_e), (None, None))
            listo = estado_s == 'completada'
            hecho, validado, entregado = estado_s in ('completada', 'en_proceso'), listo, listo
            if modo == 'x14a':                                  # los cuatro estados en la misma solicitud
                hecho, validado, entregado = ((True, True, True), (True, True, False), (True, False, False), (False, False, False))[k_det % 4]
            # cada estudio: se realiza poco después de la admisión, se valida (libera) antes de entregarse y se
            # entrega cuando la solicitud se completa; en proceso, ya se realizó pero no se ha validado
            realizacion = realiza = validacion = libera = None
            if hecho:
                realizacion = admision + timedelta(minutes=R2.randrange(5, 31) if G.est_nuevo[i]['clase'] == 'laboratorio' else R2.randrange(10, 91))
                if realizacion > AHORA:
                    realizacion = admision
                realizacion = max(realizacion, fh_e)            # no antes de la hora de su cita
                realiza = quien(R2.choice(G.liberadores[(ur, area_e)]), realizacion.date())
            if validado:
                validacion = max(realizacion + timedelta(minutes=5), (entrega or admision + timedelta(hours=3)) - timedelta(minutes=R2.randrange(5, 61)))
                libera = quien(R.choice(G.liberadores[(ur, area_e)]), validacion.date())
            fechas = (realizacion, validacion, entrega if entregado else None)
            if G.est_nuevo[i]['clase'] == 'gabinete':
                pl = G.plantillas.get(i)    # por clave del estudio
                metodo = texto(pl['metodo'])[:80] if pl else 'Estudio de gabinete'
                hallazgo = R.random() < 0.18
                interp = (texto(pl['interpretacion_hallazgo' if hallazgo else 'interpretacion_normal']) if pl
                          else 'Sin alteraciones aparentes') if validado else None
                ext = texto(pl['extension']) or 'dcm' if pl else 'dcm'
                filas['detalle_solicitud'].append((did, sid, i, cid_e, realiza, libera, metodo, *fechas,
                                                   interp, ext if validado else None))
                continue
            R.randrange(11)     # el sorteo del método que ya no se usa: conserva la secuencia aleatoria (y los datos)
            filas['detalle_solicitud'].append((did, sid, i, cid_e, realiza, libera, G.metodo.get(i, 'Método de referencia del laboratorio'), *fechas,
                                               None, None))
            if not validado:
                continue
            e_orden = edad(personas[p]['nac'], orden.date())
            crece = R.random() < 0.3                            # identificación bacteriana: con desarrollo o sin él (los dos parámetros coinciden)
            for de, par in G.renglones[i]:
                if not aplica_parametro(par, personas[p]['sexo'], e_orden):
                    continue                                    # el renglón de otro sexo o edad
                numero = palabra = None
                regla, patron, marcador = G.resultado_regla.get(texto(par['nombre']), (None, None, None))
                referencia = rango_referencia(par)
                if texto(par['nombre']) == 'Microorganismo identificado':
                    palabra = R.choice(MICROORGANISMOS) if crece else 'Sin desarrollo'
                    filas['resultado'].append((len(filas['resultado']) + 1, did, par['parametro_id'], None, palabra))
                    continue
                if texto(par['nombre']) == 'Cuenta de colonias':
                    numero = str(R.randrange(10000, 1000000)) if crece else '0'     # UFC/mL; sin desarrollo, 0
                    filas['resultado'].append((len(filas['resultado']) + 1, did, par['parametro_id'], numero, None))
                    continue
                if regla in ('grupo_sanguineo', 'factor_rh'):
                    sin_sangre0.discard(p)                      # el estudio entregado da su tipo de sangre: queda registrado
                if regla == 'grupo_sanguineo':
                    palabra = sangre[p][:-1]
                elif regla == 'factor_rh':
                    palabra = 'Positivo' if sangre[p].endswith('+') else 'Negativo'
                elif regla == 'embarazo':
                    palabra = 'Positivo' if re.match(patron, c['dx']) else 'Negativo'
                elif regla == 'embarazo_hcg':
                    azar = R.random()
                    if re.match(patron, c['dx']):                         # embarazo
                        valor = 1000 + azar * 89000
                    elif marcador and re.match(marcador, c['dx']):      # marcador de tumor: alto en 6 de cada 10
                        valor = 0.5 + (azar - 0.4) * 8000 if azar >= 0.4 else azar * 5
                    else:
                        valor = azar * 4
                    numero = f'{valor:.1f}'
                elif referencia:
                    lo, hi = referencia
                    margen = (hi - lo) * 0.12 if R.random() < 0.25 else -(hi - lo) * 0.05
                    numero = f'{max(0.0, R.uniform(lo - margen, hi + margen)):.{2 if hi < 20 else 1}f}'
                else:
                    ref = texto(par['valor_ref_texto']) or 'Normal'
                    if 'Negativo' in ref:
                        palabra = 'Negativo' if R.random() < 0.9 else 'Positivo'
                    elif 'No reactivo' in ref:
                        palabra = 'No reactivo' if R.random() < 0.95 else 'Reactivo'
                    else:
                        palabra = ref if len(ref) <= 80 else 'Normal'
                filas['resultado'].append((len(filas['resultado']) + 1, did, par['parametro_id'], numero, palabra))

    # ------------------------------------------------------------------ expediente y notas
    primera = {}
    for c in citas:
        primera.setdefault(c['p'], c['fh'].date())
    for p, info in personas.items():
        inicio = cobertura[p][0][0] if cobertura[p] else info['nac']
        tope = min(primera.get(p, HOY), HOY)
        filas['expediente'].append((p, p, fecha_entre(min(max(info['nac'], inicio), tope), tope)))

    def nota(p, tipo, quien_, fh, sintomas, diag, grav, e, c):
        nid = len(filas['nota_medica']) + 1
        if tipo in ('egreso', 'referencia_traslado') and R.random() < 0.5:     # el egreso resume, no repite los síntomas
            sintomas = None
        pron = None if tipo in ('evolucion', 'observacion', 'interconsulta', 'contrarreferencia') and R.random() < 0.25 else pronostico(grav)
        filas['nota_medica'].append((nid, c['id'], p, quien_, tipo, fh, sintomas, diag, pron,
                                     recomendaciones(c, edad(personas[p]['nac'], fh.date()))))

    con_receta = {r[1] for r in filas['receta']}
    vistos = set()
    con_diabetes = {i for i, x in enumerate(G.padec) if x[0].startswith(('Diabetes', 'Hipertensión'))}
    for c in citas:
        if c['estado'] not in ('atendida', 'en_atencion'):
            continue
        p, d = c['p'], c['fh'].date()
        e = edad(personas[p]['nac'], d)
        if c['tipo'] != 'urgencia':
            if p not in vistos:
                t = 'historia_clinica' if c['tipo'] == 'medicina_familiar' else 'inicial'
            elif c['tipo'] == 'especialidad':
                t = 'interconsulta' if R.random() < 0.3 else 'evolucion'
            elif c['plan'] == 'trabajo':
                t = 'salud_trabajo'
            elif c['plan'] == 'nino':
                t = 'control_nino_sano'
            elif c['plan'] == 'prenatal':
                t = 'control_prenatal'
            elif c['plan'] == 'cronico' and any(x[0] in con_diabetes for x in personas[p]['cronicos']) and R.random() < 0.7:
                t = 'control_cronico'
            else:
                t = R.choices(['evolucion', 'referencia_traslado', 'contrarreferencia'], [90, 6, 4])[0]
            vistos.add(p)
            nota(p, t, c['medico'], c['fh'] + timedelta(minutes=10), texto_sintomas(c), c['dx'], c['grav'], e, c)
            v = vitales(p, d, c['plan'] == 'cronico', c)
            registrar_signos(c['id'], c['fh'] + timedelta(minutes=10), v)
            continue
        pasos = ['inicial']
        if c['estado'] == 'atendida':
            if c['color'] == 'rojo':
                pasos.append('choque_reanimacion')
            if c['egreso_urg'] and c['egreso_urg'] - c['fh'] >= timedelta(hours=7) and R.random() < 0.12:
                pasos += [R.choice(['evolucion', 'observacion']) for _ in range(R.randint(5, 8))]   # urgencias largas: 6 o más notas
            elif R.random() < 0.3:
                pasos.append(R.choice(['evolucion', 'observacion']))
        grav = 'Grave' if c['color'] in ('rojo', 'naranja') else c['grav']
        for k3, t in enumerate(pasos):
            fh = c['fh'] + timedelta(minutes=30 + 40 * k3)
            if c['egreso_urg'] and fh > c['egreso_urg']:
                if k3 > 0:
                    break
                fh = c['egreso_urg']                            # una urgencia de menos de 30 minutos (defunción poco después de llegar): la nota inicial va al egreso
            nota(p, t, c['medico'], fh, texto_sintomas(c), c['dx'], grav, e, c)
        if c.get('x16') and c['egreso_urg']:
            nota(p, 'observacion', c['medico'], c['fh'] + timedelta(hours=25), texto_sintomas(c), c['dx'], grav, e, c)
        if c['estado'] == 'atendida' and c['destino'] != 'defuncion':
            t = 'referencia_traslado' if c['destino'] in ('traslado', 'hospitalizacion') else 'egreso'
            fh = max(c['egreso_urg'] - timedelta(minutes=10), c['fh'] + timedelta(minutes=31))
            nota(p, t, c['medico'], min(fh, c['egreso_urg']), texto_sintomas(c), c['dx'],
                 'Moderada' if grav == 'Grave' else 'Leve', e, c)

    # X19: signos vitales en la frontera de las reglas de sql/36 (obesidad mórbida, cetoacidosis, desaturación, hipotermia)
    urgencia_de = {c['id'] for c in citas if c['tipo'] == 'urgencia'}
    sv = filas['signos_vitales']
    en_urg = [i for i, f in enumerate(sv) if f[1] in urgencia_de]
    adultos = {c['id'] for c in citas if edad(personas[c['p']]['nac'], c['fh'].date()) >= 20}
    en_cons = [i for i, f in enumerate(sv) if f[1] not in urgencia_de and f[1] in adultos and f[3] is not None]
    tomados = set()
    for caso, lista in (('peso', en_cons), ('glu', en_urg), ('sat', en_urg), ('temp', en_urg)):
        libres = [x for x in lista if x not in tomados]
        for i in R.sample(libres, min(3, len(libres))):          # un estado chico puede no tener tres tomas de la situación
            tomados.add(i)
            f = list(sv[i])
            if caso == 'peso':
                f[3] = round(R.uniform(250, 300), 1)                 # lo extremo va en el peso: la talla del adulto no cambia
            elif caso == 'glu':
                f[10] = R.randint(700, 800)
            elif caso == 'sat':
                f[11] = R.randint(60, 69)
            else:
                f[7] = round(R.uniform(32.0, 34.9), 1)
            sv[i] = tuple(f)

    # ------------------------------------------------------------------ afiliaciones y registros con ID
    for p in sorted(afil):
        for f in afil[p]:
            f[0] = len(filas['afiliacion']) + 1
            filas['afiliacion'].append(f)
    registros.sort(key=lambda r: (r[4], r[1], r[2]))
    for i, r in enumerate(registros, 1):
        r[0] = i

    # ------------------------------------------------------------------ incapacidades
    for c in citas:                                             # en orden: cada serie empieza con su inicial
        if 'incap' not in c or c['estado'] != 'atendida':
            continue
        tipo, ramo, inicio, dias = c['incap']
        filas['incapacidad'].append((len(filas['incapacidad']) + 1, c['id'], '', ramo, tipo, c['fh'].date(), inicio, dias))

    # ------------------------------------------------------------------ cierre de adscripciones
    for p, info in personas.items():
        if info['muerte']:
            for a in adscripciones[p]:
                if a[5] is None:
                    a[5] = info['muerte']
        elif not cubierto(p, HOY):
            ultimo = cobertura[p][-1][1] if cobertura[p] else None
            if ultimo and ultimo < HOY - timedelta(days=365) and R.random() < 0.4:   # sin derecho hace más de un año
                for a in adscripciones[p]:
                    if a[5] is None:
                        a[5] = max(ultimo, a[4])
                # se cierran también sus registros, como beneficiario y como titular (el derecho ya había terminado)
                for r in reg_de[p] + reg_titular[p]:
                    if r[5] is None or r[5] > ultimo:
                        r[5] = max(ultimo, r[4])
    # ------------------------------------------------------------------ dos registros por persona
    # Quien cotiza y además es (o fue) beneficiario tiene dos registros con la misma CURP y los mismos datos: el de
    # asegurado (su NSS y sus afiliaciones) y el de beneficiario (el NSS de su titular), cada uno con su expediente y su
    # adscripción. Cada cita va al registro que daba el derecho ese día: el propio si su afiliación lo cubría; si no, el
    # de beneficiario.
    gemelo, registro_de_cita = {}, {}                           # registro de beneficiario -> registro de asegurado
    for p in [x for x in sorted(personas) if afil.get(x) and reg_de.get(x)]:
        q = max(personas) + 1
        personas[q], sangre[q], gemelo[q] = dict(personas[p], id=q), sangre[p], p
        reg_de[q] = reg_de.pop(p)
        for r in reg_de[q]:
            r[2] = q
        propia = cob_propia[p]
        for c in filas['cita']:
            if c[1] == p and not any(a <= c[4].date() <= b for a, b in propia):
                registro_de_cita[c[0]] = q
        # adscripción de cada registro: la del hogar, recortada a su periodo de derecho
        abiertos = [r[5] for r in reg_de[q]]
        inicio_q, fin_q = min(r[4] for r in reg_de[q]), None if None in abiertos else max(abiertos)
        inicio_p = min(a[5] for a in afil[p])
        copia = []
        for a in adscripciones[p]:
            ini, fin = max(a[4], inicio_q), min(x for x in (a[5], fin_q) if x) if (a[5] or fin_q) else None
            if fin is None or ini <= fin:
                copia.append([0, q, a[2], a[3], ini, fin])
        recortadas = [[a[0], a[1], a[2], a[3], max(a[4], inicio_p), a[5]] for a in adscripciones[p]
                      if a[5] is None or a[5] >= inicio_p]
        adscripciones[p] = recortadas or [[0, p, *adscripciones[p][-1][2:4], inicio_p, adscripciones[p][-1][5]]]
        adscripciones[q] = copia or [[0, q, *adscripciones[p][-1][2:4], inicio_q, fin_q]]
    if gemelo:
        # la cita en que se realiza un estudio va al registro de la cita que lo pidió, si ese registro aún daba el
        # derecho el día del estudio; si no (dejó de ser beneficiario entre la orden y el estudio), se queda en el que lo
        # daba ese día: es el mismo paciente (la solicitud y la cita del estudio se comparan por CURP)
        def con_derecho(reg, dia):
            tramos = (cob_propia[reg] if reg not in gemelo else
                      [t for r in reg_de[reg] for t in cruzar([[r[4], r[5] or FIN_ABIERTO]], cob_propia[r[1]])])
            return any(a <= dia <= b for a, b in tramos)
        pide = {x[0]: x[1] for x in filas['solicitud_estudio']}
        cita_de = {c[0]: c for c in filas['cita']}
        for x in filas['detalle_solicitud']:
            origen = pide[x[1]]
            if x[3] is not None and x[3] != origen:
                reg = registro_de_cita.get(origen, cita_de[origen][1])
                if not con_derecho(reg, cita_de[x[3]][4].date()):
                    continue
                if origen in registro_de_cita:
                    registro_de_cita[x[3]] = registro_de_cita[origen]
                else:
                    registro_de_cita.pop(x[3], None)
        filas['cita'] = [(c[0], registro_de_cita.get(c[0], c[1]), *c[2:]) for c in filas['cita']]
        filas['nota_medica'] = [(n[0], n[1], registro_de_cita.get(n[1], n[2]), *n[3:]) for n in filas['nota_medica']]
        apertura = {x[0]: x for x in filas['expediente']}
        primera_de = {}
        for c in sorted(filas['cita'], key=lambda c: c[4]):
            primera_de.setdefault(c[1], c[4].date())
        for q, p in gemelo.items():
            for x, desde in ((p, min(a[5] for a in afil[p])), (q, min(r[4] for r in reg_de[q]))):
                tope = min(primera_de.get(x, HOY), HOY)
                apertura[x] = (x, x, fecha_entre(min(max(personas[x]['nac'], desde), tope), tope))
        filas['expediente'] = [apertura[x] for x in sorted(apertura)]

    for p in sorted(adscripciones):
        for a in adscripciones[p]:
            a[0] = len(filas['adscripcion']) + 1
            filas['adscripcion'].append(a)

    # ------------------------------------------------------------------ beneficiarios y derechohabientes
    ultimo_registro = {}                                        # una fila por titular y familiar: el más reciente
    for r in registros:                                         # ya vienen en orden de alta
        ultimo_registro[(r[1], r[2])] = r
    filas['beneficiario'] = [(i, r[1], r[2], r[3], r[4], r[5]) for i, r in enumerate(ultimo_registro.values(), 1)]
    manda = {}                  # registro más reciente de cada familiar (fecha de alta, luego ID): da NSS y agregado
    for b in filas['beneficiario']:
        if b[2] not in manda or (b[4], b[0]) > (manda[b[2]][4], manda[b[2]][0]):
            manda[b[2]] = b
    contacto = {}
    sin_ap2, sin_sangre = set(), set()
    for p, info in sorted(personas.items()):
        raiz = gemelo.get(p, p)
        if raiz == p:
            tiene_madre = any(r[3] == 'MADR' for r in reg_titular.get(p, ()))
            if R2.random() < 0.012 and not tiene_madre and info['rol'] in ('titular', 'pareja', 'padre') and not info.get('curp_fija'):
                sin_ap2.add(p)
            if p in sin_sangre0:
                sin_sangre.add(p)
    for q, p in gemelo.items():
        if p in sin_ap2:
            sin_ap2.add(q)
        if p in sin_sangre:
            sin_sangre.add(q)
    for p, info in personas.items():
        d = info['hogar']['dir']
        if p in gemelo:                                         # segundo registro: los datos de la misma persona
            nacio, tel, mail = contacto[gemelo[p]]
        else:
            nacio = estado if R.random() < 0.78 else R.choice(otros_estados or [estado])
            tel = None
            if R.random() < 0.7:
                tel = telefono()
                if R.random() < 0.2:
                    telefono()  # sorteo descartado: conserva la secuencia de R y, con ella, los mismos CSV
            anios_corte = edad(info['nac'])
            mail = (correo(info['nom'], info['ap1'], R2.randrange(10, 1000), R2.choice(['example.com', 'example.net']))
                    if R2.random() < (0.65 if anios_corte >= 18 else 0.35 if anios_corte >= 12 else 0) else None)
            if info.get('x10'):
                tel = mail = None
            contacto[p] = (nacio, tel, mail)
        # el NSS y el agregado médico se completan al unir (el NSS es único nacional): quien cotiza (registro de
        # asegurado) lleva sus años de alta y nacimiento; su familiar (registro de beneficiario), '=' y el ID del
        # titular de su registro más reciente, de quien hereda el NSS, y el parentesco de ese registro
        propias = [a[5] for a in afil.get(p, [])]
        altas_ = propias + [r[4] for r in reg_de.get(p, [])]
        if propias:
            numero, calidad_ = f'{min(propias):%y}{info["nac"]:%y}', calidad[p]
        else:
            numero, calidad_ = f'={manda[p][1]}', manda[p][3]
        agregado = f'{"M" if info["sexo"] == "H" else "F"}{info["nac"]:%Y}{calidad_}'
        filas['derechohabiente'].append((p, numero, agregado,
                                         f'={gemelo[p]}' if p in gemelo else      # la CURP de su otro registro
                                         f'!{info["curp_fija"]}' if info.get('curp_fija') else
                                         curp_base(info['nom'], info['ap1'], None if p in sin_ap2 else info['ap2'], info['nac'], info['sexo']),
                                         info['nom'], info['ap1'], None if p in sin_ap2 else info['ap2'], info['sexo'], info['nac'], nacio,
                                         min(altas_), info['muerte'], None if p in sin_sangre else sangre[p], *d, tel, mail))

    validar_estado(filas, personas, calidad)

    # ------------------------------------------------------------------ escritura de las partes
    carpeta = os.path.join(PARTES, f'{k:02d}')
    os.makedirs(carpeta, exist_ok=True)
    for tabla, columnas, por_estado in PLAN:
        if not por_estado:
            continue
        ancho = len(columnas.split())
        lista = filas[tabla]
        assert all(len(f) == ancho for f in lista), tabla
        with open(os.path.join(carpeta, tabla + '.csv'), 'w', newline='', encoding='utf-8') as f:
            csv.writer(f, lineterminator='\n').writerows(lista)
    conteo = {'P': len(personas)}
    conteo.update({e: len(filas[e]) for e in ENTIDADES})
    return k, conteo


def tipo_de(clave):
    """Tipo de asegurado (fin del agregado médico) de una modalidad: estudiante (32), Seguro de Salud para la Familia
    (33), pensionado (PE); del resto, ordinario si es de régimen obligatorio y voluntario si no."""
    return ({'32': 'ES', '33': 'FA', 'PE': 'PE'}.get(clave)
            or ('OR' if G.modalidad[clave] in G.obligatorias else 'VO'))


def validar_estado(filas, personas, calidad):
    """Reglas sobre los datos de un estado, antes de escribirlos: las mismas que revisa
    sql/13 (fn_exigir_reglas) al cargar. Si algo no cumple, el generador se detiene."""
    # parentesco con clave válida; el tipo de asegurado coincide con la modalidad de su afiliación más reciente
    claves = {'CONY', 'CONC', 'UCIV', 'HIJO', 'HEST', 'HINC', 'PADR', 'MADR'}
    assert all(r[3] in claves for r in filas['beneficiario'])
    clave_de = {v: c for c, v in G.modalidad.items()}
    ultima = {}
    for a in filas['afiliacion']:
        if a[1] not in ultima or (a[7] is None, a[5], -a[0]) > (ultima[a[1]][7] is None, ultima[a[1]][5], -ultima[a[1]][0]):
            ultima[a[1]] = a
    for p, a in ultima.items():
        tipo = tipo_de(clave_de[a[3]])
        assert tipo == calidad[p], (p, tipo, calidad[p])
    # seguro facultativo: con fin de vigencia y sin otra afiliación propia a la vez (salvo la continuación voluntaria)
    por_persona = defaultdict(list)
    for a in filas['afiliacion']:
        por_persona[a[1]].append(a)
    termina = (lambda a: min(a[7] or date.max, a[6] or date.max))
    for p, lista in por_persona.items():
        for a in lista:
            if clave_de[a[3]] == '32':
                assert a[6] is not None, a
                assert not any(b is not a and clave_de[b[3]] != '40' and b[5] < termina(a) and a[5] < termina(b)
                               for b in lista), p
    # incapacidades: la subsecuente continúa sin hueco una del mismo ramo y cada cita expide a lo más una
    cita = {c[0]: c for c in filas['cita']}
    con_ingreso = {i[1] for i in filas['ingreso']}
    # cada consulta o urgencia cae en el turno de su médico (la cita de un ingreso es la hospitalización, no una consulta)
    assert all(c[4].hour in HORAS_TURNO[G.turno_de[c[3]]] for c in filas['cita'] if c[3] is not None and c[0] not in con_ingreso)
    por_cita, fines = defaultdict(int), defaultdict(set)
    for i in filas['incapacidad']:
        por_cita[i[1]] += 1
        fines[(cita[i[1]][1], i[3])].add(i[6] + timedelta(days=i[7] - 1))
    for i in filas['incapacidad']:
        suyas = fines[(cita[i[1]][1], i[3])]
        assert i[4] != 'SUB' or i[6] - timedelta(days=1) in suyas, i
        assert i[4] != 'REC' or any(f < i[6] for f in suyas), i
    assert all(n == 1 or c in con_ingreso for c, n in por_cita.items())
    # una defunción en urgencias o en el hospital lleva la fecha de defunción de la persona
    ingreso_de = {i[0]: i[1] for i in filas['ingreso']}
    muertes = [(c[0], c[7]) for c in filas['cita'] if c[8] == 'defuncion']
    muertes += [(ingreso_de[e[1]], e[2]) for e in filas['egreso'] if e[3] == 'defuncion']
    assert all(personas[cita[c][1]]['muerte'] == cuando.date() for c, cuando in muertes)
    # cada resultado, del renglón que corresponde al sexo y a la edad del paciente el día de la orden
    renglon = {par['parametro_id']: par for rs in G.renglones.values() for _, par in rs}
    solicitud = {s[0]: s for s in filas['solicitud_estudio']}
    detalle = {d[0]: d for d in filas['detalle_solicitud']}
    for r in filas['resultado']:
        s = solicitud[detalle[r[1]][1]]
        persona = personas[cita[s[1]][1]]
        assert aplica_parametro(renglon[r[2]], persona['sexo'], edad(persona['nac'], s[3])), r   # s[3]: fecha_orden


def columnas_de(tabla):
    return next(c.split() for t, c, _ in PLAN if t == tabla)


# ---------------------------------------------------------------------------------------------- unión
def unir_tabla(args):
    """Junta las partes de una tabla en un solo CSV con los IDs definitivos."""
    tabla, desplazamientos, n_estados = args
    columnas = columnas_de(tabla)
    mover = [(columnas.index(col), ent) for col, ent in DESPLAZA.get(tabla, {}).items()]
    rnd = random.Random(f'{SEMILLA}:{tabla}')
    usados, consecutivo = set(), defaultdict(int)
    es_persona = tabla == 'derechohabiente'
    i_nss, i_agregado, i_curp, i_nac = ((columnas.index(c) for c in ('nss', 'agregado_medico', 'curp', 'fecha_nacimiento'))
                                        if es_persona else (None,) * 4)
    agregados = set()
    filas = 0
    with open(os.path.join(CARPETA, tabla + '.csv'), 'w', newline='', encoding='utf-8') as salida:
        w = csv.writer(salida, lineterminator='\n')
        encabezado, convertir = publicar(tabla, columnas)
        w.writerow(encabezado)
        for k in range(n_estados):
            ruta = os.path.join(PARTES, f'{k:02d}', tabla + '.csv')
            if not os.path.exists(ruta):
                continue
            off = desplazamientos[k]
            with open(ruta, newline='', encoding='utf-8') as f:
                parte = csv.reader(f)
                if es_persona:                                  # primero quienes cotizan; sus familiares heredan el NSS
                    parte = list(parte)
                    numeros = {x[0]: nss(x[i_nss], consecutivo) for x in parte if x[i_nss][0] != '='}
                    for x in parte:
                        x[i_nss] = numeros[x[i_nss][1:] if x[i_nss][0] == '=' else x[0]]
                curp_local = {}                                 # ID local -> CURP (el segundo registro la repite)
                for fila in parte:
                    for i, ent in mover:
                        if fila[i]:
                            fila[i] = str(int(fila[i]) + off.get(ent, 0))
                    if es_persona:
                        if fila[i_curp][0] == '=':
                            fila[i_curp] = curp_local[int(fila[i_curp][1:])]
                        elif fila[i_curp][0] == '!':            # la de un empleado que también es derechohabiente
                            fila[i_curp] = fila[i_curp][1:]
                            usados.add(fila[i_curp][:17])
                        else:
                            fila[i_curp] = curp_completa(fila[i_curp], int(fila[i_nac][:4]), usados, rnd)
                        curp_local[int(fila[0]) - off.get('P', 0)] = fila[i_curp]
                        n = 1                                   # número que distingue a dos iguales en el mismo NSS
                        while (fila[i_nss], n, fila[i_agregado]) in agregados:
                            n += 1
                        agregados.add((fila[i_nss], n, fila[i_agregado]))
                        fila[i_agregado] = f'{n}{fila[i_agregado]}'
                    elif tabla == 'detalle_solicitud' and fila[11]:
                        fila[11] = f'ficticio/gabinete/{int(fila[0]):08d}.{fila[11]}'
                    w.writerow(convertir(fila))
                    filas += 1
    return tabla, filas


def nss(anios_, consecutivo):
    """NSS de 11 dígitos: subdelegación '00' (ficticia), año de alta, año de nacimiento, consecutivo y dígito."""
    alta, nac = int(anios_[:2]), anios_[2:]
    for k in range(100):                                        # si se agota el consecutivo, el año de alta siguiente
        prefijo = f'00{(alta + k) % 100:02d}{nac}'
        if consecutivo[prefijo] < 10000:
            n10 = f'{prefijo}{consecutivo[prefijo]:04d}'
            consecutivo[prefijo] += 1
            return n10 + digito_luhn(n10)
    raise RuntimeError('Sin NSS libres')


def escribir_sql(carga, n, salida=None):
    """El script de carga de sql/: la básica inserta con todo activo; la masiva, como pg_restore. Ambas exigen
    todas las reglas (fn_exigir_reglas) antes del COMMIT: si algo no cumple, no se guarda nada.
    Con una carpeta de salida (pruebas), el script es carga.sql en esa carpeta y sus rutas son las de esa carpeta."""
    script, carpeta = CARGAS[carga]['script'], CARGAS[carga]['carpeta']
    if salida:
        carpeta = os.path.relpath(salida, RAIZ) if os.path.commonpath([salida, RAIZ]) == RAIZ else salida
        carpeta = carpeta.replace(os.sep, '/')
        script = f'{carpeta}/carga.sql'
    else:
        carpeta = f'datos/{carpeta}'
    tablas = [t for t, _, _ in PLAN]
    sql = [f'-- Carga {carga.upper()} de datos ficticios: {n:,} derechohabientes ({len(tablas)} tablas)',
           '-- ARCHIVO GENERADO por datos/generar_datos_inventados.py. Ejecutar desde la carpeta raíz del proyecto,',
           '-- en una base con la estructura (sql/instalar_esquema.sql) y los catálogos depurados (sql/20):',
           f'--   psql -v ON_ERROR_STOP=1 -d imss -f {script if salida else "sql/" + script}']
    if carga == 'basica':
        sql += ['-- Cada fila entra con todo activo: llaves primarias, UNIQUE, CHECK, llaves foráneas y las validaciones',
                '-- de los disparadores. En modo carga (imss.carga) no corren los automáticos: los CSV ya traen los',
                '-- expedientes y notas que crearían (docs/disparadores.md). Antes del COMMIT, fn_exigir_reglas',
                '-- revisa además las cardinalidades del E-R y la coherencia entre módulos. Si algo falla, no se guarda nada.',
                r'\set ON_ERROR_STOP on', "SET client_encoding = 'UTF8';", 'BEGIN;', "SET LOCAL imss.carga = 'on';", '']
    else:
        lista = ', '.join(f"'{t}'" for t in tablas)
        sql += ['-- Volumen grande: fn_carga_masiva_inicio quita las llaves foráneas y los índices secundarios de estas',
                '-- tablas y apaga sus disparadores (llaves primarias, UNIQUE y CHECK siguen activos); fn_carga_masiva_fin',
                '-- los repone (la base revisa cada llave contra todas las filas) y exige todas las reglas en bloque',
                '-- (fn_exigir_reglas: disparadores, cardinalidades del E-R y coherencia). Si algo falla, no se guarda nada.',
                r'\set ON_ERROR_STOP on', "SET client_encoding = 'UTF8';", "SET maintenance_work_mem = '1GB';",
                'SET synchronous_commit = off;', 'BEGIN;', "SET LOCAL imss.carga = 'on';", '',
                f'DO $$ BEGIN PERFORM fn_carga_masiva_inicio(ARRAY[{lista}]::regclass[]); END $$;', '']
    for tabla, columnas, _ in PLAN:
        sql.append(f"\\echo '  {tabla}'")
        sql.append(f"\\copy {tabla} ({', '.join(publicar(tabla, columnas.split())[0])}) FROM '{carpeta}/{tabla}.csv' "
                   f"WITH (FORMAT csv, HEADER true)")
    # bloques DO con PERFORM: SQL puro, sin salida y sin \\g /dev/null (que no existe en psql de Windows)
    sql += ['', '-- Los IDs se insertaron explícitos: avanzar las secuencias.', 'DO $$', 'BEGIN']
    for tabla, col in IDENTIDADES:
        sql.append(f"    PERFORM setval(pg_get_serial_sequence('{tabla}', '{col}'), (SELECT max({col}) FROM {tabla}));")
    sql += ['END $$;']
    if carga == 'basica':
        sql += ['', f"ANALYZE {', '.join(tablas)};",
                r"\echo '  reglas del modelo (disparadores, cardinalidades y coherencia)'",
                'DO $$ BEGIN PERFORM fn_exigir_reglas(); END $$;', '', 'COMMIT;', '']
    else:
        sql += ['', r"\echo '  índices, llaves foráneas y reglas del modelo'",
                'DO $$ BEGIN PERFORM fn_carga_masiva_fin(); END $$;', '', 'COMMIT;', '']
    with open(os.path.join(RAIZ, script) if salida else os.path.join(RAIZ, 'sql', script), 'w', encoding='utf-8') as f:
        f.write('\n'.join(sql))


def iniciar(n, cobertura, casos_minimos):
    """Preparación determinista (catálogos, personal, casos por estado). Main la corre una vez y, donde no existe fork
    (Windows), cada proceso del Pool la repite con el mismo resultado: no borra archivos ni imprime."""
    globales = preparar(n, cobertura=cobertura)
    G.pequena = n < 20_000                                      # cargas chicas: más 33 y 40, para que las pruebas de sql/31 tengan caso
    G.casos_estado = {}                                         # estado -> casos que se generan ahí
    por_poblacion = sorted(G.estados, key=lambda e: -G.objetivo[e])
    G.casos_estado[por_poblacion[0]] = ['X1', 'X3', 'X12']             # los casos extremos de población (plan_por_etapas §13): siempre
    G.casos_estado[por_poblacion[1]] = ['X2', 'X4']
    G.casos_estado[por_poblacion[2]] = ['X9', 'X10']
    G.casos_estado[por_poblacion[0]].append('X6')
    G.casos_estado[por_poblacion[3]] = ['X5', 'X7', 'X8']
    if G.x20:
        G.casos_estado[G.x20[0][0]] = G.casos_estado.get(G.x20[0][0], []) + ['X20']
    if casos_minimos:
        G.casos_estado[por_poblacion[0]].append('D2')
        con_17 = next(e for e in por_poblacion if G.reg_vigente['17'].get(e))
        G.casos_estado.setdefault(con_17, []).append('17')
    return globales


def _iniciar_proceso(n, cobertura, casos_minimos, carpeta):
    """Initializer del Pool con 'spawn': el proceso nuevo no hereda G ni las carpetas."""
    global CARPETA, PARTES
    CARPETA = carpeta
    PARTES = os.path.join(CARPETA, '.partes')
    iniciar(n, cobertura, casos_minimos)


def contexto_pool(n, cobertura, casos_minimos):
    """(contexto, argumentos del Pool): fork donde existe (los procesos heredan G); si no, spawn con su initializer.
    IMSS_GEN_SPAWN=1 fuerza spawn (pruebas en Linux)."""
    if 'fork' in multiprocessing.get_all_start_methods() and not os.environ.get('IMSS_GEN_SPAWN'):
        return multiprocessing.get_context('fork'), {}
    os.environ.setdefault('PYTHONHASHSEED', '0')                # el orden de los conjuntos de texto debe ser el mismo en cada proceso
    return (multiprocessing.get_context('spawn'),
            {'initializer': _iniciar_proceso, 'initargs': (n, cobertura, casos_minimos, CARPETA)})


def main():
    global CARPETA, PARTES
    ap = argparse.ArgumentParser(description='Genera los datos ficticios de una carga (CSV y su script en sql/).')
    ap.add_argument('--casos-minimos', action='store_true',
                    help='forzar dos familias que con pocas personas no salen (titular de la modalidad 17 con beneficiarios; '
                         'hijo que cambia de titular el mismo día): pruebas chicas')
    ap.add_argument('--salida', help='carpeta para los CSV y su script (carga.sql), en vez de datos/csv_* y sql/: pruebas')
    ap.add_argument('--carga', choices=sorted(CARGAS), default='masiva',
                    help='basica: 5,000 derechohabientes, versionada en git; masiva: 1,000,000 (por omisión)')
    ap.add_argument('--derechohabientes', type=int, help='total de derechohabientes (por omisión, el de la carga)')
    ap.add_argument('--procesos', type=int, help='procesos en paralelo (por omisión, hasta 8; con --salida, uno)')
    a = ap.parse_args()
    a.procesos = a.procesos or (1 if a.salida else min(8, os.cpu_count() or 1))
    n = a.derechohabientes or CARGAS[a.carga]['derechohabientes']
    CARPETA = os.path.abspath(a.salida) if a.salida else os.path.join(RAIZ, 'datos', CARGAS[a.carga]['carpeta'])
    PARTES = os.path.join(CARPETA, '.partes')
    t0 = time.time()
    globales = iniciar(n, a.carga == 'masiva', a.casos_minimos)
    os.makedirs(CARPETA, exist_ok=True)
    for viejo in os.listdir(CARPETA):                           # todo lo de la carpeta es generado
        if viejo.endswith('.csv'):
            os.remove(os.path.join(CARPETA, viejo))
    shutil.rmtree(PARTES, ignore_errors=True)
    print(f'  {len(G.estados)} estados, {len(G.activas)} unidades activas, {len(globales["empleado"]):,} empleados '
          f'({time.time() - t0:.0f} s)', flush=True)

    ctx, args_pool = contexto_pool(n, a.carga == 'masiva', a.casos_minimos)
    orden = sorted(range(len(G.estados)), key=lambda x: -G.objetivo[G.estados[x]])
    conteos = {}
    with ctx.Pool(a.procesos, **args_pool) as pool:
        for k, conteo in pool.imap_unordered(generar_estado, orden):
            conteos[k] = conteo
            print(f'  {G.estados[k]:34} {conteo["P"]:>9,} derechohabientes {conteo.get("cita", 0):>10,} citas '
                  f'({time.time() - t0:.0f} s)', flush=True)

    desplazamientos, acumulado = [], defaultdict(int)
    for k in range(len(G.estados)):
        desplazamientos.append(dict(acumulado))
        for ent, cuantos in conteos[k].items():
            acumulado[ent] += cuantos
    for tabla, columnas, por_estado in PLAN:                    # tablas generadas una sola vez
        if not por_estado:
            with open(os.path.join(CARPETA, tabla + '.csv'), 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, lineterminator='\n')
                encabezado, convertir = publicar(tabla, columnas.split())
                w.writerow(encabezado)
                w.writerows(map(convertir, globales[tabla]))
    tareas = [(t, desplazamientos, len(G.estados)) for t, _, por_estado in PLAN if por_estado]
    tareas.sort(key=lambda x: -sum(os.path.getsize(os.path.join(PARTES, f'{k:02d}', x[0] + '.csv'))
                                   for k in range(len(G.estados))))
    with ctx.Pool(a.procesos, **args_pool) as pool:
        totales = dict(pool.imap_unordered(unir_tabla, tareas))
    shutil.rmtree(PARTES, ignore_errors=True)
    escribir_sql(a.carga, n, CARPETA if a.salida else None)  # personas (con su segundo registro hay más filas)

    total = 0
    for tabla, _, por_estado in PLAN:
        n = totales[tabla] if por_estado else len(globales[tabla])
        total += n
        print(f'  {tabla:48} {n:>11,}')
    print(f'  {"TOTAL":48} {total:>11,}   ({time.time() - t0:.0f} s)')


if __name__ == '__main__':
    main()

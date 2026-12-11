#!/usr/bin/env python3
"""Depura los catálogos de datos/fuentes (Parte-*.zip) y los deja, validados, en datos/catalogos/.

    python3 datos/depurar_catalogos.py              depura, escribe y valida
    python3 datos/depurar_catalogos.py --verificar  solo valida lo que ya está en datos/catalogos/

Fuentes: los Parte-*.zip de datos/fuentes/, que nunca se modifican, y datos/fuentes/complementos/, con lo que los zip
no traen y se escribe a mano (reglas de afiliación, clave RENAPO de cada estado, tiempos del triage). Nada se corrige
a mano en datos/catalogos/: se corrige aquí, con una regla que tiene nombre, y cada cambio queda en su bitacora.csv.
Documentación: docs/catalogos.md.

Tres salidas además de los catálogos:
    bitacora.csv       cada valor que se cambió: archivo, llave, columna, antes, después y la regla
    apartados/         filas que rompen una regla y no se pueden corregir sin una decisión; no se cargan
    observaciones.csv  lo dudoso que no rompe ninguna regla escrita; para revisar con el equipo

Al final se vuelven a leer los CSV escritos y se validan llaves, referencias, formatos y reglas de negocio. Si algo
no cumple, termina con error. Usa solo la biblioteca estándar de Python 3.9 o posterior.
"""
import argparse
import csv
import datetime as dt
import fnmatch
import io
import re
import shutil
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

AQUI = Path(__file__).resolve().parent            # datos/
RAIZ = AQUI.parent
FUENTES_DIR = AQUI / 'fuentes'                     # entregas del equipo (Parte-*.zip), sin tocar
HGZ_CON_HEMODINAMIA = 12                           # HGZ y HGR de mayor capacidad que además tienen Hemodinamia
COMPLEMENTOS = FUENTES_DIR / 'complementos'        # lo que se escribe a mano
SALIDA = AQUI / 'catalogos'                        # catálogos depurados: se regeneran completos
MARCA = '.generado_por_depurar'          # solo se borra una carpeta de salida que tenga esta marca

# Cada archivo de los zip se identifica por su RUTA dentro del zip, no solo por su nombre: crecimiento.csv y obesidad.csv
# existen con dos formatos y patron_*.csv con dos versiones. FUENTES: clave → (expresión regular de la ruta, columnas que
# debe traer). Un cambio de formato detiene todo. Si una clave aparece en varias partes manda la de número mayor, y la
# bitácora lo anota (regla precedencia_parte_mayor); dos archivos de la misma clave dentro de una parte es un error.
FUENTES = {
    'municipios': (r'(^|/)municipios\.csv$', 'clave_inegi,clave_estado,estado,clave_municipio,municipio'),
    'codigos_postales': (r'(^|/)codigos_postales\.csv$', 'codigo_postal,clave_inegi,municipio,estado,municipios_del_cp'),
    'patron': (r'(^|/)patron_\d[^/]*\.csv$', 'patron_id,rfc,razon_social,calle,numero_exterior,colonia,codigo_postal,ciudad,'
                                              'municipio,estado,telefono,correo_electronico'),
    'registro_patronal': (r'(^|/)registro_patronal_\d[^/]*\.csv$', 'registro_patronal_id,patron_id,subdelegacion_id,'
                                                                   'numero_registro,clase,fraccion,prima,estatus'),
    'afiliacion': (r'(^|/)afiliacion_\d[^/]*\.csv$', 'afiliacion_id,derechohabiente_id,registro_patronal_id,modalidad_clave,'
                                                     'puesto_trabajo,fecha_alta,fecha_fin_vigencia,fecha_baja'),
    'puestos': (r'(^|/)puestos\.csv$', 'fila_origen,modalidad,actividad_imss,puesto,codigo,descripcion,division,'
                                       'grupo_principal,subgrupo,nivel_codigo_sinco,alternativas_sinco'),
    'racerf': (r'(^|/)catalogo_actividades_racerf\.csv$', 'fraccion,actividad,clase'),
    'modalidad_regla': (r'(^|/)modulo_1/complementos/modalidad\.csv$', 'clave,regimen,registro,servicio_medico'),
    'registro_grupo': (r'(^|/)modulo_1/complementos/registro_grupo\.csv$', 'orden,grupo,rfc,razon_social,modalidades'),
    'pendiente_34_patron': (r'(^|/)pendiente_modalidad_34_patron\.csv$', 'patron_id,rfc,razon_social,calle,numero_exterior,'
                                                                        'colonia,codigo_postal,ciudad,municipio,estado,telefono,correo_electronico'),
    'pendiente_34_registro': (r'(^|/)pendiente_modalidad_34_registro_patronal\.csv$', 'registro_patronal_id,patron_id,'
                                                                                        'subdelegacion_id,numero_registro,clase,fraccion,prima,estatus'),
    'modalidad': (r'(^|/)06_modalidad\.csv$', 'clave,regimen,descripcion,permite_beneficiarios'),
    'organo_desconcentrado': (r'(^|/)(01_)?organo_desconcentrado\.csv$', 'organo_id,tipo,nombre,nombre_director,telefono,'
                                                                        'estado,especialidad_principal'),
    'subdelegacion': (r'(^|/)(09_)?subdelegacion\.csv$', 'subdelegacion_id,ooad_id,nombre,municipio,telefono'),
    'tipo_unidad_medica': (r'(^|/)(02_)?tipo_unidad_medica\.csv$', 'clave,nombre,nivel_atencion'),
    'unidad_medica': (r'(^|/)(10_)?unidad_medica\.csv$', 'unidad_medica_id,tipo_unidad_medica_clave,organo_id,numero_unidad,'
                                                       'nombre,hora_apertura,hora_cierre,calle,numero_exterior,colonia,'
                                                       'codigo_postal,ciudad,municipio,estado,telefono'),
    'area_unidad': (r'(^|/)(12_)?area_unidad\.csv$', 'area_unidad_id,unidad_medica_id,area_medica_id,piso_ala,estatus'),
    'area_medica': (r'(^|/)(03_)?area_medica\.csv$', 'area_medica_id,nombre,descripcion,categoria,admite_camas'),
    'estudio': (r'(^|/)(11_)?estudio\.csv$', 'estudio_id,area_medica_id,nombre,preparacion'),
    'parametro': (r'(^|/)(05_)?parametro\.csv$', 'parametro_id,nombre,unidad_medida,sexo,edad_min,edad_max,valor_ref_min,'
                                                 'valor_ref_max,valor_ref_texto'),
    'detalle_estudio': (r'(^|/)(13_)?detalle_estudio\.csv$', 'detalle_estudio_id,estudio_id,parametro_id'),
    'metodos': (r'(^|/)03_laboratorio_y_gabinete/metodos\.csv$', 'estudio,metodo,fuente'),
    'resultados': (r'(^|/)03_laboratorio_y_gabinete/resultados\.csv$', 'parametro,regla,patron,marcador'),
    'especialidad': (r'(^|/)(04_)?especialidad\.csv$', 'especialidad_id,nombre'),
    'medicamento_clave': (r'(^|/)medicamento_clave_final\.csv$', 'medicamento_id,nombre,presentacion,via_administracion,'
                                                                 'clave_cbm_final,fuente_clave,estado,claves_variantes,'
                                                                 'sustancia_cbm,riesgo_embarazo_cbm,nota'),
    'cbm_claves': (r'(^|/)cbm_claves\.csv$', None),
    'diagnostico': (r'(^|/)diagnostico\.csv$', 'diagnostico_id,clave_cie10,descripcion,categoria'),
    'sintoma': (r'(^|/)sintoma\.csv$', 'sintoma_id,descripcion,sistema_organo,gravedad_tipica'),
    'direcciones': (r'(^|/)direcciones\.csv$', 'direccion_id,calle,numero_exterior,numero_interior,colonia,codigo_postal,'
                                               'ciudad,municipio,estado'),
    'calendario_laboral': (r'(^|/)calendario_laboral\.csv$', 'fecha,anio,mes,dia_semana,es_descanso_semanal,festivo,'
                                                            'descanso_obligatorio_lft,es_dia_habil'),
    'dias_festivos': (r'(^|/)dias_festivos\.csv$', 'fecha,dia_semana,nombre,conmemora,fundamento,descanso_obligatorio_lft'),
    'triage_colores': (r'(^|/)05_urgencias_signos_vitales/triage_colores\.csv$', 'color,signo,minimo,maximo'),
    'triage_gravedad': (r'(^|/)05_urgencias_signos_vitales/triage_gravedad\.csv$', 'gravedad,rojo,naranja,amarillo,verde,azul'),
    'signos_vitales': (r'(^|/)05_urgencias_signos_vitales/signos_vitales\.csv$',
                       'edad_min,edad_max,sistolica_min,sistolica_max,diastolica_min,diastolica_max,fc_min,fc_max,fr_min,fr_max'),
    'crecimiento': (r'(^|/)05_urgencias_signos_vitales/crecimiento\.csv$', 'sexo,edad,talla_cm'),
    'imc_menores': (r'(^|/)05_urgencias_signos_vitales/imc_menores\.csv$',
                    'sexo,edad,imc_menos1de,imc_mediana,imc_mas1de,imc_mas2de,imc_mas3de'),
    'obesidad': (r'(^|/)05_urgencias_signos_vitales/obesidad\.csv$', 'grado,imc_min,imc_max,peso'),
    'triage_glasgow': (r'(^|/)ReglasNegocio/01_triage\.csv$', 'color,valor_minimo,valor_maximo'),   # sustituido por triage_colores
}

# CSV que se leen y se validan solo en su formato, pero no producen ningún catálogo: clave → (ruta, motivo). El motivo
# también va al manifiesto (uso «referencia»).
REFERENCIA = {
    'cambios_modulo_1': (r'(^|/)cambios_modulo_1\.csv$', 'los 1,464 cambios del equipo al módulo 1 (por qué cada fila es como es)'),
    'area_unidad_quitadas': (r'(^|/)area_unidad_filas_quitadas\.csv$', 'las 27 áreas de hospital que el equipo quitó de UMF'),
    'crecimiento_por_edad': (r'(^|/)ReglasNegocio/crecimiento\.csv$', 'peso, estatura e IMC por edad y sexo (M/F): formato distinto '
                             'del crecimiento.csv de urgencias (H/M); se decide en la fase 5 cuál usa el generador'),
    'obesidad_por_edad': (r'(^|/)ReglasNegocio/obesidad\.csv$', 'categorías de IMC por edad y sexo (M/F): cubre lo mismo que '
                          'imc_menores.csv y obesidad.csv; se decide en la fase 5 cuál usa el generador'),
    'triage_niveles': (r'(^|/)triage_niveles\.csv$', 'versión v18 del triage: la sustituye triage_colores.csv (Parte-1)'),
    'metodos_documentados': (r'(^|/)03_metodos_documentados\.csv$', 'respaldo documental (URL y página) del método de cada estudio'),
    'criterios_beta_hcg': (r'(^|/)03_criterios_beta_hcg\.csv$', 'criterios con fuente para la beta-hCG (embarazo u oncología)'),
    'criterios_gabinete': (r'(^|/)03_criterios_formato_gabinete\.csv$', 'criterios con fuente del formato de los estudios de gabinete'),
    'criterios_personal': (r'(^|/)03_criterios_personal\.csv$', 'criterios con fuente de quién realiza y firma cada estudio'),
    'criterios_tamizaje': (r'(^|/)03_criterios_tamizaje\.csv$', 'criterios con fuente de edad y sexo del tamizaje'),
}

# Columnas de cada salida, en orden. La carpeta es la del archivo dentro de datos/catalogos/.
SALIDAS = {
    'geografia/estado': 'clave,nombre,clave_renapo',
    'geografia/municipio': 'clave,estado_clave,nombre',
    'geografia/codigo_postal': 'codigo_postal,municipio_clave',
    'geografia/direccion': FUENTES['direcciones'][1],
    'organizacion/area_medica': 'area_medica_id,nombre,descripcion,categoria,admite_camas',
    'organizacion/organo_desconcentrado': 'organo_desconcentrado_id,tipo,nombre,nombre_director,telefono,estado,'
                                          'especialidad_principal',
    'organizacion/subdelegacion': 'subdelegacion_id,organo_desconcentrado_id,nombre,municipio,telefono',
    'organizacion/tipo_unidad_medica': 'tipo_unidad_medica_id,nombre,nivel_atencion',
    'organizacion/unidad_medica': 'unidad_medica_id,tipo_unidad_medica_id,organo_desconcentrado_id,numero_unidad,nombre,'
                                  'hora_apertura,hora_cierre,calle,numero_exterior,colonia,codigo_postal,ciudad,municipio,'
                                  'estado,telefono',
    'organizacion/area_unidad': FUENTES['area_unidad'][1],
    'afiliacion/patron': FUENTES['patron'][1],
    'afiliacion/registro_patronal': FUENTES['registro_patronal'][1],
    'afiliacion/fraccion': 'fraccion,clase',
    'afiliacion/afiliacion': FUENTES['afiliacion'][1].replace('modalidad_clave', 'modalidad_id'),
    'afiliacion/ocupacion_sinco': 'codigo,descripcion',
    'afiliacion/puesto': 'puesto,modalidad,actividad,codigo_sinco,alternativas_sinco,origen',
    'afiliacion/modalidad': 'modalidad_id,regimen,descripcion,permite_beneficiarios',
    'laboratorio/estudio': 'estudio_id,clave,nombre,nivel_atencion_minimo,preparacion',
    'laboratorio/estudio_area': 'estudio_id,area_medica_id',
    'clinica/medicamento_zip': 'medicamento_id,clave,grupo,nivel_atencion,riesgo_cbm',
    'laboratorio/estudio_laboratorio': 'estudio_id,grupo,muestra',
    'laboratorio/estudio_gabinete': 'estudio_id,modalidad,medio_contraste',
    'laboratorio/equivalencia_estudio': 'estudio_proyecto_id,nombre_proyecto,estudio_ids,tipo_equivalencia',
    'laboratorio/parametro': FUENTES['parametro'][1],
    'laboratorio/detalle_estudio': FUENTES['detalle_estudio'][1],
    'clinica/especialidad': FUENTES['especialidad'][1],
    'clinica/medicamento': 'medicamento_id,nombre,presentacion,via_administracion',
    'clinica/farmacia': 'farmacia_id,area_unidad_id,nombre',
    'clinica/diagnostico': FUENTES['diagnostico'][1],
    'clinica/sintoma': FUENTES['sintoma'][1],
    'clinica/triage_color': 'color,prioridad,tiempo_maximo_min,fuente',
    'clinica/triage_signo': 'color,signo,minimo,maximo',
    'clinica/triage_gravedad': 'gravedad,color,porcentaje',
    'clinica/signos_normales_menores': FUENTES['signos_vitales'][1],
    'clinica/crecimiento': FUENTES['crecimiento'][1],
    'clinica/imc_menores': FUENTES['imc_menores'][1],
    'clinica/obesidad': 'grado,imc_min,imc_max,porcentaje',
    'reglas/modalidad': 'modalidad_id,regimen,registro,servicio_medico',
    'reglas/registro_grupo': 'orden,grupo,rfc,razon_social,modalidades',
    'reglas/parametros': 'nombre,valor,descripcion',
    'reglas/metodos': 'clave,estudio,metodo,fuente',
    'reglas/resultados': FUENTES['resultados'][1],
    'reglas/calendario_laboral': FUENTES['calendario_laboral'][1],
    'reglas/dias_festivos': FUENTES['dias_festivos'][1],
    'apartados/patron': 'motivo,' + FUENTES['patron'][1],
    'apartados/registro_patronal': 'motivo,' + FUENTES['registro_patronal'][1],
    'apartados/afiliacion': 'motivo,' + FUENTES['afiliacion'][1].replace('modalidad_clave', 'modalidad_id'),
    'apartados/direccion': 'motivo,' + FUENTES['direcciones'][1],
    'bitacora': 'archivo,llave,columna,antes,despues,regla',
    'observaciones': 'tipo,archivo,llave,detalle',
    'manifiesto': 'archivo,uso,tabla,filas,origen,descripcion',
}

# Tablas del modelo v20 que se cargan desde datos/catalogos/ (sql/20): salida → tabla. El archivo trae exactamente las
# columnas de su tabla y en ese orden; el validador lo comprueba contra COLUMNAS_TABLA.
CARGA = {
    'organizacion/organo_desconcentrado': 'organo_desconcentrado', 'organizacion/tipo_unidad_medica': 'tipo_unidad_medica',
    'organizacion/area_medica': 'area_medica', 'clinica/especialidad': 'especialidad', 'laboratorio/parametro': 'parametro',
    'afiliacion/modalidad': 'modalidad', 'clinica/medicamento': 'medicamento', 'afiliacion/patron': 'patron',
    'organizacion/subdelegacion': 'subdelegacion', 'organizacion/unidad_medica': 'unidad_medica',
    'laboratorio/estudio': 'estudio', 'laboratorio/estudio_laboratorio': 'estudio_laboratorio',
    'laboratorio/estudio_gabinete': 'estudio_gabinete', 'organizacion/area_unidad': 'area_unidad',
    'laboratorio/detalle_estudio': 'detalle_estudio', 'afiliacion/registro_patronal': 'registro_patronal',
    'clinica/farmacia': 'farmacia',
}   # en este orden se cargan (llaves foráneas)
# K2 (plan §18.3, H8/H9): claves cuya muestra venía como «suero o plasma» y es otra
MUESTRA_CORREGIDA = {'40.07.002': 'según el sitio', '40.07.003': 'según el sitio', '40.07.009': 'según el sitio',
                     '40.07.010': 'según el sitio', '40.23.005': 'orina'}
# K2: en los perfiles del proyecto (varias claves), la clave que mide cada parámetro. Los parámetros de los estudios «uno a uno»
# van a su clave sin pasar por aquí.
PARAMETRO_CLAVE = {
    'INR (Índice Internacional Normalizado)': '40.03.001', 'Tiempo de Protrombina (TP)': '40.03.001',
    'Tiempo de Tromboplastina Parcial Activada (TTPa)': '40.03.002',
    'Glucosa Sérica en Ayunas': '40.01.017', 'Urea Sérica': '40.01.002', 'Nitrógeno Ureico en Sangre (BUN)': '40.01.002',
    'Creatinina Sérica': '40.01.003', 'Tasa de Filtración Glomerular Estimada (TFGe CKD-EPI)': '40.01.003',
    'Ácido Úrico Sérico': '40.01.001', 'Colesterol Total': '40.01.018', 'Colesterol HDL': '40.01.019',
    'Colesterol LDL': '40.01.020', 'Colesterol VLDL': '40.01.021', 'Triglicéridos': '40.01.021',
    'Índice Aterogénico (Colesterol Total / HDL)': '40.01.019',
    'Alanina Aminotransferasa (ALT / TGP)': '40.01.013', 'Aspartato Aminotransferasa (AST / TGO)': '40.01.012',
    'Albúmina Sérica': '40.01.007', 'Bilirrubina Directa (Conjugada)': '40.01.008',
    'Bilirrubina Indirecta (No Conjugada)': '40.01.009', 'Bilirrubina Total': '40.01.009',
    'Deshidrogenasa Láctica (DHL)': '40.01.014', 'Fosfatasa Alcalina (FA)': '40.01.010',
    'Gamma Glutamil Transferasa (GGT)': '40.01.011', 'Proteínas Totales': '40.01.005', 'Globulinas Séricas': '40.01.005',
    'Relación Albúmina / Globulina (A/G)': '40.01.007',
    'Calcio Sérico Total (Ca)': '40.01.029', 'Cloro Sérico (Cl-)': '40.01.028', 'Fósforo Sérico (P)': '40.01.030',
    'Magnesio Sérico (Mg)': '40.01.031', 'Potasio Sérico (K+)': '40.01.026', 'Sodio Sérico (Na+)': '40.01.027',
    'Amilasa Sérica': '40.01.015', 'Lipasa Sérica': '40.01.016',
    'Capacidad Total de Fijación de Hierro (CTFH)': '40.01.035', 'Ferritina Sérica': '40.01.033', 'Hierro Sérico': '40.01.032',
    'Porcentaje de Saturación de Transferrina': '40.01.034',
    'Creatinquinasa Fracción MB (CK-MB)': '40.01.024', 'Creatinquinasa Total (CK)': '40.01.023',
    'Péptido Natriurético Tipo B (NT-proBNP)': '40.09.005', 'Troponina I de Alta Sensibilidad': '40.09.001',
    'Hormona Estimulante de Tiroides (TSH)': '40.09.009', 'Tiroxina Libre (T4 Libre)': '40.09.013',
    'Tiroxina Total (T4 Total)': '40.09.014', 'Triyodotironina Libre (T3 Libre)': '40.09.010',
    'Triyodotironina Total (T3 Total)': '40.09.011', 'Insulina Basal': '40.09.039', 'Índice HOMA-IR': '40.09.039',
    'Microalbuminuria en Orina': '40.01.004', 'Relación Albúmina / Creatinina Urinaria (RAC)': '40.01.004',
    'Antígeno de Superficie Hepatitis B (HBsAg)': '40.12.016', 'Anticuerpos Totales Anti-Hepatitis C (Anti-VHC)': '40.12.022',
    'Antiestreptolisina O (ASLO)': '40.08.009', 'Factor Reumatoide (FR) Cuantitativo': '40.08.006',
    'Proteína C Reactiva (PCR) Cuantitativa': '40.08.008', 'Velocidad de Sedimentación Globular (VSG)': 'LAB-C01',
    'Antígeno Prostático Específico Total (APE)': '40.10.007', 'Fracción Libre de APE (%)': '40.10.008',
    'Anticuerpos Anti-VIH 1 y 2 / Antígeno p24': '40.12.026', 'Factor Rh (Antígeno D)': 'LAB-C03', 'Grupo Sanguíneo ABO': 'LAB-C03',
    'Glucosa en Orina': '40.05.001', 'Leucocitos en Sedimento Urinario': '40.05.001', 'Nitritos en Orina': '40.05.001',
    'Proteínas en Orina': '40.05.001', 'Hematocrito': '40.02.001', 'Hemoglobina': '40.02.001', 'Leucocitos Totales': '40.02.001',
    'Plaquetas': '40.02.001', 'VDRL (Anticuerpos Reagínicos)': '40.12.072',
    'Desarrollo Bacteriano en Urocultivo': '40.07.001', 'Desarrollo Microbiano en Exudado Faríngeo': '40.07.001',
    'Desarrollo Enteropatógeno en Coprocultivo': '40.07.001', 'Sensibilidad Antimicrobiana (Antibiograma)': '40.07.003',
}

# K2: preparación de los estudios de laboratorio que no vienen de un estudio del proyecto (inventada, coherente por grupo y muestra)
PREP_AYUNO = 'Ayuno de 8 horas; presentarse con solicitud médica vigente y carnet'
PREP_NINGUNA = 'Sin preparación especial; presentarse con solicitud médica vigente y carnet'
PREPARACION_GRUPO = {
    'Química Clínica': PREP_AYUNO, 'Hormonas': 'Ayuno de 8 horas; toma matutina salvo indicación médica; suspender biotina 48 horas antes',
    'Marcadores Tumorales': PREP_NINGUNA, 'Fármacos': 'Toma justo antes de la siguiente dosis (nivel valle), salvo indicación distinta del médico',
    'Citometría Hemática': PREP_NINGUNA, 'Coagulación': 'Informar al laboratorio si toma anticoagulantes; sin ayuno estricto',
    'Coagulación Especial': 'Informar al laboratorio si toma anticoagulantes; ayuno de 4 horas',
    'Gases en Sangre': 'Reposo de 5 a 10 minutos antes de la toma; informar si recibe oxígeno suplementario',
    'Microbiología': 'Toma antes de iniciar antibióticos, si es posible; recipiente estéril que entrega el laboratorio',
    'Hemoglobina Glucosilada': PREP_NINGUNA, 'Inmunohematología (banco de sangre)': PREP_NINGUNA,
    'Micobacterias (programa de tuberculosis)': 'Muestra de la primera expectoración de la mañana, previo enjuague bucal con agua',
    'Citología (LRCE)': 'Sin relaciones sexuales, duchas ni medicamentos vaginales 48 horas antes; fuera de la menstruación',
    'Parasitología': 'Muestra fresca en frasco limpio que entrega el laboratorio; sin laxantes ni antidiarreicos 3 días antes',
}
PREPARACION_MUESTRA = {
    'orina': 'Primera orina de la mañana, aseo previo y chorro medio en frasco estéril',
    'heces': 'Muestra fresca en frasco limpio que entrega el laboratorio; sin laxantes ni antidiarreicos 3 días antes',
    'expectoración': 'Muestra de la primera expectoración de la mañana, previo enjuague bucal con agua',
    'exudado cervical': 'Sin relaciones sexuales, duchas ni medicamentos vaginales 48 horas antes; fuera de la menstruación',
    'líquido cefalorraquídeo': 'Procedimiento a cargo del médico; ayuno de 4 horas y consentimiento informado',
    'médula ósea o sangre': 'Procedimiento a cargo del médico; sin ayuno estricto; informar si toma anticoagulantes',
    'sudor': 'Piel limpia y sin cremas en el antebrazo; evitar ejercicio intenso el día previo', 'aire espirado': 'Ayuno de 8 horas; sin fumar ni lavarse los dientes antes de la prueba',
}
# áreas médicas (area_medica_id) de los estudios: el laboratorio por grupo y el gabinete por el área de la fuente o su modalidad
AREA_LAB = {'Microbiología': 51, 'Citología (LRCE)': 47, 'Inmunohematología (banco de sangre)': 48}
AREA_GAB = {'Imagenología': 46, 'Imagenología intervencionista': 62, 'Gabinete de endoscopía': 50, 'Gabinete de cardiología': 52,
            'Gabinete de neumología': 53, 'Gabinete de neurofisiología': 54}

# K2b: parámetros de claves pedibles que quedaron sin ninguno (40.07.002 Identificación bacteriana, 40.01.022 Mioglobina): no vienen de los zip
EXTRA_PARAMETROS = [
    ('40.07.002', dict(nombre='Microorganismo identificado', unidad_medida='', sexo='A', edad_min='0', edad_max='', valor_ref_min='',
                       valor_ref_max='', valor_ref_texto='Sin desarrollo; si lo hay, género y especie del microorganismo')),
    ('40.07.002', dict(nombre='Cuenta de colonias', unidad_medida='UFC/mL', sexo='A', edad_min='0', edad_max='', valor_ref_min='0',
                       valor_ref_max='10000', valor_ref_texto='Sin desarrollo; en urocultivo >= 100,000 UFC/mL es significativa')),
    ('40.01.022', dict(nombre='Mioglobina Sérica', unidad_medida='ng/mL', sexo='H', edad_min='18', edad_max='', valor_ref_min='28',
                       valor_ref_max='72', valor_ref_texto='Hombres (>= 18 años): 28 - 72 ng/mL')),
    ('40.01.022', dict(nombre='Mioglobina Sérica', unidad_medida='ng/mL', sexo='M', edad_min='18', edad_max='', valor_ref_min='25',
                       valor_ref_max='58', valor_ref_texto='Mujeres (>= 18 años): 25 - 58 ng/mL')),
]

# Archivos que solo apoyan al generador (catálogos de apoyo del v18, referencia de verificación) y reglas que salen de los zip
APOYO = {'geografia/estado', 'geografia/municipio', 'geografia/codigo_postal', 'geografia/direccion', 'clinica/diagnostico',
         'clinica/sintoma', 'afiliacion/fraccion', 'afiliacion/ocupacion_sinco',
         'laboratorio/equivalencia_estudio', 'laboratorio/estudio_area', 'clinica/medicamento_zip'}
REFERENCIAS_SALIDA = {'afiliacion/afiliacion'}

# Nombres de estado que no son los del INEGI y a cuál equivalen
ALIAS_ESTADO = {
    'Estado de México': 'México', 'Edo. de México': 'México', 'CDMX': 'Ciudad de México',
    'Distrito Federal': 'Ciudad de México', 'Veracruz': 'Veracruz de Ignacio de la Llave',
    'Michoacán': 'Michoacán de Ocampo', 'Coahuila': 'Coahuila de Zaragoza',
}
CATEGORIAS_AREA = ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion', 'laboratorio', 'gabinete',
                   'farmacia', 'administrativa')            # las del CHECK de area_medica.categoria
VIAS_MEDICAMENTO = ('oral', 'intravenosa', 'intramuscular', 'subcutanea', 'topica', 'inhalada', 'oftalmica', 'otica', 'rectal',
                    'sublingual', 'transdermica', 'vaginal', 'nasal', 'subdermica', 'intraperitoneal', 'intratecal', 'intrauterina',
                    'intravitrea', 'epidural', 'intravesical', 'intraarticular', 'intralesional', 'intratraqueal', 'intradermica',
                    'bucal')            # las 10 de siempre, las 7 de D14 y 8 «ideales» (ficha del IMSS); el CHECK de sql/06 es igual
ESTATUS_REGISTRO = ('vigente', 'suspendido', 'baja')
MODALIDAD_SIN_CONFIRMAR = {'34': 'personas trabajadoras del hogar: la LSS (art. 12 fr. IV y cap. XI, DOF 16-11-2022) las incluye en el '
                                 'régimen obligatorio, pero ni la LSS ni el RACERF traen un número «34»; el v18 las integra en la 10'}
# Subdelegaciones que algún registro cita y que no están entre las 133 del IMSS (Informe de Gestión 2018-2024: 35 OOAD,
# 133 subdelegaciones): número → estado donde estaba en el v18
SUBDELEGACION_SIN_FUENTE = {'75': 'Nayarit'}
# Signo del triage → columna de la base donde se guarda (signos_vitales o triage) y paso de su escala
SIGNOS_TRIAGE = {'glasgow': 1, 'saturacion_oxigeno': 1, 'frecuencia_cardiaca': 1, 'presion_sistolica': 1,
                 'temperatura': 0.1, 'glucosa': 1}
RENOMBRE_SIGNO = {'saturacion': 'saturacion_oxigeno'}
FEDERALES = r'^(Universidad Nacional Autónoma de México|Instituto Politécnico Nacional|Universidad Autónoma Metropolitana)$'
LARGO = {'rfc': 13, 'razon_social': 150, 'calle': 120, 'numero_exterior': 10, 'colonia': 80, 'ciudad': 80,
         'municipio': 80, 'estado': 40, 'telefono': 15, 'correo_electronico': 100, 'puesto_trabajo': 80}
RX_RFC = re.compile(r'^([A-ZÑ&]{3,4})(\d{2})(\d{2})(\d{2})([A-Z0-9]{3})$')   # el dígito final se revisa aparte
RX_CORREO = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
INFINITO = dt.date(9999, 12, 31)


# ------------------------------------------------------------------------------------------------ lectura y escritura
def limpiar(valor):
    """Texto en NFC, sin espacios al borde ni espacios repetidos."""
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', valor)).strip()


def leer_texto(texto, origen, encabezado=None):
    filas = list(csv.reader(io.StringIO(texto, newline='')))
    if not filas:
        raise SystemExit(f'✗ {origen} está vacío')
    columnas = [limpiar(c) for c in filas[0]]
    if encabezado and columnas != encabezado.split(','):
        raise SystemExit(f'✗ {origen}: las columnas cambiaron.\n  esperadas: {encabezado}\n  vienen:    {",".join(columnas)}')
    salida = []
    for n, fila in enumerate(filas[1:], 2):
        if not any(c.strip() for c in fila):
            continue
        if len(fila) != len(columnas):
            raise SystemExit(f'✗ {origen}, renglón {n}: {len(fila)} valores para {len(columnas)} columnas')
        salida.append({c: limpiar(v) for c, v in zip(columnas, fila)})
    return salida


def numero_de_parte(ruta):
    m = re.fullmatch(r'Parte-(\d+)\.zip', ruta.name)
    return int(m.group(1)) if m else None


def fuentes():
    """Lee los Parte-*.zip por orden de número. Devuelve (datos, sin_procesar, precedencia, origen):
    datos {clave: filas}; sin_procesar, los CSV que ninguna clave de FUENTES ni de REFERENCIA reconoce; precedencia, las
    versiones descartadas por haber una parte de número mayor; origen {clave: 'Parte-N.zip:ruta'}."""
    candidatos = defaultdict(list)                  # clave → [(parte, zip, ruta, bytes)]
    vistos = []
    zips = sorted((numero_de_parte(r), r) for r in FUENTES_DIR.glob('Parte-*.zip') if numero_de_parte(r) is not None)
    for parte, ruta in zips:
        with zipfile.ZipFile(ruta) as z:
            for info in z.infolist():
                if info.is_dir() or not info.filename.lower().endswith('.csv'):
                    continue
                vistos.append(f'{ruta.name}:{info.filename}')
                claves = [k for k, v in {**FUENTES, **{k: (rx, None) for k, (rx, _) in REFERENCIA.items()}}.items()
                          if re.search(v[0], info.filename)]
                if len(claves) > 1:
                    raise SystemExit(f'✗ {ruta.name}:{info.filename} lo reclaman dos claves: {claves}')
                if claves:
                    candidatos[claves[0]].append((parte, ruta.name, info.filename, z.read(info)))
    if not zips:
        raise SystemExit(f'✗ No hay ningún Parte-*.zip en {FUENTES_DIR}')
    datos, origen, precedencia = {}, {}, []
    for clave in list(FUENTES) + list(REFERENCIA):
        hallados = sorted(candidatos.get(clave, []), key=lambda c: c[0])
        if not hallados:
            if clave in FUENTES:
                raise SystemExit(f'✗ Ninguna parte trae «{clave}» ({FUENTES[clave][0]})')
            continue
        mayor = hallados[-1][0]
        ganadores = [h for h in hallados if h[0] == mayor]
        if len(ganadores) > 1:
            raise SystemExit(f'✗ «{clave}» viene dos veces en Parte-{mayor}.zip: {[g[2] for g in ganadores]}')
        parte, nombre_zip, ruta, crudo = ganadores[0]
        origen[clave] = f'{nombre_zip}:{ruta}'
        for h in hallados[:-1]:
            precedencia.append(dict(clave=clave, descartado=f'{h[1]}:{h[2]}', ganador=origen[clave]))
        if clave in FUENTES:
            datos[clave] = leer_texto(crudo.decode('utf-8-sig'), origen[clave], FUENTES[clave][1])
        else:
            datos[clave] = leer_texto(crudo.decode('utf-8-sig'), origen[clave])
    reconocidos = {f'{h[1]}:{h[2]}' for hs in candidatos.values() for h in hs}
    return datos, sorted(set(vistos) - reconocidos), precedencia, origen


def leer_csv(ruta, encabezado=None):
    return leer_texto(ruta.read_text(encoding='utf-8-sig'), str(ruta.relative_to(RAIZ)), encabezado)


# Llaves: las fuentes identifican la modalidad y el tipo de unidad por una clave, y el órgano desconcentrado por organo_id;
# en la base toda llave primaria es <tabla>_id entera. La depuración y el validador trabajan con los nombres de las fuentes
# y la conversión se hace aquí, al escribir (a_ids) y al leer (de_ids).
# tipo_unidad_medica_id = posición de la clave en esta lista: un tipo nuevo va al final para no mover los demás IDs.
TIPOS_UNIDAD = ('BS', 'CCSM', 'CEXT', 'HCARD', 'HESP', 'HGO', 'HGOMF', 'HGO_UMAE', 'HGP', 'HGPMF', 'HGP_UMAE', 'HGR',
                'HGRMF', 'HGS', 'HGSMF', 'HGZ', 'HGZMF', 'HG_UMAE', 'HINF', 'HONCO', 'HORTO', 'HPED', 'HPSIQ', 'HPSIQMF',
                'HTO', 'LRCE', 'UCMA', 'UDDX', 'UMAA', 'UMF', 'UMF/UMAA', 'UMFH', 'UMFR')
ID_TIPO = {c: str(n) for n, c in enumerate(TIPOS_UNIDAD, 1)}
ID_MODALIDAD = {'PE': '45'}                         # las demás modalidades ya son su número oficial

# salida → {columna de la salida: (columna interna, conversión del valor)}
LLAVES = {
    'organizacion/tipo_unidad_medica': {'tipo_unidad_medica_id': ('clave', 'tipo')},
    'organizacion/unidad_medica': {'tipo_unidad_medica_id': ('tipo_unidad_medica_clave', 'tipo'),
                                   'organo_desconcentrado_id': ('organo_id', None)},
    'organizacion/organo_desconcentrado': {'organo_desconcentrado_id': ('organo_id', None)},
    'organizacion/subdelegacion': {'organo_desconcentrado_id': ('ooad_id', None)},
    'afiliacion/modalidad': {'modalidad_id': ('clave', 'modalidad')},
    'afiliacion/afiliacion': {'modalidad_id': ('modalidad_clave', 'modalidad')},
    'apartados/afiliacion': {'modalidad_id': ('modalidad_clave', 'modalidad')},
    'reglas/modalidad': {'modalidad_id': ('clave', 'modalidad')},
    'afiliacion/puesto': {'modalidad': ('modalidad', 'modalidad')},
    'reglas/registro_grupo': {'modalidades': ('modalidades', 'modalidades')},
}


def convertir_valor(valor, tipo, a_id):
    if tipo == 'modalidades':
        return ';'.join(convertir_valor(v, 'modalidad', a_id) for v in valor.split(';'))
    if tipo == 'modalidad':
        mapa = ID_MODALIDAD if a_id else {i: c for c, i in ID_MODALIDAD.items()}
        return mapa.get(valor, valor)
    if tipo == 'tipo':
        if a_id:
            if valor not in ID_TIPO:
                raise SystemExit(f'✗ tipo de unidad médica «{valor}» sin ID: agrégalo al final de TIPOS_UNIDAD')
            return ID_TIPO[valor]
        return {i: c for c, i in ID_TIPO.items()}.get(valor, valor)
    return valor


def convertir(nombre, filas, a_id):
    cols = LLAVES.get(nombre)
    if not cols:
        return filas
    pares = [((interna, salida) if a_id else (salida, interna), tipo) for salida, (interna, tipo) in cols.items()]
    nuevas = []
    for fila in filas:
        otra = {k: v for k, v in fila.items() if k not in {de for (de, _), _ in pares}}
        for (de, a), tipo in pares:
            otra[a] = convertir_valor(fila[de], tipo, a_id)
        nuevas.append(otra)
    if nombre == 'organizacion/tipo_unidad_medica' and a_id:
        nuevas.sort(key=lambda r: int(r['tipo_unidad_medica_id']))
    return nuevas


def escribir(tablas):
    if SALIDA.exists():
        if not (SALIDA / MARCA).exists():
            raise SystemExit(f'✗ {SALIDA} existe y no la creó este script: muévela antes de depurar')
        shutil.rmtree(SALIDA)
    for nombre, filas in tablas.items():
        ruta = SALIDA / f'{nombre}.csv'
        ruta.parent.mkdir(parents=True, exist_ok=True)
        columnas = SALIDAS[nombre].split(',')
        with open(ruta, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(columnas)
            w.writerows([fila[c] for c in columnas] for fila in convertir(nombre, filas, a_id=True))
    (SALIDA / MARCA).write_text('Carpeta generada por datos/depurar_catalogos.py: no se edita a mano, se regenera.\n', encoding='utf-8', newline='\n')


def leer_salida():
    return {n: convertir(n, leer_csv(SALIDA / f'{n}.csv', SALIDAS[n]), a_id=False) for n in SALIDAS}


# ------------------------------------------------------------------------------------------------ utilidades de dominio
VALOR_RFC = {**{str(i): i for i in range(10)}, **{c: 10 + i for i, c in enumerate('ABCDEFGHIJKLMN')}, '&': 24,
             **{c: 25 + i for i, c in enumerate('OPQRSTUVWXYZ')}, ' ': 37, 'Ñ': 38}


def digito_rfc(rfc):
    """Dígito verificador del RFC (algoritmo del SAT, módulo 11). Comprobado con los RFC reales de UNAM, IPN, IMSS…"""
    base = rfc[:-1].rjust(12)
    resto = 11 - sum(VALOR_RFC[c] * (13 - i) for i, c in enumerate(base)) % 11
    return '0' if resto == 11 else 'A' if resto == 10 else str(resto)


def fecha_rfc_valida(m):
    aa, mm, dd = int(m.group(2)), int(m.group(3)), int(m.group(4))
    for siglo in (1900, 2000):
        try:
            dt.date(siglo + aa, mm, dd)
            return True
        except ValueError:
            pass
    return False


def fecha(texto):
    return dt.date.fromisoformat(texto) if texto else None


def menos_anios(dia, n):
    try:
        return dia.replace(year=dia.year - n)
    except ValueError:                       # 29 de febrero
        return dia.replace(year=dia.year - n, day=28)


def fin_cobertura(a):
    """Fin del periodo cubierto (exclusivo): la baja o, si es antes, el fin de vigencia; como fn_fin_afiliacion."""
    return min(fecha(a['fecha_baja']) or INFINITO, fecha(a['fecha_fin_vigencia']) or INFINITO)


def traslapan(a, b):
    return fecha(a['fecha_alta']) < fin_cobertura(b) and fecha(b['fecha_alta']) < fin_cobertura(a)


def modalidad_del_registro(numero):
    return numero[8:10]                      # posiciones 9 y 10 del número de registro patronal


def grupo_patron(patron, grupos):
    for g in grupos:
        if (g['rfc'] and patron['rfc'] == g['rfc']) or (g['razon_social'] and re.search(g['razon_social'], patron['razon_social'])):
            return g
    return next(g for g in grupos if not g['rfc'] and not g['razon_social'])


def puesto_valido(modalidad, fraccion, puesto, reglas):
    """Misma regla que fn_puesto_valido: si la modalidad tiene puestos propios, uno de ellos (vacío = sin puesto); si
    no, uno general o uno de la actividad del patrón (inicio de la fracción del registro)."""
    propias = [x for x in reglas if x['modalidad'] == modalidad]
    if propias:
        return any(x['puesto'] == puesto for x in propias)
    return any(not x['modalidad'] and x['puesto'] == puesto and fraccion.startswith(x['actividad']) for x in reglas)


def continuacion_permitida(propias, alta, obligatorias, semanas, anios):
    """Misma regla que fn_continuacion_permitida (LSS art. 218): una baja del régimen obligatorio a más tardar el día
    del alta y, en los años previos a esa baja, al menos tantas semanas con alguna afiliación obligatoria."""
    bajas = [fecha(a['fecha_baja']) for a in propias
             if a['modalidad_clave'] in obligatorias and a['fecha_baja'] and fecha(a['fecha_baja']) <= alta]
    if not bajas:
        return False
    baja = max(bajas)
    desde, dias = menos_anios(baja, anios), set()
    for a in propias:
        if a['modalidad_clave'] in obligatorias and fecha(a['fecha_alta']) < baja:
            ini, fin = max(fecha(a['fecha_alta']), desde), min(fecha(a['fecha_baja']) or baja, baja)
            dias.update(ini + dt.timedelta(d) for d in range((fin - ini).days))
    return len(dias) >= semanas * 7


def prefijo_comun(textos):
    p = textos[0]
    for t in textos[1:]:
        while not t.startswith(p):
            p = p[:-1]
    return p


def columnas_del_esquema():
    """Columnas de cada tabla, en orden, leídas de los CREATE TABLE de sql/*.sql: la única definición del modelo."""
    tablas = {}
    for ruta in sorted((RAIZ / 'sql').glob('0*.sql')) + [RAIZ / 'sql' / '10_incapacidad.sql']:
        actual = None
        for linea in ruta.read_text(encoding='utf-8').splitlines():
            m = re.match(r'CREATE TABLE (\w+) \(', linea)
            if m:
                actual = tablas.setdefault(m.group(1), [])
            elif actual is not None and linea.startswith(');'):
                actual = None
            elif actual is not None:
                c = re.match(r'    ([a-z_0-9]+)\s+[A-Z]', linea)
                if c:
                    actual.append(c.group(1))
    return tablas


def sin_acentos(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.lower()) if unicodedata.category(c) != 'Mn')


def numero(texto):
    return float(texto)


# ------------------------------------------------------------------------------------------------ depuración
class Depuracion:
    def __init__(self, datos, precedencia=(), origen=None):
        self.d = datos
        self.origen = origen or {}
        self.bitacora, self.observaciones = [], []
        self.apartados = {'patron': [], 'registro_patronal': [], 'afiliacion': [], 'direccion': []}
        comp = lambda n, enc: leer_csv(COMPLEMENTOS / f'{n}.csv', enc)
        for p in precedencia:
            self.cambio('fuentes', p['clave'], 'archivo', p['descartado'], p['ganador'],
                        'precedencia_parte_mayor: el archivo de la parte de número mayor sustituye al de la menor')
        # La 34 (personas trabajadoras del hogar) no se confirma: ni la LSS ni el RACERF traen su número (§ docs/catalogos.md)
        self.modalidades = {m['clave']: m for m in self.d['modalidad_regla'] if m['clave'] not in MODALIDAD_SIN_CONFIRMAR}
        for clave in MODALIDAD_SIN_CONFIRMAR:
            self.cambio('reglas/modalidad', clave, '(fila)', 'regla', 'apartada', 'modalidad_34_sin_confirmar')
        # D11 (11 de diciembre): la 17 (reversión de cuotas) no da servicio médico del IMSS. La fuente (Parte-2) no se edita:
        # el cambio es una regla de negocio y vive en complementos/modalidad_sin_servicio.csv
        for r in comp('modalidad_sin_servicio', 'clave,motivo,fuente'):
            m = self.modalidades[r['clave']]
            if m['servicio_medico'] != 'false':
                self.cambio('reglas/modalidad', r['clave'], 'servicio_medico', m['servicio_medico'], 'false',
                            'modalidad_sin_servicio: ' + r['motivo'])
                m['servicio_medico'] = 'false'
        self.grupos = []
        for g in sorted(self.d['registro_grupo'], key=lambda g: int(g['orden'])):
            g = dict(g)
            mods = g['modalidades'].split(';')
            quedan = [m for m in mods if m not in MODALIDAD_SIN_CONFIRMAR]
            if quedan != mods:
                self.cambio('reglas/registro_grupo', g['grupo'], 'modalidades', g['modalidades'], ';'.join(quedan),
                            'modalidad_34_sin_confirmar')
                g['modalidades'] = ';'.join(quedan)
            self.grupos.append(g)
        self.parametros = comp('parametros', SALIDAS['reglas/parametros'])
        self.param = {p['nombre']: int(p['valor']) for p in self.parametros}
        self.renapo = comp('estado_renapo', 'clave,nombre,clave_renapo')
        self.colores = comp('triage_color', SALIDAS['clinica/triage_color'])

    def cambio(self, archivo, llave, columna, antes, despues, regla):
        self.bitacora.append(dict(archivo=archivo, llave=llave, columna=columna, antes=antes, despues=despues, regla=regla))

    def observar(self, tipo, archivo, llave, detalle):
        self.observaciones.append(dict(tipo=tipo, archivo=archivo, llave=llave, detalle=detalle))

    def apartar(self, tabla, fila, motivo, llave):
        self.apartados[tabla].append({'motivo': motivo, **fila})
        self.cambio(tabla, llave, '(fila)', 'cargada', 'apartada', motivo)

    # -------------------------------------------------------------------------------------------- geografía
    def geografia(self):
        mun = self.d['municipios']
        nombres = {}
        for r in mun:
            if r['clave_inegi'] != r['clave_estado'] + r['clave_municipio']:
                raise SystemExit(f'✗ municipios: la clave {r["clave_inegi"]} no es estado + municipio')
            if nombres.setdefault(r['clave_estado'], r['estado']) != r['estado']:
                raise SystemExit(f'✗ municipios: el estado {r["clave_estado"]} tiene dos nombres')
        renapo = {r['clave']: r for r in self.renapo}
        for clave, nombre in nombres.items():
            if clave not in renapo or renapo[clave]['nombre'] != nombre:
                raise SystemExit(f'✗ datos/fuentes/complementos/estado_renapo.csv no coincide con el INEGI en {clave} {nombre}')
        self.estado = [dict(clave=c, nombre=n, clave_renapo=renapo[c]['clave_renapo']) for c, n in sorted(nombres.items())]
        self.municipio = sorted((dict(clave=r['clave_inegi'], estado_clave=r['clave_estado'], nombre=r['municipio'])
                                 for r in mun), key=lambda r: r['clave'])
        por_clave = {m['clave']: m for m in self.municipio}
        self.codigo_postal = []
        for r in self.d['codigos_postales']:
            m = por_clave.get(r['clave_inegi'])
            if not m or m['nombre'] != r['municipio'] or nombres[m['estado_clave']] != r['estado']:
                raise SystemExit(f'✗ codigos_postales: el CP {r["codigo_postal"]} no coincide con municipios.csv')
            self.codigo_postal.append(dict(codigo_postal=r['codigo_postal'], municipio_clave=r['clave_inegi']))
        self.codigo_postal.sort(key=lambda r: r['codigo_postal'])
        # municipios_del_cp es 1 en todos: cada CP es de un solo municipio, y la columna sobra
        cuenta = Counter(r['codigo_postal'] for r in self.d['codigos_postales'])
        if any(int(r['municipios_del_cp']) != cuenta[r['codigo_postal']] for r in self.d['codigos_postales']):
            raise SystemExit('✗ codigos_postales: municipios_del_cp no coincide con las filas')
        self.nombre_estado = nombres
        self.clave_estado = {n: c for c, n in nombres.items()}
        self.cp_municipio = {r['codigo_postal']: r['municipio_clave'] for r in self.codigo_postal}
        self.cps_de = defaultdict(list)
        for r in self.codigo_postal:
            self.cps_de[r['municipio_clave']].append(r['codigo_postal'])
        self.municipios_por_nombre = defaultdict(list)
        self.municipios_sin_acentos = defaultdict(list)
        for m in self.municipio:
            self.municipios_por_nombre[(m['estado_clave'], m['nombre'])].append(m['clave'])
            if m['nombre'] not in self.municipios_sin_acentos[(m['estado_clave'], sin_acentos(m['nombre']))]:
                self.municipios_sin_acentos[(m['estado_clave'], sin_acentos(m['nombre']))].append(m['nombre'])

    # -------------------------------------------------------------------------------------------- organización
    def organizacion(self):
        ordena = lambda filas, c: sorted(filas, key=lambda r: int(r[c]))
        self.area_medica = ordena(self.d['area_medica'], 'area_medica_id')
        self.organo = [dict(o) for o in ordena(self.d['organo_desconcentrado'], 'organo_id')]
        for o in self.organo:
            if o['tipo'] == 'UMAE' and o['estado']:
                self.cambio('organo_desconcentrado', o['organo_id'], 'estado', o['estado'], '',
                            'estado_solo_del_ooad: el modelo guarda el estado solo en el OOAD (ck_organo_desconcentrado_estado); '
                            'el de la UMAE está en el de su unidad médica')
                o['estado'] = ''
        self.subdelegacion = ordena(self.d['subdelegacion'], 'subdelegacion_id')
        self.tipo_unidad = sorted(self.d['tipo_unidad_medica'], key=lambda r: r['clave'])
        self.unidad_medica = ordena(self.d['unidad_medica'], 'unidad_medica_id')
        self.area_unidad = ordena(self.d['area_unidad'], 'area_unidad_id')
        self.sub_ids = {s['subdelegacion_id'] for s in self.subdelegacion}
        self.amc_en_umf()
        self.gabinete_de_alta_especialidad()

    def amc_en_umf(self):
        """Criterio del equipo para area_unidad (docs/catalogos.md, «Atención Médica Continua en las UMF»). El laboratorio
        clínico se queda exactamente en las UMF que lo traen. La Atención Médica Continua pasa a un número fijo de UMF
        (parámetro umf_con_amc), elegidas en este orden: (a) las que ya la tienen, (b) las que tienen laboratorio, (c) las
        de mayor capacidad (más áreas; a igual capacidad, la de menor unidad_medica_id) hasta el número fijo y (d) la de
        mayor capacidad de cada OOAD que siga sin ninguna. Las filas nuevas van después del último id."""
        total = self.param['umf_con_amc']
        id_amc = next(a['area_medica_id'] for a in self.area_medica if a['nombre'] == 'Atención Médica Continua')
        id_lab = next(a['area_medica_id'] for a in self.area_medica if a['nombre'] == 'Laboratorio Clínico')
        areas = defaultdict(set)
        for r in self.area_unidad:
            areas[r['unidad_medica_id']].add(r['area_medica_id'])
        umf = sorted((u['unidad_medica_id'] for u in self.unidad_medica if u['tipo_unidad_medica_clave'] == 'UMF'), key=int)
        organo = {u['unidad_medica_id']: u['organo_id'] for u in self.unidad_medica}
        capacidad = {u: len(areas[u]) for u in umf}          # antes de agregar la AMC
        orden = [u for u in umf if id_amc in areas[u]]                                        # (a)
        regla = {u: 'a' for u in orden}
        for u in umf:                                                                          # (b)
            if id_lab in areas[u] and u not in regla:
                regla[u] = 'b'
                orden.append(u)
        nuevas_b = len(orden)
        for u in sorted((u for u in umf if u not in regla), key=lambda u: (-capacidad[u], int(u))):    # (c)
            if len(orden) >= total:
                break
            regla[u] = 'c'
            orden.append(u)
        corte = min(capacidad[u] for u in orden if regla[u] == 'c')
        empate = [u for u in umf if u not in regla and capacidad[u] == corte]
        if empate:
            self.observar('amc_empate_de_capacidad', 'area_unidad', corte,
                          f'el corte del orden por capacidad cae dentro de las {len(empate) + sum(regla[u] == "c" and capacidad[u] == corte for u in orden)} '
                          f'UMF de {corte} áreas: se desempata por la de menor unidad_medica_id')
        for o in sorted({organo[u] for u in umf}, key=int):                                     # (d)
            if not any(organo[u] == o for u in orden):
                u = min((u for u in umf if organo[u] == o), key=lambda u: (-capacidad[u], int(u)))
                regla[u] = 'd'
                orden.append(u)
        piso = Counter(r['piso_ala'] for r in self.area_unidad if r['area_medica_id'] == id_amc
                       and r['unidad_medica_id'] in set(umf)).most_common(1)[0][0]
        texto = {'b': 'amc_b_con_laboratorio: UMF con laboratorio clínico; atiende también la consulta aguda de fin de semana',
                 'c': f'amc_c_mayor_capacidad: UMF de mayor capacidad (más áreas) hasta completar {total} UMF con AMC',
                 'd': 'amc_d_ooad_sin_amc: cada OOAD tiene al menos una UMF con AMC'}
        nuevo_id = max(int(r['area_unidad_id']) for r in self.area_unidad)
        for u in orden:
            if regla[u] == 'a':
                continue
            nuevo_id += 1
            fila = dict(area_unidad_id=str(nuevo_id), unidad_medica_id=u, area_medica_id=id_amc, piso_ala=piso, estatus='activa')
            self.area_unidad.append(fila)
            self.cambio('area_unidad', fila['area_unidad_id'], '(fila)', '', f'unidad {u}, área {id_amc}', texto[regla[u]])
        resumen = Counter(regla.values())
        self.observar('amc_en_umf', 'area_unidad', '*',
                      f'{len(umf)} UMF; AMC en {len(orden)} (a: {resumen["a"]} que ya la tenían, b: {resumen["b"]} con laboratorio, '
                      f'c: {resumen["c"]} por capacidad, d: {resumen["d"]} por OOAD); laboratorio en {sum(id_lab in areas[u] for u in umf)}')
        ooad_estado = {o['organo_id']: o['estado'] for o in self.organo if o['tipo'] == 'OOAD'}
        sin_lab = sorted(ooad_estado[o] for o in ooad_estado
                         if any(organo[u] == o for u in umf) and not any(organo[u] == o and id_lab in areas[u] for u in umf))
        for estado in sin_lab:
            self.observar('ooad_sin_laboratorio_en_umf', 'area_unidad', estado,
                          f'ninguna UMF de {estado} tiene laboratorio clínico: sus estudios se hacen en un hospital de su OOAD (criterio del equipo)')

    def gabinete_de_alta_especialidad(self):
        """R6: Medicina Nuclear y Hemodinamia no estaban en ninguna unidad y 14 estudios de gabinete (gammagrafías, PET y
        cateterismo) no tenían dónde hacerse. Medicina Nuclear va en los hospitales de especialidades y de oncología y en el
        de cardiología (tercer nivel); Hemodinamia, en los de especialidades, el de cardiología y el general de alta
        especialidad, más los HGZ y HGR de mayor capacidad (más áreas), como en la red real. Las filas nuevas van después del
        último id (no se renumera nada, ni la AMC)."""
        id_nuc = next(a['area_medica_id'] for a in self.area_medica if a['nombre'] == 'Medicina Nuclear')
        id_hemo = next(a['area_medica_id'] for a in self.area_medica if a['nombre'] == 'Hemodinamia')
        areas = defaultdict(set)
        for r in self.area_unidad:
            areas[r['unidad_medica_id']].add(r['area_medica_id'])
        tipo = {u['unidad_medica_id']: u['tipo_unidad_medica_clave'] for u in self.unidad_medica}
        nuc = [u for u in sorted(tipo, key=int) if tipo[u] in ('HESP', 'HG_UMAE', 'HONCO', 'HCARD')]
        hemo = [u for u in sorted(tipo, key=int) if tipo[u] in ('HESP', 'HG_UMAE', 'HCARD')]
        grandes = sorted((u for u in tipo if tipo[u] in ('HGZ', 'HGZMF', 'HGR', 'HGRMF')), key=lambda u: (-len(areas[u]), int(u)))
        hemo += sorted(grandes[:HGZ_CON_HEMODINAMIA], key=int)
        nuevo_id = max(int(r['area_unidad_id']) for r in self.area_unidad)
        for area, unidades, piso, texto in ((id_nuc, nuc, 'Planta Baja - Medicina Nuclear', 'hospitales de especialidades, de oncología y de cardiología (tercer nivel)'),
                                            (id_hemo, hemo, 'Piso 1 - Hemodinamia', 'hospitales de tercer nivel y los HGZ y HGR de mayor capacidad')):
            for u in unidades:
                if area in areas[u]:
                    continue
                nuevo_id += 1
                fila = dict(area_unidad_id=str(nuevo_id), unidad_medica_id=u, area_medica_id=area, piso_ala=piso, estatus='activa')
                self.area_unidad.append(fila)
                self.cambio('area_unidad', fila['area_unidad_id'], '(fila)', '', f'unidad {u}, área {area}', f'gabinete_alta_especialidad: {texto}')
        self.observar('gabinete_alta_especialidad', 'area_unidad', '*',
                      f'Medicina Nuclear en {len(nuc)} unidades y Hemodinamia en {len(hemo)} (de ellas {HGZ_CON_HEMODINAMIA} HGZ o HGR de mayor capacidad)')

    # -------------------------------------------------------------------------------------------- laboratorio
    def laboratorio(self):
        """K2 (plan §18.3): los 631 estudios oficiales de datos/fuentes/estudios/ con ids fijos por clave (laboratorio 1–469 y
        gabinete 470–631, cada grupo en orden de clave). Los 74 estudios del proyecto se reparten en sus claves (equivalencia);
        los parámetros y los métodos pasan a la clave que corresponde, sin repetir un parámetro en dos claves."""
        carpeta = FUENTES_DIR / 'estudios'
        lab = sorted(leer_csv(carpeta / 'estudio_laboratorio.csv'), key=lambda r: r['clave'])
        gab = sorted(leer_csv(carpeta / 'estudio_gabinete.csv'), key=lambda r: r['clave'])
        eq_zip = leer_csv(carpeta / 'equivalencia_estudios_proyecto.csv')
        if (len(lab), len(gab)) != (469, 162):
            raise SystemExit(f'✗ datos/fuentes/estudios: se esperaban 469 de laboratorio y 162 de gabinete, hay {len(lab)} y {len(gab)}')
        id_de = {r['clave']: n for n, r in enumerate(lab + gab, 1)}
        self.estudio, self.estudio_lab, self.estudio_gab = [], [], []
        for r in lab + gab:
            self.estudio.append(dict(estudio_id=str(id_de[r['clave']]), clave=r['clave'], nombre=' '.join(r['nombre'].split()),
                                     nivel_atencion_minimo=r['nivel_atencion_minimo'], preparacion=r.get('preparacion', '')))
        por_clave = {e['clave']: e for e in self.estudio}
        for r in lab:
            muestra = MUESTRA_CORREGIDA.get(r['clave'], r['muestra'])
            if muestra != r['muestra']:
                self.cambio('estudio_laboratorio', r['clave'], 'muestra', r['muestra'], muestra, 'H8/H9: la muestra no es suero o plasma')
            self.estudio_lab.append(dict(estudio_id=str(id_de[r['clave']]), grupo=r['nombre_grupo'], muestra=muestra))
        for r in gab:
            self.estudio_gab.append(dict(estudio_id=str(id_de[r['clave']]), modalidad=r['modalidad'],
                                         medio_contraste='true' if r['medio_contraste'] == 'S' else 'false'))
        self.estudio_area = [dict(estudio_id=str(id_de[r['clave']]), area_medica_id=str(AREA_LAB.get(r['nombre_grupo'], 45))) for r in lab]
        self.estudio_area += [dict(estudio_id=str(id_de[r['clave']]), area_medica_id=str(
            61 if r['modalidad'] == 'Medicina nuclear' else AREA_GAB.get(r['area'], 46))) for r in gab]
        # los 74 estudios del proyecto → sus claves (las de la equivalencia y las que reciben alguno de sus parámetros)
        viejos = {r['estudio_id']: r for r in self.d['estudio']}
        par_nombre = {r['parametro_id']: r['nombre'] for r in self.d['parametro']}
        par_de = defaultdict(list)
        for r in sorted(self.d['detalle_estudio'], key=lambda r: int(r['detalle_estudio_id'])):
            par_de[r['estudio_id']].append(r['parametro_id'])
        asignado, nuevos_ids = {}, {}           # parametro_id → clave; estudio viejo → [claves]
        for e in sorted(eq_zip, key=lambda r: int(r['estudio_id'])):
            claves = e['claves_nuevas'].split(';')
            for c in claves:
                if c not in id_de:
                    raise SystemExit(f'✗ equivalencia: el estudio {e["estudio_id"]} cita la clave {c}, que no está en el catálogo')
            lista = list(claves)
            for pid in par_de.get(e['estudio_id'], []):
                c = claves[0] if len(claves) == 1 else PARAMETRO_CLAVE.get(par_nombre[pid])
                if c is None:
                    raise SystemExit(f'✗ el parámetro «{par_nombre[pid]}» del estudio {e["estudio_id"]} no tiene clave en PARAMETRO_CLAVE')
                if c not in id_de:
                    raise SystemExit(f'✗ PARAMETRO_CLAVE: la clave {c} no existe')
                if c not in lista:
                    lista.append(c)
                asignado.setdefault(pid, c)
            nuevos_ids[e['estudio_id']] = lista
        for e in eq_zip:                    # la preparación del estudio del proyecto pasa a su clave «uno a uno»; las demás, por grupo o muestra
            if e['claves_nuevas'] in por_clave and e['tipo'] == 'laboratorio' and viejos[e['estudio_id']]['preparacion']:
                por_clave[e['claves_nuevas']]['preparacion'] = ' '.join(viejos[e['estudio_id']]['preparacion'].split())
        for r in lab:
            e = por_clave[r['clave']]
            if not e['preparacion']:
                e['preparacion'] = (PREPARACION_MUESTRA.get(r['muestra']) if r['muestra'] in PREPARACION_MUESTRA
                                    else PREPARACION_GRUPO.get(r['nombre_grupo'], PREP_AYUNO if r['muestra'] == 'suero o plasma' else PREP_NINGUNA))
        self.equivalencia = [dict(estudio_proyecto_id=e['estudio_id'], nombre_proyecto=e['nombre_proyecto'],
                                  estudio_ids=';'.join(str(id_de[c]) for c in nuevos_ids[e['estudio_id']]),
                                  tipo_equivalencia=e['tipo_equivalencia'])
                             for e in sorted(eq_zip, key=lambda r: int(r['estudio_id']))]
        siguiente = max(int(r['parametro_id']) for r in self.d['parametro']) + 1
        for c, fila in EXTRA_PARAMETROS:
            pid = str(siguiente)
            siguiente += 1
            self.d['parametro'].append(dict(parametro_id=pid, **fila))
            asignado[pid] = c
            self.cambio('parametro', pid, '(fila)', 'no existía', fila['nombre'], f'K2b: parámetro de {c}, que quedó sin parámetros al repartir los perfiles')
        pares = {(c, pid) for pid, c in asignado.items()}
        # K2c: parámetros de datos/fuentes/estudios/parametros_extra_*.csv; la llave de un parámetro es (nombre, sexo, edad_min)
        llave_par = {(r['nombre'], r['sexo'], r['edad_min'] or '0'): r['parametro_id'] for r in self.d['parametro']}
        metodo_extra = {}
        columnas_extra = 'clave,nombre,unidad_medida,sexo,edad_min,edad_max,valor_ref_min,valor_ref_max,valor_ref_texto,metodo'
        lab_claves = {r['clave'] for r in lab}
        for archivo in sorted(carpeta.glob('parametros_extra_*.csv')):
            for r in leer_csv(archivo, columnas_extra):
                if r['clave'] not in lab_claves:
                    raise SystemExit(f'✗ {archivo.name}: la clave {r["clave"]} no es de un estudio de laboratorio')
                llave = (r['nombre'], r['sexo'], r['edad_min'] or '0')
                if llave not in llave_par:
                    pid = str(siguiente)
                    siguiente += 1
                    llave_par[llave] = pid
                    self.d['parametro'].append(dict(parametro_id=pid, **{k: r[k] for k in columnas_extra.split(',')[1:-1]}))
                    self.cambio('parametro', pid, '(fila)', 'no existía', r['nombre'], f'K2c: parámetro de {archivo.name}')
                pares.add((r['clave'], llave_par[llave]))
                if r['metodo']:
                    metodo_extra.setdefault(r['clave'], r['metodo'])
        nuevos = sorted(((id_de[c], pid) for c, pid in pares), key=lambda x: (x[0], int(x[1])))
        self.detalle_estudio = [dict(detalle_estudio_id=str(n), estudio_id=str(e), parametro_id=pid) for n, (e, pid) in enumerate(nuevos, 1)]
        self.cambio('detalle_estudio', '*', 'estudio_id', 'estudio del proyecto (1–74)', 'estudio oficial por clave',
                    'K2: cada parámetro pasa a la clave que lo mide; un parámetro compartido por varios perfiles va una sola vez')
        # métodos: de la clave que tiene parámetros; manda el estudio «uno a uno» y, si no, el primer perfil que la usa
        metodo_de = {m['estudio']: m for m in self.d['metodos']}
        propio, prestado = {}, {}
        for e in sorted(eq_zip, key=lambda r: int(r['estudio_id'])):
            m = metodo_de.get(viejos[e['estudio_id']]['nombre'])
            if m is None:
                continue
            for c in nuevos_ids[e['estudio_id']]:
                (propio if e['claves_nuevas'] == c else prestado).setdefault(c, m)
        nombre_de = {r['clave']: r['nombre'] for r in self.estudio}
        self.metodos = []
        for c in sorted({c for c, _ in pares if c in lab_claves}, key=lambda c: id_de[c]):
            m = propio.get(c) or prestado.get(c) or ({'metodo': metodo_extra[c], 'fuente': ''} if c in metodo_extra else None)
            if m:
                self.metodos.append(dict(clave=c, estudio=nombre_de[c], metodo=m['metodo'], fuente=m['fuente']))
        self.parametro = sorted(self.d['parametro'], key=lambda r: int(r['parametro_id']))
        self.resultados = self.d['resultados']
        self.calendario = self.d['calendario_laboral']
        self.festivos = self.d['dias_festivos']

    # -------------------------------------------------------------------------------------------- medicamento
    def medicamentos(self):
        """Presentaciones de medicamento_clave_final.csv (y las que agrega complementos/medicamentos_nuevos.csv). El catálogo
        solo lleva nombre, presentación y vía (M6): la dosis máxima, el riesgo en el embarazo y el uso se quedan en
        datos/reglas/medicamentos.csv, que el generador lee; aquí se exige que cada presentación tenga una fila propia ahí."""
        reglas = [x for x in leer_csv(RAIZ / 'datos' / 'reglas' / 'medicamentos.csv') if x['dosis_maxima_dia']]
        filas = [dict(medicamento_id=m['medicamento_id'], nombre=m['nombre'], presentacion=m['presentacion'],
                      via_administracion=m['via_administracion'], clave=m['clave_cbm_final'],
                      riesgo_cbm=m['riesgo_embarazo_cbm']) for m in self.d['medicamento_clave']]
        siguiente = max(int(f['medicamento_id']) for f in filas)
        nuevos = leer_csv(COMPLEMENTOS / 'medicamentos_nuevos.csv', 'nombre,presentacion,via_administracion,clave_cnis,fuente')
        for n in nuevos:
            siguiente += 1
            filas.append(dict(medicamento_id=str(siguiente), nombre=n['nombre'], presentacion=n['presentacion'],
                              via_administracion=n['via_administracion'], clave=n['clave_cnis'], riesgo_cbm=''))
            self.cambio('medicamento', str(siguiente), '(fila)', '', f'{n["nombre"]} {n["presentacion"]}',
                        f'medicamento_nuevo_nivel_a: lo piden los diagnósticos del catálogo; {n["fuente"]}')
        self.medicamento, usadas = [], Counter()
        for f in filas:
            nombre, pres = f['nombre'].lower(), f['presentacion'].lower()
            propias = [x for x in reglas if re.search(x['patron'], nombre) and (not x['presentacion'] or re.search(x['presentacion'], pres))]
            if len(propias) != 1:
                raise SystemExit(f"✗ el medicamento «{f['nombre']} {f['presentacion']}» tiene {len(propias)} filas con su posología "
                                 'en datos/reglas/medicamentos.csv (debe tener exactamente una)')
            r = propias[0]
            usadas[id(r)] += 1
            if not r['fuente']:
                raise SystemExit(f"✗ la posología de «{f['nombre']} {f['presentacion']}» no tiene fuente")
            self.medicamento.append(dict(medicamento_id=f['medicamento_id'], nombre=f['nombre'], presentacion=f['presentacion'],
                                         via_administracion=f['via_administracion']))
            if f['riesgo_cbm'] in 'ABCDX' and f['riesgo_cbm'] and f['riesgo_cbm'] != r['riesgo_embarazo']:
                self.observar('riesgo_distinto_cbm', 'medicamento', f['medicamento_id'],
                              f'{f["nombre"]} {f["presentacion"]}: {r["riesgo_embarazo"]} en datos/reglas/medicamentos.csv ({r["fuente"]}) y '
                              f'{f["riesgo_cbm"]} en el CBM 2019; confirmar con Edy')
        self.medicamentos_ampliados()
        sin_medicamento = [x['patron'] for x in reglas if not usadas[id(x)]]
        if sin_medicamento:
            self.observar('posologia_sin_presentacion', 'datos/reglas/medicamentos.csv', '*',
                          f'{len(sin_medicamento)} filas de posología no corresponden a ninguna presentación del catálogo: '
                          f'{"; ".join(sin_medicamento[:8])}{"…" if len(sin_medicamento) > 8 else ""}')

    # -------------------------------------------------------------------------------------------- medicamento (M5)
    def medicamentos_ampliados(self):
        """M5 (D7, D14): al catálogo de hoy (los 187 conservan su ID y sus textos) se suman las claves vigentes del CNIS 2025
        de datos/fuentes/Estudios.zip, sin vacunas, toxoides, inmunoglobulinas ni BCG, una fila por clave sin envase. La vía
        sale de datos/fuentes/vias_por_forma.csv y, en los inyectables, de medicamento_via.csv (sustancia → vía). Las claves
        nuevas no tienen regla en datos/reglas/medicamentos.csv: están en el catálogo y no se recetan."""
        with zipfile.ZipFile(FUENTES_DIR / 'Estudios.zip') as z:
            zip_ = leer_texto(z.read('medicamento_catalogo_completo.csv').decode('utf-8-sig'), 'Estudios.zip:medicamento_catalogo_completo.csv')
        sin_acentos = lambda t: ''.join(c for c in unicodedata.normalize('NFD', t or '') if unicodedata.category(c) != 'Mn').upper()
        universo = [r for r in zip_ if r['en_cnis_2025'] == 'S' and r['grupo'] != '22'
                    and not re.search('INMUNOGLOBULINA|BCG', sin_acentos(r['sustancia']) + ' ' + sin_acentos(r['descripcion']))]
        # lo que ya cubren los 187: las claves que el zip empareja con ellos y las 6 que se encontraron aparte (claves_17.csv)
        cubiertas = {r['clave_sin_envase'] for r in zip_ if r['medicamento_id_proyecto']}
        cubiertas |= {r['clave'][:11] for r in leer_csv(FUENTES_DIR / 'claves_17.csv') if r['clave'][:3] == '010'}
        via_forma = {}
        for r in leer_csv(FUENTES_DIR / 'vias_por_forma.csv'):
            for c in r['claves'].split(';'):
                via_forma[c] = (r['via'], r['forma_farmaceutica'])
        via_sustancia = {r['sustancia']: r for r in leer_csv(FUENTES_DIR / 'medicamento_via.csv')}
        ideal = re.compile(r'\b(intravitrea|epidural|intravesical|intraarticular|intralesional|intratraqueal|intradermica)\b')
        # el catálogo de hoy manda en la vía de los inyectables: las claves nuevas de la misma sustancia van igual
        hoy = {m['nombre'].lower(): m['via_administracion'] for m in self.medicamento
               if m['via_administracion'] in ('intravenosa', 'intramuscular', 'subcutanea')}
        usados = {(m['nombre'].lower(), m['presentacion'].lower()) for m in self.medicamento}
        siguiente = max(int(m['medicamento_id']) for m in self.medicamento)
        self.medicamento_zip = []
        grupos = {}
        for r in sorted(universo, key=lambda r: r['clave']):
            if r['clave_sin_envase'] not in cubiertas:
                grupos.setdefault(r['clave_sin_envase'], r)
        nuevos, fuera = [], []
        for k, r in sorted(grupos.items()):
            desc = ' '.join(r['descripcion'].split())
            forma, _, resto = desc.partition(' Cada ')
            if not resto:                                              # texto sin «Cada…»: la forma son sus primeras palabras
                forma, resto = ' '.join(desc.split()[:2]), desc
            resto = resto.split(' contiene', 1)[1].lstrip(': ') if ' contiene' in resto else resto
            # la columna sustancia está mal en unas 94 claves: si ninguna de sus palabras sale en la descripción, se toma el
            # nombre de la descripción (lo que sigue a «contiene:» hasta la primera cifra o «equivalente»)
            palabras = [w for w in re.findall(r'[A-Z]{4,}', sin_acentos(r['sustancia']))]
            if palabras and any(w in sin_acentos(desc) for w in palabras):
                nombre = r['sustancia'].strip()
            else:
                nombre = re.split(r'\s(?:equivalente|[0-9])', resto, maxsplit=1)[0].strip(' ,.:;')
                nombre = nombre if 3 <= len(nombre) <= 120 else ''
            if not nombre:
                fuera.append(k)
                continue
            nombre = nombre[:1].upper() + nombre[1:].lower()
            frase = resto.split(' Envase')[0]
            cifras = []
            for c in re.findall(r'\d[\d.,]*(?:\s\d{3})*\s?(?:mg|g|mcg|µg|UI|mL|%|mEq|mmol|millones|U)\b(?:\s?/\s?[\d.,]*\s?(?:mL|g|L|h|dosis))?', frase):
                if c not in cifras:
                    cifras.append(c)
            base = forma.strip().capitalize() + ' ' + (' / '.join(cifras[:4]) if cifras else frase[:40])
            presentacion = base[:80].rstrip(' ,;:(')
            if (nombre.lower(), presentacion.lower()) in usados:       # lo que las distingue: su clave sin envase
                presentacion = presentacion[:80 - len(k) - 3].rstrip(' ,;:(') + f' ({k})'
            via, f_forma = via_forma[r['clave']] if r['clave'] in via_forma else via_forma[sorted(c for c in via_forma if c[:11] == k)[0]]
            if f_forma == 'inyectable o parenteral' and r['sustancia'] in via_sustancia:
                inyectable = True
            else:
                inyectable = False
            if inyectable:
                fila = via_sustancia[r['sustancia']]
                via = fila['via']
                nota = sin_acentos(fila['nota']).lower()
                m = ideal.search(nota) if ('check' in nota or 'ideal' in nota) else None    # solo si la vía de la ficha no cabía
                if m:
                    via = m.group(1)
                via = hoy.get(nombre.lower(), via)
            elif 'bucal' in sin_acentos(f_forma).lower():
                via = 'bucal'
            siguiente += 1
            usados.add((nombre.lower(), presentacion.lower()))
            nuevos.append(dict(medicamento_id=str(siguiente), nombre=nombre, presentacion=presentacion, via_administracion=via))
            self.medicamento_zip.append(dict(medicamento_id=str(siguiente), clave=k, grupo=r['grupo'], nivel_atencion=r['nivel_atencion'],
                                             riesgo_cbm=r['riesgo_embarazo']))
        self.medicamento.extend(nuevos)
        ya = {x['medicamento_id'] for x in self.medicamento_zip}
        for r in sorted(zip_, key=lambda r: r['clave']):                 # los 187 de siempre: su fila del zip (a veces varias claves por ID)
            for i in r['medicamento_id_proyecto'].split(';') if r['medicamento_id_proyecto'] else []:
                if i not in ya:
                    ya.add(i)
                    self.medicamento_zip.append(dict(medicamento_id=i, clave=r['clave_sin_envase'], grupo=r['grupo'],
                                                     nivel_atencion=r['nivel_atencion'], riesgo_cbm=r['riesgo_embarazo']))
        self.medicamento_zip.sort(key=lambda r: int(r['medicamento_id']))
        self.cambio('medicamento', '*', '(filas)', '187', str(187 + len(nuevos)),
                    f'catalogo_ampliado_M5: {len(nuevos)} medicamentos nuevos de Estudios.zip (una fila por clave sin envase, CNIS 2025, sin '
                    f'vacunas, inmunoglobulinas ni BCG); {len(fuera)} claves fuera por no poder nombrarlas: {";".join(fuera[:10])}')

    # -------------------------------------------------------------------------------------------- farmacia
    def farmacias(self):
        """Catálogo de farmacias (M2) de datos/fuentes/farmacia.csv: solo su ID, su área y su nombre. El número de área del
        archivo no se toma por bueno: cada farmacia se empareja con el área de categoría «farmacia» de su unidad, y si no
        coincide (por ejemplo si se renumera area_unidad) se detiene la depuración."""
        farmacia_area = {r['area_medica_id'] for r in self.d['area_medica'] if r['categoria'] == 'farmacia'}
        por_unidad = defaultdict(list)
        for r in self.area_unidad:
            if r['area_medica_id'] in farmacia_area:
                por_unidad[r['unidad_medica_id']].append(r['area_unidad_id'])
        self.farmacia = []
        for f in sorted(leer_csv(FUENTES_DIR / 'farmacia.csv'), key=lambda x: int(x['farmacia_id'])):
            areas = por_unidad.get(f['unidad_medica_id'], [])
            if areas != [f['area_unidad_id']]:
                raise SystemExit(f"✗ la farmacia {f['farmacia_id']} ({f['nombre']}) dice el área {f['area_unidad_id']} y la unidad "
                                 f"{f['unidad_medica_id']} tiene como farmacia {areas or 'ninguna'} en area_unidad")
            self.farmacia.append(dict(farmacia_id=f['farmacia_id'], area_unidad_id=f['area_unidad_id'], nombre=f['nombre']))
        sin = sorted(a for lista in por_unidad.values() for a in lista if a not in {f['area_unidad_id'] for f in self.farmacia})
        if sin:
            self.observar('area_de_farmacia_sin_farmacia', 'clinica/farmacia', '*', f'{len(sin)} áreas de farmacia sin fila en farmacia.csv: {sin[:8]}')

    # -------------------------------------------------------------------------------------------- catálogos de apoyo
    def apoyo(self):
        self.especialidad = sorted(self.d['especialidad'], key=lambda r: int(r['especialidad_id']))
        self.modalidad = []
        for m in self.d['modalidad']:
            if m['clave'] in MODALIDAD_SIN_CONFIRMAR:
                self.cambio('modalidad', m['clave'], '(fila)', 'cargada', 'apartada', 'modalidad_34_sin_confirmar')
                continue
            self.modalidad.append(m)
        self.diagnostico = sorted(self.d['diagnostico'], key=lambda r: int(r['diagnostico_id']))
        # diagnósticos que el catálogo del zip no trae y que las reglas de medicamentos piden (complementos/diagnosticos_nuevos.csv)
        ya = {r['clave_cie10'] for r in self.diagnostico}
        for r in leer_csv(COMPLEMENTOS / 'diagnosticos_nuevos.csv', 'clave_cie10,descripcion,categoria,fuente'):
            if r['clave_cie10'] not in ya:
                self.diagnostico.append({'diagnostico_id': str(len(self.diagnostico) + 1), 'clave_cie10': r['clave_cie10'],
                                         'descripcion': r['descripcion'], 'categoria': r['categoria']})
        self.sintoma = sorted(self.d['sintoma'], key=lambda r: int(r['sintoma_id']))
        self.direcciones()

    def direcciones(self):
        """Domicilios del v18: estado con el nombre del INEGI, municipio y código postal de un mismo lugar (como los patrones)."""
        self.direccion = []
        for r in sorted(self.d['direcciones'], key=lambda r: int(r['direccion_id'])):
            r = dict(r)
            llave = r['direccion_id']
            if r['estado'] not in self.clave_estado:
                if r['estado'] not in ALIAS_ESTADO:
                    self.apartar_direccion(r, f'estado desconocido «{r["estado"]}»')
                    continue
                self.cambio('direccion', llave, 'estado', r['estado'], ALIAS_ESTADO[r['estado']], 'estado_nombre_inegi')
                r['estado'] = ALIAS_ESTADO[r['estado']]
            clave_estado = self.clave_estado[r['estado']]
            claves = self.municipios_por_nombre.get((clave_estado, r['municipio']))
            cp_mun = self.cp_municipio.get(r['codigo_postal'])
            if not claves:                     # el v18 escribió muchos nombres sin acentos: se busca el del INEGI que se escribe igual
                parecidos = self.municipios_sin_acentos.get((clave_estado, sin_acentos(r['municipio'])))
                if parecidos and len(parecidos) == 1:
                    nombre = parecidos[0]
                    self.cambio('direccion', llave, 'municipio', r['municipio'], nombre, 'municipio_nombre_inegi: el mismo nombre con la ortografía del INEGI')
                    r['municipio'] = nombre
                    claves = self.municipios_por_nombre[(clave_estado, nombre)]
            if not claves:
                if cp_mun and cp_mun.startswith(clave_estado):
                    nombre = next(m['nombre'] for m in self.municipio if m['clave'] == cp_mun)
                    self.cambio('direccion', llave, 'municipio', r['municipio'], nombre, 'municipio_del_cp: el municipio no existe en el estado; se usa el del código postal')
                    r['municipio'] = nombre
                    claves = [cp_mun]
                else:
                    self.apartar_direccion(r, f'municipio «{r["municipio"]}» inexistente en {r["estado"]} y código postal que no lo aclara')
                    continue
            if cp_mun not in claves:
                if len(claves) > 1 or not self.cps_de[claves[0]]:
                    self.apartar_direccion(r, 'municipio homónimo o sin códigos postales y CP que no lo aclara')
                    continue
                nuevo = min(self.cps_de[claves[0]], key=lambda c: (abs(int(c) - int(r['codigo_postal'])), c))
                regla = 'cp_inexistente' if r['codigo_postal'] not in self.cp_municipio else 'cp_de_otro_municipio'
                self.cambio('direccion', llave, 'codigo_postal', r['codigo_postal'], nuevo, regla)
                r['codigo_postal'] = nuevo
            self.direccion.append(r)

    def apartar_direccion(self, fila, motivo):
        original = next(x for x in self.d['direcciones'] if x['direccion_id'] == fila['direccion_id'])
        self.apartados['direccion'].append({'motivo': motivo, **original})
        self.cambio('direccion', fila['direccion_id'], '(fila)', 'cargada', 'apartada', motivo)

    # -------------------------------------------------------------------------------------------- patrones y registros
    def patrones(self):
        self.patron = []
        for p in sorted(self.d['patron'], key=lambda r: int(r['patron_id'])):
            p = dict(p)
            llave = p['patron_id']
            estado = p['estado']
            if estado not in self.clave_estado:
                if estado not in ALIAS_ESTADO:
                    raise SystemExit(f'✗ patron {llave}: estado desconocido «{estado}» (agrégalo a ALIAS_ESTADO)')
                p['estado'] = ALIAS_ESTADO[estado]
                self.cambio('patron', llave, 'estado', estado, p['estado'], 'estado_nombre_inegi')
            claves = self.municipios_por_nombre.get((self.clave_estado[p['estado']], p['municipio']))
            if not claves:
                raise SystemExit(f'✗ patron {llave}: el municipio «{p["municipio"]}» no existe en {p["estado"]}')
            cp = p['codigo_postal']
            if self.cp_municipio.get(cp) not in claves:
                if len(claves) > 1:
                    raise SystemExit(f'✗ patron {llave}: municipio homónimo y CP que no lo aclara')
                nuevo = min(self.cps_de[claves[0]], key=lambda c: (abs(int(c) - int(cp)), c))
                regla = 'cp_inexistente' if cp not in self.cp_municipio else 'cp_de_otro_municipio'
                p['codigo_postal'] = nuevo
                self.cambio('patron', llave, 'codigo_postal', cp, nuevo, regla)
            m = RX_RFC.match(p['rfc'])
            if not m or not fecha_rfc_valida(m):
                raise SystemExit(f'✗ patron {llave}: RFC con formato o fecha inválidos: {p["rfc"]}')
            digito = digito_rfc(p['rfc'])
            if p['rfc'][-1] != digito:
                antes, p['rfc'] = p['rfc'], p['rfc'][:-1] + digito
                self.cambio('patron', llave, 'rfc', antes, p['rfc'], 'rfc_digito_verificador')
            self.patron.append(p)

    def subdelegacion_del_estado(self, registro, patron):
        """Una subdelegación que el v18 traía y el catálogo oficial no: si el patrón es del mismo estado y ese estado tiene
        una sola subdelegación, el registro pasa a ella; si no, no hay criterio y se aparta."""
        if SUBDELEGACION_SIN_FUENTE.get(registro['subdelegacion_id']) != patron['estado']:
            return None
        ooad = [o['organo_id'] for o in self.organo if o['tipo'] == 'OOAD' and o['estado'] == patron['estado']]
        subs = [x['subdelegacion_id'] for x in self.subdelegacion if x['ooad_id'] in ooad]
        return subs[0] if len(subs) == 1 else None

    def registros(self):
        por_patron = {p['patron_id']: p for p in self.patron}
        racerf = {f['fraccion']: f['clase'] for f in self.d['racerf']}
        self.registro = []
        for r in sorted(self.d['registro_patronal'], key=lambda r: int(r['registro_patronal_id'])):
            r = dict(r)
            llave = r['registro_patronal_id']
            if re.fullmatch(r'\d{1,2}', r['fraccion']):
                antes, r['fraccion'] = r['fraccion'], r['fraccion'].zfill(3)
                self.cambio('registro_patronal', llave, 'fraccion', antes, r['fraccion'], 'fraccion_tres_digitos')
            if r['subdelegacion_id'] not in self.sub_ids:
                nueva = self.subdelegacion_del_estado(r, por_patron[r['patron_id']])
                if not nueva:
                    original = next(x for x in self.d['registro_patronal'] if x['registro_patronal_id'] == llave)
                    self.apartar('registro_patronal', original, f'subdelegación {r["subdelegacion_id"]} inexistente (no está entre las '
                                 f'133 del IMSS) y el patrón no es de {SUBDELEGACION_SIN_FUENTE.get(r["subdelegacion_id"], "su estado")}', llave)
                    continue
                self.cambio('registro_patronal', llave, 'subdelegacion_id', r['subdelegacion_id'], nueva,
                            'subdelegacion_sin_fuente_a_la_del_estado: la subdelegación no está entre las 133 del IMSS (Informe de '
                            'Gestión 2018-2024); se usa la única de su estado')
                r['subdelegacion_id'] = nueva
            if r['fraccion'] not in racerf:
                original = next(x for x in self.d['registro_patronal'] if x['registro_patronal_id'] == llave)
                self.apartar('registro_patronal', original, f'fracción {r["fraccion"]} que no está en el catálogo de actividades del '
                             'RACERF (art. 196)', llave)
                continue
            if racerf[r['fraccion']] != r['clase']:
                self.cambio('registro_patronal', llave, 'clase', r['clase'], racerf[r['fraccion']],
                            f'clase_del_racerf: la fracción {r["fraccion"]} es de clase {racerf[r["fraccion"]]} en el art. 196')
                r['clase'] = racerf[r['fraccion']]
            mod = modalidad_del_registro(r['numero_registro'])
            g = grupo_patron(por_patron[r['patron_id']], self.grupos)
            if mod not in g['modalidades'].split(';'):
                original = next(x for x in self.d['registro_patronal'] if x['registro_patronal_id'] == llave)
                self.apartar('registro_patronal', original, f'registro de modalidad {mod} en un patrón del grupo «{g["grupo"]}», '
                             f'que solo admite {g["modalidades"].replace(";", ", ")} (datos/fuentes/complementos/registro_grupo.csv)', llave)
                continue
            self.registro.append(r)
        con_registro = {r['patron_id'] for r in self.registro}
        quedan = []
        for p in self.patron:
            if p['patron_id'] in con_registro:
                quedan.append(p)
            else:
                original = next(x for x in self.d['patron'] if x['patron_id'] == p['patron_id'])
                self.apartar('patron', original, 'patrón sin registro patronal: no puede tener afiliaciones hasta que se '
                             'le dé de alta uno', p['patron_id'])
        # las correcciones de un patrón apartado no aplican: se quitan de la bitácora
        apartados = {p['patron_id'] for p in self.apartados['patron']}
        self.bitacora = [b for b in self.bitacora if not (b['archivo'] == 'patron' and b['llave'] in apartados and b['columna'] != '(fila)')]
        self.patron = quedan
        for p in self.d['pendiente_34_patron']:
            self.apartados['patron'].append({'motivo': 'modalidad 34 sin confirmar: ' + MODALIDAD_SIN_CONFIRMAR['34'], **p})
            self.cambio('patron', p['patron_id'], '(fila)', 'cargada', 'apartada', 'modalidad_34_sin_confirmar')
        for r in self.d['pendiente_34_registro']:
            self.apartados['registro_patronal'].append({'motivo': 'modalidad 34 sin confirmar: ' + MODALIDAD_SIN_CONFIRMAR['34'], **r})
            self.cambio('registro_patronal', r['registro_patronal_id'], '(fila)', 'cargada', 'apartada', 'modalidad_34_sin_confirmar')
        self.fraccion = [dict(fraccion=f, clase=c) for f, c in sorted(racerf.items())]

    # -------------------------------------------------------------------------------------------- afiliaciones
    def afiliaciones(self):
        registros = {r['registro_patronal_id']: r for r in self.registro}
        todos = {r['registro_patronal_id']: r for r in self.d['registro_patronal']}
        imss = [r for r in self.registro if modalidad_del_registro(r['numero_registro']) == '33']
        afis = [dict(a) for a in sorted(self.d['afiliacion'], key=lambda a: int(a['afiliacion_id']))]
        fuera = set()

        def apartar(a, motivo):
            self.apartar('afiliacion', next(x for x in self.d['afiliacion'] if x['afiliacion_id'] == a['afiliacion_id']),
                         motivo, a['afiliacion_id'])
            fuera.add(a['afiliacion_id'])

        # 1. La modalidad de la afiliación debe ser la de su registro; la 40 y PE van en un registro del IMSS
        for a in afis:
            mod = a['modalidad_clave']
            if mod not in self.modalidades:
                apartar(a, f'modalidad {mod} sin regla en datos/fuentes/complementos/modalidad.csv')
                continue
            debe = self.modalidades[mod]['registro']
            reg = registros.get(a['registro_patronal_id'])
            if reg and modalidad_del_registro(reg['numero_registro']) == debe:
                continue
            if debe == '33':
                original = todos[a['registro_patronal_id']]
                propios = sorted({x['registro_patronal_id'] for x in afis if x is not a and x['derechohabiente_id'] == a['derechohabiente_id']
                                  and x['registro_patronal_id'] in registros
                                  and modalidad_del_registro(registros[x['registro_patronal_id']]['numero_registro']) == '33'}, key=int)
                misma = [r['registro_patronal_id'] for r in imss if r['subdelegacion_id'] == original['subdelegacion_id']]
                destino = (propios or misma or [imss[0]['registro_patronal_id']])[0]
                if not propios and not misma:
                    self.observar('registro_imss_sin_criterio', 'afiliacion', a['afiliacion_id'],
                                  f'la {mod} pasó al registro {destino} del IMSS sin criterio geográfico: ni la persona ni la '
                                  f'subdelegación {original["subdelegacion_id"]} tienen uno; revisar con el catálogo de subdelegaciones')
                regla = ('modalidad_en_registro_imss: la ' + mod + ' va en un registro del IMSS; se usa '
                         + ('el que la persona ya tiene' if propios else 'el de la misma subdelegación' if misma else 'el primero del IMSS'))
                self.cambio('afiliacion', a['afiliacion_id'], 'registro_patronal_id', a['registro_patronal_id'], destino, regla)
                a['registro_patronal_id'] = destino
            elif not reg:
                apartar(a, f'su registro patronal {a["registro_patronal_id"]} quedó apartado')
            else:
                apartar(a, f'modalidad {mod} en un registro de modalidad {modalidad_del_registro(reg["numero_registro"])}')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]

        # 2. Un registro suspendido o dado de baja no tiene afiliaciones vigentes: se cierran en su último movimiento
        movimientos = defaultdict(list)
        for a in afis:
            movimientos[a['registro_patronal_id']] += [fecha(a['fecha_alta'])] + ([fecha(a['fecha_baja'])] if a['fecha_baja'] else [])
        for a in afis:
            reg = registros[a['registro_patronal_id']]
            if not a['fecha_baja'] and reg['estatus'] != 'vigente':
                baja = max(max(movimientos[reg['registro_patronal_id']]), fecha(a['fecha_alta']) + dt.timedelta(1))
                self.cambio('afiliacion', a['afiliacion_id'], 'fecha_baja', '', baja.isoformat(),
                            f'registro_no_vigente: el registro {reg["numero_registro"]} está {reg["estatus"]}; '
                            'baja en su último movimiento')
                a['fecha_baja'] = baja.isoformat()

        por_persona = defaultdict(list)
        for a in afis:
            por_persona[a['derechohabiente_id']].append(a)

        # 3. Continuación voluntaria (40): LSS art. 218 y sin traslaparse con el régimen obligatorio ni con una pensión
        obligatorias = {c for c, m in self.modalidades.items() if m['regimen'] == 'obligatorio'}
        for a in afis:
            if a['modalidad_clave'] != '40':
                continue
            propias = por_persona[a['derechohabiente_id']]
            if not continuacion_permitida(propias, fecha(a['fecha_alta']), obligatorias - {'PE'},
                                          self.param['continuacion_semanas_minimas'], self.param['continuacion_anios']):
                apartar(a, 'continuación voluntaria sin una baja del régimen obligatorio con 52 semanas en los 5 años '
                           'previos (LSS art. 218)')
            elif any(x is not a and x['modalidad_clave'] in obligatorias and traslapan(a, x) for x in propias):
                apartar(a, 'continuación voluntaria al mismo tiempo que un empleo del régimen obligatorio o una pensión')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]
        por_persona = defaultdict(list)
        for a in afis:
            por_persona[a['derechohabiente_id']].append(a)

        # 4. Seguro facultativo (32): solo para quien no tiene otra afiliación con servicio médico; termina cuando empieza otra
        # lo que excluye al facultativo es cualquier afiliación menos la 40 (sql/11): no depende de servicio_medico (la 17 ya no lo da, D11)
        con_servicio = {c for c in self.modalidades if c != '40'}
        for a in sorted(afis, key=lambda a: (a['fecha_alta'], int(a['afiliacion_id']))):
            if a['modalidad_clave'] != '32' or a['afiliacion_id'] in fuera:
                continue
            otras = [x for x in por_persona[a['derechohabiente_id']]
                     if x is not a and x['afiliacion_id'] not in fuera and x['modalidad_clave'] in con_servicio and traslapan(a, x)]
            if not otras:
                continue
            primera = min(otras, key=lambda x: x['fecha_alta'])
            if primera['fecha_alta'] > a['fecha_alta']:
                self.cambio('afiliacion', a['afiliacion_id'], 'fecha_baja', a['fecha_baja'], primera['fecha_alta'],
                            f'facultativo_exclusivo: termina cuando empieza la afiliación {primera["afiliacion_id"]} '
                            f'(modalidad {primera["modalidad_clave"]})')
                a['fecha_baja'] = primera['fecha_alta']
            else:
                apartar(a, f'seguro facultativo que empieza cuando ya tenía la afiliación {primera["afiliacion_id"]} '
                           f'(modalidad {primera["modalidad_clave"]})')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]

        # 5. Una persona no está dos veces a la vez en el mismo registro (lo pudo causar el paso 1)
        vistos = defaultdict(list)
        for a in afis:
            clave = (a['derechohabiente_id'], a['registro_patronal_id'])
            previa = next((x for x in vistos[clave] if traslapan(a, x)), None)
            if previa:
                apartar(a, 'pensión duplicada: la persona ya tenía una pensión vigente en ese registro del IMSS'
                        if a['modalidad_clave'] == previa['modalidad_clave'] == 'PE'
                        else 'la persona ya tenía una afiliación en ese registro en las mismas fechas')
                continue
            vistos[clave].append(a)
        self.afiliacion = [a for a in afis if a['afiliacion_id'] not in fuera]
        self.observaciones = [o for o in self.observaciones if not (o['tipo'] == 'registro_imss_sin_criterio' and o['llave'] in fuera)]

    # -------------------------------------------------------------------------------------------- puestos
    def puestos(self):
        filas = self.d['puestos']
        ocupacion = {}
        for r in filas:
            if r['codigo']:
                if ocupacion.setdefault(r['codigo'], r['descripcion']) != r['descripcion']:
                    raise SystemExit(f'✗ puestos: el código SINCO {r["codigo"]} tiene dos descripciones')
                if (r['division'], r['grupo_principal'], r['subgrupo']) != (r['codigo'][0], r['codigo'][:2], r['codigo'][:3]):
                    raise SystemExit(f'✗ puestos: la jerarquía SINCO de {r["codigo"]} no corresponde a su código')
        self.ocupacion = [dict(codigo=c, descripcion=d) for c, d in sorted(ocupacion.items())]
        reglas = [dict(puesto=r['puesto'], modalidad=r['modalidad'], actividad=r['actividad_imss'], codigo_sinco=r['codigo'],
                       alternativas_sinco=r['alternativas_sinco'], origen='catalogo') for r in filas]
        codigos = defaultdict(set)
        for r in reglas:
            if r['puesto'] and r['codigo_sinco']:
                codigos[r['puesto']].add(r['codigo_sinco'])
        registros = {r['registro_patronal_id']: r for r in self.registro}

        def nueva(puesto, modalidad, actividad, motivo):
            cod = next(iter(codigos[puesto])) if len(codigos[puesto]) == 1 else ''
            reglas.append(dict(puesto=puesto, modalidad=modalidad, actividad=actividad, codigo_sinco=cod,
                               alternativas_sinco='', origen='afiliacion'))
            self.cambio('puesto', f'{puesto}|{modalidad}|{actividad}', '(fila)', '', 'restituida', motivo)

        fallas = [a for a in self.afiliacion if not puesto_valido(a['modalidad_clave'], registros[a['registro_patronal_id']]['fraccion'],
                                                                  a['puesto_trabajo'], reglas)]
        # Modalidades distintas de 10 sin puestos propios: reciben como propios todos los puestos con que se usan
        for mod in sorted({a['modalidad_clave'] for a in fallas} - {'10'}):
            if any(x['modalidad'] == mod for x in reglas):
                continue                     # tiene puestos propios y el puesto no está: lo verá la validación
            for p in sorted({a['puesto_trabajo'] for a in self.afiliacion if a['modalidad_clave'] == mod}):
                nueva(p, mod, '', f'puesto_restituido: puesto propio de la modalidad {mod}, como se usa en afiliacion')
        # Empleos (10): general si se usa en muchas divisiones; si no, de la actividad (prefijo común de sus fracciones)
        uso = defaultdict(lambda: defaultdict(set))
        for a in fallas:
            if a['modalidad_clave'] == '10' and a['puesto_trabajo']:
                fr = registros[a['registro_patronal_id']]['fraccion']
                uso[a['puesto_trabajo']][fr[0]].add(fr)
        for p, divisiones in sorted(uso.items()):
            if len(divisiones) >= self.param['puesto_general_divisiones']:
                nueva(p, '', '', f'puesto_restituido: general (se usa en {len(divisiones)} divisiones del RACERF)')
            else:
                for div, frs in sorted(divisiones.items()):
                    act = prefijo_comun(sorted(frs))
                    nueva(p, '', act, f'puesto_restituido: de la actividad {act} (fracciones {", ".join(sorted(frs))})')
        for r in [x for x in reglas if x['modalidad'] in MODALIDAD_SIN_CONFIRMAR]:
            self.cambio('puesto', f'{r["puesto"]}|{r["modalidad"]}', '(fila)', 'cargado', 'apartado', 'modalidad_34_sin_confirmar')
        reglas = [x for x in reglas if x['modalidad'] not in MODALIDAD_SIN_CONFIRMAR]
        self.puesto = sorted(reglas, key=lambda r: (r['modalidad'], r['actividad'], r['puesto'], r['origen']))

    # -------------------------------------------------------------------------------------------- clínica
    def clinica(self):
        prioridad = {c['color']: int(c['prioridad']) for c in self.colores}
        por_prioridad = {v: k for k, v in prioridad.items()}
        signos = []
        for r in self.d['triage_colores']:
            r = dict(r)
            if r['signo'] in RENOMBRE_SIGNO:
                r['signo'] = RENOMBRE_SIGNO[r['signo']]
            signos.append(r)
        renombrados = sum(r['signo'] in RENOMBRE_SIGNO for r in self.d['triage_colores'])
        if renombrados:
            self.cambio('triage_signo', '*', 'signo', 'saturacion', 'saturacion_oxigeno',
                        f'signo_como_columna: el signo se llama como su columna en signos_vitales ({renombrados} filas)')
        # Huecos: un valor que ningún color cubre se asigna al color siguiente al más grave de sus vecinos
        for signo, paso in SIGNOS_TRIAGE.items():
            rangos = sorted((numero(r['minimo']), numero(r['maximo']), r['color']) for r in signos if r['signo'] == signo)
            alcance = rangos[0][1]
            for i, (lo, hi, color) in enumerate(rangos):
                if lo > alcance + paso + 1e-9:
                    previo = max((x for x in rangos[:i] if x[1] == alcance), key=lambda x: -prioridad[x[2]])
                    grave = min(prioridad[previo[2]], prioridad[color])
                    nuevo_color = por_prioridad[min(grave + 1, 5)]
                    fmt = (lambda v: f'{v:.1f}') if paso < 1 else (lambda v: str(int(round(v))))
                    fila = dict(color=nuevo_color, signo=signo, minimo=fmt(alcance + paso), maximo=fmt(lo - paso))
                    signos.append(fila)
                    self.cambio('triage_signo', f'{nuevo_color}|{signo}', '(fila)', '',
                                f'{fila["minimo"]}–{fila["maximo"]}',
                                f'triage_sin_huecos: entre {previo[2]} ({fmt(alcance)}) y {color} ({fmt(lo)}) ningún color '
                                f'cubría el valor; se asigna el color siguiente al más grave de los dos')
                alcance = max(alcance, hi)
        self.triage_signo = sorted(signos, key=lambda r: (r['signo'], numero(r['minimo']), prioridad[r['color']]))
        # 01_triage.csv (Glasgow por color, sin traslapes) contradice a triage_colores, que es la fuente documentada
        glasgow = {(r['color'].lower(), r['valor_minimo'], r['valor_maximo']) for r in self.d['triage_glasgow']}
        actual = {(r['color'], r['minimo'], r['maximo']) for r in signos if r['signo'] == 'glasgow'}
        if glasgow != actual:
            self.observar('fuente_sustituida', 'ReglasNegocio/01_triage.csv', '*',
                          'No se usa: da Glasgow 13 solo a amarillo, 14 a verde y 15 a azul, y contradice a '
                          'triage_colores.csv (amarillo 13–15, verde y azul 15), que es la fuente documentada en el LEEME '
                          'de urgencias. El Glasgow no decide el color por sí solo: un paciente amarillo suele tener 15.')
        self.triage_gravedad = []
        colores = [c['color'] for c in sorted(self.colores, key=lambda c: int(c['prioridad']))]
        for r in self.d['triage_gravedad']:
            g = r['gravedad'].lower()
            if g != r['gravedad']:
                self.cambio('triage_gravedad', r['gravedad'], 'gravedad', r['gravedad'], g, 'clave_en_minusculas')
            self.triage_gravedad += [dict(gravedad=g, color=c, porcentaje=r[c]) for c in colores]
        self.signos_normales = self.d['signos_vitales']
        self.crecimiento = self.d['crecimiento']
        self.imc_menores = self.d['imc_menores']
        self.obesidad = []
        for r in self.d['obesidad']:
            grado = r['grado'] or 'sin_grado'
            if grado != r['grado']:
                self.cambio('obesidad', f'{r["imc_min"]}–{r["imc_max"]}', 'grado', '', grado,
                            'clave_no_vacia: el renglón sin grado es el de E66.9 «sobrepeso y obesidad no especificados»')
            self.obesidad.append(dict(grado=grado, imc_min=r['imc_min'], imc_max=r['imc_max'], porcentaje=r['peso']))
        self.cambio('obesidad', '*', 'peso', 'peso', 'porcentaje', 'columna_renombrada: es el porcentaje con que el '
                    'generador elige cada grado, no un peso corporal')

    # -------------------------------------------------------------------------------------------- observaciones
    def revisar(self):
        por_patron = {p['patron_id']: p for p in self.patron}
        for r in self.registro:
            mod, p = modalidad_del_registro(r['numero_registro']), por_patron[r['patron_id']]
            if mod in ('35', '44') and len(p['rfc']) == 12:
                self.observar('modalidad_tipo_patron', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad {mod} (de personas físicas, LSS art. 13) en {p["razon_social"]}, persona moral')
            if mod == '36' and re.match(FEDERALES, p['razon_social']):
                self.observar('modalidad_tipo_patron', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad 36 (gobiernos estatales y municipales) en {p["razon_social"]}, institución '
                              f'federal cuyos trabajadores cotizan al ISSSTE')
            if mod in ('13', '14', '30', '43') and not r['fraccion'].startswith('0'):
                self.observar('modalidad_actividad', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad {mod} (del campo) con la fracción {r["fraccion"]}, que no es de la división 0 '
                              f'(agricultura); patrón {p["razon_social"]}')
        raiz = defaultdict(list)
        for p in self.patron:
            raiz[p['rfc'][:-3]].append(p)
        for r, ps in raiz.items():
            if len(ps) > 1:
                self.observar('patron_repetido', 'patron', ';'.join(p['patron_id'] for p in ps),
                              f'comparten la raíz del RFC {r}: un plantel es un registro patronal de su institución, '
                              f'no otro patrón ({"; ".join(p["razon_social"] for p in ps)})')
        tel = defaultdict(list)
        for p in self.patron:
            tel[p['telefono']].append(p['patron_id'])
        for t, ps in tel.items():
            if len(ps) > 1:
                self.observar('telefono_repetido', 'patron', ';'.join(ps), f'el teléfono {t} es de {len(ps)} patrones')
        usados = Counter(a['registro_patronal_id'] for a in self.afiliacion)
        sin_uso = [r['registro_patronal_id'] for r in self.registro if not usados[r['registro_patronal_id']]]
        if sin_uso:
            self.observar('registro_sin_afiliaciones', 'registro_patronal', ';'.join(sin_uso),
                          f'{len(sin_uso)} registros sin ninguna afiliación')
        sin_codigo = sorted({r['puesto'] for r in self.puesto if r['puesto'] and not r['codigo_sinco']})
        self.observar('puesto_sin_sinco', 'puesto', '*', f'{len(sin_codigo)} puestos sin código SINCO: {", ".join(sin_codigo)}')

    def tablas(self):
        return {
            'geografia/estado': self.estado, 'geografia/municipio': self.municipio,
            'geografia/codigo_postal': self.codigo_postal, 'geografia/direccion': self.direccion,
            'organizacion/area_medica': self.area_medica, 'organizacion/organo_desconcentrado': self.organo,
            'organizacion/subdelegacion': self.subdelegacion, 'organizacion/tipo_unidad_medica': self.tipo_unidad,
            'organizacion/unidad_medica': self.unidad_medica, 'organizacion/area_unidad': self.area_unidad,
            'afiliacion/patron': self.patron, 'afiliacion/registro_patronal': self.registro,
            'afiliacion/fraccion': self.fraccion, 'afiliacion/afiliacion': self.afiliacion,
            'afiliacion/ocupacion_sinco': self.ocupacion, 'afiliacion/puesto': self.puesto,
            'afiliacion/modalidad': self.modalidad,
            'laboratorio/estudio': self.estudio, 'laboratorio/estudio_laboratorio': self.estudio_lab,
            'laboratorio/estudio_gabinete': self.estudio_gab, 'laboratorio/equivalencia_estudio': self.equivalencia,
            'laboratorio/estudio_area': self.estudio_area,
            'laboratorio/parametro': self.parametro,
            'laboratorio/detalle_estudio': self.detalle_estudio,
            'clinica/especialidad': self.especialidad, 'clinica/medicamento': self.medicamento,
            'clinica/medicamento_zip': self.medicamento_zip, 'clinica/farmacia': self.farmacia,
            'clinica/diagnostico': self.diagnostico, 'clinica/sintoma': self.sintoma,
            'clinica/triage_color': self.colores, 'clinica/triage_signo': self.triage_signo,
            'clinica/triage_gravedad': self.triage_gravedad, 'clinica/signos_normales_menores': self.signos_normales,
            'clinica/crecimiento': self.crecimiento, 'clinica/imc_menores': self.imc_menores,
            'clinica/obesidad': self.obesidad,
            'reglas/modalidad': list(self.modalidades.values()), 'reglas/registro_grupo': self.grupos,
            'reglas/parametros': self.parametros, 'reglas/metodos': self.metodos, 'reglas/resultados': self.resultados,
            'reglas/calendario_laboral': self.calendario, 'reglas/dias_festivos': self.festivos,
            'apartados/patron': self.apartados['patron'], 'apartados/registro_patronal': self.apartados['registro_patronal'],
            'apartados/afiliacion': self.apartados['afiliacion'], 'apartados/direccion': self.apartados['direccion'],
            'bitacora': self.bitacora, 'observaciones': self.observaciones,
        }

    def correr(self):
        self.geografia()
        self.organizacion()
        self.laboratorio()
        self.patrones()
        self.registros()
        self.afiliaciones()
        self.puestos()
        self.clinica()
        self.apoyo()
        self.medicamentos()
        self.farmacias()
        self.revisar()
        return self.tablas()


# ------------------------------------------------------------------------------------------------ validación
class Validacion:
    """Revisa los CSV escritos, sin usar nada de la depuración: llaves, referencias, formatos y reglas."""

    def __init__(self, t):
        self.t, self.errores = t, []

    def error(self, tabla, llave, texto):
        self.errores.append(f'{tabla} [{llave}]: {texto}')

    def llave(self, tabla, *columnas):
        vistos = Counter(tuple(r[c] for c in columnas) for r in self.t[tabla])
        for k, n in vistos.items():
            if n > 1:
                self.error(tabla, '|'.join(k), f'llave repetida {n} veces')
        return {tuple(r[c] for c in columnas) if len(columnas) > 1 else r[columnas[0]]: r for r in self.t[tabla]}

    def requeridos(self, tabla, columnas, llave):
        for r in self.t[tabla]:
            for c in columnas.split(','):
                if not r[c]:
                    self.error(tabla, r[llave], f'{c} vacío')

    def formato(self, tabla, columna, rx, llave, opcional=False):
        for r in self.t[tabla]:
            if (r[columna] or not opcional) and not re.fullmatch(rx, r[columna]):
                self.error(tabla, r[llave], f'{columna} «{r[columna]}» no cumple {rx}')

    def correr(self):
        self.geografia()
        self.organizacion()
        self.unidades()
        self.laboratorio()
        self.medicamento()
        self.farmacia()
        self.apoyo()
        self.afiliacion()
        self.clinica()
        self.manifiesto()
        return self.errores

    # ---------------------------------------------------------------------------------------- unidades médicas
    def unidades(self):
        t = self.t
        org = self.llave('organizacion/organo_desconcentrado', 'organo_id')
        self.formato('organizacion/organo_desconcentrado', 'organo_id', r'[1-9]\d*', 'organo_id')
        self.requeridos('organizacion/organo_desconcentrado', 'tipo,nombre', 'organo_id')
        for k, n in Counter(r['nombre'] for r in t['organizacion/organo_desconcentrado']).items():
            if n > 1:
                self.error('organizacion/organo_desconcentrado', k, 'nombre repetido')
        for o in org.values():
            if o['tipo'] not in ('OOAD', 'UMAE'):
                self.error('organizacion/organo_desconcentrado', o['organo_id'], f'tipo «{o["tipo"]}» fuera del CHECK')
            if (o['tipo'] == 'OOAD') != bool(o['estado']):
                self.error('organizacion/organo_desconcentrado', o['organo_id'], 'solo el OOAD lleva estado')
            if o['tipo'] == 'UMAE' and not o['especialidad_principal']:
                self.error('organizacion/organo_desconcentrado', o['organo_id'], 'una UMAE lleva especialidad_principal')
            if o['tipo'] == 'OOAD' and o['estado'] not in {e['nombre'] for e in t['geografia/estado']}:
                self.error('organizacion/organo_desconcentrado', o['organo_id'], f'estado «{o["estado"]}» no es del INEGI')
            if o['telefono'] and not re.fullmatch(r'\d{10}', o['telefono']):
                self.error('organizacion/organo_desconcentrado', o['organo_id'], 'teléfono sin 10 dígitos')
        sub = self.llave('organizacion/subdelegacion', 'subdelegacion_id')
        for s in sub.values():
            if s['ooad_id'] not in org or org[s['ooad_id']]['tipo'] != 'OOAD':
                self.error('organizacion/subdelegacion', s['subdelegacion_id'], f'ooad_id {s["ooad_id"]} no es un OOAD')
            if s['telefono'] and not re.fullmatch(r'\d{10}', s['telefono']):
                self.error('organizacion/subdelegacion', s['subdelegacion_id'], 'teléfono sin 10 dígitos')
        tipo = self.llave('organizacion/tipo_unidad_medica', 'clave')
        for r in tipo.values():
            if r['nivel_atencion'] not in ('1', '2', '3'):
                self.error('organizacion/tipo_unidad_medica', r['clave'], 'nivel_atencion fuera de 1, 2 y 3')
        uni = self.llave('organizacion/unidad_medica', 'unidad_medica_id')
        for k, n in Counter(r['numero_unidad'] for r in t['organizacion/unidad_medica']).items():
            if n > 1:
                self.error('organizacion/unidad_medica', k, 'numero_unidad repetido')
        usados = set()
        for u in uni.values():
            usados.add(u['tipo_unidad_medica_clave'])
            if u['tipo_unidad_medica_clave'] not in tipo:
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], f'tipo {u["tipo_unidad_medica_clave"]} inexistente')
            if u['organo_id'] not in org:
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], f'órgano {u["organo_id"]} inexistente')
            if not re.fullmatch(r'\d{5}', u['codigo_postal']):
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], 'código postal sin 5 dígitos')
            if u['hora_apertura'] and u['hora_cierre'] and u['hora_cierre'] <= u['hora_apertura']:
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], 'cierra a la hora en que abre o antes')
            if u['telefono'] and not re.fullmatch(r'\d{10}', u['telefono']):
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], 'teléfono sin 10 dígitos')
            if u['estado'] not in self.est_nombres:
                self.error('organizacion/unidad_medica', u['unidad_medica_id'], f'estado «{u["estado"]}» no es del INEGI')
        for c in set(tipo) - usados:
            self.error('organizacion/tipo_unidad_medica', c, 'tipo sin ninguna unidad')
        areas = {a['area_medica_id']: a for a in t['organizacion/area_medica']}
        vistos = set()
        for r in self.llave('organizacion/area_unidad', 'area_unidad_id').values():
            if r['unidad_medica_id'] not in uni:
                self.error('organizacion/area_unidad', r['area_unidad_id'], f'unidad {r["unidad_medica_id"]} inexistente')
            if r['area_medica_id'] not in areas:
                self.error('organizacion/area_unidad', r['area_unidad_id'], f'área {r["area_medica_id"]} inexistente')
            if r['estatus'] not in ('activa', 'inactiva', 'en_remodelacion'):
                self.error('organizacion/area_unidad', r['area_unidad_id'], f'estatus «{r["estatus"]}» fuera del CHECK')
            llave = (r['unidad_medica_id'], r['area_medica_id'], r['piso_ala'])
            if llave in vistos:
                self.error('organizacion/area_unidad', r['area_unidad_id'], 'unidad, área y piso repetidos')
            vistos.add(llave)
        # Criterio del equipo: ninguna UMF tiene camas, y la AMC está en el número fijo de UMF que dice el parámetro
        amc = next((a['area_medica_id'] for a in areas.values() if a['nombre'] == 'Atención Médica Continua'), None)
        lab = next((a['area_medica_id'] for a in areas.values() if a['nombre'] == 'Laboratorio Clínico'), None)
        por_unidad = defaultdict(set)
        for r in t['organizacion/area_unidad']:
            por_unidad[r['unidad_medica_id']].add(r['area_medica_id'])
        umf = [u for u in uni.values() if u['tipo_unidad_medica_clave'] == 'UMF']
        for u in umf:
            if any(areas[a]['admite_camas'] == 'true' for a in por_unidad[u['unidad_medica_id']] if a in areas):
                self.error('organizacion/area_unidad', u['unidad_medica_id'], 'una UMF con un área que admite camas')
            if lab in por_unidad[u['unidad_medica_id']] and amc not in por_unidad[u['unidad_medica_id']]:
                self.error('organizacion/area_unidad', u['unidad_medica_id'], 'UMF con laboratorio y sin Atención Médica Continua')
        con_amc = [u for u in umf if amc in por_unidad[u['unidad_medica_id']]]
        parametros = {p['nombre']: p['valor'] for p in t['reglas/parametros']}
        if len(con_amc) < int(parametros['umf_con_amc']):
            self.error('organizacion/area_unidad', '*', f'{len(con_amc)} UMF con AMC; el parámetro umf_con_amc pide {parametros["umf_con_amc"]}')
        ooad_con_umf = {u['organo_id'] for u in umf}
        for o in ooad_con_umf - {u['organo_id'] for u in con_amc}:
            self.error('organizacion/area_unidad', o, f'el OOAD {org[o]["nombre"]} tiene UMF y ninguna con AMC')

    # ---------------------------------------------------------------------------------------- laboratorio
    def laboratorio(self):
        t = self.t
        est = self.llave('laboratorio/estudio', 'estudio_id')
        par = self.llave('laboratorio/parametro', 'parametro_id')
        det = self.llave('laboratorio/detalle_estudio', 'detalle_estudio_id')
        lab = self.llave('laboratorio/estudio_laboratorio', 'estudio_id')
        gab = self.llave('laboratorio/estudio_gabinete', 'estudio_id')
        for campo in ('nombre', 'clave'):
            for k, n in Counter(r[campo] for r in t['laboratorio/estudio']).items():
                if n > 1:
                    self.error('laboratorio/estudio', k, f'{campo} repetido')
        for e in est.values():
            if e['nivel_atencion_minimo'] not in ('1', '2', '3'):
                self.error('laboratorio/estudio', e['estudio_id'], f'nivel_atencion_minimo «{e["nivel_atencion_minimo"]}» fuera del CHECK')
            if not e['preparacion']:
                self.error('laboratorio/estudio', e['estudio_id'], 'preparación vacía')
            if len(e['nombre']) > 160:
                self.error('laboratorio/estudio', e['estudio_id'], 'nombre de más de 160 caracteres')
            if len(e['clave']) > 12:
                self.error('laboratorio/estudio', e['estudio_id'], 'clave de más de 12 caracteres')
            if (e['estudio_id'] in lab) == (e['estudio_id'] in gab):
                self.error('laboratorio/estudio', e['estudio_id'], 'debe estar en exactamente uno de los dos subtipos')
        for tabla, ids in (('laboratorio/estudio_laboratorio', lab), ('laboratorio/estudio_gabinete', gab)):
            for k in ids:
                if k not in est:
                    self.error(tabla, k, 'estudio inexistente')
        # ids fijos (plan §18.3): laboratorio 1–469 y gabinete 470–631, cada grupo en orden de clave
        for ids, desde in ((sorted(lab), 1), (sorted(gab), 470)):
            orden = sorted(ids, key=lambda k: est[k]['clave'] if k in est else '')
            if [int(k) for k in orden] != list(range(desde, desde + len(orden))):
                self.error('laboratorio/estudio', f'desde {desde}', 'los estudio_id no son consecutivos por clave')
        categorias = {x['area_medica_id']: x['categoria'] for x in t['organizacion/area_medica']}
        areas_de = Counter(x['estudio_id'] for x in t['laboratorio/estudio_area'])
        for x in t['laboratorio/estudio_area']:
            if x['estudio_id'] not in est:
                self.error('laboratorio/estudio_area', x['estudio_id'], 'estudio inexistente')
            elif categorias.get(x['area_medica_id']) != ('laboratorio' if x['estudio_id'] in lab else 'gabinete'):
                self.error('laboratorio/estudio_area', x['estudio_id'], 'el área no es de la categoría del subtipo del estudio')
        if set(areas_de) != set(est) or any(n != 1 for n in areas_de.values()):
            self.error('laboratorio/estudio_area', '*', 'no hay exactamente una área por estudio')
        for e in t['laboratorio/estudio_laboratorio']:
            if not e['grupo'] or not e['muestra']:
                self.error('laboratorio/estudio_laboratorio', e['estudio_id'], 'grupo o muestra vacío')
        for e in t['laboratorio/estudio_gabinete']:
            if e['medio_contraste'] not in ('true', 'false') or not e['modalidad']:
                self.error('laboratorio/estudio_gabinete', e['estudio_id'], 'modalidad o medio_contraste inválidos')
        for q in t['laboratorio/equivalencia_estudio']:
            for k in q['estudio_ids'].split(';'):
                if k not in est:
                    self.error('laboratorio/equivalencia_estudio', q['estudio_proyecto_id'], f'estudio {k} inexistente')
        vistos = defaultdict(list)
        for p in par.values():
            if p['sexo'] not in ('H', 'M', 'A'):
                self.error('laboratorio/parametro', p['parametro_id'], f'sexo «{p["sexo"]}» fuera del CHECK')
            lo, hi = int(p['edad_min'] or 0), int(p['edad_max']) if p['edad_max'] else 999
            if hi < lo:
                self.error('laboratorio/parametro', p['parametro_id'], 'edad máxima menor que la mínima')
            if p['valor_ref_min'] and p['valor_ref_max'] and numero(p['valor_ref_min']) > numero(p['valor_ref_max']):
                self.error('laboratorio/parametro', p['parametro_id'], 'valor de referencia mínimo mayor que el máximo')
            for q_lo, q_hi, q_sexo in vistos[p['nombre']]:
                if (p['sexo'] == q_sexo or 'A' in (p['sexo'], q_sexo)) and lo <= q_hi and q_lo <= hi:
                    self.error('laboratorio/parametro', p['parametro_id'], f'rango traslapado de {p["nombre"]}')
            vistos[p['nombre']].append((lo, hi, p['sexo']))
        pares = Counter()
        for d in det.values():
            if d['estudio_id'] not in lab:
                self.error('laboratorio/detalle_estudio', d['detalle_estudio_id'], f'estudio {d["estudio_id"]} inexistente o no es de laboratorio')
            if d['parametro_id'] not in par:
                self.error('laboratorio/detalle_estudio', d['detalle_estudio_id'], f'parámetro {d["parametro_id"]} inexistente')
            pares[(d['estudio_id'], d['parametro_id'])] += 1
        for k, n in pares.items():
            if n > 1:
                self.error('laboratorio/detalle_estudio', '|'.join(k), 'estudio y parámetro repetidos')
        nombres = {e['nombre'] for e in est.values()}
        con_metodo = set()
        for m in t['reglas/metodos']:
            if m['estudio'] not in nombres:
                self.error('reglas/metodos', m['estudio'], 'estudio que no está en el catálogo')
            con_metodo.add(m['estudio'])
        con_parametros = {d['estudio_id'] for d in det.values()}
        for e in est.values():
            if e['estudio_id'] in con_parametros and e['nombre'] not in con_metodo:
                self.error('reglas/metodos', e['nombre'], 'estudio de laboratorio sin método')
        # calendario: fechas seguidas, día de la semana de cada fecha y días hábiles
        dias = ('lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo')
        fechas = [dt.date.fromisoformat(r['fecha']) for r in t['reglas/calendario_laboral']]
        if any(b != a + dt.timedelta(1) for a, b in zip(fechas, fechas[1:])):
            self.error('reglas/calendario_laboral', '*', 'las fechas no van de día en día')
        for r, f in zip(t['reglas/calendario_laboral'], fechas):
            if r['dia_semana'] != dias[f.weekday()]:
                self.error('reglas/calendario_laboral', r['fecha'], f'dia_semana «{r["dia_semana"]}» no es el de la fecha')
            habil = f.weekday() < 5 and r['descanso_obligatorio_lft'] != 'si'
            if (r['es_dia_habil'] == 'si') != habil:
                self.error('reglas/calendario_laboral', r['fecha'], 'es_dia_habil no coincide con fin de semana y descanso obligatorio')
        fechas_cal = {r['fecha'] for r in t['reglas/calendario_laboral']}
        for r in t['reglas/dias_festivos']:
            if r['fecha'] not in fechas_cal:
                self.error('reglas/dias_festivos', r['fecha'], 'fecha fuera del calendario')

    # ---------------------------------------------------------------------------------------- medicamento
    def medicamento(self):
        self.llave('clinica/medicamento', 'medicamento_id')
        for k, n in Counter((r['nombre'], r['presentacion']) for r in self.t['clinica/medicamento']).items():
            if n > 1:
                self.error('clinica/medicamento', '|'.join(k), 'nombre y presentación repetidos')
        self.requeridos('clinica/medicamento', 'nombre,presentacion,via_administracion', 'medicamento_id')
        vias = VIAS_MEDICAMENTO
        for r in self.t['clinica/medicamento']:
            if r['via_administracion'] not in vias:
                self.error('clinica/medicamento', r['medicamento_id'], f'vía «{r["via_administracion"]}» fuera del CHECK')
            for c, n in (('nombre', 120), ('presentacion', 80)):
                if len(r[c]) > n:
                    self.error('clinica/medicamento', r['medicamento_id'], f'{c} de más de {n} caracteres')

    # ---------------------------------------------------------------------------------------- farmacia
    def farmacia(self):
        self.llave('clinica/farmacia', 'farmacia_id')
        self.llave('clinica/farmacia', 'area_unidad_id')            # una farmacia por área
        self.requeridos('clinica/farmacia', 'area_unidad_id,nombre', 'farmacia_id')
        areas = {r['area_unidad_id'] for r in self.t['organizacion/area_unidad']}
        for r in self.t['clinica/farmacia']:
            if r['area_unidad_id'] not in areas:
                self.error('clinica/farmacia', r['farmacia_id'], f'área {r["area_unidad_id"]} inexistente')
            if len(r['nombre']) > 80:
                self.error('clinica/farmacia', r['farmacia_id'], 'nombre de más de 80 caracteres')

    # ---------------------------------------------------------------------------------------- apoyo
    def apoyo(self):
        t = self.t
        self.llave('clinica/especialidad', 'especialidad_id')
        for k, n in Counter(r['nombre'] for r in t['clinica/especialidad']).items():
            if n > 1:
                self.error('clinica/especialidad', k, 'nombre repetido')
        mod = self.llave('afiliacion/modalidad', 'clave')
        for r in mod.values():
            if r['regimen'] not in ('obligatorio', 'voluntario'):
                self.error('afiliacion/modalidad', r['clave'], f'régimen «{r["regimen"]}»')
            if r['permite_beneficiarios'] not in ('true', 'false'):
                self.error('afiliacion/modalidad', r['clave'], 'permite_beneficiarios no es true/false')
        for r in t['reglas/modalidad']:
            if r['clave'] not in mod:
                self.error('reglas/modalidad', r['clave'], 'modalidad que no está en el catálogo de modalidades')
            if r['registro'] not in mod and r['registro'] != 'PE':
                self.error('reglas/modalidad', r['clave'], f'registro {r["registro"]} que no es modalidad del catálogo')
        for g in t['reglas/registro_grupo']:
            for m in g['modalidades'].split(';'):
                if m not in mod:
                    self.error('reglas/registro_grupo', g['grupo'], f'modalidad {m} que no está en el catálogo')
        self.llave('clinica/diagnostico', 'diagnostico_id')
        for k, n in Counter((r['clave_cie10'], r['descripcion']) for r in t['clinica/diagnostico']).items():
            if n > 1:                     # una clave puede tener varias descripciones («… en seguimiento oncológico»)
                self.error('clinica/diagnostico', '|'.join(k), 'clave y descripción repetidas')
        self.formato('clinica/diagnostico', 'clave_cie10', r'[A-Z]\d{2}(\.\d{1,2})?', 'diagnostico_id')
        self.requeridos('clinica/diagnostico', 'descripcion,categoria', 'diagnostico_id')
        self.llave('clinica/sintoma', 'sintoma_id')
        self.requeridos('clinica/sintoma', 'descripcion,sistema_organo,gravedad_tipica', 'sintoma_id')
        self.llave('geografia/direccion', 'direccion_id')
        for r in t['geografia/direccion']:
            m = self.cp.get(r['codigo_postal'])
            if r['estado'] not in self.est_nombres:
                self.error('geografia/direccion', r['direccion_id'], f'estado «{r["estado"]}» no es del INEGI')
            elif not m or m['nombre'] != r['municipio'] or self.est[m['estado_clave']]['nombre'] != r['estado']:
                self.error('geografia/direccion', r['direccion_id'], f'el CP {r["codigo_postal"]} no es de {r["municipio"]}, {r["estado"]}')

    # ---------------------------------------------------------------------------------------- manifiesto
    def manifiesto(self):
        esquema = columnas_del_esquema()
        archivos = {r['archivo']: r for r in self.t['manifiesto']}
        for nombre in SALIDAS:
            if nombre != 'manifiesto' and f'{nombre}.csv' not in archivos:
                self.error('manifiesto', nombre, 'archivo sin fila en el manifiesto')
        for nombre, tabla in CARGA.items():
            fila = archivos.get(f'{nombre}.csv')
            if not fila or fila['uso'] != 'carga' or fila['tabla'] != tabla:
                self.error('manifiesto', nombre, f'debería ser de carga, tabla {tabla}')
            if tabla not in esquema:
                self.error('manifiesto', tabla, 'tabla que no existe en sql/*.sql')
            elif SALIDAS[nombre].split(',') != esquema[tabla]:
                self.error('manifiesto', nombre, f'columnas {SALIDAS[nombre]} distintas de las de la tabla {tabla}: {",".join(esquema[tabla])}')
        for r in self.t['manifiesto']:
            if r['uso'] == 'carga' and r['archivo'][:-4] not in CARGA:
                self.error('manifiesto', r['archivo'], 'archivo de carga que no está en CARGA')

    def geografia(self):
        est = self.llave('geografia/estado', 'clave')
        self.formato('geografia/estado', 'clave', r'\d{2}', 'clave')
        self.formato('geografia/estado', 'clave_renapo', r'[A-Z]{2}', 'clave')
        for col in ('nombre', 'clave_renapo'):
            for k, n in Counter(r[col] for r in self.t['geografia/estado']).items():
                if n > 1:
                    self.error('geografia/estado', k, f'{col} repetido')
        if len(est) != 32:
            self.error('geografia/estado', '*', f'{len(est)} estados, deben ser 32')
        mun = self.llave('geografia/municipio', 'clave')
        self.formato('geografia/municipio', 'clave', r'\d{5}', 'clave')
        self.requeridos('geografia/municipio', 'nombre', 'clave')
        for m in self.t['geografia/municipio']:
            if m['estado_clave'] not in est or not m['clave'].startswith(m['estado_clave']):
                self.error('geografia/municipio', m['clave'], f'estado {m["estado_clave"]} inexistente o ajeno a la clave')
        self.llave('geografia/codigo_postal', 'codigo_postal')
        self.formato('geografia/codigo_postal', 'codigo_postal', r'\d{5}', 'codigo_postal')
        for c in self.t['geografia/codigo_postal']:
            if c['municipio_clave'] not in mun:
                self.error('geografia/codigo_postal', c['codigo_postal'], f'municipio {c["municipio_clave"]} inexistente')
        self.est, self.mun = est, mun
        self.est_nombres = {e['nombre'] for e in est.values()}
        self.cp = {c['codigo_postal']: mun.get(c['municipio_clave']) for c in self.t['geografia/codigo_postal']}

    def organizacion(self):
        tabla = 'organizacion/area_medica'
        self.llave(tabla, 'area_medica_id')
        self.formato(tabla, 'area_medica_id', r'[1-9]\d*', 'area_medica_id')
        self.requeridos(tabla, 'nombre,categoria,admite_camas', 'area_medica_id')
        for k, n in Counter(r['nombre'] for r in self.t[tabla]).items():
            if n > 1:
                self.error(tabla, k, 'nombre repetido')
        for r in self.t[tabla]:
            if r['categoria'] not in CATEGORIAS_AREA:
                self.error(tabla, r['area_medica_id'], f'categoría «{r["categoria"]}» fuera del CHECK')
            if r['admite_camas'] not in ('true', 'false'):
                self.error(tabla, r['area_medica_id'], 'admite_camas no es true/false')
            if r['categoria'] == 'hospitalizacion' and r['admite_camas'] != 'true':
                self.error(tabla, r['area_medica_id'], 'un área de hospitalización admite camas')

    def afiliacion(self):
        t = self.t
        mods = self.llave('reglas/modalidad', 'clave')
        for m in t['reglas/modalidad']:
            if m['regimen'] not in ('obligatorio', 'voluntario') or m['servicio_medico'] not in ('true', 'false'):
                self.error('reglas/modalidad', m['clave'], 'régimen o servicio médico inválido')
        grupos = sorted(t['reglas/registro_grupo'], key=lambda g: int(g['orden']))
        param = {p['nombre']: int(p['valor']) for p in t['reglas/parametros']}
        # patrón
        pat = self.llave('afiliacion/patron', 'patron_id')
        self.requeridos('afiliacion/patron', 'rfc,razon_social,calle,numero_exterior,colonia,codigo_postal,municipio,estado',
                        'patron_id')
        for col in ('rfc', 'razon_social'):
            for k, n in Counter(r[col] for r in t['afiliacion/patron']).items():
                if n > 1:
                    self.error('afiliacion/patron', k, f'{col} repetido')
        for p in t['afiliacion/patron']:
            k = p['patron_id']
            m = RX_RFC.match(p['rfc'])
            if not m or not fecha_rfc_valida(m):
                self.error('afiliacion/patron', k, f'RFC {p["rfc"]} con formato o fecha inválidos')
            elif digito_rfc(p['rfc']) != p['rfc'][-1]:
                self.error('afiliacion/patron', k, f'RFC {p["rfc"]}: el dígito verificador debe ser {digito_rfc(p["rfc"])}')
            mun = self.cp.get(p['codigo_postal'])
            if not mun:
                self.error('afiliacion/patron', k, f'CP {p["codigo_postal"]} inexistente')
            elif (mun['nombre'], self.est[mun['estado_clave']]['nombre']) != (p['municipio'], p['estado']):
                self.error('afiliacion/patron', k, f'el CP {p["codigo_postal"]} es de {mun["nombre"]}, '
                           f'{self.est[mun["estado_clave"]]["nombre"]}, no de {p["municipio"]}, {p["estado"]}')
            if p['telefono'] and not re.fullmatch(r'\d{10}', p['telefono']):
                self.error('afiliacion/patron', k, f'teléfono {p["telefono"]} no es de 10 dígitos')
            if p['correo_electronico'] and not RX_CORREO.match(p['correo_electronico']):
                self.error('afiliacion/patron', k, f'correo {p["correo_electronico"]} inválido')
            for col, n in LARGO.items():
                if col in p and len(p[col]) > n:
                    self.error('afiliacion/patron', k, f'{col} pasa de {n} caracteres')
        # fracción y registro patronal
        frac = self.llave('afiliacion/fraccion', 'fraccion')
        self.formato('afiliacion/fraccion', 'fraccion', r'\d{3,4}', 'fraccion')
        self.formato('afiliacion/fraccion', 'clase', r'[1-5]', 'fraccion')
        reg = self.llave('afiliacion/registro_patronal', 'registro_patronal_id')
        self.llave('afiliacion/registro_patronal', 'numero_registro')
        con_registro = set()
        subs = {x['subdelegacion_id'] for x in t['organizacion/subdelegacion']}
        for r in t['afiliacion/registro_patronal']:
            k = r['registro_patronal_id']
            if not re.fullmatch(r'[A-Z]\d{10}', r['numero_registro']):
                self.error('afiliacion/registro_patronal', k, f'número {r["numero_registro"]} sin el formato letra + 10 dígitos')
                continue
            p = pat.get(r['patron_id'])
            if not p:
                self.error('afiliacion/registro_patronal', k, f'patrón {r["patron_id"]} inexistente')
                continue
            con_registro.add(r['patron_id'])
            if not re.fullmatch(r'[1-9]\d*', r['subdelegacion_id']):
                self.error('afiliacion/registro_patronal', k, 'subdelegacion_id inválida')
            elif r['subdelegacion_id'] not in subs:
                self.error('afiliacion/registro_patronal', k, f'subdelegación {r["subdelegacion_id"]} inexistente')
            if r['fraccion'] not in frac:
                self.error('afiliacion/registro_patronal', k, f'fracción {r["fraccion"]} inexistente')
            elif frac[r['fraccion']]['clase'] != r['clase']:
                self.error('afiliacion/registro_patronal', k, f'clase {r["clase"]} distinta a la de su fracción')
            if not re.fullmatch(r'0\.\d{1,5}', r['prima']) or not 0.005 <= float(r['prima']) <= 0.15:
                self.error('afiliacion/registro_patronal', k, f'prima {r["prima"]} fuera de 0.005–0.15')
            if r['estatus'] not in ESTATUS_REGISTRO:
                self.error('afiliacion/registro_patronal', k, f'estatus «{r["estatus"]}» inválido')
            mod = modalidad_del_registro(r['numero_registro'])
            g = grupo_patron(p, grupos)
            if mod not in g['modalidades'].split(';'):
                self.error('afiliacion/registro_patronal', k, f'modalidad {mod} no admitida en el grupo «{g["grupo"]}»')
        for k in set(pat) - con_registro:
            self.error('afiliacion/patron', k, 'patrón sin registro patronal')
        # ocupación y puestos
        ocup = self.llave('afiliacion/ocupacion_sinco', 'codigo')
        self.formato('afiliacion/ocupacion_sinco', 'codigo', r'\d{4}', 'codigo')
        self.requeridos('afiliacion/ocupacion_sinco', 'descripcion', 'codigo')
        self.llave('afiliacion/puesto', 'puesto', 'modalidad', 'actividad')
        reglas = t['afiliacion/puesto']
        for r in reglas:
            k = f'{r["puesto"]}|{r["modalidad"]}|{r["actividad"]}'
            if r['modalidad'] and r['modalidad'] not in mods:
                self.error('afiliacion/puesto', k, f'modalidad {r["modalidad"]} inexistente')
            if r['modalidad'] and r['actividad']:
                self.error('afiliacion/puesto', k, 'un puesto es de una modalidad o de una actividad, no de ambas')
            if r['actividad'] and not re.fullmatch(r'\d{1,3}', r['actividad']):
                self.error('afiliacion/puesto', k, 'actividad inválida')
            if not r['puesto'] and not r['modalidad']:
                self.error('afiliacion/puesto', k, 'solo una modalidad puede declararse sin puesto')
            if r['codigo_sinco'] and r['codigo_sinco'] not in ocup:
                self.error('afiliacion/puesto', k, f'código SINCO {r["codigo_sinco"]} inexistente')
            if r['origen'] not in ('catalogo', 'afiliacion'):
                self.error('afiliacion/puesto', k, 'origen inválido')
            if len(r['puesto']) > LARGO['puesto_trabajo']:
                self.error('afiliacion/puesto', k, 'puesto demasiado largo')
        # afiliación
        tabla = 'afiliacion/afiliacion'
        self.llave(tabla, 'afiliacion_id')
        afis = t[tabla]
        por_persona = defaultdict(list)
        obligatorias = {c for c, m in mods.items() if m['regimen'] == 'obligatorio'}
        con_servicio = {c for c in mods if c != '40'}              # como arriba: la regla del facultativo excluye todo menos la 40
        for a in afis:
            k = a['afiliacion_id']
            try:
                alta, baja, fin = fecha(a['fecha_alta']), fecha(a['fecha_baja']), fecha(a['fecha_fin_vigencia'])
            except ValueError:
                self.error(tabla, k, 'fecha inválida')
                continue
            if not alta:
                self.error(tabla, k, 'sin fecha de alta')
                continue
            if baja and baja < alta or fin and fin < alta:
                self.error(tabla, k, 'baja o fin de vigencia antes del alta')
            if not re.fullmatch(r'[1-9]\d*', a['derechohabiente_id']):
                self.error(tabla, k, 'derechohabiente_id inválido')
            r, m = reg.get(a['registro_patronal_id']), mods.get(a['modalidad_clave'])
            if not r or not m:
                self.error(tabla, k, 'registro patronal o modalidad inexistentes')
                continue
            if modalidad_del_registro(r['numero_registro']) != m['registro']:
                self.error(tabla, k, f'la modalidad {a["modalidad_clave"]} va en registros {m["registro"]}, no en '
                                     f'{r["numero_registro"]}')
            if r['estatus'] != 'vigente' and not baja:
                self.error(tabla, k, f'vigente en un registro {r["estatus"]}')
            if a['modalidad_clave'] == '32' and not fin:
                self.error(tabla, k, 'seguro facultativo sin fin de vigencia')
            if not puesto_valido(a['modalidad_clave'], r['fraccion'], a['puesto_trabajo'], reglas):
                self.error(tabla, k, f'puesto «{a["puesto_trabajo"]}» no corresponde a la modalidad '
                                     f'{a["modalidad_clave"]} ni a la fracción {r["fraccion"]}')
            por_persona[a['derechohabiente_id']].append(a)
        for persona, propias in por_persona.items():
            for i, a in enumerate(propias):
                for b in propias[i + 1:]:
                    if not traslapan(a, b):
                        continue
                    par = f'{a["afiliacion_id"]} y {b["afiliacion_id"]}'
                    if a['registro_patronal_id'] == b['registro_patronal_id']:
                        self.error(tabla, par, 'misma persona dos veces a la vez en el mismo registro')
                    ms = {a['modalidad_clave'], b['modalidad_clave']}
                    if '32' in ms and ms <= con_servicio:
                        self.error(tabla, par, 'seguro facultativo junto con otra afiliación con servicio médico')
                    if '40' in ms and (ms - {'40'}) & obligatorias:
                        self.error(tabla, par, 'continuación voluntaria junto con el régimen obligatorio o una pensión')
            for a in propias:
                if a['modalidad_clave'] == '40' and not continuacion_permitida(
                        propias, fecha(a['fecha_alta']), obligatorias - {'PE'},
                        param['continuacion_semanas_minimas'], param['continuacion_anios']):
                    self.error(tabla, a['afiliacion_id'], 'continuación voluntaria sin los requisitos del art. 218')

    def clinica(self):
        t = self.t
        col = self.llave('clinica/triage_color', 'color')
        pr = sorted((int(c['prioridad']), int(c['tiempo_maximo_min'])) for c in t['clinica/triage_color'])
        if [p for p, _ in pr] != [1, 2, 3, 4, 5] or [m for _, m in pr] != sorted(m for _, m in pr):
            self.error('clinica/triage_color', '*', 'prioridades 1–5 con tiempos crecientes')
        for signo, paso in SIGNOS_TRIAGE.items():
            rangos = sorted((numero(r['minimo']), numero(r['maximo']), r['color'])
                            for r in t['clinica/triage_signo'] if r['signo'] == signo)
            if not rangos:
                self.error('clinica/triage_signo', signo, 'sin rangos')
                continue
            alcance = rangos[0][1]
            for lo, hi, c in rangos:
                if lo > hi:
                    self.error('clinica/triage_signo', f'{c}|{signo}', 'mínimo mayor que el máximo')
                if lo > alcance + paso + 1e-9:
                    self.error('clinica/triage_signo', signo, f'hueco entre {alcance} y {lo}')
                alcance = max(alcance, hi)
        for r in t['clinica/triage_signo']:
            if r['color'] not in col or r['signo'] not in SIGNOS_TRIAGE:
                self.error('clinica/triage_signo', f'{r["color"]}|{r["signo"]}', 'color o signo desconocido')
        glasgow = [(numero(r['minimo']), numero(r['maximo'])) for r in t['clinica/triage_signo'] if r['signo'] == 'glasgow']
        if glasgow and (min(g[0] for g in glasgow) != 3 or max(g[1] for g in glasgow) != 15):
            self.error('clinica/triage_signo', 'glasgow', 'debe cubrir de 3 a 15')
        suma = defaultdict(int)
        for r in t['clinica/triage_gravedad']:
            if r['color'] not in col:
                self.error('clinica/triage_gravedad', r['gravedad'], f'color {r["color"]} desconocido')
            suma[r['gravedad']] += int(r['porcentaje'])
        for g, s in suma.items():
            if s != 100:
                self.error('clinica/triage_gravedad', g, f'los porcentajes suman {s}')
        edades = sorted((int(r['edad_min']), int(r['edad_max'])) for r in t['clinica/signos_normales_menores'])
        if edades[0][0] != 0 or edades[-1][1] != 17 or any(b[0] != a[1] + 1 for a, b in zip(edades, edades[1:])):
            self.error('clinica/signos_normales_menores', '*', f'las edades no van seguidas de 0 a 17: {edades}')
        for r in t['clinica/signos_normales_menores']:
            for s in ('sistolica', 'diastolica', 'fc', 'fr'):
                if numero(r[f'{s}_min']) >= numero(r[f'{s}_max']):
                    self.error('clinica/signos_normales_menores', r['edad_min'], f'{s}: mínimo ≥ máximo')
            if numero(r['diastolica_max']) >= numero(r['sistolica_max']):
                self.error('clinica/signos_normales_menores', r['edad_min'], 'diastólica mayor que la sistólica')
        for sexo in ('H', 'M'):
            c = sorted((int(r['edad']), numero(r['talla_cm'])) for r in t['clinica/crecimiento'] if r['sexo'] == sexo)
            if not c or any(b[1] <= a[1] for a, b in zip(c, c[1:])):
                self.error('clinica/crecimiento', sexo, 'la talla debe crecer con la edad')
            imc = sorted((int(r['edad']), r) for r in t['clinica/imc_menores'] if r['sexo'] == sexo)
            if [e for e, _ in imc] != list(range(5, 20)):
                self.error('clinica/imc_menores', sexo, 'faltan edades de 5 a 19')
            for e, r in imc:
                v = [numero(r[k]) for k in ('imc_menos1de', 'imc_mediana', 'imc_mas1de', 'imc_mas2de', 'imc_mas3de')]
                if v != sorted(v) or len(set(v)) != 5:
                    self.error('clinica/imc_menores', f'{sexo}|{e}', 'las desviaciones no van en orden')
        self.llave('clinica/obesidad', 'grado')
        if sum(int(r['porcentaje']) for r in t['clinica/obesidad']) != 100:
            self.error('clinica/obesidad', '*', 'los porcentajes no suman 100')
        for r in t['clinica/obesidad']:
            if numero(r['imc_min']) >= numero(r['imc_max']):
                self.error('clinica/obesidad', r['grado'], 'IMC mínimo ≥ máximo')


# ------------------------------------------------------------------------------------------------ resumen
def resumen(tablas, sin_procesar):
    lineas = ['# Resumen de la depuración', '',
              'Generado por `datos/depurar_catalogos.py`; no se edita a mano. Las decisiones y el significado de cada archivo están en',
              '[`docs/catalogos.md`](../../docs/catalogos.md).', '', '## Archivos', '', '| Archivo | Filas |', '|---|---:|']
    lineas += [f'| `{n}.csv` | {len(f):,} |' for n, f in tablas.items()]
    lineas += ['', '## Para qué sirve cada archivo (manifiesto.csv)', '', '| Uso | Archivos |', '|---|---:|']
    lineas += [f'| {u} | {n} |' for u, n in sorted(Counter(r['uso'] for r in tablas['manifiesto']).items())]
    lineas += ['', '## Correcciones (bitácora)', '', '| Regla | Archivo | Cambios |', '|---|---|---:|']
    cuenta = Counter((b['regla'].split(':')[0], b['archivo']) for b in tablas['bitacora'] if b['columna'] != '(fila)'
                     or b['despues'] != 'apartada')
    lineas += [f'| {r} | {a} | {n:,} |' for (r, a), n in sorted(cuenta.items())]
    lineas += ['', '## Apartados (no se cargan)', '', '| Archivo | Motivo | Filas |', '|---|---|---:|']
    for n in ('patron', 'registro_patronal', 'afiliacion', 'direccion'):
        for motivo, c in sorted(Counter(r['motivo'] for r in tablas[f'apartados/{n}']).items()):
            lineas.append(f'| {n} | {motivo} | {c:,} |')
    lineas += ['', '## Observaciones (para revisar, no rompen reglas)', '', '| Tipo | Casos |', '|---|---:|']
    lineas += [f'| {k} | {n:,} |' for k, n in sorted(Counter(o['tipo'] for o in tablas['observaciones']).items())]
    if sin_procesar:
        lineas += ['', '## CSV de los zip que este script todavía no procesa', ''] + [f'- `{n}`' for n in sin_procesar]
    (SALIDA / 'resumen.md').write_text('\n'.join(lineas) + '\n', encoding='utf-8', newline='\n')


# De qué archivo de los zip (clave de FUENTES) sale cada salida; lo demás sale de complementos o de la depuración
FUENTE_DE = {
    'geografia/estado': 'municipios', 'geografia/municipio': 'municipios', 'geografia/codigo_postal': 'codigos_postales',
    'geografia/direccion': 'direcciones', 'organizacion/area_medica': 'area_medica',
    'organizacion/organo_desconcentrado': 'organo_desconcentrado', 'organizacion/subdelegacion': 'subdelegacion',
    'organizacion/tipo_unidad_medica': 'tipo_unidad_medica', 'organizacion/unidad_medica': 'unidad_medica',
    'organizacion/area_unidad': 'area_unidad', 'afiliacion/patron': 'patron', 'afiliacion/registro_patronal': 'registro_patronal',
    'afiliacion/fraccion': 'racerf', 'afiliacion/afiliacion': 'afiliacion', 'afiliacion/ocupacion_sinco': 'puestos',
    'afiliacion/puesto': 'puestos', 'afiliacion/modalidad': 'modalidad', 'laboratorio/estudio': 'estudio',
    'laboratorio/parametro': 'parametro', 'laboratorio/detalle_estudio': 'detalle_estudio', 'clinica/especialidad': 'especialidad',
    'laboratorio/estudio_area': 'estudio', 'clinica/medicamento': 'medicamento_clave', 'clinica/medicamento_zip': 'medicamento_clave', 'clinica/diagnostico': 'diagnostico', 'clinica/sintoma': 'sintoma',
    'clinica/triage_signo': 'triage_colores', 'clinica/triage_gravedad': 'triage_gravedad',
    'clinica/signos_normales_menores': 'signos_vitales', 'clinica/crecimiento': 'crecimiento', 'clinica/imc_menores': 'imc_menores',
    'clinica/obesidad': 'obesidad', 'reglas/modalidad': 'modalidad_regla', 'reglas/registro_grupo': 'registro_grupo',
    'reglas/metodos': 'metodos', 'reglas/resultados': 'resultados', 'reglas/calendario_laboral': 'calendario_laboral',
    'reglas/dias_festivos': 'dias_festivos',
}
DESCRIPCION = {
    'laboratorio/estudio_area': 'área médica que realiza cada estudio (apoya al generador)',
    'clinica/medicamento_zip': 'clave del catálogo, grupo terapéutico y nivel de atención (Estudios.zip) de cada medicamento (apoya a las reglas)',
    'laboratorio/equivalencia_estudio': 'cada estudio del proyecto (1–74) y los estudio_id oficiales en que se reparte (apoya al generador)',
    'laboratorio/estudio_laboratorio': 'subtipo laboratorio: grupo y muestra', 'laboratorio/estudio_gabinete': 'subtipo gabinete: modalidad, contraste y preparación',
    'organizacion/area_medica': 'servicios médicos (medicina familiar, urgencias, laboratorio…) con su categoría',
    'organizacion/organo_desconcentrado': '35 OOAD y 25 UMAE', 'organizacion/subdelegacion': 'oficinas de trámites de cada OOAD',
    'organizacion/tipo_unidad_medica': 'clases de unidad médica y su nivel de atención',
    'organizacion/unidad_medica': 'unidades médicas del IMSS', 'organizacion/area_unidad': 'servicios instalados en cada unidad médica',
    'afiliacion/patron': 'patrones con su RFC y domicilio', 'afiliacion/registro_patronal': 'registros patronales (los dígitos 9 y 10 son su modalidad)',
    'afiliacion/modalidad': 'modalidades de aseguramiento', 'laboratorio/estudio': 'estudios de laboratorio y de gabinete',
    'laboratorio/parametro': 'parámetros de los estudios con sus valores de referencia', 'laboratorio/detalle_estudio': 'parámetros de cada estudio',
    'clinica/farmacia': 'farmacia de cada unidad: su área de categoría farmacia, con su nombre',
    'clinica/especialidad': 'especialidades médicas', 'clinica/medicamento': 'presentaciones del cuadro básico (nombre, presentación y vía)',
    'geografia/estado': 'las 32 entidades con su clave INEGI y su clave RENAPO', 'geografia/municipio': 'municipios y alcaldías (INEGI)',
    'geografia/codigo_postal': 'código postal de cada municipio', 'geografia/direccion': 'domicilios para los datos ficticios',
    'afiliacion/fraccion': 'fracciones del RACERF (art. 196) con su clase de riesgo', 'afiliacion/afiliacion':
    'afiliaciones depuradas de la referencia del equipo: no se cargan, sirven para comprobar el generador',
    'afiliacion/ocupacion_sinco': 'ocupaciones SINCO de los puestos', 'afiliacion/puesto': 'puestos de trabajo por modalidad o actividad',
    'clinica/diagnostico': 'claves CIE-10 del catálogo', 'clinica/sintoma': 'síntomas para las notas médicas',
    'clinica/triage_color': 'colores del triage con su tiempo máximo', 'clinica/triage_signo': 'rangos de cada signo por color',
    'clinica/triage_gravedad': 'probabilidad de cada color según la gravedad', 'clinica/signos_normales_menores': 'signos normales de los menores',
    'clinica/crecimiento': 'talla por edad', 'clinica/imc_menores': 'IMC por edad de los menores', 'clinica/obesidad': 'IMC de cada grado de obesidad',
    'reglas/modalidad': 'en qué registro va cada modalidad y si da servicio médico', 'reglas/registro_grupo':
    'qué modalidades admite cada grupo de patrones', 'reglas/parametros': 'umbrales sueltos', 'reglas/metodos': 'método de cada estudio de laboratorio',
    'reglas/resultados': 'estudios cuyo resultado depende del paciente', 'reglas/calendario_laboral': 'calendario 2025–2027 con días hábiles',
    'reglas/dias_festivos': 'días de descanso obligatorio (LFT art. 74)',
}


def manifiesto(tablas, origen, referencias):
    """Qué archivo es de carga (y a qué tabla), cuál solo apoya al generador, cuál es regla y cuál se queda en su zip."""
    filas = []
    for nombre in SALIDAS:
        if nombre == 'manifiesto':
            continue
        if nombre in CARGA:
            uso, tabla = 'carga', CARGA[nombre]
        elif nombre.startswith('apartados/'):
            uso, tabla = 'apartado', ''
        elif nombre in ('bitacora', 'observaciones'):
            uso, tabla = 'control', ''
        elif nombre in APOYO:
            uso, tabla = 'apoyo', ''
        elif nombre in REFERENCIAS_SALIDA:
            uso, tabla = 'referencia', ''
        else:
            uso, tabla = 'regla', ''
        clave = FUENTE_DE.get(nombre)
        de = origen.get(clave, '') if clave else ('datos/fuentes/complementos' if nombre.startswith(('reglas/', 'clinica/triage_color', 'geografia/estado')) else 'depuración')
        if nombre == 'clinica/farmacia':
            de = 'datos/fuentes/farmacia.csv'
        if nombre == 'clinica/medicamento':
            de += ' + datos/reglas/medicamentos.csv + complementos/medicamentos_nuevos.csv'
        filas.append(dict(archivo=f'{nombre}.csv', uso=uso, tabla=tabla, filas=str(len(tablas[nombre])), origen=de,
                          descripcion=DESCRIPCION.get(nombre, tabla.replace('_', ' ') if tabla else '')))
    for clave, (_, motivo) in REFERENCIA.items():
        if clave in origen:
            filas.append(dict(archivo='(se queda en el zip)', uso='referencia', tabla='', filas='', origen=origen[clave], descripcion=motivo))
    return filas


SQL_CARGA = RAIZ / 'sql' / '20_carga_catalogos.sql'


def carga_sql(tablas):
    """Texto de sql/20_carga_catalogos.sql: un \\copy por cada archivo de uso «carga» del manifiesto, en el orden de CARGA
    (llaves foráneas), con las columnas del propio archivo, y las secuencias al final."""
    lineas = ['-- Carga de los catálogos depurados (datos/catalogos, según su manifiesto.csv)',
              '-- ARCHIVO GENERADO por datos/depurar_catalogos.py. Ejecutar desde la carpeta raíz del proyecto:',
              '--   psql -v ON_ERROR_STOP=1 -d imss -f sql/20_carga_catalogos.sql',
              r'\set ON_ERROR_STOP on', "SET client_encoding = 'UTF8';", 'BEGIN;', '']
    llaves = []
    for nombre, tabla in CARGA.items():
        columnas = SALIDAS[nombre].split(',')
        lineas.append(f"\\copy {tabla} ({', '.join(columnas)}) FROM 'datos/catalogos/{nombre}.csv' WITH (FORMAT csv, HEADER true)")
        if columnas[0].endswith('_id'):
            llaves.append((tabla, columnas[0]))
    lineas += ['', '-- Los IDs se insertaron explícitos: avanzar las secuencias.']
    lineas += [f"SELECT setval(pg_get_serial_sequence('{t}', '{c}'), (SELECT max({c}) FROM {t})) \\g /dev/null" for t, c in llaves]
    return '\n'.join(lineas + ['', 'COMMIT;', 'ANALYZE;', ''])


# ------------------------------------------------------------------------------------------------ prueba del validador
def probar_validador():
    """Siembra, en memoria, un error a la vez en los catálogos ya depurados y comprueba que el validador lo detecta. Sin
    errores sembrados no debe haber ninguno."""
    base = leer_salida()
    base_ok = Validacion(base).correr()
    if base_ok:
        print('✗ el catálogo depurado ya trae errores; corrige eso antes de probar el validador:\n  ' + '\n  '.join(base_ok[:10]))
        return 1

    def tocar(t, tabla):
        t[tabla] = [dict(r) for r in t[tabla]]
        return t[tabla]

    def fila(t, tabla, **filtro):
        return next(r for r in tocar(t, tabla) if all(r[k] == v for k, v in filtro.items()))

    def quitar(t, tabla, **filtro):
        t[tabla] = [r for r in t[tabla] if not all(r[k] == v for k, v in filtro.items())]

    def umf_con_laboratorio(t):
        lab = next(a['area_medica_id'] for a in t['organizacion/area_medica'] if a['nombre'] == 'Laboratorio Clínico')
        amc = next(a['area_medica_id'] for a in t['organizacion/area_medica'] if a['nombre'] == 'Atención Médica Continua')
        umf = {u['unidad_medica_id'] for u in t['organizacion/unidad_medica'] if u['tipo_unidad_medica_clave'] == 'UMF'}
        con = {r['unidad_medica_id'] for r in t['organizacion/area_unidad'] if r['area_medica_id'] == lab} & umf
        return next(u for u in sorted(con, key=int) if any(r['unidad_medica_id'] == u and r['area_medica_id'] == amc
                                                         for r in t['organizacion/area_unidad'])), amc

    def ooad_sin_amc(t):
        u, amc = umf_con_laboratorio(t)
        organo = next(x['organo_id'] for x in t['organizacion/unidad_medica'] if x['unidad_medica_id'] == u)
        unidades = {x['unidad_medica_id'] for x in t['organizacion/unidad_medica'] if x['organo_id'] == organo and x['tipo_unidad_medica_clave'] == 'UMF'}
        t['organizacion/area_unidad'] = [r for r in t['organizacion/area_unidad']
                                         if not (r['unidad_medica_id'] in unidades and r['area_medica_id'] == amc)]

    def otro_dia(t):
        fila(t, 'reglas/calendario_laboral', fecha='2026-12-12')['dia_semana'] = 'lunes'

    siembras = [
        ('un estado con dos claves iguales', lambda t: tocar(t, 'geografia/estado').append(dict(t['geografia/estado'][0])), 'llave repetida'),
        ('un municipio de otro estado', lambda t: fila(t, 'geografia/municipio', clave='01001').update(estado_clave='02'), 'ajeno a la clave'),
        ('un código postal de un municipio inexistente', lambda t: tocar(t, 'geografia/codigo_postal')[0].update(municipio_clave='99999'), 'inexistente'),
        ('un área médica con categoría fuera del CHECK', lambda t: tocar(t, 'organizacion/area_medica')[0].update(categoria='cocina'), 'fuera del CHECK'),
        ('un OOAD sin estado', lambda t: fila(t, 'organizacion/organo_desconcentrado', tipo='OOAD').update(estado=''), 'solo el OOAD lleva estado'),
        ('una UMAE sin especialidad', lambda t: fila(t, 'organizacion/organo_desconcentrado', tipo='UMAE').update(especialidad_principal=''), 'lleva especialidad_principal'),
        ('una subdelegación de una UMAE', lambda t: tocar(t, 'organizacion/subdelegacion')[0].update(
            ooad_id=next(o['organo_id'] for o in t['organizacion/organo_desconcentrado'] if o['tipo'] == 'UMAE')), 'no es un OOAD'),
        ('un tipo de unidad de nivel 4', lambda t: tocar(t, 'organizacion/tipo_unidad_medica')[0].update(nivel_atencion='4'), 'nivel_atencion'),
        ('una unidad de un tipo inexistente', lambda t: tocar(t, 'organizacion/unidad_medica')[0].update(tipo_unidad_medica_clave='XXX'), 'inexistente'),
        ('una unidad que cierra antes de abrir', lambda t: tocar(t, 'organizacion/unidad_medica')[0].update(hora_apertura='20:00:00', hora_cierre='08:00:00'), 'cierra a la hora'),
        ('una unidad con teléfono de 9 dígitos', lambda t: tocar(t, 'organizacion/unidad_medica')[0].update(telefono='123456789'), 'teléfono'),
        ('un número de unidad repetido', lambda t: tocar(t, 'organizacion/unidad_medica')[1].update(numero_unidad=t['organizacion/unidad_medica'][0]['numero_unidad']), 'numero_unidad repetido'),
        ('un área de una unidad que no existe', lambda t: tocar(t, 'organizacion/area_unidad')[0].update(unidad_medica_id='999999'), 'inexistente'),
        ('un área de unidad con estatus inventado', lambda t: tocar(t, 'organizacion/area_unidad')[0].update(estatus='cerrada'), 'fuera del CHECK'),
        ('la misma área en la misma unidad y piso dos veces', lambda t: tocar(t, 'organizacion/area_unidad').append(
            dict(t['organizacion/area_unidad'][0], area_unidad_id='999999')), 'repetidos'),
        ('una UMF con laboratorio y sin AMC', lambda t: quitar(t, 'organizacion/area_unidad', unidad_medica_id=umf_con_laboratorio(t)[0],
                                                                 area_medica_id=umf_con_laboratorio(t)[1]), 'laboratorio y sin Atención Médica Continua'),
        ('un OOAD sin ninguna UMF con AMC', ooad_sin_amc, 'ninguna con AMC'),
        ('menos UMF con AMC que las del parámetro', lambda t: fila(t, 'reglas/parametros', nombre='umf_con_amc').update(valor='9999'), 'umf_con_amc'),
        ('un estudio con nivel de atención inexistente', lambda t: tocar(t, 'laboratorio/estudio')[0].update(nivel_atencion_minimo='9'), 'fuera del CHECK'),
        ('dos rangos de un parámetro que se traslapan', lambda t: tocar(t, 'laboratorio/parametro').append(
            dict(t['laboratorio/parametro'][0], parametro_id='99999')), 'traslapado'),
        ('un renglón de estudio con un parámetro inexistente', lambda t: tocar(t, 'laboratorio/detalle_estudio')[0].update(parametro_id='99999'), 'inexistente'),
        ('un estudio de laboratorio sin método', lambda t: quitar(t, 'reglas/metodos', estudio=t['reglas/metodos'][0]['estudio']), 'sin método'),
        ('un método de un estudio que no existe', lambda t: tocar(t, 'reglas/metodos')[0].update(estudio='Estudio inventado'), 'no está en el catálogo'),
        ('un sábado con otro nombre', otro_dia, 'dia_semana'),
        ('un domingo hábil', lambda t: fila(t, 'reglas/calendario_laboral', fecha='2026-12-13').update(es_dia_habil='si'), 'es_dia_habil'),
        ('un medicamento repetido', lambda t: tocar(t, 'clinica/medicamento').append(dict(t['clinica/medicamento'][0], medicamento_id='99999')), 'repetidos'),
        ('un medicamento sin vía de administración', lambda t: tocar(t, 'clinica/medicamento')[0].update(via_administracion=''), 'vacío'),
        ('un diagnóstico con la clave mal escrita', lambda t: tocar(t, 'clinica/diagnostico')[0].update(clave_cie10='12.3'), 'no cumple'),
        ('una regla de modalidad que no está en el catálogo', lambda t: tocar(t, 'reglas/modalidad')[0].update(clave='99'), 'no está en el catálogo'),
        ('un grupo de patrones con una modalidad que no existe', lambda t: tocar(t, 'reglas/registro_grupo')[0].update(modalidades='77'), 'no está en el catálogo'),
        ('una dirección con el CP de otro municipio', lambda t: tocar(t, 'geografia/direccion')[0].update(
            codigo_postal=t['geografia/codigo_postal'][-1]['codigo_postal']), 'no es de'),
        ('un patrón con el dígito del RFC cambiado', lambda t: tocar(t, 'afiliacion/patron')[0].update(
            rfc=t['afiliacion/patron'][0]['rfc'][:-1] + ('0' if t['afiliacion/patron'][0]['rfc'][-1] != '0' else '1')), 'dígito verificador'),
        ('un registro con una subdelegación inexistente', lambda t: tocar(t, 'afiliacion/registro_patronal')[0].update(subdelegacion_id='75'), 'inexistente'),
        ('un archivo de carga fuera del manifiesto', lambda t: quitar(t, 'manifiesto', archivo='organizacion/unidad_medica.csv'), 'manifiesto'),
        ('un archivo de carga que cambia de tabla', lambda t: fila(t, 'manifiesto', archivo='laboratorio/estudio.csv').update(tabla='parametro'), 'debería ser de carga'),
        ('triage con porcentajes que no suman 100', lambda t: tocar(t, 'clinica/triage_gravedad')[0].update(porcentaje='99'), 'suman'),
    ]
    fallos = []
    for descripcion, siembra, texto in siembras:
        t = dict(base)
        try:
            siembra(t)
            errores = Validacion(t).correr()
        except Exception as e:                                   # una siembra que no se puede armar también es un fallo
            fallos.append(f'{descripcion}: la siembra falló ({type(e).__name__}: {e})')
            continue
        if not any(texto in e for e in errores):
            fallos.append(f'{descripcion}: no se detectó (se esperaba «{texto}»; salió {errores[:2] or "ningún error"})')
    print(f'Prueba del validador: {len(siembras) - len(fallos)} de {len(siembras)} errores sembrados detectados, '
          f'0 errores en el catálogo sin sembrar')
    for f in fallos:
        print('  ✗ ' + f)
    return 1 if fallos else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--verificar', action='store_true', help='solo valida datos/catalogos/, sin volver a generarlo')
    ap.add_argument('--probar', action='store_true', help='siembra errores en memoria y comprueba que el validador los detecta')
    args = ap.parse_args()
    if not args.verificar and not args.probar:
        datos, sin_procesar, precedencia, origen = fuentes()
        tablas = Depuracion(datos, precedencia, origen).correr()
        tablas['manifiesto'] = manifiesto(tablas, origen, REFERENCIA)
        escribir(tablas)
        SQL_CARGA.write_text(carga_sql(tablas), encoding='utf-8', newline='\n')
        resumen(tablas, sin_procesar)
        b = tablas['bitacora']
        apartados = sum(len(tablas[f'apartados/{n}']) for n in ('patron', 'registro_patronal', 'afiliacion', 'direccion'))
        print(f'→ Escrito en {SALIDA.relative_to(RAIZ)}: {len(SALIDAS)} archivos, {len(b):,} cambios en la '
              f'bitácora, {apartados:,} filas apartadas, {len(tablas["observaciones"]):,} observaciones')
        if sin_procesar:
            print(f'  ⚠ CSV de los zip sin procesar: {", ".join(sin_procesar)}')
    if args.probar:
        sys.exit(probar_validador())
    errores = Validacion(leer_salida()).correr()
    if not SQL_CARGA.exists() or SQL_CARGA.read_text(encoding='utf-8') != carga_sql(None):
        errores.append('sql/20_carga_catalogos.sql no corresponde a los catálogos de carga: vuelve a correr datos/depurar_catalogos.py')
    if errores:
        print(f'✗ {len(errores)} errores de validación:')
        print('\n'.join('  ' + e for e in errores[:60]) + ('\n  …' if len(errores) > 60 else ''))
        sys.exit(1)
    print('✓ Validación: llaves, referencias, formatos y reglas de negocio sin errores')


if __name__ == '__main__':
    main()

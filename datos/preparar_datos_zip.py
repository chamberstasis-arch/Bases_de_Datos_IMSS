#!/usr/bin/env python3
"""Lleva los catálogos oficiales (Catalogos_BD_IMSS_v18-*.zip, carpeta 01_carga_directa_postgresql) a los CSV y al
script de carga del modelo modelo/IMSS_relacional_v20.drawio.

El zip ya trae un CSV por tabla con las columnas del modelo v20 (UTF-8 con BOM, vacío = NULL), así que aquí no se
cambia ningún dato salvo un formato: la fracción del registro patronal es de tres dígitos (Catálogo de Actividades del
RACERF, art. 196) y algunas perdieron el cero inicial ('11' -> '011'), como advierte el README del zip que pasa al
abrirlo en Excel. El estudio llega con su área (area_medica_id) y en el modelo solo guarda su tipo (laboratorio o
gabinete): se toma de la categoría de esa área. La modalidad 34 (personas trabajadoras del hogar) ya no existe: desde
noviembre de 2022 esas personas se afilian en la modalidad 10, y no se carga. El Perfil Prenatal (mujeres de 15 a 45
años) llega ligado a siete rangos de hombres y de niños (hemoglobina, hematocrito y leucocitos) que nadie admitido para
el estudio puede usar: se quitan esos renglones de detalle_estudio (comun.renglones_fuera_del_estudio). Los tipos de
unidad médica que ninguna unidad usa (CAPRE y UM_COVID: el zip depuró sus unidades temporales) no se cargan. El área que pide un estudio y la que lo realiza salen de sus citas
(reunión del 8 de diciembre). Se comprueba que cada archivo tenga exactamente las columnas de su tabla y que los rangos de
referencia de los parámetros no se traslapen, y se copia sin BOM a datos/csv_zip. Las reglas de negocio de cada fila
(modalidad del registro patronal, código postal del estado, clase de la fracción…) las revisan los disparadores al
cargar (sql/11_reglas.sql) y fn_exigir_reglas() al final.

Salida: datos/csv_zip/*.csv y sql/20_carga_datos_zip.sql
Uso:    python3 datos/preparar_datos_zip.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Carga, catalogo, encabezado, entero, renglones_fuera_del_estudio, ruta_zip, validar_parametros  # noqa: E402
from reglas import leer  # noqa: E402

DOMICILIO = ['calle', 'numero_exterior', 'colonia', 'codigo_postal', 'ciudad', 'municipio', 'estado']
# Tablas en orden de carga (llaves foráneas) con las columnas que trae el zip
TABLAS = [
    ('organo_desconcentrado', ['organo_id', 'tipo', 'nombre', 'nombre_director', 'telefono', 'estado', 'especialidad_principal']),
    ('tipo_unidad_medica', ['clave', 'nombre', 'nivel_atencion']),
    ('area_medica', ['area_medica_id', 'nombre', 'descripcion', 'categoria', 'admite_camas']),
    ('especialidad', ['especialidad_id', 'nombre']),
    ('parametro', ['parametro_id', 'nombre', 'unidad_medida', 'sexo', 'edad_min', 'edad_max', 'valor_ref_min',
                   'valor_ref_max', 'valor_ref_texto']),
    ('modalidad', ['clave', 'regimen', 'descripcion', 'permite_beneficiarios']),
    ('medicamento', ['medicamento_id', 'nombre', 'presentacion', 'via_administracion']),
    ('patron', ['patron_id', 'rfc', 'razon_social', *DOMICILIO, 'telefono', 'correo_electronico']),
    ('subdelegacion', ['subdelegacion_id', 'ooad_id', 'nombre', 'municipio', 'telefono']),
    ('unidad_medica', ['unidad_medica_id', 'tipo_unidad_medica_clave', 'organo_id', 'numero_unidad', 'nombre',
                       'hora_apertura', 'hora_cierre', *DOMICILIO, 'telefono']),
    ('estudio', ['estudio_id', 'area_medica_id', 'nombre', 'preparacion']),
    ('area_unidad', ['area_unidad_id', 'unidad_medica_id', 'area_medica_id', 'piso_ala', 'estatus']),
    ('detalle_estudio', ['detalle_estudio_id', 'estudio_id', 'parametro_id']),
    ('registro_patronal', ['registro_patronal_id', 'patron_id', 'subdelegacion_id', 'numero_registro', 'clase', 'fraccion',
                           'prima', 'estatus']),
]


# Columnas del modelo que cambian respecto al zip: el estudio guarda su tipo en vez del área
MODELO = {'estudio': ['estudio_id', 'tipo', 'nombre', 'preparacion'],
          'medicamento': ['medicamento_id', 'nombre', 'presentacion', 'via_administracion', 'dosis_maxima_dia', 'uso',
                          'riesgo_embarazo']}
# y el medicamento gana su dosis máxima, su uso y su riesgo en el embarazo, que el zip no trae: salen de
# datos/reglas/medicamentos.csv (CNIS 2025), de la fila propia de cada presentación
POSOLOGIA = ('dosis_maxima_dia', 'uso', 'riesgo_embarazo')


def posologia(filas):
    reglas = [x for x in leer('medicamentos') if x['dosis_maxima_dia']]
    for f in filas:
        nombre, pres = f['nombre'].lower(), f['presentacion'].lower()
        propias = [x for x in reglas if re.search(x['patron'], nombre)
                   and (x['presentacion'] is None or re.search(x['presentacion'], pres))]
        if len(propias) != 1:
            raise SystemExit(f"✗ el medicamento «{f['nombre']} {f['presentacion']}» tiene {len(propias)} filas con su "
                             'posología en datos/reglas/medicamentos.csv (debe tener una)')
        f.update({k: propias[0][k] for k in POSOLOGIA})
# Modalidades del zip que ya no existen: no se cargan
SIN_VIGENCIA = {'34': 'personas trabajadoras del hogar, en la modalidad 10 desde noviembre de 2022'}


def main():
    print(f'  zip: {os.path.basename(ruta_zip())}')
    c = Carga('csv_zip')
    categoria = {}
    con_unidades = {f['tipo_unidad_medica_clave'] for f in catalogo('unidad_medica')}
    fuera = set(renglones_fuera_del_estudio(catalogo('estudio'), catalogo('parametro'), catalogo('detalle_estudio')))
    for tabla, columnas in TABLAS:
        recibidas = encabezado(tabla)
        if recibidas != columnas:
            raise SystemExit(f'✗ {tabla}.csv no trae las columnas del modelo v20:\n    trae   {recibidas}\n'
                             f'    espera {columnas}')
        filas = catalogo(tabla)
        if tabla == 'registro_patronal':
            sin_cero = [f for f in filas if len(f['fraccion']) < 3]
            for f in sin_cero:
                f['fraccion'] = f['fraccion'].zfill(3)
            if sin_cero:
                print(f'  fracción con el cero inicial restaurado: {len(sin_cero)} registros patronales')
        if tabla == 'modalidad':
            for f in filas:
                if f['clave'] in SIN_VIGENCIA:
                    print(f"  modalidad {f['clave']} sin cargar: {SIN_VIGENCIA[f['clave']]}")
            filas = [f for f in filas if f['clave'] not in SIN_VIGENCIA]
        if tabla == 'area_medica':
            categoria = {f['area_medica_id']: f['categoria'] for f in filas}
        if tabla == 'estudio':
            for f in filas:
                f['tipo'] = categoria.get(f['area_medica_id'])
                if f['tipo'] not in ('laboratorio', 'gabinete'):
                    raise SystemExit(f"✗ el estudio «{f['nombre']}» es de un área que no es de laboratorio ni de gabinete")
            columnas = MODELO['estudio']
        if tabla == 'medicamento':
            posologia(filas)
            columnas = MODELO['medicamento']
        if tabla == 'tipo_unidad_medica':
            sin_unidades = [f['clave'] for f in filas if f['clave'] not in con_unidades]
            filas = [f for f in filas if f['clave'] in con_unidades]
            print(f"  tipos de unidad médica sin ninguna unidad, sin cargar: {', '.join(sin_unidades)}")
        if tabla == 'detalle_estudio':
            filas = [f for f in filas if f['detalle_estudio_id'] not in fuera]
            print(f'  renglones de estudio fuera del rango de su estudio, sin cargar: {len(fuera)}')
        if tabla == 'parametro':
            validar_parametros([dict(p, edad_min=entero(p['edad_min']), edad_max=entero(p['edad_max'])) for p in filas])
        c.tabla(tabla, columnas, [[f[k] for k in columnas] for f in filas])
    c.escribir('sql/20_carga_datos_zip.sql', 'Carga de los catálogos oficiales (zip Catalogos_BD_IMSS_v18)', [
        (t, columnas[0]) for t, columnas, _ in c.tablas if columnas[0].endswith('_id')])   # sin secuencia: PK de código


if __name__ == '__main__':
    main()

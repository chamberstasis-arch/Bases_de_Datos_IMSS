#!/usr/bin/env python3
"""Lleva los catálogos oficiales (Catalogos_BD_IMSS_v18-*.zip, carpeta 01_carga_directa_postgresql) a los CSV y al
script de carga del modelo modelo/IMSS_relacional_v18.drawio.

El zip ya trae un CSV por tabla con las columnas del modelo v18 (UTF-8 con BOM, vacío = NULL), así que aquí no se
cambia ningún dato salvo un formato: la fracción del registro patronal es de tres dígitos (Catálogo de Actividades del
RACERF, art. 196) y algunas perdieron el cero inicial ('11' -> '011'), como advierte el README del zip que pasa al
abrirlo en Excel. Se comprueba que cada archivo tenga exactamente las columnas de su tabla y que los rangos de
referencia de los parámetros no se traslapen, y se copia sin BOM a datos/csv_zip. Las reglas de negocio de cada fila
(modalidad del registro patronal, código postal del estado, clase de la fracción…) las revisan los disparadores al
cargar (sql/11_reglas.sql) y fn_exigir_reglas() al final.

Salida: datos/csv_zip/*.csv y sql/20_carga_datos_zip.sql
Uso:    python3 datos/preparar_datos_zip.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import Carga, catalogo, encabezado, entero, ruta_zip, validar_parametros  # noqa: E402

DOMICILIO = ['calle', 'numero_exterior', 'colonia', 'codigo_postal', 'ciudad', 'municipio', 'estado']
# Tablas en orden de carga (llaves foráneas) con las columnas del modelo v18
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


def main():
    print(f'  zip: {os.path.basename(ruta_zip())}')
    c = Carga('csv_zip')
    for tabla, columnas in TABLAS:
        recibidas = encabezado(tabla)
        if recibidas != columnas:
            raise SystemExit(f'✗ {tabla}.csv no trae las columnas del modelo v18:\n    trae   {recibidas}\n'
                             f'    espera {columnas}')
        filas = catalogo(tabla)
        if tabla == 'registro_patronal':
            sin_cero = [f for f in filas if len(f['fraccion']) < 3]
            for f in sin_cero:
                f['fraccion'] = f['fraccion'].zfill(3)
            if sin_cero:
                print(f'  fracción con el cero inicial restaurado: {len(sin_cero)} registros patronales')
        if tabla == 'parametro':
            validar_parametros([dict(p, edad_min=entero(p['edad_min']), edad_max=entero(p['edad_max'])) for p in filas])
        c.tabla(tabla, columnas, [[f[k] for k in columnas] for f in filas])
    c.escribir('sql/20_carga_datos_zip.sql', 'Carga de los catálogos oficiales (zip Catalogos_BD_IMSS_v18)', [
        (t, columnas[0]) for t, columnas, _ in c.tablas if columnas[0].endswith('_id')])   # sin secuencia: PK de código


if __name__ == '__main__':
    main()

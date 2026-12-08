#!/usr/bin/env python3
"""Convierte los catálogos oficiales (Catalogos_BD_IMSS_v15-*.zip, carpeta 01_carga_directa_postgresql) en los CSV y
el script de carga del modelo modelo/IMSS_relacional_v17.drawio.

El zip trae una hoja por tabla con las columnas de la versión 15. Aquí se:
  · restaura lo que Excel alteró: códigos postales sin el cero inicial (1645 -> 01645) y teléfonos guardados como
    número en notación científica (4.499139022E9 -> 4499139022);
  · toma un solo teléfono y un solo correo por fila (el modelo los tiene como columnas simples);
  · junta OOAD y UMAE en organo_desconcentrado, con su tipo (el domicilio de la UMAE no se carga: es el de su unidad);
  · da a Medicina Familiar su categoría propia, medicina_familiar: de ella sale el tipo de cita;
  · sustituye el número del registro patronal reservado (posible dato tomado de un documento real);
  · da patrón a los registros patronales que el zip deja sin él (pensiones e incorporación voluntaria): el modelo lo
    exige, y en el IMSS esos registros los administra el propio Instituto, que se agrega como patrón;
  · agrega la modalidad PE, para pensionados (clave interna, no oficial): de ella sale su tipo de asegurado;
  · repite un parámetro por cada rango de referencia que su texto da por sexo o por edad (Hemoglobina para hombres y
    para mujeres), y en detalle_estudio cada estudio lleva todos sus renglones;
  · no carga los catálogos de parentesco, tipo de nota, ramo de seguro ni tipo de incapacidad: son claves con CHECK.
Cada dato que cambia (no los formatos de Excel) queda en datos/ajustes_zip.csv.

Salida: datos/csv_zip/*.csv y sql/20_carga_datos_zip.sql
Uso:    python3 datos/preparar_datos_zip.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import (MODALIDAD_PENSIONADOS, Ajustes, Carga, cp, digitos, entero, hoja, lista,  # noqa: E402
                   parametros_por_rango, ruta_zip, texto)
from plantilla import ESTUDIO_SEXO_EDAD  # noqa: E402

# Estudios de un solo sexo: no llevan los rangos de referencia del otro (comun.parametros_por_rango)
SEXO_ESTUDIO = {i: s for i, (s, _, _) in ESTUDIO_SEXO_EDAD.items() if s}

# Registros patronales cuyo número se sustituye por uno ficticio (el zip trae uno que parece tomado de un documento real)
REGISTROS_RESERVADOS = {1}
# Patrón de los registros sin patrón en el zip: el IMSS (datos públicos de su oficina central)
IMSS = dict(rfc='IMS421231I45', razon_social='Instituto Mexicano del Seguro Social', calle='Paseo de la Reforma',
            numero_exterior='476', colonia='Juárez', codigo_postal='06600', ciudad='Ciudad de México', municipio='Cuauhtémoc',
            estado='Ciudad de México', telefono=None, correo_electronico=None)
DOMICILIO = ['calle', 'numero_exterior', 'colonia', 'codigo_postal', 'ciudad', 'municipio', 'estado']


def hora(v):
    """'08:00:00' tal cual; si Excel la guardó como fracción de día, se convierte."""
    s = texto(v)
    if s is None or ':' in s:
        return s
    minutos = min(round(float(s) * 1440), 1439)
    return f'{minutos // 60:02d}:{minutos % 60:02d}:00'


def booleano(v):
    return {'1': True, '0': False, 'true': True, 'false': False}[texto(v).lower()]


def decimal(v):
    s = texto(v)
    return None if s is None else s


def main():
    print(f'  zip: {os.path.basename(ruta_zip())}')
    c = Carga('csv_zip')
    a = Ajustes()

    def h(nombre):
        return hoja(nombre, carpeta='01_carga_directa_postgresql')

    def domicilio(tabla, id_, r):
        return (a.recortar(f'{tabla}.calle', id_, r['calle'], 120), a.recortar(f'{tabla}.numero_exterior', id_, r['numero'], 10) or 'S/N',
                a.recortar(f'{tabla}.colonia', id_, r['colonia'], 80), cp(r['codigo_postal']),
                a.recortar(f'{tabla}.ciudad', id_, r['ciudad'], 80), texto(r['municipio']), texto(r['estado']))

    # ---------------------------------------------------------------- organización
    umae = {entero(r['organo_id']): r for r in h('14_umae.xlsx')}
    ooad = {entero(r['organo_id']): r for r in h('15_ooad.xlsx')}

    def organo(r):
        i = entero(r['organo_id'])
        x = ooad.get(i) or umae[i]
        es_ooad = i in ooad
        return (i, 'OOAD' if es_ooad else 'UMAE', texto(r['nombre']),
                texto(x['nombre_director' if es_ooad else 'director']),
                a.telefono('organo_desconcentrado.telefono', i, x['telefono']),
                texto(x['estado_ubicacion']) if es_ooad else None,
                None if es_ooad else a.recortar('organo_desconcentrado.especialidad_principal', i,
                                                x['especialidad_principal'], 80))

    c.tabla('organo_desconcentrado',
            ['organo_id', 'tipo', 'nombre', 'nombre_director', 'telefono', 'estado', 'especialidad_principal'],
            [organo(r) for r in h('01_organo_desconcentrado.xlsx')])
    c.tabla('tipo_unidad_medica', ['tipo_unidad_medica_id', 'clave', 'nombre', 'nivel_atencion'],
            [(entero(r['tipo_unidad_medica_id']), texto(r['clave']), texto(r['nombre']), entero(r['nivel_atencion']))
             for r in h('02_tipo_unidad_medica.xlsx')])
    c.tabla('area_medica', ['area_medica_id', 'nombre', 'descripcion', 'categoria', 'admite_camas'],
            [(entero(r['area_medica_id']), texto(r['nombre']), texto(r['descripcion']),
              'medicina_familiar' if texto(r['nombre']) == 'Medicina Familiar' else texto(r['categoria']),
              booleano(r['admite_camas'])) for r in h('03_area_medica.xlsx')])
    subs = h('18_subdelegacion.xlsx')
    c.tabla('subdelegacion', ['subdelegacion_id', 'ooad_id', 'nombre', 'municipio', 'telefono'],
            [(entero(r['subdelegacion_id']), entero(r['ooad_id']), texto(r['nombre']), texto(r['municipio']),
              a.telefono('subdelegacion.telefono', entero(r['subdelegacion_id']), r['telefono'])) for r in subs])
    unidades = h('16_unidad_medica.xlsx')
    c.tabla('unidad_medica',
            ['unidad_medica_id', 'tipo_unidad_medica_id', 'organo_id', 'numero_unidad', 'nombre', 'hora_apertura',
             'hora_cierre', *DOMICILIO, 'telefono'],
            [(entero(u['unidad_medica_id']), entero(u['tipo_unidad_medica_id']), entero(u['organo_id']),
              texto(u['numero_unidad']), a.recortar('unidad_medica.nombre', entero(u['unidad_medica_id']), u['nombre'], 120),
              hora(u['hora_apertura']), hora(u['hora_cierre']), *domicilio('unidad_medica', entero(u['unidad_medica_id']), u),
              a.telefono('unidad_medica.telefono', entero(u['unidad_medica_id']), u['telefono']))
             for u in unidades])
    c.tabla('area_unidad', ['area_unidad_id', 'unidad_medica_id', 'area_medica_id', 'piso_ala', 'estatus'],
            [(entero(r['area_unidad_id']), entero(r['unidad_medica_id']), entero(r['area_medica_id']), texto(r['piso_ala']),
              texto(r['estatus'])) for r in h('19_area_unidad.xlsx')])

    # ---------------------------------------------------------------- personal, derechohabiencia, afiliación
    c.tabla('especialidad', ['especialidad_id', 'nombre'],
            [(entero(r['especialidad_id']), texto(r['nombre'])) for r in h('10_especialidad.xlsx')])
    patrones = h('06_patron.xlsx')

    def correo(id_, valor):
        partes = lista(valor)
        if len(partes) > 1:
            a.anotar('patron.correo_electronico', id_, valor, partes[0], 'la columna admite un solo correo')
        return partes[0] if partes else None

    filas_patron = [(entero(r['patron_id']), texto(r['rfc']),
                     a.recortar('patron.razon_social', entero(r['patron_id']), r['razon_social'], 150),
                     *domicilio('patron', entero(r['patron_id']), r), a.telefono('patron.telefono', entero(r['patron_id']), r['telefono']),
                     correo(entero(r['patron_id']), r['correo_electronico'])) for r in patrones]
    imss = max(f[0] for f in filas_patron) + 1
    a.anotar('patron', imss, '(no existe)', IMSS['razon_social'],
             'se agrega como patrón de los registros de pensiones e incorporación voluntaria (el modelo exige patrón)')
    filas_patron.append((imss, IMSS['rfc'], IMSS['razon_social'], *(IMSS[x] for x in DOMICILIO), IMSS['telefono'],
                         IMSS['correo_electronico']))
    c.tabla('patron', ['patron_id', 'rfc', 'razon_social', *DOMICILIO, 'telefono', 'correo_electronico'], filas_patron)

    def registro(r):
        i = entero(r['registro_patronal_id'])
        numero = texto(r['numero_registro'])
        if i in REGISTROS_RESERVADOS:
            a.anotar('registro_patronal.numero_registro', i, '(reservado)', f'{i:011d}',
                     'se sustituye por uno ficticio: parece tomado de un documento real')
            numero = f'{i:011d}'
        patron = entero(r['patron_id'])
        if patron is None:
            a.anotar('registro_patronal.patron_id', i, '(vacío)', imss,
                     'registro de pensiones o incorporación voluntaria: el modelo exige patrón; lo administra el IMSS')
            patron = imss
        return (i, patron, entero(r['subdelegacion_id']), numero, entero(r['clase']),
                digitos(r['fraccion']).zfill(3), decimal(r['prima']), texto(r['estado']))

    c.tabla('registro_patronal',
            ['registro_patronal_id', 'patron_id', 'subdelegacion_id', 'numero_registro', 'clase', 'fraccion', 'prima', 'estatus'],
            [registro(r) for r in h('21_registro_patronal.xlsx')])
    modalidades = [(entero(r['modalidad_id']), texto(r['clave']), texto(r['regimen']).lower(), texto(r['descripcion']),
                    booleano(r['permite_beneficiarios'])) for r in h('07_modalidad.xlsx')]
    pe = MODALIDAD_PENSIONADOS
    modalidades.append((max(m[0] for m in modalidades) + 1, pe['clave'], pe['regimen'], pe['descripcion'],
                        pe['permite_beneficiarios']))
    a.anotar('modalidad', modalidades[-1][0], '(no existe)', pe['clave'],
             'modalidad interna para pensionados (no oficial): compartían la 10 con los trabajadores activos')
    c.tabla('modalidad', ['modalidad_id', 'clave', 'regimen', 'descripcion', 'permite_beneficiarios'], modalidades)

    # ---------------------------------------------------------------- farmacia y laboratorio
    c.tabla('medicamento', ['medicamento_id', 'nombre', 'presentacion', 'via_administracion'],
            [(entero(r['medicamento_id']), texto(r['nombre']), texto(r['presentacion']), texto(r['via_administracion']))
             for r in h('09_medicamento.xlsx')])
    c.tabla('estudio', ['estudio_id', 'area_medica_id', 'nombre', 'preparacion'],
            [(entero(r['estudio_id']), entero(r['area_medica_id']), texto(r['nombre']), texto(r['indicaciones']))
             for r in h('17_estudio.xlsx')])
    parametros, detalles = parametros_por_rango(
        [dict(parametro_id=entero(r['parametro_id']), nombre=texto(r['nombre']), unidad_medida=texto(r['unidad_medida']),
              valor_ref_min=decimal(r['valor_ref_min']), valor_ref_max=decimal(r['valor_ref_max']),
              valor_ref_texto=texto(r['valor_ref_texto'])) for r in h('05_parametro.xlsx')],
        [dict(detalle_estudio_id=entero(r['detalle_estudio_id']), estudio_id=entero(r['estudio_id']),
              parametro_id=entero(r['parametro_id']), bloque_id=entero(r['bloque_id'])) for r in h('20_detalle_estudio.xlsx')],
        SEXO_ESTUDIO)
    por_nombre = {}
    for p in parametros:
        por_nombre.setdefault(p['nombre'], []).append(p)
    for nombre, ps in por_nombre.items():
        if len(ps) > 1:
            a.anotar('parametro.sexo_edad', ps[0]['parametro_id'], f'{nombre}: un rango ({ps[0]["valor_ref_texto"][:40]}…)',
                     ' · '.join(f"{p['parametro_id']} {p['sexo']} {p['edad_min']}-{'' if p['edad_max'] is None else p['edad_max']}"
                                f" años: {p['valor_ref_min']}-{p['valor_ref_max']}" for p in ps),
                     'un renglón por rango de sexo o edad, como dice su texto de referencia')
    columnas = ['parametro_id', 'nombre', 'unidad_medida', 'sexo', 'edad_min', 'edad_max', 'valor_ref_min', 'valor_ref_max',
                'valor_ref_texto']
    c.tabla('parametro', columnas, [[p[k] for k in columnas] for p in parametros])
    c.tabla('bloque', ['bloque_id', 'nombre'],
            [(entero(r['bloque_id']), texto(r['nombre'])) for r in h('04_bloque.xlsx')])
    columnas = ['detalle_estudio_id', 'estudio_id', 'parametro_id', 'bloque_id']
    c.tabla('detalle_estudio', columnas, [[d[k] for k in columnas] for d in detalles])

    c.escribir('sql/20_carga_datos_zip.sql', 'Carga de los catálogos oficiales (zip Catalogos_BD_IMSS_v15)', [
        (t, columnas[0]) for t, columnas, _ in c.tablas])
    a.escribir()


if __name__ == '__main__':
    main()

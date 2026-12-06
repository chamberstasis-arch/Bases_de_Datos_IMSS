#!/usr/bin/env python3
"""Análisis de campo de los catálogos oficiales (Catalogos_BD_IMSS_v15-*.zip) contra el modelo v15.

Lee el zip tal como viene y la base ya cargada, y escribe docs/analisis-catalogos.md con:
  1. formatos que Excel alteró en el zip (y que preparar_datos_zip.py restaura);
  2. columnas del zip que v15 no tiene en esa tabla, y a dónde van;
  3. perfil de cada columna cargada: tipo v15, obligatoria, nulos, distintos y largo máximo contra su límite;
  4. coherencia entre catálogos (geografía, áreas por tipo de unidad, estudios, registros patronales…);
  5. catálogos de apoyo (03_catalogos_apoyo_poblado) y cómo los usa el generador.
Uso:  PGDATABASE=imss python3 datos/analizar_catalogos.py      (construir.py lo corre solo)
"""
import os
import re
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import RAIZ, hoja, ruta_zip, texto  # noqa: E402

SALIDA = os.path.join(RAIZ, 'docs', 'analisis-catalogos.md')
CARPETA = '01_carga_directa_postgresql'
ESQUEMA = {'organo_desconcentrado': 'organizacion', 'tipo_unidad_medica': 'organizacion', 'area_medica': 'organizacion',
           'bloque': 'laboratorio', 'parametro': 'laboratorio', 'patron': 'afiliacion', 'modalidad': 'afiliacion',
           'parentesco': 'derechohabiencia', 'medicamento': 'farmacia', 'especialidad': 'personal', 'tipo_nota': 'expediente',
           'ramo_seguro': 'incapacidad', 'tipo_incapacidad': 'incapacidad', 'umae': 'organizacion', 'ooad': 'organizacion',
           'unidad_medica': 'organizacion', 'estudio': 'laboratorio', 'subdelegacion': 'organizacion',
           'area_unidad': 'organizacion', 'detalle_estudio': 'laboratorio', 'registro_patronal': 'afiliacion'}
IMSS = "(SELECT patron_id FROM afiliacion.patron WHERE rfc = 'IMS421231I45')"   # patrón agregado (preparar_datos_zip.py)


def consulta(sql):
    r = subprocess.run(['psql', '-XAtq', '-F', '\t', '-v', 'ON_ERROR_STOP=1', '-c', sql], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return [linea.split('\t') for linea in r.stdout.splitlines()]


def uno(sql):
    return consulta(sql)[0][0]


def tabla_md(encabezado, filas):
    return '\n'.join(['| ' + ' | '.join(encabezado) + ' |', '|' + '---|' * len(encabezado)] +
                     ['| ' + ' | '.join(str(x) for x in f) + ' |' for f in filas])


def main():
    zip_ = os.path.basename(ruta_zip())
    archivos = {}
    for nombre in sorted(n for n in ESQUEMA):
        n = next(f'{k:02d}_{nombre}.xlsx' for k in range(1, 30) if _existe(f'{k:02d}_{nombre}.xlsx'))
        archivos[nombre] = (n, hoja(n, carpeta=CARPETA))

    # 1. formatos alterados por Excel
    formatos = []
    for t, (n, filas) in archivos.items():
        for col in filas[0]:
            valores = [texto(r[col]) for r in filas if texto(r[col])]
            cp_ = sum(1 for v in valores if col == 'codigo_postal' and re.fullmatch(r'\d{1,4}', v))
            cien = sum(1 for v in valores if re.fullmatch(r'\d+(\.\d+)?[eE]\+?\d+', v))
            if cp_:
                formatos.append((t, col, cp_, len(filas), 'código postal sin el cero inicial (Excel lo guardó como número)'))
            if cien:
                formatos.append((t, col, cien, len(filas), 'número en notación científica (p. ej. 4.499139022E9)'))

    # 2. columnas del zip que v15 no tiene en esa tabla
    columnas_v15 = {}
    for t, esq in ESQUEMA.items():
        columnas_v15[t] = [c for c, in consulta(f"SELECT column_name FROM information_schema.columns WHERE table_schema = '{esq}' "
                                                f"AND table_name = '{t}' ORDER BY ordinal_position")]
    extra = [(t, c, '(no se carga)') for t, (_, filas) in archivos.items()
             for c in filas[0] if c not in columnas_v15[t]]
    faltan = [(t, c) for t, (_, filas) in archivos.items() for c in columnas_v15[t] if c not in filas[0]]

    # 3. perfil por columna, sobre lo cargado
    perfil = []
    for t, esq in ESQUEMA.items():
        cols = consulta(f"SELECT column_name, CASE WHEN character_maximum_length IS NOT NULL THEN data_type || '(' || character_maximum_length || ')' "
                        f"WHEN numeric_precision IS NOT NULL AND data_type = 'numeric' THEN 'numeric(' || numeric_precision || ',' || numeric_scale || ')' "
                        f"ELSE data_type END, is_nullable, coalesce(character_maximum_length::text, '') FROM information_schema.columns "
                        f"WHERE table_schema = '{esq}' AND table_name = '{t}' ORDER BY ordinal_position")
        partes = ', '.join(f'count({c}), count(DISTINCT {c}), max(length({c}::text))' for c, *_ in cols)
        datos = consulta(f'SELECT count(*), {partes} FROM {esq}.{t}')[0]
        total = int(datos[0])
        for k, (c, tipo, nulo, limite) in enumerate(cols):
            llenos, distintos, largo = datos[1 + 3 * k: 4 + 3 * k]
            tipo = tipo.replace('character varying', 'varchar').replace('timestamp without time zone', 'timestamp') \
                       .replace('time without time zone', 'time')
            perfil.append((f'{esq}.{t}', c, tipo, 'sí' if nulo == 'NO' else '', total - int(llenos), distintos,
                           f'{largo or 0} / {limite}' if limite else (largo or '')))
    filas_zip = {t: len(f) for t, (_, f) in archivos.items()}
    filas_bd = {t: int(uno(f'SELECT count(*) FROM {ESQUEMA[t]}.{t}')) for t in ESQUEMA}

    # 4. coherencia entre catálogos
    q = {
        'Unidades en un estado distinto al de su OOAD': "SELECT count(*) FROM organizacion.unidad_medica u JOIN organizacion.ooad o USING (organo_id) WHERE u.estado <> o.estado_ubicacion",
        'Unidades de una UMAE en otro estado que la UMAE': "SELECT count(*) FROM organizacion.unidad_medica u JOIN organizacion.umae o USING (organo_id) WHERE u.estado <> o.estado",
        'Patrones en un estado distinto al de la OOAD de su registro patronal': "SELECT count(*) FROM afiliacion.registro_patronal r JOIN afiliacion.patron p USING (patron_id) JOIN organizacion.subdelegacion s USING (subdelegacion_id) JOIN organizacion.ooad o ON o.organo_id = s.ooad_id WHERE p.estado <> o.estado_ubicacion AND p.patron_id <> " + IMSS,
        'Registros patronales sin patrón en el zip (pensiones, incorporación voluntaria), a nombre del IMSS': "SELECT count(*) FROM afiliacion.registro_patronal WHERE patron_id = " + IMSS,
        '`numero_unidad` repetidos': "SELECT count(*) - count(DISTINCT numero_unidad) FROM organizacion.unidad_medica",
        'Unidades sin ninguna área': "SELECT count(*) FROM organizacion.unidad_medica u WHERE NOT EXISTS (SELECT 1 FROM organizacion.area_unidad a WHERE a.unidad_medica_id = u.unidad_medica_id)",
        'Unidades de primer nivel sin Medicina Familiar': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(*) n FROM organizacion.unidad_medica u JOIN organizacion.tipo_unidad_medica t USING (tipo_unidad_medica_id) WHERE t.nivel_atencion = 1 AND NOT EXISTS (SELECT 1 FROM organizacion.area_unidad a WHERE a.unidad_medica_id = u.unidad_medica_id AND a.area_medica_id = 1) GROUP BY 1 ORDER BY 2 DESC) x",
        'Unidades de primer nivel con áreas que admiten camas': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(DISTINCT u.unidad_medica_id) n FROM organizacion.unidad_medica u JOIN organizacion.tipo_unidad_medica t USING (tipo_unidad_medica_id) JOIN organizacion.area_unidad a USING (unidad_medica_id) JOIN organizacion.area_medica m USING (area_medica_id) WHERE t.nivel_atencion = 1 AND m.admite_camas GROUP BY 1 ORDER BY 2 DESC) x",
        'Unidades de segundo o tercer nivel sin urgencias': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(*) n FROM organizacion.unidad_medica u JOIN organizacion.tipo_unidad_medica t USING (tipo_unidad_medica_id) WHERE t.nivel_atencion >= 2 AND NOT EXISTS (SELECT 1 FROM organizacion.area_unidad a JOIN organizacion.area_medica m USING (area_medica_id) WHERE a.unidad_medica_id = u.unidad_medica_id AND m.categoria = 'urgencias') GROUP BY 1 ORDER BY 2 DESC) x",
        'Estatus de las áreas por unidad': "SELECT string_agg(estatus || ': ' || n, ', ') FROM (SELECT estatus, count(*) n FROM organizacion.area_unidad GROUP BY 1) x",
        'Estudios cuyo tipo no es la categoría de su área': "SELECT count(*) FROM laboratorio.estudio e JOIN organizacion.area_medica m USING (area_medica_id) WHERE m.categoria <> e.tipo",
        'Estudios de laboratorio sin parámetros': "SELECT count(*) FROM laboratorio.estudio e WHERE e.tipo = 'laboratorio' AND NOT EXISTS (SELECT 1 FROM laboratorio.detalle_estudio d WHERE d.estudio_id = e.estudio_id)",
        'Estudios de gabinete con parámetros': "SELECT count(*) FROM laboratorio.estudio e WHERE e.tipo = 'gabinete' AND EXISTS (SELECT 1 FROM laboratorio.detalle_estudio d WHERE d.estudio_id = e.estudio_id)",
        'Parámetros que ningún estudio usa': "SELECT count(*) FROM laboratorio.parametro p WHERE NOT EXISTS (SELECT 1 FROM laboratorio.detalle_estudio d WHERE d.parametro_id = p.parametro_id)",
        'Registros patronales por situación': "SELECT string_agg(estado || ': ' || n, ', ') FROM (SELECT estado, count(*) n FROM afiliacion.registro_patronal GROUP BY 1 ORDER BY 2 DESC) x",
        'Prima por clase de riesgo (mín–máx)': "SELECT string_agg('clase ' || clase || ': ' || min || '–' || max, ', ' ORDER BY clase) FROM (SELECT clase, min(prima), max(prima) FROM afiliacion.registro_patronal GROUP BY 1) x",
        'Modalidades que no permiten beneficiarios': "SELECT string_agg(clave, ', ' ORDER BY clave) FROM afiliacion.modalidad WHERE NOT permite_beneficiarios",
        'Tipos de nota por contexto': "SELECT string_agg(contexto || ': ' || n, ', ') FROM (SELECT contexto, count(*) n FROM expediente.tipo_nota GROUP BY 1) x",
        'Medicamentos por vía de administración': "SELECT string_agg(via_administracion || ': ' || n, ', ') FROM (SELECT via_administracion, count(*) n FROM farmacia.medicamento GROUP BY 1 ORDER BY 2 DESC) x",
        'Número del registro patronal reservado': "SELECT CASE WHEN numero_registro = lpad(registro_patronal_id::text, 11, '0') THEN 'sustituido por uno ficticio' ELSE 'SIN SUSTITUIR' END FROM afiliacion.registro_patronal WHERE registro_patronal_id = 1",
    }
    coherencia = [(k, uno(v)) for k, v in q.items()]

    # 5. catálogos de apoyo
    apoyo = []
    dirs = hoja('direcciones.xlsx', carpeta='03_catalogos_apoyo_poblado')
    sin_cero = sum(1 for r in dirs if re.fullmatch(r'\d{1,4}', texto(r['codigo_postal']) or ''))
    relleno = sum(1 for r in dirs if (texto(r['codigo_postal']) or '') in ('99999', '00000'))
    estados_dir = Counter(texto(r['estado']) for r in dirs)
    largos = {'calle': 120, 'numero_exterior': 10, 'numero_interior': 10, 'colonia': 80, 'ciudad': 80, 'municipio': 80, 'estado': 40}
    no_caben = sum(1 for r in dirs if any(len(texto(r[k]) or '') > n for k, n in largos.items()))
    apoyo.append(('direcciones', len(dirs), f'{len(estados_dir)} estados (de {min(estados_dir.values())} a {max(estados_dir.values())} por estado); '
                  f'{no_caben} no caben en v15; {sin_cero} códigos postales sin el cero inicial; {relleno} con el código de relleno 99999',
                  'calle, colonia, CP y municipio del domicilio (del municipio de su UMF cuando hay); el número se sortea; '
                  'se descartan los de CP 99999'))
    diag = hoja('diagnostico.xlsx', carpeta='03_catalogos_apoyo_poblado')
    apoyo.append(('diagnostico', len(diag), f'{len({texto(r["categoria"]) for r in diag})} categorías CIE-10',
                  'diagnóstico de cada cita, acorde a sexo y edad (reglas en datos/plantilla.py); de él salen la especialidad, '
                  'la receta y los estudios'))
    sint = hoja('sintoma.xlsx', carpeta='03_catalogos_apoyo_poblado')
    apoyo.append(('sintoma', len(sint), ', '.join(f'{k}: {v}' for k, v in Counter(texto(r['gravedad_tipica']) for r in sint).most_common()),
                  'motivo y síntomas del mismo sistema que el diagnóstico: leves y moderados en consulta, moderados y graves en urgencias'))
    tri = hoja('triage_niveles.xlsx', carpeta='03_catalogos_apoyo_poblado')
    apoyo.append(('triage_niveles', len(tri), ', '.join(texto(r['color']) for r in tri), 'rangos de signos vitales y Glasgow de cada color del triage'))
    gla = hoja('escala_glasgow.xlsx', carpeta='03_catalogos_apoyo_poblado')
    apoyo.append(('escala_glasgow', len(gla), 'ocular 1–4, verbal 1–5, motora 1–6', 'valida los rangos de los CHECK del triage'))
    pla = hoja('estudios_gabinete_plantillas.xlsx', carpeta='03_catalogos_apoyo_poblado')
    gab = {int(x) for x, in consulta("SELECT estudio_id FROM laboratorio.estudio WHERE tipo = 'gabinete'")}
    cubiertos = {int(float(r['estudio_id'])) for r in pla} & gab
    apoyo.append(('estudios_gabinete_plantillas', len(pla), f'cubren {len(cubiertos)} de {len(gab)} estudios de gabinete',
                  'método, interpretación (normal o con hallazgo) y tipo de archivo de cada estudio de gabinete'))

    md = [f'# Análisis de campo de los catálogos v15',
          '',
          f'> Archivo generado por `datos/analizar_catalogos.py` a partir de `{zip_}` y de la base cargada. No editar a mano.',
          '',
          'Cada tabla de `01_carga_directa_postgresql` se cargó en la base v15, con todas sus restricciones y',
          'disparadores, después de restaurar los formatos de la sección 1.',
          '',
          '## 0. Resumen',
          '',
          tabla_md(['Medida', 'Resultado'], [
              ['Tablas del zip cargadas completas', f"{sum(1 for t in ESQUEMA if filas_zip[t] == filas_bd[t])} de {len(ESQUEMA)}"],
              ['Filas del zip cargadas', f"{sum(filas_bd.values()):,} de {sum(filas_zip.values()):,}"],
              ['Columnas con formato alterado por Excel', f'{len(formatos)} (en {len({f[0] for f in formatos})} tablas)'],
              ['Columnas del zip que v15 modela aparte', str(len(extra))],
              ['Columnas de v15 que el zip no trae', str(len(faltan)) + (': ' + ', '.join(f'{t}.{c}' for t, c in faltan) if faltan else '')],
          ]),
          '',
          '## 1. Formatos que Excel alteró',
          '',
          'El README del zip dice CSV con UTF-8, pero las hojas son `.xlsx`: Excel convirtió algunos textos en números.',
          '`preparar_datos_zip.py` los restaura (no cuentan como cambio de dato).',
          '',
          tabla_md(['Tabla', 'Columna', 'Celdas', 'De', 'Qué pasó'], formatos) if formatos else 'Ninguno.',
          '',
          '## 2. Columnas del zip que v15 modela aparte',
          '',
          tabla_md(['Tabla', 'Columna del zip', 'Se carga en'], extra) if extra else 'Ninguna.',
          '',
          '## 3. Perfil por columna (lo cargado)',
          '',
          '«Largo» es el máximo encontrado contra el límite de v15. Todas las filas cumplen los `CHECK`, `UNIQUE`,',
          'llaves foráneas y disparadores de v15.',
          '',
          tabla_md(['Tabla', 'Columna', 'Tipo v15', 'Obligatoria', 'Nulos', 'Distintos', 'Largo'], perfil),
          '',
          '## 4. Coherencia entre catálogos',
          '',
          tabla_md(['Revisión', 'Resultado'], coherencia),
          '',
          '## 5. Catálogos de apoyo (`03_catalogos_apoyo_poblado`)',
          '',
          'No se cargan como tablas; el generador de datos ficticios los usa.',
          '',
          tabla_md(['Catálogo', 'Filas', 'Contenido', 'Uso en el generador'], apoyo),
          '']
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    print(f'  {os.path.basename(SALIDA)}: {len(formatos)} columnas con formato de Excel, {len(extra)} columnas aparte, '
          f'{sum(filas_bd.values()):,} filas de catálogo')


def _existe(nombre):
    import zipfile
    with zipfile.ZipFile(ruta_zip()) as z:
        return any(n.endswith('/' + nombre) for n in z.namelist())


if __name__ == '__main__':
    main()

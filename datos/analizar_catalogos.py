#!/usr/bin/env python3
"""Análisis de campo de los catálogos oficiales (Catalogos_BD_IMSS_v18-*.zip) contra el modelo.

Lee el zip tal como viene y la base ya cargada, y escribe docs/analisis-catalogos.md con:
  1. archivos del zip: filas, codificación y formatos que preparar_datos_zip.py restaura;
  2. columnas del zip que el modelo no tiene en esa tabla (y al revés);
  3. perfil de cada columna cargada: tipo, obligatoria, nulos, distintos y largo máximo contra su límite;
  4. coherencia entre catálogos (geografía, áreas por tipo de unidad, estudios, registros patronales…);
  5. catálogos de apoyo (02_catalogos_apoyo_poblado) y cómo los usa el generador.
Uso:  PGDATABASE=imss python3 datos/analizar_catalogos.py      (construir.py lo corre solo)
"""
import csv
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comun import APOYO, DIRECTA, RAIZ, archivo_de, catalogo, encabezado, ruta_zip, texto  # noqa: E402

SALIDA = os.path.join(RAIZ, 'docs', 'analisis-catalogos.md')
TABLAS = ['organo_desconcentrado', 'tipo_unidad_medica', 'area_medica', 'parametro', 'patron', 'modalidad',
          'medicamento', 'especialidad', 'unidad_medica', 'estudio', 'subdelegacion', 'area_unidad', 'detalle_estudio',
          'registro_patronal']
IMSS = "(SELECT patron_id FROM patron WHERE rfc = 'IMS421231I45')"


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
    archivos = {t: (archivo_de(t, DIRECTA).rsplit('/', 1)[-1], catalogo(t)) for t in sorted(TABLAS)}
    with zipfile.ZipFile(ruta_zip()) as z:
        con_bom = sum(1 for t in TABLAS if z.read(archivo_de(t, DIRECTA))[:3] == b'\xef\xbb\xbf')

    # 1. formatos que se restauran (el README del zip advierte que Excel quita ceros iniciales)
    formatos = []
    for t, (n, filas) in archivos.items():
        for col in filas[0]:
            valores = [texto(r[col]) for r in filas if texto(r[col])]
            corto = {'codigo_postal': 5, 'fraccion': 3}.get(col)
            sin_cero = sum(1 for v in valores if corto and v.isdigit() and len(v) < corto)
            if sin_cero:
                formatos.append((t, col, sin_cero, len(filas), f'perdió el cero inicial (menos de {corto} dígitos); se completa'))

    # 2. columnas del zip que el modelo no tiene en esa tabla, y al revés
    columnas = {t: [c for c, in consulta("SELECT column_name FROM information_schema.columns WHERE table_schema = 'public' "
                                         f"AND table_name = '{t}' ORDER BY ordinal_position")] for t in TABLAS}
    extra = [(t, c) for t in TABLAS for c in encabezado(t) if c not in columnas[t]]
    faltan = [(t, c) for t in TABLAS for c in columnas[t] if c not in encabezado(t)]

    # 3. perfil por columna, sobre lo cargado
    perfil = []
    for t in TABLAS:
        cols = consulta(f"SELECT column_name, CASE WHEN character_maximum_length IS NOT NULL THEN data_type || '(' || character_maximum_length || ')' "
                        f"WHEN numeric_precision IS NOT NULL AND data_type = 'numeric' THEN 'numeric(' || numeric_precision || ',' || numeric_scale || ')' "
                        f"ELSE data_type END, is_nullable, coalesce(character_maximum_length::text, '') FROM information_schema.columns "
                        f"WHERE table_schema = 'public' AND table_name = '{t}' ORDER BY ordinal_position")
        partes = ', '.join(f'count({c}), count(DISTINCT {c}), max(length({c}::text))' for c, *_ in cols)
        datos = consulta(f'SELECT count(*), {partes} FROM {t}')[0]
        total = int(datos[0])
        for k, (c, tipo, nulo, limite) in enumerate(cols):
            llenos, distintos, largo = datos[1 + 3 * k: 4 + 3 * k]
            tipo = tipo.replace('character varying', 'varchar').replace('timestamp without time zone', 'timestamp') \
                       .replace('time without time zone', 'time')
            perfil.append((t, c, tipo, 'sí' if nulo == 'NO' else '', total - int(llenos), distintos,
                           f'{largo or 0} / {limite}' if limite else (largo or '')))
    filas_zip = {t: len(f) for t, (_, f) in archivos.items()}
    filas_bd = {t: int(uno(f'SELECT count(*) FROM {t}')) for t in TABLAS}

    # 4. coherencia entre catálogos
    q = {
        'Patrones en un estado distinto al de la OOAD de su registro patronal': "SELECT count(*) FROM registro_patronal r JOIN patron p USING (patron_id) JOIN subdelegacion s USING (subdelegacion_id) JOIN organo_desconcentrado o ON o.organo_id = s.ooad_id WHERE p.estado <> o.estado AND p.patron_id <> " + IMSS,
        'Unidades de una OOAD de otro estado (casos reales: Isla de Cedros, San Luis Río Colorado)': "SELECT coalesce(string_agg(u.nombre || ' (' || u.estado || ', ' || o.nombre || ')', '; '), '0') FROM unidad_medica u JOIN organo_desconcentrado o USING (organo_id) WHERE o.tipo = 'OOAD' AND u.estado <> o.estado",
        'Registros patronales del IMSS (pensionados, Seguro de Salud para la Familia, continuación voluntaria)': "SELECT count(*) FROM registro_patronal WHERE patron_id = " + IMSS,
        'Registros patronales por modalidad (posiciones 9 y 10 del número)': "SELECT string_agg(m || ': ' || n, ', ' ORDER BY m) FROM (SELECT fn_modalidad_registro(numero_registro) m, count(*) n FROM registro_patronal GROUP BY 1) x",
        'Patrones por grupo (regla_registros: razón social o RFC)': "SELECT string_agg(g || ': ' || n, ', ' ORDER BY g) FROM (SELECT coalesce(fn_grupo_patron(rfc, razon_social), 'empresa') g, count(*) n FROM patron GROUP BY 1) x",
        'Registros patronales de una modalidad que no corresponde a su patrón': "SELECT count(*) FROM registro_patronal r JOIN patron p USING (patron_id) WHERE NOT fn_registro_del_grupo(fn_grupo_patron(p.rfc, p.razon_social), fn_modalidad_registro(r.numero_registro))",
        'Modalidades sin ningún registro patronal que las admita (no se pueden usar)': "SELECT coalesce(string_agg(clave, ', ' ORDER BY clave), 'ninguna') FROM modalidad m WHERE NOT EXISTS (SELECT 1 FROM regla_modalidad_registro x JOIN registro_patronal r ON fn_modalidad_registro(r.numero_registro) = x.registro WHERE x.modalidad = m.clave)",
        'Fracciones con más de una clase de riesgo': "SELECT count(*) FROM (SELECT fraccion FROM registro_patronal GROUP BY 1 HAVING count(DISTINCT clase) > 1) x",
        'Prefijos de registro (municipio) en más de una subdelegación': "SELECT count(*) FROM (SELECT left(numero_registro, 3) FROM registro_patronal GROUP BY 1 HAVING count(DISTINCT subdelegacion_id) > 1) x",
        'Códigos postales de otro estado (patrón y unidad médica)': "SELECT count(*) FROM (SELECT codigo_postal, estado FROM patron UNION ALL SELECT codigo_postal, estado FROM unidad_medica) d WHERE NOT fn_cp_del_estado(d.codigo_postal, d.estado)",
        '`numero_unidad` repetidos': "SELECT count(*) - count(DISTINCT numero_unidad) FROM unidad_medica",
        'Unidades sin ninguna área': "SELECT count(*) FROM unidad_medica u WHERE NOT EXISTS (SELECT 1 FROM area_unidad a WHERE a.unidad_medica_id = u.unidad_medica_id)",
        'Unidades de primer nivel sin Medicina Familiar': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(*) n FROM unidad_medica u JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave WHERE t.nivel_atencion = 1 AND NOT EXISTS (SELECT 1 FROM area_unidad a WHERE a.unidad_medica_id = u.unidad_medica_id AND a.area_medica_id = 1) GROUP BY 1 ORDER BY 2 DESC) x",
        'Unidades de primer nivel con áreas que admiten camas': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(DISTINCT u.unidad_medica_id) n FROM unidad_medica u JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave JOIN area_unidad a USING (unidad_medica_id) JOIN area_medica m USING (area_medica_id) WHERE t.nivel_atencion = 1 AND m.admite_camas GROUP BY 1 ORDER BY 2 DESC) x",
        'Unidades de segundo o tercer nivel sin urgencias': "SELECT coalesce(string_agg(clave || ': ' || n, ', '), '0') FROM (SELECT t.clave, count(*) n FROM unidad_medica u JOIN tipo_unidad_medica t ON t.clave = u.tipo_unidad_medica_clave WHERE t.nivel_atencion >= 2 AND NOT EXISTS (SELECT 1 FROM area_unidad a JOIN area_medica m USING (area_medica_id) WHERE a.unidad_medica_id = u.unidad_medica_id AND m.categoria = 'urgencias') GROUP BY 1 ORDER BY 2 DESC) x",
        'Estatus de las áreas por unidad': "SELECT string_agg(estatus || ': ' || n, ', ') FROM (SELECT estatus, count(*) n FROM area_unidad GROUP BY 1) x",
        'Estudios de laboratorio sin parámetros': "SELECT count(*) FROM v_estudio e WHERE e.tipo = 'laboratorio' AND NOT EXISTS (SELECT 1 FROM detalle_estudio d WHERE d.estudio_id = e.estudio_id)",
        'Estudios de gabinete con parámetros': "SELECT count(*) FROM v_estudio e WHERE e.tipo = 'gabinete' AND EXISTS (SELECT 1 FROM detalle_estudio d WHERE d.estudio_id = e.estudio_id)",
        'Parámetros que ningún estudio usa': "SELECT count(*) FROM parametro p WHERE NOT EXISTS (SELECT 1 FROM detalle_estudio d WHERE d.parametro_id = p.parametro_id)",
        'Registros patronales por situación': "SELECT string_agg(estatus || ': ' || n, ', ') FROM (SELECT estatus, count(*) n FROM registro_patronal GROUP BY 1 ORDER BY 2 DESC) x",
        'Prima por clase de riesgo (mín–máx)': "SELECT string_agg('clase ' || clase || ': ' || min || '–' || max, ', ' ORDER BY clase) FROM (SELECT clase, min(prima), max(prima) FROM registro_patronal GROUP BY 1) x",
        'Modalidades que no permiten beneficiarios': "SELECT string_agg(clave, ', ' ORDER BY clave) FROM modalidad WHERE NOT permite_beneficiarios",
        'Medicamentos por vía de administración': "SELECT string_agg(via_administracion || ': ' || n, ', ') FROM (SELECT via_administracion, count(*) n FROM medicamento GROUP BY 1 ORDER BY 2 DESC) x",
    }
    coherencia = [(k, uno(v)) for k, v in q.items()]

    # 5. catálogos de apoyo
    apoyo = []
    dirs = catalogo('direcciones', APOYO)
    estados_dir = Counter(texto(r['estado']) for r in dirs)
    largos = {'calle': 120, 'numero_exterior': 10, 'numero_interior': 10, 'colonia': 80, 'ciudad': 80, 'municipio': 80, 'estado': 40}
    no_caben = sum(1 for r in dirs if any(len(texto(r[k]) or '') > n for k, n in largos.items()))
    sin_cero = sum(1 for r in dirs if len(texto(r['codigo_postal']) or '') < 5)
    apoyo.append(('direcciones', len(dirs), f'{len(estados_dir)} estados (de {min(estados_dir.values())} a {max(estados_dir.values())} por estado); '
                  f'{no_caben} no caben en el modelo; {sin_cero} códigos postales de menos de 5 dígitos',
                  'calle, colonia, CP y municipio del domicilio (del municipio de su UMF cuando hay); el número se sortea; '
                  'se descartan los que no caben o cuyo CP no es del estado'))
    diag = catalogo('diagnostico', APOYO)
    apoyo.append(('diagnostico', len(diag), f'{len({texto(r["categoria"]) for r in diag})} categorías CIE-10',
                  'diagnóstico de cada cita, acorde a sexo y edad (reglas en datos/plantilla.py); de él salen la especialidad, '
                  'la receta y los estudios'))
    sint = catalogo('sintoma', APOYO)
    apoyo.append(('sintoma', len(sint), ', '.join(f'{k}: {v}' for k, v in Counter(texto(r['gravedad_tipica']) for r in sint).most_common()),
                  'motivo y síntomas del mismo sistema que el diagnóstico: leves y moderados en consulta, moderados y graves en urgencias'))
    tri = catalogo('triage_niveles', APOYO)
    apoyo.append(('triage_niveles', len(tri), ', '.join(f"{texto(r['color'])} (Glasgow {r['glasgow_min']}–{r['glasgow_max']})" for r in tri),
                  'rangos de signos vitales y Glasgow de cada color del triage'))
    with open(os.path.join(RAIZ, 'datos', 'plantillas_gabinete.csv'), newline='', encoding='utf-8') as f:
        pla = list(csv.DictReader(f))
    gab = {x for x, in consulta("SELECT nombre FROM v_estudio WHERE tipo = 'gabinete'")}
    apoyo.append(('plantillas_gabinete (datos/, no viene en el zip v18)', len(pla),
                  f'cubren {len({r["estudio"] for r in pla} & gab)} de {len(gab)} estudios de gabinete',
                  'método, interpretación (normal o con hallazgo) y tipo de archivo de cada estudio de gabinete'))

    md = ['# Análisis de campo de los catálogos',
          '',
          f'> Archivo generado por `datos/analizar_catalogos.py` a partir de `{zip_}` y de la base cargada. No editar a mano.',
          '',
          'Cada tabla de `01_carga_directa_postgresql` se cargó en la base, con todas sus restricciones y',
          'disparadores (incluidas las reglas de registro patronal, patrón y código postal), después de restaurar los',
          'formatos de la sección 1.',
          '',
          '## 0. Resumen',
          '',
          tabla_md(['Medida', 'Resultado'], [
              ['Tablas del zip cargadas completas', f"{sum(1 for t in TABLAS if filas_zip[t] == filas_bd[t])} de {len(TABLAS)}"],
              ['Filas del zip cargadas', f"{sum(filas_bd.values()):,} de {sum(filas_zip.values()):,}"],
              ['Archivos CSV con BOM (UTF-8)', f'{con_bom} de {len(TABLAS)}'],
              ['Columnas con ceros iniciales perdidos', f'{len(formatos)} (en {len({f[0] for f in formatos})} tablas)'],
              ['Columnas del zip que no se cargan en su tabla', str(len(extra))],
              ['Columnas del modelo que el CSV no trae', str(len(faltan)) + (': ' + ', '.join(f'{t}.{c}' for t, c in faltan) if faltan else '')],
          ]),
          '',
          '## 1. Formatos que se restauran',
          '',
          'Los CSV vienen en UTF-8 con BOM, separados por comas y con vacío = NULL. `preparar_datos_zip.py` los copia',
          'sin BOM y solo completa los ceros iniciales que se perdieron (no cuentan como cambio de dato).',
          '',
          tabla_md(['Tabla', 'Columna', 'Celdas', 'De', 'Qué pasó'], formatos) if formatos else 'Ninguno.',
          '',
          '## 2. Columnas del zip que no se cargan en su tabla',
          '',
          tabla_md(['Tabla', 'Columna del zip'], extra) if extra else 'Ninguna.',
          '',
          '## 3. Perfil por columna (lo cargado)',
          '',
          '«Largo» es el máximo encontrado contra el límite del modelo. Todas las filas cumplen los `CHECK`, `UNIQUE`,',
          'llaves foráneas y disparadores.',
          '',
          tabla_md(['Tabla', 'Columna', 'Tipo', 'Obligatoria', 'Nulos', 'Distintos', 'Largo'], perfil),
          '',
          '## 4. Coherencia entre catálogos',
          '',
          tabla_md(['Revisión', 'Resultado'], coherencia),
          '',
          '## 5. Catálogos de apoyo (`02_catalogos_apoyo_poblado`)',
          '',
          'No se cargan como tablas; el generador de datos ficticios los usa.',
          '',
          tabla_md(['Catálogo', 'Filas', 'Contenido', 'Uso en el generador'], apoyo),
          '']
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, 'w', encoding='utf-8') as f:
        f.write('\n'.join(md))
    print(f'  {os.path.basename(SALIDA)}: {len(formatos)} columnas con ceros restaurados, {len(extra)} columnas sin cargar, '
          f'{sum(filas_bd.values()):,} filas de catálogo')


if __name__ == '__main__':
    main()

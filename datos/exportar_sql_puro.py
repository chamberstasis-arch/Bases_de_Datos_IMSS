#!/usr/bin/env python3
"""Genera en sql/sql_puro/ scripts de SQL puro (sin órdenes de psql), para el editor SQL de cualquier cliente.

Sirven para cargar la base sin construir.py ni psql: desde DBeaver, pgAdmin, DataGrip, VS Code o cualquier cliente
que ejecute un script SQL. Lo normal es construir la base con construir.py y solo conectarse con el cliente.
Se construyen a partir de sql/00-14, 20, 21, 22, 30, 31, 32 y de los CSV; no requiere el zip ni PostgreSQL.
Datos ficticios, las dos cargas:
  · Básica (datos/csv_basica, 5,000 derechohabientes): como INSERT en archivos de unos 10 MB
    (3_carga_basica_01.sql, _02…), cada uno con su propia transacción. Supertipo y subtipos van siempre en el
    mismo archivo: las reglas de participación total se revisan al confirmar cada uno. El último archivo exige
    todas las reglas (public.fn_exigir_reglas).
  · Masiva (datos/csv_masiva, un millón, varios GB; solo si ya se generó): como INSERT sería inmanejable. Se escribe
    3_carga_masiva_psql.sql, sql/22 con rutas absolutas, que necesita el cliente psql; o se construye con
    construir.py --carga masiva.
Uso:  python3 datos/exportar_sql_puro.py
"""
import csv
import glob
import os
import re
import shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQL = os.path.join(RAIZ, 'sql')
SALIDA = os.path.join(SQL, 'sql_puro')
FILAS_POR_INSERT = 500
LIMITE = 10_000_000                     # bytes por archivo de datos, aproximado

# Bloques de sql/21 (carga básica) en orden de carga: (tablas, columna para partir el bloque si es grande, o None).
# Todas las tablas de un bloque que se parte tienen esa columna; así cada parte lleva sus subtipos.
BLOQUES = [
    (['organizacion.consultorio', 'personal.empleado'], None),
    (['derechohabiencia.derechohabiente', 'derechohabiencia.asegurado', 'derechohabiencia.beneficiario'], 'derechohabiente_id'),
    (['derechohabiencia.adscripcion', 'afiliacion.afiliacion', 'derechohabiencia.registro_beneficiario'], None),
    (['consulta.cita'], 'cita_id'),
    (['consulta.urgencia', 'consulta.triage'], 'cita_id'),
    (['farmacia.farmacia', 'farmacia.almacena'], 'farmacia_id'),
    (['farmacia.receta', 'farmacia.detalle_receta'], 'receta_id'),
    (['laboratorio.solicitud_estudio', 'laboratorio.detalle_solicitud', 'laboratorio.detalle_laboratorio',
      'laboratorio.detalle_gabinete', 'laboratorio.resultado'], None),
    (['hospitalizacion.cama', 'hospitalizacion.ingreso', 'hospitalizacion.asigna', 'hospitalizacion.medico_trata',
      'hospitalizacion.egreso'], None),
    (['expediente.expediente', 'expediente.alergia_expediente', 'expediente.padecimiento_expediente'], 'expediente_id'),
    (['expediente.nota_medica', 'expediente.nota_consulta', 'expediente.nota_urgencia'], 'nota_medica_id'),
    (['incapacidad.incapacidad', 'incapacidad.cubre_empleo'], 'incapacidad_id'),
]


def leer(nombre):
    with open(os.path.join(SQL, nombre), encoding='utf-8') as f:
        return f.read()


def literal(v):
    return 'NULL' if v == '' else "'" + v.replace("'", "''") + "'"


def inserts(tabla, columnas, filas):
    out = [f'-- {tabla}: {len(filas)} filas']
    for i in range(0, len(filas), FILAS_POR_INSERT):
        valores = ',\n'.join('(' + ', '.join(map(literal, f)) + ')' for f in filas[i:i + FILAS_POR_INSERT])
        out.append(f'INSERT INTO {tabla} ({columnas}) VALUES\n{valores};')
    return '\n'.join(out)


def copias(nombre):
    """Las órdenes \\copy de un script de carga: [(tabla, columnas, encabezado, filas)] y las demás líneas SQL."""
    tablas, resto = [], []
    for linea in leer(nombre).split('\n'):
        m = re.match(r"\\copy (\S+) \((.*)\) FROM '(.*)' WITH", linea)
        if m:
            tabla, columnas, ruta = m.groups()
            with open(os.path.join(RAIZ, ruta), newline='', encoding='utf-8') as f:
                filas = list(csv.reader(f))
            assert ', '.join(filas[0]) == columnas, f'columnas distintas en {ruta}'
            tablas.append((tabla, columnas, filas[0], filas[1:]))
        elif not (linea.startswith('\\') or linea.startswith('-- ARCHIVO') or linea.startswith('--   psql')
                  or linea in ('BEGIN;', 'COMMIT;') or linea.startswith(('SET ', '--')) or 'fn_carga_masiva' in linea):
            resto.append(linea.replace(' \\g /dev/null', ';'))
    return tablas, resto


def carga_completa(nombre):
    """Un solo archivo (catálogos del zip): todo en una transacción."""
    tablas, resto = copias(nombre)
    cuerpo = [inserts(t, c, f) for t, c, _, f in tablas]
    return '\n'.join(['BEGIN;'] + cuerpo + [x for x in resto if x.strip() and not x.startswith('SET client')] + ['COMMIT;'])


def carga_partida(nombre):
    """Datos ficticios en partes de unos LIMITE bytes; devuelve [contenido de cada archivo]."""
    tablas, resto = copias(nombre)
    por_nombre = {t[0]: t for t in tablas}
    en_bloques = [t for b, _ in BLOQUES for t in b]
    assert sorted(en_bloques) == sorted(por_nombre), f'sql/{nombre} y BLOQUES no tienen las mismas tablas'
    assert en_bloques == [t[0] for t in tablas], f'BLOQUES no sigue el orden de carga de sql/{nombre}'
    partes = []
    for nombres, llave in BLOQUES:
        tamano = sum(sum(len(','.join(f)) + 8 for f in por_nombre[n][3]) for n in nombres)
        trozos = max(1, -(-tamano // LIMITE)) if llave else 1
        if trozos == 1:
            partes.append('\n'.join(inserts(n, por_nombre[n][1], por_nombre[n][3]) for n in nombres))
            continue
        principal = por_nombre[nombres[0]]
        valores = sorted(int(f[principal[2].index(llave)]) for f in principal[3])
        cortes = [valores[len(valores) * k // trozos] for k in range(1, trozos)] + [float('inf')]
        desde = float('-inf')
        for hasta in cortes:
            cuerpo = []
            for n in nombres:
                _, columnas, encabezado, filas = por_nombre[n]
                i = encabezado.index(llave)
                cuerpo.append(inserts(n, columnas, [f for f in filas if desde <= int(f[i]) < hasta]))
            partes.append('\n'.join(cuerpo))
            desde = hasta
    # juntar bloques chicos consecutivos hasta llegar al límite
    archivos, actual = [], []
    for p in partes:
        if actual and sum(len(x) for x in actual) + len(p) > LIMITE:
            archivos.append(actual)
            actual = []
        actual.append(p)
    archivos.append(actual)
    final = [x for x in resto if x.strip() and not x.startswith('SET client')]
    textos = ['\n'.join(['BEGIN;'] + a + ['COMMIT;']) for a in archivos]
    textos[-1] += '\n' + '\n'.join(final)                      # setval, ANALYZE y la revisión de reglas al final
    return textos


def main():
    shutil.rmtree(SALIDA, ignore_errors=True)
    os.makedirs(SALIDA)
    estructura = [os.path.basename(p) for p in sorted(glob.glob(os.path.join(SQL, '[01]*.sql')))]
    archivos = {
        '1_estructura.sql': '\n\n'.join(['BEGIN;'] + [f'-- >>> sql/{n}\n{leer(n)}' for n in estructura] + ['COMMIT;']),
        '2_datos_zip.sql': carga_completa('20_carga_datos_zip.sql'),
    }
    basica = carga_partida('21_carga_basica.sql')
    for k, texto in enumerate(basica, 1):
        archivos[f'3_carga_basica_{k:02d}.sql'] = (f'-- Carga básica, parte {k} de {len(basica)}: ejecutar en orden. '
                                                   'Para la masiva, 3_carga_masiva_psql.sql.\n' + texto)
    con_psql = {}
    carpeta_csv = os.path.join(RAIZ, 'datos', 'csv_masiva')
    csv_masiva = [n for n in os.listdir(carpeta_csv) if n.endswith('.csv')] if os.path.isdir(carpeta_csv) else []
    if csv_masiva and os.path.exists(os.path.join(SQL, '22_carga_masiva.sql')):
        tamano = sum(os.path.getsize(os.path.join(carpeta_csv, n)) for n in csv_masiva)
        absoluto = leer('22_carga_masiva.sql').replace("FROM 'datos/", f"FROM '{RAIZ}/datos/")
        con_psql['3_carga_masiva_psql.sql'] = (
            f'-- Carga masiva: {tamano / 1e9:.1f} GB de CSV. Como INSERT serían inmanejables en el editor de un cliente.\n'
            '-- En lugar de 3_carga_basica_*.sql (no las dos: chocarían los IDs). Usa \\copy, así que solo corre con\n'
            '-- el cliente psql (algunos clientes gráficos lo invocan, p. ej. DBeaver: Herramientas → Ejecutar script):\n'
            '--   psql -d imss -f sql/sql_puro/3_carga_masiva_psql.sql\n'
            '-- Las rutas de los CSV son absolutas: este archivo solo sirve en esta computadora.\n' + absoluto)
    archivos.update({
        '4_verificacion.sql': leer('30_verificacion.sql'),
        '5_pruebas_reglas.sql': leer('31_pruebas_reglas.sql'),
        '6_consultas.sql': leer('32_consultas.sql'),
    })
    for nombre, contenido in con_psql.items():
        with open(os.path.join(SALIDA, nombre), 'w', encoding='utf-8') as f:
            f.write('-- ARCHIVO GENERADO por datos/exportar_sql_puro.py. No editar a mano.\n' + contenido)
        print(f'  sql/sql_puro/{nombre:32} {os.path.getsize(os.path.join(SALIDA, nombre)) / 1e6:6.2f} MB (para psql)')
    for nombre, contenido in archivos.items():
        if re.search(r'^\\', contenido, re.M):
            raise SystemExit(f'{nombre} contiene órdenes de psql; el editor de un cliente no las ejecuta')
        cabecera = '-- ARCHIVO GENERADO por datos/exportar_sql_puro.py. No editar a mano.\n'
        with open(os.path.join(SALIDA, nombre), 'w', encoding='utf-8') as f:
            f.write(cabecera + contenido + '\n')
        print(f'  sql/sql_puro/{nombre:32} {os.path.getsize(os.path.join(SALIDA, nombre)) / 1e6:6.2f} MB')


if __name__ == '__main__':
    main()

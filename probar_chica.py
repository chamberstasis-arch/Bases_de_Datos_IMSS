#!/usr/bin/env python3
"""Arnés mínimo de pruebas con la carga chica (plan por etapas, paso A3; lo sustituye etapas.py en la fase C).

    nice python3 probar_chica.py                    500 derechohabientes, un proceso, en la base imss_etapas
    nice python3 probar_chica.py --completo         además sql/31 (pruebas de reglas) y sql/32 (consultas de ejemplo)
    nice python3 probar_chica.py --sin-casos-minimos   sin los casos que se fuerzan (ver abajo)

Hace lo mismo que construir.py, pero en chico y sin tocar los datos versionados:
  1. valida los catálogos depurados y pasa las reglas de datos/reglas a SQL;
  2. genera con el generador de hoy en datos/csv_etapas (no versionada) y su script, datos/csv_etapas/carga.sql;
  3. recrea la base imss_etapas (estructura, comparación con el diagrama, catálogos) y carga los datos con todo activo;
  4. revisa: sql/30 (reglas en bloque), sql/35 y sql/36 (violaciones en 0) y, con --completo, sql/31 y sql/32.

Nunca toca datos/csv_basica, datos/csv_masiva ni sql/21: la básica solo se regenera cuando el plan lo dice.
El servidor es el de las variables de PostgreSQL (PGHOST, PGPORT, PGUSER…); la base, imss_etapas (nunca «imss»).

Casos mínimos: con 500 personas no salen solos un titular de la modalidad 17 con un beneficiario (paso B3) ni un hijo
que cambia de titular el mismo día (paso D2). El generador los fuerza con --casos-minimos (dos familias fijas al
principio del primer estado) y este script comprueba que quedaron en la base; sin ellos, las pruebas de los pasos
que dependen de esos casos pasarían en vacío.

Termina con código distinto de 0 en el primer paso que falle.
"""
import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(RAIZ, 'datos', 'csv_etapas')


def correr(titulo, orden, cwd=RAIZ, mostrar=False, tolerar=False, entorno=None):
    """Corre un paso; si falla, muestra el final de su salida y termina (salvo tolerar, que devuelve el resultado)."""
    print(f'→ {titulo}', flush=True)
    t0 = time.time()
    r = subprocess.run(orden, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       env={**os.environ, 'LC_ALL': 'C.UTF-8', 'PGCLIENTENCODING': 'UTF8', 'PYTHONUTF8': '1', **(entorno or {})})
    if r.returncode and not tolerar:
        print((r.stdout + r.stderr)[-3000:])
        raise SystemExit(f'✗ Falló «{titulo}»')
    if mostrar and not r.returncode:
        print('\n'.join('    ' + x for x in r.stdout.rstrip().split('\n')))
    print(f'  listo ({time.time() - t0:.1f} s)', flush=True)
    return r


def psql(*args):
    return ['psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', *args]


def resultados(salida):
    """Filas (n, tipo, regla, cantidad) que imprimen sql/35 y sql/36: separadas por | con -A."""
    filas = []
    for linea in salida.split('\n'):
        partes = linea.split('|')
        if len(partes) >= 4 and partes[1] in ('violación', 'caso') and partes[3].lstrip('-').isdigit():
            filas.append((partes[1], partes[2], int(partes[3])))
    return filas


def revisar_35_36(base, archivo, variables=()):
    """Corre sql/35 o sql/36 y exige 0 en las violaciones. Los casos que piden volumen no se exigen en la chica: se cuentan."""
    r = correr(f'Revisar {archivo}', psql('-A', '-F', '|', '-d', base, *variables, '-f', f'sql/{archivo}'), tolerar=True)
    filas = resultados(r.stdout)
    malas = [(regla, n) for tipo, regla, n in filas if tipo == 'violación' and n > 0]
    if not filas or (r.returncode and not re.search(r'sql/3[56]: fallan', r.stderr)):
        print((r.stdout + r.stderr)[-3000:])
        raise SystemExit(f'✗ {archivo} no terminó: ver arriba')
    if malas:
        raise SystemExit(f'✗ {archivo}, violaciones: ' + '; '.join(f'{x} ({n})' for x, n in malas))
    viol = [x for x in filas if x[0] == 'violación']
    casos = [x for x in filas if x[0] == 'caso']
    ausentes = [regla for _, regla, n in casos if n == 0]
    print(f'  {len(viol)} reglas, todas en 0; casos presentes {len(casos) - len(ausentes)} de {len(casos)}'
          + (f' (faltan por tamaño: {len(ausentes)})' if ausentes else ''))
    return filas


# Pruebas de sql/31 que con 500 personas no tienen filas que romper (dan «SIN CASO»; con la básica sí). Cualquier otra
# prueba sin caso, o con falla, detiene el arnés: así una regla nueva no pasa en vacío.
SIN_CASO_EN_LA_CHICA = {
    'Dos padres vigentes del mismo titular',
    'Defunción por un diagnóstico que no la explica',
    'Prueba de embarazo que contradice el diagnóstico',
    'Estudio de laboratorio con un método distinto al suyo',
    # con la población nueva (rama paquete-poblacion), 500 personas no traen continuación voluntaria (40) ni grupo sanguíneo
    'Empleo durante una continuación voluntaria (40)',
    'Continuación voluntaria (40) después de una baja con 52 semanas cotizadas',
    'Sin disparador: Continuación voluntaria (40) sin 52 semanas cotizadas en los 5 años previos a la baja, o junto con un empleo o pensión',
    'Grupo sanguíneo o factor Rh distinto al registrado de la persona',
}


def revisar_31(base):
    r = correr('Probar que las reglas rechazan datos inválidos (sql/31)', psql('-A', '-F', '|', '-d', base,
               '-f', 'sql/31_pruebas_reglas.sql'), tolerar=True)
    filas = [x.split('|') for x in r.stdout.split('\n')]
    filas = [x for x in filas if len(x) >= 3 and x[0].isdigit() and x[2] in ('OK', 'FALLA', 'SIN CASO')]
    if not filas:
        print((r.stdout + r.stderr)[-3000:])
        raise SystemExit('✗ sql/31 no terminó: ver arriba')
    fallan = [x[1] for x in filas if x[2] == 'FALLA']
    vacias = [x[1] for x in filas if x[2] == 'SIN CASO' and x[1] not in SIN_CASO_EN_LA_CHICA]
    if fallan or vacias:
        raise SystemExit('✗ sql/31: ' + '; '.join([f'falla: {x}' for x in fallan] + [f'sin caso: {x}' for x in vacias]))
    conocidas = sum(1 for x in filas if x[2] == 'SIN CASO')
    print(f'  {len(filas)} pruebas: {sum(1 for x in filas if x[2] == "OK")} OK y {conocidas} sin caso por el tamaño')


def consulta(base, sql):
    r = subprocess.run(['psql', '-XAtq', '-d', base, '-c', sql], capture_output=True, text=True, encoding='utf-8')
    if r.returncode:
        raise SystemExit(f'✗ {r.stderr}')
    return r.stdout.strip()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base', default='imss_etapas', help='base de pruebas (por omisión imss_etapas; nunca imss)')
    p.add_argument('--derechohabientes', type=int, default=500, help='personas (por omisión 500)')
    p.add_argument('--completo', action='store_true', help='también sql/31 y sql/32')
    p.add_argument('--sin-casos-minimos', action='store_true', help='no forzar los casos mínimos')
    p.add_argument('--sin-diagrama', action='store_true', help='no comparar la base con modelo/IMSS_relacional_v20.drawio')
    p.add_argument('--sin-regenerar', action='store_true', help='usar los CSV que ya están en datos/csv_etapas')
    a = p.parse_args()
    if a.base in ('imss', 'postgres', 'template0', 'template1'):
        raise SystemExit(f'✗ «{a.base}» no es una base de pruebas: este script la borra y la vuelve a crear')
    for x in ('psql', 'createdb', 'dropdb'):
        if not shutil.which(x):
            raise SystemExit(f'✗ Falta {x} en el PATH')
    t0 = time.time()
    py = [sys.executable, '-B']

    correr('Validar los catálogos depurados', py + ['datos/depurar_catalogos.py', '--verificar'])
    correr('Pasar las reglas de datos/reglas a SQL', py + ['datos/reglas.py'])
    if not a.sin_regenerar:
        orden = py + ['datos/generar_datos_inventados.py', '--carga', 'basica', '--derechohabientes', str(a.derechohabientes),
                      '--salida', SALIDA, '--procesos', '1']
        if not a.sin_casos_minimos:
            orden.append('--casos-minimos')
        correr(f'Generar {a.derechohabientes} derechohabientes en datos/csv_etapas', orden)

    existe = consulta('postgres', f"SELECT count(*) FROM pg_database WHERE datname = '{a.base}'") == '1'
    if existe:
        correr(f'Borrar la base {a.base}', ['dropdb', '--force', a.base])
    correr(f'Crear la base {a.base}', ['createdb', '--encoding=UTF8', '--template=template0', a.base])
    correr('Estructura, reglas y vistas', psql('-1', '-d', a.base, '-f', 'sql/instalar_esquema.sql'))
    if not a.sin_diagrama:
        correr('Comparar la base contra el diagrama', py + ['datos/verificar_modelo.py'], entorno={'PGDATABASE': a.base}, mostrar=True)
    correr('Cargar los catálogos depurados', psql('-d', a.base, '-f', 'sql/20_carga_catalogos.sql'))
    correr('Cargar los datos con todo activo (y fn_exigir_reglas)', psql('-d', a.base, '-f', 'datos/csv_etapas/carga.sql'))
    correr('Verificar los datos cargados (sql/30)', psql('-d', a.base, '-f', 'sql/30_verificacion.sql'))
    revisar_35_36(a.base, '35_validacion_datos.sql', ('-v', 'carga=basica'))
    revisar_35_36(a.base, '36_trazabilidad.sql')
    if not a.sin_casos_minimos:
        comprobar_casos_minimos(a.base)
    if a.completo:
        revisar_31(a.base)
        correr('Correr las consultas de ejemplo (sql/32)', psql('-d', a.base, '-f', 'sql/32_consultas.sql'))
        correr('Quitar las vistas (sql/39) y repetir las consultas sin ellas', psql('-d', a.base, '-f', 'sql/39_quitar_vistas.sql'))
        correr('Consultas de ejemplo sin vistas (sql/32)', psql('-d', a.base, '-f', 'sql/32_consultas.sql'))
    print('\n→ Filas por tabla')
    print(consulta(a.base, "SELECT string_agg(format('%s %s', t, n), ' · ' ORDER BY t) FROM ("
                           " SELECT relname AS t, n_live_tup AS n FROM pg_stat_user_tables WHERE n_live_tup > 0) x"))
    print(f'\n✓ Chica en 0 ({a.derechohabientes} derechohabientes, base {a.base}, {time.time() - t0:.0f} s)')


# Los dos casos que se fuerzan, en SQL: cada consulta debe dar más de 0
CASOS_MINIMOS = {
    'titular de la modalidad 17 con un beneficiario':
        "SELECT count(*) FROM afiliacion a JOIN beneficiario b ON b.titular_id = a.derechohabiente_id "
        "WHERE a.modalidad_id = 17",
    'hijo que cambia de titular el mismo día':
        "SELECT count(*) FROM beneficiario x JOIN beneficiario y ON y.familiar_id = x.familiar_id AND y.titular_id <> x.titular_id "
        "AND y.fecha_alta = x.fecha_baja WHERE x.parentesco IN ('HIJO', 'HEST', 'HINC')",
}


# Lo que los casos mínimos no deben tener: B3 (D11), citas de quien solo tiene la modalidad 17 o es su beneficiario
SIN_CITAS_17 = ("SELECT count(*) FROM cita c WHERE EXISTS (SELECT 1 FROM afiliacion a WHERE a.modalidad_id = 17 AND "
                "(a.derechohabiente_id = c.derechohabiente_id OR EXISTS (SELECT 1 FROM beneficiario b WHERE b.familiar_id = "
                "c.derechohabiente_id AND b.titular_id = a.derechohabiente_id))) AND NOT EXISTS (SELECT 1 FROM afiliacion o "
                "WHERE o.modalidad_id NOT IN (40, 17) AND (o.derechohabiente_id = c.derechohabiente_id OR EXISTS "
                "(SELECT 1 FROM beneficiario b2 WHERE b2.familiar_id = c.derechohabiente_id AND b2.titular_id = o.derechohabiente_id)))")


def comprobar_casos_minimos(base):
    print('→ Casos mínimos forzados')
    for nombre, sql in CASOS_MINIMOS.items():
        n = int(consulta(base, sql))
        print(f'    {nombre}: {n}')
        if n == 0:
            raise SystemExit(f'✗ Falta el caso mínimo «{nombre}»: la chica no lo tiene')
    n = int(consulta(base, SIN_CITAS_17))
    print(f'    citas de quien solo tiene la modalidad 17 o es su beneficiario: {n}')
    if n:
        raise SystemExit('✗ Hay citas de la modalidad 17 (D11: sin servicio médico del IMSS)')


if __name__ == '__main__':
    main()

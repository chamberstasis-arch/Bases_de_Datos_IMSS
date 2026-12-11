#!/usr/bin/env python3
"""Construye la base del IMSS (modelo v20) de principio a fin con un solo comando.

    python3 construir.py --temporal     prueba todo en un servidor PostgreSQL desechable
    python3 construir.py                crea la base «imss» en tu servidor PostgreSQL y dice cómo conectarte a ella
                                        desde cualquier cliente (DBeaver, pgAdmin, DataGrip, VS Code, psql…)
    python3 construir.py --recrear      igual, borrando antes la base «imss» si existe
    python3 construir.py --solo-archivos  regenera CSV y scripts de SQL puro sin usar PostgreSQL

El servidor puede ser cualquiera: local, en un contenedor o remoto. Se indica con --host, --puerto y --usuario (o
con PGHOST, PGPORT y PGUSER); la contraseña, con PGPASSWORD, o se pregunta una vez si el servidor la pide.

Dos cargas de datos ficticios, con las mismas reglas (se combinan con cualquiera de las opciones de arriba):
    --carga masiva   1,000,000 de derechohabientes: unos 4 GB de CSV, 8 GB de base, 10 minutos. Se genera con el
                     catálogos depurados y se carga como pg_restore (sql/22, sql/14_carga_masiva.sql).
    --carga basica   5,000 derechohabientes: 20 MB de CSV versionados en git, menos de un minuto. Cada fila entra con llaves foráneas y disparadores activos (sql/21).
    Por omisión: la básica. La completa, con el millón, se pide con --carga masiva o con montar_completa.py.
    --derechohabientes N   otro volumen para la carga elegida.
La masiva se compara con el millón de referencia (datos/csv_masiva.sha256, si existe); --actualizar-huella la
reescribe cuando el generador cambia a propósito.
Las dos exigen todas las reglas del modelo (fn_exigir_reglas) antes de confirmar: si algo no cumple, no se
guarda nada.

Pasos: validación de los catálogos depurados (datos/catalogos) → CSV de los datos ficticios → scripts de SQL puro →
estructura → comparación con el .drawio → carga de los catálogos y de los datos → verificación → validación de los
datos generados (sql/35) → consistencia y trazabilidad (sql/36) → pruebas de reglas → consultas de ejemplo →
pendientes de datos → diagrama relacional.
"""
import argparse
import getpass
import glob
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

RAIZ = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(RAIZ, 'construccion.log')
MASIVA = os.path.join(RAIZ, 'datos', 'csv_masiva')
HUELLA = os.path.join(RAIZ, 'datos', 'csv_masiva.sha256')     # SHA-256 de cada CSV del millón de referencia


def paso(titulo, orden, mostrar=False):
    print(f'→ {titulo}', flush=True)
    inicio = time.time()
    r = subprocess.run(orden, cwd=RAIZ, capture_output=True, text=True, encoding='utf-8', errors='replace')
    with open(REGISTRO, 'a', encoding='utf-8') as f:
        f.write(f'\n===== {titulo}\n$ {" ".join(orden)}\n{r.stdout}{r.stderr}')
    if r.returncode:
        print((r.stdout + r.stderr)[-4000:])
        raise SystemExit(f'✗ Falló el paso «{titulo}». Detalle completo en {REGISTRO}')
    if mostrar:
        print('\n'.join('    ' + linea for linea in r.stdout.rstrip().split('\n')))
    print(f'  listo ({time.time() - inicio:.1f} s)', flush=True)
    return r.stdout


def script(nombre):
    return [sys.executable, '-B', os.path.join(RAIZ, nombre)]


def preparar_entorno():
    """Igual en Windows que en Linux: todo se lee y se escribe en UTF-8, y se encuentran los programas de PostgreSQL."""
    for flujo in (sys.stdout, sys.stderr):   # en Windows, con la salida redirigida, Python usa cp1252 y no imprime «→»
        flujo.reconfigure(encoding='utf-8', errors='replace')
    os.environ['PGCLIENTENCODING'] = 'UTF8'  # psql: los .sql y los CSV son UTF-8, sea cual sea la página de códigos
    os.environ['PYTHONUTF8'] = '1'           # los scripts de datos/ y modelo/ leen y escriben en UTF-8
    os.environ['PYTHONIOENCODING'] = 'utf-8'
    if os.name == 'nt' and not shutil.which('psql'):
        # el instalador de PostgreSQL para Windows no lo agrega al PATH: se usa la versión más reciente instalada
        raiz = os.environ.get('ProgramFiles', r'C:\Program Files')
        versiones = [d for d in glob.glob(os.path.join(raiz, 'PostgreSQL', '*', 'bin'))
                     if os.path.exists(os.path.join(d, 'psql.exe'))]
        if versiones:
            def numero(d):
                v = os.path.basename(os.path.dirname(d))
                return int(v) if v.isdigit() else 0
            os.environ['PATH'] = max(versiones, key=numero) + os.pathsep + os.environ.get('PATH', '')


def puerto_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def psql(*args):
    return ['psql', '-X', '-q', '-v', 'ON_ERROR_STOP=1', *args]


def huellas():
    salida = {}
    for ruta in sorted(glob.glob(os.path.join(MASIVA, '*.csv'))):
        h = hashlib.sha256()
        with open(ruta, 'rb') as f:
            for bloque in iter(lambda: f.read(1 << 20), b''):
                h.update(bloque)
        salida[os.path.basename(ruta)] = h.hexdigest()
    return salida


def comprobar_huella(actualizar):
    """Compara los CSV de la masiva con los del millón de referencia (datos/csv_masiva.sha256)."""
    print('→ Comparar la carga masiva con el millón de referencia', flush=True)
    actual = huellas()
    if actualizar:
        with open(HUELLA, 'w', encoding='utf-8', newline='\n') as f:
            f.writelines(f'{h}  {n}\n' for n, h in actual.items())
        print(f'  huella guardada: {len(actual)} archivos en datos/csv_masiva.sha256')
        return
    if not os.path.exists(HUELLA):
        print('  (no hay datos/csv_masiva.sha256: nada que comparar)')
        return
    esperado = dict(reversed(linea.split()) for linea in open(HUELLA, encoding='utf-8') if linea.strip())
    distintos = sorted(n for n in set(esperado) | set(actual) if esperado.get(n) != actual.get(n))
    if distintos:
        print(f'  ⚠ {len(distintos)} de {len(esperado)} CSV no son los de referencia: {", ".join(distintos[:5])}'
              f'{"…" if len(distintos) > 5 else ""}\n'
              '    Suele deberse a otra versión de Python o a un cambio en el generador. Los datos siguen cumpliendo\n'
              '    todas las reglas (la carga las exige); si el cambio es a propósito: --actualizar-huella')
    else:
        print(f'  idénticos: {len(actual)} archivos')

def conectar(base):
    """Comprueba la conexión al servidor; si pide contraseña y no está en PGPASSWORD, la pregunta una sola vez.
    Devuelve si la base ya existe."""
    def probar():
        # -w: nunca preguntar; LC_ALL=C: mensajes en inglés, para reconocer el de contraseña
        return subprocess.run(['psql', '-XAtqw', '-d', 'postgres', '-c',
                               f"SELECT 1 FROM pg_database WHERE datname = '{base}'"],
                              capture_output=True, text=True, encoding='utf-8', errors='replace',
                              env={**os.environ, 'LC_ALL': 'C'})
    r = probar()
    if r.returncode and 'password' in r.stderr and not os.environ.get('PGPASSWORD') and sys.stdin.isatty():
        usuario = os.environ.get('PGUSER') or getpass.getuser()
        os.environ['PGPASSWORD'] = getpass.getpass(f'Contraseña del usuario «{usuario}» en el servidor: ')
        r = probar()
    if r.returncode:
        raise SystemExit('✗ No hay conexión con PostgreSQL:\n' + r.stderr +
                         'Revisa que el servidor esté encendido y los datos de conexión (--host, --puerto, --usuario;\n'
                         'la contraseña en PGPASSWORD), o prueba sin servidor propio:  python3 construir.py --temporal')
    return bool(r.stdout.strip())


def mostrar_conexion(base):
    """Los datos que pide cualquier cliente de PostgreSQL para abrir la base."""
    usuario, puerto = subprocess.run(['psql', '-XAtq', '-d', base, '-c', "SELECT current_user, current_setting('port')"],
                                     capture_output=True, text=True, encoding='utf-8', errors='replace',
                                     check=True).stdout.strip().split('|')
    host = os.environ.get('PGHOST', '')
    servidor = 'localhost' if not host or host.startswith('/') else host     # un socket Unix se ve como localhost
    if host and not host.startswith('/'):
        puerto = os.environ.get('PGPORT') or puerto      # en un contenedor, el puerto publicado y no el interno
    print('\nConéctate desde cualquier cliente de PostgreSQL (DBeaver, pgAdmin, DataGrip, VS Code, psql…):\n'
          f'    servidor {servidor} · puerto {puerto} · base {base} · usuario {usuario}\n'
          f'    URL: postgresql://{usuario}@{servidor}:{puerto}/{base}  ·  JDBC: jdbc:postgresql://{servidor}:{puerto}/{base}\n'
          '    Todas las tablas están en el esquema public.')


def construir_base(base, recrear, carga):
    os.environ['PGDATABASE'] = base
    if conectar(base):
        if not recrear:
            raise SystemExit(f'✗ La base «{base}» ya existe. Usa --recrear para borrarla y crearla de nuevo.')
        paso(f'Borrar la base {base}', ['dropdb', base])
    paso(f'Crear la base {base}', ['createdb', '--encoding=UTF8', '--template=template0', base])
    paso('Estructura, reglas y vistas', psql('-1', '-f', 'sql/instalar_esquema.sql'))
    paso('Comparar la base contra modelo/IMSS_relacional_v20.drawio', script('datos/verificar_modelo.py'), mostrar=True)
    paso('Cargar los catálogos depurados (datos/catalogos)', psql('-f', 'sql/20_carga_catalogos.sql'))
    if carga == 'basica':
        paso('Carga básica de datos ficticios (fila por fila, con todo activo)', psql('-f', 'sql/21_carga_basica.sql'))
    else:
        paso('Carga masiva de datos ficticios (llaves e índices se reponen y revisan al final)',
             psql('-f', 'sql/22_carga_masiva.sql'))
    paso('Verificar los datos cargados', psql('-f', 'sql/30_verificacion.sql'))
    # reglas del generador en 0 violaciones y casos de la matriz de su carga con al menos una fila; si no, falla
    paso('Validar los datos generados (sql/35_validacion_datos.sql)',
         psql('-v', f'carga={carga}', '-f', 'sql/35_validacion_datos.sql'), mostrar=True)
    # consistencia, sentido común y trazabilidad de cada derechohabiente (beneficiario → titular → afiliación → registro
    # → OOAD; adscripción → UMF); falla si alguna regla tiene violaciones o falta algún parentesco
    paso('Revisar consistencia, sentido común y trazabilidad (sql/36_trazabilidad.sql)',
         psql('-f', 'sql/36_trazabilidad.sql'), mostrar=True)
    salida = paso('Probar que las reglas rechazan datos inválidos', psql('-f', 'sql/31_pruebas_reglas.sql'))
    print('\n'.join('    ' + linea for linea in salida.rstrip().split('\n')[-5:]))
    paso('Correr las consultas de ejemplo', psql('-f', 'sql/32_consultas.sql'))
    if carga == 'masiva':
        # la cobertura se exige al millón completo: con menos personas (--derechohabientes) algún medicamento o AMC
        # chica queda sin usar y no es un error
        personas = int(paso('Contar las personas de la carga masiva',
                            psql('-At', '-c', 'SELECT count(DISTINCT curp) FROM derechohabiente')).strip())
        if personas >= 1_000_000:
            paso('Revisar que todo dato de catálogo se use (sql/33_cobertura.sql)', psql('-f', 'sql/33_cobertura.sql'),
                 mostrar=True)
        else:
            print(f'    (se omite sql/33_cobertura.sql: {personas:,} personas; la cobertura se exige con el millón)')
    salida = paso('Listar lo que falta por investigar (sql/34_pendientes.sql)', psql('-f', 'sql/34_pendientes.sql'))
    print('\n'.join('    ' + linea for linea in salida.rstrip().split('\n')[-8:]))
    print('    (el detalle de cada pendiente: psql -d imss -f sql/34_pendientes.sql)')
    paso('Quitar las vistas, que solo servían para validar (sql/39_quitar_vistas.sql)', psql('-f', 'sql/39_quitar_vistas.sql'))
    paso('Generar el diagrama y el esquema en texto', script('modelo/generar_diagrama.py'), mostrar=True)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--base', default='imss', help='nombre de la base (por omisión: imss)')
    p.add_argument('--recrear', action='store_true', help='borrar la base si ya existe')
    p.add_argument('--temporal', action='store_true', help='usar un servidor desechable que se elimina al terminar')
    p.add_argument('--solo-archivos', action='store_true', help='no usar PostgreSQL')
    p.add_argument('--sin-regenerar', action='store_true', help='usar los CSV ya existentes')
    p.add_argument('--carga', choices=['masiva', 'basica'],
                   help='basica (por omisión): 5,000 derechohabientes, en git; masiva: 1,000,000')
    p.add_argument('--derechohabientes', type=int, help='otro volumen para la carga elegida')
    p.add_argument('--procesos', type=int, help='procesos del generador (por omisión: hasta 8)')
    p.add_argument('--actualizar-huella', action='store_true',
                   help='guardar en datos/csv_masiva.sha256 la huella de la masiva recién generada')
    p.add_argument('--host', help='servidor de PostgreSQL (por omisión: PGHOST, o el local)')
    p.add_argument('--puerto', help='puerto (por omisión: PGPORT, o 5432)')
    p.add_argument('--usuario', help='usuario (por omisión: PGUSER, o el de tu sesión)')
    a = p.parse_args()
    preparar_entorno()
    for opcion, variable in ((a.host, 'PGHOST'), (a.puerto, 'PGPORT'), (a.usuario, 'PGUSER')):
        if opcion:
            os.environ[variable] = opcion

    if os.path.exists(REGISTRO):
        os.remove(REGISTRO)
    paso('Validar los catálogos depurados (datos/catalogos, docs/catalogos.md)',
         script('datos/depurar_catalogos.py') + ['--verificar'], mostrar=True)
    paso('Pasar las reglas de datos/reglas a SQL', script('datos/reglas.py'), mostrar=True)
    a.carga = a.carga or 'basica'
    generador = script('datos/generar_datos_inventados.py')
    volumen = ['--derechohabientes', str(a.derechohabientes)] if a.derechohabientes else []
    if a.procesos:
        generador += ['--procesos', str(a.procesos)]
    if a.sin_regenerar:
        print('Se usan los CSV existentes')
        if a.derechohabientes:
            print(f'  (se ignora --derechohabientes {a.derechohabientes}: sin regenerar no cambia el volumen)')
        if a.carga == 'masiva' and not glob.glob(os.path.join(RAIZ, 'datos', 'csv_masiva', '*.csv')):
            raise SystemExit('✗ No hay datos de la carga masiva (datos/csv_masiva): se generan sin --sin-regenerar.\n'
                             '  O usa la carga básica, que viene en git:  python3 construir.py --carga basica')
    else:
        # la básica se regenera siempre (segundos): está versionada y debe seguir al generador
        paso('Generar la carga básica', generador + ['--carga', 'basica'] + (volumen if a.carga == 'basica' else []),
             mostrar=a.carga == 'basica')
        if a.carga == 'masiva':
            paso('Generar la carga masiva', generador + ['--carga', 'masiva'] + volumen, mostrar=True)
    if a.carga == 'masiva' and not a.derechohabientes:
        comprobar_huella(a.actualizar_huella)
    paso('Generar los scripts de SQL puro (para el editor de cualquier cliente)', script('datos/exportar_sql_puro.py'),
         mostrar=True)
    if a.solo_archivos:
        return

    faltan = [x for x in ('psql', 'createdb', 'dropdb') + (('initdb', 'pg_ctl') if a.temporal else ())
              if not shutil.which(x)]
    if faltan:
        raise SystemExit(f'✗ Faltan programas de PostgreSQL en el PATH: {", ".join(faltan)}\n'
                         '  Agrega la carpeta bin de PostgreSQL al PATH (en Windows, por ejemplo,\n'
                         r'  C:\Program Files\PostgreSQL\18\bin) o usa Docker: docker compose up -d --build --wait')
    if not a.temporal:
        construir_base(a.base, a.recrear, a.carga)
        print(f'\n✓ Base «{a.base}» construida y verificada (carga {a.carga}).')
        mostrar_conexion(a.base)
        return

    # el socket va en /tmp (ruta corta, sin espacios); los datos, en disco: la base ocupa varios GB y /tmp suele ser RAM
    carpeta = tempfile.mkdtemp(prefix='imss_pg_')
    datos = tempfile.mkdtemp(prefix='servidor_temporal_', dir=RAIZ)
    ajustes = ("-c fsync=off -c synchronous_commit=off -c full_page_writes=off "
               "-c wal_level=minimal -c max_wal_senders=0 -c max_wal_size=16GB -c checkpoint_timeout=30min "
               "-c shared_buffers=2GB -c maintenance_work_mem=2GB -c work_mem=64MB -c max_parallel_maintenance_workers=4")
    if os.name == 'nt':
        # Windows: sin socket Unix; por TCP, solo desde esta computadora y en un puerto libre (no choca con un
        # PostgreSQL ya instalado en el 5432). Sin comillas: pg_ctl no pasa por un shell que las quite.
        puerto = str(puerto_libre())
        escucha = f'-c listen_addresses=localhost -p {puerto}'
        conexion = {'PGHOST': 'localhost', 'PGPORT': puerto}
    else:
        escucha = f"-c listen_addresses='' -k {carpeta}"
        conexion = {'PGHOST': carpeta, 'PGPORT': '5432'}
    try:
        paso('Preparar un servidor desechable', ['initdb', '-D', datos, '-A', 'trust', '-E', 'UTF8', '--no-locale'])
        os.environ.update(conexion)
        os.environ.pop('PGUSER', None)
        # sin capturar la salida: el servidor queda en segundo plano y retendría la tubería
        subprocess.run(['pg_ctl', '-D', datos, '-l', os.path.join(carpeta, 'servidor.log'),
                        '-o', f'{escucha} {ajustes}', '-w', 'start'],
                       check=True, stdout=subprocess.DEVNULL)
        try:
            construir_base(a.base, False, a.carga)
            print(f'\n✓ Todo se construyó y verificó en el servidor desechable (carga {a.carga}; ya eliminado).')
        finally:
            subprocess.run(['pg_ctl', '-D', datos, '-m', 'fast', '-w', 'stop'], stdout=subprocess.DEVNULL)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
        shutil.rmtree(datos, ignore_errors=True)


if __name__ == '__main__':
    main()

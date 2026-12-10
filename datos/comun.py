"""Utilidades compartidas: lectura del zip de catálogos (CSV) y escritura de CSV + script de carga para psql."""
import csv
import glob
import io
import os
import re
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

PATRON_ZIP = 'Catalogos_BD_IMSS_v18*.zip'           # catálogos oficiales (el más reciente si hay varios)
DIRECTA = '01_carga_directa_postgresql'             # carpetas del zip: tablas que se cargan tal cual
APOYO = '02_catalogos_apoyo_poblado'                #   y catálogos que solo usa el generador de datos ficticios


def ruta_zip():
    encontrados = sorted(glob.glob(os.path.join(RAIZ, PATRON_ZIP)))
    if not encontrados:
        raise FileNotFoundError(f'No está el zip de catálogos ({PATRON_ZIP}) en la carpeta raíz')
    return encontrados[-1]


def archivo_de(nombre, carpeta):
    """Ruta dentro del zip del CSV de una tabla: 'unidad_medica' -> '…/01_carga_directa_postgresql/10_unidad_medica.csv'."""
    with zipfile.ZipFile(ruta_zip()) as z:
        candidatos = [n for n in z.namelist() if f'/{carpeta}/' in n
                      and re.sub(r'^\d+_', '', n.rsplit('/', 1)[-1]) == f'{nombre}.csv']
    if len(candidatos) != 1:
        raise FileNotFoundError(f'{carpeta}/{nombre}.csv en {os.path.basename(ruta_zip())}')
    return candidatos[0]


def catalogo(nombre, carpeta=DIRECTA):
    """Filas de un CSV del zip como diccionarios, tal como vienen (UTF-8 con BOM; vacío = None)."""
    with zipfile.ZipFile(ruta_zip()) as z:
        texto_csv = z.read(archivo_de(nombre, carpeta)).decode('utf-8-sig')
    return [{k: (v if v != '' else None) for k, v in fila.items()} for fila in csv.DictReader(io.StringIO(texto_csv, newline=''))]


def encabezado(nombre, carpeta=DIRECTA):
    with zipfile.ZipFile(ruta_zip()) as z:
        primera = z.read(archivo_de(nombre, carpeta)).decode('utf-8-sig').split('\n', 1)[0]
    return next(csv.reader([primera.strip()]))


def entero(v):
    return None if v in (None, '') else int(float(v))


def texto(v):
    """Texto sin espacios repetidos ni en los extremos; vacío = None."""
    if v is None:
        return None
    return ' '.join(str(v).split()) or None


def cp(v):
    """Código postal de 5 dígitos (los CSV ya lo traen así; se completa por si acaso)."""
    s = texto(v)
    return s.zfill(5) if s else None


class Carga:
    """Acumula tablas en orden y genera los CSV y el .sql con \\copy."""

    def __init__(self, carpeta_csv):
        self.carpeta = carpeta_csv
        self.tablas = []

    def tabla(self, nombre, columnas, filas):
        self.tablas.append((nombre, columnas, [list(f) for f in filas]))

    def escribir(self, ruta_sql, titulo, identidades, extra=''):
        carpeta = os.path.join(RAIZ, 'datos', self.carpeta)
        os.makedirs(carpeta, exist_ok=True)
        for viejo in os.listdir(carpeta):                       # todo lo de la carpeta es generado
            if viejo.endswith('.csv'):
                os.remove(os.path.join(carpeta, viejo))
        sql = [f'-- {titulo}',
               '-- ARCHIVO GENERADO. Ejecutar desde la carpeta raíz del proyecto:',
               f'--   psql -v ON_ERROR_STOP=1 -d imss -f {ruta_sql}',
               r'\set ON_ERROR_STOP on', "SET client_encoding = 'UTF8';", 'BEGIN;', '']
        for nombre, columnas, filas in self.tablas:
            rel = f'datos/{self.carpeta}/{nombre}.csv'
            with open(os.path.join(RAIZ, rel), 'w', newline='', encoding='utf-8') as f:
                w = csv.writer(f, lineterminator='\n')
                w.writerow(columnas)
                w.writerows(filas)
            sql.append(f"\\copy {nombre} ({', '.join(columnas)}) FROM '{rel}' WITH (FORMAT csv, HEADER true)")
        sql.append('')
        if extra:
            sql += [extra.strip(), '']
        sql.append('-- Los IDs se insertaron explícitos: avanzar las secuencias.')
        for tabla, col in identidades:
            sql.append(f"SELECT setval(pg_get_serial_sequence('{tabla}', '{col}'), "
                       f"(SELECT max({col}) FROM {tabla})) \\g /dev/null")
        sql += ['', 'COMMIT;', 'ANALYZE;', '']
        with open(os.path.join(RAIZ, ruta_sql), 'w', encoding='utf-8') as f:
            f.write('\n'.join(sql))
        total = sum(len(f) for _, _, f in self.tablas)
        for nombre, _, filas in self.tablas:
            print(f'  {nombre:48} {len(filas):>7}')
        print(f'  {"TOTAL":48} {total:>7}')


# ---------------------------------------------------------------------------------------------- parámetros
def validar_parametros(parametros):
    """Lo que exige la base (CHECK, UNIQUE y la revisión de traslapes), antes de escribir un solo CSV."""
    vistos = {}
    for p in parametros:
        assert p['sexo'] in ('H', 'M', 'A') and p['edad_min'] >= 0, p
        assert p['edad_max'] is None or p['edad_max'] >= p['edad_min'], p
        if p['valor_ref_min'] is not None and p['valor_ref_max'] is not None:
            assert float(p['valor_ref_min']) <= float(p['valor_ref_max']), p
        for q in vistos.get(p['nombre'], []):
            mismo_sexo = p['sexo'] == q['sexo'] or 'A' in (p['sexo'], q['sexo'])
            se_cruzan = (p['edad_min'] <= (q['edad_max'] if q['edad_max'] is not None else 999)
                         and q['edad_min'] <= (p['edad_max'] if p['edad_max'] is not None else 999))
            assert not (mismo_sexo and se_cruzan), f'rangos traslapados de {p["nombre"]}'
        vistos.setdefault(p['nombre'], []).append(p)


def renglones_fuera_del_estudio(estudios, parametros, detalle):
    """Renglones de estudio (detalle_estudio) cuyo rango de sexo o edad no cabe en el del estudio, según
    datos/reglas/estudios.csv: nadie admitido para el estudio puede usarlos. Las tres listas son filas del zip.
    El zip v18 liga el Perfil Prenatal (mujeres de 15 a 45 años) a los rangos de hombres y de niños de la
    hemoglobina, el hematocrito y los leucocitos."""
    with open(os.path.join(AQUI, 'reglas', 'estudios.csv'), newline='', encoding='utf-8') as f:
        regla = {r['estudio']: r for r in csv.DictReader(f)}
    nombre = {e['estudio_id']: texto(e['nombre']) for e in estudios}
    par = {p['parametro_id']: p for p in parametros}
    fuera = []
    for d in detalle:
        x, p = regla.get(nombre[d['estudio_id']]), par[d['parametro_id']]
        if x is None:
            continue
        p_max = entero(p['edad_max']) if p['edad_max'] is not None else 999
        if ((x['sexo'] and p['sexo'] not in ('A', x['sexo']))
                or entero(p['edad_min']) > int(x['edad_max']) or p_max < int(x['edad_min'])):
            fuera.append(d['detalle_estudio_id'])
    return fuera


def aplica_parametro(p, sexo, edad):
    """¿El renglón p de un parámetro corresponde a una persona de ese sexo y esa edad? (como fn_parametro_aplica)"""
    return p['sexo'] in ('A', sexo) and p['edad_min'] <= edad and (p['edad_max'] is None or edad <= p['edad_max'])

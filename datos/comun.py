"""Utilidades compartidas: lectura de los catálogos depurados (datos/catalogos) y escritura de CSV + script de carga para psql."""
import csv
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)

CATALOGOS = os.path.join(RAIZ, 'datos', 'catalogos')   # catálogos depurados (datos/depurar_catalogos.py)


def _archivo_de(nombre):
    """Ruta del CSV de datos/catalogos que el manifiesto marca para cargar (tabla = nombre) o como apoyo (archivo = nombre)."""
    with open(os.path.join(CATALOGOS, 'manifiesto.csv'), newline='', encoding='utf-8') as f:
        candidatos = [r['archivo'] for r in csv.DictReader(f)
                      if r['uso'] in ('carga', 'apoyo') and nombre in (r['tabla'], r['archivo'].rsplit('/', 1)[-1][:-4])]
    if len(candidatos) != 1:
        raise FileNotFoundError(f'«{nombre}» no está una sola vez como carga o apoyo en datos/catalogos/manifiesto.csv')
    return os.path.join(CATALOGOS, candidatos[0])


def catalogo(nombre):
    """Filas de un catálogo depurado como diccionarios (UTF-8; vacío = None)."""
    with open(_archivo_de(nombre), newline='', encoding='utf-8') as f:
        return [{k: (v if v != '' else None) for k, v in fila.items()} for fila in csv.DictReader(f)]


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
    datos/reglas/estudios.csv: nadie admitido para el estudio puede usarlos. Las tres listas son filas del catálogo.
    Los catálogos v18 (datos/fuentes/Parte-0.zip) ligan el Perfil Prenatal (mujeres de 15 a 45 años) a los rangos de hombres y de niños de la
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

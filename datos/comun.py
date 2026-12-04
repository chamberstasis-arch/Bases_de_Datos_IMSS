"""Utilidades compartidas: lectura del zip y escritura de CSV + script de carga para psql."""
import csv
import io
import os
import re
import sys
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
import lector_xlsx  # noqa: E402

PATRON_ZIP = 'Catalogos_BD_IMSS_v15*.zip'           # catálogos oficiales para v15 (el más reciente si hay varios)


def ruta_zip():
    import glob
    encontrados = sorted(glob.glob(os.path.join(RAIZ, PATRON_ZIP)))
    if not encontrados:
        raise FileNotFoundError(f'No está el zip de catálogos ({PATRON_ZIP}) en la carpeta raíz')
    return encontrados[-1]


def hoja(nombre_archivo, indice_hoja=0, carpeta=None):
    """Filas de un .xlsx del zip como lista de diccionarios."""
    with zipfile.ZipFile(ruta_zip()) as z:
        candidatos = sorted(n for n in z.namelist() if n.split('/')[-1] == nombre_archivo
                            and (carpeta is None or carpeta in n))
        if not candidatos:
            raise FileNotFoundError(nombre_archivo)
        datos = io.BytesIO(z.read(candidatos[0]))
    filas = lector_xlsx.read(datos)[indice_hoja][1]
    encabezado = filas[0]
    return [{h: (f[i] if i < len(f) else None) for i, h in enumerate(encabezado)} for f in filas[1:]]


def entero(v):
    return None if v in (None, '') else int(float(v))


def texto(v):
    """Texto limpio; los números que Excel guardó como 12.0 vuelven a 12."""
    if v is None:
        return None
    s = ' '.join(str(v).split())
    if s.endswith('.0') and s[:-2].isdigit():
        s = s[:-2]
    return s or None


def digitos(v):
    """Número que Excel guardó como número (4.499139022E9, 1645.0) -> sus dígitos ('4499139022', '1645')."""
    s = texto(v)
    if s and re.fullmatch(r'\d+(\.\d+)?[eE]\+?\d+', s):
        from decimal import Decimal
        s = str(int(Decimal(s)))
    return s


def cp(v):
    """Código postal: Excel lo guardó como número y le quitó el cero inicial (1645 -> 01645)."""
    s = digitos(v)
    return s.zfill(5) if s else None


def lista(v):
    """Valores multivaluados separados por ';', sin repetidos."""
    vistos = []
    for parte in (v or '').split(';'):
        p = ' '.join(parte.split())
        if p and p not in vistos:
            vistos.append(p)
    return vistos


class Ajustes:
    """Registra cada dato del zip que hubo que cambiar para cumplir el modelo v15."""

    def __init__(self):
        self.filas = []

    def anotar(self, columna, id_, original, cargado, motivo):
        self.filas.append((columna, id_, original, cargado, motivo))

    def recortar(self, columna, id_, valor, largo):
        s = texto(valor)
        if s is None or len(s) <= largo:
            return s
        corte = s[:largo + 1].rsplit(' ', 1)[0][:largo].rstrip(' ,;.-(')
        self.anotar(columna, id_, s, corte, f'excede {largo} caracteres')
        return corte

    def telefono(self, columna, id_, valor):
        """Primer teléfono del valor, solo con sus 10 dígitos."""
        partes = lista(digitos(valor))
        if not partes:
            return None
        solo = re.sub(r'\D', '', partes[0])
        if len(solo) != 10:
            self.anotar(columna, id_, valor, None, 'no tiene 10 dígitos')
            return None
        if len(partes) > 1:
            self.anotar(columna, id_, valor, solo, 'la columna admite un solo teléfono')
        return solo

    def escribir(self):
        ruta = os.path.join(RAIZ, 'datos', 'ajustes_zip.csv')
        with open(ruta, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['columna', 'id', 'original', 'cargado', 'motivo'])
            w.writerows(self.filas)
        print(f'  ajustes registrados en datos/ajustes_zip.csv: {len(self.filas)}')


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

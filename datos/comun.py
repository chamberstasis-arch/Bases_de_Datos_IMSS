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

PATRON_ZIP = 'Catalogos_BD_IMSS_v15*.zip'           # catálogos oficiales (el más reciente si hay varios)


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
    """Registra cada dato del zip que hubo que cambiar para cumplir el modelo."""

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


# ---------------------------------------------------------------------------------------------- ajustes al modelo
# Modalidad interna para pensionados: el catálogo oficial no la tiene y los pensionados compartían la 10 con los
# trabajadores activos. De ella sale el tipo de asegurado PE (parte del agregado médico). No es clave oficial.
MODALIDAD_PENSIONADOS = dict(clave='PE', regimen='obligatorio', permite_beneficiarios=True,
                             descripcion='Pensionados por invalidez, vejez, cesantía o riesgo de trabajo '
                                         '(clave interna del proyecto, no oficial del IMSS)')

_NUMERO = r'(\d+(?:\.\d+)?)'


def _limites(segmento, minimo, maximo):
    """(mínimo, máximo) de un texto como «13.5 - 17.5 g/dL», «>= 40 mg/dL» o «Menor a 125 pg/mL»."""
    m = re.search(_NUMERO + r'\s*-\s*' + _NUMERO, segmento)
    if m:
        return m.group(1), m.group(2)
    m = re.search(r'(?:>=|Mayor a)\s*' + _NUMERO, segmento)
    if m:
        return m.group(1), maximo
    m = re.search(r'(?:<|Menor a)\s*' + _NUMERO, segmento)
    if m:
        return minimo, m.group(1)
    return None


def rangos_parametro(p):
    """Rangos de referencia de un parámetro del zip: [(sexo, edad_min, edad_max, mínimo, máximo, texto)].
    Si su texto los da por sexo («Hombres: 13.5 - 17.5 g/dL; Mujeres: 12.0 - 16.0 g/dL») o por edad
    («Menor a 125 pg/mL (< 75 años); Menor a 450 pg/mL (>= 75 años)»), uno por cada uno; si no, uno para ambos sexos
    (A) y todas las edades, con el rango y el texto del zip."""
    unico = [('A', 0, None, p['valor_ref_min'], p['valor_ref_max'], p['valor_ref_texto'])]
    segmentos = [s.strip() for s in (p['valor_ref_texto'] or '').split(';') if s.strip()]
    if len(segmentos) < 2 or p['valor_ref_min'] is None or p['valor_ref_max'] is None:
        return unico
    rangos = []
    for s in segmentos:
        sexo = 'H' if s.startswith('Hombres') else 'M' if s.startswith('Mujeres') else 'A'
        edad_min, edad_max, valor = 0, None, s.split(':', 1)[-1]
        m = re.search(r'\((<|>=)\s*(\d+)\s*años\)', valor)
        if m:
            edad_min, edad_max = (0, int(m.group(2)) - 1) if m.group(1) == '<' else (int(m.group(2)), None)
            valor = valor.replace(m.group(0), '')
        limites = _limites(valor, p['valor_ref_min'], p['valor_ref_max'])
        if (sexo == 'A' and not m) or limites is None:
            return unico                                        # no es un rango por sexo o edad
        rangos.append((sexo, edad_min, edad_max, *limites, s[:80]))
    if len({(r[0], r[1]) for r in rangos}) < len(rangos):
        return unico
    return rangos


def parametros_por_rango(parametros, detalles, sexo_estudio=None):
    """Un renglón de parametro por cada rango de referencia (rangos_parametro) y, en detalle_estudio, uno por cada
    renglón: cada estudio lleva todos, salvo los rangos del otro sexo en un estudio de un solo sexo (sexo_estudio:
    estudio -> 'H' o 'M'; p. ej. el perfil prenatal no lleva la hemoglobina de hombres, que nunca se usaría). El
    primer rango conserva el ID del zip; los demás toman IDs nuevos, después del último, en el orden del zip. Devuelve
    (parametros, detalles) en el orden del zip, con los renglones nuevos junto a su original."""
    sig_p = max(p['parametro_id'] for p in parametros) + 1
    renglones, salida_p = {}, []
    for p in sorted(parametros, key=lambda x: x['parametro_id']):
        renglones[p['parametro_id']] = []
        for k, (sexo, edad_min, edad_max, lo, hi, txt) in enumerate(rangos_parametro(p)):
            pid = p['parametro_id'] if k == 0 else sig_p
            sig_p += k > 0
            salida_p.append(dict(p, parametro_id=pid, sexo=sexo, edad_min=edad_min, edad_max=edad_max,
                                 valor_ref_min=lo, valor_ref_max=hi, valor_ref_texto=txt))
            renglones[p['parametro_id']].append(pid)
    sig_d = max(d['detalle_estudio_id'] for d in detalles) + 1
    salida_d = []
    for d in sorted(detalles, key=lambda x: x['detalle_estudio_id']):
        for k, pid in enumerate(renglones[d['parametro_id']]):
            did = d['detalle_estudio_id'] if k == 0 else sig_d
            sig_d += k > 0
            salida_d.append(dict(d, detalle_estudio_id=did, parametro_id=pid))
    sexo_de = {p['parametro_id']: p['sexo'] for p in salida_p}
    salida_d = [d for d in salida_d if sexo_de[d['parametro_id']] in ('A', (sexo_estudio or {}).get(d['estudio_id'], sexo_de[d['parametro_id']]))]
    validar_parametros(salida_p)
    return salida_p, salida_d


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


def aplica_parametro(p, sexo, edad):
    """¿El renglón p de un parámetro corresponde a una persona de ese sexo y esa edad? (como fn_parametro_aplica)"""
    return p['sexo'] in ('A', sexo) and p['edad_min'] <= edad and (p['edad_max'] is None or edad <= p['edad_max'])

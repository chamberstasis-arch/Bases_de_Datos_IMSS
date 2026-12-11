#!/usr/bin/env python3
"""Reglas clínicas y de negocio de los datos ficticios. Están en datos/reglas/*.csv, la única fuente:

  · el generador las lee con leer() para producir los datos;
  · de ellas sale sql/12_reglas_datos.sql (una vista public.regla_* por archivo), con el que
    public.fn_revisar_clinica() revisa la base.

Se refieren a nombres y claves (medicamento, área, estado, CIE-10…), nunca a IDs: así siguen valiendo si cambian
las llaves o las columnas del modelo. Después de editar un CSV:  python3 datos/reglas.py  (construir.py ya lo hace).
"""
import csv
import glob
import os
import re

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(RAIZ, 'datos', 'reglas')
SALIDA = os.path.join(RAIZ, 'sql', '12_reglas_datos.sql')
SALIDA_CONSTANTES = os.path.join(RAIZ, 'sql', '11_constantes.sql')
# reglas que los disparadores leen (R13: las vistas solo sirven para validar): se instalan como funciones con sus valores
CONSTANTES = ('registros', 'puestos', 'cp_estados', 'modalidad_registro', 'parametros')
# columnas que en SQL son números; las demás son texto
NUMERICAS = {'edad_min', 'edad_max', 'inicio_min', 'inicio_max', 'p_menor_15', 'p_15_39', 'p_40_59', 'p_60_mas',
             'sistolica_min', 'sistolica_max', 'diastolica_min', 'diastolica_max', 'fc_min', 'fc_max', 'cp_min',
             'cp_max', 'edad', 'talla_cm', 'imc_min', 'imc_max', 'peso', 'valor', 'fr_min', 'fr_max',
             'minimo', 'maximo', 'rojo', 'naranja', 'amarillo', 'verde', 'azul', 'imc_menos1de', 'imc_mediana',
             'imc_mas1de', 'imc_mas2de', 'imc_mas3de', 'hora_inicio', 'hora_fin', 'nivel', 'prob', 'factor_meses'}


# columnas que en SQL son enteros en una regla concreta: la modalidad es el ID de la tabla modalidad (cambio_ids.md)
ENTERAS = {('modalidad_registro', 'modalidad'), ('puestos', 'modalidad')}


CATALOGO = os.path.join(RAIZ, 'datos', 'catalogos', 'reglas')   # reglas de afiliación y calendario depuradas
COPIADAS = ('metodos', 'resultados', 'calendario_laboral', 'dias_festivos')   # CSV de datos/catalogos/reglas, tal cual


def _csv(carpeta, nombre):
    with open(os.path.join(carpeta, f'{nombre}.csv'), newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def _regex(texto):
    """Expresión que reconoce justo ese texto en minúsculas; las vocales acentuadas aceptan mayúscula o minúscula (como las reglas a mano)."""
    t = re.sub(r'([.^$*+?{}\[\]\\|()])', r'\\\1', texto.lower())
    for a, b in (('á', 'áÁ'), ('é', 'éÉ'), ('í', 'íÍ'), ('ó', 'óÓ'), ('ú', 'úÚ'), ('ñ', 'ñÑ')):
        t = t.replace(a, f'[{b}]')
    return f'^{t}$'


def _extras():
    """Filas de datos/reglas/medicamentos_extra_*.csv (R5: una fila por presentación del catálogo): de cada una salen su regla de
    medicamentos.csv, su nivel, sus diagnósticos y, si es de urgencias sin diagnóstico, su lista de urgencias."""
    filas = []
    for ruta in sorted(glob.glob(os.path.join(CARPETA, 'medicamentos_extra_*.csv'))):
        with open(ruta, newline='', encoding='utf-8') as f:
            filas += list(csv.DictReader(f))
    return filas


# Antibióticos y AINE de las reglas nuevas: no van en dengue, chikungunya, varicela, sarampión, rubéola, mano-pie-boca ni parotiditis,
# y los antibióticos tampoco en tuberculosis (igual que la fila de AINE de medicamentos.csv y que sql/35)
_ANTIBIOTICO = re.compile(r'(?i)cilina|^cef|penem|micina|amikacina|floxacino|ciclina|trimetoprima|sulfametoxazol|metronidazol|nitrofuranto|linezolid|'
                          r'clindamicina|vancomicina|colistina|tigeciclina|aztreonam|fosfomicina|rifamp|vir$')
_AINE = re.compile(r'(?i)diclofenaco|naproxeno|ibuprofeno|ketorolaco|metamizol|acetilsalic|indometacina|meloxicam|piroxicam|celecoxib|ketoprofeno|'
                   r'parecoxib|etoricoxib|nimesulida|sulindaco|dexketoprofeno')
_VIRALES = r'A9[0-2]|B0[156]|B08\.4|B26'


def _excluye(nombre):
    n = nombre.lower()
    if re.search(r'estreptomicina|kanamicina', n):          # antifímicos: sí en tuberculosis, no en las virales
        return rf'^({_VIRALES})'
    if _ANTIBIOTICO.search(n):
        return rf'^({_VIRALES}|A1[5-9])'
    if _AINE.search(n):
        return rf'^({_VIRALES})'
    return ''


def _de_extras(nombre):
    ex = _extras()
    if nombre == 'medicamentos':
        return [dict(patron=_regex(x['nombre']), presentacion=_regex(x['presentacion']), edad_min=x['edad_min'], frecuencias=x['frecuencias'],
                     requiere_dx='', excluye_dx=_excluye(x['nombre']), familia='', dosis=x['dosis'], dosis_nino=x['dosis_nino'], dias=x['dias'], uso=x['uso'],
                     dosis_maxima_dia=x['dosis_maxima_dia'], riesgo_embarazo=x['riesgo_embarazo'], fuente=x['fuente']) for x in ex]
    if nombre == 'medicamentos_nivel':
        return [dict(nombre=x['nombre'], presentacion=x['presentacion'], nivel=x['nivel']) for x in ex]
    if nombre == 'medicamentos_diagnostico':
        return [dict(clave=c, categoria='', medicamento=x['nombre'], presentacion=x['presentacion'], fuente=x['fuente'])
                for x in ex for c in x['cie10'].split(';') if c]
    if nombre == 'medicamentos_urgencias':
        return [dict(categoria='', medicamento=x['nombre'], presentacion=x['presentacion'], fuente=x['fuente'])
                for x in ex if x['uso'] == 'urgencias' and not x['cie10']]
    return []


def _csv_exencion():
    filas = []
    for ruta in sorted(glob.glob(os.path.join(CARPETA, 'medicamentos_exencion*.csv'))):
        with open(ruta, newline='', encoding='utf-8') as f:
            filas += list(csv.DictReader(f))
    return filas


def crudas(nombre):
    """Filas (diccionarios de texto) de una regla: su CSV en datos/reglas; en datos/catalogos/reglas, las copiadas;
    y las derivadas de ahí: qué registro admite cada modalidad (modalidad.csv) y qué modalidades de registro admite cada
    grupo de patrones (registro_grupo.csv); y los puestos (afiliacion/puesto.csv)."""
    if nombre == 'modalidad_registro':
        return [dict(modalidad=m['modalidad_id'], registro=m['registro']) for m in _csv(CATALOGO, 'modalidad')]
    if nombre == 'puestos':
        return [dict(modalidad=m['modalidad'], actividad=m['actividad'], puesto=m['puesto'])
                for m in _csv(os.path.join(CATALOGO, '..', 'afiliacion'), 'puesto')]
    if nombre == 'registros':
        return [dict(registro=m, grupo=g['grupo'], razon_social=g['razon_social'], rfc=g['rfc'])
                for g in sorted(_csv(CATALOGO, 'registro_grupo'), key=lambda g: int(g['orden']))
                for m in g['modalidades'].split(';')]
    if nombre == 'medicamentos_exencion':
        return _csv_exencion()
    return _csv(CATALOGO if nombre in COPIADAS else CARPETA, nombre) + _de_extras(nombre)


def leer(nombre):
    """Filas de una regla como diccionarios: las columnas numéricas ya convertidas, vacío = None."""
    filas = crudas(nombre)
    for fila in filas:
        for k, v in fila.items():
            if v == '':
                fila[k] = None
            elif k in NUMERICAS:
                fila[k] = float(v) if '.' in v else int(v)
    return filas


def parametro(nombre):
    return next(x['valor'] for x in leer('parametros') if x['nombre'] == nombre)


def _tipo(nombre, columna):
    return 'integer' if (nombre, columna) in ENTERAS else 'numeric' if columna in NUMERICAS else 'text'


def _vista(nombre):
    filas = crudas(nombre)
    columnas = list(filas[0])
    valores = ',\n'.join(
        f"    ({n}, " + ', '.join('NULL' if f[c] == '' else "'" + f[c].replace("'", "''") + "'" for c in columnas) + ')'
        for n, f in enumerate(filas, 1))
    campos = ', '.join(f'{c}::{_tipo(nombre, c)} AS {c}' for c in columnas)
    return (f'CREATE VIEW public.regla_{nombre} AS\nSELECT n, {campos}\n  FROM (VALUES\n{valores}\n'
            f'  ) AS t (n, {", ".join(columnas)});\n')


def _funcion(nombre):
    filas = crudas(nombre)
    columnas = list(filas[0])
    valores = ',\n'.join(
        f"    ({n}, " + ', '.join('NULL' if f[c] == '' else "'" + f[c].replace("'", "''") + "'" for c in columnas) + ')'
        for n, f in enumerate(filas, 1))
    tipos = ', '.join(f'{c} {_tipo(nombre, c)}' for c in columnas)
    campos = ', '.join(f'{c}::{_tipo(nombre, c)}' for c in columnas)
    return (f'CREATE FUNCTION public.fn_regla_{nombre}() RETURNS TABLE (n integer, {tipos}) LANGUAGE sql IMMUTABLE AS $$\n'
            f'SELECT t.n, {campos}\n  FROM (VALUES\n{valores}\n  ) AS t (n, {", ".join(columnas)})\n$$;\n')


def main():
    nombres = [os.path.basename(r)[:-4] for r in glob.glob(os.path.join(CARPETA, '*.csv'))
               if not re.match(r'medicamentos_(extra|exencion)_', os.path.basename(r))]
    vistas = [_vista(n) for n in sorted(set(nombres) | set(COPIADAS) | {'modalidad_registro', 'registros', 'puestos'})]
    with open(SALIDA, 'w', encoding='utf-8', newline='\n') as f:
        f.write('-- ARCHIVO GENERADO por datos/reglas.py a partir de datos/reglas/*.csv y datos/catalogos/reglas: no editar aquí.\n'
                '-- Reglas clínicas y de negocio que usa public.fn_revisar_clinica() (13_revision.sql). Son vistas de\n'
                '-- apoyo en public; no forman parte del modelo.\n\n' + '\n'.join(vistas))
    with open(SALIDA_CONSTANTES, 'w', encoding='utf-8', newline='\n') as f:
        f.write('-- ARCHIVO GENERADO por datos/reglas.py a partir de datos/reglas/*.csv y datos/catalogos/reglas: no editar aquí.\n'
                '-- Las reglas de catálogo que leen los disparadores de 11_reglas.sql, como funciones con sus valores (las vistas\n'
                '-- regla_* solo sirven para validar y se quitan al final: sql/39_quitar_vistas.sql).\n\n'
                + '\n'.join(_funcion(n) for n in CONSTANTES))
    print(f'  sql/12_reglas_datos.sql: {len(vistas)} archivos de reglas; sql/11_constantes.sql: {len(CONSTANTES)} funciones')


if __name__ == '__main__':
    main()

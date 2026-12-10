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

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA = os.path.join(RAIZ, 'datos', 'reglas')
SALIDA = os.path.join(RAIZ, 'sql', '12_reglas_datos.sql')
# columnas que en SQL son números; las demás son texto
NUMERICAS = {'edad_min', 'edad_max', 'inicio_min', 'inicio_max', 'p_menor_15', 'p_15_39', 'p_40_59', 'p_60_mas',
             'sistolica_min', 'sistolica_max', 'diastolica_min', 'diastolica_max', 'fc_min', 'fc_max', 'cp_min',
             'cp_max', 'edad', 'talla_cm', 'imc_min', 'imc_max', 'peso', 'valor', 'fr_min', 'fr_max',
             'minimo', 'maximo', 'rojo', 'naranja', 'amarillo', 'verde', 'azul', 'imc_menos1de', 'imc_mediana',
             'imc_mas1de', 'imc_mas2de', 'imc_mas3de', 'hora_inicio', 'hora_fin'}


def leer(nombre):
    """Filas de datos/reglas/<nombre>.csv como diccionarios: las columnas numéricas ya convertidas, vacío = None."""
    with open(os.path.join(CARPETA, f'{nombre}.csv'), newline='', encoding='utf-8') as f:
        filas = list(csv.DictReader(f))
    for fila in filas:
        for k, v in fila.items():
            if v == '':
                fila[k] = None
            elif k in NUMERICAS:
                fila[k] = float(v) if '.' in v else int(v)
    return filas


def parametro(nombre):
    return next(x['valor'] for x in leer('parametros') if x['nombre'] == nombre)


def _vista(ruta):
    nombre = os.path.splitext(os.path.basename(ruta))[0]
    with open(ruta, newline='', encoding='utf-8') as f:
        columnas, *filas = list(csv.reader(f))
    valores = ',\n'.join(
        f"    ({n}, " + ', '.join('NULL' if v == '' else "'" + v.replace("'", "''") + "'" for v in fila) + ')'
        for n, fila in enumerate(filas, 1))
    campos = ', '.join(f'{c}::{"numeric" if c in NUMERICAS else "text"} AS {c}' for c in columnas)
    return (f'CREATE VIEW public.regla_{nombre} AS\nSELECT n, {campos}\n  FROM (VALUES\n{valores}\n'
            f'  ) AS t (n, {", ".join(columnas)});\n')


def main():
    vistas = [_vista(r) for r in sorted(glob.glob(os.path.join(CARPETA, '*.csv')))]
    with open(SALIDA, 'w', encoding='utf-8', newline='\n') as f:
        f.write('-- ARCHIVO GENERADO por datos/reglas.py a partir de datos/reglas/*.csv: no editar aquí.\n'
                '-- Reglas clínicas y de negocio que usa public.fn_revisar_clinica() (13_revision.sql). Son vistas de\n'
                '-- apoyo en public; no forman parte del modelo.\n\n' + '\n'.join(vistas))
    print(f'  sql/12_reglas_datos.sql: {len(vistas)} archivos de reglas')


if __name__ == '__main__':
    main()

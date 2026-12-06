#!/usr/bin/env python3
"""Compara la base instalada contra la página relacional de modelo/IMSS_relacional_v15.drawio.

Revisa: tablas, columnas, tipos, NOT NULL, llave primaria, columnas generadas, UNIQUE de una columna,
llaves foráneas (tabla origen -> tabla destino) y que toda llave foránea tenga índice.
También señala errores del dibujo: una columna repetida en una tabla o una flecha suelta (sin tabla en un extremo).
Uso:  PGDATABASE=imss python3 datos/verificar_modelo.py
Sale con código 1 si hay alguna diferencia no declarada en DESVIACIONES.
"""
import collections
import html
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIAGRAMA = os.path.join(RAIZ, 'modelo', 'IMSS_relacional_v15.drawio')

# Diferencias aceptadas a propósito (documentadas en docs/arquitectura.md)
DESVIACIONES = {
    ('cita', 'tipo', 'TIPO VARCHAR(20)'): "el valor 'medicina_familiar' de la regla no cabe en VARCHAR(15)",
    ('medico_trata', 'rol', 'TIPO VARCHAR(20)'): "el valor 'interconsultante' de la regla no cabe en VARCHAR(15)",
}


def limpio(v):
    return html.unescape(re.sub(r'</?(b|u|i|font|div|span|br)\b[^<>]*>', ' ', v or '')).strip()


def leer_diagrama():
    pagina = ET.parse(DIAGRAMA).getroot().findall('diagram')[0]
    celdas = {}
    for e in pagina.find('mxGraphModel/root'):
        c = e if e.tag == 'mxCell' else e.find('mxCell')
        g = c.find('mxGeometry')
        celdas[e.get('id')] = dict(
            v=limpio(e.get('value') if e.tag == 'mxCell' else e.get('label')), padre=c.get('parent'),
            origen=c.get('source'), destino=c.get('target'), arista=c.get('edge') == '1',
            x=float(g.get('x') or 0) if g is not None else 0, y=float(g.get('y') or 0) if g is not None else 0)
    hijos = collections.defaultdict(list)
    for i, c in celdas.items():
        hijos[c['padre']].append(i)

    def textos(i):
        salida = [celdas[i]['v']] if celdas[i]['v'] else []
        for k in sorted(hijos[i], key=lambda k: (celdas[k]['y'], celdas[k]['x'])):
            salida += textos(k)
        return salida

    tablas, nombre_de, errores = {}, {}, []
    for i, c in celdas.items():
        if not (i.startswith('t_') and c['padre'] == '1'):
            continue
        nombre = nombre_de[i] = c['v']
        columnas = collections.OrderedDict()
        for fila in sorted(hijos[i], key=lambda k: celdas[k]['y']):
            partes = textos(fila)
            marcas = []
            if partes and re.fullmatch(r'(PK|FK|PK FK)', partes[0]):
                marcas = partes.pop(0).split()
            if len(partes) < 2:
                raise SystemExit(f'No se pudo leer una fila de la tabla {nombre}: {partes}')
            columna, definicion = partes[0], ' '.join(partes[1:]).split()
            tipo, extra = definicion[0], definicion[1:]
            if columna in columnas:
                errores.append(f'dibujo: la columna {nombre}.{columna} aparece dos veces')
            columnas[columna] = dict(tipo=tipo, pk='PK' in marcas, fk='FK' in marcas,
                                     nn='NN' in extra or 'PK' in marcas, uq='UQ' in extra, gen='GEN' in extra)
        tablas[nombre] = columnas

    def tabla(i):
        """Tabla de un extremo de flecha: la flecha puede estar pegada a la tabla o a una de sus filas."""
        while i in celdas and i not in nombre_de:
            i = celdas[i]['padre']
        return nombre_de.get(i)

    llaves = collections.Counter()
    for i, c in celdas.items():
        if c['arista']:
            if tabla(c['origen']) and tabla(c['destino']):
                llaves[(tabla(c['origen']), tabla(c['destino']))] += 1
            else:
                errores.append(f'dibujo: flecha {i} sin tabla en un extremo (no está pegada)')
    return tablas, llaves, errores


def consulta(sql):
    r = subprocess.run(['psql', '-XAtq', '-F', '\t', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                       check=True, capture_output=True, text=True)
    return [linea.split('\t') for linea in r.stdout.splitlines() if linea]


ESQUEMAS = "n.nspname NOT IN ('pg_catalog', 'information_schema', 'public') AND n.nspname NOT LIKE 'pg\\_%'"


def leer_base():
    tablas = collections.defaultdict(collections.OrderedDict)
    for tabla, col, tipo, nn, gen, pk, uq, fk in consulta(f"""
        SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, a.attgenerated <> '',
               EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'p' AND a.attnum = ANY (k.conkey)),
               EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'u' AND k.conkey = ARRAY[a.attnum]),
               EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype = 'f' AND a.attnum = ANY (k.conkey))
          FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
         WHERE c.relkind = 'r' AND {ESQUEMAS} ORDER BY c.relname, a.attnum"""):
        tablas[tabla][col] = dict(tipo=tipo, nn=nn == 't', gen=gen == 't', pk=pk == 't', uq=uq == 't', fk=fk == 't')
    llaves = collections.Counter((a, b) for a, b in consulta(f"""
        SELECT c.relname, r.relname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_class r ON r.oid = k.confrelid JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE k.contype = 'f' AND {ESQUEMAS}"""))
    sin_indice = consulta(f"""
        SELECT c.relname, k.conname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE k.contype = 'f' AND {ESQUEMAS}
           AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = k.conrelid AND i.indpred IS NULL
                            AND i.indkey[0] = k.conkey[1])""")
    return tablas, llaves, sin_indice


def tipo_base(t):
    t = t.upper().replace(' ', '')
    for largo, corto in (('CHARACTERVARYING', 'VARCHAR'), ('CHARACTER', 'CHAR'), ('TIMESTAMPWITHOUTTIMEZONE', 'TIMESTAMP'),
                         ('TIMEWITHOUTTIMEZONE', 'TIME')):
        t = t.replace(largo, corto)
    return 'INTEGER' if t == 'SERIAL' else t


def main():
    modelo, fk_modelo, errores = leer_diagrama()
    base, fk_base, sin_indice = leer_base()
    errores += [f'falta la tabla {t}' for t in sorted(set(modelo) - set(base))]
    errores += [f'tabla que no está en el diagrama: {t}' for t in sorted(set(base) - set(modelo))]
    aceptadas = []
    for t in sorted(set(modelo) & set(base)):
        m, b = modelo[t], base[t]
        errores += [f'{t}: falta la columna {c}' for c in m if c not in b]
        errores += [f'{t}: columna que no está en el diagrama: {c}' for c in b if c not in m]
        for c in (c for c in m if c in b):
            x, y = m[c], b[c]
            declarado = (t, c, f'TIPO {tipo_base(y["tipo"])}')
            if tipo_base(x['tipo']) != tipo_base(y['tipo']) and declarado in DESVIACIONES:
                aceptadas.append(f'{t}.{c} es {tipo_base(y["tipo"])}: {DESVIACIONES[declarado]}')
            elif tipo_base(x['tipo']) != tipo_base(y['tipo']):
                errores.append(f'{t}.{c}: tipo {y["tipo"]}, el diagrama dice {x["tipo"]}')
            for clave, etiqueta in (('nn', 'NOT NULL'), ('pk', 'PK'), ('fk', 'FK'), ('gen', 'GENERADA')):
                if x[clave] != y[clave]:
                    errores.append(f'{t}.{c}: {etiqueta} = {y[clave]}, el diagrama dice {x[clave]}')
            if x['uq'] and not y['uq']:
                if (t, c, 'UNIQUE') in DESVIACIONES:
                    aceptadas.append(f'{t}.{c} sin UNIQUE: {DESVIACIONES[(t, c, "UNIQUE")]}')
                else:
                    errores.append(f'{t}.{c}: falta UNIQUE')
    for par in sorted(set(fk_modelo) | set(fk_base)):
        if fk_modelo[par] != fk_base[par]:
            errores.append(f'llaves {par[0]} -> {par[1]}: hay {fk_base[par]}, el diagrama dibuja {fk_modelo[par]}')
    errores += [f'{t}: la llave {k} no tiene índice' for t, k in sin_indice]

    print(f'Diagrama: {len(modelo)} tablas, {sum(map(len, modelo.values()))} columnas, {sum(fk_modelo.values())} llaves foráneas')
    print(f'Base:     {len(base)} tablas, {sum(map(len, base.values()))} columnas, {sum(fk_base.values())} llaves foráneas')
    for a in aceptadas:
        print(f'  desviación declarada: {a}')
    if errores:
        print('DIFERENCIAS:\n  ' + '\n  '.join(errores))
        sys.exit(1)
    print('La base coincide con el diagrama v15.')


if __name__ == '__main__':
    main()

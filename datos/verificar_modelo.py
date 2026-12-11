#!/usr/bin/env python3
"""Compara la base instalada contra la página relacional de modelo/IMSS_relacional_v20.drawio.

Revisa: tablas, columnas, tipos, NOT NULL, llave primaria, columnas generadas, UNIQUE de una columna, columnas con
CHECK (CK), UNIQUE de varias columnas (U1, U2…), UNIQUE parciales o con expresión (UQ*), exclusiones (EX), llaves
foráneas (tabla origen -> tabla destino), la cardinalidad de cada flecha (sus marcadores y su texto «padre : hija»
según la FK sea o no NOT NULL y única) y que toda llave foránea tenga índice.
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
DIAGRAMA = os.path.join(RAIZ, 'modelo', 'IMSS_relacional_v20.drawio')

# Diferencias aceptadas a propósito (documentadas en docs/arquitectura.md)
DESVIACIONES = {}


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
            origen=c.get('source'), destino=c.get('target'), arista=c.get('edge') == '1', estilo=c.get('style') or '',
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
                                     nn='NN' in extra or 'PK' in marcas, uq='UQ' in extra, gen='GEN' in extra,
                                     ck='CK' in extra, uq_parcial='UQ*' in extra, ex='EX' in extra,
                                     grupos=[x for x in extra if re.fullmatch(r'U\d+', x)])
        tablas[nombre] = columnas

    def tabla(i):
        """Tabla de un extremo de flecha: la flecha puede estar pegada a la tabla o a una de sus filas."""
        while i in celdas and i not in nombre_de:
            i = celdas[i]['padre']
        return nombre_de.get(i)

    llaves, cardinal = collections.Counter(), collections.Counter()
    for i, c in celdas.items():
        if c['arista']:
            if tabla(c['origen']) and tabla(c['destino']):
                llaves[(tabla(c['origen']), tabla(c['destino']))] += 1
                estilo = dict(x.split('=', 1) for x in c['estilo'].split(';') if '=' in x)
                cardinal[(tabla(c['origen']), tabla(c['destino']), estilo.get('startArrow'), estilo.get('endArrow'), c['v'])] += 1
            else:
                errores.append(f'dibujo: flecha {i} sin tabla en un extremo (no está pegada)')
    return tablas, llaves, cardinal, errores


def consulta(sql):
    r = subprocess.run(['psql', '-XAtq', '-F', '\t', '-v', 'ON_ERROR_STOP=1', '-c', sql],
                       check=True, capture_output=True, text=True, encoding='utf-8')
    return [linea.split('\t') for linea in r.stdout.splitlines() if linea]


ESQUEMAS = "n.nspname = 'public'"                     # el modelo entero va en un solo esquema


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
        tablas[tabla][col] = dict(tipo=tipo, nn=nn == 't', gen=gen == 't', pk=pk == 't', uq=uq == 't', fk=fk == 't',
                                  ck=False, uq_parcial=False, ex=False)
    llaves = collections.Counter((a, b) for a, b in consulta(f"""
        SELECT c.relname, r.relname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_class r ON r.oid = k.confrelid JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE k.contype = 'f' AND {ESQUEMAS}"""))
    # cardinalidad de cada FK como la dibuja el diagrama: en la tabla padre, 1 si la columna es NOT NULL y 0..1 si no;
    # en la hija, 0..1 si la columna es única y 0..N si no
    cardinal = collections.Counter((a, b, 'ERzeroToOne' if uni == 't' else 'ERzeroToMany',
                                    'ERmandOne' if nn == 't' else 'ERzeroToOne',
                                    ('1' if nn == 't' else '0..1') + ' : ' + ('0..1' if uni == 't' else '0..N'))
                                   for a, b, nn, uni in consulta(f"""
        SELECT c.relname, r.relname,
               (SELECT bool_and(a.attnotnull) FROM pg_attribute a WHERE a.attrelid = k.conrelid AND a.attnum = ANY (k.conkey)),
               EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = k.conrelid AND i.indisunique AND i.indpred IS NULL
                          AND i.indnatts = cardinality(k.conkey) AND i.indkey::int2[] <@ k.conkey)
          FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid JOIN pg_class r ON r.oid = k.confrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE k.contype = 'f' AND {ESQUEMAS}"""))
    sin_indice = consulta(f"""
        SELECT c.relname, k.conname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace
         WHERE k.contype = 'f' AND {ESQUEMAS}
           AND NOT EXISTS (SELECT 1 FROM pg_index i WHERE i.indrelid = k.conrelid AND i.indpred IS NULL
                            AND i.indkey[0] = k.conkey[1])""")
    # columnas en un CHECK; UNIQUE de varias columnas; UNIQUE parciales o con expresión; exclusiones
    for tabla, col in consulta(f"""
        SELECT DISTINCT c.relname, a.attname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = ANY (k.conkey)
         WHERE k.contype = 'c' AND {ESQUEMAS}"""):
        tablas[tabla][col]['ck'] = True
    compuestos = collections.defaultdict(set)
    for tabla, cols in consulta(f"""
        SELECT c.relname, string_agg(a.attname, ',' ORDER BY a.attname)
          FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum = ANY (i.indkey)
         WHERE i.indisunique AND NOT i.indisprimary AND i.indpred IS NULL AND i.indexprs IS NULL AND i.indnatts > 1
           AND {ESQUEMAS} GROUP BY c.relname, i.indexrelid"""):
        compuestos[tabla].add(frozenset(cols.split(',')))
    for tabla, col, texto in consulta(f"""
        SELECT c.relname, a.attname, coalesce(pg_get_expr(i.indexprs, i.indrelid), '')
          FROM pg_index i JOIN pg_class c ON c.oid = i.indrelid JOIN pg_namespace n ON n.oid = c.relnamespace
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
         WHERE i.indisunique AND (i.indpred IS NOT NULL OR i.indexprs IS NOT NULL) AND {ESQUEMAS}
           AND (a.attnum = ANY (i.indkey) OR pg_get_expr(i.indexprs, i.indrelid) ~ ('\\m' || a.attname || '\\M'))"""):
        tablas[tabla][col]['uq_parcial'] = True
    for tabla, col in consulta(f"""
        SELECT DISTINCT c.relname, a.attname FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid
          JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0
         WHERE k.contype = 'x' AND {ESQUEMAS} AND pg_get_constraintdef(k.oid) ~ ('\\m' || a.attname || '\\M')"""):
        tablas[tabla][col]['ex'] = True
    return tablas, llaves, cardinal, sin_indice, compuestos


def tipo_base(t):
    t = t.upper().replace(' ', '')
    for largo, corto in (('CHARACTERVARYING', 'VARCHAR'), ('CHARACTER', 'CHAR'), ('TIMESTAMPWITHOUTTIMEZONE', 'TIMESTAMP'),
                         ('TIMEWITHOUTTIMEZONE', 'TIME')):
        t = t.replace(largo, corto)
    return 'INTEGER' if t == 'SERIAL' else t


def main():
    modelo, fk_modelo, card_modelo, errores = leer_diagrama()
    base, fk_base, card_base, sin_indice, compuestos = leer_base()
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
            for clave, etiqueta in (('nn', 'NOT NULL'), ('pk', 'PK'), ('fk', 'FK'), ('gen', 'GENERADA'), ('ck', 'CHECK (CK)'),
                                    ('uq_parcial', 'UNIQUE parcial o con expresión (UQ*)'), ('ex', 'exclusión (EX)')):
                if x[clave] != y[clave]:
                    errores.append(f'{t}.{c}: {etiqueta} = {y[clave]}, el diagrama dice {x[clave]}')
            if y['uq'] and not x['uq']:
                errores.append(f'{t}.{c}: es UNIQUE, el diagrama no lo marca (UQ)')
            if x['uq'] and not y['uq']:
                if (t, c, 'UNIQUE') in DESVIACIONES:
                    aceptadas.append(f'{t}.{c} sin UNIQUE: {DESVIACIONES[(t, c, "UNIQUE")]}')
                else:
                    errores.append(f'{t}.{c}: falta UNIQUE')
        grupos = collections.defaultdict(set)
        for c, x in m.items():
            for g in x['grupos']:
                grupos[g].add(c)
        dibujados = {frozenset(v) for v in grupos.values()}
        errores += [f'{t}: UNIQUE ({", ".join(sorted(g))}) en la base, el diagrama no lo marca (U1, U2…)'
                    for g in compuestos[t] - dibujados]
        errores += [f'{t}: el diagrama marca UNIQUE ({", ".join(sorted(g))}) y la base no lo tiene'
                    for g in dibujados - compuestos[t]]
    for par in sorted(set(fk_modelo) | set(fk_base)):
        if fk_modelo[par] != fk_base[par]:
            errores.append(f'llaves {par[0]} -> {par[1]}: hay {fk_base[par]}, el diagrama dibuja {fk_modelo[par]}')
    for par in sorted({c[:2] for c in set(card_modelo) | set(card_base)}):
        if fk_modelo[par] == fk_base[par] and (any(card_modelo[c] != card_base[c] for c in set(card_modelo) | set(card_base) if c[:2] == par)):
            errores.append(f'cardinalidad {par[0]} -> {par[1]}: la base da {sorted(x[2:] for x in card_base.elements() if x[:2] == par)}, '
                           f'el diagrama dibuja {sorted(x[2:] for x in card_modelo.elements() if x[:2] == par)}')
    errores += [f'{t}: la llave {k} no tiene índice' for t, k in sin_indice]

    print(f'Diagrama: {len(modelo)} tablas, {sum(map(len, modelo.values()))} columnas, {sum(fk_modelo.values())} llaves foráneas')
    print(f'Base:     {len(base)} tablas, {sum(map(len, base.values()))} columnas, {sum(fk_base.values())} llaves foráneas')
    for a in aceptadas:
        print(f'  desviación declarada: {a}')
    if errores:
        print('DIFERENCIAS:\n  ' + '\n  '.join(errores))
        sys.exit(1)
    print('La base coincide con el diagrama v20.')


if __name__ == '__main__':
    main()

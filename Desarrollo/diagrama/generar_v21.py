#!/usr/bin/env python3
"""Diagrama relacional final (v21): se lee de la base ya instalada (40 tablas) y se dibuja con el formato del v20.

Mismo acomodo de módulos que el v20 (Afiliación y Organización arriba; Derechohabiencia, Consulta, Personal y
Laboratorio en medio; Expediente, Farmacia, Incapacidades y Hospitalización abajo). Cambios: signos_vitales pasa a
Consulta, Expediente queda con expediente y nota_medica, y Laboratorio incluye estudio_laboratorio y estudio_gabinete.
Las líneas son ortogonales, de color por módulo, y se trazan con puntos fijos por carriles separados.

Uso:  PGHOST=127.0.0.1 PGPORT=5433 PGUSER=imss PGPASSWORD=imss PGDATABASE=imss nice python3 Desarrollo/diagrama/generar_v21.py
"""
import heapq
import json
import os
import re
import subprocess
from collections import defaultdict
from html import escape

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, 'IMSS_relacional_v21.drawio')

MODULOS = {  # clave: (título, color de fondo, color de línea, columnas de tablas)
    'afiliacion': ('Afiliación', '#FFF2CC', '#C79100', [['patron', 'modalidad'], ['registro_patronal', 'afiliacion']]),
    'organizacion': ('Organización y unidades médicas', '#E1FBFC', '#00838F', [
        ['subdelegacion', 'organo_desconcentrado'], ['unidad_medica', 'tipo_unidad_medica'],
        ['area_unidad', 'area_medica'], ['consultorio']]),
    'personal': ('Personal', '#D4F1F0', '#1565C0', [['empleado', 'especialidad']]),
    'derechohabiencia': ('Derechohabiencia', '#E1D5E7', '#8E24AA', [['beneficiario', 'adscripcion'], ['derechohabiente']]),
    'consulta': ('Consulta y urgencias', '#F8CECC', '#D32F2F', [['cita', 'triage', 'signos_vitales']]),
    'expediente': ('Expediente clínico', '#E8F0D8', '#607D8B', [['expediente'], ['nota_medica']]),
    'laboratorio': ('Laboratorio y gabinete', '#FFE6CC', '#EF6C00', [
        ['solicitud_estudio', 'detalle_solicitud'], ['estudio', 'estudio_laboratorio', 'estudio_gabinete'],
        ['detalle_estudio', 'parametro', 'resultado']]),
    'farmacia': ('Farmacia', '#D5E8D4', '#2E7D32', [['medicamento', 'farmacia'], ['receta', 'detalle_receta', 'surtido']]),
    'incapacidad': ('Incapacidades', '#EDE5D3', '#795548', [['incapacidad']]),
    'hospitalizacion': ('Hospitalización', '#FADBE7', '#E91E63', [['ingreso', 'egreso'], ['medico_trata', 'asigna', 'cama']]),
}
FILAS = [['afiliacion', 'organizacion'],
         ['derechohabiencia', 'consulta', 'personal', 'laboratorio'],
         ['expediente', 'farmacia', 'incapacidad', 'hospitalizacion']]
MOD_DE = {t: m for m, v in MODULOS.items() for col in v[3] for t in col}

TITULO, FILA, W_K, W_N, W_T = 40, 20, 50, 175, 185
ANCHO = W_K + W_N + W_T
ENTRE_COLUMNAS, ENTRE_MODULOS, ENTRE_FILAS, MARGEN, ENTRE_TABLAS, BANDA = 240, 300, 340, 80, 130, 100
G = 10                                           # rejilla del ruteo (px)

# --------------------------------------------------------------------------------------------- lectura de la base
CONSULTA = """
SELECT json_agg(t) FROM (
 SELECT c.relname AS tabla,
  (SELECT json_agg(json_build_object('n', a.attname, 't', format_type(a.atttypid, a.atttypmod), 'nn', a.attnotnull,
          'gen', a.attgenerated <> '', 'ser', coalesce(pg_get_expr(d.adbin, d.adrelid) LIKE 'nextval%', false)) ORDER BY a.attnum)
     FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
    WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped) AS cols,
  (SELECT json_agg(json_build_object('tipo', k.contype, 'nombre', k.conname, 'def', pg_get_constraintdef(k.oid),
     'cols', (SELECT json_agg(a.attname ORDER BY u.o) FROM unnest(k.conkey) WITH ORDINALITY u(num,o)
                JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = u.num),
     'ref', CASE WHEN k.contype = 'f' THEN k.confrelid::regclass::text END,
     'refcols', (SELECT json_agg(a.attname ORDER BY u.o) FROM unnest(k.confkey) WITH ORDINALITY u(num,o)
                JOIN pg_attribute a ON a.attrelid = k.confrelid AND a.attnum = u.num)) ORDER BY k.conname)
     FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype IN ('p','u','f','c','x')) AS llaves,
  (SELECT json_agg(json_build_object('nombre', i.indexrelid::regclass::text, 'def', pg_get_indexdef(i.indexrelid),
     'parcial', i.indpred IS NOT NULL, 'expr', i.indexprs IS NOT NULL,
     'cols', (SELECT json_agg(a.attname) FROM unnest(i.indkey::int[]) u(num) JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = u.num)))
     FROM pg_index i WHERE i.indrelid = c.oid AND i.indisunique AND NOT i.indisprimary
       AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = i.indexrelid)) AS indices
 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace WHERE c.relkind = 'r' AND n.nspname = 'public' ORDER BY 1) t;
"""


def leer():
    sal = subprocess.run(['psql', '-XAtq', '-v', 'ON_ERROR_STOP=1', '-c', CONSULTA], check=True,
                         capture_output=True, text=True).stdout
    T = {}
    for t in json.loads(sal):
        T[t['tabla']] = dict(cols=t['cols'], llaves=t['llaves'] or [], indices=t['indices'] or [])
    return T


def tipo_corto(c):
    t = c['t']
    if c['ser'] and t == 'integer':
        return 'SERIAL'
    for a, b in (('character varying', 'VARCHAR'), ('character', 'CHAR'), (' without time zone', ''),
                 (' with time zone', 'TZ'), ('integer', 'INTEGER')):
        t = t.replace(a, b)
    return t.upper()


def preparar(T):
    """Marcas por columna: PK, FK, NN, UQ, Un (UNIQUE de varias columnas), UQ* (índice parcial o de expresión), EX, CK, GEN."""
    for t, d in T.items():
        marcas = defaultdict(list)
        pk = next((k['cols'] for k in d['llaves'] if k['tipo'] == 'p'), [])
        d['pk'] = pk
        d['fks'] = [k for k in d['llaves'] if k['tipo'] == 'f']
        en_fk = {c for k in d['fks'] for c in k['cols']}
        grupo = 0
        for k in d['llaves']:
            if k['tipo'] == 'u':
                if len(k['cols']) == 1:
                    marcas[k['cols'][0]].append('UQ')
                else:
                    grupo += 1
                    for c in k['cols']:
                        marcas[c].append(f'U{grupo}')
            elif k['tipo'] == 'x':
                for c in [c['n'] for c in d['cols'] if re.search(rf'\b{c["n"]}\b', k['def'])]:
                    if 'EX' not in marcas[c]:          # también las columnas que van dentro de una expresión
                        marcas[c].append('EX')
            elif k['tipo'] == 'c':
                for c in d['cols']:
                    if re.search(rf'\b{c["n"]}\b', k['def']) and 'CK' not in marcas[c['n']]:
                        marcas[c['n']].append('CK')
        for i in d['indices']:
            clave = i['def'].split(' USING ', 1)[1].split(' WHERE ')[0]   # la llave del índice, sin la condición
            for c in d['cols']:
                if re.search(rf'\b{c["n"]}\b', clave):
                    marcas[c['n']].append('UQ*')
        for c in d['cols']:
            c['marcas'] = marcas[c['n']]
            c['pk'] = c['n'] in pk
            c['fk'] = c['n'] in en_fk
            c['llave'] = ' '.join(x for x, v in (('PK', c['pk']), ('FK', c['fk'])) if v)
            extra = []
            if c['nn'] and not c['pk']:
                extra.append('NN')
            if 'UQ' in c['marcas']:
                extra.append('UQ')
            if c['gen']:
                extra.append('GEN')
            extra += [m for m in c['marcas'] if m != 'UQ']
            c['texto'] = tipo_corto(c) + ('  ' + ' '.join(extra) if extra else '')
    return T


# --------------------------------------------------------------------------------------------- acomodo
class Lienzo:
    def __init__(self, T):
        self.T, self.pos, self.cajas = T, {}, {}
        y = 0
        for fila in FILAS:
            x, alto = 0, 0
            for m in fila:
                w, h = self.modulo(m, x, y)
                self.cajas[m] = (x, y, w, h)
                x += w + ENTRE_MODULOS
                alto = max(alto, h)
            y += alto + ENTRE_FILAS

    def modulo(self, m, x0, y0):
        x, alto = x0 + MARGEN, 0
        for col in MODULOS[m][3]:
            y = y0 + BANDA
            for t in col:
                h = TITULO + FILA * len(self.T[t]['cols'])
                self.pos[t] = (x, y, ANCHO, h)
                y += h + ENTRE_TABLAS
            alto = max(alto, y - ENTRE_TABLAS - y0 + MARGEN)
            x += ANCHO + ENTRE_COLUMNAS
        return x - ENTRE_COLUMNAS - x0 + MARGEN, alto


# --------------------------------------------------------------------------------------------- ruteo ortogonal
class Ruteo:
    """A* sobre rejilla de 10 px. Las tablas (con 20 px de holgura) y las bandas de título de los módulos estorban; las
    líneas ya trazadas no pueden compartir carril (≤ 10 px) y se penaliza estar a 20-30 px; cruzar una perpendicular
    cuesta poco. Las líneas que salen o llegan a la misma fila comparten el tramo recto (un «bus») con el codo a
    distinta distancia."""

    def __init__(self, L):
        self.L = L
        xs = [x + w for x, y, w, h in L.cajas.values()]
        ys = [y + h for x, y, w, h in L.cajas.values()]
        self.x0, self.y0 = -400, -60
        self.nx, self.ny = (max(xs) + 400 - self.x0) // G + 1, (max(ys) + 300 - self.y0) // G + 1
        self.bloq = set()
        for x, y, w, h in L.pos.values():
            self.rect(x - 2 * G, y - 2 * G, x + w + 2 * G, y + h + 2 * G)
        for m, (x, y, w, h) in L.cajas.items():
            self.rect(x, y, x + w, y + BANDA - 40)
        self.borde = {'h': set(), 'v': set()}    # celdas a 10 px de un borde de módulo: no conviene correr sobre ellas
        for x, y, w, h in L.cajas.values():
            for k in (-1, 0, 1):
                for cx in range(self.c(x, self.x0) - 1, self.c(x + w, self.x0) + 2):
                    self.borde['h'] |= {(cx, self.c(y, self.y0) + k), (cx, self.c(y + h, self.y0) + k)}
                for cy in range(self.c(y, self.y0) - 1, self.c(y + h, self.y0) + 2):
                    self.borde['v'] |= {(self.c(x, self.x0) + k, cy), (self.c(x + w, self.x0) + k, cy)}
        self.occ = defaultdict(list)             # celda -> [(dir, dueño)]
        self.ancla = defaultdict(int)            # (tabla, fila, lado) -> líneas que ya salen ahí

    def rect(self, xa, ya, xb, yb):
        for cx in range(self.c(xa, self.x0) + 1, self.c(xb, self.x0)):
            for cy in range(self.c(ya, self.y0) + 1, self.c(yb, self.y0)):
                self.bloq.add((cx, cy))

    @staticmethod
    def c(v, o):
        return int(round((v - o) / G))

    def penal(self, cell, d, dueño):
        """None si está prohibido; si no, costo extra de ocupar la celda en la dirección d."""
        if cell in self.bloq or not (0 <= cell[0] < self.nx and 0 <= cell[1] < self.ny):
            return None
        extra = 14 if cell in self.borde[d] else 0
        for dd, du in self.occ.get(cell, ()):
            if du == dueño:
                continue
            if dd == d:
                return None
            extra += 8
        for k, w in ((1, None), (2, 12), (3, 4)):
            for s in (-k, k):
                n = (cell[0], cell[1] + s) if d == 'h' else (cell[0] + s, cell[1])
                for dd, du in self.occ.get(n, ()):
                    if dd == d and du != dueño:
                        if w is None:
                            return None
                        extra += w
        return extra

    def buscar(self, a, b, dueño, ventana):
        (ax, ay), (bx, by) = a, b
        cx0, cx1 = min(ax, bx) - ventana, max(ax, bx) + ventana
        cy0, cy1 = min(ay, by) - ventana, max(ay, by) + ventana
        mejor = {(a, 'n'): 0}
        previo = {}
        cola = [(abs(ax - bx) + abs(ay - by), 0, a, 'n')]
        while cola:
            _, g, cur, d = heapq.heappop(cola)
            if cur == b:
                ruta = [cur]
                k = (cur, d)
                while k in previo:
                    k = previo[k]
                    ruta.append(k[0])
                return ruta[::-1], g
            if g > mejor.get((cur, d), 1e18):
                continue
            for dx, dy, nd in ((1, 0, 'h'), (-1, 0, 'h'), (0, 1, 'v'), (0, -1, 'v')):
                n = (cur[0] + dx, cur[1] + dy)
                if not (cx0 <= n[0] <= cx1 and cy0 <= n[1] <= cy1):
                    continue
                p = 0 if n == b else self.penal(n, nd, dueño)
                if p is None:
                    continue
                costo = g + 1 + p + (0 if d in ('n', nd) else 16)
                if costo < mejor.get((n, nd), 1e18):
                    mejor[(n, nd)] = costo
                    previo[(n, nd)] = (cur, d)
                    heapq.heappush(cola, (costo + abs(n[0] - bx) + abs(n[1] - by), costo, n, nd))
        return None

    def marcar(self, puntos, dueño):
        for (x1, y1), (x2, y2) in zip(puntos, puntos[1:]):
            c1, c2 = (self.c(x1, self.x0), self.c(y1, self.y0)), (self.c(x2, self.x0), self.c(y2, self.y0))
            d = 'h' if c1[1] == c2[1] else 'v'
            for k in range(min(c1[0], c2[0]), max(c1[0], c2[0]) + 1) if d == 'h' else range(min(c1[1], c2[1]), max(c1[1], c2[1]) + 1):
                cell = (k, c1[1]) if d == 'h' else (c1[0], k)
                if (d, dueño) not in self.occ[cell]:
                    self.occ[cell].append((d, dueño))

    def enrutar(self, e):
        L, T = self.L, self.L.T
        (ax, ay, aw, _), (bx, by, bw, _) = L.pos[e['t']], L.pos[e['d']]
        ya = ay + TITULO + FILA * e['i'] + FILA // 2
        yb = by + TITULO + FILA * e['j'] + FILA // 2
        mejor = None
        for ls in (1, 0):
            for lt in (0, 1):
                ka, kb = self.ancla[(e['t'], e['i'], ls)], self.ancla[(e['d'], e['j'], lt)]
                sa, sb = 40 + 20 * ka, 40 + 20 * kb
                xs = ax + aw if ls else ax
                xt = bx + bw if lt else bx
                ta = (xs + sa if ls else xs - sa, ya)
                tb = (xt + sb if lt else xt - sb, yb)
                dueño_a, dueño_b = ('a', e['t'], e['i'], ls), ('a', e['d'], e['j'], lt)
                tramo_a, tramo_b = [(xs, ya), ta], [tb, (xt, yb)]
                for ventana in (60, 200, 100000):
                    r = self.buscar((self.c(ta[0], self.x0), self.c(ta[1], self.y0)),
                                    (self.c(tb[0], self.x0), self.c(tb[1], self.y0)), e['id'], ventana)
                    if r:
                        break
                if not r:
                    continue
                ruta, costo = r
                if mejor is None or costo + ka + kb < mejor[0]:
                    pts = [(self.x0 + cx * G, self.y0 + cy * G) for cx, cy in ruta]
                    mejor = (costo + ka + kb, ls, lt, tramo_a, tramo_b, pts, dueño_a, dueño_b)
        if mejor is None:
            raise SystemExit(f"sin camino para {e['id']}")
        _, ls, lt, tramo_a, tramo_b, pts, dueño_a, dueño_b = mejor
        # esquinas de la ruta
        esq = [pts[0]]
        for p, q, r in zip(pts, pts[1:], pts[2:]):
            if (p[0] == q[0]) != (q[0] == r[0]) or (p[1] == q[1]) != (q[1] == r[1]):
                esq.append(q)
        esq.append(pts[-1])
        self.marcar(tramo_a, dueño_a)
        self.marcar(tramo_b, dueño_b)
        self.marcar(esq, e['id'])
        self.ancla[(e['t'], e['i'], ls)] += 1
        self.ancla[(e['d'], e['j'], lt)] += 1
        e.update(ls=ls, lt=lt, puntos=esq, completo=[tramo_a[0]] + esq + [tramo_b[1]])


def aristas(T):
    sal = []
    for t, d in T.items():
        nombres = [c['n'] for c in d['cols']]
        for k in d['fks']:
            col = k['cols'][0]
            i = nombres.index(col)
            dest = T[k['ref']]
            j = next(n for n, c in enumerate(dest['cols']) if c['pk'])
            c = d['cols'][i]
            unica = 'UQ' in c['marcas'] or (c['pk'] and len(d['pk']) == 1)
            oblig = c['nn']
            sal.append(dict(id=f'fk_{t}__{col}', t=t, col=col, d=k['ref'], i=i, j=j, unica=unica, oblig=oblig,
                            rotulo=f"{'1' if oblig else '0..1'} : {'0..1' if unica else '0..N'}"))
    return sal


def posicion_rotulo(completo):
    """Parámetro x (-1..1) de draw.io: el rótulo va en la mitad del tramo más largo."""
    seg = [(abs(q[0] - p[0]) + abs(q[1] - p[1]), p, q) for p, q in zip(completo, completo[1:])]
    total = sum(s[0] for s in seg) or 1
    acum, mejor = 0, (-1, 0)
    for s, p, q in seg:
        if s > mejor[0]:
            mejor = (s, acum + s / 2)
        acum += s
    return round(2 * mejor[1] / total - 1, 3)


# --------------------------------------------------------------------------------------------- dibujo
def pagina1(T, L, lineas):
    n_col = sum(len(d['cols']) for d in T.values())
    out = ['<mxfile host="app.diagrams.net" pages="2">',
           '  <diagram name="1. Relacional v21 (módulos)" id="rel-imss-v21">',
           '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
           'pageScale="1" pageWidth="1169" pageHeight="827" math="0" shadow="0">',
           '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />']

    def cel(id_, valor, estilo, x, y, w, h, padre='1'):
        out.append(f'        <mxCell id="{id_}" parent="{padre}" style="{estilo}" value="{escape(valor)}" vertex="1">'
                   f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" /></mxCell>')

    for m, (x, y, w, h) in L.cajas.items():
        titulo, color = MODULOS[m][:2]
        cel(f'mod_{m}', titulo, f'rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={color};strokeColor=#9E9E9E;'
            'strokeWidth=2;verticalAlign=top;align=left;spacingLeft=24;spacingTop=12;fontSize=30;fontStyle=1;'
            'fontColor=#333333;movable=0;resizable=0;rotatable=0;deletable=0;editable=0;locked=1;connectable=0;',
            x, y, w, h)
    cel('titulo', 'IMSS v21 — Diagrama relacional final por módulos',
        'text;html=1;fontSize=44;fontStyle=1;align=left;verticalAlign=middle;', 0, -520, 2400, 80)
    sw = ' · '.join(f'<font color="{v[2]}"><b>━━ {v[0]}</b></font>' for v in MODULOS.values())
    ley = ('<b>Notación</b> (igual que v20)<br>PK = llave primaria (subrayada) · FK = llave foránea · PK FK = la PK '
           'también es FK<br>NN = NOT NULL · UQ = UNIQUE · GEN = columna generada · CK = está en un CHECK · U1, U2… = '
           'forma parte de un UNIQUE de varias columnas · UQ* = UNIQUE parcial o con expresión (índice) · EX = exclusión. '
           'El detalle de cada una, en la página 2<br>'
           '<b>Líneas</b>: una por llave foránea; sale de la fila de la FK y llega a la fila de la llave primaria que '
           'referencia (pegadas a esas filas). Son ortogonales, con carriles separados, y su color es el del módulo de '
           f'la tabla que lleva la FK:<br>{sw}<br>'
           '<b>Cardinalidad</b> (texto sobre la línea, «tabla referenciada : tabla con la FK»): 1 = exactamente una (FK '
           'NOT NULL) · 0..1 = a lo más una · 0..N = cero o muchas. En los extremos, pata de gallo. Una PK que es FK, o '
           'una FK UNIQUE, es 1:1 (0..1 en la hija)<br>'
           '<b>Los módulos solo agrupan el dibujo</b>: en la base todas las tablas van en un solo esquema (<i>public</i>).'
           f'<br><br><b>Resumen</b>: {len(T)} tablas · {n_col} columnas · {len(lineas)} llaves foráneas. Cambios contra v20: '
           'signos_vitales pasa a Consulta (Expediente queda con expediente y nota_medica) y el estudio se divide en '
           'estudio_laboratorio y estudio_gabinete.')
    cel('leyenda', ley, 'rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#666666;align=left;'
        'verticalAlign=top;spacingLeft=16;spacingTop=12;fontSize=16;', 0, -400, 2400, 230)

    for e in lineas:
        ini = 'ERzeroToOne' if e['unica'] else 'ERzeroToMany'
        fin = 'ERmandOne' if e['oblig'] else 'ERzeroToOne'
        color = MODULOS[MOD_DE[e['t']]][2]
        estilo = (f'edgeStyle=orthogonalEdgeStyle;rounded=0;orthogonalLoop=1;jettySize=auto;html=1;strokeColor={color};'
                  f'strokeWidth=2;startArrow={ini};endArrow={fin};startFill=0;endFill=0;startSize=14;endSize=14;'
                  f'exitX={e["ls"]};exitY=0.5;exitDx=0;exitDy=0;entryX={e["lt"]};entryY=0.5;entryDx=0;entryDy=0;'
                  'fontSize=11;fontColor=#333333;labelBackgroundColor=#FFFFFF;')
        pts = ''.join(f'<mxPoint x="{x}" y="{y}" />' for x, y in e['puntos'])
        out.append(f'        <mxCell id="{e["id"]}" edge="1" parent="1" source="r_{e["t"]}_{e["i"]}" '
                   f'target="r_{e["d"]}_{e["j"]}" style="{estilo}" value="{e["rotulo"]}">'
                   f'<mxGeometry x="{posicion_rotulo(e["completo"])}" relative="1" as="geometry">'
                   f'<Array as="points">{pts}</Array></mxGeometry></mxCell>')

    for t, d in T.items():
        x, y, w, h = L.pos[t]
        cel(f't_{t}', t, 'shape=table;startSize=40;container=1;collapsible=0;childLayout=tableLayout;fixedRows=1;'
            'rowLines=0;fontStyle=1;align=center;resizeLast=1;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;'
            'swimlaneFillColor=#FFFFFF;fontSize=14;fontFamily=Arial;', x, y, w, h)
        for i, c in enumerate(d['cols']):
            rid = f'r_{t}_{i}'
            borde = 1 if i == len(d['pk']) - 1 else 0
            cel(rid, '', 'shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor=none;'
                'collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;top=0;left=0;right=0;'
                f'bottom={borde};html=1;strokeColor=#6C8EBF;', 0, TITULO + i * FILA, w, FILA, padre=f't_{t}')
            base = ('shape=partialRectangle;connectable=0;fillColor=none;top=0;left=0;bottom=0;right=0;overflow=hidden;'
                    'whiteSpace=wrap;html=1;fontSize=11;fontFamily=Arial;')
            est = 'fontStyle=5;' if c['pk'] else ('fontStyle=1;' if c['llave'] else '')
            cel(f'{rid}k', c['llave'], base + 'fontStyle=1;align=center;fontColor=#1F4E79;', 0, 0, W_K, FILA, padre=rid)
            cel(f'{rid}n', c['n'], base + 'align=left;spacingLeft=4;' + est, W_K, 0, W_N, FILA, padre=rid)
            cel(f'{rid}t', c['texto'], base + 'align=left;spacingLeft=4;fontColor=#555555;', W_K + W_N, 0, W_T, FILA, padre=rid)
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>']
    return out


def limpia(s):
    s = re.sub(r'::[a-z ]+(\[\])?', '', s)
    return re.sub(r'^(CHECK|UNIQUE|FOREIGN KEY|EXCLUDE)\s*\(\((.*)\)\)$', r'\1 (\2)', s)


def pagina2(T):
    caja = ('rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={};strokeColor=#9E9E9E;align=left;verticalAlign=top;'
            'spacingLeft=18;spacingRight=14;spacingTop=12;fontSize=14;fontFamily=Arial;')
    cajas = [('#FFFFFF', '<b><font style="font-size:20px">Convenciones</font></b><br><br>'
              '• Un solo esquema (<i>public</i>): los módulos solo agrupan el dibujo.<br>'
              '• Este diagrama sale de la base instalada (pg_catalog): tablas, columnas, llaves, UNIQUE, CHECK, exclusiones '
              'y cascadas son las de la base. Las reglas entre filas y tablas las cuidan disparadores (docs/disparadores.md).<br>'
              '• La base no tiene vistas: lo que se calcula (columnas generadas) aparece abajo en cada tabla.', 8)]
    for m, (titulo, color, _, cols) in MODULOS.items():
        partes = []
        for t in [t for col in cols for t in col]:
            d = T[t]
            reglas = []
            for k in d['llaves']:
                if k['tipo'] == 'u':
                    reglas.append('UNIQUE (' + ', '.join(k['cols']) + ')')
                elif k['tipo'] in ('c', 'x'):
                    reglas.append(limpia(k['def']))
                elif k['tipo'] == 'f' and 'ON DELETE CASCADE' in k['def']:
                    reglas.append(f'{k["cols"][0]} → {k["ref"]}: ON DELETE CASCADE')
            reglas += [limpia(i['def'].split(' ON public.')[0] + ' ' + i['def'].split(' USING ')[-1]) for i in d['indices']]
            reglas += [f'{c["n"]}: columna generada' for c in d['cols'] if c['gen']]
            if reglas:
                partes.append(f'<b>{t}</b><br>' + '<br>'.join('• ' + escape(r) for r in reglas))
        cajas.append((color, f'<b><font style="font-size:20px">{escape(titulo)}</font></b><br><br>' + '<br>'.join(partes),
                      0))
    out = ['  <diagram name="2. Constraints y checks v21" id="constraints-v21">',
           '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
           'pageScale="1" pageWidth="827" pageHeight="1169" math="0" shadow="0">',
           '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />',
           '        <mxCell id="t2" parent="1" style="text;html=1;fontSize=36;fontStyle=1;align=left;verticalAlign=middle;" '
           'value="IMSS v21 — Restricciones y checks" vertex="1"><mxGeometry y="20" width="1600" height="70" '
           'as="geometry" /></mxCell>']
    alturas = [120, 120, 120]
    for k, (color, html, _) in enumerate(cajas):
        col = alturas.index(min(alturas))
        renglones = sum(max(1, -(-len(re.sub('<[^>]+>', '', seg)) // 105)) for seg in html.split('<br>'))
        h = 40 + renglones * 19
        out.append(f'        <mxCell id="k{k}" parent="1" style="{caja.format(color)}" value="{escape(html)}" vertex="1">'
                   f'<mxGeometry x="{col * 1060}" y="{alturas[col]}" width="1000" height="{h}" as="geometry" /></mxCell>')
        alturas[col] += h + 40
    out += ['      </root>', '    </mxGraphModel>', '  </diagram>']
    return out


def main():
    T = preparar(leer())
    faltan = set(T) ^ set(MOD_DE)
    assert not faltan, f'tablas sin módulo o de más: {faltan}'
    L = Lienzo(T)
    lineas = aristas(T)
    R = Ruteo(L)
    lineas.sort(key=lambda e: abs(L.pos[e['t']][0] - L.pos[e['d']][0]) + abs(L.pos[e['t']][1] - L.pos[e['d']][1]))
    for e in lineas:
        R.enrutar(e)
    lineas.sort(key=lambda e: (e['t'], e['col']))
    out = pagina1(T, L, lineas) + pagina2(T) + ['</mxfile>']
    with open(SALIDA, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    print(f'{len(T)} tablas, {sum(len(d["cols"]) for d in T.values())} columnas, {len(lineas)} líneas → {SALIDA}')


if __name__ == '__main__':
    main()

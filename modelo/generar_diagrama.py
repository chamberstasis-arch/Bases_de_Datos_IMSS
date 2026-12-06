#!/usr/bin/env python3
"""Genera el modelo relacional leyendo el catálogo de la base ya instalada.

Salidas:
  docs/diagramas/IMSS_relacional_por_modulo.drawio  (completo, tablas puente y una página por módulo)
  docs/diagramas/*.png                              (vista previa; requiere rsvg-convert)
  docs/esquema-relacional.md                        (notación textual)

Uso: PGDATABASE=imss python3 modelo/generar_diagrama.py
"""
import json
import os
import shutil
import subprocess
from html import escape

DOCS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'docs')
DIAGRAMAS = os.path.join(DOCS, 'diagramas')

CONSULTA = """
SELECT json_agg(t) FROM (
 SELECT n.nspname AS esquema, c.relname AS tabla, obj_description(c.oid, 'pg_class') AS comentario,
  (SELECT json_agg(json_build_object('nombre', a.attname, 'tipo', format_type(a.atttypid, a.atttypmod),
                                     'notnull', a.attnotnull, 'gen', a.attgenerated <> '') ORDER BY a.attnum)
     FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped) AS columnas,
  (SELECT json_agg(json_build_object('tipo', k.contype,
            'cols', (SELECT json_agg(a.attname ORDER BY u.o) FROM unnest(k.conkey) WITH ORDINALITY u(num, o)
                       JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = u.num),
            'ref', CASE WHEN k.contype = 'f' THEN k.confrelid::regclass::text END,
            'refcols', (SELECT json_agg(a.attname ORDER BY u.o) FROM unnest(k.confkey) WITH ORDINALITY u(num, o)
                       JOIN pg_attribute a ON a.attrelid = k.confrelid AND a.attnum = u.num))
            ORDER BY k.conname)
     FROM pg_constraint k WHERE k.conrelid = c.oid AND k.contype IN ('p', 'u', 'f')) AS llaves
   FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE c.relkind = 'r' AND n.nspname NOT IN ('pg_catalog', 'information_schema', 'public')
  ORDER BY 1, 2) t;
"""

MODULOS = {
    'organizacion': ('Organización y unidades médicas', '#E1FBFC', [
        ['organo_desconcentrado', 'ooad', 'umae'],
        [130, 'subdelegacion', 'tipo_unidad_medica'],
        ['unidad_medica'],
        ['area_medica', 'area_unidad', 'consultorio']]),
    'laboratorio': ('Laboratorio y gabinete', '#FFE6CC', [
        ['solicitud_estudio'], ['detalle_solicitud', 'detalle_laboratorio', 'detalle_gabinete'],
        ['resultado', 'estudio'], ['detalle_estudio', 'parametro', 'bloque']]),
    'afiliacion': ('Afiliación', '#FFF2CC', [['patron'], ['registro_patronal', 'modalidad', 'afiliacion']]),
    'derechohabiencia': ('Derechohabiencia', '#E1D5E7', [
        ['derechohabiente'], ['asegurado', 'beneficiario', 'parentesco'],
        ['registro_beneficiario', 'adscripcion']]),
    'consulta': ('Consulta y urgencias', '#F8CECC', [['cita'], ['urgencia', 'triage']]),
    'farmacia': ('Farmacia', '#D5E8D4', [['farmacia', 'almacena', 'medicamento'], ['receta', 'detalle_receta']]),
    'personal': ('Personal', '#D4F1F0', [['especialidad', 'empleado']]),
    'expediente': ('Expediente clínico', '#E8F0D8', [
        ['expediente', 'alergia_expediente', 'padecimiento_expediente'], ['nota_medica', 'tipo_nota'],
        ['nota_consulta', 'nota_urgencia']]),
    'hospitalizacion': ('Hospitalización', '#FADBE7', [['ingreso', 'egreso'], ['asigna', 'medico_trata', 'cama']]),
    'incapacidad': ('Incapacidades', '#EDE5D3', [['incapacidad'], ['cubre_empleo', 'ramo_seguro', 'tipo_incapacidad']]),
}
FILAS_COMPLETO = [['organizacion', 'laboratorio'],
                  ['afiliacion', 'derechohabiencia', 'consulta', 'farmacia', 'personal'],
                  ['expediente', 'hospitalizacion', 'incapacidad']]
CLASES = {'PUENTE': ('#F4A261', '#C0392B', 3, 'Tabla puente (rombo N:M)'),
          'ASOCIATIVA': ('#FFD966', '#B7950B', 2, 'Entidad asociativa (resuelve un N:M)'),
          'SUBTIPO': ('#FDDCB5', '#9E9E9E', 1, 'Subtipo (generalización)'),
          'MULTIVALUADO': ('#E6E6E6', '#9E9E9E', 1, 'Atributo multivaluado'),
          'ENTIDAD': ('#DCE8F5', '#6C8EBF', 1, 'Entidad')}
ALTO_FILA, ALTO_TITULO, ANCHO_LLAVE = 18, 26, 44


def nombres(columnas):
    return [n for col in columnas for n in col if isinstance(n, str)]


def leer():
    salida = subprocess.run(['psql', '-XAtq', '-v', 'ON_ERROR_STOP=1', '-c', CONSULTA],
                            check=True, capture_output=True, text=True).stdout
    tablas = {}
    for t in json.loads(salida):
        nombre = f"{t['esquema']}.{t['tabla']}"
        llaves = t['llaves'] or []
        pk = next((k['cols'] for k in llaves if k['tipo'] == 'p'), [])
        unicas = [k['cols'] for k in llaves if k['tipo'] in 'pu']
        comentario = t['comentario'] or '[ENTIDAD]'
        clase = comentario[1:comentario.index(']')]
        tablas[nombre] = dict(esquema=t['esquema'], tabla=t['tabla'], clase=clase, comentario=comentario,
                              columnas=t['columnas'], pk=pk, unicas=unicas,
                              fks=[k for k in llaves if k['tipo'] == 'f'])
    return tablas


def tipo_corto(t):
    return (t.replace('character varying', 'varchar').replace('character', 'char')
             .replace(' without time zone', '').replace('integer', 'int').replace('boolean', 'bool'))


def filas_de(t):
    en_fk = {c for f in t['fks'] for c in f['cols']}
    solas = {u[0] for u in t['unicas'] if len(u) == 1}
    out = []
    for c in t['columnas']:
        marcas = []
        if c['nombre'] in t['pk']:
            marcas.append('PK')
        if c['nombre'] in en_fk:
            marcas.append('FK')
        if c['nombre'] in solas and c['nombre'] not in t['pk']:
            marcas.append('U')
        texto = f"{c['nombre']} : {tipo_corto(c['tipo'])}" + ('' if c['notnull'] else ' ?') + (' (derivada)' if c['gen'] else '')
        out.append((c['nombre'], ','.join(marcas), texto))
    return out


class Pagina:
    def __init__(self, nombre, tablas):
        self.nombre, self.tablas = nombre, tablas
        self.cajas = []        # (x, y, w, h, título, relleno)
        self.nodos = {}        # clave -> dict
        self.aristas = []      # (clave_origen, fila_origen, clave_destino, fila_destino, obligatoria, uno_a_uno, compuesta)
        self.textos = []       # (x, y, texto, tamaño)

    def tabla(self, clave, nombre, x, y, externa=False, solo_pk=False):
        t = self.tablas[nombre]
        filas = filas_de(t)
        if externa or solo_pk:
            filas = [f for f in filas if 'PK' in f[1] or any(f[0] in k['refcols'] for o in self.tablas.values()
                                                             for k in o['fks'] if k['ref'] == nombre)]
        titulo = nombre if externa else t['tabla']
        ancho = max(200, ANCHO_LLAVE + int(max([len(f[2]) for f in filas]) * 6.3) + 16, len(titulo) * 8 + 24)
        self.nodos[clave] = dict(nombre=nombre, x=x, y=y, w=ancho, h=ALTO_TITULO + ALTO_FILA * len(filas),
                                 filas=filas, titulo=titulo, clase=t['clase'], externa=externa)
        return self.nodos[clave]

    def modulo(self, esquema, x, y):
        titulo, color, columnas = MODULOS[esquema]
        cx, alto = x + 30, 0
        for col in columnas:
            cy, ancho = y + 60, 0
            for nombre in col:
                if isinstance(nombre, int):          # separador vertical
                    cy += nombre
                    continue
                n = self.tabla(f'{esquema}.{nombre}', f'{esquema}.{nombre}', cx, cy)
                cy += n['h'] + 34
                ancho = max(ancho, n['w'])
            cx += ancho + 80
            alto = max(alto, cy - y)
        w, h = cx - x - 50, alto
        self.cajas.append((x, y, w, h, titulo, color))
        return w, h

    def enlazar(self, origen, fk, destino):
        t = self.tablas[self.nodos[origen]['nombre']]
        col = fk['cols'][0]
        i = next((k for k, f in enumerate(self.nodos[origen]['filas']) if f[0] == col), None)
        j = next((k for k, f in enumerate(self.nodos[destino]['filas']) if f[0] == fk['refcols'][0]), 0)
        obligatoria = all(c['notnull'] for c in t['columnas'] if c['nombre'] in fk['cols'])
        unica = any(set(u) == set(fk['cols']) for u in t['unicas'])
        self.aristas.append((origen, i or 0, destino, j, obligatoria, unica, len(fk['cols']) > 1))

    def leyenda(self, x, y):
        self.textos.append((x, y, 'PK primaria · FK foránea · U única · ? admite nulo · pata de gallo = lado «muchos»', 13))
        for k, (clase, (relleno, borde, grosor, texto)) in enumerate(CLASES.items()):
            self.cajas.append((x + k * 300, y + 24, 22, 16, '', (relleno, borde, grosor)))
            self.textos.append((x + k * 300 + 30, y + 37, texto, 12))


def pagina_completa(tablas):
    p = Pagina('Relacional completo', tablas)
    y = 110
    for fila in FILAS_COMPLETO:
        x, alto = 40, 0
        for esquema in fila:
            w, h = p.modulo(esquema, x, y)
            x += w + 90
            alto = max(alto, h)
        y += alto + 100
    for clave in list(p.nodos):
        for fk in tablas[clave]['fks']:
            p.enlazar(clave, fk, fk['ref'])
    p.textos.append((40, 36, f'IMSS — Modelo relacional v15 · {len(tablas)} tablas', 28))
    p.leyenda(40, 56)
    return p


def pagina_modulo(tablas, esquema):
    titulo, _, columnas = MODULOS[esquema]
    p = Pagina(titulo, tablas)
    columna = {f'{esquema}.{n}': i for i, col in enumerate(columnas) for n in col if isinstance(n, str)}
    usos = {}
    for origen, i in columna.items():
        for fk in tablas[origen]['fks']:
            if fk['ref'] not in columna:
                usos.setdefault(fk['ref'], []).append(i)
    centro = (len(columnas) - 1) / 2
    izquierda = sorted(n for n, v in usos.items() if len(columnas) > 1 and sum(v) / len(v) < centro)
    derecha = sorted(n for n in usos if n not in izquierda)

    def apilar(nombres_ext, x):
        y, ancho = 170, 0
        for nombre in nombres_ext:
            n = p.tabla(nombre, nombre, x, y, externa=True)
            y += n['h'] + 26
            ancho = max(ancho, n['w'])
        return ancho

    ancho_izq = apilar(izquierda, 40)
    x = 40 + (ancho_izq + 120 if izquierda else 0)
    w, _ = p.modulo(esquema, x, 110)
    apilar(derecha, x + w + 120)
    for clave in columna:
        for fk in tablas[clave]['fks']:
            p.enlazar(clave, fk, fk['ref'])
    p.textos.append((40, 36, f'Módulo: {titulo} (en gris punteado, tablas de otros módulos)', 22))
    p.leyenda(40, 56)
    return p


def pagina_puentes(tablas):
    p = Pagina('Tablas puente', tablas)
    p.textos.append((40, 36, 'Dónde están las tablas puente (join tables)', 26))
    p.leyenda(40, 56)
    y = 150
    for grupo, clase in (('Tablas puente puras (llave compuesta)', 'PUENTE'),
                         ('Entidades asociativas (puente con atributos o llave propia)', 'ASOCIATIVA')):
        p.textos.append((40, y, grupo, 20))
        y += 24
        for nombre in sorted(n for n, t in tablas.items() if t['clase'] == clase):
            padres = [f for f in tablas[nombre]['fks']]
            centro = f'{nombre}#c'
            medio = p.tabla(centro, nombre, 460, y)
            medio['titulo'] = nombre
            medio['w'] = max(medio['w'], 330)
            alturas = [40, 40]
            for k, fk in enumerate(padres):
                lado = 0 if k == 0 else 1
                clave = f'{nombre}#{k}'
                n = p.tabla(clave, fk['ref'], 40 if lado == 0 else 920, y + (0 if lado == 0 else alturas[1] - 40),
                            solo_pk=True)
                n['titulo'] = fk['ref']
                n['w'] = 300
                if lado == 1:
                    alturas[1] += n['h'] + 12
                p.enlazar(centro, fk, clave)
            y += max(medio['h'], alturas[1] - 40) + 34
        y += 30
    return p


def lados(a, b):
    """Devuelve (x_salida, x_llegada) normalizadas 0=izquierda, 1=derecha."""
    if b['x'] > a['x'] + a['w']:
        return 1, 0
    if b['x'] + b['w'] < a['x']:
        return 0, 1
    return 0, 0


# ----------------------------------------------------------------------------- draw.io
def a_drawio(paginas):
    out = ['<mxfile host="app.diagrams.net">']
    for np, p in enumerate(paginas):
        out.append(f'<diagram name="{escape(p.nombre)}" id="rel-{np}"><mxGraphModel grid="0" page="0" gridSize="10">'
                   '<root><mxCell id="0"/><mxCell id="1" parent="0"/>')
        for k, (x, y, w, h, titulo, color) in enumerate(p.cajas):
            if isinstance(color, tuple):
                estilo = f'rounded=0;fillColor={color[0]};strokeColor={color[1]};strokeWidth={color[2]};'
            else:
                estilo = (f'rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={color};strokeColor=#9E9E9E;strokeWidth=2;'
                          'verticalAlign=top;align=left;spacingLeft=20;spacingTop=10;fontSize=22;fontStyle=1;'
                          'fontColor=#333333;connectable=0;')
            out.append(f'<mxCell id="b{k}" value="{escape(titulo)}" style="{estilo}" vertex="1" parent="1">'
                       f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
        for k, (x, y, texto, tam) in enumerate(p.textos):
            out.append(f'<mxCell id="x{k}" value="{escape(texto)}" style="text;html=1;align=left;verticalAlign=middle;fontSize={tam};'
                       f'{"fontStyle=1;" if tam >= 18 else ""}" vertex="1" parent="1">'
                       f'<mxGeometry x="{x}" y="{y - tam}" width="{int(len(texto) * tam * 0.62) + 20}" height="{tam + 12}" as="geometry"/></mxCell>')
        ids = {}
        for k, (clave, n) in enumerate(p.nodos.items()):
            tid = ids[clave] = f't{k}'
            relleno, borde, grosor, _ = CLASES[n['clase']]
            if n['externa']:
                relleno, borde, grosor = '#F5F5F5', '#9E9E9E', 1
            out.append(f'<mxCell id="{tid}" value="{escape(n["titulo"])}" style="shape=table;startSize={ALTO_TITULO};container=1;'
                       f'collapsible=0;childLayout=tableLayout;fixedRows=1;rowLines=0;fontStyle=1;align=center;resizeLast=1;'
                       f'fontSize=13;fillColor={relleno};strokeColor={borde};strokeWidth={grosor};swimlaneFillColor=#FFFFFF;'
                       f'{"dashed=1;" if n["externa"] else ""}" vertex="1" parent="1">'
                       f'<mxGeometry x="{n["x"]}" y="{n["y"]}" width="{n["w"]}" height="{n["h"]}" as="geometry"/></mxCell>')
            for i, (_, marca, texto) in enumerate(n['filas']):
                rid = f'{tid}r{i}'
                out.append(f'<mxCell id="{rid}" value="" style="shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;'
                           'fillColor=none;collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;'
                           f'top=0;left=0;right=0;bottom=0;" vertex="1" parent="{tid}">'
                           f'<mxGeometry y="{ALTO_TITULO + i * ALTO_FILA}" width="{n["w"]}" height="{ALTO_FILA}" as="geometry"/></mxCell>')
                for suf, valor, x, w, extra in (('k', marca, 0, ANCHO_LLAVE, 'fontSize=10;fontStyle=1;align=center;'),
                                                ('v', texto, ANCHO_LLAVE, n['w'] - ANCHO_LLAVE,
                                                 'fontSize=11;align=left;spacingLeft=4;' + ('fontStyle=4;' if 'PK' in marca else ''))):
                    out.append(f'<mxCell id="{rid}{suf}" value="{escape(valor)}" style="shape=partialRectangle;connectable=0;fillColor=none;'
                               f'top=0;left=0;bottom=0;right=0;overflow=hidden;{extra}" vertex="1" parent="{rid}">'
                               f'<mxGeometry x="{x}" width="{w}" height="{ALTO_FILA}" as="geometry"/></mxCell>')
        for k, (o, i, d, j, obligatoria, unica, compuesta) in enumerate(p.aristas):
            sx, tx = lados(p.nodos[o], p.nodos[d])
            ini = 'ERzeroToOne' if unica else 'ERzeroToMany'
            fin = 'ERmandOne' if obligatoria else 'ERzeroToOne'
            out.append(f'<mxCell id="e{k}" value="{"compuesta" if compuesta else ""}" style="edgeStyle=orthogonalEdgeStyle;rounded=1;'
                       f'jumpStyle=arc;html=1;startArrow={ini};startFill=0;endArrow={fin};endFill=0;exitX={sx};exitY=0.5;'
                       f'entryX={tx};entryY=0.5;strokeColor=#555555;fontSize=10;" edge="1" parent="1" source="{ids[o]}r{i}" '
                       f'target="{ids[d]}r{j}"><mxGeometry relative="1" as="geometry"/></mxCell>')
        out.append('</root></mxGraphModel></diagram>')
    out.append('</mxfile>')
    return '\n'.join(out)


# ----------------------------------------------------------------------------- SVG (vista previa)
def a_svg(p):
    ancho = max([n['x'] + n['w'] for n in p.nodos.values()] + [c[0] + c[2] for c in p.cajas]
                + [t[0] + int(len(t[2]) * t[3] * 0.58) for t in p.textos]) + 40
    alto = max([n['y'] + n['h'] for n in p.nodos.values()] + [c[1] + c[3] for c in p.cajas]) + 40
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{ancho}" height="{alto}" font-family="DejaVu Sans">',
         '<rect width="100%" height="100%" fill="white"/>']
    for x, y, w, h, titulo, color in p.cajas:
        if isinstance(color, tuple):
            s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color[0]}" stroke="{color[1]}" stroke-width="{color[2]}"/>')
        else:
            s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{color}" stroke="#9E9E9E" stroke-width="2"/>'
                     f'<text x="{x + 20}" y="{y + 34}" font-size="22" font-weight="bold" fill="#333">{escape(titulo)}</text>')
    for x, y, texto, tam in p.textos:
        s.append(f'<text x="{x}" y="{y}" font-size="{tam}" font-weight="{"bold" if tam >= 18 else "normal"}">{escape(texto)}</text>')
    for k, (o, i, d, j, obligatoria, unica, compuesta) in enumerate(p.aristas):
        a, b = p.nodos[o], p.nodos[d]
        sx, tx = lados(a, b)
        x1, y1 = a['x'] + sx * a['w'], a['y'] + ALTO_TITULO + i * ALTO_FILA + 9
        x2, y2 = b['x'] + tx * b['w'], b['y'] + ALTO_TITULO + j * ALTO_FILA + 9
        desv = (list(p.nodos).index(d) % 7) * 6      # un canal por tabla destino
        if sx == 1:
            mx = x2 - 22 - desv
        elif tx == 1:
            mx = x2 + 22 + desv
        else:
            mx = min(x1, x2) - 16 - desv
        uno = -1 if sx == 0 else 1
        s.append(f'<path d="M{x1} {y1} H{mx} V{y2} H{x2}" fill="none" stroke="#666" stroke-width="1.1" opacity="0.8"/>')
        if not unica:
            s.append(f'<path d="M{x1} {y1 - 6} L{x1 + 10 * uno} {y1} L{x1} {y1 + 6}" fill="none" stroke="#333"/>')
        else:
            s.append(f'<path d="M{x1 + 8 * uno} {y1 - 6} v12" stroke="#333"/>')
        fin = -1 if tx == 0 else 1
        s.append(f'<path d="M{x2 + 8 * fin} {y2 - 6} v12" stroke="#333"/>')
        if not obligatoria:
            s.append(f'<circle cx="{x2 + 16 * fin}" cy="{y2}" r="3.5" fill="white" stroke="#333"/>')
    for n in p.nodos.values():
        relleno, borde, grosor, _ = CLASES[n['clase']]
        guion = ''
        if n['externa']:
            relleno, borde, grosor, guion = '#F5F5F5', '#9E9E9E', 1, ' stroke-dasharray="5 3"'
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="white"/>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{ALTO_TITULO}" fill="{relleno}"/>'
                 f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{borde}" stroke-width="{grosor}"{guion}/>'
                 f'<text x="{x + w / 2}" y="{y + 18}" font-size="12.5" font-weight="bold" text-anchor="middle">{escape(n["titulo"])}</text>')
        for i, (_, marca, texto) in enumerate(n['filas']):
            ty = y + ALTO_TITULO + i * ALTO_FILA + 13
            s.append(f'<text x="{x + 4}" y="{ty}" font-size="8.5" font-weight="bold">{marca}</text>'
                     f'<text x="{x + ANCHO_LLAVE + 4}" y="{ty}" font-size="10"'
                     f'{" text-decoration=\"underline\"" if "PK" in marca else ""}>{escape(texto)}</text>')
    s.append('</svg>')
    return '\n'.join(s), ancho, alto


def a_markdown(tablas):
    out = ['# Esquema relacional (generado desde la base instalada)', '',
           'Notación: **PK** subrayada como `PK`, `FK→tabla`, `?` admite nulo.', '']
    for esquema, (titulo, _, columnas) in MODULOS.items():
        out += [f'## {titulo} — `{esquema}`', '']
        for nombre in nombres(columnas):
            t = tablas[f'{esquema}.{nombre}']
            refs = {c: f['ref'] for f in t['fks'] for c in f['cols'][:1]}
            cols = []
            for c in t['columnas']:
                d = c['nombre']
                if d in t['pk']:
                    d += ' `PK`'
                if d.split(' ')[0] in refs:
                    d += f' `FK→{refs[c["nombre"]]}`'
                if not c['notnull']:
                    d += ' ?'
                cols.append(d)
            out.append(f"- **{nombre}** {t['comentario'].split(']')[0]}] ({', '.join(cols)})")
        out.append('')
    return '\n'.join(out)


def main():
    tablas = leer()
    en_layout = {f'{e}.{n}' for e, m in MODULOS.items() for n in nombres(m[2])}
    if en_layout != set(tablas):
        raise SystemExit(f'El acomodo no coincide con la base. Faltan: {set(tablas) - en_layout}; sobran: {en_layout - set(tablas)}')
    os.makedirs(DIAGRAMAS, exist_ok=True)
    paginas = [pagina_completa(tablas), pagina_puentes(tablas)] + [pagina_modulo(tablas, e) for e in MODULOS]
    with open(os.path.join(DIAGRAMAS, 'IMSS_relacional_por_modulo.drawio'), 'w', encoding='utf-8') as f:
        f.write(a_drawio(paginas))
    with open(os.path.join(DOCS, 'esquema-relacional.md'), 'w', encoding='utf-8') as f:
        f.write(a_markdown(tablas))
    if shutil.which('rsvg-convert'):
        carpeta = DIAGRAMAS
        archivos = ['00_completo', '01_tablas_puente'] + [f'{i:02d}_{e}' for i, e in enumerate(MODULOS, 2)]
        for nombre, p in zip(archivos, paginas):
            svg, ancho, _ = a_svg(p)
            subprocess.run(['rsvg-convert', '-w', str(int(ancho * (1.0 if ancho > 3000 else 1.5))),
                            '-o', os.path.join(carpeta, nombre + '.png')], input=svg.encode(), check=True)
    conteo = {c: sum(t['clase'] == c for t in tablas.values()) for c in CLASES}
    print(f"{len(tablas)} tablas, {sum(len(t['fks']) for t in tablas.values())} llaves foráneas, {len(paginas)} páginas")
    print(conteo)


if __name__ == '__main__':
    main()

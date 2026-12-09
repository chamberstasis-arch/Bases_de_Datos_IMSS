#!/usr/bin/env python3
"""Fragmento del diagrama: propuesta de la cita en que se realizan los estudios (reunión del 8 de diciembre).

Genera Desarrollo/diagrama/propuesta_cita_estudios.drawio con el mismo estilo que modelo_v18.py. Solo las tablas
que toca la propuesta; en verde, lo nuevo (detalle_solicitud.cita_id y la línea «realiza»).

    python3 Desarrollo/diagrama/propuesta_cita_estudios.py
"""
import os
from html import escape

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, 'propuesta_cita_estudios.drawio')

TITULO, FILA, W_K, W_N, W_T = 40, 20, 50, 175, 185
ANCHO = W_K + W_N + W_T
VERDE = '#2E7D32'

# (llave, nombre, tipo, nuevo)
T = {
    'cita': (0, 0, [
        ('PK', 'cita_id', 'SERIAL', False),
        ('FK', 'derechohabiente_id', 'INTEGER  NN', False),
        ('FK', 'area_unidad_id', 'INTEGER  NN', False),
        ('FK', 'empleado_matricula', 'VARCHAR(12)  (nulo: sin médico)', False),
        ('', 'fecha_hora', 'TIMESTAMP  NN  (hora agendada)', False),
        ('', 'motivo', 'TEXT', False),
        ('', 'estatus', 'VARCHAR(12)  NN  CK', False),
        ('', 'fecha_hora_egreso_urgencias', 'TIMESTAMP  CK', False),
        ('', 'destino_urgencias', 'VARCHAR(20)  CK', False),
    ]),
    'solicitud_estudio': (580, 0, [
        ('PK', 'folio', 'VARCHAR(20)', False),
        ('FK', 'cita_id', 'INTEGER  NN', False),
        ('', 'fecha_orden', 'DATE  NN', False),
        ('', 'diagnostico_presuntivo', 'TEXT  NN', False),
        ('', 'fecha_hora_admision', 'TIMESTAMP  CK', False),
        ('', 'fecha_hora_cancelacion', 'TIMESTAMP  CK', False),
    ]),
    'detalle_solicitud': (580, 300, [
        ('PK', 'detalle_solicitud_id', 'SERIAL', False),
        ('FK', 'solicitud_estudio_folio', 'VARCHAR(20)  NN  U1', False),
        ('FK', 'estudio_id', 'INTEGER  NN  U1', False),
        ('FK', 'cita_id', 'INTEGER  (nulo: sin agendar)', True),
        ('FK', 'empleado_realiza_matricula', 'VARCHAR(12)  CK', False),
        ('FK', 'empleado_libera_matricula', 'VARCHAR(12)  CK', False),
        ('', 'metodo', 'VARCHAR(80)', False),
        ('', 'fecha_hora_realizacion', 'TIMESTAMP  CK  (hora real)', False),
        ('', 'fecha_hora_liberacion', 'TIMESTAMP  CK', False),
        ('', 'fecha_hora_entrega', 'TIMESTAMP  CK', False),
        ('', 'interpretacion', 'TEXT', False),
        ('', 'archivo', 'VARCHAR(255)', False),
    ]),
    'estudio': (1180, 300, [
        ('PK', 'estudio_id', 'SERIAL', False),
        ('FK', 'area_medica_id', 'INTEGER  NN  (pendiente § 2.1)', False),
        ('', 'nombre', 'VARCHAR(120)  NN  UQ', False),
        ('', 'preparacion', 'TEXT', False),
    ]),
}


def caja(t):
    x, y, cols = T[t]
    return x, y, ANCHO, TITULO + FILA * len(cols)


def fila_y(t, col):
    x, y, cols = T[t]
    i = next(k for k, c in enumerate(cols) if c[1] == col)
    return y + TITULO + FILA * i + FILA / 2


out = ['<mxfile host="app.diagrams.net" pages="1">',
       '  <diagram name="Propuesta: cita de realización" id="propuesta-cita-estudios">',
       '    <mxGraphModel grid="0" page="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
       'pageScale="1" pageWidth="1169" pageHeight="827" math="0" shadow="0">',
       '      <root>', '        <mxCell id="0" />', '        <mxCell id="1" parent="0" />']


def cel(id_, valor, estilo, x, y, w, h, padre='1'):
    out.append(f'        <mxCell id="{id_}" parent="{padre}" style="{estilo}" value="{escape(valor)}" vertex="1">'
               f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry" /></mxCell>')


def arista(id_, t, col, d, dcol, sx, tx, puntos, etiqueta='', nuevo=False, nulo=False, entrada=None):
    ax, ay, aw, ah = caja(t)
    bx, by, bw, bh = caja(d)
    ey = (fila_y(t, col) - ay) / ah
    if entrada is None:
        entrada = (tx, (fila_y(d, dcol) - by) / bh)
    color = VERDE if nuevo else '#444444'
    ancho = 2.5 if nuevo else 1.2
    fin = 'ERzeroToOne' if nulo else 'ERmandOne'
    estilo = (f'html=1;rounded=0;edgeStyle=none;strokeColor={color};strokeWidth={ancho};startArrow=ERzeroToMany;'
              f'endArrow={fin};startFill=0;endFill=0;startSize=10;endSize=10;exitX={sx};exitY={ey:.4f};exitDx=0;'
              f'exitDy=0;exitPerimeter=0;entryX={entrada[0]};entryY={entrada[1]:.4f};entryDx=0;entryDy=0;'
              f'entryPerimeter=0;fontSize=14;fontStyle=1;fontColor={color};labelBackgroundColor=#FFFFFF;')
    out.append(f'        <mxCell id="{id_}" edge="1" parent="1" source="t_{t}" target="t_{d}" style="{estilo}" '
               f'value="{escape(etiqueta)}"><mxGeometry relative="1" as="geometry"><Array as="points">'
               + ''.join(f'<mxPoint x="{x:.0f}" y="{y:.0f}" />' for x, y in puntos)
               + '</Array></mxGeometry></mxCell>')


cel('titulo', 'Propuesta: la cita en que se realizan los estudios',
    'text;html=1;fontSize=32;fontStyle=1;align=left;verticalAlign=middle;', 0, -110, 1600, 50)
cel('sub', 'Reunión del 8 de diciembre de 2026 · Desarrollo/08_reunion_08_dic.md § 2.2 · '
    f'<font color="{VERDE}"><b>verde</b></font> = nuevo',
    'text;html=1;fontSize=16;align=left;verticalAlign=middle;fontColor=#555555;', 0, -60, 1600, 30)

# Llaves foráneas (antes que las tablas para que queden debajo)
y_pide = fila_y('solicitud_estudio', 'cita_id')
arista('e_pide', 'solicitud_estudio', 'cita_id', 'cita', 'cita_id', 0, 1, [(495, y_pide), (495, fila_y('cita', 'cita_id'))],
       'pide')
y_folio = fila_y('detalle_solicitud', 'solicitud_estudio_folio')
arista('e_folio', 'detalle_solicitud', 'solicitud_estudio_folio', 'solicitud_estudio', 'folio', 1, 1,
       [(1060, y_folio), (1060, fila_y('solicitud_estudio', 'folio'))])
y_est = fila_y('detalle_solicitud', 'estudio_id')
arista('e_estudio', 'detalle_solicitud', 'estudio_id', 'estudio', 'estudio_id', 1, 0,
       [(1110, y_est), (1110, fila_y('estudio', 'estudio_id'))])
y_real = fila_y('detalle_solicitud', 'cita_id')
cx, cy, cw, ch = caja('cita')
arista('e_realiza', 'detalle_solicitud', 'cita_id', 'cita', 'cita_id', 0, 0.5,
       [(cx + cw / 2, y_real)], 'realiza', nuevo=True, nulo=True, entrada=(0.5, 1))

for t, (x, y, cols) in T.items():
    _, _, w, h = caja(t)
    cel(f't_{t}', t, 'shape=table;startSize=40;container=1;collapsible=0;childLayout=tableLayout;fixedRows=1;'
        'rowLines=0;fontStyle=1;align=center;resizeLast=1;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;'
        'swimlaneFillColor=#FFFFFF;fontSize=14;fontFamily=Arial;', x, y, w, h)
    for i, (k, n, tipo, nuevo) in enumerate(cols):
        rid = f'r_{t}_{i}'
        cel(rid, '', 'shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor=none;'
            'collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;top=0;left=0;right=0;'
            f'bottom={1 if i == 0 else 0};html=1;strokeColor=#6C8EBF;', 0, TITULO + i * FILA, w, FILA, padre=f't_{t}')
        base = ('shape=partialRectangle;connectable=0;fillColor=none;top=0;left=0;bottom=0;right=0;overflow=hidden;'
                'whiteSpace=wrap;html=1;fontSize=11;fontFamily=Arial;')
        estilo_n = 'fontStyle=5;' if k == 'PK' else ('fontStyle=1;' if k else '')
        color = f'fontColor={VERDE};' if nuevo else ''
        cel(f'{rid}k', k, base + 'fontStyle=1;align=center;fontColor=#1F4E79;', 0, 0, W_K, FILA, padre=rid)
        cel(f'{rid}n', n, base + 'align=left;spacingLeft=4;' + estilo_n + color, W_K, 0, W_N, FILA, padre=rid)
        cel(f'{rid}t', tipo, base + 'align=left;spacingLeft=4;' + (color or 'fontColor=#555555;'), W_K + W_N, 0, W_T,
            FILA, padre=rid)

nota = (
    '<b>Dos líneas a cita, dos papeles distintos</b> (no es redundancia: ninguna se deduce de la otra)<br>'
    '· <b>pide</b>: detalle → solicitud → cita = en qué consulta y quién ordenó el estudio<br>'
    f'· <font color="{VERDE}"><b>realiza</b></font>: detalle → cita = cuándo y en qué área se hizo<br>'
    'Igual que empleado_realiza y empleado_libera, que apuntan los dos a empleado.<br><br>'
    '<b>La cita no sabe qué estudios lleva</b>: cada detalle apunta a su cita (uno a muchos), '
    'y en una cita se hacen varios estudios.<br>'
    '<b>cita.fecha_hora</b> = hora agendada · <b>detalle.fecha_hora_realizacion</b> = hora real (puede ser horas '
    'después).<br>La cita de laboratorio o gabinete no lleva médico (empleado_matricula nulo).<br><br>'
    '<b>Reglas (disparador)</b>: misma persona que la cita que pide · no antes de fecha_orden · '
    'realizado ⇒ con cita.')
cel('nota', nota, 'rounded=0;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#666666;align=left;'
    'verticalAlign=top;spacingLeft=14;spacingTop=10;fontSize=14;', 0, 640, 900, 250)

ejemplo = (
    '<b>Ejemplo</b>: en la cita 100 (medicina familiar) se pide la solicitud SOL-1<br><br>'
    '<table border="1" cellpadding="4" style="border-collapse:collapse;font-size:13px">'
    '<tr><th>detalle</th><th>folio</th><th>estudio</th><th>cita_id</th></tr>'
    '<tr><td>1</td><td>SOL-1</td><td>Química sanguínea</td><td>205</td></tr>'
    '<tr><td>2</td><td>SOL-1</td><td>Biometría hemática</td><td>205</td></tr>'
    '<tr><td>3</td><td>SOL-1</td><td>Rx de tórax</td><td>310</td></tr></table><br>'
    '205 = laboratorio (una toma, dos estudios) · 310 = rayos X, otro día')
cel('ejemplo', ejemplo, 'rounded=0;whiteSpace=wrap;html=1;fillColor=#FFF8E1;strokeColor=#666666;align=left;'
    'verticalAlign=top;spacingLeft=14;spacingTop=10;fontSize=14;', 960, 640, 630, 250)

out += ['      </root>', '    </mxGraphModel>', '  </diagram>', '</mxfile>']
with open(SALIDA, 'w', encoding='utf-8') as f:
    f.write('\n'.join(out) + '\n')
print(SALIDA)

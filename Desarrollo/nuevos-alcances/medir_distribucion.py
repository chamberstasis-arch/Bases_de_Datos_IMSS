"""Mide qué tan repetitivos o parejos son los datos generados: por columna y por combinación.

Uso (un núcleo; conviene con nice):
    nice python3 Desarrollo/nuevos-alcances/medir_distribucion.py datos/csv_masiva

Por columna: valores distintos, peso del más frecuente y entropía normalizada (H: 0 = un solo valor, 1 = todos igual
de frecuentes). Marca con << lo que tiene un valor con más de la mitad o H < 0.6. Luego mide combinaciones: renglón
de receta, medicamentos por receta, estudios por solicitud, citas por paciente, incapacidades, triage, estancias,
hogares de beneficiarios y fechas topadas. Es el medidor del plan (Desarrollo/nuevos-alcances/plan_aleatorizacion.md):
se corre antes y después de cada paso.
"""
import collections
import csv
import datetime as dt
import math
import os
import re
import sys

D = sys.argv[1] if len(sys.argv) > 1 else 'datos/csv_masiva'
CORTE = '2026-12-02'                    # HOY del generador: la fecha de corte de los datos
NO_MEDIR = re.compile(r'(_id$|^nss$|^curp$|^telefono|^correo|^numero_|^codigo_postal$|^folio|^serie_folio$|^matricula$)')


def existe(tabla):
    return os.path.exists(os.path.join(D, tabla + '.csv'))


def filas(tabla):
    if not existe(tabla):                       # p. ej. el módulo de estudios, pospuesto
        return
    with open(os.path.join(D, tabla + '.csv'), encoding='utf-8') as f:
        yield from csv.DictReader(f)


def llave(fila, *nombres):
    """La primera columna que exista: sirve antes y después de un cambio de modelo (receta_folio → receta_id)."""
    return next(fila[n] for n in nombres if n in fila)


def reparto(nombre, c, k=8):
    t = sum(c.values())
    if not t:
        return
    print(f'  {nombre}: ' + ', '.join(f'{x if x != "" else "∅"} {v / t:.1%}' for x, v in c.most_common(k))
          + (f' … ({len(c)} distintos)' if len(c) > k else ''))


def por_columna():
    print('# Por columna')
    for f in sorted(os.listdir(D)):
        if not f.endswith('.csv'):
            continue
        cols, n = collections.defaultdict(collections.Counter), 0
        for r in filas(f[:-4]):
            n += 1
            for k, v in r.items():
                if not NO_MEDIR.search(k):
                    cols[k][v] += 1
        print(f'\n== {f[:-4]} ({n:,} filas)')
        for k, c in cols.items():
            t, dist = sum(c.values()), len(c)
            top, tc = c.most_common(1)[0]
            h = -sum(v / t * math.log(v / t) for v in c.values())
            hn = h / math.log(dist) if dist > 1 else 0
            marca = ' <<' if dist == 1 or tc / t > 0.5 or hn < 0.6 else ''
            print(f'  {k:28s} distintos={dist:>7,}  top={tc / t:6.1%} [{str(top)[:38]}]  H={hn:.2f}{marca}')


def combinaciones():
    print('\n# Combinaciones')
    c = collections.Counter((r['medicamento_id'], r['dosis'], r['frecuencia'], r['duracion_dias'])
                            for r in filas('detalle_receta'))
    print(f'  renglón de receta (medicamento, dosis, frecuencia, días): {len(c):,} combinaciones')
    reparto('medicamentos por receta', collections.Counter(
        collections.Counter(llave(r, 'receta_id', 'receta_folio') for r in filas('detalle_receta')).values()))
    reparto('cantidad', collections.Counter(r['cantidad'] for r in filas('detalle_receta')))
    reparto('duración (días)', collections.Counter(r['duracion_dias'] for r in filas('detalle_receta')))
    if existe('detalle_solicitud'):
        reparto('estudios por solicitud', collections.Counter(
            collections.Counter(llave(r, 'solicitud_estudio_id', 'solicitud_estudio_folio')
                                for r in filas('detalle_solicitud')).values()))
    reparto('citas por paciente', collections.Counter(
        collections.Counter(r['derechohabiente_id'] for r in filas('cita')).values()), 12)
    reparto('estatus de cita', collections.Counter(r['estatus'] for r in filas('cita')))
    reparto('incapacidad (ramo, tipo, días)', collections.Counter(
        (r['ramo_seguro'], r['tipo'], r['dias_autorizados']) for r in filas('incapacidad')))
    reparto('incapacidad: inicio = expedición', collections.Counter(
        r['fecha_inicio'] == r['fecha_expedicion'] for r in filas('incapacidad')))
    reparto('triage (color, Glasgow)', collections.Counter(
        (r['color'], r['apertura_ocular'], r['respuesta_verbal'], r['respuesta_motora']) for r in filas('triage')))
    reparto('vía de ingreso', collections.Counter(r['via_procedencia'] for r in filas('ingreso')))
    egreso = {r['ingreso_id']: r['fecha_hora_egreso'] for r in filas('egreso')}
    reparto('estancia (días)', collections.Counter(
        (dt.datetime.fromisoformat(egreso[r['ingreso_id']]) - dt.datetime.fromisoformat(r['fecha_hora_ingreso'])).days
        for r in filas('ingreso') if r['ingreso_id'] in egreso), 12)
    reparto('tipo de egreso', collections.Counter(r['tipo_egreso'] for r in filas('egreso')))
    reparto('puesto de empleado', collections.Counter(r['puesto'] for r in filas('empleado')))
    reparto('turno de empleado', collections.Counter(r['turno'] for r in filas('empleado')))
    vig = [r for r in filas('afiliacion') if not r['fecha_baja']]
    reparto('modalidad (afiliaciones vigentes)', collections.Counter(r.get('modalidad_id', r.get('modalidad_clave')) for r in vig), 16)
    dh = list(filas('derechohabiente'))
    personas = {r['curp']: r for r in dh}                  # una persona puede tener dos registros
    edades = collections.Counter(min((int(CORTE[:4]) - int(r['fecha_nacimiento'][:4])) // 10 * 10, 90)
                                 for r in personas.values())
    reparto('pirámide por decenio (personas)', collections.Counter(
        {f'{k}–{k + 9}' if k < 90 else '90+': v for k, v in sorted(edades.items())}), 10)
    reparto('año de alta (topes)', collections.Counter(r['fecha_alta'][:4] for r in dh), 5)
    reparto('colonia', collections.Counter(r['colonia'] for r in dh), 4)
    diag = collections.Counter(r['diagnostico'].split(' ')[0][:3] for r in filas('nota_medica'))
    reparto('diagnóstico (CIE-10, 3 caracteres)', diag, 10)
    t = sum(diag.values())
    print(f'  infecciones respiratorias agudas J00–J06: {sum(v for k, v in diag.items() if "J00" <= k <= "J06") / t:.1%}')


def hogares():
    print('\n# Hogares (beneficiarios vigentes al corte)')
    grupo = {'CONY': 'pareja', 'CONC': 'pareja', 'UCIV': 'pareja', 'PADR': 'padre', 'MADR': 'madre'}
    vig = collections.defaultdict(list)
    for r in filas('beneficiario'):
        if not r['fecha_baja'] or r['fecha_baja'] >= CORTE:
            vig[r['titular_id']].append(r['parentesco'])
    asegurados = len({r['derechohabiente_id'] for r in filas('afiliacion')})   # con afiliación propia (sin tipo_registro)
    celdas, hijos = collections.Counter(), collections.Counter()
    for lista in vig.values():
        g = collections.Counter(grupo.get(p, 'hijo') for p in lista)
        pareja = next((p for p in lista if p in ('CONY', 'CONC', 'UCIV')), '-')
        asc = {(0, 0): '-', (1, 0): 'PADR', (0, 1): 'MADR', (1, 1): 'ambos'}[(g['padre'] > 0, g['madre'] > 0)]
        celdas[(pareja, g['hijo'], asc)] += 1
        hijos[g['hijo']] += 1
    hijos[0] += asegurados - len(vig)
    reparto('hijos vigentes por asegurado', hijos, 11)
    print(f'  celdas (pareja × hijos 0–10 × ascendientes) con al menos un titular: {len(celdas) + 1} de 176')


por_columna()
combinaciones()
hogares()

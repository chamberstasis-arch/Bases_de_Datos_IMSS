"""Medidor de resultados: cuenta personas vivas por CURP y, para cada fila de `margenes.csv` que se pueda medir, da su valor
real, la meta y si cumple; después mide lo que `margenes.csv` no tiene (año de alta y colonia más repetidos, surtidos
parciales, Glasgow 15 y reparto de citas por paciente).

Uso (un proceso; conviene con nice):
    nice python3 Desarrollo/nuevos-alcances/medir_resultados.py datos/csv_masiva > Desarrollo/nuevos-alcances/resultados_antes.txt
    ... --corte 2026-12-02   --salida cuotas.csv   --margenes ruta   --catalogos ruta

Funciona con los CSV de antes (receta_folio, cantidad_surtida, derechohabiente.tipo_registro) y con los nuevos (receta_id,
surtido.csv, sin tipo_registro, receta.fecha_vencimiento). Lo que un modelo no tiene sale «n/d» o «sin medidor», nunca cero.
Margen: ±max(1 punto, 10 % de la cuota); pirámide de edades ±2 puntos; los pisos del millón se escalan al número de personas
vivas y solo cuentan si el escalado es de 1 o más. Mide además hogares (176 celdas, hijos y ascendientes por edad del titular,
pareja, domicilio propio) y la UMF de la zona (C1): ver medir_distribucion_nuevo.py, de donde viene.
"""
import argparse
import collections
import csv
import datetime as dt
import math
import os
import re
import sys
import unicodedata

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..'))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('carpeta', nargs='?', default=os.path.join(RAIZ, 'datos', 'csv_masiva'))
ap.add_argument('--corte', default='2026-12-02')
ap.add_argument('--margenes', default=os.path.join(AQUI, 'margenes.csv'))
ap.add_argument('--catalogos', default=os.path.join(RAIZ, 'datos', 'catalogos'))
ap.add_argument('--sin-columnas', action='store_true')
ap.add_argument('--salida')
ARGS = ap.parse_args()
D = ARGS.carpeta
CORTE = ARGS.corte                      # HOY del generador: la fecha de corte de los datos
NO_MEDIR = re.compile(r'(_id$|^nss$|^curp$|^telefono|^correo|^numero_|^codigo_postal$|^folio|^serie_folio$|^matricula$)')

# Margen de cada cuota, en puntos porcentuales: el mayor entre TOL_MIN y TOL_REL de la cuota (±2 puntos en la pirámide).
TOL_MIN, TOL_REL, TOL_EDAD = 1.0, 0.10, 2.0
PISO_ZONA = 5                           # direcciones mínimas por UMF (C1)
EDAD_BANDAS = [('menor de 25', 0, 24), ('25 a 54', 25, 54), ('55 a 64', 55, 64), ('65 y más', 65, 200)]
HIJO, PAREJA, ASC = ('HIJO', 'HEST', 'HINC'), ('CONY', 'CONC', 'UCIV'), ('MADR', 'PADR')


# ---------------------------------------------------------------- lectura
def existe(tabla):
    return os.path.exists(os.path.join(D, tabla + '.csv'))


def filas(tabla):
    if not existe(tabla):                       # p. ej. el módulo de estudios, pospuesto
        return
    with open(os.path.join(D, tabla + '.csv'), encoding='utf-8') as f:
        yield from csv.DictReader(f)


def leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def llave(fila, *nombres):
    """La primera columna que exista: sirve antes y después de un cambio de modelo (receta_folio → receta_id)."""
    return next(fila[n] for n in nombres if n in fila)


def reparto(nombre, c, k=8):
    t = sum(c.values())
    if not t:
        return
    print(f'  {nombre}: ' + ', '.join(f'{x if x != "" else "∅"} {v / t:.1%}' for x, v in c.most_common(k))
          + (f' … ({len(c)} distintos)' if len(c) > k else ''))


def edad(nac, corte=None):
    c = corte or CORTE
    return int(c[:4]) - int(nac[:4]) - ((c[5:10] < nac[5:10]) if len(nac) >= 10 else 0)


def sin_acentos(s):
    return unicodedata.normalize('NFD', s or '').encode('ascii', 'ignore').decode().lower().strip()


def banda(e):
    return next(n for n, a, b in EDAD_BANDAS if a <= e <= b)


# ---------------------------------------------------------------- medidor de siempre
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
    if existe('detalle_receta'):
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
    reparto('año de alta (topes)', collections.Counter(r['fecha_alta'][:4] for r in filas('derechohabiente')), 5)
    reparto('colonia', collections.Counter(r['colonia'] for r in filas('derechohabiente')), 4)
    diag = collections.Counter(r['diagnostico'].split(' ')[0][:3] for r in filas('nota_medica'))
    reparto('diagnóstico (CIE-10, 3 caracteres)', diag, 10)
    t = sum(diag.values())
    if t:
        print(f'  infecciones respiratorias agudas J00–J06: {sum(v for k, v in diag.items() if "J00" <= k <= "J06") / t:.1%}')


# ---------------------------------------------------------------- población y hogares
class Poblacion:
    """Todo lo que se mide de personas, afiliaciones y beneficiarios, calculado una sola vez."""

    def __init__(self):
        self.dh = {r['derechohabiente_id']: r for r in filas('derechohabiente')}
        por_curp = collections.defaultdict(list)
        for i, r in self.dh.items():
            por_curp[r['curp']].append(i)
        self.por_curp = por_curp
        self.muertas = {c for c, ids in por_curp.items() if any(self.dh[i]['fecha_defuncion'] for i in ids)}
        self.vivas = set(por_curp) - self.muertas
        permite = {}
        ruta = os.path.join(ARGS.catalogos, 'afiliacion', 'modalidad.csv')
        if os.path.exists(ruta):
            permite = {r.get('modalidad_id', r.get('clave')): r['permite_beneficiarios'].lower() == 'true' for r in leer(ruta)}
        self.permite = permite
        # afiliaciones vigentes al corte
        self.afil = [r for r in filas('afiliacion') if r['fecha_alta'] <= CORTE and (not r['fecha_baja'] or r['fecha_baja'] > CORTE)
                     and (not r.get('fecha_fin_vigencia') or r['fecha_fin_vigencia'] >= CORTE)]
        # beneficiarios vigentes al corte (con el familiar vivo)
        self.ben = [r for r in filas('beneficiario') if r['fecha_alta'] <= CORTE and (not r['fecha_baja'] or r['fecha_baja'] >= CORTE)
                    and self.dh[r['familiar_id']]['curp'] in self.vivas]
        con_derecho = set()
        for r in self.afil:
            con_derecho.add(self.dh[r['derechohabiente_id']]['curp'])
        for r in self.ben:
            con_derecho.add(self.dh[r['familiar_id']]['curp'])
        self.con_derecho = con_derecho & self.vivas
        self.sin_derecho = self.vivas - self.con_derecho
        self.n = len(self.vivas)

    def edad_persona(self, curp):
        return edad(self.dh[self.por_curp[curp][0]]['fecha_nacimiento'])


def poblacion_resumen(P):
    print('\n# Población (al corte %s)' % CORTE)
    print(f'  registros de derechohabiente: {len(P.dh):,}; personas por CURP: {len(P.por_curp):,}; '
          f'con dos registros: {sum(1 for v in P.por_curp.values() if len(v) > 1):,}')
    print(f'  fallecidas (algún registro con fecha de defunción): {len(P.muertas):,}; vivas: {P.n:,}')
    print(f'  vivas sin derecho vigente (ni afiliación ni beneficiario): {len(P.sin_derecho):,} '
          f'({len(P.sin_derecho) / max(P.n, 1):.1%} de las vivas); con derecho vigente: {len(P.con_derecho):,}')
    edades = collections.Counter(min(P.edad_persona(c) // 10 * 10, 90) for c in P.con_derecho)
    reparto('pirámide por decenio (vivas con derecho vigente)', collections.Counter(
        {f'{k}–{k + 9}' if k < 90 else '90+': v for k, v in sorted(edades.items())}), 10)
    reparto('modalidad (afiliaciones vigentes)', collections.Counter(r.get('modalidad_id', r.get('modalidad_clave')) for r in P.afil), 16)


def hogares(P):
    """Un renglón por titular: edad, hijos, ascendientes, pareja. Devuelve también lo que usan las cuotas."""
    fam = collections.defaultdict(list)
    for r in P.ben:
        fam[r['titular_id']].append(r)
    titulares = {}
    for r in P.afil:
        i = r['derechohabiente_id']
        if P.dh[i]['curp'] not in P.vivas or (P.permite and not P.permite.get(r.get('modalidad_id', r.get('modalidad_clave')), True)):
            continue
        titulares[i] = r
    celdas, filas_h = collections.Counter(), []
    for i in titulares:
        lista = fam.get(i, [])
        par = collections.Counter(b['parentesco'] for b in lista)
        pareja = next((p for p in PAREJA if par[p]), '-')
        hijos = sum(par[p] for p in HIJO)
        asc = {(0, 0): '-', (1, 0): 'PADR', (0, 1): 'MADR', (1, 1): 'ambos'}[(par['PADR'] > 0, par['MADR'] > 0)]
        e = edad(P.dh[i]['fecha_nacimiento'])
        celdas[(pareja, min(hijos, 10), asc)] += 1
        filas_h.append((banda(e), hijos, asc, pareja))
    return titulares, celdas, filas_h, fam


def hogares_resumen(P, H):
    titulares, celdas, filas_h, _ = H
    print('\n# Hogares (titulares vigentes con derecho a beneficiarios, al corte)')
    print(f'  titulares: {len(titulares):,}; hogares con al menos un beneficiario: '
          f'{sum(1 for f in filas_h if f[1] or f[2] != "-" or f[3] != "-"):,}')
    print(f'  celdas (pareja × hijos 0–10 × ascendientes) con al menos un titular: {len(celdas)} de 176')
    for nombre, *_ in EDAD_BANDAS:
        sub = [f for f in filas_h if f[0] == nombre]
        if sub:
            reparto(f'hijos vigentes, titular {nombre} (n={len(sub):,})', collections.Counter(f[1] for f in sub), 12)
            reparto(f'ascendientes, titular {nombre}', collections.Counter(f[2] for f in sub), 4)
    reparto('pareja vigente (todos los titulares)', collections.Counter(f[3] for f in filas_h), 4)


def domicilio(r):
    return tuple(r[k] for k in ('calle', 'numero_exterior', 'numero_interior', 'colonia', 'codigo_postal', 'municipio', 'estado'))


# ---------------------------------------------------------------- UMF de la zona (C1)
def zonas_umf(P):
    """Zonas por UMF: cada dirección del catálogo va a la UMF de su municipio con el código postal más cercano.
    Devuelve (resumen, zona de cada llave de domicilio, municipios con varias UMF)."""
    cat = ARGS.catalogos
    rutas = [os.path.join(cat, *p) for p in (('organizacion', 'unidad_medica.csv'), ('organizacion', 'area_unidad.csv'),
                                              ('organizacion', 'area_medica.csv'), ('geografia', 'direccion.csv'))]
    if not all(os.path.exists(r) for r in rutas):
        return None
    um, au, am, dirs = (leer(r) for r in rutas)
    mf = {r['area_medica_id'] for r in am if r['categoria'] == 'medicina_familiar'}
    unidades_mf = {r['unidad_medica_id'] for r in au if r['area_medica_id'] in mf}
    area_a_unidad = {r['area_unidad_id']: r['unidad_medica_id'] for r in au}
    um_por_id = {r['unidad_medica_id']: r for r in um}
    por_mun = collections.defaultdict(list)                       # (estado, municipio) → [(cp, unidad_id)]
    for u in unidades_mf:
        r = um_por_id[u]
        if r['codigo_postal'].isdigit():
            por_mun[(sin_acentos(r['estado']), sin_acentos(r['municipio']))].append((int(r['codigo_postal']), int(u)))
    varias = {m for m, l in por_mun.items() if len(l) > 1}
    dirs_mun = collections.defaultdict(list)                      # → [(cp, direccion_id)]
    for r in dirs:
        m = (sin_acentos(r['estado']), sin_acentos(r['municipio']))
        if m in varias and r['codigo_postal'].isdigit():
            dirs_mun[m].append((int(r['codigo_postal']), int(r['direccion_id'])))
    zona, antes, despues = {}, collections.Counter(), collections.Counter()
    for m in varias:
        umfs = sorted(por_mun[m], key=lambda x: (x[1]))
        nz = {u: [] for _, u in umfs}
        for cp, d in dirs_mun[m]:
            u = min(umfs, key=lambda x: (abs(x[0] - cp), x[0], x[1]))[1]
            nz[u].append((cp, d))
        for u in nz:
            antes[u] = len(nz[u])
        for cp_u, u in umfs:                                      # piso: se pasan las más cercanas de las zonas vecinas
            falta = PISO_ZONA - len(nz[u])
            if falta <= 0:
                continue
            candidatas = sorted(((abs(cp - cp_u), cp, d, v) for v in nz if v != u and len(nz[v]) > PISO_ZONA for cp, d in nz[v]))
            for _, cp, d, v in candidatas:
                if falta <= 0 or len(nz[v]) <= PISO_ZONA:
                    continue
                nz[v].remove((cp, d))
                nz[u].append((cp, d))
                falta -= 1
        for u in nz:
            despues[u] = len(nz[u])
            for cp, d in nz[u]:
                zona[d] = u
    resumen = {'umf': len(unidades_mf), 'municipios': len(por_mun), 'varias': len(varias), 'umf_varias': sum(len(por_mun[m]) for m in varias),
               'antes0': sum(1 for v in antes.values() if v == 0), 'antes14': sum(1 for v in antes.values() if 1 <= v < PISO_ZONA),
               'despues0': sum(1 for v in despues.values() if v == 0), 'despues_bajo': sum(1 for v in despues.values() if v < PISO_ZONA),
               'dirs_en_zonas': len(zona)}
    # llave de domicilio sin número (el número exterior se sortea por hogar) → zona
    por_llave = {}
    for r in dirs:
        d = int(r['direccion_id'])
        if d in zona:
            k = (r['calle'], r['colonia'], r['codigo_postal'], sin_acentos(r['municipio']), sin_acentos(r['estado']))
            por_llave.setdefault(k, set()).add(zona[d])
    return resumen, por_llave, varias, area_a_unidad, um_por_id


def umf_resumen(P):
    print('\n# UMF de la zona (C1)')
    z = zonas_umf(P)
    if z is None:
        print(f'  sin catálogos en {ARGS.catalogos} (unidad_medica, area_unidad, area_medica, direccion)')
        return {}
    r, por_llave, varias, area_a_unidad, um_por_id = z
    print(f'  unidades con medicina familiar: {r["umf"]:,} en {r["municipios"]:,} municipios; {r["varias"]:,} municipios con varias '
          f'({r["umf_varias"]:,} unidades)')
    print(f'  direcciones del catálogo en esos municipios: {r["dirs_en_zonas"]:,}')
    print(f'  UMF sin ninguna dirección en su zona: antes del piso {r["antes0"]}, con 1 a {PISO_ZONA - 1}: {r["antes14"]}; '
          f'después del piso de {PISO_ZONA}: sin direcciones {r["despues0"]}, con menos de {PISO_ZONA}: {r["despues_bajo"]}')
    consultorio_unidad = {}
    ruta = os.path.join(D, 'consultorio.csv')
    if os.path.exists(ruta):
        consultorio_unidad = {c['consultorio_id']: area_a_unidad.get(c['area_unidad_id']) for c in filas('consultorio')}
    en_zona = fuera = sin_dom = sin_umf = ambiguo = 0
    vigentes = {}
    for a in filas('adscripcion'):
        if a['fecha_inicio'] <= CORTE and (not a['fecha_fin'] or a['fecha_fin'] > CORTE):
            vigentes[a['derechohabiente_id']] = a
    for i, a in vigentes.items():
        p = P.dh.get(i)
        if not p or p['curp'] not in P.con_derecho:
            continue
        m = (sin_acentos(p['estado']), sin_acentos(p['municipio']))
        if m not in varias:
            continue
        zonas = por_llave.get((p['calle'], p['colonia'], p['codigo_postal'], m[1], m[0]))
        u = consultorio_unidad.get(a['consultorio_id'])
        if not zonas:
            sin_dom += 1
        elif u is None:
            sin_umf += 1
        else:
            if len(zonas) > 1:
                ambiguo += 1
            if u in {str(x) for x in zonas}:
                en_zona += 1
            else:
                fuera += 1
    t = en_zona + fuera
    res = {'en_zona': (100 * en_zona / t if t else None, en_zona, t)}
    print(f'  adscritos vigentes en municipios con varias UMF: {t + sin_dom + sin_umf:,}; con domicilio fuera del catálogo: {sin_dom:,}; '
          f'sin UMF en consultorio: {sin_umf:,}; domicilio en dos zonas: {ambiguo:,}')
    print('  en la UMF de la zona de su domicilio: ' + (f'{en_zona:,} de {t:,} = {en_zona / t:.1%} (criterio C1: ≥ 95 %)' if t else 'n/d'))
    res['sin_umf_zona'] = r['despues0']
    return res


# ---------------------------------------------------------------- cuotas de margenes.csv
def medir_cuotas(P, H, umf):
    titulares, celdas, filas_h, fam = H
    nt = len(titulares)
    mod = collections.Counter(r.get('modalidad_id', r.get('modalidad_clave')) for r in P.afil if P.dh[r['derechohabiente_id']]['curp'] in P.vivas)
    t_mod, t_sinpe = sum(mod.values()), sum(v for k, v in mod.items() if k != 'PE')
    por_pareja = collections.Counter(b['parentesco'] for b in P.ben if b['parentesco'] in PAREJA)
    sexo_igual = sum(1 for b in P.ben if b['parentesco'] in PAREJA and P.dh[b['titular_id']]['sexo'] == P.dh[b['familiar_id']]['sexo'])
    propio, total_p = collections.Counter(), collections.Counter()
    for b in P.ben:
        k = b['parentesco']
        total_p[k] += 1
        if domicilio(P.dh[b['titular_id']]) != domicilio(P.dh[b['familiar_id']]):
            propio[k] += 1
    hest = {P.dh[b['familiar_id']]['curp'] for b in P.ben if b['parentesco'] == 'HEST'}
    e32 = [r for r in P.afil if r.get('modalidad_id', r.get('modalidad_clave')) == '32' and P.dh[r['derechohabiente_id']]['curp'] in P.vivas]
    e32_fam = sum(1 for r in e32 if P.dh[r['derechohabiente_id']]['curp'] in hest)
    vcd = P.con_derecho
    edades = [P.edad_persona(c) for c in vcd]
    uno = lambda x, tot: (100 * x / tot if tot else None, x, tot)
    primeras = [P.dh[P.por_curp[c][0]] for c in P.vivas]

    # recetas, citas, ingresos, incapacidades, empleados
    rec_n = collections.Counter(llave(r, 'receta_id', 'receta_folio') for r in filas('detalle_receta'))
    por_n = collections.Counter(rec_n.values())
    citas = collections.Counter(r['estatus'] for r in filas('cita'))
    dest = collections.Counter(r['destino_urgencias'] for r in filas('cita') if r['destino_urgencias'])
    ing = collections.Counter(r['via_procedencia'] for r in filas('ingreso'))
    egr = collections.Counter(r['tipo_egreso'] for r in filas('egreso'))
    inc = collections.Counter(r['ramo_seguro'] for r in filas('incapacidad'))
    emp = collections.Counter(r['puesto'] for r in filas('empleado'))
    plazos = []
    recetas = {}
    for r in filas('receta'):
        recetas[llave(r, 'receta_id', 'folio')] = r
        if r.get('fecha_vencimiento'):
            plazos.append((dt.date.fromisoformat(r['fecha_vencimiento']) - dt.date.fromisoformat(r['fecha_expedicion'][:10])).days)
    sin_surtir = None
    if recetas and any(r.get('fecha_vencimiento') for r in recetas.values()):
        pend = collections.defaultdict(lambda: [0, 0])                      # receta → [cantidad, surtida]
        det = {}
        for r in filas('detalle_receta'):
            k = llave(r, 'receta_id', 'receta_folio')
            det[llave(r, 'detalle_receta_id')] = k
            pend[k][0] += int(r['cantidad'])
            if 'cantidad_surtida' in r and r['cantidad_surtida']:
                pend[k][1] += int(r['cantidad_surtida'])
        if existe('surtido'):
            for s in filas('surtido'):
                col = 'cantidad_surtida' if 'cantidad_surtida' in s else 'cantidad'
                k = det.get(s.get('detalle_receta_id'))
                if k and s.get(col):
                    pend[k][1] += int(s[col])
        vencidas = [k for k, r in recetas.items() if r.get('fecha_vencimiento') and r['fecha_vencimiento'] < CORTE and k in pend]
        sin_surtir = (100 * sum(1 for k in vencidas if pend[k][1] < pend[k][0]) / len(vencidas) if vencidas else None,
                      sum(1 for k in vencidas if pend[k][1] < pend[k][0]), len(vencidas))
    estancias = []
    egreso = {r['ingreso_id']: r['fecha_hora_egreso'] for r in filas('egreso')}
    for r in filas('ingreso'):
        if r['ingreso_id'] in egreso:
            estancias.append((dt.datetime.fromisoformat(egreso[r['ingreso_id']]) - dt.datetime.fromisoformat(r['fecha_hora_ingreso'])).total_seconds() / 86400)

    def band_k(nombre, k):
        sub = [f for f in filas_h if f[0] == nombre]
        if k == '5+':
            return uno(sum(1 for f in sub if f[1] >= 5), len(sub))
        return uno(sum(1 for f in sub if f[1] == int(k)), len(sub))

    def asc_k(nombre, k):
        sub = [f for f in filas_h if f[0] == nombre]
        return uno(sum(1 for f in sub if f[2] == k), len(sub))

    def medir(t, v, val):
        m = re.fullmatch(r'hijos vigentes (\d+\+?) \(titular (.+)\)', v)
        if m:
            return band_k(m.group(2), m.group(1))
        m = re.fullmatch(r'ascendientes: (ninguno|solo MADR|solo PADR|ambos) \(titular (.+)\)', v)
        if m:
            return asc_k(m.group(2), {'ninguno': '-', 'solo MADR': 'MADR', 'solo PADR': 'PADR', 'ambos': 'ambos'}[m.group(1)])
        if t == 'afiliacion':
            if val == 'PE':
                return uno(mod['PE'], t_mod)
            if val == 'HEST+32':
                return uno(e32_fam, len(e32))
            return uno(mod[val], t_sinpe) if val in mod or val.isdigit() else None
        if t == 'beneficiario':
            if v.startswith('pareja vigente '):
                return uno(sum(1 for f in filas_h if f[3] == val), nt)
            if v.startswith('sin pareja vigente'):
                return uno(sum(1 for f in filas_h if f[3] == '-'), nt)
            if v.startswith('titular con hijos y sin pareja'):
                return uno(sum(1 for f in filas_h if f[1] and f[3] == '-'), nt)
            if v.startswith('unión libre'):
                return uno(por_pareja['CONC'], sum(por_pareja.values()))
            if v.startswith('pareja del mismo sexo'):
                return uno(sexo_igual, sum(por_pareja.values()))
            if v.startswith('domicilio propio'):
                return uno(propio[val], total_p[val])
            if v.startswith('celda de hogar'):
                return (len(celdas), len(celdas), 176)
            return None
        if t == 'derechohabiente':
            if val == '0-14':
                return uno(sum(1 for e in edades if e <= 14), len(edades))
            if val == '60+':
                return uno(sum(1 for e in edades if e >= 60), len(edades))
            if val == '90+':
                return uno(sum(1 for e in edades if e >= 90), len(edades))
            if v.startswith('sin segundo apellido'):
                return uno(sum(1 for r in primeras if not r['segundo_apellido']), len(primeras))
            if v.startswith('sin grupo sanguíneo'):
                return uno(sum(1 for r in primeras if not r['tipo_sangre']), len(primeras))
        if t == 'receta':
            if v.startswith('medicamentos por receta'):
                return uno(por_n[int(val)], sum(por_n.values()))
            if v.startswith('plazo de surtido por omisión'):
                return (float(sorted(plazos)[len(plazos) // 2]) if plazos else None, 0, len(plazos))
            if v.startswith('plazo de surtido máximo'):
                return (float(max(plazos)) if plazos else None, 0, len(plazos))
            if v.startswith('recetas que vencen'):
                return sin_surtir
            return None
        if t == 'cita':
            if v.startswith('destino urgencias'):
                return uno(dest[val], sum(dest.values()))
            if val in citas or val in ('no_asistio', 'cancelada', 'programada', 'en_atencion'):
                return uno(citas[val], sum(citas.values()))
            return None
        if t == 'ingreso':
            return uno(ing[val], sum(ing.values()))
        if t == 'egreso':
            if val == 'defuncion':
                return uno(egr['defuncion'], sum(egr.values()))
            if v.startswith('estancia'):
                return (sum(estancias) / len(estancias) if estancias else None, 0, len(estancias))
        if t == 'incapacidad':
            return uno(inc[val], sum(inc.values()))
        if t == 'empleado':
            return uno(emp[val], sum(emp.values()))
        return None

    print('\n# Cuotas de margenes.csv')
    print(f'  margen: ±max({TOL_MIN} punto, {TOL_REL:.0%} de la cuota); pirámide de edades ±{TOL_EDAD} puntos; '
          f'piso escalado = piso_millon × {P.n:,} personas vivas / 1,000,000 (solo cuenta si es de 1 o más)')
    print(f'  {"tabla":13s} {"variable":58s} {"cuota":>8s} {"medido":>8s} {"casos":>9s} {"piso esc.":>9s}  estado')
    salida, malas = [], 0
    for m in leer(ARGS.margenes):
        t, v, val = m['tabla'], m['variable'], m['valor']
        cuota = float(m['cuota_pct']) if m['cuota_pct'] else None
        piso = float(m['piso_millon']) if m['piso_millon'] else None
        pe = piso * P.n / 1e6 if piso is not None else None
        try:
            r = medir(t, v, val)
        except (KeyError, ValueError, ZeroDivisionError):
            r = None
        estado = ''
        med = n = ''
        if r is None or (r[0] is None and r[2] == 0):
            estado = 'sin medidor' if r is None else 'n/d (sin datos)'
        else:
            med, cnt, tot = r
            n = f'{cnt:,}' if tot > 176 or not v.startswith('celda') else f'{cnt}/{tot}'
            if v.startswith('celda'):
                estado = 'cumple' if cnt >= 176 else ('n/a (muestra chica)' if P.n < 200_000 else 'NO cumple')
            elif v.startswith('plazo'):
                estado = 'cumple' if r[0] is not None and r[0] <= 30 else 'NO cumple'
            elif v.startswith('personas de 90'):
                estado = 'cumple' if med <= cuota else 'NO cumple'
            elif cuota is not None:
                tol = TOL_EDAD if t == 'derechohabiente' else max(TOL_MIN, TOL_REL * cuota)
                if cuota == 0 and cnt == 0:
                    estado = 'cumple'
                else:
                    estado = 'cumple' if abs(med - cuota) <= tol else 'NO cumple'
                if estado == 'cumple' and pe is not None and pe >= 1 and cnt < int(pe):
                    estado = 'bajo el piso'
            elif pe is not None and pe >= 1:
                estado = 'cumple' if cnt >= int(pe) else 'bajo el piso'
            else:
                estado = 'cumple'
            if estado in ('NO cumple', 'bajo el piso'):
                malas += 1
        c = f'{cuota:g}' if cuota is not None else ''
        md = f'{med:.4g}' if med != '' and med is not None else ''
        print(f'  {t:13s} {v[:58]:58s} {c:>8s} {md:>8s} {n:>9s} {("%.1f" % pe) if pe is not None else "":>9s}  {estado}')
        salida.append({'tabla': t, 'variable': v, 'valor': val, 'cuota_pct': m['cuota_pct'], 'medido': md, 'n': n,
                       'piso_escalado': f'{pe:.1f}' if pe is not None else '', 'estado': estado})
    print(f'\n  fuera de margen o bajo el piso: {malas}')
    # lo que pide C1 aparte de la tabla
    if umf:
        e = umf['en_zona']
        print(f'  C1: UMF sin domicilios en su zona = {umf["sin_umf_zona"]} (debe ser 0); en la UMF de su zona: '
              + (f'{e[0]:.1f} % de {e[2]:,} (≥ 95 %)' if e[0] is not None else 'n/d'))
    if ARGS.salida:
        with open(ARGS.salida, 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, list(salida[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(salida)
        print(f'  escrito {ARGS.salida}')


def extras(P):
    """Lo que `margenes.csv` no trae: se imprime con su meta y si cumple."""
    print('\n# Otras medidas')
    filas_ = []

    def fila(nombre, medido, meta, cumple):
        print(f'  {nombre:58s} {medido:>14s}   meta {meta:28s} {"cumple" if cumple else "NO cumple"}' if cumple is not None
              else f'  {nombre:58s} {medido:>14s}   meta {meta:28s} n/d')
        filas_.append((nombre, medido, meta, cumple))
    dh = list(P.dh.values())
    anio = collections.Counter(r['fecha_alta'][:4] for r in dh)
    a, n = anio.most_common(1)[0]
    fila(f'año de alta más repetido ({a})', f'{n / len(dh):.1%}', 'sin topes: ≤ 8 %', n / len(dh) <= 0.08)
    col = collections.Counter(r['colonia'] for r in dh)
    c1, n = col.most_common(1)[0]
    fila(f'colonia más repetida ({c1})', f'{n / len(dh):.1%}', '≤ 5 %', n / len(dh) <= 0.05)
    if dh and 'tipo_registro' in dh[0]:
        print('  (modelo de antes: derechohabiente.tipo_registro presente)')
    # glasgow
    tri = [r for r in filas('triage') if r.get('apertura_ocular')]
    if tri:
        g = collections.Counter(int(r['apertura_ocular']) + int(r['respuesta_verbal']) + int(r['respuesta_motora']) for r in tri)
        top, nt = g.most_common(1)[0]
        fila('triage con Glasgow 15 (de los que tienen Glasgow)', f'{g[15] / len(tri):.1%}', 'el valor más común', top == 15)
        todos = sum(1 for _ in filas('triage'))
        fila('triage sin Glasgow', f'{(todos - len(tri)) / todos:.1%}', '≈ 5 % (piso 300 en el millón)', todos - len(tri) > 0)
    # surtidos parciales
    det = list(filas('detalle_receta'))
    if det:
        k = 'receta_id' if 'receta_id' in det[0] else 'receta_folio'
        if existe('surtido'):
            sur = collections.defaultdict(list)
            for s_ in filas('surtido'):
                sur[s_['detalle_receta_id']].append(int(s_['cantidad'] if 'cantidad' in s_ else s_['cantidad_surtida']))
            parciales = sum(1 for r in det if len(sur.get(r['detalle_receta_id'], ())) > 1 or 0 < sum(sur.get(r['detalle_receta_id'], ())) < int(r['cantidad']))
            fila('renglones surtidos en partes o a medias (surtido.csv)', f'{parciales / len(det):.1%}', '5 a 10 %', 0.05 <= parciales / len(det) <= 0.10)
        elif 'cantidad_surtida' in det[0]:
            parc = sum(1 for r in det if 0 < int(r['cantidad_surtida']) < int(r['cantidad']))
            fila('renglones con surtido parcial (cantidad_surtida)', f'{parc / len(det):.1%}', '5 a 10 %', 0.05 <= parc / len(det) <= 0.10)
        else:
            fila('renglones con surtido parcial', 'n/d', '5 a 10 %', None)
    # citas por paciente
    pc = collections.Counter(r['derechohabiente_id'] for r in filas('cita'))
    if pc:
        v = sorted(pc.values(), reverse=True)
        n20 = max(1, int(0.2 * len(P.dh)))
        parte = sum(v[:n20]) / sum(v)
        fila('citas del 20 % de pacientes que más consulta', f'{parte:.1%}', 'la mayoría (≥ 50 %)', parte >= 0.5)
        fila('pacientes sin ninguna cita', f'{1 - len(pc) / len(P.dh):.1%}', 'informativo', None)
        fila('citas por paciente (máximo)', str(v[0]), '≥ 20 en los frecuentadores', v[0] >= 20)
    if ARGS.salida:
        with open(ARGS.salida.replace('.csv', '_extras.csv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['medida', 'medido', 'meta', 'cumple'])
            w.writerows(filas_)


def main():
    print(f'# Resultados — {D} — corte {CORTE}')
    P = Poblacion()
    poblacion_resumen(P)
    H = hogares(P)
    hogares_resumen(P, H)
    umf = umf_resumen(P)
    medir_cuotas(P, H, umf)
    extras(P)


main()

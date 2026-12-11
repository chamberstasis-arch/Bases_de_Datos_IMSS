"""Balance de población del paso C1 (plan_por_etapas.md §9, §14.2 G1 y §16 Q3; plan_aleatorizacion.md §4.1 y §4.3).

Cuadra, ANTES de generar (paso D3), las cuotas de `margenes.csv` con la pirámide de edades: dado un número N de
personas, calcula cuántos hogares y beneficiarios salen, qué edades tienen y si se cumplen los criterios de G1 y D10.
No toca la base, ni el generador, ni `margenes.csv`: lee las cuotas, hace cuentas y escribe en pantalla.

Uso (un solo proceso; conviene con nice):
    nice python3 Desarrollo/nuevos-alcances/preparacion/balance_poblacion.py
    nice python3 ... --n 5000 20000 1000000          # tamaños que se imprimen (por omisión esos tres)
    nice python3 ... --param estudia_16_25=0.6 bajas_pct=0.17   # cambia supuestos (ver SUPUESTOS)
    nice python3 ... --sin-sensibilidad              # omite la tabla de sensibilidad
    nice python3 ... --simular 20000                 # contrasta el cálculo exacto con un sorteo de N personas

Cómo se cuenta (todo en esperanza matemática, sin azar, así que no depende de una semilla):
  1. Titulares T = asegurados + pensionados vigentes. PE = `margenes.csv` (13.1 %); entre los demás, las modalidades
     (32 al 30 %, 40 al 1.4767 %...). Solo admiten beneficiarios las modalidades con `permite_beneficiarios = true`
     (catálogo de modalidades; no la 32 ni la 40) y los pensionados: ese es el conjunto de hogares.
  2. Cada hogar toma pareja, hijos vigentes y ascendientes según las cuotas por edad del titular (D13).
  3. La edad de cada beneficiario sale de la del titular: el hijo, de la edad que tenía el progenitor al nacer (y de
     que siga siendo vigente: HIJO < 16, HEST de 16 a 25 solo si estudia, HINC a cualquier edad); el ascendiente, de
     la edad del progenitor al nacer el titular y de que siga vivo; la pareja, de una diferencia de edad.
  4. Los estudiantes de la modalidad 32 que son hijos de familias (D10, 70 %) son los HEST de esos hogares: son la
     MISMA persona con dos registros, así que se cuentan una sola vez y se comparan con los HEST disponibles.
  5. Personas vivas sin vínculo vigente (bajas): un porcentaje de N con su propia edad (parámetro).

Criterios (plan_por_etapas §14.2, G1): 0–14 años entre 20 y 25 %; 60 y más entre 12 y 18 %; 90 y más, 0.6 % o menos;
HEST suficientes para los estudiantes que deben salir de familias. Se miden sobre personas VIVAS por CURP (el
medidor de hoy cuenta también a los fallecidos con la edad que tendrían, y eso infla el 90 y más).
"""
import argparse
import ast
import collections
import copy
import csv
import math
import random
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
MARGENES = RAIZ / 'Desarrollo' / 'nuevos-alcances' / 'margenes.csv'
CATALOGO_MODALIDAD = RAIZ / 'datos' / 'catalogos' / 'afiliacion' / 'modalidad.csv'

# --------------------------------------------------------------------------------------------------------------------
# Supuestos (todos se pueden cambiar con --param nombre=valor). Ninguno viene de una fuente verificada: son criterio.
# --------------------------------------------------------------------------------------------------------------------
SUPUESTOS = {
    # Edades de los titulares que cotizan (modalidades distintas de 32 y PE): pesos por banda (suman 1 al normalizar).
    'activos_bandas': ((18, 24, 0.14), (25, 34, 0.30), (35, 44, 0.25), (45, 54, 0.17), (55, 64, 0.14)),
    # Pensionados (PE): pesos por banda. El generador de hoy los pone de 60 a 92.
    'pe_bandas': ((55, 59, 0.04), (60, 64, 0.20), (65, 69, 0.27), (70, 74, 0.22), (75, 79, 0.14), (80, 84, 0.08),
                  (85, 89, 0.045), (90, 94, 0.005)),
    # Estudiantes de la 32 que NO son hijos de familias (posgrado, becarios, viven solos): pesos por banda.
    'sueltos_bandas': ((16, 19, 0.30), (20, 24, 0.50), (25, 30, 0.20)),
    # Edad del progenitor al nacer el hijo (normal truncada): madre y padre; el titular es hombre con esta probabilidad.
    'madre_al_nacer': (26.5, 5.8, 15, 45),            # media, desviación, mínimo, máximo
    'padre_al_nacer': (29.5, 6.5, 16, 60),
    'titular_hombre': 0.58,
    # Edad del progenitor al nacer el titular (para los ascendientes): igual que arriba por omisión.
    'madre_al_nacer_titular': None,                    # None = la misma que arriba
    'padre_al_nacer_titular': None,
    # Gompertz de supervivencia: S(x) = exp(-(A/B)(e^(Bx) - 1)). Mediana de vida ≈ 78 años, 90+ ≈ 11 % de los nacidos.
    'gompertz_A': 4.0e-5,
    'gompertz_B': 0.095,
    'edad_maxima': 105,                                # D6: edades de 0 a 105
    # Qué parte de los de 16 a 25 años estudia (promedio simple de las 10 edades). La forma por edad es fija y se
    # escala; con 0.47 sale 90 % a los 16 y 8 % a los 25.
    'estudia_16_25': 0.47,
    'forma_estudia': (0.90, 0.85, 0.70, 0.55, 0.48, 0.42, 0.35, 0.25, 0.15, 0.08),   # edades 16 a 25
    # HINC: probabilidad de que un hijo nacido tenga una incapacidad que dura toda la vida.
    'p_hinc': 0.010,
    # Pareja: edad de la pareja = edad del titular + N(media, desviación), al menos 18 y viva.
    'pareja_dif': (-1.0, 4.5),
    # Personas vivas sin vínculo vigente, como parte de N, y su pirámide (ex titulares, ex parejas, ex beneficiarios
    # adultos). Hoy (masiva reducida, 2 dic 2026): 17 %, casi todas de 15 a 59 años.
    'bajas_pct': 0.17,
    'bajas_bandas': ((0, 14, 0.01), (15, 24, 0.27), (25, 59, 0.68), (60, 89, 0.04)),
    # Criterios (G1, D10). El tope de HEST: qué parte de los HEST puede tener además registro de la 32.
    'criterio_0_14': (0.20, 0.25),
    'criterio_60': (0.12, 0.18),
    'criterio_90': 0.006,
    'tope_hest_con_32': 1.00,
    'aviso_hest': 0.90,                                # por encima de esto se avisa «justo»
    # Sobre quién se miden los porcentajes: 'todas' = personas vivas con y sin vínculo vigente (lo que cuenta el
    # medidor por CURP); 'vigentes' = solo quienes tienen hoy una afiliación o un registro de beneficiario vigente.
    'base_criterio': 'todas',
}

GRUPOS_TITULAR = ((0, 24, 'menor de 25'), (25, 54, '25 a 54'), (55, 64, '55 a 64'), (65, 200, '65 y más'))
GRUPOS_CLAVE = ('menor de 25', '25 a 54', '55 a 64', '65 y más')


# --------------------------------------------------------------------------------------------------------------------
# Lectura de las cuotas
# --------------------------------------------------------------------------------------------------------------------
class Cuotas:
    """Las cuotas que usa el balance, leídas de `margenes.csv` (en proporción, no en por ciento)."""

    def __init__(self, ruta=MARGENES):
        with open(ruta, encoding='utf-8') as f:
            self.filas = list(csv.DictReader(f))
        self.pe = self._una('afiliacion', 'pensionados (PE) entre los asegurados vigentes')
        self.estudiantes_familia = self._una('afiliacion', 'estudiantes 32 que son hijos de familias') or 0.0
        self.hijos = {g: self._hijos(g) for g in GRUPOS_CLAVE}
        self.asc = {g: self._asc(g) for g in GRUPOS_CLAVE}
        self.pareja = {k: self._una('beneficiario', f'pareja vigente {k}') for k in ('CONY', 'CONC', 'UCIV')}
        self.sin_pareja = self._una('beneficiario', 'sin pareja vigente')
        self.con_hijos_sin_pareja = self._una('beneficiario', 'titular con hijos y sin pareja registrada')
        self.monoparental = self._una('beneficiario', 'monoparental de verdad (madre o padre solo)')
        self.mismo_sexo = self._una('beneficiario', 'pareja del mismo sexo')
        self.modalidades = {r['valor']: float(r['cuota_pct']) / 100 for r in self.filas
                            if r['tabla'] == 'afiliacion' and r['variable'].startswith('modalidad ')}
        self.domicilio = {r['valor']: float(r['cuota_pct']) / 100 for r in self.filas
                          if r['tabla'] == 'beneficiario' and r['variable'].startswith('domicilio propio ')}
        self.piso_domicilio = {r['valor']: float(r['piso_millon']) for r in self.filas
                               if r['tabla'] == 'beneficiario' and r['variable'].startswith('domicilio propio ')}
        self.piso_celda = self._piso('beneficiario', 'celda de hogar (pareja x hijos x ascendientes)')
        self.piso_mismo_sexo = self._piso('beneficiario', 'pareja del mismo sexo')
        self.pisos_hijos = {}
        for r in self.filas:
            if r['tabla'] == 'beneficiario' and r['variable'].startswith('hijos vigentes ') and r['piso_millon']:
                self.pisos_hijos[r['valor']] = float(r['piso_millon'])
        self.p90 = self._una('derechohabiente', 'personas de 90 años y más (máximo)')
        self.sin_hijos_25_54 = self.hijos['25 a 54'][0]

    def _fila(self, tabla, inicio):
        for r in self.filas:
            if r['tabla'] == tabla and r['variable'].startswith(inicio):
                return r
        raise SystemExit(f'margenes.csv: no encuentro «{tabla} / {inicio}»')

    def _una(self, tabla, inicio):
        return float(self._fila(tabla, inicio)['cuota_pct']) / 100

    def _piso(self, tabla, inicio):
        return float(self._fila(tabla, inicio)['piso_millon'])

    def _grupo(self, prefijo, g):
        sufijo = {'menor de 25': '(titular menor de 25)', '25 a 54': '(titular 25 a 54)',
                  '55 a 64': '(titular 55 a 64)', '65 y más': '(titular 65 y más)'}[g]
        return [r for r in self.filas if r['tabla'] == 'beneficiario' and r['variable'].startswith(prefijo)
                and r['variable'].endswith(sufijo)]

    def _hijos(self, g):
        """{número de hijos: cuota}; «5+» se reparte como 5 (el plan no lo abre y lo trata como 5 o más)."""
        d = {}
        for r in self._grupo('hijos vigentes', g):
            k = int(r['valor'].rstrip('+'))
            d[k] = d.get(k, 0.0) + float(r['cuota_pct']) / 100
        return d

    def _asc(self, g):
        d = {}
        for r in self._grupo('ascendientes:', g):
            d[r['valor']] = float(r['cuota_pct']) / 100
        return d


def modalidades_sin_beneficiarios():
    sin = set()
    with open(CATALOGO_MODALIDAD, encoding='utf-8') as f:
        for r in csv.DictReader(f):
            if r['permite_beneficiarios'].strip().lower() != 'true':
                sin.add(r['clave'])
    return sin


# --------------------------------------------------------------------------------------------------------------------
# Demografía básica
# --------------------------------------------------------------------------------------------------------------------
def normal_truncada(media, sd, lo, hi):
    """{edad entera: peso} normal truncada y discretizada."""
    w = {x: math.exp(-0.5 * ((x - media) / sd) ** 2) for x in range(int(lo), int(hi) + 1)}
    s = sum(w.values())
    return {x: v / s for x, v in w.items()}


def mezcla(d1, d2, p1):
    d = {}
    for x, v in d1.items():
        d[x] = d.get(x, 0.0) + p1 * v
    for x, v in d2.items():
        d[x] = d.get(x, 0.0) + (1 - p1) * v
    return d


def bandas_a_edades(bandas):
    """((lo, hi, peso), ...) -> {edad: peso} uniforme dentro de la banda, normalizado."""
    tot = sum(b[2] for b in bandas)
    d = {}
    for lo, hi, p in bandas:
        n = hi - lo + 1
        for x in range(lo, hi + 1):
            d[x] = d.get(x, 0.0) + p / tot / n
    return d


class Demografia:
    def __init__(self, s):
        self.s = s
        self.A, self.B = s['gompertz_A'], s['gompertz_B']
        self.tope = s['edad_maxima']
        self.madre = normal_truncada(*s['madre_al_nacer'])
        self.padre = normal_truncada(*s['padre_al_nacer'])
        self.madre_t = normal_truncada(*(s['madre_al_nacer_titular'] or s['madre_al_nacer']))
        self.padre_t = normal_truncada(*(s['padre_al_nacer_titular'] or s['padre_al_nacer']))
        self.al_nacer_hijo = mezcla(self.padre, self.madre, s['titular_hombre'])   # edad del titular al nacer su hijo
        self.estudia = self._estudia()
        self._cache_hijo, self._cache_asc, self._cache_pareja = {}, {}, {}

    def S(self, x):
        return math.exp(-(self.A / self.B) * (math.exp(self.B * x) - 1))

    def _estudia(self):
        forma = self.s['forma_estudia']
        media = sum(forma) / len(forma)
        k = self.s['estudia_16_25'] / media
        return {16 + i: min(1.0, v * k) for i, v in enumerate(forma)}

    def edades_hijo(self, a):
        """{edad del hijo vigente: peso} para un titular de a años; las partes HIJO/HEST/HINC por separado."""
        if a in self._cache_hijo:
            return self._cache_hijo[a]
        p = self.s['p_hinc']
        hijo, hest, hinc = {}, {}, {}
        for c in range(0, a):
            f = self.al_nacer_hijo.get(a - c, 0.0)
            if not f:
                continue
            base = 1.0 if c < 16 else (self.estudia[c] if c <= 25 else 0.0)
            if base and c < 16:
                hijo[c] = (1 - p) * f * base
            elif base:
                hest[c] = (1 - p) * f * base
            hinc[c] = p * f
        tot = sum(hijo.values()) + sum(hest.values()) + sum(hinc.values())
        res = ({k: v / tot for k, v in hijo.items()}, {k: v / tot for k, v in hest.items()},
               {k: v / tot for k, v in hinc.items()}) if tot else ({}, {}, {})
        self._cache_hijo[a] = res
        return res

    def edades_asc(self, a, sexo):
        """{edad del ascendiente vivo: peso} del padre o de la madre de un titular de a años."""
        clave = (a, sexo)
        if clave in self._cache_asc:
            return self._cache_asc[clave]
        al_nacer = self.madre_t if sexo == 'MADR' else self.padre_t
        w = {}
        for g, f in al_nacer.items():
            x = a + g                               # edad del progenitor hoy
            if x > self.tope:
                continue
            w[x] = f * self.S(x) / self.S(g)         # sigue vivo desde que el titular nació
        tot = sum(w.values())
        res = {x: v / tot for x, v in w.items()} if tot else {}
        self._cache_asc[clave] = res
        return res

    def edades_pareja(self, a):
        if a in self._cache_pareja:
            return self._cache_pareja[a]
        m, sd = self.s['pareja_dif']
        w = {}
        for x in range(18, self.tope + 1):
            w[x] = math.exp(-0.5 * ((x - (a + m)) / sd) ** 2) * self.S(x)      # y que siga viva
        tot = sum(w.values())
        res = {x: v / tot for x, v in w.items()}
        self._cache_pareja[a] = res
        return res


def grupo_de(a):
    for lo, hi, nombre in GRUPOS_TITULAR:
        if lo <= a <= hi:
            return nombre


def grupo_edad_poblacion(x):
    return '0-14' if x < 15 else '15-59' if x < 60 else '60-89' if x < 90 else '90+'


# --------------------------------------------------------------------------------------------------------------------
# El balance por titular (todo se calcula por 1 titular y luego se escala)
# --------------------------------------------------------------------------------------------------------------------
def balance_por_titular(c, s, d=None):
    """Devuelve un dict con todo por 1 titular (T = 1). Las claves 'edades_*' son {edad: personas por titular}."""
    d = d or Demografia(s)
    sin = modalidades_sin_beneficiarios()
    pe = c.pe
    resto = 1 - pe                                   # los que cotizan (modalidades de la tabla)
    cuota_mod = c.modalidades
    suma = sum(cuota_mod.values())                   # debe ser 1 (la 10 va completa)
    t32 = resto * cuota_mod['32'] / suma
    t40 = resto * cuota_mod['40'] / suma
    sin_benef = resto * sum(v for k, v in cuota_mod.items() if k in sin) / suma
    activos_adm = resto - sin_benef                  # cotizantes que admiten beneficiarios
    t_adm_pe = pe

    # edades de los titulares
    act = bandas_a_edades(s['activos_bandas'])
    pen = bandas_a_edades(s['pe_bandas'])
    sueltos = bandas_a_edades(s['sueltos_bandas'])
    tit_adm = {}                                     # {edad: titulares por titular} que admiten beneficiarios
    for x, p in act.items():
        tit_adm[x] = tit_adm.get(x, 0.0) + activos_adm * p
    for x, p in pen.items():
        tit_adm[x] = tit_adm.get(x, 0.0) + t_adm_pe * p
    t_hogar = sum(tit_adm.values())

    # --- hogares: hijos, ascendientes y pareja por titular -----------------------------------------------------------
    R = {'t_hogar': t_hogar, 't32': t32, 't40': t40, 'pe': pe, 'activos_adm': activos_adm,
         'hijo': {}, 'hest': {}, 'hinc': {}, 'madr': {}, 'padr': {}, 'pareja': {}}
    nhij = {g: sum(k * q for k, q in c.hijos[g].items()) for g in GRUPOS_CLAVE}
    # reparto de las cuotas «ambos»: un padre y una madre
    por_grupo = {g: 0.0 for g in GRUPOS_CLAVE}
    sin_hijos_grupo = {g: 0.0 for g in GRUPOS_CLAVE}
    hogares_con_hijos = 0.0
    n_madr = n_padr = 0.0
    con_asc = 0.0
    sin_hijos_pe = 0.0
    hijos_total = 0.0
    for a, w in tit_adm.items():
        g = grupo_de(a)
        por_grupo[g] += w
        sin_hijos_grupo[g] += w * c.hijos[g].get(0, 0.0)
        hogares_con_hijos += w * (1 - c.hijos[g].get(0, 0.0))
        k = nhij[g]
        hijos_total += w * k
        hijo, hest, hinc = d.edades_hijo(a)
        for e, p in hijo.items():
            R['hijo'][e] = R['hijo'].get(e, 0.0) + w * k * p
        for e, p in hest.items():
            R['hest'][e] = R['hest'].get(e, 0.0) + w * k * p
        for e, p in hinc.items():
            R['hinc'][e] = R['hinc'].get(e, 0.0) + w * k * p
        asc = c.asc[g]
        pm = asc.get('MADR', 0) + asc.get('ambos', 0)
        pp = asc.get('PADR', 0) + asc.get('ambos', 0)
        n_madr += w * pm
        con_asc += w * (1 - asc.get('-', 0.0))
        n_padr += w * pp
        for e, p in d.edades_asc(a, 'MADR').items():
            R['madr'][e] = R['madr'].get(e, 0.0) + w * pm * p
        for e, p in d.edades_asc(a, 'PADR').items():
            R['padr'][e] = R['padr'].get(e, 0.0) + w * pp * p
        for tipo in ('CONY', 'CONC', 'UCIV'):
            q = c.pareja[tipo]
            for e, p in d.edades_pareja(a).items():
                R['pareja'].setdefault(tipo, {})
                R['pareja'][tipo][e] = R['pareja'][tipo].get(e, 0.0) + w * q * p
    R['por_grupo'] = por_grupo
    R['sin_hijos_grupo'] = sin_hijos_grupo
    R['hogares_con_hijos'] = hogares_con_hijos
    R['n_hijos'] = hijos_total
    R['n_madr'], R['n_padr'] = n_madr, n_padr
    R['hogares_con_asc'] = con_asc
    R['hijos_por_hogar'] = hijos_total / t_hogar
    R['tit_adm'] = tit_adm

    # --- estudiantes de la 32: los de familias son HEST de esos hogares ------------------------------------------------
    hest_total = sum(R['hest'].values())
    t32_fam = t32 * c.estudiantes_familia
    t32_sueltos = t32 - t32_fam
    R['hest_total'] = hest_total
    R['t32_fam'] = t32_fam
    R['t32_sueltos'] = t32_sueltos
    R['hest_usado'] = t32_fam / hest_total if hest_total else float('inf')
    # edades de los titulares fuera de hogar (32 sueltos, 40)
    R['edades_32_sueltos'] = {x: t32_sueltos * p for x, p in sueltos.items()}
    R['edades_40'] = {x: t40 * p for x, p in act.items()}
    R['edades_32_familia'] = {}        # = HEST (ya contados), con la edad de los HEST
    for e, v in R['hest'].items():
        R['edades_32_familia'][e] = v * (t32_fam / hest_total) if hest_total else 0.0

    # --- personas distintas vigentes (por titular) ---------------------------------------------------------------------
    personas = {}
    def suma(d_, f=1.0):
        for e, v in d_.items():
            personas[e] = personas.get(e, 0.0) + v * f
    suma(tit_adm)
    suma(R['edades_32_sueltos'])
    suma(R['edades_40'])
    # los 32 de familia ya están como HEST (misma persona con dos registros): no se suman otra vez
    suma(R['hijo']); suma(R['hest']); suma(R['hinc']); suma(R['madr']); suma(R['padr'])
    for tipo in R['pareja']:
        suma(R['pareja'][tipo])
    R['personas_vigentes'] = personas
    R['comp'] = {
        'titulares activos': {x: activos_adm * p for x, p in act.items()},
        'pensionados (PE)': {x: t_adm_pe * p for x, p in pen.items()},
        'estudiantes 32 sueltos': R['edades_32_sueltos'], 'continuación voluntaria (40)': R['edades_40'],
        'hijos (HIJO, HEST, HINC)': {e: R['hijo'].get(e, 0) + R['hest'].get(e, 0) + R['hinc'].get(e, 0)
                                     for e in set(R['hijo']) | set(R['hest']) | set(R['hinc'])},
        'madres y padres': {e: R['madr'].get(e, 0) + R['padr'].get(e, 0) for e in set(R['madr']) | set(R['padr'])},
        'parejas': {e: sum(v.get(e, 0) for v in R['pareja'].values()) for e in set().union(*R['pareja'].values())},
    }
    R['n_vigentes'] = sum(personas.values())
    # pareja: total por tipo
    R['n_pareja'] = {tipo: sum(v.values()) for tipo, v in R['pareja'].items()}
    R['n_hijo'], R['n_hest'], R['n_hinc'] = sum(R['hijo'].values()), sum(R['hest'].values()), sum(R['hinc'].values())
    R['n_madr_v'], R['n_padr_v'] = sum(R['madr'].values()), sum(R['padr'].values())
    return R


def mezclar_pirámide(R, s):
    """Con las bajas: personas vivas por 1 titular. Devuelve {'vigentes': {edad: p}, 'todas': {edad: p}}."""
    pv = R['personas_vigentes']
    nv = R['n_vigentes']
    b = s['bajas_pct']
    # N = nv_total + bajas, con bajas = b·N  =>  bajas = nv·b/(1-b)
    nb = nv * b / (1 - b) if b < 1 else 0.0
    bd = bandas_a_edades(s['bajas_bandas'])
    todas = dict(pv)
    for x, p in bd.items():
        todas[x] = todas.get(x, 0.0) + nb * p
    return todas, nb


def resumen(R, c, s):
    """Todas las cifras por 1 titular -> tasas y criterios."""
    todas, nb = mezclar_pirámide(R, s)
    N1 = sum(todas.values())                          # personas vivas por 1 titular
    def parte(d_, lo, hi):
        return sum(v for e, v in d_.items() if lo <= e <= hi)
    out = {}
    for nombre, dic, total in (('todas', todas, N1), ('vigentes', R['personas_vigentes'], R['n_vigentes'])):
        out[nombre] = {'0-14': parte(dic, 0, 14) / total, '60+': parte(dic, 60, 200) / total,
                       '90+': parte(dic, 90, 200) / total, '15-59': parte(dic, 15, 59) / total}
    out['t_por_N'] = 1 / N1
    out['N1'] = N1
    out['bajas_por_titular'] = nb
    out['hest_usado'] = R['hest_usado']
    lo14, hi14 = s['criterio_0_14']
    lo60, hi60 = s['criterio_60']
    o = out[s['base_criterio']]
    out['ok_0_14'] = lo14 <= o['0-14'] <= hi14
    out['ok_60'] = lo60 <= o['60+'] <= hi60
    out['ok_90'] = o['90+'] <= s['criterio_90']
    out['ok_hest'] = R['hest_usado'] <= s['tope_hest_con_32']
    out['ok'] = out['ok_0_14'] and out['ok_60'] and out['ok_90'] and out['ok_hest']
    return out


# --------------------------------------------------------------------------------------------------------------------
# Salida
# --------------------------------------------------------------------------------------------------------------------
def pct(x, d=1):
    return f'{100 * x:.{d}f} %'


def entero(x):
    return f'{x:,.0f}'


def estado(ok):
    return 'cumple' if ok else 'NO CUMPLE'


def tabla(filas, enc, alinea=None):
    ancho = [max(len(str(x)) for x in col) for col in zip(enc, *filas)]
    alinea = alinea or ['<'] + ['>'] * (len(enc) - 1)
    def linea(f):
        return '| ' + ' | '.join(f'{str(x):{a}{w}}' for x, a, w in zip(f, alinea, ancho)) + ' |'
    sep = '|' + '|'.join(('-' * (w + 1) + ':') if a == '>' else (':' + '-' * (w + 1)) for a, w in zip(alinea, ancho)) + '|'
    return '\n'.join([linea(enc), sep] + [linea(f) for f in filas])


def informe_n(R, r, c, s, N):
    T = N * r['t_por_N']
    f = lambda v: entero(v * T)
    out = []
    out.append(f'### N = {entero(N)} personas vivas\n')
    sin_f = sum(R['sin_hijos_grupo'].values())
    filas = [
        ('Titulares (asegurados y pensionados vigentes)', f(1)),
        ('  que admiten beneficiarios = hogares', f(R['t_hogar'])),
        ('  pensionados (PE)', f(R['pe'])),
        ('  estudiantes 32 (de familias + sueltos)', f(R['t32'])),
        ('  continuación voluntaria (40)', f(R['t40'])),
        ('Hogares con al menos un hijo vigente', f(R['hogares_con_hijos'])),
        ('Hogares sin hijos vigentes', f(sin_f)),
    ]
    out.append(tabla(filas, ('Concepto', 'Personas')))
    out.append('')
    par = [('CONY (esposa/o)', R['n_pareja']['CONY']), ('CONC (concubina/o)', R['n_pareja']['CONC']),
           ('UCIV (unión civil)', R['n_pareja']['UCIV']), ('HIJO (menor de 16)', R['n_hijo']),
           ('HEST (16 a 25, estudia)', R['n_hest']), ('HINC (incapacitado)', R['n_hinc']),
           ('MADR (madre)', R['n_madr_v']), ('PADR (padre)', R['n_padr_v'])]
    tot = sum(v for _, v in par)
    out.append(tabla([(n, f(v), f'{v / R["t_hogar"]:.3f}') for n, v in par] + [('**Beneficiarios vigentes**', f(tot), f'{tot / R["t_hogar"]:.3f}')],
                     ('Parentesco', 'Beneficiarios', 'Por hogar')))
    out.append('')
    todas, nb = mezclar_pirámide(R, s)
    pv = R['personas_vigentes']
    def grupos(dic):
        return [sum(v for e, v in dic.items() if lo <= e <= hi) for lo, hi in ((0, 14), (15, 59), (60, 89), (90, 200))]
    gv, gt = grupos(pv), grupos(todas)
    nom = ('0 a 14', '15 a 59', '60 a 89', '90 y más')
    filas = [(n, f(a), pct(a / sum(gv)), f(b), pct(b / sum(gt))) for n, a, b in zip(nom, gv, gt)]
    filas.append(('Total', f(sum(gv)), '100 %', f(sum(gt)), '100 %'))
    out.append(tabla(filas, ('Edad', 'Vigentes', '%', 'Vivas (con bajas)', '%')))
    out.append('')
    ven = r['todas']
    lo14, hi14 = s['criterio_0_14']
    lo60, hi60 = s['criterio_60']
    out.append(tabla([
        ('0 a 14 años', f'{pct(lo14, 0)} a {pct(hi14, 0)}', pct(ven['0-14']), pct(r['vigentes']['0-14']), estado(r['ok_0_14'])),
        ('60 años y más', f'{pct(lo60, 0)} a {pct(hi60, 0)}', pct(ven['60+']), pct(r['vigentes']['60+']), estado(r['ok_60'])),
        ('90 años y más', f'{pct(s["criterio_90"])} o menos', pct(ven['90+'], 2), pct(r['vigentes']['90+'], 2), estado(r['ok_90'])),
    ], ('Criterio G1', 'Meta', 'Vivas', 'Vigentes', 'Resultado'), ['<', '>', '>', '>', '>']))
    out.append('')
    hest = R['hest_total'] * T
    need = R['t32_fam'] * T
    marca = estado(r['ok_hest'])
    if r['ok_hest'] and r['hest_usado'] > s['aviso_hest']:
        marca = 'cumple, justo'
    out.append(tabla([
        ('HEST disponibles en los hogares', entero(hest)),
        ('Estudiantes 32 que deben salir de familias (70 % de la 32)', entero(need)),
        ('Estudiantes 32 sueltos (30 %)', entero(R['t32_sueltos'] * T)),
        ('Parte de los HEST que tendría que ser también de la 32', f'{pct(r["hest_usado"])} ({marca})'),
    ], ('HEST contra estudiantes (D10)', 'Valor')))
    out.append('')
    filas = []
    for g in GRUPOS_CLAVE:
        base = R['por_grupo'][g]
        filas.append((g, f(base), pct(base / R['t_hogar']), f(R['sin_hijos_grupo'][g]), pct(c.hijos[g].get(0, 0.0), 0)))
    todos_sin = R['t32'] + R['t40']
    filas.append(('Total hogares', f(R['t_hogar']), '100 %', f(sin_f), pct(sin_f / R['t_hogar'])))
    sh_pe = sum(w * c.hijos[grupo_de(x)].get(0, 0.0) for x, w in
                ((x, R['pe'] * p) for x, p in bandas_a_edades(s['pe_bandas']).items()))
    filas.append(('  de ellos, pensionados', f(R['pe']), pct(R['pe'] / R['t_hogar']), f(sh_pe), pct(sh_pe / R['pe'])))
    sh_act = sin_f - sh_pe
    filas.append(('  de ellos, cotizantes (sin pensionados)', f(R['activos_adm']), pct(R['activos_adm'] / R['t_hogar']),
                  f(sh_act), pct(sh_act / R['activos_adm'])))
    filas.append(('Todos los titulares (con la 32 y la 40, que no admiten beneficiarios)', f(1), '', f(sin_f + todos_sin), pct((sin_f + todos_sin) / 1.0)))
    out.append(tabla(filas, ('Titulares sin hijos por edad', 'Hogares', 'Parte', 'Sin hijos', 'Cuota')))
    return '\n'.join(out)


def sens(c, base, filas_cfg):
    """Corre el balance con cada cambio de supuesto (uno a la vez) y devuelve filas de tabla."""
    res = []
    for etiqueta, cambio in filas_cfg:
        s = copy.deepcopy(base)
        s.update(cambio)
        R = balance_por_titular(c, s)
        r = resumen(R, c, s)
        o = r[s['base_criterio']]
        res.append((etiqueta, pct(o['0-14']), pct(o['60+']), pct(o['90+'], 2), pct(r['hest_usado'], 0),
                    'sí' if r['ok'] else 'NO'))
    return res


def configuraciones(base):
    e = base['estudia_16_25']
    jov = ((18, 24, 0.20), (25, 34, 0.33), (35, 44, 0.24), (45, 54, 0.14), (55, 64, 0.09))
    vie = ((18, 24, 0.09), (25, 34, 0.24), (35, 44, 0.24), (45, 54, 0.20), (55, 64, 0.23))
    return [
        ('Supuestos centrales', {}),
        ('Estudia 16 a 25: 30 %', {'estudia_16_25': 0.30}),
        ('Estudia 16 a 25: 40 %', {'estudia_16_25': 0.40}),
        ('Estudia 16 a 25: 55 %', {'estudia_16_25': 0.55}),
        ('Estudia 16 a 25: 70 %', {'estudia_16_25': 0.70}),
        ('Bajas 0 %', {'bajas_pct': 0.0}),
        ('Bajas 5 %', {'bajas_pct': 0.05}),
        ('Bajas 17 % (la masiva de hoy)', {'bajas_pct': 0.17}),
        ('Bajas 20 %', {'bajas_pct': 0.20}),
        ('Titulares activos jóvenes (20 % menores de 25)', {'activos_bandas': jov}),
        ('Titulares activos mayores (23 % de 55 a 64)', {'activos_bandas': vie}),
        ('Padres 2 años más jóvenes al nacer el hijo', {'madre_al_nacer': (24.5, 5.8, 15, 45), 'padre_al_nacer': (27.5, 6.5, 16, 60)}),
        ('Padres 2 años mayores al nacer el hijo', {'madre_al_nacer': (28.5, 5.8, 15, 45), 'padre_al_nacer': (31.5, 6.5, 16, 60)}),
        ('Pensionados más jóvenes (sin 80 y más)', {'pe_bandas': ((55, 59, 0.06), (60, 64, 0.26), (65, 69, 0.30), (70, 74, 0.22), (75, 79, 0.16))}),
        ('Pensionados más viejos (con 90 y más)', {'pe_bandas': ((60, 64, 0.14), (65, 69, 0.22), (70, 74, 0.22), (75, 79, 0.18), (80, 84, 0.13), (85, 89, 0.08), (90, 94, 0.03))}),
        ('Sin bajas y sin HINC', {'bajas_pct': 0.0, 'p_hinc': 0.0}),
        ('Pesimista: bajas 17 %, estudia 30 %, activos mayores', {'bajas_pct': 0.17, 'estudia_16_25': 0.30, 'activos_bandas': vie}),
        ('Optimista: bajas 5 %, estudia 70 %, activos jóvenes', {'bajas_pct': 0.05, 'estudia_16_25': 0.70, 'activos_bandas': jov}),
    ]


def coherencia(R, c):
    """Revisa que las cuotas de hogar no se contradigan entre sí (marginales; no son pisos)."""
    out = []
    p_hij = R['hogares_con_hijos'] / R['t_hogar']
    p_sin = c.sin_pareja
    lo = max(0.0, p_hij + p_sin - 1)
    hi = min(p_hij, p_sin)
    out.append(('Con hijos y sin pareja (cuota 23 %): cota inferior y superior de los márgenes',
                f'{pct(lo)} a {pct(hi)}', pct(c.con_hijos_sin_pareja),
                'cabe' if lo <= c.con_hijos_sin_pareja <= hi else 'NO CABE'))
    out.append(('Monoparentales de verdad (10 %) no pasan de «con hijos y sin pareja» (23 %)', '',
                pct(c.monoparental), 'cabe' if c.monoparental <= c.con_hijos_sin_pareja else 'NO CABE'))
    p_sin_hij = 1 - p_hij
    sin_hij_sin_pareja = c.sin_pareja - c.con_hijos_sin_pareja
    out.append(('Sin hijos y sin pareja (33.5 % − 23 %) no pasa de los hogares sin hijos', pct(p_sin_hij),
                pct(sin_hij_sin_pareja), 'cabe' if 0 <= sin_hij_sin_pareja <= p_sin_hij else 'NO CABE'))
    return out


def pisos_millon(R, c, s):
    """Pisos del millón que dependen de la población: ¿alcanza la cuota? Filas: (piso, da, piso efectivo, mínimo, ok)."""
    r = resumen(R, c, s)
    T = 1_000_000 * r['t_por_N']
    base_25_54 = R['por_grupo']['25 a 54'] * T
    out = []
    celdas = 16 * c.piso_celda                       # 4 parejas x 4 combinaciones de ascendientes, cada una con su piso
    for k in range(0, 11):
        n = sum(R['por_grupo'][g] * c.hijos[g].get(k, 0.0) for g in GRUPOS_CLAVE) * T
        piso_fila = c.pisos_hijos.get(str(k), 0.0)
        efectivo = max(piso_fila, celdas)
        if efectivo <= 0 or (n >= efectivo * 1.5 and k < 5):
            continue
        # cuota mínima de 25 a 54 si fuera la única que aporta (en 25 a 54 viven los pisos de 5 o más)
        otros = n - c.hijos['25 a 54'].get(k, 0.0) * base_25_54
        minimo = max(0.0, (efectivo - otros) / base_25_54)
        out.append((f'hogares con {k} hijos: piso de la fila {entero(piso_fila)} y {entero(celdas)} de las 16 celdas',
                    entero(n), entero(efectivo), pct(minimo, 2), 'ok' if n >= efectivo else 'FALTA'))
    pareja = sum(R['n_pareja'].values()) * T
    ms = pareja * c.mismo_sexo
    out.append(('parejas del mismo sexo (2 % de las parejas)', entero(ms), entero(c.piso_mismo_sexo), '',
                'ok' if ms >= c.piso_mismo_sexo else 'FALTA'))
    cuenta = {'CONY': R['n_pareja']['CONY'], 'UCIV': R['n_pareja']['UCIV'], 'HIJO': R['n_hijo'], 'HEST': R['n_hest'],
              'HINC': R['n_hinc']}
    for par, base in cuenta.items():
        n = base * T * c.domicilio[par]
        piso = c.piso_domicilio[par]
        out.append((f'domicilio propio {par} ({pct(c.domicilio[par], 0)} de {entero(base * T)})', entero(n), entero(piso),
                    pct(piso / (base * T), 2), 'ok' if n >= piso else 'FALTA'))
    return out


# --------------------------------------------------------------------------------------------------------------------
# De dónde sale cada grupo de edad
# --------------------------------------------------------------------------------------------------------------------
def origen(R, s, r):
    """Puntos de porcentaje de las personas vivas que aporta cada origen a 0–14, 60 y más y 90 y más."""
    N1 = r['N1']
    bd = bandas_a_edades(s['bajas_bandas'])
    nb = r['bajas_por_titular']
    comp = dict(R['comp'])
    comp['bajas (sin vínculo vigente)'] = {x: nb * p for x, p in bd.items()}
    filas = []
    for nombre, dic in comp.items():
        f = lambda lo, hi: sum(v for e, v in dic.items() if lo <= e <= hi) / N1
        filas.append((nombre, pct(f(0, 14)), pct(f(60, 200)), pct(f(90, 200), 2)))
    return filas


# --------------------------------------------------------------------------------------------------------------------
# Ajuste mínimo de cuotas de hijos
# --------------------------------------------------------------------------------------------------------------------
def violacion(r, s, margen):
    """Cuánto se sale de los criterios (en fracción de N), con `margen` de holgura hacia adentro."""
    lo14, hi14 = s['criterio_0_14']
    lo60, hi60 = s['criterio_60']
    o = r[s['base_criterio']]
    v = max(0.0, o['0-14'] - (hi14 - margen)) + max(0.0, (lo14 + margen) - o['0-14'])
    v += max(0.0, o['60+'] - (hi60 - margen)) + max(0.0, (lo60 + margen) - o['60+'])
    v += max(0.0, o['90+'] - (s['criterio_90'] - margen / 10))
    return v


def movimientos(c):
    """Pasos posibles de una cuota de hijos (grupo, de k, a k±1). No toca el 0 de 25 a 54 ni los pisos (5 o más)."""
    mov = []
    for g in GRUPOS_CLAVE:
        ks = sorted(c.hijos[g])
        for k in ks[1:]:                                  # par (k-1, k)
            if g == '25 a 54' and (k - 1 < 1 or k > 4):   # el 0 es el 18 %; 5 o más tienen piso
                continue
            mov.append((g, k - 1, k))
    return mov


def ajuste_minimo(c, s, margen=0.005, paso=0.005, tope_clase=0.03, max_iter=400):
    """Mueve cuota entre clases vecinas de hijos hasta que se cumplan 0–14, 60+ y 90+ con `margen` de holgura.

    Cada paso mueve `paso` de cuota (0.5 puntos) entre dos clases vecinas del mismo grupo de edad del titular y elige el
    que más reduce lo que falta; ninguna clase cambia más de `tope_clase` (3 puntos) en total. Como el efecto es casi
    lineal, esto da el menor número de puntos movidos con esas reglas. Devuelve (cuotas nuevas, cambios, resultado)."""
    c2 = copy.deepcopy(c)
    d = Demografia(s)
    original = {g: dict(c.hijos[g]) for g in GRUPOS_CLAVE}
    mov = movimientos(c2)

    def evaluar(cc):
        R_ = balance_por_titular(cc, s, d)
        r_ = resumen(R_, cc, s)
        return violacion(r_, s, margen), R_, r_

    v, R_, r_ = evaluar(c2)
    for _ in range(max_iter):
        if v <= 1e-9:
            break
        mejor = None
        for g, a, b in mov:
            for de, a_ in ((b, a), (a, b)):                    # bajar (b -> a) o subir (a -> b)
                if c2.hijos[g].get(de, 0.0) < paso - 1e-12:
                    continue
                if abs(c2.hijos[g][de] - paso - original[g][de]) > tope_clase + 1e-12 or \
                        abs(c2.hijos[g][a_] + paso - original[g][a_]) > tope_clase + 1e-12:
                    continue
                c2.hijos[g][de] -= paso
                c2.hijos[g][a_] += paso
                v2, _, _ = evaluar(c2)
                c2.hijos[g][de] += paso
                c2.hijos[g][a_] -= paso
                if mejor is None or v2 < mejor[0] - 1e-12:
                    mejor = (v2, g, de, a_)
        if mejor is None or mejor[0] >= v - 1e-12:
            break
        _, g, de, a_ = mejor
        c2.hijos[g][de] = round(c2.hijos[g][de] - paso, 6)
        c2.hijos[g][a_] = round(c2.hijos[g][a_] + paso, 6)
        v, R_, r_ = evaluar(c2)
    cambios = []
    for g in GRUPOS_CLAVE:
        for k in sorted(c2.hijos[g]):
            dlt = c2.hijos[g][k] - original[g][k]
            if abs(dlt) > 1e-9:
                cambios.append((g, k, original[g][k], c2.hijos[g][k], dlt))
    return c2, cambios, (v, R_, r_)


def informe_ajuste(c, s, titulo, margen=0.005):
    R0 = balance_por_titular(c, s)
    r0 = resumen(R0, c, s)
    o0 = r0[s['base_criterio']]
    out = [f'#### {titulo}\n']
    if r0['ok']:
        out.append(f'Sin ajuste: todo cumple (0–14 {pct(o0["0-14"])}, 60 y más {pct(o0["60+"])}, '
                   f'90 y más {pct(o0["90+"], 2)}, HEST usados {pct(r0["hest_usado"], 0)}).')
        return '\n'.join(out)
    for tope in (0.03, 0.08):                     # primero hasta 3 puntos por clase; si no alcanza, hasta 8
        c2, cambios, (v, R2, r2) = ajuste_minimo(c, s, margen, tope_clase=tope)
        if v <= 1e-9:
            break
    o = r2[s['base_criterio']]
    out.append(f'Antes: 0–14 {pct(o0["0-14"])}, 60 y más {pct(o0["60+"])}, 90 y más {pct(o0["90+"], 2)}, '
               f'HEST usados {pct(r0["hest_usado"], 0)}. Después: 0–14 {pct(o["0-14"])}, 60 y más {pct(o["60+"])}, '
               f'90 y más {pct(o["90+"], 2)}, HEST usados {pct(r2["hest_usado"], 0)}'
               + ('.' if v <= 1e-9 else f' (no alcanza con estos movimientos; falta {pct(v)}).'))
    out.append('')
    mov = sum(x[4] for x in cambios if x[4] > 0)
    out.append(tabla([(g, k, pct(a_, 1), pct(max(0.0, b_), 1), f'{100 * dlt:+.1f}') for g, k, a_, b_, dlt in cambios],
                     ('Edad del titular', 'Hijos', 'Cuota hoy', 'Cuota propuesta', 'Puntos'), ['<', '>', '>', '>', '>']))
    out.append(f'\nPuntos de cuota movidos en total: {100 * mov:.1f} (tope por clase: {100 * tope:.0f}). Sin hijos de 25 a 54 años: '
               f'{pct(c2.hijos["25 a 54"][0], 1)} (no se toca).')
    return '\n'.join(out)


# --------------------------------------------------------------------------------------------------------------------
# Ventanas de los supuestos donde se cumple todo
# --------------------------------------------------------------------------------------------------------------------
def ventana(c, s, clave, valores):
    """Recorre `valores` del supuesto `clave` y devuelve el rango (mín, máx) donde se cumple todo, o None."""
    ok = []
    for v in valores:
        s2 = dict(s)
        s2[clave] = v
        ok.append((v, resumen(balance_por_titular(c, s2), c, s2)['ok']))
    buenos = [v for v, o in ok if o]
    return (min(buenos), max(buenos)) if buenos else None


def propuesta_pisos(c, s, bajas=0.20, holgura=1.10):
    """Ajuste mínimo para los pisos del millón que la cuota no alcanza, con las bajas más altas de la ventana (menos
    titulares por persona, así que es el caso más exigente). Devuelve (filas, cuotas nuevas)."""
    s2 = dict(s)
    s2['bajas_pct'] = bajas
    R = balance_por_titular(c, s2)
    r = resumen(R, c, s2)
    T = 1_000_000 * r['t_por_N']
    base = R['por_grupo']['25 a 54'] * T
    celdas = 16 * c.piso_celda
    c2 = copy.deepcopy(c)
    filas, tomado = [], 0.0
    for k in range(5, 11):
        n = sum(R['por_grupo'][g] * c.hijos[g].get(k, 0.0) for g in GRUPOS_CLAVE) * T
        efectivo = max(c.pisos_hijos.get(str(k), 0.0), celdas)
        if n >= efectivo:
            continue
        otros = n - c.hijos['25 a 54'][k] * base
        nueva = math.ceil(((efectivo * holgura - otros) / base) * 2000) / 2000       # a 0.05 puntos hacia arriba
        filas.append((f'25 a 54, {k} hijos', pct(c.hijos['25 a 54'][k], 2), pct(nueva, 2), f'{100 * (nueva - c.hijos["25 a 54"][k]):+.2f}'))
        tomado += nueva - c.hijos['25 a 54'][k]
        c2.hijos['25 a 54'][k] = nueva
    if tomado:
        c2.hijos['25 a 54'][3] = round(c.hijos['25 a 54'][3] - tomado, 6)           # se toma de 3 hijos (15 %)
        filas.append(('25 a 54, 3 hijos (compensa)', pct(c.hijos['25 a 54'][3], 2), pct(c2.hijos['25 a 54'][3], 2),
                      f'{-100 * tomado:+.2f}'))
    for par in ('CONY', 'UCIV', 'HIJO', 'HEST', 'HINC'):
        base_par = {'CONY': R['n_pareja']['CONY'], 'UCIV': R['n_pareja']['UCIV'], 'HIJO': R['n_hijo'], 'HEST': R['n_hest'],
                    'HINC': R['n_hinc']}[par] * T
        if base_par * c.domicilio[par] < c.piso_domicilio[par]:
            nueva = math.ceil(c.piso_domicilio[par] * holgura / base_par * 100) / 100  # a 1 punto hacia arriba
            filas.append((f'domicilio propio {par}', pct(c.domicilio[par], 0), pct(nueva, 0), f'{100 * (nueva - c.domicilio[par]):+.0f}'))
            c2.domicilio[par] = nueva
    return filas, c2


def hest_maximo(c, s):
    """Parte máxima de los estudiantes 32 que puede salir de familias, según cuánto estudie el de 16 a 25."""
    filas = []
    for e in (0.30, 0.35, 0.40, 0.47, 0.55, 0.70):
        s2 = dict(s)
        s2['estudia_16_25'] = e
        R = balance_por_titular(c, s2)
        filas.append((pct(e, 0), pct(R['hest_total'] / R['t32']), pct(c.estudiantes_familia * R['t32'] / R['hest_total'], 0)))
    return filas


def ventanas(c, s):
    filas = []
    b = ventana(c, s, 'bajas_pct', [i / 200 for i in range(0, 81)])
    e = ventana(c, s, 'estudia_16_25', [i / 100 for i in range(10, 101)])
    filas.append(('Bajas (parte de N sin vínculo vigente)', f'{pct(s["bajas_pct"], 0)}',
                  f'{pct(b[0])} a {pct(b[1])}' if b else 'ninguna'))
    filas.append(('Parte de los de 16 a 25 que estudia', f'{pct(s["estudia_16_25"], 0)}',
                  f'{pct(e[0], 0)} a {pct(e[1], 0)}' if e else 'ninguna'))
    return filas

# --------------------------------------------------------------------------------------------------------------------
# Contraste con un sorteo (opcional): mismas reglas, azar de verdad
# --------------------------------------------------------------------------------------------------------------------
def simular(c, s, hogares, semilla=1):
    """Sortea `hogares` titulares que admiten beneficiarios y cuenta a las personas de sus hogares por edad."""
    rnd = random.Random(semilla)
    d = Demografia(s)
    R = balance_por_titular(c, s)
    cache = {}

    def elegir(clave, dic):
        if clave not in cache:
            cache[clave] = tuple(zip(*dic.items()))
        xs, ws = cache[clave]
        return rnd.choices(xs, ws)[0]

    act = bandas_a_edades(s['activos_bandas'])
    pen = bandas_a_edades(s['pe_bandas'])
    p_pe = R['pe'] / R['t_hogar']
    n = collections.Counter()
    hest = 0
    for _ in range(hogares):
        a = elegir('pe', pen) if rnd.random() < p_pe else elegir('act', act)
        g = grupo_de(a)
        n[grupo_edad_poblacion(a)] += 1
        for _ in range(elegir(('k', g), c.hijos[g])):
            hijo, he, hi = d.edades_hijo(a)
            todo = {}
            for dic, tipo in ((hijo, 'HIJO'), (he, 'HEST'), (hi, 'HINC')):
                for e, q in dic.items():
                    todo[(e, tipo)] = q
            e, tipo = elegir(('h', a), todo)
            n[grupo_edad_poblacion(e)] += 1
            hest += tipo == 'HEST'
        m = elegir(('a', g), c.asc[g])
        for sexo in (('MADR',) if m == 'MADR' else ('PADR',) if m == 'PADR' else ('MADR', 'PADR') if m == 'ambos' else ()):
            n[grupo_edad_poblacion(elegir(('s', a, sexo), d.edades_asc(a, sexo)))] += 1
        u, acum = rnd.random(), 0.0
        for tipo in ('CONY', 'CONC', 'UCIV'):
            acum += c.pareja[tipo]
            if u < acum:
                n[grupo_edad_poblacion(elegir(('p', a), d.edades_pareja(a)))] += 1
                break
    return n, hest


def exacto_hogares(R):
    """Lo mismo que simula `simular`, en esperanza: solo titulares de los hogares y sus beneficiarios."""
    cuenta = collections.Counter()
    fuentes = [R['tit_adm'], R['hijo'], R['hest'], R['hinc'], R['madr'], R['padr']] + list(R['pareja'].values())
    for dic in fuentes:
        for e, v in dic.items():
            cuenta[grupo_edad_poblacion(e)] += v / R['t_hogar']
    return cuenta, R['n_hest'] / R['t_hogar']


# --------------------------------------------------------------------------------------------------------------------
def leer_param(items, base):
    s = copy.deepcopy(base)
    for it in items or []:
        if '=' not in it:
            raise SystemExit(f'--param espera nombre=valor, no «{it}»')
        k, v = it.split('=', 1)
        if k not in s:
            raise SystemExit(f'supuesto desconocido «{k}». Los hay: {", ".join(s)}')
        s[k] = ast.literal_eval(v)                      # números, tuplas y listas literales
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--n', nargs='+', type=int, default=[5000, 20000, 1000000])
    ap.add_argument('--param', nargs='*', help='supuesto=valor (se evalúa como literal de Python)')
    ap.add_argument('--margenes', default=str(MARGENES))
    ap.add_argument('--sin-sensibilidad', action='store_true', help='omite sensibilidad, ventanas y ajustes (lo lento)')
    ap.add_argument('--simular', type=int, metavar='HOGARES', help='contrasta con un sorteo de ese número de hogares')
    a = ap.parse_args()
    s = leer_param(a.param, SUPUESTOS)
    c = Cuotas(a.margenes)
    R = balance_por_titular(c, s)
    r = resumen(R, c, s)

    print('# Balance de población (paso C1)\n')
    print(f'Cuotas: {Path(a.margenes).name}. Supuestos: ' + '; '.join(
        f'{k} = {v}' for k, v in s.items() if k in ('estudia_16_25', 'bajas_pct', 'p_hinc', 'titular_hombre')) + '.\n')
    print('## Composición de los titulares\n')
    print(tabla([
        ('Pensionados (PE)', pct(c.pe, 2), pct(R['pe'] / R['t_hogar'])),
        ('Cotizantes que admiten beneficiarios', pct(R['activos_adm']), pct(R['activos_adm'] / R['t_hogar'])),
        ('Estudiantes 32 (no admiten)', pct(R['t32']), '—'),
        ('Continuación voluntaria 40 (no admite)', pct(R['t40']), '—'),
        ('**Hogares (admiten beneficiarios)**', pct(R['t_hogar']), '100 %'),
    ], ('Titulares', 'De todos los titulares', 'De los hogares')))
    print()
    print(tabla([(g, pct(R['por_grupo'][g] / R['t_hogar']), f'{sum(k * q for k, q in c.hijos[g].items()):.2f}',
                  pct(c.hijos[g].get(0, 0)), pct(sum(c.asc[g].get(x, 0) for x in ('MADR', 'PADR', 'ambos')))) for g in GRUPOS_CLAVE]
                + [('Todos', '100 %', f'{R["hijos_por_hogar"]:.2f}', pct(1 - R['hogares_con_hijos'] / R['t_hogar']),
                    pct(R['hogares_con_asc'] / R['t_hogar']))],
                ('Edad del titular', 'Parte de los hogares', 'Hijos vigentes por hogar', 'Sin hijos', 'Con ascendientes')))
    print()
    for N in a.n:
        print(informe_n(R, r, c, s, N))
        print()
    print('## De dónde sale cada grupo de edad (puntos de porcentaje de las personas vivas)\n')
    print(tabla(origen(R, s, r), ('Origen', '0 a 14', '60 y más', '90 y más')))
    print()
    print('## Coherencia de las cuotas de hogar\n')
    print(tabla(coherencia(R, c), ('Revisión', 'Rango posible', 'Cuota', 'Resultado'), ['<', '>', '>', '>']))
    print()
    print('## Pisos del millón que dependen de la población (N = 1,000,000)\n')
    print(tabla(pisos_millon(R, c, s), ('Piso', 'La cuota da', 'Piso efectivo', 'Cuota mínima', 'Resultado'),
                ['<', '>', '>', '>', '>']))
    print()
    if not a.sin_sensibilidad:
        print('## Sensibilidad (un supuesto a la vez; porcentajes sobre personas vivas)\n')
        print(tabla(sens(c, s, configuraciones(s)), ('Escenario', '0–14', '60 y más', '90 y más', 'HEST usados', 'Cumple todo'),
                    ['<', '>', '>', '>', '>', '>']))
        print()
        print('## Rango de cada supuesto donde se cumple todo (los demás en su valor central)\n')
        print(tabla(ventanas(c, s), ('Supuesto', 'Valor central', 'Cumple todo entre'), ['<', '>', '>']))
        print()
        filas_p, c_prop = propuesta_pisos(c, s)
        print('## Ajuste mínimo de los pisos del millón (con 20 % de bajas, el caso más exigente de la ventana)\n')
        if filas_p:
            print(tabla(filas_p, ('Cuota', 'Hoy', 'Propuesta', 'Puntos'), ['<', '>', '>', '>']))
            s20 = dict(s)
            s20['bajas_pct'] = 0.20
            R_p = balance_por_titular(c_prop, s20)
            r_p = resumen(R_p, c_prop, s20)
            r_c = resumen(balance_por_titular(c_prop, s), c_prop, s)
            print()
            print(f'Con la propuesta y las bajas centrales ({pct(s["bajas_pct"], 0)}): 0–14 {pct(r_c["todas"]["0-14"])}, '
                  f'60 y más {pct(r_c["todas"]["60+"])}, 90 y más {pct(r_c["todas"]["90+"], 2)}, HEST usados '
                  f'{pct(r_c["hest_usado"], 0)}; con 20 % de bajas: 0–14 {pct(r_p["todas"]["0-14"])}, '
                  f'60 y más {pct(r_p["todas"]["60+"])}. Sin hijos de 25 a 54: {pct(c_prop.hijos["25 a 54"][0], 0)}.')
            print()
            print('Pisos con la propuesta:')
            print()
            print(tabla(pisos_millon(R_p, c_prop, s20), ('Piso', 'La cuota da', 'Piso efectivo', 'Cuota mínima', 'Resultado'),
                        ['<', '>', '>', '>', '>']))
        else:
            print('Todos los pisos se alcanzan.')
        print()
        print('## Parte máxima de los estudiantes 32 que puede salir de familias (D10)\n')
        print(tabla(hest_maximo(c, s), ('Estudia (16 a 25)', 'Máximo (todos los HEST con registro 32)', 'Con el 70 % vigente se usa')))
        print()
        print('## Ajuste mínimo de cuotas de hijos (sin tocar el 0 de 25 a 54 ni los pisos de 5 o más hijos)\n')
        print(informe_ajuste(c, s, 'Con las bajas del escenario central'))
        for b in (0.10, 0.05):
            s2 = dict(s)
            s2['bajas_pct'] = b
            print()
            print(informe_ajuste(c, s2, f'Si las bajas fueran {pct(b, 0)} de las personas'))
        print()
    if a.simular:
        n, hest = simular(c, s, a.simular)
        exacto, hest_ex = exacto_hogares(R)
        tot = sum(n.values())
        tot_ex = sum(exacto.values())
        print(f'## Contraste con un sorteo de {a.simular:,} hogares (solo hogares: titulares que admiten y sus beneficiarios)\n')
        print(tabla([(k, entero(n[k]), pct(n[k] / tot), pct(exacto[k] / tot_ex)) for k in ('0-14', '15-59', '60-89', '90+')]
                    + [('HEST por hogar', f'{hest / a.simular:.3f}', '', f'{hest_ex:.3f}')],
                    ('Edad', 'Sorteo', '% sorteo', '% exacto')))


if __name__ == '__main__':
    main()

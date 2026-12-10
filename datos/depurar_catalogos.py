#!/usr/bin/env python3
"""Depura los catálogos de datos/fuentes (Parte-*.zip) y los deja, validados, en datos/catalogos/.

    python3 datos/depurar_catalogos.py              depura, escribe y valida
    python3 datos/depurar_catalogos.py --verificar  solo valida lo que ya está en datos/catalogos/

Fuentes: los Parte-*.zip de datos/fuentes/, que nunca se modifican, y datos/fuentes/complementos/, con lo que los zip
no traen y se escribe a mano (reglas de afiliación, clave RENAPO de cada estado, tiempos del triage). Nada se corrige
a mano en datos/catalogos/: se corrige aquí, con una regla que tiene nombre, y cada cambio queda en su bitacora.csv.
Documentación: docs/catalogos.md.

Tres salidas además de los catálogos:
    bitacora.csv       cada valor que se cambió: archivo, llave, columna, antes, después y la regla
    apartados/         filas que rompen una regla y no se pueden corregir sin una decisión; no se cargan
    observaciones.csv  lo dudoso que no rompe ninguna regla escrita; para revisar con el equipo

Al final se vuelven a leer los CSV escritos y se validan llaves, referencias, formatos y reglas de negocio. Si algo
no cumple, termina con error. Usa solo la biblioteca estándar de Python 3.9 o posterior.
"""
import argparse
import csv
import datetime as dt
import fnmatch
import io
import re
import shutil
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

AQUI = Path(__file__).resolve().parent            # datos/
RAIZ = AQUI.parent
FUENTES_DIR = AQUI / 'fuentes'                     # entregas del equipo (Parte-*.zip), sin tocar
COMPLEMENTOS = FUENTES_DIR / 'complementos'        # lo que se escribe a mano
SALIDA = AQUI / 'catalogos'                        # catálogos depurados: se regeneran completos
MARCA = '.generado_por_depurar'          # solo se borra una carpeta de salida que tenga esta marca

# Archivo de los zip (por su nombre, sin carpeta) → columnas que debe traer. Un cambio de formato detiene todo.
FUENTES = {
    'municipios': ('municipios.csv', 'clave_inegi,clave_estado,estado,clave_municipio,municipio'),
    'codigos_postales': ('codigos_postales.csv', 'codigo_postal,clave_inegi,municipio,estado,municipios_del_cp'),
    'patron': ('patron_*.csv', 'patron_id,rfc,razon_social,calle,numero_exterior,colonia,codigo_postal,ciudad,'
                               'municipio,estado,telefono,correo_electronico'),
    'registro_patronal': ('registro_patronal_*.csv', 'registro_patronal_id,patron_id,subdelegacion_id,numero_registro,'
                                                     'clase,fraccion,prima,estatus'),
    'afiliacion': ('afiliacion_*.csv', 'afiliacion_id,derechohabiente_id,registro_patronal_id,modalidad_clave,'
                                       'puesto_trabajo,fecha_alta,fecha_fin_vigencia,fecha_baja'),
    'puestos': ('puestos.csv', 'fila_origen,modalidad,actividad_imss,puesto,codigo,descripcion,division,'
                               'grupo_principal,subgrupo,nivel_codigo_sinco,alternativas_sinco'),
    'area_medica': ('*area_medica.csv', 'area_medica_id,nombre,descripcion,categoria,admite_camas'),
    'triage_colores': ('triage_colores.csv', 'color,signo,minimo,maximo'),
    'triage_gravedad': ('triage_gravedad.csv', 'gravedad,rojo,naranja,amarillo,verde,azul'),
    'signos_vitales': ('signos_vitales.csv', 'edad_min,edad_max,sistolica_min,sistolica_max,diastolica_min,'
                                             'diastolica_max,fc_min,fc_max,fr_min,fr_max'),
    'crecimiento': ('crecimiento.csv', 'sexo,edad,talla_cm'),
    'imc_menores': ('imc_menores.csv', 'sexo,edad,imc_menos1de,imc_mediana,imc_mas1de,imc_mas2de,imc_mas3de'),
    'obesidad': ('obesidad.csv', 'grado,imc_min,imc_max,peso'),
    'triage_glasgow': ('01_triage.csv', 'color,valor_minimo,valor_maximo'),   # sustituido por triage_colores
}

# Columnas de cada salida, en orden. La carpeta es la del archivo dentro de datos/catalogos/.
SALIDAS = {
    'geografia/estado': 'clave,nombre,clave_renapo',
    'geografia/municipio': 'clave,estado_clave,nombre',
    'geografia/codigo_postal': 'codigo_postal,municipio_clave',
    'organizacion/area_medica': 'area_medica_id,nombre,descripcion,categoria,admite_camas',
    'afiliacion/patron': FUENTES['patron'][1],
    'afiliacion/registro_patronal': FUENTES['registro_patronal'][1],
    'afiliacion/fraccion': 'fraccion,clase',
    'afiliacion/afiliacion': FUENTES['afiliacion'][1],
    'afiliacion/ocupacion_sinco': 'codigo,descripcion',
    'afiliacion/puesto': 'puesto,modalidad,actividad,codigo_sinco,alternativas_sinco,origen',
    'clinica/triage_color': 'color,prioridad,tiempo_maximo_min,fuente',
    'clinica/triage_signo': 'color,signo,minimo,maximo',
    'clinica/triage_gravedad': 'gravedad,color,porcentaje',
    'clinica/signos_normales_menores': FUENTES['signos_vitales'][1],
    'clinica/crecimiento': FUENTES['crecimiento'][1],
    'clinica/imc_menores': FUENTES['imc_menores'][1],
    'clinica/obesidad': 'grado,imc_min,imc_max,porcentaje',
    'reglas/modalidad': 'clave,regimen,registro,servicio_medico',
    'reglas/registro_grupo': 'orden,grupo,rfc,razon_social,modalidades',
    'reglas/parametros': 'nombre,valor,descripcion',
    'apartados/patron': 'motivo,' + FUENTES['patron'][1],
    'apartados/registro_patronal': 'motivo,' + FUENTES['registro_patronal'][1],
    'apartados/afiliacion': 'motivo,' + FUENTES['afiliacion'][1],
    'bitacora': 'archivo,llave,columna,antes,despues,regla',
    'observaciones': 'tipo,archivo,llave,detalle',
}

# Nombres de estado que no son los del INEGI y a cuál equivalen
ALIAS_ESTADO = {
    'Estado de México': 'México', 'Edo. de México': 'México', 'CDMX': 'Ciudad de México',
    'Distrito Federal': 'Ciudad de México', 'Veracruz': 'Veracruz de Ignacio de la Llave',
    'Michoacán': 'Michoacán de Ocampo', 'Coahuila': 'Coahuila de Zaragoza',
}
CATEGORIAS_AREA = ('medicina_familiar', 'consulta_externa', 'urgencias', 'hospitalizacion', 'laboratorio', 'gabinete',
                   'farmacia', 'administrativa')            # las del CHECK de area_medica.categoria
ESTATUS_REGISTRO = ('vigente', 'suspendido', 'baja')
# Signo del triage → columna de la base donde se guarda (signos_vitales o triage) y paso de su escala
SIGNOS_TRIAGE = {'glasgow': 1, 'saturacion_oxigeno': 1, 'frecuencia_cardiaca': 1, 'presion_sistolica': 1,
                 'temperatura': 0.1, 'glucosa': 1}
RENOMBRE_SIGNO = {'saturacion': 'saturacion_oxigeno'}
FEDERALES = r'^(Universidad Nacional Autónoma de México|Instituto Politécnico Nacional|Universidad Autónoma Metropolitana)$'
LARGO = {'rfc': 13, 'razon_social': 150, 'calle': 120, 'numero_exterior': 10, 'colonia': 80, 'ciudad': 80,
         'municipio': 80, 'estado': 40, 'telefono': 15, 'correo_electronico': 100, 'puesto_trabajo': 80}
RX_RFC = re.compile(r'^([A-ZÑ&]{3,4})(\d{2})(\d{2})(\d{2})([A-Z0-9]{3})$')   # el dígito final se revisa aparte
RX_CORREO = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
INFINITO = dt.date(9999, 12, 31)


# ------------------------------------------------------------------------------------------------ lectura y escritura
def limpiar(valor):
    """Texto en NFC, sin espacios al borde ni espacios repetidos."""
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFC', valor)).strip()


def leer_texto(texto, origen, encabezado=None):
    filas = list(csv.reader(io.StringIO(texto, newline='')))
    if not filas:
        raise SystemExit(f'✗ {origen} está vacío')
    columnas = [limpiar(c) for c in filas[0]]
    if encabezado and columnas != encabezado.split(','):
        raise SystemExit(f'✗ {origen}: las columnas cambiaron.\n  esperadas: {encabezado}\n  vienen:    {",".join(columnas)}')
    salida = []
    for n, fila in enumerate(filas[1:], 2):
        if not any(c.strip() for c in fila):
            continue
        if len(fila) != len(columnas):
            raise SystemExit(f'✗ {origen}, renglón {n}: {len(fila)} valores para {len(columnas)} columnas')
        salida.append({c: limpiar(v) for c, v in zip(columnas, fila)})
    return salida


def fuentes():
    """Lee los Parte-*.zip. Devuelve {fuente: filas} y la lista de CSV que no se procesan."""
    contenido = {}
    for ruta in sorted(FUENTES_DIR.glob('Parte-*.zip')):
        with zipfile.ZipFile(ruta) as z:
            for info in z.infolist():
                nombre = PurePosixPath(info.filename).name
                if info.is_dir() or not nombre.lower().endswith('.csv'):
                    continue
                if nombre in contenido:
                    raise SystemExit(f'✗ {nombre} viene dos veces ({contenido[nombre][0]} y {ruta.name}:{info.filename})')
                contenido[nombre] = (f'{ruta.name}:{info.filename}', z.read(info))
    if not contenido:
        raise SystemExit(f'✗ No hay ningún Parte-*.zip en {FUENTES_DIR}')
    datos, usados = {}, set()
    for clave, (patron, encabezado) in FUENTES.items():
        hallados = [n for n in contenido if fnmatch.fnmatch(n, patron)]
        if len(hallados) != 1:
            raise SystemExit(f'✗ Se esperaba un archivo «{patron}» en los zip y hay {len(hallados)}: {hallados}')
        origen, crudo = contenido[hallados[0]]
        datos[clave] = leer_texto(crudo.decode('utf-8-sig'), origen, encabezado)
        usados.add(hallados[0])
    return datos, sorted(set(contenido) - usados)


def leer_csv(ruta, encabezado=None):
    return leer_texto(ruta.read_text(encoding='utf-8-sig'), str(ruta.relative_to(RAIZ)), encabezado)


def escribir(tablas):
    if SALIDA.exists():
        if not (SALIDA / MARCA).exists():
            raise SystemExit(f'✗ {SALIDA} existe y no la creó este script: muévela antes de depurar')
        shutil.rmtree(SALIDA)
    for nombre, filas in tablas.items():
        ruta = SALIDA / f'{nombre}.csv'
        ruta.parent.mkdir(parents=True, exist_ok=True)
        columnas = SALIDAS[nombre].split(',')
        with open(ruta, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(columnas)
            w.writerows([fila[c] for c in columnas] for fila in filas)
    (SALIDA / MARCA).write_text('Carpeta generada por datos/depurar_catalogos.py: no se edita a mano, se regenera.\n', encoding='utf-8')


def leer_salida():
    return {n: leer_csv(SALIDA / f'{n}.csv', SALIDAS[n]) for n in SALIDAS}


# ------------------------------------------------------------------------------------------------ utilidades de dominio
VALOR_RFC = {**{str(i): i for i in range(10)}, **{c: 10 + i for i, c in enumerate('ABCDEFGHIJKLMN')}, '&': 24,
             **{c: 25 + i for i, c in enumerate('OPQRSTUVWXYZ')}, ' ': 37, 'Ñ': 38}


def digito_rfc(rfc):
    """Dígito verificador del RFC (algoritmo del SAT, módulo 11). Comprobado con los RFC reales de UNAM, IPN, IMSS…"""
    base = rfc[:-1].rjust(12)
    resto = 11 - sum(VALOR_RFC[c] * (13 - i) for i, c in enumerate(base)) % 11
    return '0' if resto == 11 else 'A' if resto == 10 else str(resto)


def fecha_rfc_valida(m):
    aa, mm, dd = int(m.group(2)), int(m.group(3)), int(m.group(4))
    for siglo in (1900, 2000):
        try:
            dt.date(siglo + aa, mm, dd)
            return True
        except ValueError:
            pass
    return False


def fecha(texto):
    return dt.date.fromisoformat(texto) if texto else None


def menos_anios(dia, n):
    try:
        return dia.replace(year=dia.year - n)
    except ValueError:                       # 29 de febrero
        return dia.replace(year=dia.year - n, day=28)


def fin_cobertura(a):
    """Fin del periodo cubierto (exclusivo): la baja o, si es antes, el fin de vigencia; como fn_fin_afiliacion."""
    return min(fecha(a['fecha_baja']) or INFINITO, fecha(a['fecha_fin_vigencia']) or INFINITO)


def traslapan(a, b):
    return fecha(a['fecha_alta']) < fin_cobertura(b) and fecha(b['fecha_alta']) < fin_cobertura(a)


def modalidad_del_registro(numero):
    return numero[8:10]                      # posiciones 9 y 10 del número de registro patronal


def grupo_patron(patron, grupos):
    for g in grupos:
        if (g['rfc'] and patron['rfc'] == g['rfc']) or (g['razon_social'] and re.search(g['razon_social'], patron['razon_social'])):
            return g
    return next(g for g in grupos if not g['rfc'] and not g['razon_social'])


def puesto_valido(modalidad, fraccion, puesto, reglas):
    """Misma regla que fn_puesto_valido: si la modalidad tiene puestos propios, uno de ellos (vacío = sin puesto); si
    no, uno general o uno de la actividad del patrón (inicio de la fracción del registro)."""
    propias = [x for x in reglas if x['modalidad'] == modalidad]
    if propias:
        return any(x['puesto'] == puesto for x in propias)
    return any(not x['modalidad'] and x['puesto'] == puesto and fraccion.startswith(x['actividad']) for x in reglas)


def continuacion_permitida(propias, alta, obligatorias, semanas, anios):
    """Misma regla que fn_continuacion_permitida (LSS art. 218): una baja del régimen obligatorio a más tardar el día
    del alta y, en los años previos a esa baja, al menos tantas semanas con alguna afiliación obligatoria."""
    bajas = [fecha(a['fecha_baja']) for a in propias
             if a['modalidad_clave'] in obligatorias and a['fecha_baja'] and fecha(a['fecha_baja']) <= alta]
    if not bajas:
        return False
    baja = max(bajas)
    desde, dias = menos_anios(baja, anios), set()
    for a in propias:
        if a['modalidad_clave'] in obligatorias and fecha(a['fecha_alta']) < baja:
            ini, fin = max(fecha(a['fecha_alta']), desde), min(fecha(a['fecha_baja']) or baja, baja)
            dias.update(ini + dt.timedelta(d) for d in range((fin - ini).days))
    return len(dias) >= semanas * 7


def prefijo_comun(textos):
    p = textos[0]
    for t in textos[1:]:
        while not t.startswith(p):
            p = p[:-1]
    return p


def numero(texto):
    return float(texto)


# ------------------------------------------------------------------------------------------------ depuración
class Depuracion:
    def __init__(self, datos):
        self.d = datos
        self.bitacora, self.observaciones = [], []
        self.apartados = {'patron': [], 'registro_patronal': [], 'afiliacion': []}
        comp = lambda n, enc: leer_csv(COMPLEMENTOS / f'{n}.csv', enc)
        self.modalidades = {m['clave']: m for m in comp('modalidad', SALIDAS['reglas/modalidad'])}
        self.grupos = sorted(comp('registro_grupo', SALIDAS['reglas/registro_grupo']), key=lambda g: int(g['orden']))
        self.parametros = comp('parametros', SALIDAS['reglas/parametros'])
        self.param = {p['nombre']: int(p['valor']) for p in self.parametros}
        self.renapo = comp('estado_renapo', 'clave,nombre,clave_renapo')
        self.colores = comp('triage_color', SALIDAS['clinica/triage_color'])

    def cambio(self, archivo, llave, columna, antes, despues, regla):
        self.bitacora.append(dict(archivo=archivo, llave=llave, columna=columna, antes=antes, despues=despues, regla=regla))

    def observar(self, tipo, archivo, llave, detalle):
        self.observaciones.append(dict(tipo=tipo, archivo=archivo, llave=llave, detalle=detalle))

    def apartar(self, tabla, fila, motivo, llave):
        self.apartados[tabla].append({'motivo': motivo, **fila})
        self.cambio(tabla, llave, '(fila)', 'cargada', 'apartada', motivo)

    # -------------------------------------------------------------------------------------------- geografía
    def geografia(self):
        mun = self.d['municipios']
        nombres = {}
        for r in mun:
            if r['clave_inegi'] != r['clave_estado'] + r['clave_municipio']:
                raise SystemExit(f'✗ municipios: la clave {r["clave_inegi"]} no es estado + municipio')
            if nombres.setdefault(r['clave_estado'], r['estado']) != r['estado']:
                raise SystemExit(f'✗ municipios: el estado {r["clave_estado"]} tiene dos nombres')
        renapo = {r['clave']: r for r in self.renapo}
        for clave, nombre in nombres.items():
            if clave not in renapo or renapo[clave]['nombre'] != nombre:
                raise SystemExit(f'✗ datos/fuentes/complementos/estado_renapo.csv no coincide con el INEGI en {clave} {nombre}')
        self.estado = [dict(clave=c, nombre=n, clave_renapo=renapo[c]['clave_renapo']) for c, n in sorted(nombres.items())]
        self.municipio = sorted((dict(clave=r['clave_inegi'], estado_clave=r['clave_estado'], nombre=r['municipio'])
                                 for r in mun), key=lambda r: r['clave'])
        por_clave = {m['clave']: m for m in self.municipio}
        self.codigo_postal = []
        for r in self.d['codigos_postales']:
            m = por_clave.get(r['clave_inegi'])
            if not m or m['nombre'] != r['municipio'] or nombres[m['estado_clave']] != r['estado']:
                raise SystemExit(f'✗ codigos_postales: el CP {r["codigo_postal"]} no coincide con municipios.csv')
            self.codigo_postal.append(dict(codigo_postal=r['codigo_postal'], municipio_clave=r['clave_inegi']))
        self.codigo_postal.sort(key=lambda r: r['codigo_postal'])
        # municipios_del_cp es 1 en todos: cada CP es de un solo municipio, y la columna sobra
        cuenta = Counter(r['codigo_postal'] for r in self.d['codigos_postales'])
        if any(int(r['municipios_del_cp']) != cuenta[r['codigo_postal']] for r in self.d['codigos_postales']):
            raise SystemExit('✗ codigos_postales: municipios_del_cp no coincide con las filas')
        self.nombre_estado = nombres
        self.clave_estado = {n: c for c, n in nombres.items()}
        self.cp_municipio = {r['codigo_postal']: r['municipio_clave'] for r in self.codigo_postal}
        self.cps_de = defaultdict(list)
        for r in self.codigo_postal:
            self.cps_de[r['municipio_clave']].append(r['codigo_postal'])
        self.municipios_por_nombre = defaultdict(list)
        for m in self.municipio:
            self.municipios_por_nombre[(m['estado_clave'], m['nombre'])].append(m['clave'])

    # -------------------------------------------------------------------------------------------- organización
    def organizacion(self):
        self.area_medica = sorted(self.d['area_medica'], key=lambda r: int(r['area_medica_id']))

    # -------------------------------------------------------------------------------------------- patrones y registros
    def patrones(self):
        self.patron = []
        for p in sorted(self.d['patron'], key=lambda r: int(r['patron_id'])):
            p = dict(p)
            llave = p['patron_id']
            estado = p['estado']
            if estado not in self.clave_estado:
                if estado not in ALIAS_ESTADO:
                    raise SystemExit(f'✗ patron {llave}: estado desconocido «{estado}» (agrégalo a ALIAS_ESTADO)')
                p['estado'] = ALIAS_ESTADO[estado]
                self.cambio('patron', llave, 'estado', estado, p['estado'], 'estado_nombre_inegi')
            claves = self.municipios_por_nombre.get((self.clave_estado[p['estado']], p['municipio']))
            if not claves:
                raise SystemExit(f'✗ patron {llave}: el municipio «{p["municipio"]}» no existe en {p["estado"]}')
            cp = p['codigo_postal']
            if self.cp_municipio.get(cp) not in claves:
                if len(claves) > 1:
                    raise SystemExit(f'✗ patron {llave}: municipio homónimo y CP que no lo aclara')
                nuevo = min(self.cps_de[claves[0]], key=lambda c: (abs(int(c) - int(cp)), c))
                regla = 'cp_inexistente' if cp not in self.cp_municipio else 'cp_de_otro_municipio'
                p['codigo_postal'] = nuevo
                self.cambio('patron', llave, 'codigo_postal', cp, nuevo, regla)
            m = RX_RFC.match(p['rfc'])
            if not m or not fecha_rfc_valida(m):
                raise SystemExit(f'✗ patron {llave}: RFC con formato o fecha inválidos: {p["rfc"]}')
            digito = digito_rfc(p['rfc'])
            if p['rfc'][-1] != digito:
                antes, p['rfc'] = p['rfc'], p['rfc'][:-1] + digito
                self.cambio('patron', llave, 'rfc', antes, p['rfc'], 'rfc_digito_verificador')
            self.patron.append(p)

    def registros(self):
        por_patron = {p['patron_id']: p for p in self.patron}
        self.registro = []
        for r in sorted(self.d['registro_patronal'], key=lambda r: int(r['registro_patronal_id'])):
            r = dict(r)
            llave = r['registro_patronal_id']
            if re.fullmatch(r'\d{1,2}', r['fraccion']):
                antes, r['fraccion'] = r['fraccion'], r['fraccion'].zfill(3)
                self.cambio('registro_patronal', llave, 'fraccion', antes, r['fraccion'], 'fraccion_tres_digitos')
            mod = modalidad_del_registro(r['numero_registro'])
            g = grupo_patron(por_patron[r['patron_id']], self.grupos)
            if mod not in g['modalidades'].split(';'):
                original = next(x for x in self.d['registro_patronal'] if x['registro_patronal_id'] == llave)
                self.apartar('registro_patronal', original, f'registro de modalidad {mod} en un patrón del grupo «{g["grupo"]}», '
                             f'que solo admite {g["modalidades"].replace(";", ", ")} (datos/fuentes/complementos/registro_grupo.csv)', llave)
                continue
            self.registro.append(r)
        con_registro = {r['patron_id'] for r in self.registro}
        quedan = []
        for p in self.patron:
            if p['patron_id'] in con_registro:
                quedan.append(p)
            else:
                original = next(x for x in self.d['patron'] if x['patron_id'] == p['patron_id'])
                self.apartar('patron', original, 'patrón sin registro patronal: no puede tener afiliaciones hasta que se '
                             'le dé de alta uno (requiere el catálogo de subdelegaciones)', p['patron_id'])
        # las correcciones de un patrón apartado no aplican: se quitan de la bitácora
        apartados = {p['patron_id'] for p in self.apartados['patron']}
        self.bitacora = [b for b in self.bitacora if not (b['archivo'] == 'patron' and b['llave'] in apartados and b['columna'] != '(fila)')]
        self.patron = quedan
        clase = defaultdict(set)
        for r in self.registro:
            clase[r['fraccion']].add(r['clase'])
        for f, cs in clase.items():
            if len(cs) > 1:
                raise SystemExit(f'✗ La fracción {f} aparece con varias clases de riesgo: {sorted(cs)}')
        self.fraccion = [dict(fraccion=f, clase=next(iter(c))) for f, c in sorted(clase.items())]

    # -------------------------------------------------------------------------------------------- afiliaciones
    def afiliaciones(self):
        registros = {r['registro_patronal_id']: r for r in self.registro}
        todos = {r['registro_patronal_id']: r for r in self.d['registro_patronal']}
        imss = [r for r in self.registro if modalidad_del_registro(r['numero_registro']) == '33']
        afis = [dict(a) for a in sorted(self.d['afiliacion'], key=lambda a: int(a['afiliacion_id']))]
        fuera = set()

        def apartar(a, motivo):
            self.apartar('afiliacion', next(x for x in self.d['afiliacion'] if x['afiliacion_id'] == a['afiliacion_id']),
                         motivo, a['afiliacion_id'])
            fuera.add(a['afiliacion_id'])

        # 1. La modalidad de la afiliación debe ser la de su registro; la 40 y PE van en un registro del IMSS
        for a in afis:
            mod = a['modalidad_clave']
            if mod not in self.modalidades:
                apartar(a, f'modalidad {mod} sin regla en datos/fuentes/complementos/modalidad.csv')
                continue
            debe = self.modalidades[mod]['registro']
            reg = registros.get(a['registro_patronal_id'])
            if reg and modalidad_del_registro(reg['numero_registro']) == debe:
                continue
            if debe == '33':
                original = todos[a['registro_patronal_id']]
                propios = sorted({x['registro_patronal_id'] for x in afis if x is not a and x['derechohabiente_id'] == a['derechohabiente_id']
                                  and x['registro_patronal_id'] in registros
                                  and modalidad_del_registro(registros[x['registro_patronal_id']]['numero_registro']) == '33'}, key=int)
                misma = [r['registro_patronal_id'] for r in imss if r['subdelegacion_id'] == original['subdelegacion_id']]
                destino = (propios or misma or [imss[0]['registro_patronal_id']])[0]
                if not propios and not misma:
                    self.observar('registro_imss_sin_criterio', 'afiliacion', a['afiliacion_id'],
                                  f'la {mod} pasó al registro {destino} del IMSS sin criterio geográfico: ni la persona ni la '
                                  f'subdelegación {original["subdelegacion_id"]} tienen uno; revisar con el catálogo de subdelegaciones')
                regla = ('modalidad_en_registro_imss: la ' + mod + ' va en un registro del IMSS; se usa '
                         + ('el que la persona ya tiene' if propios else 'el de la misma subdelegación' if misma else 'el primero del IMSS'))
                self.cambio('afiliacion', a['afiliacion_id'], 'registro_patronal_id', a['registro_patronal_id'], destino, regla)
                a['registro_patronal_id'] = destino
            elif not reg:
                apartar(a, f'su registro patronal {a["registro_patronal_id"]} quedó apartado')
            else:
                apartar(a, f'modalidad {mod} en un registro de modalidad {modalidad_del_registro(reg["numero_registro"])}')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]

        # 2. Un registro suspendido o dado de baja no tiene afiliaciones vigentes: se cierran en su último movimiento
        movimientos = defaultdict(list)
        for a in afis:
            movimientos[a['registro_patronal_id']] += [fecha(a['fecha_alta'])] + ([fecha(a['fecha_baja'])] if a['fecha_baja'] else [])
        for a in afis:
            reg = registros[a['registro_patronal_id']]
            if not a['fecha_baja'] and reg['estatus'] != 'vigente':
                baja = max(max(movimientos[reg['registro_patronal_id']]), fecha(a['fecha_alta']) + dt.timedelta(1))
                self.cambio('afiliacion', a['afiliacion_id'], 'fecha_baja', '', baja.isoformat(),
                            f'registro_no_vigente: el registro {reg["numero_registro"]} está {reg["estatus"]}; '
                            'baja en su último movimiento')
                a['fecha_baja'] = baja.isoformat()

        por_persona = defaultdict(list)
        for a in afis:
            por_persona[a['derechohabiente_id']].append(a)

        # 3. Continuación voluntaria (40): LSS art. 218 y sin traslaparse con el régimen obligatorio ni con una pensión
        obligatorias = {c for c, m in self.modalidades.items() if m['regimen'] == 'obligatorio'}
        for a in afis:
            if a['modalidad_clave'] != '40':
                continue
            propias = por_persona[a['derechohabiente_id']]
            if not continuacion_permitida(propias, fecha(a['fecha_alta']), obligatorias - {'PE'},
                                          self.param['continuacion_semanas_minimas'], self.param['continuacion_anios']):
                apartar(a, 'continuación voluntaria sin una baja del régimen obligatorio con 52 semanas en los 5 años '
                           'previos (LSS art. 218)')
            elif any(x is not a and x['modalidad_clave'] in obligatorias and traslapan(a, x) for x in propias):
                apartar(a, 'continuación voluntaria al mismo tiempo que un empleo del régimen obligatorio o una pensión')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]
        por_persona = defaultdict(list)
        for a in afis:
            por_persona[a['derechohabiente_id']].append(a)

        # 4. Seguro facultativo (32): solo para quien no tiene otra afiliación con servicio médico; termina cuando empieza otra
        con_servicio = {c for c, m in self.modalidades.items() if m['servicio_medico'] == 'true'}
        for a in sorted(afis, key=lambda a: (a['fecha_alta'], int(a['afiliacion_id']))):
            if a['modalidad_clave'] != '32' or a['afiliacion_id'] in fuera:
                continue
            otras = [x for x in por_persona[a['derechohabiente_id']]
                     if x is not a and x['afiliacion_id'] not in fuera and x['modalidad_clave'] in con_servicio and traslapan(a, x)]
            if not otras:
                continue
            primera = min(otras, key=lambda x: x['fecha_alta'])
            if primera['fecha_alta'] > a['fecha_alta']:
                self.cambio('afiliacion', a['afiliacion_id'], 'fecha_baja', a['fecha_baja'], primera['fecha_alta'],
                            f'facultativo_exclusivo: termina cuando empieza la afiliación {primera["afiliacion_id"]} '
                            f'(modalidad {primera["modalidad_clave"]})')
                a['fecha_baja'] = primera['fecha_alta']
            else:
                apartar(a, f'seguro facultativo que empieza cuando ya tenía la afiliación {primera["afiliacion_id"]} '
                           f'(modalidad {primera["modalidad_clave"]})')
        afis = [a for a in afis if a['afiliacion_id'] not in fuera]

        # 5. Una persona no está dos veces a la vez en el mismo registro (lo pudo causar el paso 1)
        vistos = defaultdict(list)
        for a in afis:
            clave = (a['derechohabiente_id'], a['registro_patronal_id'])
            previa = next((x for x in vistos[clave] if traslapan(a, x)), None)
            if previa:
                apartar(a, 'pensión duplicada: la persona ya tenía una pensión vigente en ese registro del IMSS'
                        if a['modalidad_clave'] == previa['modalidad_clave'] == 'PE'
                        else 'la persona ya tenía una afiliación en ese registro en las mismas fechas')
                continue
            vistos[clave].append(a)
        self.afiliacion = [a for a in afis if a['afiliacion_id'] not in fuera]
        self.observaciones = [o for o in self.observaciones if not (o['tipo'] == 'registro_imss_sin_criterio' and o['llave'] in fuera)]

    # -------------------------------------------------------------------------------------------- puestos
    def puestos(self):
        filas = self.d['puestos']
        ocupacion = {}
        for r in filas:
            if r['codigo']:
                if ocupacion.setdefault(r['codigo'], r['descripcion']) != r['descripcion']:
                    raise SystemExit(f'✗ puestos: el código SINCO {r["codigo"]} tiene dos descripciones')
                if (r['division'], r['grupo_principal'], r['subgrupo']) != (r['codigo'][0], r['codigo'][:2], r['codigo'][:3]):
                    raise SystemExit(f'✗ puestos: la jerarquía SINCO de {r["codigo"]} no corresponde a su código')
        self.ocupacion = [dict(codigo=c, descripcion=d) for c, d in sorted(ocupacion.items())]
        reglas = [dict(puesto=r['puesto'], modalidad=r['modalidad'], actividad=r['actividad_imss'], codigo_sinco=r['codigo'],
                       alternativas_sinco=r['alternativas_sinco'], origen='catalogo') for r in filas]
        codigos = defaultdict(set)
        for r in reglas:
            if r['puesto'] and r['codigo_sinco']:
                codigos[r['puesto']].add(r['codigo_sinco'])
        registros = {r['registro_patronal_id']: r for r in self.registro}

        def nueva(puesto, modalidad, actividad, motivo):
            cod = next(iter(codigos[puesto])) if len(codigos[puesto]) == 1 else ''
            reglas.append(dict(puesto=puesto, modalidad=modalidad, actividad=actividad, codigo_sinco=cod,
                               alternativas_sinco='', origen='afiliacion'))
            self.cambio('puesto', f'{puesto}|{modalidad}|{actividad}', '(fila)', '', 'restituida', motivo)

        fallas = [a for a in self.afiliacion if not puesto_valido(a['modalidad_clave'], registros[a['registro_patronal_id']]['fraccion'],
                                                                  a['puesto_trabajo'], reglas)]
        # Modalidades distintas de 10 sin puestos propios: reciben como propios todos los puestos con que se usan
        for mod in sorted({a['modalidad_clave'] for a in fallas} - {'10'}):
            if any(x['modalidad'] == mod for x in reglas):
                continue                     # tiene puestos propios y el puesto no está: lo verá la validación
            for p in sorted({a['puesto_trabajo'] for a in self.afiliacion if a['modalidad_clave'] == mod}):
                nueva(p, mod, '', f'puesto_restituido: puesto propio de la modalidad {mod}, como se usa en afiliacion')
        # Empleos (10): general si se usa en muchas divisiones; si no, de la actividad (prefijo común de sus fracciones)
        uso = defaultdict(lambda: defaultdict(set))
        for a in fallas:
            if a['modalidad_clave'] == '10' and a['puesto_trabajo']:
                fr = registros[a['registro_patronal_id']]['fraccion']
                uso[a['puesto_trabajo']][fr[0]].add(fr)
        for p, divisiones in sorted(uso.items()):
            if len(divisiones) >= self.param['puesto_general_divisiones']:
                nueva(p, '', '', f'puesto_restituido: general (se usa en {len(divisiones)} divisiones del RACERF)')
            else:
                for div, frs in sorted(divisiones.items()):
                    act = prefijo_comun(sorted(frs))
                    nueva(p, '', act, f'puesto_restituido: de la actividad {act} (fracciones {", ".join(sorted(frs))})')
        self.puesto = sorted(reglas, key=lambda r: (r['modalidad'], r['actividad'], r['puesto'], r['origen']))

    # -------------------------------------------------------------------------------------------- clínica
    def clinica(self):
        prioridad = {c['color']: int(c['prioridad']) for c in self.colores}
        por_prioridad = {v: k for k, v in prioridad.items()}
        signos = []
        for r in self.d['triage_colores']:
            r = dict(r)
            if r['signo'] in RENOMBRE_SIGNO:
                r['signo'] = RENOMBRE_SIGNO[r['signo']]
            signos.append(r)
        renombrados = sum(r['signo'] in RENOMBRE_SIGNO for r in self.d['triage_colores'])
        if renombrados:
            self.cambio('triage_signo', '*', 'signo', 'saturacion', 'saturacion_oxigeno',
                        f'signo_como_columna: el signo se llama como su columna en signos_vitales ({renombrados} filas)')
        # Huecos: un valor que ningún color cubre se asigna al color siguiente al más grave de sus vecinos
        for signo, paso in SIGNOS_TRIAGE.items():
            rangos = sorted((numero(r['minimo']), numero(r['maximo']), r['color']) for r in signos if r['signo'] == signo)
            alcance = rangos[0][1]
            for i, (lo, hi, color) in enumerate(rangos):
                if lo > alcance + paso + 1e-9:
                    previo = max((x for x in rangos[:i] if x[1] == alcance), key=lambda x: -prioridad[x[2]])
                    grave = min(prioridad[previo[2]], prioridad[color])
                    nuevo_color = por_prioridad[min(grave + 1, 5)]
                    fmt = (lambda v: f'{v:.1f}') if paso < 1 else (lambda v: str(int(round(v))))
                    fila = dict(color=nuevo_color, signo=signo, minimo=fmt(alcance + paso), maximo=fmt(lo - paso))
                    signos.append(fila)
                    self.cambio('triage_signo', f'{nuevo_color}|{signo}', '(fila)', '',
                                f'{fila["minimo"]}–{fila["maximo"]}',
                                f'triage_sin_huecos: entre {previo[2]} ({fmt(alcance)}) y {color} ({fmt(lo)}) ningún color '
                                f'cubría el valor; se asigna el color siguiente al más grave de los dos')
                alcance = max(alcance, hi)
        self.triage_signo = sorted(signos, key=lambda r: (r['signo'], numero(r['minimo']), prioridad[r['color']]))
        # 01_triage.csv (Glasgow por color, sin traslapes) contradice a triage_colores, que es la fuente documentada
        glasgow = {(r['color'].lower(), r['valor_minimo'], r['valor_maximo']) for r in self.d['triage_glasgow']}
        actual = {(r['color'], r['minimo'], r['maximo']) for r in signos if r['signo'] == 'glasgow'}
        if glasgow != actual:
            self.observar('fuente_sustituida', 'ReglasNegocio/01_triage.csv', '*',
                          'No se usa: da Glasgow 13 solo a amarillo, 14 a verde y 15 a azul, y contradice a '
                          'triage_colores.csv (amarillo 13–15, verde y azul 15), que es la fuente documentada en el LEEME '
                          'de urgencias. El Glasgow no decide el color por sí solo: un paciente amarillo suele tener 15.')
        self.triage_gravedad = []
        colores = [c['color'] for c in sorted(self.colores, key=lambda c: int(c['prioridad']))]
        for r in self.d['triage_gravedad']:
            g = r['gravedad'].lower()
            if g != r['gravedad']:
                self.cambio('triage_gravedad', r['gravedad'], 'gravedad', r['gravedad'], g, 'clave_en_minusculas')
            self.triage_gravedad += [dict(gravedad=g, color=c, porcentaje=r[c]) for c in colores]
        self.signos_normales = self.d['signos_vitales']
        self.crecimiento = self.d['crecimiento']
        self.imc_menores = self.d['imc_menores']
        self.obesidad = []
        for r in self.d['obesidad']:
            grado = r['grado'] or 'sin_grado'
            if grado != r['grado']:
                self.cambio('obesidad', f'{r["imc_min"]}–{r["imc_max"]}', 'grado', '', grado,
                            'clave_no_vacia: el renglón sin grado es el de E66.9 «sobrepeso y obesidad no especificados»')
            self.obesidad.append(dict(grado=grado, imc_min=r['imc_min'], imc_max=r['imc_max'], porcentaje=r['peso']))
        self.cambio('obesidad', '*', 'peso', 'peso', 'porcentaje', 'columna_renombrada: es el porcentaje con que el '
                    'generador elige cada grado, no un peso corporal')

    # -------------------------------------------------------------------------------------------- observaciones
    def revisar(self):
        por_patron = {p['patron_id']: p for p in self.patron}
        for r in self.registro:
            mod, p = modalidad_del_registro(r['numero_registro']), por_patron[r['patron_id']]
            if mod in ('35', '44') and len(p['rfc']) == 12:
                self.observar('modalidad_tipo_patron', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad {mod} (de personas físicas, LSS art. 13) en {p["razon_social"]}, persona moral')
            if mod == '36' and re.match(FEDERALES, p['razon_social']):
                self.observar('modalidad_tipo_patron', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad 36 (gobiernos estatales y municipales) en {p["razon_social"]}, institución '
                              f'federal cuyos trabajadores cotizan al ISSSTE')
            if mod in ('13', '14', '30', '43') and not r['fraccion'].startswith('0'):
                self.observar('modalidad_actividad', 'registro_patronal', r['registro_patronal_id'],
                              f'modalidad {mod} (del campo) con la fracción {r["fraccion"]}, que no es de la división 0 '
                              f'(agricultura); patrón {p["razon_social"]}')
        raiz = defaultdict(list)
        for p in self.patron:
            raiz[p['rfc'][:-3]].append(p)
        for r, ps in raiz.items():
            if len(ps) > 1:
                self.observar('patron_repetido', 'patron', ';'.join(p['patron_id'] for p in ps),
                              f'comparten la raíz del RFC {r}: un plantel es un registro patronal de su institución, '
                              f'no otro patrón ({"; ".join(p["razon_social"] for p in ps)})')
        tel = defaultdict(list)
        for p in self.patron:
            tel[p['telefono']].append(p['patron_id'])
        for t, ps in tel.items():
            if len(ps) > 1:
                self.observar('telefono_repetido', 'patron', ';'.join(ps), f'el teléfono {t} es de {len(ps)} patrones')
        usados = Counter(a['registro_patronal_id'] for a in self.afiliacion)
        sin_uso = [r['registro_patronal_id'] for r in self.registro if not usados[r['registro_patronal_id']]]
        if sin_uso:
            self.observar('registro_sin_afiliaciones', 'registro_patronal', ';'.join(sin_uso),
                          f'{len(sin_uso)} registros sin ninguna afiliación')
        sin_codigo = sorted({r['puesto'] for r in self.puesto if r['puesto'] and not r['codigo_sinco']})
        self.observar('puesto_sin_sinco', 'puesto', '*', f'{len(sin_codigo)} puestos sin código SINCO: {", ".join(sin_codigo)}')

    def tablas(self):
        return {
            'geografia/estado': self.estado, 'geografia/municipio': self.municipio,
            'geografia/codigo_postal': self.codigo_postal, 'organizacion/area_medica': self.area_medica,
            'afiliacion/patron': self.patron, 'afiliacion/registro_patronal': self.registro,
            'afiliacion/fraccion': self.fraccion, 'afiliacion/afiliacion': self.afiliacion,
            'afiliacion/ocupacion_sinco': self.ocupacion, 'afiliacion/puesto': self.puesto,
            'clinica/triage_color': self.colores, 'clinica/triage_signo': self.triage_signo,
            'clinica/triage_gravedad': self.triage_gravedad, 'clinica/signos_normales_menores': self.signos_normales,
            'clinica/crecimiento': self.crecimiento, 'clinica/imc_menores': self.imc_menores,
            'clinica/obesidad': self.obesidad,
            'reglas/modalidad': list(self.modalidades.values()), 'reglas/registro_grupo': self.grupos,
            'reglas/parametros': self.parametros,
            'apartados/patron': self.apartados['patron'], 'apartados/registro_patronal': self.apartados['registro_patronal'],
            'apartados/afiliacion': self.apartados['afiliacion'],
            'bitacora': self.bitacora, 'observaciones': self.observaciones,
        }

    def correr(self):
        self.geografia()
        self.organizacion()
        self.patrones()
        self.registros()
        self.afiliaciones()
        self.puestos()
        self.clinica()
        self.revisar()
        return self.tablas()


# ------------------------------------------------------------------------------------------------ validación
class Validacion:
    """Revisa los CSV escritos, sin usar nada de la depuración: llaves, referencias, formatos y reglas."""

    def __init__(self, t):
        self.t, self.errores = t, []

    def error(self, tabla, llave, texto):
        self.errores.append(f'{tabla} [{llave}]: {texto}')

    def llave(self, tabla, *columnas):
        vistos = Counter(tuple(r[c] for c in columnas) for r in self.t[tabla])
        for k, n in vistos.items():
            if n > 1:
                self.error(tabla, '|'.join(k), f'llave repetida {n} veces')
        return {tuple(r[c] for c in columnas) if len(columnas) > 1 else r[columnas[0]]: r for r in self.t[tabla]}

    def requeridos(self, tabla, columnas, llave):
        for r in self.t[tabla]:
            for c in columnas.split(','):
                if not r[c]:
                    self.error(tabla, r[llave], f'{c} vacío')

    def formato(self, tabla, columna, rx, llave, opcional=False):
        for r in self.t[tabla]:
            if (r[columna] or not opcional) and not re.fullmatch(rx, r[columna]):
                self.error(tabla, r[llave], f'{columna} «{r[columna]}» no cumple {rx}')

    def correr(self):
        self.geografia()
        self.organizacion()
        self.afiliacion()
        self.clinica()
        return self.errores

    def geografia(self):
        est = self.llave('geografia/estado', 'clave')
        self.formato('geografia/estado', 'clave', r'\d{2}', 'clave')
        self.formato('geografia/estado', 'clave_renapo', r'[A-Z]{2}', 'clave')
        for col in ('nombre', 'clave_renapo'):
            for k, n in Counter(r[col] for r in self.t['geografia/estado']).items():
                if n > 1:
                    self.error('geografia/estado', k, f'{col} repetido')
        if len(est) != 32:
            self.error('geografia/estado', '*', f'{len(est)} estados, deben ser 32')
        mun = self.llave('geografia/municipio', 'clave')
        self.formato('geografia/municipio', 'clave', r'\d{5}', 'clave')
        self.requeridos('geografia/municipio', 'nombre', 'clave')
        for m in self.t['geografia/municipio']:
            if m['estado_clave'] not in est or not m['clave'].startswith(m['estado_clave']):
                self.error('geografia/municipio', m['clave'], f'estado {m["estado_clave"]} inexistente o ajeno a la clave')
        self.llave('geografia/codigo_postal', 'codigo_postal')
        self.formato('geografia/codigo_postal', 'codigo_postal', r'\d{5}', 'codigo_postal')
        for c in self.t['geografia/codigo_postal']:
            if c['municipio_clave'] not in mun:
                self.error('geografia/codigo_postal', c['codigo_postal'], f'municipio {c["municipio_clave"]} inexistente')
        self.est, self.mun = est, mun
        self.cp = {c['codigo_postal']: mun.get(c['municipio_clave']) for c in self.t['geografia/codigo_postal']}

    def organizacion(self):
        tabla = 'organizacion/area_medica'
        self.llave(tabla, 'area_medica_id')
        self.formato(tabla, 'area_medica_id', r'[1-9]\d*', 'area_medica_id')
        self.requeridos(tabla, 'nombre,categoria,admite_camas', 'area_medica_id')
        for k, n in Counter(r['nombre'] for r in self.t[tabla]).items():
            if n > 1:
                self.error(tabla, k, 'nombre repetido')
        for r in self.t[tabla]:
            if r['categoria'] not in CATEGORIAS_AREA:
                self.error(tabla, r['area_medica_id'], f'categoría «{r["categoria"]}» fuera del CHECK')
            if r['admite_camas'] not in ('true', 'false'):
                self.error(tabla, r['area_medica_id'], 'admite_camas no es true/false')
            if r['categoria'] == 'hospitalizacion' and r['admite_camas'] != 'true':
                self.error(tabla, r['area_medica_id'], 'un área de hospitalización admite camas')

    def afiliacion(self):
        t = self.t
        mods = self.llave('reglas/modalidad', 'clave')
        for m in t['reglas/modalidad']:
            if m['regimen'] not in ('obligatorio', 'voluntario') or m['servicio_medico'] not in ('true', 'false'):
                self.error('reglas/modalidad', m['clave'], 'régimen o servicio médico inválido')
        grupos = sorted(t['reglas/registro_grupo'], key=lambda g: int(g['orden']))
        param = {p['nombre']: int(p['valor']) for p in t['reglas/parametros']}
        # patrón
        pat = self.llave('afiliacion/patron', 'patron_id')
        self.requeridos('afiliacion/patron', 'rfc,razon_social,calle,numero_exterior,colonia,codigo_postal,municipio,estado',
                        'patron_id')
        for col in ('rfc', 'razon_social'):
            for k, n in Counter(r[col] for r in t['afiliacion/patron']).items():
                if n > 1:
                    self.error('afiliacion/patron', k, f'{col} repetido')
        for p in t['afiliacion/patron']:
            k = p['patron_id']
            m = RX_RFC.match(p['rfc'])
            if not m or not fecha_rfc_valida(m):
                self.error('afiliacion/patron', k, f'RFC {p["rfc"]} con formato o fecha inválidos')
            elif digito_rfc(p['rfc']) != p['rfc'][-1]:
                self.error('afiliacion/patron', k, f'RFC {p["rfc"]}: el dígito verificador debe ser {digito_rfc(p["rfc"])}')
            mun = self.cp.get(p['codigo_postal'])
            if not mun:
                self.error('afiliacion/patron', k, f'CP {p["codigo_postal"]} inexistente')
            elif (mun['nombre'], self.est[mun['estado_clave']]['nombre']) != (p['municipio'], p['estado']):
                self.error('afiliacion/patron', k, f'el CP {p["codigo_postal"]} es de {mun["nombre"]}, '
                           f'{self.est[mun["estado_clave"]]["nombre"]}, no de {p["municipio"]}, {p["estado"]}')
            if p['telefono'] and not re.fullmatch(r'\d{10}', p['telefono']):
                self.error('afiliacion/patron', k, f'teléfono {p["telefono"]} no es de 10 dígitos')
            if p['correo_electronico'] and not RX_CORREO.match(p['correo_electronico']):
                self.error('afiliacion/patron', k, f'correo {p["correo_electronico"]} inválido')
            for col, n in LARGO.items():
                if col in p and len(p[col]) > n:
                    self.error('afiliacion/patron', k, f'{col} pasa de {n} caracteres')
        # fracción y registro patronal
        frac = self.llave('afiliacion/fraccion', 'fraccion')
        self.formato('afiliacion/fraccion', 'fraccion', r'\d{3}', 'fraccion')
        self.formato('afiliacion/fraccion', 'clase', r'[1-5]', 'fraccion')
        reg = self.llave('afiliacion/registro_patronal', 'registro_patronal_id')
        self.llave('afiliacion/registro_patronal', 'numero_registro')
        con_registro = set()
        for r in t['afiliacion/registro_patronal']:
            k = r['registro_patronal_id']
            if not re.fullmatch(r'[A-Z]\d{10}', r['numero_registro']):
                self.error('afiliacion/registro_patronal', k, f'número {r["numero_registro"]} sin el formato letra + 10 dígitos')
                continue
            p = pat.get(r['patron_id'])
            if not p:
                self.error('afiliacion/registro_patronal', k, f'patrón {r["patron_id"]} inexistente')
                continue
            con_registro.add(r['patron_id'])
            if not re.fullmatch(r'[1-9]\d*', r['subdelegacion_id']):
                self.error('afiliacion/registro_patronal', k, 'subdelegacion_id inválida')
            if r['fraccion'] not in frac:
                self.error('afiliacion/registro_patronal', k, f'fracción {r["fraccion"]} inexistente')
            elif frac[r['fraccion']]['clase'] != r['clase']:
                self.error('afiliacion/registro_patronal', k, f'clase {r["clase"]} distinta a la de su fracción')
            if not re.fullmatch(r'0\.\d{1,5}', r['prima']) or not 0.005 <= float(r['prima']) <= 0.15:
                self.error('afiliacion/registro_patronal', k, f'prima {r["prima"]} fuera de 0.005–0.15')
            if r['estatus'] not in ESTATUS_REGISTRO:
                self.error('afiliacion/registro_patronal', k, f'estatus «{r["estatus"]}» inválido')
            mod = modalidad_del_registro(r['numero_registro'])
            g = grupo_patron(p, grupos)
            if mod not in g['modalidades'].split(';'):
                self.error('afiliacion/registro_patronal', k, f'modalidad {mod} no admitida en el grupo «{g["grupo"]}»')
        for k in set(pat) - con_registro:
            self.error('afiliacion/patron', k, 'patrón sin registro patronal')
        # ocupación y puestos
        ocup = self.llave('afiliacion/ocupacion_sinco', 'codigo')
        self.formato('afiliacion/ocupacion_sinco', 'codigo', r'\d{4}', 'codigo')
        self.requeridos('afiliacion/ocupacion_sinco', 'descripcion', 'codigo')
        self.llave('afiliacion/puesto', 'puesto', 'modalidad', 'actividad')
        reglas = t['afiliacion/puesto']
        for r in reglas:
            k = f'{r["puesto"]}|{r["modalidad"]}|{r["actividad"]}'
            if r['modalidad'] and r['modalidad'] not in mods:
                self.error('afiliacion/puesto', k, f'modalidad {r["modalidad"]} inexistente')
            if r['modalidad'] and r['actividad']:
                self.error('afiliacion/puesto', k, 'un puesto es de una modalidad o de una actividad, no de ambas')
            if r['actividad'] and not re.fullmatch(r'\d{1,3}', r['actividad']):
                self.error('afiliacion/puesto', k, 'actividad inválida')
            if not r['puesto'] and not r['modalidad']:
                self.error('afiliacion/puesto', k, 'solo una modalidad puede declararse sin puesto')
            if r['codigo_sinco'] and r['codigo_sinco'] not in ocup:
                self.error('afiliacion/puesto', k, f'código SINCO {r["codigo_sinco"]} inexistente')
            if r['origen'] not in ('catalogo', 'afiliacion'):
                self.error('afiliacion/puesto', k, 'origen inválido')
            if len(r['puesto']) > LARGO['puesto_trabajo']:
                self.error('afiliacion/puesto', k, 'puesto demasiado largo')
        # afiliación
        tabla = 'afiliacion/afiliacion'
        self.llave(tabla, 'afiliacion_id')
        afis = t[tabla]
        por_persona = defaultdict(list)
        obligatorias = {c for c, m in mods.items() if m['regimen'] == 'obligatorio'}
        con_servicio = {c for c, m in mods.items() if m['servicio_medico'] == 'true'}
        for a in afis:
            k = a['afiliacion_id']
            try:
                alta, baja, fin = fecha(a['fecha_alta']), fecha(a['fecha_baja']), fecha(a['fecha_fin_vigencia'])
            except ValueError:
                self.error(tabla, k, 'fecha inválida')
                continue
            if not alta:
                self.error(tabla, k, 'sin fecha de alta')
                continue
            if baja and baja < alta or fin and fin < alta:
                self.error(tabla, k, 'baja o fin de vigencia antes del alta')
            if not re.fullmatch(r'[1-9]\d*', a['derechohabiente_id']):
                self.error(tabla, k, 'derechohabiente_id inválido')
            r, m = reg.get(a['registro_patronal_id']), mods.get(a['modalidad_clave'])
            if not r or not m:
                self.error(tabla, k, 'registro patronal o modalidad inexistentes')
                continue
            if modalidad_del_registro(r['numero_registro']) != m['registro']:
                self.error(tabla, k, f'la modalidad {a["modalidad_clave"]} va en registros {m["registro"]}, no en '
                                     f'{r["numero_registro"]}')
            if r['estatus'] != 'vigente' and not baja:
                self.error(tabla, k, f'vigente en un registro {r["estatus"]}')
            if a['modalidad_clave'] == '32' and not fin:
                self.error(tabla, k, 'seguro facultativo sin fin de vigencia')
            if not puesto_valido(a['modalidad_clave'], r['fraccion'], a['puesto_trabajo'], reglas):
                self.error(tabla, k, f'puesto «{a["puesto_trabajo"]}» no corresponde a la modalidad '
                                     f'{a["modalidad_clave"]} ni a la fracción {r["fraccion"]}')
            por_persona[a['derechohabiente_id']].append(a)
        for persona, propias in por_persona.items():
            for i, a in enumerate(propias):
                for b in propias[i + 1:]:
                    if not traslapan(a, b):
                        continue
                    par = f'{a["afiliacion_id"]} y {b["afiliacion_id"]}'
                    if a['registro_patronal_id'] == b['registro_patronal_id']:
                        self.error(tabla, par, 'misma persona dos veces a la vez en el mismo registro')
                    ms = {a['modalidad_clave'], b['modalidad_clave']}
                    if '32' in ms and ms <= con_servicio:
                        self.error(tabla, par, 'seguro facultativo junto con otra afiliación con servicio médico')
                    if '40' in ms and (ms - {'40'}) & obligatorias:
                        self.error(tabla, par, 'continuación voluntaria junto con el régimen obligatorio o una pensión')
            for a in propias:
                if a['modalidad_clave'] == '40' and not continuacion_permitida(
                        propias, fecha(a['fecha_alta']), obligatorias - {'PE'},
                        param['continuacion_semanas_minimas'], param['continuacion_anios']):
                    self.error(tabla, a['afiliacion_id'], 'continuación voluntaria sin los requisitos del art. 218')

    def clinica(self):
        t = self.t
        col = self.llave('clinica/triage_color', 'color')
        pr = sorted((int(c['prioridad']), int(c['tiempo_maximo_min'])) for c in t['clinica/triage_color'])
        if [p for p, _ in pr] != [1, 2, 3, 4, 5] or [m for _, m in pr] != sorted(m for _, m in pr):
            self.error('clinica/triage_color', '*', 'prioridades 1–5 con tiempos crecientes')
        for signo, paso in SIGNOS_TRIAGE.items():
            rangos = sorted((numero(r['minimo']), numero(r['maximo']), r['color'])
                            for r in t['clinica/triage_signo'] if r['signo'] == signo)
            if not rangos:
                self.error('clinica/triage_signo', signo, 'sin rangos')
                continue
            alcance = rangos[0][1]
            for lo, hi, c in rangos:
                if lo > hi:
                    self.error('clinica/triage_signo', f'{c}|{signo}', 'mínimo mayor que el máximo')
                if lo > alcance + paso + 1e-9:
                    self.error('clinica/triage_signo', signo, f'hueco entre {alcance} y {lo}')
                alcance = max(alcance, hi)
        for r in t['clinica/triage_signo']:
            if r['color'] not in col or r['signo'] not in SIGNOS_TRIAGE:
                self.error('clinica/triage_signo', f'{r["color"]}|{r["signo"]}', 'color o signo desconocido')
        glasgow = [(numero(r['minimo']), numero(r['maximo'])) for r in t['clinica/triage_signo'] if r['signo'] == 'glasgow']
        if glasgow and (min(g[0] for g in glasgow) != 3 or max(g[1] for g in glasgow) != 15):
            self.error('clinica/triage_signo', 'glasgow', 'debe cubrir de 3 a 15')
        suma = defaultdict(int)
        for r in t['clinica/triage_gravedad']:
            if r['color'] not in col:
                self.error('clinica/triage_gravedad', r['gravedad'], f'color {r["color"]} desconocido')
            suma[r['gravedad']] += int(r['porcentaje'])
        for g, s in suma.items():
            if s != 100:
                self.error('clinica/triage_gravedad', g, f'los porcentajes suman {s}')
        edades = sorted((int(r['edad_min']), int(r['edad_max'])) for r in t['clinica/signos_normales_menores'])
        if edades[0][0] != 0 or edades[-1][1] != 17 or any(b[0] != a[1] + 1 for a, b in zip(edades, edades[1:])):
            self.error('clinica/signos_normales_menores', '*', f'las edades no van seguidas de 0 a 17: {edades}')
        for r in t['clinica/signos_normales_menores']:
            for s in ('sistolica', 'diastolica', 'fc', 'fr'):
                if numero(r[f'{s}_min']) >= numero(r[f'{s}_max']):
                    self.error('clinica/signos_normales_menores', r['edad_min'], f'{s}: mínimo ≥ máximo')
            if numero(r['diastolica_max']) >= numero(r['sistolica_max']):
                self.error('clinica/signos_normales_menores', r['edad_min'], 'diastólica mayor que la sistólica')
        for sexo in ('H', 'M'):
            c = sorted((int(r['edad']), numero(r['talla_cm'])) for r in t['clinica/crecimiento'] if r['sexo'] == sexo)
            if not c or any(b[1] <= a[1] for a, b in zip(c, c[1:])):
                self.error('clinica/crecimiento', sexo, 'la talla debe crecer con la edad')
            imc = sorted((int(r['edad']), r) for r in t['clinica/imc_menores'] if r['sexo'] == sexo)
            if [e for e, _ in imc] != list(range(5, 20)):
                self.error('clinica/imc_menores', sexo, 'faltan edades de 5 a 19')
            for e, r in imc:
                v = [numero(r[k]) for k in ('imc_menos1de', 'imc_mediana', 'imc_mas1de', 'imc_mas2de', 'imc_mas3de')]
                if v != sorted(v) or len(set(v)) != 5:
                    self.error('clinica/imc_menores', f'{sexo}|{e}', 'las desviaciones no van en orden')
        self.llave('clinica/obesidad', 'grado')
        if sum(int(r['porcentaje']) for r in t['clinica/obesidad']) != 100:
            self.error('clinica/obesidad', '*', 'los porcentajes no suman 100')
        for r in t['clinica/obesidad']:
            if numero(r['imc_min']) >= numero(r['imc_max']):
                self.error('clinica/obesidad', r['grado'], 'IMC mínimo ≥ máximo')


# ------------------------------------------------------------------------------------------------ resumen
def resumen(tablas, sin_procesar):
    lineas = ['# Resumen de la depuración', '',
              'Generado por `datos/depurar_catalogos.py`; no se edita a mano. Las decisiones y el significado de cada archivo están en',
              '[`docs/catalogos.md`](../../docs/catalogos.md).', '', '## Archivos', '', '| Archivo | Filas |', '|---|---:|']
    lineas += [f'| `{n}.csv` | {len(f):,} |' for n, f in tablas.items()]
    lineas += ['', '## Correcciones (bitácora)', '', '| Regla | Archivo | Cambios |', '|---|---|---:|']
    cuenta = Counter((b['regla'].split(':')[0], b['archivo']) for b in tablas['bitacora'] if b['columna'] != '(fila)'
                     or b['despues'] != 'apartada')
    lineas += [f'| {r} | {a} | {n:,} |' for (r, a), n in sorted(cuenta.items())]
    lineas += ['', '## Apartados (no se cargan)', '', '| Archivo | Motivo | Filas |', '|---|---|---:|']
    for n in ('patron', 'registro_patronal', 'afiliacion'):
        for motivo, c in sorted(Counter(r['motivo'] for r in tablas[f'apartados/{n}']).items()):
            lineas.append(f'| {n} | {motivo} | {c:,} |')
    lineas += ['', '## Observaciones (para revisar, no rompen reglas)', '', '| Tipo | Casos |', '|---|---:|']
    lineas += [f'| {k} | {n:,} |' for k, n in sorted(Counter(o['tipo'] for o in tablas['observaciones']).items())]
    if sin_procesar:
        lineas += ['', '## CSV de los zip que este script todavía no procesa', ''] + [f'- `{n}`' for n in sin_procesar]
    (SALIDA / 'resumen.md').write_text('\n'.join(lineas) + '\n', encoding='utf-8')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--verificar', action='store_true', help='solo valida datos/catalogos/, sin volver a generarlo')
    args = ap.parse_args()
    if not args.verificar:
        datos, sin_procesar = fuentes()
        tablas = Depuracion(datos).correr()
        escribir(tablas)
        resumen(tablas, sin_procesar)
        b = tablas['bitacora']
        print(f'→ Escrito en {SALIDA.relative_to(RAIZ)}: {len(SALIDAS)} archivos, {len(b):,} cambios en la '
              f'bitácora, {sum(len(tablas[f"apartados/{n}"]) for n in ("patron", "registro_patronal", "afiliacion")):,} '
              f'filas apartadas, {len(tablas["observaciones"]):,} observaciones')
        if sin_procesar:
            print(f'  ⚠ CSV de los zip sin procesar: {", ".join(sin_procesar)}')
    errores = Validacion(leer_salida()).correr()
    if errores:
        print(f'✗ {len(errores)} errores de validación:')
        print('\n'.join('  ' + e for e in errores[:60]) + ('\n  …' if len(errores) > 60 else ''))
        sys.exit(1)
    print('✓ Validación: llaves, referencias, formatos y reglas de negocio sin errores')


if __name__ == '__main__':
    main()

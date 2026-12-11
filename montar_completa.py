#!/usr/bin/env python3
"""Monta la base completa: 1,000,000 de derechohabientes ficticios (unos 38 millones de filas), con todos los datos
de los catálogos en uso. Por omisión el proyecto construye la pequeña (5,000 derechohabientes).

    python3 montar_completa.py                con Docker: reemplaza la base del contenedor por la completa
    python3 montar_completa.py --sin-docker   sin Docker: la construye en tu PostgreSQL (agrega --host, --puerto
                                              y --usuario si hace falta; la contraseña en PGPASSWORD)

Se ejecuta y empieza a construir e insertar, sin preguntar nada. Reemplaza la base actual: lo que hayas capturado a
mano se pierde (respáldalo antes con pg_dump si lo necesitas). Tarda de 20 a 40 minutos, según los núcleos, y
necesita unos 16 GB libres.

Usa los catálogos depurados que vienen en el repositorio (datos/catalogos).
Para volver a la pequeña: docker compose down -v y luego docker compose up -d --build --wait.
"""
import os
import subprocess
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))


def main():
    for flujo in (sys.stdout, sys.stderr):   # en Windows, con la salida redirigida, Python usa cp1252 y no imprime «→»
        flujo.reconfigure(encoding='utf-8')
    args = sys.argv[1:]
    sin_docker = '--sin-docker' in args
    resto = [a for a in args if a != '--sin-docker']
    print('Montando la base completa (1,000,000 de derechohabientes). Reemplaza la base actual.', flush=True)
    if sin_docker:
        orden = [sys.executable, os.path.join(RAIZ, 'construir.py'), '--carga', 'masiva', '--recrear'] + resto
        sys.exit(subprocess.run(orden, cwd=RAIZ).returncode)
    entorno = {**os.environ, 'IMSS_CARGA': 'masiva'}
    subprocess.run(['docker', 'compose', 'down', '-v'], cwd=RAIZ, env=entorno, check=True)
    print('→ Construyendo (de 20 a 40 minutos). Para ver el avance, en otra terminal: docker compose logs -f bd', flush=True)
    r = subprocess.run(['docker', 'compose', 'up', '-d', '--build', '--wait', '--wait-timeout', '7200'],
                       cwd=RAIZ, env=entorno)
    if r.returncode:
        raise SystemExit('✗ La construcción no terminó bien: revisa docker compose logs bd')
    print('✓ Base completa lista: servidor localhost · puerto 5433 (o el de IMSS_PUERTO) · base imss')


if __name__ == '__main__':
    main()

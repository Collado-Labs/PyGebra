"""Movimiento de la puerta de «Otros» y de los rincones en DOM real: uv run --locked python -m tests.movimiento_browser.

Abrir http://127.0.0.1:8911/__pruebas/. tests/navegador.mjs lo ejecuta con
prefers-reduced-motion: reduce («movimiento») y sin preferencia («movimiento_normal»);
el runner mide las transiciones que de verdad corren, no las reglas CSS.
"""

from pathlib import Path
from wsgiref.simple_server import make_server

from tests.operandos_browser import ServidorConHilos, aplicacion

PUERTO = 8911


def pruebas(environ, start_response):
    ruta = environ["PATH_INFO"]
    if ruta == "/__pruebas/":
        contenido = ('<!doctype html><html lang="es"><meta charset="utf-8">'
                     '<link rel="icon" href="/static/calculadora/favicon.svg">'
                     '<title>PyGebra: movimiento</title><h1>Movimiento de la puerta y los rincones</h1>'
                     '<ol id="resultados"></ol><p id="total">Ejecutando…</p>'
                     '<script src="/__pruebas/pruebas.js"></script></html>').encode()
        tipo = "text/html"
    elif ruta == "/__pruebas/pruebas.js":
        contenido = Path(__file__).with_name("movimiento_browser.js").read_bytes()
        tipo = "text/javascript"
    else:
        return aplicacion(environ, start_response)
    start_response("200 OK", [("Content-Type", tipo + "; charset=utf-8"), ("Cache-Control", "no-store")])
    return [contenido]


def servir(puerto=PUERTO):
    print(f"Pruebas DOM: http://127.0.0.1:{puerto}/__pruebas/", flush=True)
    make_server("127.0.0.1", puerto, pruebas, server_class=ServidorConHilos).serve_forever()


if __name__ == "__main__":
    servir()

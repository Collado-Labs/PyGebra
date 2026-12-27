"""Navegador real: el recuento, las fichas y la tabla leen igual una entrada con caracteres que no se ven.

    uv run --locked node tests/navegador.mjs estadistica_entrada

Contrato en docs/estadistica-entrada.md. Datos inventados.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from wsgiref.simple_server import make_server

from tests.operandos_browser import ServidorConHilos, aplicacion

from django.test import override_settings


def pruebas(environ, start_response):
    ruta = environ["PATH_INFO"]
    if ruta == "/__pruebas/":
        contenido = ('<!doctype html><html lang="es"><meta charset="utf-8">'
                     '<link rel="icon" href="/static/calculadora/favicon.svg">'
                     '<title>PyGebra: etiquetas</title><h1>Etiquetas de la tabla de frecuencias</h1>'
                     '<ol id="resultados"></ol><p id="total">Ejecutando…</p>'
                     '<script src="/__pruebas/pruebas.js"></script></html>').encode()
        tipo = "text/html"
    elif ruta == "/__pruebas/pruebas.js":
        contenido, tipo = Path(__file__).with_suffix(".js").read_bytes(), "text/javascript"
    else:
        return aplicacion(environ, start_response)
    start_response("200 OK", [("Content-Type", tipo + "; charset=utf-8"), ("Cache-Control", "no-store")])
    return [contenido]


if __name__ == "__main__":
    with TemporaryDirectory(ignore_cleanup_errors=True) as carpeta, override_settings(
        RESOLUCIONES_ARCHIVO=str(Path(carpeta) / "etiquetas.sqlite3"),
    ), make_server("127.0.0.1", 0, pruebas, server_class=ServidorConHilos) as servidor:
        print(f"Etiquetas de frecuencias: http://127.0.0.1:{servidor.server_port}/__pruebas/", flush=True)
        servidor.serve_forever()

"""Navegador real: la tabla de frecuencias, escrita o importada, en cinco estilos y cinco anchos."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from wsgiref.simple_server import make_server

from tests.operandos_browser import ServidorConHilos, aplicacion

from django.test import override_settings

from frontend.web.calculadora.resoluciones import servicio
from frontend.web.calculadora.resoluciones.almacen import almacen


def reemplazar_al_reabrir():
    """La próxima ficha que la hoja reabra se borra justo antes y otra recibe su número (una sola vez)."""
    real = servicio.reabrir

    def interrumpida(abierta, *args):
        servicio.reabrir = real
        ficha, texto = almacen().obtener(abierta["id"])
        documento = json.loads(texto) | {"instancia": uuid4().hex}
        documento["resultado"]["interpretacion"] = "Nota vigente 963."
        almacen().eliminar([abierta["id"]])
        almacen().guardar(huella=uuid4().hex, ruta=ficha["ruta"], herramienta=ficha["herramienta"],
                          nombre=ficha["nombre"], documento=json.dumps(documento))
        return real(abierta, *args)

    servicio.reabrir = interrumpida


def pruebas(environ, start_response):
    ruta = environ["PATH_INFO"]
    if ruta == "/__pruebas/":
        contenido = ('<!doctype html><html lang="es"><meta charset="utf-8">'
                     '<link rel="icon" href="/static/calculadora/favicon.svg">'
                     '<title>PyGebra: frecuencias</title><h1>Tabla de frecuencias</h1>'
                     '<ol id="resultados"></ol><p id="total">Ejecutando…</p>'
                     '<script src="/__pruebas/pruebas.js"></script></html>').encode()
        tipo = "text/html"
    elif ruta == "/__pruebas/reemplazar":
        reemplazar_al_reabrir()
        contenido, tipo = b"armado", "text/plain"
    elif ruta == "/__pruebas/pruebas.js":
        contenido, tipo = Path(__file__).with_suffix(".js").read_bytes(), "text/javascript"
    else:
        return aplicacion(environ, start_response)
    start_response("200 OK", [("Content-Type", tipo + "; charset=utf-8"), ("Cache-Control", "no-store")])
    return [contenido]


if __name__ == "__main__":
    with TemporaryDirectory(ignore_cleanup_errors=True) as carpeta, override_settings(
        RESOLUCIONES_ARCHIVO=str(Path(carpeta) / "frecuencias.sqlite3"),
    ), make_server("127.0.0.1", 0, pruebas, server_class=ServidorConHilos) as servidor:
        print(f"Tabla de frecuencias: http://127.0.0.1:{servidor.server_port}/__pruebas/", flush=True)
        servidor.serve_forever()

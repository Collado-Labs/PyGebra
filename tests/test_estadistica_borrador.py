"""Un envío rechazado de la interpretación sigue siendo un borrador: ni se archiva ni se pierde.

Cada prueba pide la página real a Django y ejecuta el estadistica.js real sobre ella con
estadistica_borrador_runner.mjs (Node, sin navegador). Datos inventados.
"""

import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from frontend.web.calculadora.resoluciones.almacen import AlmacenNoDisponible, almacen
from tests.test_estadistica_web import RUTA, HojaTests, envio, setUpModule, tearDownModule  # noqa: F401

NODE = shutil.which("node")
RUNNER = Path(__file__).with_name("estadistica_borrador_runner.mjs")
ALMACEN_DE_LA_HOJA = "frontend.web.calculadora.views_estadistica.almacen"


class _Hoja(HTMLParser):
    """Lo que estadistica.js lee de la página: el cuadro, su marca y si el texto está sin archivar."""

    def __init__(self):
        super().__init__()
        self.datos = {"formulario": False, "marca": "", "valor": "", "pendiente": False, "descartar": False, "cuadro": False}
        self._en_formulario = self._en_cuadro = False

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        if etiqueta == "form" and "data-interpretacion" in atributos:
            self._en_formulario = self.datos["formulario"] = True
        elif etiqueta == "input" and self._en_formulario and atributos.get("name") == "marca":
            self.datos["marca"] = atributos["value"]
        elif etiqueta == "textarea" and atributos.get("id") == "id_interpretacion":
            self._en_cuadro = self.datos["cuadro"] = True
            self.datos["pendiente"] = "data-pendiente" in atributos
        elif etiqueta == "a" and "data-descartar" in atributos:
            self.datos["descartar"] = True

    def handle_endtag(self, etiqueta):
        if etiqueta == "form":
            self._en_formulario = False
        elif etiqueta == "textarea" and self._en_cuadro:
            self._en_cuadro = False
            # El navegador descarta el salto que sigue a <textarea>.
            self.datos["valor"] = self.datos["valor"].removeprefix("\n")

    def handle_data(self, datos):
        if self._en_cuadro:
            self.datos["valor"] += datos


def leer(respuesta):
    hoja = _Hoja()
    hoja.feed(respuesta.content.decode())
    assert hoja.datos["cuadro"], "la página no trae el cuadro de la interpretación"
    return hoja.datos


def crlf(texto):
    """Como lo envía un navegador."""
    return texto.replace("\n", "\r\n")


@unittest.skipUnless(NODE, "hace falta Node para ejecutar estadistica.js")
class BorradorTests(HojaTests):
    def setUp(self):
        super().setUp()
        self.pestana = {}  # sessionStorage: dura lo que la pestaña

    def cargar(self, respuesta, *acciones, tipo="navigate"):
        entrada = {"hoja": leer(respuesta), "almacen": self.pestana, "tipo": tipo, "acciones": list(acciones)}
        proceso = subprocess.run([NODE, str(RUNNER)], input=json.dumps(entrada), capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(proceso.returncode, 0, proceso.stderr)
        salida = json.loads(proceso.stdout)
        self.pestana = salida.pop("almacen")
        return salida

    def ficha(self, nota="Nota corta"):
        identificador = self.calcular().context["resolucion_cuaderno"]["id"]
        if nota:
            self.cliente.post(RUTA, envio(identificador, nota))
        return identificador

    def abrir(self, identificador):
        return self.cliente.get(f"{RUTA}?resolucion={identificador}")

    def archivada(self, identificador):
        return json.loads(almacen().obtener(identificador)[1])["resultado"]["interpretacion"]

    def borradores(self):
        return [v for c, v in self.pestana.items() if not c.endswith("-rechazado")]

    def rechazar(self, identificador, texto, **otros):
        """Escribe en la ficha, envía y devuelve la página de rechazo del cuaderno ocupado."""
        self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
        campos = envio(identificador, crlf(texto), **otros)
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            return self.cliente.post(RUTA, campos)

    def assert_recuperado(self, identificador, texto, archivada="Nota corta"):
        """Reabrir la ficha en la misma pestaña: vuelve el texto, se dice y avisa al salir."""
        pagina = self.abrir(identificador)
        self.assertEqual(leer(pagina)["valor"], archivada)
        self.assertEqual(self.cargar(pagina), {"valor": texto, "recuperado": True, "advierte": True})
        self.assertEqual(self.archivada(identificador), archivada)

    def test_el_rechazo_por_largo_devuelve_el_texto_integro_avisa_y_se_recupera(self):
        for texto in ("m" * 4001, "  \n\n" + "m" * 4001 + "  \n\n\t"):
            with self.subTest(extremos=texto[:2]):
                self.pestana = {}
                identificador = self.ficha()
                self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
                rechazo = self.cliente.post(RUTA, envio(identificador, crlf(texto)))
                self.assertContains(rechazo, 'role="alert"')
                self.assertContains(rechazo, "tiene 4001 caracteres")
                self.assertEqual(leer(rechazo)["valor"], texto)  # también sin JavaScript
                self.assertEqual(self.cargar(rechazo), {"valor": texto, "recuperado": False, "advierte": True})
                self.assertEqual(self.borradores(), [texto])
                self.assert_recuperado(identificador, texto)

    def test_el_cuaderno_ocupado_no_borra_el_borrador_ni_cuando_solo_cambian_espacios(self):
        for texto in ("  Párrafo nuevo sin guardar.\n\n", "Nota corta  \n\n"):
            with self.subTest(texto=texto):
                self.pestana = {}
                identificador = self.ficha()
                rechazo = self.rechazar(identificador, texto)
                self.assertContains(rechazo, "no está disponible")
                self.assertEqual(leer(rechazo)["valor"], texto)
                self.assertTrue(self.cargar(rechazo)["advierte"])
                self.assert_recuperado(identificador, texto)

    def test_un_guardado_valido_limpia_el_borrador_tambien_despues_de_un_rechazo(self):
        for extra in ({}, {"seguir": "pdf"}):
            with self.subTest(**extra):
                self.pestana = {}
                identificador = self.ficha()
                rechazo = self.rechazar(identificador, "Primer intento  ")
                self.cargar(rechazo, ["escribir", "Segundo intento  \n"], ["enviar"])
                guardado = self.cliente.post(RUTA, envio(identificador, "Segundo intento  \r\n", **extra))
                self.assertEqual(guardado.status_code, 302)
                self.assertEqual(self.archivada(identificador), "Segundo intento")  # el guardado sigue recortando
                pagina = self.abrir(identificador)
                self.assertEqual(self.cargar(pagina), {"valor": "Segundo intento", "recuperado": False, "advierte": False})
                self.assertEqual(self.pestana, {})

    def test_la_ficha_que_hereda_el_numero_no_hereda_el_texto_ni_se_escribe(self):
        vieja = self.ficha(nota="")
        texto = "\nSobre la ficha borrada  \n"
        atrasado = envio(vieja, crlf(texto))
        self.cargar(self.abrir(vieja), ["escribir", texto], ["enviar"])
        almacen().eliminar([vieja])
        nueva = self.ficha(nota="")
        self.assertEqual(nueva, vieja)  # recreación idéntica con el mismo número
        rechazo = self.cliente.post(RUTA, atrasado)
        hoja = leer(rechazo)
        self.assertEqual((hoja["valor"], hoja["marca"], hoja["descartar"]), (texto, "", False))
        self.assertTrue(self.cargar(rechazo)["advierte"])
        self.assertEqual(self.archivada(nueva), "")
        self.assertEqual(self.cargar(self.abrir(nueva)), {"valor": "", "recuperado": False, "advierte": False})

    def test_el_cuaderno_reabierto_deja_el_texto_de_solo_lectura_y_avisa(self):
        identificador = self.ficha()
        texto = "  Escrito antes de reabrir el cuaderno\n\n"
        self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
        rechazo = self.cliente.post(RUTA, envio(identificador, crlf(texto), apertura="otra"))
        hoja = leer(rechazo)
        self.assertEqual((hoja["formulario"], hoja["valor"]), (False, texto))
        self.assertTrue(self.cargar(rechazo)["advierte"])
        self.assert_recuperado(identificador, texto)

    def test_volver_sin_este_texto_lo_descarta_y_abrirlo_en_otra_pestana_no(self):
        identificador = self.ficha()
        rechazo = self.rechazar(identificador, "Texto a descartar")
        self.assertTrue(self.cargar(rechazo, ["descartar", {"ctrlKey": True}])["advierte"])
        self.assertEqual(self.borradores(), ["Texto a descartar"])
        self.assertFalse(self.cargar(rechazo, ["descartar"])["advierte"])
        self.assertEqual(self.pestana, {})
        self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": "Nota corta", "recuperado": False, "advierte": False})

    def test_una_pagina_de_rechazo_repetida_no_pisa_un_borrador_mas_nuevo(self):
        identificador = self.ficha()
        rechazo = self.rechazar(identificador, "Rechazado")
        for tipo in ("back_forward", "reload"):
            with self.subTest(tipo=tipo):
                self.pestana = {}
                self.cargar(rechazo)
                self.cargar(rechazo, ["escribir", "Rechazado y ampliado"])
                self.assertEqual(self.cargar(rechazo, tipo=tipo), {"valor": "Rechazado y ampliado", "recuperado": True, "advierte": True})
                self.assertEqual(self.borradores(), ["Rechazado y ampliado"])
        # Volver atrás a esa página cuando el borrador ya se guardó o descartó no lo resucita.
        self.pestana = {}
        self.assertTrue(self.cargar(rechazo, tipo="back_forward")["advierte"])
        self.assertEqual(self.pestana, {})

    def test_sin_fetch_los_colores_no_hacen_pasar_el_borrador_por_archivado(self):
        identificador = self.ficha()
        for texto, pendiente in (("Borrador sin guardar\n", True), ("Nota corta", False)):
            with self.subTest(texto=texto):
                pagina = self.cliente.post(RUTA, envio(identificador, crlf(texto), aplicar="1"))
                hoja = leer(pagina)
                self.assertEqual((hoja["valor"], hoja["pendiente"]), (texto, pendiente))
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            fallo = self.cliente.post(RUTA, envio(identificador, "Borrador", aplicar="1"))
        self.assertTrue(leer(fallo)["pendiente"])

    def test_control_lo_escrito_sin_enviar_avisa_vuelve_y_exportar_no_avisa(self):
        identificador = self.ficha()
        self.assertTrue(self.cargar(self.abrir(identificador), ["escribir", "Sin enviar"])["advierte"])
        self.assert_recuperado(identificador, "Sin enviar")
        self.assertFalse(self.cargar(self.abrir(identificador), ["exportar"])["advierte"])
        self.assertFalse(self.cargar(self.abrir(identificador), ["escribir", "Nota corta"])["advierte"])
        self.assertEqual(self.pestana, {})


if __name__ == "__main__":
    unittest.main()

"""Correspondencia entre navegación, rutas del cuaderno y exportación."""

from tests.test_resoluciones import CuadernoTemporal

from django.test import Client, SimpleTestCase
from django.urls import resolve, reverse

from frontend.web.calculadora import catalogo
from frontend.web.calculadora.exportacion.presentadores import PRESENTADORES
from frontend.web.calculadora.resoluciones import registro
from frontend.web.calculadora.resoluciones.almacen import almacen


# Cada variante guarda su método aunque comparta la entrada del catálogo.
VARIANTES = {
    "regla-falsa": catalogo.METODOS_CERRADOS,
    "secante": catalogo.METODOS_ABIERTOS,
}


class CatalogoArchivableTests(CuadernoTemporal, SimpleTestCase):
    def test_catalogo_y_variantes_corresponden_a_rutas_guardables_y_exportables(self):
        esperadas = dict(VARIANTES)
        for herramienta in catalogo.HERRAMIENTAS:
            with self.subTest(herramienta=herramienta.id):
                if herramienta.disponible:
                    ruta = resolve(herramienta.ruta).url_name
                    self.assertNotIn(ruta, esperadas)
                    esperadas[ruta] = herramienta
                else:
                    self.assertIsNone(herramienta.ruta)

        self.assertEqual(set(esperadas), set(registro.ADAPTADORES))
        self.assertEqual(set(esperadas), set(PRESENTADORES))
        for ruta, herramienta in esperadas.items():
            with self.subTest(ruta=ruta):
                coincidencia = resolve(reverse(f"calculadora:{ruta}", kwargs=dict(herramienta.ruta_kwargs)))
                self.assertEqual(coincidencia.url_name, ruta)
                self.assertEqual(registro.ruta_canonica(coincidencia), ruta)
                self.assertEqual(catalogo.herramienta_por_ruta(coincidencia), herramienta)
                self.assertIs(registro.adaptador(coincidencia), registro.ADAPTADORES[ruta])
                self.assertTrue(callable(PRESENTADORES[ruta]))

    def test_aliases_historicos_conservan_su_papel(self):
        # /sistemas/ puede guardar directamente. El contrato de identidad se prueba en test_resoluciones.
        alias = resolve(reverse("calculadora:sistemas"))
        self.assertEqual(registro.ruta_canonica(alias), "reduccion-filas")
        self.assertEqual(catalogo.herramienta_por_ruta(alias), catalogo.REDUCCION_FILAS)
        self.assertIs(registro.adaptador(alias), registro.ADAPTADORES["reduccion-filas"])
        self.assertNotIn(alias.url_name, PRESENTADORES)

        # El POST de vectores aún se calcula, pero la ruta canónica es la que archiva.
        url = reverse("calculadora:operaciones-vectores")
        coincidencia = resolve(url)
        self.assertEqual(catalogo.herramienta_por_ruta(coincidencia), catalogo.OPERACIONES_MATRICES)
        self.assertIsNone(registro.adaptador(coincidencia))
        self.assertNotIn(coincidencia.url_name, PRESENTADORES)
        respuesta = Client().get(url)
        destino = reverse("calculadora:operaciones-matrices") + "?plantilla=suma-vectores"
        self.assertRedirects(respuesta, destino, status_code=301, fetch_redirect_response=False)

    def test_aliases_que_redirigen_delegan_el_guardado_en_la_ruta_canonica(self):
        cliente = Client()
        for antigua, ruta in [
            ("/matrices/expresiones/", "operaciones-matrices"),
            ("/metodos-numericos/biseccion/", "biseccion"),
            ("/metodos-numericos/regla-falsa/", "regla-falsa"),
            ("/metodos-numericos/newton-raphson/", "newton-raphson"),
            ("/sistemas/gauss/", "reduccion-filas"),
        ]:
            with self.subTest(antigua=antigua):
                self.assertIsNone(registro.adaptador(resolve(antigua)))
                destino = reverse(f"calculadora:{ruta}")
                # Se conserva la consulta de reapertura y el POST sigue en la ruta de destino.
                for enviar, codigo in ((cliente.get, 301), (cliente.post, 308)):
                    respuesta = enviar(f"{antigua}?resolucion=17")
                    ruta_destino, consulta = respuesta["Location"].split("?", 1)
                    self.assertEqual((respuesta.status_code, ruta_destino), (codigo, destino))
                    self.assertIn("resolucion=17", consulta.split("&"))
        self.assertEqual(almacen().listar(), [])

    def test_explorar_graficas_no_archiva_una_resolucion(self):
        cliente = Client()
        for metodo in ("biseccion", "regla-falsa", "newton-raphson", "secante"):
            with self.subTest(metodo=metodo):
                ruta = f"{metodo}-grafica"
                url = reverse(f"calculadora:{ruta}")
                self.assertIsNone(registro.adaptador(resolve(url)))
                self.assertNotIn(ruta, PRESENTADORES)
                respuesta = cliente.post(url, {"funcion": "x^2", "a": "-2", "b": "2"})
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.json()["y"])
        self.assertEqual(almacen().listar(), [])

    def test_la_pagina_de_un_area_no_es_una_herramienta(self):
        area = catalogo.ESTADISTICA
        self.assertIn(area, catalogo.AREAS)
        self.assertTrue(area.disponible)
        coincidencia = resolve(area.ruta)
        self.assertIsNone(catalogo.herramienta_por_ruta(coincidencia))
        self.assertIsNone(registro.adaptador(coincidencia))

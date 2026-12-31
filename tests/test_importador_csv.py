"""El importador CSV como componente: lo que necesita de su anfitrión y lo que le devuelve. Datos inventados.

La lectura de archivos se prueba en test_estadistica_web y las etiquetas en test_estadistica_entrada.
"""

import os

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.web.algebra_web.settings")

import django

django.setup()

from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import QueryDict
from django.template.loader import render_to_string
from django.test import SimpleTestCase

from frontend.web.calculadora.importador_csv import CsvForm, importar

PLANTILLA = "calculadora/components/importar_csv.html"


def enviado(**campos):
    datos = QueryDict(mutable=True)
    datos.update(campos)
    return datos


def usar(datos, archivo=None, **destinos):
    return importar(datos, archivo, True, campo_datos="muestra", campo_nombre="titulo", **destinos)


class AnfitrionTests(SimpleTestCase):
    def test_la_columna_va_a_los_campos_que_nombra_la_hoja(self):
        datos = enviado(csv="X;Y\r\na;b\r\n;d\r\n", columna="0")
        contexto, cambios = usar(datos)
        self.assertEqual((contexto["error"], contexto["abierto"]), ("", False))
        self.assertEqual(cambios, {"muestra": "a\n\n", "titulo": "X"})
        self.assertEqual(datos["sugerido"], "X")

    def test_el_nombre_escrito_en_la_hoja_no_se_pisa(self):
        datos = enviado(csv="X\na\n", columna="0", titulo="Mío", sugerido="Otro")
        self.assertEqual(usar(datos)[1], {"muestra": "a\n"})
        self.assertEqual(datos["sugerido"], "Otro")

    def test_con_problemas_no_cambia_ningun_campo_y_el_importador_queda_abierto(self):
        for campos, archivo in (({"csv": "a;b\n1\n", "columna": "0"}, None), ({"csv": "a\n1\n"}, None),
                                ({"csv": "a\n1\n", "columna": "0"}, SimpleUploadedFile("v.csv", b""))):
            with self.subTest(campos=campos, archivo=archivo):
                contexto, cambios = usar(enviado(**campos), archivo)
                self.assertTrue(contexto["error"])
                self.assertEqual((cambios, contexto["abierto"]), ({}, True))

    def test_un_archivo_solo_se_previsualiza_aunque_se_pida_usar(self):
        datos = enviado(csv="viejo\n1\n", columna="0")
        contexto, cambios = usar(datos, SimpleUploadedFile("v.tsv", b"A\tB\r\n1\t2\r\n"))
        self.assertEqual((cambios, contexto["usada"], datos["csv"]), ({}, None, "A\tB\n1\t2\n"))
        self.assertEqual([c["rotulo"] for c in contexto["lectura"]["columnas"]], ["A", "B"])

    def test_el_formulario_de_vuelta_conserva_lo_enviado(self):
        nuevo = CsvForm.para_hoja(sugerido="Ejemplo")
        self.assertEqual((nuevo["encabezado"].value(), nuevo["sugerido"].value(), nuevo["csv"].value()), ("si", "Ejemplo", None))
        vuelta = CsvForm.para_hoja(enviado(csv="a\n1\n", separador="coma", encabezado="no", columna="0", sugerido="a"))
        self.assertEqual([vuelta[c].value() for c in ("csv", "separador", "encabezado", "columna", "sugerido")],
                         ["a\n1\n", "coma", "no", "0", "a"])
        self.assertEqual(CsvForm.para_hoja(enviado())["encabezado"].value(), "si")


class PlantillaTests(SimpleTestCase):
    def test_sin_encabezado_se_recupera_de_un_separador_dudoso(self):
        datos = enviado(csv="7,5\n8,2\n", encabezado="no", columna="0")
        dudoso = usar(datos)[0]
        self.assertIn("más de una forma", dudoso["error"])
        datos["separador"] = "ninguno"
        contexto, cambios = usar(datos)
        self.assertEqual((contexto["error"], cambios["muestra"], cambios["titulo"]), ("", "7,5\n8,2\n", ""))

    def test_el_destino_de_la_columna_lo_dice_la_hoja(self):
        datos = enviado(csv="V\n" + "".join(f"{i}\n" for i in range(10)))
        contexto = importar(datos, None, False, campo_datos="muestra", campo_nombre="titulo")[0]
        html = render_to_string(PLANTILLA, {"lector": CsvForm.para_hoja(datos), "csv": contexto, "destino_id": "muestra",
                                            "destino_rotulo": "Muestra", "herramienta_actual": {"ruta": "/otra/"}})
        self.assertIn('formaction="/otra/#muestra"', html)
        self.assertIn("Reemplaza lo que haya en «Muestra».", html)
        self.assertIn("Se muestran las primeras 8 filas; quedan 2.", html)
        self.assertNotIn("Observaciones", html)

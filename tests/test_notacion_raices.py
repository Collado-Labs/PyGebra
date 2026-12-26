"""Agrupación visible de la notación de f(x): el MathML y el PDF deben leerse como la función calculada."""

import os
import unittest
from xml.etree.ElementTree import fromstring

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.web.algebra_web.settings")
import django
django.setup()

from django.test import Client, SimpleTestCase
from django.urls import reverse
from backend.funciones_reales import FuncionReal
from frontend.web.calculadora.exportacion import escritura, fuente, matematica
from frontend.web.calculadora.notacion_raices import vista_matematica
from frontend.web.calculadora.templatetags.raices import vista_funcion
from tests.test_exportacion import CON_MOTOR, componer
from tests.test_resoluciones import CuadernoTemporal


def leido(nodo):
    """El MathML en una línea con lo que se ve: solo los paréntesis que dibuja y el alcance de cada estructura."""
    etiqueta = nodo.tag.rsplit("}", 1)[-1]
    if etiqueta in ("mi", "mn", "mo"):
        return nodo.text
    hijos = [leido(hijo) for hijo in nodo]
    if etiqueta == "mfrac":
        return "frac[{}|{}]".format(*hijos)
    if etiqueta == "msup":
        return "sup[{}|{}]".format(*hijos)
    if etiqueta == "msqrt":
        return f"sqrt[{''.join(hijos)}]"
    return "".join(hijos)


def notacion(texto):
    return leido(fromstring(vista_matematica(FuncionReal(texto))["mathml"])).removeprefix("f(x)=")


# entrada: (lo que se ve en la app, f(x) calculada a mano)
CASOS = {
    "(x/2)^2": ("sup[(frac[x|2])|2]", lambda x: (x / 2) ** 2),
    "(x/2)^2 - 1": ("sup[(frac[x|2])|2]−1", lambda x: (x / 2) ** 2 - 1),
    "(1/x)^3": ("sup[(frac[1|x])|3]", lambda x: (1 / x) ** 3),
    "((x+1)/(x-3))^2": ("sup[(frac[x+1|x−3])|2]", lambda x: ((x + 1) / (x - 3)) ** 2),
    # Sin paréntesis de más: la barra de fracción ya agrupa.
    "x^2/2": ("frac[sup[x|2]|2]", lambda x: x ** 2 / 2),
    "e^(x/2)": ("sup[e|frac[x|2]]", lambda x: 2.718281828459045 ** (x / 2)),
    "x/2*x": ("frac[x|2]·x", lambda x: x / 2 * x),
    # Ya se veían bien.
    "(x+1)^2": ("sup[(x+1)|2]", lambda x: (x + 1) ** 2),
    "(2x)^2": ("sup[(2·x)|2]", lambda x: (2 * x) ** 2),
    "(x²)^3": ("sup[(sup[x|2])|3]", lambda x: x ** 6),
    "(-x)^2": ("sup[(−x)|2]", lambda x: (-x) ** 2),
}


class NotacionMathMLTests(unittest.TestCase):
    def test_agrupacion_y_valor(self):
        for texto, (visible, referencia) in CASOS.items():
            with self.subTest(texto=texto):
                self.assertEqual(notacion(texto), visible)
                f = FuncionReal(texto)
                for x in (1.0, 2.5):
                    self.assertAlmostEqual(f(x), referencia(x))

    def test_cociente_como_base_dentro_de_una_igualdad_y_bajo_un_signo(self):
        self.assertEqual(notacion("(x/2)^2 = 1"), "(sup[(frac[x|2])|2])−(1)")
        self.assertEqual(notacion("-(x/2)^2"), "−sup[(frac[x|2])|2]")


class NotacionEnLaAplicacionTests(CuadernoTemporal, SimpleTestCase):
    ESCRITA = "(x/2)^2 - 1"

    def resolver(self, ruta, **datos):
        return Client().post(reverse(f"calculadora:{ruta}"), {"funcion": self.ESCRITA, **datos})

    def casos(self):
        yield "biseccion", {"a": "1", "b": "3.5"}, "c"
        yield "newton-raphson", {"x0": "3"}, "x"

    def test_el_resultado_la_entrada_y_lo_archivado_coinciden(self):
        for ruta, datos, clave in self.casos():
            with self.subTest(ruta=ruta):
                respuesta = self.resolver(ruta, **datos)
                vista = respuesta.context_data["datos_raices"]
                self.assertEqual(vista["funcion_original"], self.ESCRITA)
                self.assertEqual(respuesta.context_data["form"]["funcion"].value(), self.ESCRITA)
                self.assertAlmostEqual(respuesta.context_data["resultado"][clave], 2, delta=1e-3)
                self.assertEqual(leido(fromstring(vista_funcion(vista))), "f(x)=sup[(frac[x|2])|2]−1")
                archivo = fuente.resolucion(respuesta.context_data["resolucion_cuaderno"]["id"])
                self.assertIn(self.ESCRITA, str(archivo))

    @CON_MOTOR
    def test_el_pdf_compuesto_agrupa_el_cociente(self):
        for ruta, datos, _ in self.casos():
            with self.subTest(ruta=ruta):
                identificador = self.resolver(ruta, **datos).context_data["resolucion_cuaderno"]["id"]
                preparado, pdf = componer(fuente.resolucion(identificador), self.carpeta / ruta)
                self.assertIn(r"lr(\( frac(x, 2) \))^(2)", preparado.fuente)
                self.assertGreater(pdf.stat().st_size, 1000)


class NotacionPDFTests(unittest.TestCase):
    def test_la_base_del_exponente_queda_delimitada(self):
        for texto, typst in (
            ("(x/2)^2", r"lr(\( frac(x, 2) \))^(2)"),
            ("(1/x)^3", r"lr(\( frac(1, x) \))^(3)"),
            ("((x+1)/(x-3))^2", r"lr(\( frac(x + 1, x - 3) \))^(2)"),
            ("x^2/2", "frac(x^(2), 2)"),
            ("e^(x/2)", "e^(frac(x, 2))"),
        ):
            with self.subTest(texto=texto):
                self.assertEqual(escritura.mat(matematica.funcion(texto)), typst)


if __name__ == "__main__":
    unittest.main()

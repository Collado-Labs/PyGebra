"""Banco independiente y recorrido de la herramienta de EDO."""

from fractions import Fraction
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import Client, SimpleTestCase
from django.urls import reverse

from backend.ecuaciones_diferenciales import EvaluacionNoAdmitida, resolver
from frontend.web.calculadora.exportacion import servicio
from frontend.web.calculadora.forms_edo import EcuacionDiferencialForm
from frontend.web.calculadora.resoluciones.almacen import almacen
from frontend.web.calculadora.servicios_edo import presentar_edo
from tests.test_exportacion import CON_MOTOR, componer
from tests.test_resoluciones import CuadernoTemporal

BANCO = Path(__file__).parent / "referencias" / "edo.json"
POST = {"metodo": "auto", "expresion": "y′ = y^2", "inicial": "0; 1"}
EVALUACIONES = (("y′=y(0)", "0;2"), ("y′(2)=4", "0;1"), ("y′=y(x+1)", "0;1"))


class EcuacionesDiferencialesTests(SimpleTestCase):
    def test_evaluaciones_invalidas_antes_de_elegir_metodo_o_simplificar(self):
        for ecuacion, datos in EVALUACIONES:
            for metodo, _ in EcuacionDiferencialForm.base_fields["metodo"].choices:
                with self.subTest(ecuacion=ecuacion, metodo=metodo):
                    with self.assertRaisesRegex(EvaluacionNoAdmitida, "Condición inicial"):
                        resolver(ecuacion, metodo, datos.split(";"), "2x+1")
        for ecuacion in (
            "y' = 2y ( x − 1 )", "y’ ( 1/2 ) = 3", "dy / dx (0) = 4", "dy/dx(x)=1",
            "y′′(x^2) = y", "y″ = y'' (−1)", "2y″(3) = 6", "y′ = 0*y(x+0)",
            "((y′))(2)=4", "y′=d1(0)", "y′=2d2(x+1)", "y′=y((x))",
        ):
            with self.subTest(ecuacion=ecuacion), self.assertRaises(EvaluacionNoAdmitida):
                resolver(ecuacion, "clasificar")

    def test_producto_explicito_y_factores_inequivocos(self):
        # La derivada de exp(x²/2+x) es (x+1) por la misma exponencial.
        for producto in ("y*(x+1)", "y · (x+1)", "(x+1)y", "y(x)(x+1)", "(x+1)*y ( x )"):
            with self.subTest(producto=producto):
                resultado, muestra, _ = resolver(f"y′={producto}", "auto", (0, 1))
                self.assertEqual(resultado["respuesta"], "y(x) = exp(1/2 x² + x)")
                for x in (-1, 0, 1):
                    self.assertAlmostEqual(muestra(x), math.exp(x*x/2 + x))
        for ecuacion in ("2y′(x)=4", "y′*(2)=4", "2dy/dx=4"):
            with self.subTest(ecuacion=ecuacion):
                self.assertEqual(resolver(ecuacion, "auto", (0, 1))[0]["respuesta"], "y(x) = 2 x + 1")
        for coeficiente in ("2y(x)", "2 y ( x )", "2*y", "2*y(x)"):
            with self.subTest(coeficiente=coeficiente):
                resultado, muestra, _ = resolver(f"y′={coeficiente}", "auto", (0, 1))
                self.assertEqual(resultado["respuesta"], "y(x) = exp(2 x)")
                self.assertAlmostEqual(muestra(1), math.exp(2))

    def test_resolver_y_verificar_en_x(self):
        for derivada in ("dy/dx", "dy / dx", "y′(x)", "y ' ( x )", "y’(x)"):
            with self.subTest(derivada=derivada):
                ecuacion = f"{derivada} + y(x) = x + 1"
                self.assertEqual(resolver(ecuacion, "auto", (0, 0))[0]["respuesta"], "y(x) = x")
                self.assertEqual(resolver(ecuacion, "verificar", (0, 0), "x")[0]["caso"], "residuo cero")
        for derivada in ("y′′(x)", "y″ ( x )", "y''(x)", "y’’(x)"):
            with self.subTest(derivada=derivada):
                ecuacion = f"{derivada} + y(x) = 0"
                self.assertEqual(resolver(ecuacion, "clasificar")[0]["respuesta"], "EDO lineal de orden 2.")
                self.assertAlmostEqual(resolver(ecuacion, "auto", (0, 0, 1))[1](1), math.sin(1))
                self.assertEqual(resolver(f"{derivada}=2", "verificar", (0, 0, 1),
                                          "x(x+1)")[0]["caso"], "residuo cero")

    def test_candidata_no_oculta_evaluaciones_al_cancelar(self):
        for candidata in ("x+y(0)", "x+y(2)-2y", "x+2y (0)", "x+0*y(x)", "x+d1(0)", "x+(y)(0)"):
            with self.subTest(candidata=candidata), self.assertRaisesRegex(EvaluacionNoAdmitida, "polinomio de x"):
                resolver("y′=1", "verificar", (0, 0), candidata)

    def test_banco_independiente(self):
        for caso in json.loads(BANCO.read_text(encoding="utf-8")):
            with self.subTest(caso=caso["nombre"]):
                candidata = caso.get("candidata", "")
                inicial = tuple(map(Fraction, caso["inicial"].split(";"))) if caso.get("inicial") else ()
                datos = {"expresion": caso["ecuacion"], "metodo": "verificar" if candidata else "auto",
                         "inicial": inicial, "candidata": candidata}
                esperado = caso["esperado"]
                if esperado == "invalida":
                    with self.assertRaisesRegex(ValueError, "división entre cero"):
                        presentar_edo(datos)
                    continue
                resultado = presentar_edo(datos)
                observado = resultado["respuesta"] if " = " in esperado else resultado.get("caso")
                self.assertEqual(observado.replace(" ", ""), esperado.replace(" ", ""))
                self.assertTrue(caso["razon"])

    def test_recta_de_pendientes_y_rama_sin_cruzar_singularidad(self):
        resultado = presentar_edo(POST | {"inicial": (0, 1), "candidata": ""})
        self.assertIn("(−∞, 1)", " ".join(resultado["restricciones"]))
        campo, curva, punto = resultado["grafica"]["series"]
        a, b = next((a, b) for a, b in zip(campo["puntos"][::3], campo["puntos"][1::3])
                    if all(math.isclose((u + v) / 2, esperada) for u, v, esperada in zip(a, b, (0, 1))))
        self.assertAlmostEqual((b[1] - a[1]) / (b[0] - a[0]), 1)
        self.assertIn([0.5, 2.0], curva["puntos"])
        self.assertTrue(all(p is None or p[0] < 1 for p in curva["puntos"]))
        self.assertEqual(punto["puntos"], [[0.0, 1.0]])

    def test_separacion_conserva_exacto_un_recíproco_no_binario(self):
        solucion, muestra, _ = resolver("y′ = y^2", "separable", (0, 3))
        self.assertEqual(solucion["respuesta"], "1/y = −x + 1/3")
        self.assertEqual(muestra(Fraction(1, 6)), 6)

    def test_caracteristica_irracional_con_desplazamiento(self):
        resultado, muestra, _ = resolver("y″ = 2y", "caracteristica", (1, 0, 1))
        self.assertIn("√(2)", resultado["respuesta"])
        self.assertEqual(muestra(1), 0)
        self.assertAlmostEqual(muestra(2), math.sinh(math.sqrt(2)) / math.sqrt(2))

    def test_forma_diferente_clasifica_y_limita_metodo(self):
        salida, _, _ = resolver("x*y″ + (y′)^2 = 4", "clasificar")
        self.assertEqual(salida["respuesta"], "EDO no lineal de orden 2.")
        salida, _, _ = resolver("y′ = x", "caracteristica")
        self.assertEqual(salida["caso"], "fuera_alcance")
        with self.assertRaisesRegex(ValueError, "indica x₀; y₀; y′₀"):
            resolver("y″ = y", "auto", (0, 1))


class EcuacionesDiferencialesWebTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Client()
        self.ruta = reverse("calculadora:ecuaciones-ordinarias")

    def test_evaluaciones_no_generan_resoluciones_en_ningun_modo(self):
        for ecuacion, inicial in EVALUACIONES:
            for metodo, _ in EcuacionDiferencialForm.base_fields["metodo"].choices:
                with self.subTest(ecuacion=ecuacion, metodo=metodo):
                    pagina = self.cliente.post(self.ruta, {"metodo": metodo, "expresion": ecuacion,
                                                           "inicial": inicial, "candidata": "2x+1"})
                    self.assertContains(pagina, "y*(x+1)")
                    self.assertEqual(set(pagina.context_data["form"].errors), {"expresion"})
                    self.assertIsNone(pagina.context_data["resultado"])
                    self.assertIsNone(pagina.context_data["resolucion_cuaderno"])
        self.assertEqual(almacen().listar(), [])

    def test_producto_explicito_se_guarda_y_reabre(self):
        pagina = self.cliente.post(self.ruta, POST | {"expresion": "y′=y*(x+1)", "inicial": "0;1"})
        aviso = pagina.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        self.assertEqual(aviso["resumen"], "y(x) = exp(1/2 x² + x)")
        self.assertEqual(self.cliente.get(aviso["url"]).context_data["resultado"], pagina.context_data["resultado"])

    def test_catalogo_y_entrada_invalida(self):
        area = self.cliente.get(reverse("calculadora:area", kwargs={"area": "ecuaciones-diferenciales"}))
        self.assertContains(area, self.ruta)
        self.assertIn("edo", self.cliente.get(self.ruta).context_data["perfiles_teclado"])
        respuesta = self.cliente.post(self.ruta, POST | {"expresion": "y′ = 1/0"})
        self.assertContains(respuesta, "división entre cero")
        self.assertIsNone(respuesta.context_data["resolucion_cuaderno"])

    @CON_MOTOR
    def test_reapertura_y_pdf_tres_niveles(self):
        pagina = self.cliente.post(self.ruta, POST)
        aviso = pagina.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        with patch("frontend.web.calculadora.views_edo.presentar_edo", side_effect=AssertionError("recalculó")):
            reabierta = self.cliente.get(aviso["url"])
        self.assertEqual(reabierta.context_data["resultado"], pagina.context_data["resultado"])
        documento = servicio.arbol("resolucion", aviso["id"])
        for nivel in ("completo", "esencial", "respuestas"):
            with self.subTest(nivel=nivel), TemporaryDirectory() as tmp:
                preparado, pdf = componer(documento, Path(tmp), nivel=nivel)
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
                self.assertEqual(bool(preparado.recursos), nivel == "completo")
                self.assertEqual("Separa e integra" in preparado.fuente, nivel != "respuestas")
                self.assertIn("Intervalo maximal", preparado.fuente)

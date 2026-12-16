"""ED-02 y AV-01: cada símbolo del procedimiento está definido y las agrupaciones llegan a la web y al PDF."""

from fractions import Fraction
import html
import math
import os
import re

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.web.algebra_web.settings")

import django
from django.test import SimpleTestCase

django.setup()

from backend.analisis_vectorial import curvas, diferencial, geometria
from backend.ecuaciones_diferenciales import resolver
from frontend.web.calculadora.exportacion import escritura, matematica
from frontend.web.calculadora.templatetags.componentes import notacion


def pasos(resultado):
    return {paso["titulo"]: paso for paso in resultado["pasos"]}


def en_web(formula):
    """El texto que se lee en la hoja, sin las etiquetas que añade el filtro."""
    return html.unescape(re.sub(r"<[^>]+>", "", notacion(formula)))


def racional(texto):
    return Fraction(texto.strip("()").replace("−", "-"))


def valor(nodo):
    """Evalúa el árbol que compone el PDF: si se perdiera una agrupación, el cociente cambiaría."""
    tipo = nodo[0]
    if tipo == "num":
        return Fraction(nodo[1])
    if tipo == "frac":
        return valor(nodo[1]) / valor(nodo[2])
    if tipo == "paren":
        return valor(nodo[1])
    partes = nodo[1]
    if partes[0] == matematica.MENOS:
        return -valor(("row", partes[1:]))
    if len(partes) == 1:
        return valor(partes[0])
    numerador, barra, denominador = partes
    assert barra == ("op", "/"), nodo
    return valor(numerador) / valor(denominador)


class FactorIntegranteTests(SimpleTestCase):
    # ecuación, inicial, p, q, P, Y y la solución esperada, escritas a mano.
    CASOS = (
        ("y′+2x*y=0", (0, 3), lambda x: 2*x, lambda x: 0, "x²", None, lambda x: 3*math.exp(-x*x)),
        ("y′+2x*y=0", (1, 3), lambda x: 2*x, lambda x: 0, "x²", None, lambda x: 3*math.exp(1 - x*x)),
        ("y′+2x*y=0", (-1, -2), lambda x: 2*x, lambda x: 0, "x²", None, lambda x: -2*math.exp(1 - x*x)),
        ("y′+y=1", (1, 3), lambda x: 1, lambda x: 1, "x", lambda x: 1, lambda x: 1 + 2*math.exp(1 - x)),
        ("y′+y=1", (0, 1), lambda x: 1, lambda x: 1, "x", lambda x: 1, lambda x: 1),  # amplitud cero
        ("y′+y=x", (-2, 0), lambda x: 1, lambda x: x, "x", lambda x: x - 1, lambda x: x - 1 + 3*math.exp(-2 - x)),
        ("2y′+4y=2", (0, "-1/2"), lambda x: 2, lambda x: 1, "2 x", lambda x: Fraction(1, 2),
         lambda x: .5 - math.exp(-2*x)),
    )

    def test_factor_particular_y_constante_definidos_y_coherentes_con_el_dato(self):
        for ecuacion, inicial, p, q, primitiva, particular, esperada in self.CASOS:
            with self.subTest(ecuacion=ecuacion, inicial=inicial):
                x0, y0 = map(Fraction, inicial)
                resultado, muestra, _ = resolver(ecuacion, "auto", inicial)
                por_titulo = pasos(resultado)
                factor = por_titulo["Calcula el factor integrante"]["formula"]
                self.assertRegex(factor, r"^P′\(x\) = p\(x\) = .+; μ\(x\) = exp\(P\(x\)\) = exp\(")
                self.assertTrue(factor.endswith(f"exp({primitiva})"), factor)

                producto = por_titulo["Multiplica por el factor"]["formula"]
                self.assertTrue(producto.startswith("(μ(x) y(x))′ = μ(x)·q(x)"), producto)
                if particular is None:
                    self.assertEqual(producto, "(μ(x) y(x))′ = μ(x)·q(x) = μ(x)·0 = 0")
                else:
                    self.assertIn("; q(x) = ", producto)
                    self.assertIn("Y(x) = ", por_titulo["Construye una particular polinómica"]["formula"])
                # La hoja web no junta μ(x) con lo que multiplica.
                self.assertIn("μ(x)·q(x)", en_web(producto))

                ajuste = por_titulo["Ajusta la solución homogénea"]
                escrito = re.search(r"(Y\(x\) = 0; )?A = y₀ − Y\(x₀\) = (\S+) − (\S+) = (\S+)$", ajuste["formula"])
                self.assertIsNotNone(escrito, ajuste["formula"])
                self.assertEqual(bool(escrito[1]), particular is None)
                en_x0 = particular(x0) if particular else 0
                self.assertEqual(tuple(map(racional, escrito.group(2, 3, 4))), (y0, en_x0, y0 - en_x0))
                self.assertIn("y(x) = Y(x) + A·exp(−(P(x) − P(x₀)))", ajuste["detalle"])
                self.assertIn(f"x₀ = {str(x0).replace('-', '−')}", ajuste["detalle"])

                # Sustitución independiente en la ecuación y en la condición inicial.
                self.assertAlmostEqual(muestra(x0), y0)
                for x in (x0, x0 + Fraction(1, 3), x0 - Fraction(1, 2)):
                    paso = Fraction(1, 10**5)
                    derivada = (muestra(x + paso) - muestra(x - paso)) / float(2*paso)
                    self.assertAlmostEqual(derivada + p(x)*muestra(x), q(x), places=5)
                    self.assertAlmostEqual(muestra(x), esperada(float(x)))

    def test_sin_condicion_inicial_la_constante_es_arbitraria(self):
        for ecuacion, homogenea in (("y′+2x*y=0", True), ("y′+y=1", False)):
            with self.subTest(ecuacion=ecuacion):
                resultado, muestra, _ = resolver(ecuacion, "auto")
                general = pasos(resultado)["Escribe la solución general"]
                self.assertEqual(general["formula"], ("Y(x) = 0; " if homogenea else "") + "y(x) = Y(x) + C exp(−P(x))")
                self.assertIn("arbitraria", general["detalle"])
                self.assertIn("C exp(", resultado["respuesta"])
                self.assertNotIn("A =", str(resultado["pasos"]))
                self.assertIsNone(muestra)

    def test_cuadratura_exacta_define_variable_de_integracion_y_constante(self):
        for inicial, formula in (
            ((), "μ(x) y(x) = C + ∫[0, x] μ(t)·q(t) dt"),
            ((1, 3), "μ(x) y(x) = μ(x₀)·y₀ + ∫[x₀, x] μ(t)·q(t) dt; x₀ = 1; y₀ = 3"),
        ):
            with self.subTest(inicial=inicial):
                resultado, muestra, _ = resolver("y′+2x*y=1", "auto", inicial)
                self.assertEqual(resultado["caso"], "lineal_cuadratura")
                self.assertIsNone(muestra)
                por_titulo = pasos(resultado)
                self.assertEqual(por_titulo["Multiplica por el factor"]["formula"],
                                 "(μ(x) y(x))′ = μ(x)·q(x); q(x) = 1")
                integrada = por_titulo["Integra la derivada del producto"]
                self.assertEqual(integrada["formula"], formula)
                self.assertIn("t es la variable de integración", integrada["detalle"])
                web = en_web(formula)
                for producto in re.findall(r"μ\([^)]+\)·[qy]", formula):
                    self.assertIn(producto, web)

    def test_respuesta_en_cuadratura_mantiene_el_producto_y_los_limites(self):
        for inicial, termino, inferior in (
            ((), "C", "0"), ((1, 3), "μ(1)·(3)", "1"),
            ((Fraction(-1, 3), Fraction(-7, 5)), "μ(−1/3)·(−7/5)", "−1/3"),
        ):
            with self.subTest(inicial=inicial):
                r, _, _ = resolver("y′+2x*y=1", "auto", inicial)
                respuesta = r["respuesta"]
                self.assertEqual(respuesta, f"y(x) = [{termino} + ∫[{inferior}, x] μ(t)·q(t) dt] / μ(x)")
                self.assertIn(termino, en_web(respuesta))
                self.assertIn("μ(t)·q(t)", en_web(respuesta))
                self.assertEqual(escritura.mat(matematica.lineal(respuesta)).count("dot.op"), 2 if inicial else 1)
        self.assertEqual(en_web("2·(x + 1) + 3·x"), "2(x + 1) + 3x")


class ProyeccionTests(SimpleTestCase):
    CASOS = (
        ("1;0", "1/2;0"), ("1/2;-3/4", "-2/3;1/5"), ("-1/2;0", "-1/3;0"), ("3;4", "-2;0"), ("0;1", "1;0"),
        ("1;2;3", "1/7;-2;5/3"), ("1;0;0", "0;0;1/2"), ("999999999/7;1", "1/999999999;-5"), ("-2;-2", "1;1"),
    )

    def test_componente_escalar_agrupa_el_producto_y_la_norma(self):
        for u, v in (("1/2;0", "1;1"), ("-2;0", "1;1"), ("0;1", "1;0"),
                     ("1;1", "1;-1"), ("1;2", "3;4"), ("1;0", "1/2;1"),
                     ("123456789/7;-2/9;5", "-1/987654321;3/11;0")):
            with self.subTest(u=u, v=v):
                a, b = [list(map(Fraction, s.split(";"))) for s in (u, v)]
                ab = sum(x*y for x, y in zip(a, b))
                bb = sum(y*y for y in b)
                texto = geometria({"u": u.split(";"), "v": v.split(";")})["respuestas"]["Componente escalar sobre B"]
                if not ab or bb == 25:
                    self.assertEqual(texto, "0" if not ab else "11/5")
                    continue
                numerador, raiz = texto.split("/√")
                if ab < 0 or ab.denominator != 1:
                    self.assertRegex(numerador, r"^\(.+\)$")
                self.assertEqual((racional(numerador), racional(raiz)), (ab, bb))
                cociente, = matematica.lineal(texto)[1]
                self.assertEqual((cociente[0], cociente[2][0]), ("frac", "sqrt"))
                self.assertEqual((valor(cociente[1]), valor(cociente[2][1])), (ab, bb))
        self.assertEqual(matematica.lineal("f(x)/√(2)")[1][2], ("op", "/"))

    def test_tangente_y_derivada_en_direccion_fraccionaria(self):
        curva = curvas(dict(p="t/2", q="-t/2", r="0", parametro="1", intervalo=["0", "2"]))
        self.assertEqual(curva["respuestas"]["Tangente unitaria"], "((1/2)/√(1/2), (−1/2)/√(1/2), 0)")
        # ∇f(1,0) = (2,1), u = (−1,1)/√2, luego Dᵤf = −1/√2.
        grad = diferencial(dict(expresion="x^2+y", punto=["1", "0"], direccion=["-1/2", "1/2"]))
        self.assertEqual(grad["respuestas"]["Derivada direccional"], "(−1/2)/√(1/2)")
        self.assertIn("u = ((−1/2)/√(1/2), (1/2)/√(1/2)); Dᵤf = (−1/2)/√(1/2)", str(grad["pasos"]))

    def test_cociente_multiplicacion_y_vector_contra_producto_punto_exacto(self):
        for u, v in self.CASOS:
            with self.subTest(u=u, v=v):
                a, b = ([Fraction(n) for n in texto.split(";")] for texto in (u, v))
                ab, bb = sum(map(Fraction.__mul__, a, b)), sum(n*n for n in b)
                proyeccion = [ab / bb * n for n in b]
                resultado = geometria({"u": u.split(";"), "v": v.split(";")})
                formula = pasos(resultado)["Escala el vector de referencia"]["formula"]
                nombre, general, cociente, escalar, vector = formula.split(" = ")
                self.assertEqual((nombre, general), ("proyᵦ(A)", "((A · B)/(B · B)) B"))
                self.assertTrue(cociente.endswith(" B") and escalar.endswith(" B"), formula)
                self.assertEqual([racional(n) for n in vector.strip("()").split(", ")], proyeccion)
                # El resultado exacto no cambia.
                self.assertEqual(resultado["respuestas"]["Producto punto"], str(ab).replace("-", "−"))
                self.assertEqual(resultado["respuestas"]["Proyección de A sobre B"], vector)

                # Las agrupaciones sobreviven al árbol del PDF y a la hoja web.
                nodos = matematica.lineal(formula)[1]
                cortes = [i for i, n in enumerate(nodos) if n == ("op", "=")]
                self.assertEqual(len(cortes), 4)
                for desde, hasta, factor in ((cortes[1], cortes[2], cociente), (cortes[2], cortes[3], escalar)):
                    self.assertEqual(nodos[hasta - 1], ("var", "B", None))
                    self.assertEqual(valor(("row", nodos[desde + 1:hasta - 1])), ab / bb, factor)
                web = en_web(formula)
                self.assertIn("((A · B)/(B · B))", web)
                self.assertIn(cociente, web)
                self.assertIn(escalar, web)

    def test_cociente_racional_del_caso_reportado(self):
        formula = pasos(geometria({"u": ["1", "0"], "v": ["1/2", "0"]}))["Escala el vector de referencia"]["formula"]
        self.assertEqual(formula, "proyᵦ(A) = ((A · B)/(B · B)) B = ((1/2)/(1/4)) B = 2 B = (1, 0)")
        typst = escritura.mat(matematica.lineal(formula))
        self.assertIn("lr(\\( lr(\\( frac(1, 2) \\)) slash lr(\\( frac(1, 4) \\)) \\)) B", typst)

    def test_referencia_nula_no_divide(self):
        for u, v in (("1;2", "0;0"), ("1;2;3", "0;0;0"), ("0;0", "0;0")):
            with self.subTest(u=u, v=v):
                resultado = geometria({"u": u.split(";"), "v": v.split(";")})
                self.assertEqual(resultado["respuestas"]["Proyección de A sobre B"], "Indeterminada para B nulo")
                self.assertNotIn("Escala el vector de referencia", pasos(resultado))
                self.assertNotIn("Componente escalar sobre B", resultado["respuestas"])

    def test_normas_area_y_producto_cruz_no_cambian(self):
        resultado = geometria({"u": ["1", "2", "2"], "v": ["2", "-1", "2"]})["respuestas"]
        self.assertEqual((resultado["Norma de A"], resultado["Norma de B"], resultado["Componente escalar sobre B"]),
                         ("3", "3", "4/3"))
        self.assertEqual((resultado["Producto cruz"], resultado["Área del paralelogramo"], resultado["Área del triángulo"]),
                         ("(6, 2, −5)", "√(65)", "√(65/4)"))

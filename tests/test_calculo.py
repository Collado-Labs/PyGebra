"""Banco independiente de Cálculo y regresiones de motor, cuaderno y PDF."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

import sympy as sp

from backend.calculo.ejecucion import _Proceso
from backend.calculo.grafica import dibujar
from backend.calculo.limites import combinar, valor
from backend.calculo.motor import resolver
from backend.calculo.simbolico import X, adaptar_funcion, leer
from tests.test_resoluciones import CASOS, CuadernoTemporal

from django.test import SimpleTestCase
from frontend.web.calculadora.resoluciones.almacen import almacen
from tests.test_exportacion import CON_MOTOR, componer


BANCO = json.loads((Path(__file__).parent / "fixtures/calculo_v022.json").read_text(encoding="utf-8"))
LIMITES = {
    "L01": ("3x²-x", "2", "exacto", "10", "Sustitución"),
    "L02": ("(x²-1)/(x-1)", "1", "exacto", "2", "cancelación"),
    "L03": ("(√(1+x)-1)/x", "0", "exacto", "1/2", "conjugado"),
    "L04": ("sen(x)/x", "0", "exacto", "1", "encaje"),
    "L05": ("abs(x)/x", "0", "inexistente", None, "signo"),
    "L06": ("1/x", "0", "inexistente", None, "signo"),
    "L07": ("1/x²", "0", "infinito_positivo", "+∞", "signo"),
    "L08": ("√(x)", "0", "sin_acercamiento", None, "Convención"),
    "L09": ("0*(1/(x-1))", "1", "exacto", "0", "sigue excluido"),
    "L10": ("1/(x-x)", "0", "sin_acercamiento", None, "carece de puntos"),
    "L11": ("tan(x)", "π/2", "inexistente", None, "Polo de la tangente"),
    "L12": ("(3x²-1)/(2x²+x)", "+∞", "exacto", "3/2", "Grado dominante"),
    "L13": ("sen(1/x)", "0", "fuera_de_alcance", None, "Método no cubierto"),
    "L14": ("(exp(x)-1)/x", "0", "fuera_de_alcance", None, "Método no cubierto"),
}
DERIVADAS = {
    "D01": ("3x²-4x+1", "", "6·x − 4", None, "Potencia"),
    "D02": ("x·sen(x²)", "", "2·x^2·cos(x^2) + sen(x^2)", None, "Producto"),
    "D03": ("(x+1)/(x-1)", "", "−2/(x^2 − 2·x + 1)", None, "Cociente"),
    "D04": ("ln(x²)", "", "2/x", None, "Cadena"),
    "D05": ("log₁₀(x)", "", "1/(x·ln(10))", None, "log₁₀"),
    "D06": ("abs(x)", "0", "signo(x)", "no_derivable", "Cociente incremental"),
    "D07": ("abs(x)²", "0", "2·x", "exacto", "Potencia par"),
    "D08": ("(x²-1)/(x-1)", "1", "1", "no_definida", "Dominio original"),
    "D09": ("√(x)", "0", "1/(2·√(x))", "no_derivable", "Cociente incremental"),
    "D10": ("x²", "2", "2·x", "exacto", "Recta tangente"),
    "D11": ("√(x⁴)", "0", "2·x", "exacto", "Raíz de un cuadrado"),
    "D12": ("x^x", "2", "x^x·(ln(x) + 1)", "exacto", "base"),
    "D13": ("x^x", "-1", "x^x·(ln(x) + 1)", "fuera_de_alcance", "estrictamente positiva"),
}
PRIMITIVAS = {
    "I01": ("6x²-4x+3", "2·x^3 − 2·x^2 + 3·x", "Linealidad"),
    "I02": ("cos(x)", "sen(x)", "Tabla"),
    "I03": ("1/x", "ln(Abs(x))", "Recíproco"),
    "I04": ("2xcos(x²)", "sen(x^2)", "Sustitución"),
    "I05": ("1/(x-1)²", "−1/(x − 1)", "Sustitución"),
    "I06": ("(x²-1)/(x-1)", "x^2/2 + x", "cancelación"),
    "I07": ("exp(-x²)", None, "técnica"),
    "I08": ("x exp(x)", None, "técnica"),
    "I09": ("tan(x)", None, "intervalos"),
}
DEFINIDAS = {
    "A01": ("x²", "0", "2", "8/3", "F(b) − F(a)"),
    "A02": ("x", "-1", "1", "0", "Área geométrica"),
    "A03": ("x²", "2", "0", "−8/3", "F(b) − F(a)"),
    "A04": ("x²", "2", "2", "0", "degenerado"),
    "A05": ("1/x", "1", "2", "ln(2)", "F(b) − F(a)"),
    "A06": ("1/x", "-1", "1", None, "punto excluido"),
    "A07": ("1/√(x)", "0", "1", None, "punto excluido"),
    "A08": ("(x²-1)/(x-1)", "0", "2", None, "punto excluido"),
    "A09": ("exp(-x²)", "0", "1", None, "técnica"),
    "A10": ("1/x", "0", "0", None, "punto excluido"),
    "A11": ("1/x²", "1", "+∞", None, "impropia"),
}


def exacto(resultado):
    return (resultado.get("valor") or {}).get("exacto")


def limite(f, a, lado="ambos"):
    return resolver("limite", {"funcion": f, "punto": a, "lado": lado})


def derivada(f, a=""):
    return resolver("derivada", {"funcion": f, "punto": a})


def integral(f, a, b):
    return resolver("definida", {"funcion": f, "inferior": a, "superior": b})


def _cuelgue(canal):
    canal.send("listo")
    while True:
        try:
            modo, _ = canal.recv()
        except EOFError:
            return
        if modo == "lento":
            time.sleep(60)
        canal.send(("resultado", str(os.getpid())))


class BancoCalculo(TestCase):
    def test_banco_congelado(self):
        casos = [caso for grupo in BANCO["casos"].values() for caso in grupo]
        self.assertEqual(len(casos), 58)
        self.assertEqual(sum(c[2] == "Esencial" for c in casos), 32)
        self.assertEqual({c[0] for c in casos}, LIMITES.keys() | DERIVADAS.keys() |
                         PRIMITIVAS.keys() | DEFINIDAS.keys() | {f"G{n:02}" for n in range(1, 12)})

    def test_limites_del_banco(self):
        for caso, (f, a, estado, esperado, prueba) in LIMITES.items():
            with self.subTest(caso=caso):
                r = limite(f, a)
                self.assertEqual((r["estado"], exacto(r)), (estado, esperado))
                self.assertIn(prueba, str(r["pasos"]))
        for f, a, esperado in (("abs(x)/x", "0", ("−1", "1")), ("1/x", "0", ("−∞", "+∞")),
                                ("tan(x)", "π/2", ("+∞", "−∞")), ("√(x)", "0", (None, "0"))):
            with self.subTest(f=f):
                self.assertEqual(tuple(exacto(limite(f, a, s)) for s in ("izquierda", "derecha")), esperado)
        self.assertFalse(adaptar_funcion(leer("(√(1+x)-1)/x")).dominio.contiene(0))

    def test_derivadas_del_banco(self):
        for caso, (f, a, esperado, estado_punto, prueba) in DERIVADAS.items():
            with self.subTest(caso=caso):
                r = derivada(f, a)
                self.assertEqual(exacto(r), esperado)
                self.assertEqual(r.get("evaluacion", {}).get("estado"), estado_punto)
                self.assertIn(prueba, str(r["pasos"]))
        self.assertEqual(exacto(derivada("x²", "2")["evaluacion"]), "4")
        self.assertEqual(derivada("x²", "2")["tangente"]["exacto"], "4·x − 4")
        self.assertEqual(exacto(derivada("abs(x)²", "0")["evaluacion"]), "0")
        self.assertEqual(exacto(derivada("√(x⁴)", "0")["evaluacion"]), "0")
        self.assertEqual([exacto(c) for c in derivada("abs(x)", "0")["evaluacion"]["laterales"]], ["−1", "1"])
        self.assertEqual([c["estado"] for c in derivada("√(x)", "0")["evaluacion"]["laterales"]],
                         ["sin_acercamiento", "infinito_positivo"])

    def test_integrales_del_banco(self):
        for caso, (f, esperado, prueba) in PRIMITIVAS.items():
            with self.subTest(caso=caso):
                r = resolver("primitiva", {"funcion": f})
                self.assertEqual(exacto(r), esperado)
                self.assertIn(prueba, str(r))
                if esperado:
                    self.assertTrue(r["constante"])
                    self.assertIn("Verificación por derivación", str(r["pasos"]))
                    if caso == "I01":
                        self.assertNotIn("ln|u|", r["pasos"][-2]["razon"])
                else:
                    self.assertEqual(r["estado"], "fuera_de_alcance")
        for caso, (f, a, b, esperado, prueba) in DEFINIDAS.items():
            with self.subTest(caso=caso):
                r = integral(f, a, b)
                self.assertEqual(exacto(r), esperado)
                self.assertEqual(r["estado"], "exacto" if esperado is not None else "fuera_de_alcance")
                self.assertIn(prueba, str(r))
        self.assertEqual(integral("x", "-1", "1")["area"]["exacto"], "1")
        self.assertEqual(integral("1/x", "1", "2")["valor"]["formatos"]["8"], "≈ 0.69314718")

    def test_g01_g02_g03_g04_g05_g11(self):
        f = adaptar_funcion(leer("(x²-1)/(x-1)"))
        g = dibujar(f, ventana=(sp.Rational(-1, 10), sp.Rational(21, 10)))
        self.assertEqual(len(g["tramos"]), 2)
        self.assertEqual(g["marcas"], [{"x": 1.0, "y": 2.0, "tipo": "abierto"}])
        self.assertLess(max(g["tramos"][0]["x"]), 1)
        self.assertGreater(min(g["tramos"][1]["x"]), 1)
        g = dibujar(adaptar_funcion(leer("tan(x)")), ventana=(sp.S.Zero, sp.pi))
        self.assertEqual(g["polos"], [float(sp.pi/2)])
        self.assertEqual(len(g["tramos"]), 2)
        g = dibujar(adaptar_funcion(leer("√(x)")), ventana=(sp.S.NegativeOne, sp.S.One))
        self.assertEqual(len(g["tramos"]), 1)
        self.assertGreater(min(g["tramos"][0]["x"]), 0)
        self.assertEqual(g["marcas"], [{"x": 0.0, "y": 0.0, "tipo": "cerrado"}])
        g = derivada("x²", "2")["grafica"]
        self.assertEqual((g["punto"], g["imagen"], g["pendiente"]), (2, 4, 4))
        directo, inverso = (integral("x", a, b) for a, b in (("-1", "1"), ("1", "-1")))
        self.assertEqual(directo["grafica"]["regiones"], inverso["grafica"]["regiones"])
        self.assertEqual([v["signo"] for v in directo["grafica"]["regiones"]], [-1, 1])
        g = dibujar(adaptar_funcion(leer("1/(x-x+1)")), ventana=(sp.S.NegativeOne, sp.S.One))
        self.assertEqual(set(g["tramos"][0]["y"]), {1})
        self.assertFalse(g["polos"])

    def test_g06_g08_g10_y_exponentes_exactos(self):
        entrada = "2x + sen(π/2) − √(4)"
        self.assertEqual(exacto(derivada(entrada)), "2")
        self.assertEqual(adaptar_funcion(leer(entrada)).expresion, 2*X - 1)
        self.assertEqual(adaptar_funcion(leer("x^x")).expresion, X**X)
        self.assertEqual(derivada("x^(1+1e−30)", "-1")["estado"], "fuera_de_alcance")
        self.assertEqual(exacto(derivada("x^1", "-1")["evaluacion"]), "1")
        self.assertEqual(exacto(derivada("x^(-cos(π))", "-1")["evaluacion"]), "1")
        grande = "1000000000000000000000000000001"
        self.assertEqual(derivada(f"({grande}+1/2)x")["valor"]["formatos"]["8"], grande + ".5")
        r = derivada("(1/3)x")
        self.assertEqual(exacto(r), "1/3")
        self.assertEqual(r["valor"]["formatos"]["8"], "≈ 0.33333333")

    def test_familias_y_restricciones_adicionales(self):
        self.assertFalse(adaptar_funcion(leer("(x/x)^0")).dominio.contiene(0))
        self.assertEqual(exacto(limite("(x-2)^3/(x-2)^5", "2")), "+∞")
        self.assertEqual(exacto(limite("sin(3x)/x", "0")), "3")
        self.assertEqual(exacto(limite("(-3x³+1)/(x²-2)", "−∞")), "+∞")
        self.assertEqual(exacto(derivada("e^(2x)", "0")["evaluacion"]), "2")
        self.assertIn(exacto(integral("2/(3x+1)", "0", "1")), ("2·ln(4)/3", "4·ln(2)/3"))
        self.assertEqual(derivada("(√(x))²", "0")["evaluacion"]["estado"], "no_derivable")
        self.assertEqual(limite("1/(1/(x-x))", "0")["estado"], "sin_acercamiento")

    def test_dominio_racional_y_polo_trasladado(self):
        r = limite("√((x-1)/(x+1))", "1")
        self.assertEqual(r["dominio"], "(−∞, −1) ∪ [1, +∞)")
        self.assertEqual([l["estado"] for l in r["laterales"]], ["sin_acercamiento", "exacto"])
        self.assertEqual(exacto(r["laterales"][1]), "0")
        self.assertEqual(r["grafica"]["marcas"], [{"x": 1.0, "y": 0.0, "tipo": "cerrado"}])
        r = limite("tan(x+π/2)", "0")
        self.assertEqual([exacto(l) for l in r["laterales"]], ["+∞", "−∞"])
        self.assertEqual(r["grafica"]["polos"], [0.0])
        self.assertEqual(derivada("abs(x)^3", "0")["validez"], "ℝ")

    def test_dominio_puntual_y_regla_de_la_raiz(self):
        resultado = derivada("√(-x²)", "0")
        self.assertEqual(resultado["dominio"], "{0}")
        self.assertEqual(resultado["estado"], "no_derivable")
        self.assertIsNone(resultado["valor"])
        self.assertEqual(resultado["evaluacion"]["estado"], "no_derivable")
        self.assertEqual(derivada("0^x", "2")["estado"], "fuera_de_alcance")
        regla = derivada("√(x⁴)")["pasos"][0]
        self.assertIn("D[√(x^4)] = 2·x", regla["razon"])
        self.assertNotIn("D[x^4]", regla["razon"])

    def test_orden_de_sumas_y_comparacion_exacta(self):
        r = limite("sen(x)/x²+cos(x)/x", "0")
        self.assertEqual(r["estado"], "inexistente")
        self.assertEqual([exacto(l) for l in r["laterales"]], ["−∞", "+∞"])
        self.assertIn("sus coeficientes se suman", r["laterales"][1]["razon"])
        self.assertEqual(limite("sen(x)/x²-cos(x)/x", "0")["estado"], "fuera_de_alcance")
        a = valor(2 * sp.log(2))
        b = valor(sp.log(4))
        self.assertEqual(combinar(a, b).estado, "exacto")
        # Dos cantidades reales simbólicas cuya igualdad no se conoce estructuralmente.
        self.assertEqual(combinar(valor(sp.Symbol("a", real=True)), valor(sp.Symbol("b", real=True))).estado,
                         "no_determinado")

    def test_exploracion_en_ambos_infinitos_no_cruza_un_polo(self):
        r = limite("(3x²−1)/(2x²+x)", "+∞")
        g = r["grafica"]
        self.assertEqual(g["referencia"], 1.5)
        self.assertEqual([x for x, _ in g["sondeo_infinito"]], [1, 2, 4, 8, 16, 32])
        self.assertGreater(g["ventana"][0], 0)
        a, b, lo, hi = g["ventana"]
        self.assertTrue(all(a < x < b and lo < y < hi for x, y in g["sondeo_infinito"]))
        self.assertLess(abs(g["sondeo_infinito"][-1][1] - 1.5), abs(g["sondeo_infinito"][0][1] - 1.5))
        g = limite("x³", "−∞")["grafica"]
        self.assertIsNone(g["referencia"])
        self.assertEqual([x for x, _ in g["sondeo_infinito"]], [-1, -2, -4, -8, -16, -32])

    def test_el_worker_se_termina_al_agotar_tiempo(self):
        from multiprocessing import active_children
        proceso = _Proceso(_cuelgue)
        self.addCleanup(proceso.cerrar)
        estado, pid = proceso.calcular("rápido", {})
        self.assertEqual(estado, "resultado")
        self.assertEqual(proceso.proceso.pid, int(pid))
        self.assertEqual(proceso.calcular("lento", {}, segundos=.05), ("presupuesto", None))
        self.assertNotIn(int(pid), [p.pid for p in active_children()])
        self.assertEqual(proceso.calcular("rápido", {})[0], "resultado")


class IntegralesNulas(TestCase):
    def test_primitivas_y_controles(self):
        for f, esperado in (("0", "0"), ("0*x", "0"), ("x-x", "0"), ("0/2", "0"),
                            ("2", "2·x"), ("-3", "−3·x"), ("2/3", "2·x/3"), ("2*x", "x^2")):
            with self.subTest(funcion=f):
                r = resolver("primitiva", {"funcion": f})
                self.assertEqual(exacto(r), esperado)
                self.assertTrue(r["constante"])
                self.assertEqual(r["pasos"][-2]["regla"], "Verificación por derivación")

    def test_cero_en_el_dominio_original(self):
        f = "(x-x)/(x-1)"
        r = resolver("primitiva", {"funcion": f})
        self.assertEqual(exacto(r), "0")
        self.assertEqual(r["dominio"], "(−∞, 1) ∪ (1, +∞)")
        self.assertIn("independiente en cada componente", r["pasos"][-1]["razon"])
        for funcion, a, b in (("0", "-2", "2"), (f, "-1", "0"), (f, "3", "2")):
            definida = integral(funcion, a, b)
            self.assertEqual(exacto(definida), "0")
            self.assertEqual(definida["area"]["exacto"], "0")
            self.assertNotIn("constante", definida)
        for a, b in (("0", "2"), ("1", "2"), ("1", "1")):
            self.assertEqual(integral(f, a, b)["estado"], "fuera_de_alcance")


class CalculoWeb(CuadernoTemporal, SimpleTestCase):
    def test_g07_g09_y_presupuesto_no_guardan(self):
        ruta = "/calculo/derivadas/"
        for entrada in ("x²=1", "sen(y)", "sen(x,x)", "x" * 513):
            with self.subTest(entrada=entrada[:36]):
                respuesta = self.client.post(ruta, {"funcion": entrada})
                self.assertIn("funcion", respuesta.context_data["form"].errors)
        with patch("frontend.web.calculadora.calculo.views.calcular", return_value=("presupuesto", None)):
            respuesta = self.client.post(ruta, {"funcion": "x"})
        self.assertContains(respuesta, "Presupuesto computacional agotado")
        self.assertIsNone(respuesta.context_data["resolucion_cuaderno"])
        self.assertFalse(almacen().listar())

    def test_una_ordenada_fuera_del_encuadre_no_impide_guardar(self):
        respuesta = self.client.post("/calculo/derivadas/", {"funcion": "1e308", "punto": "2"})
        self.assertContains(respuesta, "Pendiente")
        self.assertContains(respuesta, "No se pudo trazar")
        self.assertEqual(respuesta.context_data["resolucion_cuaderno"]["estado"], "guardada")

    def test_g04_reabrir_e_identidad(self):
        ruta = "/calculo/derivadas/"
        entrada = {"funcion": "x²", "punto": "2"}
        respuesta = self.client.post(ruta, entrada)
        aviso = respuesta.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        self.assertContains(respuesta, "y = 4x − 4")  # notación de la hoja; el resultado archivado conserva 4·x − 4
        self.reiniciar()
        with patch("frontend.web.calculadora.calculo.views.calcular", side_effect=AssertionError):
            historico = self.client.get(aviso["url"])
        self.assertContains(historico, "Desde tu cuaderno")
        self.assertEqual(historico.context_data["resultado"], respuesta.context_data["resultado"])
        otra = self.client.post(ruta, entrada).context_data["resolucion_cuaderno"]
        self.assertEqual(otra["id"], aviso["id"])
        self.assertEqual(otra["estado"], "existente")

    @CON_MOTOR
    def test_g04_pdf_en_tres_niveles(self):
        from frontend.web.calculadora.exportacion import servicio
        ids = [self.client.post("/calculo/derivadas/", {"funcion": "x²", "punto": "2"})
               .context_data["resolucion_cuaderno"]["id"],
               self.client.post("/calculo/integrales/definidas/", {"funcion": "x", "inferior": "-1", "superior": "1"})
               .context_data["resolucion_cuaderno"]["id"]]
        arbol = servicio.arbol("resolucion", ids[0])
        for nivel in ("completo", "esencial", "respuestas"):
            with self.subTest(nivel=nivel), TemporaryDirectory() as carpeta:
                preparado, pdf = componer(arbol, Path(carpeta), nivel=nivel)
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
                self.assertIn("Tangente", preparado.fuente)
                self.assertIn("f′(2)", preparado.fuente)
                self.assertEqual("Procedimiento" in preparado.fuente, nivel != "respuestas")
                self.assertEqual(bool(preparado.recursos), nivel == "completo")
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Cálculo y álgebra lineal")
        url, entrada = CASOS["determinantes"]
        determinante = self.client.post(url, entrada).context_data["resolucion_cuaderno"]["id"]
        for nombre, identificador in zip(("Tangente", "Área", "Determinante"), (*ids, determinante), strict=True):
            ejercicio = cuaderno.crear_ejercicio(nombre, proyecto=proyecto)
            cuaderno.anadir([identificador], ejercicio)
        with TemporaryDirectory() as carpeta:
            preparado, pdf = componer(servicio.arbol("proyecto", proyecto), Path(carpeta), nivel="completo")
            self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
            self.assertIn("Área geométrica", preparado.fuente)
            self.assertIn("Determinantes", preparado.fuente)
            self.assertEqual(len(preparado.recursos), 2)

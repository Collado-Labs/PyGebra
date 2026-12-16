"""DEC-01. Contraste con el formato racional de la biblioteca estándar de Python."""

import json
from fractions import Fraction
from unittest import TestCase
from unittest.mock import patch

import sympy as sp

from backend.calculo.simbolico import numero
from tests.test_calculo import derivada, integral, limite, resolver
from tests.test_compatibilidad_ed_av import documento_historico, guardar_fixture
from tests.test_resoluciones import CuadernoTemporal

from django.test import SimpleTestCase
from django.urls import reverse

from frontend.web.calculadora.exportacion import modelo, servicio
from frontend.web.calculadora.resoluciones import registro
from frontend.web.calculadora.resoluciones.almacen import almacen
from frontend.web.calculadora.resoluciones.servicio import url_reabrir


ENCIMA = "0.025000000000000000000000000001"
DEBAJO = "0.03499999999999999999999999999"


def esperado(valor, p):
    # Fraction.__format__ redondea la fracción directamente. PyGebra omite
    # el cero de relleno del exponente y da prioridad a los decimales exactos.
    fijo = format(valor, f".{p}f")
    if Fraction(fijo) == valor:
        texto = fijo.rstrip("0").rstrip(".")
    elif Fraction(1, 10**p) <= abs(valor) <= 10**12:
        texto = "≈ " + fijo
    else:
        mantisa, exponente = format(valor, f".{p}E").split("E")
        texto = f"≈ {mantisa}E{int(exponente):+d}"
    return texto.replace("-", "−")


class RedondeoCalculo(TestCase):
    def comprobar(self, valor):
        exacto = str(valor).replace("-", "−")
        formatos = {str(p): esperado(valor, p) for p in (2, 4, 6, 8)}
        if valor.denominator == 1:
            formatos = {}
        self.assertEqual(numero(sp.Rational(valor.numerator, valor.denominator)),
                         {"exacto": exacto, "formatos": formatos}, valor)

    def test_empates_y_vecinos_en_ambas_notaciones(self):
        # Perturbación en la mantisa, menor que 10⁻³⁰.
        delta = Fraction(1, 3 * 10**30)
        for p in (2, 4, 6, 8):
            escala = 10**p
            for inferior in (escala + 2, escala + 3, 10 * escala - 1):
                medio = Fraction(2 * inferior + 1, 2 * escala)
                for desplazamiento in (-delta, 0, delta):
                    for factor in (1, Fraction(1, 10**20), 10**13):
                        for signo in (-1, 1):
                            self.comprobar(signo * (medio + desplazamiento) * factor)

    def test_fronteras_y_precedencia_de_exactos(self):
        for valor in (0, 10**100, Fraction(1, 3), Fraction(2 * 10**90 + 1, 2)):
            self.comprobar(Fraction(valor))
        for p in (2, 4, 6, 8):
            for frontera in (Fraction(1, 10**p), Fraction(10**12)):
                for lado in (-1, 0, 1):
                    self.comprobar(frontera + Fraction(lado, 10**50))
        self.assertEqual(derivada("(1e308/3)*x")["valor"]["formatos"]["2"], "≈ 3.33E+307")
        self.assertEqual(derivada("-1e-308*x")["valor"]["formatos"]["8"], "≈ −1.00000000E−308")

    def test_desde_el_racional_sin_aproximacion_intermedia(self):
        with patch.object(sp.Rational, "evalf", side_effect=AssertionError):
            self.comprobar(Fraction(ENCIMA))
            self.comprobar(Fraction(1, 3 * 10**308))
            self.comprobar(Fraction(10**308, 3))

    def test_no_racionales(self):
        self.assertEqual(numero(sp.sqrt(2))["formatos"], {
            "2": "≈ 1.41", "4": "≈ 1.4142", "6": "≈ 1.414214", "8": "≈ 1.41421356"})
        self.assertEqual(numero(sp.pi / 10**20)["formatos"]["4"], "≈ 3.1416E−20")
        self.assertEqual(numero(sp.oo), {"exacto": "+∞", "formatos": {}})

    def test_campos_del_motor(self):
        a = ENCIMA
        d = derivada(a + "*x", a)
        pendiente = d["evaluacion"]
        l = limite("x", a)
        i = integral("1", "0", a)
        for campo in (d["valor"], pendiente["punto"], pendiente["valor"], derivada(a, "1")["tangente"],
                      l["valor"], l["imagen"], l["destino"], *(lado["valor"] for lado in l["laterales"]),
                      i["valor"], i["area"], i["extremos"][1]):
            self.assertEqual(campo["exacto"], str(Fraction(a)))
            self.assertEqual(campo["formatos"]["2"], "≈ 0.03")
        cuspide = derivada(a + "*abs(x)", "0")["evaluacion"]
        self.assertEqual(cuspide["estado"], "no_derivable")
        self.assertEqual([lado["valor"]["formatos"]["2"] for lado in cuspide["laterales"]],
                         ["≈ −0.03", "≈ 0.03"])

    def test_primitiva_conserva_la_expresion_y_la_identidad(self):
        for funcion in (ENCIMA, "x", "1/x"):
            r = resolver("primitiva", {"funcion": funcion})
            self.assertTrue(r["constante"])
            self.assertEqual(r["valor"]["formatos"], {})
        self.assertEqual(registro.ADAPTADORES["integrales-indefinidas"].esquema, 1)


class RedondeoArchivado(CuadernoTemporal, SimpleTestCase):
    def test_sin_aviso_si_la_hoja_solo_muestra_exactos(self):
        datos = {"resultado": derivada("x/2", ENCIMA)}
        adaptador = registro.ADAPTADORES["derivadas-funciones"]
        self.assertNotIn("redondeo_anterior", adaptador.actualizar(datos, 1))

    def test_post_derivadas_signos_y_empates(self):
        for a, redondeado in ((ENCIMA, "0.03"), (DEBAJO, "0.03"), ("0.125", "0.12"), ("0.135", "0.14")):
            for signo in ("", "-"):
                with self.subTest(coeficiente=signo + a):
                    pagina = self.client.post("/calculo/derivadas/", {"funcion": signo + a + "*x"})
                    valor = pagina.context_data["resultado"]["valor"]
                    self.assertEqual(valor["exacto"], str(Fraction(signo + a)).replace("-", "−"))
                    self.assertEqual(valor["formatos"]["2"], "≈ " + ("−" if signo else "") + redondeado)

    def test_misma_entrada_dos_revisiones_sin_recalcular(self):
        # POST sintéticos íntegros en 2b1ea6ab. Solo cambia la variante de dos decimales.
        for caso in ("derivadas", "limites", "integrales"):
            with self.subTest(caso=caso):
                self.comprobar_revisiones(caso)

    def comprobar_revisiones(self, caso):
        texto = documento_historico(caso)
        doc = json.loads(texto)
        ruta = doc["herramienta"]["ruta"]
        antiguo = guardar_fixture(texto, doc)
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto(caso)
        ejercicio = cuaderno.crear_ejercicio("Precisión", proyecto=proyecto)
        cuaderno.anadir([antiguo], ejercicio)
        referencias = cuaderno.referencias(proyecto=proyecto)
        url = reverse("calculadora:" + ruta)
        nueva, repetida = [self.client.post(url, doc["entrada"]).context_data["resolucion_cuaderno"]
                           for _ in range(2)]
        self.assertEqual(nueva["estado"], "guardada")
        self.assertNotEqual(nueva["id"], antiguo)
        self.assertEqual((repetida["id"], repetida["estado"]), (nueva["id"], "existente"))
        texto_nuevo = cuaderno.obtener(nueva["id"])[1]
        actual = json.loads(texto_nuevo)
        self.assertEqual(actual["herramienta"], doc["herramienta"] | {"esquema": 2})
        self.assertEqual(actual["entrada"], doc["entrada"])
        self.assertEqual(actual["resumen"], doc["resumen"])
        self.assertEqual(doc["resultado"]["resultado"]["valor"]["formatos"]["2"], "≈ 0.02")
        esperado = json.loads(texto.replace('"≈ 0.02"', '"≈ 0.03"'))
        self.assertEqual(actual["resultado"], esperado["resultado"])
        self.reiniciar()

        anterior = url_reabrir(ruta, antiguo)
        with patch("frontend.web.calculadora.calculo.views.calcular", side_effect=AssertionError) as calcular:
            self.assertContains(self.client.get(reverse("calculadora:proyecto", args=[proyecto])), f'href="{anterior}"')
            for enlace, identificador, original in ((anterior, antiguo, texto), (nueva["url"], nueva["id"], texto_nuevo)):
                abierta = self.client.get(enlace)
                aviso = "revisión anterior del redondeo"
                self.assertEqual(aviso in abierta.content.decode(), identificador == antiguo)
                self.assertEqual(abierta.context_data["resultado"], json.loads(original)["resultado"]["resultado"])
                arbol = servicio.arbol("resolucion", identificador)
                fuente = servicio.preparar(arbol, modelo.Opciones(nivel="respuestas")).fuente
                self.assertIn(str(Fraction(ENCIMA)), fuente.replace("\u200b", ""))
                self.assertNotIn("≈", fuente)
                self.assertNotIn(aviso, fuente)
                self.assertEqual(almacen().obtener(identificador)[1], original)
        calcular.assert_not_called()
        self.assertEqual(almacen().referencias(proyecto=proyecto), referencias)

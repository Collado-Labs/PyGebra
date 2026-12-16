"""Verifica un banco independiente y el recorrido web de Análisis vectorial."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import Client, SimpleTestCase
from django.urls import reverse

from frontend.web.calculadora.exportacion import servicio
from frontend.web.calculadora.servicios_analisis_vectorial import presentar_analisis
from frontend.web.calculadora.views_analisis_vectorial import HERRAMIENTAS
from tests.test_exportacion import CON_MOTOR, componer
from tests.test_resoluciones import CuadernoTemporal

REFERENCIAS = Path(__file__).parent / "referencias"


class BancoAnalisisVectorialTests(SimpleTestCase):
    def test_bancos_independientes(self):
        for archivo in ("analisis_vectorial.json", "geometria_teoremas.json"):
            for caso in json.loads((REFERENCIAS / archivo).read_text(encoding="utf-8")):
                with self.subTest(caso=caso["nombre"]):
                    formulario, calcular, *_ = HERRAMIENTAS[caso["grupo"]]
                    form = formulario(caso["entrada"])
                    if caso.get("estado") == "invalida":
                        if form.is_valid():
                            with self.assertRaises(ValueError):
                                presentar_analisis(calcular, form.cleaned_data, caso["nombre"])
                        continue
                    self.assertTrue(form.is_valid(), form.errors)
                    resultado = presentar_analisis(calcular, form.cleaned_data, caso["nombre"])
                    if caso.get("estado"):
                        self.assertEqual(resultado.get("caso"), caso["estado"])
                        continue
                    respuestas = {f["rotulo"]: f["valor"] for f in resultado["respuestas"]}
                    for rotulo, esperado in caso["respuestas"].items():
                        self.assertEqual(respuestas[rotulo], esperado)
                    self.assertTrue(caso["razon"])

    def test_flecha_circula_y_el_origen_se_marca_nulo(self):
        forma, calcular, *_ = HERRAMIENTAS["campos"]
        form = forma({"p": "-y", "q": "x"})
        self.assertTrue(form.is_valid(), form.errors)
        resultado = presentar_analisis(calcular, form.cleaned_data, "Rotación")
        campo, nulo = resultado["grafica"]["series"]
        self.assertEqual(nulo["puntos"], [[0.0, 0.0]])
        segmentos = list(zip(campo["puntos"][::6], campo["puntos"][1::6]))
        a, b = next((a, b) for a, b in segmentos if a == [0.7, 0.0])
        self.assertEqual(a[0], b[0])
        self.assertGreater(b[1], a[1])

    def test_la_proyeccion_espacial_conserva_z_en_la_tabla(self):
        forma, calcular, *_ = HERRAMIENTAS["curvas"]
        form = forma({"p": "t", "q": "2t", "r": "t^2", "parametro": "1", "intervalo": "0; 2"})
        self.assertTrue(form.is_valid(), form.errors)
        resultado = presentar_analisis(calcular, form.cleaned_data, "Curva espacial")
        self.assertIn("z (≈)", resultado["tabla"]["encabezado"])
        self.assertIn(["1", "1", "2", "1"], resultado["tabla"]["filas"])
        self.assertIn([1.0, 2.0], resultado["grafica"]["series"][0]["puntos"])


class AnalisisVectorialWebTests(CuadernoTemporal, SimpleTestCase):
    @CON_MOTOR
    def test_navegacion_archivado_y_exportacion(self):
        cliente = Client()
        ruta = reverse("calculadora:campos-vectoriales")
        area = cliente.get(reverse("calculadora:area", kwargs={"area": "analisis-vectorial"}))
        self.assertContains(area, ruta)
        self.assertIn("polinomio", cliente.get(ruta).context_data["perfiles_teclado"])
        self.assertContains(cliente.get("/", {"q": "rotacional"}), ruta)
        pagina = cliente.post(ruta, {"p": "-y", "q": "x", "punto": "0; 0"})
        aviso = pagina.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        with patch("frontend.web.calculadora.views_analisis_vectorial.presentar_analisis", side_effect=AssertionError("recalculó")):
            reabierta = cliente.get(aviso["url"])
        self.assertEqual(reabierta.context_data["resultado"], pagina.context_data["resultado"])
        documento = servicio.arbol("resolucion", aviso["id"])
        for nivel in ("completo", "esencial", "respuestas"):
            with self.subTest(nivel=nivel), TemporaryDirectory() as tmp:
                preparado, pdf = componer(documento, Path(tmp), nivel=nivel)
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
                self.assertEqual(bool(preparado.recursos), nivel == "completo")
                self.assertEqual("Suma las parciales" in preparado.fuente, nivel != "respuestas")
                self.assertIn("Rotacional (componente z)", preparado.fuente)


class NotacionDeLaHojaTests(SimpleTestCase):
    def test_raices_e_integrales_se_escriben_sin_tocar_el_texto_del_motor(self):
        from frontend.web.calculadora.templatetags.componentes import notacion
        self.assertEqual(
            notacion("∫[−1, 2] √(4·t^2 + 1) dt < 9"),
            '<span class="integral">∫<span class="limites"><span class="sr-only">de </span><sub>−1</sub>'
            '<span class="sr-only"> a </span><sup>2</sup></span></span> √<span class="radicando">4t² + 1</span> dt &lt; 9')
        self.assertEqual(notacion("[C + ∫[0, x] μ(t) q(t) dt]").count('class="limites"'), 1)
        # El coeficiente se une a una serie de variables, pero no a una función.
        self.assertEqual(notacion("2 xy + y′ = 0 · 2 tan(x)"), "2xy + y′ = 0 · 2 tan(x)")

    def test_sin_text_box_el_radicando_conserva_su_agrupacion(self):
        # Sin text-box la barra no queda sobre las cifras: los paréntesis del motor la sustituyen.
        css = (Path(__file__).resolve().parents[1] / "frontend/web/calculadora/static/calculadora/styles/modules.css").read_text(encoding="utf-8")
        respaldo = css.split("@supports not (text-box: trim-both cap alphabetic) {", 1)[1].split("\n}", 1)[0]
        self.assertIn(".radicando { border-top: 0; padding: 0; }", respaldo)
        self.assertIn('.radicando::before { content: "("; }', respaldo)
        self.assertIn('.radicando::after { content: ")"; }', respaldo)

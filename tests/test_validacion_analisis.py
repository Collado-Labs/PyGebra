"""UI-01: la hoja de ED y AV muestra cada error junto a su campo."""

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils.html import escape

from frontend.web.calculadora.catalogo import ECUACIONES_ORDINARIAS, HERRAMIENTAS_VECTORIALES
from frontend.web.calculadora.resoluciones.almacen import Almacen
from tests.test_resoluciones import CuadernoTemporal
from tests.test_teclado import Pagina

PUNTO_Y_COMA = "Separa los valores con punto y coma."
OBLIGATORIO = "Este campo es obligatorio."
CAJA = {"p": "x", "q": "y", "limite_x": "0; 1", "limite_y": "0; 2"}

# (ruta, envío inválido, {campo: mensaje}). Un mensaje None admite el que dé el conversor numérico.
INVALIDOS = (
    ("ecuaciones-ordinarias", {"metodo": "auto", "expresion": "y′=y(0)", "inicial": "0;2"}, {"expresion": None}),
    ("ecuaciones-ordinarias", {"metodo": "verificar", "expresion": "y′=1", "candidata": "x+y(0)"},
     {"candidata": "Escribe la candidata como un polinomio de x, sin evaluar y ni sus derivadas."}),
    ("ecuaciones-ordinarias", {"metodo": "auto", "expresion": "y′ = 1", "inicial": "0"},
     {"inicial": "Separa dos o tres valores con punto y coma."}),
    ("ecuaciones-ordinarias", {"metodo": "auto", "expresion": "y′ = 1", "inicial": "0; hola"}, {"inicial": None}),
    ("ecuaciones-ordinarias", {"metodo": "verificar", "expresion": ""},
     {"expresion": OBLIGATORIO, "candidata": "Introduce la función candidata que quieres comprobar."}),
    ("geometria-vectorial", {"u": "1", "v": "1;0"}, {"u": PUNTO_Y_COMA}),
    ("geometria-vectorial", {"u": "1; a", "v": ""}, {"u": None, "v": OBLIGATORIO}),
    ("curvas-vectoriales", {"p": "", "q": "t", "intervalo": "1", "parametro": "medio"},
     {"p": OBLIGATORIO, "intervalo": PUNTO_Y_COMA, "parametro": None}),
    ("gradiente-direccional", {"expresion": "", "punto": "1", "direccion": "a; 1"},
     {"expresion": OBLIGATORIO, "punto": PUNTO_Y_COMA, "direccion": None}),
    ("integrales-cartesianas", {"expresion": "x", "limite_x": "0", "limite_y": ""},
     {"limite_x": PUNTO_Y_COMA, "limite_y": OBLIGATORIO}),
    ("campos-vectoriales", {"p": "", "q": "x", "punto": "1"}, {"p": OBLIGATORIO, "punto": PUNTO_Y_COMA}),
    ("integral-linea", {"p": "-y", "q": "x", "u": "", "v": "t", "intervalo": "0; b"},
     {"u": OBLIGATORIO, "intervalo": None}),
    ("teoremas-vectoriales", {**CAJA, "p": "", "limite_x": "0"}, {"p": OBLIGATORIO, "limite_x": PUNTO_Y_COMA}),
)


class ErroresDeHojaDeAnalisisTests(CuadernoTemporal, SimpleTestCase):
    def enviar(self, ruta, datos):
        respuesta = self.client.post(reverse(f"calculadora:{ruta}"), datos)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta, respuesta.content.decode(), Pagina(respuesta.content.decode())

    def test_las_ocho_rutas_de_la_hoja_compartida_tienen_casos(self):
        catalogo = {h.id for h in (ECUACIONES_ORDINARIAS, *HERRAMIENTAS_VECTORIALES)}
        self.assertEqual(len(catalogo), 8)
        self.assertEqual({ruta for ruta, *_ in INVALIDOS}, catalogo)

    def test_cada_error_se_lee_una_vez_y_queda_asociado_a_su_campo(self):
        for ruta, datos, esperados in INVALIDOS:
            with self.subTest(ruta=ruta, datos=datos):
                respuesta, html, pagina = self.enviar(ruta, datos)
                form = respuesta.context_data["form"]
                self.assertEqual(set(form.errors), set(esperados))
                ids = [e["id"] for e in pagina.elementos if "id" in e]
                self.assertEqual(sorted(ids), sorted(set(ids)), "IDs duplicados")
                for elemento in pagina.elementos:
                    for referencia in elemento.get("aria-describedby", "").split():
                        self.assertIn(referencia, ids)
                for nombre, mensaje in esperados.items():
                    mensaje = escape(mensaje or form.errors[nombre][0])
                    self.assertInHTML(
                        f'<ul class="errorlist field-error" id="id_{nombre}_error" data-error-field="id_{nombre}" '
                        f'role="alert"><li>{mensaje}</li></ul>', html, count=1)
                    campo = next(e for e in pagina.elementos if e.get("id") == f"id_{nombre}")
                    self.assertEqual(campo["aria-invalid"], "true")
                    referencias = campo["aria-describedby"].split()
                    self.assertIn(f"id_{nombre}_error", referencias)
                    if form[nombre].help_text:
                        self.assertIn(f"id_{nombre}_helptext", referencias)
                self.assertEqual(html.count("data-error-field="), len(esperados), "Mensajes repetidos")
                self.assertIn("data-respuesta-errores", html)
                self.assertNotIn('id="resultado"', html)
                self.assertIsNone(respuesta.context_data.get("resolucion_cuaderno"))
        self.assertEqual(Almacen(self.archivo).listar(), [], "Una entrada inválida no guarda nada")

    def test_error_general_se_presenta_una_vez_y_sin_errores_de_campo(self):
        respuesta, html, _ = self.enviar("geometria-vectorial", {"u": "1; 2", "v": "1; 2; 3"})
        self.assertEqual(set(respuesta.context_data["form"].errors), {"__all__"})
        self.assertEqual(html.count("data-error-general"), 1)
        self.assertNotIn("data-error-field", html)
        self.assertNotIn('id="resultado"', html)

    def test_entradas_validas_resuelven_guardan_y_reabren(self):
        for ruta, datos in (
            ("ecuaciones-ordinarias", {"metodo": "auto", "expresion": "y′ = 1", "inicial": "0; 1"}),
            ("geometria-vectorial", {"u": "1; 0", "v": "1; 1"}),
        ):
            with self.subTest(ruta=ruta):
                respuesta, html, _ = self.enviar(ruta, datos)
                self.assertIn('id="resultado"', html)
                self.assertNotIn("data-error-field", html)
                aviso = respuesta.context_data["resolucion_cuaderno"]
                self.assertEqual(aviso["estado"], "guardada")
                reabierta = self.client.get(aviso["url"])
                self.assertEqual(reabierta.context_data["resultado"], respuesta.context_data["resultado"])

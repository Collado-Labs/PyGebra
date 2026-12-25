"""Ecuaciones partidas en varias líneas, de la web al cuaderno: Gauss, Gauss-Jordan, Jacobi y Gauss-Seidel."""

from itertools import product

from django.test import SimpleTestCase
from django.test.utils import setup_test_environment, teardown_test_environment

from tests.test_resoluciones import Almacen, CuadernoTemporal


class PruebasEcuacionPartidaWeb(CuadernoTemporal, SimpleTestCase):
    """Una línea que puede ser de dos ecuaciones: aviso en el campo, texto intacto y ninguna ficha."""

    REDUCCION, ITERATIVOS = "/matrices/reduccion/", "/metodos-numericos/metodos-iterativos/"
    RECORRIDOS = ((REDUCCION, "gauss"), (REDUCCION, "gauss_jordan"), (REDUCCION, "comparar"),
                  (ITERATIVOS, "jacobi"), (ITERATIVOS, "gauss_seidel"), (ITERATIVOS, "comparar_iterativos"))

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        setup_test_environment()
        cls.addClassCleanup(teardown_test_environment)

    def enviar(self, ruta, metodo, sistema):
        return self.client.post(ruta, {"tipo_entrada": "sistema", "metodo": metodo, "sistema": sistema})

    def test_ningun_metodo_resuelve_ni_guarda_la_lectura_ambigua(self):
        for ruta, metodo in self.RECORRIDOS:
            for sistema in ("4x+y=6\r\nx\r\n+3y=7", "4x+y=6\n-x\n+3y=5", "4x+y=6\u2028x\r\n+3y=7", "4=5\r\n+x\r\n-y\r\n+2=y"):
                with self.subTest(metodo=metodo, sistema=sistema):
                    respuesta = self.enviar(ruta, metodo, sistema)
                    self.assertEqual(respuesta.status_code, 200)
                    self.assertNotContains(respuesta, 'id="resultado"')
                    self.assertNotContains(respuesta, 'class="resolucion-aviso"')
                    self.assertEqual(respuesta.context["form"]["sistema"].value(), sistema)
                    self.assertIn("empieza otra ecuación", respuesta.context["form"].errors["sistema"][0])
        self.assertEqual(Almacen(self.archivo).listar(), [])

    def test_sin_presupuesto_para_comparar_pide_separadores_y_no_guarda(self):
        p, q = "9" * 99, "9" * 98 + "7"
        largo = "\r\n+1" * 700
        sistema = f"x=5{largo}\r\n+1/{q}\r\n+1/{p}+y=2{largo}\r\n-1/{p}\r\n+1/{q}+z=3"
        for ruta, metodo in self.RECORRIDOS:
            with self.subTest(metodo=metodo):
                respuesta = self.enviar(ruta, metodo, sistema)
                self.assertEqual(respuesta.status_code, 200)
                self.assertNotContains(respuesta, 'id="resultado"')
                self.assertEqual(respuesta.context["form"]["sistema"].value(), sistema)
                error, = respuesta.context["form"].errors["sistema"]
                self.assertIn("Separa las ecuaciones con ;", error)
                self.assertNotIn("no queda claro", error)
        self.assertEqual(Almacen(self.archivo).listar(), [])

    def test_una_suma_intermedia_que_no_cabe_decide_igual_en_los_cuatro_metodos(self):
        # Solo cambia cuántas fracciones se suman y se cancelan: 36, dos lecturas; 37, una; 38, ninguna.
        def sistema(cuantas, salto):
            d = [10**99 + 2 * i + 1 for i in range(cuantas)]
            suma = "".join(f"+1/{n}" for n in d) + "".join(f"-1/{n}" for n in d[:0:-1])
            return f"x=1-1/{d[0]}{salto}{suma}{salto}+y=2"

        for ruta, metodo in self.RECORRIDOS[:2] + self.RECORRIDOS[3:5]:
            for salto in ("\n", "\r\n"):
                for cuantas, aviso in ((36, "no queda claro"), (38, "números demasiado grandes")):
                    with self.subTest(metodo=metodo, salto=salto, cuantas=cuantas):
                        texto = sistema(cuantas, salto)
                        respuesta = self.enviar(ruta, metodo, texto)
                        self.assertNotContains(respuesta, 'id="resultado"')
                        self.assertEqual(respuesta.context["form"]["sistema"].value(), texto)
                        error, = respuesta.context["form"].errors["sistema"]
                        self.assertIn(aviso, error)
                        self.assertEqual("no queda claro" in error, cuantas == 36)
                        self.assertEqual(Almacen(self.archivo).listar(), [])
        for ruta, metodo in self.RECORRIDOS[:2] + self.RECORRIDOS[3:5]:
            for salto in ("\n", "\r\n"):
                with self.subTest(metodo=metodo, salto=salto):
                    respuesta = self.enviar(ruta, metodo, sistema(37, salto))
                    self.assertEqual(respuesta.context["form"].errors, {})
                    if ruta == self.REDUCCION:
                        self.assertEqual(respuesta.context["resultado"]["solucion_general"], ["x1 = 1", "x2 = 2"])
                    else:
                        m, = respuesta.context["iterativos"]["metodos"]
                        self.assertEqual((m["estado"], tuple(m["final"]["x"])), ("convergio", (1, 2)))

    def test_una_continuacion_con_una_sola_lectura_se_resuelve(self):
        for ruta, metodo in self.RECORRIDOS:
            for salto, sistema in product(
                ("\n", "\r\n"), ("6=5|+x|-y=-2", "4=5|+x|-y|+2.=y", "4=5|+x|-y|+1_000=500y"),
            ):
                with self.subTest(metodo=metodo, salto=salto, sistema=sistema):
                    respuesta = self.enviar(ruta, metodo, sistema.replace("|", salto))
                    self.assertEqual(respuesta.context["form"].errors, {})
                    if ruta == self.REDUCCION:
                        self.assertContains(respuesta, "x₁ = 1")
                        self.assertContains(respuesta, "x₂ = 2")
                    else:
                        for m in respuesta.context["iterativos"]["metodos"]:
                            self.assertEqual((m["estado"], tuple(m["final"]["x"])), ("convergio", (1, 2)))

    def test_el_punto_y_coma_da_la_solucion_de_una_ecuacion_por_linea(self):
        for ruta, metodo in self.RECORRIDOS[:3]:
            with self.subTest(metodo=metodo):
                respuesta = self.enviar(ruta, metodo, "4x+y=6;\r\nx\r\n+3y=7")
                self.assertContains(respuesta, "x₁ = 1")
                self.assertContains(respuesta, "x₂ = 2")
        for ruta, metodo in self.RECORRIDOS[3:]:
            with self.subTest(metodo=metodo):
                partida, seguida = (self.enviar(ruta, metodo, texto).context["iterativos"]["metodos"]
                                    for texto in ("4x+y=6;\r\nx\r\n+3y=7", "4x+y=6\r\nx+3y=7"))
                self.assertEqual([m["final"]["x"] for m in partida], [m["final"]["x"] for m in seguida])

    def test_la_ayuda_explica_como_partir_una_ecuacion(self):
        for ruta in (self.REDUCCION, self.ITERATIVOS):
            with self.subTest(ruta=ruta):
                self.assertContains(self.client.get(ruta), "Si partes una ecuación en varias líneas, separa las ecuaciones con <code>;</code>.")

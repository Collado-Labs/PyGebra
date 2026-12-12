"""NUM-01: oráculos factorizados frente a los puntos que se dibujan, vía POST."""

from fractions import Fraction as F
import math

from tests.test_resoluciones import CuadernoTemporal
from django.test import SimpleTestCase
from django.urls import reverse


def puntos(resultado, nombre):
    return next(s["puntos"] for s in resultado["grafica"]["series"] if s["nombre"] == nombre)


class PrecisionMuestrasTests(CuadernoTemporal, SimpleTestCase):
    def calcular(self, ruta, **post):
        pagina = self.client.post(reverse("calculadora:" + ruta), post)
        datos = pagina.context_data
        self.assertTrue(datos["resultado"], datos["form"].errors)
        self.assertEqual(datos["resultado"]["estado"], "exacto")
        return datos["resultado"]

    def edo(self, expresion, inicial):
        return self.calcular("ecuaciones-ordinarias", metodo="auto", expresion=expresion, inicial=inicial)

    def test_integracion_directa_y_pendientes(self):
        r = self.edo("y′=8*(x-1000)^7", "1000;0")
        self.assertEqual(r["tabla"]["filas"], [[str(i+1000), str(i**8)] for i in range(-4, 5)])
        self.assertEqual(puntos(r, "Solución particular"), [
            [float(1000 + F(i, 20)), float(F(i, 20)**8)] for i in range(-80, 81)])
        self.assertEqual(puntos(r, "Condición ingresada"), [[1000, 0]])
        campo = puntos(r, "Pendientes locales")
        self.assertEqual(len(campo), 225 * 3)
        for k, (a, b) in enumerate(zip(campo[::3], campo[1::3])):
            i, j = divmod(k, 15)
            t = F(i-7, 2)
            x, y, m = 1000 + t, F(j-7, 2), 8*t**7
            dx = .17 / math.sqrt(1 + m*m)
            # Al sumar el semisegmento se redondea en la escala del centro.
            for punto, signo in ((a, -1), (b, 1)):
                self.assertAlmostEqual(punto[0], float(x) + signo*dx, delta=math.ulp(float(x)))
                self.assertAlmostEqual(punto[1], float(y) + signo*dx*float(m), delta=2*math.ulp(float(y) or 1.))
            self.assertGreater(b[0], a[0])
            self.assertEqual((b[1] > a[1]) - (b[1] < a[1]), (m > 0) - (m < 0))

    def test_curva_y_trabajo_con_recorrido_inverso(self):
        r = self.calcular("curvas-vectoriales", p="t-1000", q="(t-1000)^8", intervalo="998;1002", parametro="1001")
        valores = {f["rotulo"]: f["valor"] for f in r["respuestas"]}
        self.assertEqual((valores["Posición"], valores["Velocidad"]), ("(1, 1)", "(1, 8)"))
        self.assertEqual(puntos(r, "Posición evaluada"), [[1, 1]])
        a, b = puntos(r, "Sentido de la velocidad")[:2]
        self.assertEqual(a, [1, 1])
        self.assertGreater(b[0], 1)
        self.assertAlmostEqual((b[1]-1)/(b[0]-1), 8)
        inversa = self.calcular("integral-linea", p="1", q="0", u="t-1000", v="(t-1000)^8", intervalo="1002;998")
        esperados = [[float(F(i, 30)), float(F(i, 30)**8)] for i in range(-60, 61)]
        filas = [[str(i+1000), str(i), str(i**8)] for i in range(-2, 3)]
        for resultado, paso in ((r, 1), (inversa, -1)):
            self.assertEqual(resultado["tabla"]["filas"], filas[::paso])
            self.assertEqual(puntos(resultado, "Trayectoria"), esperados[::paso])
            self.assertEqual(puntos(resultado, "Extremos del recorrido"), esperados[::120*paso])

    def test_campo_completo_y_proyeccion(self):
        for centro, extra in ((1000, {}), (F(-3001, 3), {"r": "z+1"})):
            with self.subTest(centro=centro):
                r = self.calcular("campos-vectoriales", p=f"(x-({centro}))^8", q="0",
                                  punto=f"{centro};0" + (";1/3" if extra else ""), **extra)
                campo, nulos = r["grafica"]["series"]
                self.assertEqual(nulos["nombre"], "Proyección nula" if extra else "Campo nulo")
                self.assertEqual(nulos["puntos"], [[float(centro), float(F(7*j, 10))] for j in range(-5, 6)])
                flechas = campo["puntos"]
                self.assertEqual(len(flechas), 110 * 6)
                indices = [(i, j) for i in range(-5, 6) if i for j in range(-5, 6)]
                for (i, j), a, b in zip(indices, flechas[::6], flechas[1::6]):
                    x, y = float(centro + F(7*i, 10)), float(F(7*j, 10))
                    self.assertEqual(a, [x, y])
                    self.assertEqual(b[1], y)
                    self.assertGreater(b[0], x)
                    self.assertAlmostEqual(b[0]-x, float(F(49, 100)*F(i, 5)**8), delta=math.ulp(x))
                filas = r["tabla"]["filas"]
                self.assertEqual(len(filas), 5)
                for i, fila in zip(range(-4, 5, 2), filas):
                    t = F(7*i, 10)
                    self.assertEqual(float(F(fila[0])), float(centro+t))
                    if extra:
                        self.assertEqual(float(F(fila[2])), float(F(1, 3)))
                        self.assertEqual(fila[-1], "1.33333")
                    self.assertEqual(fila[-3:-1] if extra else fila[-2:], [f"{float(t**8):.6g}", "0"])

    def test_intervalo_estrecho_y_ancla_en_extremo_racional(self):
        r = self.calcular("curvas-vectoriales", p="t", q="(t-99999999.1)^2", r="t-99999999.1",
                          intervalo="99999999.1;99999999.2", parametro="99999999.1")
        a = F("99999999.1")
        self.assertEqual(puntos(r, "Posición evaluada"), [[float(a), 0]])
        self.assertEqual(puntos(r, "Trayectoria"), [
            [float(a+F(i, 1200)), float(F(i, 1200)**2)] for i in range(121)])
        for i, fila in enumerate(r["tabla"]["filas"]):
            self.assertEqual(F(fila[0]), a+F(i, 40))
            self.assertEqual(F(fila[1]), a+F(i, 40))
            self.assertEqual(F(fila[3]), F(i, 40))

        # Los cinco parámetros redondean al mismo float. La abscisa t−1 sí los distingue.
        r = self.calcular("curvas-vectoriales", p="t-1", q="0",
                          intervalo="1;1.00000000000000000001", parametro="1")
        self.assertEqual([F(fila[0]) for fila in r["tabla"]["filas"]],
                         [1 + F(i, 4*10**20) for i in range(5)])
        self.assertEqual(puntos(r, "Trayectoria"), [[float(F(i, 120*10**20)), 0] for i in range(121)])
        r = self.edo("y′=1", "1000000;1000000")
        self.assertEqual(r["tabla"]["filas"], [[str(x), str(x)] for x in range(999996, 1000005)])

    def test_campo_con_cancelacion_en_las_tres_coordenadas(self):
        r = self.calcular("campos-vectoriales", p="(x+y+z)^8", q="(y+1000.1)^7", r="z",
                          punto="1000;-1000.1;1/10")
        campo, nulos = r["grafica"]["series"]
        self.assertEqual(nulos["puntos"], [[1000, -1000.1]])
        flechas = campo["puntos"]
        self.assertEqual(len(flechas), 120*6)
        escala = .49/math.hypot(7**8, 3.5**7)
        indices = [(i, j) for i in range(-5, 6) for j in range(-5, 6) if i or j]
        for (i, j), a, b in zip(indices, flechas[::6], flechas[1::6]):
            x, y = F(7*i, 10), F(7*j, 10)
            self.assertEqual(a, [float(1000+x), float(F("-1000.1")+y)])
            for origen, punta, valor in zip(a, b, ((x+y)**8, y**7)):
                self.assertEqual((punta > origen)-(punta < origen), (valor > 0)-(valor < 0))
                self.assertAlmostEqual(punta-origen, escala*float(valor), delta=math.ulp(origen))

    def test_pendiente_indefinida_y_polo_entre_muestras(self):
        r = self.edo("(x-1000)^8*y′+8*(x-1000)^7*y=1", "999;0")
        segmentos = puntos(r, "Pendientes locales")
        self.assertEqual(len(segmentos), 14*15*3)
        self.assertTrue(all((a[0]+b[0])/2 != 1000 for a, b in zip(segmentos[::3], segmentos[1::3])))
        r = self.edo("y′=y^2", "-1000.1;3")
        for i, punto in enumerate(puntos(r, "Solución particular"), -80):
            t = F(i, 20)
            self.assertEqual(punto, [float(F("-1000.1")+t), float(1/(F(1, 3)-t))] if t < F(1, 3) else None)

    def test_lineal_exponente_y_particular_trasladados(self):
        for expresion, funcion in [
            ("y′=8*(x+1000.1)^7*y", lambda t: math.exp(float(t**8))),
            ("y′+y=8*(x+1000.1)^7+(x+1000.1)^8", lambda t: float(t**8)+math.exp(-float(t))),
            ("y″+y=0", lambda t: math.cos(float(t))+math.sin(float(t))),
        ]:
            r = self.edo(expresion, "-1000.1;1" + (";1" if "″" in expresion else ""))
            for i, punto in enumerate(puntos(r, "Solución particular"), -80):
                t = F(i, 20)
                if "*y" in expresion and t**8 > 14:
                    self.assertIsNone(punto)
                    continue
                y = funcion(t)
                self.assertEqual(punto[0], float(F("-1000.1")+t))
                # math redondea el argumento y luego la función. Cerca de un cero exigimos también el signo.
                self.assertTrue(math.isclose(punto[1], y, rel_tol=5e-14), (expresion, t, punto, y))

    def test_cancelacion_residual_y_subdesbordamiento(self):
        # y = (1-exp(-ax))/a con a=10^-20. En [-4,4] difiere de x en menos de media ulp.
        r = self.edo("y′+y/10^10/10^10=1", "1000000;0")
        self.assertEqual(puntos(r, "Solución particular"), [
            [float(1000000 + F(i, 20)), float(F(i, 20))] for i in range(-80, 81)])
        r = self.edo("y′=-1000*y", "0;1")
        self.assertIsNone(puntos(r, "Solución particular")[100])
        self.assertIn("muestras", " ".join(r["restricciones"]))
        self.assertNotIn(["1", "0"], r["tabla"]["filas"])
        # Con a=10^-60 la envolvente ya no discrimina la resta, salvo el ancla exacta.
        r = self.edo("y′+y/(10^12)^5=1", "0;0")
        self.assertEqual(puntos(r, "Solución particular"), [None]*80 + [[0, 0]] + [None]*80)
        self.assertIn("muestras", " ".join(r["restricciones"]))
        minimo = "0." + "0"*39 + "1"
        r = self.calcular("curvas-vectoriales", p="t", q="t^12", intervalo=f"{minimo};1", parametro=minimo)
        self.assertIsNone(puntos(r, "Trayectoria")[0])
        self.assertNotIn("Posición evaluada", [s["nombre"] for s in r["grafica"]["series"]])
        self.assertIn("muestras", " ".join(r["restricciones"]))
        r = self.calcular("curvas-vectoriales", p="t", q="t^12", intervalo=f"-{minimo};{minimo}", parametro="0")
        self.assertEqual(puntos(r, "Trayectoria"), [None]*60 + [[0, 0]] + [None]*60)

    def test_segundo_orden_y_separable_con_raiz(self):
        for expresion, inicial, funcion in (
            ("y″-2y′+y=0", "1;0", lambda t: (1-t)*math.exp(t)),
            ("y″-y=0", "0;1", math.sinh),
            ("y″-2y=0", "0;1", lambda t: math.sinh(math.sqrt(2)*t)/math.sqrt(2)),
            ("y″+2y=0", "0;1", lambda t: math.sin(math.sqrt(2)*t)/math.sqrt(2)),
            ("y′=y^3", "-1", lambda t: -1/math.sqrt(1-2*t) if t < .5 else None),
        ):
            with self.subTest(expresion=expresion):
                r = self.edo(expresion, "1/3;" + inicial)
                for i, punto in enumerate(puntos(r, "Solución particular"), -80):
                    y = funcion(i/20)
                    if y is None:
                        self.assertIsNone(punto)
                    else:
                        self.assertEqual(punto[0], float(F(1, 3)+F(i, 20)))
                        self.assertTrue(math.isclose(punto[1], y, rel_tol=5e-14), (i, punto, y))

    def test_flechas_diminutas_y_limites(self):
        minimo = "0." + "0"*25 + "1"
        r = self.calcular("campos-vectoriales", p="z^12", q="0", r="1", punto="0;0;"+minimo)
        campo, = r["grafica"]["series"]
        self.assertEqual(len(campo["puntos"]), 121*6)
        for a, b in zip(campo["puntos"][::6], campo["puntos"][1::6]):
            self.assertAlmostEqual(b[0]-a[0], .49)
            self.assertEqual(b[1], a[1])
        # Un valor menor que el mínimo positivo de máquina no es una proyección nula.
        r = self.calcular("campos-vectoriales", p="z^12", q="0", r="1", punto="0;0;0."+"0"*39+"1")
        self.assertIsNone(r["grafica"])
        self.assertIsNone(r["tabla"])
        self.assertIn("muestras", " ".join(r["restricciones"]))
        for resultado in (self.edo("y′=1", "1000001;1"),
                          self.calcular("campos-vectoriales", p="1", q="0", punto="0;1000001"),
                          self.calcular("curvas-vectoriales", p="t", q="t", intervalo="0;100000001", parametro="1")):
            self.assertIsNone(resultado["grafica"])
            self.assertIn("muestras", " ".join(resultado["restricciones"]))

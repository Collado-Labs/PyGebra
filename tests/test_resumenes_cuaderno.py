"""La ficha explica el resultado archivado sin sustituirlo ni cambiar su identidad."""

from tests.test_resoluciones import CASOS, CuadernoTemporal

from django.test import SimpleTestCase

from frontend.web.calculadora.resoluciones import contrato, registro
from frontend.web.calculadora.resoluciones.almacen import almacen


ED = "ecuaciones-ordinarias"
AV = "gradiente-direccional"
DERIVADA = "derivadas-funciones"
PRIMITIVA = "integrales-indefinidas"
INICIAL = {"expresion": "y′=8*(x-1000)^7", "inicial": "1000;0", "metodo": "auto"}
GRADIENTE = {"expresion": "(x+y+1)^8", "punto": "0;0"}


class ResumenesCuaderno(CuadernoTemporal, SimpleTestCase):
    def guardar(self, ruta, entrada):
        aviso = self.client.post(CASOS[ruta][0], entrada).context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        ficha, texto = almacen().obtener(aviso["id"])
        doc = contrato.leer(texto)
        self.assertEqual(aviso["resumen"], doc["resumen"])
        self.assertEqual(ficha["resumen"], doc["resumen"])
        return aviso, doc

    def test_constante_integra_y_vector_en_el_punto(self):
        aviso, doc = self.guardar(ED, INICIAL)
        self.assertTrue(doc["resultado"]["resultado"]["respuesta"].endswith(" + " + str(10**24)))
        self.assertIn("Ver resultado completo", aviso["resumen"])
        self.assertNotIn("10000000000", aviso["resumen"])
        aviso, doc = self.guardar(AV, GRADIENTE)
        self.assertGreater(len(doc["resultado"]["resultado"]["respuesta"]), 160)
        self.assertEqual(aviso["resumen"], "Gradiente en el punto = (8, 8)")
        self.assertContains(self.client.get("/resoluciones/"), aviso["resumen"])

    def test_pregunta_puntual_y_familia_de_primitivas(self):
        for funcion, punto, esperado in (
            ("abs(x)", "0", "Sin derivada bilateral finita en x = 0"),
            ("(x²-1)/(x-1)", "1", "Función no definida en x = 1"),
            ("x²", "2", "f′(2) = 4"),
            ("x^x", "-1", "Método fuera de alcance en x = −1"),
            ("x²", "", "f′(x) = 2·x"),
        ):
            with self.subTest(funcion=funcion, punto=punto):
                aviso, _ = self.guardar(DERIVADA, {"funcion": funcion, "punto": punto})
                self.assertEqual(aviso["resumen"], esperado)
        aviso, _ = self.guardar(PRIMITIVA, {"funcion": "2x"})
        self.assertEqual(aviso["resumen"], "F(x) = x^2 + C")
        self.assertContains(self.client.get("/resoluciones/"), "F(x) = x² + C")
        for consulta in ("x^2 + C", "x² + C"):
            self.assertContains(self.client.get("/resoluciones/", {"q": consulta}), aviso["url"])
        proyecto = almacen().crear_proyecto("Integrales")
        ejercicio = almacen().crear_ejercicio("Familia", proyecto=proyecto)
        almacen().anadir([aviso["id"]], ejercicio)
        self.assertContains(self.client.get(f"/resoluciones/proyectos/{proyecto}/"), "F(x) = x² + C", count=2)
        aviso, _ = self.guardar("integrales-definidas", {"funcion": "2x", "inferior": "0", "superior": "1"})
        self.assertEqual(aviso["resumen"], "Integral firmada = 1")

    def test_campo_con_y_sin_evaluacion(self):
        for punto, esperado in (("1;2", "Campo en el punto = (1, 2)"), ("", "Divergencia = 3 x²")):
            with self.subTest(punto=punto):
                aviso, _ = self.guardar("campos-vectoriales", {"p": "x^3", "q": "2", "punto": punto})
                self.assertTrue(aviso["resumen"].startswith(esperado), aviso["resumen"])
        aviso, _ = self.guardar(AV, GRADIENTE | {"direccion": "1;0"})
        self.assertEqual(aviso["resumen"], "Gradiente en el punto = (8, 8) • Derivada direccional = 8")

    def test_limite_de_la_ficha_no_es_evidencia_de_corte(self):
        adaptador = registro.ADAPTADORES["determinantes"]
        for longitud in (159, 160, 161, 400):
            with self.subTest(longitud=longitud):
                entero = "1" + "0" * (longitud - 10)
                completo = "det(A) = " + entero
                self.assertEqual(len(completo), longitud)
                contexto = {"resultado": {"determinante": entero}}
                nuevo = adaptador.resumir(contexto)
                doc = contrato.documento(herramienta="determinantes", nombre_herramienta="Determinantes",
                                         ruta="determinantes", esquema=1, entrada={}, creado="",
                                         resultado=contexto, resumen=completo[:160])
                lectura = registro.resumen_lectura(doc)
                if longitud <= 160:
                    self.assertEqual((nuevo, lectura), (completo, completo))
                else:
                    self.assertIn("Ver resultado completo", nuevo)
                    self.assertIn("Extracto histórico", lectura)
                    self.assertNotIn(entero[:100], lectura)
                    doc["resumen"] = "9" * 160
                    self.assertEqual(registro.resumen_lectura(doc), doc["resumen"])

    def test_ficha_historica_mismo_post_busqueda_y_referencias(self):
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Práctica")
        ejercicio = cuaderno.crear_ejercicio("Repaso", proyecto=proyecto)
        libre = cuaderno.crear_ejercicio("Notas")
        for ruta, entrada, anterior, esperado, consulta in (
            (ED, INICIAL, None, "Extracto histórico", "28000000"),
            (AV, GRADIENTE, None, "Gradiente en el punto = (8, 8)", "1680"),
            (DERIVADA, {"funcion": "abs(x)", "punto": "0"}, "f′(x) = signo(x)",
             "Sin derivada bilateral finita en x = 0", "signo"),
            (PRIMITIVA, {"funcion": "2x"}, "F(x) = x^2", "F(x) = x² + C", "2x"),
        ):
            with self.subTest(ruta=ruta):
                aviso, doc = self.guardar(ruta, entrada)
                ident = aviso["id"]
                self.assertContains(self.client.get("/resoluciones/", {"q": consulta}), aviso["url"])
                # Simula el escritor de e2c2031 con la misma huella en la base de prueba.
                doc["resumen"] = anterior or doc["resultado"]["resultado"]["respuesta"][:160]
                original = contrato.serializar(doc)
                with cuaderno.conexion() as db:
                    db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (original, ident))
                for destino in (ejercicio, libre):
                    cuaderno.anadir([ident], destino)
                self.reiniciar()
                referencias = cuaderno.referencias(resoluciones=[ident])
                self.assertEqual({r["ejercicio"] for r in referencias}, {ejercicio, libre})
                lectura = registro.resumen_lectura(doc)
                if anterior is None:
                    self.assertIn("Extracto histórico", lectura)
                self.assertEqual({r["resumen"] for r in referencias}, {lectura})
                for url in ("/resoluciones/", f"/resoluciones/proyectos/{proyecto}/"):
                    self.assertContains(self.client.get(url), esperado)
                for q in (consulta, esperado.split()[0]):
                    self.assertContains(self.client.get("/resoluciones/", {"q": q}), aviso["url"])
                repetida = self.client.post(CASOS[ruta][0], entrada).context_data["resolucion_cuaderno"]
                self.assertEqual((repetida["estado"], repetida["id"], repetida["resumen"]),
                                 ("existente", ident, lectura))
                abierta = self.client.get(aviso["url"]).context_data
                self.assertEqual(abierta["resultado"], contrato.decodificar(doc["resultado"])["resultado"])
                self.assertEqual(abierta["resolucion_cuaderno"]["resumen"], lectura)
                self.assertEqual(cuaderno.obtener(ident)[1], original)
                # Repetir el POST sí actualiza la fecha de último uso de la resolución.
                actuales = cuaderno.referencias(resoluciones=[ident])
                for fila in actuales + referencias:
                    fila.pop("usado")
                self.assertEqual(actuales, referencias)
        self.assertEqual(len(cuaderno.listar()), 4)

"""Lectura histórica de ED y AV y convivencia de revisiones a través de Django."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tests.test_resoluciones import CASOS, CuadernoTemporal

from django.test import Client, SimpleTestCase
from django.urls import reverse

from frontend.web.calculadora.exportacion import escritura, matematica, modelo, servicio as exportacion
from frontend.web.calculadora.exportacion.presentadores.analisis import LECTURA_EDO_ANTERIOR
from frontend.web.calculadora.resoluciones import contrato, registro
from frontend.web.calculadora.resoluciones.almacen import almacen
from frontend.web.calculadora.resoluciones.servicio import url_reabrir
from frontend.web.calculadora.templatetags.componentes import notacion


FIXTURES = Path(__file__).with_name("fixtures")


def documento_historico(area):
    return (FIXTURES / f"resolucion_historica_{area}.json").read_text(encoding="utf-8")


def guardar_fixture(texto, doc):
    herramienta = doc["herramienta"]
    ruta = herramienta["ruta"]
    identificador, _ = almacen().guardar(
        huella=contrato.huella(herramienta["id"], herramienta["esquema"], doc["entrada"], ruta=ruta),
        ruta=ruta, herramienta=herramienta["id"], nombre=herramienta["nombre"], documento=texto,
    )
    return identificador


class CompatibilidadEdAvTests(CuadernoTemporal, SimpleTestCase):
    def test_documentos_de_la_base_auditada_reabren_desde_el_proyecto(self):
        # Las dos fichas son evidencia histórica de ED-01 y NUM-01.
        cliente = Client()
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Archivo de compatibilidad")
        ejercicio = cuaderno.crear_ejercicio("Ejemplos", proyecto=proyecto, numero="1")
        for area, vista, servicio in [
            ("ed", "views_edo", "presentar_edo"),
            ("av", "views_analisis_vectorial", "presentar_analisis"),
        ]:
            with self.subTest(area=area):
                texto = documento_historico(area)
                doc = json.loads(texto)
                identificador = guardar_fixture(texto, doc)
                cuaderno.anadir([identificador], ejercicio)
                referencias = cuaderno.referencias(proyecto=proyecto)
                self.reiniciar()

                if area == "ed":
                    ruta = reverse("calculadora:ecuaciones-ordinarias")
                    fichas = almacen().listar()
                    rechazo = cliente.post(ruta, doc["entrada"])
                    self.assertContains(rechazo, "y*(x+1)")
                    self.assertIsNone(rechazo.context_data["resultado"])
                    self.assertIsNone(rechazo.context_data["resolucion_cuaderno"])
                    self.assertEqual(almacen().listar(), fichas)

                url = url_reabrir(doc["herramienta"]["ruta"], identificador)
                esperado = contrato.decodificar(doc["resultado"])["resultado"]
                with patch(f"frontend.web.calculadora.{vista}.{servicio}",
                           side_effect=AssertionError("Se intentó recalcular el documento")) as calcular:
                    pagina = cliente.get(reverse("calculadora:proyecto", args=[proyecto]))
                    self.assertContains(pagina, f'href="{url}"')
                    abierta = cliente.get(url)
                    arbol = exportacion.arbol("resolucion", identificador)
                    referencia, = arbol["grupos"][0]["ejercicios"][0]["resoluciones"]
                    self.assertEqual(referencia["estado_lectura"], "abierta")
                    self.assertEqual(referencia["datos"]["resultado"], esperado)
                    preparado = exportacion.preparar(arbol, modelo.Opciones())
                calcular.assert_not_called()

                contexto = abierta.context_data
                if area == "ed":
                    self.assertContains(abierta, "Resolución histórica sin recalcular")
                self.assertContains(abierta, "revisión anterior del muestreo")
                self.assertIn(contexto["muestreo_anterior"], preparado.fuente)
                aviso = contexto["resolucion_cuaderno"]
                self.assertEqual((aviso["estado"], aviso["id"]), ("abierta", identificador))
                self.assertEqual(aviso["resumen"], doc["resumen"])
                self.assertEqual([u["id"] for u in aviso["ubicaciones"]], [ejercicio])
                self.assertEqual(dict(contexto["form"].data.lists()), doc["entrada"])
                self.assertEqual(contexto["resultado"], esperado)
                self.assertContains(abierta, esperado["pasos"][0]["titulo"])
                self.assertEqual(len(preparado.recursos), 1)  # gráfica incorporada al preparar PDF
                # La ED del esquema 1 lleva en el PDF la misma advertencia que al reabrirla.
                historica = ["Ejercicio 1: una resolución de ecuaciones diferenciales es de una revisión anterior y "
                             "se conserva sin recalcular"]
                self.assertEqual(preparado.avisos, historica if area == "ed" else [])
                self.assertEqual(almacen().obtener(identificador)[1], texto)
                self.assertEqual(almacen().referencias(proyecto=proyecto), referencias)

    def test_coeficiente_de_y_en_x_conserva_la_lectura_anterior_y_deduplica_la_nueva(self):
        # POST sintético en 41a2c83, con las series reducidas a muestras del propio documento.
        texto = documento_historico("ed_coeficiente")
        doc = json.loads(texto)
        antiguo = guardar_fixture(texto, doc)
        ruta = doc["herramienta"]["ruta"]
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Lectura de ED")
        ejercicio = cuaderno.crear_ejercicio("Coeficiente", proyecto=proyecto, numero="1")
        cuaderno.anadir([antiguo], ejercicio)
        referencias = cuaderno.referencias(proyecto=proyecto)

        url = reverse(f"calculadora:{ruta}")
        pagina = self.client.post(url, doc["entrada"])
        nueva = pagina.context_data["resolucion_cuaderno"]
        self.assertEqual(nueva["estado"], "guardada")
        self.assertNotEqual(nueva["id"], antiguo)
        texto_nuevo = cuaderno.obtener(nueva["id"])[1]
        repetida = self.client.post(url, doc["entrada"]).context_data["resolucion_cuaderno"]
        self.assertEqual((repetida["estado"], repetida["id"]), ("existente", nueva["id"]))
        actual = json.loads(texto_nuevo)
        self.assertEqual(actual["entrada"], doc["entrada"])
        self.assertEqual(actual["herramienta"]["esquema"], registro.ADAPTADORES[ruta].esquema)
        self.assertGreater(actual["herramienta"]["esquema"], doc["herramienta"]["esquema"])
        self.reiniciar()

        with patch("frontend.web.calculadora.views_edo.presentar_edo", side_effect=AssertionError("recalculó")):
            vieja = self.client.get(url_reabrir(ruta, antiguo))
            reciente = self.client.get(nueva["url"])
        self.assertContains(vieja, "Resolución histórica sin recalcular")
        self.assertNotContains(reciente, "Resolución histórica sin recalcular")
        for respuesta, guardado, formula in (
            (vieja, doc, "y(x) = exp(x²)"), (reciente, actual, "y(x) = exp(2 x)"),
        ):
            resultado = respuesta.context_data["resultado"]
            self.assertEqual(resultado, contrato.decodificar(guardado["resultado"])["resultado"])
            self.assertEqual(resultado["respuesta"], formula)
            self.assertEqual(respuesta.context_data["resolucion_cuaderno"]["resumen"], formula)
        self.assertEqual(almacen().obtener(antiguo)[1], texto)
        self.assertEqual(almacen().obtener(nueva["id"])[1], texto_nuevo)
        self.assertEqual(almacen().referencias(proyecto=proyecto), referencias)
        self.assertEqual({fila["id"] for fila in almacen().listar()}, {antiguo, nueva["id"]})

    def test_muestras_del_mismo_post_conviven_en_web_cuaderno_y_exportacion(self):
        # AV de #182 y POST de 728b239 (ED 2, campo y trabajo). Solo se acortaron las series densas.
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Muestreo")
        ejercicio = cuaderno.crear_ejercicio("Traslaciones", proyecto=proyecto, numero="1")
        for area in ("ed_muestras", "av", "campo", "trabajo"):
            with self.subTest(area=area):
                texto = documento_historico(area)
                doc = json.loads(texto)
                ruta = doc["herramienta"]["ruta"]
                anterior = guardar_fixture(texto, doc)
                cuaderno.anadir([anterior], ejercicio)
                referencias = cuaderno.referencias(proyecto=proyecto)
                url = reverse("calculadora:" + ruta)
                pagina = self.client.post(url, doc["entrada"])
                nueva = pagina.context_data["resolucion_cuaderno"]
                repetida = self.client.post(url, doc["entrada"]).context_data["resolucion_cuaderno"]
                self.assertEqual(nueva["estado"], "guardada")
                self.assertNotEqual(nueva["id"], anterior)
                self.assertEqual((repetida["estado"], repetida["id"]), ("existente", nueva["id"]))
                texto_nuevo = cuaderno.obtener(nueva["id"])[1]
                actual = json.loads(texto_nuevo)
                self.assertEqual(actual["entrada"], doc["entrada"])
                self.assertEqual(actual["herramienta"], doc["herramienta"] | {
                    "esquema": {"ed_muestras": 5, "av": 3, "campo": 2, "trabajo": 2}[area]})
                self.assertNotIn("muestreo_anterior", texto_nuevo)
                self.assertEqual(actual["resultado"]["resultado"], pagina.context_data["resultado"])
                self.assertNotEqual(actual["resultado"]["resultado"]["tabla"], doc["resultado"]["resultado"]["tabla"])
                self.reiniciar()
                vista = "views_edo.presentar_edo" if area == "ed_muestras" else "views_analisis_vectorial.presentar_analisis"
                recursos = []
                for ident, original, historica in ((anterior, texto, True), (nueva["id"], texto_nuevo, False)):
                    with patch(f"frontend.web.calculadora.{vista}", side_effect=AssertionError("recalculó")):
                        abierta = self.client.get(url_reabrir(ruta, ident))
                        arbol = exportacion.arbol("resolucion", ident)
                    esperado = json.loads(original)["resultado"]["resultado"]
                    self.assertEqual(abierta.context_data["resultado"], esperado)
                    self.assertEqual("muestreo_anterior" in abierta.context_data, historica)
                    self.assertNotIn("lectura_edo_anterior", abierta.context_data)
                    self.assertContains(abierta, "revisión anterior del muestreo", count=int(historica))
                    referencia, = arbol["grupos"][0]["ejercicios"][0]["resoluciones"]
                    self.assertEqual(referencia["datos"]["resultado"], esperado)
                    for nivel in ("completo", "esencial", "respuestas"):
                        opciones = modelo.Opciones(nivel=nivel)
                        preparado = exportacion.preparar(arbol, opciones)
                        self.assertEqual("revisión anterior del muestreo" in preparado.fuente, historica)
                        self.assertNotIn(LECTURA_EDO_ANTERIOR, preparado.fuente)
                        if nivel == "completo":
                            bloques = modelo.documento(arbol, opciones)["bloques"]
                            tabla, = [b for b in bloques if b["tipo"] == "tabla"]
                            self.assertEqual(tabla["filas"], [[matematica.numero(n) for n in fila]
                                                             for fila in esperado["tabla"]["filas"]])
                            self.assertEqual(len(preparado.recursos), 1)
                            recursos.append(preparado.recursos)
                    self.assertEqual(almacen().obtener(ident)[1].encode(), original.encode())
                self.assertNotEqual(*recursos)
                self.assertEqual(almacen().referencias(proyecto=proyecto), referencias)

    def test_procedimientos_anteriores_conviven_con_la_revision_de_notacion(self):
        # POST sintéticos: ED 1 (41a2c83), ED 2 (728b239), ED 3 y Geometría 1 (2b1ea6a), series reducidas.
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Notación")
        ejercicio = cuaderno.crear_ejercicio("Procedimientos", proyecto=proyecto, numero="1")
        nuevas = {}
        for area, esquema, actual, antes, ahora in (
            ("ed_coeficiente", 1, 5, "(μy)′ = μ (0)", "(μ(x) y(x))′ = μ(x)·q(x) = μ(x)·0 = 0"),
            ("ed_factor_v2", 2, 5, "(μy)′ = μ (0)", "(μ(x) y(x))′ = μ(x)·q(x) = μ(x)·0 = 0"),
            ("ed_factor", 3, 5, "(μy)′ = μ (0)", "(μ(x) y(x))′ = μ(x)·q(x) = μ(x)·0 = 0"),
            ("geometria", 1, 3, "proyᵦ(A) = (1/2/1/4) B = (1, 0)", "((1/2)/(1/4)) B = 2 B = (1, 0)"),
        ):
            with self.subTest(area=area):
                texto = documento_historico(area)
                doc = json.loads(texto)
                ruta = doc["herramienta"]["ruta"]
                self.assertEqual(doc["herramienta"]["esquema"], esquema)
                anterior = guardar_fixture(texto, doc)
                cuaderno.anadir([anterior], ejercicio)
                referencias = cuaderno.referencias(proyecto=proyecto)
                url = reverse("calculadora:" + ruta)
                entrada = doc["entrada"]
                nueva = self.client.post(url, entrada).context_data["resolucion_cuaderno"]
                # ED 2 y ED 3 comparten el POST: la segunda vez ya existe la revisión nueva.
                clave = (ruta, json.dumps(entrada, sort_keys=True))
                self.assertEqual(nueva["estado"], "existente" if clave in nuevas else "guardada")
                self.assertEqual(nueva["id"], nuevas.setdefault(clave, nueva["id"]))
                self.assertNotEqual(nueva["id"], anterior)
                repetida = self.client.post(url, entrada).context_data["resolucion_cuaderno"]
                self.assertEqual((repetida["estado"], repetida["id"]), ("existente", nueva["id"]))
                texto_nuevo = cuaderno.obtener(nueva["id"])[1]
                guardado = json.loads(texto_nuevo)
                self.assertEqual(guardado["herramienta"]["esquema"], actual)
                self.assertNotIn("procedimiento_anterior", texto_nuevo)
                if area != "ed_coeficiente":  # ahí la conclusión sí cambió, por ED-01
                    self.assertEqual(guardado["resumen"], doc["resumen"])
                self.reiniciar()

                vista = "views_analisis_vectorial.presentar_analisis" if area == "geometria" else "views_edo.presentar_edo"
                for ident, original, historica in ((anterior, texto, True), (nueva["id"], texto_nuevo, False)):
                    esperado = contrato.decodificar(json.loads(original)["resultado"])["resultado"]
                    with patch(f"frontend.web.calculadora.{vista}", side_effect=AssertionError("recalculó")):
                        abierta = self.client.get(url_reabrir(ruta, ident))
                        arbol = exportacion.arbol("resolucion", ident)
                    self.assertEqual(abierta.context_data["resultado"], esperado)
                    self.assertContains(abierta, "revisión anterior de la notación", count=int(historica))
                    self.assertEqual("procedimiento_anterior" in abierta.context_data, historica)
                    formulas = [paso["formula"] for paso in esperado["pasos"]]
                    self.assertTrue(any((antes if historica else ahora) in f for f in formulas), formulas)
                    for nivel in ("completo", "esencial", "respuestas"):
                        preparado = exportacion.preparar(arbol, modelo.Opciones(nivel=nivel))
                        self.assertEqual("revisión anterior de la notación" in preparado.fuente,
                                         historica and nivel != "respuestas", nivel)
                    self.assertEqual(almacen().obtener(ident)[1].encode(), original.encode())
                self.assertEqual(almacen().referencias(proyecto=proyecto), referencias)

    def test_respuestas_agrupadas_conviven_con_las_anteriores(self):
        # POST de a0e4681, con las series del plano reducidas a tres muestras.
        proyecto = almacen().crear_proyecto("Respuestas")
        ejercicio = almacen().crear_ejercicio("Notación", proyecto=proyecto, numero="1")
        for area, antes, ahora in (
            ("componente", "1/2/√(2)", "(1/2)/√(2)"),
            ("tangente", "(1/2/√(1/2), −1/2/√(1/2), 0)", "((1/2)/√(1/2), (−1/2)/√(1/2), 0)"),
            ("direccion", "−1/2/√(1/2)", "(−1/2)/√(1/2)"),
            ("cuadratura", "μ(1) (3)", "μ(1)·(3)"),
            ("cuadratura_general", "μ(t) q(t)", "μ(t)·q(t)"),
        ):
            with self.subTest(area=area):
                texto = documento_historico(area)
                doc = json.loads(texto)
                ruta = doc["herramienta"]["ruta"]
                anterior = guardar_fixture(texto, doc)
                almacen().anadir([anterior], ejercicio)
                refs = almacen().referencias(proyecto=proyecto)
                url = reverse("calculadora:" + ruta)
                pagina = self.client.post(url, doc["entrada"])
                nueva = pagina.context_data["resolucion_cuaderno"]
                self.assertEqual(nueva["estado"], "guardada")
                self.assertNotEqual(nueva["id"], anterior)
                self.assertContains(pagina, notacion(ahora))
                repetida = self.client.post(url, doc["entrada"]).context_data["resolucion_cuaderno"]
                self.assertEqual((repetida["estado"], repetida["id"]), ("existente", nueva["id"]))
                actual = almacen().obtener(nueva["id"])[1]
                self.assertEqual(json.loads(actual)["herramienta"]["esquema"], doc["herramienta"]["esquema"] + 1)
                self.reiniciar()
                for ident, original, formula in ((anterior, texto, antes), (nueva["id"], actual, ahora)):
                    guardado = json.loads(original)
                    edo = ruta == "ecuaciones-ordinarias"
                    vista = "views_edo.presentar_edo" if edo else "views_analisis_vectorial.presentar_analisis"
                    with patch(f"frontend.web.calculadora.{vista}", side_effect=AssertionError("recalculó")):
                        abierta = self.client.get(url_reabrir(ruta, ident))
                        arbol = exportacion.arbol("resolucion", ident)
                    self.assertContains(abierta, notacion(formula))
                    self.assertEqual(abierta.context_data["resultado"], guardado["resultado"]["resultado"])
                    self.assertEqual(registro.resumen_lectura(guardado), guardado["resumen"])
                    if edo or area == "direccion":
                        self.assertIn(formula, guardado["resumen"])
                        listado = f"/resoluciones/proyectos/{proyecto}/" if ident == anterior else "/resoluciones/"
                        self.assertContains(self.client.get(listado), notacion(formula))
                    if edo:
                        self.assertEqual(guardado["resumen"], guardado["resultado"]["resultado"]["respuesta"])
                    for nivel in ("completo", "esencial", "respuestas"):
                        fuente = exportacion.preparar(arbol, modelo.Opciones(nivel=nivel)).fuente
                        self.assertIn(escritura.mat(matematica.lineal(formula)), fuente)
                    self.assertEqual(almacen().obtener(ident)[1], original)
                self.assertEqual(almacen().referencias(proyecto=proyecto), refs)

    def test_sin_plano_no_se_atribuye_un_problema_de_muestreo(self):
        datos = {"resultado": {"grafica": None, "tabla": None}}
        adaptador = registro.ADAPTADORES["ecuaciones-ordinarias"]
        self.assertEqual(adaptador.actualizar(datos, 1), datos | {"lectura_edo_anterior": True})
        self.assertEqual(adaptador.actualizar(datos, 2), datos)
        self.assertEqual(adaptador.actualizar(datos, 3), datos)  # sin traza, no hay aviso de notación
        for ruta in ("integrales-cartesianas", "teoremas-vectoriales"):
            self.assertEqual(registro.ADAPTADORES[ruta].esquema, 1)

    def test_misma_entrada_y_ruta_conviven_con_una_revision_simulada_de_esquema(self):
        ruta = "geometria-vectorial"
        url, campos = CASOS[ruta]
        cliente = Client()
        cuaderno = almacen()
        original = cliente.post(url, campos).context_data["resolucion_cuaderno"]
        self.assertEqual(original["estado"], "guardada")
        antiguo = original["id"]
        repetida = cliente.post(url, campos).context_data["resolucion_cuaderno"]
        self.assertEqual((repetida["estado"], repetida["id"]), ("existente", antiguo))
        texto = cuaderno.obtener(antiguo)[1]
        doc = json.loads(texto)
        proyecto = cuaderno.crear_proyecto("Proyecto de prueba")
        ejercicio = cuaderno.crear_ejercicio("Vectores", proyecto=proyecto, numero="1")
        cuaderno.anadir([antiguo], ejercicio)
        referencias = cuaderno.referencias(proyecto=proyecto)

        adaptador = registro.ADAPTADORES[ruta]
        # El ejemplo proyecta (3, 4) sobre (-2, 0). El coeficiente es -6/4.
        ampliacion = {"coeficiente_proyeccion": "-3/2"}

        def preparar(contexto):
            datos = adaptador.datos(contexto)
            return datos | {"resultado": datos["resultado"] | ampliacion}

        # Se simula el adaptador de la siguiente versión. POST, SQLite, GET y
        # referencias se ejercitan con las capas reales y sin editar la fila vieja.
        siguiente = replace(adaptador, esquema=adaptador.esquema + 1, preparar=preparar,
                            anteriores=adaptador.anteriores | {adaptador.esquema: lambda datos: datos})
        with patch.dict(registro.ADAPTADORES, {ruta: siguiente}):
            nueva = cliente.post(url, campos).context_data["resolucion_cuaderno"]
            self.assertEqual(nueva["estado"], "guardada")
            self.assertNotEqual(nueva["id"], antiguo)
            repetida = cliente.post(url, campos | {"csrfmiddlewaretoken": "otro"}).context_data["resolucion_cuaderno"]
            self.assertEqual((repetida["estado"], repetida["id"]), ("existente", nueva["id"]))
            self.reiniciar()

            anterior = cliente.get(original["url"]).context_data
            actual = cliente.get(nueva["url"]).context_data
            self.assertEqual(anterior["resolucion_cuaderno"]["estado"], "abierta")
            self.assertEqual(actual["resolucion_cuaderno"]["estado"], "abierta")
            self.assertEqual(anterior["resultado"], contrato.decodificar(doc["resultado"])["resultado"])
            self.assertEqual(actual["resultado"], anterior["resultado"] | ampliacion)

        almacen_nuevo = almacen()
        doc_nuevo = json.loads(almacen_nuevo.obtener(nueva["id"])[1])
        self.assertEqual(doc_nuevo["entrada"], doc["entrada"])
        self.assertEqual(doc_nuevo["herramienta"], doc["herramienta"] | {"esquema": siguiente.esquema})
        self.assertEqual(almacen_nuevo.obtener(antiguo)[1], texto)
        self.assertEqual(almacen_nuevo.referencias(proyecto=proyecto), referencias)
        self.assertEqual({fila["id"] for fila in almacen_nuevo.listar()}, {antiguo, nueva["id"]})
        pagina = cliente.get(reverse("calculadora:proyecto", args=[proyecto]))
        self.assertContains(pagina, f'href="{original["url"]}"')
        self.assertNotContains(pagina, f'href="{nueva["url"]}"')

    def test_documento_no_soportado_mantiene_el_diagnostico_web_y_en_pdf(self):
        for nivel, estado, mensaje_web, mensaje_pdf in [
            ("herramienta", "antiguo", "sus datos están cargados para calcularla de nuevo",
             "no sabe mostrar tal como se calculó"),
            ("contrato", "futuro", "esta no puede mostrarla", "esta versión no la interpreta"),
        ]:
            with self.subTest(nivel=nivel):
                doc = json.loads(documento_historico("ed"))
                ruta = doc["herramienta"]["ruta"]
                if nivel == "herramienta":
                    doc["herramienta"]["esquema"] = registro.ADAPTADORES[ruta].esquema + 1
                else:
                    doc["version"] = contrato.VERSION + 1
                texto = contrato.serializar(doc)
                identificador = guardar_fixture(texto, doc)
                abierta = Client().get(url_reabrir(ruta, identificador))
                self.assertContains(abierta, mensaje_web)
                self.assertEqual(abierta.context_data["resolucion_cuaderno"]["estado"], estado)
                self.assertIsNone(abierta.context_data["resultado"])
                if estado == "antiguo":
                    self.assertEqual(dict(abierta.context_data["form"].data.lists()), doc["entrada"])
                arbol = exportacion.arbol("resolucion", identificador)
                pdf = modelo.documento(arbol, modelo.Opciones())
                error, = [b for b in pdf["bloques"] if b["tipo"] == "aviso" and b["nivel"] == "error"]
                self.assertIn(mensaje_pdf, error["texto"])
                self.assertEqual(pdf["recursos"], {})
                self.assertEqual(almacen().obtener(identificador)[1], texto)

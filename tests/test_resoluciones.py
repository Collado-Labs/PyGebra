"""Cuaderno de resoluciones: contrato, almacén SQLite, guardado, reapertura y gestión."""

import json
import math
import os
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, suppress
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "frontend.web.algebra_web.settings")
import django
django.setup()

from django.http import QueryDict
from django.test import Client, SimpleTestCase, override_settings
from django.urls import resolve

from backend.resultados_raices import ClasificacionRaices
from frontend.terminal.historial import Ejercicio, Historial
from frontend.web.calculadora import catalogo
from frontend.web.calculadora.resoluciones import almacen as modulo_almacen, contrato, organizacion, registro
from frontend.web.calculadora.resoluciones.almacen import Almacen, AlmacenNoDisponible, CuadernoLleno
from tests import test_biseccion_web, test_conjuntos_web, test_newton_raphson_web, test_secante_web
from tests.test_determinantes_web import datos_det
from tests.test_expresiones_multiples_web import EVALUADOR as EVALUADOR_OPERACIONES, datos as datos_expresiones
from tests.test_ecuaciones_matriciales_web import datos_ecuacion
from tests.test_matrices_web import datos_simbolos
from tests.test_matriz_inversa_web import datos_inversa
from tests.test_regla_falsa_web import RUTA as RUTA_REGLA_FALSA, datos as datos_regla_falsa
from tests.test_sistemas_iterativos_web import RUTA as RUTA_ITERATIVOS
from tests.test_web import datos_matriz


# Un caso válido por herramienta registrada: la ruta Django, la URL y el POST que la resuelve.
CASOS = {
    "limites-funciones": ("/calculo/limites/", {"funcion": "(x²-1)/(x-1)", "punto": "1", "lado": "ambos"}),
    "derivadas-funciones": ("/calculo/derivadas/", {"funcion": "x²", "punto": "2"}),
    "integrales-indefinidas": ("/calculo/integrales/indefinidas/", {"funcion": "1/x"}),
    "integrales-definidas": ("/calculo/integrales/definidas/", {"funcion": "x", "inferior": "-1", "superior": "1"}),
    "tabla-frecuencias": ("/estadistica/frecuencias/", {
        "variable": "Acuerdo", "tipo": "ordinal", "decimal": "punto", "escala": "Poco\nAlgo\nMucho", "datos": "Algo\n\nPoco\nAlgo\n"}),
    "ecuaciones-ordinarias": ("/ecuaciones-diferenciales/ordinarias/", {"metodo": "auto", "expresion": "y′ = 2x", "inicial": "0; 1"}),
    "reduccion-filas": ("/matrices/reduccion/", datos_matriz([[1, 2, 3], [4, 5, 6]], "gauss")),
    "ecuaciones-matriciales": ("/matrices/ecuaciones/", datos_ecuacion()),
    "matriz-inversa": ("/matrices/inversa/", datos_inversa([[1, 2], [3, 4]], verificar="on")),
    "determinantes": ("/matrices/determinantes/", datos_det()),
    "biseccion": (test_biseccion_web.RUTA, test_biseccion_web.datos()),
    "regla-falsa": (RUTA_REGLA_FALSA, datos_regla_falsa()),
    "newton-raphson": (test_newton_raphson_web.RUTA, test_newton_raphson_web.datos()),
    "secante": (test_secante_web.RUTA, test_secante_web.datos()),
    "metodos-iterativos": (RUTA_ITERATIVOS, datos_ecuacion([[4, 1], [1, 3]], [1, 2], "jacobi")),
    "relaciones-conjuntos": (test_conjuntos_web.RUTA, test_conjuntos_web.datos()),
    "cardinalidades-conjuntos": ("/conjuntos/cardinalidad/", {
        "numero": "2", "modo": "regiones", "expresion": "A ∪ B", "region_1": "3", "region_2": "4",
        "region_3": "5", "universo": "", "accion": "calcular"}),
    "geometria-vectorial": ("/analisis-vectorial/geometria/", {"u": "3; 4", "v": "-2; 0"}),
    "curvas-vectoriales": ("/analisis-vectorial/curvas/", {"p": "t", "q": "t^2", "parametro": "1", "intervalo": "0; 2"}),
    "gradiente-direccional": ("/analisis-vectorial/gradiente/", {"expresion": "x^2-y^2", "punto": "0; 0"}),
    "integrales-cartesianas": ("/analisis-vectorial/integrales/", {"expresion": "x*y", "limite_x": "0; 2", "limite_y": "0; 3"}),
    "campos-vectoriales": ("/analisis-vectorial/campos/", {"p": "-y", "q": "x", "punto": "0; 0"}),
    "integral-linea": ("/analisis-vectorial/trabajo/", {"p": "-y", "q": "x", "u": "t", "v": "t^2", "intervalo": "0; 1"}),
    "teoremas-vectoriales": ("/analisis-vectorial/teoremas/", {"p": "-y", "q": "x", "limite_x": "0; 2", "limite_y": "0; 3"}),
    "conversion-bases": ("/bases/conversion/", {"numero": "13", "base_origen": "10", "bases_destino": ["2", "16"]}),
    "conversion-romanos": ("/romanos/conversion/", {"direccion": "decimal_a_romano", "numero": "1963"}),
    # Expresiones múltiples con un error parcial: la fila errónea se guarda con su mensaje.
    "operaciones-matrices": ("/matrices/operaciones/", datos_expresiones(("A + B", "A +", "A + B + C"))),
    "independencia-lineal": ("/vectores/independencia/", {
        "dimension": "3", "cantidad": "3", **{f"celda_v{i}_{fila}_0": str(valor)
                                              for i, vector in enumerate(((1, 2, 0), (0, 1, 3), (2, 5, 3)), 1)
                                              for fila, valor in enumerate(vector)}}),
}
AVISO = re.compile(r'<aside class="resolucion-aviso".*?</aside>', re.S)
TOKEN = re.compile(r'name="csrfmiddlewaretoken" value="[^"]*"')


def principal(html):
    """El contenido de la página sin el aviso del cuaderno ni los tokens CSRF (cambian en cada respuesta)."""
    html = html[html.index("<main"):html.index("</main>")]
    return TOKEN.sub("", AVISO.sub("", html))


def elegidas(*ids):
    """Las casillas de esas fichas tal como las envía el cuaderno: «número:marca»."""
    return [f"{i}:{modulo_almacen.almacen().marca(i)}" for i in ids]


def lugar(referencia):
    """Ese lugar tal como lo envía la página: «referencia:ejercicio:ficha:marca»."""
    return modulo_almacen.almacen().lugar(referencia)


def un_ejercicio(numero):
    """Ese ejercicio tal como lo envía la página: con su identidad, no solo con su número."""
    return modulo_almacen.almacen().identidad("ejercicios", numero)


def un_proyecto(numero):
    return modulo_almacen.almacen().identidad("proyectos", numero)


def una_seccion(numero):
    return modulo_almacen.almacen().identidad("secciones", numero)


def un_lugar(proyecto=None, seccion=None):
    """Un destino del selector: «p:<proyecto>:s:<sección>»; sin proyecto, un ejercicio independiente."""
    return f"p:{un_proyecto(proyecto) if proyecto else ''}:s:{una_seccion(seccion) if seccion else ''}"


class Navegador(Client):
    """Con la página recién cargada: lo que envía al cuaderno lleva la apertura vigente, como sus formularios. La de una
    página anterior (o ninguna) se escribe a mano en «apertura»."""

    def post(self, path, data=None, **extra):
        al_cuaderno = path.startswith("/resoluciones/") and not path.startswith("/resoluciones/exportar/")
        if isinstance(data, dict) and (al_cuaderno or path.startswith("/estadistica/") and "resolucion" in data):
            cuaderno = modulo_almacen.almacen()
            cuaderno.empezar_pagina()
            with suppress(AlmacenNoDisponible):
                cuaderno.activo()
            data = {"apertura": cuaderno.apertura()} | data
        return super().post(path, data, **extra)


class CuadernoTemporal:
    """Cada prueba usa su propio archivo; la caché de almacenes no se comparte entre ellas."""

    def setUp(self):
        super().setUp()
        self.carpeta = Path(self.enterContext(TemporaryDirectory(ignore_cleanup_errors=True)))
        self.archivo = self.carpeta / "resoluciones.sqlite3"
        self.enterContext(override_settings(RESOLUCIONES_ARCHIVO=str(self.archivo)))
        self.addCleanup(modulo_almacen._ALMACENES.clear)

    def reiniciar(self):
        """Lo que ocurre al cerrar y volver a abrir la app: un proceso nuevo sin nada en memoria."""
        modulo_almacen._ALMACENES.clear()


@dataclass(frozen=True)
class Paso:
    divisor: int
    resto: Fraction


class ContratoTests(TestCase):
    def test_codificar_conserva_tipos_y_precision(self):
        valor = {
            "fraccion": Fraction(-7, 3), "decimal": Decimal("0.1"), "float": 0.1 + 0.2, "inf": math.inf,
            "conjunto": frozenset({3, 1, 2}), "tupla": (1, (2, 3)), "paso": Paso(2, Fraction(1, 2)),
            "clasificacion": ClasificacionRaices.RAIZ_APROXIMADA, "claves": {1: "a", 2: "b"}, "$raro": 1,
        }
        texto = contrato.serializar({"v": contrato.codificar(valor)})
        leido = contrato.decodificar(json.loads(texto)["v"])
        self.assertEqual(leido["fraccion"], Fraction(-7, 3))
        self.assertEqual(leido["decimal"], Decimal("0.1"))
        self.assertEqual(leido["float"], 0.1 + 0.2)  # todas las cifras del float original
        self.assertEqual(leido["inf"], math.inf)
        self.assertEqual(leido["conjunto"], frozenset({1, 2, 3}))
        self.assertEqual(leido["tupla"], [1, [2, 3]])
        self.assertEqual(leido["paso"], {"divisor": 2, "resto": Fraction(1, 2)})
        self.assertEqual(leido["clasificacion"], "raiz_aproximada")
        self.assertEqual(leido["claves"], {1: "a", 2: "b"})
        self.assertEqual(leido["$raro"], 1)

    def test_rechaza_lo_que_no_es_dato(self):
        with self.assertRaises(contrato.NoCodificable):
            contrato.codificar({"nodo": object()})

    def test_huella_solo_cuenta_la_matematica_y_el_esquema(self):
        base = {"orden": ["2"], "celda_A_0_0": ["1"], "metodo": ["gauss_jordan"]}
        ruidosa = {**base, "celda_A_0_0": [" 1 "], "csrfmiddlewaretoken": ["x"], "confirmacion": ["firma"],
                   "eleccion": ["otra"]}
        self.assertEqual(contrato.huella("matriz-inversa", 1, base), contrato.huella("matriz-inversa", 1, ruidosa))
        self.assertNotEqual(contrato.huella("matriz-inversa", 1, base), contrato.huella("matriz-inversa", 2, base))
        self.assertNotEqual(contrato.huella("matriz-inversa", 1, base),
                            contrato.huella("matriz-inversa", 1, {**base, "celda_A_0_0": ["2"]}))
        presentacion = {**base, "mostrar": ["pasos"]}
        self.assertEqual(contrato.huella("x", 1, base, frozenset({"mostrar"})),
                         contrato.huella("x", 1, presentacion, frozenset({"mostrar"})))

    def test_huella_canonica_distingue_rutas_y_conserva_la_normalizacion(self):
        entrada = {"funcion": ["x^2-3"], "metodo": ["primero"]}
        huella = contrato.huella("cerrados", 3, entrada, ruta="biseccion")
        self.assertEqual(huella, contrato.huella(
            "cerrados", 3, entrada | {"funcion": [" x^2-3 "], "csrfmiddlewaretoken": ["distinto"]}, ruta="biseccion"))
        for herramienta, ruta, esquema, campos in (
            ("cerrados", "regla-falsa", 3, entrada),
            ("cerrados", None, 3, entrada),
            ("cerrados", "biseccion", 4, entrada),
            ("cerrados", "biseccion", 3, entrada | {"metodo": ["segundo"]}),
            ("abiertos", "biseccion", 3, entrada),
        ):
            self.assertNotEqual(huella, contrato.huella(herramienta, esquema, campos, ruta=ruta))

    def test_grafica_archivada_admite_huecos_y_rechaza_muestras_invalidas(self):
        grafica = {"tipo": "funcion", "intervalo": [1, 2], "x": [1, 1.5, 2], "y": [None, None, None]}
        self.assertIs(contrato.grafica_archivada({"grafica": grafica}), grafica)
        for cambio in ({"y": [0, 1]}, {"x": [1, 0, 2]}, {"y": [1, math.inf, 0]}, {"y": [1, False, 0]},
                       {"y": [1, 10**350, 0]}, {"intervalo": [2, 1]}, {"x": [1, 1.5, 3]}, {"tipo": "diagrama"}):
            with self.subTest(cambio=cambio):
                self.assertIsNone(contrato.grafica_archivada({"grafica": grafica | cambio}))

    def test_raices_solo_interpretan_esquemas_con_un_lector(self):
        for ruta in ("biseccion", "regla-falsa", "newton-raphson", "secante"):
            adaptador = registro.ADAPTADORES[ruta]
            self.assertTrue(all(map(adaptador.lee, (1, 2, 3, 4))))
            self.assertFalse(any(map(adaptador.lee, (None, 0, 5))))

    def test_leer_distingue_danado_de_futuro(self):
        for texto in ("{", "[]", '{"contrato": "otro", "version": 1}',
                      '{"contrato": "pygebra.resolucion", "version": 1, "herramienta": {}}'):
            with self.subTest(texto=texto), self.assertRaises(contrato.DocumentoInvalido):
                contrato.leer(texto)
        with self.assertRaises(contrato.DocumentoFuturo):
            contrato.leer(json.dumps({"contrato": contrato.CONTRATO, "version": contrato.VERSION + 1}))


class AlmacenTests(TestCase):
    def setUp(self):
        self.carpeta = Path(self.enterContext(TemporaryDirectory(ignore_cleanup_errors=True)))
        self.archivo = self.carpeta / "resoluciones.sqlite3"
        self.enterContext(override_settings(TIME_ZONE="America/Managua"))

    def guardar(self, cuaderno, huella="h1", nombre="Inversa", documento=None):
        documento = documento or contrato.serializar({
            "contrato": contrato.CONTRATO, "version": 1, "herramienta": {"ruta": "matriz-inversa", "esquema": 1},
            "entrada": {}, "resultado": {}, "resumen": "det(A) = −2"})
        return cuaderno.guardar(huella=huella, ruta="matriz-inversa", herramienta="matriz-inversa",
                                nombre=nombre, documento=documento)

    def test_persiste_y_no_duplica_ni_sobrescribe(self):
        identificador, nueva = self.guardar(Almacen(self.archivo))
        self.assertTrue(nueva)
        reabierto = Almacen(self.archivo)
        otro, nueva = self.guardar(reabierto, nombre="Otro nombre",
                                   documento=contrato.serializar({"contrato": "cambiado"}))
        self.assertEqual((otro, nueva), (identificador, False))
        ficha, texto = reabierto.obtener(identificador)
        self.assertEqual(ficha["nombre"], "Inversa")
        self.assertEqual(json.loads(texto)["resumen"], "det(A) = −2")
        self.assertEqual(ficha["estado"], "ok")

    def test_guardados_simultaneos_respetan_la_ruta_de_una_huella_historica(self):
        cuaderno = Almacen(self.archivo)
        familia, esquema, entrada = "metodos-cerrados", 3, {"funcion": ["x^2-3"]}
        huella_antigua = contrato.huella(familia, esquema, entrada)

        def datos(ruta):
            return {"ruta": ruta, "herramienta": familia, "nombre": ruta,
                    "documento": contrato.serializar(contrato.documento(
                        herramienta=familia, nombre_herramienta=familia, ruta=ruta, esquema=esquema,
                        entrada=entrada, resultado={}, creado="2026-11-28"))}

        original = datos("regla-falsa")
        historico, _ = cuaderno.guardar(huella=huella_antigua, **original)

        def guardar(ruta):
            return Almacen(self.archivo).guardar(
                huella=contrato.huella(familia, esquema, entrada, ruta=ruta),
                huella_anterior=huella_antigua, **datos(ruta))

        with ThreadPoolExecutor(max_workers=4) as hilos:
            resultados = list(hilos.map(guardar, ["regla-falsa", "biseccion"] * 4))
        self.assertEqual(resultados[::2], [(historico, False)] * 4)
        self.assertEqual(len({i for i, _ in resultados[1::2]}), 1)
        self.assertNotEqual(resultados[1][0], historico)
        self.assertEqual(sum(nueva for _, nueva in resultados), 1)
        with cuaderno.conexion() as db:
            self.assertEqual(tuple(db.execute("SELECT huella, documento FROM resoluciones WHERE id = ?",
                                              (historico,)).fetchone()), (huella_antigua, original["documento"]))

    def test_coincidir_en_la_huella_antigua_no_basta_si_el_documento_discrepa(self):
        cuaderno = Almacen(self.archivo)
        ruta = familia = "matriz-inversa"
        entrada = {"orden": ["2"]}

        def texto(campos):
            return contrato.serializar(contrato.documento(
                herramienta=familia, nombre_herramienta=familia, ruta=ruta, esquema=1,
                entrada=campos, resultado={}, creado="2026-11-28"))

        antigua = contrato.huella(familia, 1, entrada)
        id_inconsistente, _ = self.guardar(cuaderno, huella=antigua, documento=texto({"orden": ["3"]}))
        id_actual, nueva = cuaderno.guardar(
            huella=contrato.huella(familia, 1, entrada, ruta=ruta),
            huella_anterior=antigua, ruta=ruta, herramienta=familia, nombre=ruta, documento=texto(entrada))
        self.assertTrue(nueva)
        self.assertNotEqual(id_actual, id_inconsistente)

    def test_referencias_reutilizan_sin_copiar_y_eliminar_ejercicio_no_pierde_resoluciones(self):
        cuaderno = Almacen(self.archivo)
        a, _ = self.guardar(cuaderno, "a")
        b, _ = self.guardar(cuaderno, "b")
        uno, dos = cuaderno.crear_ejercicio("Tarea 3"), cuaderno.crear_ejercicio("Tarea 4")
        self.assertEqual(cuaderno.anadir([a, b], uno), 2)
        self.assertEqual(cuaderno.anadir([a], uno), 0)  # ya estaba: no se repite
        self.assertEqual(cuaderno.anadir([a], dos), 1)  # la misma resolución en otro ejercicio
        self.assertEqual(len(cuaderno.listar()), 2)  # ningún documento copiado
        self.assertEqual(sorted((r["id"], r["ejercicio"]) for r in cuaderno.referencias()), [(a, uno), (a, dos), (b, uno)])
        cuaderno.renombrar(a, "Determinante")
        self.assertEqual({r["nombre"] for r in cuaderno.referencias(resoluciones=[a])}, {"Determinante"})
        cuaderno.eliminar_ejercicios([uno])
        self.assertEqual([(r["id"], r["ejercicio"]) for r in cuaderno.referencias()], [(a, dos)])
        self.assertEqual(len(cuaderno.listar()), 2)  # b quedó suelta, no eliminada
        cuaderno.eliminar([a])
        self.assertEqual(cuaderno.referencias(), [])  # eliminar la resolución quita todas sus referencias

    def test_mover_desvincular_y_conflictos_de_ubicacion(self):
        cuaderno = Almacen(self.archivo)
        a, _ = self.guardar(cuaderno, "a")
        uno, dos = cuaderno.crear_ejercicio("Uno"), cuaderno.crear_ejercicio("Dos")
        cuaderno.anadir([a], uno)
        cuaderno.anadir([a], dos)
        en_uno, en_dos = sorted(cuaderno.referencias(), key=lambda r: r["ejercicio"])
        cuaderno.incluir("referencias", [en_dos["ref"]], False)
        # Mover a un ejercicio que ya la tiene la une: queda la de destino, con su inclusión.
        self.assertEqual(cuaderno.mover_referencias([en_uno["ref"]], dos), (0, 1))
        unica, = cuaderno.referencias()
        self.assertEqual((unica["ref"], unica["ejercicio"], unica["incluir"]), (en_dos["ref"], dos, 0))
        with self.assertRaises(modulo_almacen.Conflicto):
            cuaderno.anadir([a], 999)  # un ejercicio que no existe
        self.assertEqual(cuaderno.desvincular([unica["ref"]]), 1)
        self.assertEqual((cuaderno.referencias(), len(cuaderno.listar())), ([], 1))

    def test_limites_de_tamano(self):
        cuaderno = Almacen(self.archivo)
        with patch.object(modulo_almacen, "MAX_DOCUMENTO", 10), self.assertRaises(CuadernoLleno):
            self.guardar(cuaderno)
        self.guardar(cuaderno, "a")
        with patch.object(modulo_almacen, "MAX_TOTAL", 300), self.assertRaises(CuadernoLleno):
            self.guardar(cuaderno, "b")
        self.assertEqual(len(cuaderno.listar()), 1)

    def test_fila_danada_o_futura_no_impide_leer_las_demas(self):
        cuaderno = Almacen(self.archivo)
        self.guardar(cuaderno, "bien")
        self.guardar(cuaderno, "roto", documento="{no es json")
        self.guardar(cuaderno, "futuro", documento=json.dumps({"contrato": contrato.CONTRATO, "version": 99}))
        estados = {f["id"]: f["estado"] for f in cuaderno.listar()}
        self.assertEqual(sorted(estados.values()), ["danado", "futuro", "ok"])

    def test_archivo_danado_se_aparta_sin_borrarse(self):
        self.archivo.write_bytes(b"esto no es una base de datos SQLite" * 200)
        cuaderno = Almacen(self.archivo)
        self.guardar(cuaderno)
        self.assertIsNotNone(cuaderno.apartado)
        self.assertTrue(cuaderno.apartado.exists())
        self.assertTrue(cuaderno.apartado.read_bytes().startswith(b"esto no es"))
        self.assertEqual(len(cuaderno.listar()), 1)

    def test_bloqueo_temporal_no_aparta_una_base_valida(self):
        self.guardar(Almacen(self.archivo))
        bloqueo = sqlite3.connect(self.archivo)
        bloqueo.execute("BEGIN EXCLUSIVE")
        try:
            cuaderno = Almacen(self.archivo, espera=0.05)
            with self.assertRaises(AlmacenNoDisponible):
                self.guardar(cuaderno, "otra")
            self.assertIsNone(cuaderno.apartado)
            self.assertEqual(list(self.carpeta.glob("*.apartado-*")), [])
        finally:
            bloqueo.rollback()
            bloqueo.close()
        self.assertEqual(len(Almacen(self.archivo).listar()), 1)

    def test_base_creada_por_una_version_mas_reciente_no_se_toca(self):
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("PRAGMA user_version = 7")
        cuaderno = Almacen(self.archivo)
        with self.assertRaises(modulo_almacen.AlmacenFuturo):
            cuaderno.listar()
        self.assertIsNone(cuaderno.apartado)


class GuardarYReabrirTests(CuadernoTemporal, SimpleTestCase):
    def test_metodos_seleccionados_en_una_misma_ruta_siguen_distinguiendose(self):
        cliente = Navegador()
        url, datos = CASOS["metodos-iterativos"]
        ids = set()
        for metodo in ("jacobi", "gauss_seidel"):
            campos = datos | {"metodo": metodo}
            aviso = cliente.post(url, campos).context_data["resolucion_cuaderno"]
            self.assertEqual(aviso["estado"], "guardada")
            abierta = cliente.get(aviso["url"]).context_data
            self.assertEqual(abierta["datos_iterativos"]["metodo"], metodo)
            ids.add(aviso["id"])
        self.assertEqual(len(ids), 2)
    def test_alias_de_reduccion_conserva_id_y_reutiliza_huella_anterior(self):
        cliente = Navegador()
        cuaderno = modulo_almacen.almacen()
        url, datos = CASOS["reduccion-filas"]
        actual = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        _, texto = cuaderno.obtener(actual["id"])
        doc = contrato.leer(texto)
        ruta = doc["herramienta"]["ruta"]
        anterior = contrato.huella(doc["herramienta"]["id"], doc["herramienta"]["esquema"], doc["entrada"],
                                  registro.ADAPTADORES[ruta].ignorar)
        with cuaderno.conexion() as db:
            db.execute("UPDATE resoluciones SET huella = ? WHERE id = ?", (anterior, actual["id"]))
        for destino in ("/sistemas/", url):
            repetida = cliente.post(destino, datos).context_data["resolucion_cuaderno"]
            self.assertEqual((repetida["estado"], repetida["id"]), ("existente", actual["id"]))
        self.assertEqual(cuaderno.obtener(actual["id"])[1], texto)

    def test_resumen_historico_de_regla_falsa_aparece_sin_alterar_su_proyecto(self):
        cliente = Navegador()
        cuaderno = modulo_almacen.almacen()
        datos = datos_regla_falsa(funcion="x^2=2", a="1", b="2", precision="0,01%")
        aviso = cliente.post(RUTA_REGLA_FALSA, datos).context_data["resolucion_cuaderno"]
        identificador = aviso["id"]
        ficha, texto = cuaderno.obtener(identificador)
        doc = contrato.leer(texto)
        doc["resumen"] = ""
        doc["herramienta"]["esquema"] = 2
        huella = contrato.huella(ficha["herramienta"], 2, doc["entrada"])
        with cuaderno.conexion() as db:
            db.execute("UPDATE resoluciones SET documento = ?, huella = ? WHERE id = ?",
                       (contrato.serializar(doc), huella, identificador))
        proyecto = cuaderno.crear_proyecto("Práctica")
        seccion = cuaderno.crear_seccion(proyecto, "Raíces")
        ejercicio = cuaderno.crear_ejercicio("Resolver", proyecto, seccion, numero="4")
        cuaderno.anadir([identificador], ejercicio)

        def estado():
            with cuaderno.conexion() as db:
                return [list(map(tuple, db.execute(f"SELECT * FROM {tabla} ORDER BY id")))
                        for tabla in ("resoluciones", "referencias", "ejercicios", "secciones", "proyectos")]

        antes = estado()
        resumen = ficha["resumen"]
        self.assertTrue(resumen.startswith("x ≈ "))
        self.assertEqual(registro.resumen_lectura(doc), resumen)
        self.assertEqual(cuaderno.listar()[0]["resumen"], resumen)
        self.assertEqual(cuaderno.referencias(proyecto=proyecto)[0]["resumen"], resumen)
        self.assertContains(cliente.get("/resoluciones/", {"q": "Regla falsa"}), resumen)
        self.assertContains(cliente.get(f"/resoluciones/proyectos/{proyecto}/"), resumen)
        with patch("frontend.web.calculadora.views_raices.regla_falsa", side_effect=AssertionError("recalculó")), patch(
            "frontend.web.calculadora.servicios_raices.muestrear", side_effect=AssertionError("muestreó")
        ):
            abierta = cliente.get(aviso["url"])
        self.assertEqual(abierta.context_data["resolucion_cuaderno"]["resumen"], resumen)
        self.assertEqual(abierta.context_data["resultado"]["xr"], doc["resultado"]["resultado"]["xr"])
        self.assertNotContains(abierta, "Garantía:")
        self.assertEqual(estado(), antes)

    def test_metodos_cerrados_tienen_identidad_propia_en_ambos_ordenes(self):
        cliente = Navegador()
        cuaderno = modulo_almacen.almacen()
        datos = datos_regla_falsa(funcion="x^2-3", a="1", b="2", precision="0.000001", max_iteraciones="3")
        for rutas in (("biseccion", "regla-falsa"), ("regla-falsa", "biseccion")):
            with self.subTest(rutas=rutas):
                ids = []
                for ruta in rutas:
                    url, _ = CASOS[ruta]
                    aviso = cliente.post(url, datos).context_data["resolucion_cuaderno"]
                    self.assertEqual(aviso["estado"], "guardada")
                    ids.append(aviso["id"])
                    repetida = cliente.post(url, datos).context_data["resolucion_cuaderno"]
                    self.assertEqual((repetida["estado"], repetida["id"]), ("existente", aviso["id"]))
                    resultado = cliente.get(aviso["url"]).context_data["resultado"]
                    clave, valor = ("c", 3 / 2) if ruta == "biseccion" else ("xr", 5 / 3)
                    self.assertAlmostEqual(resultado["iteraciones"][0][clave], valor)
                self.assertEqual(len(set(ids)), 2)
            cuaderno.eliminar([fila["id"] for fila in cuaderno.listar()])

    def test_regla_falsa_resume_el_xr_archivado_y_el_motivo_de_parada(self):
        cliente = Navegador()
        cuaderno = modulo_almacen.almacen()
        datos = datos_regla_falsa(funcion="x^2=2", a="1", b="2", precision="0,01%")
        for campos in (datos, datos | {"max_iteraciones": "1"}):
            respuesta = cliente.post(RUTA_REGLA_FALSA, campos).context_data
            _, texto = cuaderno.obtener(respuesta["resolucion_cuaderno"]["id"])
            doc = contrato.leer(texto)
            resultado = doc["resultado"]["resultado"]
            esperado = f"x ≈ {resultado['xr']:.10g}" if resultado["convergio"] else resultado["mensaje"]
            self.assertTrue(esperado)
            self.assertEqual(doc["resumen"], esperado)

    def test_todas_las_herramientas_registradas_tienen_caso(self):
        self.assertEqual(set(CASOS), set(registro.ADAPTADORES))

    def test_cada_herramienta_se_guarda_una_vez_y_se_reabre_identica(self):
        cliente, marcas = Navegador(), set()
        for ruta, (url, datos) in CASOS.items():
            with self.subTest(ruta=ruta):
                original = cliente.post(url, datos)
                aviso = original.context_data["resolucion_cuaderno"]
                self.assertEqual(aviso["estado"], "guardada", aviso)
                self.assertContains(original, 'id="resolucion-aviso"')
                # Recargar o volver atrás reenvía el mismo POST: no se anota dos veces.
                recarga = cliente.post(url, datos).context_data["resolucion_cuaderno"]
                self.assertEqual((recarga["estado"], recarga["id"], recarga["marca"]), ("existente", aviso["id"], aviso["marca"]))
                marcas.add(aviso["marca"])
                reabierta = cliente.get(aviso["url"].split("#")[0])
                self.assertEqual(reabierta.context_data["resolucion_cuaderno"]["estado"], "abierta")
                self.assertEqual(principal(reabierta.content.decode()), principal(original.content.decode()))
        self.assertEqual(len(modulo_almacen.almacen().listar()), len(CASOS))
        self.assertEqual(len(marcas), len(CASOS))  # cada alta tiene su propia identidad

    def test_reabrir_no_recalcula(self):
        cliente = Navegador()
        url, datos = CASOS["matriz-inversa"]
        aviso = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        with patch("frontend.web.calculadora.views.calcular_inversa_web", side_effect=AssertionError("recalculó")):
            respuesta = cliente.get(aviso["url"].split("#")[0])
        self.assertContains(respuesta, "A es invertible")

    def test_persiste_despues_de_reiniciar(self):
        url, datos = CASOS["determinantes"]
        aviso = Navegador().post(url, datos).context_data["resolucion_cuaderno"]
        self.reiniciar()
        cuaderno = Navegador().get("/resoluciones/")
        self.assertContains(cuaderno, aviso["nombre"])
        self.assertContains(cuaderno, "det(A) = 30")
        self.assertContains(Navegador().get(aviso["url"].split("#")[0]), "det(A) = 30")

    def test_documento_conserva_entrada_resultado_y_grafica(self):
        url, datos = CASOS["biseccion"]
        respuesta = Navegador().post(url, datos)
        _, texto = modulo_almacen.almacen().obtener(respuesta.context_data["resolucion_cuaderno"]["id"])
        doc = contrato.leer(texto)
        self.assertEqual(doc["entrada"]["funcion"], [datos["funcion"]])
        self.assertNotIn("csrfmiddlewaretoken", doc["entrada"])
        resultado = contrato.decodificar(doc["resultado"])["resultado"]
        self.assertEqual(resultado["c"], respuesta.context_data["resultado"]["c"])
        self.assertEqual(len(resultado["iteraciones"]), len(respuesta.context_data["resultado"]["iteraciones"]))
        self.assertEqual(doc["grafica"]["tipo"], "funcion")
        self.assertEqual(len(doc["grafica"]["x"]), 801)
        self.assertTrue(doc["resumen"].startswith("x ≈ "))
        self.assertEqual(doc["herramienta"]["id"], "metodos-cerrados")

    def test_presentacion_no_duplica(self):
        cliente = Navegador()
        url, datos = CASOS["reduccion-filas"]
        primera = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        otra_vista = cliente.post(url, {**datos, "mostrar": ["clasificacion"]}).context_data["resolucion_cuaderno"]
        self.assertEqual(otra_vista["id"], primera["id"])

    def test_expresiones_multiples_conservan_filas_y_errores_parciales(self):
        cliente = Navegador()
        url, datos = CASOS["operaciones-matrices"]
        aviso = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["nombre"], "Operaciones · A + B (+2)")
        _, texto = modulo_almacen.almacen().obtener(aviso["id"])
        filas = contrato.decodificar(contrato.leer(texto)["resultado"])["resultados"]
        self.assertEqual([f["expresion"] for f in filas], ["A + B", "A +", "A + B + C"])
        self.assertIsNone(filas[1]["resultado"])
        self.assertTrue(filas[1]["error"])
        self.assertEqual(filas[2]["resultado"]["matriz"], [["0", "7"], ["1", "2"], ["7", "-1"]])
        self.assertNotIn("nodo", filas[0])
        reabierta = cliente.get(aviso["url"].split("#")[0])
        self.assertTrue(reabierta.context_data["form"].errors)  # el error de la fila sigue junto a su campo
        # Una sola expresión sin errores también se anota (resultado único).
        sola = cliente.post(url, datos_simbolos("A+B", [
            {"nombre": "A", "tipo": "matriz", "valor": [[1, 2], [3, 4]]},
            {"nombre": "B", "tipo": "matriz", "valor": [[1, 0], [0, 1]]}])).context_data["resolucion_cuaderno"]
        self.assertEqual(sola["estado"], "guardada")

    def test_expresiones_en_lineas_de_un_campo(self):
        cliente = Navegador()
        url, _ = CASOS["operaciones-matrices"]
        original = cliente.post(url, datos_expresiones(("A + B\nA +; A + B + C",)))
        aviso = original.context_data["resolucion_cuaderno"]
        self.assertEqual((aviso["estado"], aviso["nombre"]), ("guardada", "Operaciones · A + B (+2)"))
        _, texto = modulo_almacen.almacen().obtener(aviso["id"])
        documento = contrato.leer(texto)
        self.assertEqual(documento["entrada"]["expresion"], ["A + B\nA +; A + B + C"])  # la entrada original, intacta
        filas = contrato.decodificar(documento["resultado"])["resultados"]
        self.assertEqual([bool(f["error"]) for f in filas], [False, True, False])
        reabierta = cliente.get(aviso["url"].split("#")[0])
        self.assertEqual(principal(reabierta.content.decode()), principal(original.content.decode()))

    def test_determinacion_nombra_la_expresion_agrupada_en_ambos_ordenes_y_al_reabrir(self):
        """u = Xv agrupa u, que está a la izquierda: el paso no puede decir «lado derecho» (coherente con el PDF)."""
        cliente = Navegador()
        url, _ = CASOS["operaciones-matrices"]
        original = cliente.post(url, datos_simbolos("u = Xv; Xv = u", [
            {"nombre": "X", "tipo": "matriz_desconocida", "filas": 2, "columnas": 2},
            {"nombre": "v", "tipo": "vector_simbolico", "filas": 2},
            {"nombre": "u", "tipo": "vector_lineal", "valor": ["2v1 - v2", "3v2"]},
        ]))
        aviso = original.context_data["resolucion_cuaderno"]
        self.reiniciar()
        with patch(EVALUADOR_OPERACIONES, side_effect=AssertionError("recalculó")):
            reabierta = cliente.get(f"{url}?resolucion={aviso['id']}")
        for respuesta in (original, reabierta):
            html = respuesta.content.decode()
            self.assertEqual([f["resultado"]["etiqueta"] for f in respuesta.context_data["resultados"]], ["u", "u"])
            self.assertEqual(html.count("Agrupar u por variables"), 2)
            self.assertNotIn("lado derecho", html)

    def test_igualdades_lineales_en_lote_conservan_mensajes_veredictos_y_pasos(self):
        cliente = Navegador()
        url, _ = CASOS["operaciones-matrices"]
        original = cliente.post(url, datos_simbolos("u = v; u = w; u - v = z; u +", [
            {"nombre": "u", "tipo": "vector_lineal", "valor": ["2", "-3", "1/2"]},
            {"nombre": "v", "tipo": "vector_lineal", "valor": ["2", "-3", "1/2"]},
            {"nombre": "w", "tipo": "vector_lineal", "valor": ["3", "-3", "1/2"]},
            {"nombre": "z", "tipo": "vector_lineal", "valor": ["0", "0", "0"]},
        ]))
        aviso = original.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        _, texto = modulo_almacen.almacen().obtener(aviso["id"])
        doc = contrato.leer(texto)
        self.assertEqual(doc["herramienta"]["esquema"], 2)
        guardadas = contrato.decodificar(doc["resultado"])["resultados"]
        self.reiniciar()
        with patch(EVALUADOR_OPERACIONES, side_effect=AssertionError("recalculó")):
            reabierta = cliente.get(f"{url}?resolucion={aviso['id']}")
        filas = reabierta.context_data["resultados"]
        self.assertEqual(filas, guardadas)
        self.assertEqual(len(filas), 4)
        self.assertTrue(filas[3]["error"])
        self.assertIsNone(filas[3]["resultado"])
        for fila, coincide, fragmentos in zip(filas, (True, False, True), (
            ("vector constante", "[2, -3, 1/2]"),
            ("constantes distintos", "[2, -3, 1/2]", "[3, -3, 1/2]"),
            ("vector cero",),
        )):
            resultado = fila["resultado"]
            self.assertIs(resultado["coincide"], coincide)
            self.assertEqual(resultado["veredicto"], "coincide" if coincide else "distinto")
            for fragmento in fragmentos:
                self.assertIn(fragmento, resultado["mensaje"])
            self.assertContains(original, resultado["mensaje"])
            self.assertContains(reabierta, resultado["mensaje"])
        pasos = filas[2]["resultado"]["izquierda"]["pasos"]
        self.assertEqual([paso["matriz"] for paso in pasos], [[["0"], ["0"], ["0"]]])
        self.assertEqual(principal(reabierta.content.decode()), principal(original.content.decode()))

    def test_recalcular_igualdad_constante_conserva_el_documento_del_esquema_uno(self):
        cliente = Navegador()
        cuaderno = modulo_almacen.almacen()
        ruta = "operaciones-matrices"
        url, _ = CASOS[ruta]
        campos = datos_simbolos("u=v", [
            {"nombre": nombre, "tipo": "vector_lineal", "valor": ["2"]} for nombre in ("u", "v")
        ])
        aviso = cliente.post(url, campos).context_data["resolucion_cuaderno"]
        antiguo = aviso["id"]
        _, texto = cuaderno.obtener(antiguo)
        doc = contrato.leer(texto)
        doc["herramienta"]["esquema"] = 1
        defectuoso = "Ambos lados representan la expresión lineal 0."
        resultado = contrato.decodificar(doc["resultado"])
        resultado["resultado"]["mensaje"] = defectuoso
        resultado["resultados"][0]["resultado"]["mensaje"] = defectuoso
        doc["resultado"] = contrato.codificar(resultado)
        huella = contrato.huella(doc["herramienta"]["id"], 1, doc["entrada"], ruta=ruta)
        historico = contrato.serializar(doc)
        with cuaderno.conexion() as db:
            db.execute("UPDATE resoluciones SET documento = ?, huella = ? WHERE id = ?", (historico, huella, antiguo))
        ejercicio = cuaderno.crear_ejercicio("Comparar vectores")
        cuaderno.anadir([antiguo], ejercicio)
        referencias = cuaderno.referencias(resoluciones=[antiguo])

        nueva = cliente.post(url, campos)
        aviso = nueva.context_data["resolucion_cuaderno"]
        self.assertEqual(aviso["estado"], "guardada")
        self.assertNotEqual(aviso["id"], antiguo)
        corregido = nueva.context_data["resultado"]
        self.assertIs(corregido["coincide"], True)
        self.assertIn("[2]", corregido["mensaje"])
        repetida = cliente.post(url, campos).context_data["resolucion_cuaderno"]
        self.assertEqual((repetida["estado"], repetida["id"]), ("existente", aviso["id"]))
        with patch(EVALUADOR_OPERACIONES, side_effect=AssertionError("recalculó")):
            abierta = cliente.get(f"{url}?resolucion={aviso['id']}")
            anterior = cliente.get(f"{url}?resolucion={antiguo}")
        self.assertEqual(abierta.context_data["resultado"], corregido)
        self.assertContains(abierta, corregido["mensaje"])
        self.assertEqual(anterior.context_data["resultado"], resultado["resultado"])
        self.assertContains(anterior, defectuoso)
        self.assertEqual(cuaderno.obtener(antiguo)[1], historico)
        self.assertTrue(referencias)
        self.assertEqual(cuaderno.referencias(resoluciones=[antiguo]), referencias)
        with cuaderno.conexion() as db:
            self.assertEqual(db.execute("SELECT huella FROM resoluciones WHERE id = ?", (antiguo,)).fetchone()[0], huella)

    def test_raices_anteriores_a_los_criterios_relativos_se_leen_como_absolutas(self):
        """Un documento del esquema 1 (sin «criterio») se muestra como se calculó, sin recalcular."""
        cliente = Navegador()
        url, datos = CASOS["regla-falsa"]
        aviso = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        _, texto = modulo_almacen.almacen().obtener(aviso["id"])
        documento = contrato.leer(texto)
        resultado = contrato.decodificar(documento["resultado"])
        for r in (resultado["resultado"], resultado["datos_raices"]["resultado"]):
            r.pop("criterio"), r.pop("valor_criterio")
        documento["resultado"], documento["herramienta"]["esquema"] = contrato.codificar(resultado), 1
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET documento = ?", (contrato.serializar(documento),))
        with patch("frontend.web.calculadora.views_raices.regla_falsa", side_effect=AssertionError("recalculó")):
            reabierta = cliente.get(aviso["url"].split("#")[0])
        self.assertEqual(reabierta.context_data["resolucion_cuaderno"]["estado"], "abierta")
        self.assertEqual(reabierta.context_data["resultado"]["criterio"], "absoluto")
        self.assertIn(modulo_almacen.almacen().listar()[0]["estado"], ("ok",))

    def test_resolucion_historica_de_raices_mantiene_cifras_y_no_deduplica_con_la_nueva(self):
        cliente = Navegador()
        url, datos = CASOS["biseccion"]
        vieja = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        _, texto = modulo_almacen.almacen().obtener(vieja["id"])
        historica = contrato.leer(texto)
        historica["herramienta"]["esquema"] = 2
        historica["resultado"]["resultado"]["c"] = 123.25
        historica["resultado"]["datos_raices"]["mathml"] = '<math xmlns="http://www.w3.org/1998/Math/MathML"><mn>12.34</mn></math>'
        huella = contrato.huella("metodos-cerrados", 2, historica["entrada"])
        original = contrato.serializar(historica)
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET huella = ?, documento = ?", (huella, original))
        with patch("frontend.web.calculadora.views_raices.biseccion", side_effect=AssertionError("recalculó")):
            abierta = cliente.get(vieja["url"].split("#")[0])
        self.assertContains(abierta, "Resultado histórico.")
        self.assertContains(abierta, "<mn>12.34</mn>")
        self.assertNotContains(abierta, "Garantía:")
        self.assertEqual(abierta.context_data["resultado"]["c"], 123.25)
        nueva = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        self.assertNotEqual(nueva["id"], vieja["id"])
        self.assertEqual(modulo_almacen.almacen().obtener(vieja["id"])[1], original)

    def test_tolerancia_porcentual_y_absoluta_no_se_confunden(self):
        cliente = Navegador()
        url, datos = CASOS["biseccion"]
        absoluta = cliente.post(url, datos | {"precision": "0.0001", "criterio": "absoluto"}).context_data
        porcentual = cliente.post(url, datos | {"precision": "0.01%", "criterio": "porcentual"}).context_data
        self.assertNotEqual(absoluta["resolucion_cuaderno"]["id"], porcentual["resolucion_cuaderno"]["id"])
        for contexto, criterio in ((absoluta, "absoluto"), (porcentual, "porcentual")):
            reabierta = cliente.get(contexto["resolucion_cuaderno"]["url"].split("#")[0]).context_data
            self.assertEqual(reabierta["resultado"]["criterio"], criterio)
            self.assertEqual(reabierta["datos_raices"]["tolerancia_original"], contexto["datos_raices"]["tolerancia_original"])

    def test_iterativo_incompatible_guarda_el_diagnostico_y_reabre_sin_iterar(self):
        cliente = Navegador()
        sistema = "x₁+x₂=1; x₁+x₂=1.000001"
        datos = {"tipo_entrada": "sistema", "sistema": sistema, "metodo": "comparar_iterativos",
                 "inicial_iterativo": "1 0", "tolerancia_iterativa": "0.01%"}
        enviado = cliente.post(RUTA_ITERATIVOS, datos).context_data
        aviso = enviado["resolucion_cuaderno"]
        texto = modulo_almacen.almacen().obtener(aviso["id"])[1]
        doc = contrato.leer(texto)
        self.assertEqual((doc["herramienta"]["esquema"], doc["resumen"]), (2, "Sistema incompatible"))
        self.assertEqual(doc["entrada"]["sistema"], [sistema])
        with patch("frontend.web.calculadora.views_iterativos.resolver_iterativos_web",
                   side_effect=AssertionError("recalculó")):
            abierta = cliente.get(aviso["url"].split("#")[0])
        self.assertEqual(abierta.context_data["iterativos"], contrato.decodificar(contrato.codificar(enviado["iterativos"])))
        self.assertEqual(abierta.context_data["datos_iterativos"]["sistema_original"], sistema)
        self.assertContains(abierta, "El cálculo se detuvo antes de iterar.")
        self.assertNotContains(abierta, "data-iteracion=")
        self.assertEqual(modulo_almacen.almacen().obtener(aviso["id"])[1], texto)

    def test_iterativo_historico_conserva_su_resultado_y_permanece_separado_del_nuevo(self):
        cliente = Navegador()
        url, datos = CASOS["metodos-iterativos"]
        aviso = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        historica = contrato.leer(modulo_almacen.almacen().obtener(aviso["id"])[1])
        historica["herramienta"]["esquema"] = 1
        historica["resumen"] = "Jacobi converge en el cálculo histórico"
        resultado = contrato.decodificar(historica["resultado"])
        for r in (resultado["iterativos"], resultado["datos_iterativos"]["resultado"]):
            for clave in ("clasificacion", "rango_a", "rango_aumentada", "ecuaciones_normalizadas"):
                del r[clave]
            r["titulo"] = historica["resumen"]
            r["metodos"][0]["final"]["x"] = (7.25, 8.5)
            r["metodos"][0].pop("solucion_verificada")
        historica["resultado"] = contrato.codificar(resultado)
        original = contrato.serializar(historica)
        huella = contrato.huella("metodos-iterativos", 1, historica["entrada"])
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET huella = ?, documento = ?", (huella, original))
        with patch("frontend.web.calculadora.views_iterativos.resolver_iterativos_web",
                   side_effect=AssertionError("recalculó")):
            abierta = cliente.get(aviso["url"].split("#")[0])
        self.assertContains(abierta, "Cálculo histórico.")
        self.assertContains(abierta, historica["resumen"])
        r = abierta.context_data["datos_iterativos"]["resultado"]
        self.assertTrue(r["clasificacion_historica"])
        self.assertNotIn("clasificacion", r)
        self.assertEqual(r["metodos"][0]["final"]["x"], [7.25, 8.5])
        lista = cliente.get("/resoluciones/")
        self.assertContains(lista, "Cálculo histórico con compatibilidad sin verificar")
        self.assertNotContains(lista, historica["resumen"])
        nueva = cliente.post(url, datos).context_data["resolucion_cuaderno"]
        self.assertNotEqual(nueva["id"], aviso["id"])
        self.assertEqual(modulo_almacen.almacen().obtener(aviso["id"])[1], original)

    def test_entrada_invalida_no_se_guarda(self):
        respuesta = Navegador().post("/romanos/conversion/", {"direccion": "decimal_a_romano", "numero": "abc"})
        self.assertIsNone(respuesta.context_data["resolucion_cuaderno"])
        self.assertEqual(modulo_almacen.almacen().listar(), [])

    def test_cuaderno_no_disponible_no_impide_ver_el_resultado(self):
        url, datos = CASOS["conversion-romanos"]
        with patch.object(Almacen, "guardar", side_effect=AlmacenNoDisponible("database is locked")):
            respuesta = Navegador().post(url, datos)
        self.assertContains(respuesta, "MCMLXIII")
        self.assertEqual(respuesta.context_data["resolucion_cuaderno"]["estado"], "no_guardada")
        self.assertContains(respuesta, "no se guardó")

    def test_registro_danado_esquema_antiguo_e_inexistente(self):
        cliente = Navegador()
        url, datos = CASOS["matriz-inversa"]
        identificador = cliente.post(url, datos).context_data["resolucion_cuaderno"]["id"]
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET documento = json_set(documento, '$.herramienta.esquema', 0)")
        antigua = cliente.get(f"{url}?resolucion={identificador}")
        self.assertEqual(antigua.context_data["resolucion_cuaderno"]["estado"], "antiguo")
        self.assertIsNone(antigua.context_data["resultado"])
        self.assertEqual(antigua.context_data["form"].data["celda_A_1_0"], "3")  # los datos siguen cargados
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET documento = '{roto'")
        danada = cliente.get(f"{url}?resolucion={identificador}")
        self.assertEqual(danada.status_code, 200)
        self.assertEqual(danada.context_data["resolucion_cuaderno"]["estado"], "danado")
        self.assertContains(cliente.get("/resoluciones/"), "el registro está dañado")
        for valor in ("999", "x"):
            self.assertEqual(cliente.get(f"{url}?resolucion={valor}").context_data["resolucion_cuaderno"]["estado"], "inexistente")

    def test_otra_herramienta_no_abre_la_resolucion(self):
        cliente = Navegador()
        url, datos = CASOS["biseccion"]
        identificador = cliente.post(url, datos).context_data["resolucion_cuaderno"]["id"]
        respuesta = cliente.get(f"{RUTA_REGLA_FALSA}?resolucion={identificador}")
        self.assertEqual(respuesta.context_data["resolucion_cuaderno"]["estado"], "otra_ruta")
        self.assertIsNone(respuesta.context_data["resultado"])


class CuadernoTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Navegador()
        self.ids = {ruta: self.cliente.post(url, datos).context_data["resolucion_cuaderno"]["id"]
                    for ruta, (url, datos) in CASOS.items()}

    def accion(self, **datos):
        return self.cliente.post("/resoluciones/", datos, follow=True)

    def test_cuaderno_en_blanco(self):
        modulo_almacen.almacen().eliminar(list(self.ids.values()))
        respuesta = self.cliente.get("/resoluciones/")
        self.assertContains(respuesta, "Tu cuaderno está en blanco")
        self.assertContains(respuesta, 'href="/matrices/determinantes/"')

    def test_agrupar_desde_el_cuaderno_y_desde_la_herramienta(self):
        respuesta = self.accion(accion="anadir", ids=elegidas(self.ids["determinantes"], self.ids["matriz-inversa"]),
                                ejercicio="nuevo", nombre_ejercicio="Tarea 3 · matriz A")
        self.assertContains(respuesta, "Añadiste 2 resoluciones a «Tarea 3 · matriz A».")
        ejercicio = modulo_almacen.almacen().ejercicios()[0]["id"]
        # Desde el aviso de la herramienta: vuelve a la resolución, que dice dónde quedó (no «Desde tu cuaderno»).
        respuesta = self.cliente.post("/resoluciones/", {
            "accion": "anadir", "ids": elegidas(self.ids["ecuaciones-matriciales"]), "ejercicio": un_ejercicio(ejercicio),
            "volver_a": "herramienta"})
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta["Location"].startswith(
            f"/matrices/ecuaciones/?resolucion={self.ids['ecuaciones-matriciales']}&tras=anadida"))
        reabierta = self.cliente.get(respuesta["Location"].split("#")[0])
        aviso = reabierta.context_data["resolucion_cuaderno"]
        self.assertEqual((aviso["estado"], aviso["ubicaciones"][0]["nombre"]), ("anadida", "Tarea 3 · matriz A"))
        self.assertNotContains(reabierta, "Desde tu cuaderno")
        hoja = self.cliente.get("/resoluciones/").content.decode()
        seccion = hoja[hoja.index(f'id="ejercicio-{ejercicio}"'):hoja.index('id="sueltas-titulo"')]
        self.assertEqual(seccion.count('class="hoja-entrada"'), 3)
        # Sin nombre, el ejercicio se numera; desvincular devuelve la resolución a «Sueltas».
        self.accion(accion="anadir", ids=elegidas(self.ids["secante"]), ejercicio="nuevo", nombre_ejercicio="  ")
        self.assertEqual(modulo_almacen.almacen().ejercicios()[-1]["nombre"], "Ejercicio 2")
        referencia = modulo_almacen.almacen().referencias(resoluciones=[self.ids["secante"]])[0]["ref"]
        self.assertContains(self.accion(accion="desvincular", ref=lugar(referencia), ids=elegidas(self.ids["secante"])), "sigue en el cuaderno")
        self.assertEqual(modulo_almacen.almacen().referencias(resoluciones=[self.ids["secante"]]), [])

    def test_buscar_y_filtrar(self):
        self.accion(accion="anadir", ids=elegidas(self.ids["biseccion"]), ejercicio="nuevo", nombre_ejercicio="Raíces de la práctica")
        def resultados(**filtros):
            contexto = self.cliente.get("/resoluciones/", filtros).context_data
            return {fila["id"] for fila in contexto["coincidencias"]}

        self.assertEqual(resultados(q="mcmlxiii"), {self.ids["conversion-romanos"]})  # por el resultado
        self.assertEqual(resultados(q="RAICES practica"), {self.ids["biseccion"]})  # por el ejercicio, sin tildes
        self.assertEqual(resultados(herramienta="metodos-abiertos"), {self.ids["newton-raphson"], self.ids["secante"]})
        self.assertEqual(len(resultados(desde="2000-01-01", hasta="2999-12-31")), len(CASOS))
        self.assertEqual(resultados(q="tarea inexistente"), set())
        self.assertEqual(resultados(hasta="2000-01-01"), set())
        vacio = self.cliente.get("/resoluciones/", {"q": "zzz"})
        self.assertContains(vacio, "Nada coincide con esos filtros.")

    def test_renombrar(self):
        respuesta = self.accion(accion="renombrar", ids=elegidas(self.ids["determinantes"]), nombre="  det de la tarea  ")
        self.assertContains(respuesta, "det de la tarea")
        self.assertContains(self.accion(accion="renombrar", ids=elegidas(self.ids["determinantes"]), nombre=" "),
                            "Escribe un nombre")

    def test_eliminar_pide_confirmacion(self):
        objetivo = self.ids["conversion-bases"]
        confirmacion = self.cliente.post("/resoluciones/", {"accion": "eliminar", "ids": elegidas(objetivo)})
        self.assertContains(confirmacion, "¿Eliminar esta resolución del cuaderno?")
        self.assertEqual(len(modulo_almacen.almacen().listar()), len(CASOS))
        hecho = self.accion(accion="eliminar_confirmado", ids=elegidas(objetivo))
        self.assertContains(hecho, "Eliminaste 1 resolución del cuaderno.")
        self.assertNotIn(objetivo, {f["id"] for f in modulo_almacen.almacen().listar()})
        self.assertContains(self.accion(accion="eliminar"), "Primero marca al menos una resolución.")

    def test_las_acciones_conservan_los_filtros(self):
        respuesta = self.cliente.post("/resoluciones/", {
            "accion": "renombrar", "ids": elegidas(self.ids["secante"]), "nombre": "Secante",
            "filtros": QueryDict("q=x&herramienta=metodos-abiertos&malicioso=1").urlencode()})
        self.assertEqual(respuesta["Location"].split("#")[0],
                         "/resoluciones/?q=x&herramienta=metodos-abiertos&hecho=renombrada")

    def test_los_resumenes_de_la_hoja_se_escriben_como_en_su_herramienta(self):
        """Cálculo, ED y AV archivan la notación del motor; el cuaderno la presenta como su hoja."""
        archivados = {f["ruta"]: f["resumen"] for f in modulo_almacen.almacen().listar()}
        self.assertEqual(archivados["gradiente-direccional"],
                         "Gradiente en el punto = (0, 0) • Gradiente = (2 x, −2 y)")
        hoja = self.cliente.get("/resoluciones/").content.decode()
        self.assertIn('<p class="hoja-respuesta">Gradiente en el punto = (0, 0) • Gradiente = (2x, −2y)</p>', hoja)
        # El álgebra lineal y los demás conservan su texto tal cual.
        self.assertIn(f'<p class="hoja-respuesta">{archivados["conversion-bases"]}</p>', hoja)

    def test_cuaderno_no_disponible(self):
        with patch.object(Almacen, "listar", side_effect=AlmacenNoDisponible("database is locked")):
            respuesta = self.cliente.get("/resoluciones/")
        self.assertEqual(respuesta.status_code, 503)
        self.assertContains(respuesta, "Tus resoluciones anteriores siguen a salvo", status_code=503)


class MigracionTests(TestCase):
    """Un cuaderno v1 o v2 pasa a v3 sin perder nada, con respaldo; una migración fallida no deja nada a medias."""

    def setUp(self):
        self.carpeta = Path(self.enterContext(TemporaryDirectory(ignore_cleanup_errors=True)))
        self.archivo = self.carpeta / "resoluciones.sqlite3"
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.executescript(modulo_almacen.MIGRACIONES[1])
            db.execute("PRAGMA user_version = 1")
            db.execute("INSERT INTO ejercicios (nombre, creado) VALUES ('Tarea 3', '2026-11-27T10:00:00-06:00')")
            for i, ejercicio in ((1, 1), (2, 1), (3, None)):
                db.execute("INSERT INTO resoluciones (huella, ruta, herramienta, nombre, ejercicio, creado, usado, documento)"
                           " VALUES (?, 'matriz-inversa', 'matriz-inversa', ?, ?, '2026-11-27T10:00:00-06:00',"
                           " '2026-11-27T10:00:00-06:00', ?)", (f"h{i}", f"R{i}", ejercicio, f'{{"n": {i}}}'))

    def version(self, archivo=None):
        with closing(sqlite3.connect(archivo or self.archivo)) as db:
            return db.execute("PRAGMA user_version").fetchone()[0]

    def test_v1_a_v3_conserva_todo_y_deja_respaldo(self):
        cuaderno = Almacen(self.archivo)
        self.assertEqual([f["nombre"] for f in sorted(cuaderno.listar(), key=lambda f: f["id"])], ["R1", "R2", "R3"])
        self.assertEqual(sorted((r["id"], r["ejercicio"]) for r in cuaderno.referencias()), [(1, 1), (2, 1)])
        ejercicio, = cuaderno.ejercicios()
        self.assertEqual((ejercicio["nombre"], ejercicio["proyecto"], ejercicio["incluir"]), ("Tarea 3", None, 1))
        self.assertEqual(cuaderno.proyectos(), [])
        self.assertEqual(self.version(), modulo_almacen.VERSION_BASE)
        respaldo = self.archivo.with_name("resoluciones.v1-respaldo.sqlite3")
        self.assertEqual(self.version(respaldo), 1)
        with closing(sqlite3.connect(respaldo)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM resoluciones").fetchone()[0], 3)

    def preparar_v2(self):
        """Un cuaderno v2 con proyecto, sección, ejercicio activo, una resolución excluida y otra suelta."""
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.executescript(f"BEGIN; {modulo_almacen.MIGRACIONES[2]} PRAGMA user_version = 2; COMMIT;")
            db.executescript("""
                INSERT INTO proyectos (id, nombre, objetivo, creado) VALUES (1, 'Práctica', 64, '2026-11-27T10:00:00-06:00');
                INSERT INTO secciones (id, proyecto, titulo, posicion) VALUES (1, 1, 'Matrices', 1);
                UPDATE ejercicios SET proyecto = 1, seccion = 1, numero = '20' WHERE id = 1;
                UPDATE resoluciones SET posicion = 2, incluir = 0 WHERE id = 1;
                UPDATE resoluciones SET posicion = 1 WHERE id = 2;
                INSERT INTO ajustes VALUES ('activo_proyecto', '1'), ('activo_ejercicio', '1');""")
        with closing(sqlite3.connect(self.archivo)) as db:
            return dict(db.execute("SELECT id, documento FROM resoluciones")), dict(db.execute("SELECT id, huella FROM resoluciones"))

    def test_v2_a_v3_separa_la_organizacion_del_documento(self):
        documentos, huellas = self.preparar_v2()
        cuaderno = Almacen(self.archivo)
        self.assertEqual(cuaderno.activo(), (1, 1))  # el proyecto sigue activo, con su ejercicio
        self.assertEqual(sorted((r["id"], r["ejercicio"], r["posicion"], r["incluir"]) for r in cuaderno.referencias()),
                         [(1, 1, 2, 0), (2, 1, 1, 1)])  # orden y exclusión conservados
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(dict(db.execute("SELECT id, documento FROM resoluciones")), documentos)  # intactos
            self.assertEqual(dict(db.execute("SELECT id, huella FROM resoluciones")), huellas)
            columnas = {fila[1] for fila in db.execute("PRAGMA table_info(resoluciones)")}
            self.assertFalse(columnas & {"ejercicio", "posicion", "incluir"})
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT clave FROM ajustes").fetchall(), [("activo_proyecto",)])
        self.assertEqual(self.version(self.archivo.with_name("resoluciones.v2-respaldo.sqlite3")), 2)
        # Reabrir con otro proceso no repite la migración ni pierde nada.
        self.assertEqual(len(Almacen(self.archivo).referencias()), 2)

    def test_migracion_fallida_no_deja_el_cuaderno_a_medias(self):
        with patch.dict(modulo_almacen.MIGRACIONES, {2: "ALTER TABLE ejercicios ADD COLUMN numero TEXT; SELECT * FROM no_existe;"}):
            with self.assertRaises(AlmacenNoDisponible):
                Almacen(self.archivo).listar()
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            columnas = {fila[1] for fila in db.execute("PRAGMA table_info(ejercicios)")}
            self.assertNotIn("numero", columnas)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM resoluciones").fetchone()[0], 3)
        self.assertEqual(len(Almacen(self.archivo).listar()), 3)  # y la migración real sigue funcionando

    def test_migracion_v3_fallida_conserva_la_v2_integra(self):
        documentos, _ = self.preparar_v2()
        rota = modulo_almacen.MIGRACIONES[3].replace("DROP TABLE resoluciones;", "DROP TABLE resoluciones; SELECT * FROM no_existe;")
        with patch.dict(modulo_almacen.MIGRACIONES, {3: rota}):
            with self.assertRaises(AlmacenNoDisponible):
                Almacen(self.archivo).listar()
        self.assertEqual(self.version(), 2)
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(dict(db.execute("SELECT id, documento FROM resoluciones")), documentos)
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE name IN ('referencias', 'resoluciones_v3')").fetchall(), [])
            self.assertEqual(db.execute("SELECT incluir FROM resoluciones WHERE id = 1").fetchone()[0], 0)
        self.assertEqual(len(Almacen(self.archivo).referencias()), 2)


class SeleccionTests(SimpleTestCase):
    """Números y rangos de Organizar: nada se ignora en silencio."""
    EJERCICIOS = [{"id": n, "numero": str(n)} for n in range(1, 65)]

    def elegir(self, texto, ejercicios=None):
        return organizacion.seleccionar(texto, ejercicios or self.EJERCICIOS)

    def test_numeros_rangos_y_combinaciones(self):
        self.assertEqual(self.elegir("4")["ids"], [4])
        self.assertEqual(self.elegir("3-22")["cuenta"], 20)
        self.assertEqual(self.elegir("1-19")["cuenta"], 19)
        combinada = self.elegir("20-29, 35, 40-44")
        self.assertEqual(combinada["ids"], [*range(20, 30), 35, *range(40, 45)])
        self.assertEqual((combinada["errores"], combinada["avisos"]), ([], []))
        self.assertEqual(self.elegir("3 – 5; 7")["ids"], [3, 4, 5, 7])  # guion largo, espacios y punto y coma
        self.assertEqual(self.elegir("5, 5, 3-6")["ids"], [3, 4, 5, 6])  # sin duplicados, en el orden del documento

    def test_entradas_invalidas_y_ambiguas(self):
        self.assertEqual(self.elegir("22-3")["errores"], ["El rango 22-3 está al revés: escribe 3-22."])
        self.assertEqual(self.elegir("99")["errores"], ["No hay ningún ejercicio 99 en este proyecto."])
        self.assertTrue(self.elegir("5-")["errores"])
        self.assertTrue(self.elegir("1--3")["errores"])
        self.assertEqual(self.elegir("70-80")["errores"], ["No hay ejercicios entre el 70 y el 80."])
        self.assertEqual(self.elegir("60-70")["avisos"], ["En 60-70 no existen: 65-70."])
        self.assertEqual(self.elegir("x" * 600)["errores"], ["La selección es demasiado larga."])
        propios = [{"id": 1, "numero": "3"}, {"id": 2, "numero": "3a"}, {"id": 3, "numero": "4.1"}, {"id": 4, "numero": "4.10"},
                   {"id": 5, "numero": "5"}, {"id": 6, "numero": "5"}, {"id": 7, "numero": "1-2"}, {"id": 8, "numero": None}]
        self.assertEqual(self.elegir("3-4.1", propios)["ids"], [1, 2, 3])  # orden natural: 3 < 3a < 4.1 < 4.10
        self.assertEqual(self.elegir("3A", propios)["ids"], [2])  # sin distinguir mayúsculas
        repetido = self.elegir("5", propios)
        self.assertEqual((repetido["ids"], len(repetido["avisos"])), ([5, 6], 1))
        literal = self.elegir("1-2", propios)
        self.assertEqual((literal["ids"], len(literal["avisos"])), ([7], 1))  # número literal, avisado

    def test_numeros_para_preparar(self):
        self.assertEqual(organizacion.numeros_para_preparar("1-3, 7a, 3")[0], ["1", "2", "3", "7a"])
        self.assertEqual(len(organizacion.numeros_para_preparar("1-64")[0]), 64)
        for texto in ("5-1", "1-300", "", "a-b"):
            self.assertTrue(organizacion.numeros_para_preparar(texto)[1], texto)


class ProyectosTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Navegador()
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Práctica de matrices",
                                              "objetivo": "64"})
        self.cuaderno = modulo_almacen.almacen()
        self.proyecto = self.cuaderno.proyectos()[0]["id"]
        self.url = f"/resoluciones/proyectos/{self.proyecto}/"

    def accion(self, **datos):
        return self.cliente.post(self.url, datos, follow=True)

    def numeros(self, proyecto=None):
        return [e["numero"] for e in self.cuaderno.ejercicios(proyecto or self.proyecto)]

    def preparar(self, numeros, **extra):
        return self.accion(accion="crear_ejercicios", proyecto=un_proyecto(self.proyecto), numeros=numeros, **extra)

    def lote(self, numeros, operacion, **extra):
        """Los dos pasos de Organizar sin JavaScript: la vista previa y, con los ejercicios que mostró, aplicarla."""
        datos = {"accion": "lote", "proyecto": un_proyecto(self.proyecto), "numeros": numeros, "operacion": operacion} | extra
        previa = self.accion(**datos)
        vistos = re.search(r'name="vistos" value="([^"]+)"', previa.content.decode())[1]
        return previa, self.accion(**datos, confirmado="1", vistos=vistos, **{"confirmado_eliminar": "1"} if operacion == "eliminar" else {})

    def ejercicio(self, numero, proyecto=None):
        return next(e["id"] for e in self.cuaderno.ejercicios(proyecto or self.proyecto) if e["numero"] == numero)

    def resolver(self, ruta, ejercicio):
        url, datos = CASOS[ruta]
        identificador = self.cliente.post(url, datos).context_data["resolucion_cuaderno"]["id"]
        self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": elegidas(identificador), "ejercicio": un_ejercicio(ejercicio)})
        return identificador

    def documento(self):
        return [e["numero"] for g in self.cliente.get(self.url).context_data["indice"] for e in g["ejercicios"]]

    def test_orden_natural_de_los_numeros(self):
        numeros = ["10", "2", "3b", "1.10", "3a", None, "1.2", "1"]
        self.assertEqual(sorted(numeros, key=modulo_almacen.clave_numero), ["1", "1.2", "1.10", "2", "3a", "3b", "10", None])

    def test_crear_proyecto_lo_activa_y_prepara_64_ejercicios(self):
        self.assertEqual(self.cuaderno.activo(), (self.proyecto, None))
        self.assertContains(self.preparar("1-60"), "Creaste 60 ejercicios.")
        self.preparar("55-64")  # sin repetir
        self.assertEqual(self.numeros(), [str(n) for n in range(1, 65)])
        self.assertContains(self.preparar("1-900"), "Prepara hasta 200 ejercicios de una vez.")
        self.assertContains(self.preparar("5"), "Esos números ya existían")
        contexto = self.cliente.get(self.url).context_data
        self.assertEqual(contexto["progreso"], {"resueltos": 0, "total": 64, "creados": 64, "objetivo": 64,
                                                "porcentaje": 0, "pendientes_por_crear": 0})

    def test_crear_proyecto_sencillo_sin_secciones(self):
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Tres ejercicios"})
        tres = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Tres ejercicios")
        self.cliente.post(f"/resoluciones/proyectos/{tres}/", {"accion": "crear_ejercicios", "proyecto": un_proyecto(tres), "numeros": "1-3"})
        self.assertEqual((self.numeros(tres), self.cuaderno.secciones(tres)), (["1", "2", "3"], []))
        pagina = self.cliente.get(f"/resoluciones/proyectos/{tres}/").content.decode()
        self.assertNotIn('class="proyecto-seccion-cabecera"', pagina)  # sin secciones no hay cabecera «Sin sección»
        # El título de una sección nueva se oculta (CSS :has) salvo con «Sección nueva…» elegida.
        self.assertIn('class="cuaderno-filtro destino-seccion-nueva"', pagina)

    def test_preparar_varios_dentro_de_una_seccion_existente_o_nueva(self):
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Guía 1")
        guia = self.cuaderno.secciones(self.proyecto)[0]["id"]
        self.preparar("1-3", seccion=una_seccion(guia))
        self.preparar("4-5, 5a", seccion="nueva", nueva_seccion="Guía 2")
        secciones = {s["titulo"]: s["id"] for s in self.cuaderno.secciones(self.proyecto)}
        por_seccion = {}
        for e in self.cuaderno.ejercicios(self.proyecto):
            por_seccion.setdefault(e["seccion"], []).append(e["numero"])
        self.assertEqual(por_seccion, {secciones["Guía 1"]: ["1", "2", "3"], secciones["Guía 2"]: ["4", "5", "5a"]})
        self.assertEqual(self.cliente.get(self.url, {"preparar": guia}).context_data["preparar_en"], guia)

    def test_numeros_titulos_enunciados_y_orden(self):
        for numero, titulo in (("3", "Tercero"), ("1", ""), ("10", "Décimo"), ("2", "Segundo")):
            self.accion(accion="crear_ejercicio", proyecto=un_proyecto(self.proyecto), numero=numero, nombre=titulo)
        self.assertEqual(self.numeros(), ["3", "1", "10", "2"])
        self.assertContains(self.accion(accion="ordenar", proyecto=un_proyecto(self.proyecto)), "Ordenaste los ejercicios por número.")
        self.assertEqual(self.numeros(), ["1", "2", "3", "10"])
        tercero = self.ejercicio("3")
        self.accion(op=f"mover:ejercicios:{un_ejercicio(tercero)}:-1", lista=un_lugar(self.proyecto))
        self.assertEqual(self.numeros(), ["1", "3", "2", "10"])
        self.accion(accion="editar_ejercicio", id=un_ejercicio(tercero), numero="3", nombre="Inversa de A",
                    enunciado="Calcula A⁻¹ y comprueba AA⁻¹ = I.")
        ejercicio = next(e for e in self.cuaderno.ejercicios(self.proyecto) if e["id"] == tercero)
        self.assertEqual((ejercicio["nombre"], ejercicio["enunciado"]), ("Inversa de A", "Calcula A⁻¹ y comprueba AA⁻¹ = I."))
        pagina = self.cliente.get(self.url)
        self.assertContains(pagina, "Calcula A⁻¹ y comprueba AA⁻¹ = I.")
        self.assertContains(pagina, "Inversa de A")

    def test_reordenar_lejos_por_posicion_o_arrastre(self):
        self.preparar("1-64")
        # Posición directa desde Editar: el 60 pasa a ser el tercero.
        self.accion(accion="editar_ejercicio", id=un_ejercicio(self.ejercicio("60")), numero="60", nombre="", posicion="3", posicion_actual="60", lista=un_lugar(self.proyecto))
        self.assertEqual(self.numeros()[:4], ["1", "2", "60", "3"])
        # Arrastrar: soltar antes o después de un ejercicio, también lejano.
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("1")), despues=un_ejercicio(self.ejercicio("64")), seccion=un_lugar(self.proyecto), lista=un_lugar(self.proyecto))
        self.assertEqual(self.numeros()[-2:], ["64", "1"])
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("1")), antes=un_ejercicio(self.ejercicio("2")), seccion=un_lugar(self.proyecto), lista=un_lugar(self.proyecto))
        self.assertEqual(self.documento()[:3], ["1", "2", "60"])  # el borrador sigue el mismo orden
        # Con un filtro activo, «antes de X» es antes de X en el orden completo (los ocultos no se mueven).
        self.resolver("conversion-romanos", self.ejercicio("10"))
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("50")), antes=un_ejercicio(self.ejercicio("10")), seccion=un_lugar(self.proyecto), lista=un_lugar(self.proyecto))
        self.assertEqual(self.numeros()[8:12], ["8", "9", "50", "10"])
        # No se arrastra a otro proyecto ni junto a un ejercicio inexistente.
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Otra"})
        otra = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Otra")
        ajeno = self.cuaderno.crear_ejercicio("Ajeno", proyecto=otra)
        antes = self.numeros()
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("5")), antes=un_ejercicio(ajeno), seccion=un_lugar(self.proyecto), lista=un_lugar(self.proyecto))
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("5")), antes="99999:x", seccion=un_lugar(self.proyecto), lista=un_lugar(self.proyecto))
        self.assertEqual(self.numeros(), antes)

    def test_cambiar_de_seccion_arrastrando_conserva_ejercicio_y_resoluciones(self):
        self.preparar("1-4")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Matrices")
        seccion = self.cuaderno.secciones(self.proyecto)[0]["id"]
        resolucion = self.resolver("matriz-inversa", self.ejercicio("2"))
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("2")), seccion=un_lugar(self.proyecto, seccion), lista=un_lugar(self.proyecto))  # sección vacía
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("3")), despues=un_ejercicio(self.ejercicio("2")), seccion=un_lugar(self.proyecto, seccion), lista=un_lugar(self.proyecto))
        grupos = self.cliente.get(self.url).context_data["grupos"]
        self.assertEqual([[e["numero"] for e in g["ejercicios"]] for g in grupos], [["1", "4"], ["2", "3"]])
        self.assertEqual([r["id"] for r in grupos[1]["ejercicios"][0]["resoluciones"]], [resolucion])
        # Las secciones también se reordenan.
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Raíces")
        raices = next(s["id"] for s in self.cuaderno.secciones(self.proyecto) if s["titulo"] == "Raíces")
        self.accion(accion="colocar", tabla="secciones", id=una_seccion(raices), antes=una_seccion(seccion))
        self.assertEqual([s["titulo"] for s in self.cuaderno.secciones(self.proyecto)], ["Raíces", "Matrices"])

    def test_organizar_por_rangos_en_una_operacion(self):
        self.preparar("1-64")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Sistemas")
        sistemas = self.cuaderno.secciones(self.proyecto)[0]["id"]
        # Sin confirmar (sin JavaScript): primero la vista previa, sin cambiar nada.
        previa = self.accion(accion="lote", proyecto=un_proyecto(self.proyecto), numeros="3-22", operacion="mover",
                             destino_mover=un_lugar(self.proyecto, sistemas))
        self.assertEqual(len(previa.context_data["lote"]["elegidos"]), 20)
        self.assertContains(previa, "Aplicar a 20 ejercicios")
        self.assertFalse(any(e["seccion"] for e in self.cuaderno.ejercicios(self.proyecto)))
        _, hecho = self.lote("3-22", "mover", destino_mover=un_lugar(self.proyecto, sistemas))
        self.assertContains(hecho, "Moviste 20 ejercicios a «Práctica de matrices › Sistemas».")
        self.assertEqual([e["numero"] for e in self.cuaderno.ejercicios(self.proyecto) if e["seccion"] == sistemas],
                         [str(n) for n in range(3, 23)])
        # Combinada, a una sección nueva, sumando ejercicios marcados en la lista.
        self.lote("20-29, 35, 40-44", "mover", destino_mover=f"{un_lugar(self.proyecto)}nueva", nueva_seccion="Raíces",
                  sel=[un_ejercicio(self.ejercicio("60"))])
        raices = next(s["id"] for s in self.cuaderno.secciones(self.proyecto) if s["titulo"] == "Raíces")
        self.assertEqual(sorted(int(e["numero"]) for e in self.cuaderno.ejercicios(self.proyecto) if e["seccion"] == raices),
                         [*range(20, 30), 35, *range(40, 45), 60])
        # Excluir e incluir del documento por lote.
        self.lote("1-2", "excluir")
        self.assertNotIn("1", self.documento())
        self.lote("1", "incluir")
        self.assertIn("1", self.documento())

    def test_lote_rechaza_lo_que_no_entiende_y_eliminar_siempre_confirma(self):
        self.preparar("1-10")
        for datos in ({"numeros": "22-3"}, {"numeros": "4, 99"}, {"numeros": ""}, {"numeros": "1", "operacion": "otra"}):
            respuesta = self.accion(**{"accion": "lote", "proyecto": un_proyecto(self.proyecto), "operacion": "excluir",
                                       "confirmado": "1"} | datos)
            self.assertTrue(respuesta.context_data["lote"]["errores"], datos)
            self.assertNotContains(respuesta, "Aplicar a")
        self.assertEqual(len(self.documento()), 10)  # nada cambió
        resolucion = self.resolver("determinantes", self.ejercicio("2"))
        previa = self.accion(accion="lote", proyecto=un_proyecto(self.proyecto), numeros="1-3", operacion="eliminar", confirmado="1")
        self.assertContains(previa, "Eliminar 3 ejercicios")
        self.assertEqual(len(self.numeros()), 10)
        self.lote("1-3", "eliminar")
        self.assertEqual(self.numeros(), [str(n) for n in range(4, 11)])
        self.assertIn(resolucion, {f["id"] for f in self.cuaderno.listar()})  # la resolución sigue en el cuaderno
        # Otro proyecto y quitar del proyecto.
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Otra"})
        otra = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Otra")
        self.lote("4-5", "mover", destino_mover=un_lugar(otra))
        self.assertEqual(self.numeros(otra), ["4", "5"])
        # Un destino que ya no existe no se adivina: se informa y nada cambia.
        for valor in (f"{un_lugar(otra)}999:x", "p:999:x:s:"):
            self.assertContains(self.accion(accion="lote", proyecto=un_proyecto(self.proyecto), numeros="6", operacion="mover",
                                            destino_mover=valor, confirmado="1"), "No cambió nada")
        for valor in ("p::s:", "x"):
            self.assertTrue(self.accion(accion="lote", proyecto=un_proyecto(self.proyecto), numeros="6", operacion="mover",
                                        destino_mover=valor, confirmado="1").context_data["lote"]["errores"], valor)
        self.assertIn("6", self.numeros())
        self.lote("6", "independiente")
        self.assertEqual([e["numero"] for e in self.cuaderno.ejercicios(None)], ["6"])
        # La vista previa en vivo usa el mismo analizador.
        previa = self.cliente.get(f"{self.url}seleccion/", {"numeros": "7-9"}).json()
        self.assertEqual((previa["cuenta"], previa["etiquetas"]), (3, ["Ej. 7", "Ej. 8", "Ej. 9"]))
        self.assertEqual(self.cliente.get("/resoluciones/proyectos/999/seleccion/").status_code, 404)

    def test_secciones_agrupan_y_quitarlas_no_pierde_ejercicios(self):
        self.preparar("1-4")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Matrices")
        seccion = self.cuaderno.secciones(self.proyecto)[0]["id"]
        for numero in ("1", "2"):
            self.accion(accion="editar_ejercicio", id=un_ejercicio(self.ejercicio(numero)), numero=numero, nombre="x", ubicacion=un_lugar(self.proyecto, seccion))
        grupos = self.cliente.get(self.url).context_data["grupos"]
        self.assertEqual([len(g["ejercicios"]) for g in grupos], [2, 2])
        self.assertEqual(grupos[1]["seccion"]["titulo"], "Matrices")
        self.accion(accion="eliminar_seccion", id=una_seccion(seccion))
        self.assertEqual(len(self.cuaderno.ejercicios(self.proyecto)), 4)
        self.assertEqual(self.cuaderno.secciones(self.proyecto), [])

    def test_proyecto_activo_y_anadir_con_un_clic_desde_la_herramienta(self):
        self.preparar("1-3")
        segundo = self.ejercicio("2")
        self.accion(accion="activar", proyecto=un_proyecto(self.proyecto), ejercicio=un_ejercicio(segundo))
        url, datos = CASOS["matriz-inversa"]
        respuesta = self.cliente.post(url, datos)
        self.assertContains(respuesta, 'id="proyecto-activo"')  # visible en la herramienta
        self.assertContains(respuesta, "Añadir a Ej. 2")
        self.assertContains(respuesta, "Guardada en tu cuaderno")
        self.assertNotContains(respuesta, "Desde tu cuaderno")
        aviso = respuesta.context_data["resolucion_cuaderno"]
        destino = self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": elegidas(aviso["id"]), "ejercicio": un_ejercicio(segundo),
                                                       "volver_a": "herramienta"})
        reabierta = self.cliente.get(destino["Location"].split("#")[0])
        self.assertEqual(reabierta.context_data["resolucion_cuaderno"]["estado"], "anadida")
        self.assertContains(reabierta, "Añadida a Ej. 2")
        self.assertNotContains(reabierta, "Añadir a Ej. 2")  # ya está en él
        repetida = self.cliente.post(url, datos)
        self.assertContains(repetida, "Ya estaba en tu cuaderno")
        consulta = self.cliente.get(f"{url}?resolucion={aviso['id']}")
        self.assertContains(consulta, "Desde tu cuaderno")  # solo una consulta histórica lo dice
        # Crear un ejercicio nuevo desde el menú lo deja activo.
        self.cliente.post("/resoluciones/", {"accion": "crear_ejercicio", "proyecto": un_proyecto(self.proyecto), "numero": "4",
                                             "activar": "1", "volver": "/matrices/inversa/"})
        self.assertEqual(self.cuaderno.activo()[1], self.ejercicio("4"))
        self.cliente.post("/resoluciones/", {"accion": f"cerrar:{un_proyecto(self.proyecto)}"})
        self.assertNotContains(self.cliente.get("/matrices/inversa/"), 'id="proyecto-activo"')
        self.assertEqual(len(self.cuaderno.ejercicios(self.proyecto)), 4)  # cerrar no elimina nada

    def test_proyectos_abiertos_recuerdan_su_ejercicio_tras_reiniciar(self):
        self.preparar("1-5")
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Guía 2"})
        guia = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Guía 2")
        self.cuaderno.crear_ejercicios(guia, ["1", "2", "3"])
        self.cliente.post("/resoluciones/", {"accion": "activar", "proyecto": un_proyecto(self.proyecto), "ejercicio": un_ejercicio(self.ejercicio("4"))})
        self.cliente.post("/resoluciones/", {"accion": "activar", "proyecto": un_proyecto(guia), "ejercicio": un_ejercicio(self.ejercicio("2", guia))})
        self.cliente.post("/resoluciones/", {"accion": f"activar:{un_proyecto(self.proyecto)}"})  # sin ejercicio: recuerda el suyo
        self.assertEqual(self.cuaderno.activo(), (self.proyecto, self.ejercicio("4")))
        self.reiniciar()
        cuaderno = modulo_almacen.almacen()
        trabajo = cuaderno.trabajo_activo()
        self.assertEqual([(p["nombre"], p["numero"]) for p in trabajo["abiertos"]], [("Práctica de matrices", "4"), ("Guía 2", "2")])
        self.cliente.post("/resoluciones/", {"accion": f"activar:{un_proyecto(guia)}"})
        self.assertEqual(cuaderno.activo(), (guia, self.ejercicio("2", guia)))
        pagina = self.cliente.get("/matrices/inversa/")
        self.assertContains(pagina, "Ej. 2")
        self.assertContains(pagina, "Práctica de matrices · Ej. 4")  # el otro abierto, con su ejercicio
        # Cerrar el destino no elige otro por su cuenta; los abiertos siguen ahí.
        self.cliente.post("/resoluciones/", {"accion": f"cerrar:{un_proyecto(guia)}"})
        self.assertEqual(cuaderno.activo(), (None, None))
        self.assertEqual([p["nombre"] for p in cuaderno.trabajo_activo()["abiertos"]], ["Práctica de matrices"])
        self.assertContains(self.cliente.get("/matrices/inversa/"), "Sin destino")
        # Un ejercicio que sale del proyecto deja de ser su activo.
        self.cliente.post("/resoluciones/", {"accion": "activar", "proyecto": un_proyecto(self.proyecto), "ejercicio": un_ejercicio(self.ejercicio("4"))})
        cuaderno.ubicar_ejercicios([self.ejercicio("4")], None)
        self.assertEqual(cuaderno.activo(), (self.proyecto, None))

    def test_volver_solo_a_rutas_locales(self):
        for volver in ("https://ejemplo.com/", "//ejemplo.com/x", "javascript:alert(1)"):
            respuesta = self.cliente.post("/resoluciones/", {"accion": f"cerrar:{un_proyecto(self.proyecto)}", "volver": volver})
            self.assertTrue(respuesta["Location"].startswith("/resoluciones/"), respuesta["Location"])

    def test_volver_no_repite_el_mensaje_anterior(self):
        pagina = self.cliente.get(self.url, {"hecho": "ordenados", "ver": "sin"}).context_data
        self.assertEqual(pagina["volver"], f"{self.url}?ver=sin")

    def test_borrador_excluye_sin_borrar_y_persiste(self):
        self.preparar("1-3")
        primero, _, tercero = (self.ejercicio(n) for n in "123")
        ids = [self.resolver(ruta, primero) for ruta in ("matriz-inversa", "determinantes")]
        excluida = next(r["ref"] for r in self.cuaderno.referencias() if r["id"] == ids[1])
        self.accion(op=f"incluir:referencias:{lugar(excluida)}:0")
        self.accion(op=f"incluir:ejercicios:{un_ejercicio(tercero)}:0")
        self.reiniciar()
        contexto = self.cliente.get(self.url).context_data
        self.assertEqual(contexto["borrador"], {"ejercicios": 2, "resoluciones": 1, "sin_resolver": 1})
        self.assertEqual(self.documento(), ["1", "2"])
        self.assertEqual(len(modulo_almacen.almacen().listar()), 2)  # nada se borró
        # Solo los ejercicios con resoluciones incluidas: la preferencia persiste y respeta las exclusiones.
        self.assertContains(self.accion(accion="preferir_documento", proyecto=un_proyecto(self.proyecto), contenido="con_resolucion"),
                            "El borrador lleva solo los ejercicios con resoluciones incluidas.")
        self.reiniciar()
        self.assertEqual(self.documento(), ["1"])
        self.accion(op=f"incluir:ejercicios:{un_ejercicio(primero)}:0")
        self.assertEqual(self.documento(), [])
        self.accion(op=f"incluir:ejercicios:{un_ejercicio(primero)}:1")
        # El árbol que recorrerá el PDF es exactamente el índice del borrador.
        cuaderno = modulo_almacen.almacen()
        proyecto = next(p for p in cuaderno.proyectos() if p["id"] == self.proyecto)
        arbol = organizacion.documento(proyecto, cuaderno.ejercicios(self.proyecto), cuaderno.secciones(self.proyecto),
                                       cuaderno.referencias(proyecto=self.proyecto))
        self.assertEqual([[r["id"] for r in e["resoluciones"]] for g in arbol for e in g["ejercicios"]], [[ids[0]]])
        # Reordenar resoluciones dentro del ejercicio también persiste.
        primera = next(r["ref"] for r in self.cuaderno.referencias() if r["id"] == ids[0])
        self.accion(accion=f"antes:{lugar(primera)}", ref=lugar(excluida))
        primero_pagina = self.cliente.get(self.url).context_data["grupos"][0]["ejercicios"][0]
        self.assertEqual([r["id"] for r in primero_pagina["resoluciones"]], [ids[1], ids[0]])

    def test_reutilizar_una_resolucion_en_dos_proyectos(self):
        self.preparar("1-2")
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Guía 2"})
        guia = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Guía 2")
        self.cuaderno.crear_ejercicios(guia, ["7"])
        resolucion = self.resolver("determinantes", self.ejercicio("1"))
        self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": elegidas(resolucion), "ejercicio": un_ejercicio(self.ejercicio("7", guia))})
        self.assertEqual(len(self.cuaderno.listar()), 1)  # un solo documento
        aqui, alli = (next(r["ref"] for r in self.cuaderno.referencias(proyecto=p)) for p in (self.proyecto, guia))
        self.accion(op=f"incluir:referencias:{lugar(alli)}:0")  # excluida en la guía...
        self.assertEqual(self.cliente.get(self.url).context_data["borrador"]["resoluciones"], 1)  # ...no aquí
        pagina = self.cliente.get(self.url)
        self.assertContains(pagina, "también en 1 lugar más")
        # Añadir y mover usan el id del ejercicio elegido: un número inexistente nunca se adivina.
        self.accion(accion="anadir", ids=elegidas(resolucion), ejercicio=un_ejercicio(self.ejercicio("2")))
        self.assertEqual(len(self.cuaderno.referencias(proyecto=self.proyecto)), 2)
        self.assertContains(self.accion(accion="anadir", ids=elegidas(resolucion), ejercicio="99999:x"), "No cambió nada")
        self.assertContains(self.accion(accion="anadir", ids=elegidas(resolucion), ejercicio=""), "No hay ningún ejercicio elegido")
        self.accion(accion="mover_referencia", ref=lugar(aqui), ids=elegidas(resolucion), ejercicio=un_ejercicio(self.ejercicio("2")))
        self.assertEqual([r["ejercicio"] for r in self.cuaderno.referencias(proyecto=self.proyecto)], [self.ejercicio("2")])
        # Desvincular conserva las demás referencias y el documento; eliminar pide confirmación y dice dónde se usa.
        self.accion(accion="desvincular", ids=elegidas(resolucion),
                    ref=lugar(self.cuaderno.referencias(proyecto=self.proyecto)[0]["ref"]))
        self.assertEqual([r["ref"] for r in self.cuaderno.referencias()], [alli])
        confirmacion = self.accion(accion="eliminar", ids=elegidas(resolucion))
        self.assertContains(confirmacion, "se usa en Guía 2 › Ejercicio 7")
        self.assertEqual(len(self.cuaderno.listar()), 1)
        self.accion(accion="eliminar_confirmado", ids=elegidas(resolucion))
        self.assertEqual((self.cuaderno.listar(), self.cuaderno.referencias()), ([], []))

    def test_mover_y_anadir_entre_proyectos_con_numeros_repetidos(self):
        """El destino es un id: «Ej. 20» existe en los dos proyectos y en un ejercicio sin número."""
        self.preparar("19-21")
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Práctica de métodos numéricos"})
        metodos = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Práctica de métodos numéricos")
        self.cuaderno.crear_ejercicios(metodos, ["20"])
        sin_numero = self.cuaderno.crear_ejercicio("Repaso", proyecto=metodos)
        inversa = self.resolver("matriz-inversa", self.ejercicio("20"))
        aqui = self.cuaderno.referencias(proyecto=self.proyecto)[0]["ref"]
        # Paso previo: muestra dónde está y ofrece el selector jerárquico (sin el ejercicio de origen).
        paso = self.accion(accion="elegir_anadir", ids=elegidas(inversa), ref=lugar(aqui))
        elegir = paso.context_data["elegir"]
        self.assertEqual((elegir["modo"], elegir["origen"]), ("anadir", "Práctica de matrices › Ejercicio 20"))
        self.assertContains(paso, 'data-destino="ejercicio"')
        self.assertContains(paso, f'value="{un_ejercicio(self.ejercicio("20"))}" data-n="20" disabled')
        self.assertContains(paso, f'label="Práctica de métodos numéricos" data-p="{un_proyecto(metodos)}"')
        # Añadir también al Ej. 20 del otro proyecto: dos referencias, un documento.
        self.accion(accion="anadir", ids=elegidas(inversa), ejercicio=un_ejercicio(self.ejercicio("20", metodos)))
        self.assertEqual(sorted(r["ejercicio"] for r in self.cuaderno.referencias()), sorted([self.ejercicio("20"), self.ejercicio("20", metodos)]))
        self.assertEqual(len(self.cuaderno.listar()), 1)
        # Excluir la referencia de un proyecto no toca la del otro.
        alli = self.cuaderno.referencias(proyecto=metodos)[0]["ref"]
        self.accion(op=f"incluir:referencias:{lugar(alli)}:0")
        self.assertEqual({r["ref"]: r["incluir"] for r in self.cuaderno.referencias()}, {aqui: 1, alli: 0})
        # Mover solo la referencia elegida al ejercicio sin número; la otra sigue en su sitio.
        self.assertEqual(self.accion(accion="elegir_mover", ids=elegidas(inversa), ref=lugar(aqui)).context_data["elegir"]["modo"], "mover")
        self.accion(accion="mover_referencia", ref=lugar(aqui), ids=elegidas(inversa), ejercicio=un_ejercicio(sin_numero))
        self.assertEqual({r["ref"]: r["ejercicio"] for r in self.cuaderno.referencias()}, {aqui: sin_numero, alli: self.ejercicio("20", metodos)})
        # Mover a un ejercicio que ya la tiene la une sin perder la inclusión del destino.
        self.accion(accion="mover_referencia", ref=lugar(aqui), ids=elegidas(inversa), ejercicio=un_ejercicio(self.ejercicio("20", metodos)))
        self.assertEqual([(r["ref"], r["incluir"]) for r in self.cuaderno.referencias()], [(alli, 0)])
        # Un ejercicio nuevo en otro proyecto y sección, creado desde el mismo selector.
        self.cuaderno.crear_seccion(metodos, "Raíces")
        raices = self.cuaderno.secciones(metodos)[0]["id"]
        self.accion(accion="anadir", ids=elegidas(inversa), ejercicio="nuevo", destino_nuevo=un_lugar(metodos, raices), numero="5", nombre_ejercicio="Inversa")
        nuevo = next(e for e in self.cuaderno.ejercicios(metodos) if e["numero"] == "5")
        self.assertEqual((nuevo["seccion"], nuevo["nombre"]), (raices, "Inversa"))
        self.assertContains(self.accion(accion="anadir", ids=elegidas(inversa), ejercicio="nuevo", destino_nuevo="p:999:x:s:"),
                            "No cambió nada")

    def test_selector_jerarquico_sin_javascript(self):
        """El respaldo es un <select> por «Proyecto › Sección» con ids; un proyecto sin secciones no las pide."""
        self.preparar("1-2")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Guía 1")
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Tres ejercicios"})
        tres = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Tres ejercicios")
        self.cuaderno.crear_ejercicios(tres, ["1", "2", "3"])
        url, datos = CASOS["conversion-romanos"]
        pagina = self.cliente.post(url, datos).content.decode()
        self.assertIn('label="Práctica de matrices › Sin sección"', pagina)
        self.assertIn('label="Práctica de matrices › Guía 1"', pagina)  # sección vacía: se puede crear en ella
        self.assertIn('label="Tres ejercicios" data-p', pagina)  # sin secciones, sin ese nivel
        self.assertIn(f'value="{un_lugar(tres)}"', pagina)
        self.assertIn("Ejercicios independientes", pagina)
        # El menú de proyectos abiertos usa el mismo selector, sin independientes.
        menu = pagina[pagina.index('id="proyecto-activo"'):pagina.index("</details>", pagina.index("proyecto-activo-cambio"))]
        self.assertIn("data-destino-ejercicios", menu)
        self.assertNotIn("Ejercicios independientes", menu)

    def test_activar_desde_el_selector_decide_el_proyecto(self):
        self.preparar("1-3")
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Otra"})
        otra = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Otra")
        self.cuaderno.crear_ejercicios(otra, ["3"])
        self.cliente.post("/resoluciones/", {"accion": "activar", "ejercicio": un_ejercicio(self.ejercicio("3"))})
        self.assertEqual(self.cuaderno.activo(), (self.proyecto, self.ejercicio("3")))  # el Ej. 3 de este proyecto
        self.cliente.post("/resoluciones/", {"accion": "activar", "ejercicio": un_ejercicio(self.ejercicio("3", otra))})
        self.assertEqual(self.cuaderno.activo(), (otra, self.ejercicio("3", otra)))
        self.cliente.post("/resoluciones/", {"accion": "activar", "ejercicio": "nuevo", "destino_nuevo": un_lugar(self.proyecto), "numero": "9"})
        self.assertEqual(self.cuaderno.activo(), (self.proyecto, self.ejercicio("9")))
        independiente = self.cuaderno.crear_ejercicio("Suelto")
        respuesta = self.cliente.post("/resoluciones/", {"accion": "activar", "ejercicio": un_ejercicio(independiente)}, follow=True)
        self.assertContains(respuesta, "Un ejercicio independiente no puede ser el destino")
        self.assertEqual(self.cuaderno.activo(), (self.proyecto, self.ejercicio("9")))
        # Cada proyecto abierto recuerda su ejercicio al volver a él.
        self.cliente.post("/resoluciones/", {"accion": f"activar:{un_proyecto(otra)}"})
        self.assertEqual(self.cuaderno.activo(), (otra, self.ejercicio("3", otra)))

    def test_gestionar_y_eliminar_un_proyecto_desde_su_tarjeta(self):
        self.preparar("1-2")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Guía 1")
        resolucion = self.resolver("determinantes", self.ejercicio("1"))
        tarjetas = self.cliente.get("/resoluciones/")
        self.assertContains(tarjetas, "proyecto-tarjeta-menu")
        self.assertContains(tarjetas, f'value="cerrar:{un_proyecto(self.proyecto)}"')  # abierto: se puede cerrar
        self.cliente.post("/resoluciones/", {"accion": "editar_proyecto", "proyecto": un_proyecto(self.proyecto), "nombre": "Práctica 1",
                                             "objetivo": "", "volver": "/resoluciones/"})
        self.assertEqual(self.cuaderno.proyectos()[0]["nombre"], "Práctica 1")
        confirmacion = self.cliente.post("/resoluciones/", {"accion": "eliminar_proyecto", "proyecto": un_proyecto(self.proyecto),
                                                            "volver": "/resoluciones/"})
        self.assertContains(confirmacion, "¿Eliminar el proyecto «Práctica 1»?")
        self.assertContains(confirmacion, "Se quitan el proyecto, su sección y su selección")
        self.assertContains(confirmacion, "Sus 2 ejercicios siguen en el cuaderno como independientes, con su resolución.")
        self.assertEqual(len(self.cuaderno.proyectos()), 1)  # aún nada cambió
        self.cliente.post("/resoluciones/", {"accion": "eliminar_proyecto_confirmado", "proyecto": un_proyecto(self.proyecto)})
        self.assertEqual((self.cuaderno.proyectos(), len(self.cuaderno.ejercicios(None))), ([], 2))
        self.assertEqual([r["id"] for r in self.cuaderno.referencias()], [resolucion])

    def test_inclusion_efectiva_respeta_las_preferencias_individuales(self):
        self.preparar("1-2")
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Guía 1")
        guia = self.cuaderno.secciones(self.proyecto)[0]["id"]
        self.accion(accion="colocar", tabla="ejercicios", id=un_ejercicio(self.ejercicio("2")), seccion=un_lugar(self.proyecto, guia), lista=un_lugar(self.proyecto))
        resolucion = self.resolver("determinantes", self.ejercicio("2"))
        self.assertContains(self.cliente.get(self.url), f'value="incluir:secciones:{una_seccion(guia)}:0"')  # incluida (antes se veía «Fuera»)
        self.accion(op=f"incluir:secciones:{una_seccion(guia)}:0")
        pagina = self.cliente.get(self.url)
        self.assertEqual(self.documento(), ["1"])  # el índice refleja la exclusión efectiva
        self.assertContains(pagina, "fuera del documento por su sección")
        self.assertContains(pagina, f'value="incluir:ejercicios:{un_ejercicio(self.ejercicio("2"))}:0"')  # su preferencia sigue intacta
        self.assertEqual(self.cuaderno.referencias()[0]["incluir"], 1)
        self.accion(op=f"incluir:secciones:{una_seccion(guia)}:1")
        self.assertEqual(self.documento(), ["1", "2"])  # al volver a incluirla, todo como estaba
        # Con «solo los que tienen resoluciones incluidas», el 1 (sin resolución) queda fuera y se dice por qué.
        self.accion(accion="preferir_documento", proyecto=un_proyecto(self.proyecto), contenido="con_resolucion")
        self.assertEqual(self.documento(), ["2"])
        self.assertContains(self.cliente.get(self.url), "fuera del documento: sin resoluciones incluidas")
        self.assertEqual([r["id"] for r in self.cuaderno.referencias()], [resolucion])

    def test_eliminar_un_ejercicio_confirma_y_conserva_sus_resoluciones(self):
        self.preparar("1-2")
        resolucion = self.resolver("matriz-inversa", self.ejercicio("1"))
        confirmacion = self.accion(accion="eliminar_ejercicios", sel=un_ejercicio(self.ejercicio("1")))
        self.assertContains(confirmacion, "¿Eliminar «Ejercicio 1»?")
        self.assertEqual(len(self.numeros()), 2)
        self.accion(accion="eliminar_ejercicios_confirmado", sel=un_ejercicio(self.ejercicio("1")))
        self.assertEqual(self.numeros(), ["2"])
        self.assertEqual([f["id"] for f in self.cuaderno.listar()], [resolucion])

    def test_proyecto_reune_resoluciones_de_todos_los_modulos(self):
        self.preparar(f"1-{len(CASOS)}")
        for numero, ruta in enumerate(CASOS, 1):
            self.resolver(ruta, self.ejercicio(str(numero)))
        contexto = self.cliente.get(self.url).context_data
        self.assertEqual(contexto["progreso"]["resueltos"], len(CASOS))
        herramientas = {r["herramienta"] for g in contexto["grupos"] for e in g["ejercicios"] for r in e["resoluciones"]}
        esperadas = {catalogo.herramienta_por_ruta(resolve(url)).id for url, _ in CASOS.values()}
        self.assertEqual(herramientas, esperadas)
        self.assertFalse([r for g in contexto["grupos"] for e in g["ejercicios"] for r in e["resoluciones"] if not r["url"]])

    def test_mover_quitar_y_eliminar_sin_perder_resoluciones(self):
        self.cliente.post("/resoluciones/", {"accion": "crear_proyecto", "nombre": "Otro"})
        otro = next(p["id"] for p in self.cuaderno.proyectos() if p["nombre"] == "Otro")
        self.accion(accion="crear_ejercicio", proyecto=un_proyecto(self.proyecto), numero="1", nombre="Inversa")
        ejercicio = self.cuaderno.ejercicios(self.proyecto)[0]["id"]
        self.resolver("matriz-inversa", ejercicio)
        self.accion(accion="editar_ejercicio", id=un_ejercicio(ejercicio), numero="1", nombre="Inversa", ubicacion=un_lugar(otro))
        self.assertEqual([e["id"] for e in self.cuaderno.ejercicios(otro)], [ejercicio])
        self.accion(accion="editar_ejercicio", id=un_ejercicio(ejercicio), numero="1", nombre="Inversa", ubicacion=un_lugar())
        self.assertEqual(self.cuaderno.ejercicios(None)[0]["id"], ejercicio)
        self.accion(accion="editar_ejercicio", id=un_ejercicio(ejercicio), numero="1", nombre="Inversa", ubicacion=un_lugar(self.proyecto))
        confirmacion = self.accion(accion="eliminar_proyecto", proyecto=un_proyecto(self.proyecto))
        self.assertContains(confirmacion, "Su ejercicio sigue en el cuaderno como independiente, con su resolución.")
        self.assertContains(confirmacion, "Ninguna resolución se elimina.")
        self.assertEqual(len(self.cuaderno.proyectos()), 2)
        self.cliente.post(self.url, {"accion": "eliminar_proyecto_confirmado", "proyecto": un_proyecto(self.proyecto)})
        self.assertEqual([p["nombre"] for p in self.cuaderno.proyectos()], ["Otro"])
        self.assertEqual(self.cuaderno.ejercicios(None)[0]["id"], ejercicio)
        self.assertEqual(self.cuaderno.referencias()[0]["ejercicio"], ejercicio)
        self.assertNotEqual(self.cuaderno.activo()[0], self.proyecto)  # un proyecto eliminado no queda como destino
        self.assertEqual(self.cliente.get(self.url).status_code, 404)

    def test_proyecto_de_64_ejercicios_sigue_siendo_agil(self):
        self.accion(accion="crear_seccion", proyecto=un_proyecto(self.proyecto), nombre="Sistemas")
        self.preparar("1-60")
        ejercicios = [e["id"] for e in self.cuaderno.ejercicios(self.proyecto)]
        calculos = (list(CASOS.values()) * 3)[:len(ejercicios)]
        for indice, (url, datos) in enumerate(calculos):
            aviso = self.cliente.post(url, datos).context_data["resolucion_cuaderno"]
            self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": elegidas(aviso["id"]),
                                                 "ejercicio": un_ejercicio(ejercicios[indice])})
        inicio = time.perf_counter()
        pagina = self.cliente.get(self.url)
        transcurrido = time.perf_counter() - inicio
        self.assertLess(transcurrido, 3, f"La página del proyecto tardó {transcurrido:.2f} s")
        contexto = pagina.context_data
        self.assertEqual(len(contexto["mapa"]), 60)
        self.assertEqual(len(contexto["huecos"]), 4)  # objetivo 64: cuatro casillas por preparar
        # Recalcular lo mismo reutiliza el documento al vincularlo con ejercicios distintos.
        self.assertEqual(contexto["progreso"]["resueltos"], len(calculos))
        self.assertEqual(len(self.cuaderno.listar()), len(CASOS))
        self.assertEqual(pagina.content.decode().count('class="hoja ejercicio"'), 60)
        sin = self.cliente.get(self.url, {"ver": "sin"}).context_data
        self.assertEqual(sum(len(g["ejercicios"]) for g in sin["grupos"]), 60 - len(calculos))


class HistorialConsolaTests(TestCase):
    """La consola omite un ejercicio dañado sin perder los demás ni sus ajustes."""

    def test_registro_danado_no_borra_el_historial(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as carpeta:
            historial = Historial(Path(carpeta) / "consola.sqlite3")
            historial.abrir()
            historial.agregar(Ejercicio("conversion", "Conversión · 42", {"numero": "42"}, ("Resultado",)))
            historial.preferencia("tema", "pygebra-claro")
            with closing(sqlite3.connect(historial.archivo)) as db, db:
                db.execute("INSERT INTO ejercicios (datos) VALUES ('{roto')")
                db.execute("""INSERT INTO ejercicios (datos) VALUES ('{"comando": "x"}')""")
            ejercicios, ajustes = historial.abrir()
            self.assertEqual([e.titulo for e in ejercicios], ["Conversión · 42"])
            self.assertEqual(ajustes, {"tema": "pygebra-claro"})
            self.assertEqual(historial.omitidos, 2)

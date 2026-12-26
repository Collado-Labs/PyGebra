"""Contratos de lo que se entrega (2D-PRU-01): la hoja web y el PDF dicen lo que la resolución contiene.

Se entra por los POST reales y por «Exportar PDF», y se lee el documento **compilado** con ``typst query``
(tablas, párrafos, ecuaciones e índice tal como Typst los compuso), no la fuente. Datos inventados.
"""

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

from django.test import SimpleTestCase
from django.urls import resolve

from frontend.web.calculadora.exportacion import motor, trabajos
from frontend.web.calculadora.resoluciones.almacen import almacen
from tests.test_ecuaciones_matriciales_web import datos_ecuacion
from tests.test_estadistica_web import RUTA, HojaTests, datos
from tests.test_exportacion import CON_MOTOR
from tests.test_matrices_web import RUTA as RUTA_OPERACIONES
from tests.test_matrices_web import datos_matrices
from tests.test_sistemas_iterativos_web import RUTA as RUTA_ITERATIVOS
from tests.test_vectores_web import setUpModule, tearDownModule  # noqa: F401 (respuestas con `context`)

SVG = "{http://www.w3.org/2000/svg}"
# Seis observaciones en tres niveles: 50, 33.33… y 16.67 % simples; 50, 83.33… y 100 % acumulados.
NIVELES = ["Bajo"] * 3 + ["Medio"] * 2 + ["Alto"]


def compilado(carpeta, selector):
    """Los elementos que Typst compuso en un trabajo ya compilado, en orden de documento."""
    proceso = subprocess.run(
        [str(motor.ejecutable()), "query", "--root", str(carpeta), "--ignore-system-fonts", "--ignore-embedded-fonts",
         "--font-path", str(motor.FUENTES), str(carpeta / "documento.typ"), selector],
        capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(proceso.stdout)


def leido(nodo):
    """El texto de un contenido de Typst."""
    if isinstance(nodo, list):
        return "".join(map(leido, nodo))
    if not isinstance(nodo, dict):
        return ""
    if nodo.get("func") == "space":
        return " "
    return nodo["text"] if "text" in nodo else "".join(leido(v) for v in nodo.values() if isinstance(v, (dict, list)))


def parrafos(carpeta):
    return [leido(p["body"]) for p in compilado(carpeta, "par")]


def filas_pdf(carpeta, primero):
    """Las filas (sin encabezado) de la tabla del PDF cuyo primer encabezado es ``primero``."""
    def celdas(nodos):
        return [leido(c["body"]) for c in nodos if c["func"] == "cell"]

    encontradas = [t for t in compilado(carpeta, "table")
                   if any(h["func"] == "header" and celdas(h["children"])[0] == primero for h in t["children"])]
    tabla, = encontradas
    cuerpo, ancho = celdas(tabla["children"]), len(tabla["columns"])
    return [cuerpo[i:i + ancho] for i in range(0, len(cuerpo), ancho)]


@CON_MOTOR
class Entrega(HojaTests):
    def setUp(self):
        super().setUp()
        self.addCleanup(trabajos.limpiar)

    def resolver(self, ruta, envio):
        respuesta = self.cliente.post(ruta, envio)
        return respuesta, respuesta.context["resolucion_cuaderno"]["id"]

    def estadistica(self, celdas, tipo="ordinal", escala="Bajo\nMedio\nAlto"):
        return self.resolver(RUTA, datos(celdas, tipo, "Nivel", escala=escala))

    def exportar(self, **campos):
        """Lo que hace «Exportar PDF»; devuelve la carpeta del trabajo compilado."""
        envio = {"titulo": "", "nivel": "completo", "diseno": "editorial", "papel": "carta", "graficas": "on",
                 "definidas": "True", "canal": "contratos"}
        respuesta = self.cliente.post("/resoluciones/exportar/componer/", envio | campos).json()
        trabajo = trabajos.obtener(resolve(respuesta["estado_url"]).kwargs["huella"])
        self.assertTrue(trabajo.terminado.wait(120))
        self.assertEqual(trabajo.estado, "listo", trabajo.error)
        return trabajo.carpeta


class TablaDeFrecuencias(Entrega):
    def hoja(self, respuesta):
        """El HTML desde la tabla de resultados hasta la gráfica: sus filas y sus notas."""
        html = respuesta.content.decode()
        inicio = html.index("<table", html.index('class="estadistica-titulo-tabla"'))
        return html[inicio:html.index("<figure", inicio)]

    def filas_web(self, respuesta):
        filas = re.findall(r"<tr>(.*?)</tr>", self.hoja(respuesta), re.S)[1:]
        return [[" ".join(re.sub(r"<[^>]+>", " ", c).split()) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", f, re.S)]
                for f in filas]

    def test_el_porcentaje_acumulado_suma_las_filas_anteriores_en_la_hoja_y_en_el_pdf(self):
        respuesta, numero = self.estadistica(NIVELES)
        for donde, filas in (("hoja", self.filas_web(respuesta)), ("pdf", filas_pdf(self.exportar(resolucion=numero), "Valor"))):
            with self.subTest(donde=donde):
                # Valor, porcentaje y porcentaje acumulado.
                self.assertEqual([(f[0], f[3], f[5]) for f in filas[:3]], [
                    ("Bajo", "50.00 %", "50.00 %"), ("Medio", "33.33 %", "83.33 %"), ("Alto", "16.67 %", "100.00 %")])

    def test_se_avisa_del_redondeo_solo_si_algun_porcentaje_no_es_exacto(self):
        for celdas, inexacto in ((NIVELES, True), (["Bajo", "Alto"], False)):
            respuesta, numero = self.estadistica(celdas)
            textos = {"hoja": self.hoja(respuesta), "pdf": " ".join(parrafos(self.exportar(resolucion=numero)))}
            for donde, texto in textos.items():
                with self.subTest(donde=donde, inexacto=inexacto):
                    self.assertEqual(bool(re.search(r"porcentajes\s[^.]*redondeados", texto)), inexacto)

    def test_el_total_del_pdf_cuenta_solo_las_observaciones_validas(self):
        _, numero = self.estadistica(NIVELES + ["", ""])  # 6 válidas y 2 en blanco
        total = filas_pdf(self.exportar(resolucion=numero), "Valor")[-1]
        self.assertEqual(total[:2], ["Total", "6"])

    def test_el_pdf_dice_cuantas_observaciones_no_muestra(self):
        for cuantas, omitidas in ((100, None), (130, 30)):
            with self.subTest(observaciones=cuantas):
                _, numero = self.estadistica([("Bajo", "Alto")[i % 2] for i in range(cuantas)])
                avisos = [t for t in parrafos(self.exportar(resolucion=numero)) if "Se muestran" in t]
                if omitidas is None:
                    self.assertEqual(avisos, [])
                else:
                    self.assertEqual(len(avisos), 1, "falta decir que hay observaciones omitidas")
                    self.assertRegex(avisos[0], rf"primeras 100\b.*\b{omitidas}\b")

    def test_las_barras_del_pdf_miden_a_escala_de_la_frecuencia_mayor(self):
        # Se mide el SVG que Typst compone: desde el eje, proporcionales, y la mayor llena el dibujo
        # salvo el espacio de su rótulo, sea la frecuencia mayor 1 o 4.
        for celdas, frecuencias in ((["X", "Y"], [1, 1]), (["X"] * 4 + ["Y"], [4, 1])):
            with self.subTest(frecuencias=frecuencias):
                _, numero = self.estadistica(celdas, "nominal", "")
                carpeta = self.exportar(resolucion=numero)
                grafica, = (a for a in carpeta.rglob("*.svg") if a.name != "marca.svg")
                svg = ElementTree.parse(grafica).getroot()
                ancho = float(svg.get("viewBox").split()[2])
                eje = float(svg.find(f"{SVG}line").get("x1"))
                barras = svg.findall(f"{SVG}rect")
                largos = [float(b.get("width")) for b in barras]
                self.assertEqual([float(b.get("x")) for b in barras], [eje] * len(frecuencias))
                for largo, frecuencia in zip(largos, frecuencias, strict=True):
                    self.assertAlmostEqual(largo / max(largos), frecuencia / max(frecuencias), places=3)
                self.assertLess((ancho - eje - max(largos)) / ancho, 0.25, "la barra mayor no llega al final de la escala")


class LoQueElPdfNoPuedeCallar(Entrega):
    def test_una_matriz_resultado_ancha_llega_entera_al_pdf(self):
        a = [[10_000_000 + 100 * j + i for j in range(10)] for i in range(2)]
        _, numero = self.resolver(RUTA_OPERACIONES, datos_matrices("suma", a, [[50_000_000] * 10] * 2))
        esperada = [tuple(str(fila[j] + 50_000_000) for fila in a) for j in range(10)]
        tramos = []  # las «A + B = [...]» de solo números: el resultado, no el desarrollo entrada a entrada
        for ecuacion in compilado(self.exportar(resolucion=numero), "math.equation"):
            partes = ecuacion["body"].get("children", [])
            if partes and partes[-1]["func"] == "mat" and leido(partes[:-1]).replace(" ", "") == "A+B=" \
                    and all(celda["func"] == "text" for fila in partes[-1]["rows"] for celda in fila):
                tramos.append([tuple(leido(c) for c in columna) for columna in zip(*partes[-1]["rows"])])
        self.assertGreater(len(tramos), 0)
        self.assertTrue(all(len(t) < 10 for t in tramos), "la matriz cabe entera: la prueba no ejercita la partición")
        self.assertEqual(list(dict.fromkeys(columna for t in tramos for columna in t)), esperada)

    def test_el_pdf_esencial_dice_que_iteraciones_omite(self):
        _, numero = self.resolver(RUTA_ITERATIVOS, datos_ecuacion([[4, 1], [1, 3]], [6, 7], "jacobi"))
        for nivel in ("completo", "esencial"):
            with self.subTest(nivel=nivel):
                carpeta = self.exportar(resolucion=numero, nivel=nivel)
                mostradas = [int(f[0]) for f in filas_pdf(carpeta, "k") if f[0].isdigit()]  # sin la fila «⋮»
                omitidas = sorted(set(range(mostradas[0], mostradas[-1] + 1)) - set(mostradas))
                notas = [t for t in parrafos(carpeta) if "omiten" in t]
                if nivel == "completo":
                    self.assertEqual((omitidas, notas), ([], []))
                else:
                    self.assertTrue(omitidas, "el caso ya no tiene iteraciones suficientes para recortar")
                    self.assertEqual(len(notas), 1, "faltan iteraciones y el PDF no lo dice")
                    self.assertRegex(notas[0], rf"\b{omitidas[0]} a {omitidas[-1]}\b")

    def test_el_indice_del_pdf_lista_los_ejercicios_del_proyecto(self):
        cuaderno = almacen()
        proyecto = cuaderno.crear_proyecto("Proyecto")
        seccion = cuaderno.crear_seccion(proyecto, "Encuestas")
        for numero, (titulo, celdas) in enumerate((("Niveles", NIVELES), ("Turnos", ["Bajo", "Alto"])), 1):
            _, resolucion = self.estadistica(celdas)
            ejercicio = cuaderno.crear_ejercicio(titulo, proyecto=proyecto, seccion=seccion, numero=str(numero))
            cuaderno.anadir([resolucion], ejercicio)
        for indice, esperadas in (("on", ["Encuestas", "Ejercicio 1 · Niveles", "Ejercicio 2 · Turnos"]), ("", [])):
            with self.subTest(indice=indice):
                carpeta = self.exportar(proyecto=proyecto, indice=indice)
                entradas = [leido(e["element"]["body"]) for e in compilado(carpeta, "outline.entry")]
                self.assertEqual(entradas, esperadas)


class LimiteDelCompilador(SimpleTestCase):
    def test_un_compilador_que_no_termina_se_detiene_al_superar_el_limite(self):
        # Doble solo del compilador, que no puede hacerse lento de forma determinista: Python ejecuta como
        # script el primer argumento de Typst («compile») dentro de la carpeta del trabajo.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporal:
            carpeta = Path(temporal)
            (carpeta / "compile").write_text("import time\ntime.sleep(10)\n", encoding="utf-8")
            # El intérprete base: el de un venv de Windows es un lanzador con un proceso hijo.
            with patch.dict(os.environ, {"PYGEBRA_TYPST": sys._base_executable}), \
                    self.assertRaisesRegex(motor.ErrorDeComposicion, "superó"):
                motor.compilar(carpeta, threading.Event(), limite=1)

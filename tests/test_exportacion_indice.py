"""El índice solo se compone si tiene algo que listar (2D-PDF-02, #203). Datos inventados."""

import tempfile
from pathlib import Path

from django.test import Client, SimpleTestCase

from frontend.web.calculadora.exportacion import fuente, servicio, trabajos
from frontend.web.calculadora.resoluciones import almacen as modulo_almacen
from tests import exportacion_casos as casos
from tests.test_contratos_entrega import compilado
from tests.test_estadistica_web import datos as datos_estadistica
from tests.test_exportacion import CON_MOTOR, componer, opciones
from tests.test_resoluciones import CuadernoTemporal
from tests.test_vectores_web import setUpModule, tearDownModule  # noqa: F401 (respuestas con `context`)

DISENIOS = ("editorial", "compacto")


def arboles(cliente, cuaderno):
    """(sin_entradas, con_entradas): árboles de ``fuente`` por nombre de caso."""
    def resolver(ruta, envio):
        identificador = casos.resolver(cliente, cuaderno, ruta, envio)
        assert identificador, ruta
        return identificador

    sistema = resolver("reduccion", casos.sistema("x + y = 3\nx - y = 1"))
    otro = resolver("reduccion", casos.sistema("x + y = 5\nx - y = 1"))
    frecuencias = resolver("frecuencias", datos_estadistica())
    larga = resolver("biseccion", casos.raiz("x^2-2", "10^-10", a="1", b="2"))
    en_ejercicio = resolver("reduccion", casos.sistema("2x + y = 4\nx - y = -1"))
    cuaderno.anadir([en_ejercicio], cuaderno.crear_ejercicio("Suelto con ejercicio", numero="7"))

    def proyecto(nombre, seccion=None, ejercicio=None, resoluciones=()):
        identificador = cuaderno.crear_proyecto(nombre)
        donde = cuaderno.crear_seccion(identificador, seccion) if seccion else None
        if ejercicio is not None:
            nuevo = cuaderno.crear_ejercicio(ejercicio, proyecto=identificador, seccion=donde)
            if resoluciones:
                cuaderno.anadir(list(resoluciones), nuevo)
        return fuente.proyecto(identificador)

    sin_entradas = {
        "una libre": fuente.resolucion(sistema),
        "varias libres": fuente.seleccion([sistema, otro]),
        "estadistica libre": fuente.resolucion(frecuencias),
        "tabla larga libre": fuente.resolucion(larga),
        # El documento descarta las secciones vacías: no queda nada que listar.
        "seccion sin ejercicios": proyecto("Solo sección", seccion="Por llenar"),
    }
    con_entradas = {
        "sola con ejercicio": fuente.resolucion(en_ejercicio),
        "mixta": fuente.seleccion([en_ejercicio, sistema, frecuencias]),
        "proyecto con seccion": proyecto("Con sección", "Sistemas", "Primero", [sistema]),
        "proyecto sin seccion ni nombre": proyecto("Sin nombres", ejercicio="", resoluciones=[otro]),
        "ejercicio sin resoluciones": proyecto("Vacío", ejercicio="Pendiente"),
    }
    return sin_entradas, con_entradas


class Arboles(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.sin_entradas, self.con_entradas = arboles(Client(), modulo_almacen.almacen())


class IndiceEnLaFuente(Arboles):
    def fuentes(self, arbol, diseno):
        return [servicio.preparar(arbol, opciones(diseno=diseno, portada=True, indice=indice)).fuente
                for indice in (True, False)]

    def test_sin_entradas_el_indice_pedido_no_cambia_el_documento(self):
        for caso, arbol in self.sin_entradas.items():
            for diseno in DISENIOS:
                with self.subTest(caso=caso, diseno=diseno):
                    pedido, sin_indice = self.fuentes(arbol, diseno)
                    self.assertEqual(pedido, sin_indice)

    def test_con_entradas_se_respeta_la_opcion(self):
        for caso, arbol in self.con_entradas.items():
            for diseno in DISENIOS:
                with self.subTest(caso=caso, diseno=diseno):
                    pedido, sin_indice = self.fuentes(arbol, diseno)
                    self.assertIn(", indice: true, ", pedido)
                    self.assertEqual(pedido.replace(", indice: true, ", ", indice: false, ", 1), sin_indice)


@CON_MOTOR
class IndiceEnElPdf(Arboles):
    def test_sin_entradas_no_hay_rotulo_ni_pagina_de_mas(self):
        self.addCleanup(trabajos.limpiar)
        carpeta = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        for diseno in DISENIOS:
            with self.subTest(diseno=diseno):
                pdfs = {indice: componer(self.sin_entradas["una libre"], carpeta / f"{diseno}-{indice}",
                                         diseno=diseno, portada=True, indice=indice)[1] for indice in (True, False)}
                self.assertEqual(compilado(carpeta / f"{diseno}-True", "outline"), [])
                self.assertEqual(pdfs[True].read_bytes(), pdfs[False].read_bytes())

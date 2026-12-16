"""Pruebas de procesos sin importar el motor simbólico en los hijos."""

import os
from functools import partial
from multiprocessing import active_children
from queue import LifoQueue
from time import sleep
from unittest import TestCase
from unittest.mock import patch

from backend.calculo import ejecucion


def _sin_arranque(canal):
    sleep(60)  # Nunca anuncia «listo».


def _cuelgue(canal):
    canal.send("listo")
    while True:
        try:
            modo, _ = canal.recv()
        except EOFError:
            return
        if modo == "lento":
            sleep(60)
        if modo == "interrumpir":
            canal.close()
            return
        canal.send(("resultado", str(os.getpid())))


class ProcesosCalculo(TestCase):
    def test_diagnostico_y_recuperacion(self):
        for modo, esperado in (
            ("ocupado", ("presupuesto", "ocupado")),
            ("arranque", ("presupuesto", "arranque")),
            ("lento", ("presupuesto", "ejecucion")),
            ("interrumpir", ("error", None)),
        ):
            with self.subTest(modo=modo):
                disponibles = LifoQueue(maxsize=1)
                with patch.object(ejecucion, "_DISPONIBLES", disponibles):
                    self.comprobar_recuperacion(disponibles, modo, esperado)

    def comprobar_recuperacion(self, disponibles, modo, esperado):
        previos = {p.pid for p in active_children()}
        proceso = ejecucion._Proceso(_sin_arranque if modo == "arranque" else _cuelgue)
        try:
            if modo != "ocupado":
                disponibles.put_nowait(proceso)
            plazos = {"arranque": {"arranque": .05}, "lento": {"segundos": .05}}.get(modo, {})
            with patch.object(proceso, "calcular", partial(proceso.calcular, **plazos)):
                respuesta = ejecucion.calcular(modo, {})
            self.assertIsNone(proceso.proceso)
            self.assertIsNone(proceso.canal)
            self.assertFalse({p.pid for p in active_children()} - previos)
            if modo == "ocupado":
                self.assertTrue(disponibles.empty())
                disponibles.put_nowait(proceso)
            proceso.trabajo = _cuelgue
            self.assertEqual(ejecucion.calcular("rápido", {}), ("resultado", str(proceso.proceso.pid)))
            self.assertIs(disponibles.get_nowait(), proceso)
            self.assertEqual(respuesta, esperado)
        finally:
            proceso.cerrar()
            self.assertFalse({p.pid for p in active_children()} - previos)

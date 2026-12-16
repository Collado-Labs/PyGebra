"""Ejecuta Cálculo fuera del servidor y termina el proceso al agotar su plazo."""

import atexit
import logging
from multiprocessing import get_context
from queue import Empty, LifoQueue

_LOG = logging.getLogger(__name__)
_ARRANQUE = 60
_PRESUPUESTO = 6
_REUSOS = 24


def _trabajar(canal):
    from .motor import resolver

    with canal:
        canal.send("listo")
        while True:
            try:
                modo, datos = canal.recv()
            except EOFError:
                return
            try:
                canal.send(("resultado", resolver(modo, datos)))
            except ValueError as error:
                canal.send(("entrada", str(error)))
            except Exception:
                _LOG.exception("Error durante un cálculo simbólico")
                canal.send(("error", None))


class _Proceso:
    """Un canal por proceso, con un único cálculo en curso y una vida acotada."""

    def __init__(self, trabajo=_trabajar):
        self.trabajo = trabajo
        self.proceso = self.canal = None
        self.usos = 0

    def _iniciar(self, arranque):
        contexto = get_context("spawn")
        padre, hijo = contexto.Pipe()
        with hijo:
            self.canal = padre
            self.proceso = contexto.Process(target=self.trabajo, args=(hijo,), daemon=True)
            self.proceso.start()
        if not padre.poll(arranque):
            self.cerrar()
            return "presupuesto"
        if padre.recv() != "listo":
            self.cerrar()
            return "error"
        return "listo"

    def cerrar(self):
        if self.canal:
            self.canal.close()
            self.canal = None
        if self.proceso:
            if self.proceso.pid is not None:
                self.proceso.join(timeout=.1)
                if self.proceso.is_alive():
                    self.proceso.kill()
                    self.proceso.join()
            self.proceso.close()
            self.proceso = None
        self.usos = 0

    def calcular(self, modo, datos, *, segundos=_PRESUPUESTO, arranque=_ARRANQUE):
        try:
            if self.proceso is None:
                estado = self._iniciar(arranque)
                if estado != "listo":
                    return estado, "arranque" if estado == "presupuesto" else None
            self.canal.send((modo, datos))
            if not self.canal.poll(segundos):
                self.cerrar()
                return "presupuesto", "ejecucion"
            respuesta = self.canal.recv()
            self.usos += 1
            if self.usos >= _REUSOS or respuesta[0] == "error":
                self.cerrar()
            return respuesta
        except (EOFError, OSError):
            self.cerrar()
            return "error", None


_DISPONIBLES = LifoQueue(maxsize=2)
for _ in range(_DISPONIBLES.maxsize):
    _proceso = _Proceso()
    _DISPONIBLES.put(_proceso)
    atexit.register(_proceso.cerrar)


def calcular(modo, datos):
    try:
        proceso = _DISPONIBLES.get_nowait()
    except Empty:
        return "presupuesto", "ocupado"
    try:
        return proceso.calcular(modo, datos)
    finally:
        _DISPONIBLES.put(proceso)

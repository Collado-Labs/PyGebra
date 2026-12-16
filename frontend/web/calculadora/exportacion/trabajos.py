"""Trabajos de exportación: un PDF por huella, compilado una vez y servido tal cual.

- **Huella**: SHA-256 de la versión del motor, la plantilla, la fuente ``documento.typ`` (que ya contiene
  el contenido y las opciones) y cada gráfica. Mismo contenido y mismas opciones → mismo PDF, que se
  reutiliza sin volver a compilar. La vista previa y el archivo guardado son los mismos bytes.
- **Canal**: cada pantalla de exportación tiene uno. Si las opciones cambian mientras se compone, la
  compilación anterior del canal queda obsoleta: se cancela (se termina su proceso) y se borra su carpeta.
- **Temporales**: ``%TEMP%/PyGebra-exportar/<pid>/<huella>``. Se borran al cancelar, al descartar los
  trabajos más antiguos, al cerrar la app (``limpiar``) y, si un cierre abrupto los dejó, al arrancar
  (``limpiar_huerfanos``). Nunca se escribe en el cuaderno.
"""

import hashlib
import os
import re
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import motor

MAX_GUARDADOS = 6
HUERFANOS = 6 * 3600
_CANDADO = threading.Lock()
_TRABAJOS = {}
_CANALES = {}
_LIMPIEZA_INICIAL = threading.Event()


def base():
    return Path(tempfile.gettempdir()) / "PyGebra-exportar"


def carpeta_proceso():
    return base() / str(os.getpid())


@dataclass
class Trabajo:
    huella: str
    carpeta: Path
    nombre_archivo: str
    avisos: list = field(default_factory=list)
    estado: str = "componiendo"   # componiendo · listo · error · cancelado
    error: str = ""
    motivo: str = ""  # para la persona, cuando el error se debe al contenido (motor.Desborde)
    segundos: float | None = None
    memoria_pico: int | None = None
    paginas: int = 0
    bytes: int = 0
    usado: float = field(default_factory=time.monotonic)
    cancelar: threading.Event = field(default_factory=threading.Event)
    terminado: threading.Event = field(default_factory=threading.Event)
    guardados: list = field(default_factory=list)

    @property
    def pdf(self):
        return self.carpeta / "documento.pdf"

    def resumen(self):
        return {"huella": self.huella, "estado": self.estado, "error": self.error, "motivo": self.motivo, "paginas": self.paginas,
                "bytes": self.bytes, "segundos": self.segundos, "nombre": self.nombre_archivo, "avisos": self.avisos}


def huella(fuente_typ, recursos):
    h = hashlib.sha256()
    for parte in (motor.VERSION, motor.PLANTILLA.read_text(encoding="utf-8"), fuente_typ):
        h.update(parte.encode("utf-8"))
        h.update(b"\0")
    for ruta in sorted(recursos):
        h.update(ruta.encode("utf-8") + b"\0" + recursos[ruta].encode("utf-8") + b"\0")
    return h.hexdigest()


def nombre_archivo(titulo):
    """Un nombre de archivo válido en Windows a partir del título («Guía 2: matrices» → «Guía 2 matrices.pdf»)."""
    limpio = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", titulo or "").strip(" .")
    limpio = re.sub(r"\s+", " ", limpio)[:120] or "Documento PyGebra"
    return f"{limpio}.pdf"


def contar_paginas(pdf):
    """Páginas de un PDF de Typst leyendo por tramos de 1 MB (sin cargarlo entero en memoria)."""
    patron, cuenta, cola = re.compile(rb"/Type\s*/Page(?![s\w])"), 0, b""
    with open(pdf, "rb") as archivo:
        while True:
            bloque = archivo.read(1 << 20)
            datos = cola + bloque
            # Lo que empieza en los últimos 32 bytes se cuenta en el tramo siguiente, ya completo.
            corte = len(datos) if not bloque else max(0, len(datos) - 32)
            cuenta += sum(1 for coincidencia in patron.finditer(datos) if coincidencia.start() < corte)
            if not bloque:
                return cuenta
            cola = datos[corte:]


def _preparar_carpeta(carpeta, fuente_typ, recursos):
    (carpeta / "graficas").mkdir(parents=True, exist_ok=True)
    (carpeta / "documento.typ").write_text(fuente_typ, encoding="utf-8")
    shutil.copyfile(motor.PLANTILLA, carpeta / "plantilla.typ")
    shutil.copyfile(motor.RECURSOS / "marca.svg", carpeta / "marca.svg")
    for ruta, contenido in recursos.items():
        destino = carpeta / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(contenido, encoding="utf-8")


def _componer(trabajo):
    # El estado final se publica después de borrar la carpeta: un reintento (que solo se pide al ver el error)
    # usa la misma ruta y la limpieza del fallido no debe alcanzarlo.
    estado = "componiendo"
    try:
        medida = motor.compilar(trabajo.carpeta, trabajo.cancelar)
        trabajo.segundos, trabajo.memoria_pico = medida.segundos, medida.memoria_pico
        trabajo.bytes = trabajo.pdf.stat().st_size
        trabajo.paginas = contar_paginas(trabajo.pdf)
        estado = "listo"
    except motor.Cancelado:
        estado = "cancelado"
    except motor.Desborde as error:
        # Contenido fuera del papel: el PDF no se ofrece (se borra con la carpeta) y se dice por qué.
        estado, trabajo.error, trabajo.motivo = "error", f"<desborde> × {error.cuantos}", str(error)
    except (motor.ErrorDeComposicion, motor.MotorNoDisponible, OSError) as error:
        estado, trabajo.error = "error", str(error)
    finally:
        if estado != "listo":
            shutil.rmtree(trabajo.carpeta, ignore_errors=True)
        trabajo.estado = estado
        # Uno fallido sigue registrado (sin carpeta ni PDF) para que la página consulte su motivo; volver a
        # pedirlo lo compone de nuevo y los más antiguos se descartan con los terminados.
        if estado == "cancelado":
            with _CANDADO:
                if _TRABAJOS.get(trabajo.huella) is trabajo:
                    del _TRABAJOS[trabajo.huella]
        trabajo.terminado.set()


def iniciar(canal, fuente_typ, recursos, titulo, avisos=()):
    """El trabajo de esa fuente: el existente si ya se compuso o se está componiendo; si no, uno nuevo.

    El trabajo que el canal tenía antes, si sigue componiendo y es otro documento, se cancela.
    """
    if not _LIMPIEZA_INICIAL.is_set():
        # Lo que dejó un cierre abrupto de otra ejecución se borra con la primera exportación de esta.
        _LIMPIEZA_INICIAL.set()
        limpiar_huerfanos()
    clave = huella(fuente_typ, recursos)
    with _CANDADO:
        anterior = _TRABAJOS.get(_CANALES.get(canal))
        if anterior is not None and anterior.huella != clave and anterior.estado == "componiendo":
            anterior.cancelar.set()
        _CANALES[canal] = clave
        trabajo = _TRABAJOS.get(clave)
        if trabajo is not None and trabajo.estado in ("listo", "componiendo") and (trabajo.estado != "listo" or trabajo.pdf.exists()):
            trabajo.usado = time.monotonic()
            trabajo.nombre_archivo, trabajo.avisos = nombre_archivo(titulo), list(avisos)
            return trabajo
        trabajo = Trabajo(clave, carpeta_proceso() / clave[:24], nombre_archivo(titulo), list(avisos))
        _TRABAJOS[clave] = trabajo
        _descartar_antiguos()
    try:
        shutil.rmtree(trabajo.carpeta, ignore_errors=True)
        _preparar_carpeta(trabajo.carpeta, fuente_typ, recursos)
    except OSError as error:
        trabajo.estado, trabajo.error = "error", f"No se pudo preparar la carpeta temporal: {error}"
        trabajo.terminado.set()
        with _CANDADO:
            _TRABAJOS.pop(clave, None)
        return trabajo
    threading.Thread(target=_componer, args=(trabajo,), name=f"PyGebra-pdf-{clave[:8]}", daemon=True).start()
    return trabajo


def _descartar_antiguos():
    """Conserva los ``MAX_GUARDADOS`` trabajos terminados más recientes (los activos de un canal nunca se tocan)."""
    activos = set(_CANALES.values())
    listos = sorted((t for t in _TRABAJOS.values() if t.estado in ("listo", "error") and t.huella not in activos), key=lambda t: t.usado)
    for trabajo in listos[:max(0, len(listos) - MAX_GUARDADOS)]:
        del _TRABAJOS[trabajo.huella]
        shutil.rmtree(trabajo.carpeta, ignore_errors=True)


def obtener(clave):
    with _CANDADO:
        trabajo = _TRABAJOS.get(clave)
        if trabajo is not None:
            trabajo.usado = time.monotonic()
        return trabajo


def cancelar(clave):
    """Cancela una composición en curso; un trabajo terminado no cambia. Devuelve el trabajo o None."""
    trabajo = obtener(clave)
    if trabajo is not None and trabajo.estado == "componiendo":
        trabajo.cancelar.set()
        trabajo.terminado.wait(10)
    return trabajo


def guardar(trabajo, destino):
    """Escribe los bytes ya compuestos en ``destino`` de forma atómica (temporal en la misma carpeta + reemplazo)."""
    destino = Path(destino)
    temporal = destino.with_name(f".{destino.name}.{os.getpid()}.parcial")
    try:
        shutil.copyfile(trabajo.pdf, temporal)
        os.replace(temporal, destino)
    finally:
        temporal.unlink(missing_ok=True)
    trabajo.guardados.append(destino)
    return destino


def limpiar():
    """Al cerrar la app: cancela lo que se esté componiendo y borra los temporales de este proceso."""
    with _CANDADO:
        trabajos = list(_TRABAJOS.values())
        _TRABAJOS.clear()
        _CANALES.clear()
    for trabajo in trabajos:
        trabajo.cancelar.set()
    for trabajo in trabajos:
        trabajo.terminado.wait(5)
    shutil.rmtree(carpeta_proceso(), ignore_errors=True)


def limpiar_huerfanos(ahora=None):
    """Al arrancar: borra carpetas de otros procesos con más de ``HUERFANOS`` segundos sin cambios."""
    ahora = ahora or time.time()
    raiz = base()
    if not raiz.is_dir():
        return 0
    borradas = 0
    for carpeta in raiz.iterdir():
        if carpeta.name == str(os.getpid()) or not carpeta.is_dir():
            continue
        try:
            reciente = max((p.stat().st_mtime for p in carpeta.rglob("*")), default=carpeta.stat().st_mtime)
        except OSError:
            continue
        if ahora - reciente > HUERFANOS:
            shutil.rmtree(carpeta, ignore_errors=True)
            borradas += 1
    return borradas

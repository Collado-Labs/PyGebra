"""El compilador Typst oficial, fijado a una versión, en un proceso aparte.

Por qué el ejecutable oficial y no los bindings de Python en un proceso auxiliar: es un solo binario
verificable con el SHA-256 publicado en su release, ya es un proceso independiente (cancelar es
terminarlo y su memoria vuelve al sistema al salir) y no obliga a arrancar un segundo intérprete
empaquetado. typst-py (62 MB instalado) no puede cancelarse a mitad y conserva sus cachés en memoria.

Dónde se busca, en orden: ``PYGEBRA_TYPST`` (diagnóstico y pruebas), junto a la app empaquetada
(``<_internal>/typst/typst.exe``) y en ``build/typst/<versión>/`` del repositorio, donde lo deja
``scripts/obtener_typst.py``. Nunca se descarga nada al exportar.

Cada compilación usa solo las fuentes de ``recursos/fuentes`` (``--ignore-system-fonts`` y
``--ignore-embedded-fonts``), no admite paquetes externos y no puede leer fuera de su carpeta (``--root``).
"""

import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

VERSION = "0.15.1"
RECURSOS = Path(__file__).resolve().parent / "recursos"
FUENTES = RECURSOS / "fuentes"
PLANTILLA = RECURSOS / "plantilla.typ"
RAIZ_PROYECTO = Path(__file__).resolve().parents[4]
_PLATAFORMAS = {"win32": ("x86_64-pc-windows-msvc", "typst.exe"), "linux": ("x86_64-unknown-linux-musl", "typst")}


class MotorNoDisponible(RuntimeError):
    """No se encontró el compilador fijado (instalación incompleta o entorno de desarrollo sin preparar)."""


class Cancelado(RuntimeError):
    """La compilación se canceló (otra la reemplazó o la persona pulsó Cancelar)."""


class ErrorDeComposicion(RuntimeError):
    """Typst rechazó el documento: es un fallo de PyGebra, nunca de los datos de la persona."""


class Desborde(ErrorDeComposicion):
    """Algo no cabe en el papel ni partido ni reducido al mínimo legible (``<desborde>`` de la plantilla).

    Suele ser un número de muchas cifras, que no se parte. El PDF quedaría con contenido fuera de la página:
    no se publica, y el mensaje dice dónde está para poder exportar sin esa resolución.
    """

    def __init__(self, cuantos, lugar=""):
        self.cuantos, self.lugar = cuantos, lugar
        donde = f"En «{lugar}», una" if lugar else "Una"
        super().__init__(
            f"{donde} fórmula, tabla o matriz no cabe en el ancho del papel, ni partida en sus términos ni reducida "
            "al tamaño mínimo legible (suele deberse a un número de muchas cifras, que no se parte). Para no entregar "
            "un PDF con contenido fuera de la página, no se generó. El diseño Compacto en papel Carta es el más "
            "ancho; si tampoco cabe, exporta sin esa resolución. El cuaderno no cambió.")


_DESBORDE = re.compile(r"PYGEBRA-DESBORDE (\d+) EN ([^\r\n]*)")


@dataclass
class Medida:
    segundos: float
    memoria_pico: int | None  # bytes del proceso auxiliar (Windows); None donde no se mide


def ejecutable():
    """La ruta del compilador fijado; ``MotorNoDisponible`` si no está."""
    explicito = os.environ.get("PYGEBRA_TYPST")
    if explicito:
        ruta = Path(explicito)
        if ruta.is_file():
            return ruta
        raise MotorNoDisponible(f"PYGEBRA_TYPST apunta a un archivo inexistente: {ruta}")
    plataforma, nombre = _PLATAFORMAS.get(sys.platform, (None, "typst"))
    candidatas = []
    if getattr(sys, "frozen", False):
        candidatas.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "typst" / nombre)
    if plataforma:
        candidatas.append(RAIZ_PROYECTO / "build" / "typst" / VERSION / plataforma / nombre)
    for ruta in candidatas:
        if ruta.is_file():
            return ruta
    raise MotorNoDisponible("No se encontró el compilador de PDF de PyGebra. En desarrollo, ejecuta "
                            "«uv run python scripts/obtener_typst.py»; en la app instalada, reinstálala.")


def orden(carpeta, entrada="documento.typ", salida="documento.pdf"):
    """La línea de órdenes de una compilación aislada en ``carpeta``."""
    vacia = carpeta / "_sin_paquetes"
    return [str(ejecutable()), "compile", "--root", str(carpeta), "--ignore-system-fonts", "--ignore-embedded-fonts",
            "--font-path", str(FUENTES), "--package-path", str(vacia), "--package-cache-path", str(vacia),
            "--diagnostic-format", "short", str(carpeta / entrada), str(carpeta / salida)]


def _entorno():
    # Ninguna variable TYPST_* de la máquina cambia fuentes, raíz o paquetes de la exportación.
    return {clave: valor for clave, valor in os.environ.items() if not clave.upper().startswith("TYPST_")}


def _memoria_pico(proceso):
    """Pico de memoria (bytes) del proceso auxiliar ya terminado; solo en Windows."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class Contadores(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]

    contadores = Contadores()
    contadores.cb = ctypes.sizeof(Contadores)
    try:
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
        ok = psapi.GetProcessMemoryInfo(int(proceso._handle), ctypes.byref(contadores), contadores.cb)
    except (OSError, AttributeError):
        return None
    return int(contadores.PeakWorkingSetSize) if ok else None


def compilar(carpeta, cancelar, limite=180.0):
    """Compila ``carpeta/documento.typ`` en ``documento.pdf`` y devuelve la ``Medida``.

    ``cancelar`` es un ``threading.Event``: al activarse, el proceso se termina y se lanza ``Cancelado``.
    Superar ``limite`` segundos también lo termina (``ErrorDeComposicion``).
    """
    (carpeta / "_sin_paquetes").mkdir(exist_ok=True)
    opciones = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    inicio = time.perf_counter()
    proceso = subprocess.Popen(orden(carpeta), stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                               cwd=carpeta, env=_entorno(), **opciones)
    try:
        while True:
            try:
                salida, errores = proceso.communicate(timeout=0.05)
                break
            except subprocess.TimeoutExpired:
                if cancelar.is_set():
                    raise Cancelado()
                if time.perf_counter() - inicio > limite:
                    raise ErrorDeComposicion(f"La composición superó {int(limite)} s.")
        memoria = _memoria_pico(proceso)
    finally:
        if proceso.poll() is None:
            proceso.kill()
            proceso.communicate()
    if proceso.returncode != 0:
        texto = errores.decode("utf-8", "replace").strip()
        if desborde := _DESBORDE.search(texto):
            raise Desborde(int(desborde.group(1)), desborde.group(2).strip())
        raise ErrorDeComposicion(texto[-2000:] or "Typst terminó con un error.")
    return Medida(round(time.perf_counter() - inicio, 3), memoria)


def consultar(carpeta, selector):
    """``typst query`` sobre ``carpeta/documento.typ``: la lista de valores de ``selector`` (p. ej. «<desborde>»).

    Lo usan las pruebas y los ejemplos para comprobar que nada quedó por debajo del mínimo legible. Con
    ``desbordes=listar`` la plantilla no detiene la consulta si los hay: los devuelve para diagnosticarlos.
    """
    import json

    vacia = carpeta / "_sin_paquetes"
    vacia.mkdir(exist_ok=True)
    opciones = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
    resultado = subprocess.run(
        [str(ejecutable()), "query", "--root", str(carpeta), "--ignore-system-fonts", "--ignore-embedded-fonts",
         "--font-path", str(FUENTES), "--package-path", str(vacia), "--package-cache-path", str(vacia),
         "--input", "desbordes=listar", "--field", "value", str(carpeta / "documento.typ"), selector],
        capture_output=True, text=True, encoding="utf-8", cwd=carpeta, env=_entorno(), **opciones)
    if resultado.returncode != 0:
        raise ErrorDeComposicion(resultado.stderr.strip()[-2000:])
    return json.loads(resultado.stdout or "[]")

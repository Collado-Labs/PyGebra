"""Un presentador por ruta de ``registro.ADAPTADORES``: convierte el resultado guardado en bloques.

Firma común: ``presentar(datos, documento, ctx) -> list[bloque]``. ``datos`` es el resultado leído con
su significado histórico (``servicio.leer``); ``documento`` aporta la entrada original y las muestras de
la gráfica; ``ctx`` (``modelo.Contexto``) el nivel, si se incluyen gráficas y dónde avisar. Ningún
presentador llama a un motor matemático: solo leen lo guardado. ``tests/test_exportacion.py`` exige
un presentador por cada ruta registrada.
"""

from ...catalogo import HERRAMIENTAS_VECTORIALES
from ...resoluciones import registro
from ...resoluciones.servicio import nombre_por_defecto
from . import analisis, calculo, conjuntos, estadistica, iterativos, matrices, numeracion, raices, sistemas

PRESENTADORES = {
    "derivadas-funciones": calculo.presentar,
    "limites-funciones": calculo.presentar,
    "integrales-indefinidas": calculo.presentar,
    "integrales-definidas": calculo.presentar,
    "ecuaciones-ordinarias": analisis.presentar,
    "tabla-frecuencias": estadistica.frecuencias,
    "reduccion-filas": sistemas.reduccion_filas,
    "ecuaciones-matriciales": sistemas.ecuaciones_matriciales,
    "independencia-lineal": sistemas.independencia,
    "matriz-inversa": matrices.inversa,
    "determinantes": matrices.determinantes,
    "operaciones-matrices": matrices.operaciones,
    "biseccion": raices.presentar,
    "regla-falsa": raices.presentar,
    "newton-raphson": raices.presentar,
    "secante": raices.presentar,
    "metodos-iterativos": iterativos.presentar,
    "relaciones-conjuntos": conjuntos.relaciones,
    "cardinalidades-conjuntos": conjuntos.cardinalidades,
    **{h.id: analisis.presentar for h in HERRAMIENTAS_VECTORIALES},
    "conversion-bases": numeracion.bases,
    "conversion-romanos": numeracion.romanos,
}

_METODOS_RAICES = {"biseccion": "Bisección", "regla_falsa": "Regla falsa", "newton_raphson": "Newton-Raphson",
                   "secante": "Secante"}


def metodo(referencia):
    """El rótulo de la resolución: la herramienta y, si reúne varios, el método usado."""
    datos, doc = referencia.get("datos") or {}, referencia.get("documento") or {}
    herramienta = (doc.get("herramienta") or {}).get("nombre") or referencia.get("herramienta_nombre", "")
    if not isinstance(datos, dict):
        return herramienta
    if "titulo_resultado" in datos:
        return f"{herramienta} · {datos['titulo_resultado']}"
    if "datos_raices" in datos:
        return _METODOS_RAICES.get(datos["datos_raices"].get("metodo"), herramienta)
    if "iterativos" in datos:
        return f"{herramienta} · " + " y ".join(x["metodo"] for x in datos["iterativos"]["metodos"])
    r = datos.get("resultado")
    if isinstance(r, dict) and r.get("titulo_metodo"):
        return f"{herramienta} · {r['titulo_metodo']}"
    if isinstance(r, dict) and r.get("titulo") and referencia.get("ruta") in ("conversion-bases", "conversion-romanos"):
        return f"{herramienta} · {r['titulo']}"
    return herramienta


def nombre_propio(referencia):
    """El nombre de la resolución solo si la persona lo cambió: el automático no aporta en el papel."""
    doc = referencia.get("documento") or {}
    adaptador = registro.ADAPTADORES.get(referencia.get("ruta"))
    base = (adaptador and adaptador.nombre) or (doc.get("herramienta") or {}).get("nombre", "")
    automatico = nombre_por_defecto(base, doc.get("entrada") or {}) if doc else ""
    return "" if referencia.get("nombre") == automatico else (referencia.get("nombre") or "")

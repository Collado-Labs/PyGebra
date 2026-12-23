"""Modelo editorial: bloques neutrales que la escritura compone, sin conocer el motor.

Un bloque es un dict con «tipo»: seccion, ejercicio, resolucion, parrafo, formula, sistema, pasos,
operaciones, tabla, grafica, resultado, aviso o etiqueta. Las partes de un párrafo son textos (datos
del usuario o de PyGebra, nunca código) o nodos de ``matematica``.

El contenido ancho se resuelve en dos tiempos: aquí se estiman anchos y se parten las matrices y
tablas que no pueden caber (por columnas, con el rótulo de cada tramo); la plantilla mide lo demás y
lo ajusta sin bajar del mínimo legible.

Niveles: «completo» (todo lo guardado), «esencial» (planteamiento, operaciones sin matrices
intermedias, primeras y últimas iteraciones, resultado) y «respuestas» (planteamiento y resultado).
Ningún nivel inventa pasos; lo omitido se dice.
"""

import hashlib
import logging
from dataclasses import dataclass, field

from ..resoluciones import registro
from . import matematica as m
from .matematica import M

LOG = logging.getLogger(__name__)
COMPLETO, ESENCIAL, RESPUESTAS = "completo", "esencial", "respuestas"
NIVELES = (COMPLETO, ESENCIAL, RESPUESTAS)
# Ancho útil (cm) con el que se decide partir: el menor de los diseños y papeles, con holgura.
ANCHO_UTIL = 15.6
CM_POR_CIFRA = 0.185
RELACIONES = frozenset({"=", "≈", "←", "→"})


def p(*partes):
    return {"tipo": "parrafo", "partes": [x for x in partes if x is not None]}


def formula(*nodos):
    return {"tipo": "formula", "math": M(*nodos)}


def sistema(ecuaciones):
    return {"tipo": "sistema", "ecuaciones": list(ecuaciones)}


def etiqueta(texto):
    return {"tipo": "etiqueta", "texto": texto}


def aviso(texto, nivel="info"):
    return {"tipo": "aviso", "nivel": nivel, "texto": texto}


# El estado de un resultado se dice con palabras (el rótulo) y se refuerza con el trazo, nunca solo con color.
ESTADOS_RESULTADO = ("exacto", "aproximado", "sin_certificar", "sin_convergencia", "historico")


def resultado(*bloques, estado="exacto", rotulo="Resultado", partir=False):
    """El recuadro del resultado. ``estado``: exacto (matemática exacta), aproximado (aproximación numérica
    con su criterio cumplido), sin_certificar, sin_convergencia o historico (veredicto del cálculo anterior)."""
    assert estado in ESTADOS_RESULTADO, estado
    return {"tipo": "resultado", "bloques": [b for b in bloques if b is not None], "estado": estado, "rotulo": rotulo, "partir": partir}


def anidado(*bloques):
    """Un cálculo dentro de otro (el menor de un menor): sangrado con un filete, para que sus nombres no se
    confundan con los del cálculo que lo contiene."""
    return {"tipo": "anidado", "bloques": [b for b in bloques if b is not None]}


def nota(nivel, *partes):
    """Una advertencia o limitación dentro de un resultado: sin marco propio, con su rótulo."""
    return {"tipo": "nota", "nivel": nivel, "partes": [x for x in partes if x is not None]}


def grafica(archivo, pie, ancho=86):
    return {"tipo": "grafica", "archivo": archivo, "pie": pie, "ancho": ancho}


# ---- Anchos estimados ----

def ancho(nodo):
    """Ancho aproximado de un nodo en cifras (una cifra ≈ 0,2 cm a 10,5 pt)."""
    tipo = nodo[0]
    if tipo in ("num", "txt"):
        return len(nodo[1]) * (1 if tipo == "num" else 0.9)
    if tipo == "var":
        return 1 + (0.7 * len(nodo[2]) if nodo[2] else 0)
    if tipo == "op":
        return 1.0 if nodo[1] in ("−", "+") else 1.6
    if tipo == "frac":
        return max(ancho(nodo[1]), ancho(nodo[2])) * 0.62 + 0.3
    if tipo in ("sup", "sub"):
        return ancho(nodo[1]) + 0.7 * ancho(nodo[2])
    if tipo == "row":
        return sum(ancho(n) for n in nodo[1] if n is not None)
    if tipo == "paren":
        return ancho(nodo[1]) + 1.2
    if tipo in ("sqrt", "abs"):
        return ancho(nodo[1]) + 1.5
    if tipo == "fn":
        return len(nodo[1]) + ancho(nodo[2]) + 1.5
    if tipo == "fnombre":
        return len(nodo[1])
    if tipo == "sci":
        return ancho(nodo[1]) + 4.5
    if tipo == "mat":
        return sum(_anchos_columnas(nodo)) + 1.4 * len(nodo[1][0]) + 1.5
    return 2


def _anchos_columnas(nodo):
    return [max(ancho(f[j]) for f in nodo[1]) for j in range(len(nodo[1][0]))]


def cm(nodo):
    return ancho(nodo) * CM_POR_CIFRA


def partir_matriz(nodo, prefijo=None, disponible=ANCHO_UTIL):
    """Una matriz que no cabe se reparte por columnas: cada tramo dice qué columnas lleva.

    Devuelve bloques: una fórmula si cabe entera; si no, una etiqueta y una fórmula por tramo. La línea
    de una matriz aumentada queda en el tramo que la contiene.
    """
    entero = M(prefijo, ("op", "=") if prefijo else None, nodo)
    if cm(entero) <= disponible:
        return [formula(entero)]
    anchos = [a * CM_POR_CIFRA + 0.3 for a in _anchos_columnas(nodo)]
    tramos, actual, suma = [], [], 1.2 + (cm(prefijo) + 0.6 if prefijo else 0)
    for j, a in enumerate(anchos):
        if actual and suma + a > disponible:
            tramos.append(actual)
            actual, suma = [], 1.2 + (cm(prefijo) + 0.6 if prefijo else 0)
        actual.append(j)
        suma += a
    tramos.append(actual)
    filas, barra = nodo[1], nodo[2]
    bloques = []
    for columnas in tramos:
        local = [[fila[j] for j in columnas] for fila in filas]
        barra_local = barra - columnas[0] if barra and columnas[0] < barra <= columnas[-1] else None
        desde, hasta = columnas[0] + 1, columnas[-1] + 1
        bloques.append(etiqueta(f"Columnas {desde} a {hasta} de {len(filas[0])}" if hasta > desde
                                else f"Columna {desde} de {len(filas[0])}"))
        bloques.append(formula(M(prefijo, ("op", "=") if prefijo else None, ("mat", local, barra_local))))
    return bloques


def juntas(*pares):
    """Varias igualdades «nombre = matriz» en una fórmula si caben; si no, cada una por su lado (partida si hace falta)."""
    nodos = [M(nombre, ("op", "="), valor) for nombre, valor in pares]
    if sum(cm(n) for n in nodos) + 1.2 * (len(nodos) - 1) <= ANCHO_UTIL:
        fila = []
        for i, nodo in enumerate(nodos):
            fila += ([("txt", ",  ")] if i else []) + [nodo]
        return [formula(*fila)]
    return [b for nombre, valor in pares for b in partir_matriz(valor, nombre)]


def _grupos(anchos, fijas):
    """Columnas (fuera de ``fijas``) repartidas en grupos que caben junto a las ``fijas``; cada grupo, ordenado."""
    base = sum(anchos[j] for j in fijas)
    grupos, actual, suma = [], [], base
    for j in (j for j in range(len(anchos)) if j not in fijas):
        if actual and suma + anchos[j] > ANCHO_UTIL:
            grupos.append(actual)
            actual, suma = [], base
        actual.append(j)
        suma += anchos[j]
    grupos.append(actual)
    return [sorted(set(fijas) | set(g)) for g in grupos]


def tabla(encabezado, filas, fijas=1, holgura=1.0, contexto=None):
    """Una tabla; si es más ancha que la página, se reparte en grupos de columnas que repiten las ``fijas``.

    ``holgura`` > 1 tolera un ancho estimado algo mayor sin partirla: la tabla sale entera y la plantilla la mide
    y, solo si hace falta, la reduce (nunca por debajo del mínimo legible).

    Con ``contexto`` (índices de las columnas que identifican una fila: n y la aproximación), la decisión no la
    toma esta estimación sino la medida real de Typst: la tabla sale entera si cabe al mínimo legible y si no, en
    grupos que repiten ese contexto junto a cada medida y criterio (RPDF-08)."""
    columnas = len(encabezado)
    anchos = []
    for j in range(columnas):
        celdas = [encabezado[j]] + [f[j] for f in filas[:60]]
        anchos.append(max((len(c) * 0.9 if isinstance(c, str) else ancho(c)) for c in celdas) * 0.85 * CM_POR_CIFRA + 0.45)
    entera = {"tipo": "tabla", "encabezado": list(encabezado), "filas": [list(f) for f in filas],
              "ancha": sum(anchos) > 0.8 * ANCHO_UTIL}
    if contexto is not None and sum(anchos) > ANCHO_UTIL:
        return [{**entera, "partes": _grupos(anchos, tuple(contexto))}]
    if sum(anchos) <= ANCHO_UTIL * holgura:
        return [entera]
    grupos = _grupos(anchos, tuple(range(fijas)))
    bloques = []
    for i, indices in enumerate(grupos, 1):
        bloques.append(etiqueta(f"Parte {i} de {len(grupos)} de la tabla"))
        bloques.append({"tipo": "tabla", "encabezado": [encabezado[j] for j in indices],
                        "filas": [[f[j] for j in indices] for f in filas]})
    return bloques


# ---- Contexto de una exportación ----

@dataclass
class Contexto:
    nivel: str = COMPLETO
    graficas: bool = True
    recursos: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)
    lugar: str = ""

    def recurso(self, contenido, extension="svg"):
        """Registra un archivo que la composición necesita; su nombre es su huella (estable y sin repetidos)."""
        ruta = f"graficas/{hashlib.sha256(contenido.encode('utf-8')).hexdigest()[:16]}.{extension}"
        self.recursos[ruta] = contenido
        return ruta

    def avisar(self, texto):
        """Algo que conviene saber antes de guardar («Antes de guardar» en la página de exportación)."""
        self.avisos.append(f"{self.lugar}: {texto}" if self.lugar else texto)


def pasos(lista, barra, ctx, operacion=m.operacion_fila):
    """Operaciones elementales: con su matriz en Completo, en lista en Esencial, nada en Respuestas."""
    if ctx.nivel == RESPUESTAS or not lista:
        return []
    if ctx.nivel == ESENCIAL:
        return [etiqueta("Operaciones elementales"),
                {"tipo": "operaciones", "lista": [operacion(paso["operacion"]) for paso in lista]}]
    matrices = [m.matriz(paso["despues"], barra) for paso in lista]
    mayor = max(cm(x) for x in matrices)
    if mayor > ANCHO_UTIL:
        # Pasos con matrices que no caben ni solas: una por fila, partidas por columnas.
        bloques = [etiqueta("Procedimiento")]
        for paso, matriz_paso in zip(lista, matrices):
            bloques.append(p(f"Paso {paso['numero']}: ", operacion(paso["operacion"])))
            bloques += partir_matriz(matriz_paso)
        return bloques
    # Cuántas columnas caben lo decide la escritura, que conoce el diseño; aquí solo el ancho mayor.
    return [etiqueta("Procedimiento"), {"tipo": "pasos", "ancho": mayor, "pasos": [
        {"numero": paso["numero"], "operacion": operacion(paso["operacion"]), "matriz": matriz_paso}
        for paso, matriz_paso in zip(lista, matrices)]}]


def recortar_filas(filas, ctx, primera_columna=0):
    """Esencial conserva las tres primeras y las tres últimas iteraciones y dice cuáles omite."""
    if ctx.nivel != ESENCIAL or len(filas) <= 8:
        return filas, None
    desde, hasta = filas[3][primera_columna], filas[-4][primera_columna]
    marca = [("txt", "⋮")] * len(filas[0])
    nota = p(f"Se omiten las iteraciones {desde[1] if isinstance(desde, tuple) else desde} a "
             f"{hasta[1] if isinstance(hasta, tuple) else hasta}; el nivel Completo las incluye todas.")
    return filas[:3] + [marca] + filas[-3:], nota


# ---- Documento ----

ESTADOS = {
    "danado": "Esta resolución no se puede leer (registro dañado). Sigue en el cuaderno; el resto del documento está completo.",
    "futuro": "Esta resolución se guardó con una versión más reciente de PyGebra y esta versión no la interpreta.",
    "antiguo": "Esta resolución es de un formato anterior que esta versión no sabe mostrar tal como se calculó.",
    "sin_herramienta": "La herramienta de esta resolución ya no existe en esta versión.",
    "inexistente": "La resolución ya no está en el cuaderno.",
}


@dataclass
class Opciones:
    titulo: str = ""
    autor: str = ""
    institucion: str = ""
    nivel: str = COMPLETO
    diseno: str = "editorial"
    papel: str = "carta"
    portada: bool = True
    indice: bool = True
    graficas: bool = True
    fecha: str = ""


def documento(arbol, opciones):
    """El documento editorial de un árbol de ``fuente`` (proyecto, selección o resolución).

    Devuelve ``{"meta", "bloques", "recursos", "avisos"}``. Una resolución que no se puede leer, una
    herramienta sin presentación o un ejercicio sin resoluciones producen un aviso visible en su lugar;
    nada se omite en silencio.
    """
    from .presentadores import PRESENTADORES, metodo, nombre_propio

    ctx = Contexto(nivel=opciones.nivel, graficas=opciones.graficas)
    bloques, ejercicios, resoluciones = [], 0, 0
    for grupo in arbol["grupos"]:
        if grupo.get("seccion"):
            bloques.append({"tipo": "seccion", "titulo": grupo["seccion"]["titulo"]})
        for ejercicio in grupo["ejercicios"]:
            ejercicios += 1
            numero = ejercicio.get("numero") or ""
            ctx.lugar = f"Ejercicio {numero}" if numero else (ejercicio.get("nombre") or "Ejercicio")
            if not ejercicio.get("sin_encabezado"):
                bloques.append({"tipo": "ejercicio", "numero": numero, "titulo": ejercicio.get("nombre") or "",
                                "enunciado": ejercicio.get("enunciado") or ""})
            if not ejercicio["resoluciones"]:
                bloques.append(aviso("Este ejercicio todavía no tiene resoluciones incluidas."))
                ctx.avisar("no tiene resoluciones incluidas")
            for referencia in ejercicio["resoluciones"]:
                resoluciones += 1
                bloques += _resolucion(referencia, ctx, PRESENTADORES, metodo, nombre_propio)
    meta = {"titulo": opciones.titulo or arbol.get("titulo") or "Documento", "autor": opciones.autor,
            "institucion": opciones.institucion, "fecha": opciones.fecha, "ejercicios": ejercicios,
            "resoluciones": resoluciones}
    return {"meta": meta, "bloques": bloques, "recursos": ctx.recursos, "avisos": ctx.avisos}


CLAVES_ADVERTENCIA = ("advertencias", "advertencia")


def advertencias(datos, ctx):
    """Las advertencias que una herramienta guarde con su resultado, sin interpretarlas.

    Mira las claves ``advertencias``/``advertencia`` del resultado y de cada método o fila guardados.
    Así, cuando un motor añada advertencias (dominio, convergencia, cotas), el PDF las muestra tal cual
    sin que el exportador conozca el algoritmo. Ningún texto se inventa ni se reformula.
    """
    encontradas = []

    def recoger(valor):
        if isinstance(valor, dict):
            for clave in CLAVES_ADVERTENCIA:
                texto = valor.get(clave)
                for t in ([texto] if isinstance(texto, str) else texto if isinstance(texto, (list, tuple)) else ()):
                    if isinstance(t, str) and t.strip() and t not in encontradas:
                        encontradas.append(t.strip())
            for hijo in valor.values():
                if isinstance(hijo, (dict, list)):
                    recoger(hijo)
        elif isinstance(valor, list):
            for hijo in valor[:50]:
                if isinstance(hijo, (dict, list)):
                    recoger(hijo)

    recoger(datos)
    for texto in encontradas:
        ctx.avisar(texto[0].lower() + texto[1:] if texto[:1].isupper() and texto[1:2].islower() else texto)
    return [aviso(texto, "advertencia") for texto in encontradas]


def _resolucion(referencia, ctx, presentadores, metodo, nombre_propio):
    doc = referencia.get("documento") or {}
    herramienta = (doc.get("herramienta") or {}).get("nombre") or referencia.get("herramienta_nombre") or referencia["herramienta"]
    propio = nombre_propio(referencia)
    detalle = " · ".join(x for x in (propio, referencia.get("fecha_texto", "")) if x)
    bloques = [{"tipo": "resolucion", "herramienta": metodo(referencia) or herramienta, "detalle": detalle}]
    estado = referencia["estado_lectura"]
    if estado != "abierta":
        ctx.avisar(ESTADOS[estado].split(".")[0].lower())
        return bloques + [aviso(ESTADOS[estado], "error")]
    presentar = presentadores.get(referencia["ruta"])
    if presentar is None:
        # La prueba de paridad con registro.ADAPTADORES impide llegar aquí en una versión publicada.
        ctx.avisar("una herramienta sin presentación editorial")
        return bloques + [aviso("Esta herramienta aún no tiene presentación editorial.", "error"), p(registro.resumen_lectura(doc))]
    try:
        return bloques + presentar(referencia["datos"], doc, ctx) + advertencias(referencia["datos"], ctx)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError, ArithmeticError):
        # Un dato guardado con una forma inesperada, o una magnitud que no se puede representar (ArithmeticError:
        # desbordes y divisiones, RPDF-06), no tumba el documento: se dice dónde, en su lugar, y queda en el registro.
        LOG.exception("No se pudo presentar la resolución %s (%s).", referencia.get("id"), referencia.get("ruta"))
        ctx.avisar("una resolución no se pudo componer y se indica en el documento")
        return bloques + [aviso("Esta resolución no se pudo componer en el PDF. Sigue intacta en el cuaderno y se "
                                "puede abrir en su herramienta.", "error"), p(registro.resumen_lectura(doc))]

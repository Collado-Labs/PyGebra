"""Qué guarda cada herramienta en el cuaderno y cómo se vuelve a abrir.

El middleware es genérico; las particularidades viven aquí, una entrada por ruta Django.
Para incorporar una herramienta basta con añadir su ``Adaptador``:

- ``claves``: claves del contexto de la plantilla que forman el resultado. Deben ser datos
  (lo que entrega su servicio), codificables por ``contrato.codificar``.
- ``nombre``: el método, cuando una herramienta reúne varios en rutas distintas.
- ``principal``: la clave cuya presencia indica que hubo un resultado.
- ``esquema``: súbelo cuando cambie la forma o el significado del resultado archivado.
  Los documentos anteriores sin lector se abren con su entrada y ofrecen calcular de nuevo.
- ``anteriores``: ``{esquema: función}`` que lee el resultado de un esquema anterior con el
  significado con el que se calculó (nunca recalcula). Encadena hasta el esquema actual.
- ``ignorar``: campos de presentación que no cambian la matemática (no cuentan en la huella).
- ``formulario(form_de_la_vista, datos, resultado)``: el formulario de la página reabierta.
  Por defecto, el mismo tipo de formulario ligado a los datos guardados.
- ``preparar(contexto)``: lo que se guarda de cada clave cuando no basta con copiarla (quitar
  objetos que no son datos, como los nodos del AST de Operaciones).
- ``errores_parciales``: un resultado se guarda aunque el formulario marque errores en
  algunas filas (expresiones múltiples).
- ``por_consulta``: la vista sabe rellenar su editor desde la consulta GET (Conjuntos).
- ``resumen(contexto)``: respuesta general sin recortar, también para buscar.
- ``destacar(resultado, general)``: respuesta preferente de la ficha cuando hay varias.
- ``entrada(contexto, entrada)``: la entrada que se archiva cuando el POST lleva más de lo que hace
  falta (el texto completo de un CSV) o conviene guardarla por elementos.
- ``editables``: claves del resultado que la persona decide después de calcular (su interpretación,
  los colores de una gráfica).
  Se cambian en la misma resolución con ``Almacen.editar_resultado`` y no cuentan en la huella.
- ``grafica(contexto)``: muestras que la página pide aparte y la exportación necesitará.

``docs/resoluciones.md`` explica cómo registrar una herramienta nueva.
"""

import hashlib
import math
from dataclasses import dataclass, field
from typing import Callable

from ..catalogo import HERRAMIENTAS_VECTORIALES
from . import contrato


LIMITE_RESUMEN = 160
VER_COMPLETO = "Ver resultado completo"


def abreviar_en_medio(texto, limite):
    """Dos preguntas largas suelen empezar igual y distinguirse al final: se ven las dos puntas. Si solo
    cambian en lo que se omite, la marca final, calculada del texto entero, las distingue."""
    if len(texto) <= limite:
        return texto
    marca = f" [{hashlib.sha256(texto.encode('utf-8')).hexdigest()[:6]}]"
    limite -= len(marca)
    inicio = (limite - 1) // 2
    return f"{texto[:inicio].rstrip()}…{texto[-(limite - 1 - inicio):].lstrip()}{marca}"


def _abreviar(texto, resultado):
    """Una fórmula cabe entera o se remite a la hoja, sin adivinar dónde termina un término."""
    if len(texto) <= LIMITE_RESUMEN:
        return texto
    titulo = resultado.get("titulo") if isinstance(resultado, dict) else None
    breve = f"{titulo} • {VER_COMPLETO}" if titulo else VER_COMPLETO
    return breve if len(breve) <= LIMITE_RESUMEN else VER_COMPLETO


def _ligado(form, datos, resultado):
    return type(form)(datos)


def _numero(valor):
    """Lectura breve de un float para el resumen; el documento guarda todas sus cifras."""
    return f"{valor:.10g}" if isinstance(valor, float) else str(valor)


@dataclass(frozen=True)
class Adaptador:
    claves: tuple[str, ...]
    # Nombre del método cuando la herramienta reúne varios (Métodos cerrados → Bisección).
    nombre: str | None = None
    principal: str = "resultado"
    esquema: int = 1
    ignorar: frozenset = frozenset()
    formulario: Callable = _ligado
    por_consulta: bool = False
    resumen: Callable = field(default=lambda contexto: "")
    grafica: Callable | None = None
    preparar: Callable | None = None
    errores_parciales: bool = False
    anteriores: dict = field(default_factory=dict)
    destacar: Callable | None = None
    entrada: Callable | None = None
    editables: tuple[str, ...] = ()

    def es_valida(self, contexto):
        """Hubo resultado, no espera una confirmación de costo y el formulario no tiene errores."""
        form = contexto.get("form")
        if not contexto.get(self.principal) or contexto.get("confirmacion"):
            return False
        return self.errores_parciales or not (form and form.errors)

    def datos(self, contexto):
        """Las claves del resultado tal como se guardan."""
        if self.preparar is not None:
            return self.preparar(contexto)
        return {clave: contexto.get(clave) for clave in self.claves}

    def lee(self, esquema):
        """Si un documento de ese esquema se puede mostrar tal como se calculó."""
        return esquema == self.esquema or (isinstance(esquema, int) and esquema < self.esquema and all(
            version in self.anteriores for version in range(esquema, self.esquema)))

    def actualizar(self, resultado, esquema):
        """El resultado de un esquema anterior en la forma actual, con su significado histórico."""
        for version in range(esquema, self.esquema):
            resultado = self.anteriores[version](resultado)
        return resultado

    def textos(self, contexto):
        """Ficha y respuesta general de la misma resolución, sin ejecutar el motor."""
        try:
            general = str(self.resumen(contexto) or "")
            resultado = contexto.get("resultado")
            ficha = self.destacar(resultado, general) if self.destacar else general
            return _abreviar(ficha, resultado), general
        except (KeyError, TypeError, AttributeError, IndexError, ValueError):
            return "", ""

    def resumir(self, contexto):
        return self.textos(contexto)[0]

    def graficar(self, contexto):
        if self.grafica is None:
            return None
        try:
            return self.grafica(contexto)
        except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
            return None


# ---- Particularidades ----

def _resumen_raiz(clave):
    def resumir(contexto):
        r = contexto["resultado"]
        if r.get("convergio"):
            prefijo = "Sin certificar · " if r.get("clasificacion") == "aproximacion_sin_certificar" else ""
            return f"{prefijo}x ≈ {_numero(r[clave])}"
        return r.get("mensaje", "")
    return resumir


def _grafica_raices(contexto):
    # Los lectores del contrato y los presentadores del PDF solo necesitan datos archivados.
    from ..servicios_raices import grafica_inicial

    return grafica_inicial(contexto["form"].funcion_real, contexto["datos_raices"])


def _determinante(form, datos, resultado):
    # El método ya estaba elegido cuando se calculó: la página reabierta lo muestra así.
    return type(form)(datos, elegir=True)


def _conjuntos(form, datos, resultado):
    """La vista ya armó el editor desde la consulta; solo falta el punto de la recta."""
    form.initial["punto"] = datos.get("punto", "")
    return form


def _resumen_bases(contexto):
    r = contexto["resultado"]
    return f"{r['origen']} = " + " = ".join(fila["destino"] for fila in r["resultados"])


def _preparar_expresiones(contexto):
    """Cada fila conserva su expresión, su resultado estructurado o su error; el nodo del AST no."""
    return {
        "resultados": [{clave: valor for clave, valor in fila.items() if clave != "nodo"}
                       for fila in contexto["resultados"]],
        "resultado": contexto.get("resultado"), "hay_resultados": contexto.get("hay_resultados"),
    }


def _expresiones(form, datos, resultado):
    """Los errores de evaluación de cada fila los añade la vista al calcular: se reponen igual."""
    form = type(form)(datos)
    form.full_clean()
    for fila in resultado.get("resultados") or ():
        if fila.get("error") and fila["indice"] < len(form.expresiones):
            campo = form.expresiones[fila["indice"]].name
            if fila["error"] not in form.errors.get(campo, ()):
                form.add_error(campo, fila["error"])
    return form


def _resumen_expresiones(contexto):
    filas = contexto["resultados"]
    validas = [f for f in filas if f["resultado"] is not None]
    if len(filas) == 1:
        return validas[0]["resultado"].get("igualdad") or validas[0]["expresion"]
    errores = len(filas) - len(validas)
    texto = f"{len(validas)} de {len(filas)} expresiones resueltas"
    return texto if errores else f"{len(filas)} expresiones resueltas"


def _raices_v1(resultado):
    """Antes de los criterios relativos (#167) toda parada era absoluta: se lee así, sin recalcular."""
    historico = {"criterio": "absoluto", "valor_criterio": None}
    if isinstance(resultado.get("resultado"), dict):
        resultado["resultado"] = historico | resultado["resultado"]
    datos = resultado.get("datos_raices")
    if isinstance(datos, dict) and isinstance(datos.get("resultado"), dict):
        datos["resultado"] = historico | datos["resultado"]
    return resultado


def _raices_v2(resultado):
    """Marca la lectura histórica sin reescribir las afirmaciones guardadas."""
    datos = resultado.get("datos_raices")
    if isinstance(datos, dict):
        datos["certificacion_historica"] = True
    return resultado


def _raiz(nombre, extra, aproximacion):
    """Los cuatro métodos de raíces comparten resultado, datos de la gráfica y muestras.

    Esquema 4: la curva archivada corresponde al encuadre inicial visible.
    Conserva la evidencia y las cotas calculadas desde el esquema 3.
    """
    return Adaptador(("resultado", "datos_raices", extra), nombre=nombre, esquema=4,
                     anteriores={1: _raices_v1, 2: _raices_v2, 3: lambda r: r},
                     resumen=_resumen_raiz(aproximacion), grafica=_grafica_raices)


def _iterativos_v1(resultado):
    """Se conserva la parada registrada antes de verificar la compatibilidad algebraica."""
    resultado["iterativos"]["clasificacion_historica"] = True
    datos = resultado.get("datos_iterativos")
    if isinstance(datos, dict) and isinstance(datos.get("resultado"), dict):
        datos["resultado"]["clasificacion_historica"] = True
    return resultado


def _edo_v1(datos):
    """Conserva el resultado previo al cambio de lectura de y y sus derivadas."""
    return datos | {"lectura_edo_anterior": True}


def _muestreo_anterior(datos):
    """ED 2 y AV 1. El aviso vive solo en la lectura de documentos con muestras."""
    resultado = datos.get("resultado")
    if not isinstance(resultado, dict):
        raise ValueError("Falta el resultado de análisis.")
    if resultado.get("grafica") or resultado.get("tabla"):
        return datos | {"muestreo_anterior": (
            "Estos datos del plano provienen de una revisión anterior del muestreo. "
            "Algunas muestras podían perder precisión. Se conservan sin recalcular.")}
    return datos


def _notacion_anterior(inicio, aviso):
    """Aviso en memoria para una traza guardada con la escritura anterior; no toca pasos ni valores."""
    def leer(datos):
        resultado = datos.get("resultado")
        pasos = (resultado.get("pasos") if isinstance(resultado, dict) else None) or ()
        if any(isinstance(paso, dict) and str(paso.get("formula", "")).startswith(inicio) for paso in pasos):
            return datos | {"procedimiento_anterior": aviso}
        return datos
    return leer


_REVISION = ("El procedimiento proviene de una revisión anterior de la notación y se conserva sin recalcular. "
             "Este aviso trata solo de cómo está escrito. ")
_factor_anterior = _notacion_anterior(
    "(μy)′", _REVISION + "En «(μy)′ = μ (q)», el factor μ(x) multiplica a q(x): no es μ evaluada en q. "
    "Si aparece y₀ − Y(x₀), es la constante de la solución; en una ecuación homogénea, Y(x) = 0.")
_proyeccion_anterior = _notacion_anterior(
    "proyᵦ(A) = (", _REVISION + "En la proyección, el paréntesis que multiplica a B divide A · B entre B · B; "
    "si alguno es una fracción, sus barras no se leen de izquierda a derecha.")


def _puntual_vectorial(resultado, general):
    valores = {r["rotulo"]: r["valor"] for r in resultado.get("respuestas", ())}
    if "Gradiente en el punto" in valores:
        rotulos = ("Gradiente en el punto", "Derivada direccional", "Gradiente")
    elif "Campo en el punto" in valores:
        rotulos = ("Campo en el punto", "Divergencia en el punto", "Rotacional en el punto")
    else:
        return general
    # Solo igualdades enteras, por prioridad. El punto medio se leería como producto en la hoja.
    lineas = [f"{rotulo} = {valores[rotulo]}" for rotulo in rotulos if rotulo in valores]
    ficha = lineas[0]
    for linea in lineas[1:]:
        propuesta = f"{ficha} • {linea}"
        if len(propuesta) <= LIMITE_RESUMEN:
            ficha = propuesta
    return ficha


def _vectorial(ruta):
    anteriores = {}
    # La agrupación de los cocientes cambia la escritura, sin invalidar la lectura previa.
    if ruta == "geometria-vectorial":
        anteriores = {1: _proyeccion_anterior, 2: lambda r: r}
    elif ruta == "curvas-vectoriales":
        anteriores = {1: _muestreo_anterior, 2: lambda r: r}
    elif ruta == "gradiente-direccional":
        anteriores = {1: lambda r: r}
    elif ruta in {"campos-vectoriales", "integral-linea"}:
        anteriores = {1: _muestreo_anterior}
    puntual = ruta in {"campos-vectoriales", "gradiente-direccional"}
    return Adaptador(("resultado",), esquema=len(anteriores) + 1, anteriores=anteriores,
                     resumen=lambda c: c["resultado"]["respuesta"], destacar=_puntual_vectorial if puntual else None)


def _resumen_calculo(contexto):
    resultado = contexto["resultado"]
    valor = resultado.get("valor")
    return f"{resultado['simbolo']} = {valor['exacto']}" if valor and resultado.get("simbolo") else resultado["titulo"]


def _destacar_calculo(resultado, general):
    evaluacion = resultado.get("evaluacion")
    if evaluacion:
        punto = evaluacion["punto"]["exacto"]
        if evaluacion["estado"] == "exacto":
            texto = f"f′({punto}) = {evaluacion['valor']['exacto']}"
            return texto if len(texto) <= LIMITE_RESUMEN else f"Derivada en el punto • {VER_COMPLETO}"
        titulo = evaluacion["titulo"].removesuffix(" en el punto")
        texto = f"{titulo} en x = {punto}"
        return texto if len(texto) <= LIMITE_RESUMEN else evaluacion["titulo"]
    if resultado.get("constante") and resultado.get("valor"):
        familia = general + " + C"
        return familia if len(familia) <= LIMITE_RESUMEN else f"Familia de primitivas (+ C) • {VER_COMPLETO}"
    return general


def _redondeo_anterior(datos):
    """Identifica las aproximaciones que la hoja puede mostrar, sin regenerarlas."""
    try:
        resultado = datos["resultado"]
        evaluacion = resultado.get("evaluacion", {})
        valores = [resultado.get("valor"), evaluacion.get("valor"), resultado.get("imagen"), resultado.get("area")]
        for bloque in (resultado, evaluacion):
            valores.extend(lado.get("valor") for lado in bloque.get("laterales", ()))
        for valor in valores:
            if valor and any(v.startswith("≈") for v in valor.get("formatos", {}).values()):
                return datos | {"redondeo_anterior": True}
    except (KeyError, AttributeError) as error:
        raise ValueError("Resultado de Cálculo incompleto.") from error
    return datos


def _entrada_frecuencias(contexto, entrada):
    """Una celda por elemento, con las vacías; del CSV solo queda la columna que se usó."""
    datos = contexto["form"].cleaned_data
    return {"variable": [datos["variable"]], "definicion": [datos["definicion"]], "datos": datos["datos"],
            "tipo": [datos["tipo"]], "escala": ["\n".join(datos["escala"])],
            "decimal": [datos["decimal"] if datos["tipo"] == "numerico" else "punto"]}


def _frecuencias(form, datos, resultado):
    datos = datos.copy()
    datos["datos"] = "".join(f"{celda}\n" for celda in datos.getlist("datos"))
    return type(form)(datos)


_CALCULO = Adaptador(("resultado",), principal="resultado_archivable", resumen=_resumen_calculo,
                     destacar=_destacar_calculo,
                     esquema=2, anteriores={1: _redondeo_anterior})

ADAPTADORES = {
    "derivadas-funciones": _CALCULO,
    "limites-funciones": _CALCULO,
    "integrales-indefinidas": Adaptador(("resultado",), principal="resultado_archivable", resumen=_resumen_calculo,
                                        destacar=_destacar_calculo),
    "integrales-definidas": _CALCULO,
    "ecuaciones-ordinarias": Adaptador(("resultado",), esquema=5,
                                      anteriores={1: _edo_v1, 2: _muestreo_anterior, 3: _factor_anterior, 4: lambda r: r},
                                      resumen=lambda c: c["resultado"]["respuesta"]),
    "tabla-frecuencias": Adaptador(
        ("resultado", "interpretacion", "apariencia"), entrada=_entrada_frecuencias,
        editables=("interpretacion", "apariencia"), formulario=_frecuencias,
        resumen=lambda c: f"{abreviar_en_medio(c['resultado']['variable'], 100)} · {c['resultado']['tipo_nombre'].lower()} · n = {c['resultado']['validos']}"),
    # Una o varias expresiones; las filas con error se guardan con su mensaje, como se ven.
    "operaciones-matrices": Adaptador(
        ("resultados", "resultado", "hay_resultados"), principal="hay_resultados", errores_parciales=True,
        esquema=2, anteriores={1: lambda r: r},  # MAT-09 cambia la explicación de cálculos nuevos.
        preparar=_preparar_expresiones, formulario=_expresiones, resumen=_resumen_expresiones),
    "independencia-lineal": Adaptador(
        ("resultado",), resumen=lambda c: (
            f"{'Linealmente independientes' if c['resultado']['es_independiente'] else 'Linealmente dependientes'}"
            f" · rango {c['resultado']['rango']}")),
    "reduccion-filas": Adaptador(
        ("resultados", "resultado", "comparando", "mostrar", "titulo_resultado", "matrix_values", "opciones_abiertas",
         "exploraciones"),
        ignorar=frozenset({"mostrar"}),
        resumen=lambda c: c["resultado"]["clasificacion"]),
    "ecuaciones-matriciales": Adaptador(
        ("resultado",), resumen=lambda c: c["resultado"]["enunciado"].rstrip(".")),
    "matriz-inversa": Adaptador(
        ("resultado",), resumen=lambda c: (
            f"{'A es invertible' if c['resultado']['invertible'] else 'A no es invertible'}"
            f" · det(A) = {c['resultado']['determinante']}")),
    "determinantes": Adaptador(
        ("resultado",), formulario=_determinante,
        resumen=lambda c: f"{c['resultado'].get('nombre_determinante', 'det(A)')} = "
                          f"{c['resultado']['determinante']}"),
    "biseccion": _raiz("Bisección", "verificacion", "c"),
    "regla-falsa": _raiz("Regla falsa", "verificacion", "xr"),
    "newton-raphson": _raiz("Newton-Raphson", "funcion_natural", "x"),
    "secante": _raiz("Secante", "funcion_natural", "x"),
    "metodos-iterativos": Adaptador(
        ("iterativos", "datos_iterativos"), principal="iterativos", esquema=2,
        anteriores={1: _iterativos_v1}, resumen=lambda c: c["iterativos"]["titulo"]),
    "relaciones-conjuntos": Adaptador(
        ("resultado", "diagrama", "regiones_aplicadas"), formulario=_conjuntos, por_consulta=True,
        resumen=lambda c: f"{c['resultado']['expresion']} → {c['resultado']['respuesta']}"),
    "cardinalidades-conjuntos": Adaptador(
        ("resultado",), resumen=lambda c: f"|{c['resultado']['expresion']}| = {c['resultado']['resultado']}"),
    **{h.id: _vectorial(h.id) for h in HERRAMIENTAS_VECTORIALES},
    "conversion-bases": Adaptador(
        ("resultado", "perfil_entrada", "base_entrada_activa"), resumen=_resumen_bases),
    "conversion-romanos": Adaptador(
        ("resultado",), resumen=lambda c: f"{c['resultado']['origen']} = {c['resultado']['resultado']}"),
}
# Rutas antiguas que siguen procesando POST con la vista de una herramienta registrada.
ALIAS = {"sistemas": "reduccion-filas"}


def textos_lectura(doc):
    """Ficha y texto de búsqueda. Solo sustituye el formato anterior si se reconoce en el archivo."""
    guardado = doc.get("resumen")
    if not isinstance(guardado, str) or not guardado.strip():
        return _regla_falsa_sin_resumen(doc), ""
    herramienta = doc["herramienta"]
    adaptador = ADAPTADORES.get(herramienta["ruta"])
    if not adaptador or not adaptador.lee(herramienta["esquema"]):
        return guardado, ""
    try:
        contexto = contrato.decodificar(doc["resultado"])
    except (TypeError, ValueError, ArithmeticError, KeyError):
        return guardado, ""
    ficha, general = adaptador.textos(contexto)
    if len(guardado) == LIMITE_RESUMEN and len(general) > LIMITE_RESUMEN and general.startswith(guardado):
        extracto = f"Extracto histórico • {ficha}"
        if len(extracto) > LIMITE_RESUMEN:
            extracto = f"Extracto histórico · {VER_COMPLETO}"
        return extracto, general
    if guardado == general or guardado == ficha:
        return ficha, general if general != ficha else ""
    return guardado, ""


def resumen_lectura(doc):
    """La misma ficha para el cuaderno y las alternativas de lectura del PDF."""
    return textos_lectura(doc)[0]


def _regla_falsa_sin_resumen(doc):
    herramienta = doc["herramienta"]
    if herramienta["ruta"] != "regla-falsa" or not ADAPTADORES["regla-falsa"].lee(herramienta["esquema"]):
        return ""
    contexto = doc["resultado"]
    resultado = contexto.get("resultado")
    if not isinstance(resultado, dict) or not isinstance(resultado.get("convergio"), bool):
        return ""
    if resultado["convergio"]:
        xr = resultado.get("xr")
        if type(xr) not in (int, float) or isinstance(xr, float) and not math.isfinite(xr):
            return ""
    elif not isinstance(resultado.get("mensaje"), str):
        return ""
    return ADAPTADORES["regla-falsa"].resumir(contexto)


def ruta_canonica(resolver_match):
    nombre = getattr(resolver_match, "url_name", None)
    return ALIAS.get(nombre, nombre)


def adaptador(resolver_match):
    """El adaptador de la ruta resuelta, o None si la herramienta no guarda en el cuaderno."""
    if resolver_match is None or resolver_match.namespace != "calculadora":
        return None
    return ADAPTADORES.get(ruta_canonica(resolver_match))

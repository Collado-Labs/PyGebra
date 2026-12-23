"""Tabla de frecuencias: la variable y su definición, la tabla, la gráfica y la interpretación de quien firma."""

import re

from ...apariencia_grafica import colores
from ..graficas import barras
from ..modelo import COMPLETO, RESPUESTAS, etiqueta, grafica, p, resultado

# Más observaciones convertirían el documento en un volcado: el cuaderno las conserva todas.
OBSERVACIONES_VISIBLES = 100


def _texto(valor):
    """Una palabra muy larga (una URL, un código) puede partirse; las demás no cambian."""
    return re.sub(r"\S{40,}", lambda palabra: re.sub(r"(.{24})(?=.)", "\\1\u200b", palabra[0]), valor)


def _observaciones(celdas):
    visibles = "; ".join(celda or "(en blanco)" for celda in celdas[:OBSERVACIONES_VISIBLES])
    resto = len(celdas) - OBSERVACIONES_VISIBLES
    bloques = [etiqueta("Observaciones, en el orden de entrada"), p(_texto(visibles) + (" …" if resto > 0 else "."))]
    if resto > 0:
        bloques.append(p(f"Se muestran las primeras {OBSERVACIONES_VISIBLES}; las otras {resto} siguen en el cuaderno."))
    return bloques


def _tabla(r):
    acumula = r["tipo"] != "nominal"
    filas = []
    for fila in r["filas"]:
        # Las fracciones van en línea (1/8): apiladas chocarían con las filas vecinas.
        celdas = [_texto(fila["rotulo"]), str(fila["absoluta"]), str(fila["relativa"]), f"{fila['porcentaje']} %"]
        if acumula:
            celdas += [str(fila["absoluta_acumulada"]), f"{fila['porcentaje_acumulado']} %"]
        filas.append(celdas)
    filas.append(["Total", str(r["validos"]), "1", "100.00 %"] + ["", ""] * acumula)
    encabezado = ["Valor", "Frecuencia", "Proporción", "Porcentaje"] + ["Frec. acumulada", "Porc. acumulado"] * acumula
    # Sin medir ni escalar: las categorías largas se parten en varias líneas dentro de su columna.
    return {"tipo": "tabla", "encabezado": encabezado, "filas": filas, "ancha": False}


def frecuencias(datos, documento, ctx):
    r = datos["resultado"]
    bloques = [p(f"Variable: {_texto(r['variable'])} ({r['tipo_nombre'].lower()}).")]
    if r["definicion"]:
        bloques.append(p(f"Definición: {_texto(' '.join(r['definicion'].split()))}"))
    if r["escala"]:
        bloques.append(p(f"Orden declarado, de menor a mayor: {_texto(' < '.join(r['escala']))}."))
    if ctx.nivel == COMPLETO:
        bloques += _observaciones(documento["entrada"]["datos"])
    ausentes = r["ausentes"]
    en_blanco = ("" if not ausentes else " La observación en blanco no entra en los porcentajes." if ausentes == 1
                 else f" Las {ausentes} observaciones en blanco no entran en los porcentajes.")
    bloques.append(resultado(p(f"n = {r['validos']} válidas de {r['total']} observaciones.{en_blanco} "
                               f"Las proporciones y los porcentajes se calculan sobre n = {r['validos']}."), _tabla(r),
                              # Una tabla larga sigue en la página siguiente; un recuadro indivisible la amontona al pie.
                              partir=len(r["filas"]) > 12))
    if r["redondeado"]:
        bloques.append(p("Las proporciones son exactas; los porcentajes están redondeados a dos decimales."))
    if r["sin_observaciones"]:
        bloques.append(p(f"Sin observaciones: {_texto(', '.join(r['sin_observaciones']))}."))
    if ctx.graficas and ctx.nivel != RESPUESTAS:
        figuras = barras([(f["rotulo"], f["absoluta"], f["porcentaje"]) for f in r["filas"]], r["maximo"],
                         colores(datos.get("apariencia"), len(r["filas"])))
        for i, svg in enumerate(figuras, 1):
            parte = f" (parte {i} de {len(figuras)})" if len(figuras) > 1 else ""
            bloques.append(grafica(ctx.recurso(svg), f"{_texto(r['variable'])}{parte}. Frecuencia y porcentaje sobre n = {r['validos']}."))
    parrafos = [linea.strip() for linea in (datos.get("interpretacion") or "").splitlines() if linea.strip()]
    if parrafos:
        bloques += [etiqueta("Interpretación"), *(p(_texto(parrafo)) for parrafo in parrafos)]
    else:
        ctx.avisar(f"«{r['variable']}» todavía no tiene interpretación escrita")
    return bloques

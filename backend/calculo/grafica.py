"""Muestreo de intervalos demostrados y construcción de puntos de exploración."""

import math

import sympy as sp

from .limites import lateral
from .simbolico import X


def aproximar(expr):
    try:
        valor = float(expr)
        return valor if math.isfinite(valor) else None
    except (TypeError, ValueError, OverflowError):
        return None


def ordenada(expr):
    valor = aproximar(expr)
    return valor if valor is not None and abs(valor) <= 1e100 else None


def intervalos(dominio, inferior, superior):
    """Devuelve componentes exactas dentro de la ventana, o None si falta evidencia."""
    if dominio.pendientes:
        return None
    recorte = dominio.conjunto & sp.Interval(inferior, superior)
    for familia in dominio.polos:
        original = (familia.pendiente * inferior + familia.origen) / sp.pi - sp.S.Half
        final = (familia.pendiente * superior + familia.origen) / sp.pi - sp.S.Half
        minimo, maximo = min(original, final), max(original, final)
        inicio, fin = sp.ceiling(minimo), sp.floor(maximo)
        if not inicio.is_Integer or not fin.is_Integer or fin - inicio > 18:
            return None
        recorte -= sp.FiniteSet(*((sp.pi * (k + sp.S.Half) - familia.origen) / familia.pendiente
                                 for k in range(int(inicio), int(fin) + 1)))
    return recorte.args if isinstance(recorte, sp.Union) else (recorte,)


def hacia_infinito(funcion, destino, resultado):
    """Muestras de la cola certificada en la dirección del límite."""
    intervalos_dom = funcion.dominio.conjunto
    componentes = intervalos_dom.args if isinstance(intervalos_dom, sp.Union) else (intervalos_dom,)
    signo = 1 if destino == sp.oo else -1
    cola = next((i for i in componentes if isinstance(i, sp.Interval)
                 and destino == (i.end if signo > 0 else i.start)), None)
    if cola is None:
        return None
    frontera = cola.start if signo > 0 else cola.end
    inicio = max(sp.S.One, signo * frontera + 1)
    xs = [signo * inicio * 2**n for n in range(6)]
    margen = min(inicio / 4, (inicio - signo * frontera) / 2)
    ventana = tuple(sorted((xs[0] - signo * margen, xs[-1] + signo * margen)))
    grafica = dibujar(funcion, ventana=ventana, referencia=resultado if resultado.is_finite else None)
    if grafica is not None:
        grafica["sondeo_infinito"] = [[a, b] for x in xs
                                     if (a := aproximar(x)) is not None
                                     and (b := ordenada(funcion.expresion.subs(X, x))) is not None]
        if grafica["sondeo_infinito"]:
            ys = [y for _, y in grafica["sondeo_infinito"]]
            lo, hi = grafica["ventana"][2:]
            margen_y = (hi - lo) * .07
            grafica["ventana"][2:] = [min(lo, min(ys) - margen_y), max(hi, max(ys) + margen_y)]
    return grafica


def dibujar(funcion, punto=None, imagen=None, pendiente=None, *, ventana=None, referencia=None):
    centro = punto if punto is not None and punto.is_finite else sp.S.Zero
    if ventana is None:
        ventana = (centro - 2, centro + 2)
    izquierda, derecha = ventana
    a, b = map(aproximar, ventana)
    if a is None or b is None or not a < b or b - a > 1e8:
        return None
    componentes = intervalos(funcion.dominio, izquierda, derecha)
    if componentes is None:
        return None
    buscar = funcion.real.evaluador_muestras()

    def muestra(x):
        try:
            return ordenada(buscar(x))
        except (ValueError, OverflowError):
            return None

    tramos, marcas, guias, sondeos = [], [], [], {"izquierda": [], "derecha": []}
    bordes = set()
    for intervalo in componentes:
        if isinstance(intervalo, sp.FiniteSet):
            for t in intervalo:
                y = ordenada(funcion.expresion.subs(X, t))
                t_num = aproximar(t)
                if t_num is not None and y is not None:
                    marcas.append({"x": t_num, "y": y, "tipo": "cerrado"})
        if not isinstance(intervalo, sp.Interval):
            continue
        lo, hi = map(aproximar, (intervalo.start, intervalo.end))
        if lo is None or hi is None or lo >= hi:
            return None
        cantidad = max(12, round(200 * (hi - lo) / (b - a)))
        # Los puntos de la malla quedan en el interior. Los extremos exactos se dibujan aparte.
        xs = [lo + (hi-lo)*n/cantidad for n in range(1, cantidad)]
        xs = sorted({x for x in xs if lo < x < hi})
        tramos.append({"x": xs, "y": [muestra(x) for x in xs]})
        for extremo, abierto in ((intervalo.start, intervalo.left_open), (intervalo.end, intervalo.right_open)):
            if abierto or extremo not in ventana:
                bordes.add(extremo)

    for extremo in bordes:
        x = aproximar(extremo)
        if x is None:
            continue
        if funcion.dominio.contiene(extremo) is True:
            y = ordenada(funcion.expresion.subs(X, extremo))
            if y is not None:
                marcas.append({"x": x, "y": y, "tipo": "cerrado"})
            continue
        lados = [lateral(funcion.expresion, funcion.dominio, extremo, lado) for lado in (-1, 1)]
        if any(l.estado.startswith("infinito_") for l in lados):
            guias.append(x)
        for valor in {l.valor for l in lados if l.estado == "exacto"}:
            y = ordenada(valor)
            if y is not None:
                marcas.append({"x": x, "y": y, "tipo": "abierto"})

    punto_num = aproximar(punto) if punto is not None else None
    imagen_num = ordenada(imagen) if imagen is not None else None
    pendiente_num = aproximar(pendiente) if pendiente is not None else None
    if punto_num is not None and imagen_num is not None:
        marcas.append({"x": punto_num, "y": imagen_num, "tipo": "cerrado"})
    for nombre, lado in (("izquierda", -1), ("derecha", 1)):
        if punto_num is None or funcion.dominio.lado(punto, lado) is not True:
            continue
        contiguo = next((i for i in componentes if isinstance(i, sp.Interval) and (
            i.start <= punto < i.end if lado > 0 else i.start < punto <= i.end)), None)
        if contiguo is None:
            continue
        extremo = aproximar(contiguo.start if lado < 0 else contiguo.end)
        distancia = abs(extremo - punto_num)
        for n in range(1, 7):
            x = punto_num + lado * distancia / 2**n
            if x == punto_num:
                break
            y = muestra(x)
            if y is not None:
                sondeos[nombre].append([x, y])

    ys = sorted(y for tramo in tramos for y in tramo["y"] if y is not None)
    marcas = sorted({(m["x"], m["y"], m["tipo"]) for m in marcas})
    marcas = [dict(zip(("x", "y", "tipo"), m)) for m in marcas]
    inferior, superior = (ys[len(ys)//20], ys[-1-len(ys)//20]) if ys else (-1, 1)
    referencia_num = ordenada(referencia) if referencia is not None else None
    for y in (imagen_num, referencia_num, *(y for grupo in sondeos.values() for _, y in grupo)):
        if y is not None:
            inferior, superior = min(inferior, y), max(superior, y)
    if not ys and not marcas:
        return None
    margen = (superior - inferior) * .13 if superior > inferior else max(abs(superior) * .13, 1)
    return {"ventana": [a, b, inferior - margen, superior + margen], "tramos": tramos,
            "marcas": marcas, "polos": sorted(guias), "sondeos": sondeos,
            "punto": punto_num, "imagen": imagen_num, "pendiente": pendiente_num, "referencia": referencia_num}

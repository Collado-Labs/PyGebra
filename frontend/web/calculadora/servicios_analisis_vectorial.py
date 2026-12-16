"""Presentación y muestreo de campos y curvas de Análisis vectorial."""

from fractions import Fraction
import math

from backend.polinomios import FueraDeDominio, PresupuestoPolinomio

from .muestras_analisis import AVISO_MUESTRAS, coordenada, representable


def _muestra(valores):
    try:
        resultado = [representable(n) for n in valores]
        return resultado if all(abs(n) < 1e10 for n in resultado) else None
    except (ArithmeticError, ValueError):
        return None


def _flecha(x, y, p, q, norma, longitud):
    # Dividir primero evita que el factor de escala desborde con vectores diminutos.
    dx, dy = longitud * (p / norma), longitud * (q / norma)
    punta = [x + dx, y + dy]
    if (p and punta[0] == x) or (q and punta[1] == y):
        return None
    izquierda = [punta[0] - .31 * dx - .18 * dy, punta[1] - .31 * dy + .18 * dx]
    derecha = [punta[0] - .31 * dx + .18 * dy, punta[1] - .31 * dy - .18 * dx]
    return [[x, y], punta, izquierda, punta, derecha, None]


def _campo(visual):
    funciones = visual["funciones"]
    punto = visual["punto"]
    if any(abs(n) > 10**6 for n in punto):
        return None, None, True
    x0, y0 = punto[:2]
    tres = len(punto) == 3
    z = punto[2] if tres else 0
    rejilla = []
    for i in range(-5, 6):
        x = x0 + Fraction(7*i, 10)
        columna = [f.evaluador_en("y", x=x, z=z) for f in funciones]
        for j in range(-5, 6):
            y = y0 + Fraction(7*j, 10)
            f = _muestra(componente(y) for componente in columna)
            if f is not None:
                rejilla.append((i, j, float(x), float(y), f, math.hypot(*f[:2])))
    omitidas = len(rejilla) != 121
    maximo = max((fila[-1] for fila in rejilla), default=0)
    flechas, ceros, tabla = [], [], []
    for i, j, x, y, f, norma in rejilla:
        if norma:
            if flecha := _flecha(x, y, f[0], f[1], maximo, .49):
                flechas.extend(flecha)
            else:
                omitidas = True
        else:
            ceros.append([x, y])
        if j == 0 and i % 2 == 0:
            posicion = (x, y, float(z)) if tres else (x, y)
            tabla.append([*map(coordenada, posicion), *(f"{n:.6g}" for n in f)])
    series = []
    if flechas:
        series.append({"tipo": "campo", "nombre": "Vectores proyectados" if tres else "Vectores del campo", "puntos": flechas})
    if ceros:
        series.append({"tipo": "puntos", "nombre": "Proyección nula" if tres else "Campo nulo", "puntos": ceros})
    desc = "La punta indica dirección y sentido. La longitud compara las magnitudes de las componentes representadas."
    if tres:
        desc += f" Se proyectan (P, Q) sobre el plano a la altura z = {coordenada(float(z))}. La tabla incluye R."
    encabezado = [f"{n} (≈)" for n in ("x", "y", "z", "P", "Q", "R") if tres or n not in {"z", "R"}]
    return ({"titulo": "Plano del campo vectorial", "descripcion": desc,
             "x": [float(x0 - 4), float(x0 + 4)], "y": [float(y0 - 4), float(y0 + 4)], "series": series} if series else None,
            {"encabezado": encabezado, "filas": tabla} if tabla else None, omitidas)


def _limites(rango):
    inicio, final = min(rango), max(rango)
    espacio = max((final - inicio) * .12, max(abs(inicio), abs(final)) * 1e-10, .001)
    return [inicio - espacio, final + espacio]


def _curva(visual):
    funciones = visual["funciones"]
    a, b = visual["intervalo"]
    if max(abs(a), abs(b)) > 10**8:
        return None, None, True
    puntos = []
    tabla = []
    for i in range(121):
        t = a + (b - a) * Fraction(i, 120)
        muestra = _muestra(f.evaluar(t=t) for f in funciones)
        puntos.append(muestra[:2] if muestra is not None else None)
        if muestra is not None and i % 30 == 0:
            tabla.append([t, *map(coordenada, muestra)])
    # Incluso dos parámetros distintos pueden redondear al mismo float.
    etiquetas = {coordenada(float(fila[0])) for fila in tabla}
    for fila in tabla:
        fila[0] = str(fila[0]) if len(etiquetas) < len(tabla) else coordenada(float(fila[0]))
    visibles = [p for p in puntos if p is not None]
    if not visibles:
        return None, None, True
    omitidas = len(visibles) != len(puntos)
    rx, ry = (_limites(rango) for rango in zip(*visibles))
    minimo = min(rx[1] - rx[0], ry[1] - ry[0])
    maximo = max(rx[1] - rx[0], ry[1] - ry[0])
    if minimo < maximo / 4:
        estrecho = rx if rx[1] - rx[0] < ry[1] - ry[0] else ry
        centro = (estrecho[0] + estrecho[1]) / 2
        estrecho[:] = [centro - maximo / 8, centro + maximo / 8]
    series = [{"tipo": "curva", "nombre": "Trayectoria", "puntos": puntos}]
    extremos = [p for p in (puntos[0], puntos[-1]) if p is not None]
    if extremos:
        series.append({"tipo": "puntos", "nombre": "Extremos del recorrido", "puntos": extremos})
    if "posicion" in visual and min(a, b) <= visual["parametro"] <= max(a, b):
        posicion = _muestra(visual["posicion"][:2])
        velocidad = _muestra(visual["tangente"][:2])
        if posicion:
            series.append({"tipo": "puntos", "nombre": "Posición evaluada", "puntos": [posicion]})
        if not posicion or not velocidad:
            omitidas = True
        elif norma := math.hypot(*velocidad):
            flecha = _flecha(*posicion, *velocidad, norma, .13 * maximo)
            if flecha:
                series.append({"tipo": "campo", "nombre": "Sentido de la velocidad", "puntos": flecha})
            else:
                omitidas = True
    tres = len(funciones) == 3
    encabezado = [f"{n} (≈)" for n in ("t", "x", "y", *(["z"] if tres else []))]
    descripcion = "Las filas se leen en el orden de recorrido del parámetro."
    if tres:
        descripcion += " El dibujo proyecta la trayectoria sobre el plano xy. La tabla conserva la coordenada z."
    if "tangente" in visual:
        descripcion += " La flecha, cuando es visible, indica el sentido de la velocidad proyectada."
    return ({"titulo": "Plano de la trayectoria", "descripcion": descripcion, "x": rx, "y": ry, "series": series},
            {"encabezado": encabezado, "filas": tabla}, omitidas)


def presentar_analisis(calcular, datos, enunciado):
    """Convierte objetos matemáticos a datos archivables. La reapertura usa esos datos."""
    try:
        resultado = calcular(datos)
    except (FueraDeDominio, PresupuestoPolinomio) as error:
        es_presupuesto = isinstance(error, PresupuestoPolinomio)
        return {"titulo": "Presupuesto de cálculo agotado" if es_presupuesto else "Dominio fuera del alcance",
                "estado": "sin_certificar", "respuesta": str(error), "formula_resultado": False,
                "restricciones": [], "pasos": [], "enunciado": enunciado,
                "caso": "presupuesto" if es_presupuesto else "fuera_dominio"}
    visual = resultado.pop("visual")
    plano, tabla = (None, None)
    if visual:
        plano, tabla, omitidas = (_campo if visual["tipo"] == "campo" else _curva)(visual)
        if omitidas:
            resultado["restricciones"].append(AVISO_MUESTRAS)
    respuestas = [{"rotulo": rotulo, "valor": valor} for rotulo, valor in resultado["respuestas"].items()]
    resultado["respuestas"] = respuestas
    resumen = respuestas[0]
    return resultado | {"enunciado": enunciado, "respuesta": f"{resumen['rotulo']} = {resumen['valor']}",
                        "grafica": plano, "tabla": tabla}

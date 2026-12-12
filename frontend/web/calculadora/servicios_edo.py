"""Encuadre, muestras y tabla de lectura para ecuaciones diferenciales."""

from fractions import Fraction
import math

from backend.ecuaciones_diferenciales import numero_texto, resolver
from backend.polinomios import FueraDeDominio, PresupuestoPolinomio

from .muestras_analisis import AVISO_MUESTRAS, coordenada, representable


def _pendientes_en(campo, x):
    m, n = (p.evaluador_en("y", x=x) for p in campo)

    def pendiente(y):
        denominador = n(y)
        return representable(-m(y) / denominador) if denominador else None

    return pendiente


def _grafica(campo, solucion, inicial):
    x0, y0 = inicial[:2] if inicial else (0, 0)
    if max(abs(x0), abs(y0)) > 10**6:
        return None, None, True
    cx, cy = float(x0), float(y0)
    omitidas = False
    plano = {"x": [cx - 4, cx + 4], "y": [cy - 4, cy + 4], "series": [],
             "titulo": "Campo de pendientes" if campo else "Curva de la solución"}
    if campo:
        segmentos = []
        for i in range(-7, 8):
            x = x0 + Fraction(i, 2)
            pendiente = _pendientes_en(campo, x)
            for j in range(-7, 8):
                y = y0 + Fraction(j, 2)
                try:
                    p = pendiente(y)
                except ArithmeticError:
                    omitidas = True
                    continue
                if p is None:
                    continue
                norma = math.hypot(1, p)
                dx, dy = .17 / norma, .17 * (p / norma)
                a = [float(x) - dx, float(y) - dy]
                b = [float(x) + dx, float(y) + dy]
                if a[0] == b[0] or (p and a[1] == b[1]):
                    omitidas = True
                    continue
                segmentos.extend((a, b, None))
        if segmentos:
            plano["series"].append({"tipo": "campo", "nombre": "Pendientes locales", "puntos": segmentos})
        descripcion = "Cada segmento muestra la inclinación de una solución en ese punto. Los puntos donde la pendiente no está definida se omiten."
    else:
        descripcion = "Las muestras unen valores de la solución evaluada cerca de la condición inicial."
    filas = []
    if solucion is not None:
        curva = []
        for i in range(-80, 81):
            x = x0 + Fraction(i, 20)
            try:
                valor = y0 if i == 0 else solucion(x)
                y = representable(valor) if valor is not None else None
            except (ArithmeticError, ValueError):
                omitidas = True
                y = None
            if y is not None and abs(y - cy) >= 1e6:
                omitidas = True
                curva.append(None)
            else:
                curva.append([float(x), y] if y is not None else None)
            if i % 20 == 0 and y is not None:
                filas.append([coordenada(float(x)), coordenada(y)])
        plano["series"].append({"tipo": "curva", "nombre": "Solución particular", "puntos": curva})
    if inicial:
        plano["series"].append({"tipo": "puntos", "nombre": "Condición ingresada", "puntos": [[cx, cy]]})
        descripcion += f" Condición ingresada ({numero_texto(x0)}, {numero_texto(y0)})."
    if solucion is not None:
        descripcion += " La tabla y la curva muestran muestras aproximadas de la solución particular."
    elif campo:
        pendiente = _pendientes_en(campo, x0)
        for j in (-2, -1, 0, 1, 2):
            try:
                p = pendiente(y0 + j)
            except ArithmeticError:
                omitidas = True
                continue
            if p is not None:
                filas.append([coordenada(cx), coordenada(float(y0 + j)), f"{p:.6g}"])
    plano["descripcion"] = descripcion
    encabezado = ["x (≈)", "y (≈)"] if solucion is not None else ["x (≈)", "y (≈)", "Pendiente (≈)"]
    return (plano if plano["series"] else None), ({"encabezado": encabezado, "filas": filas} if filas else None), omitidas


def presentar_edo(datos):
    expresion, metodo, inicial = (datos[campo] for campo in ("expresion", "metodo", "inicial"))
    try:
        resultado, solucion, campo = resolver(expresion, metodo, inicial, datos["candidata"])
    except (PresupuestoPolinomio, FueraDeDominio) as error:
        es_presupuesto = isinstance(error, PresupuestoPolinomio)
        resultado = {"titulo": "Presupuesto de cálculo agotado" if es_presupuesto else "Dominio fuera del alcance",
                     "respuesta": str(error), "estado": "sin_certificar", "restricciones": [], "pasos": [],
                     "caso": "presupuesto" if es_presupuesto else "fuera_dominio"}
        solucion = campo = None
    grafica = tabla = None
    if campo or solucion is not None:
        grafica, tabla, omitidas = _grafica(campo, solucion, inicial)
        if omitidas:
            resultado["restricciones"].append(AVISO_MUESTRAS)
    enunciado = expresion + (" · Condición inicial: " + "; ".join(map(numero_texto, inicial)) if inicial else "")
    if metodo == "verificar":
        enunciado += f" · Candidata: y(x) = {datos['candidata']}"
    return resultado | {"grafica": grafica, "tabla": tabla, "enunciado": enunciado,
                        "formula_resultado": metodo not in ("verificar", "clasificar") and resultado["estado"] == "exacto"}

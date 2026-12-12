"""Primitivas elementales por reglas explícitas y continuidad en intervalos cerrados."""

import sympy as sp

from .grafica import aproximar, intervalos, ordenada
from .simbolico import FueraDeAlcance, X, racional, reducir, texto


def _identidad(expr):
    return expr == 0 or racional(expr) == 0


def _tabla(expr):
    """F(u), u y nombre de la regla. Devuelve una construcción verificable."""
    if X not in expr.free_symbols:
        return expr * X, X, "Constante"
    if expr == X:
        return X**2 / 2, X, "Potencia"
    if expr.is_Pow and expr.exp.is_Rational and X in expr.base.free_symbols:
        u, n = expr.as_base_exp()
        if n == -1:
            return sp.log(sp.Abs(u)), u, "Recíproco"
        return u**(n + 1) / (n + 1), u, "Potencia"
    if expr.func in (sp.sin, sp.cos, sp.exp):
        u = expr.args[0]
        primitiva = {sp.sin: -sp.cos(u), sp.cos: sp.sin(u), sp.exp: sp.exp(u)}[expr.func]
        return primitiva, u, "Tabla de funciones elementales"
    return None


def _termino(expr, pasos):
    if expr.is_Add:
        pasos.append(("Linealidad", "Integra cada sumando en la misma componente del dominio."))
        return sp.Add(*(_termino(t, pasos) for t in expr.args))
    constantes, dependientes = expr.as_independent(X, as_Add=False)
    # SymPy separa el cero en (0, 0). Sin progreso, aplica la tabla de constantes.
    if constantes != 1 and dependientes not in (1, expr):
        pasos.append(("Factor constante", f"Saca {texto(constantes)} de la integral."))
        return constantes * _termino(dependientes, pasos)

    candidatos = sp.Mul.make_args(expr)
    for factor in candidatos:
        fila = _tabla(factor)
        if fila is None:
            continue
        F, u, regla = fila
        du = u.diff(X)
        if du == 0:
            continue
        resto = sp.Mul(*(a for a in candidatos if a != factor))
        proporcion = racional(resto / du)
        if proporcion is None or X in proporcion.free_symbols or proporcion.is_finite is not True:
            continue
        if not _identidad(resto - proporcion * du):
            continue
        if u != X:
            pasos.append(("Sustitución", f"u = {texto(u)}, du = ({texto(du)}) dx. "
                          f"El factor que acompaña coincide con {texto(proporcion)}·u′."))
        pasos.append((regla, f"La primitiva elegida para este término es {texto(proporcion * F)}."))
        return proporcion * F

    raise FueraDeAlcance("La forma requiere una técnica de integración que esta herramienta aún no demuestra.")


def primitiva(funcion):
    dominio = funcion.dominio
    if dominio.pendientes or dominio.polos or not dominio.conjunto.interior:
        raise FueraDeAlcance("No se han certificado los intervalos donde se aplican las reglas de primitivas.")
    expr = funcion.expresion
    pasos = []
    try:
        F = _termino(expr, pasos)
    except FueraDeAlcance:
        reducida = racional(expr)
        if reducida is None or reducida == expr:
            raise
        pasos = [("Factorización y cancelación", f"En el dominio original, f(x) = {texto(reducida)}.")]
        F = _termino(reducida, pasos)

    def normalizar_log(modulo):
        # d ln|u|/dx = u′/u para u ≠ 0; el recíproco original impone esa condición.
        u = modulo.args[0].args[0]
        return sp.log(u)

    F_verificacion = F.replace(lambda v: v.func is sp.log and v.args[0].func is sp.Abs, normalizar_log)
    diferencia = F_verificacion.diff(X) - expr
    if not _identidad(diferencia) and sp.factor_terms(diferencia) != 0:
        raise FueraDeAlcance("No pudimos comprobar por derivación la primitiva propuesta.")
    verificacion = f"F′(x) = {texto(reducir(expr))} en cada componente válida."
    if any(regla == "Recíproco" for regla, _ in pasos):
        verificacion += " La derivada de ln|u| es u′/u para u ≠ 0."
    pasos.append(("Verificación por derivación", verificacion))
    return F, pasos


def continuidad(funcion, extremo_a, extremo_b):
    a, b = sorted((extremo_a, extremo_b))
    dominio = funcion.dominio
    tramo = sp.Interval(a, b)
    excluidos = tramo - dominio.conjunto
    if excluidos != sp.S.EmptySet:
        raise FueraDeAlcance(f"El intervalo cerrado contiene un punto excluido en {texto(excluidos)}. "
                             "La integral propia requiere continuidad en todo el tramo.")
    partes = intervalos(dominio, a, b)
    if partes != (tramo,):
        raise FueraDeAlcance("No se certificó la continuidad en el intervalo cerrado.")
    return a, b


def regiones(funcion, F, a, b):
    if a == b:
        return [], sp.S.Zero
    expr = racional(funcion.expresion)
    if expr is None:
        expr = funcion.expresion
        if expr.is_nonnegative or expr.is_nonpositive:
            signo = 1 if expr.is_nonnegative else -1
            return [(a, b, signo)], signo * (F.subs(X, b) - F.subs(X, a))
        return [], None
    if expr == 0:
        return [], sp.S.Zero
    num, _ = expr.as_numer_denom()
    if sp.degree(num, X) > 4:
        return [], None
    cortes = [a, *sorted({c for c in sp.Poly(num, X).real_roots() if a < c < b}), b]
    tramos, area = [], sp.S.Zero
    for lo, hi in zip(cortes, cortes[1:]):
        valor = expr.subs(X, (lo + hi) / 2)
        if valor.is_positive is not True and valor.is_negative is not True:
            return [], None
        signo = 1 if valor.is_positive else -1
        tramos.append((lo, hi, signo))
        area += signo * (F.subs(X, hi) - F.subs(X, lo))
    return tramos, area


def sombreado(grafica, regiones, funcion):
    datos = []
    for a, b, signo in regiones:
        lo, hi = map(aproximar, (a, b))
        if lo is None or hi is None:
            continue
        xs, ys = [lo], [ordenada(funcion.expresion.subs(X, a))]
        for tramo in grafica["tramos"]:
            for x, y in zip(tramo["x"], tramo["y"]):
                if lo < x < hi:
                    xs.append(x)
                    ys.append(y)
        xs.append(hi)
        ys.append(ordenada(funcion.expresion.subs(X, b)))
        if all(y is not None for y in ys):
            datos.append({"x": xs, "y": ys, "signo": signo})
    return datos

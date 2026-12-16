"""Pruebas locales de límites, mediante continuidad y términos dominantes."""

from dataclasses import dataclass

import sympy as sp

from .simbolico import X, racional, texto


@dataclass(frozen=True)
class Conclusion:
    estado: str
    valor: sp.Expr | None = None
    regla: str = ""
    razon: str = ""


def valor(expr, regla="", razon=""):
    estado = {sp.oo: "infinito_positivo", -sp.oo: "infinito_negativo"}.get(expr, "exacto")
    return Conclusion(estado, expr, regla, razon)


def _orden_polinomio(expr, punto):
    polinomio = sp.Poly(expr, X)
    for orden in range(polinomio.degree() + 1):
        coef = polinomio.eval(punto) / sp.factorial(orden)
        if coef.is_zero is False:
            return orden, coef
        if coef.is_zero is not True:
            return None
        polinomio = polinomio.diff()
    return None


def _orden_racional(expr, punto, lado):
    reducido = racional(expr)
    n, d = (expr if reducido is None else reducido).as_numer_denom()
    if (n == 0 or not all(p.is_polynomial(X) for p in (n, d)) or sp.count_ops(n) + sp.count_ops(d) > 100
            or any(sp.degree(p, X) > 32 for p in (n, d))):
        return None
    num, den = _orden_polinomio(n, punto), _orden_polinomio(d, punto)
    if num is not None and den is not None:
        orden = num[0] - den[0]
        return sp.Integer(orden), num[1] / den[1] * sp.Integer(lado)**orden


def _componer(expr, punto, lado):
    terminos = [_dominante(arg, punto, lado) for arg in expr.args]
    if any(t is None for t in terminos):
        return None
    reglas = frozenset().union(*(t[2] for t in terminos))
    if expr.is_Mul:
        return sum(t[0] for t in terminos), sp.Mul(*(t[1] for t in terminos)), reglas
    orden = min(t[0] for t in terminos)
    coef = sp.Add(*(t[1] for t in terminos if t[0] == orden))
    # Si se cancelan las contribuciones dominantes, falta justificar el siguiente orden.
    if coef.is_zero is False:
        return orden, coef, reglas | {"suma"}
    return None


def _sustitucion(expr, punto):
    # Evita inferencias a partir de 1/zoo, 0·zoo o de una potencia compleja.
    for subexpresion in sp.postorder_traversal(expr):
        evaluada = subexpresion.subs(X, punto)
        if evaluada.is_real is not True or evaluada.is_finite is not True:
            return None
        if subexpresion.is_Pow and X in subexpresion.exp.free_symbols:
            if subexpresion.base.subs(X, punto).is_positive is not True:
                return None
    return expr.subs(X, punto)


def _dominante(expr, punto, lado):
    """Par (r, C) que prueba expr(punto ± t)/t^r → C≠0 cuando t→0⁺."""
    directo = expr.subs(X, punto)
    if directo.is_finite and directo.is_real and directo.is_zero is False:
        continuo = _sustitucion(expr, punto)
        if continuo is not None:
            return sp.S.Zero, continuo, frozenset()
    candidato = _orden_racional(expr, punto, lado)
    if candidato is not None:
        return (*candidato, frozenset({"racional"}))
    if expr.is_Mul or expr.is_Add:
        return _componer(expr, punto, lado)
    if expr.is_Pow and expr.exp.is_Rational:
        base = _dominante(expr.base, punto, lado)
        if base and (expr.exp.is_Integer or base[1].is_positive):
            return base[0] * expr.exp, base[1]**expr.exp, base[2]
    if expr.func is sp.Abs:
        base = _dominante(expr.args[0], punto, lado)
        if base:
            return base[0], abs(base[1]), base[2] | {"absoluto"}
    if expr.func is sp.sin and directo.is_zero:
        argumento = expr.args[0]
        imagen = argumento.subs(X, punto)
        coseno = sp.cos(imagen)
        if coseno in (-1, 1):
            base = _dominante(argumento - imagen, punto, lado)
            if base and base[0] > 0:
                return base[0], coseno * base[1], base[2] | {"seno"}
    if expr.func is sp.tan:
        argumento = expr.args[0]
        imagen = argumento.subs(X, punto)
        if sp.cos(imagen).is_zero:
            base = _dominante(argumento - imagen, punto, lado)
            if base and base[0] > 0:
                # tan(imagen+u) = −cos(u)/sen(u) en el entorno perforado del polo.
                return -base[0], -1 / base[1], base[2] | {"polo", "seno"}
    return None


def _conjugado(expr, punto):
    # Reconoce (√u − c)/v con c ≥ 0 y conjugado no nulo cerca del punto.
    factores = sp.Mul.make_args(expr)
    for suma in factores:
        if not suma.is_Add or len(suma.args) != 2:
            continue
        for raiz, negativo in (suma.args, suma.args[::-1]):
            if raiz.is_Pow and raiz.exp == sp.S.Half and negativo.is_nonpositive and X not in negativo.free_symbols:
                conjugado = raiz - negativo
                if conjugado.subs(X, punto).is_positive:
                    resto = sp.Mul(*(f for f in factores if f != suma))
                    nuevo = racional((raiz.base - negativo**2) * resto)
                    if nuevo is not None and nuevo.subs(X, punto).is_finite:
                        return nuevo / conjugado, conjugado
    return None


def lateral(expr, dominio, punto, lado):
    acumulacion = dominio.lado(punto, lado)
    if acumulacion is False:
        return Conclusion("sin_acercamiento", regla="Dominio original",
                          razon="Este lado carece de puntos del dominio arbitrariamente próximos.")
    if acumulacion is None:
        return Conclusion("no_determinado", regla="Dominio original",
                          razon="No se ha demostrado un intervalo de acercamiento por este lado.")
    reducido = racional(expr)
    if reducido is not None and reducido != expr:
        transformado = reducido.subs(X, punto)
        if transformado.is_finite and transformado.is_real:
            num, den = expr.as_numer_denom()
            n, d = sp.factor(num, X), sp.factor(den, X)
            return valor(transformado, "Factorización y cancelación",
                         f"Factoriza como ({texto(n)})/({texto(d)}). En el dominio original, "
                         f"puedes cancelar los factores comunes para obtener {texto(reducido)}. "
                         "La extensión es continua en el punto y coincide en el entorno perforado.")
    directo = _sustitucion(expr, punto)
    if directo is not None:
        if dominio.contiene(punto) is False:
            return valor(directo, "Extensión continua",
                         f"En el dominio original la fórmula se reduce a {texto(expr)}. "
                         "Su extensión continua da el límite; el punto sigue excluido de f.")
        return valor(directo, "Sustitución por continuidad",
                     f"Las operaciones definidas son continuas desde este lado y dan {texto(directo)}.")
    conjugado = _conjugado(expr, punto)
    if conjugado:
        extension, factor = conjugado
        evaluado = extension.subs(X, punto)
        if evaluado.is_real and evaluado.is_finite:
            return valor(evaluado, "Racionalización con conjugado",
                         f"Multiplica por {texto(factor)} dividido por sí mismo. El conjugado es positivo "
                         f"cerca del punto. En el entorno perforado queda {texto(extension)}.")
    dominante = _dominante(expr, punto, lado)
    if dominante is None:
        return Conclusion("fuera_de_alcance", regla="Método no cubierto",
                          razon="Las reglas disponibles no justifican el límite lateral de esta forma.")
    orden, coef, reglas = dominante
    if coef.is_positive is not True and coef.is_negative is not True:
        return Conclusion("no_determinado", regla="Signo", razon="No se pudo demostrar el signo del coeficiente.")
    regla = "Orden y signo laterales"
    detalle = ""
    if "polo" in reglas:
        regla = "Polo de la tangente"
        detalle += "En un polo p, tan(p+u) = −cos(u)/sen(u). "
    if "seno" in reglas:
        detalle += "En radianes, sen(u)/u → 1 cuando u → 0, por encaje. "
    if "absoluto" in reglas:
        detalle += "Por cada lado |u| se reemplaza por u o −u según su signo local. "
    if "racional" in reglas:
        detalle += "En los factores polinómicos se toma la primera potencia no nula de x − a. "
    if "suma" in reglas:
        detalle += "En la suma dominan los términos con la menor potencia de t y sus coeficientes se suman. "
    detalle += (f"Con x = {texto(punto)} {'+' if lado > 0 else '−'} t y t → 0⁺, "
                f"el cociente de la expresión entre t^({texto(orden)}) tiende a {texto(coef)}.")
    resultado = coef if orden == 0 else (sp.S.Zero if orden > 0 else sp.oo * sp.sign(coef))
    return valor(resultado, regla, detalle)


def coinciden(a, b):
    if a == b:
        return True
    if a.is_infinite or b.is_infinite:
        return False
    diferencia = a - b
    if diferencia.is_zero is not None:
        return diferencia.is_zero
    if diferencia.has(sp.log):
        # Identidades reales de logaritmos, sin forzar hipótesis de positividad.
        return sp.expand_log(diferencia).is_zero
    return None


def combinar(izquierda, derecha):
    resultados = (izquierda, derecha)
    estados = {r.estado for r in resultados}
    if "sin_acercamiento" in estados:
        return Conclusion("sin_acercamiento", regla="Convención de ambos lados",
                          razon="El selector Ambos lados exige acercamiento por la izquierda y por la derecha.")
    if "fuera_de_alcance" in estados or "no_determinado" in estados:
        estado = "no_determinado" if "no_determinado" in estados else "fuera_de_alcance"
        return Conclusion(estado, regla="Comparación de laterales", razon="Falta justificar al menos un lateral.")
    iguales = coinciden(izquierda.valor, derecha.valor)
    if iguales is True:
        return valor(izquierda.valor, "Comparación de laterales", "Los dos límites laterales coinciden.")
    if iguales is False:
        return Conclusion("inexistente", regla="Comparación de laterales",
                          razon="Los límites laterales demostrados son distintos.")
    return Conclusion("no_determinado", regla="Comparación de laterales",
                      razon="No se pudo demostrar si los dos valores exactos coinciden.")


def infinito(funcion, destino):
    expr = racional(funcion.expresion)
    dominio = funcion.dominio
    if expr is None or dominio.polos or dominio.pendientes:
        return Conclusion("fuera_de_alcance", regla="Grado dominante",
                          razon="El límite en infinito requiere una función racional con dominio certificado.")
    intervalos = dominio.conjunto.args if dominio.conjunto.func is sp.Union else (dominio.conjunto,)
    if not any(isinstance(i, sp.Interval) and destino in (i.start, i.end) for i in intervalos):
        return Conclusion("sin_acercamiento", regla="Dominio", razon="El dominio no se prolonga hacia ese infinito.")
    if expr == 0:
        return valor(sp.S.Zero, "Función nula", "La función vale cero en su dominio.")
    num, den = (sp.Poly(p, X) for p in expr.as_numer_denom())
    diferencia = num.degree() - den.degree()
    cociente = num.LC() / den.LC()
    lado = sp.S.One if destino == sp.oo else sp.S.NegativeOne
    respuesta = (sp.S.Zero if diferencia < 0 else cociente if diferencia == 0
                 else sp.oo * sp.sign(cociente * lado**diferencia))
    return valor(respuesta, "Grado dominante",
                 f"Divide ambos polinomios por x^({den.degree()}). Los términos con potencia negativa "
                 f"tienden a cero. El término dominante del cociente es ({texto(cociente)})·x^({diferencia}); "
                 f"la paridad y el signo se aplican cuando x → {texto(destino)}.")

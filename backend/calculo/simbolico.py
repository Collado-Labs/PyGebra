"""Adaptación del AST real a constructores permitidos de SymPy.

Recupera el enfoque del adaptador de Erving Miranda (PR #124, 95e7e510).
Los literales vienen del parser actual y las restricciones se conservan por separado.
"""

import ast
from dataclasses import dataclass

import sympy as sp
from sympy.solvers.inequalities import solve_poly_inequality

from ..funciones_reales import FuncionReal
from ..redondeo import redondear_cociente
from .entrada import leer

X = sp.Symbol("x", real=True)
REALES, VACIO = sp.S.Reals, sp.S.EmptySet
_FUNCIONES = {"sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "exp": sp.exp,
              "log": sp.log, "ln": sp.log, "log10": lambda u: sp.log(u) / sp.log(10),
              "sqrt": sp.sqrt, "abs": sp.Abs}
_RELACIONES = {"!=": sp.Ne, ">": sp.Gt, ">=": sp.Ge}


class FueraDeAlcance(ValueError):
    """La entrada es válida pero requiere reglas que el módulo aún no admite."""


def _cota_racional(expr):
    if expr == X:
        return 1, 1
    if expr.is_Rational:
        return 0, max(abs(int(expr.p)).bit_length(), int(expr.q).bit_length())
    if expr.is_Pow and expr.exp.is_Integer and abs(expr.exp) <= 32:
        base = _cota_racional(expr.base)
        if base is not None:
            n = abs(int(expr.exp))
            return base[0] * n, base[1] * n + 1
    if expr.is_Add or expr.is_Mul:
        cotas = [_cota_racional(a) for a in expr.args]
        if all(cota is not None for cota in cotas):
            return sum(c[0] for c in cotas), sum(c[1] for c in cotas) + len(cotas)
    return None


def racional(expr):
    cota = _cota_racional(expr)
    if cota and cota[0] <= 32 and cota[1] <= 4096:
        return sp.cancel(expr, X)
    return None


def reducir(expr):
    reducido = racional(expr)
    return expr if reducido is None else reducido


@dataclass(frozen=True)
class Polos:
    pendiente: sp.Expr
    origen: sp.Expr

    def contiene(self, punto):
        return ((self.pendiente * punto + self.origen) / sp.pi - sp.S.Half).is_integer

    def texto(self):
        return f"{texto(self.pendiente * X + self.origen)} ≠ π/2 + kπ, k ∈ ℤ"


def afín(expr):
    pendiente = expr.coeff(X)
    origen = expr - pendiente * X
    if pendiente.is_Rational and X not in origen.free_symbols and origen.is_real:
        return pendiente, origen
    return None


def restriccion(expr, relacion):
    condicion = _RELACIONES[relacion](expr, 0)
    if condicion is sp.S.true:
        return REALES
    if condicion is sp.S.false:
        return VACIO
    if relacion == "!=" and expr.func is sp.cos:
        datos = afín(expr.args[0])
        if datos and datos[0]:
            return Polos(*datos)
    if expr.func is sp.Abs:
        return REALES if relacion == ">=" else restriccion(expr.args[0], "!=")
    if expr.is_Pow and expr.exp.is_positive and relacion == "!=":
        return restriccion(expr.base, "!=")
    if expr.is_Pow and expr.exp.is_positive and expr.base.is_nonnegative:
        return REALES if relacion == ">=" else restriccion(expr.base, "!=")
    reducido = racional(expr)
    if reducido is None:
        return None
    num, den = reducido.as_numer_denom()
    # Para una desigualdad, num/den y num·den tienen el mismo signo si den ≠ 0.
    prueba = num if relacion == "!=" else num * den
    polinomio = sp.Poly(prueba, X, domain=sp.QQ)
    denominador = sp.Poly(den, X, domain=sp.QQ)
    if max(polinomio.degree(), denominador.degree()) > 4:
        return None
    validos = sp.Union(*solve_poly_inequality(polinomio, relacion))
    return validos - sp.Union(*solve_poly_inequality(denominador, "=="))


@dataclass(frozen=True)
class Dominio:
    conjunto: sp.Set = REALES
    polos: tuple = ()
    pendientes: tuple = ()

    def restringir(self, expr, relacion):
        resuelto = restriccion(expr, relacion)
        if isinstance(resuelto, Polos):
            return Dominio(self.conjunto, tuple(dict.fromkeys((*self.polos, resuelto))), self.pendientes)
        if resuelto is None:
            condicion = (expr, relacion)
            return Dominio(self.conjunto, self.polos, tuple(dict.fromkeys((*self.pendientes, condicion))))
        return Dominio(self.conjunto & resuelto, self.polos, self.pendientes)

    def contiene(self, punto):
        condiciones = [self.conjunto.contains(punto), *(p.contiene(punto) for p in self.polos)]
        if condiciones[0] is sp.S.false or any(p is True for p in condiciones[1:]):
            return False
        if condiciones[0] is not sp.S.true or any(p is None for p in condiciones[1:]):
            return None
        for expr, relacion in self.pendientes:
            condicion = _RELACIONES[relacion](expr.subs(X, punto), 0)
            if condicion is sp.S.false:
                return False
            if condicion is not sp.S.true:
                return None
        return True

    def lado(self, punto, direccion):
        """La acumulación requiere un intervalo contiguo, no un punto aislado."""
        intervalos = self.conjunto.args if isinstance(self.conjunto, sp.Union) else (self.conjunto,)
        incierto = False
        for i in intervalos:
            if not isinstance(i, sp.Interval):
                continue
            extremos = (i.start <= punto, punto < i.end) if direccion > 0 else (i.start < punto, punto <= i.end)
            dentro = sp.And(*extremos)
            if dentro is sp.S.true:
                return None if self.pendientes else True
            incierto |= dentro is not sp.S.false
        return None if incierto else False

    def descripcion(self):
        extra = [p.texto() for p in self.polos]
        extra += [f"{texto(e)} {r.replace('!=', '≠').replace('>=', '≥')} 0" for e, r in self.pendientes]
        if self.conjunto == VACIO:
            return "∅"
        base = "ℝ" if self.conjunto == REALES else texto(self.conjunto)
        return " · ".join((base, *extra))


@dataclass(frozen=True)
class FuncionSimbolica:
    real: FuncionReal
    expresion: sp.Expr
    dominio: Dominio
    nodos: dict
    bases_variables: tuple


def adaptar_funcion(funcion):
    dominio = Dominio()
    nodos = {}
    bases_variables = []

    def exigir(expr, relacion):
        nonlocal dominio
        if dominio.conjunto != VACIO:
            dominio = dominio.restringir(expr, relacion)

    def traducir(nodo):
        valor = construir(nodo)
        nodos[nodo] = valor
        return valor

    def construir(nodo):
        if isinstance(nodo, ast.Constant):
            return sp.Rational(nodo.racional.numerator, nodo.racional.denominator)
        if isinstance(nodo, ast.Name):
            return {"x": X, "pi": sp.pi, "e": sp.E}[nodo.id]
        if isinstance(nodo, ast.UnaryOp):
            a = traducir(nodo.operand)
            return -a if isinstance(nodo.op, ast.USub) else a
        if isinstance(nodo, ast.Call):
            nombre, a = nodo.func.id, traducir(nodo.args[0])
            if nombre in ("log", "ln", "log10"):
                exigir(a, ">")
            elif nombre == "sqrt":
                exigir(a, ">=")
            elif nombre == "tan" and X in a.free_symbols:
                # SymPy convierte tan(x+π/2) en −cot(x). Conserva la forma
                # que permite ubicar los polos del argumento original.
                exigir(sp.cos(a, evaluate=False), "!=")
                return sp.tan(a, evaluate=False)
            elif nombre == "tan":
                exigir(sp.cos(a), "!=")
            return _FUNCIONES[nombre](a)
        a, b = traducir(nodo.left), traducir(nodo.right)
        op = type(nodo.op)
        if op is ast.Add:
            return a + b
        if op is ast.Sub:
            return a - b
        if op is ast.Mult:
            return a * b
        if op is ast.Div:
            exigir(b, "!=")
            return a / b
        if not nodo.exponente_variable:
            if not b.is_Integer or abs(b) > 32:
                raise FueraDeAlcance("Usa exponentes enteros de magnitud hasta 32 o √ para la raíz cuadrada.")
            if b < 0:
                exigir(a, "!=")
            cota = _cota_racional(a)
            if cota and max(cota) * abs(b) > 4096:
                raise FueraDeAlcance("La potencia excede el tamaño simbólico admitido.")
            return sp.Pow(a, b)
        # La herramienta admite la rama real continua descrita por exp(v·ln(u)).
        exigir(a, ">")
        bases_variables.append(a)
        return sp.Pow(a, b)

    expr = traducir(funcion.arbol)
    return FuncionSimbolica(funcion, expr, dominio, nodos, tuple(bases_variables))


def punto(texto_punto):
    funcion = adaptar_funcion(leer(texto_punto, constante=True))
    valor = funcion.expresion
    if funcion.dominio.contiene(sp.S.Zero) is not True or valor.is_finite is not True or valor.is_real is not True:
        raise ValueError("El punto debe ser una constante real finita y definida.")
    return valor


def texto(expr):
    if expr == sp.oo:
        return "+∞"
    if expr == -sp.oo:
        return "−∞"
    if isinstance(expr, sp.Interval):
        a = "(" if expr.left_open else "["
        b = ")" if expr.right_open else "]"
        return f"{a}{texto(expr.start)}, {texto(expr.end)}{b}"
    if isinstance(expr, sp.Union):
        return " ∪ ".join(texto(a) for a in expr.args)
    if isinstance(expr, sp.FiniteSet):
        return "{" + ", ".join(texto(a) for a in expr) + "}"
    return (sp.sstr(expr).replace("**", "^").replace("*", "·").replace("-", "−")
            .replace("pi", "π").replace("sin(", "sen(").replace("sqrt(", "√(")
            .replace("log(", "ln(").replace("sign(", "signo("))


def _mantisa(n, d):
    # La diferencia de longitudes da el exponente o una unidad de más.
    exponente = len(str(n)) - len(str(d))
    if exponente >= 0:
        d *= 10**exponente
    else:
        n *= 10**(-exponente)
    if n < d:
        n *= 10
        exponente -= 1
    return n, d, exponente


def _formato_racional(expr, p):
    n, d = abs(int(expr.p)), int(expr.q)
    escala = 10**p
    # SymPy entrega la fracción reducida. Si d divide la escala, gana el
    # decimal exacto, incluso por encima del umbral de notación científica.
    cientifica = escala % d != 0 and (n * escala < d or n > 10**12 * d)
    if cientifica:
        n, d, exponente = _mantisa(n, d)
    unidades, aproximado = redondear_cociente(n * escala, d)
    if cientifica and unidades == 10 * escala:
        unidades = escala
        exponente += 1
    entero, resto = divmod(unidades, escala)
    signo = "-" if expr.p < 0 and unidades else ""
    decimal = f"{signo}{entero}.{resto:0{p}d}"
    if cientifica:
        return f"≈ {decimal}E{exponente:+d}"
    return "≈ " + decimal if aproximado else decimal.rstrip("0").rstrip(".")


def numero(expr):
    exacto = texto(expr)
    formatos = {}
    if not expr.free_symbols and expr.is_real and expr.is_finite:
        for p in (2, 4, 6, 8):
            if expr.is_Rational:
                salida = _formato_racional(expr, p)
            elif abs(expr) < sp.Rational(1, 10**p) and expr != 0 or abs(expr) > 10**12:
                salida = f"≈ {expr.evalf(16):.{p}E}"
            else:
                salida = f"≈ {expr.evalf(24):.{p}f}"
            formatos[str(p)] = salida.replace("-", "−")
        if all(v == exacto for v in formatos.values()):
            formatos = {}
    return {"exacto": exacto, "formatos": formatos}

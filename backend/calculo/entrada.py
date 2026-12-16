"""Entrada de Cálculo, compartida por el formulario y el adaptador."""

import re

from ..funciones_reales import FuncionReal, depende_de_x

_PRODUCTO = re.compile(r"(?<![A-Za-z_])x(?=(?:sin|sen|cos|tan|exp|log10|log₁₀|log|ln|abs|sqrt)\s*\()")


def leer(texto, *, constante=False):
    if "=" in texto:
        raise ValueError("Escribe una expresión explícita sin signo igual.")
    if len(texto) > 512:
        raise ValueError("Escribe una función de x de hasta 512 caracteres.")
    funcion = FuncionReal(_PRODUCTO.sub("x*", texto))
    if constante and depende_de_x(funcion.arbol):
        raise ValueError("Escribe un número o una constante exacta sin x.")
    return funcion

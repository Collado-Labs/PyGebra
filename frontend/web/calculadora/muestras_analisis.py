"""Frontera entre coordenadas racionales del plano y los datos de gráfica y tabla."""

import math


AVISO_MUESTRAS = ("Se omitieron muestras que no se pueden representar con suficiente precisión "
                  "o que superan los límites del gráfico.")


def representable(valor):
    """Convierte a float para dibujar. Rechaza infinitos y ceros por subdesbordamiento."""
    numero = float(valor)
    # En la zona subnormal exigimos resolución suficiente para las seis cifras de la tabla.
    if not math.isfinite(numero) or (valor and (not numero or math.ulp(numero) / abs(numero) > 1e-6)):
        raise ArithmeticError("El valor no se puede representar en el plano.")
    return numero


def coordenada(numero):
    """Conserva las cifras que distinguen posiciones cercanas en lugar de recortar a seis."""
    return str(numero).removesuffix(".0")

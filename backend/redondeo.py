"""Aritmética entera para la presentación de racionales."""


def redondear_cociente(numerador: int, denominador: int) -> tuple[int, bool]:
    """Para enteros con denominador positivo, devuelve el entero más cercano
    (empate al par) y si se descartó una parte fraccionaria.
    """
    cociente, residuo = divmod(numerador, denominador)
    if 2 * residuo > denominador or (2 * residuo == denominador and cociente % 2):
        cociente += 1
    return cociente, residuo != 0

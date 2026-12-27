"""Frecuencias de una variable sin agrupar. Contrato en docs/estadistica.md."""

import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence, Set
from fractions import Fraction
from typing import Literal

from .parser_sistemas import convertir_a_numero

# No se ven y no son espacios para Python: el de ancho cero y la marca de orden de bytes.
_INVISIBLES = "\u200b\ufeff"
# NFC ordena las marcas combinantes en tiempo cuadrático: lo más largo no se normaliza y no se cuenta.
MAX_NORMALIZABLE = 4000


def normalizar_etiqueta(texto):
    """La etiqueta que se cuenta: en NFC y sin espacios ni invisibles en los extremos.

    El interior no se toca. Un texto de más de ``MAX_NORMALIZABLE`` caracteres solo se
    recorta; el motor lo rechaza. Contrato en docs/estadistica-entrada.md.
    """
    inicio, fin = 0, len(texto)
    while inicio < fin and (texto[inicio].isspace() or texto[inicio] in _INVISIBLES):
        inicio += 1
    while fin > inicio and (texto[fin - 1].isspace() or texto[fin - 1] in _INVISIBLES):
        fin -= 1
    texto = texto[inicio:fin]
    return unicodedata.normalize("NFC", texto) if len(texto) <= MAX_NORMALIZABLE else texto


def _orden_ordinal(orden):
    if not isinstance(orden, Sequence) or isinstance(orden, str) or not orden:
        raise ValueError("La variable ordinal requiere una secuencia de categorías en orden.")
    niveles = {}
    for categoria in orden:
        if not isinstance(categoria, str) or not (categoria := normalizar_etiqueta(categoria)):
            raise ValueError("Cada categoría del orden debe ser texto no vacío.")
        if len(categoria) > MAX_NORMALIZABLE:
            raise ValueError(f"Cada categoría del orden admite hasta {MAX_NORMALIZABLE} caracteres.")
        if categoria in niveles:
            raise ValueError("El orden contiene categorías repetidas.")
        niveles[categoria] = None
    return niveles


def tabla_frecuencias(
    celdas: Iterable[str | None],
    *,
    tipo: Literal["nominal", "ordinal", "numerico"],
    orden: Sequence[str] | None = None,
) -> dict:
    """Cuenta una columna de texto y calcula proporciones Fraction sobre los válidos.

    None y texto en blanco son ausentes. Solo el tipo ordinal exige orden.
    Devuelve filas observadas (ninguna sin válidos). Una configuración o celda
    inválida produce ValueError sin devolver resultados parciales.
    """
    if tipo not in ("nominal", "ordinal", "numerico"):
        raise ValueError("El tipo debe ser nominal, ordinal o numerico.")
    if tipo != "ordinal" and orden is not None:
        raise ValueError("Solo las variables ordinales admiten un orden explícito.")
    niveles = _orden_ordinal(orden) if tipo == "ordinal" else None
    if not isinstance(celdas, Iterable) or isinstance(celdas, (str, bytes, Mapping, Set)):
        raise ValueError("Se espera una columna de celdas en orden de entrada.")

    conteos = Counter()
    ausentes = 0
    for posicion, celda in enumerate(celdas, 1):
        if celda is not None and not isinstance(celda, str):
            raise ValueError(f"Celda {posicion}: se esperaba texto o None.")
        valor = normalizar_etiqueta(celda or "")
        if not valor:
            ausentes += 1
            continue
        if len(valor) > MAX_NORMALIZABLE:
            raise ValueError(f"Celda {posicion}: supera los {MAX_NORMALIZABLE} caracteres.")
        if niveles is not None and valor not in niveles:
            raise ValueError(f"Celda {posicion}: categoría fuera del orden declarado.")
        if tipo == "numerico":
            try:
                valor = convertir_a_numero(valor, limitar_entrada=True)
            except ValueError as error:
                raise ValueError(f"Celda {posicion}: {error}") from error
        conteos[valor] += 1

    validos = conteos.total()
    valores = conteos.keys()
    if niveles is not None:
        valores = [nivel for nivel in niveles if nivel in conteos]
    elif tipo == "numerico":
        valores = sorted(conteos)

    filas = []
    acumulada = 0
    for valor in valores:
        absoluta = conteos[valor]
        fila = {"valor": valor, "absoluta": absoluta, "relativa": Fraction(absoluta, validos)}
        if tipo != "nominal":
            acumulada += absoluta
            fila["absoluta_acumulada"] = acumulada
            fila["relativa_acumulada"] = Fraction(acumulada, validos)
        filas.append(fila)

    return {
        "tipo": tipo,
        "total": validos + ausentes,
        "validos": validos,
        "ausentes": ausentes,
        "filas": filas,
    }

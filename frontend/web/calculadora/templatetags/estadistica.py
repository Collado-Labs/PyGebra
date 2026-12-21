"""Colores de la gráfica de frecuencias, resueltos al pintar: sirve igual al calcular y al reabrir."""

from django import template

from ..apariencia_grafica import para_la_hoja

register = template.Library()


@register.simple_tag
def apariencia_de(resultado, apariencia=None):
    return para_la_hoja(apariencia, resultado["filas"])

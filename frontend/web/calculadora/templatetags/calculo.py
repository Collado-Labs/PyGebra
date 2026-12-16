"""Notación y gráfica de Cálculo con datos ya archivados."""

import json

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from ..calculo.figura import svg
from .componentes import notacion_texto

register = template.Library()


@register.filter
def valor_calculo(valor, igual=False):
    if not valor:
        return ""
    prefijo = "= " if igual else ""
    # Solo presentación (x^2 → x², 3·x → 3x): el valor archivado y el PDF conservan el texto del motor.
    exacto = prefijo + notacion_texto(valor["exacto"])
    formatos = {p: notacion_texto(v) if not igual or v.startswith("≈") else prefijo + notacion_texto(v)
                for p, v in valor.get("formatos", {}).items()}
    if not formatos:
        return exacto
    datos = {"exacto": exacto, "decimales": formatos,
             "aproximados": [p for p, v in formatos.items() if v.startswith("≈")]}
    return format_html('<span data-numeric="{}">{}</span>', json.dumps(datos, ensure_ascii=False), exacto)


@register.filter
def figura_calculo(datos):
    # El generador admite coordenadas numéricas y enumera su propio marcado SVG.
    return mark_safe(svg(datos))


@register.filter
def hay_huecos_calculo(datos):
    return any(m["tipo"] == "abierto" for m in datos["marcas"])

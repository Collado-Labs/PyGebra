"""Etiquetas de plantilla de los componentes compartidos de la calculadora."""

import re

from django import template
from django.template.loader import render_to_string
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

_ELEVADOS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
_POTENCIA = re.compile(r"\^(-?\d+)")
# 3·x, 2·(x + 1), «2 x» y «2 xy» del motor se escriben juntos, como en el cuaderno; x·sen(x) conserva su punto.
# El primer grupo conserva el producto del factor integrante, incluso con el dato sustituido.
_PRODUCTO = re.compile(r"(μ\((?:x₀|[xt]|−?\d+(?:/\d+)?)\)\s?·)|(?<=[\d)])\s?·\s?(?=[a-zA-Z(√])|(?<=\d) (?=[xyzt]+(?![a-zA-Z]))")
# √(5) → √5 con vínculo; ∫[a, b] → límites apilados, que el lector de pantalla oye «de a a b».
_MARCAS = re.compile(r"√\(([^()]*)\)|∫\[([^,\[\]]+), ([^\[\]]+)\]")


@register.simple_block_tag
def disclosure(content, titulo, id=None, clase="", nivel=3, abierto=False, detalle="", icono=""):
    """Bloque plegable nativo: {% disclosure titulo="Ver procedimiento" %}…{% enddisclosure %}.

    Renderiza details/summary reales, así que funciona sin JavaScript y con
    teclado. El título va dentro del summary como h3 (h4, h5 o h6 con nivel=4,
    5 o 6) para conservar la jerarquía de encabezados; `clase` añade clases al
    details, `detalle` un resumen secundario e `icono="opciones"` marca las
    opciones de configuración. El chevrón va siempre primero.
    """
    return render_to_string("calculadora/components/disclosure.html", {
        "contenido": content, "titulo": titulo, "id": id, "clase": clase,
        "nivel": nivel, "abierto": abierto, "detalle": detalle, "icono": icono,
    })


def notacion_texto(texto):
    """x^2 → x², 3·x → 3x y 2 x → 2x. Solo presentación: lo archivado y el PDF conservan su texto."""
    return _PRODUCTO.sub(r"\1", _POTENCIA.sub(lambda m: m[1].translate(_ELEVADOS), str(texto)))


@register.filter
def notacion(texto):
    """Notación de la hoja: la de notacion_texto, √(5) → √5 con su vínculo y ∫[a, b] con sus límites."""
    texto, partes, inicio = notacion_texto(texto), [], 0
    for marca in _MARCAS.finditer(texto):
        partes.append(escape(texto[inicio:marca.start()]))
        if marca[1] is not None:
            partes.append(f'√<span class="radicando">{escape(marca[1])}</span>')
        else:
            # Los límites apilados son una caja: sin el envoltorio, ∫ podría quedar solo al final del renglón.
            partes.append(f'<span class="integral">∫<span class="limites"><span class="sr-only">de </span>'
                          f'<sub>{escape(marca[2])}</sub><span class="sr-only"> a </span>'
                          f'<sup>{escape(marca[3])}</sup></span></span>')
        inicio = marca.end()
    partes.append(escape(texto[inicio:]))
    return mark_safe("".join(partes))

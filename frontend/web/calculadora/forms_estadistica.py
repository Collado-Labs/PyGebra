"""Entrada de la tabla de frecuencias y del CSV que puede rellenarla."""

import sys
import unicodedata
from functools import cache
from itertools import groupby

from django import forms

from backend.estadistica import MAX_NORMALIZABLE

from .forms_feedback import FormularioDeHoja
from .servicios_estadistica import MAX_CSV_KB, MAX_ETIQUETA, MAX_OBSERVACIONES, MAX_VARIABLE, TIPOS, celdas_de, lineas_de

MAX_INTERPRETACION = 4000


def _nombrar(valores, limite=12):
    """«a», «b» y 3 más: suficiente para corregir sin volcar la columna en un mensaje."""
    texto = ", ".join(f"«{valor[:MAX_ETIQUETA]}»" for valor in valores[:limite])
    return texto + (f" y {len(valores) - limite} más" if len(valores) > limite else "")


@cache
def sin_asignar():
    """Puntos de código que este Python no tiene asignados: pares «salto longitud» en hexadecimal.

    estadistica.js no aplica NFC a esos puntos, que un navegador con un Unicode más nuevo podría componer. Sale
    del Python que cuenta, sea cual sea su versión, y se calcula una vez por proceso.
    """
    pares, previo = [], 0
    for libre, grupo in groupby(range(sys.maxunicode + 1), lambda punto: unicodedata.category(chr(punto)) == "Cn"):
        if libre:
            inicio = final = next(grupo)
            for final in grupo:
                pass
            pares += inicio - previo, final - inicio
            previo = final
    return " ".join(f"{cifra:x}" for cifra in pares)


class FrecuenciasForm(FormularioDeHoja):
    variable = forms.CharField(label="Nombre de la variable", max_length=MAX_VARIABLE,
                               error_messages={"required": "Ponle nombre a la variable: encabeza la tabla y la gráfica."},
                               widget=forms.TextInput(attrs={"placeholder": "Por ejemplo, medio de transporte"}))
    definicion = forms.CharField(label="Definición (opcional)", max_length=400, required=False, widget=forms.Textarea(attrs={"rows": 2}),
                                 help_text="Qué se preguntó o midió, a quién y en qué unidad. Acompaña a la variable en el PDF.")
    datos = forms.CharField(label="Observaciones", strip=False,  # sin max_length: el navegador recortaría un pegado en silencio
                            error_messages={"required": "Escribe al menos una observación o importa un CSV."},
                            help_text="Una por línea. Una línea en blanco cuenta como dato ausente.",
                            widget=forms.Textarea(attrs={"rows": 10, "wrap": "off", "spellcheck": "false"}))
    tipo = forms.ChoiceField(label="Tipo de variable", choices=tuple(TIPOS.items()), widget=forms.RadioSelect,
                             error_messages={"required": "Elige el tipo de variable: decide el orden de la tabla y si hay acumuladas."})
    escala = forms.CharField(label="Orden de las categorías", required=False, max_length=6000,
                             help_text="Una por línea, de menor a mayor. Incluye también las que nadie eligió.",
                             widget=forms.Textarea(attrs={"rows": 5, "wrap": "off", "spellcheck": "false"}))
    decimal = forms.ChoiceField(label="Separador decimal", choices=(("punto", "Punto (2.5)"), ("coma", "Coma (2,5)")),
                                initial="punto", required=False, widget=forms.RadioSelect)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["datos"].widget.attrs["data-sin-asignar"] = sin_asignar()

    def clean_datos(self):
        # Se mira antes de recortar: strip() se llevaría el tabulador que delata una celda vecina vacía.
        for i, linea in enumerate(lineas_de(self.cleaned_data["datos"]), 1):
            if "\t" in linea:
                raise forms.ValidationError(
                    f"La observación {i} tiene tabuladores: parece que pegaste más de una columna y no se contó nada. "
                    "Tu texto sigue aquí. Copia solo las celdas de una columna y pégalas de nuevo, "
                    "o usa «Importar un CSV» y elige la columna.")
        celdas = celdas_de(self.cleaned_data["datos"])
        if len(celdas) > MAX_OBSERVACIONES:
            raise forms.ValidationError(f"Hay {len(celdas)} observaciones y se admiten hasta {MAX_OBSERVACIONES}.")
        for i, celda in enumerate(celdas, 1):
            if len(celda) > MAX_ETIQUETA:
                raise forms.ValidationError(f"La observación {i} tiene {len(celda)} caracteres y se admiten hasta {MAX_ETIQUETA}.")
            if any(unicodedata.category(c) == "Cc" for c in celda):
                raise forms.ValidationError(f"La observación {i} contiene un carácter de control que no se puede mostrar.")
        return celdas

    def _numeros(self, celdas):
        """Las celdas con punto decimal. Un signo distinto del declarado se señala, nunca se adivina."""
        coma = self.cleaned_data.get("decimal") == "coma"
        for i, celda in enumerate(celdas, 1):
            if coma and "." in celda or not coma and "," in celda:
                elegido, hallado = ("coma", "punto") if coma else ("punto", "coma")
                self.add_error("datos", f"La observación {i}, «{celda}», lleva {hallado} y el separador decimal elegido es "
                                        f"{elegido}. Cambia el separador o corrige el dato; los millares van sin separar.")
                return None
            if celda.count(",") > 1:
                self.add_error("datos", f"La observación {i}, «{celda}», tiene más de una coma.")
                return None
        return [celda.replace(",", ".") for celda in celdas] if coma else celdas

    def clean(self):
        datos = super().clean()
        tipo, celdas = datos.get("tipo"), datos.get("datos")
        datos["celdas"], datos["escala"] = celdas, celdas_de(datos.get("escala") or "") if tipo == "ordinal" else []
        datos["escala"] = [nivel for nivel in datos["escala"] if nivel]
        if celdas is None:
            return datos
        if tipo == "numerico":
            datos["celdas"] = self._numeros(celdas)
        elif tipo == "ordinal":
            observadas = list(dict.fromkeys(c for c in celdas if c))
            if not datos["escala"]:
                self.add_error("escala", f"Escribe las categorías de menor a mayor. En tus datos aparecen {_nombrar(observadas)}.")
            elif any(len(nivel) > MAX_NORMALIZABLE for nivel in datos["escala"]):
                self.add_error("escala", f"Cada categoría admite hasta {MAX_NORMALIZABLE} caracteres.")
            elif len(set(datos["escala"])) < len(datos["escala"]):
                self.add_error("escala", f"Hay categorías repetidas: "
                               f"{_nombrar([n for n in dict.fromkeys(datos['escala']) if datos['escala'].count(n) > 1])}.")
            elif fuera := [c for c in observadas if c not in datos["escala"]]:
                self.add_error("escala", f"Falta en el orden {_nombrar(fuera)}. Las mayúsculas y las tildes cuentan.")
        return datos


class CsvForm(FormularioDeHoja):
    """El importador, dentro de la misma hoja: rellena «Observaciones» y nada más."""

    archivo = forms.FileField(label="Archivo CSV", required=False, widget=forms.FileInput(attrs={"accept": ".csv,.tsv,.txt,text/csv"}),
                              help_text=f"Hasta {MAX_CSV_KB} KB y {MAX_OBSERVACIONES} filas. Se lee en tu equipo; solo se guarda la columna que uses.")
    # El texto viaja con la página para poder elegir otra columna sin volver a buscar el archivo.
    csv = forms.CharField(required=False, strip=False, widget=forms.Textarea(attrs={"hidden": True}))
    separador = forms.ChoiceField(label="Separador de columnas", required=False, choices=(
        ("", "Detectar"), ("coma", "Coma (,)"), ("punto_coma", "Punto y coma (;)"), ("tabulador", "Tabulador"),
        ("ninguno", "Una sola columna")))
    encabezado = forms.ChoiceField(label="Primera fila", required=False, initial="si", widget=forms.RadioSelect,
                                   choices=(("si", "Nombres de las columnas"), ("no", "Ya son datos")))
    columna = forms.IntegerField(required=False, min_value=0)
    # El último nombre que puso la aplicación: mientras la casilla lo conserve, se puede reemplazar.
    sugerido = forms.CharField(required=False, widget=forms.HiddenInput)

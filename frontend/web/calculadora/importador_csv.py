"""Importador CSV de una hoja: previsualizar un archivo y copiar una de sus columnas a un cuadro de texto.

La hoja anfitriona envía ``accion`` «previsualizar» o «usar» a su propia ruta, llama a ``importar`` y vuelve
a pintarse con ``calculadora/components/importar_csv.html`` dentro de su formulario (``multipart``), en un
bloque con ``id="importar"``. La lectura del archivo está en ``servicios_estadistica``.
"""

from django import forms

from .forms_feedback import FormularioDeHoja
from .servicios_estadistica import MAX_CSV_KB, MAX_OBSERVACIONES, CsvInvalido, columna_de, decodificar_csv, leer_csv, texto_de

SEPARADORES = {"": None, "coma": ",", "punto_coma": ";", "tabulador": "\t", "ninguno": ""}


class CsvForm(FormularioDeHoja):
    """El importador, dentro de la misma hoja: rellena un cuadro de datos y, si procede, su nombre."""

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

    @classmethod
    def para_hoja(cls, datos=None, sugerido=""):
        """El importador que acompaña a la hoja: nuevo, o con lo que se acaba de enviar."""
        if datos is None:
            return cls(initial={"encabezado": "si", "sugerido": sugerido})
        return cls(initial={clave: datos.get(clave, "") for clave in ("csv", "separador", "columna", "sugerido")}
                   | {"encabezado": datos.get("encabezado") or "si"})


def importar(datos, archivo, usar, *, campo_datos, campo_nombre):
    """(contexto del importador, campos de la hoja que cambian). Un CSV con problemas no toca la hoja.

    ``datos`` es la copia modificable de lo enviado: guarda el texto del archivo y el nombre sugerido.
    """
    csv = {"error": "", "avisos": [], "lectura": None, "usada": None}
    cambios = {}
    try:
        if archivo is not None:
            datos["csv"] = ""
            datos["csv"], aviso = decodificar_csv(archivo.read(MAX_CSV_KB * 1024 + 1))
            csv["avisos"] = [aviso] if aviso else []
        if not datos.get("csv", "").strip():
            raise CsvInvalido("Elige un archivo CSV y pulsa «Previsualizar».")
        lector = CsvForm(datos)
        if not lector.is_valid():
            raise CsvInvalido("Revisa las opciones del importador.")
        opciones = lector.cleaned_data
        lectura = csv["lectura"] = leer_csv(
            opciones["csv"].replace("\r\n", "\n"), SEPARADORES[opciones["separador"]], opciones["encabezado"] != "no")
        if usar and archivo is None:
            elegida = opciones["columna"]
            if elegida is None or elegida >= len(lectura["columnas"]):
                raise CsvInvalido("Elige una columna de la vista previa.")
            columna = csv["usada"] = columna_de(lectura, elegida)
            cambios[campo_datos] = texto_de(columna["celdas"])
            # No se pisa un nombre escrito a mano; sí el que puso la aplicación, venga del archivo que venga.
            if datos.get(campo_nombre, "").strip() in {"", datos.get("sugerido", "").strip()}:
                cambios[campo_nombre] = datos["sugerido"] = columna["nombre"]
    except CsvInvalido as error:
        csv["error"] = str(error)
    csv["abierto"] = csv["usada"] is None or bool(csv["error"])
    return csv, cambios

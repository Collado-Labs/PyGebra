"""Entrada explícita y parámetros exactos de las herramientas."""

from django import forms

from backend.calculo.entrada import leer

from ..forms_feedback import FormularioDeHoja


def _expresion(texto, *, constante=False):
    try:
        leer(texto, constante=constante)
    except ValueError as error:
        raise forms.ValidationError(str(error)) from error


class FuncionForm(FormularioDeHoja):
    funcion = forms.CharField(label="Función f(x)", max_length=512,
                              widget=forms.TextInput(attrs={"placeholder": "x²", "aria-describedby": "calculo-ayuda"}))
    def clean_funcion(self):
        texto = self.cleaned_data["funcion"]
        _expresion(texto)
        return texto


def _destino(texto):
    normal = texto.replace("−", "-").lower()
    if normal in {"+∞", "∞", "+inf", "inf"}:
        return "+∞"
    if normal in {"-∞", "-inf"}:
        return "−∞"
    _expresion(texto, constante=True)
    return texto


class DefinidaForm(FuncionForm):
    inferior = forms.CharField(label="Extremo inicial a", max_length=128)
    superior = forms.CharField(label="Extremo final b", max_length=128)

    def clean_inferior(self):
        return _destino(self.cleaned_data["inferior"])

    def clean_superior(self):
        return _destino(self.cleaned_data["superior"])


class DerivadaForm(FuncionForm):
    punto = forms.CharField(label="Punto de evaluación (opcional)", max_length=128, required=False,
                            widget=forms.TextInput(attrs={"placeholder": "2"}))

    def clean_punto(self):
        texto = self.cleaned_data["punto"]
        if texto:
            _expresion(texto, constante=True)
        return texto


class LimiteForm(DerivadaForm):
    punto = forms.CharField(label="Punto de acercamiento", max_length=128,
                            widget=forms.TextInput(attrs={"placeholder": "0 o π/2"}))
    lado = forms.ChoiceField(label="Acercamiento", choices=(
        ("ambos", "Ambos lados"), ("izquierda", "Por la izquierda"), ("derecha", "Por la derecha")),
        initial="ambos", required=False)

    def clean_punto(self):
        return _destino(self.cleaned_data["punto"])

    def clean_lado(self):
        return self.cleaned_data["lado"] or "ambos"

    def clean(self):
        datos = super().clean()
        if datos.get("punto") in {"+∞", "−∞"} and datos.get("lado") != "ambos":
            self.add_error("lado", "En infinito, el signo del destino fija la dirección. Selecciona Ambos lados.")
        return datos

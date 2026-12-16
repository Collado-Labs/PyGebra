"""Entradas de ecuaciones diferenciales ordinarias."""

from django import forms

from backend.parser_sistemas import convertir_a_numero

from .forms_feedback import FormularioDeHoja


class EcuacionDiferencialForm(FormularioDeHoja):
    metodo = forms.ChoiceField(label="Método", choices=(
        ("auto", "Elegir automáticamente"), ("clasificar", "Clasificar"), ("verificar", "Comprobar candidata"),
        ("lineal", "Integración directa o factor integrante"), ("separable", "Separación de variables"),
        ("exacta", "Ecuación exacta"), ("caracteristica", "Polinomio característico"),
    ))
    expresion = forms.CharField(label="Ecuación", max_length=480, help_text=(
        "Usa x e y, derivadas y′ e y″, y coeficientes racionales. Ejemplos de sintaxis: 2x, x^2, 1/3."
    ), widget=forms.TextInput(attrs={"spellcheck": "false"}))
    inicial = forms.CharField(label="Condición inicial", max_length=140, required=False, help_text=(
        "Escribe x₀; y₀ para primer orden o x₀; y₀; y′₀ para segundo orden. Puedes dejar el campo vacío."
    ))
    candidata = forms.CharField(label="Candidata y(x)", max_length=256, required=False,
                               help_text="Para comprobar una solución, escribe un polinomio de x.")

    def clean_inicial(self):
        texto = self.cleaned_data["inicial"]
        if not texto:
            return ()
        partes = texto.split(";")
        if len(partes) not in (2, 3) or any(not p.strip() for p in partes):
            raise forms.ValidationError("Separa dos o tres valores con punto y coma.")
        try:
            return tuple(convertir_a_numero(parte, limitar_entrada=True) for parte in partes)
        except ValueError as error:
            raise forms.ValidationError(str(error)) from error

    def clean(self):
        datos = super().clean()
        if datos.get("metodo") == "verificar" and "candidata" in datos and not datos["candidata"]:
            self.add_error("candidata", "Introduce la función candidata que quieres comprobar.")
        return datos

"""Formularios de operaciones polinómicas y vectoriales."""

from fractions import Fraction

from django import forms

from backend.parser_sistemas import convertir_a_numero

from .forms_feedback import FormularioDeHoja


class Coordenadas(forms.CharField):
    def __init__(self, *args, cantidad=(2, 3), **kwargs):
        super().__init__(*args, max_length=150, **kwargs)
        self.cantidad = cantidad

    def clean(self, value):
        texto = super().clean(value)
        if not texto:
            return ()
        partes = texto.replace("−", "-").split(";")
        if len(partes) not in self.cantidad or any(not p.strip() for p in partes):
            raise forms.ValidationError("Separa los valores con punto y coma.")
        try:
            return tuple(Fraction(convertir_a_numero(p, limitar_entrada=True)) for p in partes)
        except ValueError as error:
            raise forms.ValidationError(str(error)) from error


class Parametro(Coordenadas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, cantidad=(1,), **kwargs)

    def clean(self, value):
        return super().clean(value)[0]


def _polinomio(label, variables, required=True):
    return forms.CharField(label=label, required=required, max_length=256,
                           help_text=f"Polinomio en {variables}.", widget=forms.TextInput(attrs={"spellcheck": "false"}))


class CampoForm(FormularioDeHoja):
    p = _polinomio("Primera componente P", "x, y (y z si hay tres componentes)")
    q = _polinomio("Segunda componente Q", "x, y (y z si hay tres componentes)")
    r = _polinomio("Tercera componente R", "x, y, z", required=False)
    punto = Coordenadas(label="Punto de evaluación", required=False, help_text="Por ejemplo, 2; 3 o 2; 3; 0.")


class CurvaForm(FormularioDeHoja):
    p = _polinomio("Componente x(t)", "t")
    q = _polinomio("Componente y(t)", "t")
    r = _polinomio("Componente z(t)", "t", required=False)
    intervalo = Coordenadas(label="Tramo de t", cantidad=(2,), help_text="Inicio; final, por ejemplo 0; 2.")
    parametro = Parametro(label="Evalúa en t", help_text="Puedes escribir una fracción, como 1/2.")


class DiferencialForm(FormularioDeHoja):
    expresion = _polinomio("Función f", "x, y o x, y, z")
    punto = Coordenadas(label="Punto", help_text="Dos o tres coordenadas según la dimensión, por ejemplo 1; 2.")
    direccion = Coordenadas(label="Dirección", required=False, help_text="Vector no nulo separado por punto y coma.")


class IntegralForm(FormularioDeHoja):
    expresion = _polinomio("Integrando", "x, y (y z si se incluye su intervalo)")
    limite_x = Coordenadas(label="Cotas de x", cantidad=(2,), help_text="Inferior; superior.")
    limite_y = Coordenadas(label="Cotas de y", cantidad=(2,), help_text="Inferior; superior.")
    limite_z = Coordenadas(label="Cotas de z", cantidad=(2,), help_text="Déjalo vacío para una integral doble.", required=False)


class TrabajoForm(FormularioDeHoja):
    p = _polinomio("Primera componente P del campo", "x, y (y z si el campo es espacial)")
    q = _polinomio("Segunda componente Q del campo", "x, y (y z si el campo es espacial)")
    r = _polinomio("Tercera componente R del campo", "x, y, z", required=False)
    u = _polinomio("Componente x(t) de la trayectoria", "t")
    v = _polinomio("Componente y(t) de la trayectoria", "t")
    w = _polinomio("Componente z(t) de la trayectoria", "t", required=False)
    intervalo = Coordenadas(label="Cotas orientadas de t", cantidad=(2,), help_text="Inicio; final. El orden fija la orientación.")


class GeometriaForm(FormularioDeHoja):
    u = Coordenadas(label="Vector A", help_text="Separa sus componentes por punto y coma.")
    v = Coordenadas(label="Vector B", help_text="Usa la misma dimensión que A.")


class TeoremasForm(FormularioDeHoja):
    p = _polinomio("Primera componente P", "x, y (y z al aplicar Gauss)")
    q = _polinomio("Segunda componente Q", "x, y (y z al aplicar Gauss)")
    r = _polinomio("Tercera componente R", "x, y, z", required=False)
    limite_x = Coordenadas(label="Cotas de x", cantidad=(2,), help_text="Inferior; superior.")
    limite_y = Coordenadas(label="Cotas de y", cantidad=(2,), help_text="Inferior; superior.")
    limite_z = Coordenadas(label="Cotas de z", cantidad=(2,), help_text="Incluye z y la tercera componente para Gauss.", required=False)

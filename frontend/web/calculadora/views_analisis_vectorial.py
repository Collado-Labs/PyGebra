"""Hojas de trabajo de Análisis vectorial."""

from django.template.response import TemplateResponse
from django.views.decorators.http import require_http_methods

from backend import analisis_vectorial as av

from . import forms_analisis_vectorial as formularios
from .servicios_analisis_vectorial import presentar_analisis
from .teclados import perfiles_para

HERRAMIENTAS = {
    "geometria": (formularios.GeometriaForm, av.geometria, "Vectores A y B", {
        "proyeccion": ("Proyección en el plano", {"u": "3; 4", "v": "-2; 0"}),
        "area": ("Área en el espacio", {"u": "2; 0; 0", "v": "0; 3; 0"}),
    }),
    "curvas": (formularios.CurvaForm, av.curvas, "Curva paramétrica", {
        "parabola": ("Parábola", {"p": "t", "q": "t^2", "intervalo": "-1; 2", "parametro": "1"}),
        "recta": ("Recta espacial", {"p": "3t", "q": "4t", "r": "12t", "intervalo": "-1; 1", "parametro": "0"}),
    }),
    "diferencial": (formularios.DiferencialForm, av.diferencial, "Función y punto", {
        "direccional": ("Derivada direccional", {"expresion": "x^2+2y^2", "punto": "1; 1", "direccion": "3; 4"}),
        "silla": ("Punto de silla", {"expresion": "x^2-y^2", "punto": "0; 0"}),
    }),
    "integracion": (formularios.IntegralForm, av.integracion, "Integrando y región", {
        "rectangulo": ("Rectángulo", {"expresion": "x*y", "limite_x": "0; 2", "limite_y": "0; 3"}),
        "caja": ("Caja", {"expresion": "x+z^2", "limite_x": "-1; 1", "limite_y": "0; 1", "limite_z": "0; 3"}),
    }),
    "campos": (formularios.CampoForm, av.campos, "Componentes del campo", {
        "rotacion": ("Campo de rotación", {"p": "-y", "q": "x", "punto": "0; 0"}),
        "potencial": ("Campo conservativo", {"p": "2x*y", "q": "x^2+3y^2", "punto": "1; 1"}),
        "espacial": ("Campo espacial", {"p": "z", "q": "x", "r": "y", "punto": "1; 2; 3"}),
    }),
    "trabajo": (formularios.TrabajoForm, av.trabajo, "Campo y trayectoria", {
        "recorrido": ("Rotación a lo largo de una parábola", {"p": "-y", "q": "x", "u": "t", "v": "t^2", "intervalo": "0; 1"}),
    }),
    "teoremas": (formularios.TeoremasForm, av.teoremas, "Campo y frontera", {
        "green": ("Green en un rectángulo", {"p": "-y", "q": "x", "limite_x": "0; 2", "limite_y": "0; 3"}),
        "gauss": ("Gauss en una caja", {"p": "x", "q": "y", "r": "z", "limite_x": "0; 1", "limite_y": "0; 2", "limite_z": "0; 3"}),
    }),
}


@require_http_methods(["GET", "POST"])
def analisis_vectorial(request, operacion):
    formulario, calcular, titulo, ejemplos = HERRAMIENTAS[operacion]
    resultado = None
    if request.method == "POST":
        form = formulario(request.POST)
        if form.is_valid():
            try:
                enunciado = " · ".join(f"{campo.label}: {campo.data}" for campo in form if campo.data)
                resultado = presentar_analisis(calcular, form.cleaned_data, enunciado)
            except ValueError as error:
                form.add_error(None, str(error))
    else:
        _, datos = ejemplos.get(request.GET.get("ejemplo"), ("", {}))
        form = formulario(initial=datos)
    return TemplateResponse(request, "calculadora/modules/analisis/base.html", {
        "form": form, "resultado": resultado, "titulo_entrada": titulo, "accion": "Calcular",
        "ejemplos": [(clave, datos[0]) for clave, datos in ejemplos.items()], "perfil_entrada": "polinomio",
        "perfiles_teclado": perfiles_para("polinomio", "numerico"),
    })

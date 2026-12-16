"""Hoja de trabajo de ecuaciones diferenciales."""

from django.template.response import TemplateResponse
from django.views.decorators.http import require_http_methods

from backend.ecuaciones_diferenciales import EvaluacionNoAdmitida

from .forms_edo import EcuacionDiferencialForm
from .servicios_edo import presentar_edo
from .teclados import perfiles_para

EJEMPLOS = {
    "integracion": ("Integración directa", "y′ = 3x^2 − 2", "0; 1", "lineal", ""),
    "lineal": ("Factor integrante", "y′ + 2x*y = 0", "0; 3", "lineal", ""),
    "separacion": ("Separación", "y′ = y^2", "0; 1", "separable", ""),
    "exacta": ("Ecuación exacta", "2x + 2y*y′ = 0", "0; 2", "exacta", ""),
    "segundo-orden": ("Segundo orden", "y″ + y = 0", "0; 0; 1", "caracteristica", ""),
    "comprobar": ("Comprobar candidata", "y″ + y = x", "0; 0; 1", "verificar", "x"),
}


@require_http_methods(["GET", "POST"])
def ecuacion_diferencial(request):
    resultado = None
    if request.method == "POST":
        form = EcuacionDiferencialForm(request.POST)
        if form.is_valid():
            try:
                resultado = presentar_edo(form.cleaned_data)
            except EvaluacionNoAdmitida as error:
                form.add_error(error.campo, str(error))
            except ValueError as error:
                form.add_error(None, str(error))
    else:
        ejemplo = EJEMPLOS.get(request.GET.get("ejemplo"))
        inicial = dict(zip(("expresion", "inicial", "metodo", "candidata"), ejemplo[1:])) if ejemplo else {"metodo": "auto"}
        form = EcuacionDiferencialForm(initial=inicial)
    return TemplateResponse(request, "calculadora/modules/analisis/base.html", {
        "form": form, "resultado": resultado, "titulo_entrada": "Ecuación ordinaria", "accion": "Resolver",
        "ejemplos": [(clave, datos[0]) for clave, datos in EJEMPLOS.items()], "perfil_entrada": "edo",
        "perfiles_teclado": perfiles_para("edo", "numerico"),
    })

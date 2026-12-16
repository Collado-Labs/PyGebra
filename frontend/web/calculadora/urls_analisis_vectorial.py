"""Rutas de análisis vectorial dentro de calculadora."""

from django.urls import path

from .views_analisis_vectorial import analisis_vectorial

urlpatterns = [
    path("geometria/", analisis_vectorial, {"operacion": "geometria"}, name="geometria-vectorial"),
    path("curvas/", analisis_vectorial, {"operacion": "curvas"}, name="curvas-vectoriales"),
    path("gradiente/", analisis_vectorial, {"operacion": "diferencial"}, name="gradiente-direccional"),
    path("integrales/", analisis_vectorial, {"operacion": "integracion"}, name="integrales-cartesianas"),
    path("campos/", analisis_vectorial, {"operacion": "campos"}, name="campos-vectoriales"),
    path("trabajo/", analisis_vectorial, {"operacion": "trabajo"}, name="integral-linea"),
    path("teoremas/", analisis_vectorial, {"operacion": "teoremas"}, name="teoremas-vectoriales"),
]

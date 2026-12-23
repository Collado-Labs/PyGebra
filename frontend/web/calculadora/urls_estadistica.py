"""Rutas de Estadística dentro del espacio calculadora."""

from django.urls import path

from .views_estadistica import tabla_frecuencias

urlpatterns = [path("frecuencias/", tabla_frecuencias, name="tabla-frecuencias")]

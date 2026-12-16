"""Rutas de ecuaciones diferenciales dentro del espacio calculadora."""

from django.urls import path

from .views_edo import ecuacion_diferencial

urlpatterns = [path("ordinarias/", ecuacion_diferencial, name="ecuaciones-ordinarias")]

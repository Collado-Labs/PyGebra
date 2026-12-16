from django.urls import path

from . import views

urlpatterns = [
    path("derivadas/", views.derivada, name="derivadas-funciones"),
    path("limites/", views.limite, name="limites-funciones"),
    path("integrales/indefinidas/", views.primitiva, name="integrales-indefinidas"),
    path("integrales/definidas/", views.definida, name="integrales-definidas"),
]

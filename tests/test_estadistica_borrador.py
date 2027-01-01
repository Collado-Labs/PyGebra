"""Un envío rechazado de la interpretación sigue siendo un borrador: ni se archiva ni se pierde.

Cada prueba pide la página real a Django y ejecuta el estadistica.js real sobre ella con
estadistica_borrador_runner.mjs (Node, sin navegador). Datos inventados.
"""

import json
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from frontend.web.calculadora.resoluciones.almacen import AlmacenNoDisponible, almacen
from tests.test_estadistica_web import RUTA, HojaTests, envio, setUpModule, tearDownModule  # noqa: F401

NODE = shutil.which("node")
RUNNER = Path(__file__).with_name("estadistica_borrador_runner.mjs")
ALMACEN_DE_LA_HOJA = "frontend.web.calculadora.views_estadistica.almacen"


class _Hoja(HTMLParser):
    """Lo que estadistica.js lee de la página: el cuadro, su marca y si el texto está sin archivar."""

    def __init__(self):
        super().__init__()
        self.datos = {"formulario": False, "marca": "", "resolucion": "", "partida": "", "valor": "", "pendiente": False, "descartar": False,
                      "cuadro": False}
        self._en_formulario = self._en_cuadro = False

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        if etiqueta == "form" and "data-interpretacion" in atributos:
            self._en_formulario = self.datos["formulario"] = True
        elif etiqueta == "input" and self._en_formulario and atributos.get("name") in ("marca", "resolucion", "partida"):
            self.datos[atributos["name"]] = atributos["value"]
        elif etiqueta == "textarea" and atributos.get("id") == "id_interpretacion":
            self._en_cuadro = self.datos["cuadro"] = True
            self.datos["pendiente"] = "data-pendiente" in atributos
        elif etiqueta == "a" and "data-descartar" in atributos:
            self.datos["descartar"] = True

    def handle_endtag(self, etiqueta):
        if etiqueta == "form":
            self._en_formulario = False
        elif etiqueta == "textarea" and self._en_cuadro:
            self._en_cuadro = False
            # El navegador descarta el salto que sigue a <textarea>.
            self.datos["valor"] = self.datos["valor"].removeprefix("\n")

    def handle_data(self, datos):
        if self._en_cuadro:
            self.datos["valor"] += datos


def leer(respuesta):
    hoja = _Hoja()
    hoja.feed(respuesta.content.decode())
    assert hoja.datos["cuadro"], "la página no trae el cuadro de la interpretación"
    return hoja.datos


def crlf(texto):
    """Como lo envía un navegador."""
    return texto.replace("\n", "\r\n")


@unittest.skipUnless(NODE, "hace falta Node para ejecutar estadistica.js")
class BorradorTests(HojaTests):
    def setUp(self):
        super().setUp()
        self.pestana = {}  # sessionStorage: dura lo que la pestaña

    def cargar(self, respuesta, *acciones, tipo="navigate", servidor=None, sin_uuid=False):
        """Carga esa página en la pestaña. ``servidor`` es lo que respondería si la hoja vuelve a preguntar (None:
        sin red; «nunca»: no llega); las ``acciones`` ocurren antes de que llegue."""
        vigente = servidor if servidor in (None, "nunca") else leer(servidor) | {"ok": servidor.status_code < 400}
        entrada = {"hoja": leer(respuesta), "almacen": self.pestana, "tipo": tipo, "acciones": list(acciones),
                   "vigente": vigente, "sin_uuid": sin_uuid}
        proceso = subprocess.run([NODE, str(RUNNER)], input=json.dumps(entrada), capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(proceso.returncode, 0, proceso.stderr)
        salida = json.loads(proceso.stdout)
        self.pestana, self.anterior = salida.pop("almacen"), salida.pop("anterior")
        self.peticiones, self.partida, self.otra = salida.pop("peticiones"), salida.pop("partida", None), salida.pop("otra")
        return salida

    @staticmethod
    def otra_pagina(respuesta, *acciones, tipo="navigate"):
        """Otra página de la misma pestaña: mismo borrador, otro documento. La primera duerme mientras en la caché de retroceso."""
        return ["otra", {"hoja": leer(respuesta), "tipo": tipo, "acciones": list(acciones)}]

    @staticmethod
    def contestar(consulta, respuesta):
        """El servidor contesta ahora, y con esa página, la consulta número ``consulta`` de la hoja."""
        return ["responder", leer(respuesta) | {"ok": True}, consulta]

    def ficha(self, nota="Nota corta"):
        identificador = self.calcular().context["resolucion_cuaderno"]["id"]
        if nota:
            self.cliente.post(RUTA, envio(identificador, nota))
        return identificador

    def abrir(self, identificador):
        return self.cliente.get(f"{RUTA}?resolucion={identificador}")

    def archivada(self, identificador):
        return json.loads(almacen().obtener(identificador)[1])["resultado"]["interpretacion"]

    def borradores(self):
        return [v for c, v in self.pestana.items() if not c.endswith(("-rechazado", "-partida"))]

    def rechazar(self, identificador, texto, **otros):
        """Escribe en la ficha, envía y devuelve la página de rechazo del cuaderno ocupado."""
        self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
        campos = envio(identificador, crlf(texto), **otros)
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            return self.cliente.post(RUTA, campos)

    def assert_recuperado(self, identificador, texto, archivada="Nota corta"):
        """Reabrir la ficha en la misma pestaña: vuelve el texto, se dice y avisa al salir."""
        pagina = self.abrir(identificador)
        self.assertEqual(leer(pagina)["valor"], archivada)
        self.assertEqual(self.cargar(pagina), {"valor": texto, "recuperado": True, "advierte": True})
        self.assertEqual(self.archivada(identificador), archivada)

    def test_el_rechazo_por_largo_devuelve_el_texto_integro_avisa_y_se_recupera(self):
        for texto in ("m" * 4001, "  \n\n" + "m" * 4001 + "  \n\n\t"):
            with self.subTest(extremos=texto[:2]):
                self.pestana = {}
                identificador = self.ficha()
                self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
                rechazo = self.cliente.post(RUTA, envio(identificador, crlf(texto)))
                self.assertContains(rechazo, 'role="alert"')
                self.assertContains(rechazo, "tiene 4001 caracteres")
                self.assertEqual(leer(rechazo)["valor"], texto)  # también sin JavaScript
                self.assertEqual(self.cargar(rechazo), {"valor": texto, "recuperado": False, "advierte": True})
                self.assertEqual(self.borradores(), [texto])
                self.assert_recuperado(identificador, texto)

    def test_el_cuaderno_ocupado_no_borra_el_borrador_ni_cuando_solo_cambian_espacios(self):
        for texto in ("  Párrafo nuevo sin guardar.\n\n", "Nota corta  \n\n"):
            with self.subTest(texto=texto):
                self.pestana = {}
                identificador = self.ficha()
                rechazo = self.rechazar(identificador, texto)
                self.assertContains(rechazo, "no está disponible")
                self.assertEqual(leer(rechazo)["valor"], texto)
                self.assertTrue(self.cargar(rechazo)["advierte"])
                self.assert_recuperado(identificador, texto)

    def test_un_guardado_valido_limpia_el_borrador_tambien_despues_de_un_rechazo(self):
        for extra in ({}, {"seguir": "pdf"}):
            with self.subTest(**extra):
                self.pestana = {}
                identificador = self.ficha()
                rechazo = self.rechazar(identificador, "Primer intento  ")
                self.cargar(rechazo, ["escribir", "Segundo intento  \n"], ["enviar"])
                guardado = self.cliente.post(RUTA, envio(identificador, "Segundo intento  \r\n", **extra))
                self.assertEqual(guardado.status_code, 302)
                self.assertEqual(self.archivada(identificador), "Segundo intento")  # el guardado sigue recortando
                pagina = self.abrir(identificador)
                self.assertEqual(self.cargar(pagina), {"valor": "Segundo intento", "recuperado": False, "advierte": False})
                self.assertEqual(self.pestana, {})

    def test_la_ficha_que_hereda_el_numero_no_hereda_el_texto_ni_se_escribe(self):
        vieja = self.ficha(nota="")
        texto = "\nSobre la ficha borrada  \n"
        atrasado = envio(vieja, crlf(texto))
        self.cargar(self.abrir(vieja), ["escribir", texto], ["enviar"])
        almacen().eliminar([vieja])
        nueva = self.ficha(nota="")
        self.assertEqual(nueva, vieja)  # recreación idéntica con el mismo número
        rechazo = self.cliente.post(RUTA, atrasado)
        hoja = leer(rechazo)
        self.assertEqual((hoja["valor"], hoja["marca"], hoja["descartar"]), (texto, "", False))
        self.assertTrue(self.cargar(rechazo)["advierte"])
        self.assertEqual(self.archivada(nueva), "")
        self.assertEqual(self.cargar(self.abrir(nueva)), {"valor": "", "recuperado": False, "advierte": False})

    def test_el_cuaderno_reabierto_deja_el_texto_de_solo_lectura_y_avisa(self):
        identificador = self.ficha()
        texto = "  Escrito antes de reabrir el cuaderno\n\n"
        self.cargar(self.abrir(identificador), ["escribir", texto], ["enviar"])
        rechazo = self.cliente.post(RUTA, envio(identificador, crlf(texto), apertura="otra"))
        hoja = leer(rechazo)
        self.assertEqual((hoja["formulario"], hoja["valor"]), (False, texto))
        self.assertTrue(self.cargar(rechazo)["advierte"])
        self.assert_recuperado(identificador, texto)

    def test_volver_sin_este_texto_lo_descarta_y_abrirlo_en_otra_pestana_no(self):
        identificador = self.ficha()
        rechazo = self.rechazar(identificador, "Texto a descartar")
        self.assertTrue(self.cargar(rechazo, ["descartar", {"ctrlKey": True}])["advierte"])
        self.assertEqual(self.borradores(), ["Texto a descartar"])
        self.assertFalse(self.cargar(rechazo, ["descartar"])["advierte"])
        self.assertEqual(self.pestana, {})
        self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": "Nota corta", "recuperado": False, "advierte": False})

    def test_una_pagina_de_rechazo_repetida_no_pisa_un_borrador_mas_nuevo(self):
        identificador = self.ficha()
        rechazo = self.rechazar(identificador, "Rechazado")
        for tipo in ("back_forward", "reload"):
            with self.subTest(tipo=tipo):
                self.pestana = {}
                self.cargar(rechazo)
                self.cargar(rechazo, ["escribir", "Rechazado y ampliado"])
                self.assertEqual(self.cargar(rechazo, tipo=tipo), {"valor": "Rechazado y ampliado", "recuperado": True, "advierte": True})
                self.assertEqual(self.borradores(), ["Rechazado y ampliado"])
        # Volver atrás a esa página cuando el borrador ya se guardó o descartó no lo resucita.
        self.pestana = {}
        self.assertTrue(self.cargar(rechazo, tipo="back_forward")["advierte"])
        self.assertEqual(self.pestana, {})

    def test_sin_fetch_los_colores_no_hacen_pasar_el_borrador_por_archivado(self):
        identificador = self.ficha()
        for texto, pendiente in (("Borrador sin guardar\n", True), ("Nota corta", False)):
            with self.subTest(texto=texto):
                pagina = self.cliente.post(RUTA, envio(identificador, crlf(texto), aplicar="1"))
                hoja = leer(pagina)
                self.assertEqual((hoja["valor"], hoja["pendiente"]), (texto, pendiente))
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            fallo = self.cliente.post(RUTA, envio(identificador, "Borrador", aplicar="1"))
        self.assertTrue(leer(fallo)["pendiente"])

    def guardar_hacia_el_pdf(self, identificador, pagina, texto="  Nota hacia el PDF  \n"):
        """Escribe en esa página y la guarda con «Guardar y preparar PDF»; la de exportar no ejecuta estadistica.js."""
        self.cargar(pagina, ["escribir", texto], ["enviar"])
        self.assertEqual(self.cliente.post(RUTA, envio(identificador, crlf(texto), seguir="pdf")).status_code, 302)
        self.assertEqual(self.archivada(identificador), texto.strip())

    def test_atras_a_una_hoja_anterior_al_guardado_no_dice_que_falta_guardar(self):
        # «Atrás» sin caché de retroceso puede repintar la hoja tal como era antes de guardar.
        for origen in ("reabierta", "recién calculada", "de rechazo"):
            with self.subTest(origen=origen):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                if origen == "de rechazo":
                    antigua = self.rechazar(identificador, "Primer intento")
                else:
                    antigua = self.abrir(identificador) if origen == "reabierta" else self.calcular()
                self.guardar_hacia_el_pdf(identificador, antigua)
                salida = self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
                self.assertEqual(salida, {"valor": "Nota hacia el PDF", "recuperado": False, "advierte": False})
                self.assertEqual(self.pestana, {})
                self.assertEqual(self.peticiones, [f"{RUTA}?resolucion={identificador}"])

    def test_atras_sin_confirmar_el_guardado_conserva_el_borrador_y_lo_dice(self):
        identificador = self.ficha()
        antigua = self.abrir(identificador)
        self.cargar(antigua, ["escribir", "No llegó a guardarse"], ["enviar"])
        borrador = dict(self.pestana)
        sin_cambios = self.abrir(identificador)
        con_error = self.cliente.post(RUTA, envio(identificador, "No llegó a guardarse", aplicar="1"))
        con_error.status_code = 500  # trae la hoja y el mismo texto, pero es un error
        self.cliente.post(RUTA, envio(identificador, "Nota de otra ventana"))
        for caso, servidor in (("sin red", None), ("error del servidor", con_error), ("la respuesta no llega", "nunca"),
                               ("la nota sigue como estaba", sin_cambios), ("otra ventana guardó otra", self.abrir(identificador))):
            with self.subTest(caso=caso):
                self.pestana = dict(borrador)
                salida = self.cargar(antigua, tipo="back_forward", servidor=servidor)
                self.assertEqual(salida, {"valor": "No llegó a guardarse", "recuperado": True, "advierte": True})
                self.assertEqual(self.pestana, borrador)

    def test_atras_solo_borra_si_nada_cambio_mientras_respondia(self):
        texto = "Nota hacia el PDF  \n"
        casos = (  # (mientras responde, el cuadro, borrador que queda, ¿avisa al salir?)
            ("nada", [], "Nota hacia el PDF", [], False),
            ("escribe otra cosa", [["escribir", "Más nuevo"]], "Más nuevo", ["Más nuevo"], True),
            ("vuelve a la nota antigua", [["escribir", "Nota corta"]], "Nota corta", ["Nota corta"], True),
            ("guarda lo que ve", [["enviar"]], texto, [texto], False),
            ("escribe y guarda", [["escribir", "Más nuevo"], ["enviar"]], "Más nuevo", ["Más nuevo"], False),
            ("la pestaña guarda algo distinto", [["almacen", "Más nuevo"]], texto, ["Más nuevo"], True))
        for nombre, acciones, valor, queda, advierte in casos:
            with self.subTest(mientras=nombre):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                antigua = self.abrir(identificador)
                self.guardar_hacia_el_pdf(identificador, antigua, texto)
                salida = self.cargar(antigua, *acciones, tipo="back_forward", servidor=self.abrir(identificador))
                self.assertEqual((salida["valor"], salida["advierte"], self.borradores()), (valor, advierte, queda))
                self.assertEqual(salida["recuperado"], bool(acciones))

    def test_atras_descartar_mientras_responde_no_reaparece_ni_cambia_el_cuadro(self):
        identificador = self.ficha()
        rechazo = self.rechazar(identificador, "Primer intento")
        self.guardar_hacia_el_pdf(identificador, rechazo, "Segundo intento  ")
        salida = self.cargar(rechazo, ["descartar"], tipo="back_forward", servidor=self.abrir(identificador))
        self.assertEqual((salida["valor"], salida["advierte"], self.pestana), ("Segundo intento  ", False, {}))

    def test_atras_con_la_misma_nota_guardada_por_otra_ventana_no_la_da_por_pendiente(self):
        identificador = self.ficha()
        antigua = self.abrir(identificador)
        self.cargar(antigua, ["escribir", "La misma en las dos"])
        self.cliente.post(RUTA, envio(identificador, "La misma en las dos"))
        salida = self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
        self.assertEqual(salida, {"valor": "La misma en las dos", "recuperado": False, "advierte": False})
        self.assertEqual(self.pestana, {})

    def test_atras_no_da_por_guardado_un_rechazo_que_solo_difiere_en_espacios(self):
        identificador = self.ficha()
        texto = "Nota corta  \n\n"
        antigua = self.abrir(identificador)
        self.cargar(self.rechazar(identificador, texto))  # la página de rechazo anota que no se guardó
        salida = self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
        self.assertEqual(salida, {"valor": texto, "recuperado": True, "advierte": True})
        self.assertEqual(self.borradores(), [texto])

    def test_atras_con_otra_ficha_en_ese_numero_no_la_toma_por_guardada(self):
        identificador = self.ficha()
        antigua = self.abrir(identificador)
        self.cargar(antigua, ["escribir", "Mismo texto"], ["enviar"])
        almacen().eliminar([identificador])
        self.assertEqual(self.ficha(nota="Mismo texto"), identificador)
        salida = self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
        self.assertEqual(salida, {"valor": "Mismo texto", "recuperado": True, "advierte": True})
        self.assertEqual(self.borradores(), ["Mismo texto"])

    # ---- De qué nota parte cada borrador (tests/test_estadistica_concurrencia.py prueba la comparación al guardar) ----

    def enviar(self, identificador, **otros):
        """Guarda lo que quedó en el cuadro con la referencia que lleva el formulario."""
        return self.cliente.post(RUTA, envio(identificador, crlf(otros.pop("texto")), partida=self.partida, **otros))

    def assert_pregunta(self, respuesta, guardada, mia):
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "decide cuál se queda")
        self.assertIn(f">\n{guardada}</textarea>", respuesta.content.decode())
        self.assertEqual(leer(respuesta)["valor"], mia)

    def test_un_borrador_recuperado_no_sustituye_la_nota_que_otra_ventana_guardo_despues(self):
        def sin_enviar(identificador):
            self.cargar(self.abrir(identificador), ["escribir", "Mi borrador"])

        def rechazado(identificador):
            self.cargar(self.rechazar(identificador, "Mi borrador"))

        for nombre, preparar in (("sin enviar", sin_enviar), ("rechazado", rechazado)):
            with self.subTest(borrador=nombre):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                preparar(identificador)
                self.cliente.post(RUTA, envio(identificador, "De otra ventana"))
                salida = self.cargar(self.abrir(identificador))
                self.assertEqual((salida["valor"], salida["recuperado"], self.otra), ("Mi borrador", True, True))
                self.assertEqual(self.archivada(identificador), "De otra ventana")  # reabrir no escribe
                pregunta = self.enviar(identificador, texto=salida["valor"])
                self.assert_pregunta(pregunta, "De otra ventana", "Mi borrador")
                self.assertEqual(self.archivada(identificador), "De otra ventana")
                # Salir de la página que pregunta no decide nada: al reabrir, sigue siendo un borrador antiguo.
                self.cargar(pregunta)
                self.assertEqual(self.cargar(self.abrir(identificador))["valor"], "Mi borrador")
                self.assertTrue(self.otra)
                self.assert_pregunta(self.enviar(identificador, texto="Mi borrador"), "De otra ventana", "Mi borrador")

    def test_un_borrador_recuperado_se_guarda_sin_preguntar_si_la_nota_no_cambio(self):
        identificador = self.ficha()
        self.cargar(self.rechazar(identificador, "Mi borrador"))
        self.cargar(self.abrir(identificador))
        self.assertFalse(self.otra)
        self.assertEqual(self.enviar(identificador, texto="Mi borrador").status_code, 302)

    def test_un_borrador_sin_referencia_no_pasa_por_reciente(self):
        identificador = self.ficha()
        self.pestana = {f"pygebra-borrador-{almacen().marca(identificador)}": "De una hoja anterior"}
        self.cargar(self.abrir(identificador))
        self.assertTrue(self.otra)
        self.assert_pregunta(self.enviar(identificador, texto="De una hoja anterior"), "Nota corta", "De una hoja anterior")

    def test_seguir_escribiendo_tras_volver_del_pdf_no_choca_con_lo_que_uno_mismo_guardo(self):
        for cache in (False, True):
            for cuando in ("antes de la respuesta", "después"):
                with self.subTest(cache_de_retroceso=cache, escribe=cuando):
                    self.pestana = {}
                    almacen().eliminar([f["id"] for f in almacen().listar()])
                    identificador = self.ficha()
                    antigua, sigue = self.abrir(identificador), ["escribir", "Nota hacia el PDF, ampliada"]
                    if cache:
                        self.cliente.post(RUTA, envio(identificador, "Nota hacia el PDF"))
                        acciones = [["escribir", "Nota hacia el PDF"], ["enviar"], ["volver"]]
                        self.cargar(antigua, *acciones, *([sigue] if cuando != "después" else []), servidor=self.abrir(identificador))
                    else:
                        self.guardar_hacia_el_pdf(identificador, antigua)
                        self.cargar(antigua, *([sigue] if cuando != "después" else []), tipo="back_forward", servidor=self.abrir(identificador))
                    self.assertEqual(self.partida, leer(self.abrir(identificador))["partida"])
                    self.assertFalse(self.otra)
                    if cuando == "después":
                        self.assertEqual(self.pestana, {})
                    else:
                        self.cargar(self.abrir(identificador))  # y el borrador también lo sabe al reabrir
                        self.assertFalse(self.otra)
                    self.assertEqual(self.enviar(identificador, texto=sigue[1]).status_code, 302)

    def test_volver_a_una_hoja_cuya_nota_cambio_otra_ventana_si_pregunta(self):
        for cache in (False, True):
            with self.subTest(cache_de_retroceso=cache):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                antigua = self.abrir(identificador)
                self.guardar_hacia_el_pdf(identificador, antigua, "Mía")
                self.cliente.post(RUTA, envio(identificador, "De otra ventana"))
                if cache:
                    self.cargar(antigua, ["escribir", "Mía"], ["enviar"], ["volver"], servidor=self.abrir(identificador))
                else:
                    self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
                self.assertTrue(self.otra)
                self.assert_pregunta(self.enviar(identificador, texto="Mía, ampliada"), "De otra ventana", "Mía, ampliada")

    def test_escribir_el_texto_antiguo_mientras_se_consulta_no_pierde_la_edicion(self):
        for servidor in ("responde", "no responde"):
            with self.subTest(servidor=servidor):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha(nota="archivo")
                antigua = self.abrir(identificador)
                self.guardar_hacia_el_pdf(identificador, antigua, "nueva")
                self.cargar(antigua, ["escribir", "archivo"], tipo="back_forward",
                            servidor=self.abrir(identificador) if servidor == "responde" else "nunca")
                self.assertEqual(self.borradores(), ["archivo"])
                self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": "archivo", "recuperado": True, "advierte": True})
                self.assertEqual(self.archivada(identificador), "nueva")

    def test_una_respuesta_tardia_no_toca_el_borrador_que_dejo_otra_pagina_de_la_pestana(self):
        # La hoja pregunta por la nota y, antes de la respuesta, se sale de ella. El navegador la guarda entera, con la
        # consulta en curso; al volver, la respuesta llega a un documento más viejo que el borrador.
        editado = "Edición de la hoja dormida 👩‍🔬 e\u0301\u200b\t \n"

        def escribe(identificador, cuadro):
            return [self.otra_pagina(self.abrir(identificador), ["escribir", "Posterior 🧪 \n"])], "Posterior 🧪 \n"

        def descarta(identificador, cuadro):
            with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
                rechazo = self.cliente.post(RUTA, envio(identificador, crlf(cuadro)))
            return [self.otra_pagina(rechazo, ["descartar"])], None

        def guarda(identificador, cuadro):
            hoja = self.otra_pagina(self.abrir(identificador), ["escribir", "Guardada después"], ["enviar"])
            self.cliente.post(RUTA, envio(identificador, "Guardada después"))
            return [hoja, self.otra_pagina(self.abrir(identificador))], None

        def reescribe_sobre_otra_nota(identificador, cuadro):
            self.cliente.post(RUTA, envio(identificador, "De otra ventana"))
            # Vuelve a la nota guardada y teclea justo lo mismo que la hoja dormida: igual texto, pero otra partida.
            return [self.otra_pagina(self.abrir(identificador), ["escribir", "De otra ventana"], ["escribir", cuadro])], cuadro

        for otra in (escribe, descarta, guarda, reescribe_sobre_otra_nota):
            for cuadro in (editado, "Borrador inicial"):
                for nota in ("Nota corta", "Borrador inicial", editado.strip()):
                    with self.subTest(otra_pagina=otra.__name__, cuadro=cuadro, respuesta=nota):
                        self.pestana = {}
                        almacen().eliminar([f["id"] for f in almacen().listar()])
                        identificador = self.ficha()
                        antigua = self.abrir(identificador)
                        self.cargar(antigua, ["escribir", "Borrador inicial"])
                        self.cliente.post(RUTA, envio(identificador, crlf(nota)))
                        respuesta = self.abrir(identificador)
                        acciones, queda = otra(identificador, cuadro)
                        acciones = [*([["escribir", editado]] if cuadro == editado else []), *acciones, ["volver"]]
                        archivada = self.archivada(identificador)
                        self.cargar(antigua, *acciones, tipo="back_forward", servidor=respuesta)
                        self.assertEqual(self.pestana, self.anterior)
                        self.assertEqual(self.borradores(), [queda] if queda else [])
                        abierta = self.cargar(self.abrir(identificador))
                        self.assertEqual((abierta["valor"], abierta["recuperado"]), (queda, True) if queda else (archivada, False))
                        self.assertEqual(self.archivada(identificador), archivada)

    def test_el_mismo_texto_reescrito_en_otra_pagina_es_otro_borrador(self):
        # La hoja dormida mostraba «Borrador inicial» y se cambió a «Edición». Otra página de la pestaña descarta ese borrador y
        # escribe exactamente lo mismo sobre la misma nota. Otra ventana guarda justo «Borrador inicial» y llega la respuesta: la
        # edición de la hoja dormida partía de ese texto, pero el borrador que hay ahora no lo vio nunca.
        edicion = "Edición 👩‍🔬 e\u0301|\u200b\t \n"
        for cuadro in (edicion, "Borrador inicial"):
            for guardada in ("Borrador inicial", "De otra ventana", edicion.strip()):
                with self.subTest(cuadro=cuadro, guardada=guardada):
                    self.pestana = {}
                    almacen().eliminar([f["id"] for f in almacen().listar()])
                    identificador = self.ficha()
                    antigua = self.abrir(identificador)
                    self.cargar(antigua, ["escribir", "Borrador inicial"])
                    acciones = [["escribir", edicion]] if cuadro == edicion else []
                    acciones.append(self.otra_pagina(antigua, ["escribir", "Nota corta"], ["escribir", cuadro]))
                    self.cliente.post(RUTA, envio(identificador, crlf(guardada)))
                    hoja = self.abrir(identificador)
                    self.cargar(antigua, *acciones, ["volver"], tipo="back_forward", servidor=hoja)
                    self.assertEqual(self.pestana, self.anterior)
                    self.assertEqual(self.borradores(), [cuadro])
                    dormida = self.partida
                    abierta = self.cargar(hoja)
                    if guardada == cuadro.strip():  # ya está en el cuaderno: no queda nada pendiente
                        self.assertEqual((abierta["recuperado"], self.pestana), (False, {}))
                        continue
                    self.assertEqual((abierta["valor"], self.otra), (cuadro, True))
                    for partida in (self.partida, dormida):  # guardar desde la ficha reabierta o desde la hoja dormida
                        pregunta = self.cliente.post(RUTA, envio(identificador, crlf(cuadro), partida=partida))
                        if pregunta.status_code == 200:
                            self.assert_pregunta(pregunta, guardada.strip(), cuadro)
                        self.assertEqual(self.archivada(identificador), guardada.strip())

    def test_mirar_el_borrador_en_otra_pagina_no_lo_cambia_de_dueno(self):
        # Guardar hacia el PDF, volver, seguir escribiendo y abrir la ficha en otra página sin tocar nada: sigue siendo el mismo.
        identificador = self.ficha()
        antigua = self.abrir(identificador)
        self.guardar_hacia_el_pdf(identificador, antigua, "Mía")
        hoja = self.abrir(identificador)
        self.cargar(antigua, ["escribir", "Mía, ampliada"], self.otra_pagina(hoja), ["volver"], tipo="back_forward", servidor=hoja)
        self.assertEqual((self.borradores(), self.otra), (["Mía, ampliada"], False))
        self.assertTrue(self.cargar(hoja)["recuperado"])
        self.assertEqual((self.otra, self.enviar(identificador, texto="Mía, ampliada").status_code), (False, 302))

    def test_un_sello_ausente_ajeno_o_de_otra_version_conserva_el_texto_y_pregunta(self):
        clave = "pygebra-borrador-{}".format
        texto, edicion = "Mío | 👩‍🔬", "11111111-1111-4111-8111-111111111111"
        casos = {  # lo que hay en «-partida» junto a ese borrador
            "sin sello, como en F3": lambda partida: None,
            "solo la huella, como en R1 y R2": lambda partida: partida,
            "de otro texto": lambda partida: f"{partida}|{edicion}|Mío",
            "de otro texto con el mismo final": lambda partida: f"{partida}|{edicion}|Otro, {texto}",
            "sin edición": lambda partida: f"{partida}||{texto}",
            "edición cortada": lambda partida: f"{partida}|{edicion[:-1]}|{texto}",
            "edición que no es un UUID": lambda partida: f"{partida}|1|{texto}",
            "huella cortada": lambda partida: f"{partida[:-1]}|{edicion}|{texto}",
            "huella que no lo es": lambda partida: f"ninguna|{edicion}|{texto}",
            "sin edición ni texto": lambda partida: f"{partida}|",
            "vacío": lambda partida: "",
        }
        for nombre, poner in casos.items():
            with self.subTest(sello=nombre):
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                hoja = self.abrir(identificador)
                marca, partida = (leer(hoja)[c] for c in ("marca", "partida"))
                sello = poner(partida)
                dejado = {clave(marca): texto} | ({} if sello is None else {clave(marca) + "-partida": sello})
                # Volver y recibir la respuesta no lo adopta, tampoco si la nota guardada es ese mismo texto.
                self.cliente.post(RUTA, envio(identificador, texto))
                self.pestana = dict(dejado)
                self.cargar(hoja, tipo="back_forward", servidor=self.abrir(identificador))
                self.assertEqual(self.pestana, dejado)
                self.cliente.post(RUTA, envio(identificador, "De otra ventana"))
                self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": texto, "recuperado": True, "advierte": True})
                self.assertEqual((self.pestana, self.partida, self.otra), (dejado, "", True))
                self.assert_pregunta(self.enviar(identificador, texto=texto), "De otra ventana", texto)
                # Seguir escribiendo le pone sello, pero sigue sin saberse de qué nota parte.
                self.cargar(self.abrir(identificador), ["escribir", texto + "."])
                self.cargar(self.abrir(identificador))
                self.assertEqual((self.borradores(), self.partida, self.otra), ([texto + "."], "", True))

    def test_un_sello_entero_conserva_su_partida_con_barras_en_el_texto(self):
        for texto in ("a|b||c|", "|", "||" + "0" * 64 + "|"):
            with self.subTest(texto=texto):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                self.cargar(self.abrir(identificador), ["escribir", texto])
                self.assert_recuperado(identificador, texto)
                self.assertEqual((self.partida, self.otra), (leer(self.abrir(identificador))["partida"], False))

    def test_sin_uuid_el_borrador_se_guarda_y_la_partida_no_se_da_por_conocida(self):
        identificador = self.ficha()
        hoja = self.abrir(identificador)
        self.cargar(hoja, ["escribir", "Mi borrador"], sin_uuid=True)
        self.assertEqual((list(self.pestana.values()), self.borradores()), (["Mi borrador"], ["Mi borrador"]))
        self.cliente.post(RUTA, envio(identificador, "Mi borrador"))
        self.cargar(hoja, ["escribir", "Ampliado"], tipo="back_forward", servidor=self.abrir(identificador), sin_uuid=True)
        self.assertEqual((self.borradores(), self.otra), (["Ampliado"], True))
        self.assertTrue(self.cargar(self.abrir(identificador))["recuperado"])
        self.assertEqual((self.partida, self.otra), ("", True))

    def test_sin_sitio_en_la_pestana_no_se_mezclan_dos_borradores(self):
        for falla, queda, conocida in (("-partida", "Segundo", False), ("", "Primero", True)):
            with self.subTest(no_cabe=falla or "nada"):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                hoja = self.abrir(identificador)
                self.cargar(hoja, ["escribir", "Primero"], tipo="navigate")
                # La hoja vuelve con «Primero», cambia a «Segundo» sin sitio para todo y otra ventana guarda «Primero».
                self.cliente.post(RUTA, envio(identificador, "Primero"))
                self.cargar(hoja, ["sin_sitio", falla], ["escribir", "Segundo"], tipo="back_forward", servidor=self.abrir(identificador))
                self.assertEqual((self.borradores(), self.pestana, self.otra), ([queda], self.anterior, True))
                self.cliente.post(RUTA, envio(identificador, "Tercera"))
                self.assertTrue(self.cargar(self.abrir(identificador))["recuperado"])
                self.assertEqual((bool(self.partida), self.otra), (conocida, True))
                self.assert_pregunta(self.enviar(identificador, texto=queda), "Tercera", queda)

    # ---- Volver a una hoja que se cargó antes: lo que muestra no acredita qué hay en el cuaderno ----

    def historica(self, texto):
        """Una hoja con la nota A queda en el historial, se guarda B y ``texto`` es el borrador escrito sobre B, sin guardar."""
        self.pestana = {}
        almacen().eliminar([f["id"] for f in almacen().listar()])
        identificador = self.ficha(nota="A")
        antigua = self.abrir(identificador)
        self.cliente.post(RUTA, envio(identificador, "B"))
        actual = self.abrir(identificador)
        self.cargar(actual, ["escribir", texto])
        self.assertEqual((self.borradores(), self.partida), ([texto], leer(actual)["partida"]))
        return identificador, antigua, actual

    def test_volver_a_una_hoja_con_el_mismo_texto_no_borra_el_borrador_escrito_sobre_otra_nota(self):
        for texto in ("A", "A \n", "C"):  # C es el control: distinto de lo que muestra la hoja antigua
            for respuesta in ("nota vigente", "error", "sin red", "no llega", "otra ficha"):
                with self.subTest(borrador=texto, respuesta=respuesta):
                    identificador, antigua, actual = self.historica(texto)
                    dejado = dict(self.pestana)
                    servidor = {"nota vigente": actual, "sin red": None, "no llega": "nunca"}.get(respuesta)
                    if respuesta == "error":
                        servidor = self.abrir(identificador)
                        servidor.status_code = 500
                    elif respuesta == "otra ficha":
                        almacen().eliminar([identificador])
                        self.assertEqual(self.ficha(nota="A"), identificador)
                        servidor = self.abrir(identificador)
                    salida = self.cargar(antigua, tipo="back_forward", servidor=servidor)
                    self.assertEqual((self.anterior, self.pestana), (dejado, dejado))  # antes y después de la respuesta
                    self.assertEqual((salida["valor"], salida["recuperado"], self.partida), (texto, True, leer(actual)["partida"]))
                    self.assertFalse(self.otra)  # la guardada no cambió desde entonces, o no se sabe
                    if respuesta == "otra ficha":
                        self.assertFalse(self.cargar(servidor)["recuperado"])
                        continue
                    self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": texto, "recuperado": True, "advierte": True})
                    self.assertEqual((self.archivada(identificador), self.otra), ("B", False))
                    # Conserva su partida: si llega una tercera nota, pregunta; si no, se guarda.
                    self.cliente.post(RUTA, envio(identificador, "Tercera"))
                    self.assert_pregunta(self.enviar(identificador, texto=texto), "Tercera", texto)
                    self.cliente.post(RUTA, envio(identificador, "B"))
                    self.assertEqual(self.enviar(identificador, texto=texto).status_code, 302)

    def test_el_borrador_igual_a_la_hoja_antigua_solo_se_retira_cuando_el_cuaderno_lo_confirma(self):
        identificador, antigua, _ = self.historica("A")
        self.cliente.post(RUTA, envio(identificador, "A"))
        salida = self.cargar(antigua, tipo="back_forward", servidor=self.abrir(identificador))
        self.assertIn("A", self.anterior.values())
        self.assertEqual(salida, {"valor": "A", "recuperado": False, "advierte": False})
        self.assertEqual((self.pestana, self.partida), ({}, leer(self.abrir(identificador))["partida"]))
        for tipo in ("navigate", "reload"):  # una hoja recién pedida sí trae la nota de ahora
            with self.subTest(tipo=tipo):
                identificador, _, _ = self.historica("A")
                self.cliente.post(RUTA, envio(identificador, "A"))
                self.assertFalse(self.cargar(self.abrir(identificador), tipo=tipo)["recuperado"])
                self.assertEqual(self.pestana, {})

    def test_teclear_y_deshacer_en_una_hoja_antigua_no_borra_el_borrador(self):
        # También restaurada de la caché de retroceso, con o sin una consulta de antes todavía en el aire.
        for como in ("cargada otra vez", "restaurada", "restaurada con una respuesta antigua"):
            with self.subTest(hoja=como):
                identificador, antigua, actual = self.historica("A")
                tipo, deshacer = "back_forward", [["escribir", "A!"], ["escribir", "A"]]
                if como == "restaurada":
                    self.pestana, tipo, deshacer = {}, "navigate", [self.otra_pagina(actual, ["escribir", "A"]), ["volver"], *deshacer]
                elif como != "cargada otra vez":
                    # Preguntó cuando la nota aún era A; otra página de la pestaña escribe A sobre B y se vuelve.
                    deshacer = [self.otra_pagina(actual, ["escribir", "C"], ["escribir", "A"]), ["volver"], self.contestar(0, antigua), *deshacer]
                self.cargar(antigua, *deshacer, tipo=tipo, servidor="nunca")
                self.assertEqual(self.borradores(), ["A"])
                self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": "A", "recuperado": True, "advierte": True})
                self.assertEqual(self.archivada(identificador), "B")

    def respuesta_atrasada(self, texto):
        """Otra ventana guarda justo ese borrador, el servidor lo lee para la hoja antigua y, antes de que llegue, guardan «Posterior»."""
        identificador, antigua, actual = self.historica(texto)
        self.cliente.post(RUTA, envio(identificador, texto))
        respuesta = self.contestar(0, self.abrir(identificador))
        self.cliente.post(RUTA, envio(identificador, "Posterior"))
        return identificador, antigua, leer(actual)["partida"], respuesta

    def assert_sigue_pendiente(self, salida, texto, partida, otra):
        """En la propia hoja, antes de reabrir: ni el borrador, ni su sello, ni su partida, ni su aviso cambiaron."""
        self.assertEqual((self.pestana, self.borradores()), (self.anterior, [texto]))
        self.assertEqual((salida["valor"], salida["recuperado"], self.partida, self.otra), (texto, True, partida, otra))
        sellos = [valor for nombre, valor in self.pestana.items() if nombre.endswith("-partida")]
        self.assertEqual([(s.split("|")[0], s.split("|")[2]) for s in sellos], [(partida, texto)])

    def test_una_respuesta_antigua_no_toca_lo_reescrito_despues_en_la_misma_hoja(self):
        # A es lo que ya mostraba la hoja antigua; Q, no. Se reescribe igual: mismo texto, otra edición.
        for texto in ("A", "Q"):
            for ediciones in ((texto,), ("X", texto)):
                for segunda in ("no llega", "sin red", "nota vigente"):
                    with self.subTest(borrador=texto, ediciones=ediciones, segunda_respuesta=segunda):
                        identificador, antigua, partida, atrasada = self.respuesta_atrasada(texto)
                        original = dict(self.pestana)
                        servidor = {"no llega": "nunca", "sin red": None}.get(segunda, self.abrir(identificador))
                        salida = self.cargar(antigua, *(["escribir", e] for e in ediciones), atrasada, tipo="back_forward", servidor=servidor)
                        self.assert_sigue_pendiente(salida, texto, partida, otra=segunda == "nota vigente")
                        self.assertNotEqual(self.pestana, original)
                        self.assertEqual(len(self.peticiones), 2)  # pregunta otra vez, por la edición de ahora
                        self.assertEqual(self.cargar(self.abrir(identificador)), {"valor": texto, "recuperado": True, "advierte": True})
                        self.assertEqual((self.archivada(identificador), self.partida, self.otra), ("Posterior", partida, True))
                        self.assert_pregunta(self.enviar(identificador, texto=texto), "Posterior", texto)

    def test_la_edicion_posterior_se_retira_si_la_segunda_respuesta_la_confirma(self):
        for texto in ("A", "Q"):
            with self.subTest(borrador=texto):
                identificador, antigua, _, atrasada = self.respuesta_atrasada(texto)
                self.cliente.post(RUTA, envio(identificador, texto))  # quien guardó «Posterior» repone la otra
                hoja = self.abrir(identificador)
                salida = self.cargar(antigua, ["escribir", "X"], ["escribir", texto], atrasada, tipo="back_forward", servidor=hoja)
                self.assertEqual(self.borradores(), [])
                self.assertEqual(salida, {"valor": texto, "recuperado": False, "advierte": False})
                self.assertEqual((self.pestana, self.partida, self.otra), ({}, leer(hoja)["partida"], False))
                self.assertEqual(len(self.peticiones), 2)
            with self.subTest(borrador=texto, control="sin editar"):  # la primera respuesta sí es de esta edición
                identificador, antigua, _, respuesta = self.respuesta_atrasada(texto)
                salida = self.cargar(antigua, respuesta, tipo="back_forward", servidor="nunca")
                self.assertEqual((salida["valor"], salida["recuperado"], self.pestana), (texto, False, {}))
                self.assertEqual(len(self.peticiones), 1)

    def test_lo_que_se_pregunto_antes_de_dormir_la_hoja_no_cambia_nada_en_ella(self):
        for texto in ("A", "Q"):
            for segunda in ("no llega", "sin red", "nota vigente"):
                with self.subTest(borrador=texto, segunda_respuesta=segunda):
                    identificador, antigua, partida, atrasada = self.respuesta_atrasada(texto)
                    hoja = self.abrir(identificador)
                    servidor = {"no llega": "nunca", "sin red": None}.get(segunda, hoja)
                    salida = self.cargar(antigua, self.otra_pagina(hoja), ["volver"], atrasada, tipo="back_forward", servidor=servidor)
                    self.assert_sigue_pendiente(salida, texto, partida, otra=segunda == "nota vigente")
                    self.assert_pregunta(self.enviar(identificador, texto=texto), "Posterior", texto)  # también desde esta hoja
                    self.assertEqual(self.cargar(hoja), {"valor": texto, "recuperado": True, "advierte": True})
                    self.assert_pregunta(self.enviar(identificador, texto=texto), "Posterior", texto)

    def test_editar_igual_mientras_responde_conserva_la_partida_del_borrador(self):
        identificador, antigua, actual = self.historica("A")
        self.cargar(antigua, ["escribir", "X"], ["escribir", "A"], tipo="back_forward", servidor=actual)
        self.assertEqual((self.pestana, self.borradores()), (self.anterior, ["A"]))
        self.cargar(self.abrir(identificador))
        self.assertEqual((self.partida, self.otra), (leer(actual)["partida"], False))

    def test_la_respuesta_a_una_consulta_anterior_no_deshace_la_siguiente(self):
        # Guardar desde la hoja mientras espera y volver a ella pregunta otra vez; la primera respuesta puede llegar la última.
        for caso in ("llega la última", "llega al enviar", "llega al enviar y se vuelve del PDF"):
            with self.subTest(primera_respuesta=caso):
                self.pestana = {}
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha()
                antigua = self.abrir(identificador)
                self.guardar_hacia_el_pdf(identificador, antigua, "Primera")
                primera = self.contestar(0, self.abrir(identificador))
                self.cliente.post(RUTA, envio(identificador, "Segunda"))
                hoja = self.abrir(identificador)
                segunda = self.contestar(1, hoja)
                guardada = [] if caso.endswith("PDF") else [self.otra_pagina(hoja)]  # la de exportar no toca el borrador
                orden = [*guardada, ["volver"], segunda, primera] if caso == "llega la última" else [primera, *guardada, ["volver"], segunda]
                salida = self.cargar(antigua, ["escribir", "Segunda \n"], ["enviar"], *orden, tipo="back_forward", servidor="nunca")
                self.assertEqual(len(self.peticiones), 2)
                self.assertEqual(salida, {"valor": "Segunda", "recuperado": False, "advierte": False})
                self.assertEqual((self.pestana, self.partida, self.otra), ({}, leer(hoja)["partida"], False))

    def test_reenviar_un_rechazo_ya_resuelto_no_devuelve_su_borrador(self):
        identificador = self.ficha()
        largo = "m" * 4001
        for resolver in ("descartar", "guardar"):
            with self.subTest(resuelto=resolver):
                self.pestana = {}
                rechazo = self.cliente.post(RUTA, envio(identificador, largo))
                if resolver == "descartar":
                    self.cargar(rechazo, ["descartar"])
                else:
                    self.cargar(rechazo, ["escribir", "Corregida"], ["enviar"])
                    self.cliente.post(RUTA, envio(identificador, "Corregida"))
                self.cargar(self.abrir(identificador))
                self.assertEqual(self.pestana, {})
                # Recargar la página del rechazo confirmando el reenvío: el texto sigue en ella y avisa, pero no vuelve a la ficha.
                repetido = self.cargar(rechazo, tipo="reload")
                self.assertEqual((repetido["valor"], repetido["advierte"], self.pestana), (largo, True, {}))
                self.assertFalse(self.cargar(self.abrir(identificador))["recuperado"])
                self.cargar(rechazo, ["escribir", largo + "."], tipo="reload")  # seguir escribiendo ahí sí es un borrador
                self.assertEqual(self.borradores(), [largo + "."])

    def test_control_lo_escrito_sin_enviar_avisa_vuelve_y_exportar_no_avisa(self):
        identificador = self.ficha()
        self.assertTrue(self.cargar(self.abrir(identificador), ["escribir", "Sin enviar"])["advierte"])
        self.assert_recuperado(identificador, "Sin enviar")
        self.assertFalse(self.cargar(self.abrir(identificador), ["exportar"])["advierte"])
        self.assertFalse(self.cargar(self.abrir(identificador), ["escribir", "Nota corta"])["advierte"])
        self.assertEqual(self.pestana, {})


if __name__ == "__main__":
    unittest.main()

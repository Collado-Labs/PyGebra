"""Dos ventanas sobre la misma tabla: una interpretación antigua no sustituye en silencio a otra posterior.

Cada ventana lee la página real y envía lo que enviaría el navegador (todos los campos del formulario y el botón
pulsado), sin JavaScript. Datos inventados.
"""

import json
import re
import sqlite3
import threading
import unittest
from contextlib import closing
from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import Client

from frontend.web.calculadora.resoluciones import contrato
from frontend.web.calculadora.resoluciones.almacen import Almacen, AlmacenNoDisponible, almacen
from tests.test_estadistica_web import RUTA, HojaTests, setUpModule, tearDownModule  # noqa: F401

ALMACEN_DE_LA_HOJA = "frontend.web.calculadora.views_estadistica.almacen"
VUELTAS = 40


class Pagina(HTMLParser):
    """El formulario de la interpretación tal como lo tendría el navegador, y lo que la página dice alrededor."""

    def __init__(self, respuesta):
        super().__init__()
        self.estado, self.destino = respuesta.status_code, respuesta.get("Location")
        self.campos, self.botones, self.cuadros, self.alerta, self.descartar = {}, [], {}, "", None
        self._formulario, self._cuadro, self._boton, self._alerta = False, None, None, False
        self.feed(respuesta.content.decode())

    def handle_starttag(self, etiqueta, atributos):
        atributos = dict(atributos)
        suyo = self._formulario or atributos.get("form") == "form-interpretacion"
        if etiqueta == "form":
            self._formulario = atributos.get("id") == "form-interpretacion"
        elif etiqueta == "input" and suyo and atributos.get("name"):
            if atributos.get("type") != "radio" or "checked" in atributos:
                self.campos[atributos["name"]] = atributos.get("value", "")
        elif etiqueta == "button" and suyo:
            self._boton = [atributos.get("name"), atributos.get("value", ""), ""]
        elif etiqueta == "textarea":
            self._cuadro = atributos.get("id")
            self.cuadros[self._cuadro] = {"texto": "", "envia": atributos.get("name") if suyo else None, "lectura": "readonly" in atributos}
        elif etiqueta == "a" and "data-descartar" in atributos:
            self.descartar = atributos["href"]
        elif atributos.get("role") == "alert":
            self._alerta = True

    def handle_endtag(self, etiqueta):
        if etiqueta == "form":
            self._formulario = False
        elif etiqueta == "textarea" and self._cuadro:
            cuadro = self.cuadros[self._cuadro]
            cuadro["texto"] = cuadro["texto"].removeprefix("\n")  # el navegador descarta ese salto
            self._cuadro = None
        elif etiqueta == "button" and self._boton:
            self.botones.append((*self._boton[:2], " ".join(self._boton[2].split())))
            self._boton = None
        elif etiqueta in ("div", "p"):
            self._alerta = False

    def handle_data(self, datos):
        if self._cuadro:
            self.cuadros[self._cuadro]["texto"] += datos
        elif self._boton:
            self._boton[2] += datos
        elif self._alerta:
            self.alerta += datos

    @property
    def texto(self):
        return self.cuadros["id_interpretacion"]["texto"]

    @property
    def guardada(self):
        """La nota del cuaderno que la página muestra junto a la escrita; None si no hay conflicto."""
        cuadro = self.cuadros.get("id_guardada")
        return cuadro and cuadro["texto"]


class Ventana:
    """Una ventana del programa: su sesión, la página que muestra y lo que hay escrito en el cuadro."""

    def __init__(self, identificador):
        self.cliente = Client()
        self.ir(f"{RUTA}?resolucion={identificador}")

    def ir(self, direccion):
        return self.ver(self.cliente.get(direccion.split("#")[0]))

    def ver(self, respuesta):
        self.pagina = Pagina(respuesta)
        return self.pagina

    def escribir(self, texto):
        self.pagina.cuadros["id_interpretacion"]["texto"] = texto
        return self

    def envio(self, rotulo):
        nombre, valor = next((n, v) for n, v, texto in self.pagina.botones if texto.startswith(rotulo))
        campos = self.pagina.campos | {"interpretacion": self.pagina.texto.replace("\n", "\r\n")}
        return campos | ({nombre: valor} if nombre else {})

    def pulsar(self, rotulo="Guardar interpretación"):
        """Pulsa el botón y muestra la respuesta. Una redirección a la hoja se sigue; la de exportar, no."""
        pagina = self.ver(self.cliente.post(RUTA, self.envio(rotulo)))
        if pagina.estado == 302 and pagina.destino.startswith(RUTA):
            self.ir(pagina.destino)
        return pagina


class ConcurrenciaTests(HojaTests):
    def ficha(self, nota=""):
        identificador = self.calcular().context["resolucion_cuaderno"]["id"]
        if nota:
            self.assertEqual(Ventana(identificador).escribir(nota).pulsar().estado, 302)
        return identificador

    def documento(self, identificador):
        return json.loads(almacen().obtener(identificador)[1])

    def nota(self, identificador):
        return self.documento(identificador)["resultado"]["interpretacion"]

    def assert_conflicto(self, pagina, guardada, mia):
        """No se guardó, lo dice y enseña enteros los dos textos: el del cuaderno, de solo lectura."""
        self.assertEqual(pagina.estado, 200)
        self.assertIn("No se guardó nada", " ".join(pagina.alerta.split()))
        self.assertEqual((pagina.guardada, pagina.texto), (guardada, mia))
        self.assertTrue(pagina.cuadros["id_guardada"]["lectura"])
        self.assertIsNone(pagina.cuadros["id_guardada"]["envia"])

    # ---- El defecto ----

    def test_la_segunda_ventana_no_sustituye_a_la_primera_sin_decirlo(self):
        largo = "Línea con «comillas», <b>marcas</b> y & signos.\n\n\tSegunda.  " + "m" * 3900
        for inicial, primera, segunda in (("Nota inicial", "Texto de la ventana A", "Texto de la ventana B"),
                                          ("", "Primera nota de A", "Primera nota de B"), ("Nota inicial", largo, "  " + largo[::-1] + "\n")):
            with self.subTest(inicial=inicial, primera=primera[:20]):
                almacen().eliminar([f["id"] for f in almacen().listar()])
                identificador = self.ficha(inicial)
                a, b = Ventana(identificador), Ventana(identificador)
                self.assertEqual((a.pagina.texto, b.pagina.texto), (inicial, inicial))
                self.assertEqual(a.escribir(primera).pulsar().estado, 302)
                antes = self.documento(identificador)
                conflicto = b.escribir(segunda).pulsar()
                self.assertEqual(self.documento(identificador), antes)
                self.assert_conflicto(conflicto, primera.strip(), segunda)

    def test_una_nota_que_otra_ventana_borro_tampoco_vuelve_sola(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        a.escribir("").pulsar()
        self.assert_conflicto(b.escribir("Nota inicial, ampliada").pulsar(), "", "Nota inicial, ampliada")
        self.assertEqual(self.nota(identificador), "")

    # ---- Decidir ----

    def test_reemplazar_es_una_decision_y_vale_para_el_texto_que_se_mostro(self):
        identificador = self.ficha("Nota inicial")
        a, b, c = (Ventana(identificador) for _ in range(3))
        a.escribir("De A").pulsar()
        b.escribir("De B").pulsar()
        # Mientras B decide, llega una tercera edición: su decisión era sobre «De A».
        self.assertEqual(c.escribir("De C").pulsar().guardada, "De A")
        self.assertEqual(c.pulsar("Reemplazar").estado, 302)
        self.assertEqual(self.nota(identificador), "De C")
        self.assert_conflicto(b.pulsar("Reemplazar"), "De C", "De B")
        self.assertEqual(self.nota(identificador), "De C")
        self.assertEqual(b.escribir("De B y de C").pulsar("Reemplazar").estado, 302)
        self.assertEqual(self.nota(identificador), "De B y de C")
        self.assertIsNone(b.pagina.guardada)

    def test_conservar_la_guardada_no_escribe(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        a.escribir("De A").pulsar()
        b.escribir("De B").pulsar()
        antes = self.documento(identificador)
        b.ir(b.pagina.descartar)
        self.assertEqual((b.pagina.texto, b.pagina.guardada), ("De A", None))
        self.assertEqual(self.documento(identificador), antes)
        self.assertEqual(b.escribir("De A, revisada por B").pulsar().estado, 302)  # desde ahí ya parte de la vigente

    def test_el_camino_al_pdf_se_retoma_al_decidir(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        a.escribir("De A").pulsar()
        self.assert_conflicto(b.escribir("De B").pulsar("Guardar y preparar PDF"), "De A", "De B")
        listo = b.pulsar("Reemplazar")
        self.assertEqual(listo.estado, 302)
        self.assertTrue(listo.destino.startswith("/resoluciones/exportar/"), listo.destino)
        self.assertEqual(parse_qs(urlsplit(listo.destino).query)["resolucion"], [str(identificador)])
        self.assertEqual(self.nota(identificador), "De B")

    def test_los_controles_de_decidir_solo_aparecen_en_el_conflicto(self):
        identificador = self.ficha("Nota inicial")
        self.assertNotIn("Reemplazar", " ".join(t for *_, t in Ventana(identificador).pagina.botones))
        a, b = Ventana(identificador), Ventana(identificador)
        a.escribir("De A").pulsar()
        rotulos = [texto for *_, texto in b.escribir("De B").pulsar().botones]
        self.assertEqual(len(rotulos), 1)  # nada guarda aquí sin decir que reemplaza
        self.assertTrue(rotulos[0].startswith("Reemplazar"))

    # ---- Lo que no es un conflicto ----

    def test_reenviar_lo_mismo_no_es_un_conflicto(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        doble = a.escribir("La misma").envio("Guardar interpretación")
        for _ in range(3):
            self.assertEqual(a.cliente.post(RUTA, doble).status_code, 302)
        self.assertEqual(b.escribir("  La misma \n").pulsar().estado, 302)
        self.assertEqual(self.nota(identificador), "La misma")

    def test_la_misma_ventana_guarda_varias_veces_seguidas(self):
        identificador = self.ficha()
        ventana = Ventana(identificador)
        for texto in ("Una", "Dos", "", "Tres"):
            self.assertEqual(ventana.escribir(texto).pulsar().estado, 302)
            self.assertEqual(self.nota(identificador), texto)

    def test_ida_y_vuelta_al_mismo_texto_no_es_un_conflicto(self):
        # A → B → A: lo que hay al escribir es exactamente lo que esta ventana leyó. «B» ya lo quitó quien volvió a «A».
        identificador = self.ficha("A")
        vieja, otra = Ventana(identificador), Ventana(identificador)
        otra.escribir("B").pulsar()
        otra.escribir("A").pulsar()
        self.assertEqual(vieja.escribir("C").pulsar().estado, 302)
        self.assertEqual(self.nota(identificador), "C")

    def test_los_colores_no_cuentan_como_otra_nota_ni_la_nota_como_otros_colores(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        pintar = b.envio("Restaurar") | {"paleta": "informe"}
        pintar.pop("restaurar")
        self.assertEqual(b.cliente.post(RUTA, pintar | {"aplicar": "1"}, headers={"x-requested-with": "fetch"}).status_code, 204)
        self.assertEqual(a.escribir("De A").pulsar().estado, 302)
        self.assertEqual(b.cliente.post(RUTA, pintar | {"aplicar": "1", "paleta": "impresion"},
                                        headers={"x-requested-with": "fetch"}).status_code, 204)
        resultado = self.documento(identificador)["resultado"]
        self.assertEqual((resultado["interpretacion"], resultado["apariencia"]["paleta"]), ("De A", "impresion"))

    # ---- El texto rescatado de un rechazo sigue siendo antiguo ----

    def test_lo_devuelto_por_un_rechazo_no_se_da_por_reciente(self):
        def ocupado(ventana):
            with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
                return ventana.escribir("De B").pulsar()

        def largo(ventana):
            return ventana.escribir("m" * 4001).pulsar()

        def colores(ventana):
            return ventana.escribir("De B").pulsar("Aplicar colores")

        for nombre, rechazar in (("cuaderno ocupado", ocupado), ("demasiado largo", largo), ("colores sin JavaScript", colores)):
            for cuando in ("antes", "después"):
                with self.subTest(rechazo=nombre, la_otra_guarda=cuando):
                    almacen().eliminar([f["id"] for f in almacen().listar()])
                    identificador = self.ficha("Nota inicial")
                    a, b = Ventana(identificador), Ventana(identificador)
                    a.escribir("De A")
                    if cuando == "antes":
                        a.pulsar()
                    self.assertEqual(rechazar(b).estado, 200)
                    if cuando == "después":
                        a.pulsar()
                    self.assert_conflicto(b.escribir("De B").pulsar(), "De A", "De B")
                    self.assertEqual(self.nota(identificador), "De A")

    def test_reintentar_tras_el_cuaderno_ocupado_guarda_si_nadie_mas_escribio(self):
        identificador = self.ficha("Nota inicial")
        b = Ventana(identificador)
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            b.escribir("De B").pulsar()
        self.assertEqual(self.nota(identificador), "Nota inicial")
        self.assertEqual(b.pulsar().estado, 302)
        self.assertEqual(self.nota(identificador), "De B")

    def test_el_cuaderno_ocupado_al_reemplazar_no_pierde_la_decision_ni_el_texto(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        a.escribir("De A").pulsar()
        b.escribir("De B").pulsar()
        with patch(ALMACEN_DE_LA_HOJA, side_effect=AlmacenNoDisponible("ocupado")):
            rechazo = b.pulsar("Reemplazar")
        self.assertEqual((rechazo.estado, rechazo.texto, self.nota(identificador)), (200, "De B", "De A"))
        # La página de «ocupado» ya no enseña la otra nota: volver a guardar pregunta de nuevo en vez de reemplazarla.
        self.assert_conflicto(b.pulsar(), "De A", "De B")

    # ---- Identidad, fichas anteriores y envíos sin referencia ----

    def test_una_ficha_que_heredo_el_numero_se_rechaza_por_identidad_no_por_la_nota(self):
        vieja = self.ficha("Nota inicial")
        a, b = Ventana(vieja), Ventana(vieja)
        a.escribir("De A").pulsar()
        b.escribir("De B").pulsar()
        almacen().eliminar([vieja])
        self.assertEqual(self.ficha("De A"), vieja)  # el mismo número y hasta la misma nota
        for ventana, boton in ((a, "Guardar interpretación"), (b, "Reemplazar")):
            rechazo = ventana.escribir("Atrasada").pulsar(boton)
            self.assertIn("ya no está en el cuaderno", rechazo.alerta)
            self.assertEqual((rechazo.guardada, rechazo.texto, rechazo.campos["marca"]), (None, "Atrasada", ""))
        self.assertEqual(self.nota(vieja), "De A")

    def test_una_ficha_historica_se_protege_sin_reescribirla(self):
        identificador = self.ficha("Nota histórica")
        with almacen().conexion() as db:
            doc = self.documento(identificador)
            del doc["instancia"], doc["resultado"]["apariencia"]
            doc["app"] = "0.22.0"
            db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (contrato.serializar(doc), identificador))
        a, b = Ventana(identificador), Ventana(identificador)
        self.assertEqual(self.documento(identificador), doc)  # abrirla no la migra
        self.assertEqual(a.escribir("De A").pulsar().estado, 302)
        doc["resultado"]["interpretacion"] = "De A"
        self.assertEqual(self.documento(identificador), doc)  # solo cambia el texto: sin claves nuevas
        self.assert_conflicto(b.escribir("De B").pulsar(), "De A", "De B")

    def test_se_nota_la_edicion_de_una_version_anterior_que_no_lleva_cuenta_de_nada(self):
        identificador = self.ficha("Nota inicial")
        b = Ventana(identificador)
        with closing(sqlite3.connect(self.archivo)) as db, db:  # solo cambia el texto, sin ninguna señal más
            doc = self.documento(identificador)
            doc["resultado"]["interpretacion"] = "Escrita con la versión anterior"
            db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (contrato.serializar(doc), identificador))
        self.assert_conflicto(b.escribir("De B").pulsar(), "Escrita con la versión anterior", "De B")

    def test_un_envio_que_no_dice_de_que_nota_partio_no_sustituye_nada(self):
        identificador = self.ficha("Nota inicial")
        propios = {"accion", "resolucion", "marca", "apertura", "interpretacion"}
        for extra in ({}, {"partida": ""}, {"partida": "inventada"}, {"partida": "Nota inicial"}, {"reemplaza": ""}):
            with self.subTest(**extra):
                b = Ventana(identificador)
                campos = {c: v for c, v in b.escribir("Sin referencia").envio("Guardar interpretación").items() if c in propios}
                self.assert_conflicto(b.ver(b.cliente.post(RUTA, campos | extra)), "Nota inicial", "Sin referencia")
                self.assertEqual(self.nota(identificador), "Nota inicial")

    # ---- A la vez: cada petición abre su propia conexión de SQLite ----

    def a_la_vez(self, *acciones):
        barrera, salidas = threading.Barrier(len(acciones)), [None] * len(acciones)

        def hilo(i, accion):
            barrera.wait()
            salidas[i] = accion()

        hilos = [threading.Thread(target=hilo, args=par) for par in enumerate(acciones)]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        return salidas

    def test_dos_notas_a_la_vez_gana_una_y_la_otra_se_entera(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        for vuelta in range(VUELTAS):
            textos = [f"A{vuelta}", f"B{vuelta}"]
            for ventana, texto in zip((a, b), textos):
                ventana.ir(f"{RUTA}?resolucion={identificador}")
                ventana.escribir(texto)
            paginas = self.a_la_vez(a.pulsar, b.pulsar)
            self.assertEqual(sorted(p.estado for p in paginas), [200, 302], vuelta)
            perdedora = paginas.index(next(p for p in paginas if p.estado == 200))
            self.assertEqual(self.nota(identificador), textos[1 - perdedora])
            self.assert_conflicto(paginas[perdedora], textos[1 - perdedora], textos[perdedora])

    def test_nota_y_color_a_la_vez_no_se_pisan_ni_chocan(self):
        identificador = self.ficha("Nota inicial")
        a, b = Ventana(identificador), Ventana(identificador)
        for vuelta in range(VUELTAS):
            color = f"#0000{vuelta:02x}"
            pintar = b.envio("Restaurar") | {"aplicar": "1", "modo": "unico", "color_unico": color, "antes_unico": "#ffffff"}
            pintar.pop("restaurar")
            pagina, colores = self.a_la_vez(a.escribir(f"N{vuelta}").pulsar, lambda campos=pintar: b.cliente.post(
                RUTA, campos, headers={"x-requested-with": "fetch"}).status_code)
            resultado = self.documento(identificador)["resultado"]
            self.assertEqual((pagina.estado, colores, resultado["interpretacion"], resultado["apariencia"]["color"]),
                             (302, 204, f"N{vuelta}", color))

    def test_la_comparacion_y_la_escritura_son_una_sola_operacion(self):
        # Otra conexión intenta escribir justo entre la lectura de la nota y su cambio: SQLite no la deja pasar.
        identificador = self.ficha("Nota inicial")
        b, intentos, real = Ventana(identificador), [], contrato.serializar

        def entremedias(doc):
            with closing(sqlite3.connect(self.archivo, timeout=0)) as intrusa:
                try:
                    with intrusa:
                        intrusa.execute("UPDATE resoluciones SET usado = usado")
                    intentos.append("pasó")
                except sqlite3.OperationalError as error:
                    intentos.append(str(error))
            return real(doc)

        with patch.object(contrato, "serializar", entremedias):
            self.assertEqual(b.escribir("De B").pulsar().estado, 302)
        self.assertEqual(intentos, ["database is locked"])
        self.assertEqual(self.nota(identificador), "De B")

    def test_un_fallo_al_escribir_no_deja_nada_a_medias(self):
        identificador = self.ficha("Nota inicial")
        antes, b = self.documento(identificador), Ventana(identificador)
        with closing(sqlite3.connect(self.archivo)) as retiene, patch.object(almacen(), "espera", 0.1):
            retiene.execute("BEGIN IMMEDIATE")
            ocupado = b.escribir("De B").pulsar()
            self.assertIn("no está disponible", ocupado.alerta)
            retiene.rollback()
        self.assertEqual((ocupado.texto, self.documento(identificador)), ("De B", antes))
        with patch.object(Almacen, "editar_resultado", side_effect=AlmacenNoDisponible("disk I/O error")):
            self.assertIn("no está disponible", b.pulsar().alerta)
        self.assertEqual(self.documento(identificador), antes)
        self.assertEqual(b.pulsar().estado, 302)  # el reintento, desde la página del rechazo
        self.assertEqual(self.nota(identificador), "De B")

    def test_la_pagina_no_ensena_la_referencia_como_texto(self):
        identificador = self.ficha("Nota inicial")
        html = re.sub(r"<[^>]*>", "", self.cliente.get(f"{RUTA}?resolucion={identificador}").content.decode())
        self.assertNotRegex(html, r"\b[0-9a-f]{32,64}\b")


if __name__ == "__main__":
    unittest.main()

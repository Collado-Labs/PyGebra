"""Identidad de las fichas del cuaderno: una página vieja nunca actúa sobre la que heredó un número.

SQLite vuelve a dar el número de la última ficha borrada. Las pruebas envían los formularios de la propia
página, como el navegador sin JavaScript, así que comprueban lo que llega desde la selección hasta el cambio.
"""

import dataclasses
import json
import threading
from html.parser import HTMLParser
from unittest.mock import patch

from django.test import SimpleTestCase

from frontend.web.calculadora.resoluciones import registro
from frontend.web.calculadora.resoluciones.almacen import Almacen, almacen
from tests.test_resoluciones import CuadernoTemporal, Navegador, un_ejercicio

ROMANOS, CUADERNO, EXPORTAR = "/romanos/conversion/", "/resoluciones/", "/resoluciones/exportar/"
SEGUNDO = "2026-12-24T10:00:00-06:00"


class Formularios(HTMLParser):
    """Los formularios de una página con sus campos, también los asociados con ``form="…"``."""

    def __init__(self, html):
        super().__init__()
        self.todos, self.abierto = [], None
        self.lugares, self.botones, self.fila = {}, [], None  # filas ordenables y sus botones
        self.feed(html)

    def handle_starttag(self, etiqueta, atributos):
        a = dict(atributos)
        if etiqueta == "form":
            self.abierto = {"atributos": a, "campos": []}
            self.todos.append(self.abierto)
        elif etiqueta == "li" and "id" in a:
            self.fila = a["id"]
            self.lugares[self.fila] = a.get("data-id")
        elif etiqueta == "button":
            self.botones.append(a | {"fila": self.fila, "texto": ""})
        elif etiqueta == "input" and a.get("name") and self.abierto is not None and "form" not in a:
            self.abierto["campos"].append(a)

    def handle_data(self, texto):
        if self.botones:
            self.botones[-1]["texto"] += texto

    def handle_endtag(self, etiqueta):
        if etiqueta == "form":
            self.abierto = None

    def datos(self, elegido, marcadas=(), **escritos):
        """Lo que enviaría el formulario con ese id o clase: ocultos, las casillas ``marcadas`` y lo escrito."""
        forma = next(f for f in self.todos if elegido == f["atributos"].get("id")
                     or elegido in f["atributos"].get("class", "").split())
        envio = {}
        for campo in forma["campos"]:
            if campo.get("type") == "hidden" or campo.get("type") == "checkbox" and campo.get("id") in marcadas:
                envio.setdefault(campo["name"], []).append(campo.get("value", ""))
        return envio | escritos

    def pulsar(self, referencia, rotulo):
        """El envío de un botón de esa referencia («Subir», «En el documento»…), como sin JavaScript."""
        boton = next(b for b in self.botones if b["fila"] == f"ref-{referencia}" and rotulo in b["texto"])
        return self.datos(boton["form"], **{boton["name"]: boton["value"]})

    def ordenar(self, referencia, **vecino):
        """Lo que envía resoluciones.js al usar ↑ ↓ o al soltar un arrastre: ``antes=`` o ``despues=`` de otra."""
        (sentido, otra), = vecino.items()
        return self.datos("op", accion="colocar", tabla="referencias", id=self.lugares[f"ref-{referencia}"],
                          **{sentido: self.lugares[f"ref-{otra}"]})


class IdentidadBase(CuadernoTemporal, SimpleTestCase):
    """Dos ventanas (clientes con su propia sesión) sobre un cuaderno temporal con 7 y 14."""

    def setUp(self):
        super().setUp()
        self.vieja, self.otra = Navegador(), Navegador()
        self.siete, self.catorce = self.convertir(7), self.convertir(14)

    def convertir(self, numero, cliente=None):
        respuesta = (cliente or self.otra).post(ROMANOS, {"direccion": "decimal_a_romano", "numero": str(numero)})
        return respuesta.context_data["resolucion_cuaderno"]["id"]

    def reemplazar(self, numero=2026):
        """La otra ventana elimina 14 y calcula ``numero``, que hereda su número de ficha."""
        almacen().eliminar([self.catorce])
        self.assertEqual(self.convertir(numero), self.catorce)
        return self.estado()

    def estado(self):
        """Todo lo que no debe cambiar: fichas con su documento, ejercicios y referencias."""
        with almacen().conexion() as db:
            return [[tuple(f) for f in db.execute(f"SELECT * FROM {tabla} ORDER BY id")]
                    for tabla in ("resoluciones", "ejercicios", "referencias")]

    def nombres(self):
        return {f["id"]: f["nombre"].split(" · ")[-1] for f in almacen().listar()}

    def pagina(self, ruta=CUADERNO, cliente=None):
        return Formularios((cliente or self.vieja).get(ruta).content.decode())

    def enviar(self, datos, ruta=CUADERNO):
        return self.vieja.post(ruta, datos, follow=True)

    def seleccion(self, *ids, pagina=None, **escritos):
        return (pagina or self.pagina()).datos("cuaderno-seleccion", {f"marca-resolucion-{i}" for i in ids}, **escritos)

    def confirmacion(self, *ids):
        """La página «¿Eliminar…?» tal como queda abierta en la ventana vieja."""
        respuesta = self.enviar(self.seleccion(*ids, accion="eliminar"))
        self.assertContains(respuesta, "¿Eliminar")
        return Formularios(respuesta.content.decode()).datos("confirmation", accion="eliminar_confirmado")

    def rechaza(self, datos, antes, verbo, ruta=CUADERNO):
        respuesta = self.enviar(datos, ruta)
        self.assertEqual(self.estado(), antes)
        self.assertContains(respuesta, f"No se {verbo} nada")
        for falso in ("Eliminaste", "Añadiste", "Cambiaste", "Moviste", "Quitaste", "data-confirmacion"):
            self.assertNotContains(respuesta, falso)


class PaginaViejaTests(IdentidadBase):
    def test_confirmar_un_borrado_antiguo_no_elimina_la_ficha_nueva(self):
        """2D-CUA-01, los cuatro pasos: 7, 14, borrar 14, crear 2026 y confirmar desde la página vieja."""
        confirmar = self.confirmacion(self.catorce)
        antes = self.reemplazar()
        self.rechaza(confirmar, antes, "eliminó")
        self.assertEqual(self.nombres(), {self.siete: "7", self.catorce: "2026"})

    def test_la_misma_conversion_recreada_en_el_mismo_segundo_es_otra_ficha(self):
        with patch("frontend.web.calculadora.resoluciones.servicio.ahora", return_value=SEGUNDO), \
             patch("frontend.web.calculadora.resoluciones.almacen.ahora", return_value=SEGUNDO):
            almacen().eliminar([self.catorce])
            self.convertir(14)
            marca = almacen().marca(self.catorce)
            self.assertEqual(self.convertir(14), self.catorce)  # repetir la ficha viva la recupera
            self.assertEqual(almacen().marca(self.catorce), marca)
            confirmar = self.confirmacion(self.catorce)
            antes = self.reemplazar(14)
        self.assertNotEqual(almacen().marca(self.catorce), marca)
        self.rechaza(confirmar, antes, "eliminó")

    def test_la_seleccion_antigua_no_pide_confirmar_otra_ficha(self):
        """El reemplazo ocurre antes: la casilla de 14 no puede acabar en «¿Eliminar 2026?»."""
        elegida = self.seleccion(self.catorce, accion="eliminar")
        menu = self.pagina().datos(f"ubicar-resolucion-{self.catorce}")
        antes = self.reemplazar()
        self.rechaza(elegida, antes, "eliminó")
        for accion, verbo in (("eliminar", "eliminó"), ("elegir_anadir", "añadió")):
            with self.subTest(accion=accion):
                self.rechaza(menu | {"accion": accion}, antes, verbo)

    def test_una_ficha_que_ya_no_existe_no_se_anuncia_como_eliminada(self):
        confirmar = self.confirmacion(self.catorce)
        almacen().eliminar([self.catorce])
        self.rechaza(confirmar, self.estado(), "eliminó")
        otra = self.confirmacion(self.siete)
        self.assertContains(self.enviar(otra), "Eliminaste 1 resolución del cuaderno.")
        self.rechaza(otra, self.estado(), "eliminó")  # el mismo envío repetido

    def test_un_lote_con_una_ficha_caducada_no_elimina_ninguna(self):
        confirmar = self.confirmacion(self.siete, self.catorce)
        self.rechaza(confirmar, self.reemplazar(), "eliminó")
        self.assertContains(self.enviar(self.confirmacion(self.siete, self.catorce)), "Eliminaste 2 resoluciones del cuaderno.")
        self.assertEqual(self.nombres(), {})

    def test_renombrar_desde_una_pagina_vieja(self):
        renombrar = self.pagina().datos(f"renombrar-resolucion-{self.catorce}", nombre="Mi catorce")
        antes = self.reemplazar()
        self.rechaza(renombrar, antes, "cambió")
        vigente = self.pagina().datos(f"renombrar-resolucion-{self.catorce}", nombre="Mi año")
        self.assertContains(self.enviar(vigente), "Cambiaste el nombre de la resolución.")
        self.assertEqual(self.nombres(), {self.siete: "7", self.catorce: "Mi año"})

    def test_anadir_desde_una_seleccion_antigua(self):
        existente = almacen().crear_ejercicio("Actividad")
        pagina = self.pagina()
        antes = self.reemplazar()
        for ids in ((self.catorce,), (self.siete, self.catorce)):
            for destino in ({"ejercicio": un_ejercicio(existente)}, {"ejercicio": "nuevo", "nombre_ejercicio": "Vacío"}):
                with self.subTest(ids=ids, destino=destino):
                    self.rechaza(self.seleccion(*ids, pagina=pagina, accion="anadir", **destino), antes, "añadió")
        vigentes = self.seleccion(self.siete, self.catorce, accion="anadir", ejercicio=un_ejercicio(existente))
        self.assertContains(self.enviar(vigentes), "Añadiste 2 resoluciones a «Actividad».")
        self.assertContains(self.enviar(vigentes), "«Actividad» ya tenía 2 resoluciones")

    def test_anadir_desde_el_aviso_de_un_calculo(self):
        """El aviso de cualquier herramienta lleva la identidad de su ficha, con destino activo y sin él."""
        proyecto = almacen().crear_proyecto("Práctica")
        existente = almacen().crear_ejercicio("Actividad", proyecto=proyecto)
        almacen().activar(proyecto, existente)
        aviso = Formularios(self.vieja.post(ROMANOS, {"direccion": "decimal_a_romano", "numero": "14"}).content.decode())
        directo = aviso.datos("resolucion-anadir")
        otro = aviso.datos("resolucion-agrupar-form", ejercicio="nuevo", nombre_ejercicio="Vacío")
        antes = self.reemplazar()
        self.rechaza(directo, antes, "añadió")
        self.rechaza(otro, antes, "añadió")
        reabierta = self.vieja.get(f"{ROMANOS}?resolucion={self.catorce}").content.decode()
        self.assertContains(self.enviar(Formularios(reabierta).datos("resolucion-anadir")), "Añadida a Actividad")
        self.assertEqual([r["id"] for r in almacen().referencias()], [self.catorce])

    def test_los_lugares_de_la_sustituta_quedan_intactos(self):
        """Mover, añadir o desvincular desde el menú de una referencia cuyo número también se reutilizó."""
        proyecto = almacen().crear_proyecto("Práctica")
        uno, dos = (almacen().crear_ejercicio(n, proyecto=proyecto) for n in ("Uno", "Dos"))
        almacen().anadir([self.catorce], uno)
        referencia = almacen().referencias()[0]["ref"]
        url = f"/resoluciones/proyectos/{proyecto}/"
        menu = self.pagina(url).datos(f"ubicar-ref-{referencia}")
        dialogos = {accion: Formularios(self.enviar(menu | {"accion": accion}, url).content.decode()).datos("cuaderno-elegir")
                    for accion in ("elegir_mover", "elegir_anadir")}
        self.reemplazar()
        almacen().anadir([self.catorce], uno)
        self.assertEqual(almacen().referencias()[0]["ref"], referencia)
        antes = self.estado()
        for destino in ({"ejercicio": un_ejercicio(dos)}, {"ejercicio": "nuevo", "nombre_ejercicio": "Vacío"}):
            self.rechaza(dialogos["elegir_mover"] | {"accion": "mover_referencia"} | destino, antes, "movió", url)
            self.rechaza(dialogos["elegir_anadir"] | {"accion": "anadir"} | destino, antes, "añadió", url)
        for accion, verbo in (("desvincular", "quitó"), ("elegir_mover", "movió"), ("elegir_anadir", "añadió"),
                              ("eliminar", "eliminó")):
            with self.subTest(accion=accion):
                self.rechaza(menu | {"accion": accion}, antes, verbo, url)
        # Con la página al día, el mismo recorrido funciona.
        menu = self.pagina(url).datos(f"ubicar-ref-{referencia}")
        mover = Formularios(self.enviar(menu | {"accion": "elegir_mover"}, url).content.decode()).datos("cuaderno-elegir")
        self.assertContains(self.enviar(mover | {"accion": "mover_referencia", "ejercicio": un_ejercicio(dos)}, url), "Moviste la resolución")
        self.assertEqual([(r["id"], r["ejercicio"]) for r in almacen().referencias()], [(self.catorce, dos)])
        # El menú de antes de mover decía «Uno»: ya no quita la referencia, que ahora está en «Dos».
        self.assertContains(self.enviar(menu | {"accion": "desvincular"}, url), "No cambió nada")
        self.assertEqual([(r["id"], r["ejercicio"]) for r in almacen().referencias()], [(self.catorce, dos)])
        menu = self.pagina(url).datos(f"ubicar-ref-{referencia}")
        self.assertContains(self.enviar(menu | {"accion": "desvincular"}, url), "sigue en el cuaderno")
        self.assertEqual(almacen().referencias(), [])

    def test_un_lugar_que_ya_no_existe_no_se_anuncia_como_movido_ni_quitado(self):
        uno, dos = almacen().crear_ejercicio("Uno"), almacen().crear_ejercicio("Dos")
        almacen().anadir([self.catorce], uno)
        referencia = almacen().referencias()[0]["ref"]
        menu = self.pagina().datos(f"ubicar-ref-{referencia}")
        almacen().desvincular([referencia])
        almacen().anadir([self.siete], uno)  # hereda el número de la referencia, no la resolución
        antes = self.estado()
        self.assertEqual(antes[2][0][0], referencia)
        for datos in ({"accion": "desvincular"}, {"accion": "mover_referencia", "ejercicio": un_ejercicio(dos)}):
            with self.subTest(**datos):
                respuesta = self.enviar(menu | datos)
                self.assertContains(respuesta, "No cambió nada")
                self.assertEqual(self.estado(), antes)

    def test_la_misma_resolucion_marcada_en_dos_ejercicios_cuenta_una_vez(self):
        for nombre in ("Uno", "Dos"):
            almacen().anadir([self.catorce], almacen().crear_ejercicio(nombre))
        marcadas = {f"marca-ref-{r['ref']}" for r in almacen().referencias()}
        elegida = self.pagina().datos("cuaderno-seleccion", marcadas, accion="eliminar")
        self.assertEqual(len(elegida["ids"]), 2)
        confirmar = Formularios(self.enviar(elegida).content.decode()).datos("confirmation", accion="eliminar_confirmado")
        self.assertContains(self.enviar(confirmar), "Eliminaste 1 resolución del cuaderno.")
        self.assertEqual(self.nombres(), {self.siete: "7"})

    def test_exportar_desde_una_pagina_vieja_no_presenta_otra_ficha(self):
        elegidas = self.seleccion(self.siete, self.catorce)
        menu = self.vieja.get(CUADERNO).content.decode().split(f'href="{EXPORTAR}?resolucion={self.catorce}')[1].split('"')[0]
        self.reemplazar()
        for consulta in ({"ids": elegidas["ids"]}, {"ids": elegidas["ids"], "componer": "1"}):
            self.assertContains(self.vieja.get(EXPORTAR, consulta), "desactualizada", status_code=409)
        self.assertEqual(self.vieja.get(f"{EXPORTAR}?resolucion={self.catorce}{menu.replace('&amp;', '&')}").status_code, 409)
        vigentes = self.seleccion(self.siete, self.catorce)["ids"]
        pagina = self.vieja.get(EXPORTAR, {"ids": vigentes})
        self.assertEqual(Formularios(pagina.content.decode()).datos("exportar-opciones")["ids"], vigentes)
        compuesta = self.vieja.post(f"{EXPORTAR}componer/", {"ids": elegidas["ids"], "titulo": "T", "nivel": "esencial",
                                                             "diseno": "compacto", "papel": "carta"})
        self.assertEqual((compuesta.status_code, compuesta.json()["estado"]), (409, "error"))


class LugaresTests(IdentidadBase):
    """7 y 14 en el ejercicio Uno: una página vieja no ordena, excluye, mueve ni quita otro lugar que ese."""

    def setUp(self):
        super().setUp()
        self.proyecto = almacen().crear_proyecto("Práctica")
        self.uno, self.dos = (almacen().crear_ejercicio(n, proyecto=self.proyecto) for n in ("Uno", "Dos"))
        almacen().anadir([self.siete, self.catorce], self.uno)
        self.url = f"/resoluciones/proyectos/{self.proyecto}/"
        self.una, self.otra_ref = (r["ref"] for r in almacen().referencias())

    def envios(self):
        """Todo lo que la página ofrece sobre 14, o sobre 7 con 14 de vecina."""
        pagina = self.pagina(self.url)
        menu = pagina.datos(f"ubicar-ref-{self.otra_ref}")
        dialogo = Formularios(self.enviar(menu | {"accion": "elegir_mover"}, self.url).content.decode())
        return {
            "↑ en 14": pagina.ordenar(self.otra_ref, antes=self.una),
            "↓ en 7": pagina.ordenar(self.una, despues=self.otra_ref),
            "Subir 14": pagina.pulsar(self.otra_ref, "Subir"),
            "Bajar 7": pagina.pulsar(self.una, "Bajar"),
            "Excluir 14": pagina.pulsar(self.otra_ref, "En el documento"),
            "Desvincular 14": menu | {"accion": "desvincular"},
            "Mover 14…": menu | {"accion": "elegir_mover"},
            "Añadir 14 también a…": menu | {"accion": "elegir_anadir"},
            "Mover 14 aquí": dialogo.datos("cuaderno-elegir", accion="mover_referencia", ejercicio=un_ejercicio(self.dos)),
            "Mover 14 a uno nuevo": dialogo.datos("cuaderno-elegir", accion="mover_referencia", ejercicio="nuevo",
                                                 nombre_ejercicio="Vacío"),
        }

    def lugares(self):
        return [(r["ref"], r["id"], r["ejercicio"], r["posicion"], r["incluir"]) for r in almacen().referencias()]

    def rechazados(self, envios):
        """Ninguno cambia nada, ni en las fichas ni en los ejercicios ni en las referencias, y la página lo dice."""
        for nombre, datos in envios.items():
            antes = self.estado()
            with self.subTest(accion=nombre):
                respuesta = self.enviar(datos, self.url)
                self.assertEqual(self.estado(), antes)
                self.assertRegex(respuesta.content.decode(), "No (cambió|se (movió|quitó|añadió)) nada: la página estaba desactualizada")
                self.assertNotContains(respuesta, "data-confirmacion")

    def sustituir(self, ejercicio):
        """La otra ventana borra 14 y calcula 2026, que hereda el número de ficha y el de referencia."""
        self.reemplazar()
        almacen().anadir([self.catorce], ejercicio)
        self.assertEqual(almacen().referencias(resoluciones=[self.catorce])[0]["ref"], self.otra_ref)

    def test_la_sustituta_en_otro_ejercicio(self):
        envios = self.envios()
        self.sustituir(self.dos)
        self.rechazados(envios)
        self.assertEqual(self.lugares(), [(self.una, self.siete, self.uno, 1, 1), (self.otra_ref, self.catorce, self.dos, 1, 1)])

    def test_la_sustituta_en_el_mismo_ejercicio(self):
        envios = self.envios()
        self.sustituir(self.uno)
        self.rechazados(envios)

    def test_la_misma_ficha_en_otro_ejercicio(self):
        """La referencia sigue viva, con su número y su ficha, pero la otra ventana la llevó a Dos."""
        envios = self.envios()
        menu = self.pagina(self.url).datos(f"ubicar-ref-{self.otra_ref}")
        almacen().mover_referencias([self.otra_ref], self.dos)
        self.rechazados(envios)
        # Eliminar la resolución no depende del lugar: pide confirmación y dice dónde está ahora.
        self.assertContains(self.enviar(menu | {"accion": "eliminar"}, self.url), "se usa en Práctica › Dos")

    def test_la_referencia_heredada_por_otra_ficha_viva(self):
        envios = self.envios()
        almacen().desvincular([self.otra_ref])
        self.rechazados(envios)  # el lugar ya no existe
        almacen().anadir([self.convertir(21)], self.uno)
        self.assertEqual(self.lugares()[1][0], self.otra_ref)
        self.rechazados(envios)

    def test_lo_que_no_cambio_sigue_funcionando_en_la_pagina_vieja(self):
        excluir = self.pagina(self.url).pulsar(self.una, "En el documento")
        self.sustituir(self.dos)
        self.assertNotContains(self.enviar(excluir, self.url), "No cambió nada")
        self.assertEqual(self.lugares(), [(self.una, self.siete, self.uno, 1, 0), (self.otra_ref, self.catorce, self.dos, 1, 1)])

    def test_las_acciones_legitimas(self):
        subida, bajada = [self.catorce, self.siete], [self.siete, self.catorce]
        for nombre, esperado, datos in (
                ("↑", subida, lambda p: p.ordenar(self.otra_ref, antes=self.una)),
                ("↓", bajada, lambda p: p.ordenar(self.otra_ref, despues=self.una)),
                ("Subir", subida, lambda p: p.pulsar(self.otra_ref, "Subir")),
                ("Bajar", bajada, lambda p: p.pulsar(self.otra_ref, "Bajar"))):
            with self.subTest(accion=nombre):
                self.assertNotContains(self.enviar(datos(self.pagina(self.url)), self.url), "No cambió nada")
                self.assertEqual([r["id"] for r in almacen().referencias() if r["ejercicio"] == self.uno], esperado)
        for rotulo, incluida in (("En el documento", 0), ("Fuera", 1)):
            self.enviar(self.pagina(self.url).pulsar(self.otra_ref, rotulo), self.url)
            self.assertEqual([r["incluir"] for r in almacen().referencias(resoluciones=[self.catorce])], [incluida])
        self.assertContains(self.enviar(self.envios()["Mover 14 aquí"], self.url), "Moviste la resolución a «Dos»")
        self.assertEqual(self.lugares(), [(self.una, self.siete, self.uno, 1, 1), (self.otra_ref, self.catorce, self.dos, 1, 1)])
        # Solo en su ejercicio: no hay a quién pedirle el sitio.
        self.assertFalse([b for b in self.pagina(self.url).botones
                          if b["fila"] == f"ref-{self.una}" and b["texto"].strip() in ("Subir", "Bajar")])

    def test_ordenar_nunca_cambia_de_ejercicio(self):
        """Dos lugares vigentes de ejercicios distintos: ordenar no es otra forma de mover."""
        almacen().mover_referencias([self.otra_ref], self.dos)
        pagina = self.pagina(self.url)
        self.rechazados({"↑": pagina.ordenar(self.otra_ref, antes=self.una), "↓": pagina.ordenar(self.una, despues=self.otra_ref)})
        self.assertFalse(almacen().colocar("referencias", self.una, antes=self.otra_ref))

    def test_envios_incompletos_o_sin_identidad(self):
        propio, vecino = (self.pagina(self.url).lugares[f"ref-{r}"] for r in (self.otra_ref, self.una))
        colocar = {"accion": "colocar", "tabla": "referencias", "id": propio}
        partes = propio.split(":")
        self.rechazados({
            "sin vecino": colocar, "vecino solo con número": colocar | {"antes": self.una},
            "propio solo con número": colocar | {"id": self.otra_ref, "antes": vecino}, "él mismo": colocar | {"antes": propio},
            "otro ejercicio": colocar | {"id": ":".join([partes[0], str(self.dos), *partes[2:]]), "antes": vecino},
            "otra marca": colocar | {"id": ":".join([*partes[:3], "x"]), "antes": vecino},
            "mover sin vecino": {"op": f"mover:referencias:{propio}:-1"}, "incluir con número": {"op": f"incluir:referencias:{self.otra_ref}:0"},
            "número enorme": {"op": f"incluir:referencias:{'9' * 30}:1:1:x:0"},
            "lote con uno caducado": {"accion": "desvincular", "ref": [vecino, f"{propio}x"],
                                      "ids": [f"{i}:{almacen().marca(i)}" for i in (self.siete, self.catorce)]},
        })


class VueltaALaHerramientaTests(IdentidadBase):
    """«Añadida a…» se lee en la dirección a la que vuelve la herramienta, que se puede abrir más tarde."""

    def test_solo_anuncia_lo_que_sigue_siendo_cierto(self):
        meta = almacen().crear_ejercicio("Meta")
        aviso = Formularios(self.vieja.get(f"{ROMANOS}?resolucion={self.catorce}").content.decode())
        respuesta = self.vieja.post(CUADERNO, aviso.datos("resolucion-agrupar-form", ejercicio=un_ejercicio(meta)))
        vuelta = respuesta["Location"].split("#")[0]
        self.assertContains(self.vieja.get(vuelta), "Añadida a Meta")
        almacen().desvincular([almacen().referencias()[0]["ref"]])
        pagina = self.vieja.get(vuelta)
        self.assertContains(pagina, "Desde tu cuaderno")
        self.assertNotContains(pagina, "Añadida")
        for referencias in (0, 1):
            with self.subTest(referencias=referencias):
                self.reemplazar(2026 + referencias)
                almacen().anadir([self.catorce][:referencias], meta)
                pagina = self.vieja.get(vuelta)
                self.assertContains(pagina, "Esa resolución ya no está en tu cuaderno")
                for falso in ("Añadida", "MMXXVI"):
                    self.assertNotContains(pagina, falso)


class EnvioInvalidoTests(IdentidadBase):
    def test_marcas_ausentes_cruzadas_contradictorias_o_de_otra_ficha(self):
        siete, catorce = (f"{i}:{almacen().marca(i)}" for i in (self.siete, self.catorce))
        cruzada = f"{self.siete}:{almacen().marca(self.catorce)}"
        ejercicio = almacen().crear_ejercicio("Actividad")
        antes = self.estado()
        casos = {
            "sin marca": [str(self.catorce)], "marca vacía": [f"{self.catorce}:"], "cruzada": [cruzada],
            "una sin marca": [siete, str(self.catorce)], "contradictoria": [siete, catorce, cruzada],
            "inexistente": [f"999:{almacen().marca(self.siete)}"], "número enorme": [f"{'9' * 30}:x"], "texto": ["x:y"],
        }
        for caso, ids in casos.items():
            for accion, verbo in (("eliminar", "eliminó"), ("eliminar_confirmado", "eliminó"), ("renombrar", "cambió"),
                                  ("anadir", "añadió"), ("elegir_anadir", "añadió")):
                with self.subTest(caso=caso, accion=accion):
                    self.rechaza({"accion": accion, "ids": ids, "nombre": "Otro", "ejercicio": un_ejercicio(ejercicio)}, antes, verbo)
        # El formulario de renombrar anterior enviaba solo el número.
        self.rechaza({"accion": "renombrar", "id": self.catorce, "nombre": "Otro"}, antes, "cambió")
        self.assertContains(self.enviar({"accion": "eliminar_confirmado"}), "Primero marca al menos una resolución.")


class FichaHistoricaTests(IdentidadBase):
    """Fichas guardadas por una versión sin «instancia»: ni se migran ni se reescriben."""

    def setUp(self):
        super().setUp()
        with almacen().conexion() as db:
            db.execute("UPDATE resoluciones SET documento = json_remove(documento, '$.instancia')")
        self.documentos = {i: almacen().obtener(i)[1] for i in (self.siete, self.catorce)}

    def test_abrir_repetir_y_organizar_conservan_el_documento(self):
        marca = almacen().marca(self.catorce)
        self.assertEqual(self.vieja.get(f"{ROMANOS}?resolucion={self.catorce}").context_data["resolucion_cuaderno"]["marca"], marca)
        self.assertEqual(self.convertir(14), self.catorce)
        self.pagina()
        self.assertContains(self.enviar(self.pagina().datos(f"renombrar-resolucion-{self.catorce}", nombre="Histórica")),
                            "Cambiaste el nombre")
        self.assertEqual({i: almacen().obtener(i)[1] for i in self.documentos}, self.documentos)
        self.assertEqual(almacen().marca(self.catorce), marca)
        self.assertContains(self.enviar(self.confirmacion(self.catorce)), "Eliminaste 1 resolución")
        self.assertEqual(self.nombres(), {self.siete: "7"})

    def test_su_reemplazo_del_mismo_segundo_es_otra_ficha(self):
        with almacen().conexion() as db:
            db.execute("UPDATE resoluciones SET creado = ?", (SEGUNDO,))
        confirmar = self.confirmacion(self.siete, self.catorce)
        with patch("frontend.web.calculadora.resoluciones.almacen.ahora", return_value=SEGUNDO):
            antes = self.reemplazar(14)
        self.rechaza(confirmar, antes, "eliminó")


class DosConexionesTests(IdentidadBase):
    """La otra ventana llega entre la comprobación y la escritura: debe esperar a que termine."""

    def interrumpir(self, metodo, datos, ruta=CUADERNO, ejercicio=None):
        real, eliminar = getattr(Almacen, metodo), Almacen.eliminar
        ajena, intrusos = Almacen(self.archivo), []

        def reemplazar():
            eliminar(ajena, [self.catorce])
            ajena.guardar(huella="nueva", ruta="conversion-romanos", herramienta="conversion-romanos",
                          nombre="Romanos · 2026", documento='{"contrato": "ajeno"}')
            if ejercicio:
                ajena.anadir([self.catorce], ejercicio)

        def pausa(cuaderno, *args, **kwargs):
            if not intrusos:
                intrusos.append(threading.Thread(target=reemplazar))
                intrusos[0].start()
                intrusos[0].join(1)  # sin atomicidad termina aquí; con ella espera su turno
            return real(cuaderno, *args, **kwargs)

        with patch.object(Almacen, metodo, pausa):
            respuesta = self.enviar(datos, ruta)
            intrusos[0].join(10)
        self.assertFalse(intrusos[0].is_alive())
        return respuesta

    def test_eliminar(self):
        respuesta = self.interrumpir("eliminar", self.confirmacion(self.siete, self.catorce))
        self.assertContains(respuesta, "Eliminaste 2 resoluciones del cuaderno.")
        self.assertEqual(list(self.nombres().values()), ["2026"])

    def test_renombrar(self):
        self.interrumpir("renombrar", self.pagina().datos(f"renombrar-resolucion-{self.catorce}", nombre="Mi catorce"))
        self.assertEqual(self.nombres(), {self.siete: "7", self.catorce: "2026"})

    def test_anadir(self):
        existente = almacen().crear_ejercicio("Actividad")
        for destino in ({"ejercicio": un_ejercicio(existente)}, {"ejercicio": "nuevo", "nombre_ejercicio": "Otra"}):
            with self.subTest(destino=destino):
                almacen().eliminar([self.catorce])
                self.assertEqual(self.convertir(14), self.catorce)
                self.interrumpir("anadir", self.seleccion(self.catorce, accion="anadir", **destino))
                self.assertEqual(self.nombres()[self.catorce], "2026")
                self.assertEqual(almacen().referencias(), [])


    def test_lugares(self):
        """Ordenar, excluir, mover y quitar terminan sobre 14; 2026 llega después y queda como la dejó su ventana."""
        proyecto = almacen().crear_proyecto("Práctica")
        uno, dos = (almacen().crear_ejercicio(n, proyecto=proyecto) for n in ("Uno", "Dos"))
        url = f"/resoluciones/proyectos/{proyecto}/"
        for metodo, accion in (("colocar", lambda p: p.ordenar(2, antes=1)), ("colocar", lambda p: p.ordenar(1, despues=2)),
                               ("colocar", lambda p: p.pulsar(2, "Subir")), ("incluir", lambda p: p.pulsar(2, "En el documento")),
                               ("desvincular", lambda p: p.datos("ubicar-ref-2", accion="desvincular")),
                               ("mover_referencias", lambda p: p.datos("ubicar-ref-2", accion="mover_referencia", ejercicio=un_ejercicio(dos)))):
            almacen().eliminar([self.siete, self.catorce])
            self.assertEqual([self.convertir(7), self.convertir(14)], [self.siete, self.catorce])
            almacen().anadir([self.siete, self.catorce], uno)
            datos = accion(self.pagina(url))
            with self.subTest(metodo=metodo, datos=datos):
                self.assertNotContains(self.interrumpir(metodo, datos, url, dos), "No cambió nada")
                self.assertEqual({(r["id"], r["ejercicio"], r["incluir"]) for r in almacen().referencias()},
                                 {(self.siete, uno, 1), (self.catorce, dos, 1)})


class SegundaHerramientaConTextoTests(IdentidadBase):
    """2D-CUA-04: la protección depende de lo que declara el adaptador, no de llamarse «tabla-frecuencias»."""

    def aviso(self, numero):
        html = self.vieja.post(ROMANOS, {"direccion": "decimal_a_romano", "numero": str(numero)}).content.decode()
        return html[html.index('id="resolucion-aviso"'):].split("</aside>")[0]

    def test_una_herramienta_ficticia_con_texto_queda_protegida(self):
        proyecto = almacen().crear_proyecto("Práctica")
        almacen().activar(proyecto, almacen().crear_ejercicio("Actividad", proyecto=proyecto))
        real = registro.ADAPTADORES["conversion-romanos"]
        ficticia = dataclasses.replace(real, claves=(*real.claves, "nota"), editables=("nota",))
        with patch.dict(registro.ADAPTADORES, {"conversion-romanos": ficticia}):
            aviso = self.aviso(3)
            identificador = max(self.nombres())
            marca = almacen().marca(identificador)
            self.assertEqual(aviso.count('data-anadir-ficha target="_blank"'), 2)
            self.assertIn("data-exportar-guardado", aviso)
            self.assertIn(f"{EXPORTAR}?resolucion={identificador}&marca={marca}", aviso)
            # Su texto se conserva al repetir el cálculo y la ficha sigue siendo la misma.
            self.assertTrue(almacen().editar_resultado(identificador, "conversion-romanos", {"nota": "Mía"}, marca=marca))
            self.aviso(3)
            self.assertEqual(json.loads(almacen().obtener(identificador)[1])["resultado"]["nota"], "Mía")
            self.assertEqual(almacen().marca(identificador), marca)
            viejo = Formularios(aviso).datos("resolucion-anadir")
            almacen().eliminar([identificador])
            self.assertEqual(self.convertir(5), identificador)
            self.rechaza(viejo, self.estado(), "añadió")

    def test_sin_texto_lleva_identidad_pero_no_abre_otra_pestana(self):
        aviso = self.aviso(14)
        self.assertIn(f"{EXPORTAR}?resolucion={self.catorce}&marca={almacen().marca(self.catorce)}", aviso)
        for solo_con_texto in ("_blank", "data-anadir-ficha", "data-exportar-guardado"):
            self.assertNotIn(solo_con_texto, aviso)

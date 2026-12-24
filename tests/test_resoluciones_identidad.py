"""Identidad de las fichas del cuaderno: una página vieja nunca actúa sobre la que heredó un número.

SQLite vuelve a dar el número de la última ficha borrada. Las pruebas envían los formularios de la propia
página, como el navegador sin JavaScript, así que comprueban lo que llega desde la selección hasta el cambio.
"""

import dataclasses
import json
import threading
from html.parser import HTMLParser
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from frontend.web.calculadora.resoluciones import registro
from frontend.web.calculadora.resoluciones.almacen import Almacen, almacen
from tests.test_resoluciones import CuadernoTemporal

ROMANOS, CUADERNO, EXPORTAR = "/romanos/conversion/", "/resoluciones/", "/resoluciones/exportar/"
SEGUNDO = "2026-12-24T10:00:00-06:00"


class Formularios(HTMLParser):
    """Los formularios de una página con sus campos, también los asociados con ``form="…"``."""

    def __init__(self, html):
        super().__init__()
        self.todos, self.abierto = [], None
        self.feed(html)

    def handle_starttag(self, etiqueta, atributos):
        a = dict(atributos)
        if etiqueta == "form":
            self.abierto = {"atributos": a, "campos": []}
            self.todos.append(self.abierto)
        elif etiqueta == "input" and a.get("name") and self.abierto is not None and "form" not in a:
            self.abierto["campos"].append(a)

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


class IdentidadBase(CuadernoTemporal, SimpleTestCase):
    """Dos ventanas (clientes con su propia sesión) sobre un cuaderno temporal con 7 y 14."""

    def setUp(self):
        super().setUp()
        self.vieja, self.otra = Client(), Client()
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
            for destino in ({"ejercicio": existente}, {"ejercicio": "nuevo", "nombre_ejercicio": "Vacío"}):
                with self.subTest(ids=ids, destino=destino):
                    self.rechaza(self.seleccion(*ids, pagina=pagina, accion="anadir", **destino), antes, "añadió")
        vigentes = self.seleccion(self.siete, self.catorce, accion="anadir", ejercicio=existente)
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
        for destino in ({"ejercicio": dos}, {"ejercicio": "nuevo", "nombre_ejercicio": "Vacío"}):
            self.rechaza(dialogos["elegir_mover"] | {"accion": "mover_referencia"} | destino, antes, "movió", url)
            self.rechaza(dialogos["elegir_anadir"] | {"accion": "anadir"} | destino, antes, "añadió", url)
        for accion, verbo in (("desvincular", "quitó"), ("elegir_mover", "movió"), ("elegir_anadir", "añadió"),
                              ("eliminar", "eliminó")):
            with self.subTest(accion=accion):
                self.rechaza(menu | {"accion": accion}, antes, verbo, url)
        # Con la página al día, el mismo recorrido funciona.
        menu = self.pagina(url).datos(f"ubicar-ref-{referencia}")
        mover = Formularios(self.enviar(menu | {"accion": "elegir_mover"}, url).content.decode()).datos("cuaderno-elegir")
        self.assertContains(self.enviar(mover | {"accion": "mover_referencia", "ejercicio": dos}, url), "Moviste la resolución")
        self.assertEqual([(r["id"], r["ejercicio"]) for r in almacen().referencias()], [(self.catorce, dos)])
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
        for datos in ({"accion": "desvincular"}, {"accion": "mover_referencia", "ejercicio": dos}):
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
                    self.rechaza({"accion": accion, "ids": ids, "nombre": "Otro", "ejercicio": ejercicio}, antes, verbo)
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

    def interrumpir(self, metodo, datos):
        real, eliminar = getattr(Almacen, metodo), Almacen.eliminar
        ajena, intrusos = Almacen(self.archivo), []

        def reemplazar():
            eliminar(ajena, [self.catorce])
            ajena.guardar(huella="nueva", ruta="conversion-romanos", herramienta="conversion-romanos",
                          nombre="Romanos · 2026", documento='{"contrato": "ajeno"}')

        def pausa(cuaderno, *args, **kwargs):
            if not intrusos:
                intrusos.append(threading.Thread(target=reemplazar))
                intrusos[0].start()
                intrusos[0].join(1)  # sin atomicidad termina aquí; con ella espera su turno
            return real(cuaderno, *args, **kwargs)

        with patch.object(Almacen, metodo, pausa):
            respuesta = self.enviar(datos)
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
        for destino in ({"ejercicio": existente}, {"ejercicio": "nuevo", "nombre_ejercicio": "Otra"}):
            with self.subTest(destino=destino):
                almacen().eliminar([self.catorce])
                self.assertEqual(self.convertir(14), self.catorce)
                self.interrumpir("anadir", self.seleccion(self.catorce, accion="anadir", **destino))
                self.assertEqual(self.nombres()[self.catorce], "2026")
                self.assertEqual(almacen().referencias(), [])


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

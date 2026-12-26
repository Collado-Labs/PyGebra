"""Identidad de ejercicios, proyectos y secciones: una página vieja no alcanza a quien heredó su número.

Las pruebas envían los formularios de la propia página, como un navegador sin JavaScript y con CSRF, desde dos
ventanas con su sesión. No suponen cómo se escribe la identidad: la leen del HTML y la devuelven. El reloj y el
azar están parados, así que una pieza borrada y vuelta a crear es idéntica en todo menos en ser otra: lo que solo
es improbable, aquí ocurre.
"""

import re
import sqlite3
import threading
import uuid
from contextlib import closing
from html.parser import HTMLParser
from unittest.mock import patch

from django.test import Client, SimpleTestCase

from frontend.web.calculadora.resoluciones import almacen as modulo
from frontend.web.calculadora.resoluciones.almacen import Almacen, almacen
from tests.test_resoluciones import CuadernoTemporal

ROMANOS, CUADERNO = "/romanos/conversion/", "/resoluciones/"
SEGUNDO = "2026-12-25T10:00:00-06:00"
TABLAS = ("proyectos", "secciones", "ejercicios", "referencias", "resoluciones", "ajustes")
CADUCADA = "No cambió nada: la página estaba desactualizada"
LOGROS = ("Eliminaste", "Quitaste", "Guardaste", "Moviste", "Añadiste", "Creaste", "Ahora trabajas", "Cerraste",
          "Ordenaste", "Incluiste", "Dejaste", "El borrador lleva", "¿Eliminar", "data-confirmacion")


class Pagina(HTMLParser):
    """Lo que un navegador sin JavaScript puede enviar desde una página: sus botones y los campos de cada formulario."""

    def __init__(self, respuesta):
        super().__init__()
        self.url, self.html = respuesta.request["PATH_INFO"], respuesta.content.decode()
        self.formas, self.campos, self.ordenables, self.listas, self.lista_de = [], [], [], [], {}
        self._forma = self._escribiendo = None
        self.feed(self.html)
        por_id = {f.get("id"): f for f in self.formas}
        for campo in self.campos:  # el atributo form="…" manda sobre el formulario que lo contiene
            campo["dueno"] = por_id[campo["form"]] if "form" in campo else campo["dueno"]
        self.botones = [c for c in self.campos if c["tag"] == "button" and c.get("type") == "submit"
                        and c["dueno"]["method"] == "post" and c.get("formmethod") != "get"]

    def handle_starttag(self, tag, atributos):
        a = {clave: valor or "" for clave, valor in atributos}
        if tag == "form":
            self._forma = a
            self.formas.append(a)
        elif tag in ("input", "select", "textarea", "button"):
            self.campos.append(a | {"tag": tag, "dueno": self._forma, "texto": "", "opciones": []})
            if tag in ("textarea", "button"):
                self._escribiendo = self.campos[-1]
        elif tag == "option":
            self._escribiendo = a | {"texto": ""}
            self.campos[-1]["opciones"].append(self._escribiendo)
        elif "data-orden" in a:
            self.ordenables.append((a["data-orden"], a["data-id"]))
            if a["data-orden"] == "ejercicios":
                self.lista_de[a["data-id"]] = self.listas[-1]
        elif a.get("data-orden-lista") == "ejercicios":
            self.listas.append(a["data-seccion"])

    def handle_data(self, texto):
        if self._escribiendo is not None:
            self._escribiendo["texto"] += texto

    def handle_endtag(self, tag):
        if tag == "form":
            self._forma = None
        elif tag in ("textarea", "button", "option"):
            self._escribiendo = None

    def boton(self, texto, forma=""):
        """El primer botón con ese texto cuyo formulario tiene ``forma`` en su id o su clase."""
        return next(b for b in self.botones if texto in " ".join(b["texto"].split())
                    and forma in f"{b['dueno'].get('id')} {b['dueno'].get('class')}")

    def mover(self, texto, ejercicio):
        """El «Subir» o «Bajar» de ese ejercicio."""
        return next(b for b in self.botones if texto in b["texto"] and b["value"].startswith(f"mover:ejercicios:{ejercicio}:"))

    def valor(self, nombre, texto=""):
        """El valor de un campo (de la casilla o la opción que dice ``texto``)."""
        for c in self.campos:
            if c.get("name") == nombre and c["tag"] != "button":
                if c["tag"] == "select":
                    for o in c["opciones"]:
                        if texto in o["texto"]:
                            return o["value"]
                elif texto in c.get("aria-label", ""):
                    return c["value"]
        raise LookupError(f"{nombre}: {texto}")

    def filas(self, tabla):
        return [identidad for t, identidad in self.ordenables if t == tabla]

    def envio(self, boton, **cambios):
        """(dirección, datos) de pulsar ese botón con sus campos como están, salvo ``cambios``."""
        datos = {}
        for c in self.campos:
            if c["dueno"] is not boton["dueno"] or not c.get("name") or c["tag"] == "button":
                continue
            valor = c["texto"] if c["tag"] == "textarea" else c.get("value", "")
            if c["tag"] == "select":
                vivas = [o for o in c["opciones"] if "disabled" not in o]
                valor = next((o for o in vivas if "selected" in o), vivas[0])["value"]
            elif c.get("type") in ("checkbox", "radio") and "checked" not in c:
                continue
            datos.setdefault(c["name"], []).append(valor)
        if boton.get("name"):
            datos[boton["name"]] = [*datos.get(boton["name"], []), boton["value"]]
        return boton["dueno"]["action"], datos | cambios

    # Lo que una persona escribiría antes de enviar: sin ello el formulario se queda en «escribe un nombre».
    ESCRITO = {"crear_ejercicio": {"numero": ["9"]}, "crear_ejercicios": {"numeros": ["9"], "nueva_seccion": ["Nueva"]},
               "crear_seccion": {"nombre": ["Nueva"]}}

    def envios(self):
        """(rótulo, envío) de cada botón, y otra vez por cada opción que se puede elegir en sus desplegables."""
        for boton in self.botones:
            rotulo, (url, datos) = " ".join(boton["texto"].split()), self.envio(boton)
            datos |= self.ESCRITO.get(accion_de(datos), {})
            if marca := next((c for c in self.campos if c["dueno"] is boton["dueno"] and c.get("name") == "ids"), None):
                datos["ids"] = [marca["value"]]
            yield rotulo, (url, datos)
            for c in self.campos:
                if c["tag"] == "select" and c["dueno"] is boton["dueno"]:
                    nuevo = {"ejercicio": ["nuevo"]} if c["name"] == "destino_nuevo" else {}  # solo entonces se usa
                    for o in c["opciones"]:
                        if "disabled" not in o:
                            yield f"{rotulo} · {c['name']} = {o['texto'].strip()}", (url, datos | nuevo | {c["name"]: [o["value"]]})
        if self.listas:
            yield from self.arrastres()

    def arrastres(self):
        """Lo que envía resoluciones.js con las asas y las flechas: junto a un vecino o al final de una sección."""
        op = next(f for f in self.formas if f.get("id") == "op")
        base = {c["name"]: [c["value"]] for c in self.campos if c["dueno"] is op and c["tag"] == "input"} | {"accion": "colocar"}
        for tabla in ("ejercicios", "secciones"):
            uno, dos = self.filas(tabla)[:2]
            zona = {"seccion": self.listas[0], "lista": self.listas[0]} if tabla == "ejercicios" else {}
            yield f"↑ en {tabla}", (self.url, base | zona | {"tabla": tabla, "id": dos, "antes": uno})
            yield f"↓ en {tabla}", (self.url, base | zona | {"tabla": tabla, "id": uno, "despues": dos})
        for ejercicio in self.filas("ejercicios")[:2]:
            for seccion in self.listas:
                yield "al final de una sección", (self.url, base | {"tabla": "ejercicios", "id": ejercicio, "seccion": seccion,
                                                                 "lista": self.lista_de[ejercicio]})


def parar(prueba):
    """El mismo segundo y el mismo azar siempre. RANDOM() y randomblob() son de SQLite, que deja redefinirlas."""
    abrir = Almacen._abrir

    def sin_suerte(cuaderno):
        db = abrir(cuaderno)
        db.create_function("random", 0, lambda: 7)
        db.create_function("randomblob", 1, lambda n: b"\7" * n)
        return db

    prueba.enterContext(patch.object(modulo, "ahora", return_value=SEGUNDO))
    prueba.enterContext(patch.object(Almacen, "_abrir", sin_suerte))


class DestinosBase(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        parar(self)
        self.vieja, self.otra = Client(enforce_csrf_checks=True), Client(enforce_csrf_checks=True)

    def pagina(self, url=CUADERNO, cliente=None):
        return Pagina((cliente or self.vieja).get(url))

    def enviar(self, envio, cliente=None):
        url, datos = envio
        return (cliente or self.vieja).post(url, datos, follow=True)

    def estado(self):
        """Todo el cuaderno, fila a fila: nombres, enunciados, estructura, orden, inclusión, referencias y destino."""
        with almacen().conexion() as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            return {t: [tuple(f) for f in db.execute(f"SELECT * FROM {t} ORDER BY 1")] for t in TABLAS}

    def nombres(self, tabla):
        with almacen().conexion() as db:
            return [f[0] for f in db.execute(f"SELECT {'titulo' if tabla == 'secciones' else 'nombre'} FROM {tabla} ORDER BY 1")]

    def rechaza(self, envio):
        """Ni una fila cambia, la página lo dice y no anuncia un logro ni pregunta por otra pieza."""
        antes, archivo = self.estado(), self.archivo.read_bytes()
        respuesta = self.enviar(envio)
        despues = self.estado()
        self.archivo.write_bytes(archivo)  # si algo cambió, la comprobación siguiente no lo hereda
        self.assertEqual(despues, antes)
        self.assertContains(respuesta, CADUCADA)
        for logro in LOGROS:
            self.assertNotContains(respuesta, logro)

    def acepta(self, envio, logro):
        respuesta = self.enviar(envio)
        self.assertContains(respuesta, logro)
        self.assertNotContains(respuesta, "No cambió nada")
        return respuesta

    def resolver(self, numero):
        campos = {c["name"]: c["value"] for c in self.pagina(ROMANOS, self.otra).campos if c.get("name") == "csrfmiddlewaretoken"}
        respuesta = self.otra.post(ROMANOS, campos | {"direccion": "decimal_a_romano", "numero": str(numero)})
        return respuesta.context_data["resolucion_cuaderno"]["id"]


class ConfirmacionAntigua:
    """P0: la ventana vieja abre «¿Eliminar…?» sobre Anterior, la otra la elimina y crea otra, y la vieja confirma."""

    tabla = logro = pedir = None  # pedir: (texto del botón, formulario de la pieza número {})
    url = CUADERNO

    def crear(self, nombre):
        raise NotImplementedError

    def pide(self, cliente):
        """El primer paso: lo que envía el botón de la página."""
        pagina = self.pagina(self.url, cliente)
        return pagina.envio(pagina.boton(self.pedir[0], self.pedir[1].format(self.anterior)))

    def confirma(self, cliente):
        """El último, tal como queda en la página abierta: el diálogo, si lo hay, dice qué se eliminará."""
        respuesta = self.enviar(self.pide(cliente), cliente)
        self.assertContains(respuesta, "Anterior")
        dialogo = Pagina(respuesta)
        return dialogo.envio(dialogo.boton("Eliminar", "confirmation"))

    def sustituir(self, sustituta, viva=None):
        """Los dos envíos de la ventana vieja, ya sobre la sustituta."""
        self.anterior = self.crear("Anterior")
        envios = {"selección": self.pide(self.vieja), "confirmación": self.confirma(self.vieja)}
        if viva:
            self.crear(viva)
        self.assertContains(self.enviar(self.confirma(self.otra), self.otra), self.logro)
        if sustituta:
            self.crear(sustituta)
        return envios

    def comprobar(self, envios, quedan):
        for paso, envio in envios.items():
            with self.subTest(paso=paso):
                self.rechaza(envio)
                self.assertEqual(self.nombres(self.tabla), quedan)

    def test_la_sustituta_que_heredo_el_numero(self):
        self.comprobar(self.sustituir("Sustituta"), ["Sustituta"])

    def test_la_misma_recreada_en_el_mismo_segundo(self):
        self.comprobar(self.sustituir("Anterior"), ["Anterior"])

    def test_control_otra_detras_impide_repetir_el_numero(self):
        """Nunca corrió peligro, pero el aviso anunciaba una eliminación que no ocurrió."""
        self.comprobar(self.sustituir("Sustituta", viva="Viva"), ["Sustituta", "Viva"])

    def test_control_sin_sustituta(self):
        self.comprobar(self.sustituir(None), [])

    def test_control_la_confirmacion_vigente_elimina_solo_la_suya(self):
        self.anterior = self.crear("Anterior")
        confirmar = self.confirma(self.vieja)
        self.crear("Otra")
        self.acepta(confirmar, self.logro)
        self.assertEqual(self.nombres(self.tabla), ["Otra"])


class ConfirmarEjercicioTests(ConfirmacionAntigua, DestinosBase):
    tabla, logro, pedir = "ejercicios", "Eliminaste 1 ejercicio", ("Eliminar ejercicio", "ejercicio-{}-eliminar")

    def crear(self, nombre):
        return almacen().crear_ejercicio(nombre, enunciado=f"Texto de {nombre}")


class ConfirmarProyectoTests(ConfirmacionAntigua, DestinosBase):
    tabla, logro, pedir = "proyectos", "Eliminaste el proyecto", ("Eliminar proyecto", "tarjeta-{}")

    def crear(self, nombre):
        return almacen().crear_proyecto(nombre)


class QuitarSeccionTests(ConfirmacionAntigua, DestinosBase):
    """Una sección se quita sin diálogo: el botón de la página abierta ya es la confirmación."""

    tabla, logro, pedir = "secciones", "Quitaste la sección", ("Quitar la sección", "seccion-{}-eliminar")

    def setUp(self):
        super().setUp()
        self.proyecto = almacen().crear_proyecto("Práctica")
        self.url = f"/resoluciones/proyectos/{self.proyecto}/"

    def crear(self, nombre):
        return almacen().crear_seccion(self.proyecto, nombre)

    confirma = ConfirmacionAntigua.pide


class ProyectoCompleto(DestinosBase):
    """«Práctica»: dos secciones y cinco ejercicios; el 1, activo, con enunciado y dos resoluciones. Y «Aparte»."""

    def setUp(self):
        super().setUp()
        self.ficha, self.segunda, self.suelta = self.resolver(14), self.resolver(7), self.resolver(3)
        self.aparte = almacen().crear_proyecto("Aparte")
        self.montar()

    def montar(self):
        c = almacen()
        self.practica = c.crear_proyecto("Práctica", 8)
        self.url = f"/resoluciones/proyectos/{self.practica}/"
        self.guia, self.taller = c.crear_seccion(self.practica, "Guía"), c.crear_seccion(self.practica, "Taller")
        self.uno, self.dos, self.tres, self.cuatro, self.cinco = (
            c.crear_ejercicio(f"E{n}", proyecto=self.practica, seccion=s, numero=str(n), enunciado=f"Texto {n}")
            for n, s in ((1, None), (2, None), (3, self.guia), (4, self.guia), (5, self.taller)))
        c.anadir([self.ficha, self.segunda], self.uno)
        c.activar(self.practica, self.uno)

    def desmontar(self):
        """La otra ventana lo borra todo, de lo último a lo primero: cada número queda libre para el siguiente."""
        c = almacen()
        c.eliminar_ejercicios([self.uno, self.dos, self.tres, self.cuatro, self.cinco])
        c.eliminar_seccion(self.taller)
        c.eliminar_seccion(self.guia)
        c.eliminar_proyecto(self.practica)

    def paginas(self):
        """Las tres que pueden quedar abiertas: el proyecto, el cuaderno y una herramienta con su resultado."""
        return {"proyecto": self.pagina(self.url), "cuaderno": self.pagina(),
                "herramienta": self.pagina(f"{ROMANOS}?resolucion={self.suelta}")}

    def identidades(self):
        """Cómo nombra la página a cada pieza."""
        pagina = self.pagina(self.url)
        return {"proyecto": pagina.envio(pagina.boton("Ordenar por número"))[1]["proyecto"][0], "guia": pagina.filas("secciones")[0], "taller": pagina.filas("secciones")[1],
                **{n: pagina.valor("sel", f"E{n}") for n in range(1, 6)}}


def campos_de_piezas(datos):
    """Los campos que nombran ejercicios, proyectos o secciones y de los que depende la acción. Los de fichas y sus
    lugares son de E1; el formulario de Editar envía siempre su lista y su destino, aunque solo se guarde el nombre."""
    referencias = "referencias" in (datos.get("tabla"), str(datos.get("op")).partition(":")[2].partition(":")[0])
    ajenos = {"csrfmiddlewaretoken", "volver", "ids", "ref"} | ({"id", "antes", "despues", "op"} if referencias else set())
    if accion_de(datos) in ("antes", "despues", "eliminar"):
        ajenos |= {"accion", "ejercicio", "destino_nuevo"}  # la barra de selección los envía también al eliminar fichas
    elif datos.get("ejercicio") != ["nuevo"]:
        ajenos |= {"destino_nuevo"}
    if accion_de(datos) == "op":
        ajenos |= {"ubicacion"}
    elif accion_de(datos) == "editar_ejercicio" and datos.get("posicion") == datos.get("posicion_actual"):
        ajenos |= {"lista"}
    return {clave: valor if isinstance(valor, list) else [valor] for clave, valor in datos.items() if clave not in ajenos}


def patron(identidades):
    return re.compile(rf"(?<!\d)(?:{'|'.join(map(re.escape, identidades))})(?!\d)")


def nombra(datos, identidades):
    """Si el envío lleva alguna de esas identidades, sola o dentro de un valor compuesto."""
    return any(patron(identidades).search(str(v)) for valores in campos_de_piezas(datos).values() for v in valores)


def accion_de(datos):
    """Qué pide el envío; «» si es el formulario de la propia herramienta."""
    accion = datos.get("accion", "")
    return "op" if "op" in datos else (accion[-1] if isinstance(accion, list) else accion).partition(":")[0]


class TodoLoQueOfreceLaPaginaTests(ProyectoCompleto):
    """El inventario lo hace la propia página: cada botón, cada destino elegible y cada arrastre."""

    # Lo que puede enviarse sobre una pieza del cuaderno. Una acción nueva aparece en su página y aquí falla
    # si no se comprobó; una que desaparece deja de estar cubierta y también se nota.
    PROYECTO = {"activar", "cerrar", "editar_proyecto", "eliminar_proyecto", "preferir_documento", "crear_ejercicio",
                "crear_ejercicios", "crear_seccion", "ordenar", "lote", "editar_seccion", "eliminar_seccion", "colocar",
                "editar_ejercicio", "eliminar_ejercicios", "op", "anadir"}

    def caducados(self, sustituir, *piezas):
        """Sustituye esas piezas y envía todo lo que las nombraba; devuelve las acciones que llegaron a probarse."""
        paginas, viejas = self.paginas(), [self.identidades()[p] for p in piezas]
        sustituir()
        antes, archivo, acciones, envios = self.estado(), self.archivo.read_bytes(), set(), 0
        for nombre, pagina in paginas.items():
            for rotulo, envio in pagina.envios():
                if not nombra(envio[1], viejas):
                    continue
                acciones.add(accion_de(envio[1]))
                envios += 1
                respuesta, despues = self.enviar(envio), self.estado()
                self.archivo.write_bytes(archivo)
                with self.subTest(pagina=nombre, boton=rotulo, accion=accion_de(envio[1])):
                    self.assertEqual(despues, antes)
                    self.assertContains(respuesta, CADUCADA)
        return acciones, envios

    def test_el_proyecto_entero_recreado_identico(self):
        def sustituir():
            self.desmontar()
            self.montar()

        acciones, envios = self.caducados(sustituir, "proyecto", "guia", "taller", 1, 2, 3, 4, 5)
        self.assertEqual(acciones & self.PROYECTO, self.PROYECTO)
        self.assertGreater(envios, 120)

    def test_solo_la_ultima_seccion(self):
        """El proyecto sigue siendo el mismo: nada acaba «Sin sección» ni en la que heredó el número."""
        def sustituir():
            almacen().eliminar_seccion(self.taller)
            almacen().crear_seccion(self.practica, "Taller")

        acciones, _ = self.caducados(sustituir, "taller")
        self.assertLessEqual({"crear_ejercicio", "crear_ejercicios", "lote", "editar_seccion", "eliminar_seccion", "colocar",
                              "editar_ejercicio", "op", "anadir"}, acciones)

    def test_solo_el_ultimo_ejercicio(self):
        def sustituir():
            almacen().eliminar_ejercicios([self.cinco])
            nuevo = almacen().crear_ejercicio("E5", proyecto=self.practica, seccion=self.taller, numero="5", enunciado="Texto 5")
            almacen().anadir([self.ficha], nuevo)

        acciones, _ = self.caducados(sustituir, 5)
        self.assertLessEqual({"activar", "lote", "editar_ejercicio", "eliminar_ejercicios", "op", "anadir"}, acciones)

    def test_los_lugares_de_un_ejercicio_recreado_con_su_resolucion(self):
        """La referencia nueva repite su número, el del ejercicio y la ficha: solo el ejercicio es otro."""
        almacen().anadir([self.ficha], self.cinco)
        viejo, = [r["lugar"] for r in almacen().referencias() if r["ejercicio"] == self.cinco]
        pagina = self.pagina(self.url)
        almacen().eliminar_ejercicios([self.cinco])
        self.cinco = almacen().crear_ejercicio("E5", proyecto=self.practica, seccion=self.taller, numero="5", enunciado="Texto 5")
        almacen().anadir([self.ficha], self.cinco)
        acciones = set()
        for rotulo, envio in pagina.envios():
            # Eliminar la resolución del cuaderno no depende de dónde estaba: es la misma.
            if accion_de(envio[1]) != "eliminar" and any(viejo in str(valor) for valor in envio[1].values()):
                acciones.add(accion_de(envio[1]))
                with self.subTest(boton=rotulo):
                    self.rechaza(envio)
        self.assertEqual(acciones, {"desvincular", "elegir_mover", "elegir_anadir", "op"})

    def test_control_sin_sustitucion_todos_funcionan(self):
        """Los mismos envíos sobre las piezas vigentes: ninguno se toma por caducado."""
        identidades, original = self.identidades().values(), self.archivo.read_bytes()
        for nombre, pagina in self.paginas().items():
            for rotulo, envio in pagina.envios():
                if nombra(envio[1], identidades):
                    respuesta = self.enviar(envio)
                    with self.subTest(pagina=nombre, boton=rotulo):
                        self.assertEqual(respuesta.status_code, 200)
                        self.assertNotContains(respuesta, "No cambió nada")
                        self.assertNotContains(respuesta, "No se pudo")
                    self.archivo.write_bytes(original)  # el siguiente parte del mismo cuaderno


class DestinoElegidoTests(ProyectoCompleto):
    """Una resolución o un ejercicio llega al destino que decía la página o no se mueve."""

    def test_mover_una_resolucion_desde_el_dialogo(self):
        pagina = self.pagina(self.url)
        dialogo = Pagina(self.enviar(pagina.envio(pagina.boton("Mover a otro ejercicio", "ubicar-"))))
        mover = dialogo.envio(dialogo.boton("Mover aquí"), ejercicio=dialogo.valor("ejercicio", "E5"))
        nuevo = dialogo.envio(dialogo.boton("Mover aquí"), ejercicio="nuevo", nombre_ejercicio="Nuevo",
                              destino_nuevo=next(o["value"] for c in dialogo.campos if c.get("name") == "destino_nuevo"
                                                 for o in c["opciones"] if o["texto"] == "Taller"))
        almacen().eliminar_ejercicios([self.cinco])
        almacen().eliminar_seccion(self.taller)
        taller = almacen().crear_seccion(self.practica, "Taller")
        almacen().crear_ejercicio("E5", proyecto=self.practica, seccion=taller, numero="5", enunciado="Texto 5")
        for nombre, envio in (("existente", mover), ("nuevo en la sección", nuevo)):
            with self.subTest(destino=nombre):
                self.rechaza(envio)

    def test_control_mover_una_resolucion(self):
        pagina = self.pagina(self.url)
        dialogo = Pagina(self.enviar(pagina.envio(pagina.boton("Mover a otro ejercicio", "ubicar-"))))
        self.acepta(dialogo.envio(dialogo.boton("Mover aquí"), ejercicio=dialogo.valor("ejercicio", "E5")), "Moviste la resolución")
        self.assertIn(self.cinco, [r["ejercicio"] for r in almacen().referencias()])

    def test_junto_a_un_vecino_que_cambio_de_seccion(self):
        """Se soltó en «Sin sección», antes del 2; la otra ventana se llevó el 2 a Taller."""
        pagina = self.pagina(self.url)
        envio = next(e for r, e in pagina.arrastres() if r == "↓ en ejercicios")
        almacen().ubicar_ejercicios([self.dos], self.practica, self.taller)
        self.rechaza(envio)

    def test_guardar_el_nombre_no_deshace_el_traslado_de_otra_ventana(self):
        for destino, (proyecto, seccion) in {"sección": (self.practica, self.taller), "proyecto": (self.aparte, None),
                                             "independiente": (None, None)}.items():
            with self.subTest(destino=destino):
                pagina = self.pagina(self.url)
                envio = pagina.envio(pagina.boton("Guardar", f"ejercicio-{self.uno}-editar"), nombre=destino)
                almacen().ubicar_ejercicios([self.uno], proyecto, seccion)
                self.acepta(envio, "Guardaste los cambios del ejercicio")
                uno = next(e for e in almacen().ejercicios() if e["id"] == self.uno)
                self.assertEqual((uno["nombre"], uno["proyecto"], uno["seccion"]), (destino, proyecto, seccion))
                almacen().ubicar_ejercicios([self.uno], self.practica)

    def test_control_trasladar_desde_editar(self):
        for texto, lugar in (("Taller", (self.practica, self.taller)), ("Sin sección", (self.practica, None)), ("Aparte", (self.aparte, None))):
            with self.subTest(destino=texto):
                pagina = self.pagina(self.url)
                editar = pagina.boton("Guardar", f"ejercicio-{self.uno}-editar")
                destino = next(o["value"] for c in pagina.campos if c.get("name") == "ubicacion" and c["dueno"] is editar["dueno"]
                               for o in c["opciones"] if texto in o["texto"])
                self.acepta(pagina.envio(editar, ubicacion=destino), "Guardaste los cambios del ejercicio")
                uno = next(e for e in almacen().ejercicios() if e["id"] == self.uno)
                self.assertEqual((uno["proyecto"], uno["seccion"]), lugar)


class OtraVentanaLoLlevoTests(ProyectoCompleto):
    """El ejercicio es el mismo y sigue vivo, pero otra ventana lo llevó a otro sitio después de cargar la página.

    Lo que depende de la lista en que se mostraba (ordenar, trabajar aquí, eliminar) no se aplica en otra. Lo que vale
    para el ejercicio esté donde esté (su texto, llevarlo a un destino elegido, elegirlo en el selector general), sí.
    """

    def traslados(self):
        """(qué pasó, ejercicio, dónde está ahora) desde cada lista: con sección, sin ella y hacia ninguna."""
        yield "a otro proyecto", self.dos, (self.aparte, None)
        yield "a otra sección del mismo proyecto", self.dos, (self.practica, self.taller)
        yield "a independiente", self.dos, (None, None)
        yield "de una sección a ninguna", self.cuatro, (self.practica, None)
        yield "de una sección a otra", self.cuatro, (self.practica, self.taller)
        yield "de una sección a otro proyecto", self.cuatro, (self.aparte, None)

    def en_cada_traslado(self, comprobar, solo_fuera=False):
        """``comprobar(página vieja, ejercicio, dónde está ahora)``; el siguiente parte del mismo cuaderno."""
        almacen().crear_ejercicio("Vecino", proyecto=self.aparte)
        original = self.archivo.read_bytes()
        for caso, ejercicio, lugar in self.traslados():
            if not solo_fuera or lugar[0] != self.practica:
                with self.subTest(caso=caso):
                    pagina = self.pagina(self.url)
                    almacen().ubicar_ejercicios([ejercicio], *lugar)
                    comprobar(pagina, ejercicio, lugar)
                self.archivo.write_bytes(original)

    def lugar_de(self, ejercicio):
        return next((e["proyecto"], e["seccion"]) for e in almacen().ejercicios() if e["id"] == ejercicio)

    def orden(self, ejercicio):
        """Los ejercicios de la lista en que está, en su orden."""
        lugar = self.lugar_de(ejercicio)
        return [e["id"] for e in almacen().ejercicios() if (e["proyecto"], e["seccion"]) == lugar]

    def test_la_posicion_elegida_en_editar_no_vale_en_otra_lista(self):
        """Ni la posición ni lo demás que traía el formulario: el nombre tampoco se guarda a medias."""
        def comprobar(pagina, ejercicio, _):
            guardar = pagina.boton("Guardar", f"ejercicio-{ejercicio}-editar")
            self.rechaza(pagina.envio(guardar, posicion="1", nombre="Con posición"))
            self.rechaza(pagina.envio(guardar, posicion="1", nombre="Y destino", ubicacion=self.hacia(pagina, guardar, "Aparte")))

        self.en_cada_traslado(comprobar)

    def test_subir_bajar_y_arrastrar_tampoco(self):
        def comprobar(pagina, ejercicio, _):
            self.rechaza(pagina.envio(pagina.mover("Subir", ejercicio)))
            filas = pagina.filas("ejercicios")
            vecino, fila = filas[ejercicio - self.uno - 1:][:2]
            base = pagina.envio(pagina.boton("Bajar", "op"), accion="colocar", tabla="ejercicios", id=fila, lista=pagina.lista_de[fila])[1]
            del base["op"]
            self.rechaza((pagina.url, base | {"antes": vecino, "seccion": pagina.lista_de[fila]}))
            self.rechaza((pagina.url, base | {"seccion": pagina.listas[-1]}))

        self.en_cada_traslado(comprobar)

    def test_sin_decir_de_que_lista_salio(self):
        """Un formulario que no la dice, o que dice otra, no ordena nada aunque el ejercicio no se haya movido."""
        pagina = self.pagina(self.url)
        guardar, subir = pagina.boton("Guardar", f"ejercicio-{self.dos}-editar"), pagina.mover("Subir", self.dos)
        arrastre = next(e for r, e in pagina.arrastres() if r == "↑ en ejercicios")
        for lista in ("", "p::s:", pagina.lista_de[pagina.filas("ejercicios")[2]]):
            for envio in (pagina.envio(guardar, posicion="1", lista=lista), pagina.envio(subir, lista=lista),
                          (arrastre[0], arrastre[1] | {"lista": lista})):
                with self.subTest(lista=lista, accion=accion_de(envio[1])):
                    self.rechaza(envio)

    def test_la_seccion_que_heredo_el_numero_no_es_la_misma_lista(self):
        """El ejercicio vuelve a estar en una sección «Taller» con el mismo número y la misma posición, pero es otra."""
        almacen().ubicar_ejercicios([self.dos], self.practica, self.taller)
        pagina = self.pagina(self.url)
        almacen().eliminar_seccion(self.taller)
        self.assertEqual(almacen().crear_seccion(self.practica, "Taller"), self.taller)
        almacen().ubicar_ejercicios([self.dos, self.cinco], self.practica, self.taller)
        guardar, subir = pagina.boton("Guardar", f"ejercicio-{self.dos}-editar"), pagina.mover("Subir", self.dos)
        self.rechaza(pagina.envio(guardar, posicion="1"))
        self.rechaza(pagina.envio(subir))
        self.acepta(pagina.envio(guardar, nombre="Solo el nombre"), "Guardaste los cambios del ejercicio")

    def test_trabajar_aqui_y_eliminar_desde_un_proyecto_que_ya_no_lo_tiene(self):
        def comprobar(pagina, ejercicio, _):
            self.rechaza(pagina.envio(pagina.boton("Trabajar en", f"activar-{ejercicio}")))
            eliminar = pagina.boton("Eliminar ejercicio", f"ejercicio-{ejercicio}-eliminar")
            self.rechaza(pagina.envio(eliminar))
            self.rechaza(pagina.envio(eliminar, accion="eliminar_ejercicios_confirmado"))
            self.rechaza(pagina.envio(pagina.boton("Quitar del proyecto", f"ejercicio-{ejercicio}-lote")))

        self.en_cada_traslado(comprobar, solo_fuera=True)

    def test_eliminar_un_independiente_que_ya_esta_en_un_proyecto(self):
        suelto = almacen().crear_ejercicio("Suelto")
        pagina = self.pagina()
        eliminar = pagina.boton("Eliminar ejercicio", f"ejercicio-{suelto}-eliminar")
        almacen().ubicar_ejercicios([suelto], self.practica)
        self.rechaza(pagina.envio(eliminar))
        self.rechaza(pagina.envio(eliminar, accion="eliminar_ejercicios_confirmado"))

    def hacia(self, pagina, boton, texto):
        return next(o["value"] for c in pagina.campos if c.get("name") == "ubicacion" and c["dueno"] is boton["dueno"]
                    for o in c["opciones"] if texto in o["texto"])

    def test_control_lo_que_vale_este_donde_este(self):
        def comprobar(pagina, ejercicio, lugar):
            guardar = pagina.boton("Guardar", f"ejercicio-{ejercicio}-editar")
            self.acepta(pagina.envio(guardar, nombre="Renombrado"), "Guardaste los cambios del ejercicio")
            self.assertEqual(self.lugar_de(ejercicio), lugar)  # el nombre, sin deshacer el traslado
            self.acepta(pagina.envio(guardar, ubicacion=self.hacia(pagina, guardar, "Aparte")), "Guardaste los cambios del ejercicio")
            self.assertEqual(self.lugar_de(ejercicio), (self.aparte, None))

        self.en_cada_traslado(comprobar)

    def test_control_el_selector_general_elige_el_ejercicio_este_donde_este(self):
        pagina = self.pagina(ROMANOS)
        almacen().ubicar_ejercicios([self.dos], self.aparte)
        self.enviar(pagina.envio(pagina.boton("Trabajar aquí", "proyecto-activo-form"), ejercicio=pagina.valor("ejercicio", "E2")))
        self.assertEqual(almacen().activo(), (self.aparte, self.dos))

    def test_control_dentro_del_proyecto_basta_con_que_siga_en_el(self):
        pagina, original = self.pagina(self.url), self.archivo.read_bytes()
        for boton, forma, cambios, logro in (("Trabajar en", "activar-{}", {}, "Ahora trabajas"),
                                             ("Eliminar ejercicio", "ejercicio-{}-eliminar", {}, "¿Eliminar"),
                                             ("Eliminar ejercicio", "ejercicio-{}-eliminar", {"accion": "eliminar_ejercicios_confirmado"}, "Eliminaste")):
            with self.subTest(boton=boton, **cambios):
                almacen().ubicar_ejercicios([self.dos], self.practica, self.taller)
                self.acepta(pagina.envio(pagina.boton(boton, forma.format(self.dos)), **cambios), logro)
            self.archivo.write_bytes(original)

    def test_control_ordenar_y_trasladar_con_la_lista_vigente(self):
        pagina, original = self.pagina(self.url), self.archivo.read_bytes()
        guardar = pagina.boton("Guardar", f"ejercicio-{self.dos}-editar")
        almacen().crear_ejercicio("Vecino", proyecto=self.aparte)
        for caso, envio, orden in (
                ("posición", pagina.envio(guardar, posicion="1"), [self.dos, self.uno]),
                ("subir", pagina.envio(pagina.mover("Subir", self.dos)), [self.dos, self.uno]),
                ("bajar", pagina.envio(pagina.mover("Bajar", self.uno)), [self.dos, self.uno]),
                ("traslado y posición", pagina.envio(guardar, posicion="1", ubicacion=self.hacia(pagina, guardar, "Taller")), [self.dos, self.cinco])):
            with self.subTest(caso=caso):
                self.assertNotContains(self.enviar(envio), "No cambió nada")
                self.assertEqual(self.orden(self.dos), orden)
            self.archivo.write_bytes(original)


class OrganizarTests(ProyectoCompleto):
    """Los lotes: casillas y números escritos, desde la vista previa hasta que se aplican."""

    OPERACIONES = ("mover", "independiente", "incluir", "excluir", "eliminar")

    def lote(self, pagina, **cambios):
        aparte = pagina.valor("destino_mover", "Aparte")
        return pagina.envio(pagina.boton("Aplicar", "lote"), **{"destino_mover": aparte} | cambios)

    def previa(self, envio):
        """La vista previa que queda abierta en la ventana vieja, con su botón de aplicar."""
        dialogo = Pagina(self.enviar(envio))
        return dialogo.envio(next(b for b in dialogo.botones if "proyecto-lote" in b["dueno"].get("class", "")
                                  and "proyecto-lote-errores" not in b["dueno"]["class"]))

    def test_una_seleccion_mixta_caducada_no_se_aplica_a_medias(self):
        """El 2 sigue; el 5 se borró y se creó otro igual, o se fue a otro proyecto."""
        def recrear():
            almacen().eliminar_ejercicios([self.cinco])
            self.cinco = almacen().crear_ejercicio("E5", proyecto=self.practica, seccion=self.taller, numero="5", enunciado="Texto 5")

        def llevar():
            almacen().ubicar_ejercicios([self.cinco], self.aparte)

        original = self.archivo.read_bytes()
        for cambio in (recrear, llevar):
            for operacion in self.OPERACIONES:
                self.archivo.write_bytes(original)
                pagina = self.pagina(self.url)
                directo = self.lote(pagina, operacion=operacion, sel=[pagina.valor("sel", "E2"), pagina.valor("sel", "E5")])
                aplicar = self.previa(directo)
                cambio()
                for paso, envio in (("sin confirmar", directo), ("confirmado", (directo[0], directo[1] | {"confirmado": "1"})),
                                    ("vista previa", aplicar)):
                    with self.subTest(cambio=cambio.__name__, operacion=operacion, paso=paso):
                        self.rechaza(envio)

    def test_un_numero_escrito_se_aplica_a_los_ejercicios_que_se_vieron(self):
        """«5» en la vista previa era un ejercicio; al confirmar, el 5 es otro."""
        original, viejo = self.archivo.read_bytes(), self.cinco
        for operacion in self.OPERACIONES:
            self.archivo.write_bytes(original)
            self.cinco = viejo
            aplicar = self.previa(self.lote(self.pagina(self.url), operacion=operacion, numeros="2, 5"))
            almacen().eliminar_ejercicios([self.cinco])
            self.cinco = almacen().crear_ejercicio("E5", proyecto=self.practica, seccion=self.taller, numero="5", enunciado="Texto 5")
            with self.subTest(operacion=operacion):
                self.rechaza(aplicar)

    def test_un_numero_sin_vista_previa_la_pide(self):
        antes, archivo = self.estado(), self.archivo.read_bytes()
        for operacion in self.OPERACIONES:
            self.archivo.write_bytes(archivo)
            respuesta = self.enviar(self.lote(self.pagina(self.url), operacion=operacion, numeros="2, 5", confirmado="1",
                                              confirmado_eliminar="1"))
            with self.subTest(operacion=operacion):
                self.assertContains(respuesta, "lote-titulo")
                self.assertEqual(self.estado(), antes)

    def test_control_la_vista_previa_vigente_se_aplica(self):
        original = self.archivo.read_bytes()
        for operacion, logro in zip(self.OPERACIONES, ("Moviste 2 ejercicios a «Aparte»", "Quitaste 2 ejercicios", "Incluiste 2 ejercicios",
                                                       "Dejaste 2 ejercicios", "Eliminaste 2 ejercicios")):
            for nombre, eleccion in (("números", lambda p: {"numeros": "2, 5"}),
                                     ("casillas", lambda p: {"sel": [p.valor("sel", "E2"), p.valor("sel", "E5")]}),
                                     ("ambos", lambda p: {"numeros": "5", "sel": [p.valor("sel", "E2")]})):
                with self.subTest(operacion=operacion, eleccion=nombre):
                    pagina = self.pagina(self.url)
                    self.acepta(self.previa(self.lote(pagina, operacion=operacion, **eleccion(pagina))), logro)
                self.archivo.write_bytes(original)

    def test_el_destino_del_lote_caduca_entre_la_vista_previa_y_el_cambio(self):
        pagina = self.pagina(self.url)
        for rotulo in ("Taller", "Sección nueva"):
            destino = next(o["value"] for c in pagina.campos if c.get("name") == "destino_mover" for o in c["opciones"]
                           if rotulo in o["texto"] and (rotulo == "Taller" or "Aparte" not in o["texto"]))
            aplicar = self.previa(self.lote(pagina, operacion="mover", numeros="1", destino_mover=destino, nueva_seccion="Nueva"))
            if rotulo == "Taller":
                almacen().eliminar_seccion(self.taller)
                self.taller = almacen().crear_seccion(self.practica, "Taller")
                self.rechaza(aplicar)
            else:
                self.acepta(aplicar, "Moviste 1 ejercicio")


class EnviosSinIdentidadTests(ProyectoCompleto):
    """Un formulario anterior a la identidad solo dice un número: no basta para actuar, aunque la pieza exista."""

    def envios(self, transformar):
        """Los del proyecto vigente con cada identidad escrita de otra manera."""
        numeros = {self.identidades()[c]: str(n) for c, n in (
            ("proyecto", self.practica), ("guia", self.guia), ("taller", self.taller), (1, self.uno), (2, self.dos),
            (3, self.tres), (4, self.cuatro), (5, self.cinco))}

        busca = patron(numeros)
        for pagina in self.paginas().values():
            for rotulo, (url, datos) in pagina.envios():
                if nombra(datos, numeros):
                    yield rotulo, (url, datos | {
                        clave: [busca.sub(lambda m: transformar(m[0], numeros[m[0]]), str(v)) for v in valores]
                        for clave, valores in campos_de_piezas(datos).items()})

    def rechazados(self, transformar):
        antes, archivo, total = self.estado(), self.archivo.read_bytes(), 0
        for rotulo, envio in self.envios(transformar):
            respuesta, despues = self.enviar(envio), self.estado()
            self.archivo.write_bytes(archivo)
            total += 1
            with self.subTest(boton=rotulo, accion=accion_de(envio[1])):
                self.assertEqual(despues, antes)
                self.assertContains(respuesta, CADUCADA)
        self.assertGreater(total, 120)

    def test_solo_con_el_numero(self):
        self.rechazados(lambda identidad, numero: numero)

    def test_con_otra_marca(self):
        self.rechazados(lambda identidad, numero: f"{identidad}x")

    def test_mal_escritas(self):
        pagina, dos = self.pagina(self.url), self.identidades()[2]
        url, datos = pagina.envio(pagina.boton("Eliminar ejercicio", f"ejercicio-{self.dos}-eliminar"))
        numero, _, marca = dos.partition(":")
        uno = self.identidades()[1]
        for valor in ("", ":", f":{marca}", "x:y", f"{'9' * 30}:{marca}", f" {dos}", f"{dos} ", f"0{dos}", f"-{dos}",
                      dos.replace(numero, str(self.uno)) + "0", "٣:" + marca):
            with self.subTest(valor=valor):
                self.rechaza((url, datos | {"accion": "eliminar_ejercicios_confirmado", "sel": [uno, valor]}))


class DosConexionesTests(ProyectoCompleto):
    """La otra ventana llega entre la comprobación y el cambio: espera su turno y su pieza queda como la dejó."""

    def interrumpir(self, metodo, envio, intruso):
        real, ajena, hilos = getattr(Almacen, metodo), Almacen(self.archivo), []

        def pausa(cuaderno, *args, **kwargs):
            if not hilos and cuaderno is not ajena:
                hilos.append(threading.Thread(target=intruso, args=(ajena,)))
                hilos[0].start()
                hilos[0].join(.7)  # sin atomicidad termina aquí; con ella espera a que se confirme lo primero
                self.simultaneo = not hilos[0].is_alive()
            return real(cuaderno, *args, **kwargs)

        with patch.object(Almacen, metodo, pausa):
            respuesta = self.enviar(envio)
            hilos[0].join(10)
        self.assertFalse(hilos[0].is_alive())
        self.assertFalse(self.simultaneo, "la otra ventana escribió entre la comprobación y el cambio")
        self.assertNotContains(respuesta, "No cambió nada")
        self.estado()  # sin claves huérfanas

    def recrear_dos(self, ajena):
        ajena.eliminar_ejercicios([self.dos])
        ajena.crear_ejercicio("Sustituta", proyecto=self.practica, numero="2", enunciado="Suyo")

    def test_ejercicios(self):
        pagina = self.pagina(self.url)
        dos = pagina.valor("sel", "E2")
        lote = pagina.envio(pagina.boton("Aplicar", "lote"), sel=[dos], confirmado="1", confirmado_eliminar="1",
                            destino_mover=pagina.valor("destino_mover", "Aparte"))
        original = self.archivo.read_bytes()
        eliminar = pagina.envio(pagina.boton("Eliminar ejercicio", f"ejercicio-{self.dos}-eliminar"),
                                accion="eliminar_ejercicios_confirmado")
        for metodo, envio in (
                ("eliminar_ejercicios", eliminar),
                ("editar_ejercicio", pagina.envio(pagina.boton("Guardar", f"ejercicio-{self.dos}-editar"), nombre="De la vieja")),
                ("mover", pagina.envio(pagina.mover("Subir", self.dos))),
                ("incluir", pagina.envio(pagina.boton("Bajar", "op"), op=f"incluir:ejercicios:{dos}:0")),
                ("ubicar_ejercicios", (lote[0], lote[1] | {"operacion": "mover"})),
                ("eliminar_ejercicios", (lote[0], lote[1] | {"operacion": "eliminar"})),
                ("activar", pagina.envio(pagina.boton("Trabajar en", f"activar-{self.dos}"))),
                ("colocar", next(e for r, e in pagina.arrastres() if r == "↑ en ejercicios"))):
            with self.subTest(metodo=metodo, accion=envio[1].get("accion", envio[1].get("op"))):
                self.interrumpir(metodo, envio, self.recrear_dos)
                nueva = next(e for e in almacen().ejercicios() if e["nombre"] == "Sustituta")
                self.assertEqual((nueva["proyecto"], nueva["numero"], nueva["enunciado"], nueva["incluir"]), (self.practica, "2", "Suyo", 1))
                self.assertNotEqual(almacen().activo()[1], nueva["id"])
            self.archivo.write_bytes(original)

    def test_proyecto_y_seccion(self):
        def otra_practica(ajena):
            ajena.eliminar_proyecto(self.practica)
            nuevo = ajena.crear_proyecto("Sustituto")
            ajena.crear_ejercicio("Suyo", proyecto=nuevo, seccion=ajena.crear_seccion(nuevo, "Suya"))

        def otro_taller(ajena):
            ajena.eliminar_seccion(self.taller)
            ajena.crear_ejercicio("Suyo", proyecto=self.practica, seccion=ajena.crear_seccion(self.practica, "Suya"))

        pagina, original = self.pagina(self.url), self.archivo.read_bytes()
        proyecto = pagina.envio(pagina.boton("Eliminar proyecto"), accion="eliminar_proyecto_confirmado")
        for metodo, envio, intruso in (
                ("eliminar_proyecto", proyecto, otra_practica),
                ("editar_proyecto", (proyecto[0], proyecto[1] | {"accion": "editar_proyecto", "nombre": "De la vieja"}), otra_practica),
                ("ordenar_por_numero", pagina.envio(pagina.boton("Ordenar por número")), otra_practica),
                ("crear_seccion", (proyecto[0], proyecto[1] | {"accion": "crear_seccion", "nombre": "De la vieja"}), otra_practica),
                ("eliminar_seccion", pagina.envio(pagina.boton("Quitar la sección", f"seccion-{self.taller}")), otro_taller),
                ("editar_seccion", pagina.envio(pagina.boton("Guardar", f"seccion-{self.taller}"), nombre="De la vieja"), otro_taller),
                ("crear_ejercicio", pagina.envio(pagina.boton("Crear ejercicio", ""), nombre="De la vieja",
                                                 seccion=pagina.filas("secciones")[1]), otro_taller)):
            with self.subTest(metodo=metodo):
                self.interrumpir(metodo, envio, intruso)
                suyo = next(e for e in almacen().ejercicios() if e["nombre"] == "Suyo")
                self.assertIn("Suya", [s["titulo"] for s in almacen().secciones(suyo["proyecto"]) if s["id"] == suyo["seccion"]])
                propios = [e["nombre"] for e in almacen().ejercicios() if e["seccion"] == suyo["seccion"]]
                self.assertEqual(propios, ["Suyo"])
            self.archivo.write_bytes(original)

    def test_anadir_a_un_destino(self):
        def otro_cinco(ajena):
            ajena.eliminar_ejercicios([self.cinco])
            ajena.crear_ejercicio("Sustituta", proyecto=self.practica, seccion=self.taller, numero="5")

        pagina = self.pagina()
        anadir = pagina.envio(pagina.boton("Añadir", "cuaderno-seleccion"), ids=[pagina.valor("ids")],
                              ejercicio=pagina.valor("ejercicio", "E5"))
        self.interrumpir("anadir", anadir, otro_cinco)
        sustituta = next(e["id"] for e in almacen().ejercicios() if e["nombre"] == "Sustituta")
        self.assertNotIn(sustituta, [r["ejercicio"] for r in almacen().referencias()])


class InstanciaTests(CuadernoTemporal, SimpleTestCase):
    """Dos altas nunca tienen la misma identidad, aunque coincidan en número, contenido, reloj y azar."""

    def setUp(self):
        super().setUp()
        parar(self)
        self.enterContext(patch.object(uuid, "uuid4", return_value=uuid.UUID(int=7)))
        self.proyecto = almacen().crear_proyecto("Práctica")

    def altas(self):
        """tabla: (alta, baja) por cada camino que crea una pieza."""
        c = almacen()
        ultimo = lambda: max(e["id"] for e in c.ejercicios(self.proyecto))
        eliminar = lambda numero: c.eliminar_ejercicios([numero])
        return (("proyectos", lambda: c.crear_proyecto("P"), c.eliminar_proyecto),
                ("secciones", lambda: c.crear_seccion(self.proyecto, "S"), c.eliminar_seccion),
                ("ejercicios", lambda: c.crear_ejercicio("E"), eliminar),
                ("ejercicios", lambda: c.crear_ejercicios(self.proyecto, ["1"]) and ultimo(), eliminar))

    def v0220(self, tabla):
        """El alta tal como la escribe v0.22.0 en este mismo archivo: SQLite da el número siguiente al mayor."""
        orden, valores = {
            "proyectos": ("INSERT INTO proyectos (nombre, objetivo, creado) VALUES (?, ?, ?)", ("P", None, SEGUNDO)),
            "secciones": ("INSERT INTO secciones (proyecto, titulo, posicion) VALUES (?, ?, ?)", (self.proyecto, "S", 1)),
            "ejercicios": ("INSERT INTO ejercicios (nombre, proyecto, seccion, numero, enunciado, posicion, creado)"
                           " VALUES (?, ?, ?, ?, ?, ?, ?)", ("E", None, None, None, None, 1, SEGUNDO))}[tabla]
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            return db.execute(orden, valores).lastrowid

    def test_ninguna_se_repite(self):
        for i, (tabla, alta, baja) in enumerate(self.altas()):
            vistas = []
            for _ in range(5):
                numero = alta()
                vistas.append(almacen().identidad(tabla, numero))
                baja(numero)
                self.reiniciar()  # otro proceso, sin nada en memoria
            with self.subTest(tabla=tabla, camino=i):
                self.assertEqual(len(set(vistas)), 5)

    def test_tampoco_si_v0220_escribe_en_el_mismo_archivo(self):
        for tabla, alta, baja in self.altas()[:3]:
            for nombre, orden in {"nueva y luego v0.22.0": (alta, lambda t=tabla: self.v0220(t)),
                                  "v0.22.0 y luego nueva": (lambda t=tabla: self.v0220(t), alta),
                                  "v0.22.0 las dos veces": (lambda t=tabla: self.v0220(t),) * 2}.items():
                vistas = []
                for crear in orden:
                    numero = crear()
                    vistas.append(almacen().identidad(tabla, numero))
                    baja(numero)
                with self.subTest(tabla=tabla, orden=nombre):
                    self.assertEqual(len(set(vistas)), 2)

    def test_es_estable_en_la_vida_de_la_pieza(self):
        c = almacen()
        otro, seccion = c.crear_proyecto("Otro"), c.crear_seccion(self.proyecto, "S")
        uno, dos = (c.crear_ejercicio(n, proyecto=self.proyecto) for n in "AB")
        antes = [c.identidad(t, n) for t, n in (("proyectos", otro), ("secciones", seccion), ("ejercicios", uno))]
        c.editar_ejercicio(uno, nombre="C", numero="9", enunciado="z")
        c.mover("ejercicios", uno, 1)
        c.colocar("ejercicios", uno, antes=dos)
        c.ubicar_ejercicios([uno], self.proyecto, seccion)
        c.ubicar_ejercicios([uno], otro)
        c.incluir("ejercicios", [uno], 0)
        c.editar_seccion(seccion, "T")
        c.editar_proyecto(otro, "Q", 4)
        c.activar(otro, uno)
        c.cerrar(otro)
        self.reiniciar()
        self.assertEqual([almacen().identidad(t, n) for t, n in (("proyectos", otro), ("secciones", seccion), ("ejercicios", uno))], antes)

    def test_un_cuaderno_que_v0220_sigue_usando(self):
        proyecto, ejercicio = self.v0220("proyectos"), self.v0220("ejercicios")
        almacen().editar_ejercicio(ejercicio, nombre="Editado", numero=None, enunciado=None)
        self.assertGreater(self.v0220("proyectos"), proyecto)
        pagina = Client().get(CUADERNO)
        self.assertContains(pagina, "Editado")
        with closing(sqlite3.connect(self.archivo)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 3)  # otra cifra y v0.22.0 no lo abriría


class NumerosGrandesTests(DestinosBase):
    """2^53 y 2^53 + 1 son el mismo número en JavaScript, y 2^63 - 1 es el último de SQLite: nada los convierte."""

    def test_cada_accion_alcanza_a_la_suya(self):
        for base in (2 ** 53 - 1, 2 ** 53, 2 ** 63 - 3):
            uno, dos, tres = base, base + 1, base + 2
            with self.subTest(numero=base):
                self.archivo.unlink(missing_ok=True)
                self.reiniciar()
                almacen().proyectos()
                with closing(sqlite3.connect(self.archivo)) as db, db:
                    db.execute("INSERT INTO proyectos (id, nombre, creado) VALUES (?, 'Grande', ?)", (tres, SEGUNDO))
                    db.execute("INSERT INTO secciones (id, proyecto, titulo) VALUES (?, ?, 'Sección')", (tres, tres))
                    db.executemany("INSERT INTO ejercicios (id, nombre, numero, proyecto, posicion, creado) VALUES (?, ?, ?, ?, ?, ?)",
                                   [(n, f"E{i}", str(i), tres, i, SEGUNDO) for i, n in enumerate((uno, dos, tres), 1)])
                url = f"/resoluciones/proyectos/{tres}/"
                pagina = self.pagina(url)
                elegidos = self.vieja.get(f"{url}seleccion/?numeros=2").json()["ids"]
                self.assertEqual(elegidos, [pagina.valor("sel", "E2")])  # el JSON y la casilla dicen lo mismo, como texto
                self.enviar(pagina.envio(pagina.boton("Guardar", f"ejercicio-{dos}-editar"), nombre="Dos"))
                self.enviar(next(e for r, e in pagina.arrastres() if r == "↑ en ejercicios"))
                destino = next(o["value"] for c in pagina.campos if c.get("name") == "destino_mover" for o in c["opciones"] if o["texto"] == "Sección")
                self.enviar(pagina.envio(pagina.boton("Aplicar", "lote"), sel=elegidos, confirmado="1", destino_mover=destino))
                self.assertEqual([(e["id"], e["nombre"], e["seccion"]) for e in sorted(almacen().ejercicios(tres), key=lambda e: e["id"])],
                                 [(uno, "E1", None), (dos, "Dos", tres), (tres, "E3", None)])

    def test_uno_que_no_cabe_no_rompe_nada(self):
        almacen().crear_ejercicio("E")
        pagina = self.pagina()
        eliminar = pagina.envio(pagina.boton("Eliminar ejercicio"))
        for numero in (2 ** 63, 10 ** 19, 10 ** 40):
            with self.subTest(numero=numero):
                self.rechaza((eliminar[0], eliminar[1] | {"sel": f"{numero}:{SEGUNDO}"}))

"""Tabla de frecuencias en la web: escribir = importar, CSV, cuaderno, interpretación y PDF. Datos inventados."""

import json
import re
from fractions import Fraction
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase

from frontend.web.calculadora import catalogo
from frontend.web.calculadora.exportacion import fuente, modelo, motor
from frontend.web.calculadora.resoluciones.almacen import AlmacenNoDisponible, almacen
from frontend.web.calculadora.servicios_estadistica import (
    MAX_COLUMNAS, MAX_CSV_KB, MAX_DISTINTOS, MAX_OBSERVACIONES, CsvAmbiguo, CsvInvalido, celdas_de, columna_de, decodificar_csv,
    leer_csv, rotulo_numero, texto_de)
from tests.test_exportacion import CON_MOTOR, componer, opciones
from tests.test_resoluciones import CuadernoTemporal, principal
from tests.test_vectores_web import setUpModule, tearDownModule  # noqa: F401 (respuestas con `context`)

RUTA = "/estadistica/frecuencias/"
MOTOR = "frontend.web.calculadora.servicios_estadistica.tabla_frecuencias"
TRANSPORTE = ["Autobús", "A pie", "", "Autobús", "Bicicleta, propia", "Autobús", "A pie", ""]


def datos(celdas=TRANSPORTE, tipo="nominal", variable="Transporte", **otros):
    return {"variable": variable, "tipo": tipo, "datos": texto_de(celdas), "decimal": "punto", "accion": "calcular", **otros}


def archivo(contenido, nombre="datos.csv"):
    return SimpleUploadedFile(nombre, contenido if isinstance(contenido, bytes) else contenido.encode("utf-8"))


def errores(respuesta):
    return {campo: " ".join(lista) for campo, lista in respuesta.context["form"].errors.items()}


class HojaTests(CuadernoTemporal, SimpleTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Client()

    def calcular(self, *args, **otros):
        return self.cliente.post(RUTA, datos(*args, **otros))

    def importar(self, contenido, columna="0", **campos):
        """Los mismos dos envíos que hace la página: previsualizar el archivo y usar una columna."""
        previa = self.cliente.post(RUTA, {"accion": "previsualizar", "archivo": archivo(contenido), **campos})
        self.assertEqual(previa.context["csv"]["error"], "")
        texto = previa.context["lector"]["csv"].value()
        return self.cliente.post(RUTA, {"accion": "usar", "csv": texto, "columna": columna, **campos})


class EquivalenciaTests(HojaTests):
    def test_escribir_o_importar_los_mismos_datos_da_la_misma_tabla_y_la_misma_resolucion(self):
        escrita = self.calcular()
        resultado = escrita.context["resultado"]
        self.assertEqual([(f["rotulo"], f["absoluta"], f["relativa"], f["porcentaje"]) for f in resultado["filas"]], [
            ("Autobús", 3, Fraction(1, 2), "50.00"), ("A pie", 2, Fraction(1, 3), "33.33"),
            ("Bicicleta, propia", 1, Fraction(1, 6), "16.67")])
        self.assertEqual((resultado["validos"], resultado["ausentes"], resultado["total"]), (6, 2, 8))
        filas = [("7", celda) for celda in TRANSPORTE]
        archivos = {
            "coma": 'id,Transporte\r\n' + "".join(f'{a},"{b}"\r\n' for a, b in filas),
            "punto y coma": "id;Transporte\n" + "".join(f"{a};{b}\n" for a, b in filas),
            "tabulador en UTF-16": ("id\tTransporte\n" + "".join(f"{a}\t{b}\n" for a, b in filas)).encode("utf-16"),
            "UTF-8 con BOM": ("id;Transporte\n" + "".join(f"{a};{b}\n" for a, b in filas)).encode("utf-8-sig"),
            "Windows-1252": ("id;Transporte\n" + "".join(f"{a};{b}\n" for a, b in filas)).encode("cp1252"),
        }
        for nombre, contenido in archivos.items():
            with self.subTest(archivo=nombre):
                usada = self.importar(contenido, columna="1")
                formulario = usada.context["form"]
                self.assertEqual(formulario["datos"].value(), texto_de(TRANSPORTE))
                self.assertEqual(formulario["variable"].value(), "Transporte")
                importada = self.cliente.post(RUTA, {
                    "variable": formulario["variable"].value(), "datos": formulario["datos"].value().replace("\n", "\r\n"),
                    "tipo": "nominal", "decimal": "punto", "accion": "calcular", "csv": usada.context["lector"]["csv"].value()})
                self.assertEqual(importada.context["resultado"], resultado)
                aviso = importada.context["resolucion_cuaderno"]
                self.assertEqual((aviso["estado"], aviso["id"]), ("existente", escrita.context["resolucion_cuaderno"]["id"]))
        self.assertEqual(len(almacen().listar()), 1)

    def test_una_columna_con_blancos_se_lee_igual_que_escrita(self):
        for celdas in (["a", "", "b"], ["a", "b", ""], ["", "a", "", ""]):
            with self.subTest(celdas=celdas):
                self.assertEqual(celdas_de(texto_de(celdas)), celdas)
                self.assertEqual(self.importar("V\n" + texto_de(celdas)).context["form"]["datos"].value(), texto_de(celdas))

    def test_pegar_desde_una_hoja_de_calculo_con_saltos_de_windows(self):
        self.assertEqual(self.calcular(datos="a\r\nb\r\n\r\na").context["resultado"]["ausentes"], 1)

    def test_un_archivo_recien_elegido_se_revisa_antes_de_contar(self):
        respuesta = self.cliente.post(RUTA, datos() | {"archivo": archivo("X;Y\na;b\n")})
        self.assertIsNone(respuesta.context["resultado"])
        self.assertEqual(respuesta.context["form"]["datos"].value(), texto_de(TRANSPORTE))
        self.assertEqual([c["rotulo"] for c in respuesta.context["csv"]["lectura"]["columnas"]], ["X", "Y"])
        self.assertEqual(almacen().listar(), [])

    def test_usar_otra_columna_cambia_el_nombre_importado_pero_no_el_escrito(self):
        base = {"accion": "usar", "csv": "X;Y\na;b\n", "columna": "1"}
        for escrito, esperado in (("", "Y"), ("X", "Y"), ("Mi variable", "Mi variable")):
            with self.subTest(escrito=escrito):
                self.assertEqual(self.cliente.post(RUTA, base | {"variable": escrito}).context["form"]["variable"].value(), esperado)


class CsvTests(SimpleTestCase):
    def columnas(self, texto, *args, **opciones):
        return [c["celdas"] for c in leer_csv(texto, *args, **opciones)["columnas"]]

    def test_separador_sin_dudas_se_detecta_y_se_dice(self):
        for texto, separador, columnas in (
            ("a;b\n1,5;2\n", "punto y coma", [["1,5"], ["2"]]),
            ("a,b\nx,y\n", "coma", [["x"], ["y"]]),
            ("a\tb\n1,5\t2\n", "tabulador", [["1,5"], ["2"]]),
            ("nota\n7\n8\n", "ninguno (una sola columna)", [["7", "8"]]),
            ("nota\n7,5\n8,25\n", "ninguno (una sola columna)", [["7,5", "8,25"]]),
            ('nota\n"sí, claro"\nno\n', "ninguno (una sola columna)", [["sí, claro", "no"]]),
        ):
            with self.subTest(texto=texto):
                lectura = leer_csv(texto)
                self.assertEqual((lectura["separador"], lectura["detectado"]), (separador, True))
                self.assertEqual([c["celdas"] for c in lectura["columnas"]], columnas)

    def test_lo_ambiguo_se_pregunta(self):
        for texto in ("7,5\n8,2\n", "1,5;2,5\n3,5;4,5\n"):
            with self.subTest(texto=texto), self.assertRaisesRegex(CsvAmbiguo, "más de una forma"):
                leer_csv(texto, con_encabezado=False)
        self.assertEqual(self.columnas("7,5\n8,2\n", "", con_encabezado=False), [["7,5", "8,2"]])
        self.assertEqual(self.columnas("7,5\n8,2\n", ",", con_encabezado=False), [["7", "8"], ["5", "2"]])
        self.assertEqual(self.columnas("1,5;2,5\n3,5;4,5\n", ";", con_encabezado=False), [["1,5", "3,5"], ["2,5", "4,5"]])

    def test_errores_que_dicen_que_corregir(self):
        for texto, separador, mensaje in (
            ("a;b\n1;2\n3\n", None, "la línea 1 tiene 2 campos y la línea 3 tiene 1"),
            ("a;b\n1;2;3\n", ";", "la línea 2 tiene 3"),
            ('a;b\n"1;2\n', ";", "comillas a partir de la línea 2"),
            ('a;b\n"1"x;2\n', ";", "comillas a partir de la línea 2"),
            ("comentario\nsí, claro\nno\n", None, "Una sola columna"),
            ("solo\n", None, "Solo hay una fila"),
            (";".join("c" * (MAX_COLUMNAS + 1)) + "\n", ";", "61 columnas"),
            ("a\n" + "1\n" * (MAX_OBSERVACIONES + 1), None, "5001 filas"),
        ):
            with self.subTest(mensaje=mensaje), self.assertRaisesRegex(CsvInvalido, mensaje):
                leer_csv(texto, separador)

    def test_encabezados_repetidos_o_vacios_y_filas_vacias(self):
        lectura = leer_csv("a;a;\n1;2;3\n\n;;\n")
        self.assertEqual([c["rotulo"] for c in lectura["columnas"]], ["a (columna 1)", "a (columna 2)", "Columna 3"])
        self.assertEqual((lectura["omitidas"], lectura["total"], lectura["columnas"][0]["blancos"]), (1, 2, 1))

    def test_archivos_que_no_son_un_csv_legible(self):
        for contenido, mensaje in ((b"", "vacío"), (b" \n", "vacío"), (b"PK\x03\x04...", "libro de cálculo"), (b"a\x00b", "no es texto"),
                                   (b"a" * (MAX_CSV_KB * 1024 + 1), "supera")):
            with self.subTest(mensaje=mensaje), self.assertRaisesRegex(CsvInvalido, mensaje):
                decodificar_csv(contenido)
        self.assertEqual(decodificar_csv("año".encode("utf-8")), ("año", ""))
        texto, aviso = decodificar_csv("año".encode("cp1252"))
        self.assertEqual(texto, "año")
        self.assertIn("Windows-1252", aviso)

    def test_un_salto_dentro_de_la_celda_elegida_no_se_parte_en_dos(self):
        lectura = leer_csv('a;b\n"uno\ndos";1\n')
        with self.assertRaisesRegex(CsvInvalido, "salto de línea"):
            columna_de(lectura, 0)
        self.assertEqual(columna_de(lectura, 1)["celdas"], ["1"])

    def test_los_errores_llegan_a_la_pagina_sin_perder_lo_escrito(self):
        for campos in ({"accion": "previsualizar"}, {"accion": "previsualizar", "archivo": archivo("a;b\n1\n")},
                       {"accion": "usar", "csv": "a;b\n1;2\n"}, {"accion": "usar", "csv": "a;b\n1;2\n", "columna": "9"},
                       {"accion": "previsualizar", "csv": "a;b\n1;2\n", "separador": "otro"}):
            with self.subTest(campos=campos):
                respuesta = self.client.post(RUTA, {"datos": "uno\n", "variable": "V"} | campos)
                self.assertTrue(respuesta.context["csv"]["error"])
                self.assertContains(respuesta, 'class="alert error" role="alert"')
                self.assertContains(respuesta, "data-respuesta-errores")
                self.assertEqual(respuesta.context["form"]["datos"].value(), "uno\n")
                self.assertRegex(respuesta.content.decode(), r'id="importar" open')


class EntradaTests(HojaTests):
    def test_ordinal_pide_el_orden_y_lo_respeta(self):
        celdas = ["Alto", "Bajo", "Alto"]
        pide = self.calcular(celdas, "ordinal")
        self.assertIn("«Alto», «Bajo»", errores(pide)["escala"])
        self.assertIn("«Alto»", errores(self.calcular(celdas, "ordinal", escala="Bajo\nMedio"))["escala"])
        self.assertIn("repetidas", errores(self.calcular(celdas, "ordinal", escala="Bajo\nAlto\nBajo"))["escala"])
        r = self.calcular(celdas, "ordinal", escala="Bajo\n\nMedio\nAlto").context["resultado"]
        self.assertEqual([(f["rotulo"], f["absoluta_acumulada"], f["relativa_acumulada"]) for f in r["filas"]],
                         [("Bajo", 1, Fraction(1, 3)), ("Alto", 3, 1)])
        self.assertEqual(r["sin_observaciones"], ["Medio"])

    def test_el_tipo_no_se_supone(self):
        respuesta = self.calcular(tipo="")
        self.assertIn("tipo", errores(respuesta))
        self.assertIsNone(respuesta.context["resultado"])

    def test_el_separador_decimal_declarado_manda(self):
        self.assertIn("lleva coma", errores(self.calcular(["1", "2,5"], "numerico"))["datos"])
        self.assertIn("lleva punto", errores(self.calcular(["2.5"], "numerico", decimal="coma"))["datos"])
        self.assertIn("más de una coma", errores(self.calcular(["1,234,5"], "numerico", decimal="coma"))["datos"])
        self.assertIn("Observación 2", errores(self.calcular(["1", "abc"], "numerico"))["datos"])
        con_coma = self.calcular(["2,5", "10", "2,50"], "numerico", decimal="coma").context["resultado"]
        self.assertEqual([(f["rotulo"], f["absoluta"], f["valor"]) for f in con_coma["filas"]], [("2.5", 2, Fraction(5, 2)), ("10", 1, 10)])
        # Como texto, los números conservan su escritura: un código postal no pierde su cero.
        self.assertEqual([f["rotulo"] for f in self.calcular(["01", "1", "2,5"]).context["resultado"]["filas"]], ["01", "1", "2,5"])

    def test_limites_y_entradas_que_no_se_pueden_contar(self):
        for celdas, campo, mensaje in (
            (["a\tb"], "datos", "más de una columna"), (["x" * 81], "datos", "81 caracteres"), (["a\x07"], "datos", "control"),
            (["a"] * (MAX_OBSERVACIONES + 1), "datos", "5001 observaciones"), (["", ""], "datos", "en blanco"), ([], "datos", "al menos una"),
            ([str(i) for i in range(MAX_DISTINTOS + 1)], "datos", "61 valores distintos"),
        ):
            with self.subTest(mensaje=mensaje):
                self.assertIn(mensaje, errores(self.calcular(celdas))[campo])
        self.assertEqual(self.calcular(["a"] * MAX_OBSERVACIONES).context["resultado"]["total"], MAX_OBSERVACIONES)
        self.assertIn("variable", errores(self.calcular(variable=" ")))

    def test_el_texto_de_la_persona_se_escapa(self):
        html = self.calcular(["<script>x</script>", '"&'], variable="<b>V</b>", definicion="<i>d</i>").content.decode()
        for crudo in ("<script>x", "<b>V", "<i>d"):
            self.assertNotIn(crudo, html)

    def test_rotulos_numericos_exactos(self):
        for valor, texto in ((Fraction(5, 2), "2.5"), (Fraction(-1, 3), "−1/3"), (-4, "−4"), (Fraction(1, 80), "0.0125")):
            self.assertEqual(rotulo_numero(valor), texto)

    def test_la_grafica_y_la_tabla_dicen_lo_mismo(self):
        html = self.calcular().content.decode()
        barras = re.findall(r'style="--f: (\d+)"></span><span class="estadistica-valor">(\d+) <small>\(([\d.]+) %', html)
        self.assertEqual(barras, [("3", "3", "50.00"), ("2", "2", "33.33"), ("1", "1", "16.67")])
        self.assertIn('style="--maximo: 3"', html)
        self.assertRegex(html, r'role="img" aria-label="Gráfica de barras de Transporte con 3 valores\. La barra más larga es la de Autobús, con 3 de 6\.')
        self.assertIn("2 en blanco, que no entran en los porcentajes", html)


class CuadernoTests(HojaTests):
    def guardada(self, **otros):
        respuesta = self.calcular(csv="id;Transporte\nSECRETO;Autobús\n", **otros)
        return respuesta, respuesta.context["resolucion_cuaderno"]["id"]

    def test_se_archivan_fracciones_exactas_los_blancos_y_nada_mas_del_csv(self):
        _, identificador = self.guardada()
        ficha, texto = almacen().obtener(identificador)
        doc = json.loads(texto)
        self.assertEqual(ficha["nombre"], "Tabla de frecuencias · Transporte")
        self.assertEqual(doc["entrada"]["datos"], TRANSPORTE)
        self.assertEqual(set(doc["entrada"]), {"variable", "definicion", "datos", "tipo", "escala", "decimal"})
        self.assertNotIn("SECRETO", texto)
        self.assertEqual([f["relativa"] for f in doc["resultado"]["resultado"]["filas"]],
                         [{"$fraccion": "1/2"}, {"$fraccion": "1/3"}, {"$fraccion": "1/6"}])

    def test_reabrir_no_recalcula(self):
        original, identificador = self.guardada()
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            reabierta = self.cliente.get(f"{RUTA}?resolucion={identificador}")
        self.assertEqual(reabierta.context["resultado"], original.context["resultado"])
        self.assertEqual(principal(reabierta.content.decode()).split('id="resultado"')[1],
                         principal(original.content.decode()).split('id="resultado"')[1])
        self.assertEqual(reabierta.context["form"]["datos"].value(), texto_de(TRANSPORTE))
        self.assertFalse(reabierta.context["form"].errors)

    def test_la_interpretacion_vive_en_la_misma_resolucion(self):
        _, identificador = self.guardada()
        antes = json.loads(almacen().obtener(identificador)[1])
        envio = {"accion": "interpretar", "resolucion": identificador, "interpretacion": "Domina el autobús.\r\n<b>n = 6</b>"}
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            respuesta = self.cliente.post(RUTA, envio)
            self.assertRedirects(respuesta, f"{RUTA}?resolucion={identificador}&interpretada=1#interpretacion", fetch_redirect_response=False)
            pagina = self.cliente.get(respuesta["Location"])
        self.assertContains(pagina, "Domina el autobús.\n&lt;b&gt;n = 6&lt;/b&gt;")
        self.assertContains(pagina, "Interpretación guardada")
        despues = json.loads(almacen().obtener(identificador)[1])
        self.assertEqual(despues["resultado"].pop("interpretacion"), "Domina el autobús.\n<b>n = 6</b>")
        self.assertEqual(antes["resultado"].pop("interpretacion"), "")
        self.assertEqual(antes, despues)
        # Volver a contar lo mismo encuentra la misma resolución con su texto: ni se duplica ni se borra.
        repetida, otro = self.guardada()
        self.assertEqual(otro, identificador)
        self.assertContains(repetida, "Domina el autobús.")

    def test_el_camino_al_pdf(self):
        _, identificador = self.guardada()
        respuesta = self.cliente.post(RUTA, {"accion": "interpretar", "resolucion": identificador, "interpretacion": "T", "seguir": "pdf"})
        self.assertRedirects(respuesta, f"/resoluciones/exportar/?resolucion={identificador}")

    def test_si_la_interpretacion_no_se_guarda_el_texto_no_se_pierde(self):
        _, identificador = self.guardada()
        ajena = self.cliente.post("/romanos/conversion/", {"direccion": "decimal_a_romano", "numero": "4"}).context["resolucion_cuaderno"]["id"]
        for resolucion, texto in (("", "mío"), ("9" * 30, "mío"), ("99999", "mío"), (ajena, "mío"), (identificador, "m" * 4001)):
            with self.subTest(resolucion=resolucion):
                respuesta = self.cliente.post(RUTA, {"accion": "interpretar", "resolucion": resolucion, "interpretacion": texto})
                self.assertContains(respuesta, texto)
                self.assertContains(respuesta, 'role="alert"')
        with patch("frontend.web.calculadora.views_estadistica.almacen", side_effect=AlmacenNoDisponible("bloqueado")):
            respuesta = self.cliente.post(RUTA, {"accion": "interpretar", "resolucion": identificador, "interpretacion": "mío"})
        self.assertContains(respuesta, "mío")
        self.assertEqual(json.loads(almacen().obtener(identificador)[1])["resultado"]["interpretacion"], "")

    def test_sin_cuaderno_se_ve_la_tabla_y_se_explica(self):
        with patch("frontend.web.calculadora.resoluciones.servicio.almacen", side_effect=AlmacenNoDisponible("bloqueado")):
            respuesta = self.calcular()
        self.assertContains(respuesta, "no llegó al cuaderno")
        self.assertNotContains(respuesta, "data-interpretacion")

    def test_los_formularios_llevan_su_token(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.get(RUTA)
        token = cliente.cookies["csrftoken"].value
        html = cliente.post(RUTA, datos() | {"csrfmiddlewaretoken": token}).content.decode()
        for formulario in re.findall(r'<form[^>]*action="/estadistica.*?</form>', html, re.S):
            self.assertRegex(formulario, r'name="csrfmiddlewaretoken" value="\w+"')


class PdfTests(HojaTests):
    def bloques(self, identificador, nivel="completo"):
        return modelo.documento(fuente.resolucion(identificador), opciones(nivel=nivel))

    def resolver(self, **otros):
        return self.calcular(["Bajo", "Alto", "", "Alto"], "ordinal", escala="Bajo\nMedio\nAlto", variable="Nivel",
                             definicion="Nivel declarado", **otros).context["resolucion_cuaderno"]["id"]

    def test_el_documento_lleva_la_variable_la_tabla_la_grafica_y_el_texto_de_la_persona(self):
        identificador = self.resolver()
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            sin_texto = self.bloques(identificador)
            self.assertTrue(any("no tiene interpretación" in a for a in sin_texto["avisos"]))
            almacen().editar_resultado(identificador, "tabla-frecuencias", {"interpretacion": "Primero.\n\nSegundo."})
            doc = self.bloques(identificador)
        self.assertEqual(doc["avisos"], [])
        textos = json.dumps(doc["bloques"], ensure_ascii=False)
        for esperado in ("Definición: Nivel declarado", "Bajo < Medio < Alto", "Bajo; Alto; (en blanco); Alto", "n = 3 válidas de 4",
                         "66.67 %", "Sin observaciones: Medio", "Primero.", "Segundo."):
            with self.subTest(esperado=esperado):
                self.assertIn(esperado, textos)
        svg, = doc["recursos"].values()
        anchos = [float(x) for x in re.findall(r'<rect [^>]*width="([\d.]+)"', svg)]
        self.assertAlmostEqual(anchos[1], 2 * anchos[0], places=1)
        respuestas = self.bloques(identificador, "respuestas")
        self.assertEqual(respuestas["recursos"], {})
        self.assertNotIn("(en blanco)", json.dumps(respuestas["bloques"], ensure_ascii=False))

    @CON_MOTOR
    def test_se_compone_sin_desbordes(self):
        identificador = self.resolver()
        almacen().editar_resultado(identificador, "tabla-frecuencias", {"interpretacion": '#panic("x") $y$ ' + "u" * 300})
        for diseno in ("editorial", "compacto"):
            with self.subTest(diseno=diseno):
                carpeta = self.carpeta / diseno
                _, pdf = componer(fuente.resolucion(identificador), carpeta, diseno=diseno)
                self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])
                self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))


class NavegacionTests(SimpleTestCase):
    def test_se_llega_desde_otros_el_area_y_el_buscador(self):
        self.assertTrue(catalogo.ESTADISTICA.disponible)
        self.assertNotIn(catalogo.ESTADISTICA, catalogo.AREAS_PRINCIPALES)
        self.assertContains(self.client.get("/"), 'href="/areas/estadistica/"')
        self.assertContains(self.client.get("/areas/estadistica/"), f'href="{RUTA}"')
        for consulta in ("encuesta", "frecuencias", "csv", "estadistica"):
            with self.subTest(consulta=consulta):
                self.assertIn(catalogo.TABLA_FRECUENCIAS, catalogo.buscar_herramientas(consulta))

    def test_los_ejemplos_se_pueden_calcular(self):
        from frontend.web.calculadora.views_estadistica import EJEMPLOS
        for clave, (_, campos) in EJEMPLOS.items():
            with self.subTest(ejemplo=clave):
                formulario = self.client.get(f"{RUTA}?ejemplo={clave}").context["form"]
                self.assertEqual({c: formulario[c].value() for c in campos}, campos)


class AparienciaTests(HojaTests):
    """Los colores son presentación: se guardan con la tabla sin tocar lo contado."""

    def guardada(self, **otros):
        respuesta = self.calcular(**otros)
        return respuesta, respuesta.context["resolucion_cuaderno"]["id"]

    def enviar(self, identificador, **campos):
        """Lo que envía el formulario de colores tal como se pintó, con lo que la persona cambió."""
        base = {"accion": "interpretar", "resolucion": identificador, "aplicar": "1", "modo": "unico", "paleta": "pygebra",
                "antes_paleta": "pygebra", "color_unico": "#1a6560", "antes_unico": "#1a6560", "propio_unico": ""}
        for i in range(3):
            base |= {f"color_{i}": "#1a6560", f"antes_{i}": "#1a6560", f"propio_{i}": ""}
        return self.cliente.post(RUTA, base | campos, headers={"x-requested-with": "fetch"})

    def doc(self, identificador):
        return json.loads(almacen().obtener(identificador)[1])

    def pintados(self, identificador):
        html = self.cliente.get(f"{RUTA}?resolucion={identificador}").content.decode()
        return re.findall(r'style="--f: \d+(?:; --color-barra: (#\w+))?"', html)

    def test_se_guardan_sin_tocar_el_resultado_ni_la_huella_y_se_reabren_sin_recalcular(self):
        _, identificador = self.guardada()
        antes = self.doc(identificador)
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            self.assertEqual(self.enviar(identificador, modo="categorias", paleta="accesible", color_1="#ff0000").status_code, 204)
            self.assertEqual(self.pintados(identificador), ["#0072b2", "#ff0000", "#009e73"])
        despues = self.doc(identificador)
        self.assertEqual(despues["resultado"].pop("apariencia"),
                         {"modo": "categorias", "paleta": "accesible", "color": "", "propios": {"1": "#ff0000"}})
        antes["resultado"].pop("apariencia")
        self.assertEqual(antes, despues)
        repetida, otro = self.guardada()
        self.assertEqual(otro, identificador)
        self.assertContains(repetida, "--color-barra: #ff0000")

    def test_unico_quitar_cambiar_de_paleta_y_restaurar(self):
        _, identificador = self.guardada()
        self.enviar(identificador, color_unico="#123456", color_0="#abcdef")
        self.assertEqual(self.pintados(identificador), ["#abcdef", "#123456", "#123456"])
        elegido = {"color_unico": "#123456", "antes_unico": "#123456", "propio_unico": "#123456",
                   "color_0": "#abcdef", "antes_0": "#abcdef", "propio_0": "#abcdef"}
        self.enviar(identificador, quitar="0", **elegido)
        self.assertEqual(self.pintados(identificador), ["#123456"] * 3)
        # Otra paleta reemplaza el color único, pero no el de una categoría concreta.
        self.enviar(identificador, paleta="informe", **elegido)
        self.assertEqual(self.pintados(identificador), ["#abcdef", "#4478a8", "#4478a8"])
        self.enviar(identificador, restaurar="1", **elegido)
        self.assertEqual(self.doc(identificador)["resultado"]["apariencia"], {})
        self.assertEqual(self.pintados(identificador), ["", "", ""])

    def test_una_ficha_anterior_sin_apariencia_se_abre_con_la_original_y_la_admite(self):
        _, identificador = self.guardada()
        viejo = self.doc(identificador)
        del viejo["resultado"]["apariencia"]
        with almacen().conexion() as db:
            db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (json.dumps(viejo), identificador))
        self.assertEqual(self.pintados(identificador), ["", "", ""])
        self.assertEqual(self.guardada()[1], identificador)
        self.assertEqual(self.enviar(identificador, modo="categorias").status_code, 204)
        self.assertEqual(self.pintados(identificador)[0], "#2a8c83")

    def test_nada_ajeno_a_un_color_llega_a_la_pagina_ni_al_cuaderno(self):
        _, identificador = self.guardada()
        self.enviar(identificador, paleta="x", modo="<b>", color_unico='red;}<script>', propio_0="#12345")
        self.assertEqual(self.doc(identificador)["resultado"]["apariencia"], {})
        almacen().editar_resultado(identificador, "tabla-frecuencias", {"apariencia": {
            "paleta": ["x"], "color": "url(//x)", "propios": {"0": '"><script>', "99": "#000000"}}})
        self.assertEqual(self.pintados(identificador), ["", "", ""])

    def test_sin_fetch_el_borrador_vuelve_a_la_hoja_sin_archivarse(self):
        _, identificador = self.guardada()
        self.cliente.post(RUTA, {"accion": "interpretar", "resolucion": identificador, "interpretacion": "Nota archivada."})
        borrador = "\r\nBorrador <b>sin guardar</b>.\r\nSegunda línea."
        envio = {"accion": "interpretar", "resolucion": identificador, "interpretacion": borrador,
                 "modo": "categorias", "paleta": "informe", "antes_paleta": "pygebra"}
        for boton, propios in (({"aplicar": "1"}, {"propio_0": "#ff0000"}), ({"quitar": "0"}, {"propio_0": "#ff0000"}),
                               ({"restaurar": "1"}, {})):
            with self.subTest(boton=boton), patch(MOTOR, side_effect=AssertionError("se recalculó")):
                respuesta = self.cliente.post(RUTA, envio | propios | boton)
                self.assertEqual(respuesta.context["borrador"], "\nBorrador <b>sin guardar</b>.\nSegunda línea.")
                html = respuesta.content.decode()
                self.assertIn("\n\nBorrador &lt;b&gt;sin guardar&lt;/b&gt;.\nSegunda línea.</textarea>", html)
                self.assertIn("todavía no está guardada", html)
                self.assertIn("Colores guardados con esta tabla.", html)
                self.assertEqual(self.doc(identificador)["resultado"]["interpretacion"], "Nota archivada.")
        self.assertEqual(self.doc(identificador)["resultado"]["apariencia"], {})
        igual = self.cliente.post(RUTA, envio | {"interpretacion": "Nota archivada.", "aplicar": "1"})
        self.assertNotIn("todavía no está guardada", igual.content.decode())
        self.assertEqual(len(almacen().listar()), 1)

    def test_los_fallos_se_dicen_y_no_se_llevan_el_texto(self):
        _, identificador = self.guardada()
        for resolucion in ("", "99999", "9" * 30):
            self.assertEqual(self.enviar(resolucion).status_code, 409)
            sin_js = self.cliente.post(RUTA, {"aplicar": "1", "resolucion": resolucion, "interpretacion": "mi borrador"})
            self.assertContains(sin_js, "mi borrador")
            self.assertContains(sin_js, "No se pudieron aplicar los colores.")
        with patch("frontend.web.calculadora.views_estadistica.almacen", side_effect=AlmacenNoDisponible("bloqueado")):
            self.assertEqual(self.enviar(identificador).status_code, 409)
            sin_js = self.cliente.post(RUTA, {"aplicar": "1", "resolucion": identificador, "interpretacion": "mi borrador"})
        self.assertContains(sin_js, "mi borrador")

    def test_el_pdf_lleva_los_mismos_colores_que_la_hoja(self):
        _, identificador = self.guardada()
        relleno = lambda: re.findall(r'<rect [^>]*fill="(#\w+)"', "".join(  # noqa: E731
            modelo.documento(fuente.resolucion(identificador), opciones())["recursos"].values()))
        self.assertEqual(relleno(), ["#1A6560"] * 3)
        self.enviar(identificador, modo="categorias", paleta="presentacion", color_2="#000000")
        self.assertEqual(relleno(), ["#1f78e0", "#e8590c", "#000000"])
        self.assertEqual(relleno(), self.pintados(identificador))

    @CON_MOTOR
    def test_con_60_categorias_largas_se_compone_sin_desbordes(self):
        celdas = [f"Respuesta número {i:02d} con una etiqueta deliberadamente muy larga para partirse" for i in range(60)]
        _, identificador = self.guardada(celdas=celdas)
        self.enviar(identificador, modo="categorias", paleta="impresion")
        self.assertEqual(len(self.pintados(identificador)), 60)
        _, pdf = componer(fuente.resolucion(identificador), self.carpeta / "colores")
        self.assertEqual(motor.consultar(self.carpeta / "colores", "<desborde>"), [])
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))

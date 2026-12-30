"""Tabla de frecuencias en la web: escribir = importar, CSV, cuaderno, interpretación y PDF. Datos inventados."""

import json
import re
import sqlite3
import threading
from fractions import Fraction
from unittest.mock import patch
from urllib.parse import urlencode

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase

from frontend.web.calculadora import catalogo
from frontend.web.calculadora.exportacion import fuente, modelo, motor, servicio
from frontend.web.calculadora.resoluciones import contrato, servicio as cuaderno
from frontend.web.calculadora.resoluciones.almacen import Almacen, AlmacenNoDisponible, Conflicto, almacen
from frontend.web.calculadora.resoluciones.registro import abreviar_en_medio
from frontend.web.calculadora.servicios_estadistica import (
    MAX_COLUMNAS, MAX_CSV_KB, MAX_DISTINTOS, MAX_OBSERVACIONES, MAX_VARIABLE, CsvAmbiguo, CsvInvalido, celdas_de, columna_de, decodificar_csv,
    leer_csv, rotulo_numero, texto_de)
from tests.test_exportacion import CON_MOTOR, componer, opciones
from tests.test_resoluciones import CuadernoTemporal, Navegador, principal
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
        self.cliente = Navegador()

    def calcular(self, *args, **otros):
        return self.cliente.post(RUTA, datos(*args, **otros))

    def importar(self, contenido, columna="0", **campos):
        """Los mismos dos envíos que hace la página: previsualizar el archivo y usar una columna."""
        previa = self.cliente.post(RUTA, {"accion": "previsualizar", "archivo": archivo(contenido), **campos})
        self.assertEqual(previa.context["csv"]["error"], "")
        texto = previa.context["lector"]["csv"].value()
        return self.cliente.post(RUTA, {"accion": "usar", "csv": texto, "columna": columna, **campos})


def envio(resolucion, texto, **otros):
    """Lo que manda el formulario de la interpretación de esa ficha, con la hoja recién cargada."""
    ficha = almacen().obtener(resolucion) if str(resolucion).isdecimal() and len(str(resolucion)) <= 18 else None
    marca, nota = (ficha[0]["marca"], json.loads(ficha[1])["resultado"].get("interpretacion")) if ficha else ("", "")
    return {"accion": "interpretar", "resolucion": resolucion, "marca": marca, "partida": contrato.huella_texto(nota),
            "interpretacion": texto, **otros}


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
        for escrito, sugerido, esperado in (("", "", "Y"), ("X", "X", "Y"), ("Mi variable", "X", "Mi variable"), ("X", "", "X")):
            with self.subTest(escrito=escrito, sugerido=sugerido):
                respuesta = self.cliente.post(RUTA, base | {"variable": escrito, "sugerido": sugerido})
                self.assertEqual(respuesta.context["form"]["variable"].value(), esperado)

    def test_al_cambiar_de_archivo_el_nombre_sigue_solo_si_era_automatico(self):
        def usar(contenido, hoja):
            previa = self.cliente.post(RUTA, hoja | {"accion": "previsualizar", "archivo": archivo(contenido)})
            envio = hoja | {"accion": "usar", "csv": previa.context["lector"]["csv"].value(), "columna": "0",
                            "sugerido": previa.context["lector"]["sugerido"].value() or ""}
            usada = self.cliente.post(RUTA, envio)
            return {"variable": usada.context["form"]["variable"].value(), "sugerido": usada.context["lector"]["sugerido"].value()}

        hoja = usar("Transporte\nBus\n", {})
        self.assertEqual(usar("Comida\nSopa\n", hoja)["variable"], "Comida")
        self.assertEqual(usar("Comida\nSopa\n", hoja | {"variable": "Mi título"})["variable"], "Mi título")
        # Un archivo sin nombre de columna no hereda el del anterior.
        self.assertEqual(usar(";X\n1;2\n", hoja)["variable"], "")
        # El nombre que trae un ejemplo también lo puso la aplicación.
        ejemplo = self.cliente.get(f"{RUTA}?ejemplo=transporte")
        self.assertEqual(ejemplo.context["lector"]["sugerido"].value(), "Medio de transporte")

    def test_preguntas_que_empiezan_igual_tienen_fichas_y_notas_propias(self):
        prefijo = "¿Con qué frecuencia utilizas los siguientes servicios universitarios durante el semestre en la "
        preguntas = [prefijo + "biblioteca?", prefijo + "cafetería?"]
        contenido = ";".join(preguntas) + "\nSí;Sí\nNo;No\nSí;Sí\n"

        def recorrer(columna, contenido=contenido):
            formulario = self.importar(contenido, columna=columna).context["form"]
            return self.cliente.post(RUTA, datos(["Sí", "No", "Sí"], variable=formulario["variable"].value()))

        for orden in ((0, 1), (1, 0)):
            almacen().eliminar([f["id"] for f in almacen().listar()])
            with self.subTest(orden=orden):
                ids = {}
                for i in orden:
                    respuesta = recorrer(str(i))
                    self.assertEqual(respuesta.context["resultado"]["variable"], preguntas[i])
                    ids[i] = respuesta.context["resolucion_cuaderno"]["id"]
                    self.cliente.post(RUTA, envio(ids[i], f"Nota {i}"))
                self.assertNotEqual(ids[0], ids[1])
                for i in reversed(orden):
                    repetida = recorrer(str(i))
                    self.assertEqual((repetida.context["resolucion_cuaderno"]["id"], repetida.context["interpretacion"]), (ids[i], f"Nota {i}"))
                    reabierta = self.cliente.get(f"{RUTA}?resolucion={ids[i]}")
                    self.assertEqual((reabierta.context["resultado"]["variable"], reabierta.context["interpretacion"]), (preguntas[i], f"Nota {i}"))
                nombres = [f["nombre"] for f in almacen().listar()]
                self.assertEqual(len(set(nombres)), 2, nombres)

    def test_una_ficha_antigua_con_el_nombre_recortado_se_lee_y_no_presta_su_nota(self):
        larga = "¿Con qué frecuencia utilizas los siguientes servicios universitarios durante el semestre en la biblioteca?"
        antigua = self.calcular(variable=larga[:80].strip()).context["resolucion_cuaderno"]["id"]
        self.cliente.post(RUTA, envio(antigua, "Nota histórica"))
        nueva = self.calcular(variable=larga)
        self.assertNotEqual(nueva.context["resolucion_cuaderno"]["id"], antigua)
        self.assertNotContains(nueva, "Nota histórica")
        self.assertContains(self.cliente.get(f"{RUTA}?resolucion={antigua}"), "Nota histórica")

    def test_un_rango_de_dos_columnas_con_huecos_no_se_cuenta_como_una(self):
        for texto in ("NORTE\t\n\tB\n", "NORTE\t\r\nSUR\t\r\n\tB\r\n", "\tB\n", "a\t\n"):
            with self.subTest(texto=texto):
                respuesta = self.cliente.post(RUTA, datos() | {"datos": texto})
                self.assertIn("más de una columna", errores(respuesta)["datos"])
                self.assertEqual(respuesta.context["form"]["datos"].value(), texto)
                self.assertIsNone(respuesta.context["resultado"])
        self.assertEqual(almacen().listar(), [])
        columna = self.calcular(["NORTE", "", "SUR", ""]).context["resultado"]
        self.assertEqual((columna["validos"], columna["ausentes"]), (2, 2))

    def test_el_enlace_al_pdf_no_abandona_la_hoja_sin_javascript(self):
        respuesta = self.calcular()
        self.assertContains(respuesta, 'data-exportar-guardado target="_blank">Exportar PDF<noscript> (se abre en otra pestaña)</noscript>')
        self.assertContains(respuesta, "usa la última interpretación guardada")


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
        enviado = envio(identificador, "Domina el autobús.\r\n<b>n = 6</b>")
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            respuesta = self.cliente.post(RUTA, enviado)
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

    def test_una_ficha_que_hereda_el_numero_no_hereda_el_texto(self):
        _, vieja = self.guardada(variable="Biblioteca")
        # El formulario cargado antes del borrado: mismo número y la marca de entonces.
        atrasado = envio(vieja, "Sobre los libros", seguir="pdf")
        almacen().eliminar([vieja])
        _, nueva = self.guardada(variable="Cafetería")
        self.assertEqual(nueva, vieja)  # SQLite reutiliza el número de la última ficha borrada
        self.assertNotEqual(almacen().marca(nueva), atrasado["marca"])
        for campos in (atrasado, {c: v for c, v in atrasado.items() if c != "marca"}):
            with self.subTest(marca=campos.get("marca")):
                respuesta = self.cliente.post(RUTA, campos)
                self.assertContains(respuesta, "Sobre los libros")
                self.assertContains(respuesta, "ya no está en el cuaderno")
                self.assertNotContains(respuesta, f"?resolucion={nueva}#resultado")
                self.assertContains(respuesta, 'name="marca" value=""')
                self.assertEqual(json.loads(almacen().obtener(nueva)[1])["resultado"]["interpretacion"], "")

    def reemplazar(self):
        """Borra una ficha y da de alta la misma pregunta con los mismos datos en el mismo segundo."""
        with patch("frontend.web.calculadora.resoluciones.servicio.ahora", return_value="2026-12-21T10:00:00-06:00"), \
             patch("frontend.web.calculadora.resoluciones.almacen.ahora", return_value="2026-12-21T10:00:00-06:00"):
            _, vieja = self.guardada()
            marca = almacen().marca(vieja)
            self.assertEqual(self.guardada()[1], vieja)  # repetir la ficha viva la recupera
            self.assertEqual(almacen().marca(vieja), marca)
            almacen().eliminar([vieja])
            _, nueva = self.guardada()
        self.assertEqual(nueva, vieja)
        self.assertNotEqual(almacen().marca(nueva), marca)
        return nueva, marca

    def test_la_misma_pregunta_en_el_mismo_segundo_es_otra_ficha(self):
        nueva, marca = self.reemplazar()
        respuesta = self.cliente.post(RUTA, envio(nueva, "Texto viejo", marca=marca))
        self.assertContains(respuesta, "Texto viejo")
        self.assertContains(respuesta, "ya no está en el cuaderno")
        self.assertEqual(json.loads(almacen().obtener(nueva)[1])["resultado"]["interpretacion"], "")

    def test_una_pagina_vieja_no_exporta_la_ficha_que_heredo_el_numero(self):
        nueva, marca = self.reemplazar()
        for consulta in ({"resolucion": nueva, "marca": marca}, {"resolucion": nueva, "marca": marca, "componer": "1"}):
            with self.subTest(consulta=consulta):
                self.assertContains(self.cliente.get("/resoluciones/exportar/", consulta), "desactualizada", status_code=409)
        compuesta = self.cliente.post("/resoluciones/exportar/componer/", self.opciones_de(nueva) | {"marca": marca})
        self.assertEqual((compuesta.status_code, compuesta.json()["estado"]), (409, "error"))
        # La marca vigente y las direcciones sin marca (las guardadas por una versión anterior) siguen igual.
        vigente = {"resolucion": nueva, "marca": almacen().marca(nueva)}
        pagina = self.cliente.get("/resoluciones/exportar/", vigente)
        self.assertContains(pagina, f'<input type="hidden" name="marca" value="{vigente["marca"]}">')
        self.assertEqual(self.cliente.get("/resoluciones/exportar/", {"resolucion": nueva}).status_code, 200)

    def test_una_pagina_vieja_no_anade_la_ficha_que_heredo_el_numero(self):
        nueva, marca = self.reemplazar()
        envio_anadir = {"accion": "anadir", "ids": f"{nueva}:{marca}", "ejercicio": "nuevo",
                        "nombre_ejercicio": "Viejo", "volver_a": "herramienta"}
        respuesta = self.cliente.post("/resoluciones/", envio_anadir, follow=True)
        self.assertContains(respuesta, "No se añadió nada")
        self.assertEqual((almacen().ejercicios(), almacen().referencias()), ([], []))
        self.cliente.post("/resoluciones/", envio_anadir | {"ids": f"{nueva}:{almacen().marca(nueva)}"})
        self.assertEqual([r["id"] for r in almacen().referencias()], [nueva])

    def anadir_mientras_otra_ventana_reemplaza(self, ejercicio):
        """«Añadir» se detiene justo tras validar la marca y otra ventana borra la ficha y crea otra."""
        _, otra = self.guardada(variable="Cafetería")
        ficha, documento = almacen().obtener(otra)
        almacen().eliminar([otra])
        _, identificador = self.guardada(variable="Biblioteca")
        marca_real, intrusos = Almacen.marca, []

        def reemplazar():
            almacen().eliminar([identificador])
            intrusos.append(almacen().guardar(huella="cafeteria", ruta=ficha["ruta"], herramienta=ficha["herramienta"],
                                              nombre=ficha["nombre"], documento=documento)[0])

        def marca_y_pausa(cuaderno, numero):
            marca = marca_real(cuaderno, numero)
            if not intrusos:
                intrusos.append(threading.Thread(target=reemplazar))
                intrusos[0].start()
                intrusos[0].join(1)  # sin atomicidad termina aquí; con ella espera su turno
            return marca

        marca = marca_real(almacen(), identificador)
        with patch.object(Almacen, "marca", marca_y_pausa):
            self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": f"{identificador}:{marca}",
                                                 "volver_a": "herramienta", **ejercicio})
            intrusos[0].join(10)
        self.assertEqual(intrusos[1], identificador)  # la otra ficha heredó el número
        self.assertEqual(almacen().referencias(), [])

    def test_anadir_a_un_ejercicio_existente_no_alcanza_a_la_ficha_que_llega_despues(self):
        existente = almacen().crear_ejercicio("Actividad Biblioteca")
        self.anadir_mientras_otra_ventana_reemplaza({"ejercicio": existente})

    def test_anadir_a_un_ejercicio_nuevo_no_alcanza_a_la_ficha_que_llega_despues(self):
        self.anadir_mientras_otra_ventana_reemplaza({"ejercicio": "nuevo", "nombre_ejercicio": "Actividad Biblioteca"})

    def test_si_la_asociacion_falla_no_queda_un_ejercicio_huerfano(self):
        _, identificador = self.guardada()
        with patch.object(Almacen, "anadir", side_effect=Conflicto("fallo")):
            self.cliente.post("/resoluciones/", {"accion": "anadir", "ejercicio": "nuevo",
                                                 "ids": f"{identificador}:{almacen().marca(identificador)}"})
        self.assertEqual(almacen().ejercicios(), [])

    def test_la_hoja_ata_sus_salidas_a_la_ficha_y_las_demas_no_cambian(self):
        respuesta, identificador = self.guardada()
        html = respuesta.content.decode()
        self.assertIn(f"?resolucion={identificador}&marca=", html)
        self.assertIn('data-anadir-ficha target="_blank"', html)
        otra = self.cliente.post("/romanos/conversion/", {"direccion": "decimal_a_romano", "numero": "4"}).content.decode()
        self.assertNotIn('name="marca"', otra)
        self.assertNotIn("data-anadir-ficha", otra)

    def test_una_ficha_sin_instancia_se_reconoce_por_fecha_y_huella(self):
        _, identificador = self.guardada()
        with almacen().conexion() as db:  # como la guardó la versión anterior
            db.execute("UPDATE resoluciones SET documento = json_remove(documento, '$.instancia')")
        self.assertIn(" ", almacen().marca(identificador))
        self.cliente.post(RUTA, envio(identificador, "Nota"))
        self.assertEqual(json.loads(almacen().obtener(identificador)[1])["resultado"]["interpretacion"], "Nota")

    def opciones_de(self, identificador):
        formulario = self.cliente.get("/resoluciones/exportar/", {"resolucion": identificador}).context["form"]
        return {nombre: formulario[nombre].value() for nombre in formulario.fields
                if formulario[nombre].value() not in (None, False)} | {"resolucion": identificador}

    def test_la_marca_acompana_a_la_ficha_mientras_existe(self):
        respuesta, identificador = self.guardada()
        marca = respuesta.context["resolucion_cuaderno"]["marca"]
        self.assertContains(respuesta, f'name="marca" value="{marca}"')
        self.cliente.post(RUTA, envio(identificador, "Nota"))
        repetida, _ = self.guardada()
        reabierta = self.cliente.get(f"{RUTA}?resolucion={identificador}")
        self.assertEqual([r.context["resolucion_cuaderno"]["marca"] for r in (repetida, reabierta)], [marca, marca])

    def test_el_camino_al_pdf(self):
        _, identificador = self.guardada()
        respuesta = self.cliente.post(RUTA, envio(identificador, "T", seguir="pdf"))
        consulta = urlencode({"resolucion": identificador, "marca": almacen().marca(identificador)})
        self.assertRedirects(respuesta, f"/resoluciones/exportar/?{consulta}")

    def test_si_la_interpretacion_no_se_guarda_el_texto_no_se_pierde(self):
        _, identificador = self.guardada()
        ajena = self.cliente.post("/romanos/conversion/", {"direccion": "decimal_a_romano", "numero": "4"}).context["resolucion_cuaderno"]["id"]
        for resolucion, texto in (("", "mío"), ("9" * 30, "mío"), ("99999", "mío"), (ajena, "mío"), (identificador, "m" * 4001)):
            with self.subTest(resolucion=resolucion):
                respuesta = self.cliente.post(RUTA, envio(resolucion, texto))
                self.assertContains(respuesta, texto)
                self.assertContains(respuesta, 'role="alert"')
        with patch("frontend.web.calculadora.views_estadistica.almacen", side_effect=AlmacenNoDisponible("bloqueado")):
            respuesta = self.cliente.post(RUTA, envio(identificador, "mío"))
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


class IdentidadTests(HojaTests):
    """La hoja se arma mientras otra ventana borra la ficha y crea otra que recibe su número y su segundo."""

    ACCIONES = ('name="marca"', 'name="resolucion"', 'name="ids"', "?resolucion=", "data-interpretacion",
                "data-anadir-ficha", "data-exportar-guardado")

    def setUp(self):
        super().setUp()
        for destino in ("servicio.ahora", "almacen.ahora"):
            self.enterContext(patch(f"frontend.web.calculadora.resoluciones.{destino}", return_value="2026-12-23T14:15:00-06:00"))

    def ficha(self, variable, nota, historica=False):
        respuesta = self.calcular(variable=variable)
        identificador = respuesta.context["resolucion_cuaderno"]["id"]
        self.cliente.post(RUTA, envio(identificador, nota))
        if historica:  # como la guardó la versión anterior
            with almacen().conexion() as db:
                db.execute("UPDATE resoluciones SET documento = json_remove(documento, '$.instancia')")
        return identificador, almacen().obtener(identificador)

    def vaciar(self):
        almacen().eliminar([f["id"] for f in almacen().listar()])

    def interrumpida(self, camino, punto, variable, historica=False):
        """Recorre ``camino`` («get», «alta» o «dedup») y en ``punto`` otra ventana borra la ficha y, con
        ``variable``, crea otra. Devuelve la página y la ficha que quedó."""
        self.vaciar()
        futura = None
        if variable:
            _, futura = self.ficha(variable, "Vigente 963")
            self.vaciar()
        identificador = None
        if camino != "alta":
            identificador, _ = self.ficha("Biblioteca", "Original 713", historica)
        identificador = identificador or 1
        intrusos, heredado = [], []

        def reemplazar():
            almacen().eliminar([identificador])
            if futura:
                ficha, documento = futura
                heredado.append(almacen().guardar(huella="vigente", ruta=ficha["ruta"], herramienta=ficha["herramienta"],
                                                  nombre=ficha["nombre"], documento=documento)[0])

        def lanzar():
            if not intrusos:
                intrusos.append(threading.Thread(target=reemplazar))
                intrusos[0].start()
                intrusos[0].join(1)  # si la lectura es atómica, espera su turno

        aviso_real = cuaderno._aviso
        objetivo = (Almacen, "obtener" if camino == "get" else "guardar")
        real = getattr(*objetivo)

        def tras_leer(*args, **kwargs):
            respuesta = real(*args, **kwargs)
            lanzar()
            return respuesta

        def aviso(*args, **kwargs):
            lanzar()
            intrusos[0].join(10)
            return aviso_real(*args, **kwargs)

        with patch.object(cuaderno, "_aviso", aviso), \
             patch.object(*objetivo, tras_leer if punto == "tras leer" else real):
            respuesta = (self.cliente.get(f"{RUTA}?resolucion={identificador}") if camino == "get"
                         else self.calcular(variable="Biblioteca"))
        self.assertFalse(intrusos[0].is_alive())
        self.assertEqual(heredado, [identificador] if futura else [])  # la otra ficha heredó el número
        return respuesta, identificador, futura

    def asegurar_sin_acciones(self, respuesta, estado, nota):
        self.assertEqual(respuesta.status_code, 200)
        html = respuesta.content.decode()
        self.assertEqual(respuesta.context["resolucion_cuaderno"]["estado"], estado)
        self.assertIn('class="procedure-table estadistica-tabla"', html)
        self.assertNotIn("Cafetería", html)
        self.assertNotIn("Vigente 963", html)
        for prohibido in self.ACCIONES:
            self.assertNotIn(prohibido, html)
        if nota:
            self.assertRegex(html, rf"readonly[^>]*>\s*{nota}</textarea>")

    def test_otra_ficha_con_el_mismo_numero_no_presta_su_identidad(self):
        casos = [(c, p, v, False) for c in ("get", "alta", "dedup") for p in ("tras leer", "al armar el aviso")
                 for v in ("Biblioteca", "Cafetería", None)]
        casos += [("get", "tras leer", "Biblioteca", True), ("get", "al armar el aviso", "Biblioteca", True)]
        for camino, punto, variable, historica in casos:
            with self.subTest(camino=camino, punto=punto, variable=variable, historica=historica):
                respuesta, identificador, futura = self.interrumpida(camino, punto, variable, historica)
                self.asegurar_sin_acciones(respuesta, "inexistente", None if camino == "alta" else "Original 713")
                if futura:
                    self.assertEqual(almacen().obtener(identificador)[1], futura[1])
                self.assertEqual((almacen().ejercicios(), almacen().referencias()), ([], []))

    def test_la_ficha_viva_conserva_su_texto_y_sus_acciones(self):
        for historica in (False, True):
            with self.subTest(historica=historica):
                self.vaciar()
                identificador, _ = self.ficha("Biblioteca", "Original 713", historica)
                marca = almacen().marca(identificador)
                for estado, respuesta in (("existente", self.calcular(variable="Biblioteca")),
                                          ("abierta", self.cliente.get(f"{RUTA}?resolucion={identificador}"))):
                    aviso = respuesta.context["resolucion_cuaderno"]
                    self.assertEqual((aviso["estado"], aviso["id"], aviso["marca"]), (estado, identificador, marca))
                    self.assertContains(respuesta, "Original 713</textarea>")
                    self.assertContains(respuesta, "data-interpretacion")
                    self.assertContains(respuesta, "data-exportar-guardado")

    def test_un_cuaderno_bloqueado_al_confirmar_la_ficha_no_rompe_la_hoja(self):
        identificador, _ = self.ficha("Biblioteca", "Original 713")
        antes = almacen().obtener(identificador)
        almacen().espera = 0.1
        marca_real = Almacen.marca

        def bloqueada(propio, numero):
            if getattr(propio._hilo, "db", None):  # dentro de la escritura propia nadie más puede entrar
                return marca_real(propio, numero)
            otra = sqlite3.connect(self.archivo)
            try:
                otra.execute("BEGIN EXCLUSIVE")
                return marca_real(propio, numero)
            finally:
                otra.close()

        for camino, pedir in (("get", lambda: self.cliente.get(f"{RUTA}?resolucion={identificador}")),
                              ("dedup", lambda: self.calcular(variable="Biblioteca"))):
            with self.subTest(camino=camino), patch.object(Almacen, "marca", bloqueada):
                self.asegurar_sin_acciones(pedir(), "no_disponible", "Original 713")
        self.assertEqual(almacen().obtener(identificador)[1], antes[1])

    def test_una_ficha_ilegible_al_repetir_el_calculo_no_rompe_la_hoja(self):
        identificador, _ = self.ficha("Biblioteca", "Original 713")
        with almacen().conexion() as db:
            db.execute("UPDATE resoluciones SET documento = '{'")
        self.asegurar_sin_acciones(self.calcular(variable="Biblioteca"), "no_guardada", None)
        self.assertEqual(almacen().obtener(identificador)[1], "{")


class NombresTests(SimpleTestCase):
    def test_el_encabezado_entero_identifica_la_columna(self):
        base = "p" * MAX_VARIABLE
        lectura = leer_csv(f'{base}a;{base}b;"dos\nlíneas"\n1;2;3\n')
        uno, dos, tres = [c["nombre"] for c in lectura["columnas"]]
        self.assertNotEqual(uno, dos)
        self.assertEqual((len(uno) <= MAX_VARIABLE, tres), (True, "dos líneas"))


class AbreviaturaTests(SimpleTestCase):
    def test_dos_preguntas_que_solo_difieren_en_el_centro_se_distinguen(self):
        una, otra = (f"{'a' * 100} {centro} {'z' * 100}" for centro in ("biblioteca", "cafetería"))
        for limite in (56, 100):
            cortas = [abreviar_en_medio(t, limite) for t in (una, otra)]
            self.assertNotEqual(*cortas)
            self.assertLessEqual(max(map(len, cortas)), limite)
        self.assertEqual(abreviar_en_medio("corta", 56), "corta")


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

    def test_solo_una_tabla_larga_puede_pasar_de_pagina(self):
        for cuantas, partir in ((12, "false"), (13, "true")):
            identificador = self.calcular([f"A{i}" for i in range(cuantas)]).context["resolucion_cuaderno"]["id"]
            fuente_typst = servicio.preparar(fuente.resolucion(identificador), opciones()).fuente
            self.assertIn(f"#resultado(partir: {partir}", fuente_typst)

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

    reemplazar = CuadernoTests.reemplazar

    def enviar(self, identificador, **campos):
        """Lo que envía el formulario de colores tal como se pintó, con lo que la persona cambió."""
        base = {**envio(identificador, ""), "aplicar": "1", "modo": "unico", "paleta": "pygebra",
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
        self.cliente.post(RUTA, envio(identificador, "Nota archivada."))
        borrador = "\r\nBorrador <b>sin guardar</b>.\r\nSegunda línea."
        hoja = envio(identificador, borrador, modo="categorias", paleta="informe", antes_paleta="pygebra")
        for boton, propios in (({"aplicar": "1"}, {"propio_0": "#ff0000"}), ({"quitar": "0"}, {"propio_0": "#ff0000"}),
                               ({"restaurar": "1"}, {})):
            with self.subTest(boton=boton), patch(MOTOR, side_effect=AssertionError("se recalculó")):
                respuesta = self.cliente.post(RUTA, hoja | propios | boton)
                self.assertEqual(respuesta.context["borrador"], "\nBorrador <b>sin guardar</b>.\nSegunda línea.")
                html = respuesta.content.decode()
                self.assertIn("\n\nBorrador &lt;b&gt;sin guardar&lt;/b&gt;.\nSegunda línea.</textarea>", html)
                self.assertIn("todavía no está guardada", html)
                self.assertIn("Colores guardados con esta tabla.", html)
                self.assertEqual(self.doc(identificador)["resultado"]["interpretacion"], "Nota archivada.")
        self.assertEqual(self.doc(identificador)["resultado"]["apariencia"], {})
        igual = self.cliente.post(RUTA, hoja | {"interpretacion": "Nota archivada.", "aplicar": "1"})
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

    def test_una_pagina_vieja_no_pinta_la_ficha_que_heredo_el_numero(self):
        nueva, marca = self.reemplazar()
        self.cliente.post(RUTA, envio(nueva, "Nota vigente."))
        antes = self.doc(nueva)
        for boton in ("aplicar", "quitar", "restaurar"):
            for marca_vieja in (marca, ""):
                campos = envio(nueva, "Borrador viejo", marca=marca_vieja, modo="categorias", paleta="informe",
                               **{boton: "0"})
                with self.subTest(boton=boton, marca=marca_vieja):
                    por_fetch = self.cliente.post(RUTA, campos, headers={"x-requested-with": "fetch"})
                    self.assertContains(por_fetch, "ya no está en el cuaderno", status_code=409)
                    sin_js = self.cliente.post(RUTA, campos)
                    self.assertContains(sin_js, "Borrador viejo")
                    self.assertContains(sin_js, 'name="marca" value=""')
                    self.assertNotContains(sin_js, f"?resolucion={nueva}#resultado")
                    self.assertEqual(self.doc(nueva), antes)

    def repintar_con_reemplazo(self, punto, variable):
        """Aplica colores sin JavaScript y, en ``punto``, otra ventana borra la ficha y crea otra que
        recibe su número en el mismo segundo. Devuelve la respuesta y la ficha nueva, tal como quedó."""
        reloj = "2026-12-23T14:15:00-06:00"
        with patch("frontend.web.calculadora.resoluciones.servicio.ahora", return_value=reloj), \
             patch("frontend.web.calculadora.resoluciones.almacen.ahora", return_value=reloj):
            _, otra = self.guardada(variable=variable)
            self.cliente.post(RUTA, envio(otra, "Vigente 963"))
            ficha, documento = almacen().obtener(otra)
            almacen().eliminar([otra])
            _, identificador = self.guardada(variable="Biblioteca")
            self.cliente.post(RUTA, envio(identificador, "Original 713"))
            campos = envio(identificador, "Borrador 814", aplicar="1", paleta="informe", antes_paleta="pygebra")
            nuevas = []

            def reemplazar():
                if not nuevas:
                    almacen().eliminar([identificador])
                    nuevas.append(almacen().guardar(huella="vigente", ruta=ficha["ruta"], herramienta=ficha["herramienta"],
                                                    nombre=ficha["nombre"], documento=documento)[0])

            objetivo, nombre = {"tras el commit": (Almacen, "editar_resultado"), "al reabrir": (cuaderno, "reabrir"),
                                "tras el aviso": (cuaderno, "reabrir")}[punto]
            real = getattr(objetivo, nombre)

            def interrumpida(*args, **kwargs):
                if punto == "al reabrir":
                    reemplazar()
                respuesta = real(*args, **kwargs)
                if punto != "al reabrir":
                    reemplazar()
                return respuesta

            with patch.object(objetivo, nombre, interrumpida):
                respuesta = self.cliente.post(RUTA, campos)
        self.assertEqual(nuevas, [identificador])  # la otra ficha heredó el número
        self.assertNotEqual(almacen().marca(identificador), campos["marca"])
        return respuesta, identificador, (ficha, documento)

    def test_si_la_ficha_cambia_al_repintar_solo_vuelve_el_texto(self):
        for punto in ("tras el commit", "al reabrir", "tras el aviso"):
            for variable in ("Biblioteca", "Cafetería"):
                with self.subTest(punto=punto, variable=variable):
                    almacen().eliminar([f["id"] for f in almacen().listar()])
                    respuesta, nueva, (ficha, documento) = self.repintar_con_reemplazo(punto, variable)
                    html = respuesta.content.decode()
                    self.assertIn("Borrador 814</textarea>", html)
                    self.assertIn("se eliminó", html)
                    self.assertIn("readonly", html)
                    for prohibido in ("data-interpretacion", 'name="resolucion"', 'name="marca"', 'id="resolucion-aviso"', "?resolucion=", f"#resolucion-{nueva}", "data-anadir-ficha",
                                      'name="ids"', "data-exportar-guardado", "data-colores", "963", "Cafetería"):
                        self.assertNotIn(prohibido, html)
                    self.assertEqual(almacen().obtener(nueva), (almacen().obtener(nueva)[0], documento))
                    self.assertEqual(almacen().obtener(nueva)[0]["nombre"], ficha["nombre"])
                    self.assertEqual((almacen().ejercicios(), almacen().referencias()), ([], []))

    def test_las_salidas_de_la_hoja_repintada_no_alcanzan_a_una_ficha_posterior(self):
        _, identificador = self.guardada()
        marca = almacen().marca(identificador)
        with patch(MOTOR, side_effect=AssertionError("se recalculó")):
            html = self.cliente.post(RUTA, envio(identificador, "Borrador 814", aplicar="1")).content.decode()
        self.assertIn('id="resolucion-aviso"', html)
        # Aviso, colores e interpretación llevan la misma identidad: la que envió la página.
        self.assertEqual(set(re.findall(r'name="marca" value="(\w*)"', html)), {marca})
        self.assertEqual(set(re.findall(r"[?&]marca=(\w*)", html)), {marca})
        almacen().eliminar([identificador])
        self.assertEqual(self.guardada(variable="Cafetería")[1], identificador)
        salida = self.cliente.get("/resoluciones/exportar/", {"resolucion": identificador, "marca": marca})
        self.assertEqual(salida.status_code, 409)
        self.cliente.post("/resoluciones/", {"accion": "anadir", "ids": f"{identificador}:{marca}",
                                             "ejercicio": "nuevo", "nombre_ejercicio": "Actividad Biblioteca"})
        self.assertEqual((almacen().ejercicios(), almacen().referencias()), ([], []))

    def test_sin_poder_confirmar_la_ficha_al_repintar_solo_vuelve_el_texto(self):
        _, identificador = self.guardada()
        self.cliente.post(RUTA, envio(identificador, "Original 713"))
        marca = almacen().marca(identificador)
        campos = envio(identificador, "Borrador 814", aplicar="1")

        def comprobar():
            html = self.cliente.post(RUTA, campos).content.decode()
            self.assertIn("Borrador 814</textarea>", html)
            self.assertIn("readonly", html)
            for prohibido in ("data-interpretacion", 'name="resolucion"', 'name="marca"', 'id="resolucion-aviso"', "?resolucion=",
                              "data-anadir-ficha", 'name="ids"', "data-exportar-guardado", "data-colores"):
                self.assertNotIn(prohibido, html)

        # La lectura de la ficha falla: el cuaderno lo devuelve como «no disponible», sin excepción.
        with patch.object(Almacen, "marca", side_effect=AlmacenNoDisponible("bloqueado")):
            comprobar()
        # Un fallo inesperado al armar la hoja deja además rastro en el registro.
        with patch.object(cuaderno, "reabrir", side_effect=RuntimeError("al armar")), \
             self.assertLogs("frontend.web.calculadora.views_estadistica", "ERROR"):
            comprobar()
        documento = almacen().obtener(identificador)[1]
        self.assertIn("Original 713", documento)
        self.assertNotIn("Borrador 814", documento)
        self.assertEqual(almacen().marca(identificador), marca)
        self.assertEqual((almacen().ejercicios(), almacen().referencias()), ([], []))

    def test_dos_preguntas_largas_conservan_sus_notas_y_colores_al_reimportar(self):
        prefijo = "¿Con qué frecuencia utilizas los siguientes servicios universitarios durante el semestre en la "
        preguntas = [prefijo + "biblioteca?", prefijo + "cafetería?"]
        contenido = ";".join(preguntas) + "\nSí;Sí\nNo;No\nSí;Sí\n"
        colores = ["#aa0000", "#0000aa"]

        def recorrer(columna):
            formulario = self.importar(contenido, columna=str(columna)).context["form"]
            return self.cliente.post(RUTA, datos(["Sí", "No", "Sí"], variable=formulario["variable"].value()))

        ids = [recorrer(i).context["resolucion_cuaderno"]["id"] for i in (0, 1)]
        self.assertNotEqual(*ids)
        for i, identificador in enumerate(ids):
            self.cliente.post(RUTA, envio(identificador, f"Nota {i}"))
            self.assertEqual(self.enviar(identificador, color_unico=colores[i]).status_code, 204)
        for i in (1, 0, 0, 1):
            repetida = recorrer(i)
            self.assertEqual(repetida.context["resolucion_cuaderno"]["id"], ids[i])
            self.assertEqual(repetida.context["interpretacion"], f"Nota {i}")
            self.assertEqual(self.pintados(ids[i]), [colores[i]] * 2)
        self.assertEqual(len(almacen().listar()), 2)

    def test_una_ficha_sin_instancia_admite_colores_sin_cambiar_de_marca(self):
        _, identificador = self.guardada()
        with almacen().conexion() as db:  # como la guardó la versión anterior
            db.execute("UPDATE resoluciones SET documento = json_remove(documento, '$.instancia', '$.resultado.apariencia')")
        marca = almacen().marca(identificador)
        self.assertEqual(self.enviar(identificador, modo="categorias").status_code, 204)
        self.assertEqual((almacen().marca(identificador), self.guardada()[1]), (marca, identificador))
        self.assertEqual(self.pintados(identificador)[0], "#2a8c83")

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

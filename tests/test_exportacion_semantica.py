"""Regresiones semánticas del PDF: lo que el documento afirma, no solo que compone (docs/exportacion.md).

Un PDF puede generarse sin desbordes y decir algo falso (el despeje de Gauss-Seidel con todas las
componentes en k − 1 lo demostró). Estas pruebas leen la fuente Typst que produce cada presentador para
resoluciones reales calculadas por la app y comprueban fórmulas, veredictos y garantías.
"""

import json
import math
import re
import subprocess
import tempfile
import threading
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree

from django.test import Client, SimpleTestCase

from frontend.web.calculadora.exportacion import escritura, fuente, matematica as m, modelo, motor, servicio, trabajos
from frontend.web.calculadora.resoluciones import almacen as modulo_almacen
from tests import exportacion_casos as casos
from tests.test_exportacion import CON_MOTOR
from tests.test_resoluciones import CuadernoTemporal


def opciones(**cambios):
    return modelo.Opciones(**{"titulo": "Prueba", "fecha": "29/11/2026", **cambios})


def plan(*claves):
    """Los ejercicios del corpus que contienen alguna de las claves (originales de la guía o sintéticos L…)."""
    return [g for g in casos.GUIA + casos.LIMITE if any(c in claves for c, _, _ in g[4])]


class Semantica(CuadernoTemporal, SimpleTestCase):
    claves = ()

    def setUp(self):
        super().setUp()
        self.cuaderno = modulo_almacen.almacen()
        self.proyecto, self.ids, fallidos = casos.poblar(Client(), self.cuaderno, plan(*self.claves), "Semántica")
        self.assertEqual(fallidos, [])
        self.addCleanup(trabajos.limpiar)

    def fuente_de(self, clave, nivel=modelo.COMPLETO, **cambios):
        """La fuente Typst de una sola resolución, como la compone el documento."""
        arbol = fuente.resolucion(self.ids[clave])
        documento = modelo.documento(arbol, opciones(nivel=nivel, portada=False, indice=False, **cambios))
        return limpio(escritura.fuente(documento, opciones(nivel=nivel, **cambios))), documento


def limpio(texto):
    """La fuente Typst sin los delimitadores escalables: «x_(1)^(lr(\\( k \\)))» → «x_(1)^((k))»."""
    return texto.replace("lr(\\( ", "(").replace(" \\))", ")").replace("lr(\\[ ", "[").replace(" \\])", "]")


class PruebasLiterales(SimpleTestCase):
    """La expresión del PDF es la que interpretó PyGebra: sus literales, no los floats redondeados (MAT-05)."""

    @staticmethod
    def ecuacion(texto):
        from frontend.web.calculadora.exportacion import matematica as m
        return limpio(escritura.mat(m.ecuacion(texto)))

    def test_exponente_casi_entero_no_se_convierte_en_entero(self):
        # x^2.0000000000000001 no es x²: con base negativa, su dominio real es otro.
        self.assertEqual(self.ecuacion("x^2.0000000000000001 - 4"), "x^(2.0000000000000001) - 4 = 0")

    def test_decimales_extensos_ceros_y_notacion_cientifica_como_se_escribieron(self):
        self.assertEqual(self.ecuacion("0.12345678901234567891x - 1"), "0.12345678901234567891 x - 1 = 0")
        self.assertEqual(self.ecuacion("3.50x - 1.0"), "3.50 x - 1.0 = 0")
        self.assertEqual(self.ecuacion("1e-3x + 2"), "1 times 10^(-3) x + 2 = 0")

    def test_fracciones_radicales_signos_y_exponentes_compuestos(self):
        self.assertEqual(self.ecuacion("√(2x^3/(x − 3))"), "sqrt(frac(2 x^(3), x - 3)) = 0")
        self.assertEqual(self.ecuacion("x^(1/3)"), "x^(frac(1, 3)) = 0")
        self.assertEqual(self.ecuacion("x^(x+1) - 2"), "x^(x + 1) - 2 = 0")
        self.assertEqual(self.ecuacion("(−2)^x"), "(- 2)^(x) = 0")
        self.assertEqual(self.ecuacion("−(x − 1)^2 + 4"), "- (x - 1)^(2) + 4 = 0")

    def test_una_potencia_agrupa_su_base_si_no_es_un_atomo(self):
        """RPDF-02: «e^(x)^(2)» y «2 × 10⁻¹^(2)» cambiaban de significado al escribirse en Typst."""
        casos_potencias = {
            "exp(x)^2": "(e^(x))^(2) = 0",
            "(e^x)^2": "(e^(x))^(2) = 0",
            "exp(x)^2 = 3": "(e^(x))^(2) = 3",
            "(2e-1)^2*x = 1": "(2 times 10^(-1))^(2) x = 1",
            "2e-1^2": "(2 times 10^(-1))^(2) = 0",
            "(1.5e3)^(-1/2)*x": "(1.5 times 10^(3))^(frac(- 1, 2)) x = 0",
            "(x/2)^2": "(frac(x, 2))^(2) = 0",
            "cos(x)^2": 'op("cos")^(2)(x) = 0',            # control: cos²(x), como en los libros
            "cos(x)^-1": '(op("cos")(x))^(- 1) = 0',      # cos⁻¹(x) se leería arcocoseno
            "cos(x)^(1/2)": '(op("cos")(x))^(frac(1, 2)) = 0',
            "x^2^3": "x^(2^(3)) = 0",
            "(x^2)^3": "(x^(2))^(3) = 0",
            "(-2)^x": "(- 2)^(x) = 0",
            "-2^2": "- 2^(2) = 0",
            "x^-2": "x^(- 2) = 0",
            "exp(x)^2.0000000000000001": "(e^(x))^(2.0000000000000001) = 0",  # el literal de MAT-05 se conserva
        }
        for texto, esperado in casos_potencias.items():
            with self.subTest(texto=texto):
                self.assertEqual(self.ecuacion(texto), esperado)

    def test_multiplicacion_implicita_y_ambos_miembros(self):
        self.assertEqual(self.ecuacion("10^-3 x - 1"), "10^(- 3) x - 1 = 0")
        self.assertEqual(self.ecuacion("x/(2x+1) = 3/4"), "frac(x, 2 x + 1) = frac(3, 4)")
        self.assertEqual(self.ecuacion("e^(−x) + cos(x) = 0.5"), 'e^(- x) + op("cos")(x) = 0.5')
        self.assertEqual(self.ecuacion("2·3x - 1"), "2 dot.op 3 x - 1 = 0")  # dos números nunca se yuxtaponen


class PruebasIterativos(Semantica):
    claves = ("g17",)

    def metodos(self):
        texto, _ = self.fuente_de("g17")
        jacobi = texto[texto.index('#etiqueta("Jacobi")'):texto.index('#etiqueta("Gauss-Seidel")')]
        gauss = texto[texto.index('#etiqueta("Gauss-Seidel")'):]
        return jacobi, gauss

    @staticmethod
    def despejes(parte):
        """Las líneas de los despejes (una por incógnita) de un método."""
        bloque = parte[parte.index("Despejes"):]
        bloque = bloque[bloque.index("$") + 1:]
        return [linea.strip(" \\\n") for linea in bloque[:bloque.index("$")].split("\\\n")]

    def test_jacobi_usa_solo_la_iteracion_anterior(self):
        jacobi, _ = self.metodos()
        despejes = self.despejes(jacobi)
        self.assertEqual(len(despejes), 4)
        self.assertTrue(despejes[1].startswith("x_(2)^((k)) &= 1 - frac(3, 4) x_(1)^((k - 1))"), despejes[1])
        for linea in despejes:
            # A la derecha de «=» nada usa k: x⁽ᵏ⁾ solo aparece como la incógnita despejada.
            self.assertNotIn("^((k))", linea.split("&=", 1)[1], linea)
        self.assertIn("simultánea", jacobi)

    def test_gauss_seidel_usa_las_componentes_recien_calculadas(self):
        _, gauss = self.metodos()
        x1, x2, x3, x4 = self.despejes(gauss)
        # x₁ aún no tiene componentes nuevas; cada xᵢ usa x⁽ᵏ⁾ para j < i y x⁽ᵏ⁻¹⁾ para j > i.
        self.assertNotIn("^((k))", x1.split("&=", 1)[1])
        self.assertEqual(x2, "x_(2)^((k)) &= 1 - frac(3, 4) x_(1)^((k)) - frac(2, 5) x_(3)^((k - 1)) + x_(4)^((k - 1))")
        self.assertIn("5 - x_(1)^((k)) + frac(1, 3) x_(2)^((k)) - frac(1, 2) x_(4)^((k - 1))", x3)
        self.assertEqual(x4, "x_(4)^((k)) &= frac(6 - 2 x_(1)^((k)) - x_(2)^((k)) - frac(1, 4) x_(3)^((k)), frac(3, 2))")
        self.assertIn("secuencial", gauss)

    def test_factores_unitarios_y_diagonal_uno_sin_ruido(self):
        for parte in self.metodos():
            for linea in self.despejes(parte):
                self.assertNotIn("frac(1, 1)", linea)
                self.assertNotRegex(linea, r"(?<![\d.])1 x_\(")  # el coeficiente 1 no se escribe
                self.assertNotIn("(2)", linea.split("&=", 1)[1].replace("x_(2)", ""))  # ni «(2/3)» entre paréntesis
                self.assertFalse(linea.endswith(", 1)"), linea)  # ni una división entre 1




def junto(texto):
    """Sin espacios: las fórmulas de la fuente Typst se comparan sin depender de cómo se espacian."""
    return texto.replace(" ", "")


def resultados(documento):
    """Los recuadros de resultado del documento: [(rótulo, estado, texto del recuadro)]."""
    salida = []
    for b in documento["bloques"]:
        if b["tipo"] == "resultado":
            texto = limpio("\n".join(escritura.bloque(x) for x in b["bloques"]))
            salida.append((b["rotulo"], b["estado"], texto))
    return salida


class PruebasRaices(Semantica):
    """El veredicto sale de clasificacion, evidencia_raiz y cota (esquema 3), nunca solo de convergio."""

    claves = ("g30", "g41", "g42", "g46", "g47", "l6b")

    def unico(self, clave, nivel=modelo.COMPLETO):
        _, documento = self.fuente_de(clave, nivel)
        (rotulo, estado, texto), = resultados(documento)
        return rotulo, estado, texto, documento

    def test_biseccion_certificada_con_intervalo_y_cota_por_exceso(self):
        rotulo, estado, texto, _ = self.unico("g30")
        self.assertEqual((rotulo, estado), ("Raíz aproximada", "aproximado"))
        self.assertIn("Existencia: hay una raíz en", texto)
        self.assertIn("Cota de error certificada", texto)
        self.assertIn("9.54 times 10^(-7)", texto)        # 9.5367…·10⁻⁷ redondeada hacia arriba, nunca 9.53
        self.assertIn('ε=10^("−6")', junto(texto))         # la tolerancia como se escribió, no 1.00·10⁻⁶
        self.assertIn(": cumplido.", texto)

    def test_newton_que_cumple_tolerancias_no_es_raiz_certificada(self):
        for clave in ("g42", "g47"):
            with self.subTest(clave=clave):
                rotulo, estado, texto, documento = self.unico(clave)
                self.assertEqual((rotulo, estado), ("Aproximación sin raíz certificada", "sin_certificar"))
                self.assertIn(": cumplido.", texto)  # los criterios numéricos se cumplieron…
                self.assertIn("Existencia: no certificada", texto)  # …y eso no prueba que haya raíz
                self.assertIn("Cota de error: no se ofrece", texto)
                self.assertNotIn("Raíz aproximada", texto)
                self.assertIn("una aproximación de raíz no está certificada", " ".join(documento["avisos"]))

    def test_secante_con_cambio_de_signo_certificado_pero_sin_cota(self):
        rotulo, estado, texto, _ = self.unico("g41")
        self.assertEqual(rotulo, "Raíz aproximada")
        self.assertIn("Existencia: hay una raíz en", texto)
        # 1.3323909650247538 queda por debajo del extremo binario archivado: hacia fuera, la última cifra sube (RPDF-01).
        self.assertIn(r"[1.3322254507283848\,1.3323909650247539]", junto(texto))
        self.assertIn("hacia fuera", texto)
        self.assertIn("Cota de error: no se ofrece. En un método abierto", texto)

    def test_cero_verificado_en_un_extremo_sin_iteraciones_inventadas(self):
        rotulo, estado, texto, documento = self.unico("g46")
        self.assertEqual((rotulo, estado), ("Cero verificado", "exacto"))
        self.assertIn("x = 0", texto)
        self.assertIn('abs(x-"raíz")=0', junto(texto))
        fuente_typ, _ = self.fuente_de("g46")
        self.assertNotIn("Iteraciones", fuente_typ)
        self.assertIn("f(a)approx0.70710678", junto(fuente_typ))  # redondeado: ≈, no =
        self.assertIn("f(b)=0", junto(fuente_typ))
        pies = [b["pie"] for b in documento["bloques"] if b["tipo"] == "grafica"]
        self.assertTrue(any("no necesitó iterar" in pie for pie in pies), pies)

    def test_sin_convergencia_por_dominio(self):
        rotulo, estado, texto, _ = self.unico("l6b")
        self.assertEqual((rotulo, estado), ("Sin convergencia", "sin_convergencia"))
        self.assertIn("no es una raíz confirmada", texto)
        self.assertIn(": no cumplido.", texto)

    def test_respuestas_conserva_el_significado_del_veredicto(self):
        for clave, esperado in (("g42", "Aproximación sin raíz certificada"), ("g30", "Raíz aproximada"), ("g46", "Cero verificado")):
            with self.subTest(clave=clave):
                rotulo, _, texto, _ = self.unico(clave, modelo.RESPUESTAS)
                self.assertEqual(rotulo, esperado)
                self.assertIn("Existencia", texto)
                self.assertIn("Cota de error", texto)

    def test_igualdad_solo_si_el_valor_no_esta_redondeado(self):
        texto, _ = self.fuente_de("g30")
        self.assertIn("f(a)=-9", junto(texto))
        self.assertIn("f(b)=6", junto(texto))
        self.assertIn("xapprox2.706528663635254", junto(texto))  # la aproximación se escribe completa, con ≈

    def test_las_graficas_dibujan_la_construccion_de_cada_metodo(self):
        def svgs(clave):
            _, documento = self.fuente_de(clave)
            return list(documento["recursos"].values())
        biseccion, = svgs("g30")
        self.assertIn("b − a =", biseccion)                    # la escalera de intervalos
        newton, = svgs("g42")       # esquema 4 (#171): el encuadre archivado ya es el de la primera tangente
        self.assertNotIn("zona ampliada", newton)
        self.assertEqual(newton.count("stroke-dasharray=\"6 3\""), 3 + 1)  # tres tangentes (+ la muestra de la leyenda)
        self.assertIn("x₀", newton)
        secante = "".join(svgs("g41"))
        self.assertIn("recta secante", secante)
        self.assertIn("x₁", secante)
        cero, = svgs("g46")
        self.assertIn("cero verificado", cero)
        self.assertNotIn("stroke-dasharray=\"6 3\"", cero.split("<text")[0])

    def test_un_encuadre_ancho_se_amplia_en_un_detalle(self):
        """Los esquemas ≤ 3 archivaban encuadres amplios: si las iteraciones caben en una franja, se amplían."""
        import math

        from frontend.web.calculadora.exportacion import graficas_raices
        from frontend.web.calculadora.resoluciones import contrato

        _, texto = self.cuaderno.obtener(self.ids["g42"])
        r = contrato.leer(texto)["resultado"]["resultado"]
        xs = [-1.5 + 0.05 * i for i in range(241)]
        ancha = {"tipo": "funcion", "intervalo": [xs[0], xs[-1]], "x": xs,
                 "y": [x * x - 3 * math.sin(x) - math.log(x + 2) for x in xs]}
        general, detalle = (svg for svg, _ in graficas_raices.raices("newton_raphson", ancha, r))
        self.assertIn("zona ampliada", general)
        self.assertNotIn("stroke-dasharray=\"6 3\"", general)  # sin tangentes ilegibles en la vista general
        self.assertEqual(detalle.count("stroke-dasharray=\"6 3\""), 3 + 1)

    def test_sin_muestras_utilizables_no_hay_grafica_ni_reevaluacion(self):
        """Lo que contrato.grafica_archivada rechaza, o una serie sin ningún punto evaluable, no se dibuja."""
        import sqlite3
        from contextlib import closing

        from frontend.web.calculadora.resoluciones import contrato

        identificador = self.ids["g42"]
        _, texto = self.cuaderno.obtener(identificador)
        for nombre, cambio in (("rechazada", lambda g: g.update(x=list(reversed(g["x"])))),
                               ("sin puntos", lambda g: g.update(y=[None] * len(g["y"])))):
            with self.subTest(nombre):
                doc = contrato.leer(texto)
                cambio(doc["grafica"])
                with closing(sqlite3.connect(self.archivo)) as db, db:
                    db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (contrato.serializar(doc), identificador))
                modulo_almacen._ALMACENES.clear()
                self.cuaderno = modulo_almacen.almacen()
                fuente_typ, documento = self.fuente_de("g42")
                self.assertFalse(documento["recursos"])
                self.assertIn("no conserva muestras de f utilizables", fuente_typ)


class PruebasRaicesHistoricas(Semantica):
    """Esquemas 1 y 2: el veredicto y la cota del cálculo histórico, sin certificarlos con el motor actual."""

    claves = ("g30",)

    def test_esquema_2_se_cita_como_calculo_historico(self):
        import sqlite3
        from contextlib import closing

        from frontend.web.calculadora.resoluciones import contrato

        identificador = self.ids["g30"]
        _, texto = self.cuaderno.obtener(identificador)
        historica = contrato.leer(texto)
        historica["herramienta"]["esquema"] = 2
        for campo in ("evidencia_raiz", "intervalo_certificado"):
            historica["resultado"]["resultado"].pop(campo, None)
        historica["resultado"]["resultado"]["c"] = 123.25
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET huella = ?, documento = ? WHERE id = ?",
                       (contrato.huella("metodos-cerrados", 2, historica["entrada"]), contrato.serializar(historica), identificador))
        modulo_almacen._ALMACENES.clear()
        self.cuaderno = modulo_almacen.almacen()
        _, documento = self.fuente_de("g30")
        (rotulo, estado, texto), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Raíz aproximada (cálculo histórico)", "historico"))
        self.assertIn("123.25", texto)                      # el valor guardado, sin recalcular
        self.assertIn("no los recalcula ni los certifica", texto)
        self.assertNotIn("Existencia", texto)
        self.assertNotIn("certificada", texto.replace("no los recalcula ni los certifica", ""))
        pies = " ".join(b["pie"] for b in documento["bloques"] if b["tipo"] == "grafica")
        self.assertIn("cálculo histórico", pies)


class PruebasPresentadores(Semantica):
    """Revisión transversal: lo que cada presentador afirma, en los tres niveles de detalle."""

    claves = ("g13gs", "g20i", "g51", "g59", "g63", "l8a", "l9a", "l10")

    def test_independencia_relacion_y_verificacion(self):
        texto, documento = self.fuente_de("g63")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual(estado, "exacto")
        self.assertIn("linealmente dependientes (rango 3 de 4)", recuadro)
        self.assertIn("-v_(1)-v_(2)+v_(4)=𝟎", junto(recuadro))  # α = (−1, −1, 0, 1)
        self.assertIn(r"-(1\,2\,0\,1)-(0\,1\,1\,-1)+(1\,3\,1\,0)=(0\,0\,0\,0)", junto(recuadro))
        self.assertIn("v_(4)=v_(1)+v_(2)", junto(recuadro))

    def test_inconsistente_con_el_signo_menos_tipografico(self):
        _, documento = self.fuente_de("g51")
        (_, estado, recuadro), = resultados(documento)
        self.assertEqual(estado, "exacto")
        self.assertIn("Inconsistente", recuadro)
        self.assertIn("0 = −20/7", recuadro)       # «−» de signo, no el guion «-20/7» del texto guardado
        self.assertNotIn("#\"\";", recuadro)        # ni párrafos vacíos

    def test_inversa_con_el_determinante_como_matematica(self):
        _, documento = self.fuente_de("g20i")
        (_, _, recuadro), = resultados(documento)
        self.assertIn('op("det")(A)=-146!=0', junto(recuadro).replace("≠", "!="))

    def test_operaciones_no_repite_el_resultado_al_final_del_desarrollo(self):
        texto, documento = self.fuente_de("g59")
        expresion1 = texto[texto.index('#etiqueta("Expresión 1")'):texto.index('#etiqueta("Expresión 2")')]
        desarrollo, recuadro = expresion1.split("#resultado(", 1)
        self.assertIn("1 + (- 1)", desarrollo)        # la suma entrada a entrada…
        self.assertNotIn("= mat(", desarrollo.split("mat(", 1)[1])  # …sin «= [resultado]» detrás
        self.assertIn("A + B = mat(", recuadro)        # el resultado, una sola vez
        error = texto[texto.index('#etiqueta("Expresión 4")'):]
        self.assertIn("No se puede calcular AB", error)

    def test_cofactores_anidados_con_su_propio_ambito(self):
        texto, _ = self.fuente_de("l8a")
        self.assertIn("#anidado[", texto)
        dentro = texto[texto.index("#anidado["):]
        self.assertIn("se cuentan dentro de", dentro[:600])
        self.assertIn("#etiqueta[$a_(11) = - 4$]", texto)  # cada término dice su entrada, como la app

    def test_conjuntos_tabla_completa_y_cardinales(self):
        texto, _ = self.fuente_de("l9a")
        self.assertIn('"2, 7, 8, 9, 10"', texto)        # la tabla no abrevia; el diagrama sí («(+1)»)
        texto10, _ = self.fuente_de("l10")
        self.assertIn("abs(A ∪ B ∪ C) = abs(A) + abs(B)", texto10)

    def test_los_niveles_reducidos_conservan_veredictos_y_advertencias(self):
        for nivel in (modelo.ESENCIAL, modelo.RESPUESTAS):
            with self.subTest(nivel=nivel):
                _, documento = self.fuente_de("g13gs", nivel)
                (rotulo, estado, recuadro), = resultados(documento)
                # El título que guardó la app (#170): cumplir o no las tolerancias, no «converger».
                titulo = "Gauss-Seidel no cumple las tolerancias en 150 iteraciones"
                self.assertEqual((rotulo, estado), (titulo, "sin_convergencia"))
                self.assertIn("no una solución del sistema", recuadro)
                self.assertIn(titulo, " ".join(documento["avisos"]))
                _, documento = self.fuente_de("g59", nivel)
                self.assertIn("No se puede calcular AB", escritura.fuente(documento, opciones(nivel=nivel)))


class PruebasContraejemplos168(Semantica):
    """Los contraejemplos de tests/test_fiabilidad_raices.py, tal como los guarda la app y los compone el PDF."""

    claves = ("l13a",)  # el ejercicio L13 entra completo: l13a … l13e

    def veredictos(self):
        arbol = fuente.proyecto(self.proyecto)
        documento = modelo.documento(arbol, opciones(portada=False, indice=False))
        return resultados(documento)

    def test_cada_contraejemplo_con_su_veredicto(self):
        rotulos = [(rotulo, estado) for rotulo, estado, _ in self.veredictos()]
        self.assertEqual(rotulos, [
            ("Sin convergencia", "sin_convergencia"),                    # Newton cerca del mínimo: agota iteraciones
            ("Aproximación sin raíz certificada", "sin_certificar"),  # secante: tolerancias cumplidas cerca de un mínimo > 0
            ("Método no aplicable", "sin_convergencia"),                 # bisección: signo sin certificar
            ("Aproximación sin raíz certificada", "sin_certificar"),  # Newton: cero de máquina sin verificar
            ("Cero verificado", "exacto"),                               # cancelación con raíz racional exacta
        ])

    def test_un_cero_de_maquina_sin_verificar_no_se_escribe_como_igualdad(self):
        _, _, texto = self.veredictos()[3]
        self.assertIn("abs(f(x))approx0", junto(texto))
        self.assertNotIn("f(x)=0", junto(texto))
        self.assertIn("Existencia: no certificada", texto)


class PruebasCompatibilidadIterativos(Semantica):
    """Esquema 2 de Jacobi/Gauss-Seidel (#170): la clasificación exacta decide antes que las tolerancias."""

    claves = ("l14a",)  # el ejercicio L14 entra completo: l14a, l14b y l14c

    def test_incompatible_sin_iteraciones_ni_despejes(self):
        texto, documento = self.fuente_de("l14a")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Sistema incompatible", "exacto"))
        self.assertIn("El sistema carece de solución.", recuadro)
        self.assertIn('op("rango")(A)=1', junto(recuadro))
        self.assertIn('op("rango")(Abar.vb)=2', junto(recuadro))  # [A | b]
        self.assertIn("antes de iterar", recuadro)
        for ausente in ("Despejes", "x^((0))", "Residuos de la última"):
            self.assertNotIn(ausente, texto)
        self.assertIn("el sistema es incompatible", " ".join(documento["avisos"]))

    def test_indeterminado_verificado_es_una_de_infinitas_soluciones(self):
        texto, documento = self.fuente_de("l14b")
        self.assertIn("Sistema compatible indeterminado. Hay infinitas soluciones.", texto)
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Solución verificada", "exacto"))
        self.assertIn("El residuo exacto es cero.", recuadro)
        self.assertIn('dependede";$x^((0))$', junto(recuadro))
        self.assertIn(r"$x^((2))=(2\,0)$", junto(recuadro))  # componentes completas: «=», no «≈»

    def test_residuo_exacto_cero_es_solucion_aunque_el_criterio_quede_indefinido(self):
        from frontend.web.calculadora.resoluciones import contrato

        _, texto = self.cuaderno.obtener(self.ids["l14c"])
        metodo, = contrato.leer(texto)["resultado"]["iterativos"]["metodos"]
        self.assertEqual((metodo["estado"], metodo["convergio"], metodo["solucion_verificada"]),
                         ("criterio_indefinido", False, True))  # la premisa del caso
        _, documento = self.fuente_de("l14c")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Solución verificada", "exacto"))
        self.assertNotIn("no una solución", recuadro)
        self.assertFalse(documento["avisos"])

    def test_esquema_1_se_cita_como_calculo_historico(self):
        import sqlite3
        from contextlib import closing

        from frontend.web.calculadora.resoluciones import contrato

        identificador = self.ids["l14b"]
        _, texto = self.cuaderno.obtener(identificador)
        historica = contrato.leer(texto)
        historica["herramienta"]["esquema"] = 1
        r = historica["resultado"]["iterativos"]
        for campo in ("clasificacion", "rango_a", "rango_aumentada", "ecuaciones_normalizadas"):
            r.pop(campo, None)
        for metodo in r["metodos"]:
            metodo.pop("solucion_verificada", None)
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET huella = ?, documento = ? WHERE id = ?",
                       (contrato.huella("metodos-iterativos", 1, historica["entrada"]), contrato.serializar(historica),
                        identificador))
        modulo_almacen._ALMACENES.clear()
        self.cuaderno = modulo_almacen.almacen()
        texto, documento = self.fuente_de("l14b")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Aproximación del cálculo histórico", "historico"))
        self.assertIn("antes de verificar la compatibilidad algebraica", recuadro)
        self.assertNotIn("Solución verificada", texto)
        self.assertNotIn("compatible", texto.replace("compatibilidad", ""))

    def test_residuo_no_nulo_que_seria_cero_en_float(self):
        from frontend.web.calculadora.exportacion.presentadores import iterativos

        self.assertEqual(junto(escritura.mat(iterativos._residuo(None))), '0<"magnitud"<5times10^(-324)')


# Una matriz o un vector columna en la fuente Typst, sin espacios (``junto``).
MAT = 'mat(delim:"[",row-gap:#0.5em,column-gap:#0.75em,'


class PruebasOperaciones(Semantica):
    """Modalidades de Operaciones (#172, MAT-09): cada una con su veredicto, sus lados y su procedimiento."""

    claves = ("l15a",)  # el ejercicio L15 entra completo: l15a … l15e

    def test_igualdades_constantes_con_veredicto_y_explicacion_propios(self):
        texto, documento = self.fuente_de("l15a")
        (r1, e1, t1), (r2, e2, t2), *_ = resultados(documento)
        self.assertEqual((r1, e1), ("Misma expresión lineal", "exacto"))
        self.assertEqual((r2, e2), ("No es la misma expresión lineal", "exacto"))
        self.assertIn("Ambos lados representan el mismo vector constante [2, −1/2].", t1)
        self.assertIn("vectores constantes distintos. El izquierdo es [2, −1/2] y el derecho es [3, −1/2].", t2)
        # Los dos lados evaluados, con su fracción exacta.
        self.assertIn("u=" + MAT + "2;-frac(1,2))", junto(t1))
        self.assertIn("v=" + MAT + "2;-frac(1,2))", junto(t1))
        self.assertIn("w=" + MAT + "3;-frac(1,2))", junto(t2))
        # El defecto del #169: «u = v = "u = v"», el mismo bloque para ambos veredictos.
        self.assertNotIn('="u=v"', junto(texto))
        self.assertNotIn('="u=w"', junto(texto))

    def test_vector_cero_cancelacion_y_error_del_lote(self):
        texto, documento = self.fuente_de("l15a")
        recuadros = resultados(documento)
        self.assertEqual(len(recuadros), 4)  # la quinta expresión se registró con su error
        self.assertIn("Ambos lados representan el vector cero.", recuadros[2][2])
        self.assertIn("Ambos lados representan el mismo vector constante [2, −1/2].", recuadros[3][2])
        self.assertIn("La expresión está incompleta.", texto)
        self.assertIn("1 de 5 expresiones terminaron con error", " ".join(documento["avisos"]))
        # Una forma lineal con coeficiente fraccionario es ½x₁ − 3, no 1/(2x₁ − 3).
        self.assertIn("t=" + MAT + "frac(1,2)x_(1)-3;x_(2))", junto(texto))
        self.assertNotIn('frac(1,"2x1', junto(texto))

    def test_igualdades_numericas_e_incomparables(self):
        texto, documento = self.fuente_de("l15b")
        self.assertEqual([(r, e) for r, e, _ in resultados(documento)], [
            ("Los resultados son diferentes", "exacto"), ("Ambos lados coinciden", "exacto"),
            ("No se pueden comparar ambos lados", "sin_convergencia")])
        recuadros = [t for _, _, t in resultados(documento)]
        self.assertIn("AB=" + MAT + "2,1;4,3)", junto(recuadros[0]))
        self.assertIn("BA=" + MAT + "3,4;1,2)", junto(recuadros[0]))
        self.assertIn("Ambos lados producen [6, 16] para los valores dados.", recuadros[1])
        self.assertIn("una matriz 2×2 y el lado derecho es un vector de 2 componentes", recuadros[2])
        self.assertIn("los lados de A = u no se pueden comparar", " ".join(documento["avisos"]))
        # Completo: cada producto con su fila por columna, sin pegarle la igualdad guardada del vector.
        self.assertIn("AB=" + MAT + "1dot.op0+2dot.op1,1dot.op1+2dot.op0;", junto(texto))
        self.assertIn("Au=" + MAT + "1dot.op1+2dot.op2;3dot.op1+4dot.op2)=" + MAT + "5;11)", junto(texto))
        self.assertNotIn(r"[5\,11]", junto(texto))

    def test_los_niveles_conservan_veredictos_lados_y_errores(self):
        for clave in ("l15a", "l15b", "l15c", "l15d", "l15e"):
            completo = resultados(self.fuente_de(clave)[1])
            for nivel in (modelo.ESENCIAL, modelo.RESPUESTAS):
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    self.assertEqual(resultados(documento), completo)
                    self.assertNotIn("dot.op", texto.split("#resultado(")[0])  # el desarrollo es de Completo
        for nivel in (modelo.ESENCIAL, modelo.RESPUESTAS):
            self.assertIn("La expresión está incompleta.", self.fuente_de("l15a", nivel)[0])

    def test_determinacion_de_la_matriz_desconocida(self):
        texto, documento = self.fuente_de("l15c")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Matriz A determinada", "exacto"))
        self.assertIn("A=" + MAT + "3,-2;frac(1,2),4)", junto(recuadro))
        self.assertIn("se cumpla para todos los valores de", recuadro)
        self.assertNotIn("Ax=b=", junto(texto))  # el defecto: «Ax = b = [A]»
        self.assertIn('a_(1)=[3\\,frac(1,2)]^("T")', junto(texto))  # comparación de coeficientes
        self.assertIn('Componente2:";$frac(1,2)x_(1)+4x_(2)$#"coincide.', junto(texto))

    def test_combinacion_inconsistente_con_su_procedimiento(self):
        texto, documento = self.fuente_de("l15d")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertIn("No: b no es combinación lineal de u y v.", recuadro)
        self.assertIn("El sistema asociado no tiene solución.", recuadro)
        self.assertIn("F_(2)arrow.lF_(2)-2F_(1)", junto(texto))  # Gauss-Jordan guardado
        self.assertIn("equivale a 0 = −1", texto)
        self.assertNotIn("no se pudo componer", texto)

    def test_subexpresion_con_su_propio_texto(self):
        texto, documento = self.fuente_de("l15e")
        (_, _, recuadro), = resultados(documento)
        self.assertIn("A+B=" + MAT + "4,6)", junto(recuadro))
        self.assertNotIn("A+B+C=", junto(texto))  # [4, 6] es A + B, no A + B + C
        self.assertIn("Se calculó solo la subexpresión A + B de A + B + C", texto)


class PruebasOperacionesHistoricas(Semantica):
    """Esquema 1 de Operaciones (antes del #172): se lee como se archivó; la explicación de MAT-09 no se afirma."""

    claves = ("l15a",)

    def test_esquema_1_con_la_explicacion_de_mat09(self):
        from unittest import mock

        from frontend.web.calculadora.resoluciones import contrato
        from tests.test_expresiones_multiples_web import EVALUADOR

        cero, distinto = "Ambos lados representan la expresión lineal 0.", "Los lados no representan la misma expresión lineal."
        identificador = self.ids["l15a"]
        doc = contrato.leer(self.cuaderno.obtener(identificador)[1])
        doc["herramienta"]["esquema"] = 1
        archivado = contrato.decodificar(doc["resultado"])
        for indice, mensaje in ((0, cero), (1, distinto), (2, cero)):
            archivado["resultados"][indice]["resultado"]["mensaje"] = mensaje
        doc["resultado"] = contrato.codificar(archivado)
        historico = contrato.serializar(doc)
        huella = contrato.huella(doc["herramienta"]["id"], 1, doc["entrada"], ruta="operaciones-matrices")
        with self.cuaderno.conexion() as db:
            db.execute("UPDATE resoluciones SET documento = ?, huella = ? WHERE id = ?", (historico, huella, identificador))
        with mock.patch(EVALUADOR, side_effect=AssertionError("recalculó")), \
                mock.patch("backend.expresiones_matriciales.evaluar", side_effect=AssertionError("recalculó")):
            _, documento = self.fuente_de("l15a")
        r = resultados(documento)
        # El veredicto archivado no cambia; la explicación sale de los lados y del veredicto archivados.
        self.assertEqual([x[:2] for x in r], [("Misma expresión lineal", "exacto"), ("No es la misma expresión lineal", "exacto"),
                                              ("Misma expresión lineal", "exacto"), ("Misma expresión lineal", "exacto")])
        self.assertIn("Ambos lados representan el mismo vector constante [2, −1/2].", r[0][2])
        self.assertIn("El izquierdo es [2, −1/2] y el derecho es [3, −1/2].", r[1][2])
        self.assertIn("Ambos lados representan el vector cero.", r[2][2])
        for (_, _, recuadro), mensaje in zip(r, (cero, distinto, cero)):
            self.assertIn('#nota("historico")', recuadro)
            self.assertIn(f"guardó «{mensaje}»", recuadro)  # citado como del cálculo histórico…
            self.assertEqual(recuadro.count(mensaje), 1)      # …y nunca afirmado fuera de la cita
        self.assertNotIn("historico", r[3][2])  # un mensaje válido del esquema 1 se muestra tal cual
        self.assertEqual(sum("MAT-09" in a for a in documento["avisos"]), 3)
        # El documento, su huella y su identidad siguen como se archivaron.
        self.assertEqual(self.cuaderno.obtener(identificador)[1], historico)
        with self.cuaderno.conexion() as db:
            self.assertEqual(db.execute("SELECT huella FROM resoluciones WHERE id = ?", (identificador,)).fetchone()[0], huella)


class PruebasMetodosCerradosGemelos(CuadernoTemporal, SimpleTestCase):
    """Bisección y Regla falsa con los mismos datos: dos resoluciones, cada una con su método y su procedimiento."""

    def test_coexisten_en_un_proyecto_con_su_identidad(self):
        cuaderno = modulo_almacen.almacen()
        datos = casos.raiz("x^2-3", a="1", b="2")
        plan = [("Métodos cerrados", "G1", "Mismos datos, dos métodos", "",
                 [("biseccion", "biseccion", datos), ("regla", "regla", datos)])]
        proyecto, ids, fallidos = casos.poblar(Client(), cuaderno, plan, "Gemelos")
        self.addCleanup(trabajos.limpiar)
        self.assertEqual(fallidos, [])
        self.assertNotEqual(ids["biseccion"], ids["regla"])
        documento = modelo.documento(fuente.proyecto(proyecto), opciones(portada=False, indice=False))
        rotulos = [b["herramienta"] for b in documento["bloques"] if b["tipo"] == "resolucion"]
        self.assertEqual(len(rotulos), 2)
        self.assertIn("Bisección", rotulos[0])
        self.assertIn("Regla falsa", rotulos[1])
        texto = limpio(escritura.fuente(documento, opciones()))
        biseccion, regla = texto.split("#resolucion(")[1:]
        self.assertIn("1.5", biseccion)          # c₁ = (1 + 2)/2
        self.assertIn("1.66666667", regla)       # x_r₁ = 5/3
        self.assertNotIn("1.66666667", biseccion)
        # Criterio absoluto: la columna Ea es el criterio (como en la app), sin una columna «Criterio» repetida.
        (_, _), (encabezado, filas) = tablas(documento)
        self.assertEqual(encabezado[-2:], ['$abs(x_(r\,i)-x_(r\,i-1))"(criterio)"$', '$x_(r)"sustituyea"$'])
        self.assertEqual(filas[1][4:8], ["$-0.222222$", "$1$", "$-0.016529$", "$0.060606$"])


class PruebasAxbLuCramer(Semantica):
    """Ax = b por LU y por Cramer: cada método con su procedimiento; sin aplicarse, «Método no aplicable»."""

    claves = ("l16a",)  # el ejercicio L16 entra completo: l16a … l16e

    def test_lu_con_sus_dos_sustituciones(self):
        texto, documento = self.fuente_de("l16a")
        for fragmento in ("Factorización A = LU", "Resolver Ly = b", "Resolver Ux = y", "La última columna contiene y."):
            self.assertIn(fragmento, texto)
        self.assertIn("L=" + MAT + "1,0,0;-frac(3,2),1,0;-1,4,1)", junto(texto))
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Resultado", "exacto"))
        # x = [x₁; x₂; x₃] = [2; 3; −1]; la columna de incógnitas no se escribe como «['x1']».
        self.assertIn("x=" + MAT + "x_(1);x_(2);x_(3))=" + MAT + "2;3;-1)", junto(recuadro))
        self.assertNotIn("\"'\"", texto)
        esencial, _ = self.fuente_de("l16a", modelo.ESENCIAL)
        self.assertIn("Resolver Ux = y", esencial)
        self.assertNotIn("Resolver Ly = b", self.fuente_de("l16a", modelo.RESPUESTAS)[0])

    def test_lu_singular_clasifica_sin_solucion_unica(self):
        texto, documento = self.fuente_de("l16b")
        self.assertIn("El bloque izquierdo no es la identidad.", texto)
        self.assertIn("U es singular", texto)
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Resultado", "exacto"))
        self.assertIn("Ax = b no tiene solución.", recuadro)

    def test_cramer_con_cada_determinante_y_su_cociente(self):
        texto, documento = self.fuente_de("l16d")
        self.assertIn('D=op("det")(A)=', junto(texto))
        for i in (1, 2, 3):
            self.assertIn(f'D_({i})=op("det")(A_({i}))=', junto(texto))
            self.assertIn(f"x_({i})=D_({i})slashD=", junto(texto))
            self.assertIn(f"En este desarrollo, A representa A{'₁₂₃'[i - 1]}.", texto)
        (_, _, recuadro), = resultados(documento)
        self.assertIn("=" + MAT + "2;3;-1)", junto(recuadro))
        self.assertNotIn("#anidado[", self.fuente_de("l16d", modelo.ESENCIAL)[0])  # el cálculo de cada D es de Completo

    def test_lu_y_cramer_no_aplicables(self):
        for clave, enunciado in (("l16c", "Factorización LU sin permutaciones no aplicable."),
                                 ("l16e", "Regla de Cramer no aplicable: D = 0.")):
            for nivel in modelo.NIVELES:
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    (rotulo, estado, recuadro), = resultados(documento)
                    self.assertEqual((rotulo, estado), ("Método no aplicable", "sin_convergencia"))
                    self.assertIn(enunciado, recuadro)
                    self.assertEqual(texto.count("Cramer requiere det(A)"), int(clave == "l16e"))  # una vez, en el resultado
                    # «Antes de guardar» conserva «LU» y «D = 0»: solo la inicial pasa a minúscula.
                    self.assertIn(enunciado[:1].lower() + enunciado[1:].rstrip("."), " ".join(documento["avisos"]))


class PruebasInversa2x2(Semantica):
    """Inversa: la regla directa 2×2 (antes «no se pudo componer») y las aplicaciones con su procedimiento."""

    claves = ("l17a",)  # L17 completo: l17a y l17b

    def test_regla_directa_con_su_procedimiento_y_comprobacion(self):
        texto, documento = self.fuente_de("l17a")
        self.assertNotIn("no se pudo componer", texto)
        self.assertIn("frac(1,ad-bc)dot.op" + MAT + "d,-b;-c,a)", junto(texto))
        self.assertIn("ad-bc=2dot.op3-1dot.op5=6-5=1", junto(texto))
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertEqual((rotulo, estado), ("Resultado", "exacto"))
        self.assertIn('A^("−1")=' + MAT + "3,-1;-5,2)", junto(recuadro))
        self.assertIn("Ambos productos son la identidad", texto)
        respuestas, documento = self.fuente_de("l17a", modelo.RESPUESTAS)
        self.assertNotIn("ad-bc=", junto(respuestas))
        self.assertEqual(resultados(documento)[0][2], recuadro)

    def test_singular_sin_inversa(self):
        texto, documento = self.fuente_de("l17b")
        (rotulo, estado, recuadro), = resultados(documento)
        self.assertIn("A no es invertible", recuadro)
        self.assertIn("Como ad − bc = 0, A es una matriz no invertible.", texto)
        self.assertNotIn("Se intercambian", texto)

    def test_aplicaciones_con_su_procedimiento_y_su_comprobacion(self):
        texto, documento = self.fuente_de("l17c")
        self.assertIn('A^("T")=' + MAT + "2,5;1,3)", junto(texto))  # Aᵀ y su propia inversión
        self.assertIn("La matriz final es [I | (Aᵀ)⁻¹]".lower(), texto.lower())
        (_, _, recuadro), = resultados(documento)
        self.assertIn(MAT + "3,-5;-1,2)", junto(recuadro))
        texto, documento = self.fuente_de("l17d")
        (rotulo, _, recuadro), = resultados(documento)
        self.assertIn("B no tiene inversa", recuadro)                # antes se omitía en silencio
        self.assertIn("b no tiene inversa", " ".join(documento["avisos"]).lower())
        for nivel in modelo.NIVELES:
            with self.subTest(nivel=nivel):
                texto, documento = self.fuente_de("l17e", nivel)
                (_, _, recuadro), = resultados(documento)
                self.assertIn("x=A^(\"−1\")b=" + MAT + "1;-1)", junto(recuadro))
                self.assertIn("Comprobación:", recuadro)
                self.assertEqual("(A^(\"−1\")b)_(1)=" in junto(texto), nivel == modelo.COMPLETO)


def tablas(documento):
    """Las tablas del documento como (encabezado, filas) en celdas de la fuente Typst, sin espacios."""
    return [([junto(escritura.celda(c)) for c in b["encabezado"]], [[junto(escritura.celda(c)) for c in f] for f in b["filas"]])
            for b in documento["bloques"] if b["tipo"] == "tabla"]


class PruebasTablasMetodosCerrados(Semantica):
    """Bisección y Regla falsa: en Completo, todas las columnas de la app con los valores archivados; en Esencial, las
    que siguen el método; en Respuestas, ninguna tabla."""

    claves = ("g30", "l6a", "l19a")  # L19: Bisección relativa y porcentual (RPDF-08)

    def test_biseccion_completa_con_los_signos_la_longitud_y_el_cambio(self):
        _, documento = self.fuente_de("g30")
        (encabezado, filas), = tablas(documento)  # una sola tabla: no se parte en grupos de columnas
        # La longitud archivada es la del subintervalo tras el recorte (RPDF-03): bᵢ₊₁ − aᵢ₊₁, no la b − a de la fila.
        self.assertEqual(encabezado, ['"n"', "$a$", "$b$", "$c$", "$flr(\\(a\\))$", "$flr(\\(b\\))$", "$flr(\\(c\\))$",
                                      '$b_(i+1)-a_(i+1)"(criterio)"$', "$abs(c_(i)-c_(i-1))$"])
        self.assertEqual(filas[0], ['$1$', "$2$", "$3$", "$2.5$", "$-9$", "$6$", "$-3.375$", "$0.5$", '$"noaplica"$'])
        self.assertEqual(filas[1][-2:], ["$0.25$", "$0.25$"])  # b₃ − a₃ y |c₂ − c₁| archivados
        self.assertEqual(len(filas), 20)
        self.assertNotIn("Parte 1 de", json.dumps(documento["bloques"], ensure_ascii=False, default=str))

    def test_regla_falsa_completa_con_el_extremo_sustituido_y_su_criterio(self):
        _, documento = self.fuente_de("l6a")
        (encabezado, filas), = tablas(documento)
        self.assertEqual(encabezado[4:], ["$flr(\\(a\\))$", "$flr(\\(b\\))$", "$flr(\\(x_(r)\\))$",
                                          "$abs(x_(r\\,i)-x_(r\\,i-1))$", '$x_(r)"sustituyea"$', '"Criterioporcentual"'])
        self.assertEqual(filas[0][4:6], ["$-1$", "$16$"])                     # f(a) y f(b) de la iteración 1
        self.assertEqual(filas[0][7:], ['$"noaplica"$', "$a$", '$"noevaluable"$'])
        self.assertEqual(filas[1][7], "$0.02244$")                            # |x_r₂ − x_r₁| archivado

    def test_esencial_conserva_las_columnas_del_metodo_y_respuestas_ninguna(self):
        for clave, columnas in (("g30", ['"n"', "$a$", "$b$", "$c$", "$flr(\\(c\\))$", '"Criterio"']),
                                ("l6a", ['"n"', "$a$", "$b$", "$x_(r)$", "$flr(\\(x_(r)\\))$", '"Criterioporcentual"'])):
            with self.subTest(clave=clave):
                (encabezado, _), = tablas(self.fuente_de(clave, modelo.ESENCIAL)[1])
                self.assertEqual(encabezado, columnas)
                self.assertEqual(tablas(self.fuente_de(clave, modelo.RESPUESTAS)[1]), [])

    @CON_MOTOR
    def test_las_tablas_completas_caben_sin_desborde_en_ambos_disenos_y_papeles(self):
        """RPDF-08: con criterio relativo o porcentual (L19, 10 columnas) la tabla también sale entera: la decide la
        medida de Typst, no la estimación que la partía en 8 + 3 columnas."""
        from frontend.web.calculadora.exportacion import motor

        arbol = fuente.proyecto(self.proyecto)
        for nivel in (modelo.COMPLETO, modelo.ESENCIAL):
            (encabezado, _), = tablas(self.fuente_de("l19a", nivel)[1])
            self.assertEqual(len(encabezado), 10 if nivel == modelo.COMPLETO else 6)  # una tabla, sin «Parte 1 de»
        for diseno, papel in (("editorial", "carta"), ("editorial", "a4"), ("compacto", "carta"), ("compacto", "a4")):
            with self.subTest(diseno=diseno, papel=papel):
                o = opciones(diseno=diseno, papel=papel, portada=False, indice=False)
                preparado = servicio.preparar(arbol, o)
                self.assertNotIn("Parte 1 de", preparado.fuente)
                carpeta = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
                trabajos._preparar_carpeta(carpeta, preparado.fuente, preparado.recursos)
                motor.compilar(carpeta, threading.Event())
                self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])
                self.assertEqual(motor.consultar(carpeta, "<partida>"), [])               # Typst no tuvo que partirla
                self.assertTrue(all(e >= 0.78 for e in motor.consultar(carpeta, "<escalado>")))  # mínimo legible

    @CON_MOTOR
    def test_una_tabla_que_no_cabe_ni_reducida_se_parte_con_su_contexto(self):
        """Si ni al 78 % cabe, la plantilla la compone por grupos que repiten n y la aproximación de cada fila."""
        from frontend.web.calculadora.exportacion import matematica as m
        from frontend.web.calculadora.exportacion import motor

        encabezado = ["n", *(("var", letra, None) for letra in "abcdefghijk")]
        filas = [[("num", str(i)), *(m.numero(f"{i}23456789.12345678{j}") for j in range(11))] for i in range(1, 12)]
        bloque, = modelo.tabla(encabezado, filas, contexto=(0, 3))
        self.assertGreater(len(bloque["partes"]), 1)
        self.assertTrue(all({0, 3} <= set(g) for g in bloque["partes"]))                 # n y la aproximación
        self.assertEqual(sorted({j for g in bloque["partes"] for j in g}), list(range(12)))  # ninguna columna se pierde
        documento = modelo.documento({"grupos": []}, opciones(portada=False, indice=False))
        documento["bloques"] = [bloque]
        for diseno in ("editorial", "compacto"):
            with self.subTest(diseno=diseno):
                carpeta = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
                o = opciones(diseno=diseno, portada=False, indice=False)
                trabajos._preparar_carpeta(carpeta, escritura.fuente(documento, o), {})
                motor.compilar(carpeta, threading.Event())
                self.assertEqual(motor.consultar(carpeta, "<partida>"), [len(bloque["partes"])])
                self.assertEqual(motor.consultar(carpeta, "<desborde>"), [])


class PruebasLongitudBiseccion(Semantica):
    """RPDF-03: la longitud archivada es la del subintervalo tras el recorte; el rótulo nombra esa resta."""

    claves = ("g30", "l18a")

    def test_la_longitud_es_la_del_intervalo_de_la_fila_siguiente(self):
        """En [1, 2] la primera fila tiene b − a = 1 y longitud 0.5: el rótulo debe nombrar la resta que representa."""
        from frontend.web.calculadora.resoluciones import contrato

        for clave in ("g30", "l18e"):  # l18e termina en un cero verificado: su último intervalo es [c, c]
            with self.subTest(clave=clave):
                _, texto = self.cuaderno.obtener(self.ids[clave])
                filas = contrato.leer(texto)["resultado"]["resultado"]["iteraciones"]
                for fila, siguiente in zip(filas, filas[1:] + [None]):
                    nuevo = Fraction(fila["nuevo_b"]) - Fraction(fila["nuevo_a"])
                    self.assertGreaterEqual(Fraction(fila["longitud"]), nuevo)            # por exceso, nunca menos
                    self.assertLess(Fraction(fila["longitud"]), Fraction(fila["b"]) - Fraction(fila["a"]))
                    if siguiente:
                        self.assertEqual((fila["nuevo_a"], fila["nuevo_b"]), (siguiente["a"], siguiente["b"]))
                    else:
                        self.assertEqual(nuevo == 0, clave == "l18e")
                    self.assertEqual(fila["valor_criterio"], fila["longitud"])
                fuente_typ, documento = self.fuente_de(clave)
                (encabezado, _), = tablas(documento)
                self.assertIn('$b_(i+1)-a_(i+1)"(criterio)"$', encabezado)
                self.assertNotIn('$b-a"(criterio)"$', encabezado)
                self.assertIn("el [a, b] de la fila siguiente", fuente_typ)


class PruebasDerivadaArchivada(Semantica):
    """RPDF-04 y MAT-08: la derivada se lee de su notación archivada («x/|x| − 2»), sin volver a derivar; el
    diagnóstico del motor se conserva en los tres niveles."""

    claves = ("l19a",)  # L19 completo

    def test_cuspide_con_su_derivada_y_su_diagnostico(self):
        for clave in ("l19c", "l19e"):  # √(x²) − 2x + 1 y |x| − 2x + 1 desde x₀ = 0
            for nivel in modelo.NIVELES:
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    self.assertNotIn("no se pudo componer", texto)
                    self.assertIn("f'(x)&=frac(x,abs(x))-2", junto(texto))
                    (rotulo, estado, recuadro), = resultados(documento)
                    self.assertEqual((rotulo, estado), ("Método no aplicable", "sin_convergencia"))
                    self.assertIn("No se puede evaluar f′(0)", recuadro)
                    self.assertIn("Existencia: no certificada", recuadro)
        texto, _ = self.fuente_de("l19c")
        self.assertIn("sqrt(x^(2))-2x+1=0", junto(texto))   # la ecuación como se escribió

    def test_controles_de_mat08_con_su_primer_paso(self):
        texto, documento = self.fuente_de("l19d")              # √(x⁴) = x²: derivada 2x − 2, x₁ = 1/2
        self.assertIn("f'(x)&=2x-2", junto(texto))
        (encabezado, filas), = tablas(documento)
        self.assertEqual(filas[0][:5], ["$1$", "$0$", "$1$", "$-2$", "$0.5$"])

    def test_la_notacion_de_lectura_se_analiza_sin_derivar(self):
        from frontend.web.calculadora.exportacion import matematica as m

        for lectura, esperado in (("x/|x| − 2", "frac(x, abs(x)) - 2"), ("|x − |x||", "abs(x - abs(x))"),
                                  ("2|x| + |x|·|x|", "2 abs(x) + abs(x) dot.op abs(x)"),
                                  ("√x + √(x + 1)", "sqrt(x) + sqrt(x + 1)"), ("√|x| · 2", "sqrt(abs(x)) dot.op 2"),
                                  ("log₁₀(x) − 3x²", 'op("log10")(x) - 3 x^(2)')):
            with self.subTest(lectura=lectura):
                self.assertEqual(limpio(escritura.mat(m.derivada(lectura))), esperado)

    def test_una_formula_que_no_se_reconoce_se_escribe_literal_y_el_resto_se_compone(self):
        import sqlite3
        from contextlib import closing

        from frontend.web.calculadora.resoluciones import contrato

        identificador = self.ids["l19c"]
        _, texto = self.cuaderno.obtener(identificador)
        doc = contrato.leer(texto)
        doc["resultado"]["resultado"]["derivada"] = "x ⊕ ¿?"   # una notación que ninguna versión supo leer
        with closing(sqlite3.connect(self.archivo)) as db, db:
            db.execute("UPDATE resoluciones SET documento = ? WHERE id = ?", (contrato.serializar(doc), identificador))
        modulo_almacen._ALMACENES.clear()
        self.cuaderno = modulo_almacen.almacen()
        texto, documento = self.fuente_de("l19c")
        self.assertNotIn("no se pudo componer", texto)
        self.assertIn('"x ⊕ ¿?"', texto)                     # literal de cadena, nunca código
        self.assertIn("tal como se archivó", texto)
        (rotulo, _, recuadro), = resultados(documento)
        self.assertEqual(rotulo, "Método no aplicable")
        self.assertIn("No se puede evaluar f′(0)", recuadro)


# ---- Reauditoría del PDF (ronda 5): RPDF-01, 02 y 07 ----

def valor_typst(texto):
    """El número exacto que escribe la fuente Typst: «- 0.10000000000000001», «6.1035 times 10^(-5)»,
    «3602879701896397 dot.op 2^(-55)» o «0.00386 " %"» (el porcentaje se lee como el número escrito)."""
    t = texto.replace(" ", "").replace('"%"', "").replace('"', "")
    signo = -1 if t.startswith("-") else 1
    t = t.lstrip("-")
    if t.startswith("10^("):   # una tolerancia escrita como potencia: 10^(-6) o 10^("−6")
        return signo * Fraction(10) ** int(t[4:].rstrip(")").replace("−", "-"))
    if "times10^(" in t:
        mantisa, exponente = t.split("times10^(")
        return signo * Fraction(Decimal(mantisa)) * Fraction(10) ** int(exponente.rstrip(")"))
    if "dot.op2^(" in t:
        mantisa, exponente = t.split("dot.op2^(")
        return signo * Fraction(int(mantisa)) * Fraction(2) ** int(exponente.rstrip(")"))
    return signo * Fraction(Decimal(t))


def signo(valor):
    return (valor > 0) - (valor < 0)


def planteamiento_del_intervalo(texto):
    """Del intervalo inicial al criterio de parada: el párrafo y, si se nombran, las abscisas de máquina en display."""
    inicio = texto.index('#"Intervalo inicial ')
    return texto[inicio:texto.index('#"Criterio de parada', inicio)]


class PruebasCertificacionEscrita(Semantica):
    """RPDF-01: lo que el PDF publica como certificado es verdad para los decimales escritos, no solo para los
    valores binarios archivados (la verificación usa la abscisa de máquina exacta, docs/fiabilidad-raices.md)."""

    claves = ("l18a",)  # L18 completo

    def archivado(self, clave):
        from frontend.web.calculadora.resoluciones import contrato
        _, texto = self.cuaderno.obtener(self.ids[clave])
        return contrato.leer(texto)["resultado"]["resultado"]

    def test_el_intervalo_escrito_contiene_al_archivado_y_a_la_raiz(self):
        raiz = Fraction(Decimal("0.100000000000000001"))
        for clave, raiz_clave in (("l18a", raiz), ("l18b", -raiz)):
            with self.subTest(clave=clave):
                r = self.archivado(clave)
                bajo, alto = (Fraction(v) for v in r["intervalo_certificado"])
                self.assertTrue(bajo <= raiz_clave <= alto)  # el certificado archivado es correcto…
                cortos = [Fraction(Decimal(repr(v))) for v in r["intervalo_certificado"]]
                self.assertFalse(cortos[0] <= raiz_clave <= cortos[1])  # …y sus decimales cortos la excluyen
                texto, _ = self.fuente_de(clave)
                a, b = (valor_typst(v) for v in re.search(r'hay una raíz en ";\$\[(.*?) \\, (.*?)\]\$', texto).groups())
                self.assertTrue(a <= bajo and alto <= b, (a, b))  # hacia fuera
                self.assertTrue(a <= raiz_clave <= b, (a, b))
                self.assertLess(b - a, 2 * (alto - bajo))       # sin perder la precisión del certificado
                # La continuidad y los signos se verificaron entre los extremos archivados, no en todo lo escrito.
                self.assertIn("extremos archivados", texto)

    def test_un_intervalo_de_extremos_exactos_se_escribe_como_siempre(self):
        texto, _ = self.fuente_de("l18g")
        self.assertIn(r'hay una raíz en ";$[1.73199462890625 \, 1.7320556640625]$', texto)
        self.assertNotIn("extremos archivados", texto)

    def test_un_cero_verificado_se_escribe_con_su_valor_exacto(self):
        literal = Fraction(Decimal("0.1000000000000000055511151231257827021181583404541015625"))
        r = self.archivado("l18c")
        self.assertEqual((r["evidencia_raiz"], Fraction(r["c"])), ("cero_verificado", literal))
        for nivel in modelo.NIVELES:
            with self.subTest(nivel=nivel):
                texto, documento = self.fuente_de("l18c", nivel)
                (rotulo, _, recuadro), = resultados(documento)
                self.assertEqual(rotulo, "Cero verificado")
                x = valor_typst(re.search(r'\$ x = (.*?) "   con   " f \(x\) = 0 \$', recuadro)[1])
                self.assertEqual(x, literal)      # f(x) = x − literal es exactamente 0 en lo escrito…
                self.assertNotEqual(x, Fraction(1, 10))  # …y no en 0.1
                self.assertIn('abs(x - "raíz") = 0', recuadro)
                # f(a) = 0 en el planteamiento: la abscisa a la que se atribuye (el número de máquina) es exacta.
                linea = planteamiento_del_intervalo(texto)
                self.assertEqual(valor_typst(re.search(r'\$ ?a &= (.*?) "   con   " f \(a\) = 0 ?(?:\$|\\\n)', linea)[1]),
                                 literal)

    def test_un_cero_exacto_corto_se_escribe_como_siempre(self):
        texto, documento = self.fuente_de("l18e")
        (rotulo, _, recuadro), = resultados(documento)
        self.assertEqual(rotulo, "Cero verificado")
        self.assertIn('$ x = 25 "   con   " f (x) = 0 $', recuadro)


class PruebasUmbralDelCriterio(Semantica):
    """RPDF-07: la medida escrita guarda con la tolerancia escrita la relación archivada (<, = o >); el veredicto
    sigue siendo el del motor (Bisección exige «<»)."""

    claves = ("l18a",)

    def test_resumen_y_ultima_fila_a_ambos_lados_y_en_la_igualdad(self):
        for clave, tolerancia, relacion, veredicto in (("l18f", "0.00006102", 1, ": no cumplido."),
                                                       ("l18g", "0.00006104", -1, ": cumplido."),
                                                       ("l18h", "0.00006103515625", 0, ": no cumplido.")):
            with self.subTest(clave=clave):
                epsilon = Fraction(Decimal(tolerancia))
                self.assertEqual(signo(Fraction(1, 16384) - epsilon), relacion)
                texto, documento = self.fuente_de(clave)
                (_, _, recuadro), = resultados(documento)
                medida = valor_typst(re.search(r'Criterio de parada: ";\$(.*?)\$#" frente a', recuadro)[1])
                self.assertEqual(signo(medida - epsilon), relacion, medida)
                self.assertIn(veredicto, recuadro)
                (encabezado, filas), = tablas(documento)
                columna = next(j for j, c in enumerate(encabezado) if "criterio" in c.lower())
                self.assertEqual(signo(valor_typst(filas[-1][columna].strip("$")) - epsilon), relacion)
                # Lejos del umbral, la notación compacta de siempre.
                self.assertEqual(filas[0][columna], "$0.5$")

    def test_absoluto_relativo_y_porcentual_sin_invertir_ni_igualar(self):
        from frontend.web.calculadora.exportacion.presentadores import raices

        for criterio, escala in (("absoluto", 1), ("relativo", 1), ("porcentual", 100)):
            for umbral in (1e-4, 6.102e-05, 0.5):
                vecinos = (umbral, math.nextafter(umbral, 1), math.nextafter(umbral, 0), umbral * (1 + 1e-6),
                           umbral * (1 - 1e-6), umbral * 1.004, umbral * 0.996, umbral * 3)
                for valor in vecinos:
                    with self.subTest(criterio=criterio, umbral=umbral, valor=valor):
                        escrito = limpio(escritura.mat(raices._valor_criterio(valor, criterio, umbral)))
                        self.assertEqual(escrito.endswith('" %"'), criterio == "porcentual")
                        medida = valor_typst(escrito)
                        epsilon = Fraction(Decimal(repr(umbral))) * escala
                        self.assertEqual(signo(medida - epsilon), signo(Fraction(valor) - Fraction(umbral)), escrito)
                        self.assertNotEqual(medida, 0)
        # Sin umbral cerca, tres cifras como siempre.
        self.assertEqual(limpio(escritura.mat(raices._valor_criterio(3e-4, "absoluto", 1e-6))), "3.00 times 10^(-4)")


# ---- Reauditoría del PDF (ronda 5): RPDF-05 y 09 ----

class PruebasInversaDirectaEnAplicaciones(Semantica):
    """RPDF-05: cada inversión adicional se presenta con el método con que se archivó; la regla directa 2×2 nunca
    con una matriz aumentada [M | I] ni operaciones por filas que no se hicieron."""

    claves = ("l20a",)  # L20 completo

    def test_producto_con_la_regla_directa_para_b_y_ab(self):
        texto, documento = self.fuente_de("l20a")
        self.assertNotIn("bar.vI", junto(texto))                         # ni [B | I] ni [AB | I]
        self.assertNotIn("Se invierte", texto)
        self.assertIn('Se aplica la misma regla 2×2 a ";$B$', texto)
        self.assertIn('Se aplica la misma regla 2×2 a ";$A B$', texto)
        self.assertIn("ad-bc=2dot.op3-1dot.op4=6-4=2", junto(texto))      # B = [[2, 1], [4, 3]]
        self.assertIn("(AB)^(-1)=" + MAT + "frac(15,22),frac(43,22);-frac(9,11),-frac(28,11))", junto(texto).replace('"−1"', "-1"))
        (_, _, recuadro), = resultados(documento)
        self.assertIn(MAT + "frac(15,22),frac(43,22);-frac(9,11),-frac(28,11))", junto(recuadro))  # (AB)⁻¹ exacta
        esencial, _ = self.fuente_de("l20a", modelo.ESENCIAL)
        self.assertNotIn("bar.vI", junto(esencial))
        self.assertIn("Se aplica la misma regla 2×2", esencial)
        self.assertNotIn("Se aplica la misma regla 2×2", self.fuente_de("l20a", modelo.RESPUESTAS)[0])

    def test_doble_inversa_traspuesta_y_singular(self):
        for clave, nombre in (("l20b", "A^(-1)"), ("l20c", 'A^("T")')):
            with self.subTest(clave=clave):
                texto, _ = self.fuente_de(clave)
                self.assertNotIn("bar.vI", junto(texto))
                plano = junto(texto).replace('"−1"', "-1")
                self.assertIn(f'Seaplicalamismaregla2×2a";${nombre}$', plano)
                self.assertIn(f"({nombre})^(-1)=", plano)                    # (A⁻¹)⁻¹ y (Aᵀ)⁻¹, agrupadas
        texto, documento = self.fuente_de("l20d")                        # B = [[1, 2], [2, 4]]: ad − bc = 0
        self.assertIn("Como ad − bc = 0, esta matriz no tiene inversa.", texto)
        self.assertNotIn("bar.vI", junto(texto))
        (_, _, recuadro), = resultados(documento)
        self.assertIn("B no tiene inversa", recuadro)

    def test_gauss_jordan_conserva_su_matriz_aumentada(self):
        texto, _ = self.fuente_de("l20e")
        self.assertIn('Se invierte ";$B$#" con ";$[ B bar.v I ]$', texto.replace("\\[", "[").replace("\\]", "]"))
        self.assertNotIn("Se aplica la misma regla 2×2", texto)


class PruebasDeterminacionAmbosOrdenes(Semantica):
    """RPDF-09: el rótulo nombra la expresión que se agrupa (u), esté a la izquierda o a la derecha."""

    claves = ("l20a",)

    def test_se_nombra_la_expresion_agrupada_en_ambos_ordenes(self):
        for nivel in (modelo.COMPLETO,):
            texto, documento = self.fuente_de("l20f", nivel)
            self.assertNotIn("lado derecho", texto)
            self.assertNotIn("lado izquierdo", texto)
            u_xv = texto[texto.index('#etiqueta("Expresión 1")'):texto.index('#etiqueta("Expresión 2")')]
            xv_u = texto[texto.index('#etiqueta("Expresión 2")'):]
            for parte, igualdad in ((u_xv, "u=Xv"), (xv_u, "Xv=u")):
                with self.subTest(igualdad=igualdad):
                    self.assertIn(igualdad, junto(parte))
                    self.assertIn('Se agrupa ";$u$#" por variables:', parte)
                    self.assertIn("u=v_(1)", junto(parte))            # lo agrupado empieza por u
            (_, _, primero), (_, _, segundo) = resultados(documento)
            self.assertEqual(junto(primero).split("Estamatriz")[0], junto(segundo).split("Estamatriz")[0])  # misma X


# ---- Reauditoría del PDF (ronda 5): RPDF-06 ----

class PruebasPorcentajeExtremo(Semantica):
    """RPDF-06: una proporción finita enorme se escribe como porcentaje sin pasar por infinito, y un problema local de
    presentación no impide exportar el resto de un proyecto."""

    claves = ("l21a",)  # L21 completo: a ambos lados del límite de float · 100 y una resolución ordinaria

    def archivado(self, clave):
        from frontend.web.calculadora.resoluciones import contrato
        _, texto = self.cuaderno.obtener(self.ids[clave])
        return contrato.leer(texto)["resultado"]["resultado"]

    def test_el_porcentaje_se_escala_sin_desbordar_en_cada_nivel(self):
        for clave, desborda in (("l21a", True), ("l21b", False)):
            proporcion = self.archivado(clave)["valor_criterio"]
            self.assertTrue(math.isfinite(proporcion))
            self.assertEqual(math.isinf(proporcion * 100), desborda)         # el límite de la conversión en float
            for nivel in modelo.NIVELES:
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    self.assertNotIn("no se pudo componer", texto)
                    (rotulo, _, recuadro), = resultados(documento)
                    self.assertEqual(rotulo, "Sin convergencia")
                    medida = valor_typst(re.search(r'Criterio de parada: ";\$(.*?)\$#" frente a', recuadro)[1])
                    exacta = Fraction(Decimal(repr(proporcion))) * 100
                    self.assertLess(abs(medida / exacta - 1), Fraction(1, 200))  # tres cifras del porcentaje real
                    self.assertTrue(recuadro.split("frente a")[0].rstrip().endswith('" %"$#"'))
                    self.assertNotIn("0" * 30, texto)                       # 10⁻³⁰⁰ sin trescientos ceros

    @CON_MOTOR
    def test_el_endpoint_compone_resolucion_y_proyecto_sin_tocar_el_cuaderno(self):
        import sqlite3
        import time
        from contextlib import closing

        def filas():
            with closing(sqlite3.connect(self.archivo)) as db:
                return db.execute("SELECT id, huella, documento FROM resoluciones ORDER BY id").fetchall()

        antes = filas()
        cliente = Client(raise_request_exception=False)
        for alcance in ({"resolucion": self.ids["l21a"]}, {"proyecto": self.proyecto}):
            for nivel in modelo.NIVELES:
                with self.subTest(alcance=alcance, nivel=nivel):
                    respuesta = cliente.post("/resoluciones/exportar/componer/", {
                        **alcance, "titulo": "Extremo", "nivel": nivel, "diseno": "editorial", "papel": "carta",
                        "definidas": "True", "canal": "prueba"})
                    self.assertEqual(respuesta.status_code, 200)               # antes: HTTP 500
                    datos = respuesta.json()
                    while datos["estado"] == "componiendo":
                        time.sleep(0.2)
                        datos = cliente.get(datos["estado_url"]).json()
                    self.assertEqual(datos["estado"], "listo", datos)
        self.assertEqual(filas(), antes)                                     # IDs, huellas y documentos intactos

    def test_un_error_aritmetico_local_se_indica_y_el_resto_se_compone(self):
        from unittest import mock

        from frontend.web.calculadora.exportacion import presentadores

        original = presentadores.PRESENTADORES["biseccion"]

        def desborda(datos, doc, ctx):
            if (datos["resultado"].get("valor_criterio") or 0) > 1e306:
                raise OverflowError("magnitud no representable (simulado)")
            return original(datos, doc, ctx)

        with mock.patch.dict(presentadores.PRESENTADORES, {"biseccion": desborda}):
            documento = modelo.documento(fuente.proyecto(self.proyecto), opciones(portada=False, indice=False))
        avisos = [b for b in documento["bloques"] if b["tipo"] == "aviso" and "no se pudo componer" in b["texto"]]
        self.assertEqual(len(avisos), 1)                                     # solo la resolución afectada
        self.assertEqual(len(resultados(documento)), 2)                      # las otras dos, completas
        self.assertIn("no se pudo componer", " ".join(documento["avisos"]))


# ---- Revalidación de la ronda 5: R5-01 y R5-02 (fidelidad numérica) ----

_RAIZ_L18 = Fraction(Decimal("0.100000000000000001"))
# Oráculos independientes del exportador: f evaluada en racionales exactos (las pruebas sí pueden evaluarla).
FUNCIONES = {"l18a": lambda x: x - _RAIZ_L18, "l18b": lambda x: x + _RAIZ_L18, "l22c": lambda x: x ** 3 - _RAIZ_L18 ** 3,
             "l22d": lambda x: x - _RAIZ_L18, "l22e": lambda x: x - _RAIZ_L18,
             "l22f": lambda x: x - Fraction(Decimal("3e-30")), "l22g": lambda x: x * x - 2,
             "l18c": lambda x: x - Fraction(Decimal("0.1000000000000000055511151231257827021181583404541015625"))}
_NOTA_ABSCISAS = "abscisa de máquina que evaluó el motor"


class _Archivo(Semantica):
    claves = ("l18a", "l22a")  # L18 y L22 completos

    def archivado(self, clave):
        from frontend.web.calculadora.resoluciones import contrato
        _, texto = self.cuaderno.obtener(self.ids[clave])
        return contrato.leer(texto)["resultado"]["resultado"]


class PruebasAbscisaEvaluada(_Archivo):
    """R5-01: cada signo publicado de f es el de la abscisa a la que el PDF lo atribuye. En el planteamiento, si el
    decimal introducido no es el número de máquina evaluado, se escribe la abscisa exacta; en las tablas, una nota
    nombra la abscisa de máquina. El certificado final no cambia."""

    def test_el_planteamiento_atribuye_cada_signo_a_la_abscisa_evaluada(self):
        for clave in ("l18a", "l18b", "l22c", "l22f", "l22g", "l18c"):
            f = FUNCIONES[clave]
            inicial = self.archivado(clave)["inicial"]
            for nivel in modelo.NIVELES:
                with self.subTest(clave=clave, nivel=nivel):
                    texto, _ = self.fuente_de(clave, nivel)
                    linea = planteamiento_del_intervalo(texto)
                    introducidos = re.search(r"\$\[(.*?) \\, (.*?)\]\$", linea).groups()
                    # La abscisa evaluada, si se nombra: una por línea del display («$a &= …», «\⏎  b &= …»).
                    nombrados = dict(re.findall(r'(?:\$ ?|\n\s*)([ab]) &= (.*?) "   con   "', linea))
                    escritos = {**dict(zip("ab", introducidos)), **nombrados}
                    evaluaciones = dict(re.findall(r"f \(([ab])\) (?:=|approx) (.*?) ?(?:\$|\\\n)", linea))
                    self.assertEqual(set(evaluaciones), {"a", "b"}, linea)
                    for letra in "ab":
                        x = valor_typst(escritos[letra])
                        self.assertEqual(signo(f(x)), signo(valor_typst(evaluaciones[letra])), (letra, linea))
                        if letra in nombrados:   # lo nombrado es el número de máquina archivado
                            self.assertEqual(x, Fraction(inicial[letra]))
                    # Lo introducido se conserva: el decimal más corto de cada extremo.
                    self.assertEqual([valor_typst(v) for v in introducidos],
                                     [Fraction(Decimal(repr(inicial[l]))) for l in "ab"])

    def test_un_intervalo_introducido_exacto_se_escribe_como_siempre(self):
        texto, _ = self.fuente_de("l22a")
        self.assertIn('#"Intervalo inicial ";$[1 \\, 2]$#" con ";$f (a) = - 2$#" y ";$f (b) = 1$#".";', texto)

    def test_las_tablas_atribuyen_cada_evaluacion_a_la_abscisa_de_maquina(self):
        from frontend.web.calculadora.exportacion.presentadores import raices

        pares = {"fa": "a", "fb": "b", "fc": "c", "fxr": "xr", "fxn": "xn", "fsiguiente": "siguiente"}
        for clave, metodo in (("l18a", "biseccion"), ("l18b", "biseccion"), ("l22c", "regla_falsa"),
                              ("l22d", "newton_raphson"), ("l22e", "secante")):
            f = FUNCIONES[clave]
            archivadas = {f["i"]: f for f in self.archivado(clave)["iteraciones"]}
            for nivel in (modelo.COMPLETO, modelo.ESENCIAL):
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    columnas = [c for c in raices.METODOS[metodo][1] if nivel == modelo.COMPLETO or not c[3]]
                    campos = [c[0] for c in columnas]
                    (_, filas), = tablas(documento)
                    discrepantes = 0
                    for fila in filas:
                        if not fila[0].strip("$").isdigit():
                            continue   # la fila «⋮» de un recorte
                        archivada = archivadas[int(fila[0].strip("$"))]
                        for campo_f, campo_x in pares.items():
                            if campo_f not in campos or campo_x not in campos:
                                continue
                            escrita = valor_typst(fila[1 + campos.index(campo_x)].strip("$"))
                            publicado = signo(valor_typst(fila[1 + campos.index(campo_f)].strip("$")))
                            # La abscisa de máquina de la fila da el signo publicado…
                            self.assertEqual(signo(f(Fraction(archivada[campo_x]))), publicado)
                            # …y cuando el decimal escrito no lo da, la tabla lo advierte.
                            discrepantes += signo(f(escrita)) != publicado
                    if nivel == modelo.COMPLETO:   # Esencial solo empareja c con f(c)
                        self.assertGreater(discrepantes, 0)
                    self.assertIn(_NOTA_ABSCISAS, texto)

    def test_sin_abscisas_redondeadas_la_tabla_no_lleva_la_nota(self):
        texto, documento = self.fuente_de("l18e")   # [0, 40]: 20, 30, 25, todas exactas
        self.assertEqual(len(tablas(documento)), 1)
        self.assertNotIn(_NOTA_ABSCISAS, texto)

    def test_el_certificado_final_se_conserva(self):
        for clave in ("l18a", "l18b", "l22c"):
            with self.subTest(clave=clave):
                r = self.archivado(clave)
                bajo, alto = (Fraction(v) for v in r["intervalo_certificado"])
                texto, _ = self.fuente_de(clave)
                a, b = (valor_typst(v) for v in re.search(r'hay una raíz en ";\$\[(.*?) \\, (.*?)\]\$', texto).groups())
                self.assertTrue(a <= bajo and alto <= b)
                self.assertTrue(a <= (-_RAIZ_L18 if clave == "l18b" else _RAIZ_L18) <= b)
                self.assertEqual(signo(FUNCIONES[clave](bajo)) * signo(FUNCIONES[clave](alto)), -1)


def _criterio_publicado(recuadro):
    """(medida, ε, operador exigido, línea) de «Criterio de parada» en el recuadro de resultado."""
    linea = next(l for l in recuadro.splitlines() if l.startswith('#"Criterio de parada: '))
    medida = re.search(r'Criterio de parada: ";\$(.*?)\$#" frente a', linea)[1]
    epsilon = re.search(r"\$ε = (.*?)\$", linea)[1]
    operador = re.search(r'se exige medida ";\$(<|<=) ε\$', linea)
    return valor_typst(medida), valor_typst(epsilon), operador and operador[1], linea


class PruebasToleranciaEfectiva(_Archivo):
    """R5-02: el PDF conserva la tolerancia introducida, nombra el umbral de máquina cuando el literal no lo escribe y
    compara la medida con ese umbral, con el operador del método: el veredicto se reproduce con lo publicado."""

    def test_literales_que_colapsan_en_el_mismo_umbral(self):
        for clave, literal, distinto in (("l22a", "0.000061035156250000000001", True),
                                         ("l22b", "0.000061035156249999999999", True),
                                         ("l18h", "0.00006103515625", False)):
            r = self.archivado(clave)
            self.assertEqual((r["precision"], r["valor_criterio"], r["convergio"]), (2 ** -14, 2 ** -14, False))
            self.assertEqual(Fraction(Decimal(literal)) == Fraction(1, 16384), not distinto)
            for nivel in modelo.NIVELES:
                with self.subTest(clave=clave, nivel=nivel):
                    texto, documento = self.fuente_de(clave, nivel)
                    (_, _, recuadro), = resultados(documento)
                    medida, epsilon, operador, linea = _criterio_publicado(recuadro)
                    self.assertEqual(epsilon, Fraction(1, 16384), linea)       # el umbral efectivo, no el literal
                    self.assertEqual(operador, "<", linea)                     # Bisección exige «<»
                    self.assertEqual(medida, epsilon)
                    self.assertTrue(linea.endswith(': no cumplido.";'), linea)  # 1/16384 < 1/16384 es falso
                    planteamiento = next(l for l in texto.splitlines() if l.startswith('#"Criterio de parada: longitud'))
                    self.assertIn(literal, planteamiento)                      # el literal se conserva…
                    self.assertEqual("número de máquina" in planteamiento, distinto)  # …y se distingue si difiere

    def test_tres_escalas_ambos_operadores_y_valores_vecinos(self):
        from frontend.web.calculadora.exportacion.presentadores import raices

        u = 2.0 ** -14
        for criterio, escala, sufijo in (("absoluto", 1, ""), ("relativo", 1, ""), ("porcentual", 100, "%")):
            base = Decimal(repr(u)) * escala
            literales = {f"{base}{sufijo}": False, f"{base}000000001{sufijo}": True,
                         f"{base - Decimal('1e-30')}{sufijo}": True}
            for metodo, operador in (("biseccion", "<"), ("regla_falsa", "<=")):
                for literal, distinto in literales.items():
                    for valor in (u, math.nextafter(u, 1), math.nextafter(u, 0), u * 3, u / 3):
                        convergio = valor < u if operador == "<" else valor <= u
                        r = {"criterio": criterio, "valor_criterio": valor, "convergio": convergio,
                             ("precision" if metodo == "biseccion" else "tolerancia"): u}
                        d = {"tolerancia_original": literal}
                        with self.subTest(criterio=criterio, metodo=metodo, literal=literal, valor=valor):
                            linea = limpio(escritura.bloque(raices._criterios(r, metodo, d)))
                            medida, epsilon, exigido, _ = _criterio_publicado(linea)
                            self.assertEqual(epsilon, Fraction(Decimal(repr(u))) * escala, linea)
                            self.assertEqual(exigido, operador, linea)
                            cumple = medida < epsilon if operador == "<" else medida <= epsilon
                            self.assertEqual(cumple, convergio, linea)          # el veredicto se reproduce
                            self.assertTrue(linea.endswith(': cumplido.";' if convergio else ': no cumplido.";'))
                            self.assertEqual(linea.count('" %"'), 2 if criterio == "porcentual" else 0, linea)
                            # El planteamiento distingue el literal del umbral solo cuando difieren.
                            self.assertEqual(raices._tolerancias(r, d)[1] is not None, distinto, literal)

    def test_un_criterio_que_se_cumple_sin_convergencia_no_se_publica_como_incumplido(self):
        _, documento = self.fuente_de("l22d")   # Newton se estanca con cambio 0 y residuo ≈ 4.55 × 10⁻¹⁸
        (_, _, recuadro), = resultados(documento)
        medida, _, operador, linea = _criterio_publicado(recuadro)
        self.assertEqual((medida, operador), (0, "<="))
        self.assertNotIn(": no cumplido.", linea)
        self.assertIn("no declaró convergencia", linea)


class PruebasLiteralesDeConjuntos(CuadernoTemporal, SimpleTestCase):
    """PDF-01: lo escrito entre comillas es un elemento de texto, no notación matemática."""

    # Cada uno cambiaba al escribirse: alias (sin→sen, log→ln), subíndice, espacios, signos o escapes.
    LITERALES = ('"sin"', '"log"', '"ln"', '"x1"', '"x 1"', '"dos  espacios"', '" borde "', '"árbol"', '"pingüino"',
                 r'"di \"sin\""', r'"a\\log"', '"-1"', '"x^2"', '"a|b"', '"{ln}"', '"F2 <-> F3"', '""')

    def test_la_notacion_lineal_conserva_cada_literal_de_una_pieza(self):
        for literal in self.LITERALES:
            with self.subTest(literal=literal):
                self.assertEqual(escritura.mat(m.lineal("{%s}" % literal)),
                                 "lr(\\{ %s \\})" % escritura.cadena(literal))

    def test_la_prosa_no_toca_lo_escrito_entre_comillas(self):
        texto = r'{"x1 = -2^3", "di \"x2\""} y x3 = -2^3'
        self.assertEqual(m.prosa(texto), r'{"x1 = -2^3", "di \"x2\""} y x₃ = −2³')
        self.assertEqual(m.prosa(texto, incognitas=False), r'{"x1 = -2^3", "di \"x2\""} y x3 = −2³')

    def test_las_funciones_fuera_de_comillas_conservan_su_notacion(self):
        self.assertEqual(escritura.mat(m.lineal("2x1 − sin(x) + log(x)")),
                         '2 x_(1) - op("sen") lr(\\( x \\)) + op("ln") lr(\\( x \\))')

    def test_la_ficha_archivada_sale_literal_en_ambos_disenos_y_en_cada_nivel(self):
        cuaderno = modulo_almacen.almacen()
        ficha = casos.resolver(Client(), cuaderno, "conjuntos",
                               casos.conjuntos("A ∖ B", ("A", '{"sin","log","x 1"}'), ("B", '{"sen","x1"}')))
        resultado = 'A ∖ B = {"log", "sin", "x 1"}'
        for diseno in ("editorial", "compacto"):
            for nivel in modelo.NIVELES:
                with self.subTest(diseno=diseno, nivel=nivel):
                    documento = modelo.documento(fuente.resolucion(ficha), opciones(diseno=diseno, nivel=nivel))
                    texto = limpio(escritura.fuente(documento, opciones(diseno=diseno, nivel=nivel)))
                    recuadro = texto[texto.index("#resultado("):]
                    for literal in ('"sin"', '"log"', '"x 1"'):
                        self.assertIn(escritura.cadena(literal), recuadro, resultado)
                    for alterado in ('"sen"', 'op("sen")', 'op("ln")', "x_(1)"):
                        self.assertNotIn(alterado, recuadro)
                    definiciones = texto[texto.index("Conjuntos definidos"):texto.index("Expresión")]
                    for literal in ('"sin"', '"log"', '"x 1"', '"sen"', '"x1"'):
                        self.assertIn(escritura.cadena(literal), definiciones)

    @CON_MOTOR
    def test_el_venn_dibuja_distintos_dos_literales_que_solo_difieren_en_espacios(self):
        cuaderno, carpeta = modulo_almacen.almacen(), self.carpeta / "venn"
        carpeta.mkdir()
        ordenes = (('"a b"', '"a  b"'), ('"a  b"', '"a b"'))
        fichas = [casos.resolver(Client(), cuaderno, "conjuntos",
                                 casos.conjuntos("A ∖ B", ("A", "{%s}" % a), ("B", "{%s}" % b))) for a, b in ordenes]

        def dibujo(svg):
            """El SVG tal como lo pinta el compilador del PDF; el texto extraído no distingue estos espacios."""
            (carpeta / "v.svg").write_text(svg, encoding="utf-8")
            (carpeta / "v.typ").write_text('#set page(width: 420pt, height: 262pt, margin: 0pt)\n'
                                           '#image("v.svg", width: 100%)', encoding="utf-8")
            subprocess.run(motor.orden(carpeta, "v.typ", "v.png"), check=True, capture_output=True)
            return (carpeta / "v.png").read_bytes()

        for diseno in ("editorial", "compacto"):
            for nivel in modelo.NIVELES:
                with self.subTest(diseno=diseno, nivel=nivel):
                    recursos = [modelo.documento(fuente.resolucion(f), opciones(diseno=diseno, nivel=nivel))["recursos"]
                                for f in fichas]
                    if nivel == modelo.RESPUESTAS:
                        self.assertEqual(recursos, [{}, {}])
                        continue
                    (uno,), (dos,) = (r.values() for r in recursos)
                    for svg, (a, b) in zip((uno, dos), ordenes):
                        rotulos = {t.get("x"): t.text for t in ElementTree.fromstring(svg).findall("{*}text")}
                        self.assertEqual((rotulos["130"], rotulos["290"]), (a, b))  # solo en A · solo en B
                    self.assertTrue(dibujo(uno) != dibujo(dos), "los dos órdenes pintan el mismo diagrama")

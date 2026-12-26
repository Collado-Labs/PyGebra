"""Pruebas del parser de sistemas de ecuaciones escritos como texto."""

import sys
import unittest
from fractions import Fraction
from itertools import product
from operator import length_hint
from unittest.mock import patch

from backend.parser_sistemas import (
    _RELECTURA_MAXIMA,
    _leer_termino,
    analizar_sistema,
    construir_matriz_aumentada,
    convertir_a_numero,
    parsear_ecuacion,
    parsear_sistema,
)


class PruebasSistemasBasicos(unittest.TestCase):
    def test_dos_ecuaciones_y_dos_variables(self):
        matriz = parsear_sistema("x1 + x2 = 3; x1 - x2 = 1")

        self.assertEqual(matriz, [[1, 1, 3], [1, -1, 1]])

    def test_una_sola_ecuacion(self):
        self.assertEqual(parsear_sistema("2x1 = 6"), [[2, 6]])

    def test_coeficientes_de_varias_cifras(self):
        matriz = parsear_sistema("12x1 - 100x2 = 25")

        self.assertEqual(matriz, [[12, -100, 25]])

    def test_variables_con_indice_de_dos_cifras(self):
        matriz = parsear_sistema("x10 = 4")

        self.assertEqual(len(matriz[0]), 11)
        self.assertEqual(matriz, [[0] * 9 + [1, 4]])


class PruebasEspaciosLibres(unittest.TestCase):
    def test_espacios_alrededor_de_operadores_y_variables(self):
        matriz = parsear_sistema("   x1   -   3 x2   =   0   ")

        self.assertEqual(matriz, [[1, -3, 0]])

    def test_espacios_alrededor_del_separador(self):
        matriz = parsear_sistema("x1 + x2 = 4   ;   x1 - x2 = 2")

        self.assertEqual(matriz, [[1, 1, 4], [1, -1, 2]])

    def test_sistema_sin_espacios(self):
        self.assertEqual(parsear_sistema("x1+x2=4;x1-x2=2"), [[1, 1, 4], [1, -1, 2]])

    def test_los_espacios_no_unen_fragmentos_de_un_indice(self):
        for variable in ("x 1", "x ₁", "x1 2", "x₁ ₂", "X₁\t2",
                         "x1\u00a0₂", "x1 ٢", "x₁\n₂", "x₁\r\n2"):
            for limitar in (False, True):
                with self.subTest(variable=variable, limitar=limitar):
                    ecuacion = f"{variable} = 1"
                    with self.assertRaisesRegex(ValueError, "índice completo"):
                        parsear_ecuacion(ecuacion, limitar_entrada=limitar)
                    with self.assertRaisesRegex(ValueError, "índice completo"):
                        analizar_sistema(f"x₁ = 0; {ecuacion}", limitar_entrada=limitar)

    def test_los_espacios_no_unen_cifras_de_coeficientes_o_constantes(self):
        for ecuacion in ("1 2x1 = 6", "1 / 1 2 x1 = 3", "x1 = 1 2",
                         "x1 + 1 . 2 = 6", "x1 = 1 _ 000", "x1 = 1e+ 2"):
            for limitar in (False, True):
                with self.subTest(ecuacion=ecuacion, limitar=limitar):
                    with self.assertRaises(ValueError):
                        analizar_sistema(ecuacion, limitar_entrada=limitar)

    def test_indice_contiguo_y_fracciones_con_espacios_conservan_la_ecuacion(self):
        for variable in ("x12", "x₁₂", "X₁2"):
            with self.subTest(variable=variable):
                ecuacion = f"( 1 / 2 ) {variable} + 2 x₁ = x1 + 1 / 4 {variable} + 3 / 7"
                matriz, reescritas = analizar_sistema(ecuacion, limitar_entrada=True)
                self.assertEqual(matriz, [[1] + [0] * 10 + [Fraction(1, 4), Fraction(3, 7)]])
                self.assertEqual(reescritas, [{
                    "numero": 1, "original": ecuacion,
                    "estandar": "x1 + 1/4x12 = 3/7",
                }])

    def test_nombres_y_multiplicacion_implicita_admitida(self):
        matriz, reescritas = analizar_sistema("2 x + (3) / (4) y = y - z + w - 2",
                                             limitar_entrada=True)
        self.assertEqual(matriz, [[2, Fraction(-1, 4), 1, -1, -2]])
        self.assertEqual(reescritas[0]["estandar"], "2x1 - 1/4x2 + x3 - x4 = -2")


class PruebasVariablesAusentes(unittest.TestCase):
    def test_la_variable_ausente_vale_cero(self):
        matriz = parsear_sistema("x1 - 3x2 - 5x3 = 0; x2 + x3 = 3")

        self.assertEqual(matriz, [[1, -3, -5, 0], [0, 1, 1, 3]])

    def test_cada_ecuacion_omite_una_variable_distinta(self):
        matriz = parsear_sistema("x1 + x3 = 5; x2 - x3 = 2")

        self.assertEqual(matriz, [[1, 0, 1, 5], [0, 1, -1, 2]])

    def test_la_cantidad_de_variables_la_marca_el_mayor_indice(self):
        matriz = parsear_sistema("x4 = 1; x1 = 2")

        self.assertEqual(matriz, [[0, 0, 0, 1, 1], [1, 0, 0, 0, 2]])

    def test_los_terminos_pueden_ir_desordenados(self):
        matriz = parsear_sistema("x2 + x1 = 3")

        self.assertEqual(matriz, [[1, 1, 3]])


class PruebasCoeficientesImplicitos(unittest.TestCase):
    def test_variable_sin_coeficiente_vale_uno(self):
        self.assertEqual(parsear_sistema("x1 - x2 = 4"), [[1, -1, 4]])

    def test_signo_positivo_explicito(self):
        self.assertEqual(parsear_sistema("+x1 + x2 = 2"), [[1, 1, 2]])

    def test_primer_termino_negativo(self):
        self.assertEqual(parsear_sistema("-x1 + x2 = 3; x1 + x2 = 5"), [[-1, 1, 3], [1, 1, 5]])


class PruebasTiposNumericos(unittest.TestCase):
    def test_enteros_negativos(self):
        self.assertEqual(parsear_sistema("-x1 - 2x2 = -5"), [[-1, -2, -5]])

    def test_fracciones(self):
        matriz = parsear_sistema("1/2x1 + 3/4x2 = 2")

        self.assertEqual(matriz, [[Fraction(1, 2), Fraction(3, 4), 2]])

    def test_fracciones_negativas(self):
        matriz = parsear_sistema("-3/4x1 = 1/2")

        self.assertEqual(matriz, [[Fraction(-3, 4), Fraction(1, 2)]])

    def test_decimales(self):
        matriz = parsear_sistema("0.5x1 + 1.25x2 = 3")

        self.assertEqual(matriz, [[Fraction(1, 2), Fraction(5, 4), 3]])

    def test_termino_independiente_decimal(self):
        self.assertEqual(parsear_sistema("x1 = 2.5"), [[1, Fraction(5, 2)]])

    def test_los_decimales_no_se_guardan_como_float(self):
        matriz = parsear_sistema("0.5x1 = 0.25")

        for numero in matriz[0]:
            self.assertNotIsInstance(numero, float)
            self.assertIsInstance(numero, Fraction)

    def test_un_entero_no_se_guarda_como_fraccion(self):
        matriz = parsear_sistema("2x1 = 6")

        for numero in matriz[0]:
            self.assertIsInstance(numero, int)


class PruebasVariablesRepetidas(unittest.TestCase):
    def test_los_coeficientes_repetidos_se_suman(self):
        self.assertEqual(parsear_sistema("x1 + 2x1 - x2 = 4"), [[3, -1, 4]])

    def test_los_coeficientes_repetidos_pueden_cancelarse(self):
        self.assertEqual(parsear_sistema("x1 - x1 + x2 = 2"), [[0, 1, 2]])


class PruebasErroresDelParser(unittest.TestCase):
    def test_sistema_vacio(self):
        for texto in ("", "   ", "\n"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError):
                    parsear_sistema(texto)

    def test_texto_que_no_es_cadena(self):
        with self.assertRaises(ValueError):
            parsear_sistema(None)

    def test_falta_el_signo_igual(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x1 + x2")

    def test_mas_de_un_signo_igual(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x1 = 2 = 3")

    def test_indice_cero(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x0 + x1 = 2")

    def test_variable_invalida(self):
        for texto in ("2y1 + x2 = 3", "x1 + abc = 2"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError):
                    parsear_sistema(texto)

    def test_sintaxis_invalida(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x1 ++ x2 = 3")

    def test_termino_independiente_no_numerico(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x1 = hola")

    def test_termino_incompleto(self):
        with self.assertRaises(ValueError):
            parsear_sistema("x1 + = 3")

    def test_separacion_invalida(self):
        for texto in ("x1 = 2;; x2 = 3", "x1 = 2;", "; x1 = 2"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError):
                    parsear_sistema(texto)

    def test_lado_vacio(self):
        for texto in ("x1 =", "= 3"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError):
                    parsear_sistema(texto)

    def test_ecuacion_sin_variables(self):
        for texto in ("3 = 5", "0 = 0", "x1 = 2; 4 = 4"):
            with self.subTest(texto=texto):
                with self.assertRaisesRegex(ValueError, "al menos una variable xN"):
                    parsear_sistema(texto)

    def test_denominador_cero(self):
        with self.assertRaises(ValueError):
            parsear_sistema("1/0x1 = 2")

    def test_el_mensaje_identifica_el_problema(self):
        with self.assertRaises(ValueError) as contexto:
            parsear_sistema("x1 = 2 = 3")

        self.assertEqual(
            str(contexto.exception),
            "Formato de sistema inválido: cada ecuación debe contener un "
            "único signo '='."
        )

    def test_el_mensaje_empieza_igual_para_cualquier_error(self):
        for texto in ("x1 + x2", "x0 = 1", "x1 = hola"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError) as contexto:
                    parsear_sistema(texto)

                self.assertTrue(
                    str(contexto.exception).startswith("Formato de sistema inválido:")
                )


class PruebasParsearEcuacion(unittest.TestCase):
    def test_devuelve_coeficientes_por_indice(self):
        coeficientes, termino_independiente = parsear_ecuacion("2x1 - x3 = 7")

        self.assertEqual(coeficientes, {1: 2, 3: -1})
        self.assertEqual(termino_independiente, 7)

    def test_devuelve_la_forma_estandar_de_una_ecuacion_libre(self):
        self.assertEqual(parsear_ecuacion("x1 - 6 = -x2"), ({1: 1, 2: 1}, 6))
        # Una variable escrita que se cancela conserva su columna, con coeficiente 0.
        self.assertEqual(parsear_ecuacion("x1 + x3 = x1 + 2"), ({1: 0, 3: 1}, 2))


class PruebasEcuacionesEnFormaLibre(unittest.TestCase):
    """P25.2: términos y constantes en ambos lados; PyGebra normaliza a a1x1 + … + anxn = b."""

    FORMAS_DE_X1_MAS_X2_IGUAL_6 = ("x1 + x2 = 6", "x1 - 6 = -x2", "6 = x1 + x2", "x2 = 6 - x1", "x2 + x1 = 6")

    def test_formas_equivalentes_producen_la_misma_representacion(self):
        for texto in self.FORMAS_DE_X1_MAS_X2_IGUAL_6:
            with self.subTest(texto=texto):
                self.assertEqual(parsear_ecuacion(texto), ({1: 1, 2: 1}, 6))
                self.assertEqual(parsear_sistema(texto), [[1, 1, 6]])
                self.assertEqual(parsear_sistema(texto, limitar_entrada=True), [[1, 1, 6]])

    def test_casos_aceptados(self):
        casos = (
            ("2x1 + 3 = x2 - 5", [[2, -1, -8]]),
            ("-x1 + 4x2 = 7", [[-1, 4, 7]]),
            ("3 = -2x1 + x2", [[-2, 1, 3]]),
            ("x1 + x1 + x2 = 6", [[2, 1, 6]]),
            ("0.5x1 + x2 = 3", [[Fraction(1, 2), 1, 3]]),
            ("1/2x1 - x2 = 4", [[Fraction(1, 2), -1, 4]]),
        )
        for texto, matriz in casos:
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto, limitar_entrada=True), matriz)

    def test_terminos_desordenados_conservan_su_signo(self):
        # -x2 + x1 = 6 es x1 - x2 = 6: reordenar no cambia signos.
        self.assertEqual(parsear_sistema("-x2 + x1 = 6"), [[1, -1, 6]])
        self.assertEqual(parsear_sistema("-x2 + x1 = 6"), parsear_sistema("x1 - x2 = 6"))

    def test_constantes_en_ambos_lados(self):
        for texto in ("x1 + 3 = 5", "x1 + 2 = 5 - 1", "3 + x1 - 1 = 4", "x1 = 6 - 2 - 2"):
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto), [[1, 2]])

    def test_variables_en_ambos_lados(self):
        self.assertEqual(parsear_sistema("x1 + x2 = x3 + 4"), [[1, 1, -1, 4]])
        self.assertEqual(parsear_sistema("2x1 = x1 + 3"), [[1, 3]])
        self.assertEqual(parsear_sistema("x1 - 6 = -x2 + 2x1"), [[-1, 1, 6]])

    def test_variables_repetidas_en_ambos_lados(self):
        self.assertEqual(parsear_sistema("x1 + x2 = x1 + 3"), [[0, 1, 3]])
        self.assertEqual(parsear_sistema("3x1 + x1 = 2x1 - 4"), [[2, -4]])

    def test_signos_negativos(self):
        # Solo variables a la izquierda: los signos escritos se conservan (compatibilidad).
        self.assertEqual(parsear_sistema("-x1 - x2 = -6"), [[-1, -1, -6]])
        # Solo variables a la derecha: se intercambian los lados, sin cambiar signos.
        self.assertEqual(parsear_sistema("-6 = -x1 - x2"), [[-1, -1, -6]])
        self.assertEqual(parsear_sistema("-x1 = x2 - 6"), [[-1, -1, -6]])

    def test_coeficientes_implicitos(self):
        self.assertEqual(parsear_sistema("x1 = -x2"), [[1, 1, 0]])
        self.assertEqual(parsear_sistema("-x1 = -x2 + 1"), [[-1, 1, 1]])

    def test_fracciones_y_decimales(self):
        self.assertEqual(
            parsear_sistema("1/2x1 + 1/3 = 1/6x2"), [[Fraction(1, 2), Fraction(-1, 6), Fraction(-1, 3)]]
        )
        self.assertEqual(
            parsear_sistema("0.25x1 - 1.5 = .5x2"), [[Fraction(1, 4), Fraction(-1, 2), Fraction(3, 2)]]
        )
        self.assertEqual(parsear_sistema("x1 + 1/2 = 1/2"), [[1, 0]])
        for numero in parsear_sistema("2x1 + 4/2 = 6")[0]:
            self.assertIsInstance(numero, int)

    def test_espacios(self):
        for texto in ("  x1-6   =  - x2 ", "x1-6=-x2", "x1 - 6 = - x2"):
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto), [[1, 1, 6]])
        # Los límites entre términos admiten espacios, pero el nombre xN es un solo token.
        with self.assertRaisesRegex(ValueError, "índice completo"):
            parsear_sistema("x 1 - 6 = - x 2")

    def test_ecuaciones_con_cero(self):
        casos = (
            ("x1 + x2 = 0", [[1, 1, 0]]),
            ("0 = x1 - x2", [[1, -1, 0]]),
            ("x1 + 0 = 5", [[1, 5]]),
            ("0x1 + x2 = 3 + 0", [[0, 1, 3]]),
            # Todo se cancela: una fila 0 = 0 (redundante) o 0 = 1 (contradicción).
            ("x1 = x1", [[0, 0]]),
            ("x1 = x1 + 1", [[0, 1]]),
        )
        for texto, matriz in casos:
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto), matriz)

    def test_variables_ausentes_en_alguna_ecuacion(self):
        self.assertEqual(
            parsear_sistema("x1 - 6 = -x3; x2 = 2 + x1"),
            [[1, 0, 1, 6], [-1, 1, 0, 2]],
        )

    def test_se_resuelve_igual_que_la_forma_normalizada(self):
        from backend.sistemas import resolver_sistema_gauss_jordan

        libre = resolver_sistema_gauss_jordan(parsear_sistema("x1 - 6 = -x2; x2 = x1 - 2"))
        normal = resolver_sistema_gauss_jordan(parsear_sistema("x1 + x2 = 6; -x1 + x2 = -2"))
        self.assertEqual(libre["solucion_general"], ["x1 = 4", "x2 = 2"])
        self.assertEqual(libre["solucion_general"], normal["solucion_general"])


class PruebasSeparacionPorLineas(unittest.TestCase):
    """Una ecuación por línea: ';', '\\n' y '\\r\\n' separan; las líneas vacías no cuentan."""

    CON_PUNTO_Y_COMA = "x1 - 6 = -x2; 2x1 + x2 = 8"

    def test_una_por_linea_es_el_mismo_sistema_que_con_punto_y_coma(self):
        esperado = analizar_sistema(self.CON_PUNTO_Y_COMA)
        self.assertEqual(esperado[0], [[1, 1, 6], [2, 1, 8]])
        for texto in ("x1 - 6 = -x2\n2x1 + x2 = 8", "x1 - 6 = -x2\n2x1 + x2 = 8\n"):
            with self.subTest(texto=texto):
                self.assertEqual(analizar_sistema(texto), esperado)
                self.assertEqual(parsear_sistema(texto, limitar_entrada=True), esperado[0])

    def test_saltos_de_windows(self):
        texto = "x1 - 6 = -x2\r\n2x1 + x2 = 8\r\n"
        self.assertEqual(analizar_sistema(texto), analizar_sistema(self.CON_PUNTO_Y_COMA))
        # El \r no llega a las ecuaciones reescritas.
        self.assertEqual(analizar_sistema(texto)[1][0]["original"], "x1 - 6 = -x2")

    def test_varias_lineas(self):
        texto = "x1 + x2 + x3 = 6\nx1 - x2 = 0\n2x3 = x1 + 4\nx4 = 1"
        self.assertEqual(
            parsear_sistema(texto),
            parsear_sistema("x1 + x2 + x3 = 6; x1 - x2 = 0; 2x3 = x1 + 4; x4 = 1"),
        )
        self.assertEqual(len(parsear_sistema(texto)), 4)

    def test_las_lineas_vacias_se_ignoran(self):
        esperado = analizar_sistema(self.CON_PUNTO_Y_COMA)
        for texto in (
            "x1 - 6 = -x2\n\n2x1 + x2 = 8",
            "\n\nx1 - 6 = -x2\n  \t \n\n2x1 + x2 = 8\n\n",
            "x1 - 6 = -x2\r\n\r\n\r\n2x1 + x2 = 8",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(analizar_sistema(texto), esperado)

    def test_combinacion_de_punto_y_coma_y_saltos(self):
        esperado = parsear_sistema("x1 = 1; x2 = 2; x3 = 3")
        for texto in (
            "x1 = 1; x2 = 2\nx3 = 3",
            "x1 = 1;\nx2 = 2;\nx3 = 3",       # el teclado inserta ';' y salto de línea
            "x1 = 1;\r\nx2 = 2;\r\n\r\nx3 = 3",
            "x1 = 1\n;x2 = 2\nx3 = 3",
        ):
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto), esperado)
        # La numeración de las reescritas cuenta ecuaciones, no tramos entre ';'.
        _, reescritas = analizar_sistema("x1 = 1; x2 = 2\n6 = x3")
        self.assertEqual(reescritas, [{"numero": 3, "original": "6 = x3", "estandar": "x3 = 6"}])

    def test_una_ecuacion_individual_sigue_igual(self):
        for texto in ("x1 - 6 = -x2", "x1 - 6 = -x2\n", "\r\n  x1 - 6 = -x2  \r\n", "\n\nx1 - 6 = -x2\n\n"):
            with self.subTest(texto=texto):
                self.assertEqual(analizar_sistema(texto), analizar_sistema("x1 - 6 = -x2"))

    def test_una_ecuacion_puede_seguir_en_la_linea_siguiente(self):
        # Un salto solo separa si las dos líneas traen su '='; así siguen valiendo
        # las ecuaciones partidas en varias líneas, que ya se aceptaban.
        for texto in ("x1 + x2\n= 6", "x1 + x2 =\n6", "x1 +\r\nx2 = 6", "x1 + x2\n\n= 6", "x1 = 6\n- x2"):
            with self.subTest(texto=texto):
                self.assertEqual(parsear_sistema(texto), [[1, 1, 6]])
        self.assertEqual(parsear_sistema("x1 + x2\n= 6\nx1 - x2 = 0"), [[1, 1, 6], [1, -1, 0]])

    def test_una_continuacion_inequivoca_puede_ir_entre_otras_ecuaciones(self):
        casos = (
            ("x1 = 6\n- x2\nx3 = 1", "x1 = 6 - x2; x3 = 1"),      # -x2 y x3 no se unen
            ("x1 = 6 -\nx2\n+ x3 = 1", "x1 = 6 - x2; + x3 = 1"),  # «x1 = 6 -» no acaba ahí
            ("x1 =\n- x2\n+ x3 = 1", "x1 = -x2; + x3 = 1"),
            ("x1 = 1\n/ 2\nx2 = 3", "x1 = 1/2; x2 = 3"),
            ("x1 = 6\n- x2; + x3 = 1", "x1 = 6 - x2; + x3 = 1"),
        )
        for texto, en_una_linea in casos:
            for salto in ("\n", "\r\n"):
                with self.subTest(texto=texto, salto=salto):
                    self.assertEqual(parsear_sistema(texto.replace("\n", salto)), parsear_sistema(en_una_linea))

    def test_una_primera_linea_sin_incognitas_no_es_una_ecuacion_completa(self):
        # «6 = 5» no puede separarse de «+ x»: la única lectura es 6 = 5 + x.
        for x, y in (("x", "y"), ("x1", "x2"), ("x₁", "x₂")):
            for signo_x, signo_y, salto in product("+-", "+-", ("\n", "\r\n")):
                lineas = (f"6 = {5 if signo_x == '+' else 7}", f"{signo_x} {x}", f"{signo_y} {y} = {signo_y}2")
                with self.subTest(lineas=lineas, salto=salto):
                    matriz = parsear_sistema(salto.join(lineas), limitar_entrada=True)
                    self.assertEqual(matriz, parsear_sistema(f"{lineas[0]} {lineas[1]}; {lineas[2]}"))
                    self.assertEqual([fila[0] + 2 * fila[1] for fila in matriz], [fila[2] for fila in matriz])
        self.assertEqual(parsear_sistema("6\n= 5\n+ 1\n- x1\n+ x2 = 2"), parsear_sistema("6 = 5 + 1 - x1; + x2 = 2"))

    def comprobar_cortes(self, lineas, *, limitar=True):
        """Con un solo corte válido, y si es el habitual, da su matriz; si no, se rechaza.

        El «=» de la segunda ecuación está en la última línea y el habitual corta justo antes.
        """
        def leer(texto):
            try:
                return parsear_sistema(texto, limitar_entrada=limitar)
            except ValueError as error:
                return str(error)

        cortes = [leer(f"{' '.join(lineas[:i])}; {' '.join(lineas[i:])}") for i in range(1, len(lineas))]
        validos = [matriz for matriz in cortes if isinstance(matriz, list)]
        for salto in ("\n", "\r\n", "\u2028"):
            with self.subTest(lineas=lineas, salto=salto, limitar=limitar):
                leido = leer(salto.join(lineas))
                if len(validos) > 1:
                    self.assertIn("no queda claro", leido)
                elif validos and isinstance(cortes[-1], str):
                    # La única lectura es otra: el motivo de la habitual y cómo separarlas, sin hablar de duda.
                    self.assertTrue(str(leido).startswith(cortes[-1]), leido)
                    self.assertIn("empieza otra ecuación, pon ;", leido)
                else:
                    self.assertEqual(leido, cortes[-1])
        return len(validos)

    def test_solo_es_dudosa_una_division_que_se_puede_leer(self):
        # «2.» y «1_000» valen como lado completo, no dentro de una suma: «- y + 2. = y» no se lee.
        unicas = ("+2.=y", "+1_000=500y", "+ 1_0.5 = y", "- 2.=y", "+x/2=y", "+2=y*y")
        dudosas = ("+2=y", "+2.0=y", "+.5=y", "+(1/2)=y", "+1/2=y", "-y=-2")
        for ultima in unicas[:4] + dudosas:
            self.assertEqual(self.comprobar_cortes(["4=5", "+x", "-y", ultima]), 1 if ultima in unicas else 2)
        for ultima in unicas[4:]:
            self.assertEqual(self.comprobar_cortes(["4=5", "+x", "-y", ultima]), 0)
        self.assertEqual(self.comprobar_cortes(["4=5", "+x", "-y", "+1e2=50y"], limitar=False), 1)
        self.assertEqual(parsear_sistema("4=5\n+x\n-y\n+2.=y", limitar_entrada=True), [[1, -1, -1], [0, 1, 2]])

    def test_todos_los_cortes_de_tres_a_cinco_lineas(self):
        medias = ("+x", "−y", "+ 2", "+2.", "/3")
        vistos = set()
        for primera in ("4=5", "x=1", "x=1_000"):
            for ultima in ("+2.=y", "+2=y", "-y=-2", "x=1", "=2"):
                for cuantas in (1, 2, 3):
                    for media in product(medias, repeat=cuantas):
                        vistos.add(min(self.comprobar_cortes([primera, *media, ultima]), 2))
        self.assertEqual(vistos, {0, 1, 2})

    def test_una_division_fuera_del_presupuesto_no_es_una_lectura(self):
        p, q = "9" * 99, "9" * 98 + "7"
        self.assertEqual(self.comprobar_cortes(["x=1", f"+1/{p}", f"+1/{q}+y=2"]), 1)
        self.assertEqual(self.comprobar_cortes(["x=1", "+1/3", "+1/7+y=2"]), 2)
        self.assertEqual(self.comprobar_cortes(["x=1", *["+1"] * 60, f"+1/{p}", f"+1/{q}+y=2"]), 1)
        # Ningún corte vale por separado; los dos a la vez, sí.
        lineas = ["x=1", "+y", f"+1/{p}", "+2=3", f"+1/{q}", "+z", "+w=5"]
        habitual = ("x=1+y+1/{0}; 2=3+1/{1}+z; w=5", "x=1; y+1/{0}+2=3; 1/{1}+z+w=5")
        for texto in habitual:
            self.assertEqual(len(parsear_sistema(texto.format(p, q), limitar_entrada=True)), 3)
        with self.assertRaisesRegex(ValueError, r"si «\+y» continúa «x=1»"):
            parsear_sistema("\n".join(lineas), limitar_entrada=True)

    def suma_que_se_cancela(self, cuantos, incognita=""):
        """Tres líneas; empezar en la segunda añade 1/d₀, que en la primera ya está restado.

        Los totales son pequeños, pero la mayor suma intermedia ocupa unos 328 bits por denominador.
        """
        d = [10**99 + 2 * i + 1 for i in range(cuantos)]
        ida, vuelta = (f"{signo}1/{{}}{incognita}" for signo in "+-")
        return [f"x=1{vuelta.format(d[0])}",
                "".join(map(ida.format, d)) + "".join(map(vuelta.format, d[:0:-1])), "+y=2"]

    def test_un_corte_cuya_suma_intermedia_no_cabe_no_es_una_lectura(self):
        # 36: caben los dos cortes. 37: solo el habitual. 38 y 39: ninguno, y entonces tampoco hay duda.
        for incognita in ("", "x", "y"):
            validos = [self.comprobar_cortes(self.suma_que_se_cancela(n, incognita)) for n in (36, 37, 38, 39)]
            self.assertEqual(validos, [2, 1, 0, 0])
        self.assertEqual(parsear_sistema("\n".join(self.suma_que_se_cancela(37)), limitar_entrada=True),
                         [[1, 0, 1], [0, 1, 2]])
        with self.assertRaisesRegex(ValueError, "números demasiado grandes"):
            parsear_sistema("\n".join(self.suma_que_se_cancela(38)), limitar_entrada=True)
        # Con un entero de 100 cifras delante es el numerador el que llega antes al límite.
        grande = "9" * 100
        validos = []
        for n in (35, 36, 37):
            primera, suma, ultima = self.suma_que_se_cancela(n)
            validos.append(self.comprobar_cortes([primera, f"+{grande}{suma}-{grande}", ultima]))
        self.assertEqual(validos, [2, 1, 0])

    def test_muchos_cortes_con_sumas_intermedias_grandes_caben_en_el_presupuesto(self):
        for cuantos in (232, 700):
            with self.subTest(cuantos):
                primera, *resto = self.suma_que_se_cancela(37)
                texto = "\n".join([primera, *["+1"] * cuantos, *resto])
                self.assertEqual(parsear_sistema(texto, limitar_entrada=True), [[1, 0, cuantos + 1], [0, 1, 2]])

    def test_las_sumas_intermedias_se_miran_en_el_orden_escrito(self):
        # Con un límite de 4 bits (15) bastan fracciones pequeñas para pasarlo en cualquier punto de la suma.
        piezas = ("+1/2", "-1/2", "+1/3-1/3", "+1/5x", "-1/5x", "+7+7-14", "+1/2+1/5-1/5")
        vistos = set()
        with patch("backend.seguridad_numerica.BITS_MAXIMOS", 4):
            for primera, ultima in (("x=1", "+y=2"), ("x=1-1/2", "+1/3+y=2"), ("1/5x=1", "-1/3+x=y")):
                for cuantas in (1, 2, 3):
                    for medias in product(piezas, repeat=cuantas):
                        vistos.add(min(self.comprobar_cortes([primera, *medias, ultima]), 2))
            # Desde la última línea dudosa no cabe (31/30), pero una antes sí: -1/3 cancela a tiempo.
            self.assertEqual(self.comprobar_cortes(["x=1/2", "-1/3", "+1/3+1/2+1/5-1/5", "+y=2"]), 2)
            # Al revés: la segunda línea no cabe sola, y eso no dice nada de empezar en la tercera.
            lineas = ["x=-1/2", "+1/2+1/3+1/5-1/3-1/5-1/2", "+1/7-1/7", "+y=2"]
            self.assertEqual(self.comprobar_cortes(lineas), 2)
        self.assertEqual(vistos, {0, 1, 2})

    def test_una_sola_lectura_que_no_es_la_habitual_explica_el_error_y_la_separacion(self):
        casos = (
            ("x1 = 6\n- x2\n= 1", "- x2", "a ambos lados"),
            ("x1 = 6\n- x2 +\nx3 = 1", "- x2 +", "cada \\+ o - debe ir seguido"),
            ("x = 6\n+ y\n- 3 = 4", "+ y", "al menos una variable"),
        )
        for texto, linea, motivo in casos:
            for salto, limitar in product(("\n", "\r\n"), (False, True)):
                with self.subTest(texto=texto, salto=salto, limitar=limitar):
                    with self.assertRaisesRegex(ValueError, motivo) as contexto:
                        parsear_sistema(texto.replace("\n", salto), limitar_entrada=limitar)
                    mensaje = str(contexto.exception)
                    self.assertIn(f"Si «{linea}» empieza otra ecuación, pon ; al final de la anterior.", mensaje)
                    self.assertNotIn("no queda claro", mensaje)
                    self.assertEqual(parsear_sistema(mensaje.partition("Ejemplo: ")[2].rstrip(".")),
                                     [[4, 1, 6], [1, 3, 7]])

    def test_ninguna_division_se_puede_leer_si_sobran_variables(self):
        self.assertEqual(self.comprobar_cortes(["x1=6", "-x12", "=1"]), 1)
        self.assertEqual(self.comprobar_cortes(["x1=6", "-x13", "=1"]), 0)
        self.assertEqual(self.comprobar_cortes(["x1=6", "-x13", "=1"], limitar=False), 1)

    def test_no_hay_duda_si_otra_parte_del_sistema_no_se_puede_leer(self):
        for otra, motivo in (("5x", "único signo '='"), ("5=5", "al menos una variable"), ("x1=3", "sin mezclar"),
                             ("z=2*x", r"sin \*"), ("x=y=2", "único signo '='")):
            for texto in (f"x=1\n+y\n+z=2;{otra}", f"{otra};x=1\n+y\n+z=2"):
                with self.subTest(texto):
                    with self.assertRaisesRegex(ValueError, motivo) as contexto:
                        parsear_sistema(texto, limitar_entrada=True)
                    self.assertNotIn("no queda claro", str(contexto.exception))

    def test_un_sistema_muy_largo_sin_limites_no_agota_la_pila(self):
        for ultima, motivo in (("x=1", "no queda claro"), ("5=5", "no queda claro|al menos una variable")):
            with self.subTest(ultima):
                with self.assertRaisesRegex(ValueError, motivo):
                    parsear_sistema("x=1\n" + "+y\n-z=2\n" * 1500 + ultima)

    P, Q = "9" * 99, "9" * 98 + "7"  # 1/P y 1/Q no caben juntas en una ecuación.

    def con_cortes(self, cuantos, x=5):
        """Dos ecuaciones y una sola lectura: adelantar el corte reúne 1/P con 1/Q."""
        return f"x={x}" + "\n+1" * cuantos + f"\n+1/{self.P}\n+1/{self.Q}+y=2"

    def con_dos_fronteras(self, cuantos):
        """Tres ecuaciones y una sola lectura, que exige comparar cada par de cortes."""
        return (f"x=5{'\n+1' * cuantos}\n+1/{self.Q}\n+1/{self.P}+y=2{'\n+1' * cuantos}"
                f"\n-1/{self.P}\n+1/{self.Q}+z=3")

    def explicito(self, texto):
        """El mismo sistema con ; antes de cada línea con «=»."""
        lineas = texto.replace(";", "\n").split("\n")
        return "".join((";" if n and "=" in linea else " ") + linea for n, linea in enumerate(lineas))

    def leer_contando(self, texto):
        with patch("backend.parser_sistemas._leer_termino", wraps=_leer_termino) as leer:
            return parsear_sistema(texto, limitar_entrada=True), leer.call_count

    def test_comparar_lecturas_no_multiplica_el_trabajo(self):
        casos = {
            "un literal decide": "4=5\n+x" + "\n+1" * 3000 + "\n+2.=y",
            "la incógnita al final": "4=5" + "\n+1" * 3000 + "\n+x\n-y\n+2.=y",
            "232 cortes": self.con_cortes(230),
            "miles de cortes": self.con_cortes(3000),
            "dos tramos": ";".join(self.con_cortes(220, x) for x in (5, 6)),
            "seis tramos": ";".join(self.con_cortes(220, x) for x in range(1, 7)),
            "dos fronteras": self.con_dos_fronteras(60),
        }
        for nombre, texto in casos.items():
            with self.subTest(nombre):
                self.assertLess(len(texto), 10_000)
                esperada, terminos = self.leer_contando(self.explicito(texto))
                matriz, leidos = self.leer_contando(texto)
                self.assertEqual(matriz, esperada)
                self.assertLess(leidos, 3 * terminos)

    def test_el_presupuesto_de_comparacion_es_de_toda_la_entrada(self):
        tramo = self.con_dos_fronteras(100)
        self.assertEqual(len(parsear_sistema(tramo, limitar_entrada=True)), 3)
        texto = ";".join([tramo] * 4)
        with self.assertRaises(ValueError) as contexto:
            parsear_sistema(texto, limitar_entrada=True)
        # Quedarse sin comprobar no es haber encontrado otra lectura.
        self.assertNotIn("no queda claro", str(contexto.exception))
        self.assertRegex(str(contexto.exception), "demasiadas líneas.*Separa las ecuaciones con ;")
        self.assertEqual(len(parsear_sistema(self.explicito(texto), limitar_entrada=True)), 12)

    def medir_comparacion(self, texto, presupuesto=_RELECTURA_MAXIMA):
        """(lectura o error, sumas y restas hechas al comparar, cuántas sin pagar antes, presupuesto gastado)."""
        operaciones = {Fraction.__add__.__code__, Fraction.__sub__.__code__}
        saldo, pagada, hechas, sin_pagar = (), False, 0, 0

        def anotar(marco, evento, _):
            nonlocal saldo, pagada, hechas, sin_pagar
            if evento != "call":
                return
            if marco.f_code.co_name == "gastar":
                saldo, pagada = marco.f_locals["relectura"], True
            elif marco.f_code in operaciones:
                # Leer los miembros («acumular») crece con el texto, no con las divisiones: va aparte.
                while marco and marco.f_code.co_name not in ("acumular", "_buscar_otra_lectura"):
                    marco = marco.f_back
                if marco and marco.f_code.co_name != "acumular":
                    hechas += 1
                    sin_pagar += not pagada
                    pagada = False

        anterior = sys.getprofile()
        with patch("backend.parser_sistemas._RELECTURA_MAXIMA", presupuesto):
            sys.setprofile(anotar)
            try:
                leido = parsear_sistema(texto, limitar_entrada=True)
            except ValueError as error:
                leido = str(error)
            finally:
                sys.setprofile(anterior)
        return leido, hechas, sin_pagar, presupuesto - length_hint(saldo)

    def test_cada_suma_al_comparar_lecturas_se_paga_antes_de_hacerla(self):
        primera, suma, ultima = self.suma_que_se_cancela(37)
        suma += "+1-1" * 160  # Tras pasar el límite quedan 356 sumas que no hace falta hacer.
        tramos = ["\n".join([primera, suma, ultima]), self.con_dos_fronteras(153), self.con_cortes(14), "x=1\n+1\n+2.=y"]
        for texto in (";".join(tramos), ";".join(tramos[::-1])):
            with self.subTest(primero=texto[:9]):
                matriz, hechas, sin_pagar, gastado = self.medir_comparacion(texto)
                self.assertEqual(matriz, parsear_sistema(self.explicito(texto), limitar_entrada=True))
                self.assertEqual(sin_pagar, 0)
                self.assertGreater(hechas, 24_000)
                self.assertLessEqual(hechas, gastado)
                # No queda saldo: con una línea más ya no se puede afirmar que haya una sola lectura.
                texto = texto.replace("x=1\n+1\n+2.", "x=1\n+1\n+1\n+2.")
                error, hechas, sin_pagar, gastado = self.medir_comparacion(texto)
                self.assertIn("demasiadas líneas", error)
                self.assertNotIn("no queda claro", error)
                self.assertEqual(sin_pagar, 0)
                self.assertLessEqual(hechas, gastado)
        # Muchos cortes que pasan el límite en el mismo punto: lo que falta tras él se suma y se paga una vez.
        texto = "\n".join([primera, *["+1"] * 232, suma, ultima])
        matriz, hechas, sin_pagar, gastado = self.medir_comparacion(texto)
        self.assertEqual((matriz, sin_pagar), ([[1, 0, 233], [0, 1, 2]], 0))
        self.assertLessEqual(hechas, gastado)
        self.assertLess(gastado, 6_000)

    def test_con_cualquier_presupuesto_se_lee_bien_o_se_piden_separadores(self):
        # Ninguna otra división cabe en 4 bits, y las dos primeras pasan el límite en el mismo punto que la tercera.
        texto = "x=-2-1/2\n+1\n+1\n+1/2+1/3+1/5-1/3-1/5+1-1+1-1\n+y=2"
        with patch("backend.seguridad_numerica.BITS_MAXIMOS", 4):
            matriz, _, _, necesario = self.medir_comparacion(texto)
            self.assertEqual(matriz, [[1, 0, 0], [0, 1, 2]])
            for presupuesto in range(necesario + 1):
                with self.subTest(presupuesto):
                    leido, hechas, sin_pagar, _ = self.medir_comparacion(texto, presupuesto)
                    self.assertEqual(sin_pagar, 0)
                    self.assertLessEqual(hechas, presupuesto)
                    if presupuesto < necesario:
                        self.assertIn("demasiadas líneas", leido)
                    else:
                        self.assertEqual(leido, matriz)

    def test_muchos_cortes_no_tapan_un_error_de_la_ecuacion(self):
        largo = "\n+1" * 3000
        for texto, motivo in ((f"x=5*2{largo}\n+y=2", r"sin \*"), (f"x=1{largo}\n+y=2^2", "potencias"),
                              (f"x1=5{largo}\n+x13=2", "12 variables"), (f"x=5{largo}\n+x2=2", "sin mezclar")):
            with self.subTest(motivo):
                with self.assertRaisesRegex(ValueError, motivo):
                    parsear_sistema(texto, limitar_entrada=True)

    def test_los_separadores_de_linea_al_pegar_son_saltos(self):
        for salto in ("\u2028", "\u2029", "\r"):
            with self.subTest(salto=salto):
                self.assertEqual(parsear_sistema(f"4x+y=6{salto}x+3y=7"), [[4, 1, 6], [1, 3, 7]])
                self.assertEqual(parsear_sistema(f"4x+y=6;{salto}x{salto}+3y=7"), [[4, 1, 6], [1, 3, 7]])
                for x in ("x", "-x"):
                    for otro in ("\n", "\r\n", salto):
                        with self.assertRaisesRegex(ValueError, f"si «{x}» continúa «4x\\+y=6»"):
                            parsear_sistema(f"4x+y=6{salto}{x}{otro}+3y=7", limitar_entrada=True)
        # Los espacios, también los tipográficos, siguen sin separar.
        for espacio in (" ", "\t", "\xa0", "\u2009", "\u202f"):
            with self.subTest(espacio=espacio):
                self.assertEqual(parsear_sistema(f"4x{espacio}+{espacio}y{espacio}={espacio}6"), [[4, 1, 6]])

    def test_una_linea_que_puede_ser_de_dos_ecuaciones_se_rechaza(self):
        # (texto, línea dudosa, lo anterior): el aviso cita las dos y propone el «;».
        casos = (
            ("4x+y=6\nx\n+3y=7", "x", "4x+y=6"),
            ("4x+y=6\n-x\n+3y=5", "-x", "4x+y=6"),
            ("4x + y = 6\n\n−x\n+ 3y = 5", "−x", "4x + y = 6"),
            ("x1 = 6\n- 2\nx2 = 1", "- 2", "x1 = 6"),              # ¿-2 o -2x2?
            ("x = 6\n+ y\n+ z\n- 3 = 4", "+ y", "x = 6"),         # sin «;» no se puede leer; con él, de dos formas
            ("6 = 5\n+ x\n- y\n+ z = -2", "- y", "6 = 5 + x"),    # «6 = 5» no cuenta; «6 = 5 + x», sí
            ("x1 + x2\n= 6\nx1\n- x2 = 2", "x1", "x1 + x2 = 6"),
            # Falta un «=»: un salto de línea no multiplica 6 por x ni 3 por x.
            ("4x + y = 6\nx + 3y", "x + 3y", "4x + y = 6"),
            ("x + y = 3\ny + z\nx + z = 4", "y + z", "x + y = 3"),
            ("x - 3\nx + y = 5", "x + y = 5", "x - 3"),
        )
        for texto, dudosa, anterior in casos:
            for salto in ("\n", "\r\n"):
                for limitar in (False, True):
                    with self.subTest(texto=texto, salto=salto, limitar=limitar):
                        with self.assertRaises(ValueError) as contexto:
                            analizar_sistema(texto.replace("\n", salto), limitar_entrada=limitar)
                        mensaje = str(contexto.exception)
                        self.assertTrue(mensaje.startswith("Formato de sistema inválido:"), mensaje)
                        self.assertIn(f"si «{dudosa}» continúa «{anterior}» o empieza otra ecuación", mensaje)
                        # El ejemplo del aviso es un sistema válido.
                        self.assertEqual(parsear_sistema(mensaje.partition("Ejemplo: ")[2].rstrip(".")),
                                         [[4, 1, 6], [1, 3, 7]])

    def test_un_punto_y_coma_aclara_la_ecuacion_partida(self):
        casos = (
            ("4x+y=6;\nx\n+3y=7", [[4, 1, 6], [1, 3, 7]]),
            ("4x+y=6;\n-x\n+3y=5", [[4, 1, 6], [-1, 3, 5]]),
            ("x1 + x2 + x3 + x4 = 10;\nx1 - x2 + 2x3\n+ 3x4 = 17\n2x1 + x2 - x3 + x4 = 5\nx1 + 2x2 + x3 - x4 = 4",
             [[1, 1, 1, 1, 10], [1, -1, 2, 3, 17], [2, 1, -1, 1, 5], [1, 2, 1, -1, 4]]),
        )
        for texto, matriz in casos:
            for salto in ("\n", "\r\n"):
                with self.subTest(texto=texto, salto=salto):
                    self.assertEqual(parsear_sistema(texto.replace("\n", salto), limitar_entrada=True), matriz)
                    with self.assertRaisesRegex(ValueError, "empieza otra ecuación"):
                        parsear_sistema(texto.replace(";", "").replace("\n", salto), limitar_entrada=True)

    def test_el_aviso_abrevia_las_lineas_largas(self):
        larga = " + ".join(["x1"] * 500)
        with self.assertRaises(ValueError) as contexto:
            parsear_sistema(f"{larga} = 6\n{larga}", limitar_entrada=True)
        self.assertLess(len(str(contexto.exception)), 500)

    def test_los_errores_de_punto_y_coma_no_cambian(self):
        for texto in ("x1 = 2;", "; x1 = 2", "x1 = 2;; x2 = 3", "x1 = 2;\n\n;x2 = 3", "x1 = 2;\n"):
            with self.subTest(texto=texto):
                with self.assertRaisesRegex(ValueError, "ninguna puede quedar vacía"):
                    parsear_sistema(texto)
        with self.assertRaisesRegex(ValueError, "único signo '='"):
            parsear_sistema("x1 = 2 = 3")
        with self.assertRaisesRegex(ValueError, "términos a ambos lados"):
            parsear_sistema("x1 = 1\n= 5")


class PruebasAnalizarSistema(unittest.TestCase):
    def test_solo_se_reescriben_las_ecuaciones_que_no_estaban_en_forma_estandar(self):
        matriz, reescritas = analizar_sistema("x1 + x2 = 6; x1 -  6 = -x2; 6=x1+x2")

        self.assertEqual(matriz, [[1, 1, 6]] * 3)
        self.assertEqual(reescritas, [
            {"numero": 2, "original": "x1 - 6 = -x2", "estandar": "x1 + x2 = 6"},
            {"numero": 3, "original": "6=x1+x2", "estandar": "x1 + x2 = 6"},
        ])

    def test_formas_que_ya_funcionaban_no_generan_pasos(self):
        for texto in ("x1 + x2 = 3; x1 - x2 = 1", "x2 + x1 = 3", "x1 + 2x1 - x2 = 4", "-x1 = 5", "x1 = 1_000"):
            with self.subTest(texto=texto):
                matriz, reescritas = analizar_sistema(texto, limitar_entrada=True)
                self.assertEqual(reescritas, [])
                self.assertEqual(matriz, parsear_sistema(texto))

    def test_la_forma_estandar_agrupa_y_cambia_de_lado(self):
        casos = (
            ("2x1 + 3 = x2 - 5", "2x1 - x2 = -8"),
            ("3 = -2x1 + x2", "-2x1 + x2 = 3"),
            ("x1 = 6 - 2", "x1 = 4"),
            ("1/2x1 + 1 = x2", "1/2x1 - x2 = -1"),
            ("x1 = x1 + 1", "0 = 1"),
        )
        for texto, estandar in casos:
            with self.subTest(texto=texto):
                _, reescritas = analizar_sistema(texto)
                self.assertEqual([ecuacion["estandar"] for ecuacion in reescritas], [estandar])


class PruebasRechazoNoLineal(unittest.TestCase):
    """Un parser de álgebra lineal, no un CAS: lo no lineal se rechaza con su motivo."""

    def test_expresiones_no_lineales(self):
        casos = (
            ("x1*x2 = 5", "multiplica dos variables"),
            ("x1x2 = 5", "multiplica dos variables"),
            ("x1 = x2*x1", "multiplica dos variables"),
            ("x1^2 = 4", "eleva una variable a una potencia"),
            ("x1 = x2^3", "eleva una variable a una potencia"),
            ("1/x1 = 2", "divide por una variable"),
            ("sqrt(x1) = 3", "sqrt(…) no forma parte de una ecuación lineal"),
            ("sin(x1) = 0", "sin(…) no forma parte de una ecuación lineal"),
        )
        for texto, motivo in casos:
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError) as contexto:
                    parsear_sistema(texto, limitar_entrada=True)
                mensaje = str(contexto.exception)
                self.assertTrue(mensaje.startswith("Formato de sistema inválido:"), mensaje)
                self.assertIn(motivo, mensaje)
                if "variable" in motivo:
                    self.assertIn("deja de ser lineal", mensaje)

    def test_sintaxis_invalida_con_mensaje_comprensible(self):
        casos = (
            ("2*x1 = 3", "sin *, como 2x1"),
            ("x1/2 = 1", "la fracción antes de la variable"),
            ("2(x1 + x2) = 6", "sin paréntesis"),
            ("2^2x1 = 3", "las potencias no forman parte"),
            ("x1 + y = 3", "sin mezclar ambas notaciones"),
            ("x1 = test", "«test» no es un número ni una variable xN"),
            ("x1 ++ x2 = 3", "cada + o - debe ir seguido"),
            ("x1 = 2 -", "cada + o - debe ir seguido"),
            ("x1 = 1/0", "un número no puede tener denominador cero"),
            ("x1 + 1/0 = x2", "un número no puede tener denominador cero"),
            ("x1 = 1/0x2", "un coeficiente no puede tener denominador cero"),
        )
        for texto, fragmento in casos:
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError) as contexto:
                    parsear_sistema(texto, limitar_entrada=True)
                self.assertIn(fragmento, str(contexto.exception))
                self.assertNotIn("Traceback", str(contexto.exception))


class PruebasConvertirANumero(unittest.TestCase):
    def test_entero(self):
        self.assertEqual(convertir_a_numero("7"), 7)
        self.assertIsInstance(convertir_a_numero("7"), int)

    def test_entero_negativo(self):
        self.assertEqual(convertir_a_numero("-7"), -7)

    def test_fraccion(self):
        self.assertEqual(convertir_a_numero("3/4"), Fraction(3, 4))

    def test_fraccion_que_equivale_a_un_entero(self):
        self.assertEqual(convertir_a_numero("4/2"), 2)
        self.assertIsInstance(convertir_a_numero("4/2"), int)

    def test_decimal(self):
        self.assertEqual(convertir_a_numero("1.25"), Fraction(5, 4))
        self.assertNotIsInstance(convertir_a_numero("1.25"), float)

    def test_espacios_alrededor(self):
        self.assertEqual(convertir_a_numero("  -3/4  "), Fraction(-3, 4))

    def test_espacios_dentro_de_la_fraccion(self):
        self.assertEqual(convertir_a_numero("1 / 2"), Fraction(1, 2))

    def test_texto_invalido(self):
        for texto in ("", "hola", "1/0", "x1", "1,5"):
            with self.subTest(texto=texto):
                with self.assertRaises(ValueError):
                    convertir_a_numero(texto)


class PruebasConstruirMatrizAumentada(unittest.TestCase):
    def test_une_coeficientes_y_terminos_independientes(self):
        matriz = construir_matriz_aumentada([[1, -3, -5], [0, 1, 1]], [0, 3])

        self.assertEqual(matriz, [[1, -3, -5, 0], [0, 1, 1, 3]])

    def test_conserva_fracciones(self):
        matriz = construir_matriz_aumentada([[Fraction(1, 2)]], [Fraction(3, 4)])

        self.assertEqual(matriz, [[Fraction(1, 2), Fraction(3, 4)]])

    def test_no_comparte_las_filas_recibidas(self):
        coeficientes = [[1, 2]]
        matriz = construir_matriz_aumentada(coeficientes, [3])

        matriz[0][0] = 99

        self.assertEqual(coeficientes, [[1, 2]])

    def test_sin_ecuaciones(self):
        with self.assertRaises(ValueError):
            construir_matriz_aumentada([], [])

    def test_faltan_terminos_independientes(self):
        with self.assertRaises(ValueError):
            construir_matriz_aumentada([[1, 2], [3, 4]], [1])

    def test_ecuacion_sin_variables(self):
        with self.assertRaises(ValueError):
            construir_matriz_aumentada([[]], [1])


class PruebasEquivalenciaDeIngresos(unittest.TestCase):
    """El ingreso textual y el manual deben producir la misma matriz."""

    def test_sistema_de_tres_variables(self):
        directo = parsear_sistema("x1 - 3x2 - 5x3 = 0; x2 + x3 = 3")
        manual = construir_matriz_aumentada([[1, -3, -5], [0, 1, 1]], [0, 3])

        self.assertEqual(directo, manual)

    def test_sistema_con_fracciones(self):
        directo = parsear_sistema("1/2x1 + 3/4x2 = 2")
        manual = construir_matriz_aumentada([[Fraction(1, 2), Fraction(3, 4)]], [2])

        self.assertEqual(directo, manual)

    def test_sistema_con_decimales(self):
        directo = parsear_sistema("0.5x1 + 1.25x2 = 3")
        manual = construir_matriz_aumentada(
            [[Fraction(1, 2), Fraction(5, 4)]], [3]
        )

        self.assertEqual(directo, manual)


if __name__ == "__main__":
    unittest.main()

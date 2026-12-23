"""Registro central de herramientas: áreas, categorías, herramientas y sus relaciones.

Es la única fuente de verdad de la navegación, el buscador, el inicio, los
breadcrumbs y las herramientas relacionadas. No usa base de datos: son
estructuras inmutables que se declaran una sola vez por herramienta.
"""

from dataclasses import dataclass
from re import split
from typing import Literal
from unicodedata import category, normalize

from django.urls import reverse


Estado = Literal["disponible", "proximamente"]
PALABRAS_VACIAS = ("de", "a", "al", "el", "la", "los", "las", "un", "una",
                   "calcular", "hallar", "metodo", "pasar")
# Espacios Unicode explícitos: Python y JS no asignan exactamente lo mismo a \s.
SEPARADOR_TERMINOS = r"[\t-\r\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+"


@dataclass(frozen=True)
class Area:
    id: str
    nombre: str
    descripcion: str = ""
    # Notación breve que identifica el área en canales y explorador.
    chip: str = ""

    @property
    def ruta(self) -> str:
        return reverse("calculadora:area", kwargs={"area": self.id})

    @property
    def ancla(self) -> str:
        return self.ruta

    @property
    def disponible(self) -> bool:
        return any(categoria.disponible for categoria in CATEGORIAS if categoria.area == self)


@dataclass(frozen=True)
class Categoria:
    id: str
    nombre: str
    area: Area
    descripcion: str = ""
    chip: str = ""

    @property
    def ancla(self) -> str:
        return f"{self.area.ruta}#{self.id}"

    @property
    def disponible(self) -> bool:
        return any(herramienta.disponible for herramienta in herramientas_de(self))


@dataclass(frozen=True)
class Herramienta:
    id: str
    nombre: str
    categoria: Categoria
    descripcion: str
    estado: Estado = "proximamente"
    route_name: str | None = None
    ruta_kwargs: tuple[tuple[str, str], ...] = ()
    palabras_clave: tuple[str, ...] = ()
    relacionadas: tuple[str, ...] = ()
    # Frase corta en imperativo para sugerirla desde otra herramienta.
    invitacion: str = ""
    # Dos cosas concretas que permite hacer, para el panel destacado de su área.
    puntos: tuple[str, ...] = ()
    # Un dato breve y cierto que invita a experimentar («Para curiosos»).
    curiosidad: str = ""

    @property
    def disponible(self) -> bool:
        return self.estado == "disponible"

    @property
    def ruta(self) -> str | None:
        if not self.route_name:
            return None
        return reverse(self.route_name, kwargs=dict(self.ruta_kwargs))

    @property
    def area(self) -> Area:
        return self.categoria.area

    @property
    def indice(self) -> str:
        """Texto normalizado que consultan el buscador en Python y el filtro en JS."""
        partes = (
            self.nombre,
            *self.palabras_clave,
            self.categoria.nombre,
            self.area.nombre,
            self.descripcion,
        )
        return normalizar(" ".join(partes))


@dataclass(frozen=True)
class Miga:
    nombre: str
    url: str | None = None
    actual: bool = False


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos y con espacios simples: «Clasificación» ≈ «clasificacion»."""
    sin_acentos = "".join(
        caracter for caracter in normalize("NFD", texto) if not category(caracter).startswith("M")
    )
    return " ".join(t for t in split(SEPARADOR_TERMINOS, sin_acentos.lower()) if t)


def terminos_de(texto: str) -> tuple[str, ...]:
    return tuple(t for t in normalizar(texto).split() if t not in PALABRAS_VACIAS)


def datos_buscador() -> dict:
    """Índice, prioridad y palabras vacías del único catálogo, publicados con json_script."""
    return {
        "palabras_vacias": PALABRAS_VACIAS,
        "separador": SEPARADOR_TERMINOS,
        "herramientas": [
            {"id": h.id, "indice": h.indice, "nombre": normalizar(h.nombre),
             "claves": sorted({normalizar(clave) for clave in h.palabras_clave}),
             "disponible": h.disponible}
            for h in HERRAMIENTAS
        ],
    }


ALGEBRA_LINEAL = Area(
    "algebra-lineal", "Álgebra lineal",
    "Vectores, matrices, sistemas de ecuaciones y sus aplicaciones.", "Ax = b",
)
SISTEMAS_NUMERICOS = Area(
    "sistemas-numericos", "Sistemas numéricos",
    "Representación de números en distintas bases y en numeración romana.", "1011₂",
)
CALCULO = Area("calculo", "Cálculo", "Límites, derivadas e integrales.", "∫")
CONJUNTOS = Area("conjuntos", "Conjuntos", "Definición de conjuntos, sus operaciones y su cardinalidad.", "A ∩ B")
METODOS_NUMERICOS = Area("metodos-numericos", "Métodos numéricos", "Aproximación de raíces de funciones y soluciones de sistemas lineales.", "f(c) ≈ 0")
ESTADISTICA = Area("estadistica", "Estadística", "Descripción e interpretación de datos.", "x̄")
ECUACIONES_DIFERENCIALES = Area("ecuaciones-diferenciales", "Ecuaciones diferenciales", "Ecuaciones que relacionan funciones con sus derivadas.", "y′")
ANALISIS_VECTORIAL = Area("analisis-vectorial", "Análisis vectorial", "Campos vectoriales y operadores diferenciales.", "∇")

AREAS = (
    ALGEBRA_LINEAL, SISTEMAS_NUMERICOS, METODOS_NUMERICOS, CONJUNTOS,
    CALCULO, ESTADISTICA, ECUACIONES_DIFERENCIALES, ANALISIS_VECTORIAL,
)
# Orden de la portada y de la cabecera gráfica. Las demás áreas se agrupan en «Otros».
AREAS_PRINCIPALES = (ALGEBRA_LINEAL, METODOS_NUMERICOS)

MATRICES = Categoria(
    "matrices", "Matrices", ALGEBRA_LINEAL,
    "Operaciones con matrices, vectores y escalares, sistemas lineales Ax = b, reducción por filas, la matriz inversa y determinantes.", "[ A ]",
)
VECTORES = Categoria(
    "vectores", "Vectores", ALGEBRA_LINEAL,
    "Independencia y dependencia lineal de conjuntos de vectores.", "v",
)
BASES_NUMERICAS = Categoria(
    "bases-numericas", "Bases numéricas", SISTEMAS_NUMERICOS,
    "Conversión entre binario, octal, decimal y hexadecimal.", "A₁₆",
)
# Aparte de las bases: la numeración romana no es un sistema posicional.
NUMERACION_ROMANA = Categoria(
    "numeracion-romana", "Numeración romana", SISTEMAS_NUMERICOS,
    "Conversión entre números arábigos y romanos.", "XII",
)
LIMITES = Categoria("limites", "Límites", CALCULO, "Límites de funciones.", "x → a")
DERIVADAS = Categoria("derivadas", "Derivadas", CALCULO, "Derivadas de funciones.", "f′(x)")
INTEGRALES = Categoria("integrales", "Integrales", CALCULO, "Primitivas e integrales propias.", "∫")
CONJUNTOS_FINITOS = Categoria("conjuntos-finitos", "Conjuntos e intervalos", CONJUNTOS,
                            "Operaciones, relaciones, diagramas de Venn, intervalos y cardinalidad.", "{ a, b }")
RAICES = Categoria("raices", "Raíces de ecuaciones", METODOS_NUMERICOS,
                   "Búsqueda de raíces en un intervalo (métodos cerrados) o desde puntos iniciales (métodos abiertos).", "[a, b]")
SISTEMAS_ITERATIVOS = Categoria(
    "sistemas-lineales", "Sistemas lineales", METODOS_NUMERICOS,
    "Aproximaciones sucesivas de la solución de Ax = b.", "Ax",
)
DATOS_FRECUENCIAS = Categoria("datos-frecuencias", "Datos y frecuencias", ESTADISTICA,
                              "De una lista de observaciones a su tabla y su gráfica.", "fᵢ")
EDO_ORDINARIAS = Categoria("metodos-edo", "Fundamentos y métodos", ECUACIONES_DIFERENCIALES,
                          "Métodos exactos y verificación de soluciones.", "dy/dx")
CATEGORIAS = (MATRICES, VECTORES, BASES_NUMERICAS, NUMERACION_ROMANA, RAICES, SISTEMAS_ITERATIVOS, CONJUNTOS_FINITOS,
              LIMITES, DERIVADAS, INTEGRALES, DATOS_FRECUENCIAS, EDO_ORDINARIAS)


GEOMETRIA_ANALITICA = Categoria("geometria-analitica", "Geometría y curvas", ANALISIS_VECTORIAL,
                                  "Productos de vectores, proyecciones y trayectorias paramétricas.", "R(t)")
DIFERENCIAL_VECTORIAL = Categoria("diferencial-vectorial", "Cálculo diferencial", ANALISIS_VECTORIAL,
                                   "Gradiente, derivada direccional y linealización.", "∇f")
INTEGRACION_VECTORIAL = Categoria("integracion-vectorial", "Integración y campos", ANALISIS_VECTORIAL,
                                 "Campos, trabajo, integrales múltiples y teoremas de circulación y flujo.", "∫")
CATEGORIAS += (GEOMETRIA_ANALITICA, DIFERENCIAL_VECTORIAL, INTEGRACION_VECTORIAL)


# Reducción por filas de [A | b]: método a elegir (o comparar los dos) y
# clasificación, columnas pivote y sistema resultante como bloques opcionales.
REDUCCION_FILAS = Herramienta(
    id="reduccion-filas",
    nombre="Reducción por filas",
    categoria=MATRICES,
    descripcion="Resuelve sistemas de ecuaciones con Gauss o Gauss-Jordan, desde el sistema escrito o una matriz aumentada.",
    estado="disponible",
    route_name="calculadora:reduccion-filas",
    palabras_clave=(
        "reducción", "reducción por filas", "sistema de ecuaciones", "sistemas de ecuaciones",
        "resolver sistema", "matriz aumentada", "gauss", "gauss-jordan", "gauss jordan",
        "eliminación gaussiana", "escalonar", "forma escalonada", "forma escalonada reducida",
        "sustitución regresiva", "procedimiento paso a paso", "clasificación",
        "tipo de solución", "consistente", "inconsistente", "solución única",
        "soluciones infinitas", "variables libres", "pivote", "pivotes", "columnas pivote",
        "variables pivote", "reducir", "matriz", "sistema lineal", "sistemas lineales", "ecuaciones lineales",
    ),
    relacionadas=("ecuaciones-matriciales",),
    invitacion="Parte de un sistema escrito o una matriz aumentada y sigue la reducción.",
    puntos=('Desde ecuaciones o desde la matriz aumentada', 'Pivotes, variables libres y tipo de solución'),
    curiosidad="Las operaciones elementales no cambian las soluciones: solo reescriben el sistema de una forma más fácil de leer.",
)

CONVERSION_BASES = Herramienta(
    id="conversion-bases",
    nombre="Conversión de bases",
    categoria=BASES_NUMERICAS,
    descripcion=(
        "Convierte un número entre binario, octal, decimal y hexadecimal, a una o varias "
        "bases a la vez, con el procedimiento de divisiones sucesivas o expansión posicional."
    ),
    estado="disponible",
    route_name="calculadora:conversion-bases",
    palabras_clave=(
        "binario", "decimal", "octal", "hexadecimal", "bases", "conversión",
        "sistemas numéricos", "conversión de bases", "base", "convertir",
    ),
    relacionadas=("conversion-romanos",),
    invitacion="Cambia un número entre binario, octal, decimal y hexadecimal.",
    puntos=('Varias bases de destino a la vez', 'Divisiones sucesivas o expansión posicional'),
    curiosidad="Cada dígito hexadecimal equivale a cuatro binarios: B₁₆ = 1011₂.",
)

CONVERSION_ROMANOS = Herramienta(
    id="conversion-romanos",
    nombre="Conversión de números romanos",
    categoria=NUMERACION_ROMANA,
    descripcion="Convierte entre números arábigos y romanos, del 1 al 3999, con la descomposición paso a paso.",
    estado="disponible",
    route_name="calculadora:conversion-romanos",
    palabras_clave=(
        "romano", "romanos", "números romanos", "numeración romana",
        "arábigo a romano", "romano a arábigo",
        # Solo para el buscador (no se muestran): quien escriba «decimal» también la encuentra.
        "decimal a romano", "romano a decimal", "convertir",
    ),
    relacionadas=("conversion-bases",),
    invitacion="Convierte entre números arábigos y romanos.",
    puntos=('En ambos sentidos, del 1 al 3999', 'Avisa cuando un romano no está bien formado'),
    curiosidad="La numeración romana no tiene símbolo para el cero; por eso la conversión empieza en 1.",
)

# Una sola herramienta de operaciones algebraicas: matrices, vectores y escalares en una
# expresión que usa solo los operandos que se escriben (A + B, 2u − v, AB, Ax, Aᵀ…).
# Absorbió a Expresiones matriciales (P26.6) y a Operaciones con vectores; sus palabras
# clave siguen llevando aquí. x₁u + x₂v = b halla los coeficientes de una combinación lineal.
OPERACIONES_MATRICES = Herramienta(
    id="operaciones-matrices", nombre="Operaciones", categoria=MATRICES,
    descripcion="Combina matrices, vectores y escalares en una expresión y obtén el resultado paso a paso.",
    estado="disponible", route_name="calculadora:operaciones-matrices",
    palabras_clave=("operaciones", "matriz", "matrices", "suma", "resta", "escalar", "traspuesta",
                    "transpuesta", "aᵀ", "a^t", "filas", "columnas", "rectangular", "fracciones",
                    "multiplicación de matrices", "producto de matrices", "matriz por matriz",
                    "ax", "matriz por vector", "fila por columna", "regla fila-vector",
                    "producto punto", "combinación lineal", "combinacion lineal", "coeficientes",
                    "expresión", "expresiones", "expresiones matriciales", "componer", "combinar", "paréntesis",
                    "multiplicación implícita", "igualdad", "2a", "ab", "au",
                    "matriz desconocida", "vector simbólico", "expresión lineal",
                    "multiplicar", "sumar", "restar", "transponer", "trasponer",
                    "vector", "vectores", "suma de vectores", "resta de vectores",
                    "multiplicación por escalar", "producto por escalar", "ecuación vectorial", "span",
                    "generado", "conjunto generado", "componentes", "rn"),
    relacionadas=("ecuaciones-matriciales", "matriz-inversa", "independencia-lineal"),
    invitacion="Combina matrices, vectores y escalares en una expresión.",
    puntos=('Suma, producto, escalares y traspuesta', 'Vectores y coeficientes de una combinación lineal'),
    curiosidad="El producto de matrices no es conmutativo: en general AB ≠ BA. Pruébalo con dos matrices 2 × 2.",
)

INDEPENDENCIA_LINEAL = Herramienta(
    id="independencia-lineal", nombre="Independencia lineal", categoria=VECTORES,
    descripcion="Determina si tus vectores son linealmente independientes. Si hay dependencia, encuentra y comprueba una relación entre ellos.",
    estado="disponible", route_name="calculadora:independencia-lineal",
    palabras_clave=("vectores", "dependencia lineal", "independencia lineal", "sistema homogéneo",
                    "rango", "pivotes", "variables libres"),
    relacionadas=("operaciones-matrices", "reduccion-filas"),
    invitacion="Ingresa las componentes de tus vectores y descubre qué relación hay entre ellos.",
    puntos=("Plantea un sistema homogéneo con los vectores como columnas",
            "Obtén una relación de dependencia con coeficientes exactos"),
    curiosidad="Si hay más vectores que componentes por vector, siempre queda una variable libre y el conjunto es dependiente.",
)


# Un sistema lineal escrito como Ax = b: A y b conocidos, x es la incógnita. Se reutilizan
# los motores de sistemas (Gauss, Gauss-Jordan, LU o Cramer) sobre [A | b].
ECUACIONES_MATRICIALES = Herramienta(
    id="ecuaciones-matriciales", nombre="Sistemas lineales (Ax = b)", categoria=MATRICES,
    descripcion="Si ya tienes A y b, encuentra x en Ax = b mediante reducción por filas, LU o Regla de Cramer.",
    estado="disponible", route_name="calculadora:ecuaciones-matriciales",
    palabras_clave=("ecuación matricial", "ecuaciones matriciales", "ax=b", "ax = b", "resolver ax=b",
                    "matriz aumentada", "sistema equivalente", "vector b", "incógnita x",
                    "combinación lineal", "conjunto generado", "solución única", "soluciones infinitas",
                    "inconsistente", "resolver sistema", "sistema de ecuaciones", "sistemas de ecuaciones",
                    "cramer", "regla de cramer",
                    "sistema lineal", "sistemas lineales", "ecuaciones lineales"),
    relacionadas=("reduccion-filas", "operaciones-matrices"),
    invitacion="Si ya tienes A y b, encuentra x en Ax = b.",
    puntos=('Reducción por filas, LU o Regla de Cramer', 'Detecta si no hay solución o hay infinitas'),
    curiosidad="Ax = b tiene solución exactamente cuando b es combinación lineal de las columnas de A.",
)

# Solo para matrices cuadradas. El método (Gauss-Jordan o la regla 2×2) se elige
# dentro; las palabras clave evitan «gauss» y «pivote», que llevan a Reducción por filas.
MATRIZ_INVERSA = Herramienta(
    id="matriz-inversa",
    nombre="Matriz inversa",
    categoria=MATRICES,
    descripcion="Calcula la inversa de una matriz cuadrada y muestra el procedimiento paso a paso.",
    estado="disponible",
    route_name="calculadora:matriz-inversa",
    palabras_clave=(
        "inversa", "matriz inversa", "inversa de una matriz", "a⁻¹", "a^-1", "invertible",
        "no invertible", "matriz singular", "matriz identidad", "identidad", "matriz cuadrada", "2x2", "2×2", "invertir",
    ),
    relacionadas=("operaciones-matrices", "ecuaciones-matriciales", "determinantes"),
    invitacion="Si necesitas invertir una matriz cuadrada, sigue el procedimiento.",
    puntos=('Gauss-Jordan sobre [A | I]', 'Regla directa para matrices 2 × 2'),
    curiosidad="Una matriz cuadrada es invertible exactamente cuando su determinante es distinto de cero.",
)

# Cinco métodos con el mismo det(A): fórmula 2×2, Sarrus (3×3), cofactores, LU y
# reducción. Comparte ad − bc con Matriz inversa y lleva A hasta ella cuando det(A) ≠ 0.
# Como Matriz inversa, evita «gauss», «pivote» y «reducción», que llevan a Reducción por filas.
DETERMINANTES = Herramienta(
    id="determinantes",
    nombre="Determinantes",
    categoria=MATRICES,
    descripcion="Calcula el determinante de una matriz cuadrada y muestra el procedimiento paso a paso.",
    estado="disponible",
    route_name="calculadora:determinantes",
    palabras_clave=(
        "determinante", "det", "det(a)", "cofactores", "cofactor", "menores", "laplace",
        "sarrus", "regla de sarrus", "lu", "factorización lu", "matriz triangular",
    ),
    relacionadas=("matriz-inversa", "reduccion-filas"),
    invitacion="Calcula det(A) y comprueba si una matriz cuadrada es invertible.",
    puntos=('Cinco métodos con el procedimiento completo', 'Relación con la inversa y los sistemas'),
    curiosidad="Si intercambias dos filas de A, el determinante cambia de signo.",
)

RELACIONES_CONJUNTOS = Herramienta(
    id="relaciones-conjuntos", nombre="Operaciones con conjuntos", categoria=CONJUNTOS_FINITOS,
    descripcion="Define conjuntos, combínalos y compruébalo en un diagrama de Venn o en la recta real.",
    estado="disponible", route_name="calculadora:relaciones-conjuntos",
    palabras_clave=("unión", "intersección", "diferencia", "complemento", "pertenencia", "no pertenencia", "inclusión",
                    "subconjunto", "inclusión propia", "igualdad", "vacío", "anidados", "potencia", "producto cartesiano",
                    "pares ordenados", "intervalos", "recta real", "venn"),
    relacionadas=("cardinalidad-conjuntos",),
    invitacion="Define conjuntos y combínalos con ∪, ∩, ∖ y ∁.",
    puntos=("Diagrama de Venn con los elementos en su región", "Intervalos exactos en la recta real"),
    curiosidad="{1, {1}} tiene dos elementos: un conjunto puede ser elemento de otro sin que sus elementos se mezclen.",
)

CARDINALIDAD_CONJUNTOS = Herramienta(
    id="cardinalidad-conjuntos", nombre="Cardinalidad e inclusión-exclusión", categoria=CONJUNTOS_FINITOS,
    descripcion="Cuenta elementos por regiones de Venn y descubre por qué funciona la inclusión-exclusión.",
    estado="disponible", route_name="calculadora:cardinalidades-conjuntos",
    palabras_clave=("cardinalidad", "inclusión-exclusión", "inclusión y exclusión", "contar", "regiones", "venn",
                    "problemas de conteo", "encuestas"),
    relacionadas=("relaciones-conjuntos",),
    invitacion="Cuenta cuántos hay en A ∪ B sin contar dos veces.",
    puntos=("Datos por regiones o por intersecciones", "Cada región contada exactamente una vez"),
    curiosidad="En |A ∪ B ∪ C| la región común se suma tres veces, se resta tres y se suma una más: cuenta exactamente una vez.",
)

# Bisección y Regla falsa son una sola herramienta, como Métodos abiertos: comparten
# función, intervalo, gráfica y zona de estudio; el método se elige dentro y cada uno
# conserva su ruta (la de Bisección es la de la herramienta) y su criterio de parada.
METODOS_CERRADOS = Herramienta(
    id="metodos-cerrados", nombre="Métodos cerrados", categoria=RAICES,
    descripcion="Aproxima una raíz dentro de un intervalo con cambio de signo: punto medio con Bisección o recta secante con Regla falsa.",
    estado="disponible", route_name="calculadora:biseccion",
    palabras_clave=("métodos cerrados", "método cerrado", "bisección", "biseccion", "punto medio", "bolzano",
                    "regla falsa", "falsa posición", "regula falsi", "interpolación lineal", "intervalo",
                    "raíz", "raíces", "función", "gráfica", "error absoluto"),
    relacionadas=("metodos-abiertos",),
    invitacion="Elige Bisección o Regla falsa y sigue cómo se reduce el intervalo.",
    puntos=("Bisección: punto medio, hasta que el intervalo mida menos que la precisión",
            "Regla falsa: corte de la recta secante, con error absoluto confirmado"),
    curiosidad="Cada iteración de bisección reduce el intervalo a la mitad: tras 10 pasos mide menos de una milésima del original.",
)

# Newton-Raphson y Secante son una sola herramienta: comparten función, gráfica y zona de estudio,
# y el método se elige dentro. Cada uno conserva su ruta (la de Newton es la de la herramienta).
METODOS_ABIERTOS = Herramienta(
    id="metodos-abiertos", nombre="Métodos abiertos", categoria=RAICES,
    descripcion="Aproxima una raíz desde uno o dos puntos iniciales, sin intervalo: tangentes con Newton-Raphson o rectas secantes.",
    estado="disponible", route_name="calculadora:newton-raphson",
    palabras_clave=("métodos abiertos", "método abierto", "newton", "raphson", "newton-raphson", "derivada", "tangente",
                    "secante", "método de la secante", "dos puntos", "punto inicial", "raíz", "raíces", "gráfica"),
    relacionadas=("metodos-cerrados",),
    invitacion="Elige Newton-Raphson o Secante y sigue cada aproximación en la gráfica.",
    puntos=("Newton-Raphson: tangente desde x₀ con derivada automática", "Secante: recta por x₀ y x₁, sin derivada"),
    curiosidad="La secante sustituye la derivada por la pendiente entre dos puntos: no necesita f′(x) y aun así suele converger casi tan rápido como Newton.",
)

METODOS_ITERATIVOS = Herramienta(
    id="metodos-iterativos", nombre="Métodos iterativos", categoria=SISTEMAS_ITERATIVOS,
    descripcion="Aproxima la solución de un sistema lineal cuadrado Ax = b con Jacobi o Gauss-Seidel.",
    estado="disponible", route_name="calculadora:metodos-iterativos",
    palabras_clave=("métodos iterativos", "método iterativo", "jacobi", "gauss-seidel", "gauss seidel",
                    "dominancia diagonal", "residuo", "aproximación"),
    invitacion="Resuelve con Jacobi o Gauss-Seidel y sigue las sustituciones de cada vuelta.",
    puntos=("Jacobi utiliza el vector de la iteración anterior",
            "Gauss-Seidel reutiliza las componentes recién calculadas"),
    curiosidad="En Gauss-Seidel, cambiar el orden de los despejes puede cambiar las aproximaciones de cada vuelta.",
)

TABLA_FRECUENCIAS = Herramienta(
    id="tabla-frecuencias", nombre="Tabla de frecuencias", categoria=DATOS_FRECUENCIAS,
    descripcion="Cuenta los valores de una variable y muestra su tabla, su gráfica de barras y tu interpretación.",
    estado="disponible", route_name="calculadora:tabla-frecuencias",
    palabras_clave=("encuesta", "csv", "gráfica de barras", "porcentaje", "nominal", "ordinal"),
    invitacion="Escribe unas respuestas o importa una columna y mira cómo se reparten.",
    puntos=("Escribe los datos o elige una columna de un CSV", "Interpreta el resultado y llévalo al PDF"),
    curiosidad="Un porcentaje sin su denominador dice poco: el 50 % puede ser una persona de dos o quinientas de mil.",
)
ECUACIONES_ORDINARIAS = Herramienta(
    id="ecuaciones-ordinarias", nombre="Ecuaciones ordinarias", categoria=EDO_ORDINARIAS,
    descripcion="Clasifica, comprueba y resuelve ecuaciones polinómicas de primer y segundo orden.",
    estado="disponible", route_name="calculadora:ecuaciones-ordinarias",
    palabras_clave=("edo", "diferencial", "factor integrante", "separación de variables", "exacta", "característico",
                    "condición inicial", "campo de pendientes"),
    invitacion="Escribe una ecuación y sigue el método hasta la solución.",
    puntos=("Soluciones exactas y condiciones iniciales", "Campo de pendientes y procedimiento"),
    curiosidad="En un campo de pendientes, cada segmento representa la tangente de una solución que pasa por ese punto.",
)

HERRAMIENTAS = (
    OPERACIONES_MATRICES,
    ECUACIONES_MATRICIALES,
    REDUCCION_FILAS,
    MATRIZ_INVERSA,
    DETERMINANTES,
    INDEPENDENCIA_LINEAL,
    CONVERSION_BASES,
    CONVERSION_ROMANOS,
    METODOS_CERRADOS,
    METODOS_ABIERTOS,
    METODOS_ITERATIVOS,
    RELACIONES_CONJUNTOS,
    CARDINALIDAD_CONJUNTOS,
    Herramienta("limites-funciones", "Límites de funciones", LIMITES,
                "Estudia a qué valor se acerca una función por cada lado de un punto.",
                estado="disponible", route_name="calculadora:limites-funciones",
                palabras_clave=("límite", "tiende a", "lateral", "asíntota"),
                relacionadas=("derivadas-funciones",),
                invitacion="Compara los laterales y distingue el límite del valor en el punto.",
                puntos=("Compara acercamientos por la izquierda y por la derecha",
                        "Reconoce huecos, fronteras del dominio y polos"),
                curiosidad="Un hueco en una curva puede dejar definido su límite aunque la función no tenga allí un valor."),
    Herramienta("derivadas-funciones", "Derivadas de funciones", DERIVADAS,
                "Deriva una función y explora cómo cambia su pendiente cerca de un punto.",
                estado="disponible", route_name="calculadora:derivadas-funciones",
                palabras_clave=("derivar", "pendiente", "tangente", "regla de la cadena"),
                relacionadas=("limites-funciones",),
                invitacion="Observa cómo las pendientes de las secantes se acercan a la de la tangente.",
                puntos=("Aplica las reglas de potencia, producto, cociente y cadena",
                        "Calcula la tangente cuando hay pendiente bilateral finita"),
                curiosidad="En una esquina, cada lado puede acercarse a una pendiente diferente."),
    Herramienta("integrales-indefinidas", "Integrales indefinidas", INTEGRALES,
                "Obtén una primitiva elemental y compruébala por derivación.",
                estado="disponible", route_name="calculadora:integrales-indefinidas",
                palabras_clave=("integrar", "primitiva", "antiderivada"),
                relacionadas=("integrales-definidas", "derivadas-funciones"),
                invitacion="Comprueba cómo se reconstruye una función a partir de su derivada.",
                puntos=("Obtén primitivas por linealidad, tabla y sustituciones sencillas",
                        "Verifica la primitiva mediante su derivada"),
                curiosidad="Si el dominio tiene dos intervalos separados, cada uno admite su propia constante de integración."),
    Herramienta("integrales-definidas", "Integrales definidas", INTEGRALES,
                "Calcula una integral propia y estudia las contribuciones de cada signo.",
                estado="disponible", route_name="calculadora:integrales-definidas",
                palabras_clave=("integrar", "área firmada", "teorema fundamental"),
                relacionadas=("integrales-indefinidas",),
                invitacion="Invierte los extremos y compara la integral con el área geométrica.",
                puntos=("Evalúa F(b) − F(a) en un intervalo de continuidad",
                        "Distingue la integral firmada del área geométrica"),
                curiosidad="Una contribución positiva y otra negativa pueden cancelarse aunque ambas regiones ocupen espacio."),
    TABLA_FRECUENCIAS,
    ECUACIONES_ORDINARIAS,
)


HERRAMIENTAS_VECTORIALES = tuple(
    Herramienta(id_, nombre, categoria, descripcion, estado="disponible", route_name=f"calculadora:{id_}",
                palabras_clave=palabras, invitacion=invitacion, puntos=puntos, curiosidad=curiosidad)
    for id_, (nombre, categoria, descripcion, palabras, invitacion, curiosidad, puntos) in {
    "geometria-vectorial": (
        "Productos y proyección", GEOMETRIA_ANALITICA,
        "Calcula normas, producto punto, proyección y áreas con vectores de dos o tres componentes.",
        ("producto punto", "producto cruz", "proyección", "área", "norma"),
        "Escribe dos vectores y compara sus componentes en la dirección de referencia.",
        "La longitud de A proyectado sobre B no cambia si duplicas B.",
        ("Producto punto y componente escalar", "Normas y área orientada"),
    ),
    "curvas-vectoriales": (
        "Curvas paramétricas", GEOMETRIA_ANALITICA,
        "Estudia una trayectoria polinómica, su velocidad, aceleración, rapidez y longitud de arco.",
        ("trayectoria", "aceleración", "longitud de arco", "integral vectorial", "tangente unitaria"),
        "Escribe las componentes de la trayectoria y el tramo que quieres estudiar.",
        "Dos trayectorias pueden dibujar el mismo camino y recorrerlo a distintas velocidades.",
        ("Velocidad, aceleración y tangente", "Integral por componentes y longitud de arco"),
    ),
    "gradiente-direccional": (
        "Gradiente y derivada direccional", DIFERENCIAL_VECTORIAL,
        "Obtén el gradiente, la derivada direccional y la linealización de una función polinómica.",
        ("gradiente", "derivada parcial", "plano tangente", "hessiano", "punto de silla"),
        "Evalúa el cambio de una función en una dirección y construye su linealización.",
        "El gradiente de una función diferenciable apunta hacia el mayor crecimiento local cuando es distinto de cero.",
        ("Gradiente y plano tangente", "Criterio del Hessiano en puntos críticos del plano"),
    ),
    "integrales-cartesianas": (
        "Integrales múltiples cartesianas", INTEGRACION_VECTORIAL,
        "Integra un polinomio sobre un rectángulo o una caja con cotas constantes.",
        ("integral doble", "integral triple", "cartesiana", "volumen"),
        "Indica las cotas de cada eje y sigue la evaluación de las integrales iteradas.",
        "En regiones rectangulares, una función continua puede integrarse con cualquiera de los órdenes iterados.",
        ("Integrales dobles y triples", "Primitiva y evaluación en cada eje"),
    ),
    "campos-vectoriales": (
        "Campos vectoriales", INTEGRACION_VECTORIAL,
        "Calcula divergencia, rotacional y potencial para campos polinómicos en dos o tres dimensiones.",
        ("campo vectorial", "divergencia", "rotacional", "conservativo", "potencial", "jacobiano"),
        "Explora en el plano cómo cambia la dirección del campo y calcula sus operadores.",
        "Un campo de rotación puede tener divergencia cero y aun así producir circulación sobre una curva cerrada.",
        ("Divergencia y rotacional", "Potencial y mapa de direcciones"),
    ),
    "integral-linea": (
        "Integral de línea", INTEGRACION_VECTORIAL,
        "Calcula el trabajo de un campo polinómico a lo largo de una trayectoria paramétrica.",
        ("trabajo", "circulación", "integral de línea", "orientación"),
        "Escribe el campo y su trayectoria, y elige en qué sentido recorrerla.",
        "Si recorres la misma trayectoria en sentido contrario, el trabajo cambia de signo.",
        ("Producto punto a lo largo de la trayectoria", "Integral con cotas orientadas"),
    ),
    "teoremas-vectoriales": (
        "Circulación y flujo", INTEGRACION_VECTORIAL,
        "Comprueba Green en rectángulos y Gauss en cajas comparando la integral interior con la de la frontera.",
        ("teorema de Green", "teorema de Gauss", "divergencia", "flujo", "circulación", "frontera"),
        "Encuentra el aporte de cada lado o cara y compáralo con la integral interior.",
        "En la fórmula de Gauss, las contribuciones de dos regiones vecinas sobre su cara común se cancelan.",
        ("Green en rectángulos y Gauss en cajas", "Suma exacta de lados o caras"),
    ),
}.items()
)
HERRAMIENTAS += HERRAMIENTAS_VECTORIALES


_POR_ID = {herramienta.id: herramienta for herramienta in HERRAMIENTAS}
_ALIAS_RUTAS = {
    "calculadora:sistemas": REDUCCION_FILAS, "calculadora:secante": METODOS_ABIERTOS,
    "calculadora:regla-falsa": METODOS_CERRADOS, "calculadora:operaciones-vectores": OPERACIONES_MATRICES,
}


def herramienta_por_id(id_herramienta: str) -> Herramienta | None:
    return _POR_ID.get(id_herramienta)


def herramientas_de(categoria: Categoria) -> tuple[Herramienta, ...]:
    return tuple(h for h in HERRAMIENTAS if h.categoria == categoria)


def herramientas_disponibles() -> tuple[Herramienta, ...]:
    return tuple(h for h in HERRAMIENTAS if h.disponible)


def arbol() -> tuple[tuple[Area, tuple[tuple[Categoria, tuple[Herramienta, ...]], ...]], ...]:
    """Área → categorías → herramientas, en el orden declarado, incluidas las próximas."""
    return tuple(
        (
            area,
            tuple(
                (categoria, herramientas_de(categoria))
                for categoria in CATEGORIAS
                if categoria.area == area
            ),
        )
        for area in AREAS
    )


def relacionadas_disponibles(herramienta: Herramienta) -> tuple[Herramienta, ...]:
    """Las relaciones usan IDs; solo se presentan destinos ya disponibles."""
    return tuple(
        _POR_ID[id_relacionada]
        for id_relacionada in herramienta.relacionadas
        if _POR_ID[id_relacionada].disponible
    )


def buscar_herramientas(consulta: str, herramientas=HERRAMIENTAS) -> tuple[Herramienta, ...]:
    """Coincidencias reales por nombre, palabras clave, categoría o área.

    Todos los términos deben aparecer. Primero las disponibles y, entre ellas,
    las que coinciden por nombre y después por palabra clave completa; luego, el orden del registro.
    """
    terminos = terminos_de(consulta)
    if not terminos:
        return ()

    coincidencias = []
    for herramienta in herramientas:
        indice = herramienta.indice
        if not all(termino in indice for termino in terminos):
            continue
        nombre = normalizar(herramienta.nombre)
        aciertos_nombre = sum(termino in nombre for termino in terminos)
        # Desempate: una palabra clave completa («secante») pesa más que un fragmento de la descripción.
        claves = {normalizar(clave) for clave in herramienta.palabras_clave}
        aciertos_clave = sum(termino in claves for termino in terminos)
        coincidencias.append((not herramienta.disponible, -aciertos_nombre, -aciertos_clave, herramienta))

    coincidencias.sort(key=lambda entrada: entrada[:3])
    return tuple(entrada[-1] for entrada in coincidencias)


def herramienta_por_ruta(resolver_match) -> Herramienta | None:
    """Identifica la herramienta activa a partir de la ruta resuelta por Django."""
    if resolver_match is None:
        return None
    # Alias de ruta, nunca una segunda herramienta en el catálogo: los POST históricos de
    # /sistemas/ y /vectores/operaciones/, y los métodos que viven dentro de otra herramienta
    # (Secante en Métodos abiertos, Regla falsa en Métodos cerrados).
    if resolver_match.view_name in _ALIAS_RUTAS:
        return _ALIAS_RUTAS[resolver_match.view_name]
    for herramienta in HERRAMIENTAS:
        if herramienta.route_name != resolver_match.view_name:
            continue
        if all(resolver_match.kwargs.get(clave) == valor for clave, valor in herramienta.ruta_kwargs):
            return herramienta
    return None


def migas(herramienta: Herramienta | None) -> tuple[Miga, ...]:
    """Inicio › área › categoría › herramienta; los niveles previos son navegables."""
    if herramienta is None:
        return ()
    categoria = herramienta.categoria
    return (
        Miga("Inicio", reverse("calculadora:inicio")),
        Miga(categoria.area.nombre, categoria.area.ancla),
        Miga(categoria.nombre, categoria.ancla),
        Miga(herramienta.nombre, actual=True),
    )


def area_por_id(id_area: str) -> Area | None:
    return next((area for area in AREAS if area.id == id_area), None)


def hermanas(herramienta: Herramienta) -> tuple[tuple[Categoria, tuple[Herramienta, ...]], ...]:
    """Categorías del área de la herramienta, cada una con sus herramientas disponibles."""
    return tuple(
        (categoria, disponibles)
        for categoria in CATEGORIAS if categoria.area == herramienta.area
        if (disponibles := tuple(h for h in herramientas_de(categoria) if h.disponible))
    )

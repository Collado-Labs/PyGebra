# Escritura matemática y tolerancias

[Índice de documentación](README.md)

## Escritura en PyGebra

En los métodos de raíces, escribe una función de x o una igualdad como «ln(x) + sen(x) = 1.2». En una igualdad, PyGebra construye f(x) como el primer miembro menos el segundo. La vista previa y el procedimiento muestran la diferencia. Evaluación, derivación automática, gráfica y resolución usan el mismo árbol validado y conservan las restricciones de ambos miembros.

- Las potencias admiten «e^(1/x)», «e^(−x)», «e^(x/2)», «2^x», «eˣ», «x²», «x³» y «x⁴». El teclado matemático ofrece superíndices enteros y una tecla que deja el cursor dentro del exponente compuesto.
- «sen(x)», «cos(x)», «tan(x)», «ln(x)» y «√(x)» admiten expresiones compuestas como argumentos. Se conservan «sin(x)», «tanx», «log(x)» natural, «log10(x)», «exp(x)», «sqrt(x)» y «abs(x)». Los ángulos se miden en radianes.
- «2x», «3sen(x)», «x·ln(x)» y «x(e + 1)» son productos. Se reconocen «−», «–», «×», «·», «⋅», «∙», «÷», «∕» y «⁄». El punto de producto escrito como «x.e^(−x)» también se admite.
- La tecla de fracción deja el cursor en el numerador. Si había texto seleccionado, lo usa como numerador y coloca el cursor en el denominador. La tecla de raíz también puede envolver la selección. El campo conserva edición, selección y desplazamiento con las flechas del teclado físico.
- La vista previa usa MathML para mostrar exponentes, fracciones y radicales. El pegado enriquecido puede conservar superíndices del HTML y estructuras de MathML cuando el portapapeles las ofrece. El texto plano conserva caracteres Unicode que ya contiene. Si Word entrega una imagen, texto plano desprovisto de formato o una ecuación en un formato distinto, escribe la estructura con el teclado. «e(−x)» conserva el significado histórico de producto, que se muestra explícitamente, con la sugerencia de escribir «e^(−x)» para una potencia.
- En raíces, usa punto decimal en la función. Los nombres de funciones llevan paréntesis, con la abreviatura histórica «tanx». Escribe «1/(2x)» cuando «2x» sea todo el denominador. «1/2x» significa «(1/2)·x». El radical real cuadrado se escribe «√(…)».
- En Reducción por filas y en Jacobi/Gauss-Seidel se admite «(1/2)x₂», «(1)/(3)w», «−x₁», «X1», decimales con punto y fracciones en el segundo miembro. Las ecuaciones se separan por línea o por punto y coma; si una ocupa varias líneas, [sepáralas con punto y coma](funcionalidades.md#sistemas-de-ecuaciones). Los coeficientes se representan exactamente como racionales. Las columnas de la notación con letras se corresponden en orden con x, y, z, w. Los términos ausentes valen cero. Usa letras o índices en todo el sistema para evitar que «x» y «x₁» se confundan.
- Escribe los índices completos junto a la letra. «x12» y «x₁₂» representan la incógnita 12. «x 1», «x1 2» y «x₁ ₂» dan un error. Los espacios alrededor de los operadores, alrededor de la barra de una fracción y entre el coeficiente y la variable se admiten, como en «(1 / 2) x₁₂».

## Criterios de parada

El campo acepta «0.000001», «1e-6», «10^-6» y «10⁻⁶». «0.01%» y «0,01%» seleccionan el criterio porcentual y representan la proporción 0.0001. En el selector porcentual, una cantidad sin sufijo se lee en puntos porcentuales. Con el campo vacío, los métodos conservan su umbral predeterminado de 0.0001 en las unidades normalizadas. El límite histórico de 0.0001 se mantiene para el criterio absoluto de raíces. Los criterios relativos admiten umbrales positivos representables. La consola reconoce el sufijo «%» y conserva su secuencia de preguntas.

| Método | Criterio absoluto predeterminado | Criterio relativo |
| --- | --- | --- |
| Bisección | Longitud b − a del intervalo actualizado estrictamente menor que ε. La última aproximación c está en ese intervalo y su longitud acota la distancia a alguna raíz para una función continua con cambio de signo. | Cota «máx(\|c − a\|, \|b − c\|) / mín(\|a\|, \|b\|)» menor que ε. El intervalo final debe excluir cero. El numerador acota la distancia a una raíz del intervalo y el denominador es un límite inferior de su magnitud. |
| Regla Falsa | Cambio aproximado «\|xr actual − xr anterior\| ≤ ε», con confirmación por cambio de signo o un cero en un punto de prueba a distancia máxima ε. | Cambio aproximado «\|xr actual − xr anterior\| / \|xr actual\| ≤ ε». La confirmación usa un radio absoluto de hasta «ε · \|xr actual\|», limitado por el intervalo. La distancia al punto de prueba confirmado da una cota absoluta. |
| Newton-Raphson y Secante | «\|x siguiente − x actual\| ≤ ε» y «\|f(x siguiente)\| ≤ ε», con verificación de continuidad y los controles propios de cada método. | Cambio aproximado «\|x siguiente − x actual\| / \|x siguiente\| ≤ ε». El residuo conserva el umbral absoluto 0.0001. |
| Jacobi y Gauss-Seidel | Cambio máximo «‖x⁽ᵏ⁾ − x⁽ᵏ⁻¹⁾‖∞ < ε» y residuo «‖b − Ax⁽ᵏ⁾‖∞ < ε». | «‖x⁽ᵏ⁾ − x⁽ᵏ⁻¹⁾‖∞ / ‖x⁽ᵏ⁾‖∞ < ε». El residuo conserva el umbral absoluto 0.0001 y tiene su propio eje en la gráfica. |

En modo porcentual se multiplica la medida relativa y su umbral por 100 para mostrarlos con «%». La comparación interna usa proporciones. El cambio entre pasos mide cuánto se movió la aproximación. El residuo mide el incumplimiento de la ecuación. Una cota de distancia certificada requiere información adicional, como un intervalo continuo con cambio de signo. Los métodos abiertos no certifican esa distancia. La demostración de la cota de Bisección se recoge en [Numerical Methods and Analysis with Python](https://lemesurierb.people.charleston.edu/numerical-methods-and-analysis-python.pdf).

La medida relativa queda indefinida sin una aproximación previa cuando la fórmula la necesita, cuando la escala es cero o subnormal (menor en magnitud que el menor float normal), o cuando el cociente supera el rango de máquina. Una escala pequeña pero normal puede usarse. Una raíz calculada en cero se informa sin declarar cumplido el criterio relativo. El estado «exacta» exige un cero verificado con escala válida. En los abiertos, un cero de máquina sin respaldo se informa como «cero_no_verificado». Se conservan las comprobaciones del dominio, denominadores del algoritmo, continuidad, polos, ciclos y estancamiento.

La tolerancia 10⁻⁶ y la precisión visible son ajustes distintos. Las aproximaciones usan doble precisión, con unas 15–17 cifras significativas en valores bien escalados. Las conversiones de las tolerancias usan racionales exactos antes de pasar al tipo del algoritmo. El residuo iterativo usa los coeficientes exactos y los vectores realmente calculados. Los redondeos de tabla o gráfica jamás se realimentan al cálculo. Un problema mal condicionado puede perder cifras significativas aunque la aritmética interna conserve todas sus cifras de máquina.

## Inspección de la guía académica

Se inspeccionó el texto de los 64 enunciados, sus 10 objetos OMML (10 fracciones, 3 radicales y 2 potencias estructuradas, con elementos anidados) y el formato de superíndice de los fragmentos de Word. Esta revisión identifica formatos y selecciona regresiones. La resolución integral, el proyecto y el PDF corresponden a una etapa posterior.

| Ejercicios | Hallazgos y uso |
| --- | --- |
| 1–11 y 12–19 | Sistemas de cuatro o cinco incógnitas. Combinan x, y, z, w, índices escritos en la línea y subíndices Unicode. Hay coeficientes de unidad y cero implícitos, fracciones OMML, fracciones agrupadas y decimales con punto. El 12 exige cálculo exacto o al menos ocho cifras significativas. Se usan datos de los ejercicios 12, 15, 16, 17, 18 y 19 para verificar la lectura, sin cambiar el criterio de clasificación de los sistemas. |
| 20–29, 50–64 | Matrices por filas con corchetes, matrices rectangulares en listas anidadas y vectores con paréntesis. Los problemas 50–54 ya entregan ecuaciones de sistemas rectangulares, aunque la consigna también pide formularlos. Estos bloques se inventariaron como formatos. |
| 30–39 | Polinomios con superíndices, eˣ, productos y funciones compuestas. Los exponentes de 36 y 38 son superíndices de formato en Word. Los enunciados no asignan método individual. La orientación general pide elegirlo. El 32 pide zona positiva y deja la elección de los extremos. El 39 excluye explícitamente x = 0. |
| 40–44 | Ecuaciones con segundo miembro no nulo, incluido x/2 en el 44. Se verifican 40, 42, 43 y 44 por HTTP, cada uno con el método pertinente. El 41 y el 43 usan superíndices de formato en Word. |
| 45–49 | El 45 concatena dos formas equivalentes en una línea. Se usa una igualdad a la vez, con x > 0 y x ≠ 1. El 46 muestra un radical OMML sin segundo miembro y después aparece una copia auxiliar con «= 0». La intención requiere confirmación. Su dominio es x ≤ 0 o x > 3. El 47 tiene «= 2» en el enunciado y «= 0» en la copia auxiliar. Se verifica la interpretación del enunciado con «= 2», sin resolver la discrepancia editorial. Su dominio excluye x = 0, los ceros de tan(x) y sus polos. El 48 requiere x > −1 y x ≠ 2. El 49 muestra un radical OMML sin segundo miembro y su dominio es x ≤ −4 o x > 1. |

## Datos para el cuaderno y el PDF

El esquema 3 añade evidencia de existencia y cotas certificadas. Consulta el [contrato para el cuaderno y el PDF](fiabilidad-raices.md#datos-para-el-cuaderno-y-el-futuro-exportador).

- En raíces, «datos_raices» conserva «funcion», «clave», «metodo», «resultado» y el encuadre gráfico inicial. Añade «funcion_original», «funcion_normalizada», «miembros» (dos expresiones normalizadas o nulo), «tolerancia_original» y la presentación MathML generada. El resultado conserva «precision» (Bisección) o «tolerancia» con el valor normalizado, «criterio», «valor_criterio», las iteraciones, los puntos o el intervalo inicial, el residuo, el estado y el motivo. Newton y Secante incluyen «tolerancia_residuo» y Regla Falsa conserva los datos de verificación por signos. Los puntos y trazos de la iteración se derivan de los registros existentes. Las 801 muestras se obtienen de la ruta de gráfica con la misma función y el encuadre conservado.
- El [contrato de Jacobi y Gauss-Seidel](sistemas-iterativos.md#contrato-para-el-cuaderno-y-el-pdf) recoge el esquema 2 de «iterativos» y «datos_iterativos», los campos de clasificación exacta y la lectura de cálculos históricos. Para presentar una resolución porcentual, usa «criterio» con «tolerancia_original» o muestra la proporción en la escala indicada.

## Capturas en WebView2

[Ejercicio 43 y teclado matemático](capturas/entrada-matematica/webview2-entrada.jpg) · [Cota porcentual y precisión visible](capturas/entrada-matematica/webview2-biseccion.jpg) · [Jacobi con gráfica y tabla porcentuales, tema oscuro](capturas/entrada-matematica/webview2-iterativos.jpg)

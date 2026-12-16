# Ecuaciones diferenciales ordinarias

En **Otros → Ecuaciones diferenciales → Ecuaciones ordinarias**, escribe la igualdad completa y elige un método. La condición inicial usa `x₀; y₀` para primer orden y `x₀; y₀; y′₀` para segundo orden. El campo **Candidata y(x)** se usa con **Comprobar candidata**. Los ejemplos rellenan el formulario y permiten cambiar los datos antes de resolver.

## Alcance

Puedes escribir `y`, `y′` e `y″` con el argumento `x` explícito, como en `y′(x) = 2y(x)`. Esto equivale a `y′ = 2*y`. La forma `dy/dx` se escribe sin argumento adicional. Si quieres multiplicar por un grupo, usa `*`, por ejemplo `y′ = y*(x+1)`. Una expresión como `y(x+1)` evalúa la función en otro punto y queda fuera del alcance. Para indicar `y(0) = 2`, escribe `0; 2` en **Condición inicial**. En **Candidata y(x)** introduce solo el polinomio de x, por ejemplo `x(x+1)`.

| Método | Entrada y resultado | Condiciones |
| --- | --- | --- |
| Clasificación y comprobación | Igualdad polinómica en `x`, `y`, `y′`, `y″`. Comprueba una candidata polinómica por sustitución y compara sus valores iniciales de forma exacta. | Se determina el orden tras simplificar. El residuo debe anularse como polinomio, no solo en puntos. |
| Integración directa y factor integrante | `y′ + p(x)y = q(x)` con coeficiente principal constante distinto de cero, después de normalizar. `p` y `q` son polinomios racionales. | Calcula una primitiva para `p = 0`. Si `p` es constante, encuentra una particular polinómica por coeficientes. Para `p` variable y `q` distinto de cero conserva la cuadratura exacta y su integrando. |
| Separación | `y′ = p(x)yⁿ`, con `n ≥ 2` entero. | Conserva el equilibrio `y = 0`. Para una condición no nula se elige la rama real y la componente conexa del dominio. Cuando el denominador queda lineal, se indica el intervalo maximal de la rama inicial. |
| Ecuaciones exactas | `M(x,y) + N(x,y)y′ = 0` para `M` y `N` polinómicos con `Mᵧ = Nₓ`. | La familia implícita se interpreta donde `N ≠ 0`. En un punto inicial singular se indica si ninguna pendiente finita puede satisfacer la igualdad o si el método carece de información suficiente. |
| Polinomio característico | Ecuación homogénea lineal de segundo orden con coeficientes constantes. Raíces reales distintas, dobles y pares conjugados. | Con una condición inicial se usan el valor y la derivada en una misma abscisa. Las raíces irracionales se conservan con radicales. |

`y'`, `y''`, `y′`, `y″` y `dy/dx` se aceptan. En los polinomios se admiten fracciones como `1/3`, potencias como `x^2`, productos como `2x` o `x*y` y decimales. El grado total de entrada es como máximo 12. Las potencias llevan exponentes enteros no negativos. Escribe `*` entre variables. Un divisor con variables se rechaza aunque su simplificación aparente sea constante. La entrada `x/x`, por ejemplo, excluye `x = 0`. Una división entre cero es un error de entrada y el presupuesto de álgebra exacta tiene un mensaje propio.

El campo de pendientes muestra la inclinación de las soluciones de `M + Ny′ = 0` donde `N ≠ 0`. Al introducir una condición inicial se superpone la curva particular explícita cuando se puede muestrear con seguridad. Los datos del plano incluyen una tabla legible con teclado. La cuadratura se conserva como solución exacta y el gráfico muestra el campo cuando falta una curva explícita. Las aproximaciones de la tabla y de la gráfica no se usan para decidir el resultado simbólico.

El cuaderno archiva entradas, restricciones, resultado, pasos y muestras. Se reabre con los datos almacenados. En PDF, **Completo** incluye los pasos y, si se solicita, la gráfica y la tabla archivadas. **Esencial** incluye el desarrollo breve y las condiciones. **Respuestas** incluye el enunciado, el valor final y sus restricciones.

Las resoluciones del esquema 1 se identifican al reabrirlas. Esa revisión podía leer `2y(x)` como `2*x*y`. Desde el esquema 2, calcular la misma entrada crea una resolución independiente y conserva la anterior con sus referencias.

## Referencia y decisiones de adaptación

La referencia funcional y visual fue [ChocoLab de Julio Sevilla](https://github.com/juliosevillag04/chocolab-prueba1/tree/f0ae18e72db23837dd9bd34d3c11e1f30c071c2e). El repositorio publicado tiene una sola rama `main` y no declara una licencia. Se escribió una implementación propia sobre el lector acotado, las fracciones exactas, el cuaderno, Typst y Plotly local de PyGebra.

| Referencia de ChocoLab | Decisión |
| --- | --- |
| Fundamentos, clasificación y comprobación por sustitución. Lector con primas, fracciones de derivadas, variables `x/t` y `y/u` y condiciones en la línea. | Se conserva el recorrido didáctico. Se acota la sintaxis a `x`, `y` y órdenes uno y dos con una condición inicial en campo separado. |
| Integración directa, separación, factor integrante, exactas, factores especiales, Bernoulli y sustituciones. Soluciones implícitas o explícitas, con restricciones. | Se adaptaron primero los casos polinómicos con comprobación de hipótesis. Quedan pendientes los factores especiales, Bernoulli general, sustituciones homogéneas o afines, separación general y Clairaut/Lagrange. |
| Coeficientes constantes, variación de parámetros, coeficientes indeterminados, Cauchy–Euler, reducción de orden, anulador y orden superior. | Se incorporó el caso homogéneo de segundo orden. Los casos forzados y el orden superior requieren ampliar el motor y su banco. |
| Modelos físico-matemáticos y análisis cualitativo. Cuadratura o muestreo para apoyar la presentación. | Los modelos, la comparación cualitativa y los solvers numéricos quedan fuera de esta entrega. |
| MathML y campo con selección de método; evaluación simbólica en un proceso con límite de tiempo. | La hoja de trabajo usa la estructura común de los cinco estilos. El álgebra racional usa límites de operaciones, monomios, grado y coeficientes. La selección de una condición inicial vuelve a calcular con el mismo formulario y la gráfica permite acercar o restablecer la vista. |

El [banco independiente](../tests/referencias/edo.json) se fijó antes del motor. Incluye la derivación o el argumento de referencia para cada caso. Las pruebas comprueban también muestras, hipótesis, cuaderno y PDF real en los tres niveles.

## Probar con un cuaderno aislado

Desde el worktree de esta rama, en Bash:

```bash
pygebra_pruebas_edo=$(mktemp -d)
ALGEBRA_RESOLUCIONES="$pygebra_pruebas_edo/cuaderno.sqlite3" \
    uv run --locked python manage.py runserver 127.0.0.1:8177
```

Para las pruebas con PDF, instala el compilador fijado con `uv run --locked python scripts/obtener_typst.py` y ejecuta `PYGEBRA_REQUIERE_TYPST=1 uv run --locked python -m unittest tests.test_ecuaciones_diferenciales`.

## Evidencia en navegador

La secuencia parte de **Otros** en Estudio, abre la herramienta, usa el ejemplo de separación y recorre el resultado y el cuaderno. Las capturas muestran la misma resolución en los estilos Estudio, Minimalista, ChocoLab, BelugaCalc y HeyAlgb.

- [Recorrido grabado en Estudio](capturas/ecuaciones-diferenciales/recorrido.webp)
- [Cinco estilos en tema claro y oscuro](capturas/ecuaciones-diferenciales/estilos.webp)

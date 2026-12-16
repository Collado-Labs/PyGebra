# Visualizaciones didácticas

Contenido: [Qué tiene que hacer](#qué-tiene-que-hacer) · [Lo que PyGebra ya resolvió](#lo-que-pygebra-ya-resolvió) · [Prueba de la decoración](#prueba-de-la-decoración) · [Áreas nuevas: preguntas para empezar](#áreas-nuevas-preguntas-para-empezar)

## Qué tiene que hacer

Una gráfica o un diagrama en PyGebra es un **instrumento para razonar**, no una ilustración del resultado. Debe:

1. **Mostrar la idea que el procedimiento explica con palabras.** En Bisección no basta dibujar la curva: hay que ver el intervalo antes del recorte, la mitad que se conserva y por qué (los signos).
2. **Usar los datos ya calculados.** La gráfica, la tabla y la explicación leen el mismo JSON del servidor. Recorrer los pasos no recalcula ni pide muestras, y lo que se ve coincide con lo que se archiva y se exporta.
3. **Dejar actuar al estudiante.** Explorar antes de resolver, elegir puntos sobre la curva, arrastrar, acercar y comparar intentos. La herramienta invita a formular hipótesis.
4. **Ser honesta.** `=` solo si la cifra mostrada es la almacenada; si no, `≈`. Una raíz se presenta con su garantía (`docs/fiabilidad-raices.md`) y nada sugiere unicidad o convergencia que no se haya demostrado.

## Lo que PyGebra ya resolvió

Antes de inventar, mira y reutiliza estas piezas (`docs/newton-raphson.md`, «Zona de estudio compartida»):

- **Zona de estudio:** el veredicto arriba, con un tono proporcional (verde, ámbar o neutro, nunca «error de la aplicación»). Debajo, la gráfica y la explicación del paso activo lado a lado, y la tabla sincronizada.
- **Reproductor de pasos discretos** (Reiniciar, Anterior, Reproducir/Pausa, Siguiente, velocidades). No hay interpolación animada: cada paso es un estado legible, también con movimiento reducido. Durante la reproducción la explicación no se anuncia; en pausa vuelve a ser `aria-live`.
- **Manipulación directa, sí; animación automática, no.** Arrastrar un punto o un parámetro y ver la respuesta al instante es continuo porque lo conduce el estudiante, y es bienvenido. Lo que se evita es el movimiento que ocurre solo y no se puede detener. Toda manipulación tiene también un equivalente con teclado o un campo numérico.
- **Encuadres con intención:** Vista inicial, Enfocar intervalo, Enfocar tangente. La rueda acerca la gráfica solo si la página no se estaba desplazando.
- **Fórmula y sustitución** junto a la gráfica: la fórmula general, después con símbolos, después con números, la nueva aproximación destacada y la comprobación con «cumple» o «no cumple» escrito. Fracciones en HTML y CSS, con forma lineal para lectores de pantalla.
- **Historial de la sesión** para comparar intentos, sin afirmar que dos resultados parecidos sean la misma raíz.
- **Venn editable** (`docs/conjuntos.md`): el diagrama aparece solo cuando la expresión lo admite, se edita en el propio diagrama y no se duplica.
- **Alternativa textual:** la explicación del paso activo y la tabla son la versión accesible de la gráfica. Lo que solo se ve en la gráfica tiene que estar también escrito en ellas.
- **Estilo heredado:** las gráficas (Plotly local, bundle básico) releen los tokens al cambiar `data-theme` o `data-estilo`. Una gráfica nueva pertenece a los cinco estilos sin plantilla propia. Lo que se estudia lleva el color de la marca (`--color-brand`) y el resto (campo, ejes, referencias) queda en segundo plano; `--color-accent` es un gris neutro. El encuadre sigue a los datos: una escala igual en ambos ejes no debe dejar media gráfica vacía.

## Prueba de la decoración

Quita mentalmente la animación o el dibujo. ¿Pierde el estudiante comprensión, orientación o control? Si no pierde nada, es decoración. La decoración tiene su sitio en la habitación, los rincones y las portadas, nunca dentro de la hoja de trabajo.

Señales de que una visualización se volvió decorativa:

- Se anima algo que el estudiante no puede pausar ni recorrer.
- El color es la única forma de distinguir estados.
- La gráfica muestra el resultado, pero no el porqué.
- Necesita datos distintos de los que usa el procedimiento.
- Compite en tamaño o movimiento con la entrada y el resultado.

## Áreas nuevas: preguntas para empezar

Son preguntas, no diseños. La respuesta correcta depende del material del curso y de lo que pida el propietario.

**Derivadas (Cálculo).** ¿Qué idea debe *verse* y no solo calcularse? Puede ser la pendiente como límite de secantes, la relación entre f y f′, la recta tangente como mejor aproximación local u otra que pida el curso. ¿Qué controla el estudiante y qué ve cambiar? ¿Qué del trabajo de Newton-Raphson (tangente, encuadres, reproductor) se puede reutilizar? ¿Qué pasa en un punto sin derivada? La herramienta tiene que decirlo con honestidad.

**Límites e integrales.** ¿Un acercamiento por ambos lados con una tabla sincronizada? ¿Rectángulos que se refinan con un control discreto (n), en vez de una animación continua?

**Estadística.** ¿Se ven los datos antes que sus resúmenes? ¿Cómo se ve la diferencia entre medidas que reaccionan distinto a un valor atípico?

**Ecuaciones diferenciales.** ¿Un campo de pendientes donde el estudiante elige la condición inicial y aparece la solución que pasa por ella? ¿Un método numérico paso a paso con el mismo reproductor que los métodos de raíces?

**Análisis vectorial.** ¿Un campo donde se coloca una partícula o un pequeño molinete que gira con el rotacional? ¿Cómo se evita saturar la pantalla de flechas?

En cada caso, piensa también en el rincón de la habitación (`estudio.md`, «Extender la habitación»): el gesto del diorama y la gráfica pueden contar la misma idea a dos escalas.

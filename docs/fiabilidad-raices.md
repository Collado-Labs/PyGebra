# Fiabilidad de los métodos de raíces

Los métodos distinguen una aproximación numérica, la evidencia de existencia y una cota de distancia. Un cambio y un residuo pequeños pueden ocurrir cerca de un mínimo positivo. Newton y Secante muestran «Aproximación sin raíz certificada» cuando esos umbrales se cumplen y la existencia sigue abierta.

## Signos, dominio y cotas

Bisección y Regla Falsa reducen el intervalo usando signos certificados. La verificación usa el valor binario exacto de cada abscisa de máquina y el valor original de los literales.

- Para operaciones racionales y casos exactos de funciones admitidas se usa `Fraction`, con un presupuesto de 4.096 bits para numeradores y denominadores.
- Cuando se necesita una envolvente, se usa `Decimal` con redondeo hacia fuera a 40 cifras. Si un punto sigue indeterminado, se intenta a 100 cifras. Se afirma el signo únicamente si el intervalo lo implica. La ordenada se usa cuando ambos límites redondean al mismo float. El valor exacto cero o la envolvente [0,0] permiten certificar un cero.
- Para funciones monótonas se redondean los extremos hacia fuera. Seno y coseno usan un intervalo para π, una serie de Taylor con resto acotado y la desigualdad |f′|≤1. Para la tangente se exige excluir cero en la cota del coseno. La prueba de los extremos de π usa la identidad de Machin y el resto alternante de arctan. [Aritmética Decimal de Python](https://docs.python.org/3.13/library/decimal.html)
- Se permiten hasta cuatro niveles de subdivisión para verificar el dominio y la continuidad en un intervalo. La dependencia entre términos puede ensanchar una envolvente e impedir una prueba. «No pudimos certificar» expresa incertidumbre y permite al estudiante probar otra expresión o intervalo.
- Bisección usa la longitud del intervalo certificado como cota absoluta. Para una cota relativa, exige que el intervalo excluya cero y usa la menor magnitud de sus extremos como límite inferior del denominador. Regla Falsa evalúa el punto de prueba con el mismo verificador de signos. Su campo `cota` siempre es una distancia absoluta, incluso con cambio relativo o porcentual. Las cotas publicadas y su lectura decimal se redondean por exceso.
- La gráfica usa una ruta rápida en doble precisión. La cancelación intensa puede activar evaluación racional, con el mismo presupuesto. Cada curva de 801 muestras admite hasta 24 refinamientos decimales. Una evaluación inconclusa deja un hueco. La gráfica aporta indicios y la certificación del motor es la fuente de las garantías.

La cota corresponde a alguna raíz del tramo probado. En un problema con varias raíces, no describe la distancia a todas ellas. Los métodos abiertos pueden ofrecer evidencia de existencia en el último tramo. Sus criterios de parada carecen de una cota de distancia, salvo para un cero verificado. Si la aproximación es cero o subnormal, puede verificarse el cero aunque el criterio relativo quede indefinido.

## Umbrales de parada

Esta es la regla común de los cuatro métodos. `validar_tolerancia_raices` (`backend/metodos_cerrados.py`) y cada motor la aplican.

| Criterio | Tolerancia admitida | Qué se compara |
|---|---|---|
| Absoluto | Positiva y no mayor que 0.0001, que es la predeterminada. | La medida del método en unidades de x. |
| Relativo o porcentual | Cualquier proporción positiva; `2%` equivale a 0.02. | En Newton, Secante y Regla falsa, el cambio dividido por \|x\| de la nueva aproximación. En Bisección, una cota relativa que exige un intervalo sin cero. Si no se puede calcular, el estado es `criterio_indefinido`. |

Newton-Raphson y Secante exigen además un residuo |f(xₙ₊₁)| no mayor que la tolerancia en modo absoluto y no mayor que 0.0001 en los modos relativo y porcentual. Bisección y Regla falsa no tienen umbral de residuo: Bisección mide la longitud del intervalo certificado y Regla falsa confirma la cercanía con su punto de prueba.

Cumplir los umbrales detiene el método; no certifica una raíz. La certificación está en `evidencia_raiz` y `clasificacion`. Con f(x) = cos(x) + 1.00001, que no tiene raíces reales, Secante desde x₀ = 3 y x₁ = 3.2, con la tolerancia predeterminada, se detiene por `tolerancia` (`convergio` verdadero, residuo ≈ 1.1·10⁻⁵) y se clasifica como `aproximacion_sin_certificar`. Con x³ − x − 2 desde 1 y 2 y un 2 % relativo, la iteración 4 ya cumple el cambio relativo (0.0067), pero su residuo (0.0027) supera 0.0001: el método sigue y para en la 5.

## Potencias reales y derivadas

La vista MathML conserva el literal original. Una potencia de base negativa exige un exponente exactamente entero verificable. Se comprueban los exponentes compuestos sin decidir su integridad por redondeo y se usa la paridad exacta. En un intervalo con posible base negativa se requiere un exponente entero constante demostrable. Si la integridad no se puede decidir dentro del presupuesto, el método explica la limitación.

Newton usa la identidad √(v²ᵏ)=|v|ᵏ. Para k par usa vᵏ y para k impar mayor que uno obtiene una fórmula sin división por v. El caso √(x²)=|x| conserva la cúspide en cero. Se evalúa la función original antes de la derivada para respetar el dominio. El diagnóstico de Newton indica si la fórmula derivada no se pudo evaluar, que puede ser una limitación de las simplificaciones disponibles.

## Datos para el cuaderno y el futuro exportador

Las cuatro herramientas de raíces usan **esquema 4**, que hace coincidir la serie inicial mostrada con la archivada. El [cuaderno](resoluciones.md#huella-e-identidad-histórica) sigue usando el sobre JSON v1 y SQLite v3. Un cálculo de esquema 4 tiene una huella distinta de los esquemas anteriores, aunque la entrada coincida. Las consultas conservan los resultados, las iteraciones, las cotas, el MathML disponible y los datos originales.

| Campo, estado o clasificación | Interpretación desde el esquema 3 |
|---|---|
| `estado` y `convergio` | Motivo de parada y criterio operativo del método. En los abiertos, `tolerancia` expresa los umbrales y puede coexistir con existencia sin certificar. |
| `evidencia_raiz` | `cero_verificado`, `continuidad_y_signos` o `sin_certificar`. Un intervalo válido puede existir aunque todavía se incumpla la tolerancia. |
| `intervalo_certificado` | Tramo con evidencia de raíz, o `null`. Dos extremos iguales identifican un cero verificado. |
| `cota` | Distancia absoluta por exceso a una raíz certificada. `0` indica coincidencia con un cero verificado. `null` significa que no se ofrece cota de distancia. |
| `valor_criterio` | Medida seleccionada, en proporción en los modos relativo y porcentual. En Bisección relativa es una cota relativa cuando el intervalo lo permite. |
| `inicial.dominio` | Estado del intervalo cerrado, `continuo`, `fuera_dominio` o `incierto`. |
| `signo_incierto` | No se obtuvo una ordenada utilizable con signo certificado. Se conserva el último intervalo demostrado si existía. |
| `cero_no_verificado` | Un método abierto obtuvo cero numérico, pero no pudo verificar la igualdad real. |
| `aproximacion_sin_certificar` | Veredicto de método abierto sin evidencia de existencia. |

El exportador consume por separado `clasificacion`, `evidencia_raiz` y `cota` de
`resultado.resultado`. La entrada original está en `entrada` y en los campos de
presentación que conserve `resultado.datos_raices` (`funcion_original`,
`tolerancia_original` y MathML, cuando existan). Los cuatro adaptadores abren
los esquemas 1 a 4. El esquema 1 se lee con criterio absoluto y sin medida
relativa. Para 1 y 2, los veredictos y cotas se presentan como afirmaciones del
cálculo histórico. La certificación y sus campos tienen la semántica de la tabla
desde el esquema 3.

### Gráfica archivada

El campo `grafica` admite `null` o un objeto con `tipo: "funcion"`, el texto
normalizado en `funcion`, el encuadre horizontal `intervalo: [a, b]` y las
listas paralelas `x` e `y`. Cada `y[i]` es la ordenada de `x[i]`. Una
ordenada `null` deja un hueco, también cuando aparece entre dos puntos
evaluables. Las muestras aportan indicios. La certificación de existencia y las
cotas proceden del resultado del método.

| Esquema | Procedencia de la serie y el encuadre |
|---|---|
| 1 a 3 | Se guardaron muestras en el intervalo de entrada de los métodos cerrados o en el entorno de sus puntos de partida para los abiertos. Al mostrar la serie histórica se usa ese encuadre, incluso si la interfaz de la época abría otro. |
| 4 | El servidor muestrea una vez en el encuadre visible inicial. Los cerrados toman el intervalo de la primera fila y los abiertos los puntos de su primera construcción. Se añade un cuarto de margen a cada lado con una anchura mínima. Cuando faltan iteraciones se parte de los datos de entrada con margen. La serie contiene 801 muestras e incluye `clasificacion` y `evidencia` del propio muestreo. |

`contrato.grafica_archivada(doc)` devuelve la estructura archivada si sus ejes
son válidos, las listas tienen la misma longitud, las abscisas están ordenadas
y las ordenadas son finitas o nulas. Devuelve `None` cuando faltan muestras o
resultan ilegibles. En ese caso la interfaz avisa y permite consultar el
procedimiento. Una serie enteramente nula conserva su encuadre y se identifica
como una gráfica sin puntos evaluables.

Plotly usa esa serie en la reapertura. El intervalo horizontal se toma del archivo
y el eje vertical se ajusta a las trazas. El zoom, el desplazamiento, el enfoque
del paso y el recorrido son interacciones locales. «Vista inicial» recupera
el encuadre archivado. Los extremos editados en el formulario se aplican al
pulsar «Resolver», que crea un cálculo con el motor actual. Los puntos y las
construcciones del procedimiento se dibujan a partir de las iteraciones
archivadas. Un PDF puede omitir la gráfica cuando el helper devuelve `None` e
indicar que faltan muestras utilizables.

### Resumen de lectura

`registro.resumen_lectura(doc)` entrega la ficha del documento: el resumen guardado
o, si lo reconoce en los datos archivados, su presentación actual
([fichas del cuaderno](resoluciones.md#fichas-del-cuaderno)). Para Regla Falsa de esquemas 1 a 4 con resumen vacío, usa el `xr` finito
del resultado guardado cuando `convergio` es verdadero, y el `mensaje` de
parada guardado en los demás casos. El texto `x ≈ …` es una aproximación de
lectura redondeada a diez cifras significativas. `xr` conserva toda su precisión
y la evidencia permanece en sus propios campos. El cuaderno, las referencias de
proyectos y el aviso de reapertura comparten ese resumen de lectura. El PDF
puede llamar al mismo helper sin modificar el documento.

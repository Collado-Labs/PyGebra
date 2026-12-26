# Exportar a PDF

[Índice de documentación](README.md) · [Portada](../README.md)

PyGebra compone un PDF con lo que ya está guardado en el
[cuaderno de resoluciones](resoluciones.md): un proyecto entero (con el orden y la
selección de su borrador), varias resoluciones marcadas o una sola. **No vuelve a
calcular nada**: usa la entrada, el resultado, los pasos y las muestras de gráfica que
cada herramienta guardó. Funciona sin Internet; el compilador y las fuentes viajan con
la aplicación.

## Exportar

Se llega a **Exportar PDF** desde cuatro sitios:

- el borrador de un proyecto («Exportar PDF…», junto a su índice: el PDF usa exactamente
  ese índice);
- la barra de selección del cuaderno («Exportar PDF…» con las resoluciones marcadas);
- el menú **Más** de una resolución;
- el aviso que aparece en una herramienta al guardar su resultado.

La página deja a la vista solo lo esencial:

| Opción | Qué decide |
| --- | --- |
| **Título** | Portada, cabecera y nombre propuesto del archivo. Por defecto, el del proyecto. |
| **Detalle** | *Completo*, *Esencial* o *Respuestas* (ver [contenido](#qué-contiene-el-documento)). |
| **Más opciones** (plegado) | Autor, institución o curso, diseño (*Editorial* o *Compacto*), papel (*Carta* o *A4*) y qué partes incluir: portada, índice y gráficas. Su resumen («Editorial · Carta») dice qué hay dentro sin abrirlo. |

Una resolución suelta propone un documento sin portada ni índice. El autor y la
institución se recuerdan mientras la app sigue abierta; no se escriben en disco.

### Vista previa

La vista previa **es el PDF real**, mostrado por el visor del sistema (WebView2 o el
navegador), que carga las páginas a medida que se recorren. Cada cambio de opciones
recompone el documento en segundo plano; la vista anterior queda atenuada hasta que el
nuevo está listo, y entonces se sustituye. Si se encadenan varios cambios, solo cuenta
el último: las composiciones que ya no corresponden se cancelan.

**Cancelar** termina el proceso que compone y borra sus archivos. Si ya había una vista
previa, sigue visible marcada «de las opciones anteriores» y *Guardar* y *Descargar*
quedan desactivados: nunca se guarda un documento distinto del que se ve.

Sobre el visor, **Antes de guardar** resume lo que el documento señala en su lugar: un
método que no declaró convergencia, una resolución ilegible o de otra versión, un
ejercicio sin resoluciones o las advertencias que guardó una herramienta. Son avisos
para revisar, no errores de la exportación.

### Guardar

- **Escritorio:** «Guardar PDF…» abre el diálogo de Windows con el nombre propuesto. Se
  escriben los mismos bytes de la vista previa (a un temporal junto al destino y luego
  un reemplazo atómico: un fallo no deja un PDF a medias). Después, *Abrir* lo abre con
  la aplicación predeterminada y *Mostrar en la carpeta* lo señala en el Explorador.
  Cerrar el diálogo sin elegir no cambia nada.
- **Navegador:** «Descargar PDF» descarga ese mismo archivo.

Sin JavaScript, «Ver vista previa» vuelve a cargar la página con el PDF compuesto.

## Qué contiene el documento

| Detalle | Contenido |
| --- | --- |
| **Completo** | Todo lo guardado: planteamiento, cada operación con su matriz, tablas de iteraciones completas, desarrollos, verificaciones, gráficas y resultado. En *Editorial*, cada sección empieza página. |
| **Esencial** | Planteamiento, operaciones, primeras y últimas iteraciones (con la cuenta de las omitidas) y resultado. |
| **Respuestas** | Planteamiento y resultado de cada ejercicio. |

El documento sigue el árbol del borrador: secciones → ejercicios con número, título y
enunciado → resoluciones incluidas. Portada, índice, numeración de páginas y marcadores
del PDF (secciones y ejercicios) se generan solos. Si no hay ninguna sección ni
ejercicio que listar (solo resoluciones sueltas), el índice se omite junto con su página.

- **Editorial:** pensado para leer e imprimir. Libertinus Serif y Libertinus Math para
  el texto y la matemática, Source Sans 3 para la estructura; márgenes amplios, portada
  e índice en página propia. El verde de PyGebra marca solo estructura y resultados;
  cada estado se distingue también sin color (rótulo, grosor y trazo).
- **Compacto:** para entregar o repasar con menos papel. Márgenes menores, secciones
  seguidas y pasos de eliminación en más columnas cuando caben.

### Fidelidad matemática

- Fracciones, radicales, matrices, vectores, sistemas, conjuntos y números en otras
  bases se escriben como matemática, con la notación de la app (`x₁, x₂, …`, `a₁₂`,
  `↔` para intercambios de filas). Los textos que guardó el motor («La variable x5…»,
  «0 = -20/7») pasan por `matematica.prosa`: incógnitas con subíndice y signo menos.
- Las expresiones usan los **literales que interpretó PyGebra** (`FuncionReal` los
  conserva desde el #168, MAT-05), nunca el float redondeado: `x^2.0000000000000001` no
  se escribe x², y `3.50`, `1.0` o `1e-3` aparecen como se escribieron. Un valor se iguala
  con `=` solo si se escribe completo; si la presentación lo redondea, va con `≈`.
- Una potencia agrupa su base cuando el nodo que se escribe no es un átomo: (eˣ)²,
  (2 × 10⁻¹)², (x/2)², (cos(x))⁻¹. cosⁿ(x) se reserva a exponentes enteros positivos
  escritos (cos⁻¹ se leería arcocoseno).
- Lo que el PDF **certifica** vale para lo escrito, no solo para el float archivado (el
  motor verifica con el valor binario exacto de cada abscisa). Los extremos de un
  intervalo certificado se escriben **hacia fuera**: el decimal más corto que aún
  identifica al float del lado seguro (0.10000000000000001 para el float 0.1, que es
  0.1000000000000000055…); si alguno no es exacto, la frase dice que la continuidad y los
  signos se verificaron entre los extremos archivados. Un **cero verificado** (y un
  extremo inicial con f = 0) se escribe con su valor binario exacto: su expansión decimal
  finita o, si pasa de 60 cifras, m · 2ᵉ. Una abscisa diminuta va en notación científica.
- **Introducido, archivado y escrito.** Cada número de un método de raíces tiene tres
  caras: lo que se introdujo (el literal `0.1`, `0.000061035156250000000001`), el float que
  archivó y usó el motor, y el decimal con que el PDF lo escribe. Toda afirmación
  matemática del PDF (un signo, una comparación, un certificado) se refiere al valor
  **archivado**, y lo escrito permite reproducirla sin volver a evaluar f:
  - Un decimal se iguala con `=` solo si es el valor archivado. El intervalo inicial se
    escribe como se introdujo (el decimal más corto de cada extremo); si alguno no es el
    número de máquina evaluado, debajo se nombran las dos abscisas de máquina, exactas
    (expansión decimal finita o m · 2ᵉ), cada una con su evaluación: f(b) ≈ 5 × 10⁻¹⁸ es
    de b = 0.1000000000000000055…, no de 0.1, donde f vale −10⁻¹⁸ (R5-01).
  - En las tablas, las abscisas van redondeadas (8 decimales) para que sigan legibles; si
    alguna no es exacta, una nota bajo la tabla dice que cada evaluación y su signo son
    los de la abscisa de máquina que evaluó el motor, no los del decimal escrito.
  - La tolerancia introducida se conserva. Si no vale lo que escribe el decimal más corto
    del umbral de máquina (dos literales distintos pueden dar el mismo float), el
    planteamiento nombra ese umbral efectivo (ε = 0.00006103515625; en un porcentaje,
    también la proporción archivada) y es el ε de todas las comparaciones (R5-02). El
    literal se lee con el lector de tolerancias de la app, como fracción exacta, sin
    pasar por float.
  - La medida del criterio se escribe con tres cifras salvo que el redondeo iguale o
    invierta su relación con ε: entonces gana las cifras necesarias para conservar la
    relación de los floats archivados (6.104 × 10⁻⁵ frente a ε = 0.00006102). La
    comparación nombra el operador del motor (Bisección exige medida < ε; Regla falsa,
    Newton y Secante, ≤), así que lo publicado reproduce el veredicto: 1/16384 frente a
    ε = 1/16384 en Bisección, no cumplido. El veredicto sigue siendo `convergio`; si la
    comparación se cumple pero el método no declaró convergencia (se estancó o llegó al
    límite de la máquina), se dice así en lugar de publicarla como incumplida. Los
    porcentajes se escalan en Decimal, así que una proporción finita enorme no pasa por
    infinito.
- Los despejes de Jacobi y Gauss-Seidel distinguen la actualización simultánea (todo en
  x⁽ᵏ⁻¹⁾) de la secuencial (x⁽ᵏ⁾ ya calculado para j < i), según el `origen` que guarda
  cada término, y cada método enuncia su regla.
- Jacobi y Gauss-Seidel siguen el esquema 2 ([contrato](sistemas-iterativos.md#contrato-para-el-cuaderno-y-el-pdf), #170):
  la **clasificación exacta** (`clasificacion`, con `rango_a` y `rango_aumentada`) va antes
  que las tolerancias. Un sistema incompatible no tiene despejes ni tabla: el recuadro
  *Sistema incompatible* da los rangos y dice que el cálculo se detuvo antes de iterar. En uno
  indeterminado, el vector obtenido es una de infinitas soluciones y depende de x⁽⁰⁾. Con
  residuo exacto cero (`solucion_verificada`) el recuadro es *Solución verificada*; si solo
  se cumplen las tolerancias, *Aproximación numérica*, recordando que el residuo no acota el
  error; si no se cumplen, el título que guardó la app («… no cumple las tolerancias en N
  iteraciones»). Un residuo no nulo que en float sería 0 (`None`) se escribe como la app:
  0 < magnitud < 5 × 10⁻³²⁴. El esquema 1 (`clasificacion_historica`) se cita como cálculo
  histórico, sin clasificarlo con el motor actual.
- Los métodos de raíces (esquema 4; la semántica de certificación es la del esquema 3,
  [contrato](fiabilidad-raices.md#datos-para-el-cuaderno-y-el-futuro-exportador))
  separan en el resultado el **veredicto** (`clasificacion`), el **motivo de parada**
  (`estado`, `mensaje`), el **cumplimiento de los criterios** (`convergio`, con la medida
  frente al umbral efectivo y el operador del motor), la **evidencia de existencia** (`evidencia_raiz`: cero
  verificado, continuidad y signos en `intervalo_certificado`, o sin certificar) y la
  **cota** (`cota`, redondeada por exceso; «no se ofrece» si es nula). Cumplir las
  tolerancias **no** se presenta como raíz: sin evidencia, el recuadro dice
  «Aproximación sin raíz certificada». Un cero de máquina sin verificar se escribe
  |f(x)| ≈ 0, nunca f(x) = 0. Los esquemas 1 y 2 (`certificacion_historica`) se citan
  como cálculo histórico: su veredicto y su cota tal como se guardaron, sin
  certificarlos con el motor actual.
- La derivada de Newton se guarda en notación de lectura («x/|x| − 2», «√x»): se lee
  (|u| → abs(u)) con el mismo árbol validado, sin volver a derivar, y el diagnóstico del
  motor se conserva (MAT-08). Si una fórmula archivada no se reconoce, se escribe literal
  como texto, con un aviso, y el resto de la resolución se compone igual.
- En Completo, la tabla de Bisección y de Regla falsa tiene las columnas de la app con los
  valores archivados: f(a), f(b), la longitud del subintervalo tras el recorte, bᵢ₊₁ − aᵢ₊₁
  (el [a, b] de la fila siguiente, explicado bajo la tabla), o el cambio |xᵢ − xᵢ₋₁| (que en la
  primera iteración «no aplica»), el extremo que sustituye x_r y el criterio de parada. Con
  criterio absoluto, la columna del criterio es esa medida y se rotula así. Esencial conserva
  a, b, la aproximación, su valor de f y el criterio. Si la tabla sale entera o partida lo
  decide la **medida real de Typst**: entera mientras quepa al mínimo legible; si no, por
  grupos que repiten n y la aproximación de cada fila junto a sus medidas y su criterio
  (`<partida>`).
- Cada inversión adicional de una aplicación ((A⁻¹)⁻¹, (Aᵀ)⁻¹, B⁻¹, (AB)⁻¹) se presenta con
  el método con que se archivó: la regla directa 2×2 nunca con una matriz [M | I].
- Operaciones presenta cada modalidad que guarda la app. Una **igualdad** (`modo="igualdad"`)
  muestra los dos lados evaluados, el veredicto archivado como rótulo («Misma expresión
  lineal», «Los resultados son diferentes»…) y su `mensaje`; en Completo, los pasos de cada
  lado. Si los lados no se pueden comparar, el recuadro es de método no aplicable. La
  **determinación** de una matriz desconocida (Ax = b) da A con la comparación de
  coeficientes y la comprobación simbólica; la **combinación lineal**, su sistema, Gauss-Jordan
  y la conclusión; una **subexpresión** («Calcular solo esta parte») se rotula con su propio
  texto, no con el de la expresión completa. Los productos muestran su desarrollo fila por
  columna en Completo. Las celdas con incógnitas se leen como formas lineales: `1/2x1 - 3`
  es ½x₁ − 3.
- Operaciones sigue el esquema 2 (#172, MAT-09). En el esquema 1, si una igualdad conserva
  una de las dos explicaciones defectuosas conocidas («Ambos lados representan la expresión
  lineal 0.» o «Los lados no representan la misma expresión lineal.»), el PDF escribe la
  explicación que corresponde a los **lados y al veredicto archivados** y la acompaña de una
  nota de cálculo histórico que cita la frase guardada. El documento, su huella y su ID no
  cambian y nada se recalcula.
- Ax = b por **LU** (A = LU, Ly = b, Ux = y) o por **Cramer** (D, cada Dᵢ con el cálculo de
  Determinantes, y xᵢ = Dᵢ/D) muestra su propio procedimiento. Si el método no se aplica
  (D = 0, pivote nulo sin intercambio), el recuadro es *Método no aplicable*. La inversa 2×2
  por la **regla directa** y las **aplicaciones** de la inversa ((A⁻¹)⁻¹, (Aᵀ)⁻¹, (AB)⁻¹,
  x = A⁻¹b) presentan lo que guardaron. Si una propiedad no se pudo aplicar, se indica.
- El recuadro del resultado dice su estado con palabras y lo refuerza con el trazo
  (visible en gris): *Resultado* (exacto, fondo y barra continua), *Aproximación
  numérica* o *Raíz aproximada* (barra continua), *Aproximación sin raíz certificada*
  (barra discontinua), *Sin convergencia* o *Método no aplicable* (barra discontinua
  oscura) y *cálculo histórico* (barra punteada). Las advertencias de un resultado van
  dentro, como nota sin marco propio.
- Las advertencias que una herramienta guarde con su resultado (claves `advertencias` o
  `advertencia`, en el resultado o en cada método o fila) aparecen tal cual en su lugar
  y en *Antes de guardar*. Es el contrato para que un motor informe al PDF de dominios,
  cotas o convergencia sin que el exportador conozca el algoritmo.
- Una resolución que no se puede leer, guardada por una versión posterior, de un formato
  que esta versión no sabe mostrar, o cuya herramienta ya no existe, deja un aviso en su
  lugar; el resto del documento sigue completo. Lo mismo vale para una resolución cuyos
  datos tengan una forma inesperada o una magnitud que no se pueda representar
  (`ArithmeticError`): aviso en su lugar, traza en el registro y el resto compuesto. Las
  resoluciones antiguas se leen con los mismos adaptadores con los que se reabren en su
  herramienta; nada se recalcula ni se reescribe en el cuaderno. Una ED del esquema 1
  (`lectura_edo_anterior`, la marca con la que la herramienta la reabre) lleva en su resultado,
  en los tres niveles, la nota *Cálculo histórico*: aquella revisión podía leer evaluaciones de y
  o de sus derivadas como productos. Se conserva sin recalcular ni calificar.

### Contenido ancho

Nada se recorta. Antes de componer, el modelo estima el ancho de cada pieza:

- las matrices anchas se parten en tramos de columnas rotulados («Columnas 1 a 6 de
  12»), y la barra de una aumentada queda en el tramo que la contiene;
- las fórmulas largas se apilan en varias líneas alineadas en su relación;
- las tablas de iteraciones con muchas incógnitas se dividen en tablas consecutivas que
  repiten la columna `n` (las de los métodos de raíces las decide Typst, ver arriba);
- los pasos de eliminación caben en una, dos o más columnas según su ancho.

Si una pieza sigue sin caber, la plantilla la reduce midiendo su ancho real, nunca por
debajo del 78 % del tamaño de texto (`<escalado>`). Una fórmula que ni así cabe se
parte en líneas (`<formula-partida>`), y solo en puntos seguros que `escritura.py` señala
sobre el árbol de nodos:

- en sus relaciones (`=`, `≈`) y en los signos `+`/`−` entre términos, nunca en el signo
  inicial ni tras «(»; la línea que continúa empieza con el signo, con su espaciado;
- entre las componentes de un vector o una tupla ancha, cada una al inicio de su línea;
- nunca dentro de una fracción, un radical, una potencia, una función, un valor absoluto,
  una norma ni una matriz: esas piezas pasan enteras a la línea siguiente.

La plantilla llena cada línea midiendo el texto real y cierra en cada una los paréntesis
que siguen abiertos con un delimitador a su altura, así que el contenido no cambia: solo
su composición (no hay puntos suspensivos ni términos omitidos). Como las demás
ecuaciones en bloque, una fórmula partida puede seguir en la página siguiente, siempre
entre líneas completas. Una fórmula que cabe, o que cabe reducida, se escribe igual que
antes. Las palabras de prosa de 40 o más caracteres sin espacios (una entrada como
`(x+y+1)^8` repetida) admiten corte tras sus operadores y antes de un menos, que no se
duplica al partir.

Lo que aun así desbordara (un número de más de unas 110 cifras, que no se parte) queda
marcado con `<desborde>` y **no se entrega**: la plantilla aborta la compilación con
`PYGEBRA-DESBORDE n EN «Ejercicio · Herramienta»`, `motor.compilar` lo convierte en
`motor.Desborde` y el trabajo termina en error con un motivo legible (dónde está, por qué
y qué hacer) que la página Exportar muestra con y sin JavaScript. El cuaderno no cambia.
`motor.consultar` pasa `--input desbordes=listar` para que las pruebas puedan seguir
listando las marcas.

### Gráficas de los métodos de raíces

Cada gráfica explica su método con lo que el motor registró (`graficas_raices.py`):

| Método | Construcción |
| --- | --- |
| Bisección | Intervalo inicial [a, b] y, debajo, una escalera con los intervalos de iteraciones representativas y su punto medio c; los que ya miden menos que un trazo se rotulan con su longitud. |
| Regla falsa | La cuerda entre (a, f(a)) y (b, f(b)) de cada iteración elegida y su corte xr; se ve el extremo que queda fijo. |
| Newton-Raphson | La tangente en (xₙ, f(xₙ)) con la pendiente f′(xₙ) registrada, su corte xₙ₊₁ y la guía hasta f(xₙ₊₁). |
| Secante | La recta por las dos últimas aproximaciones (xₙ₋₁, xₙ), sin intervalo, prolongada hasta su corte xₙ₊₁. |

- Se dibujan las primeras iteraciones, una intermedia y la última; los rótulos que
  chocarían se omiten. Los puntos iniciales se rotulan bajo el eje.
- El resultado se marca según el motor: círculo para una aproximación (el pie dice si no
  está certificada), rombo para un cero verificado, barra con topes para el intervalo
  certificado. Un método que no necesitó iterar (raíz en un extremo) no tiene
  construcciones inventadas.
- **Encuadre.** La curva son las muestras guardadas: sus huecos (fuera del dominio o
  evaluaciones inconclusas) no se unen, ni se unen ramas separadas por un salto. El rango
  vertical toma la curva entera salvo que unos pocos valores enormes (un polo)
  aplastarían el resto; entonces se recorta y unos triángulos en el borde señalan por
  dónde sale la curva. La serie es la que acepta `contrato.grafica_archivada(doc)`: desde
  el esquema 4 (#171) cubre el encuadre inicial que muestra la app (el intervalo de la
  primera fila en los métodos cerrados; la primera construcción con márgenes en los
  abiertos). Con un encuadre archivado más amplio (esquemas anteriores), si las
  iteraciones de Newton o Secante ocupan menos del 12 % del ancho, la vista general (más
  baja) marca esa franja en gris y una ampliación la muestra con sus construcciones.
- Curva continua, construcciones discontinuas, guías punteadas y marcadores de formas
  distintas: todo se distingue impreso en gris. Los textos de la gráfica miden unos
  8 pt en Editorial y 7 pt en Compacto.
- Nada se reevalúa. Si faltan datos para una construcción (una pendiente, una ordenada),
  se dibuja menos. Si la resolución no conserva una serie utilizable (la rechaza el
  contrato o no tiene ningún punto evaluable), el documento lo dice en lugar de la
  gráfica. Los esquemas históricos usan sus muestras guardadas y el pie lo dice.
- **Pendiente de mantenimiento (solo visual):** con marcas de eje de 10⁶ o más, `graficas._numero`
  las escribe «2.5·10^6» (con «^» en lugar de superíndice) y la última marca del eje x puede
  quedar recortada en el borde (p. ej. 1.25·10⁷ en Bisección de x − 1 sobre [10⁻³⁰⁰, 10⁷]). No
  afecta a los datos ni a la certificación; se registró en la reauditoría del PDF (ronda 5).

### Composición

- La cabecera nombra el ejercicio y la resolución que siguen en lo alto de la página
  («Ejercicio 13 · Métodos iterativos · Gauss-Seidel»); en Compacto lo dice el pie. Una
  tabla o un procedimiento que continúa se identifica sin repetir títulos.
- Sistemas y despejes largos continúan entre líneas completas; las tablas repiten su
  encabezado; el rótulo de un resultado nunca queda solo al pie. Un bloque que no cabe
  (una gráfica, una matriz) pasa entero a la página siguiente.
- Los pasos de eliminación usan de una a cuatro columnas según el ancho de sus matrices.
- Un cálculo dentro de otro (el menor de un menor en cofactores) va sangrado con un
  filete, con la aclaración de la app de que allí mᵢⱼ y Mᵢⱼ son los de ese menor.
- En tablas, un valor que a ocho decimales perdería cifras significativas se escribe en
  notación científica con seis cifras.

## Arquitectura

```text
página Exportar ── POST componer ──► servicio.preparar(árbol, opciones)
                                        │ fuente: proyecto / selección / resolución (servicio.leer del cuaderno)
                                        │ modelo + presentadores: bloques editoriales neutros
                                        │ escritura: documento.typ (datos como cadenas) + SVG de gráficas
                                        ▼
                                   trabajos.iniciar ── proceso aparte: typst compile ──► documento.pdf
                                        ▲                                              │
            GET estado / documento.pdf ─┘    guardar (diálogo nativo) · abrir · carpeta ◄┘
```

Todo vive en `frontend/web/calculadora/exportacion/`:

| Módulo | Responsabilidad |
| --- | --- |
| `fuente.py` | Lee el árbol del borrador (`organizacion.documento`), una selección o una resolución, con `resoluciones.servicio.leer`: el mismo estado de lectura (abierta, antigua, futura, dañada, sin herramienta) con que se reabre. |
| `modelo.py` | Bloques editoriales neutros (párrafo, fórmula, sistema, matriz, tabla, pasos, gráfica, resultado, aviso), niveles de detalle, anchos estimados, partición de matrices y tablas, avisos y advertencias guardadas. |
| `presentadores/` | Uno por herramienta registrada: las 15 rutas del cuaderno (`PRESENTADORES`). Traducen `datos` y `documento` guardados a bloques; no importan motores matemáticos. Una prueba exige paridad con `resoluciones.registro.ADAPTADORES`. |
| `matematica.py` | Nodos matemáticos (fracciones, raíces, subíndices, matrices, conjuntos) desde la notación guardada. |
| `graficas.py`, `graficas_raices.py` | SVG vectoriales desde los datos guardados: Venn y recta real; para raíces, la construcción de cada método (escalera de intervalos, cuerdas, tangentes, secantes), su ampliación y su encuadre. |
| `escritura.py` | Escribe `documento.typ`: importa la plantilla y le pasa los textos del usuario como literales de cadena escapados, nunca como marcado. |
| `recursos/plantilla.typ` | Diseño Editorial y Compacto, ajuste de contenido ancho, marcas `<desborde>`/`<escalado>`. |
| `motor.py` | Versión fijada de Typst, línea de órdenes aislada, compilación cancelable, pico de memoria del proceso auxiliar y `typst query`. |
| `trabajos.py` | Trabajos por huella, canal por página, cancelación, guardado atómico y limpieza de temporales. |
| `servicio.py`, `escritorio.py` | Orquestación para las vistas y puente con pywebview (diálogo Guardar, abrir, mostrar en la carpeta). |

Las vistas están en `views_exportacion.py`, el formulario en `forms_exportacion.py`, la
página en `templates/calculadora/pages/exportar.html` y su comportamiento en
`static/calculadora/exportar.js`.

### Por qué Typst, y por qué su CLI

Typst compone en milisegundos, con matemática de calidad editorial, PDF con marcadores y
fuentes incrustadas, en un único ejecutable sin dependencias. Se usa **el ejecutable
oficial como proceso aparte**, no un binding de Python: es un solo archivo verificable por
SHA-256; cancelar es terminar el proceso; su memoria vuelve al sistema al acabar (el
proceso principal no la acumula entre exportaciones); y un fallo del compilador no puede
tumbar la app. Las alternativas evaluadas (LaTeX/Tectonic, imprimir HTML con
WebView2/Chromium, `typst-py`) y sus mediciones están en el informe de la investigación
previa a la versión 0.21.0.

### Trabajos, vista previa y temporales

- **Huella:** SHA-256 de la versión del motor, la plantilla, el documento escrito y sus
  gráficas. Las mismas opciones sobre el mismo contenido reutilizan el PDF ya compuesto:
  volver a una opción anterior es inmediato.
- **Un canal por página:** iniciar una composición cancela la anterior de esa misma
  página si todavía no terminó.
- **Mismos bytes:** vista previa, descarga y *Guardar* sirven el mismo `documento.pdf`.
- **Temporales:** cada proceso usa `%TEMP%\PyGebra-exportar\<pid>\<huella>\`. Se conservan
  los últimos 6 documentos; los demás se borran. Al cerrar la app se borra la carpeta del
  proceso, y la primera exportación de una sesión retira las carpetas de otros procesos
  que llevan más de 6 horas sin cambios (lo que deja un cierre forzado).
- Typst se ejecuta con un límite de 180 s y sin ventana de consola.

### Seguridad

- Los textos del usuario (títulos, enunciados, nombres) llegan a Typst como **datos**:
  literales de cadena escapados. Ninguno se interpreta como marcado o código; las pruebas
  lo comprueban con contenido hostil (`#panic`, `#read("/etc/passwd")`, `#{…}`, `$`,
  `[`, `]`, `\`, `@`, `<a>`, `*`, comillas y saltos de línea).
- Typst ve solo la carpeta del trabajo (`--root`), solo las fuentes de PyGebra
  (`--ignore-system-fonts`, `--ignore-embedded-fonts`, `--font-path`), sin paquetes ni
  caché de paquetes, y sin las variables `TYPST_*` del sistema.
- El documento se sirve con `X-Frame-Options: SAMEORIGIN` solo para que lo enmarque la
  propia página; abrir y mostrar en la carpeta solo aceptan archivos guardados en esta
  sesión.

## Rendimiento y tamaño

Medido el 2026-11-30 (ronda 6 del PR #169, con el #168, el #170, el #171 y el #172 integrados)
en el equipo de desarrollo (Windows 11, 8 hilos) con `scripts/ejemplos_exportacion.py --grande 3`;
los detalles están en [`ejemplos/exportacion/mediciones.json`](ejemplos/exportacion/mediciones.json).

| Documento | Páginas | Typst | Pico de Typst | Pico del proceso principal |
| --- | ---: | ---: | ---: | ---: |
| Guía, Editorial · Completo | 35 | 0,5 s | 132 MB | 77 MB |
| Guía, Editorial · Esencial | 19 | 0,3 s | 60 MB | 77 MB |
| Guía, Editorial · Respuestas | 12 | 0,1 s | 30 MB | 77 MB |
| Guía, Compacto · Completo | 25 | 0,8 s | 148 MB | 77 MB |
| Casos límite L1–L22, Editorial · Completo | 117 | 2,4 s | 387 MB | 81 MB |
| Proyecto extenso (guía y casos límite ×3) | 433 | 6,1 s | 1460 MB | 115 MB |

Los casos límite crecieron con L18–L21 (31 páginas) y L22 (9 más); la guía gana una página por
las notas bajo las tablas de raíces. Con el mismo corpus (guía y L1–L21), la medición controlada
de la ronda 6 frente a `98ea0da` no muestra diferencias fuera de la dispersión (guía Completa
0,53 → 0,55 s, 131 MB en ambas; casos límite Editorial 1,75 → 1,82 s y 353 → 345 MB).
En la ronda 5, con el mismo corpus (guía y L1–L17),
la medición controlada de la ronda 5 frente a `6a1ca3d` da 0,47 → 0,50 s y 129 → 131 MB en la
guía Completa, igual en Esencial, y +2 a +5 % en tiempo y memoria en los casos límite (Editorial
Carta y Compacto A4): el coste de medir las tablas de raíces en Typst y de los rótulos nuevos.

Un solo cálculo depende de la carga del equipo. Para comparar versiones se usa una
**medición controlada**. Los mismos ejercicios se calculan con el código de cada versión.
Todas las fuentes se componen con el mismo `typst.exe`, intercaladas, con un calentamiento
y cinco repeticiones, y se toma la mediana (dispersión σ ≤ 0,2 s). Con la guía y los casos
límite L1–L13 (comunes a las rondas 2, 3 y 4 del PR #169):

| Documento | Ronda 2 | Ronda 3 | Ronda 4 |
| --- | ---: | ---: | ---: |
| Guía (34–35 págs.) | 0,49 s · 128 MB | 0,49 s · 127 MB | 0,48 s · 127 MB |
| Casos límite (56–57 págs.) | 0,86 s · 172 MB | 0,96 s · 195 MB | 0,86 s · 173 MB |
| Extenso ×3 (249–252 págs.) | 2,54 s · 781 MB | 2,72 s · 835 MB | 2,56 s · 789 MB |

La guía produce la misma fuente en las rondas 3 y 4 y tarda lo mismo. Los 1,0 s registrados
antes en la ronda 3 se debían a la carga del equipo. El pico depende de dónde caen los
saltos de página más que del código: sigue al número de veces que Typst maqueta las
ecuaciones en línea, según su traza `--timings` (8 668 en las rondas 2 y 4, 9 874 en la 3).
No es aditivo: quitar un ejercicio de los casos límite puede subirlo. Typst usa entre 10 y 17
ms y entre 2,5 y 4 MB por página completa.

- El tiempo de Typst incluye arrancar el proceso. Preparar el documento en el proceso
  principal (leer el cuaderno, presentar y escribir) tarda menos de 0,3 s; 1,0 s el extenso.
- La memoria de Typst vuelve al sistema al terminar; el proceso principal (todo Python
  con Django) apenas cambia entre exportaciones. Typst necesita entre 2,5 y 4 MB por página
  completa. Las tablas largas se miden solo por su encabezado y sus celdas más anchas:
  medirlas enteras duplicaba tiempo y memoria (1214 MB en el documento extenso).
- El PDF lleva etiquetas de accesibilidad (PDF etiquetado), que ocupan la mayor parte de
  su tamaño: 1,3 MB las 32 páginas de la guía en A4. Sin ellas serían unas cuatro veces menos,
  pero un lector de pantalla no podría seguir el documento.
- **Instalador:** de 34 588 343 bytes (v0.20.3 publicada) a 51 448 013 (+16,9 MB,
  +49 %). Instalada, la exportación ocupa 55,6 MB más: `typst.exe` 52,5 MB y plantilla,
  fuentes y licencias 3,1 MB.

## Distribución

| Componente | Versión | Licencia | Dónde |
| --- | --- | --- | --- |
| Typst CLI | 0.15.1 (`x86_64-pc-windows-msvc`), SHA-256 fijado en `scripts/obtener_typst.py` | Apache-2.0 (`LICENSE` y `NOTICE` junto al ejecutable) | `_internal/typst/` |
| Libertinus Serif y Math | 7.051 | SIL OFL 1.1 | `exportacion/recursos/fuentes/` |
| Source Sans 3 | 3.052R | SIL OFL 1.1 | `exportacion/recursos/fuentes/` |

El ejecutable **no está en el repositorio**: `scripts/obtener_typst.py` lo descarga de la
release oficial, comprueba su SHA-256 y lo deja en `build/typst/<versión>/<plataforma>/`.
Lo usan el desarrollo, CI y el build (`build_windows.ps1` lo ejecuta antes de
PyInstaller; `AlgebraLineal.spec` se detiene si falta). La app instalada nunca descarga
nada. No se añadió ninguna dependencia Python a `uv.lock`.

Para desarrollar:

```bash
uv run --locked python scripts/obtener_typst.py
uv run --locked python manage.py runserver
```

`PYGEBRA_TYPST` puede apuntar a otro ejecutable de la misma versión. Sin compilador, la
página Exportar dice cómo obtenerlo y el resto de la app funciona igual.

## Incorporar una herramienta

1. Su adaptador del cuaderno (`resoluciones/registro.py`) guarda lo necesario en `datos`.
2. Añade su presentador en `exportacion/presentadores/` y regístralo en `PRESENTADORES`
   con la misma ruta. Usa los bloques de `modelo.py` y los nodos de `matematica.py`; no
   importes el motor ni recalcules.
3. Si el motor tiene algo que advertir, que lo guarde en `advertencias`: el PDF lo
   mostrará sin más cambios.
4. Añade un caso a `tests/exportacion_casos.py` (original de la guía o sintético marcado
   `L…`) y comprueba que compone sin desbordes.

## Verificación

- `tests/test_exportacion_semantica.py`: **lo que el documento afirma**, no solo que compone. Despejes de
  Jacobi (todo en k − 1) y Gauss-Seidel (k para j < i); literales originales (MAT-05); veredictos de raíces
  por clasificación, evidencia y cota, incluido el esquema 2 como cálculo histórico y los contraejemplos del
  #168 (caso sintético L13); compatibilidad exacta de Jacobi/Gauss-Seidel (#170, caso L14: incompatible,
  indeterminado, esquema 1 histórico); `=` frente a `≈`; construcciones de cada gráfica, su encuadre
  archivado (#171) y la ausencia de muestras utilizables; independencia lineal,
  inconsistencia, inversa, Operaciones sin resultado duplicado, cofactores anidados, cardinales; y que
  Esencial y Respuestas conserven veredictos y advertencias. Casos L15–L17: modalidades de Operaciones
  (igualdades constantes, cero, cancelación, numéricas, incomparables, determinación, combinación,
  subexpresión y un lote con error), el esquema 1 con MAT-09 sin recalcular ni tocar el documento,
  Ax = b por LU y Cramer (también no aplicables), la inversa 2×2 por la regla directa y sus
  aplicaciones; y Bisección y Regla falsa con los mismos datos en un proyecto. Casos L18–L21 (reauditoría
  del PDF): intervalos certificados y ceros comprobados con `Fraction` contra lo escrito, potencias
  agrupadas, la medida a ambos lados de la tolerancia y en la igualdad, la longitud bᵢ₊₁ − aᵢ₊₁, la
  derivada archivada de Newton en una cúspide, las tablas enteras en los cuatro pares diseño/papel
  (`<partida>`), la regla directa en las aplicaciones de la inversa, la determinación en ambos órdenes y
  un porcentaje extremo por el endpoint, solo y en un proyecto mixto. Casos L22 (revalidación de la
  ronda 5): el signo publicado de cada evaluación frente al de la abscisa a la que se atribuye
  (planteamiento, tablas de los cuatro métodos y certificado), y la medida frente al umbral efectivo
  con el operador del motor en las tres escalas, con literales que colapsan al mismo float.
- `tests/test_exportacion.py`: estructura (paridad con el registro, plantilla, fuentes y
  licencias), notación matemática, composición de las 15 rutas en los tres niveles y los
  dos diseños, contenido hostil, casos límite sin desbordes, huella y reutilización,
  cancelación, guardado atómico, limpieza de temporales y vistas. Con
  `PYGEBRA_REQUIERE_TYPST=1` (CI) falla si falta el compilador en lugar de omitir.
- `tests/test_exportacion_formulas.py` (PDF-01): los cortes seguros sobre el árbol
  (reconstruyen exactamente la fórmula, sin cortes en signos iniciales ni dentro de
  estructuras anidadas) y, con el compilador, la curva de grado 8 (fixture histórica de
  AV), el gradiente de `(x+y+1)^8` y la ED `y′=(x+2)^12` sin desbordes en los cuatro pares
  diseño/papel, los controles sin partir, las fixtures ED/AV sin cambios y el desborde
  residual (coeficientes de 130 cifras) como error con lugar, sin PDF, también por la
  vista real; la nota de las ED del esquema 1 en cada nivel (no en las nuevas) y un reintento
  inmediato tras un fallo, que ya no pierde su carpeta temporal.
- `tests/exportacion_browser.py`/`.js` (9 casos, en la selección de CI): accesos desde el
  borrador y la selección, composición automática con el PDF real, *Más opciones*
  plegado, recomposición al cambiar el detalle, cambios rápidos, cancelación, proyecto
  vacío y resolución suelta.
- `scripts/test_windows_distribution.ps1` exporta, desde la app instalada, la resolución
  recién guardada con el `typst.exe` empaquetado y compara los bytes descargados con el
  documento compuesto (en CI y, sin red, en Windows Sandbox).
- `scripts/ejemplos_exportacion.py` genera los PDF de revisión y `mediciones.json` con un
  cuaderno temporal: ejercicios de la guía con su enunciado original y casos sintéticos
  marcados como tales. Los de esta versión están en
  [ejemplos/exportacion](ejemplos/exportacion/README.md).

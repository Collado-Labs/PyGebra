# Compatibilidad histórica en la consolidación v0.22.0

## Identidad y lectura

- Conserva el esquema y la huella para cambios visuales que leen los mismos datos.
  Un ajuste de estilos, saltos de línea en PDF o formato en pantalla puede aplicarse
  al mostrar el documento guardado.
- Si cambia un valor, procedimiento, gráfica, resumen almacenado u otro significado
  archivado, identifica las rutas y campos afectados. Documenta la decisión de esquema
  en el PR. Sube el esquema de cada ruta que necesite una identidad nueva para que
  el mismo POST pueda guardar el cálculo corregido. La huella incluye la herramienta,
  la ruta canónica, el esquema y los campos relevantes de entrada.
- Conserva los documentos originales, sus IDs y referencias de proyecto. Un lector
  en `Adaptador.anteriores` puede adaptar la forma de los datos en memoria con el
  significado original. Si faltan datos para mostrarlos con fidelidad, conserva el
  diagnóstico de lectura y ofrece cargar la entrada cuando el contrato lo permita.
  Identifica una revisión anterior cuando ayude a interpretar lo archivado. Usa
  «errónea» solo cuando exista evidencia para ese documento.
- Cada correctivo añade la prueba matemática de su defecto. Si cambia la identidad,
  prueba con el mismo POST que la revisión corregida se guarda una vez y convive con
  la anterior. Reabre ambas por sus URLs, verifica sus propios resultados y compara
  los bytes guardados y las referencias históricas. Para una corrección de entrada que
  ahora rechaza el POST antiguo, comprueba el rechazo y que su GET histórico sigue
  disponible.

## Coordinación y verificación

En la descripción de cada PR anota las rutas, el esquema de partida, qué se archiva
y qué lectores añade o conserva. B, C y H comparten la ruta `ecuaciones-ordinarias`.
C y H revisan también rutas de AV. G coordina cambios de resumen persistido con C,
F y la ruta afectada. Integra en orden los cambios de esquema de una misma ruta.
Después de incorporar otro PR, relee `registro.ADAPTADORES` y ajusta el siguiente
esquema a la base integrada. Conserva la cadena de lectores, con una función por
transición necesaria. El número de una revisión debe identificar un solo significado.

Repite los contratos nuevos, las regresiones de los PR integrados y las verificaciones
pertinentes de resolución y exportación con el lock del repositorio.

```powershell
uv lock --check
uv run --locked python -m unittest tests.test_catalogo_archivable tests.test_compatibilidad_ed_av
uv run --locked python -m unittest tests.test_resoluciones tests.test_exportacion tests.test_exportacion_semantica
```

Las fixtures `tests/fixtures/resolucion_historica_{ed,av}.json` provienen de POST
sintéticos sobre `951b2ace4cfaf3cf211fd4def267bf169e838c51`. Se fijó la fecha y se
redujeron las series densas a muestras de los documentos originales, conservando tablas,
anclas y el hueco de la curva. El contenido de ED-01 y NUM-01 se preserva como evidencia
histórica. La prueba de convivencia simula un adaptador posterior y ejerce Django,
SQLite y los enlaces de proyecto con las implementaciones reales.

| Entrada | Ruta de archivo | Contrato comprobado |
| --- | --- | --- |
| Herramienta disponible del catálogo | Su ruta Django | Adaptador y presentador registrados para esa ruta. |
| Regla falsa y Secante | `regla-falsa` y `secante` | Comparten herramienta de catálogo con Bisección y Newton-Raphson respectivamente. Cada variante conserva su ruta y su identidad. |
| `/sistemas/` | `reduccion-filas` | El POST antiguo puede guardar con la identidad canónica. |
| Enlaces antiguos con redirección | El destino del GET o del POST | La ruta antigua conserva la consulta. En POST delega el guardado al destino. |
| Operaciones con vectores (ruta antigua) | `operaciones-matrices` desde la hoja canónica | La ruta antigua traduce el POST sin archivarlo allí y dirige los GET a la hoja unificada. |
| Exploración de gráficas de raíces | — | Devuelve muestras y deja el cuaderno vacío. |
| Estadística | — | Área reservada sin herramienta ni adaptador. |

Protege la [matriz de Cálculo](calculo-matriz.md) y las expectativas congeladas de
sus 58 casos (`tests/fixtures/calculo_v022.json`, `tests.test_calculo`).
Protege también los 64 ejercicios y 98 resoluciones de la presentación v0.21.0,
su respaldo y su PDF. Usa el respaldo autorizado de hash SHA-256
`73b796586dd7b83870f9c255dced894fb09f19774bbfa41d9f070b19b56fc00d`
en lectura y trabaja sobre una copia. Para recalcular las entradas, usa otra base
vacía, conforme a `REPRODUCIR.md` del paquete Astra. Comprueba reapertura y referencias
en la copia y compara entrada, resultado, resumen y gráfica en el recálculo.

Para comparar la referencia de 189 páginas usa Typst 0.15.1, nivel Completo y las
mismas opciones, incluido el título «Ejercicios finales — Álgebra Lineal» y la fecha
30/11/2026. Registra por separado la comparación de estructura, el aspecto renderizado
y los bytes. Cuando el diseño cambia legítimamente, verifica que se conserve el
contenido y explica las diferencias de presentación o paginación.

## Casos de traspaso para los correctivos

Los tres P1 se reprodujeron en `d42d92a5ac9ef573964cc291d02506719b2f6146`. Para
repetirlos, usa un cuaderno temporal y un `Client` de Django como en
`tests.test_resoluciones`. Haz POST a la ruta indicada, lee `context_data["resultado"]`
y, para exportar, toma el ID de `context_data["resolucion_cuaderno"]`. La matemática
esperada queda como prueba del PR correctivo correspondiente.

### B · ED-01

POST a `ecuaciones-ordinarias` con `metodo=auto`.

| Expresión e inicial | Lectura observada | Contraste independiente |
| --- | --- | --- |
| `y′=y(0)`, `0;2` | `y′=0`, devuelve `y(x)=2` | La derivada de 2 es 0 y el lado derecho vale 2. `2x+2` sí satisface la ecuación y el dato. |
| `y′(2)=4`, `0;1` | `2y′−4=0`, devuelve `2x+1` | Su derivada en 2 vale 2. La condición puntual exige 4 y admite varias funciones con el dato inicial. |
| `y′=y(x+1)`, `0;1` | `y′=(x+1)y`, devuelve `exp(x²/2+x)` | En 0 la derivada vale 1 y el valor desplazado vale `exp(3/2)`. |

Las tres evaluaciones fuera del alcance deben recibir un diagnóstico sin certificación
de otra ecuación. El control `y′=y*(x+1)` con `0;1` sí tiene la solución
`exp(x²/2+x)`. Prueba también `y(x)`, `y′(x)` y `dy/dx` al resolver y al verificar.

### C · NUM-01

| Ruta y campos | Anclas exactas y expectativa |
| --- | --- |
| `ecuaciones-ordinarias`, `expresion=y′=8*(x-1000)^7`, `inicial=1000;0`, `metodo=auto` | Integrar y aplicar el dato da `(x−1000)^8`. En 996…1004 las ordenadas son 65 536, 6 561, 256, 1, 0, 1, 256, 6 561, 65 536. La base discrepa en ocho filas. |
| `curvas-vectoriales`, `p=t-1000`, `q=(t-1000)^8`, `intervalo=998;1002`, `parametro=1001` | Las ordenadas en los cinco enteros son 256, 1, 0, 1, 256. Posición y velocidad en 1001 son (1,1) y (1,8). La base omite 999 y publica cuatro ordenadas erróneas. |
| `campos-vectoriales`, `p=(x-1000)^8`, `q=0`, `punto=1000;0` | El campo es nulo en el centro y horizontal con primera componente no negativa en la malla. Usa `(Fraction(x) - 1000)**8` con las abscisas decimales de la tabla. La base dibuja una flecha hacia la izquierda en el centro. |

Compara anclas, signos, tabla, malla y datos archivados. Incluye traslaciones negativas,
cortes en polos y una medición de la malla completa.

#### Identidad y precisión después de C

| Ruta | Esquema de escritura | Lectores en orden |
| --- | --- | --- |
| `ecuaciones-ordinarias` | 3 | 1 conserva la lectura anterior de la ecuación. 2 identifica el muestreo anterior. Al abrir 1 se aplican ambos. |
| `curvas-vectoriales`, `campos-vectoriales`, `integral-linea` | 2 | 1 identifica el muestreo anterior. Integral de línea comparte la trayectoria, incluso en sentido inverso. |
| Geometría, Gradiente, Integrales cartesianas y Teoremas | 1 | Sin cambio por C. |

El aviso de muestreo acompaña en web y PDF a los documentos antiguos con datos
del plano. La tabla y la gráfica siguen dentro de `resultado`. Los lectores añaden
los avisos en memoria y conservan el resumen, los pasos y los valores originales.
H y G deben partir del esquema integrado de cada ruta si cambian lo archivado.

El plano parte de los racionales de entrada y de índices enteros. Al fijar una
columna se agrupan las potencias de y y se evalúan sus coeficientes una sola vez.
Las fracciones conservan la cancelación exacta incluso en polinomios expandidos.
El evaluador de funciones reales para raíces parte de un árbol y coordenadas de
máquina. Aquí se reutilizan directamente las cotas de `EnvolventeReal` para
combinar los términos trascendentes de ED con 48 cifras decimales de trabajo.
Solo se publica una ordenada si ambos extremos redondean al mismo valor finito y
un cero es exacto. La precisión es fija y la malla no se refina.

Las muestras fuera de la rama inicial o del rango representable dejan huecos.
Si se pierde precisión al convertir o una flecha pierde una componente al sumar
su desplazamiento, se omite el dibujo afectado y se avisa. La escala común puede
hacer que vectores muy pequeños ocupen menos de un píxel. Las muestras describen
los nodos de la malla, sin certificar el comportamiento entre ellos.
Las regresiones están en `tests.test_precision_muestras` y `tests.test_compatibilidad_ed_av`.

#### Identidad de la notación después de H

Los pasos se archivan dentro de `resultado`, así que reescribir ED-02 y AV-01 cambia
lo guardado y la misma entrada necesita otra identidad.

| Ruta | Esquema de escritura | Lector añadido |
| --- | --- | --- |
| `ecuaciones-ordinarias` | 4 | 3 → 4. Se suma a los lectores 1 y 2. |
| `geometria-vectorial` | 2 | 1 → 2. |
| Las demás rutas de ED y AV | Sin cambio | — |

Los dos lectores nuevos solo añaden en memoria `procedimiento_anterior` cuando los pasos
guardados tienen la escritura anterior (`(μy)′ = μ (q)` o las barras seguidas de la
proyección). El aviso habla de la notación, no del resultado, y no toca pasos, valores,
resumen ni bytes. En el PDF acompaña a Completo y Esencial. Respuestas no imprime el
procedimiento y tampoco el aviso. Las advertencias de ED-01 y NUM-01 siguen igual.

Los documentos nuevos cumplen este contrato:

- el factor se define con `P′ = p` y `μ = exp(P)`, y `μ(x)·q(x)` se escribe como
  producto (con `q = 0`, `μ(x)·0 = 0`). La hoja web conserva ese punto;
- la rama con particular usa `y = Y + A·exp(−(P(x) − P(x₀)))` con
  `A = y₀ − Y(x₀)`, y `Y = 0` si la ecuación es homogénea. Sin condición inicial la
  constante es `C`, arbitraria;
- la proyección se escribe como `((A · B)/(B · B)) B`, después el cociente exacto y
  el vector. Con `B` nulo no hay paso ni división.

Las pruebas están en `tests.test_procedimientos_ed_av` y `tests.test_compatibilidad_ed_av`.

#### Identidad de las respuestas después de N

| Ruta | Esquema | Texto archivado que puede cambiar |
| --- | --- | --- |
| `geometria-vectorial` | 2 → 3 | Componente escalar sobre B |
| `curvas-vectoriales` | 2 → 3 | Componentes de la tangente unitaria |
| `gradiente-direccional` | 1 → 2 | Dirección normalizada en el paso, derivada direccional y ficha puntual |
| `ecuaciones-ordinarias` | 4 → 5 | Respuesta y resumen de la cuadratura con o sin condición inicial |

La misma entrada se guarda una vez por revisión de ruta. Los lectores añadidos
devuelven los datos tal como se archivaron. La división anterior se lee de izquierda
a derecha y el producto implícito de la cuadratura conserva su valor. Se mantienen
los lectores y avisos de B, C y H. Las cinco muestras de N proceden de POST sobre
`a0e4681`, con las series gráficas reducidas para las pruebas de convivencia.

El PDF compone la fracción sobre el radical, las primas y los subíndices al leer
cualquier revisión. En `proyᵦ(A)` el índice identifica al vector B del procedimiento.
Esta presentación no interviene en la huella. Las regresiones anteriores se
complementan con `tests.test_exportacion_formulas`.

### D · PDF-01

Compón la curva de C, `gradiente-direccional` con `expresion=(x+y+1)^8` y
`punto=0;0`, y `ecuaciones-ordinarias` con `expresion=y′=(x+2)^12`,
`inicial=0;0`, `metodo=auto`. Usa nivel Completo, Editorial/Carta y Compacto/A4.
`tests.test_exportacion.componer` prepara el directorio y permite consultar
`motor.consultar(carpeta, "<desborde>")`. En ambos diseños aparecieron tres alertas
para la curva, una para el gradiente y una para ED. La página física 3 en Editorial
y la 1 en Compacto muestran términos cortados en las seis composiciones.

Exige cero alertas y verifica que signos, términos y agrupaciones queden visibles
dentro del papel. Renderiza las páginas afectadas y coteja posiciones de glifos con
los límites de la página. Incluye los controles `(t,(t+1)^4)` y `(t,(t+1)^6)` en
`0;2`, con parámetro 1, y los tres niveles de detalle. Para aislar el arreglo de
papel del arreglo de mallas, puedes exportar el documento histórico de la curva.

### E–H · Controles por área

| PR | Verificación propia |
| --- | --- |
| E · UI-01 | Un destino único por ID de error de ED y AV, mensaje legible sin JavaScript y foco coherente. |
| F · DEC-01 | En Derivadas, multiplica por `x` los coeficientes `0.025000000000000000000000000001` y `0.03499999999999999999999999999`. Ambas derivadas redondean a 0.03 con dos posiciones. Incluye el empate al par `0.125 → 0.12`, signos, precisiones 2/4/6/8 y salida científica. |
| G · CUA-01 | La constante de la ED de C es 10²⁴. Una ficha abreviada señala el corte sin aparentar otra cifra. Comprueba el vector del gradiente y los diagnósticos puntuales, con sus enlaces históricos. |
| H · ED-02 y AV-01 | Para `y′+2x*y=0` con `0;3`, distingue el producto `μ(x)·0`, define A e Y y comprueba también un caso con abscisa inicial distinta de cero. En Geometría, `u=1;0` y `v=1/2;0` exigen el cociente `(1/2)/(1/4)=2` y la proyección (1,0). Compara procedimiento web, reapertura y PDF. |

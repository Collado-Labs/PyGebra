# Cálculo

En el rincón de Cálculo puedes derivar una función, comparar límites laterales y calcular primitivas e integrales propias. El explorador enlaza cada herramienta desde sus migas, el catálogo y el buscador.

## Entrada y cobertura

Escribe una expresión en la variable real x. El punto de evaluación de una derivada es opcional. Los límites finitos y los extremos de integrales aceptan constantes exactas como `1/3` y `π/2`. Para valor absoluto escribe `abs(x)`. `ln` y `log` usan base e, `log₁₀` usa base 10 y las funciones trigonométricas usan radianes.

- **Derivadas.** Linealidad, producto, cociente, cadena, potencias enteras acotadas y funciones elementales. Para exponentes variables, la herramienta sigue la rama con base estrictamente positiva. Cuando la fórmula pierde validez en un punto, se intenta el cociente incremental por ambos lados. La gráfica compara secantes muestreadas con la tangente si hay una pendiente bilateral finita.
- **Límites.** Sustitución por continuidad, factorización, conjugado, notable del seno y órdenes y signos locales de las familias admitidas. «Ambos lados» exige acumulación desde los dos lados. En una frontera se muestra el lateral disponible. Los límites racionales hacia ±∞ usan los grados dominantes y muestran muestras de la cola en la dirección seleccionada.
- **Integrales indefinidas.** Constantes, potencias, recíprocos, senos, cosenos y exponenciales con linealidad y sustituciones cuyo factor se pueda verificar. Cada componente del dominio tiene su propia constante de integración.
- **Integrales definidas.** Se comprueba continuidad en el intervalo cerrado antes de evaluar F(b) − F(a). La orientación de a hacia b determina el signo de la integral. El área geométrica se muestra cuando los signos de las regiones están demostrados. El relleno liso representa f positiva y el rayado, f negativa.

Las reglas pueden devolver «Método fuera de alcance» o «Resultado no determinado». Quedan fuera las integrales impropias, la integración por partes, las funciones especiales, la cuadratura, los límites oscilantes generales, L’Hôpital y las expansiones arbitrarias. Las curvas se trazan solo en tramos con dominio certificado. El enfoque reutiliza el muestreo archivado e indica los nuevos valores de los ejes.

## Contrato técnico

Las rutas se registran en el espacio `calculadora`. La ficha de límites conserva su ID. Las cuatro rutas guardan la entrada, la conclusión, los pasos y la gráfica bajo el esquema 1. La reapertura y Typst leen esos datos. Exacto y Decimal presentan el mismo resultado archivado.

Del [PR #124](https://github.com/Collado-Labs/Algebra-Lineal/pull/124), de Erving Miranda, se recuperaron la traducción del AST por constructores, la conservación de restricciones antes de simplificar, la resolución polinómica acotada y el empaquetado de las licencias. Los literales toman la fracción exacta del parser actual. Las regresiones cubren `x^x` y `1+1e−30`. Newton-Raphson y los métodos numéricos conservan su evaluador.

SymPy aporta representación algebraica exacta, transformaciones acotadas y verificaciones. Las reglas del dominio producen las conclusiones y su evidencia. La web usa hasta dos procesos independientes y reutiliza cada uno hasta veinticuatro cálculos. Acota el arranque a sesenta segundos y cada cálculo a seis segundos tras importar el motor. Si se agota el plazo, el proceso termina y el cuaderno no recibe resultados parciales.

### Estados de ejecución y presupuestos

Para la web y la integración de consola, `backend.calculo.ejecucion.calcular(modo, datos)` devuelve el par `(estado, detalle)`. El detalle de `presupuesto` identifica la causa solo durante la petición. El cuaderno conserva su esquema y solo recibe resoluciones del motor.

| Estado | Detalle | Interpretación y acción |
| --- | --- | --- |
| `resultado` | Resolución | Presentar la conclusión y aplicar las reglas de archivado habituales. |
| `entrada` | Mensaje de validación | Corregir la entrada. |
| `presupuesto` | `ocupado` | No había proceso libre. Reintentar en unos instantes. |
| `presupuesto` | `arranque` | El proceso no estuvo listo a tiempo. Reintentar sin cambiar la expresión. |
| `presupuesto` | `ejecucion` | El cálculo alcanzó su límite de tiempo. Simplificar la expresión o reintentar. |
| `error` | `None` | Interrupción inesperada sin conclusión matemática. |

Los límites estructurales de [Ecuaciones diferenciales](ecuaciones-diferenciales.md) y [Análisis vectorial](analisis-vectorial.md) acotan la complejidad algebraica de las operaciones. Conservan sus diagnósticos propios y son independientes de la disponibilidad y los plazos de estos procesos.

## Identidad visual y verificación

Las [capturas de las diez combinaciones de estilo y tema](capturas/calculo/apariencias.webp) registran la misma exploración bajo cada apariencia. También se puede ver el [rincón](capturas/calculo/rincon.webp), la [integral con regiones firmadas](capturas/calculo/integral.webp) y la [vista de 320 px con colores forzados](capturas/calculo/320-colores-forzados.webp). El límite en infinito se ve [en su encuadre inicial](capturas/calculo/infinito.webp) y [con el enfoque activo](capturas/calculo/enfoque.webp). Los recorridos grabados muestran las [secantes](capturas/calculo/secantes.webp) y el [acercamiento lateral](capturas/calculo/laterales.webp).

En Estudio, el rincón es una montaña rusa: al recibir foco o puntero, el vagón rueda por la curva hasta la cima, donde la pendiente es cero. La hoja pone la conclusión arriba y permite desplegar el procedimiento. La gráfica hereda los tokens de tinta, curva y líneas de construcción. El control de distancia y la tabla permiten leer las aproximaciones. La gráfica inicial, la conclusión y el procedimiento funcionan sin JavaScript.

La [matriz de 58 casos](calculo-matriz.md) enlaza el banco congelado y las pruebas. El runner de navegador aplica los cinco estilos y los dos temas. Las pruebas de integración componen PDF con Typst y comprueban que la operación se termina al agotar su presupuesto.

```powershell
uv run --locked python -m unittest tests.test_calculo tests.test_ejecucion_calculo
uv run --locked node tests/navegador.mjs calculo buscador
```

# Análisis vectorial

Abre **Otros → Análisis vectorial**. Cada herramienta tiene ejemplos que puedes editar antes de calcular. Los campos polinómicos admiten sumas, productos, potencias enteras no negativas y divisiones entre constantes racionales. Escribe `*` entre variables y separa las coordenadas con `;`. Los grados de entrada se limitan a 12 y el motor indica cuándo una sustitución agota su presupuesto.

## Herramientas

| Herramienta | Entrada | Resultado y condiciones |
| --- | --- | --- |
| Productos y proyección | Vectores racionales de igual dimensión, dos o tres. | Normas, producto punto, proyección y componente escalar. El vector de referencia debe ser no nulo para proyectar. En tres dimensiones incluye producto cruz y áreas. |
| Curvas paramétricas | Dos o tres polinomios de `t`, una abscisa de evaluación y un intervalo creciente. | Posición, velocidad, aceleración, rapidez, tangente unitaria cuando la velocidad es no nula, desplazamiento e integral por componentes. La longitud se evalúa para rapidez constante y queda como integral definida exacta en los demás casos. |
| Gradiente y derivada direccional | Polinomio, punto en dos o tres dimensiones y dirección opcional. | Gradiente, linealización y derivada en la dirección unitaria solicitada. En dos dimensiones muestra el plano tangente. En un punto crítico plano aplica el criterio del Hessiano y señala cuándo es inconcluso. |
| Integrales múltiples cartesianas | Polinomio y dos o tres pares de cotas constantes. | Integral iterada exacta sobre el rectángulo o la caja, con una primitiva y evaluación en cada eje. Las regiones degeneradas dan integral cero. |
| Campos vectoriales | Dos o tres componentes polinómicas y punto opcional de la misma dimensión. | Parciales, divergencia, rotacional y conservatividad en el dominio real completo. Si el rotacional se anula, construye un potencial y comprueba su gradiente por sustitución. |
| Integral de línea | Campo y trayectoria polinómicos de igual dimensión, con límites orientados de `t`. | Evalúa el campo sobre la trayectoria, toma su producto punto con la derivada e integra. Invertir los límites invierte el signo. |
| Circulación y flujo | Campo plano con cotas de rectángulo, o campo espacial con cotas de caja. Los lados tienen longitud positiva. | Green en forma de circulación y Gauss para el flujo exterior. Calcula de forma independiente la integral interior y cada aporte de lado o cara; muestra la diferencia exacta. |

Una flecha del campo indica el sentido del vector en un punto y su longitud permite comparar magnitudes. En un campo espacial, el plano muestra las componentes `P` y `Q` en el corte indicado por `z`. La tabla conserva `R`. La trayectoria espacial se proyecta a `xy` y conserva `z` en la tabla. En Curvas paramétricas la flecha indica el sentido de la velocidad proyectada en el punto evaluado. El orden de la tabla en Integral de línea fija la orientación. El muestreo se usa para visualizar: la decisión sobre los resultados simbólicos usa fracciones, no decimales del dibujo.

El cuaderno conserva enunciado, pasos, resultados, restricciones y datos del plano. En PDF, **Completo** incluye esas muestras cuando la opción de gráficas está activa, **Esencial** mantiene los pasos principales y **Respuestas** conserva el planteamiento y los resultados con sus condiciones. Al reabrir se leen los datos conservados sin ejecutar el motor.

## Referencia y alcance de adaptación

La referencia fue [ChocoLab de Julio Sevilla](https://github.com/juliosevillag04/chocolab-prueba1/tree/f0ae18e72db23837dd9bd34d3c11e1f30c071c2e), con un solo `main` publicado y sin licencia declarada. El módulo está operativo en cinco bloques y las 39 pruebas del archivo de Análisis Vectorial de Julio pasaron al ejecutarlo localmente. Esas pruebas cubren, entre otros casos, una singularidad removible, un campo irrotacional alrededor de un agujero y una frontera orientada. La adaptación usa código propio, comparte el lector seguro y la aritmética exacta de PyGebra y reutiliza sus representaciones vectoriales para dimensiones, componentes y escalamiento.

| Bloque de ChocoLab | Adaptación y límites |
| --- | --- |
| Geometría vectorial. Incluye norma, ángulo, cruz, mixto, rectas, planos e incidencia. | Se trasladaron las operaciones base, la proyección, el producto cruz y las áreas. Rectas, planos, ángulo y producto mixto quedan pendientes. |
| Funciones vectoriales. Admite límites, dominios, operaciones, derivadas, longitud y triedro. | Se implementó el caso polinómico para movimiento, tangente, integrales y longitud. Los límites en puntos excluidos, la curvatura y la normal principal se difirieron. |
| Diferencial multivariable. Admite parciales, gradiente, cadena, límite por trayectorias, Hessiano y Lagrange. | Gradiente, direccional, linealización y clasificación con Hessiano de dimensión dos. Los límites multivariables, la cadena general y Lagrange requieren verificaciones adicionales. |
| Integrales múltiples. Admite cotas dependientes, cambios de coordenadas y cuadratura comparativa. | Rectángulos y cajas con cotas constantes. Las cotas dependientes y los sistemas polares y cilíndricos se difirieron para poder validar la región, el jacobiano y la orientación juntos. |
| Integrales y campos. Incluye campos con restricciones, gravedad, masa, trabajo, flujo, Green, Stokes y Gauss. | Campos polinómicos, trabajo paramétrico, Green en forma circulatoria y Gauss en cajas. Gravedad, masa, superficies, Stokes y dominios perforados quedan pendientes. Un divisor con variables se rechaza para evitar quitar huecos del dominio. |

La integración visual usa la hoja de trabajo, el teclado matemático y Plotly local. Los estilos comparten estructura y geometría. El flujo documentado en `pygebra-design` se recorrió en los cinco estilos y ambos temas, con navegaciones de ida y vuelta y resolución sin JavaScript.

Los resultados de aceptación se fijaron antes del motor en [22 referencias de trabajo y rechazos](../tests/referencias/analisis_vectorial.json) y [proyección, Green y Gauss](../tests/referencias/geometria_teoremas.json). Las pruebas contrastan además la orientación del campo y la coordenada espacial no dibujada con las muestras guardadas.

## Ejecutar con datos aislados

Desde el worktree de Análisis vectorial, en Bash:

```bash
pygebra_pruebas_av=$(mktemp -d)
ALGEBRA_RESOLUCIONES="$pygebra_pruebas_av/cuaderno.sqlite3" \
    uv run --locked python manage.py runserver 127.0.0.1:8178
```

Para verificar los tres niveles del PDF, instala el compilador fijado con `uv run --locked python scripts/obtener_typst.py` y ejecuta `PYGEBRA_REQUIERE_TYPST=1 uv run --locked python -m unittest tests.test_analisis_vectorial`.

## Evidencia en navegador

- [Recorrido grabado del campo vectorial en Estudio](capturas/analisis-vectorial/recorrido.webp)
- [Cinco estilos en tema claro y oscuro](capturas/analisis-vectorial/estilos.webp)

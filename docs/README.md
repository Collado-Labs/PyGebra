# Documentación de PyGebra

[Volver a la portada](../README.md)

## Usar PyGebra

- [Instalación en Windows](instalacion-windows.md#instalar-como-usuario), requisitos y desinstalación.
- [Ejecución desde el código fuente](ejecucion.md), con instrucciones para el
  [navegador local](ejecucion.md#opción-recomendada-interfaz-web-local),
  la [consola](ejecucion.md#aplicación-de-terminal) y el
  [escritorio en Windows](ejecucion.md#aplicación-de-escritorio-windows).
- [Actualizaciones de escritorio](instalacion-windows.md#actualizar-pygebra) y
  [verificación de descargas](releases.md#verificar-una-descarga).
- [Opciones de la interfaz visual](interfaz.md#opciones) y [galería de temas](temas-homenaje.md).
- [Cuaderno de resoluciones](resoluciones.md): guardar, reabrir y organizar en ejercicios y proyectos.
- [Exportar a PDF](exportacion.md) un proyecto o resoluciones del cuaderno, con vista previa real y sin Internet.
- Edición de datos en la interfaz visual: [menú de entradas](edicion-entradas.md),
  [selección](seleccion-matricial.md), [copiado](copiado-matricial.md),
  [pegado](pegado-matricial.md) y [deshacer el último pegado](deshacer-pegado.md).

## Aprender matemáticas

- [Funcionalidades y ejemplos](funcionalidades.md) para recorrer las herramientas
  y [algoritmos](algoritmos.md) para seguir los procedimientos y la aritmética exacta.
- **Álgebra lineal.** [Sistemas de ecuaciones](funcionalidades.md#sistemas-de-ecuaciones),
  [vectores](funcionalidades.md#vectores), [operaciones matriciales y Ax = b](funcionalidades.md#operaciones-matriciales-y-ax--b),
  [matriz inversa](matriz-inversa.md) y [determinantes](determinantes.md).
- **Sistemas numéricos.** [Conversión entre bases y numeración romana](funcionalidades.md#sistemas-numéricos).
- **Métodos numéricos.** [Bisección](biseccion.md), [regla falsa](regla-falsa.md),
  [Newton-Raphson](newton-raphson.md), [secante](secante.md) y
  [Jacobi y Gauss-Seidel](sistemas-iterativos.md). La
  [guía de exposición](guia-exposicion-biseccion.md) incluye un recorrido de bisección.
- **Conjuntos.** [Operaciones, intervalos, diagramas de Venn y cardinalidad](conjuntos.md).

Desde **Otros** en el escritorio y la web local de [v0.22.0 en preparación](releases.md#preparación-de-v0220)
también puedes explorar [Cálculo](calculo.md), [Ecuaciones diferenciales](ecuaciones-diferenciales.md)
y [Análisis vectorial](analisis-vectorial.md).

En desarrollo, después de ese candidato: [tabla de frecuencias](estadistica-frecuencias.md) de
Estadística y el [contrato de su motor](estadistica.md).

## Contribuir y mantener

- [Mantenimiento](mantenimiento.md): qué hay en cada canal, por dónde empezar, datos
  aislados, privacidad, dependencias, recuperación y decisiones que conviene preservar.
- [Guía de contribución](../CONTRIBUTING.md), [entorno de desarrollo](desarrollo.md)
  y [arquitectura](arquitectura.md).
- [Incorporar un módulo](desarrollo.md#incorporar-un-módulo) a la interfaz gráfica y a la consola.
- [Interfaz y accesibilidad](interfaz.md), [identidad visual](identidad-visual.md)
  y [rendimiento de Estudio en WebView2](rendimiento-estudio.md).
- [Matrices aumentadas por bloques](matrices-aumentadas.md),
  [protección numérica](seguridad-numerica.md),
  [presupuesto computacional](presupuesto-computacional.md) y
  [presupuesto de entrada de Sistemas](presupuesto-sistemas.md).
- [Contrato del cuaderno de resoluciones](resoluciones.md#contrato-pygebraresolucion-v1),
  [cómo incorporar una herramienta](resoluciones.md#incorporar-una-herramienta) y
  [su presentación en el PDF](exportacion.md#incorporar-una-herramienta).
- [Pruebas y verificaciones](pruebas.md),
  [construcción y prueba del instalador](instalacion-windows.md#construir-el-instalador)
  y [flujo de publicación](releases.md#flujo-de-integración-y-entrega).

## Historial

- [Versiones publicadas](https://github.com/Collado-Labs/PyGebra/releases)
  y [notas de preparación de versiones](releases.md).
- [Decisiones de arquitectura](arquitectura.md), [decisiones de interfaz](interfaz.md)
  y [registro de pruebas por hito](registro-pruebas.md).
- Validaciones P27: [P27.2](validacion-p27-2.md), [P27.4](validacion-p27-4.md),
  [P27.5](validacion-p27-5.md), [P27.7](validacion-p27-7.md),
  [P27.8](validacion-p27-8.md), [P27.9](validacion-p27-9.md),
  [P27.10](validacion-p27-10.md) y [P27.11](validacion-p27-11.md).
- Validaciones P28: [P28.1](validacion-p28-1.md), [P28.2](validacion-p28-2.md),
  [P28.3](validacion-p28-3.md), [P28.4](validacion-p28-4.md) y [P28.5](validacion-p28-5.md).
- [Registro de trabajo de Conjuntos](TODO-conjuntos.md).

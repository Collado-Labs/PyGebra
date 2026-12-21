# Desarrollo

[Índice de documentación](README.md) · [Portada](../README.md)

## Requisitos

- [uv](https://docs.astral.sh/uv/) instalado. Consulta su documentación oficial
  para instalarlo en tu sistema.
- Python >= 3.13; el entorno de referencia usa 3.13, fijado en `.python-version`.
  `uv` lo descarga por ti si todavía no lo tienes.

## Dependencias

- **Django** sirve la interfaz visual y aporta formularios y validación que
  reutiliza la consola.
- **Waitress** y **pywebview** sirven la aplicación en la máquina local y abren
  la ventana de escritorio de Windows mediante WebView2.
- **Textual** construye la consola interactiva. **Matplotlib** y **textual-image**
  permiten mostrar gráficas en terminales compatibles. **plotext** ofrece una
  gráfica de texto como alternativa. **colorama** da color al menú clásico.
- **SymPy** representa y transforma las expresiones de [Cálculo](calculo.md).
- **truststore** (solo Windows) valida los certificados del actualizador con el
  almacén del sistema.
- **platformdirs** localiza la carpeta de datos del historial de la consola.
- **PyInstaller** está en el grupo `dev` y empaqueta la aplicación Windows.
  **Inno Setup** se instala aparte para [construir el instalador](instalacion-windows.md#construir-el-instalador).
- Fuera de uv: el compilador **Typst** fijado para el PDF
  (`scripts/obtener_typst.py`) y **Node 22** para las
  [pruebas de navegador](pruebas.md#navegador-en-ci).

Álgebra lineal, sistemas numéricos, raíces, conjuntos, ED y AV calculan con
nuestra implementación del backend y la biblioteca estándar (`fractions`,
`decimal`, `ast`). [Mantenimiento](mantenimiento.md#dependencias) explica cómo
revisar versiones y avisos de seguridad.

## Preparar el entorno

Desde la raíz del repositorio:

```bash
uv sync --locked
```

`pyproject.toml` declara qué necesita el proyecto y `uv.lock` fija las versiones
exactas que se resolvieron a partir de esa declaración. `uv sync` construye el
entorno en `.venv/` usando ambos archivos, así que todos los colaboradores
trabajan con las mismas versiones.

## Ejecutar desde el código fuente

Desde la raíz del repositorio:

### Terminal

```bash
uv run --locked python main.py
```

Escribe `/` para abrir el menú y pulsa `Ctrl+Q` para salir. La
[guía de terminal](ejecucion.md#aplicación-de-terminal) incluye los atajos
y explica cómo iniciar el menú clásico.

### Django

```bash
uv run --locked python manage.py runserver
```

Abre <http://127.0.0.1:8000/>. Es el servidor de desarrollo, no el que usa el
instalador. El recorrido por herramientas está en [Funcionalidades](funcionalidades.md).

### Escritorio en Windows

```bash
uv run --locked python desktop.py
```

El launcher inicia Waitress en loopback y abre pywebview. Consulta
[Arquitectura](arquitectura.md) para su ciclo de vida y
[Distribución Windows](instalacion-windows.md) para construir el instalador.

## Incorporar un módulo

El catálogo compartido vive en
[calculadora/catalogo.py](../frontend/web/calculadora/catalogo.py). Un módulo
es un objeto `Area` con un ID estable apto para una URL, un nombre, una
descripción breve y una notación (`chip`). Su destino se genera con el nombre
Django `calculadora:area` y queda en `/areas/<id>/`.

1. **Reserva el área.** Usa la entrada existente si ya aparece en `AREAS`.
   Para un dominio nuevo, declara un `Area` y agrégalo a esa tupla. Las
   áreas se muestran en «Otros» por defecto. `AREAS_PRINCIPALES` contiene
   los dos módulos que tienen canal propio y enlace directo en la cabecera.
2. **Implementa una primera herramienta completa.** Crea su formulario,
   servicio, vista y plantilla siguiendo [Añadir una herramienta](#añadir-una-herramienta).
   Usa un nombre corto y único en todo el espacio `calculadora`, por ejemplo
   `estadistica-media`, y regístralo en
   [calculadora/urls.py](../frontend/web/calculadora/urls.py).
   Para agrupar rutas, importa `urlpatterns` desde el archivo del módulo e
   incluye la lista con `path("estadistica/", include(rutas_estadistica))`.
   Así la URLconf conserva su prefijo de URL y Django sigue resolviendo
   `calculadora:estadistica-media`.
3. **Regístrala en el catálogo.** Asocia una `Categoria` al área, inclúyela en
   `CATEGORIAS` y registra cada `Herramienta` en `HERRAMIENTAS` con su
   `route_name="calculadora:estadistica-media"` y `estado="disponible"` cuando
   la ruta ya esté operativa. La primera herramienta con ruta de un área activa
   automáticamente su opción en «Otros» y su `/areas/<id>/`. Hasta entonces la
   opción dice «Próximamente» y esa URL devuelve 404. Estadística ya tiene la
   [tabla de frecuencias](estadistica-frecuencias.md).
4. **Conecta el cuaderno y PDF.** Registra un `Adaptador` en `ADAPTADORES`
   de [resoluciones/registro.py](../frontend/web/calculadora/resoluciones/registro.py)
   y un presentador en `PRESENTADORES` de
   [exportacion/presentadores/__init__.py](../frontend/web/calculadora/exportacion/presentadores/__init__.py).
   Ambos registros usan el nombre corto de la ruta, como `estadistica-media`.
   Define qué datos del resultado se archivan, conserva sus esquemas de lectura
   y compón el PDF a partir de los datos guardados. Consulta
   [Incorporar una herramienta a la exportación](exportacion.md#incorporar-una-herramienta).
5. **Verifica el recorrido.** Abre Inicio, la lista del área y el enlace directo
   a la herramienta. Inspecciona el buscador, las migas y el ancla
   `/areas/<id>/#<categoria>`. Prueba guardar, reabrir y exportar un resultado.
   Conserva los IDs y nombres de rutas existentes para mantener los documentos
   históricos y los enlaces compartidos. La suite de navegación comprueba que
   cada herramienta disponible tiene una ruta resoluble bajo `calculadora`.

El cuaderno selecciona adaptadores solo para rutas cuyo espacio de nombres
sea exactamente `calculadora` y genera enlaces de reapertura con
`calculadora:<nombre_corto>`. Se comprobó que una vista bajo un espacio
anidado puede calcular y mostrar el resultado, pero omite el guardado. También
se reprodujo que un nombre local `inicio` en un espacio anidado marca a la vez
«Inicio» y «Otros». Usa prefijos de URL y nombres cortos únicos como en el
paso 2 para mantener esos contratos.

Cada equipo puede desarrollar las vistas, formularios, rutas, recursos y
pruebas de su dominio en archivos propios. Pueden habilitarlo en su PR con las
entradas de catálogo y la conexión de sus URLs. Inicio, «Otros» y el explorador
se actualizan con el registro. En Estudio, un área sin ilustración propia recibe
un rincón «por estrenar»: cajas de mudanza con su `Area.chip` escrito, en Inicio,
en «Otros» y en el explorador. La ficha funciona con los textos del catálogo. Una ilustración o
muestra específica se puede añadir en los componentes
[diorama](../frontend/web/calculadora/templates/calculadora/components/diorama.html)
y [muestra](../frontend/web/calculadora/templates/calculadora/components/muestra.html)
cuando aporte contexto.

### Integración posterior con la consola

[terminal/navegacion.py](../frontend/terminal/navegacion.py) toma del catálogo
los IDs, el orden y los nombres de las áreas. El menú `/resolver` solo muestra
comandos que tienen un diálogo en `DIALOGOS_CONSOLA`. Así una herramienta
gráfica se puede entregar antes de su adaptación a Textual.

Para habilitarla en la consola, registra el diálogo en `DIALOGOS_CONSOLA`
con el ID del comando y adapta los campos al
formulario y a la vista en [terminal/interfaz.py](../frontend/terminal/interfaz.py)
según corresponda. El
[adaptador](../frontend/terminal/adaptador.py) resuelve
`calculadora:<id_del_comando>`. Conviene que el ID de la herramienta y el
nombre corto de la ruta coincidan. Consulta las variantes existentes para raíces
y operaciones vectoriales cuando varias rutas o comandos compartan herramienta.
Verifica la apertura del diálogo, el cálculo y la reapertura desde el historial
usando su ID estable.

## Añadir una herramienta

1. Crea su vista y ruta con nombre en `calculadora/urls.py`, y su template en
   `templates/calculadora/modules/<modulo>/`, extendiendo
   `calculadora/layouts/herramienta.html` y rellenando solo los bloques que
   necesite: `tool_context`, `tool_input`, `tool_result`, `tool_explanation` y
   `tool_related`.
2. Regístrala una sola vez en `HERRAMIENTAS`, con ID único y una categoría de
   `CATEGORIAS`. Usa `disponible` y una ruta resoluble cuando funcione;
   `proximamente` no genera enlaces. Una ruta no registrada responde 404.
3. Declara `palabras_clave` con sinónimos que un estudiante escribiría; el
   nombre, la categoría y el área ya forman parte del índice de búsqueda.
4. Define relaciones con IDs existentes en `relacionadas` y una `invitacion`
   breve; `relacionadas_disponibles` excluye destinos aún no disponibles. Las
   relaciones se reservan para módulos realmente distintos: las variantes de
   una misma herramienta (método, bloques del resultado) son opciones de su
   formulario, no herramientas aparte.
5. Si la herramienta necesita símbolos, reutiliza o declara un `Perfil` en
   `teclados.py`, publícalo con `perfiles_para(...)` como `perfiles_teclado`
   y asigna `data-perfil` al contenedor de sus campos. Incluye una sola vez
   `components/math_keyboard.html` en el formulario, fuera de los bloques
   de entrada que se alternan. No es necesario cambiar `teclado.js`. Los
   nombres de símbolos quedan fuera de contenedores con perfil; asigna `numerico`
   a valores, `expresion` a expresiones matriciales y `lineal` a componentes
   simbólicas. El dock aparece por foco, se oculta al salir y deja disponible
   la escritura física; no agregues un botón de apertura. Los
   controles que cambian la estructura (más filas, menos columnas) van aparte,
   nunca dentro del teclado.
6. Si muestra valores exactos, envuelve su `section#resultado` con
   `{% numeric_results %}` (`{% load numeros %}`), incluye
   `components/numeric_format.html` bajo el encabezado del resultado y carga
   `numeros.js` en `extra_js`. El selector Exacto / Decimal queda resuelto sin
   tocar el backend ni el servicio; consulta [Interfaz](interfaz.md#formato-exacto-y-decimal).
7. Si una entrada válida puede tardar varios segundos, estímala con
   `presupuesto_computacional` antes de ejecutar y, con una categoría pesada,
   pide confirmación como [Matriz inversa](matriz-inversa.md#presupuesto-y-confirmación):
   un aviso dentro del formulario y una confirmación que el servidor comprueba.
8. Añade pruebas de rutas, navegación, búsqueda y comportamiento. Mantén la
   matemática en `backend/` y la presentación en los templates del módulo.

Las decisiones de componentes, accesibilidad y estilo están en
[Interfaz](interfaz.md). Las dependencias y convenciones de commits se mantienen
en [CONTRIBUTING](../CONTRIBUTING.md); las verificaciones previas al PR, en
[Pruebas](pruebas.md). Las bibliotecas matemáticas están permitidas; la
[bisección](biseccion.md) mantiene su algoritmo manual. Consulta las decisiones
de cálculo existentes en [Algoritmos](algoritmos.md).

## Integración y entrega

Trabaja en una rama `feature/*`, `fix/*`, `docs/*` o `test/*` desde el `develop`
actualizado y abre un PR a `develop`.
La promoción estable se realiza mediante otro PR de `develop` a `main`,
conservando ambas historias. No uses reset ni force-push para igualarlas.
El merge a `main` dispara Release: valida el SHA del push, reutiliza CI y crea
el tag y la release automáticamente al pasar los checks. Consulta [Releases](releases.md).

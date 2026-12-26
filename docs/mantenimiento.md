# Mantenimiento

[Índice de documentación](README.md) · [Portada](../README.md)

Guía para retomar PyGebra después de una pausa. Reúne lo que no tiene otra fuente
canónica y enlaza el resto: no repite contratos que ya viven en otras guías.

## Qué hay en cada canal

La documentación describe `develop` salvo que diga otra cosa. La versión que
descarga un usuario es la última release estable, que puede tener menos áreas.

| Canal | Cómo se obtiene | Áreas disponibles |
| --- | --- | --- |
| `develop` | `git switch develop` y [ejecución desde el código](ejecucion.md) | Álgebra lineal, Sistemas numéricos, Métodos numéricos, Conjuntos, Cálculo, Ecuaciones diferenciales, Análisis vectorial y Estadística (tabla de frecuencias). |
| Release estable (v0.21.0) | [Instalador de Windows](instalacion-windows.md#instalar-como-usuario) | Álgebra lineal, Sistemas numéricos, Métodos numéricos y Conjuntos. Cálculo aparece como «Próximamente». |
| Consola (`main.py`) | [Aplicación de terminal](ejecucion.md#aplicación-de-terminal) | 15 comandos en Álgebra lineal, Sistemas numéricos, Métodos numéricos y Conjuntos. Solo publica herramientas con diálogo propio ([integración con la consola](desarrollo.md#integración-posterior-con-la-consola)). |

El candidato v0.22.0 parte de `f1e5393` y comparte las 25 herramientas de
escritorio y web local de esa base. La tabla distingue la versión pública al
prepararlo (2026-12-15). Consulta la [última publicación](https://github.com/Collado-Labs/PyGebra/releases/latest). La
disponibilidad deriva del catálogo, así que se comprueba sin abrir el navegador:

```bash
uv run --locked python manage.py shell -c "from frontend.web.calculadora.catalogo import AREAS; print(*(f'{a.id}: {a.disponible}' for a in AREAS), sep='\n')"
```

## Recorrido de incorporación

Lee primero la fila de tu tarea. Las validaciones P27/P28, el
[registro de pruebas por hito](registro-pruebas.md) y las notas de versiones de [Releases](releases.md) son historia:
consúltalas solo cuando toques esa área. La skill
[pygebra-design](../.agents/skills/pygebra-design/SKILL.md) sirve para decisiones
visuales, no para motores, datos o arranque.

| Tarea | Lee | Verificación focalizada |
| --- | --- | --- |
| Ejecutar y comprobar el entorno | [Ejecución](ejecucion.md), [Pruebas](pruebas.md) (primer bloque) | `manage.py check` y `unittest discover -v` |
| Cambiar un cálculo | [CONTRIBUTING](../CONTRIBUTING.md#cálculo-e-interfaz), [Algoritmos](algoritmos.md) y la guía del área | `unittest tests.test_<área>` |
| Raíces y tolerancias | [Fiabilidad de raíces](fiabilidad-raices.md) y la guía del método | `unittest tests.test_secante tests.test_tolerancias tests.test_fiabilidad_raices` |
| Añadir una herramienta o un área | [Incorporar un módulo](desarrollo.md#incorporar-un-módulo) | `unittest tests.test_catalogo_archivable` |
| Cambiar algo que se archiva o su ficha | [Compatibilidad histórica](consolidacion-022-compatibilidad.md), [huella](resoluciones.md#huella-e-identidad-histórica), [fichas](resoluciones.md#fichas-del-cuaderno) | `unittest tests.test_resoluciones tests.test_compatibilidad_ed_av tests.test_resumenes_cuaderno` |
| Exportar a PDF | [Exportación](exportacion.md) | `unittest tests.test_exportacion` con Typst |
| Interfaz visual | [Interfaz](interfaz.md) y la skill de diseño | `node tests/navegador.mjs <runner>` |
| Consola | [Integración con la consola](desarrollo.md#integración-posterior-con-la-consola) | `unittest tests.test_terminal_pygebra tests.test_presentacion_terminal` |
| Instalador y actualizador | [Instalación Windows](instalacion-windows.md), [Releases](releases.md) | `unittest tests.test_instalador tests.test_actualizador`, build y smoke |

Todos los comandos se ejecutan con `uv run --locked python -m …` desde la raíz.

## Datos locales y aislamiento

| Dato | Ruta por defecto (Windows) | Cómo aislarlo |
| --- | --- | --- |
| Cuaderno del navegador de desarrollo | `%LOCALAPPDATA%\PyGebra\resoluciones-desarrollo.sqlite3` | `ALGEBRA_RESOLUCIONES` con un archivo nuevo |
| Cuaderno del escritorio | `%LOCALAPPDATA%\PyGebra\resoluciones.sqlite3` | `ALGEBRA_RESOLUCIONES` |
| Preferencias del escritorio | `%LOCALAPPDATA%\PyGebra\preferencias.json` | `ALGEBRA_PREFERENCIAS` |
| Historial de la consola | `%LOCALAPPDATA%\PyGebra\consola.sqlite3` | Sin opción: `main.py` siempre usa este archivo |
| Suite y runners de navegador | Un temporal propio (`tests/__init__.py`) | Automático, salvo que ya exista `ALGEBRA_RESOLUCIONES` |
| Trabajos de PDF y descargas del actualizador | `%TEMP%\PyGebra-exportar\<pid>\` y `%TEMP%\PyGebra-actualizacion-*` | Ya son por proceso o por intento |

Fuera de Windows la carpeta es `~/.local/share/PyGebra`. Si defines
`ALGEBRA_RESOLUCIONES` antes de la suite, las pruebas escriben en esa ruta: nunca la
apuntes a tu cuaderno real. Dos worktrees sin variables comparten el mismo cuaderno de
desarrollo.

Navegador de desarrollo con un cuaderno nuevo, en PowerShell:

```powershell
$perfil = Join-Path $env:TEMP "pygebra-$(Get-Random)"
New-Item -ItemType Directory $perfil | Out-Null
$env:ALGEBRA_RESOLUCIONES = Join-Path $perfil 'cuaderno.sqlite3'
uv run --locked python manage.py runserver 127.0.0.1:8177
```

En la misma terminal, el escritorio con cuaderno y preferencias aislados:

```powershell
$env:ALGEBRA_PREFERENCIAS = Join-Path $perfil 'preferencias.json'
uv run --locked python desktop.py
```

En Bash, `ALGEBRA_RESOLUCIONES="$(mktemp -d)/cuaderno.sqlite3" uv run --locked python manage.py runserver 127.0.0.1:8177`.
No redirijas `LOCALAPPDATA` para aislar: también mueve la caché de uv y no cambia el
historial de la consola, que en Windows se ubica con la API de carpetas del sistema.
`desktop.py` usa el mismo mutex con nombre que la app instalada; ciérralo antes de
instalar o actualizar.

### Privacidad y despliegue

PyGebra es una aplicación local de un solo usuario. Django escucha en `127.0.0.1`,
`ALLOWED_HOSTS` solo admite `localhost`, `127.0.0.1` y `testserver`, y el escritorio
rechaza otra dirección. Los cálculos, el PDF y los recursos visuales no usan la red.
El actualizador consulta GitHub solo cuando se pulsa **Buscar actualizaciones**, y la
instalación de WebView2 puede descargarlo si falta.

No hay cuentas, permisos ni separación de propietarios: quien abre la app ve todo el
cuaderno de ese archivo. En desarrollo `DEBUG` está activo por defecto
(`DJANGO_DEBUG=0` lo desactiva; el escritorio siempre lo desactiva) y la clave tiene un
valor de reserva conocido si falta `DJANGO_SECRET_KEY`. Esa clave solo firma datos
del propio formulario (la confirmación de operaciones pesadas y la elección de método
de Determinantes); no identifica a nadie. **No publiques la app como
servicio compartido** con esta configuración: haría falta identidad, autorización,
claves propias y revisar la
[lista de despliegue de Django](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/).

## Presupuestos, estados y límites

Un límite permanente depende solo de la entrada: se repite en cualquier equipo. Un
fallo temporal depende del momento y puede desaparecer al reintentar.

| Situación | Tipo | Qué ve el usuario | ¿Se archiva? |
| --- | --- | --- | --- |
| Límite estructural de una entrada (dimensiones, literales, campos) | Permanente | Error del formulario | No |
| Costo alto en Inversa u Operaciones con matrices | Permanente, no es error | Aviso y confirmación firmada | El resultado, al confirmar |
| ED y AV fuera de grado, términos o cifras (`backend/polinomios.py`) | Permanente | «Presupuesto de cálculo agotado» como resultado | Sí |
| Cálculo sin proceso libre, arranque mayor de 60 s u operación mayor de 6 s (`backend/calculo/ejecucion.py`) | Temporal | «Presupuesto computacional agotado» y sugerencia de reintentar | No |
| Método fuera de alcance o resultado no determinado | Permanente | Diagnóstico en el resultado | Sí |
| Cuaderno bloqueado, sin permisos o sin espacio | Temporal | Resultado con «no se guardó» | No |

Los seis segundos de Cálculo se miden con reloj real, así que un equipo lento puede
agotarlos donde otro no. Los valores y su motivo están en
[Presupuesto computacional](presupuesto-computacional.md#límite-estructural-y-costo-estimado),
[Presupuesto de Sistemas](presupuesto-sistemas.md),
[Protección numérica](seguridad-numerica.md), [Cálculo](calculo.md) y
[Robustez del cuaderno](resoluciones.md#robustez-y-recuperación).

## Dependencias

`pyproject.toml` declara las dependencias directas y `uv.lock` fija la resolución
([política](../CONTRIBUTING.md#dependencias)). Para revisarlas:

```bash
uv lock --check                       # el lock corresponde a pyproject.toml
uv tree --locked --outdated --depth 1 # versiones nuevas de las directas
uv audit --locked                     # avisos de seguridad conocidos (necesita red)
```

`uv audit` es experimental en uv 0.12 e informa avisos, no si el proyecto usa el
componente afectado: léelos antes de actualizar. Actualiza en un PR propio con
`uv lock --upgrade-package <paquete>` o `uv add`, y repite la suite. Una dependencia
transitiva, como setuptools a través de PyInstaller, se sube solo en el lock, sin
declararla en `pyproject.toml`. Fuera de uv se fijan Typst (versión en
`exportacion/motor.py` y SHA-256 en `scripts/obtener_typst.py`), Inno Setup 6.7.3 y
Node 22 en `.github/workflows/ci.yml`, y las acciones externas de GitHub por SHA.

## Recuperar una distribución

- **Instalación dañada:** descarga el instalador de la
  [release](https://github.com/Collado-Labs/PyGebra/releases),
  [verifica su SHA-256](releases.md#verificar-una-descarga) y vuelve a instalar. Los
  datos de `%LOCALAPPDATA%\PyGebra` no se tocan.
- **Respaldo del cuaderno:** copia `resoluciones.sqlite3` con PyGebra cerrada, y restáuralo
  también con todas sus ventanas cerradas. Antes de prepararlo para una versión nueva, la app
  ya guarda `resoluciones.v<N>-respaldo.sqlite3`; un archivo dañado se aparta con otro nombre
  en lugar de borrarse ([robustez](resoluciones.md#robustez-y-recuperación)).
- **Volver a una versión anterior:** una versión antigua no modifica un cuaderno creado
  por otra más reciente; muestra los resultados sin guardarlos. Las identidades de ejercicios,
  proyectos y secciones no cuentan como versión nueva: v0.22.0 sigue usando ese cuaderno
  ([base de datos](resoluciones.md#base-de-datos-versión-3)).
- **Publicación fallida:** sigue [Fallos y reintentos](releases.md#fallos-y-reintentos).
  No muevas tags ni borres releases publicadas; una corrección es otra versión.

## Decisiones que conviene preservar

| Decisión | Motivo | Dónde se documenta y protege |
| --- | --- | --- |
| `backend/` calcula e interpreta sin Django ni interfaz | Reutilizar los motores desde web, escritorio y consola | [CONTRIBUTING](../CONTRIBUTING.md#la-interpretación-del-resultado-vive-en-el-backend), `tests/test_restricciones_proyecto.py` |
| El catálogo es el único registro de áreas y herramientas; un área se activa con su primera herramienta disponible | Inicio, «Otros», buscador, migas y consola derivan de él | [Arquitectura](arquitectura.md#catálogo-y-presentación), [Incorporar un módulo](desarrollo.md#incorporar-un-módulo) |
| IDs, rutas y nombres de ruta estables; las rutas antiguas redirigen | Documentos guardados, enlaces y consola dependen de ellos | [Arquitectura](arquitectura.md), `tests/test_catalogo_archivable.py` |
| Un resultado archivado se reabre sin recalcular; un cambio de significado sube el esquema y convive con el anterior. Una ficha nueva se proyecta en memoria sobre el mismo ID, sin cambiar esquema ni huella | Conservar lo que el estudiante vio y entregó | [Compatibilidad histórica](consolidacion-022-compatibilidad.md#identidad-y-lectura), [fichas](resoluciones.md#fichas-del-cuaderno), `tests/test_compatibilidad_ed_av.py`, `tests/test_resumenes_cuaderno.py` |
| La consola ejecuta las vistas web y lee su HTML | Evitar dos implementaciones de cada cálculo; a cambio, una plantilla puede romper la consola | [Arquitectura](arquitectura.md), pruebas de terminal |
| Nombres técnicos heredados (`AlgebraLineal.exe`, AppId, AUMID, `algebra-lineal`, `ALGEBRA_*`) | Actualizar en la misma instalación y conservar preferencias | [Identidad visual](identidad-visual.md), `tests/test_instalador.py` |
| No reutilizar el nombre `Algebra-Lineal` en la organización | Las versiones hasta 0.21.0 se actualizan por la redirección de GitHub | [Generaciones del actualizador](instalacion-windows.md#nombre-del-repositorio-y-generaciones-del-actualizador) |
| Typst como ejecutable aparte | Archivo verificable, cancelación por proceso y memoria liberada; se descartaron LaTeX/Tectonic, imprimir con WebView2 y `typst-py` | [Exportación](exportacion.md#por-qué-typst-y-por-qué-su-cli) |
| Parar no es certificar | Un residuo pequeño cerca de un mínimo no prueba una raíz | [Umbrales de parada](fiabilidad-raices.md#umbrales-de-parada) |

## Responsabilidades pendientes

Quedan a cargo de quien mantenga el proyecto, sin fecha asignada:

- Revisar `uv audit` y las versiones fijadas fuera de uv antes de cada release.
- Ensayar la actualización desde la versión publicada en un entorno desechable cuando
  cambien el actualizador o el instalador ([autoactualización](instalacion-windows.md#autoactualización-desde-la-app-instalada)).
- Decidir si el instalador se firma digitalmente: hoy el SHA-256 detecta una descarga
  distinta, pero no acredita al editor por un canal separado.
- Decidir la paridad de la consola con Cálculo, ED, AV y Estadística.

Al publicar la versión que incluya Estadística, actualiza la tabla de canales, el
párrafo de áreas de [Ejecución](ejecucion.md#opción-recomendada-interfaz-web-local),
las áreas de la [portada](../README.md) y del [índice](README.md), las
[notas de la versión](releases.md) y la versión de `pyproject.toml`.

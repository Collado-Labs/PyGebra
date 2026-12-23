/* Tabla de frecuencias en DOM real: escribir e importar dan la misma tabla y la misma gráfica, los
   errores del CSV llevan el foco, el orden se arma con fichas y nada desborda en los cinco estilos. */
(async () => {
    "use strict";
    const RUTA = "/estadistica/frecuencias/";
    const frame = document.createElement("iframe");
    frame.style.cssText = "width:1280px;height:800px";
    document.body.append(frame);
    const cargar = accion => new Promise((resolve, reject) => {
        const plazo = setTimeout(() => reject(new Error("la página no terminó de cargar")), 15000);
        frame.onload = () => { clearTimeout(plazo); resolve(frame.contentDocument); };
        accion();
    });
    const abrir = ruta => cargar(() => { frame.src = ruta; });
    const pausa = ms => new Promise(r => setTimeout(r, ms));
    const esperar = (condicion, detalle) => { if (!condicion) throw new Error(detalle); };
    const igual = (a, b, detalle) => esperar(JSON.stringify(a) === JSON.stringify(b), `${detalle}: ${JSON.stringify(a)} != ${JSON.stringify(b)}`);
    const q = s => frame.contentDocument.querySelector(s);
    const todos = s => [...frame.contentDocument.querySelectorAll(s)];
    const escribir = (s, valor) => { q(s).value = valor; q(s).dispatchEvent(new frame.contentWindow.Event("input", { bubbles: true })); };
    const pulsar = s => cargar(() => q(s).click());
    // Lo que se ve: celdas de la tabla y, de cada barra, su rótulo, su valor y su largo.
    const lectura = () => ({
        tabla: todos(".estadistica-tabla tr").map(tr => [...tr.children].map(c => c.textContent.trim())),
        barras: todos(".estadistica-fila").map(f => [f.textContent.replace(/\s+/g, " ").trim(),
            Math.round(f.querySelector(".estadistica-barra").getBoundingClientRect().width)]),
    });
    const elegirArchivo = (texto, nombre = "datos.csv") => {
        const w = frame.contentWindow, lista = new w.DataTransfer();
        lista.items.add(new w.File([texto], nombre, { type: "text/csv" }));
        q("#importar").open = true;
        q("#id_archivo").files = lista.files;
    };
    const DATOS = ["Autobús", "A pie", "", "Autobús", "Bicicleta, propia", "Autobús", "A pie"];
    let escrita, direccion;

    const casos = [
        ["Escribir las filas crea la tabla y las barras", async () => {
            await abrir(RUTA);
            escribir("#id_variable", "Transporte");
            escribir("#id_datos", DATOS.join("\n"));
            igual(q("[data-recuento]").textContent, "7 observaciones, 1 en blanco (dato ausente)", "recuento");
            igual(getComputedStyle(q(".estadistica-escala")).display, "none", "el orden solo se pide en ordinal");
            q('[name="tipo"][value="nominal"]').click();
            await pulsar("[data-calculo]");
            escrita = lectura();
            igual(escrita.tabla[1], ["Autobús", "3", "1/2", "50.00 %"], "primera fila");
            const [mayor, segunda, menor] = escrita.barras.map(b => b[1]);
            esperar(Math.abs(mayor - 3 * menor) <= 3 && Math.abs(segunda - 2 * menor) <= 3, `barras sin proporción: ${mayor}, ${segunda}, ${menor}`);
            esperar(q("#resolucion-aviso").dataset.estado === "guardada", "no se guardó");
            direccion = `${RUTA}?resolucion=${q("[name=resolucion]").value}`;
        }],
        ["Importar el mismo conjunto da la misma tabla y la misma gráfica", async () => {
            await abrir(RUTA);
            elegirArchivo("folio;Transporte\r\n" + DATOS.map((d, i) => `${i + 1};${d}\r\n`).join(""));
            await pulsar('[name="accion"][value="previsualizar"]');
            igual(todos(".estadistica-previa thead strong").map(e => e.textContent), ["folio", "Transporte"], "columnas");
            esperar(q(".estadistica-previa").textContent.includes("punto y coma (detectado)"), "no dice el separador");
            q('[name="columna"][value="1"]').click();
            await pulsar('[name="accion"][value="usar"]');
            igual([q("#id_variable").value, q("#id_datos").value], ["Transporte", DATOS.join("\n") + "\n"], "columna copiada");
            q('[name="tipo"][value="nominal"]').click();
            await pulsar("[data-calculo]");
            igual(lectura(), escrita, "escrita e importada");
            igual(q("#resolucion-aviso").dataset.estado, "existente", "es la misma resolución");
        }],
        ["Un CSV ambiguo pregunta el separador y conserva el archivo", async () => {
            await abrir(RUTA);
            elegirArchivo("7,5\n8,2\n");
            q('[name="encabezado"][value="no"]').click();
            await pulsar('[name="accion"][value="previsualizar"]');
            const aviso = q("#importar .alert");
            esperar(q("#importar").open && aviso.textContent.includes("más de una forma"), "no pregunta");
            await pausa(100);
            igual(frame.contentDocument.activeElement === aviso, true, "el error recibe el foco");
            q("#id_separador").value = "ninguno";
            await pulsar('[name="accion"][value="previsualizar"]');
            igual(todos(".estadistica-previa tbody td").map(e => e.textContent), ["7,5", "8,2"], "una sola columna");
        }],
        ["El orden ordinal se arma con fichas y falta si no se escribe", async () => {
            await abrir(RUTA);
            escribir("#id_variable", "Nivel");
            escribir("#id_datos", "Alto\nBajo\nMedio\nAlto");
            q('[name="tipo"][value="ordinal"]').click();
            await pulsar("[data-calculo]");
            await pausa(100);
            igual(frame.contentDocument.activeElement.id, "id_escala", "el foco va al orden");
            const ficha = texto => todos(".estadistica-ficha").find(f => f.textContent === texto);
            for (const nivel of ["Bajo", "Medio", "Alto"]) { ficha(nivel).focus(); ficha(nivel).click(); }
            igual(q("#id_escala").value, "Bajo\nMedio\nAlto", "orden");
            esperar(q("[data-fichas]").hidden, "las fichas siguen al terminar");
            await pulsar("[data-calculo]");
            igual(todos(".estadistica-tabla tbody th").map(e => e.textContent), ["Bajo", "Medio", "Alto"], "filas en orden");
        }],
        ["Los colores se pintan sin contar, se guardan, se reabren y se restauran", async () => {
            await abrir(direccion);
            const pintados = () => todos(".estadistica-barra").map(b => getComputedStyle(b).backgroundColor);
            const guardado = async () => {
                for (let i = 0; i < 50 && !q("[data-colores-estado]").textContent.startsWith("Colores guardados"); i++) await pausa(60);
                igual(q("[data-colores-estado]").textContent, "Colores guardados con esta tabla.", "no se guardó");
            };
            const elegir = (s, valor) => { escribir(s, valor); q(s).dispatchEvent(new frame.contentWindow.Event("change", { bubbles: true })); };
            const original = pintados(), tabla = lectura().tabla, pagina = frame.contentDocument;
            q("#colores").open = true;
            esperar(q("[data-aplicar]").hidden, "con JavaScript no hace falta «Aplicar»");
            q('[name="paleta"][value="accesible"]').click();
            igual(pintados(), Array(3).fill("rgb(0, 114, 178)"), "un solo color de la paleta");
            q('[name="modo"][value="categorias"]').click();
            igual(pintados(), ["rgb(0, 114, 178)", "rgb(230, 159, 0)", "rgb(0, 158, 115)"], "uno por categoría");
            elegir("#color-1", "#ff0000");
            igual(pintados()[1], "rgb(255, 0, 0)", "color propio");
            esperar(!q('[name="quitar"][value="1"]').hidden, "no se puede quitar");
            await guardado();
            esperar(pagina === frame.contentDocument, "la página se recargó");
            igual(lectura().tabla, tabla, "la tabla cambió");
            await abrir(direccion);
            igual(pintados(), ["rgb(0, 114, 178)", "rgb(255, 0, 0)", "rgb(0, 158, 115)"], "reapertura");
            q("#colores").open = true;
            q('[name="quitar"][value="1"]').click();
            igual(pintados()[1], "rgb(230, 159, 0)", "vuelve al de la paleta");
            igual(frame.contentDocument.activeElement.id, "color-1", "el foco no se pierde");
            q('[name="restaurar"]').click();
            igual(pintados(), original, "restaurar");
            await guardado();
            await abrir(direccion);
            igual(pintados(), original, "restaurado al reabrir");
        }],
        ["Exportar con el guardado de color demorado o fallido usa la última paleta y conserva el texto", async () => {
            await abrir(direccion);
            const w = frame.contentWindow, real = w.fetch.bind(w), orden = [];
            let falla = true;
            w.fetch = async (...args) => {
                await pausa(700);
                if (falla) return new w.Response("Cuaderno ocupado.", { status: 409 });
                const respuesta = await real(...args);
                orden.push("guardado");
                return respuesta;
            };
            const texto = "Texto escrito antes de exportar.";
            q("#id_interpretacion").value = texto;
            q("#colores").open = true;
            q('[name="paleta"][value="informe"]').click();
            q('[name="paleta"][value="presentacion"]').click();
            q('[data-interpretacion] [value="pdf"]').click();
            await pausa(2600);
            esperar(frame.contentWindow === w && w.location.search.includes("resolucion="), "salió aunque el guardado falló");
            esperar(q("[data-colores-estado]").textContent.includes("no se guardaron"), "no lo dice");
            igual(q("#id_interpretacion").value, texto, "se perdió el texto");
            const enlace = () => q('#resolucion-aviso a[href*="exportar"]');
            enlace().click();
            await pausa(1200);
            esperar(w.location.pathname === RUTA, "el enlace salió sin guardar");
            falla = false;
            w.addEventListener("submit", () => orden.push("envío"));
            await pulsar('[data-interpretacion] [value="pdf"]');
            esperar(orden.indexOf("guardado") >= 0, `no se reintentó: ${orden}`);
            esperar(frame.contentWindow.location.pathname === "/resoluciones/exportar/", "no llegó al PDF");
            await abrir(direccion);
            igual(todos(".estadistica-barra").map(b => getComputedStyle(b).backgroundColor), Array(3).fill("rgb(31, 120, 224)"), "paleta vieja");
            igual(q("#id_interpretacion").value, texto, "interpretación");
            // Demorado y sin fallar: el enlace directo también espera.
            const otra = frame.contentWindow, envio = otra.fetch.bind(otra);
            let terminado = false;
            otra.fetch = async (...args) => { await pausa(900); const r = await envio(...args); terminado = true; return r; };
            q("#colores").open = true;
            q('[name="paleta"][value="accesible"]').click();
            await pulsar('#resolucion-aviso a[href*="exportar"]');
            esperar(terminado, "exportó antes de guardar");
            await abrir(direccion);
            q("#colores").open = true;
            q('[name="restaurar"]').click();
            await pausa(500);
        }],
        ["Sin JavaScript, Aplicar, Quitar y Restaurar conservan el borrador sin archivarlo", async () => {
            const sinJs = document.createElement("iframe");
            sinJs.setAttribute("sandbox", "allow-same-origin allow-forms");
            sinJs.style.cssText = "width:1280px;height:800px";
            document.body.append(sinJs);
            const p = s => sinJs.contentDocument.querySelector(s);
            const navegar = accion => new Promise((resolve, reject) => {
                const plazo = setTimeout(() => reject(new Error("sin respuesta")), 15000);
                sinJs.onload = () => { clearTimeout(plazo); resolve(); };
                accion();
            });
            const archivada = async () => {
                await abrir(direccion);
                return q("#id_interpretacion").value;
            };
            const nota = await archivada(), borrador = "Borrador aún sin guardar.\nSegunda línea.";
            await navegar(() => { sinJs.src = direccion; });
            p("#id_interpretacion").value = borrador;
            p("#colores").open = true;
            const color = () => getComputedStyle(p(".estadistica-barra")).backgroundColor;
            const original = color();
            p('[name="paleta"][value="impresion"]').click();
            await navegar(() => p("[data-aplicar]").click());
            igual([p("#id_interpretacion").value, color()], [borrador, "rgb(85, 85, 85)"], "Aplicar");
            p("#color-0").value = "#ff0000";
            await navegar(() => p("[data-aplicar]").click());
            igual(color(), "rgb(255, 0, 0)", "color propio");
            await navegar(() => p('[name="quitar"][value="0"]').click());
            igual([p("#id_interpretacion").value, color()], [borrador, "rgb(85, 85, 85)"], "Quitar");
            await navegar(() => p('[name="restaurar"]').click());
            igual([p("#id_interpretacion").value, color()], [borrador, original], "Restaurar");
            sinJs.remove();
            igual(await archivada(), nota, "se archivó sin pedirlo");
        }],
        ["Sin JavaScript, si la ficha cambia al repintar solo vuelve el texto, sin acciones", async () => {
            // Ficha recién creada: es la última, así que la que la sustituya recibe su número.
            await abrir(RUTA);
            q("#id_variable").value = "Ficha que se sustituye";
            q('[name="tipo"][value="nominal"]').click();
            q("#id_datos").value = "Sí\nNo\nSí";
            await pulsar("[data-calculo]");
            const propia = `${RUTA}?resolucion=${q("#form-interpretacion [name=resolucion]").value}`;
            const sinJs = document.createElement("iframe");
            sinJs.setAttribute("sandbox", "allow-same-origin allow-forms");
            sinJs.style.cssText = "width:1280px;height:800px";
            document.body.append(sinJs);
            const p = s => sinJs.contentDocument.querySelector(s);
            const navegar = accion => new Promise((resolve, reject) => {
                const plazo = setTimeout(() => reject(new Error("sin respuesta")), 15000);
                sinJs.onload = () => { clearTimeout(plazo); resolve(); };
                accion();
            });
            await navegar(() => { sinJs.src = propia; });
            p("#id_interpretacion").value = "Borrador 814.";
            await fetch("/__pruebas/reemplazar");
            await navegar(() => p("[data-aplicar]").click());
            igual(p("#id_interpretacion").value, "Borrador 814.", "se perdió el texto");
            esperar(p('[role="alert"]').textContent.includes("se eliminó"), "no lo explica");
            esperar(p("#id_interpretacion").readOnly, "el texto se puede editar sin ficha");
            for (const s of ["#resolucion-aviso", "#form-interpretacion", 'a[href*="resolucion="]', '[name="ids"]', '[name="marca"]',
                             "[data-colores]", "#resultado .estadistica-barra"])
                esperar(!p(s), `quedó ${s}`);
            sinJs.remove();
            await abrir(propia);
            igual(q("#id_interpretacion").value, "Nota vigente 963.", "la ficha nueva cambió");
        }],
        ["La interpretación se guarda, se reabre y avisa si cambian los datos", async () => {
            await abrir(direccion);
            q("#id_interpretacion").value = "Primera línea.\nSegunda línea.";
            await pulsar("[data-interpretacion] .btn-secondary");
            igual(frame.contentWindow.location.hash, "#interpretacion", "vuelve a su sección");
            igual(q("#id_interpretacion").value, "Primera línea.\nSegunda línea.", "texto");
            igual(lectura(), escrita, "la tabla no cambió");
            escribir("#id_datos", "otra");
            igual(q("#resultado").dataset.resultado, "desactualizado", "aviso de cambio");
        }],
    ];
    for (const estilo of ["estudio", "minimalista", "chocolab", "belugacalc", "heyalgb"]) for (const tema of ["light", "dark"]) {
        casos.push([`${estilo} · ${tema}: cabe de 320 a 1440 px y los números siguen a su línea`, async () => {
            localStorage.setItem("pygebra-estilo", estilo);
            localStorage.setItem("pygebra-tema", tema);
            frame.style.width = "1280px";
            await abrir(direccion);
            const raiz = frame.contentDocument.documentElement;
            esperar(raiz.dataset.estilo === estilo && raiz.dataset.theme === tema, "apariencia incorrecta");
            const letra = s => { const e = getComputedStyle(q(s)); return [e.fontSize, e.lineHeight, e.paddingTop]; };
            igual(letra("[data-numeros]"), letra("#id_datos"), "números y líneas");
            const barra = getComputedStyle(q(".estadistica-barra")).backgroundColor;
            esperar(barra !== getComputedStyle(q("#resultado .panel-final")).backgroundColor && barra !== "rgba(0, 0, 0, 0)", "la barra no se ve");
            for (const ancho of [320, 390, 820, 1280, 1440]) {
                frame.style.width = `${ancho}px`;
                for (let t = 0; t < 20 && (t < 1 || raiz.scrollWidth > raiz.clientWidth + 1); t++) await pausa(60);
                esperar(raiz.scrollWidth <= raiz.clientWidth + 1, `${ancho} px: la página se desplaza en horizontal`);
                const tarjeta = q("#resultado .panel-final").getBoundingClientRect();
                for (const pieza of todos(".estadistica-valor, .estadistica-rotulo, .estadistica-grafica, #resultado .table-wrap, .estadistica-acciones .btn")) {
                    const caja = pieza.getBoundingClientRect();
                    esperar(caja.left >= tarjeta.left - 0.5 && caja.right <= tarjeta.right + 0.5, `${ancho} px: ${pieza.className} sale de la tarjeta`);
                }
            }
        }]);
    }

    localStorage.clear();
    localStorage.setItem("pygebra-sonido", "off");
    let pasaron = 0;
    for (const [nombre, prueba] of casos) {
        const fila = document.createElement("li");
        try { await prueba(); pasaron++; fila.textContent = `PASS · ${nombre}`; }
        catch (error) { fila.textContent = `FAIL · ${nombre}: ${error.message}`; }
        document.querySelector("#resultados").append(fila);
    }
    document.querySelector("#total").textContent = `${pasaron}/${casos.length} pruebas DOM correctas`;
})();

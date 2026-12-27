/* Etiquetas con caracteres que no se ven, en DOM real: lo que cuenta el navegador bajo el cuadro y lo que
   ofrece para ordenar es lo que después muestra la tabla, se escriba, se inserte o llegue de un CSV. */
(async () => {
    "use strict";
    const RUTA = "/estadistica/frecuencias/";
    const SI = "S\u00ed", SI_NFD = "Si\u0301", ZW = "\u200b", BOM = "\ufeff";
    const PROGRAMADORA = "\u{1f469}\u200d\u{1f4bb}";
    const frame = document.createElement("iframe");
    frame.style.cssText = "width:1280px;height:800px";
    document.body.append(frame);
    const cargar = accion => new Promise((resolve, reject) => {
        const plazo = setTimeout(() => reject(new Error("la página no terminó de cargar")), 15000);
        frame.onload = () => { clearTimeout(plazo); resolve(frame.contentDocument); };
        accion();
    });
    const abrir = () => cargar(() => { frame.src = RUTA; });
    const esperar = (condicion, detalle) => { if (!condicion) throw new Error(detalle); };
    const igual = (a, b, detalle) => esperar(JSON.stringify(a) === JSON.stringify(b), `${detalle}: ${JSON.stringify(a)} != ${JSON.stringify(b)}`);
    const q = s => frame.contentDocument.querySelector(s);
    const todos = s => [...frame.contentDocument.querySelectorAll(s)];
    const escribir = (s, valor) => { q(s).value = valor; q(s).dispatchEvent(new frame.contentWindow.Event("input", { bubbles: true })); };
    const pulsar = s => cargar(() => q(s).click());
    const elegirTipo = tipo => q(`[name="tipo"][value="${tipo}"]`).click();
    const recuento = () => q("[data-recuento]").textContent;
    const fichas = () => q("[data-fichas]").hidden ? [] : todos(".estadistica-ficha").map(f => f.textContent);
    const pulsarFichas = () => { for (let i = fichas().length; i > 0; i -= 1) todos(".estadistica-ficha")[0].click(); };
    // De cada fila: valor, frecuencia, porcentaje y, si las hay, acumulada y porcentaje acumulado.
    const filas = () => todos(".estadistica-tabla tbody tr").map(tr => {
        const [valor, frecuencia, , ...resto] = [...tr.children].map(c => c.textContent);
        return [valor, frecuencia, ...resto];
    });
    const resumen = () => q(".estadistica-denominador").textContent.replace(/\s+/g, " ").trim();
    const elegirArchivo = texto => {
        const w = frame.contentWindow, lista = new w.DataTransfer();
        lista.items.add(new w.File([texto], "datos.csv", { type: "text/csv" }));
        q("#importar").open = true;
        q("#id_archivo").files = lista.files;
    };

    const casos = [
        ["Escrito a mano en ordinal: recuento, fichas y tabla coinciden", async () => {
            await abrir();
            escribir("#id_variable", "Acuerdo");
            elegirTipo("ordinal");
            escribir("#id_datos", [SI_NFD + ZW, ZW, "\x85", BOM + "No", SI, "", "No" + ZW, "\x1c\u00a0"].join("\n"));
            igual(recuento(), "8 observaciones, 4 en blanco (datos ausentes)", "recuento");
            igual(fichas(), [SI, "No"], "fichas");
            pulsarFichas();
            igual([q("#id_escala").value, fichas()], [`${SI}\nNo`, []], "orden armado con las fichas");
            escribir("#id_escala", q("#id_escala").value + "\nTal vez" + ZW);
            await pulsar("[data-calculo]");
            esperar(q("#resultado"), `no hay tabla: ${q(".errorlist, .field-error, [role=alert]")?.textContent}`);
            igual(filas(), [[SI, "2", "50.00 %", "2", "50.00 %"], ["No", "2", "50.00 %", "4", "100.00 %"]], "tabla");
            igual(resumen(), "n = 4 observaciones válidas de 8; 4 en blanco, que no entran en los porcentajes. Variable ordinal.", "denominador");
            esperar(q("#resultado").textContent.includes("Sin observaciones: Tal vez."), "no dice el nivel sin observaciones");
            igual(recuento(), "8 observaciones, 4 en blanco (datos ausentes)", "recuento al volver");
        }],
        ["Inserción nativa de varias líneas: lo distinto sigue distinto", async () => {
            await abrir();
            escribir("#id_variable", "Respuesta");
            elegirTipo("nominal");
            q("#id_datos").focus();
            frame.contentDocument.execCommand("insertText", false,
                [SI, SI_NFD + ZW, ZW, "01", "1", PROGRAMADORA, `a${ZW}b`, "ab"].join("\n"));
            igual(recuento(), "8 observaciones, 1 en blanco (dato ausente)", "recuento");
            igual(fichas(), [SI, "01", "1", PROGRAMADORA, `a${ZW}b`, "ab"], "valores distintos");
            await pulsar("[data-calculo]");
            igual(filas().map(f => [f[0], f[1]]), [[SI, "2"], ["01", "1"], ["1", "1"], [PROGRAMADORA, "1"], [`a${ZW}b`, "1"], ["ab", "1"]], "tabla");
            igual(resumen(), "n = 7 observaciones válidas de 8; 1 en blanco, que no entra en los porcentajes. Variable nominal.", "denominador");
        }],
        ["CSV: la vista previa, la columna copiada y la tabla ya vienen normalizadas", async () => {
            await abrir();
            elegirArchivo(BOM + ["id;Respuesta", `1;${SI_NFD}${ZW}`, `2;${ZW}`, `3;${BOM}No`, `4;${SI}`, "5;"].join("\r\n") + "\r\n");
            await pulsar('[name="accion"][value="previsualizar"]');
            igual(todos(".estadistica-previa tbody tr").map(tr => tr.children[1].textContent), [SI, "en blanco", "No", SI, "en blanco"], "vista previa");
            esperar(todos(".estadistica-previa small")[1].textContent.includes("2 valores distintos, 2 en blanco"), "recuento de la columna");
            q('[name="columna"][value="1"]').click();
            await pulsar('[name="accion"][value="usar"]');
            igual(q("#id_datos").value, `${SI}\n\nNo\n${SI}\n\n`, "columna copiada");
            igual(recuento(), "5 observaciones, 2 en blanco (datos ausentes)", "recuento");
            elegirTipo("ordinal");
            igual(fichas(), [SI, "No"], "fichas");
            pulsarFichas();
            await pulsar("[data-calculo]");
            igual(filas(), [[SI, "2", "66.67 %", "2", "66.67 %"], ["No", "1", "33.33 %", "3", "100.00 %"]], "tabla");
        }],
        ["Controles: tabulador, nivel repetido y categoría ya escrita", async () => {
            await abrir();
            escribir("#id_variable", "Control");
            elegirTipo("ordinal");
            escribir("#id_datos", `${SI}\nNo`);
            escribir("#id_escala", SI_NFD + ZW);
            igual(fichas(), ["No"], "lo ya ordenado no se vuelve a ofrecer");
            escribir("#id_escala", `${SI}\n${SI_NFD}\nNo`);
            await pulsar("[data-calculo]");
            esperar(!q("#resultado") && frame.contentDocument.body.textContent.includes("Hay categorías repetidas"), "no dice que se repiten");
            elegirTipo("nominal");
            escribir("#id_datos", `a\t${ZW}\nb`);
            await pulsar("[data-calculo]");
            esperar(!q("#resultado") && frame.contentDocument.body.textContent.includes("tiene tabuladores"), "no rechaza el tabulador");
        }],
        ["Lo que solo un Unicode más nuevo iguala: las fichas dan una escala que el servidor acepta", async () => {
            const suelta = "\u{105d2}\u0307", junta = "\u{105c9}";
            await abrir();
            escribir("#id_variable", "Escritura");
            elegirTipo("ordinal");
            escribir("#id_datos", `${suelta}\n${junta}`);
            igual(fichas(), [suelta, junta], "fichas");
            pulsarFichas();
            await pulsar("[data-calculo]");
            esperar(q("#resultado"), "el servidor no acepta la escala armada con las fichas");
            igual(filas().map(f => [f[0], f[1]]), [[suelta, "1"], [junta, "1"]], "tabla");
        }],
        ["CSV: un invisible no esconde un tabulador de una celda", async () => {
            await abrir();
            escribir("#id_variable", "Control");
            elegirTipo("nominal");
            elegirArchivo(BOM + `V,K\r\n"${ZW}\tB",o\r\n`);
            q("#id_separador").value = "coma";
            await pulsar('[name="accion"][value="previsualizar"]');
            q('[name="columna"][value="0"]').click();
            await pulsar('[name="accion"][value="usar"]');
            igual(q("#id_datos").value, `${ZW}\tB\n`, "columna copiada");
            await pulsar("[data-calculo]");
            esperar(!q("#resultado") && frame.contentDocument.body.textContent.includes("tiene tabuladores"), "no rechaza el tabulador");
        }],
    ];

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

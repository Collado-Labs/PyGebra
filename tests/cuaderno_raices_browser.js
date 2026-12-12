/* Formularios de producción, SQLite temporal y las trazas de Plotly local. */
(async () => {
    "use strict";
    const q = (w, s) => w.document.querySelector(s);
    const grafica = w => q(w, "#raices-grafica");
    const pausa = ms => new Promise(r => setTimeout(r, ms));
    const ok = (condicion, mensaje) => { if (!condicion) throw new Error(mensaje); };
    const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    const esperar = async (condicion, mensaje) => {
        const fin = Date.now() + 12000;
        while (!condicion()) {
            ok(Date.now() < fin, mensaje);
            await pausa(40);
        }
    };
    const navegar = async (frame, accion) => {
        const cargada = new Promise(r => frame.addEventListener("load", r, { once: true }));
        accion();
        await Promise.race([cargada, pausa(15000).then(() => { throw new Error("La página no cargó"); })]);
        return frame.contentWindow;
    };
    const consultar = () => fetch("/__pruebas/casos").then(r => r.json());
    const casos = await consultar();
    const solicitudes = w => w.performance.getEntriesByType("resource")
        .filter(r => new URL(r.name).pathname.endsWith("/grafica/")).length;
    async function comprobarSerie(w, caso) {
        const g = grafica(w);
        await esperar(() => g?.data?.[0]?.x?.length === 801, "Plotly no recibió las 801 muestras");
        ok(!g.hidden && g.querySelector(".scatterlayer .trace"), "Curva Plotly visible");
        ok(igual(g.data[0].x, caso.grafica.x), "Abscisas en Plotly distintas de SQLite");
        ok(igual(g.data[0].y, caso.grafica.y), "Ordenadas en Plotly distintas de SQLite");
        ok(igual(g._fullLayout.xaxis.range, caso.grafica.intervalo), "Encuadre visible distinto del archivado");
        ok(g.data[0].connectgaps === false, "La curva no une huecos de dominio");
        ok(solicitudes(w) === 0, "Se solicitó una serie al endpoint de gráficas");
        return g;
    }
    const pruebas = [
        ...[
            ["biseccion", { a: "1.00", b: "2", funcion: " x² - 2 " }],
            ["regla-falsa", { a: "1e0", b: "2.00", precision: "0,01%" }],
            ["newton-raphson", { x0: "1", precision: "", max_iteraciones: "" }],
            ["secante", { x0: "1.00", x1: "2.0", max_iteraciones: "0200" }],
            ["secante", { x0: "1", x1: "2" }, true],
        ].map(([nombre, campos, anterior]) => [`Ver conserva la entrada y la ficha · ${nombre}${anterior ? " (sesión anterior)" : ""}`, async frame => {
            const claveHistorial = `pygebra-raices-historial-${nombre.replace("-", "_")}`;
            sessionStorage.removeItem(claveHistorial);
            let w = await navegar(frame, () => { frame.src = casos[nombre].post; });
            const formulario = () => q(w, "#raices-form");
            const id = () => q(w, "#resolucion-aviso [name=ids]").value;
            const resolver = () => navegar(frame, () => q(w, "[data-calculo]").click());
            for (const [clave, valor] of Object.entries({ funcion: "x^2 = 2", ...campos })) {
                formulario().elements[clave].value = valor;
            }
            const entrada = () => [...new w.FormData(formulario())].filter(([k]) => k !== "csrfmiddlewaretoken");
            const original = entrada();
            w = await resolver();
            const primera = id();
            if (anterior) {
                const registros = JSON.parse(sessionStorage.getItem(claveHistorial));
                delete registros[0].literales;
                sessionStorage.setItem(claveHistorial, JSON.stringify(registros));
            }
            (formulario().elements.a || formulario().elements.x0).value = "1.25";
            w = await resolver();
            ok(id() !== primera, "Cambiar el punto debe crear otra ficha");
            const ver = q(w, "#raices-historial button");
            ok(ver.getAttribute("aria-label").startsWith("Ver la ejecución con "), "Falta identificar la ejecución");
            let reenviada;
            formulario().addEventListener("submit", () => { reenviada = entrada(); });
            w = await navegar(frame, () => ver.click());
            ok(igual(reenviada, original), "Ver alteró los campos del POST");
            ok(id() === primera && q(w, "#resolucion-aviso").dataset.estado === "existente", "Ver duplicó la ficha");
            const filas = w.document.querySelectorAll("#raices-historial [data-raices-grupo]");
            ok(filas.length === 2 && filas[0].ariaCurrent === "true" && !filas[1].ariaCurrent, "Fila actual incorrecta");
        }]),
        ["Regla Falsa recién calculada usa el encuadre archivado", async frame => {
            const caso = casos["regla-falsa"];
            let w = await navegar(frame, () => { frame.src = caso.post; });
            for (const [clave, valor] of Object.entries(caso.campos)) {
                const campo = q(w, `[name="${clave}"]`);
                campo.value = valor;
            }
            w = await navegar(frame, () => q(w, "[data-calculo]").click());
            const g = await comprobarSerie(w, caso);
            ok(igual(g.layout.xaxis.range, [.75, 2.25]), "Encuadre de Regla Falsa sin el margen inicial");
            ok(caso.resumen.startsWith("x ≈ 1.414201"), "El resumen pierde xr");
        }],
        ...["regla-falsa", "biseccion", "newton-raphson", "secante", "centinela"].map(nombre =>
            [`Reapertura y zoom local · ${nombre}`, async frame => {
                const caso = casos[nombre];
                const w = await navegar(frame, () => { frame.src = caso.url; });
                const g = await comprobarSerie(w, caso);
                await esperar(() => q(w, "#grafica-estado").textContent.startsWith("Gráfica archivada"),
                    "Falta indicar la procedencia histórica");
                if (nombre === "newton-raphson") {
                    ok(caso.resultado.clasificacion === "aproximacion_sin_certificar", "Se necesita un caso sin raíz certificada");
                    q(w, "#iteracion-siguiente").click();
                    const paso = caso.resultado.iteraciones[0];
                    await esperar(() => g.data[2].x[1] === paso.siguiente, "Tangente histórica ausente");
                }
                if (nombre === "biseccion") ok(g.data[0].y.includes(null), "Se perdió la discontinuidad");
                if (nombre === "centinela") {
                    ok(g.data[0].y[397] === 314159 && g.data[0].y[398] === null, "Centinela o nulo ausente");
                    ok(g.data[2].x.includes(caso.resultado.iteraciones[0].xr), "Secante histórica ausente");
                    const campo = q(w, "#id_funcion");
                    campo.value = "2*x";
                    campo.dispatchEvent(new w.Event("input", { bubbles: true }));
                }
                await w.Plotly.relayout(g, { "xaxis.range": [1.1, 1.3] });
                await pausa(450);
                ok(igual(g.data[0].x, caso.grafica.x) && igual(g.data[0].y, caso.grafica.y), "Zoom sustituyó muestras");
                ok(solicitudes(w) === 0, "Zoom histórico solicitó una serie");
                q(w, "#grafica-restablecer").click();
                await esperar(() => igual(g.layout.xaxis.range, caso.grafica.intervalo), "Vista inicial histórica no restaurada");
                const despues = (await consultar())[nombre];
                ok(despues.id === caso.id && despues.huella === caso.huella && despues.sha256 === caso.sha256,
                    "La lectura alteró ID, huella o documento");
            }]),
        ...["ausente", "invalida"].map(nombre => [`Serie histórica ${nombre}`, async frame => {
            const w = await navegar(frame, () => { frame.src = casos[nombre].url; });
            await esperar(() => q(w, "#grafica-estado").textContent.includes("muestras archivadas"), "Falta aviso");
            await pausa(450);
            ok(grafica(w).hidden && !grafica(w).data && solicitudes(w) === 0, "Se presentó una curva regenerada");
            ok(q(w, "#resultado [data-iteracion]"), "El procedimiento sigue disponible");
        }]),
    ];
    let aprobadas = 0;
    for (const [nombre, ejecutar] of pruebas) {
        const frame = document.createElement("iframe");
        frame.style.cssText = "width:1300px;height:850px";
        document.body.append(frame);
        const li = document.createElement("li");
        try {
            await ejecutar(frame);
            aprobadas++;
            li.textContent = `OK · ${nombre}`;
        } catch (error) {
            li.textContent = `FALLO · ${nombre} · ${error.message}`;
        } finally {
            frame.remove();
            document.getElementById("resultados").append(li);
        }
    }
    document.getElementById("total").textContent = `${aprobadas}/${pruebas.length}`;
})();

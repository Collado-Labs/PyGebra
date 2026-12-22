/* Ayudas de la tabla de frecuencias: números de línea, recuento, fichas para ordenar y borrador de la
   interpretación. Nada de esto es necesario para calcular ni para guardar. */
(() => {
    "use strict";
    const datos = document.querySelector("#id_datos");
    if (datos) {
        const numeros = document.querySelector("[data-numeros]");
        const recuento = document.querySelector("[data-recuento]");
        const fichas = document.querySelector("[data-fichas]");
        const escala = document.querySelector("#id_escala");
        const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
        // La misma lectura que el servidor: el último salto termina la línea, no añade otra vacía.
        const celdas = texto => {
            const lineas = texto.split("\n");
            if (lineas.at(-1) === "") lineas.pop();
            return lineas.map(linea => linea.trim());
        };
        const desplazar = () => { numeros.scrollTop = datos.scrollTop; };
        function ordenar(valores) {
            const puestos = new Set(celdas(escala.value));
            const faltan = [...new Set(valores)].filter(valor => valor && !puestos.has(valor));
            fichas.replaceChildren();
            // Con decenas de valores distintos no es una escala: las fichas estorbarían.
            fichas.hidden = !faltan.length || faltan.length > 20;
            if (fichas.hidden) return;
            const titulo = document.createElement("span");
            titulo.className = "plantillas-titulo";
            titulo.textContent = "Añadir en orden";
            fichas.append(titulo, ...faltan.map(valor => {
                const ficha = document.createElement("button");
                ficha.type = "button";
                ficha.className = "estadistica-ficha";
                ficha.textContent = valor;
                ficha.addEventListener("click", () => {
                    const previo = celdas(escala.value).filter(Boolean);
                    escala.value = [...previo, valor].join("\n");
                    escala.dispatchEvent(new Event("input", { bubbles: true }));
                    (fichas.querySelector("button") || escala).focus();
                });
                return ficha;
            }));
        }
        function actualizar() {
            const lista = celdas(datos.value);
            const blancos = lista.filter(celda => !celda).length;
            numeros.hidden = recuento.hidden = !lista.length;
            numeros.textContent = lista.map((_, i) => i + 1).join("\n") + "\n\n";
            recuento.textContent = plural(lista.length, "observación", "observaciones") +
                (blancos ? `, ${plural(blancos, "en blanco (dato ausente)", "en blanco (datos ausentes)")}` : "");
            ordenar(lista);
            desplazar();
        }
        datos.addEventListener("input", actualizar);
        datos.addEventListener("scroll", desplazar);
        escala.addEventListener("input", () => ordenar(celdas(datos.value)));
        window.addEventListener("pageshow", actualizar);
        actualizar();
    }

    // Añadir a un ejercicio: con JavaScript se envía sin salir de la hoja, para que un rechazo (la ficha
    // de esta página se eliminó) no se lleve el texto escrito. Sin JavaScript, el formulario abre otra pestaña.
    document.addEventListener("submit", async event => {
        const envio = event.target;
        if (!envio.matches?.("[data-anadir-ficha]") || event.defaultPrevented) return;
        event.preventDefault();
        const datos = new FormData(envio, event.submitter || undefined);
        try {
            const respuesta = await fetch(envio.action, { method: "POST", body: datos, credentials: "same-origin" });
            const destino = new URL(respuesta.url);
            if (!respuesta.ok) throw new Error(respuesta.status);
            if (destino.searchParams.get("hecho") !== "ficha_reemplazada") {
                location.assign(destino.href + (destino.searchParams.has("tras") ? "#resultado" : ""));
                return;
            }
        } catch {
            envio.removeAttribute("data-anadir-ficha");
            envio.removeAttribute("target");
            envio.requestSubmit();
            return;
        }
        const aviso = Object.assign(document.createElement("p"), { className: "alert error", textContent:
            "No se añadió nada: la ficha de esta página se eliminó. Lo que escribiste sigue aquí; cópialo si lo necesitas." });
        aviso.setAttribute("role", "alert");
        envio.closest(".resolucion-aviso-cuerpo").append(aviso);
    });

    const formulario = document.querySelector("[data-interpretacion]");
    if (formulario) {
        const texto = formulario.elements.interpretacion;
        let enviado = false;
        formulario.addEventListener("submit", () => { enviado = true; });
        window.addEventListener("pageshow", () => { enviado = false; });

        // El borrador vive solo en esta pestaña: sobrevive a ir a exportar y volver, sin guardarse en el cuaderno.
        // La marca, no el número: el número de una ficha borrada vuelve a usarse.
        const marca = formulario.elements.marca.value;
        const clave = `pygebra-borrador-${marca}`;
        const recordar = () => {
            if (!marca) return;
            try {
                if (texto.value.trim() === texto.defaultValue.trim()) sessionStorage.removeItem(clave);
                else sessionStorage.setItem(clave, texto.value);
            } catch { /* sin almacenamiento, queda el aviso al salir */ }
        };
        texto.addEventListener("input", recordar);
        try {
            const borrador = marca ? sessionStorage.getItem(clave) : null;
            if (borrador !== null && borrador.trim() !== texto.defaultValue.trim()) {
                texto.value = borrador;
                formulario.querySelector("[data-borrador]").hidden = false;
            } else sessionStorage.removeItem(clave);
        } catch { /* ídem */ }
        // Sin JavaScript el enlace abre otra pestaña para no perder el texto; con borrador guardado no hace falta.
        document.addEventListener("click", event => {
            const enlace = event.target.closest?.("[data-exportar-guardado]");
            if (!enlace) return;
            try { sessionStorage.length; } catch { return; }
            enlace.removeAttribute("target");
            enviado = true;
        });
        window.addEventListener("beforeunload", event => {
            if (!enviado && texto.value !== texto.defaultValue) event.preventDefault();
        });
    }
})();

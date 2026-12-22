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

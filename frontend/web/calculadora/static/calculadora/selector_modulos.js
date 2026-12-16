(() => {
    "use strict";

    const selector = document.getElementById("selector-modulos");
    if (!selector?.showModal) return;
    const tarjeta = document.getElementById("otros");
    const abrir = tarjeta.querySelector("button");
    const cabecera = document.querySelector("[data-enlace-otros]");
    const cerrar = selector.querySelector(".selector-modulos-cerrar");

    selector.addEventListener("beforetoggle", () => {
        // La traslación empieza y termina en dirección a la tarjeta, incluso al redimensionar.
        const { left, top, width, height } = tarjeta.getBoundingClientRect();
        selector.style.setProperty("--selector-x", (left + width / 2 - innerWidth / 2) + "px");
        selector.style.setProperty("--selector-y", (top + height / 2 - innerHeight / 2) + "px");
    });

    function destinoDelFragmento() {
        try {
            return document.getElementById(decodeURIComponent(location.hash.slice(1)));
        } catch {
            return null;
        }
    }

    function filaDelSelector(destino) {
        return destino?.classList.contains("modulo-fila") && selector.contains(destino);
    }

    function abrirSelector(invocador) {
        if (selector.open) return;
        invocador.focus({ preventScroll: true });
        selector.showModal();
    }

    function sincronizar() {
        const destino = destinoDelFragmento();
        if (filaDelSelector(destino)) {
            abrirSelector(abrir);
            destino.scrollIntoView({ block: "center", behavior: "instant" });
            (destino.querySelector(".modulo-enlace") || destino).focus({ preventScroll: true });
        } else if (destino === tarjeta) {
            abrirSelector(history.state?.otrosDesde === "cabecera" ? cabecera : abrir);
            cerrar.focus({ preventScroll: true });
        } else if (selector.open) {
            selector.close();
            destino?.focus({ preventScroll: true });
        }
    }

    function abrirDesde(event) {
        if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (selector.open) return;

        const origen = event.currentTarget;
        const destino = destinoDelFragmento();
        if (destino !== tarjeta && !filaDelSelector(destino)) {
            const otrosDesde = origen === cabecera ? "cabecera" : "tarjeta";
            history.pushState({ ...history.state, otrosDesde }, "", "#otros");
        }
        abrirSelector(origen);
    }

    abrir.addEventListener("click", abrirDesde);
    cabecera?.addEventListener("click", abrirDesde);
    cerrar.addEventListener("click", (event) => {
        event.preventDefault();
        selector.close();
    });

    if (!("closedBy" in selector)) {
        // En los navegadores anteriores a closedby, descarta solo un clic completo en el fondo.
        const fuera = (event) => {
            const r = selector.getBoundingClientRect();
            return event.target === selector &&
                (event.clientX < r.left || event.clientX >= r.right ||
                 event.clientY < r.top || event.clientY >= r.bottom);
        };
        let inicioFuera = false;
        selector.addEventListener("pointerdown", (event) => { inicioFuera = fuera(event); });
        selector.addEventListener("pointerup", (event) => {
            if (inicioFuera && fuera(event)) selector.close();
            inicioFuera = false;
        });
    }

    selector.addEventListener("close", () => {
        const destino = destinoDelFragmento();
        if (selector.open || (destino !== tarjeta && !filaDelSelector(destino))) return;
        // Solo se vuelve atrás si este documento creó la entrada al pulsar un abridor.
        if (destino === tarjeta && history.state?.otrosDesde) history.back();
        else history.replaceState(history.state, "", location.pathname + location.search);
    });

    window.addEventListener("pageshow", () => requestAnimationFrame(sincronizar));
    window.addEventListener("hashchange", sincronizar);
})();

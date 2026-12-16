"""El mismo runner que tests.movimiento_browser, sin movimiento reducido (ver tests/navegador.mjs)."""

from tests.movimiento_browser import servir

if __name__ == "__main__":
    servir(8912)

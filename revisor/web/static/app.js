// Sondeo del progreso del paso en ejecución.
(function () {
  const registro = document.getElementById("registro");
  if (!registro) return;
  const slug = registro.dataset.slug;
  const activo = registro.dataset.activo === "true";
  let desde = registro.querySelectorAll("div").length;

  function pintar(lineas) {
    for (const linea of lineas) {
      const div = document.createElement("div");
      div.textContent = linea;
      if (linea.startsWith("✖")) div.className = "err";
      registro.appendChild(div);
    }
    if (lineas.length) registro.scrollTop = registro.scrollHeight;
  }

  async function sondear() {
    try {
      const r = await fetch(`/p/${slug}/progreso?desde=${desde}`);
      const datos = await r.json();
      pintar(datos.lineas || []);
      desde = datos.total ?? desde;
      if (datos.activo) {
        setTimeout(sondear, 1500);
      } else {
        // el paso terminó: recargar para refrescar el estado de los botones
        setTimeout(() => window.location.reload(), 1200);
      }
    } catch (e) {
      setTimeout(sondear, 3000);
    }
  }

  if (activo) sondear();
})();

// Confirmaciones de acciones destructivas.
document.querySelectorAll("form[data-confirmar]").forEach((f) => {
  f.addEventListener("submit", (ev) => {
    if (!confirm(f.dataset.confirmar)) ev.preventDefault();
  });
});

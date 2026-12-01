(function () {
  const panel = document.getElementById("panelPedidosGraphQL");
  if (!panel) return;

  const infoPerfil = document.getElementById("infoPerfilActivo");
  const estadoEl = document.getElementById("estadoGraphQL");
  const listaEl = document.getElementById("listaPedidosGraphQL");
  const btnActualizar = document.getElementById("btnActualizarGraphQL");
  const btnCerrarSesion = document.getElementById("btnCerrarSesion");

  const QUERY_MIS_PEDIDOS = `
    query MisPedidos {
      misPedidos {
        pedidoId
        clienteId
        cantidad
        estado
        total
        producto {
          id
          nombre
          precio
        }
      }
    }
  `;

  function formatoCLP(valor) {
    return new Intl.NumberFormat("es-CL", {
      style: "currency",
      currency: "CLP",
      maximumFractionDigits: 0,
    }).format(Number(valor) || 0);
  }

  async function cargarPedidosGraphQL() {
    let sesion;
    try {
      const respMe = await fetch("/auth/me", { credentials: "same-origin" });
      if (!respMe.ok) {
        panel.style.display = "none";
        return;
      }
      sesion = await respMe.json();
    } catch {
      panel.style.display = "none";
      return;
    }

    panel.style.display = "block";
    infoPerfil.textContent = `Sesión: ${sesion.username} | Rol: ${(sesion.roles || []).join(", ")}`;
    estadoEl.textContent = "Consultando pedidos vía POST /graphql...";
    listaEl.innerHTML = "";

    try {
      const resp = await fetch("/graphql", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: QUERY_MIS_PEDIDOS }),
      });

      const corrId = resp.headers.get("X-Correlation-Id") || "sin-corr-id";
      const payload = await resp.json().catch(() => ({}));

      if (!resp.ok || (Array.isArray(payload.errors) && payload.errors.length > 0)) {
        const msg =
          payload.errors?.[0]?.message ||
          payload.detail ||
          `Error GraphQL (HTTP ${resp.status})`;
        estadoEl.textContent = `Error al consultar GraphQL (${corrId}): ${msg}`;
        return;
      }

      const pedidos = payload.data?.misPedidos || [];
      if (pedidos.length === 0) {
        estadoEl.textContent = `Sin pedidos registrados todavía (${corrId}).`;
        return;
      }

      estadoEl.textContent = `${pedidos.length} pedido(s) cargados vía GraphQL (${corrId}).`;

      for (const p of pedidos) {
        const card = document.createElement("div");
        card.className = "rounded-xl border border-gray-200 bg-white p-3 text-sm shadow-xs";
        card.innerHTML = `
          <div class="flex items-center justify-between gap-2">
            <strong class="text-[var(--ink)]">${p.producto?.nombre || "Producto"}</strong>
            <span class="rounded-full bg-gray-100 px-2 py-0.5 text-xs font-semibold uppercase text-[var(--doggis-red)]">${p.estado}</span>
          </div>
          <p class="mt-1 text-xs text-[var(--muted)]">
            Pedido: ${p.pedidoId} · Cantidad: ${p.cantidad} · Total: <strong>${formatoCLP(p.total)}</strong>
          </p>
        `;
        listaEl.appendChild(card);
      }
    } catch {
      estadoEl.textContent = "No fue posible conectar con el API Gateway (/graphql).";
    }
  }

  btnActualizar?.addEventListener("click", cargarPedidosGraphQL);

  if (btnCerrarSesion) {
    const observer = new MutationObserver(() => {
      if (btnCerrarSesion.style.display !== "none") {
        cargarPedidosGraphQL();
      } else {
        panel.style.display = "none";
        listaEl.innerHTML = "";
      }
    });
    observer.observe(btnCerrarSesion, { attributes: true, attributeFilter: ["style"] });
  }

  document.addEventListener("DOMContentLoaded", cargarPedidosGraphQL);
})();
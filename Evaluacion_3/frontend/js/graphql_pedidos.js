
(function () {
  const panel = document.getElementById("panelPedidosGraphQL");
  if (!panel) return;

  const infoPerfil = document.getElementById("infoPerfilActivo");
  const estadoEl = document.getElementById("estadoGraphQL");
  const listaEl = document.getElementById("listaPedidosGraphQL");
  const btnActualizar = document.getElementById("btnActualizarGraphQL");
  const btnCerrarSesion = document.getElementById("btnCerrarSesion");

  let versionSolicitud = 0;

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

  function ocultarPanel() {
    versionSolicitud++;
    panel.style.display = "none";
    listaEl.replaceChildren();
    infoPerfil.textContent = "";
    estadoEl.textContent = "";
  }

  function crearTarjeta(pedido) {
    const card = document.createElement("div");

    card.className =
      "rounded-xl border border-gray-200 bg-white p-3 text-sm shadow-xs";

    const encabezado = document.createElement("div");

    encabezado.className =
      "flex items-center justify-between gap-2";

    const nombre = document.createElement("strong");
    nombre.className = "text-[var(--ink)]";
    nombre.textContent = pedido.producto?.nombre || "Producto";

    const estado = document.createElement("span");

    estado.className =
      "rounded-full bg-gray-100 px-2 py-0.5 text-xs font-semibold uppercase text-[var(--doggis-red)]";

    estado.textContent = pedido.estado || "Sin estado";

    encabezado.append(nombre, estado);

    const detalle = document.createElement("p");
    detalle.className = "mt-1 text-xs text-[var(--muted)]";

    detalle.append(
      document.createTextNode(
        `Pedido: ${pedido.pedidoId} · Cantidad: ${pedido.cantidad} · Total: `
      )
    );

    const total = document.createElement("strong");
    total.textContent = formatoCLP(pedido.total);

    detalle.appendChild(total);

    card.append(encabezado, detalle);

    return card;
  }

  async function cargarPedidosGraphQL() {
    const solicitudActual = ++versionSolicitud;

    let sesion;

    try {
      const respMe = await fetch("/auth/me", {
        credentials: "same-origin",
        cache: "no-store",
      });

      if (solicitudActual !== versionSolicitud) return;

      if (!respMe.ok) {
        ocultarPanel();
        return;
      }

      sesion = await respMe.json();

      if (solicitudActual !== versionSolicitud) return;

    } catch {
      if (solicitudActual === versionSolicitud) {
        ocultarPanel();
      }
      return;
    }

    panel.style.display = "block";

    infoPerfil.textContent =
      `Sesión: ${sesion.username} | Rol: ${(sesion.roles || []).join(", ")}`;

    estadoEl.textContent =
      "Consultando pedidos vía POST /graphql...";

    listaEl.replaceChildren();

    try {
      const resp = await fetch("/graphql", {
        method: "POST",
        credentials: "same-origin",
        cache: "no-store",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          query: QUERY_MIS_PEDIDOS,
        }),
      });

      const corrId =
        resp.headers.get("X-Correlation-Id") || "sin-corr-id";

      const payload = await resp.json().catch(() => ({}));

      // Ignorar respuestas pertenecientes a solicitudes anteriores.
      if (solicitudActual !== versionSolicitud) return;

      if (
        !resp.ok ||
        (Array.isArray(payload.errors) &&
          payload.errors.length > 0)
      ) {
        const msg =
          payload.errors?.[0]?.message ||
          payload.detail ||
          `Error GraphQL (HTTP ${resp.status})`;

        listaEl.replaceChildren();

        estadoEl.textContent =
          `Error al consultar GraphQL (${corrId}): ${msg}`;

        return;
      }

      if (!Array.isArray(payload.data?.misPedidos)) {
        listaEl.replaceChildren();

        estadoEl.textContent =
          `Respuesta GraphQL inválida (${corrId}).`;

        return;
      }

      const pedidos = payload.data.misPedidos;

      const ids = new Set(
        pedidos.map((pedido) => pedido.pedidoId)
      );

      // No ocultar posibles inconsistencias del backend.
      if (ids.size !== pedidos.length) {
        listaEl.replaceChildren();

        estadoEl.textContent =
          `Error de consistencia: pedidos duplicados (${corrId}).`;

        return;
      }

      if (pedidos.length === 0) {
        listaEl.replaceChildren();

        estadoEl.textContent =
          `Sin pedidos registrados todavía (${corrId}).`;

        return;
      }

      const fragmento = document.createDocumentFragment();

      for (const pedido of pedidos) {
        fragmento.appendChild(crearTarjeta(pedido));
      }

      // Reemplazar toda la lista en una única operación.
      listaEl.replaceChildren(fragmento);

      estadoEl.textContent =
        `${pedidos.length} pedido(s) cargados vía GraphQL (${corrId}).`;

    } catch {
      if (solicitudActual !== versionSolicitud) return;

      listaEl.replaceChildren();

      estadoEl.textContent =
        "No fue posible conectar con el API Gateway (/graphql).";
    }
  }

  btnActualizar?.addEventListener(
    "click",
    cargarPedidosGraphQL
  );

  if (btnCerrarSesion) {
    let sesionVisible =
      btnCerrarSesion.style.display !== "none";

    const observer = new MutationObserver(() => {
      const nuevaVisibilidad =
        btnCerrarSesion.style.display !== "none";

      if (nuevaVisibilidad === sesionVisible) return;

      sesionVisible = nuevaVisibilidad;

      if (sesionVisible) {
        cargarPedidosGraphQL();
      } else {
        ocultarPanel();
      }
    });

    observer.observe(btnCerrarSesion, {
      attributes: true,
      attributeFilter: ["style"],
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener(
      "DOMContentLoaded",
      cargarPedidosGraphQL,
      { once: true }
    );
  } else {
    cargarPedidosGraphQL();
  }
})();

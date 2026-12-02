
# Protocolo de validación manual — Evaluación 3

## 1. Objetivo

Comprobar la integración de Doggy's Delivery desde la interfaz de usuario hasta los servicios privados y la persistencia, mediante escenarios exitosos, rechazos, límites y recuperación ante fallos.

Versión del protocolo: 1.0.

Los resultados descritos en este documento corresponden a resultados esperados, no a ejecuciones realizadas.

## 2. Precondiciones generales

- Docker Desktop operativo.
- Contenedores construidos desde la versión evaluada.
- Vault inicializado correctamente.
- Microservicios disponibles.
- Datos ficticios restaurados.
- Navegador Chrome.
- Herramientas de desarrollador disponibles.
- Commit de evaluación registrado.
- Ausencia de credenciales reales en las evidencias.

URL de la aplicación:

http://localhost:5500

## 3. Preparación del entorno

Comprobar los contenedores:

```powershell
docker compose ps -a
```

Registrar la versión:

```powershell
git rev-parse HEAD
git status --short
```

Registrar fecha y hora:

```powershell
Get-Date -Format o
```

Restaurar los datos de laboratorio antes de cada ejecución independiente:

```powershell
docker compose exec -T inventory python scripts/seed_eval3.py
```

ADVERTENCIA: el seed elimina pedidos, pagos y productos existentes. Ejecutarlo exclusivamente sobre el entorno ficticio de evaluación.

Cerrar las sesiones anteriores y limpiar el almacenamiento local del navegador antes de iniciar cada recorrido independiente.

No eliminar evidencias de ejecuciones anteriores.

## 4. Configuraciones de pantalla

| Configuración | Dimensiones objetivo | Tipo |
|---|---|---|
| Escritorio | 1920 × 1080 | Navegador de escritorio |
| Móvil | 390 × 844 | Emulación mediante DevTools |

Registrar las dimensiones efectivas en cada ejecución.

Para emular un dispositivo móvil:

1. Abrir Chrome.
2. Presionar F12.
3. Presionar Ctrl + Shift + M.
4. Seleccionar dimensiones personalizadas.
5. Configurar 390 × 844.
6. Recargar la aplicación.

La emulación móvil no acredita funcionamiento en un dispositivo físico.

## 5. Pruebas manuales

### M01 — Inicio de sesión exitoso

Flujo: F02.

Requisito: R02.

Criterio: CA02.

Precondiciones:

- Usuario ficticio cliente disponible.
- Navegador sin sesión activa.

Procedimiento:

1. Abrir cuenta.html.
2. Abrir DevTools y seleccionar Network.
3. Ingresar las credenciales del cliente ficticio.
4. Presionar Iniciar sesión.
5. Identificar POST /auth/login.
6. Identificar GET /auth/me.
7. Registrar el identificador de correlación de cada solicitud.
8. Consultar los logs del API Gateway y Auth Service.

Resultado esperado:

- Inicio de sesión exitoso.
- Respuesta HTTP 200.
- Identidad y rol del cliente reconocidos.
- Sesión validada por Auth Service.

Evidencias:

- Interfaz autenticada.
- Respuesta HTTP depurada.
- Correlation ID.
- Logs de Gateway y Auth correspondientes.

Restauración:

Cerrar sesión antes de una nueva ejecución independiente.

### M02 — Acceso sin sesión

Flujo: F02 y F10.

Requisito: R02.

Criterio: CA02.

Procedimiento:

1. Cerrar sesión.
2. Abrir la página de productos.
3. Agregar un producto al carrito.
4. Intentar confirmar el pedido.
5. Revisar las solicitudes del navegador.
6. Consultar los logs del Gateway.

Resultado esperado:

- GET /auth/me devuelve HTTP 401.
- El frontend solicita iniciar sesión.
- El carrito permanece disponible.
- No se crea un pedido ni un pago.

Evidencias:

- Mensaje o redirección al inicio de sesión.
- Respuesta HTTP 401.
- Log de rechazo del Gateway.
- Verificación de ausencia de nuevos pedidos.

Restauración:

Iniciar sesión nuevamente y limpiar el carrito si corresponde.

### M03 — Credenciales inválidas

Flujo: F02.

Requisitos: R02 y R17.

Criterios: CA02 y CA17.

Procedimiento:

1. Abrir la pantalla de inicio de sesión.
2. Ingresar el usuario ficticio con una contraseña incorrecta.
3. Presionar Iniciar sesión.
4. Revisar Network.
5. Comprobar el mensaje de error.
6. Ingresar posteriormente credenciales válidas.

Resultado esperado:

- La solicitud incorrecta devuelve HTTP 401.
- No se crea una sesión válida.
- La interfaz presenta un mensaje comprensible.
- El usuario puede autenticarse posteriormente.

No exceder deliberadamente el límite de intentos fallidos en esta prueba.

Evidencias:

- Mensaje de rechazo.
- Respuesta HTTP.
- Log de autenticación fallida.
- Inicio de sesión posterior.

Restauración:

Cerrar sesión.

### M04 — Creación de pedido y pago simulado

Flujo: F03.

Requisitos: R04, R05 y R08.

Criterios: CA04, CA05 y CA08.

Precondiciones:

- Cliente autenticado.
- Catálogo disponible.
- Producto con stock suficiente y precio mayor a cero.

Procedimiento:

1. Abrir productos.html.
2. Seleccionar un producto disponible.
3. Registrar su precio y stock inicial.
4. Agregar una unidad al carrito.
5. Abrir DevTools y seleccionar Network.
6. Confirmar el pedido.
7. Identificar POST /api/v1/orders.
8. Registrar el identificador del pedido.
9. Identificar POST /api/v1/payments.
10. Registrar el identificador del pago.
11. Registrar los correlation IDs de ambas solicitudes.
12. Consultar los logs de los servicios.
13. Verificar los documentos correspondientes en MongoDB.
14. Consultar el stock posterior.

Resultado esperado:

- Pedido creado mediante HTTP 201.
- Pago simulado registrado mediante HTTP 201.
- Precio calculado con información oficial de Inventory.
- Pedido y pago vinculados por el identificador del pedido.
- Pago inicialmente pendiente.
- Stock reducido en la cantidad reservada.
- Confirmación visible en el frontend.

La creación del pago pendiente no acredita un cobro bancario ni su confirmación posterior.

Evidencias:

- Producto y carrito.
- Solicitud y respuesta de Orders.
- Solicitud y respuesta de Payments.
- Logs de Gateway, Auth, Orders, Inventory y Payments.
- Documentos del pedido y pago.
- Comparación del stock antes y después.

Restauración:

Restaurar datos de laboratorio al finalizar la ejecución completa.

### M05 — Persistencia después de recargar

Flujos: F03 y F04.

Requisitos: R05 y R11.

Criterios: CA05 y CA11.

Precondiciones:

- Pedido creado mediante M04.
- Identificador del pedido registrado.

Procedimiento:

1. Recargar la aplicación.
2. Ingresar a Mi cuenta.
3. Buscar el pedido en Mis pedidos (GraphQL).
4. Comparar identificador, cantidad, estado y total.
5. Cerrar sesión.
6. Iniciar una nueva sesión con el mismo cliente.
7. Consultar nuevamente el pedido.
8. Contrastar con MongoDB.

Resultado esperado:

- El pedido permanece disponible después de recargar.
- El pedido sigue disponible en una nueva sesión.
- La información coincide con el documento persistido.

Evidencias:

- Pantalla antes y después de recargar.
- Respuesta GraphQL.
- Consulta independiente de MongoDB.

Restauración:

Conservar el pedido para las pruebas M06 y M08.

### M06 — Agregación GraphQL

Flujo: F04.

Requisito: R11.

Criterio: CA11.

Procedimiento:

1. Iniciar sesión como cliente.
2. Abrir Mi cuenta.
3. Abrir Network.
4. Presionar Actualizar en Mis pedidos.
5. Seleccionar POST /graphql.
6. Registrar el correlation ID.
7. Revisar los datos de pedidos y productos.
8. Consultar logs de GraphQL Gateway, Orders e Inventory.
9. Comparar los resultados con MongoDB.

Resultado esperado:

- Respuesta GraphQL sin errores.
- Información de pedidos y productos obtenida desde dos subsistemas reales.
- Identificadores y valores consistentes con los registros de prueba.
- La interfaz no presenta pedidos de otro cliente.

Evidencias:

- Panel Mis pedidos.
- Consulta y respuesta GraphQL.
- Logs correlacionados de los tres servicios.
- Identificadores de los recursos consultados.

Restauración:

Cerrar sesión cuando termine el recorrido.

### M07 — Caída controlada de Inventory

Flujos: F03 y F12.

Requisito: R16.

Criterio: CA16.

Precondiciones:

- Cliente autenticado.
- Catálogo disponible.
- Producto agregado al carrito.
- Estado inicial de pedidos y pagos registrado.

Detener Inventory:

```powershell
docker compose stop inventory
```

Procedimiento:

1. Intentar confirmar el pedido desde el carrito.
2. Revisar el mensaje presentado.
3. Revisar Network y los logs del Gateway.
4. Comprobar que la operación no generó un pedido o pago nuevo.
5. Restaurar Inventory.

```powershell
docker compose start inventory
```

6. Comprobar disponibilidad del servicio.
7. Reintentar la operación.
8. Verificar que la nueva operación se complete correctamente.

Resultado esperado:

- Durante la indisponibilidad se informa un fallo controlado.
- El sistema no presenta una compra exitosa ficticia.
- No se crean pedidos ni pagos indebidos.
- El servicio recupera su funcionamiento posteriormente.

Evidencias:

- Estado del contenedor detenido.
- Mensaje de error en frontend.
- Respuesta HTTP de error.
- Comprobación de datos sin modificaciones indebidas.
- Estado del contenedor restaurado.
- Resultado del nuevo intento.

Restauración:

Verificar que Inventory quede operativo, incluso si la prueba falla.

### M08 — Fallo de dependencia en GraphQL

Flujos: F04 y F12.

Requisito: R16.

Criterio: CA16.

Precondiciones:

- Cliente autenticado.
- Al menos un pedido existente.
- Consulta GraphQL exitosa comprobada.

Procedimiento:

1. Abrir Mis pedidos.
2. Detener Inventory.

```powershell
docker compose stop inventory
```

3. Presionar Actualizar.
4. Revisar la respuesta GraphQL.
5. Comprobar el mensaje de error.
6. Restaurar Inventory.

```powershell
docker compose start inventory
```

7. Actualizar nuevamente Mis pedidos.
8. Comprobar que el resultado vuelva a cargarse.

Resultado esperado:

- GraphQL informa errores cuando no puede completar la agregación.
- La interfaz no presenta datos incompletos como un resultado válido.
- La consulta vuelve a funcionar después de restaurar la dependencia.

Una respuesta HTTP 200 puede contener errores GraphQL. Se debe inspeccionar el contenido de la respuesta.

Evidencias:

- Consulta inicial exitosa.
- Contenedor detenido.
- Respuesta GraphQL con errores.
- Mensaje visible.
- Consulta posterior a la recuperación.

Restauración:

Verificar que Inventory quede operativo.

### M09 — Recuperación de secretos desde Vault

Flujo: F11.

Requisito: R14.

Criterio: CA14.

Procedimiento:

1. Consultar el estado de los contenedores.
2. Revisar los logs del inicializador de Vault.
3. Revisar los logs de arranque de los microservicios.

```powershell
docker compose logs --no-color vault_init
docker compose logs --no-color api_gateway auth_service clients inventory orders payments graphql_gateway
```

4. Identificar los mensajes de recuperación de secretos.
5. Identificar la prueba automatizada de permisos restringidos.

Resultado esperado:

- Vault inicializa políticas por servicio.
- Los servicios recuperan los secretos autorizados.
- No se imprimen valores de credenciales.
- Una política restringida impide consultar secretos ajenos.

Evidencias:

- Estado de los contenedores.
- Mensajes depurados de inicialización.
- Mensajes de recuperación.
- Resultado de la prueba P13.

No capturar ni publicar los logs completos del contenedor Vault en modo desarrollo, debido a la posible exposición del token raíz.

### M10 — Rechazo por ausencia de credencial interna

Flujo: F11.

Requisito: R13.

Criterio: CA13.

Procedimiento:

Ejecutar desde el contenedor Gateway una solicitud interna de prueba, sin enviar X-Internal-Key:

```powershell
docker compose exec -T api_gateway python -c "import httpx; r=httpx.get('http://inventory:9102/productos', headers={'X-Correlation-Id':'M10-denegado'}); print(r.status_code); print(r.text)"
```

Consultar el log correspondiente:

```powershell
docker compose logs --no-color inventory
```

Resultado esperado:

- Inventory devuelve HTTP 403.
- El log identifica la ausencia o invalidez de la credencial interna.
- No se devuelve el catálogo privado.

Evidencias:

- Comando ejecutado.
- Respuesta HTTP 403.
- Log con correlation ID M10-denegado.

Restauración:

No requiere cambios de datos.

## 6. Comprobación complementaria de persistencia

Consultar los pedidos del cliente ficticio:

```powershell
docker compose exec -T mongodb mongosh UNAB --quiet --eval 'db.pedidos.find({cliente_id:"CLI-0001"}).sort({_id:-1}).limit(5).toArray()'
```

Consultar los pagos del cliente ficticio:

```powershell
docker compose exec -T mongodb mongosh UNAB --quiet --eval 'db.pagos.find({cliente_id:"CLI-0001"}).sort({_id:-1}).limit(5).toArray()'
```

Consultar el inventario:

```powershell
docker compose exec -T mongodb mongosh UNAB --quiet --eval 'db.productos.find({}, {nombre:1,precio:1,stock:1,disponible:1}).toArray()'
```

En las evidencias definitivas se debe identificar el documento específico de cada ejecución mediante su ID.

No utilizar registros de otras ejecuciones como evidencia de una operación nueva.

## 7. Captura de logs correlacionados

Para obtener los logs asociados al recorrido:

```powershell
docker compose logs --no-color api_gateway auth_service orders inventory payments graphql_gateway
```

Para localizar una solicitud específica:

```powershell
docker compose logs --no-color api_gateway auth_service orders inventory payments graphql_gateway | Select-String -SimpleMatch "CORRELATION_ID_REAL"
```

Reemplazar CORRELATION_ID_REAL por el identificador observado en Network.

Cada solicitud puede tener un correlation ID diferente.

Los identificadores de pedido y pago permiten relacionar solicitudes sucesivas que pertenecen a una misma operación de negocio.

## 8. Registro de ejecuciones

| Ejecución | Entorno | Pruebas previstas |
|---|---|---|
| RUN03 | Escritorio | M01 a M06 |
| RUN04 | Escritorio independiente | M01 a M06 |
| RUN05 | Móvil emulado | M01 a M06 |
| RUN06 | Móvil emulado independiente | M01 a M06 |
| RUN07 | Fallo controlado y seguridad | M07 a M10 |

Las pruebas manuales complementan las pruebas automatizadas P01 a P17, según el mapa de pruebas.

## 9. Convención de evidencias

Formato:

E-[RUN]-[PRUEBA]-[NUMERO]-[DESCRIPCION]

Ejemplos de nombres previstos:

- E-RUN03-M01-01-frontend.png
- E-RUN03-M01-02-network.png
- E-RUN03-M01-03-auth.txt
- E-RUN03-M04-01-carrito.png
- E-RUN03-M04-02-orders.png
- E-RUN03-M04-03-payments.png
- E-RUN03-M04-04-mongodb.txt
- E-RUN05-M06-01-graphql-movil.png
- E-RUN07-M07-01-fallo-inventory.png
- E-RUN07-M07-02-recuperacion.png

Estos nombres son ejemplos de planificación. No representan archivos de evidencia ya obtenidos.

## 10. Registro del resultado observado

Por cada prueba registrar:

- ID de ejecución.
- ID de prueba.
- Criterio de aceptación.
- Commit evaluado.
- Fecha y hora.
- Ejecutor.
- Navegador y viewport.
- Estado inicial.
- Resultado esperado.
- Resultado observado.
- Estado final.
- IDs y rutas de evidencias.
- Identificadores de correlación.
- Identificadores de pedido o pago.
- Incidencias y restricciones.

Estados permitidos:

- APROBADA.
- FALLIDA.
- BLOQUEADA.
- NO EJECUTADA.

Los resultados fallidos deben conservarse.

## 11. Protección de evidencias

Antes de publicar las capturas y logs:

- Ocultar contraseñas.
- Ocultar cookies de sesión.
- Ocultar tokens de Vault.
- Ocultar claves internas.
- Evitar exportaciones HAR sin depurar.
- Utilizar exclusivamente cuentas y datos ficticios.
- Registrar cualquier enmascaramiento realizado.

No modificar resultados técnicos para aparentar éxito.

## 12. Criterio de cierre

El protocolo finalizará cuando se hayan ejecutado y documentado las pruebas previstas, se hayan registrado las incidencias relevantes y se hayan identificado explícitamente los requisitos demostrados, parcialmente demostrados y no demostrados.

Toda corrección requerirá una nueva ejecución identificable y, cuando corresponda, pruebas de regresión.

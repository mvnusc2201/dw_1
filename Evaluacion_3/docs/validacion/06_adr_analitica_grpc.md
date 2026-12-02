
# ADR-001 — Aplicabilidad de analítica y gRPC

## 1. Identificación

- Proyecto: Doggy's Delivery.
- Evaluación: Unidad 3.
- Estado: decisión propuesta para revisión y aprobación del equipo.
- Versión: 1.0.
- Línea base: bae058b959bf2f245d4857bdec1b226370f682c5.
- Responsables: equipo de desarrollo.

## 2. Contexto

Doggy's Delivery implementa una arquitectura distribuida de microservicios orientada a la consulta de productos, autenticación, gestión de clientes, creación de pedidos y registro de pagos simulados.

La arquitectura utiliza:

- REST sobre HTTP para operaciones transaccionales.
- JSON como formato de intercambio.
- GraphQL para consultas agregadas.
- MongoDB para persistencia.
- HashiCorp Vault para administración de secretos.
- Docker Compose para aislamiento y despliegue reproducible.

Durante la Evaluación 3 se debe determinar si la incorporación de analítica y gRPC aporta valor verificable a los requisitos del caso de negocio.

La decisión considera las necesidades funcionales, los riesgos, la complejidad de implementación y la capacidad de validar cada componente.

## 3. Problema arquitectónico

La incorporación de tecnologías adicionales sin un requisito funcional concreto puede aumentar la complejidad operacional, las dependencias y la superficie de fallo del sistema.

Por lo tanto, se debe determinar si REST y GraphQL resultan suficientes para los recorridos actuales o si existe una necesidad justificada de incorporar gRPC y componentes especializados de analítica.

## 4. Decisión sobre analítica

### 4.1. Necesidades del negocio

El alcance actual contempla:

- Consultar productos disponibles.
- Consultar precios oficiales.
- Registrar clientes.
- Crear pedidos.
- Registrar pagos simulados.
- Consultar el historial de pedidos.
- Controlar el acceso según identidad y rol.

Estas operaciones corresponden principalmente a procesamiento transaccional.

En la versión evaluada no existe una pantalla operativa de inteligencia de negocios ni un requisito validado que exija análisis predictivo, procesamiento masivo de eventos o generación de indicadores comerciales en tiempo real.

### 4.2. Alternativas consideradas

| Alternativa | Ventajas | Desventajas |
|---|---|---|
| Servicio independiente de analítica | Separación de responsabilidades y escalabilidad | Mayor complejidad e infraestructura |
| Analítica mediante agregaciones de MongoDB | Menor complejidad inicial | Posible impacto sobre la base transaccional |
| Procesamiento asíncrono mediante eventos | Desacoplamiento y capacidad de procesamiento posterior | Requiere infraestructura y consumidores adicionales |
| Diferir la implementación | Permite concentrar esfuerzos en los recorridos críticos | No proporciona funcionalidades analíticas avanzadas |

### 4.3. Decisión adoptada

No incorporar un servicio independiente de analítica como componente funcional obligatorio de esta versión.

Se prioriza la estabilidad, seguridad, consistencia y validación de los flujos transaccionales existentes.

Los indicadores de ejecución de pruebas corresponden a métricas de validación académica y no deben presentarse como funcionalidades de analítica comercial implementadas en la aplicación.

### 4.4. Consecuencias positivas

- Menor complejidad de despliegue.
- Menor cantidad de dependencias.
- Mayor concentración en los requisitos críticos.
- Reducción de componentes sin consumidores reales.
- Mayor facilidad de reproducción de las pruebas.

### 4.5. Consecuencias negativas

- No existe un sistema especializado de inteligencia de negocios.
- No se dispone de análisis predictivo de demanda.
- No se generan recomendaciones comerciales automatizadas.
- No existe procesamiento analítico independiente de la carga transaccional.

### 4.6. Evolución futura

La analítica podría incorporarse si se establecen requisitos como:

- Productos más vendidos.
- Ingresos por período.
- Tendencias de demanda.
- Análisis de abandono de pedidos.
- Predicción de necesidades de inventario.
- Seguimiento de indicadores operacionales.

En ese escenario se deberá identificar un consumidor real, definir criterios de frescura y consistencia de datos y validar el resultado visible desde el sistema.

## 5. Decisión sobre gRPC

### 5.1. Contexto técnico

Los microservicios actuales intercambian información mediante solicitudes HTTP y contratos JSON.

Ejemplos:

- API Gateway consulta Auth Service.
- Orders solicita información y reservas a Inventory.
- Payments consulta y actualiza Orders.
- GraphQL Gateway agrega información de Orders e Inventory.

Estas interacciones son compatibles con contratos HTTP síncronos y respuestas estructuradas.

### 5.2. Alternativas consideradas

| Característica | REST/HTTP | gRPC |
|---|---|---|
| Formato habitual | JSON | Protocol Buffers |
| Contratos | OpenAPI y modelos de datos | Archivos .proto |
| Comunicación | Solicitud y respuesta HTTP | RPC y streaming |
| Inspección manual | Directa mediante navegador y clientes HTTP | Requiere herramientas compatibles |
| Integración actual | Implementada | Requiere adaptación |
| Streaming | No requerido por el caso actual | Disponible |
| Complejidad de incorporación | Baja para el sistema existente | Mayor por nuevos contratos y dependencias |

### 5.3. Decisión adoptada

Mantener REST sobre HTTP como protocolo de comunicación entre los microservicios privados de la versión evaluada.

Mantener GraphQL como mecanismo de agregación de información para el frontend.

No incorporar gRPC mientras no exista un requisito funcional o no funcional que justifique su utilización.

### 5.4. Justificación

- Los recorridos actuales utilizan principalmente solicitudes y respuestas de tamaño acotado.
- No existe un requisito de streaming bidireccional.
- Los contratos HTTP existentes permiten implementar las operaciones del negocio.
- FastAPI proporciona contratos documentados mediante OpenAPI.
- El entorno actual permite inspeccionar solicitudes, respuestas y errores.
- La migración a gRPC introduciría cambios que requieren nuevas pruebas y contratos.
- No se dispone de una comparación experimental que demuestre una mejora necesaria de rendimiento mediante gRPC.

Esta decisión no implica que REST sea universalmente superior a gRPC.

Se considera una elección adecuada para el alcance y las condiciones actuales del proyecto.

### 5.5. Consecuencias positivas

- Conservación de los contratos implementados.
- Compatibilidad con la arquitectura existente.
- Facilidad de inspección y depuración.
- Menor complejidad operacional.
- Reutilización de las pruebas automatizadas actuales.

### 5.6. Consecuencias negativas

- No se aprovechan contratos binarios mediante Protocol Buffers.
- No se dispone de streaming nativo de gRPC.
- No se han comparado experimentalmente ambos protocolos.
- No se puede concluir que REST sea la alternativa de mayor rendimiento.

### 5.7. Condiciones para reconsiderar la decisión

La incorporación de gRPC deberá reconsiderarse si aparecen requisitos tales como:

- Comunicación interna de alta frecuencia.
- Streaming de eventos o estados de pedidos.
- Necesidad de contratos RPC fuertemente tipados.
- Restricciones de latencia demostradas mediante mediciones.
- Volúmenes de intercambio que justifiquen serialización binaria.

Cualquier migración deberá respaldarse mediante pruebas comparables y evidencia de mejora.

## 6. Arquitectura resultante

La arquitectura seleccionada conserva los siguientes mecanismos:

| Componente | Responsabilidad | Protocolo |
|---|---|---|
| Frontend | Interacción con el usuario | HTTP |
| Nginx | Servidor web y proxy | HTTP |
| API Gateway | Enrutamiento y validación de sesión | REST/HTTP |
| Auth Service | Autenticación e identidad | REST/HTTP |
| Clients | Gestión de clientes | REST/HTTP |
| Inventory | Catálogo y reservas de stock | REST/HTTP |
| Orders | Gestión de pedidos | REST/HTTP |
| Payments | Pagos simulados | REST/HTTP |
| GraphQL Gateway | Agregación de información | GraphQL sobre HTTP |
| MongoDB | Persistencia | Protocolo nativo de MongoDB |
| Vault | Administración de secretos | API HTTP de Vault |

## 7. Relación con la validación

La decisión se relaciona con los requisitos del plan de validación, particularmente:

- R04: creación correcta de pedidos.
- R07: prevención de sobreventa.
- R08: registro y confirmación de pagos.
- R11: agregación GraphQL.
- R13: protección de servicios internos.
- R14: administración de secretos.
- R16: fallo controlado y recuperación.

La ausencia de analítica y gRPC se registra como una decisión de alcance justificada, no como una funcionalidad implementada o aprobada mediante pruebas.

## 8. Riesgos y limitaciones

- Las pruebas locales no demuestran escalabilidad de producción.
- No se dispone de una comparación de rendimiento REST frente a gRPC.
- La arquitectura no incorpora procesamiento analítico independiente.
- No existe evidencia de interoperabilidad con proveedores analíticos externos.
- Los cambios futuros en requisitos pueden invalidar esta decisión.

## 9. Revisión respecto de la Unidad 2

La Evaluación 3 mantiene el caso de negocio y revisa la aplicabilidad de tecnologías adicionales según los requisitos actuales.

Antes de aprobar este ADR, el equipo deberá contrastarlo con la decisión arquitectónica entregada en la Unidad 2 y registrar cualquier diferencia de alcance.

La incorporación futura de analítica o gRPC requerirá una nueva decisión arquitectónica, contratos actualizados y pruebas asociadas.

## 10. Conclusión

Para la versión académica actual de Doggy's Delivery se propone utilizar REST/HTTP en las operaciones transaccionales y GraphQL en las consultas agregadas.

Se difiere la incorporación de analítica especializada y gRPC debido a que no se han identificado requisitos actuales que justifiquen su complejidad adicional.

Esta decisión permite concentrar la validación en los recorridos críticos, la seguridad, la persistencia, la consistencia del inventario y la recuperación ante fallos.

La decisión deberá revisarse cuando existan nuevas necesidades funcionales o restricciones no funcionales verificables.

## 11. Referencias técnicas

- FastAPI: https://fastapi.tiangolo.com/
- GraphQL: https://graphql.org/
- gRPC: https://grpc.io/docs/what-is-grpc/introduction/
- MongoDB: https://www.mongodb.com/docs/
- HashiCorp Vault: https://developer.hashicorp.com/vault/docs
- Consigna de Evaluación de la Unidad 3.

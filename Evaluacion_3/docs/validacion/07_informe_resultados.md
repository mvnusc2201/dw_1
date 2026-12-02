
# Informe de resultados de integración y validación

## Doggy's Delivery — Evaluación 3

Universidad Andrés Bello  
Asignatura: Desarrollo Web y Móvil  
Integrantes: Manuel Sepúlveda y Cristopher  
Versión del informe: 1.0  
Estado: pendiente de ejecución y consolidación de resultados.

---

## 1. Resumen ejecutivo

La Evaluación 3 tiene como propósito validar la integración funcional y técnica de Doggy's Delivery, considerando el frontend responsivo, API Gateway, autenticación, microservicios privados, GraphQL, persistencia y administración de secretos.

A partir de la línea base de la Unidad 2 se identificaron oportunidades de mejora relacionadas con la consistencia del inventario, la gestión de credenciales, la idempotencia, la recuperación ante fallos y la trazabilidad de las pruebas.

El plan contempla 18 requisitos, 18 criterios de aceptación, 15 pruebas automatizadas y 10 pruebas manuales.

Considerando las repeticiones independientes, se han planificado 58 resultados individuales.

La determinación del cumplimiento efectivo queda sujeta a los resultados y evidencias obtenidos durante las ejecuciones.

## 2. Identificación de la versión evaluada

| Elemento | Valor |
|---|---|
| Proyecto | Doggy's Delivery |
| Línea base | bae058b959bf2f245d4857bdec1b226370f682c5 |
| Rama de desarrollo | manuel/evaluacion3-validacion |
| Commit evaluado | Pendiente |
| Fecha de inicio | Pendiente |
| Fecha de término | Pendiente |
| Responsables de ejecución | Pendiente |
| Versión del protocolo | 1.0 |
| Zona horaria | America/Santiago |

## 3. Mejoras respecto de la línea base

| ID | Dimensión | Situación inicial | Mejora propuesta o incorporada | Validación |
|---|---|---|---|---|
| MJ01 | Consistencia | Validación de stock sin reserva atómica | Reserva atómica y compensación | Pendiente |
| MJ02 | Seguridad | Credenciales internas mediante variables de entorno | Recuperación de secretos desde Vault | Pendiente |
| MJ03 | Idempotencia | Protección incompleta desde el navegador | Clave persistente por operación | Pendiente |
| MJ04 | Resiliencia | Recuperación insuficientemente demostrada | Pruebas de indisponibilidad y recuperación | Pendiente |
| MJ05 | Trazabilidad | Evidencias no completamente relacionadas | Matriz de requisitos y pruebas | Pendiente |
| MJ06 | Reproducibilidad | Ejecuciones sin protocolo integral | Automatización y registro de contexto | Pendiente |
| MJ07 | Responsividad | Validación no sistematizada | Pruebas repetidas en escritorio y móvil | Pendiente |

La incorporación de código no constituye por sí sola una demostración del cumplimiento de los criterios.

## 4. Estrategia de validación

Se consideran cuatro dimensiones principales:

### 4.1. Funcionalidad

- Consulta del catálogo.
- Autenticación.
- Gestión de clientes.
- Creación de pedidos.
- Registro y confirmación de pagos simulados.
- Consulta agregada mediante GraphQL.

### 4.2. Seguridad

- Control de sesiones.
- Autorización por roles.
- Validación de propiedad de recursos.
- Credenciales internas.
- Políticas de acceso a Vault.
- Aislamiento de servicios privados.

### 4.3. Consistencia y resiliencia

- Reserva atómica de inventario.
- Idempotencia.
- Persistencia de datos.
- Compensación de reservas.
- Rechazo de operaciones inválidas.
- Fallo controlado de dependencias.
- Recuperación posterior.

### 4.4. Experiencia de usuario

- Funcionamiento de recorridos críticos en escritorio.
- Funcionamiento de recorridos críticos en móvil emulado.
- Visibilidad de mensajes de éxito y error.
- Disponibilidad de acciones esenciales.
- Consistencia de información presentada.

## 5. Resultados generales

### 5.1. Consolidación por ejecución

| Ejecución | Tipo | Planificadas | Aprobadas | Fallidas | Bloqueadas | No ejecutadas |
|---|---|---:|---:|---:|---:|---:|
| RUN01 | Automatizada | 15 | 0 | 0 | 0 | 15 |
| RUN02 | Automatizada | 15 | 0 | 0 | 0 | 15 |
| RUN03 | Escritorio | 6 | 0 | 0 | 0 | 6 |
| RUN04 | Escritorio | 6 | 0 | 0 | 0 | 6 |
| RUN05 | Móvil emulado | 6 | 0 | 0 | 0 | 6 |
| RUN06 | Móvil emulado | 6 | 0 | 0 | 0 | 6 |
| RUN07 | Fallos y seguridad | 4 | 0 | 0 | 0 | 4 |
| TOTAL | | 58 | 0 | 0 | 0 | 58 |

Los valores iniciales representan el estado del plan antes de ejecutar las pruebas.

Las revalidaciones posteriores se registrarán como nuevas ejecuciones y no reemplazarán los resultados históricos.

### 5.2. Resultados por requisito

| Requisito | Criterio | Resultado | Evidencias |
|---|---|---|---|
| R01 | CA01 | No demostrado | Pendiente |
| R02 | CA02 | No demostrado | Pendiente |
| R03 | CA03 | No demostrado | Pendiente |
| R04 | CA04 | No demostrado | Pendiente |
| R05 | CA05 | No demostrado | Pendiente |
| R06 | CA06 | No demostrado | Pendiente |
| R07 | CA07 | No demostrado | Pendiente |
| R08 | CA08 | No demostrado | Pendiente |
| R09 | CA09 | No demostrado | Pendiente |
| R10 | CA10 | No demostrado | Pendiente |
| R11 | CA11 | No demostrado | Pendiente |
| R12 | CA12 | No demostrado | Pendiente |
| R13 | CA13 | No demostrado | Pendiente |
| R14 | CA14 | No demostrado | Pendiente |
| R15 | CA15 | No demostrado | Pendiente |
| R16 | CA16 | No demostrado | Pendiente |
| R17 | CA17 | No demostrado | Pendiente |
| R18 | CA18 | No demostrado | Pendiente |

La clasificación deberá actualizarse según la matriz de trazabilidad y las evidencias verificables.

## 6. Indicadores de validación

### 6.1. Cobertura del diseño

Determina la proporción de requisitos que disponen de criterios y pruebas o procedimientos de revisión asociados.

Cobertura de diseño = requisitos con validación diseñada / requisitos totales × 100.

Valor planificado:

18 / 18 × 100 = 100%.

Este valor representa cobertura documental prevista, no aprobación funcional. Debe comprobarse la correspondencia entre cada requisito y sus casos de prueba.

### 6.2. Ejecución del plan

Ejecución = (pruebas aprobadas + pruebas fallidas) / pruebas planificadas × 100.

Estado inicial:

0 / 58 × 100 = 0%.

Las pruebas bloqueadas se informarán separadamente debido a que no completaron la comprobación prevista.

### 6.3. Tasa de aprobación observada

Aprobación = pruebas aprobadas / (pruebas aprobadas + pruebas fallidas) × 100.

Estado inicial: no calculable.

No existen ejecuciones concluidas que permitan calcular este indicador.

### 6.4. Logro demostrado

Logro demostrado = requisitos completamente demostrados / requisitos totales × 100.

Estado inicial:

0 / 18 × 100 = 0%.

Un requisito parcialmente demostrado no se contabiliza como completamente cumplido.

### 6.5. Tasa de bloqueo

Bloqueo = pruebas bloqueadas / pruebas planificadas × 100.

Estado inicial:

0 / 58 × 100 = 0%.

### 6.6. Consistencia entre repeticiones

Consistencia = casos con resultados equivalentes en ambas repeticiones / casos con ambas repeticiones completadas × 100.

Estado inicial: no calculable.

Se analizarán las diferencias entre RUN01 y RUN02, RUN03 y RUN04, y RUN05 y RUN06.

La equivalencia de resultados no implica necesariamente aprobación: dos fallos equivalentes también pueden ser reproducibles.

### 6.7. Resumen de indicadores

| Indicador | Estado inicial | Resultado final |
|---|---|---|
| Cobertura de diseño prevista | 100% | Pendiente de revisión |
| Ejecución del plan | 0% | Pendiente |
| Aprobación observada | No calculable | Pendiente |
| Logro demostrado | 0% | Pendiente |
| Tasa de bloqueo | 0% | Pendiente |
| Consistencia entre repeticiones | No calculable | Pendiente |

Las fórmulas y sus denominadores se conservarán durante todo el proceso de evaluación.

Las ejecuciones de regresión se informarán separadamente del conjunto inicial de 58 resultados planificados.

## 7. Análisis de recorridos críticos

### 7.1. F02 — Autenticación y acceso protegido

Objetivo:

Comprobar que las operaciones protegidas requieran una sesión válida y que los permisos correspondan a la identidad y rol del usuario.

Pruebas asociadas:

- P02.
- P03.
- P04.
- P06.
- P15.
- M01.
- M02.
- M03.

Resultados observados: pendientes.

Evidencias: pendientes.

Conclusión: no demostrada hasta completar las pruebas correspondientes.

### 7.2. F03 — Pedido y pago simulado

Objetivo:

Comprobar que la creación de pedidos y pagos conserve la consistencia entre Inventory, Orders, Payments y MongoDB.

Pruebas asociadas:

- P04.
- P05.
- P10.
- P11.
- P12.
- P14.
- P16.
- P17.
- M04.
- M05.
- M07.

Se deberá analizar:

- Precio oficial.
- Cantidad solicitada.
- Stock inicial y final.
- Identificador del pedido.
- Identificador del pago.
- Reintentos.
- Concurrencia.
- Compensación.
- Persistencia.
- Fallos de dependencias.

Resultados observados: pendientes.

Evidencias: pendientes.

Conclusión: no demostrada hasta completar las pruebas correspondientes.

### 7.3. F04 — Agregación GraphQL

Objetivo:

Verificar la composición de información procedente de diferentes microservicios, manteniendo los controles de acceso y los límites de consulta.

Pruebas asociadas:

- P07.
- M05.
- M06.
- M08.

Se deberá analizar:

- Información agregada de pedidos y productos.
- Consistencia de identificadores.
- Propiedad de los recursos.
- Límite de profundidad.
- Errores GraphQL.
- Recuperación posterior.

Resultados observados: pendientes.

Evidencias: pendientes.

Conclusión: no demostrada hasta completar las pruebas correspondientes.

### 7.4. Validación complementaria de Clients

Objetivo:

Comprobar el acceso autorizado a perfiles y el aislamiento de información entre clientes.

Prueba asociada:

- P06.

La comprobación mediante API no se presentará como validación completa del frontend cuando no exista una interfaz operativa equivalente.

Resultados observados: pendientes.

## 8. Análisis de integración arquitectónica

| Componente | Tipo de integración | Comprobación prevista | Resultado |
|---|---|---|---|
| API Gateway | Real | Enrutamiento y correlación | Pendiente |
| Auth Service | Real | Sesiones y permisos | Pendiente |
| Inventory | Real | Catálogo y reservas | Pendiente |
| Orders | Real | Pedidos e idempotencia | Pendiente |
| Clients | Real | Gestión y aislamiento de perfiles | Pendiente |
| Payments | Real con pago simulado | Registro y confirmación | Pendiente |
| GraphQL Gateway | Real | Agregación y límites | Pendiente |
| MongoDB | Real | Persistencia y consistencia | Pendiente |
| Vault | Real en modo desarrollo | Recuperación y políticas | Pendiente |
| Analítica | Fuera del alcance propuesto | ADR-001 | Pendiente de aprobación |
| gRPC | Fuera del alcance propuesto | ADR-001 | Pendiente de aprobación |

## 9. Comparación entre escritorio y móvil

| Dimensión | Escritorio | Móvil emulado | Diferencias |
|---|---|---|---|
| Inicio de sesión | Pendiente | Pendiente | Pendiente |
| Acceso protegido | Pendiente | Pendiente | Pendiente |
| Mensajes de error | Pendiente | Pendiente | Pendiente |
| Carrito y pedido | Pendiente | Pendiente | Pendiente |
| Persistencia visible | Pendiente | Pendiente | Pendiente |
| Consulta GraphQL | Pendiente | Pendiente | Pendiente |
| Acciones esenciales | Pendiente | Pendiente | Pendiente |
| Desbordamiento horizontal | Pendiente | Pendiente | Pendiente |

El análisis deberá registrar problemas de navegación, controles inaccesibles, textos ilegibles y diferencias funcionales.

La ausencia de diferencias en un viewport emulado no garantiza compatibilidad con todos los dispositivos.

## 10. Fallos controlados y recuperación

| Escenario | Comportamiento esperado | Resultado observado | Recuperación |
|---|---|---|---|
| Inventory indisponible | Rechazo controlado sin compra ficticia | Pendiente | Pendiente |
| Orders indisponible durante pago | Error controlado y estado recuperable | Pendiente | Pendiente |
| Dependencia GraphQL indisponible | Error explícito de agregación | Pendiente | Pendiente |
| Credencial interna ausente | Acceso rechazado | Pendiente | No aplica |
| Token de Vault sin permisos | Acceso a secreto ajeno rechazado | Pendiente | No aplica |
| Sesión cerrada | Solicitudes protegidas rechazadas | Pendiente | Nueva autenticación |

Se deberá comprobar el estado de los datos antes y después del fallo.

Una respuesta HTTP exitosa no será suficiente para aprobar una prueba si el contenido o los efectos persistidos contradicen el criterio.

## 11. Incidencias y aprendizaje

Las incidencias se registran en:

docs/validacion/05_bitacora_incidencias.csv

Cada incidencia deberá conservar:

- Evidencia original.
- Impacto funcional o técnico.
- Causa identificada o hipótesis.
- Corrección aplicada.
- Commit de corrección.
- Prueba de regresión.
- Resultado posterior.

### 11.1. Consolidación

| Indicador | Resultado |
|---|---|
| Limitaciones iniciales identificadas | 6 |
| Incidencias nuevas observadas | Pendiente |
| Incidencias corregidas y revalidadas | Pendiente |
| Incidencias abiertas | Pendiente |
| Regresiones detectadas | Pendiente |

### 11.2. Aprendizajes técnicos

La estrategia de mejora aborda los siguientes principios:

1. Una consulta previa de stock no sustituye una operación de reserva atómica.
2. La idempotencia debe mantenerse a través de los distintos componentes involucrados.
3. La autorización requiere validar tanto el rol como la propiedad del recurso.
4. La gestión de secretos requiere controles independientes por servicio.
5. La recuperación debe comprobarse mediante operaciones reales posteriores al fallo.
6. La evidencia debe permitir reproducir y verificar las conclusiones.

Los aprendizajes derivados de las ejecuciones reales deberán incorporarse posteriormente.

## 12. Análisis de rendimiento

La presente evaluación prioriza la integración funcional, seguridad y consistencia.

Cuando se registren tiempos de respuesta, deberá indicarse:

- Operación medida.
- Cantidad de solicitudes.
- Condiciones de ejecución.
- Nivel de concurrencia.
- Latencia observada.
- Errores detectados.
- Versión evaluada.

Las mediciones de la Unidad 2 no se reutilizarán como resultados de la versión actual sin una nueva ejecución comparable.

No se emitirán conclusiones de rendimiento de producción a partir de pruebas funcionales locales.

## 13. Limitaciones y riesgos residuales

- Vault funciona en modo de desarrollo.
- No existe rotación dinámica de secretos.
- Los pagos son simulados.
- El entorno utiliza HTTP local.
- Las sesiones pueden perderse durante un reinicio de Auth Service.
- La compensación de stock no equivale a una transacción distribuida completamente atómica.
- No se garantiza atomicidad para compras de múltiples productos.
- La emulación móvil no sustituye las pruebas en dispositivos físicos.
- No se ha demostrado escalabilidad de producción.
- La ausencia de analítica y gRPC se justifica mediante el ADR correspondiente.

Estas limitaciones deberán mantenerse en las conclusiones incluso si todas las pruebas previstas resultan aprobadas.

## 14. Conclusiones

La versión propuesta de Doggy's Delivery incorpora mecanismos orientados a mejorar la seguridad, integración, consistencia y reproducibilidad respecto de la línea base.

El plan de validación establece una cadena verificable entre requisitos, criterios, pruebas, ejecuciones y evidencias.

Al momento de preparar este informe no se dispone de resultados observados suficientes para declarar el cumplimiento funcional de la versión modificada.

La conclusión definitiva deberá indicar:

- Requisitos completamente demostrados.
- Requisitos parcialmente demostrados.
- Requisitos no demostrados.
- Resultados de las repeticiones independientes.
- Incidencias corregidas y pendientes.
- Riesgos residuales.
- Diferencias entre escritorio y móvil.
- Evidencias que respaldan cada afirmación.

No se declarará una integración completamente exitosa sin evidencia verificable.

## 15. Recomendaciones de evolución

Se recomienda considerar en futuras versiones:

- Implementación de sesiones persistentes.
- Configuración de Vault para producción.
- Rotación y renovación de secretos.
- Comunicación cifrada mediante TLS.
- Observabilidad distribuida.
- Reconciliación automática de reservas pendientes.
- Gestión transaccional del carrito completo.
- Integración con un proveedor de pagos real.
- Pruebas de carga y estrés.
- Pruebas en dispositivos móviles físicos.
- Evaluación de analítica y gRPC según nuevos requisitos.

## 16. Documentación asociada

- 01_plan_validacion.md
- 02_trazabilidad.csv
- 03_protocolo_manual.md
- 04_registro_ejecuciones.csv
- 05_bitacora_incidencias.csv
- 06_adr_analitica_grpc.md
- 08_indice_evidencias.csv
- 09_aportes.csv
- 10_mapa_pruebas.md

Las evidencias obtenidas se organizarán en docs/evidencias_eval3/.

## 17. Control de cierre

Estado actual: informe preliminar.

Pendiente:

- Verificar el arranque del entorno.
- Ejecutar las pruebas automatizadas.
- Ejecutar los recorridos manuales.
- Registrar evidencias.
- Analizar incidencias.
- Ejecutar regresiones.
- Actualizar indicadores.
- Consolidar conclusiones.
- Revisar y aprobar el expediente final.

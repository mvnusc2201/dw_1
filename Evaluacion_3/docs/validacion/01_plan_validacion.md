
# Plan de integración y validación — Evaluación 3

## 1. Identificación del proyecto

- Proyecto: Doggy's Delivery.
- Asignatura: Desarrollo Web y Móvil.
- Institución: Universidad Andrés Bello.
- Integrantes: Manuel Sepúlveda y Cristopher.
- Unidad: Evaluación 3.
- Versión del protocolo: 1.0.
- Fecha de elaboración: 01/12/2026.
- Rama de trabajo: manuel/evaluacion3-validacion.
- Commit de línea base: bae058b959bf2f245d4857bdec1b226370f682c5.
- Commit final evaluado: pendiente de registrar.

## 2. Objetivo general

Validar sistemáticamente la integración del frontend responsivo de Doggy's Delivery con una arquitectura de microservicios segura, verificando funcionalidad, persistencia, autenticación, autorización, consistencia, recuperación ante fallos y reproducibilidad.

Cada conclusión deberá estar respaldada por la cadena:

Requisito → Criterio de aceptación → Prueba → Ejecución → Evidencia → Conclusión.

## 3. Línea base

La línea base corresponde al Pull Request #25, integrado en main.

### 3.1. Capacidades existentes

- Frontend responsivo servido mediante Nginx.
- API Gateway implementado en FastAPI.
- Auth Service con autenticación mediante sesiones.
- Microservicios privados Inventory, Orders, Clients y Payments.
- Persistencia mediante MongoDB.
- Autorización basada en roles.
- Validación de propiedad de recursos.
- Agregación de Orders e Inventory mediante GraphQL.
- Límite de profundidad de consultas GraphQL.
- Identificadores de correlación.
- Docker Compose con redes públicas y privadas.
- Suite de siete pruebas automatizadas.
- Script de restauración de datos ficticios.

### 3.2. Limitaciones identificadas

| ID | Limitación inicial | Riesgo |
|---|---|---|
| L01 | Validación de stock sin reserva atómica | Sobreventa concurrente |
| L02 | Secretos internos configurados mediante variables de entorno | Gestión insuficiente de credenciales |
| L03 | Evidencias sin matriz completa de trazabilidad | Resultados difíciles de verificar |
| L04 | Falta de validación sistemática ante caída de dependencias | Recuperación no demostrada |
| L05 | Idempotencia no integrada completamente en el frontend | Duplicación ante reintentos |
| L06 | Validación responsiva sin registro sistemático | Problemas de usabilidad no detectados |
| L07 | Pagos simulados | Integración bancaria real no demostrada |
| L08 | Sesiones almacenadas en memoria | Pérdida de sesión ante reinicio |

## 4. Alcance de validación

| ID | Requisito |
|---|---|
| R01 | Consultar catálogo real desde el frontend |
| R02 | Autenticar usuarios y proteger recursos |
| R03 | Autorizar operaciones según rol |
| R04 | Crear pedidos utilizando información oficial de Inventory |
| R05 | Garantizar persistencia verificable de pedidos |
| R06 | Evitar duplicados mediante idempotencia |
| R07 | Prevenir sobreventa mediante reserva atómica |
| R08 | Registrar y confirmar pagos simulados |
| R09 | Proteger los recursos pertenecientes a otros clientes |
| R10 | Consultar y modificar perfiles autorizados |
| R11 | Integrar GraphQL con una pantalla real |
| R12 | Limitar consultas GraphQL excesivamente profundas |
| R13 | Proteger los servicios mediante credenciales internas |
| R14 | Recuperar secretos desde Vault con mínimo privilegio |
| R15 | Mantener los servicios privados aislados del host |
| R16 | Gestionar fallos controlados y recuperación |
| R17 | Validar los recorridos en escritorio y móvil |
| R18 | Garantizar reproducibilidad y trazabilidad |

## 5. Inventario de flujos

| ID | Flujo | Rol | Pantalla o consumidor | Servicios | Riesgo | Prioridad |
|---|---|---|---|---|---|---|
| F01 | Consultar catálogo | Visitante | Inicio y productos | Gateway, Inventory | Medio | Alta |
| F02 | Iniciar sesión y acceder a recursos | Cliente | Mi cuenta | Gateway, Auth | Alto | Crítica |
| F03 | Crear pedido y registrar pago | Cliente | Carrito | Gateway, Auth, Orders, Inventory, Payments | Alto | Crítica |
| F04 | Consultar pedidos agregados | Cliente | Mi cuenta | Gateway, Auth, GraphQL, Orders, Inventory | Alto | Crítica |
| F05 | Registrar cliente | Visitante | Crear cuenta | Gateway, Auth, Clients | Alto | Alta |
| F06 | Consultar o modificar perfil | Cliente | Consumidor API autorizado | Gateway, Clients | Alto | Alta |
| F07 | Administrar productos | Administrador | Consumidor API autorizado | Gateway, Inventory | Alto | Alta |
| F08 | Actualizar estado de pedido | Operador | Consumidor API autorizado | Gateway, Orders | Alto | Alta |
| F09 | Confirmar pago simulado | Cliente u operador autorizado | Consumidor API | Gateway, Payments, Orders | Alto | Alta |
| F10 | Cerrar sesión | Usuario autenticado | Mi cuenta | Gateway, Auth | Alto | Alta |
| F11 | Recuperar credenciales internas | Servicio autorizado | Arranque de contenedores | Vault, servicios privados | Alto | Crítica |
| F12 | Recuperar servicio indisponible | Cliente | Productos, carrito o cuenta | Gateway, dependencias privadas | Alto | Crítica |

Los flujos que no dispongan de una interfaz operativa se validarán mediante su consumidor API y se declararán como integración parcial respecto del frontend.

## 6. Recorridos críticos seleccionados

### F02 — Autenticación y acceso protegido

Justificación:

Un fallo de autenticación o autorización podría permitir el acceso a información privada de clientes y pedidos.

Recorrido:

Frontend → API Gateway → Auth Service → servicio privado autorizado.

Escenarios:

- Inicio de sesión válido.
- Acceso sin sesión o después de cerrarla.
- Credenciales inválidas.
- Usuario sin rol autorizado.
- Intento de acceso a un recurso perteneciente a otro cliente.

### F03 — Creación de pedido y registro de pago

Justificación:

Representa el proceso principal del negocio y afecta inventario, pedidos, pagos e integridad de los datos.

Recorrido:

Frontend → API Gateway → Auth Service → Orders → Inventory → MongoDB → Payments.

Escenarios:

- Pedido válido y pago simulado pendiente.
- Producto agotado o cantidad inválida.
- Reintento con la misma clave de idempotencia.
- Dos solicitudes simultáneas sobre la última unidad.
- Dependencia privada indisponible y recuperación.
- Rechazo de un pago ajeno o duplicado.

### F04 — Consulta agregada mediante GraphQL

Justificación:

Permite verificar la composición real de información procedente de diferentes subsistemas y la conservación de permisos.

Recorrido:

Frontend → API Gateway → Auth Service → GraphQL Gateway → Orders e Inventory → MongoDB.

Escenarios:

- Consulta de pedidos propios.
- Consulta de pedido ajeno.
- Consulta que excede la profundidad permitida.
- Fallo de una dependencia.
- Recuperación y nueva consulta.

Los demás flujos permanecen dentro del alcance y serán evaluados mediante pruebas complementarias.

## 7. Criterios de aceptación

| ID | Requisito | Criterio observable |
|---|---|---|
| CA01 | R01 | El catálogo responde HTTP 200 y los precios y disponibilidad coinciden con Inventory |
| CA02 | R02 | Una sesión válida permite acceder a recursos protegidos; una sesión ausente o inválida recibe 401 |
| CA03 | R03 | Una operación no autorizada por rol devuelve 403 y no modifica el recurso |
| CA04 | R04 | El pedido utiliza el precio oficial y calcula correctamente su total |
| CA05 | R05 | El pedido creado existe en MongoDB y puede consultarse posteriormente |
| CA06 | R06 | Repetir una operación con la misma clave devuelve el mismo pedido sin duplicar el descuento de stock |
| CA07 | R07 | Dos solicitudes concurrentes por la última unidad no producen dos reservas exitosas |
| CA08 | R08 | El pago simulado conserva el monto y referencia del pedido; su confirmación actualiza los estados correspondientes |
| CA09 | R09 | Un cliente no puede consultar ni modificar pedidos, pagos o perfiles ajenos |
| CA10 | R10 | El cliente autorizado consulta y modifica su perfil y el cambio queda persistido |
| CA11 | R11 | La pantalla Mis pedidos presenta información agregada procedente de Orders e Inventory |
| CA12 | R12 | Una consulta GraphQL que excede la profundidad configurada devuelve errores de validación |
| CA13 | R13 | Una solicitud interna sin credencial válida es rechazada |
| CA14 | R14 | Los servicios recuperan sus secretos desde Vault y un token restringido no puede consultar rutas ajenas |
| CA15 | R15 | Los contenedores privados no publican puertos al host |
| CA16 | R16 | Un fallo controlado no se presenta como éxito; al restaurar la dependencia se comprueba la recuperación |
| CA17 | R17 | Los recorridos críticos pueden ejecutarse en escritorio y móvil sin impedir acciones esenciales |
| CA18 | R18 | Cada ejecución dispone de versión, procedimiento, resultado y evidencias identificables |

## 8. Entorno de evaluación

| Componente | Configuración prevista |
|---|---|
| Sistema operativo | Windows |
| Contenedores | Docker Desktop |
| Orquestación | Docker Compose |
| Backend | Python 3.11 y FastAPI |
| Persistencia | MongoDB 7 |
| Secret Manager | HashiCorp Vault en modo desarrollo |
| Frontend | HTML, CSS, JavaScript y Nginx |
| Navegador | Google Chrome |
| Viewport escritorio | 1920 × 1080 |
| Viewport móvil | 390 × 844, emulado |
| Zona horaria | America/Santiago |
| URL frontend | http://localhost:5500 |
| URL API Gateway | http://localhost:8000 |

Las versiones exactas, dimensiones efectivamente utilizadas y condiciones de ejecución se registrarán antes de consolidar los resultados.

## 9. Clasificación de dependencias

| Dependencia | Clasificación |
|---|---|
| API Gateway | Real |
| Auth Service | Real |
| Inventory | Real |
| Orders | Real |
| Clients | Real |
| Payments | Real, con operación de pago simulada |
| GraphQL Gateway | Real |
| MongoDB | Real |
| HashiCorp Vault | Real, configurado para laboratorio |
| Proveedor bancario externo | Simulado |
| Analítica | No incorporada al alcance funcional |
| gRPC | No incorporado al alcance funcional |

La aplicabilidad de analítica y gRPC se fundamentará mediante un registro de decisión de arquitectura.

## 10. Estrategia de ejecución

1. Identificar la versión evaluada.
2. Construir e iniciar los contenedores.
3. Comprobar la disponibilidad de los servicios.
4. Restaurar los datos ficticios.
5. Ejecutar las pruebas automatizadas.
6. Ejecutar los recorridos críticos desde el frontend.
7. Registrar solicitudes, respuestas y correlaciones.
8. Comprobar los efectos mediante consultas posteriores y MongoDB.
9. Ejecutar escenarios negativos y fallos controlados.
10. Restaurar las dependencias.
11. Repetir las pruebas desde un estado inicial equivalente.
12. Ejecutar los recorridos críticos en viewport móvil.
13. Consolidar resultados, incidencias e indicadores.

## 11. Plan de repeticiones

| Ejecución prevista | Tipo | Objetivo |
|---|---|---|
| RUN01 | Automatizada | Primera ejecución de la suite |
| RUN02 | Automatizada | Segunda ejecución independiente |
| RUN03 | Manual escritorio | Primera validación de recorridos críticos |
| RUN04 | Manual escritorio | Repetición independiente |
| RUN05 | Manual móvil | Primera validación responsiva |
| RUN06 | Manual móvil | Repetición independiente |
| RUN07 | Manual controlado | Fallos y recuperación de dependencias |
| RUN08 y siguientes | Regresión | Revalidaciones posteriores a correcciones |

Cada ejecución utilizará un identificador único. La repetición no eliminará ni reemplazará los registros anteriores.

## 12. Registro de evidencias

Las evidencias podrán incluir:

- Capturas de la interfaz.
- Solicitudes y respuestas del navegador.
- Códigos HTTP.
- Identificadores de correlación.
- Logs del API Gateway.
- Logs de Auth Service.
- Logs de los microservicios privados.
- Comprobaciones de MongoDB.
- Registros de recuperación de secretos.
- Reportes de Pytest.
- Resultados de fallos controlados.

No se publicarán contraseñas reales, cookies, tokens ni secretos.

## 13. Clasificación de resultados

- APROBADA: cumple el criterio esperado con evidencia suficiente.
- FALLIDA: la ejecución no satisface el criterio esperado.
- BLOQUEADA: una condición externa o precondición impide ejecutar la prueba.
- NO EJECUTADA: la prueba permanece pendiente.

Un rechazo esperado y correctamente implementado constituye una prueba aprobada.

Si existen resultados intermitentes, se conservarán todas las ejecuciones y el criterio no se considerará completamente demostrado hasta investigar la inconsistencia y repetir la validación.

## 14. Estrategia de análisis

Los resultados se consolidarán mediante:

- Cobertura del diseño.
- Ejecución del plan.
- Aprobación observada.
- Logro demostrado.

Cada requisito se clasificará como:

- Demostrado en el entorno evaluado.
- Parcialmente demostrado.
- No demostrado.

Las conclusiones estarán limitadas a la versión, entorno, datos y condiciones efectivamente evaluados.

## 15. Control de cambios

Toda modificación posterior del protocolo deberá registrar:

- Fecha.
- Motivo.
- Responsable.
- Versión.
- Criterios afectados.
- Pruebas que deben repetirse.

No se modificarán criterios únicamente para convertir un resultado fallido en una aprobación.

## 16. Estado del documento

Protocolo preparado para revisión del equipo.

Los criterios y escenarios corresponden a resultados esperados. Los resultados observados, evidencias, incidencias y conclusiones se incorporarán únicamente después de las ejecuciones reales.

El objetivo es obtener evidencia verificable de la integración, sin declarar funcionalidades no comprobadas.

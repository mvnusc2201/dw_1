
# Mapa de identificación de pruebas — Evaluación 3

## 1. Objetivo

Establecer una correspondencia única entre las pruebas automatizadas, las pruebas manuales, los criterios de aceptación y las evidencias del expediente de validación.

## 2. Pruebas automatizadas originales

Archivo: tests/test_eval3_integration.py

| ID | Función | Objetivo |
|---|---|---|
| P01 | test_01_private_backend_ports_are_closed | Verificar aislamiento de servicios privados |
| P02 | test_02_public_catalog_and_unauthenticated_rejection | Validar catálogo público y rechazo sin sesión |
| P03 | test_03_inventory_verbs_by_role | Comprobar autorización por roles en Inventory |
| P04 | test_04_orders_ownership_verbs_and_idempotency | Comprobar propiedad, permisos e idempotencia de pedidos |
| P05 | test_05_payments_flow_ownership_and_duplicate_prevention | Validar pagos, propiedad y prevención de duplicados |
| P06 | test_06_clients_profile_isolation_and_verbs | Verificar aislamiento y operaciones sobre perfiles |
| P07 | test_07_graphql_aggregation_permissions_and_depth_limit | Validar agregación, permisos y profundidad GraphQL |

Estas pruebas pertenecen a la línea base y deben conservarse como pruebas de regresión.

## 3. Pruebas automatizadas adicionales

Archivo: tests/test_eval3_extended.py

| ID | Función | Objetivo |
|---|---|---|
| P10 | test_p10_atomic_stock_two_customers | Evitar sobreventa concurrente |
| P11 | test_p11_idempotent_retry_and_changed_payload | Validar idempotencia y rechazo de cantidades inválidas |
| P12 | test_p12_inventory_reserve_release_idempotent | Comprobar reserva y liberación idempotentes |
| P13 | test_p13_vault_scope_and_private_secret | Verificar permisos restringidos de Vault |
| P14 | test_p14_dependency_failure_and_recovery | Validar caída y recuperación de Inventory |
| P15 | test_p15_logout_revokes_session | Comprobar rechazo después de cerrar sesión |
| P16 | test_p16_concurrent_same_idempotency_key | Prevenir pedidos duplicados concurrentes |
| P17 | test_p17_payment_recovery_when_orders_unavailable | Validar recuperación de pagos ante caída de Orders |

Los identificadores P08 y P09 se mantienen reservados y no forman parte del total de pruebas.

## 4. Resultados esperados de pruebas adicionales

| ID | Resultado esperado |
|---|---|
| P10 | Dos clientes solicitan la última unidad. Una respuesta 201 y otra 409. Stock final igual a cero |
| P11 | La misma clave devuelve el mismo pedido. Un contenido diferente recibe 409. Cantidad cero recibe 422 |
| P12 | Dos reservas con el mismo identificador descuentan stock una sola vez. Dos liberaciones restituyen stock una sola vez |
| P13 | Lectura autorizada de Vault recibe 200. Lectura ajena recibe 403. Solicitud interna sin clave recibe 403 |
| P14 | Inventory indisponible produce errores controlados. No se crea un pedido indebido y posteriormente se recupera el servicio |
| P15 | Las solicitudes protegidas posteriores al cierre de sesión reciben 401 |
| P16 | Dos solicitudes concurrentes con la misma clave generan un único pedido y un único descuento de stock |
| P17 | El fallo de Orders impide confirmar el pago. El pago permanece pendiente y puede confirmarse tras recuperar Orders |

Estos resultados son criterios esperados, no resultados observados.

## 5. Pruebas manuales

Archivo de referencia: docs/validacion/03_protocolo_manual.md

| ID | Nombre | Criterios principales |
|---|---|---|
| M01 | Inicio de sesión exitoso | CA02 CA17 |
| M02 | Acceso sin sesión | CA02 CA17 |
| M03 | Credenciales inválidas | CA02 CA17 |
| M04 | Creación de pedido y pago simulado | CA04 CA05 CA08 CA17 |
| M05 | Persistencia después de recargar | CA05 CA11 CA17 |
| M06 | Agregación GraphQL | CA11 CA17 |
| M07 | Caída controlada de Inventory | CA16 |
| M08 | Fallo de dependencia GraphQL | CA16 |
| M09 | Recuperación de secretos desde Vault | CA14 |
| M10 | Rechazo por ausencia de credencial interna | CA13 |

## 6. Distribución de ejecuciones

| Ejecución | Pruebas | Cantidad |
|---|---|---:|
| RUN01 | P01-P07 y P10-P17 | 15 |
| RUN02 | P01-P07 y P10-P17 | 15 |
| RUN03 | M01-M06 en escritorio | 6 |
| RUN04 | M01-M06 en escritorio independiente | 6 |
| RUN05 | M01-M06 en móvil emulado | 6 |
| RUN06 | M01-M06 en móvil emulado independiente | 6 |
| RUN07 | M07-M10 | 4 |
| Total | | 58 |

## 7. Descubrimiento de pruebas

Desde Evaluacion_3, ejecutar:

```powershell
python -m pytest tests/test_eval3_integration.py tests/test_eval3_extended.py --collect-only -q
```

El resultado esperado es el descubrimiento de 15 pruebas automatizadas.

La recopilación exitosa de pruebas no demuestra su aprobación.

Se deberán verificar los nombres efectivos de las funciones contra este documento y corregir cualquier diferencia.

## 8. Ejecución individual

Ejemplo para la prueba de concurrencia P10:

```powershell
python -m pytest tests/test_eval3_extended.py::test_p10_atomic_stock_two_customers -v -s
```

Ejemplo para la prueba de permisos de Vault P13:

```powershell
python -m pytest tests/test_eval3_extended.py::test_p13_vault_scope_and_private_secret -v -s
```

Ejemplo para la prueba de recuperación P14:

```powershell
python -m pytest tests/test_eval3_extended.py::test_p14_dependency_failure_and_recovery -v -s
```

Las pruebas deben ejecutarse exclusivamente sobre datos ficticios.

Algunas pruebas crean recursos, modifican inventario o detienen temporalmente contenedores.

## 9. Evidencias asociadas

Cada prueba automatizada deberá vincularse con:

- Reporte Pytest.
- Reporte XML de resultados.
- Contexto de ejecución.
- Logs relevantes.
- Identificadores de correlación cuando estén disponibles.
- Identificadores de recursos cuando corresponda.

Cada prueba manual deberá vincularse con:

- Registro de ejecución.
- Capturas de interfaz.
- Respuestas HTTP o GraphQL.
- Logs correlacionados.
- Comprobaciones de persistencia cuando corresponda.

## 10. Reglas de contabilización

- Cada función de prueba representa un caso automatizado.
- Las aserciones internas no se contabilizan como pruebas independientes.
- Las repeticiones representan ejecuciones distintas del mismo caso.
- Los rechazos esperados pueden constituir pruebas aprobadas.
- Los casos bloqueados deben registrarse separadamente.
- Las regresiones deben conservar la referencia al resultado original.
- La revisión documental de R18 y ADR-001 se registra separadamente.
- No se contabilizarán evidencias planificadas como evidencias obtenidas.

## 11. Resumen

- Pruebas automatizadas originales: 7.
- Pruebas automatizadas adicionales: 8.
- Total de pruebas automatizadas: 15.
- Pruebas manuales distintas: 10.
- Total de casos de prueba distintos: 25.
- Resultados planificados considerando repeticiones: 58.

Estado: pendiente de ejecución y comprobación definitiva.

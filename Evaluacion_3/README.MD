
# Doggy's Delivery — Evaluación 3

## 1. Descripción del proyecto

Aplicación web responsiva para la consulta de productos, gestión de clientes, registro de pedidos, pagos simulados y consulta agregada mediante GraphQL.

El proyecto continúa el caso de negocio desarrollado en las unidades anteriores e incorpora mejoras de seguridad, integración, consistencia de inventario, trazabilidad y validación sistemática.

## 2. Tecnologías utilizadas

- Python 3.11
- FastAPI
- Uvicorn
- MongoDB 7
- PyMongo
- HTTPX
- Strawberry GraphQL
- HTML, CSS y JavaScript
- Nginx
- Docker y Docker Compose
- HashiCorp Vault
- Pytest

## 3. Arquitectura

El frontend realiza solicitudes HTTP al API Gateway mediante Nginx.

El API Gateway valida las sesiones con Auth Service y enruta las solicitudes hacia los servicios privados correspondientes.

Los servicios recuperan sus credenciales internas desde HashiCorp Vault durante el arranque.

### Componentes

| Componente | Puerto interno | Acceso |
|---|---:|---|
| Frontend | 80 | localhost:5500 |
| API Gateway | 8000 | localhost:8000 |
| Auth Service | 8100 | Privado |
| Clients | 9101 | Privado |
| Inventory | 9102 | Privado |
| Orders | 9103 | Privado |
| Payments | 9104 | Privado |
| GraphQL Gateway | 9105 | Privado |
| MongoDB | 27017 | Privado |
| Vault | 8200 | Privado |

## 4. Requisitos de instalación

- Git
- Docker Desktop en ejecución
- Docker Compose
- Python 3.11 o compatible
- Navegador web actualizado

## 5. Puesta en marcha

Clonar el repositorio:

```powershell
git clone https://github.com/mvnusc2201/dw_1.git
cd dw_1/Evaluacion_3
```

Generar la configuración local:

```powershell
python scripts/init_env.py
```

El archivo .env contiene secretos del entorno de laboratorio y no debe publicarse en GitHub.

Construir e iniciar los contenedores:

```powershell
docker compose up -d --build
docker compose ps -a
```

Revisar la inicialización del administrador de secretos:

```powershell
docker compose logs vault_init
```

Comprobar que los servicios hayan recuperado sus credenciales e iniciado correctamente.

## 6. Datos de prueba

ADVERTENCIA: el siguiente comando elimina pedidos, pagos y productos existentes del entorno de prueba y restaura los datos ficticios.

Ejecutar exclusivamente sobre el volumen de laboratorio:

```powershell
docker compose exec -T inventory python scripts/seed_eval3.py
```

## 7. Acceso a la aplicación

Frontend:

http://localhost:5500

API Gateway:

http://localhost:8000

Documentación de la API:

http://localhost:8000/docs

### Cuentas ficticias

| Usuario | Contraseña de laboratorio | Rol |
|---|---|---|
| cliente | cliente123 | Cliente |
| cliente2 | cliente123 | Cliente |
| operador | operador123 | Operador |
| admin | admin123 | Administrador |

Estas cuentas son exclusivamente demostrativas. No deben utilizarse en producción.

## 8. Seguridad

La solución incorpora los siguientes controles:

- Autenticación mediante sesiones.
- Cookies HttpOnly.
- Autorización basada en roles.
- Validación de propiedad de recursos.
- Credenciales internas por microservicio.
- Recuperación de secretos mediante Vault.
- Políticas de mínimo privilegio.
- Redes privadas de Docker.
- Protección contra pedidos y pagos duplicados.
- Límite de profundidad de consultas GraphQL.
- Identificadores de correlación para trazabilidad.

## 9. Integridad del inventario

La versión incorpora una operación atómica de reserva de stock en Inventory.

Orders solicita la reserva antes de persistir un pedido.

Se contempla la compensación de reservas ante determinados fallos y duplicados.

La implementación debe validarse mediante pruebas concurrentes y escenarios de recuperación.

## 10. Pruebas automatizadas

Instalar las dependencias de prueba:

```powershell
python -m pip install -r requirements.txt
```

Ejecutar las siete pruebas originales y las ocho pruebas adicionales:

```powershell
python -m pytest tests/test_eval3_integration.py tests/test_eval3_extended.py -v
```

Las pruebas extendidas utilizan Docker para simular fallos de dependencias.

El resultado esperado del plan es la aprobación de las 15 pruebas. Los resultados observados se registrarán en el expediente de validación.

## 11. Validación reproducible

Con los contenedores operativos, ejecutar:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_validation.ps1 -RunId RUN01 -ResetTestData
```

Para una segunda ejecución independiente:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/run_validation.ps1 -RunId RUN02 -ResetTestData
```

Cada ejecución genera una carpeta independiente en:

```text
docs/evidencias_eval3/
```

Las evidencias deben revisarse y depurarse antes de publicarse, evitando exponer secretos, cookies o tokens.

## 12. Recorridos críticos

### F01 — Consulta del catálogo

Frontend -> API Gateway -> Inventory -> MongoDB.

### F02 — Autenticación y acceso protegido

Frontend -> API Gateway -> Auth Service -> servicios privados.

### F03 — Pedido y pago simulado

Frontend -> API Gateway -> Orders -> Inventory -> Payments -> MongoDB.

### F04 — Consulta agregada GraphQL

Frontend -> API Gateway -> GraphQL Gateway -> Orders e Inventory.

### F05 — Gestión de clientes

Frontend o consumidor autorizado -> API Gateway -> Clients -> MongoDB.

Los recorridos críticos seleccionados para validación profunda y sus criterios se identifican en el plan de validación.

## 13. Expediente de validación

La documentación de Evaluación 3 se organiza en:

```text
docs/validacion/
```

Incluye:

- Línea base y alcance.
- Inventario y priorización de flujos.
- Criterios de aceptación.
- Protocolos de prueba.
- Matriz de trazabilidad.
- Registro de ejecuciones.
- Bitácora de incidencias.
- Decisiones de arquitectura.
- Indicadores y conclusiones.
- Índice de evidencias.
- Contribuciones de integrantes.

## 14. Limitaciones

- Los pagos son simulados y no representan transacciones bancarias reales.
- Vault se utiliza en modo de desarrollo para fines académicos.
- Las sesiones se mantienen en memoria.
- No existe rotación dinámica de secretos.
- El entorno utiliza HTTP local, no HTTPS de producción.
- La compensación de inventario no constituye una transacción distribuida completamente atómica.
- El carrito completo no constituye una única transacción distribuida.
- La validación móvil mediante herramientas del navegador no equivale a probar dispositivos físicos.
- No se garantiza rendimiento, disponibilidad ni seguridad de producción a partir de las pruebas locales.

## 15. Detención del entorno

Detener los contenedores conservando los datos:

```powershell
docker compose down
```

No utilizar docker compose down -v salvo que se quiera eliminar deliberadamente el volumen de laboratorio.

## 16. Evaluación académica

La entrega utiliza la siguiente cadena de trazabilidad:

Requisito -> Criterio de aceptación -> Prueba -> Ejecución -> Evidencia -> Conclusión.

Los resultados fallidos, bloqueados y no ejecutados deben conservarse y documentarse.

Proyecto académico de Desarrollo Web y Móvil.
Universidad Andrés Bello.
2026.

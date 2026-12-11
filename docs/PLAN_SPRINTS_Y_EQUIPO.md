# STYH - Plan de Sprints, Riesgos y Responsabilidades del Equipo

> Documento de gestión ágil para Confluence (Proyecto Jira: **`STYH`**).

---

## 1. Resumen de Sprints y Versiones

### Sprint 1 (`v0.1` - Base Embebida y Persistencia)
- **Objetivo:** Habilitar la conectividad segura con la Raspberry Pi 3, validar el bus I2C del shield GrovePi+, lograr la lectura estable del sensor DHT en **D4**, controlar el LED en **D3** y persistir datos validados en SQLite.
- **Historias / Tareas Jira:**
  - `STYH-11`: Configuración de hardware Raspberry Pi 3 y shield GrovePi+ en D3 y D4.
  - `STYH-13`: Implementación de lectura y validación de sensor temperatura y humedad.
  - `STYH-15`: Diseño de esquema y persistencia en base de datos SQLite.
- **Entregable (`tag v0.1`):** Lectura local estable con filtrado de datos inválidos (`NaN`, `None`, fuera de rango) y almacenamiento en `sensores.db`.

### Sprint 2 (`v1.0` - Arquitectura Cliente-Servidor, Pruebas y Documentación)
- **Objetivo:** Evolucionar el prototipo a una arquitectura Cliente-Servidor con API REST en Flask, dashboard web en tiempo real, cliente de consola, pruebas funcionales automatizadas y documentación técnica.
- **Historias / Tareas Jira:**
  - `STYH-17`: Desarrollo de arquitectura cliente-servidor API REST y dashboard web.
  - `STYH-30`: Pruebas funcionales automatizadas de caja negra (`unittest`).
  - `STYH-32`: Documentación de arquitectura, componentes y sprints para Confluence.
- **Entregable (`tag v1.0`):** Sistema completo operativo en puerto `5000` con pruebas en verde y repositorio GitHub etiquetado.

---

## 2. Matriz de Riesgos y Mitigaciones

| Riesgo Identificado | Impacto | Mitigación Aplicada |
| :--- | :--- | :--- |
| Incompatibilidad de firmware GrovePi+ v1.2.2 con `grovepi.dht()` (bloqueo en bucle I2C) | Alto | Lectura directa mediante `write_i2c_block` + `read_i2c_block(9)` en `sensor_service.py` |
| Lecturas corruptas (`NaN`, `None` o picos fuera de rango físico) en sensor DHT | Medio | Función `validar_lectura()` previa a cualquier inserción en SQLite |
| Colisión en bus I2C entre hilo de muestreo y peticiones HTTP de configuración | Medio | Sincronización exclusiva con `threading.Lock()` en `SensorService` |
| Dependencia de hardware físico para ejecutar pruebas unitarias en Windows/CI | Medio | Soporte automático `MOCK_MODE` en `sensor_service.py` |
| Pérdida de conectividad o cambio de IP por enlace directo Ethernet | Bajo | Acceso por hostname mDNS (`dex.local`) y llaves SSH configuradas |

---

## 3. Reparto de Responsabilidades del Equipo

| Integrante | Rol Principal | Responsabilidades Clave |
| :--- | :--- | :--- |
| **Santiago Leiton Muñoz** | Arquitecto / Backend Embebido | Arquitectura Cliente-Servidor (`servidor.py`), API REST Flask e integración continua |
| **Luis Alberto Agudelo Jiménez** | Ingeniero de Hardware / GrovePi+ | Configuración Raspberry Pi 3, bus I2C (`0x04`), servicio DHT D4 y actuador LED D3 (`sensor_service.py`) |
| **David Esteban Lasso Leyton** | Ingeniero de Datos / Persistencia | Diseño de esquema SQLite, migración de `sensores.db`, estadísticas y consultas (`database.py`) |
| **Samuel Felipe Garcés** | Desarrollador Frontend / Cliente | Dashboard web (`templates/index.html`) y cliente de consola HTTP (`cliente.py`) |
| **Alan David Escobar** | QA / Documentación | Pruebas funcionales automatizadas (`tests/test_sistema.py`), documentación Confluence (`docs/`) y gestión Jira (`STYH`) |

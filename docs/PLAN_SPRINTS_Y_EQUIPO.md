# STYH - Plan de Sprints, Riesgos y Responsabilidades del Equipo

> Documento de gestión ágil para Confluence (Proyecto Jira: **`STYH`**).

---

## 1. Resumen de Sprints y Versiones

### Sprint 1 (`v0.1` - Base Embebida y Persistencia)
- **Objetivo:** Habilitar conectividad segura SSH con la Raspberry Pi 3, validar el bus I2C del shield GrovePi+, leer el sensor DHT en **D4**, controlar el LED en **D3** y persistir datos validados en SQLite.
- **Tareas Jira:** `STYH-11`, `STYH-13`, `STYH-15`.
- **Entregable (`tag v0.1`):** Captura estable con filtrado de `NaN`/`None` y almacenamiento en `sensores.db`.

### Sprint 2 (`v1.0` y `v1.1` - Arquitectura Cliente-Servidor, Buzzer D2, Gráficas Offline y Documentación)
- **Objetivo:** Evolucionar a arquitectura Cliente-Servidor con API REST en Flask, pantalla web interactiva 100 % offline con gráficas en Canvas, pruebas funcionales automatizadas y documentación técnica.
- **Tareas Jira:** `STYH-17`, `STYH-18`, `STYH-30`, `STYH-32`.
- **Entregables (`tag v1.0` / `tag v1.1`):** Servidor web en puerto `5000` con 3 gráficas interactivas, Buzzer en `D2` con 3 tonos, historial de eventos en SQLite y exportación CSV.

---

## 2. Gestión de Cambio e Incremento de Valor (Sprint 2)

Como parte del enfoque ágil del curso, durante el cierre del **Sprint 2 (`v1.1`)** el equipo ejecutó una **gestión de cambio planificada**: se integró el **Grove Buzzer en el puerto `D2` con tonos diferenciados (`SUBIO_UMBRAL`, `BAJO_UMBRAL`, `CRITICO`), botón de silencio y tabla `historial_eventos` en SQLite**.

Este incremento de valor permitió:
1. Diferenciar auditivamente una alerta por subida de una normalización o un estado crítico sin necesidad de mirar la pantalla.
2. Evitar saturar la base de datos registrando únicamente **transiciones reales** de umbral en `historial_eventos`.
3. Mostrar en el dashboard offline puntos de evento sobre la curva de temperatura y un visor directo de SQLite con descarga CSV.

---

## 3. Matriz de Riesgos y Mitigaciones

| Riesgo Identificado | Impacto | Mitigación Aplicada |
| :--- | :--- | :--- |
| Bloqueo de `grovepi.dht()` por firmware GrovePi+ v1.2.2 | Alto | Lectura directa I2C (`write_i2c_block` + `read_i2c_block(9)`) en `hardware.py` |
| Bloqueo del servidor web mientras suena el buzzer en `D2` | Alto | Ejecución de secuencias del buzzer en `threading.Thread` separado con `Lock` I2C |
| Falta de internet en el salón de clase | Alto | Dashboard 100 % offline con HTML5 `<canvas>`, CSS y JS nativo (cero CDNs) |
| Lecturas repetitivas de eventos cada 3 segundos | Medio | Registro en `historial_eventos` solo al detectar transición de estado |

---

## 4. Reparto de Responsabilidades del Equipo

| Integrante | Rol Principal | Responsabilidades Clave |
| :--- | :--- | :--- |
| **Santiago Leiton Muñoz** | Arquitecto / Backend Embebido | Arquitectura Cliente-Servidor (`servidor.py`), lógica de transiciones y API REST |
| **Luis Alberto Agudelo Jiménez** | Ingeniero de Hardware / GrovePi+ | Integración DHT (`D4`), LED (`D3`) y Buzzer con 3 tonos (`D2`) en `hardware.py` |
| **David Esteban Lasso Leyton** | Ingeniero de Datos / Persistencia | Esquema SQLite (`lecturas` e `historial_eventos`), estadísticas y exportación CSV (`database.py`) |
| **Samuel Felipe Garcés** | Desarrollador Frontend / Cliente | Interfaz offline con 3 gráficas en Canvas, línea de tiempo y `cliente.py` |
| **Alan David Escobar** | QA / Documentación | Pruebas `unittest` (`tests/test_sistema.py`), documentación Confluence y Jira (`STYH`) |

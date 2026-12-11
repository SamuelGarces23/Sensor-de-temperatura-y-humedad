# STYH - Arquitectura y Componentes del Sistema

> Documento técnico de referencia para Confluence. Proyecto **STYH** (Monitoreo de Temperatura y Humedad con Raspberry Pi 3 y GrovePi+).

---

## 1. Arquitectura Cliente-Servidor

El sistema implementa una arquitectura **Cliente-Servidor desacoplada** sobre red local (Ethernet/LAN):

```text
+-----------------------------------------------------------------------+
|                RASPBERRY PI 3 MODEL B V1.2 (dex.local)                |
|                                                                       |
|  +------------------+       I2C (0x04)       +---------------------+  |
|  |  Shield GrovePi+ | <====================> |  sensor_service.py  |  |
|  |  - DHT11 (D4)    |                        |  - Lectura DHT D4   |  |
|  |  - Grove LED (D3)|                        |  - Validacion datos |  |
|  +------------------+                        |  - Control LED D3   |  |
|                                              +----------+----------+  |
|                                                         |             |
|                                                         v             |
|  +------------------+   Hilo 3s / REST JSON  +----------+----------+  |
|  |   database.py    | <====================> |     servidor.py     |  |
|  |   (SQLite3)      |                        |  Flask (Puerto 5000)|  |
|  |   sensores.db    |                        |  - /api/actual      |  |
|  +------------------+                        |  - /api/lecturas    |  |
|                                              |  - /api/estadisticas|  |
|                                              |  - /api/config      |  |
|                                              |  - / (Dashboard)    |  |
|                                              +----------+----------+  |
+---------------------------------------------------------|-------------+
                                                          | HTTP / JSON
                         +--------------------------------+
                         |                                |
                         v                                v
          +-----------------------------+   +---------------------------+
          |  Navegador Web (Dashboard)  |   |   cliente.py (Consola)    |
          |  templates/index.html       |   |   Consulta y Configura    |
          +-----------------------------+   +---------------------------+
```

---

## 2. Especificación de Hardware

| Componente | Modelo / Referencia | Puerto / Bus | Función en el Sistema |
| :--- | :--- | :--- | :--- |
| **SBC** | Raspberry Pi 3 Model B V1.2 | Ethernet / Linux | Ejecución de servidor Flask, SQLite y lógica de control |
| **Shield** | GrovePi+ (Firmware v1.2.2) | I2C Bus 1 (`0x04`) | Interfaz hardware entre Raspberry Pi y módulos Grove |
| **Sensor** | Grove DHT11 (azul) / DHT22 (blanco) | Puerto Digital **D4** | Captura de temperatura (°C) y humedad relativa (%) |
| **Actuador** | Módulo Grove LED Verde | Puerto Digital **D3** | Alerta visual al superar umbral o control remoto vía API |

---

## 3. Esquema de Base de Datos SQLite (`sensores.db`)

Tabla principal: **`lecturas`**

| Columna | Tipo SQLite | Restricciones | Descripción |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Identificador único de la lectura |
| `fecha_hora` | `TEXT` | `NOT NULL` | Marca de tiempo en formato `YYYY-MM-DD HH:MM:SS` |
| `temperatura_c` | `REAL` | `NOT NULL` | Temperatura validada en grados Celsius (`-40.0` a `80.0`) |
| `humedad_pct` | `REAL` | `NOT NULL` | Humedad relativa validada en porcentaje (`0.0` a `100.0`) |
| `estado_led` | `INTEGER` | `NOT NULL DEFAULT 0` | Estado del LED en D3 (`0` = Apagado, `1` = Encendido) |

---

## 4. Documentación de Endpoints REST (`http://<IP>:5000`)

### `GET /`
- **Descripción:** Sirve la interfaz web (`templates/index.html`) que consume la API vía `fetch` cada 3 segundos.
- **Respuesta:** `200 OK` (`text/html`).

### `GET /api/actual`
- **Descripción:** Devuelve la última lectura almacenada, el estado del LED, el modo activo y el umbral configurado.
- **Respuesta `200 OK`:**
```json
{
  "lectura": {
    "id": 15,
    "fecha_hora": "2026-12-10 23:45:10",
    "temperatura_c": 25.0,
    "humedad_pct": 18.0,
    "estado_led": 0
  },
  "estado_led": 0,
  "modo_led": "auto",
  "umbral_temp": 28.0,
  "mock_mode": false
}
```

### `GET /api/lecturas?limite=20`
- **Descripción:** Retorna el historial de lecturas ordenado de la más reciente a la más antigua.
- **Parámetros:** `limite` (entero entre `1` y `500`, por defecto `20`).
- **Respuesta `200 OK`:**
```json
{
  "lecturas": [ ... ],
  "total": 20
}
```

### `GET /api/estadisticas`
- **Descripción:** Calcula totales, mínimos, máximos y promedios históricos en SQLite.
- **Respuesta `200 OK`:**
```json
{
  "total": 42,
  "temp_min": 24.0,
  "temp_max": 29.0,
  "temp_promedio": 25.4,
  "hum_min": 18.0,
  "hum_max": 22.0,
  "hum_promedio": 19.1
}
```

### `POST /api/config`
- **Descripción:** Modifica dinámicamente el umbral de temperatura o el modo del LED (`auto`, `on`, `off`).
- **Cuerpo JSON:**
```json
{
  "umbral_temp": 26.5,
  "modo_led": "auto"
}
```
- **Respuesta `200 OK`:**
```json
{
  "mensaje": "Configuracion actualizada",
  "config": {
    "umbral_temp": 26.5,
    "modo_led": "auto",
    "estado_led": 0
  }
}
```

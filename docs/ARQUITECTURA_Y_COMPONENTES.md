# STYH - Arquitectura y Componentes del Sistema (v1.1)

> Documento técnico de referencia para Confluence. Proyecto **STYH** (Monitoreo de Temperatura y Humedad con Raspberry Pi 3 y GrovePi+).

---

## 1. Arquitectura Cliente-Servidor (100 % Offline)

El sistema implementa una arquitectura **Cliente-Servidor** sobre red local Ethernet, con interfaz web interactiva construida en HTML5, CSS, JavaScript y `<canvas>` puro (sin dependencias externas de internet):

```text
+-----------------------------------------------------------------------+
|                RASPBERRY PI 3 MODEL B V1.2 (dex.local)                |
|                                                                       |
|  +-------------------+      I2C (0x04)      +----------------------+  |
|  |  Shield GrovePi+  | <==================> |     hardware.py      |  |
|  |  - DHT11 (D4)     |                      |  - Lectura DHT (D4)  |  |
|  |  - LED Verde (D3) |                      |  - LED Alerta (D3)   |  |
|  |  - Buzzer (D2)    |                      |  - Buzzer 3 tonos D2 |  |
|  +-------------------+                      +----------+-----------+  |
|                                                        |              |
|                                                        v              |
|  +-------------------+   Hilo 3s / Transiciones  +-----+------------+ |
|  |   database.py     | <=======================> |   servidor.py    | |
|  |   (SQLite3)       |                           | Flask (Puerto    | |
|  |   sensores.db:    |                           | 5000)            | |
|  |   - lecturas      |                           | - /api/estado    | |
|  |   - historial_    |                           | - /api/lecturas  | |
|  |     eventos       |                           | - /api/eventos   | |
|  +-------------------+                           | - /api/umbral    | |
|                                                  | - /api/buzzer/*  | |
|                                                  | - /api/exportar/*| |
|                                                  +-----+------------+ |
+--------------------------------------------------------|--------------+
                                                         | HTTP / JSON
                        +--------------------------------+
                        |                                |
                        v                                v
         +-----------------------------+   +---------------------------+
         |  Dashboard Web Offline      |   |   cliente.py (Consola)    |
         |  templates/index.html       |   |   Consulta y Configura    |
         |  3 Graficas Canvas + CSV    |   +---------------------------+
         +-----------------------------+
```

---

## 2. Especificación de Hardware

| Componente | Modelo / Referencia | Puerto / Bus | Función en el Sistema |
| :--- | :--- | :--- | :--- |
| **SBC** | Raspberry Pi 3 Model B V1.2 | Ethernet / Linux | Ejecución de servidor Flask, SQLite y lógica de control |
| **Shield** | GrovePi+ (Firmware v1.2.2) | I2C Bus 1 (`0x04`) | Interfaz hardware entre Raspberry Pi y módulos Grove |
| **Sensor** | Grove DHT11 (azul) | Puerto Digital **D4** | Captura de temperatura (°C) y humedad relativa (%) cada 3 s |
| **Actuador 1** | Módulo Grove LED Verde | Puerto Digital **D3** | Encendido continuo mientras `temperatura >= umbral` |
| **Actuador 2** | Módulo Grove Buzzer | Puerto Digital **D2** | Retroalimentación sonora con 3 tonos distintos en hilo separado |

### Tonos del Buzzer (`D2`)
1. **Subida / Alerta (`SUBIO_UMBRAL`)**: 3 pitidos rápidos seguidos de 1 pitido largo.
2. **Bajada / Normalización (`BAJO_UMBRAL`)**: 2 pitidos suaves cortos al regresar por debajo del umbral.
3. **Alarma Crítica (`temperatura >= umbral + 2.0`)**: secuencia intermitente rápida mientras persista el nivel crítico.

---

## 3. Esquema de Base de Datos SQLite (`sensores.db`)

### Tabla 1: `lecturas`
| Columna | Tipo SQLite | Descripción |
| :--- | :--- | :--- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Identificador único |
| `fecha_hora` | `TEXT NOT NULL` | Marca de tiempo (`YYYY-MM-DD HH:MM:SS`) |
| `temperatura` | `REAL NOT NULL` | Temperatura validada en °C |
| `humedad` | `REAL NOT NULL` | Humedad relativa validada en % |
| `estado` | `TEXT NOT NULL` | `NORMAL`, `ALERTA` o `CRITICO` |
| `led_encendido` | `INTEGER NOT NULL DEFAULT 0` | `0` = Apagado, `1` = Encendido |
| `buzzer_activo` | `INTEGER NOT NULL DEFAULT 0` | `0` = Inactivo, `1` = Sonando |

### Tabla 2: `historial_eventos`
| Columna | Tipo SQLite | Descripción |
| :--- | :--- | :--- |
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Identificador único |
| `fecha_hora` | `TEXT NOT NULL` | Marca de tiempo del evento |
| `tipo_evento` | `TEXT NOT NULL` | `SUBIO_UMBRAL`, `BAJO_UMBRAL`, `PRUEBA_BUZZER`, `SILENCIADO` |
| `temperatura` | `REAL` | Temperatura al momento del evento |
| `umbral` | `REAL` | Umbral activo al momento del evento |
| `descripcion` | `TEXT NOT NULL` | Detalle legible del evento |

---

## 4. Documentación de Endpoints REST (`http://<IP>:5000`)

- `GET /`: Sirve `templates/index.html` (3 gráficas Canvas, línea de tiempo y visor SQLite).
- `GET /api/estado`: Última lectura, umbral, estado (`NORMAL`/`ALERTA`/`CRITICO`), LED, Buzzer, estadísticas y resumen de eventos.
- `GET /api/lecturas?limite=40`: Historial de mediciones de la tabla `lecturas`.
- `GET /api/eventos?limite=50&tipo=TODOS`: Historial de transiciones y pruebas de buzzer.
- `POST /api/umbral`: Modifica el umbral en vivo (`{"umbral": 26.5}`).
- `POST /api/buzzer/probar`: Prueba un tono (`{"tipo": "subida" | "bajada" | "critico"}`).
- `POST /api/buzzer/silenciar`: Silencia o reactiva el buzzer (`{"silenciado": true | false}`).
- `GET /api/exportar/<tabla>`: Descarga `lecturas.csv` o `historial_eventos.csv`.

---

## 5. Gestión de Cambio e Incremento de Valor (Sprint 2)

Durante la iteración del **Sprint 2**, se incorporó la integración del **Grove Buzzer en el puerto `D2` con tonos diferenciados e historial de transiciones de umbral (`historial_eventos`)** como una **mejora incremental ágil**. Esta adición respondió a la necesidad de enriquecer la retroalimentación sonora y visual del sistema embebido (permitiendo distinguir entre alerta inicial, normalización y estado crítico, además de auditar exactamente cuándo se cruzó el umbral), diferenciando el producto final sin alterar la estabilidad de la arquitectura Cliente-Servidor offline.

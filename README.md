# STYH - Sistema de Monitoreo de Temperatura y Humedad (GrovePi+ / Raspberry Pi 3)

Proyecto universitario de monitoreo ambiental basado en **Raspberry Pi 3 Model B V1.2**, shield **GrovePi+**, sensor **DHT11/DHT22 (puerto D4)** y actuador **Grove LED (puerto D3)** bajo una arquitectura **Cliente-Servidor** con **Python 3, Flask y SQLite**.

## Hardware
- **Placa:** Raspberry Pi 3 Model B V1.2 (Raspbian / Linux)
- **Shield:** GrovePi+ (Bus I2C `0x04`)
- **Sensor DHT11/DHT22:** Puerto digital **D4**
- **Actuador Grove LED:** Puerto digital **D3**

## Estructura del Proyecto
- `database.py`: Capa de persistencia en SQLite (`sensores.db`).
- `sensor_service.py`: Lectura, validación y control de LED en GrovePi+ (incluye `MOCK_MODE` para pruebas fuera de la Raspberry Pi).
- `servidor.py`: Servidor Flask (puerto `5000`) con hilo de muestreo en segundo plano, API REST y dashboard web.
- `cliente.py`: Cliente de consola HTTP para consultar lecturas en tiempo real y configurar umbrales.
- `templates/index.html`: Dashboard web en tiempo real (`fetch`).
- `tests/test_sistema.py`: Pruebas funcionales automatizadas (`unittest`).
- `docs/`: Documentación técnica lista para Confluence.

## Ejecución Rápida
```bash
# En la Raspberry Pi
python3 servidor.py

# En otro terminal o PC cliente
python3 cliente.py --host 169.254.157.250

# Pruebas automatizadas
MOCK_MODE=1 python3 -m unittest discover -s tests -v
```

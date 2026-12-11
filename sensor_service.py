#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modulo de hardware GrovePi+ para lectura de DHT11/DHT22 (D4) y control de LED (D3).
Activa MOCK_MODE automaticamente si se ejecuta fuera de la Raspberry Pi o si MOCK_MODE=1.
"""

import math
import os
import random
import struct
import threading
import time

PUERTO_DHT = 4          # Puerto digital D4
TIPO_SENSOR = 0         # 0 = DHT11 (azul), 1 = DHT22 (blanco)
PUERTO_LED = 3          # Puerto digital D3
UMBRAL_DEFECTO = 28.0   # Umbral de alerta por defecto en grados Celsius

try:
    if os.environ.get("MOCK_MODE") == "1":
        raise ImportError("MOCK_MODE forzado por variable de entorno")
    import grovepi
    MOCK_MODE = False
except ImportError:
    grovepi = None
    MOCK_MODE = True


def validar_lectura(temperatura, humedad):
    """Valida que temperatura y humedad no sean None, NaN, Inf ni fuera de rango fisico."""
    if temperatura is None or humedad is None:
        return False
    try:
        t = float(temperatura)
        h = float(humedad)
    except (TypeError, ValueError):
        return False

    if math.isnan(t) or math.isnan(h) or math.isinf(t) or math.isinf(h):
        return False
    if t < -40.0 or t > 80.0:
        return False
    if h < 0.0 or h > 100.0:
        return False
    if t == 0.0 and h == 0.0:
        return False
    return True


class SensorService(object):
    """Servicio thread-safe para interactuar con el sensor DHT y el LED del GrovePi+."""

    def __init__(self, puerto_dht=PUERTO_DHT, tipo_sensor=TIPO_SENSOR,
                 puerto_led=PUERTO_LED, umbral_temp=UMBRAL_DEFECTO):
        self.puerto_dht = puerto_dht
        self.tipo_sensor = tipo_sensor
        self.puerto_led = puerto_led
        self.umbral_temp = float(umbral_temp)
        self.modo_led = "auto"  # "auto", "on", "off"
        self.estado_led = 0
        self.mock_mode = MOCK_MODE
        self._lock = threading.Lock()
        self._ultima_temp = None

        if not self.mock_mode:
            with self._lock:
                grovepi.pinMode(self.puerto_led, "OUTPUT")
                grovepi.digitalWrite(self.puerto_led, 0)

    def leer_dht(self):
        """
        Lee temperatura (C) y humedad (%) desde el sensor DHT en D4.
        Retorna (temp, hum) si la lectura es valida, o (None, None) si falla o es invalida.
        """
        if self.mock_mode:
            temp = round(random.uniform(23.5, 29.5), 2)
            hum = round(random.uniform(42.0, 58.0), 2)
            self._ultima_temp = temp
            return temp, hum

        with self._lock:
            try:
                # Lectura I2C directa compatible con firmware GrovePi+ v1.2.x y v1.3+
                grovepi.write_i2c_block(
                    grovepi.dht_temp_cmd + [self.puerto_dht, self.tipo_sensor, grovepi.unused]
                )
                time.sleep(0.6)
                bloque = grovepi.read_i2c_block(9)
                if not bloque or len(bloque) < 9:
                    return None, None
                temp = round(struct.unpack("f", bytearray(bloque[1:5]))[0], 2)
                hum = round(struct.unpack("f", bytearray(bloque[5:9]))[0], 2)
            except (IOError, OSError, struct.error):
                return None, None

        if not validar_lectura(temp, hum):
            return None, None

        self._ultima_temp = temp
        return temp, hum

    def actualizar_led(self, temperatura=None):
        """Actualiza el LED en D3 segun modo_led ('auto', 'on', 'off') y umbral_temp."""
        if temperatura is not None:
            self._ultima_temp = temperatura

        if self.modo_led == "on":
            nuevo_estado = 1
        elif self.modo_led == "off":
            nuevo_estado = 0
        else:
            temp_ref = temperatura if temperatura is not None else self._ultima_temp
            nuevo_estado = 1 if (temp_ref is not None and temp_ref >= self.umbral_temp) else 0

        if not self.mock_mode:
            with self._lock:
                try:
                    grovepi.digitalWrite(self.puerto_led, nuevo_estado)
                except (IOError, OSError):
                    pass

        self.estado_led = nuevo_estado
        return self.estado_led

    def configurar(self, umbral_temp=None, modo_led=None):
        """Actualiza el umbral de temperatura y/o el modo del LED."""
        if umbral_temp is not None:
            self.umbral_temp = float(umbral_temp)
        if modo_led is not None:
            if modo_led not in ("auto", "on", "off"):
                raise ValueError("modo_led debe ser 'auto', 'on' u 'off'")
            self.modo_led = modo_led
        self.actualizar_led()
        return {
            "umbral_temp": self.umbral_temp,
            "modo_led": self.modo_led,
            "estado_led": self.estado_led,
        }

    def apagar_led(self):
        """Apaga limpiamente el LED al detener el servidor."""
        self.modo_led = "off"
        self.estado_led = 0
        if not self.mock_mode:
            with self._lock:
                try:
                    grovepi.digitalWrite(self.puerto_led, 0)
                except (IOError, OSError):
                    pass

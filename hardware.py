#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modulo de hardware GrovePi+ para el proyecto STYH:
- Sensor DHT11/DHT22 en puerto D4
- LED verde en puerto D3
- Buzzer Grove en puerto D2 con 3 tonos distintos ejecutados en hilo separado
"""

import math
import os
import random
import struct
import threading
import time

PUERTO_DHT = 4      # Puerto digital D4
TIPO_SENSOR = 0     # 0 = DHT11 (azul), 1 = DHT22 (blanco)
PUERTO_LED = 3      # Puerto digital D3
PUERTO_BUZZER = 2   # Puerto digital D2

try:
    if os.environ.get("MOCK_MODE") == "1":
        raise ImportError("MOCK_MODE activado")
    import grovepi
    MOCK_MODE = False
except ImportError:
    grovepi = None
    MOCK_MODE = True


def validar_lectura(temperatura, humedad):
    """Verifica que temperatura y humedad no sean None, NaN, Inf ni fuera de rango."""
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


class HardwareGrove(object):
    """Controlador thread-safe para DHT (D4), LED (D3) y Buzzer (D2)."""

    def __init__(self, puerto_dht=PUERTO_DHT, tipo_sensor=TIPO_SENSOR,
                 puerto_led=PUERTO_LED, puerto_buzzer=PUERTO_BUZZER):
        self.puerto_dht = puerto_dht
        self.tipo_sensor = tipo_sensor
        self.puerto_led = puerto_led
        self.puerto_buzzer = puerto_buzzer
        self.mock_mode = MOCK_MODE

        self.led_encendido = 0
        self.buzzer_activo = 0
        self.buzzer_silenciado = False

        # Lock para que las lecturas I2C y los pitidos del buzzer no choquen
        self._i2c_lock = threading.Lock()
        self._buzzer_lock = threading.Lock()

        if not self.mock_mode:
            with self._i2c_lock:
                grovepi.pinMode(self.puerto_led, "OUTPUT")
                grovepi.pinMode(self.puerto_buzzer, "OUTPUT")
                grovepi.digitalWrite(self.puerto_led, 0)
                grovepi.digitalWrite(self.puerto_buzzer, 0)

    def _escribir_digital(self, pin, valor):
        if self.mock_mode:
            return
        with self._i2c_lock:
            try:
                grovepi.digitalWrite(pin, valor)
            except (IOError, OSError):
                pass

    def leer_dht(self):
        """
        Lee temperatura (C) y humedad (%) desde el puerto D4.
        Retorna (temp, hum) o (None, None) si la lectura falla o es invalida.
        """
        if self.mock_mode:
            temp = round(random.uniform(24.0, 30.5), 2)
            hum = round(random.uniform(40.0, 60.0), 2)
            return temp, hum

        with self._i2c_lock:
            try:
                # Lectura I2C directa compatible con firmware GrovePi+ v1.2.2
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
        return temp, hum

    def actualizar_led(self, encender):
        """Enciende (1) o apaga (0) el LED verde en D3."""
        nuevo = 1 if encender else 0
        self._escribir_digital(self.puerto_led, nuevo)
        self.led_encendido = nuevo
        return self.led_encendido

    def _reproducir_secuencia(self, pasos):
        """
        Ejecuta una lista de pares (duracion_on, duracion_off) en el buzzer D2.
        Se detiene de inmediato si el usuario silencia el buzzer.
        """
        if self.buzzer_silenciado:
            return
        if not self._buzzer_lock.acquire(False):
            # Ya hay un tono sonando en este momento
            return

        self.buzzer_activo = 1
        try:
            for on_seg, off_seg in pasos:
                if self.buzzer_silenciado:
                    break
                self._escribir_digital(self.puerto_buzzer, 1)
                time.sleep(on_seg)
                self._escribir_digital(self.puerto_buzzer, 0)
                if off_seg > 0:
                    time.sleep(off_seg)
        finally:
            self._escribir_digital(self.puerto_buzzer, 0)
            self.buzzer_activo = 0
            self._buzzer_lock.release()

    def _lanzar_tono_en_hilo(self, pasos):
        if self.buzzer_silenciado:
            return
        hilo = threading.Thread(target=self._reproducir_secuencia, args=(pasos,))
        hilo.daemon = True
        hilo.start()

    def sonar_subida(self):
        """Tono de alerta (SUBIO_UMBRAL): 3 pitidos rapidos + 1 pitido largo."""
        pasos = [
            (0.10, 0.08),
            (0.10, 0.08),
            (0.10, 0.12),
            (0.55, 0.0),
        ]
        self._lanzar_tono_en_hilo(pasos)

    def sonar_bajada(self):
        """Tono de normalizacion (BAJO_UMBRAL): 2 pitidos suaves cortos."""
        pasos = [
            (0.12, 0.12),
            (0.12, 0.0),
        ]
        self._lanzar_tono_en_hilo(pasos)

    def sonar_critico(self):
        """Tono critico (temp >= umbral + 2.0): alarma intermitente rapida."""
        pasos = [
            (0.08, 0.07),
            (0.08, 0.07),
            (0.08, 0.07),
            (0.08, 0.07),
            (0.08, 0.07),
            (0.08, 0.0),
        ]
        self._lanzar_tono_en_hilo(pasos)

    def silenciar(self, silenciado):
        """Activa o desactiva el silencio del buzzer en D2."""
        self.buzzer_silenciado = bool(silenciado)
        if self.buzzer_silenciado:
            self._escribir_digital(self.puerto_buzzer, 0)
            self.buzzer_activo = 0
        return self.buzzer_silenciado

    def apagar_todo(self):
        """Apaga limpiamente LED (D3) y Buzzer (D2) al cerrar el programa."""
        self.buzzer_silenciado = True
        self._escribir_digital(self.puerto_led, 0)
        self._escribir_digital(self.puerto_buzzer, 0)
        self.led_encendido = 0
        self.buzzer_activo = 0

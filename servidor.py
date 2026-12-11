#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servidor API REST + Dashboard Web en Flask (puerto 5000).
Ejecuta un hilo en segundo plano para leer el DHT cada 3 segundos y persistir en SQLite.
"""

import atexit
import os
import threading
import time

from flask import Flask, jsonify, render_template, request

import database
from sensor_service import SensorService

INTERVALO_SEG = 3.0

app = Flask(__name__)
app.config["DB_PATH"] = os.environ.get("DB_PATH", database.DEFAULT_DB_PATH)

database.inicializar_db(app.config["DB_PATH"])
sensor_service = SensorService()

_stop_event = threading.Event()
_hilo_sensor = None


def _bucle_lectura():
    """Hilo en segundo plano: lee sensor D4, actualiza LED D3 y guarda en SQLite."""
    while not _stop_event.is_set():
        temp, hum = sensor_service.leer_dht()
        if temp is not None and hum is not None:
            estado_led = sensor_service.actualizar_led(temp)
            database.insertar_lectura(
                temp,
                hum,
                estado_led=estado_led,
                db_path=app.config["DB_PATH"],
            )
        _stop_event.wait(INTERVALO_SEG)


def iniciar_hilo_lectura():
    """Inicia el hilo en segundo plano si no esta corriendo ya."""
    global _hilo_sensor
    if _hilo_sensor is None or not _hilo_sensor.is_alive():
        _stop_event.clear()
        _hilo_sensor = threading.Thread(target=_bucle_lectura, daemon=True)
        _hilo_sensor.start()


def detener_servidor():
    """Detiene el hilo de lectura y apaga limpiamente el LED."""
    _stop_event.set()
    sensor_service.apagar_led()


atexit.register(detener_servidor)


@app.route("/")
def index():
    """Sirve el dashboard web en tiempo real."""
    return render_template("index.html")


@app.route("/api/actual", methods=["GET"])
def api_actual():
    """Devuelve la ultima lectura, estado del LED y umbral activo."""
    db_path = app.config["DB_PATH"]
    lectura = database.obtener_lectura_actual(db_path=db_path)
    return jsonify({
        "lectura": lectura,
        "estado_led": sensor_service.estado_led,
        "modo_led": sensor_service.modo_led,
        "umbral_temp": sensor_service.umbral_temp,
        "mock_mode": sensor_service.mock_mode,
    }), 200


@app.route("/api/lecturas", methods=["GET"])
def api_lecturas():
    """Devuelve el historial de lecturas desde SQLite."""
    db_path = app.config["DB_PATH"]
    try:
        limite = int(request.args.get("limite", 20))
        if limite < 1 or limite > 500:
            return jsonify({"error": "El parametro 'limite' debe estar entre 1 y 500"}), 400
    except ValueError:
        return jsonify({"error": "El parametro 'limite' debe ser un entero"}), 400

    lecturas = database.obtener_lecturas(limite=limite, db_path=db_path)
    return jsonify({
        "lecturas": lecturas,
        "total": len(lecturas),
    }), 200


@app.route("/api/estadisticas", methods=["GET"])
def api_estadisticas():
    """Devuelve promedios, maximos y minimos de temperatura y humedad."""
    db_path = app.config["DB_PATH"]
    stats = database.obtener_estadisticas(db_path=db_path)
    return jsonify(stats), 200


@app.route("/api/config", methods=["POST"])
def api_config():
    """Permite cambiar el umbral de temperatura o forzar el estado del LED."""
    datos = request.get_json(silent=True) or {}
    umbral = datos.get("umbral_temp")
    modo_led = datos.get("modo_led")

    if modo_led is None and "estado_led" in datos:
        modo_led = "on" if bool(datos["estado_led"]) else "off"

    if umbral is not None:
        try:
            umbral = float(umbral)
            if umbral < -40.0 or umbral > 80.0:
                return jsonify({"error": "umbral_temp fuera de rango (-40 a 80 C)"}), 400
        except (TypeError, ValueError):
            return jsonify({"error": "umbral_temp invalido"}), 400

    try:
        resultado = sensor_service.configurar(umbral_temp=umbral, modo_led=modo_led)
    except ValueError as err:
        return jsonify({"error": str(err)}), 400

    return jsonify({
        "mensaje": "Configuracion actualizada",
        "config": resultado,
    }), 200


if __name__ == "__main__":
    iniciar_hilo_lectura()
    try:
        app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
    finally:
        detener_servidor()

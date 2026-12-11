#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servidor Flask (puerto 5000) para el proyecto STYH.
Lee el sensor DHT cada 3 segundos en segundo plano, controla LED (D3) y Buzzer (D2),
registra transiciones en SQLite y sirve la interfaz web 100% offline.
"""

import atexit
import csv
import io
import os
import threading

from flask import Flask, Response, jsonify, render_template, request

import database
from hardware import HardwareGrove

INTERVALO_SEG = 3.0
UMBRAL_INICIAL = 28.0

app = Flask(__name__)
app.config["DB_PATH"] = os.environ.get("DB_PATH", database.RUTA_DB_DEFECTO)

database.inicializar_db(app.config["DB_PATH"])
hw = HardwareGrove()

_estado_lock = threading.Lock()
_config_sistema = {
    "umbral": UMBRAL_INICIAL,
    "estado": "NORMAL",
    "en_alerta": None,  # None al inicio; True/False despues de la primera lectura
}

_stop_event = threading.Event()
_hilo_sensor = None


def evaluar_estado_temperatura(temp, umbral):
    """Determina si la temperatura esta NORMAL, en ALERTA o en CRITICO."""
    if temp >= umbral + 2.0:
        return "CRITICO"
    if temp >= umbral:
        return "ALERTA"
    return "NORMAL"


def procesar_lectura(temp, hum):
    """
    Evalua umbrales, detecta transiciones SUBIO_UMBRAL / BAJO_UMBRAL,
    actualiza LED y Buzzer y persiste en SQLite.
    """
    db_path = app.config["DB_PATH"]
    with _estado_lock:
        umbral = _config_sistema["umbral"]
        estaba_en_alerta = _config_sistema["en_alerta"]

        nuevo_estado = evaluar_estado_temperatura(temp, umbral)
        ahora_en_alerta = temp >= umbral

        hw.actualizar_led(ahora_en_alerta)

        if estaba_en_alerta is None:
            # Primera lectura al arrancar el servidor
            if ahora_en_alerta:
                database.insertar_evento(
                    "SUBIO_UMBRAL",
                    temp,
                    umbral,
                    "Inicio en alerta: {:.2f} C >= umbral {:.1f} C".format(temp, umbral),
                    db_path=db_path,
                )
                if nuevo_estado == "CRITICO":
                    hw.sonar_critico()
                else:
                    hw.sonar_subida()
        elif not estaba_en_alerta and ahora_en_alerta:
            database.insertar_evento(
                "SUBIO_UMBRAL",
                temp,
                umbral,
                "Temperatura supero el umbral ({:.2f} C >= {:.1f} C)".format(temp, umbral),
                db_path=db_path,
            )
            if nuevo_estado == "CRITICO":
                hw.sonar_critico()
            else:
                hw.sonar_subida()
        elif estaba_en_alerta and not ahora_en_alerta:
            database.insertar_evento(
                "BAJO_UMBRAL",
                temp,
                umbral,
                "Temperatura bajo del umbral ({:.2f} C < {:.1f} C)".format(temp, umbral),
                db_path=db_path,
            )
            hw.sonar_bajada()
        elif nuevo_estado == "CRITICO":
            # Mientras siga >= umbral + 2.0, suena alarma critica
            hw.sonar_critico()

        _config_sistema["estado"] = nuevo_estado
        _config_sistema["en_alerta"] = ahora_en_alerta

    database.insertar_lectura(
        temperatura=temp,
        humedad=hum,
        estado=nuevo_estado,
        led_encendido=hw.led_encendido,
        buzzer_activo=hw.buzzer_activo,
        db_path=db_path,
    )


def _bucle_sensor():
    """Hilo en segundo plano que consulta el DHT11 en D4 cada 3 segundos."""
    while not _stop_event.is_set():
        temp, hum = hw.leer_dht()
        if temp is not None and hum is not None:
            procesar_lectura(temp, hum)
        _stop_event.wait(INTERVALO_SEG)


def iniciar_hilo_sensor():
    """Inicia el hilo de monitoreo si aun no esta activo."""
    global _hilo_sensor
    if _hilo_sensor is None or not _hilo_sensor.is_alive():
        _stop_event.clear()
        _hilo_sensor = threading.Thread(target=_bucle_sensor)
        _hilo_sensor.daemon = True
        _hilo_sensor.start()


def detener_servidor():
    """Detiene el hilo y apaga limpiamente LED (D3) y Buzzer (D2)."""
    _stop_event.set()
    hw.apagar_todo()


atexit.register(detener_servidor)


@app.route("/")
def index():
    """Sirve la pantalla web interactiva offline."""
    return render_template("index.html")


@app.route("/api/estado", methods=["GET"])
@app.route("/api/actual", methods=["GET"])
def api_estado():
    """Devuelve la ultima lectura, estado del sistema, LED, Buzzer y estadisticas."""
    db_path = app.config["DB_PATH"]
    lectura = database.obtener_lectura_actual(db_path=db_path)
    stats = database.obtener_estadisticas(db_path=db_path)
    resumen = database.obtener_resumen_eventos(db_path=db_path)

    with _estado_lock:
        umbral = _config_sistema["umbral"]
        estado = _config_sistema["estado"]

    return jsonify({
        "lectura": lectura,
        "umbral": umbral,
        "estado": estado,
        "led_encendido": hw.led_encendido,
        "buzzer_activo": hw.buzzer_activo,
        "buzzer_silenciado": hw.buzzer_silenciado,
        "estadisticas": stats,
        "resumen_eventos": resumen,
        "mock_mode": hw.mock_mode,
    }), 200


@app.route("/api/lecturas", methods=["GET"])
def api_lecturas():
    """Devuelve las ultimas N lecturas de SQLite."""
    db_path = app.config["DB_PATH"]
    try:
        limite = int(request.args.get("limite", 40))
        if limite < 1 or limite > 500:
            return jsonify({"error": "limite debe estar entre 1 y 500"}), 400
    except ValueError:
        return jsonify({"error": "limite invalido"}), 400

    lecturas = database.obtener_lecturas(limite=limite, db_path=db_path)
    return jsonify({
        "lecturas": lecturas,
        "total": len(lecturas),
    }), 200


@app.route("/api/eventos", methods=["GET"])
def api_eventos():
    """Devuelve el historial de transiciones y eventos del buzzer."""
    db_path = app.config["DB_PATH"]
    tipo = request.args.get("tipo", "TODOS")
    try:
        limite = int(request.args.get("limite", 50))
    except ValueError:
        limite = 50

    eventos = database.obtener_eventos(limite=limite, tipo=tipo, db_path=db_path)
    resumen = database.obtener_resumen_eventos(db_path=db_path)
    return jsonify({
        "eventos": eventos,
        "resumen": resumen,
        "total": len(eventos),
    }), 200


@app.route("/api/estadisticas", methods=["GET"])
def api_estadisticas():
    """Devuelve estadisticas historicas de temperatura y humedad."""
    db_path = app.config["DB_PATH"]
    return jsonify(database.obtener_estadisticas(db_path=db_path)), 200


@app.route("/api/umbral", methods=["POST"])
@app.route("/api/config", methods=["POST"])
def api_umbral():
    """Actualiza el umbral de temperatura en vivo y evalua el estado actual."""
    datos = request.get_json(silent=True) or {}
    nuevo_umbral = datos.get("umbral")
    if nuevo_umbral is None:
        nuevo_umbral = datos.get("umbral_temp")

    if nuevo_umbral is None:
        return jsonify({"error": "Debe enviar el campo 'umbral'"}), 400

    try:
        nuevo_umbral = float(nuevo_umbral)
        if nuevo_umbral < -40.0 or nuevo_umbral > 80.0:
            return jsonify({"error": "El umbral debe estar entre -40 y 80 C"}), 400
    except (TypeError, ValueError):
        return jsonify({"error": "Valor de umbral invalido"}), 400

    with _estado_lock:
        _config_sistema["umbral"] = nuevo_umbral
        umbral_guardado = _config_sistema["umbral"]

    # Reevaluar inmediatamente con la ultima lectura registrada si existe
    ultima = database.obtener_lectura_actual(db_path=app.config["DB_PATH"])
    if ultima is not None:
        procesar_lectura(ultima["temperatura"], ultima["humedad"])

    return jsonify({
        "mensaje": "Umbral actualizado correctamente",
        "umbral": umbral_guardado,
    }), 200


@app.route("/api/buzzer/probar", methods=["POST"])
def api_probar_buzzer():
    """Reproduce manualmente uno de los 3 tonos y registra PRUEBA_BUZZER en SQLite."""
    datos = request.get_json(silent=True) or {}
    tipo = datos.get("tipo", "subida")
    db_path = app.config["DB_PATH"]

    if hw.buzzer_silenciado:
        return jsonify({
            "error": "El buzzer esta silenciado. Activelo primero para probar el tono."
        }), 409

    with _estado_lock:
        umbral = _config_sistema["umbral"]
    ultima = database.obtener_lectura_actual(db_path=db_path)
    temp_actual = ultima["temperatura"] if ultima else None

    if tipo == "subida":
        hw.sonar_subida()
        desc = "Prueba manual: tono de alerta por subida de umbral"
    elif tipo == "bajada":
        hw.sonar_bajada()
        desc = "Prueba manual: tono suave de bajada / normalizacion"
    elif tipo == "critico":
        hw.sonar_critico()
        desc = "Prueba manual: tono de alarma critica intermitente"
    else:
        return jsonify({"error": "Tipo de tono invalido (use subida, bajada o critico)"}), 400

    database.insertar_evento("PRUEBA_BUZZER", temp_actual, umbral, desc, db_path=db_path)
    return jsonify({"mensaje": desc, "tipo": tipo}), 200


@app.route("/api/buzzer/silenciar", methods=["POST"])
def api_silenciar_buzzer():
    """Silencia o reactiva el buzzer en D2 y registra el evento en SQLite."""
    datos = request.get_json(silent=True) or {}
    if "silenciado" in datos:
        silenciado = bool(datos["silenciado"])
    else:
        silenciado = not hw.buzzer_silenciado

    estado_silencio = hw.silenciar(silenciado)
    db_path = app.config["DB_PATH"]
    with _estado_lock:
        umbral = _config_sistema["umbral"]
    ultima = database.obtener_lectura_actual(db_path=db_path)
    temp_actual = ultima["temperatura"] if ultima else None

    desc = "Buzzer silenciado desde la web" if estado_silencio else "Buzzer reactivado desde la web"
    database.insertar_evento("SILENCIADO", temp_actual, umbral, desc, db_path=db_path)

    return jsonify({
        "buzzer_silenciado": estado_silencio,
        "mensaje": desc,
    }), 200


@app.route("/api/exportar/<tabla>", methods=["GET"])
def api_exportar_csv(tabla):
    """Exporta la tabla 'lecturas' o 'historial_eventos' en formato CSV."""
    db_path = app.config["DB_PATH"]
    if tabla == "lecturas":
        filas = database.obtener_lecturas(limite=500, db_path=db_path)
        columnas = ["id", "fecha_hora", "temperatura", "humedad", "estado", "led_encendido", "buzzer_activo"]
    elif tabla == "historial_eventos":
        filas = database.obtener_eventos(limite=500, db_path=db_path)
        columnas = ["id", "fecha_hora", "tipo_evento", "temperatura", "umbral", "descripcion"]
    else:
        return jsonify({"error": "Tabla no valida"}), 404

    salida = io.StringIO()
    writer = csv.writer(salida)
    writer.writerow(columnas)
    for fila in filas:
        writer.writerow([fila.get(col) for col in columnas])

    return Response(
        salida.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename={}.csv".format(tabla)},
    )


if __name__ == "__main__":
    iniciar_hilo_sensor()
    try:
        app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
    finally:
        detener_servidor()

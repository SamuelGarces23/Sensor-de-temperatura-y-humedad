#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cliente de consola independiente que consume la API REST del servidor Flask
para mostrar lecturas en tiempo real y configurar el umbral de alerta o el buzzer.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request


def peticion_json(url, datos=None, timeout=5):
    """Realiza una peticion HTTP GET o POST JSON y retorna el diccionario decodificado."""
    cuerpo = None
    cabeceras = {}
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
        cabeceras["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=cuerpo, headers=cabeceras)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(
        description="Cliente de consola para el servidor de monitoreo STYH"
    )
    parser.add_argument("--host", default="169.254.157.250", help="IP o hostname de la Raspberry Pi")
    parser.add_argument("--port", type=int, default=5000, help="Puerto del servidor Flask")
    parser.add_argument("--intervalo", type=float, default=3.0, help="Segundos entre consultas")
    parser.add_argument("--umbral", type=float, default=None, help="Nuevo umbral de temperatura (C)")
    parser.add_argument("--probar-buzzer", choices=["subida", "bajada", "critico"], default=None,
                        help="Prueba un tono del buzzer en D2")
    parser.add_argument("--una-vez", action="store_true", help="Consultar una sola vez y salir")
    args = parser.parse_args()

    base_url = "http://{}:{}".format(args.host, args.port)

    if args.umbral is not None:
        try:
            resp = peticion_json(base_url + "/api/umbral", datos={"umbral": args.umbral})
            print("[UMBRAL] {}".format(resp))
        except urllib.error.URLError as err:
            print("[ERROR] No se pudo conectar a {}: {}".format(base_url, err))
            sys.exit(1)

    if args.probar_buzzer is not None:
        try:
            resp = peticion_json(base_url + "/api/buzzer/probar", datos={"tipo": args.probar_buzzer})
            print("[BUZZER] {}".format(resp))
        except urllib.error.URLError as err:
            print("[ERROR] {}".format(err))

    print("Conectado a {} (Ctrl+C para salir)...\n".format(base_url))
    try:
        while True:
            try:
                est = peticion_json(base_url + "/api/estado")
                lectura = est.get("lectura")
                led_txt = "ON" if est.get("led_encendido") == 1 else "OFF"
                buz_txt = "SILENCIADO" if est.get("buzzer_silenciado") else ("ON" if est.get("buzzer_activo") else "LISTO")
                stats = est.get("estadisticas") or {}
                if lectura:
                    print(
                        "[{}] Temp: {:5.2f} C | Hum: {:5.2f} % | Estado: {} | LED D3: {} | Buzzer D2: {} | Umbral: {:.1f} C | Total DB: {}".format(
                            lectura["fecha_hora"],
                            lectura["temperatura"],
                            lectura["humedad"],
                            est.get("estado", "NORMAL"),
                            led_txt,
                            buz_txt,
                            est.get("umbral", 28.0),
                            stats.get("total", 0),
                        )
                    )
                else:
                    print("[ESPERA] Aun no hay lecturas registradas en el servidor.")
            except urllib.error.URLError as err:
                print("[ERROR RED] {}".format(err))

            if args.una_vez:
                break
            time.sleep(args.intervalo)
    except KeyboardInterrupt:
        print("\nCliente detenido.")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Capa de persistencia en SQLite para el proyecto STYH.
Gestiona dos tablas: 'lecturas' (mediciones cada 3s) y 'historial_eventos'
(transiciones de umbral y acciones sobre el buzzer).
"""

import os
import sqlite3
from datetime import datetime

RUTA_DB_DEFECTO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sensores.db")


def obtener_conexion(db_path=RUTA_DB_DEFECTO):
    """Abre una conexion SQLite con acceso a columnas por nombre."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_db(db_path=RUTA_DB_DEFECTO):
    """Crea las tablas 'lecturas' e 'historial_eventos' si no existen."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()

        # Si existe una tabla 'lecturas' de una version anterior con esquema distinto,
        # la respaldamos para crear el esquema nuevo sin errores.
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='lecturas'"
        )
        if cursor.fetchone() is not None:
            cursor.execute("PRAGMA table_info(lecturas)")
            cols = [fila["name"] for fila in cursor.fetchall()]
            if "temperatura" not in cols or "buzzer_activo" not in cols:
                cursor.execute("DROP TABLE IF EXISTS lecturas_respaldo_v1")
                cursor.execute("ALTER TABLE lecturas RENAME TO lecturas_respaldo_v1")

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS lecturas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_hora TEXT NOT NULL,
                temperatura REAL NOT NULL,
                humedad REAL NOT NULL,
                estado TEXT NOT NULL,
                led_encendido INTEGER NOT NULL DEFAULT 0,
                buzzer_activo INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS historial_eventos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_hora TEXT NOT NULL,
                tipo_evento TEXT NOT NULL,
                temperatura REAL,
                umbral REAL,
                descripcion TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _ahora_texto():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def insertar_lectura(temperatura, humedad, estado="NORMAL",
                     led_encendido=0, buzzer_activo=0,
                     fecha_hora=None, db_path=RUTA_DB_DEFECTO):
    """Guarda una medicion validada en la tabla 'lecturas' y retorna su id."""
    if fecha_hora is None:
        fecha_hora = _ahora_texto()

    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO lecturas
                (fecha_hora, temperatura, humedad, estado, led_encendido, buzzer_activo)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                fecha_hora,
                float(temperatura),
                float(humedad),
                str(estado),
                int(led_encendido),
                int(buzzer_activo),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def insertar_evento(tipo_evento, temperatura, umbral, descripcion,
                    fecha_hora=None, db_path=RUTA_DB_DEFECTO):
    """Registra una transicion de umbral o evento de buzzer en 'historial_eventos'."""
    if fecha_hora is None:
        fecha_hora = _ahora_texto()

    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO historial_eventos
                (fecha_hora, tipo_evento, temperatura, umbral, descripcion)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                fecha_hora,
                str(tipo_evento),
                float(temperatura) if temperatura is not None else None,
                float(umbral) if umbral is not None else None,
                str(descripcion),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def obtener_lecturas(limite=40, db_path=RUTA_DB_DEFECTO):
    """Devuelve las ultimas N lecturas ordenadas de la mas reciente a la mas antigua."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, fecha_hora, temperatura, humedad, estado, led_encendido, buzzer_activo
            FROM lecturas
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limite),),
        )
        return [dict(fila) for fila in cursor.fetchall()]
    finally:
        conn.close()


def obtener_lectura_actual(db_path=RUTA_DB_DEFECTO):
    """Retorna la medicion mas reciente o None si la tabla esta vacia."""
    filas = obtener_lecturas(limite=1, db_path=db_path)
    return filas[0] if filas else None


def obtener_eventos(limite=50, tipo=None, db_path=RUTA_DB_DEFECTO):
    """Devuelve el historial de eventos, opcionalmente filtrado por tipo_evento."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        if tipo and tipo != "TODOS":
            cursor.execute(
                """
                SELECT id, fecha_hora, tipo_evento, temperatura, umbral, descripcion
                FROM historial_eventos
                WHERE tipo_evento = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (tipo, int(limite)),
            )
        else:
            cursor.execute(
                """
                SELECT id, fecha_hora, tipo_evento, temperatura, umbral, descripcion
                FROM historial_eventos
                ORDER BY id DESC
                LIMIT ?
                """,
                (int(limite),),
            )
        return [dict(fila) for fila in cursor.fetchall()]
    finally:
        conn.close()


def obtener_resumen_eventos(db_path=RUTA_DB_DEFECTO):
    """Cuenta cuantos eventos de cada tipo hay en historial_eventos."""
    resumen = {
        "SUBIO_UMBRAL": 0,
        "BAJO_UMBRAL": 0,
        "PRUEBA_BUZZER": 0,
        "SILENCIADO": 0,
    }
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT tipo_evento, COUNT(*) AS cantidad
            FROM historial_eventos
            GROUP BY tipo_evento
            """
        )
        for fila in cursor.fetchall():
            tipo = fila["tipo_evento"]
            if tipo in resumen:
                resumen[tipo] = fila["cantidad"]
        return resumen
    finally:
        conn.close()


def obtener_estadisticas(db_path=RUTA_DB_DEFECTO):
    """Calcula minimos, maximos y promedios historicos de temperatura y humedad."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                MIN(temperatura) AS temp_min,
                MAX(temperatura) AS temp_max,
                AVG(temperatura) AS temp_promedio,
                MIN(humedad) AS hum_min,
                MAX(humedad) AS hum_max,
                AVG(humedad) AS hum_promedio
            FROM lecturas
            """
        )
        fila = cursor.fetchone()
        if fila is None or fila["total"] == 0:
            return {
                "total": 0,
                "temp_min": None,
                "temp_max": None,
                "temp_promedio": None,
                "hum_min": None,
                "hum_max": None,
                "hum_promedio": None,
            }
        return {
            "total": fila["total"],
            "temp_min": round(fila["temp_min"], 2),
            "temp_max": round(fila["temp_max"], 2),
            "temp_promedio": round(fila["temp_promedio"], 2),
            "hum_min": round(fila["hum_min"], 2),
            "hum_max": round(fila["hum_max"], 2),
            "hum_promedio": round(fila["hum_promedio"], 2),
        }
    finally:
        conn.close()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Capa de persistencia SQLite para almacenar y consultar lecturas ambientales.
"""

import os
import sqlite3
from datetime import datetime

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sensores.db")


def obtener_conexion(db_path=DEFAULT_DB_PATH):
    """Retorna una conexion SQLite configurada con acceso por nombre de columna."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def inicializar_db(db_path=DEFAULT_DB_PATH):
    """Crea la tabla lecturas si no existe y asegura compatibilidad de columnas."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS lecturas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_hora TEXT NOT NULL,
                temperatura_c REAL NOT NULL,
                humedad_pct REAL NOT NULL,
                estado_led INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        # Migracion segura si existe una tabla v0.1 sin la columna estado_led
        cursor.execute("PRAGMA table_info(lecturas)")
        columnas = [fila["name"] for fila in cursor.fetchall()]
        if "estado_led" not in columnas:
            cursor.execute(
                "ALTER TABLE lecturas ADD COLUMN estado_led INTEGER NOT NULL DEFAULT 0"
            )
        conn.commit()
    finally:
        conn.close()


def _fila_a_dict(fila):
    """Convierte un sqlite3.Row de lecturas a diccionario serializable en JSON."""
    if fila is None:
        return None
    return {
        "id": fila["id"],
        "fecha_hora": fila["fecha_hora"],
        "temperatura_c": fila["temperatura_c"],
        "humedad_pct": fila["humedad_pct"],
        "estado_led": fila["estado_led"],
    }


def insertar_lectura(temperatura_c, humedad_pct, estado_led=0,
                     fecha_hora=None, db_path=DEFAULT_DB_PATH):
    """Inserta una lectura valida en SQLite y retorna su ID."""
    if fecha_hora is None:
        fecha_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO lecturas (fecha_hora, temperatura_c, humedad_pct, estado_led)
            VALUES (?, ?, ?, ?)
            """,
            (fecha_hora, float(temperatura_c), float(humedad_pct), int(estado_led)),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def obtener_lecturas(limite=20, db_path=DEFAULT_DB_PATH):
    """Retorna las ultimas N lecturas ordenadas de la mas reciente a la mas antigua."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, fecha_hora, temperatura_c, humedad_pct, estado_led
            FROM lecturas
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limite),),
        )
        return [_fila_a_dict(fila) for fila in cursor.fetchall()]
    finally:
        conn.close()


def obtener_lectura_actual(db_path=DEFAULT_DB_PATH):
    """Retorna la lectura mas reciente almacenada o None si no hay registros."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, fecha_hora, temperatura_c, humedad_pct, estado_led
            FROM lecturas
            ORDER BY id DESC
            LIMIT 1
            """
        )
        return _fila_a_dict(cursor.fetchone())
    finally:
        conn.close()


def obtener_estadisticas(db_path=DEFAULT_DB_PATH):
    """Calcula total, minimo, maximo y promedio de temperatura y humedad."""
    conn = obtener_conexion(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                MIN(temperatura_c) AS temp_min,
                MAX(temperatura_c) AS temp_max,
                AVG(temperatura_c) AS temp_promedio,
                MIN(humedad_pct) AS hum_min,
                MAX(humedad_pct) AS hum_max,
                AVG(humedad_pct) AS hum_promedio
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

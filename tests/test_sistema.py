#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas funcionales automatizadas (caja negra) con unittest para el sistema STYH.
"""

import json
import os
import tempfile
import unittest

os.environ["MOCK_MODE"] = "1"

import database
import sensor_service
import servidor


class TestValidacionSensor(unittest.TestCase):
    """Verifica el filtrado de lecturas erroneas o fisicamente imposibles."""

    def test_rechaza_none_y_nan(self):
        self.assertFalse(sensor_service.validar_lectura(None, 50.0))
        self.assertFalse(sensor_service.validar_lectura(25.0, None))
        self.assertFalse(sensor_service.validar_lectura(float("nan"), 50.0))
        self.assertFalse(sensor_service.validar_lectura(25.0, float("nan")))
        self.assertFalse(sensor_service.validar_lectura(float("inf"), 50.0))

    def test_rechaza_valores_fuera_de_rango(self):
        self.assertFalse(sensor_service.validar_lectura(-45.0, 50.0))
        self.assertFalse(sensor_service.validar_lectura(85.0, 50.0))
        self.assertFalse(sensor_service.validar_lectura(25.0, -1.0))
        self.assertFalse(sensor_service.validar_lectura(25.0, 105.0))
        self.assertFalse(sensor_service.validar_lectura(0.0, 0.0))

    def test_acepta_lecturas_validas(self):
        self.assertTrue(sensor_service.validar_lectura(25.0, 48.5))
        self.assertTrue(sensor_service.validar_lectura(-10.0, 80.0))
        self.assertTrue(sensor_service.validar_lectura(40.0, 10.0))


class TestPersistenciaSQLite(unittest.TestCase):
    """Verifica insercion, consulta y estadisticas en SQLite temporal."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_sensores.db")
        database.inicializar_db(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_insertar_y_consultar_lecturas(self):
        id1 = database.insertar_lectura(24.0, 40.0, estado_led=0,
                                        fecha_hora="2026-12-10 10:00:00", db_path=self.db_path)
        id2 = database.insertar_lectura(30.0, 60.0, estado_led=1,
                                        fecha_hora="2026-12-10 10:00:03", db_path=self.db_path)
        self.assertEqual(id1, 1)
        self.assertEqual(id2, 2)

        actual = database.obtener_lectura_actual(db_path=self.db_path)
        self.assertIsNotNone(actual)
        self.assertEqual(actual["id"], 2)
        self.assertEqual(actual["temperatura_c"], 30.0)
        self.assertEqual(actual["estado_led"], 1)

        historial = database.obtener_lecturas(limite=10, db_path=self.db_path)
        self.assertEqual(len(historial), 2)
        self.assertEqual(historial[0]["id"], 2)

        stats = database.obtener_estadisticas(db_path=self.db_path)
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["temp_min"], 24.0)
        self.assertEqual(stats["temp_max"], 30.0)
        self.assertEqual(stats["temp_promedio"], 27.0)
        self.assertEqual(stats["hum_min"], 40.0)
        self.assertEqual(stats["hum_max"], 60.0)
        self.assertEqual(stats["hum_promedio"], 50.0)


class TestApiRestServidor(unittest.TestCase):
    """Pruebas de caja negra sobre los endpoints HTTP del servidor Flask."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "api_test.db")
        database.inicializar_db(self.db_path)
        database.insertar_lectura(25.5, 45.0, estado_led=0,
                                  fecha_hora="2026-12-10 12:00:00", db_path=self.db_path)
        database.insertar_lectura(29.0, 50.0, estado_led=1,
                                  fecha_hora="2026-12-10 12:00:03", db_path=self.db_path)

        servidor.app.config["TESTING"] = True
        servidor.app.config["DB_PATH"] = self.db_path
        self.client = servidor.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_actual(self):
        resp = self.client.get("/api/actual")
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data.decode("utf-8"))
        self.assertIn("lectura", data)
        self.assertIn("estado_led", data)
        self.assertIn("umbral_temp", data)
        self.assertEqual(data["lectura"]["temperatura_c"], 29.0)

    def test_get_lecturas(self):
        resp = self.client.get("/api/lecturas?limite=5")
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data.decode("utf-8"))
        self.assertIn("lecturas", data)
        self.assertEqual(data["total"], 2)

    def test_get_estadisticas(self):
        resp = self.client.get("/api/estadisticas")
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data.decode("utf-8"))
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["temp_min"], 25.5)
        self.assertEqual(data["temp_max"], 29.0)

    def test_post_config_y_dashboard(self):
        resp = self.client.post(
            "/api/config",
            data=json.dumps({"umbral_temp": 27.5, "modo_led": "on"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.data.decode("utf-8"))
        self.assertEqual(data["config"]["umbral_temp"], 27.5)
        self.assertEqual(data["config"]["estado_led"], 1)

        resp_html = self.client.get("/")
        self.assertEqual(resp_html.status_code, 200)


if __name__ == "__main__":
    unittest.main()

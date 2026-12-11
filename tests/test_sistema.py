#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pruebas funcionales automatizadas (caja negra) con unittest para el sistema STYH.
Verifica validacion de sensores, SQLite (lecturas + historial_eventos),
transiciones de umbral y endpoints REST de Flask en modo MOCK.
"""

import json
import os
import tempfile
import unittest

os.environ["MOCK_MODE"] = "1"

import database
import hardware
import servidor


class TestValidacionHardware(unittest.TestCase):
    """Verifica el filtrado de lecturas erroneas y control del buzzer en MOCK_MODE."""

    def test_rechaza_none_nan_y_fuera_de_rango(self):
        self.assertFalse(hardware.validar_lectura(None, 50.0))
        self.assertFalse(hardware.validar_lectura(25.0, None))
        self.assertFalse(hardware.validar_lectura(float("nan"), 50.0))
        self.assertFalse(hardware.validar_lectura(float("inf"), 50.0))
        self.assertFalse(hardware.validar_lectura(-45.0, 50.0))
        self.assertFalse(hardware.validar_lectura(85.0, 50.0))
        self.assertFalse(hardware.validar_lectura(25.0, 105.0))
        self.assertFalse(hardware.validar_lectura(0.0, 0.0))
        self.assertTrue(hardware.validar_lectura(25.0, 48.5))


class TestPersistenciaSQLite(unittest.TestCase):
    """Verifica las dos tablas principales: lecturas e historial_eventos."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_sensores.db")
        database.inicializar_db(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_lecturas_y_eventos(self):
        database.insertar_lectura(24.0, 40.0, "NORMAL", 0, 0,
                                  fecha_hora="2026-12-11 10:00:00", db_path=self.db_path)
        database.insertar_lectura(30.0, 60.0, "CRITICO", 1, 1,
                                  fecha_hora="2026-12-11 10:00:03", db_path=self.db_path)

        actual = database.obtener_lectura_actual(db_path=self.db_path)
        self.assertIsNotNone(actual)
        self.assertEqual(actual["temperatura"], 30.0)
        self.assertEqual(actual["estado"], "CRITICO")
        self.assertEqual(actual["buzzer_activo"], 1)

        database.insertar_evento("SUBIO_UMBRAL", 30.0, 28.0, "Subio umbral", db_path=self.db_path)
        database.insertar_evento("BAJO_UMBRAL", 26.0, 28.0, "Bajo umbral", db_path=self.db_path)

        eventos = database.obtener_eventos(db_path=self.db_path)
        self.assertEqual(len(eventos), 2)
        resumen = database.obtener_resumen_eventos(db_path=self.db_path)
        self.assertEqual(resumen["SUBIO_UMBRAL"], 1)
        self.assertEqual(resumen["BAJO_UMBRAL"], 1)


class TestApiRestServidor(unittest.TestCase):
    """Pruebas de caja negra sobre endpoints REST, transiciones y CSV."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "api_test.db")
        database.inicializar_db(self.db_path)

        servidor.app.config["TESTING"] = True
        servidor.app.config["DB_PATH"] = self.db_path
        servidor._config_sistema["umbral"] = 28.0
        servidor._config_sistema["en_alerta"] = None
        servidor.hw.silenciar(False)
        self.client = servidor.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_transiciones_umbral_sin_duplicados(self):
        # Lectura normal -> sube -> se mantiene -> baja
        servidor.procesar_lectura(25.0, 50.0)
        servidor.procesar_lectura(28.5, 50.0)
        servidor.procesar_lectura(29.0, 50.0)
        servidor.procesar_lectura(26.0, 50.0)

        eventos = database.obtener_eventos(db_path=self.db_path)
        tipos = [e["tipo_evento"] for e in eventos]
        self.assertEqual(tipos.count("SUBIO_UMBRAL"), 1)
        self.assertEqual(tipos.count("BAJO_UMBRAL"), 1)

    def test_endpoints_principales(self):
        servidor.procesar_lectura(25.5, 45.0)
        self.assertEqual(self.client.get("/").status_code, 200)

        r_est = self.client.get("/api/estado")
        self.assertEqual(r_est.status_code, 200)
        d_est = json.loads(r_est.data.decode("utf-8"))
        self.assertEqual(d_est["lectura"]["temperatura"], 25.5)

        r_lec = self.client.get("/api/lecturas?limite=10")
        self.assertEqual(r_lec.status_code, 200)
        self.assertEqual(json.loads(r_lec.data.decode("utf-8"))["total"], 1)

        r_umb = self.client.post(
            "/api/umbral",
            data=json.dumps({"umbral": 24.0}),
            content_type="application/json",
        )
        self.assertEqual(r_umb.status_code, 200)

        r_buz = self.client.post(
            "/api/buzzer/probar",
            data=json.dumps({"tipo": "subida"}),
            content_type="application/json",
        )
        self.assertEqual(r_buz.status_code, 200)

        r_sil = self.client.post(
            "/api/buzzer/silenciar",
            data=json.dumps({"silenciado": True}),
            content_type="application/json",
        )
        self.assertEqual(r_sil.status_code, 200)

        r_csv = self.client.get("/api/exportar/lecturas")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("text/csv", r_csv.content_type)


if __name__ == "__main__":
    unittest.main()

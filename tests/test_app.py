import os
import unittest
from uuid import uuid4

from dotenv import load_dotenv
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from campus import create_app


class CampusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        load_dotenv(".env")
        dsn = os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL")
        if not dsn:
            raise RuntimeError("Укажите DATABASE_URL в .env перед запуском проверок.")
        connection = psycopg.connect(dsn, connect_timeout=3, autocommit=True)
        cls.addClassCleanup(connection.close)
        schema_name = f"test_campus_{uuid4().hex}"
        schema = sql.Identifier(schema_name)
        connection.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        cls.addClassCleanup(
            connection.execute, sql.SQL("DROP SCHEMA {} CASCADE").format(schema)
        )
        cls.app = create_app(
            {
                "DATABASE_URL": make_conninfo(
                    dsn, options=f"-c search_path={schema_name}"
                ),
                "SECRET_KEY": "testing-only",
                "ADMIN_LOGIN": "tester",
                "ADMIN_PASSWORD": "testing-only",
                "SESSION_COOKIE_SECURE": False,
                "TESTING": True,
            }
        )
        runner = cls.app.test_cli_runner()
        for command in ("init-db", "seed-db", "init-db"):
            result = runner.invoke(args=[command])
            if result.exception:
                raise result.exception
            if result.exit_code:
                raise RuntimeError(result.output)

    def setUp(self):
        self.client = self.app.test_client()

    def login(self):
        response = self.client.get("/api/session")
        self.headers = {"X-CSRF-Token": response.json["csrf_token"]}
        response = self.client.post(
            "/api/session",
            headers=self.headers,
            json={"login": "tester", "password": "testing-only"},
        )
        self.assertEqual(response.status_code, 200)
        self.headers = {"X-CSRF-Token": response.json["csrf_token"]}

    def test_auth_health_and_logging(self):
        with self.assertLogs(self.app.logger, level="INFO") as logs:
            health = self.client.get("/health")
            self.assertEqual(health.json, {"status": "ok", "database": "ok"})
            self.assertEqual(self.client.get("/api/rooms").status_code, 401)
        self.assertIn(
            f"GET /health status=200 request_id={health.headers['X-Request-ID']}",
            logs.output[0],
        )
        self.assertEqual(
            self.client.get("/registry/rooms").headers["Location"], "/login"
        )
        self.assertEqual(self.client.get("/api/reports/space").status_code, 401)
        self.assertEqual(self.client.post("/api/session", json={}).status_code, 403)
        self.login()
        self.assertEqual(
            self.client.delete("/api/session", headers=self.headers).status_code, 204
        )
        self.assertEqual(self.client.get("/api/rooms").status_code, 401)

    def test_inventory(self):
        self.login()
        for name in ("buildings", "departments", "types", "rooms"):
            self.assertEqual(self.client.get("/registry/" + name).status_code, 200)
            self.assertEqual(
                self.client.get("/registry/" + name + "/new").status_code, 200
            )
        room = self.client.get("/api/rooms/1").json
        self.assertEqual(float(room["area_m2"]), 60)
        self.assertEqual(float(room["volume_m3"]), 180)
        result = self.client.get("/api/reports/space").json
        self.assertEqual(result["total"]["rooms"], 2)
        self.assertEqual(float(result["total"]["volume_m3"]), 300)
        self.assertIn("Итого", self.client.get("/reports/space").get_data(as_text=True))

    def test_floors(self):
        self.login()
        building = {"name": "А", "address": "Учебная, 1", "floors": 2}
        self.assertEqual(
            self.client.put(
                "/api/buildings/1", headers=self.headers, json=building
            ).status_code,
            409,
        )
        self.assertEqual(
            self.client.delete("/api/buildings/1", headers=self.headers).status_code,
            409,
        )
        room = {
            "building_id": 1,
            "type_id": 1,
            "department_id": 1,
            "floor": 4,
            "number": "401",
            "length_m": "4.50",
            "width_m": 2,
            "height_m": 3,
        }

        def add(**changes):
            return self.client.post(
                "/api/rooms", headers=self.headers, json=room | changes
            )

        self.assertEqual(add(floor=5).status_code, 409)
        self.assertEqual(add(length_m=0).status_code, 400)
        self.assertEqual(add(number="201").status_code, 409)
        created = add()
        self.assertEqual(created.status_code, 201)
        address = created.headers["Location"]
        updated = self.client.put(
            address, headers=self.headers, json=room | {"width_m": 3}
        )
        self.assertEqual(float(updated.json["area_m2"]), 13.5)
        self.assertEqual(
            self.client.delete(address, headers=self.headers).status_code, 204
        )
        self.assertEqual(self.client.get(address).status_code, 404)

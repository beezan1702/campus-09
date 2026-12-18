from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path

import click
import psycopg
from flask import current_app, g
from flask.cli import with_appcontext
from psycopg import errors, sql
from psycopg.rows import dict_row

from .catalog import ENTITIES, InputError


def connection():
    if "db" not in g:
        g.db = psycopg.connect(
            current_app.config["DATABASE_URL"],
            row_factory=dict_row,
            connect_timeout=3,
            autocommit=True,
        )
    return g.db


def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def write_transaction(entity):
    db = connection()
    try:
        with db.transaction():
            if entity in {"buildings", "rooms"}:
                db.execute("LOCK TABLE buildings IN SHARE ROW EXCLUSIVE MODE")
            yield db
    except errors.UniqueViolation as error:
        raise InputError(
            "Запись с таким названием или номером уже существует.", 409
        ) from error
    except errors.ForeignKeyViolation as error:
        raise InputError(
            "Есть связанные записи или одна из выбранных записей отсутствует.", 409
        ) from error


def get_record(entity, record_id):
    if not 1 <= record_id <= 2_147_483_647:
        raise InputError("Запись не найдена.", 404)
    query = sql.SQL("SELECT * FROM {} WHERE id = %s").format(sql.Identifier(entity))
    record = connection().execute(query, (record_id,)).fetchone()
    if record is None:
        raise InputError("Запись не найдена.", 404)
    return record


def list_records(entity):
    query = sql.SQL("SELECT * FROM {} ORDER BY id DESC").format(sql.Identifier(entity))
    return connection().execute(query).fetchall()


def labels(entity):
    return {row["id"]: row["name"] for row in list_records(entity)}


def check_floor(db, entity, values, record_id):
    if entity == "rooms":
        building = get_record("buildings", values["building_id"])
        if values["floor"] > building["floors"]:
            raise InputError("Этаж помещения выше последнего этажа корпуса.", 409)
    elif entity == "buildings" and record_id is not None:
        occupied = db.execute(
            "SELECT number FROM rooms WHERE building_id = %s AND floor > %s LIMIT 1",
            (record_id, values["floors"]),
        ).fetchone()
        if occupied:
            raise InputError(
                f"На исключаемом этаже есть помещение {occupied['number']}.", 409
            )


def save_record(entity, values, record_id=None):
    table = sql.Identifier(entity)
    columns = [sql.Identifier(key) for key in values]
    with write_transaction(entity) as db:
        if record_id is not None:
            get_record(entity, record_id)
        check_floor(db, entity, values, record_id)
        if record_id is None:
            query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
                table,
                sql.SQL(", ").join(columns),
                sql.SQL(", ").join([sql.Placeholder()] * len(columns)),
            )
            record = db.execute(query, tuple(values.values())).fetchone()
        else:
            assignments = [sql.SQL("{} = %s").format(column) for column in columns]
            query = sql.SQL("UPDATE {} SET {} WHERE id = %s RETURNING *").format(
                table,
                sql.SQL(", ").join(assignments),
            )
            record = db.execute(query, (*values.values(), record_id)).fetchone()
        if record is None:
            raise InputError("Запись не найдена.", 404)
        return record


def delete_record(entity, record_id):
    if not 1 <= record_id <= 2_147_483_647:
        raise InputError("Запись не найдена.", 404)
    with write_transaction(entity) as db:
        query = sql.SQL("DELETE FROM {} WHERE id = %s").format(sql.Identifier(entity))
        if db.execute(query, (record_id,)).rowcount == 0:
            raise InputError("Запись не найдена.", 404)


@click.command("init-db")
@with_appcontext
def init_db():
    schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    db = connection()
    with db.transaction():
        db.execute(schema)
    click.echo("Схема базы данных установлена.")


@click.command("seed-db")
@click.option("--if-empty", is_flag=True)
@with_appcontext
def seed_db(if_empty):
    db = connection()
    with db.transaction():
        db.execute("LOCK TABLE buildings IN SHARE ROW EXCLUSIVE MODE")
        for entity in ENTITIES:
            query = sql.SQL("SELECT 1 FROM {} LIMIT 1").format(sql.Identifier(entity))
            if db.execute(query).fetchone():
                if if_empty:
                    return
                raise click.ClickException("Для примера требуется пустая база.")
        building = save_record(
            "buildings", {"name": "А", "address": "Учебная, 1", "floors": 4}
        )
        lab = save_record("types", {"name": "Лаборатория"})
        dept = save_record(
            "departments", {"name": "Информатика", "head": "Ирина Соколова"}
        )
        for number, floor, length, width in [("201", 2, 10, 6), ("301", 3, 8, 5)]:
            save_record(
                "rooms",
                {
                    "building_id": building["id"],
                    "department_id": dept["id"],
                    "type_id": lab["id"],
                    "number": number,
                    "floor": floor,
                    "length_m": length,
                    "width_m": width,
                    "height_m": 3,
                },
            )
    click.echo("Созданы две учебные аудитории.")


def report():
    rows = (
        connection()
        .execute("""
        SELECT b.name AS building, d.name AS department, count(*) AS rooms,
               sum(r.area_m2) AS area_m2, sum(r.volume_m3) AS volume_m3
        FROM rooms r
        JOIN buildings b ON b.id = r.building_id
        JOIN departments d ON d.id = r.department_id
        GROUP BY b.id, d.id
        ORDER BY b.name, d.name
    """)
        .fetchall()
    )
    total = {"rooms": sum(row["rooms"] for row in rows)}
    for field in ("area_m2", "volume_m3"):
        total[field] = sum((row[field] for row in rows), Decimal(0))
    return {"groups": rows, "total": total}

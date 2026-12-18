from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re


@dataclass(frozen=True)
class Field:
    key: str
    title: str
    kind: str = "text"
    limit: int = 100
    relation: str = ""


@dataclass(frozen=True)
class Entity:
    title: str
    fields: tuple[Field, ...]


ENTITIES = {
    "buildings": Entity(
        "Корпуса",
        (
            Field("name", "Корпус"),
            Field("address", "Адрес", limit=180),
            Field("floors", "Этажей", "integer"),
        ),
    ),
    "departments": Entity(
        "Подразделения",
        (
            Field("name", "Подразделение"),
            Field("head", "Руководитель"),
        ),
    ),
    "types": Entity("Типы помещений", (Field("name", "Назначение"),)),
    "rooms": Entity(
        "Помещения",
        (
            Field("building_id", "Корпус", "relation", relation="buildings"),
            Field("number", "Номер", limit=20),
            Field("floor", "Этаж", "integer"),
            Field("department_id", "Подразделение", "relation", relation="departments"),
            Field("type_id", "Тип", "relation", relation="types"),
            Field("length_m", "Длина, м", "decimal"),
            Field("width_m", "Ширина, м", "decimal"),
            Field("height_m", "Высота, м", "decimal"),
        ),
    ),
}


class InputError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def parse_field(field, value):
    if field.kind == "text":
        if (
            not isinstance(value, str)
            or not 1 <= len(value.strip()) <= field.limit
            or "\x00" in value
        ):
            raise ValueError
        value.encode("utf-8")
        return value.strip()
    if field.kind in {"integer", "relation"}:
        if type(value) not in {str, int} or not re.fullmatch(
            r"[0-9]{1,10}", str(value)
        ):
            raise ValueError
        number = int(value)
        if not 1 <= number <= 2_147_483_647:
            raise ValueError
        return number
    if type(value) not in {str, int, float}:
        raise ValueError
    raw = str(value).strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,10}(\.[0-9]{1,2})?", raw):
        raise ValueError
    number = Decimal(raw)
    if not 0 < number <= Decimal("9999.99"):
        raise ValueError
    return number


def validate(entity, data):
    extra = set(data) - {field.key for field in entity.fields}
    if extra:
        raise InputError("Запрос содержит неизвестные поля.")
    values = {}
    for field in entity.fields:
        try:
            values[field.key] = parse_field(field, data.get(field.key))
        except (ValueError, InvalidOperation) as error:
            raise InputError(f"Проверьте поле «{field.title}».") from error
    return values

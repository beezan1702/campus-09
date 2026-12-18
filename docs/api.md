# HTTP API

GET /api/session создаёт сессию и возвращает csrf_token. Сохраняйте cookie. Для POST /api/session передайте JSON с login и password и заголовок X-CSRF-Token. Для дальнейших POST, PUT, DELETE используйте новый токен из ответа. DELETE /api/session завершает сеанс.

GET /api/{раздел} возвращает items, POST создаёт запись (201 и Location). GET /api/{раздел}/{id} читает запись, PUT заменяет все входные поля, DELETE удаляет (204). Тело — объект application/json. Все поля ниже обязательны.

| Раздел | Входные поля |
|---|---|
| buildings | name, address, floors |
| departments | name, head |
| types | name |
| rooms | building_id, department_id, type_id, number, floor, length_m, width_m, height_m |

Пример POST /api/rooms для заполненной демонстрационной базы

    {"building_id":1,"department_id":1,"type_id":1,"number":"401","floor":4,"length_m":10,"width_m":6,"height_m":3}

GET /api/reports/space возвращает groups и total с rooms, area_m2, volume_m3. Десятичные значения возвращаются строкой. Площади и объёмы вычисляются базой. GET /health доступен без входа, возвращает 200 или 503.

Ошибки содержат error и status. Коды 400 — данные, 401 — авторизация, 403 — токен, 404 — адрес или запись, 409 — конфликт, 415 — формат, 503 — ошибка БД. Для диагностики сопоставьте X-Request-ID с журналом.

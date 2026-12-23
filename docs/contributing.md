# Порядок приёмки

Задача с критериями → ветка feature от develop → небольшие коммиты → проверка разницы → PR в develop → отзыв и исправления → merge commit. Релизная ветка идёт из develop в main с аннотированным тегом и обратно в develop. Срочное исправление от main возвращают в обе ветки.

В активном окружении с отдельной БД для тестов выполните до слияния

    python -m pip check
    python -m compileall -q campus tests
    python -m unittest discover -s tests -v
    git diff --check develop...HEAD
    git check-ignore -v .env .venv/pyvenv.cfg .local/settings.json

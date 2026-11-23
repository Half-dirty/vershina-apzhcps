# Каталог исходных автоматических проверок

28 тестовых функций, 42 запуска с учётом параметров: 3 модульных и 39 интеграционных проверок. Все интеграционные проверки работают с отдельной тестовой PostgreSQL; рабочие базы не используются.

Это каталог проверок исходной версии для дальнейшей ЛР7. Он не заменяет требуемые реальные сборки FEATURE/FIX, DEV, PROD и демонстрацию ошибки в коде. Проверки F7 здесь относятся к общему расчёту интервала; готовность самого фильтра интерфейса F7 пока не заявляется.

| Проверка | Тип / количество | Функция теста | Модули и данные | Ожидаемый результат |
|---|---|---|---|---|
| T01 | UNIT / 1 | test_date_bounds_include_whole_last_day | date_bounds: обе даты 01.07.2026 | Правая граница — начало следующего дня; длина интервала 86400 с. |
| T02 | UNIT / 1 | test_reversed_period_is_rejected | date_bounds: 02.07.2026–01.07.2026 | Обратный интервал отклоняется исключением ValueError. |
| T03 | UNIT / 1 | test_period_form_rejects_reversed_dates | PeriodForm: обратный интервал 02.07–01.07 | Форма невалидна, ошибочный период не используется в запросах. |
| T04 | INTEGRATION / 1 | test_create_mountain | save_mountain + PostgreSQL: новая гора, высота 500 | Гора сохраняется, получает ID и правильную высоту. |
| T05 | INTEGRATION / 1 | test_invalid_height_fires_hook_and_persists_no_mountain | save_mountain + Event: высота 0 | Гора не создаётся; отказ сохраняется с кодом INVALID_INPUT. |
| T06 | INTEGRATION / 1 | test_unused_mountain_can_be_updated | save_mountain: гора без групп, новое имя и высота | Изменение сохраняется в БД. |
| T07 | INTEGRATION / 1 | test_used_mountain_cannot_be_updated_and_hook_is_called | save_mountain: гора с группой; перехват сигнала | Изменение запрещено, имя сохранено, hook вызван один раз, событие MOUNTAIN_IN_USE. |
| T08 | INTEGRATION / 1 | test_add_member | add_member: существующий альпинист, открытая группа | В составе ровно указанный альпинист. |
| T09 | INTEGRATION / 1 | test_duplicate_member_rejected | add_member: повторное включение того же участника | Повтор отклонён, участник один, событие DUPLICATE_MEMBER. |
| T10 | INTEGRATION / 1 | test_membership_unique_constraint | Membership: повторная пара group/climber напрямую в БД | Уникальное ограничение PostgreSQL вызывает IntegrityError. |
| T11 | INTEGRATION / 1 | test_empty_group_cannot_finish | finish_group: пустая группа, конец через сутки | Отказ, ended_at остаётся пустым. |
| T12 | INTEGRATION / 1 | test_invalid_finish_date_rolls_back | finish_group: участник есть, конец за секунду до начала | Отказ и откат ended_at, событие INVALID_DATES. |
| T13 | INTEGRATION / 1 | test_finish_freezes_membership | Завершение группы с участником, затем попытка добавить второго | Состав завершённой группы не меняется, участник остаётся один. |
| T14 | INTEGRATION / 1 | test_f4_people_unique_across_overlapping_ascents | climbers_in_period: один человек в двух пересекающихся выходах | Человек возвращается один раз; дубликатов нет. |
| T15 | INTEGRATION / 1 | test_overlap_includes_end_boundary_and_excludes_next_day | overlapping_groups: конец 03.07 00:00, другая группа начинает 04.07 | Граничное пересечение 03.07 включено, следующий день исключён. |
| T16 | INTEGRATION / 1 | test_f6_repeated_ascents_and_zero_pairs | climber_mountain_counts: два завершённых выхода и свободная гора | Для пары участник/использованная гора — 2; для свободной горы — 0. |
| T17 | INTEGRATION / 1 | test_f9_unique_people_and_empty_mountain | mountain_totals: один человек в двух завершённых группах, свободная гора | Уникальных людей на первой горе — 1; на свободной — 0. |
| T18 | INTEGRATION / 1 | test_active_ascent_not_in_completed_statistics | mountain_totals: участник только в открытой группе | Незавершённое восхождение не увеличивает итог посещения горы. |
| T19 | INTEGRATION / 7 | test_pages_require_login | HTTP GET без входа: home, mountains, climbers, groups, group_new, reports, journal | Каждый из 7 маршрутов отвечает 302 и перенаправляет на вход. |
| T20 | INTEGRATION / 1 | test_unauthorized_post_cannot_create_record | HTTP POST создания горы без входа | Перенаправление 302; в БД не появилось гор. |
| T21 | INTEGRATION / 1 | test_server_rejects_direct_update_of_used_mountain | Прямой HTTP POST изменения горы с группой от вошедшего сотрудника | Форма отвечает 200 с отказом; имя не изменено, событие MOUNTAIN_IN_USE. |
| T22 | INTEGRATION / 1 | test_invalid_form_records_hook_event | HTTP POST создания горы: пустое имя, высота 0 | Форма отвечает 200 с ошибкой; зарегистрировано INVALID_INPUT. |
| T23 | INTEGRATION / 1 | test_f1_history_chronological | HTTP GET истории горы: ранняя и поздняя группы | В контексте ответа сначала ранняя, затем поздняя группа. |
| T24 | INTEGRATION / 9 | test_pages_render_for_authenticated_user | HTTP GET после входа: 9 основных страниц и форм | Каждый из 9 маршрутов успешно отрисован, статус 200. |
| T25 | INTEGRATION / 1 | test_create_group_through_http | HTTP POST новой группы с горой и началом 01.08.2026 09:00 | Перенаправление 302; новая группа найдена в PostgreSQL. |
| T26 | INTEGRATION / 1 | test_health_reports_environment_and_database | GET /health/ при доступной тестовой базе | JSON содержит status=ok. |
| T27 | INTEGRATION / 1 | test_logout_requires_post | GET и POST logout после авторизации | GET запрещён (405), POST завершает сеанс с перенаправлением 302. |
| T28 | INTEGRATION / 1 | test_csrf_protection | Django Client с enforce_csrf_checks, POST без CSRF токена | Создание альпиниста отклонено с HTTP 403. |

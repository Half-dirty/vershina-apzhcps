# Полный каталог тестов приложения

43 функции pytest, 63 запуска: 3 модульных и 60 интеграционных. PostgreSQL в отдельной тестовой БД. Дополнительно CI выполняет 20 проверок ограниченного протокола доставки.

T01–T33 — исходные 50 случаев ЛР7; их снимок сохранён в docs/evidence/lr7/test-catalog.json и test-cases.json. T34–T43 — примечание, телефон и дополнительные граничные проверки ЛР8.

| ID / функция | Модули и данные | Ожидаемый результат | Запуски |
|---|---|---|---|
| T01 test_date_bounds_include_whole_last_day | date_bounds: обе даты 01.07.2026 | Правая граница — начало следующего дня; длина интервала 86400 с. | 1 |
| T02 test_reversed_period_is_rejected | date_bounds: 02.07.2026–01.07.2026 | Обратный интервал отклоняется исключением ValueError. | 1 |
| T03 test_period_form_rejects_reversed_dates | PeriodForm: обратный интервал 02.07–01.07 | Форма невалидна, ошибочный период не используется в запросах. | 1 |
| T04 test_create_mountain | save_mountain + PostgreSQL: новая гора, высота 500 | Гора сохраняется, получает ID и правильную высоту. | 1 |
| T05 test_invalid_height_fires_hook_and_persists_no_mountain | save_mountain + Event: высота 0 | Гора не создаётся; отказ сохраняется с кодом INVALID_INPUT. | 1 |
| T06 test_unused_mountain_can_be_updated | save_mountain: гора без групп, новое имя и высота | Изменение сохраняется в БД. | 1 |
| T07 test_used_mountain_cannot_be_updated_and_hook_is_called | save_mountain: гора с группой; перехват сигнала | Изменение запрещено, имя сохранено, hook вызван один раз, событие MOUNTAIN_IN_USE. | 1 |
| T08 test_add_member | add_member: существующий альпинист, открытая группа | В составе ровно указанный альпинист. | 1 |
| T09 test_duplicate_member_rejected | add_member: повторное включение того же участника | Повтор отклонён, участник один, событие DUPLICATE_MEMBER. | 1 |
| T10 test_membership_unique_constraint | Membership: повторная пара group/climber напрямую в БД | Уникальное ограничение PostgreSQL вызывает IntegrityError. | 1 |
| T11 test_empty_group_cannot_finish | finish_group: пустая группа, конец через сутки | Отказ, ended_at остаётся пустым. | 1 |
| T12 test_invalid_finish_date_rolls_back | finish_group: участник есть, конец за секунду до начала | Отказ и откат ended_at, событие INVALID_DATES. | 1 |
| T13 test_finish_freezes_membership | Завершение группы с участником, затем попытка добавить второго | Состав завершённой группы не меняется, участник остаётся один. | 1 |
| T14 test_f4_people_unique_across_overlapping_ascents | climbers_in_period: один человек в двух пересекающихся выходах | Человек возвращается один раз; дубликатов нет. | 1 |
| T15 test_overlap_includes_end_boundary_and_excludes_next_day | overlapping_groups: конец 03.07 00:00, другая группа начинает 04.07 | Граничное пересечение 03.07 включено, следующий день исключён. | 1 |
| T16 test_f6_repeated_ascents_and_zero_pairs | climber_mountain_counts: два завершённых выхода и свободная гора | Для пары участник/использованная гора — 2; для свободной горы — 0. | 1 |
| T17 test_f9_unique_people_and_empty_mountain | mountain_totals: один человек в двух завершённых группах, свободная гора | Уникальных людей на первой горе — 1; на свободной — 0. | 1 |
| T18 test_active_ascent_not_in_completed_statistics | mountain_totals: участник только в открытой группе | Незавершённое восхождение не увеличивает итог посещения горы. | 1 |
| T19 test_pages_require_login | HTTP GET без входа: home, mountains, climbers, groups, group_new, reports, journal | Каждый из 7 маршрутов отвечает 302 и перенаправляет на вход. | 7 |
| T20 test_unauthorized_post_cannot_create_record | HTTP POST создания горы без входа | Перенаправление 302; в БД не появилось гор. | 1 |
| T21 test_server_rejects_direct_update_of_used_mountain | Прямой HTTP POST изменения горы с группой от вошедшего сотрудника | Форма отвечает 200 с отказом; имя не изменено, событие MOUNTAIN_IN_USE. | 1 |
| T22 test_invalid_form_records_hook_event | HTTP POST создания горы: пустое имя, высота 0 | Форма отвечает 200 с ошибкой; зарегистрировано INVALID_INPUT. | 1 |
| T23 test_f1_history_chronological | HTTP GET истории горы: ранняя и поздняя группы | В контексте ответа сначала ранняя, затем поздняя группа. | 1 |
| T24 test_pages_render_for_authenticated_user | HTTP GET после входа: 9 основных страниц и форм | Каждый из 9 маршрутов успешно отрисован, статус 200. | 9 |
| T25 test_create_group_through_http | HTTP POST новой группы с горой и началом 01.08.2026 09:00 | Перенаправление 302; новая группа найдена в PostgreSQL. | 1 |
| T26 test_health_reports_environment_and_database | GET /health/ при доступной тестовой базе | JSON содержит status=ok. | 1 |
| T27 test_logout_requires_post | GET и POST logout после авторизации | GET запрещён (405), POST завершает сеанс с перенаправлением 302. | 1 |
| T28 test_csrf_protection | Django Client с enforce_csrf_checks, POST без CSRF токена | Создание альпиниста отклонено с HTTP 403. | 1 |
| T29 test_f7_inclusive_day_and_open_ascent | F7: GET /groups за 03.07.2026; закрытая на границе, открытая, будущая и другая вершина | HTTP 200; три пересекающиеся группы, будущая исключена | 1 |
| T30 test_f7_period_intersects_selected_mountain | F7: тот же день и ID выбранной горы; groups + overlapping_groups + PostgreSQL | Две группы этой горы; ID и скрытое поле mountain сохранены | 1 |
| T31 test_f7_invalid_period_does_not_show_unfiltered_history | F7: четыре набора: 04.07→03.07; только 03.07; last=not-a-date; обе даты 31.12.9999 | Для каждого: HTTP 200, ошибка формы, пустой результат и Event INVALID_INPUT | 4 |
| T32 test_f7_blank_period_restores_full_history | F7: GET с first=last=""; четыре группы PostgreSQL | Форма не связана с периодом; возвращены все четыре группы | 1 |
| T33 test_f7_empty_result_has_clear_message | F7: GET за 01.01.2020, когда восхождений нет | Пустой результат и понятное сообщение об отсутствии восхождений | 1 |
| T34 test_note_saves_for_open_group | POST note открытой группе без участников | Примечание сохранено; группа открыта, состав пуст | 1 |
| T35 test_note_is_optional_and_editable_for_closed_group | Завершённая группа с участником, исходное note=NULL | Примечание изменено, завершение и состав сохранены | 1 |
| T36 test_note_can_be_cleared | Существующее примечание, POST пустого значения | note становится NULL | 1 |
| T37 test_invalid_note_keeps_existing_data_and_records_rejection | 1001 символ вместо сохранённого примечания | HTTP 200 и ошибка; старое значение сохранено, INVALID_INPUT | 1 |
| T38 test_phone_optional_existing_record | Исходный альпинист без телефона, GET списка | NULL допустим; HTTP 200, поле телефона доступно | 1 |
| T39 test_phone_saved_without_replacing_person | Редактирование существующего ID, вымышленный номер +7 (000) 000-00-00 | Телефон сохранён; прежние ФИО/адрес и количество записей сохранены | 1 |
| T40 test_phone_cleared_to_null | POST пустого телефона вместо существующего | Телефон становится NULL, успешный redirect | 1 |
| T41 test_invalid_phone_preserves_record_and_logs_rejection | Некорректный not-a-phone и нежелательное новое ФИО | Ошибка формы; прежняя запись сохранена, INVALID_INPUT | 1 |
| T42 test_invalid_mountain_filter_returns_form_error | Четыре неверных mountain: ², слишком большой ID, -1, mountain | HTTP 200; понятная ошибка, пустой результат и INVALID_INPUT | 4 |
| T43 test_f4_last_calendar_date_is_rejected_without_server_error | Интервал 9999-12-31–9999-12-31 | Ошибка формы вместо 500; люди не показаны, INVALID_INPUT | 1 |

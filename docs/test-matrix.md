# Связь функций ТЗ с текущими проверками

Проверки находятся в club/tests/test_rules.py и test_period_filter.py: 33 функции, 50 запусков с параметрами. Полное описание каждого теста — test-catalog.json/.md. Успешные прогоны PostgreSQL подтверждены TeamCity в ЛР5–ЛР6.

| Требование | Проверки | Состояние |
|---|---|---|
| F1 | test_f1_history_chronological | Проверена сортировка и выбор вершины |
| F2 | test_create_mountain; test_invalid_height_fires_hook_and_persists_no_mountain | Успех, неверная высота и hook |
| F3 | test_unused_mountain_can_be_updated; test_used_mountain_cannot_be_updated_and_hook_is_called; test_server_rejects_direct_update_of_used_mountain | Свободная и связанная вершина; прямой POST |
| F4 | test_f4_people_unique_across_overlapping_ascents; test_overlap_includes_end_boundary_and_excludes_next_day | Пересечение и уникальность |
| F5 | test_add_member; test_duplicate_member_rejected; test_membership_unique_constraint; test_finish_freezes_membership | Добавление, дубликат, ограничение БД и фиксация |
| F6 | test_f6_repeated_ascents_and_zero_pairs | Повторное восхождение и нулевая пара |
| F7 | test_f7_inclusive_day_and_open_ascent; test_f7_period_intersects_selected_mountain; test_f7_invalid_period_does_not_show_unfiltered_history; test_f7_blank_period_restores_full_history; test_f7_empty_result_has_clear_message | 8 прямых HTTP-проверок: границы, открытые группы, вершина, 4 ошибки, сброс, пустой ответ |
| F8 | test_create_group_through_http | Создание через сервер |
| F9 | test_f9_unique_people_and_empty_mountain; test_active_ascent_not_in_completed_statistics | Уникальные люди, пустая гора, открытый выход |
| Завершение | test_empty_group_cannot_finish; test_invalid_finish_date_rolls_back; test_finish_freezes_membership | Ошибки, откат и фиксация |
| Вход | test_pages_require_login; test_unauthorized_post_cannot_create_record; test_logout_requires_post; test_csrf_protection | Закрытый доступ и CSRF |
| Интерфейс | test_pages_render_for_authenticated_user; браузерные скриншоты | Основные страницы и фактический вход |

Чистые модульные проверки: date_bounds и валидация периода. Проверки с БД и HTTP считаются интеграционными.
Прямыми проверками охвачены 9 из 9 функций F1–F9 выбранного функционального перечня ТЗ: 100% по этому перечню, выше требуемых 40%. Это не покрытие строк кода и не полнота всех сценариев. Сборки с плохим кодом и успех FEATURE/DEV/PROD фиксируются отдельно в docs/evidence/lr7.

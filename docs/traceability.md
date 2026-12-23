# Матриця вимог

| Вимога | Варіант використання | Модуль і код | Перевірка |
|---|---|---|---|
| FR-01 | Реєстрація, вхід, вихід, профіль | M01. `api/accounts.py`, `services/accounts.py`, `AuthPage.tsx`, `Profile.tsx` | `test_registration_unique_personal_and_verified_login`, `test_logout_and_expiry_are_server_side`, `test_profile_locale_and_password` |
| FR-02 | Перемикання простору, школи й учителі | M11. `api/organizations.py`, `services/access.py`, `AppLayout.tsx` | `test_admin_two_schools_branch_membership_and_isolation`, `test_school_teacher_shared_calendar_and_admin_isolation` |
| FR-03 | Навігація, локалізація, адаптивні форми | M02. `i18n`, `components/ui.tsx`, `styles.css`, `learning.css` | Браузерний сценарій UA/EN, 375/768/1440 px, Escape |
| FR-04 | Огляд поточного простору | M03. `LearningDashboard.tsx`, `Analytics.tsx`, `services/journal.py`, `services/insights.py` | Навчальні API-тести, `test_finance_scope_and_exports_match_analytics`, браузерний сценарій |
| FR-05 | Учні, контакти, історія, пошук | M04. `api/learning.py`, `services/learning.py`, `Students.tsx` | `test_student_contacts_filters_lifecycle_and_tenant`, `test_birth_and_guardian_validation`, `test_age_birthday` |
| FR-06 | Формати, групи, пари, переведення | M05. `models/learning.py`, `services/learning.py`, `Groups.tsx` | `test_group_and_pair_limits_transfers_and_format_admin`, `test_check_capacity` |
| FR-07 | Серії, перегляд та корекція розкладу | M06. `api/schedule.py`, `services/schedule.py`, `Calendar.tsx`, `LessonEditor.tsx` | `test_calendar_conflicts_series_exceptions_and_open_horizon`, `test_weekly_local_clock_and_dst_gap`, `test_half_open_overlap_independent_resources` |
| FR-08 | Ранжовані альтернативи та явне підтвердження | M06. `ScheduleSuggestionService` у `services/schedule_rules.py`, діалог у `LessonEditor.tsx` | `test_suggestions_rank_same_day_distance_chronology_and_room`, `test_series_alternative_moves_one_occurrence`, браузерний конфлікт із трьома слотами |
| FR-09 | Журнал заняття, відвідуваність, нотатки | M07. `services/journal.py`, `LessonJournal.tsx`, `Students.tsx` | `test_group_roster_history_after_same_day_transfer_and_journal_notes`, `test_attendance_formula_and_unmarked_streak`, браузерний журнал і картка |
| FR-10 | Версії тарифів і правила нарахувань | M08. `services/billing.py`, `services/billing_rules.py`, `Tariffs.tsx` | `test_monthly_lifecycle_history_and_future_reads`, `test_lesson_adjustment_keeps_rate_and_does_not_double_bill` |
| FR-11 | Часткові платежі, історія та річна матриця | M08. `api/finance.py`, `Payments.tsx` | `test_status_and_balances`, `test_monthly_lifecycle_history_and_future_reads`, браузерний сценарій |
| FR-12 | Аналітика й експорт CSV/XLSX | M09. `services/insights.py`, `services/finance_report.py`, `Analytics.tsx` | `test_finance_scope_and_exports_match_analytics` |
| FR-13 | Дії адміністратора в доступних школах | M11. Організаційні довідники, навчальні модулі, оплати й аналітика | `test_admin_two_schools_branch_membership_and_isolation`, `test_finance_scope_and_exports_match_analytics` |
| NFR-01 | Адаптивність | `app/styles.css`, `app/learning.css` | Браузер на 375/768/1440 px |
| NFR-02 | Швидкодія локального MVP | `repositories/learning.py`, `repositories/schedule.py` | Заміри малого набору даних у [стані інкрементів](PROGRESS.md) |
| NFR-03 | Автентифікація, ізоляція, CSRF | `core/security.py`, `api/dependencies.py`, `services/access.py` | Негативні ACL-сценарії та `test_signup_rejects_admin_and_forged_mutation` |
| NFR-04 | Цілісність і відновлення | `alembic/versions`, `db/transactions.py` | Міграція з нуля та з даними ревізії 0001, `alembic check`, складені FK, повторний запуск |
| NFR-05 | Підтримуваність | M12. Шари backend, спільні компоненти UI | Ruff, ESLint, TypeScript, [UML](architecture.md#uml) |
| NFR-06 | Тестованість | `backend/tests`, `frontend/package.json` | M13. Pytest, frontend lint/typecheck/build, браузерний сценарій |
| NFR-07 | Мова й доступність | `i18n/Language.tsx`, `components/ui.tsx` | UA/EN після перезавантаження, Escape, текстове попередження разом із кольором |
| NFR-08 | Локальний запуск | `compose.yaml`, `.env.example`, README | Compose, health, Alembic, seed |

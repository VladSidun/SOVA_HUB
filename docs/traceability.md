
# Матриця вимог

| Вимога | Варіант використання | Модуль і код | Перевірка |
|---|---|---|---|
| FR-01 | Реєстрація, вхід, вихід, профіль | M01. `backend/app/api/accounts.py`, `services/accounts.py`, `frontend/src/features/AuthPage.tsx`, `Profile.tsx` | `test_registration_unique_personal_and_verified_login`, `test_logout_and_expiry_are_server_side`, `test_profile_locale_and_password` |
| FR-02 | Перемикання простору, керування школами й призначеннями | M11. `api/organizations.py`, `services/access.py`, `services/organizations.py`, `layouts/AppLayout.tsx` | `test_admin_two_schools_branch_membership_and_isolation`, `test_location_lifecycle_and_pagination`, `test_personal_rooms_keep_school_data_separate` |
| FR-03 | Навігація, локалізація, форми | M02. `frontend/src/i18n`, `components/ui.tsx`, `app/styles.css` | Браузерне демо UA/EN та 375/768/1440 px |
| FR-04 | Головна | M03. `features/Dashboard.tsx`, API `summary` | Фаза 1 показує організаційні підсумки. Навчальні й фінансові дані заплановані після появи відповідних модулів |
| FR-05–09 | Учні, формати, календар, альтернативи, журнали | M04–M07 | Фаза 2, сценарії в ТЗ |
| FR-10–12 | Тарифи, оплати, звіти | M08–M09 | Фаза 3, сценарії в ТЗ |
| FR-13 | Адміністрування | M11. `Schools.tsx`, `Locations.tsx`, `Teachers.tsx` | Фаза 1 покриває організації й членства. Керування навчальними та фінансовими записами заплановане у фазах 2–3 |
| NFR-01 | Адаптивність | `app/styles.css` | Браузерне демо у трьох розмірах |
| NFR-02 | Швидкодія локального MVP | `repositories/organizations.py` | Заміри малого набору даних у [стані інкрементів](PROGRESS.md) |
| NFR-03 | Автентифікація, ізоляція, CSRF | `core/security.py`, `api/dependencies.py`, `services/access.py` | `test_signup_rejects_admin_and_forged_mutation` і негативні ACL-сценарії |
| NFR-04 | Цілісність і відновлення | `alembic/versions/0001_create_foundation_schema.py`, `db/transactions.py` | Міграція й перевірка схеми, тест складеного FK, перезапуск PostgreSQL |
| NFR-05 | Підтримуваність | M12. Шари backend, спільні компоненти UI | Ruff, ESLint, TypeScript, [UML](architecture.md#uml) |
| NFR-06 | Тестованість | `backend/tests`, `frontend/package.json` | M13. Pytest, frontend lint/typecheck/build, браузерний smoke |
| NFR-07 | Мова й доступність | `i18n/Language.tsx`, `components/ui.tsx` | UA/EN після reload, навігація клавіатурою, підписи, перевірка контрасту |
| NFR-08 | Локальний запуск | `compose.yaml`, `.env.example`, README | Клон, startup/health, Alembic, seed |

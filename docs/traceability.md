# Матриця вимог Sova HUB v1

Шляхи API наведено відносно `/api/v1`. Позначка `{space}` означає `/workspaces/{workspace_id}`. Назви сервісів, моделей і репозиторіїв відповідають модулям у [backend](../backend/app). Сторінки реалізовано в [frontend/src/features](../frontend/src/features). Фактичні результати наведено у [звіті приймання](RELEASE.md).

## Функціональні вимоги

| Вимога | Сценарій і сторінка | API | Сервіс і дані | Тест або приймання |
|---|---|---|---|---|
| FR-01 · M01 | Реєстрація, вхід, вихід, профіль. `/register`, `/login`, `/profile` | `/auth/register`, `/auth/login`, `/auth/logout`, `/me` | `services/accounts.py`, `User`, `AuthSession`, `Workspace` | `test_registration_unique_personal_and_verified_login`, `test_logout_and_expiry_are_server_side`, `test_profile_locale_and_password` |
| FR-02 · M11 | Особисті простори та шкільна видимість. `AppLayout`, `/schools`, `/branches`, `/rooms`, `/teachers` | `/workspaces`, `/schools`, `{space}/branches`, `{space}/rooms`, `{space}/teachers` | `services/access.py`, `services/organizations.py`, `WorkspaceMembership`, `BranchMembership`, `Room` | `test_admin_two_schools_branch_membership_and_isolation`, `test_school_teacher_shared_calendar_and_admin_isolation`, перемикання шкіл у браузері |
| FR-03 · M02 | Бренд, навігація, діалоги, UA/EN. `AppLayout`, `components/ui.tsx` | `PATCH /me/locale` | `i18n/Language.tsx`, `User.locale` | Вікна 375/768/1440 px, фокус у формі, Escape, збереження мови після навігації через нове завантаження сторінки |
| FR-04 · M03 | Огляд, найближчі заняття, сигнали й оплати. `/` | `{space}/learning-summary`, `{space}/summary`, `/insights`, `/schools/summary` | `JournalService.summary`, `InsightsService.year`, `LessonOccurrence`, `Attendance`, `MonthlyStatement` | `test_finance_scope_and_exports_match_analytics`, звірка фінансового підсумку й вимір запиту огляду |
| FR-05 · M04 | Картка, контакти, пошук, історія та статуси. `/students` | `{space}/students`, `{space}/students/{id}/history`, `{space}/students/{id}/status/{status}` | `LearningService`, `Student`, `StudentStatusHistory` | `test_student_contacts_filters_lifecycle_and_tenant`, `test_birth_and_guardian_validation`, `test_age_birthday` |
| FR-06 · M05 | Формати, групи, пари, призначення. `/groups`, `/students` | `{space}/formats`, `{space}/units`, `{space}/units/{id}/members`, `{space}/students/{id}/enrollment` | `LearningService.assign`, `LearningFormat`, `TeachingUnit`, `Enrollment` | `test_group_and_pair_limits_transfers_and_format_admin`, `test_check_capacity` |
| FR-07 · M06 | Разові події, серії, винятки, спільний календар. `/calendar` | `{space}/calendar`, `{space}/lessons`, `{space}/lessons/{id}/cancel` | `ScheduleService`, `ScheduleRepository`, `LessonSeries`, `LessonOccurrence`, `LessonParticipant` | `test_calendar_conflicts_series_exceptions_and_open_horizon`, `test_weekly_local_clock_and_dst_gap`, браузерна перевірка одного повтору |
| FR-08 · M06 | Альтернативи та підтвердження накладання. `LessonEditor.tsx` | `POST {space}/lessons`, `PUT {space}/lessons/{id}` | `ScheduleService.warnings`, `ScheduleSuggestionService.rank`, `LessonOccurrence` | `test_suggestions_rank_same_day_distance_chronology_and_room`, `test_series_alternative_moves_one_occurrence`, три слоти в браузері |
| FR-09 · M07 | Журнал, відвідуваність, нотатки. `/calendar`, `/students` | `{space}/lessons/{id}/journal`, `{space}/lessons/{id}/notes`, `{space}/students/{id}/attendance` | `JournalService`, `Attendance`, `LessonNote`, `LessonParticipant` | `test_group_roster_history_after_same_day_transfer_and_journal_notes`, `test_attendance_formula_and_unmarked_streak`, картка Марти Демо |
| FR-10 · M08 | Тарифи й режим оплати. `/groups?view=formats` | `{space}/formats/{id}/tariffs` | `BillingService`, `MonthlyStrategy`, `PerLessonStrategy`, `TariffVersion`, `Charge` | `test_monthly_lifecycle_history_and_future_reads`, `test_lesson_adjustment_keeps_rate_and_does_not_double_bill` |
| FR-11 · M08 | Часткові платежі, корекції, річна матриця. `/payments`, `/students` | `{space}/payments`, `{space}/students/{id}/payments/{year}/{month}` | `BillingService`, `MonthlyStatement`, `Charge`, `Payment` | `test_status_and_balances`, `test_monthly_lifecycle_history_and_future_reads`, «Частково» → «Сплачено» в браузері |
| FR-12 · M09 | Аналітика, CSV та Excel. `/analytics`, `/payments` | `/insights`, `{space}/payments/export/{kind}` | `InsightsService`, `finance_report.py`, `Charge`, `Payment`, `StudentStatusHistory` | `test_finance_scope_and_exports_match_analytics`, завантаження обох форматів, звірка чисел CSV і XLSX |
| FR-13 · M11 | Налаштування шкіл і дії від імені викладача. `/schools`, `/teachers`, навчальні та фінансові сторінки | `/schools`, `{space}/teachers`, `{space}/students`, `{space}/lessons`, `/insights` | `services/organizations.py`, `Scope.school_admin`, `LearningService.placement`, `WorkspaceMembership` | `test_admin_two_schools_branch_membership_and_isolation`, `test_finance_scope_and_exports_match_analytics`, зміна заняття і платіж за викладача в браузері |

## Нефункціональні вимоги

| Вимога | Де реалізовано | Перевірка |
|---|---|---|
| NFR-01 · Адаптивність | `app/styles.css`, `app/learning.css`, `app/finance.css` | 375/768/1440 px. Форми, денний календар, таблиця, внутрішній скрол матриці |
| NFR-02 · Швидкодія | `repositories/learning.py`, `repositories/schedule.py`, `services/insights.py` | Локальні заміри CRUD/list/dashboard з обсягом та середовищем у [звіті](RELEASE.md#швидкодія) |
| NFR-03 · Безпека | `core/security.py`, `api/dependencies.py`, `services/access.py`, складені FK, обмеження loopback | `test_signup_rejects_admin_and_forged_mutation`, `test_finance_scope_and_exports_match_analytics`, окремі PERSONAL і школа без доступу |
| NFR-04 · Цілісність | Alembic, PostgreSQL, `db/transactions.py`, `core/errors.py` | Чиста міграція, `alembic check`, `test_unexpected_api_error_preserves_public_contract`, `down`/повторний запуск |
| NFR-05 · Підтримуваність | Шари API/Service/Repository/ORM та [архітектура](architecture.md) | Ruff, TypeScript, ESLint, PlantUML, гілки й окремі коміти |
| NFR-06 · Тестованість | `backend/tests`, `frontend/package.json` | 59 модульних і 17 інтеграційних тестів, збірка, браузерне приймання |
| NFR-07 · Мова й доступність | `i18n`, нативний діалог, текстові статуси, локалізований fallback | UA/EN, Escape, фокус діалогу, текст накладання, повтор після помилки завантаження |
| NFR-08 · Відтворюваність | `compose.yaml`, `.env.example`, `app.demo`, [README](../README.md) | Чистий клон, новий том, міграції 0001–0004, seed, healthchecks, [команди](../commands.md) |

Критерії курсу щодо прикладної задачі, 13 FR і 8 NFR, CRUD, пошуку, правил, звітності, PostgreSQL, UML, тестів і компоненту підтримки рішень зіставлено з [розділом 14 ТЗ](../TECHNICAL_SPEC.md#14-тестування-uml-і-вимоги-викладача-m13) та [результатами приймання](RELEASE.md#критерії-готовності-з-тз).

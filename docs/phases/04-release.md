# Фаза 4 — інтеграція, якість, документація та локальне приймання

**Команда:** Виконай фазу 4.  
**Передумова:** фази 1–3 інтегровані. Прочитай AGENTS.md, TECHNICAL_SPEC.md, усі phase docs, docs/PROGRESS.md, README, актуальний Git diff/log. Фаза 4 не передбачає хостинг/зовнішні моделі. Потрібен повноцінний локальний реліз v1 для університетського захисту.

## 1. Аудит і інтеграція
- Побудуй матрицю FR-01–13/NFR-01–08 → route/page/model/service/test/acceptance evidence. Зіставити реалізацію, тести й фактичну поведінку з ТЗ. Не приймати статичні mock pages, "coming soon", hardcoded demo data, фіктивний response або незадіяні кнопки за готову функцію. Знайдені дефекти усувати невеликими комітами; відхилення від ТЗ погоджувати, а не приховувати.
- Здійснити наскрізні сценарії від реєстрації до звітів, узгодженість tenant scopes, teacher/admin CRUD, private isolation, school switching, регулярні occurrence, attendance, billing, archive history. Обробити порожні/помилкові дані, duplicate submission, 401/403/404/409/422/500, unauthorized direct requests.
- Перевір security: unique hash/email; secrets і .gitignore; ACL кожної бізнес-операції і export; cross-tenant FK/constraints; CORS/CSRF/session; не відкривати приватні сутності через календар або admin summaries. Відсутність реальних учнів, контактів, ключів у public repo. Якщо виявлено секрет — не повторюй його в логах, повідомити користувача і виправити без небезпечного force push.
- Зберегти функціональний стиль та дизайн референсів: desktop 1440, tablet 768, mobile 375, UA/EN, контраст, focus, empty/loading/error, форми, довгі назви, календар/tables, модалі, pages, відсутність overflow/clipping. Перевірити в реальному браузері якщо доступно і виправити недоліки, не фальсифікувати screenshot. Логотип присутній і охайний.

## 2. Тести та відтворюваність
- Запустити всі unit tests (мінімум 10, бажано 20+), integration/API tests, frontend lint/typecheck/build, наявні e2e. Перевірити isolation негативними сценаріями, дедуплікацію/guardian, групу/пару, відвідуваність, нарахування, conflict override, детермінований підбір альтернатив. Додати відсутні критичні тест-кейси.
- Запустити з чистого clone / окремої тестової БД: Docker Compose, env setup, Alembic upgrade head, seed, health, frontend. Не видаляти існуючу БД користувача; ізольований тестовий volume. Перезапуск збереження даних. Задокументувати команди від запуску до тестів. Якщо Docker чи інше обмеження середовища блокує перевірку, зазначити це явно і точні команди для користувача, не заявляти passed.
- Згенерувати безпечний локальний demo seed: два teachers (вигадані), admin через env/локальну команду, два school workspaces, філії/кімнати, учні різного віку, 8-person group, pair, individual, repeating lessons/conflicts, attendance, payments. Дані мають бути чітко вигаданими; не hardcode plaintext user passwords у production code. README описує створення демо-акаунтів, credentials тільки локально/через env або одноразовий друк.

## 3. Документація для курсу та захисту
- README: назва/мета, scope v1, стек/архітектура, prerequisite, відтворюваний локальний запуск для Windows/Linux (Docker Desktop/Compose або задокументований native path за потреби), env config, migrations, seed, health, URL frontend/backend, команди тестів, troubleshooting, Git workflow та phase status.
- docs/architecture.md: схема шарів, доменна модель, tenant isolation, Repository Pattern і Strategy, recurrence/finance workflow, API contract/error handling. Пояснити, як розділення відповідає якісному програмуванню.
- docs/uml/: щонайменше 4 діаграми — Use Case Teacher/Admin, Class з актуальними сутностями та cardinality, Sequence conflict creation + suggestion/override, Activity billing або alternative ranking. Використати PlantUML або коректний UML-сумісний формат, перевірити синтаксис/рендер, за можливості зберегти рендеровані SVG/PNG без clipping; source version-controlled. Не вигадувати класи, яких немає в реалізації. Якщо renderer недоступний, зафіксувати точні команди рендеру та це обмеження.
- docs/traceability.md: вимоги, UI/API/service і тести, відповідність усім вимогам викладача. docs/DEMO.md: послідовний сценарій 5–10 хв (signup personal, admin schools, learners, capacity, own/shared calendar, conflict suggestions/override, attendance, tariff/monthly & per-lesson, partial payment, report, UML та git). Для FR-08 — вхідні дані, фільтрація, ranking, приклад результату і unit test. Не називати алгоритм ML або статистичним прогнозом.
- docs/PROGRESS.md: фактичний статус кожної фази, завершені/незавершені критерії, відомі обмеження, commit/PR, команди та verified results. Не вигадувати тести чи git історію. Відкласти окремо v2 (AI Insights, cloud/HTTPS production config, notifications тощо) без реалізації в цьому релізі.

## 4. Фінальний acceptance і Git
- Пройти всі 7 кроків §16 ТЗ, включно з незалежними PERSONAL workspaces, двома школами, admin CRUD, i18n і mobile, реальними даними PostgreSQL, перевіркою повторного запуску, чіткими результатами фінансового розрахунку. Перевірити відповідність Git feature branches/regular commits/PR.
- Кожне виправлення, тестова зміна, документація — невеликі змістовні коміти за AGENTS.md; не згадувати ШІ/агенти у назві або описі комітів/PR. PR у main, merge із збереженням історії лише після перевірок; якщо немає можливості інтегрувати — зазначити.
- Підсумковий звіт: URL/команди локального запуску, сценарій захисту, результат кожної перевірки, коміти/PR, чесний список залишків/ризиків. Версію v1 позначити готовою лише після acceptance gate; тег v1.0.0 лише якщо все готово і Git remote доступний. Не розгортати публічно.

## Definition of Done фази 4
Користувач може отримати проєкт з main і локально запустити Sova HUB, пройти всі основні UI-сценарії обох ролей із вигаданим seed, показати детермінований компонент підтримки рішень, тести, 4 UML, зрозумілий README та історію розробки. Усі важливі проблеми виправлено або прозоро задокументовано. Робота з v2 — нове завдання.

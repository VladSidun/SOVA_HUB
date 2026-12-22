# Фаза 1 — фундамент, дизайн, облікові записи та організації

**Команда:** Виконай фазу 1.  
**Передумова:** репозиторій SOVA_HUB. Прочитай кореневий AGENTS.md і TECHNICAL_SPEC.md, особливо FR-01–03, M01, M02, M11, M12, NFR. Виконуй лише цю фазу, з логічними комітами та PR.

## Ціль
Отримати працездатний локальний каркас з реальним backend, PostgreSQL та frontend; дизайн-систему Sova HUB, дві мови, відкриту реєстрацію, захищені робочі простори й адміністративне керування школами. Не робити фінансовий модуль чи календар наперед.

## 1. Ініціалізація і архітектура
- Перевірити git status, структуру, поточну гілку/історію; створити feature/phase-1-foundation (або продовжити існуючу відповідну гілку).
- Налаштувати Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, Alembic, pytest, базові lint/format. Frontend React+TS+Vite+Tailwind, маршрутизація, API client, TanStack Query, React Hook Form/Zod. Залежності з lock/версіями.
- Створити compose.yaml зі службами postgres, backend, frontend, healthchecks, persistent db volume, .env.example, .gitignore. Локальні порти задокументувати; без публічного розгортання. Команди clean clone → запуск → initial migration → demo seed. Health endpoint і єдина схема помилок.
- Закласти backend app/api, core, db, models, schemas, repositories, services; frontend src/app, layouts, components, features, api, i18n. Дефініція Repository Pattern, transaction boundaries, ACL dependencies. Застосовувати міграції, не ручну схему.
- Оновити docs/architecture.md, початкові UML та traceability, docs/PROGRESS.md з реальними результатами. Commit за кожен завершений компонент.

## 2. UI-концепція і референси
- Спочатку переглянь прикріплені користувачем design references у поточному чаті Codex або файли в репозиторії. Якщо ще не прикріплено, не вигадуй, що переглянув: попроси або продовж із погодженими принципами ТЗ, явно зазначивши відсутність матеріалів.
- Використай оригінальний assets/SOVA_LOGO.jpg (логотип SOVA; перенеси/підключи як локальний frontend asset з правильним aspect ratio). Не замінювати логотип на сторонній і не копіювати proprietary UI із референсів.
- Зроби дизайн-систему: білий, чорний/charcoal, червоний бренд-акцент, нейтральні сірі; власні токени для semantic success/warning/error, текст та іконки окрім кольору. Напиши загальний AppLayout, sidebar, topbar, school/workspace switcher, profile/language switch, mobile navigation, button/input/select/dialog/table/card/empty/loading/error states. Чистий сучасний SaaS, чітка ієрархія й контраст.
- i18n UA/EN: всі видимі тексти і повідомлення; українська за замовчуванням, вибір зберігається. Не перекладати записи користувача. Підготувати адаптивні контейнери 375/768/1440.
- Реалізувати справжні сторінки login/register/profile, основний shell та Dashboard з доступними реальними даними (поки без фіктивних KPI). Навігацію незавершених модулів не видавати за робочі функції; показувати їх після реалізації або чітко позначати стан у проміжній збірці.
- Перевірити у браузері, якщо це доступно: desktop/mobile, контраст, форми, меню, мова. Зробити візуальні перевірки, виправити кліпінг/overflows. Не використовуй screenshots як фон інтерфейсу.

## 3. Реальна автентифікація та доступ
- Міграції User, Workspace/PERSONAL/SCHOOL, WorkspaceMembership, Branch, Room, BranchMembership. Реєстрація будь-якого teacher з активним власним PERSONAL у транзакції, unique normalized email, хеш пароля, login/logout/me, account fields/locale/password update. Admin створюється локально через env/CLI (не через публічну реєстрацію). Не комітити секрети.
- API access dependencies: сервер визначає membership/роль, user id та authorized scope; захистити всі endpoint. Окремий tenant-aware repository/query; не відкривати PERSONAL адміну. Для cookie auth CSRF, для token auth — пояснена політика logout/storage; локальні CORS/host.
- Адмін створює/редагує/архівує кілька шкіл, філії, кімнати; створення main branch; додає зареєстрованого вчителя за email, задає філію, редагує службовий профіль/membership status. Учитель перемикає PERSONAL і школи, у які призначений. Приватні записи не копіюються при приєднанні. Адмін перемикає лише свої школи. Уникати cross-workspace ids.
- Особистий кабінет одразу після signup, без waiting approval; приєднання не позбавляє його окремого простору. Відключення membership не відключає особистий акаунт.
- Реалізуй функціональні адміністративні екрани створення/списку/редагування шкіл, філій, кімнат, учителів та профілю. Дані з API, не hardcoded. Виводити користувачу причини недоступності без розкриття приватних даних.

## 4. Тести й acceptance gate
- Unit: нормалізація email, signup validation, permission/membership rules; integration: реєстрація, дублікат, login, logout, unauth, доступ до іншого workspace, teacher register cannot become admin, дві школи та приватні робочі простори.
- Smoke: clean clone/compose startup, /health, UI реєстрації/входу, свіжий teacher приватний workspace, seed admin створює дві школи і приєднує вчителя, school switch показує тільки дозволені записи. Деактивувати membership, перевірити, що PERSONAL лишається доступний. UA/EN та responsive. Перезапуск БД зберігає дані.
- Виконати міграції, pytest, lint/typecheck/build; фіксувати фактичні результати та блокери. Оновити README/docs/architecture.md, прогрес, traceability, UML. Розбивати коміти за правилами AGENTS.md; створити та інтегрувати PR при готовності.

## Definition of Done фази 1
Локальний запуск з БД; реальна auth/ACL і multi-school моделі, адміністративний CRUD організацій та teacher membership; власний адаптивний UA/EN shell; тести/збірка; логічна Git історія та handoff. Не починати фазу 2. Наприкінці назвати команди запуску, результати перевірок, коміти та наступну фазу.

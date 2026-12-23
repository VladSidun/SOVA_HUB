# Команди Sova HUB

Команди наведено для PowerShell. Корінь репозиторію — каталог `SOVA_HUB` з файлами `compose.yaml`, `README.md` і цим документом. Шляхи `frontend` і `backend` у таблицях відносні до цього каталогу.

## Запуск локального застосунку

| Звідки | Команда | Що робить |
|---|---|---|
| Батьківський каталог | `git clone https://github.com/VladSidun/SOVA_HUB.git` | Створює клон, якщо його ще немає |
| Батьківський каталог | `Set-Location SOVA_HUB` | Переходить у корінь клону |
| Корінь | `docker compose version` | Перевіряє наявність Docker Compose |
| Корінь | `docker info --format '{{.ServerVersion}}'` | Перевіряє, чи запущений Docker Engine |
| Корінь | `if (!(Test-Path .env)) { Copy-Item .env.example .env }` | Створює локальні налаштування з шаблону, якщо файлу ще немає |
| Корінь | `docker compose up -d --build --wait` | Збирає та запускає PostgreSQL, API і frontend. API застосовує міграції під час старту |
| Корінь | `docker compose ps` | Показує контейнери, порти й результати перевірок стану |
| Корінь | `Invoke-RestMethod http://localhost:5173/health` | Перевіряє доступність API через frontend за типовим портом |
| Корінь | `Start-Process 'http://localhost:5173'` | Відкриває застосунок у браузері |
| Корінь | `docker compose logs --tail 100 backend` | Показує останні повідомлення API |
| Корінь | `docker compose stop` | Зупиняє контейнери зі збереженням даних |
| Корінь | `docker compose start --wait` | Запускає раніше створені контейнери й чекає готовності |

Типові адреси — [застосунок](http://localhost:5173) і [OpenAPI](http://localhost:8000/docs). Якщо у `.env` задані інші порти, використовуйте їх у командах перевірки та посиланнях.

## Демо фази 3

Для вже створеного середовища `sova-phase3-demo` команди нижче виконуються з кореня. Демо використовує власний том PostgreSQL і синтетичні записи. Для чистого середовища скористайтеся звичайним запуском вище та підготуйте записи за [сценарієм демо](docs/DEMO.md#демо-фази-3).

| Команда | Що робить |
|---|---|
| `docker compose -p sova-phase3-demo start --wait` | Запускає наявні контейнери демо |
| `docker compose -p sova-phase3-demo ps` | Показує стан PostgreSQL, API та frontend демо |
| `Invoke-RestMethod http://localhost:5174/health` | Перевіряє API через frontend демо. Очікувана відповідь — `status: ok` |
| `Start-Process 'http://localhost:5174/payments'` | Відкриває екран оплат. Після входу виберіть «Sova HUB · Демо фінансів» |
| `Start-Process 'http://localhost:5174/analytics'` | Відкриває аналітику демо |
| `Start-Process 'http://localhost:8001/docs'` | Відкриває OpenAPI демо |
| `docker compose -p sova-phase3-demo stop` | Зупиняє демо зі збереженням записів |

## Адміністратор і міграції

Для першого створення адміністратора встановіть `SOVA_ADMIN_EMAIL` та `SOVA_ADMIN_PASSWORD` у локальному `.env`. Пароль має містити від 8 до 128 символів. Команди виконуються з кореня. Для наявного середовища демо додавайте `-p sova-phase3-demo` після `docker compose`.

| Команда | Що робить |
|---|---|
| `docker compose run --rm backend python -m app.seed` | Створює локального адміністратора з `.env`. Для наявного акаунта зберігає його пароль |
| `docker compose exec -T backend alembic current` | Показує поточну ревізію БД. Для фази 3 очікується `0004 (head)` |
| `docker compose exec -T backend alembic upgrade head` | Застосовує доступні міграції |
| `docker compose exec -T backend alembic check` | Перевіряє відповідність схеми PostgreSQL моделям SQLAlchemy |

## Перевірки

| Звідки | Команда | Що робить |
|---|---|---|
| Корінь | `docker compose run --build --rm tests` | Збирає тестовий образ і запускає повний набір Pytest. Інтеграційні тести використовують тимчасову схему PostgreSQL |
| Корінь | `docker compose run --build --rm tests /app/.venv/bin/pytest -q -p no:cacheprovider tests/test_finance_rules.py tests/test_finance_api.py` | Перевіряє тарифи, нарахування, платежі, доступ і експорт окремо від решти сценаріїв |
| Корінь | `docker compose run --rm tests /app/.venv/bin/ruff check --no-cache app tests alembic` | Перевіряє Python-код і міграції правилами Ruff |
| Корінь | `docker compose run --rm tests /app/.venv/bin/ruff format --no-cache --check app tests alembic` | Перевіряє форматування Python-файлів |
| `frontend` | `npm ci` | Встановлює залежності за `package-lock.json`. Потрібен Node.js 22.13+ у гілці 22 або Node.js 24+ |
| `frontend` | `npm run typecheck` | Перевіряє типи TypeScript |
| `frontend` | `npm run lint` | Запускає ESLint |
| `frontend` | `npm run build` | Перевіряє типи й збирає frontend у `frontend/dist` |
| `frontend` | `npm audit` | Перевіряє npm-залежності за базою відомих вразливостей |
| `backend` | `uv sync --locked` | Готує локальне Python-середовище за `uv.lock`, якщо встановлено Python 3.12 та uv |
| `backend` | `uv run pytest -m "not integration"` | Запускає модульні backend-тести без Docker |
| Корінь | `git status --short --branch` | Показує поточну гілку й локальні зміни |
| Корінь | `git log -8 --oneline` | Показує останні коміти, зокрема інтеграцію фази 3 |

[Кроки для перевірки тарифів, оплат і звітів](docs/DEMO.md#демо-фази-3) · [Фактичні результати перевірок](docs/PROGRESS.md#фаза-3-фінанси-й-аналітика)

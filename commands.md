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

## Демо v1 із вигаданими даними

Усі команди цього розділу запускайте **з кореня `SOVA_HUB`**. Для нового демо виконайте їх зверху вниз після створення `.env`. Назва проєкту `sova-v1-demo` ізолює контейнери й том PostgreSQL від звичайного запуску.

| Команда PowerShell | Що робить |
|---|---|
| `$env:FRONTEND_PORT='5175'` та `$env:BACKEND_PORT='8002'` | Виділяє порти демо для поточної сесії термінала |
| `docker compose -p sova-v1-demo up -d --build --wait` | Збирає й запускає окремі PostgreSQL, API й frontend. У Linux префікс команди — `FRONTEND_PORT=5175 BACKEND_PORT=8002` |
| `docker compose -p sova-v1-demo exec -T backend python -m app.demo` | На порожній БД створює дві школи, три акаунти, приватні простори та навчальні записи. Один раз виводить згенеровані паролі, дату конфлікту й місяць журналу |
| `docker compose -p sova-v1-demo ps` | Показує порти й стан контейнерів |
| `Invoke-RestMethod http://localhost:5175/health` | Перевіряє проксі й API. У Linux — `curl -fsS http://localhost:5175/health` |
| `Start-Process 'http://localhost:5175'` | Відкриває демо в браузері Windows. OpenAPI доступний на [localhost:8002/docs](http://localhost:8002/docs) |
| `docker compose -p sova-v1-demo stop` | Зупиняє поточне демо зі збереженням даних |
| `docker compose -p sova-v1-demo start --wait` | Повторно запускає вже створені контейнери з тими самими портами й вигаданими записами |

Використайте надруковані паролі для `demo-admin@example.test`, `demo-olena@example.test` та `demo-maksym@example.test`. Seed відхиляє повторний запуск на непорожній БД. Для нового незалежного демо задайте іншу назву проєкту і вільні порти. [Сценарій захисту](docs/DEMO.md#захист-v1-за-510-хвилин)

Для перевірки збереження контейнерів і даних виконайте `docker compose -p sova-v1-demo down`, потім з тими самими портами й конфігурацією `docker compose -p sova-v1-demo up -d --wait`. Звичайний `down` зберігає іменований том.

Якщо Docker повідомляє `all predefined address pools have been fully subnetted`, використайте вільну підмережу в локальному override. У прикладі замініть CIDR на доступний на вашій машині.

```yaml
# local-network.yaml
networks:
  default:
    ipam:
      config:
        - subnet: 172.16.247.0/24
```

Перевірити мережі можна командами `docker network ls` і `docker network inspect НАЗВА`. Перед запуском або відтворенням контейнерів додайте `-f compose.yaml -f local-network.yaml` після `docker compose -p sova-v1-demo`.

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

Для першого створення адміністратора встановіть `SOVA_ADMIN_EMAIL` та `SOVA_ADMIN_PASSWORD` у локальному `.env`. Пароль має містити від 8 до 128 символів. Команди виконуються з кореня. Для ізольованої БД додайте назву її проєкту через `-p` після `docker compose`.

| Команда | Що робить |
|---|---|
| `docker compose run --rm backend python -m app.seed` | Створює локального адміністратора з `.env`. Для наявного акаунта зберігає його пароль |
| `docker compose exec -T backend alembic current` | Показує поточну ревізію БД. Для v1 очікується `0004 (head)` |
| `docker compose exec -T backend alembic upgrade head` | Застосовує доступні міграції |
| `docker compose exec -T backend alembic check` | Перевіряє відповідність схеми PostgreSQL моделям SQLAlchemy |

## Перевірки

| Звідки | Команда | Що робить |
|---|---|---|
| Корінь | `docker compose run --build --rm tests` | Збирає тестовий образ і запускає повний набір Pytest. Інтеграційні тести використовують тимчасову схему PostgreSQL |
| Корінь | `docker compose run --rm tests /app/.venv/bin/pytest -q -p no:cacheprovider -m integration` | Запускає лише інтеграційні тести після збирання тестового образу |
| Корінь | `docker compose run --rm tests /app/.venv/bin/pytest -q -p no:cacheprovider -m "not integration"` | Запускає лише модульні тести після збирання тестового образу |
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
| Корінь | `git log -12 --oneline --graph --decorate` | Показує історію гілок, комітів та інтеграцій |

## UML і перегляд випуску

| Звідки | Команда | Що робить |
|---|---|---|
| Корінь | `java -jar plantuml-1.2025.10.jar -charset UTF-8 -checkonly "docs/uml/*.puml"` | Перевіряє синтаксис чотирьох джерел PlantUML |
| Корінь | `java -jar plantuml-1.2025.10.jar -charset UTF-8 -tsvg "docs/uml/*.puml"` | Перегенеровує SVG. Замість імені JAR можна передати його абсолютний шлях. Для рендеру потрібні Java та Graphviz |
| Корінь | `gh pr list --state merged --base main` | Перевіряє історію інтегрованих PR, якщо встановлений GitHub CLI |
| Корінь | `git tag --list "v1.0.0"` | Перевіряє локальний тег випуску |

[Підсумки приймання v1](docs/RELEASE.md) · [Прогрес](docs/PROGRESS.md)

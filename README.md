# Sova HUB

Sova HUB — локальний вебзастосунок для викладачів і адміністраторів мовних шкіл. Поточний інкремент підтримує реєстрацію, особисті та шкільні простори, школи, філії, аудиторії й призначення викладачів. Інтерфейс доступний українською та англійською.

## Запуск з чистого клону

Потрібні Git та запущений Docker із Compose v2. Виконайте команди в PowerShell.

```powershell
git clone https://github.com/VladSidun/SOVA_HUB.git
cd SOVA_HUB
Copy-Item .env.example .env
docker compose up -d --build --wait
```

Відкрийте [Sova HUB](http://localhost:5173). FastAPI доступний на [localhost:8000](http://localhost:8000/docs), стан застосунку — на [/health](http://localhost:8000/health). Налаштувати порти можна у `.env`. PostgreSQL доступний контейнерам у мережі Compose.

Міграція виконується під час старту API. Щоб перевірити поточну версію та відповідність ORM:

```powershell
docker compose exec -T backend alembic current
docker compose exec -T backend alembic upgrade head
docker compose exec -T backend alembic check
```

Через форму реєструється викладач. Для адміністратора задайте у `.env` власний `SOVA_ADMIN_PASSWORD` довжиною від 8 до 128 символів та за потреби змініть `SOVA_ADMIN_EMAIL`. Потім виконайте:

```powershell
docker compose run --rm backend python -m app.seed
```

Команда читає оновлений `.env` і створює обліковий запис адміністратора. Повторний seed залишає його пароль без змін. Вхід виконується через ту саму форму. Використовуйте вигадані адреси й дані зі [сценарію демо](docs/DEMO.md). PostgreSQL зберігає дані в томі `postgres_data` між запусками `docker compose down` і `docker compose up -d --wait`.

## Перевірки

```powershell
docker compose run --build --rm tests
docker compose run --rm tests /app/.venv/bin/ruff check app tests alembic
docker compose run --rm tests /app/.venv/bin/ruff format --check app tests alembic
```

Набір API-тестів застосовує міграцію в тимчасовій схемі PostgreSQL і відкочує тестові транзакції. Для фронтенду потрібен Node.js 22.13+ у гілці 22 або Node.js 24+:

```powershell
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
```

Для backend-розробки локально з Python 3.12 і [uv](https://docs.astral.sh/uv/) використовуйте `uv sync --locked` у `backend`. Модульні тести запускаються командою `uv run pytest -m "not integration"`. Точні версії залежностей містять `backend/uv.lock`, `backend/requirements.lock` та `frontend/package-lock.json`.

## Документація

- [Технічне завдання v1](TECHNICAL_SPEC.md)
- [Архітектура та UML](docs/architecture.md)
- [Матриця вимог і перевірок](docs/traceability.md)
- [Сценарій локального демо](docs/DEMO.md)
- [Стан інкрементів](docs/PROGRESS.md)

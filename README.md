# Кондитерская «Шекер» — лабораторная №8

Фотографии, CSS, исходная база и встроенные стили сохранены. На основе существующего сайта добавлены серверный вход, роли, API заказов, проверка суммы, транзакции, тесты и GitHub Actions.

## Самый простой запуск на Windows

1. Запустите `Start-Sheker.cmd` двойным щелчком. При первом запуске нужен интернет для установки Flask/Waitress и Python 3.11+.
2. На сайте нажмите «Войти» (или меню ☰ → «Войти»).
3. Данные администратора находятся **только на вашем компьютере** в `instance/admin-access.txt`. В GitHub этот файл не отправляется.
4. Администратор после входа попадает в `/finance`. В меню появляется «Администрация».
5. Покупатель выбирает «Создать аккаунт», регистрируется и оформляет заказ.

Окно запуска должно оставаться открытым. Остановить сервер: Ctrl+C. Изменить пароль администратора: `.venv\Scripts\python.exe manage.py create-admin`.

## Что сохранено

Оригинальная `sheker.db` не изменяется: приложение создаёт рабочую копию в `instance/sheker.db`. Повторный запуск не удаляет записи. `init_db.py` и `update_db.py` теперь выполняют безопасную повторяемую миграцию. Контроль неизменности фотографий, CSS, модели и исходных стилей: `tests/test_preservation.py`.

## Ручной запуск и проверки

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m scripts.bootstrap
.venv\Scripts\python.exe app.py
```

В отдельном терминале:

```powershell
.venv\Scripts\python.exe -m pytest -v --junitxml=reports/pytest.xml
.venv\Scripts\python.exe -m bandit app.py manage.py -f json -o reports/bandit.json
.venv\Scripts\python.exe -m scripts.api_evidence
.venv\Scripts\python.exe -m scripts.run_load
```

Нагрузочные сценарии: 5 пользователей / 60 секунд; 20 / 120; 50 / 180; 100 / 180. Только localhost и отдельные тестовые базы. Результаты: `reports/load/`, реальные HTTP-ответы: `reports/api-evidence.json`.

## API и права

| Метод и адрес | Доступ / назначение |
|---|---|
| GET `/api/auth/session` | Сессия и CSRF-токен |
| POST `/api/auth/register` | Регистрация покупателя |
| POST `/api/auth/login`, `/api/auth/logout` | Вход / выход |
| PUT `/api/auth/profile` | Изменение своего профиля |
| GET `/api/fillings` | Каталог начинок |
| GET, POST `/api/orders` | Свои заказы / создание заказа |
| GET `/api/orders/<id>` | Владелец или администратор |
| PUT, DELETE `/api/orders/<id>` | Только администратор |
| POST `/api/orders/<id>/payment` | Учебный выбор способа оплаты |
| GET `/finance`, `/admin`, `/orders.html` | Только администратор |

Для всех POST/PUT/DELETE нужен `X-CSRF-Token` из GET `/api/auth/session` и та же cookie-сессия. После входа и регистрации токен обновляется. Сумму рассчитывает сервер по каталогу; цена из браузера игнорируется. Заголовок `Idempotency-Key` защищает от повторного создания одного заказа при повторном запросе.

## Границы учебного проекта

Банковский эквайринг не подключён: выбор банка сохраняется, деньги не списываются. Финансы показывают стоимость неотменённых заказов и расходы, а не банковскую выписку. Доставка остаётся исходной демонстрацией. Список заказов ограничен последними 200 записями. Перед публичным размещением нужны HTTPS (`SHEKER_HTTPS=1`), защищённое хранение `SHEKER_SECRET_KEY`, резервное копирование рабочей БД. Сайт с Python нельзя запускать одним GitHub Pages: нужен сервер Flask/Waitress.

## CI

`.github/workflows/test.yml` автоматически запускает pytest и Bandit на push/pull request, сохраняет XML и журналы как артефакт `sheker-quality-results`. Результаты реальных запусков и демонстрация обнаружения ошибки находятся в `reports/ci-runs.json` после проверки GitHub Actions.

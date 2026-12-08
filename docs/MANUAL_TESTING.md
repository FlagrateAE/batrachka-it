# Інструкція ручного тестування (TC-01 – TC-46)

Цей документ містить 46 ручних тест-кейсів для перевірки всіх функціональних (`FR`) і нефункціональних (`NFR`) вимог **BatrachkaIT** через Docker, `curl` та Swagger UI.

У командах нижче передбачено, що базовий URL — `http://localhost:8000`, а токени збережено у змінних середовища (`$CANDIDATE_TOKEN`, `$RECRUITER_TOKEN`, `$REFRESH_TOKEN`).

---

## 1. Запуск системи та документація API (TC-01 – TC-03)

| ID | Назва | Дії / Команда | Очікуваний результат |
|---|---|---|---|
| **TC-01** | Запуск у Docker | `docker compose up --build -d && docker compose ps` | Обидва сервіси (`db`, `api`) у стані `healthy` / `running`, міграції застосовано автоматично. |
| **TC-02** | Swagger UI (NFR-4.1) | Відкрити `http://localhost:8000/docs` у браузері | Завантажується інтерактивна документація OpenAPI з тегами `auth`, `users`, `vacancies`, `applications`. |
| **TC-03** | Healthcheck | `curl -i http://localhost:8000/health` | `200 OK`, JSON `{"status":"ok","database":"ok"}`. |

---

## 2. Автентифікація та профіль користувача (TC-04 – TC-14)

| ID | Назва | Дії / Команда | Очікуваний результат |
|---|---|---|---|
| **TC-04** | Реєстрація кандидата (FR-1.1) | `curl -i -X POST http://localhost:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"role":"CANDIDATE","email":"cand@test.dev","password":"Str0ngPassw0rd!","full_name":"Ivan Petrenko","contact_info":"@ivan_dev","domain":"PYTHON","experience_years":3,"english_level":"UPPER_INTERMEDIATE","expected_salary":2500}'` | `201 Created`, повертається профіль кандидата без поля пароля. |
| **TC-05** | Реєстрація рекрутера (FR-1.1) | `curl -i -X POST http://localhost:8000/api/v1/auth/register -H "Content-Type: application/json" -d '{"role":"RECRUITER","email":"hr@test.dev","password":"Str0ngPassw0rd!","full_name":"Olena Kovalenko","contact_info":"@olena_hr","company_name":"Frog Software"}'` | `201 Created`, повертається профіль рекрутера з `company_name`. |
| **TC-06** | Дублікат email при реєстрації | Повторити запит `TC-04` з тим самим `email` (або в іншому регістрі `CAND@test.dev`) | `409 Conflict`, `{"detail": "..."}`. |
| **TC-07** | Невалідна роль або поля профілю | Надіслати `POST /api/v1/auth/register` з неіснуючою роллю або від'ємним `experience_years` | `422 Unprocessable Content`. |
| **TC-08** | Збереження пароля як Argon2id (NFR-2.1) | `docker compose exec db psql -U batrachka -d batrachkait -c "SELECT email, password_hash FROM users LIMIT 2;"` | `password_hash` починається з `$argon2id$`, відкритий пароль не зберігається. |
| **TC-09** | Вхід у систему (FR-1.2) | `curl -i -X POST http://localhost:8000/api/v1/auth/login -d "username=cand@test.dev&password=Str0ngPassw0rd!"` | `200 OK`, JSON з `access_token`, `refresh_token`, `token_type: "bearer"`. |
| **TC-10** | Вхід із невірним паролем | `curl -i -X POST http://localhost:8000/api/v1/auth/login -d "username=cand@test.dev&password=WrongPassword"` | `401 Unauthorized`. |
| **TC-11** | Оновлення токена (FR-1.2) | `curl -i -X POST http://localhost:8000/api/v1/auth/refresh -H "Content-Type: application/json" -d "{\"refresh_token\":\"$REFRESH_TOKEN\"}"` | `200 OK`, нова пара `access_token` і `refresh_token`. Передача `access_token` замість `refresh_token` повертає `401`. |
| **TC-12** | Перегляд власного профілю | `curl -i http://localhost:8000/api/v1/users/me -H "Authorization: Bearer $CANDIDATE_TOKEN"` | `200 OK`, містить власний `contact_info` та блок `candidate`. |
| **TC-13** | Оновлення профілю (FR-1.3) | `curl -i -X PATCH http://localhost:8000/api/v1/users/me -H "Authorization: Bearer $CANDIDATE_TOKEN" -H "Content-Type: application/json" -d '{"bio":"FastAPI dev","candidate":{"experience_years":4}}'` | `200 OK`, оновлено лише передані поля, решта збережена. |
| **TC-14** | Спроба оновити чужий блок ролі | Кандидат надсилає `PATCH /api/v1/users/me` із блоком `{"recruiter":{"company_name":"X"}}` | `422 Unprocessable Content` або ігнорування невідповідного блоку; профіль рекрутера не створюється. |

---

## 3. Вакансії, пошук, фільтри та пагінація (TC-15 – TC-28)

| ID | Назва | Дії / Команда | Очікуваний результат |
|---|---|---|---|
| **TC-15** | Публікація вакансії рекрутером (FR-2.1, FR-2.2) | `curl -i -X POST http://localhost:8000/api/v1/vacancies -H "Authorization: Bearer $RECRUITER_TOKEN" -H "Content-Type: application/json" -d '{"title":"Middle Python Developer","description":"FastAPI + PostgreSQL","domain":"PYTHON","company_type":"PRODUCT","work_format":"REMOTE","experience_years_required":2,"english_level_required":"INTERMEDIATE","salary_min":2000,"salary_max":3500}'` | `201 Created`, `status: "OPEN"`. |
| **TC-16** | Заборона публікації кандидату (NFR-2.3) | Повторити `TC-15` з `$CANDIDATE_TOKEN` | `403 Forbidden`. |
| **TC-17** | Некоректна зарплатна вилка (FR-2.2) | Надіслати `POST /api/v1/vacancies` з `salary_min: 4000, salary_max: 2000` | `422 Unprocessable Content`. |
| **TC-18** | Приховування контактів у вакансії (NFR-2.2) | `curl -i http://localhost:8000/api/v1/vacancies/1` | `200 OK`, у відповіді відсутнє поле `contact_info` рекрутера. |
| **TC-19** | Редагування вакансії автором / чужим рекрутером | `PATCH /api/v1/vacancies/1` з токеном автора, а потім з токеном іншого рекрутера | `200 OK` для автора; `403 Forbidden` (або `404`) для іншого рекрутера. |
| **TC-20** | Фільтр за `domain` (FR-3.1) | `curl "http://localhost:8000/api/v1/vacancies?domain=PYTHON"` | `200 OK`, усі повернені вакансії мають `domain: "PYTHON"` і `status: "OPEN"`. |
| **TC-21** | Фільтр за `work_format` і `company_type` | `curl "http://localhost:8000/api/v1/vacancies?work_format=REMOTE&company_type=PRODUCT"` | `200 OK`, точний збіг обох полів. |
| **TC-22** | Фільтр за `english_level` | `curl "http://localhost:8000/api/v1/vacancies?english_level=UPPER_INTERMEDIATE"` | `200 OK`, повертаються вакансії з вимогою `UPPER_INTERMEDIATE` або нижче. |
| **TC-23** | Фільтр за `experience_years` | `curl "http://localhost:8000/api/v1/vacancies?experience_years=2"` | `200 OK`, вакансії з `experience_years_required <= 2`. |
| **TC-24** | Фільтр за зарплатною вилкою | `curl "http://localhost:8000/api/v1/vacancies?salary_from=2500&salary_to=3000"` | `200 OK`, вакансії, чия вилка перетинається з `[2500; 3000]`. |
| **TC-25** | Комбінація всіх фільтрів | `curl "http://localhost:8000/api/v1/vacancies?domain=PYTHON&work_format=REMOTE&experience_years=3&salary_from=2000"` | `200 OK`, застосовано перетин усіх умов (`AND`). |
| **TC-26** | Сортування (FR-3.2) | `curl "http://localhost:8000/api/v1/vacancies?sort_by=salary_max&order=asc"` | `200 OK`, елементи відсортовано за зростанням `salary_max`. |
| **TC-27** | Пагінація за замовчуванням і ліміти (NFR-1.2) | `curl "http://localhost:8000/api/v1/vacancies"` та `curl -i "http://localhost:8000/api/v1/vacancies?limit=101"` | Перший запит повертає не більше 20 елементів і `total`; другий повертає `422`. |
| **TC-28** | Мої вакансії рекрутера | `curl http://localhost:8000/api/v1/vacancies/my -H "Authorization: Bearer $RECRUITER_TOKEN"` | `200 OK`, перелік вакансій рекрутера з `applications_count`. |

---

## 4. Заявки, розкриття контактів, найм та цілісність даних (TC-29 – TC-44)

| ID | Назва | Дії / Команда | Очікуваний результат |
|---|---|---|---|
| **TC-29** | Подача заявки з супровідним листом (FR-4.1) | `curl -i -X POST http://localhost:8000/api/v1/vacancies/1/apply -H "Authorization: Bearer $CANDIDATE_TOKEN" -H "Content-Type: application/json" -d '{"cover_letter":"5 years Python"}'` | `201 Created`, `status: "PENDING"`. |
| **TC-30** | Подача заявки без супровідного листа | Надіслати `POST /api/v1/vacancies/2/apply` із `{}` | `201 Created`, `cover_letter: null`. |
| **TC-31** | Контакти приховані при `PENDING` (NFR-2.2) | `curl http://localhost:8000/api/v1/applications/1 -H "Authorization: Bearer $CANDIDATE_TOKEN"` | `200 OK`, `recruiter.contact_info` дорівнює `null`. |
| **TC-32** | Схвалення заявки (`ACCEPTED`) (FR-4.2, FR-4.4) | `curl -i -X PATCH http://localhost:8000/api/v1/applications/1/status -H "Authorization: Bearer $RECRUITER_TOKEN" -H "Content-Type: application/json" -d '{"status":"ACCEPTED"}'` | `200 OK`, у відповіді розкрито `candidate.contact_info`, а кандидат бачить `recruiter.contact_info`. |
| **TC-33** | Відхилення заявки (`REJECTED`) | `PATCH /api/v1/applications/2/status` з `{"status":"REJECTED"}` | `200 OK`, контакти залишаються прихованими (`null`). |
| **TC-34** | Заборона зміни фінального статусу | Повторити `PATCH` для заявки зі статусом `REJECTED` на `ACCEPTED` | `409 Conflict`. |
| **TC-35** | Списки заявок і фільтр за статусом | `GET /api/v1/applications/my?status=ACCEPTED` (кандидат) та `GET /api/v1/vacancies/1/applications?status=PENDING` (рекрутер) | `200 OK`, відфільтровані списки, коректний `applications_count` у `GET /vacancies/my`. |
| **TC-36** | Найм кандидата (`HIRED`) (FR-2.3, FR-4.3) | `PATCH /api/v1/applications/1/status` з `{"status":"HIRED"}` (за наявності ще однієї `PENDING`-заявки на ту саму вакансію) | `200 OK`, вакансія переходить у `CLOSED`, контакти розкрито, інша заявка автоматично стає `REJECTED`. |
| **TC-37** | Заборона подачі на закриту вакансію | Новий кандидат надсилає `POST /api/v1/vacancies/1/apply` після `TC-36` | `409 Conflict`. |
| **TC-38** | Ручне закриття вакансії (FR-2.3) | `curl -i -X POST http://localhost:8000/api/v1/vacancies/2/close -H "Authorization: Bearer $RECRUITER_TOKEN"` | `200 OK`, `status: "CLOSED"`, активні заявки переведені в `REJECTED`. |
| **TC-39** | Конкурентний найм без race condition (NFR-3.1) | Запустити `uv run pytest tests/integration/test_concurrency.py -v` | `5 passed`: при одночасному наймі на одну вакансію проходить лише 1 транзакція, інша отримує `409`. |
| **TC-40** | Захист від одночасного дубліката заявки (NFR-3.1) | Перевірено в `test_concurrency.py` (два одночасні `POST /apply`) | Лише один запит повертає `201`, інший — `409`. |
| **TC-41** | Каскадне видалення вакансії (NFR-3.2) | `curl -i -X DELETE http://localhost:8000/api/v1/vacancies/2 -H "Authorization: Bearer $RECRUITER_TOKEN"` | `204 No Content`; пов'язані заявки в таблиці `applications` також видалено. |
| **TC-42** | Унікальність пари `(vacancy_id, candidate_id)` (NFR-3.2) | Повторно надіслати `POST /api/v1/vacancies/{id}/apply` тим самим кандидатом | `409 Conflict`. |
| **TC-43** | Захист змінних ендпоінтів без JWT (NFR-2.3) | Надіслати `POST /api/v1/vacancies` без заголовка `Authorization` | `401 Unauthorized`. |
| **TC-44** | Ізоляція чужих заявок | Сторонній користувач викликає `GET /api/v1/applications/1` | `404 Not Found`. |

---

## 5. Продуктивність і фінальна перевірка (TC-45 – TC-46)

| ID | Назва | Дії / Команда | Очікуваний результат |
|---|---|---|---|
| **TC-45** | Навантажувальний тест пошуку (NFR-1.1) | `docker compose exec api python scripts/seed.py --vacancies 10000` та `uv run python scripts/load_test.py --concurrency 100 --requests-per-client 20` | 0 помилок; `p95 <= 250 мс` на цільовому стенді (≥ 4 vCPU, `UVICORN_WORKERS=4`). |
| **TC-46** | Відповідність міграцій і лінтера | `uv run ruff check . && uv run alembic check` | `All checks passed!`, `No new upgrade operations detected`. |

# Хранилище данных и REST API (ЛР №5)

Студент: Панков Артём Сергеевич, группа Т9-ИП-25-2, вариант 9 (SQLite + SQLAlchemy + Flask).

## ER-диаграмма (3НФ)

```mermaid
erDiagram
    users ||--|| user_settings : "1:1 настройки"
    users ||--o{ calculations : "1:N расчёты"
    calculations }o--o{ tags : "M:N через calc_tags"

    users {
        int id PK
        string username UK
        string full_name
    }
    user_settings {
        int id PK
        int user_id FK
        int indexing_mode
        string default_sort
        bool only_negative
    }
    calculations {
        int id PK
        int user_id FK
        string title
        int rows_count
        int cols_count
        text matrix_json
        text negative_cols_json
        int negative_count
        string calc_date
        string note
    }
    tags {
        int id PK
        string name UK
    }
```

## REST API (Swagger: `/apidocs/`)
- `GET /api/calculations` — список расчётов (`date`, `tag`, `q`, `sort`)
- `POST /api/calculations` — расчёт и сохранение матрицы
- `GET / PUT / DELETE /api/calculations/<id>` — чтение, обновление, удаление
- `GET / PUT /api/settings` — настройки пользователя
- `GET /api/analytics` — статистика (`pandas`, `numpy`) и прогноз (`scikit-learn`)

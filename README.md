# 🍣Sushi Master Online Restaurant
Веб-застосунок ресторану Sushi Master на Flask. У проекті є реєстрація, вхід, меню з картками товарів, кошик, оформлення замовлень, бронювання столиків та адмін-панель для керування меню і користувачами.

## ℹ Можливості

- Реєстрація та вхід користувачів.
- Хешування паролів через `bcrypt`.
- Захист форм через `Flask-WTF` і `CSRFProtect`.
- Збереження даних у PostgreSQL через SQLAlchemy.
- Меню ресторану з фото, описом, ціною та детальною сторінкою блюда.
- Кошик і створення замовлень.
- Збереження ціни та назви позиції в замовленні на момент оформлення.
- Бронювання столиків для `1-2`, `3-5` і `6-8` людей.
- Адмін-сторінки для додавання позицій, керування меню та перегляду користувачів.

## 🛠 Технології

- Python
- Flask
- Flask-Login
- Flask-WTF
- SQLAlchemy
- PostgreSQL
- psycopg2
- Bootstrap 5
- HTML/CSS

## ✔ Встановлення

Створіть і активуйте віртуальне середовище:

```bash
python -m venv .venv
```

Для Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Встановіть залежності:

```bash
pip install -r requirements.txt
```

## ⚙ Налаштування

Створіть файл `.env` на основі `.env.example`:

```env
SECRET_KEY='YOUR_SECRET_KEY'
PGUSER='YOUR_NICKNAME'
PGPASSWORD='PASSWORD'
```

У PostgreSQL повинна існувати база даних:

```sql
CREATE DATABASE online_restaurant;
```

Таблиці створюються автоматично при запуску застосунку через:

```python
Base.metadata.create_all(engine)
```

## 🔃Запуск

```bash
python online_restaurant.py
```

Після запуску сайт буде доступний за адресою:

```text
http://127.0.0.1:5000
```

## 📃Основні сторінки

- `/home` - головна сторінка.
- `/register` - реєстрація.
- `/login` - вхід.
- `/logout` - вихід з акаунта.
- `/menu` - меню ресторану.
- `/position/<id>` - сторінка блюда.
- `/orders` - кошик та історія замовлень.
- `/reserve_table` - бронювання столика.
- `/admin` - адмін-навігація.
- `/add_position` - додавання позиції меню.
- `/check_menu` - керування меню.
- `/all_users` - список користувачів.

## 👨‍✈ Адміністратор

Адмін-доступ перевіряється за нікнеймом:

```python
current_user.nickname == 'Admin'
```

Щоб користувач мав доступ до адмін-сторінок, його `nickname` у базі даних повинен бути `Admin`.

## ️📃Структура проекту

```text
.
├── online_restaurant.py
├── online_restaurant_db.py
├── requirements.txt
├── .env.example
├── templates/
│   ├── home.html
│   ├── menu.html
│   ├── position.html
│   ├── orders.html
│   ├── order.html
│   ├── reserve_table.html
│   ├── login.html
│   ├── register.html
│   └── ...
└── static/
    ├── SushiMaster_Logo.png
    ├── menu/
    └── css/
        ├── base.css
        ├── home.css
        ├── menu.css
        ├── position.css
        ├── orders.css
        ├── reservation.css
        ├── auth.css
        └── admin.css
```

## 🔐Безпека

- Паролі не зберігаються у відкритому вигляді.
- POST-форми захищені CSRF-токенами.
- Робота з базою йде через SQLAlchemy ORM, без ручного складання SQL-запитів із введення користувача.
- Секретний ключ і доступ до PostgreSQL зберігаються у `.env`, який не повинен потрапляти в Git.

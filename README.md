# Refal WebIDE

## Требования к системе
- **ОС:** Linux / macOS / Windows 
- **Python:** 3.12+
- **СУБД:** PostgreSQL 14+
- **Docker:** Установленный и запущенный Docker Engine

## Установка и настройка

### Шаг 1. Подготовка структуры проекта
```text
refal-webide/
├── static/
│   └── index.html      # Фронтенд (HTML, CSS, JS)
├── database.py         # Подключение к БД
├── models.py           # SQLAlchemy модели
├── crud.py             # Вспомогательные функции БД
├── executor.py         # Логика запуска Docker
├── main.py             # Основной файл FastAPI (сервер)
└── requirements.txt    # Зависимости Python
```

### Шаг 2. Настройка PostgreSQL
1. Войдите в консоль PostgreSQL:
   ```bash
   sudo -u postgres psql
   ```
2. Выполните следующие SQL-команды:
   ```sql
   -- Создаем пользователя с паролем из database.py
   CREATE USER ide_admin WITH PASSWORD 'refal1';
   
   -- Создаем БД и назначаем владельца
   CREATE DATABASE refal_ide OWNER ide_admin;
   
   -- Подключаемся к только что созданной БД
   \c refal_ide
   
   -- Даем права на схему public 
   GRANT ALL ON SCHEMA public TO ide_admin;
   ```
3. Выйдите из консоли psql (`\q`).

### Шаг 3. Подготовка Docker-окружения
IDE использует Docker-контейнер с именем `refal-env` для безопасной компиляции и запуска кода. 

Вам необходимо собрать этот образ локально. Создайте временный файл `Dockerfile` и соберите его:
```bash
docker build -t refal-env .
```

### Шаг 4. Настройка Python-окружения
1. Перейдите в папку с проектом:
   ```bash
   cd /путь/к/проекту/refal-webide
   ```
2. Создайте виртуальное окружение:
   ```bash
   python3.12 -m venv venv
   ```
3. Активируйте виртуальное окружение:
   - **Linux / macOS:** 
     ```bash
     source venv/bin/activate
     ```
   - **Windows:** 
     ```cmd
     venv\Scripts\activate
     ```
4. Установите зависимости:
   ```bash
   pip install -r requirements.txt
   ```

### Шаг 5. Запуск сервера
Запустите сервер с помощью Uvicorn.

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Шаг 6. Использование
Откройте браузер и перейдите по адресу:
**[http://127.0.0.1:8000](http://127.0.0.1:8000)**

1. Нажмите "Регистрация" и создайте новый аккаунт.
2. Войдите в систему.
3. Создайте новый проект, добавьте файл `main.ref` и начните работу!
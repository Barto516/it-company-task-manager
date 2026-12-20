# IT Company Task Manager

[![CI](https://github.com/Barto516/it-company-task-manager/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/Barto516/it-company-task-manager/actions/workflows/ci.yml)

A Django application for an IT team. Workers create tasks, assign them to each
other, and mark them as done before the deadline.

## Features

- Tasks with a type, priority, deadline, tags and several assignees
- "Overdue" badge for unfinished tasks after the deadline
- One-click completion and assignment to yourself
- Worker page with separate lists of pending and completed tasks
- Positions, task types and tags managed from the application
- Search and pagination on every list
- Dashboard with the number of tasks and workers
- Sign-in with a "Remember me" option

## Security

- The secret key is kept in `.env`, which is never committed
- An account is locked for 15 minutes after 5 failed sign-in attempts from the
  same IP address
- Content Security Policy blocks scripts from unknown sources
- Only the owner or a superuser can edit or delete an account
- GitHub Actions runs the tests, checks the code style and looks for known
  vulnerabilities in dependencies on every push

## Technologies

Python 3.14, Django 6.1, SQLite, Bootstrap 5, django-crispy-forms, django-axes

## Database structure

```mermaid
erDiagram
    Position |o--o{ Worker : "position"
    TaskType ||--o{ Task : "task_type"
    Worker }o--o{ Task : "assignees"
    Tag }o--o{ Task : "tags"

    Position {
        int id PK
        string name UK
    }
    Worker {
        int id PK
        string username UK
        string first_name
        string last_name
        string email
        int position_id FK "nullable"
    }
    TaskType {
        int id PK
        string name UK
    }
    Tag {
        int id PK
        string name UK
    }
    Task {
        int id PK
        string name
        string description
        date deadline
        bool is_completed
        string priority
        int task_type_id FK
    }
```

`Worker` extends Django's `AbstractUser`. Deleting a position keeps its
workers, and a task type that is in use cannot be deleted.

## Installation

You need Python 3.12 or newer (developed and tested on 3.14).

1. Clone the repository and open its folder:

   ```bash
   git clone https://github.com/Barto516/it-company-task-manager.git
   cd it-company-task-manager
   ```

2. Create and activate a virtual environment:

   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

   On Windows use `python -m venv venv` and `venv\Scripts\activate`.

3. Install the requirements:

   ```bash
   pip install -r requirements.txt
   ```

4. Create the `.env` file from the sample (`copy` instead of `cp` on Windows):

   ```bash
   cp .env.sample .env
   ```

   Generate a secret key and paste it into `.env` as `DJANGO_SECRET_KEY`:

   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```

5. Create the database and your own administrator account:

   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```

6. Optionally, add sample workers and tasks:

   ```bash
   python manage.py load_sample_data
   ```

   The command does not change existing records. Sample workers have no
   password, so nobody can sign in to their accounts.

7. Start the server and open <http://127.0.0.1:8000/>:

   ```bash
   python manage.py runserver
   ```

## Tests

```bash
python manage.py test
flake8
```

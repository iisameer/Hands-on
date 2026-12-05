# NetPulse Django | Hands-on 8

An independent Django implementation of the NetPulse device-monitoring scenario. This workspace has its own `db.sqlite3` and does not import the earlier FastAPI/React application or database.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
```

Create your own admin account interactively with `python manage.py createsuperuser`; do not store credentials in the project. Start the server with `python manage.py runserver 127.0.0.1:8085`.

Dashboard: http://127.0.0.1:8085/  
Inventory: http://127.0.0.1:8085/devices/  
Admin: http://127.0.0.1:8085/admin/

## Seed data

Run `python manage.py seed_devices` twice. The command uses `get_or_create(device_id=...)`, so it never overwrites existing learner records. A fresh database contains 15 seeded devices: 5 routers, 5 switches, 5 servers; 11 online and 4 offline across 5 locations. Existing records remain unchanged and affect the live dashboard totals.

## Django MTV

The request flow is browser -> URL route -> view -> Django model/ORM -> SQLite -> template -> browser. A Django project contains configuration and root routing; the `devices` app owns the Device model, Admin registration, views, templates and tests.

The overview uses ORM `count()`/`distinct()` queries. The inventory supports safe GET search by name, ID, IP or location and validates type/status against the model choices. Add Device reverses to the built-in Django Admin add view. Admin list display, search, filters and ordering are defined in `devices/admin.py`.

## Verification

Run `python manage.py test devices` and `python manage.py check`. Database tests use Django's isolated test database. `db.sqlite3`, `.venv`, `.env`, and Python cache files are excluded from Git.
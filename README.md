# Course Catalog API

RESTful API backend for managing university courses, student registrations, and enrollments, built with **FastAPI**, **SQLAlchemy 2.0**, and **PostgreSQL**.

## Tech Stack
- **Framework:** FastAPI
- **ORM:** SQLAlchemy 2.0 (Mapped / mapped_column syntax)
- **Database:** PostgreSQL (with psycopg driver)
- **Migrations:** Alembic
- **Validation:** Pydantic & Pydantic-Settings

## Project Structure
```text
course-catalog-api/
│
├── alembic/              # Database migration scripts
│   └── versions/         # Revision files (0001, 0002, 0003)
├── .env                  # Environment variables
├── alembic.ini           # Alembic configuration
├── config.py             # App configuration settings
├── db.py                 # DB session & engine setup
├── models.py             # SQLAlchemy ORM models
├── schemas.py            # Pydantic validation schemas
├── main.py               # FastAPI application & endpoints
├── check_models.py       # Model vs DB schema consistency check
└── try_errors.py         # Error handling test script
```

## Setup & Running

1. **Clone the repository and enter the directory:**
   ```bash
   cd course-catalog-api
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # On Windows PowerShell
   ```

3. **Install dependencies:**
   ```bash
   pip install fastapi uvicorn sqlalchemy psycopg alembic pydantic-settings httpx
   ```

4. **Configure environment variables in `.env`:**
   ```env
   DATABASE_URL=postgresql+psycopg://catalog_app:change-me@localhost:5432/course_catalog
   ```

5. **Run database migrations:**
   ```bash
   alembic upgrade head
   ```

6. **Start the development server:**
   ```bash
   fastapi dev main.py
   ```

## API Documentation
Interactive Swagger documentation is available at:
👉 `http://127.0.0.1:8000/docs`
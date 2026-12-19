# AtuRupyah: Inventory Management & Demand Forecasting System

RESTful backend system for managing inventory, tracking sales, and predicting future demand using historical data.

This project was built using Flask, SQLAlchemy, and Pandas, with JWT-based authentication and multi-user support.

**GitHub:** https://github.com/Dzamalt/AtuRupyah


**Documentation:** https://github.com/Dzamalt/AtuRupyah/wiki/AtuRupyah-API-Documentation


---

# Features

- User authentication (JWT)
- Product management (CRUD)
- Inventory tracking with automatic stock updates
- Restock planner: when each product runs out and how much to order, based on your supplier's delivery time
- Sales recording and history tracking, with undo (stock is put back)
- Demand forecasting that picks the better of two models for each product, with a likely range
- Web interface: dashboard, products, sales, restock planner and per-product forecast charts
- RESTful API architecture

---

# Tech Stack

**Backend**
- Python
- Flask
- SQLAlchemy
- PostgreSQL
- Alembic

**Authentication**
- JWT (flask-jwt-extended)
- Werkzeug password hashing

**Data Processing**
- Pandas
- NumPy

---

# Running locally

```bash
pip install -r requirements-dev.txt
python seed.py          # optional: demo shop, login demo@aturupyah.local / demo1234
flask --app app run     # open http://127.0.0.1:5000
pytest                  # run the tests
```

Without any settings the app uses a local SQLite file (`aturupyah.db`).

## Settings (environment variables or `.env`)

| Variable | Purpose |
| --- | --- |
| `DB_URI` or `DATABASE_URL` | Database URL, e.g. PostgreSQL in production |
| `JWT_SECRET_KEY`, `SECRET_KEY` | Required in production, or logins reset on every restart |
| `JWT_EXPIRES_HOURS` | Login lifetime, default 12 |
| `CORS_ORIGINS` | Allowed origins for the API, default `*` |

Migrations: `alembic upgrade head` (uses the same database URL).

---

# API Overview

Main endpoints:
```
/api/auth/register
/api/auth/login

/api/products
/api/inventory
/api/sales
/api/forecasts
/api/health
```

All protected endpoints require JWT authentication:

`Authorization: Bearer <access_token>`


---

# Forecasting

For each product, daily sales are turned into a series (days without sales count as zero) and two models are compared on the last two weeks of history:

- 7-day moving average
- Weekday-aware smoothing, for shops that sell more on certain days

The model with the lower error is used. Each forecast day comes with an 80% likely range, and restock advice adds a safety buffer for busy days on top of the expected demand during the supplier's delivery time. Products with under 5 days of history fall back to their reorder level.

---

# Status

- Backend complete
- Authentication implemented
- Forecasting implemented
- Documentation complete
- Deployed

---

# Purpose

This project i made to demonstrates my practical backend development skills, including:

- REST API design
- Database modeling
- Authentication systems
- Data analysis integration
- Modular application architecture
- Deployment & Production Environment Setup

---

# Future Improvements

- Advanced forecasting models with Prophet FB
- Role-based access control for team workflow
- AI implementation

---

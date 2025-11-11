# Campaign Management System

Django REST API for managing discount campaigns with cart/delivery discounts, time/budget limits, and customer targeting.

## Setup

```bash
cd "Masters india assignment"
python manage.py migrate
python manage.py runserver
```

Admin: http://localhost:8000/admin/ (admin/admin123)

## API Endpoints

- `GET/POST /api/v1/campaigns/` - List and create campaigns
- `GET/PUT/PATCH/DELETE /api/v1/campaigns/{id}/` - Campaign details
- `GET /api/v1/campaigns/available/` - Available discounts

## Tests

```bash
python manage.py test campaigns
```
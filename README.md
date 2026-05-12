# Wingz Django Assessment

RESTful API for managing ride-sharing data, built with Django REST Framework.

---

## Setup

**Requirements:** Python 3.10+

```bash
# 1. Clone the repo and enter the directory
git clone <repo-url>
cd wingz-django-assessment

# 2. Create and activate a virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Apply migrations
python manage.py migrate

# 5. Create an admin user
python manage.py shell -c "
from api.models import User
from rest_framework.authtoken.models import Token
u = User.objects.create_user(
    email='admin@wingz.com', password='admin123',
    first_name='Admin', last_name='User', role='admin',
    is_staff=True, is_superuser=True,
)
t, _ = Token.objects.get_or_create(user=u)
print('Token:', t.key)
"

# 6. Start the development server
python manage.py runserver
```

---

## API Endpoints

### `POST /api/token/`
Obtain an auth token.

```bash
curl -X POST http://127.0.0.1:8000/api/token/ \
  -d "username=admin@wingz.com&password=admin123"
# Response: {"token": "abc123..."}
```

---

### `GET /api/rides/`
List rides. Requires `Authorization: Token <token>` header. **Admin role only.**

**Query parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `status` | string | Filter by ride status (`en-route`, `pickup`, `dropoff`) |
| `rider_email` | string | Filter by rider's email address (case-insensitive) |
| `sort` | string | Sort order: `pickup_time` (default) or `distance` |
| `lat` | float | Latitude of reference point (required when `sort=distance`) |
| `lon` | float | Longitude of reference point (required when `sort=distance`) |
| `page` | int | Page number |
| `page_size` | int | Results per page (default 20, max 100) |

**Example requests:**

```bash
TOKEN="<your-token>"

# Basic list
curl http://127.0.0.1:8000/api/rides/ -H "Authorization: Token $TOKEN"

# Filter by status
curl "http://127.0.0.1:8000/api/rides/?status=en-route" -H "Authorization: Token $TOKEN"

# Filter by rider email
curl "http://127.0.0.1:8000/api/rides/?rider_email=john@example.com" -H "Authorization: Token $TOKEN"

# Sort by distance from San Francisco
curl "http://127.0.0.1:8000/api/rides/?sort=distance&lat=37.7749&lon=-122.4194" -H "Authorization: Token $TOKEN"

# Paginate
curl "http://127.0.0.1:8000/api/rides/?page=2&page_size=10" -H "Authorization: Token $TOKEN"
```

**Example response:**

```json
{
  "count": 42,
  "next": "http://127.0.0.1:8000/api/rides/?page=2",
  "previous": null,
  "results": [
    {
      "id_ride": 1,
      "status": "en-route",
      "pickup_time": "2024-01-15T10:30:00Z",
      "pickup_latitude": 37.7749,
      "pickup_longitude": -122.4194,
      "dropoff_latitude": 37.8044,
      "dropoff_longitude": -122.2712,
      "rider": {
        "id_user": 2,
        "first_name": "John",
        "last_name": "Doe",
        "email": "john@example.com",
        "phone_number": "+14155551234",
        "role": "rider"
      },
      "driver": {
        "id_user": 3,
        "first_name": "Jane",
        "last_name": "Smith",
        "email": "jane@example.com",
        "phone_number": "+14155555678",
        "role": "driver"
      },
      "todays_ride_events": [
        {
          "id_ride_event": 5,
          "description": "Status changed to pickup",
          "created_at": "2024-01-15T10:35:00Z"
        }
      ]
    }
  ]
}
```

---

## Running Tests

```bash
python manage.py test api --verbosity=2
```

The test suite covers:
- Authentication (401 for unauthenticated, 403 for non-admin, 200 for admin)
- Ride list response structure (rider, driver, todays_ride_events fields)
- Filtering by status and rider email
- Sorting by pickup time and GPS distance
- Pagination and page size
- `todays_ride_events` — only last 24 hours returned, not full history
- Query count — verified ≤ 4 queries total (includes token auth lookup)

---

## Design Decisions

### Authentication
Uses DRF `TokenAuthentication` with a custom `IsAdminRole` permission that checks `user.role == 'admin'`. This keeps role-based access independent from Django's `is_staff`/`is_superuser` flags, matching the spec exactly.

### Performance
The Ride List API issues at most **3 data queries** (plus 1 token lookup):

1. **`SELECT COUNT(*)`** — pagination total
2. **`SELECT ride.*, rider.*, driver.* FROM ride JOIN user JOIN user`** — `select_related` fetches both FK users in a single JOIN
3. **`SELECT * FROM ride_event WHERE id_ride IN (...) AND created_at >= <cutoff>`** — `Prefetch` with a filtered queryset; only last-24h events for the current page's rides

The `todays_ride_events` prefetch never loads the full `ride_event` table — the `created_at >= now - 24h` filter is applied at the SQL level.

### GPS Distance Sorting
Implemented via a **Haversine formula** expressed as a `RawSQL` annotation. For SQLite (development), the required trig functions (`ASIN`, `SQRT`, `POWER`, `COS`, `SIN`, `RADIANS`) are registered as Python callbacks on every new connection via the `connection_created` signal in `ApiConfig.ready()`. In production with PostgreSQL, these functions are natively available and no custom registration is needed.

### `todays_ride_events` Field
Each `Ride` instance gets a `todays_ride_events` attribute attached by Django's `Prefetch(to_attr='todays_ride_events')`. The serializer reads directly from this pre-populated list — no additional queries are triggered during serialization.

---

## Bonus — SQL Report

**Trips that took more than 1 hour, grouped by Month and Driver**

Trip duration is the time between the `RideEvent` with description `'Status changed to pickup'` and the one with description `'Status changed to dropoff'` on the same ride.

```sql
SELECT
    strftime('%Y-%m', pickup_evt.created_at) AS month,
    u.first_name || ' ' || u.last_name       AS driver,
    COUNT(*)                                  AS trips_over_1_hour
FROM ride r
JOIN ride_event pickup_evt
    ON pickup_evt.id_ride  = r.id_ride
   AND pickup_evt.description = 'Status changed to pickup'
JOIN ride_event dropoff_evt
    ON dropoff_evt.id_ride = r.id_ride
   AND dropoff_evt.description = 'Status changed to dropoff'
JOIN user u
    ON u.id_user = r.id_driver
WHERE
    (julianday(dropoff_evt.created_at) - julianday(pickup_evt.created_at)) * 24 > 1
GROUP BY
    strftime('%Y-%m', pickup_evt.created_at),
    r.id_driver
ORDER BY
    month,
    driver;
```

> **Note:** `julianday()` is SQLite syntax. For PostgreSQL replace with:
> ```sql
> WHERE EXTRACT(EPOCH FROM (dropoff_evt.created_at - pickup_evt.created_at)) / 3600 > 1
> GROUP BY TO_CHAR(pickup_evt.created_at, 'YYYY-MM'), r.id_driver
> ```

---

## Project Structure

```
wingz-django-assessment/
├── manage.py
├── requirements.txt
├── db.sqlite3              # created after migrate
├── wingz/
│   ├── settings.py
│   └── urls.py
└── api/
    ├── apps.py             # registers SQLite trig functions
    ├── models.py           # User, Ride, RideEvent
    ├── serializers.py      # nested rider/driver/events serializers
    ├── views.py            # RideListView with Prefetch + RawSQL Haversine
    ├── permissions.py      # IsAdminRole
    ├── pagination.py       # StandardResultsPagination
    ├── filters.py          # status + rider_email filters
    ├── urls.py
    ├── tests.py
    └── migrations/
```

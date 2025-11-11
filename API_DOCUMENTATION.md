# Discount Campaign Management API

Base URL: `http://localhost:8000/api/v1/`

## Authentication

All endpoints except `/campaigns/available/` require authentication. Use HTTP Basic Authentication or Session Authentication.

Default admin credentials:
- Username: `admin`
- Password: `admin123`

## Endpoints Overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/campaigns/` | List all campaigns |
| POST | `/campaigns/` | Create a new campaign |
| GET | `/campaigns/{id}/` | Retrieve a specific campaign |
| PUT | `/campaigns/{id}/` | Update a campaign (full update) |
| PATCH | `/campaigns/{id}/` | Update a campaign (partial update) |
| DELETE | `/campaigns/{id}/` | Delete a campaign |
| GET | `/campaigns/available/` | Get available discount campaigns |

---

## 1. List Campaigns

**GET** `/campaigns/`

### Description
Retrieve a paginated list of all campaigns.

### Query Parameters
- `page` (optional): Page number for pagination
- `page_size` (optional): Number of items per page (max 100)

### Request Headers
```
Authorization: Basic <base64-encoded-credentials>
Content-Type: application/json
```

### Response (200 OK)
```json
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "Summer Sale",
      "description": "20% off on cart",
      "discount_type": "cart",
      "discount_value_type": "percentage",
      "discount_value": "20.00",
      "maximum_discount_amount": "50.00",
      "minimum_cart_value": "100.00",
      "start_date": "2025-11-01",
      "end_date": "2025-11-30",
      "total_budget": "1000.00",
      "used_budget": "0.00",
      "remaining_budget": "1000.00",
      "max_transactions_per_customer_per_day": 2,
      "sponsor_type": "vendor",
      "sponsor_id": "vendor_123",
      "is_customer_specific": false,
      "target_customers": [],
      "status": "active",
      "is_active": true,
      "created_at": "2025-11-11T10:00:00Z",
      "updated_at": "2025-11-11T10:00:00Z",
      "created_by": {
        "id": 1,
        "username": "admin",
        "email": "admin@example.com",
        "first_name": "",
        "last_name": ""
      }
    }
  ]
}
```

---

## 2. Create Campaign

**POST** `/campaigns/`

### Description
Create a new discount campaign.

### Request Headers
```
Authorization: Basic <base64-encoded-credentials>
Content-Type: application/json
```

### Request Body
```json
{
  "name": "Welcome Discount",
  "description": "10% off for new customers",
  "discount_type": "cart",
  "discount_value_type": "percentage",
  "discount_value": "10.00",
  "maximum_discount_amount": "25.00",
  "minimum_cart_value": "50.00",
  "start_date": "2025-11-11",
  "end_date": "2025-12-31",
  "total_budget": "1000.00",
  "max_transactions_per_customer_per_day": 1,
  "sponsor_type": "vendor",
  "sponsor_id": "welcome_vendor",
  "is_customer_specific": false,
  "target_customer_ids": []
}
```

### Field Descriptions
- `name` (required): Campaign name
- `description` (optional): Campaign description
- `discount_type` (required): `"cart"` or `"delivery"`
- `discount_value_type` (required): `"percentage"` or `"fixed"`
- `discount_value` (required): Discount amount/percentage
- `maximum_discount_amount` (optional): Maximum discount cap
- `minimum_cart_value` (required): Minimum cart value to qualify
- `start_date` (required): Campaign start date (YYYY-MM-DD)
- `end_date` (required): Campaign end date (YYYY-MM-DD)
- `total_budget` (required): Total campaign budget
- `max_transactions_per_customer_per_day` (required): Daily usage limit per customer
- `sponsor_type` (required): `"vendor"` or `"product_group"`
- `sponsor_id` (required): Sponsor identifier
- `is_customer_specific` (optional): Whether campaign targets specific customers
- `target_customer_ids` (optional): Array of customer IDs for targeting

### Response (201 Created)
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440001",
  "name": "Welcome Discount",
  "description": "10% off for new customers",
  "discount_type": "cart",
  "discount_value_type": "percentage",
  "discount_value": "10.00",
  "maximum_discount_amount": "25.00",
  "minimum_cart_value": "50.00",
  "start_date": "2025-11-11",
  "end_date": "2025-12-31",
  "total_budget": "1000.00",
  "used_budget": "0.00",
  "remaining_budget": "1000.00",
  "max_transactions_per_customer_per_day": 1,
  "sponsor_type": "vendor",
  "sponsor_id": "welcome_vendor",
  "is_customer_specific": false,
  "target_customers": [],
  "status": "active",
  "is_active": true,
  "created_at": "2025-11-11T10:30:00Z",
  "updated_at": "2025-11-11T10:30:00Z",
  "created_by": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "first_name": "",
    "last_name": ""
  }
}
```

### Error Response (400 Bad Request)
```json
{
  "start_date": ["Start date cannot be later than end date"],
  "discount_value": ["Percentage discount must be between 0 and 100"]
}
```

---

## 3. Retrieve Campaign

**GET** `/campaigns/{id}/`

### Description
Retrieve details of a specific campaign.

### Request Headers
```
Authorization: Basic <base64-encoded-credentials>
```

### Response (200 OK)
Same format as create response above.

### Error Response (404 Not Found)
```json
{
  "detail": "Not found."
}
```

---

## 4. Update Campaign

**PUT** `/campaigns/{id}/` (Full Update) or **PATCH** `/campaigns/{id}/` (Partial Update)

### Description
Update an existing campaign. PUT requires all fields, PATCH allows partial updates.

### Request Headers
```
Authorization: Basic <base64-encoded-credentials>
Content-Type: application/json
```

### Request Body (PATCH example)
```json
{
  "name": "Updated Campaign Name",
  "total_budget": "1500.00"
}
```

### Response (200 OK)
Same format as create response above.

---

## 5. Delete Campaign

**DELETE** `/campaigns/{id}/`

### Description
Delete a campaign permanently.

### Request Headers
```
Authorization: Basic <base64-encoded-credentials>
```

### Response (204 No Content)
No response body.

---

## 6. Get Available Campaigns

**GET** `/campaigns/available/`

### Description
Retrieve available discount campaigns for given cart parameters. This endpoint does NOT require authentication.

### Query Parameters
- `cart_value` (required, decimal): Total cart value
- `delivery_charge` (optional, decimal): Delivery charge (default: 0.00)
- `customer_id` (optional, integer): Customer ID for targeting and usage limits
- `sponsor_type` (optional, string): Filter by sponsor type
- `sponsor_id` (optional, string): Filter by sponsor ID

### Example Request
```
GET /api/v1/campaigns/available/?cart_value=150.00&delivery_charge=20.00&customer_id=1
```

### Response (200 OK)
```json
{
  "available_campaigns": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "Summer Sale",
      "description": "20% off cart",
      "discount_type": "cart",
      "discount_value_type": "percentage",
      "discount_value": "20.00",
      "discount_amount": "30.00",
      "sponsor_type": "vendor",
      "sponsor_id": "vendor_123"
    },
    {
      "id": "550e8400-e29b-41d4-a716-446655440001",
      "name": "Free Delivery",
      "description": "Free delivery for orders over $50",
      "discount_type": "delivery",
      "discount_value_type": "percentage",
      "discount_value": "100.00",
      "discount_amount": "20.00",
      "sponsor_type": "vendor",
      "sponsor_id": "delivery_vendor"
    }
  ],
  "total_cart_discount": "30.00",
  "total_delivery_discount": "20.00",
  "total_discount": "50.00",
  "final_cart_value": "120.00",
  "final_delivery_charge": "0.00",
  "final_total": "120.00"
}
```

### Response Field Descriptions
- `available_campaigns`: Array of applicable campaigns with calculated discount amounts
- `total_cart_discount`: Total discount applied to cart value
- `total_delivery_discount`: Total discount applied to delivery charge
- `total_discount`: Sum of all discounts
- `final_cart_value`: Cart value after discounts
- `final_delivery_charge`: Delivery charge after discounts
- `final_total`: Final total amount

### Error Response (400 Bad Request)
```json
{
  "cart_value": ["This field is required."]
}
```

---

## Error Responses

### Authentication Error (401 Unauthorized)
```json
{
  "detail": "Authentication credentials were not provided."
}
```

### Permission Denied (403 Forbidden)
```json
{
  "detail": "You do not have permission to perform this action."
}
```

### Not Found (404 Not Found)
```json
{
  "detail": "Not found."
}
```

### Validation Error (400 Bad Request)
```json
{
  "field_name": ["Error message"],
  "another_field": ["Another error message"]
}
```

---

## Data Types and Validation Rules

### Campaign Fields
- `discount_type`: `"cart"` or `"delivery"`
- `discount_value_type`: `"percentage"` (0-100) or `"fixed"` (> 0)
- `discount_value`: Decimal with 2 decimal places
- `dates`: ISO format (YYYY-MM-DD), start_date ≤ end_date
- `budget`: Positive decimal values
- `max_transactions_per_customer_per_day`: Positive integer
- `sponsor_type`: `"vendor"` or `"product_group"`

### Business Rules
- Campaigns are active only within date range AND have remaining budget
- Customer targeting excludes non-whitelisted users
- Daily usage limits prevent overuse
- Minimum cart value must be met for eligibility
- Budget exhaustion deactivates campaigns automatically

---

## Admin Interface

Access the Django admin interface at `/admin/` for manual campaign management.

Default credentials:
- Username: `admin`
- Password: `admin123`
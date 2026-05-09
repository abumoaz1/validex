## POST /users

Creates a new user account.

**Request Body:**
- `email` (string, required) — must be unique
- `password` (string, required) — minimum 8 characters
- `name` (string, optional)

**Responses:**
- `201 Created` — user created successfully, returns user object
- `400 Bad Request` — validation error, missing fields
- `409 Conflict` — email already exists

**Example Request:**
```json
{
  "email": "john@example.com",
  "password": "securepass123",
  "name": "John Doe"
}
```

---

## GET /users/{id}

Fetch a single user by ID.

**Path Parameters:**
- `id` (integer, required) — the user ID

**Responses:**
- `200 OK` — returns user object
- `404 Not Found` — user does not exist
- `401 Unauthorized` — missing or invalid token

---

## DELETE /users/{id}

Permanently deletes a user account.

**Path Parameters:**
- `id` (integer, required)

**Responses:**
- `204 No Content` — deleted successfully
- `404 Not Found` — user does not exist
- `403 Forbidden` — cannot delete another user's account

---

## POST /auth/login

Authenticates a user and returns a JWT token.

**Request Body:**
- `email` (string, required)
- `password` (string, required)

**Responses:**
- `200 OK` — returns `{ "token": "..." }`
- `401 Unauthorized` — wrong credentials
- `429 Too Many Requests` — rate limit exceeded

---

## GET /products

Returns a paginated list of products.

**Query Parameters:**
- `page` (integer, default: 1)
- `limit` (integer, default: 20, max: 100)
- `category` (string, optional)

**Responses:**
- `200 OK` — returns array of product objects
- `400 Bad Request` — invalid query parameters

---

## POST /checkout

Creates a new order and initiates payment.

**Request Body:**
- `cart_items` (array, required) — list of product IDs and quantities
- `payment_method` (string, required) — `card` or `wallet`
- `shipping_address` (object, required)

**Responses:**
- `201 Created` — order created, returns order ID
- `400 Bad Request` — invalid cart or missing fields
- `402 Payment Required` — payment failed
- `409 Conflict` — item out of stock
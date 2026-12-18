from datetime import date, timedelta


def make_product(client, auth, **overrides):
    body = {"name": "Kopi", "category": "Minuman", "price": 15000, "quantity": 50, "reorder_level": 5}
    body.update(overrides)
    res = client.post("/api/products", json=body, headers=auth)
    assert res.status_code == 201, res.get_json()
    return res.get_json()


# ---------- auth ----------

def test_register_validation(client):
    assert client.post("/api/auth/register", json={}).status_code == 400
    assert client.post("/api/auth/register", data="not json").status_code == 400
    res = client.post("/api/auth/register", json={"username": "x", "email": "bad", "password": "secret123"})
    assert res.status_code == 400
    res = client.post("/api/auth/register", json={"username": "x", "email": "x@y.com", "password": "123"})
    assert res.status_code == 400


def test_duplicate_email_case_insensitive(client):
    client.post("/api/auth/register", json={"username": "a", "email": "A@x.com", "password": "secret123"})
    res = client.post("/api/auth/register", json={"username": "b", "email": "a@X.com", "password": "secret123"})
    assert res.status_code == 409


def test_login_missing_fields_and_wrong_password(client):
    assert client.post("/api/auth/login", json={}).status_code == 400
    client.post("/api/auth/register", json={"username": "a", "email": "a@x.com", "password": "secret123"})
    assert client.post("/api/auth/login", json={"email": "a@x.com", "password": "nope"}).status_code == 401
    ok = client.post("/api/auth/login", json={"email": " A@X.com ", "password": "secret123"})
    assert ok.status_code == 200 and ok.get_json()["user"]["username"] == "a"


def test_protected_routes_need_token(client):
    res = client.get("/api/products")
    assert res.status_code == 401 and "message" in res.get_json()


# ---------- products ----------

def test_product_crud_with_and_without_trailing_slash(client, auth):
    p = make_product(client, auth)
    assert p["inventory"] == {"quantity": 50, "reorder_level": 5}
    assert client.get("/api/products/", headers=auth).status_code == 200
    listed = client.get("/api/products", headers=auth).get_json()
    assert listed[0]["inventory"]["quantity"] == 50

    res = client.put(f"/api/products/{p['id']}", json={"price": "17500.5"}, headers=auth)
    assert res.status_code == 200 and res.get_json()["price"] == "17500.50"
    assert client.put(f"/api/products/{p['id']}", json={"price": -1}, headers=auth).status_code == 400

    assert client.delete(f"/api/products/{p['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/products/{p['id']}", headers=auth).status_code == 404


def test_product_validation(client, auth):
    assert client.post("/api/products", json={"name": "x"}, headers=auth).status_code == 400
    res = client.post("/api/products", json={"name": "x", "category": "c", "price": "abc"}, headers=auth)
    assert res.status_code == 400
    res = client.post("/api/products", json={"name": "x", "category": "c", "price": 1, "quantity": -3}, headers=auth)
    assert res.status_code == 400


def test_delete_product_with_sales_and_forecasts(client, auth):
    p = make_product(client, auth)
    client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 2}, headers=auth)
    assert client.delete(f"/api/products/{p['id']}", headers=auth).status_code == 204
    assert client.get("/api/sales", headers=auth).get_json() == []


def test_users_cannot_see_each_others_data(client, auth, other_auth):
    p = make_product(client, auth)
    assert client.get(f"/api/products/{p['id']}", headers=other_auth).status_code == 404
    assert client.get(f"/api/inventory/{p['id']}", headers=other_auth).status_code == 404
    assert client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 1}, headers=other_auth).status_code == 404
    assert client.get(f"/api/forecasts/{p['id']}", headers=other_auth).status_code == 404
    assert client.delete(f"/api/products/{p['id']}", headers=other_auth).status_code == 404


# ---------- inventory ----------

def test_inventory_can_be_set_to_zero(client, auth):
    p = make_product(client, auth)
    res = client.put(f"/api/inventory/{p['id']}", json={"quantity": 0, "reorder_level": 0}, headers=auth)
    assert res.status_code == 200
    assert res.get_json()["quantity"] == 0 and res.get_json()["reorder_level"] == 0


def test_restock_adds_units(client, auth):
    p = make_product(client, auth, quantity=10)
    res = client.patch(f"/api/inventory/{p['id']}", json={"quantity": 5}, headers=auth)
    assert res.status_code == 200 and res.get_json()["quantity"] == 15
    assert client.patch(f"/api/inventory/{p['id']}", json={"quantity": 0}, headers=auth).status_code == 400
    assert client.patch(f"/api/inventory/{p['id']}", json={"quantity": "x"}, headers=auth).status_code == 400


# ---------- sales ----------

def test_sale_reduces_stock_and_rejects_oversell(client, auth):
    p = make_product(client, auth, quantity=5)
    res = client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 3}, headers=auth)
    assert res.status_code == 201
    sale = res.get_json()
    assert sale["product_name"] == "Kopi" and sale["total"] == "45000.00"
    assert client.get(f"/api/inventory/{p['id']}", headers=auth).get_json()["quantity"] == 2

    res = client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 3}, headers=auth)
    assert res.status_code == 400 and "Not enough stock" in res.get_json()["message"]
    assert client.get(f"/api/inventory/{p['id']}", headers=auth).get_json()["quantity"] == 2


def test_sale_validation(client, auth):
    p = make_product(client, auth)
    assert client.post(f"/api/sales/{p['id']}", json={}, headers=auth).status_code == 400
    assert client.post(f"/api/sales/{p['id']}", json={"quantity_sold": -1}, headers=auth).status_code == 400
    assert client.post(f"/api/sales/{p['id']}", json={"quantity_sold": "two"}, headers=auth).status_code == 400
    future = (date.today() + timedelta(days=2)).isoformat()
    res = client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 1, "sale_date": future}, headers=auth)
    assert res.status_code == 400


def test_backdated_sale_and_undo(client, auth):
    p = make_product(client, auth, quantity=10)
    day = (date.today() - timedelta(days=3)).isoformat()
    sale = client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 4, "sale_date": day}, headers=auth).get_json()
    assert sale["sale_date"] == day
    assert client.delete(f"/api/sales/record/{sale['id']}", headers=auth).status_code == 204
    assert client.get(f"/api/inventory/{p['id']}", headers=auth).get_json()["quantity"] == 10


def test_sales_history_includes_product_name(client, auth):
    p = make_product(client, auth)
    client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 1}, headers=auth)
    history = client.get("/api/sales?limit=10", headers=auth).get_json()
    assert history[0]["product_name"] == "Kopi" and history[0]["product_id"] == p["id"]


# ---------- forecasts & dashboard ----------

def _seed_sales(client, auth, product_id, days=30, per_day=3):
    for offset in range(days, 0, -1):
        day = (date.today() - timedelta(days=offset)).isoformat()
        client.post(f"/api/sales/{product_id}", json={"quantity_sold": per_day, "sale_date": day}, headers=auth)


def test_forecast_needs_history(client, auth):
    p = make_product(client, auth)
    client.post(f"/api/sales/{p['id']}", json={"quantity_sold": 1}, headers=auth)
    body = client.get(f"/api/forecasts/{p['id']}", headers=auth).get_json()
    assert body["forecasts"] == [] and "Not enough" in body["message"]


def test_forecast_first_call_returns_data(client, auth):
    # The old code returned an empty list on the first request.
    p = make_product(client, auth, quantity=1000, reorder_level=5)
    _seed_sales(client, auth, p["id"], days=30, per_day=3)
    body = client.get(f"/api/forecasts/{p['id']}?days=10", headers=auth).get_json()
    assert len(body["forecasts"]) == 10
    assert abs(body["forecasts"][0]["predicted_quantity"] - 3) < 0.5
    assert body["restock"]["status"] == "ok"
    assert body["method"] in ("moving_average", "seasonal_smoothing")
    # Calling again replaces stored forecasts instead of piling up rows
    again = client.get(f"/api/forecasts/{p['id']}?days=5", headers=auth).get_json()
    assert len(again["forecasts"]) == 5


def test_forecast_param_validation(client, auth):
    p = make_product(client, auth)
    assert client.get(f"/api/forecasts/{p['id']}?days=0", headers=auth).status_code == 400
    assert client.get(f"/api/forecasts/{p['id']}?days=999", headers=auth).status_code == 400


def test_dashboard_flags_products_running_out(client, auth):
    fast = make_product(client, auth, name="Fast", quantity=200, reorder_level=0)
    slow = make_product(client, auth, name="Slow", quantity=500, reorder_level=0)
    _seed_sales(client, auth, fast["id"], days=21, per_day=8)   # 32 left, ~4 days
    _seed_sales(client, auth, slow["id"], days=21, per_day=1)
    d = client.get("/api/forecasts/dashboard", headers=auth).get_json()
    assert d["total_item_sold"] == 21 * 9
    assert "Fast" in d["danger_product"] and "Slow" not in d["danger_product"]
    assert d["restock"][0]["name"] == "Fast" and d["restock"][0]["suggested_order_quantity"] > 0
    assert d["best_product"]["Fast"] == 168
    assert d["last_30_days"]["units"] == 21 * 9


def test_empty_dashboard(client, auth):
    d = client.get("/api/forecasts/dashboard", headers=auth).get_json()
    assert d["total_item_sold"] == 0 and d["restock"] == [] and d["sale_daily"] == {}


def test_health_and_pages(client):
    assert client.get("/api/health").get_json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/wiki").status_code == 200
    assert client.get("/api/does-not-exist").get_json()["status"] == 404

from app.main import app


def _registered_method_paths() -> set[tuple[str, str]]:
  return {
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    for method in operations
  }


def test_admin_edit_and_delete_routes_are_unregistered_and_read_routes_remain():
  routes = _registered_method_paths()
  removed_routes = {
    ("PATCH", "/accounts/drivers/{user_id}"),
    ("DELETE", "/accounts/drivers/{user_id}"),
    ("PATCH", "/vehicles/{vehicle_id}"),
    ("POST", "/vehicles/{vehicle_id}/transfer-ownership"),
    ("POST", "/vehicles/{vehicle_id}/borrowers"),
    ("DELETE", "/vehicles/{vehicle_id}/borrowers/{borrower_id}"),
    ("DELETE", "/vehicles/{vehicle_id}"),
  }

  assert removed_routes.isdisjoint(routes)
  assert ("GET", "/accounts/drivers") in routes
  assert ("GET", "/vehicles/{vehicle_id}") in routes
  assert ("PATCH", "/accounts/drivers/{user_id}/suspend") in routes
  assert ("PATCH", "/accounts/drivers/{user_id}/reactivate") in routes

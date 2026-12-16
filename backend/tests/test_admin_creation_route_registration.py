from app.main import app


def _registered_method_paths() -> set[tuple[str, str]]:
  return {
    (path, method.upper())
    for path, operations in app.openapi()["paths"].items()
    for method in operations
  }


def test_admin_driver_creation_route_is_not_registered_and_driver_management_remains():
  routes = _registered_method_paths()

  assert ("/accounts/drivers", "POST") not in routes
  assert ("/accounts/drivers", "GET") in routes
  assert ("/accounts/drivers/{user_id}", "PATCH") in routes
  assert ("/accounts/drivers/{user_id}/suspend", "PATCH") in routes
  assert ("/accounts/drivers/{user_id}/reactivate", "PATCH") in routes
  assert ("/accounts/drivers/{user_id}", "DELETE") in routes


def test_vehicle_creation_route_is_not_registered_and_vehicle_management_remains():
  routes = _registered_method_paths()

  assert ("/vehicles", "POST") not in routes
  assert ("/vehicles", "GET") in routes
  assert ("/vehicles/{vehicle_id}", "GET") in routes
  assert ("/vehicles/{vehicle_id}", "PATCH") in routes
  assert ("/vehicles/{vehicle_id}", "DELETE") in routes
  assert ("/vehicles/{vehicle_id}/transfer-ownership", "POST") in routes
  assert ("/vehicles/{vehicle_id}/borrowers", "POST") in routes
  assert ("/vehicles/{vehicle_id}/borrowers/{borrower_id}", "DELETE") in routes
  assert ("/vehicles/eligible-owners", "GET") in routes
  assert ("/vehicles/eligible-borrowers", "GET") in routes
  assert ("/vehicles/borrowable", "GET") in routes

from app.main import app


def _registered_method_paths() -> set[tuple[str, str]]:
  return {
    (method.upper(), path)
    for path, operations in app.openapi()["paths"].items()
    for method in operations
  }


def test_admin_driver_creation_route_is_not_registered_and_driver_management_remains():
  routes = _registered_method_paths()

  assert ("POST", "/accounts/drivers") not in routes
  assert ("GET", "/accounts/drivers") in routes
  assert ("PATCH", "/accounts/drivers/{user_id}/suspend") in routes
  assert ("PATCH", "/accounts/drivers/{user_id}/reactivate") in routes


def test_vehicle_creation_route_is_not_registered_and_vehicle_management_remains():
  routes = _registered_method_paths()

  assert ("POST", "/vehicles") not in routes
  assert ("GET", "/vehicles") in routes
  assert ("GET", "/vehicles/{vehicle_id}") in routes
  assert ("GET", "/vehicles/eligible-owners") in routes
  assert ("GET", "/vehicles/eligible-borrowers") in routes
  assert ("GET", "/vehicles/borrowable") in routes
  assert ("GET", "/vehicles/driver/mine") in routes

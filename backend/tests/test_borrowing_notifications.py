import asyncio
from datetime import datetime, timezone
from fastapi import BackgroundTasks, FastAPI
import httpx
import pytest

from app.core.permissions import require_approved_account
from app.database import get_db
from app.enums import AccountRole, NotificationType
from app.models.notification import Notification
from app.models.user import User
from app.routers.notifications import router as notifications_router
from app.services import borrowing_notifications
from app.websocket.connection_manager import manager


class ScalarResult:
  def __init__(self, value):
    self.value = value

  def scalar_one_or_none(self):
    return self.value


class LookupFailureSession:
  def __init__(self):
    self.rollback_count = 0
    self.closed = False

  def execute(self, statement):
    user_id = statement._where_criteria[0].right.value
    if user_id == 101:
      raise RuntimeError("forced recipient lookup failure")
    return ScalarResult(201)

  def rollback(self):
    self.rollback_count += 1

  def close(self):
    self.closed = True


def test_recipient_account_lookup_failure_does_not_stop_later_recipients(monkeypatch):
  session = LookupFailureSession()
  monkeypatch.setattr(borrowing_notifications, "SessionLocal", lambda: session)
  sent = []

  async def record_send(_db, recipient_id, notification_type, message, **kwargs):
    sent.append((recipient_id, notification_type.value, message, kwargs))

  monkeypatch.setattr(borrowing_notifications, "send_targeted_notification", record_send)
  events = [
    {
      "recipient_user_id": 101,
      "recipient_vehicle_id": None,
      "request_id": 401,
      "message": "first recipient",
    },
    {
      "recipient_user_id": 102,
      "recipient_vehicle_id": None,
      "request_id": 402,
      "message": "second recipient",
    },
  ]

  asyncio.run(borrowing_notifications.dispatch_borrowing_notifications(events))

  assert session.rollback_count == 1
  assert session.closed is True
  assert sent == [
    (
      201,
      "updated",
      "second recipient",
      {"reference_type": "borrow_request", "reference_id": 402},
    )
  ]


class NotificationSession:
  def __init__(self):
    self.added = []
    self.closed = False
    self.commits = 0

  def query(self, model):
    raise AssertionError(f"Unexpected ORM query: {model}")

  def execute(self, statement):
    assert statement.column_descriptions[0]["entity"] is User
    return ScalarResult(801)

  def add(self, notification):
    assert isinstance(notification, Notification)
    self.added.append(notification)

  def commit(self):
    self.commits += 1

  def refresh(self, notification):
    notification.notification_id = 71
    notification.created_at = datetime(2030, 1, 1, tzinfo=timezone.utc)

  def rollback(self):
    raise AssertionError("unexpected rollback")

  def close(self):
    self.closed = True


class FakeWebSocket:
  def __init__(self):
    self.sent = []

  async def send_json(self, message):
    self.sent.append(message)


def test_background_task_uses_notification_websocket_manager(monkeypatch):
  sessions = []

  def session_factory():
    session = NotificationSession()
    sessions.append(session)
    return session

  monkeypatch.setattr(borrowing_notifications, "SessionLocal", session_factory)
  websocket = FakeWebSocket()
  manager.active_connections[801] = websocket
  background_tasks = BackgroundTasks()
  background_tasks.add_task(
    borrowing_notifications.dispatch_borrowing_notifications,
    [{
      "recipient_user_id": 101,
      "recipient_vehicle_id": None,
      "request_id": 501,
      "message": "Your vehicle borrow request was approved.",
    }],
  )
  try:
    asyncio.run(background_tasks())
  finally:
    manager.disconnect(801)

  assert websocket.sent == [{
    "type": "notification",
    "data": {
      "notification_id": 71,
      "notification_type": "updated",
      "message": "Your vehicle borrow request was approved.",
      "created_at": "2030-01-01T00:00:00+00:00",
      "reference_type": "borrow_request",
      "reference_id": 501,
    },
  }]
  assert len(sessions) == 1
  assert sessions[0].closed and sessions[0].commits == 1


class DispatchSession:
  def __init__(self, *, account_by_user, owner_by_vehicle):
    self.account_by_user = account_by_user
    self.owner_by_vehicle = owner_by_vehicle
    self.closed = False

  def execute(self, statement):
    sql = str(statement)
    value = statement._where_criteria[0].right.value
    if "FROM vehicles" in sql:
      return ScalarResult(self.owner_by_vehicle[value])
    assert "FROM users" in sql
    return ScalarResult(self.account_by_user[value])

  def rollback(self):
    raise AssertionError("unexpected rollback")

  def close(self):
    self.closed = True


def test_dispatches_events_actually_produced_by_all_eight_service_paths(monkeypatch):
  # Reuse the existing service fakes so the dispatcher receives each event
  # from the production service path, not a hand-built equivalent.
  import test_borrow_request_review as review_tests
  import test_vehicle_borrow_requests as request_tests
  import test_vehicle_borrowing as vehicle_tests

  produced = []

  db = request_tests._DB()
  events = []
  request_tests.service.create_borrow_request(
    db, request_tests.CALLER_ACCOUNT, vehicle_id=81, notification_events=events
  )
  produced.append(("create", events, [(800, "A driver requested to borrow your vehicle.", 901)]))

  db = request_tests._DB()
  db.cancel_claim = 901
  db.existing_request = type("Request", (), {
    "request_id": 901, "borrower_id": request_tests.CALLER.user_id,
    "vehicle_id": 81, "status": "cancelled",
    "decided_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
  })()
  events = []
  request_tests.service.cancel_borrow_request(
    db, request_tests.CALLER_ACCOUNT, request_id=901, notification_events=events
  )
  produced.append(("cancel", events, [(800, "A borrow request for your vehicle was cancelled.", 901)]))

  vehicle = review_tests._review_context(monkeypatch)
  db = review_tests.ReviewDB(auto_ids=(401, 402), vehicle=vehicle)
  events = []
  review_tests.service.approve_borrow_request(
    db, review_tests.OWNER_ACCOUNT, request_id=400, owner_message="OWNER_MESSAGE_SECRET",
    notification_events=events,
  )
  produced.append(("approve and auto-reject", events, [
    (2000, "Your vehicle borrow request was approved.", 400),
    (14010, "Your vehicle borrow request was declined because another request was approved.", 401),
    (14020, "Your vehicle borrow request was declined because another request was approved.", 402),
  ]))

  review_tests._review_context(monkeypatch)
  db = review_tests.ReviewDB()
  events = []
  review_tests.service.reject_borrow_request(
    db, review_tests.OWNER_ACCOUNT, request_id=400, owner_message="OWNER_MESSAGE_SECRET",
    notification_events=events,
  )
  produced.append(("reject", events, [(2000, "Your vehicle borrow request was rejected.", 400)]))

  vehicle = vehicle_tests._vehicle(listed=True)
  db = vehicle_tests.FakeDB(
    [vehicle],
    [vehicle_tests._borrow_request_row(1, borrower_id=101),
     vehicle_tests._borrow_request_row(2, borrower_id=102)],
  )
  events = []
  vehicle_tests.unlist_owned_vehicle(db, vehicle_tests.ACCOUNT, notification_events=events)
  produced.append(("unlist and auto-cancel", events, [
    (1010, "Your vehicle borrow request was cancelled because the vehicle was unlisted.", 1),
    (1020, "Your vehicle borrow request was cancelled because the vehicle was unlisted.", 2),
  ]))

  db = request_tests._DB()
  db.existing_request = request_tests._return_request()
  db.return_claim = type("Claim", (), {
    "return_requested_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
  })()
  events = []
  request_tests.service.request_borrow_return(
    db, request_tests.CALLER_ACCOUNT, request_id=901, notification_events=events
  )
  produced.append(("return requested", events, [(800, "The borrower requested to return your vehicle.", 901)]))

  db = request_tests._DB(caller=request_tests.OWNER)
  db.existing_request = request_tests._return_request(
    return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc)
  )
  db.confirm_claim = type("Claim", (), {"ended_at": datetime(2030, 1, 2, tzinfo=timezone.utc)})()
  db.assignment_delete_claim = (81, 70, 901)
  events = []
  request_tests.service.confirm_borrow_return(
    db, request_tests.OWNER_ACCOUNT, request_id=901,
    note="RETURN_NOTE_SECRET", notification_events=events,
  )
  produced.append(("return confirmed", events, [(700, "The owner confirmed the vehicle return.", 901)]))

  event_rows = []
  expected_sends = []
  account_by_user = {70: 700, 80: 800, 200: 2000, 1401: 14010, 1402: 14020, 101: 1010, 102: 1020}
  owner_by_vehicle = {81: 80}
  for label, actual_events, expected in produced:
    assert actual_events, f"{label}: service produced no event"
    assert len(actual_events) == len(expected), f"{label}: wrong event count {actual_events!r}"
    for event, (account_id, message, request_id) in zip(actual_events, expected, strict=True):
      assert event["message"] == message, f"{label}: unexpected message {event!r}"
      assert event["request_id"] == request_id, f"{label}: unexpected reference id {event!r}"
      assert set(event) == {"recipient_user_id", "recipient_vehicle_id", "request_id", "message"}
      resolved_user_id = event["recipient_user_id"]
      if resolved_user_id is None:
        resolved_user_id = owner_by_vehicle[event["recipient_vehicle_id"]]
      assert account_by_user[resolved_user_id] == account_id
      event_rows.append(event)
      expected_sends.append((account_id, "updated", message, {
        "reference_type": "borrow_request", "reference_id": request_id,
      }))

  session = DispatchSession(account_by_user=account_by_user, owner_by_vehicle=owner_by_vehicle)
  monkeypatch.setattr(borrowing_notifications, "SessionLocal", lambda: session)
  sent = []

  async def record_send(_db, account_id, notification_type, message, **kwargs):
    sent.append((account_id, notification_type.value, message, kwargs))

  monkeypatch.setattr(borrowing_notifications, "send_targeted_notification", record_send)
  asyncio.run(borrowing_notifications.dispatch_borrowing_notifications(event_rows))

  assert sent == expected_sends
  assert session.closed


class FailureSession:
  def __init__(self, *, fail_account=None, fail_insert_account=None):
    self.fail_account = fail_account
    self.fail_insert_account = fail_insert_account
    self.current_account = None
    self.rollback_count = 0
    self.closed = False
    self.commits = 0
    self.added = []

  def execute(self, statement):
    user_id = statement._where_criteria[0].right.value
    if user_id == self.fail_account:
      raise RuntimeError("lookup failure")
    self.current_account = user_id + 1000
    return ScalarResult(self.current_account)

  def add(self, notification):
    if self.current_account == self.fail_insert_account:
      raise RuntimeError("insert failure")
    self.added.append(notification)

  def commit(self):
    self.commits += 1

  def refresh(self, notification):
    notification.notification_id = self.commits
    notification.created_at = datetime(2030, 1, 1, tzinfo=timezone.utc)

  def rollback(self):
    self.rollback_count += 1

  def close(self):
    self.closed = True


class FailingWebSocket:
  async def send_json(self, _message):
    raise RuntimeError("websocket failure")


class NotificationListQuery:
  def __init__(self, rows):
    self.rows = rows

  def filter(self, *_conditions):
    return self

  def order_by(self, *_expressions):
    return self

  def all(self):
    return self.rows


class NotificationListSession:
  def __init__(self, rows):
    self.rows = rows

  def query(self, model):
    assert model is Notification
    return NotificationListQuery(self.rows)


def test_notifications_mine_exposes_borrow_references_and_null_legacy_values():
  rows = [
    Notification(
      notification_id=51,
      recipient_id=801,
      notification_type=NotificationType.UPDATED,
      message="Your vehicle borrow request was approved.",
      is_read=False,
      created_at=datetime(2030, 1, 1, tzinfo=timezone.utc),
      reference_type="borrow_request",
      reference_id=501,
    ),
    Notification(
      notification_id=52,
      recipient_id=801,
      notification_type=NotificationType.UPDATED,
      message="An older notification",
      is_read=True,
      created_at=datetime(2029, 1, 1, tzinfo=timezone.utc),
    ),
  ]
  app = FastAPI()
  app.include_router(notifications_router, prefix="/notifications")
  app.dependency_overrides[get_db] = lambda: NotificationListSession(rows)
  app.dependency_overrides[require_approved_account] = lambda: type(
    "Account", (), {"account_id": 801, "role": AccountRole.DRIVER}
  )()

  async def request():
    async with httpx.AsyncClient(
      transport=httpx.ASGITransport(app=app), base_url="http://test.local"
    ) as client:
      return await client.get("/notifications/mine")

  import fastapi.dependencies.utils
  import fastapi.routing
  import starlette.concurrency

  modules = (fastapi.dependencies.utils, fastapi.routing, starlette.concurrency)
  originals = [(module, module.run_in_threadpool) for module in modules]

  async def inline(function, *args, **kwargs):
    return function(*args, **kwargs)

  try:
    for module in modules:
      module.run_in_threadpool = inline
    response = asyncio.run(request())
  finally:
    for module, original in originals:
      module.run_in_threadpool = original

  assert response.status_code == 200
  assert response.json() == [
    {
      "notification_id": 51,
      "recipient_id": 801,
      "notification_type": "updated",
      "message": "Your vehicle borrow request was approved.",
      "is_read": False,
      "created_at": "2030-01-01T00:00:00Z",
      "reference_type": "borrow_request",
      "reference_id": 501,
    },
    {
      "notification_id": 52,
      "recipient_id": 801,
      "notification_type": "updated",
      "message": "An older notification",
      "is_read": True,
      "created_at": "2029-01-01T00:00:00Z",
      "reference_type": None,
      "reference_id": None,
    },
  ]


@pytest.mark.parametrize("failure", ["insert", "websocket"])
def test_insert_and_websocket_failures_still_attempt_later_recipients(monkeypatch, failure):
  first_account = 1101
  second_account = 1102
  session = FailureSession(fail_insert_account=first_account if failure == "insert" else None)
  monkeypatch.setattr(borrowing_notifications, "SessionLocal", lambda: session)
  delivered = FakeWebSocket()
  manager.active_connections[first_account] = FailingWebSocket()
  manager.active_connections[second_account] = delivered
  try:
    asyncio.run(borrowing_notifications.dispatch_borrowing_notifications([
      {"recipient_user_id": 101, "recipient_vehicle_id": None, "request_id": 1, "message": "first"},
      {"recipient_user_id": 102, "recipient_vehicle_id": None, "request_id": 2, "message": "second"},
    ]))
  finally:
    manager.disconnect(first_account)
    manager.disconnect(second_account)

  assert delivered.sent and delivered.sent[0]["data"]["reference_id"] == 2
  assert session.rollback_count == (1 if failure == "insert" else 0)
  assert session.closed


@pytest.mark.parametrize("failure", ["lookup", "insert", "websocket"])
def test_route_response_is_unchanged_when_background_delivery_fails(monkeypatch, failure):
  import test_vehicle_borrow_requests as request_tests

  request_db = request_tests._DB()
  app = request_tests._app(request_db)
  # Use the request fake as the request-scoped session; its commit is the
  # synchronization point checked by the background session factory.
  app.dependency_overrides[request_tests.get_db] = lambda: request_db
  sessions = []

  def session_factory():
    assert request_db.commit_count == 1, "notification task started before service commit"
    session = FailureSession(
      fail_account=80 if failure == "lookup" else None,
      fail_insert_account=1080 if failure == "insert" else None,
    )
    assert session is not request_db
    sessions.append(session)
    return session

  monkeypatch.setattr(borrowing_notifications, "SessionLocal", session_factory)
  if failure == "websocket":
    manager.active_connections[1080] = FailingWebSocket()
  try:
    response = request_tests._request(
      app, "POST", "/borrowing/requests", json={"vehicle_id": 81}
    )
  finally:
    manager.disconnect(1080)

  assert response.status_code == 201
  assert response.json() == {
    "request_id": 901,
    "vehicle_id": 81,
    "status": "pending",
    "created_at": "2030-01-01T00:00:00Z",
  }
  assert len(sessions) == 1 and sessions[0].closed


def test_failed_service_call_does_not_schedule_background_dispatch(monkeypatch):
  import app.routers.borrowing as borrowing_router
  import test_vehicle_borrow_requests as request_tests

  scheduled = []
  monkeypatch.setattr(
    borrowing_router, "create_borrow_request",
    lambda *_args, **_kwargs: pytest.fail("service should be replaced below"),
  )

  def fail_service(*_args, **_kwargs):
    from fastapi import HTTPException
    raise HTTPException(status_code=409, detail="lost claim")

  monkeypatch.setattr(borrowing_router, "create_borrow_request", fail_service)
  monkeypatch.setattr(
    borrowing_router, "_schedule_borrowing_notifications",
    lambda _background, events: scheduled.append(list(events)),
  )
  app = request_tests._app(object())
  response = request_tests._request(
    app, "POST", "/borrowing/requests", json={"vehicle_id": 81}
  )
  assert response.status_code == 409
  assert scheduled == []


def test_event_payloads_exclude_owner_messages_return_notes_and_personal_values(monkeypatch):
  import test_borrow_request_review as review_tests
  import test_vehicle_borrow_requests as request_tests

  private_values = [
    "OWNER_MESSAGE_SECRET", "RETURN_NOTE_SECRET", "PRIVATE_NAME_SECRET",
    "PRIVATE_CONTACT_SECRET", "PRIVATE_LICENSE_SECRET",
  ]
  borrower = type("Borrower", (), {
    "user_id": 200, "account_id": 20, "application_status": "approved",
    "first_name": private_values[2], "last_name": "Last",
    "contact_number": private_values[3], "license_num": private_values[4],
  })()
  monkeypatch.setattr(review_tests, "BORROWER", borrower)
  review_tests._review_context(monkeypatch)
  db = review_tests.ReviewDB()
  events = []
  review_tests.service.reject_borrow_request(
    db, review_tests.OWNER_ACCOUNT, request_id=400,
    owner_message=private_values[0], notification_events=events,
  )

  return_db = request_tests._DB(caller=request_tests.OWNER)
  return_db.existing_request = request_tests._return_request(
    return_requested_at=datetime(2030, 1, 1, tzinfo=timezone.utc)
  )
  return_db.confirm_claim = type("Claim", (), {
    "ended_at": datetime(2030, 1, 2, tzinfo=timezone.utc),
  })()
  return_db.assignment_delete_claim = (81, 70, 901)
  return_events = []
  request_tests.service.confirm_borrow_return(
    return_db, request_tests.OWNER_ACCOUNT, request_id=901,
    note=private_values[1], notification_events=return_events,
  )

  all_events = events + return_events
  encoded = repr(all_events)
  assert all(value not in encoded for value in private_values)
  assert [event["message"] for event in all_events] == [
    "Your vehicle borrow request was rejected.",
    "The owner confirmed the vehicle return.",
  ]

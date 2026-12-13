from fastapi import Response

from app.routers.auth import logout


def test_logout_deletes_access_token_with_login_cookie_attributes():
  response = Response()

  result = logout(response)

  cookie = response.headers["set-cookie"]
  assert result == {"detail": "Logged out successfully"}
  assert 'access_token="";' in cookie
  assert "Max-Age=0" in cookie
  assert "HttpOnly" in cookie
  assert "SameSite=none" in cookie
  assert "Secure" in cookie
  assert "Path=/" in cookie

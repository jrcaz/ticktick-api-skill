#!/usr/bin/env python3
"""TickTick OAuth 2.0 Authorization Flow — one-time setup and token management.

Usage:
    python3 ticktick_auth.py authorize    # Start OAuth flow (opens browser)
    python3 ticktick_auth.py status       # Check current auth status
    python3 ticktick_auth.py refresh      # Manually refresh token

Requires TICKTICK_CLIENT_ID and TICKTICK_CLIENT_SECRET env vars,
or a config file at ~/.ticktick/config.json.
"""

import base64
import json
import os
import sys
import time
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

try:
    import requests
except ImportError:
    print("ERROR: 'requests' library required. Install with: pip install requests")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Config paths
# ---------------------------------------------------------------------------

CONFIG_DIR = Path(os.environ.get("TICKTICK_CONFIG_DIR", Path.home() / ".ticktick"))
CONFIG_FILE = CONFIG_DIR / "config.json"

AUTHORIZE_URL = "https://ticktick.com/oauth/authorize"
TOKEN_URL = "https://ticktick.com/oauth/token"
SCOPE = "tasks:write tasks:read"
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8080/callback"
DEFAULT_PORT = 8080


def _load_config() -> dict:
    """Load or create default config."""
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {
        "client_id": os.environ.get("TICKTICK_CLIENT_ID", ""),
        "client_secret": os.environ.get("TICKTICK_CLIENT_SECRET", ""),
        "redirect_uri": os.environ.get("TICKTICK_REDIRECT_URI", DEFAULT_REDIRECT_URI),
        "access_token": "",
        "refresh_token": "",
        "token_expires_at": 0,
    }


def _save_config(config: dict) -> None:
    """Persist config to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)
    try:
        CONFIG_FILE.chmod(0o600)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# OAuth Callback Server
# ---------------------------------------------------------------------------

class _CallbackHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler that captures the OAuth callback code."""

    auth_code: str | None = None
    error: str | None = None

    def do_GET(self):
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        if "code" in params:
            _CallbackHandler.auth_code = params["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"""
                <html><body style="font-family:sans-serif;text-align:center;padding-top:100px">
                <h1>&#10004; Authorization Successful!</h1>
                <p>You can close this window now.</p>
                </body></html>
            """)
        elif "error" in params:
            _CallbackHandler.error = params["error"][0]
            self.send_response(400)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(f"<html><body><h1>Authorization Failed</h1><p>Error: {_CallbackHandler.error}</p></body></html>".encode())
        else:
            self.send_response(400)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress noisy server logs."""
        pass


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_authorize(config: dict) -> None:
    """Run the full OAuth 2.0 authorization code flow."""
    client_id = config.get("client_id") or os.environ.get("TICKTICK_CLIENT_ID")
    client_secret = config.get("client_secret") or os.environ.get("TICKTICK_CLIENT_SECRET")
    redirect_uri = config.get("redirect_uri", DEFAULT_REDIRECT_URI)

    if not client_id or not client_secret:
        print("ERROR: Missing OAuth credentials.")
        print("Set environment variables:")
        print("  export TICKTICK_CLIENT_ID='your_client_id'")
        print("  export TICKTICK_CLIENT_SECRET='your_client_secret'")
        print("Or create ~/.ticktick/config.json with client_id and client_secret.")
        print("\nCreate an app at: https://developer.ticktick.com/manage")
        sys.exit(1)

    # Parse port from redirect URI
    parsed = urlparse(redirect_uri)
    port = parsed.port or DEFAULT_PORT
    callback_path = parsed.path or "/callback"

    # Step 1: Build authorization URL
    import secrets
    state = secrets.token_urlsafe(32)
    auth_url = (
        f"{AUTHORIZE_URL}?client_id={client_id}"
        f"&scope={SCOPE.replace(' ', '%20')}"
        f"&state={state}"
        f"&redirect_uri={redirect_uri}"
        f"&response_type=code"
    )

    # Step 2: Start local server to receive callback
    server = HTTPServer(("127.0.0.1", port), _CallbackHandler)
    server.timeout = 120  # 2-minute timeout

    print(f"\n{'='*60}")
    print("  TickTick OAuth 2.0 Authorization")
    print(f"{'='*60}")
    print(f"\nOpening browser for authorization...")
    print(f"If browser doesn't open, visit:\n  {auth_url}\n")
    print(f"Listening for callback at {redirect_uri}")
    print("(Timeout: 2 minutes)\n")

    # Open browser
    webbrowser.open(auth_url)

    # Step 3: Wait for callback
    _CallbackHandler.auth_code = None
    _CallbackHandler.error = None

    while _CallbackHandler.auth_code is None and _CallbackHandler.error is None:
        server.handle_request()

    if _CallbackHandler.error:
        print(f"\nERROR: Authorization failed: {_CallbackHandler.error}")
        sys.exit(1)

    code = _CallbackHandler.auth_code
    print(f"Authorization code received!")

    # Step 4: Exchange code for tokens
    print("Exchanging code for access token...")
    creds = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    resp = requests.post(
        TOKEN_URL,
        headers={
            "Authorization": f"Basic {creds}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        data={
            "grant_type": "authorization_code",
            "code": code,
            "scope": SCOPE,
            "redirect_uri": redirect_uri,
        },
    )

    if resp.status_code != 200:
        print(f"\nERROR: Token exchange failed ({resp.status_code})")
        print(f"Response: {resp.text}")
        sys.exit(1)

    token_data = resp.json()
    config["access_token"] = token_data["access_token"]
    config["refresh_token"] = token_data.get("refresh_token", "")
    config["token_expires_at"] = time.time() + token_data.get("expires_in", 86400)
    _save_config(config)

    print(f"\n{'='*60}")
    print("  Authorization Successful!")
    print(f"{'='*60}")
    print(f"\n  Access token saved to: {CONFIG_FILE}")
    print(f"  Token expires at: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(config['token_expires_at']))}")
    print(f"\nYou can now use the TickTick API client:")
    print(f"  from ticktick_api import TickTickAPI")
    print(f"  api = TickTickAPI()")
    print(f"  api.create_task(title='Hello TickTick!')\n")


def cmd_status(config: dict) -> None:
    """Check current authentication status."""
    has_token = bool(config.get("access_token"))
    expires_at = config.get("token_expires_at", 0)
    has_refresh = bool(config.get("refresh_token"))
    is_expired = time.time() >= expires_at if has_token else True

    print(f"\n  Config file:    {CONFIG_FILE}")
    print(f"  Client ID:      {config.get('client_id', '(not set)')[:8]}...")
    print(f"  Client Secret:  {'*' * 8 if config.get('client_secret') else '(not set)'}")
    print(f"  Access Token:   {'Present' if has_token else 'Missing'}")
    print(f"  Refresh Token:  {'Present' if has_refresh else 'Missing'}")

    if has_token:
        if is_expired:
            print(f"  Status:         ⚠ EXPIRED (at {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(expires_at))})")
        else:
            print(f"  Status:         ✓ Valid (expires {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(expires_at))})")
    else:
        print(f"  Status:         ✗ Not authenticated")
        print(f"\n  Run: python3 ticktick_auth.py authorize")
    print()


def cmd_refresh(config: dict) -> None:
    """Manually refresh the access token."""
    refresh_token = config.get("refresh_token")
    if not refresh_token:
        print("ERROR: No refresh token available. Run: python3 ticktick_auth.py authorize")
        sys.exit(1)

    client_id = config.get("client_id") or os.environ.get("TICKTICK_CLIENT_ID", "")
    client_secret = config.get("client_secret") or os.environ.get("TICKTICK_CLIENT_SECRET", "")
    creds = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()

    resp = requests.post(
        TOKEN_URL,
        headers={"Authorization": f"Basic {creds}", "Content-Type": "application/x-www-form-urlencoded"},
        data={"grant_type": "refresh_token", "refresh_token": refresh_token, "scope": SCOPE},
    )

    if resp.status_code != 200:
        print(f"ERROR: Token refresh failed ({resp.status_code}): {resp.text}")
        sys.exit(1)

    token_data = resp.json()
    config["access_token"] = token_data["access_token"]
    config["refresh_token"] = token_data.get("refresh_token", refresh_token)
    config["token_expires_at"] = time.time() + token_data.get("expires_in", 86400)
    _save_config(config)

    print(f"Token refreshed! Expires at: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(config['token_expires_at']))}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    config = _load_config()

    if len(sys.argv) < 2:
        print("Usage: python3 ticktick_auth.py <command>")
        print("Commands: authorize, status, refresh")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "authorize":
        cmd_authorize(config)
    elif cmd == "status":
        cmd_status(config)
    elif cmd == "refresh":
        cmd_refresh(config)
    else:
        print(f"Unknown command: {cmd}")
        print("Commands: authorize, status, refresh")
        sys.exit(1)


if __name__ == "__main__":
    main()
"""Exercise a running disposable stack through its public frontend proxy."""

import os
import re
from email.message import Message
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

base = os.environ.get("SMOKE_URL", "http://127.0.0.1:8080")
if not base.startswith(("http://127.0.0.1:", "http://localhost:")):
    raise ValueError("Smoke checks may only target a local disposable stack")


def fetch(path: str, headers: dict[str, str] | None = None) -> tuple[int, Message, bytes]:
    """Send a local GET request and return the raw status, headers, and body."""
    req = Request(base + path, headers=headers or {})  # noqa: S310
    try:
        with urlopen(req, timeout=10) as response:  # noqa: S310
            return response.status, response.headers, response.read()
    except HTTPError as error:
        return error.code, error.headers, error.read()


class KeepRedirect(HTTPRedirectHandler):
    """Surface redirects as responses instead of following them."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def redirect_location(path: str, headers: dict[str, str] | None = None) -> str | None:
    """Return the Location header of a redirect without following it."""
    try:
        build_opener(KeepRedirect).open(Request(base + path, headers=headers or {}), timeout=10)  # noqa: S310
    except HTTPError as error:
        return error.headers.get("Location")
    return None


def api_checks() -> dict[str, bool]:
    """Verify routing, the migrated database behind readiness, and proxy-built redirect URLs."""
    # Redirects must keep the public host, port and scheme. Traefik terminates TLS and sends X-Forwarded-Proto.
    secure_base = base.replace("http://", "https://", 1)
    forwarded = redirect_location("/api/ready/?probe=1", {"X-Forwarded-Proto": "https"})
    return {
        "api health": fetch("/api/health")[0] == 200,
        "api readiness": fetch("/api/ready")[0] == 200,
        "redirect keeps public host": redirect_location("/api/ready/?probe=1") == f"{base}/api/ready?probe=1",
        "redirect keeps forwarded scheme": forwarded == f"{secure_base}/api/ready?probe=1",
    }


def frontend_checks() -> dict[str, bool]:
    """Verify how Nginx serves the built application shell and its hashed assets."""
    status, headers, body = fetch("/")
    script = re.search(r'src="(/assets/[\w.-]+\.js)"', body.decode())
    asset_status, asset_headers, _ = fetch(script.group(1) if script else "/assets/", {"Accept-Encoding": "gzip"})
    route_status, route_headers, _ = fetch("/client-side/route")
    return {
        "shell served": status == 200 and headers.get_content_type() == "text/html",
        "shell revalidated": headers.get("Cache-Control") == "no-cache",
        "shell content security policy": "default-src 'self'" in headers.get("Content-Security-Policy", ""),
        "shell references a hashed script": script is not None,
        "asset served": asset_status == 200,
        "asset cached immutably": "immutable" in asset_headers.get("Cache-Control", ""),
        "asset compressed": asset_headers.get("Content-Encoding") == "gzip",
        "missing asset not found": fetch("/assets/missing-smoke-asset.js")[0] == 404,
        "client route falls back to shell": route_status == 200 and route_headers.get_content_type() == "text/html",
    }


def main() -> None:
    """Verify the public proxy, the API behind it, and the frontend delivery policy."""
    checks = api_checks() | frontend_checks()
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"Stack checks failed: {', '.join(failed)}")
    print("Proxy, migrations, database readiness, redirects and frontend delivery passed.")


if __name__ == "__main__":
    main()

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from demo_app.shoplite import ShopLiteService, order_to_dict


service = ShopLiteService()


class ShopLiteHandler(BaseHTTPRequestHandler):
    def _send(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/orders":
            self._send(404, {"error": "not_found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                raise ValueError("request body is required and must be under 1 MB")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
            order = service.create_order(payload)
            self._send(201, order_to_dict(order))
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            self._send(400, {"error": "invalid_request", "message": str(exc)})

    def do_GET(self) -> None:
        parts = urlparse(self.path).path.strip("/").split("/")
        if len(parts) != 2 or parts[0] not in {"orders", "invoices"}:
            self._send(404, {"error": "not_found"})
            return
        try:
            order_id = int(parts[1])
            if order_id <= 0:
                raise ValueError
            if parts[0] == "orders":
                self._send(200, order_to_dict(service.get_order(order_id)))
            else:
                self._send(200, service.get_invoice(order_id))
        except ValueError:
            self._send(400, {"error": "invalid_order_id"})
        except LookupError as exc:
            self._send(404, {"error": "not_found", "message": str(exc)})

    def log_message(self, format: str, *args: object) -> None:
        print("%s - %s" % (self.address_string(), format % args))


def main() -> None:
    host = os.getenv("APP_HOST", "127.0.0.1")
    port = int(os.getenv("APP_PORT", "8000"))
    server = ThreadingHTTPServer((host, port), ShopLiteHandler)
    print(f"ShopLite running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down ShopLite...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

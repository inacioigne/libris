#!/usr/bin/env python3
"""Obter um token local via Authorization Code e PKCE, sem frontend."""
import base64
import hashlib
import http.server
import json
import secrets
import urllib.parse
import urllib.request
import webbrowser

issuer = "http://localhost:8080/realms/libris"
redirect = "http://localhost:8765/callback"
verifier = secrets.token_urlsafe(64)
challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
state = secrets.token_urlsafe(32)

class Callback(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parts = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parts.query)
        if parts.path != "/callback" or params.get("state") != [state] or "code" not in params:
            self.send_error(400, "Resposta de autorização inválida")
            return
        self.server.code = params["code"][0]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Autenticacao concluida. Pode fechar esta janela.")

server = http.server.HTTPServer(("127.0.0.1", 8765), Callback)
query = urllib.parse.urlencode({"client_id": "libris-local", "response_type": "code", "scope": "openid",
                                "redirect_uri": redirect, "state": state, "code_challenge": challenge,
                                "code_challenge_method": "S256"})
url = f"{issuer}/protocol/openid-connect/auth?{query}"
print("Abra e autentique-se:", url, flush=True)
webbrowser.open(url)
while not hasattr(server, "code"):
    server.handle_request()
body = urllib.parse.urlencode({"grant_type": "authorization_code", "client_id": "libris-local",
                               "redirect_uri": redirect, "code": server.code, "code_verifier": verifier}).encode()
with urllib.request.urlopen(f"{issuer}/protocol/openid-connect/token", data=body, timeout=10) as response:
    print("Token de acesso:\n" + json.load(response)["access_token"])

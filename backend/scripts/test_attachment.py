
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

response = client.post(
    "/attachments",
    files={
        "file": (
            "incident_vpn.txt",
            b"Test incident : impossible de se connecter au VPN.",
            "text/plain"
        )
    }
)

print("Code HTTP :", response.status_code)
print("Reponse :", response.json())

assert response.status_code == 201
print("SUCCESS : endpoint Azure fonctionnel")

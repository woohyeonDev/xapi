import urllib.request
import urllib.error
import json
import uuid

BASE_URL = "http://localhost:3000/xapi/statements"
HEADERS = {
    "X-Experience-API-Version": "1.0.3",
    "Authorization": "Basic dGVzdDp0ZXN0",  # test:test
    "Content-Type": "application/json",
}


def post_statement(payload):
    if "id" not in payload:
        payload["id"] = str(uuid.uuid4())

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE_URL, data=data, headers=HEADERS, method="POST")
    try:
        with urllib.request.urlopen(req) as response:
            return payload["id"]
    except Exception as e:
        print(f"POST failed: {e}")
        return None


def get_statement(param_name, id):
    url = f"{BASE_URL}?{param_name}={id}"
    req = urllib.request.Request(url, headers=HEADERS, method="GET")
    try:
        with urllib.request.urlopen(req) as response:
            print(f"GET {param_name} Status: {response.getcode()}")
            headers = response.info()
            print(f"Headers: {headers}")
            return True
    except urllib.error.HTTPError as e:
        print(f"GET {param_name} Status: {e.code}")
        print(f"Body: {e.read().decode('utf-8')}")
        return False
    except Exception as e:
        print(f"GET failed: {e}")
        return False


# 1. Post a statement
stmt_id = str(uuid.uuid4())
stmt_payload = {
    "id": stmt_id,
    "actor": {
        "objectType": "Agent",
        "name": "Void Target",
        "mbox": "mailto:void@example.com",
    },
    "verb": {
        "id": "http://adlnet.gov/expapi/verbs/attended",
        "display": {"en-US": "attended"},
    },
    "object": {"objectType": "Activity", "id": "http://example.com/activity"},
}
if not post_statement(stmt_payload):
    exit(1)

# 2. Void it
void_id = str(uuid.uuid4())
void_payload = {
    "id": void_id,
    "actor": {
        "objectType": "Agent",
        "name": "Voider",
        "mbox": "mailto:voider@example.com",
    },
    "verb": {
        "id": "http://adlnet.gov/expapi/verbs/voided",
        "display": {"en-US": "voided"},
    },
    "object": {"objectType": "StatementRef", "id": stmt_id},
}
if not post_statement(void_payload):
    print("Failed to post voiding statement")
    exit(1)

# 3. Try to get voided statement using 'voidedStatementId'
print(f"--- Testing GET voidedStatementId={stmt_id} ---")
get_statement("voidedStatementId", stmt_id)

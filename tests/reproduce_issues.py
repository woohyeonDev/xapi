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


def run_test(name, payload, expected_status):
    print(f"--- Test: {name} ---")

    # Generate random ID if not present, to avoid 409 Conflict if run multiple times
    # Note: the test payload might have ID. If it does, and we run twice, we get 409.
    # But for "expected 400", it should fail before DB check.
    # For "expected 200", we might get 409 if we reuse ID.
    # Let's handle 409 as "200ish" for our purposes (passed validation, hit logic).
    # But better to randomize ID.
    if "object" in payload and "id" not in payload:
        # statement ID is usually at top level.
        pass

    # Manually ensure unique ID for success cases.
    if expected_status == 200:
        if "id" not in payload:
            payload["id"] = str(uuid.uuid4())
        else:
            payload["id"] = str(uuid.uuid4())  # Overwrite to prevent conflict

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(BASE_URL, data=data, headers=HEADERS, method="POST")

    try:
        with urllib.request.urlopen(req) as response:
            status_code = response.getcode()
            body = response.read().decode("utf-8")
            print(f"Status: {status_code} (Expected: {expected_status})")
            return True

    except urllib.error.HTTPError as e:
        status_code = e.code
        body = e.read().decode("utf-8")
        print(f"Status: {status_code} (Expected: {expected_status})")
        print(f"Response Body: {body}")  # Always print body for debugging

    except Exception as e:
        print(f"Request failed: {e}")
        return False


# Payloads
tests = [
    {
        "name": "statement actor should fail on 'name': null",
        "payload": {
            "actor": {
                "objectType": "Agent",
                "name": None,
                "mbox": "mailto:xapi@adlnet.gov",
            },
            "verb": {
                "id": "http://adlnet.gov/expapi/verbs/attended",
                "display": {"en-GB": "attended", "en-US": "attended"},
            },
            "object": {
                "objectType": "Activity",
                "id": "http://www.example.com/meetings/occurances/34534",
            },
        },
        "expected": 400,
    },
    {
        "name": "statement context should fail on 'registration': null",
        "payload": {
            "actor": {
                "objectType": "Agent",
                "name": "xAPI account",
                "mbox": "mailto:xapi@adlnet.gov",
            },
            "verb": {
                "id": "http://adlnet.gov/expapi/verbs/attended",
                "display": {"en-GB": "attended", "en-US": "attended"},
            },
            "context": {
                "registration": None,
                "revision": "rev_10_3_2",
                "platform": "Example virtual meeting software",
                "language": "tlh",
                "statement": {
                    "objectType": "StatementRef",
                    "id": "6690e6c9-3ef0-4ed3-8b37-7f3964730bee",
                },
            },
            "object": {
                "objectType": "Activity",
                "id": "http://www.example.com/meetings/occurances/34534",
            },
        },
        "expected": 400,
    },
    {
        "name": "should pass statement template (User got 500)",
        "payload": {
            "actor": {
                "objectType": "Agent",
                "name": "xAPI mbox",
                "mbox": "mailto:xapi@adlnet.gov",
            },
            "verb": {
                "id": "http://adlnet.gov/expapi/verbs/attended",
                "display": {"en-GB": "attended", "en-US": "attended"},
            },
            "object": {
                "objectType": "Activity",
                "id": "http://www.example.com/meetings/occurances/34534",
            },
            "timestamp": "2013-05-18T05:32:34.804Z",
        },
        "expected": 200,
    },
    {
        "name": "statement authority template (User got 500)",
        "payload": {
            "actor": {
                "objectType": "Agent",
                "name": "xAPI account",
                "mbox": "mailto:xapi@adlnet.gov",
            },
            "verb": {
                "id": "http://adlnet.gov/expapi/verbs/attended",
                "display": {"en-GB": "attended", "en-US": "attended"},
            },
            "authority": {
                "objectType": "Group",
                "member": [
                    {
                        "account": {
                            "homePage": "http://example.com/xAPI/OAuth/Token",
                            "name": "oauth_consumer_x75db",
                        }
                    },
                    {"mbox": "mailto:bob@example.com"},
                ],
            },
            "object": {
                "objectType": "Activity",
                "id": "http://www.example.com/meetings/occurances/34534",
            },
        },
        "expected": 200,
    },
]

for t in tests:
    run_test(t["name"], t["payload"], t["expected"])
    print("\n")

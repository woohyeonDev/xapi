import sys
import json
from uuid import uuid4
from datetime import datetime
from app.utils.xapi import validate_xapi_statement, Statement
from pydantic import ValidationError
from fastapi import HTTPException


def debug_xapi():
    print("DEBUG: Starting validation...", flush=True)
    valid_data = {
        "id": str(uuid4()),
        "actor": {"objectType": "Agent", "mbox": "mailto:user@example.com"},
        "verb": {
            "id": "http://adlnet.gov/expapi/verbs/experienced",
            "display": {"en-US": "experienced"},
        },
        "object": {
            "objectType": "Activity",
            "id": "http://example.com/activities/solo-hang-gliding",
            "definition": {"name": {"en-US": "Solo Hang Gliding"}},
        },
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    try:
        validate_xapi_statement(valid_data)
        print("DEBUG: Valid Statement Passed!", flush=True)
    except Exception as e:
        print(f"DEBUG: Valid Statement Failed: {e}", flush=True)
        import traceback

        traceback.print_exc()

    print("\nDEBUG: Testing Strict Mode...", flush=True)
    invalid_data = {
        "actor": {"objectType": "Agent", "mbox": "mailto:user@example.com"},
        "verb": {"id": "http://verb"},
        "object": {"objectType": "Activity", "id": "http://act"},
        "result": {"score": {"raw": "100"}},  # String, should fail strict check
    }
    try:
        validate_xapi_statement(invalid_data)
        print("DEBUG: Strict Mode FAILED (Should have raised error)", flush=True)
    except HTTPException as e:
        print(
            f"DEBUG: Strict Mode Passed (Caught expected error): {e.detail}", flush=True
        )


if __name__ == "__main__":
    debug_xapi()

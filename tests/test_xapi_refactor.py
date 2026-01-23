import json
import traceback
from datetime import datetime
from uuid import uuid4
from app.utils.xapi import validate_xapi_statement, Statement
from fastapi import HTTPException


def test_valid_statement():
    print("Testing Valid Statement...")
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
        model = validate_xapi_statement(valid_data)
        print("✅ Valid statement passed")
    except Exception:
        print("❌ Valid statement failed:")
        traceback.print_exc()


def test_strict_types():
    print("\nTesting Strict Types...")
    # Int passed as string
    invalid_data = {
        "actor": {"objectType": "Agent", "mbox": "mailto:user@example.com"},
        "verb": {"id": "http://adlnet.gov/expapi/verbs/experienced"},
        "object": {
            "objectType": "Activity",
            "id": "http://example.com/activities/solo-hang-gliding",
        },
        "result": {
            "score": {
                "raw": "100"  # String instead of float/int -> Should fail in strict mode
            }
        },
    }

    try:
        validate_xapi_statement(invalid_data)
        print("❌ Strict type check FAILED (Should have raised error)")
    except HTTPException as e:
        print(f"✅ Strict type check passed (Caught expected error): {e.detail}")
    except Exception as e:
        print(f"✅ Strict type check passed (Caught expected error): {e}")


def test_enum_validation():
    print("\nTesting Enum Validation...")
    invalid_data = {
        "actor": {
            "objectType": "InvalidType",  # Should fail
            "mbox": "mailto:user@example.com",
        },
        "verb": {"id": "http://foo.bar"},
        "object": {"id": "http://foo.bar"},
    }

    try:
        validate_xapi_statement(invalid_data)
        print("❌ Enum check FAILED (Should have raised error)")
    except HTTPException as e:
        print(f"✅ Enum check passed: {e.detail}")
    except Exception as e:
        print(f"✅ Enum check passed: {type(e)}")


if __name__ == "__main__":
    try:
        test_valid_statement()
        test_strict_types()
        test_enum_validation()
    except ImportError:
        print(
            "Could not import app.utils.xapi. Make sure you run this from the project root."
        )

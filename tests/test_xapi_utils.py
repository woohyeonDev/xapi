import pytest
from pydantic import ValidationError
from fastapi import HTTPException

from app.utils.xapi import (
    calculate_statement_hash,
    normalize_object,
    validate_xapi_statement,
)
from app.schemas.statement_schema import (
    PostStatementDto,
    ActorSchema,
    VerbSchema,
    ObjectSchema,
)


class TestNormalizeObject:
    def test_normalize_dict_sorts_keys(self):
        obj = {"z": 1, "a": 2, "m": 3}
        result = normalize_object(obj)
        assert list(result.keys()) == ["a", "m", "z"]

    def test_normalize_nested_dict(self):
        obj = {"b": {"z": 1, "a": 2}, "a": 1}
        result = normalize_object(obj)
        assert list(result.keys()) == ["a", "b"]
        assert list(result["b"].keys()) == ["a", "z"]

    def test_normalize_list(self):
        obj = [{"b": 1, "a": 2}, {"d": 3, "c": 4}]
        result = normalize_object(obj)
        assert list(result[0].keys()) == ["a", "b"]
        assert list(result[1].keys()) == ["c", "d"]

    def test_normalize_primitive(self):
        assert normalize_object("string") == "string"
        assert normalize_object(123) == 123
        assert normalize_object(True) is True


class TestCalculateStatementHash:
    def test_same_content_same_hash(self):
        stmt1 = {
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        stmt2 = {
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        assert calculate_statement_hash(stmt1) == calculate_statement_hash(stmt2)

    def test_different_key_order_same_hash(self):
        stmt1 = {
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        stmt2 = {
            "object": {"id": "http://example.com/activities/test"},
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
        }
        assert calculate_statement_hash(stmt1) == calculate_statement_hash(stmt2)

    def test_different_content_different_hash(self):
        stmt1 = {
            "actor": {"mbox": "mailto:test1@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        stmt2 = {
            "actor": {"mbox": "mailto:test2@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        assert calculate_statement_hash(stmt1) != calculate_statement_hash(stmt2)

    def test_includes_optional_fields(self):
        stmt1 = {
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
        }
        stmt2 = {
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/test"},
            "object": {"id": "http://example.com/activities/test"},
            "result": {"success": True},
        }
        assert calculate_statement_hash(stmt1) != calculate_statement_hash(stmt2)


class TestValidateXapiStatement:
    def create_valid_statement(self) -> PostStatementDto:
        return PostStatementDto(
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

    def test_valid_statement_passes(self):
        stmt = self.create_valid_statement()
        validate_xapi_statement(stmt)  # Should not raise

    def test_missing_actor_raises_pydantic_error(self):
        """Pydantic validates required fields at creation time."""
        with pytest.raises(ValidationError):
            PostStatementDto(
                actor=None,
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=ObjectSchema(id="http://example.com/activities/test"),
            )

    def test_missing_verb_raises_pydantic_error(self):
        """Pydantic validates required fields at creation time."""
        with pytest.raises(ValidationError):
            PostStatementDto(
                actor=ActorSchema(mbox="mailto:test@example.com"),
                verb=None,
                object=ObjectSchema(id="http://example.com/activities/test"),
            )

    def test_missing_verb_id_raises_pydantic_error(self):
        """Pydantic validates required fields at creation time."""
        with pytest.raises(ValidationError):
            VerbSchema(id=None)

    def test_missing_object_raises_pydantic_error(self):
        """Pydantic validates required fields at creation time."""
        with pytest.raises(ValidationError):
            PostStatementDto(
                actor=ActorSchema(mbox="mailto:test@example.com"),
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=None,
            )

    def test_missing_object_id_raises(self):
        """Object without id should raise HTTPException in validation."""
        stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(),  # No id
        )
        with pytest.raises(HTTPException) as exc_info:
            validate_xapi_statement(stmt)
        assert exc_info.value.status_code == 400
        assert "object.id is required" in exc_info.value.detail

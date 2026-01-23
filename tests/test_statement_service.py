import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

from fastapi import HTTPException

from app.schemas.statement_schema import (
    PostStatementDto,
    ActorSchema,
    VerbSchema,
    ObjectSchema,
)
from app.services.statement_service import StatementService


class TestStatementServiceGetAbout:
    def test_returns_version(self, statement_service):
        result = statement_service.get_about()
        assert result == {"version": ["1.0.3"]}


class TestStatementServiceGetStatement:
    async def test_get_statement_returns_statement(
        self, statement_service, mock_repository
    ):
        statement_id = "12345678-1234-1234-1234-123456789012"
        expected_statement = {
            "id": statement_id,
            "actor": {"mbox": "mailto:test@example.com"},
            "verb": {"id": "http://example.com/verbs/completed"},
            "object": {"id": "http://example.com/activities/test"},
        }

        mock_stmt = MagicMock()
        mock_stmt.statement = expected_statement
        mock_repository.find_by_id = AsyncMock(return_value=mock_stmt)

        result = await statement_service.get_statement(statement_id)

        assert result == expected_statement
        mock_repository.find_by_id.assert_called_once_with(statement_id)

    async def test_get_statement_not_found_raises_404(
        self, statement_service, mock_repository
    ):
        statement_id = "12345678-1234-1234-1234-123456789012"
        mock_repository.find_by_id = AsyncMock(return_value=None)

        with pytest.raises(HTTPException) as exc_info:
            await statement_service.get_statement(statement_id)

        assert exc_info.value.status_code == 404
        assert "Statement not found" in exc_info.value.detail


class TestStatementServiceStoreStatements:
    async def test_store_single_statement(self, statement_service, mock_repository):
        stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        ids = await statement_service.store_statements(stmt)

        assert len(ids) == 1
        mock_repository.create.assert_called_once()
        mock_repository.commit.assert_called_once()

    async def test_store_multiple_statements(self, statement_service, mock_repository):
        stmts = [
            PostStatementDto(
                actor=ActorSchema(mbox="mailto:test1@example.com"),
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=ObjectSchema(id="http://example.com/activities/test1"),
            ),
            PostStatementDto(
                actor=ActorSchema(mbox="mailto:test2@example.com"),
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=ObjectSchema(id="http://example.com/activities/test2"),
            ),
        ]

        ids = await statement_service.store_statements(stmts)

        assert len(ids) == 2
        assert mock_repository.create.call_count == 2
        mock_repository.commit.assert_called_once()

    async def test_generates_id_if_not_provided(
        self, statement_service, mock_repository
    ):
        stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        ids = await statement_service.store_statements(stmt)

        assert len(ids) == 1
        # UUID format validation
        UUID(ids[0])

    async def test_uses_provided_id(self, statement_service, mock_repository):
        provided_id = "12345678-1234-1234-1234-123456789012"
        stmt = PostStatementDto(
            id=provided_id,
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        ids = await statement_service.store_statements(stmt)

        assert ids == [provided_id]

    async def test_duplicate_id_in_batch_raises_conflict(
        self, statement_service, mock_repository
    ):
        duplicate_id = "12345678-1234-1234-1234-123456789012"
        stmts = [
            PostStatementDto(
                id=duplicate_id,
                actor=ActorSchema(mbox="mailto:test1@example.com"),
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=ObjectSchema(id="http://example.com/activities/test1"),
            ),
            PostStatementDto(
                id=duplicate_id,
                actor=ActorSchema(mbox="mailto:test2@example.com"),
                verb=VerbSchema(id="http://example.com/verbs/test"),
                object=ObjectSchema(id="http://example.com/activities/test2"),
            ),
        ]

        with pytest.raises(HTTPException) as exc_info:
            await statement_service.store_statements(stmts)

        assert exc_info.value.status_code == 409
        assert "Duplicate statement ID in batch" in exc_info.value.detail

    async def test_existing_id_same_content_returns_id(
        self, statement_service, mock_repository
    ):
        existing_id = "12345678-1234-1234-1234-123456789012"
        stmt = PostStatementDto(
            id=existing_id,
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        # Mock existing statement with same hash
        existing_stmt = MagicMock()
        existing_stmt.id = UUID(existing_id)
        # Calculate the same hash
        from app.utils.xapi import calculate_statement_hash

        existing_stmt.hash = calculate_statement_hash(
            {
                "actor": {"mbox": "mailto:test@example.com"},
                "verb": {"id": "http://example.com/verbs/test"},
                "object": {"id": "http://example.com/activities/test"},
            }
        )
        mock_repository.find_by_ids = AsyncMock(return_value=[existing_stmt])

        ids = await statement_service.store_statements(stmt)

        assert ids == [existing_id]
        mock_repository.create.assert_not_called()

    async def test_existing_id_different_content_raises_conflict(
        self, statement_service, mock_repository
    ):
        existing_id = "12345678-1234-1234-1234-123456789012"
        stmt = PostStatementDto(
            id=existing_id,
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        # Mock existing statement with different hash
        existing_stmt = MagicMock()
        existing_stmt.id = UUID(existing_id)
        existing_stmt.hash = "different_hash"
        mock_repository.find_by_ids = AsyncMock(return_value=[existing_stmt])

        with pytest.raises(HTTPException) as exc_info:
            await statement_service.store_statements(stmt)

        assert exc_info.value.status_code == 409
        assert "Statement conflict" in exc_info.value.detail

    async def test_rollback_on_error(self, statement_service, mock_repository):
        mock_repository.create = AsyncMock(side_effect=Exception("DB error"))

        stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/test"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        with pytest.raises(HTTPException):
            await statement_service.store_statements(stmt)

        mock_repository.rollback.assert_called_once()


class TestStatementServiceVoiding:
    async def test_voiding_statement_marks_target_as_voided(
        self, statement_service, mock_repository
    ):
        target_id = "12345678-1234-1234-1234-123456789012"

        # First, create target statement
        target_stmt = PostStatementDto(
            id=target_id,
            actor=ActorSchema(mbox="mailto:test@example.com"),
            verb=VerbSchema(id="http://example.com/verbs/completed"),
            object=ObjectSchema(id="http://example.com/activities/test"),
        )

        # Then create voiding statement
        voiding_stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:admin@example.com"),
            verb=VerbSchema(id="http://adlnet.gov/expapi/verbs/voided"),
            object=ObjectSchema(objectType="StatementRef", id=target_id),
        )

        # Store both in batch
        await statement_service.store_statements([target_stmt, voiding_stmt])

        mock_repository.void_statements.assert_called_once()
        call_args = mock_repository.void_statements.call_args[0][0]
        assert target_id in call_args

    async def test_voiding_without_statement_ref_raises_error(
        self, statement_service, mock_repository
    ):
        voiding_stmt = PostStatementDto(
            actor=ActorSchema(mbox="mailto:admin@example.com"),
            verb=VerbSchema(id="http://adlnet.gov/expapi/verbs/voided"),
            object=ObjectSchema(
                id="http://example.com/activities/test"
            ),  # Not StatementRef
        )

        with pytest.raises(HTTPException) as exc_info:
            await statement_service.store_statements(voiding_stmt)

        assert exc_info.value.status_code == 400
        assert "StatementRef" in exc_info.value.detail

    async def test_cannot_void_voiding_statement_in_batch(
        self, statement_service, mock_repository
    ):
        voiding_stmt1 = PostStatementDto(
            id="11111111-1111-1111-1111-111111111111",
            actor=ActorSchema(mbox="mailto:admin@example.com"),
            verb=VerbSchema(id="http://adlnet.gov/expapi/verbs/voided"),
            object=ObjectSchema(
                objectType="StatementRef", id="22222222-2222-2222-2222-222222222222"
            ),
        )

        voiding_stmt2 = PostStatementDto(
            id="22222222-2222-2222-2222-222222222222",
            actor=ActorSchema(mbox="mailto:admin@example.com"),
            verb=VerbSchema(id="http://adlnet.gov/expapi/verbs/voided"),
            object=ObjectSchema(
                objectType="StatementRef", id="11111111-1111-1111-1111-111111111111"
            ),
        )

        with pytest.raises(HTTPException) as exc_info:
            await statement_service.store_statements([voiding_stmt1, voiding_stmt2])

        assert exc_info.value.status_code == 400
        assert "Cannot void a voiding statement" in exc_info.value.detail

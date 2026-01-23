import pytest
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

from app.domains.xapi.statement.repository import StatementRepository
from app.domains.xapi.statement.service import StatementService


@pytest.fixture
def mock_repository():
    """Create a mock repository for testing."""
    repo = MagicMock(spec=StatementRepository)
    repo.find_by_id = AsyncMock(return_value=None)
    repo.find_by_ids = AsyncMock(return_value=[])
    repo.create = AsyncMock()
    repo.void_statements = AsyncMock(return_value=0)
    repo.flush = AsyncMock()
    repo.commit = AsyncMock()
    repo.rollback = AsyncMock()
    return repo


@pytest.fixture
def statement_service(mock_repository):
    """Create a statement service with mock repository."""
    return StatementService(mock_repository)


@pytest.fixture
def valid_statement_data():
    """Return valid statement data for testing."""
    return {
        "actor": {"mbox": "mailto:test@example.com"},
        "verb": {"id": "http://example.com/verbs/completed"},
        "object": {"id": "http://example.com/activities/test"},
    }


@pytest.fixture
def valid_statement_with_id():
    """Return valid statement data with ID."""
    return {
        "id": "12345678-1234-1234-1234-123456789012",
        "actor": {"mbox": "mailto:test@example.com"},
        "verb": {"id": "http://example.com/verbs/completed"},
        "object": {"id": "http://example.com/activities/test"},
    }

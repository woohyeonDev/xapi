import logging
from datetime import datetime
from uuid import UUID

import json as json_lib
from sqlalchemy import select, update, text, or_, and_
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql.expression import cast, literal
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.generated import Statements

logger = logging.getLogger(__name__)

# Default limit for statements query
DEFAULT_LIMIT = 100


class StatementRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_id(self, id: str) -> Statements | None:
        """Find a statement by ID."""
        result = await self.session.execute(
            select(Statements).where(Statements.id == UUID(id))
        )
        return result.scalar_one_or_none()

    async def find_by_ids(self, ids: list[str]) -> list[Statements]:
        """Find statements by list of IDs."""
        if not ids:
            return []
        uuid_ids = [UUID(id) for id in ids]
        result = await self.session.execute(
            select(Statements).where(Statements.id.in_(uuid_ids))
        )
        return list(result.scalars().all())

    async def find_by_hashes(self, hashes: list[str]) -> list[Statements]:
        """Find statements by list of hashes."""
        if not hashes:
            return []
        result = await self.session.execute(
            select(Statements).where(Statements.hash.in_(hashes))
        )
        return list(result.scalars().all())

    async def find_all(
        self,
        agent: dict | None = None,
        verb: str | None = None,
        activity: str | None = None,
        registration: str | None = None,
        related_activities: bool = False,
        related_agents: bool = False,
        since: str | None = None,
        until: str | None = None,
        limit: int = 0,
        ascending: bool = False,
        cursor: str | None = None,
    ) -> dict:
        """
        Find non-voided statements with optional filters.
        Returns dict with 'statements' and 'has_more' for pagination.
        """
        conditions = [Statements.voided == False]  # noqa: E712
        # if not since and not until:
        #     conditions.append(Statements.voided == False)
        # Agent filter
        if agent:
            agent_conditions = self._build_agent_conditions(agent, related_agents)
            if agent_conditions is not None:
                conditions.append(agent_conditions)

        # Verb filter
        if verb:
            logger.info(f"[FILTER] Verb filter: {verb}")
            conditions.append(Statements.verb["id"].astext == verb)

        # Activity filter
        if activity:
            activity_conditions = self._build_activity_conditions(
                activity, related_activities
            )
            if activity_conditions is not None:
                conditions.append(activity_conditions)

        # Registration filter
        if registration:
            conditions.append(
                Statements.statement["context"]["registration"].astext == registration
            )

        # Since filter (stored > since)
        if since:
            try:
                since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
                logger.info(f"[FILTER] Since filter: stored > {since_dt}")
                conditions.append(Statements.stored > since_dt)
            except ValueError:
                logger.warning(f"Invalid since datetime: {since}")

        # Until filter (stored <= until)
        if until:
            try:
                until_dt = datetime.fromisoformat(until.replace("Z", "+00:00"))
                conditions.append(Statements.stored <= until_dt)
            except ValueError:
                logger.warning(f"Invalid until datetime: {until}")

        # Cursor-based pagination (stored timestamp + id for uniqueness)
        if cursor:
            try:
                # Cursor format: "stored_iso|uuid"
                cursor_stored, cursor_id = cursor.rsplit("|", 1)
                cursor_dt = datetime.fromisoformat(cursor_stored.replace("Z", "+00:00"))
                cursor_uuid = UUID(cursor_id)

                if ascending:
                    # For ascending: get records after cursor
                    conditions.append(
                        or_(
                            Statements.stored > cursor_dt,
                            and_(
                                Statements.stored == cursor_dt,
                                Statements.id > cursor_uuid,
                            ),
                        )
                    )
                else:
                    # For descending: get records before cursor
                    conditions.append(
                        or_(
                            Statements.stored < cursor_dt,
                            and_(
                                Statements.stored == cursor_dt,
                                Statements.id < cursor_uuid,
                            ),
                        )
                    )
            except (ValueError, IndexError) as e:
                logger.warning(f"Invalid cursor format: {cursor}, error: {e}")

        # Build query
        query = select(Statements).where(and_(*conditions))

        # Order by stored, then by id for consistent ordering
        if ascending:
            query = query.order_by(Statements.stored.asc(), Statements.id.asc())
        else:
            query = query.order_by(Statements.stored.desc(), Statements.id.desc())

        # Fetch limit + 1 to check if there are more results
        effective_limit = limit if limit > 0 else DEFAULT_LIMIT
        query = query.limit(effective_limit + 1)

        result = await self.session.execute(query)
        statements = list(result.scalars().all())

        # Debug: log found statements and their voided status
        logger.info(f"[QUERY] Found {len(statements)} non-voided statements")
        for s in statements[:5]:  # Log first 5
            logger.info(f"[QUERY]   - id={s.id}, voided={s.voided}")

        # Find voiding statements for voided statements that would have matched the filter
        # (xAPI spec: when a statement is voided, return the voiding statement instead)
        if not since and not until and not cursor:
            voiding_statements = await self._find_related_voiding_statements(
                agent, verb, activity, registration, related_activities, related_agents
            )
            if voiding_statements:
                logger.info(
                    f"[QUERY] Found {len(voiding_statements)} voiding statements"
                )
                # Add voiding statements to the result (they have different verb)
                statements.extend(voiding_statements)
                # Re-sort by stored desc, id desc
                if ascending:
                    statements.sort(key=lambda s: (s.stored, s.id))
                else:
                    statements.sort(key=lambda s: (s.stored, s.id), reverse=True)

        # Check if there are more results
        has_more = len(statements) > effective_limit
        if has_more:
            statements = statements[:effective_limit]  # Remove the extra record

        return {
            "statements": statements,
            "has_more": has_more,
            "limit": effective_limit,
        }

    async def _find_related_voiding_statements(
        self,
        agent: dict | None,
        verb: str | None,
        activity: str | None,
        registration: str | None,
        related_activities: bool,
        related_agents: bool,
    ) -> list[Statements]:
        """Find voiding statements for voided statements that would have matched the filters."""
        # Build conditions for voided statements (same as main query but voided=True)
        conditions = [Statements.voided.is_(True)]

        if agent:
            agent_conditions = self._build_agent_conditions(agent, related_agents)
            if agent_conditions is not None:
                conditions.append(agent_conditions)

        if verb:
            conditions.append(Statements.verb["id"].astext == verb)

        if activity:
            activity_conditions = self._build_activity_conditions(
                activity, related_activities
            )
            if activity_conditions is not None:
                conditions.append(activity_conditions)

        if registration:
            conditions.append(
                Statements.statement["context"]["registration"].astext == registration
            )

        # Find voided statements that would have matched
        voided_query = select(Statements.id).where(and_(*conditions))
        voided_result = await self.session.execute(voided_query)
        voided_ids = [str(row[0]) for row in voided_result.all()]

        if not voided_ids:
            return []

        logger.info(
            f"[QUERY] Found {len(voided_ids)} voided statements that would have matched"
        )

        # Find voiding statements for these voided statements
        voiding_query = select(Statements).where(
            and_(
                Statements.verb["id"].astext == "http://adlnet.gov/expapi/verbs/voided",
                Statements.object["id"].astext.in_(voided_ids),
                Statements.voided.is_(False),
            )
        )
        voiding_result = await self.session.execute(voiding_query)
        return list(voiding_result.scalars().all())

    def _build_agent_conditions(self, agent: dict, related_agents: bool):
        """Build SQL conditions for agent filter."""
        # Get agent identifier (IFI)
        ifi_conditions = self._get_agent_ifi_condition(agent, "actor")

        if not related_agents:
            return ifi_conditions

        # With related_agents=true, also check:
        # - authority
        # - context.instructor
        # - context.team (group members)
        # - object.actor (for SubStatements)
        all_conditions = [ifi_conditions] if ifi_conditions is not None else []

        authority_cond = self._get_agent_ifi_condition(agent, "statement", "authority")
        if authority_cond is not None:
            all_conditions.append(authority_cond)

        instructor_cond = self._get_agent_ifi_condition(
            agent, "statement", "context", "instructor"
        )
        if instructor_cond is not None:
            all_conditions.append(instructor_cond)

        team_cond = self._get_agent_ifi_condition(agent, "statement", "context", "team")
        if team_cond is not None:
            all_conditions.append(team_cond)

        # SubStatement actor
        substatement_actor_cond = self._get_agent_ifi_condition(
            agent, "object", "actor"
        )
        if substatement_actor_cond is not None:
            all_conditions.append(substatement_actor_cond)

        return or_(*all_conditions) if all_conditions else None

    def _get_agent_ifi_condition(self, agent: dict, *path):
        """Build condition matching agent IFI at given JSON path."""
        # Determine which IFI the agent has
        if "mbox" in agent:
            if len(path) == 1 and path[0] == "actor":
                return Statements.actor["mbox"].astext == agent["mbox"]
            else:
                col = (
                    Statements.statement
                    if path[0] == "statement"
                    else getattr(Statements, path[0], None)
                )
                if col is None:
                    return None
                for key in path[1:]:
                    col = col[key]
                return col["mbox"].astext == agent["mbox"]

        elif "mbox_sha1sum" in agent:
            if len(path) == 1 and path[0] == "actor":
                return Statements.actor["mbox_sha1sum"].astext == agent["mbox_sha1sum"]
            else:
                col = (
                    Statements.statement
                    if path[0] == "statement"
                    else getattr(Statements, path[0], None)
                )
                if col is None:
                    return None
                for key in path[1:]:
                    col = col[key]
                return col["mbox_sha1sum"].astext == agent["mbox_sha1sum"]

        elif "openid" in agent:
            if len(path) == 1 and path[0] == "actor":
                return Statements.actor["openid"].astext == agent["openid"]
            else:
                col = (
                    Statements.statement
                    if path[0] == "statement"
                    else getattr(Statements, path[0], None)
                )
                if col is None:
                    return None
                for key in path[1:]:
                    col = col[key]
                return col["openid"].astext == agent["openid"]

        elif "account" in agent:
            account = agent["account"]
            if len(path) == 1 and path[0] == "actor":
                return and_(
                    Statements.actor["account"]["homePage"].astext
                    == account.get("homePage"),
                    Statements.actor["account"]["name"].astext == account.get("name"),
                )
            else:
                col = (
                    Statements.statement
                    if path[0] == "statement"
                    else getattr(Statements, path[0], None)
                )
                if col is None:
                    return None
                for key in path[1:]:
                    col = col[key]
                return and_(
                    col["account"]["homePage"].astext == account.get("homePage"),
                    col["account"]["name"].astext == account.get("name"),
                )

        return None

    def _build_activity_conditions(self, activity: str, related_activities: bool):
        """Build SQL conditions for activity filter."""
        # Basic: match object.id when objectType is Activity (or not specified)
        basic_cond = and_(
            or_(
                Statements.object["objectType"].astext == "Activity",
                Statements.object["objectType"].astext.is_(None),
                ~Statements.object.has_key("objectType"),
            ),
            Statements.object["id"].astext == activity,
        )

        if not related_activities:
            return basic_cond

        # With related_activities=true, also check context.contextActivities
        # (parent, grouping, category, other)
        all_conditions = [basic_cond]

        # Check if activity appears in any contextActivities array
        # Use SQLAlchemy's JSONB contains operator
        # Must convert to JSON string first for asyncpg compatibility
        activity_json_str = json_lib.dumps([{"id": activity}])
        activity_json = cast(literal(activity_json_str), JSONB)
        ca_path = Statements.statement["context"]["contextActivities"]

        context_activity_cond = or_(
            ca_path["parent"].contains(activity_json),
            ca_path["grouping"].contains(activity_json),
            ca_path["category"].contains(activity_json),
            ca_path["other"].contains(activity_json),
        )

        all_conditions.append(context_activity_cond)

        # Also check SubStatement object
        substatement_cond = and_(
            Statements.object["objectType"].astext == "SubStatement",
            Statements.object["object"]["id"].astext == activity,
        )
        all_conditions.append(substatement_cond)

        return or_(*all_conditions)

    async def create(
        self,
        id: str,
        statement: dict,
        actor: dict,
        verb: dict,
        object: dict,
        timestamp: datetime,
        hash: str,
    ) -> Statements:
        """Create a new statement."""
        stmt = Statements(
            id=UUID(id),  # Convert string to UUID explicitly
            statement=statement,
            actor=actor,
            verb=verb,
            object=object,
            timestamp=timestamp,
            hash=hash,
        )
        self.session.add(stmt)
        return stmt

    async def bulk_create(self, statements_data: list[dict]) -> None:
        """Bulk insert statements for better performance."""
        if not statements_data:
            return

        from sqlalchemy.dialects.postgresql import insert

        # Convert IDs to UUID
        values = [
            {
                "id": UUID(data["id"]),
                "statement": data["statement"],
                "actor": data["actor"],
                "verb": data["verb"],
                "object": data["object"],
                "timestamp": data["timestamp"],
                "hash": data["hash"],
            }
            for data in statements_data
        ]

        stmt = insert(Statements).values(values)
        # On conflict do nothing (duplicates already filtered in service)
        stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
        await self.session.execute(stmt)

    async def void_statements(self, ids: list[str]) -> int:
        """Mark statements as voided."""
        logger.info(f"[REPO] void_statements called with ids: {ids}")
        if not ids:
            logger.info("[REPO] No IDs provided, returning 0")
            return 0

        # Convert string IDs to UUIDs for proper PostgreSQL comparison
        uuid_ids = [UUID(id) for id in ids]
        logger.info(f"[REPO] Converted to UUIDs: {uuid_ids}")

        # Check if statements exist before update
        check_result = await self.session.execute(
            select(Statements.id, Statements.voided).where(Statements.id.in_(uuid_ids))
        )
        existing = check_result.all()
        logger.info(
            f"[REPO] Existing statements before update: {[(str(r.id), r.voided) for r in existing]}"
        )

        result = await self.session.execute(
            update(Statements).where(Statements.id.in_(uuid_ids)).values(voided=True)
        )
        logger.info(f"[REPO] Update rowcount: {result.rowcount}")
        return result.rowcount

    async def flush(self) -> None:
        """Flush pending changes."""
        await self.session.flush()

    async def commit(self) -> None:
        """Commit transaction."""
        await self.session.commit()

    async def rollback(self) -> None:
        """Rollback transaction."""
        await self.session.rollback()

    async def get_voiding_statements(
        self,
        target_ids: list[str],
    ) -> list[str]:
        stmt = text(
            """
            SELECT id
            FROM statements
            WHERE verb->>'id' = :verb_id
            AND object->>'id' = ANY(:target_ids)
        """
        )

        result = await self.session.execute(
            stmt,
            {
                "verb_id": "http://adlnet.gov/expapi/verbs/voided",
                "target_ids": target_ids,
            },
        )

        return [row.id for row in result.fetchall()]

    async def check_is_voiding_statement(
        self,
        ids: list[str],
    ) -> list[str]:
        if not ids:
            return []
        uuid_ids = [UUID(id) for id in ids]
        stmt = select(Statements.id).where(
            Statements.id.in_(uuid_ids),
            Statements.verb["id"].astext == "http://adlnet.gov/expapi/verbs/voided",
        )

        result = await self.session.execute(stmt)
        return [str(row.id) for row in result.all()]

    async def check_is_already_voided(
        self,
        target_ids: list[str],
    ) -> list[str]:
        uuid_ids = [UUID(id) for id in target_ids]

        stmt = text(
            """
            SELECT DISTINCT s.id
            FROM statements s
            WHERE s.id = ANY(:target_ids)
            AND EXISTS (
                SELECT 1
                FROM statements v
                WHERE v.verb->>'id' = :voided
                AND v.object->>'id' = s.id::text
            )
        """
        )

        result = await self.session.execute(
            stmt,
            {
                "target_ids": uuid_ids,
                "voided": "http://adlnet.gov/expapi/verbs/voided",
            },
        )

        return [str(row.id) for row in result.fetchall()]

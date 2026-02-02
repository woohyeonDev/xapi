import json
import logging
from datetime import datetime, timezone
from urllib.parse import urlencode
from uuid import uuid4

from fastapi import HTTPException, status

from app.domains.xapi_v2.statement.repository import StatementRepository
from app.domains.xapi_v2.activity.repository import ActivityRepository
from app.domains.xapi_v2.agent.repository import AgentRepository
from app.domains.xapi_v2.statement.service_helper import normalize_context_activities, calculate_statement_hash
from app.domains.xapi_v2.statement.schema import validate_xapi_statement

logger = logging.getLogger(__name__)

VOIDED_VERB_ID = "http://adlnet.gov/expapi/verbs/voided"


class StatementService:
    def __init__(
        self,
        repository: StatementRepository,
        activity_repository: ActivityRepository | None = None,
        agent_repository: AgentRepository | None = None,
    ):
        self.repository = repository
        self.activity_repository = activity_repository
        self.agent_repository = agent_repository

    async def _extract_and_persist_entities(self, statement: dict) -> None:
        """Extract activities and agents from a statement and persist them."""
        # Extract and persist activity from object (if objectType is Activity)
        if self.activity_repository:
            obj = statement.get("object", {})
            if obj.get("objectType", "Activity") == "Activity" and obj.get("id"):
                activity_id = obj["id"]
                definition = obj.get("definition")
                await self.activity_repository.upsert(activity_id, definition)

        # Extract and persist agent from actor
        if self.agent_repository:
            actor = statement.get("actor", {})
            # Only persist Agent type (not Group)
            if actor.get("objectType", "Agent") == "Agent":
                await self.agent_repository.upsert(actor)

    def get_about(self) -> dict:
        from app.domains.xapi_v2.statement.api_helper import VALID_VERSIONS
        return {"version": sorted(list(VALID_VERSIONS))}

    async def get_statements(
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
        Get non-voided statements with optional filters.
        Returns StatementResult format with statements array and more link.
        """
        repo_result = await self.repository.find_all(
            agent=agent,
            verb=verb,
            activity=activity,
            registration=registration,
            related_activities=related_activities,
            related_agents=related_agents,
            since=since,
            until=until,
            limit=limit,
            ascending=ascending,
            cursor=cursor,
        )

        statements = repo_result["statements"]
        has_more = repo_result["has_more"]
        effective_limit = repo_result["limit"]

        # Always collect StatementRef chains regardless of time filters
        # repository.find_all already handles voided filtering and includes voiding statements
        visited = set()
        final_statement_objects = []

        async def collect_chain_recursive(stmt_model):
            if not stmt_model or stmt_model.id in visited:
                return
            visited.add(stmt_model.id)
            logger.info(
                f"[CHAIN] Processing statement {stmt_model.id}, voided={stmt_model.voided}"
            )
            # Only add non-voided statements (voided statements should never be returned)
            if not stmt_model.voided:
                final_statement_objects.append(stmt_model)
                logger.info(f"[CHAIN] Added statement {stmt_model.id}")
            else:
                # voided statement는 직접 반환하지 않음
                # 대신 이 statement를 void한 voiding statement를 찾아서 추가
                logger.info(
                    f"[CHAIN] Skipped voided statement {stmt_model.id}, looking for voiding statement"
                )
                voiding_stmt = await self._find_voiding_statement_for(
                    str(stmt_model.id)
                )
                if voiding_stmt and voiding_stmt.id not in visited:
                    logger.info(
                        f"[CHAIN] Found voiding statement {voiding_stmt.id} for voided {stmt_model.id}"
                    )
                    await collect_chain_recursive(voiding_stmt)

            stmt_data = stmt_model.statement
            if stmt_data.get("object", {}).get("objectType") == "StatementRef":
                target_id = stmt_data["object"]["id"]
                logger.info(f"[CHAIN] Found StatementRef to {target_id}")
                target = await self.repository.find_by_id(target_id)
                if target:
                    logger.info(
                        f"[CHAIN] Found target statement {target_id}, voided={target.voided}"
                    )
                    await collect_chain_recursive(target)
                else:
                    logger.info(f"[CHAIN] Target statement {target_id} not found")

        for s in statements:
            await collect_chain_recursive(s)

        final_statement_objects.sort(key=lambda x: x.stored, reverse=not ascending)
        statement_list = [
            s.statement for s in final_statement_objects if s.statement is not None
        ]

        # Apply limit to final result (chain collection may have added more statements)
        if effective_limit > 0 and len(statement_list) > effective_limit:
            has_more = True
            statement_list = statement_list[:effective_limit]

        result = {"statements": statement_list}

        # Build "more" URL if there are more results
        if has_more and statement_list:
            last_stmt = statements[-1]
            # Cursor format: "stored_iso|uuid"
            next_cursor = f"{last_stmt.stored.isoformat()}|{last_stmt.id}"

            # Build query params for "more" URL
            more_params = {}
            if agent:
                more_params["agent"] = json.dumps(agent)
            if verb:
                more_params["verb"] = verb
            if activity:
                more_params["activity"] = activity
            if registration:
                more_params["registration"] = registration
            if related_activities:
                more_params["related_activities"] = "true"
            if related_agents:
                more_params["related_agents"] = "true"
            if since:
                more_params["since"] = since
            if until:
                more_params["until"] = until
            if limit > 0:
                more_params["limit"] = str(effective_limit)
            if ascending:
                more_params["ascending"] = "true"

            more_params["cursor"] = next_cursor
            result["more"] = f"/xapi/v2/statements?{urlencode(more_params)}"

        return result

    async def get_statement(
        self, statement_id: str | None = None, voided_statement_id: str | None = None
    ) -> dict:
        """
        Get a single statement by ID.
        If statement_id is provided, must NOT be voided.
        If voided_statement_id is provided, MUST be voided.
        """
        target_id = statement_id or voided_statement_id
        logger.info(
            f"[GET] get_statement called: statement_id={statement_id}, voided_statement_id={voided_statement_id}"
        )

        if not target_id:
            raise ValueError("Must provide either statement_id or voided_statement_id")

        statement = await self.repository.find_by_id(target_id)
        logger.info(
            f"[GET] Found statement: {statement is not None}, voided={statement.voided if statement else 'N/A'}"
        )

        if not statement:
            logger.info(f"[GET] Statement not found in DB: {target_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Statement not found: {target_id}",
            )

        # Check voided status matches the query type
        if statement_id and statement.voided:
            # statementId query should not return voided statements
            logger.info(
                f"[GET] Statement is voided but queried with statementId, returning 404"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Statement not found: {target_id}",
            )

        if voided_statement_id and not statement.voided:
            # voidedStatementId query should only return voided statements
            logger.info(
                f"[GET] Statement is NOT voided but queried with voidedStatementId, returning 404"
            )
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Statement not found: {target_id}",
            )

        return statement.statement

    async def store_statements(
        self, content: dict | list[dict], authority: dict | None = None, version: str = "1.0.3"
    ) -> list[str]:
        raw_statements = content if isinstance(content, list) else [content]
        stored_time = datetime.now(timezone.utc)
        stored_time_string = stored_time.isoformat()

        # Prepare models with ID, hash, timestamp
        models: list[dict] = []
        seen_ids: set[str] = set()

        for raw_data in raw_statements:
            validate_xapi_statement(raw_data)

            id = raw_data.get("id") or str(uuid4())
            has_generated_id = raw_data.get("id") is None

            if not has_generated_id and id in seen_ids:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Duplicate statement ID in batch: {id}",
                )
            seen_ids.add(id)

            timestamp = raw_data.get("timestamp") or stored_time_string

            # Build pre-hash statement
            pre_hash_statement = {
                "actor": raw_data["actor"],
                "verb": raw_data["verb"],
                "object": raw_data["object"],
            }
            if raw_data.get("result"):
                pre_hash_statement["result"] = raw_data["result"]
            if raw_data.get("context"):
                pre_hash_statement["context"] = raw_data["context"]
            if raw_data.get("attachments"):
                pre_hash_statement["attachments"] = raw_data["attachments"]

            hash = calculate_statement_hash(pre_hash_statement)

            models.append(
                {
                    "raw_data": raw_data,
                    "id": id,
                    "hash": hash,
                    "timestamp": timestamp,
                    "has_generated_id": has_generated_id,
                }
            )

        # Check conflicts with existing statements (Client IDs)
        client_provided_ids = [m["id"] for m in models if not m["has_generated_id"]]

        # Check conflicts with existing hashes (Generated IDs + Client IDs)
        all_hashes = [m["hash"] for m in models]

        existing_statements_by_id = (
            await self.repository.find_by_ids(client_provided_ids)
            if client_provided_ids
            else []
        )
        existing_statements_by_hash = (
            await self.repository.find_by_hashes(all_hashes) if all_hashes else []
        )

        existing_map_by_id = {str(s.id): s.hash for s in existing_statements_by_id}
        # voided된 statement는 중복 제거 대상에서 제외 (새로 저장해야 함)
        existing_map_by_hash = {
            s.hash: str(s.id) for s in existing_statements_by_hash if not s.voided
        }

        # Check voiding statements
        voiding_info = self._extract_voiding_info(models)
        await self._validate_voiding_statements(voiding_info)

        # Collect data for bulk operations
        ids: list[str] = []
        statements_to_insert: list[dict] = []
        activities_to_upsert: list[dict] = []
        agents_to_upsert: list[dict] = []

        try:
            for model in models:
                raw_data: dict = model["raw_data"]
                id: str = model["id"]
                hash: str = model["hash"]
                timestamp: str = model["timestamp"]
                has_generated_id: bool = model["has_generated_id"]

                # Case 1: ID Conflict Check (Client provided ID)
                if not has_generated_id and id in existing_map_by_id:
                    existing_hash = existing_map_by_id[id]
                    if existing_hash != hash:
                        raise HTTPException(
                            status_code=status.HTTP_409_CONFLICT,
                            detail=f"Statement conflict: ID {id} exists with different content",
                        )
                    # Same ID, same content → Skip storage, return ID
                    ids.append(id)
                    continue

                # Case 2: Hash Conflict Check (Deduplication)
                # If we generated ID, but hash exists -> Use existing ID
                if has_generated_id and hash in existing_map_by_hash:
                    existing_id = existing_map_by_hash[hash]
                    ids.append(existing_id)
                    continue

                # Normalize version to full 3-part format (xAPI spec XAPI-00333)
                stmt_version = raw_data.get("version") or version
                if stmt_version == "2.0":
                    stmt_version = "2.0.0"

                # Build complete statement
                statement = {
                    **raw_data,
                    "id": id,
                    "timestamp": timestamp,
                    "stored": stored_time_string,
                    "version": stmt_version,
                }

                # Add authority if not provided in raw_data
                if "authority" not in raw_data and authority:
                    statement["authority"] = authority

                # Normalize contextActivities to arrays (xAPI spec requirement)
                statement = normalize_context_activities(statement)

                # Collect for bulk insert
                statements_to_insert.append({
                    "id": id,
                    "statement": statement,
                    "actor": raw_data["actor"],
                    "verb": raw_data["verb"],
                    "object": raw_data["object"],
                    "timestamp": datetime.fromisoformat(timestamp.replace("Z", "+00:00")),
                    "hash": hash,
                })

                # Collect activities and agents for bulk upsert
                obj = statement.get("object", {})
                if obj.get("objectType", "Activity") == "Activity" and obj.get("id"):
                    activities_to_upsert.append({
                        "id": obj["id"],
                        "definition": obj.get("definition")
                    })

                actor = statement.get("actor", {})
                if actor.get("objectType", "Agent") == "Agent":
                    agents_to_upsert.append(actor)

                ids.append(id)

            # Bulk insert statements
            if statements_to_insert:
                await self.repository.bulk_create(statements_to_insert)

            # Bulk upsert activities
            if activities_to_upsert and self.activity_repository:
                await self.activity_repository.bulk_upsert(activities_to_upsert)

            # Bulk upsert agents
            if agents_to_upsert and self.agent_repository:
                await self.agent_repository.bulk_upsert(agents_to_upsert)

            # Flush all statements to DB before voiding
            await self.repository.flush()

            # Void target statements
            if voiding_info["target_ids"]:
                logger.info(f"[VOID] Voiding statement detected!")
                logger.info(f"[VOID] Target IDs to void: {voiding_info['target_ids']}")
                logger.info(
                    f"[VOID] Voiding statement IDs: {voiding_info['voiding_statement_ids']}"
                )

                rows_updated = await self.repository.void_statements(
                    ids=voiding_info["target_ids"]
                )
                logger.info(f"[VOID] Rows updated: {rows_updated}")

            await self.repository.commit()
            logger.info(f"[STORE] Successfully committed {len(statements_to_insert)} statements")
        except HTTPException:
            await self.repository.rollback()
            raise
        except Exception as e:
            await self.repository.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(e),
            )

        return ids

    def _extract_voiding_info(self, models: list[dict]) -> dict:
        voiding_statement_ids: list[str] = []
        target_ids: list[str] = []

        for model in models:
            raw_data: dict = model["raw_data"]
            id: str = model["id"]

            verb = raw_data.get("verb", {})
            obj = raw_data.get("object", {})

            logger.info(
                f"[EXTRACT] Processing statement {id}, verb.id={verb.get('id')}"
            )

            if verb.get("id") == VOIDED_VERB_ID:
                logger.info(f"[EXTRACT] Found voiding statement! object={obj}")
                if obj.get("objectType") != "StatementRef":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Voiding statement must have object.objectType as StatementRef",
                    )

                voiding_statement_ids.append(id)
                target_ids.append(obj.get("id"))
                logger.info(f"[EXTRACT] Will void target: {obj.get('id')}")

        return {
            "voiding_statement_ids": voiding_statement_ids,
            "target_ids": target_ids,
        }

    async def _find_voiding_statement_for(self, voided_id: str):
        """Find the statement that voided the given statement ID."""
        from sqlalchemy import select, and_
        from app.models.generated import Statements

        # Find statement with verb "voided" that targets the given ID
        # Use limit(1) in case there are multiple voiding statements (shouldn't happen, but be safe)
        query = (
            select(Statements)
            .where(
                and_(
                    Statements.verb["id"].astext == VOIDED_VERB_ID,
                    Statements.object["id"].astext == voided_id,
                    Statements.voided == False,  # noqa: E712
                )
            )
            .order_by(Statements.stored.desc())
            .limit(1)
        )
        result = await self.repository.session.execute(query)
        return result.scalar_one_or_none()

    async def _validate_voiding_statements(self, voiding_info: dict) -> None:
        voiding_statement_ids = voiding_info["voiding_statement_ids"]
        target_ids = voiding_info["target_ids"]

        if not voiding_statement_ids:
            return

        # 1️⃣ same-batch self-void 방지 (이건 OK)
        for target_id in target_ids:
            if target_id in voiding_statement_ids:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot void a voiding statement within the same batch",
                )

        # 🔑 핵심 수정 포인트
        # 실제로 존재하는 statement만 가져온다
        existing_targets = await self.repository.find_by_ids(target_ids)
        existing_target_ids = {str(s.id) for s in existing_targets}

        if not existing_target_ids:
            logger.info(
                "[VALIDATE-VOID] No existing targets found in DB. Skipping further DB-side void checks."
            )
            return

        # 2️⃣ 무효화하려는 대상이 그 자체로 'Voiding Statement'인지 체크 (무효화의 무효화 방지)
        existing_voiding = await self.repository.check_is_voiding_statement(
            ids=list(existing_target_ids)
        )
        if existing_voiding:
            logger.warning(
                f"[VALIDATE-VOID] Failed: Target is a voiding statement. IDs: {existing_voiding}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot void a voiding statement: {existing_voiding}",
            )

        # 3️⃣ 대상이 이미 다른 문장에 의해 무효화되었는지 체크 (이미 무효화된 것을 또 무효화 불가)
        already_voided = await self.repository.check_is_already_voided(
            target_ids=list(existing_target_ids)
        )
        if already_voided:
            logger.warning(
                f"[VALIDATE-VOID] Failed: Target is already voided. IDs: {already_voided}"
            )
            return
            # raise HTTPException(
            #     status_code=status.HTTP_400_BAD_REQUEST,
            #     detail=f"Cannot void an already voided statement: {already_voided}"
            # )

        # 4️⃣ 현재 전송 중인 무효화 문장 자체가 DB에서 무효화 대상이 되었는지 체크
        voider_of_new = await self.repository.get_voiding_statements(
            target_ids=voiding_statement_ids
        )
        if voider_of_new:
            logger.warning(
                f"[VALIDATE-VOID] Failed: New voiding statements are targets of existing voiders. IDs: {voider_of_new}"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The voiding statement itself is being voided",
            )

        logger.info("[VALIDATE-VOID] All voiding validations passed.")

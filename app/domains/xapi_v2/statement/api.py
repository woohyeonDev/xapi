import copy
import json
import logging
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Query, Request, Response, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.exceptions import XAPIVersionMissing
from app.domains.xapi_v2.statement.repository import StatementRepository
from app.domains.xapi_v2.activity.repository import ActivityRepository
from app.domains.xapi_v2.agent.repository import AgentRepository
from app.domains.xapi_v2.attachment.repository import AttachmentRepository
from app.security import xapi_auth, xapi_version_required
from app.domains.xapi_v2.statement.service import StatementService
from app.domains.xapi_v2.statement.api_helper import (
    FILTER_PARAMS,
    VALID_PARAMS,
    VALID_VERSIONS,
    extract_authority_from_request,
    get_multipart_statements,
    parse_basic_auth,
    verify_basic_auth,
    build_multipart_response,
    validate_signed_statement_attachments,
)
from app.domains.xapi_v2.statement.service_helper import (
    parse_accept_language,
    process_statement_languages,
    convert_to_ids_format,
)
import datetime
from email.utils import format_datetime

router = APIRouter(prefix="/statements", tags=["statements"])

logger = logging.getLogger(__name__)


def get_statement_service(session: AsyncSession = Depends(get_db)) -> StatementService:
    repository = StatementRepository(session)
    activity_repository = ActivityRepository(session)
    agent_repository = AgentRepository(session)
    return StatementService(repository, activity_repository, agent_repository)


def get_attachment_repository(
    session: AsyncSession = Depends(get_db),
) -> AttachmentRepository:
    return AttachmentRepository(session)




@router.api_route(
    "",
    methods=["GET", "HEAD"],
    dependencies=[
        Depends(xapi_version_required),
        Depends(xapi_auth),
    ],
)
async def get_statement(
    request: Request,
    response: Response,
    statementId: str = Query(None, description="Statement UUID"),
    voidedStatementId: str = Query(None, description="Voided Statement UUID"),
    attachments: bool = Query(False, description="Include attachment content"),
    # Filter parameters
    agent: str = Query(None, description="Agent JSON to filter by"),
    verb: str = Query(None, description="Verb IRI to filter by"),
    activity: str = Query(None, description="Activity IRI to filter by"),
    registration: str = Query(None, description="Registration UUID to filter by"),
    related_activities: bool = Query(
        False, description="Include related activities in filter"
    ),
    related_agents: bool = Query(False, description="Include related agents in filter"),
    since: str = Query(None, description="Only statements stored after this time"),
    until: str = Query(
        None, description="Only statements stored at or before this time"
    ),
    limit: int = Query(0, description="Maximum number of statements to return"),
    ascending: bool = Query(False, description="Sort by stored time ascending"),
    # Pagination cursor
    cursor: str = Query(None, description="Pagination cursor from 'more' URL"),
    service: StatementService = Depends(get_statement_service),
    attachment_repository: AttachmentRepository = Depends(get_attachment_repository),
):
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    response.headers["X-Experience-API-Consistent-Through"] = timestamp

    # xAPI spec: reject unknown query parameters
    query_params = set(request.query_params.keys())
    unknown_params = query_params - VALID_PARAMS
    if unknown_params:
        return Response(
            content=json.dumps(
                {"detail": f"Unknown query parameter(s): {', '.join(unknown_params)}"}
            ),
            status_code=400,
            media_type="application/json",
            headers={"X-Experience-API-Consistent-Through": timestamp},
        )

    accept_language = request.headers.get("accept-language")
    format_param = request.query_params.get("format", "exact")
    preferred_langs = parse_accept_language(accept_language)
    if statementId or voidedStatementId:
        invalid_params = query_params & FILTER_PARAMS
        if invalid_params:
            return Response(
                content=json.dumps(
                    f"Cannot use {', '.join(invalid_params)} with statementId or voidedStatementId"
                ),
                status_code=400,
                media_type="application/json",
                headers={"X-Experience-API-Consistent-Through": timestamp},
            )
    if statementId and voidedStatementId:
        return Response(
            content=json.dumps(
                {"detail": "Cannot specify both statementId and voidedStatementId"}
            ),
            status_code=400,
            media_type="application/json",
            headers={"X-Experience-API-Consistent-Through": timestamp},
        )

    if not statementId and not voidedStatementId:
        # Parse agent JSON if provided
        agent_filter = None
        if agent:
            try:
                agent_filter = json.loads(agent)
            except json.JSONDecodeError:
                return Response(
                    content=json.dumps({"detail": "Invalid agent JSON"}),
                    status_code=400,
                    media_type="application/json",
                    headers={"X-Experience-API-Consistent-Through": timestamp},
                )

        # Return filtered statements
        statements = await service.get_statements(
            agent=agent_filter,
            verb=verb,
            activity=activity,
            registration=registration,
            related_activities=related_activities,
            related_agents=related_agents,
            since=since,
            until=until,
            limit=limit if limit > 0 else 0,
            ascending=ascending,
            cursor=cursor,
        )

        # Ensure statements is a dict with 'statements' key
        if not isinstance(statements, dict):
            statements = {"statements": []}

        if "statements" not in statements:
            statements["statements"] = []

        if preferred_langs and format_param == "canonical":
            statements["statements"] = [
                process_statement_languages(copy.deepcopy(stmt), preferred_langs)
                for stmt in statements["statements"]
                if stmt is not None
            ]

        if format_param == "ids":
            # format=ids: return only id and objectType for each statement
            results = []

            for s in statements.get("statements", []):
                if s is not None and isinstance(s, dict) and "id" in s:
                    # 1. objectType 판별 로직 수정
                    # object의 objectType이 정확히 "SubStatement"일 때만 SubStatement임
                    obj_orig = s.get("object", {})
                    # ⭐ [수정 포인트 1] 판별 로직을 거꾸로 뒤집어야 합니다.
                    # 오직 'SubStatement'인 경우만 'SubStatement'이고, 나머지는 전부 'Statement'입니다.
                    is_sub = (
                        isinstance(obj_orig, dict)
                        and obj_orig.get("objectType") == "SubStatement"
                    )
                    actual_type = "SubStatement" if is_sub else "Statement"
                    actor = s.get("actor", {})
                    verb = s.get("verb", {})

                    # 공통 식별 키 필터링 함수
                    id_keys = [
                        "id",
                        "mbox",
                        "account",
                        "openid",
                        "mbox_sha1sum",
                        "objectType",
                    ]

                    # object 구성 로직 (SubStatement일 경우 내부 식별자 포함)
                    if is_sub:
                        continue
                    else:
                        reduced_obj = {
                            k: v for k, v in obj_orig.items() if k in id_keys
                        }

                    reduced_statement = {
                        "id": s["id"],
                        "objectType": "SubStatement" if is_sub else "Statement",
                        "actor": {k: v for k, v in actor.items() if k in id_keys},
                        "verb": (
                            {"id": verb.get("id")} if isinstance(verb, dict) else verb
                        ),
                        "object": reduced_obj,
                    }
                    results.append(reduced_statement)
            result = {"statements": results}
            logger.info(f'xxx :{statements.get("more")}')
            # xAPI spec: only include "more" if there are more results
            if statements.get("more"):
                more_url = statements["more"]
                if "format=ids" not in more_url:
                    sep = "&" if "?" in more_url else "?"
                    result["more"] = f"{more_url}{sep}format=ids"
                else:
                    result["more"] = more_url
            return result

        # If attachments=true, return multipart/mixed with binary attachments
        if attachments:
            return await _build_multipart_statements_response(
                statements, attachment_repository, timestamp
            )
        return statements

    try:
        statement = await service.get_statement(
            statement_id=statementId, voided_statement_id=voidedStatementId
        )

        # Handle case where statement is None
        if statement is None:
            raise HTTPException(status_code=404, detail="Statement not found")

        # Set Last-Modified header from stored timestamp (xAPI Communication 2.1.3)
        if statement.get("stored"):
            try:
                stored_dt = datetime.datetime.fromisoformat(
                    statement["stored"].replace("Z", "+00:00")
                )
                response.headers["Last-Modified"] = format_datetime(stored_dt, usegmt=True)
            except (ValueError, TypeError):
                pass

        if preferred_langs and format_param == "canonical":
            statement = process_statement_languages(
                copy.deepcopy(statement), preferred_langs
            )

        if format_param == "ids":
            # 공통 식별 키 정의
            id_keys = ["id", "mbox", "account", "openid", "mbox_sha1sum", "objectType"]

            # 1. 기본 필드 추출
            s = statement  # 조회된 단일 문장
            obj_orig = s.get("object", {})
            is_sub = (
                isinstance(obj_orig, dict)
                and obj_orig.get("objectType") == "SubStatement"
            )

            # 2. Object 축약 (SubStatement 대응)
            if is_sub:
                reduced_obj = {
                    "objectType": "SubStatement",
                    "actor": {
                        k: v
                        for k, v in obj_orig.get("actor", {}).items()
                        if k in id_keys
                    },
                    "verb": (
                        {"id": obj_orig.get("verb", {}).get("id")}
                        if isinstance(obj_orig.get("verb"), dict)
                        else obj_orig.get("verb")
                    ),
                    "object": {
                        k: v
                        for k, v in obj_orig.get("object", {}).items()
                        if k in id_keys
                    },
                }
            else:
                reduced_obj = {k: v for k, v in obj_orig.items() if k in id_keys}
                # Activity인데 objectType이 없으면 추가 (안정성)
                if "id" in reduced_obj and "objectType" not in reduced_obj:
                    reduced_obj["objectType"] = "Activity"

            # 3. 최종 단일 객체 반환 (리스트로 감싸지 않음!)
            return {
                "id": s.get("id"),
                "objectType": "SubStatement" if is_sub else "Statement",
                "actor": {k: v for k, v in s.get("actor", {}).items() if k in id_keys},
                "verb": (
                    {"id": s.get("verb", {}).get("id")}
                    if isinstance(s.get("verb"), dict)
                    else s.get("verb")
                ),
                "object": reduced_obj,
            }

        # If attachments=true, return multipart/mixed with binary attachments
        if attachments:
            return await _build_multipart_statement_response(
                statement, attachment_repository, timestamp
            )
        return statement
    except HTTPException as e:
        return Response(
            content=json.dumps({"detail": e.detail}),
            status_code=e.status_code,
            media_type="application/json",
            headers={"X-Experience-API-Consistent-Through": timestamp},
        )


async def _build_multipart_statement_response(
    statement: dict, attachment_repository: AttachmentRepository, timestamp: str
) -> Response:
    """
    Build multipart/mixed response for a single statement.
    xAPI conformance requires multipart/mixed when attachments=true,
    even if there are no binary attachments to include.
    """
    # Collect sha2 hashes for attachments without fileUrl
    sha2_hashes = set()
    for att in statement.get("attachments", []):
        if "sha2" in att:
            sha2_hashes.add(att["sha2"])

    attachments_for_response = []
    if sha2_hashes:
        attachment_records = await attachment_repository.find_by_sha2_list(
            list(sha2_hashes)
        )
        attachments_for_response = [
            {
                "sha2": att.sha2,
                "content": att.content,
                "content_type": att.content_type,
            }
            for att in attachment_records
        ]

    # Always return multipart/mixed when attachments=true
    return build_multipart_response(statement, attachments_for_response, timestamp)


async def _build_multipart_statements_response(
    statements_result: dict, attachment_repository: AttachmentRepository, timestamp: str
) -> Response:
    """
    Build multipart/mixed response for statements with attachments.

    xAPI conformance requires multipart/mixed when attachments=true,
    even if there are no binary attachments to include.
    """
    statements = statements_result.get("statements", [])

    # Collect all sha2 hashes from statements that need binary content (no fileUrl)
    sha2_hashes = set()
    for stmt in statements:
        for att in stmt.get("attachments", []):
            # Only include attachments without fileUrl (those need binary content)
            if "sha2" in att:
                sha2_hashes.add(att["sha2"])

    attachments_for_response = []
    if sha2_hashes:
        # Fetch binary attachments from database
        attachment_records = await attachment_repository.find_by_sha2_list(
            list(sha2_hashes)
        )
        attachments_for_response = [
            {
                "sha2": att.sha2,
                "content": att.content,
                "content_type": att.content_type,
            }
            for att in attachment_records
        ]

    # Always return multipart/mixed when attachments=true
    return build_multipart_response(
        statements_result, attachments_for_response, timestamp
    )




@router.post(
    "",
)
async def post_statements(
    request: Request,
    response: Response,
    method: str = Query(
        None, description="Alternate request syntax method (GET or PUT)"
    ),
    statementId: str = Query(None, description="Statement UUID (for alternate PUT)"),
    voidedStatementId: str = Query(
        None, description="Voided Statement UUID (for alternate GET)"
    ),
    service: StatementService = Depends(get_statement_service),
    attachment_repository: AttachmentRepository = Depends(get_attachment_repository),
    db: AsyncSession = Depends(get_db),
):
    content_type = request.headers.get("content-type", "")
    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # Handle alternate request syntax (xAPI spec allows POST to act as GET/PUT)
    if method:
        method_upper = method.upper()

        if method_upper == "GET":
            # POST acting as GET - parse form body for query params
            response.headers["X-Experience-API-Consistent-Through"] = timestamp

            # Parse form data for additional query params
            form_statement_id = statementId
            form_voided_statement_id = voidedStatementId

            if "application/x-www-form-urlencoded" in content_type:
                body = await request.body()
                form_data = parse_qs(body.decode("utf-8"))
                version = (
                    request.headers.get("X-Experience-API-Version")
                    or form_data.get("X-Experience-API-Version", [None])[0]
                )

                if not version:
                    raise XAPIVersionMissing()
                if version not in VALID_VERSIONS:
                    raise XAPIVersionMissing()

                auth = (
                    request.headers.get("Authorization")
                    or form_data.get("Authorization", [None])[0]
                )
                if not auth:
                    raise HTTPException(
                        status_code=401,
                        headers={"WWW-Authenticate": 'Basic realm="LRS"'},
                    )
                username, password = parse_basic_auth(auth)
                await verify_basic_auth(username, password, db)

                # xAPI spec: Reject if parameter appears both in query string and form body
                if statementId and "statementId" in form_data:
                    raise HTTPException(
                        status_code=400,
                        detail="statementId cannot appear in both query string and form body",
                    )
                if voidedStatementId and "voidedStatementId" in form_data:
                    raise HTTPException(
                        status_code=400,
                        detail="voidedStatementId cannot appear in both query string and form body",
                    )

                if "statementId" in form_data:
                    form_statement_id = form_data["statementId"][0]
                if "voidedStatementId" in form_data:
                    form_voided_statement_id = form_data["voidedStatementId"][0]

            if form_statement_id and form_voided_statement_id:
                return Response(
                    content=json.dumps(
                        {
                            "detail": "Cannot specify both statementId and voidedStatementId"
                        }
                    ),
                    status_code=400,
                    media_type="application/json",
                    headers={"X-Experience-API-Consistent-Through": timestamp},
                )

            if not form_statement_id and not form_voided_statement_id:
                result = await service.get_statements()
                return result

            try:
                result = await service.get_statement(
                    statement_id=form_statement_id,
                    voided_statement_id=form_voided_statement_id,
                )
                # Set Last-Modified header from stored timestamp
                headers = {"X-Experience-API-Consistent-Through": timestamp}
                if result and result.get("stored"):
                    try:
                        stored_dt = datetime.datetime.fromisoformat(
                            result["stored"].replace("Z", "+00:00")
                        )
                        headers["Last-Modified"] = format_datetime(stored_dt, usegmt=True)
                    except (ValueError, TypeError):
                        pass
                return Response(
                    content=json.dumps(result),
                    status_code=200,
                    media_type="application/json",
                    headers=headers,
                )
            except HTTPException as e:
                return Response(
                    content=json.dumps({"detail": e.detail}),
                    status_code=e.status_code,
                    media_type="application/json",
                    headers={"X-Experience-API-Consistent-Through": timestamp},
                )

        elif method_upper == "PUT":
            # POST acting as PUT - parse form body for statementId and content
            if "application/x-www-form-urlencoded" not in content_type:
                raise HTTPException(
                    status_code=400,
                    detail="Alternate PUT syntax requires application/x-www-form-urlencoded content type",
                )

            body = await request.body()
            form_data = parse_qs(body.decode("utf-8"))
            version = (
                request.headers.get("X-Experience-API-Version")
                or form_data.get("X-Experience-API-Version", [None])[0]
            )

            if not version:
                raise XAPIVersionMissing()
            if version not in VALID_VERSIONS:
                raise XAPIVersionMissing()

            auth = (
                request.headers.get("Authorization")
                or form_data.get("Authorization", [None])[0]
            )
            if not auth:
                raise HTTPException(
                    status_code=401, headers={"WWW-Authenticate": 'Basic realm="LRS"'}
                )
            username, password = parse_basic_auth(auth)
            await verify_basic_auth(username, password, db)

            # xAPI spec: Reject if parameter appears both in query string and form body
            if statementId and "statementId" in form_data:
                raise HTTPException(
                    status_code=400,
                    detail="statementId cannot appear in both query string and form body",
                )

            # xAPI spec: Form parameters like X-Experience-API-Version are treated as headers
            # Validate X-Experience-API-Version if present in form
            if "X-Experience-API-Version" in form_data:
                form_version = form_data["X-Experience-API-Version"][0]                
                if form_version not in VALID_VERSIONS:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid X-Experience-API-Version: {form_version}",
                    )

            form_statement_id = statementId
            if "statementId" in form_data:
                form_statement_id = form_data["statementId"][0]

            if not form_statement_id:
                raise HTTPException(
                    status_code=400, detail="statementId is required for PUT"
                )

            if "content" not in form_data:
                raise HTTPException(
                    status_code=400,
                    detail="content is required for alternate PUT syntax",
                )

            try:
                statement_body = json.loads(form_data["content"][0])
            except json.JSONDecodeError as e:
                raise HTTPException(
                    status_code=400, detail=f"Invalid JSON in content: {str(e)}"
                )

            statement_body["id"] = form_statement_id
            authority = extract_authority_from_request(request)
            await service.store_statements(statement_body, authority=authority, version=version)

            return Response(
                status_code=204,
                headers={"X-Experience-API-Consistent-Through": timestamp},
            )

    # Normal POST - store statements
    try:
        version = request.headers.get("X-Experience-API-Version")

        if not version:
            raise XAPIVersionMissing()
        if version not in VALID_VERSIONS:
            raise XAPIVersionMissing()

        auth = request.headers.get("Authorization")

        if not auth:
            raise HTTPException(
                status_code=401, headers={"WWW-Authenticate": 'Basic realm="LRS"'}
            )
        username, password = parse_basic_auth(auth)
        await verify_basic_auth(username, password, db)
        # xAPI spec: multipart/form-data is not allowed, only multipart/mixed
        if "multipart/form-data" in content_type:
            raise HTTPException(
                status_code=400,
                detail="multipart/form-data is not allowed. Use multipart/mixed for attachments.",
            )

        if "multipart/mixed" in content_type:
            # Handle signed statements with attachments
            result = await get_multipart_statements(request)
            body = result["body"]
            attachments = result["attachments"]

            # Validate signed statement attachments (content type and JWS structure)
            validate_signed_statement_attachments(body, attachments)

            # Store binary attachments in the database
            for att in attachments:
                await attachment_repository.create(
                    sha2=att["hash"],
                    content=att["content"],
                    content_type=att["contentType"] or "application/octet-stream",
                    length=len(att["content"]),
                )
            await attachment_repository.flush()
        else:
            body = await request.json()
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid JSON in request body: {str(e)}"
        )

    # Extract authority from Authorization header
    authority = extract_authority_from_request(request)
    # Note: Attachments are flushed above, and store_statements will commit
    # both attachments and statements in the same transaction (shared session)
    ids = await service.store_statements(body, authority=authority, version=version)

    response.headers["X-Experience-API-Consistent-Through"] = timestamp
    return ids


@router.put(
    "",
    dependencies=[
        Depends(xapi_version_required),
        Depends(xapi_auth),
    ],
)
async def put_statement(
    request: Request,
    response: Response,
    statementId: str = Query(..., description="Statement UUID"),
    service: StatementService = Depends(get_statement_service),
):
    """
    PUT a single statement with a specified ID.
    xAPI spec: Returns 204 No Content on success.
    """
    try:
        body = await request.json()
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=400, detail=f"Invalid JSON in request body: {str(e)}"
        )

    # Set the ID from query parameter
    body["id"] = statementId

    authority = extract_authority_from_request(request)
    version = request.headers.get("X-Experience-API-Version", "1.0.3")
    await service.store_statements(body, authority=authority, version=version)

    timestamp = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return Response(
        status_code=204, headers={"X-Experience-API-Consistent-Through": timestamp}
    )



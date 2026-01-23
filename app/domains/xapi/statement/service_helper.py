"""Helper functions for Statement Service."""


def normalize_context_activities(statement: dict) -> dict:
    """
    xAPI spec: LRS must return contextActivities values as arrays.
    Convert single Activity objects to arrays.
    Also handles SubStatement's context.
    """

    def normalize_ca(context: dict) -> None:
        if not context or "contextActivities" not in context:
            return
        ca = context["contextActivities"]
        for key in ["parent", "grouping", "category", "other"]:
            if key in ca and ca[key] is not None:
                if not isinstance(ca[key], list):
                    ca[key] = [ca[key]]

    # Normalize top-level context
    if "context" in statement:
        normalize_ca(statement["context"])

    # Normalize SubStatement's context
    if "object" in statement:
        obj = statement["object"]
        if isinstance(obj, dict) and obj.get("objectType") == "SubStatement":
            if "context" in obj:
                normalize_ca(obj["context"])

    return statement


# ============================================================
# Hash Calculation & Logic
# ============================================================
import hashlib
import json

def calculate_statement_hash(statement_data: dict) -> str:
    """
    Calculate SHA256 hash of the statement.
    Logic matches the TypeScript `calculateStatementHash` function:
    1. Filter for specific fields: actor, verb, object, result, context, attachments
    2. Normalize object (recursive key sorting) -> handled by json.dumps sort_keys=True
    3. Hash the canonical JSON string using SHA256
    """
    hash_target = {}
    fields = ["actor", "verb", "object", "result", "context", "attachments"]

    for field in fields:
        if field in statement_data:
            hash_target[field] = statement_data[field]

    # separators=(',', ':') removes whitespace to match JSON.stringify behavior
    # sort_keys=True ensures keys are sorted recursively
    canonical = json.dumps(hash_target, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# ============================================================
# Language Map Processing
# ============================================================

def parse_accept_language(header: str | None) -> list[str]:
    """헤더를 분석하여 우선순위 순으로 정렬된 리스트 반환. 없으면 빈 리스트 반환."""
    if not header or header.strip() == "" or header == "*":
        return []

    langs = []
    try:
        for part in header.split(","):
            items = part.strip().split(";")
            lang = items[0].strip()
            if not lang:
                continue

            q = 1.0
            for item in items[1:]:
                if item.strip().startswith("q="):
                    try:
                        q = float(item.strip()[2:])
                    except (ValueError, IndexError):
                        q = 0.0
            langs.append((lang, q))

        # q 값 기준 내림차순 정렬
        return [l for l, _ in sorted(langs, key=lambda x: x[1], reverse=True)]
    except Exception:
        return []


def get_best_match(lang_map: dict, preferred_langs: list[str]) -> dict:
    """Language Map에서 최적의 언어 1개 선택. preferred_langs는 반드시 list여야 함."""
    if not lang_map:
        return {}

    # preferred_langs가 None인 경우를 대비한 방어 코드
    search_list = preferred_langs if preferred_langs is not None else []

    # 1. 선호 언어 매칭 (Exact -> Prefix)
    for lang in search_list:
        if lang in lang_map:
            return {lang: lang_map[lang]}

        primary = lang.split("-")[0]
        for k in lang_map:
            if k == primary or k.startswith(primary + "-"):
                return {k: lang_map[k]}

    # 2. 매칭 실패 시 Fallback (xAPI 정석)
    if "en-US" in lang_map:
        return {"en-US": lang_map["en-US"]}

    # 3. 최후의 수단: 데이터 중 첫 번째 항목
    first_key = next(iter(lang_map))
    return {first_key: lang_map[first_key]}


def process_statement_languages(statement: dict, preferred_langs: list[str]) -> dict:
    """Statement 내부의 모든 Language Map 필드를 변환"""
    # 1. Verb display
    if "verb" in statement and "display" in statement["verb"]:
        statement["verb"]["display"] = get_best_match(
            statement["verb"]["display"], preferred_langs
        )

    # 2. Object definition
    obj = statement.get("object", {})
    if "definition" in obj:
        for field in ["name", "description"]:
            if field in obj["definition"]:
                obj["definition"][field] = get_best_match(
                    obj["definition"][field], preferred_langs
                )

    # 3. Context Activities
    ctx_activities = statement.get("context", {}).get("contextActivities", {})
    for category in ["parent", "grouping", "category", "other"]:
        activities = ctx_activities.get(category, [])
        for act in activities:
            if "definition" in act:
                for field in ["name", "description"]:
                    if field in act["definition"]:
                        act["definition"][field] = get_best_match(
                            act["definition"][field], preferred_langs
                        )

    # 4. SubStatement 처리 (재귀 호출)
    if obj.get("objectType") == "SubStatement":
        process_statement_languages(obj, preferred_langs)

    return statement


# ============================================================
# Logic Utilities (IDs, Extraction)
# ============================================================

def _extract_agent_ifi(agent: dict) -> dict:
    """Extract only the IFI (Inverse Functional Identifier) from an Agent/Group."""
    result = {}

    # IFI fields - only one should be present
    if "mbox" in agent:
        result["mbox"] = agent["mbox"]
    elif "mbox_sha1sum" in agent:
        result["mbox_sha1sum"] = agent["mbox_sha1sum"]
    elif "openid" in agent:
        result["openid"] = agent["openid"]
    elif "account" in agent:
        result["account"] = agent["account"]

    # Keep objectType if it's a Group (required for identified groups)
    if agent.get("objectType") == "Group":
        result["objectType"] = "Group"
        # For anonymous groups, keep member with IFIs only
        if "member" in agent and not any(
            k in result for k in ["mbox", "mbox_sha1sum", "openid", "account"]
        ):
            result["member"] = [_extract_agent_ifi(m) for m in agent["member"]]

    return result


def _convert_object_to_ids(obj: dict) -> dict:
    """Convert object to ids format based on objectType."""
    obj_type = obj.get("objectType", "Activity")

    if obj_type == "Activity":
        return {"id": obj.get("id"), "objectType": "Activity"}
    elif obj_type in ["Agent", "Group"]:
        return _extract_agent_ifi(obj)
    elif obj_type == "StatementRef":
        return {"id": obj.get("id"), "objectType": "StatementRef"}
    elif obj_type == "SubStatement":
        return _convert_substatement_to_ids(obj)

    return obj


def _convert_substatement_to_ids(substatement: dict) -> dict:
    """Convert SubStatement to ids format."""
    result = {"objectType": "SubStatement"}

    # Actor - IFI only
    if "actor" in substatement:
        result["actor"] = _extract_agent_ifi(substatement["actor"])

    # Verb - id only
    if "verb" in substatement:
        result["verb"] = {"id": substatement["verb"].get("id")}

    # Object - depends on type
    if "object" in substatement:
        result["object"] = _convert_object_to_ids(substatement["object"])

    # Keep result, context, timestamp, attachments if present
    for key in ["result", "timestamp", "attachments"]:
        if key in substatement:
            result[key] = substatement[key]

    # Context - process instructor and team
    if "context" in substatement:
        result["context"] = _convert_context_to_ids(substatement["context"])

    return result


def _convert_context_to_ids(context: dict) -> dict:
    """Convert context to ids format."""
    result = {}

    for key, value in context.items():
        if key == "instructor" and value:
            result["instructor"] = _extract_agent_ifi(value)
        elif key == "team" and value:
            result["team"] = _extract_agent_ifi(value)
        elif key == "contextActivities" and value:
            # Context activities - convert each activity to id only
            ca_result = {}
            for ca_type in ["parent", "grouping", "category", "other"]:
                if ca_type in value and value[ca_type]:
                    activities = (
                        value[ca_type]
                        if isinstance(value[ca_type], list)
                        else [value[ca_type]]
                    )
                    ca_result[ca_type] = [
                        {"id": a.get("id"), "objectType": "Activity"}
                        for a in activities
                    ]
            if ca_result:
                result["contextActivities"] = ca_result
        else:
            result[key] = value

    return result


def convert_to_ids_format(statement: dict) -> dict:
    """
    Convert a statement to 'ids' format as per xAPI spec.
    - Actor: IFI only
    - Verb: id only
    - Object: id and objectType only (for Activity), IFI (for Agent/Group), recursively for SubStatement
    - Authority: IFI only
    - Context instructor/team: IFI only
    """
    result = {}

    # Keep id, stored, timestamp, version
    for key in ["id", "stored", "timestamp", "version"]:
        if key in statement:
            result[key] = statement[key]

    # Actor - IFI only
    if "actor" in statement:
        result["actor"] = _extract_agent_ifi(statement["actor"])

    # Verb - id only
    if "verb" in statement:
        result["verb"] = {"id": statement["verb"].get("id")}

    # Object - depends on objectType
    if "object" in statement:
        result["object"] = _convert_object_to_ids(statement["object"])

    # Result - keep as is
    if "result" in statement:
        result["result"] = statement["result"]

    # Context - process instructor and team
    if "context" in statement:
        result["context"] = _convert_context_to_ids(statement["context"])

    # Authority - IFI only
    if "authority" in statement:
        result["authority"] = _extract_agent_ifi(statement["authority"])

    # Attachments - keep as is
    if "attachments" in statement:
        result["attachments"] = statement["attachments"]

    return result

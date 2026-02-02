import re
from typing import Literal, Annotated, Union, Any, Dict, List, Optional
from urllib.parse import urlparse

from fastapi import HTTPException, status
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
    ValidationError,
)

# ============================================================
# 정규식 패턴 및 타입 정의
# ============================================================

# UUID 정규식
UUID_REGEX = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
# mailto IRI 정규식
MAILTO_REGEX = re.compile(r"^mailto:.+@.+$")
# SHA1 정규식 (40 hex chars)
SHA1_REGEX = re.compile(r"^[0-9a-fA-F]{40}$")
# SHA2 정규식 (Base64)
SHA2_REGEX = re.compile(r"^[A-Za-z0-9+/]+=*$")
# ISO 8601 duration 정규식 - weeks(W) cannot be combined with other date components (Y, M, D)
# Either: P[weeks]W or P[years]Y[months]M[days]D[time]
DURATION_REGEX = re.compile(
    r"^P(?:(\d+W)|(?:(\d+Y)?(\d+M)?(\d+D)?))?(T(\d+H)?(\d+M)?(\d+(\.\d+)?S)?)?$"
)
# ISO 8601 timestamp 정규식
TIMESTAMP_REGEX = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$"
)
# RFC 5646 언어 태그 정규식
LANGUAGE_TAG_REGEX = re.compile(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$")
# xAPI 버전 정규식 (1.0.x and 2.x)
VERSION_REGEX = re.compile(r"^(1\.0(\.\d+)?|2\.0(\.\d+)?)$")

# Custom Types with Regex
UUIDStr = Annotated[str, StringConstraints(pattern=UUID_REGEX.pattern)]
MailtoStr = Annotated[str, StringConstraints(pattern=MAILTO_REGEX.pattern)]
SHA1Str = Annotated[str, StringConstraints(pattern=SHA1_REGEX.pattern)]
SHA2Str = Annotated[str, StringConstraints(pattern=SHA2_REGEX.pattern)]
DurationStr = Annotated[str, StringConstraints(pattern=DURATION_REGEX.pattern)]
TimestampStr = Annotated[str, StringConstraints(pattern=TIMESTAMP_REGEX.pattern)]
LanguageTagStr = Annotated[str, StringConstraints(pattern=LANGUAGE_TAG_REGEX.pattern)]
VersionStr = Annotated[str, StringConstraints(pattern=VERSION_REGEX.pattern)]


# 기본 설정: Strict 모드 활성화 (자동 형변환 방지), Extra fields 금지
STRICT_CONFIG = ConfigDict(strict=True, extra="forbid")


# Common Validators
def validate_iri(v: str) -> str:
    if not v:
        raise ValueError("IRI cannot be empty")
    parsed = urlparse(v)
    if not parsed.scheme:
        raise ValueError("Invalid IRI: must have a scheme")
    return v


def validate_language_map(v: Dict[str, str]) -> Dict[str, str]:
    if not v:
        raise ValueError("Language map cannot be empty")
    for key, val in v.items():
        if not LANGUAGE_TAG_REGEX.match(key):
            raise ValueError(f"Invalid language tag in map key: {key}")
    return v


def check_not_none(v: Any) -> Any:
    if v is None:
        raise ValueError("Field cannot be null if provided")
    return v


def validate_timestamp(v: str) -> str:
    """Validate timestamp and reject -00:00 offset which is invalid per ISO 8601."""
    if v and v.endswith("-00:00"):
        raise ValueError("Timestamp with -00:00 offset is not allowed")
    return v


# ============================================================
# Pydantic Models
# ============================================================


class Account(BaseModel):
    model_config = STRICT_CONFIG

    homePage: str
    name: str

    @field_validator("homePage")
    @classmethod
    def check_homepage_iri(cls, v: str) -> str:
        return validate_iri(v)


class Agent(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["Agent"] = "Agent"
    name: Optional[str] = None
    mbox: Optional[MailtoStr] = None
    mbox_sha1sum: Optional[SHA1Str] = None
    openid: Optional[str] = None
    account: Optional[Account] = None

    @field_validator("name", "mbox", "mbox_sha1sum", "openid", "account")
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("openid")
    @classmethod
    def check_openid_iri(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_iri(v)
        return v

    @model_validator(mode="after")
    def check_ifi(self) -> "Agent":
        ifi_fields = [self.mbox, self.mbox_sha1sum, self.openid, self.account]
        # count truthy values
        count = sum(1 for f in ifi_fields if f is not None)
        if count != 1:
            raise ValueError(
                "Agent must have exactly one IFI (mbox, mbox_sha1sum, openid, or account)"
            )
        return self


class Group(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["Group"] = "Group"
    name: Optional[str] = None
    mbox: Optional[MailtoStr] = None
    mbox_sha1sum: Optional[SHA1Str] = None
    openid: Optional[str] = None
    account: Optional[Account] = None
    member: Optional[List[Agent]] = None

    @field_validator("name", "mbox", "mbox_sha1sum", "openid", "account", "member")
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("openid")
    @classmethod
    def check_openid_iri(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_iri(v)
        return v

    @field_validator("member")
    @classmethod
    def check_member_not_empty(cls, v: Optional[List[Agent]]) -> Optional[List[Agent]]:
        if v is not None and len(v) == 0:
            raise ValueError("Group member list cannot be empty")
        return v

    @model_validator(mode="after")
    def check_group_constraints(self) -> "Group":
        ifi_fields = [self.mbox, self.mbox_sha1sum, self.openid, self.account]
        ifi_count = sum(1 for f in ifi_fields if f is not None)

        if ifi_count > 1:
            raise ValueError("Group cannot have more than one IFI")

        if ifi_count == 0 and not self.member:
            raise ValueError("Group must have an IFI or member property")

        return self


# Actor can be Agent or Group
# Remove discriminator to allow default "Agent" when objectType is missing
Actor = Union[Agent, Group]


class Verb(BaseModel):
    model_config = STRICT_CONFIG

    id: str
    display: Optional[Dict[str, str]] = None

    @field_validator("display")
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("id")
    @classmethod
    def check_id_iri(cls, v: str) -> str:
        return validate_iri(v)

    @field_validator("display")
    @classmethod
    def check_display_map(cls, v: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if v is not None:
            return validate_language_map(v)
        return v


class InteractionComponent(BaseModel):
    model_config = STRICT_CONFIG

    id: str
    description: Optional[Dict[str, str]] = None

    @field_validator("description")
    @classmethod
    def check_desc_map(cls, v: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if v is not None:
            return validate_language_map(v)
        return v


InteractionType = Literal[
    "true-false",
    "choice",
    "fill-in",
    "long-fill-in",
    "matching",
    "performance",
    "sequencing",
    "likert",
    "numeric",
    "other",
]


class ActivityDefinition(BaseModel):
    model_config = STRICT_CONFIG

    name: Optional[Dict[str, str]] = None
    description: Optional[Dict[str, str]] = None
    type: Optional[str] = None
    moreInfo: Optional[str] = None
    interactionType: Optional[InteractionType] = None
    correctResponsesPattern: Optional[List[str]] = None
    choices: Optional[List[InteractionComponent]] = None
    scale: Optional[List[InteractionComponent]] = None
    source: Optional[List[InteractionComponent]] = None
    target: Optional[List[InteractionComponent]] = None
    steps: Optional[List[InteractionComponent]] = None
    # TODO: 원복 시 Optional[Dict[str, Any]]로 변경
    extensions: Optional[Any] = None

    @field_validator(
        "name",
        "description",
        "type",
        "moreInfo",
        "interactionType",
        "correctResponsesPattern",
        "choices",
        "scale",
        "source",
        "target",
        "steps",
        "extensions",
    )
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("name", "description")
    @classmethod
    def check_lang_maps(cls, v: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if v is not None:
            return validate_language_map(v)
        return v

    @field_validator("type")
    @classmethod
    def check_type_iri(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_iri(v)
        return v

    @field_validator("moreInfo")
    @classmethod
    def check_moreinfo_iri(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_iri(v)
        return v

    # TODO: 원복 시 타입 힌트를 Optional[Dict[str, Any]]로 변경
    @field_validator("extensions")
    @classmethod
    def check_extensions(cls, v: Any) -> Any:
        # 딕셔너리인 경우에만 IRI 키 검증
        if v is not None and isinstance(v, dict):
            for key in v.keys():
                validate_iri(key)
        return v

    @model_validator(mode="after")
    def check_interaction_dependencies(self) -> "ActivityDefinition":
        # Properties that require interactionType to be present
        interaction_props = [
            "correctResponsesPattern",
            "choices",
            "scale",
            "source",
            "target",
            "steps",
        ]

        # Check if any interaction property is set
        has_interaction_props = any(
            getattr(self, prop) is not None for prop in interaction_props
        )

        if has_interaction_props and self.interactionType is None:
            raise ValueError(
                "interactionType must be provided when using interaction properties"
            )

        return self


class Activity(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["Activity"] = "Activity"
    id: str
    definition: Optional[ActivityDefinition] = None

    @field_validator("id")
    @classmethod
    def check_id_iri(cls, v: str) -> str:
        return validate_iri(v)


class StatementRef(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["StatementRef"] = "StatementRef"
    id: UUIDStr


class Score(BaseModel):
    model_config = STRICT_CONFIG

    scaled: Optional[float] = None
    raw: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None

    @field_validator("scaled")
    @classmethod
    def check_scaled(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and not (-1 <= v <= 1):
            raise ValueError("Score scaled must be between -1 and 1")
        return v

    @model_validator(mode="after")
    def check_score_logic(self) -> "Score":
        if self.min is not None and self.max is not None:
            if self.min >= self.max:
                raise ValueError("Score min must be less than max")

        if self.raw is not None:
            if self.min is not None and self.raw < self.min:
                raise ValueError("Score raw must be >= min")
            if self.max is not None and self.raw > self.max:
                raise ValueError("Score raw must be <= max")
        return self


class Result(BaseModel):
    model_config = STRICT_CONFIG

    score: Optional[Score] = None
    success: Optional[bool] = None
    completion: Optional[bool] = None
    response: Optional[str] = None
    duration: Optional[DurationStr] = None
    # TODO: 원복 시 Optional[Dict[str, Any]]로 변경
    extensions: Optional[Any] = None

    @field_validator(
        "score", "success", "completion", "response", "duration", "extensions"
    )
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    # TODO: 원복 시 타입 힌트를 Optional[Dict[str, Any]]로 변경
    @field_validator("extensions")
    @classmethod
    def check_extensions(cls, v: Any) -> Any:
        if v is not None and isinstance(v, dict):
            for key in v.keys():
                validate_iri(key)
        return v


class Attachment(BaseModel):
    model_config = STRICT_CONFIG

    usageType: str
    display: Dict[str, str]
    description: Optional[Dict[str, str]] = None
    contentType: str
    length: int
    sha2: SHA2Str
    fileUrl: Optional[str] = None

    @field_validator("usageType")
    @classmethod
    def check_usagetype_iri(cls, v: str) -> str:
        return validate_iri(v)

    @field_validator("display", "description")
    @classmethod
    def check_lang_maps(cls, v: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if v is not None:
            return validate_language_map(v)
        return v

    @field_validator("fileUrl")
    @classmethod
    def check_fileurl_iri(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return validate_iri(v)
        return v


class ContextActivities(BaseModel):
    model_config = STRICT_CONFIG

    parent: Optional[Union[Activity, List[Activity]]] = None
    grouping: Optional[Union[Activity, List[Activity]]] = None
    category: Optional[Union[Activity, List[Activity]]] = None
    other: Optional[Union[Activity, List[Activity]]] = None


# xAPI 2.0: contextAgent object
class ContextAgent(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["contextAgent"] = "contextAgent"
    agent: Agent
    relevantTypes: Optional[List[str]] = None

    @field_validator("relevantTypes")
    @classmethod
    def check_relevant_types(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            if len(v) == 0:
                raise ValueError("relevantTypes must contain at least one element if present")
            for iri in v:
                validate_iri(iri)
        return v


# xAPI 2.0: contextGroup object
class ContextGroup(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["contextGroup"] = "contextGroup"
    group: Group
    relevantTypes: Optional[List[str]] = None

    @field_validator("relevantTypes")
    @classmethod
    def check_relevant_types(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is not None:
            if len(v) == 0:
                raise ValueError("relevantTypes must contain at least one element if present")
            for iri in v:
                validate_iri(iri)
        return v


class Context(BaseModel):
    model_config = STRICT_CONFIG

    registration: Optional[UUIDStr] = None
    instructor: Optional[Actor] = None
    team: Optional[Group] = None
    contextActivities: Optional[ContextActivities] = None
    # xAPI 2.0 new fields
    contextAgents: Optional[List[ContextAgent]] = None
    contextGroups: Optional[List[ContextGroup]] = None
    revision: Optional[str] = None
    platform: Optional[str] = None
    language: Optional[LanguageTagStr] = None
    statement: Optional[StatementRef] = None
    # TODO: 원복 시 Optional[Dict[str, Any]]로 변경
    extensions: Optional[Any] = None

    @field_validator(
        "registration",
        "instructor",
        "team",
        "contextActivities",
        "contextAgents",
        "contextGroups",
        "revision",
        "platform",
        "language",
        "statement",
        "extensions",
    )
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    # TODO: 원복 시 타입 힌트를 Optional[Dict[str, Any]]로 변경
    @field_validator("extensions")
    @classmethod
    def check_extensions(cls, v: Any) -> Any:
        if v is not None and isinstance(v, dict):
            for key in v.keys():
                validate_iri(key)
        return v


class SubStatement(BaseModel):
    model_config = STRICT_CONFIG

    objectType: Literal["SubStatement"] = "SubStatement"
    actor: Actor
    verb: Verb
    object: Annotated[
        Union[Activity, Agent, Group, StatementRef], Field(discriminator="objectType")
    ]
    result: Optional[Result] = None
    context: Optional[Context] = None
    timestamp: Optional[TimestampStr] = None
    attachments: Optional[List[Attachment]] = None

    @model_validator(mode="before")
    @classmethod
    def set_default_object_type(cls, data: Any) -> Any:
        """xAPI spec: if objectType is not specified, it defaults to Activity"""
        if isinstance(data, dict) and "object" in data:
            obj = data["object"]
            if isinstance(obj, dict) and "objectType" not in obj:
                obj["objectType"] = "Activity"
        return data

    @field_validator("result", "context", "attachments")
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("timestamp")
    @classmethod
    def check_timestamp(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            check_not_none(v)
            validate_timestamp(v)
        return v

    @model_validator(mode="after")
    def check_context_revision_platform(self) -> "SubStatement":
        """xAPI spec: revision and platform must only be used if object is an Activity"""
        if self.context is not None:
            obj_type = getattr(self.object, "objectType", "Activity")
            if obj_type != "Activity":
                if self.context.revision is not None:
                    raise ValueError(
                        "context.revision must only be used when object is an Activity"
                    )
                if self.context.platform is not None:
                    raise ValueError(
                        "context.platform must only be used when object is an Activity"
                    )
        return self

    # Forbidden fields are handled by not defining them.
    # Extra fields are forbidden by STRICT_CONFIG.


# StatementObject defined after SubStatement to avoid forward ref issues in discriminated union
StatementObject = Annotated[
    Union[Activity, Agent, Group, StatementRef, SubStatement],
    Field(discriminator="objectType"),
]


class AuthorityGroup(Group):
    @model_validator(mode="after")
    def check_oauth_authority_group(self) -> "AuthorityGroup":
        # OAuth consumer authority is an Anonymous Group with exactly 2 members
        # Anonymous Group = no IFI (mbox, mbox_sha1sum, openid, account)
        ifi_fields = [self.mbox, self.mbox_sha1sum, self.openid, self.account]
        has_ifi = any(f is not None for f in ifi_fields)

        if has_ifi:
            raise ValueError(
                "Authority Group must be an Anonymous Group (no IFI allowed)"
            )

        if self.member is None or len(self.member) != 2:
            raise ValueError("Authority OAuth Group must have exactly 2 members")
        return self


Authority = Annotated[Union[Agent, AuthorityGroup], Field(discriminator="objectType")]


class Statement(BaseModel):
    model_config = STRICT_CONFIG

    id: Optional[UUIDStr] = None
    actor: Actor
    verb: Verb
    object: StatementObject
    result: Optional[Result] = None
    context: Optional[Context] = None
    timestamp: Optional[TimestampStr] = None
    stored: Optional[TimestampStr] = None
    authority: Optional[Authority] = None
    version: Optional[VersionStr] = None
    attachments: Optional[List[Attachment]] = None

    @model_validator(mode="before")
    @classmethod
    def set_default_object_type(cls, data: Any) -> Any:
        """xAPI spec: if objectType is not specified, it defaults to Activity"""
        if isinstance(data, dict) and "object" in data:
            obj = data["object"]
            if isinstance(obj, dict) and "objectType" not in obj:
                # Default to Activity if objectType is missing
                obj["objectType"] = "Activity"
        return data

    @field_validator("stored")
    @classmethod
    def check_stored_is_none(cls, v: Optional[str]) -> Optional[str]:
        # 'stored' must not be set by client usually, but here we might just validate format if present.
        # The previous logic had `bad_request("'stored' must not be set by client")`
        # We can enforce that locally if needed, but Pydantic is often used for Reading too.
        # If this is strictly for ingress validation, we can ban it.
        # User prompt said "xapi.py 리팩토링 해줘". Previous code raised 400 if stored was present.
        # However, to support reading from DB, we might want to allow it optionally?
        return v

    @field_validator("id", "result", "context", "authority", "version", "attachments")
    @classmethod
    def check_optional_not_none(cls, v: Any) -> Any:
        return check_not_none(v)

    @field_validator("timestamp")
    @classmethod
    def check_timestamp(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            check_not_none(v)
            validate_timestamp(v)
        return v

    @model_validator(mode="after")
    def check_context_revision_platform(self) -> "Statement":
        """xAPI spec: revision and platform must only be used if object is an Activity"""
        if self.context is not None:
            obj_type = getattr(self.object, "objectType", "Activity")
            if obj_type != "Activity":
                if self.context.revision is not None:
                    raise ValueError(
                        "context.revision must only be used when object is an Activity"
                    )
                if self.context.platform is not None:
                    raise ValueError(
                        "context.platform must only be used when object is an Activity"
                    )
        return self


# Rebuild forward refs
SubStatement.model_rebuild()
Context.model_rebuild()


def validate_xapi_statement(raw_data: dict) -> Statement:
    """
    Validate xAPI Statement using Pydantic models.
    Raises HTTPException 400 if validation fails.
    """
    try:
        # xAPI spec: LRS should ignore 'stored' property if provided by client
        # Remove it before validation, LRS will set its own value
        validation_data = {k: v for k, v in raw_data.items() if k != "stored"}

        return Statement.model_validate(validation_data)
    except ValidationError as e:
        # Simplify error message for the client
        error_messages = []
        for error in e.errors():
            loc = ".".join(str(x) for x in error["loc"])
            msg = error["msg"]
            error_messages.append(f"{loc}: {msg}")

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Validation Error: {'; '.join(error_messages)}",
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

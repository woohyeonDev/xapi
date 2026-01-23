# GET /statements API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/statements` |
| Methods | `GET`, `HEAD` |
| 인증 | HTTP Basic Auth (`api_key:api_secret`) |
| 필수 헤더 | `X-Experience-API-Version` |

---

## 필수 헤더

| 헤더 | 타입 | 필수 | 설명 |
|------|------|------|------|
| `Authorization` | string | ✅ | `Basic base64(api_key:api_secret)` |
| `X-Experience-API-Version` | string | ✅ | `1.0.0`, `1.0.1`, `1.0.2`, `1.0.3`, `2.0.0` |
| `Accept-Language` | string | ❌ | `format=canonical` 사용 시 언어 우선순위 |

---

## Query Parameters

### 단일 Statement 조회

| 파라미터 | 타입 | 필수 | 설명 |
|----------|------|------|------|
| `statementId` | UUID | ❌ | 조회할 Statement ID |
| `voidedStatementId` | UUID | ❌ | 조회할 Voided Statement ID |
| `attachments` | boolean | ❌ | `true`: 첨부파일 포함 (multipart/mixed) |
| `format` | string | ❌ | `exact` (기본), `canonical`, `ids` |

> ⚠️ `statementId`와 `voidedStatementId`는 동시에 사용 불가

### 다중 Statement 조회 (필터링)

| 파라미터 | 타입 | 필수 | 설명 |
|----------|------|------|------|
| `agent` | JSON string | ❌ | Agent로 필터링 |
| `verb` | IRI | ❌ | Verb IRI로 필터링 |
| `activity` | IRI | ❌ | Activity IRI로 필터링 |
| `registration` | UUID | ❌ | Registration UUID로 필터링 |
| `related_activities` | boolean | ❌ | 관련 Activity 포함 여부 (기본: false) |
| `related_agents` | boolean | ❌ | 관련 Agent 포함 여부 (기본: false) |
| `since` | ISO 8601 | ❌ | 이 시간 이후 저장된 것만 |
| `until` | ISO 8601 | ❌ | 이 시간까지 저장된 것만 |
| `limit` | integer | ❌ | 최대 반환 개수 |
| `ascending` | boolean | ❌ | `true`: 오름차순 정렬 (기본: false) |
| `cursor` | string | ❌ | 페이지네이션 커서 (`more` URL에서 제공) |

> ⚠️ `statementId` 또는 `voidedStatementId` 사용 시 필터 파라미터 사용 불가

---

## 응답

### 성공 응답

**단일 Statement 조회 (200 OK)**

```json
{
  "id": "12345678-1234-1234-1234-123456789012",
  "actor": {
    "objectType": "Agent",
    "mbox": "mailto:test@example.com"
  },
  "verb": {
    "id": "http://example.com/verbs/completed",
    "display": { "en-US": "completed" }
  },
  "object": {
    "objectType": "Activity",
    "id": "http://example.com/activities/test"
  },
  "timestamp": "2024-01-01T00:00:00.000Z",
  "stored": "2024-01-01T00:00:01.000Z",
  "authority": {
    "objectType": "Agent",
    "account": {
      "homePage": "http://localhost",
      "name": "api_key"
    }
  }
}
```

**다중 Statement 조회 (200 OK)**

```json
{
  "statements": [
    {
      "id": "...",
      "actor": { ... },
      "verb": { ... },
      "object": { ... }
    }
  ],
  "more": "/xapi/statements?cursor=abc123"
}
```

### 응답 헤더

| 헤더 | 설명 |
|------|------|
| `X-Experience-API-Consistent-Through` | 일관성 보장 시점 (ISO 8601) |
| `Last-Modified` | Statement 저장 시점 (단일 조회 시) |
| `Content-Type` | `application/json` 또는 `multipart/mixed` |

---

## 에러 응답

| 상태 코드 | 설명 |
|-----------|------|
| `400` | 잘못된 파라미터 (알 수 없는 파라미터, 잘못된 JSON 등) |
| `401` | 인증 실패 |
| `404` | Statement 없음 |

**에러 응답 예시**

```json
{
  "detail": "Unknown query parameter(s): invalidParam"
}
```

---

## 예시

### 단일 Statement 조회

```bash
curl -X GET "http://localhost:8000/xapi/statements?statementId=12345678-1234-1234-1234-123456789012" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### Verb로 필터링

```bash
curl -X GET "http://localhost:8000/xapi/statements?verb=http://example.com/verbs/completed&limit=10" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### Agent로 필터링

```bash
curl -X GET "http://localhost:8000/xapi/statements?agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### 시간 범위로 필터링

```bash
curl -X GET "http://localhost:8000/xapi/statements?since=2024-01-01T00:00:00Z&until=2024-12-31T23:59:59Z" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### 첨부파일 포함

```bash
curl -X GET "http://localhost:8000/xapi/statements?statementId=xxx&attachments=true" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### 페이지네이션

```bash
# 첫 번째 요청
curl -X GET "http://localhost:8000/xapi/statements?limit=10" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"

# 응답의 "more" URL로 다음 페이지 요청
curl -X GET "http://localhost:8000/xapi/statements?cursor=abc123&limit=10" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

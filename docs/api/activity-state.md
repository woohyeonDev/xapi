# GET /activities/state API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/activities/state` |
| Methods | `GET`, `HEAD` |
| 인증 | HTTP Basic Auth (`api_key:api_secret`) |
| 필수 헤더 | `X-Experience-API-Version` |

---

## 필수 헤더

| 헤더 | 타입 | 필수 | 설명 |
|------|------|------|------|
| `Authorization` | string | ✅ | `Basic base64(api_key:api_secret)` |
| `X-Experience-API-Version` | string | ✅ | `1.0.0`, `1.0.1`, `1.0.2`, `1.0.3`, `2.0.0` |

---

## Query Parameters

| 파라미터 | 타입 | 필수 | 설명 |
|----------|------|------|------|
| `activityId` | IRI | ✅ | Activity ID |
| `agent` | JSON string | ✅ | Agent 객체 (IFI 필수) |
| `stateId` | string | ❌ | State ID (없으면 ID 목록 반환) |
| `registration` | UUID | ❌ | Registration UUID |
| `since` | ISO 8601 | ❌ | 이 시간 이후 수정된 것만 (목록 조회 시) |

---

## 응답

### stateId 있는 경우 (단일 문서 조회)

**성공 응답 (200 OK)**

문서 내용을 원본 Content-Type으로 반환합니다.

```
Content-Type: application/json (또는 저장된 타입)
ETag: "etag-value"
Last-Modified: Mon, 01 Jan 2024 00:00:00 GMT

{ "key": "value", ... }
```

### stateId 없는 경우 (ID 목록 조회)

**성공 응답 (200 OK)**

```json
["state-id-1", "state-id-2", "state-id-3"]
```

### 응답 헤더

| 헤더 | 설명 |
|------|------|
| `ETag` | 문서 버전 (단일 문서 조회 시) |
| `Last-Modified` | 마지막 수정 시간 (단일 문서 조회 시) |

---

## 에러 응답

| 상태 코드 | 설명 |
|-----------|------|
| `400` | 잘못된 요청 (필수 파라미터 누락, 잘못된 Agent JSON) |
| `401` | 인증 실패 |
| `404` | State 없음 |

---

## 예시

### State ID 목록 조회

```bash
curl -X GET "http://localhost:8000/xapi/activities/state?activityId=http://example.com/activities/test&agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

**응답:**
```json
["current-page", "quiz-answers", "attempt-data"]
```

### 단일 State 조회

```bash
curl -X GET "http://localhost:8000/xapi/activities/state?activityId=http://example.com/activities/test&agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D&stateId=current-page" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

**응답:**
```json
{
  "page": 15,
  "scrollPosition": 250
}
```

### Registration으로 필터링

```bash
curl -X GET "http://localhost:8000/xapi/activities/state?activityId=http://example.com/activities/test&agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D&registration=12345678-1234-1234-1234-123456789012" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### JavaScript 예시

```javascript
const activityId = "http://example.com/activities/test";
const agent = JSON.stringify({ mbox: "mailto:test@example.com" });

// State ID 목록 조회
const listResponse = await fetch(
  `http://localhost:8000/xapi/activities/state?activityId=${encodeURIComponent(activityId)}&agent=${encodeURIComponent(agent)}`,
  {
    headers: {
      "Authorization": "Basic " + btoa("api_key:api_secret"),
      "X-Experience-API-Version": "1.0.3"
    }
  }
);
const stateIds = await listResponse.json();

// 단일 State 조회
const stateResponse = await fetch(
  `http://localhost:8000/xapi/activities/state?activityId=${encodeURIComponent(activityId)}&agent=${encodeURIComponent(agent)}&stateId=current-page`,
  {
    headers: {
      "Authorization": "Basic " + btoa("api_key:api_secret"),
      "X-Experience-API-Version": "1.0.3"
    }
  }
);
const state = await stateResponse.json();
const etag = stateResponse.headers.get("ETag");
```

### Python 예시

```python
import requests
import json
from base64 import b64encode

activity_id = "http://example.com/activities/test"
agent = json.dumps({"mbox": "mailto:test@example.com"})
auth = b64encode(b"api_key:api_secret").decode()
headers = {
    "Authorization": f"Basic {auth}",
    "X-Experience-API-Version": "1.0.3"
}

# State ID 목록 조회
response = requests.get(
    "http://localhost:8000/xapi/activities/state",
    params={"activityId": activity_id, "agent": agent},
    headers=headers
)
state_ids = response.json()

# 단일 State 조회
response = requests.get(
    "http://localhost:8000/xapi/activities/state",
    params={"activityId": activity_id, "agent": agent, "stateId": "current-page"},
    headers=headers
)
state = response.json()
etag = response.headers.get("ETag")
```

---

## 사용 사례

Activity State는 학습 콘텐츠에서 학습자의 진행 상태를 저장하는 데 주로 사용됩니다:

| State ID 예시 | 용도 |
|---------------|------|
| `bookmark` | 마지막 위치 저장 |
| `current-page` | 현재 페이지 번호 |
| `quiz-answers` | 퀴즈 답변 저장 |
| `attempt-data` | 시도 데이터 |
| `preferences` | 사용자 설정 |
| `suspend-data` | SCORM suspend_data |

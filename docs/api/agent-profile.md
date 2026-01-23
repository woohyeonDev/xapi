# GET /agents/profile API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/agents/profile` |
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
| `agent` | JSON string | ✅ | Agent 객체 (IFI 필수) |
| `profileId` | string | ❌ | Profile ID (없으면 ID 목록 반환) |
| `since` | ISO 8601 | ❌ | 이 시간 이후 수정된 것만 (목록 조회 시) |

---

## 응답

### profileId 있는 경우 (단일 문서 조회)

**성공 응답 (200 OK)**

문서 내용을 원본 Content-Type으로 반환합니다.

```
Content-Type: application/json (또는 저장된 타입)
ETag: "etag-value"
Last-Modified: Mon, 01 Jan 2024 00:00:00 GMT

{ "key": "value", ... }
```

### profileId 없는 경우 (ID 목록 조회)

**성공 응답 (200 OK)**

```json
["profile-id-1", "profile-id-2", "profile-id-3"]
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
| `400` | 잘못된 요청 (agent 누락, 잘못된 Agent JSON) |
| `401` | 인증 실패 |
| `404` | Profile 없음 |

---

## 예시

### Profile ID 목록 조회

```bash
curl -X GET "http://localhost:8000/xapi/agents/profile?agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

**응답:**
```json
["preferences", "achievements", "settings"]
```

### 단일 Profile 조회

```bash
curl -X GET "http://localhost:8000/xapi/agents/profile?agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D&profileId=preferences" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

**응답:**
```json
{
  "language": "ko-KR",
  "theme": "dark",
  "notifications": true
}
```

### since 파라미터로 필터링

```bash
curl -X GET "http://localhost:8000/xapi/agents/profile?agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D&since=2024-01-01T00:00:00Z" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### JavaScript 예시

```javascript
const agent = JSON.stringify({ mbox: "mailto:test@example.com" });

// Profile ID 목록 조회
const listResponse = await fetch(
  `http://localhost:8000/xapi/agents/profile?agent=${encodeURIComponent(agent)}`,
  {
    headers: {
      "Authorization": "Basic " + btoa("api_key:api_secret"),
      "X-Experience-API-Version": "1.0.3"
    }
  }
);
const profileIds = await listResponse.json();

// 단일 Profile 조회
const profileResponse = await fetch(
  `http://localhost:8000/xapi/agents/profile?agent=${encodeURIComponent(agent)}&profileId=preferences`,
  {
    headers: {
      "Authorization": "Basic " + btoa("api_key:api_secret"),
      "X-Experience-API-Version": "1.0.3"
    }
  }
);
const profile = await profileResponse.json();
const etag = profileResponse.headers.get("ETag");
```

### Python 예시

```python
import requests
import json
from base64 import b64encode

agent = json.dumps({"mbox": "mailto:test@example.com"})
auth = b64encode(b"api_key:api_secret").decode()
headers = {
    "Authorization": f"Basic {auth}",
    "X-Experience-API-Version": "1.0.3"
}

# Profile ID 목록 조회
response = requests.get(
    "http://localhost:8000/xapi/agents/profile",
    params={"agent": agent},
    headers=headers
)
profile_ids = response.json()

# 단일 Profile 조회
response = requests.get(
    "http://localhost:8000/xapi/agents/profile",
    params={"agent": agent, "profileId": "preferences"},
    headers=headers
)
profile = response.json()
etag = response.headers.get("ETag")
```

---

## 사용 사례

Agent Profile은 학습자 개인 정보를 저장하는 데 주로 사용됩니다:

| Profile ID 예시 | 용도 |
|-----------------|------|
| `preferences` | 사용자 환경 설정 |
| `achievements` | 획득한 배지/성과 |
| `settings` | 앱 설정 |
| `demographics` | 인구통계 정보 |
| `competencies` | 역량 데이터 |

---

## Activity State vs Agent Profile

| 구분 | Activity State | Agent Profile |
|------|----------------|---------------|
| 범위 | Activity + Agent | Agent만 |
| 용도 | 특정 Activity의 진행 상태 | Agent의 전역 프로필 |
| 예시 | 코스 북마크, 퀴즈 답변 | 사용자 설정, 배지 |

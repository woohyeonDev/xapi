# GET /agents API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/agents` |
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
| `agent` | JSON string | ✅ | 조회할 Agent 객체 (IFI 필수) |

### Agent JSON 형식

Agent는 반드시 하나의 IFI (Inverse Functional Identifier)를 포함해야 합니다:

- `mbox` - 이메일 주소 (mailto: 형식)
- `mbox_sha1sum` - 이메일 SHA1 해시
- `openid` - OpenID URI
- `account` - 외부 계정 정보 (homePage + name)

**예시:**

```json
// mbox 사용
{"mbox": "mailto:test@example.com"}

// account 사용
{"account": {"homePage": "http://example.com", "name": "user123"}}

// openid 사용
{"openid": "http://example.com/users/123"}
```

---

## 응답

### 성공 응답 (200 OK)

xAPI Person 객체를 반환합니다. Person은 해당 Agent의 모든 알려진 식별자를 배열로 포함합니다.

```json
{
  "objectType": "Person",
  "name": ["홍길동"],
  "mbox": ["mailto:test@example.com"],
  "account": [
    {
      "homePage": "http://example.com",
      "name": "user123"
    }
  ]
}
```

### 응답 필드

| 필드 | 타입 | 설명 |
|------|------|------|
| `objectType` | string | 항상 `"Person"` |
| `name` | string[] | Agent 이름 목록 |
| `mbox` | string[] | 이메일 주소 목록 |
| `mbox_sha1sum` | string[] | 이메일 SHA1 해시 목록 |
| `openid` | string[] | OpenID URI 목록 |
| `account` | object[] | 외부 계정 정보 목록 |

---

## 에러 응답

| 상태 코드 | 설명 |
|-----------|------|
| `400` | 잘못된 Agent JSON 또는 IFI 누락 |
| `401` | 인증 실패 |
| `404` | Agent 없음 |

**에러 응답 예시**

```json
{
  "detail": "Invalid agent JSON"
}
```

```json
{
  "detail": "Invalid 'agent' parameter: must include an IFI (mbox, mbox_sha1sum, openid, or account)"
}
```

```json
{
  "detail": "Agent not found"
}
```

---

## 예시

### mbox로 Agent 조회

```bash
curl -X GET "http://localhost:8000/xapi/agents?agent=%7B%22mbox%22%3A%22mailto%3Atest%40example.com%22%7D" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

URL 디코딩 전: `{"mbox":"mailto:test@example.com"}`

### account로 Agent 조회

```bash
curl -X GET "http://localhost:8000/xapi/agents?agent=%7B%22account%22%3A%7B%22homePage%22%3A%22http%3A%2F%2Fexample.com%22%2C%22name%22%3A%22user123%22%7D%7D" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

URL 디코딩 전: `{"account":{"homePage":"http://example.com","name":"user123"}}`

### JavaScript 예시

```javascript
const agent = JSON.stringify({ mbox: "mailto:test@example.com" });
const url = `http://localhost:8000/xapi/agents?agent=${encodeURIComponent(agent)}`;

const response = await fetch(url, {
  headers: {
    "Authorization": "Basic " + btoa("api_key:api_secret"),
    "X-Experience-API-Version": "1.0.3"
  }
});

const person = await response.json();
console.log(person);
```

### Python 예시

```python
import requests
import json
from base64 import b64encode

agent = json.dumps({"mbox": "mailto:test@example.com"})
auth = b64encode(b"api_key:api_secret").decode()

response = requests.get(
    "http://localhost:8000/xapi/agents",
    params={"agent": agent},
    headers={
        "Authorization": f"Basic {auth}",
        "X-Experience-API-Version": "1.0.3"
    }
)

print(response.json())
```

# GET /about API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/about` |
| Methods | `GET` |
| 인증 | 불필요 |

---

## 설명

LRS의 기본 정보를 반환합니다. 지원하는 xAPI 버전 목록을 제공합니다.

> 이 엔드포인트는 인증 없이 접근 가능합니다.

---

## 응답

### 성공 응답 (200 OK)

```json
{
  "version": ["1.0.0", "1.0.1", "1.0.2", "1.0.3", "2.0.0"]
}
```

### 응답 필드

| 필드 | 타입 | 설명 |
|------|------|------|
| `version` | string[] | 지원하는 xAPI 버전 목록 (정렬됨) |

---

## 예시

### curl

```bash
curl -X GET "http://localhost:8000/xapi/about"
```

### JavaScript

```javascript
const response = await fetch("http://localhost:8000/xapi/about");
const about = await response.json();
console.log(about.version); // ["1.0.0", "1.0.1", "1.0.2", "1.0.3", "2.0.0"]
```

### Python

```python
import requests

response = requests.get("http://localhost:8000/xapi/about")
print(response.json())
```

---

## 참고

xAPI 스펙에 따르면 `/about` 응답에는 다음 필드가 포함될 수 있습니다:

| 필드 | 타입 | 필수 | 설명 |
|------|------|------|------|
| `version` | string[] | ✅ | 지원하는 xAPI 버전 |
| `extensions` | object | ❌ | LRS 확장 정보 |

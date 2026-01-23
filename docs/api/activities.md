# GET /activities API

## 기본 정보

| 항목 | 내용 |
|------|------|
| Endpoint | `GET /xapi/activities` |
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
| `activityId` | IRI | ✅ | 조회할 Activity ID (IRI 형식) |

---

## 응답

### 성공 응답 (200 OK)

xAPI Activity 객체를 반환합니다.

> xAPI 스펙: LRS에 Activity의 정식 정의가 없더라도 최소한 `id`가 포함된 Activity 객체를 반환해야 합니다.

**정의가 있는 경우:**

```json
{
  "objectType": "Activity",
  "id": "http://example.com/activities/test",
  "definition": {
    "type": "http://adlnet.gov/expapi/activities/course",
    "name": {
      "en-US": "Example Course",
      "ko-KR": "예제 코스"
    },
    "description": {
      "en-US": "This is an example course",
      "ko-KR": "예제 코스입니다"
    },
    "moreInfo": "http://example.com/courses/test/info",
    "extensions": {
      "http://example.com/ext/difficulty": "intermediate"
    }
  }
}
```

**정의가 없는 경우:**

```json
{
  "objectType": "Activity",
  "id": "http://example.com/activities/test"
}
```

### 응답 필드

| 필드 | 타입 | 필수 | 설명 |
|------|------|------|------|
| `objectType` | string | ✅ | 항상 `"Activity"` |
| `id` | IRI | ✅ | Activity 고유 식별자 |
| `definition` | object | ❌ | Activity 정의 |

### Definition 필드

| 필드 | 타입 | 설명 |
|------|------|------|
| `name` | LanguageMap | Activity 이름 (다국어) |
| `description` | LanguageMap | Activity 설명 (다국어) |
| `type` | IRI | Activity 유형 |
| `moreInfo` | IRL | 추가 정보 URL |
| `interactionType` | string | 상호작용 유형 |
| `correctResponsesPattern` | string[] | 정답 패턴 |
| `choices` | InteractionComponent[] | 선택지 (choice 유형) |
| `scale` | InteractionComponent[] | 척도 (likert 유형) |
| `source` | InteractionComponent[] | 소스 (matching 유형) |
| `target` | InteractionComponent[] | 타겟 (matching 유형) |
| `steps` | InteractionComponent[] | 단계 (performance 유형) |
| `extensions` | object | 확장 데이터 |

---

## 에러 응답

| 상태 코드 | 설명 |
|-----------|------|
| `400` | 잘못된 요청 (activityId 누락) |
| `401` | 인증 실패 |

> 참고: Activity가 LRS에 없더라도 404를 반환하지 않고, 최소한 `id`만 포함된 Activity 객체를 반환합니다 (xAPI 스펙).

---

## 예시

### 기본 조회

```bash
curl -X GET "http://localhost:8000/xapi/activities?activityId=http://example.com/activities/test" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### URL 인코딩 필요한 경우

```bash
curl -X GET "http://localhost:8000/xapi/activities?activityId=http%3A%2F%2Fexample.com%2Factivities%2Ftest" \
  -H "Authorization: Basic $(echo -n 'api_key:api_secret' | base64)" \
  -H "X-Experience-API-Version: 1.0.3"
```

### JavaScript 예시

```javascript
const activityId = "http://example.com/activities/test";
const url = `http://localhost:8000/xapi/activities?activityId=${encodeURIComponent(activityId)}`;

const response = await fetch(url, {
  headers: {
    "Authorization": "Basic " + btoa("api_key:api_secret"),
    "X-Experience-API-Version": "1.0.3"
  }
});

const activity = await response.json();
console.log(activity);
```

### Python 예시

```python
import requests
from base64 import b64encode

activity_id = "http://example.com/activities/test"
auth = b64encode(b"api_key:api_secret").decode()

response = requests.get(
    "http://localhost:8000/xapi/activities",
    params={"activityId": activity_id},
    headers={
        "Authorization": f"Basic {auth}",
        "X-Experience-API-Version": "1.0.3"
    }
)

print(response.json())
```

---

## Activity Definition Types

xAPI에서 일반적으로 사용되는 Activity Type 예시:

| Type IRI | 설명 |
|----------|------|
| `http://adlnet.gov/expapi/activities/course` | 코스 |
| `http://adlnet.gov/expapi/activities/module` | 모듈 |
| `http://adlnet.gov/expapi/activities/meeting` | 미팅 |
| `http://adlnet.gov/expapi/activities/media` | 미디어 |
| `http://adlnet.gov/expapi/activities/assessment` | 평가 |
| `http://adlnet.gov/expapi/activities/question` | 문제 |
| `http://adlnet.gov/expapi/activities/interaction` | 상호작용 |
| `http://adlnet.gov/expapi/activities/simulation` | 시뮬레이션 |

## Interaction Types

Activity가 상호작용 유형인 경우 사용할 수 있는 `interactionType` 값:

| 값 | 설명 |
|----|------|
| `true-false` | 참/거짓 |
| `choice` | 객관식 |
| `fill-in` | 빈칸 채우기 |
| `long-fill-in` | 서술형 |
| `matching` | 짝짓기 |
| `performance` | 수행 순서 |
| `sequencing` | 순서 배열 |
| `likert` | 리커트 척도 |
| `numeric` | 숫자 입력 |
| `other` | 기타 |

# LLM Gateway Observability Lab

**Portkey → LiteLLM → (vLLM, SGLang) → Langfuse** 체인을 로컬 RTX 4090 한 장에서 빠르게 검증한 실험 기록입니다.

- 사용자 / 세션별 대화가 Langfuse에서 보이는지
- 토큰 수가 Langfuse에 자동으로 잡히는지
- API 키 발급·범위 제한·삭제가 되는지
- 키 단위 rate limit(throttling)이 걸리는지

> 범위: 길게 벤치마크하지 않고 기능 동작만 확인했습니다. 모델은 `Qwen/Qwen2.5-0.5B-Instruct` 하나입니다.

## 아키텍처

```
client ──► Portkey gateway (:8787, loadbalance)
              │
              ▼
          LiteLLM proxy (:4000, virtual keys, rpm_limit, Langfuse callback)
           │                         │
           ▼                         ▼
     vLLM v0.8.5 (:8000)      SGLang v0.4.6.post1 (:8001)
     qwen-vllm                qwen-sglang
           │
           └── LiteLLM success/failure callback ──► Langfuse v4 (:3100)
                                                     (MinIO → worker → ClickHouse)
```

| 구성요소 | 버전/이미지 | 역할 |
|---|---|---|
| vLLM | `vllm/vllm-openai:v0.8.5` | 추론 백엔드 1 (GPU 35%) |
| SGLang | `lmsysorg/sglang:v0.4.6.post1-cu124` | 추론 백엔드 2 (GPU 35%) |
| LiteLLM | `litellm[proxy]` (host venv) | 키 관리, throttling, Langfuse 연동 |
| Portkey | `portkeyai/gateway:latest` (OSS) | 게이트웨이 + loadbalance |
| Langfuse | `langfuse` v4 self-host (upstream compose) | 트레이스, 세션, 사용자, 토큰 |

## 실행 방법

```bash
# 0) 시크릿 준비
cp .env.example .env          # 값들을 채우기 (openssl rand -hex ... 등)

# 1) 추론 백엔드 + Portkey + LiteLLM DB
docker-compose up -d vllm sglang litellm-db portkey

# 2) Langfuse (upstream compose, 포트 충돌 회피용으로 수정: web 3100, minio 9190)
docker-compose -f docker-compose.langfuse.yml --env-file .env up -d

# 3) LiteLLM prisma client 생성 (최초 1회) 후 프록시 기동
.venv/bin/prisma generate --schema .venv/lib/python3.10/site-packages/litellm/proxy/schema.prisma
./run_litellm.sh              # :4000

# 4) 테스트
cd scripts
python 02_traffic_langfuse.py   # 사용자 2명 x 세션 2개 x 백엔드 2개, 멀티턴
python 03_keys_throttle.py      # 키 발급 / 목록 / rpm 제한 / 모델 범위 / 삭제
python 04_portkey_via_litellm.py # Portkey loadbalance 경유
python 05_screenshots_langfuse.py
python 06_screenshots_litellm_terminal.py
```

## 결과

### 1. 사용자 · 세션 · 토큰이 Langfuse에 자동으로 잡히는가 → **예**

LiteLLM에 요청할 때 `metadata`로 `trace_user_id`, `session_id`, `tags`만 넘기면 됩니다. 응답의 `usage`는 Langfuse generation에 자동으로 붙습니다.

테스트 트래픽(`02_traffic_langfuse.py`)의 ClickHouse 집계(GENERATION 기준):

| user_id | session_id | model | generations | total tokens |
|---|---|---|---|---|
| alice | sess-alice-vllm | qwen-vllm | 3 | 276 |
| alice | sess-alice-sglang | qwen-sglang | 3 | 267 |
| bob | sess-bob-vllm | qwen-vllm | 3 | 276 |
| bob | sess-bob-sglang | qwen-sglang | 3 | 267 |
| portkey-user | portkey-session | qwen-vllm / qwen-sglang | 2 / 4 | 100 / 197 |

**Traces 화면** (`screenshots/langfuse-traces.png`)
![Langfuse traces](screenshots/langfuse-traces.png)

**Sessions 화면** (`screenshots/langfuse-sessions.png`)
![Langfuse sessions](screenshots/langfuse-sessions.png)

**Users 화면 — 사용자별 Total Tokens** (`screenshots/langfuse-users.png`)
![Langfuse users](screenshots/langfuse-users.png)

### 2. API 키 관리 → **예**

LiteLLM `/key/generate`, `/key/list`, `/key/delete`로 가상 키를 관리합니다.

- `alice-vllm-limited`: `models=[qwen-vllm]`, `rpm_limit=3`
- `bob-sglang`: `models=[qwen-sglang]`
- 키 삭제 후 해당 키는 `401`

**LiteLLM 가상 키 관리 화면** (`screenshots/litellm-virtual-keys.png`)
![LiteLLM virtual keys](screenshots/litellm-virtual-keys.png)

### 3. Throttling → **예**

`rpm_limit=3` 키로 5번 호출하면 4번째부터 `429`가 나오고, 허용되지 않은 모델을 호출하면 `403`이 나옵니다.

![throttle test output](screenshots/test-throttle-keys.png)

### 4. Portkey 경유 → **예 (loadbalance)**

Portkey의 `loadbalance` 설정으로 vLLM과 SGLang에 요청을 나눠 보냈습니다(6회 중 SGLang 4, vLLM 2). 이 트래픽도 LiteLLM을 거쳐 Langfuse에 `portkey-user` / `portkey-session`으로 기록됩니다.

![portkey loadbalance output](screenshots/test-portkey-loadbalance.png)

### 추가 확인 (트래픽 실행 로그)

![traffic test output](screenshots/test-traffic-langfuse.png)

## 주의점 / 실험 중 겪은 것

- **Kubeflow 미포함.** 기존 kind 클러스터에 GPU를 붙이고 KServe/Kubeflow까지 올리는 작업은 범위에서 뺐습니다. 백엔드는 Docker 컨테이너로 띄웠습니다. 요청하신 "Kubeflow 결과"를 그대로 재현한 것은 아닙니다.
- **이미지 태그를 낮춰 씀.** 호스트 NVIDIA 드라이버가 551(CUDA 12.4)이라 `latest` 이미지(CUDA 13.2 요구)는 기동이 안 됩니다. CUDA 12.4 빌드 태그를 사용했습니다.
- **SGLang은 `HF_HUB_OFFLINE` 사용 불가.** 캐시에 없는 메타 파일을 요청해서 오프라인 모드에서 실패합니다. 이 서비스만 온라인 허용했습니다.
- **Langfuse v4 (`events_only` 모드).** `/api/public/traces`, `/api/public/observations` 조회 API가 비활성화되어 있습니다. 검증은 ClickHouse `events_full` 테이블 집계로 했습니다. UI는 정상입니다.
- **Langfuse 포트 충돌.** 호스트의 3000(Grafana), 5432, 6379, 9090을 이미 쓰고 있어서 web은 3100, MinIO는 9190으로 바꾸고 내부 서비스 포트 바인딩은 제거했습니다. AI gateway 서비스는 이 실험에 필요 없어서 뺐습니다.
- **LiteLLM DB 변수 충돌.** `DATABASE_URL`은 Langfuse와 이름이 겹치므로 LiteLLM은 `LITELLM_DATABASE_URL`을 씁니다.
- **세션 단위 trace.** LiteLLM 콜백은 같은 `session_id`의 요청을 세션당 trace 1개로 묶어서 보여줍니다. 세션당 generation은 6개(2회 실행 × 3턴)입니다.
- **비용 $0.00.** 모델 가격을 등록하지 않아서 비용은 0으로 나옵니다. 토큰 수만 확인 대상입니다.
- **Portkey OSS 설정.** target마다 `provider`와 `api_key`가 있어야 합니다. 여기서는 LiteLLM 마스터 키를 넣었습니다. 실제 운영에서는 가상 키를 쓰세요.

## 파일 구성

```
docker-compose.yml            vLLM, SGLang, Portkey, LiteLLM용 Postgres
docker-compose.langfuse.yml   Langfuse (upstream 기반, 포트만 수정)
litellm/config.yaml           LiteLLM 모델 라우팅 + Langfuse 콜백
run_litellm.sh                LiteLLM 프록시 기동 스크립트
.env.example                  필요한 환경변수 (실제 .env는 커밋하지 않음)
scripts/                      테스트 및 스크린샷 스크립트
screenshots/                  결과 캡처
```

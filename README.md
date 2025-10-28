# 🕵️‍♂️ Darknet Threat Intelligence Pipeline

다크웹에서 유출 정보를 자동으로 탐지하고, 
MongoDB에 저장 및 Discord/Flask 대시보드로 시각화하는 Threat Intelligence 시스템입니다.

---

## 🧩 구성도
Crawler (Tor)
↓
MongoDB (ReplicaSet)
↓
Discord Notifier
↓
Flask Dashboard (시각화)


---

## 🚀 주요 기능
- **DarkLeak / LockBit / DarknetARMY** 크롤러 (Tor 기반)
- **MongoDB ReplicaSet** 저장 및 자동 분석
- **Discord Webhook 알림**
- **Flask 대시보드 시각화**
- **spaCy + Regex 기반 자동 Threat 분석**

---

## 🧱 기술 스택
| 구성 | 기술 |
|------|------|
| Crawling | aiohttp, Playwright, Tor Proxy |
| Database | MongoDB (ReplicaSet, Motor) |
| Backend | Flask |
| NLP | spaCy, dateparser, regex |
| Notification | Discord Webhook |
| Infra | Docker Compose |

---

## ⚙️ 실행 방법

### 1. 환경 변수 설정
`.env` 파일 생성:

### 2. Docker 실행
```bash
docker compose up -d --build

http://localhost:5050

# 베이스 이미지
FROM python:3.11-slim

# 작업 디렉토리
WORKDIR /app

# OS deps (playwright headless chromium)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates fonts-liberation libnss3 libasound2 libx11-6 libxkbcommon0 libxcomposite1 \
    libxdamage1 libxrandr2 libgbm1 libpango-1.0-0 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    && rm -rf /var/lib/apt/lists/*


# 필요 패키지 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m playwright install --with-deps chromium

# 소스 복사
COPY . .

# 로그 버퍼링 방지
ENV PYTHONUNBUFFERED=1

# 실행 명령
CMD ["python", "-u", "run_crawler.py"]

FROM python:3.14.5-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

RUN groupadd --gid 10001 p0 \
    && useradd --uid 10001 --gid p0 --create-home p0 \
    && install -d -o p0 -g p0 /app/respostas

COPY api_llm.py comentador.py configuracao.py main.py ./
COPY tests/test_p0.py tests/test_p0.py

USER p0

CMD ["python", "main.py"]

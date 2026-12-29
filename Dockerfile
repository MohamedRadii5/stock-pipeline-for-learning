FROM python:3.14-slim

ENV AWS_REGION=eu-north-1
ENV AWS_DEFAULT_REGION=eu-north-1

WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY fetch.py .
COPY transform.py .

CMD ["sh", "-c", "python fetch.py && python transform.py"]

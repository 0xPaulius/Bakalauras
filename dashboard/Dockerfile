FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

EXPOSE 8080

# Atvira SSE jungtis pati neužsidaro: be ribos Docker po 10 s procesą nutrauktų ir jis nespėtų
# įrašyti, kurie pranešimai jau išsiųsti.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--timeout-graceful-shutdown", "3"]

# 独立设备与环境模拟器镜像（默认端口 8001）
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY simulator/requirements.txt /app/simulator/requirements.txt
RUN pip install -r /app/simulator/requirements.txt

COPY simulator /app/simulator

EXPOSE 8001

CMD ["uvicorn", "simulator.main:app", "--host", "0.0.0.0", "--port", "8001", "--workers", "1"]

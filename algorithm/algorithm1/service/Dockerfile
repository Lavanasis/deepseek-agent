FROM python:3.12-slim

WORKDIR /app

# libgl 与 ffmpeg 供 opencv / 视频抽帧使用
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝算法 1 目录（models / preprocessing / service / weights）
COPY . /app/algorithm1
WORKDIR /app/algorithm1

ENV ALGO_MODE=auto \
    ALGO_DEVICE=cpu \
    ALGO_WEIGHTS_PATH=/app/algorithm1/weights/model_best.pth

EXPOSE 9001
CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "9001"]

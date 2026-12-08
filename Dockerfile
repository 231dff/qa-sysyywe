FROM python:3.12-slim

# 时区 + 编码 + Python 运行参数 + 强制离线模式
ENV TZ=Asia/Shanghai \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONIOENCODING=utf-8 \
    PYTHONUTF8=1 \
    LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TRANSFORMERS_OFFLINE=1 \
    HF_HUB_OFFLINE=1 \
    HF_HOME=/app/models \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# apt 源 + 安装 + 清理合并为一层
RUN rm -f /etc/apt/sources.list.d/debian.sources && \
    echo "deb https://mirrors.tuna.tsinghua.edu.cn/debian/ trixie main non-free non-free-firmware contrib" > /etc/apt/sources.list && \
    echo "deb https://mirrors.tuna.tsinghua.edu.cn/debian-security/ trixie-security main" >> /etc/apt/sources.list && \
    echo "deb https://mirrors.tuna.tsinghua.edu.cn/debian/ trixie-updates main non-free non-free-firmware contrib" >> /etc/apt/sources.list && \
    apt-get update && \
    apt-get install -y --no-install-recommends git curl && \
    rm -rf /var/lib/apt/lists/* /tmp/* /var/tmp/*

WORKDIR /app

COPY requirements.txt .

# ============================================================
# 引入 uv 并设置全局环境变量
# ============================================================
RUN pip install uv

ENV UV_DEFAULT_INDEX=https://pypi.tuna.tsinghua.edu.cn/simple
ENV UV_INDEX_STRATEGY=unsafe-best-match

# 第一步：严格从 PyTorch 官方 CPU 源安装 torch
RUN uv pip install --system --no-cache --default-index https://download.pytorch.org/whl/cpu torch

# 第二步：安装其余依赖（移除了 uv 不支持的 --timeout）
RUN uv pip install --system --no-cache -r requirements.txt

# 第三步：安装 sqlite-memory-mcp
RUN uv pip install --system --no-cache --no-deps git+https://github.com/RMANOV/sqlite-memory-mcp.git

# 源码(不含 models,由 .dockerignore 排除)
COPY . .

RUN mkdir -p /app/data/kb && \
    useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
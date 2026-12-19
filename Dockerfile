FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 10001 relay && mkdir -p /data && chown relay:relay /data
COPY bridge/relay.py /app/bridge/relay.py
COPY mt5/trade_core.py /app/mt5/trade_core.py
USER relay
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LEGENDS_DB=/data/relay.sqlite3 PORT=8765
EXPOSE 8765
CMD ["python", "bridge/relay.py", "--host", "0.0.0.0", "--behind-https-proxy"]

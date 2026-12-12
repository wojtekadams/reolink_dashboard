# ============================================================================
#  Reolink Battery Dashboard – Docker image
# ============================================================================

# Base image: lightweight Python 3.12 (slim variant = no unnecessary packages).
FROM python:3.12-slim

# Working directory inside the container – the application code lands here.
WORKDIR /app

# Copy ONLY the dependency list first and install it.
# This lets Docker cache the pip layer separately: when only the source code
# changes (not the dependencies), the install step is skipped on rebuild.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the rest of the project (app.py, reolink.py, templates/, static/, …).
COPY . .
RUN chmod +x /app/docker-entrypoint.sh

# Persistent data directory: token cache + battery history SQLite database.
# VOLUME ensures data survives container restarts and rebuilds.
RUN mkdir -p /appdata
VOLUME ["/appdata"]

# ---------------------------------------------------------------------------
#  CONFIGURATION (environment variables)
#  The values below are DEFAULTS – override them in docker-compose.yml / .env
#  without rebuilding the image.
# ---------------------------------------------------------------------------

# Hub connection (NVR_IP, NVR_PASS) is intentionally NOT baked into the image:
# pass it at runtime via .env / docker-compose.yml (see .env.example).
# The app refuses to start without NVR_IP.
# Hub username.
ENV NVR_USER=admin

# Channel count is discovered automatically from the hub.
# NVR_CHANNEL is optional:  "auto"/empty = all hub channels;
# integer (e.g. 3) = limit to the first N channels (0..N-1).
ENV NVR_CHANNEL=auto

# How often (seconds) to poll the hub for battery state (300 = every 5 min).
# Lower = denser chart, but wakes sleeping battery cameras more frequently.
ENV POLL_INTERVAL=300

# Read timeout (s) for battery polling. The hub wakes battery cameras and can
# be slow to respond – increase if you see "Read timed out" in the logs.
ENV POLL_READ_TIMEOUT=45

# Default chart window shown when a camera detail is opened (hours).
# The UI also has 6h / 24h / 72h / 7d buttons to switch on the fly.
ENV HISTORY_HOURS=24

# How many days to keep history in the database. Older rows are auto-pruned.
ENV RETENTION_DAYS=30

# How often (seconds) to refresh the per-tile snapshot image.
# Snapshots wake the camera – a higher value preserves battery life.
ENV SNAPSHOT_TTL=300

# Port the server listens on inside the container.
ENV PORT=8080

# Data file paths (inside the /appdata volume – no need to change these).
ENV TOKEN_FILE=/appdata/reolink_token.json
ENV DB_FILE=/appdata/history.db

# Log level: DEBUG / INFO / WARNING / ERROR.
ENV LOG_LEVEL=INFO

# Number of Waitress worker threads. An open video stream holds one thread for
# a long time, so increase this if you stream many cameras simultaneously.
ENV WAITRESS_THREADS=16

# The app runs as this UID/GID, not root. The entrypoint chowns /appdata to it
# on start, so match it to your host user if you browse ./reolink_data.
ENV PUID=1000
ENV PGID=1000

# Expose the port (actual host mapping is done in docker-compose.yml).
EXPOSE 8080

# Container is healthy when the web server answers. Hub problems do NOT make it
# unhealthy (restarting the container would not fix an unreachable hub).
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",8080)}/healthz', timeout=4)" || exit 1

# Drop root privileges, then start the Flask server + background poller thread.
ENTRYPOINT ["/app/docker-entrypoint.sh"]
CMD ["python", "app.py"]

FROM python:3.12-slim-trixie
# docker-cli: the app stops/starts/execs into the PGD node containers through the mounted socket
RUN apt-get update && apt-get install -y --no-install-recommends docker-cli \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir "psycopg[binary]==3.2.*"
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY server.py i18n.py ./
COPY static ./static
EXPOSE 8080
CMD ["python3", "server.py"]

FROM node:24-slim AS frontend
WORKDIR /build
COPY package*.json ./
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi; npm ci
COPY index.html main.tsx style.css ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY --chown=10001 app.py demo.py ./
COPY --from=frontend --chown=10001 /build/dist ./dist
ENV IPAM_DB=/data/atlas.db
USER 10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0"]

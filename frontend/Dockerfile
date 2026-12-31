FROM node:24-slim AS frontend
WORKDIR /build
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml .npmrc ./
COPY frontend/package.json frontend/
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi; npm install -g pnpm@10.28.2 && pnpm install --frozen-lockfile
COPY frontend/index.html frontend/main.tsx frontend/inventory-request.ts frontend/style.css frontend/
RUN pnpm run build

FROM python:3.12-slim
WORKDIR /app
COPY frontend/requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && mkdir /data && chown 10001 /data
COPY --chown=10001 frontend/app.py frontend/demo.py ./
COPY --from=frontend --chown=10001 /build/frontend/dist ./dist
ENV IPAM_DB=/data/atlas.db
USER 10001
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0"]

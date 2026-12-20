FROM python:3.12-slim AS report
WORKDIR /build
COPY bundle.py tasks.json ./
COPY web web
COPY results results
RUN python bundle.py
FROM nginxinc/nginx-unprivileged:alpine
COPY --from=report /build/runs/site/ /usr/share/nginx/html/
EXPOSE 8080

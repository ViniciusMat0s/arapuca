FROM node:24.15-alpine3.23@sha256:d1b3b4da11eefd5941e7f0b9cf17783fc99d9c6fc34884a665f40a06dbdfc94f AS build
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e AS runtime
# Keep Nginx 1.30.9, using the signed Alpine package on a supported OS base.
# The lock lists every runtime APK, including transitive dependencies.
COPY infrastructure/frontend-apk.lock /tmp/frontend-apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/frontend-apk.lock \
    && rm /tmp/frontend-apk.lock \
    && addgroup -S -g 10001 authlab \
    && adduser -S -D -H -u 10001 -G authlab authlab \
    && rm -f /etc/nginx/conf.d/default.conf \
    && rm -f /etc/nginx/http.d/default.conf \
    && mkdir -p /tmp/client_body /tmp/proxy /tmp/fastcgi /tmp/uwsgi /tmp/scgi \
    && chown -R 10001:10001 /tmp/client_body /tmp/proxy /tmp/fastcgi /tmp/uwsgi /tmp/scgi
COPY --from=build --chown=10001:10001 /src/dist /usr/share/nginx/html
COPY --chown=10001:10001 frontend/nginx.conf /etc/nginx/nginx.conf
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/health/live"]
STOPSIGNAL SIGQUIT
CMD ["nginx", "-g", "daemon off;"]

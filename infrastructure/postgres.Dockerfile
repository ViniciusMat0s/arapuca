FROM postgres:17.12-alpine3.25@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325 AS postgres-binaries

# The official entrypoint supports non-root startup. An explicit user removes
# the need for the bundled Go privilege-switch helper; do not replace it with
# an unverified binary. Existing PGDATA must already belong to UID 70.
RUN rm /usr/local/bin/gosu

# A fresh final base keeps the unused helper out of every distributed layer,
# while copying the exact upstream PostgreSQL binaries, extensions and notices.
FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
COPY infrastructure/postgres-apk.lock /tmp/postgres-apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/postgres-apk.lock \
    && rm /tmp/postgres-apk.lock \
    && addgroup -g 70 -S postgres \
    && adduser -u 70 -S -D -G postgres -H -h /var/lib/postgresql -s /bin/sh postgres \
    && mkdir -p /docker-entrypoint-initdb.d /var/lib/postgresql/data /run/postgresql \
    && chown 70:70 /var/lib/postgresql /var/lib/postgresql/data /run/postgresql \
    && chmod 0700 /var/lib/postgresql/data \
    && chmod 3777 /run/postgresql
COPY --from=postgres-binaries /usr/local /usr/local
ENV LANG=en_US.utf8 \
    PG_MAJOR=17 \
    PG_VERSION=17.12 \
    PGDATA=/var/lib/postgresql/data
VOLUME /var/lib/postgresql/data
USER 70:70
EXPOSE 5432
STOPSIGNAL SIGINT
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["postgres"]

FROM bkimminich/juice-shop:v20.5.0@sha256:c9fee339f833aafdcd7da115c9b99409f2766de5e2882f0267838efafbfedd09 AS upstream

FROM node:24.24.0-alpine3.25@sha256:deb5d6677935319519001805859a80efb24b45a7e9e291f574809f3b938eba6f AS dependencies
WORKDIR /juice-shop
COPY lab/juice-shop/build-apk.lock /tmp/build-apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/build-apk.lock
COPY lab/juice-shop/package.json lab/juice-shop/package-lock.json ./
RUN npm ci --ignore-scripts --omit=dev --no-fund \
    && cd node_modules/sqlite3 \
    && node /usr/local/lib/node_modules/npm/node_modules/node-gyp/bin/node-gyp.js rebuild --nodedir=/usr/local --sqlite=/usr --jobs=4 \
    && cp build/Release/node_sqlite3.node /tmp/node_sqlite3.node \
    && rm -rf build deps src \
    && mkdir -p build/Release \
    && mv /tmp/node_sqlite3.node build/Release/node_sqlite3.node
COPY --from=upstream /juice-shop/build ./build
COPY --from=upstream /juice-shop/config ./config
COPY --from=upstream /juice-shop/views ./views
COPY --from=upstream /juice-shop/data/static ./data/static
COPY --from=upstream /juice-shop/ftp ./ftp
COPY --from=upstream /juice-shop/.well-known ./.well-known
COPY --from=upstream /juice-shop/frontend/dist/frontend ./frontend/dist/frontend
COPY --from=upstream /juice-shop/i18n ./i18n
COPY --from=upstream /juice-shop/swagger.yml ./swagger.yml
COPY --from=upstream /juice-shop/LICENSE ./LICENSE
COPY lab/juice-shop/harden.cjs /tmp/harden.cjs
COPY lab/juice-shop/store.cjs ./build/authlab-store.cjs
COPY lab/juice-shop/views.cjs ./build/authlab-views.cjs
COPY lab/juice-shop/json.cjs ./build/authlab-json.cjs
RUN node /tmp/harden.cjs \
    && find build -name '*.map' -type f -delete \
    && rm -f ftp/package.json.bak ftp/package-lock.json.bak \
    && find node_modules -type d \( -name test -o -name tests -o -name example -o -name examples \) -prune -exec rm -rf '{}' + \
    && npm sbom --omit=dev --sbom-format cyclonedx > bom.json
COPY lab/juice-shop/test-hardening.cjs /tmp/test-hardening.cjs
RUN node --test /tmp/test-hardening.cjs

# A clean runtime contains neither old distro/dependency layers nor build tools.
FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
COPY lab/juice-shop/apk.lock /tmp/apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/apk.lock \
    && rm /tmp/apk.lock \
    && addgroup -S -g 65532 authlab \
    && adduser -S -D -H -u 65532 -G authlab authlab \
    && mkdir -p /nodejs/bin /juice-shop/logs /juice-shop/encryptionkeys \
    && ln -s /tmp/authlab-ctf.key /juice-shop/ctf.key
COPY --from=dependencies /usr/local/bin/node /nodejs/bin/node
COPY --from=dependencies /usr/local/LICENSE /usr/share/licenses/node/LICENSE
WORKDIR /juice-shop
ENV NODE_ENV=production
COPY --from=dependencies --chown=65532:65532 /juice-shop/build ./build
COPY --from=dependencies --chown=65532:65532 /juice-shop/node_modules ./node_modules
COPY --from=dependencies --chown=65532:65532 /juice-shop/config ./config
COPY --from=dependencies --chown=65532:65532 /juice-shop/views ./views
COPY --from=dependencies --chown=65532:65532 /juice-shop/i18n ./i18n
COPY --from=dependencies --chown=65532:65532 /juice-shop/swagger.yml ./swagger.yml
COPY --from=dependencies --chown=65532:65532 /juice-shop/LICENSE ./LICENSE
COPY --from=dependencies --chown=65532:65532 /juice-shop/package.json /juice-shop/package-lock.json /juice-shop/bom.json ./
COPY --from=dependencies --chown=65532:65532 /juice-shop/data /opt/authlab-seed/data
COPY --from=dependencies --chown=65532:65532 /juice-shop/ftp /opt/authlab-seed/ftp
COPY --from=dependencies --chown=65532:65532 /juice-shop/.well-known /opt/authlab-seed/.well-known
COPY --from=dependencies --chown=65532:65532 /juice-shop/frontend/dist/frontend /opt/authlab-seed/frontend/dist/frontend
COPY lab/juice-shop/start.cjs /opt/authlab-start.cjs
USER 65532:65532
ENTRYPOINT ["/nodejs/bin/node", "/opt/authlab-start.cjs"]

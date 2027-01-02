FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
COPY lab/openssh/apk.lock /tmp/apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/apk.lock \
    && rm /tmp/apk.lock \
    && addgroup -S -g 10001 synthetic \
    && adduser -S -D -H -u 10001 -G synthetic -h /var/empty -s /bin/sh synthetic-auditor \
    && awk -F: 'BEGIN {OFS=":"} $1=="synthetic-auditor" {$2="*"} {print}' /etc/shadow > /etc/shadow.new \
    && chmod 0600 /etc/shadow.new \
    && mv /etc/shadow.new /etc/shadow \
    && mkdir -p /var/empty
# '*' is an impossible password hash, not an empty password. Authentication is
# public-key-only; this unprivileged account can only run the fixed ForceCommand.
COPY lab/ssh-audit/sshd_config /etc/ssh/sshd_config
COPY lab/ssh-audit/snapshot.sh /usr/local/bin/authlab-snapshot
COPY lab/ssh-audit/start.sh /usr/local/bin/start-audit-ssh
RUN chmod 0555 /usr/local/bin/authlab-snapshot /usr/local/bin/start-audit-ssh
USER 10001:10001
EXPOSE 2222
ENTRYPOINT ["/usr/local/bin/start-audit-ssh"]

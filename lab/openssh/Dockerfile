FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
COPY lab/openssh/apk.lock /tmp/apk.lock
RUN xargs apk add --no-cache --upgrade < /tmp/apk.lock \
    && rm /tmp/apk.lock \
    && addgroup -S -g 10001 synthetic \
    && adduser -S -D -H -u 10001 -G synthetic -s /bin/false synthetic \
    && mkdir -p /var/empty
COPY lab/openssh/sshd_config /etc/ssh/sshd_config
COPY lab/openssh/start.sh /usr/local/bin/start-lab-ssh
RUN chmod 0555 /usr/local/bin/start-lab-ssh
USER 10001:10001
EXPOSE 2222
ENTRYPOINT ["/usr/local/bin/start-lab-ssh"]

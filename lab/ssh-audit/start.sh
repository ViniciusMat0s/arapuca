#!/bin/sh
set -eu
umask 077
/usr/sbin/sshd -t -f /etc/ssh/sshd_config
exec /usr/sbin/sshd -D -E /tmp/sshd-events.log -f /etc/ssh/sshd_config

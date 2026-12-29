#!/bin/sh
set -eu
umask 077
ssh-keygen -q -t ed25519 -N '' -f /tmp/host_ed25519
exec /usr/sbin/sshd -D -e -f /etc/ssh/sshd_config

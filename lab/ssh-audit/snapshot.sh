#!/bin/sh
# No eval, user paths, arbitrary arguments, shell or raw log/config responses.
set -eu
set -o pipefail
umask 077
case "${SSH_ORIGINAL_COMMAND:-}" in
  'authlab-inspect-v1 configuration')
    # SSH_CONNECTION is supplied by sshd, not an accepted client environment.
    # Parse a strict address/port tuple, without eval or DNS and without emitting it.
    set -f
    set -- ${SSH_CONNECTION:-}
    test "$#" -eq 4 || exit 1
    case "$1:$3" in *[!0-9a-fA-F:.]*) exit 1 ;; esac
    case "$2:$4" in *[!0-9:]*) exit 1 ;; esac
    test "$4" = 2222 || exit 1
    /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
      -C "user=synthetic-auditor,host=synthetic-lab,addr=$1,laddr=$3,lport=$4" 2>/dev/null |
      awk '
      {$1=tolower($1)}
      $1=="passwordauthentication" {p=($2=="yes"); seen++}
      $1=="kbdinteractiveauthentication" {k=($2=="yes"); seen++}
      $1=="permitrootlogin" {r=($2!="no"); seen++}
      $1=="pubkeyauthentication" {u=($2=="yes"); seen++}
      $1=="authenticationmethods" {a=($2=="publickey"); seen++}
      $1=="disableforwarding" {f=($2=="yes"); seen++}
      $1=="permittty" {t=($2=="yes"); seen++}
      $1=="maxauthtries" && $2~/^[0-9]+$/ {m=$2; seen++}
      $1=="maxsessions" && $2~/^[0-9]+$/ {s=$2; seen++}
      END {
        if (seen!=9 || m<1 || m>100 || s<1 || s>100) exit 1
        printf "{\"schema_version\":1,\"password_authentication\":%s,\"keyboard_interactive_authentication\":%s,\"permit_root_login\":%s,\"public_key_authentication\":%s,\"public_key_required\":%s,\"forwarding_disabled\":%s,\"permit_tty\":%s,\"max_auth_tries\":%d,\"max_sessions\":%d}\n", p?"true":"false",k?"true":"false",r?"true":"false",u?"true":"false",a?"true":"false",f?"true":"false",t?"true":"false",m,s
      }'
    ;;
  'authlab-inspect-v1 events')
    tail -c 65536 /tmp/sshd-events.log 2>/dev/null |
      awk '
      {bytes+=length($0)+1}
      /Accepted publickey for/ {a++}
      /Failed publickey for/ {r++}
      /Starting session:/ {o++}
      /Close session:/ {c++}
      END {
        if(bytes>65536) bytes=65536
        printf "{\"schema_version\":1,\"accepted\":%d,\"rejected\":%d,\"opened\":%d,\"closed\":%d,\"scanned_bytes\":%d}\n",a,r,o,c,bytes
      }'
    ;;
  *) exit 126 ;;
esac

#!/bin/bash
# Build the shared Ubuntu Minimal base rootfs used for the three HDFS nodes.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="$ROOT/nodes/base"

cp /etc/resolv.conf "$BASE/etc/resolv.conf"
# This lab host reaches the internet through a local egress proxy; pass its
# (credential-free) apt settings and host entry into the base image.
if [ -f /etc/apt/apt.conf.d/80hatch-egress-proxy ]; then
  cp /etc/apt/apt.conf.d/80hatch-egress-proxy "$BASE/etc/apt/apt.conf.d/"
  grep hatch-egress-proxy /etc/hosts >> "$BASE/etc/hosts" || true
fi
printf '#!/bin/sh\nexit 101\n' > "$BASE/usr/sbin/policy-rc.d"
chmod +x "$BASE/usr/sbin/policy-rc.d"

for d in null zero full random urandom tty; do
  touch "$BASE/dev/$d"
  mount --bind "/dev/$d" "$BASE/dev/$d"
done
mkdir -p "$BASE/dev/pts" "$BASE/dev/shm"
mount -t devpts devpts "$BASE/dev/pts" || true
mount -t proc proc "$BASE/proc"
cleanup() {
  umount "$BASE/proc" "$BASE/dev/pts" 2>/dev/null || true
  for d in null zero full random urandom tty; do umount "$BASE/dev/$d" 2>/dev/null || true; done
}
trap cleanup EXIT

chroot "$BASE" /bin/bash -c '
set -e
export DEBIAN_FRONTEND=noninteractive
echo "APT::Sandbox::User \"root\";" > /etc/apt/apt.conf.d/99sandbox-root
apt-get update
apt-get install -y --no-install-recommends \
  openjdk-11-jre-headless dropbear-bin openssh-client \
  iproute2 iputils-ping procps psmisc ca-certificates
apt-get clean
rm -rf /var/lib/apt/lists/*
java -version
ls /usr/lib/jvm/
'
echo BASE_BUILD_OK
du -sh --exclude=proc "$BASE"

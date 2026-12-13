#!/bin/bash
# Clone the Ubuntu Minimal base image into three nodes and configure HDFS.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

mkdir -p keys
[ -f keys/id_ed25519 ] || ssh-keygen -t ed25519 -N '' -C 'hdfs-lab' -f keys/id_ed25519 -q

declare -A IP=( [master]=127.0.1.11 [node2]=127.0.1.12 [node3]=127.0.1.13 )

for node in master node2 node3; do
  ip="${IP[$node]}"
  echo "=== configuring $node ($ip) ==="
  rm -rf "nodes/$node"
  cp -rd --reflink=auto --preserve=mode,timestamps nodes/base "nodes/$node"
  R="nodes/$node"

  echo "$node" > "$R/etc/hostname"
  cat > "$R/etc/hosts" <<EOF
127.0.0.1 localhost
127.0.1.11 master
127.0.1.12 node2
127.0.1.13 node3
EOF

  # SSH (Dropbear server, OpenSSH client): key-only root login inside the lab
  mkdir -p "$R/root/.ssh" "$R/etc/dropbear"
  cp keys/id_ed25519.pub "$R/root/.ssh/authorized_keys"
  chmod 700 "$R/root/.ssh"; chmod 600 "$R/root/.ssh/authorized_keys"
  chroot "$R" /usr/bin/dropbearkey -t ed25519 -f /etc/dropbear/dropbear_ed25519_host_key >/dev/null 2>&1
  cat > "$R/root/.ssh/config" <<'EOF'
Host *
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    LogLevel ERROR
EOF
  chmod 600 "$R/root/.ssh/config"
  if [ "$node" = master ]; then
    cp keys/id_ed25519 "$R/root/.ssh/id_ed25519"
    chmod 600 "$R/root/.ssh/id_ed25519"
  fi

  # Hadoop configuration
  H="$R/opt/hadoop/etc/hadoop"
  cat > "$H/core-site.xml" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property>
    <name>fs.defaultFS</name>
    <value>hdfs://master:9000</value>
  </property>
  <property>
    <name>hadoop.tmp.dir</name>
    <value>/data/hadoop/tmp</value>
  </property>
</configuration>
EOF
  cat > "$H/hdfs-site.xml" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <property>
    <name>dfs.replication</name>
    <value>3</value>
  </property>
  <property>
    <name>dfs.blocksize</name>
    <value>8388608</value>
  </property>
  <property>
    <name>dfs.namenode.name.dir</name>
    <value>file:///data/hdfs/namenode</value>
  </property>
  <property>
    <name>dfs.datanode.data.dir</name>
    <value>file:///data/hdfs/datanode</value>
  </property>
  <property>
    <name>dfs.namenode.rpc-bind-host</name>
    <value>127.0.1.11</value>
  </property>
  <property>
    <name>dfs.namenode.http-bind-host</name>
    <value>127.0.1.11</value>
  </property>
  <property>
    <name>dfs.namenode.http-address</name>
    <value>master:9870</value>
  </property>
  <property>
    <name>dfs.datanode.hostname</name>
    <value>$node</value>
  </property>
  <property>
    <name>dfs.datanode.address</name>
    <value>$ip:9866</value>
  </property>
  <property>
    <name>dfs.datanode.http.address</name>
    <value>$ip:9864</value>
  </property>
  <property>
    <name>dfs.datanode.ipc.address</name>
    <value>$ip:9867</value>
  </property>
  <property>
    <name>dfs.client.use.datanode.hostname</name>
    <value>true</value>
  </property>
  <property>
    <name>dfs.datanode.use.datanode.hostname</name>
    <value>true</value>
  </property>
  <property>
    <name>dfs.namenode.heartbeat.recheck-interval</name>
    <value>30000</value>
  </property>
  <property>
    <name>dfs.namenode.datanode.registration.ip-hostname-check</name>
    <value>false</value>
  </property>
</configuration>
EOF
  printf 'master\nnode2\nnode3\n' > "$H/workers"
  cat >> "$H/hadoop-env.sh" <<'EOF'

# --- HDFS lab settings ---
export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64
export HDFS_NAMENODE_USER=root
export HDFS_DATANODE_USER=root
export HDFS_SECONDARYNAMENODE_USER=root
export HDFS_NAMENODE_OPTS="-Xms128m -Xmx320m -XX:+UseSerialGC -XX:MaxMetaspaceSize=128m"
export HDFS_DATANODE_OPTS="-Xms64m -Xmx224m -XX:+UseSerialGC -XX:MaxMetaspaceSize=128m"
export HDFS_SECONDARYNAMENODE_OPTS="-Xms64m -Xmx192m -XX:+UseSerialGC -XX:MaxMetaspaceSize=128m"
export HADOOP_OPTS="-Xmx256m"
EOF

  # Lab namespace adaptations: single mapped user, setgroups denied
  mkdir -p "$R/usr/local/lib"
  cp scripts/nogroups.so "$R/usr/local/lib/"
  cat > "$R/usr/local/bin/su" <<'EOS'
#!/bin/sh
while [ $# -gt 0 ]; do
  case "$1" in
    -l|-|--login) shift ;;
    root) shift ;;
    --) shift; break ;;
    *) break ;;
  esac
done
exec "$@"
EOS
  chmod +x "$R/usr/local/bin/su"
  printf '/usr/lib/jvm/java-11-openjdk-amd64/lib/jli\n/usr/lib/jvm/java-11-openjdk-amd64/lib\n/usr/lib/jvm/java-11-openjdk-amd64/lib/server\n' > "$R/etc/ld.so.conf.d/java.conf"
  chroot "$R" /sbin/ldconfig

  mkdir -p "$R/data/hdfs/namenode" "$R/data/hdfs/datanode" "$R/data/hadoop/tmp" "$R/var/log"
  chmod 1777 "$R/tmp"
done
echo CONFIGURE_OK
du -sh --exclude=proc nodes/master nodes/node2 nodes/node3

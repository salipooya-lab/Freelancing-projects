#!/usr/bin/env python3
"""Launch the three isolated Ubuntu Minimal HDFS nodes.

Each node gets its own user/network/UTS/mount/PID namespace, its own
root filesystem (nodes/<name>), hostname and eth0 address on a private
lab subnet (127.0.1.0/24, the only range this host's egress filter
allows). The coordinator acts as the lab router (127.0.1.1) and exposes
a Unix control socket so commands (ssh to the nodes) can be run from
inside the lab network.
"""
import ctypes, os, signal, socket, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODES = [("master", "127.0.1.11"), ("node2", "127.0.1.12"), ("node3", "127.0.1.13")]
GW = "127.0.1.1"

CLONE_NEWNS = 0x00020000
CLONE_NEWUTS = 0x04000000
CLONE_NEWUSER = 0x10000000
CLONE_NEWPID = 0x20000000
CLONE_NEWNET = 0x40000000

libc = ctypes.CDLL("libc.so.6", use_errno=True)
MS_BIND = 4096
MS_REC = 16384
MS_PRIVATE = 262144

def mount(src, tgt, fstype=None, flags=0):
    r = libc.mount(src.encode() if src else None, tgt.encode(),
                   fstype.encode() if fstype else None, flags, None)
    return r == 0

def write(path, data):
    with open(path, "w") as f:
        f.write(data)

def setup_userns():
    try:
        write("/proc/self/setgroups", "deny")
    except OSError:
        pass
    write("/proc/self/uid_map", "0 0 1")
    write("/proc/self/gid_map", "0 0 1")

def sysctls():
    for k, v in [("accept_local", "1"), ("route_localnet", "1"), ("rp_filter", "0")]:
        try:
            write(f"/proc/sys/net/ipv4/conf/all/{k}", v)
        except OSError:
            pass
    try:
        write("/proc/sys/net/ipv4/ping_group_range", "0 0")
    except OSError:
        pass

def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def node_init(name, ip, rootfs):
    """PID 1 inside the node: mount /proc and /dev, chroot, run sshd."""
    mount("none", "/", flags=MS_REC | MS_PRIVATE)
    for d in ["null", "zero", "full", "random", "urandom", "tty", "ptmx"]:
        tgt = os.path.join(rootfs, "dev", d)
        open(tgt, "a").close()
        mount(f"/dev/{d}", tgt, flags=MS_BIND)
    os.makedirs(os.path.join(rootfs, "dev/pts"), exist_ok=True)
    mount("devpts", os.path.join(rootfs, "dev/pts"), "devpts")
    # A fresh procfs cannot be mounted in this nested namespace (locked
    # parent proc), so bind the individual info files tools expect.
    if not mount("proc", os.path.join(rootfs, "proc"), "proc"):
        for f in ["meminfo", "cpuinfo", "uptime", "loadavg", "stat", "version"]:
            tgt = os.path.join(rootfs, "proc", f)
            open(tgt, "a").close()
            mount(f"/proc/{f}", tgt, flags=MS_BIND)
    os.chroot(rootfs)
    os.chdir("/")
    os.environ["LD_PRELOAD"] = "/usr/local/lib/nogroups.so"
    log = os.open("/var/log/dropbear.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    os.dup2(log, 1); os.dup2(log, 2)
    os.execv("/usr/sbin/dropbear",
             ["dropbear", "-F", "-E", "-s", "-g", "-p", f"{ip}:22",
              "-r", "/etc/dropbear/dropbear_ed25519_host_key"])

def node_supervisor(name, ip, ready_w, go_r):
    os.unshare(CLONE_NEWUSER | CLONE_NEWNET | CLONE_NEWUTS | CLONE_NEWNS | CLONE_NEWPID)
    setup_userns()
    socket.sethostname(name)
    sysctls()
    rootfs = os.path.join(ROOT, "nodes", name)
    # The first child becomes PID 1 of the node and must stay alive;
    # it configures eth0 itself, then execs sshd.
    pid = os.fork()
    if pid == 0:
        os.read(go_r, 1)  # wait until the veth peer exists
        run(["ip", "addr", "add", f"{ip}/24", "dev", "eth0"])
        run(["ip", "link", "set", "eth0", "up"])
        run(["ip", "link", "set", "lo", "up"])
        run(["ip", "route", "add", "default", "via", GW])
        os.write(ready_w, b"y")
        node_init(name, ip, rootfs)
        os._exit(1)
    while True:
        try:
            wpid, _ = os.wait()
            if wpid == pid:
                break
        except (ChildProcessError, InterruptedError):
            break
    os._exit(0)

def main():
    os.unshare(CLONE_NEWUSER | CLONE_NEWNET | CLONE_NEWNS)
    setup_userns()
    mount("none", "/", flags=MS_REC | MS_PRIVATE)
    run(["mount", "-t", "tmpfs", "tmpfs", "/run"])
    run(["ip", "link", "set", "lo", "up"])
    write("/proc/sys/net/ipv4/ip_forward", "1")
    sysctls()

    supervisors = []
    for name, ip in NODES:
        go_r, go_w = os.pipe()
        ready_r, ready_w = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(go_w); os.close(ready_r)
            node_supervisor(name, ip, ready_w, go_r)
            os._exit(1)
        os.close(go_r); os.close(ready_w)
        time.sleep(0.3)
        run(["ip", "link", "add", f"veth-{name}", "type", "veth",
             "peer", "name", "eth0", "netns", str(pid)])
        run(["ip", "addr", "add", f"{GW}/32", "dev", f"veth-{name}"])
        run(["ip", "link", "set", f"veth-{name}", "up"])
        run(["ip", "route", "add", f"{ip}/32", "dev", f"veth-{name}"])
        for k, v in [("proxy_arp", "1"), ("route_localnet", "1"),
                     ("accept_local", "1"), ("rp_filter", "0")]:
            try:
                write(f"/proc/sys/net/ipv4/conf/veth-{name}/{k}", v)
            except OSError:
                pass
        os.write(go_w, b"x"); os.close(go_w)
        os.read(ready_r, 1); os.close(ready_r)
        supervisors.append((name, pid))
        print(f"node {name} ({ip}) supervisor pid {pid}", flush=True)

    for name, ip in NODES:
        for _ in range(50):
            try:
                c = socket.create_connection((ip, 22), timeout=2)
                banner = c.recv(100).decode(errors="replace").strip()
                c.close()
                print(f"{name} sshd up: {banner}", flush=True)
                break
            except OSError:
                time.sleep(0.4)
        else:
            print(f"{name} sshd DID NOT START", flush=True)

    sock_path = os.path.join(ROOT, "control.sock")
    try:
        os.unlink(sock_path)
    except FileNotFoundError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(sock_path)
    srv.listen(5)
    print("CLUSTER_UP", flush=True)

    def handle(conn):
        data = b""
        while not data.endswith(b"\n"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            data += chunk
        cmd = data.decode().strip()
        if cmd == "shutdown":
            conn.sendall(b"shutting down\n")
            conn.close()
            for _, pid in supervisors:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            try:
                os.killpg(os.getpgid(0), signal.SIGKILL)
            except OSError:
                pass
            os._exit(0)
        p = subprocess.run(["/bin/bash", "-c", cmd], capture_output=True,
                           text=True, timeout=900, cwd=ROOT)
        conn.sendall((p.stdout + p.stderr + f"\n[exit {p.returncode}]\n").encode())
        conn.close()

    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--node-init":
        node_init(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        main()

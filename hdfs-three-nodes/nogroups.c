/* The lab nodes run in a user namespace with a single mapped gid and
 * setgroups(2) denied, so sshd cannot change supplementary groups.
 * These no-op stubs let Dropbear start sessions as root (gid 0). */
#include <sys/types.h>
#include <unistd.h>

int setgroups(size_t size, const gid_t *list) { (void)size; (void)list; return 0; }
int initgroups(const char *user, gid_t group) { (void)user; (void)group; return 0; }
int setgid(gid_t gid) { (void)gid; return 0; }
int setegid(gid_t gid) { (void)gid; return 0; }
int setregid(gid_t rgid, gid_t egid) { (void)rgid; (void)egid; return 0; }

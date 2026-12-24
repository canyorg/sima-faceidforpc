/*
 * pam_sima - asks the simad daemon to recognize the user's face.
 *
 *   auth     sufficient  pam_sima.so
 *   account  optional    pam_sima.so
 *
 * The auth hook grants access only on a literal "OK" from a daemon that runs as
 * root. Every other outcome falls through to the password.
 *
 * On refusal the daemon returns a one-time token, kept in the PAM handle. The
 * application calls the account hook only after authentication succeeded, so
 * finding a token there proves the user got in by other means, i.e. with the
 * password. Handing the token back clears the lockout and lets the daemon
 * remember the look it was unsure about.
 */
#define _GNU_SOURCE
#define PAM_SM_AUTH
#define PAM_SM_ACCOUNT

#include <errno.h>
#include <poll.h>
#include <security/pam_ext.h>
#include <security/pam_modules.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <syslog.h>
#include <time.h>
#include <unistd.h>

#ifndef SIMA_SOCKET
#define SIMA_SOCKET "/run/sima/sima.sock"
#endif
#define PENDING "sima_pending"
#define DEADLINE_AUTH 45
#define DEADLINE_CONFIRM 3
#define LINE_MAX_LEN 512

static void free_token(pam_handle_t *pamh, void *data, int status) {
    (void)pamh;
    (void)status;
    if (data) {
        explicit_bzero(data, strlen(data));
        free(data);
    }
}

static long long now_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

static int open_daemon(void) {
    struct sockaddr_un addr = {.sun_family = AF_UNIX};
    struct ucred peer;
    socklen_t len = sizeof peer;
    int fd = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0)
        return -1;
    strncpy(addr.sun_path, SIMA_SOCKET, sizeof addr.sun_path - 1);
    if (connect(fd, (struct sockaddr *)&addr, sizeof addr) != 0 ||
        getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &peer, &len) != 0 || peer.uid != 0) {
        close(fd);
        return -1;
    }
    return fd;
}

static int send_line(int fd, const char *line) {
    size_t len = strlen(line);
    return send(fd, line, len, MSG_NOSIGNAL) == (ssize_t)len ? 0 : -1;
}

/* Read one line without its newline. 0 on success, -1 on EOF, error, timeout. */
static int read_line(int fd, char *buf, size_t size, long long deadline) {
    size_t n = 0;
    while (n + 1 < size) {
        struct pollfd p = {.fd = fd, .events = POLLIN};
        long long left = deadline - now_ms();
        if (left <= 0)
            return -1;
        int r = poll(&p, 1, (int)left);
        if (r < 0 && errno == EINTR)
            continue;
        if (r <= 0 || read(fd, buf + n, 1) != 1)
            return -1;
        if (buf[n] == '\n') {
            buf[n] = '\0';
            return 0;
        }
        n++;
    }
    return -1;
}

static int valid_user(const char *user) {
    size_t len = user ? strlen(user) : 0;
    return len > 0 && len <= 65 && strpbrk(user, " \t\r\n/") == NULL;
}

__attribute__((visibility("default"))) int pam_sm_authenticate(pam_handle_t *pamh, int flags, int argc, const char **argv) {
    const char *user = NULL;
    const void *pending = NULL;
    char line[LINE_MAX_LEN];
    int result = PAM_AUTHINFO_UNAVAIL;
    (void)argc;
    (void)argv;

    if (pam_get_user(pamh, &user, NULL) != PAM_SUCCESS || !valid_user(user))
        return PAM_AUTHINFO_UNAVAIL;
    /* sudo retries on the same handle after a typo. Do not scan again. */
    if (pam_get_data(pamh, PENDING, &pending) == PAM_SUCCESS && pending)
        return PAM_AUTHINFO_UNAVAIL;

    int fd = open_daemon();
    if (fd < 0)
        return PAM_AUTHINFO_UNAVAIL;
    snprintf(line, sizeof line, "AUTH %s\n", user);
    long long deadline = now_ms() + DEADLINE_AUTH * 1000LL;
    if (send_line(fd, line) != 0)
        goto out;

    while (read_line(fd, line, sizeof line, deadline) == 0) {
        if (strncmp(line, "MSG ", 4) == 0) {
            if (!(flags & PAM_SILENT) && pam_info(pamh, "%s", line + 4) != PAM_SUCCESS)
                break;
        } else if (strcmp(line, "OK") == 0) {
            pam_syslog(pamh, LOG_NOTICE, "face accepted for %s", user);
            result = PAM_SUCCESS;
            break;
        } else {
            if (strncmp(line, "NO ", 3) == 0) {
                char *token = strdup(line + 3);
                if (token && pam_set_data(pamh, PENDING, token, free_token) != PAM_SUCCESS)
                    free(token);
            }
            break;
        }
    }
out:
    close(fd);
    return result;
}

__attribute__((visibility("default"))) int pam_sm_setcred(pam_handle_t *pamh, int flags, int argc, const char **argv) {
    (void)pamh;
    (void)flags;
    (void)argc;
    (void)argv;
    /* Not PAM_IGNORE: after a `sufficient` success this hook decides pam_setcred. */
    return PAM_SUCCESS;
}

__attribute__((visibility("default"))) int pam_sm_acct_mgmt(pam_handle_t *pamh, int flags, int argc, const char **argv) {
    const char *user = NULL;
    const void *token = NULL;
    char line[LINE_MAX_LEN];
    (void)flags;
    (void)argc;
    (void)argv;

    if (pam_get_data(pamh, PENDING, &token) != PAM_SUCCESS || !token)
        return PAM_IGNORE;
    if (pam_get_user(pamh, &user, NULL) == PAM_SUCCESS && valid_user(user)) {
        int fd = open_daemon();
        if (fd >= 0) {
            snprintf(line, sizeof line, "CONFIRM %s %s\n", user, (const char *)token);
            if (send_line(fd, line) == 0)
                (void)read_line(fd, line, sizeof line, now_ms() + DEADLINE_CONFIRM * 1000LL);
            close(fd);
        }
    }
    pam_set_data(pamh, PENDING, NULL, NULL);
    return PAM_IGNORE;
}

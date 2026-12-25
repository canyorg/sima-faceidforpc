/* Runs the PAM module with a stand-in for libpam. Exit code 0: access granted. */
#include "../pam/pam_sima.c"
#include <stdarg.h>

static void *stored;
static void (*cleanup)(pam_handle_t *, void *, int);

int pam_get_user(pam_handle_t *h, const char **user, const char *prompt) {
    (void)h; (void)prompt;
    *user = "root";
    return PAM_SUCCESS;
}
int pam_get_item(const pam_handle_t *h, int type, const void **item) {
    (void)h;
    *item = type == PAM_RHOST ? getenv("RHOST") : getenv("SERVICE") ? getenv("SERVICE") : "sudo";
    return PAM_SUCCESS;
}
int pam_get_data(const pam_handle_t *h, const char *name, const void **data) {
    (void)h; (void)name;
    *data = stored;
    return stored ? PAM_SUCCESS : PAM_NO_MODULE_DATA;
}
int pam_set_data(pam_handle_t *h, const char *name, void *data,
                 void (*c)(pam_handle_t *, void *, int)) {
    (void)name;
    if (stored && cleanup)
        cleanup(h, stored, 0);
    stored = data;
    cleanup = c;
    return PAM_SUCCESS;
}
int pam_prompt(pam_handle_t *h, int style, char **answer, const char *fmt, ...) {
    char text[2048];
    va_list args;
    (void)h; (void)style; (void)answer;
    va_start(args, fmt);
    vsnprintf(text, sizeof text, fmt, args);
    va_end(args);
    return PAM_SUCCESS;
}
void pam_syslog(const pam_handle_t *h, int level, const char *fmt, ...) {
    (void)h; (void)level; (void)fmt;
}

int main(void) {
    static char handle;
    pam_handle_t *h = (pam_handle_t *)&handle;
#ifdef PRINT_LOCAL
    return !(service_name(h) && from_here(h));
#else
    int r = pam_sm_authenticate(h, 0, 0, NULL);
    pam_sm_acct_mgmt(h, 0, 0, NULL);
    if (stored && cleanup)
        cleanup(h, stored, 0);
    return r != PAM_SUCCESS;
#endif
}

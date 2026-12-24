CFLAGS ?= -O2 -g
HARDEN  = -std=gnu11 -Wall -Wextra -Werror -fPIC -fstack-protector-strong -D_FORTIFY_SOURCE=2 -fvisibility=hidden
PAM_DIR ?= $(firstword $(wildcard /usr/lib64/security /usr/lib/$(shell $(CC) -dumpmachine)/security /lib/security))

pam_sima.so: pam/pam_sima.c
	$(CC) $(CFLAGS) $(HARDEN) $(CPPFLAGS) \
		-shared -Wl,-z,relro,-z,now -o $@ $< -lpam

install-pam: pam_sima.so
	install -m 0755 pam_sima.so $(PAM_DIR)/pam_sima.so

test: pam_sima.so
	python3 -m pytest -q tests

clean:
	rm -f pam_sima.so

.PHONY: install-pam test clean

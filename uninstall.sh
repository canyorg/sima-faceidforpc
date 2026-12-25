#!/usr/bin/env bash
# Removes sima, including all face data.
set -uo pipefail
[[ $EUID -eq 0 ]] || { echo "Run: sudo ./uninstall.sh"; exit 1; }

# PAM first. If this fails, stop: the lines must not outlive the module.
for f in /etc/pam.d/*; do
    if grep -q pam_sima.so "$f"; then
        sima pam disable "$(basename "$f")" || { echo "Edit $f by hand, then retry."; exit 1; }
    fi
done
sima login-indicator disable
systemctl disable --now sima
rm -f /etc/systemd/system/sima.service
systemctl daemon-reload
rm -f /usr/lib64/security/pam_sima.so /usr/lib/*/security/pam_sima.so /usr/local/bin/sima
rm -f /usr/local/bin/sima-setup /usr/share/applications/io.github.canyorg.Sima.desktop \
    /usr/share/icons/hicolor/scalable/apps/io.github.canyorg.Sima.svg \
    /usr/share/polkit-1/actions/io.github.canyorg.sima.policy
rm -rf /usr/share/sima /usr/share/gnome-shell/extensions/sima@canyorg.github.io
rm -rf /opt/sima /etc/sima /var/lib/sima /var/lib/sima-models /run/sima
rm -f /etc/credstore.encrypted/sima.key /etc/pam.d/.*.before-sima
command -v semodule >/dev/null && semodule -r sima
echo "Removed."

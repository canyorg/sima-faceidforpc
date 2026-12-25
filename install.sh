#!/usr/bin/env bash
# Installs or updates sima. Does not touch PAM: you switch that on yourself.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

[[ $EUID -eq 0 ]] || { echo "Run: sudo ./install.sh"; exit 1; }
RECOGNIZER=arcface
[[ ${1:-} == --sface ]] && RECOGNIZER=sface

python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null || {
    command -v python3 >/dev/null && {
        echo "Sima needs Python 3.12 or newer: Ubuntu 24.04, Debian 13, Fedora 41 or later."; exit 1; }
}

echo "==> Build tools"
if command -v dnf >/dev/null; then
    dnf install -y -q gcc make pam-devel python3 python3-pip
elif command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq gcc make libpam0g-dev python3 python3-venv >/dev/null
else
    echo "Unknown distribution: install gcc, make, the PAM headers and python3-venv yourself."
fi

echo "==> Program (/opt/sima)"
install -d -m 0755 /opt/sima
python3 -m venv --clear /opt/sima/venv
/opt/sima/venv/bin/pip install -q --require-hashes --only-binary=:all: -r requirements.txt
SITE=$(/opt/sima/venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
install -d "$SITE/sima"
install -m 0644 sima/*.py "$SITE/sima/"
/opt/sima/venv/bin/python -m compileall -q "$SITE/sima"
cat > /opt/sima/venv/bin/sima <<'EOF'
#!/opt/sima/venv/bin/python -I
from sima.cli import main
main()
EOF
chmod 0755 /opt/sima/venv/bin/sima
sed 's/import main/import ui_helper/; s/^main()/ui_helper()/' /opt/sima/venv/bin/sima \
    > /opt/sima/venv/bin/sima-ui-helper
chmod 0755 /opt/sima/venv/bin/sima-ui-helper
ln -sf /opt/sima/venv/bin/sima /usr/local/bin/sima

if command -v gnome-shell >/dev/null; then
    echo "==> Setup window and on-screen indicator"
    if command -v dnf >/dev/null; then
        dnf install -y -q gjs gtk4 libadwaita
    elif command -v apt-get >/dev/null; then
        apt-get install -y -qq gjs gir1.2-gtk-4.0 gir1.2-adw-1 dconf-cli pkexec >/dev/null
    fi
    EXT=/usr/share/gnome-shell/extensions/sima@canyorg.github.io
    install -d "$EXT"
    install -m 0644 ui/extension/{extension.js,mark.js,metadata.json} "$EXT/"
    install -Dm 0644 ui/text.js /usr/share/sima/text.js
    install -m 0755 ui/sima-setup.js /usr/local/bin/sima-setup
    install -Dm 0644 ui/io.github.canyorg.Sima.desktop /usr/share/applications/io.github.canyorg.Sima.desktop
    install -Dm 0644 ui/io.github.canyorg.Sima.svg \
        /usr/share/icons/hicolor/scalable/apps/io.github.canyorg.Sima.svg
    install -Dm 0644 ui/io.github.canyorg.sima.policy \
        /usr/share/polkit-1/actions/io.github.canyorg.sima.policy
fi

echo "==> PAM module"
make -s clean
make -s install-pam

echo "==> Configuration"
install -d -m 0755 /etc/sima
if [[ ! -e /etc/sima/config.toml ]]; then
    install -m 0644 config.toml.example /etc/sima/config.toml
    [[ $RECOGNIZER == sface ]] && echo 'recognizer = "sface"' >> /etc/sima/config.toml
fi

echo "==> Models"
/usr/local/bin/sima download

echo "==> Template key"
KEY=/etc/credstore.encrypted/sima.key
if [[ ! -e $KEY ]]; then
    install -d -m 0700 /etc/credstore.encrypted
    # TPM plus host key when a TPM exists, else host key. Not bound to PCRs, so
    # firmware updates do not lock you out of your templates.
    head -c 32 /dev/urandom |
        systemd-creds encrypt --name=sima.key --with-key=auto --tpm2-pcrs= - "$KEY.new"
    chmod 0600 "$KEY.new"
    mv "$KEY.new" "$KEY"
fi

echo "==> Service"
if command -v getenforce >/dev/null && [[ $(getenforce) != Disabled ]]; then
    semodule -i selinux/sima.cil
    restorecon -R /opt/sima /etc/sima /etc/credstore.encrypted /usr/local/bin/sima
    restorecon -F "$(find /usr/lib64/security /usr/lib/*/security -name pam_sima.so 2>/dev/null | head -1)"
fi
install -m 0644 systemd/sima.service /etc/systemd/system/sima.service
systemctl daemon-reload
systemctl enable -q sima
systemctl restart sima

if command -v gnome-shell >/dev/null && [[ -n ${SUDO_USER:-} ]]; then
    sima indicator enable || true
fi

cat <<'EOF'

Installed. Next:
  sima-setup                          the Sima window (or: sudo sima enroll)
  sudo sima test                      watch the measurements
  sudo sima pam enable sudo           try it with sudo first (keep a root shell open)
  sudo sima pam enable gdm-password   then the login and lock screen

Log out and in once to load the on-screen indicator.
EOF

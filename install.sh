#!/usr/bin/env bash
# Installs or updates sima. Does not touch PAM: you switch that on yourself.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

[[ $EUID -eq 0 ]] || { echo "Run: sudo ./install.sh"; exit 1; }
RECOGNIZER=arcface
[[ ${1:-} == --sface ]] && RECOGNIZER=sface

echo "==> Build tools"
if command -v dnf >/dev/null; then
    dnf install -y -q gcc make pam-devel python3 python3-pip
elif command -v apt-get >/dev/null; then
    apt-get install -y -qq gcc make libpam0g-dev python3 python3-venv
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
ln -sf /opt/sima/venv/bin/sima /usr/local/bin/sima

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

cat <<'EOF'

Installed. Next:
  sudo sima enroll                    record your face
  sudo sima test                      watch the measurements
  sudo sima pam enable sudo           try it with sudo first (keep a root shell open)
  sudo sima pam enable gdm-password   then the login and lock screen
EOF

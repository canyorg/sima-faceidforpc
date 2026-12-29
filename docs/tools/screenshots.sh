#!/usr/bin/env bash
# Rebuilds docs/img. Needs gjs, GTK 4, libadwaita, gnome-shell, xvfb, xdotool, ImageMagick.
set -u
cd "$(dirname "$(readlink -f "$0")")/../.."
OUT=$PWD/docs/img
export SIMA_UI_DIR=$PWD/ui/extension SIMA_TEXT_DIR=$PWD/ui GSK_RENDERER=cairo GTK_A11Y=none LANG=C.UTF-8
export SIMA_HELPER="$(command -v python3) $PWD/docs/tools/fake_helper.py" SIMA_SETTINGS=/tmp/sima-shot.settings
export OUT
window() {
    cat > /tmp/sima-shot.sh <<'IN'
gjs -m ui/sima-setup.js 2>/dev/null &
sleep 4
for at in $CLICKS; do xdotool mousemove ${at/,/ } click 1; sleep 2; done
xdotool mousemove 5 719; sleep 1
import -window root -crop 520x700+0+0 +repage "$OUT/$NAME.$SHOT_LANG.png"
IN
    dbus-run-session xvfb-run -a -s "-screen 0 540x720x24" bash /tmp/sima-shot.sh >/dev/null 2>&1
}
for SHOT_LANG in en tr de ru; do
    export SHOT_LANG LANGUAGE=$SHOT_LANG
    echo '{"enrolled": 2, "extra": false, "posture": 5, "away": 20}' > $SIMA_SETTINGS
    export NAME=settings CLICKS="" SHOT=""; window
    echo '{"enrolled": 0, "posture": null, "away": null}' > $SIMA_SETTINGS
    export NAME=scan CLICKS="426,161 260,632" SHOT=scan; window
    export NAME=glasses CLICKS="426,161 260,632" SHOT=done; window
done

# The indicator, inside a headless GNOME Shell. Needs root and the installed extension.
cat > /tmp/sima-shot.sh <<'IN'
export XDG_RUNTIME_DIR=$HOME/run; mkdir -p -m 700 "$XDG_RUNTIME_DIR"
gsettings set org.gnome.shell enabled-extensions "['sima@canyorg.github.io']"
gsettings set org.gnome.desktop.notifications show-banners false
gnome-shell --headless --wayland --no-x11 --virtual-monitor 1000x600 --unsafe-mode >"$HOME/shell.log" 2>&1 &
sleep 40  # the countdown needs half a minute without input
gdbus call --session -d org.gnome.Shell -o /org/gnome/Shell -m org.gnome.Shell.Eval "Main.overview.hide()"
sleep 1
for lang in en tr de ru; do
    for key in look left glasses_off ok posture_low away; do
        python3 docs/tools/publish_state.py $key $lang; sleep 1.1
        gdbus call --session -d org.gnome.Shell.Screenshot -o /org/gnome/Shell/Screenshot \
            -m org.gnome.Shell.Screenshot.Screenshot false false "$HOME/$key.png"
        convert "$HOME/$key.png" -crop 560x100+220+40 +repage "$HOME/$key.png"
    done
    (cd "$HOME" && montage look.png left.png glasses_off.png ok.png posture_low.png away.png \
        -tile 2x3 -geometry +0+0 "$OUT/indicator.$lang.png")
done
IN
HOME=$(mktemp -d); export HOME
dbus-run-session bash /tmp/sima-shot.sh >/dev/null 2>&1
grep -A4 "JS ERROR" "$HOME/shell.log"

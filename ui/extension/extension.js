// Shows what the sima daemon is doing at the top of the screen, on the desktop,
// the lock screen and the login screen. It can lock the screen when
// the daemon reports that nobody is there. It can never unlock anything.

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {drawMark} from './mark.js';

const ICON = 44;
const HIDE_AFTER = {ok: 1200, fail: 3500, posture: 6000};  // ms
const BUSY = 30000;  // input this recent means somebody is there after all
const GIVE_UP_AFTER = 20000;                // if the daemon dies mid-scan

export default class SimaExtension extends Extension {
    enable() {
        const name = Main.sessionMode.isGreeter ? 'login' : `${new Gio.Credentials().get_unix_user()}`;
        this._path = GLib.build_filenamev(['/run/sima/ui', name]);
        this._seen = 0;
        this._state = 'scan';
        this._since = 0;

        this._pill = new St.BoxLayout({
            style: 'background-color: rgb(12,14,20); border-radius: 36px;' +
                   'padding: 12px 24px 12px 14px; spacing: 14px;',
            visible: false, opacity: 0, reactive: false,
        });
        this._icon = new St.DrawingArea({width: ICON, height: ICON});
        this._icon.connect('repaint', area => {
            const cr = area.get_context();
            const [width] = area.get_surface_size();
            drawMark(cr, width, this._state, (GLib.get_monotonic_time() - this._since) / 1e6);
            cr.$dispose();
        });
        this._label = new St.Label({
            y_align: Clutter.ActorAlign.CENTER,
            style: 'color: white; font-size: 15px; font-weight: 600;',
        });
        this._pill.add_child(this._icon);
        this._pill.add_child(this._label);
        Main.layoutManager.addTopChrome(this._pill);
        this._pill.connectObject('notify::width', () => this._place(), this);

        // Watching the file itself also works while it does not exist yet.
        this._monitor = Gio.File.new_for_path(this._path)
            .monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, null);
        this._monitor.connectObject('changed', () => this._read(), this);
        this._read();
    }

    disable() {
        this._monitor?.disconnectObject(this);
        this._monitor?.cancel();
        this._monitor = null;
        this._stopTimers();
        this._pill?.disconnectObject(this);
        this._pill?.destroy();
        this._pill = this._icon = this._label = null;
    }

    _stopTimers() {
        for (const name of ['_frameId', '_hideId', '_countId']) {
            if (this[name])
                GLib.source_remove(this[name]);
            this[name] = 0;
        }
    }

    _place() {
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        this._pill.set_position(
            Math.round(monitor.x + (monitor.width - this._pill.width) / 2),
            monitor.y + Main.panel.height + 24);
    }

    _read() {
        let data;
        try {
            const [, bytes] = GLib.file_get_contents(this._path);
            data = JSON.parse(new TextDecoder().decode(bytes));
        } catch {
            return;  // nothing published yet
        }
        const age = GLib.get_monotonic_time() / 1e6 - data.time;
        if (data.time === this._seen || age > 5)
            return;
        this._seen = data.time;
        if (data.state === 'away')
            this._countDown(data.text, data.lock_in);
        else if (data.text)
            this._show(data.state, data.text);
        else
            this._hide();
    }

    _countDown(text, seconds) {
        const idle = () => global.backend.get_core_idle_monitor().get_idletime();
        if (Main.sessionMode.isLocked || Main.sessionMode.isGreeter || idle() < BUSY)
            return;
        const start = GLib.get_monotonic_time();
        let left = seconds;
        this._show('away', `${text} (${left})`);
        this._countId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1000, () => {
            // Any key or mouse movement since the start keeps the screen open.
            if (idle() < (GLib.get_monotonic_time() - start) / 1000) {
                this._countId = 0;
                this._hide();
                return GLib.SOURCE_REMOVE;
            }
            this._label.text = `${text} (${--left})`;
            if (left > 0)
                return GLib.SOURCE_CONTINUE;
            this._countId = 0;
            this._hide();
            Main.screenShield?.lock(true);
            return GLib.SOURCE_REMOVE;
        });
    }

    _show(state, text) {
        this._stopTimers();
        if (state !== this._state || !this._pill.visible)
            this._since = GLib.get_monotonic_time();
        this._state = state;
        this._label.text = text;
        this._place();
        if (!this._pill.visible) {
            Main.uiGroup.set_child_above_sibling(this._pill, null);  // over the lock screen
            this._pill.show();
            this._pill.translation_y = -30;
        }
        this._pill.ease({
            opacity: 255, translation_y: 0, duration: 220,
            mode: Clutter.AnimationMode.EASE_OUT_CUBIC,
        });
        this._icon.queue_repaint();
        this._frameId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 33, () => {
            this._icon.queue_repaint();
            return GLib.SOURCE_CONTINUE;
        });
        this._hideId = GLib.timeout_add(GLib.PRIORITY_DEFAULT,
            HIDE_AFTER[state] ?? GIVE_UP_AFTER, () => {
                this._hideId = 0;
                this._hide();
                return GLib.SOURCE_REMOVE;
            });
    }

    _hide() {
        this._stopTimers();
        this._pill.ease({
            opacity: 0, translation_y: -30, duration: 200,
            mode: Clutter.AnimationMode.EASE_IN_CUBIC,
            onComplete: () => this._pill?.hide(),
        });
    }
}

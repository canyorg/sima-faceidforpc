#!/usr/bin/gjs -m
// The Sima window: face setup and the optional helpers. Runs as the user; the camera and the face data stay
// with the daemon, reached through a small root helper started by pkexec.

import Adw from 'gi://Adw?version=1';
import Gdk from 'gi://Gdk?version=4.0';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk?version=4.0';
import System from 'system';

const DIR = GLib.getenv('SIMA_UI_DIR') ??
    '/usr/share/gnome-shell/extensions/sima@canyorg.github.io';
const {drawMark} = await import(`file://${DIR}/mark.js`);
const {TEXT} = await import(`file://${GLib.getenv('SIMA_TEXT_DIR') ?? '/usr/share/sima'}/text.js`);
const HELPER = GLib.getenv('SIMA_HELPER')?.split(' ') ??
    ['pkexec', '/opt/sima/venv/bin/sima-ui-helper'];
const SETTINGS = GLib.getenv('SIMA_SETTINGS') ??
    `/run/sima/ui/${new Gio.Credentials().get_unix_user()}.settings`;

const T = TEXT[GLib.get_language_names()[0].slice(0, 2)] ?? TEXT.en;

const SIZE = 400;
const TICKS = 90;

/** The root helper. Asks for a password once, on the first command. */
class Helper {
    async send(command, onLine = () => {}) {
        while (this.busy)
            await this.busy;
        let free;
        this.busy = new Promise(resolve => (free = resolve));
        try {
            if (!this.input)
                await this.launch();
            await this.input.write_all_async(
                new TextEncoder().encode(`${command}\n`), GLib.PRIORITY_DEFAULT, null);
            for (;;) {
                const line = await this.readLine();
                if (line === null)
                    throw new Error('helper stopped');
                if (line === 'OK' || line === 'NO')
                    return line === 'OK';
                onLine(line);
            }
        } catch (e) {
            // Dropping both pipes ends the helper, which cancels a running scan.
            this.input?.close_async(GLib.PRIORITY_DEFAULT, null, null);
            this.output?.close_async(GLib.PRIORITY_DEFAULT, null, null);
            this.input = this.output = null;
            throw e;
        } finally {
            this.busy = null;
            free();
        }
    }

    async launch() {
        this.cancel = new Gio.Cancellable();
        const process = Gio.Subprocess.new(HELPER,
            Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE);
        this.output = new Gio.DataInputStream({base_stream: process.get_stdout_pipe()});
        if (await this.readLine() === null)
            throw new Error('helper did not start');
        this.input = process.get_stdin_pipe();
    }

    async readLine() {
        const [bytes] = await this.output.read_line_async(GLib.PRIORITY_DEFAULT, this.cancel);
        return bytes === null ? null : new TextDecoder().decode(bytes);
    }

    stop() {
        this.cancel?.cancel();
        if (!this.busy) {
            this.input?.close(null);  // the helper ends at end of input
            this.input = null;
        }
    }
}

class Main {
    constructor(app) {
        this.helper = new Helper();
        this.toasts = new Adw.ToastOverlay();
        this.nav = new Adw.NavigationView();
        this.toasts.child = this.nav;

        const page = new Adw.PreferencesPage();
        const face = new Adw.PreferencesGroup({title: T.face, description: T.faceSub});
        this.faceRow = new Adw.ActionRow();
        const mark = new Gtk.DrawingArea({
            content_width: 40, content_height: 40, margin_top: 10, margin_bottom: 10,
            valign: Gtk.Align.CENTER,
        });
        mark.set_draw_func((_, cr, w) => {
            drawMark(cr, w, 'scan', 0.3);
            cr.$dispose();
        });
        this.faceRow.add_prefix(mark);
        this.faceButton = new Gtk.Button({valign: Gtk.Align.CENTER, css_classes: ['pill']});
        this.faceButton.connect('clicked', () => {
            const setup = new Setup(this.helper, () => {
                this.nav.pop();
                this.refresh();
            });
            setup.page_.connect('hidden', () => {
                if (setup.scanning)
                    this.helper.stop();
            });
            this.nav.push(setup.page_);
        });
        this.faceRow.add_suffix(this.faceButton);
        face.add(this.faceRow);
        this.extra = new Adw.SwitchRow({title: T.extra, subtitle: T.extraSub});
        this.extra.connect('notify::active', () => this.set(`extra ${this.extra.active ? 'on' : 'off'}`));
        face.add(this.extra);

        const helpers = new Adw.PreferencesGroup({title: T.helpers, description: T.helpersSub});
        this.away = this.addHelper(helpers, 'away', T.away, T.awaySub, 20);
        this.posture = this.addHelper(helpers, 'posture', T.posture, T.postureSub, 5);
        page.add(face);
        page.add(helpers);

        const view = new Adw.ToolbarView({content: page});
        view.add_top_bar(new Adw.HeaderBar());
        this.nav.add(new Adw.NavigationPage({title: 'Sima', child: view}));
        this.window = new Adw.ApplicationWindow({
            application: app, title: 'Sima', content: this.toasts,
            default_width: 520, default_height: 700,
        });
        this.window.connect('close-request', () => {
            this.helper.stop();
            return false;
        });
        this.refresh();
        this.window.present();
    }

    addHelper(group, name, title, subtitle, minutes) {
        const row = new Adw.ExpanderRow({title, subtitle});
        const toggle = new Gtk.Switch({valign: Gtk.Align.CENTER});
        const spin = Adw.SpinRow.new_with_range(1, 120, 1);
        spin.title = T.every;
        spin.value = minutes;
        row.add_suffix(toggle);
        row.add_row(spin);
        group.add(row);
        const helper = {row, toggle, spin, name, minutes};
        toggle.connect('notify::active', () => this.change(helper));
        spin.connect('notify::value', () => {
            if (this.loading || !toggle.active)
                return;
            if (helper.wait)
                GLib.source_remove(helper.wait);
            helper.wait = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 900, () => {
                helper.wait = 0;
                this.change(helper);
                return GLib.SOURCE_REMOVE;
            });
        });
        return helper;
    }

    change({name, toggle, spin}) {
        return this.set(`${name} ${toggle.active ? `on ${spin.value}` : 'off'}`);
    }

    async set(command) {
        if (this.loading)
            return;
        let message = '';
        try {
            await this.helper.send(command, line => {
                if (line.startsWith('MSG '))
                    this.toast(message = line.slice(4).replace(/ {2}\(.*\)$/, ''));
            });
        } catch {
            this.toast(T.denied);
        }
        this.refresh();  // shows what the daemon really has, also after a failure
    }

    toast(title) {
        this.toasts.dismiss_all?.();
        this.toasts.add_toast(new Adw.Toast({title: GLib.markup_escape_text(title, -1), timeout: 4}));
    }

    refresh() {
        let data = null;
        try {
            const [, bytes] = GLib.file_get_contents(SETTINGS);
            data = JSON.parse(new TextDecoder().decode(bytes));
        } catch {
            // Nothing published yet: nobody has set anything up.
        }
        const running = data !== null || GLib.file_test('/run/sima/ui', GLib.FileTest.IS_DIR);
        const enrolled = data?.enrolled ?? 0;
        this.faceRow.title = enrolled ? T.looks(enrolled) : running ? T.none : T.unavailable;
        this.faceButton.label = enrolled ? T.again : T.setUp;
        this.faceButton.css_classes = enrolled ? ['pill'] : ['pill', 'suggested-action'];
        this.loading = true;
        this.extra.sensitive = enrolled > 0;
        this.extra.active = data?.extra ?? false;
        for (const helper of [this.away, this.posture]) {
            const minutes = data?.[helper.name] ?? null;
            helper.toggle.active = minutes !== null;
            helper.row.expanded = minutes !== null;
            if (minutes !== null)
                helper.spin.value = minutes;
        }
        this.loading = false;
    }
}

class Setup {
    constructor(helper, onDone) {
        this.helper = helper;
        this.onDone = onDone;
        this.sectors = [];
        this.lit = new Array(TICKS).fill(0);
        this.mark = 'scan';
        this.since = GLib.get_monotonic_time();

        this.area = new Gtk.DrawingArea({
            content_width: SIZE, content_height: SIZE, halign: Gtk.Align.CENTER,
        });
        this.area.set_draw_func((_, cr, w, h) => {
            this.draw(cr, w, h);
            cr.$dispose();
        });
        this.heading = new Gtk.Label({css_classes: ['title-2'], wrap: true, justify: Gtk.Justification.CENTER});
        this.body = new Gtk.Label({css_classes: ['body', 'dim-label'], wrap: true, justify: Gtk.Justification.CENTER});
        // A fixed height keeps the circle in place while the texts change.
        const texts = new Gtk.Box({
            orientation: Gtk.Orientation.VERTICAL, spacing: 8, height_request: 110,
        });
        texts.append(this.heading);
        texts.append(this.body);
        this.primary = new Gtk.Button({css_classes: ['pill', 'suggested-action']});
        this.secondary = new Gtk.Button({css_classes: ['pill']});
        const buttons = new Gtk.Box({spacing: 12, halign: Gtk.Align.CENTER, height_request: 48});
        buttons.append(this.secondary);
        buttons.append(this.primary);
        this.primary.connect('clicked', () => this.onPrimary?.());
        this.secondary.connect('clicked', () => this.onSecondary?.());

        const box = new Gtk.Box({
            orientation: Gtk.Orientation.VERTICAL, spacing: 20,
            margin_top: 8, margin_bottom: 28, margin_start: 28, margin_end: 28,
        });
        box.append(this.area);
        box.append(texts);
        box.append(buttons);
        const view = new Adw.ToolbarView({content: box});
        view.add_top_bar(new Adw.HeaderBar({show_title: false}));
        this.page_ = new Adw.NavigationPage({title: T.title, child: view});
        this.area.add_tick_callback(() => {
            this.area.queue_draw();
            return GLib.SOURCE_CONTINUE;
        });
        this.page(T.title, T.intro, [T.start, () => this.scan('default')]);
    }

    page(heading, body, primary = null, secondary = null) {
        this.heading.label = heading;
        this.body.label = body;
        for (const [button, action, slot] of [
            [this.primary, primary, 'onPrimary'], [this.secondary, secondary, 'onSecondary']]) {
            button.visible = action !== null;
            button.label = action?.[0] ?? '';
            this[slot] = action?.[1];
        }
    }

    setMark(mark) {
        this.mark = mark;
        this.since = GLib.get_monotonic_time();
    }

    async scan(label) {
        this.label = label;
        this.pixbuf = null;
        this.sectors = [];
        this.lastMessage = '';
        this.setMark('scan');
        this.page(T.starting, '');
        let ok = false;
        this.scanning = true;
        try {
            ok = await this.helper.send(`scan ${label}`, line => {
                if (line.startsWith('EVT '))
                    this.event(JSON.parse(line.slice(4)));
                else if (line.startsWith('MSG '))
                    this.heading.label = this.lastMessage = line.slice(4);
            });
        } catch {
            this.lastMessage = this.pixbuf ? '' : T.denied;
        }
        this.scanning = false;
        this.end(ok, this.lastMessage);
    }

    event({frame, progress}) {
        if (progress)
            this.sectors = progress;
        if (frame) {
            const loader = new GdkPixbuf.PixbufLoader();
            loader.write(GLib.base64_decode(frame));
            loader.close();
            this.pixbuf = loader.get_pixbuf();
        }
    }

    end(ok, message) {
        this.pixbuf = null;
        this.setMark(ok ? 'ok' : 'fail');
        if (!ok)
            this.page(T.failed, message, [T.retry, () => this.scan(this.label)]);
        else if (this.label === 'default')
            this.page(T.glasses, T.glassesText, [T.scanGlasses, () => this.scan('glasses')],
                [T.finish, () => this.finish()]);
        else
            this.finish();
    }

    finish() {
        this.page(T.done, '', [T.close, () => this.onDone()]);
    }

    draw(cr, w, h) {
        const cx = w / 2, cy = h / 2, inner = 150;
        cr.save();
        cr.arc(cx, cy, inner, 0, 2 * Math.PI);
        cr.clip();
        if (this.pixbuf) {
            const scale = 2 * inner / this.pixbuf.get_width();
            cr.translate(cx - inner, cy - inner);
            cr.scale(scale, scale);
            Gdk.cairo_set_source_pixbuf(cr, this.pixbuf, 0, 0);
            cr.paint();
        } else {
            cr.setSourceRGBA(0.07, 0.08, 0.11, 1);
            cr.paint();
            cr.translate(cx - 60, cy - 60);
            drawMark(cr, 120, this.mark, (GLib.get_monotonic_time() - this.since) / 1e6);
        }
        cr.restore();

        // Sectors run from the user's right to the left, just like the turn, so
        // the ring fills across the circle in the direction the head moves.
        cr.setLineCap(1);
        cr.setLineWidth(4);
        const n = this.sectors.length;
        for (let i = 0; i < TICKS; i++) {
            const angle = 2 * Math.PI * i / TICKS;
            const across = (1 - Math.cos(angle)) / 2;  // 0 at the right edge
            const target = n ? this.sectors[Math.min(n - 1, Math.floor(across * n))] : 0;
            this.lit[i] += (target - this.lit[i]) * 0.15;
            const lit = this.lit[i], outer = 170 + 16 * lit;
            cr.setSourceRGBA(0.55 - 0.13 * lit, 0.58 + 0.32 * lit, 0.62 - 0.02 * lit, 0.35 + 0.65 * lit);
            cr.moveTo(cx + 162 * Math.cos(angle), cy + 162 * Math.sin(angle));
            cr.lineTo(cx + outer * Math.cos(angle), cy + outer * Math.sin(angle));
            cr.stroke();
        }
    }
}

Gio._promisify(Gio.DataInputStream.prototype, 'read_line_async', 'read_line_finish');
Gio._promisify(Gio.OutputStream.prototype, 'write_all_async', 'write_all_finish');

const app = new Adw.Application({application_id: 'io.github.canyorg.Sima'});
app.connect('activate', () => {
    if (!app.main)
        app.main = new Main(app);
    app.main.window.present();
});
System.exit(await app.runAsync([System.programInvocationName, ...ARGV]));

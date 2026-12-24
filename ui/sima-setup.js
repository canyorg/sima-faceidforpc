#!/usr/bin/gjs -m
// Guided face enrollment. Runs as the user; the camera and the face data stay
// with the daemon, reached through a small root helper started by pkexec.

import Adw from 'gi://Adw?version=1';
import Gdk from 'gi://Gdk?version=4.0';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Gtk from 'gi://Gtk?version=4.0';
import System from 'system';

const EXTENSION = '/usr/share/gnome-shell/extensions/sima@canyorg.github.io';
const {drawMark} = await import(
    `file://${GLib.getenv('SIMA_UI_DIR') ?? EXTENSION}/mark.js`);
const HELPER = GLib.getenv('SIMA_HELPER')?.split(' ') ??
    ['pkexec', '/opt/sima/venv/bin/sima-ui-helper'];

const TEXT = {
    en: {
        title: 'Set up face unlock',
        intro: 'Take off your glasses and look at the camera.\nYou will turn your head from right to left.',
        start: 'Start', starting: 'Waiting for permission…',
        glasses: 'Do you wear glasses?',
        glassesText: 'Put them on for a second scan, so you are recognized both ways.',
        scanGlasses: 'Scan with glasses', finish: 'Finish',
        done: 'Your face is saved', close: 'Close', retry: 'Try again', failed: 'Not finished',
        denied: 'Permission was not granted.',
    },
    tr: {
        title: 'Yüz tanımayı ayarla',
        intro: 'Gözlüğünü çıkar ve kameraya bak.\nBaşını sağdan sola doğru çevireceksin.',
        start: 'Başla', starting: 'İzin bekleniyor…',
        glasses: 'Gözlük kullanıyor musun?',
        glassesText: 'Gözlüğünü tak, bir de öyle tarayalım. İki halini de tanısın.',
        scanGlasses: 'Gözlükle tara', finish: 'Bitir',
        done: 'Yüzün kaydedildi', close: 'Kapat', retry: 'Tekrar dene', failed: 'Tamamlanamadı',
        denied: 'İzin verilmedi.',
    },
    de: {
        title: 'Gesichtserkennung einrichten',
        intro: 'Brille abnehmen und in die Kamera schauen.\nDu drehst den Kopf von rechts nach links.',
        start: 'Starten', starting: 'Warte auf Berechtigung…',
        glasses: 'Trägst du eine Brille?',
        glassesText: 'Setz sie für einen zweiten Scan auf, damit beides erkannt wird.',
        scanGlasses: 'Mit Brille scannen', finish: 'Fertig',
        done: 'Dein Gesicht ist gespeichert', close: 'Schließen', retry: 'Wiederholen',
        failed: 'Nicht abgeschlossen', denied: 'Berechtigung nicht erteilt.',
    },
};
const lang = GLib.get_language_names()[0].slice(0, 2);
const T = TEXT[lang] ?? TEXT.en;

const SIZE = 400;
const TICKS = 90;

class Setup {
    constructor(app) {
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
        this.window = new Adw.ApplicationWindow({
            application: app, title: T.title, content: view, resizable: false, default_width: 480,
        });
        this.window.connect('close-request', () => {
            this.closing = true;
            this.input?.close(null);  // the helper stops at end of input
            return false;
        });
        this.area.add_tick_callback(() => {
            this.area.queue_draw();
            return GLib.SOURCE_CONTINUE;
        });
        this.page(T.title, T.intro, [T.start, () => this.scan('default')]);
        this.window.present();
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
        try {
            if (!this.input)
                await this.launch();
            await this.input.write_all_async(
                new TextEncoder().encode(`scan ${label}\n`), GLib.PRIORITY_DEFAULT, null);
        } catch {
            this.input = null;
            this.end(false, T.denied);
        }
    }

    async launch() {
        const process = Gio.Subprocess.new(HELPER,
            Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE);
        const output = new Gio.DataInputStream({base_stream: process.get_stdout_pipe()});
        const [ready] = await output.read_line_async(GLib.PRIORITY_DEFAULT, null);
        if (ready === null)
            throw new Error('helper did not start');
        this.input = process.get_stdin_pipe();
        this.listen(output).catch(logError);
    }

    async listen(output) {
        const decoder = new TextDecoder();
        for (;;) {
            const [bytes] = await output.read_line_async(GLib.PRIORITY_DEFAULT, null);
            if (this.closing)
                return;
            if (bytes === null) {
                this.input = null;
                if (this.pixbuf)
                    this.end(false, '');
                return;
            }
            const line = decoder.decode(bytes);
            if (line.startsWith('EVT '))
                this.event(JSON.parse(line.slice(4)));
            else if (line.startsWith('MSG '))
                this.heading.label = this.lastMessage = line.slice(4);
            else
                this.end(line === 'OK', this.lastMessage);
        }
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
        this.page(T.done, '', [T.close, () => this.window.close()]);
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
    if (!app.setup)
        app.setup = new Setup(app);
    app.setup.window.present();
});
System.exit(await app.runAsync([System.programInvocationName, ...ARGV]));

// Sima's indicator: a smiling face inside three arcs. Drawn with cairo so that the
// shell extension and the setup window share it.

export const COLORS = {
    scan: [0.55, 0.95, 0.55],
    left: [0.55, 0.95, 0.55],
    right: [0.55, 0.95, 0.55],
    ok: [0.55, 0.95, 0.55],
    posture: [1.0, 0.82, 0.35],
    away: [1.0, 0.82, 0.35],
    fail: [1.0, 0.66, 0.30],
};

const TAU = 2 * Math.PI;

function drawEyes(cr, x, open) {
    for (const side of [-1, 1]) {
        cr.save();
        cr.translate(x + side * 12, -11);
        cr.scale(1, open);
        cr.arc(0, 0, 5.5, 0, TAU);
        cr.restore();
        cr.fill();
    }
}

/** A crescent: thick in the middle, pointed at the corners. */
function drawSmile(cr, x) {
    cr.setLineWidth(2.5);  // rounds the corners off
    cr.moveTo(x - 23, 6);
    cr.curveTo(x - 13, 17, x + 13, 17, x + 23, 6);
    cr.curveTo(x + 15, 29, x - 15, 29, x - 23, 6);
    cr.closePath();
    cr.fillPreserve();
    cr.stroke();
}

/** Draw into a size x size box. `t` is seconds since the state began. */
export function drawMark(cr, size, state, t) {
    const [r, g, b] = COLORS[state] ?? COLORS.scan;
    cr.save();
    cr.scale(size / 100, size / 100);
    cr.translate(50, 50);
    cr.setLineCap(1);   // round
    cr.setLineJoin(1);
    cr.setLineWidth(6);

    // Arcs: turning while looking, closing into a circle when done.
    const settled = state === 'ok' || state === 'fail';
    const closing = settled ? Math.min(1, t / 0.25) : 0;
    const gap = 0.55 * (1 - closing);
    const spin = settled ? 0 : t * 1.6;
    cr.setSourceRGBA(r, g, b, 1);
    for (let i = 0; i < 3; i++) {
        const from = spin + i * TAU / 3 + gap / 2;
        cr.newSubPath();
        cr.arc(0, 0, 44, from, from + TAU / 3 - gap);
        cr.stroke();
    }

    if (state === 'ok') {
        const p = Math.min(1, t / 0.3);
        cr.setLineWidth(8);
        cr.moveTo(-18, 2);
        const first = Math.min(1, p / 0.4), second = Math.max(0, (p - 0.4) / 0.6);
        cr.lineTo(-18 + 12 * first, 2 + 13 * first);
        if (second > 0)
            cr.lineTo(-6 + 26 * second, 15 - 28 * second);
        cr.stroke();
    } else if (state === 'fail') {
        // A straight mouth and a short shake of the head.
        const shake = t < 0.5 ? 5 * Math.sin(t * 38) * (1 - t / 0.5) : 0;
        drawEyes(cr, shake, 1);
        cr.moveTo(shake - 15, 15);
        cr.lineTo(shake + 15, 15);
        cr.stroke();
    } else if (state === 'away') {
        // A padlock that snaps shut.
        const open = Math.max(0, 1 - Math.max(0, t - 0.4) / 0.25) * 8;
        cr.rectangle(-16, -2, 32, 24);
        cr.fillPreserve();
        cr.stroke();
        cr.newSubPath();
        cr.arc(0, -8 - open, 10, Math.PI, TAU);
        cr.lineTo(10, -4 - open);
        cr.moveTo(-10, -8 - open);
        cr.lineTo(-10, -2);
        cr.stroke();
    } else if (state === 'posture') {
        // Slumped, then sitting up, over and over.
        const up = Math.min(1, Math.max(0, (t % 2 - 0.4) / 0.5));
        cr.save();
        cr.translate(0, 13 * (1 - up) - 1);
        cr.rotate(0.25 * (1 - up));
        cr.scale(0.85, 0.85);
        drawEyes(cr, 0, 1);
        drawSmile(cr, 0);
        cr.restore();
    } else {
        // The user's own left is also the left side of the screen.
        const side = state === 'left' ? -1 : state === 'right' ? 1 : 0;
        const turn = side * (0.5 - 0.5 * Math.cos(t * 4));
        const blink = !side && t % 2.6 > 2.45 ? 0.15 : 1;
        drawEyes(cr, turn * 13, blink);
        drawSmile(cr, turn * 9);
    }
    cr.restore();
}

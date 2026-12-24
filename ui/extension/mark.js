// Sima's indicator: a person inside three arcs. Drawn with cairo so that the
// shell extension and the setup window share it.

export const COLORS = {
    scan: [0.45, 0.72, 1.0],
    left: [0.45, 0.72, 1.0],
    right: [0.45, 0.72, 1.0],
    ok: [0.42, 0.90, 0.60],
    fail: [1.0, 0.66, 0.30],
};

const TAU = 2 * Math.PI;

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
        cr.setLineWidth(8);
        cr.moveTo(0, -20);
        cr.lineTo(0, 4);
        cr.stroke();
        cr.arc(0, 19, 5, 0, TAU);
        cr.fill();
    } else {
        // The user's own left is also the left side of the screen.
        const side = state === 'left' ? -1 : state === 'right' ? 1 : 0;
        const sway = side * 7 * (0.5 - 0.5 * Math.cos(t * 4));
        cr.arc(sway, -9, 11, 0, TAU);
        cr.fill();
        cr.newSubPath();
        cr.arc(sway / 3, 27, 20, Math.PI, TAU);
        cr.closePath();
        cr.fill();
        if (side) {
            cr.setLineWidth(5);
            cr.moveTo(side * 23, -16);
            cr.lineTo(side * 31, -8);
            cr.lineTo(side * 23, 0);
            cr.stroke();
        }
    }
    cr.restore();
}

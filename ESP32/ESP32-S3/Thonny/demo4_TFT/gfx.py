"""
gfx.py — 补上 MicroPython 内置 framebuf 没有的图元

内置 framebuf 只有这几样：fill / fill_rect / pixel / hline / vline / line /
rect / text / blit / scroll。**没有 circle 和 fill_circle** —— 那两个是
adafruit_framebuf / CircuitPython 的 API，MicroPython 里没有。

这里用最老最稳的四个原语（pixel / hline / vline / fill_rect）自己实现，
所以不依赖任何固件版本的可选方法。ellipse 和 poly 虽然在文档里有，
但不同构建不一定齐全，一并自己实现，省得再踩一次差异。

坐标约定与 framebuf 一致：x 向右、y 向下，(x0, y0) 是圆心/中心。
"""


def _isqrt(n):
    """整数平方根。屏幕半径只有几十到几百，线性逼近就够，且不引入浮点误差。"""
    if n <= 0:
        return 0
    x = 0
    while (x + 1) * (x + 1) <= n:
        x += 1
    return x


def circle(fb, x0, y0, r, c):
    """画圆的轮廓（中点法）。r 为半径。"""
    if r <= 0:
        return
    rr = r * r
    # 纵向逐行取两条 x，再横向逐列取两条 y，两遍并集保证轮廓不断线
    for dy in range(-r, r + 1):
        dx = _isqrt(rr - dy * dy)
        fb.pixel(x0 + dx, y0 + dy, c)
        fb.pixel(x0 - dx, y0 + dy, c)
    for dx in range(-r, r + 1):
        dy = _isqrt(rr - dx * dx)
        fb.pixel(x0 + dx, y0 + dy, c)
        fb.pixel(x0 + dx, y0 - dy, c)


def fill_circle(fb, x0, y0, r, c):
    """画实心圆。逐行 hline 填充，每行右端半径用增量法求，避免开方。"""
    if r <= 0:
        return
    rr = r * r
    for dy in range(-r, r + 1):
        dx = 0
        while (dx + 1) * (dx + 1) + dy * dy <= rr:
            dx += 1
        fb.hline(x0 - dx, y0 + dy, 2 * dx + 1, c)


def ellipse(fb, x0, y0, xr, yr, c, f=False):
    """椭圆。xr / yr 是横纵半轴；f=True 画实心。"""
    if xr <= 0 or yr <= 0:
        return
    xr2 = xr * xr
    yr2 = yr * yr
    for dx in range(-xr, xr + 1):
        t = xr2 - dx * dx
        dy = _isqrt(t * yr2 // xr2) if t > 0 else 0
        if f:
            fb.vline(x0 + dx, y0 - dy, 2 * dy + 1, c)
        else:
            fb.pixel(x0 + dx, y0 - dy, c)
            fb.pixel(x0 + dx, y0 + dy, c)


def poly(fb, x, y, coords, c, f=False):
    """多边形。coords 是相对坐标序列 (x1, y1, x2, y2, ...)，f=True 实心。

    实心用扫描线奇偶填充，交点横坐标放大 256 倍做整数插值，不引入浮点。
    """
    n = len(coords) // 2
    if n < 2:
        return
    xs_pts = []
    ys_pts = []
    for i in range(n):
        xs_pts.append(x + coords[i * 2])
        ys_pts.append(y + coords[i * 2 + 1])

    if not f:
        for i in range(n):
            j = (i + 1) % n
            fb.line(xs_pts[i], ys_pts[i], xs_pts[j], ys_pts[j], c)
        return

    for yy in range(min(ys_pts), max(ys_pts) + 1):
        hits = []
        for i in range(n):
            j = (i + 1) % n
            y0, y1 = ys_pts[i], ys_pts[j]
            if y0 == y1:
                continue
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                x0, x1 = xs_pts[i], xs_pts[j]
                # 交点在内部按 1/256 精度存：x0 也要先放大 256 倍，
                # 否则下面 //256 会把整条边压回 0 附近。
                hits.append(x0 * 256 + ((yy - y0) * (x1 - x0) * 256) // (y1 - y0))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            a = hits[i] // 256
            b = hits[i + 1] // 256
            if b < a:
                a, b = b, a
            fb.hline(a, yy, b - a + 1, c)

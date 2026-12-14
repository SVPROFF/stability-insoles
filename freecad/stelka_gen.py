# Генератор стельки для FreeCAD (вручную: Macros -> stelka_gen -> Execute,
# или через freecad-mcp: execute_code). Читает design.json рядом с собой
# и строит параметрическое тело: контур-сплайн -> стенки -> верхняя поверхность.
# Экспорт: stelka.stl / stelka.step в той же папке.
import os, json, math
import FreeCAD as App
import Part
from FreeCAD import Vector

DOC_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(DOC_DIR, '..', 'design.json')

with open(JSON_PATH, 'r', encoding='utf-8') as f:
    D = json.load(f)

P = D['parameters']
FOOT = D['foot']
LEN = FOOT['lengthMM']
WID = FOOT['widthMM']

# ── Контур: контрольные точки design.json -> интерполяция по y ──────────
# (те же точки, что рисует конфигуратор; x<0 — медиальный край правой стопы)
CTRL = [(c['x'], c['y']) for c in FOOT['contourControlPoints']]
if FOOT.get('side') == 'Left':
    CTRL = [(-x, y) for x, y in CTRL]  # зеркало: у левой стопы медиальный край x>0
MED = 1 if FOOT.get('side') != 'Left' else -1  # медиальная половина: x*MED < 0
N = len(CTRL)

# центростремительный Catmull-Rom — та же математика, что в конфигураторе (catmull в HTML):
# узлы по корню из длины хорды, de Casteljau по неравномерным узлам
def _knot(a, b):
    d = math.hypot(b[0]-a[0], b[1]-a[1]) ** 0.5
    return d if d > 1e-6 else 1e-6

def contour_points(step_mm=1.0):
    pts = []
    for i in range(N):
        p0, p1 = CTRL[(i-1) % N], CTRL[i]
        p2, p3 = CTRL[(i+1) % N], CTRL[(i+2) % N]
        seg = max(2, int(math.hypot(p2[0]-p1[0], p2[1]-p1[1]) / step_mm))
        t0, t1 = 0.0, _knot(p0, p1)
        t2, t3 = t1 + _knot(p1, p2), t1 + _knot(p1, p2) + _knot(p2, p3)
        for j in range(seg):
            t = t1 + (t2 - t1) * j / seg
            def L(a, b, ta, tb):
                return a if (tb - ta) < 1e-6 else a + (b - a) * (t - ta) / (tb - ta)
            a1x, a1y = L(p0[0], p1[0], t0, t1), L(p0[1], p1[1], t0, t1)
            a2x, a2y = L(p1[0], p2[0], t1, t2), L(p1[1], p2[1], t1, t2)
            a3x, a3y = L(p2[0], p3[0], t2, t3), L(p2[1], p3[1], t2, t3)
            pts.append((L(L(a1x, a2x, t0, t2), L(a2x, a3x, t1, t3), t1, t2),
                        L(L(a1y, a2y, t0, t2), L(a2y, a3y, t1, t3), t1, t2)))
    return pts

CONTOUR = contour_points()
YS = [p[1] for p in CONTOUR]
Y_MIN, Y_MAX = min(YS), max(YS)
H_TOTAL = Y_MAX - Y_MIN

def xs_at(y):
    """Пересечение контура с горизонталью y -> (x_med, x_lat) или None."""
    found = []
    n = len(CONTOUR)
    for i in range(n):
        a, b = CONTOUR[i], CONTOUR[(i+1) % n]
        if (a[1] <= y < b[1]) or (b[1] <= y < a[1]):
            t = (y - a[1]) / (b[1] - a[1])
            found.append(a[0] + t * (b[0] - a[0]))
    if len(found) < 2:
        return None
    return min(found), max(found)

# ── Высота верхней поверхности (та же математика, что в конфигураторе) ──
ARCH = P['arch']; AS = P['arch']['startFrac']; AE = P['arch']['endFrac']
CUP = P['heelCup']['depthMM']
BASE = P['baseThicknessMM']
MET = P['metPad']
ER = P.get('edgeRampMM') or 0.0
ER_MED = ER if P.get('edgeRampMedialMM') is None else P['edgeRampMedialMM']
ER_LAT = ER if P.get('edgeRampLateralMM') is None else P['edgeRampLateralMM']
# posting/skive/подъём пятки — та же свёртка, что paramsForSide в конфигураторе
PO = ((P.get('postingVarusMM') or 0) + (P.get('postingValgusMM') or 0)
      + (P.get('heelLiftMM') or 0) * 0.5 + (P.get('heelSkiveMedialMM') or 0)
      - (P.get('heelSkiveLateralMM') or 0))
SK = (P.get('forefootSkiveMedialMM') or 0) - (P.get('forefootSkiveLateralMM') or 0)

def top_height(y01, x):
    xc = x / (WID / 2)  # контур центрирован около 0 — приближение поперечной координаты
    h = BASE
    if AS < y01 < AE:
        h += ARCH['heightMM'] * math.sin(math.pi * (y01 - AS) / (AE - AS))
    h += CUP * math.exp(-(((y01 - 0.13) / 0.11) ** 2))
    h += (ER_MED if x * MED < 0 else ER_LAT) * (abs(xc) ** 3)  # бортик: мед./лат. раздельно
    xm = max(0.0, -(x * MED) / (WID / 2))  # >0 на медиальной половине
    if PO:
        h += abs(PO) * 0.5 * xm * (1.0 if AS < y01 < AE else 0.3)
    if SK:
        h += abs(SK) * xm * 0.6
    if MET['present']:
        ym = MET['positionFrac']
        rm = MET['radiusMM'] / LEN
        if abs(y01 - ym) < rm:
            # подушка только в переднем отделе (медиальная половина)
            if x * MED < 0:
                h += MET['thicknessMM'] * math.cos(math.pi * (y01 - ym) / (2 * rm)) ** 2
    w = P.get('wedge')
    if w:
        s = (w['lengthStartMM']) / LEN; e = (w['lengthEndMM']) / LEN
        if s < y01 < e:
            h += w['medialHeightMM'] * math.sin(math.pi * (y01 - s) / (e - s)) * (0.5 + 0.5 * (-x * MED / (WID/2)))
    return h

# ── Построение тела: база + колонны верхней поверхности ────────────────
doc = App.newDocument('Stelka')

# Основание: плита по контуру
face_pts = [Vector(x, y, 0) for x, y in CONTOUR] + [Vector(CONTOUR[0][0], CONTOUR[0][1], 0)]
base_wire = Part.makePolygon(face_pts)
base_face = Part.Face(base_wire)
solid = base_face.extrude(Vector(0, 0, BASE))  # базовая плита толщиной BASE

# Верхняя поверхность: добавляем материал колоннами по сетке (быстро и надёжно)
GRID = 3.0  # мм
y = Y_MIN
while y < Y_MAX:
    r = xs_at(y)
    if r:
        xm, xl = r
        x = xm
        while x <= xl:
            y01 = (y - Y_MIN) / H_TOTAL
            h = top_height(y01, x)
            if h > BASE + 0.05:
                col = Part.makeBox(GRID*1.02, GRID*1.02, h - BASE, Vector(x - GRID/2, y - GRID/2, BASE))
                solid = solid.fuse(col)
            x += GRID
    y += GRID

# колонны 3x3 мм у края торчат за контур — срезаем всё вне призмы контура
solid = solid.common(base_face.extrude(Vector(0, 0, 100)))

# Разрез полустельки
cut_frac = P.get('cutFrac')
if cut_frac:
    y_cut = Y_MIN + H_TOTAL * cut_frac
    box = Part.makeBox(400, 200, 60, Vector(-200, y_cut, -10))
    solid = solid.cut(box)

# Перфорация: сквозные вертикальные отверстия d=3 мм в переднем отделе или по всей длине
PERF = P.get('perforation')
if PERF in ('fore', 'all'):
    y0 = Y_MIN if PERF == 'all' else Y_MIN + H_TOTAL * 0.55
    y1 = Y_MAX - H_TOTAL * 0.02
    y = y0
    while y < y1:
        r = xs_at(y)
        if r:
            xm, xl = r
            step = 6.0
            x = xm + step
            while x < xl - step/2:
                cyl = Part.makeCylinder(1.5, 100, Vector(x, y, -1))  # 100 мм — сквозь свод и гребень чашки
                solid = solid.cut(cyl)
                x += step
        y += 6.0

doc.addObject('Part::Feature', 'Stelka').Shape = solid
doc.recompute()

out_stl = os.path.join(DOC_DIR, 'stelka.stl')
out_step = os.path.join(DOC_DIR, 'stelka.step')
import Mesh
Mesh.Mesh(solid.tessellate(0.3)).write(out_stl)
solid.exportStep(out_step)
print('OK: %s (%d граней) -> %s' % (out_stl, len(solid.Faces), out_step))

# Генератор стельки для FreeCAD (вручную: Macros -> stelka_gen -> Execute,
# или через freecad-mcp: execute_code). Читает design.json рядом с собой
# (или ../design.json) и строит параметрическое тело: контур-сплайн ->
# стенки -> верхняя поверхность. Экспорт: stelka.stl / stelka.step.
#
# Геометрия синхронизирована с веб-конфигуратором (StabilityConfigurator.html)
# и калибрована под печатный движок InsoleForge.Cli (оракул; зонды P0–P8,
# tests/probe_cli.py, 2026-12-14): инсет контура, кольцевая чашка пятки,
# масштабы свода/чашки/скосов PARITY_* — те же, что const PARITY в JS.
import os
import json
import math

import FreeCAD as App
import Part
import Mesh
from FreeCAD import Vector

DOC_DIR = os.path.dirname(os.path.abspath(__file__))
CANDIDATES = [
    os.path.join(DOC_DIR, 'design.json'),
    os.path.join(DOC_DIR, '..', 'design.json'),
]
JSON_PATH = next((p for p in CANDIDATES if os.path.exists(p)), None)
if JSON_PATH is None:
    raise SystemExit('design.json не найден: положите его рядом со скриптом '
                     'или в корень проекта (%s)' % os.path.dirname(DOC_DIR))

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
MED = 1 if FOOT.get('side') != 'Left' else -1  # медиальная половина: xc*MED < 0
N = len(CTRL)

# центростремительный Catmull-Rom — та же математика, что в конфигураторе (catmull в HTML):
# узлы по корню из длины хорды, de Casteljau по неравномерным узлам
def _knot(a, b):
    d = math.hypot(b[0] - a[0], b[1] - a[1]) ** 0.5
    return d if d > 1e-6 else 1e-6


def _catmull_points(ctrl, step_mm=1.0):
    pts = []
    for i in range(N):
        p0, p1 = ctrl[(i - 1) % N], ctrl[i]
        p2, p3 = ctrl[(i + 1) % N], ctrl[(i + 2) % N]
        seg = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step_mm))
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


# «Выемка подошвы»: contourOffsetMM = -selCut — инсет контура внутрь
# (тот же алгоритм contourInset в JS; печатный движок применяет тот же сдвиг).
def _inset(points, inset_mm):
    if not inset_mm:
        return points
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    n = len(points)
    out = []
    for i in range(n):
        ax, ay = points[(i - 1) % n]
        bx, by = points[(i + 1) % n]
        tx, ty = bx - ax, by - ay
        tl = math.hypot(tx, ty) or 1e-6
        nx, ny = -ty / tl, tx / tl
        px, py = points[i]
        if nx * (cx - px) + ny * (cy - py) < 0:
            nx, ny = -nx, -ny
        out.append((px + nx * inset_mm, py + ny * inset_mm))
    return out


INSET = -P.get('contourOffsetMM', 0.0)
CONTOUR = _inset(_catmull_points(CTRL), INSET)
YS = [p[1] for p in CONTOUR]
Y_MIN, Y_MAX = min(YS), max(YS)
H_TOTAL = Y_MAX - Y_MIN


def xs_at(y):
    """Пересечение контура с горизонталью y -> (x_med, x_lat) или None."""
    found = []
    n = len(CONTOUR)
    for i in range(n):
        a, b = CONTOUR[i], CONTOUR[(i + 1) % n]
        if (a[1] <= y < b[1]) or (b[1] <= y < a[1]):
            t = (y - a[1]) / (b[1] - a[1])
            found.append(a[0] + t * (b[0] - a[0]))
    if len(found) < 2:
        return None
    return min(found), max(found)


# ── Калибровка паритета с печатным движком (та же, что const PARITY в JS) ──
ARCH_SCALE = 1.4467   # свод: объём терма CLI / объём терма web
CUP_SCALE = 0.574     # чашка-кольцо
RAMP_SCALE = 0.2723   # скосы края: печатный движок ВЫЧИТАЕТ материал у кромки

ARCH = P['arch']
AS, AE = ARCH['startFrac'], ARCH['endFrac']
CUP = P['heelCup']['depthMM']
RIM_R = P['heelCup'].get('rimRadiusMM', 22.0)
RIM_S = P['heelCup'].get('rimSigmaMM', 8.0)
BASE = P['baseThicknessMM']
MET = P['metPad']
ER_MED = P.get('edgeRampMedialMM') or 0.0
ER_LAT = P.get('edgeRampLateralMM') or 0.0
# posting/skive/подъём пятки — та же свёртка, что paramsForSide в конфигураторе
PO = ((P.get('postingVarusMM') or 0) + (P.get('postingValgusMM') or 0)
      + (P.get('heelLiftMM') or 0) * 0.5 + (P.get('heelSkiveMedialMM') or 0)
      - (P.get('heelSkiveLateralMM') or 0))
SK = (P.get('forefootSkiveMedialMM') or 0) - (P.get('forefootSkiveLateralMM') or 0)

ITYPE = P.get('insoleType', 'full')
# Печатный движок (CLI) не масштабирует геометрию по типу стельки —
# мягкость диабетической/детской достигается материалом (TPU 85A).
# TSOFT/THEEL отсутствуют сознательно: паритет с печатью важнее.

HEEL_Y = Y_MIN + 0.13 * H_TOTAL
_heel_row = xs_at(HEEL_Y)
HEEL_X = (_heel_row[0] + _heel_row[1]) / 2 if _heel_row else 0.0


def top_height(y01, x, xc):
    """Высота верхней поверхности; xc — нормировка по ширине ТЕКУЩЕЙ строки
    контура (как buildMesh в JS)."""
    h = BASE
    if AS < y01 < AE:
        h += ARCH['heightMM'] * ARCH_SCALE * math.sin(math.pi * (y01 - AS) / (AE - AS))
    # чашка пятки: гауссово кольцо радиусом rimRadiusMM от центра пятки
    r = math.hypot(x - HEEL_X, (Y_MIN + y01 * H_TOTAL) - HEEL_Y)
    h += CUP_SCALE * CUP * math.exp(-(((r - RIM_R) / RIM_S) ** 2))
    # скосы края: вычитание у кромки (семантика печатного движка)
    h -= RAMP_SCALE * (ER_MED if xc * MED < 0 else ER_LAT) * (abs(xc) ** 3)
    xm = max(0.0, -(xc * MED))  # >0 на медиальной половине
    if PO:
        h += abs(PO) * 0.5 * xm * (1.0 if AS < y01 < AE else 0.3)
    if SK:
        h += abs(SK) * xm * 0.6
    if MET['present']:
        ym = MET['positionFrac']
        rm = MET['radiusMM'] / (Y_MAX - Y_MIN)  # к фактической длине сплайна — как в JS
        if abs(y01 - ym) < rm and xc * MED < 0:
            h += MET['thicknessMM'] * math.cos(math.pi * (y01 - ym) / (2 * rm)) ** 2
    # клин — та же равномерная синус-шторка по своду, что в JS (topHeightMM)
    if PO != 0 or SK != 0:
        h += (abs(PO) + abs(SK)) * 0.5 * math.sin(
            math.pi * min(max((y01 - AS) / (AE - AS), 0.0), 1.0))
    return h


# ── Меш по сетке web-конфигуратора (точный паритет с браузерным STL) ───
# Те же NU/NV и формулы, что buildMesh+meshToStl в JS: STL получается
# математически идентичным превью, а колонны/OCC-булевы операции больше
# не нужны (последовательный fuse в 0.21 занимал десятки минут).
NU, NV = 96, 28

# параметры типа — как buildMesh в JS
half = 0.5 if ITYPE == 'half' else 0.0

rows = []
for iu in range(NU):
    y01 = iu / (NU - 1)
    if half and y01 > half:
        continue
    y = Y_MIN + y01 * H_TOTAL
    r = xs_at(y)
    if not r or len(r) < 2:
        if rows:
            rows.append(rows[-1])
        continue
    xm, xl = r
    half_w = max((xl - xm) / 2, 1.0)
    row = []
    for iv in range(NV):
        t = iv / (NV - 1)
        x = xm + t * (xl - xm)
        xc = (x - (xm + xl) / 2) / half_w
            h = top_height(y01, x, xc)
        if h < 0.3:
            h = 0.3  # печатопригодный минимум, как в JS
        row.append((x, y, h))
    rows.append(row)

# чистка дублей рядов — как cleanMesh в meshToStl
clean = [rows[0]]
for i in range(1, len(rows)):
    diff = sum(math.hypot(rows[i][j][0] - rows[i - 1][j][0],
                          rows[i][j][1] - rows[i - 1][j][1])
               for j in range(min(len(rows[i]), len(rows[i - 1]))))
    if diff > 0.01:
        clean.append(rows[i])
rows = clean
NU = len(rows)
NV = len(rows[0])
if NU < 2 or NV < 2:
    raise SystemExit('Сетка выродилась (NU=%d NV=%d) — проверьте design.json' % (NU, NV))

tris = []


def _add_tri(p1, p2, p3):
    ux, uy, uz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
    vx, vy, vz = p3[0] - p1[0], p3[1] - p1[1], p3[2] - p1[2]
    if (uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2 < 1e-8:
        return
    tris.append((p1, p2, p3))


def _quad(p1, p2, p3, p4):
    _add_tri(p1, p2, p3)
    _add_tri(p1, p3, p4)


def _g(pt):
    return (pt[0], pt[1], 0.0)


for iu in range(NU - 1):
    for iv in range(NV - 1):
        a, b = rows[iu][iv], rows[iu][iv + 1]
        c, d = rows[iu + 1][iv + 1], rows[iu + 1][iv]
        _quad(a, b, c, d)
        if iv == 0:
            _quad(_g(a), a, d, _g(d))
        if iv == NV - 2:
            _quad(_g(b), _g(c), c, b)
        if iu == 0:
            _quad(_g(a), _g(b), b, a)
        if iu == NU - 2:
            _quad(_g(d), d, c, _g(c))
        _quad(_g(a), _g(d), _g(c), _g(b))

# у левой стопы контур зеркален (MED=-1) — разворачиваем обход, как JS
if MED == -1:
    tris = [(c, b, a) for (a, b, c) in tris]

doc = App.newDocument('Stelka')
import Mesh
mesh_obj = Mesh.Mesh([(Vector(a[0], a[1], a[2]), Vector(b[0], b[1], b[2]),
                       Vector(c[0], c[1], c[2])) for (a, b, c) in tris])

# Солид для STEP: из замкнутого меша
solid = None
try:
    shp = Part.Shape()
    shp.makeShapeFromMesh(mesh_obj.Topology, 0.1)
    solid = Part.makeSolid(shp)
except Exception as exc:  # без солида STEP пропускаем, STL остаётся точным
    print('WARN: makeShapeFromMesh failed: %s' % exc)

cut_frac = P.get('cutFrac')
if solid and cut_frac:
    y_cut = Y_MIN + H_TOTAL * cut_frac
    box = Part.makeBox(400, 200, 60, Vector(-200, y_cut, -10))
    solid = solid.cut(box)

# Перфорация: сквозные вертикальные отверстия d=3 мм
PERF = P.get('perforation')
if solid and PERF in ('fore', 'all'):
    y0 = Y_MIN if PERF == 'all' else Y_MIN + H_TOTAL * 0.55
    y1 = Y_MAX - H_TOTAL * 0.02
    y = y0
    while y < y1:
        r = xs_at(y)
        if r:
            xm, xl = r
            step = 6.0
            x = xm + step
            while x < xl - step / 2:
                cyl = Part.makeCylinder(1.5, 100, Vector(x, y, -1))
                solid = solid.cut(cyl)
                x += step
        y += 6.0

out_stl = os.path.join(DOC_DIR, 'stelka.stl')
out_step = os.path.join(DOC_DIR, 'stelka.step')

if solid:
    if cut_frac or PERF in ('fore', 'all'):
        mesh_obj = Mesh.Mesh(solid.tessellate(0.3))  # STL отражает вырезы
    mesh_obj.write(out_stl)
    doc.addObject('Part::Feature', 'Stelka').Shape = solid
    doc.recompute()
    try:
        solid.exportStep(out_step)
        print('OK: %s (%d граней) -> %s; solid vol=%.1f' % (
            out_stl, len(solid.Faces), out_step, solid.Volume))
    except Exception as exc:
        print('OK: %s записан; STEP не удался: %s' % (out_stl, exc))
else:
    if cut_frac or PERF in ('fore', 'all'):
        print('WARN: солид не построен — разрез/перфорация в STL не отражены')
    mesh_obj.write(out_stl)
    vol = mesh_obj.Volume
    print('OK: %s (%d треугольников, mesh vol=%.1f); STEP пропущен' % (
        out_stl, len(tris), vol))

# SPDX-License-Identifier: GPL-2.0-or-later
"""Small skinned-surface toolkit: cut, inflate, smooth, trim and shade meshes.

A ``Surface`` has shared positions and joint weights; UVs belong to face
corners, so one vertex may sit on a texture seam. Faces wind counter-clockwise
from outside here and are flipped once, on export, for IQM.
"""
from collections import defaultdict
import math

from player_assets import add, sub, mul, dot, cross, unit, mix


def blend(a, b, t):
    result = {k: w*(1-t) for k, w in a.items()}
    for k, w in b.items():
        result[k] = result.get(k, 0)+w*t
    return result


class Surface:
    def __init__(self, positions=(), weights=(), faces=()):
        self.p, self.w = list(positions), list(weights)
        self.faces = [tuple(f) for f in faces]      # Vertex triples.
        self.uv = [None]*len(self.faces)            # Matching corner UV triples.

    def compact(self):
        used = sorted({i for f in self.faces for i in f})
        remap = {old: new for new, old in enumerate(used)}
        self.p, self.w = [self.p[i] for i in used], [self.w[i] for i in used]
        self.faces = [tuple(remap[i] for i in f) for f in self.faces]
        return used

    def clip(self, boundary, snap=.12):
        """Keep the part where ``boundary(point) <= 0``, cutting faces cleanly."""
        value = [boundary(p) for p in self.p]
        edges = defaultdict(set)
        for f in self.faces:
            for a, b in zip(f, f[1:]+f[:1]):
                edges[a].add(b)
        # Slide near-boundary vertices onto the cut instead of making slivers.
        for i, neighbors in edges.items():
            crossing = [j for j in neighbors if value[i]*value[j] < 0]
            if crossing:
                j = min(crossing, key=lambda n: abs(value[i]/(value[i]-value[n])))
                t = value[i]/(value[i]-value[j])
                if 0 < t < snap*2:
                    self.p[i], self.w[i] = mix(self.p[i], self.p[j], t), blend(self.w[i], self.w[j], t)
                    value[i] = 0
        cuts, faces = {}, []

        def cut(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in cuts:
                t = value[key[0]]/(value[key[0]]-value[key[1]])
                cuts[key] = len(self.p)
                self.p.append(mix(self.p[key[0]], self.p[key[1]], t))
                self.w.append(blend(self.w[key[0]], self.w[key[1]], t))
            return cuts[key]

        for f in self.faces:
            polygon = []
            for a, b in zip(f, f[1:]+f[:1]):
                if value[a] <= 0:
                    polygon.append(a)
                if value[a]*value[b] < 0:
                    polygon.append(cut(a, b))
            if any(value[i] < 0 for i in f):
                faces.extend((polygon[0], b, c) for b, c in zip(polygon[1:], polygon[2:]))
        self.faces, self.uv = faces, [None]*len(faces)
        self.compact()
        return self

    def keep_largest(self, count=1):
        """Drop small islands that a cut leaves behind."""
        parent = list(range(len(self.p)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for a, b, c in self.faces:
            parent[root(a)] = root(b)
            parent[root(b)] = root(c)
        islands = defaultdict(list)
        for f in self.faces:
            islands[root(f[0])].append(f)
        kept = sorted(islands.values(), key=len, reverse=True)[:count]
        self.faces = [f for island in kept for f in island]
        self.uv = [None]*len(self.faces)
        self.compact()
        return self

    def normals(self):
        result = [(0, 0, 0)]*len(self.p)
        for a, b, c in self.faces:
            n = cross(sub(self.p[b], self.p[a]), sub(self.p[c], self.p[a]))
            for i in (a, b, c):
                result[i] = add(result[i], n)
        return [unit(n) if dot(n, n) > 1e-16 else (0, 0, 1) for n in result]

    def boundary(self):
        """Directed boundary edges, keyed by their first vertex."""
        edges = {(a, b) for f in self.faces for a, b in zip(f, f[1:]+f[:1])}
        return {a: b for a, b in edges if (b, a) not in edges}

    def neighbors(self):
        result = [set() for _ in self.p]
        for f in self.faces:
            for a, b in zip(f, f[1:]+f[:1]):
                result[a].add(b)
                result[b].add(a)
        rim = self.boundary()
        around = defaultdict(set)
        for a, b in rim.items():
            around[a].add(b)
            around[b].add(a)
        # Hems relax along themselves, or they would shrink into the cloth.
        for i, n in around.items():
            result[i] = n
        return [sorted(n) for n in result]

    def drape(self, thickness, passes=10, minimum=.12):
        """Lift cloth off the body and relax muscle detail out of it."""
        body, normals = list(self.p), self.normals()
        lift = [thickness(p) for p in body]
        cloth = [add(p, mul(n, d)) for p, n, d in zip(body, normals, lift)]
        near = self.neighbors()
        for _ in range(passes):
            average = [tuple(sum(cloth[j][a] for j in n)/len(n) for a in range(3)) if n else p
                       for n, p in zip(near, cloth)]
            cloth = [mix(p, q, .5) for p, q in zip(cloth, average)]
            for i, (p, n, d) in enumerate(zip(body, normals, lift)):
                gap = dot(sub(cloth[i], p), n)
                if gap < max(minimum, d*.6):
                    cloth[i] = add(cloth[i], mul(n, max(minimum, d*.6)-gap))
        self.p = cloth
        return self

    def smooth_weights(self, passes=3):
        near = self.neighbors()
        for _ in range(passes):
            updated = []
            for i, n in enumerate(near):
                total = dict(self.w[i])
                for j in n:
                    for k, w in self.w[j].items():
                        total[k] = total.get(k, 0)+w/len(n)
                size = sum(total.values())
                updated.append({k: w/size for k, w in total.items()})
            self.w = updated
        return self

    def map(self, function, period=None):
        """Assign UVs from positions. A period unwraps faces across the seam."""
        self.uv = []
        for f in self.faces:
            corners = [function(self.p[i]) for i in f]
            if period:
                first = corners[0][0]
                corners = [(u+period*round((first-u)/period), v) for u, v in corners]
                middle = sum(c[0] for c in corners)/3
                shift = period*math.floor((middle+period/2)/period)
                corners = [(u-shift, v) for u, v in corners]
            self.uv.append(tuple(corners))
        return self


def corners(surface, normals, texture, shade=None):
    """Expand to unique (vertex, UV) corners: positions, normals, uv, weights, faces."""
    lookup, result = {}, dict(positions=[], normals=[], uv=[], weights=[], triangles=[], colors=[])
    for f, coords in zip(surface.faces, surface.uv):
        triangle = []
        for i, c in zip(f, coords):
            uv = texture(c)
            key = i, round(uv[0], 6), round(uv[1], 6)
            if key not in lookup:
                lookup[key] = len(result["positions"])
                result["positions"].append(surface.p[i])
                result["normals"].append(normals[i])
                result["uv"].append(uv)
                result["weights"].append(surface.w[i])
                result["colors"].append(shade[i] if shade else 1)
            triangle.append(lookup[key])
        result["triangles"].append(tuple(triangle))
    return result


def hem(surface, normals, thickness=.16, depth=.9):
    """A rolled edge and inner facing, so open garments never look like paper."""
    result, rim = Surface(), surface.boundary()
    corner = {}
    for f, coords in zip(surface.faces, surface.uv):
        for i, c in zip(f, coords):
            corner.setdefault(i, c)
    facing = [(0, 0, 0)]*len(surface.p)
    near = defaultdict(set)
    for f in surface.faces:
        for i in f:
            near[i].update(f)
    ids, shading = {}, []
    before = {b: a for a, b in rim.items()}
    for i in rim:
        if i not in before:
            continue
        inside = [j for j in near[i] if j not in rim]
        away = sub(surface.p[i], tuple(sum(surface.p[j][a] for j in inside)/len(inside) for a in range(3))) if inside else (0, 0, 0)
        tangent = unit(sub(surface.p[rim[i]], surface.p[before[i]]))
        out = cross(tangent, normals[i])
        if dot(out, away) < 0:
            out = mul(out, -1)
        out = unit(out)
        edge, n = surface.p[i], normals[i]
        ring = ((edge, n), (add(edge, sub(mul(out, thickness*.5), mul(n, thickness*.5))), out),
                (sub(edge, mul(n, thickness)), mul(n, -1)),
                (sub(edge, add(mul(n, thickness*1.3), mul(out, depth))), mul(n, -1)))
        ids[i] = len(result.p)
        for p, normal in ring:
            result.p.append(p)
            result.w.append(surface.w[i])
            shading.append(unit(normal))
    for a, b in rim.items():
        if a not in ids or b not in ids:
            continue
        for row in range(3):
            i, j = ids[a]+row, ids[b]+row
            for face in ((j, i, i+1), (j, i+1, j+1)):
                result.faces.append(face)
                result.uv.append((corner[a],)*3)
    return result, shading


def sheet(columns, rows, function, weights):
    """A parametric patch. ``function(u, v)`` returns a point; UVs are (u, v)."""
    result = Surface()
    for row in range(rows+1):
        for column in range(columns+1):
            result.p.append(function(column/columns, row/rows))
            result.w.append(weights)
    for row in range(rows):
        for column in range(columns):
            a, b = row*(columns+1)+column, (row+1)*(columns+1)+column
            u0, u1, v0, v1 = column/columns, (column+1)/columns, row/rows, (row+1)/rows
            for f, c in (((a, b, a+1), ((u0, v0), (u0, v1), (u1, v0))), ((a+1, b, b+1), ((u1, v0), (u0, v1), (u1, v1)))):
                p, q, r = (result.p[i] for i in f)
                n = cross(sub(q, p), sub(r, p))
                if dot(n, n) > 1e-12:
                    result.faces.append(f)
                    result.uv.append(c)
    return result


def tube(path, radius, weights, sides=8):
    """A capped tube along a polyline."""
    result = Surface()
    guide = (0, 0, 1)
    for i, p in enumerate(path):
        axis = unit(sub(path[min(i+1, len(path)-1)], path[max(i-1, 0)]))
        x = cross(guide, axis)
        x = unit(x) if dot(x, x) > .01 else unit(cross((1, 0, 0), axis))
        y = cross(axis, x)
        for j in range(sides):
            angle = math.tau*j/sides
            result.p.append(add(p, add(mul(x, math.cos(angle)*radius), mul(y, math.sin(angle)*radius))))
            result.w.append(weights)
    for i in range(len(path)-1):
        for j in range(sides):
            a, b, c, d = i*sides+j, i*sides+(j+1) % sides, (i+1)*sides+j, (i+1)*sides+(j+1) % sides
            result.faces += [(a, b, c), (b, d, c)]
    for end, order in ((0, -1), (len(path)-1, 1)):
        ring = [end*sides+j for j in range(sides)][::order]
        result.faces += [(ring[0], b, c) for b, c in zip(ring[1:], ring[2:])]
    result.uv = [((.5, .5),)*3]*len(result.faces)
    return result


def occlusion(points, normals, blockers, strength=1.0, reach=9.0):
    """Ambient occlusion from disc-shaped blockers: (center, normal, area)."""
    cell, grid = reach, defaultdict(list)
    for c, n, area in blockers:
        grid[tuple(math.floor(x/cell) for x in c)].append((c, n, area))
    result, nearby = [], {}
    for p, n in zip(points, normals):
        key = tuple(math.floor(x/cell) for x in p)
        if key not in nearby:
            nearby[key] = [b for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)
                           for b in grid.get((key[0]+x, key[1]+y, key[2]+z), ())]
        total = 0
        nx, ny, nz = n
        px, py, pz = p
        for (cx, cy, cz), (mx, my, mz), area in nearby[key]:
            dx, dy, dz = cx-px, cy-py, cz-pz
            squared = dx*dx+dy*dy+dz*dz
            if squared > reach*reach or squared < .3:
                continue
            length = math.sqrt(squared)
            up = (dx*nx+dy*ny+dz*nz)/length
            if up <= .05:
                continue
            facing = abs(dx*mx+dy*my+dz*mz)/length
            total += up*facing*area/(math.pi*squared+area)*(1-length/reach)
        result.append(max(0, 1-strength*total))
    return result


def surfels(surface, size=1.6):
    """Cluster faces into disc blockers for occlusion."""
    cells = defaultdict(lambda: [(0, 0, 0), (0, 0, 0), 0])
    for a, b, c in surface.faces:
        p, q, r = surface.p[a], surface.p[b], surface.p[c]
        n = cross(sub(q, p), sub(r, p))
        area = math.sqrt(dot(n, n))/2
        if area < 1e-9:
            continue
        center = mul(add(add(p, q), r), 1/3)
        u = mul(n, .5/area)
        key = tuple(round(x/size) for x in center)+tuple(round(x) for x in u)
        entry = cells[key]
        entry[0], entry[1], entry[2] = add(entry[0], mul(center, area)), add(entry[1], mul(n, .5)), entry[2]+area
    return [(mul(c, 1/area), unit(n), area) for c, n, area in cells.values()]

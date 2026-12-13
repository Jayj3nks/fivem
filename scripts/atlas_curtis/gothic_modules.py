"""Collegiate Gothic & Campus Ground Architecture + Connected Playable MLO Shell Builders for Curtis High School."""

from __future__ import annotations

import math
from typing import Any

from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box
from shapely.ops import unary_union

from atlas_foundation.asset_pipeline import ArchMeshBucket, _triangulate_polygon_2d
from scripts.atlas_curtis.campus_spec import CampusTransform, FIELD_Z_LOCAL


class CampusMeshBuilder:
    """Builds outward-CCW visual & watertight collision geometry in CampusGrid converted cleanly to BuildingFrame."""

    def __init__(self, ct: CampusTransform, name: str):
        self.ct = ct
        self.name = name
        self.vis: dict[str, ArchMeshBucket] = {}
        self.col: dict[str, ArchMeshBucket] = {}

    def _vb(self, mat: str) -> ArchMeshBucket:
        b = self.vis.get(mat)
        if b is None:
            b = ArchMeshBucket(material=mat, verts=[], uvs=[], faces=[], collidable=True)
            self.vis[mat] = b
        return b

    def _cb(self, mat: str) -> ArchMeshBucket:
        b = self.col.get(mat)
        if b is None:
            b = ArchMeshBucket(material=mat, verts=[], uvs=[], faces=[], collidable=True)
            self.col[mat] = b
        return b

    def add_quad_cg(
        self,
        mat: str,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        p3: tuple[float, float, float],
        uv_scale: float = 0.25,
        collidable: bool = False,
        uv_exact: bool = False,
        target: str = "vis",
    ) -> None:
        q0 = self.ct.cg_to_bf(*p0)
        q1 = self.ct.cg_to_bf(*p1)
        q2 = self.ct.cg_to_bf(*p2)
        q3 = self.ct.cg_to_bf(*p3)
        buckets = [self._vb(mat)] if target in ("vis", "both") else []
        if target in ("col", "both") or collidable:
            buckets.append(self._cb(mat))
        for b in buckets:
            base = len(b.verts)
            b.verts.extend([q0, q1, q2, q3])
            if uv_exact:
                b.uvs.extend([(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)])
            else:
                su = math.dist(q0, q1) * uv_scale
                sv = math.dist(q1, q2) * uv_scale
                b.uvs.extend([(0.0, 0.0), (su, 0.0), (su, sv), (0.0, sv)])
            b.faces.append((base, base + 1, base + 2))
            b.faces.append((base, base + 2, base + 3))

    def add_tri_cg(
        self,
        mat: str,
        p0: tuple[float, float, float],
        p1: tuple[float, float, float],
        p2: tuple[float, float, float],
        uv_scale: float = 0.25,
        collidable: bool = False,
        target: str = "vis",
    ) -> None:
        q0 = self.ct.cg_to_bf(*p0)
        q1 = self.ct.cg_to_bf(*p1)
        q2 = self.ct.cg_to_bf(*p2)
        buckets = [self._vb(mat)] if target in ("vis", "both") else []
        if target in ("col", "both") or collidable:
            buckets.append(self._cb(mat))
        for b in buckets:
            base = len(b.verts)
            b.verts.extend([q0, q1, q2])
            b.uvs.extend([
                (p0[0] * uv_scale, (p0[1] + p0[2]) * uv_scale),
                (p1[0] * uv_scale, (p1[1] + p1[2]) * uv_scale),
                (p2[0] * uv_scale, (p2[1] + p2[2]) * uv_scale),
            ])
            b.faces.append((base, base + 1, base + 2))

    def add_box_cg(
        self,
        mat: str,
        u0: float,
        u1: float,
        v0: float,
        v1: float,
        z0: float,
        z1: float,
        uv_scale: float = 0.25,
        omit_faces: set[str] | None = None,
        add_col: bool = False,
        target: str = "vis",
    ) -> None:
        if u1 <= u0 + 1e-4 or v1 <= v0 + 1e-4 or z1 <= z0 + 1e-4:
            return
        om = omit_faces or set()
        # South (-v), North (+v), West (-u), East (+u), Top (+z), Bottom (-z)
        if "s" not in om:
            self.add_quad_cg(mat, (u0, v0, z0), (u1, v0, z0), (u1, v0, z1), (u0, v0, z1), uv_scale, add_col, target=target)
        if "n" not in om:
            self.add_quad_cg(mat, (u1, v1, z0), (u0, v1, z0), (u0, v1, z1), (u1, v1, z1), uv_scale, add_col, target=target)
        if "w" not in om:
            self.add_quad_cg(mat, (u0, v1, z0), (u0, v0, z0), (u0, v0, z1), (u0, v1, z1), uv_scale, add_col, target=target)
        if "e" not in om:
            self.add_quad_cg(mat, (u1, v0, z0), (u1, v1, z0), (u1, v1, z1), (u1, v0, z1), uv_scale, add_col, target=target)
        if "top" not in om:
            self.add_quad_cg(mat, (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1), uv_scale, add_col, target=target)
        if "bot" not in om:
            self.add_quad_cg(mat, (u0, v1, z0), (u1, v1, z0), (u1, v0, z0), (u0, v0, z0), uv_scale, add_col, target=target)

    def add_polygon_cap_cg(
        self,
        mat: str,
        poly: Polygon,
        z: float,
        facing_up: bool = True,
        uv_scale: float = 0.25,
        add_col: bool = False,
        target: str = "vis",
    ) -> None:
        tris = _triangulate_polygon_2d(poly)
        for a, b, c in tris:
            # Ensure upward CCW winding in (u, v)
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if (facing_up and cross < 0) or ((not facing_up) and cross > 0):
                b, c = c, b
            self.add_tri_cg(mat, (a[0], a[1], z), (b[0], b[1], z), (c[0], c[1], z), uv_scale, add_col, target=target)

    def add_prism_cg(
        self,
        mat: str,
        poly: Polygon | MultiPolygon,
        z0: float,
        z1: float,
        roof_mat: str | None = None,
        uv_scale: float = 0.25,
        cap_top: bool = True,
        cap_bottom: bool = False,
        add_col: bool = False,
        target: str = "vis",
    ) -> None:
        if z1 <= z0 + 1e-4 or poly.is_empty:
            return
        geoms = list(poly.geoms) if isinstance(poly, MultiPolygon) else [poly]
        for g in geoms:
            if g.area < 0.01:
                continue
            coords = list(g.exterior.coords)
            # Ensure exterior ring is CCW so edge (p[i] -> p[i+1]) has outward normal to the right
            signed_a = sum(
                coords[i][0] * coords[i + 1][1] - coords[i + 1][0] * coords[i][1]
                for i in range(len(coords) - 1)
            )
            if signed_a < 0:
                coords = list(reversed(coords))
            for i in range(len(coords) - 1):
                u0, v0 = coords[i]
                u1, v1 = coords[i + 1]
                if math.hypot(u1 - u0, v1 - v0) < 0.02:
                    continue
                self.add_quad_cg(
                    mat,
                    (u0, v0, z0), (u1, v1, z0), (u1, v1, z1), (u0, v1 if False else v0, z1),
                    uv_scale=uv_scale, collidable=add_col, target=target,
                )
            if cap_top:
                self.add_polygon_cap_cg(roof_mat or mat, g, z1, facing_up=True, uv_scale=uv_scale, add_col=add_col, target=target)
            if cap_bottom:
                self.add_polygon_cap_cg(mat, g, z0, facing_up=False, uv_scale=uv_scale, add_col=add_col, target=target)

    def add_gable_roof_cg(
        self,
        roof_mat: str,
        gable_mat: str,
        u0: float,
        u1: float,
        v0: float,
        v1: float,
        z_eave: float,
        z_ridge: float,
        ridge_axis: str = "v",
        uv_scale: float = 0.25,
        add_col: bool = True,
    ) -> None:
        """Build a crisp symmetrical pitched gable roof with masonry end tympanums."""
        if ridge_axis == "v":
            um = 0.5 * (u0 + u1)
            # East slope (+u), West slope (-u), South & North triangular gables
            self.add_quad_cg(roof_mat, (u1, v0, z_eave), (u1, v1, z_eave), (um, v1, z_ridge), (um, v0, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_quad_cg(roof_mat, (u0, v1, z_eave), (u0, v0, z_eave), (um, v0, z_ridge), (um, v1, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_tri_cg(gable_mat, (u0, v0, z_eave), (u1, v0, z_eave), (um, v0, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_tri_cg(gable_mat, (u1, v1, z_eave), (u0, v1, z_eave), (um, v1, z_ridge), uv_scale, collidable=add_col, target="vis")
            if add_col:
                self.add_quad_cg(roof_mat, (u1, v0, z_eave), (u1, v1, z_eave), (um, v1, z_ridge), (um, v0, z_ridge), uv_scale, target="col")
                self.add_quad_cg(roof_mat, (u0, v1, z_eave), (u0, v0, z_eave), (um, v0, z_ridge), (um, v1, z_ridge), uv_scale, target="col")
                self.add_tri_cg(gable_mat, (u0, v0, z_eave), (u1, v0, z_eave), (um, v0, z_ridge), uv_scale, target="col")
                self.add_tri_cg(gable_mat, (u1, v1, z_eave), (u0, v1, z_eave), (um, v1, z_ridge), uv_scale, target="col")
        else:
            vm = 0.5 * (v0 + v1)
            self.add_quad_cg(roof_mat, (u0, v0, z_eave), (u1, v0, z_eave), (u1, vm, z_ridge), (u0, vm, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_quad_cg(roof_mat, (u1, v1, z_eave), (u0, v1, z_eave), (u0, vm, z_ridge), (u1, vm, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_tri_cg(gable_mat, (u1, v0, z_eave), (u1, v1, z_eave), (u1, vm, z_ridge), uv_scale, collidable=add_col, target="vis")
            self.add_tri_cg(gable_mat, (u0, v1, z_eave), (u0, v0, z_eave), (u0, vm, z_ridge), uv_scale, collidable=add_col, target="vis")
            if add_col:
                self.add_quad_cg(roof_mat, (u0, v0, z_eave), (u1, v0, z_eave), (u1, vm, z_ridge), (u0, vm, z_ridge), uv_scale, target="col")
                self.add_quad_cg(roof_mat, (u1, v1, z_eave), (u0, v1, z_eave), (u0, vm, z_ridge), (u1, vm, z_ridge), uv_scale, target="col")
                self.add_tri_cg(gable_mat, (u1, v0, z_eave), (u1, v1, z_eave), (u1, vm, z_ridge), uv_scale, target="col")
                self.add_tri_cg(gable_mat, (u0, v1, z_eave), (u0, v0, z_eave), (u0, vm, z_ridge), uv_scale, target="col")

    def add_hip_roof_cg(
        self,
        roof_mat: str,
        u0: float,
        u1: float,
        v0: float,
        v1: float,
        z_eave: float,
        z_ridge: float,
        inset_u: float = 2.0,
        inset_v: float = 2.0,
        top_mat: str | None = None,
        add_col: bool = True,
    ) -> None:
        ru0 = min(u0 + inset_u, 0.5 * (u0 + u1) - 0.1)
        ru1 = max(u1 - inset_u, 0.5 * (u0 + u1) + 0.1)
        rv0 = min(v0 + inset_v, 0.5 * (v0 + v1) - 0.1)
        rv1 = max(v1 - inset_v, 0.5 * (v0 + v1) + 0.1)
        self.add_quad_cg(roof_mat, (u0, v0, z_eave), (u1, v0, z_eave), (ru1, rv0, z_ridge), (ru0, rv0, z_ridge), 0.25, collidable=add_col)
        self.add_quad_cg(roof_mat, (u1, v1, z_eave), (u0, v1, z_eave), (ru0, rv1, z_ridge), (ru1, rv1, z_ridge), 0.25, collidable=add_col)
        self.add_quad_cg(roof_mat, (u0, v1, z_eave), (u0, v0, z_eave), (ru0, rv0, z_ridge), (ru0, rv1, z_ridge), 0.25, collidable=add_col)
        self.add_quad_cg(roof_mat, (u1, v0, z_eave), (u1, v1, z_eave), (ru1, rv1, z_ridge), (ru1, rv0, z_ridge), 0.25, collidable=add_col)
        self.add_quad_cg(top_mat or roof_mat, (ru0, rv0, z_ridge), (ru1, rv0, z_ridge), (ru1, rv1, z_ridge), (ru0, rv1, z_ridge), 0.25, collidable=add_col)

    def add_octagonal_turret_cg(
        self,
        body_mat: str,
        spire_mat: str,
        cu: float,
        cv: float,
        radius: float,
        z0: float,
        z_eave: float,
        z_peak: float,
        n_sides: int = 8,
    ) -> None:
        """Collegiate Gothic octagonal corner buttress + spire/cupola."""
        pts = [
            (cu + radius * math.cos(2 * math.pi * k / n_sides), cv + radius * math.sin(2 * math.pi * k / n_sides))
            for k in range(n_sides)
        ]
        # Collar band
        for k in range(n_sides):
            a = pts[k]
            b = pts[(k + 1) % n_sides]
            self.add_quad_cg(body_mat, (a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z_eave), (a[0], a[1], z_eave), 0.35, collidable=True)
            self.add_tri_cg(spire_mat, (a[0], a[1], z_eave), (b[0], b[1], z_eave), (cu, cv, z_peak), 0.35, collidable=True)

    def add_crenellated_parapet_cg(
        self,
        u0: float,
        u1: float,
        v0: float,
        v1: float,
        z_base: float,
        sides: tuple[str, ...] = ("e", "w", "n", "s"),
        merlon_h: float = 0.85,
        merlon_w: float = 1.25,
        pitch: float = 2.05,
        thick: float = 0.36,
    ) -> None:
        """Alternating Indiana limestone battlements along parapet edges."""
        # Continuous stone coping base ledge (0.28m)
        ledge_h = 0.28
        if "e" in sides:
            self.add_box_cg("atcu_limestone", u1 - thick, u1 + 0.08, v0, v1, z_base - 0.15, z_base + ledge_h)
            v = v0 + 0.3
            while v + merlon_w <= v1 - 0.2:
                self.add_box_cg("atcu_limestone", u1 - thick, u1 + 0.06, v, v + merlon_w, z_base + ledge_h, z_base + ledge_h + merlon_h)
                v += pitch
        if "w" in sides:
            self.add_box_cg("atcu_limestone", u0 - 0.08, u0 + thick, v0, v1, z_base - 0.15, z_base + ledge_h)
            v = v0 + 0.3
            while v + merlon_w <= v1 - 0.2:
                self.add_box_cg("atcu_limestone", u0 - 0.06, u0 + thick, v, v + merlon_w, z_base + ledge_h, z_base + ledge_h + merlon_h)
                v += pitch
        if "n" in sides:
            self.add_box_cg("atcu_limestone", u0, u1, v1 - thick, v1 + 0.08, z_base - 0.15, z_base + ledge_h)
            u = u0 + 0.3
            while u + merlon_w <= u1 - 0.2:
                self.add_box_cg("atcu_limestone", u, u + merlon_w, v1 - thick, v1 + 0.06, z_base + ledge_h, z_base + ledge_h + merlon_h)
                u += pitch
        if "s" in sides:
            self.add_box_cg("atcu_limestone", u0, u1, v0 - 0.08, v0 + thick, z_base - 0.15, z_base + ledge_h)
            u = u0 + 0.3
            while u + merlon_w <= u1 - 0.2:
                self.add_box_cg("atcu_limestone", u, u + merlon_w, v0 - 0.06, v0 + thick, z_base + ledge_h, z_base + ledge_h + merlon_h)
                u += pitch

    def add_window_grid_u(
        self,
        u_face: float,
        out_sign: float,
        v_centers: list[float],
        z_levels: list[tuple[float, float]],
        win_w: float = 1.65,
        win_mat: str = "atcu_window_gothic",
    ) -> None:
        """Apply projecting stone sills, hood lintels, and recessed glass mullions along a +/-u facade."""
        du_out = out_sign * 0.03
        for vc in v_centers:
            v0, v1 = vc - 0.5 * win_w, vc + 0.5 * win_w
            for z0, z1 in z_levels:
                if out_sign > 0:
                    self.add_quad_cg(win_mat, (u_face + du_out, v0, z0), (u_face + du_out, v1, z0), (u_face + du_out, v1, z1), (u_face + du_out, v0, z1), uv_exact=True)
                else:
                    self.add_quad_cg(win_mat, (u_face + du_out, v1, z0), (u_face + du_out, v0, z0), (u_face + du_out, v0, z1), (u_face + du_out, v1, z1), uv_exact=True)
                # Stone sill & projecting Gothic dripstone lintel
                s_u0 = u_face - 0.02 if out_sign > 0 else u_face - 0.14
                s_u1 = u_face + 0.14 if out_sign > 0 else u_face + 0.02
                self.add_box_cg("atcu_limestone", s_u0, s_u1, v0 - 0.12, v1 + 0.12, z0 - 0.16, z0 + 0.02)
                self.add_box_cg("atcu_limestone", s_u0, s_u1, v0 - 0.10, v1 + 0.10, z1 - 0.02, z1 + 0.18)

    def add_window_grid_v(
        self,
        v_face: float,
        out_sign: float,
        u_centers: list[float],
        z_levels: list[tuple[float, float]],
        win_w: float = 1.65,
        win_mat: str = "atcu_window_gothic",
    ) -> None:
        """Apply projecting stone sills, hood lintels, and glass mullions along a +/-v facade."""
        dv_out = out_sign * 0.03
        for uc in u_centers:
            u0, u1 = uc - 0.5 * win_w, uc + 0.5 * win_w
            for z0, z1 in z_levels:
                if out_sign > 0:
                    self.add_quad_cg(win_mat, (u1, v_face + dv_out, z0), (u0, v_face + dv_out, z0), (u0, v_face + dv_out, z1), (u1, v_face + dv_out, z1), uv_exact=True)
                else:
                    self.add_quad_cg(win_mat, (u0, v_face + dv_out, z0), (u1, v_face + dv_out, z0), (u1, v_face + dv_out, z1), (u0, v_face + dv_out, z1), uv_exact=True)
                s_v0 = v_face - 0.02 if out_sign > 0 else v_face - 0.14
                s_v1 = v_face + 0.14 if out_sign > 0 else v_face + 0.02
                self.add_box_cg("atcu_limestone", u0 - 0.12, u1 + 0.12, s_v0, s_v1, z0 - 0.16, z0 + 0.02)
                self.add_box_cg("atcu_limestone", u0 - 0.10, u1 + 0.10, s_v0, s_v1, z1 - 0.02, z1 + 0.18)

    def add_tudor_portal_u(
        self,
        u_face: float,
        v_center: float,
        w: float,
        h: float,
        z_base: float,
        out_sign: float = +1.0,
        with_frieze: bool = False,
        reveal_depth: float = 0.45,
        is_open: bool = True,
    ) -> None:
        """Carved Indiana limestone Gothic archway frame with splayed-open (or recessed) crimson doors + threshold floor."""
        hw = 0.5 * w
        u_in = u_face - out_sign * reveal_depth
        ua, ub = min(u_face, u_in), max(u_face, u_in)
        # Flanking buttressed stone pilasters
        self.add_box_cg("atcu_limestone", ua - 0.05, ub + 0.26, v_center - hw - 0.55, v_center - hw, z_base - 0.5, z_base + h + 0.95, add_col=True)
        self.add_box_cg("atcu_limestone", ua - 0.05, ub + 0.26, v_center + hw, v_center + hw + 0.55, z_base - 0.5, z_base + h + 0.95, add_col=True)
        # Tudor pointed arch lintel, corner haunches & dripstone hood
        self.add_box_cg("atcu_limestone", ua - 0.05, ub + 0.28, v_center - hw - 0.65, v_center + hw + 0.65, z_base + h, z_base + h + 1.05, add_col=True)
        self.add_box_cg("atcu_limestone", ua - 0.05, ub + 0.32, v_center - hw - 0.25, v_center + hw + 0.25, z_base + h + 0.72, z_base + h + 1.15)
        # Visual arched spandrel corners on upper portal opening (non-collidable, keeps 1.8m+ head clearance & Check 07 z=1.15 clear!)
        self.add_box_cg("atcu_limestone", ua, ub + 0.24, v_center - hw, v_center - hw + 0.35, z_base + h - 0.45, z_base + h)
        self.add_box_cg("atcu_limestone", ua, ub + 0.24, v_center + hw - 0.35, v_center + hw, z_base + h - 0.45, z_base + h)
        # Walkable limestone threshold bridging exterior to interior Portal
        self.add_box_cg("atcu_limestone", ua - 0.10, ub + 0.35, v_center - hw, v_center + hw, z_base - 0.25, z_base, add_col=True)

        if is_open:
            # Open crimson double doors splayed outward/inward against side jambs (non-blocking visual realism!)
            door_w = min(1.05, hw * 0.55)
            for sgn in (-1.0, +1.0):
                vj = v_center + sgn * (hw - 0.06)
                v_in = vj - sgn * 0.16
                x0, x1 = (u_face - out_sign * door_w, u_face) if out_sign > 0 else (u_face, u_face - out_sign * door_w)
                self.add_quad_cg("atcu_door_crimson", (x0, vj, z_base), (x1, v_in, z_base), (x1, v_in, z_base + min(h - 0.1, 2.55)), (x0, vj, z_base + min(h - 0.1, 2.55)), uv_exact=True)
                self.add_quad_cg("atcu_door_crimson", (x1, v_in, z_base), (x0, vj, z_base), (x0, vj, z_base + min(h - 0.1, 2.55)), (x1, v_in, z_base + min(h - 0.1, 2.55)), uv_exact=True)
        else:
            # Closed crimson oak double door panel set cleanly in limestone surround (used in slice1 before lateral vestibule carving)
            df = u_face + out_sign * 0.06
            if out_sign > 0:
                self.add_quad_cg("atcu_door_crimson", (df, v_center - hw, z_base), (df, v_center + hw, z_base), (df, v_center + hw, z_base + h), (df, v_center - hw, z_base + h), uv_exact=True)
            else:
                self.add_quad_cg("atcu_door_crimson", (df, v_center + hw, z_base), (df, v_center - hw, z_base), (df, v_center - hw, z_base + h), (df, v_center + hw, z_base + h), uv_exact=True)

        if with_frieze:
            # Carved "CURTIS HIGH SCHOOL" stone frieze tablet above main Tudor arch
            f_u = ub + 0.25
            self.add_box_cg("atcu_limestone", ua, f_u, v_center - hw - 0.80, v_center + hw + 0.80, z_base + h + 1.05, z_base + h + 2.35)
            self.add_quad_cg("atcu_frieze_curtis", (f_u + 0.02, v_center - hw - 0.65, z_base + h + 1.18), (f_u + 0.02, v_center + hw + 0.65, z_base + h + 1.18), (f_u + 0.02, v_center + hw + 0.65, z_base + h + 2.22), (f_u + 0.02, v_center - hw - 0.65, z_base + h + 2.22), uv_exact=True)


def partition_curtis_footprint(foot_cg: Polygon) -> dict[str, Polygon]:
    """Partition BIN 5106483 cleanly into its 7 dated wing polygons (union = 100% of measured GPKG footprint)."""
    masks = [
        ("W1_1904", box(-21.0, -27.2, 5.0, +27.2)),
        ("W3_1925", box(-37.0, +27.2, 5.0, +72.0)),
        ("W2_1922", box(-44.0, -56.0, 5.0, -27.2)),
        ("W4_1937_pool", box(-52.0, -27.2, -21.0, +27.2)),
        ("W5_1937_ngym", box(-81.2, +27.2, -37.0, +78.0)),
        ("W6_1961", box(-82.0, -82.0, -20.0, -27.2)),
        ("W7_2017", box(-142.0, +20.0, -75.0, +82.0)),
    ]
    rem: Polygon | MultiPolygon = foot_cg
    out: dict[str, Polygon] = {}
    for key, mask in masks:
        p = rem.intersection(mask)
        rem = rem.difference(mask)
        if isinstance(p, MultiPolygon):
            p = unary_union([g for g in p.geoms if g.area > 0.25])
        out[key] = p
    return out


def _segment_portals_along_edge(
    u0: float,
    v0: float,
    u1: float,
    v1: float,
    z_bot: float,
    z_top: float,
    ext_portals: list[dict[str, Any]],
) -> list[tuple[float, float, float, float, float, float]]:
    """Subdivide an exterior perimeter wall quad around any crossing exterior portal gap (z_p0..z_p1)."""
    seg_len = math.hypot(u1 - u0, v1 - v0)
    if seg_len < 0.02:
        return []
    line = LineString([(u0, v0), (u1, v1)])
    hits = []
    for p in ext_portals:
        cs = p["corners_cg"]
        us = [c[0] for c in cs]
        vs = [c[1] for c in cs]
        zs = [c[2] for c in cs]
        pc = Point(0.5 * (min(us) + max(us)), 0.5 * (min(vs) + max(vs)))
        if line.distance(pc) <= 0.70:
            p_w = max(max(us) - min(us), max(vs) - min(vs))
            t_mid = line.project(pc) / seg_len
            half_t = (0.5 * p_w + 0.08) / seg_len
            t0 = max(0.0, t_mid - half_t)
            t1 = min(1.0, t_mid + half_t)
            if t1 > t0 + 1e-4:
                hits.append((t0, t1, min(zs), max(zs)))
    if not hits:
        return [(u0, v0, u1, v1, z_bot, z_top)]

    hits.sort()
    pieces: list[tuple[float, float, float, float]] = []
    cur = 0.0
    for t0, t1, pz0, pz1 in hits:
        if t0 > cur + 1e-4:
            pieces.append((cur, t0, z_bot, z_top))
        if pz0 > z_bot + 0.05:
            pieces.append((t0, t1, z_bot, pz0))
        if z_top > pz1 + 0.05:
            pieces.append((t0, t1, pz1, z_top))
        cur = max(cur, t1)
    if cur < 1.0 - 1e-4:
        pieces.append((cur, 1.0, z_bot, z_top))

    out = []
    for a, b, zb, zt in pieces:
        if (b - a) * seg_len < 0.03 or zt - zb < 0.05:
            continue
        ua = u0 + a * (u1 - u0)
        va = v0 + a * (v1 - v0)
        ub = u0 + b * (u1 - u0)
        vb = v0 + b * (v1 - v0)
        out.append((ua, va, ub, vb, zb, zt))
    return out


def _add_wing_shell_walls(
    mb: CampusMeshBuilder,
    wing_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon | MultiPolygon,
    z_parapet: float,
    brick_split_z: float,
    ext_portals: list[dict[str, Any]],
    internal_min_z: float = 12.40,
    top_mat: str = "atcu_roof_tpo",
    lower_mat: str = "atcu_limestone",
    upper_mat: str = "atcu_brick_buff",
    with_dem_plinth: bool = True,
) -> None:
    """Extrude outer facade walls cleanly with limestone lower story, buff brick upper stories, and portal cutouts."""
    geoms = list(wing_poly.geoms) if isinstance(wing_poly, MultiPolygon) else [wing_poly]
    ext_outline = ext_boundary.boundary

    for g in geoms:
        if g.area < 0.25:
            continue
        coords = list(g.exterior.coords)
        signed_a = sum(
            coords[i][0] * coords[i + 1][1] - coords[i + 1][0] * coords[i][1]
            for i in range(len(coords) - 1)
        )
        if signed_a < 0:
            coords = list(reversed(coords))

        for i in range(len(coords) - 1):
            u0, v0 = coords[i]
            u1, v1 = coords[i + 1]
            seg_len = math.hypot(u1 - u0, v1 - v0)
            if seg_len < 0.08:
                continue
            mid = Point(0.5 * (u0 + u1), 0.5 * (v0 + v1))
            is_exterior = ext_outline.distance(mid) < 0.18
            if is_exterior:
                z0_d = min(mb.ct.dem_z_rel_at_cg(u0, v0), mb.ct.dem_z_rel_at_cg(u1, v1), FIELD_Z_LOCAL) - 1.35 if with_dem_plinth else -1.50
                segs = _segment_portals_along_edge(u0, v0, u1, v1, z0_d, z_parapet, ext_portals)
                for ua, va, ub, vb, zb, zt in segs:
                    if zb < brick_split_z < zt:
                        mb.add_quad_cg(lower_mat, (ua, va, zb), (ub, vb, zb), (ub, vb, brick_split_z), (ua, va, brick_split_z), 0.25)
                        mb.add_quad_cg(upper_mat, (ua, va, brick_split_z), (ub, vb, brick_split_z), (ub, vb, zt), (ua, va, zt), 0.25)
                    elif zt <= brick_split_z:
                        mb.add_quad_cg(lower_mat, (ua, va, zb), (ub, vb, zb), (ub, vb, zt), (ua, va, zt), 0.25)
                    else:
                        mb.add_quad_cg(upper_mat, (ua, va, zb), (ub, vb, zb), (ub, vb, zt), (ua, va, zt), 0.25)
            else:
                # Internal wing interface: extrude ONLY above ceiling height so ground/upper MLO corridors stay open
                if z_parapet > internal_min_z + 0.15:
                    mb.add_quad_cg(upper_mat, (u0, v0, internal_min_z), (u1, v1, internal_min_z), (u1, v1, z_parapet), (u0, v0, z_parapet), 0.25)

        mb.add_polygon_cap_cg(top_mat, g, z_parapet, facing_up=True, uv_scale=0.18, add_col=True)


def _expand_portico_carves(ext_portals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add outer-wall aperture proxies for recessed entry porticos (W6 Cafeteria P19, W7 2017 Gym P20)."""
    out = list(ext_portals)
    for p in ext_portals:
        pid = int(p["portal_index"])
        if pid == 19:
            out.append({
                "portal_index": 1901,
                "corners_cg": [(-73.98, -44.30, -0.95), (-73.98, -41.70, -0.95), (-73.98, -41.70, 2.20), (-73.98, -44.30, 2.20)],
            })
        elif pid == 20:
            out.append({
                "portal_index": 2001,
                "corners_cg": [(-99.80, +45.18, -0.95), (-97.20, +45.18, -0.95), (-97.20, +45.18, 2.20), (-99.80, +45.18, 2.20)],
            })
    return out


def build_exterior_campus_collision(
    ct: CampusTransform,
    foot_cg: Polygon,
    ext_portals: list[dict[str, Any]],
    stage: str = "full",
) -> CampusMeshBuilder:
    """Build clean single exterior shell collision perimeter along unified BIN 5106483 boundary (or W1 slice1)."""
    mb = CampusMeshBuilder(ct, "atcu_curtis_ext_col")
    carves = _expand_portico_carves(ext_portals)
    if stage == "slice1":
        # Slice1 uses exact W1 partition box
        foot_use = partition_curtis_footprint(foot_cg)["W1_1904"]
        top_z = 18.60
    else:
        foot_use = foot_cg
        top_z = 16.50

    geoms = list(foot_use.geoms) if isinstance(foot_use, MultiPolygon) else [foot_use]
    for g in geoms:
        coords = list(g.exterior.coords)
        signed_a = sum(
            coords[i][0] * coords[i + 1][1] - coords[i + 1][0] * coords[i][1]
            for i in range(len(coords) - 1)
        )
        if signed_a < 0:
            coords = list(reversed(coords))
        for i in range(len(coords) - 1):
            u0, v0 = coords[i]
            u1, v1 = coords[i + 1]
            z_bot = min(ct.dem_z_rel_at_cg(u0, v0), ct.dem_z_rel_at_cg(u1, v1), FIELD_Z_LOCAL) - 1.35
            segs = _segment_portals_along_edge(u0, v0, u1, v1, z_bot, top_z, carves)
            for ua, va, ub, vb, zb, zt in segs:
                mb.add_quad_cg("atcu_limestone", (ua, va, zb), (ub, vb, zb), (ub, vb, zt), (ua, va, zt), target="col")
        mb.add_polygon_cap_cg("atcu_roof_slate", g, top_z, facing_up=True, target="col")
    return mb


def build_wing_w1_1904(
    ct: CampusTransform,
    w1_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """Vertical Slice 1: 1904 Original Core, 5-Story Central Tower (69.03m), Twin Cross Gables (64.46m), Crenellated Parapets & Portals."""
    mb = CampusMeshBuilder(ct, "atcu_w1_1904_hd")
    z_parapet = 18.60  # 58.95 m NAVD88

    # 1. Exact polygon masonry body with carved Tudor Portal 0 & 1924 Lateral Portals 21 & 22
    _add_wing_shell_walls(
        mb, w1_poly, ext_boundary,
        z_parapet=z_parapet, brick_split_z=4.70,
        ext_portals=ext_portals, internal_min_z=8.40,
        top_mat="atcu_roof_slate",
    )

    # 2. Limestone Water Table Stringcourse (z=4.55..4.95) & Top Cornice Band (z=17.85..18.60)
    mb.add_box_cg("atcu_limestone", -19.2, 0.14, -26.6, -16.9, 4.45, 4.90)
    mb.add_box_cg("atcu_limestone", -19.2, 0.14, +16.9, +26.6, 4.45, 4.90)
    mb.add_box_cg("atcu_limestone", -18.5, -1.90, -16.9, -4.8, 4.45, 4.90)
    mb.add_box_cg("atcu_limestone", -18.5, -1.90, +4.8, +16.9, 4.45, 4.90)

    # 3. Crenellated Limestone Parapets ONLY on recessed North & South Hyphens + Side Return Wings (authentic to 01.jpg!)
    # (East faces of North & South End Pavilions rise cleanly into sloped limestone-coped cross gables without mid-gable battlements)
    mb.add_box_cg("atcu_limestone", -19.2, 0.14, -26.55, -16.95, z_parapet - 0.25, z_parapet + 0.15)
    mb.add_box_cg("atcu_limestone", -19.2, 0.14, +16.95, +26.55, z_parapet - 0.25, z_parapet + 0.15)
    mb.add_crenellated_parapet_cg(-19.2, 0.05, -26.5, -17.0, z_parapet, sides=("s",))
    mb.add_crenellated_parapet_cg(-19.2, 0.05, +17.0, +26.5, z_parapet, sides=("n",))
    mb.add_crenellated_parapet_cg(-18.4, -2.02, -17.0, -4.8, z_parapet, sides=("e",))
    mb.add_crenellated_parapet_cg(-18.4, -2.02, +4.8, +17.0, z_parapet, sides=("e",))

    # 4. North & South Cross-Gabled Pavilions peaking at 64.46 m NAVD88 (+24.11 m local)
    for v_lo, v_hi in ((-26.3, -17.1), (+17.1, +26.3)):
        mb.add_gable_roof_cg("atcu_roof_slate", "atcu_brick_buff", -18.6, 0.04, v_lo, v_hi, z_parapet + 0.15, 24.11, ridge_axis="u")
        # Diagonal raking Indiana limestone gable coping capping East gable face + Gothic finial cross pedestal
        vc = 0.5 * (v_lo + v_hi)
        for st_i in range(8):
            t0, t1 = st_i / 8.0, (st_i + 1) / 8.0
            zs = (z_parapet + 0.10) + t0 * (24.11 - (z_parapet + 0.10))
            ze = (z_parapet + 0.10) + t1 * (24.11 - (z_parapet + 0.10))
            v_l0 = v_lo + t0 * (vc - v_lo)
            v_l1 = v_lo + t1 * (vc - v_lo)
            v_r0 = v_hi - t0 * (v_hi - vc)
            v_r1 = v_hi - t1 * (v_hi - vc)
            mb.add_quad_cg("atcu_limestone", (0.20, v_l0, zs), (0.20, v_l1, ze), (0.20, v_l1, ze + 0.34), (0.20, v_l0, zs + 0.34))
            mb.add_quad_cg("atcu_limestone", (0.20, v_r1, ze), (0.20, v_r0, zs), (0.20, v_r0, zs + 0.34), (0.20, v_r1, ze + 0.34))
            mb.add_quad_cg("atcu_limestone", (-0.10, v_l0, zs + 0.34), (0.20, v_l0, zs + 0.34), (0.20, v_l1, ze + 0.34), (-0.10, v_l1, ze + 0.34))
            mb.add_quad_cg("atcu_limestone", (0.20, v_r0, zs + 0.34), (-0.10, v_r0, zs + 0.34), (-0.10, v_r1, ze + 0.34), (0.20, v_r1, ze + 0.34))
        mb.add_box_cg("atcu_limestone", -0.08, 0.22, vc - 0.32, vc + 0.32, 24.10, 24.95)  # Trim gable finial cap
        for dv, zh in ((-1.9, 20.6), (0.0, 22.0), (+1.9, 20.6)):
            mb.add_quad_cg("atcu_gable_louver", (0.06, vc + dv - 0.55, 19.35), (0.06, vc + dv + 0.55, 19.35), (0.06, vc + dv + 0.55, zh), (0.06, vc + dv - 0.55, zh), uv_exact=True)

    # Central longitudinal dark slate hip roof joining hyphens & pavilions (z = 18.60 .. 21.85 m)
    mb.add_hip_roof_cg("atcu_roof_slate", -17.8, -5.0, -16.8, +16.8, z_parapet + 0.15, 21.85, inset_u=3.2, inset_v=4.2)

    # 5. Central 5-Story Tower (Crown 67.50 m = +27.15 m local, Pinnacles 69.03 m = +28.68 m local!)
    tu0, tu1, tv0, tv1 = -9.60, +0.06, -4.85, +4.85
    # Upper 5th story masonry tower shaft above main parapet (18.60 -> 26.85)
    mb.add_box_cg("atcu_brick_buff", tu0, tu1, tv0, tv1, z_parapet - 0.5, 26.35, add_col=True)
    mb.add_box_cg("atcu_limestone", tu0 - 0.12, tu1 + 0.12, tv0 - 0.12, tv1 + 0.12, 26.10, 26.85, add_col=True)
    mb.add_crenellated_parapet_cg(tu0, tu1, tv0, tv1, 26.85, sides=("e", "w", "n", "s"), merlon_h=0.95)
    # Recessed copper pyramidal cap inside tower crown (26.90 .. 27.60)
    mb.add_hip_roof_cg("atcu_roof_copper", tu0 + 0.9, tu1 - 0.9, tv0 + 0.9, tv1 - 0.9, 26.85, 27.65, inset_u=2.8, inset_v=2.8)
    # 4 Octagonal Corner Buttress Turrets rising cleanly past 5th story & peaking at +28.68 m (69.03 m NAVD88)!
    # Keep West inner corner buttresses (bu < -5) starting above the F1/F2 roof slab (z0=18.40) so Spine Corridor stays 100% clear!
    for bu in (tu0 + 0.25, tu1 - 0.20):
        z_butt = 18.40 if bu < -5.0 else 0.0
        for bv in (tv0 + 0.25, tv1 - 0.25):
            mb.add_octagonal_turret_cg("atcu_limestone", "atcu_limestone", bu, bv, radius=0.82, z0=z_butt, z_eave=26.95, z_peak=28.68)

    # Tower Monumental Tudor Archway + "CURTIS HIGH SCHOOL" Carved Frieze + Tall Lancet Chapel Windows
    has_lat_portals = any(int(p["portal_index"]) in (21, 22) for p in ext_portals)
    mb.add_tudor_portal_u(0.0, 0.0, 3.80, 3.20, 0.0, out_sign=+1.0, with_frieze=True, reveal_depth=0.45, is_open=True)
    # Two 1924 crimson lateral Gothic portals at v = -13.50 and v = +13.50 (recessed hyphen u = -2.02)
    mb.add_tudor_portal_u(-2.02, -13.50, 2.20, 2.65, 0.0, out_sign=+1.0, with_frieze=False, reveal_depth=0.48, is_open=has_lat_portals)
    mb.add_tudor_portal_u(-2.02, +13.50, 2.20, 2.65, 0.0, out_sign=+1.0, with_frieze=False, reveal_depth=0.48, is_open=has_lat_portals)

    # Tower Triple-Lancet Tall Gothic Windows (Stories 2-4 combined gallery + Story 5 belfry lancets)
    mb.add_window_grid_u(0.06, +1.0, [-2.4, 0.0, +2.4], [(6.0, 12.6), (13.6, 17.5), (19.6, 25.0)], win_w=1.55, win_mat="atcu_window_chapel")
    mb.add_window_grid_u(tu0 - 0.02, -1.0, [-2.2, 0.0, +2.2], [(19.6, 25.0)], win_w=1.45, win_mat="atcu_window_chapel")
    mb.add_window_grid_v(tv1 + 0.02, +1.0, [-6.4, -3.2], [(19.6, 25.0)], win_w=1.40, win_mat="atcu_window_chapel")
    mb.add_window_grid_v(tv0 - 0.02, -1.0, [-6.4, -3.2], [(19.6, 25.0)], win_w=1.40, win_mat="atcu_window_chapel")

    # 6. Modular Gothic Multi-Pane Classroom Windows across Hyphens (Stories 1-4) & End Pavilions
    f1_4_z = [(1.1, 3.6), (5.5, 8.2), (9.8, 12.6), (14.2, 17.2)]
    mb.add_window_grid_u(0.05, +1.0, [-24.5, -21.8, -19.0, +19.0, +21.8, +24.5], f1_4_z, win_w=1.75)
    # Hyphens at u=-2.02 skip direct portal zones at v=-13.5 and v=+13.5 on Story 1
    mb.add_window_grid_u(-2.02, +1.0, [-10.5, -7.8, +7.8, +10.5], f1_4_z, win_w=1.65)
    mb.add_window_grid_u(-2.02, +1.0, [-13.5, +13.5], f1_4_z[1:], win_w=1.75)
    # North & South Pavilion side windows + West inner court windows
    mb.add_window_grid_v(+26.55, +1.0, [-14.5, -10.5, -6.5, -2.5], f1_4_z, win_w=1.65)
    mb.add_window_grid_v(-26.55, -1.0, [-14.5, -10.5, -6.5, -2.5], f1_4_z, win_w=1.65)
    mb.add_window_grid_u(-18.45, -1.0, [-13.5, -10.0, +16.5, +21.5], f1_4_z[1:], win_w=1.65)

    return mb


def build_wing_w2_1922(
    ct: CampusTransform,
    w2_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """1922 South Classroom/Workshop Wing (East Ridge 61.80 m & 4-Story Rear Tower 61.25 m)."""
    mb = CampusMeshBuilder(ct, "atcu_w2_1922_hd")
    _add_wing_shell_walls(
        mb, w2_poly, ext_boundary,
        z_parapet=14.90, brick_split_z=3.80,
        ext_portals=ext_portals, internal_min_z=8.40,
        top_mat="atcu_roof_tpo",
    )
    # East Wing steeply pitched slate gable peaking at 61.80 m NAVD88 (+21.45 m local)
    mb.add_box_cg("atcu_limestone", -24.0, -7.2, -52.5, -27.2, 14.50, 15.10)
    mb.add_crenellated_parapet_cg(-24.0, -7.2, -52.5, -27.2, 15.10, sides=("e", "s"))
    mb.add_gable_roof_cg("atcu_roof_slate", "atcu_brick_buff", -23.6, -7.4, -52.2, -27.5, 15.10, 21.45, ridge_axis="v")
    # 1922 West Pavilion 4-Story Rear Tower peaking at 61.25 m NAVD88 (+20.90 m local)
    mb.add_box_cg("atcu_brick_buff", -36.5, -26.0, -51.2, -41.5, 14.80, 19.60, add_col=True)
    mb.add_crenellated_parapet_cg(-36.5, -26.0, -51.2, -41.5, 19.60, sides=("e", "w", "n", "s"))
    mb.add_hip_roof_cg("atcu_roof_slate", -36.3, -26.2, -51.0, -41.7, 19.60, 20.90, inset_u=2.0, inset_v=2.0)

    z3 = [(1.0, 3.3), (5.2, 7.8), (9.6, 12.6)]
    mb.add_window_grid_u(-6.16, +1.0, [-49.0, -45.5, -42.0, -38.5, -35.0, -31.5], z3, win_w=1.70)
    mb.add_window_grid_v(-52.00, -1.0, [-35.0, -30.0, -25.0, -20.0, -15.0, -10.5], z3, win_w=1.70)
    return mb


def build_wing_w3_1925(
    ct: CampusTransform,
    w3_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """1925 Perpendicular Gothic North Auditorium (Slate Ridge 62.16 m + 4 Copper-Domed Turrets 65.20 m + 5 Chapel Windows)."""
    mb = CampusMeshBuilder(ct, "atcu_w3_1925_hd")
    z_parapet = 18.30  # 58.65 m NAVD88
    _add_wing_shell_walls(
        mb, w3_poly, ext_boundary,
        z_parapet=z_parapet, brick_split_z=3.80,
        ext_portals=ext_portals, internal_min_z=12.40,
        top_mat="atcu_roof_slate",
    )
    # Auditorium Hall Massing Box & Blind-Arcaded Limestone Parapet
    au0, au1, av0, av1 = -36.40, -16.20, +30.20, +64.40
    mb.add_crenellated_parapet_cg(au0, au1, av0, av1, z_parapet, sides=("e", "w", "n", "s"))
    # Steeply pitched dark slate auditorium ridge (62.16 m NAVD88 = +21.81 m local)
    mb.add_gable_roof_cg("atcu_roof_slate", "atcu_brick_buff", au0 + 0.3, au1 - 0.3, av0 + 0.3, av1 - 0.3, z_parapet + 0.10, 21.81, ridge_axis="v")
    # Central copper spire fleche
    mb.add_octagonal_turret_cg("atcu_limestone", "atcu_roof_copper", 0.5 * (au0 + au1), 0.5 * (av0 + av1), 0.70, 21.60, 23.20, 26.20)
    # 4 Signature Copper-Domed Octagonal Corner Turrets peaking at 65.20 m NAVD88 (+24.85 m local)
    for tu in (au0 + 0.35, au1 - 0.35):
        for tv in (av0 + 0.35, av1 - 0.35):
            mb.add_octagonal_turret_cg("atcu_limestone", "atcu_roof_copper", tu, tv, 1.05, 0.0, 21.60, 24.85)

    # 5 Monumental Tall Pointed Gothic Chapel Windows along both East & West auditorium elevations + buttress piers
    bay_vs = [34.5, 40.8, 47.2, 53.6, 60.0]
    mb.add_window_grid_u(au1 + 0.04, +1.0, bay_vs, [(3.5, 14.8)], win_w=2.35, win_mat="atcu_window_chapel")
    mb.add_window_grid_u(au0 - 0.04, -1.0, bay_vs, [(3.5, 14.8)], win_w=2.35, win_mat="atcu_window_chapel")
    for bv_p in [31.5, 37.6, 44.0, 50.4, 56.8, 63.0]:
        mb.add_box_cg("atcu_limestone", au1 - 0.1, au1 + 0.45, bv_p - 0.42, bv_p + 0.42, -0.5, z_parapet + 0.25)
        mb.add_box_cg("atcu_limestone", au0 - 0.45, au0 + 0.1, bv_p - 0.42, bv_p + 0.42, -3.5, z_parapet + 0.25)
    # North Gable Facing St. Marks Triple Lancet
    mb.add_window_grid_v(av1 + 0.04, +1.0, [-29.5, -26.3, -23.1], [(4.5, 15.2)], win_w=2.10, win_mat="atcu_window_chapel")

    # East Auditorium Foyer Wing (-4.55) windows
    mb.add_window_grid_u(-4.55, +1.0, [+29.5, +33.0, +36.5], [(1.0, 3.6), (5.5, 8.2)], win_w=1.65)
    return mb


def build_wing_w4_1937_pool(
    ct: CampusTransform,
    w4_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """1937 West Indoor Pool Natatorium (49.75 m parapet + signature green copper gable 53.65 m + 5 field-side arches)."""
    mb = CampusMeshBuilder(ct, "atcu_w4_1937_pool_hd")
    _add_wing_shell_walls(
        mb, w4_poly, ext_boundary,
        z_parapet=9.40, brick_split_z=1.80,
        ext_portals=ext_portals, internal_min_z=7.70,
        top_mat="atcu_roof_tpo",
    )
    # Green patinated standing-seam copper gable over main Natatorium pool volume (13.30 m = 53.65 m NAVD88)
    mb.add_box_cg("atcu_limestone", -46.9, -27.8, -21.8, +18.8, 9.00, 9.55)
    mb.add_gable_roof_cg("atcu_roof_copper", "atcu_brick_buff", -46.7, -28.0, -21.5, +18.5, 9.50, 13.30, ridge_axis="v")
    # 5 Arched Pool Hall Windows facing Warriors Field
    mb.add_window_grid_u(-46.90, -1.0, [-16.0, -10.5, +5.5, +10.5, +15.0], [(1.6, 7.2)], win_w=2.15, win_mat="atcu_window_chapel")
    # Portal 18 Field Exit Doors at v = -1.40, z = -0.95
    mb.add_tudor_portal_u(-46.90, -1.40, 2.60, 2.65, FIELD_Z_LOCAL + 0.20, out_sign=-1.0, with_frieze=False, reveal_depth=0.45)
    return mb


def build_wing_w5_1937_ngym(
    ct: CampusTransform,
    w5_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """1937 North Gym (55.33 m parapet + 4 arched south windows) & Gallery Connector."""
    mb = CampusMeshBuilder(ct, "atcu_w5_1937_ngym_hd")
    _add_wing_shell_walls(
        mb, w5_poly, ext_boundary,
        z_parapet=14.98, brick_split_z=2.00,
        ext_portals=ext_portals, internal_min_z=8.40,
        top_mat="atcu_roof_tpo",
    )
    mb.add_crenellated_parapet_cg(-81.0, -44.8, +48.4, +68.1, 14.98, sides=("s", "n", "w"))
    # 4 Arched South Gym Windows overlooking inner court & bleachers
    mb.add_window_grid_v(+48.35, -1.0, [-74.0, -67.0, -60.0, -53.0], [(3.2, 11.4)], win_w=2.45, win_mat="atcu_window_chapel")
    # North St. Marks clerestory windows
    mb.add_window_grid_v(+68.05, +1.0, [-74.0, -66.0, -58.0, -50.0], [(4.5, 11.4)], win_w=2.45, win_mat="atcu_window_chapel")
    return mb


def build_wing_w6_1961(
    ct: CampusTransform,
    w6_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """1961 Southwest Cafeteria Commons (2-st 46.10m, 4-st 56.64m, Penthouse 59.25m + Covered West Entry Portico)."""
    mb = CampusMeshBuilder(ct, "atcu_w6_1961_hd")
    _add_wing_shell_walls(
        mb, w6_poly, ext_boundary,
        z_parapet=16.29, brick_split_z=2.20,
        ext_portals=_expand_portico_carves(ext_portals), internal_min_z=4.30,
        top_mat="atcu_roof_tpo",
    )
    # 1961 SW Stairwell / Mechanical Penthouse peaking at 59.25 m NAVD88 (+18.90 m local)
    mb.add_box_cg("atcu_brick_buff", -58.0, -47.0, -70.0, -58.0, 16.20, 18.90, add_col=True)
    mb.add_box_cg("atcu_roof_tpo", -58.2, -46.8, -70.2, -57.8, 18.85, 19.05)

    # Lower 2-Story West Cafeteria Portico Canopy overlooking Warriors Field + Crimson Entrance into Portal 19!
    mb.add_box_cg("atcu_limestone", -74.35, -70.65, -45.6, -40.4, 2.35, 3.40, add_col=True)
    mb.add_box_cg("atcu_limestone", -74.2, -73.6, -45.5, -44.6, FIELD_Z_LOCAL, 2.40, add_col=True)
    mb.add_box_cg("atcu_limestone", -74.2, -73.6, -41.4, -40.5, FIELD_Z_LOCAL, 2.40, add_col=True)
    mb.add_box_cg("atcu_plaza_paver", -74.6, -70.50, -45.8, -40.2, FIELD_Z_LOCAL - 0.15, FIELD_Z_LOCAL + 0.20, add_col=True)
    mb.add_tudor_portal_u(-70.65, -43.00, 2.60, 2.65, FIELD_Z_LOCAL + 0.20, out_sign=-1.0, with_frieze=False, reveal_depth=0.45)

    # Modernist horizontal window bands clipped strictly within actual South & West facade widths
    mb.add_window_grid_u(-71.35, -1.0, [-51.5, -47.5, -39.0, -35.5], [(4.5, 7.0), (8.8, 11.4), (12.8, 15.2)], win_w=2.30)
    mb.add_window_grid_v(-77.20, -1.0, [-60.5, -55.5, -50.5, -45.5], [(1.2, 3.6), (5.0, 7.6), (9.2, 11.8), (13.0, 15.4)], win_w=2.40)
    return mb


def build_wing_w7_2017(
    ct: CampusTransform,
    w7_poly: Polygon | MultiPolygon,
    ext_boundary: Polygon,
    ext_portals: list[dict[str, Any]],
) -> CampusMeshBuilder:
    """2017 STV Annex (Green Copper Perimeter Hip Roof 53.55 m, Central Skylight Court, Elevated Skybridge & Glass Portico)."""
    mb = CampusMeshBuilder(ct, "atcu_w7_2017_hd")
    z_eave = 10.20  # 50.55 m NAVD88
    _add_wing_shell_walls(
        mb, w7_poly, ext_boundary,
        z_parapet=z_eave, brick_split_z=1.50,
        ext_portals=_expand_portico_carves(ext_portals), internal_min_z=9.30,
        top_mat="atcu_roof_tpo",
    )
    # Green Standing-Seam Copper Perimeter Hipped Roof Ring (eave 10.20m -> ridge 13.20m = 53.55m NAVD88)
    u0, u1, v0, v1 = -132.5, -92.2, +45.4, +69.6
    # Sloped outer hip ring around inner sunken court (-122..-101, +50..+64)
    cu0, cu1, cv0, cv1 = -124.0, -100.5, +50.5, +64.5
    mb.add_quad_cg("atcu_roof_copper", (u0, v0, z_eave), (u1, v0, z_eave), (cu1, cv0, 13.20), (cu0, cv0, 13.20), 0.25, collidable=True)
    mb.add_quad_cg("atcu_roof_copper", (u1, v1, z_eave), (u0, v1, z_eave), (cu0, cv1, 13.20), (cu1, cv1, 13.20), 0.25, collidable=True)
    mb.add_quad_cg("atcu_roof_copper", (u0, v1, z_eave), (u0, v0, z_eave), (cu0, cv0, 13.20), (cu0, cv1, 13.20), 0.25, collidable=True)
    mb.add_quad_cg("atcu_roof_copper", (u1, v0, z_eave), (u1, v1, z_eave), (cu1, cv1, 13.20), (cu1, cv0, 13.20), 0.25, collidable=True)
    # Central skylight court louver monitor
    mb.add_box_cg("atcu_glass_curtain", cu0 + 2.5, cu1 - 2.5, cv0 + 2.0, cv1 - 2.0, 10.1, 11.8, add_col=True)
    mb.add_box_cg("atcu_roof_copper", cu0 + 2.3, cu1 - 2.3, cv0 + 1.8, cv1 - 1.8, 11.8, 12.15)

    # Elevated Glass-and-Brick Skybridge linking 2017 Competition Gym to 1937 North Gym (u=-92.7..-80.4, v=+55.6..+60.8)
    mb.add_box_cg("atcu_brick_buff", -92.7, -80.4, +55.6, +60.8, 3.80, 5.10, add_col=True)
    mb.add_box_cg("atcu_roof_tpo", -92.8, -80.3, +55.5, +60.9, 5.05, 5.25, add_col=True)
    mb.add_box_cg("atcu_glass_curtain", -92.5, -80.6, +55.7, +60.7, 0.20, 3.80)
    mb.add_box_cg("atcu_plaza_paver", -92.7, -80.4, +55.6, +60.8, FIELD_Z_LOCAL - 0.10, FIELD_Z_LOCAL + 0.20, add_col=True)

    # Covered South Portico Entrance into Portal 20 (u=-98.50, v=+45.17..+46.85, clear East of BIN 5165063!)
    mb.add_box_cg("atcu_limestone", -101.2, -95.8, +43.8, +46.9, 2.35, 3.20, add_col=True)
    mb.add_box_cg("atcu_plaza_paver", -101.4, -95.6, +43.6, +46.9, FIELD_Z_LOCAL - 0.10, FIELD_Z_LOCAL + 0.20, add_col=True)
    mb.add_box_cg("atcu_door_crimson", -99.95, -99.80, +45.4, +46.85, FIELD_Z_LOCAL + 0.20, FIELD_Z_LOCAL + 2.80)
    mb.add_box_cg("atcu_door_crimson", -97.20, -97.05, +45.4, +46.85, FIELD_Z_LOCAL + 0.20, FIELD_Z_LOCAL + 2.80)

    # Contemporary Glass Curtain Bays on South & West & North facades (clipped clear of u=-98.50 portal & B2)
    mb.add_window_grid_v(+45.45, -1.0, [-126.0, -120.0, -112.0, -106.0], [(1.5, 4.6), (5.8, 9.0)], win_w=4.00, win_mat="atcu_glass_curtain")
    mb.add_window_grid_u(-132.60, -1.0, [+50.5, +57.5, +64.5], [(1.5, 4.6), (5.8, 9.0)], win_w=4.40, win_mat="atcu_glass_curtain")
    mb.add_window_grid_v(+69.50, +1.0, [-126.0, -118.0, -110.0, -102.0], [(1.5, 4.6), (5.8, 9.0)], win_w=4.40, win_mat="atcu_glass_curtain")
    return mb


def build_bleachers_b2(ct: CampusTransform, foot_b2_cg: Polygon) -> CampusMeshBuilder:
    """BIN 5165063 Sloped Aluminum Stadium Grandstand & Press Deck overlooking Warriors Field (keeps Portal 20 clear!)."""
    mb = CampusMeshBuilder(ct, "atcu_b2_bleachers_hd")
    b = foot_b2_cg.bounds
    u0, v0, u1, v1 = b[0], b[1], b[2], b[3]
    # 10-Tier Silver Aluminum Stadium Bleachers rising cleanly within BIN 5165063 footprint from Trackside (+38.5) up to Rear Press Apron (+44.6)
    bu0, bu1 = max(u0 + 0.5, -139.0), min(u1 - 0.5, -105.0)
    n_tiers = 8
    for tier in range(n_tiers):
        frac = tier / n_tiers
        tv0 = 39.2 + frac * 5.2
        tv1 = tv0 + 0.65
        tz_top = FIELD_Z_LOCAL + 0.45 + tier * 0.45
        mb.add_box_cg("atcu_bleacher_alum", bu0, bu1, tv0, tv1, tz_top - 0.35, tz_top, add_col=True, target="both")
    # Masonry undercroft & rear press box observation deck matching OTI BIN 5165063 peak (46.035 m = +5.685 m local)
    mb.add_box_cg("atcu_brick_buff", bu0, bu1, +43.8, +45.1, FIELD_Z_LOCAL - 1.2, +5.20, add_col=True, target="both")
    mb.add_box_cg("atcu_limestone", bu0 - 0.1, bu1 + 0.1, +43.7, +45.2, +5.15, +5.685, add_col=True, target="both")
    mb.add_window_grid_v(+43.78, -1.0, [0.5 * (bu0 + bu1) - 4.0, 0.5 * (bu0 + bu1) + 4.0], [(2.4, 4.6)], win_w=3.20, win_mat="atcu_glass_curtain")
    mb.add_box_cg("atcu_iron_fence", bu0, bu1, +39.0, +39.15, FIELD_Z_LOCAL, FIELD_Z_LOCAL + 1.05, add_col=True, target="both")
    return mb


def build_fieldhouse_b3(ct: CampusTransform, foot_b3_cg: Polygon) -> CampusMeshBuilder:
    """BIN 5166146 Athletic Track Fieldhouse Pavilion near East Track Apron."""
    mb = CampusMeshBuilder(ct, "atcu_b3_fieldhouse_hd")
    b = foot_b3_cg.bounds
    u0, v0, u1, v1 = b[0], b[1], b[2], b[3]
    mb.add_prism_cg("atcu_brick_buff", foot_b3_cg, FIELD_Z_LOCAL - 1.2, 3.10, roof_mat="atcu_roof_slate", add_col=True, target="both")
    mb.add_gable_roof_cg("atcu_roof_slate", "atcu_brick_buff", u0, u1, v0, v1, 3.05, 4.73, ridge_axis="u", add_col=True)
    # Fieldhouse service window & crimson equipment door
    vc = 0.5 * (v0 + v1)
    mb.add_box_cg("atcu_door_crimson", u0 - 0.05, u0 + 0.05, vc - 1.0, vc + 1.0, FIELD_Z_LOCAL, FIELD_Z_LOCAL + 2.30)
    return mb


def _make_oval_ring(cu: float, cv: float, rx: float, ry: float, tilt_deg: float, n: int = 48) -> Polygon:
    rad = math.radians(tilt_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    pts = []
    for k in range(n):
        t = 2.0 * math.pi * k / n
        # Stadium curve: slightly squarer superellipse for authentic 8-lane 400m track!
        ct = math.cos(t)
        st = math.sin(t)
        lx = math.copysign(abs(ct) ** 0.85, ct) * rx
        ly = math.copysign(abs(st) ** 0.85, st) * ry
        pts.append((cu + lx * ca - ly * sa, cv + lx * sa + ly * ca))
    return Polygon(pts)


def build_campus_grounds(
    ct: CampusTransform,
    lot_cg: Polygon | None,
    foot_cg: Polygon,
    stage: str = "full",
) -> CampusMeshBuilder:
    """Build measured Curtis campus terrain terraces, East Plaza steps/walks, Retaining Walls, Warriors Turf Field, Track & Lighting."""
    mb = CampusMeshBuilder(ct, "atcu_campus_grounds_hd")

    # 1. East Tower Approach Steps & Semicircular Historic Entry Plaza (BOTH slice1 & full!)
    # Gentle wide stone steps outside Portal 0: z = 0.00 at u=-0.22..+0.40 down to -0.48 at u=+2.80
    # Kept strictly below z=+0.05m so Check 07 horizontal ray (z=1.15m) is 100% clear!
    steps = [
        (-0.25, +0.45, -3.4, +3.4, -0.02, 0.00),
        (+0.45, +1.05, -3.6, +3.6, -0.14, -0.10),
        (+1.05, +1.65, -3.8, +3.8, -0.26, -0.22),
        (+1.65, +2.35, -4.0, +4.0, -0.38, -0.34),
        (+2.35, +3.35, -4.4, +4.4, -0.50, -0.46),
    ]
    for u0, u1, v0, v1, zb, zt in steps:
        mb.add_box_cg("atcu_limestone", u0, u1, v0, v1, zb - 0.45, zt, add_col=True, target="both")

    # Side steps for 1924 Lateral Portals (v = -13.5 and v = +13.5 at u = -2.02..+0.40)
    for vc_lat in (-13.50, +13.50):
        mb.add_box_cg("atcu_limestone", -2.25, -0.50, vc_lat - 1.8, vc_lat + 1.8, -0.35, 0.00, add_col=True, target="both")
        mb.add_box_cg("atcu_limestone", -0.50, +0.35, vc_lat - 2.0, vc_lat + 2.0, -0.48, -0.22, add_col=True, target="both")

    # East Semicircular Plaza Walkways + Circular Flagpole Plaza + Hedges (from 2024 Ortho + 01.jpg/02.jpg)
    plaza_z = -0.50  # 39.85 m NAVD88 matching DEM along Hamilton/Curtis Pl
    mb.add_box_cg("atcu_plaza_paver", +0.10, +24.5, -28.0, +28.0, plaza_z - 0.35, plaza_z, add_col=True, target="both")
    # Recessed hyphen plaza terraces connecting 1924 lateral steps (-2.02..+0.12) smoothly to East Plaza
    mb.add_box_cg("atcu_plaza_paver", -2.02, +0.12, -17.0, -4.85, plaza_z - 0.35, plaza_z + 0.02, add_col=True, target="both")
    mb.add_box_cg("atcu_plaza_paver", -2.02, +0.12, +4.85, +17.0, plaza_z - 0.35, plaza_z + 0.02, add_col=True, target="both")
    # Flagpole circle & base (u = +14.0, v = 0.0) with sleek aluminum mast
    flag_circle = Point(14.0, 0.0).buffer(5.2, resolution=16)
    mb.add_prism_cg("atcu_limestone", flag_circle, plaza_z - 0.1, plaza_z + 0.12, add_col=True, target="both")
    mb.add_box_cg("atcu_iron_fence", 13.75, 14.25, -0.25, +0.25, plaza_z + 0.12, plaza_z + 0.70, add_col=True, target="both")
    mb.add_box_cg("atcu_bleacher_alum", 13.92, 14.08, -0.08, +0.08, plaza_z + 0.70, plaza_z + 12.80, add_col=True, target="both")
    # Clipped Boxwood Hedges framing East Plaza Walkway
    for hv0, hv1 in ((-15.5, -6.5), (+6.5, +15.5)):
        mb.add_box_cg("atcu_hedge_green", +4.2, +5.4, hv0, hv1, plaza_z, plaza_z + 0.95, add_col=True, target="both")
    # Lawn borders flanking East Plaza
    mb.add_box_cg("atcu_lawn_grass", +0.2, +24.0, -34.0, -28.0, plaza_z - 0.4, plaza_z - 0.02, add_col=True, target="both")
    mb.add_box_cg("atcu_lawn_grass", +0.2, +24.0, +28.0, +36.0, plaza_z - 0.4, plaza_z - 0.02, add_col=True, target="both")

    if stage == "slice1":
        return mb

    # 2. FULL CAMPUS GROUNDS: Warriors Field, 8-Lane Track, Lighting, Fences, Retaining Walls, Service Drive
    fc_u, fc_v, f_tilt = -126.0, -4.0, -4.1  # Surveyed field center in CampusGrid (114m x 53m pitch)
    track_outer = _make_oval_ring(fc_u, fc_v, 70.0, 39.5, f_tilt, n=48)
    track_inner = _make_oval_ring(fc_u, fc_v, 58.0, 27.5, f_tilt, n=48)
    track_ring = track_outer.difference(track_inner)

    # Outer lawn apron covering entire western field bowl around track
    bowl_pad = box(-206.0, -68.0, -47.0, +45.0).difference(foot_cg.buffer(0.05))
    field_bowl = bowl_pad.difference(track_outer)
    mb.add_prism_cg("atcu_lawn_grass", field_bowl, FIELD_Z_LOCAL - 2.60, FIELD_Z_LOCAL - 0.03, add_col=True, target="both")

    # 8-Lane Synthetic Track Ring (39.200 m NAVD88 = -1.150 m local)
    mb.add_prism_cg("atcu_track_asphalt", track_ring, FIELD_Z_LOCAL - 0.50, FIELD_Z_LOCAL - 0.01, add_col=True, target="both")

    # Warriors Synthetic Turf Field Quad (exact UV-mapped 1024x512 WARRIORS endzones + 5yd stripes + crest!)
    rad = math.radians(f_tilt)
    ca, sa = math.cos(rad), math.sin(rad)
    hw_l, hh_w = 57.0, 26.8
    field_pts = [
        (fc_u + lx * ca - ly * sa, fc_v + lx * sa + ly * ca, FIELD_Z_LOCAL)
        for lx, ly in ((-hw_l, -hh_w), (hw_l, -hh_w), (hw_l, hh_w), (-hw_l, hh_w))
    ]
    mb.add_quad_cg("atcu_turf_field", *field_pts, collidable=True, uv_exact=True, target="both")
    # Fill remaining oval inner D-zones seamlessly with grass collar under field plane (-0.015m)
    mb.add_prism_cg("atcu_lawn_grass", track_inner, FIELD_Z_LOCAL - 0.50, FIELD_Z_LOCAL - 0.02, add_col=True, target="both")

    # 4 Stadium Floodlight Poles + Football Goalposts (E & W endzones)
    for pu, pv in ((-184.0, -34.0), (-184.0, +24.0), (-68.0, -34.0), (-68.0, +22.0)):
        mb.add_box_cg("atcu_iron_fence", pu - 0.25, pu + 0.25, pv - 0.25, pv + 0.25, FIELD_Z_LOCAL, FIELD_Z_LOCAL + 18.5, add_col=True, target="both")
        mb.add_box_cg("atcu_limestone", pu - 1.6, pu + 1.6, pv - 0.4, pv + 0.4, FIELD_Z_LOCAL + 18.0, FIELD_Z_LOCAL + 19.1)
    for gp_x in (-52.5, +52.5):
        g_u = fc_u + gp_x * ca
        g_v = fc_v + gp_x * sa
        mb.add_box_cg("atcu_bleacher_alum", g_u - 0.12, g_u + 0.12, g_v - 2.9, g_v + 2.9, FIELD_Z_LOCAL + 3.05, FIELD_Z_LOCAL + 3.20)
        mb.add_box_cg("atcu_bleacher_alum", g_u - 0.12, g_u + 0.12, g_v - 2.9, g_v - 2.75, FIELD_Z_LOCAL + 3.20, FIELD_Z_LOCAL + 9.10)
        mb.add_box_cg("atcu_bleacher_alum", g_u - 0.12, g_u + 0.12, g_v + 2.75, g_v + 2.9, FIELD_Z_LOCAL + 3.20, FIELD_Z_LOCAL + 9.10)
        mb.add_box_cg("atcu_bleacher_alum", g_u - 0.12, g_u + 0.12, g_v - 0.08, g_v + 0.08, FIELD_Z_LOCAL, FIELD_Z_LOCAL + 3.05)

    # South Service Drive / Hamilton Ave Parking Apron (v=-80..-58, u=-75..+18) with deep stone skirt
    mb.add_box_cg("atcu_asphalt_drive", -74.0, +18.0, -79.5, -56.0, FIELD_Z_LOCAL - 2.40, FIELD_Z_LOCAL, add_col=True, target="both")
    # North St. Marks Courtyard Apron & Bleacher Terrace Soil/Plinth (eliminates any under-wing sky seams on North slope!)
    north_court = box(-140.0, +38.0, -14.0, +72.0).difference(foot_cg.buffer(0.02))
    mb.add_prism_cg("atcu_plaza_paver", north_court, FIELD_Z_LOCAL - 11.50, FIELD_Z_LOCAL - 0.05, add_col=True, target="both")
    # East Plaza Stone Retaining Skirt down to Hamilton/St. Marks Curb Grades
    mb.add_box_cg("atcu_limestone", +24.1, +24.6, -34.0, +36.0, -3.50, plaza_z, add_col=True, target="both")
    mb.add_box_cg("atcu_limestone", +0.2, +24.6, -34.0, -33.6, -3.50, plaza_z, add_col=True, target="both")
    mb.add_box_cg("atcu_limestone", +0.2, +24.6, +35.6, +36.0, -5.50, plaza_z, add_col=True, target="both")

    # Perimeter Limestone Retaining Walls & Campus Iron Fencing (St. Marks North Slope & Field Boundaries)
    # 1. North St. Marks Pl Retaining Wall descending smoothly with DEM
    ret_segs = [(-198.0, +68.0, -135.0, +70.0), (-202.0, -66.0, -202.0, +66.0), (-202.0, -66.0, -76.0, -74.0)]
    for ru0, rv0, ru1, rv1 in ret_segs:
        z_a = min(ct.dem_z_rel_at_cg(ru0, rv0), FIELD_Z_LOCAL) - 0.5
        z_b = min(ct.dem_z_rel_at_cg(ru1, rv1), FIELD_Z_LOCAL) - 0.5
        z_lo = min(z_a, z_b) - 1.5
        mb.add_quad_cg("atcu_limestone", (ru0, rv0, z_lo), (ru1, rv1, z_lo), (ru1, rv1, FIELD_Z_LOCAL + 0.85), (ru0, rv0, FIELD_Z_LOCAL + 0.85), 0.25, collidable=True, target="both")
        mb.add_quad_cg("atcu_iron_fence", (ru0, rv0, FIELD_Z_LOCAL + 0.85), (ru1, rv1, FIELD_Z_LOCAL + 0.85), (ru1, rv1, FIELD_Z_LOCAL + 2.55), (ru0, rv0, FIELD_Z_LOCAL + 2.55), 0.50, collidable=True, target="both")

    return mb


def build_lod1_and_slod1(
    ct: CampusTransform,
    partition: dict[str, Polygon],
    stage: str = "full",
) -> tuple[CampusMeshBuilder, CampusMeshBuilder]:
    """Build consolidated low-poly LOD1 (650m) and landmark SLOD1 (2400m) campus silhouettes."""
    l1 = CampusMeshBuilder(ct, "atcu_campus_lod1")
    sl1 = CampusMeshBuilder(ct, "atcu_campus_slod1")

    wings_to_add = [
        ("W1_1904", 18.60, "atcu_roof_slate"),
    ]
    if stage == "full":
        wings_to_add.extend([
            ("W2_1922", 15.10, "atcu_roof_slate"),
            ("W3_1925", 18.30, "atcu_roof_slate"),
            ("W4_1937_pool", 9.50, "atcu_roof_copper"),
            ("W5_1937_ngym", 14.98, "atcu_roof_tpo"),
            ("W6_1961", 16.29, "atcu_roof_tpo"),
            ("W7_2017", 10.20, "atcu_roof_copper"),
        ])

    for mb, simp in ((l1, 0.45), (sl1, 1.40)):
        for k, h, rmat in wings_to_add:
            p = partition[k].simplify(simp, preserve_topology=True)
            mb.add_prism_cg("atcu_brick_buff", p, -2.5, h, roof_mat=rmat, cap_top=True)
        # Signature 1904 5-story Tower crown (67.50 m = +27.15 m local) visible from St. George Ferry & Staten Island Expy!
        mb.add_box_cg("atcu_brick_buff", -9.6, 0.05, -4.85, +4.85, 18.50, 27.15)
        mb.add_box_cg("atcu_limestone", -9.6, 0.05, -4.85, +4.85, 27.15, 28.40)
        if stage == "full":
            mb.add_gable_roof_cg("atcu_roof_slate", "atcu_brick_buff", -36.4, -16.2, +30.2, +64.4, 18.30, 21.81, ridge_axis="v", add_col=False)
            mb.add_gable_roof_cg("atcu_roof_copper", "atcu_brick_buff", -46.7, -28.0, -21.5, +18.5, 9.50, 13.30, ridge_axis="v", add_col=False)
            mb.add_box_cg("atcu_turf_field", -183.0, -69.0, -30.8, +22.8, FIELD_Z_LOCAL - 0.1, FIELD_Z_LOCAL)

    return l1, sl1


def _cut_1d_wall_rect(
    span_0: float,
    span_1: float,
    z_0: float,
    z_1: float,
    openings: list[tuple[float, float, float, float]],
) -> list[tuple[float, float, float, float]]:
    """Split a planar wall rectangle [span_0..span_1] x [z_0..z_1] around rectangular doorway/portal openings."""
    if not openings:
        return [(span_0, span_1, z_0, z_1)]
    valid = [
        (max(span_0, a), min(span_1, b), max(z_0, zb), min(z_1, zt))
        for a, b, zb, zt in openings
        if min(span_1, b) > max(span_0, a) + 0.04 and min(z_1, zt) > max(z_0, zb) + 0.04
    ]
    if not valid:
        return [(span_0, span_1, z_0, z_1)]
    xs = sorted({span_0, span_1} | {a for a, _, _, _ in valid} | {b for _, b, _, _ in valid})
    rects: list[tuple[float, float, float, float]] = []
    for i in range(len(xs) - 1):
        xa, xb = xs[i], xs[i + 1]
        if xb - xa < 0.03:
            continue
        mid_x = 0.5 * (xa + xb)
        sub_ops = sorted([(zb, zt) for a, b, zb, zt in valid if a <= mid_x <= b])
        cz = z_0
        for zb, zt in sub_ops:
            if zb > cz + 0.03:
                rects.append((xa, xb, cz, zb))
            cz = max(cz, zt)
        if z_1 > cz + 0.03:
            rects.append((xa, xb, cz, z_1))
    return rects


def build_interior_mlo_shell(
    ct: CampusTransform,
    blueprint: dict[str, Any],
) -> tuple[CampusMeshBuilder, dict[int, CampusMeshBuilder]]:
    """Build connected walkable school MLO visual shell (`atcu_curtis_int_shell.ydr`) & per-room collision builders."""
    vis_mb = CampusMeshBuilder(ct, "atcu_curtis_int_shell")
    room_cols: dict[int, CampusMeshBuilder] = {}
    portals = blueprint["portals"]

    def _gather_openings(room: dict[str, Any], side: str) -> list[tuple[float, float, float, float]]:
        ops = []
        rid = room["room_index"]
        for p in portals:
            if p["room_from"] != rid and p["room_to"] != rid:
                continue
            cs = p["corners_cg"]
            us = [c[0] for c in cs]
            vs = [c[1] for c in cs]
            zs = [c[2] for c in cs]
            du, dv = max(us) - min(us), max(vs) - min(vs)
            cu, cv = 0.5 * (min(us) + max(us)), 0.5 * (min(vs) + max(vs))
            if side == "w" and du < 0.06 and abs(cu - room["u_min"]) < 0.35:
                ops.append((min(vs), max(vs), min(zs), max(zs)))
            elif side == "e" and du < 0.06 and abs(cu - room["u_max"]) < 0.35:
                ops.append((min(vs), max(vs), min(zs), max(zs)))
            elif side == "s" and dv < 0.06 and abs(cv - room["v_min"]) < 0.35:
                ops.append((min(us), max(us), min(zs), max(zs)))
            elif side == "n" and dv < 0.06 and abs(cv - room["v_max"]) < 0.35:
                ops.append((min(us), max(us), min(zs), max(zs)))
        return ops

    def _emit_int_quad(rm_mb: CampusMeshBuilder, mat: str, p0, p1, p2, p3, uv_scale: float = 0.25, add_col: bool = True) -> None:
        vis_mb.add_quad_cg(mat, p0, p1, p2, p3, uv_scale=uv_scale, collidable=False, target="vis")
        if add_col:
            rm_mb.add_quad_cg(mat, p0, p1, p2, p3, uv_scale=uv_scale, target="col")

    for r in blueprint["rooms"]:
        rid = int(r["room_index"])
        r_col = CampusMeshBuilder(ct, f"mlo_room_{rid}")
        room_cols[rid] = r_col
        u0, u1, v0, v1, z0, z1 = r["u_min"], r["u_max"], r["v_min"], r["v_max"], r["z_min"], r["z_max"]
        w_mat = r["wall_material"]
        c_mat = r["ceiling_material"]
        f_mat = r["floor_material"]
        rname = r["name"]

        # Ceiling (inward facing down: CCW seen from below)
        _emit_int_quad(r_col, c_mat, (u0, v1, z1), (u1, v1, z1), (u1, v0, z1), (u0, v0, z1), 0.25)

        # Interior Walls (strictly INWARD-facing CCW!) with exact portal cutouts
        for va, vb, zb, zt in _cut_1d_wall_rect(v0, v1, z0, z1, _gather_openings(r, "w")):
            _emit_int_quad(r_col, w_mat, (u0, va, zb), (u0, vb, zb), (u0, vb, zt), (u0, va, zt), 0.25)
        for va, vb, zb, zt in _cut_1d_wall_rect(v0, v1, z0, z1, _gather_openings(r, "e")):
            _emit_int_quad(r_col, w_mat, (u1, vb, zb), (u1, va, zb), (u1, va, zt), (u1, vb, zt), 0.25)
        for ua, ub, zb, zt in _cut_1d_wall_rect(u0, u1, z0, z1, _gather_openings(r, "s")):
            _emit_int_quad(r_col, w_mat, (ub, v0, zb), (ua, v0, zb), (ua, v0, zt), (ub, v0, zt), 0.25)
        for ua, ub, zb, zt in _cut_1d_wall_rect(u0, u1, z0, z1, _gather_openings(r, "n")):
            _emit_int_quad(r_col, w_mat, (ua, v1, zb), (ub, v1, zb), (ub, v1, zt), (ua, v1, zt), 0.25)

        # Room-specific Floors, Ramps, Staircases & Architectural Special Features!
        if rname == "rm_1904_stair_core":
            # Bottom F1 landing (v=2..4, z=0), Smooth 26.82-deg staircase up to F2 landing (v=13..14.8, z=4.55)
            sr = blueprint["stair_ramp"]
            su0, su1 = sr["u_min"], sr["u_max"]
            sv0, sv1 = sr["v_start"], sr["v_end"]
            sz0, sz1 = sr["z_start"], sr["z_end"]
            # Full F1 lower floor across east entry aisle so player walks in smoothly from Portal 2 (u=-12.68, v=2..4.4)
            _emit_int_quad(r_col, f_mat, (u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0), 0.30)
            # Smooth continuous collision ramp for stair flight (no snag!)
            r_col.add_quad_cg(f_mat, (su0, sv0, sz0), (su1, sv0, sz0), (su1, sv1, sz1), (su0, sv1, sz1), target="col")
            # Architectural visual stone treads + risers + oak handrails + top F2 landing bridging to Portal 5 (u=-12.68, v=13..14.8)
            n_steps = 22
            for s in range(n_steps):
                t_a = s / n_steps
                t_b = (s + 1) / n_steps
                va = sv0 + t_a * (sv1 - sv0)
                vb = sv0 + t_b * (sv1 - sv0)
                za = sz0 + t_a * (sz1 - sz0)
                zb = sz0 + t_b * (sz1 - sz0)
                vis_mb.add_quad_cg("atcu_limestone", (su0, va, zb), (su1, va, zb), (su1, vb, zb), (su0, vb, zb), 0.50)
                vis_mb.add_quad_cg("atcu_limestone", (su0, va, za), (su1, va, za), (su1, va, zb), (su0, va, zb), 0.50)
            # Solid F2 upper landing spanning full top bay (v=13.0..14.8, u=-18.2..-12.76) -> meets Portal 5!
            _emit_int_quad(r_col, f_mat, (u0, sv1, sz1), (u1, sv1, sz1), (u1, v1, sz1), (u0, v1, sz1), 0.30)
            # Side oak balustrades / handrails
            for rail_u in (su0 + 0.08, su1 - 0.08):
                vis_mb.add_quad_cg("atcu_int_wood_gym", (rail_u, sv0, sz0), (rail_u, sv1, sz1), (rail_u, sv1, sz1 + 0.95), (rail_u, sv0, sz0 + 0.95), 0.30)

        elif rname == "rm_1961_cafeteria_commons":
            # Main low cafeteria floor + smooth 6.77-deg east ADA ramp up to Portal 8 (u=-14.26, z=0.0)
            _emit_int_quad(r_col, f_mat, (u0, v0, z0), (-22.26, v0, z0), (-22.26, v1, z0), (u0, v1, z0), 0.25)
            # Side floor strips outside ramp + central smooth transition ramp (-22.26 -> -14.26, z=-0.95 -> 0.0)
            _emit_int_quad(r_col, f_mat, (-22.26, v0, z0), (u1, v0, z0), (u1, -45.2, z0), (-22.26, -45.2, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (-22.26, -40.8, z0), (u1, -40.8, z0), (u1, v1, z0), (-22.26, v1, z0), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (-22.26, -45.2, z0), (u1, -45.2, 0.0), (u1, -40.8, 0.0), (-22.26, -40.8, z0), 0.25)

        elif rname == "rm_1904_west_pool_link":
            # Full sloped gallery link (3.54 deg smooth ADA incline: u=-12.76 @ z=0.0 -> u=-28.14 @ z=-0.95)!
            _emit_int_quad(r_col, f_mat, (u0, v0, -0.95), (u1, v0, 0.0), (u1, v1, 0.0), (u0, v1, -0.95), 0.25)

        elif rname == "rm_1937_pool_hall":
            # Wide terrazzo perimeter deck around recessed Natatorium Pool Basin (-41.5..-33.0, -14.0..+12.0, bottom -2.25m)
            pu0, pu1, pv0, pv1, z_bot = -41.50, -33.00, -14.00, +12.00, -2.25
            _emit_int_quad(r_col, f_mat, (u0, v0, z0), (u1, v0, z0), (u1, pv0, z0), (u0, pv0, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (u0, pv1, z0), (u1, pv1, z0), (u1, v1, z0), (u0, v1, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (u0, pv0, z0), (pu0, pv0, z0), (pu0, pv1, z0), (u0, pv1, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (pu1, pv0, z0), (u1, pv0, z0), (u1, pv1, z0), (pu1, pv1, z0), 0.25)
            # Pool basin floor + side tiles + visual lane-striped pool water (non-collidable!)
            _emit_int_quad(r_col, "atcu_limestone", (pu0, pv0, z_bot), (pu1, pv0, z_bot), (pu1, pv1, z_bot), (pu0, pv1, z_bot), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (pu0, pv0, z_bot), (pu1, pv0, z_bot), (pu1, pv0, z0), (pu0, pv0, z0), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (pu1, pv1, z_bot), (pu0, pv1, z_bot), (pu0, pv1, z0), (pu1, pv1, z0), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (pu0, pv1, z_bot), (pu0, pv0, z_bot), (pu0, pv0, z0), (pu0, pv1, z0), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (pu1, pv0, z_bot), (pu1, pv1, z_bot), (pu1, pv1, z0), (pu1, pv0, z0), 0.25)
            vis_mb.add_quad_cg("atcu_pool_water", (pu0, pv0, z0 - 0.18), (pu1, pv0, z0 - 0.18), (pu1, pv1, z0 - 0.18), (pu0, pv1, z0 - 0.18), uv_exact=True)

        elif rname == "rm_1925_auditorium":
            # Rear level aisle (v=30.8..35.5, z=0.0) -> gentle raked seating floor (v=35.5..53.5, 0.0 -> -0.75) ->
            # orchestra pit (v=53.5..56.5, -0.75) -> elevated Proscenium Stage (+0.85, v=56.5..63.4) with crimson curtains!
            _emit_int_quad(r_col, f_mat, (u0, v0, 0.0), (u1, v0, 0.0), (u1, 35.5, 0.0), (u0, 35.5, 0.0), 0.25)
            _emit_int_quad(r_col, f_mat, (u0, 35.5, 0.0), (u1, 35.5, 0.0), (u1, 53.5, -0.75), (u0, 53.5, -0.75), 0.25)
            _emit_int_quad(r_col, f_mat, (u0, 53.5, -0.75), (u1, 53.5, -0.75), (u1, 56.5, -0.75), (u0, 56.5, -0.75), 0.25)
            # Proscenium stage & side stage steps
            _emit_int_quad(r_col, "atcu_int_wood_gym", (u0, 56.5, 0.85), (u1, 56.5, 0.85), (u1, v1, 0.85), (u0, v1, 0.85), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (u0, 56.5, -0.75), (u1, 56.5, -0.75), (u1, 56.5, 0.85), (u0, 56.5, 0.85), 0.25)
            # Dramatic Crimson Wing Curtains framing proscenium stage
            vis_mb.add_box_cg("atcu_door_crimson", u0 + 0.1, u0 + 3.2, 56.6, 57.2, 0.85, 8.80)
            vis_mb.add_box_cg("atcu_door_crimson", u1 - 3.2, u1 - 0.1, 56.6, 57.2, 0.85, 8.80)
            vis_mb.add_box_cg("atcu_door_crimson", u0 + 0.1, u1 - 0.1, 56.6, 57.2, 8.40, 10.60)

        elif rname == "rm_1937_north_gym":
            # Main hardwood floor + smooth 7.22-deg South Entry Ramp up to Portal 15 (u=-51..-47, v=49..56.5, z=0 -> -0.95)
            _emit_int_quad(r_col, f_mat, (u0, v0, z0), (-51.6, v0, z0), (-51.6, v1, z0), (u0, v1, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (-51.6, 56.5, z0), (u1, 56.5, z0), (u1, v1, z0), (-51.6, v1, z0), 0.25)
            _emit_int_quad(r_col, f_mat, (-46.8, v0, z0), (u1, v0, z0), (u1, 56.5, z0), (-46.8, 56.5, z0), 0.25)
            _emit_int_quad(r_col, "atcu_limestone", (-51.6, v0, 0.0), (-46.8, v0, 0.0), (-46.8, 56.5, z0), (-51.6, 56.5, z0), 0.25)

        else:
            # Standard flat room floor (Lobby, Spine, Library, Classrooms, F2 Corridor, Foyer, Annex, Gym)
            _emit_int_quad(r_col, f_mat, (u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0), 0.25)

        # Extra Gym Basketball Backboards & Folding Bleachers inside 2017 Competition Gym (Room 18)
        if rname == "rm_2017_competition_gym":
            for bu in (u0 + 2.2, u1 - 2.2):
                vc = 0.5 * (v0 + v1)
                vis_mb.add_box_cg("atcu_limestone", bu - 0.08, bu + 0.08, vc - 1.1, vc + 1.1, z0 + 3.05, z0 + 4.35)
                vis_mb.add_box_cg("atcu_door_crimson", bu - 0.35, bu + 0.35, vc - 0.28, vc + 0.28, z0 + 3.00, z0 + 3.08)
            # Indoor side wall wooden bleacher tiers along north wall
            for t in range(4):
                vb0 = v1 - 2.6 + t * 0.60
                vis_mb.add_box_cg("atcu_int_wood_gym", u0 + 4.0, u1 - 4.0, vb0, vb0 + 0.58, z0, z0 + 0.45 + t * 0.42, add_col=True)
                r_col.add_box_cg("atcu_int_wood_gym", u0 + 4.0, u1 - 4.0, vb0, vb0 + 0.58, z0, z0 + 0.45 + t * 0.42, target="col")

    return vis_mb, room_cols

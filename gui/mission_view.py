import argparse
import math
from pathlib import Path
import threading
import numpy as np
from PIL import Image, ImageDraw

NORMAL_VIEW = {
    "az_deg": 135,
    "el_deg": 30,
    "dist": 22.0,
    "center": [0.0, 0.0, 5.0],
}
MISSION_VIEW = {
    "az_deg": 250,
    "el_deg": 15,
    "dist": 28.0,      # the pass is drawn on its orbit's ring of the compressed scale, radius 14 at 550 km
    "center": [0.0, 5.0, 2.0],
}
# TASK-A38: the presets of the Scene settings dialog. "front" looks along the terminal's line of
# sight from behind it, "side" across it (the range runs left to right), "top" straight down.
VIEW_PRESETS = {
    "front": {"az_deg": 180, "el_deg": 6, "dist": 26.0, "center": [0.0, 1.0, 6.0]},
    "side": {"az_deg": 90, "el_deg": 6, "dist": 26.0, "center": [0.0, 0.0, 6.0]},
    "top": {"az_deg": 180, "el_deg": 89.4, "dist": 26.0, "center": [0.0, 0.0, 6.0]},
    "normal": NORMAL_VIEW,
    "mission": MISSION_VIEW,
}

# TASK-A38: what the scene settings hold. Nothing here reaches the tracking: the beacon's direction
# is always the simulation's, and these numbers only place the illustration around it.
SCENE_DEFAULTS = {
    "cam_x": 0.0, "cam_y": 0.0, "cam_z": 0.0,          # the terminal's offset, scene units
    "beacon_type": "ground", "beacon_km": None,        # None: the type's own default range
    "marker_size": 1.0, "marker_color": "white",
    "search_deg": 12.5,                                # the search region drawn, degrees wide
    "labels": True, "frustum": True, "los": True, "grid": True, "trail": True, "search_region": True,
    "altitude_km": 550.0, "lat_deg": 13.0, "incl_deg": 97.4,   # the mission pass (calculate_pass_geometry)
}
SCENE_RANGES = {
    "cam_x": (-10.0, 10.0), "cam_y": (-1.5, 8.0), "cam_z": (-10.0, 10.0),
    "beacon_km": (0.1, 1000.0), "marker_size": (0.5, 3.0), "search_deg": (4.0, 30.0),
    "altitude_km": (400.0, 1200.0), "lat_deg": (0.0, 80.0), "incl_deg": (30.0, 110.0),
}
SWITCHES = ("labels", "frustum", "los", "grid", "trail", "search_region")
# type: (name shown, default range in km); the satellite's default is the orbit altitude
BEACON_TYPES = {"ground": ("Ground terminal", 1.0), "uav": ("UAV", 5.0), "satellite": ("Satellite", None)}
MARKER_COLORS = {"white": (255, 255, 255), "red": (255, 90, 90), "green": (110, 235, 130),
                 "cyan": (90, 220, 255), "amber": (255, 195, 80), "magenta": (240, 120, 240)}
RANGE_TICKS_KM = (0.1, 1.0, 10.0, 100.0, 1000.0)
SEARCH_FOV_DEG = 12.5      # core's search field, and the 2000 x 2000 screen's angular width
CAMERA_FOV_DEG = (4.0, 3.0)


def display_radius(range_km):
    """Scene units for a range in km, compressed on a log scale so a beacon at 0.1 km and one at
    1,000 km both fit the picture: 0.1 km is 3.0 units, 1 km 6.0, 10 km 9.0, 100 km 12.0, 1,000 km 15.0."""
    return 6.0 + 3.0 * math.log10(min(1000.0, max(0.1, range_km)))


def beacon_angles(pan, tilt, truth_px, deg_per_px):
    """The beacon's direction in the terminal's frame, from the simulated truth: the camera's pan and
    tilt plus the beacon's offset from the image centre (image y grows downward). Unchanged by any
    scene setting."""
    return (pan + (truth_px[0] - 320.0) * deg_per_px, tilt - (truth_px[1] - 240.0) * deg_per_px)


def look_at(eye, target, up):
    f = target - eye
    norm_f = np.linalg.norm(f)
    if norm_f < 1e-6:
        f = np.array([0.0, 0.0, -1.0])
    else:
        f = f / norm_f
    r = np.cross(f, up)
    norm_r = np.linalg.norm(r)
    if norm_r < 1e-6:
        up = np.array([1.0, 0.0, 0.0]) if abs(up[1]) < 0.9 else np.array([0.0, 1.0, 0.0])
        r = np.cross(f, up)
        norm_r = np.linalg.norm(r)
    r = r / norm_r
    u = np.cross(r, f)

    mat = np.eye(4)
    mat[0, 0:3] = r
    mat[1, 0:3] = u
    mat[2, 0:3] = -f
    mat[0:3, 3] = [-np.dot(r, eye), -np.dot(u, eye), np.dot(f, eye)]
    return mat

def perspective(fov_y, aspect, near, far):
    f = 1.0 / math.tan(fov_y / 2.0)
    mat = np.zeros((4, 4))
    mat[0, 0] = f / aspect
    mat[1, 1] = f
    mat[2, 2] = (far + near) / (near - far)
    mat[2, 3] = (2 * far * near) / (near - far)
    mat[3, 2] = -1.0
    return mat

def project(pts, view_mat, proj_mat, width, height):
    if not len(pts):
        return np.empty((0, 3))
    ones = np.ones((len(pts), 1))
    pts4 = np.hstack([pts, ones])

    clip = pts4 @ view_mat.T @ proj_mat.T
    w = clip[:, 3:]
    w[w == 0] = 1e-6
    ndc = clip[:, :3] / w

    sc_x = (ndc[:, 0] + 1) * 0.5 * width
    sc_y = (1 - ndc[:, 1]) * 0.5 * height
    return np.hstack([sc_x[:, None], sc_y[:, None], ndc[:, 2:]])

def calculate_pass_geometry(altitude_km=550.0, lat_deg=13.0, inclination_deg=97.4, duration_s=600.0, dt=1.0):
    """Generates a demonstration pass geometry shaped like A27's records."""
    R_e = 6371.0
    mu = 3.986004418e5
    r = R_e + altitude_km
    omega_s = math.sqrt(mu / (r**3))
    omega_e = 7.2921159e-5

    times = np.arange(-duration_s/2, duration_s/2 + dt, dt)
    lat = math.radians(lat_deg)
    inc = math.radians(inclination_deg)

    sin_inc = math.sin(inc)
    if sin_inc != 0 and abs(math.sin(lat)) <= abs(sin_inc):
        u_0 = math.asin(math.sin(lat) / sin_inc)
    else:
        u_0 = math.pi/2

    u = u_0 + omega_s * times
    lon_node = 0.0

    xs = r * (np.cos(lon_node)*np.cos(u) - np.sin(lon_node)*np.sin(u)*math.cos(inc))
    ys = r * (np.sin(lon_node)*np.cos(u) + np.cos(lon_node)*np.sin(u)*math.cos(inc))
    zs = r * (np.sin(u)*math.sin(inc))

    theta_e = omega_e * times
    xg = R_e * np.cos(lat) * np.cos(theta_e)
    yg = R_e * np.cos(lat) * np.sin(theta_e)
    zg = np.full_like(times, R_e * np.sin(lat))

    dx, dy, dz = xs - xg, ys - yg, zs - zg

    sl, cl = math.sin(lat), math.cos(lat)
    st, ct = np.sin(theta_e), np.cos(theta_e)

    E = -st*dx + ct*dy
    N = -sl*ct*dx - sl*st*dy + cl*dz
    U = cl*ct*dx + cl*st*dy + sl*dz

    az = np.arctan2(E, N)
    el = np.arctan2(U, np.sqrt(E**2 + N**2))

    return [{"time": t, "az": np.degrees(a), "el": np.degrees(e)} for t, a, e in zip(times, az, el)]

def pt_from_spherical(r, az_deg, el_deg):
    a = math.radians(az_deg)
    e = math.radians(el_deg)
    return [r * math.sin(a) * math.cos(e), r * math.sin(e), r * math.cos(a) * math.cos(e)]


def _basis(az_deg, el_deg):
    """Right, up and forward unit vectors of something pointing at (az, el), in the y-up world."""
    a = math.radians(az_deg)
    fwd = np.array(pt_from_spherical(1.0, az_deg, el_deg))
    right = np.array([math.cos(a), 0.0, -math.sin(a)])
    return right, np.cross(fwd, right), fwd


class MissionViewRenderer:
    NEAR = 0.1

    def __init__(self, width=640, height=480):
        self.width = width
        self.height = height
        self.az = math.radians(NORMAL_VIEW["az_deg"])
        self.el = math.radians(NORMAL_VIEW["el_deg"])
        self.dist = NORMAL_VIEW["dist"]
        self.center = np.array(NORMAL_VIEW["center"])
        self.trail = []           # the beacon's recent directions, (az, el): placed again at each draw
        self.run = 0              # TASK-A40: which run the trail belongs to; reset() starts the next
        self.is_mission = False
        self.motion = None
        self.pass_records = []
        self.user = {}            # the scene settings the user changed; everything else is a default
        self._lock = threading.Lock()   # the Tk thread writes the settings, the render thread reads them

    # ---- scene settings (TASK-A38) -------------------------------------------------------------
    def set_scene(self, **changes):
        """Change scene settings, from the Tk thread. Numbers are held to their range. Picking a beacon
        type puts its own default range back. A change to the orbit re-computes the pass."""
        with self._lock:
            for key, value in changes.items():
                if key not in SCENE_DEFAULTS:
                    raise KeyError(f"no scene setting called {key}")
                if key in SCENE_RANGES and value is not None:
                    low, high = SCENE_RANGES[key]
                    value = min(high, max(low, float(value)))
                elif key in SWITCHES:
                    value = bool(value)
                elif key == "beacon_type" and value not in BEACON_TYPES:
                    raise ValueError(f"beacon_type: choose {', '.join(BEACON_TYPES)}")
                elif key == "marker_color" and value not in MARKER_COLORS and not isinstance(value, tuple):
                    raise ValueError(f"marker_color: choose {', '.join(MARKER_COLORS)}")
                self.user[key] = value
                if key == "beacon_type":
                    self.user.pop("beacon_km", None)
        if {"altitude_km", "lat_deg", "incl_deg"} & set(changes):
            self.pass_records = self._compute_pass()

    def clear_scene(self):
        with self._lock:
            self.user = {}
        self.pass_records = self._compute_pass()

    def scene_settings(self):
        """Every setting in force: the defaults for this scenario, then what the user changed."""
        with self._lock:
            user = dict(self.user)
        s = {**SCENE_DEFAULTS, **user}
        if "beacon_type" not in user:
            s["beacon_type"] = "satellite" if self.is_mission else ("uav" if self.motion == "random" else "ground")
        if s["beacon_km"] is None:
            default = BEACON_TYPES[s["beacon_type"]][1]
            s["beacon_km"] = s["altitude_km"] if default is None else default
        return s

    def _compute_pass(self):
        s = self.scene_settings()
        return calculate_pass_geometry(altitude_km=s["altitude_km"], lat_deg=s["lat_deg"],
                                       inclination_deg=s["incl_deg"], duration_s=60.0, dt=1.0)

    def reset(self, scenario_name, motion=None):
        self.trail = []
        self.run += 1
        self.is_mission = "A27" in scenario_name or "Mission" in scenario_name
        self.motion = motion
        self.set_view("mission" if self.is_mission else "normal")
        self.pass_records = self._compute_pass()

    # ---- the render process (TASK-A40) ---------------------------------------------------------
    def state(self):
        """Everything a render reads, as plain data for the render process; the trail stays with
        whoever renders, tagged by `run`."""
        with self._lock:
            user = dict(self.user)
        return {"width": self.width, "height": self.height, "az": self.az, "el": self.el, "dist": self.dist,
                "center": [float(v) for v in self.center], "is_mission": self.is_mission,
                "motion": self.motion, "user": user, "run": self.run}

    def apply_state(self, state):
        """Take a state() from the other side. A new run starts a new trail."""
        self.az, self.el, self.dist = state["az"], state["el"], state["dist"]
        self.center = np.array(state["center"], float)
        self.is_mission, self.motion = state["is_mission"], state["motion"]
        with self._lock:
            changed = self.user != state["user"]
            self.user = dict(state["user"])
        if state["run"] != self.run:
            self.trail, self.run = [], state["run"]
        if changed or not self.pass_records:
            self.pass_records = self._compute_pass()

    # ---- the view: presets, zoom, pan, orbit ---------------------------------------------------
    def set_view(self, name):
        view = VIEW_PRESETS[name]
        self.az = math.radians(view["az_deg"])
        self.el = math.radians(view["el_deg"])
        self.dist = view["dist"]
        self.center = np.array(view["center"], float)

    def zoom(self, steps):
        """Wheel steps: positive comes closer."""
        self.dist = min(80.0, max(2.0, self.dist * 0.88 ** steps))

    def orbit(self, dx_px, dy_px):
        self.az += dx_px * 0.01
        self.el += dy_px * 0.01

    def pan_view(self, dx_px, dy_px):
        """Slide the scene with the mouse: the point under the pointer stays under it."""
        _, V, _ = self.get_view_proj()
        per_px = 2.0 * self.dist * math.tan(math.radians(45) / 2.0) / self.height
        self.center = self.center + per_px * (dx_px * V[0, :3] + dy_px * V[1, :3])

    def get_view_proj(self):
        el = max(-math.pi/2 + 0.01, min(math.pi/2 - 0.01, self.el))
        eyex = self.center[0] + self.dist * math.cos(el) * math.sin(self.az)
        eyey = self.center[1] + self.dist * math.sin(el)
        eyez = self.center[2] + self.dist * math.cos(el) * math.cos(self.az)
        eye = np.array([eyex, eyey, eyez])
        up = np.array([0.0, 1.0, 0.0])
        V = look_at(eye, self.center, up)
        P = perspective(math.radians(45), self.width/self.height, self.NEAR, 400.0)
        # the world is x east, y up, z north, which is left-handed, and look_at builds a right-handed
        # camera: without this flip a viewer behind the terminal sees a beacon that is right of
        # centre in the camera view on the left of the 3D view
        P[0, 0] = -P[0, 0]
        return eye, V, P

    # ---- geometry: where the beacon is, whatever the settings ----------------------------------
    def geometry(self, pan, tilt, truth_px, deg_per_px, s=None):
        """The terminal, its line of sight and the beacon as world points. The beacon is on the
        simulation's direction from the terminal, `beacon_dir`, at the display radius of its range."""
        s = s or self.scene_settings()
        cam = np.array([s["cam_x"], s["cam_y"], s["cam_z"]], float)
        out = {"cam": cam, "boresight": np.array(pt_from_spherical(1.0, pan, tilt)),
               "range_disp": display_radius(s["beacon_km"]),
               "beacon": None, "beacon_dir": None, "az": None, "el": None}
        if truth_px is not None:
            az, el = beacon_angles(pan, tilt, truth_px, deg_per_px)
            direction = np.array(pt_from_spherical(1.0, az, el))
            out.update(beacon=cam + out["range_disp"] * direction, beacon_dir=direction, az=az, el=el)
        return out

    # ---- drawing -------------------------------------------------------------------------------
    def render(self, pan, tilt, truth_px, deg_per_px, stage=None):
        if self.width <= 1 or self.height <= 1:
            return Image.new("RGB", (max(1, int(self.width)), max(1, int(self.height))), (16, 24, 32))
        s = self.scene_settings()          # one snapshot: the Tk thread may change a setting meanwhile
        trail = self.trail                 # and this run's trail: a reset() meanwhile starts a new list
        eye, V, P = self.get_view_proj()
        geo = self.geometry(pan, tilt, truth_px, deg_per_px, s)
        cam, R = geo["cam"], geo["range_disp"]
        cam_l = cam.tolist()
        colour = MARKER_COLORS.get(s["marker_color"], s["marker_color"])
        objects = []
        # painting order: background lines, translucent fills, solid geometry, marker shapes, trail, the marker's dot, labels
        BACK, FILL, SOLID, MARK, TRAIL, DOT, TEXT = range(7)

        def add(kind, layer, **kw):
            objects.append({"type": kind, "layer": layer, **kw})

        def at(az, el, r=R):
            return (cam + r * np.array(pt_from_spherical(1.0, az, el))).tolist()

        def label(pt, text, offset, color=(220, 220, 220)):
            if s["labels"]:
                add("label", TEXT, pt=pt, text=text, color=color, offset=offset)

        def sweep(a0, e0, a1, e1, n=8):
            return [at(a0 + (a1 - a0) * i / n, e0 + (e1 - e0) * i / n) for i in range(n + 1)]

        add("text", TEXT, pos=(10, 10), color=(200, 200, 200),
            text="illustrative scene: directions are the simulation's, ranges are set in Scene settings")

        # ground: the grid, and rings at 0.1 to 1,000 km on the compressed scale
        if s["grid"]:
            for i in range(-20, 21, 2):
                add("line", BACK, pts=[[i, -2.0, -20], [i, -2.0, 20]], color=(20, 25, 30), width=1)
                add("line", BACK, pts=[[-20, -2.0, i], [20, -2.0, i]], color=(20, 25, 30), width=1)
            for km in RANGE_TICKS_KM:
                r = display_radius(km)
                ring = [[cam[0] + r * math.cos(t), -2.0, cam[2] + r * math.sin(t)]
                        for t in np.linspace(0.0, 2.0 * math.pi, 65)]
                add("line", BACK, pts=ring, color=(38, 62, 80), width=1)
                if s["labels"]:
                    add("tag", TEXT, pt=ring[0], text=f"{km:g} km", color=(120, 150, 170))

        # the terminal: pedestal from the ground, yoke turning with the pan, camera pointing at (pan, tilt)
        base = [[cam[0] + dx, -2.0, cam[2] + dz] for dx, dz in ((-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4))]
        add("poly", SOLID, pts=base, outline=(150, 150, 150), fill=(100, 100, 100))
        add("line", SOLID, pts=[[cam[0], -2.0, cam[2]], cam_l], color=(120, 120, 120), width=4)
        plate = [[cam[0] + dx, cam[1], cam[2] + dz] for dx, dz in ((-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2))]
        add("poly", SOLID, pts=plate, outline=(200, 200, 200), fill=(50, 50, 50))
        yr, _, yf = _basis(pan, 0.0)
        head = cam + np.array([0.0, 0.3, 0.0])
        add("line", SOLID, pts=[(cam + 0.2 * yr).tolist(), (head + 0.2 * yr).tolist(),
                                (head - 0.2 * yr).tolist(), (cam - 0.2 * yr).tolist()],
            color=(150, 150, 150), width=3)
        cr, cu, cf = _basis(pan, tilt)
        box = [head + x * cr + y * cu + z * cf for x in (-0.1, 0.1) for y in (-0.1, 0.1) for z in (-0.2, 0.2)]
        for i, j in [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]:
            add("line", SOLID, pts=[box[i].tolist(), box[j].tolist()], color=(200, 200, 200), width=2)
        label(cam_l, "Camera (pan-tilt)", (-100, -40))

        # the search region: the directions the wide search covers, on the sphere at the beacon's range
        half = s["search_deg"] / 2.0
        searching = stage in ("search", "handover")
        if s["search_region"] and not self.is_mission:    # a pass is known from its orbit: nothing is searched for
            n = 4
            step = s["search_deg"] / n
            fill = (255, 190, 60, 46) if searching else (60, 110, 180, 26)
            edge = (255, 205, 90) if searching else (95, 140, 200)
            for i in range(n):
                for j in range(n):
                    a0, e0 = -half + i * step, -half + j * step
                    add("poly", FILL, pts=[at(a0, e0), at(a0 + step, e0), at(a0 + step, e0 + step), at(a0, e0 + step)],
                        fill=fill)
            for i in range(n + 1):
                v = -half + i * step
                edge_line = i in (0, n)
                add("line", SOLID if edge_line else BACK, pts=sweep(v, -half, v, half), color=edge, width=2 if edge_line else 1)
                add("line", SOLID if edge_line else BACK, pts=sweep(-half, v, half, v), color=edge, width=2 if edge_line else 1)
            for a, e in ((-half, -half), (half, -half), (half, half), (-half, half)):
                add("line", BACK, pts=[cam_l, at(a, e)], color=edge, width=1)
            shown = f"{s['search_deg']:g} deg"
            note = "" if abs(s["search_deg"] - SEARCH_FOV_DEG) < 1e-9 else f" (drawn; the run searches {SEARCH_FOV_DEG:g} deg)"
            label(at(-half, half), f"Search region {shown}, the 2000 x 2000 screen{note}", (-200, -30))

        # the camera's own field: the 4 x 3 deg frustum, and while it searches the wide field it sees
        if s["frustum"]:
            def frustum(fw, fh, fill, edge, width):
                corners = [at(pan - fw, tilt - fh), at(pan + fw, tilt - fh), at(pan + fw, tilt + fh), at(pan - fw, tilt + fh)]
                add("poly", FILL, pts=corners, fill=fill)
                for i in range(4):
                    add("poly", FILL, pts=[cam_l, corners[i], corners[(i + 1) % 4]], fill=fill)
                    add("line", SOLID, pts=[cam_l, corners[i]], color=edge, width=width)
                add("line", SOLID, pts=corners + [corners[0]], color=edge, width=width)
                return corners
            fw, fh = CAMERA_FOV_DEG[0] / 2.0, CAMERA_FOV_DEG[1] / 2.0
            if searching:
                wide = frustum(SEARCH_FOV_DEG / 2.0, SEARCH_FOV_DEG * 0.75 / 2.0, (255, 190, 60, 52), (255, 205, 90), 2)
                frustum(fw, fh, (255, 255, 0, 20), (150, 150, 60), 1)
                text = ("SEARCHING: 12.5 x 9.4 deg wide field" if stage == "search"
                        else "HANDOVER: slewing onto the beacon")
                label(((np.array(wide[2]) + np.array(wide[3])) / 2).tolist(), text, (20, -55), (255, 215, 120))
            else:
                corners = frustum(fw, fh, (255, 255, 0, 64), (255, 255, 100), 2)
                label(((np.array(corners[2]) + np.array(corners[3])) / 2).tolist(), "4 x 3 deg field of view", (30, -75))
            add("line", SOLID, pts=[cam_l, at(pan, tilt)], color=(255, 255, 140), width=1)

        # the mission pass, on the orbit altitude's ring of the compressed scale
        if self.is_mission and self.pass_records:
            arc_r = display_radius(s["altitude_km"])
            add("line", BACK, pts=[at(r["az"], r["el"], arc_r) for r in self.pass_records], color=(120, 130, 140), width=2)
            arc_rec = self.pass_records[len(self.pass_records) // 5]   # away from the middle, where the beam and its label meet it
            label(at(arc_rec["az"], arc_rec["el"], arc_r), f"Satellite pass, {s['altitude_km']:g} km orbit", (-40, 40))

        # the beacon: at the simulation's direction, at the range the user set
        if geo["beacon"] is not None:
            trail.append((geo["az"], geo["el"]))
            if len(trail) > 100:
                trail.pop(0)
            if s["trail"]:
                for i in range(len(trail) - 1):
                    add("line", TRAIL, pts=[at(*trail[i]), at(*trail[i + 1])], color=(255, 170, 70), width=2)
            b = geo["beacon"]
            if s["los"]:
                add("line", SOLID, pts=[cam_l, b.tolist()], color=(100, 200, 255), width=2)
            size = 0.4 * s["marker_size"]
            dim = tuple(int(c * 0.7) for c in colour)
            add("line", BACK, pts=[b.tolist(), [b[0], -2.0, b[2]]], color=(70, 100, 125), width=1)   # its height above the ground
            shadow = [[b[0] + dx, -2.0, b[2] + dz] for dx, dz in ((-size, 0), (0, -size), (size, 0), (0, size))]
            add("poly", BACK, pts=shadow, fill=(70, 100, 125, 120))
            kind = s["beacon_type"]
            if kind == "uav":
                for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                    tip = b + np.array([sx * size, 0.0, sz * size])
                    add("line", MARK, pts=[b.tolist(), tip.tolist()], color=dim, width=2)
                    add("poly", MARK, pts=[(tip + np.array([dx, 0.0, dz]) * size * 0.5).tolist()
                                           for dx, dz in ((-1, -1), (1, -1), (1, 1), (-1, 1))], outline=dim, fill=(30, 40, 50, 160))
            elif kind == "satellite":
                for sx in (-1, 1):
                    add("poly", MARK, pts=[(b + np.array([sx * size * 0.6, 0.0, -size * 0.5])).tolist(),
                                           (b + np.array([sx * size * 2.4, 0.0, -size * 0.5])).tolist(),
                                           (b + np.array([sx * size * 2.4, 0.0, size * 0.5])).tolist(),
                                           (b + np.array([sx * size * 0.6, 0.0, size * 0.5])).tolist()],
                        outline=dim, fill=(40, 70, 130, 170))
                for a, c in [(x, y) for x in (-1, 1) for y in (-1, 1)]:
                    add("line", MARK, pts=[(b + np.array([a, c, -1]) * size * 0.4).tolist(), (b + np.array([a, c, 1]) * size * 0.4).tolist()],
                        color=dim, width=1)
            else:   # a ground terminal: a box on a short mast
                for x in (-1, 1):
                    for z in (-1, 1):
                        add("line", MARK, pts=[(b + np.array([x, -1, z]) * size * 0.5).tolist(), (b + np.array([x, 1, z]) * size * 0.5).tolist()],
                            color=dim, width=2)
                for y in (-1, 1):
                    add("line", MARK, pts=[(b + np.array(p) * size * 0.5).tolist() for p in
                                           ([-1, y, -1], [1, y, -1], [1, y, 1], [-1, y, 1], [-1, y, -1])], color=dim, width=2)
                add("line", MARK, pts=[b.tolist(), (b + np.array([0.0, size * 1.6, 0.0])).tolist()], color=dim, width=2)
            add("dot", DOT, pt=b.tolist(), color=colour, radius=3 + 2 * s["marker_size"])
            name = BEACON_TYPES[kind][0]
            label(b.tolist(), f"{name}, {s['beacon_km']:g} km" if s["beacon_km"] < 10 else f"{name}, {s['beacon_km']:.0f} km",
                  (-150, 35) if kind == "satellite" else (30, 45))
            off = math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(geo["boresight"], geo["beacon_dir"]))))))
            lines = [f"{name}: range {s['beacon_km']:g} km (log scale, rings 0.1 to 1,000 km)",
                     f"direction az {geo['az']:+.2f} deg, el {geo['el']:+.2f} deg, {off:.2f} deg off the line of sight"]
        else:
            lines = ["no simulated beacon direction this frame"]
        if self.is_mission:
            lines.append(f"pass: {s['altitude_km']:g} km orbit, latitude {s['lat_deg']:g} deg, inclination {s['incl_deg']:g} deg")
        for i, text in enumerate(reversed(lines)):
            add("text", TEXT, pos=(10, self.height - 22 - 14 * i), color=(190, 205, 215), text=text)

        def depth(obj):
            if obj["type"] == "text":
                return 0.0
            pts = np.array(obj["pts"]) if "pts" in obj else np.array(obj["pt"])
            return float(np.linalg.norm(pts.reshape(-1, 3).mean(axis=0) - eye))

        objects.sort(key=lambda o: (o["layer"], -depth(o)))

        img = Image.new("RGB", (self.width, self.height), (16, 24, 32))
        draw = ImageDraw.Draw(img, "RGBA")
        near = self.NEAR

        def to_view(pts):
            return np.asarray(pts, float).reshape(-1, 3) @ V[:3, :3].T + V[:3, 3]

        def to_screen(vpts):
            clip = np.hstack([vpts, np.ones((len(vpts), 1))]) @ P.T
            ndc = clip[:, :2] / clip[:, 3:4]
            return [((x + 1) * 0.5 * self.width, (1 - y) * 0.5 * self.height) for x, y in ndc]

        def clip_segment(a, b):
            da, db = -a[2] - near, -b[2] - near
            if da < 0 and db < 0:
                return None
            if da < 0:
                a = a + (b - a) * (da / (da - db))
            elif db < 0:
                b = b + (a - b) * (db / (db - da))
            return a, b

        def clip_polygon(vpts):
            out = []
            for i, a in enumerate(vpts):
                b = vpts[(i + 1) % len(vpts)]
                da, db = -a[2] - near, -b[2] - near
                if da >= 0:
                    out.append(a)
                if (da >= 0) != (db >= 0):
                    out.append(a + (b - a) * (da / (da - db)))
            return out

        for obj in objects:
            kind = obj["type"]
            if kind == "line":
                vp = to_view(obj["pts"])
                for a, b in zip(vp[:-1], vp[1:]):
                    seg = clip_segment(a, b)
                    if seg is not None:
                        draw.line(to_screen(np.array(seg)), fill=obj["color"], width=obj["width"])
            elif kind == "poly":
                vp = clip_polygon(list(to_view(obj["pts"])))
                if len(vp) >= 3:
                    draw.polygon(to_screen(np.array(vp)), outline=obj.get("outline"), fill=obj.get("fill"))
            elif kind == "dot":
                vp = to_view([obj["pt"]])
                if -vp[0, 2] > near:
                    x, y = to_screen(vp)[0]
                    r = obj["radius"]
                    draw.ellipse((x - r, y - r, x + r, y + r), fill=obj["color"])
            elif kind == "text":
                draw.text(obj["pos"], obj["text"], fill=obj["color"])
            elif kind in ("label", "tag"):
                vp = to_view([obj["pt"]])
                if -vp[0, 2] > near:
                    x, y = to_screen(vp)[0]
                    if kind == "label":
                        ox, oy = obj["offset"]
                        # the text stays inside the picture: near an edge it slides in, and the leader follows it
                        tx = min(max(4.0, x + ox), self.width - draw.textlength(obj["text"]) - 4.0)
                        ty = min(max(16.0, y + oy), self.height - 30.0)
                        draw.line([(x, y), (tx, ty)], fill=(150, 150, 150), width=1)
                        draw.text((tx, ty - 12), obj["text"], fill=obj["color"])
                    else:
                        draw.text((x + 3, y - 11), obj["text"], fill=obj["color"])

        return img


def main():
    parser = argparse.ArgumentParser(description="Export 3D mission view frames")
    parser.add_argument("--export-frames", type=Path, help="Folder to save PNG frames")
    parser.add_argument("--frames", type=int, default=120, help="Number of frames to export")
    parser.add_argument("--mission-frame", type=Path, help="File to save mission frame")
    # TASK-A38: one frame with scene settings, as the Scene settings dialog would set them
    parser.add_argument("--scene-frame", type=Path, help="File to save one frame drawn with --set settings")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="a scene setting, repeatable: " + ", ".join(SCENE_DEFAULTS))
    parser.add_argument("--view", choices=list(VIEW_PRESETS), help="a view preset for --scene-frame")
    parser.add_argument("--mission", action="store_true", help="--scene-frame in mission mode")
    parser.add_argument("--stage", choices=("search", "handover", "confirm", "tracking"))
    parser.add_argument("--pan", type=float, help="camera pan, deg (with --mission: follow the pass)")
    parser.add_argument("--tilt", type=float, help="camera tilt, deg (with --mission: follow the pass)")
    parser.add_argument("--truth-px", type=float, nargs=2, default=(320.0, 240.0), metavar=("X", "Y"))
    parser.add_argument("--size", default="1280x720", help="WIDTHxHEIGHT of the frames")
    args = parser.parse_args()
    width, height = (int(v) for v in args.size.lower().split("x"))

    if args.export_frames:
        outdir = args.export_frames
        outdir.mkdir(parents=True, exist_ok=True)

    renderer = MissionViewRenderer(width, height)
    if args.scene_frame:
        renderer.reset("Mission A27" if args.mission else "Annexure Default")
        for item in args.set:
            key, _, text = item.partition("=")
            if key in SWITCHES:
                value = text.lower() in ("1", "true", "yes", "on")
            elif key in SCENE_RANGES:
                value = float(text)
            else:
                value = text
            renderer.set_scene(**{key: value})
        if args.view:
            renderer.set_view(args.view)
        for k in range(30):   # the beacon walks in to its final direction, so the trail has a shape
            lag = (29 - k) * 4.0
            if args.mission and args.pan is None and args.tilt is None:   # the camera follows the pass to its middle
                rec = renderer.pass_records[len(renderer.pass_records) // 2 - 29 + k]
                pan, tilt, truth = rec["az"], rec["el"], args.truth_px
            else:
                pan, tilt, truth = args.pan or 0.0, args.tilt or 0.0, (args.truth_px[0] - lag, args.truth_px[1] + lag * 0.5)
            img = renderer.render(pan, tilt, truth, 4.0 / 640.0, args.stage)
        args.scene_frame.parent.mkdir(parents=True, exist_ok=True)
        img.save(args.scene_frame)
    if args.export_frames:
        renderer.reset("Annexure Default")
        orbit_step = (2 * math.pi) / args.frames
        for i in range(args.frames):
            renderer.az = math.radians(135) + orbit_step * i

            pan = math.sin(i * 0.1) * 3.0
            tilt = math.cos(i * 0.1) * 2.0
            truth_px = (320.0 + math.sin(i * 0.15) * 100, 240.0 + math.cos(i * 0.15) * 100)

            img = renderer.render(pan, tilt, truth_px, 12.5 / 640.0)
            img.save(outdir / f"frame_{i:04d}.png")

    if args.mission_frame:
        renderer.reset("Mission A27")
        mid = renderer.pass_records[len(renderer.pass_records) // 2]
        img = renderer.render(mid["az"], mid["el"], (320.0, 240.0), 12.5 / 640.0)
        args.mission_frame.parent.mkdir(parents=True, exist_ok=True)
        img.save(args.mission_frame)

if __name__ == "__main__":
    main()

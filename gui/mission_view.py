import argparse
import math
from pathlib import Path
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
    "dist": 16.0,
    "center": [0.0, 5.0, 2.0],
}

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

class MissionViewRenderer:
    def __init__(self, width=640, height=480):
        self.width = width
        self.height = height
        self.az = math.radians(NORMAL_VIEW["az_deg"])
        self.el = math.radians(NORMAL_VIEW["el_deg"])
        self.dist = NORMAL_VIEW["dist"]
        self.center = np.array(NORMAL_VIEW["center"])
        self.trail = []
        self.is_mission = False
        self.pass_records = []

    def reset(self, scenario_name):
        self.trail = []
        self.is_mission = "A27" in scenario_name or "Mission" in scenario_name
        view = MISSION_VIEW if self.is_mission else NORMAL_VIEW
        self.az = math.radians(view["az_deg"])
        self.el = math.radians(view["el_deg"])
        self.dist = view["dist"]
        self.center = np.array(view["center"])
        self.pass_records = calculate_pass_geometry(duration_s=60.0, dt=1.0)

    def get_view_proj(self):
        el = max(-math.pi/2 + 0.01, min(math.pi/2 - 0.01, self.el))
        eyex = self.center[0] + self.dist * math.cos(el) * math.sin(self.az)
        eyey = self.center[1] + self.dist * math.sin(el)
        eyez = self.center[2] + self.dist * math.cos(el) * math.cos(self.az)
        eye = np.array([eyex, eyey, eyez])
        up = np.array([0.0, 1.0, 0.0])
        V = look_at(eye, self.center, up)
        P = perspective(math.radians(45), self.width/self.height, 0.1, 100.0)
        return eye, V, P

    def render(self, pan, tilt, truth_px, deg_per_px):
        if self.width <= 1 or self.height <= 1:
            return Image.new("RGB", (max(1, int(self.width)), max(1, int(self.height))), (16, 24, 32))
        eye, V, P = self.get_view_proj()
        objects = []

        # Ground plane with grid (on y=-2)
        for i in range(-20, 21, 2):
            objects.append({'type': 'line', 'pts': [[i, -2.0, -20], [i, -2.0, 20]], 'color': (20, 25, 30), 'width': 1})
            objects.append({'type': 'line', 'pts': [[-20, -2.0, i], [20, -2.0, i]], 'color': (20, 25, 30), 'width': 1})

        # Ground terminal
        objects.append({'type': 'poly', 'pts': [[-0.5, -2.0, -0.5], [0.5, -2.0, -0.5], [0.5, 0.0, 0.5], [-0.5, 0.0, 0.5]], 'outline': (150, 150, 150), 'fill': (100, 100, 100)})

        cam_pos = np.array([0.0, 0.0, 0.0])
        z_dist = 10.0

        def add_pass_geometry(records, caption=None):
            traj_pts = []
            for r in records:
                traj_pts.append(pt_from_spherical(z_dist, r["az"], r["el"]))
            if traj_pts:
                objects.append({'type': 'line', 'pts': traj_pts, 'color': (60, 60, 60), 'width': 1})
            if caption:
                objects.append({'type': 'text', 'pos': (10, 10), 'text': caption, 'color': (200, 200, 200)})

        if self.is_mission:
            add_pass_geometry(self.pass_records)
            if self.pass_records:
                # label the arc away from its middle, where the beam and its label meet it
                arc_rec = self.pass_records[len(self.pass_records) // 5]
                arc_pt = pt_from_spherical(z_dist, arc_rec["az"], arc_rec["el"])
                objects.append({'type': 'label', 'pt': arc_pt, 'text': 'Satellite pass', 'color': (220, 220, 220), 'offset': (-40, 40)})
        else:
            add_pass_geometry(self.pass_records, caption='illustrative geometry')
            s = 10.0
            screen_pts = [[-s, -s, z_dist], [s, -s, z_dist], [s, s, z_dist], [-s, s, z_dist]]
            objects.append({'type': 'poly', 'pts': screen_pts, 'outline': (150, 180, 255), 'fill': (10, 20, 60)})
            objects.append({'type': 'label', 'pt': [0, 5.0, z_dist], 'text': '2000 x 2000 screen', 'color': (220, 220, 220), 'offset': (-50, 20)})

        # Camera mount
        def rot_y(pts, angle_deg):
            a = math.radians(angle_deg)
            c, s_ = math.cos(a), math.sin(a)
            return [[p[0]*c + p[2]*s_, p[1], -p[0]*s_ + p[2]*c] for p in pts]
        def rot_x(pts, angle_deg):
            a = math.radians(angle_deg)
            c, s_ = math.cos(a), math.sin(a)
            return [[p[0], p[1]*c - p[2]*s_, p[1]*s_ + p[2]*c] for p in pts]

        objects.append({'type': 'poly', 'pts': [[-0.2, 0.0, -0.2], [0.2, 0.0, -0.2], [0.2, 0.0, 0.2], [-0.2, 0.0, 0.2]], 'outline': (200, 200, 200), 'fill': (50, 50, 50)})
        yoke = [[-0.2, 0.0, 0.0], [-0.2, 0.3, 0.0], [0.2, 0.3, 0.0], [0.2, 0.0, 0.0]]
        objects.append({'type': 'line', 'pts': rot_y(yoke, -pan), 'color': (150, 150, 150), 'width': 3})
        cb = [[-0.1, -0.1, -0.2], [0.1, -0.1, -0.2], [0.1, 0.1, -0.2], [-0.1, 0.1, -0.2],
              [-0.1, -0.1, 0.2], [0.1, -0.1, 0.2], [0.1, 0.1, 0.2], [-0.1, 0.1, 0.2]]
        cb_r = rot_y(rot_x(cb, tilt), -pan)
        cb_r = [[p[0], p[1] + 0.3, p[2]] for p in cb_r]
        for i, j in [[0,1], [1,2], [2,3], [3,0], [4,5], [5,6], [6,7], [7,4], [0,4], [1,5], [2,6], [3,7]]:
            objects.append({'type': 'line', 'pts': [cb_r[i], cb_r[j]], 'color': (200, 200, 200), 'width': 2})

        objects.append({'type': 'label', 'pt': cam_pos.tolist(), 'text': 'Camera (pan-tilt)', 'color': (220, 220, 220), 'offset': (-60, 50)})

        # FOV Cone (4x3 deg field)
        fw, fh = 2.0, 1.5
        fov_corners = [
            pt_from_spherical(z_dist, pan - fw, tilt - fh),
            pt_from_spherical(z_dist, pan + fw, tilt - fh),
            pt_from_spherical(z_dist, pan + fw, tilt + fh),
            pt_from_spherical(z_dist, pan - fw, tilt + fh)
        ]

        objects.append({'type': 'poly', 'pts': fov_corners, 'fill': (255, 255, 0, 64)})
        for i in range(4):
            c1 = fov_corners[i]
            c2 = fov_corners[(i+1)%4]
            objects.append({'type': 'poly', 'pts': [cam_pos.tolist(), c1, c2], 'fill': (255, 255, 0, 64)})
            objects.append({'type': 'line', 'pts': [cam_pos.tolist(), c1], 'color': (255, 255, 100), 'width': 2})

        rect_pts = fov_corners + [fov_corners[0]]
        objects.append({'type': 'line', 'pts': rect_pts, 'color': (255, 255, 100), 'width': 2})

        fov_top_center = ((np.array(fov_corners[2]) + np.array(fov_corners[3])) / 2).tolist()
        objects.append({'type': 'label', 'pt': fov_top_center, 'text': '4 x 3 deg field of view', 'color': (220, 220, 220), 'offset': (20, -50)})

        if truth_px is not None:
            taz = pan + (truth_px[0] - 320.0) * deg_per_px
            tel = tilt - (truth_px[1] - 240.0) * deg_per_px

            tgt = pt_from_spherical(z_dist, taz, tel)
            self.trail.append(tgt)
            if len(self.trail) > 100:
                self.trail.pop(0)

            if len(self.trail) > 1:
                # We need to break the trail into segments to avoid single large depth error for the whole trail
                for i in range(len(self.trail)-1):
                    objects.append({'type': 'line', 'pts': [self.trail[i], self.trail[i+1]], 'color': (100, 200, 255), 'width': 1})

            objects.append({'type': 'line', 'pts': [cam_pos.tolist(), tgt], 'color': (100, 200, 255), 'width': 1})
            objects.append({'type': 'dot', 'pt': tgt, 'color': (255, 255, 255), 'radius': 4})
            objects.append({'type': 'label', 'pt': tgt, 'text': 'Satellite' if self.is_mission else 'Beacon', 'color': (220, 220, 220), 'offset': (-90, -35)})

        def get_depth(obj):
            if obj['type'] in ('text', 'label'):
                return 0.0
            if 'pts' in obj:
                pts = np.array(obj['pts'])
                avg_pt = np.mean(pts, axis=0)
            else:
                avg_pt = np.array(obj['pt'])
            return np.linalg.norm(avg_pt - eye)

        objects.sort(key=get_depth, reverse=True)

        img = Image.new("RGB", (self.width, self.height), (16, 24, 32))
        draw = ImageDraw.Draw(img, "RGBA")

        for obj in objects:
            if obj['type'] == 'line':
                proj = project(np.array(obj['pts']), V, P, self.width, self.height)
                valid = True
                for p in proj:
                    if p[2] < -1.0 or p[2] > 1.0:
                        valid = False
                        break
                if not valid: continue
                pts2d = [(p[0], p[1]) for p in proj]
                draw.line(pts2d, fill=obj['color'], width=obj['width'])
            elif obj['type'] == 'poly':
                proj = project(np.array(obj['pts']), V, P, self.width, self.height)
                valid = True
                for p in proj:
                    if p[2] < -1.0 or p[2] > 1.0:
                        valid = False
                        break
                if not valid: continue
                pts2d = [(p[0], p[1]) for p in proj]
                draw.polygon(pts2d, outline=obj.get('outline'), fill=obj.get('fill'))
            elif obj['type'] == 'dot':
                proj = project(np.array([obj['pt']]), V, P, self.width, self.height)
                if len(proj) > 0 and -1.0 <= proj[0, 2] <= 1.0:
                    x, y = proj[0, 0], proj[0, 1]
                    r = obj['radius']
                    draw.ellipse((x-r, y-r, x+r, y+r), fill=obj['color'])
            elif obj['type'] == 'text':
                draw.text(obj['pos'], obj['text'], fill=obj['color'])
            elif obj['type'] == 'label':
                proj = project(np.array([obj['pt']]), V, P, self.width, self.height)
                if len(proj) > 0 and -1.0 <= proj[0, 2] <= 1.0:
                    x, y = proj[0, 0], proj[0, 1]
                    ox, oy = obj['offset']
                    draw.line([(x, y), (x+ox, y+oy)], fill=(150, 150, 150), width=1)
                    draw.text((x+ox, y+oy - 12), obj['text'], fill=obj['color'])

        return img


def main():
    parser = argparse.ArgumentParser(description="Export 3D mission view frames")
    parser.add_argument("--export-frames", type=Path, help="Folder to save PNG frames")
    parser.add_argument("--frames", type=int, default=120, help="Number of frames to export")
    parser.add_argument("--mission-frame", type=Path, help="File to save mission frame")
    args = parser.parse_args()

    if args.export_frames:
        outdir = args.export_frames
        outdir.mkdir(parents=True, exist_ok=True)

    renderer = MissionViewRenderer(1280, 720)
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

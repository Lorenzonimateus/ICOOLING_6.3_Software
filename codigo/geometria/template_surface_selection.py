template_surface_selection = (r"""
def create_named_selection(primary, secondary, name):
    # V252: SpaceClaim 2025 R2 rejects empty selections and undoes the previous change.
    if primary.Items.Count == 0:
        print('Named selection {} not created (empty selection)'.format(name))
        return False
    NamedSelection.Create(primary, secondary)
    NamedSelection.Rename("Group1", name)
    return True

import re
import math


moldname = ""
final = False
zone = 'all'
sym = False
sym_axis = 'x'
delete_prt = True
Circuit_data = {1: [{'start': (325.0, -272.114, 37.5), 'end': (-270.0, -272.114, 37.5), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, -272.114, 37.5), 'end': (-270.0, -162.114, 37.5), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, -162.114, 37.5), 'end': (300.0, -162.114, 37.5), 'diameter': 14.142, 'baffle': False}, {'start': (300.0, -162.114, 37.5), 'end': (300.0, -67.822, 37.5), 'diameter': 14.142, 'baffle': False}, {'start': (300.0, -67.822, 37.5), 'end': (-270.0, -67.822, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, -67.822, 36.0), 'end': (-270.0, 16.855, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, 16.855, 36.0), 'end': (300.0, 16.855, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (300.0, 16.855, 36.0), 'end': (300.0, 96.416, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (300.0, 96.416, 36.0), 'end': (-270.0, 96.416, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, 96.416, 36.0), 'end': (-270.0, 181.416, 36.0), 'diameter': 14.142, 'baffle': False}, {'start': (-270.0, 181.416, 36.0), 'end': (325.0, 181.416, 36.0), 'diameter': 14.142, 'baffle': False}]}


water_channel = {
    "NX: 20": (114,255,205),
    "NX: 1": (249,215,231),
    "NX: 16": (153,255,102),
    "NX: 113": (215,129,103),
    "NX: 114": (255,102,0),
    "NX: 10": (148,87,34),
    "NX: 79": (204,153,255),
    "NX: 111": (255,102,153),
    "NX: 50": (153,204,204),
    "iCOOLING inlet": (0,0,200)  # inlet drilling walls, see codigo/geometria/cad_circuits.py
}

colors = {
    'cavidade': {'gravacao':(0,255,0), 'ajustamento':(255,255,0)},
    'macho': {'gravacao':(0,153,255), 'ajustamento':(211,189,171)},
    'post_mov_lev': {'gravacao':[(230,123,18), (255,153,0), (255,204,153), (78,97,0), (118,159,42), (204,255,153)], 'ajustamento':[(102,51,204), (102,102,204), (151,149,197), (255,102,102), (255,139,139), (204,153,153)]},
    'pl_ajust_faces': (15,36,62),
    'pl_ajust_ajust': (255,0,255),
    'folga_junta': (0,255,255),
    'cx_prec': (255,0,255),
    'furo_rosc_fin': (153,153,0),
    'furo_rosc_norm': (0,153,0),
    'furo_mand': (153,0,0),
    'alter_gravjunt': (255,0,0),
    'furo_pass_cx_f': (0,0,255),
    'aloj_paraf': (0,0,153),
    'bspt': (255,255,255),
    'npt': (183,207,195),
    'bspp': (232,236,216),
    'oleo': [(0,153,153), (102,102,102)],
    'aguas': [(114,255,205), (249,215,231), (148,87,34), (153,255,102), (204,153,255), (215,129,103), (255,102,153), (255,102,0), (153,204,204)],
    'unf': (255,169,255),
    'unc': (0,88,40)
}

STRUCTURAL_ID = [x for x in range(1,19)]
CAVITY_ID = [x for x in range(100,121)]
CORE_ID = [x for x in range(200,221)]
MECHANICAL_MOVEMENT_ID = [x for x in range(300, 340)]
EXTRACTION_MOVEMENT_ID = [x for x in range(500,570)]
HYDRAULIC_MOVEMENT_ID = [x for x in range(700,725)]
PNEUMATIC_MOVEMENT_ID = [x for x in range(800,825)]
THERMAL_PART_IDS = THERMAL_PART_IDS = STRUCTURAL_ID + CAVITY_ID + CORE_ID \
    + MECHANICAL_MOVEMENT_ID + EXTRACTION_MOVEMENT_ID \
    + HYDRAULIC_MOVEMENT_ID + PNEUMATIC_MOVEMENT_ID


class NamedSelections:
    def __init__(self, moldname='UL794', symmetry=False, sym_axis='x', zone='all'):
        
        #Class creates named selections to impose the boundary conditions in the numerical model
        #active_bodies: list of bodies considered to the numerical simulation - provides a faster search
        
        self.colors = colors
        self.sc_colors = colors.copy()
        #self.active_bodies = active_bodies
        self.moldname = moldname
        self.symmetry = symmetry
        self.sym_axis = sym_axis
        self.zone = zone
        #self.translate_colors()
    

    def translate_colors(self):
        for part in self.colors.keys():
            if isinstance(self.colors[part], dict):
                for loc in self.colors[part]:
                    if isinstance(self.colors[part][loc], list):
                        for i, color in enumerate(self.colors[part][loc]):
                            sc_color = Color.FromArgb(color[0], color[1], color[2])
                            self.sc_colors[part][loc][i] = sc_color
                    else:
                        color = self.colors[part][loc]
                        sc_color = Color.FromArgb(color[0], color[1], color[2])
                        self.sc_colors[part][loc] = sc_color
            elif isinstance(self.colors[part], list):
                for i, color in enumerate(self.colors[part]):
                    sc_color = Color.FromArgb(color[0], color[1], color[2])
                    self.sc_colors[part][i] = sc_color
            else:
                color = self.colors[part]
                sc_color = Color.FromArgb(color[0], color[1], color[2])
                self.sc_colors[part] = sc_color


    def pressure_bc(self):
        #Creates the boundary conditions related to pressure. Uses face color as feature extraction
        #gets colors used for these boundary conditions
        #cavity_color = self.sc_colors['cavidade']['gravacao']
        #core_color = self.sc_colors['macho']['gravacao']
        #insert_color = self.sc_colors['post_mov_lev']['gravacao']
        cavity_color = self.colors['cavidade']['gravacao']
        cavity_color_a = self.colors['cavidade']['ajustamento']
        core_color = self.colors['macho']['gravacao']
        core_color_a = self.colors['macho']['ajustamento']
        insert_color = self.colors['post_mov_lev']['gravacao']
        #prepares lists for named selection creation
        cavity_p = []
        cavity_a = []
        core_p = []
        core_a = []
        insert_p = []
        #iterates over faces of active bodies
        #for b, body in enumerate(self.active_bodies):
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                for f, face in enumerate(body.Faces):
                    #gets the color of the face
                    sel = Selection.Create(face)
                    face_color_sc = ColorHelper.GetColor(sel)
                    face_color = (face_color_sc.R, face_color_sc.G, face_color_sc.B)
                    #if color matches cavity
                    if face_color == cavity_color:
                    #if face_color.Equals(cavity_color):
                    #if face_color.R == cavity_color[0] and face_color.G == cavity_color[1] and face_color.B == cavity_color[2]:
                        cavity_p.append(face)
                    elif face_color == core_color:
                    #elif face_color.R == core_color[0] and face_color.G == core_color[1] and face_color.B == core_color[2]:
                        core_p.append(face)
                    elif face_color in insert_color:
                    #elif face_color.R == insert_color[0] and face_color.G == insert_color[1] and face_color.B == insert_color[2]:
                        insert_p.append(face)
                    elif face_color == cavity_color_a:
                        cavity_a.append(face)
                    elif face_color == core_color_a:
                        core_a.append(face)

        #creates spaceclaim selection objects
        cav_sel = Selection.Create(cavity_p)
        core_sel = Selection.Create(core_p)
        ins_sel = Selection.Create(insert_p)
        cav_a_sel = Selection.Create(cavity_a)
        core_a_sel = Selection.Create(core_a)
        #################################### NAMED SELECTIONS NAMES MUST COME FROM A JSON FILE ############################
        #dummy secondary selection - needed
        secondarySelection = Selection.Empty()
        #cavity pressure named selection
        create_named_selection(cav_sel, secondarySelection, "Cavity_Pressure")  # V252
        #core pressure named selection
        create_named_selection(core_sel, secondarySelection, "Core_Pressure")  # V252
        #insert pressure named selection
        create_named_selection(ins_sel, secondarySelection, "Insert_Pressure")  # V252
        #cavity adjustment named selection
        create_named_selection(cav_a_sel, secondarySelection, "Cavity_Adj")  # V252
        #core adjustment named selection
        create_named_selection(core_a_sel, secondarySelection, "Core_Adj")  # V252
        print('Assigned pressure related named selections')


    def get_part_id(self, bodyname):
        segname = bodyname.strip().split('_')
        if self.moldname in segname[0]:
            _id = self.extract_id(segname[1])
            if self.check_if_valid_id(segname[1]):
                if isinstance(_id, list):
                    if not _id:#if list is empty
                        return False
                    else:
                        _id = _id[0]
                        return _id
                elif isinstance(_id, int):
                    return _id
                else:
                    return False
            else:
                return False
        else:
            return False


    def extract_id(self, bodyname):
        return list(map(int, re.findall(r'\d+', bodyname)))


    def check_if_valid_id(self, bodyname):
        try:
            int(bodyname[0])
            return True
        except:
            return False


    def remote_force_bc(self):
        body17 = []
        #gets all bodies which have an ID of 17
        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                name = body.Parent.GetName()
                _id = self.get_part_id(name)
                #searches for plate number 17
                if _id == 17:#Plate 17 is selected
                    body17.append(body)
                    #placa17 = body
                    #break
        
        #selects the body which has the face with the biggest area
        faces = {}
        for i, body in enumerate(body17):
            areas = []
            for face in body.Faces:
                areas.append(face.Area)
            faces[i] = max(areas)

        placa17 = body17[max(faces, key=faces.get)]
        #placa17 = body17[max(faces.keys())]

        #points = []
        #for i, face in enumerate(placa17.Faces):
        #    point = face.GetFacePoint(1,1)
        #    points.append(point[2])#z axis
            
        #minimum = min(points)

        faces = {}
        area = {}
        y_pos = {}
        for i, face in enumerate(placa17.Faces):
            #time.sleep(1)
            #point = face.GetFacePoint(1,1)
            #if point[2] == minimum:
            #selection = Selection.Create(face)
            #options = SetColorOptions()
            #options.FaceColorTarget = FaceColorTarget.Face
            #ColorHelper.SetColor(selection, options, Color.FromArgb(255, 128, 255, 128))
            #print(i)
            normal = face.GetFaceNormal(1,1)
            if round(normal[0],4) <= 0.0001 and round(normal[1],4) <= 0.0001 and round(abs(normal[2]),3) > 0.99:
                if face.Evaluate(1,1).MaxCurvature == 0.0:
                    #target_face = face
                    point = face.GetFacePoint(1,1)
                    #faces[point[2]] = face
                    y_pos[i] = point[2]
                    area[i] = face.Area

        ordered_areas = sorted(area.values())
        max1 = ordered_areas[-1]
        max2 = ordered_areas[-2]


        best_faces = []


        for key, value in area.items():
            if value == max1 or value == max2:
                best_faces.append(key)

        
        y = 0
        best = 0
        counter = 0
        for f in best_faces:
            if counter == 0:
                y = y_pos[f]
                best = f
                counter += 1
        else:
            if y_pos[f] < y:
                y = y_pos[f]
                best = f
                counter += 1
        


        target_face = placa17.Faces[best]
        #target_face = placa17.Faces[2]
        #curv =target_face.Evaluate(1,1).MaxCurvature
        #print(target_face.GetFaceNormal(1,1) )
        #print(curv)
        primarySelection = Selection.Create(target_face)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Remote_Force")  # V252
        print('Assigned remote force related named selections')
    

    def fix_bc(self):
        body17 = []
        #gets all bodies which have an ID of 17
        #for i, body in enumerate(self.active_bodies):
        for i, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                name = body.Parent.GetName()
                _id = self.get_part_id(name)
                #searches for plate number 17
                if _id == 1:#Plate 1 is selected
                    body17.append(body)
                    #placa17 = body
                    #break
        
        #selects the body which has the face with the biggest area
        faces = {}
        for i, body in enumerate(body17):
            areas = []
            for face in body.Faces:
                areas.append(face.Area)
            faces[i] = max(areas)

        placa17 = body17[max(faces, key=faces.get)]

        #points = []
        #for i, face in enumerate(placa17.Faces):
        #    point = face.GetFacePoint(1,1)
        #    points.append(point[2])#z axis
            
        #minimum = min(points)

        faces = {}
        area = {}
        y_pos = {}
        for i, face in enumerate(placa17.Faces):
            #time.sleep(1)
            #point = face.GetFacePoint(1,1)
            #if point[2] == minimum:
            #selection = Selection.Create(face)
            #options = SetColorOptions()
            #options.FaceColorTarget = FaceColorTarget.Face
            #ColorHelper.SetColor(selection, options, Color.FromArgb(255, 128, 255, 128))
            #print(i)
            normal = face.GetFaceNormal(1,1)
            if round(normal[0],4) <= 0.0001 and round(normal[1],4) <= 0.0001 and round(abs(normal[2]),3) > 0.99:
                if face.Evaluate(1,1).MaxCurvature == 0.0:
                    #target_face = face
                    point = face.GetFacePoint(1,1)
                    #faces[point[2]] = face
                    y_pos[i] = point[2]
                    area[i] = face.Area

        ordered_areas = sorted(area.values())
        max1 = ordered_areas[-1]
        max2 = ordered_areas[-2]


        best_faces = []


        for key, value in area.items():
            if value == max1 or value == max2:
                best_faces.append(key)

        
        y = 0
        best = 0
        counter = 0
        for f in best_faces:
            if counter == 0:
                y = y_pos[f]
                best = f
                counter += 1
        else:
            if y_pos[f] > y:
                y = y_pos[f]
                best = f
                counter += 1


        target_face = placa17.Faces[best]
        #target_face = placa17.Faces[2]
        #curv =target_face.Evaluate(1,1).MaxCurvature
        #print(target_face.GetFaceNormal(1,1) )
        #print(curv)
        primarySelection = Selection.Create(target_face)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Fix")  # V252
        print('Assigned fix related named selections')


    def sym_bc(self):
        sym_faces = []
        #for b, body in enumerate(self.active_bodies):
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            if body.IsSuppressed == False:
                for f, face in enumerate(body.Faces):
                    normal = face.GetFaceNormal(1,1)
                    point = face.GetFacePoint(1,1)
                    if self.sym_axis == 'x':
                        ref = 0
                    elif self.sym_axis == 'y':
                        ref = 1
                    elif self.sym_axis == 'z':
                        ref = 2
                    #filters face based on point on sym plane, normal vector and curvature 
                    if point[ref] == 0:
                        if round(normal[ref], 3) > 0.99:
                            if face.Evaluate(1,1).MaxCurvature == 0.0:
                                sym_faces.append(face)
        primarySelection = Selection.Create(sym_faces)
        secondarySelection = Selection.Empty()
        create_named_selection(primarySelection, secondarySelection, "Symmetry")  # V252
        print('Assigned symmetry related named selections')


NC_OFFSET_M = 1e-4      # step out of the face to test for air (0.1 mm)
NC_GRID = 3             # sample points per face direction (point test)
NC_PLANE_TOL_M = 1e-5   # coplanar faces: plane offsets within 0.01 mm
CIRCUIT_GRID = 5        # sample points per face direction (circuit faces)
NC_RADIUS_TOL_M = 1e-4  # pin in hole: radii within 0.1 mm, axes within 0.05 mm


def _nc_samples(face, grid=NC_GRID):
    # Points of the face with their surface normals, on a grid in the face's
    # parameter box (the projected box centre when no grid point lies on it).
    shape = face.Shape
    box = shape.BoxUV
    sign = -1.0 if shape.IsReversed else 1.0
    samples = []
    for i in range(grid):
        for j in range(grid):
            u = box.RangeU.Start + (i + 0.5) / grid * box.RangeU.Span
            v = box.RangeV.Start + (j + 0.5) / grid * box.RangeV.Span
            uv = PointUV.Create(u, v)
            if not shape.ContainsParam(uv):
                continue
            ev = shape.Geometry.Evaluate(uv)
            n = ev.Normal
            samples.append((ev.Point, (sign * n.X, sign * n.Y, sign * n.Z)))
    if not samples:
        # Faces of component occurrences (DesignFaceGeneral) have no
        # EvalMid: project the centre of the face's box onto it instead.
        ev = shape.ProjectPoint(shape.GetBoundingBox(Matrix()).Center)
        n = ev.Normal
        samples.append((ev.Point, (sign * n.X, sign * n.Y, sign * n.Z)))
    return samples


def _nc_step(p, n, d):
    return Point.Create(p.X + d * n[0], p.Y + d * n[1], p.Z + d * n[2])


def _nc_axis_distance(axis, q):
    o, d = axis.Origin, axis.Direction
    w = (q.X - o.X, q.Y - o.Y, q.Z - o.Z)
    t = w[0] * d.X + w[1] * d.Y + w[2] * d.Z
    return math.sqrt(max(0.0, w[0] ** 2 + w[1] ** 2 + w[2] ** 2 - t * t))


def _nc_box(shape):
    box = shape.GetBoundingBox(Matrix())
    return ((box.MinCorner.X, box.MinCorner.Y, box.MinCorner.Z),
            (box.MaxCorner.X, box.MaxCorner.Y, box.MaxCorner.Z))


def _nc_covered(box, other, tol):
    # Fraction of box covered by other, over the axes along which box has
    # extent (a planar face's box is flat along its normal).
    fraction = 1.0
    for k in range(3):
        extent = box[1][k] - box[0][k]
        if extent <= tol:
            if other[0][k] - tol > box[1][k] or other[1][k] + tol < box[0][k]:
                return 0.0
            continue
        overlap = min(box[1][k], other[1][k]) - max(box[0][k], other[0][k])
        if overlap <= 0.0:
            return 0.0
        fraction *= min(1.0, overlap / extent)
    return fraction


def natural_convection_faces(bodies, water_colours, molding_colours):
    # A face takes natural convection when it is
    # in contact with the air, not with another part of the mould. Left out:
    # water channel and molding faces (they carry their own conditions),
    # concave cylinders and cones (screw, pin and water holes, drill tips),
    # and the faces on the lowest and highest planes along z, which sit on
    # the machine platens.
    # Contact test (a mould of 147 bodies and 66 160 faces after the
    # cleaning took hours with a point test on every face, because
    # ContainsPoint is slow on parts with thousands of faces):
    # - planar face: in contact when faces of other bodies in the same plane,
    #   facing it, cover at least half of its box;
    # - convex cylinder: in contact when another body has a hole with the
    #   same axis and radius (a pin in its bore);
    # - other faces: points moved 0.1 mm out of the face, in contact when
    #   most of them fall inside another body.
    # Outward normals: the surface normal, reversed when the face is.
    # Returns (faces, report), report holding (face, reason) with reason
    # "air", "contact", "water", "molding", "hole" or "platen".
    tol = 1e-6
    reach = NC_OFFSET_M + tol
    boxes = [(b, ) + _nc_box(b.Shape) for b in bodies]
    z_lo = min(lo[2] for b, lo, hi in boxes)
    z_hi = max(hi[2] for b, lo, hi in boxes)

    def overlap(lo, hi, lo2, hi2, d):
        return all(lo[k] - d <= hi2[k] and lo2[k] - d <= hi[k] for k in range(3))

    # Pass 1: classify every face, index the planes and the holes.
    faces_info = []
    planes = {}     # (normal key, offset key) -> [(body, box)]
    holes = {}      # radius key -> [(body, origin, direction, radius, box)]
    for body, b_lo, b_hi in boxes:
        for face in body.Faces:
            rgb = ColorHelper.GetColor(Selection.Create(face))
            colour = (rgb.R, rgb.G, rgb.B)
            if colour in water_colours:
                faces_info.append((face, body, "water", None))
                continue
            if colour in molding_colours:
                faces_info.append((face, body, "molding", None))
                continue
            shape = face.Shape
            geometry = shape.Geometry
            kind = type(geometry).__name__
            sign = -1.0 if shape.IsReversed else 1.0
            box = _nc_box(shape)
            if kind == "Plane":
                dz = geometry.Frame.DirZ
                n = (sign * dz.X, sign * dz.Y, sign * dz.Z)
                o = geometry.Frame.Origin
                d = n[0] * o.X + n[1] * o.Y + n[2] * o.Z
                if abs(abs(n[2]) - 1.0) < 1e-6 and \
                        (abs(box[0][2] - z_lo) < tol or abs(box[1][2] - z_hi) < tol):
                    faces_info.append((face, body, "platen", None))
                    continue
                nkey = tuple(int(round(c * 1e4)) for c in n)
                planes.setdefault((nkey, int(round(d / NC_PLANE_TOL_M))), []).append((body, box))
                faces_info.append((face, body, "plane", (nkey, d, box)))
            elif kind in ("Cylinder", "Cone"):
                ev = shape.ProjectPoint(Point.Create(0.5 * (box[0][0] + box[1][0]),
                                                     0.5 * (box[0][1] + box[1][1]),
                                                     0.5 * (box[0][2] + box[1][2])))
                p = ev.Point
                n = (sign * ev.Normal.X, sign * ev.Normal.Y, sign * ev.Normal.Z)
                axis = geometry.Axis
                if _nc_axis_distance(axis, _nc_step(p, n, NC_OFFSET_M)) < _nc_axis_distance(axis, p):
                    if kind == "Cylinder":
                        holes.setdefault(int(round(geometry.Radius / NC_RADIUS_TOL_M)), []).append(
                            (body, axis.Origin, axis.Direction, geometry.Radius, box))
                    faces_info.append((face, body, "hole", None))
                elif kind == "Cylinder":
                    faces_info.append((face, body, "pin", (axis, geometry.Radius, box)))
                else:
                    faces_info.append((face, body, "other", box))
            else:
                faces_info.append((face, body, "other", box))

    near_of = {}

    def near(body):
        if body not in near_of:
            b_lo, b_hi = [(lo, hi) for o, lo, hi in boxes if o == body][0]
            near_of[body] = [(o, lo, hi) for o, lo, hi in boxes
                             if o != body and overlap(b_lo, b_hi, lo, hi, reach)]
        return near_of[body]

    def inside_other(q, others):
        x, y, z = q.X, q.Y, q.Z
        for o, lo, hi in others:
            if not (lo[0] - tol <= x <= hi[0] + tol and lo[1] - tol <= y <= hi[1] + tol
                    and lo[2] - tol <= z <= hi[2] + tol):
                continue
            if o.Shape.ContainsPoint(q):
                return True
        return False

    # Pass 2: contact or air.
    faces, report = [], []
    for face, body, kind, data in faces_info:
        if kind in ("water", "molding", "platen", "hole"):
            report.append((face, kind))
            continue
        if kind == "plane":
            nkey, d, box = data
            opposite = tuple(-c for c in nkey)
            dkey = int(round(-d / NC_PLANE_TOL_M))
            covered = 0.0
            for k in (dkey - 1, dkey, dkey + 1):
                for other, obox in planes.get((opposite, k), []):
                    if other != body:
                        covered += _nc_covered(box, obox, NC_PLANE_TOL_M)
            contact = covered >= 0.5
        elif kind == "pin":
            axis, radius, box = data
            contact = False
            rkey = int(round(radius / NC_RADIUS_TOL_M))
            for k in (rkey - 1, rkey, rkey + 1):
                for other, o, dirn, r, obox in holes.get(k, []):
                    if other == body or abs(r - radius) > NC_RADIUS_TOL_M:
                        continue
                    if abs(dirn.X * axis.Direction.X + dirn.Y * axis.Direction.Y
                           + dirn.Z * axis.Direction.Z) < 0.9999:
                        continue
                    if _nc_axis_distance(axis, o) > 0.5 * NC_RADIUS_TOL_M:
                        continue
                    if overlap(box[0], box[1], obox[0], obox[1], reach):
                        contact = True
                        break
                if contact:
                    break
        else:
            box = data
            others = [x for x in near(body) if overlap(box[0], box[1], x[1], x[2], reach)]
            samples = _nc_samples(face)
            need = len(samples) // 2 + 1   # majority: stop as soon as it is known
            inside = air = 0
            for p, n in samples:
                if others and inside_other(_nc_step(p, n, NC_OFFSET_M), others):
                    inside += 1
                else:
                    air += 1
                if inside >= need or 2 * air >= len(samples):
                    break
            contact = inside >= need
        if contact:
            report.append((face, "contact"))
        else:
            faces.append(face)
            report.append((face, "air"))
    return faces, report


def _segment_distance_mm(q, segment):
    # Distance (mm) from point q (mm) to the segment's axis, ends included.
    a, b = segment['start'], segment['end']
    ab = [b[k] - a[k] for k in range(3)]
    aq = [q[k] - a[k] for k in range(3)]
    l2 = sum(c * c for c in ab)
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, sum(ab[k] * aq[k] for k in range(3)) / l2))
    return math.sqrt(sum((aq[k] - t * ab[k]) ** 2 for k in range(3)))


def circuit_of_face(face, circuit_data):
    # The face belongs to the first circuit for
    # which every sample point lies within one diameter of the axis of some
    # segment of that circuit (the wall is at half a diameter; drill ends
    # run up to 1.5 radii past a corner). Returns None when no circuit fits.
    points = [[1000.0 * c for c in (p.X, p.Y, p.Z)] for p, n in _nc_samples(face, CIRCUIT_GRID)]
    for key, segments in circuit_data.items():
        ok = True
        for q in points:
            if not any(_segment_distance_mm(q, seg) <= seg['diameter'] for seg in segments):
                ok = False
                break
        if ok:
            return key
    return None


class GeometryInterpreter:
    def __init__(self):
        pass
        
    def get_thermally_active_regions(self, water_channel, colors):
        self.cooling_channels = self.get_cooling_channels(water_channel)
        self.molding_surfaces = self.get_molding_surfaces(colors)
        self.natural_convection_surfaces = \
            self.get_natural_convection_surfaces()
        
    
    def get_cooling_channels(self, water_channel):
        self.cooling_channels = {
            "circuit_part": {Plane:[],
                                Cylinder: [],
                                NurbsSurface: []
                               }
        }
        
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            bodyname = body.Parent.GetName()
            n = NamedSelections(moldname,sym,sym_axis)
            part_id = n.get_part_id(bodyname)
            
            part = "circuit_part" if part_id in THERMAL_PART_IDS else None
            
            if (
                body.IsSuppressed == False and part in ["circuit_part"]
            ):
                for f, face in enumerate(body.Faces):
                    sel = Selection.Create(face)
                    face_rgb = ColorHelper.GetColor(sel)
                    face_color = (face_rgb.R, face_rgb.G, face_rgb.B)
                    
                    if face_color in water_channel.values():
                        shape_type = type(face.Shape.Geometry)
                        if shape_type in [Plane, Cylinder, NurbsSurface]:
                            self.cooling_channels[part][shape_type]\
                                .append(face)
                        else:
                            pass
        
        return self.cooling_channels
    
    def get_molding_surfaces(self, colors):
        self.molding_surfaces = {
            "cavity_surface": [],
            "core_surface":   []
        }
        
        core_color = colors['macho']['gravacao']
        cavity_color = colors['cavidade']['gravacao']
        
        for b, body in enumerate(GetRootPart().GetAllBodies()):
            bodyname = body.Parent.GetName()
            n = NamedSelections(moldname,sym,sym_axis)
            part_id = n.get_part_id(bodyname)
            
            part = "cavity_surface" if part_id in CAVITY_ID \
                else "core_surface" if part_id in CORE_ID \
                    else None
            
            if ( 
                body.IsSuppressed == False
                and part in ["cavity_surface", "core_surface"]
            ):
                for f, face in enumerate(body.Faces):
                    # Identify the color of the surface.
                    sel = Selection.Create(face)
                    face_rgb = ColorHelper.GetColor(sel)
                    face_color = (face_rgb.R, face_rgb.G, face_rgb.B)
                    
                    cond_1 = (
                       face_color == core_color and part == "core_surface")
                    cond_2 = (
                       face_color == cavity_color and part == "cavity_surface")
                    
                    if (cond_1 or cond_2):
                        self.molding_surfaces[part].append(face)
        
        return self.molding_surfaces
    
    def get_natural_convection_surfaces(self):
        # faces in contact with the air (see natural_convection_faces)
        bodies = [b for b in GetRootPart().GetAllBodies() if b.IsSuppressed == False]
        molding = [colors['macho']['gravacao'], colors['cavidade']['gravacao']]
        self.natural_convection_surfaces, report = natural_convection_faces(
            bodies, list(water_channel.values()), molding)
        counts = {}
        for face, reason in report:
            counts[reason] = counts.get(reason, 0) + 1
        print('Natural convection faces: {}'.format(counts))
        return self.natural_convection_surfaces

    def create_named_selections(self, circuit_data):
        #self.create_cooling_circuit_named_selections()
        self.create_molding_surface_named_selections()
        self.create_natural_convection_named_selections()
        self.create_individual_cooling_circuit_named_selections(circuit_data)
    
    def create_cooling_circuit_named_selections(self):
        pass
    
    def create_molding_surface_named_selections(self):
        # Initiate the list variables and create an empty selection, required
        # by the function.
        secondary_selection = Selection.Empty()
        
        # Assign core and cavity selections to a list.
        core_selection = self.molding_surfaces["core_surface"]
        cavity_selection = self.molding_surfaces["cavity_surface"]
        
        # Create a selection object.
        core_selection = Selection.Create(core_selection)
        cavity_selection = Selection.Create(cavity_selection)
        
        # Create and rename core selection.
        create_named_selection(core_selection, secondary_selection, "Core_molding_surface")  # V252
        
        # Create and rename cavity selection.
        create_named_selection(cavity_selection, secondary_selection, "Cavity_molding_surface")  # V252
        
    def create_natural_convection_named_selections(self):
        secondary_selection = Selection.Empty()
        
        convection_surfaces = self.natural_convection_surfaces
        
        surfaces_selection = Selection.Create(convection_surfaces)
        
        create_named_selection(surfaces_selection, secondary_selection, "Natural_convection_surfaces")  # V252

    def create_individual_cooling_circuit_named_selections(self, circuit_data):
        circuit_faces = {}
        for key in circuit_data.keys():
        	circuit_faces[key] = []

        for zone_key, face_types in self.cooling_channels.items():
            relevant_faces = [face for faces in face_types.values() 
                              for face in faces]

            for face in relevant_faces:
                ref_face = face
                channel_key = self.circuit_identifier(ref_face, circuit_data)
                
                if channel_key is not None:
                    #circuit_zone[zone].append(channel_key)
                    circuit_faces[channel_key].append(ref_face)

        secondary_selection = Selection.Empty()
        for channel_key, circuit_surfaces in circuit_faces.items():
            selected_surfaces = Selection.Create(circuit_surfaces)

            group_name = "Cooling_circuit_" + str(channel_key)
            create_named_selection(selected_surfaces, secondary_selection, group_name)  # V252
    
    def circuit_identifier(self, face, circuit_data):
        # circuit of a channel face, from the distance of its points to the circuit axes
        return circuit_of_face(face, circuit_data)


Geometry_interpreter = GeometryInterpreter()
Geometry_interpreter.get_thermally_active_regions(water_channel, colors)
Geometry_interpreter.create_named_selections(Circuit_data)

""")


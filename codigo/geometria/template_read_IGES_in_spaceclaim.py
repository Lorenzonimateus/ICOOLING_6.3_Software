# SpaceClaim script that reads a cooling circuit IGES file (SpaceClaim 2025 R2):
# - curves are inserted with ImportOptions.ImportCurves = True (the SpaceClaim
#   option is off by default);
# - curves are classified by geometry (line, circle, other): SpaceClaim names
#   every imported curve "Curve";
# - colours are classified by their dominant channel: SpaceClaim returns
#   imported curve colours in pale tones, for example pure blue as
#   (143, 143, 175) and black as (30, 30, 30);
# - each circle gives "diameter" (diagonal of its bounding box) and
#   "true_diameter" (from its radius), which the thermal model uses.
data = r'''
#input_file_path = ...
#output_file_path = ...
try:
    importOptions = ImportOptions.Create()
    importOptions.ImportCurves = True
    DocumentInsert.Execute(input_file_path, importOptions, None)
except:
    # Create and write an error file.
    with open(error_file_path, "w+") as f:
        f.write(
            "Error while importing the {} circuit file to Spaceclaim."\
                .format(zone)
        )

    raise Exception(
        "Error while importing the {} circuit file to Spaceclaim.".format(zone)
    )


def get_color_name(rgb):
    # Dominant channel, with a margin, so that the pale tones of SpaceClaim
    # 2025 R2 and the exact colours of earlier versions both classify.
    r, g, b = rgb
    if max(r, g, b) < 80:
        color_name = "Black"
    elif min(r, g, b) > 200 and max(r, g, b) - min(r, g, b) < 20:
        color_name = "White"
    elif b > r + 20 and b > g + 20:
        color_name = "Blue"
    elif r > g + 20 and r > b + 20:
        color_name = "Red"
    else:
        color_name = None

    return color_name

def get_diameter(bounding_box):
    # diagonal of the bounding box
    size = bounding_box.Size
    x = size.X
    y = size.Y
    z = size.Z
    diameter = (x**2.0 + y**2.0 + z**2.0) ** 0.5
    return diameter * 1000.0

def get_true_diameter(curve, bounding_box):
    try:
        return 2.0 * curve.Shape.Geometry.Radius * 1000.0
    except:
        size = bounding_box.Size
        return max(size.X, size.Y, size.Z) * 1000.0

def get_centre(bounding_box):
    # Centre coordinates.
    center = bounding_box.Center
    x = center.X * 1000.0
    y = center.Y * 1000.0
    z = center.Z * 1000.0
    center = (x,y,z)
    return center

def get_line_points(curve):
    # Start point coordinates.
    x1, y1, z1 = curve.EvalStart().Point
    start_point = (x1 * 1000, y1 * 1000, z1 * 1000)

    # End point coordinates.
    x2, y2, z2 = curve.EvalEnd().Point
    end_point = (x2 * 1000, y2 * 1000, z2 * 1000)

    return start_point, end_point

def get_spline_points(curve):
    # Start point coordinates.
    x1, y1, z1 = curve.EvalStart().Point
    start_point = (x1 * 1000, y1 * 1000, z1 * 1000)

    # Middle point coordinates.
    x2, y2, z2 = curve.EvalMid().Point
    mid_point = (x2 * 1000, y2 * 1000, z2 * 1000)

    # End point coordinates.
    x3, y3, z3 = curve.EvalEnd().Point
    end_point = (x3 * 1000, y3 * 1000, z3 * 1000)

    return start_point, mid_point, end_point

def curve_kind(curve):
    geometry = curve.Shape.Geometry
    closed = curve.EvalStart().Point == curve.EvalEnd().Point
    if isinstance(geometry, Line):
        return "Line"
    if isinstance(geometry, Circle):
        return "Circle" if closed else "Spline"
    return "Spline"

try:
    # Initialize variables.
    all_components = [GetRootPart()] + list(GetRootPart().GetAllComponents())
    circles = []
    lines = []
    splines = []

    for component in all_components:
        if component is GetRootPart():
            comp_curves = list(component.Curves)
        else:
            comp_curves = component.GetAllCurves()

        for curve in comp_curves:
            name = curve_kind(curve)

            if name == "Spline":
                start, mid, end = get_spline_points(curve)
                splines.append(
                    {"start": [start, mid], "end": [mid, end]}
                )

            elif name == "Line":
                start, end = get_line_points(curve)
                lines.append(
                    {"start":start, "end": end}
                )

            elif name == "Circle":
                bounding_box = curve.Shape.GetBoundingBox(Matrix())
                diameter = get_diameter(bounding_box)
                true_diameter = get_true_diameter(curve, bounding_box)
                centre = get_centre(bounding_box)
                rgb = ColorHelper.GetColor(Selection.Create([curve]))
                rgb = (int(str(rgb.R)), int(str(rgb.G)), int(str(rgb.B)))
                color_name = get_color_name(rgb)
                circles.append(
                    {"centre":centre, "diameter": diameter, "color": color_name,
                     "true_diameter": true_diameter, "rgb": rgb}
                )

    # Prepare the file content.
    content = str(circles) + '\n' \
            + str(splines) + '\n' \
            + str(lines)
except:
    # Create and write an error file.
    import traceback
    with open(error_file_path, "w+") as f:
        f.write(
            "Error in the interpretation of the {} cooling circuit IGES file. "
            "Please confirm its correct definition, including color code "
            "assignment.\n".format(zone) + traceback.format_exc()
        )

# Create and write the output file.
with open(output_file_path, "w+") as file:
    file.write(content)

'''

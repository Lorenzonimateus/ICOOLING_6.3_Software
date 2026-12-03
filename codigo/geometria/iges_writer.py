"""Write cooling circuit IGES files in the colour convention of the software.

The thermal model reads a circuit file through SpaceClaim (template_read_IGES_in_spaceclaim):
lines and splines are the channel centrelines, and full circles mark special
points by colour: blue on each inlet, black on the tip of each baffle (red and
white are read but not used). Only lines and circles are written here.

IGES 5.3, fixed 80 column format, millimetres:
- entity 110 (line) for each centreline segment;
- entity 100 (circular arc, start = end for a full circle) drawn in the plane
  normal to the channel, placed by an entity 124 transformation matrix;
- colour as an entity 314 (RGB in percent) pointed to by the directory entry.
  SpaceClaim 2025 R2 reads 314 colours exactly, but maps the IGES standard
  colour numbers (1 black, 4 blue, ...) to pale tones such as (143, 143, 175),
  which the reader would not recognise. NX also writes its colours as entity 314.

Usage as a module:
    from iges_writer import write_iges
    write_iges(path, lines=[(p0, p1), ...], circles=[(centre, normal, diameter, "Blue"), ...])
"""
import datetime
import math

COLOUR_RGB = {"Black": (0, 0, 0), "Red": (255, 0, 0), "Green": (0, 255, 0), "Blue": (0, 0, 255),
              "Yellow": (255, 255, 0), "Magenta": (255, 0, 255), "Cyan": (0, 255, 255),
              "White": (255, 255, 255)}


def _num(value):
    """IGES real: plain decimal, enough digits for 0.001 mm."""
    text = "{:.6f}".format(float(value)).rstrip("0")
    return text + "0" if text.endswith(".") else text


def _frame(normal):
    """Rotation matrix whose third column is the unit normal."""
    nx, ny, nz = normal
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    z = (nx / n, ny / n, nz / n)
    helper = (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0)
    x = (helper[1] * z[2] - helper[2] * z[1], helper[2] * z[0] - helper[0] * z[2],
         helper[0] * z[1] - helper[1] * z[0])
    m = math.sqrt(sum(c * c for c in x))
    x = tuple(c / m for c in x)
    y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
    # Columns x, y, z.
    return ((x[0], y[0], z[0]), (x[1], y[1], z[1]), (x[2], y[2], z[2]))


def _wrap(params, de_pointer, width=64):
    """Split a free format parameter record into 64 column chunks."""
    lines, current = [], ""
    for i, token in enumerate(params):
        token = token + (";" if i == len(params) - 1 else ",")
        if len(current) + len(token) > width:
            lines.append(current)
            current = ""
        current += token
    lines.append(current)
    return [(text, de_pointer) for text in lines]


def write_iges(path, lines, circles, author="Nelson Mateus Lorenzoni", name="circuit"):
    entities = []  # (type, params, colour, transform index or 0)
    colour_entity = {}  # colour name -> index of its 314 entity (1-based)
    for _, _, _, colour in circles:
        if colour not in colour_entity:
            rgb = COLOUR_RGB[colour]
            entities.append((314, [_num(100.0 * c / 255.0) for c in rgb]
                             + ["{}H{}".format(len(colour), colour)], 0, 0))
            colour_entity[colour] = len(entities)
    for p0, p1 in lines:
        entities.append((110, [_num(c) for c in (*p0, *p1)], 0, 0))
    for centre, normal, diameter, colour in circles:
        r = _frame(normal)
        matrix = [r[0][0], r[0][1], r[0][2], centre[0],
                  r[1][0], r[1][1], r[1][2], centre[1],
                  r[2][0], r[2][1], r[2][2], centre[2]]
        entities.append((124, [_num(v) for v in matrix], 0, 0))
        radius = diameter / 2.0
        arc = [0.0, 0.0, 0.0, radius, 0.0, radius, 0.0]
        # The transform is the entity just before this one.
        # Negative colour field: pointer to the 314 entity's directory entry.
        entities.append((100, [_num(v) for v in arc], -(2 * colour_entity[colour] - 1),
                         len(entities)))

    # Parameter data, then directory entries pointing to it.
    p_lines, d_lines = [], []
    for k, (etype, params, colour, transform) in enumerate(entities):
        de_seq = 2 * k + 1
        start = len(p_lines) + 1
        p_lines += _wrap([str(etype)] + params, de_seq)
        count = len(p_lines) - start + 1
        t_pointer = 2 * (transform - 1) + 1 if transform else 0
        d_lines.append("{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}D{:>7}".format(
            etype, start, 0, 1, 0, 0, t_pointer, 0, "00000000" if etype != 124 else "00000000",
            de_seq))
        d_lines.append("{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}{:>8}D{:>7}".format(
            etype, 0, colour, count, 0, "", "", "", 0, de_seq + 1))

    stamp = datetime.datetime.now().strftime("%Y%m%d.%H%M%S")
    file_name = path.replace("\\", "/").split("/")[-1]
    g_params = ["1H,", "1H;", "{}H{}".format(len(name), name),
                "{}H{}".format(len(file_name), file_name), "8HiCOOLING", "3H1.0",
                "32", "38", "6", "308", "15", "{}H{}".format(len(name), name), "1.0", "2", "2HMM",
                "1", "0.01", "15H" + stamp, "0.001", "10000.0",
                "{}H{}".format(len(author), author), "14HSTAR Institute", "11", "0", "15H" + stamp]
    g_text = ",".join(g_params) + ";"
    g_lines = [g_text[i:i + 72] for i in range(0, len(g_text), 72)]

    out = []
    s_text = "Cooling circuit centrelines written by codigo/geometria/iges_writer.py"
    out.append("{:<72}S{:>7}".format(s_text, 1))
    for i, text in enumerate(g_lines):
        out.append("{:<72}G{:>7}".format(text, i + 1))
    for i, text in enumerate(d_lines):
        out.append(text)
    for i, (text, de) in enumerate(p_lines):
        out.append("{:<64}{:>8}P{:>7}".format(text, de, i + 1))
    out.append("S{:>7}G{:>7}D{:>7}P{:>7}{:>40}T{:>7}".format(
        1, len(g_lines), len(d_lines), len(p_lines), "", 1))
    with open(path, "w", newline="\r\n") as handle:
        handle.write("\n".join(out) + "\n")
    return path

"""
Generate a Cartesian point cloud for FLIGHTLAB intftabxyz.tab
and visualize the interference points together with the aircraft STL.

The script:
1. Loads the previously aligned aircraft STL geometry in feet.
2. Uses the FLIGHTLAB inertial coordinate frame.
3. Generates interference points using uniform spacing.
4. Normalizes the interference-point coordinates using INTFREFLEN_FT.
5. Exports the interference points to a FLIGHTLAB-compatible .tab file.
6. Prints the point-cloud dimensions and total number of points.
7. Visualizes the STL, interference plane, and point-cloud boundaries.

The script is intended for preparation and verification of interference
point locations used for flow-field evaluation in FLIGHTLAB.
"""

from pathlib import Path
from itertools import product

import numpy as np
import trimesh
import matplotlib.pyplot as plt

from mpl_toolkits.mplot3d.art3d import Poly3DCollection

# ==============================================================
# User settings
# ==============================================================

STL_FILE = (
    Path(__file__).resolve().parent
    / "simplified airframe_aligned.stl"
)

# Verify that the aligned STL file exists
if not STL_FILE.is_file():
    raise FileNotFoundError(
        f"\nAligned STL file not found: {STL_FILE}\n"
        "Please run 'generate_panelgeom.py' first to generate the rotated and translated STL geometry."
    )

OUTPUT_FILE = (
    Path(__file__).resolve().parent.parent.parent
    / "data"
    / "flightlab_input"
    / "intftabxyz.tab"
)

# Visualization settings
SHOW_PLANE = True
SHOW_BOUNDARIES = True

# ==============================================================
# Conversion factors
# ==============================================================

# Conversion factors
MM_TO_FT = 1.0 / 304.8
FT_TO_MM = 304.8

# FLIGHTLAB normalization reference length (mean chord)
INTFREFLEN_MM = 312.267658
INTFREFLEN_FT = INTFREFLEN_MM * MM_TO_FT

# ==============================================================
# Coordinate systems
# ==============================================================

# Pusher propeller hub location in inertial coordinates
PUSHER_ORIGIN_FT = np.array([
    -1.2720,
     0.0,
    -89.9636
])
PUSHER_ORIGIN_MM = PUSHER_ORIGIN_FT * FT_TO_MM

# Wing alignment offset in inertial coordinates
WING_ORIGIN_MM = np.array([
    150.0,
      0.0,
    -11.1
])
WING_ORIGIN_FT = WING_ORIGIN_MM * MM_TO_FT

# Aircraft reference origin in inertial coordinates
INERTIAL_ORIGIN_FT = np.array([
     0.0,
     0.0,
    -90.0
])
INERTIAL_ORIGIN_MM = INERTIAL_ORIGIN_FT * FT_TO_MM

# ==============================================================
# Point-cloud settings
# ==============================================================

# Flow-field plane location relative to pusher propeller hub [mm]
# Negative x corresponds to the downstream direction
X_PLANE_BODY = -50.0

# Plane boundaries relative to pusher propeller hub [mm]
Y_MIN = -698
Y_MAX = 248

Z_MIN = -200
Z_MAX = 200

# Uniform YZ-spacing [mm]
DY = 2
DZ = 2

# ==============================================================
# Create coordinates relative to pusher propeller hub
# ==============================================================

x_values = np.array([X_PLANE_BODY])

y_values = np.arange(
    Y_MIN,
    Y_MAX + 0.5 * DY,
    DY
)

z_values = np.arange(
    Z_MIN,
    Z_MAX + 0.5 * DZ,
    DZ
)

# ==============================================================
# Create point cloud
# ==============================================================

# Generate points on the y-z plane
points_body_mm = np.array([
    [x, y, z]
    for y, z, x in product(
        y_values,
        z_values,
        x_values
    )
])

# Convert to feet
points_body_ft = points_body_mm * MM_TO_FT

# Transform point coordinates into inertial frame
points_inertial_ft = points_body_ft + PUSHER_ORIGIN_FT

# Convert inertial coordinates to millimeters
points_inertial_mm = points_inertial_ft * FT_TO_MM

# Normalize all coordinates
points_nd = points_inertial_ft / INTFREFLEN_FT

# ==============================================================
# Write FLIGHTLAB file
# ==============================================================

# Create output directory if necessary
OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

with open(OUTPUT_FILE, "w", encoding="utf-8") as file:

    file.write("# Template: intftabxyz\n")
    file.write("# Desc:     Position of flowfield interference points in inertial frame\n")
    file.write("#\n")
    file.write("# INTFREFLEN: Reference length for position normalization\n")
    file.write("# INTFXYZ:    Normalized flowfield point positions in inertial frame\n")
    file.write("##\n")
    file.write("!T INTFREFLEN\n")
    file.write("!U ft\n")
    file.write(f"   {INTFREFLEN_FT:.9f}\n")
    file.write("!M INTFXYZ\n")
    file.write("!U nd\n")

    # Write interference points
    np.savetxt(
        file,
        points_nd,
        fmt="   % .9f   % .9f   % .9f"
    )

# ==============================================================
# Print information
# ==============================================================

number_of_points = len(points_nd)

print(f"\nCreated: {OUTPUT_FILE}")

print("\nPOINT-CLOUD INFORMATION")
print("-" * 45)
print(f"X points:       {len(x_values)}")
print(f"Y points:       {len(y_values)}")
print(f"Z points:       {len(z_values)}")
print(f"Total points:   {number_of_points:,}")

print("\nPOINT-CLOUD BOUNDARIES RELATIVE TO PUSHER HUB [mm]")
print("-" * 45)
print(f"X: {x_values.min():.1f} to {x_values.max():.1f}")
print(f"Y: {y_values.min():.1f} to {y_values.max():.1f}")
print(f"Z: {z_values.min():.1f} to {z_values.max():.1f}")

print("\nPOINT-CLOUD BOUNDARIES IN INERTIAL FRAME [ft]")
print("-" * 45)

for i, axis in enumerate(["X", "Y", "Z"]):
    print(
        f"{axis}: "
        f"{points_inertial_ft[:, i].min():.6f} to "
        f"{points_inertial_ft[:, i].max():.6f}"
    )

print("\nPOINT-CLOUD DIMENSIONS [mm]")
print("-" * 45)
print(f"Width:          {np.ptp(y_values):.1f}")
print(f"Height:         {np.ptp(z_values):.1f}")
print(f"Y spacing:      {DY:.1f}")
print(f"Z spacing:      {DZ:.1f}")

print(f"\nReference length: {INTFREFLEN_FT:.9f} ft")

# ==============================================================
# Load aligned STL
# ==============================================================

# Load previously aligned STL geometry
# Coordinates are already in feet
mesh = trimesh.load(
    STL_FILE,
    force="mesh"
)

# Rotate STL 180 degrees around the Y-axis
rotation_matrix = trimesh.transformations.rotation_matrix(
    np.pi,
    [0, 1, 0]
)
mesh.apply_transform(rotation_matrix)

# Translate STL from aircraft frame to inertial frame
mesh.vertices += INERTIAL_ORIGIN_FT

# Align STL
mesh.vertices += WING_ORIGIN_FT

# ==============================================================
# Define interference-plane boundaries
# ==============================================================

# Define the four corners of the interference plane
plane_corners_mm = np.array([
    [X_PLANE_BODY, y_values.min(), z_values.min()],
    [X_PLANE_BODY, y_values.max(), z_values.min()],
    [X_PLANE_BODY, y_values.max(), z_values.max()],
    [X_PLANE_BODY, y_values.min(), z_values.max()]
])

# Transform plane corners into inertial frame
plane_corners_ft = (
    plane_corners_mm * MM_TO_FT
    + PUSHER_ORIGIN_FT
)

# Close the interference-plane boundary
plane_boundary_ft = np.vstack([
    plane_corners_ft,
    plane_corners_ft[0]
])

# ==============================================================
# Plot STL and interference points
# ==============================================================

fig = plt.figure(figsize=(12, 8))
ax = fig.add_subplot(111, projection="3d")

# --------------------------------------------------------------
# STL mesh
# --------------------------------------------------------------

mesh_collection = Poly3DCollection(
    mesh.triangles,
    alpha=0.85
)

mesh_collection.set_facecolor("lightgray")
mesh_collection.set_edgecolor("none")

ax.add_collection3d(mesh_collection)

# --------------------------------------------------------------
# Interference plane
# --------------------------------------------------------------

if SHOW_PLANE:

    plane_collection = Poly3DCollection(
        [plane_corners_ft],
        alpha=0.20
    )

    plane_collection.set_facecolor("tab:blue")
    plane_collection.set_edgecolor("none")

    ax.add_collection3d(plane_collection)

# --------------------------------------------------------------
# Interference-plane boundaries
# --------------------------------------------------------------

if SHOW_BOUNDARIES:

    ax.plot(
        plane_boundary_ft[:, 0],
        plane_boundary_ft[:, 1],
        plane_boundary_ft[:, 2],
        color="tab:blue",
        linewidth=1.5,
        label="Interference plane"
    )

# --------------------------------------------------------------
# Axis labels
# --------------------------------------------------------------

ax.set_xlabel("x [ft]")
ax.set_ylabel("y [ft]")
ax.set_zlabel("z [ft]")

# --------------------------------------------------------------
# Plot limits
# --------------------------------------------------------------

# Combine STL vertices, interference plane, and reference points
all_points = np.vstack([
    mesh.vertices,
    plane_corners_ft,
    PUSHER_ORIGIN_FT,
    INERTIAL_ORIGIN_FT
])

mins = all_points.min(axis=0)
maxs = all_points.max(axis=0)

center = (mins + maxs) / 2
radius = np.max(maxs - mins) / 2

# Add margin to plot boundaries
radius *= 1.05

ax.set_xlim(
    center[0] - radius,
    center[0] + radius
)

ax.set_ylim(
    center[1] - radius,
    center[1] + radius
)

ax.set_zlim(
    center[2] - radius,
    center[2] + radius
)

ax.set_box_aspect((1, 1, 1))

# --------------------------------------------------------------
# Viewing angle
# --------------------------------------------------------------

ax.view_init(
    elev=25,
    azim=-60
)

# --------------------------------------------------------------
# Final visualization
# --------------------------------------------------------------

plt.tight_layout()
plt.show()
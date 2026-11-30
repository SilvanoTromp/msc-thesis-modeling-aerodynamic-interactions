"""
Convert FLIGHTLAB panel geometry and vortex particle data to ParaView.

The script:
1. Processes four predefined FLIGHTLAB simulation cases.
2. Reads panel geometry and configuration from the case folders.
3. Searches all vpmcheckpoint-step-*.tab files in the wake folder.
4. Searches all panel3doutput1-step-*.tab files in the wake folder.
5. Reads FLIGHTLAB scalar and multidimensional data blocks.
6. Extracts vortex particle positions and associated particle quantities.
7. Extracts newly generated source vortex particles.
8. Reconstructs the structured quadrilateral panel geometry.
9. Verifies panel geometry against aerodynamic control points.
10. Assigns aerodynamic quantities to the panel cells.
11. Converts dimensional quantities from Imperial to SI units.
12. Exports compressed ParaView-compatible VTP files.
13. Generates PVD collections for time-dependent visualization.
14. Saves all output files in each case's ParaView folder.

All dimensional coordinates are in m, velocities in m/s,
vortex particle strengths in m^2/s, and time in s when a
physical time step is specified.

Dimensionless quantities and particle identifiers are retained.
"""

from pathlib import Path
import re
import warnings
import xml.etree.ElementTree as ET

import numpy as np
import pyvista as pv

from scipy.spatial import cKDTree

# ==============================================================
# Settings
# ==============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent

FLIGHTLAB_DIR = PROJECT_ROOT / "results" / "FLIGHTLAB"

# Simulation cases to process
CASE_FOLDERS = [
    "V-0_alpha-0_RPMs-6000-6000-1",
    "V-5.10_alpha-6_RPMs-6700-6169-2189",
    "V-10.30_alpha-6_RPMs-6700-5754-3705",
    "V-16.50_alpha-6_RPMs-1-1-5500",
]

# Output folder
OUTPUT_FOLDER = "ParaView"

# Export options
EXPORT_PARTICLES = True
EXPORT_SOURCE_PARTICLES = True
EXPORT_PANELS = True
EXPORT_PANEL_CONTROL_POINTS = True

# Retain original FLIGHTLAB particle and panel arrays
KEEP_ORIGINAL_DATA = True

# Retain additional compatible arrays not explicitly defined below
KEEP_ADDITIONAL_DATA = True

# Save scalar configuration and solver metadata as field data
KEEP_FIELD_DATA = True

# Save binary VTP files
BINARY_OUTPUT = True

# Process every Nth available output file
STEP_STRIDE = 1

# Restrict exported simulation steps
# Set to None to process all available steps
MIN_STEP = None
MAX_STEP = None

# Physical time step in seconds
# If None, PVD collections use the simulation step number
TIME_STEP = None

# Optional physical time step for each individual case
CASE_TIME_STEPS = {
    # "V-0_alpha-0_RPMs-6000-6000-1": 0.0001388889,
}

# Maximum number of particles to export per snapshot
# Set to None to retain all particles
MAX_PARTICLES = None

# Random seed for optional particle subsampling
RANDOM_SEED = 42

# Panel geometry verification
# Maximum acceptable RMS distance between panel centroids
# and aerodynamic control points, relative to panel spacing
PANEL_MATCH_TOLERANCE = 0.75

# Allow translation estimated from aerodynamic control points
# Useful when PEDGE and pxaero use different coordinate origins
ALLOW_INFERRED_TRANSLATION = True

# Skip panel surface export if geometry verification fails
STRICT_PANEL_VERIFICATION = True

# Unit conversions
FT_TO_M = 0.3048
FT2_TO_M2 = FT_TO_M ** 2

# ==============================================================
# FLIGHTLAB variable definitions
# ==============================================================

# Original variable:
#     (ParaView name, conversion factor)

PARTICLE_VARIABLES = {
    "gamapar1": ("Gamma", FT2_TO_M2),
    "velpar1": ("Velocity", FT_TO_M),
    "sigmapar1": ("Sigma", 1.0),
    "agepar1": ("ParticleAge", 1.0),
    "srctagpar1": ("SourceTag", 1.0),
    "nogupdpar1": ("NoGammaUpdate", 1.0),
}

SOURCE_PARTICLE_VARIABLES = {
    "gamaparnew1": ("Gamma", FT2_TO_M2),
    "sigmaparnew1": ("Sigma", 1.0),
    "srctagparnew1": ("SourceTag", 1.0),
}

PANEL_VARIABLES = {
    "cppnl": ("PressureCoefficient", 1.0),
    "psor": ("SourceStrength", FT_TO_M),
    "pdub": ("DoubletStrength", FT2_TO_M2),
    "pxaero": ("AerodynamicControlPoint", FT_TO_M),
    "pintiv": ("InterferenceVelocity", FT_TO_M),
    "dpotdtext": ("PotentialTimeDerivative", FT2_TO_M2),
    "vpanl": ("PanelVelocity_ND", 1.0),
}

# ==============================================================
# FLIGHTLAB TAB file reader
# ==============================================================

def read_tab_file(file_path):
    """
    Read FLIGHTLAB !B and !T data blocks.

    Supported block formats:
        !B variable_name n_components n_entries
        !T variable_name

    Variable names are converted to lowercase.

    Numeric arrays are retained with their original block dimensions.
    """

    data = {}

    current_name = None
    current_shape = None
    current_values = []

    def save_block():

        if current_name is None:
            return

        if not current_values:
            return

        # Convert Fortran D notation to standard E notation
        numeric_text = " ".join(current_values)
        numeric_text = numeric_text.replace("D", "E")
        numeric_text = numeric_text.replace("d", "e")

        values = np.fromstring(
            numeric_text,
            sep=" ",
            dtype=np.float64,
        )

        if current_shape is not None:

            n_components, n_entries = current_shape

            expected_size = n_components * n_entries

            if values.size != expected_size:

                warnings.warn(
                    f"{file_path.name}: Block {current_name} "
                    f"contains {values.size} values; "
                    f"expected {expected_size}."
                )

            else:

                # Consecutive components belong to the same entry
                values = values.reshape(
                    n_entries,
                    n_components,
                )

                # Store scalar arrays as one-dimensional arrays
                if n_components == 1:
                    values = values[:, 0]

        if current_name in data:

            warnings.warn(
                f"{file_path.name}: Repeated block "
                f"{current_name}; retaining the last occurrence."
            )

        data[current_name] = values

    with file_path.open(
        "r",
        encoding="utf-8",
        errors="replace",
    ) as file:

        for line in file:

            line = line.strip()

            # Ignore comments and empty lines
            if not line or line.startswith("#"):
                continue

            # Start a new FLIGHTLAB data block
            if line.startswith("!"):

                save_block()

                current_name = None
                current_shape = None
                current_values = []

                parts = line.split()

                if len(parts) < 2:
                    continue

                block_type = parts[0].upper()

                if block_type not in ("!B", "!T"):
                    continue

                current_name = parts[1].lower()

                if block_type == "!B" and len(parts) >= 4:

                    current_shape = (
                        int(parts[2]),
                        int(parts[3]),
                    )

                continue

            if current_name is not None:
                current_values.append(line)

        # Save the final block
        save_block()

    return data


def get_scalar(data, name, default=None):
    """
    Extract a scalar value from a FLIGHTLAB data block.
    """

    if name.lower() not in data:
        return default

    values = np.asarray(data[name.lower()]).ravel()

    if values.size == 0:
        return default

    return float(values[0])


def get_vectors(data, name):
    """
    Extract a three-component vector array.
    """

    if name.lower() not in data:

        raise KeyError(
            f"Missing required variable: {name}"
        )

    values = np.asarray(data[name.lower()])

    if values.ndim == 2:

        if values.shape[1] == 3:
            return values

        if values.shape[0] == 3:
            return values.T

    if values.size % 3 != 0:

        raise ValueError(
            f"Invalid vector dimensions for {name}: "
            f"{values.shape}"
        )

    return values.reshape(-1, 3)


# ==============================================================
# Simulation step handling
# ==============================================================

def extract_step(file_path):
    """
    Extract the simulation step number from a filename.
    """

    match = re.search(
        r"step-(\d+)",
        file_path.stem,
        flags=re.IGNORECASE,
    )

    if match is None:

        raise ValueError(
            f"Could not extract step number: {file_path.name}"
        )

    return int(match.group(1))


def find_step_files(folder, pattern):
    """
    Find and numerically sort simulation output files.
    """

    files = sorted(
        folder.glob(pattern),
        key=extract_step,
    )

    if MIN_STEP is not None:

        files = [
            file for file in files
            if extract_step(file) >= MIN_STEP
        ]

    if MAX_STEP is not None:

        files = [
            file for file in files
            if extract_step(file) <= MAX_STEP
        ]

    return files[::STEP_STRIDE]


def get_simulation_time(step, case_name):
    """
    Calculate physical time or return the simulation step number.
    """

    dt = CASE_TIME_STEPS.get(
        case_name,
        TIME_STEP,
    )

    if dt is None:
        return float(step)

    return float(step * dt)


# ==============================================================
# VTK data handling
# ==============================================================

def add_data_array(container, name, values):
    """
    Add a numeric array to a VTK data container.

    Higher-dimensional arrays are flattened while retaining
    the first dimension as the number of entries.
    """

    values = np.asarray(values)

    if values.size == 0:
        return

    if values.ndim == 0:
        values = values.reshape(1)

    if values.ndim > 2:

        values = values.reshape(
            values.shape[0],
            -1,
        )

    container[name] = np.ascontiguousarray(values)


def add_magnitude(container, name, values):
    """
    Calculate the magnitude of a vector quantity.
    """

    values = np.asarray(values)

    if values.ndim == 2 and values.shape[1] == 3:

        container[f"{name}Magnitude"] = np.linalg.norm(
            values,
            axis=1,
        )


def add_field_data(mesh, data, prefix="FL_"):
    """
    Retain small metadata arrays as VTK field data.

    Large particle and panel arrays are handled separately.
    """

    if not KEEP_FIELD_DATA:
        return

    for name, values in data.items():

        values = np.asarray(values)

        if 0 < values.size <= 16:

            mesh.field_data[f"{prefix}{name}"] = (
                values.ravel()
            )


def get_entity_array(values, n_entities, allow_trimming=False):
    """
    Extract an array associated with particles or panels.

    Particle arrays may include unused preallocated entries.
    """

    values = np.asarray(values)

    if values.ndim == 0:
        return None

    if values.shape[0] == n_entities:
        return values

    if (
        allow_trimming
        and values.shape[0] > n_entities
    ):
        return values[:n_entities]

    return None


def attach_entity_data(
    container,
    data,
    variable_definitions,
    n_entities,
    indices=None,
    allow_trimming=False,
    additional_pattern=None,
    excluded_names=None,
):
    """
    Attach converted and original FLIGHTLAB data arrays.

    Known dimensional quantities are converted to SI units.
    Additional arrays retain their original FLIGHTLAB units.
    """

    excluded_names = set(excluded_names or [])

    for original_name, values in data.items():

        if original_name in excluded_names:
            continue

        is_known = original_name in variable_definitions

        is_additional = (
            KEEP_ADDITIONAL_DATA
            and additional_pattern is not None
            and re.search(
                additional_pattern,
                original_name,
            )
        )

        if not is_known and not is_additional:
            continue

        values = get_entity_array(
            values,
            n_entities,
            allow_trimming=allow_trimming,
        )

        if values is None:
            continue

        if indices is not None:
            values = values[indices]

        # Store known quantities in SI units
        if is_known:

            output_name, factor = (
                variable_definitions[original_name]
            )

            converted = values * factor

            add_data_array(
                container,
                output_name,
                converted,
            )

            add_magnitude(
                container,
                output_name,
                converted,
            )

        # Retain original FLIGHTLAB quantities
        if KEEP_ORIGINAL_DATA or not is_known:

            add_data_array(
                container,
                f"FL_{original_name}",
                values,
            )


# ==============================================================
# Vortex particle export
# ==============================================================

def create_particle_mesh(data, source_particles=False):
    """
    Create a VTK point cloud containing vortex particles.

    Existing and newly generated source particles are exported
    separately because they have different available quantities.
    """

    if source_particles:

        position_name = "xyzparnew1"
        count_name = "nparnew1"

        variable_definitions = SOURCE_PARTICLE_VARIABLES

        additional_pattern = r"parnew1$"

    else:

        position_name = "xyzpar1"
        count_name = "npar1"

        variable_definitions = PARTICLE_VARIABLES

        additional_pattern = r"par1$"

    if position_name not in data:
        return None

    positions = get_vectors(
        data,
        position_name,
    )

    n_particles = int(
        get_scalar(
            data,
            count_name,
            len(positions),
        )
    )

    if n_particles <= 0:
        return None

    if n_particles > len(positions):

        raise ValueError(
            f"{count_name} exceeds available positions."
        )

    # Exclude unused preallocated particle positions
    positions = positions[:n_particles]

    # Select valid particle positions
    indices = np.flatnonzero(
        np.all(np.isfinite(positions), axis=1)
    )

    # Optionally reduce the number of exported particles
    if (
        MAX_PARTICLES is not None
        and len(indices) > MAX_PARTICLES
    ):

        rng = np.random.default_rng(RANDOM_SEED)

        indices = np.sort(
            rng.choice(
                indices,
                size=MAX_PARTICLES,
                replace=False,
            )
        )

    # Convert particle positions from feet to metres
    points = positions[indices] * FT_TO_M

    # Create point cloud with explicit vertex cells
    mesh = pv.PolyData(points)

    # Retain the original particle array index
    mesh.point_data["ParticleIndex"] = indices

    if KEEP_ORIGINAL_DATA:

        mesh.point_data[f"FL_{position_name}"] = (
            positions[indices]
        )

    # Attach particle quantities
    attach_entity_data(
        mesh.point_data,
        data,
        variable_definitions,
        n_particles,
        indices=indices,
        allow_trimming=True,
        additional_pattern=additional_pattern,
        excluded_names={
            position_name,
            count_name,
            "maxpar1",
            "maxparnew1",
            "mhist1",
            "nvtxsrc1",
            "avgvelpar1",
        },
    )

    # Retain checkpoint metadata
    add_field_data(mesh, data)

    mesh.field_data["OriginalParticleCount"] = (
        np.array([n_particles])
    )

    mesh.field_data["ExportedParticleCount"] = (
        np.array([mesh.n_points])
    )

    return mesh


# ==============================================================
# Structured panel geometry
# ==============================================================

def create_quad_connectivity(n_rows, n_cols, order):
    """
    Generate quadrilateral connectivity for a structured surface.

    The panel vertices are arranged on a grid with dimensions:
        (n_rows + 1) x (n_cols + 1)

    Both C and Fortran ordering can be evaluated.
    """

    vertex_indices = np.arange(
        (n_rows + 1) * (n_cols + 1)
    ).reshape(
        n_rows + 1,
        n_cols + 1,
        order=order,
    )

    faces = np.stack(
        [
            vertex_indices[:-1, :-1],
            vertex_indices[1:, :-1],
            vertex_indices[1:, 1:],
            vertex_indices[:-1, 1:],
        ],
        axis=-1,
    )

    return faces.reshape(-1, 4)


def get_panel_dimensions(config_data, output_data):
    """
    Determine the number of panel rows and columns.
    """

    n_rows = get_scalar(
        output_data,
        "nprow",
        get_scalar(config_data, "nprow1"),
    )

    n_cols = get_scalar(
        output_data,
        "npcol",
        get_scalar(config_data, "npcol1"),
    )

    if n_rows is None or n_cols is None:

        raise ValueError(
            "Panel dimensions could not be determined."
        )

    return int(n_rows), int(n_cols)


def get_panel_rotations(config_data, output_data):
    """
    Generate candidate panel-to-inertia rotation matrices.

    Both matrix conventions are evaluated because the precise
    FLIGHTLAB storage convention must be verified geometrically.
    """

    rotations = [
        ("Identity", np.eye(3)),
    ]

    for data, name in [
        (output_data, "pfrt"),
        (config_data, "pfrt1"),
    ]:

        if name not in data:
            continue

        values = np.asarray(data[name]).ravel()

        if values.size != 9:
            continue

        rotation = values.reshape(3, 3)

        # Only accept approximately orthogonal matrices
        if not np.allclose(
            rotation @ rotation.T,
            np.eye(3),
            atol=1e-5,
        ):
            continue

        rotations.append(
            (name, rotation)
        )

        rotations.append(
            (f"{name}_transpose", rotation.T)
        )

    return rotations


def get_panel_translations(
    config_data,
    vertices,
    control_points,
):
    """
    Generate candidate panel coordinate translations.

    PFRL1 is tested as a possible translation, but its precise
    interpretation is not assumed without verification.
    """

    translations = [
        ("None", np.zeros(3)),
    ]

    if "pfrl1" in config_data:

        values = np.asarray(
            config_data["pfrl1"]
        ).ravel()

        if values.size == 3:

            translations.append(
                ("PFRL1", values)
            )

            translations.append(
                ("Negative_PFRL1", -values)
            )

    if ALLOW_INFERRED_TRANSLATION:

        translation = (
            np.mean(control_points, axis=0)
            - np.mean(vertices, axis=0)
        )

        translations.append(
            ("Inferred", translation)
        )

    return translations


def match_panel_geometry(
    vertices,
    control_points,
    n_rows,
    n_cols,
    config_data,
    output_data,
):
    """
    Determine panel connectivity and coordinate transformation.

    Candidate structured grid orderings and coordinate
    transformations are compared against the aerodynamic
    control points stored in pxaero.

    The matching also determines the correspondence between
    geometric panel cells and FLIGHTLAB panel output indices.
    """

    if len(control_points) != n_rows * n_cols:

        raise ValueError(
            "Unexpected number of aerodynamic control points."
        )

    tree = cKDTree(control_points)

    best = None

    for order in ("C", "F"):

        faces = create_quad_connectivity(
            n_rows,
            n_cols,
            order,
        )

        centroids = np.mean(
            vertices[faces],
            axis=1,
        )

        for rotation_name, rotation in get_panel_rotations(
            config_data,
            output_data,
        ):

            rotated_vertices = vertices @ rotation.T

            rotated_centroids = centroids @ rotation.T

            translations = get_panel_translations(
                config_data,
                rotated_centroids,
                control_points,
            )

            for translation_name, translation in translations:

                transformed_centroids = (
                    rotated_centroids + translation
                )

                distances, indices = tree.query(
                    transformed_centroids,
                    k=1,
                )

                rms_distance = np.sqrt(
                    np.mean(distances ** 2)
                )

                unique_fraction = (
                    len(np.unique(indices))
                    / len(indices)
                )

                # Penalize non-unique panel correspondences
                score = (
                    rms_distance
                    / max(unique_fraction, 1e-12)
                )

                # Prefer a bijective mapping over an ambiguous one
                rank = (
                    unique_fraction < 1.0,
                    score,
                )

                if best is None or rank < best["rank"]:

                    best = {
                        "rank": rank,
                        "vertices": (
                            rotated_vertices + translation
                        ),
                        "faces": faces,
                        "indices": indices,
                        "distances": distances,
                        "rms_distance": rms_distance,
                        "unique_fraction": unique_fraction,
                        "order": order,
                        "rotation": rotation_name,
                        "translation": translation_name,
                        "translation_vector": translation,
                    }

    # Estimate characteristic panel spacing
    if len(control_points) > 1:

        distances, _ = tree.query(
            control_points,
            k=2,
        )

        spacing = np.median(
            distances[:, 1]
        )

    else:

        spacing = 0.0

    relative_error = (
        best["rms_distance"]
        / max(spacing, 1e-12)
    )

    best["relative_error"] = relative_error

    print(
        f"    Panel grid ordering: {best['order']}"
    )

    print(
        f"    Panel rotation: {best['rotation']}"
    )

    print(
        f"    Panel translation: {best['translation']}"
    )

    print(
        f"    RMS matching error: "
        f"{best['rms_distance'] * FT_TO_M:.6e} m"
    )

    print(
        f"    Unique panel correspondence: "
        f"{best['unique_fraction']:.2%}"
    )

    print(
        f"    Relative matching error: "
        f"{relative_error:.4f}"
    )

    if (
        best["unique_fraction"] < 1.0
        or relative_error > PANEL_MATCH_TOLERANCE
    ):

        message = (
            "Panel geometry verification failed. "
            "Check PEDGE ordering, panel coordinate "
            "transformation and aerodynamic control points."
        )

        if STRICT_PANEL_VERIFICATION:
            raise ValueError(message)

        warnings.warn(message)

    return best


# ==============================================================
# Panel surface export
# ==============================================================

def create_panel_mesh(
    input_data,
    config_data,
    output_data,
):
    """
    Reconstruct the panel surface and assign aerodynamic data
    to the corresponding quadrilateral cells.
    """

    n_rows, n_cols = get_panel_dimensions(
        config_data,
        output_data,
    )

    n_panels = n_rows * n_cols

    vertices = get_vectors(
        input_data,
        "pedge",
    )

    control_points = get_vectors(
        output_data,
        "pxaero",
    )

    expected_vertices = (
        (n_rows + 1) * (n_cols + 1)
    )

    if len(vertices) != expected_vertices:

        raise ValueError(
            f"Expected {expected_vertices} panel vertices, "
            f"but found {len(vertices)}."
        )

    # Determine panel ordering and coordinate transformation
    geometry = match_panel_geometry(
        vertices,
        control_points,
        n_rows,
        n_cols,
        config_data,
        output_data,
    )

    # Convert panel vertices from feet to metres
    points = geometry["vertices"] * FT_TO_M

    faces = geometry["faces"]

    # VTK quadrilateral connectivity:
    # [4, vertex_1, vertex_2, vertex_3, vertex_4]
    vtk_faces = np.column_stack(
        [
            np.full(len(faces), 4),
            faces,
        ]
    ).ravel()

    mesh = pv.PolyData(
        points,
        vtk_faces,
    )

    # Retain original vertex coordinates
    if KEEP_ORIGINAL_DATA:

        mesh.point_data["FL_pedge"] = vertices

    # Retain panel identifiers and matching distances
    mesh.cell_data["PanelIndex"] = (
        geometry["indices"] + 1
    )

    mesh.cell_data["PanelMatchDistance"] = (
        geometry["distances"] * FT_TO_M
    )

    # Attach aerodynamic panel quantities
    attach_entity_data(
        mesh.cell_data,
        output_data,
        PANEL_VARIABLES,
        n_panels,
        indices=geometry["indices"],
        additional_pattern=r".*",
        excluded_names={
            "panelindex",
            "nprow",
            "npcol",
            "vref",
            "vfree",
            "pfrt",
        },
    )

    # Dimensionalize panel velocity using reference velocity
    vref = get_scalar(
        output_data,
        "vref",
    )

    if (
        vref is not None
        and "PanelVelocity_ND" in mesh.cell_data
    ):

        velocity = (
            mesh.cell_data["PanelVelocity_ND"]
            * vref
            * FT_TO_M
        )

        mesh.cell_data["PanelVelocity"] = velocity

        add_magnitude(
            mesh.cell_data,
            "PanelVelocity",
            velocity,
        )

    # Retain solver and configuration metadata
    add_field_data(mesh, output_data)
    add_field_data(mesh, config_data, prefix="CONFIG_")
    add_field_data(mesh, input_data, prefix="INPUT_")

    if vref is not None:

        mesh.field_data["ReferenceVelocity"] = (
            np.array([vref * FT_TO_M])
        )

    mesh.field_data["PanelMatchRMSError"] = np.array(
        [geometry["rms_distance"] * FT_TO_M]
    )

    mesh.field_data["PanelMatchUniqueFraction"] = np.array(
        [geometry["unique_fraction"]]
    )

    mesh.field_data["PanelTranslation"] = (
        geometry["translation_vector"] * FT_TO_M
    )

    mesh.field_data["PanelGridOrdering"] = np.array(
        [geometry["order"]]
    )

    mesh.field_data["PanelRotationMethod"] = np.array(
        [geometry["rotation"]]
    )

    mesh.field_data["PanelTranslationMethod"] = np.array(
        [geometry["translation"]]
    )

    return mesh


# ==============================================================
# Panel control point export
# ==============================================================

def create_panel_control_point_mesh(output_data):
    """
    Export aerodynamic control points independently of the
    reconstructed panel surface.

    This provides a direct representation of the original
    panel solver output in the inertia coordinate frame.
    """

    points = get_vectors(
        output_data,
        "pxaero",
    )

    n_panels = len(points)

    mesh = pv.PolyData(
        points * FT_TO_M
    )

    mesh.point_data["PanelIndex"] = (
        np.arange(n_panels) + 1
    )

    attach_entity_data(
        mesh.point_data,
        output_data,
        PANEL_VARIABLES,
        n_panels,
        additional_pattern=r".*",
        excluded_names={
            "panelindex",
            "nprow",
            "npcol",
            "vref",
            "vfree",
            "pfrt",
        },
    )

    vref = get_scalar(
        output_data,
        "vref",
    )

    if (
        vref is not None
        and "PanelVelocity_ND" in mesh.point_data
    ):

        velocity = (
            mesh.point_data["PanelVelocity_ND"]
            * vref
            * FT_TO_M
        )

        mesh.point_data["PanelVelocity"] = velocity

        add_magnitude(
            mesh.point_data,
            "PanelVelocity",
            velocity,
        )

    add_field_data(mesh, output_data)

    return mesh


# ==============================================================
# ParaView file export
# ==============================================================

def save_mesh(
    mesh,
    output_dir,
    dataset_name,
    step,
    simulation_time,
):
    """
    Save a VTK PolyData file for an individual simulation step.
    """

    dataset_dir = output_dir / dataset_name

    dataset_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = (
        dataset_dir
        / f"{dataset_name}-step-{step:08d}.vtp"
    )

    mesh.field_data["SimulationStep"] = np.array(
        [step]
    )

    mesh.field_data["CollectionTime"] = np.array(
        [simulation_time]
    )

    mesh.save(
        output_file,
        binary=BINARY_OUTPUT,
    )

    return output_file


def write_pvd(output_file, entries):
    """
    Generate a ParaView PVD collection for a time series.

    Each entry contains:
        (simulation_time, VTP file path)
    """

    root = ET.Element(
        "VTKFile",
        type="Collection",
        version="0.1",
        byte_order="LittleEndian",
    )

    collection = ET.SubElement(
        root,
        "Collection",
    )

    for time, file_path in sorted(
        entries,
        key=lambda entry: entry[0],
    ):

        relative_path = file_path.relative_to(
            output_file.parent
        ).as_posix()

        ET.SubElement(
            collection,
            "DataSet",
            timestep=f"{time:.12g}",
            group="",
            part="0",
            file=relative_path,
        )

    tree = ET.ElementTree(root)

    ET.indent(tree, space="    ")

    tree.write(
        output_file,
        encoding="utf-8",
        xml_declaration=True,
    )


# ==============================================================
# Simulation case processing
# ==============================================================

def process_case(case_dir):
    """
    Convert all selected wake and panel files for one case.
    """

    print("\n" + "=" * 80)
    print(f"CASE: {case_dir.name}")
    print("=" * 80)

    wake_dir = case_dir / "wake"

    output_dir = case_dir / OUTPUT_FOLDER

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Static panel input files
    panel_input_file = (
        case_dir / "panel3dinput1.tab"
    )

    panel_config_file = (
        case_dir / "panelsysconfig.tab"
    )

    # Read static panel geometry and configuration
    input_data = {}
    config_data = {}

    if panel_input_file.exists():

        input_data = read_tab_file(
            panel_input_file
        )

    else:

        warnings.warn(
            f"Missing panel input: {panel_input_file}"
        )

    if panel_config_file.exists():

        config_data = read_tab_file(
            panel_config_file
        )

    else:

        warnings.warn(
            f"Missing panel configuration: {panel_config_file}"
        )

    # Find time-dependent simulation outputs
    wake_files = find_step_files(
        wake_dir,
        "vpmcheckpoint-step-*.tab",
    )

    panel_files = find_step_files(
        wake_dir,
        "panel3doutput1-step-*.tab",
    )

    print(f"Wake snapshots: {len(wake_files)}")
    print(f"Panel snapshots: {len(panel_files)}")

    collections = {
        "particles": [],
        "source_particles": [],
        "panels": [],
        "panel_control_points": [],
    }

    # ----------------------------------------------------------
    # Vortex particle snapshots
    # ----------------------------------------------------------

    if EXPORT_PARTICLES or EXPORT_SOURCE_PARTICLES:

        for i, file_path in enumerate(wake_files, start=1):

            step = extract_step(file_path)

            simulation_time = get_simulation_time(
                step,
                case_dir.name,
            )

            print(
                f"\nWake snapshot {i}/{len(wake_files)} "
                f"| Step {step}"
            )

            try:

                data = read_tab_file(file_path)

            except Exception as error:

                warnings.warn(
                    f"Failed to read {file_path.name}: {error}"
                )

                continue

            # Export existing vortex particles
            if EXPORT_PARTICLES:

                try:

                    mesh = create_particle_mesh(
                        data,
                        source_particles=False,
                    )

                    if mesh is not None:

                        output_file = save_mesh(
                            mesh,
                            output_dir,
                            "particles",
                            step,
                            simulation_time,
                        )

                        collections["particles"].append(
                            (simulation_time, output_file)
                        )

                        print(
                            f"    Vortex particles: "
                            f"{mesh.n_points:,}"
                        )

                except Exception as error:

                    warnings.warn(
                        f"Particle export failed at step "
                        f"{step}: {error}"
                    )

            # Export newly generated source particles
            if EXPORT_SOURCE_PARTICLES:

                try:

                    mesh = create_particle_mesh(
                        data,
                        source_particles=True,
                    )

                    if mesh is not None:

                        output_file = save_mesh(
                            mesh,
                            output_dir,
                            "source_particles",
                            step,
                            simulation_time,
                        )

                        collections["source_particles"].append(
                            (simulation_time, output_file)
                        )

                        print(
                            f"    Source particles: "
                            f"{mesh.n_points:,}"
                        )

                except Exception as error:

                    warnings.warn(
                        f"Source particle export failed at "
                        f"step {step}: {error}"
                    )

    # ----------------------------------------------------------
    # Panel snapshots
    # ----------------------------------------------------------

    if EXPORT_PANELS or EXPORT_PANEL_CONTROL_POINTS:

        for i, file_path in enumerate(panel_files, start=1):

            step = extract_step(file_path)

            simulation_time = get_simulation_time(
                step,
                case_dir.name,
            )

            print(
                f"\nPanel snapshot {i}/{len(panel_files)} "
                f"| Step {step}"
            )

            try:

                output_data = read_tab_file(
                    file_path
                )

            except Exception as error:

                warnings.warn(
                    f"Failed to read {file_path.name}: {error}"
                )

                continue

            # Export structured panel surface
            if EXPORT_PANELS and input_data:

                try:

                    mesh = create_panel_mesh(
                        input_data,
                        config_data,
                        output_data,
                    )

                    output_file = save_mesh(
                        mesh,
                        output_dir,
                        "panels",
                        step,
                        simulation_time,
                    )

                    collections["panels"].append(
                        (simulation_time, output_file)
                    )

                    print(
                        f"    Panel cells: {mesh.n_cells:,}"
                    )

                except Exception as error:

                    warnings.warn(
                        f"Panel surface export failed at "
                        f"step {step}: {error}"
                    )

            # Export aerodynamic control points independently
            if EXPORT_PANEL_CONTROL_POINTS:

                try:

                    mesh = create_panel_control_point_mesh(
                        output_data
                    )

                    output_file = save_mesh(
                        mesh,
                        output_dir,
                        "panel_control_points",
                        step,
                        simulation_time,
                    )

                    collections["panel_control_points"].append(
                        (simulation_time, output_file)
                    )

                    print(
                        f"    Panel control points: "
                        f"{mesh.n_points:,}"
                    )

                except Exception as error:

                    warnings.warn(
                        f"Panel control point export failed "
                        f"at step {step}: {error}"
                    )

    # ----------------------------------------------------------
    # Generate ParaView time collections
    # ----------------------------------------------------------

    print("\nGenerating ParaView collections...")

    for dataset_name, entries in collections.items():

        if not entries:
            continue

        pvd_file = (
            output_dir / f"{dataset_name}.pvd"
        )

        write_pvd(
            pvd_file,
            entries,
        )

        print(
            f"    {pvd_file.name}: "
            f"{len(entries)} snapshots"
        )

    print(f"\nOutput directory: {output_dir}")


# ==============================================================
# Main
# ==============================================================

def main():

    print("=" * 80)
    print("FLIGHTLAB TO PARAVIEW CONVERSION")
    print("=" * 80)

    print(f"FLIGHTLAB directory: {FLIGHTLAB_DIR}")

    if TIME_STEP is None:

        print(
            "Default PVD time coordinate: "
            "simulation step number"
        )

    for case_name in CASE_FOLDERS:

        case_dir = FLIGHTLAB_DIR / case_name

        if not case_dir.exists():

            warnings.warn(
                f"Simulation case not found: {case_dir}"
            )

            continue

        process_case(case_dir)

    print("\n" + "=" * 80)
    print("CONVERSION COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    main()
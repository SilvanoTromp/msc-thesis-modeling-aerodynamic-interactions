"""
Plot propeller thrust and torque validation data.

The script:
    1. Imports the APC performance data readers and BEM analysis functions
       from Compare APC_BEM.py.
    2. Defines static operating conditions for both propellers.
    3. Reads APC reference performance data.
    4. Runs BEM analysis at each operating point.
    5. Searches the LOPNOR_BEMT results directory for matching cases.
    6. Extracts thrust and torque from the LOPNOR_BEMTcpu.log files.
    7. Generates separate validation figures for both propellers.
    8. Saves the figures to the validation_plots directory.

Propellers:
    APC 12x5.5MR: Hover rotor
    APC 15x10E:   Pusher propeller

Operating conditions:
    V = 0 m/s
    Alpha = 0 deg
    RPM = 3000, 4000, 5000, 6000

All forces are in N and torques in N m.
"""

from pathlib import Path
import importlib.util
import re
import warnings

import matplotlib.pyplot as plt
import numpy as np


# =============================================================================
# Paths
# =============================================================================

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

COMPARISON_SCRIPT = SCRIPT_DIR / "compare_apc_bem.py"

LOPNOR_BEMT_DIR = PROJECT_ROOT / "results" / "LOPNOR_BEMT"

OUTPUT_DIRECTORY = SCRIPT_DIR / "validation_plots"
OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)


# =============================================================================
# Plot settings
# =============================================================================

FIGURE_FORMAT = "png"
FIGURE_DPI = 300
SHOW_FIGURES = False

LINE_WIDTH = 1.5
MARKER_SIZE = 5

# =============================================================================
# Operating conditions
# =============================================================================

RPM_VALUES = np.array([3000, 4000, 5000, 6000])

VELOCITY = 0.0
ALPHA = 0.0

PROPELLERS = [
    {
        "name": "apc_12x55MR",
        "apc_perf_filename": "PER3_12x55MR.dat",
        "lopnor_name": "APC_12x55MR",
        "output_filename": "validation_APC_12x55MR",
    },
    {
        "name": "apc_15x10E",
        "apc_perf_filename": "PER3_15x10E.dat",
        "lopnor_name": "APC_15x10E",
        "output_filename": "validation_APC_15x10E",
    },
]

# =============================================================================
# Import APC-BEM comparison script
# =============================================================================

def import_comparison_script():
    """
    Import the existing APC-BEM comparison script without executing
    its interactive main function.
    """

    if not COMPARISON_SCRIPT.is_file():
        raise FileNotFoundError(
            f"Comparison script not found: {COMPARISON_SCRIPT}"
        )

    spec = importlib.util.spec_from_file_location(
        "compare_apc_bem",
        COMPARISON_SCRIPT,
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


comparison = import_comparison_script()


# =============================================================================
# Line formatting
# =============================================================================

line_styles = {
    "APC Performance Data": {
        "linestyle": "-",
        "marker": "o",
        "markerfacecolor": "black",
    },
    "BEMT": {
        "linestyle": "--",
        "marker": "s",
        "markerfacecolor": "white",
    },
    "LOPNOR_BEMT": {
        "linestyle": ":",
        "marker": "^",
        "markerfacecolor": "white",
    },
}

# =============================================================================
# LOPNOR_BEMT results
# =============================================================================

# Floating-point pattern supporting decimal and scientific notation
FLOAT_PATTERN = (
    r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
    r"(?:[eEdD][+-]?\d+)?"
)

# LOPNOR_BEMT simulation folder naming convention
FOLDER_PATTERN = re.compile(
    rf"^(?P<prop>.+)"
    rf"_RPM-(?P<rpm>{FLOAT_PATTERN})"
    rf"_V-(?P<velocity>{FLOAT_PATTERN})"
    rf"_alpha-(?P<alpha>{FLOAT_PATTERN})$",
    re.IGNORECASE,
)

# Thrust and torque output in the LOPNOR_BEMT log file
LOAD_PATTERN = re.compile(
    rf"Thrust\s*\[N\]\s*=\s*(?P<thrust>{FLOAT_PATTERN})"
    rf"\s*,?\s*"
    rf"Torque\s*\[N\.m\]\s*=\s*(?P<torque>{FLOAT_PATTERN})",
    re.IGNORECASE,
)


def parse_float(value):
    """
    Convert a numerical string to float, including Fortran notation.
    """

    return float(value.replace("D", "E").replace("d", "e"))


def find_lopnor_case(prop, rpm, velocity, alpha):
    """
    Find the LOPNOR_BEMT simulation directory corresponding to
    the requested operating conditions.

    Numerical values are compared rather than folder name strings,
    allowing different decimal formatting.
    """

    if not LOPNOR_BEMT_DIR.is_dir():
        warnings.warn(
            f"LOPNOR_BEMT directory not found: {LOPNOR_BEMT_DIR}"
        )
        return None

    matching_cases = []

    for folder in LOPNOR_BEMT_DIR.iterdir():

        if not folder.is_dir():
            continue

        match = FOLDER_PATTERN.fullmatch(folder.name)

        if match is None:
            continue

        case_prop = match.group("prop")
        case_rpm = parse_float(match.group("rpm"))
        case_velocity = parse_float(match.group("velocity"))
        case_alpha = parse_float(match.group("alpha"))

        if (
            case_prop.lower() == prop.lower()
            and np.isclose(case_rpm, rpm, rtol=0, atol=1e-6)
            and np.isclose(case_velocity, velocity, rtol=0, atol=1e-6)
            and np.isclose(case_alpha, alpha, rtol=0, atol=1e-6)
        ):
            matching_cases.append(folder)

    if not matching_cases:
        warnings.warn(
            f"Missing LOPNOR_BEMT case: {prop}, "
            f"RPM={rpm}, V={velocity}, alpha={alpha}"
        )
        return None

    if len(matching_cases) > 1:
        warnings.warn(
            f"Multiple matching LOPNOR_BEMT cases found: "
            f"{matching_cases}. Returning NaN."
        )
        return None

    return matching_cases[0]


def read_lopnor_loads(prop, rpm, velocity, alpha):
    """
    Read thrust and torque from the corresponding LOPNOR_BEMT log.

    Expected log format:
        Thrust [N] = 16.796158, Torque [N.m] = 0.373888,

    If multiple matching lines are present, the final occurrence
    is used.

    Returns
    -------
    thrust : float
        Propeller thrust [N].

    torque : float
        Propeller torque [N m].
    """

    case_directory = find_lopnor_case(
        prop,
        rpm,
        velocity,
        alpha,
    )

    if case_directory is None:
        return np.nan, np.nan

    log_file = case_directory / "LOPNOR_BEMTcpu.log"

    if not log_file.is_file():
        warnings.warn(f"Missing LOPNOR_BEMT log file: {log_file}")
        return np.nan, np.nan

    content = log_file.read_text(
        encoding="utf-8",
        errors="replace",
    )

    matches = list(LOAD_PATTERN.finditer(content))

    if not matches:
        warnings.warn(
            f"No thrust and torque results found in: {log_file}"
        )
        return np.nan, np.nan

    match = matches[-1]

    thrust = parse_float(match.group("thrust"))
    torque = parse_float(match.group("torque"))

    return thrust, torque

# =============================================================================
# Collect validation data
# =============================================================================

def collect_validation_data(
    prop,
    apc_perf_filename,
    lopnor_prop,
    rpm_values,
    velocity,
    alpha,
):
    """
    Collect APC, BEMT, and LOPNOR_BEMT thrust and torque results
    for the specified propeller and operating conditions.
    """

    thrust_data = {
        "APC Performance Data": [],
        "BEMT": [],
        "LOPNOR_BEMT": [],
    }

    torque_data = {
        "APC Performance Data": [],
        "BEMT": [],
        "LOPNOR_BEMT": [],
    }

    # Define APC performance file and processed propeller directory
    apc_file = comparison.APC_PERF_DIRECTORY / apc_perf_filename
    prop_directory = comparison.PROP_DIRECTORY / prop

    # Check whether the required input data exist
    if not apc_file.is_file():
        raise FileNotFoundError(
            f"APC performance file not found: {apc_file}"
        )

    if not prop_directory.is_dir():
        raise FileNotFoundError(
            f"Processed propeller directory not found: {prop_directory}"
        )

    # Load APC performance data
    apc_data = comparison.parse_APC_perf_file(apc_file)

    print("\n" + "=" * 80)
    print(f"VALIDATION | {prop}")
    print(f"Velocity: {velocity} m/s | Alpha: {alpha} deg")
    print(f"APC performance file: {apc_file}")
    print(f"Processed propeller directory: {prop_directory}")
    print("=" * 80)

    for rpm in rpm_values:

        # -----------------------------------------------------------------
        # APC reference performance data
        # -----------------------------------------------------------------

        (
            selected_rpm,
            selected_v_mph,
            selected_v_ms,
            operating_point,
        ) = comparison.find_closest_operating_point(
            apc_data,
            requested_RPM=rpm,
            requested_V_ms=velocity,
        )

        if operating_point is None:
            raise RuntimeError(
                f"No APC operating point found for {prop}, RPM={rpm}"
            )

        # Ensure identical operating conditions for all methods
        if (
            selected_rpm != rpm
            or not np.isclose(
                selected_v_ms,
                velocity,
                rtol=0,
                atol=1e-6,
            )
        ):
            raise ValueError(
                f"Exact APC operating point unavailable for {prop}.\n"
                f"Requested: RPM={rpm}, V={velocity:.3f} m/s\n"
                f"Selected: RPM={selected_rpm}, "
                f"V={selected_v_ms:.3f} m/s"
            )

        apc_thrust = operating_point["Thrust_N"]
        apc_torque = operating_point["Torque_Nm"]

        # -----------------------------------------------------------------
        # BEM analysis
        # -----------------------------------------------------------------

        # Remove the APC prefix for the BEM analysis
        bem_prop = prop.removeprefix("apc_")

        (
            J,
            Pe,
            Ct,
            Cp,
            P,
            Q,
            T,
            M_tip,
            Re75,
            FoM,
        ) = comparison.BEM_analysis(
            bem_prop,
            selected_v_mph,
            selected_rpm,
        )

        bem_thrust = T
        bem_torque = Q

        # -----------------------------------------------------------------
        # LOPNOR_BEMT results
        # -----------------------------------------------------------------

        lopnor_thrust, lopnor_torque = read_lopnor_loads(
            lopnor_prop,
            rpm,
            velocity,
            alpha,
        )

        # -----------------------------------------------------------------
        # Store results
        # -----------------------------------------------------------------

        thrust_data["APC Performance Data"].append(apc_thrust)
        thrust_data["BEMT"].append(bem_thrust)
        thrust_data["LOPNOR_BEMT"].append(lopnor_thrust)

        torque_data["APC Performance Data"].append(apc_torque)
        torque_data["BEMT"].append(bem_torque)
        torque_data["LOPNOR_BEMT"].append(lopnor_torque)

        # -----------------------------------------------------------------
        # Print comparison
        # -----------------------------------------------------------------

        print(f"\nRPM = {rpm}")

        print(
            f"{'Method':<25}"
            f"{'Thrust [N]':>15}"
            f"{'Torque [Nm]':>15}"
        )

        print("-" * 55)

        for label in thrust_data:
            print(
                f"{label:<25}"
                f"{thrust_data[label][-1]:>15.4f}"
                f"{torque_data[label][-1]:>15.4f}"
            )

    # Convert collected results to NumPy arrays
    thrust_data = {
        label: np.asarray(values, dtype=float)
        for label, values in thrust_data.items()
    }

    torque_data = {
        label: np.asarray(values, dtype=float)
        for label, values in torque_data.items()
    }

    return thrust_data, torque_data

# =============================================================================
# Plotting function
# =============================================================================

def plot_validation(
    rpm,
    thrust_data,
    torque_data,
    output_filename,
):
    """
    Create a side-by-side thrust and torque validation figure.
    """

    fig, axes = plt.subplots(
        nrows=1,
        ncols=2,
        figsize=(9, 4),
    )

    ax_thrust, ax_torque = axes

    # ---------------------------------------------------------------------
    # Thrust and torque
    # ---------------------------------------------------------------------

    for ax, data, ylabel in [
        (ax_thrust, thrust_data, "Thrust [N]"),
        (ax_torque, torque_data, r"Torque [N$\cdot$m]"),
    ]:

        for label, values in data.items():

            style = line_styles[label]

            ax.plot(
                rpm,
                values,
                color="black",
                linestyle=style["linestyle"],
                linewidth=LINE_WIDTH,
                marker=style["marker"],
                markersize=MARKER_SIZE,
                markerfacecolor=style["markerfacecolor"],
                markeredgecolor="black",
                label=label,
            )

        ax.set_xlabel("Rotational speed [RPM]")
        ax.set_ylabel(ylabel)

        ax.set_xticks(rpm)

        ax.grid(
            True,
            linestyle=":",
            linewidth=0.6,
            alpha=0.7,
        )

        ax.tick_params(
            direction="in",
            top=True,
            right=True,
        )

    # ---------------------------------------------------------------------
    # Shared legend
    # ---------------------------------------------------------------------

    handles, labels = ax_thrust.get_legend_handles_labels()

    fig.legend(
        handles,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, 0),
        ncol=3,
        frameon=False,
    )

    fig.subplots_adjust(
        left=0.09,
        right=0.98,
        top=0.97,
        bottom=0.22,
        wspace=0.25,
    )

    # ---------------------------------------------------------------------
    # Save figure
    # ---------------------------------------------------------------------

    output_path = (
        OUTPUT_DIRECTORY / f"{output_filename}.{FIGURE_FORMAT}"
    )

    fig.savefig(
        output_path,
        dpi=FIGURE_DPI,
        bbox_inches="tight",
    )

    print(f"\nSaved figure to: {output_path}")

    return fig


# =============================================================================
# Main
# =============================================================================

def main():
    """
    Generate validation figures for both propellers under static
    operating conditions.
    """

    for propeller in PROPELLERS:

        thrust_data, torque_data = collect_validation_data(
            prop=propeller["name"],
            apc_perf_filename=propeller["apc_perf_filename"],
            lopnor_prop=propeller["lopnor_name"],
            rpm_values=RPM_VALUES,
            velocity=VELOCITY,
            alpha=ALPHA,
        )

        plot_validation(
            rpm=RPM_VALUES,
            thrust_data=thrust_data,
            torque_data=torque_data,
            output_filename=propeller["output_filename"],
        )

    if SHOW_FIGURES:
        plt.show()
    else:
        plt.close("all")


if __name__ == "__main__":
    main()
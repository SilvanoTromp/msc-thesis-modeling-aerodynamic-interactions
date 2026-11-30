
"""
Compare FLIGHTLAB and VPMchi wing Fz loads with reference airframe loads.

The script:
1. Searches all VPMchi simulation folders in results/VPMx.
2. Searches all FLIGHTLAB simulation folders in results/FLIGHTLAB.
3. Extracts wing Fz histories from both numerical methods.
4. Calculates mean VPMchi loads over the last N_LAST samples.
5. Calculates mean FLIGHTLAB loads over the sampling phase.
6. Matches RPM-sweep and reference airframe operating conditions.
7. Compares wing Fz with and without active rotors.
8. Generates one figure with three horizontally arranged subplots.
9. Displays reference airframe loads as dashed horizontal lines.
10. Saves the figure to plots/wing_interaction_loads.

All forces are in N.
"""

from pathlib import Path
import re
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ==============================================================
# Settings
# ==============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

VPM_DIR = PROJECT_ROOT / "results" / "VPMx"

FLIGHTLAB_DIR = PROJECT_ROOT / "results" / "FLIGHTLAB"

OUTPUT_DIR = PROJECT_ROOT / "plots"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Number of final VPMchi samples used for averaging
N_LAST = 2000

# FLIGHTLAB wing component index (zero-based)
FL_WING_INDEX = 3

# Number of components stored in FLIGHTLAB
FL_N_COMPONENTS = 7

# Figure settings
FIGURE_SIZE = (15, 5.5)
FIGURE_DPI = 220

# ==============================================================
# Load definitions and sign conventions
# ==============================================================

FL_VARIABLE = "FZ"

# VPMchi wing Fz component
CSV_COLS = [
    "wing_Fz_N",
]

LOAD_LABEL = r"$F_{z,\mathrm{wing}}$ [N]"

FLIGHTLAB_SIGN = 1

VPMX_SIGN = -1

# ==============================================================
# Matching settings
# ==============================================================

MATCH_ATOL_V = 0.11
MATCH_ATOL_ALPHA = 0.11
MATCH_ATOL_RPM = 1.1

# Missing results are represented by NaN
MISSING_VALUE = np.nan

# ==============================================================
# Simulation folder naming convention
# ==============================================================

PATTERN = re.compile(
    r"^V-(?P<v>-?\d+(?:\.\d+)?)"
    r"_alpha-(?P<a>-?\d+(?:\.\d+)?)"
    r"_RPMs-(?P<r1>\d+)-(?P<r4>\d+)-(?P<r5>\d+)$"
)

# ==============================================================
# Operating conditions: RPM sweeps
# ==============================================================

RPM_SWEEPS = [
    dict(
        name="Transition 1",
        v=5.1,
        alpha=1.7,
        rpms=[(r, 6169, 2189) for r in (3000, 4000, 5000, 6000)],
        xrotor="r1",
    ),
    dict(
        name="Transition 2",
        v=10.3,
        alpha=3.3,
        rpms=[(r, 5754, 3705) for r in (3000, 4000, 5000, 6000)],
        xrotor="r1",
    ),
    dict(
        name="Cruise",
        v=16.5,
        alpha=5.3,
        rpms=[(0, 0, r) for r in (5500, 6000, 6500, 7000)],
        xrotor="r5",
    ),
]

# Reference airframe: all rotors inactive
REFERENCE_RPMS = (0, 0, 0)

# ==============================================================
# Plot styles
# ==============================================================

STYLES = {
    "flightlab": dict(
        label="FLIGHTLAB",
        color="tab:blue",
        marker="^",
        linestyle="-",
        linewidth=1.8,
        markersize=7,
        markerfacecolor="white",
    ),
    "vpmx": dict(
        label="VPMχ",
        color="tab:orange",
        marker="o",
        linestyle="-",
        linewidth=1.8,
        markersize=7,
        markerfacecolor="white",
    ),
}

REFERENCE_STYLES = {
    "flightlab": dict(
        label="FLIGHTLAB (rotors inactive)",
        color="tab:blue",
        linestyle="--",
        linewidth=1.8,
    ),
    "vpmx": dict(
        label="VPMχ (rotors inactive)",
        color="tab:orange",
        linestyle="--",
        linewidth=1.8,
    ),
}

# ==============================================================
# Extract operating conditions from case folder names
# ==============================================================

def case_fields(folder):
    """Extract velocity, angle of attack, and rotor RPMs."""

    match = PATTERN.fullmatch(folder.name)

    if match is None:
        return None

    values = match.groupdict()

    return dict(
        case=folder.name,
        v=float(values["v"]),
        alpha=float(values["a"]),
        r1=int(values["r1"]),
        r4=int(values["r4"]),
        r5=int(values["r5"]),
    )


# ==============================================================
# Read and average VPMchi airframe loads
# ==============================================================

def read_simulations():
    """
    Read VPMchi wing Fz histories and average the final N_LAST samples.
    """

    rows = []

    if not VPM_DIR.is_dir():
        warnings.warn(f"VPMchi directory missing: {VPM_DIR}")
        return pd.DataFrame(rows)

    for folder in sorted(VPM_DIR.iterdir()):

        if not folder.is_dir():
            continue

        fields = case_fields(folder)

        if fields is None:
            continue

        # ------------------------------------------------------
        # Locate loading history file
        # ------------------------------------------------------

        csv_file = (
            folder
            / "out_cuda_run"
            / f"{folder.name}_loading_history.csv"
        )

        if not csv_file.is_file():
            warnings.warn(f"Missing VPMchi CSV: {csv_file}")
            continue

        try:

            # --------------------------------------------------
            # Read wing and body Fz histories
            # --------------------------------------------------

            data = pd.read_csv(
                csv_file,
                usecols=CSV_COLS,
            )

            last = (
                data[CSV_COLS]
                .apply(pd.to_numeric, errors="coerce")
                .tail(N_LAST)
            )

            if len(last) < N_LAST:
                warnings.warn(
                    f"{folder.name}: only {len(last)} VPMchi samples"
                )

            if last.isna().any().any():
                warnings.warn(
                    f"{folder.name}: NaNs in final VPMchi samples"
                )

            # --------------------------------------------------
            # Calculate mean wing Fz
            # --------------------------------------------------

            # Extract wing Fz history
            sample_history = last["wing_Fz_N"]

            # Calculate sampling-phase mean wing Fz
            mean_fz = sample_history.mean() * VPMX_SIGN

            # Store simulation results
            rows.append(
                dict(
                    **fields,
                    n_samples=len(last),
                    Fz=mean_fz,
                )
            )

        except Exception as error:
            warnings.warn(
                f"Could not process {csv_file}: {error}"
            )

    print(f"VPMchi: {len(rows)} cases")

    return pd.DataFrame(rows)


# ==============================================================
# FLIGHTLAB TAB reader
# ==============================================================

def read_tab_file(file_path):
    """
    Read numerical blocks from a FLIGHTLAB .tab file.
    """

    data = {}
    current_variable = None
    current_values = []

    with open(file_path, "r") as file:

        for line in file:

            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if line.startswith("!B"):

                if current_variable is not None:
                    data[current_variable] = np.asarray(
                        current_values,
                        dtype=float,
                    )

                parts = line.split()

                if len(parts) < 2:
                    raise ValueError(
                        f"Invalid !B header: {line}"
                    )

                current_variable = parts[1].upper()
                current_values = []
                continue

            # Ignore other FLIGHTLAB metadata lines
            if line.startswith("!"):
                continue

            if current_variable is not None:
                current_values.extend(
                    float(value.replace("D", "E").replace("d", "e"))
                    for value in line.split()
                )

    if current_variable is not None:
        data[current_variable] = np.asarray(
            current_values,
            dtype=float,
        )

    return data


def read_scalar(data, name):
    """Extract a scalar parameter from the TAB data."""

    if name not in data:
        raise KeyError(f"Missing FLIGHTLAB variable: {name}")

    values = data[name]

    if values.size != 1:
        raise ValueError(
            f"Expected scalar '{name}', got {values.size} values."
        )

    return float(values[0])


# ==============================================================
# Calculate FLIGHTLAB sampling-phase mean airframe Fz
# ==============================================================

def flightlab_wing_mean(file_path):
    """
    Calculate the mean wing Fz over the sampling phase.
    """

    data = read_tab_file(file_path)

    # ----------------------------------------------------------
    # Simulation information
    # ----------------------------------------------------------

    dt = read_scalar(data, "TS")

    if dt <= 0:
        raise ValueError(f"Invalid time step: {dt}")

    tinit = read_scalar(data, "TINIT")
    tconv = read_scalar(data, "TCONV")
    tsample = read_scalar(data, "TSAMPLE")

    # Reconstruct step counts using FLIGHTLAB's ceil()
    nsteps_init = int(np.ceil(tinit / dt))
    nsteps_conv = int(np.ceil(tconv / dt))
    nsteps_sample = int(np.ceil(tsample / dt))

    nsteps_total = (
        nsteps_init + nsteps_conv + nsteps_sample
    )

    if nsteps_sample <= 0:
        raise ValueError("Sampling interval contains no steps.")

    # Sampling indices
    sample_start = nsteps_init + nsteps_conv

    # ----------------------------------------------------------
    # Extract airframe Fz histories
    # ----------------------------------------------------------

    values = data[FL_VARIABLE]

    expected_size = FL_N_COMPONENTS * nsteps_total

    if values.size != expected_size:
        raise ValueError(
            f"{FL_VARIABLE}: expected {expected_size} values, "
            f"found {values.size}."
        )

    # FLIGHTLAB stores component histories as blocks
    histories = values.reshape(
        FL_N_COMPONENTS,
        nsteps_total,
    )

    # Extract wing Fz history during sampling
    sample_history = histories[
        FL_WING_INDEX,
        sample_start:nsteps_total,
    ]

    # Calculate sampling-phase mean wing Fz
    mean_fz = np.mean(sample_history)

    return mean_fz, nsteps_sample


# ==============================================================
# Read FLIGHTLAB simulation results
# ==============================================================

def read_flightlab():
    """
    Read wing Fz from all FLIGHTLAB simulation cases.
    """

    rows = []

    if not FLIGHTLAB_DIR.is_dir():
        warnings.warn(
            f"FLIGHTLAB directory missing: {FLIGHTLAB_DIR}"
        )
        return pd.DataFrame(rows)

    for folder in sorted(FLIGHTLAB_DIR.iterdir()):

        if not folder.is_dir():
            continue

        fields = case_fields(folder)

        if fields is None:
            continue

        # ------------------------------------------------------
        # Locate loads file
        # ------------------------------------------------------

        loads_file = folder / "loads.tab"

        if not loads_file.is_file():
            warnings.warn(
                f"Missing FLIGHTLAB loads.tab: {loads_file}"
            )
            continue

        try:

            # Calculate sampling-phase mean wing Fz
            mean_fz, nsteps_sample = flightlab_wing_mean(
                loads_file
            )

            mean_fz *= FLIGHTLAB_SIGN

            rows.append(
                dict(
                    **fields,
                    n_samples=nsteps_sample,
                    Fz=mean_fz,
                )
            )

        except Exception as error:
            warnings.warn(
                f"Could not process {loads_file}: {error}"
            )

    print(f"FLIGHTLAB: {len(rows)} cases")

    return pd.DataFrame(rows)


# ==============================================================
# Match operating conditions to simulation data
# ==============================================================

def lookup(data, v, alpha, rpms):
    """
    Find mean wing Fz for a specified operating condition.
    """

    if data.empty:
        return MISSING_VALUE

    # Match velocity and angle of attack
    mask = (
        np.isclose(
            data["v"], v,
            atol=MATCH_ATOL_V,
            rtol=0,
        )
        & np.isclose(
            data["alpha"], alpha,
            atol=MATCH_ATOL_ALPHA,
            rtol=0,
        )
    )

    # Match rotor RPMs
    for column, rpm in zip(
        ("r1", "r4", "r5"), rpms
    ):
        mask &= np.isclose(
            data[column], rpm,
            atol=MATCH_ATOL_RPM,
            rtol=0,
        )

    matches = data.loc[mask]

    if matches.empty:
        return MISSING_VALUE

    if len(matches) > 1:
        warnings.warn(
            f"Multiple matches for V={v}, "
            f"alpha={alpha}, RPMs={rpms}; averaging."
        )

    return float(matches["Fz"].mean())


# ==============================================================
# Build RPM-sweep and reference airframe datasets
# ==============================================================

def collect_series(sources):
    """
    Collect wing Fz for the RPM sweeps and corresponding
    reference airframe cases.
    """

    series = []

    for spec in RPM_SWEEPS:

        # Horizontal axis: selected rotor RPM
        x = [
            dict(zip(("r1", "r4", "r5"), rpm))[spec["xrotor"]]
            for rpm in spec["rpms"]
        ]

        # Wing loads with active rotors
        values = {
            key: np.asarray(
                [
                    lookup(
                        data,
                        spec["v"],
                        spec["alpha"],
                        rpm,
                    )
                    for rpm in spec["rpms"]
                ]
            )
            for key, data in sources.items()
        }

        # Reference airframe wing loads
        reference = {
            key: lookup(
                data,
                spec["v"],
                spec["alpha"],
                REFERENCE_RPMS,
            )
            for key, data in sources.items()
        }

        series.append(
            dict(
                name=spec["name"],
                x=np.asarray(x),
                xlabel=f"RPM ({spec['xrotor'].upper()})",
                values=values,
                reference=reference,
                v=spec["v"],
                alpha=spec["alpha"],
                rpms=spec["rpms"],
                xrotor=spec["xrotor"],
            )
        )

    return series


# ==============================================================
# Plot wing Fz for all three flight phases
# ==============================================================

def plot_comparison(series):
    """
    Plot wing Fz with and without active rotors for
    Transition 1, Transition 2, and Cruise.
    """

    # ----------------------------------------------------------
    # Create figure
    # ----------------------------------------------------------

    fig, axes = plt.subplots(
        1, 3,
        figsize=FIGURE_SIZE,
        sharey=False,
        constrained_layout=True,
    )

    # ----------------------------------------------------------
    # Plot individual flight phases
    # ----------------------------------------------------------

    for axis, sweep in zip(axes, series):

        # Plot reference airframe loads
        for source, style in REFERENCE_STYLES.items():

            reference = sweep["reference"][source]

            if not np.isfinite(reference):
                continue

            axis.axhline(
                y=reference,
                **style,
                zorder=1,
            )

        # Plot wing loads with active rotors
        for source, style in STYLES.items():

            values = sweep["values"][source]

            if not np.isfinite(values).any():
                continue

            axis.plot(
                sweep["x"],
                values,
                **style,
                zorder=3,
            )

        # ------------------------------------------------------
        # Axis formatting
        # ------------------------------------------------------

        # Extract operating conditions
        v = sweep["v"]
        alpha = sweep["alpha"]
        r1, r4, r5 = sweep["rpms"][0]

        # Define fixed rotor RPMs for each sweep
        if sweep["xrotor"] == "r1":

            rpm_text = (
                rf"$\mathrm{{RPM}}_4={r4},\quad "
                rf"\mathrm{{RPM}}_5={r5}$"
            )

        elif sweep["xrotor"] == "r5":

            rpm_text = (
                rf"$\mathrm{{RPM}}_1={r1},\quad "
                rf"\mathrm{{RPM}}_4={r4}$"
            )

        # Construct subplot title
        title = (
            f"{sweep['name']}\n"
            rf"$V_\infty={v:g}\ \mathrm{{m/s}},\quad "
            rf"\alpha={alpha:g}^\circ$"
            "\n"
            f"{rpm_text}"
        )

        axis.set_title(title, fontsize=12, pad=10)

        axis.set_ylabel(LOAD_LABEL)
        axis.set_xlabel(sweep["xlabel"])
        axis.set_xticks(sweep["x"])

        axis.grid(True, alpha=0.3)

    # ----------------------------------------------------------
    # Figure legend
    # ----------------------------------------------------------

    handles = {}

    for axis in axes:

        axis_handles, axis_labels = (
            axis.get_legend_handles_labels()
        )

        for handle, label in zip(
            axis_handles, axis_labels
        ):
            if label not in handles:
                handles[label] = handle

    # Define legend order
    legend_order = [
        STYLES["flightlab"]["label"],
        STYLES["vpmx"]["label"],
        REFERENCE_STYLES["flightlab"]["label"],
        REFERENCE_STYLES["vpmx"]["label"],
    ]

    legend_labels = [
        label
        for label in legend_order
        if label in handles
    ]

    if legend_labels:

        fig.legend(
            [handles[label] for label in legend_labels],
            legend_labels,
            loc="outside lower center",
            ncol=4,
            frameon=False,
        )

    # ----------------------------------------------------------
    # Save figure
    # ----------------------------------------------------------

    destination = OUTPUT_DIR / "wing_Fz_comparison.png"

    fig.savefig(
        destination,
        dpi=FIGURE_DPI,
        bbox_inches="tight",
    )

    plt.close(fig)

    print(f"Saved: {destination}")


# ==============================================================
# Main execution
# ==============================================================

def main():

    # Read simulation datasets
    sources = {
        "flightlab": read_flightlab(),
        "vpmx": read_simulations(),
    }

    # Collect RPM-sweep and reference airframe datasets
    series = collect_series(sources)

    # Generate comparison figure
    plot_comparison(series)

    # ----------------------------------------------------------
    # Report missing results
    # ----------------------------------------------------------

    for sweep in series:

        for source, values in sweep["values"].items():

            for rpm, value in zip(sweep["x"], values):

                if not np.isfinite(value):

                    print(
                        f"Missing {STYLES[source]['label']}: "
                        f"{sweep['name']}, RPM={rpm:g}"
                    )

        for source, reference in sweep["reference"].items():

            if not np.isfinite(reference):

                print(
                    f"Missing {STYLES[source]['label']}: "
                    f"{sweep['name']}, reference airframe"
                )

    print("\nFinished processing wing load comparisons.")
    print(f"Output folder: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
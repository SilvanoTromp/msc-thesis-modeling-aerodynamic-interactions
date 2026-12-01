"""
Compare computational runtimes of FLIGHTLAB and VPMchi simulations.

The script:
1. Searches all VPMchi simulation folders in results/VPMx.
2. Searches all FLIGHTLAB simulation folders in results/FLIGHTLAB.
3. Extracts operating conditions from simulation folder names.
4. Reads FLIGHTLAB runtimes from runtime.txt.
5. Reads VPMchi elapsed wall-clock times from runtime_*.txt.
6. Converts all computational runtimes to hours.
7. Matches simulation cases based on operating conditions.
8. Generates a grouped bar chart comparing computational runtimes.
9. Calculates runtime statistics and relative computational cost.
10. Saves the figure and runtime data to plots/runtime_comparison.

All computational runtimes are expressed in hours.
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

# Maximum allowed VPMchi runtime on DelftBlue [h]
VPM_MAX_RUNTIME = 24.0

# Figure settings
FIGURE_SIZE = (15, 7)
FIGURE_DPI = 220

BAR_WIDTH = 0.4

# Include simulations without a corresponding case
# from the other numerical method
INCLUDE_UNMATCHED = True

# ==============================================================
# Matching settings
# ==============================================================

MATCH_ATOL_V = 0.11
MATCH_ATOL_ALPHA = 0.11
MATCH_ATOL_RPM = 1.1

# Missing runtimes are represented by NaN and not plotted
MISSING_VALUE = np.nan

# ==============================================================
# Simulation folder naming convention
# ==============================================================

PATTERN = re.compile(
    r"^V-(?P<v>-?\d+(?:\.\d+)?)"
    r"_alpha-(?P<a>-?\d+(?:\.\d+)?)"
    r"_RPMs-(?P<r1>\d+)-(?P<r4>\d+)-(?P<r5>\d+)$"
)

# VPMchi runtime filename convention
RUNTIME_PATTERN = re.compile(
    r"^runtime_(?P<job_id>\d{7})\.txt$"
)

# ==============================================================
# Plot styles
# ==============================================================

STYLES = {
    "flightlab": dict(
        label="FLIGHTLAB",
        color="#0072B2",
        zorder=3,
    ),
    "vpmx": dict(
        label=r"VPM$\chi$",
        color="#D55E00",
        zorder=3,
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
        r1=0 if int(values["r1"]) == 1 else int(values["r1"]),
        r4=0 if int(values["r4"]) == 1 else int(values["r4"]),
        r5=0 if int(values["r5"]) == 1 else int(values["r5"]),
    )


# ==============================================================
# Convert elapsed wall-clock time to hours
# ==============================================================

def elapsed_time_to_hours(elapsed_time):
    """
    Convert GNU time elapsed wall-clock time to hours.

    Supported formats:
        h:mm:ss
        m:ss
        m:ss.ss
    """

    parts = elapsed_time.strip().split(":")

    if len(parts) == 3:

        hours, minutes, seconds = map(float, parts)

    elif len(parts) == 2:

        hours = 0.0
        minutes, seconds = map(float, parts)

    else:

        raise ValueError(
            f"Invalid elapsed time format: {elapsed_time}"
        )

    # Convert elapsed time to hours
    runtime = (
        hours
        + minutes / 60.0
        + seconds / 3600.0
    )

    if not np.isfinite(runtime) or runtime <= 0:
        raise ValueError(f"Invalid runtime: {runtime}")

    return runtime


# ==============================================================
# Read FLIGHTLAB computational runtimes
# ==============================================================

def read_flightlab():
    """
    Read FLIGHTLAB computational runtimes from runtime.txt.

    The runtime is stored in seconds and converted to hours.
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
        # Locate runtime file
        # ------------------------------------------------------

        runtime_file = folder / "runtime.txt"

        if not runtime_file.is_file():

            warnings.warn(
                f"Missing FLIGHTLAB runtime: {runtime_file}"
            )

            continue

        try:

            # --------------------------------------------------
            # Read runtime and convert to hours
            # --------------------------------------------------

            runtime_seconds = float(
                runtime_file.read_text().strip()
            )

            if (
                    not np.isfinite(runtime_seconds)
                    or runtime_seconds < 0
            ):

                raise ValueError(
                    f"Invalid runtime: {runtime_seconds}"
                )

            runtime_hours = runtime_seconds / 3600.0

            rows.append(
                dict(
                    **fields,
                    runtime=runtime_hours,
                )
            )

        except Exception as error:

            warnings.warn(
                f"Could not process {runtime_file}: {error}"
            )

    print(f"FLIGHTLAB: {len(rows)} cases")

    return pd.DataFrame(rows)


# ==============================================================
# Extract VPMchi elapsed wall-clock runtime
# ==============================================================

def vpm_runtime(folder):
    """
    Extract elapsed wall-clock runtime from a VPMchi case.

    Runtime files are evaluated in descending order of job ID.
    Successful simulations use the recorded elapsed wall-clock
    time. If the exit status is missing, the simulation is
    assumed to have reached the maximum allowed runtime on DelftBlue.

    Simulations with an explicitly unsuccessful exit status are skipped.
    """

    runtime_files = []

    # ----------------------------------------------------------
    # Locate runtime files
    # ----------------------------------------------------------

    for file in folder.glob("runtime_*.txt"):

        match = RUNTIME_PATTERN.fullmatch(file.name)

        if match is None:
            continue

        job_id = int(match.group("job_id"))

        runtime_files.append(
            (job_id, file)
        )

    if not runtime_files:

        warnings.warn(
            f"Missing VPMchi runtime files: {folder}"
        )

        return None

    # Sort by job ID, starting with the latest job
    runtime_files.sort(
        key=lambda item: item[0],
        reverse=True,
    )

    # ----------------------------------------------------------
    # Search for latest successful simulation
    # ----------------------------------------------------------

    for job_id, runtime_file in runtime_files:

        try:

            content = runtime_file.read_text(
                encoding="utf-8",
                errors="replace",
            )

            # --------------------------------------------------
            # Check simulation exit status
            # --------------------------------------------------

            exit_codes = re.findall(
                r"^\s*Exit (?:code|status):\s*(\d+)",
                content,
                flags=re.MULTILINE,
            )

            if not exit_codes:
                warnings.warn(
                    f"Missing exit status for VPMchi job {job_id}; "
                    f"assuming maximum runtime of {VPM_MAX_RUNTIME:.1f} h."
                )

                return VPM_MAX_RUNTIME, job_id

            if any(int(code) != 0 for code in exit_codes):

                warnings.warn(
                    f"Unsuccessful VPMchi job: {job_id}"
                )

                continue

            # --------------------------------------------------
            # Extract elapsed wall-clock time
            # --------------------------------------------------

            match = re.search(
                r"Elapsed \(wall clock\) time "
                r"\(h:mm:ss or m:ss\):\s*([\d:.]+)",
                content,
            )

            if match is None:

                raise ValueError(
                    "Elapsed wall-clock time not found."
                )

            runtime_hours = elapsed_time_to_hours(
                match.group(1)
            )

            return runtime_hours, job_id

        except Exception as error:

            warnings.warn(
                f"Could not process {runtime_file}: {error}"
            )

    warnings.warn(
        f"No successful VPMchi runtime found: {folder.name}"
    )

    return None


# ==============================================================
# Read VPMchi computational runtimes
# ==============================================================

def read_simulations():
    """
    Read VPMchi computational runtimes for all simulation cases.
    """

    rows = []

    if not VPM_DIR.is_dir():

        warnings.warn(
            f"VPMchi directory missing: {VPM_DIR}"
        )

        return pd.DataFrame(rows)

    for folder in sorted(VPM_DIR.iterdir()):

        if not folder.is_dir():
            continue

        fields = case_fields(folder)

        if fields is None:
            continue

        # ------------------------------------------------------
        # Extract computational runtime
        # ------------------------------------------------------

        result = vpm_runtime(folder)

        if result is None:
            continue

        runtime_hours, job_id = result

        rows.append(
            dict(
                **fields,
                runtime=runtime_hours,
                job_id=job_id,
            )
        )

    print(f"VPMchi: {len(rows)} cases")

    return pd.DataFrame(rows)


# ==============================================================
# Match simulation operating conditions
# ==============================================================

def matching_mask(data, v, alpha, rpms):
    """
    Identify simulations matching a specified operating condition.
    """

    # ----------------------------------------------------------
    # Match velocity and angle of attack
    # ----------------------------------------------------------

    mask = (
        np.isclose(
            data["v"],
            v,
            atol=MATCH_ATOL_V,
            rtol=0.0,
        )
        & np.isclose(
            data["alpha"],
            alpha,
            atol=MATCH_ATOL_ALPHA,
            rtol=0.0,
        )
    )

    # ----------------------------------------------------------
    # Match rotor RPMs
    # ----------------------------------------------------------

    for column, rpm in zip(
        ("r1", "r4", "r5"), rpms
    ):

        mask &= np.isclose(
            data[column],
            rpm,
            atol=MATCH_ATOL_RPM,
            rtol=0.0,
        )

    return mask


# ==============================================================
# Collect matched computational runtimes
# ==============================================================

def collect_runtimes(flightlab, vpmx):
    """
    Match FLIGHTLAB and VPMchi computational runtimes based
    on velocity, angle of attack, and rotor RPMs.

    Unmatched simulations are optionally retained.
    """

    rows = []

    # Track VPMchi cases that have already been matched
    matched_vpm = set()

    # ----------------------------------------------------------
    # Match FLIGHTLAB cases to VPMchi cases
    # ----------------------------------------------------------

    for _, case in flightlab.iterrows():

        rpms = (
            case["r1"],
            case["r4"],
            case["r5"],
        )

        runtime_vpm = MISSING_VALUE
        case_vpm = None
        job_id = None

        if not vpmx.empty:

            mask = matching_mask(
                vpmx,
                case["v"],
                case["alpha"],
                rpms,
            )

            matches = vpmx.loc[mask]

            # Exclude previously matched cases
            matches = matches.loc[
                ~matches.index.isin(matched_vpm)
            ]

            if len(matches) > 1:

                warnings.warn(
                    f"Multiple VPMchi matches for "
                    f"{case['case']}; leaving unmatched."
                )

            elif len(matches) == 1:

                match = matches.iloc[0]

                runtime_vpm = match["runtime"]
                case_vpm = match["case"]
                job_id = match["job_id"]

                matched_vpm.add(match.name)

        # Skip unmatched cases if requested
        if (
            not INCLUDE_UNMATCHED
            and np.isnan(runtime_vpm)
        ):
            continue

        rows.append(
            dict(
                v=case["v"],
                alpha=case["alpha"],
                r1=case["r1"],
                r4=case["r4"],
                r5=case["r5"],
                case_flightlab=case["case"],
                case_vpmx=case_vpm,
                runtime_flightlab=case["runtime"],
                runtime_vpmx=runtime_vpm,
                job_id_vpmx=job_id,
            )
        )

    # ----------------------------------------------------------
    # Include remaining unmatched VPMchi cases
    # ----------------------------------------------------------

    if INCLUDE_UNMATCHED:

        for index, case in vpmx.iterrows():

            if index in matched_vpm:
                continue

            rows.append(
                dict(
                    v=case["v"],
                    alpha=case["alpha"],
                    r1=case["r1"],
                    r4=case["r4"],
                    r5=case["r5"],
                    case_flightlab=None,
                    case_vpmx=case["case"],
                    runtime_flightlab=MISSING_VALUE,
                    runtime_vpmx=case["runtime"],
                    job_id_vpmx=case["job_id"],
                )
            )

    # ----------------------------------------------------------
    # Sort simulations by operating conditions
    # ----------------------------------------------------------

    data = pd.DataFrame(rows)

    if data.empty:

        raise RuntimeError(
            "No valid computational runtimes found."
        )

    data = data.sort_values(
        by=["v", "alpha", "r1", "r4", "r5"]
    ).reset_index(drop=True)

    # Assign a numerical index to each simulation
    data.insert(
        0,
        "simulation",
        np.arange(1, len(data) + 1),
    )

    return data


# ==============================================================
# Calculate computational runtime statistics
# ==============================================================

def print_statistics(label, values):
    """
    Calculate and print computational runtime statistics.
    """

    values = np.asarray(values, dtype=float)

    # Exclude missing and non-finite runtimes
    values = values[np.isfinite(values)]

    print(f"\n{label}")
    print("-" * 50)

    if len(values) == 0:

        print("No valid runtimes available.")

        return

    print(f"Number of simulations : {len(values)}")
    print(f"Mean runtime          : {np.mean(values):.2f} h")
    print(f"Median runtime        : {np.median(values):.2f} h")
    print(f"Minimum runtime       : {np.min(values):.2f} h")
    print(f"Maximum runtime       : {np.max(values):.2f} h")
    print(f"Standard deviation    : {np.std(values):.2f} h")
    print(f"Total runtime         : {np.sum(values):.2f} h")


# ==============================================================
# Calculate relative computational cost
# ==============================================================

def print_comparison_statistics(data):
    """
    Compare computational runtimes for matched simulation cases.
    """

    # ----------------------------------------------------------
    # Extract cases available for both numerical methods
    # ----------------------------------------------------------

    matched = data.dropna(
        subset=[
            "runtime_flightlab",
            "runtime_vpmx",
        ]
    )

    print("\nMatched simulation cases")
    print("-" * 50)

    print(f"Number of matched cases: {len(matched)}")

    if matched.empty:

        print("No matching simulation cases available.")

        return

    runtime_fl = matched[
        "runtime_flightlab"
    ].to_numpy(dtype=float)

    runtime_vpm = matched[
        "runtime_vpmx"
    ].to_numpy(dtype=float)

    # ----------------------------------------------------------
    # Calculate relative computational cost
    # ----------------------------------------------------------

    # Calculate runtime ratios only for non-zero FLIGHTLAB runtimes
    ratio = np.divide(
        runtime_vpm,
        runtime_fl,
        out=np.full_like(runtime_vpm, np.nan),
        where=runtime_fl > 0,
    )

    print(
        f"Mean FLIGHTLAB runtime : "
        f"{np.mean(runtime_fl):.2f} h"
    )

    print(
        f"Mean VPMchi runtime    : "
        f"{np.mean(runtime_vpm):.2f} h"
    )

    print(
        f"Ratio of mean runtimes : "
        f"{np.mean(runtime_vpm) / np.mean(runtime_fl):.2f}"
    )

    print(
        f"Mean runtime ratio     : "
        f"{np.nanmean(ratio):.2f}"
    )

    print(
        f"Median runtime ratio   : "
        f"{np.nanmedian(ratio):.2f}"
    )


# ==============================================================
# Plot computational runtime comparison
# ==============================================================

def plot_runtimes(data):
    """
    Generate a grouped bar chart comparing computational runtimes.
    """

    # ----------------------------------------------------------
    # Create figure
    # ----------------------------------------------------------

    fig, axis = plt.subplots(
        figsize=FIGURE_SIZE,
        constrained_layout=True,
    )

    x = data["simulation"].to_numpy()

    runtime_fl = data[
        "runtime_flightlab"
    ].to_numpy(dtype=float)

    runtime_vpm = data[
        "runtime_vpmx"
    ].to_numpy(dtype=float)

    # ----------------------------------------------------------
    # Plot FLIGHTLAB computational runtimes
    # ----------------------------------------------------------

    axis.bar(
        x - BAR_WIDTH / 2,
        runtime_fl,
        width=BAR_WIDTH,
        **STYLES["flightlab"],
    )

    # ----------------------------------------------------------
    # Plot VPMchi computational runtimes
    # ----------------------------------------------------------

    axis.bar(
        x + BAR_WIDTH / 2,
        runtime_vpm,
        width=BAR_WIDTH,
        **STYLES["vpmx"],
    )

    # ----------------------------------------------------------
    # Axis formatting
    # ----------------------------------------------------------

    axis.set_xlabel("Operating condition")
    axis.set_ylabel("Computational runtime [h]")

    axis.set_xlim(0.5, len(data) + 0.5)
    axis.set_ylim(bottom=0)

    # Generate operating-condition labels for each simulation
    labels = [
        f"V={row.v:g}, AoA={row.alpha:g}, "
        f"RPMs={int(row.r1)}-{int(row.r4)}-{int(row.r5)}"
        for row in data.itertuples()
    ]

    # Display operating conditions for every bar pair
    axis.set_xticks(x)

    axis.set_xticklabels(
        labels,
        rotation=90,
        fontsize=7,
        ha="center",
    )

    axis.grid(
        axis="y",
        alpha=0.3,
    )

    axis.set_axisbelow(True)

    # ----------------------------------------------------------
    # Figure legend
    # ----------------------------------------------------------

    fig.legend(
        loc="outside lower center",
        ncol=2,
        frameon=False,
    )

    # ----------------------------------------------------------
    # Save figure
    # ----------------------------------------------------------

    fig.savefig(
        OUTPUT_DIR / "runtime_comparison.png",
        dpi=FIGURE_DPI,
        bbox_inches="tight",
    )

    plt.close(fig)


# ==============================================================
# Main execution
# ==============================================================

def main():

    # ----------------------------------------------------------
    # Read computational runtimes
    # ----------------------------------------------------------

    flightlab = read_flightlab()
    vpmx = read_simulations()

    if flightlab.empty and vpmx.empty:

        raise RuntimeError(
            "No computational runtimes found in either "
            "simulation directory."
        )

    # ----------------------------------------------------------
    # Match simulation operating conditions
    # ----------------------------------------------------------

    data = collect_runtimes(
        flightlab,
        vpmx,
    )

    # ----------------------------------------------------------
    # Calculate runtime statistics
    # ----------------------------------------------------------

    print_statistics(
        "FLIGHTLAB",
        flightlab["runtime"] if not flightlab.empty else [],
    )

    print_statistics(
        "VPMchi",
        vpmx["runtime"] if not vpmx.empty else [],
    )

    print_comparison_statistics(data)

    # ----------------------------------------------------------
    # Generate computational runtime comparison
    # ----------------------------------------------------------

    plot_runtimes(data)

    # ----------------------------------------------------------
    # Print final summary
    # ----------------------------------------------------------

    n_matched = data[
        ["runtime_flightlab", "runtime_vpmx"]
    ].notna().all(axis=1).sum()

    print("\nFinished processing runtime comparisons.")
    print("-" * 50)

    print(f"FLIGHTLAB cases : {len(flightlab)}")
    print(f"VPMchi cases    : {len(vpmx)}")
    print(f"Matched cases   : {n_matched}")
    print(f"Unmatched cases : {len(data) - n_matched}")
    print(f"Plotted cases   : {len(data)}")
    print(f"Output folder   : {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
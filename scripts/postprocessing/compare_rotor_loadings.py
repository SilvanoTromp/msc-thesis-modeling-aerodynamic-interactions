"""
Compare sectional rotor thrust loading from LOPNOR-BEMT, FLIGHTLAB
and VPMchi for hover, transition and cruise operating conditions.

The script:
1. Identifies simulation folders matching the selected operating conditions.
2. Reads sectional thrust loading from the three numerical methods.
3. Reconstructs blade azimuths and averages overlapping samples.
4. Interpolates loading onto a common normalized rotor disk grid.
5. Generates one comparison figure per operating condition.
6. Saves figures to plots/rotor_loading_comparisons.

All radial positions are in m and sectional thrust loads in N/m.
"""

from pathlib import Path
import re
import warnings

import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np

from scipy.ndimage import gaussian_filter1d

# ==============================================================
# Settings
# ==============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
RESULTS_DIR = PROJECT_ROOT / 'results'
OUTPUT_DIR = PROJECT_ROOT / 'plots' / 'rotor_loading_comparisons'

CASES = [
    ('hover', 0.0, 0.0, (6000, 6000, 0)),
    ('transition_1', 5.1, 6.0, (6700, 6169, 2189)),
    ('transition_2', 10.3, 6.0, (6700, 5754, 3705)),
    ('cruise', 16.5, 6.0, (0, 0, 5500)),
]

RHO = 1.201
N_LAST = 2000
N_BLADES = 2
N_AZIMUTH = 90
N_RADIAL = 40
CMAP = 'viridis'
DPI = 300
SHOW_FIGURES = False

# Use identical colour limits for each rotor across cases if enabled
GLOBAL_COLOR_SCALE = False

# FLIGHTLAB azimuthal smoothing
SMOOTH_FLIGHTLAB = True
SMOOTHING_SIGMA_DEG = 5.0  # [deg]

# ==============================================================
# Rotor definitions
# ==============================================================

ROTORS = {
    1: ('Forward hover rotor', 0.1524, 'APC_12x55MR'),
    4: ('Aft hover rotor', 0.1524, 'APC_12x55MR'),
    5: ('Pusher propeller', 0.1905, 'APC_15x10E'),
}

METHODS = ('LOPNOR_BEMT', 'FLIGHTLAB', 'VPMx')
METHOD_LABELS = ('LOPNOR-BEMT', 'FLIGHTLAB', r'VPM$\chi$')
VPM_ROTOR_ORDER = (5, 1, 4)

# Rotation direction in the specified viewing convention:
# +1 = counterclockwise (positive azimuthal direction)
# -1 = clockwise (negative azimuthal direction)
#
# Hover rotors: top view
# Pusher propeller: pilot view

ROTATION_SIGN = {
    'LOPNOR_BEMT': {1: 1, 4: -1, 5: -1},
    'FLIGHTLAB':   {1: 1, 4: -1, 5: -1},
    'VPMx':        {1: 1, 4: -1, 5: -1},
}

# Initial azimuthal position of the first blade [deg]
AZIMUTH_OFFSET = {
    'LOPNOR_BEMT': {1: 0.0, 4: 0.0, 5: 90.0},
    'FLIGHTLAB':   {1: -90.0, 4: -90.0, 5: 0},
    'VPMx':        {1: -90.0, 4: -90.0, 5: 0},
}

# Rotor disk viewing conventions
ROTOR_VIEW = {
    1: 'Top view',
    4: 'Top view',
    5: 'Pilot view',
}

# ==============================================================
# Common plotting grid
# ==============================================================

DAZIMUTH = 360.0 / N_AZIMUTH
AZIMUTH = np.arange(N_AZIMUTH) * DAZIMUTH
AZIMUTH_EDGES = (np.arange(N_AZIMUTH + 1) - 0.5) * DAZIMUTH
RADIAL_EDGES = np.linspace(0.0, 1.0, N_RADIAL + 1)
RADIAL = 0.5 * (RADIAL_EDGES[:-1] + RADIAL_EDGES[1:])

# ==============================================================
# Locate matching simulation folders
# ==============================================================

NUMBER = r'[+-]?\d+(?:\.\d+)?'
CASE_PATTERN = re.compile(
    rf'V-({NUMBER})_alpha-({NUMBER})_RPMs-(\d+)-(\d+)-(\d+)', re.I
)
BEMT_PATTERN = re.compile(
    rf'(.+)_RPM-({NUMBER})_V-({NUMBER})_alpha-({NUMBER})', re.I
)

def find_case_folder(method, velocity, alpha, rpms, rotor=None):
    """Match operating conditions numerically rather than by folder name."""

    root = RESULTS_DIR / method
    matches = []

    for folder in root.iterdir():

        if not folder.is_dir():
            continue

        if method == 'LOPNOR_BEMT':

            match = BEMT_PATTERN.fullmatch(folder.name)

            if match is None:
                continue

            prop, rpm, v, a = match.groups()

            if (prop.lower() == ROTORS[rotor][2].lower()
                    and np.isclose(float(rpm), rpms[rotor])
                    and np.isclose(float(v), velocity)
                    and np.isclose(float(a), alpha)):
                matches.append(folder)

        else:

            match = CASE_PATTERN.fullmatch(folder.name)

            if match is None:
                continue

            v, a, *speeds = match.groups()
            speeds = tuple(int(value) for value in speeds)

            # FLIGHTLAB may represent inactive rotors by 1 RPM.
            if method == 'FLIGHTLAB':
                speeds = tuple(0 if value == 1 else value for value in speeds)

            if (np.isclose(float(v), velocity)
                    and np.isclose(float(a), alpha)
                    and speeds == tuple(rpms[r] for r in ROTORS)):
                matches.append(folder)

    if len(matches) != 1:
        raise ValueError(
            f'{method}: expected one matching folder, found {len(matches)}: '
            f'{[p.name for p in matches]}'
        )

    return matches[0]

# ==============================================================
# Blade azimuthal reconstruction
# ==============================================================

def get_blade_azimuth(method, rotor, time, rpm, blade, n_blades):
    """
    Calculate the blade azimuthal position from elapsed simulation
    time and rotational speed.

    Azimuthal convention:
        0 deg   = right
        90 deg  = top
        180 deg = left
        270 deg = bottom

    Positive azimuth is counterclockwise.

    Hover rotors are represented in top view.
    The pusher propeller is represented in pilot view.

    Parameters
    ----------
    time : float
        Elapsed simulation time [s].
    rpm : float
        Rotor rotational speed [rev/min].
    blade : int
        Zero-based blade index.
    n_blades : int
        Number of rotor blades.

    Returns
    -------
    float
        Blade azimuthal position [deg].
    """

    # Convert rotational speed from RPM to deg/s
    omega = rpm * 360.0 / 60.0

    # Retrieve rotation direction and initial azimuth
    sign = ROTATION_SIGN[method][rotor]
    psi_0 = AZIMUTH_OFFSET[method][rotor]

    # Initial angular separation between blades
    blade_offset = blade * 360.0 / n_blades

    # Angular displacement from the initial position
    delta_psi = sign * omega * time

    # Absolute blade azimuthal position
    psi = psi_0 + delta_psi + blade_offset

    return psi % 360.0

# ==============================================================
# Radial interpolation and azimuthal averaging
# ==============================================================

class DiskAverage:
    """Accumulate sectional thrust loading in periodic azimuthal bins."""

    def __init__(self, method, rotor):

        self.method = method
        self.rotor = rotor
        self.total = np.zeros((N_AZIMUTH, N_RADIAL))
        self.count = np.zeros((N_AZIMUTH, N_RADIAL), dtype=int)

    def add(self, angle, r_R, loading):

        # Azimuth is already expressed in the common plotting convention
        angle = angle % 360.0

        # Determine the nearest azimuthal bin
        index = int(np.floor(angle / DAZIMUTH + 0.5)) % N_AZIMUTH

        if np.any(np.diff(r_R) <= 0):
            raise ValueError('Radial coordinates must be increasing.')

        # Preserve unsampled root and tip regions
        values = np.interp(
            RADIAL, r_R, loading,
            left=np.nan, right=np.nan,
        )

        valid = np.isfinite(values)

        self.total[index, valid] += values[valid]
        self.count[index, valid] += 1

    def finish(self):

        disk = np.full_like(self.total, np.nan)
        np.divide(self.total, self.count, out=disk, where=self.count > 0)

        # Evaluate azimuthal sampling coverage
        samples = self.count.max(axis=1)
        occupied = samples > 0

        if occupied.sum() < 2:
            raise ValueError('Insufficient azimuthal coverage.')

        angles = AZIMUTH[occupied]
        max_gap = np.diff(np.r_[angles, angles[0] + 360.0]).max()

        print(f'  Azimuthal coverage: {occupied.sum()}/{N_AZIMUTH}')
        print(f'  Samples per bin: {samples[occupied].min()} to '
              f'{samples[occupied].max()}')
        print(f'  Largest azimuthal gap: {max_gap:.2f} deg')

        if max_gap > 15.0:
            warnings.warn('Large azimuthal gaps in rotor loading data.')

        # Interpolate missing azimuthal bins periodically
        for j in range(N_RADIAL):

            valid = np.isfinite(disk[:, j])

            if valid.sum() >= 2:
                disk[~valid, j] = np.interp(
                    AZIMUTH[~valid], AZIMUTH[valid], disk[valid, j],
                    period=360.0,
                )

        return disk

# ==============================================================
# Read LOPNOR-BEMT rotor loading
# ==============================================================

def read_bemt_loading(folder, rotor, rpm):
    """Dimensionalize sectional thrust coefficients and reconstruct disk."""

    R = ROTORS[rotor][1]
    D = 2.0 * R
    n = rpm / 60.0

    disk_CT = np.loadtxt(folder / 'disk_CTdr.txt', ndmin=2)
    edges = np.loadtxt(folder / 'bladeGeom.txt', usecols=0, ndmin=1)

    if len(edges) != disk_CT.shape[1] + 1:
        raise ValueError('Inconsistent BEMT radial geometry.')

    r_R = 0.5 * (edges[:-1] + edges[1:])

    # Retain the coefficient convention of the original BEMT script
    loading = disk_CT * RHO * n**2 * D**4 / R

    # Interpolate radially, then periodically in azimuth
    if np.any(np.diff(r_R) <= 0):
        raise ValueError('Invalid BEMT radial geometry.')

    radial_disk = np.array([
        np.interp(RADIAL, r_R, row, left=np.nan, right=np.nan)
        for row in loading
    ])

    angles = np.arange(len(loading)) * 360.0 / len(loading)
    angles = (ROTATION_SIGN['LOPNOR_BEMT'][rotor] * angles
              + AZIMUTH_OFFSET['LOPNOR_BEMT'][rotor]) % 360.0

    disk = np.full((N_AZIMUTH, N_RADIAL), np.nan)

    for j in range(N_RADIAL):
        valid = np.isfinite(radial_disk[:, j])
        if valid.any():
            disk[:, j] = np.interp(
                AZIMUTH, angles[valid], radial_disk[valid, j], period=360.0
            )

    return disk

# ==============================================================
# Read FLIGHTLAB TAB files
# ==============================================================

def read_tab_file(filepath):
    """Read !B blocks using FLIGHTLAB's first-index-fastest ordering."""

    blocks = {}
    name = None
    shape = None
    values = []

    def save_block():
        if name is not None:
            blocks[name] = np.asarray(values, dtype=float).reshape(shape, order='F')

    with filepath.open() as file:
        for line in file:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('!B'):
                save_block()
                parts = line.split()
                name = parts[1]
                shape = tuple(int(value) for value in parts[2:])
                values = []
            elif name is not None:
                values.extend(float(v.replace('D', 'E').replace('d', 'e'))
                              for v in line.split())

    save_block()
    return blocks


def get_step_number(filepath):
    return int(re.search(r'-step-(\d+)\.tab$', filepath.name).group(1))

# ==============================================================
# Read FLIGHTLAB rotor loading
# ==============================================================

def read_flightlab_loading(folder, rotor, rpm):
    """Reconstruct rotor disk loading from all saved blade loading files."""

    files = sorted(
        (folder / 'rotorloading').glob(f'rotor{rotor}-step-*.tab'),
        key=get_step_number,
    )

    if not files:
        raise FileNotFoundError(f'No loading files for rotor {rotor}.')

    R = ROTORS[rotor][1]
    average = DiskAverage('FLIGHTLAB', rotor)

    print(f'  Saved time steps: {len(files)}')

    for path in files:

        data = read_tab_file(path)
        ts = data['TS'].item()
        actual_rpm = data[f'CASERPM{rotor}'].item()

        if not np.isclose(actual_rpm, rpm):
            raise ValueError(f'Unexpected RPM in {path.name}: {actual_rpm}')

        radius = data['ROTORRS'] / R
        loading = data['ROTORDTDS']

        if radius.shape != loading.shape or loading.ndim != 2:
            raise ValueError(f'Inconsistent blade arrays in {path.name}.')

        n_blades = loading.shape[0]

        # Calculate elapsed simulation time [s]
        step = get_step_number(path)
        time = step * ts

        # Reconstruct the azimuthal position of each blade
        for blade in range(n_blades):
            angle = get_blade_azimuth(
                method='FLIGHTLAB',
                rotor=rotor,
                time=time,
                rpm=actual_rpm,
                blade=blade,
                n_blades=n_blades,
            )

            average.add(
                angle,
                radius[blade],
                loading[blade],
            )

    # ----------------------------------------------------------
    # Finalize azimuthal averaging
    # ----------------------------------------------------------

    disk = average.finish()

    # ----------------------------------------------------------
    # Apply periodic azimuthal smoothing
    # ----------------------------------------------------------

    if SMOOTH_FLIGHTLAB:
        # Convert angular standard deviation to azimuthal bins
        sigma = SMOOTHING_SIGMA_DEG / (360.0 / N_AZIMUTH)

        # Smooth exclusively in the azimuthal direction
        disk = gaussian_filter1d(
            disk,
            sigma=sigma,
            axis=0,
            mode='wrap',
        )

    return disk

# ==============================================================
# Read VPMchi rotor loading
# ==============================================================

def read_vpm_loading(folder, rotor, rpms):
    """Reconstruct disk loading using the last N_LAST saved time steps."""

    active = [r for r in VPM_ROTOR_ORDER if rpms[r] > 0]
    index = active.index(rotor)
    rpm = rpms[rotor]
    R = ROTORS[rotor][1]

    matches = [p for p in (folder / 'out_cuda_run').iterdir()
               if p.is_file() and p.stem.lower() == f'rotor{index}_dtds']

    if len(matches) != 1:
        raise FileNotFoundError(f'Expected one rotor{index}_dTdS file.')

    data = np.loadtxt(matches[0], comments='#', ndmin=2)

    if data.shape[1] != 3 or not np.all(np.isfinite(data)):
        raise ValueError('Invalid VPMchi rotor loading data.')

    time = data[:, 0]

    if np.any(np.diff(time) < 0):
        raise ValueError('Non-monotonic simulation time.')

    boundaries = np.r_[0, np.flatnonzero(np.diff(time) != 0) + 1, len(data)]
    n_steps = len(boundaries) - 1
    first_step = max(0, n_steps - N_LAST)

    print(f'  Loading file: {matches[0].name}')
    print(f'  Selected time steps: {n_steps - first_step}/{n_steps}')

    if n_steps < N_LAST:
        warnings.warn(f'Only {n_steps} VPMchi time steps available.')

    average = DiskAverage('VPMx', rotor)

    for step in range(first_step, n_steps):

        block = data[boundaries[step]:boundaries[step + 1]]

        if len(block) % N_BLADES != 0:
            raise ValueError('Incomplete VPMchi blade block.')

        # Read elapsed simulation time directly from the loading file [s]
        time = block[0, 0]

        # Reconstruct the azimuthal position of each blade
        for blade, rows in enumerate(np.split(block, N_BLADES)):
            angle = get_blade_azimuth(
                method='VPMx',
                rotor=rotor,
                time=time,
                rpm=rpm,
                blade=blade,
                n_blades=N_BLADES,
            )

            average.add(
                angle,
                rows[:, 1] / R,
                rows[:, 2],
            )

    return average.finish()

# ==============================================================
# Collect loading distributions
# ==============================================================

def collect_results(velocity, alpha, rpms):

    results = {}

    for rotor in ROTORS:

        if rpms[rotor] <= 0:
            continue

        for method in METHODS:

            print(f'\n{ROTORS[rotor][0]} | {method} | {rpms[rotor]} RPM')

            try:
                folder = find_case_folder(method, velocity, alpha, rpms, rotor)
                print(f'  Folder: {folder.name}')

                if method == 'LOPNOR_BEMT':
                    disk = read_bemt_loading(folder, rotor, rpms[rotor])
                elif method == 'FLIGHTLAB':
                    disk = read_flightlab_loading(folder, rotor, rpms[rotor])
                else:
                    disk = read_vpm_loading(folder, rotor, rpms)

                if not np.isfinite(disk).any():
                    raise ValueError('No finite loading values.')

                results[rotor, method] = disk
                print(f'  Loading range: {np.nanmin(disk):.3f} to '
                      f'{np.nanmax(disk):.3f} N/m')

            except (OSError, ValueError, KeyError) as exc:
                warnings.warn(f'{method}, rotor {rotor}: {exc}')
                results[rotor, method] = None

    return results

# ==============================================================
# Determine shared colour limits
# ==============================================================

def get_color_norm(disks):

    valid = [disk[np.isfinite(disk)] for disk in disks
             if disk is not None and np.isfinite(disk).any()]

    if not valid:
        return None

    vmin = min(0.0, min(values.min() for values in valid))
    vmax = max(0.0, max(values.max() for values in valid))

    if vmax == vmin:
        vmax = vmin + 1.0

    return Normalize(vmin=vmin, vmax=vmax)

# ==============================================================
# Plot rotor loading comparisons
# ==============================================================

def add_coordinate_system(ax, rotor):
    """Indicate the physical coordinate orientation of the rotor disk."""

    arrow_length = 0.10

    if rotor in (1, 4):

        # Hover rotors: top view
        # Positive x to the right, positive y upward
        origin = (-0.05, -0.05)

        directions = [
            (arrow_length, 0.0, r'$x$'),
            (0.0, arrow_length, r'$y$'),
        ]

    else:

        # Pusher propeller: pilot view
        # Positive y to the left, positive z upward
        origin = (-0.05 + arrow_length, -0.05)

        directions = [
            (-arrow_length, 0.0, r'$y$'),
            (0.0, arrow_length, r'$z$'),
        ]

    for dx, dy, label in directions:

        endpoint = (origin[0] + dx, origin[1] + dy)

        ax.annotate(
            '',
            xy=endpoint,
            xytext=origin,
            xycoords='axes fraction',
            textcoords='axes fraction',
            arrowprops=dict(
                arrowstyle='->',
                color='black',
                linewidth=1.2,
                shrinkA=0,
                shrinkB=0,
            ),
            annotation_clip=False,
        )

        ax.text(
            endpoint[0] + np.sign(dx) * 0.025,
            endpoint[1] + np.sign(dy) * 0.025,
            label,
            transform=ax.transAxes,
            fontsize=10,
            ha='center',
            va='center',
            clip_on=False,
        )

def plot_comparison(name, velocity, alpha, rpms, results, norms=None):

    active = [rotor for rotor in ROTORS if rpms[rotor] > 0]


    fig, axes = plt.subplots(
        len(active), len(METHODS), squeeze=False,
        subplot_kw={'projection': 'polar'},
        figsize=(13.5, 3.4 * len(active)), layout='constrained',
    )

    theta_edges = np.deg2rad(AZIMUTH_EDGES)

    # ----------------------------------------------------------
    # Plot individual rotor disks
    # ----------------------------------------------------------

    for i, rotor in enumerate(active):

        for j, method in enumerate(METHODS):

            ax = axes[i, j]
            disk = results.get((rotor, method))

            # Determine individual colour limits
            norm = get_color_norm([disk])

            # Configure polar axes
            ax.grid(False)
            ax.set_theta_zero_location('E')
            ax.set_theta_direction(1)
            ax.set_ylim(0.0, 1.0)
            ax.set_yticks([])

            ax.set_xticks(
                np.deg2rad([0, 90, 180, 270])
            )

            ax.set_xticklabels(
                ['0°', '90°', '180°', '270°'],
                fontsize=9,
            )

            # Add physical coordinate orientation
            add_coordinate_system(ax, rotor)

            # --------------------------------------------------
            # Plot sectional thrust loading
            # --------------------------------------------------

            if disk is not None and norm is not None:

                mesh = ax.pcolormesh(
                    theta_edges,
                    RADIAL_EDGES,
                    np.ma.masked_invalid(disk.T),
                    cmap=CMAP,
                    norm=norm,
                    shading='flat',
                )

                # Add individual colourbar
                fig.colorbar(
                    mesh,
                    ax=ax,
                    label=r'$\mathrm{d}T/\mathrm{d}s$ [N/m]',
                    shrink=0.85,
                    pad=0.08,
                    aspect=20,
                )

            else:

                ax.text(
                    0.5,
                    0.5,
                    'Unavailable',
                    transform=ax.transAxes,
                    ha='center',
                    va='center',
                    fontsize=11,
                )

            # Add numerical method title
            if i == 0:

                ax.set_title(
                    METHOD_LABELS[j],
                    fontsize=13,
                    pad=24,
                )

            # Add rotor name
            if j == 0:

                ax.set_ylabel(
                    f'{ROTORS[rotor][0]}\n({ROTOR_VIEW[rotor]})',
                    fontsize=10,
                    labelpad=35,
                )

    # ----------------------------------------------------------
    # Save figure
    # ----------------------------------------------------------

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rpm_string = '-'.join(str(rpms[r]) for r in ROTORS)
    output_path = OUTPUT_DIR / (
        f'{name}_V-{velocity:g}_alpha-{alpha:g}_RPMs-{rpm_string}.png'
    )

    fig.savefig(output_path, dpi=DPI, bbox_inches='tight')
    print(f'\nFigure saved to:\n{output_path}')

    if not SHOW_FIGURES:
        plt.close(fig)

# ==============================================================
# Main execution
# ==============================================================

def main():

    cases = []

    for name, velocity, alpha, speeds in CASES:

        rpms = dict(zip(ROTORS, speeds))
        print('\n' + '=' * 80)
        print(f'{name} | V={velocity:g} m/s | alpha={alpha:g} deg | RPMs={speeds}')
        print('=' * 80)

        results = collect_results(velocity, alpha, rpms)
        cases.append((name, velocity, alpha, rpms, results))

    # Optionally use identical colour limits per rotor across cases
    norms = None

    if GLOBAL_COLOR_SCALE:
        norms = {
            rotor: get_color_norm(
                case[-1].get((rotor, method))
                for case in cases for method in METHODS
            )
            for rotor in ROTORS
        }

    for case in cases:
        plot_comparison(*case, norms=norms)

    if SHOW_FIGURES:
        plt.show()

if __name__ == '__main__':
    main()
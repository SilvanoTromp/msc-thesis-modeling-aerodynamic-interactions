"""
Run LOPNOR_BEMT for the experimental rotor test matrix.

The script:
1. Defines the experimental RPM and angle-of-attack sweeps.
2. Extracts operating conditions for each active rotor.
3. Calculates rotor pitch angles based on rotor orientation and angle of attack.
4. Removes duplicate rotor operating conditions.
5. Copies the corresponding propeller template folder.
6. Updates operating conditions in BEMT_prop.i.
7. Executes LOPNOR_BEMTcpu.exe for each case.
8. Saves solver outputs and execution logs.

Rotor definitions:
    RPM1 = Forward hover rotor, APC 12x5.5MR
    RPM4 = Aft hover rotor, APC 12x5.5MR
    RPM5 = Pusher propeller, APC 15x10E

All velocities are in m/s, angles in degrees, and RPM in rev/min.
"""

from pathlib import Path
import re
import shutil
import subprocess
import time

# ==============================================================
# Settings
# ==============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

SCRIPT_DIR = Path(__file__).resolve().parent

OUTPUT_DIR = PROJECT_ROOT / "results" / "LOPNOR_BEMT"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Propeller template folders
PROPELLER_FOLDERS = {
    "APC_12x55MR": SCRIPT_DIR / "APC_12x55MR",
    "APC_15x10E": SCRIPT_DIR / "APC_15x10E",
}

# LOPNOR_BEMT executable
BEMT_EXECUTABLE = "LOPNOR_BEMTcpu.exe"

# Input filename
INPUT_FILENAME = "BEMT_prop.i"

# ==============================================================
# Rotor definitions
# ==============================================================

ROTOR_DEFINITIONS = {
    1: {
        "propeller": "APC_12x55MR",
        "orientation": "hover",
    },
    4: {
        "propeller": "APC_12x55MR",
        "orientation": "hover",
    },
    5: {
        "propeller": "APC_15x10E",
        "orientation": "pusher",
    },
}

# ==============================================================
# Experimental test matrix
# ==============================================================

# Each entry:
# (flight_phase, V_inf, alpha, RPM1, RPM4, RPM5)

TEST_MATRIX = []

# --------------------------------------------------------------
# RPM sweep
# --------------------------------------------------------------

# Pusher only
for rpm5 in [3000, 4000, 5000,6000]:

    TEST_MATRIX.append(
        ("Pusher only", 0.0, 0.0, 0, 0, rpm5)
    )

# Hover
for rpm in [3000, 4000, 5000, 6000]:

    TEST_MATRIX.append(
        ("Hover", 0.0, 0.0, rpm, rpm, 0)
    )

# Transition 1
for rpm1 in [3000, 4000, 5000, 6000]:

    TEST_MATRIX.append(
        ("Transition 1", 5.1, 1.7, rpm1, 6169, 2189)
    )

# Transition 2
for rpm1 in [3000, 4000, 5000, 6000]:

    TEST_MATRIX.append(
        ("Transition 2", 10.3, 3.3, rpm1, 5754, 3705)
    )

# Cruise
for rpm5 in [5500, 6000, 6500, 7000]:

    TEST_MATRIX.append(
        ("Cruise", 16.5, 5.3, 0, 0, rpm5)
    )

# --------------------------------------------------------------
# Reference airframe cases
# --------------------------------------------------------------

TEST_MATRIX.extend([
    ("Transition 1 airframe", 5.1, 1.7, 0, 0, 0),
    ("Transition 2 airframe", 10.3, 3.3, 0, 0, 0),
    ("Cruise airframe", 16.5, 5.3, 0, 0, 0),
])

# --------------------------------------------------------------
# Angle-of-attack sweep
# --------------------------------------------------------------

for alpha in [-6.0, 0.0, 6.0]:

    # Transition 1
    TEST_MATRIX.append(
        ("Transition 1 AoA", 5.1, alpha, 6700, 6169, 2189)
    )

    # Transition 1 airframe
    TEST_MATRIX.append(
        ("Transition 1 airframe AoA", 5.1, alpha, 0, 0, 0)
    )

    # Transition 2
    TEST_MATRIX.append(
        ("Transition 2 AoA", 10.3, alpha, 6700, 5754, 3705)
    )

    # Transition 2 airframe
    TEST_MATRIX.append(
        ("Transition 2 airframe AoA", 10.3, alpha, 0, 0, 0)
    )

    # Cruise
    TEST_MATRIX.append(
        ("Cruise AoA", 16.5, alpha, 0, 0, 5500)
    )

    # Cruise airframe
    TEST_MATRIX.append(
        ("Cruise airframe AoA", 16.5, alpha, 0, 0, 0)
    )

# ==============================================================
# Calculate rotor pitch angle
# ==============================================================

def calculate_rotor_pitch_angle(alpha, orientation):
    """
    Calculate rotor pitch angle relative to the freestream.

    Hover rotors:
        Rotor pitch angle = 90 - alpha

    Pusher propeller:
        Rotor pitch angle = alpha

    All angles are in degrees.
    """

    if orientation == "hover":

        rotor_pitch_angle = 90 + alpha

    elif orientation == "pusher":

        rotor_pitch_angle = alpha

    else:
        raise ValueError(
            f"Unknown rotor orientation: {orientation}"
        )

    return rotor_pitch_angle

# ==============================================================
# Format operating conditions
# ==============================================================

def format_value(value):
    """
    Format a numerical value for simulation folder names.
    """

    if float(value).is_integer():
        return str(int(value))

    return f"{value:.2f}"

# ==============================================================
# Generate unique rotor cases
# ==============================================================

def generate_rotor_cases():
    """
    Extract active rotor operating conditions from the test matrix.

    Duplicate conditions for identical propellers are removed.

    Returns
    -------
    list
        Unique LOPNOR_BEMT simulation cases.
    """

    cases = {}

    for phase, velocity, alpha, rpm1, rpm4, rpm5 in TEST_MATRIX:

        rotor_rpms = {
            1: rpm1,
            4: rpm4,
            5: rpm5,
        }

        for rotor_id, rpm in rotor_rpms.items():

            # Skip inactive rotors
            if rpm <= 0:
                continue

            rotor = ROTOR_DEFINITIONS[rotor_id]

            propeller = rotor["propeller"]
            orientation = rotor["orientation"]

            # Calculate rotor pitch angle
            rotor_pitch_angle = calculate_rotor_pitch_angle(
                alpha,
                orientation,
            )

            # Use original aircraft operating conditions as key
            key = (
                propeller,
                rpm,
                velocity,
                alpha,
            )

            if key not in cases:

                cases[key] = {
                    "propeller": propeller,
                    "rpm": rpm,
                    "velocity": velocity,
                    "alpha": alpha,
                    "rotor_pitch_angle": rotor_pitch_angle,
                    "rotors": set(),
                    "phases": set(),
                }

            cases[key]["rotors"].add(rotor_id)
            cases[key]["phases"].add(phase)

    return list(cases.values())


# ==============================================================
# Modify BEMT input file
# ==============================================================

def update_input_file(file_path, case):
    """
    Update operating conditions in BEMT_prop.i.

    Only the numerical values on the corresponding lines are changed.
    All other input parameters and comments are preserved.
    """

    # Map input-file comments to new numerical values
    replacements = {
        "Free-stream velocity": max(case["velocity"], 0.01),
        "Rotor RPM": case["rpm"],
        "Rotor pitch angle": case["rotor_pitch_angle"],
    }

    with open(file_path, "r") as file:
        lines = file.readlines()

    updated_lines = []
    updated_parameters = set()

    for line in lines:

        updated = False

        for parameter, value in replacements.items():

            # Match parameter description anywhere after the dots
            if parameter.lower() in line.lower():

                # Replace only the leading numerical value
                new_line = re.sub(
                    r"^(\s*)[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
                    r"(?:[eE][+-]?\d+)?",
                    lambda match: match.group(1) + str(value),
                    line,
                    count=1,
                )

                updated_lines.append(new_line)
                updated_parameters.add(parameter)
                updated = True
                break

        if not updated:
            updated_lines.append(line)

    # Check whether all parameters were found
    missing = set(replacements) - updated_parameters

    if missing:
        raise ValueError(
            f"Could not find input parameters: {sorted(missing)}"
        )

    # Write updated input file
    with open(file_path, "w") as file:
        file.writelines(updated_lines)

# ==============================================================
# Execute LOPNOR_BEMT
# ==============================================================

def run_bemt(case_dir):
    """
    Execute LOPNOR_BEMT inside the simulation directory.

    Standard output and errors are saved to bemt.log.
    """

    executable = BEMT_EXECUTABLE

    # Use executable in case folder if available
    local_executable = case_dir / BEMT_EXECUTABLE

    if local_executable.is_file():
        executable = str(local_executable.resolve())

    command = [
        executable,
        INPUT_FILENAME,
    ]

    log_file = case_dir / "bemt.log"

    start_time = time.perf_counter()

    with open(log_file, "w") as log:

        result = subprocess.run(
            command,
            cwd=case_dir,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )

    runtime = time.perf_counter() - start_time

    return result.returncode, runtime

# ==============================================================
# Process individual simulation
# ==============================================================

def process_simulation(case):
    """
    Prepare and execute one LOPNOR_BEMT simulation.
    """

    propeller = case["propeller"]
    rpm = case["rpm"]
    velocity = case["velocity"]
    alpha = case["alpha"]

    # ----------------------------------------------------------
    # Define simulation folder
    # ----------------------------------------------------------

    case_name = (
        f"{propeller}"
        f"_RPM-{format_value(rpm)}"
        f"_V-{format_value(velocity)}"
        f"_alpha-{format_value(alpha)}"
    )

    case_dir = OUTPUT_DIR / case_name

    template_dir = PROPELLER_FOLDERS[propeller]

    print(f"\nProcessing: {case_name}")

    # ----------------------------------------------------------
    # Check template folder
    # ----------------------------------------------------------

    if not template_dir.is_dir():
        raise FileNotFoundError(
            f"Propeller template not found: {template_dir}"
        )

    # ----------------------------------------------------------
    # Copy propeller template
    # ----------------------------------------------------------

    # Remove existing simulation directory
    if case_dir.exists():
        shutil.rmtree(case_dir)

    # Copy clean propeller template
    shutil.copytree(
        template_dir,
        case_dir,
    )

    # ----------------------------------------------------------
    # Update BEMT input file
    # ----------------------------------------------------------

    input_file = case_dir / INPUT_FILENAME

    if not input_file.is_file():
        raise FileNotFoundError(
            f"BEMT input file not found: {input_file}"
        )

    update_input_file(input_file, case)

    print(f"Rotor RPM: {rpm}")
    print(f"Aircraft velocity: {velocity:.2f} m/s")
    print(f"Aircraft alpha: {alpha:.2f} deg")
    print(
        f"Rotor pitch angle: "
        f"{case['rotor_pitch_angle']:.2f} deg"
    )

    # ----------------------------------------------------------
    # Execute simulation
    # ----------------------------------------------------------

    print("Running LOPNOR_BEMT...")

    return_code, runtime = run_bemt(case_dir)

    # ----------------------------------------------------------
    # Check execution result
    # ----------------------------------------------------------

    success_file = case_dir / "bemt_success.txt"

    if return_code == 0:

        success_file.write_text(
            f"Completed successfully.\n"
            f"Runtime: {runtime:.2f} s\n"
        )

        print(f"Completed in {runtime:.2f} s")

        return "completed", runtime

    else:

        print(
            f"ERROR: LOPNOR_BEMT returned code {return_code}"
        )

        return "failed", runtime

# ==============================================================
# Main execution
# ==============================================================

def main():

    # ----------------------------------------------------------
    # Generate unique simulation cases
    # ----------------------------------------------------------

    cases = generate_rotor_cases()

    print(f"Found {len(TEST_MATRIX)} aircraft test conditions.")
    print(f"Generated {len(cases)} unique BEMT simulations.")

    # ----------------------------------------------------------
    # Process simulations
    # ----------------------------------------------------------

    results = []

    for i, case in enumerate(cases):

        print(
            f"\nSimulation {i+1}/{len(cases)}"
        )

        try:

            status, runtime = process_simulation(case)

        except (
            ValueError,
            KeyError,
            OSError,
            subprocess.SubprocessError,
        ) as error:

            print(f"ERROR: {error}")

            status = "error"
            runtime = 0.0

        results.append((case, status, runtime))

    # ----------------------------------------------------------
    # Print execution statistics
    # ----------------------------------------------------------

    print("\nExecution summary:")
    print("-" * 50)

    for status in [
        "completed",
        "skipped",
        "prepared",
        "incomplete",
        "failed",
        "error",
    ]:

        count = sum(
            result[1] == status
            for result in results
        )

        print(f"{status.capitalize():12s}: {count}")

    print("\nFinished processing LOPNOR_BEMT simulations.")

if __name__ == "__main__":
    main()
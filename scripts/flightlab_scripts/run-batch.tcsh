#!/bin/tcsh

#============================================================
# Batch execution of FLIGHTLAB VVPM simulations
#============================================================

# Navigate to FLIGHTLAB working directory
cd dir
if ( $status != 0 ) then
    echo "ERROR: Cannot access FLIGHTLAB working directory."
    exit 1
endif

#==============================================================#
# Define simulation cases
#==============================================================#

# Each row specifies:
# Velocity [m/s], AoA [deg], RPM1, RPM4, RPM5, saveflowfield
#
# Rotor indices:
#   RPM1 = forward hover rotor speed
#   RPM4 = aft hover rotor speed
#   RPM5 = pusher propeller speed
#
# Flowfield output:
#   0 = calculate aerodynamic loads only
#   1 = calculate loads and save flowfield data

set cases = ( \
    "0.0    0.0  1    1    3000 0" \
    "0.0    0.0  1    1    4000 0" \
    "0.0    0.0  1    1    5000 0" \
    "0.0    0.0  3000 3000 1    0" \
    "0.0    0.0  4000 4000 1    0" \
    "0.0    0.0  5000 5000 1    0" \
    "0.0    0.0  6000 6000 1    1" \
    "5.1    1.7  3000 6169 2189 0" \
    "5.1    1.7  4000 6169 2189 0" \
    "5.1    1.7  5000 6169 2189 0" \
    "5.1    1.7  6000 6169 2189 0" \
    "10.3   3.3  3000 5754 3705 0" \
    "10.3   3.3  4000 5754 3705 0" \
    "10.3   3.3  5000 5754 3705 0" \
    "10.3   3.3  6000 5754 3705 0" \
    "16.5   5.3  1    1    5500 0" \
    "16.5   5.3  1    1    6000 0" \
    "16.5   5.3  1    1    6500 0" \
    "16.5   5.3  1    1    7000 0" \
    "5.1    1.7  1    1    1    0" \
    "10.3   3.3  1    1    1    0" \
    "16.5   5.3  1    1    1    0" \
    "5.1   -6.0  6700 6169 2189 0" \
    "5.1    0.0  6700 6169 2189 0" \
    "5.1    6.0  6700 6169 2189 1" \
    "5.1   -6.0  1    1    1    0" \
    "5.1    0.0  1    1    1    0" \
    "5.1    6.0  1    1    1    0" \
    "10.3  -6.0  6700 5754 3705 0" \
    "10.3   0.0  6700 5754 3705 0" \
    "10.3   6.0  6700 5754 3705 1" \
    "10.3  -6.0  1    1    1    0" \
    "10.3   0.0  1    1    1    0" \
    "10.3   6.0  1    1    1    0" \
    "16.5  -6.0  1    1    5500 0" \
    "16.5   0.0  1    1    5500 0" \
    "16.5   6.0  1    1    5500 1" \
    "16.5  -6.0  1    1    1    0" \
    "16.5   0.0  1    1    1    0" \
    "16.5   6.0  1    1    1    0" \
	"10.3   3.3  8500 5754 1000 1" \
	"10.3   3.3  8500 8500 3705 1" \
)

#==============================================================#
# Simulation timeout and process cleanup settings
#==============================================================#

# Maximum simulation runtime: 5 hours
set timeout = 18000

# Polling interval [s]
set poll_interval = 5

# User whose processes should be checked
set process_user = "trompsh"

#==============================================================#
# Execute simulation cases sequentially
#==============================================================#

# Remove previous completion marker (if present)
if ( -e simulation_complete.flag ) then
    rm simulation_complete.flag
endif

# Loop through cases	
foreach case ($cases:q)
	
	# Extract operating conditions
    set values        = ( $case )
    set velocity      = $values[1] # Freestream velocity [m/s]
    set alpha         = $values[2] # Angle of attack [deg]
    set rpm1          = $values[3] # Forward hover rotor speed [RPM]
    set rpm4          = $values[4] # Aft hover rotor speed [RPM]
    set rpm5          = $values[5] # Pusher propeller speed [RPM]
	set saveflowfield = $values[6] # Flowfield output flag
	
	# Select model and results directory

	if ( $rpm1 == 1 && $rpm4 == 1 && $rpm5 == 1 ) then
		# Airframe: both hover rotors and pusher propeller inactive
		setenv MODEL_FILE "FL311-WTID3-airframe.def"
	else if ( $rpm1 == 1 && $rpm4 == 1 && $rpm5 != 1 ) then
		# Cruise: only pusher propeller active
		setenv MODEL_FILE "FL311-WTID3-cruise.def"
	else if ( $rpm1 != 1 && $rpm4 != 1 && $rpm5 == 1 ) then
		# Hover: hover rotors active, pusher propeller inactive
		setenv MODEL_FILE "FL311-WTID3-hover.def"
	else if ( $rpm1 != 1 && $rpm4 != 1 && $rpm5 != 1 ) then
		# Transition: both hover rotors and pusher propeller active
		setenv MODEL_FILE "FL311-WTID3-transition.def"
	endif
		
	# Select results directory
	setenv RESULT_DIR "./results/finalnew"
	
	# Create results directory
	mkdir -p "$RESULT_DIR"

	# Display current simulation conditions
    echo "=========================================="
    echo "Starting simulation:"
    echo "V             = $velocity m/s"
    echo "AoA           = $alpha deg"
    echo "RPMs          = $rpm1 $rpm4 $rpm5"
	echo "saveflowfield = $saveflowfield"
	echo "model         = $MODEL_FILE"
    echo "=========================================="

    # Generate operating conditions file
    cat > ./scripts/case-conditions.exc << EOF
world_data_casevelocity               = $velocity;
world_data_casealpha                  = $alpha;
world_data_caserpm1                   = $rpm1;
world_data_caserpm4                   = $rpm4;
world_data_caserpm5                   = $rpm5;
world_data_saveflowfield              = $saveflowfield;          
EOF

	# Remove previous completion marker (if present)
	if ( -e simulation_complete.flag ) then
		rm simulation_complete.flag
	endif

    # Create VVPM synchronization directory
    source ./config-vpmcase.me
	
    # Launch FLIGHTLAB and execute simulation
    xanalysis -script ./scripts/wt-aero.exc &
	set xanalysis_pid = $!
	
	# Record simulation start time
    set start_time = `date +%s`
	
	# Initialize simulation status
    set simulation_status = "unknown"
	
	#==========================================================#
    # Monitor simulation
    #==========================================================#

    while ( 1 )

        # Check whether simulation completed
        if ( -e simulation_complete.flag ) then
            set simulation_status = "completed"
            break
        endif

        # Calculate elapsed runtime
        set current_time = `date +%s`
        @ elapsed = $current_time - $start_time

        # Check timeout
        if ( $elapsed >= $timeout ) then
            set simulation_status = "timeout"
            break
        endif

        # Check whether Xanalysis is still running
        ps -p $xanalysis_pid > /dev/null

        if ( $status != 0 ) then
            set simulation_status = "crashed"
            break
        endif

        # Wait before checking again
        sleep $poll_interval

    end


    #==========================================================#
    # Terminate Xanalysis
    #==========================================================#
	
	# Report simulation status
    if ( $simulation_status == "completed" ) then
        echo "Simulation completed. Closing Xanalysis."
    else if ( $simulation_status == "timeout" ) then
		echo "Simulation timed out. Terminating Xanalysis."
	else
        echo "Simulation failed. Terminating Xanalysis."
    endif

    # Send SIGTERM
    kill $xanalysis_pid >& /dev/null

    # Allow process to terminate
    sleep 5

    # Force termination if still running
    ps -p $xanalysis_pid > /dev/null

    if ( $status == 0 ) then
        echo "Xanalysis did not terminate. Sending SIGKILL."
        kill -9 $xanalysis_pid >& /dev/null
    endif
	
    #==========================================================#
    # Find and terminate remaining VVPM processes after timeout or crash
    #==========================================================#
	
	if ( "$simulation_status" == "timeout" || "$simulation_status" == "crashed" ) then
	
		# Display user processes sorted by memory usage
		echo "Checking remaining processes..."
		ps -u $process_user -o pid,%cpu,%mem,rss,etime,cmd --sort=-rss

		# Identify remaining scope and CUDA VVPM processes
		set cleanup_pids = ( `ps -u $process_user -o pid=,args= | awk '{pid=$1; $1=""; sub(/^[[:space:]]+/, "", $0); if ($0 == "scope -s" || $0 == "./flvpm.cuda simmodel.def 1 0 2") print pid}'` )
		
		# Terminate remaining processes
		if ( $#cleanup_pids > 0 ) then

			echo "Terminating remaining VVPM processes: $cleanup_pids"

			# Request graceful termination
			kill $cleanup_pids >& /dev/null
			sleep 5

			# Force kill processes that remain
			foreach pid ($cleanup_pids)

				ps -p $pid > /dev/null

				if ( $status == 0 ) then
					echo "Force killing PID $pid"
					kill -9 $pid >& /dev/null
				endif

			end

		else

			echo "No matching VVPM processes found."

		endif
	
	endif

    #==========================================================#
    # Final cleanup
    #==========================================================#

    # Remove completion marker
    rm -f simulation_complete.flag
	
end

echo "=========================================="
echo "All simulation cases processed."
echo "=========================================="
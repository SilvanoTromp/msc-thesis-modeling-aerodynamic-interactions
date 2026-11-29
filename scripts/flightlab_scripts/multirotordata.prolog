//==============================================================//
// Set EVO multi-rotor properties
//==============================================================//

// Called by ./rotor/rotor1.prolog

disp("Multi-rotor data set by ./rotor/multirotordata.prolog...");

pushg(world)

//==============================================================//
// Define number of rotors
//==============================================================//

world_model_data_nrotors = 5;

//==============================================================//
// Configure multi-rotor model
//==============================================================//

if world_model_data_nrotors > 1
	
	//==========================================================//
	// Define rotor azimuthal discretization
	//==========================================================//
	
	for irtr = 1:world_model_data_nrotors

		world_model_rotor$irtr_rotor_data_naz = 24;

	end

	//==========================================================//
	// Define rotor locations and orientations
	//==========================================================//

	// Rotor 1: right-hand forward hover rotor (CCW)
	world_model_rotor1_rotor_data_rotorloc(1) = -30.6 / 1000 * world_data_meter2ft;
	world_model_rotor1_rotor_data_rotorloc(2) = -355.2 / 1000 * world_data_meter2ft;
	world_model_rotor1_rotor_data_rotorloc(3) = 32.0 / 1000 * world_data_meter2ft;
	world_model_rotor1_rotor_data_eulerhub = [0.0 180.0 0.0] * world_data_d2r;

	// Rotor 3: left-hand forward hover rotor (CW)
	world_model_rotor3_rotor_data_rotorloc(1) = -30.6 / 1000 * world_data_meter2ft;
	world_model_rotor3_rotor_data_rotorloc(2) = 355.2 / 1000 * world_data_meter2ft;
	world_model_rotor3_rotor_data_rotorloc(3) = 32.0 / 1000 * world_data_meter2ft;
	world_model_rotor3_rotor_data_eulerhub = [0.0 180.0 0.0] * world_data_d2r;

	// Rotor 2: left-hand aft hover rotor (CCW)
	world_model_rotor2_rotor_data_rotorloc(1) = 649.2 / 1000 * world_data_meter2ft;
	world_model_rotor2_rotor_data_rotorloc(2) = 356.7 / 1000 * world_data_meter2ft;
	world_model_rotor2_rotor_data_rotorloc(3) = 41.8 / 1000 * world_data_meter2ft;
	world_model_rotor2_rotor_data_eulerhub = [0.0 180.0 0.0] * world_data_d2r;

	// Rotor 4: right-hand aft hover rotor (CW)
	world_model_rotor4_rotor_data_rotorloc(1) = 649.2 / 1000 * world_data_meter2ft;
	world_model_rotor4_rotor_data_rotorloc(2) = -356.7 / 1000 * world_data_meter2ft;
	world_model_rotor4_rotor_data_rotorloc(3) = 41.8 / 1000 * world_data_meter2ft;
	world_model_rotor4_rotor_data_eulerhub = [0.0 180.0 0.0] * world_data_d2r;

	// Rotor 5: pusher propeller
	world_model_rotor5_rotor_data_rotorloc(1) = 664.7 / 1000 * world_data_meter2ft;
	world_model_rotor5_rotor_data_rotorloc(2) = 0.0 / 1000 * world_data_meter2ft;
	world_model_rotor5_rotor_data_rotorloc(3) = -11.1 / 1000 * world_data_meter2ft;
	world_model_rotor5_rotor_data_eulerhub = [0.0 90.0 0.0] * world_data_d2r;

	//==========================================================//
	// Define rotor rotation directions
	//==========================================================//

	// Counter-clockwise rotors
	for irtr = [1 2 5]

		world_model_rotor$irtr_rotor_data_clockwise = 0;

	end

	// Clockwise rotors
	for irtr = [3 4]

		world_model_rotor$irtr_rotor_data_clockwise = 1;

	end

	//==========================================================//
	// Configure active aerodynamic rotors
	//==========================================================//

	// Rotors 1 and 4 use the APC 12x5.5MR propeller
	// Rotor 5 is initially assigned the same properties and is
	// subsequently overwritten with APC 15x10E properties

	for irtr = [1 4 5]

		// Use externally supplied airfoil tables
		world_model_rotor$irtr_rotor_data_ataboption = -1;

		//======================================================//
		// Load blade geometry and aerodynamic tables
		//======================================================//

		pushg(world_model_rotor$irtr_rotor_data)

			// Blade properties
			loadtab("tables/EVO-12x55MR-propellerblade-properties.tab");

			// Sectional airfoil tables
			for iseg = 1:41

				group data$iseg "airfoil table with nonuniform independent arguments";

					iseg = data_iseg;

					loadtab("tables/EVO-12x55MR-propellerblade-section-"$iseg$".tab");

				parentg

			end

			// Aerodynamic node distribution
			loadtab("tables/EVO-12x55MR-bladeaeronodes.tab");

		popg

		//======================================================//
		// Define rotor-level properties
		//======================================================//

		// Number of blades
		world_model_rotor$irtr_rotor_data_nblades = 2;

		// Rotor radius [ft]
		world_model_rotor$irtr_rotor_data_rmr = 6.0 / 12;

		// Nominal rotor speed [rad/s]
		world_model_rotor$irtr_rotor_data_omeganom = 100;

		//======================================================//
		// Define blade geometry parameters
		//======================================================//

		// Feathering hinge offset [ft]
		world_model_rotor$irtr_rotor_data_feathof = 0.16 * 6.0 / 12;

		// Blade root cutout [ft]
		world_model_rotor$irtr_rotor_data_firstacpib = 0.16 * 6.0 / 12;

		// Airfoil boundary nodes
		world_model_rotor$irtr_rotor_data_afoilboundary = ..
			[.1; .2; .3; .4; .5; .6; .7; .8; .9; 1.0] ..
			"airfoil boundary nodes";

		// Swashplate phase angle [rad]
		world_model_rotor$irtr_rotor_data_phase = 0.0;

		// Lag damper damping coefficient [ft-lbf-sec/rad]
		world_model_rotor$irtr_rotor_data_lagcc = 0.0;

		// Ground-effect flag for rotor disk
		world_model_rotor$irtr_rotor_data_gndflg = 0;

		// Ground-effect flag for blade elements
		world_model_rotor$irtr_rotor_data_grdeffopt = 0;

		// 3D correction W-L model
		world_model_rotor$irtr_rotor_data_iswlmodel = 0;

		//======================================================//
		// Define rotor blade discretization
		//======================================================//

		// Number of structural segments
		world_model_rotor$irtr_rotor_data_nsegm = 10;

		// Number of aerodynamic segments
		world_model_rotor$irtr_rotor_data_nsega = 15;

		//======================================================//
		// Configure rotor inflow model
		//======================================================//

		if world_model_data_data1_dat1 == 1

			// Number of inflow harmonics
			world_model_rotor$irtr_rotor_data_nhardw = 1;

			// Number of radial inflow stations
			world_model_rotor$irtr_rotor_data_nraddw = 1;

			// Number of interference harmonics
			world_model_rotor$irtr_rotor_data_nhardwintfiv = 0*4;

			// Number of radial interference stations
			world_model_rotor$irtr_rotor_data_nraddwintfiv = 0*4;

		else

			// Number of inflow harmonics
			world_model_rotor$irtr_rotor_data_nhardw = 4;

			// Number of radial inflow stations
			world_model_rotor$irtr_rotor_data_nraddw = 4;

			// Number of interference harmonics
			world_model_rotor$irtr_rotor_data_nhardwintfiv = 4;

			// Number of radial interference stations
			world_model_rotor$irtr_rotor_data_nraddwintfiv = 4;

		end

		//======================================================//
		// Configure rotor interference
		//======================================================//

		if world_model_data_data1_dat1 < 3 || ..
			world_model_data_data1_dat1 == 7

			// Disable rotor-on-rotor interference
			world_model_rotor$irtr_rotor_data_rtrintfrtr = 0;

		elseif exists(world_model_rotor$irtr_rotor_data_rtrintfrtr)

			// Enable rotor-on-rotor interference
			world_model_rotor$irtr_rotor_data_rtrintfrtr = 1;

			// Enable rotor-on-wing interference
			world_model_rotor$irtr_rotor_data_rtrintfwing = 1;

		end

		// Define indices of other rotors for mutual interference
		ic = 0;

		for jrtr = 1:world_model_data_nrotors

			if jrtr <> irtr

				ic = ic + 1;

				world_model_rotor$irtr_rotor_data_rtrintfrtrindex(ic) = ..
					jrtr;

			end

		end

		// Disable rotor wake decay
		world_model_rotor$irtr_rotor_data_vdecay = 0;

		// Rotor wake decay parameters
		world_model_rotor$irtr_rotor_data_etadecay = 0*[0.1 0.2];

	end

	//==========================================================//
	// Configure inactive aerodynamic rotors
	//==========================================================//

	// Rotors 2 and 3 use zero-chord blades and do not generate
	// aerodynamic loads.

	for irtr = [2 3]

		//======================================================//
		// Load zero-chord blade properties
		//======================================================//

		pushg(world_model_rotor$irtr_rotor_data)

			loadtab("tables/EVO-rotorblade-properties-zerochord.tab");

			isairloads = 0;

		popg

		//======================================================//
		// Define rotor-level properties
		//======================================================//

		// Number of blades
		world_model_rotor$irtr_rotor_data_nblades = 2;

		// Rotor radius [ft]
		world_model_rotor$irtr_rotor_data_rmr = 6.0 / 12;

		// Nominal rotor speed [rad/s]
		world_model_rotor$irtr_rotor_data_omeganom = 0;

	end

	//==========================================================//
	// Overwrite pusher-propeller properties
	//==========================================================//

	// Rotor 5 uses the APC 15x10E pusher propeller.

	pushg(world_model_rotor5_rotor_data)

		// Blade properties
		loadtab("tables/EVO-15x10E-propellerblade-properties.tab");

		// Sectional airfoil tables
		for iseg = 1:41

			group data$iseg "airfoil table with nonuniform independent arguments";

				iseg = data_iseg;

				loadtab("tables/EVO-15x10E-propellerblade-section-"$iseg$".tab");

			parentg

		end

		// Aerodynamic node distribution
		loadtab("tables/EVO-15x10E-bladeaeronodes.tab");

	popg

	//==========================================================//
	// Define pusher-specific rotor properties
	//==========================================================//

	// Rotor radius [ft]
	world_model_rotor5_rotor_data_rmr = 7.5 / 12;

	// Feathering hinge offset [ft]
	world_model_rotor5_rotor_data_feathof = 0.16 * 7.5 / 12;

	// Blade root cutout [ft]
	world_model_rotor5_rotor_data_firstacpib = 0.16 * 7.5 / 12;

end

//==============================================================//
// Initialize model
//==============================================================//

init

popg

// EOF
APC_12x55MR ................................. Case Name
1 ........................................... Case ID [0: Wind turbine; 1 Propeller]
0 ........................................... Solver ID [0: BEMT, 1: Pitt-Peters, 2: Peters-He, 3: Develop]
# =================== XFOIL info ============
9 ............ Ncrt
8.0 .......... alpha lim [-x, x]
50000.0 ...... Re start
250000.0 ..... Re end
50000.0 ...... Re increment
# =================== ROTOR DATA ============
0.1524 ...................................... Rotor radius [m]
2 ........................................... Number of blades [-]
0.160000 .................................... Blade start at [r/R]
0.75 ........................................ Blade reference pitch location
11.01109 .................................... Blade pitch angle [deg]
0.0 ......................................... Rotor pitch angle (0, 15, 30) [deg]
41 .......................................... Number of blade radial sections
bladeGeom.txt ............................... blade geometry file name;
Cl_mesh.dat ................................. Cl mesh data from Xfoil
Cd_mesh.dat ................................. Cd mesh data from Xfoil 
0 ........................................... Cp distribution output [0: off, 1: per-airfoil Cp files]
0 ........................................... Acoustic output [0: off, 1: Hanson-FD export]
# =============== OPERATIONAL DATA ==========
0.01 ........................................ Free-stream velocity [m/s]
2000 ........................................ Rotor RPM
# ============== ATMOSPHERIC DATA ===========
101769.0 .................................... Pressure [Pa]
293.92 ...................................... Temperature [K]
1.201 ....................................... Density [kg/m^3]
0.000018 .................................... Dynamic viscosity [Pa*s]
50.48 ....................................... Relative humidity [%]

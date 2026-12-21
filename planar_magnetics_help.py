"""Local, context-sensitive help for the design stages, analyses and exports."""
import tkinter as tk
from tkinter import font as tkfont, ttk


# Each topic has a menu title, a short introduction, labelled paragraphs and
# a related topic. Keys are stable even when the screen label changes.
TOPICS = {
    "coil": (
        "Coil geometry",
        "Start with the core set and material. The geometry on this page describes one copper turn.",
        (("Core", "Select the manufacturer, core and material together. The center-post gap is in millimetres. The bondline is in micrometres."),
         ("Margins", "Set the board cutout, copper setbacks and via cluster. A global cutout margin locks the individual dimensions. Clear the checkbox to edit them separately."),
         ("Check the drawing", "Draw coil refreshes the outline, fit and inductance factor. Dimensions lists the calculated values. Continue checks the geometry again before you choose the winding structure.")),
        "gap"),
    "gap": (
        "Gap, bondline and inductance factor",
        "Enter the total gap removed from the center post across the assembled pair.",
        (("Two different distances", "A 0.20 mm ground gap is entered as 0.20. A 25 µm adhesive layer is entered as 25. The adhesive also separates the return legs. Do not count it again in the post gap."),
         ("Inductance factor", "For N turns, the magnetizing estimate is N² × A_L. At 100 nH/turn², five turns give 2.5 µH. Leakage can change the winding self-inductance."),
         ("Comparing results", "When available, the catalog A_L caps the geometry estimate. Small gaps or bondlines can leave that value unchanged. Ideal mating and field models with touching faces can give higher values.")),
        "coupling"),
    "margins": (
        "Cutout and copper margins",
        "The board cutout uses total dimensions. Copper setbacks are measured from one edge.",
        (("Diameter versus radius", "Adding 0.40 mm to the center-hole diameter gives 0.20 mm of radial space per side when centered. A 0.20 mm copper setback adds another 0.20 mm on that side."),
         ("Corner radius", "Leave the radius blank for automatic selection, or enter the cutter radius your fabricator can hold. Check the as-routed clearance as well as the drawn outline."),
         ("Spacing", "Conformal coating changes the spacing suggestion. Review the actual voltage, insulation and fabrication requirements for your design before using that value.")),
        "fit"),
    "fit": (
        "Core fit and routed dimensions",
        "Maximum material condition (MMC) checks the fit against the largest interfering ferrite geometry.",
        (("Minimum clearance", "Compare the smallest core-to-board clearance with the target. The location next to the number identifies the limiting face or corner."),
         ("As routed", "The cutter can leave material at the joint between a straight cut and an arc. Check the routed value even if the drawn outline fits."),
         ("Separate checks", "Review both mechanical fit and copper spacing. The field and export geometry can use nominal core dimensions even when the fit check uses tolerance limits.")),
        "placement"),
    "vias": (
        "Via pads, drill and plating",
        "A site is a single electrical connection. Barrels at that site can contact pads on several layers.",
        (("Dimensions", "Landing diameter describes the pad envelope in mm. Drill tool diameter is the opening before plating. Plating is the wall thickness in µm. For a 0.50 mm drill and 35 µm walls the finished bore is about 0.43 mm."),
         ("Parallel paths", "Barrels per site changes the current paths through a pad. Parallel layers per turn changes the entire winding path. Both affect sharing."),
         ("Verify the result", "Run Layer-by-layer via check after changing a landing, winding sense or layer order. Check that each barrel contacts the intended turn and clears other copper.")),
        "via"),
    "windings": (
        "Turns and parallel layers",
        "Each occupied copper layer carries one turn or a parallel copy of that turn.",
        (("Count the layers", "Five primary turns at one layer per turn need five layers. Two secondary turns at three layers per turn need six. The result is 11 occupied layers and a 5 to 2 turns ratio."),
         ("Series and parallel", "Assign the same winding and turn number to parallel layers. Different turn numbers on the same winding form the series path. Unequal fields can produce unequal branch currents."),
         ("Winding sense and axes", "CW and CCW mirror the artwork. Fit adjusts axes to clear the leg slots. Split spaces each group evenly over its half of the board. Two secondaries use 45° and 135°, two primaries use 225° and 315°. Review terminal positions and clearances after changing either choice.")),
        "stack"),
    "dielectric": (
        "Copper and dielectric construction",
        "Use the finished copper thickness and the dielectric between adjacent copper faces.",
        (("Units", "One mil is 0.0254 mm. For a 5 mil dielectric enter 5 with mil selected, or 0.127 with mm selected. Confirm the number when changing units."),
         ("Material", "Relative permittivity εr affects capacitance. Loss tangent tan δ is dimensionless and affects dielectric loss. The material choices supply starting values. Use the stack supplier’s data at the relevant frequency and temperature."),
         ("Window height", "The stack includes copper and intervening dielectric. Check both remaining face clearances in Placement & analysis.")),
        "placement"),
    "stack": (
        "Layer order and blank layers",
        "Read the physical board from top to bottom. The turn number determines electrical order.",
        (("Assign each turn", "For two turns with two copies each, use turn numbers 1, 2, 1, 2 or 1, 1, 2, 2. Both have two turns. Their fields, current sharing and capacitance can differ."),
         ("Leave a position empty", "Increase Utilized layers beyond the required count and select the dash for an unused layer. It adds stack height without a conducting turn."),
         ("After reordering", "Check the assigned count for each winding. Review via clearance, leakage and capacitance together. Interleaving can lower leakage while increasing primary-to-secondary capacitance.")),
        "placement"),
    "placement": (
        "PCB placement and analysis defaults",
        "Placement sets the board height in the core window. It can change the field at the copper.",
        (("Centered", "This shares the remaining window space between the two faces. Bottom uses the minimum lower margin. Specify bottom clearance lets you enter a distance in mm from the window floor to the bottom of the stack."),
         ("Gap fringing", "A foil close to the gap can see stronger local fields. Compare the positions using a model that includes the physical gap. Confirm clearance on both faces at maximum material condition."),
         ("Defaults", "Frequency is in kHz and temperature in °C. These seed new analysis windows. Reopen an analysis after changing the underlying design.")),
        "acr"),
    "review": (
        "Design review",
        "Verify the physical connections before using a loss estimate or exporting the design.",
        (("Start with the board", "Review core fit and spacing, then open Layer-by-layer via check. Rotate the assembly to inspect the terminal exits."),
         ("Choose an analysis", "Use DC resistance for the baseline, AC resistance for a sinusoidal drive and Operating point for a switching waveform. Inductance and coupling and Winding capacitance report separate equivalent models."),
         ("Elmer PCB", "Inspect physical turns, pads, plated through holes and leads to the wall."),
         ("Elmer 3D", "Use core & rings to resolve separate ER legs, yokes and copper exposed beyond the yoke."),
         ("Elmer 2D", "Use ring analysis to check field and layer models on a common annular geometry."),
         ("Compare revisions", "Each analysis window retains the design it opened with. Recompute updates its own fields. Open a new window after changing the board. Save settings preserves the design for later.")),
        "export"),
    "elmer_pcb": (
        "Elmer 3D routed PCB",
        "Solve the physical copper paths and ferrite of the selected board. Reopen this window after changing the design.",
        (("First run", "Use serial ElmerSolver with 3D magnetodynamics, WPotentialSolver, circuits, output modules, UMFPACK and complex MUMPS. Install Shapely 2.1 or later for PCB meshing. Start with mesh A and run one large study at a time."),
         ("Check the model", "Inspect each occupied physical layer. The mesh includes both ends of each foil, the selected via clusters, the core and both terminal leads to the outer wall. Blank slots keep their spacing. Dielectrics are nonconducting and displacement current is off."),
         ("Drive the terminals", "Enter peak amperes and phase in degrees. Current enters IN and leaves OUT. The field solution sets the current in parallel paths and individual barrels. Phase and amplitude edits reuse the solved fields."),
         ("Read the heat", "Terminal power includes both leads. Board power includes the pads, foils and through barrels. The layer slice includes barrel copper of that winding at the height of the foil. It omits barrel heat in dielectric intervals. The Vias tab reports the entire plated wall. If serial Elmer omits the body totals, Studio checks the elemental heat against independent power and field data. See Checks and the CSV for the heat source."),
         ("Compare meshes", "A and B change the number of cells through copper. C also changes planar resolution. D doubles the bands across the foil width. Use Custom to isolate other refinements. Study each layer, barrel and lead separately before trusting a small total change."),
         ("Adaptive edges", "Choose one starting mesh. Studio uses the field solution to split copper edges in the plane and keeps each z interface fixed. Growth and cell limits cap the number of prisms. The seed counts as pass one. At least three passes are needed to confirm two successive changes below target."),
         ("Read the grade", "Refinement identifies the largest change and the drive that produced it. Forms compares regional heat matrices for complex drive combinations. Confirm needs another passing change. Converged applies only to the tested mesh sequence. Check through-thickness, angular and surrounding resolution separately."),
         ("Limits", "The model assumes linear lossless ferrite, prescribed temperature and a finite outer box. The wall leads represent a test fixture. A small power residual checks consistency on this mesh and cannot establish PCB accuracy.")),
        "elmer3d"),
    "elmer3d": (
        "Elmer 3D core and rings",
        "Inspect the effect of separate ER return legs on continuous copper rings. Each window keeps a snapshot of the design.",
        (("Install once", "Browse to the serial ElmerSolver executable. The 3D solve uses WPotentialSolver, MagnetoDynamics, circuits, output modules, UMFPACK and complex MUMPS. Keep all the installation folders together."),
         ("Check the geometry", "The mesh resolves one quadrant of the core and each annular foil. Symmetry restores full-ring voltages and heat. The model retains blank layers and ideal series and parallel connections. Vias, leads, pads, ferrite loss and displacement current are excluded."),
         ("Choose a mesh", "Start with A to check the installation. C and D use finer copper edges and different angular spacing. Compare the last two rows in Convergence and repeat with a different thickness or width count to check those directions. A single run cannot establish convergence."),
         ("Adaptive edges", "After each solve, Studio subdivides radial bands based on current variation and rim depth. Growth and cell limits control memory demand. Two consecutive changes below the target with passing field checks confirm radial stability. Check thickness, angular spacing and air resolution separately."),
         ("Drive the ports", "Enter peak amperes and phase in degrees. Changes reuse the solved complex basis. An open port can have circulating branch currents and eddy losses. The maps average fields through the selected foil."),
         ("Interpret the comparison", "Studio angular Fine uses the reduced return model for paired halves. Studio RZ Fine uses angular fill for E+I cores or permeability at most one. Percentages use Elmer as the reference. Check individual foil and winding loss even when totals agree."),
         ("Verify", "Check circuit power and magnetic energy against volume integrals. For missing serial Elmer body totals, Studio verifies elemental heat against power and current density. See Checks and the CSV for the heat source. Small residuals alone cannot establish mesh convergence or PCB accuracy.")),
        "elmer"),
    "elmer": (
        "Elmer 2D ring analysis",
        "Solve a linear axisymmetric section of the active stack. The window keeps its own design snapshot.",
        (("Install once", "Use serial ElmerSolver with harmonic 2D magnetodynamics, circuits, output modules and complex UMFPACK. Put it on PATH or select the executable with Browse. The other Studio analyses work independently."),
         ("What is modeled", "Each active layer is a solid copper ring. Two return legs become a complete cylindrical shell. Blank layers keep their spacing. Ideal links replace vias, pads and terminals. The ferrite is linear and lossless. Displacement current and thermal feedback are off."),
         ("Set the mesh", "Choose a minimum through each foil and a radial count across the width. Edge grading moves cells toward both rims. More than one level refines the copper and surrounding mesh. Compare the last two meshes, then repeat with a larger air domain to test the boundary."),
         ("Read the results", "Elmer computes one independent column per port. 1D layers uses analytical diffusion and a circular reluctance without radial fringing. Studio 2D is a separate finite-volume calculation on the same ring geometry. Each percentage uses Elmer as reference."),
         ("Explore another drive", "Amplitudes are peak amperes. Phase is in degrees. Choose opposing ampere-turns for a two-winding transformer, or type each phasor. The maps and heating update from stored complex fields without solving again. An open winding may dissipate copper loss."),
         ("Verify", "Convergence compares R and L entries, total heat and each foil for the unit drives and selected drive. Checks compares circuit results to field integrals. Neither check establishes PCB accuracy.")),
        "acr"),
    "via": (
        "Reading the via check",
        "Follow each connection through the board. A via can pass through several layers before reaching the next turn.",
        (("Expected contacts", "Check the winding, turn and layer map together. A through barrel may cross an unrelated layer only where the copper clears it."),
         ("Warnings", "A small gap within one winding still matters for artwork. It can involve different turns at different voltages. Check the reported location against the required spacing."),
         ("If a gap is too small", "Inspect the landing size, terminal axes and layer assignment. Check the revised board in the PCB tool with your actual fabrication rules.")),
        "vias"),
    "dcr": (
        "DC resistance and current density",
        "The plot solves a single copper turn. The results table combines turns, parallel paths and series connections.",
        (("Read the map", "Current density highlights narrow sections and crowding near a terminal. Potential shows the voltage drop for the indicated reference current. Use the legend to check its units."),
         ("From a turn to a winding", "Series turns add resistance. Parallel layers share current. Temperature changes the copper resistivity. Use the winding resistance in I²R for the DC component."),
         ("Contact approximation", "The DC map uses a common pad contact. The legacy plated-link estimate includes an entry allowance. Coupled foil resolves the individual contact paths for AC analysis.")),
        "acr"),
    "maxwell": (
        "Maxwell comparison",
        "Match the terminals, winding polarity, frequency and copper temperature. Positive current enters IN. Reverse the mutual entries when reversing a port.",
        (("Four terminal choices", "Device uses the Studio winding ports. Top-fed PCB adds the terminal vias. Jumper includes the pins and arc. Boundary adds the straight leads to the solution wall. These fixtures give different matrices."),
         ("Boundary lead heat", "Coupled foil + plated vias solves the straight pins and PCB together. The lead heat shown below the table is part of the winding losses. An open winding can have circulating currents in its leads. Other models add the leads with fixed PCB currents."),
         ("Saved PM_FWX_01 cases", "Open the PM_FWX_01 sample and use 500 kHz at 100 °C. The loss presets reproduce peak drives as signed RMS currents. Balanced uses +0.707107 A and −1.767767 A. Use AC inputs follows the main fields."),
         ("Errors", "The signed difference is divided by the magnitude of the Maxwell value. Within 5% includes exactly 5%. Missing or zero references cannot be scored. PCB-only L has no saved reference. Jumper L omits closure flux. Check the winding heat separately from R."),
         ("Your measurements", "Enter Maxwell values for this terminal setup and drive. Leave unavailable entries blank. Entries stay in this window for the same frequency, temperature and terminals. Reset removes that set. Copy comparison exports the selected tables.")),
        "matrix"),
    "acr": (
        "Choosing an AC resistance model",
        "Use the same frequency, temperature and terminal conditions when comparing results.",
        (("2D field and Coupled foil", "2D field solves a radial and axial section including gap fringing. Coupled foil, the default, solves current redistribution across the foil shape and thickness together with the contacts."),
         ("Bonded joints", "A nonzero adhesive joint between matching ferrite halves can make Coupled foil resistance strongly mesh-sensitive, particularly with net ampere-turns. Treat the matrix as provisional. Check single-winding drives on both meshes. A balanced drive alone can hide the problem."),
         ("Magnetic return", "Both Coupled foil models use a 3D return for matching ferrite halves. A center gap separates the posts. Adhesive separates the posts and outer legs. The joint drives a fringing field in the winding window. Asymmetric pairs such as ER + I use an axisymmetric return. Check Magnetic return in the Drive and model table."),
         ("Foil Jz loss", "Eddy currents can turn through the foil thickness near an edge. Where shown, Foil Jz loss in Drive and model is the heat from that through-thickness component alone. It is already included in copper loss and excludes vias and leads. A small Jz loss can accompany a larger change in the in-plane heating. The Jz value depends strongly on edge resolution. Compare mesh settings before interpreting it."),
         ("Coupled foil + plated vias", "Use this slower estimate for drilled vias. It lets current enter through the foil thickness and crowd on one side of a thin barrel wall. It solves current along and around the wall, including the influence of nearby vias. Device terminals bypass the feed vias. Choose Top-fed PCB in Maxwell comparison to include them."),
         ("Faster and earlier models", "1D foil network solves parallel sharing and thickness diffusion with a cylindrical field. 1D layers uses equal sharing. Both omit local gap fringing. Horseshoe sheet separates the in-plane calculation from the annular field."),
         ("Device contacts", "The plated model can overestimate end-foil loss at ideal contacts. The top-fed and boundary models include different paths. Compare a model only to the corresponding terminal fixture."),
         ("What to read", "Choose a sweep for a frequency trend. Coupled foil solves one frequency at a time. Fine mesh increases runtime. Open Maxwell comparison to compare terminals and winding losses.")),
        "drive"),
    "drive": (
        "Signed RMS winding currents",
        "Positive current enters IN. A negative sign reverses its phase by 180°. Use amperes RMS for a sinusoid.",
        (("Example for a 5 to 2 transformer", "Enter +1 A on P1 and −2.5 A on S1 for zero net ampere-turns. A Maxwell peak drive of +1 and −2.5 A corresponds to +0.707107 and −1.767767 A RMS."),
         ("Blank versus zero", "Leave every current blank for the normalized drive. A single winding uses 1 A. Otherwise enter every current. Zero leaves that port open. Local eddy currents and heat can remain in an open winding."),
         ("Short circuit", "Choose the driven and shorted windings separately. The shorted case solves for the current at zero terminal voltage. The entered current ratio does not impose that condition.")),
        "matrix"),
    "matrix": (
        "Resistance, inductance and heat",
        "Each diagonal Rii is the total copper loss per ampere squared when the other ports are open.",
        (("Two-winding example", "For signed RMS currents the total watts are R11 I₁² + 2 R12 I₁ I₂ + R22 I₂², with R in ohms. Opposing currents can reduce the total. Use Winding losses to see where heat is deposited."),
         ("Inductance", "The AC results use the imaginary part of the port impedance divided by 2πf. The separate Inductance and coupling window uses a magnetizing and leakage model. Match core mating and terminal definitions before comparing."),
         ("Reference plane", "The top-fed PCB includes the terminal via paths and excludes the external fixture. Maxwell leads and jumpers can change resistance and leakage. Small errors in large matrix entries can cause much larger relative errors after subtraction.")),
        "short"),
    "short": (
        "Short circuit and terminal fixtures",
        "For P1 → S1 the model drives P1 at 1 A RMS and forces the S1 voltage to zero. Other ports remain open.",
        (("Apparent input", "The result uses the full complex impedance. For two ports, Zin = Z11 − Z12 Z21 / Z22. The real part gives short-circuit resistance and the imaginary part divided by 2πf gives apparent inductance."),
         ("Current and power", "The secondary current can differ in magnitude and phase from the ideal turns ratio. For a 1 A peak primary sine, divide the reported 1 A RMS watts by two."),
         ("Fixture", "The closure estimate adds top-fed paths and the copper resistance of pins and arcs. Its magnetic field is omitted. Compare leakage only with the same return path.")),
        "matrix"),
    "regions": (
        "Foil regions and spacer energy",
        "Stackup reports each foil’s current and heating. Its phase is measured relative to the drive.",
        (("Parallel paths", "Add branch currents as phasors. Individual magnitudes need not add up to the terminal current. A branch can circulate current even when its winding is open."),
         ("Regions", "Opposite, facing and tips divide the foil relative to the terminal direction. The mirror probes overlap those regions. Do not add the probes to the total. Barrel heat is reported separately."),
         ("Spacer energy", "This is cycle-average magnetic energy in the annular dielectric spans. It omits energy elsewhere in the device. Use it to compare layer placements at the same drive.")),
        "matrix"),
    "cap": (
        "Winding capacitance",
        "Compare the same terminal and core conditions when interpreting capacitance.",
        (("Choose the model", "Adjacent plates only is a quick baseline. Plates, far layers and core includes additional paths through the stack and a floating core. Relative permittivity and dielectric thickness matter."),
         ("Use the right result", "Between-winding capacitance describes coupling across a barrier. Self-capacitance depends on how voltage changes along the winding. Simply adding all layer capacitors loses that voltage distribution."),
         ("Frequency", "Loss analysis uses the chosen frequency and dielectric loss tangent. A capacitance estimate alone cannot determine dissipated watts without a voltage.")),
        "q3d"),
    "coupling": (
        "Inductance, coupling and leakage",
        "Self-inductance is on the diagonal. The off-diagonal entries are mutual inductances in the stated winding directions.",
        (("Coupling coefficient", "For two windings, k = M / √(L11 L22). A value close to one can still leave meaningful leakage. Use unrounded matrix values for calculations."),
         ("Leakage", "Pairwise leakage uses equal and opposite ampere-turns referred to the first winding. For a physical short with resistance and phase shift, use AC resistance → Short circuit."),
         ("Field model", "Open Field model to compare the static estimate to a low-frequency 2D open-circuit self-inductance including fringing and leakage. Field self-inductance depends on frequency and nominal joint geometry. It is separate from the catalog magnetizing value N²A_L."),
         ("Tolerance", "Read the basis on the tolerance table. A spread in material permeability and the catalog tolerance of a mated core set describe different uncertainties.")),
        "gap"),
    "harmonics": (
        "Harmonic winding losses",
        "Start with one period of signed current entering each IN terminal. The waveform plot shows the net terminal ampere-turns. Select Calculate to solve the retained frequencies.",
        (("Inputs", "For generated waveforms enter RMS amperes over the full cycle. Sine accepts a phase in degrees for each winding. At zero phase the cosine starts at its peak. Flyback currents transfer from primary to secondary. Forward secondary pulses oppose the primary."),
         ("Current file", "Import one full period including the endpoints in a CSV or TSV. Use Time (us), P1 (A), S1 (A) with your winding names. Repeat a time for an ideal step. Use a common time base and positive current into IN. The file sets the frequency."),
         ("Copper heat", "DC uses the winding DC network. At each nonzero AC order Studio solves the foil field at that frequency using complex RMS currents. The heat matrices include losses in open windings. The Operating point multiplier does not apply."),
         ("Highest harmonic", "AC I² retained is the smallest fraction of AC mean square represented on any port. Tail A is omitted RMS current. Increase the cutoff until watts stabilize. Missing orders have no estimated heat added."),
         ("Voltage and flux", "Use the implied terminal voltages to check whether a specified current drive is realistic. The common flux estimate includes retained AC orders. The winding currents do not determine DC bias in the core. Check voltage, reset, material range and bias before relying on a linear result."),
         ("What to compare", "Harmonics lists the AC loss by winding at each order. No C uses the same drive without capacitance. Dielectric heat is separate. Field matrices are the winding-port R and L before capacitance. Use Copy results for all tables.")),
        "rlc"),
    "rlc": (
        "Distributed winding RLC",
        "Each physical foil has several sections from IN to OUT. The network connects the series turns and parallel paths and places capacitance along the conductors. Each pair of terminals floats relative to other windings.",
        (("Layer capacitance", "Use Studio’s geometry estimate or a Q3D capacitance matrix with one net per occupied layer and explicit units. Core nets float. A file must match this design and geometry. The board loss tangent is applied uniformly to imported capacitances."),
         ("Open windings", "Zero port current allows internal eddy currents and capacitive circulation. Coil A is the mean transport current per turn. Cap A is the magnitude of the phasor difference from the port, including external shunts. Foil sections shows the current along each layer."),
         ("External circuit", "A shunt in pF is a fixed capacitor across a port. Enter only paths outside your supplied current waveform. The model omits rectifier switching, reverse recovery, voltage-dependent junction capacitance and connections to chassis."),
         ("Impedance sweep", "Inject 1 A RMS at the selected winding and zero at the others. Leave external loads blank for open ports or enter positive parallel resistances. Fixed R and L gives a quick estimate. Use Recompute R and L over a narrow range and increase the point count to check peaks."),
         ("Limits", "The model distributes full-foil impedance along each path. Results depend on section count, field mesh, frequency range and material dispersion. Compare peak locations with measurement. The saved eddy-current tests exclude the dielectric current.")),
        "harmonics"),
    "op": (
        "Operating point",
        "Use the on-pulse voltage across the first primary and the duration applied to it. Enter a nonnegative RMS current for each winding over the full cycle.",
        (("Volt-seconds", "With voltage in V, on time in µs and frequency in kHz, duty = on time × frequency / 1000. At 500 kHz, 0.8 µs gives 40%. Leave time for the off interval."),
         ("Current shape", "By design type chooses DC plus ripple for an inductor, forward pulses for an ungapped transformer and flyback for a gapped transformer. Choose the actual waveform when that shortcut is unsuitable."),
         ("Detailed loss", "Use the 1D preview for speed. Select a field solver to sum DC and the requested AC harmonics on the device winding geometry. Inspect residual current and repeat with more harmonics. Harmonics & RLC can also include capacitance."),
         ("Read the warnings", "Check current consistency, flux and the material range separately. Copper loss uses the entered temperature. Some core-loss fits use a fixed 100 °C reference. Check the reported range. No thermal equilibrium is solved.")),
        "flux"),
    "flux": (
        "Starting flux and reset",
        "Start flux is the signed flux density in mT just before the positive voltage pulse.",
        (("Swing versus peak", "ΔB = V × t_on / (N × Ae) in SI units. With a 120 mT swing starting at −60 mT, the end is +60 mT. Starting at +30 mT gives +150 mT."),
         ("Leaving it blank", "Studio labels any assumed zero start. When the starting point is unknown, use flux swing alone. Use the actual bias for a flyback or inductor before evaluating peak flux."),
         ("Material range", "Peak flux uses the larger absolute endpoint, scaled by Ae/Amin for the smallest core section. For one linear rise, reset and optional dwell, iGSE uses the voltage timings. A forward pulse assumes equal reset voltage magnitude if it fits. Set the actual reset duration when known. The sine reference uses ΔB/2. Neither model accounts for DC bias or minor loops. A missing value means the data are unavailable.")),
        "thermal"),
    "thermal": (
        "Current density and 3D AC factor",
        "Keep the factor at 1 for the unscaled operating-point estimate.",
        (("3D AC factor", "This manual multiplier scales only the AC copper loss in the 1D preview. Set it to 1 for field calculations. It leaves the DC and core terms unchanged. Selecting Coupled foil in another window does not transfer a correction here."),
         ("Current density", "J is in A/mm². The local estimate uses the DC current distribution at the RMS drive. The limit is your screening criterion. Check the current map, copper temperature and cooling separately."),
         ("Model limits", "The 1D waveform calculation assumes equal currents in parallel layers and omits local gap fringing. Loss near a gap can be higher. Check harmonic coverage for narrow pulses.")),
        "op"),
    "foil_circuit": (
        "Checking individual foil currents",
        "Use a Maxwell external circuit to check how the current divides among parallel layers. The test uses complete copper rings and ideal connections.",
        (("Drive", "Choose one winding and enter peak amperes at zero phase. The other windings are open. Each foil is an independent solid winding. Blank positions keep their original layer numbers."),
         ("Inspect the schematic", "Open foil_schematic.svg for a preview. In AEDT, run 01_build_foil_circuit.py to open the editable Foil_Circuit design. Each winding has a page. The build checks the exported schematic against the expected wiring and starts no analysis."),
         ("Solve in AEDT", "Keep all files together. Select the Foils_… 3D design, analyze Setup1 and check loss convergence. Run 02_read_foil_results.py on that solved design."),
         ("Read the results", "Choose Compare foil currents and open foil_measurements.csv beside case.json. The exported prediction stays fixed even if the current Studio design has changed."),
         ("Checks", "Every turn must sum to the drive phasor or zero within 2% of the peak drive. Integrated foil heat must match SolidLoss within 2%. A failed check blocks scoring. Inspect the circuit, signs, units, mesh and foil_readback.log."),
         ("Scoring", "The current error includes phase. Compare heat even where net current is zero. An open winding can support circulating currents. Use a separate PCB model for pads, vias or lead effects.")),
        "maxwell"),
    "export": (
        "Which export to use",
        "Choose the output that matches the quantity you want to check.",
        (("Board artwork", "KiCad creates a PCB. DXF provides drawing geometry. Expose winding terminals opens the terminal pads for soldering in the board export. Check the fabricated stack, drill sizes and mask in the PCB tool."),
         ("Fields", "Use Maxwell magnetostatic for the low-frequency magnetic model. Use Eddy Current for AC winding impedance and heat. Choose Q3D for conductor networks or a capacitance matrix by layer."),
         ("Foil circuit", "Export a Maxwell foil circuit to check individual layer currents and loss. Use Compare foil currents to import the results."),
         ("Circuit simulation", "LTspice writes an equivalent circuit and test bench. Use Save settings to preserve the editable Studio design separately.")),
        "eddy"),
    "magnetostatic": (
        "Maxwell magnetostatic export",
        "Use this script for the static magnetic field and inductance matrix.",
        (("Setup", "The board margin extends the simulated PCB beyond the cutout. The stack, core material, gap, bondline and position come from the design."),
         ("After export", "Run the script in AEDT, check the terminals and material assignments, then analyze. Compare the same winding direction and core mating."),
         ("AC heat", "Use the Eddy Current models to examine skin effect, proximity loss and frequency-dependent impedance.")),
        "eddy"),
    "eddy": (
        "Maxwell winding terminals",
        "A current loop includes its return path. Choose the same terminal geometry on both sides of a comparison.",
        (("Three comparison scripts", "Closed rings use ideal connections to isolate foil and core effects. Jumpers add closure copper. Boundary leads run to the outer wall and add magnetic energy and heat."),
         ("Single script", "The jumper mode supports swept excitation. Pad-port options use the selected contact geometry and a direct short when there is a second winding. Confirm the AEDT requirements shown in the form."),
         ("Drive units", "The export uses peak sinusoidal amplitudes. Divide by √2 for Studio RMS. A prescribed balanced current and a zero-voltage secondary are different tests.")),
        "short"),
    "q3d_export": (
        "Q3D nets and core",
        "Choose one net per winding for connected conductors or one net per layer for a capacitance-only extraction.",
        (("Layer matrix", "The layer export separates copper layers and cuts barrel connections. An included core is treated as a conductor. The number of core nets depends on whether the halves touch."),
         ("Conductivity", "Core conductivity applies only to an included core in the winding-net model. Check the generated dielectric properties before studying capacitance to ferrite."),
         ("Next step", "After solving the layer model, export its capacitance matrix with units. Load it through Read Q3D layer matrix on the same Studio design.")),
        "q3d"),
    "q3d": (
        "Q3D core nets and reference",
        "Use a matrix exported from the same layer stack and winding order. Verify the file units before comparing values.",
        (("Floating", "A floating conductor carries zero net charge. Its voltage can move and it can couple other conductors through series capacitances."),
         ("Grounded", "A grounded reference stays at zero potential. To ground the core, include the core nets in the reference and ground the reference. Choose the combination that matches the measurement."),
         ("Check the result", "Compare the reduced terminal values under the same core and reference conditions. A one-net-per-winding matrix cannot recover layer voltage distribution.")),
        "q3d_export"),
    "ltspice": (
        "LTspice equivalent circuit",
        "The exported network uses DC resistance, inductance and capacitance. It omits frequency-dependent copper loss, core loss and dielectric loss.",
        (("Leakage", "Separate inductors make the leakage branches visible. Coupling factors describe mutual inductance directly. A nonphysical leakage branch can require a different representation."),
         ("Field option", "The field model uses the device inductance matrix at one selected frequency and winding DC resistances. Leads, frequency-dependent resistance and a broadband fit are excluded. A physical short follows the full complex impedance. A forced ratio of currents is a different test."),
         ("Capacitance", "The energy network represents the voltage distribution along windings. The lumped option places capacitance at terminals. Compare the same port conditions when checking either model."),
         ("Open the test bench", "Keep the schematic, symbol and companion files together. Check polarity, the driven winding and the load before using the model in a converter.")),
        "coupling"),
}


def button(parent, topic, *, full=False):
    """A keyboard-accessible button that never submits the surrounding form."""
    style = ttk.Style(parent)
    family = tkfont.nametofont("TkDefaultFont", root=parent).actual("family")
    style.configure("Question.TButton", padding=(4, 1), foreground="#174876",
                    background="#E7F1FB", bordercolor="#A6C2DD",
                    font=(family, 9, "bold"), anchor="center")
    style.map("Question.TButton", background=[("active", "#D7E9FB"), ("focus", "#D7E9FB")],
              bordercolor=[("focus", "#165886")], foreground=[("active", "#103357")])
    control = ttk.Button(parent, text="?  Help" if full else "?", width=7 if full else 2,
                         style="Question.TButton", takefocus=True, cursor="hand2",
                         command=lambda: show(parent, topic))
    control.help_topic = topic

    def activate(_event):
        control.invoke()
        return "break"

    control.bind("<Return>", activate)
    control.bind("<KP_Enter>", activate)
    return control


def bind_help(window, topic):
    """Use the focused field's topic when available. No global Tk bindings."""
    def context(event):
        widget = event.widget
        while widget is not None and widget != window:
            if hasattr(widget, "help_topic") and widget.winfo_ismapped():
                show(window, widget.help_topic)
                return "break"
            widget = getattr(widget, "master", None)
        show(window, topic)
        return "break"
    window.bind("<F1>", context, add="+")


def show(parent, topic):
    owner = parent.winfo_toplevel()
    key = topic() if callable(topic) else topic
    pop = getattr(owner, "_studio_help", None)
    if pop is None or not pop.winfo_exists():
        pop = owner._studio_help = HelpWindow(owner)
    previous = owner.focus_get()
    if previous is not None and previous.winfo_toplevel() == owner:
        pop._previous_focus = previous
    pop.display(key)
    pop.deiconify()
    pop.lift()
    pop.body.focus_set()
    return pop


class HelpWindow(tk.Toplevel):
    """One resizable, non-blocking help reader per window, including modal exports."""
    def __init__(self, owner):
        super().__init__(owner)
        self.withdraw()
        self.transient(owner)
        self.title("Help · Planar Magnetics Studio")
        self.configure(background="white")
        self._previous_focus = owner.focus_get()
        self._history = []
        self.topic = None
        self._keys = sorted(TOPICS, key=lambda k: TOPICS[k][0].casefold())
        family = tkfont.nametofont("TkDefaultFont", root=self).actual("family")
        scale = max(1., self.winfo_fpixels("1i") / 96.)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(round(560*scale), sw-28), min(round(510*scale), sh-90)
        x = max(0, min(sw-w-12, owner.winfo_rootx() + (owner.winfo_width()-w)//2))
        y = max(0, min(sh-h-68, owner.winfo_rooty() + (owner.winfo_height()-h)//2))
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(min(w, round(375*scale)), min(h, round(260*scale)))
        head = tk.Frame(self, bg="#1F3864", padx=16, pady=13)
        head.pack(fill="x")
        tk.Label(head, text="Help", bg="#1F3864", fg="white",
                 font=(family, 12, "bold")).pack(side="left", padx=(0, 12))
        self.menu = ttk.Combobox(head, values=[TOPICS[k][0] for k in self._keys],
                                 width=14, state="readonly")
        self.menu.pack(side="left", fill="x", expand=True)
        self.menu.bind("<<ComboboxSelected>>",
                       lambda e: self.display(self._keys[self.menu.current()]))
        footer = tk.Frame(self, bg="#F1F5FA", padx=14, pady=10)
        footer.pack(side="bottom", fill="x")
        self.back = ttk.Button(footer, text="← Back", width=8, command=self._go_back)
        self.back.pack(side="left")
        ttk.Button(footer, text="Close", style="Accent.TButton", command=self.close).pack(side="right")
        bar = ttk.Scrollbar(self)
        bar.pack(side="right", fill="y")
        self.body = tk.Text(self, wrap="word", relief="flat", width=1, height=1, borderwidth=0,
                            padx=19, pady=14, spacing2=2, font=(family, 10),
                            background="white", foreground="#21354B", cursor="arrow",
                            yscrollcommand=bar.set)
        self.body.pack(fill="both", expand=True)
        bar.configure(command=self.body.yview)
        self.body.tag_configure("title", font=(family, 15, "bold"), foreground="#1F3864", spacing3=7)
        self.body.tag_configure("sub", font=(family, 10, "bold"), foreground="#124C6C",
                                spacing1=11, spacing3=2)
        self.body.tag_configure("link", foreground="#005B84", underline=True, spacing1=14)
        self.body.tag_bind("link", "<Enter>", lambda e: self.body.configure(cursor="hand2"))
        self.body.tag_bind("link", "<Leave>", lambda e: self.body.configure(cursor="arrow"))
        self.body.tag_bind("link", "<Button-1>", lambda e: self.display(TOPICS[self.topic][3]))
        self.body.bind("<Tab>", self._next_control)
        self.body.bind("<Return>", self._follow_link)
        self.body.bind("<KP_Enter>", self._follow_link)
        self.bind("<Escape>", self.close)
        self.bind("<Alt-Left>", self._go_back)
        self.protocol("WM_DELETE_WINDOW", self.close)

    def _follow_link(self, _event):
        self.display(TOPICS[self.topic][3])
        return "break"

    def _next_control(self, event):
        event.widget.tk_focusNext().focus_set()
        return "break"

    def display(self, key, remember=True):
        title, intro, sections, related = TOPICS[key]
        if remember and self.topic is not None and self.topic != key:
            self._history.append(self.topic)
        self.topic = key
        self.menu.current(self._keys.index(key))
        self.back.configure(state="normal" if self._history else "disabled")
        self.body.configure(state="normal", cursor="arrow")
        self.body.delete("1.0", "end")
        self.body.insert("end", title + "\n", "title")
        self.body.insert("end", intro + "\n")
        for heading, text in sections:
            self.body.insert("end", heading + "\n", "sub")
            self.body.insert("end", text + "\n")
        self.body.insert("end", "See also   " + TOPICS[related][0] + "  →", "link")
        self.body.configure(state="disabled")
        self.body.yview_moveto(0)

    def _go_back(self, _event=None):
        if self._history:
            self.display(self._history.pop(), remember=False)
        return "break"

    def close(self, _event=None):
        target = self._previous_focus
        self.master._studio_help = None
        self.destroy()
        if target is not None and target.winfo_exists():
            target.focus_set()
        return "break"
